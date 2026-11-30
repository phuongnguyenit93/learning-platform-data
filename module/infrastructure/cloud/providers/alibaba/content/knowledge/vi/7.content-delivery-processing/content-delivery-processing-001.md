# CDN và mô hình phân phối nội dung từ origin trên Alibaba Cloud

## 1. Vì sao cần CDN?

Giả sử một nền tảng học trực tuyến lưu hình ảnh, CSS, JavaScript, PDF và video bài giảng trên một **origin** đặt tại một Alibaba Cloud region. Khi nhiều học viên ở các khu vực khác nhau truy cập đồng thời, mỗi yêu cầu đều đi về origin có thể gây ra ba vấn đề: **độ trễ cao** do khoảng cách mạng, **tải lớn** lên máy chủ hoặc dịch vụ lưu trữ, và **chi phí truyền dữ liệu** tăng theo lượng truy cập.

**Content Delivery Network (CDN)** là mạng các điểm phục vụ nội dung phân tán theo địa lý. Một CDN có thể lưu bản sao (**cache**) nội dung tại các nút ở gần người dùng, rồi trả lại bản sao đó mà không phải liên tục hỏi origin. Alibaba Cloud cung cấp **Alibaba Cloud CDN** cho bài toán tăng tốc phân phối nội dung; các sản phẩm liên quan như **Dynamic Content Delivery Network (DCDN)** hoặc **Edge Security Acceleration (ESA)** có phạm vi và tính năng khác, cần lựa chọn theo nhu cầu cụ thể.

Bài học thuộc chương **Phân phối và xử lý nội dung** của module **CLOUD_PROVIDERS_ALIBABA**. Kiến thức này bổ trợ việc xây dựng và vận hành hệ thống Alibaba Cloud với ECS, VPC, OSS, cơ sở dữ liệu, container, serverless, bảo mật, giám sát và kiểm soát chi phí.

Sau bài học, người học có thể:

1. Phân biệt **client, DNS, CDN edge, origin, back-to-origin và cache**.
2. Vẽ luồng **cache hit**, **cache miss**, **cache expiry** và **origin fetch**.
3. Lựa chọn origin phù hợp: **OSS, ECS/ACK sau load balancer hoặc một dịch vụ HTTP có sẵn**.
4. Thiết kế tên miền, HTTPS, cache key, TTL, header, truy cập riêng tư và cơ chế làm mới nội dung.
5. Kiểm thử, theo dõi **hit ratio**, latency, tải origin, lỗi, băng thông, chi phí và sự cố.
6. Xây dựng phương án phân phối nội dung cho một ứng dụng Java/Spring Boot an toàn và có khả năng mở rộng.

## 2. Các thành phần của mô hình CDN

### 2.1. Origin là gì?

**Origin server** là nguồn nội dung gốc mà CDN cần truy xuất khi không có bản sao hợp lệ để phục vụ tại edge. Origin có thể là:

- **OSS bucket:** chứa tệp hình ảnh, tài liệu, JavaScript/CSS, gói tải hoặc nội dung tĩnh. Cần thiết kế quyền bucket và truy cập origin an toàn.
- **ECS instance hoặc nhóm ECS sau load balancer:** phục vụ file và HTTP response qua máy chủ do doanh nghiệp vận hành.
- **Ứng dụng trên ACK/SAE hoặc dịch vụ tương tự:** origin có thể là địa chỉ HTTP/HTTPS của ứng dụng, thường được che sau load balancer.
- **Tên miền máy chủ origin khác:** dùng khi đang chuyển đổi hệ thống, tích hợp nền tảng cũ hoặc kết nối một nhà cung cấp khác.

Origin **không nhất thiết là một máy chủ duy nhất**. Nó có thể là nhóm backend, hệ thống lưu trữ hoặc kiến trúc có failover. Khả năng cấu hình nhiều origin, health check, cân bằng tải và failover phụ thuộc dịch vụ CDN, sản phẩm liên quan và gói tính năng đang sử dụng.

### 2.2. Edge, POP và cache

**Edge node** là máy chủ hoặc cụm máy chủ phục vụ nội dung gần người dùng hơn so với origin. **Point of Presence (POP)** là địa điểm hiện diện mạng nơi nhà cung cấp triển khai các thành phần phục vụ truy cập. Nhà cung cấp thường điều phối người dùng đến nút/phân cụm phù hợp qua DNS hoặc hệ thống định tuyến của CDN.

**Cache** là bộ nhớ hoặc không gian lưu trữ bản sao response tại edge. Cache có thể là:

- **Fresh:** bản sao chưa hết hạn theo chính sách TTL.
- **Stale/expired:** bản sao đã hết hạn theo chính sách cache, cần kiểm tra hoặc tải lại trước khi phục vụ, trừ khi có cơ chế stale-serving được cấu hình và hỗ trợ.
- **Miss:** không có bản sao phù hợp với cache key tại nơi xử lý.
- **Bypass:** request được xử lý không dùng cache theo quy tắc cấu hình hoặc đặc tính request.
- **Hit:** bản sao hợp lệ có sẵn, edge có thể phục vụ mà không tải lại từ origin cho yêu cầu đó.

Các thuật ngữ ở đây dùng để xây dựng mô hình tư duy. Header log thể hiện **HIT/MISS/BYPASS** và ý nghĩa chi tiết có thể khác nhau theo nhà cung cấp, sản phẩm hoặc tầng cache.

### 2.3. Sơ đồ tổng thể

~~~mermaid
flowchart LR
    USER["Học viên<br/>Trình duyệt / Ứng dụng"] -->|"1. Tra cứu tên miền"| DNS["DNS"]
    DNS -->|"2. Chọn địa chỉ nút phù hợp"| EDGE["Alibaba Cloud CDN<br/>Edge / Cache"]
    USER -->|"3. HTTPS request"| EDGE
    EDGE --> DECISION{"Bản sao cache<br/>còn hợp lệ?"}
    DECISION -->|"Có: HIT"| USER
    DECISION -->|"Không: MISS / Expired"| ORIGIN["Origin<br/>OSS / ALB / ECS / ACK"]
    ORIGIN -->|"4. Nội dung + Cache-Control / ETag"| EDGE
    EDGE -->|"5. Trả response và lưu cache nếu hợp lệ"| USER
    OBS["Metrics / Logs / Billing"] -.-> EDGE
    OBS -.-> ORIGIN
~~~

*Đây là sơ đồ logic. DNS quyết định nơi client kết nối; nó không tải nội dung. CDN có thể dùng nhiều tầng cache, nhưng người học chỉ cần hiểu hai vai trò: edge phục vụ người dùng và origin chứa nguồn dữ liệu gốc.*

### 2.4. Phân biệt CDN với những thành phần lân cận

| Thành phần | Vấn đề chính giải quyết | Quan hệ với CDN |
| --- | --- | --- |
| **DNS** | Tên miền được phân giải về địa chỉ dịch vụ | Đưa người dùng đến mạng CDN; không tự lưu file |
| **CDN** | Phân phối, cache và giảm độ trễ nội dung | Có thể trả response tại edge hoặc truy xuất origin |
| **Load balancer** | Phân phối request tới backend origin | Được đặt sau CDN để nhận các request cache miss hoặc nội dung không cache |
| **OSS** | Lưu trữ đối tượng nguồn | Là một origin phổ biến cho nội dung tĩnh |
| **ECS/ACK** | Chạy HTTP server và ứng dụng | Có thể cung cấp origin hoặc API riêng |
| **WAF/anti-DDoS** | Bảo vệ trước lưu lượng và hành vi tấn công theo chức năng hỗ trợ | Có thể tích hợp/bổ sung, cần cấu hình sản phẩm tương ứng |
| **Global Accelerator** | Tối ưu đường đi đến dịch vụ gốc trong các tình huống hỗ trợ | Phù hợp nhu cầu khác, không tự thay thế cache CDN |
| **PrivateLink/VPC endpoint** | Kết nối riêng tư tới dịch vụ qua VPC | Giải quyết kết nối private; không phải mạng cache đến người dùng Internet |

Không nên đánh đồng **CDN có TLS** với một hệ thống đã có đầy đủ WAF, bot protection, phân quyền nghiệp vụ hoặc bảo vệ khỏi mọi kiểu tấn công.

## 3. Hành trình request: cache hit, miss và origin fetch

### 3.1. Cache miss lần đầu

Ví dụ trình duyệt yêu cầu:

~~~http
GET /assets/course-cover-v3.webp HTTP/1.1
Host: static.example.com
Accept: image/avif,image/webp,image/*
~~~

Nếu edge chưa có phiên bản phù hợp:

1. Client phân giải **static.example.com**. DNS của domain dẫn về hostname CDN do dịch vụ cung cấp (thường qua CNAME của subdomain).
2. Client thực hiện kết nối HTTPS tới mạng CDN. Edge xử lý TLS và xác định quy tắc của domain/path.
3. CDN tạo **cache key** từ các trường được cấu hình, ví dụ domain và đường dẫn.
4. Edge không tìm thấy bản sao hợp lệ (**MISS**) nên gửi request đến origin theo cấu hình **origin address, origin protocol, port và Host header**.
5. Origin trả nội dung và metadata như **Content-Type, Cache-Control, Last-Modified, ETag** nếu có.
6. CDN quyết định có lưu bản sao, lưu bao lâu theo quy tắc dịch vụ và cấu hình, rồi trả nội dung cho client.
7. Các yêu cầu tiếp theo phù hợp với cùng cache key có thể được phục vụ từ cache khi bản sao còn hợp lệ.

**Back-to-origin** hoặc **origin pull** là bước CDN truy vấn nguồn gốc để lấy nội dung, được thực hiện khi cache miss, cache hết hạn cần làm mới hoặc theo quy trình riêng. Không phải tất cả response đều được cache: chính sách, phương thức HTTP, trạng thái phản hồi, kích thước nội dung, header và giới hạn sản phẩm có thể ảnh hưởng.

### 3.2. Cache hit

Trong lần truy cập sau, nếu cùng cache key và bản sao còn hợp lệ, edge phục vụ trực tiếp nội dung mà **không cần truy vấn origin cho lần đó**. Điều này có thể:

- Giảm RTT từ edge tới origin.
- Giảm số request và băng thông back-to-origin.
- Giúp origin chịu được lưu lượng tăng đột biến đối với nội dung cache được.
- Giảm áp lực lên ECS/ACK và những thành phần nội bộ phục vụ tệp.

**Cache hit không bảo đảm tốc độ thấp tuyệt đối**: DNS, TLS, ISP của người dùng, kích thước file, tình trạng edge và kết nối cuối vẫn ảnh hưởng.

### 3.3. Cache hết hạn và cập nhật

Khi TTL kết thúc, CDN cần kiểm tra/tải lại bản sao theo quy tắc. Tùy sản phẩm/cấu hình, có thể:

- Truy vấn origin và nhận bản nội dung mới.
- Dùng HTTP conditional request với **If-None-Match/ETag** hoặc **If-Modified-Since/Last-Modified** khi cơ chế hỗ trợ, dẫn đến **304 Not Modified** nếu bản cũ vẫn hợp lệ.
- Dùng cơ chế **stale-while-revalidate**, **stale-if-error** hoặc tương đương nếu được sản phẩm và chính sách hỗ trợ; không mặc định mọi domain CDN có những khả năng này.

Việc cập nhật file ở OSS hoặc trên ECS **không nhất thiết khiến tất cả cache edge thay đổi ngay lập tức**. Vì vậy, cache policy và phiên bản URL là thành phần của quy trình triển khai ứng dụng.

### 3.4. Trình tự minh họa

~~~mermaid
sequenceDiagram
    participant B as Trình duyệt học viên
    participant E as CDN Edge
    participant O as OSS / Origin
    B->>E: GET /assets/logo.ab12.webp
    Note over E: Cache key chưa có
    E->>O: Origin fetch
    O-->>E: 200 OK + Content-Type + Cache-Control
    E-->>B: 200 OK, nội dung ảnh
    B->>E: GET /assets/logo.ab12.webp
    Note over E: Cache HIT, TTL còn hiệu lực
    E-->>B: 200 OK, trả từ cache
    Note over E: TTL hết hạn, cần làm mới theo policy
    B->>E: GET /assets/logo.ab12.webp
    E->>O: Kiểm tra / tải lại từ origin
    O-->>E: 304 Not Modified hoặc 200 bản mới
    E-->>B: Response thích hợp
~~~

*Request điều kiện và phản hồi 304 là nhánh minh họa khi origin và sản phẩm CDN hỗ trợ. Trình tự thực tế có thể khác theo nhiều tầng cache và cơ chế làm mới.*

## 4. Cache key, TTL và tính đúng đắn của nội dung

### 4.1. Cache key là gì?

**Cache key** xác định các request có thể sử dụng chung một bản sao. Trực giác thường là:

~~~text
cache_key ≈ scheme + hostname + path + query-related-settings + selected-headers
~~~

Tuy nhiên, **cache key thực tế phụ thuộc cấu hình của sản phẩm**, không phải tất cả trường trên đều được đưa vào theo mặc định. Một số hệ thống có thể có quy tắc bỏ/giữ/sắp xếp tham số URL, biến thể dựa trên header hoặc policy riêng.

Ví dụ:

~~~text
/assets/banner.jpg
/assets/banner.jpg?v=1
/assets/banner.jpg?v=2
/assets/banner.jpg?campaign=abc
~~~

- Nếu bỏ qua tất cả query string, các URL có thể cùng trỏ một cache object; điều này **không phù hợp** khi tham số **v** chọn phiên bản nội dung.
- Nếu mọi tham số đều tạo cache key mới, một tham số theo dõi như **campaign** có thể gây phân mảnh cache, tăng miss và tăng origin traffic.
- Nếu hệ thống phân phối ảnh khác nhau theo **Accept** hoặc biến thể định dạng, phải kiểm tra cách CDN phân biệt các response để không trả sai định dạng cho client.

**Nguyên tắc:** cache key phải phân biệt mọi request có **response khác nhau về nội dung hoặc quyền truy cập**, đồng thời tránh phân biệt các request chỉ khác tham số theo dõi không làm thay đổi nội dung.

### 4.2. TTL và Cache-Control

**Time To Live (TTL)** là khoảng thời gian một bản sao được xem là còn mới theo quy tắc cache. Một số HTTP response header quan trọng:

| Header | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| `Cache-Control: max-age=3600` | Tuổi cache tối đa 3.600 giây đối với cache áp dụng header này | Cần xét quy tắc CDN có override hay không |
| `Cache-Control: public` | Response có thể được chia sẻ ở shared cache theo ngữ nghĩa HTTP | Không dùng cho dữ liệu cá nhân |
| `Cache-Control: private` | Response dành cho cache riêng của client, không cho shared cache | Phù hợp nhiều trang chứa dữ liệu riêng |
| `Cache-Control: no-store` | Không lưu response ở cache | Dùng cho nội dung nhạy cảm, token, API động khi cần |
| `Cache-Control: no-cache` | Có thể lưu nhưng phải tái xác thực trước khi sử dụng lại | **Không đồng nghĩa** với hoàn toàn cấm lưu |
| `s-maxage=...` | TTL dành cho shared cache như CDN nếu hỗ trợ/tuân theo | Có thể khác TTL trình duyệt |
| `ETag`, `Last-Modified` | Metadata hỗ trợ xác thực lại bản sao | Không bảo đảm CDN sẽ luôn dùng conditional request |
| `Vary` | Nêu request header có thể làm thay đổi response | Phải xác minh CDN hỗ trợ các biến thể cần thiết |

Ví dụ response từ origin dành cho asset có **tên file gắn hash**:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
Cache-Control: public, max-age=31536000, immutable
ETag: "build-6d4c2"
~~~

Ở đây TTL rất dài là hợp lý khi **nội dung không bao giờ thay đổi dưới cùng URL**. Nếu cùng tên file bị ghi đè bằng nội dung khác, người dùng có thể tiếp tục nhận bản cũ cho tới khi cache hết hạn hoặc được làm mới.

### 4.3. Ma trận TTL đề xuất cho ứng dụng học tập

| Loại nội dung | Ví dụ URL | Chiến lược mẫu | Rủi ro cần xử lý |
| --- | --- | --- | --- |
| JS/CSS gắn hash build | `/assets/app.6d4c2.js` | TTL dài; đổi URL khi thay nội dung | Giữ asset cũ đủ lâu cho trang HTML cũ |
| Ảnh tĩnh không đổi | `/images/course-cover-v5.webp` | TTL tương đối dài, URL có phiên bản | Cập nhật ảnh cần URL mới hoặc invalidation |
| HTML shell / index | `/index.html` | TTL ngắn hoặc kiểm tra lại theo policy | Không giữ bản HTML trỏ tới asset đã xóa |
| Danh mục khóa học công khai | `/public/catalog.json` | TTL ngắn nếu nghiệp vụ cho phép trễ | Cập nhật học phí/trạng thái phải đúng thời điểm |
| API hồ sơ học viên | `/api/me` | Bypass CDN cache; trả `no-store` phù hợp | Rò rỉ dữ liệu giữa tài khoản |
| API đăng nhập/token | `/auth/*` | Không cache ở shared cache | Lộ thông tin xác thực |
| Tệp học tập riêng tư | `/private/lesson-101.pdf` | Xác thực và phương án phân phối có thời hạn; thiết kế cache riêng | Người không có quyền có thể đoán/chia sẻ URL |
| Video có phân đoạn | `/video/course-x/segment-01.m4s` | Cache nội dung/segment phù hợp, xét quyền | Truy cập riêng tư, Range, phiên bản segment |

Đây là **gợi ý thiết kế**, không phải TTL mặc định của Alibaba Cloud CDN. TTL thật phải theo tốc độ thay đổi, nghĩa vụ cập nhật dữ liệu, cache policy, mức độ phổ biến và hành vi client.

### 4.4. Những trường hợp không nên cache

**Không cache response chứa thông tin cá nhân** như profile, điểm thi, hóa đơn hoặc token khi response phụ thuộc session/cookie/Authorization mà chưa có thiết kế cách ly rõ ràng. Cần đặc biệt thận trọng với:

- Header `Set-Cookie` và cookie xác thực.
- Query `userId`, `tenantId`, `token` hoặc tham số bí mật.
- API GET tưởng là “chỉ đọc” nhưng kết quả khác nhau theo quyền người dùng.
- Response lỗi 401/403, hoặc trang đăng nhập, nếu được lưu làm cache công cộng.
- Redirect có chứa tham số nhạy cảm hoặc đích thay đổi theo người dùng.

**HTTPS chỉ bảo vệ dữ liệu khi truyền, không bảo đảm CDN cache tách dữ liệu theo người dùng.** Cần định nghĩa rõ lớp cache nào được phép lưu và cách kiểm chứng không có cross-user cache leakage.

## 5. Chọn origin trên Alibaba Cloud

### 5.1. OSS làm origin cho nội dung tĩnh

Đây là mô hình phù hợp để phân phối ảnh, tài liệu công khai, mã front-end và nội dung ít thay đổi:

~~~mermaid
flowchart LR
    B["Browser / Mobile"] --> CDN["Alibaba Cloud CDN"]
    CDN -->|"Origin fetch khi MISS"| OSS["OSS Bucket<br/>assets & documents"]
    WEB["CI/CD / Content pipeline"] -->|"Upload phiên bản mới"| OSS
    WEB -. "Đổi URL / purge cần thiết" .-> CDN
    OBS["Metric & Log"] -.-> CDN
~~~

Ưu điểm:

- Origin là object storage, không phụ thuộc vòng đời một ECS.
- Có thể dùng quy tắc cache riêng cho ảnh, JS/CSS, HTML và tệp tải xuống.
- Dễ tích hợp pipeline upload asset từ hệ thống build.
- Có thể kiểm soát quyền thao tác OSS bằng RAM role, bucket policy và cơ chế thích hợp.

Cần quyết định **bucket công cộng hay riêng tư**. Nếu bucket là private, CDN phải có cơ chế **origin authentication/origin access** được dịch vụ hỗ trợ, hoặc một cấu hình được thiết kế để truy xuất nội dung có kiểm soát; không được mặc định CDN có quyền đọc private bucket chỉ vì đã khai báo origin. Cơ chế cấp quyền tới origin phải được kiểm thử với trường hợp không đi qua CDN.

### 5.2. ECS, ACK và load balancer làm origin

Khi nội dung được tạo bởi ứng dụng, có thể dùng:

~~~mermaid
flowchart LR
    USER["Người dùng"] --> CDN["Alibaba Cloud CDN"]
    CDN -->|"MISS / Bypass"| ALB["Load Balancer"]
    subgraph VPC["Alibaba Cloud VPC"]
      ALB --> APP1["Spring Boot A"]
      ALB --> APP2["Spring Boot B"]
      APP1 --> DB[("RDS / dữ liệu nghiệp vụ")]
      APP2 --> DB
    end
~~~

Phù hợp cho các trang công khai được render sẵn, tài nguyên tạo từ backend, ảnh do dịch vụ xử lý hoặc nội dung cần logic origin. Tuy nhiên, không nên cho CDN cache toàn bộ output Spring Boot theo mặc định, vì API có thể phụ thuộc vào cookie, quyền hoặc dữ liệu biến đổi.

Nên tách:

- **`static.example.com`** → CDN → OSS: asset tĩnh có thể cache.
- **`api.example.com`** → API Gateway/ALB/ứng dụng (hoặc dịch vụ tăng tốc động phù hợp) → Spring Boot: request nghiệp vụ có xác thực, quy tắc cache rất chặt.
- **`www.example.com`** → CDN hoặc nền tảng web phù hợp cho tài nguyên công cộng và HTML theo chính sách.

Tách hostname làm đơn giản hóa cấu hình cache, security và quan sát. Một số tổ chức có thể dùng path-based routing trên một hostname nếu sản phẩm hỗ trợ, nhưng vẫn cần kiểm thử từng loại request.

### 5.3. Địa chỉ origin, Host header, HTTPS và kết nối về nguồn

Khi cấu hình origin trên Alibaba Cloud CDN, cần xác định:

| Thiết lập | Câu hỏi phải trả lời |
| --- | --- |
| Origin address | CDN truy vấn FQDN, IP hoặc OSS endpoint nào? |
| Origin type | OSS, domain hay IP? Có giới hạn sản phẩm/region không? |
| Origin protocol | HTTP hay HTTPS; có cần mã hóa tới origin không? |
| Origin port | Dùng cổng nào? Có listener và security rule tương ứng? |
| Origin Host | HTTP `Host` header cần là tên CDN hay tên host của origin? |
| TLS SNI/certificate | Chứng chỉ của origin phải khớp tên nào? |
| Timeout/retry | Khi origin chậm/hỏng, edge xử lý trong bao lâu và retry thế nào? |
| Multiple origins/failover | Có cấu hình được và có thực sự chạy thử quá trình chuyển đổi không? |

Cụ thể, nếu cấu hình CDN dùng **`static.example.com`** nhưng origin server nhận virtual host **`origin.internal.example.com`**, backend có thể trả **404**, redirect sai hoặc TLS lỗi khi Host/SNI không phù hợp. Cần cấu hình và thử rõ hành vi **origin Host** và xác minh hostname certificate theo cơ chế dịch vụ, không bỏ kiểm tra TLS để che lỗi.

### 5.4. Ngăn truy cập vòng qua CDN

Nếu origin có public endpoint, client có thể truy cập trực tiếp khi biết địa chỉ và bỏ qua các kiểm soát ở CDN. Các biện pháp tùy loại origin:

- Với OSS private, sử dụng cơ chế **CDN origin access** được hỗ trợ, giữ bucket policy giới hạn và kiểm thử direct URL bị từ chối.
- Với ECS/ALB làm origin, đánh giá network access controls, danh sách IP back-to-origin chính thức nếu được duy trì và cập nhật, xác thực origin request bằng secret/header có quản lý hoặc mTLS nếu nền tảng hỗ trợ.
- Không dùng một header bí mật hard-code ở client để “bảo vệ” origin: client có thể bị quan sát hoặc bắt chước.
- Thực hiện WAF/rate limiting và xác thực ứng dụng theo phạm vi rủi ro; CDN cache không thay thế các lớp này.
- Giới hạn RAM của người chỉnh sửa DNS, CDN domain, origin, bucket policy và certificate.

**Lưu ý:** IP của nút CDN/back-to-origin có thể thay đổi; không nên tự hard-code một danh sách cũ rồi coi là giải pháp cố định. Cần theo đúng tài liệu cập nhật và khả năng của sản phẩm.

## 6. Tên miền, DNS và HTTPS

### 6.1. Cấu hình tên miền phân phối

Một quy trình phổ biến:

1. Chuẩn bị origin và xác minh nội dung truy cập được theo cơ chế cho phép.
2. Thêm một **accelerated domain name** vào Alibaba Cloud CDN, ví dụ **`static.example.com`**.
3. Khai báo origin (OSS, domain hoặc IP), origin protocol và các chính sách ban đầu.
4. Cấu hình HTTPS certificate hợp lệ cho hostname mà client sử dụng.
5. Nhận **CNAME target** do CDN cấp cho accelerated domain.
6. Trên hệ thống DNS quản lý domain, tạo CNAME của **`static.example.com`** tới target được cung cấp.
7. Chờ DNS cập nhật theo TTL/thực tế resolver, rồi kiểm tra từ nhiều mạng.
8. Bật logging, monitoring, policy cache, bảo vệ nguồn và kiểm thử trước khi chuyển tải lớn.

Tên CNAME target, cách xác minh domain, chứng chỉ và thời gian có hiệu lực **phụ thuộc console và region/product hiện hành**. Không tự chế tạo một target giống tên CDN để đưa vào DNS thật.

### 6.2. DNS không phải đường truyền nội dung

~~~mermaid
sequenceDiagram
    participant Browser as Client
    participant DNS as Recursive DNS
    participant CDN as CDN Edge
    participant Origin as OSS / ECS Origin
    Browser->>DNS: Tra static.example.com
    DNS-->>Browser: DNS/CNAME resolution tới edge phù hợp
    Browser->>CDN: HTTPS GET /assets/app.js
    alt Cache hit
        CDN-->>Browser: Trả bản sao hợp lệ
    else Cache miss
        CDN->>Origin: Fetch từ origin
        Origin-->>CDN: Nội dung
        CDN-->>Browser: Response
    end
~~~

Trong luồng thông thường, DNS trả kết quả định tuyến, còn nội dung HTTP/HTTPS đi giữa client ↔ CDN ↔ origin. Khi thay đổi CNAME, cần tính tới DNS cache của resolver và client; không có bảo đảm mọi người dùng đổi điểm truy cập ngay tức thì.

### 6.3. Subdomain và apex domain

CNAME thường phù hợp với một **subdomain**, chẳng hạn `static.example.com`. DNS zone apex (`example.com`) thường có các bản ghi bắt buộc và không thể đặt CNAME theo cùng cách với subdomain trong DNS chuẩn. Một số nhà cung cấp DNS hỗ trợ **ALIAS/ANAME/CNAME flattening** hoặc giải pháp tương tự; cần kiểm tra khả năng của DNS provider và yêu cầu CDN trước khi triển khai tại apex.

### 6.4. HTTPS và chứng chỉ

Dùng HTTPS từ client đến CDN để bảo vệ kết nối. Nếu CDN truy vấn origin bằng HTTP, **đoạn CDN → origin vẫn không được TLS bảo vệ**, ngay cả khi client thấy biểu tượng ổ khóa. Với dữ liệu cần bảo mật, nên đánh giá **HTTPS back-to-origin** khi được hỗ trợ và xác minh chứng chỉ, SNI, cipher/protocol phù hợp.

Kiểm thử:

- Domain ở thanh địa chỉ đúng với chứng chỉ.
- Redirect HTTP → HTTPS theo chính sách.
- Certificate chain và thời hạn hiệu lực hợp lệ.
- Origin TLS hoạt động sau khi CDN đặt Host/SNI như cấu hình.
- Các nội dung nhúng không gây **mixed content**.
- Hành vi khi gia hạn/đổi certificate không làm gián đoạn request.

Không đặt mật khẩu, access token hay AccessKey trong một URL public rồi dựa vào HTTPS để xem chúng an toàn: URL còn có thể xuất hiện ở log, referer, cache key và lịch sử truy cập.

## 7. Quản lý cache khi triển khai phiên bản nội dung mới

### 7.1. Hai chiến lược cập nhật

**Chiến lược A: tên file bất biến có hash.**

~~~text
/app.js                 (không khuyến khích cache quá dài nếu ghi đè thường xuyên)
/assets/app.6d4c2.js    (mỗi build thay hash khi nội dung thay đổi)
/assets/app.b72a1.js    (phiên bản build sau)
/index.html             (trả tham chiếu tới build hiện hành)
~~~

Lợi ích: asset cũ vẫn có thể phục vụ cho client còn dùng HTML cũ; asset mới có URL mới và CDN xem như đối tượng cache mới. Index HTML cần chính sách cập nhật nhanh. Cần giữ asset cũ đủ lâu cho client đang mở trang, offline cache hoặc các phiên bản ứng dụng còn sử dụng chúng.

**Chiến lược B: cùng URL nhưng nội dung thay đổi.**

~~~text
/images/home-banner.jpg  (ghi đè tệp cùng tên)
~~~

Khi thay nội dung, cần chấp nhận thời gian TTL còn hiệu lực hoặc dùng **cache refresh/purge** tương ứng để xóa/đánh dấu không hợp lệ bản cũ. Cách này có thể gây tải origin đột biến nếu nhiều nút đồng thời fetch bản mới.

Trong đa số pipeline front-end, **URL có hash và TTL dài** giảm nhu cầu purge trên diện rộng. Với tài nguyên bắt buộc giữ URL ổn định, hãy có quy trình làm mới cache có kiểm thử.

### 7.2. Purge và prefetch khác nhau

| Thao tác | Mục tiêu | Điều cần cân nhắc |
| --- | --- | --- |
| **Purge/refresh cache** | Loại bỏ hoặc làm mất hiệu lực bản cache cũ để yêu cầu mới cần lấy nguồn hợp lệ | Có thời gian thực thi, hạn mức API, có thể tăng đột biến origin fetch |
| **Prefetch / preheat** | Chủ động nạp nội dung từ origin đến cache trước khi người dùng truy cập | Tốn băng thông origin và có thể bị tính phí; nên áp dụng theo hot assets |
| **Đổi URL bằng version/hash** | Tạo đối tượng cache mới theo tên bất biến | Cần cập nhật HTML/manifest và giữ tài nguyên cũ hợp lý |
| **Giảm TTL** | Rút ngắn thời gian sử dụng bản cache | Tăng số lần phải kiểm tra hoặc tải lại từ origin |

Tên gọi, phạm vi **URL purge/directory purge**, tốc độ hiệu lực và hạn mức phụ thuộc dịch vụ. Không giả định purge một URL sẽ ngay lập tức xóa mọi bản sao trong mọi hệ thống cache, browser và mạng trung gian.

### 7.3. Quy trình release an toàn

Giả sử pipeline phát hành một giao diện Spring Boot/SPA mới:

1. Build frontend tạo asset có hash; kiểm tra nội dung và metadata.
2. Upload asset mới lên OSS; xác minh fetch theo đường origin được phép.
3. Nếu cần, prefetch những tài nguyên lớn/phổ biến theo ngưỡng vận hành.
4. Triển khai HTML/manifest tham chiếu đến asset mới, với TTL ngắn hoặc có kiểm tra lại.
5. Kiểm thử trên domain CDN từ nhiều vùng/mạng: asset tồn tại, HTTPS hợp lệ, không lỗi 404, định dạng MIME đúng.
6. Quan sát CDN hit ratio, lỗi back-to-origin và tải origin.
7. Nếu rollback, đưa HTML/manifest về phiên bản trước; đảm bảo asset cũ chưa bị xóa.
8. Chỉ dọn asset không còn dùng sau thời gian giữ phù hợp.

### 7.4. Sai lầm khi purge

- Purge toàn bộ domain cho một ảnh vừa cập nhật có thể làm origin tải tăng mạnh.
- Chỉ upload asset mới nhưng HTML cũ vẫn cache khiến người dùng không thấy bản cập nhật.
- Xóa asset cũ ngay sau release làm ứng dụng đang mở tab trước đó gặp 404.
- Không xét browser cache: dù CDN đã purge, browser vẫn có thể giữ bản cũ theo TTL của response.
- Ghi đè `index.html` và `app.js` cùng lúc mà không có thứ tự phát hành rõ, dẫn đến HTML tham chiếu tài nguyên chưa tồn tại.

## 8. Bảo mật nội dung phân phối qua CDN

### 8.1. Nội dung công cộng và nội dung có quyền

Một CDN có thể phân phối rất tốt tài nguyên **công khai và dùng chung**, nhưng một kho tài liệu học có thể chứa giáo trình trả phí hoặc tài liệu chỉ dành cho học viên đã đăng ký. Cần phân loại:

| Nội dung | Có thể cache dùng chung? | Biện pháp phù hợp |
| --- | --- | --- |
| Logo, CSS, JS public | Có | Cache key/TTL và HTTPS hợp lý |
| Ảnh bìa khóa học public | Thường có | Version URL, chống hotlink nếu cần |
| PDF giới thiệu công khai | Có, khi chính sách cho phép | Kiểm soát nguồn và truy cập |
| Video học trả phí | Có thể, **nếu** cơ chế cấp quyền edge/URL được thiết kế chính xác | URL/token có hạn, quản lý khóa, kiểm thử hết hạn/chia sẻ |
| Điểm thi, hồ sơ học viên | Không cache chung | Authn/Authz ở backend, `no-store` hoặc bypass |
| API nhận token đăng nhập | Không | Chặn cache, chống ghi log dữ liệu nhạy cảm |
| Báo cáo riêng theo tenant | Chỉ khi thiết kế isolation được chứng minh | Thường nên bypass nếu chưa có yêu cầu/cache partition tin cậy |

### 8.2. Signed URL và signed cookie

Một số dịch vụ hỗ trợ **URL authentication/token signing** để hạn chế ai có thể yêu cầu nội dung trong một khoảng thời gian. Quy trình khái niệm:

~~~mermaid
sequenceDiagram
    participant Student as Học viên
    participant API as Spring Boot API
    participant CDN as CDN Edge
    participant Origin as OSS / Origin
    Student->>API: Xin link tài liệu (đã đăng nhập)
    API->>API: Kiểm tra quyền học viên/khóa học
    API-->>Student: URL được ký, có hạn sử dụng
    Student->>CDN: GET tài liệu kèm chữ ký
    CDN->>CDN: Kiểm tra token / hạn dùng theo cấu hình
    alt Token hợp lệ
        CDN->>Origin: Fetch nếu không có cache hợp lệ
        Origin-->>CDN: File
        CDN-->>Student: File
    else Token không hợp lệ
        CDN-->>Student: Từ chối
    end
~~~

**Điểm bắt buộc:** phương án chỉ đúng nếu **CDN kiểm tra token trước khi trả cache hit**, không để token sai truy cập lại bản cache có sẵn. Cần kiểm tra cách token tương tác với cache key, phạm vi URL, thời gian hết hạn, bí mật ký, clock skew và khả năng thu hồi.

Không tự động hiểu rằng **signed OSS URL** và **URL authentication của CDN** là cùng một cơ chế. Một URL do OSS ký có thể không hợp lệ khi thay host sang CDN nếu chuỗi ký/canonical request thay đổi. Hãy dùng cơ chế được sản phẩm và SDK hỗ trợ thay vì tự ghép query token.

### 8.3. Hotlink protection, giới hạn tải và bảo vệ origin

- **Referer allowlist/denylist** có thể giảm việc website khác nhúng ảnh, nhưng header Referer có thể thiếu/giả mạo; không dùng để bảo vệ dữ liệu nhạy cảm.
- **URL authentication** thích hợp hơn khi tài nguyên cần giới hạn thời gian/khách truy cập, nếu sản phẩm hỗ trợ đúng yêu cầu.
- **Rate limiting/bot protection/WAF** cần xem hỗ trợ theo dịch vụ và kiến trúc; không coi các tính năng này mặc định nằm trong mọi gói CDN.
- **Origin shielding/giảm back-to-origin** qua cache và kiến trúc phù hợp có thể giảm tải; origin vẫn cần dự phòng cho lúc nhiều miss.
- **DDoS** có nhiều lớp. Cần xác định khả năng của sản phẩm CDN và dịch vụ bảo vệ chuyên dụng, không tuyên bố CDN loại bỏ mọi kiểu tấn công.

### 8.4. Quản trị DNS, certificate và log

Các vai trò chỉnh sửa DNS, CDN configuration, TLS certificate, OSS bucket policy và pipeline deploy đều có thể làm thay đổi nội dung người dùng nhận. Nên áp dụng:

- RAM role/user với quyền tối thiểu và MFA cho thao tác quản trị nhạy cảm.
- Quy trình review thay đổi origin, cache rule, token signing secret và TLS.
- Đặt secret tại dịch vụ quản lý bí mật phù hợp; không commit AccessKey vào mã Java hoặc cấu hình build.
- Audit trail cho thay đổi cấu hình, phát hành nội dung và thao tác purge.
- Lọc token/cookie và dữ liệu cá nhân khỏi log CDN/origin; kiểm soát retention và quyền đọc log.
- Xác định nghĩa vụ về lưu trữ dữ liệu, vùng phân phối và điều kiện kinh doanh nếu phục vụ người dùng đa khu vực hoặc tại Trung Quốc đại lục.

## 9. Hiệu năng: đo điều gì và tại đâu?

### 9.1. Các chỉ số quan trọng

| Chỉ số | Ý nghĩa | Tại sao cần |
| --- | --- | --- |
| **Request hit ratio** | Phần request được phục vụ từ cache trên tổng request có xét chính sách đo | Đánh giá hiệu quả cache theo số yêu cầu |
| **Byte hit ratio** | Tỷ lệ byte phân phối từ cache so với tổng byte phục vụ theo định nghĩa đo | Phản ánh tải thực tế của nội dung lớn |
| **Back-to-origin requests** | Số request CDN gửi tới origin | Liên quan CPU, IOPS, request fee và giới hạn origin |
| **Back-to-origin bandwidth/traffic** | Lưu lượng giữa CDN và origin | Phát hiện hiệu quả cache và chi phí truyền dữ liệu |
| **Edge traffic / bandwidth** | Dữ liệu phục vụ đến client và tốc độ đỉnh | Dự toán hóa đơn, capacity và burst |
| **TTFB (Time To First Byte)** | Thời gian đến byte phản hồi đầu tiên | Hỗ trợ tách độ trễ mạng và xử lý ban đầu |
| **p50/p95/p99 latency** | Phân vị thời gian request | Bắt vấn đề đuôi chậm, không chỉ trung bình |
| **4xx/5xx error rate** | Tỷ lệ response lỗi | Phân biệt lỗi cấu hình, quyền và origin |
| **Cache freshness** | Nội dung có đúng phiên bản kỳ vọng? | Tránh hiển thị file cũ dù latency thấp |
| **Origin availability** | Origin có còn phục vụ khi cache miss? | Hệ thống vẫn cần nguồn khi cache không có bản |
| **Cost per GB / request** | Chi phí trên lượng phân phối | Đánh giá thay đổi cache và lưu lượng |

### 9.2. Công thức tính hit ratio

~~~text
Request hit ratio (%) =
  số request phục vụ từ cache / tổng request được phân loại trong mẫu × 100

Ví dụ giả định:
  1.000.000 GET requests
  900.000 HIT
  100.000 MISS / không HIT
  -> Request hit ratio = 90%
~~~

Với nội dung kích thước trung bình **0,2 MB thập phân/response** và cùng kích thước giữa hit/miss, tổng phân phối xấp xỉ **200 GB**. Nếu mọi miss tải về toàn bộ response, origin có thể phải cung cấp khoảng **20 GB**. Đây là phép tính **đơn giản hóa**: response có kích thước khác nhau, 304, Range, nén, nhiều tầng cache, request không cache và cách đo của CDN có thể thay đổi kết quả.

Một website có **request hit ratio cao** nhưng **byte hit ratio thấp** nếu những request bị miss chủ yếu là video/file lớn. Cần quan sát cả hai chỉ số.

### 9.3. TTFB và thời gian tải

Tốc độ trải nghiệm thực gồm:

~~~text
T_total ≈ T_DNS + T_TCP/TLS + T_request + T_first_byte
          + T_download + T_render_or_processing
~~~

Các thành phần có thể chồng lấn tùy công cụ đo; không cộng các mốc thời gian tích lũy của `curl` hoặc trình duyệt nếu chúng không phải khoảng độc lập.

CDN giảm độ trễ hữu ích nhất khi **origin ở xa, nội dung được tái sử dụng và cache hit**. Với file nhỏ nhưng API gọi nhiều lần đồng bộ, tối ưu ứng dụng và dữ liệu có thể quan trọng hơn việc chỉ bật CDN.

### 9.4. Tối ưu theo loại nội dung

**Ảnh:** định dạng phù hợp như WebP/AVIF khi client hỗ trợ, kích thước phù hợp màn hình, tối ưu chất lượng, tránh tạo số biến thể không kiểm soát làm phân mảnh cache.

**JavaScript/CSS:** minify/bundle hợp lý, asset immutable với hash, nén Brotli/Gzip khi được hỗ trợ, kiểm tra Content-Encoding và Content-Type.

**Tài liệu PDF:** cân nhắc kích thước file, Range requests, watermark/bảo vệ quyền và khả năng tải tiếp. Không cache tài liệu riêng tư nếu chưa thiết kế chính sách truy cập đúng.

**Video:** đánh giá streaming phân đoạn HLS/DASH, CDN support, auth/DRM nếu cần, Range requests, bitrate và lưu lượng cao. Không giả định CDN thường tự động mã hóa/chuyển mã video; đó là pipeline xử lý nội dung riêng hoặc tính năng được hỗ trợ theo sản phẩm.

**HTML/API:** cân nhắc TTL ngắn, cache có điều kiện hoặc bypass; kiểm thử ngữ nghĩa Authorization/Cookie và thông tin theo người dùng.

## 10. Đo và kiểm thử trong môi trường thực hành

### 10.1. Kiểm tra DNS và HTTPS

Sau khi cấu hình domain CDN và đợi DNS cập nhật:

~~~bash
# Ví dụ, thay bằng accelerated domain do bạn quản lý.
nslookup static.example.com

# Kiểm tra các response header.
curl --head --silent --show-error --location \
  https://static.example.com/assets/logo-v3.webp

# Kiểm tra status, TCP/TLS, TTFB và tổng thời gian.
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://static.example.com/assets/logo-v3.webp
~~~

Tên **static.example.com** và URL chỉ là ví dụ. Các mốc `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` của curl là mốc tích lũy từ khi bắt đầu request; không được cộng chúng như các độ trễ độc lập.

### 10.2. So sánh cache miss và hit

Trong môi trường thử nghiệm có quyền kiểm soát:

1. Upload một asset mới với tên chưa dùng, ví dụ `/assets/bench-2026-11.webp`.
2. Đảm bảo cache rule cho URL này cho phép lưu bản sao.
3. Gửi một request đầu tiên từ client kiểm thử; ghi response status, bytes, TTFB, các header cache nếu có.
4. Gửi nhiều request tiếp theo từ **cùng mạng và khoảng thời gian ngắn**; ghi số liệu.
5. So sánh với log/metric CDN để xác định request nào HIT/MISS.
6. Đối chiếu origin access log/OSS request nếu được bật để xem request back-to-origin.
7. Lặp lại từ khu vực khác nếu có môi trường đo tương đương; không mặc định hai client được điều phối đến cùng cache node.

**Lưu ý:** Header như `Age`, `Via`, `X-Cache` hoặc biến thể do nhà cung cấp định nghĩa có thể xuất hiện nhưng không phải tiêu chuẩn bắt buộc ở mọi sản phẩm và cấu hình. Không suy luận “không có X-Cache = CDN không hoạt động” nếu chưa xem log/metric chính thức.

### 10.3. Kiểm tra tính đúng sau cập nhật

Một bài kiểm tra versioning:

~~~text
A. Upload /assets/app.v1.js, cho phép cache phù hợp.
B. Tải URL v1 qua CDN; lưu checksum/version.
C. Upload /assets/app.v2.js.
D. Cập nhật index.html dùng URL v2.
E. Tải lại index.html và kiểm tra tham chiếu v2.
F. Tải v2, so checksum mới.
G. Tải v1: nếu được giữ lại, vẫn hoạt động cho client cũ.
H. Sau rollback, index.html trỏ lại v1 và không xảy ra 404.
~~~

Nếu dùng cùng URL bị ghi đè, thêm phép thử purge và quan sát thời gian cache có hiệu lực. Chỉ kiểm tra một lần từ một client chưa chứng minh tất cả edge node đã cập nhật.

### 10.4. Ma trận kiểm thử

| Kiểm thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| DNS | Tra accelerated domain | Đi qua target CDN theo cấu hình |
| HTTPS | Truy cập từ trình duyệt và curl | Chứng chỉ hợp lệ, không mixed content |
| Cache hit | Lặp GET asset công cộng | Hit ratio tăng sau warm-up theo quy tắc |
| Origin miss | GET URL mới | CDN lấy được file từ origin hợp lệ |
| File not found | GET key không tồn tại | Response lỗi đúng; không cache lỗi quá lâu ngoài chính sách |
| Private OSS | Truy cập trực tiếp origin không được cấp quyền | Bị từ chối; CDN vẫn phục vụ theo cơ chế xác thực origin |
| Auth nội dung | URL token hợp lệ / quá hạn / sai chữ ký | Chỉ quyền hợp lệ mới được phép |
| User-specific API | Hai người dùng truy cập API riêng | Không nhận dữ liệu của nhau qua cache |
| Cache release | Đổi URL asset và HTML | Phiên bản mới đúng; rollback không 404 |
| Origin unavailable | Chặn origin trong môi trường test | Quan sát cache hit/miss, timeout và hành vi lỗi có kiểm soát |
| Regional testing | Đo ở nhiều mạng/vị trí | Biết sự khác biệt routing và tải nội dung |
| Billing | Tổng hợp traffic edge và back-to-origin | Có số liệu cho dự toán/alert |

Không thử xóa, làm nghẽn hoặc chặn origin production nếu không có môi trường và quy trình phù hợp. Khi thử cache theo người dùng, dùng **tài khoản kiểm thử** và dữ liệu giả.

## 11. Quan sát và xử lý sự cố CDN

### 11.1. Theo dõi cả CDN lẫn origin

CDN chỉ là một phần của đường request. Hệ thống giám sát nên có ba góc nhìn:

1. **Client-side:** Real User Monitoring hoặc phép đo trình duyệt; DNS, TLS, TTFB, lỗi mạng, thời gian tải ảnh/JS/video.
2. **CDN-side:** request, hit/miss, byte hit ratio, 4xx/5xx, băng thông/traffic, origin fetch, trạng thái domain và certificate.
3. **Origin-side:** OSS request/traffic hoặc ECS/ACK/ALB health, CPU, memory, RPS, error rate, latency, logs và database nếu có.

Trên Alibaba Cloud, có thể kết hợp khả năng thống kê của CDN, **CloudMonitor**, log dịch vụ và công cụ phân tích phù hợp. Tên metric, phạm vi export log, cách tích hợp Simple Log Service và biểu đồ có thể khác nhau theo sản phẩm/gói. Cần xác nhận tại tài khoản thực tế.

### 11.2. Triệu chứng và hướng điều tra

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Domain không đi qua CDN | CNAME thiếu/sai, DNS chưa cập nhật | Kiểm tra target được console cung cấp, DNS authoritative và resolver |
| SSL báo lỗi | Certificate thiếu/hết hạn, hostname mismatch | Sửa cert ở CDN; kiểm tra TLS tới origin |
| Request đầu tiên chậm, lần sau nhanh | Cache miss rồi hit | Đánh giá TTL, prefetch và origin latency |
| Luôn MISS với asset tĩnh | Cache rule không phù hợp, query key phân mảnh, response no-store, file quá lớn hoặc không hỗ trợ cache | Xem cấu hình, header, metric và log |
| Tải bản cũ sau release | TTL dài, browser cache, chưa đổi URL/purge | Kiểm tra cache key, hash/manifest, invalidation |
| Một nhóm client nhận ảnh sai phiên bản | Cache key bỏ tham số có ý nghĩa hoặc biến thể header | Sửa key và purge những entry bị ảnh hưởng |
| CDN trả 403 | Origin private không cấu hình origin access; token/whitelist/WAF chặn | Xác định lỗi ở edge hay origin, kiểm tra auth & audit |
| CDN trả 404 dù OSS có file | Sai object key, origin Host, URI rewrite, case-sensitive path | So path tới origin và quyền object |
| 502/503/504 tăng | Origin quá tải, timeout, TLS back-to-origin, LB/backend lỗi | Kiểm tra back-to-origin latency, health và log |
| Origin load tăng đột ngột | Purge toàn domain, TTL quá ngắn, cache fragmentation, DDoS, hot object mới | So sánh hit ratio, cache rule, traffic và hành vi purge |
| Chi phí CDN tăng | Lưu lượng edge tăng, nhiều response lớn, băng thông đỉnh, dịch vụ phụ trợ | Xem billing, region, CDN traffic và origin egress |
| API riêng bị cache | Cấu hình cache quá rộng hoặc sai phân vùng | Ngừng cache, thu hồi nếu cần, xử lý dữ liệu rò rỉ theo quy trình |

### 11.3. Xử lý từ cấu hình đến ứng dụng

Một quy trình gỡ lỗi hợp lý:

1. **Xác định URL, phương thức, hostname, client region, thời điểm và response status**; không ghi token vào ticket.
2. **Kiểm tra DNS và TLS** của accelerated domain.
3. **Kiểm tra cache policy**: key, TTL, kiểu nội dung, HTTP status có thể cache, query/header/cookie.
4. **Phân biệt lỗi do edge và lỗi do origin** qua thông tin request, CDN logs, origin logs và thử origin trực tiếp bằng đường được phép.
5. **Kiểm tra truy cập origin**, Host/SNI, path rewrite, certificate, RAM/bucket policy.
6. **Kiểm tra lưu lượng và khả năng chịu tải origin** khi có hàng loạt miss.
7. **Áp dụng thay đổi có phạm vi nhỏ nhất**, theo dõi hit ratio, lỗi, latency và chi phí trước/sau.
8. **Ghi lại kết quả**, cập nhật cấu hình hạ tầng bằng quy trình được kiểm soát để tránh tái phát.

Không mở public bucket hoặc tắt authentication như “cách thử nhanh” trên tài nguyên thật. Nếu cần cô lập lỗi 403, dùng bucket/object thử nghiệm hoặc danh tính được cấp quyền có chủ đích.

## 12. Khả dụng, giới hạn và dự toán chi phí

### 12.1. CDN không thay thế kiến trúc HA của origin

Một hệ thống có nhiều edge node vẫn có thể lỗi nếu:

- Tệp cần thiết không tồn tại tại origin.
- Origin bị lỗi khi nội dung cache miss hoặc hết hạn.
- Load balancer nhận route sai, backend Spring Boot không khỏe hoặc database gián đoạn.
- DNS/certificate sai khiến client không kết nối được dù cache đang chứa nội dung.
- Policy hoặc token signing sai chặn toàn bộ truy cập.
- Purge quy mô lớn khiến origin bị tải đột biến.

Nếu dịch vụ yêu cầu khả dụng cao, cần kết hợp **origin HA**, monitoring, sao lưu/khôi phục OSS/dữ liệu, rollback release và khả năng chuyển origin theo sản phẩm hỗ trợ. Không suy luận từ việc “CDN có nhiều POP” rằng toàn bộ ứng dụng đạt RTO/RPO mong muốn.

### 12.2. Những khoản chi phí cần xem

Tùy sản phẩm, khu vực phục vụ, phương thức tính phí và cấu hình, chi phí có thể gồm:

| Nguồn chi phí | Ví dụ |
| --- | --- |
| Dữ liệu CDN phân phối tới client | GB traffic được tính phí theo khu vực hoặc cách tính hiện hành |
| Băng thông CDN | Nếu dùng phương án billing dựa trên peak/commit theo gói |
| HTTPS và request hoặc tính năng bổ sung | Kiểm tra biểu phí từng sản phẩm/gói |
| Lưu lượng CDN tải từ origin | Request/GB back-to-origin, egress của OSS/ECS hoặc dịch vụ nguồn nếu áp dụng |
| OSS | Lưu trữ, request, data transfer và tùy chọn theo cấu hình |
| Origin compute/load balancer | ECS/ACK, ALB/NLB, DB, observability |
| Bảo mật | WAF, anti-DDoS, token/auth hoặc sản phẩm liên quan nếu tính phí riêng |
| Log, lưu trữ và phân tích | Export log, retention, Simple Log Service/CloudMonitor theo dịch vụ |
| Vận hành và thay đổi | Release, purge/preheat, xử lý sự cố, quản trị certificate |

**CDN có thể giảm tải và phí origin**, nhưng không mặc định tổng chi phí thấp hơn phục vụ trực tiếp. Phí CDN đến người dùng có thể tăng theo lượng truy cập; giá còn phụ thuộc khu vực địa lý, sản phẩm và phương thức billing. Cần dự toán toàn bộ luồng.

### 12.3. Ví dụ ngân sách đơn giản

Giả sử ứng dụng phân phối nội dung tĩnh **300 GB/tháng** đến client, với request hit ratio tương đối cao. Phần tải ngược về origin là **25 GB/tháng** theo metric thực tế.

~~~text
Cost_month (khung phân tích)
  = CDN delivery charges (300 GB / peak bandwidth / gói đã chọn)
  + origin request and origin transfer charges (25 GB, số request)
  + OSS storage/request or ECS/ALB expenses
  + HTTPS/security/logging/add-on charges (nếu có)
~~~

Không điền đơn giá giả khi chưa biết sản phẩm, region, gói và thời điểm sử dụng. Nếu nội dung video làm phân phối tăng lên vài TB/tháng, cần đo riêng **byte hit ratio**, khu vực người xem, thói quen streaming và thời điểm peak.

### 12.4. Bảo vệ chi phí và ngân sách

- Gắn nhãn tài nguyên và phân biệt hostname môi trường test/prod.
- Quan sát lưu lượng edge và origin, đặc biệt sau khi thay cache policy hoặc purge.
- Đặt cảnh báo ngân sách theo phương thức billing thực tế.
- Chống request lạm dụng bằng cơ chế security được hỗ trợ; tránh public link không kiểm soát tới tệp rất lớn.
- Dùng versioning và cache hợp lý để tránh tải lại object không đổi.
- Rà soát log retention; giữ đủ dữ liệu điều tra và tuân thủ, không kéo dài vô hạn.
- Có quy trình tắt domain CDN, DNS và credential không còn sử dụng khi dự án kết thúc.

## 13. Bài thực hành tổng hợp: Spring Boot + OSS + Alibaba Cloud CDN

### 13.1. Đề bài

Nhóm phát triển một nền tảng học trực tuyến có:

- **API Spring Boot** chạy trên ECS/ACK, quản lý khóa học và quyền học viên.
- **OSS** lưu hình ảnh bìa, CSS/JavaScript và tệp tài liệu.
- Học viên truy cập từ nhiều khu vực, cần thời gian tải tài nguyên nhanh.
- Nội dung công khai có thể cache; tệp dành cho người mua khóa học cần kiểm tra quyền.
- Đội vận hành muốn giảm request về origin, có khả năng rollback và theo dõi chi phí.

Thiết kế nên tách **nội dung công cộng** khỏi **API nghiệp vụ và tài liệu riêng tư**.

### 13.2. Sơ đồ kiến trúc đề xuất

~~~mermaid
flowchart TB
    USER["Web / Mobile học viên"] --> DNS["DNS"]
    DNS --> STATIC["static.example.com"]
    DNS --> API["api.example.com"]
    STATIC --> CDN["Alibaba Cloud CDN"]
    CDN --> OSS["OSS: public assets<br/>bucket origin được bảo vệ"]
    API --> LB["ALB / API entry"]
    subgraph VPC["VPC Alibaba Cloud"]
      LB --> SB1["Spring Boot service A"]
      LB --> SB2["Spring Boot service B"]
      SB1 --> DB[("RDS / dữ liệu khóa học")]
      SB2 --> DB
    end
    SB1 -->|"Quản lý upload/metadata qua quyền phù hợp"| OSS
    SB2 -->|"Kiểm tra quyền học viên"| DB
    AUDIT["Monitoring / Logs / Billing"] -.-> CDN
    AUDIT -.-> LB
~~~

*Để phân phối **tài liệu riêng tư**, cần một đường riêng: backend xác thực học viên rồi cấp cách truy cập có hạn phù hợp với cơ chế URL authentication/CDN và quyền OSS. Sơ đồ tĩnh ở trên mô tả chủ yếu nội dung công khai.*

### 13.3. Kế hoạch triển khai

**Bước 1 — Thiết kế namespace nội dung.** Chọn:

~~~text
/assets/app.<build-hash>.js
/assets/app.<build-hash>.css
/images/course-cover-v5.webp
/public/syllabus/course-101.pdf
/private/lessons/course-101/unit-01.pdf
/api/v1/lessons
/api/v1/me
~~~

Đây là ví dụ để phân loại; không tự động công khai các tệp dưới `private/`. Nên giữ private và public ở bucket/domain khác khi cần giảm nguy cơ sai cấu hình.

**Bước 2 — Tạo OSS bucket phù hợp.** Quản lý quyền RAM cho pipeline upload và workload backend. Nếu dùng bucket private làm CDN origin, cấu hình cơ chế truy cập origin được sản phẩm hỗ trợ rồi chứng minh chỉ CDN/đường được cho phép mới có thể lấy nội dung.

**Bước 3 — Upload asset có hash.** Dùng pipeline CI/CD hoặc cơ chế upload được quản lý; ghi Cache-Control, Content-Type và metadata phù hợp vào object. Kiểm tra các trường trên qua đường origin được phép.

**Bước 4 — Tạo accelerated domain.** Cấu hình `static.example.com` trên Alibaba Cloud CDN, trỏ origin đến OSS theo phương thức hỗ trợ, cấu hình HTTPS, origin access và cache policy.

**Bước 5 — Cập nhật DNS.** Tạo CNAME của `static.example.com` đến target do CDN thực tế cung cấp. Xác minh domain/certificate, chờ DNS cập nhật.

**Bước 6 — Cấu hình cache rule.** TTL dài cho asset có hash, TTL phù hợp cho ảnh có phiên bản, TTL ngắn cho HTML/manifest, bypass cache nội dung đăng nhập và response cá nhân. Kiểm tra cách query string và Vary ảnh hưởng cache key.

**Bước 7 — Bảo vệ tài nguyên riêng tư.** Spring Boot xác thực người học, kiểm tra quyền khóa học, cấp URL/token thời hạn ngắn qua cơ chế tương thích; đảm bảo hết hạn và không chia sẻ chéo. Kiểm thử quyền cả khi **cache HIT**.

**Bước 8 — Kiểm thử hiệu năng/độ đúng.** So sánh lượt đầu và lượt sau, kiểm tra header/metric hit ratio, tốc độ tải, 403/404/5xx, origin request, vùng người dùng và chi phí.

**Bước 9 — Kiểm thử phát hành.** Đưa asset build mới lên trước rồi mới cập nhật index/manifest; thử rollback và giữ asset cũ. Không purge toàn domain nếu chỉ thay một asset.

**Bước 10 — Vận hành.** Thiết lập dashboard, cảnh báo, người chịu trách nhiệm sửa DNS/certificate/origin, quy trình xử lý sự cố và quyền chỉnh CDN configuration.

### 13.4. Ví dụ cấu hình HTTP cache tại origin

Nếu origin Spring Boot/NGINX phục vụ static file, có thể trả cache header theo từng tuyến. Ví dụ **NGINX minh họa**:

~~~nginx
# Chỉ là ví dụ cấu hình location trong server phù hợp.
location /assets/ {
    add_header Cache-Control "public, max-age=31536000, immutable";
}

location = /index.html {
    add_header Cache-Control "public, max-age=60";
}

location /api/ {
    add_header Cache-Control "no-store";
}
~~~

Cấu hình trên **không thay thế** quy tắc CDN, phân quyền API hoặc kiểm thử toàn bộ header. NGINX `add_header` có điều kiện kế thừa và áp dụng theo status code; phải rà soát cấu hình server thực tế. Với OSS origin, metadata/cache-control được đặt trên object theo cơ chế upload phù hợp.

### 13.5. Câu hỏi thiết kế cần trả lời bằng bằng chứng

1. Có thể truy cập origin trực tiếp để vượt qua token/logic CDN không?
2. Cùng một URL của hai học viên có thể tạo nội dung khác nhau không? Nếu có, CDN xử lý cache như thế nào?
3. Sau release, HTML cũ có tiếp tục dùng được asset cũ không?
4. Cache key có phân biệt phiên bản nội dung và không bị phân mảnh bởi tham số theo dõi không?
5. Hệ thống theo dõi request hit ratio **và** byte hit ratio, back-to-origin và chi phí không?
6. Khi origin lỗi, hành vi của HIT, MISS, request mới và URL riêng tư khác nhau thế nào?
7. Ai có quyền đổi CNAME, origin, signing secret, purge và CDN domain?
8. Chi phí và hành vi khi traffic gấp 10 lần trong một giờ được dự phòng như thế nào?

## 14. Những sai lầm phổ biến

**“CDN là nơi lưu nội dung gốc.”** Sai trong mô hình origin pull: origin mới là nơi lưu/kiểm soát phiên bản nguồn; edge giữ bản sao theo chính sách.

**“Bật CDN là API Spring Boot tự nhanh.”** API động có thể không cache, hoặc bị chi phối bởi DB, authentication và chuỗi xử lý; phải đo trace và thiết kế riêng.

**“Cache GET của mọi user đều an toàn.”** Sai. GET có thể trả dữ liệu phụ thuộc quyền/cookie. Cache chung có thể gây lộ dữ liệu.

**“Cache-Control: no-cache nghĩa là không lưu gì.”** Sai theo HTTP: no-cache đòi hỏi tái xác thực trước khi tái sử dụng; **no-store** mới yêu cầu không lưu.

**“Purge CDN thì browser cũng bỏ cache ngay.”** Sai. Browser có bộ nhớ cache và quy tắc riêng; versioned URL thường đáng tin cậy hơn khi phát hành asset bất biến.

**“Cấu hình CNAME xong thì origin đã được bảo vệ.”** Sai. Truy cập trực tiếp origin và quyền bucket/server là vấn đề riêng.

**“Cache hit ratio cao nghĩa là tiết kiệm băng thông theo đúng tỷ lệ.”** Sai nếu file lớn chủ yếu MISS hoặc có nhiều response lớn; cần theo dõi byte hit ratio.

**“HTTPS tới CDN cũng đồng nghĩa HTTPS tới origin.”** Sai. Phải cấu hình và kiểm tra đoạn back-to-origin.

**“CDN thay thế WAF và phân quyền.”** Sai. CDN là nền tảng phân phối/cache; bảo mật theo nhiều lớp vẫn bắt buộc.

**“Dùng cùng URL rồi ghi đè file không ảnh hưởng bản cache.”** Sai. User có thể nhận phiên bản cũ cho đến khi TTL/refresh; cần versioning hoặc chiến lược invalidation.

## 15. Checklist thiết kế và ôn tập

### 15.1. Checklist trước khi chạy production

- [ ] Đã phân loại nội dung công khai, có quyền và dữ liệu cá nhân.
- [ ] Chọn Alibaba Cloud CDN hoặc sản phẩm liên quan đúng với tĩnh/động, bảo mật và streaming.
- [ ] Origin (OSS/ECS/ACK) và đường back-to-origin được kiểm tra ở cấp mạng, TLS, Host và ứng dụng.
- [ ] Origin riêng tư không bị truy cập trái phép qua đường trực tiếp.
- [ ] Accelerated domain, CNAME và certificate HTTPS hợp lệ.
- [ ] Cache key xử lý path/query/headers và các biến thể nội dung đúng mục tiêu.
- [ ] TTL, Cache-Control, response status caching và browser cache được xem xét riêng.
- [ ] Asset có hash; HTML/manifest có quy trình cập nhật và rollback.
- [ ] Không shared-cache API cá nhân, phiên đăng nhập hoặc token.
- [ ] URL authentication và quyền backend được kiểm thử cả HIT và MISS đối với nội dung riêng tư.
- [ ] Có cơ chế theo dõi request hit ratio, byte hit ratio và back-to-origin traffic.
- [ ] Giám sát 4xx/5xx, TTFB/p95, origin health và lỗi HTTPS/DNS.
- [ ] Có quy trình purge/prefetch giới hạn phạm vi và phòng tránh origin overload.
- [ ] Có báo cáo và cảnh báo chi phí CDN/OSS/origin theo môi trường và khu vực.
- [ ] Quyền RAM, audit, vòng đời certificate/token và dữ liệu trong log được quản lý.
- [ ] Có runbook xử lý DNS sai, cache cũ, 403 origin, 5xx origin và fallback/rollback.

### 15.2. Câu hỏi tự đánh giá

1. Phân biệt **origin**, **edge** và **POP** trong một hệ thống CDN.
2. Điều gì xảy ra khi client GET một URL có cache MISS? Điều gì khác khi HIT?
3. Tại sao cache key phải cân bằng giữa phân biệt nội dung và tránh phân mảnh theo query parameter?
4. Vì sao asset có tên chứa hash thường có thể đặt TTL dài, còn index.html cần TTL ngắn?
5. `Cache-Control: private`, `no-cache` và `no-store` khác nhau ra sao?
6. Một bucket OSS private có thể trở thành origin mà không cần xem xét quyền origin access không?
7. Vì sao CDN và Spring Boot backend đều cần kiểm tra quyền khi phân phối tài liệu trả phí?
8. CNAME giải quyết bước nào trong luồng phân phối nội dung?
9. Nếu client thấy HTTP 200 nhanh nhưng người dùng nhận ảnh cũ, kiểm tra những lớp cache nào?
10. Request hit ratio 90% có chắc làm giảm 90% băng thông back-to-origin không? Vì sao?
11. Vì sao HTTP 403 có thể phát sinh từ nhiều tầng khác nhau?
12. Khi origin hỏng, vì sao một số URL còn truy cập được nhưng URL khác lại lỗi?
13. Hãy đề xuất cách phát hành phiên bản JS/CSS mới mà vẫn rollback an toàn.
14. Khi lưu lượng tăng đột ngột, những metric và khoản chi phí nào cần theo dõi?

**Gợi ý trả lời:** (1) Origin là nguồn, edge phục vụ bản sao và POP là điểm hiện diện mạng. (2) MISS kéo dữ liệu từ origin; HIT dùng bản sao hợp lệ. (3) Tham số thay đổi nội dung phải phân biệt, tham số tracking thường không nên làm nổ số cache entry. (4) URL hash bất biến; HTML thay tham chiếu theo release. (5) Private dành cho cache riêng; no-cache phải tái xác thực; no-store không lưu. (6) Không, cần cơ chế truy cập được hỗ trợ và kiểm thử direct access. (7) CDN phải kiểm soát quyền truy cập vào bản cache; backend xác minh quyền học viên và cấp token đúng phạm vi. (8) DNS dẫn người dùng tới hệ thống edge. (9) CDN TTL/key/purge và browser cache. (10) Không; tỷ trọng byte của MISS có thể lớn và response khác kích thước. (11) CDN token/ACL, OSS bucket policy hoặc ứng dụng đều có thể từ chối. (12) Các URL có cache HIT vẫn có bản hợp lệ trong khi MISS phải hỏi origin. (13) Upload asset hash mới trước, đổi manifest/HTML sau, giữ asset cũ để rollback. (14) CDN delivery GB/bandwidth, back-to-origin, byte hit ratio, latency, lỗi, OSS/ECS và logging.

## 16. Tài liệu tra cứu khi triển khai

Thông số, sản phẩm và khả năng cấu hình của Alibaba Cloud có thể thay đổi theo thời gian. Khi xây dựng hệ thống thật, đối chiếu tài liệu chính thức:

- [Alibaba Cloud CDN documentation](https://www.alibabacloud.com/help/en/cdn/) — tên miền tăng tốc, origin, cache, HTTPS, giám sát và tính phí.
- [Object Storage Service (OSS) documentation](https://www.alibabacloud.com/help/en/oss/) — bucket, object, ACL/RAM, metadata, Cache-Control và kết nối với CDN.
- [Dynamic Content Delivery Network documentation](https://www.alibabacloud.com/help/en/dcdn/) — các nhu cầu tăng tốc động và khả năng liên quan theo sản phẩm.
- [Edge Security Acceleration documentation](https://www.alibabacloud.com/help/en/esa/) — các chức năng edge/security theo gói được hỗ trợ.
- [CloudMonitor documentation](https://www.alibabacloud.com/help/en/cloudmonitor/) — hệ thống chỉ số, cảnh báo và theo dõi dịch vụ.
- [Resource Access Management documentation](https://www.alibabacloud.com/help/en/ram/) — danh tính, quyền truy cập tài nguyên và trách nhiệm quản trị.

**CDN và mô hình phân phối nội dung từ origin** đem lại lợi ích rõ nhất khi dữ liệu được phân loại đúng, cache key và TTL phù hợp, origin có kiểm soát truy cập và ứng dụng được giám sát từ client đến backend. Với nền tảng học tập trên Alibaba Cloud, kết hợp OSS cho asset, CDN cho nội dung dùng chung và Spring Boot cho nghiệp vụ giúp tối ưu trải nghiệm người học, khả năng mở rộng, bảo mật và chi phí vận hành.
