# Đặt timeout kết nối, đọc, ghi, chờ pool và deadline toàn thao tác theo ngân sách thời gian

> **Trọng tâm bài học:** Phân biệt giới hạn chờ kết nối, đọc, ghi, pool với deadline bao trùm toàn thao tác API, kể cả hàng đợi cục bộ. **Nguyên tắc cốt lõi:** Tính deadline từ ngân sách của bên gọi bằng đồng hồ đơn điệu, giữ nguyên mốc đó qua các tầng và chỉ dùng phần thời gian còn lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt timeout kết nối, đọc, ghi, chờ pool với deadline toàn thao tác.
- Tính ngân sách API từ thời gian phục vụ yêu cầu, thay vì chọn timeout độc lập ở từng hàm.
- Cấu hình đủ bốn timeout trong HTTPX, giữ một deadline xuyên qua hàng đợi và việc đọc body.
- Giải thích vì sao retry, streaming và mã đồng bộ có thể làm vượt thời gian mong muốn.
- Thiết kế kiểm thử và số đo để biết cần điều chỉnh mạng, pool hay mức đồng thời.

Bạn cần biết cách gọi HTTP, đọc JSON, dùng `async`/`await`, quản lý tài nguyên bằng context manager và xử lý ngoại lệ. HTTPX là phụ thuộc bên ngoài; cài và khóa phiên bản trong môi trường của dự án. Các khoảng thời gian dưới đây là dữ liệu minh họa, không phải cấu hình dùng nguyên cho mọi hệ thống.

## Bối cảnh và phạm vi

Khi tích hợp API bên ngoài, ứng dụng Python không kiểm soát được thời gian phản hồi của nhà cung cấp. Một truy vấn giá có thể chậm ở bước lấy kết nối, mở kết nối, gửi dữ liệu hoặc nhận kết quả. Nếu chỉ đặt một con số `timeout` rồi coi đó là giới hạn tổng, ứng dụng vẫn có thể giữ request, worker và bộ nhớ lâu hơn dự kiến.

Bài học này xây dựng chính sách hai lớp: **timeout riêng cho từng loại chờ** để phát hiện chỗ bị tắc, và **deadline chung** để giới hạn thời gian còn đáng dành cho cả thao tác. Cách thiết kế áp dụng cho công cụ dòng lệnh, dịch vụ web Python và tác vụ nền; phần triển khai chính dùng Python 3.11 trở lên, `asyncio` và HTTPX.

## Các loại chờ khác nhau cần giới hạn khác nhau

Một lời gọi có thể trải qua chuỗi sau. Kết nối được tái sử dụng thì không nhất thiết mở kết nối mới:

```mermaid
flowchart TD
    A["Nhận ngân sách và cố định deadline"] --> B["Chờ semaphore ứng dụng"]
    B --> C["Chờ kết nối từ pool"]
    C --> D{"Cần kết nối mới?"}
    D -->|Có| E["Thiết lập kết nối"]
    D -->|Không| F["Gửi request"]
    E --> F
    F --> G["Đọc header và body có giới hạn"]
    G --> H["Giải mã và kiểm tra thời gian"]
    H --> I["Trả kết quả trong ngân sách"]
    A -.-> J["Deadline bao toàn phạm vi từ hàng đợi đến kết quả"]
    J -.-> K["Hết hạn: hủy hợp tác và giải phóng tài nguyên"]
```

Bốn timeout của HTTPX được hiểu như sau:

| Cấu hình | Đối tượng bị giới hạn |
| --- | --- |
| `connect` | Chờ thiết lập kết nối socket tới host. |
| `read` | Chờ nhận một phần dữ liệu, không phải toàn bộ body. |
| `write` | Chờ gửi một phần dữ liệu, không phải toàn bộ upload. |
| `pool` | Chờ lấy kết nối từ pool của client. |

Đây là các giới hạn khác nhau; một giá trị timeout chung không trở thành đồng hồ đếm tổng thời gian. Xem định nghĩa tại [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/).

**Deadline** là thời điểm phải dừng theo hợp đồng của thao tác. Nếu bắt đầu ở thời điểm đơn điệu `t0` và được cấp `B` giây:

```text
D = t0 + B
R = D - now
```

`D` là deadline tuyệt đối trong đồng hồ đang dùng; `R` là số giây còn lại. Timeout là khoảng thời gian chờ; deadline là mốc kết thúc. Không đặt lại `D = now + B` khi chuyển tầng hoặc bắt đầu retry.

### Vì sao read timeout không thay deadline?

Giả sử read timeout là `0,6 s`. Một API trả các phần dữ liệu cách nhau `0,4 s`, đều đặn trong 10 giây. Kết nối vẫn có tiến triển nên không thể dựa vào read timeout để kết luận toàn thao tác sẽ kết thúc trong `0,6 s`. Với deadline `1,9 s`, ứng dụng phải ngừng chờ quanh mốc đó dù luồng dữ liệu vẫn tiếp tục.

Ví dụ này cũng cho thấy không thể cộng `pool + connect + write + read` rồi coi kết quả là giới hạn thời gian của mọi request. Các bước có thể được bỏ qua, lặp lại hoặc phát sinh trong nhiều lần thử. Deadline mới là điểm chặn xuyên suốt những bước nằm trong phạm vi của nó.

## Phân bổ ngân sách từ ngoài vào trong

Giả sử endpoint tra cứu sản phẩm có mục tiêu hoàn thành mỗi yêu cầu trong `2,50 s`. Nhóm phát triển chọn kế hoạch minh họa:

| Phần công việc | Ngân sách |
| --- | ---: |
| Chuẩn bị dữ liệu, kiểm tra đầu vào, tra cứu nội bộ | `0,35 s` |
| Tích hợp API, gồm chờ cục bộ và đọc kết quả | `1,90 s` |
| Hoàn thiện phản hồi và biên an toàn | `0,25 s` |
| Tổng | `2,50 s` |

Đây là kế hoạch thiết kế, không phải lời đảm bảo ba phần luôn mất đúng từng ấy thời gian. Ở thời điểm thực thi, phải dùng thời gian **đã thực sự tiêu thụ**:

```text
D_request = t_entry + 2,50
D_api = min(D_request - 0,25; now + 1,90)
R_api = D_api - now
```

Công thức vừa giữ phần dự trữ cuối request, vừa không cho API tự hưởng thời gian vượt giới hạn cục bộ. Nếu bước chuẩn bị thực tế mất `0,80 s`, API chỉ còn tối đa `1,45 s`, không còn `1,90 s`. Nếu `R_api <= 0`, không khởi động thêm lời gọi mạng.

Tại ranh giới gọi API, có thể chọn trần từng loại chờ như sau:

| Trần dự kiến | Giá trị minh họa | Ý định thiết kế |
| --- | ---: | --- |
| Kết nối | `0,30 s` | Không đợi lâu khi khó thiết lập kết nối. |
| Đọc | `0,60 s` | Chấp nhận độ trễ dữ liệu nhưng phát hiện khoảng im lặng dài. |
| Ghi | `0,30 s` | Không giữ tài nguyên lâu khi bên nhận không đọc kịp. |
| Chờ pool | `0,10 s` | Báo sớm tình trạng không lấy được năng lực gửi request. |

Trước mỗi lần thử, dùng `min(trần_loại_chờ, R_api)` làm cấu hình của lần đó. Phép lấy nhỏ nhất giúp tránh truyền một khoảng chờ lớn hơn ngân sách còn lại; nó **không thay thế** bộ hẹn giờ deadline bao ngoài. Sau khi cấu hình được tạo, `R_api` vẫn tiếp tục giảm.

### Chọn số bằng dữ liệu nào?

Bắt đầu từ giới hạn trải nghiệm hoặc hợp đồng của bên gọi, sau đó đo độ trễ thực tế ở tải dự kiến. Tách kết nối mới với kết nối tái sử dụng; đo cả đuôi phân phối như p95, p99 thay vì chỉ trung bình. Cộng phần dự phòng có chủ đích cho dao động mạng, xử lý dữ liệu và hủy tác vụ. Nếu API thường cần nhiều thời gian hơn phần được cấp, cần đổi quy trình, dùng dữ liệu lưu tạm có kiểm soát hoặc chuyển việc sang nền; tăng timeout vô hạn không giải quyết mâu thuẫn đó.

Một thao tác gồm hai API tuần tự phải chia sẻ ngân sách tổng. Hai API chạy song song có thể chia sẻ cùng deadline, nhưng làm tăng mức đồng thời. Không cấp cho mỗi nhánh một deadline mới tính từ lúc nhánh đó cuối cùng được chạy.

## Cấu hình client và phạm vi sống của pool

Tạo một client dùng lại trong phạm vi phù hợp với ứng dụng. Với HTTPX, giới hạn số kết nối và số kết nối nhàn rỗi được cấu hình bằng `httpx.Limits`. `keepalive_expiry` kiểm soát tuổi nhàn rỗi, không phải thời gian cho một thao tác. Xem [HTTPX: Resource Limits](https://www.python-httpx.org/advanced/resource-limits/).

```python
import httpx

PHASE_TIMEOUT = httpx.Timeout(
    connect=0.30,
    read=0.60,
    write=0.30,
    pool=0.10,
)

POOL_LIMITS = httpx.Limits(
    max_connections=20,
    max_keepalive_connections=10,
    keepalive_expiry=15.0,
)
```

Các giá trị của HTTPX ở đây dùng đơn vị giây. Khi đưa chúng ra biến môi trường, nên ghi rõ đơn vị, chẳng hạn `API_CONNECT_TIMEOUT_SECONDS`, và kiểm tra giá trị hữu hạn, dương lúc khởi động. Tránh nhầm `300 ms` thành `300 s`. Không dùng `None` như một cách xử lý cấu hình bị thiếu nếu chính sách yêu cầu mọi lời gọi đều có giới hạn.

**Pool timeout và hàng đợi ứng dụng không trùng nhau.** Ví dụ, một coroutine chờ `asyncio.Semaphore` chưa đến bước xin kết nối HTTP. Pool timeout không đo khoảng đó. Deadline phải bắt đầu trước hàng đợi cục bộ nếu người dùng đã phải chờ từ lúc vào hàng đợi.

Tăng pool khi bị chậm có thể chuyển quá tải sang nhà cung cấp. Trước hết xem có response chưa đóng, mức đồng thời quá lớn, thao tác chậm bất thường hoặc nhiều loại API tranh cùng pool hay không. Trong ví dụ dưới, semaphore giới hạn số lời gọi đang được phép tiến vào client; pool vẫn là lớp bảo vệ tài nguyên mạng riêng.

## Ví dụ hoàn chỉnh: tra cứu danh mục với deadline xuyên suốt

Python 3.11 có `asyncio.timeout_at()` nhận deadline theo đồng hồ của event loop. Phạm vi này dùng cơ chế hủy tác vụ; khi chính nó hết hạn, `TimeoutError` được bắt bên ngoài context. Xem [Python: Timeouts](https://docs.python.org/3.11/library/asyncio-task.html#timeouts).

Kịch bản: một CLI tra cứu sản phẩm `42`, được cấp `1,90 s` cho hàng đợi, HTTP và giải mã; body tối đa `256 KiB`. Sản phẩm đầu ra là chương trình Python 3.11+ sau đây: gọi **một lần GET**, không retry, in danh mục thành công rồi xác minh nhánh deadline đã hết không phát sinh request mới. Cài HTTPX trong môi trường dự án trước khi chạy.

Dữ liệu được cung cấp hoàn toàn trong tiến trình bằng `httpx.MockTransport`; tên miền `.invalid` không được truy cập mạng. Khi triển khai thật, thay transport giả bằng transport mạng và bổ sung cấu hình endpoint, xác thực theo hợp đồng riêng. Fixture này kiểm chứng luồng điều khiển, không mô phỏng các timeout TCP.

```python
import asyncio
import json
from typing import Any

import httpx


class ApiDeadlineExceeded(Exception):
    """Ngân sách của thao tác tích hợp API đã hết."""


class ApiResponseTooLarge(Exception):
    """Body vượt giới hạn tích lũy của ứng dụng."""


MAX_BODY_BYTES = 256 * 1024


def timeout_for(remaining: float) -> httpx.Timeout:
    if remaining <= 0:
        raise ApiDeadlineExceeded("Không còn ngân sách để gọi API")
    return httpx.Timeout(
        connect=min(0.30, remaining),
        read=min(0.60, remaining),
        write=min(0.30, remaining),
        pool=min(0.10, remaining),
    )


async def get_json_before(
    client: httpx.AsyncClient,
    slots: asyncio.Semaphore,
    url: str,
    *,
    deadline: float,
) -> Any:
    loop = asyncio.get_running_loop()
    if deadline <= loop.time():
        raise ApiDeadlineExceeded("Deadline đã hết trước khi xếp hàng")

    try:
        # Bao cả hàng đợi ứng dụng, pool, mạng và đọc body.
        async with asyncio.timeout_at(deadline):
            async with slots:
                remaining = deadline - loop.time()
                phase_timeout = timeout_for(remaining)
                body = bytearray()

                async with client.stream(
                    "GET",
                    url,
                    timeout=phase_timeout,
                ) as response:
                    response.raise_for_status()
                    async for chunk in response.aiter_bytes():
                        if len(body) + len(chunk) > MAX_BODY_BYTES:
                            raise ApiResponseTooLarge("Body lớn hơn 256 KiB")
                        body.extend(chunk)

                # Không chấp nhận kết quả đã muộn sau xử lý đồng bộ.
                if loop.time() >= deadline:
                    raise ApiDeadlineExceeded("Hết ngân sách sau khi đọc body")
                result = json.loads(body)
                if loop.time() >= deadline:
                    raise ApiDeadlineExceeded("Hết ngân sách khi giải mã JSON")
                return result
    except TimeoutError as exc:
        raise ApiDeadlineExceeded("Hết ngân sách toàn thao tác API") from exc


def catalog_fixture(request: httpx.Request) -> httpx.Response:
    if request.method == "GET" and request.url.path == "/v1/catalog/42":
        return httpx.Response(
            200, json={"id": 42, "name": "Sổ tay", "price_vnd": 35000}
        )
    return httpx.Response(404, json={"error": "not_found"})


async def main() -> None:
    calls = 0

    def counted_fixture(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return catalog_fixture(request)

    transport = httpx.MockTransport(counted_fixture)
    limits = httpx.Limits(
        max_connections=20,
        max_keepalive_connections=10,
        keepalive_expiry=15.0,
    )
    default_timeout = timeout_for(1.90)
    slots = asyncio.Semaphore(20)

    # Với CLI, client sống cho cả phiên công việc, không cho từng lần thử.
    async with httpx.AsyncClient(
        transport=transport,
        limits=limits,
        timeout=default_timeout,
        follow_redirects=False,
    ) as client:
        loop = asyncio.get_running_loop()
        # Minh họa lúc thao tác được cấp ngân sách API 1,90 giây.
        deadline = loop.time() + 1.90
        data = await get_json_before(
            client,
            slots,
            "https://catalog.invalid/v1/catalog/42",
            deadline=deadline,
        )
        print("SUCCESS", data)

        # Ngoại lệ biên: hết hạn trước hàng đợi, không gọi transport.
        try:
            await get_json_before(
                client,
                slots,
                "https://catalog.invalid/v1/catalog/42",
                deadline=loop.time() - 0.01,
            )
        except ApiDeadlineExceeded:
            print("EXPIRED_BEFORE_SEND", calls)


if __name__ == "__main__":
    asyncio.run(main())
```

Đầu ra mong đợi khi event loop không bị chặn quá ngân sách minh họa:

```text
SUCCESS {'id': 42, 'name': 'Sổ tay', 'price_vnd': 35000}
EXPIRED_BEFORE_SEND 1
```

Số `1` là tổng request đã đến fixture: nhánh thành công gửi một lần, nhánh đã hết hạn không gửi thêm lần nào. HTTP 404 từ đường dẫn khác vẫn được phân loại bởi `raise_for_status()`, không bị biến thành timeout. `limits` trong client chỉ có hiệu lực quản lý kết nối thực khi dùng transport mạng, không phải bằng chứng kiểm thử pool bằng fixture này.

Cấu trúc `AsyncClient.stream()` và `aiter_bytes()` cho phép đọc dần; context của stream đóng response khi thoát. Client cần được dùng lại thay vì tạo trong vòng lặp nóng. Các cơ chế này được mô tả trong [HTTPX: Async Support](https://www.python-httpx.org/async/).

### Phân tích thiết kế và phạm vi bảo vệ

- Deadline được tính trước khi xin semaphore. Chờ semaphore lâu làm giảm phần thời gian còn lại cho mạng.
- `timeout_for()` được gọi sau khi đã có slot, không dùng ngân sách cũ lúc xếp hàng.
- Vòng đọc body nằm bên trong cùng phạm vi deadline. Không trả một response streaming ra ngoài rồi đọc tiếp mà bỏ qua ngân sách.
- Trần dung lượng là giới hạn phần body ứng dụng tích lũy; không phải bảo đảm tuyệt đối về mọi bộ đệm mạng hay bộ nhớ dùng trong giải nén.
- JSON nhỏ được giải mã đồng bộ. Hai phép kiểm tra thời gian ngăn trả kết quả thành công quá muộn, nhưng không cưỡng chế ngắt được `json.loads()` giữa chừng.
- `follow_redirects=False` làm ví dụ không tự đi tiếp qua redirect. Nếu chính sách khác cho phép redirect, mọi chặng vẫn phải nằm trong deadline cũ, kèm giới hạn số chặng.

Không coi deadline này là đồng hồ cưỡng chế chính xác đến từng mili giây. Bộ hẹn giờ chỉ có cơ hội chạy khi event loop được điều khiển; xử lý đồng bộ dài hoặc dọn tài nguyên có thể làm thời điểm trả quyền điều khiển muộn hơn. Không chặn event loop bằng thư viện HTTP đồng bộ hay vòng tính toán dài. Không nuốt `CancelledError`, không dùng `shield()` chỉ để giữ lời gọi đã hết ngân sách chạy tiếp. Nguyên tắc hủy hợp tác được giải thích trong [Python: Task Cancellation](https://docs.python.org/3/library/asyncio-task.html#task-cancellation).

### Khi có deadline của request cha

Trong handler ASGI, thiết lập deadline yêu cầu từ đầu phần xử lý mà ứng dụng sở hữu. Khi gọi hàm tích hợp, truyền:

```python
loop = asyncio.get_running_loop()
api_deadline = min(request_deadline - 0.25, loop.time() + 1.90)
result = await get_json_before(
    client,
    slots,
    api_url,
    deadline=api_deadline,
)
```

`request_deadline`, `client`, `slots` và `api_url` là các giá trị handler nhận từ ngữ cảnh ứng dụng. Đoạn này thay phần tính deadline ở ví dụ CLI, không phải một chương trình riêng. Nếu cần bao toàn handler, lớp handler cũng có deadline của nó; helper không được cấp thêm thời gian ngoài deadline cha.

Dùng cùng hệ đồng hồ đơn điệu cho `deadline` và `now`. Không trộn `time.time()` với `loop.time()`. Không gửi trực tiếp một số `loop.time()` qua máy khác vì mốc của hai máy không được bảo đảm trùng nhau. Truyền ngân sách còn lại hoặc deadline có giao thức thống nhất, kiểm tra đầu vào và áp giới hạn cục bộ khi nhận.

## Phân loại kết quả, retry và hủy tác vụ

HTTPX có các ngoại lệ riêng `ConnectTimeout`, `ReadTimeout`, `WriteTimeout`, `PoolTimeout`, cùng thuộc `TimeoutException`. `HTTPStatusError` là nhóm khác, phát sinh khi kiểm tra trạng thái phản hồi bằng `raise_for_status()`. Đừng bắt mọi lỗi thành một nhãn “API chậm”. Xem [HTTPX: Exceptions](https://www.python-httpx.org/exceptions/).

| Kết quả quan sát | Diễn giải và hướng xử lý |
| --- | --- |
| `ConnectTimeout` | Xem đường kết nối, độ trễ thiết lập, proxy và vị trí triển khai. |
| `ReadTimeout` | Xem khoảng chờ dữ liệu, độ trễ xử lý phía API và chất lượng mạng. |
| `WriteTimeout` | Xem upload, kích thước dữ liệu và việc bên nhận đọc chậm. |
| `PoolTimeout` | Kiểm tra năng lực client, tải đang chạy và vòng đời response trước khi tăng timeout. |
| `ApiDeadlineExceeded` | Tổng ngân sách đã hết; có thể do nhiều khoảng chờ ngắn cộng lại, không chỉ một pha. |
| Phản hồi HTTP lỗi | Đã có phản hồi; xử lý theo hợp đồng trạng thái HTTP, không gọi nhầm là timeout. |

Tầng tích hợp nên giữ phân loại lỗi kỹ thuật, tầng nghiệp vụ chọn kết quả phù hợp. Một dịch vụ đóng vai trò gateway có thể dùng HTTP 504 cho việc đợi upstream quá hạn; quá tải nội bộ có thể cần 503. Đây là quyết định của hợp đồng ứng dụng, không phải ánh xạ tự động mọi timeout thành một mã duy nhất. CLI nên kết thúc với thông báo ngắn và mã thoát thất bại; worker nền nên ghi nhận lần chạy thất bại thay vì im lặng coi là hoàn tất.

### Retry chỉ được dùng phần thời gian còn lại

Giả sử một thao tác có deadline sau `1,90 s`. Lần thử đầu mất `0,90 s`. Nếu lùi `0,15 s` trước lần thử tiếp thì chỉ còn:

```text
1,90 - 0,90 - 0,15 = 0,85 s
```

Cấp lại `1,90 s` cho lần thứ hai sẽ phá hợp đồng. Một vòng retry đúng phải giữ nguyên deadline, tính lại phần còn lại trước mỗi lần thử và tính cả backoff vào ngân sách. Nếu đang chờ backoff, bản thân khoảng chờ đó cũng phải hủy được theo deadline.

Không retry chỉ vì “vẫn còn thời gian”. Cần đồng thời thỏa mãn:

1. Loại lỗi nằm trong chính sách cho phép thử lại.
2. Nghiệp vụ an toàn khi thử lại, hoặc có cơ chế idempotency được API hỗ trợ đúng.
3. Chưa vượt giới hạn số lần thử.
4. Phần còn lại đủ cho backoff và một lần thử có ích.

Ví dụ, ở mốc `1,50 s`, còn `0,40 s`; nếu backoff cần `0,15 s` và lần thử tối thiểu có ích cần `0,45 s`, không khởi động retry. Hai số sau là chính sách hoạch định, không phải dự báo chắc chắn lần thử sẽ hoàn thành trong `0,45 s`.

Sau read timeout hoặc write timeout, không kết luận rằng server chưa xử lý request. Một yêu cầu tạo đơn có thể đã được nhận dù client không nhận được kết quả. Đối soát hoặc idempotency phải giải quyết trạng thái chưa rõ; kéo dài deadline và gửi lại mù quáng không làm trạng thái rõ hơn. Khi pool đang bão hòa, retry ngay còn có thể làm tăng hàng đợi.

### Deadline không có nghĩa là rollback phía nhà cung cấp

Dừng chờ ở client không bảo đảm công việc đã dừng trên server. Nếu thao tác bên ngoài có tác dụng phụ, cần lưu dấu định danh nghiệp vụ để truy vấn trạng thái hoặc đối soát theo khả năng của API. Deadline bảo vệ tài nguyên và thời gian chờ của ứng dụng, không thay thế giao thức giao dịch.

Nếu tác vụ bị hủy do request cha kết thúc, để tín hiệu hủy truyền xuống. Giải phóng semaphore và response bằng các context manager. Không tách lời gọi thành một background task chỉ để tránh timeout, trừ khi ứng dụng thực sự có quy trình tác vụ nền với trạng thái, chủ sở hữu và cơ chế theo dõi rõ ràng.

## Áp dụng trong các kiểu ứng dụng Python

### Dịch vụ ASGI

Khởi tạo client trong vòng đời ứng dụng, truyền client dùng chung đến handler và đóng khi shutdown. Mỗi yêu cầu có deadline riêng. Mỗi process có pool riêng; chẳng hạn bốn process với `max_connections=20` có thể tạo tổng số kết nối lớn hơn nhiều so với 20. Phải tính cả số instance khi so với hạn mức nhà cung cấp. HTTP/2 có cơ chế ghép nhiều stream trên một kết nối, vì vậy không dùng số kết nối như phép đếm chính xác số request đồng thời trong mọi cấu hình.

Nếu hàng đợi nằm ở reverse proxy hoặc máy chủ trước khi handler bắt đầu, deadline tính tại handler không tự bao quát khoảng chờ đó. Cần phối hợp giới hạn ở tầng nhận request và cách truyền ngân sách trong hạ tầng. Đừng coi timeout của proxy, timeout HTTP client và deadline nghiệp vụ là ba tên gọi cho cùng một thứ.

### WSGI và mã đồng bộ

Bốn timeout theo pha vẫn có ích với `httpx.Client`, nhưng không thể đặt `asyncio.timeout_at()` quanh một lời gọi đồng bộ đang chặn luồng rồi mong nó bị ngắt. Kiểm tra đồng hồ trước và sau giúp không bắt đầu công việc mới hoặc không chấp nhận kết quả muộn; nó không ngắt được lời gọi đang chạy.

Tương tự, chờ kết quả của thread với một thời hạn không đồng nghĩa thread đó đã dừng I/O. Khi cần giới hạn toàn thao tác thật sự, chọn mô hình và thư viện có cơ chế hủy tương thích, hoặc cơ chế cách ly được thiết kế rõ ràng. Vẫn giữ timeout ở lớp I/O; đừng để nhiều thread đã bị bên gọi bỏ chờ tiếp tục chiếm tài nguyên không giới hạn.

### CLI và tác vụ nền

CLI có thể cho ngân sách dài hơn endpoint tương tác nhưng vẫn cần kết thúc rõ ràng khi hết thời gian. Nêu rõ ngân sách bắt đầu từ bước nào: phần tích hợp API hay toàn lệnh gồm cả đọc file và khởi động. Đừng gọi deadline API là “deadline toàn lệnh” nếu các bước khác nằm ngoài phạm vi.

Worker nền thường có thời hạn cho một lần chạy và cho từng API phụ thuộc. Deadline API phải nhỏ hơn thời gian còn lại của lần chạy, có phần dành cho lưu trạng thái và dọn dẹp. Một lần thử thất bại cần được lập lịch lại theo chính sách worker, không phải tự mở vòng retry vô hạn trong hàm HTTP.

## Kiểm thử chính sách thời gian và quan sát khi chạy

Không chỉ kiểm thử trường hợp server hoàn tất nhanh. Chuẩn bị một dịch vụ thử nghiệm hoặc môi trường giả lập có kiểm soát, với các tình huống sau:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Deadline đã qua trước lời gọi | Không gửi request, không chờ slot. |
| Chờ semaphore lâu hơn ngân sách | Deadline kết thúc thời gian chờ dù chưa vào client. |
| Thiết lập kết nối chậm | Nhận đúng loại lỗi hoặc deadline nếu ngân sách hết trước. |
| Server nhận request nhưng không trả dữ liệu | Read timeout hoặc deadline được phân biệt trong thống kê. |
| Dữ liệu tới đều nhưng tổng body rất lâu | Deadline vẫn dừng chờ; read timeout đơn lẻ không được coi là đủ. |
| Bên nhận đọc upload rất chậm | Kiểm tra write timeout bằng đường gọi có body, không chỉ bằng GET. |
| Một kết nối đang bị giữ và pool chỉ có một kết nối | Lời gọi khác có thể gặp pool timeout; sau đó tài nguyên phải được phục hồi. |
| Body vượt `256 KiB` trong ví dụ | Lỗi kích thước, stream được đóng, không báo thành công. |
| Hủy tác vụ trong lúc đọc | Slot được trả, response được đóng, không có tác vụ bị bỏ quên. |
| Retry sau lần đầu chậm | Deadline không bị đặt lại; backoff dùng cùng ngân sách. |

Mock chỉ ném sẵn `ReadTimeout` phù hợp để kiểm tra nhánh xử lý lỗi, không chứng minh transport thực sự áp dụng read timeout. Transport giả hoặc lời gọi nội bộ không có hành vi TCP và connection pool giống môi trường mạng. Những kiểm thử timeout thấp tầng cần đường truyền thử nghiệm thực, có kiểm soát. Không phụ thuộc một IP “chắc sẽ treo” trên Internet vì có nơi từ chối ngay, có nơi bị định tuyến khác.

Khi đo thời gian kiểm thử, dùng đồng hồ đơn điệu và khoảng dung sai hợp lý thay vì khẳng định luôn kết thúc đúng `1,900000 s`. Kiểm tra cả loại lỗi, không trả thành công muộn, không phát sinh request mới sau deadline và không rò rỉ tài nguyên sau nhiều lần hủy. Trường hợp JSON nặng hoặc event loop bị chặn cần được kiểm tra riêng; nó không thể được sửa bằng việc giảm thêm read timeout.

Ở môi trường chạy thật, ghi nhận ít nhất:

- Thời gian toàn thao tác API và số giây còn lại khi bắt đầu.
- Loại timeout, lần thử thứ mấy, số lần retry bị bỏ vì thiếu ngân sách.
- Thời gian chờ hàng đợi cục bộ, mức đồng thời đang dùng và tỷ lệ pool timeout.
- Kích thước response, tỷ lệ thành công, phân phối độ trễ và kết quả sau fallback nếu có.

Đặt tên trường rõ đơn vị như `elapsed_ms`, `remaining_ms`. Ghi tên dịch vụ và mẫu endpoint thay vì token, toàn bộ query string hoặc body nhạy cảm. Độ trễ toàn lời gọi không tự cho biết chính xác thời gian DNS, TLS hay từng lần đọc; muốn tách pha phải dùng đo đạc thích hợp với transport và phiên bản triển khai, không suy diễn từ một bộ hẹn giờ chung.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ đặt `read=0.5` rồi hứa toàn request dưới nửa giây. | Timeout đọc đo khoảng chờ dữ liệu; body nhỏ giọt vẫn kéo dài. | Giữ read timeout để phát hiện im lặng và bọc toàn vòng đọc bằng `timeout_at(deadline)`. |
| Mỗi lần retry đặt `deadline = now + 1.9`. | Ngân sách được gia hạn qua từng lần thử, phá deadline cha. | Tạo deadline một lần ở ngoài; trừ cả hàng đợi và backoff, tính lại thời gian còn lại trước mỗi lần thử. |
| Bắt đầu deadline sau khi lấy semaphore. | Không tính phần người gọi đã chờ trong hàng đợi. | Tính mốc trước khi xếp hàng và đặt `async with slots` bên trong phạm vi deadline. |
| Tăng pool timeout ngay khi có `PoolTimeout`. | Response chưa đóng hoặc tải quá cao tiếp tục giữ tài nguyên, khiến hàng đợi dài hơn. | Đóng stream bằng context manager, kiểm tra mức đồng thời và số kết nối theo process trước khi đổi giới hạn. |
| Dùng `asyncio.timeout_at()` để bao thư viện HTTP đồng bộ. | Event loop bị chặn nên không thể xử lý hủy đúng hạn. | Dùng client async; với WSGI giữ timeout I/O và thiết kế cách ly nếu cần, không coi hết thời hạn chờ thread là thread đã dừng. |
| Sau write/read timeout gửi lại yêu cầu tạo đơn ngay. | Nhà cung cấp có thể đã xử lý, gây tạo trùng dù client chưa thấy kết quả. | Chỉ retry theo hợp đồng idempotency; lưu mã nghiệp vụ và đối soát trạng thái khi chưa rõ kết quả. |

## Bài thực hành

Các bài độc lập, dùng dữ kiện riêng của từng bài; không cần gọi API công cộng.

1. **Cơ bản: phân bổ và tiêu thụ ngân sách.** Endpoint có `3,00 s` từ lúc vào handler, dành `0,30 s` hoàn thiện phản hồi; chuẩn bị đã dùng `0,70 s`. API có trần cục bộ `2,20 s`. Tính ngân sách API được cấp. Sau đó, một lần thử gồm hàng đợi dùng `1,10 s` và backoff dùng `0,20 s`: tính phần còn lại, rồi quyết định có bắt đầu retry cần tối thiểu `0,80 s` hay không. Đầu ra: hai phép tính và một quyết định có lý do.
2. **Biên: body tới đều.** Một thao tác có deadline sau `1,60 s`, read timeout `0,50 s`; fixture luồng JSON hợp lệ dưới `256 KiB`, nhường event loop và phát một chunk mỗi `0,30 s` trong `6 s`. Nêu kết quả mong đợi khi chỉ dùng read timeout và khi dùng thêm deadline. Viết ba điều kiện nghiệm thu về loại lỗi, thời gian có dung sai và đóng stream; không khẳng định fixture chứng minh timeout của socket.
3. **Chẩn đoán hàng đợi và pool.** Một tác vụ được cấp `1,50 s`, phải chờ semaphore `0,80 s`; các trần pool/connect/read/write lần lượt `0,10/0,30/0,60/0,30 s`. Trong một kiểm thử mạng cục bộ riêng, pool chỉ có một kết nối đang bị response streaming giữ, thời gian xử lý upstream không tăng. Tính thời gian còn lại sau semaphore, ghi bốn timeout sẽ truyền vào client, rồi liệt kê ba phép kiểm tra trước khi tăng pool hoặc timeout. Đầu ra phải chỉ rõ lớp nào không được pool timeout bao phủ.
4. **Tổng hợp: bộ kiểm chứng không dùng mạng.** Với `get_json_before()`, thiết kế ba ca độc lập bằng MockTransport và client/semaphore mới cho từng ca: (a) JSON hợp lệ như case study, deadline còn `1,90 s`; (b) deadline đã qua `0,01 s`; (c) body `262145` byte, deadline còn `1,90 s`. Đầu ra: bảng kết quả/ngoại lệ và số lần gọi transport mong đợi; nêu cách kiểm tra slot được trả sau mỗi ca cùng một giới hạn của phép thử này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Ngân sách theo request là `3,00 - 0,70 - 0,30 = 2,00 s`; lấy `min(2,00; 2,20) = 2,00 s`. Sau lần thử và backoff còn `2,00 - 1,10 - 0,20 = 0,70 s`. Không retry cần tối thiểu `0,80 s`, vì không còn một cửa sổ có ích trong deadline cũ.
2. Nếu chỉ xét read timeout, mỗi khoảng `0,30 s < 0,50 s` không vi phạm ngưỡng im lặng nên nó không bảo đảm dừng sau nửa giây. Với deadline, mong đợi `ApiDeadlineExceeded` quanh mốc `1,60 s` và không trả thành công. Ba điều kiện: đúng loại lỗi; thời gian đo bằng đồng hồ đơn điệu trong dải dung sai đã chọn cho môi trường kiểm thử; stream đóng và slot được trả sau hủy. Chẳng hạn có thể chọn dải `1,45–2,00 s` cho bài thử cục bộ không tải, nhưng phải đo để hiệu chỉnh, không coi đó là cam kết môi trường thật. Fixture giả không tự áp read timeout nên cần kiểm thử mạng riêng cho pha đọc.
3. Còn `1,50 - 0,80 = 0,70 s`; bốn timeout vẫn là `pool=0,10`, `connect=0,30`, `read=0,60`, `write=0,30` vì từng trần đều nhỏ hơn phần còn lại. Pool timeout không bao `0,80 s` chờ semaphore; deadline phải bắt đầu trước khoảng này. Kiểm tra response có đóng khi xong/hủy, mức đồng thời có vượt năng lực pool, và nhiều nhóm công việc có tranh cùng pool/giữ kết nối lâu hay không. Trong ca pool mạng riêng, giữ response mở chủ động rồi kiểm tra lời gọi khác gặp `PoolTimeout`; đóng response và xác minh lời gọi tiếp theo lấy được kết nối.
4. Bảng mong đợi: (a) trả object danh mục, transport được gọi `1` lần; (b) `ApiDeadlineExceeded`, transport được gọi `0` lần; (c) `ApiResponseTooLarge`, transport được gọi `1` lần vì `262145 > 256 * 1024`. Với semaphore khởi tạo bằng `1`, sau mỗi ca thử lấy lại slot trong một phạm vi timeout kiểm thử ngắn rồi trả slot; không đọc thuộc tính nội bộ của semaphore. Kiểm tra thêm stream đã đóng sau ca (c). Các ca này kiểm chứng điều kiện đầu vào, chặn kích thước và giải phóng tài nguyên, không chứng minh connect/read/write/pool timeout của mạng thật.

</details>

## Câu hỏi tự kiểm tra

1. Connect timeout khác write timeout ở thời điểm nào trong một lời gọi?
2. Tại sao `min(trần_pha, remaining)` vẫn chưa thay thế được deadline bao ngoài?
3. Nếu client hết deadline, có thể kết luận tác vụ bên nhà cung cấp đã rollback không?
4. Vì sao không được trộn `time.time()` với `loop.time()` hoặc gửi số `loop.time()` sang máy khác như deadline chung?
5. Vì sao deadline async có thể trả quyền điều khiển muộn khi giải mã JSON đồng bộ rất lâu?
6. Khi request cha bị hủy, vì sao không nên nuốt `CancelledError` hoặc dùng `shield()` để giữ lời gọi tiếp tục?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Connect timeout giới hạn chờ thiết lập kết nối; write timeout giới hạn chờ gửi một phần dữ liệu request. Kết nối tái sử dụng có thể bỏ qua bước mở mới nhưng upload vẫn có thể tắc khi bên nhận đọc chậm.
2. Các pha có thể lặp nhiều lần, nhất là đọc/ghi từng chunk; giá trị `remaining` khi tạo cấu hình cũng nhanh chóng cũ đi. Deadline bao ngoài chặn tổng phạm vi, gồm cả hàng đợi và backoff thuộc thao tác.
3. Không. Hủy phía client chỉ dừng chờ theo khả năng hủy hợp tác; server có thể đã nhận và xử lý. Cần idempotency hoặc truy vấn trạng thái/đối soát theo hợp đồng API.
4. Hai đồng hồ không cùng mốc; giờ hệ thống còn có thể bị điều chỉnh. Mốc đơn điệu giữa hai máy cũng không bảo đảm trùng nhau, nên phải truyền ngân sách còn lại hoặc dùng giao thức deadline thống nhất có kiểm tra và giới hạn cục bộ.
5. Timer cần event loop được chạy, còn `json.loads()` đồng bộ không nhường quyền giữa chừng. Kiểm tra đồng hồ sau giải mã ngăn nhận kết quả muộn là thành công, nhưng không ngắt được phần CPU đang chạy.
6. Tín hiệu hủy cần truyền xuống để stream và semaphore được giải phóng. Che hoặc nuốt hủy có thể giữ công việc không còn người chờ, làm tăng tải và khiến các request mới tiếp tục hết ngân sách.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ rõ ngân sách bắt đầu ở đâu, deadline cha và phần dự trữ cuối request trong cấu hình/tài liệu.
- [ ] Tính deadline một lần bằng đồng hồ đơn điệu; không gia hạn khi retry hay chuyển tầng.
- [ ] Cấu hình đủ connect/read/write/pool theo đơn vị giây, kiểm tra giá trị hữu hạn và dương khi khởi động.
- [ ] Bọc hàng đợi ứng dụng, mọi lần thử/backoff và toàn vòng đọc body trong deadline thuộc phạm vi cam kết.
- [ ] Tính lại ngân sách sau hàng đợi; không gửi request hoặc retry mới khi hết thời gian.
- [ ] Có ca kiểm thử dữ liệu nhỏ giọt chứng minh deadline không bị thay bằng read timeout.
- [ ] Đóng response và trả semaphore khi thành công, lỗi HTTP, vượt dung lượng hoặc bị hủy.
- [ ] Dùng lại client và tính tổng pool theo process/instance; có phép thử pool mạng cục bộ phục hồi sau đóng stream.
- [ ] Phân loại bốn timeout và lỗi deadline riêng; không retry tác dụng phụ khi chưa có bảo đảm idempotency.
- [ ] Kiểm tra không trả thành công muộn sau giải mã; ghi elapsed/remaining đúng đơn vị, không ghi token hay body nhạy cảm.

## Ghi nhớ

Điểm cốt lõi khi phát hành một tích hợp API là xác định rõ **được chờ bao lâu ở từng chỗ** và **khi nào toàn thao tác không còn thời gian**. Timeout theo pha giúp chẩn đoán và thoát khỏi điểm tắc; deadline chung giữ lời hứa với bên gọi. Hai lớp phải đi cùng giới hạn đồng thời, vòng đời response đúng và chính sách thử lại có ngân sách.

## Tài liệu tham khảo

- [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/) — Tra định nghĩa và cấu hình connect, read, write, pool theo từng loại chờ.
- [HTTPX: Resource Limits](https://www.python-httpx.org/advanced/resource-limits/) — Tra giới hạn kết nối và tuổi nhàn rỗi của pool; phân biệt chúng với timeout request.
- [HTTPX: Async Support](https://www.python-httpx.org/async/) — Tra vòng đời AsyncClient, streaming và trách nhiệm đóng response.
- [HTTPX: Exceptions](https://www.python-httpx.org/exceptions/) — Tra cây ngoại lệ để tách lỗi timeout theo pha khỏi lỗi trạng thái HTTP.
- [Python 3.11: Coroutines and Tasks](https://docs.python.org/3.11/library/asyncio-task.html#timeouts) — Tra `timeout_at()`, đồng hồ deadline, vị trí bắt `TimeoutError` và cơ chế hủy hợp tác.
