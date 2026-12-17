# CORS, host được phép và cấu hình proxy tin cậy

> **Trọng tâm bài học:** Tách quyền đọc phản hồi của trình duyệt, tên host của API và nguồn proxy được tin cậy thành ba hợp đồng riêng. **Nguyên tắc cốt lõi:** Chỉ cho phép những giá trị đã được duyệt cho từng môi trường, kiểm tra tĩnh cấu hình và xác nhận luồng hợp lệ ở đúng lớp, không nới ranh giới tin cậy để che lỗi triển khai.

## Mục tiêu học tập

- Phân biệt origin của frontend, hostname của API và địa chỉ peer của proxy trong một sơ đồ triển khai.
- Thiết lập danh sách CORS và host chính xác cho API chỉ đọc, không bật credentials ngoài nhu cầu.
- Xác định điều kiện áp dụng cấu hình Uvicorn cho một proxy trên cùng máy và chỉ ra khi nào phải thiết kế lại.
- Kiểm chứng các hằng số cấu hình cùng hợp đồng phản hồi dương tính bằng kiểm tra cục bộ, đồng thời nêu giới hạn của bằng chứng đó.
- Lập checklist phát hành bao phủ middleware, cache, phụ thuộc và ranh giới mạng.

Một ứng dụng Python có thể xử lý đúng nghiệp vụ nhưng vẫn được triển khai với ranh giới mạng không rõ ràng. Trình duyệt cần biết giao diện nào được đọc phản hồi API. Ứng dụng cần biết tên miền nào thực sự thuộc về mình. Máy chủ ASGI hoặc WSGI cần biết thành phần trung gian nào được quyền cung cấp thông tin về kết nối ban đầu. Ba yêu cầu này liên quan nhau nhưng không thay thế nhau.

Bài này xây dựng một cấu hình phòng vệ nhỏ cho API Python, giải thích từng quyết định và cách kiểm tra cấu hình mà không gửi lưu lượng tới hệ thống bên ngoài. Ví dụ dùng FastAPI, middleware của Starlette và máy chủ Uvicorn. Những nguyên tắc về origin, host và ranh giới tin cậy cũng áp dụng khi xây dựng dịch vụ bằng framework khác.

Các miền `api.example.test`, `console.example.test` và `preview.example.test` chỉ là dữ liệu học tập thuộc miền dành cho kiểm thử. Chúng không đại diện cho dịch vụ thật. Không cần cấu hình DNS hoặc truy cập Internet để thực hiện các kiểm tra trong bài.

## Ba câu hỏi cần tách riêng

| Cơ chế | Câu hỏi được giải quyết | Thành phần thực thi chính | Không thay thế được |
| --- | --- | --- | --- |
| CORS | Mã JavaScript ở origin nào được trình duyệt cho đọc phản hồi của API? | API phát chính sách, trình duyệt thực thi | Xác thực, phân quyền, chống CSRF, giới hạn lưu lượng |
| Danh sách host được phép | Tên host mà ứng dụng nhận có thuộc tập tên đã công bố không? | Ingress hoặc reverse proxy và middleware ứng dụng | Chứng chỉ TLS, xác thực người dùng, quy tắc CORS |
| Chính sách proxy tin cậy | Nguồn trung gian nào được quyền khai báo thông tin kết nối ban đầu? | Reverse proxy và máy chủ ứng dụng | Cách ly mạng, kiểm soát truy cập backend, xác thực |

CORS không ngăn một chương trình ngoài trình duyệt gọi API. Cơ chế kiểm tra host cũng không làm một tài khoản có quyền truy cập dữ liệu của tài khoản khác. Cấu hình proxy đúng giúp ứng dụng hiểu scheme và địa chỉ phía trước proxy, nhưng không tự xác minh danh tính người dùng.

Khi thiết kế ứng dụng Python từ công cụ dòng lệnh đến dịch vụ web, hãy đặt các cơ chế này ở đúng chỗ: công cụ dòng lệnh gọi HTTP không chịu chính sách CORS của trình duyệt; một dịch vụ WSGI hoặc ASGI công khai lại cần kiểm soát host và nguồn proxy phù hợp với cách triển khai.

## Hiểu chính xác origin và host

### Origin gồm scheme, host và cổng

Origin của một URL web được xác định bởi bộ ba scheme, host và cổng hiệu lực. Đường dẫn không phải là một phần của origin.

| URL | Origin | Quan hệ với `https://console.example.test` |
| --- | --- | --- |
| `https://console.example.test/dashboard` | `https://console.example.test` | Cùng origin |
| `https://console.example.test/settings` | `https://console.example.test` | Cùng origin |
| `https://api.example.test/v1/catalog` | `https://api.example.test` | Khác origin vì khác host |
| `https://console.example.test:8443/dashboard` | `https://console.example.test:8443` | Khác origin vì khác cổng |

Cổng HTTPS mặc định có hiệu lực là 443. Trình duyệt tuần tự hóa origin theo quy tắc của nền tảng, thường không ghi cổng mặc định. Vì vậy danh sách cấu hình nên dùng biểu diễn chuẩn của origin, không thêm đường dẫn hoặc dấu `/` cuối chỉ vì URL giao diện có dấu đó.

Một allowlist CORS không phải danh sách URL của các trang được xem. Cho phép origin của trang quản trị có nghĩa là cấp quyền CORS cho mã chạy trong origin đó, không chỉ cho một màn hình cụ thể. Do đó việc bảo vệ tài khoản quản trị, mã frontend và quy trình phát hành frontend cũng thuộc ranh giới tin cậy.

### Host được phép là tên của API

Trong ví dụ, API có host công khai `api.example.test`; giao diện có origin `https://console.example.test`.

- CORS cho phép origin của **giao diện**.
- Middleware host cho phép hostname của **API**.
- Không đưa `https://` hoặc đường dẫn vào `allowed_hosts` của Starlette.
- Không dùng cùng một biến cấu hình cho hai danh sách chỉ vì chúng đều chứa tên miền.

Danh sách host thường kiểm tra hostname, không phải toàn bộ chính sách cổng công khai. Với Starlette, không coi `allowed_hosts` là cơ chế giới hạn cổng. Việc chỉ công bố HTTPS trên cổng dự kiến phải được thực hiện ở tầng mạng và ingress.

DNS và chứng chỉ TLS cũng không thay thế kiểm tra host trong ứng dụng. Chúng giải quyết các bước khác trong đường đi của kết nối. Một cấu hình tốt giữ nhất quán cả tên được định tuyến, chứng chỉ được cấp và host được ứng dụng chấp nhận.

## CORS là quyền đọc phản hồi của trình duyệt

Chính sách cùng origin của trình duyệt giới hạn cách một trang tương tác với tài nguyên ở origin khác. CORS là cơ chế có kiểm soát để API nới giới hạn đó.

Một số yêu cầu được trình duyệt gửi trực tiếp rồi mới quyết định có cho JavaScript đọc phản hồi hay không. Một số yêu cầu khác cần một bước kiểm tra trước, gọi là **preflight**. Trình duyệt thực hiện preflight bằng phương thức `OPTIONS` và kiểm tra chính sách mà máy chủ công bố trước khi tiếp tục yêu cầu thực tế.

Điểm quan trọng: một yêu cầu có thể đã tác động tới ứng dụng dù JavaScript không đọc được phản hồi. Vì vậy CORS không phải lớp phòng vệ đủ cho thao tác thay đổi dữ liệu.

### Những trường cấu hình cần hiểu

| Cấu hình Starlette | Ý nghĩa | Quyết định cho ví dụ |
| --- | --- | --- |
| `allow_origins` | Các origin được phép đọc phản hồi theo CORS | Chỉ `https://console.example.test` |
| `allow_methods` | Các phương thức được cho phép trong chính sách preflight | Chỉ `GET`, đúng với các route mẫu |
| `allow_headers` | Các tên header yêu cầu bổ sung được cho phép | Không bổ sung header riêng |
| `allow_credentials` | Cho phép trình duyệt chia sẻ phản hồi trong chế độ có credentials | `False` vì API mẫu công khai, không dùng phiên đăng nhập |
| `expose_headers` | Các response header bổ sung mà JavaScript được đọc | Không bổ sung |
| `max_age` | Thời gian trình duyệt được cache kết quả preflight | 300 giây trong ví dụ |

`allow_headers=[]` không có nghĩa là cấm mọi request header. Các header thuộc tập được CORS cho phép sẵn vẫn được xử lý theo quy tắc của trình duyệt và middleware. Tương tự, `expose_headers=[]` không che mọi response header; JavaScript vẫn có thể đọc tập response header được CORS cho phép sẵn.

Không cần thêm `OPTIONS` vào danh sách quyền nghiệp vụ chỉ để middleware trả lời preflight. `allow_methods` phải phản ánh những phương thức ứng dụng thật sự định hỗ trợ cho truy cập cross-origin. Đừng suy luận rằng bỏ một phương thức khỏi CORS sẽ làm route tương ứng không tồn tại đối với mọi HTTP client.

### Phiên đăng nhập làm thay đổi quyết định

API mẫu không dùng cookie, vì vậy không bật credentials. Nếu sản phẩm dùng cookie phiên giữa frontend và API khác origin, cần xem xét đồng thời:

1. Danh sách origin vẫn phải là các origin cụ thể do đội vận hành kiểm soát.
2. `allow_credentials` phải phù hợp với việc frontend sử dụng chế độ gửi credentials.
3. Cookie cần các thuộc tính `Secure`, `HttpOnly` và `SameSite` đúng với luồng đăng nhập.
4. Các thao tác thay đổi dữ liệu cần cơ chế chống CSRF phù hợp và kiểm tra phân quyền ở máy chủ.
5. Phương thức và header được cho phép chỉ mở rộng khi API đã có hợp đồng nghiệp vụ tương ứng.

Khác origin không đồng nghĩa với khác site. Hai tên `console.example.test` và `api.example.test` trên HTTPS khác origin nhưng có thể cùng site theo cách trình duyệt đánh giá cookie. Vì vậy không chọn `SameSite=None` chỉ vì hai ứng dụng dùng hai subdomain. Cần đánh giá luồng thực tế, kể cả nhà cung cấp đăng nhập và chuyển hướng. Nếu thực sự cần cookie cross-site với `SameSite=None`, cookie đó phải có `Secure` và vẫn cần thiết kế chống CSRF.

Quyền CORS không phải quyền đọc dữ liệu trong nghiệp vụ. Dù origin được chấp nhận, endpoint vẫn phải xác thực và phân quyền cho từng tài nguyên nếu dữ liệu không công khai.

## Sản phẩm mẫu: API chỉ đọc qua một proxy

**Kịch bản đầu-cuối:** Nhóm phát hành danh mục công khai gồm hai mục `sample-a`, `sample-b`. Frontend chính ở `https://console.example.test` đọc API tại `api.example.test`; proxy kết thúc TLS và chuyển tiếp tới Uvicorn trên cùng máy qua `127.0.0.1:8000`. Không có phiên đăng nhập; frontend preview không thuộc phạm vi production.

**Sản phẩm đầu ra:** `app.py` với hai route chỉ đọc, hợp đồng khởi động backend dưới đây và `test_boundary.py` gồm bốn kiểm tra cục bộ. Luồng hợp lệ trả `{"status": "ok"}` cho `/healthz` và `{"items": ["sample-a", "sample-b"]}` cho `/v1/catalog`; cấu hình không thêm origin, host hay peer ngoài danh mục đã duyệt.

### Cấu hình ASGI tối thiểu và có chủ đích

Ví dụ dưới đây có hai endpoint chỉ đọc, trả về dữ liệu tổng hợp cố định. Nó minh họa ranh giới HTTP, không phải một hệ thống xác thực hay một ứng dụng sản xuất hoàn chỉnh. Không có kết nối cơ sở dữ liệu, tác vụ nền hoặc lệnh thay đổi trạng thái.

Các thư viện cần có trong môi trường dự án gồm `fastapi`, `uvicorn`, `httpx` và `pytest`. Hãy tạo môi trường ảo và chốt phiên bản qua công cụ quản lý phụ thuộc của dự án. CI phải dùng cùng lockfile với bản phát hành. Ví dụ không gán một số phiên bản được đoán cho các thư viện: trước khi áp dụng vào sản phẩm, kiểm tra API và cách xử lý proxy của đúng phiên bản đã khóa.

Tạo nội dung `app.py` trong một dự án học tập riêng:

```python
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware


# Các hằng số là hợp đồng triển khai của ví dụ, không lấy từ yêu cầu HTTP.
ALLOWED_HOSTS = ("api.example.test",)
CORS_ORIGINS = ("https://console.example.test",)
CORS_METHODS = ("GET",)
CORS_HEADERS = ()
CORS_EXPOSE_HEADERS = ()
CORS_CREDENTIALS = False
CORS_MAX_AGE = 300

api = FastAPI(
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@api.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@api.get("/v1/catalog")
def catalog() -> dict[str, list[str]]:
    return {"items": ["sample-a", "sample-b"]}


cors_checked_app = CORSMiddleware(
    api,
    allow_origins=list(CORS_ORIGINS),
    allow_methods=list(CORS_METHODS),
    allow_headers=list(CORS_HEADERS),
    allow_credentials=CORS_CREDENTIALS,
    expose_headers=list(CORS_EXPOSE_HEADERS),
    max_age=CORS_MAX_AGE,
)

app = TrustedHostMiddleware(
    cors_checked_app,
    allowed_hosts=list(ALLOWED_HOSTS),
    www_redirect=False,
)
```

#### Vì sao cấu hình như vậy?

**Origin và host khớp chính xác.** Không dùng biểu thức chính quy hoặc wildcard khi bài toán chỉ có một frontend và một API. Việc thêm tên mới là một thay đổi cấu hình có thể review, không phải phản chiếu giá trị lấy từ yêu cầu.

**Chỉ cho phép phương thức đang dùng.** Cả hai route là `GET`, nên chính sách CORS chỉ có `GET`. Khi thêm chức năng ghi, cần cập nhật route, phân quyền, hợp đồng API, kiểm thử và chính sách cross-origin cùng nhau.

**Không bật credentials khi chưa cần.** Dữ liệu mẫu công khai. Bật tùy chọn này trước để “sau này dùng” chỉ làm tăng phạm vi cần duy trì mà không phục vụ yêu cầu hiện tại.

**Không phụ thuộc redirect tên miền.** `www_redirect=False` giúp ví dụ có một hostname chuẩn duy nhất. Nếu sản phẩm cần chuyển hướng giữa các tên miền, định nghĩa rõ các tên được công bố và thực hiện chuyển hướng ở lớp đã chọn; không mở rộng danh sách host chỉ để làm mất lỗi cấu hình.

**Kiểm tra host ở lớp ngoài cùng.** Mọi yêu cầu đi vào đối tượng `app`, kể cả preflight, đều đi qua middleware host trước. Sau khi host được chấp nhận, middleware CORS có thể xử lý preflight hoặc chuyển yêu cầu vào FastAPI. CORS vẫn bọc ngoài FastAPI để áp dụng chính sách lên các phản hồi từ ứng dụng bên trong, kể cả phản hồi lỗi. Phản hồi do lớp host từ chối không cần cấp quyền CORS. Thứ tự middleware là một phần của hợp đồng triển khai, không phải chi tiết trang trí.

**Tắt giao diện tài liệu chỉ là lựa chọn cho mẫu nhỏ.** Đây không phải biện pháp thay thế xác thực. Nếu cần tài liệu API ở sản phẩm, hãy công bố hoặc giới hạn nó theo yêu cầu của sản phẩm, thay vì coi việc ẩn route tài liệu là một ranh giới bảo mật.

Nếu code ứng dụng còn bao gồm middleware theo dõi, phiên đăng nhập, chuyển hướng HTTPS hoặc xử lý ngoại lệ riêng, hãy ghi lại thứ tự bọc và kiểm tra hành vi trên đúng phiên bản framework. Không thêm một middleware proxy thứ hai một cách máy móc nếu máy chủ ASGI đã xử lý thông tin proxy ở đầu vào.

### Proxy tin cậy là một ranh giới triển khai

Trong một triển khai thường gặp, trình duyệt không kết nối trực tiếp tới tiến trình Python:

```mermaid
flowchart TD
    B["Trình duyệt tại console.example.test"] -->|HTTPS tới api.example.test| P["Proxy kết thúc TLS và chuẩn hóa metadata"]
    P -->|HTTP qua loopback đã giới hạn| U["Uvicorn tin peer 127.0.0.1"]
    U --> H["Middleware kiểm tra host API"]
    H --> C["Middleware CORS"]
    C -->|GET hợp lệ| F["FastAPI xử lý route chỉ đọc"]
    F --> J["Phản hồi JSON theo hợp đồng"]
    C -->|Preflight theo chính sách| O["Phản hồi chính sách CORS"]
    J --> R["Trình duyệt áp dụng quyền đọc"]
    O --> R
```

Sau khi proxy kết thúc TLS, kết nối tới backend có thể dùng HTTP nội bộ. Nếu không có thông tin đáng tin cậy về kết nối ban đầu, ứng dụng có thể hiểu sai scheme. Điều đó ảnh hưởng tới URL tuyệt đối, chuyển hướng, callback đăng nhập hoặc chính sách cookie. Địa chỉ khách hàng mà ứng dụng ghi nhận cũng có thể chỉ là địa chỉ proxy.

Các metadata chuyển tiếp, thường gắn với những tên như `X-Forwarded-Proto`, `X-Forwarded-For` hoặc `Forwarded`, chỉ có giá trị khi chúng đến từ một nguồn được xác định và được xử lý theo chính sách rõ ràng. Sự có mặt của một header không làm nó trở thành dữ liệu đáng tin.

#### Hợp đồng cho một proxy trên cùng máy

Ví dụ chọn đúng một kiến trúc: proxy và Uvicorn trên cùng máy, proxy kết nối backend qua IPv4 loopback. Chỉ máy chủ và các tiến trình được tin cậy mới có quyền tiếp cận đường backend này.

| Thuộc tính | Giá trị của kiến trúc mẫu |
| --- | --- |
| Host công khai của API | `api.example.test` |
| Điểm kết thúc HTTPS | Reverse proxy |
| Địa chỉ backend | `127.0.0.1:8000` |
| Nguồn kết nối proxy được backend tin cậy | `127.0.0.1` |
| Origin frontend được cấp quyền CORS | `https://console.example.test` |
| Truy cập backend trực tiếp từ mạng bên ngoài | Không được công bố |

Lệnh khởi động dành cho đúng kiến trúc đó:

```bash
uvicorn app:app \
  --host 127.0.0.1 \
  --port 8000 \
  --proxy-headers \
  --forwarded-allow-ips 127.0.0.1
```

Đây là lệnh vận hành backend, không phải bài kiểm tra yêu cầu HTTP. Chỉ dùng nó khi ranh giới máy và loopback đúng như bảng. Địa chỉ được tin cậy ở đây là địa chỉ peer mà Uvicorn nhìn thấy trên kết nối trực tiếp, không phải IP của người dùng cuối.

Binding loopback không cách ly các tiến trình cục bộ khỏi nhau. Nếu máy chạy khối lượng công việc không đáng tin, cần cơ chế cách ly và kiểm soát truy cập mạnh hơn; không coi mọi tiến trình cục bộ là đáng tin chỉ vì ví dụ dùng loopback.

Trong container hoặc cụm nhiều máy, `127.0.0.1` có ý nghĩa bên trong network namespace tương ứng. Không sao chép nguyên cấu hình này sang mô hình proxy ở container khác. Đội vận hành phải xác định peer thực sự tới backend, đường mạng được phép và cách biểu diễn nguồn proxy mà phiên bản máy chủ hỗ trợ. Chỉ sau khi hợp đồng đó rõ ràng mới tạo cấu hình triển khai tương ứng.

#### Trách nhiệm ở từng phía

Reverse proxy cần:

- Chỉ định tuyến các host công khai đã khai báo và dùng chứng chỉ TLS phù hợp.
- Gửi hostname chuẩn của API tới upstream theo hợp đồng với middleware host.
- Tạo metadata chuyển tiếp từ ngữ cảnh kết nối mà proxy trực tiếp kiểm soát; xử lý metadata nhận từ trước theo chính sách của chuỗi proxy.
- Không chuyển tiếp tùy ý một chuỗi metadata không có nguồn gốc rõ ràng.
- Giới hạn cổng backend, thời gian chờ, kích thước nội dung và các quyền truy cập quản trị.

Máy chủ Python cần:

- Chỉ tin nguồn proxy đã được xác định ở kết nối trực tiếp.
- Chỉ bật xử lý metadata mà kiến trúc cần và máy chủ thực sự hỗ trợ.
- Tránh việc nhiều lớp cùng diễn giải lại metadata theo các giả định khác nhau.
- Duy trì allowlist host riêng với allowlist proxy.

Với Uvicorn, việc bật xử lý proxy không đồng nghĩa máy chủ xử lý mọi header có chữ “forwarded”. Cơ chế proxy headers của Uvicorn xử lý thông tin scheme và địa chỉ khách hàng qua các header mà nó hỗ trợ; không được suy diễn rằng `X-Forwarded-Host` tự động trở thành host mà `TrustedHostMiddleware` kiểm tra. Hợp đồng của ví dụ yêu cầu proxy gửi host chuẩn của API ở đầu vào backend, không dựa vào một bước đổi host ngầm.

Với ứng dụng WSGI, nguyên tắc vẫn giữ nguyên nhưng công cụ khác. Chẳng hạn một middleware nhận biết proxy có thể yêu cầu số hop tin cậy cho từng loại metadata. Số hop là đặc điểm của đường triển khai, không phải số tùy ý để thử cho tới khi URL hiển thị đúng. Không mang nguyên cờ Uvicorn sang máy chủ WSGI.

#### Khi có nhiều tầng proxy

Nếu lưu lượng đi qua CDN, cân bằng tải rồi ingress, cần lập sơ đồ đường đi trước khi cấu hình. Ghi rõ:

1. Thành phần nào chấm dứt TLS ở mỗi chặng.
2. Thành phần nào được phép kết nối với chặng kế tiếp.
3. Thành phần nào tạo hoặc chuẩn hóa từng loại metadata.
4. Địa chỉ peer mà tiến trình Python thực sự nhận.
5. Chính sách khi thiếu metadata cần thiết hoặc xuất hiện một đường mạng ngoài thiết kế.

Không gộp ba câu hỏi “đâu là địa chỉ khách hàng?”, “đâu là host công khai?” và “kết nối ban đầu có HTTPS không?” thành một cờ tin cậy chung. Hãy quyết định cho từng dữ liệu. Nếu hạ tầng không bảo đảm được nguồn gốc của một loại metadata, ứng dụng không nên dùng nó để đưa ra quyết định bảo mật.

### Kiểm tra cấu hình và hợp đồng cục bộ an toàn

Có hai việc khác nhau cần kiểm tra: các hằng số có giữ đúng chính sách đã duyệt không, và ứng dụng có trả phản hồi bình thường trong đường chạy được phép không. Bộ kiểm tra dưới đây chỉ thực hiện hai việc đó.

Các kiểm tra không dựng máy chủ công khai, không truy cập miền bên ngoài, không sửa hoặc tự tạo request header, không sử dụng dữ liệu tấn công và không mô phỏng một nguồn proxy khác. `TestClient` chạy ứng dụng ASGI ngay trong tiến trình kiểm thử; hostname trong `base_url` là ngữ cảnh URL của hợp đồng cục bộ, không kích hoạt tra cứu DNS ra Internet.

Tạo `test_boundary.py` cạnh `app.py`:

```python
from urllib.parse import urlsplit

from fastapi.testclient import TestClient

from app import (
    ALLOWED_HOSTS,
    CORS_CREDENTIALS,
    CORS_EXPOSE_HEADERS,
    CORS_HEADERS,
    CORS_MAX_AGE,
    CORS_METHODS,
    CORS_ORIGINS,
    app,
)


def test_reviewed_origin_and_host_inventory():
    assert ALLOWED_HOSTS == ("api.example.test",)
    assert CORS_ORIGINS == ("https://console.example.test",)

    for origin in CORS_ORIGINS:
        parsed = urlsplit(origin)
        assert parsed.scheme == "https"
        assert parsed.hostname == "console.example.test"
        assert parsed.port is None
        assert parsed.username is None
        assert parsed.password is None
        assert parsed.path == ""
        assert parsed.query == ""
        assert parsed.fragment == ""


def test_reviewed_read_only_cors_contract():
    assert CORS_METHODS == ("GET",)
    assert CORS_HEADERS == ()
    assert CORS_EXPOSE_HEADERS == ()
    assert CORS_CREDENTIALS is False
    assert CORS_MAX_AGE == 300


def test_health_contract_on_the_configured_host():
    with TestClient(
        app,
        base_url="https://api.example.test",
        follow_redirects=False,
    ) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_catalog_contract_on_the_configured_host():
    with TestClient(
        app,
        base_url="https://api.example.test",
        follow_redirects=False,
    ) as client:
        response = client.get("/v1/catalog")

    assert response.status_code == 200
    assert response.json() == {"items": ["sample-a", "sample-b"]}
```

Trong môi trường học tập đã có các phụ thuộc, có thể chạy bộ kiểm tra bằng:

```bash
pytest -q test_boundary.py
```

Kết quả kỳ vọng của ví dụ là bốn kiểm tra thành công. Đây là kỳ vọng để người học tự đối chiếu, không phải một báo cáo rằng bộ kiểm tra đã được chạy trên hạ tầng triển khai của họ.

#### Bộ kiểm tra này chứng minh gì?

- Danh sách origin và host vẫn đúng với danh mục đã được duyệt.
- Chính sách mẫu chưa bị mở rộng thêm phương thức, header hoặc credentials ngoài yêu cầu.
- Hai route trả về hợp đồng dữ liệu đúng khi ứng dụng nhận URL cục bộ hợp lệ.
- Test chạy qua đối tượng `app` đã bọc middleware, không chỉ gọi hàm route trực tiếp.

#### Bộ kiểm tra này chưa chứng minh gì?

Nó không mô phỏng trình duyệt thực hiện CORS, không kiểm tra đường TLS, firewall, chuỗi proxy, cookie đăng nhập hoặc tính đúng của metadata trên hạ tầng thật. `https` trong `base_url` của `TestClient` chỉ tạo ngữ cảnh URL cho kiểm tra trong tiến trình; nó không thiết lập một kết nối TLS. Bộ test cũng không khởi động Uvicorn, nên không xác nhận các cờ xử lý proxy của máy chủ.

Các giới hạn đó là có chủ đích. Review manifest triển khai, xác nhận cách ly mạng và kiểm tra tích hợp dương tính trong môi trường do nhóm sở hữu là những bước riêng. Không suy từ việc unit test thành công sang kết luận “toàn bộ cấu hình biên mạng đã an toàn”.

**Trường hợp biên của sản phẩm mẫu:** Nếu proxy chuyển sang container khác, giả định “peer trực tiếp là `127.0.0.1`” không còn được bảo đảm. Dừng phê duyệt cấu hình phát hành hiện tại; yêu cầu sơ đồ namespace, đường kết nối và peer mới rồi mới cập nhật hợp đồng. Không sửa mã route, bật credentials hay mở rộng CORS để xử lý sự thay đổi hạ tầng này.

**Nghiệm thu đầu-cuối của mẫu:** Bốn kiểm tra chỉ xác nhận hai danh mục cấu hình cùng hai phản hồi dương tính trong tiến trình. Hồ sơ phát hành còn phải đối chiếu lệnh khởi động, host upstream và đường mạng với bảng kiến trúc; chỉ khi hai phần bằng chứng đều phù hợp mới coi cấu hình mẫu sẵn sàng cho bước tích hợp thuộc quyền quản lý của nhóm.

## Đưa cấu hình vào vòng đời phát hành Python

### Tách cấu hình theo môi trường

Môi trường phát triển, kiểm thử, staging và production có danh mục origin, host và proxy riêng. Danh mục nên được quản lý như dữ liệu có chủ sở hữu, có review và có ngày kiểm tra lại.

| Nhóm cấu hình | Chủ sở hữu cần xác nhận | Ví dụ câu hỏi trước phát hành |
| --- | --- | --- |
| Origin frontend | Nhóm frontend và nhóm bảo mật ứng dụng | Origin nào còn sử dụng? Ai kiểm soát mã được phát hành tại đó? |
| Host API | Nhóm backend và hạ tầng | Host có DNS, chứng chỉ và route ingress tương ứng không? |
| Peer proxy tin cậy | Nhóm hạ tầng | Backend chỉ nhận kết nối qua đường mạng đã thiết kế chưa? |
| Credentials và cookie | Nhóm phụ trách xác thực | Có thật sự cần gửi phiên qua origin không? Luồng CSRF được xử lý ở đâu? |
| Phụ thuộc Python | Nhóm backend | Lockfile, môi trường CI và artifact phát hành có cùng tập phiên bản không? |

Không thêm origin của máy cá nhân vào cấu hình sản xuất chỉ để tiện gỡ lỗi. Không cho một môi trường preview vào danh sách lâu dài nếu không có yêu cầu và chủ sở hữu tương ứng. Những môi trường tạm thời cần thời hạn rõ ràng và quy trình loại bỏ.

Nếu đọc cấu hình từ biến môi trường, hãy dùng một định dạng được chỉ định rõ, phân tích bằng bộ đọc phù hợp và kiểm tra schema lúc khởi động. Giá trị bắt buộc bị thiếu hoặc không hợp lệ phải làm ứng dụng dừng khởi động với lỗi cấu hình rõ ràng. Không tự chuyển sang chính sách rộng hơn. Log tên trường gặp lỗi là đủ; tránh ghi toàn bộ biến môi trường vì chúng có thể chứa bí mật khác.

### Giữ một nơi phát chính sách CORS

Reverse proxy và ứng dụng có thể đều hỗ trợ CORS, nhưng nên chọn một nơi chịu trách nhiệm phát chính sách cuối cùng. Các response header trùng hoặc mâu thuẫn làm hành vi trình duyệt khó đoán và khó bảo trì.

Nếu chính sách được sinh ở ứng dụng như ví dụ, proxy không tự thêm một chính sách CORS khác. Nếu sản phẩm chủ động chuyển trách nhiệm sang ingress, thay đổi đó phải được review cùng cách xử lý lỗi, cache và các endpoint liên quan. Không duy trì hai bản allowlist thủ công rồi hy vọng chúng luôn giống nhau.

Với phản hồi được tạo khác nhau theo origin, các tầng cache phải giữ đúng sự phân biệt cần thiết. Middleware CORS có thể thiết lập `Vary: Origin` khi trả origin cụ thể; cấu hình CDN hoặc reverse proxy phải tôn trọng cơ chế biến thể tương ứng. CORS không phải chính sách cache dữ liệu riêng tư. Endpoint có dữ liệu cá nhân vẫn cần quy tắc cache phù hợp với xác thực và tính nhạy cảm của dữ liệu.

`max_age` chỉ điều khiển cache preflight, không phải thời gian sống của dữ liệu API. Một thay đổi allowlist có thể chưa được mọi trình duyệt phản ánh ngay lập tức do cache preflight. Chọn thời gian phù hợp với nhịp thay đổi và quy trình khôi phục cấu hình.

### Không chỉ có ba allowlist

Cấu hình này cần đi cùng các biện pháp vận hành thông thường:

- Tắt chế độ debug ở production và không dùng máy chủ phát triển làm máy chủ phục vụ công khai.
- Quản lý bí mật ngoài mã nguồn và artifact; giới hạn quyền đọc bí mật cho tiến trình cần dùng.
- Chỉ công bố cổng ingress dự kiến; backend, giao diện quản trị cơ sở dữ liệu và hàng đợi tác vụ không được mở ngoài nhu cầu.
- Giới hạn kích thước yêu cầu và thời gian xử lý ở những lớp thích hợp; kiểm thử bằng trường hợp nghiệp vụ thông thường.
- Theo dõi lỗi cấu hình host, lỗi khởi động và lỗi upstream theo mã trạng thái hoặc nhóm lỗi, không ghi cookie, token hay dữ liệu cá nhân vào log.
- Chốt phiên bản phụ thuộc, kiểm tra bản cập nhật bảo mật và phát hành artifact có thể truy vết.
- Có bản cấu hình đã duyệt để khôi phục khi phát hành lỗi; không khôi phục bằng cách mở rộng tạm thời ranh giới tin cậy.

Tác vụ nền không thực thi trong trình duyệt, vì vậy không chịu ràng buộc CORS như frontend. Worker vẫn cần xác thực khi gọi API, quyền cơ sở dữ liệu tối thiểu và cấu hình mạng đúng. Không dùng việc “API đã bật CORS” như lý do bỏ bảo vệ đường liên lạc giữa các dịch vụ.

## Lỗi thường gặp và cách sửa

Khi có lỗi tích hợp, bắt đầu bằng sơ đồ triển khai và cấu hình đã duyệt. Không thay đổi nhiều ranh giới cùng một lúc. Bảng dưới đây dùng quan sát trong sử dụng bình thường và đối chiếu cấu hình, không yêu cầu tạo lưu lượng bất thường.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| JavaScript không đọc được phản hồi dù API đã xử lý; dùng URL một trang làm mục CORS | Origin không chứa đường dẫn; mục cấu hình có path hoặc khác cổng sẽ không khớp origin frontend | Đối chiếu bộ ba scheme, host, cổng của frontend; production mẫu chỉ giữ `https://console.example.test`, không có path hay dấu `/` cuối |
| Health check không đạt sau khi đổi tên miền; chép danh sách origin vào `ALLOWED_HOSTS` | Hai danh sách có vai trò khác nhau, có thể khiến host API hợp lệ không được chấp nhận | Đối chiếu URL health check, ingress và tên upstream; dùng `api.example.test` cho host, giữ origin frontend ở cấu hình CORS riêng |
| URL tuyệt đối có scheme không phù hợp; sao chép cấu hình proxy từ một kiến trúc khác | Peer hoặc điểm kết thúc TLS không đúng giả định nên ứng dụng không nhận ngữ cảnh kết nối cần thiết | Đọc manifest, xác định peer trực tiếp và lớp khôi phục scheme; chỉ dùng `127.0.0.1` khi proxy thực sự kết nối qua IPv4 loopback cùng máy |
| Thay đổi CORS chỉ ảnh hưởng một số phiên trình duyệt; coi `max_age` là TTL dữ liệu API | Cache preflight còn hiệu lực hoặc cache trung gian chưa giữ đúng biến thể theo origin, làm kết quả khác nhau giữa các phiên | Kiểm tra `max_age=300` trong mẫu, phiên bản cấu hình đang phục vụ và quy tắc `Vary: Origin`; quản lý cache dữ liệu API bằng chính sách riêng |
| Unit test đạt nhưng staging chưa đúng; coi `https` trong `TestClient` là đã kiểm tra TLS thật | Test trong tiến trình không đi qua ingress, TLS hay firewall, nên bỏ sót sai khác triển khai | Giữ test cục bộ, bổ sung đối chiếu manifest và xác nhận luồng dương tính ở môi trường nhóm sở hữu; không nới allowlist để làm mất triệu chứng |
| Phản hồi có chính sách CORS trùng hoặc mâu thuẫn do bật ở cả proxy và ứng dụng | Hai nơi phát chính sách có thể lệch danh mục, khiến trình duyệt không chấp nhận phản hồi | Chọn một nơi phát chính sách cuối cùng; với mẫu này giữ tại ứng dụng, bỏ cấu hình thêm CORS ở proxy và review cả phản hồi lỗi |

Khi cần hỗ trợ vận hành, báo các thông tin không nhạy cảm: mã bản phát hành, môi trường, tên cấu hình liên quan và lớp đang trả lỗi. Không đính kèm cookie, token hoặc toàn bộ log yêu cầu chỉ để mô tả một lỗi CORS.

## Bài thực hành

Thực hiện bốn bài độc lập bằng tài liệu cấu hình hoặc kiểm tra tĩnh cục bộ. Không gửi yêu cầu mạng, không tự tạo request header và không khởi động máy chủ để làm các bài này.

1. **Lập danh mục production.** Đầu vào: API công khai `api.example.test`, frontend `https://console.example.test`, chỉ có route `GET`, không dùng cookie và không có header riêng. Đầu ra: bảng giá trị cho `ALLOWED_HOSTS`, `CORS_ORIGINS`, `CORS_METHODS`, `CORS_HEADERS`, `CORS_EXPOSE_HEADERS`, `CORS_CREDENTIALS` và `CORS_MAX_AGE` với cache preflight 300 giây; ghi hai điều kiện kiểm tra tĩnh để giữ nguyên danh mục.
2. **Xử lý biên môi trường preview.** Đầu vào: production dùng API `api.example.test` và frontend `https://console.example.test`; preview `https://preview.example.test` chỉ được dùng API staging `api-staging.example.test`. Cả hai API chỉ đọc, không cookie. Đầu ra: hai danh mục host/origin riêng, quyết định về việc thêm preview vào production và một điều kiện phải kiểm tra trước khi duyệt tên miền tạm thời.
3. **Rà soát hợp đồng proxy thay đổi.** Đầu vào: bản hiện tại có proxy cùng máy, backend `127.0.0.1:8000`, peer tin cậy `127.0.0.1`; bản đề xuất chuyển proxy sang container khác nhưng chưa cung cấp network namespace hay peer backend thực nhận. Đầu ra: sơ đồ đường đi hiện tại, kết luận có thể duyệt nguyên cấu hình hay không và ít nhất năm dữ kiện cần bổ sung. Không tự điền địa chỉ tin cậy mới.
4. **Thiết kế hồ sơ phát hành tính năng có phiên.** Đầu vào: API hiện chỉ đọc; sản phẩm dự kiến thêm `POST /v1/preferences` cho người dùng đã đăng nhập bằng cookie, vẫn dùng hai origin HTTPS `console.example.test` và `api.example.test`; chưa chốt luồng nhà cung cấp đăng nhập. Đầu ra: bảng hạng mục cần phê duyệt về xác thực, phân quyền, CSRF, cookie, CORS và kiểm thử; nêu ba bằng chứng hạ tầng mà unit test trong tiến trình không cung cấp. Chỉ lập thiết kế, không bật credentials hoặc viết route mới.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. `ALLOWED_HOSTS=("api.example.test",)`, `CORS_ORIGINS=("https://console.example.test",)`, `CORS_METHODS=("GET",)`, `CORS_HEADERS=()`, `CORS_EXPOSE_HEADERS=()`, `CORS_CREDENTIALS=False`, `CORS_MAX_AGE=300`. Hai kiểm tra tĩnh nên so sánh chính xác hai tuple host/origin và so sánh nhóm quyền còn lại với các giá trị đã duyệt. So sánh chính xác giúp phát hiện việc mở rộng danh mục ngoài yêu cầu; kiểm tra origin phải xác nhận không có path, query hoặc fragment.
2. Production giữ host `api.example.test` và origin `https://console.example.test`; staging dùng host `api-staging.example.test` và origin `https://preview.example.test`. Không đưa preview vào production vì nó không có nhu cầu nghiệp vụ ở đó. Trước khi duyệt tên miền tạm thời, xác nhận chủ sở hữu và thời hạn loại bỏ; hai dữ kiện này giúp tránh quyền tồn tại lâu hơn môi trường.
3. Sơ đồ hiện tại: trình duyệt → HTTPS → proxy cùng máy → HTTP loopback `127.0.0.1:8000` → Uvicorn → host middleware → CORS → FastAPI. Chưa thể duyệt nguyên cấu hình, vì loopback phụ thuộc namespace. Cần bổ sung namespace của từng tiến trình, địa chỉ backend lắng nghe, peer trực tiếp tới Uvicorn, kiểm soát đường kết nối, TLS từng chặng, host upstream, nơi tạo metadata và tùy chọn hỗ trợ của phiên bản máy chủ. Khi chưa rõ peer thì giữ quyết định phát hành ở trạng thái chờ, không đoán danh sách tin cậy.
4. Hồ sơ phải chỉ rõ cơ chế xác thực phiên, quyền sửa tài nguyên của từng người dùng, chống CSRF cho thao tác ghi, thuộc tính `Secure`/`HttpOnly`/`SameSite` và luồng đăng nhập, nhu cầu credentials cùng phương thức/header cụ thể, kiểm thử chức năng cùng kiểm tra cấu hình. Hai subdomain khác origin chưa đủ để kết luận phải dùng `SameSite=None`; cần dữ kiện site và luồng chuyển hướng. Ba bằng chứng còn thiếu có thể là TLS thật, cách ly cổng backend và đường proxy/metadata trên hạ tầng. Unit test không đi qua những lớp đó nên không thể thay thế hồ sơ tích hợp.

</details>

## Câu hỏi tự kiểm tra

1. Công cụ dòng lệnh gọi HTTP có bị CORS chặn như JavaScript trong trình duyệt không? Vì sao API vẫn cần xác thực?
2. Hai URL `https://console.example.test/dashboard` và `https://console.example.test/settings` có khác origin không? Nếu thêm cổng 8443 thì sao?
3. Vì sao `allow_headers=[]` và `expose_headers=[]` không có nghĩa là mọi header đều bị cấm đọc hoặc gửi?
4. Vì sao cho phép `GET` trong `allow_methods` không phải là một quy tắc phân quyền endpoint và không cần thêm `OPTIONS` chỉ để trả lời preflight?
5. Peer proxy tin cậy khác IP người dùng cuối như thế nào? Bật proxy headers có tự xác định host cho middleware host không?
6. Vì sao CORS vẫn cần kiểm soát CSRF và cache riêng tư riêng biệt? `max_age` có giải quyết hai việc đó không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không. CORS là chính sách quyền đọc mà trình duyệt áp dụng cho mã web; HTTP client dòng lệnh không chịu cùng cơ chế đó. Xác thực và phân quyền tại API vẫn cần thiết vì quyền truy cập dữ liệu phải được máy chủ quyết định, không phụ thuộc loại client.
2. Hai URL đầu cùng origin vì chỉ khác đường dẫn. URL HTTPS có cổng 8443 khác origin so với cổng HTTPS mặc định 443, vì origin bao gồm scheme, host và cổng hiệu lực.
3. Các tập header được CORS cho phép sẵn vẫn áp dụng theo quy tắc trình duyệt và middleware. Hai danh sách rỗng chỉ không cấp thêm quyền ngoài các tập sẵn có, phù hợp với mẫu không cần header riêng.
4. `allow_methods` điều khiển chính sách cross-origin được công bố, không xóa route hay thực hiện phân quyền nghiệp vụ cho mọi client. Middleware xử lý preflight riêng; danh sách phương thức phải mô tả thao tác thực tế được cho phép, không phải thêm `OPTIONS` như một quyền nghiệp vụ.
5. Peer là nguồn của kết nối trực tiếp vào backend, trong mẫu là proxy qua `127.0.0.1`; IP người dùng có thể nằm ở chặng trước. Uvicorn xử lý các metadata proxy mà nó hỗ trợ để khôi phục scheme và client, không tự dùng `X-Forwarded-Host` để thay chính sách host. Proxy vẫn phải gửi hostname API đúng hợp đồng.
6. Yêu cầu có thể đã tác động tới máy chủ trước khi trình duyệt quyết định quyền đọc, nên thao tác ghi còn cần chống CSRF. Cache dữ liệu riêng tư cần chính sách theo xác thực và độ nhạy cảm. `max_age` chỉ cache kết quả preflight, không cung cấp hai biện pháp đó.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu origin frontend theo scheme, host và cổng; mỗi mục không có path, query hoặc fragment.
- [ ] Xác nhận host API, DNS, chứng chỉ và route ingress cùng trỏ tới danh mục được duyệt; không dùng origin làm host.
- [ ] Kiểm tra chính xác phương thức, request header bổ sung, exposed header và credentials với hợp đồng API, không có quyền thừa.
- [ ] Ghi nhận một nơi duy nhất phát chính sách CORS và thứ tự bọc host → CORS → FastAPI như thiết kế mẫu.
- [ ] Đối chiếu địa chỉ bind backend, peer trực tiếp được tin cậy và đường mạng cho phép với manifest, không sao chép loopback giữa các namespace.
- [ ] Xác nhận proxy tạo hoặc chuẩn hóa metadata từ ngữ cảnh nó kiểm soát và gửi hostname upstream đúng hợp đồng.
- [ ] Kiểm tra cấu hình cache tôn trọng biến thể theo origin; phân biệt TTL dữ liệu với `max_age` của preflight.
- [ ] Có kết quả kiểm tra tĩnh cùng luồng dương tính trong tiến trình; ghi riêng những lớp TLS, mạng và proxy chưa được kiểm chứng.
- [ ] Nếu dùng phiên, đã duyệt xác thực, phân quyền, CSRF và thuộc tính cookie theo luồng thực tế trước khi bật credentials.
- [ ] Lockfile của CI khớp artifact phát hành; danh mục preview có chủ sở hữu, thời hạn và bản cấu hình khôi phục đã duyệt.

## Điểm cần giữ lại

CORS xác định quyền đọc phản hồi của trình duyệt, allowlist host xác định tên mà ứng dụng chấp nhận, còn cấu hình proxy xác định ai được quyền mô tả kết nối ban đầu. Thiết kế an toàn là thiết kế ba ranh giới riêng, dùng danh mục cụ thể, không mở rộng ngoài nhu cầu và kiểm tra từng ranh giới ở đúng lớp.

Đối với ứng dụng Python, cấu hình này phải đi cùng mã API, lockfile phụ thuộc, máy chủ WSGI hoặc ASGI và manifest hạ tầng trong cùng một quy trình phát hành có thể review. Một unit test xanh là bằng chứng hữu ích cho hợp đồng cục bộ, không phải bằng chứng thay thế cho toàn bộ đường triển khai.

## Tài liệu tham khảo

- [FastAPI: CORS](https://fastapi.tiangolo.com/tutorial/cors/): Tra cứu origin, tham số CORS và cách middleware xử lý yêu cầu trình duyệt.
- [Starlette: Middleware](https://starlette.dev/middleware/): Tra cứu `CORSMiddleware`, `TrustedHostMiddleware`, thứ tự middleware và cách bọc CORS ngoài ứng dụng.
- [Uvicorn: Settings](https://uvicorn.dev/settings/): Tra cứu địa chỉ bind, `--proxy-headers` và phạm vi nguồn tin cậy của `--forwarded-allow-ips` theo phiên bản sử dụng.
- [MDN: Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy): Tra cứu định nghĩa origin và sự khác nhau giữa quyền đọc cross-origin với các tương tác web khác.
