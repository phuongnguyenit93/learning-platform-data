# Actuator exposure: kiểm soát bề mặt quản trị và quan sát của ứng dụng

Spring Boot Actuator cung cấp các endpoint để quan sát trạng thái và vận hành ứng dụng, ví dụ health, info, metrics, loggers, env, configprops, beans, mappings, threaddump và heapdump. Các endpoint này giúp đội vận hành kiểm tra tình trạng dịch vụ, thu thập metrics, chẩn đoán lỗi và tích hợp với hệ thống giám sát. Tuy nhiên, chúng cũng có thể tiết lộ cấu hình nội bộ, thông tin hạ tầng, dữ liệu trong bộ nhớ hoặc cho phép thay đổi hành vi ứng dụng nếu được mở rộng quyền không phù hợp.

Actuator exposure là một phần của **configuration attack surface**. Một endpoint quản trị vô tình được công khai qua Internet, ingress, load balancer, service mesh hoặc cổng JMX có thể tạo đường truy cập ngoài dự kiến. Ngay cả endpoint chỉ đọc cũng có thể tiết lộ route, tên bean, cấu hình, dependency, trạng thái database, thông tin môi trường hoặc metrics có dữ liệu nhạy cảm. Endpoint có thao tác ghi như loggers hoặc shutdown có thể làm thay đổi hệ thống hoặc gây gián đoạn.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê endpoint Actuator đang được bật, được expose qua HTTP/JMX, được phép truy cập theo identity nào, được định tuyến qua network nào và được ghi audit ra sao. Mục tiêu là chỉ cung cấp những endpoint thực sự cần thiết, bảo vệ chúng bằng authentication và authorization, giới hạn phạm vi mạng, giảm dữ liệu trả về và theo dõi thay đổi cấu hình trong suốt vòng đời ứng dụng.

## 1. Actuator là gì?

Spring Boot Actuator là tập hợp tính năng production-ready cho ứng dụng Spring Boot. Actuator cung cấp endpoint và cơ chế tích hợp để quan sát, kiểm tra và quản lý ứng dụng đang chạy. Một số endpoint đọc thông tin; một số endpoint có thể nhận thao tác thay đổi trạng thái.

Các nhóm chức năng thường gặp:

- **Health:** trạng thái ứng dụng và các thành phần phụ thuộc như database, disk space, broker hoặc service bên ngoài.
- **Info:** thông tin ứng dụng do nhóm phát triển cấu hình, ví dụ phiên bản, build metadata hoặc commit.
- **Metrics:** số liệu runtime và application metrics.
- **Prometheus:** xuất metrics theo định dạng Prometheus khi có integration tương ứng.
- **Loggers:** đọc và trong một số cấu hình có thể thay đổi mức log của logger.
- **Env:** thông tin môi trường và property sources.
- **Configprops:** các cấu hình đã bind vào bean.
- **Beans:** danh sách Spring bean và quan hệ phụ thuộc.
- **Mappings:** các request mapping được ứng dụng đăng ký.
- **Threaddump:** thông tin thread và stack trace.
- **Heapdump:** dump heap để chẩn đoán bộ nhớ.
- **Shutdown:** yêu cầu dừng ứng dụng nếu endpoint được bật và expose.
- **Conditions:** điều kiện auto-configuration đã match hoặc không match.
- **Scheduledtasks:** các tác vụ được lên lịch.
- **Caches:** thông tin cache và thao tác cache tùy endpoint/phiên bản.
- **Http exchanges:** thông tin trao đổi HTTP được ghi nhận theo cấu hình.

Danh sách endpoint, khả năng thao tác, tên property và hành vi mặc định có thể thay đổi theo phiên bản Spring Boot, dependency được thêm và cấu hình ứng dụng. Cần kiểm tra đúng phiên bản đang triển khai; không dựa vào một danh sách endpoint trên mạng như thể mọi ứng dụng đều có cùng bề mặt.

## 2. Bốn lớp cần phân biệt: enabled, access, exposure và network reachability

Một lỗi thiết kế thường gặp là coi việc bật hoặc tắt một property duy nhất là đủ bảo vệ Actuator. Trên thực tế, cần phân biệt các lớp:

1. **Enabled:** endpoint có được khởi tạo và hoạt động trong ứng dụng hay không.
2. **Access:** endpoint cho phép loại thao tác nào, ví dụ read-only hoặc read-write, tùy khả năng của phiên bản.
3. **Exposure:** endpoint được công bố qua giao thức nào, thường là HTTP hoặc JMX.
4. **Network reachability:** client nào có thể kết nối đến listener, port, path hoặc MBean server.
5. **Authentication/authorization:** caller có được xác thực và có quyền thực hiện request hay không.
6. **Data minimization:** endpoint trả về bao nhiêu thông tin và có tiết lộ dữ liệu nhạy cảm hay không.

Một endpoint không được expose qua HTTP vẫn có thể được expose qua JMX. Một endpoint được expose nhưng bị firewall chặn vẫn có thể truy cập từ workload nội bộ. Một endpoint chỉ đọc vẫn có thể tiết lộ thông tin hữu ích cho reconnaissance. Một endpoint được bảo vệ bởi network policy vẫn cần authorization vì network boundary có thể thay đổi hoặc bị vượt qua từ một workload đã bị compromise.

~~~mermaid
flowchart TD
    Endpoint["Actuator endpoint"] --> Enabled{"Enabled?"}
    Enabled -->|No| Disabled["Không hoạt động"]
    Enabled -->|Yes| Access{"Access policy"}
    Access --> Exposure{"HTTP / JMX exposure"}
    Exposure --> Network["Listener, port, proxy, ingress, firewall"]
    Network --> Auth["Authentication"]
    Auth --> Authz["Authorization"]
    Authz --> Data["Response data / operation"]
~~~

Khi review, phải xác minh đường đi từ client đến endpoint và quyền hiệu lực tại endpoint. Chỉ nhìn thấy endpoint trong ứng dụng hoặc chỉ thấy property exposure trong YAML không đủ để kết luận mức độ phơi nhiễm.

## 3. HTTP exposure và JMX exposure

Actuator có thể công bố endpoint qua HTTP và JMX. Hai kênh này có bề mặt truy cập và cơ chế bảo vệ khác nhau.

### 3.1. HTTP endpoint

HTTP endpoint thường nằm dưới management base path, mặc định thường là /actuator nếu không đổi cấu hình. Ví dụ:

- /actuator/health
- /actuator/info
- /actuator/metrics
- /actuator/prometheus
- /actuator/env
- /actuator/loggers

Đường dẫn thực tế phụ thuộc management.endpoints.web.base-path, path mapping, management context và reverse proxy. Không nên dựa vào việc đổi path để coi endpoint đã được bảo vệ; attacker có thể phát hiện path qua cấu hình, source, error, tài liệu hoặc scan trong phạm vi được phép.

### 3.2. JMX endpoint

JMX cho phép quản trị và quan sát Java application thông qua MBean. Actuator có thể expose endpoint qua MBean server. Nếu JMX remote được bật hoặc cổng quản trị bị mở ra mạng, một client có quyền có thể đọc thông tin hoặc gọi operation của MBean.

Kiểm soát:

- Tắt JMX exposure nếu không có nhu cầu vận hành rõ ràng.
- Nếu cần, chỉ cho phép kết nối từ host quản trị hoặc monitoring agent được phê duyệt.
- Dùng cơ chế authentication, TLS và authorization phù hợp với JMX deployment.
- Không mở cổng JMX remote trực tiếp ra Internet.
- Kiểm soát registry port và RMI port nếu sử dụng remote JMX.
- Ghi audit truy cập và thao tác quản trị.
- Xác minh cấu hình JMX thực tế trong JVM/container, không chỉ property Actuator.

Tắt JMX exposure của Actuator không nhất thiết đồng nghĩa mọi JMX interface của JVM đã bị tắt. Cần kiểm tra cả JVM flags, application server, agent và MBean do thư viện khác đăng ký.

## 4. Endpoint nào có thể tạo rủi ro?

Mức độ rủi ro phụ thuộc endpoint, dữ liệu trả về, quyền caller, phiên bản và cấu hình. Bảng sau nêu các nhóm cần review; không phải mọi endpoint đều luôn nguy hiểm hoặc luôn bật.

| Endpoint/nhóm | Mục đích hợp lệ | Rủi ro nếu expose sai phạm vi |
|---|---|---|
| health | Kiểm tra trạng thái ứng dụng | Lộ trạng thái database, broker, disk, dependency hoặc topology qua detail/component |
| info | Build và release metadata | Lộ version, commit, branch, build environment hoặc thông tin nội bộ |
| metrics | Runtime/application metrics | Lộ tên service, traffic, queue, tenant label hoặc dữ liệu vận hành |
| prometheus | Scrape metrics | Expose lượng lớn metrics và label ra mạng không tin cậy |
| env | Chẩn đoán environment/property | Lộ property name, source, endpoint, username hoặc secret chưa được redact |
| configprops | Chẩn đoán cấu hình đã bind | Lộ cấu trúc config, credential reference, endpoint và giá trị nhạy cảm |
| beans | Quan sát Spring context | Lộ class, bean name, dependency và thành phần nội bộ |
| mappings | Quan sát route | Lộ API path, controller, method và bề mặt chức năng |
| loggers | Chẩn đoán log level | Thay đổi log level có thể gây lộ dữ liệu hoặc tăng tải |
| threaddump | Chẩn đoán thread | Lộ stack trace, class, request context và thông tin runtime |
| heapdump | Phân tích memory | Có thể chứa token, password, session, PII và dữ liệu ứng dụng |
| shutdown | Dừng ứng dụng | Gây gián đoạn dịch vụ nếu caller có thể kích hoạt |
| conditions | Chẩn đoán auto-configuration | Lộ dependency, feature và cấu hình nội bộ |
| scheduledtasks | Kiểm tra scheduled job | Lộ tên tác vụ, thời gian chạy và kiến trúc nội bộ |
| caches | Quan sát hoặc thao tác cache | Lộ cache name/structure; thao tác có thể ảnh hưởng availability |
| httpexchanges | Chẩn đoán HTTP exchange | Có thể tiết lộ URL, header hoặc dữ liệu request tùy recorder/configuration |

### 4.1. Health không phải lúc nào cũng vô hại

Health endpoint thường được dùng cho liveness/readiness probe. Trạng thái UP/DOWN đơn giản có thể phù hợp để công bố trong một số kiến trúc, nhưng detail và component status có thể tiết lộ:

- Database engine hoặc tên dependency.
- Message broker, cache hoặc external service đang dùng.
- Host/disk/path và tình trạng tài nguyên.
- Service dependency graph.
- Trạng thái kết nối đến hệ thống nội bộ.

Chỉ công bố trạng thái tổng quát nếu client bên ngoài thực sự cần. Dùng cấu hình show-details/show-components phù hợp với authorization và tách health group cho liveness/readiness nếu kiến trúc yêu cầu.

### 4.2. Env và configprops

Env/configprops có thể giúp điều tra lỗi cấu hình, nhưng property names và source names cũng có giá trị reconnaissance. Một số phiên bản/cấu hình Spring Boot có cơ chế sanitize các tên property được nhận diện là nhạy cảm; không nên giả định mọi custom key đều được che.

Không dựa vào sanitize mặc định như lớp bảo vệ duy nhất. Không lưu secret plaintext trong property source nếu có thể dùng secret manager/reference. Không expose env/configprops cho caller không tin cậy; kiểm tra response thực tế với key custom như apiCredential, signingMaterial hoặc internalEndpoint.

### 4.3. Heapdump và threaddump

Heapdump có thể chứa object đang sống trong JVM, bao gồm access token, session, password, request payload, dữ liệu cá nhân và thông tin kết nối. Heapdump thường lớn, có thể gây tải I/O/disk và bản thân file cần được bảo vệ như dữ liệu nhạy cảm.

Threaddump thường không chứa toàn bộ heap nhưng có thể lộ class, method, thread name, stack, request context hoặc một phần thông tin được ghi vào tên thread/logging context.

Không expose heapdump/threaddump rộng rãi. Khi cần chẩn đoán, dùng quy trình break-glass hoặc công cụ nội bộ có kiểm soát, lưu file trong vùng bảo mật, giới hạn người truy cập và xóa theo retention đã duyệt.

### 4.4. Loggers và shutdown

Loggers có thể cho phép đọc hoặc thay đổi mức log. Nếu tăng DEBUG/TRACE trên package rộng, ứng dụng có thể ghi thêm header, payload hoặc thông tin nhạy cảm, đồng thời tăng CPU, disk và chi phí log. Shutdown có thể dừng ứng dụng và gây outage nếu endpoint được bật, expose và authorization sai.

Chỉ bật chức năng thay đổi log level khi có nhu cầu vận hành, giới hạn caller, ghi audit, đặt thời hạn thay đổi và khôi phục mức log sau chẩn đoán. Shutdown nên bị vô hiệu hóa nếu không có use case đã được phê duyệt; nếu cần, chỉ cho phép operator đặc quyền qua kênh quản trị.

## 5. Kiểm kê Actuator attack surface

Inventory cần ghi endpoint và toàn bộ đường truy cập, không chỉ danh sách property.

| Trường | Nội dung cần ghi |
|---|---|
| Application/service | Tên dịch vụ, owner và môi trường |
| Spring Boot version | Phiên bản framework và Actuator dependency |
| Endpoint ID | ID endpoint được đăng ký |
| Enabled/access | Trạng thái enabled và quyền thao tác nếu phiên bản hỗ trợ |
| Exposure | HTTP, JMX hoặc kênh khác |
| HTTP path | Base path, path mapping và endpoint URL |
| Management port | Port, address, protocol và TLS |
| Security chain | Authentication mechanism và authorization rule |
| Principal/role | User, service account, OAuth scope hoặc role được phép |
| Network path | Ingress, load balancer, service, proxy, mesh, firewall và NetworkPolicy |
| Response data | Detail, component, property, metric label hoặc dump |
| Write operation | Endpoint có thể thay đổi log, cache, shutdown hoặc trạng thái khác |
| Consumer | Monitoring, orchestrator, operator, support tool hoặc external client |
| Audit | Request log, admin action, access denied và config change |
| Owner/review | Owner, lý do exposure, ngày review và expiry của exception |
| Evidence | Config snapshot, security test, network route và response sample đã redacted |

Không lưu response có secret, heapdump, token hoặc dữ liệu người dùng vào inventory. Dùng endpoint ID, policy reference, owner và evidence đã redacted.

### 5.1. Nguồn phát hiện

- Dependency tree/build file để xác định Actuator version và starter.
- application.yml/application.properties và profile-specific configuration.
- Environment variable, config server và deployment manifest.
- Spring Security filter chain và authorization configuration.
- JVM arguments và JMX configuration.
- Dockerfile, container port, compose và Kubernetes Service/Ingress.
- API gateway, reverse proxy, load balancer và service mesh.
- Firewall, security group, NetworkPolicy và routing table.
- Monitoring agent, Prometheus scrape config và operator integration.
- Runtime endpoint discovery, application logs và security audit.

Chỉ đọc application.yml có thể bỏ sót profile production, environment variable, Helm values, config server hoặc command-line override. Cần xác minh cấu hình runtime của môi trường thuộc phạm vi.

## 6. Exposure theo môi trường và profile

Actuator thường được cấu hình khác nhau giữa local, test, staging và production. Cấu hình development tiện lợi có thể vô tình được đưa vào image production hoặc profile production kế thừa exposure quá rộng.

Kiểm soát:

- Dùng allowlist endpoint riêng cho production.
- Không để profile mặc định expose env, beans, mappings hoặc heapdump chỉ để debug.
- Review mọi override trong environment variable và deployment manifest.
- Đảm bảo test profile không được dùng nhầm trong production.
- Kiểm tra config server và command-line arguments.
- Gắn policy exposure với environment deployment, không chỉ với source profile.
- Có test cấu hình production trong CI hoặc deployment validation.

Không nên dùng profile name như bằng chứng môi trường. Một workload có thể được khởi chạy với profile sai hoặc nhận override từ biến môi trường. Cần xác minh runtime property và endpoint thực tế.

## 7. Cấu hình exposure theo nguyên tắc allowlist

Với HTTP, nên chỉ expose endpoint cần cho vận hành. Cấu hình minh họa:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
    jmx:
      exposure:
        exclude: "*"
  endpoint:
    health:
      show-details: when-authorized
      show-components: when-authorized
      roles: OPS
    shutdown:
      enabled: false
  server:
    port: 8081
    address: 127.0.0.1
~~~

Ví dụ này cần được điều chỉnh theo phiên bản Spring Boot, topology và monitoring architecture:

- Chỉ include health/info/prometheus nếu những endpoint đó thực sự cần.
- Exclude toàn bộ JMX exposure nếu tổ chức không sử dụng Actuator qua JMX; xác minh cú pháp property theo version.
- Giữ health detail ở mức chỉ caller được ủy quyền mới xem được.
- Tắt shutdown nếu không có use case.
- Port và address chỉ là ví dụ; bind loopback chỉ phù hợp khi consumer chạy cùng network namespace/host theo thiết kế.

Nếu Prometheus scraper chạy từ Pod khác, bind vào 127.0.0.1 trong Pod có thể khiến scraper không kết nối được. Khi cần listener trên interface Pod, phải kết hợp Service nội bộ, NetworkPolicy và authorization phù hợp. Không mở port management ra ingress public chỉ để giải quyết lỗi scrape.

### 7.1. Include và exclude

Allowlist bằng include giúp tránh endpoint mới tự động được công bố khi dependency hoặc version được nâng cấp. Tuy nhiên, cần kiểm tra semantics include/exclude và default của phiên bản cụ thể. Một cấu hình include rộng như "*" có thể expose endpoint hiện tại và endpoint được thêm sau này.

Không dùng exclude một vài endpoint nhạy cảm làm chiến lược duy nhất nếu phần còn lại vẫn mở rộng. Ưu tiên include đúng endpoint cần thiết rồi xác minh endpoint ngoài danh sách không thể truy cập.

### 7.2. Enabled và access

Nếu phiên bản hỗ trợ cấu hình endpoint enabled/access, có thể tắt endpoint không dùng hoặc giới hạn read-only. Cú pháp và phạm vi hỗ trợ thay đổi theo phiên bản Spring Boot; cần tham khảo tài liệu tương ứng và kiểm tra runtime behavior. Dù endpoint bị tắt, vẫn phải kiểm tra route, JMX MBean và các endpoint tương tự do ứng dụng tự xây dựng.

## 8. Authentication và authorization

Không nên coi management port riêng, internal network hoặc path khó đoán là cơ chế xác thực. Endpoint Actuator cần được bảo vệ bằng cơ chế authentication và authorization phù hợp với caller.

### 8.1. Authentication

Các lựa chọn có thể gồm:

- Spring Security với session hoặc HTTP Basic trong kênh quản trị được kiểm soát.
- OAuth 2.0/OIDC access token cho monitoring/operator.
- mTLS giữa monitoring agent và management endpoint.
- Service identity/workload identity trong môi trường cloud/Kubernetes.
- Reverse proxy/API gateway xác thực trước khi chuyển tiếp, kết hợp kiểm tra ở ứng dụng khi phù hợp.

Chọn cơ chế theo loại caller. Monitoring agent không nên dùng tài khoản cá nhân của operator; operator không nên chia sẻ một credential chung không truy vết được. Credential phải được lưu trong secret manager và có vòng đời/rotation.

### 8.2. Authorization theo endpoint

Không phải mọi caller cần cùng quyền:

| Caller | Quyền phù hợp |
|---|---|
| Public load balancer probe | Chỉ trạng thái health tổng quát nếu thực sự cần |
| Kubernetes liveness/readiness probe | Endpoint probe tối thiểu, không trả detail nhạy cảm |
| Prometheus scraper | Chỉ metrics endpoint, từ identity/network được phép |
| Support/operations | Health detail và endpoint chẩn đoán đã phê duyệt |
| Security administrator | Quản trị theo nhiệm vụ, có audit và step-up access |
| Application user thông thường | Không có quyền Actuator |

Một user có thể được phép xem health nhưng không được xem env, heapdump, mappings hoặc loggers. Dùng authorization theo endpoint và operation nếu framework/configuration hỗ trợ.

### 8.3. Ví dụ Spring Security

Ví dụ minh họa dùng Spring Boot Actuator EndpointRequest và Spring Security để giới hạn các endpoint quản trị. Cần tích hợp với filter chain hiện có và xác minh API theo phiên bản dependency:

~~~java
@Bean
@Order(1)
SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .anyRequest().hasRole("OPS")
        )
        .httpBasic(Customizer.withDefaults());

    return http.build();
}
~~~

Trong ví dụ, health được phép truy cập không cần role vì giả định chỉ trả trạng thái tổng quát; mọi endpoint Actuator còn lại yêu cầu role OPS. Với production, có thể dùng OAuth2 resource server, mTLS hoặc service identity thay cho Basic authentication. Nếu dùng HTTP Basic, chỉ sử dụng qua TLS và credential riêng.

Filter chain này không thay thế security chain cho ứng dụng. Cần bảo đảm các request không khớp management endpoint vẫn được xử lý bởi chain phù hợp, thứ tự chain đúng và không có một chain khác vô tình cho phép truy cập rộng. Nếu health details được bật, rule permitAll có thể làm lộ detail; phải kiểm tra response thực tế.

### 8.4. CSRF và thao tác thay đổi trạng thái

Một số endpoint quản trị có thể dùng HTTP method thay đổi trạng thái. Nếu dùng cookie/session authentication, cần giữ CSRF protection phù hợp cho request thay đổi trạng thái. Không tắt CSRF toàn cục chỉ để làm endpoint quản trị hoạt động. Với machine-to-machine token không dùng cookie, thiết kế CSRF có thể khác nhưng vẫn cần authentication, authorization và kiểm soát method.

## 9. Management port và network isolation

Spring Boot có thể dùng management port riêng qua cấu hình management.server.port. Port riêng giúp tách listener và định tuyến, nhưng không tự động tạo network boundary. Nếu container publish cả application port và management port ra host/LoadBalancer, endpoint vẫn có thể truy cập từ bên ngoài.

Kiểm soát:

- Chỉ bind vào interface cần thiết.
- Không publish management port ra public load balancer/ingress.
- Dùng internal Service hoặc private endpoint cho monitoring.
- Chặn traffic từ namespace, subnet hoặc security group không cần thiết.
- Áp dụng NetworkPolicy/firewall và kiểm tra cả egress/return route.
- Tách management listener khỏi public application ingress.
- Dùng TLS/mTLS khi traffic rời host hoặc network namespace tin cậy.
- Theo dõi port mapping ở container runtime và cloud load balancer.

### 9.1. Reverse proxy và ingress

Reverse proxy có thể vô tình chuyển tiếp mọi path đến backend, bao gồm /actuator. Một rule chỉ chặn path mặc định có thể thất bại khi base path được đổi hoặc có alias.

Review:

- Proxy route có forward management path không?
- Có path rewrite hoặc prefix normalization không?
- Có route wildcard đưa mọi URL đến service không?
- Có thể truy cập management port trực tiếp bỏ qua proxy không?
- Có header do proxy thêm bị ứng dụng tin cậy sai không?
- Có đường truy cập từ internal ingress hoặc debug port khác không?

Nếu dùng proxy làm lớp authentication, phải bảo đảm backend không thể bị truy cập trực tiếp từ network không tin cậy và không tin header identity do client tự gửi. Ưu tiên xác thực tại ứng dụng hoặc một trust boundary được kiểm soát chặt.

### 9.2. Kubernetes

Trong Kubernetes, cần kiểm tra:

- Container port và Service port có expose management listener không.
- Ingress/Gateway route có trỏ đến management Service không.
- Service có type LoadBalancer hoặc NodePort ngoài dự kiến không.
- NetworkPolicy có giới hạn scraper/operator namespace không.
- Pod có dùng chung listener/port với public application không.
- Sidecar/service mesh có route management endpoint ra ngoài không.
- Liveness/readiness probe gọi endpoint nào và có cần authentication không.
- Debug/port-forward quyền RBAC của ai.

Không giả định ClusterIP đồng nghĩa chỉ có monitoring truy cập được. Nhiều workload trong cluster có thể kết nối đến ClusterIP nếu NetworkPolicy hoặc service mesh authorization không giới hạn.

## 10. Health group, liveness và readiness

Health endpoint thường được dùng bởi orchestrator để quyết định restart hoặc gửi traffic đến Pod/instance. Liveness và readiness có mục đích khác nhau:

- **Liveness:** ứng dụng có còn hoạt động đủ để không cần restart hay không.
- **Readiness:** ứng dụng có sẵn sàng nhận traffic hay không.
- **Startup:** ứng dụng đã hoàn tất khởi động hay chưa, nếu probe này được cấu hình.

Không nên đưa mọi external dependency vào liveness check nếu lỗi dependency sẽ khiến orchestrator restart hàng loạt instance. Điều đó có thể biến sự cố database hoặc broker thành restart storm.

Thiết kế:

- Dùng health group phù hợp với probe và consumer.
- Không trả chi tiết dependency cho public client.
- Chỉ đưa dependency vào readiness khi nghiệp vụ yêu cầu.
- Tránh gọi health check quá thường xuyên hoặc thực hiện truy vấn nặng.
- Giới hạn timeout và xử lý lỗi dependency.
- Tách endpoint probe nội bộ khỏi endpoint health dành cho operator nếu cần.
- Xác minh health status không tiết lộ hostname, credential hoặc connection string.

## 11. Metrics và Prometheus exposure

Metrics giúp quan sát latency, throughput, error rate, JVM, connection pool và business operation. Prometheus endpoint thường trả về nhiều metric và label, do đó có thể tiết lộ thông tin hệ thống hoặc tạo rủi ro tài nguyên.

### 11.1. Dữ liệu trong metrics

Metrics có thể chứa:

- Service name, application name, environment và instance ID.
- Tên queue, database pool, cache hoặc dependency.
- HTTP route và status code.
- Tenant/customer identifier nếu instrumentation sai.
- Feature name, region hoặc deployment version.
- Thông tin về lỗi, retry và downstream dependency.

Không đưa email, user ID, token, session ID, request ID hoặc dữ liệu cá nhân vào metric label. Label cardinality cao có thể làm tăng memory, storage và query cost; label chứa định danh có thể gây lộ dữ liệu.

### 11.2. Bảo vệ scrape endpoint

- Chỉ cho phép Prometheus/monitoring identity được phê duyệt.
- Giới hạn route ở network nội bộ và port management.
- Dùng mTLS hoặc token nếu threat model yêu cầu.
- Không expose /actuator/prometheus qua public ingress.
- Kiểm tra metric names và labels trước khi đưa vào production.
- Áp dụng scrape interval và timeout phù hợp.
- Theo dõi request rate và response size.
- Không dùng metrics endpoint như API dữ liệu cho người dùng cuối.

Prometheus scrape thường xuyên không có nghĩa endpoint phải public. Nếu monitoring agent nằm trong cluster hoặc network riêng, chỉ cấp quyền cho đúng nguồn scrape.

## 12. Thông tin nhạy cảm trong info, mappings và diagnostic endpoint

Endpoint info có thể chứa build metadata, commit ID, version hoặc custom property. Mappings và beans có thể tiết lộ cấu trúc ứng dụng. Conditions có thể cho thấy dependency và feature được kích hoạt. Những thông tin này có thể giúp attacker xác định framework, route, thư viện và điểm yếu cần tập trung.

Kiểm soát:

- Chỉ công bố thông tin build đã được duyệt.
- Không đưa hostname nội bộ, repository URL riêng, branch name nhạy cảm hoặc environment secret vào info.
- Giới hạn mappings, beans và conditions cho operator.
- Redact request path/parameter nhạy cảm trong httpexchanges.
- Không lưu header Authorization, Cookie hoặc body nhạy cảm vào exchange recorder.
- Dùng retention ngắn và access policy cho diagnostic data.
- Xem response endpoint là dữ liệu vận hành nội bộ, không phải nội dung public mặc định.

## 13. Rate limiting, resource exhaustion và abuse

Một số endpoint có thể tạo response lớn hoặc thực hiện thao tác tốn tài nguyên. Heapdump, threaddump, metrics, mappings và các endpoint truy vấn trạng thái có thể gây tải nếu bị gọi lặp hoặc đồng thời.

Biện pháp:

- Giới hạn network source và identity.
- Áp dụng rate limit ở gateway/proxy khi phù hợp.
- Giới hạn response size và timeout.
- Không cho public caller tạo heapdump hoặc thread dump.
- Theo dõi số lần gọi và thời gian xử lý endpoint.
- Dùng quyền riêng cho thao tác chẩn đoán nặng.
- Kiểm tra tác động lên CPU, heap, disk và log volume.
- Có quy trình operator khi cần tạo dump trong incident.

Rate limit không thay thế authorization. Một caller có quyền hợp lệ vẫn có thể lạm dụng endpoint nếu role quá rộng hoặc không có giới hạn vận hành.

## 14. Audit và giám sát Actuator

Cần ghi nhận request đến management endpoint và thay đổi cấu hình có thể làm thay đổi exposure. Log nên đủ để truy vết principal, endpoint, method, response status và nguồn truy cập nhưng không lưu response nhạy cảm.

### 14.1. Sự kiện cần theo dõi

- Request đến endpoint Actuator theo ID, method, status và caller identity.
- Authentication failure và authorization denied.
- Truy cập endpoint env, configprops, beans, mappings, heapdump, threaddump hoặc shutdown.
- Thay đổi log level qua loggers.
- Thay đổi management port, address, base path và exposure property.
- Thay đổi Spring Security filter chain hoặc role mapping.
- Thay đổi ingress, Service, load balancer, firewall hoặc NetworkPolicy.
- JMX remote enablement, port và authentication configuration.
- Thay đổi health detail/component policy.
- Thay đổi Prometheus scrape target hoặc monitoring identity.
- Tạo heapdump hoặc diagnostic file và thao tác download/xóa.

### 14.2. Bảo vệ log

- Không log secret, authorization header, cookie hoặc heapdump content.
- Redact query parameter và request data nếu có thể chứa token.
- Gửi audit quan trọng đến nơi lưu trữ độc lập.
- Giới hạn quyền xóa/sửa log.
- Đồng bộ thời gian và lưu request ID, application instance, principal và endpoint.
- Đặt retention theo dữ liệu và yêu cầu điều tra.
- Theo dõi việc tắt audit hoặc thay đổi log destination.

### 14.3. Tín hiệu bất thường

- Endpoint nhạy cảm bị truy cập từ public IP hoặc namespace không dự kiến.
- Nhiều request env/configprops/mappings từ một principal.
- Heapdump/threaddump được tạo ngoài incident window.
- Log level bị nâng lên DEBUG/TRACE trên package nhạy cảm.
- Shutdown endpoint được gọi hoặc có request method không bình thường.
- Prometheus scrape đến từ nguồn mới hoặc request rate tăng đột biến.
- 401/403 tăng trên management path.
- Management port xuất hiện trong load balancer hoặc ingress mới.
- JMX remote được bật ngoài change window.
- Health detail đột ngột được công bố rộng.

Kết hợp application log, Spring Security event, proxy/load balancer log, Kubernetes audit, cloud network log và configuration change history. Không dựa riêng vào access log của ứng dụng nếu proxy hoặc network path có thể bị bỏ qua.

## 15. Incident response khi Actuator bị expose

Nếu phát hiện endpoint quản trị công khai ngoài chủ đích, cần đánh giá endpoint nào có thể truy cập, trong thời gian nào và dữ liệu nào đã được trả về.

Quy trình tham khảo:

1. Xác định application, version, environment, management port/path và endpoint bị expose.
2. Xác minh đường truy cập qua ingress, load balancer, Service, JMX hoặc port mapping.
3. Cô lập đường truy cập không được phép bằng network rule/proxy policy theo quy trình thay đổi khẩn cấp.
4. Thu thập access log, authentication event, configuration snapshot và network evidence.
5. Xác định endpoint đã được gọi, principal/source, response size và thời điểm.
6. Nếu có khả năng env/configprops/heapdump làm lộ credential, rotate/revoke credential liên quan.
7. Kiểm tra loggers, shutdown và các thao tác thay đổi trạng thái.
8. Kiểm tra artifact/heapdump/diagnostic file có được tải xuống hoặc lưu ở nơi không an toàn không.
9. Sửa allowlist, authentication/authorization, management network và data minimization.
10. Xác minh lại bằng request được phép và không được phép từ các network zone khác nhau.
11. Cập nhật inventory, incident record và review các service dùng chung template/config.

Chỉ đổi management path hoặc port không xử lý được credential đã lộ. Nếu secret hoặc token có thể xuất hiện trong response, cần đánh giá và thu hồi chúng theo quy trình incident.

## 16. Ví dụ: Prometheus scrape và operator access

Một ứng dụng Spring Boot chạy trong Kubernetes. Nhóm vận hành muốn Prometheus scrape metrics, còn operator cần xem health detail khi xử lý sự cố. Ban đầu, toàn bộ Actuator endpoint được expose bằng wildcard, management port được đưa vào một Service dùng chung và Ingress có wildcard path chuyển tiếp đến Pod.

Review phát hiện:

- Env, configprops, mappings và heapdump có thể truy cập từ ingress.
- Health detail tiết lộ database và broker.
- Prometheus endpoint có label chứa tenant identifier.
- Loggers có thể thay đổi mức log mà không có role riêng.
- Service account của monitoring có quyền rộng hơn nhu cầu scrape.

Thiết kế cải thiện:

1. Chỉ include health, info và prometheus qua HTTP; tắt hoặc loại bỏ endpoint không cần.
2. Tắt JMX exposure nếu không có nhu cầu và kiểm tra JVM remote JMX riêng.
3. Tách management Service nội bộ khỏi public Ingress.
4. NetworkPolicy chỉ cho phép monitoring namespace truy cập metrics và probe cần thiết.
5. Prometheus dùng identity có quyền scrape; operator dùng authentication riêng.
6. Health probe chỉ trả trạng thái tối thiểu; detail yêu cầu role OPS.
7. Loại tenant/user identifier khỏi metric labels và kiểm tra cardinality.
8. Tắt shutdown; hạn chế loggers và ghi audit khi thay đổi log level.
9. Không expose env/configprops/heapdump/mappings cho caller thông thường.
10. Alert khi management route hoặc port xuất hiện trong ingress/load balancer.

Thiết kế mới giữ được khả năng giám sát nhưng giới hạn endpoint theo consumer và trust boundary. Monitoring không cần quyền quản trị; operator không cần được phép tải heapdump thường xuyên; public user không cần nhìn thấy management interface.

## 17. Baseline bảo mật cho Actuator exposure

| Miền | Baseline khuyến nghị |
|---|---|
| Inventory | Ghi endpoint ID, version, exposure, owner, consumer và management path |
| Exposure | Allowlist endpoint cần thiết; tránh wildcard trong production |
| Enabled/access | Tắt endpoint không dùng; giới hạn read-only nếu phiên bản hỗ trợ |
| HTTP | Management listener/port không đi qua public ingress |
| JMX | Tắt nếu không cần; remote JMX có authentication, TLS và network restriction |
| Authentication | Mọi endpoint quản trị có identity rõ ràng |
| Authorization | Quyền theo endpoint/operation và role; tách probe, scraper, operator |
| Health | Chỉ trả trạng thái tối thiểu cho probe/public; detail chỉ cho caller được phép |
| Env/configprops | Không expose rộng; không phụ thuộc hoàn toàn vào sanitize mặc định |
| Diagnostic | Heapdump/threaddump chỉ qua quy trình đặc quyền và storage bảo vệ |
| Write operation | Tắt shutdown nếu không cần; giới hạn loggers/cache mutation |
| Metrics | Scrape nội bộ, không chứa PII/secret trong label, kiểm soát cardinality |
| Network | Firewall/NetworkPolicy, private Service, proxy route và port mapping được review |
| Logging | Audit request và admin action, redaction, retention và log sink độc lập |
| Configuration | Review profile, env override, config server và runtime property |
| Incident | Có khả năng cô lập route, rotate credential và xác minh exposure |
| Lifecycle | Review lại khi nâng Spring Boot, thêm endpoint hoặc thay ingress/monitoring |

Ngoại lệ cần owner, lý do, endpoint cụ thể, network scope, thời hạn và biện pháp bù trừ. Không dùng management path bí mật hoặc IP allowlist làm kiểm soát duy nhất.

## 18. Quy trình review Actuator exposure có kiểm soát

Một đợt review nên đi từ endpoint đến network và caller:

1. **Chốt phạm vi:** service, Spring Boot version, environment, cluster/account, domain và management port.
2. **Lập endpoint inventory:** enabled, access, HTTP/JMX exposure, path và operation.
3. **Thu thập runtime config:** profile, environment override, config server, JVM argument và deployment manifest.
4. **Vẽ data flow:** client, proxy, ingress, Service, listener, Spring Security và endpoint.
5. **Phân loại consumer:** health probe, Prometheus, operator, support tool và application user.
6. **Kiểm tra authentication:** token, mTLS, Basic/session, service identity và secret lifecycle.
7. **Kiểm tra authorization:** endpoint/operation, role mapping, filter chain order và CSRF.
8. **Kiểm tra network:** port mapping, route, ingress, JMX, NetworkPolicy, firewall và direct backend access.
9. **Kiểm tra response:** health detail, info, metrics labels, env/configprops, mappings và diagnostic output.
10. **Kiểm tra thao tác ghi:** loggers, shutdown, cache và các endpoint có side effect.
11. **Kiểm tra audit:** request, denied access, admin change, dump creation và configuration change.
12. **Mô hình hóa attack path:** external/internal caller → route/port → Actuator endpoint → data/operation.
13. **Khắc phục:** allowlist, authz, network isolation, redaction và endpoint disablement.
14. **Xác minh lại:** thử caller được phép/không được phép từ từng network zone và kiểm tra endpoint ngoài allowlist bị chặn.

Chỉ thực hiện kiểm thử trên ứng dụng và môi trường thuộc phạm vi được phép. Không tạo heapdump lớn, gọi shutdown hoặc thay log level trên production chỉ để chứng minh rủi ro. Dùng staging/test instance, endpoint test và identity riêng.

## 19. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Public caller truy cập env/configprops | Bị từ chối hoặc endpoint không được expose |
| Public caller truy cập heapdump/threaddump | Bị từ chối |
| Caller không có role OPS truy cập mappings/beans | Bị từ chối |
| Monitoring identity gọi prometheus | Được phép trong network/scope đã duyệt |
| Workload không thuộc monitoring namespace gọi prometheus | Bị chặn theo policy |
| Health probe gọi liveness/readiness | Chỉ nhận trạng thái tối thiểu cần thiết |
| Caller không được phép yêu cầu health detail | Không thấy component/detail |
| HTTP management port được publish ra public ingress | Phát hiện và ngăn chặn |
| JMX remote không được phê duyệt | Không có đường truy cập remote |
| Endpoint mới được thêm sau upgrade | Không tự động trở thành public ngoài allowlist |
| Env custom key chứa token giả lập | Response không tiết lộ giá trị; endpoint được bảo vệ |
| Metrics label chứa user/tenant identifier | Bị loại bỏ hoặc thay bằng nhãn không định danh |
| Caller thử thay log level | Chỉ operator được ủy quyền mới thực hiện được |
| Shutdown endpoint được gọi | Endpoint disabled hoặc caller không đủ quyền |
| CSRF/session request đến endpoint thay đổi trạng thái | Được bảo vệ theo cơ chế phù hợp |
| Management route bị thêm vào ingress | Có alert/change review |
| Security filter chain thay đổi | Test xác nhận management path vẫn yêu cầu quyền |
| Access log có request heapdump hoặc env | Có audit và response metadata được bảo vệ |
| Spring Boot được nâng cấp | Endpoint/exposure/default được review lại |

Lưu service ID, Spring Boot version, endpoint ID, test identity, source network, HTTP status, request ID và thời điểm. Không lưu heapdump, secret, token hoặc response nhạy cảm vào báo cáo.

## 20. Sai lầm thường gặp

- **Expose mọi endpoint bằng wildcard:** endpoint mới hoặc nhạy cảm có thể được công bố ngoài dự kiến.
- **Chỉ tắt HTTP mà quên JMX:** MBean vẫn có thể tạo đường truy cập khác.
- **Coi management port riêng là private:** container, Service hoặc LoadBalancer vẫn có thể publish port đó.
- **Dùng path khó đoán làm bảo mật:** đổi base path không thay authentication/authorization.
- **Chỉ dựa vào IP allowlist:** workload nội bộ bị compromise vẫn có thể gọi endpoint.
- **Coi health là vô hại:** detail có thể tiết lộ dependency và trạng thái hạ tầng.
- **Tin sanitize mặc định của env/configprops:** custom property có thể không được nhận diện là nhạy cảm.
- **Expose heapdump cho support:** dump có thể chứa token, session và dữ liệu người dùng.
- **Cho phép loggers thay đổi rộng:** DEBUG/TRACE có thể làm lộ dữ liệu và tăng tải.
- **Bật shutdown nhưng không có authorization riêng:** caller có thể gây gián đoạn dịch vụ.
- **Dùng chung một credential cho scraper và operator:** quyền khó giới hạn và khó truy vết.
- **Cho Prometheus scrape từ mạng rộng:** metrics có thể tiết lộ cấu trúc và hoạt động nội bộ.
- **Đưa PII vào metric labels:** tăng cardinality và tạo kênh lộ dữ liệu.
- **Chỉ kiểm tra source config:** bỏ sót runtime override, config server, ingress và port mapping.
- **Không review sau framework upgrade:** endpoint hoặc behavior có thể thay đổi theo phiên bản.

## 21. Tự kiểm tra

1. Actuator là gì và vì sao nó mở rộng configuration attack surface?
2. Enabled, access, exposure và network reachability khác nhau như thế nào?
3. HTTP exposure và JMX exposure tạo ra những đường truy cập nào?
4. Vì sao health endpoint có thể tiết lộ topology và trạng thái dependency?
5. Env/configprops, mappings và beans có thể hỗ trợ reconnaissance ra sao?
6. Heapdump và threaddump có thể chứa dữ liệu nhạy cảm nào?
7. Vì sao management port riêng hoặc path bí mật không thay thế authentication/authorization?
8. Prometheus endpoint cần giới hạn network và metric labels như thế nào?
9. Vì sao nên tách quyền health probe, metrics scraper và operator?
10. Khi dùng Spring Security, cần xác minh filter chain order, authorization và CSRF ra sao?
11. Khi phát hiện Actuator bị expose, vì sao cần kiểm tra credential đã lộ và các route JMX/proxy?
12. Inventory cần nối endpoint, identity, network route, response data và audit evidence như thế nào?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê Actuator endpoint theo giao thức và môi trường, phân biệt exposure với authorization, giới hạn network/caller, giảm dữ liệu trả về và phát hiện thay đổi quản trị. Actuator an toàn vẫn hỗ trợ vận hành hiệu quả nhưng chỉ công bố đúng endpoint, cho đúng identity, qua đúng đường mạng và với lượng thông tin cần thiết.
