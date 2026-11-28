# API gateway: cổng quản lý và bảo vệ giao diện API

**API gateway** là thành phần trung gian tiếp nhận request từ client hoặc hệ thống gọi, áp dụng chính sách chung rồi định tuyến request đến dịch vụ phía sau. Gateway thường đảm nhiệm một số chức năng như định tuyến, xác thực, kiểm tra token, giới hạn lưu lượng, chuyển đổi giao thức, ghi log, đo lường và bảo vệ request/response. Nó tạo một điểm quản lý tập trung cho các API được công bố qua gateway.

Trong quản lý bề mặt tấn công, gateway là một tài sản hạ tầng quan trọng và cũng là một điểm kiểm soát. Gateway có thể giúp tổ chức biết API nào được công bố, caller nào đang truy cập, chính sách nào được áp dụng và request đi đến backend nào. Tuy nhiên, gateway chỉ bảo vệ những luồng thực sự đi qua nó. Nếu backend có thể được truy cập trực tiếp, nếu route bị cấu hình sai hoặc nếu policy không kiểm tra quyền trên tài nguyên, gateway không thể tự động khắc phục các điểm yếu đó.

Vì vậy, cần kiểm kê gateway cùng listener, hostname, route, upstream, consumer, policy, credential, log và tài khoản quản trị. Mỗi API đi qua gateway vẫn cần được đánh giá theo operation, danh tính, quyền, dữ liệu và tác động nghiệp vụ. Mục tiêu là hiểu gateway đang kiểm soát phần nào của bề mặt tấn công, phần nào nằm ngoài nó và những đường nào có thể đi vòng qua điểm kiểm soát này.

## API gateway nằm ở đâu trong kiến trúc?

Gateway thường đứng giữa client và một hoặc nhiều backend. Client có thể là trình duyệt, ứng dụng di động, đối tác, service nội bộ hoặc workload. Gateway nhận request trên một hostname hoặc listener, xác định route, áp dụng policy và chuyển request đến upstream phù hợp.

~~~mermaid
flowchart LR
    WEB[Web application] --> GW[API gateway]
    MOBILE[Mobile app] --> GW
    PARTNER[Partner system] --> GW
    GW --> AUTH[Authentication / policy]
    AUTH --> ORDER[Order service]
    AUTH --> USER[Customer service]
    AUTH --> PAY[Payment adapter]
    ORDER --> DB[(Order database)]
    USER --> PII[(Customer data)]
    GW --> OBS[Logs / metrics / traces]
    ADMIN[Gateway administrators] --> CP[Control plane]
    CP --> GW
~~~

Trong kiến trúc này, gateway có thể là một dịch vụ được quản lý bởi nhà cung cấp cloud, một cụm proxy do tổ chức vận hành hoặc một lớp ingress trong nền tảng container. Cách triển khai khác nhau nhưng các câu hỏi bảo mật tương tự: ai có thể thay đổi cấu hình; request nào được chấp nhận; backend nào được gọi; quyền được kiểm tra ở đâu; và có thể truy cập backend bằng đường nào khác không.

### Data plane và control plane

Nhiều nền tảng gateway có thể phân biệt hai mặt phẳng:

- **Data plane:** nơi thực sự nhận và xử lý lưu lượng API, áp dụng route, xác thực, quota và chuyển tiếp request.
- **Control plane:** nơi quản trị viên hoặc hệ thống tự động tạo, sửa, triển khai policy, route, certificate và cấu hình gateway.

Hai mặt phẳng có rủi ro khác nhau. Data plane chịu ảnh hưởng trực tiếp từ request không tin cậy, lưu lượng lớn và lỗi policy runtime. Control plane có quyền thay đổi cách mọi API được công bố và bảo vệ; tài khoản quản trị hoặc pipeline cấu hình bị chiếm quyền có thể tạo route công khai, tắt xác thực hoặc chuyển lưu lượng sang backend không mong muốn.

Do đó, cần bảo vệ cả hai. Control plane nên dùng danh tính riêng, MFA, quyền tối thiểu, phê duyệt thay đổi và audit log. Data plane cần cấu hình an toàn, giới hạn tài nguyên, kiểm soát caller, giám sát và khả năng xử lý lỗi.

## Gateway khác gì reverse proxy, load balancer và service mesh?

Các thành phần này có thể cùng sử dụng proxy và định tuyến, nhưng mục tiêu và phạm vi thường khác nhau.

| Thành phần | Vai trò thường gặp | Khía cạnh bảo mật cần lưu ý |
|---|---|---|
| Reverse proxy | Nhận request thay backend, xử lý TLS, host/path routing và một số policy | Có thể công bố nhiều ứng dụng; cần kiểm soát host, header, upstream và đường truy cập trực tiếp |
| Load balancer | Phân phối lưu lượng đến nhiều instance hoặc vùng | Cần bảo vệ listener, health check, backend pool và cấu hình mạng |
| API gateway | Quản lý API và policy theo consumer, route hoặc operation | Cần kiểm soát authentication, authorization, quota, schema, API lifecycle và quản trị |
| Service mesh | Quản lý giao tiếp service-to-service, danh tính workload, mTLS và policy east-west | Cần bảo vệ control plane, workload identity, service authorization và cấu hình sidecar/proxy |
| Web application firewall (WAF) | Phân tích và lọc request HTTP theo quy tắc bảo vệ ứng dụng | Là lớp bổ sung; không thay thế xác thực, phân quyền nghiệp vụ hoặc kiểm tra dữ liệu trong ứng dụng |

Một sản phẩm có thể kết hợp nhiều vai trò. Ví dụ, API gateway có thể chạy trên reverse proxy; cloud load balancer có thể đứng trước gateway; service mesh bảo vệ giao tiếp nội bộ giữa gateway và backend. Inventory cần ghi đúng các lớp đang hiện diện và trách nhiệm của từng lớp, tránh giả định một sản phẩm duy nhất đang thực hiện mọi kiểm soát.

## Những chức năng bảo mật thường có ở API gateway

Không phải gateway nào cũng hỗ trợ mọi tính năng. Cần xác minh cấu hình và cách vận hành thực tế thay vì chỉ dựa vào danh sách tính năng của sản phẩm.

| Chức năng | Mục đích | Câu hỏi kiểm kê |
|---|---|---|
| Listener và routing | Nhận request và chọn upstream theo host, path, method hoặc header | Listener nào công khai? Route nào được bật? Backend đích là gì? |
| TLS termination | Kết thúc kết nối TLS từ client và có thể tạo kết nối TLS mới đến backend | Certificate nào được dùng? Kết nối gateway-backend có được mã hóa và xác minh không? |
| Authentication | Xác minh caller hoặc token | Dùng OAuth/OIDC, API key, mTLS hay cơ chế khác? Issuer và audience nào được chấp nhận? |
| Authorization / policy | Kiểm tra quyền theo consumer, scope, role, route hoặc operation | Policy có kiểm tra quyền object và tenant ở backend không? |
| Rate limiting và quota | Hạn chế tốc độ hoặc tổng lượng request | Giới hạn theo consumer, user, IP, route hay subscription? |
| Schema validation | Kiểm tra định dạng và cấu trúc request/response | Schema nào được áp dụng? Có kiểm tra ở backend nữa không? |
| Threat filtering | Chặn một số request bất thường hoặc mẫu tấn công phổ biến | Rule nào đang bật? Có quy trình tuning và xử lý false positive không? |
| Request/response transformation | Thay header, path, payload hoặc protocol | Có làm thay đổi ngữ nghĩa, danh tính hoặc dữ liệu không? |
| Caching | Lưu response để giảm tải và độ trễ | Dữ liệu cá nhân có thể lọt vào shared cache không? Cache key có đúng không? |
| Logging và telemetry | Ghi request metadata, lỗi, latency và sự kiện policy | Log có đủ caller và route nhưng tránh lưu token hoặc payload nhạy cảm không? |
| Developer portal / subscription | Quản lý consumer, sản phẩm API và credential | Ai được đăng ký? Credential có được cấp và thu hồi theo vòng đời không? |

Gateway có thể giảm số điểm cần cấu hình riêng lẻ, nhưng policy tập trung cũng tạo ra tác động rộng khi cấu hình sai. Một thay đổi route hoặc authentication dùng chung có thể ảnh hưởng nhiều API. Vì vậy, thay đổi cần được kiểm thử, review và triển khai theo quy trình phù hợp.

## Xác thực và phân quyền qua gateway

Gateway có thể xác minh danh tính caller trước khi chuyển request. Ví dụ, gateway kiểm tra chữ ký JWT, issuer, audience, thời hạn và scope; hoặc xác minh chứng thư client trong mô hình mTLS. Với API key, gateway có thể kiểm tra key và gắn consumer tương ứng.

Tuy nhiên, xác thực caller không đồng nghĩa caller được phép truy cập mọi tài nguyên. Có thể cần nhiều lớp quyết định:

1. Gateway xác minh request đến từ consumer hoặc principal hợp lệ.
2. Gateway kiểm tra policy ở mức API product, route, operation hoặc scope nếu có đủ ngữ cảnh.
3. Backend xác minh quyền nghiệp vụ, quyền trên object, tenant và trạng thái tài nguyên.
4. Dịch vụ dữ liệu áp dụng quyền và ranh giới truy cập phù hợp với danh tính workload.

Ví dụ, token có scope orders.read cho phép caller sử dụng chức năng đọc đơn hàng. Backend vẫn phải xác định caller có quyền đọc đúng orderId hay không. Nếu chỉ kiểm tra scope mà không kiểm tra quyền trên từng đơn hàng, người dùng có thể đọc dữ liệu của người khác bằng cách thay ID.

### Những điều cần xác minh trong policy

- Chỉ chấp nhận issuer, audience, thuật toán và loại token được phê duyệt.
- Kiểm tra chữ ký, thời hạn, not-before và các claim bắt buộc.
- Giới hạn scope, role và consumer theo API hoặc operation.
- Xác minh API key thuộc consumer nào, còn hiệu lực không và có phạm vi sử dụng phù hợp không.
- Xác định gateway truyền danh tính đến backend bằng cách nào và backend có tin header đó chỉ từ gateway không.
- Không coi header do client tự gửi như X-User, X-Role hoặc X-Tenant là bằng chứng danh tính.
- Kiểm tra quyền object, tenant và quy tắc nghiệp vụ tại backend.
- Có hành vi từ chối an toàn khi IdP, policy engine hoặc hệ thống kiểm tra credential không khả dụng.

Nếu gateway chuyển thông tin danh tính trong header, phải loại bỏ giá trị tương ứng do client cung cấp trước khi thêm header đã được xác minh. Backend cần chỉ chấp nhận thông tin danh tính từ đường kết nối đáng tin cậy, có xác thực giữa gateway và backend.

## TLS, mTLS và ranh giới kết nối

Gateway thường kết thúc TLS từ client để đọc request và áp dụng policy. Sau đó, nó có thể tạo một kết nối mới đến backend. Đây là hai đoạn kết nối riêng biệt và cần được đánh giá riêng.

- **Client đến gateway:** dùng TLS phù hợp, chứng thư đúng hostname, cấu hình giao thức và cipher theo chính sách hiện hành.
- **Gateway đến backend:** tiếp tục dùng TLS khi dữ liệu đi qua mạng hoặc ranh giới tin cậy; xác minh chứng thư backend và hostname thay vì chỉ mã hóa mà không xác thực đích.
- **mTLS:** có thể dùng để xác minh danh tính client hoặc workload ở một hoặc cả hai đoạn kết nối.
- **Certificate lifecycle:** theo dõi chủ sở hữu, nơi lưu private key, thời hạn, luân chuyển và thu hồi certificate.

Không nên giả định rằng kết nối gateway-backend an toàn chỉ vì hai thành phần nằm trong cùng VPC hoặc mạng nội bộ. Ranh giới mạng không thay thế danh tính và xác thực. Đồng thời, nếu TLS bị kết thúc tại gateway, cần bảo vệ dữ liệu trong bộ nhớ, log, cache và các kết nối phía sau.

## Rate limit, quota và bảo vệ tài nguyên

Gateway có thể áp dụng giới hạn theo API key, consumer, subscription, user, IP, route hoặc nhóm operation. Mục tiêu là giảm lạm dụng, kiểm soát chi phí và bảo vệ tính sẵn sàng.

Khi thiết kế giới hạn, cần xem xét:

- **Rate limit:** số request trong một khoảng thời gian.
- **Quota:** tổng lượng sử dụng trong chu kỳ hoặc gói dịch vụ.
- **Concurrency limit:** số request đồng thời hoặc tác vụ đang chạy.
- **Payload limit:** kích thước request và response.
- **Timeout:** thời gian tối đa chờ backend.
- **Burst handling:** cách xử lý lưu lượng tăng đột ngột trong giới hạn.
- **Retry policy:** tránh retry không giới hạn làm khuếch đại tải.

Giới hạn theo IP đơn lẻ có thể ảnh hưởng người dùng hợp lệ đứng sau NAT hoặc proxy. Với API có consumer identity, nên kết hợp giới hạn theo danh tính và tài nguyên. Các thao tác tốn tài nguyên như tìm kiếm, xuất báo cáo, upload hoặc GraphQL query có thể cần policy riêng.

Rate limit không thay thế kiểm tra quyền và không đảm bảo ngăn mọi hình thức từ chối dịch vụ. Cần kết hợp capacity planning, autoscaling, timeout, circuit breaker, bảo vệ backend và giám sát lưu lượng.

## Schema validation và xử lý request

Gateway có thể kiểm tra request theo schema: content type, kích thước, kiểu dữ liệu, trường bắt buộc và một số giới hạn định dạng. Điều này giúp loại bỏ request sai cấu trúc trước khi đến backend.

Tuy nhiên, schema hợp lệ không có nghĩa request hợp lệ về nghiệp vụ. Một request có thể đúng JSON schema nhưng vẫn yêu cầu chuyển tiền vượt hạn mức, cập nhật đơn hàng không thuộc caller hoặc cung cấp giá trị trạng thái không được phép. Backend vẫn cần kiểm tra validation nghiệp vụ, quyền và trạng thái.

Khi dùng request transformation, cần xác minh:

- Header hoặc parameter nào bị thêm, xóa hoặc ghi đè.
- Dữ liệu định danh có bị thay đổi hoặc bị client giả mạo không.
- Encoding, content type và canonicalization có nhất quán giữa gateway và backend không.
- Backend có hiểu cùng một request theo cách giống gateway không.
- Error response có tiết lộ thông tin nội bộ hoặc cấu hình không.

Khác biệt trong cách phân tích request giữa gateway và backend có thể tạo ra lỗ hổng xử lý request. Nên dùng cấu hình rõ ràng, kiểm thử các trường hợp biên và tránh biến đổi không cần thiết.

## Logging, monitoring và khả năng truy vết

Gateway là vị trí thuận lợi để quan sát lưu lượng API, nhưng log cần được thiết kế để hỗ trợ điều tra mà không làm lộ dữ liệu.

Metadata hữu ích thường gồm:

- Thời điểm và request/correlation ID.
- Host, route, operation và phiên bản API.
- Consumer hoặc principal đã được xác minh.
- Kết quả xác thực và policy decision.
- Upstream hoặc backend đích.
- HTTP status, latency, kích thước request/response và quota decision.
- Dấu hiệu lỗi, retry, timeout và circuit breaker.

Không ghi nguyên văn Authorization header, API key, cookie, private data hoặc payload nhạy cảm nếu không có lý do và biện pháp bảo vệ được phê duyệt. Có thể che hoặc loại bỏ trường nhạy cảm, giới hạn quyền truy cập log, thời hạn lưu và khả năng xuất dữ liệu.

Theo dõi các sự kiện như thay đổi route, tắt policy, thay certificate, cấp API key, tăng quota, thêm consumer, lỗi xác thực tăng đột biến và lưu lượng bất thường. Cần đồng bộ thời gian và liên kết log gateway với log backend để có thể theo dõi một request qua nhiều dịch vụ.

## Những rủi ro thường gặp ở API gateway

| Rủi ro | Vì sao xảy ra | Cách kiểm soát |
|---|---|---|
| Backend bypass | Backend có public listener hoặc route mạng cho phép truy cập trực tiếp | Giới hạn backend chỉ nhận từ gateway hoặc workload được phép; xác thực gateway-to-backend |
| Route quá rộng | Wildcard path/host hoặc default route vô tình công bố API | Dùng route rõ ràng, deny-by-default và review route mới |
| Authentication bypass | Route bị loại khỏi policy, policy gắn sai hoặc fail-open | Kiểm tra policy theo từng route/operation; kiểm thử negative case; fail closed cho API nhạy cảm |
| Tin header do client gửi | Gateway không xóa header giả mạo hoặc backend tin mọi nguồn | Strip và thiết lập lại header; xác thực kết nối gateway-backend |
| Token validation sai | Không kiểm tra issuer, audience, expiry hoặc thuật toán | Dùng cấu hình xác minh chặt chẽ và kiểm thử token hợp lệ/không hợp lệ |
| Quyền quá rộng | Scope hoặc API key được cấp cho toàn bộ API product | Credential riêng, scope tối thiểu và rà soát quyền theo consumer |
| CORS quá rộng | Cho phép origin không cần thiết hoặc phản chiếu origin tùy ý | Allowlist origin, method và header; không dùng CORS thay authorization |
| Cache rò rỉ dữ liệu | Cache key không xét danh tính hoặc response cá nhân bị lưu dùng chung | Tắt shared cache cho nội dung nhạy cảm hoặc thiết kế cache key/policy đúng |
| Log lộ secret | Ghi toàn bộ header hoặc body vào log | Redact dữ liệu, giới hạn trường, quyền truy cập và retention |
| Quản trị control plane yếu | Tài khoản admin hoặc pipeline cấu hình có quyền rộng | MFA, quyền tối thiểu, phê duyệt, tách nhiệm vụ và audit |
| Gateway đơn điểm lỗi | Cụm gateway hoặc phụ thuộc xác thực không có khả năng phục hồi phù hợp | Thiết kế HA, capacity, health check và kế hoạch phục hồi |
| Cấu hình không đồng bộ | Các instance hoặc môi trường chạy policy khác nhau | Version hóa cấu hình, triển khai có kiểm soát và xác minh trạng thái thực tế |

Một cấu hình mặc định an toàn cần từ chối route hoặc consumer chưa được khai báo, hạn chế quyền quản trị, yêu cầu TLS và có log cho các thay đổi quan trọng. Khi policy engine hoặc IdP gặp lỗi, quyết định có tiếp tục hay từ chối phải được xác định theo mức nhạy cảm của API; các API xử lý dữ liệu hoặc hành động quan trọng thường cần fail closed.

## Gateway không thay thế bảo mật backend

Gateway là một lớp kiểm soát tập trung, không phải ranh giới duy nhất của ứng dụng. Backend vẫn cần:

- Xác thực danh tính service hoặc caller theo mô hình tin cậy.
- Kiểm tra quyền chức năng, object, tenant và thuộc tính.
- Validation dữ liệu và quy tắc nghiệp vụ.
- Bảo vệ dữ liệu, database, file và message queue.
- Giới hạn tài nguyên và xử lý lỗi an toàn.
- Ghi audit cho thao tác có tác động.

Đặc biệt, cần ngăn đường truy cập vòng qua gateway. Có thể dùng private networking, security group/firewall, service identity, mTLS hoặc cơ chế tương đương để giới hạn backend. Không nên chỉ dựa vào một header bí mật hoặc giả định rằng request đến từ gateway vì địa chỉ IP nguồn có vẻ nội bộ.

Nếu có API nội bộ không đi qua gateway, hãy ghi nhận rõ lý do, owner, caller, cơ chế bảo vệ và cách giám sát. Không cần ép mọi giao tiếp service-to-service đi qua một gateway công khai nếu kiến trúc sử dụng service mesh hoặc lớp policy khác; điều quan trọng là có kiểm soát tương đương và bản đồ đầy đủ.

## Thiết kế API gateway có kiểm soát

Một quy trình thiết kế và vận hành có thể thực hiện theo các bước:

### 1. Xác định phạm vi và vai trò

Ghi rõ API product, môi trường, hostname, listener, consumer, backend và loại dữ liệu. Phân biệt public, partner, internal và management API. Xác định nhóm chịu trách nhiệm gateway, backend, danh tính, mạng và vận hành.

### 2. Lập bản đồ route và upstream

Liệt kê từng listener, hostname, base path, route, method, version và upstream. Ghi lại API nào được công bố, API nào chỉ nội bộ, route nào dùng wildcard và route mặc định xử lý thế nào. Đối chiếu với API inventory và specification.

### 3. Xác định chính sách caller

Với từng API hoặc operation, xác định consumer, phương thức xác thực, scope/role, quota, nguồn mạng và điều kiện bổ sung. Không dùng một policy chung quá rộng nếu các API có mức nhạy cảm hoặc hành động khác nhau.

### 4. Thiết kế kết nối đến backend

Xác định TLS/mTLS, backend identity, network path, firewall rule và cách truyền danh tính đã xác minh. Đảm bảo backend không thể bị truy cập trái phép qua listener khác hoặc địa chỉ công khai ngoài dự kiến.

### 5. Thiết lập giới hạn và validation

Định nghĩa request size, timeout, rate limit, quota, concurrency, retry và schema validation theo đặc tính từng API. Đặt giới hạn phù hợp với backend để gateway không tạo ra tải vượt quá khả năng xử lý.

### 6. Thiết lập logging và cảnh báo

Chọn metadata cần lưu, redaction, retention, quyền đọc log và cảnh báo. Liên kết request ID từ gateway đến backend. Xác định ai nhận cảnh báo và quy trình xử lý khi policy bị thay đổi hoặc có dấu hiệu bypass.

### 7. Kiểm thử policy trước khi phát hành

Dùng request hợp lệ và không hợp lệ để xác minh route, token, scope, method, quota, header, TLS và backend access. Thử cả đường đi qua gateway lẫn xác nhận backend từ chối đường truy cập trực tiếp không được phép. Dùng môi trường và tài khoản thử nghiệm có phạm vi.

### 8. Version hóa và rà soát

Lưu cấu hình gateway dưới dạng có thể review, version hóa và triển khai có kiểm soát. Ghi người yêu cầu, người phê duyệt, thay đổi policy, thời điểm, môi trường và kết quả kiểm thử. Rà soát định kỳ route không còn dùng, consumer, key, certificate, quyền quản trị và backend.

## Thiết kế bản ghi gateway inventory

Gateway cũng cần một bản ghi trong asset inventory và các liên kết đến API được quản lý.

| Trường | Nội dung cần ghi |
|---|---|
| Gateway ID | Định danh ổn định của gateway hoặc gateway instance |
| Tên và nền tảng | Tên dịch vụ, sản phẩm hoặc nhà cung cấp |
| Owner | Nhóm vận hành, nhóm API và đầu mối bảo mật |
| Environment | Development, staging, production hoặc môi trường khác |
| Control plane | Console/API quản trị, tenant, quyền admin và pipeline cấu hình |
| Data plane | Listener, IP/hostname, port, region và instance |
| Exposure | Public, partner, internal hoặc management |
| Routes | Host, path, method, version và API product |
| Upstreams | Backend, service, cluster hoặc provider đích |
| Policies | Authentication, authorization, quota, validation, CORS và WAF |
| Certificates | Certificate, issuer, owner, nơi lưu key và thời hạn |
| Network controls | Ingress/egress, firewall, private link và mTLS |
| Consumers | Ứng dụng, đối tác, workload và subscription |
| Observability | Log, metric, trace, alert và retention |
| Lifecycle | Active, migration, deprecated hoặc retired |
| Evidence | IaC, gateway export, change record, test và owner confirmation |
| Last verified | Ngày xác minh và trạng thái dữ liệu |

Không lưu private key, API key hoặc token trong inventory. Chỉ ghi metadata và tham chiếu đến hệ thống quản lý bí mật phù hợp.

## Ví dụ: gateway cho Order API

Một nền tảng thương mại điện tử công bố Order API cho website và ứng dụng di động, đồng thời có endpoint webhook dành cho đối tác vận chuyển. Gateway định tuyến request đến Order service và áp dụng xác thực, quota cùng logging.

| Route / operation | Consumer | Policy tại gateway | Kiểm soát backend cần có |
|---|---|---|---|
| GET /orders | Web, mobile | Xác minh token, scope orders.read, quota theo consumer | Chỉ trả đơn thuộc customer và tenant hiện tại |
| GET /orders/{orderId} | Web, mobile | Xác minh token, scope orders.read | Kiểm tra quyền trên orderId |
| POST /orders/{orderId}/cancel | Web, mobile | Xác minh token, scope orders.cancel, giới hạn tần suất | Kiểm tra trạng thái đơn, quyền hủy và chống thao tác lặp |
| POST /partner/shipping-events | Đối tác vận chuyển | Xác minh partner identity và chữ ký theo cấu hình | Xác minh sự kiện, trạng thái và tính idempotent |

Gateway ghi request ID, consumer, route, policy decision, status và latency. Backend ghi principal, order ID, hành động và kết quả nghiệp vụ mà không lưu token hoặc dữ liệu thanh toán nguyên văn.

Trong ví dụ này, nếu Order service vẫn có public listener cho phép truy cập trực tiếp, caller có thể bỏ qua quota hoặc policy của gateway. Cần giới hạn listener và xác thực kết nối service-to-service. Đồng thời, gateway không thể tự quyết định khách hàng có sở hữu một order hay không nếu backend không kiểm tra quan hệ đó.

## Ưu tiên rủi ro và chỉ số quản trị

Những gateway hoặc route nên được ưu tiên rà soát gồm:

- Gateway public quản lý API chứa dữ liệu cá nhân, tài chính hoặc bí mật nghiệp vụ.
- Route quản trị, cấp credential, thay đổi quyền hoặc thực hiện thao tác không thể đảo ngược.
- Backend có listener công khai hoặc đường truy cập ngoài gateway.
- Policy dùng wildcard, default route hoặc rule miễn xác thực không có owner.
- Consumer hoặc API key dùng chung, scope rộng hoặc không có ngày hết hạn.
- Gateway control plane có quyền admin rộng hoặc pipeline triển khai không được bảo vệ.
- Kết nối gateway-backend không xác minh danh tính hoặc không mã hóa theo yêu cầu.
- Log có thể chứa token, cookie hoặc payload nhạy cảm.
- API cũ, route không có consumer rõ ràng hoặc cấu hình khác nhau giữa môi trường.

Các chỉ số hữu ích gồm số API/route đã được đăng ký, tỷ lệ route có owner và policy xác minh, số backend có thể truy cập trực tiếp, số credential sắp hết hạn, số route không có traffic nhưng chưa xác minh, tỷ lệ cấu hình được version hóa, số thay đổi control plane được review và thời gian xử lý cấu hình sai.

Chỉ số cần phân biệt route không có lưu lượng trong cửa sổ quan sát với route đã xác nhận ngừng. Không xóa route chỉ dựa trên log ít request; cần xác minh consumer và phụ thuộc trước khi ngừng.

## Những nhầm lẫn thường gặp

- **Có API gateway nghĩa là mọi API đều được bảo vệ.** Backend hoặc API nội bộ có thể không đi qua gateway.
- **Gateway xác thực token là đủ.** Backend vẫn cần kiểm tra quyền trên object, tenant và quy tắc nghiệp vụ.
- **Mạng riêng đồng nghĩa backend an toàn.** Cần danh tính workload, quyền và giới hạn kết nối phù hợp.
- **WAF thay thế API authorization.** WAF lọc một số request; nó không biết đầy đủ caller có quyền trên từng tài nguyên hay không.
- **TLS kết thúc ở gateway nghĩa là dữ liệu luôn được mã hóa.** Đoạn kết nối đến backend cần được đánh giá riêng.
- **Một policy áp dụng cho mọi route là đơn giản và an toàn.** API có dữ liệu, consumer và tác động khác nhau cần policy tương xứng.
- **Log càng nhiều càng tốt.** Log toàn bộ header và body có thể làm lộ token, cookie hoặc dữ liệu nhạy cảm.
- **Gateway chỉ là thành phần vận hành.** Control plane có thể thay đổi toàn bộ cách API được công bố và bảo vệ, nên cần được xem là tài sản đặc quyền.
- **API không có traffic có thể xóa ngay.** Cần kiểm tra consumer hiếm, lịch chạy dài và phụ thuộc đối tác.

## Tự kiểm tra

1. Phân biệt data plane và control plane của API gateway. Vì sao cần bảo vệ cả hai?
2. API gateway khác reverse proxy, load balancer và service mesh ở mục tiêu nào?
3. Vì sao xác minh token tại gateway chưa đủ để bảo vệ dữ liệu của từng khách hàng?
4. Cần kiểm soát những gì trên kết nối từ gateway đến backend sau khi TLS kết thúc ở gateway?
5. Những cấu hình nào có thể tạo đường bypass gateway?
6. Vì sao cần redaction khi ghi log request và response?
7. Những trường nào nên có trong gateway inventory để theo dõi route, policy, consumer và backend?

## Kết luận

API gateway là điểm trung gian để định tuyến, áp dụng policy và quan sát lưu lượng API. Quản lý an toàn cần kiểm kê cả data plane và control plane, xác định rõ listener, route, consumer, upstream, credential, policy, certificate và log. Gateway có thể xác minh caller, giới hạn lưu lượng và chuẩn hóa kiểm soát, nhưng backend vẫn phải thực hiện phân quyền nghiệp vụ và bảo vệ dữ liệu. Khi kiểm soát đường truy cập trực tiếp, bảo vệ quản trị, version hóa cấu hình và đối soát inventory thường xuyên, tổ chức có thể hiểu rõ hơn gateway đang bảo vệ phần nào của attack surface và giảm rủi ro cấu hình sai.
