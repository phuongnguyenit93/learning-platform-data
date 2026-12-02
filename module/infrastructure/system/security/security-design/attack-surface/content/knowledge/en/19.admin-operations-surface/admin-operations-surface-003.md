# Actuator endpoint

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vai trò của Spring Boot Actuator và cách endpoint quản trị được cung cấp qua HTTP hoặc JMX.
- Lập bản đồ management endpoint, listener, port, network path và principal có thể truy cập.
- Phân biệt endpoint phục vụ health/metrics với endpoint có thể tiết lộ cấu hình hoặc thay đổi trạng thái ứng dụng.
- Đánh giá rủi ro từ env, configprops, beans, mappings, heapdump, threaddump, loggers và shutdown.
- Thiết kế authentication, authorization, network isolation và exposure policy theo least privilege.
- Bảo vệ health check, readiness/liveness probe và metrics mà không làm lộ thông tin nội bộ.
- Kiểm soát reverse proxy, TLS, CORS, CSRF, audit và thay đổi cấu hình runtime.
- Kiểm thử Actuator endpoint trong phạm vi được phê duyệt bằng fixture và tài khoản có quyền phù hợp.

## 1. Spring Boot Actuator là gì?

**Spring Boot Actuator** cung cấp các tính năng giám sát và quản trị cho ứng dụng Spring Boot đang chạy. Actuator expose các endpoint để đọc trạng thái ứng dụng, health, metrics, thông tin cấu hình, thread, bean hoặc thực hiện một số thao tác quản trị được hỗ trợ.

Actuator thường được dùng bởi:
- Hệ thống monitoring và alerting.
- Kubernetes liveness/readiness probe.
- Load balancer và service discovery.
- Nền tảng observability như Prometheus.
- Nhóm vận hành và hỗ trợ production.
- Công cụ quản trị và tự động hóa triển khai.

Endpoint HTTP mặc định thường có base path là /actuator, nhưng path, port, cách expose và quyền truy cập có thể thay đổi theo cấu hình. Actuator cũng có thể cung cấp endpoint qua JMX.

Actuator giúp vận hành ứng dụng, nhưng các endpoint có thể tiết lộ cấu trúc nội bộ, dữ liệu môi trường, đường dẫn, dependency, route hoặc cho phép thay đổi trạng thái. Vì vậy, **management endpoint là một phần của attack surface** và cần được quản lý như giao diện quản trị.

## 2. Vì sao Actuator endpoint cần được kiểm kê?

Một ứng dụng có thể expose nhiều endpoint khác nhau tùy dependency, phiên bản Spring Boot và cấu hình. Chỉ nhìn thấy endpoint health không có nghĩa các endpoint khác đã bị vô hiệu hóa hoặc không thể truy cập qua JMX.

Cần kiểm kê:
- Endpoint HTTP và base path.
- Endpoint JMX và MBean exposure.
- Management server port và bind address.
- Endpoint enabled/access state.
- HTTP exposure include/exclude.
- Authentication và authorization.
- Security filter chain và role mapping.
- Reverse proxy, ingress, load balancer và firewall.
- Health group, readiness và liveness.
- Metrics exporter và scrape target.
- Endpoint có thao tác thay đổi trạng thái.
- Audit, log và owner.

### 2.1. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Application ID | Mã định danh ứng dụng |
| Spring Boot version | Phiên bản nền tảng |
| Actuator dependency | Trạng thái dependency và version |
| Base path | Đường dẫn management endpoint |
| Transport | HTTP, JMX hoặc cả hai |
| Management port | Port và bind address |
| Exposed endpoints | Danh sách endpoint được expose |
| Enabled/access | Endpoint có bật và cho phép truy cập không |
| Authentication | Cơ chế xác thực |
| Authorization | Role/principal được phép |
| Network scope | Public, private, management hoặc localhost |
| Proxy path | Ingress, gateway hoặc reverse proxy |
| Health groups | Liveness, readiness và health detail policy |
| Metrics | Exporter, scrape identity và label policy |
| Owner | Nhóm vận hành và nhóm ứng dụng |
| Review evidence | Bằng chứng, exception và ngày rà soát |

## 3. Actuator nằm ở đâu trong attack surface?

Actuator là giao diện giữa ứng dụng đang chạy và hệ thống vận hành. Nó có thể nhận request từ monitoring agent, orchestrator, admin workstation hoặc client ngoài dự kiến nếu network và security policy không giới hạn.

~~~mermaid
flowchart LR
    A[Admin / Monitoring] --> B[VPN / Management network]
    C[Load balancer / Ingress] --> D[Application network]
    B --> E[Management listener]
    D --> F[Application listener]
    E --> G[Actuator endpoint]
    F --> H[Business API]
    G --> I[Health / Metrics]
    G --> J[Diagnostic / Configuration]
    G --> K[State-changing operations]
    G --> L[Audit and application internals]
~~~

Sơ đồ minh họa một kiến trúc có listener quản trị riêng. Một số ứng dụng dùng chung port cho business API và Actuator. Khi đó, security filter, reverse proxy và network policy cần phân biệt rõ đường truy cập.

### 3.1. Ranh giới tin cậy

- Internet hoặc client public.
- API gateway, ingress và reverse proxy.
- Application listener.
- Management listener.
- Monitoring agent và metrics scraper.
- Kubernetes node/kubelet.
- Admin workstation hoặc bastion.
- JMX connector và local process.
- Application process và dữ liệu runtime.
- Secret manager, config server và dependency.

### 3.2. Câu hỏi lập bản đồ

- Endpoint nào được expose qua HTTP?
- Có endpoint nào được expose qua JMX?
- Management port có thể truy cập từ subnet nào?
- Business API và Actuator dùng chung listener không?
- Có endpoint cho phép thay đổi runtime state không?
- Ai có quyền đọc env/configprops hoặc tải heapdump?
- Health detail có tiết lộ dependency hoặc địa chỉ nội bộ không?
- Metrics label có chứa tenant, user hoặc dữ liệu nhạy cảm không?
- Proxy có route Actuator ra public domain không?
- Có audit khi admin truy cập hoặc thay đổi cấu hình không?

## 4. Các nhóm Actuator endpoint

Tên và hành vi endpoint phụ thuộc Spring Boot version, dependency và cấu hình. Các ví dụ dưới đây mô tả các endpoint phổ biến; không phải mọi ứng dụng đều có tất cả endpoint.

| Endpoint | Mục đích | Rủi ro cần đánh giá |
|---|---|---|
| health | Trạng thái ứng dụng và dependency | Lộ component, topology hoặc chi tiết lỗi |
| info | Thông tin ứng dụng/build | Lộ version, commit, môi trường hoặc metadata |
| metrics | Chỉ số runtime | Lộ tên metric, dependency và hoạt động |
| prometheus | Định dạng scrape metrics | Lộ label và thông tin vận hành |
| env | Environment property | Lộ cấu hình, path hoặc secret chưa được sanitize |
| configprops | Configuration properties | Lộ cấu trúc và giá trị cấu hình |
| beans | Application context beans | Lộ component và dependency nội bộ |
| conditions | Auto-configuration report | Lộ class, dependency và điều kiện cấu hình |
| mappings | Request mapping | Lộ route và API nội bộ |
| threaddump | Thread state và stack | Lộ class, path, query hoặc dữ liệu trong stack |
| heapdump | Heap dump | Có thể chứa credential, token và dữ liệu nhạy cảm |
| loggers | Xem/đổi logging level | Có thể thay đổi hành vi log và làm tăng chi phí |
| shutdown | Yêu cầu tắt ứng dụng | Gây gián đoạn dịch vụ |
| scheduledtasks | Lịch tác vụ | Lộ job và lịch vận hành |
| caches | Thông tin/thao tác cache | Lộ key/metadata hoặc ảnh hưởng cache |
| httpexchanges | Thông tin HTTP exchange | Có thể lộ header, URL hoặc dữ liệu request |
| startup | Thông tin startup step | Lộ cấu trúc và thời gian khởi động |
| sessions | Thông tin session tùy cấu hình | Lộ metadata session |
| logfile | Đọc log file nếu được cấu hình | Lộ log, stack trace và dữ liệu nhạy cảm |

### 4.1. Endpoint quan sát và endpoint thay đổi trạng thái

Một số endpoint chủ yếu đọc dữ liệu. Một số endpoint có thể nhận thao tác ghi hoặc thay đổi trạng thái. Ví dụ, loggers có thể hỗ trợ đổi logging level và shutdown có thể yêu cầu ứng dụng dừng nếu được enable và expose.

Không chỉ đánh giá endpoint theo tên. Kiểm tra HTTP method, access level và thao tác thực tế của phiên bản đang chạy.

### 4.2. Enabled, access và exposure

Cần phân biệt:
- Endpoint có được tạo/bật hay không.
- Endpoint có được phép truy cập theo access policy hay không.
- Endpoint có được expose qua HTTP hoặc JMX hay không.
- Principal nào được phép truy cập endpoint sau khi đã expose.

Tắt exposure ở HTTP không đồng nghĩa endpoint không thể được truy cập qua JMX. Tương tự, endpoint không được expose không nên được coi là đã được bảo vệ nếu cấu hình JMX hoặc management transport khác vẫn mở.

## 5. HTTP exposure và base path

Actuator có thể expose endpoint dưới một base path, thường là /actuator. Base path có thể thay đổi theo cấu hình.

### 5.1. Chỉ expose endpoint cần thiết

Ưu tiên danh sách allowlist nhỏ, ví dụ health, info và metrics khi có nhu cầu. Tránh expose tất cả endpoint rồi dựa vào việc người dùng không biết URL.

### 5.2. Include và exclude

Cấu hình include/exclude quyết định endpoint nào xuất hiện qua HTTP. Cần kiểm tra cả hai để hiểu kết quả cuối cùng. Exclude có thể được dùng để loại endpoint nhạy cảm khỏi danh sách include rộng.

### 5.3. Base path không phải kiểm soát bảo mật

Đổi /actuator thành đường dẫn khó đoán không thay thế authentication, authorization hoặc network isolation. Endpoint vẫn có thể được phát hiện từ source map, log, route, dependency hoặc request behavior.

### 5.4. HTTP methods

Một số endpoint chỉ đọc bằng GET; endpoint khác có thể hỗ trợ POST hoặc thao tác tương ứng. Kiểm tra method được hỗ trợ và từ chối method không cần thiết tại application security và proxy layer.

## 6. Management server port và bind address

Spring Boot có thể dùng chung port với ứng dụng hoặc cấu hình management server port riêng.

### 6.1. Dùng chung port

Ưu điểm là ít listener và dễ triển khai. Nhược điểm là business API và management endpoint chia sẻ network path, reverse proxy và một phần security configuration. Cần bảo đảm route Actuator có policy riêng.

### 6.2. Port quản trị riêng

Management port riêng giúp tách luồng quản trị khỏi traffic người dùng. Tuy nhiên, listener mới cũng là một network endpoint cần firewall, security group, bind address và monitoring.

Port riêng không tự động private. Nếu bind trên interface public hoặc network route cho phép, endpoint vẫn có thể bị truy cập từ bên ngoài.

### 6.3. Bind address

Xác định management listener bind trên loopback, private interface hoặc wildcard. Với container, loopback trong container không tương đương loopback của node; cần kiểm tra nguồn probe và monitoring thực tế trước khi giới hạn bind address.

### 6.4. IPv4 và IPv6

Rà soát listener IPv4 và IPv6. Security group, firewall, route và DNS có thể khác nhau. Không giả định chặn IPv4 sẽ chặn cả IPv6.

### 6.5. Kubernetes

Nếu management port nằm trong Pod, Kubernetes Service, NetworkPolicy, node routing và kubelet probe có thể quyết định khả năng truy cập. Không tạo Service public cho management port nếu không có yêu cầu được phê duyệt.

## 7. Authentication cho Actuator

Authentication xác định principal đang truy cập endpoint. Các lựa chọn có thể gồm:
- Spring Security với username/password.
- OAuth2/OIDC bearer token.
- Mutual TLS hoặc client certificate qua gateway.
- Reverse proxy authentication.
- Workload identity hoặc service identity.
- Network-restricted access kết hợp identity.

### 7.1. Không dựa duy nhất vào mạng nội bộ

Private subnet giảm khả năng tiếp cận nhưng workload trong cùng mạng có thể bị xâm nhập. Management endpoint vẫn cần xác thực theo threat model.

### 7.2. Identity riêng cho monitoring

Metrics scraper hoặc monitoring agent nên dùng identity chỉ có quyền đọc endpoint cần thiết. Không dùng admin credential toàn ứng dụng cho Prometheus hoặc health checker.

### 7.3. Admin identity

Người vận hành dùng danh tính cá nhân, MFA và privileged access workflow khi truy cập endpoint nhạy cảm. Không chia sẻ tài khoản admin giữa nhóm.

### 7.4. Reverse proxy authentication

Nếu proxy xác thực thay ứng dụng, backend chỉ nên tin identity header từ proxy được xác thực và không cho client gửi header giả trực tiếp tới backend. Hạn chế đường truy cập bỏ qua proxy.

### 7.5. JMX authentication

JMX connector có cơ chế authentication và TLS riêng tùy cấu hình. Bảo vệ registry port và connector port; không expose JMX không xác thực ra mạng. Local JMX cũng cần xem xét quyền process và host.

## 8. Authorization và role separation

Sau authentication, authorization quyết định principal được phép truy cập endpoint nào.

Một mô hình quyền tham khảo:

| Principal | Endpoint/permission |
|---|---|
| Kubelet/probe | Health group tối thiểu, không có detail |
| Metrics scraper | Prometheus/metrics read-only |
| Support operator | Health, info và một số diagnostic đã duyệt |
| SRE/administrator | Diagnostic endpoint theo quy trình đặc quyền |
| Application user | Không có quyền Actuator |
| Anonymous client | Chỉ endpoint công khai đã được đánh giá |

### 8.1. Quyền theo endpoint

Không cấp quyền truy cập tất cả Actuator chỉ vì principal cần xem health. Tách quyền health, metrics, diagnostics và state-changing operation.

### 8.2. Quyền thay đổi trạng thái

Endpoint như loggers hoặc shutdown cần quyền riêng và audit. Không cấp cho monitoring agent hoặc user ứng dụng thông thường.

### 8.3. Security filter chain

Spring Security filter chain cần áp dụng đúng cho request Actuator. Khi dùng nhiều SecurityFilterChain, kiểm tra thứ tự, request matcher và chain nào thực sự xử lý management path.

Một rule permitAll quá rộng hoặc matcher sai có thể vô tình mở toàn bộ endpoint. Kiểm thử cả endpoint được phép và endpoint phải bị từ chối.

### 8.4. Deny by default

Nếu principal không có role phù hợp, request phải bị từ chối. Không dùng allowlist theo URL ở proxy mà quên authorization ở backend nếu backend có đường truy cập khác.

## 9. Endpoint health và thông tin trạng thái

Health endpoint thường được dùng để kiểm tra ứng dụng và dependency có hoạt động hay không.

### 9.1. Health status

Health có thể phản ánh trạng thái UP, DOWN, OUT_OF_SERVICE hoặc UNKNOWN cùng component indicator tùy hệ thống. Trạng thái giúp orchestrator hoặc monitoring quyết định routing và restart.

### 9.2. Health details

Chi tiết health có thể tiết lộ:
- Tên database, broker hoặc dependency.
- Hostname, port và service name.
- Error message hoặc exception.
- Storage và disk information.
- Chi tiết cloud hoặc integration component.

Mặc định hiển thị detail có thể bị giới hạn tùy phiên bản/cấu hình. Cần xác minh hành vi thực tế và đặt policy không hiển thị chi tiết cho caller không tin cậy.

### 9.3. Health group

Tách nhóm health cho liveness, readiness và trạng thái tổng thể nếu cần. Không để liveness phụ thuộc vào một dịch vụ bên ngoài có thể khiến orchestrator restart liên tục khi dependency tạm thời lỗi.

### 9.4. Health check không phải authorization

Health endpoint chỉ cung cấp trạng thái. Không dùng việc health UP để chứng minh người dùng hoặc service có quyền gọi business API.

## 10. Liveness, readiness và Kubernetes probe

Kubernetes có thể gọi health endpoint để quyết định container có cần restart hoặc Pod có sẵn sàng nhận traffic không.

- **Liveness:** kiểm tra process có cần được khởi động lại không.
- **Readiness:** kiểm tra Pod có thể nhận request nghiệp vụ không.
- **Startup probe:** cho phép ứng dụng thời gian khởi động trước khi áp dụng liveness/readiness.

### 10.1. Chọn endpoint phù hợp

Dùng health group riêng cho liveness và readiness khi cần. Liveness thường không nên phụ thuộc vào database hoặc broker nếu restart ứng dụng không giúp khôi phục dependency.

### 10.2. Giới hạn thông tin probe

Probe chỉ cần status. Không trả chi tiết dependency, credential hoặc exception cho mọi caller. Nếu kubelet cần truy cập endpoint, thiết kế NetworkPolicy và port sao cho probe hợp lệ hoạt động.

### 10.3. Probe abuse

Một health endpoint có thể bị gọi quá thường xuyên hoặc kích hoạt kiểm tra dependency tốn tài nguyên. Đặt timeout, period, threshold và implementation hợp lý; tránh mỗi probe tạo query nặng.

### 10.4. Không dùng probe như monitoring duy nhất

Probe phục vụ quyết định vận hành của orchestrator. Vẫn cần monitoring bên ngoài, alert, dashboard và audit cho management endpoint.

## 11. Metrics và Prometheus endpoint

Metrics endpoint giúp quan sát JVM, HTTP request, database pool, cache, queue và application metrics.

### 11.1. Metrics disclosure

Metrics có thể tiết lộ:
- Tên service, instance và môi trường.
- Endpoint hoặc route nội bộ.
- Database pool và broker.
- Tenant hoặc customer label.
- Tỷ lệ lỗi và hoạt động người dùng.
- Phiên bản hoặc thành phần hạ tầng.

Không đưa token, email, user ID, session ID hoặc dữ liệu cá nhân vào metric label.

### 11.2. High cardinality

Label có giá trị biến thiên lớn có thể làm tăng memory, storage và query cost. Không dùng URL đầy đủ hoặc ID người dùng làm label nếu không có thiết kế kiểm soát.

### 11.3. Scrape authentication

Metrics scraper cần identity riêng và quyền chỉ đọc. Nếu dùng proxy hoặc service mesh, xác minh scrape path và certificate.

### 11.4. Metrics không thay thế audit

Metrics thường tổng hợp, không nhất thiết ghi từng lần admin truy cập hoặc thay đổi cấu hình. Cần audit event riêng cho thao tác nhạy cảm.

## 12. Endpoint env và configprops

Endpoint env và configprops có thể hiển thị property source, cấu trúc cấu hình và giá trị property theo mức độ được sanitize.

Rủi ro gồm:
- Tên biến môi trường và secret reference.
- Database URL, hostname và port.
- File path, profile và config server.
- OAuth client metadata hoặc integration endpoint.
- Key/token nếu sanitization thiếu hoặc bị tùy chỉnh sai.
- Cấu trúc nội bộ giúp attacker lập bản đồ hệ thống.

### 12.1. Sanitization

Không giả định mọi giá trị nhạy cảm đều được che theo mọi phiên bản và mọi property name. Kiểm tra quy tắc sanitization thực tế, custom key pattern và cách endpoint xử lý nested property.

### 12.2. Không expose cho anonymous

Thông thường, env và configprops chỉ nên dành cho operator có quyền chẩn đoán đặc biệt hoặc nên tắt exposure. Không dùng endpoint này làm trang cấu hình cho người dùng ứng dụng.

### 12.3. Secret manager

Ưu tiên lưu secret trong secret manager và tránh đưa secret vào cấu hình có thể bị dump. Dù giá trị được sanitize, tên property và metadata vẫn có thể tiết lộ thông tin.

### 12.4. Incident response

Nếu env/configprops bị lộ, xác định field nào thực sự xuất hiện, caller và khoảng thời gian truy cập. Xoay secret nếu có bằng chứng giá trị nhạy cảm đã bị tiết lộ.

## 13. Endpoint beans, conditions và mappings

Các endpoint này có thể giúp debug ứng dụng nhưng tiết lộ cấu trúc nội bộ.

### 13.1. Beans

Danh sách bean có thể tiết lộ class, dependency, scope và thành phần tích hợp. Thông tin này giúp attacker hiểu framework và cấu trúc ứng dụng.

### 13.2. Conditions

Condition report có thể tiết lộ auto-configuration, thư viện, profile và điều kiện runtime. Hạn chế truy cập cho nhóm kỹ thuật cần chẩn đoán.

### 13.3. Mappings

Mappings có thể liệt kê route, HTTP method và handler. Route nội bộ hoặc admin API có thể bị lộ, giúp attacker lập bản đồ endpoint.

### 13.4. Giảm rủi ro

Không expose rộng các endpoint chẩn đoán này. Dùng log, trace và công cụ nội bộ có quyền kiểm soát khi cần thông tin chi tiết.

## 14. Heapdump và threaddump

### 14.1. Heapdump

Heap dump có thể chứa object trong memory, bao gồm:
- Access token và refresh token.
- Password hoặc secret.
- Session data.
- Request/response payload.
- Customer data và cache.
- Connection string và credential.
- Dữ liệu tạm chưa được xóa.

Heapdump có thể lớn, tốn CPU, memory, disk và thời gian. Endpoint cho phép tải heap dump có thể trở thành đường exfiltration hoặc denial of service.

Chỉ cho phép operator đặc quyền trong quy trình chẩn đoán có phê duyệt. Bảo vệ file dump, giới hạn nơi lưu, mã hóa, retention và quyền truy cập. Không gửi dump lên dịch vụ bên ngoài không được phê duyệt.

### 14.2. Threaddump

Thread dump có thể chứa stack trace, class, đường dẫn, query, URL, tên thread và một phần dữ liệu liên quan request. Đây là thông tin hữu ích cho debug nhưng có thể giúp attacker hiểu ứng dụng.

### 14.3. Thu thập ngoài endpoint

Khi có thể, dùng quy trình vận hành có kiểm soát để thu thập diagnostic artifact trực tiếp từ môi trường quản trị. Hạn chế endpoint download công khai và lưu bằng chứng ở nơi được bảo vệ.

## 15. Loggers và endpoint thay đổi logging

Endpoint loggers có thể hiển thị logging level và trong một số cấu hình cho phép thay đổi level runtime.

Rủi ro:
- Bật DEBUG/TRACE làm lộ dữ liệu nhạy cảm.
- Log volume tăng gây cạn disk hoặc tăng chi phí.
- Log có thể chứa token, request body hoặc thông tin cá nhân.
- Tắt hoặc hạ mức log làm giảm khả năng phát hiện sự cố.
- Thay đổi level có thể gây ảnh hưởng hiệu năng.

Biện pháp:
- Chỉ operator được ủy quyền mới có quyền thay đổi.
- Audit principal, logger name, level cũ/mới và thời gian.
- Giới hạn thời gian thay đổi và tự động khôi phục baseline.
- Không log secret hoặc dữ liệu nhạy cảm.
- Cảnh báo khi root logger hoặc logger bảo mật thay đổi.

## 16. Shutdown và endpoint có side effect

Endpoint shutdown nếu được bật và expose có thể yêu cầu ứng dụng dừng. Việc này có thể gây downtime, mất xử lý đang diễn ra hoặc kích hoạt failover.

### 16.1. Mặc định đóng

Không bật endpoint shutdown nếu không có use case vận hành rõ ràng. Nếu cần, chỉ cho phép principal đặc quyền qua management network và approval workflow.

### 16.2. Kiểm soát side effect

Đánh giá endpoint nào hỗ trợ POST, DELETE hoặc thao tác thay đổi. Áp dụng authorization, CSRF protection phù hợp, audit và rate limit.

### 16.3. Tách khỏi health/metrics

Không dùng một role duy nhất cho health check, metrics và shutdown. Monitoring agent không nên có quyền dừng ứng dụng.

## 17. HTTP exchanges, sessions, caches và logfile

### 17.1. HTTP exchanges

Thông tin request/response có thể chứa URL, header, status và dữ liệu nhạy cảm tùy recorder. Giới hạn capture, masking và retention; không coi exchange repository là log vô hại.

### 17.2. Sessions

Session endpoint có thể tiết lộ session metadata hoặc identifier. Bảo vệ như dữ liệu xác thực; không expose session ID cho người không có quyền.

### 17.3. Caches

Endpoint cache có thể hiển thị cache name hoặc hỗ trợ thao tác clear theo cấu hình. Xóa cache có thể gây tăng tải database hoặc làm thay đổi hành vi ứng dụng. Cần quyền và audit riêng.

### 17.4. Logfile

Nếu expose log file, nội dung có thể chứa stack trace, request data, token hoặc thông tin hệ thống. Ưu tiên hệ thống log tập trung với RBAC, masking và retention thay vì mở log qua endpoint công khai.

## 18. JMX và management transport khác

Actuator endpoint có thể được expose qua JMX. Kiểm tra cả HTTP exposure và JMX exposure.

Cần bảo vệ:
- JMX registry port.
- RMI connector port.
- Authentication và access file.
- TLS và certificate.
- Host firewall.
- Local process permission.
- Remote management configuration.

JMX không nên được expose không xác thực ra mạng. Một JMX principal có quyền rộng có thể đọc thông tin runtime hoặc thực hiện thao tác quản trị tùy MBean.

Tắt remote JMX nếu không cần. Nếu cần, giới hạn nguồn, yêu cầu authentication/TLS và dùng role riêng.

## 19. Reverse proxy, ingress và API gateway

Proxy có thể route Actuator theo path hoặc port. Một cấu hình route quá rộng có thể vô tình expose management endpoint trên public domain.

Cần kiểm tra:
- Route /actuator hoặc base path tùy chỉnh.
- Path rewrite và trailing slash.
- HTTP method và header forwarding.
- Authentication tại edge và backend.
- Trusted proxy và source IP handling.
- Cache behavior.
- CORS và CSRF.
- Route trực tiếp tới Pod hoặc node có bypass proxy không.

### 19.1. Chặn route không cần thiết

Nếu chỉ health endpoint được phép qua load balancer, chỉ route path và method cụ thể. Không proxy toàn bộ management base path ra Internet.

### 19.2. Không chỉ dựa vào proxy

Backend có thể vẫn truy cập trực tiếp qua Pod IP, node port, service hoặc management port. Network policy và backend authorization cần nhất quán với edge policy.

### 19.3. Cache

Không cache response chứa health detail, env, configprops, metrics riêng tư hoặc diagnostic output tại shared CDN/proxy. Đặt cache-control phù hợp và kiểm tra thực tế.

## 20. CORS, CSRF và browser access

CORS kiểm soát browser JavaScript có thể đọc response cross-origin; nó không phải authentication hoặc authorization.

Nếu management endpoint có thể được truy cập từ browser:
- Chỉ cho phép origin cần thiết.
- Không dùng wildcard origin cùng credential.
- Hạn chế method và header.
- Bảo vệ cookie và session.
- Áp dụng CSRF protection phù hợp cho thao tác thay đổi trạng thái.
- Tránh đưa management UI vào cùng trust zone với website public.

Nếu dùng bearer token không tự động gửi bởi browser, threat model CSRF khác với cookie-based session, nhưng vẫn cần bảo vệ token khỏi XSS và log. Không tắt CSRF toàn cục chỉ để làm Actuator hoạt động mà chưa đánh giá.

## 21. Network isolation và management access

Management endpoint nên có đường truy cập riêng cho operator và monitoring.

Các biện pháp:
- Private subnet hoặc management network.
- Firewall/security group allowlist.
- Kubernetes NetworkPolicy.
- VPN, bastion hoặc privileged access gateway.
- Tách management port khỏi public Service.
- Chỉ monitoring agent được scrape metrics cần thiết.
- Hạn chế JMX remote access.
- Kiểm soát IPv4 và IPv6.
- Ghi audit cho đường truy cập quản trị.

Không giả định private network là trusted tuyệt đối. Identity và authorization vẫn cần được áp dụng.

## 22. Cấu hình exposure tối thiểu

Ví dụ YAML minh họa cho ứng dụng chỉ cần health, info và Prometheus metrics qua HTTP:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
      show-components: never
  server:
    port: 8081
~~~

Cấu hình này chỉ minh họa endpoint exposure và health detail. Nó không tự cấu hình authentication, authorization, firewall, TLS hoặc JMX. Cần kiểm tra endpoint access behavior theo phiên bản Spring Boot và dependency thực tế.

### 22.1. Không dùng wildcard include

Tránh expose toàn bộ endpoint qua wildcard trong production nếu không có đánh giá và kiểm soát rất cụ thể. Danh sách allowlist giúp giảm khả năng vô tình mở endpoint mới khi nâng cấp dependency.

### 22.2. JMX policy

Nếu không dùng JMX, tắt hoặc không expose remote management. Nếu dùng, cấu hình riêng authentication, TLS, access file và firewall.

### 22.3. Tách cấu hình theo môi trường

Development có thể cần diagnostics rộng hơn production. Dùng profile và policy rõ ràng, bảo đảm profile production không kế thừa exposure rộng ngoài ý muốn.

### 22.4. Kiểm tra effective configuration

Xác minh cấu hình cuối cùng sau khi ghép profile, environment variable, command line, config server và deployment manifest. Không chỉ review một file YAML trong repository.

## 23. Spring Security và endpoint-specific access

Một ứng dụng có thể dùng Spring Security để bảo vệ management path. Cần thiết kế theo endpoint và principal, đồng thời giữ tương thích với security policy của business API.

Ví dụ pseudo-code về nguyên tắc phân quyền:

~~~java
// Minh hoa y tuong; can ghep vao SecurityFilterChain thuc te cua ung dung.
http
    .securityMatcher("/actuator/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/actuator/health/liveness").permitAll()
        .requestMatchers("/actuator/health/readiness").permitAll()
        .requestMatchers("/actuator/prometheus").hasAuthority("SCOPE_metrics.read")
        .anyRequest().hasRole("OPS")
    );
~~~

Đây là ví dụ khái niệm, không phải cấu hình hoàn chỉnh cho mọi ứng dụng. Cần kiểm tra chain order, authentication provider, CSRF, session policy, matcher, health group và quyền thực tế. Nếu management server dùng port riêng hoặc security chain riêng, request matcher và filter chain phải được thiết kế tương ứng.

### 23.1. Health public tối thiểu

Nếu probe cần truy cập không xác thực, chỉ cho phép health group tối thiểu và không trả component detail. Không mở tất cả endpoint health chỉ vì cần Kubernetes probe.

### 23.2. Metrics identity

Dùng scope hoặc role chỉ đọc metrics. Không cấp OPS role cho Prometheus scraper.

### 23.3. Diagnostics role

Các endpoint diagnostic có thể tiết lộ dữ liệu nhạy cảm. Cấp cho nhóm vận hành cụ thể, thời hạn phù hợp và audit.

### 23.4. Admin role

Endpoint có side effect chỉ dành cho role đặc quyền và quy trình change/incident được phê duyệt. Không dùng role quản trị chung cho tất cả operator.

## 24. Audit, logging và monitoring

Cần ghi nhận ai truy cập endpoint nào, từ đâu, vào lúc nào và kết quả ra sao.

### 24.1. Sự kiện cần thu thập

- Authentication success/failure.
- Principal, role và source network.
- Endpoint path và HTTP method.
- Response status và request ID.
- Endpoint exposure hoặc security configuration change.
- JMX connection và MBean operation nếu có.
- Log level change.
- Shutdown request.
- Diagnostic download như heapdump.
- Health status transition.
- Metrics scrape failure và unusual rate.
- Reverse proxy route hoặc firewall change.

### 24.2. Không ghi dữ liệu nhạy cảm

Không ghi Authorization header, cookie, bearer token, password hoặc response body chứa env/heapdump. Path có thể chứa identifier nhạy cảm; cần masking theo policy.

### 24.3. Alert

Cảnh báo khi:
- Endpoint diagnostic được truy cập ngoài lịch.
- env/configprops/heapdump được gọi.
- Shutdown hoặc logger level thay đổi.
- Principal lạ truy cập management port.
- Endpoint mới xuất hiện hoặc exposure thay đổi.
- Health detail bắt đầu trả component bất thường.
- Metrics scrape tăng đột biến.
- Management listener bind trên interface mới.

### 24.4. Correlation

Dùng request ID, principal, source address và deployment version để nối request Actuator với thay đổi cấu hình hoặc sự cố vận hành.

## 25. Quản lý version và dependency

Actuator là một phần của Spring Boot dependency stack. Lỗ hổng hoặc thay đổi behavior có thể ảnh hưởng endpoint.

Cần:
- Dùng Spring Boot version còn được hỗ trợ.
- Quản lý dependency qua BOM hoặc version catalog phù hợp.
- Theo dõi security advisory của Spring Boot, Spring Framework và thư viện liên quan.
- Review release note khi nâng cấp endpoint behavior hoặc access policy.
- Scan dependency và image.
- Kiểm thử exposure sau khi thêm starter hoặc module mới.
- Không giữ endpoint custom hoặc plugin không còn owner.

Nâng cấp có thể thêm endpoint, thay đổi default access hoặc behavior. Sau mỗi lần nâng cấp cần xác minh effective exposure, authentication và authorization trên runtime.

## 26. Ứng phó sự cố Actuator bị expose

Khi phát hiện management endpoint bị truy cập trái phép hoặc lộ dữ liệu:

### Bước 1: Xác định phạm vi

Ghi application, version, endpoint, base path, port, source IP, principal, thời điểm và network path.

### Bước 2: Bảo toàn bằng chứng

Thu thập access log, reverse proxy log, authentication event, JMX log, configuration snapshot và deployment history. Không lưu lại token hoặc dump nhạy cảm vào nơi không bảo vệ.

### Bước 3: Containment

Theo incident commander:
- Chặn route hoặc network access ngoài ý muốn.
- Tắt exposure endpoint nhạy cảm.
- Thu hồi principal/token có nguy cơ bị lộ.
- Đóng JMX remote access nếu bị expose ngoài policy.
- Giới hạn management port tới management network.
- Giữ log và bằng chứng cần điều tra.

### Bước 4: Đánh giá dữ liệu

Xác định caller có đọc env, configprops, heapdump, logfile, mappings, beans hoặc thread dump không. Kiểm tra giá trị nhạy cảm thực sự xuất hiện và các secret liên quan.

### Bước 5: Đánh giá thao tác thay đổi

Kiểm tra loggers, shutdown hoặc thao tác cache/configuration. Xác định ứng dụng có bị dừng, thay đổi logging hoặc suy giảm khả năng giám sát không.

### Bước 6: Khắc phục

- Thu hẹp exposure và access policy.
- Sửa SecurityFilterChain và proxy route.
- Xoay secret/certificate nếu có bằng chứng bị lộ.
- Cập nhật Spring Boot và dependency khi cần.
- Bật audit và alert.
- Xác minh health probe và metrics vẫn hoạt động.

### Bước 7: Phục hồi và rà soát

Kiểm thử endpoint được phép và bị từ chối. Cập nhật inventory, exception, runbook và baseline sau sự cố.

## 27. Quy trình kiểm thử Actuator endpoint có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi ứng dụng, môi trường, version, hostname, port, base path, source network, principal test và endpoint được phép. Không kiểm thử trên hệ thống ngoài phạm vi.

### Bước 2: Thu thập cấu hình

Lấy dependency, endpoint enabled/access/exposure, management port, bind address, JMX, security chain, proxy và network policy. Ưu tiên read-only.

### Bước 3: Lập danh sách endpoint

Xác định endpoint HTTP và JMX thực sự tồn tại. Không suy ra chỉ từ dependency hoặc tài liệu của version khác.

### Bước 4: Kiểm tra network reachability

Từ các source được phê duyệt, xác nhận management port chỉ tiếp cận từ management network. Kiểm tra cả đường trực tiếp tới Pod/node và qua ingress/proxy.

### Bước 5: Kiểm tra authentication

Dùng principal test để xác nhận anonymous bị từ chối ở endpoint yêu cầu xác thực. Không dùng credential thật của người khác.

### Bước 6: Kiểm tra authorization

Xác nhận probe chỉ truy cập health cần thiết, scraper chỉ đọc metrics và application user không truy cập diagnostics/admin endpoint.

### Bước 7: Kiểm tra sanitization

Dùng fixture không chứa secret thật để kiểm tra env/configprops, health detail và logfile. Không tải heapdump production chỉ để chứng minh endpoint có thể truy cập.

### Bước 8: Kiểm tra method và side effect

Xác nhận method không được phép bị từ chối. Không gọi shutdown, đổi logger hoặc clear cache trên production trừ khi có change được phê duyệt.

### Bước 9: Kiểm tra JMX

Xác nhận remote JMX không mở ngoài phạm vi, authentication/TLS được yêu cầu và quyền MBean phù hợp.

### Bước 10: Kiểm tra audit và monitoring

Tạo request test được phê duyệt để xác nhận log ghi principal, endpoint, source và kết quả nhưng không ghi token hoặc response nhạy cảm.

### Bước 11: Ghi bằng chứng và hồi quy

Ghi endpoint, method, principal, source zone, response status và policy. Sau thay đổi, xác nhận probe, scrape và vận hành hợp lệ vẫn hoạt động.

## 28. Ví dụ lệnh kiểm tra read-only

Các lệnh dưới đây minh họa việc kiểm tra endpoint trong môi trường được phê duyệt. Dùng fixture và không lưu response nhạy cảm.

Kiểm tra health status:

~~~bash
curl --fail --silent --show-error https://app.internal.example/actuator/health
~~~

Kiểm tra endpoint info nếu được phép:

~~~bash
curl --fail --silent --show-error https://app.internal.example/actuator/info
~~~

Kiểm tra HTTP status của một endpoint cần authentication bằng credential test được cấp:

~~~bash
curl --silent --output /dev/null --write-out "%{http_code}\n" \
  --user "$ACTUATOR_TEST_USER:$ACTUATOR_TEST_PASSWORD" \
  https://app.internal.example/actuator/metrics
~~~

Kiểm tra listener trên Linux:

~~~bash
ss -lntp
~~~

Xem Service và NetworkPolicy trong namespace được phép:

~~~bash
kubectl get services,networkpolicies -n application-namespace
~~~

Không dùng lệnh đọc response đầy đủ với env, configprops, heapdump hoặc logfile trên production nếu chưa có approval và quy trình bảo vệ dữ liệu. Không đặt password thật trực tiếp trong shell history; dùng secret injection an toàn cho môi trường test.

## 29. Ví dụ thực tế: Spring Boot API trên Kubernetes

Một API Spring Boot chạy trong Kubernetes. Ứng dụng có business listener ở port 8080 và management listener ở port 8081. Kubernetes cần health probe; Prometheus cần scrape metrics; nhóm SRE cần diagnostics có kiểm soát.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định Pod, Service, ingress, management port, kubelet probe, Prometheus scraper và SRE access path.
2. **Exposure:** chỉ expose health, info và prometheus qua HTTP; diagnostics không nằm trên public ingress.
3. **Network:** management port chỉ cho probe và scraper từ nguồn cần thiết; SRE truy cập qua management gateway.
4. **Authentication:** metrics scraper dùng service identity riêng; SRE dùng danh tính cá nhân và MFA.
5. **Authorization:** probe chỉ đọc liveness/readiness; scraper chỉ đọc metrics; SRE role có diagnostics theo policy.
6. **Health detail:** public health response chỉ trả status, không tiết lộ database hostname hoặc dependency detail.
7. **Secrets:** env/configprops không expose cho anonymous; secret được sanitize và không ghi vào log.
8. **JMX:** remote JMX tắt nếu không cần; nếu dùng, giới hạn network và authentication.
9. **Audit:** ghi request tới endpoint nhạy cảm và thay đổi logger level.
10. **Kiểm thử:** xác nhận user ứng dụng không truy cập được endpoint diagnostics và scraper không thể gọi thao tác thay đổi.
11. **Monitoring:** cảnh báo khi management route hoặc port thay đổi, heapdump được gọi hoặc principal lạ truy cập.
12. **Review:** cập nhật inventory sau mỗi lần nâng cấp Spring Boot hoặc thay đổi ingress.

Kết quả mong muốn là health probe và metrics hoạt động ổn định, operator có quyền đúng nhu cầu và endpoint chẩn đoán không trở thành đường truy cập dữ liệu hoặc điều khiển ứng dụng.

## 30. Mẫu inventory cho Actuator endpoint

Ví dụ metadata minh họa:

~~~yaml
application_id: ORDER-API-01
framework: spring-boot
environment: production
owner: order-platform
actuator:
  base_path: /actuator
  transport:
    http: enabled
    jmx_remote: disabled
  management_server:
    port: 8081
    network_scope: private
    public_ingress: prohibited
  web_exposure:
    include:
      - health
      - info
      - prometheus
    exclude:
      - env
      - configprops
      - heapdump
      - threaddump
      - shutdown
  health:
    details_for_anonymous: never
    liveness_group: enabled
    readiness_group: enabled
  authorization:
    probe: health_only
    metrics_scraper: metrics_read_only
    sre: approved_diagnostics
    application_user: denied
  jmx:
    remote_access: disabled
  audit:
    management_access: enabled
    state_change: enabled
monitoring:
  endpoint_exposure_drift: alerted
  diagnostic_download: alerted
  logger_change: alerted
review:
  owner: order-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Cần xác minh cấu hình effective, vì endpoint có thể bị expose qua HTTP, JMX, proxy hoặc một management listener khác.

## 31. Những sai lầm thường gặp

**Expose toàn bộ endpoint:** một endpoint debug có thể làm lộ cấu hình hoặc cho phép thay đổi trạng thái.

**Chỉ đổi base path:** đường dẫn khó đoán không thay thế authentication và authorization.

**Cho rằng port riêng tự động private:** firewall, routing và bind address vẫn quyết định khả năng tiếp cận.

**Chỉ bảo vệ bằng firewall:** workload nội bộ bị xâm nhập vẫn có thể truy cập endpoint nếu không có identity control.

**Cho monitoring agent quyền admin:** scraper chỉ cần đọc metrics hoặc health.

**Hiển thị health detail công khai:** component detail có thể lộ topology và dependency.

**Tin sanitization mặc định tuyệt đối:** custom property, version hoặc nested structure có thể làm lộ giá trị nhạy cảm.

**Expose env/configprops để tiện support:** các endpoint này có thể tiết lộ cấu hình và secret reference.

**Cho phép heapdump không kiểm soát:** dump có thể chứa dữ liệu nhạy cảm và gây tải lớn.

**Không audit loggers/shutdown:** thao tác runtime có thể ảnh hưởng availability và khả năng điều tra.

**Quên JMX:** tắt HTTP exposure nhưng để remote JMX mở có thể vẫn lộ management surface.

**Proxy route quá rộng:** public ingress có thể vô tình chuyển tiếp toàn bộ /actuator.

**Tắt CSRF toàn cục:** có thể mở rủi ro cho endpoint có side effect nếu dùng browser/session authentication.

**Không kiểm tra sau nâng cấp:** version mới có thể thay đổi endpoint, default access hoặc behavior.

**Dùng probe làm monitoring duy nhất:** probe không thay thế audit, metrics và alert.

## 32. Checklist rà soát Actuator endpoint

- [ ] Đã kiểm kê Spring Boot version và Actuator dependency.
- [ ] Đã kiểm kê HTTP và JMX endpoint.
- [ ] Đã xác minh endpoint enabled/access/exposure thực tế.
- [ ] HTTP exposure dùng allowlist nhỏ theo nhu cầu.
- [ ] Endpoint env/configprops/beans/conditions/mappings bị hạn chế.
- [ ] Heapdump, threaddump và logfile được bảo vệ đặc biệt.
- [ ] Shutdown và thao tác thay đổi trạng thái bị tắt nếu không cần.
- [ ] Management port, bind address và IPv4/IPv6 được rà soát.
- [ ] Management listener không bị expose qua public ingress.
- [ ] SecurityFilterChain và matcher được kiểm thử.
- [ ] Authentication và role separation được áp dụng.
- [ ] Probe chỉ truy cập health group tối thiểu.
- [ ] Health detail không tiết lộ dependency cho caller không tin cậy.
- [ ] Metrics scraper có identity read-only riêng.
- [ ] Metrics label không chứa dữ liệu cá nhân hoặc secret.
- [ ] JMX remote access tắt hoặc được bảo vệ bằng authentication/TLS.
- [ ] Reverse proxy chỉ route endpoint và method được phép.
- [ ] Đường truy cập trực tiếp tới Pod/node không bypass policy.
- [ ] CORS, CSRF và browser access được đánh giá.
- [ ] Log không ghi token, cookie, password hoặc response nhạy cảm.
- [ ] Có audit cho endpoint access và state-changing operation.
- [ ] Có alert cho diagnostic download, logger change và exposure drift.
- [ ] Dependency được cập nhật và exposure được kiểm tra sau upgrade.
- [ ] Có quy trình ứng phó khi Actuator bị expose.
- [ ] Owner, exception expiry và lịch review được cập nhật.

## 33. Kết luận

Actuator endpoint là giao diện vận hành của ứng dụng Spring Boot và có thể cung cấp thông tin hoặc thao tác ảnh hưởng trực tiếp tới runtime. Attack surface bao gồm HTTP endpoint, JMX, management port, security filter chain, reverse proxy, health/metrics, diagnostic endpoint và thao tác thay đổi trạng thái.

Thiết kế an toàn cần chỉ expose endpoint thực sự cần thiết, tách quyền probe, monitoring, diagnostics và admin, giới hạn management network, xác thực principal và audit thao tác nhạy cảm. Các endpoint env, configprops, heapdump, threaddump, mappings, logfile và shutdown cần được đánh giá đặc biệt vì có thể tiết lộ dữ liệu hoặc ảnh hưởng availability. Sau mỗi lần nâng cấp framework hoặc thay đổi ingress, cần xác minh lại cấu hình effective và kiểm thử cả đường truy cập được phép lẫn bị từ chối.

## Thuật ngữ cần nhớ

- **Spring Boot Actuator:** bộ tính năng giám sát và quản trị ứng dụng Spring Boot.
- **Actuator endpoint:** giao diện đọc trạng thái hoặc thực hiện thao tác quản trị.
- **Management port:** port dành cho management endpoint.
- **Base path:** tiền tố URL chứa các HTTP endpoint.
- **Exposure:** cách endpoint được công bố qua HTTP hoặc JMX.
- **JMX:** Java Management Extensions, cơ chế quản trị và giám sát thành phần Java.
- **Health group:** nhóm health indicator phục vụ mục đích kiểm tra riêng.
- **Liveness probe:** kiểm tra container có cần restart hay không.
- **Readiness probe:** kiểm tra Pod có sẵn sàng nhận traffic không.
- **Prometheus:** hệ thống monitoring thu thập metrics theo mô hình scrape.
- **Sanitization:** che hoặc loại bỏ giá trị nhạy cảm khỏi output.
- **Heapdump:** bản chụp heap memory của JVM.
- **Threaddump:** bản chụp thread và stack trace của JVM.
- **SecurityFilterChain:** chuỗi filter Spring Security xử lý request.
- **Management plane:** mặt phẳng phục vụ quản trị và vận hành.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.
- **Exposure drift:** thay đổi ngoài dự kiến trong danh sách endpoint được expose.

