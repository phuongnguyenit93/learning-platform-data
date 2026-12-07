# Chọn nhóm phép thử theo công nghệ và rủi ro

Cấu hình DAST không nên bắt đầu bằng câu hỏi “bật tất cả rule hay không?”. Một ứng dụng Spring Boot REST API, một giao diện React SPA, một cổng đăng nhập dùng session cookie và một dịch vụ GraphQL có **bề mặt kiểm thử, giao thức, điều kiện xác thực, nguy cơ và tác dụng phụ khác nhau**. Nếu quét một chính sách chung lên tất cả, kết quả có thể chậm, gây nhiễu, làm thay đổi dữ liệu ngoài ý muốn hoặc bỏ sót những đường thực sự quan trọng.

Trong chương **Cấu hình DAST** của module **DEVSECOPS_SAST_DAST**, bài học này hướng dẫn **chọn nhóm phép thử theo công nghệ và mức rủi ro**, sử dụng **OWASP ZAP** làm ví dụ. Bài cũng liên hệ với **Semgrep** và **CodeQL**: SAST tìm mẫu hoặc đường dữ liệu trong mã nguồn, còn DAST gửi request tới ứng dụng đang chạy để quan sát những hành vi scanner có thể tiếp cận. Từ kết quả của cả hai, ta quyết định nhóm kiểm tra, điều kiện an toàn, cách đánh giá cảnh báo sai và cách đưa kiểm thử vào CI/CD.

**Tư tưởng chính:** chọn phép thử dựa trên một **giả thuyết về điểm yếu** cùng **bằng chứng về công nghệ và rủi ro**, không chỉ dựa vào tên một scanner hoặc danh sách CWE.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **nhận diện công nghệ**, **đánh giá rủi ro**, **chọn nhóm phép thử** và **kiểm tra độ bao phủ thực tế**.
2. Phân loại các phép kiểm tra DAST: khám phá bề mặt, passive checks, active checks, kiểm thử có xác thực và kiểm thử nghiệp vụ có kịch bản.
3. Lập ma trận **công nghệ × bề mặt × loại lỗ hổng × vai trò × độ rủi ro × tác động kiểm thử**.
4. Chọn hướng kiểm tra phù hợp cho REST API, ứng dụng render HTML, SPA, GraphQL, WebSocket, upload/download và tích hợp backend.
5. Xác định khi nào nên dùng nhóm rule thụ động, active policy giới hạn hoặc bài test thủ công/API chuyên biệt.
6. Cấu hình phạm vi OWASP ZAP, danh tính, rule/policy, giới hạn tốc độ và cách dừng an toàn.
7. Đọc báo cáo theo hướng **“đã kiểm điều gì?”** thay vì chỉ đếm alerts.
8. Thiết kế các tầng kiểm thử phù hợp với PR, staging, trước release và kiểm tra định kỳ.

## 1. Bốn câu hỏi trước khi chọn rule DAST

Một lượt quét có giá trị phải trả lời bốn câu hỏi theo thứ tự.

| Câu hỏi | Dữ liệu cần có | Ví dụ |
| --- | --- | --- |
| **Ứng dụng được xây bằng gì?** | Ngôn ngữ, framework, browser/API runtime, giao thức, proxy, thành phần thứ ba | Spring Boot REST + React SPA + PostgreSQL |
| **Bề mặt có thể truy cập là gì?** | Host, route, HTTP method, operation, vai trò, tenant, trạng thái nghiệp vụ | `GET /api/orders/{id}` dành cho buyer |
| **Điểm yếu nào đáng ưu tiên?** | Mô hình đe dọa, mức phơi lộ, dữ liệu, tác động, finding SAST, lịch sử sự cố | BOLA trong API đơn hàng nhiều tenant |
| **Phép thử nào an toàn và có thể xác minh?** | Passive/active, dữ liệu thử, phiên, tốc độ, oracle, cleanup, ràng buộc vận hành | Kịch bản A/B trong staging, không chạm payment thật |

Không được bỏ qua câu hỏi thứ tư. Một rule được scanner hỗ trợ nhưng cần gửi request có thể **xóa dữ liệu, gửi email, thanh toán hoặc kích hoạt webhook** thì chưa phù hợp để bật trên môi trường chung chỉ vì rủi ro của điểm yếu được đánh giá cao.

### 1.1. Ba lớp kết quả phải tách riêng

- **Capability:** công cụ có hỗ trợ loại kiểm tra/giao thức đó không, với phiên bản và add-on đang dùng?
- **Execution:** lượt quét đã thực sự gửi request đến đúng operation/role/state và áp rule tương ứng chưa?
- **Validation:** có bằng chứng vi phạm hoặc bằng chứng kết quả đúng với oracle hay chưa?

Một bảng chọn rule đầy đủ mới giải quyết **kế hoạch**. Phải có log execution và triage để nói được kết quả thật.

## 2. Vì sao công nghệ làm thay đổi chiến lược kiểm thử?

Một công nghệ ảnh hưởng tới bề mặt theo nhiều cách:

- **HTML render phía server:** HTML response, form, cookie, redirect và CSRF thường có vai trò lớn.
- **REST JSON API:** method, path parameter, JSON body, bearer token, role và object ID quan trọng hơn việc crawl link HTML.
- **Single-Page Application (SPA):** nhiều thao tác xuất hiện sau khi JavaScript chạy và người dùng đổi trạng thái UI.
- **GraphQL:** một URL có thể chứa nhiều query, mutation, field và resolver; URL count không đại diện phạm vi.
- **WebSocket:** handshake HTTP và quyền trên từng message/subscription là hai cấp khác nhau.
- **Upload/download:** cần kiểm nội dung, loại file, quyền truy cập và luồng xử lý bất đồng bộ.
- **OAuth2/OIDC/BFF:** session, token, redirect, scope, audience, cookie và quyền theo đối tượng cần mô hình riêng.
- **Reverse proxy/API gateway:** header/cookie/runtime config có thể khác cấu hình source, làm DAST có giá trị bổ sung.
- **Microservice/worker/queue:** một web scanner không tự thấy mọi consumer hoặc đường gọi nội bộ.

**Không đồng nhất công nghệ với lỗ hổng.** Việc thấy React không đồng nghĩa có XSS; dùng PostgreSQL không đồng nghĩa có SQL injection; có `Authorization: Bearer` không đồng nghĩa API kiểm quyền object chính xác.

### 2.1. Nhận diện công nghệ phải có nguồn đáng tin

Ưu tiên những dữ liệu sau, theo phạm vi được phép:
1. Tài liệu kiến trúc, API contract và danh sách service từ nhóm phát triển.
2. Manifest/build metadata có liên quan như Maven/Gradle, package manifest hoặc runtime configuration.
3. OpenAPI/GraphQL schema, route inventory và request từ những test đã có.
4. Quan sát HTTP response, browser Network tab hoặc proxy traffic khi được phép.
5. Thông tin về gateway, WAF, load balancer, feature flags và deployment variant.

Các dấu hiệu trong header như `Server` hoặc `X-Powered-By` có thể bị ẩn hoặc thay đổi bởi proxy, nên chỉ là **gợi ý**, không phải nguồn duy nhất để chốt framework. Không nên bật rule dựa trên fingerprint không xác minh được rồi coi mọi cảnh báo là bằng chứng.

### 2.2. Sơ đồ từ công nghệ tới bằng chứng

```mermaid
flowchart TD
    A["Inventory công nghệ + phiên bản triển khai"] --> B["Inventory bề mặt, operation, role"]
    B --> C["Threat model và risk prioritization"]
    C --> D["Chọn rule / scan policy"]
    D --> E["Cấu hình ZAP context, auth, API schema"]
    E --> F["Chạy kiểm tra trong phạm vi được phép"]
    F --> G["Kiểm execution, status và bằng chứng"]
    G --> H["Triage + regression + coverage gaps"]
```

Sơ đồ là luồng quyết định; không phải một chương trình quét tự động. Các bước xác nhận scope và điều kiện dừng phải có trước khi active checks bắt đầu.

## 3. Phân loại nhóm phép thử DAST

Để lựa chọn rõ ràng, hãy nhóm theo **hành vi kiểm tra** thay vì một danh sách dài tên plugin.

| Nhóm kiểm tra | Mục tiêu điển hình | Đầu vào cần thiết | Khả năng có tác dụng phụ |
| --- | --- | --- | --- |
| **Khám phá/crawl/API import** | Biết path, method, request shape | Base URL, HTML, OpenAPI/schema, workflow | Có thể có nếu crawler kích hoạt action |
| **Passive HTTP checks** | Cookie flags, header, thông tin rò qua response | Traffic đã quan sát | Thường thấp; bản thân traffic vẫn phải đúng scope |
| **Active input validation/injection** | SQL injection, XSS, OS command injection, một số loại traversal | Endpoint/parameter khả thi, input hợp lệ, quan sát response | Từ thấp đến cao tùy rule và sink |
| **Authentication/session checks** | Cookie, token, logout, session timeout, quyền đăng nhập | Tài khoản test, cơ chế login/refresh, CSRF | Có thể gây lockout hoặc thay đổi session |
| **Authorization/object-level checks** | BOLA/IDOR, route admin, tenant isolation | Hai hoặc nhiều principal, object ownership, policy oracle | Tùy hành động đọc/ghi |
| **Workflow/business-logic checks** | Thay trạng thái trái phép, thao tác sai thứ tự, giá/voucher | Dữ liệu test và state machine | Có thể cao, đặc biệt với payment/webhook |
| **File handling checks** | Upload, download, path scope, metadata leak | File giả, storage sandbox, cleanup | Có thể làm đầy storage/kích hoạt worker |
| **Availability/resource-control checks** | Rate limit, concurrency, xử lý tải | Ngưỡng được phê duyệt và quan sát tài nguyên | **Cao**; không tùy tiện đưa vào quét thường kỳ |
| **Manual/source-assisted validation** | Kiểm những giả thuyết công cụ chưa có oracle | Source, policy, logs, owner hệ thống | Theo test case cụ thể |

Cùng một nhóm có nhiều rule cụ thể với mức tác động khác nhau. **Không thể suy ra độ an toàn của một rule chỉ từ tên nhóm**. Khi bật active checks, phải xem hành vi, phương thức, timeout và side effect thực tế của rule ở phiên bản đang dùng.

## 4. Đánh giá rủi ro trước khi bật kiểm tra

### 4.1. Thành phần của ưu tiên rủi ro

Một cách đánh giá thực dụng:

- **Giá trị tài sản/dữ liệu:** có chứa dữ liệu riêng tư, tài chính, credential hoặc chức năng quản trị?
- **Mức phơi lộ:** Internet public, chỉ sau VPN, trong mạng nội bộ hay chỉ tác vụ nền?
- **Khả năng người dùng điều khiển input:** URL/query/body/header, file upload, redirect, WebSocket message?
- **Điều kiện khai thác:** anonymous, buyer, support, admin, yêu cầu đối tượng/trạng thái hiếm?
- **Tác động tiềm năng:** rò dữ liệu, thay đổi dữ liệu, chiếm quyền, điều khiển hệ thống hoặc gián đoạn?
- **Bằng chứng sẵn có:** finding SAST Semgrep/CodeQL, bug lịch sử, thay đổi code hoặc dependency, báo cáo pentest?
- **Kiểm soát hiện hữu:** permission checks, egress filtering, parameterized SQL, output encoding, WAF hoặc network segmentation — phải có bằng chứng.

**Rủi ro của ứng dụng** và **rủi ro gây ra bởi phép quét** là hai trục độc lập. Endpoint có dữ liệu nhạy cảm có thể cần kiểm kỹ nhưng vẫn **không được active scan phá hoại** trong môi trường chung.

### 4.2. Ma trận hai trục: ưu tiên và an toàn thực thi

| Mức ưu tiên phát hiện | Tác động của phép kiểm | Quyết định khuyến nghị |
| --- | --- | --- |
| Cao | Thấp | Chạy sớm, lặp lại trong CI nếu điều kiện ổn định |
| Cao | Trung bình | Chạy trên staging cô lập, tài khoản và dữ liệu giả, có giới hạn |
| Cao | Cao | Kiểm thử mục tiêu được phê duyệt, sandbox/clone/maintenance window, theo dõi và rollback |
| Trung bình/thấp | Thấp | Đưa vào baseline/định kỳ khi chi phí hợp lý |
| Trung bình/thấp | Cao | Chỉ triển khai nếu có lý do về rủi ro và điều kiện bảo vệ phù hợp |

Một phép quét có thể bị loại khỏi **PR pipeline** nhưng vẫn cần thực hiện **theo kế hoạch trước release**. “Không bật trong PR” không có nghĩa bỏ qua rủi ro.

### 4.3. Cách đặt mức định tính minh họa

| Trường hợp | Mức ưu tiên nghiên cứu | Lý do | Kiểu kiểm đề xuất |
| --- | --- | --- | --- |
| API quản lý đơn có ID từ URL, nhiều tenant | Cao | Có ranh giới chủ sở hữu và nguy cơ BOLA | Test A/B/tenant + SAST review |
| Cookie session của cổng quản trị | Cao | Session có quyền rộng | Passive cookie checks + kiểm vòng đời session |
| Form tìm kiếm công khai có output HTML | Trung bình/cao tùy dữ liệu và ảnh hưởng | Input tới sink HTML có thể tạo XSS | Passive + active XSS giới hạn, review output encoding |
| Endpoint upload kích hoạt xử lý tài liệu | Cao | File và worker có thể bị ảnh hưởng | Test file nhỏ cô lập + review pipeline |
| Trang catalog tĩnh không có user input | Thường thấp hơn, tùy dữ liệu | Bề mặt tương tác hạn chế | Passive baseline, kiểm header/cookie nếu có |
| API thanh toán thật có side effect | Cao về tài sản, rất cao về rủi ro quét | Không thể chạy tự do | Test hợp đồng/sandbox và kiểm soát nghiệp vụ |

Đây là **ma trận hướng dẫn**, không phải kết quả đánh giá rủi ro cho hệ thống cụ thể. Không gắn điểm cố định cho mọi công nghệ.

## 5. Ánh xạ công nghệ sang nhóm kiểm tra ưu tiên

Bảng dưới đây giúp tạo **shortlist**, sau đó phải xác minh lại theo cách ứng dụng thật hoạt động.

| Công nghệ/bề mặt | Nhóm ưu tiên | Điều kiện để test có giá trị | Kiểm tra bổ sung thường cần |
| --- | --- | --- | --- |
| HTML server-rendered + form | Header/cookie, session, CSRF, XSS, validation | Form được gửi trong session và có token đúng | Kiểm các luồng chuyển trang, upload, role |
| REST JSON API | Auth, input validation/injection, BOLA, rate control theo policy | OpenAPI/operation list và JSON body hợp lệ | Test HTTP methods, data ownership, pagination/export |
| React/Vue/Angular SPA | DOM/client-side sinks, session, API calls | Browser workflow và trạng thái UI có thể đi tới sink | SAST JS/TS, DOM-based testing có ngữ cảnh |
| GraphQL | Quyền theo field/object, query/mutation, input validation | Schema hoặc mẫu operation, auth context | Tránh chỉ đếm `/graphql` là một URL |
| WebSocket/SSE | Subscription/message authorization, session expiry | Bắt được handshake và message flow | Test tenant/room/channel riêng |
| Spring Boot + JPA | Authz endpoint/method/object, SQL/NoSQL injection theo API, error responses | Đúng filter chain, principal, object data | CodeQL/Semgrep kiểm controller → repository |
| Node/Express/NestJS API | Validation, auth middleware, injection/templating, object auth | Đúng middleware và route, body/schema | Review middleware order và source SAST |
| File upload/download | Quyền file, path control, size/type, metadata | Storage sandbox, fixture, cleanup | Worker/AV/storage config, async test |
| Reverse proxy/API gateway | Header/TLS/cookie behavior, routing, CORS | Đúng deployment/gateway path | Review IaC, WAF và session config |
| Microservice nội bộ | Service identity, authz, SSRF/egress, dataflow | Có harness hoặc API nội bộ được phép | SAST, contract/integration tests, service-to-service trust |

**Không phải cứ công nghệ có mặt là mọi rule trong hàng tương ứng phải bật.** Ví dụ ứng dụng không có upload không cần gửi file test; GraphQL chỉ dùng query đọc khác với GraphQL có mutation gây thanh toán.

## 6. Passive scan: lớp kiểm tra cơ bản và giới hạn

**Passive scanning** phân tích traffic đã có, không chủ động tạo các payload tấn công để thử biến thể dữ liệu. Nó phù hợp khi muốn kiểm tra một số vấn đề có thể nhận biết từ **HTTP response** và các header, nhưng chỉ thấy những operation mà scanner có traffic.

Các nhóm có ích:
- Thuộc tính cookie: `Secure`, `HttpOnly`, `SameSite` phù hợp với chức năng của cookie.
- Header liên quan bảo mật theo ngữ cảnh: CSP, cache control, content type, các header làm giảm một số rủi ro.
- Dấu hiệu thông tin nhạy cảm xuất hiện trong response, thông điệp lỗi, stack trace.
- Một số chỉ báo cấu hình web hoặc phát hiện khác chỉ dựa vào request/response quan sát được.

### 6.1. Passive không đồng nghĩa bao phủ toàn ứng dụng

Ví dụ:

```text
Ứng dụng có:
  /catalog                (public)
  /login                  (public)
  /api/orders/{id}        (buyer)
  /api/admin/reports      (admin)

ZAP baseline chỉ truy cập:
  /catalog
  /login
```

Kết quả passive chỉ phản ánh traffic đã thấy. Nó **không thể kết luận** cookie của phiên admin, quyền đọc đơn hoặc response của export có an toàn hay không nếu chưa đến được những route đó.

### 6.2. Cách chọn passive rule hợp lý

- Bật nhóm kiểm tra đáp ứng chính sách HTTP/cookie của sản phẩm.
- Loại các cảnh báo không áp dụng bằng **giải thích ngữ cảnh**, không xóa rule chung theo phản xạ.
- Với các route khác nhau, cần ghi một số header có thể được áp ở gateway chứ không phải application.
- Không đánh đồng cookie preference/UI không mang credential với cookie session nhạy cảm.
- Nếu một warning nghiêm trọng xuất hiện, xác minh trên route và bản triển khai tương ứng.

Một `Set-Cookie` thiếu `HttpOnly` cần được đánh giá xem cookie đó có mang session/authentication hoặc dữ liệu nhạy cảm không. Đây là vấn đề **triage theo rủi ro**, không chỉ matching một chuỗi.

## 7. Active scan: chọn theo loại input và hậu quả

**Active scanning** gửi những biến thể request để thử lỗ hổng. Đây là phần phải được chọn cẩn thận nhất.

| Nhóm active test | Kiểm tra cái gì? | Tiền điều kiện | Nguy cơ vận hành |
| --- | --- | --- | --- |
| Input/SQL injection | Dữ liệu không tin cậy ảnh hưởng câu lệnh DB | Endpoint có tham số, dữ liệu hợp lệ, môi trường test | Có thể gây truy vấn tốn tài nguyên hoặc tác động DB |
| Reflected/stored XSS | Input được render không an toàn | Đường nhận dữ liệu và nơi render, trạng thái browser | Stored test có thể lưu nội dung ngoài ý muốn |
| Path traversal/file access | Path/filename thoát phạm vi dự kiến | Endpoint xử lý file và thư mục test | Có thể truy cập nội dung ngoài bộ dữ liệu nếu không giới hạn |
| Server-side request/redirect behavior | Server tạo outbound request hoặc redirect từ input | Network sandbox, đích kiểm thử do đội sở hữu | Rủi ro truy cập tài nguyên nội bộ/bên thứ ba |
| Template/command injection | Input ảnh hưởng cơ chế diễn giải template/command | Lab/staging được cô lập; kiểm soát side effect | Có thể cao, không nên bật bừa |
| Authentication/session checks | Logout, fixation, expired session, access control | User test và thời hạn, CSRF theo policy | Lockout, rate limit, thay đổi session |
| Resource/rate behaviors | Kiểm soát số lượng request hoặc trạng thái | Được cấp phép, giới hạn tải | Có thể gây gián đoạn dịch vụ |

Cần xem **quy tắc cụ thể, tham số và phương thức** mà ZAP đang bật. Không dùng cụm “active scan” như một nhãn đảm bảo nó sẽ tìm mọi SQL injection, XSS, SSRF hoặc lỗi nghiệp vụ.

### 7.1. Đừng thử “mọi tham số” mà không hiểu chỗ dữ liệu chảy tới

Ví dụ API:

```http
POST /api/orders HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <redacted>

{"productId":"SKU-1","quantity":1}
```

Nếu scanner tự động thay đổi `quantity` và `productId` trên endpoint tạo đơn, nó có thể tạo nhiều bản ghi. Phải:
- Dùng database có thể reset và product giả.
- Giới hạn số lần tạo đơn, tắt webhook/payment thật.
- Kiểm tra permission và quota của tài khoản test.
- Không đặt toàn bộ endpoint POST vào active scan chỉ vì có JSON body.
- Dọn dữ liệu theo cơ chế đáng tin, kể cả khi job thất bại.

Với lỗi logic giá/khuyến mãi, việc biến đổi một vài ký tự tự động chưa đủ. Cần **oracle** cho giá đúng và trạng thái đơn.

### 7.2. Phân biệt scan policy với test plan

**Scan policy** mô tả rule hoặc nhóm rule được bật/tắt và một số cấu hình active scan theo khả năng phiên bản ZAP.

**Test plan** phải rộng hơn:
- Khi nào và ở môi trường nào được chạy?
- API/operation, role và trạng thái nào được phép?
- Có thể gửi POST/PATCH/DELETE hay không?
- Dữ liệu seed, timeout, giới hạn tốc độ, cleanup?
- Tiêu chí dừng, review findings và ghi coverage?
- Có cần kiểm thử logic thủ công không?

Một scan policy tốt **không đủ** để tự biết ID của Bob hoặc điều kiện đơn hàng đã giao.

## 8. Thiết kế chính sách ZAP theo rủi ro, không chỉ severity của rule

ZAP cho phép vận hành các phương pháp khám phá, passive/active checks, policy và report theo cách tùy cấu hình/phiên bản. Khi thiết kế nội bộ, có thể đặt tên **nhóm kiểm thử** như sau:

| Tên policy nội bộ minh họa | Mục tiêu | Bật | Hạn chế |
| --- | --- | --- | --- |
| `baseline-readonly` | Quan sát bề mặt public và response | Passive checks, khám phá an toàn đã duyệt | Không active test; chỉ kết luận trên traffic thực |
| `authenticated-api-review` | Kiểm API với buyer/role cụ thể | API discovery, session checks, kịch bản authz có oracle | Không tự thử tất cả write operation |
| `targeted-input-checks` | Kiểm các input có giả thuyết injection | Nhóm rule active phù hợp, tham số/route đã chọn | Chỉ trên staging cô lập, có stop condition |
| `release-risk-review` | Kiểm rộng hơn trước release | Kết hợp các nhóm đã xác minh, manual cases | Phải được duyệt cụ thể theo target và tác động |
| `file-processing-lab` | Kiểm upload/download và worker | File test nhỏ, permission checks | Storage sandbox, reset và giám sát |
| `auth-lifecycle-checks` | Cookie/session/token và quyền | Phiên đã xác minh, test A/B, logout | Giới hạn retry, không gây lockout |

Đây là **tên do nhóm tự đặt**, không phải tên policy mặc định của ZAP. Khi triển khai, ánh xạ chúng vào rule IDs/scan policies/scripts có thật ở phiên bản scanner đang cài.

### 8.1. Mẫu hồ sơ một nhóm phép thử

```yaml
# Pseudocode chính sách nội bộ; KHÔNG phải YAML thực thi của ZAP.
test_group:
  name: targeted-input-checks
  purpose: "Kiểm các điểm nhập dữ liệu của API orders"
  target:
    environment: staging-isolated
    host_allowlist:
      - staging.example.test
    operation_allowlist:
      - "GET /api/orders/search"
      - "POST /api/orders/validate"
  authentication:
    principal_alias: buyer-a-test
    check_identity_before_scan: true
  enable:
    - approved_input_validation_checks
    - approved_injection_checks_for_selected_parameters
  disable:
    - availability_stress_checks
    - unapproved_state_changing_checks
  safety:
    max_duration_minutes: 20
    request_rate_limit: "set-per-approved-run"
    stop_on_unexpected_side_effect: true
    fixture_reset: required
  reporting:
    include: [rules_enabled, operations_reached, warnings, findings]
    redact_secrets: true
```

Các khóa như `operation_allowlist` hay `stop_on_unexpected_side_effect` là yêu cầu thiết kế cho pipeline/harness, **không phải field chắc chắn có trong ZAP Automation Framework**. Người vận hành cần chuyển thành đúng cơ chế kiểm soát của công cụ/CI và kiểm tra hành vi thật.

## 9. Ví dụ công nghệ 1: Spring Boot REST API có nhiều tenant

Giả sử hệ thống thương mại có:
- Backend Spring Boot, JPA/Hibernate và PostgreSQL.
- API đặt hàng dùng JWT.
- Buyer A và B ở hai tenant.
- Chức năng tìm kiếm, cập nhật trạng thái, export CSV và admin.
- React SPA phía trước.

### 9.1. Inventory bề mặt

| Operation | Tài nguyên/logic | Rủi ro cần chú ý | Nhóm phép thử |
| --- | --- | --- | --- |
| `GET /api/catalog` | Dữ liệu public | Header, thông tin lộ, input search | Passive + input checks phù hợp |
| `GET /api/orders/{id}` | Đơn hàng cá nhân | BOLA/IDOR, rò dữ liệu | Test A/B/tenant có oracle |
| `GET /api/orders/search` | Tìm đơn | SQL injection, lọc tenant, phân trang | SAST review + input checks giới hạn + permission tests |
| `PATCH /api/orders/{id}` | Đổi trạng thái/địa chỉ | Ghi ngoài quyền, mass assignment, workflow | Integration/API negative tests; active chỉ khi cho phép |
| `GET /api/orders/export` | Xuất hàng loạt | Lộ dữ liệu tenant, cache, CSV injection theo ngữ cảnh | Quyền, output checks, dữ liệu giả |
| `GET /api/admin/reports` | Báo cáo quản trị | Phân quyền và dữ liệu nhạy cảm | Buyer denied/admin allowed, cookie/token scope |
| `POST /api/payments/charge` | Tích hợp thanh toán | Tác dụng phụ cao | Không active scan trên payment thật; dùng sandbox/mocks |
| `POST /api/files/upload` | Upload/file processing | File type/size/storage/worker | Lab file-processing cô lập |

### 9.2. Chọn nhóm theo rủi ro

1. **Bắt buộc:** xác minh JWT bearer đúng audience/scope và tài khoản buyer A/B/tenant; nếu sai, chưa kiểm được authorization.
2. **Ưu tiên cao:** BOLA và sai phân quyền ở `/api/orders/{id}`, export và PATCH.
3. **Ưu tiên theo dữ liệu:** injection trên search/input; Semgrep/CodeQL có thể dẫn tới nguồn/sink đáng nghi.
4. **Passive:** headers, cookie và disclosure trên những response scanner đã đến được.
5. **Chỉ khi được duyệt:** active checks vào các endpoint ghi và upload, với dataset/cleanup.
6. **Không dùng generic active scan:** payment thật hoặc webhook chưa được cô lập.

### 9.3. Vai trò của SAST

Ví dụ SAST phát hiện `OrderRepository.findById(id)` được gọi từ route nhận ID. Đây là **giả thuyết thiếu scope owner**, không tự chứng minh lỗ hổng. Kịch bản động cần:
- A đọc A1: thành công.
- A đọc B2 thuộc B: từ chối.
- B đọc B2: thành công.
- Buyer gọi admin report: từ chối.
- Sau PATCH bị từ chối, DB state không thay đổi.

Một generic active injection policy không tự biết chính sách A/B này.

## 10. Ví dụ công nghệ 2: ứng dụng HTML + cookie session

Giả sử một hệ thống quản lý nội bộ có form, session cookie, CSRF token và upload tài liệu.

Ưu tiên ban đầu:

- **Cookie/session:** `Secure`, `HttpOnly`, `SameSite`, thời hạn, logout và khả năng dùng lại phiên.
- **Authentication:** login success/failure, session fixation theo thiết kế, CSRF khi thay đổi trạng thái.
- **Form input:** output encoding, XSS và input validation theo ngữ cảnh.
- **Upload:** size/type/quyền lưu, đường tải file và background processing.
- **Role:** user thường và admin test phải có ranh giới quyền.
- **Proxy:** cookie flags và redirect có thể khác giữa local và staging qua TLS termination.

### 10.1. Vì sao CSRF dễ khiến scan cho kết quả giả?

Một request POST thiếu CSRF token có thể nhận `403` **trước khi** service thực hiện logic tạo tài liệu. Nếu scanner chỉ gửi POST thiếu token rồi kết luận endpoint “không có lỗ hổng”, đó là khoảng trống kiểm thử.

Một cặp đối chứng cần có:
- POST hợp lệ từ user có quyền, với cookie + CSRF token đúng, hoạt động theo policy.
- POST không được phép (sai object hoặc role) nhưng vẫn giữ các điều kiện auth/CSRF đúng, bị từ chối.

**Không tắt CSRF để quét dễ hơn.** Điều chỉnh workflow test; kiểm cả quyền server và CSRF theo chính sách ứng dụng.

### 10.2. Không nhầm cookie thứ yếu với cookie xác thực

Một cookie chọn ngôn ngữ hoặc theme có thể không cần cùng thuộc tính với session cookie. Khi passive rule báo “cookie without HttpOnly”, người review phải xác định:
- Cookie nào có chức năng xác thực?
- Giá trị có nhạy cảm không?
- Phạm vi Domain/Path?
- Có đang qua HTTPS và reverse proxy đúng không?
- Có bị JavaScript cần truy cập theo thiết kế hay không?

Không tự hạ mức một session cookie chỉ vì một cookie giao diện khác không nhạy cảm.

## 11. Ví dụ công nghệ 3: SPA + API riêng

Một ứng dụng SPA có thể render giao diện từ một trang `index.html`, còn mọi thao tác quan trọng xuất hiện ở API sau khi JS chạy.

### 11.1. Khám phá như thế nào?

- Dùng Browser/AJAX discovery nếu scanner/phiên bản hỗ trợ.
- Import OpenAPI cho backend thay vì chỉ crawl HTML.
- Lấy request từ integration/e2e tests có sẵn.
- Ghi workflow đăng nhập, mở modal, chuyển tab, thay bộ lọc và gửi form.
- Xác minh các API được gọi trong browser Network tab hoặc proxy traffic **trong phạm vi được phép**.

### 11.2. Nhóm phép thử cần tách theo lớp

| Lớp | Kiểu kiểm |
| --- | --- |
| **HTML shell** | Passive response/header/cookie checks |
| **Frontend DOM** | XSS theo DOM sink và dữ liệu xuất hiện ở giao diện; browser tests |
| **REST/GraphQL backend** | Input, object authorization, token scope và business API |
| **Cross-origin behavior** | CORS theo Origin và response headers, phân biệt với quyền API |
| **Authentication** | Cookie hoặc bearer token, refresh, session expiry |
| **SAST code** | Semgrep/CodeQL hoặc rule phù hợp cho JS/TS/backend flow |

Chỉ quét một trang `/` và thấy “0 alerts” là chưa đủ. Với DOM-based XSS, cần thực sự đưa dữ liệu tới **sink trong trình duyệt**; source SAST có thể hỗ trợ tìm `innerHTML`, template rendering hoặc những API xử lý URL/HTML rủi ro.

### 11.3. Cookie, bearer và CORS cần hiểu đúng

**CORS** quyết định khi nào browser cho phép JavaScript ở origin khác đọc phản hồi; nó không thay kiểm tra quyền phía server. Nếu API trả dữ liệu của user B cho token user A, việc browser chặn một website lạ đọc phản hồi không làm lỗi BOLA biến mất.

Nếu SPA dùng cookie qua cross-site request, phải xét `SameSite`, `Secure` và cách browser gửi credential. Nếu dùng bearer, phải kiểm header được gắn đúng host/operation, không gửi token tới domain lạ.

## 12. GraphQL: đừng đếm chỉ một URL

Một ứng dụng có thể dùng mọi request qua:

```http
POST /graphql HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <redacted-test-token>

{"query":"query GetOrder($id: ID!) { order(id: $id) { id status } }","variables":{"id":"A1"}}
```

Dù chỉ có **một đường dẫn**, bề mặt có thể bao gồm:
- Nhiều query và mutation.
- Field trả dữ liệu nhạy cảm.
- Resolver đọc theo ID.
- DataLoader/cache dùng context tenant.
- Quyền theo relation, owner và role.
- Chi phí xử lý query, batching và giới hạn tài nguyên.

### 12.1. Nhóm phép thử phù hợp

| Mục tiêu | Phép thử có ý nghĩa | Điều kiện |
| --- | --- | --- |
| Quyền theo object | Buyer A lấy object của B bằng `order(id)` | Có A/B, object tương ứng, oracle |
| Quyền theo field | Role thấp thử field chỉ dành cho support | Policy field-level được định nghĩa |
| Input validation | Tham số của query/mutation hợp lệ và ranh giới | Schema và valid variables |
| Query resource control | Kiểm giới hạn complexity/depth theo policy | Test limit được duyệt, không gây DoS |
| Mutation nghiệp vụ | Kiểm thao tác không đúng owner/state | Staging cô lập và cleanup |
| Information exposure | Quan sát lỗi/metadata hoặc phản hồi | Ngữ cảnh phát hành và schema policy |

ZAP có thể có cơ chế hoặc add-on hỗ trợ GraphQL theo phiên bản, nhưng không nên mặc định mọi operation/field sẽ được kiểm chỉ vì scanner crawl `/graphql`. Đối với input làm thay đổi dữ liệu, cần danh sách mutation và cơ chế reset dữ liệu.

### 12.2. Introspection không phải luôn là một lỗi độc lập

Việc GraphQL introspection được bật/tắt phụ thuộc yêu cầu vận hành và chính sách. Không tự coi “introspection available” là lỗ hổng nghiêm trọng mà không xét bề mặt, quyền, dữ liệu, schema và mô hình đe dọa. Một schema có thể giúp kẻ tấn công hiểu cấu trúc, nhưng việc thiếu **authorization tại resolver** mới là vấn đề cốt lõi khi dữ liệu riêng tư bị lộ.

## 13. WebSocket và giao thức không thuần HTTP

Một scan HTTP có thể xác nhận handshake WebSocket nhưng chưa kiểm quyền trên message.

Ví dụ khái niệm:

```text
HTTP GET /ws (Upgrade)
  → 101 Switching Protocols
  → subscribe: room=tenant-A/order-updates
  → event: order.updated
```

Kiểm thử cần phân biệt:
- **Connection authorization:** user nào được mở kết nối?
- **Subscription authorization:** user nào được nghe room/channel/tenant?
- **Message authorization:** user nào được gửi sự kiện/hành động tới room?
- **Session expiry:** token bị thu hồi hoặc hết hạn thì kênh còn được truy cập không?
- **Cross-tenant leakage:** một user tenant A có nhận event của tenant B không?

### 13.1. Chọn cách kiểm có điều kiện

- Nếu ZAP/extension được cài hỗ trợ quan sát WebSocket, dùng để thu thập traffic và hiểu message protocol trong phạm vi cho phép.
- Với authorization, bổ sung **scripted tests** bằng hai tài khoản hoặc integration harness có oracle rõ.
- Không tự gửi message phá hoại/broadcast ở môi trường thật.
- Kiểm thử server-sent events, gRPC hoặc queue worker có thể cần công cụ/harness khác web DAST truyền thống.

Kết quả “ZAP scan clean” của HTTP endpoints **không bao phủ** những message-level policies chưa được thử.

## 14. Xử lý file: một nhóm có tác động cao

Upload/download thường liên quan tới:
- Loại file, MIME, kích thước, giới hạn lưu trữ.
- Xử lý tên file và đường dẫn, nguy cơ traversal.
- Quyền đọc file theo object/tenant.
- Xử lý bất đồng bộ: trích xuất, chuyển đổi, antivirus, preview.
- Xuất dữ liệu sang CSV/HTML/PDF và cách các hệ thống khác diễn giải đầu ra.
- File lưu tạm, retention và xóa dữ liệu sau kiểm thử.

### 14.1. Tách read test và write test

| Nhóm | Ví dụ | Rủi ro |
| --- | --- | --- |
| Download permission | Alice tải attachment của Bob | Thường có thể test có kiểm soát với file giả |
| Content-type / headers | Xem phản hồi tải file | Passive nếu đã có traffic |
| Upload validation | Gửi file thử nhỏ, đúng/sai loại theo policy | Cần storage sandbox và cleanup |
| Worker/preview | File được xử lý sau upload | Có thể tốn CPU/storage hoặc chạm dịch vụ phụ |
| Xóa file | Delete endpoint | Chỉ trong dataset test, có cách khôi phục |

Không dùng file chứa mã độc thật hoặc payload phá hoại để “đo scanner” nếu không có môi trường phân tích và phê duyệt chuyên biệt. Với mục tiêu phát hiện sai chính sách loại file, có thể dùng **file giả nhỏ và định dạng đối chứng an toàn**.

### 14.2. Kiểm bằng SAST khi DAST không đủ

Semgrep/CodeQL có thể giúp tìm đường filename do client điều khiển đến API filesystem, hoặc luồng data vào parser. DAST/kiểm thử động chứng minh hành vi trên staging. Nếu worker xử lý file chạy nền, một phép quét HTTP không có harness kiểm kết quả worker sẽ thiếu bề mặt quan trọng.

## 15. Chọn nhóm kiểm thử từ phát hiện SAST

Kết quả SAST là **tín hiệu ưu tiên**, không phải bản án.

### 15.1. Ví dụ: CodeQL nghi ngờ SQL injection

Giả sử finding:

```text
Source: request query parameter "sort"
Propagation: controller -> service -> repository
Sink: dynamic SQL ORDER BY
Rule: potential SQL injection
```

Khi đó:
1. Đọc source đúng revision và xác định input có đi tới sink không.
2. Xem đã có allowlist cho tên cột/hướng sắp xếp hay chưa.
3. Chọn operation/parameter cần kiểm thay vì active scan mọi route.
4. Dùng test data cô lập, không thực hiện thao tác phá hoại.
5. Đánh giá phản hồi/DB behavior và sửa đúng cơ chế.

**Chú ý:** tên cột trong `ORDER BY` thường không thể dùng placeholder giống giá trị dữ liệu; sửa phù hợp là chọn từ **allowlist hằng**, trong khi giá trị dữ liệu vẫn dùng query có tham số.

### 15.2. Ví dụ: Semgrep thấy `findById(id)`

`findById` không tự là lỗi. Một ứng dụng có thể có permission check ở service hoặc RLS tại database. Thay vì bật mọi injection rule, chọn **authorization tests A/B/tenant** và xem code:
- Principal từ đâu?
- ID do user nhập hay được server gán?
- Query có scope owner/tenant không?
- Có đường bypass permission?
- Kết quả được serialize đến đâu?

### 15.3. Ví dụ: SAST thấy DOM sink nguy hiểm

Nếu mã JS có `innerHTML = userControlledValue`:
- Xác định state UI và request cần để dữ liệu đến DOM.
- Chọn browser/DOM-related test phù hợp.
- Kiểm output encoding hoặc API DOM an toàn theo ngữ cảnh.
- Không kỳ vọng một passive header scan trên HTML shell sẽ xác minh sink này.

### 15.4. Gắn CWE vào lựa chọn kiểm tra

| CWE/loại điểm yếu cần xét | Đường kiểm DAST phù hợp | Bổ sung |
| --- | --- | --- |
| **CWE-89** SQL injection | Input test có kiểm soát tại route/parameter liên quan | SAST source→sink; parameterization review |
| **CWE-79** XSS | Browser/render/sink tests theo ngữ cảnh | SAST DOM/template và output encoding |
| **CWE-862/863/639** authorization/BOLA | Test A/B/role/object/tenant có oracle | Review service/repository/policy |
| **CWE-918** SSRF | Test endpoint có URL input trong mạng cô lập | Egress controls/DNS/redirect review |
| **CWE-22** path traversal | Test đường dẫn dưới storage sandbox | Filesystem permission và canonicalization |
| **CWE-532/798** secret handling | DAST chỉ hỗ trợ một phần qua responses/log checks | SAST/secret scanning và vòng đời credential |
| **CWE-601** open redirect | Response/location checks trên endpoint hợp lệ | Allowlist và redirect policy |
| **CWE-502** unsafe deserialization | Cần hiểu parser, content-type và điều kiện runtime | SAST, tests cô lập, tránh payload phá hoại |

CWE là **nhãn loại điểm yếu**, không tự là severity hoặc độ ưu tiên. Cùng một CWE có mức phơi lộ và tác động khác nhau trong hai hệ thống.

## 16. Cấu hình phạm vi scan an toàn trước khi chạy

### 16.1. Ba phạm vi không nên gộp làm một

1. **Network/host scope:** host và domain được phép gửi request.
2. **Application/route scope:** path, method, query/mutation, API operation, state và tài khoản được phép.
3. **Rule/payload scope:** những loại kiểm tra và biến thể request được phép tạo.

Ví dụ `https://staging.example.test` nằm trong host scope không có nghĩa mọi `DELETE`, payment callback và webhook trên host ấy đã được duyệt để active-scan.

### 16.2. Allowlist và exclude có lý do

Khi chuẩn bị ZAP Context/API:
- Include đúng host/path cho target.
- Exclude production domains, identity provider bên thứ ba trừ khi có quyền kiểm rõ.
- Exclude payment/webhook/email integration chưa được sandbox.
- Hạn chế method ghi hoặc route xóa khi chưa có điều kiện reset.
- Chỉ dùng tài khoản test, quyền tối thiểu.
- Ghi mọi loại trừ vào **coverage gaps**; không giấu đi để có báo cáo “sạch”.

### 16.3. Kỹ thuật bảo vệ vận hành

| Kiểm soát | Mục tiêu |
| --- | --- |
| **Rate limit/concurrency cap** | Tránh gửi tải bất thường |
| **Timeout và max duration** | Không để scan chạy không kiểm soát |
| **Request budget** | Giới hạn lượng thao tác được phép |
| **Health monitor** | Dừng khi lỗi 5xx, CPU, queue hoặc DB load tăng bất thường |
| **Fixture reset/snapshot** | Khôi phục dữ liệu khi test có side effect |
| **Feature/environment isolation** | Không chạm payment/email/webhook thật |
| **Kill switch & owner on-call** | Có người và cách dừng ngay |
| **Secret redaction** | Ngăn token/cookie/PII lọt vào log và report |
| **Auth healthcheck** | Biết khi scanner đã mất phiên |
| **Audit trail** | Gắn kết quả với phiên bản ứng dụng và phạm vi thật |

Cần xác minh công cụ và hạ tầng **thực sự thực hiện** các giới hạn này. Ghi một dòng vào YAML nội bộ mà không có script hoặc policy thi hành không đủ để bảo đảm an toàn.

## 17. Ví dụ công cụ: ZAP baseline và các mức scan

### 17.1. Baseline/passive-oriented scan

Trong staging đã được phê duyệt, một lệnh ví dụ:

```bash
zap-baseline.py \
  -t https://staging.example.test \
  -r zap-baseline.html \
  -J zap-baseline.json
```

Lệnh này chỉ minh họa chạy báo cáo baseline với target. Phải kiểm tra tên script và options theo bản ZAP/bản đóng gói đang dùng. Một baseline run:
- Có thể khám phá một số URL rồi áp passive checks.
- Không đồng nghĩa đã kiểm tích cực mọi injection class.
- Không tự có hai user/tenant để xác minh BOLA.
- Không tự biết SPA state hoặc GraphQL operations chưa được cung cấp.
- Không thể kết luận về route bị login redirect hoặc không được khám phá.

### 17.2. API scan dựa trên schema — cần bảo vệ kỹ hơn

Một lệnh tham khảo khi bản đóng gói cung cấp **ZAP API scan script**:

```bash
zap-api-scan.py \
  -t https://staging.example.test/openapi.json \
  -f openapi \
  -r zap-api.html \
  -J zap-api.json
```

**Cảnh báo quan trọng:** tùy script/phiên bản và flags, API scan có thể thực hiện **active checks** sau khi import API. Không chạy lệnh này trên hệ thống có operation ghi/side effect khi chưa kiểm soát phạm vi, phương thức, tài khoản, dữ liệu và scan policy.

Trước khi chạy:
1. Xác nhận URL schema và các `servers`/base paths trỏ **đúng môi trường được phép**.
2. Kiểm operation thực sự import, không chỉ số path.
3. Xác định rule active có thể gửi request nào.
4. Xem test data và session/CSRF cần thiết.
5. Giới hạn hoặc exclude operation phá hoại theo chính sách.
6. Chỉ kích hoạt khi có approval và cơ chế cleanup.

**Import schema là discovery, không phải xác minh** mọi operation đã được kiểm.

### 17.3. Tùy biến scan policy

Với các rule active của ZAP, tùy phiên bản/giao diện có thể điều khiển:
- Những rule nào được bật/tắt.
- Mức độ tấn công/strength và ngưỡng cảnh báo/threshold theo cơ chế tương ứng.
- Scope context.
- Những URL/parameter được bỏ qua.
- Giới hạn vận hành và authentication workflow.

**Không hiểu threshold là quyền cho phép quét.** Nó là tham số xử lý/report của rule, không thay host allowlist, approval, giới hạn tác dụng phụ hoặc trách nhiệm an toàn.

### 17.4. Các nhóm nên tách thành nhiều job

Một thiết kế thực tế:

```text
Job A: Passive baseline
  Scope: public + các response xác thực đã được tạo an toàn
  Output: header/cookie/disclosure review

Job B: Authenticated API policy tests
  Scope: buyer A/B, route đọc và negative permission cases
  Output: ma trận role-object expected/actual

Job C: Targeted active checks
  Scope: operation/parameter cụ thể đã được duyệt
  Output: findings + request budget + side-effect log

Job D: Business workflow review
  Scope: payment sandbox, order state transitions, export
  Output: policy oracle, integration tests, manual notes
```

Không gộp Job A–D thành một nút “Scan all” thiếu điều kiện và rồi xem kết quả 0 alerts là kết luận toàn ứng dụng.

## 18. Authentication và state quyết định nhóm phép thử có hiệu lực hay không

### 18.1. Một rule được bật nhưng scanner chưa login

Giả sử route `GET /api/orders/{id}` cần bearer token. Khi scanner gửi request anonymous:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"authentication_required"}
```

Đây là bằng chứng về **chặn anonymous** trong điều kiện đó, **không** phải bằng chứng app đã kiểm owner, injection hoặc logic trả đơn. Dù rule active đã bật, code xử lý đơn có thể chưa được thực thi.

### 18.2. Thiết kế healthcheck phiên

Đối với buyer test:
- Gọi `GET /api/me` hoặc endpoint tương đương.
- Xác minh đúng user alias, role và tenant.
- Kiểm tra có bị redirect login hoặc token hết hạn không.
- Lặp theo nhóm operation nếu scan kéo dài.
- Nếu phiên sai, dừng kịch bản cần auth và ghi **inconclusive/coverage gap**.

Không tự tăng quyền scanner lên admin để tránh 401; điều đó làm mất cơ sở kiểm các ranh giới buyer/tenant.

### 18.3. Cặp đối chứng quyền

| Request | Principal | Kỳ vọng |
| --- | --- | --- |
| `GET /api/orders/A1` | Alice test | 200 với dữ liệu đúng quyền |
| `GET /api/orders/B2` | Alice test | 403 hoặc 404 theo contract; không lộ B2 |
| `GET /api/orders/B2` | Bob test | 200 với dữ liệu đúng quyền |
| `PATCH /api/orders/B2` | Alice test | Từ chối và DB state không đổi |
| `GET /api/admin/orders` | Buyer test | Từ chối |
| `GET /api/admin/orders` | Admin test | Theo policy quản trị |

Một API test có thể lặp lại ma trận này. ZAP có thể làm proxy/công cụ hỗ trợ, nhưng **oracle quyền và dữ liệu thuộc ai** phải được cung cấp từ test plan.

## 19. Cân bằng độ bao phủ với hiệu năng scanner

Các tổ hợp **route × method × role × object × state × rule** có thể rất lớn. Không thể chọn rule tốt nếu thiếu chiến lược phạm vi.

### 19.1. Ưu tiên các ranh giới có tác động

Một cách hợp lý:
1. Mọi **endpoint nhạy cảm** cần có xác thực và kiểm quyền cơ bản.
2. Các **đường dữ liệu không tin cậy tới sink nguy hiểm** do SAST gợi ý được test mục tiêu.
3. Các **role/tenant boundaries** có test A/B.
4. Các **workflow state transitions** có oracle và dữ liệu chuẩn bị trước.
5. Các **route mới hoặc thay đổi** được kiểm thêm, nhưng không thay full review định kỳ.
6. Các nhóm passive ít tác động có thể được chạy rộng hơn.
7. Các nhóm active rủi ro cao chỉ triển khai theo phê duyệt và sandbox.

### 19.2. Ma trận chọn test theo sự kiện

| Sự kiện | Nhóm kiểm nên ưu tiên | Lý do |
| --- | --- | --- |
| PR thay controller, validation | SAST + unit/API tests; passive nếu có staging | Phản hồi nhanh ở đúng code thay đổi |
| PR thay quyền/tenant | Authorization tests A/B, method/route review | Một dòng policy có thể ảnh hưởng nhiều endpoint |
| Thay frontend render | DOM XSS tests ở workflow liên quan | Bề mặt sink browser thay đổi |
| Thay OpenAPI/schema | Import API và đối chiếu operation coverage | Scanner có thể bỏ route mới |
| Thay OAuth/session | Authentication/CSRF/token lifecycle checks | Session có thể hỏng giữa scan |
| Nâng framework/DB driver | SAST/rule review + runtime smoke/targeted checks | Semantics và đường dữ liệu có thể thay đổi |
| Trước release quan trọng | Full review theo rủi ro + targeted active trong sandbox | Kiểm các phần ngoài PR và rủi ro tích lũy |
| Sau sự cố BOLA | Regression A/B toàn nhóm chức năng tương tự | Tránh lỗi lặp ở endpoint khác |

### 19.3. Đo đúng loại coverage

Không chỉ ghi “scanner đã kiểm 90 URL”. Cần:
- Operation inventory dự kiến và số được import/discover.
- Số request đạt handler dưới đúng principal.
- Rule groups thực sự áp trên operation.
- Số test state/role/tenant có oracle.
- Các endpoint bị exclude và lý do.
- Authentication/CSRF failures, parser/schema errors.
- Tỷ lệ completion, thời hạn, số request và lỗi vận hành.

Một report có thể có ít alerts vì không vào được API; đó là **vấn đề chất lượng scan**, không phải tín hiệu an toàn.

## 20. Đọc báo cáo: phân biệt alert và kết luận

### 20.1. Tầng thông tin tối thiểu

| Loại thông tin | Mục tiêu |
| --- | --- |
| **Scan ID/revision** | Gắn report với image digest/commit và môi trường |
| **Scanner + add-on/rule versions** | Hiểu khả năng và khả năng so sánh |
| **Policy/rule groups enabled** | Biết công cụ đã được yêu cầu làm gì |
| **Target scope** | Host/route/method/role, exclusions |
| **Authenticated execution** | Biết các request đã ở đúng user/tenant chưa |
| **Passive/active status** | Đã chạy rule nào và kết thúc thế nào |
| **Findings + confidence** | Danh sách cảnh báo và bằng chứng |
| **Untested/inconclusive** | Những gì chưa thể kết luận |
| **Side-effect monitoring** | Bằng chứng scan không vượt giới hạn hoặc đã dừng |
| **Triage/remediation** | Finding thật, sai, chưa rõ và cách sửa |

### 20.2. Mẫu báo cáo tóm tắt (số minh họa)

```yaml
# Báo cáo tự mô tả; KHÔNG phải schema output của ZAP.
run:
  target: "https://staging.example.test"
  deployment_revision: "example-commit-and-image-digest"
  tool: "OWASP ZAP"
  tool_version: "record-real-version"
  policy: "targeted-input-checks"
  expected_operations: 28
  discovered_operations: 24
  reached_with_expected_identity: 19
  active_check_operations_completed: 7
  tested_business_authorization_cases: 8
  confirmed_findings: 1
  inconclusive_cases: 3
  excluded_operations:
    - "POST /api/payments/charge: live integration not sandboxed"
  scanner_errors:
    - "API auth expired for selected cases"
  credentials_in_report: false
  release_decision: "requires-manual-risk-review"
```

Không gán “PASS” cho 28 operation khi chỉ có 19 operation được tiếp cận với danh tính dự kiến. Cũng không suy ra rủi ro bằng phép chia số findings trên số URL.

### 20.3. False positive khi scanner chọn nhầm ngữ cảnh

Ví dụ scanner gắn nhãn “SQL injection” vì response chậm hơn nhưng môi trường staging đang chạy migration và có tải lớn. Khi triage:
1. Đọc request/response và rule.
2. Kiểm dữ liệu, response time và trạng thái hệ thống có thể gây nhiễu.
3. Tái hiện có đối chứng trong môi trường được phép.
4. Đối chiếu source query hoặc dataflow SAST.
5. Chỉ đánh dấu false positive khi có bằng chứng, không vì “có vẻ khó xảy ra”.

Ngược lại, 0 alerts có thể là **âm tính giả** nếu rule không bật, endpoint không được khám phá hoặc phiên đã hết hạn.

## 21. Tích hợp lựa chọn nhóm kiểm thử vào CI/CD

Mục tiêu là không chặn mọi PR bằng một active scan dài và rủi ro, nhưng cũng không dựa hoàn toàn vào scan passive.

### 21.1. Kiến trúc pipeline nhiều tầng

```mermaid
flowchart TD
    A["Pull request"] --> B["SAST: Semgrep / CodeQL"]
    B --> C["Security unit + API regression"]
    C --> D["Build / deploy staging cô lập"]
    D --> E["ZAP passive baseline + API discovery"]
    E --> F["Auth/session healthcheck"]
    F --> G["Targeted groups theo risk matrix"]
    G --> H["Active checks nếu đã phê duyệt"]
    H --> I["Business/manual validation"]
    I --> J["Triage, coverage, remediation"]
    J --> K["Release gate theo risk và bằng chứng"]
```

Có thể tổ chức:
- **PR:** SAST + unit/integration security tests nhanh, chọn phần cần kiểm theo thay đổi.
- **Staging mỗi lần deploy:** passive DAST có scope và auth coverage monitor.
- **Nightly/định kỳ:** authenticated API tests và các nhóm active đã được duyệt.
- **Trước release:** review thêm workflow nhạy cảm, RLS, export, thanh toán sandbox và các trường hợp chưa test.
- **Sau sự cố:** bổ sung regression test cho loại lỗi đã xác nhận.

Không phải bước nào cũng bắt buộc chạy ở mọi commit. Quan trọng là **phần chưa chạy được thể hiện trong report và có người sở hữu rủi ro**.

### 21.2. Policy CI minh họa

```yaml
# Pseudocode thiết kế pipeline, không phải GitHub Actions/GitLab/ZAP YAML.
security_validation:
  pr:
    required:
      - sast_success_with_expected_scope
      - security_unit_tests
      - authorization_negative_tests
    report_new_findings: true

  staging_baseline:
    prerequisites:
      - approved_target
      - correct_deployment_revision
      - safe_test_accounts_and_data
    tests:
      - passive_http_checks
      - api_operation_inventory
    fail_on:
      - scanner_failed
      - unexpected_target
    report_coverage_gaps: true

  targeted_active:
    require_approval: true
    groups_from_risk_register: true
    allowlist_hosts_and_operations: true
    prohibit_live_payments_and_external_webhooks: true
    enforce_request_budget: true
    stop_on_unexpected_side_effect: true
    cleanup_test_data: true
    scrub_credentials: true

  release:
    require:
      - risk_review_of_confirmed_findings
      - review_of_untested_critical_operations
      - evidence_matches_release_artifact
```

Các trường là **ý định kiểm soát**, không phải tùy chọn chạy được trong ZAP. Mọi giới hạn phải được triển khai thực sự qua CI, ZAP context/scan policy, test harness và hệ thống giám sát.

### 21.3. Khi nào chặn pipeline?

Phân biệt:
- **Scanner/configuration failure:** target sai, auth thất bại, API import lỗi, rule không nạp hoặc timeout trước khi đạt phạm vi cam kết. Đây là **analysis incomplete**.
- **Finding chưa triage:** dấu hiệu nghi ngờ cần xác minh; không tự là lỗ hổng thật.
- **Finding đã xác nhận:** có bằng chứng về vi phạm ở đúng bản triển khai/phạm vi và được đánh giá tác động.
- **Coverage gap chấp nhận có điều kiện:** hoạt động chưa kiểm, có chủ sở hữu, lý do và kế hoạch bù.
- **Regression security test failure:** bất biến bảo mật bị vi phạm trong test, có thể dùng để chặn merge/release theo policy.

Đừng chặn chỉ dựa vào số lượng “high alerts” của một policy chưa được cấu hình đúng và cũng đừng bỏ qua một kịch bản BOLA đã xác nhận chỉ vì ZAP baseline không báo alert.

## 22. Bài tập tình huống chọn nhóm phép thử

### Tình huống A — API công khai tìm kiếm sản phẩm

Hệ thống có `GET /api/catalog/search?q=...` và backend truy vấn dữ liệu. Không có tài khoản, dữ liệu chủ yếu public.

**Đề xuất:** passive response checks, input validation/injection checks giới hạn theo `q` trong staging, kiểm behavior và lỗi thông báo; dùng SAST để xem đường input→query. Không tự cần kiểm user A/B nếu tài nguyên thực sự public. Vẫn cần kiểm rate/availability theo mức được duyệt.

### Tình huống B — API đơn hàng nhiều tenant

Hệ thống dùng JWT, `GET /api/orders/{id}` trả dữ liệu riêng.

**Đề xuất:** ưu tiên kiểm quyền đối tượng A/B và tenant, xác minh token scope/identity; đọc code Java/Spring với Semgrep/CodeQL; passive/header checks bổ sung. Generic injection checks không thay thế authorization.

### Tình huống C — SPA không có link tới modal nhạy cảm

Scanner spider trang chủ và không thấy API thay đổi cấu hình ở modal quản trị.

**Đề xuất:** browser workflow hoặc import API schema, test role admin vs buyer, xem DOM sink và endpoint logic. Đánh dấu phần modal chưa được crawl, không báo toàn SPA an toàn.

### Tình huống D — Form dùng cookie + CSRF

Active scan gửi POST nhưng toàn `403`.

**Đề xuất:** kiểm session/CSRF và positive controls trước. Nếu 403 đến từ CSRF, chưa kiểm được authorization hoặc validation đằng sau; không tắt CSRF chỉ để scanner đi tiếp.

### Tình huống E — GraphQL chỉ có `/graphql`

Dashboard báo đã quét một URL và “100% endpoint coverage”.

**Đề xuất:** liệt kê operations, fields, resolvers và mutations; test object/field permission với roles; đánh giá input và giới hạn tài nguyên có kiểm soát. Không dùng URL count làm mẫu số.

### Tình huống F — Upload kích hoạt worker

Một file upload tạo job preview tốn CPU và lưu vào object storage.

**Đề xuất:** tách nhóm upload, dùng file test nhỏ, sandbox storage, giới hạn request và cleanup. Kiểm worker bằng integration harness và quyền download; không chạy active upload payload tùy ý.

### Tình huống G — Payment API chưa sandbox

`POST /payments/charge` còn kết nối cổng thanh toán thật trong staging.

**Đề xuất:** không active scan route này. Thiết lập sandbox/mocks, contract tests và kiểm quyền/logic trước khi bật phép thử. Ghi route bị loại cùng lý do, không tính là đã kiểm.

### Tình huống H — Semgrep báo DOM sink

Một trang dùng `innerHTML` với dữ liệu do người dùng có thể kiểm soát.

**Đề xuất:** ưu tiên browser/DOM-focused testing ở luồng đưa dữ liệu vào sink; xem output encoding và code. Passive chỉ kiểm header không đủ để phủ định XSS.

### Tình huống I — ZAP không có alert nhưng 70% API trả 401

Phiên test hết hạn giữa scan.

**Đề xuất:** phân loại kết quả incomplete; sửa auth/session management, chạy healthcheck user và quét lại trong cửa sổ được phép. Không tạo token vô hạn chỉ để có báo cáo xanh.

### Tình huống J — Một rule active cho kết quả bất thường

Scanner báo injection mức cao trên search API, nhưng kết quả tái hiện không ổn định vì cache/load.

**Đề xuất:** ghi request/response đã lọc, xem điều kiện rule, chạy đối chứng có kiểm soát và kiểm code. Không tự đóng là false positive cũng không tự xác nhận exploit.

### Tình huống K — File export có quyền rộng

Danh sách đơn hàng chỉ trả tenant A, nhưng export CSV dùng một truy vấn khác và trả dữ liệu tenant B.

**Đề xuất:** authorization business test cho export, đối chiếu số bản ghi/chủ sở hữu, review repository query. Passive scan header có thể hữu ích nhưng không chứng minh permission.

### Tình huống L — WebSocket handshake thành công

User A mở được WebSocket, sau đó subscribe topic tenant B và nhận sự kiện.

**Đề xuất:** kiểm quyền ở subscription/message layer bằng test script có A/B, không suy từ HTTP `101 Switching Protocols` rằng room permission đúng. Đối chiếu code handler và policy.

## 23. Bài thực hành: tự chọn nhóm cho một ứng dụng mẫu

Giả sử có ba thành phần:

```text
frontend: React SPA
backend: Spring Boot REST API
storage: PostgreSQL + object storage

API:
  GET  /api/catalog
  GET  /api/orders/{id}
  PATCH /api/orders/{id}
  GET  /api/orders/export
  POST /api/files/upload
  GET  /api/files/{id}/download
  POST /api/payments/charge

Roles:
  anonymous
  buyer-a (tenant A)
  buyer-b (tenant B)
  admin-test
```

**Yêu cầu bài tập:**
1. Phân nhóm route theo **public, read-private, write-private, export, upload, payment**.
2. Xác định ít nhất một phép **passive**, một phép **active có kiểm soát**, một phép **negative authorization test**, một phép **workflow test**.
3. Đặt ranh giới an toàn: route nào không active-scan khi chưa sandbox?
4. Liệt kê principal và dữ liệu cần seed.
5. Viết expected/actual cho A đọc A1, A đọc B2, buyer gọi admin, PATCH sai tenant, export cross-tenant.
6. Nêu phương pháp đối chiếu một finding từ Semgrep/CodeQL với kịch bản DAST.
7. Thiết kế report có phần **untested/inconclusive**.

Mẫu bảng để người học điền bằng kết quả thực:

| Operation | Giả thuyết rủi ro | Nhóm kiểm | Principal/fixture | Tác động & kiểm soát | Expected | Actual | Kết luận |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GET catalog | Response/input | Passive + input chọn lọc | Anonymous | Thấp, rate cap | Điền | Chưa chạy | Not tested |
| GET order | BOLA | Authz A/B | Alice, Bob, A1, B2 | Chỉ đọc | Điền | Chưa chạy | Not tested |
| PATCH order | Write authorization | Negative API test | Alice, đơn B | Reset DB | Điền | Chưa chạy | Not tested |
| GET export | Cross-tenant leak | Policy oracle | Buyer A/B | Dữ liệu giả | Điền | Chưa chạy | Not tested |
| POST upload | File processing | Sandbox lab | User test, file giả | Storage cleanup | Điền | Chưa chạy | Not tested |
| POST payment | Side effect | Sandbox/contract test | Payment test | **Không chạm live** | Điền | Chưa chạy | Excluded |

**Không điền “PASS” trước khi thực hiện.** Mục tiêu là có thể giải thích **vì sao một nhóm phép thử phù hợp, đã chạy trên đúng bề mặt nào và kết quả có giới hạn gì**.

## 24. Checklist chọn phép thử DAST có trách nhiệm

### Trước khi chọn nhóm

- [ ] Có inventory công nghệ từ nguồn đáng tin, không chỉ suy từ header.
- [ ] Biết bản deploy/commit và host thực sự được phép kiểm.
- [ ] Liệt kê operation, HTTP method, role, tenant và trạng thái nghiệp vụ quan trọng.
- [ ] Phân biệt ưu tiên rủi ro bảo mật với tác động có thể do phép quét gây ra.
- [ ] Có rule hoặc finding SAST giúp xác định luồng nguy hiểm cần test mục tiêu.
- [ ] Biết scanner/ZAP version, add-ons và khả năng hỗ trợ giao thức đang dùng.
- [ ] Có dữ liệu giả, tài khoản test và oracle cho quyền/workflow.
- [ ] Có host/operation allowlist và danh sách loại trừ với lý do.

### Khi cấu hình ZAP

- [ ] Đã tách discovery, passive, active và scripted business tests.
- [ ] Context/base URL và API schema trỏ đúng staging được duyệt.
- [ ] Rule/policy thực tế được bật phù hợp công nghệ và rủi ro.
- [ ] Authenticated scan kiểm đúng identity/role/tenant, không bị login redirect.
- [ ] Với CSRF/session, có positive control để chứng minh endpoint được tiếp cận.
- [ ] Với GraphQL/WebSocket, đo theo operation/message chứ không chỉ số URL.
- [ ] Active checks có timeout, giới hạn request, speed và stop condition được thi hành.
- [ ] Các route payment, delete, webhook, upload nguy hiểm đã được cô lập hoặc exclude.
- [ ] Proxy history, cookie, bearer token và response nhạy cảm được bảo vệ/redact.

### Khi đánh giá kết quả

- [ ] Biết operation nào đã discover/import, reached và test thực sự.
- [ ] Biết rule groups nào đã chạy, rule nào bị tắt và vì sao.
- [ ] Ghi rõ false positive, inconclusive, coverage gap và scanner error.
- [ ] Không coi “0 alerts” là “0 vulnerabilities”.
- [ ] Findings đã xác nhận có bước sửa đúng cơ chế và regression test.
- [ ] SAST/DAST được đối chiếu đúng commit và artifact.
- [ ] Release decision dựa trên rủi ro và bằng chứng, không chỉ một ngưỡng alerts.
- [ ] Môi trường test đã được cleanup/khôi phục, credential được thu hồi khi phù hợp.

### Ghi nhớ

- **Chọn nhóm phép thử** phải dựa trên **công nghệ, bề mặt, rủi ro và tác động kiểm thử**, không phải bật tất cả rule của scanner.
- **Passive scan** thích hợp với các dấu hiệu trong traffic đã quan sát, nhưng không thể tự chứng minh input validation hay quyền object trên những route không được kiểm.
- **Active scan** cần được giới hạn bởi host, operation, principal, dữ liệu và khả năng khôi phục; nhóm rule có rủi ro cao không được chạy tùy tiện.
- **REST, SPA, GraphQL và WebSocket** yêu cầu cách đo operation/role/state khác nhau; số URL không đủ để đo độ bao phủ.
- **BOLA, workflow và logic nghiệp vụ** cần oracle, thường từ kiểm thử thủ công hoặc scripted tests; chúng có thể được tự động hóa khi policy đã rõ.
- **Semgrep/CodeQL hỗ trợ ưu tiên**, còn **ZAP** kiểm hành vi runtime; cả hai đều có khả năng báo sai và bỏ sót.
- **Cấu hình quét thành công không chứng minh đã kiểm đầy đủ**: phải lưu scope, auth health, rules executed, findings và phần chưa được kiểm.
