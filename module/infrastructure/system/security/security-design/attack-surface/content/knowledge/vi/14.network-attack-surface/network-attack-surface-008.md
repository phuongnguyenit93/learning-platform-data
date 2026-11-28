# Service mesh

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của service mesh trong giao tiếp service-to-service và xác định các thành phần thuộc attack surface.
- Phân biệt control plane, data plane, workload identity, service discovery và traffic management.
- Mô tả cách mTLS bảo vệ kết nối giữa workload và những giới hạn của nó.
- Thiết kế vòng đời certificate, trust domain, policy xác thực và authorization giữa các service.
- Nhận diện rủi ro từ sidecar/ambient proxy, control plane API, cấu hình route, ingress/egress và đường bypass mesh.
- Đánh giá failure mode, quyền quản trị, multi-cluster trust, telemetry và supply chain của mesh.
- Kiểm thử cấu hình mesh, identity, policy và khả năng cô lập trong phạm vi được phê duyệt.

## 1. Service mesh là gì?

**Service mesh** là một lớp hạ tầng dùng để quản lý và bảo vệ giao tiếp mạng giữa các service trong một hệ thống phân tán. Mesh thường cung cấp các khả năng như service discovery, mã hóa kết nối, xác thực workload, authorization theo service identity, traffic routing, retry, timeout, circuit breaking và telemetry.

Trong kiến trúc phổ biến, ứng dụng gửi request qua một proxy nằm cạnh workload hoặc trên đường truyền của workload. Proxy xử lý các chính sách giao tiếp và chuyển request tới proxy/service đích. Control plane quản lý cấu hình, identity và phân phối policy cho data plane.

Service mesh giúp áp dụng chính sách giao tiếp nhất quán khi số lượng service tăng lên. Tuy nhiên, nó cũng tạo ra một lớp hạ tầng có quyền quan sát và điều khiển lưu lượng giữa các workload. Nếu control plane, certificate authority, proxy hoặc policy bị cấu hình sai, ảnh hưởng có thể lan rộng tới nhiều service.

**Service mesh là một phần của network attack surface**, bao gồm control plane, data plane, proxy, certificate, service identity, discovery, policy, ingress/egress, telemetry, upgrade pipeline và các đường giao tiếp có thể bypass mesh.

### 1.1. Vì sao mesh cần được bảo vệ?

Mesh có thể:

- Quan sát hoặc xử lý phần lớn traffic east-west giữa các service.
- Phát hành hoặc phân phối credential nhận diện workload.
- Quyết định workload nào được kết nối tới service nào.
- Chuyển hướng traffic giữa phiên bản, cluster hoặc vùng mạng.
- Cung cấp metadata và telemetry có thể chứa dữ liệu nhạy cảm.
- Tạo đường truy cập qua ingress, egress gateway hoặc proxy trung gian.

Một lỗi trong ứng dụng thường ảnh hưởng tới một service hoặc một nhóm tài nguyên. Một lỗi ở trust domain, CA, control plane hoặc policy toàn mesh có thể ảnh hưởng nhiều workload cùng lúc.

### 1.2. Service mesh không thay thế mọi lớp bảo mật

Mesh có thể xác thực workload và kiểm soát kết nối service-to-service. Nó không tự động thay thế:

- Authentication người dùng cuối.
- Authorization nghiệp vụ ở API và object.
- Network segmentation của hạ tầng.
- Bảo vệ application runtime và dữ liệu.
- Quản lý secret của ứng dụng.
- Kiểm soát truy cập quản trị và CI/CD.

mTLS giữa hai workload chứng minh danh tính workload theo trust đã cấu hình; nó không chứng minh người dùng cuối có quyền đọc một bản ghi cụ thể.

## 2. Kiến trúc control plane và data plane

Service mesh thường được mô tả bằng hai nhóm thành phần.

### 2.1. Control plane

Control plane quản lý cấu hình và trạng thái mesh. Tùy sản phẩm, nó có thể đảm nhiệm:

- Cấp phát hoặc tích hợp với hệ thống cấp certificate.
- Quản lý workload identity và trust domain.
- Phân phối cấu hình proxy.
- Quản lý service discovery và endpoint.
- Áp dụng policy xác thực, authorization và traffic.
- Theo dõi trạng thái proxy và phiên bản cấu hình.
- Cung cấp API hoặc giao diện quản trị.

Control plane thường có quyền cao vì có thể thay đổi cách các service giao tiếp. API quản trị, service account, admission webhook, controller và certificate authority cần được bảo vệ như hạ tầng đặc quyền.

### 2.2. Data plane

Data plane là phần trực tiếp xử lý traffic. Trong kiến trúc sidecar, mỗi workload có thể chạy một proxy cạnh container ứng dụng. Một số mesh dùng proxy node-level hoặc mô hình ambient/sidecarless với thành phần trung gian và waypoint proxy.

Data plane có thể:

- Kết thúc và thiết lập kết nối TLS.
- Xác minh peer certificate.
- Thực thi authorization policy.
- Route request tới endpoint.
- Áp dụng timeout, retry và circuit breaker.
- Ghi access log, metric và trace.

Proxy thường nhìn thấy metadata request và có thể nhìn thấy nội dung sau khi kết thúc TLS ở lớp mesh. Vì vậy, cấu hình proxy, log và quyền truy cập của nó cần được giới hạn.

### 2.3. Luồng điều khiển và luồng dữ liệu

~~~text
             Mesh administrator / CI
                       |
                       v
                Control plane
             config / identity / policy
                       |
             configuration + certs
                       |
          +------------+------------+
          |                         |
          v                         v
     Proxy A / Data plane      Proxy B / Data plane
          ^                         ^
          |                         |
       App A ---- service traffic ----> App B
          |                         |
          +------ telemetry --------+
                       |
                       v
             Metrics / logs / traces
~~~

Control plane điều khiển cấu hình; data plane thực thi trên traffic. Hai mặt phẳng có trust boundary riêng. Không nên để workload thông thường có thể truy cập API quản trị control plane.

### 2.4. Các biến thể triển khai

- **Sidecar:** proxy chạy cùng pod hoặc workload và xử lý traffic vào/ra.
- **Node-level proxy:** một proxy trên node phục vụ nhiều workload theo cơ chế của nền tảng.
- **Ambient/sidecarless:** traffic được chuyển qua lớp node-level và có thể qua proxy chuyên xử lý L7 khi cần.
- **Gateway-based:** một số traffic đi qua ingress/egress gateway tập trung.

Mỗi mô hình có đường dữ liệu, điểm thực thi policy và khả năng bypass khác nhau. Inventory phải dựa trên triển khai thực tế, không giả định mọi mesh đều có sidecar.

## 3. Service identity và workload identity

Service mesh cần nhận diện workload để áp dụng mTLS và authorization. Identity có thể được biểu diễn bằng URI SAN, SPIFFE ID hoặc định dạng tương đương theo nền tảng.

### 3.1. Identity khác với địa chỉ mạng

IP address, pod name hoặc DNS name không phải bằng chứng đầy đủ về danh tính. Workload có thể được reschedule, IP thay đổi hoặc nhiều service dùng chung node.

Workload identity nên gắn với các thuộc tính được quản lý như:

- Service account hoặc workload principal.
- Namespace, cluster hoặc environment.
- Trust domain.
- Service name và workload role.
- Audience hoặc mục đích sử dụng credential nếu hệ thống hỗ trợ.

Không dùng label do workload tự khai báo như bằng chứng danh tính nếu control plane chưa xác minh nguồn của label đó.

### 3.2. Trust domain

Trust domain xác định miền danh tính được tin cậy. Trong hệ thống nhiều cluster hoặc nhiều tổ chức, cần định nghĩa rõ identity nào thuộc miền nào và quan hệ trust giữa chúng.

Không tự động tin mọi identity có định dạng hợp lệ. Authorization policy phải kiểm tra principal cụ thể hoặc nhóm principal được phép.

### 3.3. Workload identity lifecycle

- Cấp identity khi workload được tạo từ nguồn đã xác thực.
- Ràng buộc identity với service account và namespace phù hợp.
- Không tái sử dụng identity của workload khác.
- Thu hồi identity khi workload bị xóa hoặc bị nghi ngờ xâm nhập.
- Theo dõi workload identity được cấp nhưng không còn workload sử dụng.
- Kiểm soát quyền tạo service account và gán identity.

Identity quá rộng hoặc được chia sẻ giữa nhiều service làm giảm khả năng phân biệt và tăng blast radius.

## 4. Mutual TLS trong service mesh

Mutual TLS (mTLS) yêu cầu cả hai phía xác thực bằng certificate trong TLS handshake. Trong mesh, proxy thường đại diện cho workload để thiết lập kết nối bảo mật với proxy hoặc endpoint đích.

### 4.1. mTLS cung cấp điều gì?

mTLS có thể cung cấp:

- Mã hóa traffic trên đường truyền giữa các peer.
- Xác thực danh tính workload dựa trên certificate.
- Bảo vệ tính toàn vẹn của dữ liệu trong phiên TLS.
- Cơ sở để áp dụng authorization theo principal đã xác minh.

mTLS không tự quyết định workload được phép gọi API nào hoặc người dùng được phép thực hiện hành động nào. Authorization cần được cấu hình riêng.

### 4.2. Strict và permissive mode

Một số mesh có chế độ yêu cầu mTLS nghiêm ngặt và chế độ tương thích cho phép cả traffic có và không có mTLS. Chế độ permissive có thể hữu ích trong quá trình migration, nhưng nếu để lâu hoặc áp dụng rộng, nó tạo đường giao tiếp không được xác thực bằng workload certificate.

- Dùng strict mode cho phạm vi đã sẵn sàng.
- Giới hạn permissive theo namespace hoặc workload cần migration.
- Theo dõi workload chưa hỗ trợ mTLS.
- Đặt thời hạn và owner cho ngoại lệ.
- Kiểm tra cả đường truy cập trực tiếp bỏ qua proxy.

### 4.3. Certificate validation

Peer certificate cần được kiểm tra theo trust bundle, thời hạn, chain, identity và policy. Không chỉ kiểm tra certificate được ký bởi CA nào; cần xác minh principal có đúng workload mà policy cho phép không.

### 4.4. mTLS không bảo vệ mọi hop

Nếu traffic đi qua ingress gateway, egress gateway, load balancer hoặc service bên ngoài, xác định từng hop có TLS/mTLS hay không. TLS giữa proxy A và proxy B không chứng minh traffic được mã hóa từ client tới ingress hoặc từ egress gateway tới external destination.

Lập sơ đồ TLS termination và re-encryption cho toàn đường đi.

## 5. Certificate authority và vòng đời certificate

Certificate là credential của workload và trust anchor của mesh. CA hoặc hệ thống phát hành certificate là thành phần có giá trị cao.

### 5.1. Thành phần cần bảo vệ

- Root CA và intermediate CA.
- Signing key và workload certificate.
- CSR approval hoặc identity issuance API.
- Trust bundle và certificate distribution.
- Rotation controller và secret store.
- Quy trình bootstrap control plane và data plane.

Root signing key cần được bảo vệ nghiêm ngặt, có thể dùng HSM hoặc dịch vụ quản lý khóa phù hợp. Không mount private key của root CA vào mọi proxy hoặc workload.

### 5.2. Certificate lifetime

Certificate ngắn hạn giúp giảm cửa sổ sử dụng credential bị lộ nhưng làm tăng nhu cầu cấp mới và phụ thuộc vào control plane/CA. Chọn lifetime dựa trên khả năng rotation, độ sẵn sàng và yêu cầu bảo mật.

Không kéo dài lifetime vô hạn chỉ để tránh lỗi cấp phát. Cần monitor certificate expiry, renewal failure và thời gian còn lại.

### 5.3. Rotation và revocation

- Tự động rotation với quy trình được kiểm thử.
- Cho phép chuyển tiếp khóa/certificate có kiểm soát.
- Thu hồi hoặc ngừng tin credential bị lộ.
- Cập nhật trust bundle đồng bộ.
- Xác minh proxy đã nhận certificate mới.
- Xử lý certificate cũ hết hiệu lực và cleanup.

Trong mesh dùng certificate lifetime ngắn, việc thu hồi có thể dựa nhiều vào thời hạn ngắn và loại bỏ workload identity. Tuy vậy, khi CA hoặc key bị compromise, cần quy trình incident riêng để thay trust anchor và phát hành lại credential.

### 5.4. Bootstrap trust

Bootstrap là lúc proxy hoặc control plane lần đầu nhận cấu hình và trust material. Nếu bootstrap token, join token hoặc credential ban đầu bị lộ, attacker có thể cố đăng ký workload hoặc control plane giả.

Giới hạn quyền bootstrap, thời hạn, audience và nơi sử dụng; không dùng một bootstrap secret chung cho toàn bộ môi trường.

## 6. Authorization policy giữa các service

mTLS xác thực peer; authorization policy quyết định peer được phép làm gì.

### 6.1. Default deny

Với workload và namespace nhạy cảm, ưu tiên mô hình mặc định từ chối rồi mở quyền theo nhu cầu. Policy cần nêu rõ:

- Source principal.
- Destination service.
- Namespace hoặc trust domain.
- Port và protocol.
- Method, path hoặc operation nếu L7 policy được hỗ trợ.
- Điều kiện bổ sung và ngoại lệ.

Không tạo policy allow rộng cho toàn bộ namespace chỉ để giải quyết một kết nối bị lỗi.

### 6.2. Least privilege

Ví dụ, service báo cáo chỉ cần gọi endpoint đọc dữ liệu của service đơn hàng. Policy nên giới hạn đúng principal, destination và operation cần thiết. Không cấp quyền truy cập toàn bộ service chỉ vì hai workload cùng cluster.

### 6.3. Authentication policy và authorization policy

Phân biệt:

- Authentication policy: yêu cầu peer có danh tính/certificate hợp lệ.
- Authorization policy: quyết định danh tính đó được phép truy cập.
- Application authorization: kiểm tra quyền user, object, tenant và nghiệp vụ bên trong API.

Một request có thể vượt qua mTLS nhưng vẫn phải bị từ chối vì không có quyền ở tầng service hoặc application.

### 6.4. L7 policy và nội dung mã hóa

L7 policy có thể dựa vào HTTP method, path hoặc header. Cần xác định proxy nào kết thúc TLS và nhìn thấy nội dung. Không giả định mọi traffic đều có metadata L7; protocol opaque hoặc TLS passthrough có giới hạn kiểm tra khác.

Không log toàn bộ header/body chỉ để hỗ trợ policy. Chỉ thu thập metadata cần thiết và bảo vệ dữ liệu nhạy cảm.

## 7. Service discovery và endpoint management

Service discovery ánh xạ tên service tới endpoint thực tế. Nguồn discovery có thể là Kubernetes API, registry hoặc control plane riêng.

### 7.1. Rủi ro discovery

- Workload không được phép đăng ký service hoặc endpoint.
- DNS hoặc registry bị thay đổi trái phép.
- Service label hoặc selector quá rộng.
- Endpoint cũ tiếp tục được giữ trong cache.
- Một service giả mạo tên gần giống service thật.
- Proxy nhận endpoint từ nguồn không xác thực.

### 7.2. Kiểm soát

- Giới hạn quyền tạo/sửa Service, Endpoint, label và service account.
- Bảo vệ Kubernetes API hoặc registry.
- Dùng namespace và naming convention rõ.
- Theo dõi thay đổi endpoint và selector.
- Xác minh workload identity độc lập với DNS/IP.
- Xóa endpoint cũ khi workload bị thu hồi.
- Kiểm thử cập nhật discovery khi rollout và failover.

Tên service không phải bằng chứng danh tính. mTLS và authorization vẫn cần xác minh peer sau khi discovery chọn endpoint.

## 8. Ingress, egress và gateway

Ingress là traffic đi vào mesh từ bên ngoài hoặc từ mạng khác. Egress là traffic rời mesh tới dịch vụ ngoài hoặc mạng khác.

### 8.1. Ingress gateway

Ingress gateway là điểm vào tập trung, có thể xử lý TLS termination, routing, authentication integration và rate limit. Cần:

- Hạn chế listener, hostname và port.
- Quản lý certificate và TLS policy.
- Xác minh header do proxy ngoài chuyển tiếp.
- Không tin X-Forwarded-For hoặc identity header từ nguồn không xác thực.
- Áp dụng authorization trước khi route tới backend.
- Tách gateway public và internal khi cần.
- Theo dõi route và host mới được thêm.

### 8.2. Egress gateway

Egress gateway có thể tập trung kiểm soát kết nối ra ngoài. Dùng policy để giới hạn host, port và protocol cần thiết; chặn destination không được phê duyệt.

Không cho workload có thể bỏ qua egress gateway bằng cách kết nối trực tiếp nếu kiến trúc yêu cầu mọi traffic phải qua điểm kiểm soát. Network policy hoặc firewall cần hỗ trợ enforcement đó.

### 8.3. DNS và external service

Nếu workload gọi external service theo DNS, xác định cách xử lý DNS change, IP private/reserved, redirect và TLS hostname validation. Tránh allowlist chỉ theo IP tĩnh nếu dịch vụ dùng CDN hoặc thay đổi IP; ngược lại, allowlist domain quá rộng cũng có thể nguy hiểm.

### 8.4. Mesh và API gateway

API gateway thường quản lý north-south traffic, API consumer, rate limit và policy API. Service mesh thường quản lý east-west traffic và workload-to-workload communication. Ranh giới có thể chồng lấn nhưng cần phân định owner và policy để không bỏ sót hoặc kiểm soát mâu thuẫn.

## 9. Sidecar và đường bypass mesh

Nếu traffic có thể đi trực tiếp tới service mà không qua proxy, policy mesh có thể không được thực thi.

### 9.1. Các đường bypass thường gặp

- Pod hoặc container không được inject proxy.
- Port bị exclude khỏi interception.
- HostNetwork hoặc host-level process giao tiếp trực tiếp.
- Workload dùng IP/port trực tiếp thay vì service discovery.
- Proxy bị cấu hình sai hoặc bị tắt.
- Node-level/ambient capture không áp dụng cho workload.
- Traffic đi qua gateway hoặc load balancer ngoài mesh.
- Debug container hoặc privileged workload mở đường truy cập.

### 9.2. Kiểm soát

- Kiểm kê workload có và không có proxy.
- Bảo vệ admission policy và injection configuration.
- Hạn chế quyền sửa annotation/label liên quan tới mesh.
- Dùng network policy để ngăn kết nối trực tiếp khi cần.
- Theo dõi port exclusion và workload exception.
- Kiểm tra traffic path thực tế bằng telemetry và test.
- Có owner, thời hạn và lý do cho từng workload bypass.

Không chỉ nhìn trạng thái proxy Ready; cần xác minh request thực tế đi qua enforcement point.

## 10. Control plane security

Control plane có thể phân phối cấu hình và identity tới toàn mesh. Đây là vùng có mức độ đặc quyền cao.

### 10.1. Quản trị và API

- Hạn chế quyền truy cập control plane API.
- Dùng RBAC theo namespace, resource và action.
- Bật MFA hoặc cơ chế strong authentication cho người quản trị.
- Tách quyền xem telemetry khỏi quyền sửa policy.
- Ghi audit cho thay đổi certificate, route và authorization.
- Không expose dashboard hoặc admin endpoint ra Internet.
- Bảo vệ admission webhook và controller service account.

### 10.2. Configuration integrity

Cấu hình mesh có thể thay đổi route, trust, authorization hoặc egress. Quản lý policy như code:

- Lưu trong repository được bảo vệ.
- Review thay đổi bởi owner phù hợp.
- Dùng CI để kiểm tra schema và policy conflict.
- Phê duyệt thay đổi đặc quyền.
- Theo dõi drift giữa repository và cluster.
- Có rollback và lịch sử phiên bản.

### 10.3. Control plane to proxy channel

Kênh phân phối cấu hình và certificate cần xác thực hai chiều hoặc cơ chế trust tương đương. Proxy chỉ nhận cấu hình từ control plane được tin cậy. Hạn chế khả năng workload giả mạo control plane hoặc đăng ký thành proxy hợp lệ.

### 10.4. Availability

Control plane lỗi có thể ảnh hưởng tới discovery, policy update, certificate renewal hoặc rollout. Xác định hành vi của data plane khi mất kết nối control plane, khả năng giữ cấu hình cuối cùng và giới hạn thời gian hoạt động offline.

Không tự động fail-open khi control plane không khả dụng nếu điều đó làm mất enforcement. Cần xác định rõ trade-off và test failure mode.

## 11. Data plane proxy và cấu hình an toàn

Proxy xử lý traffic thực tế và có thể chạy với quyền hoặc network capability đáng kể.

### 11.1. Hardening proxy

- Dùng image từ registry được phê duyệt.
- Pin version và kiểm soát digest.
- Chạy non-root khi có thể.
- Drop Linux capabilities không cần.
- Giới hạn filesystem và writable path.
- Giới hạn admin/debug interface.
- Không expose stats hoặc admin port ra network không tin cậy.
- Theo dõi CVE của proxy và thư viện native.
- Tách quyền proxy khỏi ứng dụng khi kiến trúc hỗ trợ.

### 11.2. Admin interface và debug endpoint

Proxy có thể có admin API để xem config, stats hoặc thay đổi trạng thái. Những endpoint này có thể tiết lộ topology, certificate metadata, cluster endpoint hoặc cho phép hành động đặc quyền.

Bind admin interface vào loopback hoặc kênh quản trị riêng; kiểm soát RBAC và network access. Không expose endpoint debug công khai.

### 11.3. Listener, cluster và route

Review listener, cluster, route và filter được cấu hình. Tắt protocol hoặc filter không cần thiết. Hạn chế route wildcard, redirect và upstream không xác định. Kiểm tra TLS validation tới upstream và hostname/SNI theo policy.

### 11.4. Resource limits

Proxy có thể bị lạm dụng qua connection count, header lớn, request body lớn, stream lâu hoặc retry storm. Đặt connection limit, request timeout, header/body size, circuit breaker và concurrency theo nhu cầu. Tránh retry không giới hạn hoặc retry đồng thời gây khuếch đại tải.

## 12. Multi-cluster và cross-trust boundary

Mesh có thể trải rộng nhiều cluster, region hoặc môi trường. Kết nối giữa các miền cần trust rõ ràng.

### 12.1. Trust giữa cluster

Xác định:

- Cluster nào thuộc cùng trust domain.
- Có dùng chung CA hoặc trust bundle không.
- Workload identity được ánh xạ giữa cluster thế nào.
- Service nào được export/import.
- Gateway hoặc east-west gateway nào được phép.
- Cách thu hồi trust khi cluster bị xâm nhập.

Không cho phép mọi workload từ cluster đối tác truy cập mọi service trong cluster nội bộ chỉ vì certificate hợp lệ.

### 12.2. Tách môi trường

Production, staging, development và test nên có trust boundary phù hợp. Tránh dùng chung signing key hoặc credential bootstrap cho mọi môi trường. Không để workload staging có quyền gọi production service trừ khi use case và policy cho phép.

### 12.3. Failover và federation

Khi failover hoặc federation, kiểm tra service identity, DNS, route và policy có còn đúng. Một endpoint dự phòng không được tự động tin nếu nó nằm ngoài trust đã cấu hình.

## 13. Telemetry, logging và dữ liệu nhạy cảm

Mesh thường thu thập access log, metric và distributed trace. Metadata có thể chứa service identity, URL, header, tenant hoặc dữ liệu người dùng.

### 13.1. Dữ liệu cần bảo vệ

- Authorization header, cookie và token.
- Query parameter có secret hoặc PII.
- Request/response body.
- Internal hostname, topology và IP.
- Service identity và trust metadata.
- Certificate metadata và control plane configuration.

Không bật log body toàn cục chỉ để debug. Redact hoặc loại bỏ header nhạy cảm, đặt retention và quyền truy cập phù hợp.

### 13.2. Monitoring

Theo dõi:

- mTLS handshake failure và certificate renewal failure.
- Authorization deny/allow bất thường.
- Workload identity mới hoặc thay đổi.
- Proxy version/config drift.
- Direct connection hoặc bypass traffic.
- Route/cluster/endpoint mới.
- Egress tới destination ngoài baseline.
- Control plane availability và config propagation delay.
- Retry, timeout, connection reset và traffic spike.

### 13.3. Audit trail

Lưu ai thay đổi policy, route, trust bundle, CA, gateway và proxy configuration. Gắn change với ticket hoặc pipeline, actor, thời điểm và kết quả rollout.

## 14. Failure mode và resilience

Mesh thêm thành phần vào đường truyền. Cần hiểu hành vi khi từng thành phần lỗi.

### 14.1. Control plane outage

Data plane có thể tiếp tục dùng cấu hình gần nhất, nhưng không nhận policy mới hoặc certificate renewal. Xác định giới hạn offline, certificate expiry và cách khôi phục.

### 14.2. CA hoặc certificate service outage

Workload mới có thể không nhận identity; workload hiện tại có thể không renew được certificate. Monitor lỗi issuance, backlog và expiry. Có kế hoạch khôi phục CA mà không mở trust rộng tạm thời.

### 14.3. Proxy crash hoặc restart

Proxy restart có thể làm gián đoạn connection, reset request hoặc làm traffic đi theo đường khác tùy nền tảng. Đảm bảo readiness/liveness và rollout không tạo khoảng thời gian bỏ qua enforcement.

### 14.4. Fail-open và fail-closed

Xác định rõ hành vi khi không xác minh được peer hoặc không lấy được policy. Fail-open có thể duy trì availability nhưng cho phép traffic không được kiểm soát. Fail-closed bảo vệ trust nhưng có thể làm dịch vụ không khả dụng.

Chính sách cần dựa trên độ nhạy cảm của service, không dùng một mặc định cho mọi workload. Kiểm thử lỗi control plane, CA, proxy và discovery trong môi trường phù hợp.

## 15. Supply chain và nâng cấp service mesh

Mesh gồm nhiều thành phần: control plane, proxy, init container, CNI plugin, webhook, operator, chart, CRD, image và native library.

### 15.1. Inventory thành phần

Ghi nhận:

- Mesh product và version.
- Control plane components.
- Proxy image và digest.
- CNI/plugin/agent.
- Admission webhook và operator.
- CRD và API version.
- Certificate provider và integration.
- Helm chart/manifests và source.
- Native dependencies và SBOM nếu có.

### 15.2. Image và artifact integrity

- Dùng registry được phê duyệt.
- Xác minh digest và chữ ký nếu có.
- Pin version, tránh tag mutable trong production.
- Quét image và dependency.
- Bảo vệ pipeline build/deploy.
- Review quyền pull/push và secret registry.

### 15.3. Upgrade và compatibility

Nâng cấp control plane và proxy cần theo compatibility matrix của nhà cung cấp. Kiểm tra CRD, xDS/API version, certificate format, policy semantics và gateway behavior.

Thực hiện canary hoặc rollout theo giai đoạn, theo dõi handshake, authorization, latency và error. Có rollback plan và xác minh proxy cũ không tiếp tục chạy ngoài dự kiến.

### 15.4. Vulnerability response

Khi có advisory:

1. Xác định component và version bị ảnh hưởng.
2. Xác định deployment và workload exposure.
3. Đọc advisory và điều kiện khai thác.
4. Xác định bản vá hoặc mitigation được nhà cung cấp xác nhận.
5. Test tương thích và policy.
6. Deploy có kiểm soát.
7. Xác minh toàn bộ control plane/proxy đã cập nhật.
8. Cập nhật inventory và SBOM.

## 16. Kiểm thử service mesh có phạm vi

Kiểm thử cần xác định cluster, namespace, workload, gateway, trust domain, control plane và môi trường. Không thử bypass hoặc gây gián đoạn trên production ngoài kế hoạch được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Workload identity | Workload không có identity hoặc identity sai | Không được xác thực như principal hợp lệ |
| mTLS | Peer certificate thiếu, hết hạn hoặc không tin cậy | Kết nối bị từ chối theo policy |
| Authorization | Workload hợp lệ gọi service/operation ngoài quyền | Bị từ chối |
| Default deny | Workload mới không có policy allow | Không tự động được truy cập service nhạy cảm |
| Certificate lifecycle | Rotation, renewal và trust bundle update | Không tạo khoảng trust không kiểm soát |
| Discovery | Endpoint hoặc service giả/ngoài namespace | Không được tin chỉ dựa trên tên/IP |
| Ingress | Host, route hoặc forwarded header ngoài policy | Bị chặn hoặc xử lý theo policy |
| Egress | Workload gọi destination không được phép | Bị chặn ở enforcement point |
| Bypass | Workload không inject hoặc direct pod IP | Không vượt qua policy mạng |
| Control plane | User/service account không có quyền sửa policy | Bị từ chối và có audit |
| Proxy admin | Debug/admin endpoint từ network không tin cậy | Không truy cập được |
| Multi-cluster | Principal từ trust domain/cluster ngoài allowlist | Bị từ chối |
| Failure mode | Control plane/CA/proxy gián đoạn | Hành vi đúng fail policy đã định |
| Telemetry | Header/token/PII trong log | Được redact theo policy |
| Upgrade | Control plane/proxy version không tương thích | Rollout bị chặn hoặc rollback an toàn |
| Resource limits | Retry storm hoặc connection spike | Bị giới hạn, không làm cạn toàn mesh |

### 16.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm cluster, namespace hoặc trust domain.
- Thay CA, certificate lifetime hoặc trust bundle.
- Thay mTLS mode hoặc authorization policy.
- Thêm ingress/egress gateway hoặc external service.
- Thay proxy version, CNI, injection hoặc ambient mode.
- Thay control plane RBAC, admission webhook hoặc CRD.
- Thay telemetry, log field hoặc retention.
- Thay network policy hoặc đường traffic bypass.

Mỗi phát hiện cần liên kết workload identity, source/destination, policy, cluster, version, bằng chứng và kết quả xác minh lại.

## 17. Ví dụ: bảo vệ giao tiếp giữa order service và payment service

Giả sử một hệ thống thương mại điện tử có order service gọi payment service trong cùng cluster.

### 17.1. Identity và kết nối

- Mỗi workload dùng service account riêng.
- Mesh cấp workload certificate gắn với principal cụ thể.
- Proxy của order service thiết lập mTLS tới proxy của payment service.
- Payment service xác minh peer certificate và trust domain.
- Không dùng IP hoặc namespace đơn thuần làm danh tính.

### 17.2. Authorization

- Chỉ principal của order service được gọi endpoint tạo payment intent.
- Reporting service chỉ được đọc trạng thái đã công bố.
- Workload khác mặc định bị từ chối.
- Payment service vẫn xác thực người dùng hoặc transaction context theo kiến trúc và kiểm tra quyền nghiệp vụ riêng.
- Không coi mTLS là bằng chứng người dùng đã đồng ý thanh toán.

### 17.3. Egress và vận hành

- Payment service chỉ gọi payment provider qua egress gateway được kiểm soát.
- Proxy không ghi Authorization header hoặc dữ liệu thanh toán vào access log.
- Certificate được rotation tự động và có cảnh báo renewal failure.
- Policy được quản lý bằng code review và có rollback.
- Kiểm thử direct connection, workload identity sai và destination ngoài allowlist.

### 17.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Workload | Service account riêng và least privilege |
| Identity | Certificate và principal được xác minh |
| Transport | mTLS giữa proxy/workload theo topology |
| Authorization | Source/destination/operation allowlist |
| Application | User, order và transaction authorization |
| Egress | Gateway và destination policy |
| Operations | Certificate rotation, audit, telemetry và incident response |

## 18. Sai lầm thường gặp

- **Coi bật mTLS là đã bảo mật mesh:** mTLS không thay authorization và application security.
- **Dùng identity quá rộng:** nhiều service chia sẻ principal khiến khó phân biệt và thu hồi.
- **Để permissive mode vô thời hạn:** traffic không mTLS vẫn có thể được chấp nhận.
- **Tin namespace hoặc IP là danh tính:** địa chỉ mạng có thể thay đổi hoặc bị giả lập.
- **Mở allow policy cho toàn namespace:** workload mới tự động có quyền rộng.
- **Bỏ qua đường bypass:** direct pod IP, hostNetwork hoặc proxy exclusion có thể bỏ qua enforcement.
- **Expose control plane/admin endpoint:** attacker có thể sửa route, trust hoặc policy.
- **Không quản lý CA:** compromise CA có thể ảnh hưởng toàn trust domain.
- **Không theo dõi certificate renewal:** workload có thể mất kết nối hoặc bị chuyển sang chế độ yếu.
- **Tin service discovery:** tên service không thay thế workload identity.
- **Egress không giới hạn:** workload bị xâm nhập có thể kết nối ra ngoài hoặc gọi dịch vụ nội bộ.
- **Log quá nhiều:** telemetry có thể chứa token, PII và topology.
- **Không test control plane outage:** hành vi fail-open/closed có thể khác dự kiến.
- **Upgrade proxy không đồng bộ:** phiên bản cũ còn tồn tại và policy không nhất quán.
- **Coi mesh thay API gateway hoặc authorization nghiệp vụ:** bỏ sót kiểm soát north-south và object-level.

## 19. Checklist rà soát Service mesh

- [ ] Kiến trúc control plane/data plane và topology sidecar/ambient được lập inventory.
- [ ] Workload identity riêng, có owner và vòng đời rõ.
- [ ] Trust domain và quan hệ federation giữa cluster được xác định.
- [ ] Control plane API, dashboard, webhook và controller được bảo vệ bằng RBAC.
- [ ] Bootstrap credential và CA signing key được bảo vệ.
- [ ] mTLS được bật theo policy; ngoại lệ permissive có owner và thời hạn.
- [ ] Certificate lifetime, rotation, renewal và incident revocation được kiểm thử.
- [ ] Authorization policy dùng default deny cho service nhạy cảm và least privilege.
- [ ] Workload identity được kiểm tra độc lập với IP/DNS/namespace.
- [ ] Service discovery, endpoint và selector chỉ được principal có quyền thay đổi.
- [ ] Ingress gateway có TLS, hostname, route và forwarded header policy rõ.
- [ ] Egress được giới hạn; direct network bypass được kiểm soát.
- [ ] Workload không thể bypass mesh qua port exclusion hoặc cấu hình đặc quyền ngoài policy.
- [ ] Proxy image, admin interface, listener, route và resource limit được harden.
- [ ] Telemetry redact token, cookie, PII và dữ liệu nhạy cảm.
- [ ] Multi-cluster trust không tự động mở quyền cho toàn bộ workload.
- [ ] Control plane/CA outage và fail-open/fail-closed có hành vi được định nghĩa.
- [ ] Thành phần mesh, proxy, CNI, webhook và dependency có inventory/SBOM.
- [ ] Image provenance, version pinning, patch và rollback được quản lý.
- [ ] Kiểm thử identity, mTLS, authorization, egress, bypass và failure mode được thực hiện trong phạm vi.
- [ ] Có alert cho policy drift, certificate failure, workload mới và traffic bất thường.

## Kết luận

Service mesh tạo một lớp kiểm soát giao tiếp giữa các workload nhưng đồng thời mở rộng attack surface sang control plane, data plane, proxy, identity, certificate, discovery, policy và gateway. Bảo vệ mesh cần workload identity riêng, mTLS có vòng đời certificate rõ, authorization theo least privilege, kiểm soát ingress/egress và ngăn đường bypass. Control plane, proxy image, telemetry và multi-cluster trust phải được quản lý như hạ tầng đặc quyền. Khi policy được review, version được kiểm soát và failure mode được kiểm thử, mesh có thể hỗ trợ giảm rủi ro giao tiếp service-to-service mà không thay thế authorization và bảo vệ ở tầng ứng dụng.

