# Token trong query parameter: vì sao không được truyền OAuth Bearer access token qua URL?

Khi truy cập một API được bảo vệ bằng OAuth 2.0, **Bearer access token** là credential mà bên nắm giữ có thể trình để sử dụng quyền đã được cấp. Một cách tích hợp cũ từng đưa token vào URL, chẳng hạn `GET /v1/orders?access_token=...`. Cách này làm credential xuất hiện trong **query string**, nơi nó có thể bị sao chép vào access log, lịch sử trình duyệt, hệ thống giám sát, bản sao lưu, công cụ analytics hoặc bị lộ qua cơ chế chuyển hướng/tham chiếu.

**Kết luận cần áp dụng cho hệ thống mới:** client **không được** truyền OAuth access token trong URI query parameter theo cách mô tả tại RFC 6750 mục 2.3. Đây là yêu cầu **MUST NOT** trong **RFC 9700 — OAuth 2.0 Security Best Current Practice (2025), mục 4.3.2**. Hãy truyền access token tới Resource Server (RS) bằng **`Authorization: Bearer <access_token>` qua HTTPS**, không đặt vào URL.

Bài thuộc chương **Bearer token** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Với **opaque access token**, người nhận không thể đọc scope, audience và thời hạn trực tiếp từ chuỗi token: RS phải xác minh bằng **introspection** hoặc một cơ chế tin cậy tương đương. Tuy nhiên, tính “opaque” **không làm token trong URL an toàn hơn**: bên thứ ba chỉ cần có nguyên bearer secret, không cần giải mã metadata, là có thể thử phát lại khi token còn hiệu lực.

## 1. RFC 6750 và RFC 9700: đọc đúng mức yêu cầu theo thời gian

Hai tài liệu không nên được trích dẫn tách rời:

| Tài liệu | Nội dung liên quan | Ý nghĩa khi thiết kế |
| --- | --- | --- |
| **RFC 6750 mục 2.1 (2012)** | Client nên gửi Bearer token trong HTTP `Authorization` header; RS **MUST** hỗ trợ cách đó | Đây là đường truyền tiêu chuẩn cho API |
| **RFC 6750 mục 2.2 (2012)** | Mô tả truyền token trong `application/x-www-form-urlencoded` request body, với các điều kiện chặt | Chỉ là lựa chọn hạn chế; không dùng request body cho GET |
| **RFC 6750 mục 2.3 (2012)** | Mô tả `access_token` trong URI query; `SHOULD NOT` sử dụng trừ trường hợp không thể truyền theo hai cách trên | Một phương án cũ được ghi nhận, vốn đã **không được khuyến nghị** |
| **RFC 9700 mục 4.3.2 (2025)** | Client **MUST NOT** truyền access token bằng URI query theo RFC 6750 mục 2.3 | Quy tắc bảo mật hiện hành **nghiêm ngặt hơn**; không tiếp tục thiết kế client mới theo cách cũ |

RFC 9700 cập nhật các hướng dẫn bảo mật của RFC 6749 và RFC 6750. Vì vậy, chỉ đọc ví dụ `GET /resource?access_token=...` trong RFC 6750 rồi kết luận “chuẩn cho phép nên có thể dùng” là **không đầy đủ**.

**Phân biệt mức bắt buộc:** trong RFC 6750, RS **MUST** hỗ trợ Authorization header và **MAY** hỗ trợ nhận token qua query; RFC 9700 đặt yêu cầu **MUST NOT đối với client** truyền token qua URI query. Với API mới, cách triển khai an toàn là **không nhận OAuth access token qua query**, tránh duy trì một điểm rò rỉ mà client không nên sử dụng.

### Ví dụ lịch sử — không áp dụng làm thiết kế mới

```http
GET /v1/orders/42?access_token=opq_demo_NOT_REAL HTTP/1.1
Host: orders.example.test
```

Token trên chỉ là ký hiệu giả, không phải credential có thể dùng. Đây là **anti-pattern để nhận diện và loại bỏ**, không phải ví dụ khuyên dùng.

### Ví dụ nên dùng

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_NOT_REAL
Accept: application/json
```

Trong đường truyền an toàn, token được gửi nguyên vẹn trong **header** tới endpoint RS đáng tin cậy qua HTTPS. Không cần biến chuỗi opaque thành JWT, không chèn scope/audience do client tự khai để được chấp nhận.

## 2. So sánh ba cách truyền Bearer token

RFC 6750 mô tả ba cách truyền trong HTTP request tới protected resource. **Client không được dùng hơn một cách trong cùng request**.

| Vị trí | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Authorization header** | `Authorization: Bearer T1` | **Đường nên dùng**; RS theo RFC 6750 phải hỗ trợ |
| **Form-encoded request body** | `access_token=T1` trong body POST đúng điều kiện | Được RFC 6750 mô tả, nhưng không nên dùng khi có thể gửi header; **GET không được dùng phương thức body này** |
| **URI query parameter** | `GET /resource?access_token=T1` | **Không được client sử dụng theo RFC 9700** |

Đừng nhầm `?page=2&sort=desc` — tham số dữ liệu thông thường — với `?access_token=...` — credential có thể cấp quyền truy cập. Query parameter không tự nguy hiểm; **đưa bearer secret vào query parameter** mới là vấn đề chính.

Ngoài ra, `code` và `state` có thể xuất hiện trong URL callback của **Authorization Code flow** theo các quy tắc riêng. Điều này **không** cho phép đặt **access token** vào query của protected API request.

## 3. Vì sao query parameter làm lộ token ngay cả khi dùng HTTPS?

HTTPS bảo vệ dữ liệu **trên đường truyền** giữa những điểm cuối TLS đáng tin cậy, nhưng không ngăn những hệ thống **đã nhận, giải mã TLS hoặc xử lý URL** lưu lại URL đó. Query string thường được quản lý như một phần của request target, không phải trường credential có quy tắc che giấu riêng.

| Nơi rò rỉ tiềm năng | Ví dụ | Vì sao nguy hiểm |
| --- | --- | --- |
| **Reverse proxy / load balancer** | Access log ghi nguyên `GET /orders?access_token=T1` | Người có quyền xem log có thể sao chép token |
| **CDN, WAF, API gateway** | Request URL xuất hiện trong dashboard, rule log, event mẫu | Token lan sang nền tảng quan sát có nhiều người dùng |
| **Trình duyệt** | Lịch sử, bookmark, sao chép link, tab sync | Token có thể tồn tại lâu hơn phiên sử dụng |
| **Referer header** | Điều hướng/tải nội dung từ trang URL chứa token | Tùy referrer policy và loại điều hướng, URL có thể bị chuyển tới đích khác |
| **Ứng dụng frontend** | Router log, analytics, error reporting đọc `location.href` | URL có secret bị đưa vào sản phẩm bên thứ ba |
| **Monitoring/tracing** | APM gắn đầy đủ URL vào span/tag hoặc exception | Bí mật xuất hiện trong trace và bản sao dài hạn |
| **Cache / link preview / crawler** | URL chứa token được lưu làm cache key hoặc preview | Credential có thể bị tái sử dụng hoặc chia sẻ ngoài ý muốn |
| **Ticket hỗ trợ / chat / email** | Người dùng dán URL để báo lỗi | Token trở thành thông tin truy cập được trong nhiều kênh |

Một bearer token bị sao chép có thể bị **replay** trong phần đời còn lại của token và trong phạm vi audience/scope cho phép. Kẻ tấn công **không cần biết token chứa gì** để thử dùng credential đó. Với opaque token, RS chỉ cần introspection thành công và các điều kiện quyền đáp ứng.

### Minh họa luồng rò rỉ

```mermaid
flowchart TD
    C["Client có opaque Bearer token T1"] --> U["URL: /orders?access_token=T1"]
    U --> P["Gateway / reverse proxy"]
    U --> B["Browser history / bookmark / copy link"]
    P --> L["Access log / APM / WAF event"]
    B --> R["Referer / link chia sẻ / đồng bộ"]
    L --> X["Bên không được phép thấy T1"]
    R --> X
    X --> Q["Phát lại T1 khi token còn hiệu lực"]
    Q --> RS["Resource Server"]
    RS --> AS["Introspection với Authorization Server"]
    AS --> RS
    RS --> D["Nếu active, đúng audience, scope và quyền: nguy cơ dữ liệu bị truy cập"]
```

Sơ đồ biểu diễn **nguy cơ**, không khẳng định mọi trình duyệt hoặc mọi cấu hình luôn gửi toàn bộ URL trong Referer. **Referrer-Policy**, đặc biệt `no-referrer`, có thể giảm kênh rò rỉ này, nhưng không giải quyết việc URL đã có mặt trong access log, lịch sử hoặc hệ thống quan sát.

## 4. Không có “opaque URL token” an toàn chỉ nhờ định dạng

Những lập luận sau đều sai:

- **“Token là opaque nên người khác không đọc được quyền.”** Kẻ nắm bearer secret **không cần đọc quyền** để phát lại token.
- **“Token rất dài và random nên bị ghi vào log cũng vô hại.”** Entropy cao ngăn **đoán**, không ngăn **sao chép**.
- **“URL dùng HTTPS nên bí mật.”** HTTPS không ngăn server/proxy/APM hoặc người dùng lưu/chia sẻ URL.
- **“Token chỉ có scope read.”** Token bị lộ vẫn có thể bị lạm dụng để đọc dữ liệu trong phạm vi được cấp; scope tối thiểu chỉ **giảm thiệt hại**.
- **“Token chỉ sống 15 phút.”** Thời hạn ngắn giảm cửa sổ lạm dụng, nhưng không bảo vệ trong 15 phút đó.
- **“AS có introspection nên token bị lộ sẽ tự bị chặn.”** Introspection không tự phát hiện người cầm bearer token là ai; nếu token chưa bị thu hồi và đúng policy, nó có thể được chấp nhận.
- **“Tôi xóa query khỏi address bar bằng JavaScript ngay khi trang load.”** Trình duyệt, proxy, access log, redirect và bên thứ ba có thể đã nhận URL **trước khi JavaScript chạy**.

Ngay cả khi token là **JWT access token**, chứa chữ ký hợp lệ và claim `aud`/`scope`, việc đưa JWT bearer vào query **vẫn làm lộ credential**. Định dạng opaque hay JWT không thay đổi quy tắc an toàn ở tầng HTTP.

## 5. Ví dụ HTTP: sai và đúng

### 5.1. Cách cũ không nên dùng

```http
GET /v1/orders/42?access_token=opq_demo_T1&page=1 HTTP/1.1
Host: orders.example.test
```

Nếu có các tham số khác như `page=1`, RFC 6750 cũ yêu cầu tách chúng đúng quy tắc URI bằng `&`. **Điều đó chỉ mô tả cú pháp lịch sử**; cú pháp đúng **không làm việc đặt bearer secret trong query trở nên an toàn** theo RFC 9700.

### 5.2. Cách đúng: header Bearer

```http
GET /v1/orders/42?page=1 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Ở đây URL chỉ chứa **tham số tài nguyên thông thường**; credential được đặt vào header dành cho xác thực. Trên HTTP client, tránh bật debug dump toàn bộ request header, vì **Authorization header cũng là bí mật** và phải được redact.

### 5.3. Không gửi token hai chỗ

```http
GET /v1/orders/42?access_token=opq_demo_T1 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T2
```

Request này gửi token bằng **hơn một phương thức**, vi phạm RFC 6750. RS nên **từ chối `400 invalid_request`**, không chọn token ở header/query theo thứ tự, không thử cả hai rồi chấp nhận cái hoạt động. Nếu không, hai tầng gateway và backend có thể quyết định dựa trên **hai credential khác nhau**, tạo lỗ hổng xác thực.

### 5.4. Dấu hiệu URL có credential

```text
Không an toàn:
  https://orders.example.test/v1/orders?access_token=<SECRET>
  https://orders.example.test/v1/orders?page=1&access_token=<SECRET>
  https://orders.example.test/v1/orders?access_token=<SECRET>&sort=recent

Chấp nhận được về vị trí credential:
  GET https://orders.example.test/v1/orders?page=1
  Authorization: Bearer <SECRET>
```

Ký hiệu `<SECRET>` không phải token thật. **Không copy token thực vào URL hoặc ví dụ để debug**.

## 6. API nên xử lý query token như thế nào?

Với một API mới chỉ hỗ trợ Bearer header, chính sách rõ nhất là:

1. Nếu có query parameter tên `access_token`, **từ chối ngay** theo chính sách API. Không đọc giá trị làm token, không introspect giá trị đó.
2. Nếu có cả `Authorization: Bearer` và `access_token` trong query, từ chối vì request trộn cơ chế truyền credential. Không chọn một trong hai.
3. Nếu không có query token nhưng không có Bearer credential trên endpoint được bảo vệ, trả **401** và Bearer challenge.
4. Nếu có Bearer header, parse credential an toàn, bảo vệ against duplicate header/control characters/giới hạn kích thước.
5. Xác minh opaque token qua **AS introspection được xác thực** hoặc cache xác minh còn hạn theo policy.
6. Kiểm tra `active`, audience, thời hạn, scope theo method/route và quyền trên bản ghi/tenant.
7. Phân loại lỗi đúng nguyên nhân và luôn **redact** token/header trong mọi log và phản hồi.

### Luồng quyết định

```mermaid
flowchart TD
    A["Request đến Resource Server"] --> B{"URL có access_token query?"}
    B -- "Có" --> E["400 invalid_request; không xử lý như credential"]
    B -- "Không" --> C{"Có Bearer header hợp lệ?"}
    C -- "Không" --> D["401 Bearer challenge"]
    C -- "Có" --> F["Introspection / cache xác minh còn hạn"]
    F --> G{"Có kết quả tin cậy?"}
    G -- "AS lỗi, không có cache" --> H["Không cấp quyền; ví dụ 503"]
    G -- "active=false" --> I["401 invalid_token"]
    G -- "active=true" --> J{"Audience + scope + quyền tài nguyên hợp lệ?"}
    J -- "Không" --> K["401/403 theo nguyên nhân"]
    J -- "Có" --> L["Xử lý request"]
```

**Lưu ý:** sơ đồ mô tả API lựa chọn **chỉ hỗ trợ header**. RFC 9700 đặt `MUST NOT` cho client, nhưng không có nghĩa tất cả triển khai cũ tự ngừng hỗ trợ query ngay lập tức. Nếu đang vận hành một hệ thống legacy, cần có kế hoạch chuyển đổi; trạng thái tương thích cũ **không phải mục tiêu bảo mật lâu dài**.

## 7. Mã Python minh họa chặn OAuth token trong query

Hàm dưới đây dành cho một tầng middleware/ingress đã có URL query được đọc **mà không ghi log raw URL trước đó**. Nó từ chối `access_token` bất kể giá trị rỗng hay có Bearer header. Đây là **bộ lọc vận chuyển**, không phải trình xác minh token.

```python
from urllib.parse import parse_qsl


class InvalidBearerRequest(Exception):
    pass


def reject_query_access_token(raw_query: str) -> None:
    # Không log raw_query: nó có thể đang chứa bearer credential.
    if not isinstance(raw_query, str):
        raise InvalidBearerRequest("malformed query")

    try:
        pairs = parse_qsl(
            raw_query,
            keep_blank_values=True,
            strict_parsing=False,
            encoding="utf-8",
            errors="strict",
            max_num_fields=64,
        )
    except (ValueError, UnicodeDecodeError) as exc:
        raise InvalidBearerRequest("malformed query") from exc

    # Chính sách phòng thủ: chặn tên chuẩn và biến thể khác chữ hoa/thường.
    # RFC dùng tên tham số phân biệt hoa/thường; việc chặn rộng hơn là
    # lựa chọn phòng ngừa rò rỉ, không phải yêu cầu cú pháp RFC.
    if any(name.lower() == "access_token" for name, _ in pairs):
        raise InvalidBearerRequest("oauth_token_in_query_not_allowed")


# Ví dụ kiểm thử với token giả:
for query in (
    "access_token=opq_example",
    "page=1&access_token=opq_example",
    "access%5Ftoken=opq_example",
    "ACCESS_TOKEN=opq_example",
    "access_token=",
):
    try:
        reject_query_access_token(query)
        raise AssertionError("query credential was not rejected")
    except InvalidBearerRequest:
        pass

reject_query_access_token("page=1&sort=recent")
```

**Giới hạn bảo vệ của mã ví dụ:**

- Nó không thay thế HTTP parser, API gateway hay WAF. Parser ở reverse proxy/backend phải thống nhất cách decode query và không ghi credential vào log **trước khi middleware chạy**.
- `max_num_fields=64` là một giới hạn minh họa; cần giới hạn cả **độ dài URL**, số lượng tham số và tài nguyên parser ở tầng ingress.
- Nếu query có byte/encoding bất thường hoặc tham số trùng, chính sách parser của cả hệ thống phải nhất quán. Token trong query nên bị chặn **trước** logic introspection.
- Hàm không kiểm tra `Authorization` header, trạng thái token, issuer, audience, scope, TTL cache hoặc quyền đối tượng. Những bước đó vẫn bắt buộc ở lớp xác thực và phân quyền thích hợp.
- **Không ghi exception kèm raw_query** trong ứng dụng/collector, đặc biệt ở nhánh lỗi percent-decoding hoặc query dài.

Khi triển khai, một endpoint API nên **chỉ có một nguồn credential được chấp nhận**. Nếu có proxy kết thúc TLS, phải bảo vệ đoạn kết nối tới backend, xóa header do client tự giả danh và ngăn truy cập trực tiếp bypass gateway.

## 8. Các HTTP response cần phân biệt

Theo RFC 6750, `invalid_request` khác `invalid_token` và `insufficient_scope`:

| Tình huống | Phản hồi RS thường gặp | Ý nghĩa |
| --- | --- | --- |
| Client gửi access token trong query, API cấm | **`400 Bad Request`**, `invalid_request` | Cơ chế mang credential không được chấp nhận theo chính sách |
| Client gửi token bằng **cả query và Authorization header** | **`400`**, `invalid_request` | Request dùng nhiều phương thức truyền token |
| Request không có credential trên endpoint được bảo vệ | **`401 Unauthorized`**, Bearer challenge | Yêu cầu Bearer credential |
| Bearer header hợp lệ về cú pháp, nhưng AS trả `active: false` | **`401`**, `invalid_token` | Token hết hạn, bị thu hồi, không nhận diện hoặc không được công nhận |
| Bearer token còn hoạt động nhưng **sai audience** | Thường **`401`**, `invalid_token` | Token không hợp lệ với RS hiện tại |
| Bearer token hợp lệ nhưng thiếu scope | **`403 Forbidden`**, `insufficient_scope` | Token không đủ quyền thực hiện thao tác |
| Scope đủ nhưng user/client không có quyền với bản ghi | `403` hoặc `404` theo policy | Authorization nghiệp vụ từ chối |
| AS introspection timeout, không có cache hợp lệ | Có thể **`503 Service Unavailable`** | Chưa xác minh được token, không được cho phép mặc định |

Phản hồi nếu phát hiện `access_token` trong query:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_request"}
```

Không đưa giá trị token hoặc nguyên URL query vào `error_description`, response JSON, `Location` header, tracing hoặc log. Có thể trả **correlation ID không phải credential** để hỗ trợ điều tra.

Thiếu Bearer credential:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Token hợp lệ nhưng scope thiếu:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Những mã HTTP thể hiện chính sách ví dụ; tầng HTTP có thể từ chối URL/header quá lớn bằng một mã lỗi riêng trước middleware. Điều quan trọng là **không đánh đồng query sai phương thức, token không hợp lệ và sự cố AS**.

## 9. Cache-Control và Referrer-Policy: có ích nhưng không “hợp thức hóa” query token

RFC 6750 mục 2.3 có những khuyến nghị lịch sử cho trường hợp client **đã dùng URI query**: client **SHOULD** gửi `Cache-Control: no-store` và phản hồi thành công 2xx của server **SHOULD** có `Cache-Control: private`. Đây là **biện pháp giảm một phần rủi ro**, không thay đổi quy tắc **MUST NOT** ở RFC 9700.

| Header / cấu hình | Giải quyết được gì? | Không giải quyết được gì? |
| --- | --- | --- |
| `Cache-Control: no-store` | Giảm lưu trữ response ở những cache tuân thủ | Không xóa URL khỏi request log hoặc browser history |
| `Cache-Control: private` | Ngăn shared cache lưu response theo cách thông thường | Không ngăn client/browser hoặc máy chủ lưu URL chứa token |
| `Referrer-Policy: no-referrer` | Hạn chế gửi Referer từ trang web trong những yêu cầu phát sinh sau đó | Không loại token khỏi URL ban đầu hoặc các bản log đã được tạo |
| HTTPS/HSTS | Bảo vệ truyền tải, giảm nguy cơ truy cập HTTP không mã hóa | Không ngăn log ở điểm cuối TLS, analytics hoặc người dùng chia sẻ link |
| TTL ngắn, scope/audience hẹp | Giảm thời gian và phạm vi lạm dụng khi token lộ | Không ngăn kẻ tấn công replay token khi vẫn còn hiệu lực |
| Introspection + revocation | Cho phép AS vô hiệu token và RS nhận biết sau khi xác minh | Không có tác dụng bảo vệ **trước khi** sự cố rò rỉ được phát hiện |

Với **API có dữ liệu nhạy cảm**, một phản hồi phù hợp thường sử dụng:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Referrer-Policy: no-referrer
Content-Type: application/json
```

Các header trên chỉ là **phòng thủ bổ sung**, không phải lý do để đưa `access_token` vào query. `Cache-Control: private, no-store` có thể phù hợp hơn cho dữ liệu nhạy cảm so với `private` đơn lẻ, nhưng cần kiểm tra yêu cầu cache của ứng dụng.

## 10. Opaque token và introspection khi client dùng sai đường truyền

Nếu client gửi query token, RS không nên “cứ introspect xem token có thật không” rồi chấp nhận. Việc này vừa **bình thường hóa cách truyền nguy hiểm**, vừa tăng tải AS, dễ làm lộ token hơn trong log của adapter và trong công cụ phân tích lỗi.

Với request đúng đường truyền, quy trình xác minh opaque token:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as orders-api
    participant AS as Authorization Server
    C->>RS: GET /orders/42 + Authorization: Bearer T1
    RS->>RS: Kiểm tra Bearer header, không có token trong query
    RS->>AS: POST /introspect qua TLS + xác thực RS
    AS->>AS: Tra trạng thái T1, thời hạn, chính sách
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS->>RS: Kiểm tra aud, scope, subject, tenant và quyền đơn 42
    RS-->>C: Dữ liệu hoặc mã từ chối theo kết quả
```

Ví dụ introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

**Chú ý:** request introspection sử dụng tham số body `token=...` theo **RFC 7662**. Đây là **giao tiếp RS → AS được bảo vệ**, **không** phải việc client truyền OAuth access token trong URI query của protected API. Cũng đừng nhầm tham số `token` trong body introspection với `access_token` trong query API. AS phải xác thực caller introspection; giá trị trong body và Basic credential đều cần được redact.

Introspection response minh họa:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Theo RFC 7662, `active` là trường cốt lõi; những trường khác là tùy chọn theo hợp đồng AS–RS. RS phải có đủ thông tin đáng tin để kiểm tra audience, scope và các ràng buộc cần thiết. Khi AS trả `{"active": false}`, RS từ chối token. Khi AS timeout, RS **chưa xác minh được**, không được tự cho phép.

## 11. Query token có thể làm lệch kiểm soát scope, audience và cache

Ngay cả khi client gửi token qua header, **chỉ có token** không đủ quyết định quyền. RS cần:

- Xác minh token còn hoạt động/chưa hết hạn/chưa thu hồi.
- Đối chiếu **audience** với RS đang xử lý request, không lấy từ HTTP `Host`/query do client tự điều khiển.
- Đối chiếu **scope đã cấp** với method và operation, không dùng `scope` client tự khai trong URL.
- Kiểm tra **quyền tài nguyên thực tế**, ví dụ đơn hàng thuộc tenant nào.

Nếu cache introspection được dùng, nó phải được thiết kế an toàn:

1. Cache key gắn với **token fingerprint/HMAC**, issuer/AS và ngữ cảnh RS/caller khi cần; không đưa raw token vào tên cache key có thể bị log.
2. Chỉ cache metadata đã được xác minh; RS vẫn áp dụng policy audience/scope cho **từng endpoint**.
3. TTL không vượt thời gian token còn hiệu lực khi có `exp` và phù hợp độ trễ thu hồi chấp nhận được.
4. Cache `active: true` có thể làm trạng thái thu hồi được nhận biết **chậm đến TTL** nếu không có invalidation.
5. Cache đã hết hạn và AS unavailable không được tự coi token còn hoạt động; không fail-open.

**Quan trọng:** không sử dụng URL query làm cache key có chứa bearer token. Mặt khác, việc loại token khỏi query **không thay thế** kiểm tra scope, audience và hạn token. Đây là **hai tầng bảo vệ bổ trợ**.

## 12. Các trường hợp thường viện dẫn để dùng token trong URL

Một số tích hợp khó đặt Authorization header, nhưng **khó tích hợp không cho phép vi phạm quy tắc truyền OAuth access token**.

| Tình huống | Anti-pattern | Hướng thiết kế phù hợp hơn |
| --- | --- | --- |
| **Tải file từ trình duyệt** | `<a href="/download?access_token=T1">` | Dùng ứng dụng/BFF xác thực qua session cookie được bảo vệ, hoặc gọi API bằng `fetch` có header rồi tạo download an toàn theo quy tắc ứng dụng |
| **Ảnh/video tải qua HTML tag** | `<img src="/private.png?access_token=T1">` | Dùng same-origin session/cookie có CSRF và SameSite phù hợp, hoặc backend proxy tài nguyên sau khi xác thực |
| **Server-Sent Events/EventSource** | `/events?access_token=T1` vì API không cho đặt header tùy ý | Dùng cookie/session của same-origin BFF hoặc client streaming có header khi môi trường hỗ trợ |
| **WebSocket handshake** | `wss://api/events?access_token=T1` | Chọn cơ chế xác thực handshake phù hợp nền tảng: session cookie, cơ chế authenticated upgrade được bảo vệ, hoặc một ticket **riêng, ngắn hạn, một lần** theo thiết kế bảo mật đặc thù |
| **Ứng dụng chia sẻ liên kết** | Link `?access_token=...` gửi qua email | Dùng **link capability riêng** với audience, TTL, số lần dùng và quyền giới hạn, không tái sử dụng OAuth Bearer access token; đánh giá rủi ro URL vẫn có thể lộ |
| **CORS/preflight khó cấu hình** | Bỏ header, chuyển token sang query | Cấu hình CORS cho origin cần thiết hoặc dùng BFF; không lấy lỗ hổng làm “giải pháp CORS” |
| **Proxy lược bỏ Authorization** | Gửi token bằng URL vì proxy xử lý sai header | Sửa proxy/gateway, cấu hình chuyển header và trust boundary đúng |

**Ticket một lần hoặc signed/presigned URL** không phải phép biến OAuth access token thành “an toàn khi đưa vào query”. Đó là **mô hình credential khác**, vẫn cần đánh giá riêng về khả năng rò rỉ qua log, referer, cache và chia sẻ. Nếu hệ thống thực sự cần một URL có khả năng cấp quyền (capability URL), phải thiết kế phạm vi, TTL, giới hạn sử dụng, audit và redaction của **chính loại URL đó**; không áp dụng lại bearer access token đa dụng.

Một fragment URL như `#access_token=...` không được gửi tới server trong HTTP request theo cách URI query, nên **không thể được RS xem như bearer credential cho request đó**. Nó cũng không phải đường thay thế được khuyến nghị: fragment có thể bị JavaScript đọc, lịch sử lưu hoặc lộ bởi các cơ chế khác.

## 13. Client mẫu: chuyển từ query sang Authorization header

Trước đây một SDK có thể tạo URL:

```python
# SAI — Ví dụ cũ, không sử dụng trong production.
url = "https://orders.example.test/v1/orders?access_token=" + token
```

Sau khi chuyển đổi, dùng HTTP client có hỗ trợ header:

```python
# Minh họa sử dụng requests; token phải đến từ OAuth flow hợp lệ
# và không được hard-code hoặc ghi vào log.
import requests


def get_orders(access_token: str, session: requests.Session):
    response = session.get(
        "https://orders.example.test/v1/orders",
        headers={"Authorization": "Bearer " + access_token},
        params={"page": 1},
        timeout=(3.0, 10.0),
        allow_redirects=False,
    )
    response.raise_for_status()
    return response.json()
```

Đây là ví dụ **phía client**; cần thư viện được bảo trì và cấu hình TLS tin cậy, retry có giới hạn, không log headers và xử lý 401/403/503 đúng. `allow_redirects=False` là chính sách phòng thủ trong ví dụ để tránh credential vô tình đi theo redirect; khi ứng dụng cần redirect, phải kiểm soát host và không gửi secret tới origin không đáng tin cậy.

**Không in đối tượng request hoàn chỉnh ra log** nếu nó chứa header `Authorization`. Không bao gồm token trong exception text, analytics event, URL monitor hoặc snapshot test.

## 14. Vận hành an toàn tại ingress và hệ thống quan sát

Khi token đã từng được gửi qua query, rủi ro không chỉ nằm ở code ứng dụng mà còn ở **dữ liệu đã được lưu**. Đội vận hành cần xem xét các điểm có thể ghi request URL:

| Tầng | Việc cần làm | Tài liệu vận hành nên xác định |
| --- | --- | --- |
| **Reverse proxy/CDN/WAF** | Không ghi nguyên query nhạy cảm; cấu hình lọc token name và biến thể encoding | Cấu hình log, quyền truy cập, retention |
| **API gateway** | Từ chối query credential, kiểm tra duplicate Authorization; không cho bypass | Policy áp dụng cho tất cả route và version |
| **Application logs** | Chỉ ghi path, route template, status và correlation ID | Quy định redaction, chống log injection |
| **APM/tracing** | Loại query value và Authorization header khỏi span/tag | Sampling, filter tại source và collector |
| **Analytics/error reporting** | Không gửi nguyên `location.href` hoặc URL có token | Scrubbing rule, danh sách dữ liệu cấm |
| **Backup/DLQ/exports** | Kiểm tra bản sao log cũ và quyền đọc | Retention, xóa có kiểm soát, điều tra sự cố |
| **Test fixtures** | Không dùng token thật trong URL hoặc snapshot | Bộ credential giả và kiểm tra secret scanning |

**Khác biệt quan trọng:** nếu middleware ứng dụng từ chối query token nhưng access log của proxy đã ghi URL **trước khi request đến middleware**, lỗ hổng rò rỉ vẫn tồn tại. Do đó phải **redact ở điểm thu thập sớm nhất có thể** và kiểm thử xuyên tầng.

Metric có thể hữu ích:

- `rejected_bearer_query_requests_total` theo route và môi trường (không gắn token value).
- `duplicate_token_transport_requests_total` để phát hiện client gửi cả header và query.
- `introspection_requests_total`, tỉ lệ `active: false` và cache hit/miss (không gắn token vào nhãn).
- `oauth_token_leakage_incidents_total`, thời gian phát hiện/thu hồi token và số điểm dữ liệu đã xử lý.

Không dùng full request URL, raw bearer token, client secret hoặc subject ID nhạy cảm làm **metric label**.

## 15. Khi đã lỡ để token trong URL: phản ứng sự cố

Nếu phát hiện **token thật** có mặt trong URL, xử lý như **có nguy cơ lộ credential**, không chỉ là lỗi format:

1. **Ngăn tiếp tục phát tán:** sửa client/integration gửi header, chặn URL chứa credential, vô hiệu debug log hoặc quy tắc thu thập nguy hiểm. Tránh copy URL chứa token vào ticket hoặc chat.
2. **Xác định phạm vi ảnh hưởng:** thời điểm, route, token family/client/issuer và các nguồn dữ liệu đã có query (gateway, CDN, WAF, APM, browser). Chỉ xử lý bằng định danh được bảo vệ, **không gửi raw token vòng quanh đội điều tra**.
3. **Thu hồi access token có nguy cơ lộ**, dùng endpoint/cơ chế AS phù hợp. Với opaque token, introspection sau thu hồi thường trả `active: false`.
4. **Đánh giá cache RS:** nếu RS đang cache `active: true`, thu hồi ở AS có thể chưa chặn ngay mọi request. Cần invalidation, TTL ngắn hoặc chính sách kiểm tra trực tuyến cho tình huống nhạy cảm.
5. **Xem xét refresh token/credential khác:** chỉ thu hồi theo phạm vi nguy cơ và chính sách; rò rỉ access token **không tự chứng minh** refresh token cũng bị lộ.
6. **Điều tra khả năng replay:** đối chiếu audit bằng correlation ID, fingerprint có kiểm soát, source/route và thời gian; không lấy IP hoặc user-agent làm bằng chứng tuyệt đối về danh tính.
7. **Làm sạch bản sao dữ liệu:** log, backup, exports, dashboard, lỗi đã gửi sang bên thứ ba và lịch sử phân quyền; ưu tiên **thu hồi credential trước**, vì không thể bảo đảm mọi bản sao URL sẽ biến mất.
8. **Ngăn tái diễn:** thêm negative tests, chính sách SDK, lint/check khi review code và kiểm tra thường xuyên log redaction.

Nếu một URL đã được người dùng chia sẻ, chỉ xóa link khỏi UI **không đảm bảo xóa các bản sao**. Thu hồi token vẫn là bước quyết định để chặn replay sau khi RS đã biết trạng thái mới.

## 16. Bảng kiểm thử chống token trong query

Kiểm thử phải đi qua **ingress/proxy, gateway và RS**, không chỉ một hàm parse query:

| Tình huống | Kỳ vọng |
| --- | --- |
| GET `/orders?access_token=T1` | Từ chối query credential, không gọi introspection từ giá trị này |
| GET `/orders?page=1&access_token=T1` | Từ chối dù token không ở vị trí đầu |
| GET `/orders?access%5Ftoken=T1` | Từ chối sau khi tên tham số được decode theo policy |
| GET `/orders?access_token=` | Từ chối; token rỗng vẫn là đường mang credential bị cấm |
| GET `/orders?access_token=T1&access_token=T2` | Từ chối, không chọn giá trị đầu/cuối |
| GET với `Authorization: Bearer T1` **và** query `access_token=T2` | `400 invalid_request`, không chọn credential |
| GET với `Authorization: Bearer T1`, query chỉ có `page=1` | Qua bước transport, tiếp tục xác minh token |
| GET không có Bearer header, query không chứa token | `401` Bearer challenge |
| Bearer header đúng nhưng token đã revoked/expired | `401 invalid_token` sau xác minh |
| Bearer header active nhưng sai audience | Từ chối, thường `401 invalid_token` |
| Bearer header active/đúng audience nhưng thiếu scope | `403 insufficient_scope` |
| Bearer header scope đúng nhưng đối tượng thuộc tenant khác | Từ chối theo quyền dữ liệu |
| Introspection timeout, không có cache xác minh còn hạn | Không cấp quyền; có thể trả `503` |
| Proxy log trước middleware | Kiểm thử cho thấy **không có raw token/query** trong log |
| APM/error dashboard nhận request lỗi | Không ghi nguyên URL chứa bearer credential |
| SDK HTTP tự redirect | Không chuyển Authorization header tới origin khác |
| Link chứa token được người dùng bookmark hoặc preview | Thiết kế không phát hành URL kiểu đó; nếu phát hiện, quy trình xử lý lộ credential |
| Token T1 bị thu hồi khi RS còn cache active | Kiểm tra độ trễ thu hồi theo TTL/invalidation |
| API có đường gọi nội bộ bypass gateway | Backend vẫn bảo vệ token transport và phân quyền |

### Kiểm tra rò rỉ dữ liệu có chủ đích

Dùng **token giả dành riêng cho test** và một chuỗi canary không phải credential production, gửi qua một request thử bị từ chối. Sau đó tìm chuỗi đó trong access log, APM, error tracker, browser/analytics test và bản ghi audit **theo quy trình kiểm thử bảo mật được phép**. Nếu xuất hiện, phải điều chỉnh **redaction hoặc loại bỏ toàn bộ query nhạy cảm ở tầng thu thập**. Không chạy thử bằng token thật.

## 17. Kế hoạch chuyển đổi một hệ thống đang dùng query token

Với một ứng dụng cũ chưa thể thay đổi một lần, có thể tổ chức quá trình loại bỏ anti-pattern theo trình tự:

1. **Lập danh mục** route và SDK đang tạo `?access_token=...` qua phân tích mã nguồn, hợp đồng API và telemetry **đã được scrub**; không tạo thêm log chứa token để kiểm kê.
2. **Bổ sung đường truyền đúng** `Authorization: Bearer` ở client và bảo đảm RS/ingress chấp nhận header theo RFC 6750.
3. **Sửa hạ tầng proxy** để giữ header qua kênh tin cậy; xử lý CORS, WebSocket/SSE, download hoặc browser integration bằng kiến trúc không đưa OAuth access token vào URL.
4. **Đặt chặn token query tại gateway/RS**, trả lỗi rõ và thống nhất; có kế hoạch rollout dành cho client cũ, nhưng đừng duy trì query token như mục tiêu lâu dài.
5. **Triển khai redaction xuyên tầng** trước và trong rollout. Kiểm tra proxy, CDN, APM, audit, log backup và tracing.
6. **Thu hồi token đã lộ nếu cần** sau khi đánh giá rủi ro và ràng buộc cache/invalidation; theo dõi tỷ lệ request bị từ chối, không gắn token thô vào metric.
7. **Khóa chính sách** bằng integration/negative tests để bất kỳ client mới nào không thể tái đưa access token vào query.

Trong giai đoạn chuyển đổi, **đừng tuyên bố một client còn gửi token qua URI query là đã tuân thủ RFC 9700**. Cách hỗ trợ legacy là quyết định quản trị rủi ro ngắn hạn, không phải ngoại lệ được khuyến nghị bởi chuẩn bảo mật hiện hành.

## 18. Checklist và câu hỏi tự kiểm tra

**Checklist trước khi triển khai:**

- Client **không bao giờ** truyền OAuth access token trong URI query parameter theo RFC 9700.
- Client gửi Bearer token trong **Authorization header qua HTTPS** tới đúng RS/endpoint đáng tin cậy; header được redact trong log.
- RS hỗ trợ header Bearer và không dùng query/body client tự khai làm nguồn quyền nếu API không có hợp đồng cho phép.
- Nếu request có cả header và `access_token` trong query, RS từ chối, **không chọn một token tùy ý**.
- Gateway, reverse proxy, CDN, WAF, APM, telemetry, browser integration **không ghi raw URL có bearer secret**.
- Nếu cần protected download, SSE, WebSocket hoặc chia sẻ link, có thiết kế xác thực thích hợp **không tái sử dụng OAuth access token trong URL**.
- RS xác minh opaque token bằng introspection được bảo vệ, hoặc cache xác minh còn hạn; kiểm tra `active`, audience, scope, thời hạn và quyền tài nguyên.
- Token bị thu hồi/hết hạn không được chấp nhận khi RS có trạng thái hiệu lực đủ mới; giới hạn độ trễ cache rõ ràng.
- AS outage không bị biến thành `active: true` hay permission mặc định; có timeout/retry/backoff/circuit breaker và lỗi phụ thuộc phân biệt.
- Khi phát hiện token từng xuất hiện trong URL, có quy trình **thu hồi credential, kiểm tra cache và điều tra bản sao log**.
- Negative tests bao gồm query token, hai nguồn credential, query encoding, proxy log, redirect và token replay.

**Câu hỏi tự kiểm tra:**

1. RFC 6750 mục 2.3 từng mô tả URI query token như thế nào, và RFC 9700 mục 4.3.2 đặt ra yêu cầu mới nào?
2. Vì sao `https://api.example.test/orders?access_token=T1` vẫn nguy hiểm dù đường truyền đã dùng TLS?
3. Tại sao opaque token không thể được coi là “an toàn khi lộ URL” chỉ vì client không đọc được scope/audience từ chuỗi?
4. Nếu request có cả Bearer header và query `access_token`, RS nên chọn token nào?
5. Cache-Control và Referrer-Policy có xóa được token khỏi proxy access log và browser history không?
6. Phân biệt `access_token` ở query API với tham số `token` trong **body introspection** của RFC 7662.
7. Khi cần bảo vệ luồng WebSocket/SSE hoặc link tải file, có những lựa chọn kiến trúc nào tránh đưa OAuth bearer access token vào URL?
8. Vì sao RS vẫn phải kiểm tra audience, scope, thời hạn và quyền bản ghi ngay cả khi client đã chuyển token từ query sang header?
9. Khi phát hiện một bearer token đã được ghi trong log, nên xử lý token, cache introspection và bản sao log theo thứ tự ưu tiên nào?

**Ghi nhớ:** token trong query parameter là một **rủi ro lộ bearer credential tại URL**. RFC 6750 từng ghi nhận cơ chế này nhưng không khuyến nghị; **RFC 9700 hiện yêu cầu client không được dùng**. Đặt access token trong `Authorization: Bearer` qua HTTPS, chặn đường truyền query, bảo vệ log/trace và thiết kế các tích hợp đặc biệt không tái sử dụng OAuth token trong URL. Với opaque token, RS vẫn phải xác minh introspection, audience, scope, hạn/thu hồi, cache và quyền dữ liệu; không bước nào thay thế bước nào.

**Tài liệu chuẩn tham khảo:**

- **RFC 6750**, mục 2.1–2.3, 3.1 và 5 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 9700**, mục 4.3.2 — *Best Current Practice for OAuth 2.0 Security* (cập nhật RFC 6750): https://www.rfc-editor.org/rfc/rfc9700.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 8707** — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
