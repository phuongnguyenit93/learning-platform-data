# Quản lý session, connection pool, vòng đời client và việc đóng response hoặc luồng dữ liệu

> **Trọng tâm bài học:** Thiết kế rõ ai tạo, ai mượn và ai đóng client, response cùng luồng dữ liệu khi tích hợp API trong CLI, web và worker Python. **Nguyên tắc cốt lõi:** Vòng đời client phải bao ngoài mọi response đang sử dụng nó; đọc hết hoặc đóng response trên cả nhánh thành công, lỗi và dừng sớm trước khi thu dọn client.

## Mục tiêu học tập

- Phân biệt trách nhiệm của request, response, client/session và connection pool.
- Thiết kế phạm vi sở hữu client cho CLI, worker đồng bộ và ứng dụng ASGI.
- Áp dụng context manager để đóng response streaming khi đọc hết, dừng sớm hoặc gặp ngoại lệ.
- Tính ngân sách kết nối theo số worker và phân biệt pool limit, semaphore, rate limit, deadline.
- Kiểm chứng đường thu dọn tài nguyên bằng ca thử HTTP lỗi, lỗi xử lý body và dừng ứng dụng.

Một công cụ dòng lệnh có thể gọi API vài lần rồi thoát. Dịch vụ web hoặc worker tác vụ nền có thể gọi cùng API hàng triệu lần trong nhiều ngày. Đoạn mã lấy được JSON trong cả hai trường hợp chưa chắc có cùng thiết kế tài nguyên phù hợp. Tạo client quá thường xuyên làm mất cơ hội tái sử dụng kết nối; giữ response streaming quá lâu có thể làm những yêu cầu khác hết chỗ trong pool.

Trong phát triển ứng dụng Python, tích hợp API cần được đặt trong vòng đời thực của chương trình: ai khởi tạo client, ai được mượn nó, khi nào response hết được sử dụng, và điều gì xảy ra khi có lỗi hoặc hủy tác vụ. Bài này tập trung vào các quyết định đó với Requests và HTTPX. Các URL có miền `.invalid` trong ví dụ là địa chỉ minh họa, cần thay bằng API thử nghiệm được phép truy cập. Những con số cấu hình là điểm bắt đầu để giải thích, không phải cấu hình sản xuất áp dụng cho mọi hệ thống.

## 1. Phân biệt bốn lớp tài nguyên

| Thành phần | Vai trò | Vòng đời thường phù hợp |
| --- | --- | --- |
| Request | Mô tả một lần gọi: phương thức, URL, header, body | Một lần gửi |
| Response | Chứa trạng thái, header và quyền đọc body trả về | Cho đến khi xử lý xong hoặc chủ động dừng đọc |
| Client hoặc session | Cấu hình chung và cơ chế gửi nhiều request | Một phiên công việc hoặc vòng đời worker |
| Connection pool | Quản lý các kết nối có thể tái sử dụng của client | Đi cùng client/transport sở hữu nó |

Ở đây, `requests.Session` là session HTTP, không phải phiên giao dịch cơ sở dữ liệu và cũng không đồng nghĩa với phiên đăng nhập của người dùng. Session có thể lưu cookie và cấu hình; bên dưới nó có cơ chế pooling. Vì thế, việc chọn phạm vi session vừa ảnh hưởng hiệu năng vừa ảnh hưởng sự cô lập trạng thái. [Requests: Session Objects](https://requests.readthedocs.io/en/stable/user/advanced/#session-objects).

### Kết nối được mượn, không được cấp vĩnh viễn cho request

Có thể hình dung đường đi của một yêu cầu HTTP/1.1 như sau:

```mermaid
flowchart TD
    A["Client còn sống"] --> B["Mượn kết nối từ pool hoặc mở mới"]
    B --> C["Gửi request và nhận header"]
    C --> D["Đọc body trong phạm vi response"]
    D --> E{"Đọc hết body?"}
    E -->|Có| F["Hoàn tất response; có thể tái sử dụng kết nối"]
    E -->|Dừng sớm hoặc lỗi| G["Đóng response; có thể phải bỏ kết nối cũ"]
    F --> H["Giải phóng chỗ cho lần gọi kế tiếp"]
    G --> H
    H --> I{"Còn công việc?"}
    I -->|Có| B
    I -->|Không| J["Đóng client sau mọi response"]
```

“Tái sử dụng được” không có nghĩa “chắc chắn luôn dùng đúng socket đó”. Máy chủ, proxy, thời gian nhàn rỗi hoặc lỗi mạng có thể khiến kết nối phải thay mới. Ứng dụng nên dùng API của thư viện để quản lý tài nguyên thay vì giữ socket riêng.

Pool thường phân biệt đích theo tổ hợp như scheme, host và port; cấu hình proxy, TLS hoặc transport cũng có thể tạo ranh giới riêng. Hai URL khác đường dẫn trên cùng đích có thể hưởng lợi từ cùng pool. Hai máy chủ khác nhau không mặc nhiên dùng chung một kết nối.

HTTP/2 có thể ghép nhiều luồng trên một kết nối. Vì vậy, số kết nối TCP không luôn bằng số request đang chạy. Tuy nhiên, mỗi response vẫn cần hoàn tất hoặc được đóng đúng cách. Bật HTTP/2 ở client cũng chưa bảo đảm phía đối tác sẽ thương lượng được HTTP/2. [HTTPX: HTTP/2 Support](https://www.python-httpx.org/http2/).

### Đóng response và đóng client là hai trách nhiệm khác nhau

- Hoàn tất hoặc đóng **response** kết thúc quyền sử dụng body của một lần gọi.
- Đóng **client** thu dọn tài nguyên chung mà client quản lý sau khi các công việc dùng nó đã kết thúc.
- Không đóng client dùng chung ở cuối mỗi hàm nghiệp vụ.
- Không trông chờ việc đóng client cuối ngày sẽ bù cho hàng nghìn response streaming bị bỏ quên trong ngày.

Quy tắc dễ kiểm tra là: **vòng đời client bao ngoài vòng đời mọi response còn đang được xử lý bằng client đó**.

## 2. Thiết kế quyền sở hữu trước khi chọn tham số pool

### 2.1. Một nơi tạo và đóng, nhiều nơi mượn

Hàm nghiệp vụ nhận client từ bên ngoài thường chỉ là bên mượn. Nó có thể sở hữu response do chính nó mở, nhưng không tự quyết định đóng client của toàn ứng dụng.

```text
Điểm vào chương trình / lifespan / vòng chạy worker
    tạo client
        gọi hàm nghiệp vụ A(client)
            mở response A
            xử lý và đóng response A
        gọi hàm nghiệp vụ B(client)
            mở response B
            xử lý và đóng response B
    đóng client
```

Cách tổ chức này cũng làm kiểm thử dễ hơn: thay client thật bằng client có transport giả mà không sửa logic nghiệp vụ. Hợp đồng của hàm nên nói rõ nó trả dữ liệu đã đọc hay trả tài nguyên còn mở. Trả `dict`, `bytes` hoặc đối tượng miền nghiệp vụ thường đơn giản hơn trả response sống cho tầng trên.

### 2.2. Chọn phạm vi theo mô hình thực thi

| Mô hình ứng dụng | Phạm vi đề xuất | Cần tránh |
| --- | --- | --- |
| CLI xử lý một lô dữ liệu | Một client bao quanh cả lô | Tạo client mới cho từng phần tử |
| Worker nền chạy liên tục | Client thuộc vòng đời tiến trình worker, nếu thư viện và mô hình đồng thời cho phép | Mở client trước khi fork rồi dùng các socket kế thừa |
| WSGI đồng bộ | Client theo worker hoặc thread phù hợp chính sách chia sẻ | Đóng client dùng chung trong hook kết thúc từng request |
| ASGI bất đồng bộ | Async client được khởi tạo và đóng trong lifespan tương ứng | Chia sẻ client qua các event loop độc lập |
| Kiểm thử | Client do fixture/context của bài kiểm thử sở hữu | Dùng singleton còn sống từ bài kiểm thử trước |

Với ứng dụng nhiều tiến trình, hãy tính mỗi tiến trình có tài nguyên riêng. Một biến “global” không tạo ra một pool chung cho toàn cụm. Khởi tạo tài nguyên mạng trong tiến trình thực sự sử dụng nó, sau bước fork nếu có, là ranh giới dễ kiểm soát hơn.

Một pool có khả năng phục vụ nhiều thread không đồng nghĩa mọi trạng thái trong session đều an toàn khi bị sửa đồng thời. Đặc biệt, đừng vừa thay `session.headers`, `session.auth` hay cookie chung vừa phát các request đại diện cho nhiều người dùng. Với Requests, một thiết kế bảo thủ là session riêng cho từng thread làm việc và có điểm đóng rõ ràng, thay vì mặc định chia sẻ session có trạng thái tùy ý.

Async client được tái sử dụng giữa các tác vụ trong cùng vòng chạy async phù hợp. Không giữ một client đã dùng ở lần `asyncio.run()` trước để tiếp tục dùng ở lần gọi sau. Hãy đưa client vào bên trong hàm async cấp cao và đóng nó trước khi vòng chạy đó kết thúc.

### 2.3. Ranh giới danh tính cũng là ranh giới thiết kế

Giả sử dịch vụ dùng chung một tài khoản máy để gọi API kho hàng. Cấu hình xác thực cố định ở cấp client có thể phù hợp. Nhưng nếu mỗi request của người dùng mang một token khác nhau, việc liên tục ghi token đó vào header mặc định của client dùng chung tạo nguy cơ lẫn danh tính khi có đồng thời.

Cần chọn rõ một trong các mô hình:

- Client dùng tài khoản dịch vụ cố định; danh tính người dùng không được ghi đè vào cấu hình chung.
- Truyền header theo từng request cho token riêng, đồng thời kiểm soát cả cookie và hành vi xác thực của thư viện.
- Cô lập client/session theo danh tính khi thực sự cần duy trì cookie đăng nhập riêng; có giới hạn số lượng, thời gian sống và cơ chế thu hồi.

Một client được cấu hình cho đối tác A không nên trở thành công cụ gọi URL tùy ý do người dùng nhập. Ngoài vấn đề truy cập mạng ngoài ý muốn, cấu hình xác thực mặc định có thể bị gửi sai nơi. Hãy giới hạn đích ở tầng tích hợp và không ghi token hoặc cookie vào log.

## 3. Requests: session sống theo lô, response sống theo lần xử lý

### 3.1. Ví dụ CLI đồng bộ

Cài Requests trong môi trường ảo của dự án và khóa phiên bản bằng cơ chế phụ thuộc mà dự án đang sử dụng. Đoạn mã dưới đây minh họa một CLI gọi API sản phẩm nhiều lần. API giả định có endpoint `GET /items/{id}` trả về một JSON object.

```python
import argparse

import requests
from requests.adapters import HTTPAdapter


TIMEOUT = (3.0, 10.0)  # connect timeout, read timeout; đơn vị giây


def fetch_item(session: requests.Session, base_url: str, item_id: int) -> dict:
    # Hàm mượn session, nhưng sở hữu response của lần gọi này.
    url = f"{base_url.rstrip('/')}/items/{item_id}"
    with session.get(url, timeout=TIMEOUT) as response:
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("API sản phẩm phải trả về JSON object")
        return data


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("base_url")
    parser.add_argument("item_ids", type=int, nargs="+")
    args = parser.parse_args()

    # Điểm vào sở hữu session và chịu trách nhiệm đóng nó.
    with requests.Session() as session:
        session.headers.update({"Accept": "application/json"})
        session.mount(
            "https://",
            HTTPAdapter(
                pool_connections=4,
                pool_maxsize=8,
                pool_block=True,
                max_retries=0,
            ),
        )
        for item_id in args.item_ids:
            item = fetch_item(session, args.base_url, item_id)
            print(item.get("id", item_id))


if __name__ == "__main__":
    main()
```

Ví dụ cách truyền tham số sau khi lưu mã thành một chương trình của dự án:

```bash
python cli.py https://api.partner.invalid 101 102 103
```

Chương trình gọi tuần tự, nên `pool_maxsize=8` không biến vòng `for` thành tám yêu cầu đồng thời. Lợi ích ở đây là có thể tái sử dụng kết nối giữa các lần gọi. Nếu lần thứ hai thất bại, các khối `with` vẫn thu dọn response đã tạo và session khi ngoại lệ đi ra ngoài.

Requests nhận timeout ở lời gọi gửi request; gán tùy ý `session.timeout = 10` không thiết lập timeout mặc định có hiệu lực cho các lần gọi. Có thể đặt quy ước thông qua hàm bọc như `fetch_item`. Bộ timeout `(connect, read)` cũng không phải hạn chót tổng cho toàn bộ công việc. [Requests: Developer Interface](https://requests.readthedocs.io/en/stable/api/).

### 3.2. Hiểu đúng các tham số adapter

Trong cấu hình trên:

| Tham số | Ý nghĩa thực dụng |
| --- | --- |
| `pool_connections` | Số pool kết nối được lưu đệm bởi adapter, không phải số request đồng thời |
| `pool_maxsize` | Kích thước mỗi pool; cần đọc cùng `pool_block` |
| `pool_block=False` | Khi bận có thể mở thêm kết nối; kích thước pool không phải trần cứng số kết nối đang mở |
| `pool_block=True` | Chờ khi không còn chỗ khả dụng trong pool tương ứng |

Điểm khác biệt giữa giới hạn lưu để tái sử dụng và giới hạn kết nối đồng thời rất quan trọng. Cơ chế nền của urllib3 giải thích rõ rằng chỉ với chế độ chặn, `maxsize` mới giới hạn số kết nối mở cho đích đó. Không nên suy diễn “pool 8” thành “toàn ứng dụng chỉ có tối đa 8 socket”. [urllib3: Customizing Pool Behavior](https://urllib3.readthedocs.io/en/stable/advanced-usage.html#customizing-pool-behavior).

Một lưu ý khi dùng Requests với `pool_block=True`: timeout `(connect, read)` không phải thời hạn chờ lấy chỗ trong pool. API thông dụng của Requests không cung cấp một tham số `pool_timeout` tương đương HTTPX ngay tại `session.get()`. Trong thiết kế nhiều thread, cần giới hạn công việc đi vào và kiểm tra chính sách chờ, thay vì cho rằng `timeout=10` bảo đảm mọi lời gọi kết thúc trong mười giây.

### 3.3. Streaming: bao response trong phạm vi tiêu thụ

Đối với báo cáo lớn, không nên gọi `.content` chỉ để tải toàn bộ vào RAM rồi mới ghi ra đĩa. Ví dụ sau nhận session mượn và một luồng ghi do bên gọi sở hữu:

```python
from typing import BinaryIO

import requests


def copy_report(
    session: requests.Session,
    report_url: str,
    destination: BinaryIO,
    max_bytes: int = 50 * 1024 * 1024,
) -> int:
    total = 0
    with session.get(
        report_url,
        stream=True,
        timeout=(3.0, 20.0),
    ) as response:
        response.raise_for_status()
        for chunk in response.iter_content(chunk_size=64 * 1024):
            if not chunk:
                continue
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("Báo cáo vượt giới hạn kích thước cho phép")
            destination.write(chunk)
    return total
```

Nếu luồng ghi phát sinh lỗi, vòng đọc dừng vì quá giới hạn hoặc máy chủ trả HTTP lỗi, khối `with` vẫn thoát và đóng response. Hàm không đóng `destination` vì không phải bên tạo nó. Bên gọi có thể bao `destination` bằng `with open(...)` và xử lý tệp tải dở theo chính sách của ứng dụng, chẳng hạn ghi tệp tạm rồi chỉ công bố sau khi thành công.

Khi dùng `stream=True`, phải đọc hết body hoặc đóng response; chỉ đọc header rồi bỏ biến response là chưa đủ. Đóng sớm ưu tiên giải phóng tài nguyên, không hứa tái sử dụng được socket cũ. [Requests: Body Content Workflow](https://requests.readthedocs.io/en/stable/user/advanced/#body-content-workflow).

Giới hạn trong ví dụ được kiểm tra trên dữ liệu mà `iter_content` đưa cho ứng dụng. Không lấy riêng `Content-Length` làm bảo đảm kích thước cuối cùng: header có thể vắng mặt, và dữ liệu nén có thể có kích thước sau giải nén khác kích thước truyền trên mạng.

## 4. Sản phẩm mẫu: dịch vụ ASGI quản lý client theo lifespan

### 4.1. Cấu hình pool và timeout là hai việc riêng

HTTPX có `Client` đồng bộ và `AsyncClient` bất đồng bộ. Với ứng dụng ASGI đang chờ I/O, dùng async client giúp lời gọi HTTP không chặn trực tiếp event loop. Khi chọn HTTPX đồng bộ cho CLI hoặc WSGI, vẫn áp dụng nguyên tắc `with httpx.Client(...)` bao quanh phiên công việc. [HTTPX: Clients](https://www.python-httpx.org/advanced/clients/).

Một cấu hình minh họa:

```python
import httpx

limits = httpx.Limits(
    max_connections=20,
    max_keepalive_connections=10,
    keepalive_expiry=15.0,
)
timeout = httpx.Timeout(
    connect=3.0,
    read=10.0,
    write=10.0,
    pool=0.5,
)
```

`max_connections` giới hạn số kết nối của pool; `max_keepalive_connections` giới hạn số kết nối nhàn rỗi giữ để tái sử dụng. `keepalive_expiry` là thời gian nhàn rỗi, không phải giới hạn thời lượng tải một báo cáo đang hoạt động. [HTTPX: Resource Limits](https://www.python-httpx.org/advanced/resource-limits/).

Bốn timeout trả lời bốn câu hỏi khác nhau: mất bao lâu để kết nối, chờ một phần dữ liệu đọc, gửi một phần dữ liệu ghi, và chờ một kết nối trong pool. `PoolTimeout` vì vậy có thể xuất hiện trước khi request mới được gửi đến đối tác. [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/).

### 4.2. Ví dụ lifespan hoàn chỉnh

Ví dụ dưới dùng Python 3.11 trở lên vì có `asyncio.timeout`. Cần các phụ thuộc `fastapi`, `uvicorn`, `httpx` trong môi trường dự án. Biến môi trường `PARTNER_API_BASE_URL` phải trỏ tới API thử nghiệm có `GET /items/{id}` trả JSON object. Có thể chạy ứng dụng qua `uvicorn app:app` sau khi lưu thành `app.py`.

**Kịch bản đầu-cuối:** Dịch vụ nội bộ nhận yêu cầu tra cứu mặt hàng, mượn client được tạo một lần trong mỗi worker, gọi đối tác rồi trả dữ liệu đã đọc. Dữ kiện kiểm chứng là mã `101` trả object `{"id": 101, "stock": 7}`, mã `102` không tồn tại và mã `103` cố ý trả sai kiểu JSON. Các cổng dưới đây chỉ dùng cho máy thử nghiệm; không gửi dữ liệu thật.

Để không phụ thuộc API công cộng, lưu đối tác giả sau thành `partner_stub.py`:

```python
from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI()


@app.get("/items/{item_id}")
async def item(item_id: int):
    if item_id == 101:
        return {"id": 101, "stock": 7}
    if item_id == 103:
        return []  # Dữ liệu lỗi có chủ đích để kiểm chứng hợp đồng.
    return JSONResponse(status_code=404, content={"detail": "Không có mặt hàng"})
```

Mã dịch vụ hoàn chỉnh trong `app.py`:

```python
import asyncio
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request


async def fetch_partner_item(client: httpx.AsyncClient, item_id: int) -> dict:
    response = await client.get(f"/items/{item_id}")
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("API đối tác phải trả về JSON object")
    return payload


@asynccontextmanager
async def lifespan(app: FastAPI):
    base_url = os.environ["PARTNER_API_BASE_URL"]
    limits = httpx.Limits(
        max_connections=20,
        max_keepalive_connections=10,
        keepalive_expiry=15.0,
    )
    timeout = httpx.Timeout(connect=3.0, read=10.0, write=10.0, pool=0.5)
    async with httpx.AsyncClient(
        base_url=base_url,
        limits=limits,
        timeout=timeout,
        headers={"Accept": "application/json"},
    ) as client:
        app.state.partner_client = client
        app.state.partner_slots = asyncio.Semaphore(12)
        try:
            yield
        finally:
            del app.state.partner_client
            del app.state.partner_slots
    # Khi ra khỏi async with, client được đóng.


app = FastAPI(lifespan=lifespan)


@app.get("/items/{item_id}")
async def item_detail(item_id: int, request: Request):
    client = request.app.state.partner_client
    slots = request.app.state.partner_slots
    try:
        # Hạn chót này bao gồm cả thời gian chờ semaphore.
        async with asyncio.timeout(8.0):
            async with slots:
                return await fetch_partner_item(client, item_id)
    except httpx.PoolTimeout as exc:
        raise HTTPException(503, "Tài nguyên gọi đối tác đang bận") from exc
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise HTTPException(504, "Hết thời gian chờ đối tác") from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, "Đối tác trả trạng thái không thành công") from exc
    except httpx.RequestError as exc:
        raise HTTPException(502, "Không thể trao đổi dữ liệu với đối tác") from exc
    except ValueError as exc:
        raise HTTPException(502, "Dữ liệu đối tác không đúng định dạng") from exc
```

Chạy đối tác giả và dịch vụ ở hai terminal riêng trong cùng môi trường phụ thuộc:

```bash
# Terminal 1
uvicorn partner_stub:app --host 127.0.0.1 --port 9001

# Terminal 2, cú pháp biến môi trường của shell POSIX
PARTNER_API_BASE_URL=http://127.0.0.1:9001 uvicorn app:app --host 127.0.0.1 --port 8000
```

Gửi `GET http://127.0.0.1:8000/items/101` hai lần. **Đầu ra kỳ vọng** của mỗi lần là HTTP 200 với `{"id":101,"stock":7}`; hai endpoint invocation mượn cùng client của worker, không tạo hai client mới. Với `/items/102`, đầu ra là HTTP 502 và `{"detail":"Đối tác trả trạng thái không thành công"}`. Với `/items/103`, đầu ra là HTTP 502 và `{"detail":"Dữ liệu đối tác không đúng định dạng"}`. Hai nhánh lỗi không đóng client dùng chung, nên gọi lại `/items/101` vẫn phải thành công. Khi dừng dịch vụ có kiểm soát, lifespan thoát khỏi `async with` để đóng client; kết quả HTTP đúng riêng lẻ chưa chứng minh được việc tái sử dụng socket.

Mẫu này dùng giao diện lifespan context manager mà FastAPI hỗ trợ: tài nguyên được tạo trước `yield`, dùng trong thời gian phục vụ, rồi được thu dọn khi thoát phạm vi. [FastAPI: Lifespan Context Manager](https://fastapi.tiangolo.com/advanced/lifespan/#use-a-lifespan-context-manager).

Các lựa chọn thiết kế trong ví dụ và lý do:

- `fetch_partner_item` không tạo client, không đóng client và không trả response sống, giúp tầng nghiệp vụ không vô tình thu hồi tài nguyên mà request khác đang mượn.
- Lời gọi `client.get()` ở chế độ thông thường đọc body trước khi trả về, nên endpoint chỉ trả dữ liệu và không phải chuyển giao quyền đóng stream. Cách xử lý này dành cho JSON có kích thước được kiểm soát, không dành cho tệp lớn.
- Mỗi worker ứng dụng có client và semaphore riêng để gắn tài nguyên với tiến trình và vòng chạy đang dùng chúng. Semaphore trong ví dụ không phải quota chung giữa các worker.
- Semaphore giới hạn số lần gọi được bắt đầu đồng thời qua nhánh này. Pool vẫn là lớp giới hạn tài nguyên ở dưới; các nhánh khác dùng cùng client cũng tiêu thụ tài nguyên đó.
- Thời hạn tổng tám giây khác với timeout đọc mười giây. Hạn chót tổng có thể hết trước dù đối tác vẫn thỉnh thoảng gửi dữ liệu.
- Client sống qua nhiều request nhưng chỉ được đóng sau khi các công việc dùng nó đã kết thúc. Nếu tự tạo tác vụ nền ngoài request, ứng dụng phải quản lý và chờ/hủy chúng trước khi lifespan đóng client.

Không thay phần thân endpoint bằng `requests.get()` trực tiếp rồi cho rằng `async def` sẽ làm lời gọi đó bất đồng bộ. Nếu buộc dùng thư viện đồng bộ, cần một cơ chế chạy ngoài event loop có giới hạn tài nguyên và chính sách kết thúc riêng.

## 5. Streaming và sự chuyển giao quyền đóng tài nguyên

### 5.1. Lỗi phổ biến: trả iterator sau khi đã đóng nguồn

Đoạn sau sai về vòng đời dù nhìn có vẻ gọn:

```python
# Ví dụ sai: nguồn đã đóng khi bên gọi bắt đầu duyệt iterator.
async def get_report_chunks(client, path):
    async with client.stream("GET", path) as response:
        response.raise_for_status()
        return response.aiter_bytes()
```

`return` đưa việc thực thi ra khỏi `async with`. Iterator trả về chưa đọc hết dữ liệu nhưng response đã đóng. Một biến thể cũng nguy hiểm là tạo streaming response của web framework bên trong khối này rồi trả nó ra ngoài: framework thường tiêu thụ body sau khi hàm endpoint đã trả về.

Hợp đồng tốt hơn là để phạm vi đọc thể hiện ngay trong giao diện hàm:

```python
from contextlib import asynccontextmanager

import httpx


@asynccontextmanager
async def open_report(client: httpx.AsyncClient, path: str):
    async with client.stream("GET", path) as response:
        response.raise_for_status()
        yield response.aiter_bytes()


async def sample_report(client: httpx.AsyncClient) -> bytes:
    preview = bytearray()
    async with open_report(client, "/reports/export") as chunks:
        async for chunk in chunks:
            remaining = 4096 - len(preview)
            preview.extend(chunk[:remaining])
            if len(preview) == 4096:
                break
    # Dù dừng sớm, khối context phía trên vẫn kết thúc response.
    return bytes(preview)
```

Bên gọi chỉ được tiêu thụ `chunks` trong `async with open_report(...)`. Nó mượn client và mượn luồng đọc trong phạm vi đó. `open_report` sở hữu response. Khi đọc hết, dừng sớm hoặc phát sinh ngoại lệ, đường thu dọn nằm ở context manager thay vì phụ thuộc vào lúc bộ gom rác chạy.

HTTPX cung cấp `aiter_bytes`, `aiter_text`, `aiter_lines` và `aiter_raw`; loại cuối đọc byte chưa áp dụng giải mã nội dung HTTP. Context `client.stream()` tự đóng response khi thoát. Nếu dùng chế độ thủ công `client.send(..., stream=True)`, lập trình viên phải bảo đảm gọi `response.aclose()`. [HTTPX: Streaming Responses](https://www.python-httpx.org/async/#streaming-responses).

### 5.2. Khi thật sự cần chế độ thủ công

Một số lớp tích hợp cần tự mở response rồi chuyển quyền xử lý đi nơi khác. Nếu xử lý ngay trong cùng hàm, dạng tối thiểu là:

```python
async def consume_manually(client, path, consume):
    request = client.build_request("GET", path)
    response = await client.send(request, stream=True)
    try:
        response.raise_for_status()
        async for chunk in response.aiter_bytes():
            await consume(chunk)
    finally:
        await response.aclose()
```

Nếu `send` chưa trả response vì lỗi kết nối, chưa có response để chuyển giao. Sau khi `send` thành công, mọi nhánh dùng response đều nằm trong `try/finally`. Không đặt `raise_for_status()` trước `try`, vì lỗi HTTP khi đó có thể bỏ qua đường đóng response streaming.

Khi chuyển quyền sở hữu cho web framework, cần thiết kế thêm:

1. Ai đóng upstream response khi gửi xong cho người dùng cuối?
2. Ai đóng khi người dùng cuối ngắt kết nối hoặc tác vụ bị hủy?
3. Nếu có lỗi sau khi mở upstream nhưng trước khi bàn giao thành công, ai thu dọn?
4. Nếu đã gửi header về phía người dùng, lỗi đọc body còn có thể được thể hiện như thế nào?

Không có câu trả lời chung chỉ bằng một lệnh `return`. Phải gắn cleanup với vòng đời thực của body ở framework đang dùng, và kiểm thử cả ngắt kết nối lẫn hủy tác vụ. Với cách xử lý hủy theo phạm vi của một số async runtime, cleanup có `await` còn cần cơ chế bảo vệ hủy phù hợp; không coi mọi `finally` chứa I/O là bảo đảm trước mọi kiểu hủy lặp lại hoặc việc tiến trình bị dừng cưỡng bức.

### 5.3. Backpressure và luồng sống lâu

Nếu mỗi lần chỉ đọc chunk tiếp theo sau khi ghi xong chunk trước, tốc độ bên nhận có thể làm chậm việc đọc bên gửi. Đây là một hình thức điều tiết theo khả năng tiêu thụ, giúp tránh tích lũy vô hạn trong RAM. Tuy nhiên, kết nối upstream vẫn bị chiếm trong lúc chờ bên nhận.

Do đó, một luồng tải báo cáo chậm có thể tiêu thụ chỗ lâu hơn nhiều so với lời gọi JSON. Với các luồng sống lâu, hãy cân nhắc pool/client riêng và ngân sách đồng thời riêng, thay vì để chúng cạnh tranh không giới hạn với API tra cứu ngắn.

Nguyên tắc tương tự áp dụng cho upload: tệp hoặc async iterator làm nguồn body phải còn sống đến khi quá trình gửi hoàn tất. Không trả công việc upload ra ngoài một khối `with open(...)` đã kết thúc nếu công việc đó còn chưa đọc xong tệp.

## 6. Định cỡ pool theo thời gian giữ tài nguyên

### 6.1. Bắt đầu bằng một phép tính tải đơn giản

Giả sử một worker tạo trung bình 40 lời gọi mỗi giây. Mỗi lời gọi giữ tài nguyên tương đương một kết nối HTTP/1.1 trung bình 0,25 giây. Trong trạng thái ổn định, một ước lượng ban đầu là:

```text
Số kết nối bận trung bình ≈ tốc độ gọi × thời gian giữ
                         ≈ 40 × 0,25
                         ≈ 10
```

Đây là ước lượng tải trung bình với những giả định đã nêu, không phải bằng chứng rằng pool 10 luôn đủ. Đợt tải dồn, thời gian chậm ở đuôi phân phối, retry và streaming đều có thể làm nhu cầu cao hơn. Phải đo thời gian giữ cho đến lúc đọc/đóng body, không chỉ thời gian nhận được header đầu tiên.

Nếu triển khai ba worker và mỗi worker có một client mặc định với `max_connections=20`, ngân sách cấu hình cho ba pool là tối đa 60 kết nối. Thêm client khác, transport riêng hoặc replica khác sẽ làm thay đổi tổng này. Cần kiểm tra cả giới hạn file descriptor, cổng mạng, proxy và giới hạn của đối tác.

### 6.2. Giới hạn đồng thời, tốc độ và độ dài hàng chờ khác nhau

| Cơ chế | Kiểm soát điều gì? | Không tự giải quyết điều gì? |
| --- | --- | --- |
| Connection pool | Tài nguyên kết nối | Quota request/phút của đối tác |
| Semaphore/worker cố định | Công việc đồng thời đi vào một nhánh | Tốc độ gọi khi mọi request hoàn tất rất nhanh |
| Rate limiter | Tốc độ theo khoảng thời gian | Response bị giữ mở vô hạn |
| Hàng đợi có giới hạn | Số công việc chờ trong bộ nhớ | Thời gian chờ nếu không có deadline |
| Deadline | Ngân sách thời gian của công việc | Việc thiếu cleanup khi kết thúc công việc |

Có semaphore vẫn có thể tạo hàng triệu task đang đứng chờ semaphore. Với dữ liệu lớn hoặc luồng công việc không giới hạn, dùng số worker tiêu thụ cố định và hàng đợi có giới hạn sẽ kiểm soát bộ nhớ rõ hơn việc tạo toàn bộ task ngay một lần.

### 6.3. Không tăng pool trước khi hiểu nguyên nhân

Khi gặp cạn tài nguyên, hãy lần lượt phân biệt:

- **Rò rỉ response:** mở stream nhưng không đọc/đóng trên một số nhánh.
- **Giữ tài nguyên quá lâu:** xử lý nặng hoặc chờ người dùng ngay trong phạm vi stream.
- **Tải hợp lệ vượt ngân sách:** mọi response đều được đóng nhưng số công việc đồng thời quá cao.
- **Đối tác chậm hoặc mạng lỗi:** thời gian giữ tăng, làm mức đồng thời cần thiết tăng theo.
- **Tạo client liên tục:** ít lợi ích pooling, tần suất mở kết nối và bắt tay tăng.

Tăng pool có thể tạm che một chỗ rò rỉ và khiến lần cạn tài nguyên sau tốn nhiều socket hơn. Retry ngay khi `PoolTimeout` cũng dễ làm hàng chờ nặng thêm. Hãy phân loại lỗi, giới hạn retry theo tính chất thao tác và dùng chung ngân sách thời gian; không mặc định gửi lại mọi request, nhất là thao tác có tác dụng phụ.

## 7. Quan sát và kiểm thử đúng ranh giới tài nguyên

### Dấu hiệu cần ghi nhận

Log có thể chứa tên đối tác, nhãn thao tác, mã tương quan, loại lỗi, số byte đọc và thời gian. Tránh ghi toàn bộ URL có query nhạy cảm, header xác thực, cookie hoặc body chứa dữ liệu riêng tư.

Nên theo dõi riêng:

- Số request đang thực hiện và số response streaming đang mở.
- Số lần mở/đóng client theo worker, để phát hiện tạo client ở điểm nóng.
- Thời gian toàn bộ thao tác, kể cả chờ giới hạn và tiêu thụ body.
- Các nhóm lỗi kết nối, đọc/ghi, chờ pool, lỗi HTTP và lỗi dữ liệu.
- Số file descriptor/socket qua nhiều đợt tải và sau khi hệ thống trở lại nhàn rỗi.

Không phải mọi thư viện đều công khai số kết nối bận hoặc thời gian chờ pool dưới cùng một API. Có thể đo một phần ở lớp bọc ứng dụng, sử dụng công cụ đo của transport nếu được hỗ trợ, hoặc quan sát ngoài tiến trình. Không phụ thuộc vào thuộc tính nội bộ không được bảo đảm chỉ để xây dashboard.

### Các ca kiểm thử nên có

| Ca | Kỳ vọng cần xác minh |
| --- | --- |
| JSON thành công nhiều lần | Dùng lại cùng client trong phạm vi dự kiến; kết quả không phụ thuộc bài kiểm thử trước |
| HTTP 4xx/5xx trong chế độ stream | Nhánh báo lỗi vẫn đóng response |
| Dừng đọc sau một chunk | Cleanup vẫn chạy và request tiếp theo không bị chặn vì stream cũ |
| Lỗi ghi tệp hoặc lỗi xử lý chunk | Response đóng; tài nguyên đích được bên sở hữu thu dọn |
| Đối tác chậm | Timeout/deadline đi ra đúng loại lỗi, không để lại tác vụ vô chủ |
| Hủy tác vụ hoặc ngắt kết nối downstream | Đường đóng upstream thực sự được thực hiện trong runtime/framework đang dùng |
| Dừng ứng dụng | Chờ hoặc hủy có kiểm soát công việc đang chạy rồi mới đóng client |

Transport giả hữu ích cho nhánh HTTP lỗi, dữ liệu sai và hợp đồng hàm. Nó không chứng minh được tái sử dụng socket hoặc hành vi cạn pool thật. Các đặc tính đó cần bài kiểm thử tích hợp với HTTP server thử nghiệm có hành vi kiểm soát được. Không dùng API sản xuất của đối tác làm nơi thử cạn kết nối hay phát tải lớn.

Một bài kiểm thử tích hợp dễ lý giải dùng pool HTTP/1.1 chỉ có một kết nối, giữ response đầu ở chế độ stream rồi thử request thứ hai với pool timeout ngắn. Khi response đầu còn chiếm chỗ, request sau có thể hết thời gian chờ; sau khi đóng response đầu, một request mới phải có thể tiến hành. Server thử nghiệm cần thực sự giữ body chưa hoàn tất để bài thử không vô tình trở thành trường hợp đã đọc hết response.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Tạo `Session()` hoặc `AsyncClient()` trong từng lượt của vòng lặp | Pool bị bỏ ngay sau mỗi lần gọi; lặp lại mở kết nối và bắt tay | Đưa context client ra ngoài cả lô hoặc vào lifespan; truyền client vào hàm nghiệp vụ |
| Đọc một chunk rồi `continue`, không đóng response streaming | Response vẫn giữ tài nguyên, request sau có thể cạn pool | Đặt cả nhánh kiểm tra và nhánh `continue` bên trong `with session.get(..., stream=True)` hoặc `async with client.stream(...)` |
| Trả `response.aiter_bytes()` từ một context stream đã kết thúc | Bên nhận duyệt iterator khi nguồn đã đóng, gây lỗi đọc | Trả async context manager như `open_report`; chỉ duyệt iterator trong phạm vi context mà bên gọi mở |
| Hàm nghiệp vụ gọi `client.close()` hoặc `await client.aclose()` sau khi lấy dữ liệu | Hàm mượn tự đóng client dùng chung, làm các lời gọi khác thất bại | Đóng response thuộc hàm; chỉ điểm vào/lifespan đóng client sau khi toàn bộ công việc kết thúc |
| Thấy `PoolTimeout` rồi tăng pool hoặc retry ngay không giới hạn | Nhầm thời gian chờ pool với lỗi đối tác; rò stream và hàng chờ tiếp tục tăng | Kiểm tra đường đóng response trước, giới hạn đầu vào và deadline; chỉ điều chỉnh pool sau khi đo tải hợp lệ |
| Dùng `max_connections=15` làm bộ giới hạn 100 request/phút cho bốn worker | Giới hạn kết nối không đếm request theo thời gian và mỗi worker có pool riêng | Tính ngân sách bốn pool là 60; bổ sung rate limiter phối hợp đúng phạm vi quota của đối tác |
| Ghi token từng người dùng vào `client.headers` dùng chung | Trạng thái bị thay đổi giữa các tác vụ, có thể gửi nhầm danh tính | Truyền header theo từng request; không sửa cấu hình chung khi đang phục vụ, cô lập cookie/session khi cần |

## Bài thực hành

Các bài độc lập, từ xác định phạm vi sở hữu đến thiết kế kiểm thử thu dọn tài nguyên. Dùng server thử nghiệm được kiểm soát; không thử cạn pool trên API sản xuất.

1. **CLI xuất 500 báo cáo.** Chương trình tạo một session mới ở mỗi vòng lặp, đọc một phần body để kiểm tra định dạng, sau đó `continue` khi định dạng sai mà không đóng response. Giả định tải tuần tự, báo cáo số 17 sai định dạng và các báo cáo khác hợp lệ. Hãy thiết kế lại phạm vi session và response; đầu ra là sơ đồ khối lệnh/pseudocode chỉ rõ ai sở hữu tệp đích, thời điểm công bố tệp và cách xóa tệp tải dở. Sau báo cáo 17, báo cáo 18 vẫn phải được xử lý mà không giữ stream cũ.

2. **Web API có nhiều worker.** Ứng dụng chạy bốn worker, mỗi worker có một HTTPX client với `max_connections=15`. Một người khẳng định toàn dịch vụ chỉ mở tối đa 15 kết nối và cấu hình này bảo đảm tuân thủ quota 100 request/phút. Hãy chỉ ra hai nhầm lẫn trong lập luận, với giả định không có client hoặc transport riêng nào khác. Đầu ra là phép tính ngân sách kết nối và đề xuất cơ chế kiểm soát quota dùng chung; không suy ra tốc độ request từ kích thước pool.

3. **Luồng bị đóng sớm.** Một helper mở `async with client.stream(...)`, lấy `response.aiter_lines()` rồi trả iterator. Bên gọi chỉ bắt đầu duyệt sau khi helper kết thúc và cần dừng sau mười dòng ngay cả khi upstream còn gửi. Hãy giải thích lỗi và viết giao diện async context manager cùng đoạn gọi dừng sau mười dòng. Đầu ra phải chỉ rõ ai đóng response và bảo đảm không đóng client được mượn.

4. **Kiểm thử phục hồi chỗ trong pool.** Có một worker HTTPX, HTTP/1.1, `max_connections=1`, `pool=0.2` giây; server cục bộ gửi header rồi giữ body request A chưa hoàn tất. Một lần thử độc lập khác cho hàm xử lý chunk ném `OSError`. Hãy lập bảng bước thử cho ba nhánh: giữ A rồi gửi B, đóng A rồi gửi C, và lỗi xử lý chunk. Đầu ra phải có trạng thái response/client sau mỗi nhánh và tiêu chí đạt; phân biệt bằng chứng từ server thật với điều transport giả không chứng minh được.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **CLI:** Mở một session ngoài vòng lặp; bên trong từng lượt mở response bằng context manager và mở tệp tạm bằng context riêng. Kiểm tra định dạng nằm trong các context đó: nếu sai thì thoát các context, xóa tệp tạm rồi tiếp tục; nếu hợp lệ thì đọc đến hết, đóng tệp và chỉ sau đó đổi tên thành tệp chính thức. Hàm tạo tệp sở hữu tệp, hàm tải sở hữu response, điểm vào sở hữu session. Báo cáo 17 không được công bố và không để lại response mở; báo cáo 18 mượn session còn sống. Cách này vừa giữ lợi ích pooling vừa có đường thu dọn khi `continue` hoặc lỗi ghi xảy ra.

2. **Nhiều worker:** Ngân sách cấu hình là `4 × 15 = 60` kết nối ở bốn pool, không phải 15 cho toàn dịch vụ. Đây là trần kết nối theo giả định, không phải số request được gửi mỗi phút; các request nhanh có thể vượt 100/phút qua ít kết nối. Cần rate limiter phối hợp giữa bốn worker theo tài khoản/quota mà đối tác áp dụng, cùng hàng chờ có giới hạn và chính sách từ chối khi hết thời gian. Chỉ thêm semaphore riêng từng worker không đủ chứng minh tuân thủ quota chung.

3. **Luồng:** Helper cũ thoát context trước khi bên gọi đọc nên iterator trỏ vào nguồn đã đóng. Một giao diện phù hợp là:

   ```python
   from contextlib import asynccontextmanager


   @asynccontextmanager
   async def open_lines(client, path):
       async with client.stream("GET", path) as response:
           response.raise_for_status()
           yield response.aiter_lines()


   async def read_ten(client):
       lines = []
       async with open_lines(client, "/reports/export") as source:
           async for line in source:
               lines.append(line)
               if len(lines) == 10:
                   break
       return lines
   ```

   `open_lines` sở hữu response và đóng khi bên gọi rời context, kể cả sau `break` hoặc ngoại lệ. Hàm không tạo hay đóng client. Nếu nguồn kết thúc trước mười dòng thì trả số dòng thực nhận; không chờ thêm dữ liệu từ nguồn đã kết thúc. Nếu bàn giao cho framework, cleanup phải đi cùng vòng đời body, gồm cả ngắt kết nối và lỗi trước bàn giao.

4. **Kiểm thử pool:** Kết quả kỳ vọng cần đối chiếu ở server thử nghiệm:

   | Bước/nhánh | Trạng thái và tiêu chí đạt |
   | --- | --- |
   | Mở A dạng stream, chưa đọc hết; gửi B | A vẫn mở và chiếm chỗ; B phát sinh `PoolTimeout` khi không lấy được chỗ trong khoảng cấu hình; B chưa tới server, client vẫn mở |
   | Đóng A, gửi C | A đã đóng; C tới server, đọc được body hữu hạn và kết thúc; client vẫn dùng được dù có thể cần socket mới |
   | Lần thử độc lập: consumer ném `OSError` trong context stream | Ngoại lệ được truyền ra, response được đóng khi thoát context; request thăm dò tiếp theo tiến hành được, client chưa bị đóng |
   | Kết thúc bài thử | Không còn tác vụ dùng client rồi mới đóng client; server và tác vụ giữ body cũng được thu dọn |

   Cần đồng bộ theo sự kiện server đã gửi header thay vì chỉ ngủ một khoảng tùy ý. Transport giả kiểm tra được nhánh lỗi và hợp đồng đóng của đối tượng giả, nhưng không xác minh được chờ pool thật hay tái sử dụng socket. Hành vi này cần server HTTP/1.1 thật có body được giữ chưa hoàn tất.

</details>

## Câu hỏi tự kiểm tra

1. Đọc hết response và đóng client giải quyết hai phạm vi tài nguyên khác nhau như thế nào?
2. Tại sao `pool_connections` của Requests không có nghĩa là số request được chạy đồng thời?
3. Với HTTPX, phân biệt `max_keepalive_connections` và `keepalive_expiry`. Giá trị expiry có cắt một lượt tải đang hoạt động khi hết thời gian đó không?
4. Điều gì xảy ra nếu mỗi giây upstream đều gửi thêm dữ liệu nhưng công việc có deadline tổng tám giây và read timeout mười giây?
5. Vì sao không nên tái sử dụng async client đã được dùng trong một lần `asyncio.run()` khác?
6. Khi bên nhận tải rất chậm, backpressure giúp giảm nguy cơ nào và vẫn giữ tài nguyên nào ở upstream?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Response** quản lý body của một lần gọi; đọc hết hoặc đóng nó giải phóng phần tài nguyên đang mượn. **Client** sở hữu pool và cấu hình dùng qua nhiều lần gọi. Vì vậy đóng client sau mỗi hàm mượn sẽ phá vòng đời chung, còn chỉ đóng client cuối ngày không xử lý kịp các response bị giữ mở.
2. `pool_connections` là số pool theo đích được adapter lưu đệm. Số công việc đồng thời do mô hình thực thi quyết định; kích thước mỗi pool và hành vi chờ lại phụ thuộc `pool_maxsize`/`pool_block`. Đổi số pool không tự tạo thêm tác vụ.
3. `max_keepalive_connections` giới hạn số kết nối nhàn rỗi được giữ để tái sử dụng; `keepalive_expiry` giới hạn thời gian nhàn rỗi đó. Expiry không phải deadline cho response đang đọc, nên một lượt tải đang hoạt động cần timeout/deadline riêng.
4. Read timeout có thể chưa xảy ra vì vẫn nhận được dữ liệu trong từng khoảng chờ, nhưng deadline tổng tám giây vẫn kết thúc công việc. Vì deadline bao cả thao tác, nhánh thoát phải đóng response đang xử lý thay vì giữ nó chờ thêm.
5. Tài nguyên async gắn với vòng chạy mà nó hoạt động; vòng chạy cũ đã kết thúc không phải phạm vi hợp lệ để giữ kết nối cho lần chạy mới. Đặt client trong hàm async cấp cao của từng lần chạy và đóng trước khi thoát giúp tránh phụ thuộc vào event loop đã đóng.
6. Chỉ đọc chunk kế tiếp sau khi ghi xong chunk trước giúp tránh tích lũy body vô hạn trong RAM. Tuy vậy response upstream còn mở và vẫn dùng ngân sách kết nối/luồng, nên tác vụ tải chậm cần giới hạn đồng thời hoặc pool riêng nếu ảnh hưởng API ngắn.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ ra một điểm tạo/đóng client và kiểm tra mọi hàm mượn không tự đóng client đó.
- [ ] Client được tạo trong worker sử dụng nó, không dùng socket kế thừa sau fork hoặc chia sẻ qua event loop khác.
- [ ] Các lượt gọi trong cùng lô/lifespan tái sử dụng client thay vì tạo mới trong vòng lặp nóng.
- [ ] Mỗi response streaming được đọc hết hoặc đóng trên cả nhánh thành công, HTTP lỗi, dừng sớm và lỗi xử lý chunk.
- [ ] Iterator body chỉ được tiêu thụ khi response và nguồn upload liên quan còn sống; đường bàn giao cho framework có chủ thể cleanup rõ ràng.
- [ ] Cấu hình timeout có hiệu lực ở API thư viện và deadline tổng bao cả thời gian chờ giới hạn công việc.
- [ ] Ngân sách kết nối đã nhân với số worker/replica; quota theo thời gian có cơ chế riêng đúng phạm vi đối tác.
- [ ] Tệp tải dở không bị công bố như tệp hoàn chỉnh; tệp được bên tạo đóng và xử lý sau lỗi.
- [ ] Ca thử cục bộ xác minh đóng stream sớm, lỗi consumer và request tiếp theo; không lấy transport giả làm bằng chứng pooling thật.
- [ ] Dừng ứng dụng có kiểm soát chờ/hủy công việc đang dùng client trước khi đóng client.
- [ ] Token/cookie không bị sửa qua cấu hình chung giữa người dùng; log không chứa thông tin xác thực hoặc URL nhạy cảm.

## Tổng kết

Điểm cốt lõi là thiết kế được chuỗi sở hữu: **ứng dụng sở hữu client, tác vụ sở hữu response, và phạm vi tiêu thụ sở hữu quyền sử dụng luồng**. Pool chỉ phát huy hiệu quả khi những tài nguyên được mượn đều có đường trả lại rõ ràng.

## Tài liệu tham khảo

1. [Requests: Advanced Usage](https://requests.readthedocs.io/en/stable/user/advanced/) — Tra các mục Session Objects và Body Content Workflow để quản lý session, pooling và đóng response khi dùng `stream=True`.
2. [HTTPX: Resource Limits](https://www.python-httpx.org/advanced/resource-limits/) — Tra ý nghĩa `max_connections`, `max_keepalive_connections` và thời gian giữ kết nối nhàn rỗi.
3. [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/) — Phân biệt timeout connect/read/write/pool và điều kiện phát sinh `PoolTimeout`.
4. [HTTPX: Async Support](https://www.python-httpx.org/async/) — Tra vòng đời `AsyncClient`, streaming bất đồng bộ và trách nhiệm `aclose()` ở chế độ thủ công.
5. [FastAPI: Lifespan Dependencies](https://fastapi.tiangolo.com/advanced/lifespan/) — Tra cách tạo và thu dọn tài nguyên dùng chung trong lifespan của ứng dụng ASGI.
