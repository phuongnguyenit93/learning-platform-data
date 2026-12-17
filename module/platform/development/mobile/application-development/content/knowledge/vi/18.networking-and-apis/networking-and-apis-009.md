# Cache HTTP và lựa chọn chính sách làm mới

> **Chương:** API và kết nối mạng  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **HTTP cache**, cache trong bộ nhớ, database local và hàng đợi đồng bộ offline; xác định tầng nào là nguồn dữ liệu tin cậy cho từng chức năng.
2. Giải thích các khái niệm **fresh/stale**, thời gian sống, cache key, cache hit/miss, validation và cache invalidation.
3. Đọc và thiết kế header **Cache-Control**, **Date**, **Age**, **Expires**, **ETag**, **Last-Modified**, **Vary**, **If-None-Match**, **If-Modified-Since** và phản hồi **304 Not Modified**.
4. Phân biệt chính xác **no-store**, **no-cache**, **max-age**, **must-revalidate**, **public/private**, **stale-while-revalidate** và **stale-if-error** theo mục tiêu bảo mật và UX.
5. Lựa chọn chính sách **cache-first**, **network-first**, **cache-and-refresh**, **network-only**, **offline-only** và **stale-if-error** theo loại dữ liệu, tác động nghiệp vụ và trạng thái mạng.
6. Dùng **OkHttp Cache** trên Android và **URLCache/URLSession** trên iOS; phân biệt những gì HTTP client tự làm với logic ứng dụng phải viết thêm.
7. Thiết kế đọc ngoại tuyến qua repository/Room hoặc storage iOS, xử lý cập nhật bất đồng bộ và không dùng HTTP cache thay hàng đợi ghi dữ liệu.
8. Kiểm thử hit/miss, revalidation 304, timeout, thay tài khoản, thay locale, dữ liệu nhạy cảm và chuyển từ offline sang online bằng ma trận rõ kết quả mong đợi.

## 1. Bài toán: cùng một app có dữ liệu cần làm mới rất khác nhau

Một ứng dụng bảo trì trên Android và iOS phục vụ nhân viên hiện trường. Màn hình có ba loại thông tin:

- **Danh mục loại thiết bị**: hàng trăm tên và mã phân loại dùng chung, thường ít thay đổi.
- **Danh sách phiếu bảo trì theo tài khoản**: có trạng thái, phân công và quyền xem khác nhau; có thể thay đổi liên tục.
- **Chi tiết phiếu đang sửa**: ghi chú, hình ảnh và trạng thái đã lưu trên máy hay đã đồng bộ lên server.

Nếu mỗi lần mở màn hình đều tải lại toàn bộ danh mục, ứng dụng lãng phí dữ liệu và chậm khi mạng yếu. Nhưng nếu luôn hiển thị phiếu đã cache từ hôm qua với nhãn “Mới nhất”, người dùng có thể đưa ra quyết định sai.

**Vấn đề không phải “bật cache hay tắt cache” mà là chọn chính sách làm mới theo từng nguồn dữ liệu và tác vụ.**

Một thiết kế có thể áp dụng:

| Dữ liệu | Mục tiêu chính | Cách tiếp cận gợi ý |
|---|---|---|
| Danh mục thiết bị dùng chung | Mở nhanh, giảm mạng | HTTP caching có TTL, conditional GET |
| Ảnh/tệp tĩnh có URL theo phiên bản | Tái sử dụng lâu | Cache dài hạn nếu URL đổi khi nội dung đổi |
| Danh sách phiếu riêng người dùng | Quyền riêng tư và khả năng offline | Repository + local database; kiểm soát refresh riêng |
| Chi tiết phiếu đang mở | Vừa hiển thị nhanh vừa phát hiện bản mới | Hiển thị local, revalidate/update theo phiên bản |
| Trạng thái xác nhận đồng bộ | Tính đúng đắn nghiệp vụ | Dựa vào kết quả server đáng tin cậy, không suy từ cache |
| Token, OTP, thông tin nhạy cảm | Giảm nguy cơ lưu ngoài ý muốn | Không lưu bằng HTTP cache thông thường |

**Giả định tình huống:** các mã phiếu EQ-042, ID và thời gian ở phần thực hành chỉ là dữ liệu học tập; không mặc định là hợp đồng của một backend thật.

## 2. HTTP cache là gì? Không giống database local

**HTTP cache** lưu phản hồi HTTP có thể sử dụng lại và tuân theo những quy tắc cache của giao thức. Nó thường gắn với URL, phương thức request, các header dùng làm biến thể và các chỉ thị freshness.

HTTP cache có thể nằm ở:

- Client trên thiết bị (ví dụ cache của HTTP stack hoặc session).
- Browser/WebView theo chính sách riêng.
- CDN hoặc reverse proxy ở giữa.
- Một proxy chia sẻ ở mạng doanh nghiệp, tùy kiến trúc.

Không phải tất cả tầng đều có cùng quyền lưu một phản hồi. Ví dụ **private** có ý nghĩa khác giữa client private cache và shared cache.

### Ba tầng dữ liệu ở ứng dụng di động

| Tầng | Lưu cái gì? | Quy tắc làm mới | Có sống qua process death? |
|---|---|---|---|
| **UI memory state** | State màn hình, dữ liệu đang hiển thị | Theo ViewModel/State/Task | Không được bảo đảm |
| **HTTP response cache** | Bản phản hồi HTTP phù hợp giao thức | Cache headers + request policy + HTTP client | Tùy cấu hình disk/memory cache; có thể bị eviction |
| **Application local store** | Entity nghiệp vụ, bản nháp, hàng đợi thao tác | Repository/sync policy do app thiết kế | Có, nếu đã commit vào storage bền vững |

**HTTP cache không phải cơ sở dữ liệu offline đáng tin cậy.** Entry có thể bị evict khi thiếu dung lượng hoặc khi policy thay đổi. HTTP cache cũng không tự giữ hàng đợi thao tác POST/PATCH chưa gửi, xử lý conflict, quản lý quyền hoặc giao dịch Room.

Ngược lại, local database **không tự thực hiện HTTP revalidation**. Nếu lưu JSON/API response vào Room, ứng dụng phải thiết kế khi nào fetch, làm sao biết bản mới, hợp nhất update và bảo vệ trạng thái local.

## 3. Hình dung một lần đọc dữ liệu từ cache

~~~mermaid
flowchart TD
    A["UI yêu cầu dữ liệu"] --> B["Repository / HTTP client"]
    B --> C{"Có entry phù hợp cache key?"}
    C -->|"Không"| D["Gửi request qua mạng"]
    C -->|"Có"| E{"Entry fresh theo policy?"}
    E -->|"Có"| F["Dùng phản hồi cache"]
    E -->|"Stale"| G{"Có validator & cho revalidate?"}
    G -->|"Có"| H["Conditional request"]
    G -->|"Không"| D
    H --> I{"Server trả gì?"}
    I -->|"304 Not Modified"| J["Cập nhật metadata, dùng body đã lưu"]
    I -->|"200 phiên bản mới"| K["Thay response và metadata"]
    D --> L{"Network thành công?"}
    L -->|"Có"| K
    L -->|"Không"| M["Lỗi hoặc fallback stale nếu policy cho phép"]
    F --> N["Render"]
    J --> N
    K --> N
    M --> N
~~~

Đây là **sơ đồ ý tưởng**. HTTP client cụ thể có thể không hỗ trợ mọi chỉ thị mở rộng, hoặc ứng dụng có thể đặt repository lên trên để dùng database local. Một phản hồi có thể **cacheable nhưng không fresh**; khi stale, client không được tự dùng lại trong mọi điều kiện.

### Từ vựng

- **Cache hit:** entry có sẵn và có thể đáp ứng request theo policy.
- **Cache miss:** không có entry phù hợp hoặc entry không thể dùng.
- **Fresh:** entry còn trong thời hạn freshness.
- **Stale:** entry đã vượt thời hạn freshness.
- **Revalidation:** hỏi server xem representation cũ còn phù hợp không.
- **Invalidation:** làm entry không còn được tin dùng như trước, ví dụ sau thay đổi dữ liệu.
- **Cache eviction:** entry bị loại để giải phóng chỗ hoặc do quy tắc client; không tương đương dữ liệu nghiệp vụ bị xóa trên server.

Không dùng chữ “cache hit” làm bằng chứng rằng dữ liệu chắc chắn là **mới nhất thế giới**. Nó chỉ đúng theo tuổi và policy đã đặt.

## 4. Một HTTP response được cache dựa vào điều gì?

Với một cache tuân theo HTTP, cần xét **phương thức**, **status code**, **header**, **request có Authorization không**, **Vary**, khả năng storage và chính sách của client.

Các phản hồi GET thành công là trường hợp phổ biến, nhưng **không phải chỉ GET mới có thể cache theo giao thức**; một số phương thức/status có quy tắc riêng. Tuy nhiên, trong ứng dụng nghiệp vụ mobile, không nên dựa vào HTTP cache để biến các thao tác ghi POST/PATCH/DELETE thành offline queue.

### Phản hồi danh mục ví dụ

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "equipment-catalog-v12"
Date: Tue, 15 Dec 2026 03:00:00 GMT
Vary: Accept-Language

{"items":[{"code":"EQ","name":"Thiết bị"}]}
~~~

Ý nghĩa:

1. Bản danh mục có thể được tái sử dụng trong khoảng freshness phù hợp.
2. **max-age=300** tính bằng giây, ở đây là 5 phút.
3. **ETag** định danh phiên bản representation để revalidation.
4. **Vary: Accept-Language** báo cache phải phân biệt biến thể theo request header ngôn ngữ.
5. **public** cho phép shared cache lưu trong các điều kiện giao thức; chỉ dùng nếu dữ liệu thực sự phù hợp để cache chia sẻ.

**Không copy header public vào API chứa dữ liệu riêng của người dùng.**

### Dữ liệu không nên cache qua HTTP chung

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accessToken":"..."}
~~~

Ở đây **no-store** yêu cầu cache không lưu phản hồi này theo chính sách HTTP. Nó **không tự làm dữ liệu biến mất khỏi logging, analytics, memory của ứng dụng, crash dumps hoặc local storage do app tự viết**. Bảo mật cần bao gồm cả tầng ứng dụng.

## 5. Các chỉ thị Cache-Control quan trọng

| Chỉ thị trên response | Ý nghĩa cốt lõi | Bẫy thường gặp |
|---|---|---|
| **max-age=N** | Freshness lifetime tối đa N giây | Không phải lịch refresh nền tự động |
| **s-maxage=N** | Freshness dành cho **shared cache**, ưu tiên hơn max-age/Expires ở shared cache | Không dùng để đặt TTL riêng cho client mobile thông thường |
| **private** | Shared cache không được lưu response; private cache có thể lưu khi các điều kiện khác cho phép | Không đồng nghĩa mã hóa file cache hoặc bảo vệ thông tin sau logout |
| **public** | Nêu rõ response có thể được shared cache lưu, theo quy tắc HTTP | Không áp dụng cho dữ liệu nhạy cảm từng tài khoản |
| **no-cache** | Có thể lưu, nhưng **phải validate với origin** trước khi sử dụng lại theo chỉ thị | Khác hẳn no-store |
| **no-store** | Cache không được lưu request/response thuộc phạm vi chỉ thị | Không xóa mọi bản sao ở app/database/log khác |
| **must-revalidate** | Khi đã stale, không dùng lại nếu chưa validate thành công, trừ quy định cụ thể khác | Không tự cho phép offline dùng stale tùy ý |
| **immutable** | Gợi ý representation không thay đổi trong thời hạn fresh | Chỉ hợp lý khi URL/versioning cam kết nội dung không đổi |
| **stale-while-revalidate=N** | Cho phép dùng stale trong cửa sổ N giây **đồng thời** thực hiện revalidation theo hỗ trợ của cache | Không phải mọi HTTP client hỗ trợ tự động |
| **stale-if-error=N** | Cho phép dùng stale trong khoảng quy định khi gặp lỗi phù hợp | Không phải quyền dùng cache mãi mãi |
| **no-transform** | Yêu cầu trung gian không thay đổi nội dung representation theo giao thức | Không phải một chiến lược TTL |
| **max-stale=N** trên request | Client chấp nhận response stale trong giới hạn N nếu không bị các chỉ thị khác cấm | Có thể bị must-revalidate/no-cache chặn |
| **min-fresh=N** trên request | Client muốn representation còn fresh ít nhất N giây | Không làm server tự tăng TTL |

**Bản chất của no-cache:** tên gây hiểu nhầm. Nó không cấm lưu response; nó yêu cầu revalidation trước khi reuse.

**Bản chất của no-store:** không dùng HTTP cache để lưu thông tin đó. Nếu app dùng Room để giữ một entity nhạy cảm theo hợp đồng offline, đó là **quyết định storage riêng**, không có nghĩa giao thức Cache-Control bị bỏ qua hoặc thay thế.

### Ví dụ ba policy rất khác nhau

~~~http
Cache-Control: max-age=600
~~~

Cho phép tái sử dụng response fresh trong khoảng 10 phút, theo tuổi cache thực tế.

~~~http
Cache-Control: private, no-cache
~~~

Private cache có thể lưu, nhưng cần revalidate trước khi reuse; shared cache không được lưu.

~~~http
Cache-Control: no-store
~~~

Không cho cache lưu response. Nếu ứng dụng cần offline, nên cân nhắc **lưu một mô hình dữ liệu được phép** trong kho local bảo vệ phù hợp, thay vì cố sửa no-store để ép cache HTTP.

## 6. Freshness: thời điểm nhận được không phải ngày dữ liệu được tạo

Một phản hồi có thể đang nằm trong cache nhưng không còn fresh.

Ví dụ server trả:

~~~http
Cache-Control: max-age=120
Age: 30
Date: Tue, 15 Dec 2026 03:00:00 GMT
~~~

Giả sử tại thời điểm cache nhận response, tuổi đã được xác định là **30 giây**; sau đó người dùng mở lại màn hình **70 giây** sau. Với mô hình đơn giản:

\[
\text{Current age} \approx 30 + 70 = 100\text{ s}
\]

\[
\text{Freshness còn lại} \approx 120 - 100 = 20\text{ s}
\]

Vậy bản này **còn fresh khoảng 20 giây**, không phải 120 giây tính lại từ mỗi lần đọc cache.

**Lưu ý:** thuật toán tuổi HTTP thực tế còn xét Date, Age, độ trễ truyền và thời điểm request/response, không chỉ phép cộng trên. Ví dụ trên cố tình đơn giản hóa để giải thích ý tưởng. Không nên tự xây một bộ tính tuổi từ Date.now nếu HTTP client đã có cache implementation chuẩn.

### max-age khác refresh schedule

**max-age=120** không có nghĩa cứ đúng 120 giây ứng dụng tự phát một request. Nó chỉ xác định khi nào response còn đủ fresh để cache sử dụng theo policy. Nếu không ai yêu cầu dữ liệu, có thể không có request mới.

### Expires và Date

~~~http
Date: Tue, 15 Dec 2026 03:00:00 GMT
Expires: Tue, 15 Dec 2026 03:05:00 GMT
~~~

Expires là thời điểm hết freshness tuyệt đối; **Cache-Control: max-age** thường được ưu tiên nếu cả hai xuất hiện theo quy tắc HTTP. Thay vì dựa vào đồng hồ thiết bị chính xác tuyệt đối, cache dùng cách tính tuổi có điều chỉnh.

### Heuristic freshness

Khi origin không nêu thời hạn fresh, một cache có thể áp dụng **heuristic expiration** cho các trường hợp giao thức cho phép. Vì vậy không nên mặc định “không có Cache-Control = chắc chắn không cache”; nếu API cần kiểm soát rõ, server phải gửi header thích hợp.

## 7. Conditional GET và 304 Not Modified

ETag/Last-Modified giúp client hỏi: **body đã lưu còn tương ứng với bản hiện tại không?**

### 7.1. Lần đọc đầu

~~~http
GET /v1/equipment-types HTTP/1.1
Host: api.example.test
Accept-Language: vi
~~~

Server:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
ETag: "catalog-v12"
Vary: Accept-Language
Content-Type: application/json

{"items":[{"code":"EQ","name":"Thiết bị"}]}
~~~

### 7.2. Khi stale, gửi validator

~~~http
GET /v1/equipment-types HTTP/1.1
Host: api.example.test
Accept-Language: vi
If-None-Match: "catalog-v12"
~~~

Nếu representation **không thay đổi**, server có thể trả:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=300
ETag: "catalog-v12"
Vary: Accept-Language
Date: Tue, 15 Dec 2026 03:10:00 GMT
~~~

Phản hồi **304 không chứa representation body mới**. HTTP cache dùng body đã lưu cùng metadata được cập nhật theo quy tắc giao thức để đáp ứng request.

Nếu nội dung **đổi**, server trả 200 với JSON mới và ETag mới:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
ETag: "catalog-v13"
Content-Type: application/json
Vary: Accept-Language

{"items":[{"code":"EQ","name":"Thiết bị cập nhật"}]}
~~~

### 7.3. Sơ đồ revalidation

~~~mermaid
sequenceDiagram
    participant UI as UI Android/iOS
    participant CACHE as HTTP cache
    participant API as API server
    UI->>CACHE: GET equipment-types
    CACHE-->>UI: 200 + body, đang fresh
    Note over CACHE: Hết thời gian freshness
    UI->>CACHE: GET equipment-types
    CACHE->>API: If-None-Match "catalog-v12"
    alt Representation không đổi
        API-->>CACHE: 304 Not Modified
        CACHE-->>UI: Body đã cache + metadata mới
    else Representation thay đổi
        API-->>CACHE: 200 + body v13 + ETag mới
        CACHE-->>UI: 200 + body v13
    end
~~~

Sơ đồ khái niệm mô tả **cache đúng giao thức**. Một HTTP stack có thể trả response tổng hợp tới ứng dụng với status 200 dù network subresponse là 304. Do đó **không viết logic UI chỉ chờ nhận status 304 rồi tự parse JSON từ body rỗng**.

## 8. ETag và Last-Modified: chọn validator phù hợp

| Validator | Header server | Header client khi kiểm tra | Điểm mạnh/hạn chế |
|---|---|---|---|
| **ETag** | ETag: "catalog-v12" | If-None-Match: "catalog-v12" | Xác định representation theo token do origin tạo |
| **Last-Modified** | Last-Modified: Tue, 15 Dec 2026 02:55:00 GMT | If-Modified-Since: Tue, 15 Dec 2026 02:55:00 GMT | Dựa vào thời gian, độ chính xác có hạn |
| **Không có validator** | Không có ETag/Last-Modified | Không gửi conditional validator phù hợp | Khi stale có thể cần full response |

**ETag không phải ID nghiệp vụ.** Nó định danh **representation** để validation/conditional requests; có thể khác nhau theo locale/encoding hoặc server versioning policy.

### ETag mạnh và yếu

~~~http
ETag: "catalog-v12"
~~~

Một ETag mạnh thích hợp cho so sánh representation theo tiêu chí mạnh do origin bảo đảm.

~~~http
ETag: W/"catalog-v12"
~~~

Tiền tố W/ là **weak validator**, thường biểu thị tương đương ngữ nghĩa theo tiêu chí server, không nhất thiết byte-for-byte giống nhau. Weak validator có thể dùng cho conditional GET với If-None-Match theo quy tắc HTTP, nhưng không được tự coi nó phù hợp mọi thao tác cần strong comparison, ví dụ một số tình huống range hoặc lost-update protection.

### Khi có cả hai validator

Theo điều kiện phù hợp, If-None-Match được ưu tiên so với If-Modified-Since khi cùng xuất hiện. Đừng tự viết một thuật toán lấy cả ETag và thời gian rồi bắt server phải trả 304 khi chỉ một điều kiện khớp.

### Không tự tạo ETag trên client

Client không nên hash JSON lấy được rồi dùng hash tự tạo làm If-None-Match, trừ khi server đã công bố chính token đó là ETag. Validator phải được hiểu thống nhất bởi origin.

## 9. Cache key và Vary: cùng URL có thể là nhiều representation

Giả sử:

~~~http
GET /v1/equipment-types
Accept-Language: vi
~~~

và:

~~~http
GET /v1/equipment-types
Accept-Language: en
~~~

có cùng URL nhưng nội dung nhãn khác nhau. Server cần phản ánh tính biến thể:

~~~http
Vary: Accept-Language
~~~

HTTP cache dùng thông tin Vary để quyết định response nào phù hợp với request hiện tại. Nếu server bỏ Vary nhưng vẫn trả nội dung tùy theo header, cache có nguy cơ trả sai ngôn ngữ.

### Các yếu tố thay đổi representation

- Đường dẫn và query parameters có nghĩa.
- Accept-Language hoặc Accept theo content negotiation.
- Một số header biểu diễn biến thể mà server thực sự dùng.
- Quyền/ngữ cảnh tài khoản khi API trả dữ liệu riêng.
- Version/feature flags theo người dùng nếu chúng làm nội dung khác nhau.

**Vary không thay thế kiểm soát quyền.** Không được nghĩ rằng chỉ cần đặt Vary: Authorization là đủ để lưu phiếu nhạy cảm trong shared cache. Mặc định phải bảo vệ response có Authorization theo các quy tắc cache và có policy riêng; với dữ liệu nhạy cảm, no-store thường đơn giản và an toàn hơn.

### Chuyển tài khoản là tình huống bắt buộc test

Nếu nhân viên A đăng xuất, nhân viên B đăng nhập cùng thiết bị:

- B không được thấy danh sách phiếu của A do HTTP cache.
- Cache/body local phải có chính sách phân tách hoặc xóa phù hợp quyền riêng tư.
- In-memory ViewModel/store của A phải được giải phóng.
- Các request đang chạy của A phải bị hủy hoặc vô hiệu kết quả.
- Local database theo tài khoản phải được cô lập theo thiết kế.

Một cache key tự xây chỉ dựa vào URL, bỏ account ID và request variant là **không an toàn** cho dữ liệu riêng từng người.

## 10. Bảo mật, tính riêng tư và HTTP cache

Cache trên thiết bị không nhất thiết là một vùng lưu trữ được mã hóa độc lập. Ứng dụng phải đánh giá:

1. **Dữ liệu có nhạy cảm không?** Token, OTP, thông tin tài khoản, ảnh khách hàng, vị trí chính xác.
2. **Có nhiều người dùng chung thiết bị không?**
3. **Cache có bị giữ sau logout không?**
4. **Hệ điều hành sao lưu dữ liệu cache như thế nào?**
5. **Thư viện HTTP có tách entry theo cookie/Authorization hay không?**
6. **Có CDN/proxy giữa client và origin không?**
7. **Có log/interceptor vô tình ghi response body nhạy cảm không?**

### Policy gợi ý

~~~http
Cache-Control: no-store
~~~

Thường phù hợp cho token/session và dữ liệu cần hạn chế lưu HTTP.

~~~http
Cache-Control: private, no-cache
~~~

Cho phép private cache lưu nhưng yêu cầu revalidation trước khi reuse; chỉ sử dụng nếu app đã có mô hình bảo vệ nội dung phù hợp. Nó không phải phương án tối ưu mặc định cho mọi dữ liệu nhạy cảm.

~~~http
Cache-Control: public, max-age=86400
~~~

Chỉ phù hợp khi dữ liệu **thật sự công khai**, có thể chia sẻ và độ trễ cập nhật 24 giờ là chấp nhận được.

**Không lưu access token trong query URL** để dễ cache; URL dễ bị ghi vào logs/analytics và trở thành một phần cache key. Dùng cơ chế authentication/secure storage chuẩn và không đưa bí mật vào response cache như một shortcut.

### Logout phải xử lý nhiều tầng

Xóa HTTP disk cache nếu cần chỉ là một bước. App cũng phải xử lý memory state, local database theo tài khoản, file đính kèm, ongoing requests và các key bảo mật. Không tuyên bố “đã xóa dữ liệu A” chỉ vì gọi evictAll trên một HTTP cache.

## 11. Chính sách làm mới: trả dữ liệu nào trước, gọi mạng lúc nào?

Các chính sách thường gặp ở tầng **repository/UI**:

| Chính sách | Hành vi khái quát | Ưu điểm | Rủi ro/điều kiện |
|---|---|---|---|
| **Cache-first** | Dùng cache đủ điều kiện trước, thiếu/stale thì fetch | Nhanh, ít mạng | Nếu tự cho phép stale quá lâu sẽ hiển thị dữ liệu cũ |
| **Network-first** | Thử network trước; fallback cache nếu policy cho phép | Ưu tiên bản mới | Mạng yếu làm chậm UI; fallback phải rõ độ cũ |
| **Cache-and-refresh** | Hiển thị bản local/cached ngay, fetch/revalidate sau | UX nhanh và cập nhật dần | Phải công bố trạng thái loading/stale và xử lý response đến muộn |
| **Stale-while-revalidate** | Dùng stale trong cửa sổ được cho phép đồng thời revalidate | Giảm latency, dữ liệu dần mới | Chỉ thị HTTP và UX app không tự đồng nhất; support khác nhau |
| **Stale-if-error** | Khi request lỗi, có thể dùng stale theo policy | Offline/error UX tốt hơn | Không được dùng stale trái must-revalidate/no-store |
| **Network-only** | Ưu tiên/ép request mạng, bỏ qua reuse cache theo policy | Dữ liệu kiểm tra tức thời | Không hoạt động offline |
| **Offline-only** | Chỉ đọc dữ liệu đã lưu tại nguồn offline | Không tiêu dữ liệu mạng | Không bảo đảm có bản mới hoặc entry tồn tại |

**Quan trọng:** cache-first/network-first/cache-and-refresh là thuật ngữ thiết kế **hành vi ứng dụng**. HTTP cache thực hiện một tập quy tắc giao thức riêng. Ví dụ client có thể dùng HTTP cache fresh tự động cho network request, trong khi repository vẫn phát dữ liệu Room trước rồi refresh; đó là hai tầng khác nhau.

### Câu hỏi ra quyết định

- Người dùng cần **bản mới nhất** hay cần mở nhanh?
- Nếu dữ liệu cũ 1 phút, 1 giờ, 1 ngày thì tác hại là gì?
- Dữ liệu có cá nhân hóa hoặc nhạy cảm không?
- App có cần hoạt động hoàn toàn offline không?
- Server có ETag/Last-Modified không?
- Có xử lý invalidation khi dữ liệu thay đổi bằng POST/PATCH không?
- Ai xác nhận thành công của thao tác ghi?
- Khi refresh thất bại, UI cần hiện lỗi, cảnh báo stale hay chặn thao tác?

Không chọn một policy duy nhất cho mọi endpoint chỉ vì dễ cấu hình HTTP client.
## 12. Chọn chính sách theo rủi ro và tác vụ

TTL và kiểu refresh phải phản ánh **mức độ cũ chấp nhận được**, không chỉ mục tiêu giảm số request.

| Tính năng | Chính sách gợi ý | Điều kiện/giới hạn |
|---|---|---|
| Danh mục thiết bị công khai | HTTP max-age + ETag | Cần đúng Vary cho locale, dữ liệu không cá nhân hóa |
| Ảnh/icon có URL chứa content hash | Cache dài, có thể immutable | File đổi thì URL/version cũng phải đổi |
| Danh sách phiếu riêng tài khoản | Room/database local và refresh theo nhu cầu | Cô lập người dùng, quyền và bộ lọc |
| Chi tiết phiếu trước khi sửa | Hiển thị bản local rồi revalidate | Khi ghi cần kiểm tra revision/ETag nghiệp vụ |
| Tồn kho, lịch phân công gần thời gian thực | Network-first hoặc yêu cầu kiểm tra trước hành động quan trọng | Dữ liệu cũ phải được đánh dấu chỉ tham khảo |
| Trạng thái đã đồng bộ | Chỉ dùng xác nhận server đáng tin cậy | Không suy ra từ HTTP cache hit |
| Token/OTP/thông tin rất nhạy cảm | no-store, secure storage phù hợp | Không log body hoặc giữ ngoài ý muốn |
| Bản nháp đang nhập | Repository/storage bền vững | Không dùng HTTP cache thay database |

**Chính sách phụ thuộc ngữ cảnh.** Một danh mục ít thay đổi có thể chấp nhận cũ năm phút, trong khi trạng thái được phép vận hành thiết bị phải được xác minh ngay theo chính sách an toàn.

### Phân biệt quyền đọc và quyền ghi

Cho phép **xem dữ liệu cũ khi offline** khác với cho phép **ghi đè dữ liệu server từ bản cũ**. Nếu người dùng sửa phiếu ngoại tuyến, phải quản lý version và xung đột khi đồng bộ. Cache không tự quyết định ai thắng khi hai thiết bị cùng sửa một bản ghi.

## 13. Giao diện khi có dữ liệu cached hoặc stale

Một giao diện nhanh nhưng mô tả sai độ mới có thể gây hại hơn giao diện đợi mạng.

### Các trạng thái nên phân biệt

| State | Có dữ liệu? | Người dùng nên thấy gì? |
|---|---|---|
| Chưa từng tải | Không | Đang tải hoặc chưa có bản lưu |
| Fresh theo policy | Có | Nội dung, không cần báo stale |
| Đang refresh | Có | Vẫn xem bản hiện tại, biểu thị đang kiểm tra |
| Refresh thành công | Có | Bản mới hoặc xác nhận bản hiện tại |
| Refresh thất bại | Có | Giữ bản cũ và giải thích chưa cập nhật được |
| Offline với bản cũ | Có | Có nhãn bản đã lưu và thời điểm có căn cứ |
| Offline không có bản lưu | Không | Không có dữ liệu offline; thử lại khi có mạng |

### Thông điệp ví dụ

- **Đang kiểm tra bản cập nhật…**
- **Đang xem dữ liệu đã lưu trước đó. Chưa thể xác minh bản mới.**
- **Chưa làm mới được danh mục; bạn vẫn có thể xem bản đã lưu.**
- **Không có bản đã lưu để xem khi ngoại tuyến. Hãy kết nối mạng để tải dữ liệu.**
- **Đã lưu trên thiết bị — chờ đồng bộ.** Đây là trạng thái phiếu, **không phải kết quả HTTP cache**.

Nếu app hiển thị “Đã kiểm tra lúc 10:30”, phải biết đó là **thời điểm xác thực qua mạng** chứ không phải lúc UI lấy response từ disk cache. Các timestamp local write, last network validation và last server update có nghĩa khác nhau.

### HTTP stale-while-revalidate so với cache-and-refresh của app

~~~http
Cache-Control: max-age=300, stale-while-revalidate=60
~~~

Chỉ thị này cho phép cache **có hỗ trợ** trả stale trong cửa sổ cho phép trong lúc revalidation. Tuy nhiên, không phải mọi phiên bản HTTP client tự triển khai hành vi đó.

Ứng dụng có thể tự làm cache-and-refresh từ local database: hiện dữ liệu đang có, gọi request mạng, rồi phát snapshot mới. Đây là **chính sách repository**, không tự chứng minh rằng OkHttp/URLSession hỗ trợ stale-while-revalidate.

## 14. Invalidation sau một thao tác ghi

Giả sử ứng dụng cập nhật trạng thái phiếu:

~~~http
PATCH /v1/tickets/42 HTTP/1.1
Content-Type: application/json

{"status":"IN_PROGRESS"}
~~~

Sau khi server xác nhận ghi thành công, cache GET của danh sách phiếu có thể vẫn chứa phiên bản trước đó. Chỉ chờ TTL hết hạn dễ làm người dùng nhìn thấy thông tin cũ.

### Những nơi phải nhất quán

1. **Local database:** cập nhật entity trong transaction phù hợp.
2. **UI state:** phát snapshot mới từ repository, không giữ bản sao không đồng bộ.
3. **HTTP response cache:** quyết định invalidation/revalidation những URL liên quan.
4. **Server:** phát validator/version mới theo hợp đồng.
5. **Các màn hình khác:** nhận thay đổi, tránh chỉ cập nhật một màn hình vừa sửa.

HTTP cache có thể tự vô hiệu một số response dựa trên method/target URI theo quy tắc giao thức; **không** nên kỳ vọng mọi endpoint liên quan như danh sách lọc, dashboard và chi tiết đều tự bị xóa khi một PATCH thành công.

### Revalidation khác optimistic locking

- **If-None-Match trên GET:** kiểm tra representation đã cache có thay đổi không.
- **If-Match trên PUT/PATCH:** chỉ cho ghi nếu phiên bản server hiện tại khớp điều kiện, giúp tránh ghi đè bản mới.

Ví dụ:

~~~http
PATCH /v1/tickets/42 HTTP/1.1
If-Match: "ticket-42-rev-8"
Content-Type: application/json

{"note":"Đã kiểm tra nguồn"}
~~~

Nếu server đã ở phiên bản mới, điều kiện If-Match có thể thất bại với **412 Precondition Failed**. Một backend có thể thiết kế domain conflict khác, nhưng không được coi ETag cache tự xử lý xung đột ghi dữ liệu.

## 15. Android: OkHttp disk cache

OkHttp có thể lưu response phù hợp HTTP caching khi bạn cấu hình một Cache và backend gửi header cho phép.

### 15.1. Tạo client dùng chung

~~~kotlin
import android.content.Context
import java.io.File
import okhttp3.Cache
import okhttp3.OkHttpClient

fun createApiClient(context: Context): OkHttpClient {
    val cacheFolder = File(
        context.cacheDir,
        "http-api-cache"
    )

    val diskCache = Cache(
        cacheFolder,
        20L * 1024L * 1024L
    )

    return OkHttpClient.Builder()
        .cache(diskCache)
        .build()
}
~~~

20 MiB là ví dụ, không phải chuẩn áp dụng mọi ứng dụng.

**Lưu ý khi tích hợp:**

- Tái sử dụng một OkHttpClient/Cache ở network layer; không tạo lại khi Activity hoặc Composable render.
- Không để nhiều Cache instance cùng thao tác một thư mục.
- cacheDir có thể được OS dọn; không dùng làm nguồn sự thật cho bản nháp.
- Có Cache không đồng nghĩa **mọi** response đều được cache; còn phụ thuộc request/response headers, status và contract của client.
- Khi người dùng logout hoặc đổi tài khoản, xử lý memory/cache/local data theo chính sách bảo vệ dữ liệu; không chỉ xóa token rồi dùng lại state cũ.
- Không thêm interceptor giả mạo response Cache-Control dài hạn cho mọi endpoint, nhất là dữ liệu người dùng và token.

### 15.2. Retrofit dùng OkHttp cache

Retrofit không tự tạo một response cache độc lập thay OkHttp. Khi Retrofit sử dụng OkHttpClient có Cache, các request phù hợp sẽ được OkHttp xử lý.

~~~kotlin
interface EquipmentApi {
    @GET("v1/equipment-types")
    suspend fun getCatalog(
        @Header("Accept-Language") language: String
    ): retrofit2.Response<EquipmentCatalogDto>
}

data class EquipmentCatalogDto(
    val items: List<EquipmentTypeDto>
)

data class EquipmentTypeDto(
    val code: String,
    val name: String
)
~~~

Cần cấu hình Retrofit base URL, JSON converter và dependency phù hợp. Một ví dụ khi dự án đã chọn Moshi converter:

~~~kotlin
val retrofit = Retrofit.Builder()
    .baseUrl("https://api.example.test/")
    .client(createApiClient(appContext))
    .addConverterFactory(MoshiConverterFactory.create())
    .build()

val api = retrofit.create(EquipmentApi::class.java)
~~~

**api.example.test là host minh họa**, không phải API có thể gọi thực tế. Đoạn code yêu cầu imports Retrofit, annotation và converter tương ứng, cùng một application context hợp lệ.

### 15.3. Gọi qua ViewModel/coroutine scope

~~~kotlin
viewModelScope.launch {
    try {
        val response = api.getCatalog("vi")

        if (response.isSuccessful) {
            val dto = response.body()
            if (dto != null) {
                // Map DTO, cập nhật repository/local state.
            }
        } else {
            // Map status/domain error.
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: IOException) {
        // Xét fallback từ local database.
    }
}
~~~

Điều kiện: code nằm trong ViewModel hoặc scope tương đương, imports coroutines/IOException và đã có API instance. Không biến mọi exception, kể cả JSON parse error, thành “Không có mạng”.

## 16. OkHttp: xác định response đến từ đâu

OkHttp cho phép quan sát nguồn response:

~~~kotlin
val response = api.getCatalog("vi")
val rawResponse = response.raw()

val fromCache = rawResponse.cacheResponse != null
val fromNetwork = rawResponse.networkResponse != null
~~~

| fromCache | fromNetwork | Diễn giải thường gặp |
|---|---|---|
| true | false | Dùng HTTP cache mà không cần network request |
| false | true | Lấy response qua mạng |
| true | true | Dùng body đã cache có network validation, ví dụ 304 |
| false | false | Cần xem lỗi hoặc tình huống cụ thể |

**Với conditional GET**, OkHttp có thể tạo phản hồi tổng hợp 200 chứa body đã cache, trong khi network subresponse là 304. Không tự parse JSON từ body của status 304, vì 304 không gửi representation body.

### Force cache-only

~~~kotlin
val request = Request.Builder()
    .url("https://api.example.test/v1/equipment-types")
    .cacheControl(CacheControl.FORCE_CACHE)
    .build()
~~~

Khi không có entry phù hợp, OkHttp có thể trả **504 Unsatisfiable Request (only-if-cached)**. Đây là phản hồi do **client cache** tạo ra, **không phải** bằng chứng origin server trả 504. Cần báo “Không có bản lưu để đọc offline”, không quy kết server lỗi.

### Force network

~~~kotlin
val request = Request.Builder()
    .url("https://api.example.test/v1/equipment-types")
    .cacheControl(CacheControl.FORCE_NETWORK)
    .build()
~~~

Nó yêu cầu đi mạng thay vì sử dụng cached response cho request theo policy. Không dùng toàn cục nếu muốn tận dụng HTTP caching. Response mạng vẫn có thể được lưu cho lần sau nếu đáp ứng điều kiện giao thức.

**Cache-only request không bảo đảm offline:** HTTP cache entry có thể đã bị xóa. Nếu cần dữ liệu hoạt động ngoại tuyến đáng tin cậy, dùng repository/database.

## 17. Backend quyết định chính sách response

### Danh mục công khai

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
ETag: "catalog-v12"
Vary: Accept-Language
Content-Type: application/json
~~~

Dùng public chỉ khi nội dung thật sự không riêng tư và phù hợp shared cache.

### Asset có URL gắn version/hash

~~~http
GET /assets/icons/equipment.abc123.svg HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
Content-Type: image/svg+xml
~~~

Nếu nội dung file đổi, phải **đổi URL/hash**. Không vừa dùng immutable một năm vừa ghi đè cùng URL bằng dữ liệu mới rồi kỳ vọng client cập nhật ngay.

### Response của tài khoản

~~~http
Cache-Control: private, no-cache
~~~

Cho phép private cache lưu nhưng phải revalidate trước reuse. Nó **không** bảo vệ toàn bộ storage của thiết bị hoặc xóa nội dung khi logout.

Với dữ liệu cần hạn chế lưu HTTP:

~~~http
Cache-Control: no-store
~~~

### Chính sách stale có điều kiện

~~~http
Cache-Control: public, max-age=300, stale-if-error=600
~~~

Hoặc:

~~~http
Cache-Control: public, max-age=300, stale-while-revalidate=60
~~~

Cần xác minh hỗ trợ trên cache/CDN/client thực tế. **Không tự giả định** OkHttp hay URLCache sẽ diễn giải mọi chỉ thị mở rộng giống nhau.

### Cảnh báo bảo mật CDN

Nếu endpoint cá nhân hóa trả public và một shared cache không tách biến thể tài khoản đúng cách, dữ liệu của A có thể bị phân phối cho B. Kiểm thử cần có hai tài khoản thật sự có nội dung khác nhau và quan sát cache/network behavior.
## 18. iOS: URLSession và URLCache

Trên iOS, **URLSession** có thể dùng **URLCache** để tái sử dụng HTTP response theo headers, request cache policy và session configuration.

### 18.1. Tạo một session có cache

~~~swift
import Foundation

func makeCatalogSession() -> URLSession {
    let cache = URLCache(
        memoryCapacity: 12 * 1024 * 1024,
        diskCapacity: 40 * 1024 * 1024,
        diskPath: "catalog-http-cache"
    )

    let config = URLSessionConfiguration.default
    config.urlCache = cache
    config.requestCachePolicy = .useProtocolCachePolicy

    return URLSession(configuration: config)
}
~~~

Các mức **12 MiB memory/40 MiB disk** chỉ là giả định giảng dạy, không phải khuyến nghị chung. Tái sử dụng URLSession qua network layer, không khởi tạo lại mỗi khi SwiftUI View redraw. Disk cache có thể bị eviction, nên không xem nó như kho bản nháp bền vững.

### 18.2. GET danh mục bằng async/await

~~~swift
import Foundation

struct EquipmentCatalog: Decodable {
    struct Item: Decodable {
        let code: String
        let name: String
    }

    let items: [Item]
}

func fetchCatalog(
    using session: URLSession
) async throws -> EquipmentCatalog {
    guard let url = URL(
        string: "https://api.example.test/v1/equipment-types"
    ) else {
        throw URLError(.badURL)
    }

    var request = URLRequest(url: url)
    request.setValue(
        "vi",
        forHTTPHeaderField: "Accept-Language"
    )
    request.cachePolicy = .useProtocolCachePolicy

    let (data, response) = try await session.data(for: request)

    guard let http = response as? HTTPURLResponse else {
        throw URLError(.badServerResponse)
    }

    guard (200..<300).contains(http.statusCode) else {
        throw URLError(.badServerResponse)
    }

    return try JSONDecoder().decode(
        EquipmentCatalog.self,
        from: data
    )
}
~~~

**Điều kiện:** backend giả định trả đúng JSON schema; host example.test không phải server có thể gọi thực tế. Repository phải map lỗi HTTP/status/DecodingError/URLError theo domain của sản phẩm.

### Không parse trực tiếp body 304

Một HTTP 304 không mang representation body mới; cache dùng body đã lưu và cập nhật metadata theo quy tắc HTTP. URLSession/URLCache có thể xử lý revalidation, nhưng **không viết code đợi status 304 để decode JSON từ body rỗng**.

### Task cancellation

URLSession.data(for:) là API async theo contract Foundation; cancel Task có thể hủy client request, nhưng **không chứng minh transaction server chưa commit**. Với thao tác tạo/sửa phiếu, cần idempotency hoặc cơ chế đối soát riêng.

## 19. iOS: URLRequest.CachePolicy và lựa chọn

| Policy | Hành vi chính | Tình huống |
|---|---|---|
| **useProtocolCachePolicy** | Theo HTTP headers và quy tắc cache | Mặc định khi server thiết kế caching đúng |
| **reloadIgnoringLocalCacheData** | Không reuse local cache trong request | Người dùng chủ động yêu cầu tải mới |
| **returnCacheDataElseLoad** | Trả cache có sẵn, nếu thiếu mới đi mạng | Truy cập nhanh khi chấp nhận dữ liệu cũ |
| **returnCacheDataDontLoad** | Không đi mạng, chỉ dùng cache | Offline cache-only với xử lý miss |
| **reloadRevalidatingCacheData** | Phụ thuộc availability/version API | Chỉ dùng sau khi xác minh deployment target |

Ví dụ cache-only:

~~~swift
guard let url = URL(
    string: "https://api.example.test/v1/equipment-types"
) else {
    throw URLError(.badURL)
}

var request = URLRequest(url: url)
request.cachePolicy = .returnCacheDataDontLoad
~~~

Nếu không có cached response, app cần nói **không có bản cache sử dụng offline**, không nói máy chủ trả lỗi khi request chưa đi mạng.

**Đừng đồng nhất URLCache policy với cache-and-refresh của UI.** Nếu yêu cầu hiển thị local trước rồi thực hiện request ngầm, nên điều phối ở repository/observable model. Đảm bảo chính sách cache-only không âm thầm được dùng làm bảo đảm dữ liệu luôn sẵn có.

## 20. Offline-first: kho dữ liệu nghiệp vụ phải có nguồn sự thật riêng

Với phiếu bảo trì có chỉnh sửa, source of truth cho UI thường là **local database**, còn HTTP cache giúp tiết kiệm request và network bytes.

~~~mermaid
flowchart TD
    UI["UI Android/iOS"] --> VM["ViewModel / Screen model"]
    VM --> REP["Repository: refresh policy"]
    REP --> DB["Database local: entity, draft, queue"]
    DB --> VM
    REP --> HTTP["OkHttp hoặc URLSession"]
    HTTP --> HC["HTTP response cache"]
    HTTP --> API["Backend API"]
    API --> HTTP
    REP --> JOB["Durable sync queue/worker"]
    JOB --> API
    JOB --> DB
~~~

### Luồng đọc

1. Màn hình quan sát data từ repository/database.
2. Nếu có snapshot local, hiển thị ngay với thông tin độ cũ khi cần.
3. Repository quyết định refresh theo chính sách, yêu cầu người dùng và connectivity.
4. HTTP client GET qua cache, revalidation hoặc full network request.
5. Repository parse/validate rồi ghi local transaction khi có bản mới.
6. Database phát snapshot mới cho UI.
7. Refresh lỗi vẫn có thể giữ bản local với banner **Chưa cập nhật được**.
8. Khi user sửa entity, repository giữ operation state, tránh ghi đè local changes bằng refresh không kiểm soát.

### Cache HTTP không tự xếp hàng PATCH khi offline

Một POST/PATCH không đi được mạng **không tự được lưu và gửi lại** chỉ vì đã bật OkHttp Cache hoặc URLCache. Offline write cần durable operation record, idempotency, retry/backoff, user scope và conflict resolution.

### Những timestamp không tương đương

- **lastLocalStoredAt:** lúc data được commit trong local database.
- **lastNetworkValidatedAt:** lúc backend/origin được kiểm tra theo network contract (200/304).
- **lastServerUpdatedAt:** thời điểm server nói representation thay đổi, nếu có trường đáng tin cậy.
- **lastRenderedAt:** lúc giao diện vẽ, không có nghĩa dữ liệu mới.

Một HTTP cache hit fresh không chứng minh network vừa liên hệ server. Không dùng thời điểm đọc cache để đặt nhãn **Vừa cập nhật từ máy chủ**.

## 21. Mô hình state chứa dữ liệu và refresh result

Kotlin model minh họa:

~~~kotlin
data class CatalogSnapshot(
    val items: List<EquipmentTypeDto>,
    val storedAtEpochMillis: Long,
    val lastValidatedAtEpochMillis: Long?
)

sealed interface CatalogUiState {
    data object Loading : CatalogUiState

    data class Ready(
        val snapshot: CatalogSnapshot,
        val refreshing: Boolean,
        val refreshError: String? = null
    ) : CatalogUiState

    data class Unavailable(
        val message: String
    ) : CatalogUiState
}
~~~

**Mục tiêu:** refresh thất bại không làm data đang hiển thị biến mất. Nhưng nếu dữ liệu quá cũ cho một hành động quan trọng, giao diện phải chặn hoặc yêu cầu kiểm tra bản mới theo business policy, thay vì coi mọi local snapshot đều hợp lệ vô hạn.

### Repository policy bằng pseudocode

~~~text
observeCatalog():
    subscribe local database
    emit local snapshot if exists

refreshCatalog(reason):
    coalesce duplicate refreshes if suitable
    emit refreshing=true, keep existing snapshot

    try:
        request catalog through HTTP client
        parse/validate representation
        update local database in transaction if changed
        record lastValidated only when origin was checked
        emit refreshing=false
    catch cancellation:
        propagate cancellation
    catch network/domain error:
        retain local data
        emit refreshError and retry action
~~~

Cần xử lý transaction, idempotency, account scope và race giữa các lần refresh. Đây không phải code có thể copy nguyên vào một repository Kotlin mà không thêm implementation.

## 22. Race giữa phiên ngôn ngữ và tài khoản

Ngay cả khi HTTP Vary đã đúng, repository có thể **áp kết quả cũ sai thời điểm**.

### Thay locale

~~~text
T0: Locale vi, request A được gửi
T1: User đổi sang en, request B được gửi
T2: B trả về, UI hiện English
T3: A trả về muộn, UI lại hiện Vietnamese
~~~

Khắc phục: mỗi request mang locale/version; chỉ áp kết quả nếu locale hiện tại khớp. Có thể hủy request cũ qua coroutine/Task cancellation và vẫn kiểm tra identity khi response về.

### Chuyển account

~~~text
T0: Account A tải danh sách phiếu
T1: A logout, B login
T2: Response A trả về muộn
T3: Nếu ghi vào UI B, dữ liệu A có thể bị lộ
~~~

Biện pháp:

- Namespace local data, cache key và memory state theo account.
- Hủy/vô hiệu request và collector cũ khi logout.
- Không áp response chỉ vì URL trùng.
- Xử lý cache eviction/cô lập và quyền theo policy bảo mật.
- Test hai user có quyền xem dữ liệu khác nhau.

### Revalidation không giải quyết lost update

Dù một GET vừa xác nhận ETag, người khác có thể chỉnh bản ghi trước lúc client gửi PATCH. Cần kiểm soát phiên bản ghi bằng optimistic concurrency hoặc transaction control ở backend, không chỉ TTL.

## 23. Ảnh hưởng tới băng thông, pin và chi phí

Cache giúp giảm latency và network traffic nhưng cũng tốn disk, memory, chi phí kiểm tra/cập nhật và nguy cơ dữ liệu stale.

### Bài toán số học minh họa

Một danh mục có response body **180 KiB**; nhân viên mở màn hình 12 lần:

- Không cache và luôn tải đầy đủ: khoảng **12 × 180 = 2.160 KiB** body.
- Với policy được giả định có 9 lượt đáp ứng từ cache và 3 lượt liên hệ mạng.
- Hai trong ba lượt mạng trả **304** không chứa representation body.
- Chỉ một lượt phải tải lại body **180 KiB**.

Trong giả định này, body transfer giảm từ 2.160 KiB xuống khoảng 180 KiB. **Không gọi đó là tổng traffic thực tế**, vì còn request/response headers, TLS, compression, CDN, transport và các request khác.

### Không tối ưu bằng cách giữ cache vô hạn

- Memory cache quá lớn gây thiếu RAM.
- Disk cache quá lớn có thể lấn chỗ file quan trọng.
- Cache stale quá lâu khiến người dùng sửa dựa trên dữ liệu sai.
- Refresh quá thường xuyên tốn mạng/pin, có thể tạo spike khi mở app.
- Revalidation 304 tiết kiệm body, nhưng vẫn cần một vòng network transaction.

Phải đo latency, cache hit ratio, bytes transferred, tần suất refresh lỗi và tác động tới UX thực tế.

## 24. Cache ảnh khác với cache JSON và lưu tệp offline

Ứng dụng có thể có nhiều tầng ảnh:

- HTTP response cache theo URL/headers.
- Memory/disk image loader cache cho ảnh resized hoặc transformed.
- Thumbnail cache theo size.
- File ảnh đã đính kèm vào phiếu, cần lưu bền vững.
- Ảnh riêng khách hàng cần authentication/authorization riêng.

**Bật OkHttp Cache không có nghĩa tự thay thế mọi chức năng của Coil/Glide.** Image loader có thể có key, decode/resize, eviction và transformation riêng. Trên iOS, cơ chế image pipeline cũng phụ thuộc thư viện hoặc cách triển khai.

### Asset có URL theo nội dung

~~~text
https://cdn.example.test/assets/motor.8a9f2.png
~~~

Nếu backend bảo đảm URL này luôn mang cùng nội dung và đổi hash khi file đổi, cache dài hạn hợp lý. Nếu nội dung được thay tại cùng URL, policy immutable dài hạn có thể làm client thấy file cũ.

### Ảnh có quyền truy cập

Ảnh hiện trường có thể chứa thông tin cá nhân hoặc tài sản; không dùng public cache chỉ vì được phục vụ từ CDN. Cần chính sách signed URL, quyền, expiration và cache headers đúng.

**Ảnh đã lưu làm chứng cứ offline** phải nằm trong storage nghiệp vụ có metadata và quyền truy cập phù hợp, không phụ thuộc vào HTTP cache có thể bị evict.
## 25. Những ngoại lệ HTTP dễ hiểu sai

### 25.1. Không phải mọi GET đều có thể dùng lại

GET là phương thức phổ biến nhất cho HTTP caching, nhưng khả năng lưu còn phụ thuộc response status, chỉ thị cache, Authorization, Vary và cache implementation.

Không nên suy:

~~~text
GET → chắc chắn cache
POST → không bao giờ có cơ chế cache
200 → chắc chắn có thể cache
304 → có body JSON mới
404 → không bao giờ cache
~~~

Đây đều là những kết luận quá đơn giản. HTTP có quy tắc cho nhiều phương thức/status, thậm chí một số negative response có thể được lưu theo điều kiện; đối với POST có những quy tắc caching riêng khi response cho phép. Nhưng **đối với thao tác ghi offline**, không dựa vào HTTP response cache để quản lý pending POST/PATCH.

### 25.2. 304 không phải nội dung business mới

Server trả 304 khi điều kiện validation tương ứng được đáp ứng. Nó giúp cache giữ body có sẵn, không có nghĩa backend trả một danh sách JSON rỗng và càng không có nghĩa “dữ liệu trên server đã bị xóa”.

### 25.3. Cache-Control trong request khác response

Trên request:

~~~http
Cache-Control: no-cache
~~~

thường yêu cầu cache không tái sử dụng phản hồi cũ trước khi validate với origin theo quy tắc HTTP.

Trên response:

~~~http
Cache-Control: no-cache
~~~

báo cached response phải được validate trước reuse.

Còn trên response:

~~~http
Cache-Control: no-store
~~~

yêu cầu không lưu. **no-cache và no-store không đồng nghĩa**; việc đổi no-cache thành no-store chỉ để “chắc hơn” có thể phá UX offline/performance và vẫn không thay yêu cầu bảo vệ dữ liệu ở tầng app.

### 25.4. stale-if-error không cho phép hiển thị mọi thứ vĩnh viễn

Nếu server trả:

~~~http
Cache-Control: max-age=300, stale-if-error=600
~~~

cache **có hỗ trợ** có thể dùng stale trong phạm vi chỉ thị khi gặp lỗi phù hợp, nhưng không phải một giấy phép dùng dữ liệu cũ không giới hạn. Với tác vụ yêu cầu độ mới cao, app còn có thể có policy nghiêm ngặt hơn.

Nếu response có must-revalidate hoặc các chỉ thị khác hạn chế stale, không được viết fallback tự ý trái quy tắc chỉ vì mạng đang mất. Khi app chủ động dùng một **bản local database** cho offline-first, đó là một quyết định business policy riêng; phải gắn nhãn độ cũ đúng.

### 25.5. Không dùng HEAD hoặc conditional GET sai mục đích

HEAD có thể hữu ích để lấy metadata theo giao thức, nhưng nó không tự thay việc tải body mới nếu representation đã thay đổi. Nếu server hỗ trợ ETag, conditional GET thường là con đường thực tế cho một lần đọc có thể tái sử dụng body.

## 26. Quan sát HTTP cache bằng request/response thực tế

Khi chẩn đoán, trước hết xem **headers** và **số request origin thực tế**, không chỉ nhìn UI.

Một bài lab HTTP đơn giản có thể dùng công cụ gọi API/mock server:

~~~sh
curl -i \
  -H "Accept-Language: vi" \
  https://api.example.test/v1/equipment-types
~~~

Sau khi biết ETag thực tế do server trả về, mô phỏng conditional request:

~~~sh
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "catalog-v12"' \
  https://api.example.test/v1/equipment-types
~~~

**Các lệnh chỉ minh họa giao thức** vì hostname example.test không phải backend thật. curl không tự tạo một disk HTTP cache giống OkHttp Cache/URLCache theo hai lệnh trên; nó chỉ cho phép quan sát response headers khi gọi server có thật. Muốn xác minh automatic cache hit của Android/iOS phải thử chính HTTP stack đó hoặc fixture tương ứng.

### Cần ghi gì khi quan sát?

| Quan sát | Ý nghĩa |
|---|---|
| Cache-Control từ origin | Điều kiện freshness/revalidation |
| ETag/Last-Modified | Có validator để conditional GET hay không |
| Date/Age | Một phần dữ liệu tuổi response |
| Vary | Response thay đổi theo header nào |
| Status network | 200, 304, error... từ backend/mock |
| Status client trả cho app | Có thể khác raw network subresponse sau 304 |
| Network request count | Cache hit có tránh network không |
| Bytes response body | 304 giảm body nhưng vẫn có header/network |
| Client cache hit/miss | HTTP library có đáp ứng theo policy không |
| Account/locale | Có lẫn representation giữa ngữ cảnh không |

Khi log request/response, **loại bỏ Authorization, Cookie, Set-Cookie, token, signed URL, thông tin phiếu và dữ liệu nhạy cảm**. Không bật body-level HTTP logging lâu dài trong bản phát hành chỉ để đo cache hit.

## 27. Android: test HTTP cache bằng MockWebServer

**MockWebServer** của hệ sinh thái OkHttp có thể dùng để kiểm tra hành vi HTTP thật của client mà không phụ thuộc backend live.

### 27.1. Test một response còn fresh

Một test minh họa:

~~~kotlin
@Test
fun freshResponseIsReusedFromDiskCache() {
    val server = MockWebServer()
    server.start()

    val diskCache = Cache(
        tempFolder.newFolder("cache"),
        2L * 1024L * 1024L
    )
    val client = OkHttpClient.Builder()
        .cache(diskCache)
        .build()

    try {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setHeader("Cache-Control", "max-age=120")
                .setBody("""{"items":[]}""")
        )

        val request = Request.Builder()
            .url(server.url("/v1/equipment-types"))
            .build()

        client.newCall(request).execute().use { response ->
            assertEquals(200, response.code)
            assertEquals("""{"items":[]}""", response.body?.string())
        }

        client.newCall(request).execute().use { response ->
            assertEquals(200, response.code)
            assertNotNull(response.cacheResponse)
        }

        assertEquals(1, server.requestCount)
    } finally {
        diskCache.close()
        server.shutdown()
    }
}
~~~

**Điều kiện:** cần imports JUnit, MockWebServer, MockResponse, OkHttp Cache/Request/Client; biến **tempFolder** là JUnit TemporaryFolder hoặc fixture tương đương được khai báo trong test class. Test phải chạy trong môi trường networking/unit-test phù hợp và không dùng cùng cache directory cho nhiều test song song.

**Tại sao chỉ có một request origin?** Lần thứ hai dùng cached response còn fresh khi HTTP client caching đã hoạt động; với test có timing/headers khác, cần đánh giá lại điều kiện.

### 27.2. Test conditional GET 304

Thiết kế fixture:

~~~http
Response lần 1:
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v12"
Content-Type: application/json

{"items":[{"code":"EQ","name":"Thiết bị"}]}
~~~

~~~http
Response lần 2:
HTTP/1.1 304 Not Modified
Cache-Control: max-age=120
ETag: "catalog-v12"
~~~

Hai lần request cùng URL và cùng các header Vary. Kỳ vọng:

1. Lần đầu client nhận JSON và lưu body cùng ETag theo policy.
2. Lần hai phải validate vì **no-cache**, và gửi If-None-Match tương ứng.
3. Mock server quan sát hai request; request thứ hai có validator.
4. HTTP client hợp nhất 304 với cached body/metadata; app có thể nhận body cũ qua response tổng hợp.
5. Không parse trực tiếp raw 304 như JSON.
6. Lần ba trong cửa sổ fresh có thể được phục vụ từ cache theo metadata mới.

**Lưu ý:** trạng thái 304 và việc update metadata phải được test trên phiên bản OkHttp đang dùng, không chỉ suy từ một print statement.

### 27.3. Test đổi representation

Nếu server phản hồi request revalidation bằng 200 và ETag v13:

- Response body mới được dùng.
- Entry cache thích hợp được cập nhật.
- Cả những component quan sát repository nhận snapshot mới sau khi data layer commit.
- ID/account/locale vẫn phải tương ứng.

Test cả trường hợp header cache không cho lưu, vì một response 200 thành công không mặc nhiên có nghĩa được cache.

## 28. iOS: test URLSession/URLCache không cần backend live

Trên iOS, có thể dùng **URLProtocol test subclass** hoặc một local HTTP test server để điều khiển response.

### Với URLProtocol fake

1. Tạo URLSessionConfiguration có protocolClasses bao gồm fake URLProtocol cho test.
2. Chuẩn bị fixtures 200 + Cache-Control/ETag, 304, lỗi timeout và response khác locale.
3. Ghi nhận số request do network layer thực hiện theo giao thức test.
4. Dùng URLCache riêng với diskPath/namespace fixture khác giữa test.
5. Đọc lại cùng URL và xác nhận hành vi với cache policy.
6. Kiểm tra dữ liệu trả về có đúng response đã lưu/validate.
7. Không giả định custom URLProtocol tái hiện đầy đủ mọi chi tiết caching của URLSession trong môi trường thật; với những trường hợp khó, dùng local HTTP server và integration tests.
8. Đóng URLSession/clean URLCache test sau khi kết thúc.

### Trên Simulator và thiết bị thực

- Thử online → offline → online.
- Thay account/locale khi request cũ còn chạy.
- Xác minh cache-only miss và thông điệp lỗi.
- Thử URLCache eviction/memory pressure nếu có tooling.
- Tăng cỡ chữ/VoiceOver nếu UI có nhãn dữ liệu stale quan trọng.
- Đảm bảo user logout không xem được data của account trước.

Không đánh dấu PASS chỉ vì UI vẫn có dữ liệu khi bật Airplane Mode: có thể dữ liệu đến từ memory state, URLCache, database hoặc một mock trả giá trị cũ. Cần biết **nguồn thực tế**.

## 29. Ma trận kiểm thử cache và refresh

| ID | Điều kiện / thao tác | Kỳ vọng |
|---|---|---|
| HC-01 | Chưa có cache, GET danh mục online | Network 200, body được xử lý |
| HC-02 | GET lại ngay khi fresh | Dùng cache theo policy, tránh network |
| HC-03 | max-age=120, Age=30, sau 70s | Còn fresh xấp xỉ 20s trong mô hình đơn giản |
| HC-04 | Entry đã stale và có ETag | Conditional GET, If-None-Match đúng |
| HC-05 | Server trả 304 | Dùng body cached, cập nhật metadata |
| HC-06 | Server trả 200/ETag mới | Body mới thay thế representation cũ |
| HC-07 | Server no-cache | Được lưu nếu hợp lệ nhưng phải revalidate khi reuse |
| HC-08 | Server no-store | HTTP cache không lưu theo chỉ thị |
| HC-09 | private response | Shared cache không lưu |
| HC-10 | public catalog với hai locale | Không trả nhầm ngôn ngữ |
| HC-11 | Vary bị thiếu ở server | Test phát hiện nguy cơ sai variant |
| HC-12 | Authorization + dữ liệu cá nhân | Không rò rỉ qua cache shared/account |
| HC-13 | Logout A, login B | Không hiển thị phiếu của A |
| HC-14 | A có request chậm, B đã login | A response muộn không ghi đè state B |
| HC-15 | Offline-only có cached entry phù hợp | Trả dữ liệu theo policy rõ độ cũ |
| HC-16 | Offline-only cache miss | Báo chưa có bản lưu, không quy lỗi backend |
| HC-17 | OkHttp FORCE_CACHE cache miss | 504 synthetic được phân loại đúng |
| HC-18 | Client force network khi còn cache fresh | Thực sự liên hệ network theo policy |
| HC-19 | stale-while-revalidate header | Chỉ kỳ vọng tự động nếu HTTP client có hỗ trợ |
| HC-20 | stale-if-error trong thời hạn | Dùng stale chỉ khi policy hỗ trợ và cho phép |
| HC-21 | Stale vượt giới hạn | Không coi dữ liệu là fresh hợp lệ |
| HC-22 | must-revalidate và mất mạng | Không tự dùng stale trái chỉ thị |
| HC-23 | Local DB có catalog, network lỗi | Giữ bản local, thông báo chưa refresh |
| HC-24 | Local DB chưa có catalog, network lỗi | Unavailable/Retry phù hợp |
| HC-25 | Server ghi phiếu thành công | Entity và các view liên quan được làm mới |
| HC-26 | If-Match với ETag cũ | 412/lỗi conflict phù hợp, không ghi đè |
| HC-27 | POST timeout sau server commit | Retry idempotent/đối soát không tạo trùng |
| HC-28 | Server chỉ cho cache public assets | Không vô tình cache token/OTP |
| HC-29 | Cache disk bị hệ điều hành dọn | App vẫn xử lý miss, DB local còn |
| HC-30 | Locale vi → en, response vi đến muộn | UI giữ en theo request identity |
| HC-31 | Refresh nhiều lần liên tiếp | Không phát các bản snapshot sai thứ tự |
| HC-32 | Ảnh có URL versioned | URL mới tải đúng ảnh mới |
| HC-33 | Ảnh riêng được logout | Không truy cập lại ảnh của user cũ |
| HC-34 | App background rồi foreground | Refresh theo policy, không tự tạo nhiều request dư |
| HC-35 | Trình đọc màn hình xem stale banner | Đọc được nguồn/trạng thái và hành động retry |
| HC-36 | Kiểm tra bandwidth 200/304/cache hit | Số request và bytes đúng với quan sát, không suy đoán |

**Không tự đánh dấu PASS cho ca chưa chạy.** Mỗi test phải ghi thời điểm, HTTP headers, client/OS version, account/locale, nguồn response và kết quả quan sát được.
## 30. Bài thực hành: danh mục thiết bị cache, phiếu bảo trì offline

**Bối cảnh học tập:** ứng dụng bảo trì có một danh mục loại thiết bị dùng chung, các phiếu riêng theo tài khoản và chức năng lưu bản nháp offline. Nhân viên dùng Android hoặc iOS. Các giá trị dưới đây là **fixture của bài**, không phải đo đạc backend có thật.

### 30.1. Hợp đồng endpoint giả định

**Danh mục công khai:**

~~~http
GET /v1/equipment-types
Accept-Language: vi
~~~

Phản hồi:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
ETag: "catalog-vi-v7"
Age: 30
Vary: Accept-Language
Content-Type: application/json

{"items":[{"code":"EQ","name":"Thiết bị"}]}
~~~

**Danh sách phiếu riêng nhân viên:**

~~~http
GET /v1/my-tickets
Authorization: Bearer <token>
~~~

Phản hồi này có dữ liệu riêng của tài khoản; theo yêu cầu bài, API trả:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
~~~

Ứng dụng vẫn được phép quản lý các **entity nghiệp vụ được phân quyền** trong local database theo thiết kế bảo mật/offline của sản phẩm. no-store của HTTP không đồng nghĩa cấm mọi loại local storage có chủ đích; cần hiểu phạm vi từng hợp đồng.

**Lưu phiếu:** repository ghi bản nháp vào local database trước, rồi đồng bộ operation với server sau khi có mạng.

### 30.2. Một timeline duy nhất

| Mốc | Thời điểm | Sự kiện |
|---|---|---|
| T0 | 10:00:00 | Android client nhận danh mục tiếng Việt, ETag v7, max-age 120s, Age khi nhận 30s |
| T1 | 10:01:10 | Nhân viên mở lại danh mục cùng locale vi, cùng cache entry |
| T2 | 10:01:40 | Mở lại danh mục; entry đã stale, server trả 304 cho If-None-Match v7, với freshness mới theo header |
| T3 | 10:03:00 | Nhân viên xem lại danh mục vi sau 80s tính từ lần revalidation T2 |
| T4 | 10:04:30 | Thiết bị mất mạng; HTTP cache entry hết fresh nhưng local database đã có danh mục |
| T5 | 10:05:00 | Nhân viên A logout, nhân viên B login trên cùng thiết bị |
| T6 | 10:06:00 | B mở danh sách phiếu của B và sửa phiếu #42, rồi lưu bản nháp local |
| T7 | 10:07:00 | Worker gửi operation op-42-v1; server commit nhưng response bị mất và client timeout |
| T8 | 10:08:00 | Worker đối soát/retry bằng cùng operation ID; server trả xác nhận thành công |

**Giả định thêm:** response 304 ở T2 thực sự cập nhật freshness cho catalog thành **max-age=120s** với tuổi mới hiệu dụng bằng 0 tại thời điểm revalidation. Chỉ dùng giả định này để tính T3/T4; nếu backend trả header khác thì phải tính lại.

Các thao tác trong timeline là **một luồng liên tục**, không cộng dồn dữ liệu của các tình huống ngoài đề. Bản nháp của B và account A có namespace local riêng.

### 30.3. Câu hỏi

1. Tại T1, mô hình đơn giản cho biết tuổi entry xấp xỉ bao nhiêu giây, còn fresh bao nhiêu giây? Có cần GET qua mạng để đọc một entry fresh bình thường không?
2. Tại T2, tuổi entry khoảng bao nhiêu giây và vượt max-age bao nhiêu giây? Client nên dùng header conditional nào nếu có ETag v7?
3. Khi server trả 304, app nên parse body nào? Tại sao không parse body raw 304?
4. Tại T3, sau khi đã revalidate ở T2, entry còn fresh khoảng bao nhiêu giây theo giả định?
5. Tại T4, entry HTTP còn fresh không? Nếu app hiển thị danh mục từ Room, thông điệp UX cần nêu điều gì?
6. Vì sao API danh mục cần Vary: Accept-Language? Chuyện gì có thể xảy ra khi locale đổi sang en mà server quên Vary?
7. Vì sao response /my-tickets được dùng no-store ở HTTP? App offline-first vẫn có thể lưu phiếu bằng local database không, và với điều kiện nào?
8. Ở T5, kể ít nhất bốn hành động để tránh B đọc hoặc thấy dữ liệu của A.
9. Ở T6, giao diện nên hiện **Đã lưu trên thiết bị** hay **Đã đồng bộ**? Điều gì phải được ghi để vận hành offline?
10. Ở T7, timeout có chứng minh chắc chắn server chưa nhận request không? Tại sao gửi retry với operation ID mới có thể nguy hiểm?
11. Ở T8, thời điểm nào hệ thống được phép báo **Đã đồng bộ**?
12. Chọn chính sách cache hợp lý cho ba loại tài nguyên: catalog công khai, access token và ảnh asset có content-hashed URL.
13. Nêu khác biệt giữa If-None-Match trên GET và If-Match trên PATCH/PUT trong bài toán chống lost update.
14. Tạo ít nhất tám ca kiểm thử bao gồm 304, offline, cache miss, đổi ngôn ngữ, logout, stale response, idempotency và process death.
15. Nếu response máy chủ có stale-while-revalidate nhưng HTTP client không hỗ trợ, repository có thể triển khai UX tương tự thế nào mà không giả vờ giao thức đã tự hỗ trợ?

### 30.4. Tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự giải và ghi kết quả</summary>

**1.** Age lúc nhận 30s + 70s trôi qua ≈ **100s**, còn **20s** của max-age 120s. Với cache bình thường và entry fresh, có thể phục vụ từ cache theo policy mà không cần request origin.

**2.** T2 cách T0 100s nên tuổi xấp xỉ **30 + 100 = 130s**, stale khoảng **10s**. Dùng **If-None-Match: "catalog-vi-v7"** với cùng variant vi.

**3.** Server 304 không gửi representation body; dùng body đã cache sau khi HTTP cache merge metadata, hoặc đi theo HTTP client abstraction trả một response hợp lệ đã được xử lý. Không decode JSON từ body 304 rỗng.

**4.** T3 cách T2 80s; với giả định tuổi mới 0 và max-age 120s, còn khoảng **40s** fresh.

**5.** T4 cách T2 170s → stale khoảng **50s**. Local Room vẫn có thể hiển thị danh mục theo chính sách offline, nhưng cần nhãn **bản đã lưu, chưa xác minh bản mới**; không tự khẳng định đang fresh theo HTTP.

**6.** Khi cùng URL nhưng phản hồi thay theo Accept-Language, Vary giúp cache phân biệt bản vi/en. Thiếu Vary có thể trả nhầm nhãn ngôn ngữ.

**7.** no-store ngăn lưu phản hồi bằng HTTP cache. Ứng dụng vẫn có thể lưu **entity nghiệp vụ cho offline** theo policy đã được phép, có cô lập tài khoản, bảo vệ storage, quản lý logout và phân quyền.

**8.** Hủy request A đang chạy; tách/clear UI state; cô lập local database/namespace; làm sạch hoặc phân tách response cache theo policy; kiểm tra request ID/account trước khi commit kết quả; xóa dữ liệu A khi hợp đồng quyền riêng tư yêu cầu.

**9.** T6: **Đã lưu trên thiết bị — chờ đồng bộ** sau local transaction. Lưu entity, revision/operation metadata và operation ID bền vững. Không nói synced khi chưa có server acknowledgment.

**10.** Timeout có thể đến sau server commit. Retry với ID mới có thể tạo operation trùng; dùng **op-42-v1** hoặc đối soát theo hợp đồng backend.

**11.** T8, khi backend xác nhận operation đã hoàn thành và repository ghi nhận kết quả đáng tin cậy.

**12.** Danh mục: public TTL hợp lý + validator + Vary locale; token: no-store và secure storage thích hợp; asset content-hash: TTL dài/immutable nếu URL đổi khi nội dung đổi.

**13.** If-None-Match giúp validation cached GET; If-Match đặt precondition cho mutation và có thể trả 412 nếu version đã đổi.

**14.** Có thể dùng HC-04, HC-05, HC-10, HC-13, HC-15, HC-16, HC-22, HC-27, HC-29, HC-30. Ca chưa chạy phải ghi NOT RUN.

**15.** Repository phát bản local sẵn có, thực hiện network refresh có kiểm soát, cập nhật database khi origin xác nhận và phát trạng thái Refreshing/Error/Updated. Đây là hành vi ứng dụng độc lập với việc HTTP client có tự hỗ trợ header mở rộng hay không.

</details>

## 31. Cây quyết định chọn chính sách

~~~mermaid
flowchart TD
    A["Tài nguyên/API cần hiển thị"] --> B{"Có nhạy cảm hoặc theo tài khoản?"}
    B -->|"Có"| C["Xác định bảo mật, no-store/private, local data scope"]
    B -->|"Không"| D["Xem độ cũ chấp nhận được"]
    C --> E{"Ứng dụng cần offline bền vững?"}
    D --> E
    E -->|"Có"| F["Repository + local database, refresh policy riêng"]
    E -->|"Không"| G["HTTP caching theo headers/validators"]
    F --> H{"Đang thực hiện ghi nghiệp vụ?"}
    G --> H
    H -->|"Có"| I["Version, idempotency, commit, conflict handling"]
    H -->|"Không"| J["Cache-first/network-first/cache-and-refresh theo UX"]
    I --> K["Kiểm thử account, offline, 304, timeout"]
    J --> K
~~~

Cây quyết định chỉ là khung tư duy. Với endpoint nhạy cảm, chính sách bảo mật có thể cấm cả local persistence hoặc yêu cầu mã hóa/kiểm soát quyền riêng. Không dùng cây như một quy tắc override hợp đồng bảo mật của hệ thống.

## 32. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Coi no-cache nghĩa là không lưu | no-cache chủ yếu yêu cầu revalidation | Dùng no-store khi thật sự muốn không cache |
| Bật OkHttp Cache là có offline-first | Disk cache có thể miss/evict, không giữ queue | Room/repository/durable operations |
| Cache mọi response 200 | Không xét headers, auth, Vary, status | Tuân cacheability rules |
| Ép public,max-age dài cho mọi API | Có thể lộ dữ liệu cá nhân | Chính sách theo endpoint và tài khoản |
| Dùng thời điểm cache hit làm server last update | Cache hit có thể không đi mạng | Tách storedAt/validatedAt/serverUpdatedAt |
| Parse JSON từ 304 | 304 không có body representation | Để cache merge body/metadata |
| Coi ETag là ID bản ghi | ETag biểu diễn version/representation | Dùng entity ID riêng |
| Coi cache GET ETag giải quyết conflict PATCH | Không bảo vệ lost update | If-Match/transaction version |
| Không có Vary cho response theo locale | Cache có thể trả sai bản dịch | Vary đúng contract server |
| Không cô lập cache theo user | Có thể lộ dữ liệu A cho B | Account scope, no-store hoặc bảo vệ thích hợp |
| Response A đến muộn ghi đè state B | Race giữa request | Guard account/locale/request version |
| Cache-only miss báo server 504 | Có thể là response synthetic từ client | Phân loại cache miss đúng |
| Đặt max-age rồi tưởng app tự refresh | TTL không lập lịch network | Repository scheduling theo nhu cầu |
| Dùng stale vô hạn trong tác vụ nguy hiểm | Độ cũ làm sai quyết định | Business max staleness và kiểm tra trước action |
| Bật stale-while-revalidate rồi không test client | Client có thể bỏ qua directive | Test thực tế hoặc implement app-level refresh |
| Chuyển offline là báo Đã đồng bộ | Không có server acknowledgment | Tách local saved/pending/synced |
| Retry POST bằng ID mới sau timeout | Server có thể đã commit | Operation ID/idempotency/reconciliation |
| Chọn TTL bằng cảm tính | Không phù hợp tốc độ thay đổi dữ liệu | Xác định business staleness budget |
| Chỉ test trên một tài khoản và một locale | Không lộ lỗi partition/Vary | Ma trận nhiều account/locale |
| Chỉ đo bytes body, gọi là traffic tổng | Bỏ qua headers/transport | Đo network stack thực tế |
| Xóa HTTP cache rồi tuyên bố đã logout sạch | Vẫn còn DB/memory/file/worker | Data retention/logout policy toàn hệ thống |

## 33. Checklist thiết kế và kiểm thử trước phát hành

- [ ] Mỗi endpoint có chủ sở hữu chính sách cache/refresh rõ ràng.
- [ ] Phân biệt HTTP response cache, memory state và local database.
- [ ] Biết dữ liệu nào công khai, riêng tư, nhạy cảm hoặc không được lưu.
- [ ] Cache-Control, Vary, ETag/Last-Modified được server trả đúng theo contract.
- [ ] Không dùng public cho dữ liệu cá nhân hoặc token.
- [ ] no-cache, no-store, private và max-age được hiểu đúng.
- [ ] Tuổi response xét Age/Date, không reset TTL mỗi lần đọc disk.
- [ ] 304 được xử lý bằng body đã cache và metadata hợp lệ.
- [ ] Có policy network-first/cache-first/cache-and-refresh theo từng tác vụ.
- [ ] Chỉ dùng stale phù hợp HTTP directives và yêu cầu business.
- [ ] HTTP client thực tế được kiểm tra về hỗ trợ các chỉ thị mở rộng.
- [ ] Android OkHttp có một Cache/client lifecycle rõ ràng và Retrofit dùng đúng client.
- [ ] iOS URLSession/URLCache được cấu hình/reuse thích hợp.
- [ ] Cache-only miss có thông điệp phù hợp, không gán lỗi giả cho server.
- [ ] Refresh thất bại không vô tình xóa bản local còn dùng được.
- [ ] UI hiển thị stale/refreshing/error trung thực về dữ liệu.
- [ ] timestamp stored/validated/server update không bị gộp làm một.
- [ ] Mutation có invalidation/revalidation các tài nguyên liên quan.
- [ ] Ghi dữ liệu có concurrency/version check, không dựa vào TTL.
- [ ] Pending sync được lưu bền vững, không giao cho HTTP cache.
- [ ] Retry giao dịch có operation ID/idempotency hoặc đối soát.
- [ ] Logout/account switch tách HTTP cache, DB, memory và request đang chạy.
- [ ] Locale/variant được tách bằng Vary và state guard phù hợp.
- [ ] Ảnh/tệp riêng người dùng được bảo vệ đúng quyền; content-hash assets có policy riêng.
- [ ] Đã test 200/304/cache hit, no-cache/no-store, offline và stale miss.
- [ ] Đã test two-account leak, request race, conflict và process death.
- [ ] Kết quả benchmark nêu bytes/latency từ đo đạc, không ước lượng thành số thực.
- [ ] Log test/analytics không chứa token, phiếu thật hoặc response nhạy cảm.
- [ ] Test chưa chạy được đánh dấu NOT RUN, không báo PASS theo suy đoán.

## 34. Tài liệu tham khảo

Khi triển khai, cần đối chiếu phiên bản HTTP client/OS/backend thực tế. Các URL dưới đây là nguồn kỹ thuật để tra cứu, không phải bằng chứng mọi tính năng mở rộng đã được library hiện tại hỗ trợ.

### Chuẩn HTTP

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cacheability, freshness, Age, validation, Cache-Control và các quy tắc shared/private cache.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): request methods, status codes, validators, conditional requests và 304.
- [RFC 5861 — Stale Controls for HTTP Caches](https://www.rfc-editor.org/rfc/rfc5861): stale-while-revalidate và stale-if-error.
- [RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246): cache-control immutable.
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): giải thích và ví dụ bổ sung, đọc cùng chuẩn gốc.

### Android

- [OkHttp — Cache](https://square.github.io/okhttp/features/caching/): caching behavior và cách quan sát cached/network responses.
- [OkHttp — CacheControl](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cache-control/): các chỉ thị request được hỗ trợ theo phiên bản.
- [Retrofit](https://square.github.io/retrofit/): tích hợp endpoint/DTO/suspend call với OkHttp.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): repository và nguồn dữ liệu.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth và sync.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc cần lên lịch theo điều kiện.

### iOS

- [Apple Developer — URLCache](https://developer.apple.com/documentation/foundation/urlcache): cache memory/disk.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): session/network requests.
- [Apple Developer — URLRequest.CachePolicy](https://developer.apple.com/documentation/foundation/urlrequest/cachepolicy): cache policy của request.
- [Apple Developer — URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration): cấu hình session và cache.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): lựa chọn xử lý background theo contract iOS.

## 35. Kết luận

**Cache HTTP là cơ chế tái sử dụng representation theo quy tắc giao thức, không phải một nút bật để tự động giải quyết offline-first.** Một ứng dụng mobile tốt phải phối hợp:

1. **Đúng cache semantics:** phân biệt fresh/stale, Cache-Control, ETag, Last-Modified, Vary và 304.
2. **Đúng chính sách refresh:** lựa chọn cache-first, network-first hoặc cache-and-refresh theo độ cũ có thể chấp nhận và mức độ rủi ro.
3. **Đúng tầng dữ liệu:** HTTP cache tối ưu truyền tải; repository/database quản lý entity, bản nháp và operation queue bền vững.
4. **Đúng bảo mật:** không trộn cache giữa tài khoản/locale hoặc lưu response nhạy cảm trái policy.
5. **Đúng trạng thái nghiệp vụ:** local commit không đồng nghĩa server sync, timeout không chứng minh rollback, và cached GET không thay thế version check khi ghi.
6. **Đúng kiểm chứng:** test response 200/304, offline cache miss, eviction, refresh race và privacy bằng HTTP stack Android/iOS thực tế.

Trên Android, **OkHttp Cache** kết hợp Retrofit giúp tận dụng HTTP caching khi backend đặt header hợp lý. Trên iOS, **URLSession/URLCache** cung cấp các khả năng tương ứng theo cache policy của nền tảng. Khi tính năng cần hoạt động ngoại tuyến đáng tin cậy, hãy đặt **repository và local storage** làm nền tảng, rồi dùng HTTP cache như một lớp tối ưu hóa có kiểm soát, với thông báo trung thực về độ mới của dữ liệu.
