# Disable debug interface

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện các debug interface và diagnostic endpoint trong ứng dụng, framework, runtime, container và hạ tầng; đánh giá thông tin hoặc quyền mà chúng có thể để lộ; phân biệt chức năng quan sát vận hành cần thiết với giao diện debug có khả năng thay đổi trạng thái; thiết kế cấu hình production để tắt hoặc giới hạn các giao diện nguy hiểm; đồng thời kiểm tra network exposure, authentication, authorization, secret handling và drift sau deployment. Bạn cũng sẽ biết cách xử lý khi phát hiện debug interface bị public, bảo toàn evidence và xác minh rằng remediation đã đóng đúng entry point.

## 1. Debug interface là gì?

**Debug interface** là endpoint, cổng mạng, console hoặc chức năng hỗ trợ phát triển và chẩn đoán nội bộ. Nó có thể cho phép xem trạng thái process, stack trace, biến môi trường, cấu hình, thread, heap, request, database connection, job queue hoặc thậm chí thực thi lệnh và thay đổi trạng thái ứng dụng.

Ví dụ:

- Framework debug toolbar hoặc interactive debugger.
- Remote debugger, REPL, shell hoặc console.
- Profiler, heap dump, thread dump và runtime diagnostics.
- Endpoint hiển thị environment/configuration hoặc PHP info.
- Java management/JMX, application server console.
- Go `pprof`, expvar hoặc profiling endpoint.
- ASP.NET diagnostics, developer exception page hoặc development middleware.
- Spring Boot Actuator hoặc endpoint quản trị tương tự.
- Node.js inspector/debug port.
- Kubernetes dashboard, admin console hoặc debug pod/service.
- Web server status page, database admin UI hoặc cache console.
- GraphQL playground, API explorer hoặc framework-generated debug route.

Không phải mọi endpoint có chữ `debug`, `health` hoặc `metrics` đều có cùng mức rủi ro. Một health endpoint tối giản chỉ trả trạng thái sẵn sàng khác với profiler có thể đọc heap hoặc console có thể thực thi lệnh. Cần đánh giá chức năng thực tế, dữ liệu trả về, quyền và exposure.

## 2. Vì sao debug interface làm tăng attack surface?

Giao diện debug thường được thiết kế để cung cấp nhiều thông tin và quyền hơn API nghiệp vụ thông thường. Nếu vô tình bật trong production hoặc mở ra ngoài phạm vi quản trị, nó có thể tạo một đường truy cập trực tiếp đến tài sản quan trọng.

Rủi ro gồm:

- **Information disclosure:** stack trace, source path, package version, hostname, environment variable, internal URL, database name hoặc tenant metadata.
- **Credential exposure:** API key, token, connection string, secret, certificate path hoặc configuration có thông tin xác thực.
- **Remote execution:** REPL, shell, expression evaluator, script console hoặc debugger có thể thực thi code.
- **Memory/data exposure:** heap dump, thread dump, request snapshot hoặc profiler có thể chứa PII, session token và dữ liệu khách hàng.
- **State manipulation:** admin console có thể thay đổi feature flag, job, cache, session, user hoặc cấu hình runtime.
- **Privilege escalation:** diagnostic interface chạy bằng process identity hoặc admin role có quyền rộng.
- **Denial of service:** profiler, heap dump hoặc diagnostic operation có thể tiêu thụ CPU, memory và I/O.
- **Lateral movement:** thông tin nội bộ hoặc credential lộ từ debug endpoint có thể giúp tiếp cận service, database hoặc cloud control plane.

Một debug interface có thể không được liên kết trong UI nhưng vẫn reachable qua route, port hoặc management listener. Ẩn nút hoặc menu không đóng entry point ở server.

## 3. Debug interface và diagnostic interface

Mục tiêu là loại bỏ giao diện debug không cần trong production, đồng thời duy trì telemetry và health signal cần thiết cho vận hành.

| Loại | Ví dụ | Hướng xử lý điển hình |
|---|---|---|
| Interactive debug | REPL, remote debugger, shell console | Tắt trong production; chỉ mở trong lab có kiểm soát |
| Runtime management | JMX, application admin console | Tắt hoặc cô lập management network, auth mạnh và quyền hẹp |
| Profiler/diagnostics | pprof, heap dump, thread dump | Tắt public listener; truy cập tạm thời qua privileged workflow |
| Developer UI | debug toolbar, playground, hot reload | Không build/enable trong production |
| Error diagnostics | developer exception page, verbose stack trace | Trả lỗi an toàn cho client; chi tiết ở log nội bộ |
| Health endpoint | liveness/readiness | Giữ thông tin tối thiểu, không tiết lộ dependency/secret |
| Metrics endpoint | Prometheus metrics, expvar | Private scrape path, auth/network restriction và metric hygiene |
| Admin interface | dashboard, config console | Tách control plane, MFA, least privilege và audit |

Observability không đồng nghĩa debug. Metrics, logs và traces có thể được duy trì qua hệ thống chuyên dụng với quyền truy cập và dữ liệu được kiểm soát. Không tắt toàn bộ logging/monitoring chỉ để loại bỏ debug endpoint.

## 4. Inventory debug interface

Lập inventory theo application, runtime, framework, container và infrastructure.

| Nhóm | Ví dụ cần tìm | Thuộc tính cần ghi |
|---|---|---|
| Application route | `/debug`, `/admin/console`, playground | Method/path, auth, data/action, owner |
| Runtime port | Inspector, JMX, debugger, profiling port | Bind address, port, source range, process |
| Framework middleware | Debug toolbar, exception page, dev server | Build profile, environment flag, activation rule |
| Diagnostics endpoint | Heap/thread dump, pprof, actuator | Read/write/execute capability, output sensitivity |
| Infrastructure console | Kubernetes/cloud/database dashboard | Identity, role, network path, audit |
| Container tooling | Shell, exec, debug sidecar, privileged pod | RBAC, namespace, image, host access |
| Web server | Status page, server-info, directory listing | Listener, module, access policy |
| Third-party agent | APM/profiler/remote support agent | Vendor endpoint, token, remote control capability |

Nguồn khám phá:

- Application route registry, source code và framework configuration.
- Build profile, environment variable, feature flag và startup argument.
- Container image, entrypoint, port mapping và deployment manifest.
- Load balancer, ingress, service mesh, firewall và security group.
- Kubernetes Service, Ingress, NetworkPolicy, RBAC và exec permission.
- Cloud management console, bastion và remote access configuration.
- Runtime listener/port inventory và approved configuration scan.
- Access log, network flow log, APM agent và CMDB.

Ghi cả interface chỉ bind localhost. Nó có thể trở nên reachable qua port forwarding, sidecar, reverse proxy, container port mapping hoặc compromised local workload.

## 5. Đánh giá khả năng và mức độ nhạy cảm

Không đánh giá chỉ theo tên endpoint. Xác định interface có thể làm gì.

Các mức capability tham khảo:

- **Read-only low sensitivity:** liveness status hoặc version đã được phê duyệt.
- **Read sensitive state:** environment, config, heap, thread, request hoặc session metadata.
- **Read secrets/data:** token, credential, PII, query result hoặc memory content.
- **Modify state:** feature flag, config, cache, session, user, job hoặc database state.
- **Execute:** shell, REPL, expression engine, debugger evaluation hoặc code injection capability.
- **Control plane:** deploy, restart, scale, change IAM, manage cluster hoặc infrastructure.

Với mỗi interface, ghi:

- Principal cần thiết và authentication method.
- Authorization role/permission.
- Process/service identity khi endpoint thực thi.
- Data/classification có thể trả về.
- Side effect có thể thực hiện.
- Network exposure và trust boundary.
- Có audit, approval, rate limit và expiry không?
- Có thể bật/tắt runtime hoặc chỉ khi build không?

## 6. Exposure và đường truy cập

Debug interface có thể được expose qua nhiều đường:

- Public IP/load balancer hoặc Internet-facing ingress.
- Internal service/ClusterIP có thể được gọi từ workload khác.
- VPN, bastion hoặc management network.
- Port-forward, SSH tunnel hoặc remote support tool.
- Reverse proxy route hoặc gateway path.
- Container host port, node port hoặc sidecar.
- Cloud management endpoint hoặc vendor agent.

Đánh giá:

- Listener bind trên `0.0.0.0`, địa chỉ cụ thể hay loopback?
- Port có được publish ra host/node/load balancer không?
- Firewall/security group có giới hạn source không?
- Ingress/gateway có route tới endpoint không?
- Backend có thể được gọi trực tiếp để bypass gateway không?
- Có authentication ở endpoint hay chỉ dựa vào network location?
- Workload khác có thể truy cập do network policy quá rộng không?
- VPN/management account có MFA và device posture không?

Không xem “private subnet” là kiểm soát duy nhất. Workload nội bộ có thể bị compromise, VPN account có thể bị chiếm và misconfigured route có thể mở đường đến management listener.

## 7. Tắt debug ở build và runtime

Ưu tiên không đưa debug code/interface vào production artifact nếu không cần.

Biện pháp:

- Dùng production build profile và loại dev middleware/plugin.
- Không bật debug mode hoặc developer exception page trong production.
- Không build hot reload, source explorer hoặc interactive playground vào production image.
- Không mở debugger/profiler port trong container hoặc host production.
- Bỏ package/tooling chỉ cần cho phát triển khỏi runtime image.
- Dùng startup validation để từ chối cấu hình debug không hợp lệ ở production.
- Giới hạn environment variable/feature flag có thể bật debug.
- Đảm bảo default production profile là debug disabled.
- Kiểm tra Helm chart, Terraform, deployment template và overlay environment.

### 7.1. Environment flag và configuration drift

Một biến như `DEBUG=true`, `DEVELOPMENT_MODE=1` hoặc `ENABLE_CONSOLE=true` có thể bị bật nhầm do config copy từ staging. Cần có schema/validation cho environment-specific setting, policy gate và alert khi giá trị không phù hợp với production.

Không dựa vào một flag ở frontend. Server process và listener cần được cấu hình tắt hoặc không được tạo.

### 7.2. Feature flag

Nếu debug capability phải tồn tại trong artifact, feature flag cần mặc định off, chỉ identity được phép mới có thể bật và mọi lần thay đổi phải audit. Với capability có thể thực thi code hoặc đọc secret, tắt ở build/runtime là lựa chọn an toàn hơn flag có thể bị thay đổi từ xa.

## 8. Network binding và segmentation

Nếu một diagnostic interface thực sự cần trong production, giới hạn đường truy cập ở network layer.

- Bind listener vào loopback hoặc management interface riêng khi phù hợp.
- Không publish debug port qua public load balancer.
- Dùng management subnet/bastion riêng.
- Áp dụng firewall/security group allowlist cho source cụ thể.
- Dùng Kubernetes NetworkPolicy hoặc service mesh authorization.
- Chặn egress và lateral access không cần thiết từ debug host.
- Tách debug endpoint khỏi public application listener.
- Không để reverse proxy expose route chỉ vì upstream port nội bộ.

Network segmentation là lớp bổ sung. Endpoint vẫn cần authentication và authorization khi có dữ liệu hoặc thao tác nhạy cảm.

## 9. Authentication và authorization

Nếu diagnostic interface cần được truy cập, yêu cầu identity mạnh và quyền riêng.

Nguyên tắc:

- SSO/MFA hoặc workload identity theo loại interface.
- Không dùng default password, shared admin account hoặc anonymous access.
- Role riêng cho view metrics, read diagnostics, dump memory và execute/debug.
- Just-in-time access có ticket/reason, approver và expiry.
- Giới hạn theo service, environment, host và tenant.
- Re-authenticate/step-up trước thao tác có side effect hoặc truy cập secret.
- Tách quyền support/operator khỏi application user role.
- Revoke session/token khi hết thời hạn hoặc có incident.

Không dùng một role `admin` rộng cho mọi diagnostic task. Một operator chỉ cần xem health status không nên có quyền heap dump, shell hoặc thay đổi runtime config.

## 10. Debug output và thông tin nhạy cảm

Debug output thường tiết lộ chi tiết không cần cho caller.

Ví dụ:

- Stack trace và source file path.
- Framework/runtime version và package name.
- SQL query, schema, database host và connection detail.
- Environment variable, secret reference hoặc token.
- Internal hostname, IP, service name và network topology.
- User ID, tenant ID, session metadata và request header.
- Heap/thread dump chứa object và dữ liệu nhạy cảm.
- Config file, feature flag và deployment detail.

Kiểm soát:

- Client nhận error message chung và correlation ID.
- Chi tiết kỹ thuật được ghi vào log nội bộ có access control.
- Redact token, password, cookie, key và PII.
- Không trả environment/config đầy đủ qua endpoint.
- Heap/thread dump được coi là dữ liệu nhạy cảm, mã hóa và giới hạn retention.
- Metrics label không chứa raw user ID, email, token hoặc tenant secret.
- Không expose directory listing, source map hoặc source file ngoài ý muốn.

## 11. Các debug interface thường gặp

### 11.1. Interactive debugger và REPL

Debugger/REPL có thể đánh giá expression, xem biến, gọi method hoặc điều khiển process. Nếu reachable từ attacker, impact có thể tương đương quyền thực thi trong process.

Tắt trong production. Nếu cần remote debugging cho incident, dùng workflow tạm thời, approval, network isolation, MFA, session recording và tự động đóng sau thời hạn.

### 11.2. Profiler và heap dump

Profiler có thể làm lộ dữ liệu trong memory và gây tải đáng kể. Heap dump có thể chứa token, password, PII và request payload. Không expose endpoint dump public; giới hạn operator, storage location, encryption, retention và secure deletion.

### 11.3. Runtime management như JMX

Management interface có thể cung cấp thông tin thread, memory, class loading và có thể hỗ trợ thao tác quản trị tùy cấu hình. Không mở management port ra Internet; dùng auth, TLS, network isolation và role hẹp. Tắt remote management nếu không cần.

### 11.4. pprof và profiling endpoint

Endpoint profiling có thể tiết lộ function, path và runtime behavior; một số operation có thể tạo tải cao. Chỉ cho phép trên management path có kiểm soát, giới hạn method/operation và không dùng public listener.

### 11.5. Actuator/diagnostic endpoints

Framework actuator có thể cung cấp health, metrics, env, config, mappings, heap dump, loggers hoặc shutdown tùy module/config. Chỉ expose endpoint thật sự cần, tách public health với management endpoint, áp dụng authentication/authorization và loại bỏ endpoint nhạy cảm.

### 11.6. Developer exception page và debug toolbar

Developer exception page có thể hiển thị stack trace, request data, cookie hoặc source context. Tắt trong production và xác minh bằng test lỗi có kiểm soát. Debug toolbar không nên được mount vào production route.

### 11.7. API playground và introspection

API explorer, GraphQL playground và schema introspection có thể tiết lộ API structure, mutation và object model. Chỉ bật trong môi trường cần thiết hoặc giới hạn cho developer/operator được xác thực. Introspection không nhất thiết phải tắt mọi nơi; đánh giá dữ liệu schema, exposure và authorization.

### 11.8. Web server status và runtime info

Status/info page có thể lộ active request, backend, worker, version hoặc internal route. Giới hạn listener và output; không dùng endpoint status như public diagnostics nếu nó tiết lộ topology.

## 12. Health và metrics an toàn

Ứng dụng production vẫn cần health check và metrics để vận hành.

Health endpoint nên trả trạng thái tối thiểu như `healthy`, `ready` hoặc reason code không nhạy cảm. Không trả connection string, internal hostname, secret, full dependency topology hoặc database query detail.

Metrics endpoint nên:

- Chỉ accessible từ scraper/collector được xác thực hoặc network path được giới hạn.
- Không chứa label cardinality cao hoặc dữ liệu cá nhân.
- Không expose raw exception, query text hoặc secret.
- Có rate limit/timeout phù hợp.
- Tách metrics management khỏi public route.
- Audit thay đổi cấu hình scrape/authorization khi cần.

Không tắt health/metrics chỉ vì chúng nằm cùng framework với actuator/debug. Chọn endpoint tối thiểu và bảo vệ riêng.

## 13. Debug interface trong container và Kubernetes

Container có thể vô tình expose debug port qua `EXPOSE`, port mapping, Service, Ingress hoặc hostNetwork. Kubernetes cũng có đường quản trị như `exec`, ephemeral container, dashboard và API server.

Kiểm tra:

- Image production có chứa shell, debugger, compiler hoặc dev server không?
- Container command có bật debug mode hoặc inspector không?
- Port mapping/Service/Ingress có expose debug listener không?
- Pod có `hostNetwork`, privileged mode hoặc hostPath không cần thiết không?
- Ai có quyền `pods/exec`, `pods/attach`, `pods/ephemeralcontainers` hoặc port-forward?
- RBAC có giới hạn namespace và resource không?
- Debug sidecar có quyền đọc volume/secret của application không?
- NetworkPolicy có chặn truy cập từ workload khác không?
- Audit log có ghi thao tác exec/port-forward không?

Không coi việc debug port không có Ingress là đủ. Một user có quyền port-forward hoặc pod exec có thể tiếp cận interface trực tiếp.

## 14. Cloud và management plane

Cloud console, serial console, instance connect, function debugger và remote support interface có thể cung cấp quyền cao.

Kiểm soát:

- Tách management identity khỏi workload identity.
- MFA và conditional access cho privileged operator.
- JIT role và approval theo resource/account.
- Giới hạn session duration và audit command/action.
- Không dùng public debug endpoint để truy cập metadata/control plane.
- Giới hạn cloud API permission của diagnostic agent.
- Bảo vệ session recording, log và dump artifact.
- Review cross-account trust và break-glass path.

## 15. Third-party APM, profiler và remote support

Agent APM hoặc vendor support tool có thể mở outbound channel, nhận command hoặc thu thập telemetry. Cần hiểu agent có khả năng gì, dữ liệu gửi đi đâu và ai có quyền truy cập.

Review:

- Vendor, owner nội bộ và contract/data processing terms.
- Agent version, update source và signature.
- Credential/token và scope.
- Egress destination, TLS và proxy behavior.
- Remote command/debug capability.
- Data collection, masking và retention.
- Support session approval, recording và expiry.
- Quy trình disable/revoke khi incident.

Không cài remote support agent có quyền admin rộng theo mặc định. Cấp quyền tạm thời và giới hạn theo host/service cần hỗ trợ.

## 16. Production configuration và policy gate

Debug interface cần được kiểm soát trong build, deploy và runtime configuration.

Thiết kế:

- Production profile mặc định tắt debug mode.
- CI kiểm tra không có dev dependency/middleware không được phép.
- Image scan/config scan phát hiện debug port hoặc package nhạy cảm.
- Deployment policy chặn debug listener public hoặc bind sai interface.
- IaC policy kiểm tra firewall, ingress, security group và management network.
- Startup validation từ chối `DEBUG=true` hoặc remote console trong production.
- Feature flag nhạy cảm yêu cầu approval và expiry.
- Drift detection cảnh báo khi config runtime khác baseline.
- Exception có owner, lý do, scope và ngày kết thúc.

Policy gate cần dựa trên môi trường và use case. Một port metrics nội bộ được phê duyệt không giống một remote debugger public. Duy trì allowlist cụ thể, tránh exception wildcard.

## 17. Logging và detection

Theo dõi:

- Debug route/port mới xuất hiện.
- Listener bind vào public interface.
- Debug flag được bật ở production.
- Request đến profiler, REPL, actuator hoặc admin console.
- Authentication failure hoặc truy cập từ source bất thường.
- Heap dump, thread dump hoặc config export được tạo/tải xuống.
- Kubernetes exec/port-forward/ephemeral container.
- Cloud console/serial access hoặc remote support session.
- Thay đổi firewall, ingress, RBAC hoặc feature flag.
- Agent APM kết nối đến destination chưa được phê duyệt.

Audit nên ghi actor, target, interface, action, reason/ticket, approver, timestamp, source và kết quả. Không ghi payload nhạy cảm, token hoặc heap dump vào log thông thường.

## 18. Xử lý khi phát hiện debug interface bị expose

Quy trình tham khảo:

1. Xác định interface, host/service, port/route, environment và thời gian exposure.
2. Xác định capability: read, dump, modify, execute hoặc control plane.
3. Kiểm tra public/internal reachability và authentication hiện tại.
4. Tắt listener/route hoặc giới hạn network theo incident procedure.
5. Revoke credential/session nếu có dấu hiệu lộ hoặc truy cập trái phép.
6. Bảo toàn access log, audit, process/network evidence và dump metadata.
7. Kiểm tra secret, PII, source path và topology có thể đã bị lộ.
8. Kiểm tra process, file, deployment và cloud activity nếu interface hỗ trợ execution.
9. Rotate key/secret và rebuild workload khi có evidence compromise.
10. Deploy cấu hình production đã được kiểm tra.
11. Retest public/internal route, port mapping và alternate access path.
12. Cập nhật inventory, detection rule và policy gate.

Không chỉ ẩn route ở frontend hoặc đổi port sang số khác. Xác minh listener đã đóng và không còn đường truy cập qua backend, port-forward, host network hoặc management channel ngoài dự kiến.

## 19. Kiểm thử debug interface có kiểm soát

Kiểm thử cần xác định application, host/cluster, environment, interface và quyền được phép. Không thực thi lệnh tùy ý, tạo heap dump chứa dữ liệu thật hoặc thử bypass vào management plane production ngoài scope.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê service, container, node, gateway, management network và owner.
2. **Inventory:** đối chiếu source/config, runtime listener, port mapping và endpoint catalog.
3. **Kiểm tra build:** xác minh production artifact không chứa debug middleware/tool không cần thiết.
4. **Kiểm tra config:** xác minh debug flag, profile và feature flag ở production profile.
5. **Kiểm tra network:** xác minh listener không public và chỉ source quản trị được phê duyệt mới reach được.
6. **Kiểm tra authentication:** anonymous/identity không đủ quyền phải bị từ chối.
7. **Kiểm tra authorization:** read-only operator không thể dump memory, execute hoặc thay đổi config.
8. **Kiểm tra output:** health/metrics/error không lộ secret, PII, stack trace hoặc topology nhạy cảm.
9. **Kiểm tra Kubernetes/cloud:** review exec, port-forward, console, RBAC, IAM và audit.
10. **Kiểm tra vendor agent:** xác minh egress, scope, update và remote support approval.
11. **Kiểm tra audit:** mọi truy cập privileged được ghi và có correlation/ticket.
12. **Retest:** xác minh remediation và alternate path sau deploy.

Ưu tiên staging, test identity và synthetic data. Với production, dùng config review và kiểm tra listener/read-only ở mức được phê duyệt; không gọi operation có thể thay đổi trạng thái hoặc thu thập dữ liệu nhạy cảm.

## 20. Ghi nhận finding và ưu tiên xử lý

Một finding nên ghi interface, host/service, route/port, exposure, capability, identity, data/action, evidence, owner và remediation.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Remote debugger public | Code execution hoặc process control | Tắt trong production, đóng port và kiểm tra access log |
| Developer exception page bật | Lộ stack trace/config/path | Tắt dev error page, dùng error handler an toàn |
| Heap dump endpoint không auth | Lộ token/PII trong memory | Tắt hoặc JIT access, mã hóa và giới hạn retention |
| Actuator env/config public | Lộ secret và internal topology | Expose endpoint tối thiểu, auth và network restriction |
| JMX không bảo vệ | Runtime management và data exposure | Tắt remote JMX hoặc auth/TLS/segmentation |
| Kubernetes exec quá rộng | Pivot vào container và secret | RBAC least privilege, approval và audit |
| Metrics chứa dữ liệu nhạy cảm | Lộ PII/token qua telemetry | Redact label và giới hạn scraper access |
| Vendor agent có remote control rộng | Third-party pivot | Scope, approval, session recording và expiry |
| Debug flag drift trong production | Mở lại interface ngoài ý muốn | Startup guard, policy gate và drift alert |

Ưu tiên theo exposure, capability, process privilege, dữ liệu trong memory, số workload và khả năng pivot. Remote execution public hoặc unauthenticated heap dump có thể có impact cao hơn một health endpoint tối giản chỉ trả trạng thái.

## 21. Ví dụ: hardening một service web

Một service Java chạy trên Kubernetes có Actuator, JMX và remote debugger. Staging dùng các endpoint này để hỗ trợ đội phát triển. Một cấu hình chung được copy sang production, khiến management port được expose qua internal load balancer.

Nhóm xử lý:

- Tạo production profile tắt remote debugger và JMX listener.
- Chỉ expose health/readiness tối thiểu qua application ingress.
- Chuyển metrics sang management service private chỉ scraper được phép truy cập.
- Tắt actuator endpoint env, heapdump, shutdown và config trong production.
- Bảo vệ management endpoint còn cần bằng SSO/MFA, role riêng và network policy.
- Giới hạn Kubernetes `pods/exec` và port-forward theo nhóm vận hành có approval.
- Startup validation fail nếu debug profile hoặc remote listener được bật ở production.
- CI/IaC policy kiểm tra port, profile và endpoint exposure.
- Audit mọi diagnostic session và đặt thời hạn cho exception.

Trong retest, nhóm xác minh public route không expose management endpoint, workload không thể truy cập port debug từ namespace khác, user read-only chỉ xem health/metrics đã cho phép và mọi privileged access có audit. Nhóm cũng kiểm tra stack trace không xuất hiện trong response lỗi.

## 22. Những hiểu lầm thường gặp

- **“Debug interface không có link nên không ai tìm thấy.”** Route và port có thể được phát hiện qua scan/config/runtime inventory.
- **“Chỉ staging mới cần tắt debug.”** Production thường có dữ liệu và identity có giá trị cao hơn.
- **“Đổi port là đủ.”** Port mới vẫn có thể bị phát hiện và không thay thế auth/segmentation.
- **“Internal-only nghĩa an toàn.”** Workload hoặc VPN account nội bộ có thể bị compromise.
- **“Health và debug giống nhau.”** Health tối thiểu có thể cần cho vận hành; debug có thể đọc/ghi/execute.
- **“Tắt mọi diagnostics là an toàn nhất.”** Thiếu monitoring có thể làm sự cố khó phát hiện; hãy giữ telemetry an toàn.
- **“Authentication là đủ cho mọi operator.”** Cần authorization theo capability và resource.
- **“Heap dump chỉ là file kỹ thuật.”** Nó có thể chứa token, PII và secret trong memory.
- **“Frontend ẩn console là đã đóng.”** Server listener/route vẫn có thể truy cập trực tiếp.
- **“Vendor agent chỉ gửi metrics.”** Một số agent có remote support hoặc command capability; phải xác minh.
- **“Một lần kiểm tra là đủ.”** Config drift, deployment và feature flag có thể bật lại interface.

## 23. Checklist disable debug interface review

- [ ] Đã inventory route, port, console, profiler, debugger, actuator, status page và vendor agent chưa?
- [ ] Đã phân loại capability read, dump, modify, execute và control plane chưa?
- [ ] Production build có loại dev middleware, playground, hot reload và debugger không?
- [ ] Debug flag/profile mặc định off và startup validation có chặn cấu hình sai không?
- [ ] Listener chỉ bind interface cần thiết và không public qua load balancer/Ingress không?
- [ ] Management network và application network được phân tách không?
- [ ] Endpoint còn cần có authentication, MFA và authorization theo capability không?
- [ ] Kubernetes exec/port-forward và cloud console có RBAC/IAM hẹp không?
- [ ] Health/metrics chỉ trả thông tin tối thiểu và có access control không?
- [ ] Stack trace, environment, token, PII và topology được redact khỏi response không?
- [ ] Heap/thread dump được mã hóa, giới hạn truy cập và retention không?
- [ ] Vendor APM/remote support có scope, egress, approval và expiry không?
- [ ] Debug access và config change có audit đầy đủ không?
- [ ] CI/IaC policy phát hiện port/profile/endpoint debug trong production không?
- [ ] Drift detection cảnh báo khi interface được bật lại không?
- [ ] Incident runbook có revoke, isolate, evidence preservation và retest không?
- [ ] Test bao phủ public/internal access, role separation và alternate path không?

## Kết luận

Debug interface thường cung cấp khả năng quan sát và điều khiển sâu hơn endpoint nghiệp vụ, vì vậy có thể làm lộ secret, dữ liệu trong memory, topology hoặc mở đường thực thi và thay đổi trạng thái. Hãy inventory theo capability, tắt debug ở production build/runtime, giới hạn network và identity cho diagnostic interface thật sự cần, giữ health/metrics ở dạng tối thiểu, đồng thời kiểm soát Kubernetes/cloud/vendor management path. Startup guard, policy gate, audit và drift detection giúp ngăn debug interface bị bật lại và giữ bề mặt quản trị trong phạm vi được phê duyệt.
