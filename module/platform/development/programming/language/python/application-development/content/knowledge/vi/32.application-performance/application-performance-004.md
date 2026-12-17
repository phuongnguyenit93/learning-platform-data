# Giảm số lần gọi API và sử dụng connection pool hiệu quả

> **Trọng tâm bài học:** Giảm các yêu cầu đọc lặp bằng cách giữ đúng thứ tự đầu ra, phạm vi dữ liệu và thời hạn dùng lại. **Nguyên tắc cốt lõi:** Cache quyết định có cần gửi yêu cầu hay không, còn pool phục vụ những yêu cầu vẫn cần gửi; cả client lẫn response đều cần chủ sở hữu và điểm dọn tài nguyên rõ ràng.

## Mục tiêu học tập

- Phân biệt lượt đọc nghiệp vụ, số request, số kết nối và số công việc đang thực hiện trong một tình huống cụ thể.
- Thiết kế khóa cache theo phạm vi dữ liệu, TTL, giới hạn số mục và đường vô hiệu hóa sau cập nhật.
- Tính số lượt vào handler giả và số cache hit cho các chuỗi đọc nhỏ, kể cả đúng ranh giới hết TTL hoặc khi bị loại mục.
- Xác định nơi tạo, nơi mượn và nơi đóng client/response trong CLI, worker, WSGI và ASGI.
- Giải thích ý nghĩa giới hạn pool và các loại timeout mà không dùng kết quả của mock để suy ra việc tái sử dụng kết nối mạng.

## Bối cảnh và phạm vi

Một màn hình, lệnh CLI hoặc tác vụ nền có thể đọc đi đọc lại cùng một tài nguyên từ API. Tăng số luồng xử lý không sửa được việc gọi thừa. Bài này thuộc chương **Hiệu năng ứng dụng**, tập trung vào hai quyết định riêng biệt trong ứng dụng Python:

- **Có cần gửi yêu cầu không?** Loại bỏ yêu cầu lặp, dùng lại dữ liệu còn hợp lệ, hoặc lấy nhiều tài nguyên qua hợp đồng batch có sẵn.
- **Nếu cần gửi, ai quản lý kết nối?** Dùng client có vòng đời rõ ràng, giải phóng response, giới hạn tài nguyên và đóng client đúng lúc.

Sau bài học, bạn có thể giải thích sự khác nhau giữa cache và pool, thiết kế cache key cùng chính sách hết hạn, đọc đúng cấu hình pool của HTTPX và xác định chủ sở hữu client trong CLI, WSGI, ASGI hoặc worker nền.

Kiến thức cần có: hàm, lớp, context manager, HTTP request/response và xử lý ngoại lệ. Ví dụ dùng cú pháp Python 3.10 trở lên và API của thư viện `httpx`. Đây là tài liệu đọc mã và thiết kế kiểm thử, không phải hướng dẫn chạy tải. **Toàn bộ yêu cầu trong mã đi vào transport giả do bài học tự định nghĩa trong cùng tiến trình; không có API thật, máy chủ lắng nghe hay thông tin đăng nhập.** Không bỏ `MockTransport` hoặc đổi sang đích trực tiếp để làm bài.

## 1. Phân biệt bốn đại lượng trước khi tối ưu

Giả sử một CLI cần các mã `P1, P2, P1, P2` theo đúng thứ tự đó. Cả hai mã đều thuộc cùng danh mục mẫu, dữ liệu được phép dùng lại trong thời hạn ngắn.

| Đại lượng | Ý nghĩa trong tình huống | Cách làm giảm |
| --- | --- | --- |
| Lượt đọc nghiệp vụ | Có bốn vị trí cần hiển thị sản phẩm | Chỉ thay đổi khi yêu cầu nghiệp vụ thay đổi |
| Số HTTP request | Cách ngây thơ gửi bốn yêu cầu | Khử trùng, cache hoặc batch |
| Số kết nối | Tài nguyên vận chuyển phục vụ request | Pool có thể dùng lại kết nối phù hợp |
| Số công việc đang thực hiện | Các thao tác cùng chiếm tài nguyên | Hàng đợi hữu hạn và giới hạn đồng thời |

Pool không làm bốn yêu cầu trở thành hai. Cache hit có thể tránh hẳn một request; pool chỉ giúp phần giao tiếp vẫn phải thực hiện. Chạy đồng thời bốn request vẫn là bốn request, dù thời gian chờ trên đường tới kết quả có thể thay đổi.

Một mô hình chi phí để suy luận, không phải công thức benchmark:

```text
chi phí một lượt đọc
  = tra cứu dữ liệu dùng lại
  + nếu phải gửi: chờ tài nguyên + thiết lập kết nối nếu cần
                + xử lý phía cung cấp + truyền/giải mã dữ liệu
```

Vì vậy nên xử lý theo thứ tự: kiểm tra nhu cầu gọi → giảm việc lặp → giới hạn công việc → quản lý kết nối. Không lấy một con số thời gian trên mock để suy ra độ trễ mạng hoặc lợi ích TLS.

```mermaid
flowchart TD
    A["Nhận danh sách vị trí cần hiển thị"] --> B["Xác định khóa theo tenant và SKU"]
    B --> C{"Có kết quả cache còn hạn?"}
    C -->|Có| D["Dùng lại sản phẩm bất biến"]
    C -->|Không| E["Mượn client từ chủ sở hữu"]
    E --> F["Gọi handler giả trong tiến trình"]
    F --> G{"Response thành công và đúng dữ liệu?"}
    G -->|Có| H["Lưu kết quả với TTL và giới hạn mục"]
    G -->|Không| I["Báo lỗi và không lưu cache"]
    D --> J["Đặt kết quả vào đúng vị trí đầu ra"]
    H --> J
    J --> K["Tiếp tục vị trí còn lại trong danh sách hữu hạn"]
    K -->|Còn| B
    K -->|Hết| L["Rời phạm vi và đóng client"]
    I --> L
```

Sơ đồ mô tả fixture của bài, không có bước mở kết nối thật. Trong nhánh lỗi, chủ sở hữu vẫn dọn client khi ngoại lệ thoát khỏi phạm vi; nếu muốn xử lý lỗi từng mục để tiếp tục thì phải quy định riêng hợp đồng đầu ra.

## 2. Giảm yêu cầu mà vẫn giữ đúng dữ liệu

### 2.1. Khử trùng trong một thao tác

Với danh sách mẫu, chỉ cần lấy `P1` và `P2` một lần rồi ánh xạ kết quả trở lại bốn vị trí. Phải giữ thứ tự và số phần tử đầu ra; dùng `set` rồi trả thẳng danh sách từ tập hợp sẽ làm sai hợp đồng.

Khử trùng trong một thao tác có phạm vi nhỏ: sau khi dựng xong kết quả, bảng tạm có thể bị bỏ. Đây thường là bước dễ kiểm soát hơn một cache dùng chung giữa nhiều request. Điều kiện áp dụng là cùng khóa thực sự có cùng ý nghĩa dữ liệu trong thao tác đó. Không gộp hai lần đọc nếu nghiệp vụ yêu cầu quan sát hai thời điểm khác nhau.

### 2.2. Cache có thời hạn và có giới hạn

Cache giữ **kết quả đã hoàn tất** để lần đọc sau không cần gửi lại. Trước khi viết cache, trả lời đủ các câu hỏi:

1. **Được giữ dữ liệu nào?** Danh mục mẫu khác với số dư hoặc quyền truy cập vừa thay đổi.
2. **Khóa gồm gì?** Ngoài mã sản phẩm có thể cần tenant, người dùng, ngôn ngữ, loại tiền, tập trường và phiên bản biểu diễn.
3. **Dữ liệu có thể cũ bao lâu?** TTL là quyết định nghiệp vụ, không phải con số chọn để biểu đồ đẹp hơn.
4. **Ai làm mất hiệu lực?** Cập nhật thành công có thể xóa khóa liên quan hoặc đổi phiên bản namespace. TTL chỉ là giới hạn thời gian dùng lại, không thay thế việc cập nhật đúng lúc.
5. **Bộ nhớ bị chặn ở đâu?** Giới hạn số mục và, khi payload có kích thước biến đổi lớn, cả dung lượng. Xóa mục hết hạn và có chính sách loại bỏ khi đầy.
6. **Có chia sẻ đối tượng có thể sửa không?** Trả một `dict` trong cache cho nhiều bên có thể khiến một bên làm thay đổi dữ liệu bên khác.

Một khóa chỉ có `product_id` là sai nếu cùng mã trả giá khác nhau theo khách hàng. Đừng đưa token thô vào khóa ghi log. Dùng định danh phạm vi đã được ứng dụng xác thực, đồng thời không chia sẻ dữ liệu vượt quyền. Khi trạng thái đăng nhập hay quyền thay đổi, dữ liệu đã cache phải được xử lý theo cùng ranh giới bảo mật.

Không cache mặc định mọi lỗi. Timeout không chứng minh rằng tài nguyên không tồn tại; lỗi xác thực không phải nội dung dùng chung. Nếu nghiệp vụ cần negative cache cho kết quả không tồn tại, phải chỉ rõ mã lỗi được chấp nhận, thời hạn riêng và cách vô hiệu hóa khi tài nguyên được tạo.

### 2.3. Cache ứng dụng và cache HTTP

Một bảng TTL tự viết không phải bộ cache HTTP đầy đủ. Cache HTTP phải xét chỉ thị và biến thể: `no-store` cấm lưu, `no-cache` yêu cầu xác thực lại trước khi dùng lại; `Vary` ảnh hưởng lựa chọn bản biểu diễn. Xác thực bằng validator như ETag có thể nhận `304 Not Modified`, tiết kiệm nội dung truyền nhưng **vẫn có request**. Xem [RFC 9111, HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).

Ví dụ trong bài chỉ giữ dữ liệu fixture mà chính bài cho phép dùng lại. Khi tích hợp dịch vụ khác, cần tuân thủ hợp đồng dữ liệu và cache của dịch vụ đó; không suy rằng mọi GET đều được phép lưu.

### 2.4. Batch và gộp yêu cầu đang chờ

**Batch** chỉ áp dụng nếu API đã có hợp đồng lấy nhiều mục. Cần xác định giới hạn số mục, thứ tự kết quả, mục bị thiếu và lỗi từng phần. Một request batch chứa hai mục vẫn có thể bị tính chi phí theo hai mục; số HTTP request không đồng nghĩa số đơn vị tính phí. Không tự giả định endpoint hỗ trợ danh sách ID.

**Gộp yêu cầu đang chờ**, thường gọi là single-flight, xử lý tình huống hai tác vụ cùng bỏ lỡ cache của một khóa:

```text
A: cache miss → đăng ký công việc đang chờ cho khóa K → lấy dữ liệu → lưu cache
B: cache miss → thấy công việc K → chờ kết quả đó, không gửi thêm
```

Một thiết kế dùng future theo khóa cần chia sẻ cả kết quả lẫn lỗi, xóa mục đang chờ khi kết thúc và quy định hủy một người chờ có hủy tác vụ dùng chung không. Khóa quá rộng sẽ bắt cả những mã khác nhau chờ nhau. Khóa trong tiến trình không gộp được công việc của tiến trình khác.

`functools.lru_cache` không tự giải quyết tình huống này: dữ liệu cache có thể nhất quán giữa các thread nhưng hàm vẫn có thể bị gọi lặp trước khi lần đầu hoàn thành. Không bọc trực tiếp coroutine bằng cache này để dùng lại đối tượng coroutine. Xem [tài liệu Python về lru_cache](https://docs.python.org/3/library/functools.html#functools.lru_cache).

## 3. Connection pool: ý nghĩa và trách nhiệm vòng đời

### 3.1. Client phải sống đủ lâu để dùng lại

Với transport mạng thông thường, `httpx.Client` hỗ trợ pooling, còn API gọi cấp module không dùng lại kết nối giữa các lần gọi. Một client dùng chung trong phạm vi công việc giúp giữ cơ hội tái sử dụng. Dùng `with` hoặc gọi `close()` khi kết thúc. Xem [HTTPX Clients](https://www.python-httpx.org/advanced/clients/).

Phạm vi đúng không có nghĩa là một biến toàn cục tồn tại vô hạn. Cần chỉ định nơi tạo, những nơi được mượn và nơi đóng:

```text
chủ sở hữu khởi tạo client
    ├── truyền client cho lớp truy cập API
    ├── thực hiện các lượt đọc cần thiết
    └── đợi công việc kết thúc rồi đóng client
```

Hàm được truyền client vào chỉ mượn nó. Nếu hàm đó tự đóng client, phần còn lại của ứng dụng có thể hỏng. Ngược lại, tạo client trong mỗi lần đọc sản phẩm sẽ làm vòng đời quá ngắn.

| Kiểu ứng dụng | Phạm vi sở hữu đề xuất | Điểm kết thúc cần xử lý |
| --- | --- | --- |
| CLI | Một client cho một lần chạy lệnh | Rời context của lệnh, cả khi có lỗi |
| Worker nền | Một client cho vòng đời worker hoặc nhóm việc hữu hạn | Ngừng nhận việc, đợi việc còn lại, đóng client |
| Web đồng bộ/WSGI | Khởi tạo tài nguyên theo vòng đời từng worker process | Theo hook tắt worker của nền tảng triển khai |
| Web bất đồng bộ/ASGI | Một async client thuộc vòng đời ứng dụng trong worker | Kết thúc tác vụ phụ thuộc trước khi thoát lifespan |

Đây là hướng dẫn thiết kế sở hữu, không phải mã cấu hình cho mọi máy chủ. Với mô hình tạo nhiều process, tạo tài nguyên ở worker phù hợp sau bước phân tách process; không giả định socket đang mở được dùng chung an toàn qua các worker. Đổi worker hoặc triển khai lại phải có đường dọn tài nguyên tương ứng.

HTTPX khuyến cáo tránh tạo `AsyncClient` liên tục trong vòng lặp nóng; dùng `async with` hoặc `await client.aclose()`. Stream cần được đóng, nhất là khi quản lý thủ công. Xem [HTTPX Async Support](https://www.python-httpx.org/async/). Với ứng dụng async, không dùng lời gọi HTTP đồng bộ chặn event loop rồi kỳ vọng pool sửa được độ trễ đó.

### 3.2. Đọc đúng các giới hạn

Các tham số sau nói về pool của **transport mạng hỗ trợ pooling**, không phải cache:

| Tham số HTTPX | Ý nghĩa |
| --- | --- |
| `max_connections` | Giới hạn số kết nối cho pool |
| `max_keepalive_connections` | Giới hạn số kết nối keep-alive được giữ |
| `keepalive_expiry` | Thời hạn kết nối keep-alive ở trạng thái nhàn rỗi, đơn vị giây |

Định nghĩa theo [HTTPX Resource Limits](https://www.python-httpx.org/advanced/resource-limits/). `keepalive_expiry` không phải TTL của sản phẩm. Một kết nối còn dùng được không nói rằng dữ liệu đã đọc vẫn còn mới.

Pool không phải bộ giới hạn số request mỗi giây. Giới hạn kết nối cũng không thay thế giới hạn số tác vụ được xếp hàng trong ứng dụng. Nếu tạo công việc không giới hạn rồi để tất cả chờ pool, bộ nhớ và thời gian chờ vẫn có thể tăng.

HTTP/2 có thể ghép nhiều stream trên cùng kết nối; bật hỗ trợ phía client không bảo đảm hai bên dùng HTTP/2. Do đó không suy số request đồng thời chỉ từ số kết nối. Xem [HTTPX HTTP/2 Support](https://www.python-httpx.org/http2/).

Tổng tài nguyên còn phụ thuộc số client và số process. Trong một cấu hình giả định có ba worker, mỗi worker sở hữu một client với trần bốn kết nối, tổng các trần cấu hình là `3 × 4 = 12`. Đây là phép tính giới hạn cấu hình cho giả định đó, không phải số socket đã mở, thông lượng hay đề xuất tăng tài nguyên.

### 3.3. Timeout nào đang báo vấn đề gì?

HTTPX tách `connect` (thiết lập kết nối), `read` (chờ một phần dữ liệu nhận), `write` (chờ gửi một phần dữ liệu) và `pool` (chờ lấy kết nối). `PoolTimeout` không có nghĩa máy chủ đã xử lý chậm; request có thể chưa được gửi. Read timeout không phải hạn chót cho toàn bộ thao tác. Xem [HTTPX Timeouts](https://www.python-httpx.org/advanced/timeouts/).

Hạn chót nghiệp vụ còn bao gồm thời gian chờ trước client, giải mã và xử lý kết quả. Khi gặp chờ pool, kiểm tra response chưa giải phóng, vòng đời client và số công việc dư thừa trước khi cân nhắc đổi giới hạn. Không vô hiệu hóa timeout để che lỗi quản lý tài nguyên.

### 3.4. Response cũng có vòng đời

Với response dạng stream, phải đọc và kết thúc hoặc đóng đúng đường đi, kể cả khi phân tích nội dung phát sinh lỗi hay người gọi hủy thao tác. Một stream bị bỏ quên có thể giữ tài nguyên mà request khác đang cần. Context manager giúp gắn việc dọn response vào phạm vi đọc; đóng client chỉ ở cuối ứng dụng không thay thế việc dọn response từng thao tác.

Đọc toàn bộ response thường đưa dữ liệu vào bộ nhớ. Vì vậy quyết định đọc trọn hay stream còn phải xét kích thước payload, không chỉ số kết nối. Bài này chỉ có JSON fixture rất nhỏ và không dùng manual streaming.

## 4. Sản phẩm mẫu — Ví dụ hoàn chỉnh: cùng đầu ra, ít lượt xử lý giả hơn

### 4.1. Hợp đồng của mô hình

Mã dưới đây chỉ minh họa lệnh CLI đồng bộ với hai sản phẩm, một tenant mẫu và một thread. Hai nhóm so sánh có cache/transport tách biệt. Mỗi transport có chốt tối đa bốn lượt xử lý; vượt giới hạn sẽ dừng bằng lỗi kiểm thử. Không có retry, vòng lặp vô hạn, fallback mạng hoặc transport mạng.

`MockTransport` chuyển request vào handler trả response định trước, thay cho giao tiếp mạng theo [HTTPX Transports](https://www.python-httpx.org/advanced/transports/#mock-transports). Địa chỉ `catalog.invalid` chỉ làm định danh cho request giả; chính tham số `transport` trỏ tới transport giả mới bảo đảm cách xử lý của ví dụ là nội bộ.

Cache có TTL năm đơn vị giây trên đồng hồ giả, tối đa hai mục, loại mục ít được dùng gần đây khi đầy. Đồng hồ giả giúp kiểm tra ranh giới hết hạn mà không ngủ hoặc phụ thuộc giờ máy. Sản phẩm là đối tượng bất biến. Chỉ response thành công, đúng hình dạng mới được lưu.

```python
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable

import httpx


@dataclass(frozen=True)
class Product:
    sku: str
    label: str


@dataclass(frozen=True)
class Entry:
    expires_at: float
    product: Product


class FakeClock:
    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Clock cannot move backwards")
        self.value += seconds


class OwnedMockTransport(httpx.MockTransport):
    def __init__(self) -> None:
        self.calls = 0
        self.was_closed = False
        self.products = {"P1": "So tay", "P2": "But chi"}
        super().__init__(self.reply)

    def reply(self, request: httpx.Request) -> httpx.Response:
        assert not self.was_closed
        assert self.calls < 4, "Exceeded the fixture request budget"
        self.calls += 1
        assert request.method == "GET"
        assert request.url.scheme == "https"
        assert request.url.host == "catalog.invalid"
        assert request.url.path == "/product"
        assert request.headers["X-Tenant"] == "demo"
        sku = request.url.params["sku"]
        if sku not in self.products:
            return httpx.Response(404, json={"error": "not_found"})
        return httpx.Response(
            200, json={"sku": sku, "label": self.products[sku]}
        )

    def close(self) -> None:
        self.was_closed = True
        super().close()


def fetch_product(client: httpx.Client, tenant: str, sku: str) -> Product:
    response = client.get(
        "/product", params={"sku": sku}, headers={"X-Tenant": tenant}
    )
    response.raise_for_status()
    data = response.json()
    if (
        not isinstance(data, dict)
        or data.get("sku") != sku
        or not isinstance(data.get("label"), str)
    ):
        raise ValueError("Invalid product payload")
    return Product(sku=sku, label=data["label"])


class CatalogReader:
    # This cache is deliberately single-threaded and process-local.
    def __init__(
        self,
        client: httpx.Client,
        clock: Callable[[], float],
        ttl: float = 5.0,
        max_entries: int = 2,
    ) -> None:
        if ttl <= 0 or max_entries < 1:
            raise ValueError("Invalid cache bounds")
        self.client = client  # borrowed; this class does not close it
        self.clock = clock
        self.ttl = ttl
        self.max_entries = max_entries
        self.cache: OrderedDict[tuple[str, str], Entry] = OrderedDict()

    def get(self, tenant: str, sku: str) -> Product:
        key = (tenant, sku)
        cached = self.cache.get(key)
        if cached is not None:
            if self.clock() < cached.expires_at:
                self.cache.move_to_end(key)
                return cached.product
            del self.cache[key]

        product = fetch_product(self.client, tenant, sku)
        # Start TTL after a successful fetch, not before it.
        self.cache[key] = Entry(self.clock() + self.ttl, product)
        self.cache.move_to_end(key)
        while len(self.cache) > self.max_entries:
            self.cache.popitem(last=False)
        return product

    def invalidate(self, tenant: str, sku: str) -> None:
        self.cache.pop((tenant, sku), None)


def example() -> None:
    requested = ("P1", "P2", "P1", "P2")

    baseline_transport = OwnedMockTransport()
    with httpx.Client(
        transport=baseline_transport,
        base_url="https://catalog.invalid",
        trust_env=False,
        follow_redirects=False,
    ) as baseline_client:
        baseline = [
            fetch_product(baseline_client, "demo", sku) for sku in requested
        ]
    assert baseline_transport.calls == 4
    assert baseline_transport.was_closed
    assert baseline_client.is_closed

    clock = FakeClock()
    cached_transport = OwnedMockTransport()
    with httpx.Client(
        transport=cached_transport,
        base_url="https://catalog.invalid",
        trust_env=False,
        follow_redirects=False,
    ) as cached_client:
        reader = CatalogReader(cached_client, clock)
        result = [reader.get("demo", sku) for sku in requested]
        assert result == baseline
        assert cached_transport.calls == 2
        assert len(reader.cache) == 2

        clock.advance(5.0)
        assert reader.get("demo", "P1") == Product("P1", "So tay")
        assert cached_transport.calls == 3

    assert cached_transport.was_closed
    assert cached_client.is_closed


# Intentionally no example() call or network entry point in this listing.
```

### 4.2. Đọc kết quả kỳ vọng, không coi là kết quả chạy

Theo luồng mã, các kiểm tra được thiết kế để cho thấy:

| Điểm đối chiếu | Không có cache | Có cache |
| --- | --- | --- |
| Bốn lượt đọc ban đầu | Bốn lượt vào handler | Hai lượt vào handler |
| Thứ tự và giá trị đầu ra | `P1, P2, P1, P2` | Giống hoàn toàn |
| Đọc `P1` đúng thời điểm hết TTL | Không thuộc nhóm so sánh | Thêm một lượt, tổng thành ba |
| Khi rời phạm vi chủ sở hữu | Client và transport được đóng | Client và transport được đóng |

Trong nhóm bốn lượt ban đầu, số request giả giảm `(4 - 2) / 4 = 50%`; hit ratio là `2 / 4 = 50%`. Lượt sau khi hết TTL là kiểm tra bổ sung, không được trộn vào mẫu bốn lượt rồi vẫn báo hit ratio cũ. Toàn bộ ví dụ có bảy lượt xử lý giả theo luồng dự kiến, không phải bảy kết nối.

Các con số trên là **kỳ vọng suy ra từ mã, chưa phải số liệu thực thi**. `was_closed` chứng minh đường gọi dọn transport giả trong thiết kế kiểm tra, không chứng minh socket đã được giải phóng ngoài mạng. Ví dụ không kiểm chứng DNS, TLS, keep-alive, pool timeout, thông lượng hoặc việc dùng lại kết nối TCP. `MockTransport` không sử dụng pool kết nối mạng; thêm `httpx.Limits` vào client giả cũng không biến nó thành phép đo pool.

### 4.3. Những giới hạn có chủ ý

- Cache trong ví dụ không an toàn cho truy cập đồng thời. Không đưa nguyên lớp này vào nhiều thread WSGI hoặc nhiều coroutine rồi giả định có single-flight.
- `tenant` được truyền từ fixture tin cậy. Trong ứng dụng thật, phạm vi phải đến từ bước xác thực/ủy quyền, không phải tùy ý chấp nhận một header bên ngoài.
- Đồng hồ thật cho TTL trong tiến trình nên đo thời gian trôi qua, chẳng hạn `time.monotonic`, không phụ thuộc việc chỉnh giờ lịch. Không lưu mốc monotonic để chia sẻ giữa máy hoặc sau khi khởi động lại.
- Số mục được chặn nhưng kích thước từng mục chưa được chặn vì fixture chỉ có chuỗi ngắn. Dữ liệu lớn cần ngân sách bộ nhớ riêng.
- Mục hết hạn được loại khi đọc lại; mục không được đọc lại có thể còn trong bảng tới khi bị đẩy ra. Giới hạn hai mục vẫn chặn số lượng tồn tại.
- Không lưu lỗi vì `raise_for_status`, giải mã JSON và kiểm tra dữ liệu đều xảy ra trước phép gán cache. Đây không phải cơ chế retry.

### 4.4. Phân tích thiết kế và nhánh ngoại lệ

Sản phẩm đầu-cuối là hàm `example()` cùng các lớp hỗ trợ ở trên: nhận chuỗi yêu cầu cố định, tạo hai nhóm fixture độc lập, tạo danh sách `Product` theo đúng thứ tự rồi kiểm tra số lượt xử lý và đường đóng tài nguyên. Đầu ra nghiệp vụ của cả hai nhóm là `Product("P1", "So tay"), Product("P2", "But chi"), Product("P1", "So tay"), Product("P2", "But chi")`; mã không in báo cáo hay khởi động ứng dụng.

Ba lựa chọn thiết kế cần giữ khi đọc hoặc sửa sản phẩm:

1. **Truyền client và đồng hồ vào lớp đọc:** `CatalogReader` chỉ mượn client, không tự tạo hay đóng nó. Chủ sở hữu dùng `with` cho cả đường thành công lẫn ngoại lệ; đồng hồ giả làm ranh giới `5.0` xác định được mà không cần chờ.
2. **Chỉ cache sản phẩm bất biến, hợp lệ:** Khóa `(tenant, sku)` tách phạm vi, còn `Product` đóng băng tránh sửa nhầm đối tượng dùng chung. Kiểm tra HTTP và payload diễn ra trước khi ghi cache, nên một lần đọc lỗi không tạo dữ liệu dùng lại giả.
3. **Tách ngân sách và phạm vi so sánh:** Hai transport độc lập giúp đối chiếu bốn lượt đọc với bốn lượt đọc, không lẫn trạng thái cache. TTL và giới hạn hai mục ràng buộc độ mới và số mục theo hai chiều khác nhau; chốt bốn lượt mỗi transport ngăn biến ví dụ thành vòng gọi không giới hạn.

**Nhánh ngoại lệ độc lập:** Với một fixture mới, đọc SKU `P404` dưới tenant `demo` hai lần và bắt `httpx.HTTPStatusError` riêng ở từng lần trong cùng phạm vi `with`. Handler trả 404 ở mỗi lần; kỳ vọng suy luận là hai lượt xử lý, hai lỗi và không có mục `(demo, P404)` trong cache, vì ngoại lệ xảy ra trước phép gán. Nếu không bắt lỗi lần đầu, thao tác kết thúc ngay với một lượt xử lý và `with` vẫn đóng client; không được vừa giả định lỗi thoát ra ngoài vừa đếm cả lần đọc thứ hai.

Trường hợp biên thành công đã nằm trong sản phẩm: ở đúng `clock == expires_at`, điều kiện `<` không còn đúng nên phải lấy lại dữ liệu. Những nhánh này chỉ là đặc tả để đọc mã, không phải báo cáo rằng bài đã được chạy.

## 5. Chuyển tư duy sở hữu sang async mà không đổi sang mạng thật

Ví dụ ngắn sau độc lập với ví dụ CLI. Hai lượt đọc logic trong một phạm vi dùng chung một `AsyncClient`. Nó minh họa cách mượn và đóng client, **không** minh họa cache hay chứng minh pool hoạt động. Handler chỉ trả hai response nhỏ và chặn lượt thứ ba.

```python
import httpx


async def async_scope_example() -> None:
    calls = 0

    async def reply(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        assert calls < 2
        calls += 1
        assert request.url.host == "catalog.invalid"
        assert request.method == "GET"
        assert request.url.path == "/product"
        sku = request.url.params["sku"]
        assert sku in {"P1", "P2"}
        return httpx.Response(200, json={"sku": sku})

    transport = httpx.MockTransport(reply)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="https://catalog.invalid",
        trust_env=False,
        follow_redirects=False,
    ) as client:
        for sku in ("P1", "P2"):
            response = await client.get("/product", params={"sku": sku})
            response.raise_for_status()
            assert response.json()["sku"] == sku
    assert calls == 2
    assert client.is_closed


# Listing only: no event loop is started here.
```

Trong một ứng dụng ASGI, ranh giới tương đương là lifespan thay vì tạo client ngay trong từng handler. Trong một worker async, ranh giới tương đương là vòng đời worker. Nếu giao client cho task nền, chủ sở hữu phải quản lý task đó và đợi nó kết thúc hoặc hủy/dọn nó trước khi đóng client. Tránh để task còn chạy dùng client đã đóng.

Chia sẻ client còn đồng nghĩa chia sẻ cấu hình và trạng thái liên quan. Đừng sửa headers xác thực hoặc cookies dùng chung theo từng người dùng khi các tác vụ có thể xen kẽ. Đặt dữ liệu theo request ở cấp request hoặc tách phạm vi client khi cần cách ly. Cache và client có thể có phạm vi khác nhau; dùng cùng client không buộc phải dùng chung cache.

## 6. Đánh giá hiệu quả và xử lý lỗi theo bằng chứng

### 6.1. Các số cần tách riêng

Để đánh giá một thay đổi, ghi rõ một thao tác nghiệp vụ và dữ liệu đầu vào cố định. Với fixture của bài, đối chiếu số lần handler được gọi và tính đúng của đầu ra là đủ; không cần gửi thêm yêu cầu để tạo tải.

| Nhóm thông tin | Câu hỏi cần trả lời |
| --- | --- |
| Đúng nghiệp vụ | Thứ tự, số mục, phân quyền và độ mới có còn đúng không? |
| Số request | Có bao nhiêu lượt đọc logic, cache hit, miss và lượt gửi thực sự? |
| Phạm vi thống kê | Cache lạnh hay ấm, một thao tác hay cả vòng đời, trước hay sau hết TTL? |
| Quản lý tài nguyên | Ai mở/đóng client, ai kết thúc response, có task mồ côi không? |
| Sự cố trong ứng dụng được phép quan sát | Lỗi ở tra cứu cache, chờ pool, giao tiếp hay giải mã? |

Không ghi token, nội dung riêng tư hoặc toàn bộ query nhạy cảm vào log. Số liệu tổng hợp theo tên thao tác thường hữu ích hơn nhãn theo từng ID người dùng có số lượng giá trị không giới hạn.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Kết luận hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- | --- |
| Cache hit cao nhưng người dùng thấy dữ liệu sai | Coi tối ưu là thành công chỉ vì hit ratio tăng | Khóa thiếu phạm vi hoặc dữ liệu chưa được vô hiệu hóa có thể trả nhầm giá trị, thậm chí vượt quyền | Bổ sung các chiều dữ liệu thực sự khác nhau vào key; kiểm tra tenant cùng SKU, đúng mốc TTL và thao tác `invalidate` sau cập nhật |
| Nhiều `PoolTimeout` | Luôn phải tăng pool hoặc tắt timeout | Stream chưa đóng hoặc quá nhiều công việc chờ có thể giữ tài nguyên; tăng trần che lỗi thay vì sửa vòng đời | Đóng stream bằng context manager ở cả nhánh lỗi, xác định giới hạn công việc đang chờ và kiểm tra nơi đóng client trước khi đánh giá cấu hình pool |
| Dùng client chung nhưng số request không giảm | Kết luận pool không có tác dụng | Pool không khử trùng yêu cầu; bốn lần đọc vẫn có thể gửi bốn request | Tách bộ đếm lượt đọc và request; với fixture bốn lượt, dùng cache hợp lệ để đạt hai lượt vào handler mà vẫn giữ bốn vị trí kết quả |
| Mock phản hồi rất nhanh | Suy ra mạng sẽ nhanh tương tự hoặc pool tái sử dụng TCP | Mock không có DNS, TLS hay chi phí vận chuyển; thời gian mock không phải bằng chứng về socket | Chỉ báo cáo số lượt handler và đường đóng client của fixture; ghi rõ chưa kiểm chứng pooling mạng, không thêm tải hoặc đổi sang đích thật để làm bài |
| Chạy async nhưng có lời gọi đồng bộ chặn lâu | Cho rằng pool quá nhỏ | Lời gọi đồng bộ có thể chặn event loop, khiến tác vụ khác không tiến triển | Ở đường HTTP async, mượn `AsyncClient` thuộc lifespan/worker và `await` lời gọi; giữ nguyên transport giả khi mô tả kiểm thử của bài |
| Nhiều worker cùng miss cache | Coi cache bị lỗi hoặc dùng khóa trong một process để bảo vệ mọi worker | Mỗi process có bộ nhớ riêng, nên mỗi cache có thể lạnh độc lập; khóa nội bộ không gộp được công việc liên tiến trình | Ghi rõ chủ sở hữu cache theo process và cách vô hiệu hóa; chỉ thiết kế kho chia sẻ/cơ chế phối hợp riêng khi nghiệp vụ thực sự cần, không giả định cache hiện tại đã chia sẻ |

Khi nguồn cung cấp báo lỗi hoặc quá tải, giảm công việc không cần thiết, dừng đúng hạn và báo lỗi có nghĩa. Retry không kiểm soát làm tăng số request và có thể nhân đôi thao tác ghi. Tính idempotent phải dựa trên hợp đồng phương thức/thao tác, không dựa vào việc client chưa nhận được response. Xem [RFC 9110, Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2). Bài này không triển khai retry hoặc cách vượt giới hạn dịch vụ.

## Bài thực hành

Chỉ dùng dữ liệu và transport giả trong bài. Không cần chạy các ví dụ để hoàn thành phần suy luận. Mỗi biến thể phải bắt đầu với fixture mới và ngân sách tối đa bốn lượt vào handler, không cộng dồn các ca.

### Đề bài

1. Với cache mới, tenant `demo`, đồng hồ ở `0`, đọc `P1, P1, P2, P1`. Tính số lượt vào handler, số hit và ghi thứ tự SKU trong đầu ra. Đầu ra có mất các vị trí lặp không?
2. Dùng fixture mới có TTL `5.0`; đọc `P1` lúc `0`, đọc lại lúc `4.9`, rồi lúc `5.0`. Theo điều kiện `< expires_at`, đánh dấu hit/miss từng lần, tính tổng lượt handler và mốc hết hạn mới sau lần đọc cuối.
3. Với fixture mới, `max_entries=1` và đồng hồ giữ ở `0`, lần lượt đọc `P1, P2, P1`. Ghi khóa còn trong cache sau mỗi bước và tổng số lượt vào handler. Vì sao TTL chưa hết vẫn có miss?
4. Bắt đầu từ cache rỗng, cache `P1`, gọi `invalidate("demo", "P1")`, rồi đọc `P1` lần nữa ở cùng thời điểm `0`. Ghi số lượt vào handler và chủ thể đóng client. Việc xóa khóa có buộc đóng client không?
5. Thiết kế một fixture lỗi mới cho hai lần đọc `P404` dưới tenant `demo`, bắt lỗi HTTP riêng từng lần để tiếp tục được. Ghi tổng lượt handler, loại lỗi và số mục cache cuối ca. Kỳ vọng lỗi có được giữ trong cache hiện tại không? Không tái sử dụng transport đã tiêu hết ngân sách.
6. Đề xuất kiểm tra cho hai tenant tin cậy có cùng SKU `P1` nhưng nhãn khác: `demo` trả `So tay`, `other` trả `Giay`. Đọc `demo/P1, other/P1, demo/P1` ở thời điểm `0` trên cache mới. Mô tả hợp đồng fixture cần đổi, ba nhãn đầu ra và số lượt handler kỳ vọng. Vì sao chỉ thêm tenant vào chuỗi log không giải quyết rò dữ liệu? Giữ mọi xử lý trong fixture nội bộ, tối đa bốn lượt và không chỉ nới assertion tenant.
7. Một người cấu hình `limits=httpx.Limits(max_connections=1)` trên client dùng `MockTransport`, thấy hai lượt đọc đều thành công và kết luận pool dùng lại đúng một TCP connection. Viết hai phần: điều gì có thể kết luận từ fixture và bằng chứng nào đang thiếu. Không đề xuất gọi mạng thật hay tăng số lượt để chứng minh.

<details>
<summary>Đáp án gợi ý cho bảy bài thực hành</summary>

1. Hai lượt vào handler, hai hit, vẫn bốn vị trí kết quả theo thứ tự `P1, P1, P2, P1`. Cache không làm thay đổi thứ tự gọi của danh sách đầu ra.
2. Lần `0` là miss, `4.9` là hit; đúng `5.0` mục đã hết hạn nên có request giả thứ hai. TTL mới tính từ lần lấy thành công sau đó, nên với đồng hồ giữ ở `5.0`, `expires_at` mới bằng `10.0`.
3. Ba lượt. Khóa còn lại lần lượt là `(demo, P1)`, `(demo, P2)`, `(demo, P1)`. Sau khi lấy `P2`, `P1` bị loại vì giới hạn dung lượng; còn mới không bảo đảm còn nằm trong cache.
4. Hai lượt lấy thành công trong toàn ca. Vô hiệu hóa cache không cần đóng client; dữ liệu và kết nối có vòng đời khác nhau. Chủ sở hữu đóng client khi rời `with`, không phải lớp `CatalogReader` đang mượn client.
5. Hai lượt vào handler, hai `httpx.HTTPStatusError` được chuyển tới người gọi, không có mục cache cho mã đó, nên cache cuối ca có 0 mục. Transport hiện tại đã có nhánh trả 404 cho mã không tồn tại; vì `raise_for_status()` xảy ra trước ghi cache nên lỗi không được lưu.
6. Cần fixture thực sự phân biệt tenant và xác nhận phạm vi được phép đọc, thay vì chỉ nới assertion: bảng dữ liệu có thể dùng khóa `(tenant, sku)` với đúng hai cặp đã cho; handler chỉ chấp nhận hai tenant tin cậy đó và tra đúng cặp. Ba nhãn kỳ vọng là `So tay, Giay, So tay`, tổng hai lượt handler vì lần đọc thứ ba hit cache. Khóa cache phải phân biệt tenant để không trả nhầm dữ liệu trước khi handler có cơ hội kiểm tra; thêm tenant vào log không thay đổi phép tra cứu cache.
7. Mock không tạo TCP connection và không thực thi pool mạng. Kết quả chỉ cho thấy đường gọi handler giả; ý nghĩa các tham số pool phải đọc từ tài liệu chính thức, không suy từ ca này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một request batch chứa hai mục không nhất thiết có chi phí tính phí bằng một mục?
2. `no-store` và `no-cache` khác nhau thế nào? Nhận `304 Not Modified` có nghĩa là không gửi request không?
3. Vì sao không thể lấy `keepalive_expiry` làm thời hạn hợp lệ của một giá sản phẩm trong cache?
4. Vì sao cache kết quả đã hoàn tất chưa đủ ngăn hai tác vụ cùng miss gửi trùng? `lru_cache` có bảo đảm single-flight không?
5. Hàm nhận client được truyền vào có nên tự đóng client không? Nếu một task nền vẫn đang dùng client khi chủ sở hữu kết thúc thì phải xử lý gì?
6. `PoolTimeout` khác read timeout ở giai đoạn nào? Vì sao read timeout không tự tạo hạn chót cho cả thao tác nghiệp vụ?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Hợp đồng có thể tính theo số mục, không theo số HTTP request. Batch giảm số lần gửi ở lớp HTTP nhưng không tự thay đổi đơn vị tính phí hoặc giới hạn số mục của dịch vụ.
2. `no-store` cấm lưu; `no-cache` yêu cầu xác thực lại trước khi dùng lại nội dung đã lưu. `304` là response của một request xác thực lại, nên có thể giảm nội dung truyền nhưng không giảm request đó về không.
3. `keepalive_expiry` chi phối thời gian giữ kết nối nhàn rỗi; độ mới của giá là quyết định dữ liệu/nghiệp vụ. Một socket còn dùng được không làm giá cũ trở nên hợp lệ.
4. Trước khi lần lấy đầu tiên hoàn tất, chưa có kết quả cache để tác vụ thứ hai dùng lại. Cần cơ chế theo dõi công việc đang chờ theo khóa nếu muốn gộp trường hợp đó; `lru_cache` có thể gọi hàm lặp trước khi kết quả đầu tiên được lưu nên không bảo đảm single-flight.
5. Không, bên mượn không sở hữu quyền kết thúc tài nguyên dùng chung. Chủ sở hữu phải đợi task kết thúc hoặc hủy và dọn task phụ thuộc trước khi đóng client, tránh task dùng một client đã đóng.
6. `PoolTimeout` xảy ra khi chờ lấy kết nối từ pool, nên request có thể chưa gửi; read timeout giới hạn thời gian chờ một phần dữ liệu nhận. Toàn thao tác còn có hàng đợi trước client, giải mã và xử lý, vì vậy cần xác định hạn chót nghiệp vụ riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Chốt danh sách đầu vào hữu hạn và kiểm tra đầu ra giữ đủ thứ tự, số mục và vị trí lặp.
- [ ] Xác nhận dữ liệu fixture được phép dùng lại; với tích hợp khác phải đối chiếu hợp đồng cache trước khi lưu.
- [ ] Đưa mọi chiều ảnh hưởng bản biểu diễn và ranh giới quyền vào khóa cache, không ghi token thô vào log.
- [ ] Quy định TTL, điều kiện hết hạn đúng tại biên và thao tác vô hiệu hóa sau cập nhật thành công.
- [ ] Giới hạn số mục cache; ghi rõ giới hạn bộ nhớ bổ sung cần thiết nếu không còn dùng payload nhỏ của fixture.
- [ ] Kiểm tra HTTP status, JSON và hình dạng dữ liệu trước khi lưu; nhánh 404/lỗi không để lại mục cache ngoài chính sách.
- [ ] Chỉ định chủ sở hữu client và bảo đảm bên mượn không tự đóng; response dạng stream có đường đóng riêng khi lỗi hoặc hủy.
- [ ] Trong thiết kế async, kết thúc hoặc hủy/dọn các task phụ thuộc trước khi đóng client, không dùng HTTP đồng bộ chặn event loop.
- [ ] Giữ transport giả nội bộ, fixture mới cho từng ca và ngân sách tối đa bốn lượt mỗi transport; không tạo máy chủ, gọi API thật hay triển khai retry.
- [ ] Tách số request, số kết nối và cache hit theo cùng phạm vi thống kê; không dùng kết quả mock để tuyên bố pooling, thông lượng hoặc độ trễ mạng.

## Kết luận

Giảm số lần gọi bắt đầu từ hiểu dữ liệu có cần đọc lại hay không. Cache cần khóa đúng, thời hạn đúng và bộ nhớ hữu hạn; khử trùng phải giữ nguyên đầu ra. Pool dành cho những request vẫn cần gửi, với chủ sở hữu client rõ ràng và đường dọn response/client đầy đủ. Trong bài này, mô hình giả chỉ cho phép đối chiếu tính đúng, số request và vòng đời ở mức mã; không có kết quả nào được dùng để tuyên bố hiệu năng của mạng thật.

## Tài liệu tham khảo

- [HTTPX — Clients](https://www.python-httpx.org/advanced/clients/): Tra cứu phạm vi sử dụng client, tái sử dụng kết nối với transport mạng và việc đóng tài nguyên bằng context manager.
- [HTTPX — Resource Limits](https://www.python-httpx.org/advanced/resource-limits/): Tra cứu ý nghĩa `max_connections`, `max_keepalive_connections` và `keepalive_expiry` của pool.
- [HTTPX — Timeouts](https://www.python-httpx.org/advanced/timeouts/): Phân biệt connect, read, write và pool timeout để không quy mọi thời gian chờ về máy chủ chậm.
- [HTTPX — Transports: Mock transports](https://www.python-httpx.org/advanced/transports/#mock-transports): Tra cứu cách gắn handler giả thay giao tiếp mạng; dùng để xác định đúng phạm vi kiểm chứng của ví dụ.
- [HTTPX — Async Support](https://www.python-httpx.org/async/): Tra cứu vòng đời `AsyncClient`, cách đóng client/response và lưu ý không tạo client liên tục trong vòng lặp nóng.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Tra cứu chỉ thị cache, lựa chọn bản biểu diễn và xác thực lại; đối chiếu sự khác biệt giữa cache HTTP và bảng TTL ứng dụng.
