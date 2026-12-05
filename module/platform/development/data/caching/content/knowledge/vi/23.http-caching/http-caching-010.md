# Cache phản hồi có xác thực và dữ liệu cá nhân

> **Học phần:** DATA_CACHING · **Chương:** Cache HTTP

Một nền tảng học trực tuyến dùng Spring Boot để phục vụ `GET /api/me/dashboard`. Response có tên người học, tiến độ, khóa học đã mua và quyền truy cập. Để giảm độ trễ, nhóm thêm `Cache-Control: public, max-age=300` như đã làm với danh mục khóa học công khai. Trong môi trường có reverse proxy/CDN, quyết định ấy có thể khiến **một bản phản hồi gắn với tài khoản được lưu trong shared cache**. Nếu cache key hoặc cấu hình phân vùng sai, một người dùng khác có nguy cơ nhận nội dung của tài khoản trước.

Vấn đề không chỉ là “TTL nên ngắn hơn”. Với dữ liệu cá nhân và nội dung cần quyền truy cập, cần trả lời **ai được phép nhìn thấy response**, **cache nào được phép giữ nó**, **điều kiện nào phải kiểm tra trước mỗi lần phục vụ**, và **điều gì xảy ra khi logout, đổi tài khoản hoặc thu hồi quyền**.

Một chính sách khởi đầu an toàn cho API chứa dữ liệu nhạy cảm là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"displayName":"Người học A","enrolledCourses":[735]}
~~~

`no-store` yêu cầu các HTTP cache tuân thủ không lưu response; `private` nêu rõ response không dành cho shared cache. Hai chỉ thị kết hợp thể hiện ý định rõ ràng, dù về mặt cấm lưu, `no-store` đã mạnh hơn. **Header là một lớp bảo vệ, không thay xác thực, phân quyền, cô lập key hoặc kiểm soát những bản sao ngoài HTTP cache.**

Trong module **DATA_CACHING**, mục tiêu là thiết kế cache để giảm độ trễ và tải nguồn mà vẫn giữ đúng đắn, độ mới và dung lượng, vận dụng TTL, invalidation, cache phân tán, Caffeine, Redis và Spring Cache. Bài này tập trung vào **HTTP response caching khi có Authorization/Cookie và dữ liệu cá nhân**, cách tránh rò rỉ qua browser/proxy/CDN, khi nào có thể cache riêng trong browser, cách xác thực lại `ETag`/`304`, tích hợp Spring và bộ kiểm thử an toàn.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **browser/private cache**, **shared cache** như proxy/CDN và cache dữ liệu backend Caffeine/Redis.
2. Giải thích đúng các chỉ thị `private`, `no-store`, `no-cache`, `public`, `max-age`, `s-maxage`, `must-revalidate`.
3. Hiểu vì sao request chứa `Authorization` và request xác thực bằng `Cookie` có các rủi ro shared caching **không giống nhau**.
4. Chọn HTTP caching policy cho public resource, dashboard cá nhân, báo cáo theo tenant, dữ liệu nhạy cảm, lỗi 401/403 và download có kiểm soát.
5. Giải thích vì sao `Vary: Cookie` hoặc `Vary: Authorization` **không đủ** thay `private/no-store` và kiểm tra quyền.
6. Dùng conditional requests `If-None-Match`, `ETag` và `304 Not Modified` mà vẫn kiểm tra quyền **trước khi** công nhận validator.
7. Cấu hình Spring MVC/Spring Security và CDN/reverse proxy để không cache nhầm personalized responses.
8. Thiết kế logout, session rotation, permission revocation, invalidation Redis/Caffeine và Service Worker cache an toàn.
9. Kiểm thử nhiều tài khoản/tenant, thay đổi quyền, header trên response lỗi, cache key CDN và đo hiệu quả/chi phí.

## 2. Mô hình đe dọa: response đang nằm ở đâu?

~~~mermaid
flowchart LR
    UserA["Người dùng A / Browser A"] --> Browser["Browser HTTP cache"]
    Browser --> SW["Service Worker / Cache Storage (nếu có)"]
    SW --> CDN["CDN / shared reverse proxy"]
    CDN --> App["Spring Boot API"]
    App --> L1["Caffeine L1"]
    L1 --> L2["Redis L2"]
    L2 --> DB["Database"]
    UserB["Người dùng B / Browser B"] --> CDN
~~~

Một response có thể có **nhiều loại bản sao**. Chúng không chịu cùng một hợp đồng:

| Nơi giữ bản sao | Có thể phục vụ cho ai? | Chịu `Cache-Control` theo HTTP cache? | Rủi ro nổi bật |
| --- | --- | --- | --- |
| Browser HTTP cache | Một browser profile/context | **Có** nếu cache tuân thủ | Người khác dùng chung máy/profile, stale sau logout |
| Forward proxy/reverse proxy | Nhiều người dùng | **Có**, tùy cấu hình và tuân thủ | Cross-user/tenant data leak |
| CDN edge cache | Nhiều người dùng/region | **Có**, nhưng rule tùy provider có thể can thiệp | Cache key sai, override origin directives |
| Service Worker Cache Storage | Do JavaScript của ứng dụng điều khiển | **Không tự áp toàn bộ semantics HTTP cache** cho các lệnh lưu thủ công | App code lưu response nhạy cảm |
| Caffeine L1 | JVM ứng dụng | Không | Key thiếu user/tenant, auth trên hit |
| Redis L2 | Các API instances | Không | Key chung, serializer/version, invalidation |
| Browser localStorage/IndexedDB | Origin/browser profile | **Không** | Token/PII tồn tại ngoài HTTP cache |

**Chỉ thị `Cache-Control` kiểm soát hành vi HTTP cache tuân thủ.** Nó không ngăn người dùng chủ động lưu một tệp, không xóa tự động localStorage, không mã hóa dữ liệu trong transit và không cấm chương trình độc hại ghi lại bytes đã nhận.

### 2.1. Hai câu hỏi cần tách

1. **Có được lưu response không?** Browser/private cache và shared cache có quyền khác nhau.
2. **Có được tái sử dụng response để trả cho request này không?** Ngay cả cache đang giữ một entry, nó còn phải áp freshness, `Vary`, validators và điều kiện reuse; ứng dụng phải bảo đảm authorization.

Một response được phép lưu nhưng **chưa được phép reuse** khi chưa xác minh, ví dụ `Cache-Control: private, no-cache`.

### 2.2. Caching không làm giảm yêu cầu bảo mật

Không được dùng “response đã có trong CDN” để bỏ qua kiểm tra người gọi có quyền xem course/tenant. Nếu một protected response được dùng chung, điều kiện quyền **phải được thực hiện ở trước mọi lần phục vụ**, không chỉ lúc origin tính response lần đầu.

## 3. Shared cache khác private cache thế nào?

**Private cache** theo HTTP là cache dành cho **một user agent/người dùng**, điển hình browser. **Shared cache** là cache có thể phục vụ nhiều người dùng, chẳng hạn proxy hoặc CDN.

~~~text
Browser A -- GET /api/me --> CDN --> Spring
Browser B -- GET /api/me --> CDN --> Spring
~~~

Nếu CDN dùng **chỉ URL path** để key, hai request có cùng URL `/api/me` sẽ trùng key. Điều đó cực kỳ nguy hiểm nếu CDN đã bị cấu hình lưu response theo user A.

### 3.1. HTTPS có giải quyết nhầm cache không?

Không. TLS bảo vệ dữ liệu trên kết nối giữa các điểm, nhưng một CDN/reverse proxy được phép kết thúc TLS vẫn nhìn thấy response và có thể lưu nó theo policy. “Endpoint dùng HTTPS” **không phải lý do cho phép `public` đối với dữ liệu cá nhân**.

### 3.2. Một shared cache đúng chuẩn vẫn cần cấu hình đúng

HTTP caching specification đặt ràng buộc cho việc lưu và tái sử dụng response. Nhưng hệ thống thực còn có:

- CDN rules override origin `Cache-Control`.
- Framework response caching middleware tự chọn key/expiration.
- Reverse proxy cấu hình bypass không đầy đủ.
- Edge function hoặc application caching layer không hoạt động giống HTTP cache chuẩn.

Không thể kết luận “chắc chắn an toàn” chỉ từ một header nếu hạ tầng có thể thay đổi hành vi. Cần **integration test qua đúng đường CDN/proxy production-like**, không chỉ gọi trực tiếp localhost.

## 4. Các chỉ thị Cache-Control quan trọng

### 4.1. private

~~~http
Cache-Control: private, max-age=30
~~~

`private` có nghĩa response **không được shared cache lưu** theo HTTP semantics; private/browser cache có thể lưu nếu các điều kiện khác cho phép. Đây là **cô lập nơi lưu**, không phải “mã hóa response” hoặc “tự động biết user là ai”.

Một browser profile dùng chung giữa nhiều người vẫn có thể giữ dữ liệu nếu login/logout/switch account không được thiết kế đúng. Vì vậy đối với dữ liệu rất nhạy cảm, thường dùng `no-store`.

### 4.2. no-store

~~~http
Cache-Control: no-store
~~~

`no-store` yêu cầu HTTP cache tuân thủ **không lưu request/response theo phạm vi directive**, nên là lựa chọn mặc định an toàn cho thông tin nhạy cảm hoặc chỉ phục vụ sau kiểm tra quyền mới nhất.

Hạn chế phải ghi nhớ:

- Không hồi tố xóa các bản response **đã được lưu trước đó** với policy khác.
- Không điều khiển mọi hệ lưu trữ ngoài HTTP cache như Service Worker `CacheStorage`, localStorage/IndexedDB hay screenshot.
- Không thay authorization, phân vùng tenant, mã hóa hoặc loại bỏ PII khỏi log.

### 4.3. no-cache

~~~http
Cache-Control: private, no-cache
~~~

Tên dễ gây hiểu nhầm: `no-cache` **không có nghĩa không được lưu**. HTTP cache **có thể giữ response**, nhưng phải **xác minh lại với origin** trước khi tái sử dụng theo semantics HTTP. Nếu server trả `304 Not Modified` sau khi đã kiểm tra quyền, client có thể dùng body cũ từ private cache.

**Do đó `private, no-cache` và `private, no-store` không tương đương.** Chọn no-cache khi nghiệp vụ chấp nhận lưu trong browser và muốn conditional revalidation; chọn no-store khi không được giữ bản sao.

### 4.4. public

~~~http
Cache-Control: public, max-age=600
~~~

`public` báo response **có thể được shared cache lưu** nếu thỏa các điều kiện khác. Đây là chỉ thị **nguy hiểm** khi response phụ thuộc tài khoản, tenant hoặc quyền.

Không thêm `public` chỉ để “CDN nhanh hơn” khi chưa chứng minh **mọi user hợp lệ nhìn thấy cùng một representation** và mọi header/body đều không chứa dữ liệu cá nhân. Thận trọng với cả trạng thái redirect, error, HTML có tên người dùng và `Set-Cookie`.

### 4.5. max-age và s-maxage

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

- `max-age` xác định freshness lifetime tương đối cho cache nói chung, chịu các quy tắc khác.
- `s-maxage` định nghĩa freshness lifetime riêng cho **shared cache**, ưu tiên hơn `max-age` ở shared cache và còn có hiệu ứng riêng với request chứa Authorization.
- Chúng **không tự xác minh quyền** và không tự xóa bản cache khi quyền thay đổi.

Với content public thật sự, có thể cân nhắc các giá trị trên. Với protected/personalized content, `s-maxage` không phải cách “cache an toàn hơn” — nó có thể **mở đường cho shared reuse** nếu không có cơ chế phân vùng và ủy quyền đúng.

### 4.6. must-revalidate

`must-revalidate` yêu cầu cache không dùng response đã stale khi chưa revalidate thành công theo semantics của directive. Nó **không có nghĩa không lưu**, và quan trọng hơn: trong HTTP caching semantics hiện đại, `must-revalidate` là một trong các chỉ thị có thể cho phép shared cache sử dụng response của request có `Authorization` trong điều kiện được quy định.

**Đừng thêm `must-revalidate` rồi nghĩ rằng đã cấm shared caching cho dữ liệu cá nhân.** Nếu muốn cấm shared storage, dùng `private`/`no-store` phù hợp, không chỉ `must-revalidate`.

### 4.7. stale-while-revalidate và stale-if-error

Hai cơ chế này có thể hữu ích với **nội dung công khai** có thể chấp nhận stale, nhưng nguy hiểm cho quyền truy cập bị thu hồi, số dư, tiến độ cần ngay hoặc thông tin hồ sơ nhạy cảm. Một cache tiếp tục trả stale vì origin lỗi có thể kéo dài thời gian phục vụ dữ liệu không còn hợp lệ.

Mọi lựa chọn stale phải bắt đầu từ **business freshness/security SLO**, không xuất phát chỉ từ giảm p99.

## 5. Bảng chọn Cache-Control theo loại response

| Loại response | Gợi ý policy | Shared CDN cache? | Ghi chú |
| --- | --- | --- | --- |
| CSS/JS public, nội dung bất biến theo hash | `public, max-age=31536000, immutable` | Có | Filename/version đổi khi nội dung đổi |
| Danh mục public, giống nhau cho mọi user | `public, max-age=60, s-maxage=120` | Có nếu xác minh mọi biến thể | Không lẫn dữ liệu profile/cookie |
| Hồ sơ học viên, dashboard cá nhân | `private, no-store` | **Không** | Mặc định an toàn |
| Quyền truy cập, hóa đơn, dữ liệu nhạy cảm | `private, no-store` | **Không** | Kiểm tra quyền mọi request |
| Preference ít nhạy cảm, muốn browser revalidation | `private, no-cache` | **Không** | Cần auth + 304 đúng |
| Trang cá nhân ít nhạy cảm được phép lưu 30s | `private, max-age=30, must-revalidate` | **Không** | Chỉ khi policy cho phép stale trong 30s |
| Tài nguyên tenant chỉ thành viên được xem | `private, no-store` mặc định | Không | Tenant ID trên URL không đủ bảo vệ |
| Download report cá nhân | `private, no-store` | Không | Cần content disposition và auth đúng |
| Response 401/403/404 gắn quyền | `private, no-store` | Không | Tránh leak/chặn quyền sau thay đổi |
| Redirect sau login / token exchange | `private, no-store` | Không | Location, session/cookie có thể nhạy cảm |

Đây là **gợi ý thiết kế**, không phải bảng thay thế yêu cầu pháp lý hoặc business. Có thể chọn browser private caching cho vài loại dữ liệu khi đã xác định rõ threat model, phiên làm việc và cơ chế thu hồi.

### 5.1. “Có xác thực” không luôn đồng nghĩa “nội dung cá nhân”

Một request có `Authorization` vẫn có thể tải **ảnh logo công khai giống nhau cho tất cả mọi người**. Nên tách endpoint tài nguyên công khai thành đường **không phụ thuộc phiên đăng nhập**, tránh phản hồi gắn `Set-Cookie`/personalized headers, rồi cache public theo contract rõ.

Ngược lại, một endpoint **không có Authorization header** vẫn có thể là response cá nhân nếu dùng **session cookie**. Không suy từ “không thấy Bearer token” rằng response là public.

## 6. Authorization header và shared caching

Ví dụ:

~~~http
GET /api/me/dashboard HTTP/1.1
Host: learn.example
Authorization: Bearer [redacted]
~~~

Theo nguyên tắc HTTP caching chuẩn, **shared cache có hạn chế đặc biệt** khi lưu/tái sử dụng response của request mang `Authorization`. Nó không được tái sử dụng response để đáp ứng request khác trừ khi response có chỉ thị cho phép theo quy định. Những chỉ thị có ảnh hưởng này bao gồm **`public`, `s-maxage` và `must-revalidate`**.

### 6.1. Điều dễ bị hiểu sai

Sai lầm A: “Có Authorization nên CDN **không bao giờ** được cache.” Điều này không đúng khi origin phát directive cho phép shared caching hoặc CDN có rule override.

Sai lầm B: “Thêm `must-revalidate` là đã bảo mật hơn `private`.” Sai: must-revalidate kiểm soát việc dùng response stale; nó **không phải chỉ thị cấm shared cache** và có hiệu ứng được chuẩn định nghĩa đối với response của request có Authorization.

Sai lầm C: “Chỉ cần `Vary: Authorization` là đủ.” Sai: phân biệt header không thay policy shared storage, xác thực quyền và yêu cầu thu hồi.

### 6.2. Thói quen an toàn

- Đối với API cá nhân: `Cache-Control: private, no-store`.
- Không gửi `public` hoặc `s-maxage` trên protected representation chỉ vì muốn tăng hit.
- Kiểm tra response headers thực **sau** controller, Spring Security, gateway và CDN.
- Kiểm thử cùng URL với **hai danh tính**, cả cookie và Bearer token.

### 6.3. Header Authorization có thể bị gateway thay đổi

Gateway có thể xác thực token rồi chuyển nội bộ bằng header identity khác, hoặc loại bỏ `Authorization` trước origin. Một lớp cache nằm **sau bước biến đổi header** có thể không thấy Authorization nữa. Quy tắc “shared cache thường hạn chế response của request có Authorization” không đủ để bảo vệ mọi kiến trúc; phải cấu hình bypass theo **context xác thực thực tế** tại mỗi lớp.

## 7. Cookie authentication còn dễ bị nhầm hơn

Ví dụ session login:

~~~http
GET /api/me/dashboard HTTP/1.1
Host: learn.example
Cookie: session=[redacted]
~~~

`Cookie` **không kích hoạt tự động cùng ràng buộc shared-cache đặc biệt như `Authorization`** trong HTTP caching semantics. Một response cookie-authenticated có thể bị cached/shared theo policy/rule cấu hình nếu không cấm rõ.

### 7.1. Set-Cookie không phải cờ chống cache phổ quát

Response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=[redacted]; Secure; HttpOnly; SameSite=Lax
Cache-Control: public, max-age=300
~~~

là một cấu hình rất rủi ro nếu chứa nội dung theo user. **Sự hiện diện của `Set-Cookie` không được dùng làm bằng chứng rằng mọi HTTP cache sẽ tự từ chối lưu response.** Một số CDN có rule mặc định bỏ qua, nhưng rule có thể thay đổi theo provider và cấu hình.

### 7.2. Thuộc tính cookie giải quyết bài toán khác

- `Secure`: chỉ gửi cookie qua kết nối bảo mật theo semantics của cookie.
- `HttpOnly`: hạn chế JavaScript đọc cookie.
- `SameSite`: kiểm soát một số bối cảnh cross-site gửi cookie.
- `Path`/`Domain`: giới hạn phạm vi cookie.

Những thuộc tính này **không thay `Cache-Control: private, no-store`**, không làm CDN tự phân vùng response theo user và không sửa cache key backend thiếu tenant/user.

### 7.3. Vary: Cookie không đủ

~~~http
Vary: Cookie
~~~

chỉ hướng dẫn HTTP cache phân biệt representation theo request header Cookie khi khớp biến thể. Nó **không tự cấm shared storage** hoặc tạo hàng rào quyền. Hơn nữa cookie có thể chứa analytics/experiment flags, gây cực nhiều biến thể, giảm hit ratio và tăng nguy cơ lộ định danh qua log/cache keys.

Không dùng `Vary: Cookie` làm phương án duy nhất cho `/api/me`; hãy cấm shared caching với `private/no-store`.

## 8. Vary là công cụ phân biệt representation, không phải ACL

`Vary` chỉ ra những request header nào ảnh hưởng response:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

Ví dụ public catalog trả tiếng Việt/tiếng Anh khác nhau theo `Accept-Language`. Khi đó việc cache tách biến thể là cần thiết để tránh trả nhầm locale.

### 8.1. Những điều Vary làm tốt

- Phân biệt nội dung nén theo `Accept-Encoding` khi semantics và cache hỗ trợ.
- Phân biệt representation public theo `Accept-Language` hoặc content negotiation.
- Giúp cache biết request nào có thể reuse response dựa trên header phù hợp.

### 8.2. Những điều Vary không làm

- Không xác thực người dùng hoặc tenant.
- Không xác định quyền đã bị thu hồi.
- Không thay `private`/`no-store`.
- Không đảm bảo CDN tùy biến cache key sẽ luôn tôn trọng mọi header.
- Không tự ngăn một response cá nhân bị lưu trong hệ custom cache.

### 8.3. Vary: Authorization có thể là bẫy

~~~http
Vary: Authorization
~~~

Nếu một hệ cố dùng header này để phân biệt response theo token, nó có thể tăng cardinality cực mạnh; nguy cơ log/cache-key chứa credential cũng tăng. Một token rotate sẽ tạo biến thể mới, nhưng **các biến thể cũ vẫn có thể tồn tại**. Hệ vẫn cần authorization khi reuse và policy không phục vụ stale quyền.

### 8.4. Vary: * không thay bảo mật

`Vary: *` có semantics khiến cache không thể tìm một matching response để tái sử dụng theo cách thông thường, nhưng **không nên dùng như cơ chế bảo mật** thay `no-store`. Nó không xử lý custom caches, logs, application data cache hoặc yêu cầu quyền tại origin.

## 9. Cache key: URL trùng không có nghĩa representation giống nhau

### 9.1. Kịch bản rò rỉ

~~~mermaid
sequenceDiagram
    participant A as Browser A
    participant Edge as CDN / reverse proxy
    participant App as Spring API
    participant B as Browser B
    A->>Edge: GET /api/me với cookie A
    Edge->>App: Forward authenticated request A
    App-->>Edge: 200 profile A (policy/cache key sai)
    Note over Edge: Lưu theo URL /api/me
    B->>Edge: GET /api/me với cookie B
    Edge-->>B: HIT profile A (rò rỉ)
~~~

Sơ đồ là **anti-pattern**, không phải hành vi đúng của shared cache tuân thủ `private,no-store`. Nó minh họa hậu quả khi edge cache bị cấu hình sai hoặc một custom layer lờ đi policy.

### 9.2. URL chứa tenantId chưa phải bằng chứng quyền

~~~text
GET /api/tenants/17/reports/monthly
~~~

Hai người có cùng tenantId nhưng quyền khác nhau, hoặc một người bị thu hồi quyền, có thể nhận response không giống nhau. `tenantId` trên URL hoặc CDN key không tự kiểm tra role. Với dữ liệu protected, mặc định **bypass shared response caching** và kiểm tra quyền ở đường luôn thực thi.

### 9.3. Edge key dựa trên identity có thể được dùng không?

Một số hệ làm edge caching theo **identity đã được xác minh** cùng tenant, role, permission epoch và representation version. Đó là kiến trúc nâng cao, chỉ chấp nhận khi:

1. Edge biết **danh tính đã xác thực**, không tin header userId tự gửi.
2. Authorization được kiểm tra trước khi trả response cached.
3. Cache key/cách phân vùng chứa mọi thuộc tính thật sự ảnh hưởng representation.
4. Revoke/logout/session rotation/invalidation có đường triển khai tin cậy.
5. TTL/stale fallback không vượt security policy.
6. Có thử nghiệm cross-user/cross-tenant, observability và kill switch.

Nếu chưa đáp ứng những điều này, **không cache shared** response cá nhân. Chọn tối ưu ở data cache backend thay vì cố cache HTTP response protected ở edge.

## 10. Response body không phải nơi duy nhất có dữ liệu cá nhân

Ngay cả body trả static JSON, response có thể chứa:

~~~http
Set-Cookie: session=[redacted]
Location: /account/checkout?state=[redacted]
X-Account-Plan: premium
Content-Disposition: attachment; filename="invoice-user-a.pdf"
ETag: "user-a-version-12"
~~~

Những metadata này có thể tiết lộ tài khoản, quyền, định danh hoặc workflow. Khi quyết định public cache, phải đánh giá **toàn bộ response** gồm:

- Body, headers, status và redirect target.
- CORS/locale/feature flag khác nhau theo request.
- Response được render phía server có tên/email/avatar/role.
- Embedded URLs, pre-signed download links, csrf/session tokens.
- Headers do middleware/gateway thêm sau controller.

**Public cache phải thật sự public theo cả body và headers.**

## 11. ETag và If-None-Match với dữ liệu cá nhân

Conditional HTTP requests cho phép giảm bytes khi representation chưa thay đổi:

~~~http
GET /api/me/preferences HTTP/1.1
If-None-Match: "opaque-user-scoped-v42"
Cookie: session=[redacted]
~~~

Origin có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "opaque-user-scoped-v42"
Cache-Control: private, no-cache
~~~

Đối với private cache được phép lưu response, browser có thể dùng body đã giữ nếu revalidation hợp lệ.

### 11.1. Bắt buộc xác thực và phân quyền **trước khi trả 304**

~~~mermaid
flowchart TD
    A["GET + If-None-Match"] --> B["Xác thực session/token"]
    B --> C{"Còn quyền xem resource?"}
    C -->|"Không"| D["401/403, no-store"]
    C -->|"Có"| E["Lấy current authorized representation/version"]
    E --> F{"Validator có khớp theo HTTP semantics?"}
    F -->|"Có"| G["304, policy headers phù hợp"]
    F -->|"Không"| H["200 với body mới, ETag và policy"]
~~~

Sai lầm là kiểm tra `If-None-Match` hoặc một ETag chung trước khi kiểm tra quyền, khiến người vừa bị revoke vẫn được `304`, hoặc suy ra tài nguyên tồn tại qua khác biệt status/timing.

### 11.2. ETag phải gắn đúng representation

Nếu hai người có hai response khác nhau nhưng dùng cùng ETag `"course-735-v42"`, validator có thể bị dùng sai. Với response personalized, validator phải phản ánh **biến thể thực**: tenant, user/permission-scope nếu cần, locale, projection và version nguồn.

Không nhét raw email, userId, token hoặc dữ liệu nhạy cảm vào ETag. Dùng opaque validator được tính phía server theo contract; tránh biến ETag thành định danh có thể track người dùng qua nhiều ngữ cảnh.

### 11.3. 304 vẫn cần cache policy đúng

Phản hồi `304` có các header liên quan cache như `Cache-Control`, `ETag`, `Vary` theo quy tắc HTTP; không mặc định một middleware chỉ thêm no-store cho status 200 sẽ bảo vệ 304. Test cả `200` và `304` nếu endpoint dùng conditional GET.

### 11.4. Đừng so If-None-Match bằng equality ngây thơ

`If-None-Match` có thể chứa nhiều entity-tags, weak validators hoặc wildcard theo HTTP rules. Một code `etag.equals(header)` là ví dụ đơn giản nhưng **không đầy đủ semantics**. Trong Spring có thể dùng API hỗ trợ conditional requests hoặc một implementation đã được kiểm thử, và đặt check **sau** auth.

### 11.5. no-store và 304 có mục tiêu khác nhau

Nếu endpoint dùng `private, no-store` vì body quá nhạy cảm, không nên kỳ vọng browser HTTP cache giữ body để tái dùng sau một `304`. Nếu business thật sự muốn conditional reuse trong browser, cần đánh giá có cho phép `private, no-cache` và lưu body hay không. **Không hi sinh policy no-store chỉ để lấy 304.**

## 12. Last-Modified và If-Modified-Since cũng cần kiểm tra quyền

~~~http
GET /api/me/preferences HTTP/1.1
If-Modified-Since: Wed, 21 Oct 2015 07:28:00 GMT
~~~

Tương tự ETag, `Last-Modified`/`If-Modified-Since` hỗ trợ revalidation nếu được thiết kế đúng. Nhưng timestamp chỉ đại diện thời điểm thay đổi theo độ phân giải phù hợp; **không chứng minh caller có quyền** và có thể không phân biệt đủ các phiên bản cập nhật nhanh.

### 12.1. Bẫy thời điểm đổi quyền

Giả sử body hồ sơ không đổi nhưng quyền xem hồ sơ bị thu hồi. Nếu origin chỉ so `Last-Modified` của body và trả 304 mà bỏ qua ACL, người dùng cũ có thể tiếp tục dùng bản copy. **Authorization phải kiểm tra lại trước khi công nhận resource là not modified cho người gọi đó.**

### 12.2. Không để source replica lag đánh lừa validator

Writer commit v43 ở primary, replica vẫn ở v42. Một conditional GET đọc replica và trả 304 theo v42 có thể kéo dài stale so với yêu cầu read-your-writes. Route nguồn tới primary hoặc replica đã đạt watermark khi hợp đồng đòi hỏi; validator chỉ là phép so representation sau khi chọn nguồn đủ mới.

## 13. Spring MVC: trả policy rõ ngay ở controller

Ví dụ endpoint cá nhân có protected response:

~~~java
@RestController
@RequestMapping("/api")
public final class ProfileController {
    private final ProfileService profileService;

    public ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @GetMapping("/me/dashboard")
    public ResponseEntity<DashboardDto> dashboard(
            Authentication authentication) {
        // Principal do Spring Security xác thực; không lấy userId
        // tùy ý từ query parameter rồi tin là danh tính caller.
        DashboardDto value =
            profileService.dashboardFor(authentication.getName());

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(value);
    }
}
~~~

Đây là ví dụ tập trung vào header. Production cần bảo đảm security filter chain chặn anonymous, service thực thi authorization thích hợp và không suy `authentication != null` đồng nghĩa đã được xác thực trong mọi cấu hình. Với tenant ID nằm trên URL, service phải kiểm tra quyền trong tenant chứ không chỉ so ID.

### 13.1. Header ở controller chưa bao phủ toàn bộ lỗi

Nếu Spring Security trả `401` trước khi vào controller, controller không thể thêm response header. Nếu exception handler trả `403`/`500` bằng đường khác, cần xác nhận policy được áp ở **tầng response phù hợp** cho cả đường lỗi. Security headers filter, gateway rules và integration tests phải được kiểm tra cùng nhau.

### 13.2. Không dùng @Cacheable trực tiếp trên method bỏ qua auth

Một method có `@Cacheable` có thể không chạy khi hit. Nếu authorization nằm **bên trong** method đó, hit có thể bỏ qua authorization. Vì vậy cần kiểm tra quyền ở đường **luôn thực thi** trước khi sử dụng cached value, hoặc chỉ cache projection public thật sự.

### 13.3. Ví dụ với tenant

~~~java
@GetMapping("/tenants/{tenantId}/courses/{courseId}/progress")
public ResponseEntity<ProgressDto> progress(
        Authentication authentication,
        @PathVariable long tenantId,
        @PathVariable long courseId) {
    accessPolicy.assertCanReadProgress(authentication, tenantId, courseId);
    ProgressDto progress = progressService.load(tenantId, courseId);
    return ResponseEntity.ok()
        .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
        .body(progress);
}
~~~

`accessPolicy` và `progressService` là dependencies minh họa cần tiêm vào controller. Một key Redis phía sau, nếu có, vẫn phải phân vùng theo tenant/user/permission contract và không kéo dài tuổi permission không được phép.

## 14. Spring Security: kiểm tra header thật trên mọi đường

Với cấu hình Spring Security web thông thường, security headers có thể bao gồm:

~~~http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
~~~

Đây là **một bộ header thường gặp**, không phải cam kết áp trong mọi Spring Framework/Spring Security version, cấu hình DSL hay mọi đường response. App hoặc proxy có thể ghi đè/bỏ header; khi dev tắt default security headers, endpoint cá nhân có thể mất bảo vệ.

### 14.1. Spring Security defaults không thay kiểm thử

Hãy test:

- `200` với session cookie.
- `200` với Bearer token.
- `401` anonymous/expired session.
- `403` user không đủ quyền.
- `404` resource không tồn tại hoặc bị ẩn vì quyền.
- `302/303` redirect sau login/logout.
- `304` nếu có conditional GET.
- `500/503` nếu error response có dữ liệu nhạy cảm.

Không chỉ test controller qua mock bỏ security filter rồi kết luận cả chuỗi an toàn.

### 14.2. Legacy headers

`Pragma: no-cache` và `Expires: 0` có thể được thêm vì client/proxy cũ, nhưng đối với HTTP caching hiện đại, `Cache-Control` là chính. Đừng tin rằng chỉ `Pragma` sẽ tạo chính sách no-store đầy đủ. Quy định cần áp ở đúng response và kiểm chứng bằng client qua proxy.

### 14.3. Không vô tình biến public assets thành private

Nếu mọi response đều `no-store`, JS/CSS/images public cũng phải tải lại, tốn bandwidth và latency. Có thể phân nhóm route:

~~~text
/assets/hashed/...       -> public, max-age dài, immutable
/api/public/catalog      -> public cache có biến thể được kiểm soát
/api/me/...              -> private, no-store
/api/tenants/.../private -> private, no-store
/auth/login/logout       -> private, no-store
~~~

Tách policy theo **loại nội dung và yêu cầu quyền**, không chỉ theo “có authentication middleware hay không”.

## 15. Reverse proxy và CDN: phòng thủ nhiều lớp

Không chỉ phát header từ origin; cần kiểm tra cấu hình edge:

1. Mặc định **bypass shared cache** cho `/api/me`, protected tenant routes, auth/session endpoints.
2. Nếu request mang Authorization hoặc session cookie, xác định rõ policy bypass cho từng route phù hợp.
3. Không override `private`/`no-store` bằng rule “cache all GET” trên protected paths.
4. Tách public API/hashed assets vào namespace hoặc route có policy public kiểm chứng.
5. Phân biệt `HIT`, `MISS`, `BYPASS` và `REVALIDATED` bằng observability không lộ credential.

### 15.1. Ví dụ reverse-proxy mang tính minh họa

~~~nginx
# Minh họa bên trong location dành riêng cho protected API.
# Bypass cả việc đọc từ cache và ghi response vào cache.
location /api/me/ {
    proxy_pass http://api_backend;
    proxy_cache_bypass 1;
    proxy_no_cache 1;
    add_header Cache-Control "private, no-store" always;
}
~~~

Đây **không phải file Nginx hoàn chỉnh**; giả định upstream đã cấu hình hợp lệ, cần kiểm tra trùng/ghép header từ origin, error/redirect responses, cách location matching, Nginx version và chính sách tổ chức. Nếu origin đã gửi Cache-Control khác, không nên để nhiều header mâu thuẫn; cấu hình và test kết quả cuối cùng trên wire.

### 15.2. Bypass GET nhưng lỡ cache HEAD/304?

Một middleware có thể xử lý `GET`, `HEAD` và conditional requests khác nhau. Policy test phải bao gồm request method và status codes thích hợp; không dùng lập luận “chúng tôi đã tắt cache GET” để bỏ qua 304/redirect hoặc response từ error handler.

### 15.3. CDN custom key là ranh giới bảo mật

Một CDN dùng key `host + path + query` mà bỏ qua Cookie/Authorization có thể vô tình hợp nhất user nếu cache bị cho phép. Nhưng chỉ bổ sung Cookie vào key cũng không giải quyết ACL/revocation. Với protected response, **bypass** thường an toàn và dễ chứng minh hơn “đưa mọi thứ vào key”.

### 15.4. Purge không luôn là tức thời

CDN invalidation có thể cần thời gian lan truyền, sự kiện duplicate hoặc failure. Nếu một bản bị thu hồi quyền không được phép xuất hiện **ngay**, thiết kế không nên phụ thuộc duy nhất vào purge eventual. Cần authorization tại điểm phục vụ và chọn no-store/bypass ở shared cache.

## 16. Service Worker, Cache Storage và browser persistence

Ứng dụng PWA có thể dùng:

~~~javascript
const cache = await caches.open("offline-v1");
await cache.put(request, response.clone());
~~~

Đây là **Cache Storage API**, do JavaScript điều khiển; nó không tự triển khai toàn bộ quy tắc reuse của HTTP cache cho mọi phản hồi được lưu thủ công. Nếu Service Worker tự lưu `/api/me/dashboard`, chỉ gửi `Cache-Control: no-store` từ origin **chưa đủ** để ngăn logic ứng dụng viết vào Cache Storage trong mọi trường hợp.

### 16.1. Chính sách Service Worker

- Cache public static assets hoặc public documents được phê duyệt.
- **Không** đưa routes `/api/me`, protected reports, token/session exchange vào offline cache chung.
- Nếu cần offline personal data thật sự, có threat model, encryption/key handling và logout purge riêng; đó là sản phẩm khác với HTTP caching thông thường.
- Khi logout/account switch, xóa namespace phù hợp và không cho response A được dùng ở session B.
- Kiểm tra các đường cache `stale-while-revalidate`/`cache-first` trong Service Worker, không áp mặc định cho endpoint private.

### 16.2. localStorage và IndexedDB

`no-store` không xóa dữ liệu từng được lưu trong `localStorage`, `sessionStorage` hoặc IndexedDB. Nếu app đã lưu PII ở những nơi này, phải thiết kế vòng đời riêng, kiểm soát XSS và quyền truy cập trong browser. Không dùng `HttpOnly` cookie để suy rằng mọi bản sao PII trong JavaScript storage an toàn.

### 16.3. Browser back/forward và bộ nhớ giao diện

Browser có thể giữ trạng thái trang trong bộ nhớ hoặc các cơ chế navigation khác; chi tiết phụ thuộc browser và policy. Không hứa `no-store` luôn xóa ngay mọi nội dung mà người dùng từng thấy. Khi logout/account switch, frontend nên làm sạch state, điều hướng và yêu cầu auth lại đối với protected routes.

## 17. Cache HTTP khác @Cacheable, Caffeine và Redis thế nào?

~~~mermaid
flowchart LR
    Client["Browser HTTP cache"] --> Edge["CDN/shared cache"]
    Edge --> Controller["Spring MVC controller"]
    Controller --> Service["Use case + auth"]
    Service --> Caffeine["Caffeine L1"]
    Caffeine --> Redis["Redis L2"]
    Redis --> Source["DB"]
~~~

`Cache-Control: private, no-store` hướng tới **HTTP cache**, không tự cấm Spring `@Cacheable` lưu DTO ở Redis. Ngược lại, xóa Redis key không làm CDN hoặc browser tự xóa HTTP response đã cache.

### 17.1. Hai policy độc lập nhưng phải nhất quán

| Policy | Ở HTTP response | Ở server data cache |
| --- | --- | --- |
| Cache key | URL + HTTP `Vary` + provider rules | Tenant/user/projection/version/key factory |
| Ai được đọc | Origin/edge auth + HTTP reuse | Business auth trước khi dùng cached DTO |
| TTL | `Cache-Control`, validators | Caffeine expire, Redis EX/PX, hard deadline |
| Invalidation | Browser revalidation/CDN purge | Redis DEL/generation, Caffeine L1 fan-out |
| Nguồn dữ liệu | Có thể bypass origin nếu HTTP HIT | Có thể bypass DB nếu backend HIT |
| Lỗi | HTTP status, cached redirects/errors | Cache miss vs Redis timeout vs source error |

Một hệ có thể đặt `no-store` cho response cá nhân và **vẫn dùng cache ở backend**, miễn key, quyền, freshness, invalidation được thiết kế đúng. Đây thường là con đường tối ưu an toàn hơn cache shared toàn bộ JSON cá nhân ở CDN.

### 17.2. Đừng đặt @Cacheable lên authorization check bị bỏ qua

~~~java
@Cacheable(cacheNames = "studentProgress", key = "#courseId")
public ProgressDto getProgress(
        long tenantId, long userId, long courseId) {
    authorization.checkUser(tenantId, userId, courseId);
    return repository.loadProgress(tenantId, userId, courseId);
}
~~~

Sai vì key thiếu tenant/user và hit có thể bỏ qua method chứa `authorization.checkUser`. Thêm HTTP `no-store` **không sửa lỗi backend này**. Đặt authorization ở đường **luôn chạy**, thiết kế cache key đúng scope hoặc không cache decision nhạy cảm.

### 17.3. TTL tại L2 không tự giới hạn L1

Nếu Redis nạp version 42 lúc 09:00 với hard deadline 09:02, Caffeine L1 đọc từ Redis lúc 09:01:55 thì không được cấp thêm TTL 30 giây dẫn tới trả version 42 tới 09:02:25. Dùng metadata `loadedAt`/`hardExpiresAt`/sourceVersion để cap tuổi nguồn ở mọi tầng.

## 18. Logout, đổi tài khoản và thu hồi quyền

### 18.1. Logout không chỉ là xóa cookie

Một quy trình an toàn cần xét:

~~~text
Server:
  revoke/expire session hoặc token theo mô hình hệ thống
  invalidate security/permission-dependent caches theo policy
  trả response logout no-store và rotate/xóa cookie phù hợp

Client:
  xóa auth state và PII trong bộ nhớ ứng dụng
  không dùng cached /api/me của account A cho account B
  xử lý Service Worker/Cache Storage nếu đã lưu data

Edge:
  protected response luôn bypass shared cache
  không giữ representation user A theo URL chung
~~~

Xóa cookie ở client mà session phía server vẫn còn hiệu lực, hoặc ngược lại, là hai trạng thái khác nhau. Chọn theo threat model session/token.

### 18.2. Thu hồi enrollment/permission

Ví dụ student A mất quyền truy cập course 735:

~~~text
T0  A có quyền, đã load profile/course.
T1  Admin revoke permission, DB commit.
T2  Redis L2 và Caffeine L1 có bản decision cũ.
T3  A request lại protected route.
~~~

Nếu origin phụ thuộc cached "ALLOWED" chưa invalidated, `no-store` trên HTTP response **không ngăn origin tự trả sai**. Phải có bảo đảm authorization đủ mới hoặc event/generation/permission epoch để thu hồi trong security SLO.

### 18.3. Đổi quyền không được kéo dài vì stale HTTP fallback

Không cho CDN dùng `stale-if-error` trả protected response A chỉ vì origin gặp lỗi. Với security-sensitive request không thể xác minh quyền, chính sách có thể yêu cầu **fail closed** thay vì trả bản sao stale.

### 18.4. Thay đổi policy phải xử lý cache đã tồn tại

Hôm qua endpoint được cấu hình `public, max-age=300`, hôm nay sửa thành `private, no-store`. Header mới **không xóa ngay** mọi bản đang nằm ở CDN hoặc browser. Cần kế hoạch purge/invalidation, đổi URL/key/namespace khi phù hợp, kiểm thử propagation và xử lý user đã tải dữ liệu.

## 19. Status codes cũng có thể bị cache nhầm

Không chỉ response 200 mới tạo nguy cơ. HTTP caches có khả năng lưu một số response status theo quy tắc rõ hoặc heuristic, tùy status, headers và policy; phải xác định cho từng endpoint.

### 19.1. 401 Unauthorized

Nếu origin trả `401` kèm thông tin session hoặc WWW-Authenticate challenge, không muốn nó bị dùng nhầm cho user khác hay tiếp tục chặn user sau khi login. Với protected APIs nên dùng explicit:

~~~http
HTTP/1.1 401 Unauthorized
Cache-Control: private, no-store
~~~

### 19.2. 403 Forbidden

`403` có thể chỉ đúng với user A nhưng không đúng với B. Một shared cache trả 403 của A cho B có thể gây sai quyền và availability. Đừng cache shared 403 theo URL nếu quyền phụ thuộc user.

### 19.3. 404 Not Found

`404` có thể được cache theo HTTP heuristic trong một số điều kiện; một "not found" có thể là kết quả cố ý che giấu tài nguyên mà caller không đủ quyền. Không để response personalized/permission-dependent 404 thành public negative cache.

Ở backend, negative cache cũng phải phân biệt **confirmed not found** với **source timeout**, replica lag hoặc authorization-masked 404; có TTL/invalidation riêng.

### 19.4. 302/303/307/308 redirect

Redirect sau login/payment có thể chứa state hoặc signed URL. Không đánh giá cache policy chỉ từ body rỗng; `Location` có thể nhạy cảm. Một redirect sai cache có thể đưa user B đến tài nguyên A.

### 19.5. 304 Not Modified

Trả 304 chỉ sau xác thực/quyền và kiểm tra validator của representation đúng. Không để edge/route trả 304 cho user bị revoke chỉ vì ETag vẫn trùng.

## 20. GET, HEAD, POST và GraphQL

### 20.1. Không coi POST là miễn mọi vấn đề

HTTP caching thường tập trung vào `GET`/`HEAD`; một số response POST có thể cache theo semantics và header phù hợp, nhưng ứng dụng không được suy “POST không bao giờ có cache”. Custom CDN/app-layer có thể cache theo rule riêng.

### 20.2. GraphQL GET

GraphQL GET dễ tạo nhiều biến thể query/variables; nếu trả dữ liệu personal theo authorization, vẫn phải phát `private, no-store`, không dùng rule “cache all GET /graphql”. Query/variables, tenant và role ảnh hưởng result.

### 20.3. GraphQL POST

GraphQL POST response thường không được HTTP caches dùng như GET mặc định trong hầu hết kiến trúc, nhưng backend query cache hoặc custom CDN function vẫn có thể lưu theo query hash. Phải quản lý identity/permission scope và không cache shared result cá nhân theo operation name chung.

### 20.4. Binary downloads và range requests

PDF hóa đơn, transcript, chứng chỉ, file hồ sơ phải được kiểm tra quyền trước khi phục vụ. HTTP `Range`/`206 Partial Content` cũng có cache semantics riêng; không chỉ thêm no-store cho `200` rồi bỏ quên `206`. Với signed URLs, phải có thời hạn, phạm vi và cơ chế revoke phù hợp; không coi URL khó đoán là authorization vĩnh viễn.

## 21. Tối ưu tốc độ mà không chia sẻ response cá nhân

Khi tắt shared caching cho `/api/me`, latency có thể cao hơn. Nhưng có nhiều cách giảm tải không đánh đổi ranh giới bảo mật:

- **Caffeine L1/Redis L2 ở origin:** cache DTO đúng scope, authorization vẫn được kiểm tra.
- **Tách phần public và private:** cache catalog/ảnh/video public tại CDN, lấy progress/permission qua API no-store.
- **Projection nhỏ:** đừng gửi toàn bộ thông tin user khi UI chỉ cần tên hiển thị.
- **Batch request có kiểm soát:** tránh N+1 network/database calls.
- **Conditional private cache:** chỉ khi business cho phép lưu trong browser và kiểm tra quyền trên 304.
- **Precompute aggregate per-user** ở backend với version/TTL đúng, không dùng key chung.
- **HTTP compression:** giảm bytes chuyển trên wire mà không yêu cầu shared cache protected response.
- **Single-flight/bulkhead:** bảo vệ DB khi nhiều request đồng thời miss Redis.

### 21.1. Ví dụ phân tách API

~~~text
GET /api/public/courses/735
  -> Public metadata giống nhau cho mọi người.
  -> Có thể public cache với TTL thích hợp.

GET /api/me/courses/735/progress
  -> Tiến độ và quyền riêng của người học.
  -> private, no-store, kiểm tra auth mọi lần.
~~~

Một page có thể ghép hai response ở frontend; không cần biến toàn bộ page thành personalized public cache.

### 21.2. Đừng nhầm “hit ratio cao” với “an toàn”

Một CDN hit ratio 98% trên `/api/me` là tín hiệu **phải kiểm tra ngay** nếu endpoint vốn được thiết kế no-store. Hiệu quả cache chỉ có ý nghĩa sau khi policy bảo mật đã được chứng minh.

## 22. Observability và audit ranh giới cache

Những metric hữu ích:

| Metric logic | Câu hỏi | Lưu ý |
| --- | --- | --- |
| `http_cache_policy_total` | Response nào có public/private/no-store? | Group theo route template |
| `http_cache_missing_no_store_total` | Route cá nhân nào thiếu policy? | Alert |
| `edge_cache_response_total` | HIT/MISS/BYPASS theo route? | Protected routes phải bypass |
| `http_304_total` | 304 xảy ra ở endpoint nào? | Check auth trước validator |
| `http_response_bytes` | Public/private payload sizes | Không ghi body |
| `api_request_duration_seconds` | p50/p95/p99? | So với policy |
| `authz_denied_total` | Quyền bị từ chối? | Không chứa userID label |
| `authz_cache_stale_total` | Có trả quyền cũ? | Security SLO |
| `redis_cache_hit_total` | Backend cache có giúp giảm DB? | Scope per cache name |
| `db_query_total` | Số truy vấn nguồn sau khi bỏ edge caching? | Bulkhead/source budget |
| `cache_invalidation_lag_seconds` | Commit → revoke hết hiệu lực | Theo business rule |
| `http_cache_leak_test_failure_total` | Synthetic test cross-user sai? | Incident signal |

Tên metric là **minh họa**; Spring Security, CDN, Redis và Micrometer không mặc định cung cấp toàn bộ. Dùng route template, tier, outcome, cache policy và status; **không dùng full URL có token, cookie, Authorization, userID, signed URL trong metric label**.

### 22.1. Quan sát headers thực tế

Khi debug, thu:

~~~text
status
Cache-Control, Vary, ETag (nếu an toàn), Age
CDN Cache-Status / X-Cache (nếu provider có)
route template, authenticated/anonymous cohort
source of response: origin/edge/browser (khi quan sát được)
~~~

Header `Age` hoặc `Cache-Status` có thể giúp xác định response từ shared cache, nhưng tên header cụ thể phụ thuộc provider; **không có một tên header bắt buộc chung cho mọi CDN**. Không dựa vào absence của một header để kết luận chắc chắn không có cache.

### 22.2. Không log credential để chứng minh cache key

Ghi full Authorization/Cookie có thể lộ token; hạn chế/loại bỏ từ access logs, traces và debug. Với test phân biệt user, dùng ID giả/opaque mã hóa tại hệ test, không đưa token vào ticket hoặc screenshot.

## 23. Kiểm thử thủ công bằng curl trong môi trường được phép

### 23.1. Kiểm tra header với phiên thử nghiệm

~~~bash
curl -i \
  -H 'Authorization: Bearer TEST_TOKEN_A' \
  'https://test.example/api/me/dashboard'
~~~

`TEST_TOKEN_A` là token **giả trong ví dụ**. Khi chạy thật, dùng credential test ngắn hạn, tránh ghi token vào history/process logs/CI output. Có thể dùng cơ chế secret injection phù hợp thay vì hardcode.

Kỳ vọng endpoint nhạy cảm:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
~~~

### 23.2. So hai người dùng trên cùng URL

~~~text
1. Tạo test user A và B có dashboard khác nhau.
2. Gửi GET /api/me/dashboard với credential A qua CDN test.
3. Gửi GET cùng URL với credential B qua cùng CDN/POP nếu có thể.
4. Kiểm tra B không bao giờ nhận body/headers của A.
5. Kiểm tra response private có no-store và CDN không ghi HIT protected.
6. Lặp với cookie session thay cho Bearer token.
~~~

Một phép thử duy nhất không chứng minh absence của bug trong mọi POP/rule; nên dùng **synthetic regression tests** và kiểm tra config triển khai.

### 23.3. Test conditional request

~~~bash
curl -i \
  -H 'If-None-Match: "example-opaque-v42"' \
  -H 'Authorization: Bearer TEST_TOKEN_A' \
  'https://test.example/api/me/preferences'
~~~

Chỉ dùng với endpoint **đã chủ động chọn** `private,no-cache` và trả ETag theo representation đúng. Nếu user A bị revoke, không được trả `304` chỉ vì validator trùng; phải nhận 401/403 theo policy. Nếu endpoint `no-store`, đừng kỳ vọng một lợi ích HTTP cache từ 304.

### 23.4. Test logout/account switch

~~~text
GET /api/me với account A -> lấy A.
Logout A và xác nhận session/token A không còn hợp lệ.
Login B trong cùng browser profile.
GET /api/me -> chỉ lấy B, không trả cached A.
Back/forward/reload/offline -> không lộ nội dung A trái policy.
Service Worker nếu có -> không có account-A response dùng lại cho B.
~~~

Phép thử browser cần bao gồm browser HTTP cache, frontend state và Service Worker, không chỉ curl.

## 24. Spring integration tests và security headers

Ví dụ MockMvc ở mức ứng dụng:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PersonalHttpCacheHeadersTest {

    @Autowired
    MockMvc mvc;

    @Test
    void personalDashboardMustNotBeStored() throws Exception {
        mvc.perform(get("/api/me/dashboard")
                .with(user("test-alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("private")));
    }
}
~~~

Ví dụ giả định đã cấu hình Spring Security Test, JUnit 5, Hamcrest/MockMvc và fixture `DashboardDto`. Cần import phù hợp, mock/stub service phụ thuộc và dùng tài khoản test không chứa PII thật. Với `@WithMockUser`/`user(...)`, phải nhớ test principal giả chưa tự chứng minh luồng xác thực token/cookie gateway ngoài production; cần thêm end-to-end tests.

### 24.1. Test controller 200 không đủ

Một phần lỗi phát sinh **trước khi vào controller**. Test thêm:

~~~text
GET /api/me không auth        -> 401 hoặc redirect phù hợp, no-store
GET /api/tenants/17 private
    với user thuộc tenant 18  -> 403 hoặc masked 404, no-store
GET /api/me với auth expired  -> 401, no-store
GET /api/me nếu service lỗi   -> error response không lộ PII/cache
GET /api/me/attachment Range  -> 206 nếu hợp lệ, no-store
HEAD /api/me                 -> policy không bị bỏ quên
~~~

### 24.2. Test tại edge

MockMvc chỉ nhìn một phần server. CDN có thể thêm/xóa `Cache-Control` hoặc cache theo rule khác. Phải chạy **integration test qua edge/reverse proxy** trên môi trường được phép với cùng URL, hai user, nhiều lần request, sau logout/revoke; xác nhận không có cross-user body/header leak.

### 24.3. Test backend cache độc lập

Nếu controller no-store nhưng service dùng Redis/Caffeine, cần test các tầng:

- Cache key gồm tenant/user/projection/sourceVersion theo contract.
- Authorization chạy **trước mọi backend cache hit**.
- Redis L2 stale bị invalidate khi quyền thay đổi.
- Caffeine L1 không kéo dài tuổi nguồn khi nạp từ L2.
- Redis timeout không biến thành NOT_FOUND hoặc trả data stale trái policy.

## 25. Ma trận kiểm thử bảo mật và tính đúng đắn

| Tình huống | Dàn dựng | Kết quả mong đợi |
| --- | --- | --- |
| Cookie-authenticated personal 200 | User A có session | `private,no-store`, edge bypass |
| Bearer-authenticated personal 200 | Token A | `private,no-store` |
| Cross-user same URL | A rồi B gọi `/api/me` | B không nhận A |
| Cross-tenant URL | A tenant17, B tenant18 | Không leak dữ liệu/permission |
| Authorization removed by gateway | Gateway chuyển identity | Edge vẫn bypass protected response |
| CDN override rule | Bật tạm cache-all trên test | Regression phát hiện và chặn rollout |
| Set-Cookie without no-store | Misconfigured controller | Test thất bại, không tin cookie chống cache |
| Vary: Cookie only | Response personal, thiếu private | Test thất bại |
| no-cache vs no-store | Private preference vs dashboard | Khác biệt được hiểu/test |
| public response with auth | Response public thật | Không có PII/Set-Cookie/user headers |
| ETag cross-user | Same URL, A/B khác body | Validator không lẫn scope |
| ETag after revoke | A có ETag cũ, quyền bị thu hồi | 401/403, không 304 |
| Last-Modified after revoke | Timestamp body không đổi | Không bỏ auth để trả 304 |
| 401/403/404 | Auth lỗi/đổi quyền | Policy no-store trên errors |
| Redirect after login | Location chứa state | Không shared cached |
| Signed PDF | Download personal/report | no-store cho 200/206 |
| Service Worker | Offline route cache-first | Không lưu/reuse personal response |
| Browser account switch | Logout A, login B | Không hiện A |
| Old public cache deployment | Đổi public → private | Có purge/migration và kiểm chứng |
| Spring @Cacheable hit | Key backend có value | Authorization vẫn chạy |
| Redis key tenant collision | Hai tenant cùng courseId | Không trả nhầm value |
| Replica lag | Primary v43, replica v42 | Không phục vụ stale trái minVersion |
| Cache stampede | 100 concurrent misses | Source protected bằng single-flight/bulkhead |
| Redis outage | L2 unavailable | Fallback có limit hoặc fail đúng policy |
| Multiple POPs | A/B qua nhiều edge locations | Không xuất hiện cross-user HIT |
| Status 304 headers | Browser revalidate | Cache-Control/Vary và auth đúng |

### 25.1. Phép thử lỗi thường bị bỏ sót

~~~text
1. User A xem progress v41, browser có một ETag.
2. Admin revoke quyền xem course 735 của A.
3. A gửi GET + If-None-Match với ETag cũ.
4. Origin hoặc edge không được trả 304 dựa vào ETag trước khi xác minh ACL.
5. Nếu 403, response cũng phải no-store.
6. Redis/Caffeine permission cache không được phục vụ stale vượt SLO.
~~~

Thử nghiệm này kiểm tra **HTTP validators, authorization và server-side cache** cùng lúc. Một test header-only sẽ không bắt được lỗi skip authorization trên cache hit.

## 26. Bài tập tình huống: dashboard của người học bị cache ở CDN

Một nền tảng học dùng:

- Spring Boot API, Spring Security session cookie và Bearer token cho mobile.
- Caffeine L1 trên 8 JVM, Redis L2 dùng chung.
- CDN đứng trước API; cấu hình mới có rule **cache mọi GET 120 giây**.
- `/api/public/courses/735` trả metadata công khai cho mọi người.
- `/api/me/dashboard` trả thông tin cá nhân, enrollment, trạng thái thanh toán.
- `/api/tenants/{tenantId}/reports` trả báo cáo chỉ người có quyền trong tenant mới xem được.
- Controller `/api/me/dashboard` trả `Cache-Control: public, max-age=120`.
- Cache key CDN chỉ là host + path; cookie và Authorization không được đưa vào key.
- Service Worker cache-first mọi request GET cho mục tiêu offline.
- Một số endpoint dùng ETag, nhưng code so `If-None-Match` trước khi kiểm tra permission.

Một synthetic test ghi nhận: user B gọi `/api/me/dashboard` ngay sau user A và nhìn thấy thông tin A. Nhóm đề xuất chỉ sửa một dòng thành `Vary: Cookie` và giảm `max-age=10`.

**Câu hỏi:**

1. Xác định ít nhất **năm** nguyên nhân/rủi ro độc lập tạo sự cố.
2. Vì sao `Vary: Cookie` với max-age 10 giây không giải quyết đúng vấn đề?
3. Header nào nên áp dụng cho dashboard và protected tenant reports?
4. Endpoint public course nên có policy khác dashboard thế nào?
5. Request dùng Bearer Authorization có luôn miễn shared caching không? Khi nào `public`/`s-maxage`/`must-revalidate` làm thay đổi điều kiện đó?
6. `no-cache` có giống `no-store` không? Có thể dùng `private,no-cache` ở đâu?
7. Tại sao ETag của user A không được dùng để trả 304 cho request đã bị revoke?
8. Khi logout A rồi login B cùng browser, cần xét những lớp cache/state nào?
9. Nếu HTTP response không cache nhưng Redis L2 vẫn lưu DTO user, cần điều kiện gì để an toàn?
10. Nếu tắt edge caching protected API làm DB QPS tăng mạnh, cần tối ưu gì thay vì bật lại public cache?
11. Kế hoạch xử lý **các response cá nhân đã cache trước khi sửa header** là gì?
12. Đề xuất tám metric và ít nhất tám ca test để ngăn tái diễn.

### 26.1. Gợi ý lời giải

**1.** Cache-all GET tại edge, public header trên personal response, CDN key chỉ path, auth bằng Cookie không tự kích hoạt shared-cache Authorization rule, Service Worker cache-first, ETag check trước auth, không có phân vùng/thu hồi theo user/tenant; có thể còn backend cache key sai.

**2.** `Vary: Cookie` chỉ phân biệt header khi cache tuân thủ; không cấm shared storage, không bảo đảm authorization/revocation, tạo high cardinality và không sửa response đã lưu sai. TTL 10 giây vẫn đủ thời gian rò rỉ.

**3.** `Cache-Control: private, no-store` là mặc định an toàn; đồng thời cấu hình edge bypass và auth trước body/validator.

**4.** Nếu public metadata **thật sự giống nhau** và không có user headers, có thể `public, max-age=60, s-maxage=120` với `Vary` đúng cho locale/encoding; response personal không được nhận cùng rule.

**5.** Không luôn. Shared cache có hạn chế đặc biệt khi request có Authorization, nhưng các response directives như `public`, `s-maxage`, `must-revalidate` có thể cho phép reuse trong điều kiện HTTP semantics. Không dùng chúng để bảo vệ dữ liệu cá nhân; với cookie, không có cùng ràng buộc mặc định.

**6.** `no-cache` cho phép lưu nhưng yêu cầu revalidation trước reuse; `no-store` cấm lưu trong HTTP cache tuân thủ. `private,no-cache` chỉ phù hợp cho preference ít nhạy cảm nếu business cho phép browser giữ body và server reauthorize khi 304.

**7.** ETag xác nhận representation chưa đổi, **không xác nhận user còn quyền**. Đầu tiên authenticate/authorize, sau đó mới xem validator; khi quyền bị revoke, trả 401/403 no-store.

**8.** Browser HTTP cache, frontend memory state, Service Worker Cache Storage, IndexedDB/localStorage nếu app lưu, server session/token, CDN/reverse proxy và backend Caffeine/Redis permission cache.

**9.** Key phải cô lập tenant/user/projection; authorization phải chạy ngay cả trên cache hit; TTL/sourceVersion/hard deadline và invalidation/fencing phải đáp ứng security freshness SLO. HTTP no-store không tự bảo vệ Redis.

**10.** Cache public assets/catalog riêng; tối ưu Caffeine/Redis backend có scope, precompute, projection nhỏ, nén response và nguồn; single-flight, bulkhead/connection pool để chặn miss storm.

**11.** Dừng cache rule ngay, purge theo provider/route/surrogate keys có thẩm quyền, đánh giá POP/TTL/độ trễ xóa, đổi URL/namespace nếu cần, điều tra scope/impact và xử lý incident bảo mật theo quy định. Header mới không tự xóa bản cũ.

**12.** Metric: edge HIT/BYPASS theo route, cache policy present, 304 rates, authz denies, synthetic cross-user failures, API p99, Redis hit, DB QPS, invalidation lag, stale permission. Tests: cookie A/B, Bearer A/B, tenant A/B, old CDN entry, 401/403/404, 304 revoke, Service Worker offline, logout/login, 206 download, CDN cache-all regression và backend key collision.

## 27. Checklist trước khi cache response có xác thực

~~~text
Response có dữ liệu cá nhân, tenant-only, permission-dependent không?
Đã phân biệt private browser cache và shared proxy/CDN cache chưa?
Endpoint nhạy cảm có Cache-Control: private, no-store chưa?
Có nhầm no-cache với no-store không?
Có vô tình gửi public/s-maxage/must-revalidate trên protected data không?
Có biết Authorization request có ngoại lệ shared caching theo directive không?
Có nhớ cookie-authenticated request không tự bị chặn shared caching như Authorization không?
Có coi Set-Cookie là cách cấm cache không đúng không?
Vary có được dùng để phân biệt public variants thay vì làm ACL không?
CDN custom key có thể gộp hai user/tenant trên một URL không?
Proxy có rule cache-all GET override origin no-store không?
Gateway có xóa/đổi Authorization header trước cache layer không?
Auth và permission có chạy trước khi trả response/cache hit không?
If-None-Match/If-Modified-Since có được xử lý SAU authorization không?
ETag có gắn đúng representation và không chứa raw PII/token không?
304 có Cache-Control/Vary phù hợp và không xảy ra sau revoke không?
Response lỗi 401/403/404 và redirect có explicit policy không?
206 partial download và signed URLs có policy bảo mật không?
Service Worker có vô tình cache-first protected API không?
LocalStorage/IndexedDB có lưu PII ngoài HTTP cache không?
Logout/account switch có làm sạch session, app state và storage phù hợp không?
Header mới có xử lý bản public cache cũ đã tồn tại không?
Redis/Caffeine backend cache có key theo tenant/user/projection không?
Authorization có thể bị @Cacheable bypass khi hit không?
L1/L2 có sourceVersion/permission epoch/hard deadline không?
Invalidation sau DB commit có fan-out tới các JVM và edge nếu cần không?
Replica lag có thể kéo dài stale permission qua cache không?
Fallback Redis/source lỗi có trả stale protected data trái policy không?
Tách public catalog/assets khỏi private dashboard API chưa?
CDN bypass protected paths có được test qua edge thật không?
Có synthetic tests hai user trên một URL, cookie và Bearer không?
Có test 304 sau permission revoke, 401/403/404, logout/account switch không?
Metrics có edge HIT/BYPASS, cache policy, API p99, authz, DB QPS không?
Logs/traces có loại bỏ Cookie, Authorization, signed URLs, user PII không?
Kế hoạch rollout có canary, rollback, purge, owner và security review chưa?
~~~

**Ghi nhớ:** Khi HTTP response chứa thông tin cá nhân hoặc phụ thuộc quyền, ưu tiên **`Cache-Control: private, no-store`** và **bypass shared CDN/proxy caching**. `private` giới hạn nơi được lưu, `no-store` yêu cầu cache không lưu, còn `no-cache` **cho phép lưu nhưng buộc revalidate**. `Authorization`, `Cookie`, `Set-Cookie` và `Vary` không thay thế bảo đảm authorization; `ETag`/`304` chỉ có ý nghĩa sau khi xác thực và kiểm tra quyền. Vẫn có thể giảm độ trễ bằng Caffeine/Redis backend cache **đúng scope, version/TTL/invalidation và chống stampede**, trong khi response protected không bị lưu ở shared HTTP cache. Chính sách an toàn phải được kiểm thử **xuyên browser, Service Worker, CDN, Spring Security và cache backend**, không chỉ qua một header trong controller.
