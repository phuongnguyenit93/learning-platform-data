# Access-Control-Max-Age, Vary: Origin và ảnh hưởng của lưu đệm

Một frontend chạy tại `https://app.example.test` gọi API `https://api.example.test` bằng `PUT` có `Authorization`. Lần đầu, tab Network hiển thị hai request:

```text
OPTIONS /v1/products/42   → 204 No Content
PUT     /v1/products/42   → 200 OK
```

Lần sau, cùng thao tác có thể chỉ còn:

```text
PUT     /v1/products/42   → 200 OK
```

Developer đoán: “Browser bỏ CORS”, “`PUT` giờ không cần preflight”, hoặc “`Cache-Control` đã cache OPTIONS”. Cả ba kết luận đều có thể sai. Browser có **bộ lưu đệm kết quả CORS preflight riêng**; server có thể cho phép tái sử dụng kết quả đó bằng:

```http
Access-Control-Max-Age: 600
```

Ở một lỗi khác, hai frontend `https://app.example.test` và `https://admin.example.test` cùng gọi một API công khai. Backend chọn `Access-Control-Allow-Origin` dựa trên request `Origin`, nhưng CDN trả cho admin một response chứa ACAO của app. Browser báo CORS mặc dù API hoạt động tốt khi gọi trực tiếp. Khi response thay đổi theo `Origin`, HTTP cache cần biết điều đó, thường qua:

```http
Vary: Origin
```

**Đây là hai bài toán cache khác nhau.** `Access-Control-Max-Age` liên quan **kết quả tiền kiểm CORS trong browser**; `Vary: Origin` liên quan **cách HTTP caches phân biệt các response variants**. Chúng không thay authentication, authorization, cookie policy hay bảo vệ dữ liệu cá nhân.

Bài học nằm trong chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Ta sẽ theo hành trình đầy đủ **URL → Origin/method/headers → OPTIONS preflight → request chính → status/response headers/body → preflight cache, HTTP cache, CDN, ETag/304, redirect và lỗi kết nối**, sau đó thực hành JavaScript, Java Spring, `curl` và DevTools.

> **Điểm nhớ chính:** `Access-Control-Max-Age` **không** phải `Cache-Control: max-age`. `Vary: Origin` **không** phải danh sách origin được CORS cho phép. **Preflight cache không lưu dữ liệu API; HTTP cache không tự cấp quyền CORS.**

## 1. Ba cơ chế cần đặt đúng chỗ

Trong một ứng dụng browser–API, ít nhất có ba cơ chế dễ bị gọi chung là “cache CORS”:

| Cơ chế | Đối tượng có thể lưu | Tín hiệu quan trọng | Mục đích |
|---|---|---|---|
| **CORS-preflight cache** | Kết quả cho phép method/header names trước request chính | `Access-Control-Max-Age` | Tránh gửi OPTIONS lặp lại khi policy còn hiệu lực |
| **HTTP cache** trong browser/proxy/CDN | Representation, response headers và metadata cache theo HTTP semantics | `Cache-Control`, `Expires`, `ETag`, `Last-Modified`, `Vary` | Tái sử dụng hoặc tái kiểm tra response của tài nguyên |
| **Cache ứng dụng** | Data objects, state, HTTP client responses do app quản lý | Quy tắc riêng trong code | Tăng tốc hiển thị/nghiệp vụ; **không phải CORS permission** |

Đối với một request `GET` công khai, browser có thể lấy response từ HTTP cache và không đi mạng. Đối với `PUT` cross-origin, browser có thể **bỏ qua OPTIONS nhờ preflight cache nhưng vẫn phải gửi PUT**. Một ứng dụng cũng có thể lưu JSON trong memory mà không dùng HTTP cache.

**Không đánh đồng số lần xuất hiện trong Network với số lần backend thực sự nhận request**, vì browser cache, service worker, CDN và proxy có thể ảnh hưởng quan sát.

### Sơ đồ hành trình

```mermaid
flowchart TD
    J["JavaScript fetch cross-origin"] --> B{"Request có cần preflight?"}
    B -->|"Không"| A["Request chính"]
    B -->|"Có"| P{"Preflight cache có kết quả phù hợp?"}
    P -->|"Có"| A
    P -->|"Không"| O["OPTIONS + Origin + ACRM/ACRH"]
    O --> R{"Preflight response vượt qua CORS checks?"}
    R -->|"Không"| X["Browser từ chối, không gửi request chính"]
    R -->|"Có"| C["Có thể lưu CORS preflight entry theo Max-Age"]
    C --> A
    A --> H{"HTTP cache/revalidation/Service Worker?"}
    H -->|"Có thể tái sử dụng"| F["Representation từ cache phù hợp"]
    H -->|"Cần đi mạng"| S["Gateway/Server trả actual response"]
    S --> V["HTTP cache xử lý Cache-Control/Vary/validators"]
    V --> K["Browser CORS-check actual response"]
    F --> K
    K --> E{"CORS access hợp lệ?"}
    E -->|"Có"| Y["JS đọc Response"]
    E -->|"Không"| Z["Không có response đọc được cho JS"]
```

Sơ đồ mô tả **ý tưởng**; Fetch, HTTP cache và service worker có các thuật toán chi tiết riêng. Luồng truyền tải còn phụ thuộc redirect, CSP, network state và browser implementation.

## 2. Xác định origin trước khi phân tích cache

Với URL HTTP(S) thông thường, **origin** bao gồm **scheme, hostname, port hiệu dụng**.

| Source | Target | Cross-origin? | Hệ quả |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | Không | Path khác không tạo origin mới |
| `https://app.example.test` | `https://app.example.test:443` | Không | 443 là port mặc định của HTTPS |
| `https://app.example.test` | `https://api.example.test` | **Có** | Hostname khác |
| `https://app.example.test` | `http://app.example.test` | **Có** | Scheme khác |
| `https://app.example.test` | `https://app.example.test:8443` | **Có** | Port khác |
| `http://localhost:5173` | `http://localhost:8080` | **Có** | Dev frontend/backend khác port |
| `https://app.example.test/a?x=1` | `https://app.example.test/b?x=2` | Không | Path/query không thuộc origin |

**Same-site không đồng nghĩa same-origin**. `https://app.example.test` và `https://api.example.test` có thể cùng schemeful site, nhưng vẫn cross-origin. SameSite cookie policy dùng ranh giới khác SOP/CORS.

```js
const frontend = new URL('https://app.example.test/dashboard');
const backend = new URL('https://api.example.test/v1/products');
console.log(frontend.origin); // https://app.example.test
console.log(backend.origin);  // https://api.example.test
console.log(frontend.origin === backend.origin); // false
```

### Điều quan trọng khi xem `Vary`

`Origin` trong một request CORS biểu thị **origin nguồn** theo ngữ cảnh browser; `Host` hoặc HTTP/2 `:authority` mô tả **đích**. Khi CDN lựa chọn biến thể theo `Vary: Origin`, nó quan tâm request header `Origin`, **không phải đổi cách định danh URL đích**.

## 3. Preflight `OPTIONS`: cache kết quả gì?

Browser muốn gửi:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    Authorization: 'Bearer <access-token>',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ name: 'Bút mực xanh' })
});
```

`PUT` không phải CORS-safelisted method; `Authorization` và `Content-Type: application/json` cũng không thuộc tập safelisted tương ứng. Browser có thể hỏi trước:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

Server cho phép:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Preflight cache lưu thông tin quyền cho phép tương ứng với origin, URL, phương thức, tên request headers và điều kiện credentials/network partition của Fetch.** Nó **không lưu bearer token value**, JSON body, kết quả `PUT` hay trạng thái của sản phẩm.

### Preflight hiện tại là `OPTIONS`, request dự kiến là `PUT`

| Header/phần tử | Ví dụ | Ý nghĩa |
|---|---|---|
| Request method hiện tại | `OPTIONS` | Browser hỏi CORS policy |
| `Origin` | `https://app.example.test` | Source origin |
| `Access-Control-Request-Method` | `PUT` | HTTP method sẽ dùng ở request chính |
| `Access-Control-Request-Headers` | `authorization, content-type` | **Tên** unsafelisted headers dự kiến |
| `Access-Control-Allow-Methods` | `GET, PUT` | Những methods CORS policy cho phép |
| `Access-Control-Allow-Headers` | `Authorization, Content-Type` | Những request header names được phép |
| `Access-Control-Max-Age` | `600` | Thời gian gợi ý tái sử dụng permission trong preflight cache |

Preflight **thông thường không mang cookie/session hoặc bearer token value**. Actual request mới mang các giá trị cần thiết; authentication và authorization được kiểm tra trên request chính.

## 4. `Access-Control-Max-Age` có cú pháp thế nào?

Response header:

```http
Access-Control-Max-Age: 600
```

giải thích bằng lời: Browser có thể tái sử dụng kết quả CORS preflight trong khoảng **600 giây** (10 phút), chịu **giới hạn riêng của browser** và điều kiện match preflight cache.

| Giá trị | Ý nghĩa thực hành |
|---|---|
| `Access-Control-Max-Age: 0` | Không giữ kết quả cho các request tiếp theo dựa trên TTL hữu ích |
| `Access-Control-Max-Age: 5` | Có thể giữ preflight entry khoảng 5 giây |
| `Access-Control-Max-Age: 60` | Có thể giữ khoảng 1 phút |
| `Access-Control-Max-Age: 600` | Có thể giữ khoảng 10 phút |
| `Access-Control-Max-Age: 3600` | Yêu cầu cache tới 1 giờ, nhưng browser có thể giới hạn thấp hơn |
| `Access-Control-Max-Age: 86400` | Không bảo đảm browser sẽ tôn trọng đủ 24 giờ |

**Đơn vị là giây**, không phải mili-giây. Header này không có cú pháp giống `Cache-Control`; dùng một giá trị số hợp lệ chứ không ghi `max-age=600`.

### Giá trị không hợp lệ

```http
# Sai kiểu cú pháp:
Access-Control-Max-Age: max-age=600
```

```http
# Không phải cú pháp chỉ định thời gian:
Access-Control-Max-Age: 10 minutes
```

Nếu thiếu hoặc không parse được giá trị, Fetch có quy tắc mặc định/giới hạn riêng; **không suy browser sẽ cache vô hạn**. Theo thuật toán Fetch, giá trị mặc định ngắn được dùng khi không có max-age hợp lệ; các browser còn có thể áp dụng giới hạn chặt hơn.

### `Max-Age` không có quyền kéo dài auth

Trong khoảng browser còn permission preflight, mỗi `PUT` thực tế **vẫn cần**:

- Session hoặc bearer token còn hiệu lực.
- User có quyền trên tài nguyên.
- Validation body và `Content-Type` phù hợp.
- HTTP preconditions như `If-Match` nếu API yêu cầu.
- CSRF protection trong mô hình cookie.
- Rate limit, quota, concurrency rules và audit logging.

**Preflight cache không cấp quyền user, không lưu session và không tránh backend thực thi request chính.**

## 5. Max-Age không bắt browser cache đúng thời gian server muốn

`Access-Control-Max-Age` là **đề xuất thời hạn** trong cơ chế Fetch; browser có thể:

- Áp dụng **trần thời gian riêng** thấp hơn giá trị server.
- Loại bỏ entry trước hạn vì eviction, memory pressure hoặc thay đổi browsing context.
- Phân vùng cache theo **network partition key** hoặc các thông tin khác theo Fetch.
- Không tìm thấy entry phù hợp vì URL/method/header names/credentials mode khác.
- Gửi OPTIONS mới khi permission đã hết hạn hoặc cần tái kiểm tra.
- Thay đổi hành vi theo phiên bản, profile, chế độ riêng tư hoặc chính sách browser.

Không ghi trong hợp đồng API câu “server trả Max-Age 86400 nên mọi browser chắc chắn chỉ preflight một lần/ngày”.

### Không có công tắc JavaScript đọc TTL preflight cache

Fetch không cung cấp một API thông dụng để JavaScript hỏi “entry preflight hiện sống thêm bao nhiêu giây?”. Quan sát trong DevTools, logs và test có kiểm soát; không suy TTL chính xác từ việc thấy hay không thấy một request OPTIONS duy nhất.

## 6. Preflight cache key: không phải chỉ là một URL

CORS-preflight cache của Fetch sử dụng nhiều thông tin để xác định có thể tái sử dụng permission hay không; ở mức khái niệm có **network partition key, origin, URL, credentials mode, method và tên header**.

| Thay đổi giữa hai request | Có thể ảnh hưởng khả năng tái dùng? | Giải thích |
|---|---|---|
| Đổi URL từ `/products/42` sang `/products/43` | **Có** | Permission preflight không mặc nhiên toàn bộ API domain |
| Đổi source origin từ `app` sang `admin` | **Có** | Preflight policy có thể khác theo Origin |
| Đổi method `PUT` sang `DELETE` | **Có** | Method cần permission phù hợp |
| Thêm `X-Request-ID` do JS đặt | **Có** | Có tên unsafelisted request header mới |
| Đổi tên `If-Match` thành `X-If-Match` | **Có** | Header names khác |
| Đổi credentials mode sang `include` | **Có** | Fetch áp dụng điều kiện credentials tương ứng |
| Đổi JSON body nhưng vẫn cùng method/header names | **Không tự nó** | Body không được cache ở preflight |
| Thay bearer token value nhưng cùng tên `Authorization` | **Không tự nó** | Preflight hỏi tên header, không kiểm tra token value |
| Reload trang | **Không bảo đảm xóa** | Preflight cache có vòng đời và partitioning riêng |

**Không tự xây một cache key đơn giản `URL + Origin` rồi coi tương đương thuật toán Fetch.** Tập methods/header names được phép và cách entry match có chi tiết riêng; `credentials` và network partition là những chiều quan trọng.

### Header values không được đưa vào `Access-Control-Request-Headers`

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

không chứa `Bearer <token>`, `application/json` hay giá trị ETag. Tuy vậy **giá trị header có thể ảnh hưởng việc một request có cần preflight hay không**: ví dụ `Content-Type: text/plain` so với `Content-Type: application/json`.

## 7. Timeline: một lần OPTIONS và các request chính

Giả định `Access-Control-Max-Age: 600` được browser chấp nhận; source origin, URL, credentials mode, method và request headers tương ứng giữ nguyên:

| Thời điểm minh họa | Hành vi có thể xảy ra | Giải thích |
|---|---|---|
| T = 0 giây | `OPTIONS` → `204`, rồi `PUT` → `200` | Chưa có permission cache entry |
| T = 60 giây | `PUT` → `200` | Có thể dùng preflight cache |
| T = 300 giây | `PUT` → `200` | Có thể tiếp tục dùng entry |
| T = 601 giây | `OPTIONS` → `204`, rồi `PUT` | Entry có thể hết hạn theo TTL |
| Bất kỳ | `OPTIONS` xuất hiện sớm hơn | Browser có thể eviction/clamp hoặc cache key khác |

Đây là **một giả định minh họa**, không phải lịch trình bắt buộc của mọi trình duyệt.

### Sơ đồ sequence

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as API Server
    Note over B,S: Lần đầu, chưa có preflight permission
    B->>S: OPTIONS + Origin + ACRM/ACRH
    S-->>B: 204 + ACAO/ACAM/ACAH + Max-Age:600
    B->>S: PUT + JSON + Authorization
    S-->>B: 200/4xx + ACAO
    Note over B,S: Lần sau, nếu cache entry còn hợp lệ
    B->>B: Match preflight cache entry
    B->>S: PUT + JSON + Authorization
    S-->>B: 200/4xx + ACAO
    Note over B,S: Khi entry không còn hợp lệ
    B->>S: OPTIONS + Origin + ACRM/ACRH
    S-->>B: 204 + CORS policy
    B->>S: PUT chính
    S-->>B: HTTP response
```

**Điều không thay đổi trong các lần gọi:** mỗi `PUT` chính vẫn đến backend nếu browser thực sự gửi request và không có can thiệp của ứng dụng/network khác. Permission cache chỉ giúp tránh một số **OPTIONS**.

## 8. Bài toán an toàn: server thay đổi CORS policy giữa TTL

Một vấn đề thiết kế: API từng cho `PUT` từ `https://app.example.test` và trả `Access-Control-Max-Age: 3600`. Sau 5 phút, server thu hẹp policy và không muốn nhận PUT cross-origin từ origin này.

**Không thể dựa vào việc thay config preflight rồi kỳ vọng mọi browser lập tức hỏi OPTIONS mới.** Browser có thể vẫn giữ permission preflight trong cache cho đến khi hết hạn/eviction.

Tuy nhiên, backend có nhiều cơ chế bảo vệ **trên request chính**:

1. **Authentication/authorization** vẫn phải từ chối thao tác không còn được phép.
2. **CSRF validation/Origin checks** ở server có thể từ chối request gây side effect.
3. **Actual response ACAO/ACAC** có thể được thu hẹp để browser không đọc dữ liệu, nhưng **không ngăn mọi side effect** đã xảy ra.
4. **Rate limiting** và API route policy còn hiệu lực độc lập với preflight cache.
5. Chọn Max-Age phù hợp với **tần suất thay đổi policy** và yêu cầu revocation.

### Đánh đổi thời gian và tải

| Max-Age | Lợi ích | Đánh đổi |
|---|---|---|
| `0` | Không kỳ vọng tái dùng permission lâu | Nhiều OPTIONS hơn |
| `30`–`60` | Giảm một phần preflight traffic | TTL ngắn, dễ thay policy |
| `300`–`600` | Giảm OPTIONS cho requests lặp | Cần cân nhắc thay đổi policy |
| `3600` hoặc dài hơn | Có thể giảm số lần tiền kiểm | Browser cap khác nhau; revocation có độ trễ |

Không có một con số tối ưu cho mọi hệ thống. Cân bằng giữa **latency, mạng di động, số request, CDN/WAF load, tần suất thay CORS policy, rủi ro nghiệp vụ và quyền của request chính**.

## 9. Một phép thử: `Access-Control-Max-Age: 0`

Để chẩn đoán, có thể cấu hình môi trường thử nghiệm trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, Authorization
Access-Control-Max-Age: 0

```

Sau đó gửi các `PUT` độc lập từ browser. Trong bối cảnh không có cache permission từ trước, browser thường cần kiểm tra preflight lại cho những request phải tiền kiểm.

### Cảnh báo khi thử

- Đừng tạo nhiều `PUT` có side effects trên dữ liệu production để đếm OPTIONS.
- Nếu browser đã có entry trước đó, đổi server Max-Age **không tức thì vô hiệu hóa entry đang còn hiệu lực**.
- Chạy trên môi trường test có thể reset/browser context phù hợp.
- Tạm đổi URL kiểm thử được phép có thể tạo cache key khác, nhưng không coi đây là cơ chế xóa preflight cache tổng quát.
- Không nhầm `OPTIONS 204` có `Max-Age: 0` với `Cache-Control: no-store` của actual response.

## 10. `Vary: Origin`: metadata của HTTP cache

Xét server cho phép hai exact origins:

```text
https://app.example.test
https://admin.example.test
```

Khi browser từ origin thứ nhất gọi API:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

Server trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=120
Content-Type: application/json

{"items":[{"id":42,"name":"Bút mực"}]}
```

Với origin thứ hai:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Origin: https://admin.example.test
Accept: application/json

```

Response hợp lệ của server có thể là:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://admin.example.test
Vary: Origin
Cache-Control: public, max-age=120
Content-Type: application/json

{"items":[{"id":42,"name":"Bút mực"}]}
```

Hai responses có thể chứa **cùng JSON body** nhưng **khác ACAO**. `Vary: Origin` cho HTTP caches biết **response được lựa chọn dựa trên giá trị request header `Origin`**.

### Diễn giải đúng của `Vary`

`Vary: Origin` **không phải**:

- Danh sách origins được server CORS cho phép.
- Cách browser kiểm tra ACAC hoặc preflight.
- Cơ chế tự thêm ACAO vào response.
- Lệnh cấp quyền truy cập cho user.
- Cơ chế ngăn shared cache lưu dữ liệu cá nhân.

Nó là **metadata cho lựa chọn response variants khi dùng HTTP caching**.

## 11. Lỗi CDN không phân biệt origin

Giả sử CDN cache key chỉ dựa vào request URL, không xét `Origin`, dù response khác nhau:

```mermaid
sequenceDiagram
    participant A as Frontend app
    participant C as CDN / HTTP cache
    participant S as API origin server
    participant D as Frontend admin
    A->>C: GET /v1/catalog, Origin app
    C->>S: GET /v1/catalog, Origin app
    S-->>C: 200 + ACAO app
    C-->>A: 200 + ACAO app
    D->>C: GET /v1/catalog, Origin admin
    Note over C: Cache key chỉ URL, variant chọn sai
    C-->>D: 200 + ACAO app
    Note over D: Browser CORS check thất bại
```

Developer nhìn Network thấy `200 OK` và JSON hợp lệ, nhưng script ở `admin.example.test` không đọc được vì ACAO là `https://app.example.test`.

Khi server trả `Vary: Origin` và cache **tuân thủ HTTP semantics**, nó phải xét sự tương ứng của `Origin` khi chọn response variant.

### Không xem `Vary` là thuốc chữa mọi CDN

Một CDN/proxy có thể có **custom cache key, edge rules, header rewriting** hoặc cấu hình bỏ qua `Vary`. Khi đó cần kiểm thử tại edge, không chỉ origin server. Đôi khi lựa chọn đúng là **không cache response riêng tư**, thay vì cố làm `Vary` đủ nhiều chiều.

### `Origin` không đồng nhất với user

Hai tài khoản A và B của cùng frontend đều gửi:

```http
Origin: https://app.example.test
```

`Vary: Origin` **không phân biệt hai tài khoản**. Nếu CDN/shared cache lưu JSON của A và phát cho B, đó là lỗi cache/access control nghiêm trọng dù ACAO khớp.

## 12. Khi nào không cần `Vary: Origin`?

Nếu server luôn phát:

```http
Access-Control-Allow-Origin: *
Cache-Control: public, max-age=300
Content-Type: application/json

{"items":[]}
```

cho **mọi origins** trên một public, non-credentialed resource, response **không thay đổi theo Origin** về mặt ACAO. `Vary: Origin` **không bắt buộc chỉ vì có CORS**. Thêm `Vary` vô điều kiện có thể làm tăng số response variants, giảm cache hit ratio.

| Chính sách | `Vary: Origin` thường có cần? |
|---|---|
| ACAO luôn `*`, nội dung thực sự giống nhau cho mọi origins | Không chỉ vì ACAO |
| ACAO phản chiếu **origin đã được allowlist** | **Có**, khi response thay đổi theo Origin và có khả năng HTTP cache |
| Backend chỉ phục vụ một origin cố định, ACAO luôn giống nhau | Không nhất thiết chỉ vì ACAO |
| Response content thay đổi theo Accept-Language | Cân nhắc `Vary: Accept-Language` |
| Response content thay đổi theo Accept | Cân nhắc `Vary: Accept` |
| Response content thay đổi theo Origin và Accept-Encoding | Hợp nhất các trường tương ứng trong `Vary` |
| Response không được lưu bằng `Cache-Control: no-store` | `Vary` thường không đem lại lợi ích caching trực tiếp, nhưng chính sách CORS vẫn phải đúng |

**Đừng tự xóa `Vary` vốn phục vụ content negotiation/compression** chỉ để thêm Origin. Phải hợp nhất theo cách HTTP framework hỗ trợ.

## 13. `Vary` có thể chứa nhiều request header names

Giả sử API trả JSON hoặc HTML theo `Accept` và compression theo `Accept-Encoding`, đồng thời phản hồi ACAO theo `Origin`. Một response có thể dùng:

```http
Vary: Origin, Accept, Accept-Encoding
```

Các biến thể tương ứng:

| Request header thay đổi | Response có thể thay đổi ở đâu? |
|---|---|
| `Origin` | `Access-Control-Allow-Origin`, chính sách CORS |
| `Accept` | `Content-Type` và representation JSON/HTML |
| `Accept-Encoding` | `Content-Encoding`, dữ liệu nén/không nén |
| `Accept-Language` nếu server dùng | `Content-Language`, nội dung bản địa hóa |

### Không ghi đè `Vary` có sẵn

Ví dụ response framework đã có:

```http
Vary: Accept-Encoding
```

Sau khi cấu hình CORS động, kết quả nên giữ được cả hai chiều:

```http
Vary: Accept-Encoding, Origin
```

**Không biến thành chỉ `Vary: Origin` bằng cách thay toàn bộ field và làm cache quên `Accept-Encoding`.** Dùng API hỗ trợ append/merge Vary thay vì `setHeader` ghi đè tùy tiện.

### Cần tối ưu số biến thể

Ví dụ có 5 origins, 3 ngôn ngữ, 2 nội dung, 2 kiểu nén; về mặt kết hợp có thể có nhiều variants. Không phải mọi cache lưu toàn bộ, nhưng thêm `Vary` không cần thiết có thể giảm hit rate. Vì vậy chỉ vary theo request header **thực sự ảnh hưởng response selection**.

### `Vary: *` khác ACAO `*`

```http
Vary: *
```

không có nghĩa “mọi origin được phép”. `Vary: *` là tín hiệu riêng trong HTTP caching, khiến cache không thể dùng stored response để thỏa một request tiếp theo theo lựa chọn variant thông thường. Đừng nhầm với:

```http
Access-Control-Allow-Origin: *
```

đây mới là **CORS wildcard ACAO**, chỉ dùng được trong các điều kiện phù hợp.

## 14. `Cache-Control` điều khiển HTTP representation cache

Một response có thể mang:

```http
Cache-Control: public, max-age=120
```

để hướng dẫn HTTP caches tái sử dụng response được phép theo semantics, hoặc:

```http
Cache-Control: private, no-store
```

cho dữ liệu cá nhân cần hạn chế lưu.

| Directive/header | Mục đích chính | Khác `Access-Control-Max-Age` thế nào? |
|---|---|---|
| `Cache-Control: max-age=120` | Freshness HTTP response trong 120 giây | Không cấp permission preflight |
| `Cache-Control: s-maxage=120` | Freshness cho shared caches theo HTTP semantics | Không điều khiển preflight cache |
| `Cache-Control: private` | Ngăn shared caches lưu response riêng tư theo semantics | Không xóa preflight permission |
| `Cache-Control: no-store` | Yêu cầu caches không lưu response đó | Không phải cú pháp hủy preflight cache |
| `Cache-Control: no-cache` | Có thể lưu nhưng cần validate trước khi reuse | Không tự buộc browser gửi OPTIONS |
| `ETag` | Representation validator | Không chứng thực CORS |
| `Last-Modified` | Validator dựa trên thời gian | Không đặt thời hạn preflight |
| `Vary` | Chọn response variant theo request header names | Không chứa danh sách origin allowlist |

### Ví dụ công khai được cache

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Cache-Control: public, max-age=300
ETag: "catalog-v17"
Content-Type: application/json

{"items":[{"id":42,"name":"Bút mực"}]}
```

Response không cá nhân hóa này có thể được caches tái sử dụng khi phù hợp. `ETag` là validator; nếu frontend cross-origin muốn **đọc `ETag` qua `Response.headers`**, cần `Access-Control-Expose-Headers: ETag` vì ETag không thuộc CORS-safelisted response headers.

### Ví dụ riêng tư

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

`private`/`no-store` ở đây là lựa chọn thận trọng cho dữ liệu tài khoản nhạy cảm, **không phải điều kiện bắt buộc cho mọi endpoint credentialed**. Chính sách cache phải dựa vào bản chất dữ liệu và tiêu chuẩn HTTP.

## 15. Cookie, Authorization và cache nội dung cá nhân

Hai request có thể mang cùng `Origin` nhưng credentials khác nhau:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-A>

```

và:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-B>

```

**`Vary: Origin` không phân biệt A và B**, vì cả hai request đều có `Origin: https://app.example.test`. Nếu API phát dữ liệu theo session cookie, shared caching sai có thể khiến người dùng B thấy dữ liệu của A.

### `Vary: Cookie` có phải đủ?

Không nên tự kết luận thêm `Vary: Cookie` sẽ giải quyết tất cả rủi ro. Nó có thể tạo rất nhiều cache variants, làm giảm hiệu quả, có thể không phù hợp với shared-cache policy hoặc không bảo đảm mọi data-dependent headers/identity được xử lý đúng. Với dữ liệu riêng tư, **`private` hoặc `no-store` và cache design có kiểm soát** thường rõ ràng, ít rủi ro hơn.

### `Authorization` và HTTP shared caching

HTTP caching có những ràng buộc riêng đối với requests chứa `Authorization`. Không coi một response chứa Authorization là public-cacheable chỉ vì có ACAO `*` hay `Vary: Origin`; cần áp dụng đúng tiêu chuẩn và directives cho phép shared caching khi thích hợp.

```http
GET /private/report HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>

```

Ví dụ một response riêng tư:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"report":"sensitive-data"}
```

**CORS quyết định browser JavaScript được đọc response từ origin nào, không quyết định liệu user có quyền xem bản báo cáo**. Đừng dùng ACAO/`Vary` thay authentication và authorization.

## 16. Credentials mode làm thay đổi ACAO và preflight

JavaScript ở `https://app.example.test`:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Response cần khi server chủ động hỗ trợ credentialed CORS:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

**`Access-Control-Allow-Origin: *` không hợp lệ khi Fetch credentials mode là `include`**, ngay cả khi browser thực tế không gửi cookie vì bị `SameSite` hoặc privacy policy ngăn.

### So sánh CORS credentials

| Credentials mode | ACAO | ACAC | Kết quả CORS nếu các điều kiện khác thỏa |
|---|---|---|---|
| `omit` | `*` | Không có | Có thể được đọc |
| `same-origin` với request cross-origin | `*` | Không có | Có thể được đọc |
| `include` | `*` | `true` | **Không được đọc** |
| `include` | Origin cụ thể khớp | Không có | **Không được đọc** |
| `include` | Origin cụ thể khớp | `true` | Có thể được đọc |
| `include` | Origin khác | `true` | **Không được đọc** |

### Cache không làm wildcard hợp lệ

Nếu HTTP cache hoặc CDN đã lưu một response với ACAO `*`, thì browser có mode include vẫn áp dụng CORS check và có thể từ chối response đó. **Một cache hit không được biến cấu hình ACAO sai thành đúng**.

Ngược lại, ACAO exact + ACAC true không ép cookie được gửi hoặc user có quyền; browser còn xét cookie policies và server còn kiểm tra session.

## 17. `Vary: Origin` phải đúng trên response thay đổi theo Origin

Một allowlist:

```text
https://app.example.test
https://admin.example.test
```

Khi server phản hồi ACAO khác nhau theo Origin, kể cả trường hợp **origin không được phép nhận response không có ACAO**, caches có thể cần phân biệt những response variants này.

Ví dụ allowed origin:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"status":"public"}
```

Ví dụ một request từ origin không được allowlist có thể được server xử lý theo chính sách HTTP nhưng không phát ACAO:

```http
HTTP/1.1 200 OK
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"status":"public"}
```

**Nếu response selection phụ thuộc `Origin`, `Vary: Origin` cần được xem xét ngay cả khi một biến thể không có ACAO.** Nếu cache lưu một biến thể không ACAO rồi phát cho origin hợp lệ, client được phép cũng có thể bị CORS chặn.

### Deny CORS không bắt buộc status `403`

Không có quy tắc CORS buộc server phải trả `403` cho origin không cho phép. Server có thể xử lý HTTP request theo auth/business policy mà không phát CORS permission; browser sẽ từ chối chia sẻ response cho JavaScript cross-origin.

**Với request có side effect**, chỉ thiếu ACAO không ngăn request đã được server xử lý. Nếu muốn bảo vệ thao tác ghi, dùng authentication, authorization, CSRF validation/Origin checks phù hợp và business rules.

## 18. `304 Not Modified` và cache variants theo Origin

Giả sử frontend ở `https://app.example.test` đã nhận:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60
ETag: "catalog-v17"
Content-Type: application/json

{"items":[{"id":42,"name":"Bút mực"}]}
```

Khi response stale và cache quyết định tái kiểm tra, có thể có một request điều kiện:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
If-None-Match: "catalog-v17"

```

Nếu representation chưa đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
ETag: "catalog-v17"
Cache-Control: public, max-age=60

```

HTTP cache có thể **cập nhật metadata và kết hợp response 304 với body đã lưu** để cung cấp representation phù hợp. Vì vậy, trong DevTools bạn có thể nhìn thấy một `304` trên network nhưng JavaScript Fetch nhận một **response đã được cache xử lý**, không nhất thiết nhìn thấy status 304 trực tiếp.

### Liên hệ giữa `304` và CORS

1. **ETag** kiểm tra representation có thay đổi không, **không** kiểm tra origin được cấp quyền.
2. **Vary: Origin** giúp lựa chọn **đúng variant** trước và sau revalidation.
3. **ACAO/ACAC** vẫn phải phù hợp khi browser áp dụng CORS cho response được cung cấp.
4. Khi trả `304` trực tiếp trong một ngữ cảnh CORS, server nên phát các CORS headers thích hợp để tránh mất permission khi cache cập nhật headers hoặc response được xử lý.
5. **`304` không có response content body**; nó không phải “đã trả lại JSON mới” từ server.

### `If-None-Match` do code tự đặt và browser cache tự revalidate

Nếu JavaScript **tự gắn** `If-None-Match` vào cross-origin request, tên header đó **không CORS-safelisted request header** và có thể gây preflight. Khi **HTTP cache tự phát revalidation request** theo cơ chế Fetch, hành vi không nhất thiết giống một script chủ động thêm header. **Đừng kết luận mọi network `If-None-Match` đều bắt buộc có OPTIONS**.

### `ETag` có cần expose?

Nếu JavaScript cần đọc `response.headers.get('ETag')` từ CORS response, server cần `Access-Control-Expose-Headers: ETag` khi phù hợp; ETag không nằm trong bảy CORS-safelisted response header names. **Expose ETag** không thay HTTP cache validator hay `Vary`.

## 19. `Last-Modified` và content negotiation

Một response có thể dùng:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin, Accept-Language
Cache-Control: public, max-age=120
Last-Modified: Sun, 29 Nov 2026 09:00:00 GMT
Content-Language: vi
Content-Type: application/json

{"message":"Xin chào"}
```

Nếu server trả bản tiếng Anh cho `Accept-Language: en-US`, `Vary: Accept-Language` giúp caches chọn variant theo request language. Tương tự `Vary: Origin` phục vụ ACAO policy.

**Content-Language, Last-Modified, Content-Type, Cache-Control** thuộc bảy CORS-safelisted response header names. Nếu chúng hiện diện trong response và CORS hợp lệ, JavaScript thường được đọc sẵn mà không phải thêm `Access-Control-Expose-Headers`.

### Không để `Vary: Origin` che mất `Vary: Accept`

Một ví dụ thực tế API:

```http
Vary: Origin, Accept, Accept-Language, Accept-Encoding
```

Không phải mọi API đều cần bốn fields; dùng đúng những chiều response thực sự thay đổi. **CORS Vary và content negotiation Vary chia sẻ cùng một field của HTTP caching**, không phải hai caches độc lập.

## 20. Redirect và cache gây lỗi CORS khó tìm

HTTP redirects cũng có cache semantics riêng. Một response `301 Moved Permanently` hoặc `308 Permanent Redirect` có thể được lưu/tái sử dụng theo điều kiện HTTP caching; những redirects khác cũng có thể cache được khi có metadata phù hợp.

Ví dụ:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api-v2.example.test/v1/catalog
Cache-Control: public, max-age=300
Vary: Origin
Content-Length: 0

```

Nếu policy redirect phụ thuộc source Origin hoặc target URL thay đổi theo Origin, cache cần chọn đúng variant. **Redirect location và origin cuối cùng cần kiểm tra lại theo Fetch/CORS rules**. Không suy một ACAO hợp lệ ở URL đầu sẽ tự cấp phép response cuối cùng của `api-v2.example.test`.

### `307`/`308` và request có body

Khi client theo `307`/`308`, HTTP method được giữ nguyên. Đối với `PUT`/`POST` chứa body nhạy cảm, cần đánh giá đích redirect, credential forwarding và idempotency. Lỗi ở redirect cache không nên được “sửa” bằng cách tắt CORS hoặc tự gửi credential sang host khác.

### Debug một redirect đã được cache

Trong DevTools, xem **redirect chain, final URL, cache source, ACAO trên actual response và `Vary`**. Một redirect cache hit có thể khiến bạn không thấy request đến URL ban đầu; điều đó **khác hoàn toàn** việc browser tái sử dụng preflight permission.

## 21. Preflight `OPTIONS` không phải HTTP representation cache

Một `OPTIONS` CORS preflight:

```http
OPTIONS /v1/products/42 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

Server trả `204` và:

```http
Access-Control-Max-Age: 600
```

Browser có thể lưu **CORS preflight permission** theo thuật toán Fetch. Đó **không phải** “HTTP cache đã lưu response OPTIONS như một representation”. Theo HTTP semantics, **responses to OPTIONS không phải các response cacheable thông thường**; preflight cache là cơ chế chuyên biệt của Fetch.

### Những cấu hình không tương đương

| Cấu hình | Ý nghĩa |
|---|---|
| `Access-Control-Max-Age: 600` trên preflight | Gợi ý cache preflight permission |
| `Cache-Control: max-age=600` trên GET 200 | Freshness của representation GET |
| `Cache-Control: no-store` trên GET 200 | Không lưu representation đó |
| `Vary: Origin` trên GET response | HTTP cache chọn variant theo Origin |
| `Cache-Control: no-store` trên actual PUT response | Không phải thao tác xóa preflight permission |
| `ETag: "v7"` trên GET response | Validator representation, không phải TTL preflight |

**Nếu muốn giảm OPTIONS**, tối ưu `Access-Control-Max-Age` hợp lý cùng method/header design. **Nếu muốn giảm GET backend traffic**, thiết kế `Cache-Control`/validators/CDN policy. Hai mục tiêu khác nhau.

## 22. Browser HTTP cache khác CDN/shared cache

Một **private browser HTTP cache** có thể giữ response tài nguyên cho user và partition theo chính sách browser. Một **shared cache/CDN** có thể phục vụ nhiều người và nhiều origins, nên cache key và private content protection là mối quan tâm lớn.

| Thuộc tính | Browser HTTP cache | CDN/shared cache |
|---|---|---|
| Người dùng phục vụ | Thường trong browser/profile context | Nhiều users/clients |
| `Cache-Control: private` | Có thể lưu nếu các directive khác cho phép | Thường không được lưu response private |
| `Cache-Control: no-store` | Không được lưu theo directive | Không được lưu theo directive |
| `Vary: Origin` | Chọn response phù hợp request Origin | Cần tuân thủ hoặc cấu hình edge tương đương |
| Cookie/session content | Cần policy và browser protections | Nguy cơ lộ dữ liệu giữa users nếu cấu hình sai |
| `Access-Control-Max-Age` | **Không phải HTTP cache control** | Không phải cơ chế shared-cache OPTIONS |

### CDN có thể bỏ qua headers theo cấu hình

Một CDN custom rule đôi khi cố tình bỏ `Origin` khỏi cache key hoặc tự thêm ACAO `*` sau khi lấy body từ origin. Điều này có thể:

- Làm admin nhận ACAO của app và bị CORS chặn.
- Tạo multiple ACAO fields do CDN và Spring cùng phát.
- Khi kết hợp cache dữ liệu riêng sai, dẫn tới **rò dữ liệu** bất kể CORS.
- Khi response lỗi do CDN tạo không có ACAO/ACAC, frontend chỉ nhận CORS/network-like error.

**Giải pháp là cấu hình cache và security đúng ở mọi tầng**, không phải dựa riêng vào browser CORS.

## 23. Service Worker và Cache API: thêm một lớp cần kiểm tra

Service Worker có thể intercept Fetch và phục vụ response từ **Cache API**, là một cơ chế khác với **HTTP cache** và **CORS-preflight cache**.

Một ứng dụng có thể dùng:

```js
// Ví dụ minh họa Cache API trong ngữ cảnh được hỗ trợ.
const cache = await caches.open('catalog-v1');
const request = new Request('https://api.example.test/v1/catalog', {
  mode: 'cors',
  credentials: 'omit'
});
const response = await fetch(request);
if (response.ok) {
  await cache.put(request, response.clone());
}
```

**Cache API không tự áp dụng `Vary`/freshness giống HTTP cache trong mọi cách dùng**. Ứng dụng/service worker cần thiết kế chính sách versioning/selection và tránh trộn responses giữa credentials/origins/users. `CacheStorage` không phải công tắc “bypass CORS”.

### Những sai lầm thường gặp

- Service worker lưu response tài khoản theo một key quá rộng rồi trả cho người khác.
- Ứng dụng lưu response không có ACAO đúng rồi tưởng cache sẽ sửa permission.
- Nhìn Network không thấy request mới và kết luận preflight cache đang hoạt động, trong khi Service Worker đã phục vụ request từ Cache API.
- Thấy HTTP cache disabled nhưng không thấy thay đổi vì Service Worker vẫn đang can thiệp.

Khi debug, **kiểm tra service worker controller, Application/Storage, Cache Storage và Network nguồn response**, không quy mọi cache hit về `Access-Control-Max-Age`.

## 24. Java Spring Web MVC: cấu hình `maxAge` và origins

Giả sử:

```text
Frontend 1: https://app.example.test
Frontend 2: https://admin.example.test
Backend:    https://api.example.test
```

Một cấu hình **Spring Web MVC** minh họa:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins(
                "https://app.example.test",
                "https://admin.example.test"
            )
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders(
                "Content-Type", "Authorization", "If-Match", "X-CSRF-Token"
            )
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

### Ý nghĩa từng cấu hình

| Spring MVC API | HTTP CORS header/behavior |
|---|---|
| `allowedOrigins(...)` | Chọn `Access-Control-Allow-Origin` từ origins được phép |
| `allowedMethods(...)` | `Access-Control-Allow-Methods` trên preflight |
| `allowedHeaders(...)` | `Access-Control-Allow-Headers` trên preflight |
| `exposedHeaders(...)` | `Access-Control-Expose-Headers` trên actual response |
| `allowCredentials(true)` | `Access-Control-Allow-Credentials: true` |
| **`maxAge(600)`** | **`Access-Control-Max-Age: 600`** trên preflight response |

Spring xử lý CORS response headers theo framework; **cần kiểm tra response thực tế**, bao gồm `Vary`, khi deploy sau gateway/CDN hoặc có filters khác.

### `maxAge(600)` không phải HTTP cache annotation

`maxAge(600)` trong CORS config **không** tương đương `@Cacheable`, `Cache-Control: max-age=600` hoặc Spring Cache Abstraction. Nó cấu hình **preflight permission caching**, không cache entity JSON của controller.

### Dữ liệu tài khoản cần cache controls riêng

Controller có thể định nghĩa:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AccountController {
    @GetMapping("/api/account/me")
    public ResponseEntity<String> me() {
        // Body hard-code chỉ để minh họa response headers.
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_JSON)
            .body("{\"id\":7,\"displayName\":\"Demo\"}");
    }
}
```

Trong production, cần xác thực session/token, phân quyền và serialize dữ liệu thật; ví dụ không thể thay hệ thống security. `CacheControl.noStore()` hướng dẫn **HTTP cache không lưu representation**, khác hoàn toàn `CorsRegistry.maxAge(600)`.

## 25. Spring Security: preflight cần được xử lý đúng thứ tự

Khi có Spring Security, preflight `OPTIONS` thường **không kèm cookie hoặc bearer token value**. Nếu auth filter yêu cầu session trên OPTIONS và trả `401` trước khi CORS processor xử lý, browser có thể không gửi request chính.

Một cấu hình Spring Security 6 sử dụng `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiSecurityCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        policy.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "If-Match", "X-CSRF-Token"
        ));
        policy.setExposedHeaders(List.of(
            "ETag", "Retry-After", "X-Request-ID"
        ));
        policy.setAllowCredentials(true);
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

Trong `SecurityFilterChain`, tích hợp CORS theo cách phù hợp với phiên bản/kiến trúc:

```java
// Trích đoạn minh họa bên trong cấu hình HttpSecurity:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization và CSRF protection vẫn phải
// được thiết kế riêng cho request chính.
```

**Hai ví dụ Spring Web MVC và Spring Security là các cách tổ chức chính sách**, không phải hướng dẫn copy hai nguồn CORS độc lập vào production. Kiểm tra integration của framework và tránh để nhiều filters/gateway thêm ACAO hoặc `Vary` mâu thuẫn.

### Preflight pass không có nghĩa user được phép PUT

`Access-Control-Max-Age: 600` có thể khiến browser không hỏi OPTIONS lại một thời gian. Nhưng khi request `PUT` được gửi, Spring Security **vẫn kiểm tra session/token/role/CSRF**. User không có quyền vẫn có thể nhận `403 Forbidden`.

## 26. Java code: HTTP cache headers và `Vary` trên response

Một controller trả catalog công khai với headers liên quan:

```java
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogController {
    @GetMapping("/api/catalog")
    public ResponseEntity<Map<String, Object>> catalog() {
        return ResponseEntity.ok()
            .header(HttpHeaders.VARY, "Origin, Accept-Encoding")
            .header(HttpHeaders.CACHE_CONTROL, "public, max-age=120")
            .eTag("\"catalog-v17\"")
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of("items", List.of("Pen", "Notebook")));
    }
}
```

**Đây là ví dụ kỹ thuật về cache headers**, không phải lời khuyên thêm `Vary: Origin` cho mọi API. Khi dùng **Spring CORS integration**, framework có thể đã thêm `Vary`; nếu controller tự đặt `Vary`, cần kiểm tra kết quả cuối để không ghi đè/khai báo trùng hoặc thiếu chiều biến thể.

### Vì sao không thêm `Access-Control-Allow-Origin` thủ công tại controller?

Nếu filter CORS, controller và gateway đều phát ACAO, rất dễ tạo **multiple conflicting ACAO**. Thực tế nên chọn **một nguồn policy CORS chính**, rồi để cache metadata được phối hợp đúng giữa các tầng.

### Đặc biệt với HTTP compression

Một proxy có thể nén body và thêm:

```http
Content-Encoding: gzip
Vary: Accept-Encoding
```

Nếu response còn thay đổi ACAO theo Origin, cần hợp nhất thành:

```http
Vary: Accept-Encoding, Origin
```

**Đừng để CORS config của Java xóa Vary của gateway**, cũng đừng để gateway xóa Vary Origin khi tối ưu compression.

## 27. JavaScript Fetch: quan sát request lặp mà không tạo side effect

Khi kiểm thử preflight cache, nên dùng **test endpoint không thay đổi dữ liệu**, mặc dù method `PUT` hoặc `PATCH` thường có semantics có thể gây ghi.

Một ví dụ cho staging endpoint được thiết kế chỉ để trả kiểm thử:

```js
async function probeCors() {
  const url = 'https://api.example.test/test/cors-probe';
  const response = await fetch(url, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'X-Diagnostic-ID': 'cors-demo'
    },
    body: JSON.stringify({ ping: true })
  });

  return {
    status: response.status,
    contentType: response.headers.get('Content-Type'),
    body: response.status === 204 ? null : await response.text()
  };
}
```

Gọi `probeCors()` vài lần trong DevTools **chỉ khi endpoint thật sự được phép test và không gây side effect**. Quan sát:

1. Lần đầu có `OPTIONS` trước `PUT` không?
2. Response OPTIONS có `Access-Control-Max-Age` không?
3. Những lần sau có tái sử dụng preflight permission không?
4. Nếu thay URL hoặc thêm một custom header name, OPTIONS có xuất hiện lại không?
5. Actual `PUT` vẫn đến backend/logging mỗi lần được gửi không?

### `cache: 'no-store'` trên Fetch không phải “tắt preflight cache”

```js
await fetch('https://api.example.test/test/cors-probe', {
  method: 'PUT',
  cache: 'no-store',
  headers: {
    'Content-Type': 'application/json',
    'X-Diagnostic-ID': 'cors-demo'
  },
  body: JSON.stringify({ ping: true })
});
```

`Request.cache` điều chỉnh **HTTP cache behavior** theo Fetch, **không phải API chuyên dụng để xóa CORS-preflight cache**. Không suy `cache: 'no-store'` bảo đảm OPTIONS sẽ xuất hiện mỗi lần.

### Thêm header name để hiểu cache matching

```js
await fetch('https://api.example.test/test/cors-probe', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    'X-Diagnostic-ID': 'cors-demo',
    'X-Correlation-ID': 'corr-001'
  },
  body: JSON.stringify({ ping: true })
});
```

Browser có thể cần permission cho thêm tên `x-correlation-id` nếu cache entry chưa cho phép tên đó. **Không suy mọi thay đổi header value đều làm cache miss**; preflight xin phép **header names**, còn yêu cầu safelist có thể phụ thuộc values.

## 28. `curl` kiểm tra preflight policy: công cụ HTTP, không phải browser

Các domain `example.test` trong ví dụ là **minh họa**, không có ý định trỏ đến máy chủ thật. Chỉ thay bằng endpoint thử nghiệm được phép; không gửi thao tác ghi vào production chỉ để khảo sát cache.

### Gửi OPTIONS thủ công

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Server có thể trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Chạy lệnh `curl` hai lần **không kiểm chứng browser preflight cache**, vì curl tự gửi OPTIONS ở mỗi lần bạn gọi.

### Gửi OPTIONS với Origin khác

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://admin.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Nếu hai origins được allowlist, ACAO phải được chọn phù hợp với từng origin (hoặc chính sách riêng), không phát ACAO của origin khác. `Vary` cần phản ánh những request headers làm preflight response khác nhau khi HTTP caching có thể liên quan.

### Xem actual GET response và `Vary`

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/catalog
```

So sánh:

```bash
curl -i \
  -H 'Origin: https://admin.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/catalog
```

Kiểm tra **ACAO cụ thể, `Vary: Origin`, Cache-Control, ETag và status**, đặc biệt nếu đi qua CDN.

### Kiểm tra revalidation có điều kiện

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'If-None-Match: "catalog-v17"' \
  https://api.example.test/v1/catalog
```

Server có thể trả `304 Not Modified` nếu validator khớp, nhưng chỉ khi route/representation/conditions thực sự như ví dụ. **Curl không thay thế HTTP cache của browser**; nó gửi trực tiếp đúng request bạn viết.

## 29. Java `HttpClient` và việc phân biệt các lớp cache

`java.net.http.HttpClient` (Java 11+) cho phép quan sát response headers của HTTP:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsCacheProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest options = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products/42"))
            .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
            .header("Origin", "https://app.example.test")
            .header("Access-Control-Request-Method", "PUT")
            .header("Access-Control-Request-Headers",
                    "authorization, content-type")
            .build();

        HttpResponse<String> result = client.send(
            options, HttpResponse.BodyHandlers.ofString());
        System.out.println("OPTIONS status: " + result.statusCode());
        System.out.println("CORS Max-Age: " +
            result.headers().firstValue("Access-Control-Max-Age")
                .orElse("(missing)"));
        System.out.println("Vary: " +
            result.headers().firstValue("Vary").orElse("(missing)"));
    }
}
```

**Đây là OPTIONS thủ công của Java client**. Java HttpClient **không tự thực thi browser SOP/CORS-preflight cache** như Fetch; việc in được response headers không có nghĩa browser sẽ cache/đọc giống vậy.

Trong Java server-to-server calls, sử dụng HTTP caching thư viện/proxy theo thiết kế riêng; **đừng kỳ vọng `Access-Control-Max-Age` điều khiển một Java client thông thường**.

## 30. DevTools: điều tra “OPTIONS biến mất”

Một quy trình cụ thể:

| Bước | Cần quan sát | Kết luận có thể rút ra |
|---|---|---|
| 1 | URL, `Origin` và HTTP method của request chính | Có thật sự cross-origin và cần preflight không? |
| 2 | Request headers do JS đặt | Authorization, Content-Type JSON, X-* hoặc If-Match? |
| 3 | OPTIONS đầu tiên | Có `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` không? |
| 4 | OPTIONS response | Status, ACAO, ACAM, ACAH và Max-Age có phù hợp không? |
| 5 | Request chính tiếp theo | Có được gửi sau preflight? Status thật là gì? |
| 6 | Lần lặp có cùng cache context không | Same URL, origin, credentials mode, method/header names? |
| 7 | `Access-Control-Max-Age` | Server gợi ý TTL bao lâu; browser có thể cap |
| 8 | Service Worker | Có intercept request hoặc Cache API không? |
| 9 | Network cache source | Response thật từ network, memory cache, disk cache hay service worker? |
| 10 | Browser/profile/test isolation | Có entry cũ từ lượt thử trước không? |

**Bật “Disable cache” trong DevTools không phải lúc nào cũng chắc chắn xóa hoặc vô hiệu hóa CORS-preflight cache**. Nó thường tác động đến HTTP cache thông thường, còn preflight cache là cơ chế riêng. Đối chiếu với browser context sạch khi cần, không dùng production writes để thử.

### Khi không thấy OPTIONS nhưng server nhận PUT

Đó **có thể là hành vi hợp lệ** nhờ preflight cache. Không coi đó là lỗ hổng bypass CORS chỉ vì OPTIONS không đến server lần này.

### Khi không thấy OPTIONS và cũng không thấy GET network

Đó có thể là **HTTP cache**, service worker hoặc response đã được ứng dụng giữ trong memory. `Access-Control-Max-Age` không giải thích mọi hiện tượng “không có network request”.

## 31. DevTools: điều tra “CORS lỗi luân phiên giữa hai frontend”

Một API trả ACAO dựa trên `Origin`, nhưng frontend app chạy được còn frontend admin lúc được lúc không.

1. Mở Network ở từng frontend.
2. Ghi lại request `Origin` của app và admin.
3. Đọc actual response `Access-Control-Allow-Origin`, không chỉ preflight headers.
4. Kiểm tra response có `Vary: Origin` khi ACAO thay đổi theo Origin không.
5. Xem response đến từ **CDN/shared HTTP cache** hay trực tiếp origin.
6. Đọc `Age`, `Cache-Control`, CDN cache status headers nếu hệ thống có.
7. Đảm bảo edge cache key hoặc `Vary` thật sự phân biệt Origin.
8. Xem Spring/gateway có phát hai ACAO fields xung đột không.
9. Kiểm tra response lỗi (401/403/500), redirect và 304 chứ không chỉ 200.
10. Với dữ liệu tài khoản, xác minh shared cache **không lưu hoặc phát lẫn theo user**.

### Một dấu hiệu cache variant sai

Request admin:

```http
Origin: https://admin.example.test
```

Response từ cache:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Age: 90
Cache-Control: public, max-age=120
Content-Type: application/json

{"items":[]}
```

`Age: 90` có thể là dấu hiệu response đang được cache/tái sử dụng; **không chỉ nhìn Age để kết luận chắc chắn cache sai**. So sánh ACAO, Vary và source origin trên nhiều requests để xác minh.

### Lỗi preflight cũng có thể do cache variant

Nếu OPTIONS responses/policy thay đổi theo `Origin`, `Access-Control-Request-Method` hoặc `Access-Control-Request-Headers`, nên xem `Vary` và edge behavior khi có HTTP intermediaries. Tuy nhiên **browser CORS-preflight cache** vẫn khác với HTTP caching của CDN, không dùng `Cache-Control` như công tắc thay thế `Access-Control-Max-Age`.

## 32. Status codes và cache/CORS trên đường đi

| HTTP status | Cache/CORS liên quan | Điều cần nhớ |
|---|---|---|
| `200 OK` | Có thể được HTTP cache dùng theo policy | ACAO/ACAC trên actual response vẫn cần hợp lệ |
| `201 Created` | Thường có `Location`, response body/metadata riêng | `Location` không có nghĩa redirect; CORS không tạo tài nguyên |
| `202 Accepted` | Xử lý bất đồng bộ | Max-Age không phải trạng thái hoàn thành job |
| `204 No Content` | Thường dùng cho OPTIONS/DELETE thành công | Không mang content body; 204 preflight không tự đủ nếu thiếu CORS headers |
| `206 Partial Content` | Byte-range representation/Content-Range | HTTP range/cache rules không phải preflight cache |
| `301`/`308` | Redirect có cache semantics | Xem destination origin và final ACAO |
| `302`/`307` | Redirect tạm thời, có thể có caching metadata | Xem method/body và redirect chains |
| `304 Not Modified` | Cập nhật cached representation metadata | Không có body; Vary/ETag/ACAO phải nhất quán |
| `400 Bad Request` | Lỗi đầu vào | CORS đúng không làm body sai trở nên hợp lệ |
| `401 Unauthorized` | Authentication | Error response vẫn có thể cần ACAO/ACAC để JS đọc |
| `403 Forbidden` | Authorization/policy | Không phải “CORS error status” mặc định |
| `404 Not Found` | Tài nguyên không tồn tại/ẩn | HTTP cache semantics có thể áp dụng tùy policy |
| `405 Method Not Allowed` | `Allow` HTTP methods | Khác `Access-Control-Allow-Methods` CORS |
| `409 Conflict` | Trạng thái xung đột | Preflight cache không giải quyết concurrency |
| `412 Precondition Failed` | ETag/If-Match không khớp | Đừng bỏ precondition để né preflight |
| `416 Range Not Satisfiable` | Byte range không hợp lệ | `Content-Range` có thể cần expose |
| `429 Too Many Requests` | Rate limiting | `Retry-After` có thể cần expose cho JS |
| `500 Internal Server Error` | Lỗi backend | Không suy CORS luôn là nguyên nhân |
| `502 Bad Gateway` | Gateway/upstream lỗi | Gateway có thể tạo response thiếu ACAO |
| `503 Service Unavailable` | Tạm không sẵn sàng | Retry/Cache-Control theo semantics riêng |
| `504 Gateway Timeout` | Gateway chờ upstream quá lâu | Không tự gọi mọi Fetch rejection là `504` |

### CORS check thất bại không phải status code

Browser có thể đã nhận `HTTP/1.1 200 OK` hoặc `HTTP/1.1 502 Bad Gateway` mà JavaScript **không được cấp `Response` để đọc** vì ACAO/ACAC sai. Đừng chuyển mọi lỗi Fetch thành `403`; status `403` chỉ có khi server thực sự trả HTTP response đó.

### Ví dụ `429` với metadata

```http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After, X-Request-ID
Retry-After: 30
X-Request-ID: req-429
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Rate limit reached","status":429}
```

`Retry-After: 30` gợi ý chờ **30 giây** trước khi thử lại nếu retry an toàn. `Access-Control-Max-Age` **không** thay Retry-After, backoff, jitter hay idempotency rules.

## 33. CORS, bảo mật và caching: các ranh giới không được phá

**Preflight cache tối ưu hiệu năng, không phải lớp bảo mật chống mọi request độc hại.** Một số HTTP requests có thể được browser gửi cross-origin mà không cần preflight (ví dụ một số HTML form submissions), và client ngoài browser như curl/Java không thực thi SOP/CORS như browser.

### Form POST và CSRF

```html
<form action="https://api.example.test/account/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Gửi</button>
</form>
```

Trong điều kiện cookie/browser cho phép, form có thể gửi request gây side effect **không cần CORS preflight**. Browser có thể ngăn website khởi tạo **đọc response**, nhưng backend đã có thể thay đổi tài khoản.

### Bảng trách nhiệm

| Cơ chế | Chức năng |
|---|---|
| `Access-Control-Max-Age` | Lưu CORS preflight permissions tạm thời |
| `Access-Control-Allow-Origin` | Browser CORS permission cho source origin đọc response |
| `Access-Control-Allow-Credentials` | Điều kiện cho credentialed CORS response |
| `Vary: Origin` | HTTP cache selection theo request Origin |
| `Cache-Control: private/no-store` | Hạn chế HTTP caching dữ liệu riêng |
| Authentication | Xác minh user/session/token |
| Authorization | Kiểm tra quyền trên resource |
| CSRF token, Origin/Referer check, Fetch Metadata | Các lớp bảo vệ cross-site state-changing requests |
| Cookie `SameSite`/`Secure`/`HttpOnly` | Điều kiện cookie và hạn chế một số rủi ro |
| HTTP preconditions như `If-Match` | Bảo vệ concurrent updates |
| Rate limiting và audit | Kiểm soát tải, abuse và truy vết |

**`Origin` không phải credential bí mật**: client ngoài browser có thể tự gắn Origin. Kiểm tra Origin là một phần phòng vệ browser/CSRF trong threat model phù hợp, không thay user authentication.

### Cache poisoning và quyền

Nếu một response đã có ACAO của một origin không tin cậy hoặc shared cache bỏ qua `Vary`, có thể xảy ra **CORS mismatch**. Nếu cache còn bỏ qua **identity** và phát dữ liệu riêng cho người khác, đó là **lỗi lộ dữ liệu nghiêm trọng hơn CORS mismatch**.

Không sử dụng CORS như tường bảo vệ duy nhất cho dữ liệu; client ngoài browser có thể gọi endpoint trực tiếp nếu mạng/credentials cho phép.

## 34. Bảng quyết định 30 ca chẩn đoán

Giả định các requests là browser Fetch đến API khác origin, trừ các hàng nêu rõ:

| # | Quan sát | Lớp cần kiểm tra trước | Kết luận |
|---|---|---|---|
| 1 | PUT lần đầu có OPTIONS, lần sau không | CORS preflight cache | Có thể đã tái dùng permission |
| 2 | GET không có OPTIONS từ đầu | Safelisted method/headers | Có thể không cần preflight |
| 3 | GET có `Authorization` và OPTIONS | CORS preflight | Authorization không safelisted |
| 4 | POST JSON xuất hiện OPTIONS | Request Content-Type | `application/json` không safelisted |
| 5 | Max-Age 600, nhưng 1 phút sau vẫn OPTIONS | Cache key/browser eviction/clamp | Không bảo đảm giữ đủ 600 giây |
| 6 | Max-Age 86400, nhưng 2 giờ sau có OPTIONS | Browser cap | Server không quyết định tuyệt đối TTL |
| 7 | Max-Age 0, nhiều OPTIONS | CORS preflight cache | Phù hợp việc không giữ permission hữu ích |
| 8 | Đổi URL từ /42 sang /43, OPTIONS trở lại | Cache key | URL khác có thể cần entry khác |
| 9 | Đổi bearer token value, không có OPTIONS | Permission cho header name | Token value không nằm trong ACRH |
| 10 | Thêm `X-Diagnostic-ID`, OPTIONS trở lại | Header-name permission | Cache thiếu tên mới |
| 11 | Đổi source origin app → admin, OPTIONS trở lại | Cache origin/partition | Hai source origins không mặc nhiên chia sẻ permission |
| 12 | Đổi credentials mode sang include | CORS cache/credentials | Điều kiện wildcard và cache match khác |
| 13 | Preflight `204` nhưng PUT không gửi | ACAO/ACAM/ACAH/ACAC | Status 204 chưa đủ |
| 14 | GET trả 200, JS Fetch reject | Actual CORS check | Thiếu/sai ACAO/ACAC có thể là nguyên nhân |
| 15 | ACAO wildcard với credentials include | Actual/preflight CORS | Không hợp lệ |
| 16 | App đọc được catalog, admin bị CORS | `Vary: Origin`, CDN | Có thể chọn cache variant sai |
| 17 | CDN thêm ACAO `*`, Spring thêm exact | Multiple CORS headers | Browser có thể từ chối |
| 18 | Response chỉ có `Vary: Accept-Encoding` | HTTP cache variants | Có thể thiếu Origin nếu ACAO thay đổi |
| 19 | CORS response luôn ACAO `*`, public | HTTP cache | Không cần Vary Origin chỉ vì ACAO |
| 20 | GET 200 body cá nhân bị shared cache | Identity/cache controls | Vary Origin không đủ |
| 21 | `Cache-Control: no-store` nhưng PUT vẫn không OPTIONS | Preflight cache riêng | No-store HTTP không xóa permission |
| 22 | Network không gửi GET dù cache no-store? | App/service worker/actual config | Cần kiểm tra tầng khác, không suy CORS |
| 23 | GET revalidation thấy 304 | HTTP cache và ETag | 304 không phải preflight permission |
| 24 | `If-None-Match` do JS đặt làm OPTIONS | Header safelist | Conditional header không safelisted |
| 25 | ETag đọc `null` dù Network thấy | ACEH | ETag không thuộc response safelist |
| 26 | OPTIONS `401` vì không cookie | Security filter | Preflight thường không có credentials |
| 27 | OPTIONS đạt, actual PUT `403` | Authorization | Preflight không cấp quyền tài nguyên |
| 28 | Gateway trả 502 thiếu ACAO | Gateway/error response | JS có thể không đọc được status |
| 29 | Java/curl đọc body không ACAO | Client không phải browser | Không chứng minh browser CORS đạt |
| 30 | Fetch POST reject nhưng đơn hàng đã tạo | Actual side effect | Không retry mù quáng |

## 35. Các ngộ nhận cần tránh

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Access-Control-Max-Age là Cache-Control max-age.” | Một bên preflight cache, một bên HTTP representation cache. |
| “Max-Age 600 nghĩa JSON được cache 10 phút.” | Không; nó chỉ gợi ý TTL permission preflight. |
| “Max-Age là TTL session cookie.” | Không; cookie có expiry/Max-Age riêng. |
| “Max-Age 86400 bảo đảm browser không hỏi OPTIONS trong 1 ngày.” | Không; browser có cap/eviction và matching rules. |
| “Không thấy OPTIONS nghĩa PUT khỏi cần CORS.” | Có thể preflight cache còn hợp lệ. |
| “Không thấy OPTIONS nghĩa browser không kiểm tra ACAO của actual response.” | Actual CORS check vẫn áp dụng. |
| “Browser cache body PUT khi cache OPTIONS.” | Preflight cache không lưu request/response body nghiệp vụ. |
| “Đổi bearer token value luôn tạo preflight mới.” | Permission xét header names; token value không được nêu ở preflight. |
| “Preflight cache chỉ cần URL là đủ.” | Còn source origin, method, headers, credentials và partitioning. |
| “Mỗi refresh trang đều xóa preflight cache.” | Không được bảo đảm. |
| “Disable cache trong DevTools chắc chắn xóa preflight cache.” | Preflight cache khác HTTP cache, hành vi tùy browser. |
| “Cache-Control: no-store sẽ buộc OPTIONS mỗi lần.” | Không nhất thiết; không điều khiển preflight cache. |
| “Vary: Origin là danh sách CORS allowlist.” | Không; đây là HTTP cache variant metadata. |
| “Vary: Origin tự cho phép JavaScript đọc response.” | ACAO/ACAC và CORS check mới quyết định. |
| “ACAO luôn `*` thì bắt buộc Vary: Origin.” | Không nếu response thật sự không thay theo Origin. |
| “Vary: Origin bảo vệ khác biệt giữa hai tài khoản.” | Cùng Origin có thể chứa nhiều users; cần cache privacy/auth. |
| “Vary: Cookie luôn thay private/no-store.” | Không; có các ràng buộc cache và threat model riêng. |
| “Cache-Control: public an toàn cho mọi response có ACAO `*`.” | Không; dữ liệu/identity mới quyết định cache sharing. |
| “`Vary: *` nghĩa mọi origins được phép.” | Không; `Vary: *` là ngữ nghĩa HTTP caching khác ACAO wildcard. |
| “Vary Origin thay Vary Accept-Encoding.” | Cần giữ cả hai nếu cả hai ảnh hưởng response. |
| “CDN luôn tôn trọng Vary như browser.” | Cần kiểm tra edge config/custom cache key. |
| “ETag là một CORS credential.” | ETag là representation validator. |
| “304 có body JSON mới.” | 304 không mang response content; cache có thể dùng body đã lưu. |
| “JS luôn thấy 304 nếu Network thấy 304.” | Browser HTTP cache có thể kết hợp và cung cấp response khác. |
| “ETag được đọc sẵn trong CORS response.” | Không; thường cần Access-Control-Expose-Headers. |
| “Nếu JS gắn If-None-Match thì không bao giờ preflight.” | Header đó không CORS-safelisted khi script tự đặt. |
| “Preflight pass nghĩa token hợp lệ.” | Backend auth chỉ kiểm tra trên actual request. |
| “Preflight cache giúp user giữ quyền PUT.” | Authorization phải được xét trên mỗi actual request. |
| “Thiếu ACAO đồng nghĩa server không thực hiện POST.” | Side effect có thể đã xảy ra. |
| “OPTIONS phải có session cookie để policy hợp lệ.” | Preflight thông thường không có credentials. |
| “ACAO `*` + ACAC true hợp lệ với include nếu cookie trống.” | Không; Fetch CORS check theo credentials mode. |
| “CORS ngăn hoàn toàn CSRF.” | Một số cross-origin form requests có thể gây side effects không preflight. |
| “Một status 204 đủ cho preflight.” | Còn kiểm tra ACAO/ACAM/ACAH/credentials. |
| “401/403 là mã trạng thái CORS.” | Đó là HTTP status thực, không phải browser CORS status. |
| “Java HttpClient tự dùng Access-Control-Max-Age.” | Java client ngoài browser không thực thi Fetch preflight cache. |
| “HTTP/2/3 có cache CORS mới với semantics khác.” | CORS/HTTP cache semantics cơ bản không đổi theo framing. |
| “Tắt CORS là cách tối ưu latency.” | Không; cần đúng chính sách, chọn Max-Age phù hợp và giảm preflights hợp lý. |

## 36. Bài tập tình huống và đáp án

**Tình huống 1 — Phân biệt hai TTL.** Preflight trả `Access-Control-Max-Age: 600`, actual GET trả `Cache-Control: max-age=60`. Cái nào giữ permission OPTIONS, cái nào giữ representation?

**Đáp án:** **600 giây** gợi ý TTL preflight cache; **60 giây** là freshness của GET response trong HTTP cache. Hai cơ chế độc lập.

**Tình huống 2 — OPTIONS biến mất.** PUT lặp lần hai không thấy OPTIONS. Browser có bỏ qua chính sách CORS không?

**Đáp án:** **Không nhất thiết**; có thể dùng CORS-preflight cache phù hợp. Actual response CORS check vẫn phải đạt.

**Tình huống 3 — Token thay đổi.** Hai PUT dùng bearer token khác nhau nhưng cùng tên header Authorization, vẫn chỉ một OPTIONS. Có đáng ngờ không?

**Đáp án:** **Không nhất thiết**; ACRH chứa **tên header**, không giá trị token. Backend vẫn xác minh mỗi token ở actual request.

**Tình huống 4 — URL đổi.** PUT `/products/42` có cache preflight, PUT `/products/43` lại OPTIONS. Vì sao?

**Đáp án:** URL đích là một thành phần quan trọng của preflight cache matching; permission không tự áp dụng cho mọi URL.

**Tình huống 5 — Origin đổi.** Frontend app và admin cùng API, nhưng mỗi origin có thể có OPTIONS riêng. Tại sao?

**Đáp án:** Preflight policy có thể khác theo source origin; entries không tự chia sẻ giữa hai origins.

**Tình huống 6 — Header name mới.** Thêm `X-Correlation-ID` làm OPTIONS xuất hiện lại. Điều này hợp lý không?

**Đáp án:** **Có**. Browser cần permission cho tên request header mới nếu chưa được cache entry phù hợp cho phép.

**Tình huống 7 — Đổi body.** JSON body khác nhưng method và headers giữ nguyên, có bắt buộc OPTIONS mới không?

**Đáp án:** **Không chỉ vì body đổi**. Preflight cache không lưu JSON body; vẫn có các điều kiện match/cache khác.

**Tình huống 8 — Max-Age cao.** Server đặt 86400 nhưng browser vẫn gửi OPTIONS sớm. Server có sai spec không?

**Đáp án:** **Không thể kết luận**. Browser có thể clamp TTL, eviction hoặc cache key khác; Max-Age không bảo đảm thời hạn tuyệt đối.

**Tình huống 9 — Max-Age 0.** API đặt `Access-Control-Max-Age: 0` để debug. Điều này làm HTTP GET response hết cache không?

**Đáp án:** **Không**. Nó ảnh hưởng permission preflight, không thay `Cache-Control` của GET.

**Tình huống 10 — No-store.** Actual GET có `Cache-Control: no-store` nhưng PUT vẫn không OPTIONS lần hai. Mâu thuẫn?

**Đáp án:** **Không**. No-store điều khiển HTTP representation cache; preflight cache riêng.

**Tình huống 11 — Hai origins.** GET từ `app` và `admin` có cùng JSON nhưng ACAO khác. Có cần xét `Vary: Origin`?

**Đáp án:** **Có** khi response được HTTP cache lưu và ACAO thay đổi theo Origin; Vary giúp cache chọn đúng variant.

**Tình huống 12 — ACAO wildcard.** Public catalog luôn trả ACAO `*` cho mọi origins. Có luôn cần `Vary: Origin`?

**Đáp án:** **Không** chỉ vì có CORS, nếu response không thay đổi theo request Origin.

**Tình huống 13 — Cache variant sai.** Admin nhận ACAO `https://app.example.test` từ CDN. Browser cho đọc không?

**Đáp án:** **Không** vì ACAO không khớp source origin admin. Kiểm tra Vary, CDN cache key và header rewriting.

**Tình huống 14 — Vary trên content negotiation.** API đã có `Vary: Accept-Encoding`, muốn thêm Origin. Nên xử lý?

**Đáp án:** **Hợp nhất** thành `Vary: Accept-Encoding, Origin` nếu cả hai ảnh hưởng response; không ghi đè chiều cũ.

**Tình huống 15 — Vary wildcard.** `Vary: *` có giống `Access-Control-Allow-Origin: *` không?

**Đáp án:** **Không**. `Vary: *` là metadata HTTP cache selection; ACAO wildcard là CORS permission trong điều kiện phù hợp.

**Tình huống 16 — Dữ liệu cá nhân.** A và B dùng cùng app origin; server trả `Vary: Origin`. Shared cache có thể phát dữ liệu A cho B không nếu cấu hình sai?

**Đáp án:** **Có**, vì cùng Origin không phân biệt người dùng. Cần cache controls/private data isolation và auth.

**Tình huống 17 — Authorization.** `GET /private/report` mang Authorization, có ACAO `*` và Cache-Control public. Có tự an toàn không?

**Đáp án:** **Không**. Cần đánh giá token, dữ liệu riêng, CORS trust model và quy tắc HTTP shared caching đối với Authorization.

**Tình huống 18 — 304.** Network thấy `304 Not Modified`, JavaScript nhận JSON đã có từ cache. Mâu thuẫn?

**Đáp án:** **Không**. HTTP cache có thể kết hợp 304 metadata với stored representation.

**Tình huống 19 — 304 và ACAO.** Cache revalidate theo Origin nhưng 304 thiếu CORS metadata phù hợp. Có thể phát sinh lỗi?

**Đáp án:** **Có thể**. Cần xử lý `Vary: Origin` và các headers trên cached/304 responses nhất quán để response browser cung cấp vượt CORS.

**Tình huống 20 — ETag.** JavaScript cross-origin đọc `ETag` trả null dù response có ETag. `Vary: Origin` có giải quyết không?

**Đáp án:** **Không**. Nếu CORS response hợp lệ, cần `Access-Control-Expose-Headers: ETag` để đọc tên header không safelisted.

**Tình huống 21 — If-None-Match.** Script tự đặt `If-None-Match` cho GET cross-origin. Có thể cần OPTIONS không?

**Đáp án:** **Có**, vì header do script đặt không thuộc CORS-safelisted request headers.

**Tình huống 22 — Preflight pass, PUT 412.** PUT có `If-Match`, browser không hỏi lại OPTIONS nhưng backend trả 412. Lỗi Max-Age?

**Đáp án:** **Không**. ETag precondition không khớp; preflight cache không quyết định state concurrency.

**Tình huống 23 — ACAO wildcard và include.** Credentialed GET lấy response từ HTTP cache có ACAO `*`. Browser được đọc?

**Đáp án:** **Không**. Cache hit không làm wildcard ACAO hợp lệ với credentials mode include.

**Tình huống 24 — Cache và CSRF.** OPTIONS cache còn permission PUT, user mất quyền. Có nghĩa backend phải cho PUT?

**Đáp án:** **Không**. Server kiểm tra authorization/CSRF trên actual PUT; preflight cache không cấp quyền user.

**Tình huống 25 — Form POST.** Một HTML form có thể gửi POST không preflight. `Access-Control-Max-Age` có phải biện pháp chống CSRF?

**Đáp án:** **Không**. Cần CSRF protection độc lập.

**Tình huống 26 — `OPTIONS 401`.** Security filter đòi cookie trên preflight và trả 401. Nên sửa ở đâu?

**Đáp án:** Cấu hình CORS handling/security filter đúng thứ tự; giữ auth/authorization/CSRF trên actual requests.

**Tình huống 27 — Lỗi gateway.** Backend có ACAO đúng nhưng gateway tự tạo 502 thiếu ACAO. Frontend thấy Fetch rejection. Có thể kết luận controller đã trả 502?

**Đáp án:** **Không**. Gateway có thể là nơi tạo response; kiểm tra error handling và logs đúng tầng.

**Tình huống 28 — Service worker.** GET không đi mạng dù HTTP cache đã tắt. Có nhất thiết do preflight cache?

**Đáp án:** **Không**. Service Worker/Cache API hoặc application state có thể phục vụ response.

**Tình huống 29 — Curl.** Curl gửi OPTIONS thủ công hai lần và lần nào cũng nhận Max-Age 600. Có nghĩa browser sẽ gửi OPTIONS hai lần?

**Đáp án:** **Không**. Curl không thực thi browser CORS-preflight cache. Cần kiểm thử trong browser.

**Tình huống 30 — Retry.** POST đã tạo đơn nhưng response bị CORS chặn. Có nên retry tự động không?

**Đáp án:** **Không mù quáng**. Cần kiểm tra outcome, idempotency key và policy retry để tránh tạo đơn trùng.

## 37. Một bài lab tổng hợp theo ba vòng kiểm thử

Để nhìn rõ ba tầng **preflight permission → HTTP cache variant → actual API response**, hãy sử dụng một **staging API được phép thử**, không ghi dữ liệu production.

### Vòng A — Kiểm tra CORS preflight cache

Thiết lập backend thử nghiệm:

```text
PUT /test/cors-probe
Chấp nhận source Origin: https://app.example.test
Chấp nhận method PUT
Chấp nhận Content-Type và X-Diagnostic-ID
OPTIONS response: 204 + Access-Control-Max-Age: 60
PUT response: 200 + ACAO phù hợp, không thay đổi trạng thái hệ thống
```

1. Mở trang frontend trong browser ở origin được cho phép.
2. Gọi PUT thử lần thứ nhất và ghi nhận OPTIONS + PUT.
3. Gọi PUT lần hai với cùng URL/method/header names, quan sát xem OPTIONS có được bỏ qua không.
4. Đổi **giá trị** `X-Diagnostic-ID` nhưng không đổi tên, quan sát.
5. Thêm **tên** `X-Correlation-ID` và cấu hình server cho phép nó, quan sát xem cần permission mới không.
6. Đổi URL thử nghiệm từ `/test/cors-probe` sang `/test/cors-probe-v2`, quan sát.
7. Ghi rõ **browser, profile, context, Max-Age, thời điểm và kết quả**; không suy browser nào cũng có timeline giống nhau.

**Điều học được:** Preflight cache phụ thuộc context và permission method/header names, không phải JSON body và không phải cached representation.

### Vòng B — Kiểm tra ACAO thay đổi theo Origin và HTTP cache

Thiết lập endpoint công khai:

```text
GET /test/catalog
Cho phép app.example.test và admin.example.test
Body JSON giống nhau ở cả hai
ACAO phản hồi đúng Origin được allowlist
Vary: Origin
Cache-Control: public, max-age=120
```

1. Gọi từ trang app, ghi ACAO/Vary/Cache-Control.
2. Gọi từ trang admin, ghi ACAO/Vary/Cache-Control.
3. Quan sát CDN cache-hit/miss nếu có, không cố tình phá cache production.
4. Đối chiếu hai requests có nhận ACAO đúng với từng source origin không.
5. Kiểm tra `Vary` vẫn chứa `Accept-Encoding` hoặc `Accept` nếu response thực tế phụ thuộc các fields này.
6. Nếu muốn thử lỗi variant, chỉ mô phỏng trên môi trường test riêng; **không làm CDN chia sẻ dữ liệu cá nhân sai ở production**.

**Điều học được:** HTTP cache phải chọn response variant theo những request headers làm response thay đổi; `Vary: Origin` không phải phép cho phép CORS hay nhận dạng user.

### Vòng C — Phân biệt GET cache, ETag và response lỗi

Thiết lập endpoint test có ETag:

```text
GET /test/catalog
ETag: "catalog-v17"
Vary: Origin
Cache-Control: public, max-age=30
ACAO theo Origin
```

1. Lần đầu GET trả `200` và JSON.
2. Sau freshness, quan sát điều kiện tái kiểm tra nếu browser/cache sử dụng.
3. Khi server trả `304 Not Modified`, ghi response headers và cách browser Fetch cung cấp data.
4. Thử kiểm tra một response `401` hoặc `503` ở route được phép để xem ACAO có được phát từ error handler/gateway không.
5. So sánh `Cache-Control` và `Access-Control-Max-Age`: thay mỗi cái trong phạm vi test rồi ghi hiện tượng khác nhau.
6. Xem Service Worker/Cache API có đang can thiệp không trước khi kết luận.

**Điều học được:** ETag/revalidation, HTTP cache và CORS preflight cache vận hành ở những tầng khác nhau. Cache có thể giúp hiệu năng, nhưng vẫn cần **đúng response access và security policy**.

## 38. Checklist triển khai và gỡ lỗi

1. **Xác định source origin và target origin** bằng scheme, host, port hiệu dụng.
2. **Phân biệt same-site với same-origin**, nhất là frontend và API khác subdomain.
3. **Phân loại request có cần preflight không**, xét method và CORS-safelisted request headers/values.
4. **Đọc `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`** trên OPTIONS.
5. **Hiểu ACRM là method dự kiến**, không phải method hiện tại OPTIONS.
6. **Hiểu ACRH là tên headers dự kiến**, không chứa token, media type value hay body.
7. **Cấu hình ACAO/ACAM/ACAH** đúng policy trước khi chỉnh cache.
8. **Với credentials include**, dùng ACAO exact origin + ACAC `true` theo nhu cầu; không dùng wildcard ACAO.
9. **Không mặc định yêu cầu cookie trong preflight**, vì OPTIONS thông thường không có credentials.
10. **Chỉ chọn Max-Age trong khoảng phù hợp** với tải/latency và khả năng thay đổi CORS policy.
11. **Đừng coi Max-Age là TTL bắt buộc của browser**; có browser caps, eviction, partitioning và matching rules.
12. **Đừng coi Access-Control-Max-Age là Cache-Control**.
13. **Đừng suy không có OPTIONS nghĩa là bỏ CORS**; có thể dùng preflight cache.
14. **Nếu cần debug re-preflight, dùng staging/test context** và tránh requests ghi lên production.
15. **Không dùng `Request.cache: 'no-store'` như lệnh xóa preflight cache**.
16. **Xác định ACAO có đổi theo request Origin không**.
17. **Nếu ACAO thay đổi theo Origin và response có thể cache**, kiểm tra `Vary: Origin`.
18. **Nếu ACAO luôn `*` cho public response**, không thêm Vary Origin chỉ theo thói quen khi response không phụ thuộc Origin.
19. **Hợp nhất `Vary` hiện có**, giữ `Accept-Encoding`/`Accept-Language`/`Accept` nếu cần.
20. **Kiểm tra CDN/custom cache key** vì edge có thể xử lý Vary khác kỳ vọng.
21. **Không để gateway và Spring phát multiple ACAO fields xung đột**.
22. **Không dùng `Vary: Origin` làm cache key phân biệt users**.
23. **Đặt `Cache-Control: private/no-store` thích hợp** cho response cá nhân hóa.
24. **Xem ràng buộc shared caching với Authorization** và dữ liệu riêng.
25. **Hiểu `304` là tái kiểm tra metadata**, không phải JSON response mới.
26. **Giữ ACAO/Vary/ETag nhất quán** trên responses `200` và đường revalidation `304`.
27. **Nếu JS cần đọc `ETag`, cân nhắc `Access-Control-Expose-Headers: ETag`**.
28. **Không nhầm tự đặt If-None-Match với HTTP cache tự revalidate**, vì preflight behavior có thể khác.
29. **Kiểm tra redirect chain và final URL**, không chỉ origin ở URL ban đầu.
30. **Kiểm tra ACAO trên cả error responses**, gồm `401`/`403`/`429`/`500`/`502`/`503`/`504` khi frontend cần đọc.
31. **Giữ authentication, authorization và CSRF protection** trên actual request, bất kể preflight cache.
32. **Không dùng thiếu ACAO để ngăn mọi side effects**, vì server vẫn có thể xử lý request.
33. **Kiểm tra Service Worker và CacheStorage** khi Network/HTTP cache không giải thích được hiện tượng.
34. **Dùng DevTools để kiểm tra browser thật**, curl/Java chỉ để quan sát HTTP response.
35. **Đừng quy mọi Fetch rejection thành CORS**, xét DNS/TLS/CSP/mixed content/abort.
36. **Không tự gán HTTP status `403`/`504`** nếu JavaScript chưa nhận được Response.
37. **Không tự retry POST/PUT sau CORS/network failure** nếu chưa xác minh outcome và idempotency.
38. **Đo hiệu năng bằng số OPTIONS, latency và backend load**, không tối ưu Max-Age bằng suy đoán.
39. **Xem lại policy khi mở thêm frontend origins/tenants**, không phản chiếu mọi Origin tùy ý.
40. **Kiểm thử cả HTTP/1.1, HTTP/2, HTTP/3 trong môi trường cần hỗ trợ**, nhưng nhớ CORS/cache semantics không phụ thuộc framing.

## 39. Quy tắc lựa chọn nhanh cho từng tình huống

| Mục tiêu | Nên điều chỉnh/kiểm tra | Không dùng để thay thế |
|---|---|---|
| Giảm số OPTIONS của PUT/PATCH/DELETE cross-origin | `Access-Control-Max-Age` + preflight permission policy | `Cache-Control` trên GET |
| Giảm GET bandwidth/backend load | `Cache-Control`, ETag/`304`, CDN đúng policy | `Access-Control-Max-Age` |
| Trả ACAO chính xác cho hai origins | Exact origin allowlist + `Vary: Origin` khi response cacheable và biến thể khác | Phản chiếu mọi Origin |
| Tránh CDN đưa nhầm ACAO của app cho admin | `Vary: Origin`, CDN cache key, gateway headers | Tăng Max-Age |
| Tránh cache dữ liệu tài khoản của user A cho B | Auth/authorization, `Cache-Control: private/no-store`, identity-aware cache design | `Vary: Origin` một mình |
| Giải thích Network thấy 304 | HTTP cache revalidation và ETag | CORS preflight cache |
| JS đọc ETag của cross-origin response | ACAO hợp lệ + `Access-Control-Expose-Headers: ETag` | `Access-Control-Allow-Headers: ETag` |
| Xử lý `401` sau preflight pass | Authentication/session/token | Mở ACAO wildcard |
| Xử lý `403` của actual PUT | Authorization/CSRF/resource policy | Nâng Max-Age |
| Xử lý frontend không đọc được gateway `502` | CORS headers trên error response cho origin tin cậy | Tắt security |
| Ngăn thao tác ghi trùng sau network error | Idempotency key, kiểm tra outcome, retry policy | Preflight Max-Age |

**Kết luận:** Trong HTTP request–response, `Access-Control-Max-Age` cho browser biết **có thể tái dùng kết quả tiền kiểm CORS trong bao lâu**, còn `Vary: Origin` hướng dẫn **HTTP cache lựa chọn đúng response variant khi ACAO hoặc nội dung thay đổi theo source Origin**. Hai cơ chế **không thay nhau**, cũng không thay `Cache-Control`, `ETag`, authentication, authorization hoặc CSRF protection. Nếu OPTIONS biến mất, hãy kiểm tra **preflight cache**; nếu hai origins nhận nhầm ACAO, hãy kiểm tra **`Vary: Origin` và CDN**; nếu người dùng nhận nhầm dữ liệu tài khoản, hãy kiểm tra **cache privacy và phân quyền** trước tiên. Đọc đúng từng tầng giúp hệ thống Java API vừa có hiệu năng tốt vừa tuân thủ CORS và HTTP caching semantics.

### Tài liệu tham khảo

- [WHATWG Fetch Standard — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): OPTIONS, kiểm tra response và thời hạn cache kết quả.
- [WHATWG Fetch Standard — CORS-preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): cache entries, matching và lifecycle của browser.
- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): ACAO/ACAM/ACAH/ACAC và điều kiện credentials.
- [WHATWG Fetch Standard — CORS-safelisted request-header](https://fetch.spec.whatwg.org/#cors-safelisted-request-header): điều kiện có/không preflight.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): scheme, host, port và serialized origins.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): OPTIONS, `Vary`, conditional requests, redirects và status codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, shared/private caches, `Vary`, revalidation và `304`.
- [MDN — Access-Control-Max-Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Max-Age): header, đơn vị và giới hạn browser.
- [MDN — Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary): lựa chọn HTTP cache variants.
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control): freshness, privacy và cache directives.
- [MDN — CORS preflight request](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request): preflight cache và OPTIONS.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS headers, preflight, credentials và lỗi thường gặp.
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): HTTP cache, freshness, validators và `Vary`.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): browser Fetch behavior và response visibility.
- [Spring Framework — CORS configuration](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): cấu hình origins, methods, maxAge và Web MVC.
- [Spring Security — CORS integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): xử lý CORS với security filter chain.
