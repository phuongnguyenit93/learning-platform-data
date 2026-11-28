# Endpoint inventory

Một hệ thống có thể có hàng trăm giao diện để nhận yêu cầu, dữ liệu hoặc thao tác: route của ứng dụng web, API, webhook, cổng quản trị, dịch vụ mạng, điểm cuối xác thực, endpoint của cloud và giao diện do đối tác cung cấp. Những giao diện này là nơi tác nhân tương tác với hệ thống và có thể trở thành điểm bắt đầu của một đường tấn công.

**Endpoint inventory** là danh mục có cấu trúc về các endpoint mà hệ thống cung cấp, sử dụng hoặc có thể tiếp cận. Danh mục cần mô tả endpoint nằm ở đâu, phục vụ chức năng gì, ai sở hữu, ai có thể gọi, dữ liệu và quyền nào đi qua, kết nối tới thành phần nào và kiểm soát bảo mật nào đang áp dụng. Đây là một phần cốt lõi của attack surface inventory trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**.

Trong bài này, “endpoint” chủ yếu chỉ giao diện hoặc điểm cuối dịch vụ, chẳng hạn API route, URL, cổng mạng, webhook hay giao diện quản trị. Cần phân biệt nghĩa này với **endpoint device** trong quản lý thiết bị đầu cuối, vốn chỉ laptop, desktop hoặc máy chủ được bảo vệ bằng EDR. Thiết bị có thể là host asset; các endpoint dịch vụ chạy trên host hoặc được cung cấp qua nền tảng là những điểm tương tác cần kiểm kê riêng.

## 1. Endpoint là gì và vì sao cần kiểm kê?

Endpoint là địa chỉ hoặc giao diện cụ thể mà qua đó một hệ thống nhận hoặc gửi yêu cầu, dữ liệu, sự kiện hay lệnh. Endpoint có thể được truy cập qua HTTP(S), giao thức mạng, kênh quản trị, cơ chế định danh hoặc giao diện điều khiển cloud.

Ví dụ:

- POST /api/v1/orders tạo đơn hàng trong ứng dụng.
- https://api.example.test/v1/customers/{id} trả về thông tin khách hàng theo quyền.
- Webhook nhận trạng thái thanh toán từ nhà cung cấp.
- Cổng SSH hoặc RDP dùng để quản trị host.
- Endpoint OAuth callback tiếp nhận kết quả xác thực từ identity provider.
- Kubernetes API server hoặc cloud management API điều khiển tài nguyên.
- Endpoint health hoặc metrics cung cấp trạng thái dịch vụ cho hệ thống giám sát.

Mỗi endpoint có thể mở ra một tập hành động và tài nguyên khác nhau. Một endpoint chỉ trả về trạng thái sống có thể có tác động nhỏ; endpoint quản trị có thể thay đổi cấu hình, tạo tài khoản hoặc triển khai mã. Endpoint công khai có yêu cầu đăng nhập vẫn là điểm có thể được Internet tiếp cận và cần được kiểm soát.

Nếu danh mục endpoint thiếu hoặc lỗi thời, tổ chức có thể:

- Bỏ sót route cũ, endpoint thử nghiệm hoặc giao diện quản trị còn hoạt động.
- Không biết endpoint nào nhận dữ liệu nhạy cảm hoặc có quyền thực hiện thao tác quan trọng.
- Không xác định được nhóm chịu trách nhiệm khi phát hiện lỗ hổng.
- Kiểm thử sai phạm vi hoặc bỏ qua một điểm vào đang được sử dụng.
- Không phát hiện endpoint mới được thêm qua bản phát hành, cấu hình cloud hoặc tích hợp đối tác.
- Giữ lại endpoint và thông tin xác thực sau khi chức năng hoặc nhà cung cấp đã ngừng sử dụng.

Endpoint inventory giúp chuyển câu hỏi “hệ thống có những điểm vào nào?” thành một danh sách có thể xác minh, phân loại, giao owner, gia cố và theo dõi thay đổi.

## 2. Những nhóm endpoint cần đưa vào inventory

Không nên chỉ thu thập API công khai. Endpoint có thể tồn tại ở lớp ứng dụng, mạng, cloud, danh tính, vận hành và chuỗi cung ứng.

| Nhóm | Ví dụ | Nội dung cần chú ý |
|---|---|---|
| Web application | Trang đăng nhập, đăng ký, tìm kiếm, tải tệp, trang quản trị | URL/path, HTTP method, phiên, vai trò và dữ liệu đầu vào/đầu ra |
| API | REST, GraphQL, gRPC, RPC, WebSocket | Route, operation, schema, xác thực, phân quyền, giới hạn và phiên bản |
| Webhook và callback | Sự kiện thanh toán, thông báo giao hàng, OAuth callback | Nguồn gửi, chữ ký, chống phát lại, tính lặp và cách xử lý dữ liệu |
| Network service | SSH, RDP, DNS, SMTP, database listener, file sharing | IP, port, protocol, nguồn được phép, danh tính và vùng mạng |
| Identity endpoint | SSO, token, authorization, password reset, MFA enrollment | Luồng xác thực, redirect URI, scope, token, khôi phục và chống lạm dụng |
| Cloud/control plane | Cloud API, Kubernetes API, dashboard, metadata service | Quyền IAM, phạm vi tài nguyên, nguồn truy cập và khả năng thay đổi hạ tầng |
| Management interface | Admin console, bastion, remote support, hypervisor interface | Quyền đặc quyền, MFA, phê duyệt, ghi log và phân đoạn mạng |
| Monitoring/diagnostic | Health, readiness, metrics, tracing, debug, profiling | Thông tin lộ ra, quyền truy cập và khả năng làm lộ cấu hình hoặc dữ liệu |
| Build/deploy | CI trigger, artifact registry API, package registry, deployment endpoint | Ai có thể kích hoạt, nguồn mã, secrets, artifact và quyền triển khai |
| Third-party integration | API nhà cung cấp, SaaS connector, endpoint đồng bộ dữ liệu | Chủ sở hữu quan hệ, dữ liệu trao đổi, quyền và trách nhiệm hai bên |

Một endpoint có thể thuộc nhiều nhóm. Ví dụ, endpoint webhook là API nhận dữ liệu từ đối tác; endpoint OAuth callback vừa là giao diện ứng dụng vừa nằm trong luồng danh tính. Hãy gắn nhiều nhãn khi cần, nhưng giữ một bản ghi chuẩn cho cùng một endpoint để tránh đếm trùng.

## 3. Phạm vi và cấu trúc bản ghi

Trước khi thu thập, xác định rõ hệ thống, môi trường, tài khoản cloud, miền mạng, sản phẩm, phiên bản API và các bên tích hợp nằm trong phạm vi. Cần quyết định inventory ghi nhận endpoint đang hoạt động, endpoint được khai báo nhưng chưa triển khai, hay cả hai. Hai trạng thái này nên được phân biệt rõ.

### 3.1. Các trường cốt lõi

| Trường | Nội dung |
|---|---|
| Endpoint ID | Mã định danh ổn định trong inventory |
| Tên và mô tả | Tên dễ nhận biết và chức năng nghiệp vụ |
| Địa chỉ | URL, hostname, IP, port, path hoặc tên operation |
| Giao thức | HTTP(S), gRPC, TCP, UDP, SSH, RDP hoặc giao thức khác |
| Method/operation | GET, POST, mutation, RPC method, lệnh hoặc thao tác được hỗ trợ |
| Hệ thống và thành phần | Ứng dụng, dịch vụ, gateway, host, cluster hoặc cloud resource |
| Môi trường | Production, staging, development, test hoặc lab |
| Mức phơi bày | Internet-facing, partner-facing, internal, management hoặc restricted |
| Chủ sở hữu | Business owner, technical owner và nhóm vận hành |
| Xác thực và phân quyền | Cơ chế xác thực, danh tính được chấp nhận, vai trò và quyền |
| Dữ liệu | Loại dữ liệu nhận, trả về, xử lý hoặc chuyển tiếp |
| Phụ thuộc | Dịch vụ, cơ sở dữ liệu, queue, API hoặc nhà cung cấp được gọi |
| Kiểm soát | WAF, gateway policy, validation, rate limit, logging, monitoring và network rule |
| Trạng thái | Discovered, verified, approved, deprecated, disabled hoặc removed |
| Nguồn và thời điểm | Nguồn phát hiện, lần xác minh gần nhất và độ tin cậy |

Không phải endpoint nào cũng có method hoặc URL. Với dịch vụ TCP, có thể ghi protocol/port; với GraphQL, ghi endpoint cùng operation và quyền tương ứng; với cloud API, ghi service, action và resource scope; với endpoint quản trị, ghi giao diện và cơ chế truy cập.

### 3.2. Ví dụ bản ghi endpoint

| Thuộc tính | Giá trị minh họa |
|---|---|
| Endpoint ID | EP-PROD-014 |
| Tên | Tạo đơn hàng |
| Địa chỉ | POST /api/v1/orders |
| Thành phần | Order API qua API Gateway |
| Môi trường/phơi bày | Production / Internet-facing |
| Xác thực | Access token của người dùng |
| Phân quyền | Chỉ tạo đơn trong ngữ cảnh tài khoản hiện tại |
| Dữ liệu | Địa chỉ giao hàng, sản phẩm, thông tin đơn |
| Phụ thuộc | Order service, inventory service, database |
| Kiểm soát | Schema validation, object-level authorization, rate limit, audit log |
| Chủ sở hữu | Nhóm Order Platform |
| Trạng thái | Verified |

Đây là ví dụ về cách ghi nhận, không phải cấu hình bảo mật mặc định cho mọi API. Các giá trị trong inventory phải lấy từ hệ thống thực tế và được owner xác minh.

## 4. Khám phá endpoint từ nhiều nguồn

Endpoint có thể được khai báo trong mã, tạo ra khi triển khai hoặc xuất hiện từ cấu hình nền tảng. Do đó, nên kết hợp nguồn thiết kế với nguồn runtime.

| Nguồn | Có thể phát hiện | Điểm cần xác minh |
|---|---|---|
| API gateway và reverse proxy | Route, method, hostname, policy và lưu lượng | Route nào đang bật, route nào chỉ tồn tại trong cấu hình cũ |
| OpenAPI/Swagger, GraphQL schema, gRPC descriptors | API operation, schema và phiên bản | Định nghĩa có khớp runtime không; operation nào bị ẩn hoặc không còn dùng |
| Mã nguồn và framework routing | Route được khai báo, controller, middleware và callback | Điều kiện bật theo cấu hình, feature flag và môi trường |
| WAF, CDN và load balancer | Hostname, path, rule và lưu lượng vào | Endpoint sau proxy, đường vòng tránh gateway và cấu hình nguồn |
| Cloud inventory và network scan được phê duyệt | IP, port, listener, load balancer và service | Chủ sở hữu, chức năng và nguồn truy cập hợp lệ |
| Service mesh và orchestrator | Service, ingress, route, port và kết nối service-to-service | Endpoint nội bộ, policy mạng và workload đang chạy |
| IAM/identity provider | Redirect URI, token endpoint, SSO, SCIM và federation | Client nào sử dụng, scope và luồng đăng nhập |
| CI/CD và artifact registry | Trigger, webhook, package/image API và deployment interface | Ai có thể kích hoạt và quyền của pipeline |
| Log và telemetry | Endpoint thực sự được gọi, nguồn gọi và lỗi | Log có đủ mẫu, thời gian lưu và định danh request không |
| Tài liệu nhà cung cấp | API và endpoint tích hợp được công bố | Phiên bản đang sử dụng và cấu hình tenant thực tế |

### Quy trình khám phá

1. Chọn phạm vi và liệt kê các hệ thống nguồn có thẩm quyền.
2. Trích xuất endpoint từ cấu hình gateway, schema, mã nguồn và nền tảng runtime.
3. Chuẩn hóa hostname, path, method, port, protocol, service và environment.
4. Gắn endpoint với ứng dụng, host, workload, cloud resource và owner.
5. Đối chiếu endpoint được khai báo với endpoint quan sát trong runtime.
6. Xác minh các endpoint không rõ nguồn, không có owner, ít được sử dụng hoặc xuất hiện ngoài quy trình.
7. Lưu nguồn, thời điểm và mức độ tin cậy cho mỗi bản ghi.

Không nên coi một endpoint không xuất hiện trong log là endpoint không tồn tại. Nó có thể ít được gọi, chỉ được sử dụng trong tình huống khẩn cấp, hoặc log chưa bao phủ gateway và mạng tương ứng. Ngược lại, một route xuất hiện trong schema không có nghĩa nó đang được triển khai và truy cập được. Cần xác minh trạng thái thực tế.

## 5. Chuẩn hóa, khử trùng lặp và quản lý phiên bản

Các hệ thống khác nhau có thể ghi cùng một endpoint theo nhiều cách. Ví dụ:

- URL đầy đủ gồm hostname và path.
- Hostname riêng trong một trường, path riêng trong trường khác.
- Route ở gateway và route nội bộ của service phía sau.
- Một operation có tên trong GraphQL hoặc RPC.

Để tránh tạo nhiều bản ghi cho cùng một điểm, hãy xác định danh tính endpoint dựa trên ngữ cảnh. Với HTTP, khóa đối chiếu có thể kết hợp ứng dụng, môi trường, hostname, method và path chuẩn hóa. Với dịch vụ mạng, dùng thành phần, môi trường, địa chỉ hoặc service identity, port và protocol. Với API operation, thêm tên operation hoặc schema version khi cần.

Các nguyên tắc chuẩn hóa:

- Chuẩn hóa chữ hoa/chữ thường theo quy tắc của giao thức và ứng dụng; không tự ý thay đổi path có phân biệt chữ hoa/chữ thường.
- Phân biệt hostname công khai, hostname nội bộ và hostname của upstream.
- Ghi rõ path parameter, query parameter và phần giá trị mẫu; tránh lưu token hoặc dữ liệu cá nhân thực tế trong URL.
- Phân biệt endpoint logic với từng địa chỉ triển khai ở production, staging hoặc region khác nhau.
- Ghi nhận version và trạng thái deprecation; không gộp API v1 và v2 nếu quyền hoặc hành vi khác nhau.
- Giữ quan hệ giữa endpoint gateway và endpoint upstream để nhìn thấy đường chuyển tiếp.

Nếu hai endpoint có cùng địa chỉ nhưng khác method, xác thực hoặc chức năng, chúng cần được phân biệt. Một route GET /accounts/{id} và DELETE /accounts/{id} có tác động khác nhau dù dùng chung path.

## 6. Phân loại mức phơi bày và mức nhạy cảm

### 6.1. Mức phơi bày

- **Internet-facing:** có thể được gọi từ Internet, trực tiếp hoặc qua CDN, WAF, gateway.
- **Partner-facing:** chỉ dành cho hệ thống hoặc danh tính đối tác đã xác định.
- **Internal:** chỉ có thể truy cập từ mạng hoặc workload nội bộ.
- **Management:** cung cấp khả năng quản trị hoặc thay đổi cấu hình.
- **Restricted:** chỉ dành cho vùng hoặc danh tính được kiểm soát đặc biệt.

Phân loại theo đường truy cập thực tế. Một endpoint không có DNS công khai vẫn có thể bị gọi qua IP, VPN, peering hoặc một dịch vụ trung gian. Endpoint “internal” cũng có thể bị tiếp cận sau khi một workload nội bộ bị xâm nhập.

### 6.2. Mức nhạy cảm và tác động

Đánh giá chức năng, dữ liệu và quyền mà endpoint cung cấp:

| Nhóm tác động | Ví dụ | Câu hỏi |
|---|---|---|
| Thông tin công khai | Trang trạng thái, nội dung tĩnh | Có vô tình lộ metadata, phiên bản hoặc thông tin nội bộ không? |
| Dữ liệu người dùng | Hồ sơ, đơn hàng, lịch sử giao dịch | Có kiểm tra quyền trên từng đối tượng và từng trường không? |
| Dữ liệu nhạy cảm | Hồ sơ cá nhân, tài chính, bí mật nghiệp vụ | Có giới hạn trường, ghi log an toàn và bảo vệ dữ liệu không? |
| Thao tác nghiệp vụ | Tạo thanh toán, hủy đơn, hoàn tiền | Có kiểm tra trạng thái, quyền, tính lặp và chống lạm dụng không? |
| Quản trị | Tạo tài khoản, thay đổi role, cấu hình hệ thống | Có MFA, phê duyệt, giới hạn nguồn và audit log không? |
| Điều khiển hạ tầng | Triển khai, quản lý cluster, IAM hoặc network | Có tách quyền, kiểm soát thay đổi và xác minh nguồn thực thi không? |

Mức rủi ro tăng khi endpoint dễ tiếp cận, xử lý dữ liệu quan trọng, có quyền lớn hoặc kết nối tới nhiều thành phần. Một endpoint nội bộ có quyền triển khai production có thể cần ưu tiên cao hơn một endpoint công khai chỉ trả nội dung tĩnh.

## 7. Đánh giá kiểm soát bảo mật theo endpoint

Inventory cần ghi nhận kiểm soát đang áp dụng và bằng chứng xác minh, không chỉ ghi “có bảo mật”. Các câu hỏi dưới đây giúp đánh giá endpoint theo chức năng.

### Xác thực và phân quyền

- Endpoint có yêu cầu xác thực khi chức năng hoặc dữ liệu cần bảo vệ không?
- Có kiểm tra quyền ở từng tài nguyên và từng thao tác, thay vì chỉ kiểm tra người dùng đã đăng nhập?
- Danh tính dịch vụ được xác thực giữa các thành phần như thế nào?
- Token có scope, audience, thời hạn và khả năng thu hồi phù hợp không?
- Luồng đăng nhập, reset mật khẩu, MFA và OAuth callback có kiểm tra trạng thái và redirect URI không?

### Kiểm tra dữ liệu và xử lý yêu cầu

- Có xác thực schema, kiểu dữ liệu, độ dài, kích thước và định dạng không?
- Có kiểm soát upload, download, file type, archive và nội dung do người dùng cung cấp không?
- Có giới hạn query complexity, pagination, batch size và thời gian xử lý không?
- Có kiểm tra dữ liệu đầu ra trước khi chuyển sang hệ thống khác không?
- Có xử lý an toàn lỗi, exception và thông tin debug không?

### Giới hạn lạm dụng và tính sẵn sàng

- Có rate limit, quota, concurrency limit hoặc giới hạn theo danh tính/tenant không?
- Có bảo vệ khỏi request lặp, replay, brute force và tự động hóa lạm dụng không?
- Có timeout, circuit breaker và giới hạn tài nguyên phù hợp không?
- Có theo dõi lưu lượng bất thường, tỷ lệ lỗi và thay đổi đột ngột về nguồn gọi không?

### Mạng, cấu hình và vận hành

- Endpoint có đi qua gateway, WAF hoặc proxy theo thiết kế không?
- Có đường truy cập trực tiếp tới upstream bỏ qua kiểm soát trung tâm không?
- Có tắt debug, test route và giao diện không cần thiết trong production không?
- Endpoint có log request ID, danh tính và kết quả mà không ghi lộ secrets hoặc dữ liệu nhạy cảm không?
- Có owner, lịch rà soát và quy trình thu hồi rõ ràng không?

Một kiểm soát chỉ nên được đánh dấu đã xác minh khi có bằng chứng phù hợp, chẳng hạn policy gateway, cấu hình IAM, kết quả kiểm thử được phê duyệt hoặc log thể hiện hành vi. Tên sản phẩm bảo mật trong kiến trúc chưa đủ để chứng minh policy đang bật cho endpoint cụ thể.

## 8. Theo endpoint qua luồng dữ liệu và đường tấn công

Endpoint thường là một mắt xích trong luồng xử lý. Để đánh giá tác động, hãy liên kết endpoint với nguồn gọi, gateway, service, host, danh tính, dữ liệu và hệ thống đích.

Với mỗi endpoint, trả lời:

1. Ai hoặc hệ thống nào có thể gọi endpoint?
2. Yêu cầu đi qua proxy, gateway, WAF hoặc service mesh nào?
3. Endpoint chạy trên host, workload hoặc nền tảng nào?
4. Endpoint sử dụng danh tính và quyền gì khi xử lý yêu cầu?
5. Dữ liệu được đọc, ghi hoặc gửi tới đâu?
6. Những endpoint hoặc dịch vụ nào được gọi tiếp?
7. Có ranh giới tin cậy nào bị vượt qua trong quá trình xử lý?
8. Log nào có thể chứng minh đường đi và giúp điều tra?

Ví dụ, endpoint nhận tệp có thể nối tới hàng đợi, worker, kho đối tượng và dịch vụ quét nội dung. Nếu inventory chỉ ghi URL nhận tệp mà không ghi worker và quyền truy cập kho, nhóm sẽ không thấy toàn bộ tác động của điểm vào.

~~~~mermaid
flowchart LR
    U["Người dùng / đối tác"] --> W["WAF / API Gateway"]
    W --> E["Endpoint upload"]
    E --> Q["Queue"]
    Q --> R["Worker"]
    R --> S["Object storage"]
    R --> D["Metadata database"]
    R --> AV["Dịch vụ quét tệp"]
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class U external
    class W,E,Q,R,S,D,AV internal
~~~~

Đây là sơ đồ minh họa. Khi triển khai inventory, thay các thành phần bằng endpoint và dịch vụ thực tế, ghi lại quyền của từng danh tính và xác minh luồng bằng cấu hình hoặc telemetry.

## 9. Ưu tiên xử lý endpoint

Không phải mọi endpoint đều cần cùng mức độ kiểm tra. Có thể đánh giá theo các yếu tố:

| Yếu tố | Dấu hiệu cần ưu tiên |
|---|---|
| Khả năng tiếp cận | Endpoint công khai, có thể gọi ẩn danh hoặc từ nhiều nguồn |
| Chức năng | Thực hiện thao tác tài chính, quản trị, thay đổi quyền hoặc triển khai |
| Dữ liệu | Đọc/ghi dữ liệu cá nhân, tài chính, secrets hoặc dữ liệu nghiệp vụ quan trọng |
| Quyền | Dùng service identity rộng, quyền quản trị hoặc quyền truy cập nhiều tenant |
| Kết nối | Có thể gọi nhiều dịch vụ, truy cập mạng quản trị hoặc kho dữ liệu |
| Kiểm soát | Thiếu xác thực, object-level authorization, validation, rate limit hoặc logging |
| Tính không chắc chắn | Không rõ owner, trạng thái, nguồn phát hiện hoặc lần xác minh gần nhất |

Ví dụ:

| Endpoint | Nhận định | Hướng ưu tiên |
|---|---|---|
| POST /admin/users công khai và tạo tài khoản đặc quyền | Có thể thay đổi danh tính và quyền | Xác minh ngay xác thực, role check, giới hạn nguồn, phê duyệt và audit log |
| Webhook thanh toán chưa xác minh chữ ký | Có thể nhận sự kiện giả mạo | Bổ sung xác minh chữ ký, chống replay, đối chiếu giao dịch và giới hạn thao tác |
| GET /health công khai chỉ trả trạng thái tối thiểu | Chức năng hạn chế nhưng vẫn cần xem xét thông tin lộ | Kiểm tra phản hồi, loại bỏ metadata không cần và giám sát thay đổi |
| API tìm kiếm có thể trả dữ liệu của tenant khác | Có nguy cơ truy cập chéo tenant | Kiểm tra phân quyền theo tenant và object, bổ sung kiểm thử phù hợp |
| Endpoint debug cũ vẫn hoạt động trong production | Có thể lộ cấu hình hoặc hỗ trợ thao tác ngoài dự kiến | Tắt hoặc giới hạn truy cập, xác minh không còn phụ thuộc |

Ghi rõ lý do ưu tiên, bằng chứng, owner, hành động, thời hạn và tiêu chí hoàn tất. Nếu chưa thể xử lý ngay, áp dụng biện pháp tạm thời như giới hạn nguồn gọi, tắt method không cần, thu hẹp quyền hoặc tăng giám sát theo quy trình thay đổi.

## 10. Vòng đời endpoint và quản lý thay đổi

Endpoint có thể được thêm, sửa, thay thế hoặc xóa trong mỗi lần phát hành. Inventory cần phản ánh những thay đổi này để tránh giữ điểm vào cũ hoặc bỏ sót điểm vào mới.

| Sự kiện | Việc cần cập nhật |
|---|---|
| Thêm route/API | Tạo bản ghi, gắn owner, môi trường, quyền, dữ liệu và kiểm soát |
| Thay đổi method/schema | Đánh giá lại hành vi, dữ liệu, quyền và khả năng tương thích |
| Thêm hostname hoặc gateway | Cập nhật mức phơi bày, DNS, upstream và policy |
| Thêm webhook/đối tác | Ghi nguồn gửi, xác thực, dữ liệu và trách nhiệm hai bên |
| Thay đổi IAM hoặc token scope | Đánh giá lại quyền và đường truy cập |
| Chuyển phiên bản API | Ghi trạng thái version cũ, thời hạn deprecation và phụ thuộc còn dùng |
| Ngừng chức năng | Tắt route, xác minh không còn truy cập và thu hồi secrets/callback |

Nên gắn cập nhật inventory với quy trình pull request, API review, IaC change, change management và release. Các endpoint mới cần có owner và kiểm soát tối thiểu trước khi đưa vào production. Với endpoint cũ, xác minh lưu lượng và phụ thuộc trước khi tắt để tránh ảnh hưởng dịch vụ.

Một endpoint chỉ được đánh dấu removed sau khi xác minh rằng route hoặc listener đã ngừng hoạt động, đường truy cập phụ đã được xử lý và thông tin xác thực hoặc cấu hình liên quan đã được thu hồi. Nếu endpoint chỉ được đánh dấu deprecated, cần ghi ngày kết thúc hỗ trợ và hệ thống còn phụ thuộc.

## 11. Kiểm thử có phạm vi và bằng chứng

Endpoint inventory là cơ sở để lập kế hoạch kiểm thử bảo mật. Trước khi kiểm thử, xác định endpoint, môi trường, phương pháp, nguồn kiểm thử, tài khoản và giới hạn tải được cho phép. Đối với endpoint của nhà cung cấp hoặc đối tác, cần có phạm vi và ủy quyền phù hợp từ bên chịu trách nhiệm.

Các hoạt động xác minh thường gặp:

- Đối chiếu route và method với API specification.
- Kiểm tra yêu cầu xác thực và phân quyền bằng tài khoản thử phù hợp.
- Xác minh quyền truy cập đối tượng và ranh giới tenant.
- Kiểm tra validation, giới hạn kích thước, rate limit và cách xử lý lỗi.
- Xác minh chữ ký webhook, chống replay và xử lý sự kiện lặp trong môi trường thử.
- Kiểm tra endpoint debug, health và metrics có lộ thông tin vượt nhu cầu không.
- Đối chiếu log gateway, ứng dụng và dịch vụ đích bằng request ID.

Không tự ý quét hoặc khai thác endpoint ngoài phạm vi được phê duyệt. Với kiểm thử có khả năng thay đổi dữ liệu, tạo giao dịch hoặc ảnh hưởng tính sẵn sàng, cần dùng môi trường và dữ liệu thử được chỉ định.

Mỗi kết quả nên ghi endpoint ID, thời điểm, môi trường, tài khoản/role thử, phương pháp, kết quả, bằng chứng và trạng thái khắc phục. Nếu kiểm thử không thực hiện được, ghi rõ giới hạn thay vì coi endpoint đã đạt.

## 12. Ví dụ áp dụng: inventory cho API đặt hàng

Một ứng dụng đặt hàng có các endpoint sau trong production:

| Endpoint | Chức năng | Phơi bày | Nội dung cần xác minh |
|---|---|---|---|
| POST /api/v1/auth/login | Đăng nhập | Internet-facing | Chống brute force, giới hạn tốc độ, MFA/step-up theo rủi ro |
| POST /api/v1/orders | Tạo đơn hàng | Internet-facing | Xác thực, quyền tài khoản, validation và chống gửi lặp |
| GET /api/v1/orders/{id} | Xem đơn hàng | Internet-facing | Kiểm tra quyền sở hữu đối tượng và dữ liệu trả về |
| POST /webhooks/payment | Nhận trạng thái thanh toán | Partner-facing qua Internet | Chữ ký, replay, idempotency và đối chiếu giao dịch |
| GET /internal/metrics | Metrics dịch vụ | Internal | Phân đoạn mạng và giới hạn dữ liệu nhạy cảm trong metric |
| POST /admin/refunds | Hoàn tiền | Management | Vai trò đặc quyền, phê duyệt, audit log và giới hạn giao dịch |

Nhóm kỹ thuật lấy danh sách từ API gateway, OpenAPI, log runtime và cấu hình mạng. Sau khi chuẩn hóa, họ nhận thấy /internal/metrics có thể truy cập từ một subnet rộng hơn dự kiến, endpoint xem đơn hàng thiếu kiểm tra quyền theo đối tượng và webhook chưa có bằng chứng xác minh chữ ký. Các vấn đề được gắn owner và ưu tiên theo dữ liệu, quyền và khả năng tiếp cận.

Nhóm cập nhật inventory sau khi sửa cấu hình, sau đó kiểm tra lại từ môi trường được phép. Họ lưu bằng chứng rằng metrics chỉ được truy cập từ hệ thống giám sát, người dùng không thể xem đơn của tài khoản khác và webhook chỉ chấp nhận sự kiện có xác thực hợp lệ. Inventory cũng ghi lại ngày xác minh và nguồn bằng chứng để hỗ trợ lần rà soát tiếp theo.

## 13. Danh sách tự kiểm tra

Trước khi coi endpoint inventory đã đủ dùng, hãy kiểm tra:

1. Phạm vi đã bao gồm ứng dụng, API, webhook, network, identity, cloud, quản trị và tích hợp chưa?
2. Mỗi endpoint có địa chỉ hoặc định danh, giao thức, method/operation và môi trường rõ ràng không?
3. Endpoint đã được liên kết với hệ thống, host/workload và owner chưa?
4. Đã ghi mức phơi bày, chức năng, dữ liệu và quyền mà endpoint cung cấp chưa?
5. Đã biết endpoint nhận yêu cầu từ đâu và gọi tiếp tới thành phần nào chưa?
6. Các kiểm soát xác thực, phân quyền, validation, rate limit và logging có bằng chứng không?
7. Đã đối chiếu endpoint khai báo với trạng thái runtime và điều tra sai lệch chưa?
8. Endpoint cũ, endpoint debug và endpoint thử nghiệm có trạng thái vòng đời rõ ràng không?
9. Kiểm thử đã được giới hạn đúng phạm vi, có owner và lưu bằng chứng chưa?
10. Thay đổi từ code, gateway, cloud và nhà cung cấp có cập nhật inventory không?

Nếu chưa thể trả lời, hãy ghi rõ khoảng trống, nguồn cần xác minh và người chịu trách nhiệm. Một endpoint inventory có giá trị phải giúp đội ngũ tìm đúng điểm tương tác, hiểu dữ liệu và quyền phía sau, nhận diện đường tấn công và chứng minh rằng các thay đổi bảo mật đã được xác minh.
