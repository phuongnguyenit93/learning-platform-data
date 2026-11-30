# Xây dựng cây chẩn đoán theo triệu chứng và lớp dịch vụ

## 1. Mục tiêu học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế và vận hành ứng dụng trên Alibaba Cloud qua tài khoản/RAM, VPC, ECS, OSS, ApsaraDB RDS, ACK, SAE, container, serverless, sự kiện và giám sát. Bài thuộc chương **Khắc phục sự cố**, tập trung vào một kỹ năng xuyên suốt: **từ triệu chứng người dùng quan sát được, định vị đúng lớp dịch vụ gây lỗi bằng bằng chứng và phép thử có kiểm soát**.

Sau bài học, người học có thể:

1. Xây dựng **cây quyết định** dựa trên triệu chứng như không vào được ứng dụng, 502/503/504, 403, độ trễ cao, pod không chạy hoặc Java không kết nối database.
2. Phân biệt lỗi ở **client/DNS/TLS/WAF**, **ALB**, **VPC/security group/route**, **ECS/ACK/SAE**, **JVM/Spring Boot**, **RDS/cache/MQ/OSS** và **quyền RAM/KMS**.
3. Thu thập dấu vết bằng **CloudMonitor, Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS), ActionTrail**, access log, trace ID và log ứng dụng.
4. Chọn phép thử **ít gây tác động** để phân biệt các giả thuyết, thay vì thay cấu hình, restart hoặc mở firewall khi chưa biết nguyên nhân.
5. Viết một runbook với điều kiện vào, nhánh chẩn đoán, tín hiệu PASS/FAIL, điều kiện dừng, phương án giảm tác động và bằng chứng cuối.
6. Trình bày các ca thực tế trên ECS, ACK, SAE, RDS và OSS, gồm cả lỗi kết hợp nhiều lớp.
7. Diễn tập một cây chẩn đoán trong sandbox, ghi timeline và kiểm chứng rằng sự cố đã hết từ góc nhìn người dùng.

**Quy tắc:** một **triệu chứng không phải một nguyên nhân**. HTTP 504 có thể liên quan backend chậm, network timeout, pool JDBC cạn hoặc RDS đang failover. Chỉ kết luận sau khi có bằng chứng giúp phân biệt các nguyên nhân này.

## 2. Bước đầu: xác nhận sự cố, phạm vi và mức độ tác động

Trước khi chạy lệnh, trả lời tối thiểu sáu câu hỏi:

1. **Ai bị ảnh hưởng?** Mọi người dùng, một khu vực mạng, một tenant, một tài khoản hoặc một phiên bản ứng dụng?
2. **Ảnh hưởng gì?** Không truy cập được, lỗi chức năng, chậm, dữ liệu không cập nhật hay chỉ cảnh báo monitoring?
3. **Bắt đầu khi nào?** Mốc UTC hoặc múi giờ xác định, so với lần deploy, thay RAM/security group, rotate secret, maintenance/failover hoặc scale gần nhất.
4. **Ở đâu?** Alibaba Cloud account, region, AZ, VPC, ALB listener, ACK cluster/namespace, SAE app, ECS ID và endpoint liên quan.
5. **Đo thế nào?** Mã HTTP, error rate, request ID, trace ID, latency, request volume, thông báo exception.
6. **Có nguy hiểm tức thời không?** Mất dữ liệu, giao dịch thanh toán trùng, lộ thông tin, toàn bộ backend mất sức khỏe hoặc chỉ một máy trong pool?

| Mức độ tham khảo | Dấu hiệu | Phản ứng |
| --- | --- | --- |
| SEV-1 | Nhiều người dùng production không thể hoàn tất nghiệp vụ chính; rủi ro mất dữ liệu/bảo mật nghiêm trọng | Kích hoạt incident commander, ưu tiên khôi phục an toàn, đóng băng thay đổi không khẩn cấp |
| SEV-2 | Một phần chức năng/tenant/region suy giảm đáng kể | Truy vết song song theo lớp, thông báo stakeholder, áp biện pháp giảm tác động có kiểm soát |
| SEV-3 | Sự cố giới hạn, workaround có thể chấp nhận | Điều tra có kế hoạch, theo dõi cho đến khi xác minh xong |
| Cảnh báo chưa ảnh hưởng | Dashboard bất thường nhưng không có bằng chứng tác động | Kiểm tra chất lượng telemetry rồi xác nhận nguyên nhân |

Tên SEV và SLA phản ứng là chính sách tổ chức, bảng trên chỉ minh họa. Nếu lỗi liên quan dữ liệu nhạy cảm, credential hoặc security event, tuân thủ quy trình xử lý sự cố bảo mật riêng.

### 2.1. Thu thập bằng chứng trước khi thay đổi

Một bản mô tả ban đầu tốt:

~~~text
Incident ID: INC-EXAMPLE-2026-0402
Time window: 2026-11-29 03:05–03:25 UTC (minh họa)
Impact: 37% requests /api/orders trả HTTP 504
Scope: production / ap-southeast-1 / orders-api
Entry: api.example.test -> ALB -> ACK -> RDS MySQL
Correlation ID: req-<redacted-example>
Recent change: new version at 03:00 UTC
ALB: client status=504; upstream_status value to inspect
ACK: replicas ready count and pod events to inspect
RDS: connection count / failover event to inspect
Action: chặn rollout tiếp theo; chưa sửa security group
~~~

Không ghi plaintext password, AccessKey, token, session cookie, dữ liệu thanh toán hoặc toàn bộ request body vào ticket. Nếu cần chia sẻ evidence, dùng log được che bí mật và scope quyền phù hợp.

### 2.2. Thứ tự ưu tiên khi production đang lỗi

- Đầu tiên **giữ an toàn dữ liệu và người dùng**: tạm dừng rollout/migration, tránh retry ghi dữ liệu không idempotent, chặn phát hành mới.
- Tiếp theo chọn **mitigation ít rủi ro nhất** đã được duyệt: chuyển traffic khỏi backend lỗi, rollback artifact tương thích, giới hạn request rate, cô lập batch thay đổi.
- Song song giữ bằng chứng về lỗi trước khi mất log hoặc state biến đổi.
- Sau khi ổn định mới làm root-cause analysis; không trộn mục tiêu khôi phục nhanh với việc tìm nguyên nhân hoàn hảo.

**Rollback có thể không an toàn** nếu database schema/transaction vừa thay đổi. Phải kiểm tra tính tương thích và phương án phục hồi trước khi đảo release.

## 3. Từ lớp dịch vụ đến cây nguyên nhân

Một request HTTPS điển hình trong hệ thống Java:

~~~mermaid
flowchart LR
    C["Client / Browser"] --> D["DNS + TLS / CDN / WAF"]
    D --> L["ALB Listener / Rule"]
    L --> N["VPC / vSwitch / Route / SG"]
    N --> R["ECS / ACK Service / SAE"]
    R --> J["Spring Boot / JVM"]
    J --> DB["RDS / Tair / MQ / OSS"]
    J -. "Logs + traces + metrics" .-> O["SLS / ARMS / CloudMonitor"]
    L -. "Access log + metrics" .-> O
    DB -. "Service metrics / events" .-> O
    X["CI/CD + RAM + Config"] -. "Có thể tác động nhiều lớp" .-> J
    X -. "Audit" .-> A["ActionTrail"]
~~~

**Không phải mọi ứng dụng đi qua tất cả các lớp.** ECS có thể nối trực tiếp qua ALB; ACK có thêm Service/Ingress, Pod và CNI; SAE có mô hình quản lý runtime khác. OSS có thể được client gọi trực tiếp bằng signed URL mà không đi qua backend Java.

### 3.1. Bảng định tuyến triệu chứng sang lớp nghi vấn

| Triệu chứng | Lớp cần xem trước | Bằng chứng phân biệt |
| --- | --- | --- |
| `NXDOMAIN` hoặc không phân giải hostname | DNS, domain/record, client resolver | `dig`, `nslookup`, authoritative/recursive answers |
| TLS handshake/certificate lỗi | Client → TLS listener/CDN/WAF | Certificate chain, hostname/SNI, expiry, TLS version |
| HTTP 401/403 | AuthN/AuthZ, WAF, ALB rule, RAM, ứng dụng, OSS | Response headers, request ID, access log và mã lỗi provider |
| HTTP 404 | Route ALB, API gateway, Spring mapping, OSS object key | URL/path, Host header, upstream status |
| HTTP 502 | ALB/backend gateway/ứng dụng | ALB `status` và `upstream_status`, backend connection |
| HTTP 503 | ALB throttling/không có backend hợp lệ/ứng dụng quá tải | ALB metrics, access logs, healthy targets |
| HTTP 504 | Timeout ALB→backend hoặc backend→dependency | Timing access log, traces, JDBC/network metrics |
| SSH tới ECS timeout | ECS state, EIP, security group, route, OS firewall | ECS self-diagnostics, Workbench, VNC |
| Pod `Pending` | ACK scheduler, node capacity, taints/affinity, quota | Pod events `FailedScheduling`, node allocatable |
| Pod `ImagePullBackOff` | ACR URI, auth, DNS, network, secret | `kubectl describe pod` và events |
| Pod `CrashLoopBackOff` | Container startup/exit, app config, OOM | `kubectl logs --previous`, exit reason |
| JDBC `Communications link failure` | DNS, route, RDS whitelist/failover, port, pool | Endpoint resolve, TCP test, RDS events, pool metrics |
| OSS `AccessDenied` | RAM/STS/bucket policy/ACL/KMS/signature hoặc chặn nội dung | OSS error code, request ID, bucket/key/region |
| Độ trễ tăng không tăng 5xx | JVM, GC, pool, DB slow query, ALB, queue | p95/p99 theo service hop, CPU, heap, DB |
| Giao dịch chạy lặp | MQ redelivery, retry, idempotency/transaction | Message ID, idempotency key, outbox/consumer logs |

Bảng chỉ định **điểm bắt đầu điều tra**; từng triệu chứng có thể có nhiều nguyên nhân.

### 3.2. Ma trận tín hiệu cho các lớp

| Lớp | Chỉ số hoặc log quan trọng | Đối tượng kiểm tra |
| --- | --- | --- |
| Client/DNS | DNS response, timeout, SNI/certificate | Domain, resolver, DNS record |
| CDN/WAF/ALB | Request status, upstream status, request_time, target health, throttle | Listener, forwarding rule, server group |
| VPC | VPC ID, vSwitch, route, SG, NACL, DNS, NAT | ENI, security group, egress path |
| ECS | Instance status, agent, port, systemd, CPU/mem/disk | ECS instance và process |
| ACK | Pod phase, events, nodes, Service endpoints, NetworkPolicy | Cluster, namespace, workloads |
| SAE | Application/change order, deployed image, startup/health, logs | Region, namespace, app |
| Java | Stack trace, trace ID, heap, GC, thread state, Hikari pool | JVM/container |
| RDS | Connection count, CPU, slow SQL, whitelist, failover events | Instance/endpoint |
| OSS | HTTP code, OSS error code, request ID, bucket/key | Bucket, RAM role, policy |
| MQ/Tair | Backlog, throughput, timeout, redelivery, cache errors | Topic/queue, consumer group, cache |
| Control plane | RAM errors, API quota, ActionTrail event | Role, policy, API calls |

## 4. Cây chẩn đoán cấp cao từ triệu chứng

Cây dưới đây được thiết kế để bắt đầu từ **một request mẫu đã tái hiện** và chọn phép thử có khả năng chia đôi các giả thuyết.

~~~mermaid
flowchart TD
    A["Người dùng báo lỗi / synthetic probe đỏ"] --> B{"Request đến được<br/>HTTP endpoint?"}
    B -->|"Không: DNS/TCP/TLS"| C["DNS → TLS → EIP/ALB → VPC/Security group"]
    B -->|"Có phản hồi HTTP"| D{"HTTP status hoặc latency?"}
    D -->|"401/403/404"| E["Auth/WAF/Route/App/OSS: lấy request ID + access log"]
    D -->|"502/503/504"| F["ALB status vs upstream_status + target health"]
    D -->|"200 nhưng chậm"| G["Phân rã latency theo hop bằng ARMS/trace"]
    D -->|"App báo 5xx"| H["Java logs/stack trace + downstream metrics"]
    F --> I{"Backend healthy và đang listen?"}
    I -->|"Không"| J["ECS/ACK/SAE status → port → readiness"]
    I -->|"Có"| K["Trace downstream: RDS/OSS/Tair/MQ, CPU/pool"]
    H --> K
    G --> K
    E --> L["Phép thử riêng từng lớp, so sánh healthy/broken"]
    C --> L
    J --> L
    K --> L
    L --> M{"Giả thuyết có bằng chứng?"}
    M -->|"Chưa"| N["Đo thêm một tín hiệu phân biệt, tránh sửa mò"]
    N --> L
    M -->|"Rồi"| O["Mitigation được duyệt + verify từ client"]
~~~

**Một số nhánh có thể chạy song song:** tại SEV-1, một người xem ALB access log, người khác xem ACK events, người khác xem RDS events. Tuy vậy phải giữ chung incident timeline, trace ID và account/region để không điều tra nhầm môi trường.

### 4.1. Quy tắc chia đôi lỗi

Khi `https://api.example.test/orders` trả 504, đặt các phép thử:

1. **Tên miền có resolve không?** Nếu không, khoanh DNS.
2. **TLS tới ALB có thành công không?** Nếu không, khoanh listener/certificate/network.
3. **ALB có ghi request không?** Nếu không, kiểm tra tuyến client/CDN/WAF/rule.
4. **ALB đã chọn backend và backend có nhận request không?** Đối chiếu `upstream_status`, backend logs và trace ID.
5. **Gọi readiness trực tiếp từ mạng được phép của backend có thành công không?** Nếu không, kiểm tra port/process/pod.
6. **App nhận request nhưng chậm ở đâu?** Trace time trong controller, JDBC, Redis, OSS, MQ.
7. **Một replica lỗi hay mọi replica cùng lỗi?** Nếu một replica, xem node/config; nếu tất cả, ưu tiên dependency/changing config chung.
8. **Lỗi chỉ xuất hiện sau release?** So version/digest, feature flag, secret và migration; tránh suy ngay "cloud bị lỗi".

Mỗi phép thử phải ghi **kết quả dự kiến nếu giả thuyết đúng** và **kết quả thực tế**, giúp tránh sai lầm chỉ thu thập những log xác nhận suy đoán ban đầu.

## 5. Nhánh A: không truy cập được ứng dụng từ client

### 5.1. Không resolve hostname

Triệu chứng: `Could not resolve host`, `NXDOMAIN` hoặc browser báo DNS error.

**Đường kiểm tra:**

1. Xác minh tên miền đã đúng, còn hiệu lực và không có ký tự thừa.
2. Chạy từ client bị ảnh hưởng và một nguồn kiểm tra độc lập.
3. Kiểm tra DNS record A/AAAA/CNAME, TTL và có thay đổi DNS gần thời điểm sự cố không.
4. Nếu dùng CNAME ALB/CDN, đối chiếu endpoint theo console và tránh pin IP có thể thay đổi.
5. Nếu chỉ một mạng lỗi, kiểm tra resolver/cache, split-horizon DNS hoặc VPN của mạng đó.

~~~bash
# Chạy từ một máy có các công cụ phù hợp.
dig +short api.example.test
dig api.example.test CNAME
# Nếu không có dig: nslookup api.example.test
~~~

DNS trả IP không chứng minh TCP/HTTPS hoạt động. Nếu phân giải bình thường, chuyển nhánh TCP/TLS.

### 5.2. DNS đúng nhưng TCP timeout

Kiểm tra:

- Client có route tới endpoint không, có firewall/proxy/egress policy đang chặn không?
- Endpoint là **ALB Internet-facing** hay **ALB internal**? Internal ALB không phải đích để truy cập công khai từ Internet.
- Listener có mở đúng cổng, security group/WAF/CDN/routing có thay đổi?
- VPC/vSwitch/route table và EIP/NAT ở các điểm cần thiết, tránh mở nhầm đường inbound và outbound.
- So sánh request từ mạng client với request từ ECS nằm trong VPC để khoanh đường đi.

~~~bash
# Ví dụ đọc thông tin kết nối; không gửi dữ liệu ghi vào ứng dụng.
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/actuator/health/readiness

# Thử port TCP, không xác nhận HTTP/TLS:
nc -vz -w 3 api.example.test 443
~~~

**Không dùng `curl -k` làm cách khắc phục lâu dài** cho lỗi certificate. Nếu cần xác định riêng vấn đề TLS trong lab, ghi rõ phép thử nào đang bỏ validation và không dùng kết quả đó để chứng nhận kết nối an toàn.

### 5.3. TLS handshake hoặc certificate lỗi

Tách:

- Certificate hết hạn, thiếu chain hoặc hostname không khớp SAN.
- SNI sai do client gọi IP trực tiếp thay hostname.
- Listener TLS version/cipher suite không tương thích client.
- WAF/CDN/ALB TLS termination có nhiều tầng và một tầng gắn certificate sai.
- Mất khả năng liên hệ endpoint vì network, bị chẩn đoán nhầm thành TLS.

~~~bash
# Chỉ kiểm tra certificate/handshake, không gửi request ghi.
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -showcerts </dev/null
~~~

Không dán private key/certificate bundle chứa bí mật vào log incident. TLS handshake thành công không chứng minh ứng dụng phía sau ALB khỏe.

### 5.4. HTTP 401/403/404: phải biết ai tạo response

HTTP 401/403 có thể đến từ JWT/auth filter Java, WAF, API gateway, ALB rule, OSS hoặc RAM. HTTP 404 có thể do URL app sai, listener route path sai, backend virtual host hoặc object key không tồn tại.

**Phép thử phân biệt:**

- Thu status, response headers và request ID; xem access log của lớp gần client nhất.
- Với WAF, kiểm tra rule ID/block event và client IP một cách có kiểm soát.
- Với backend Java, kiểm tra Spring Security, authentication/authorization logs đã được che thông tin.
- Với 404, kiểm tra **Host header**, path prefix, HTTP method và target service.
- Nếu OSS trả XML lỗi, ghi **OSS ErrorCode / RequestId**, không diễn giải theo HTTP 403 chung.

Không "chữa" 403 bằng cách mở bucket public, tắt toàn bộ WAF, cấp RAM administrator hoặc bỏ xác thực cho mọi request. Hãy xác định **lớp đã từ chối** trước rồi tạo thay đổi tối thiểu.

## 6. Nhánh B: ALB trả 502, 503 hoặc 504

### 6.1. Đọc access log trước khi quyết định

Đối với **Application Load Balancer (ALB)**, các trường có ích gồm `status` (mã trả client), `upstream_status` (mã backend), thời gian upstream và các thông tin routing/target tương ứng nếu đã bật access logging. Tài liệu ALB nêu rằng cùng một mã HTTP có thể do ALB sinh ra hoặc được **chuyển tiếp từ backend**.

| Triệu chứng | Ý nghĩa thường gặp | Phép thử đầu tiên |
| --- | --- | --- |
| `502 Bad Gateway` | ALB không nhận phản hồi hợp lệ từ backend hoặc chuyển tiếp 502 do backend tạo | So `status` và `upstream_status`, kiểm tra connection/reverse proxy |
| `503 Service Unavailable` | Backend ứng dụng trả 503; hoặc ALB thiếu backend/forward rule phù hợp hay throttling | Access log, server group, QPS và throttling indicators |
| `504 Gateway Timeout` | Backend xử lý lâu hoặc ALB timeout khi kết nối/chờ upstream | `upstream_response_time`, trace, app/database timeouts |
| ALB target `Unhealthy` | Health check lỗi do path, port, Host, SG/firewall hoặc backend quá tải | Health check configuration và backend probe |
| ALB target `Healthy` nhưng request vẫn 5xx | Health endpoint nhẹ hơn nghiệp vụ hoặc lỗi chỉ trên một số route | Truy vết request nghiệp vụ và backend logs |

**Chú ý fail-open:** tài liệu ALB mô tả tình huống **tất cả backend trong server group đều fail health check**, ALB vẫn có thể phân phối request đến chúng theo thuật toán thay vì dừng toàn bộ traffic. Do đó không được mặc định rằng target Unhealthy sẽ khiến ALB không gửi bất kỳ request nào trong mọi trạng thái; cần xem hành vi cụ thể của ALB và logs. [Nguồn: ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).

### 6.2. Cây chẩn đoán ALB

~~~mermaid
flowchart TD
    A["HTTP 502 / 503 / 504 tại client"] --> B["Tìm request trong ALB access log"]
    B --> C{"Có upstream_status<br/>và backend đã xử lý?"}
    C -->|"Backend trả lỗi"| D["Tập trung Java/Nginx/Ingress và downstream"]
    C -->|"Không tới backend / ALB timeout"| E["Listener rule, server group, health, TCP, quotas"]
    E --> F{"Target health?"}
    F -->|"Unhealthy"| G["Port, path, Host header, SG/route, load"]
    F -->|"Healthy"| H["Latency, throttling, wrong rule, intermittent connection"]
    D --> I["Trace ID → application logs → RDS/OSS/cache"]
    G --> I
    H --> I
    I --> J["Đối chiếu thời điểm deploy và metrics"]
~~~

Đừng "đổ lỗi cho ALB" chỉ vì client thấy 502. Cần biết phản hồi được tạo ở ALB hay backend.

### 6.3. Kiểm tra health check cụ thể

Trong **ALB Console → Server Groups**, đối chiếu:

- Server group có đúng ECS/IP/port đang chạy không?
- Health check dùng HTTP/HTTPS/TCP phù hợp với listener backend không?
- `Health Check Path` có tồn tại không, ví dụ `/actuator/health/readiness`?
- Backend dùng virtual host cần `Host` nào, cấu hình Health Check Domain có khớp không?
- Response 200/3xx được xem healthy theo cấu hình chưa?
- Security group và firewall có cho phép luồng ALB tới backend theo **địa chỉ nguồn thực tế của phiên bản ALB** không?
- Backend bị bão hòa CPU, memory, disk I/O hoặc quá nhiều socket CLOSE_WAIT không?

**Lưu ý hiện hành:** ALB được nâng cấp có thể dùng **private Local IP trong vSwitch của ALB** làm nguồn traffic tới backend, còn cơ chế cũ có thể dùng dải `100.64.0.0/10`. Đừng hardcode một CIDR để mở firewall nếu chưa xác nhận phiên bản ALB, vSwitch và đường đi đang dùng. [Nguồn: ALB health check troubleshooting](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors).

Để kiểm tra backend từ một nguồn mạng **được phép**:

~~~bash
# Phép thử ở trong mạng có thể truy cập private IP backend.
curl -v --connect-timeout 3 --max-time 5 \
  -H 'Host: api.example.test' \
  http://10.20.10.15:8080/actuator/health/readiness

# Xem service có đang listen cổng ứng dụng (chạy trên ECS).
ss -lntp | grep ':8080'
~~~

Nếu direct backend test FAIL, điều tra app/port/network trước. Nếu direct test PASS nhưng ALB vẫn Unhealthy, nghi ngờ health check domain/path/method, IP nguồn và rule/port của server group.

Không thêm HTTP 5xx vào dải "healthy" để che lỗi readiness. Như vậy ALB có thể tiếp tục gửi traffic vào instance hỏng.

### 6.4. Phân biệt 503 do throttling

Một 503 có thể do ALB hoặc ứng dụng. Kiểm tra `upstream_status`, QPS, response headers và access log. Tài liệu Alibaba Cloud nêu có thể có header `ALB-QPS-Limited:Limited` khi ALB hạn chế lưu lượng. Nếu không có request ở backend log, đừng vội tối ưu JDBC. Nếu upstream trả 503, kiểm tra process/app/queue/circuit breaker thay vì tăng quota ALB ngay. [Nguồn: ALB status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description).

### 6.5. 504 và budget thời gian

Tìm **độ trễ từng hop**:

~~~text
Client deadline
  -> DNS/TLS + ALB
  -> request tới backend
  -> Java controller/service
  -> JDBC pool wait + SQL
  -> Redis/OSS/MQ hoặc API bên ngoài
  -> response back through ALB
~~~

Giả sử `upstream_response_time` gần timeout của ALB, trace Java cho thấy 8 giây chờ lấy JDBC connection và query 40 ms. Vậy **nghi vấn đầu tiên là pool starvation**, không phải SQL chậm. Ngược lại nếu backend chưa nhận request, kiểm tra route/port/security group. Không chỉnh timeout cao hàng loạt trước khi biết bottleneck vì có thể khiến thread và connection bị chiếm lâu hơn.

## 7. Nhánh C: ECS không truy cập được hoặc service không nghe cổng

### 7.1. SSH timeout khác permission denied

| Triệu chứng | Nhóm nguyên nhân | Kiểm tra |
| --- | --- | --- |
| `Connection timed out` | Sai IP/EIP, không có đường mạng, SG, firewall, host down, SSH không lắng nghe | ECS state, self-diagnostics, security group, route |
| `Connection refused` | TCP tới đích nhưng không có listener hoặc chủ động từ chối | `ss -lntp`, systemd sshd, host firewall |
| `Permission denied (publickey)` | Key/user/sshd authentication | Account đúng, keypair gắn đúng, quyền key và sshd logs |
| `Host key verification failed` | Host key thay sau rebuild, DNS/IP trỏ host khác, MITM | Xác minh fingerprint qua nguồn tin cậy trước khi sửa known_hosts |
| ECS `Running` nhưng web app down | Process hoặc ứng dụng chưa ready; tài nguyên host cạn | systemd, journalctl, logs, CPU/mem/disk |

Alibaba Cloud khuyến nghị dùng **ECS Self-service Troubleshooting** và **Workbench**; khi không thể kết nối qua SSH có thể dùng **VNC** theo quyền và quy trình cho phép để xem trạng thái máy. [Nguồn: ECS SSH troubleshooting](https://www.alibabacloud.com/help/en/ecs/troubleshooting-guidelines-when-you-cannot-remotely-log-on-to-a-linux-instance-through-ssh).

### 7.2. Kiểm tra an toàn từ ECS Linux

~~~bash
# Chạy khi đã đăng nhập hợp lệ trong lab hoặc máy được phép.
date -Is
hostname
uptime
free -h
df -h
df -i
ip route
ss -lntp
systemctl status orders-api --no-pager
journalctl -u orders-api --since '15 minutes ago' --no-pager
~~~

Lưu ý: `journalctl` có thể chứa PII, connection strings hoặc dữ liệu nội bộ; không gửi thẳng toàn bộ vào ticket. Các lệnh trên hầu hết chỉ đọc nhưng có thể xuất thông tin nhạy cảm; phải kiểm soát phạm vi và số dòng.

Nếu service không chạy, điều tra `ExecStart`, JDK version, biến môi trường, quyền đọc secret, file/certificate, port đã bị chiếm, OOM và exception khởi động. Không mặc định restart sẽ chữa được lỗi: restart có thể xóa mất bằng chứng in-memory hoặc gây thêm downtime.

### 7.3. Đường mạng ECS → RDS hoặc endpoint nội bộ

Một dịch vụ Java có thể **nhận request HTTP bình thường nhưng không kết nối được RDS**. Không nên mở cổng 3306 từ Internet để kiểm tra. Thay vào đó, test từ đúng ECS/Pod trong VPC được cấp quyền.

~~~bash
# Thay giá trị bằng endpoint hợp lệ trong tài khoản/lab.
getent hosts rds-example.mysql.rds.aliyuncs.com
nc -vz -w 3 rds-example.mysql.rds.aliyuncs.com 3306
ip route get 10.20.20.5
~~~

`nc` thành công chỉ chứng minh **TCP port reachability**, không chứng minh user DB, TLS, schema và query thành công. Nếu `nc` không cài, dùng công cụ tương đương được phê duyệt; không tự cài package trên production khi chưa có change record.

Khi timeout, kiểm tra VPC khác nhau, route/CEN, Network ACL, SG, RDS whitelist, DNS và endpoint (private/public). Nếu authentication error sau TCP connect, chuyển sang nhánh database credential/permission thay vì sửa route.

### 7.4. Cloud Assistant nếu SSH không dùng được

Cloud Assistant dùng agent trên ECS để thực thi lệnh qua console/API, hữu ích trong một số tình huống không có SSH. Nó **không** luôn khả dụng khi host mất mạng, agent offline hoặc ECS đang boot lỗi.

- Kiểm tra Cloud Assistant status (Normal/Not installed/abnormal) theo console.
- Xem invocation status và exit code sau khi gửi lệnh; request thành công không có nghĩa script đã hoàn tất.
- Chỉ chạy lệnh chẩn đoán đọc, có timeout và output giới hạn; không cấp quyền root tùy tiện cho mọi người.
- Nếu agent không hoạt động, chuyển sang Workbench/VNC/diagnostics và quy trình recovery đã duyệt.

Nguồn: [Cloud Assistant troubleshooting](https://www.alibabacloud.com/help/en/ecs/user-guide/check-execution-results-and-troubleshoot-common-issues).

## 8. Nhánh D: ACK hoặc SAE báo workload bất thường

### 8.1. ACK: bắt đầu từ Pod Events

Với ACK, dùng **namespace/cluster đúng**; ưu tiên lệnh chỉ đọc và không in Secret:

~~~bash
kubectl -n orders-prod get deployment,pods,svc -o wide
kubectl -n orders-prod describe pod orders-api-pod-name
kubectl -n orders-prod get events --sort-by=.lastTimestamp
kubectl -n orders-prod logs orders-api-pod-name --tail=100
kubectl -n orders-prod logs orders-api-pod-name --previous --tail=100
~~~

Trong production, giới hạn RBAC chỉ xem namespace và kiểm tra redaction của logs. Lệnh `logs --previous` hữu ích khi container đã crash/restart; không phải pod nào cũng có previous container.

| Pod/Workload symptom | Tín hiệu ưu tiên | Nhánh nguyên nhân |
| --- | --- | --- |
| `Pending / FailedScheduling` | Pod Events, `describe`, node allocatable | CPU/memory, taints, node affinity, PVC, quota, pod IP |
| `ErrImagePull / ImagePullBackOff` | Events báo `denied`, DNS, registry timeout | Image URI/tag/digest, ACR auth, imagePullSecrets, network |
| `CrashLoopBackOff` | Exit code, previous logs, OOMKilled, probe | Java startup, config, secret, memory, liveness |
| `Running` nhưng `NotReady` | Readiness probe, logs, dependency | App chưa ready, RDS failover, sai path/port |
| Pod `Ready` nhưng service lỗi | Service selectors, Endpoints/EndpointSlices, Ingress | Không có endpoint đúng, route/path, port mismatch |
| Pod truy cập OSS/RDS lỗi | DNS, egress, NetworkPolicy, VPC, RAM/workload identity | Chuyển nhánh dependency theo mã lỗi |
| Chỉ một AZ lỗi | Node distribution, vSwitch/pod IP, AZ capacity | Node pool, topology spread, routing |

Nguồn: [ACK Pod troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/pod-troubleshooting-1).

### 8.2. Cây cho Pod không chạy

~~~mermaid
flowchart TD
    A["ACK Pod chưa phục vụ"] --> B{"Pod phase?"}
    B -->|"Pending"| C["Events: FailedScheduling → node/taint/quota/PVC/IP"]
    B -->|"ImagePullBackOff"| D["Events: registry DNS/TCP, ACR URI/auth/secret"]
    B -->|"CrashLoopBackOff"| E["previous logs + exit reason: JVM, OOM, probe"]
    B -->|"Running NotReady"| F["Readiness path, port, downstream"]
    B -->|"Ready nhưng API lỗi"| G["Service selector/Endpoints → Ingress/ALB → App"]
    C --> H["Khắc phục có kiểm soát rồi verify"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

**Vấn đề ACR phổ biến:** CI push image thành công không có nghĩa Pod có quyền và đường mạng pull image. Nếu event báo `denied`, kiểm tra `imagePullSecret` hoặc credential helper được ACK/ACR hỗ trợ; nếu `no such host`, kiểm tra registry hostname và DNS; nếu timeout, xem route/egress. Không công khai ACR repository chỉ để tránh cấu hình credentials.

### 8.3. ACK: Service Ready mà client vẫn lỗi

Bốn câu hỏi:

1. Service `selector` có khớp label của pod không?
2. Service có `EndpointSlice`/endpoints thật và `targetPort` đúng không?
3. Ingress/ALB controller đã reconcile đúng rule/listener/server group chưa?
4. NetworkPolicy, SG, VPC CNI và DNS có cho phép kết nối từ nguồn tương ứng không?

~~~bash
kubectl -n orders-prod get svc orders-api -o yaml
kubectl -n orders-prod get endpointslices -l kubernetes.io/service-name=orders-api
kubectl -n orders-prod describe ingress orders-api
kubectl -n orders-prod get pods -l app=orders-api -o wide
~~~

`get svc -o yaml` có thể hiển thị metadata, endpoint hoặc annotation nội bộ; chia sẻ kết quả có kiểm soát. Không bật quyền cluster-admin cho CI chỉ vì Pod không kết nối được.

### 8.4. SAE: xác minh application và change order

SAE là nền tảng ứng dụng được quản lý; không chẩn đoán giống một ACK cluster có API Kubernetes đầy đủ. Xem:

- Region/namespace và application ID chính xác.
- **Change order/deployment status**: yêu cầu publish đã được chấp nhận hay đã thực sự hoàn tất?
- Artifact/image URL/digest và khả năng runtime pull từ ACR.
- Start command/JDK/runtime/version, port/listener, env vars/secret mount.
- Application health, instance count, logs, autoscaling và hạn mức.
- Kết nối VPC/vSwitch/security group tới RDS/OSS/other endpoints.

**Một API publish trả thành công không đồng nghĩa ứng dụng đã Ready.** Chờ trạng thái deployment hoàn tất và chạy smoke test qua endpoint người dùng. Khi sử dụng cơ chế `Kubectl SAE Publish`, đừng dùng giả định rằng SAE là một ACK cluster hỗ trợ mọi thao tác Helm/Kubernetes.

## 9. Nhánh E: Java không kết nối được ApsaraDB RDS

### 9.1. Phân loại lỗi JDBC theo giai đoạn

Một thông báo "database connection failed" có thể xuất hiện tại DNS, TCP, TLS, authentication hoặc trong connection pool. Cần phân biệt các giai đoạn này trước khi thay RDS whitelist hoặc mật khẩu.

| Tín hiệu | Giai đoạn nghi vấn | Phép thử phân biệt |
| --- | --- | --- |
| `UnknownHostException`, `Name or service not known` | DNS endpoint sai hoặc resolver lỗi | Resolve hostname RDS từ chính ECS/Pod |
| `Connect timed out` / MySQL 2003 | TCP reachability, VPC/route/whitelist, RDS state | TCP test, VPC/private endpoint và instance status |
| `Connection refused` | Host/port từ chối hoặc endpoint sai | RDS console, port, endpoint và route |
| `Access denied for user` / MySQL 1045 | User, password, host grant, auth plugin | Credential version, account status, DB grants |
| Error `ip not in whitelist` | RDS whitelist hoặc IP nguồn không khớp | Private source IP/VPC whitelist type |
| `SSLHandshakeException` | TLS certificate/driver/SSL flags | Trust chain, JDBC TLS config, đồng hồ |
| `Communications link failure` sau failover | Kết nối cũ mất hoặc chuyển primary | RDS event, DNS, Hikari connection recreation |
| `HikariPool - Connection is not available` | Pool exhausted/leak/DB slowdown | Active/idle/pending, thread dump, RDS connections |
| SQL rất chậm | Query/index/lock, DB CPU/I/O | Slow query, RDS metrics, query plan được phép |
| `Too many connections` | Max connections, app autoscale, pool leak | DB connections/max_connections, Hikari sizing |

**Không lấy mọi exception JDBC làm bằng chứng rằng RDS ngừng hoạt động.** Một secret vừa rotate sai hoặc một Pod ở VPC khác có thể tạo triệu chứng giống lỗi backend.

### 9.2. Cây kết nối RDS

~~~mermaid
flowchart TD
    A["Java JDBC thất bại"] --> B{"DNS resolve RDS endpoint?"}
    B -->|Không| C["DNS / hostname / app config"]
    B -->|Có| D{"TCP port tới RDS reachable?"}
    D -->|Không| E["VPC, route, SG, whitelist, RDS status"]
    D -->|Có| F{"TLS/auth thành công?"}
    F -->|Không| G["Credential, user grants, TLS, secret version"]
    F -->|Có| H{"Query đọc đơn giản chạy được?"}
    H -->|Không| I["DB state, locks, privileges, resource limits"]
    H -->|Có| J["Hikari pool, concurrency, SQL và recent deploy"]
    C --> K["Thu bằng chứng + verify lại"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

Trước khi thực thi, xác định **RDS private endpoint**, VPC/region và loại tài khoản. Với kết nối private, ECS và RDS cần đường mạng VPC hợp lệ; hai VPC khác nhau cần thiết kế kết nối private thích hợp (CEN hoặc phương án dịch vụ hỗ trợ). Đừng tự chuyển ứng dụng sang public RDS endpoint nếu không có phê duyệt bảo mật.

Tài liệu Alibaba Cloud phân loại connection failure theo network type, VPC, whitelist, DNS và instance state: [RDS MySQL connection troubleshooting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-failures-in-connecting-to-an-apsaradb-rds-for-mysql-instance).

### 9.3. Whitelist, endpoint và secret

- Kiểm tra **IP nguồn thực** của ECS/Pod trên đường kết nối, lưu ý NAT/proxy có thể thay đổi địa chỉ.
- Khi dùng enhanced whitelist, xác minh **kiểu whitelist** phù hợp VPC/classic network và endpoint.
- Whitelist mặc định chỉ có `127.0.0.1` có thể không cho máy khác kết nối.
- **Không thêm `0.0.0.0/0` để xử lý nhanh trên production**; chỉ cấp CIDR/IP cần thiết, có audit.
- **Không pin IP đã resolve** của RDS vào JDBC URL. IP có thể thay đổi sau migration/failover; dùng endpoint quản lý.
- Sau rotate credential, xác minh secret version, thời gian sống pool connection và DB account mà không in mật khẩu vào log.

### 9.4. Khi RDS bình thường nhưng HikariCP cạn

Ví dụ các tín hiệu:

~~~text
RDS connection count: trong ngưỡng
Hikari maximumPoolSize: 20
Hikari active: 20
Hikari idle: 0
Hikari pending: 140
Application p95: tăng mạnh
SQL execution: phần lớn dưới 30 ms
~~~

Các số liệu gợi ý **pool bị chiếm lâu** hoặc thiếu capacity so với concurrency, chưa chứng minh leak. Xem thread dump, transaction duration, DB lock waits và code không giải phóng resource. Tăng pool ngay có thể khiến RDS cạn `max_connections` khi nhiều Pod cùng tăng.

Có thể thu thread dump qua công cụ chẩn đoán đã phê duyệt; không lấy heap dump lớn trên disk sắp đầy hay công khai dump vì có thể chứa dữ liệu nhạy cảm.

### 9.5. Sau RDS failover

1. Xem event RDS để xác định thời gian chuyển primary/secondary và trạng thái.
2. Kiểm tra DNS và endpoint từ ECS/Pod; không pin IP.
3. Theo dõi JDBC exceptions, Hikari active/pending và số connection mới.
4. Thử một query **đọc** và một thao tác ghi **idempotent trên dữ liệu thử nghiệm**.
5. Với giao dịch ghi đã timeout, kiểm tra liệu thao tác trước đã commit hay chưa trước khi retry.
6. Đo thời gian SLI phục hồi và số request lỗi từ phía client.

**Database HA không đồng nghĩa TCP/JDBC session không bị ngắt.** Cơ chế failover có thể gây thời gian kết nối lại đáng kể.

## 10. Nhánh F: OSS trả 403, 404 hoặc upload/download lỗi

### 10.1. Phải lưu OSS ErrorCode và RequestId

HTTP status chỉ là lớp ngoài. Mã lỗi OSS cụ thể giúp khoanh vùng:

| Tín hiệu | Nhánh nghi vấn | Kiểm tra |
| --- | --- | --- |
| `AccessDenied` | RAM/STS, bucket policy, ACL, KMS hoặc hạn chế object | Principal, action, bucket/key, policy, request ID |
| `SignatureDoesNotMatch` | Signing, credential/region/headers/canonical request | SDK, signing algorithm, token, đồng hồ |
| STS token hết hạn | Credential lifecycle | Expiration và cơ chế refresh |
| `NoSuchKey` | Key sai/chưa upload hoặc version | Bucket, key case-sensitive, prefix, version |
| `NoSuchBucket` | Bucket sai, endpoint/region khác | Tên bucket, region và DNS |
| `InvalidAccessKeyId` | Credential ID không hợp lệ | RAM role/STS, secret version |
| CORS browser error | Preflight Origin/Method/Header | Browser DevTools, bucket CORS |
| Upload timeout | Network, egress, multipart retry | Endpoint, client route, per-part errors |
| `5xx` | Provider/transient/network | Request ID, status page, bounded retry/backoff |

**Không kết luận mọi OSS 403 đều do thiếu RAM.** Một số AccessDenied có thể do object bị hạn chế hoặc yếu tố khác; cần xem ErrorMessage/RequestId và tài liệu sản phẩm.

### 10.2. Cây chẩn đoán OSS

~~~mermaid
flowchart TD
    A["OSS request failed"] --> B{"HTTP status + OSS ErrorCode?"}
    B -->|"403 AccessDenied"| C["Principal / RAM / bucket ACL / KMS / restriction"]
    B -->|"403 Signature..."| D["SDK signing / region / token / clock"]
    B -->|"404 NoSuchKey"| E["Bucket / key / case / object version"]
    B -->|"Browser CORS"| F["OPTIONS preflight / Origin / headers"]
    B -->|"Timeout / 5xx"| G["Network / DNS / retries / multipart"]
    C --> H["Lưu RequestId + thời gian, kiểm tra identity"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

Trước khi sửa policy, xác định **ai gửi request**: browser tải presigned URL, ECS dùng RAM role, ACK workload, SAE runtime hoặc CI/CD dùng STS. Người tạo signed URL và người thực sự tải object có thể dùng đường xác thực khác nhau.

- Endpoint/region phải đúng; dùng HTTPS.
- Object key phân biệt chữ hoa/thường, cần xét URL encoding và versioning.
- Không bật bucket public-read chỉ để xác nhận hình ảnh.
- Nếu bucket mã hóa SSE-KMS, phải xác minh quyền KMS tương ứng.
- CORS có thể chỉ lỗi trong browser mà không tái hiện bằng `curl GET`; xem OPTIONS preflight.
- Với presigned URL, kiểm tra expiry, HTTP method và các signed headers có bị client/proxy sửa không.

### 10.3. Bộ bằng chứng tối thiểu OSS

~~~text
Timestamp UTC
HTTP status + OSS ErrorCode + RequestId
Bucket alias / region
Object key đã che PII
Principal / role alias
SDK version / GetObject, PutObject, ListObjects...
Nguồn request: ECS / Pod / browser
Recent RAM / bucket policy / secret / release changes
~~~

Không dán **nguyên presigned URL** hoặc Authorization headers vào issue tracker vì chúng có thể trao quyền truy cập tạm thời vào object.

## 11. Nhánh G: latency tăng, Java timeout hoặc message bị trùng

### 11.1. Chẩn đoán latency theo critical path, không chỉ CPU

Khi p95 tăng nhưng CPU thấp, có thể do:

- Chờ JDBC pool hoặc query lock.
- Chờ HTTP downstream, Redis, OSS hay MQ.
- Executor queue, disk I/O và network retransmission.
- GC pause, thread contention hoặc memory pressure không thể hiện rõ ở CPU trung bình.
- Rate limit/quota ở ALB/API hoặc một dịch vụ cloud.

Theo dõi **traffic, errors, latency, saturation** cùng lúc, chia theo endpoint/tenant/zone.

| Dấu hiệu | Giả thuyết | Phép thử |
| --- | --- | --- |
| p99 cao, CPU thấp, Hikari pending cao | Pool wait/leak/DB | Pool metrics, thread dump, DB slow query |
| CPU cao, heap gần max, GC dài | JVM memory | GC logs, heap/CPU metrics |
| 5xx tăng ngay sau release | Sai config/secret hoặc regression | Change timeline, logs, version |
| Latency chỉ ở một API ngoài | External dependency/egress | Span duration, network timing |
| Độ trễ tăng tại một AZ | Node/route/capacity theo zone | Per-AZ metrics, ALB target distribution |
| Queue backlog tăng | Consumer chậm, retry, under-scaling | Consumer lag, DLQ, throughput |
| Một message tạo nhiều giao dịch | Redelivery + thiếu idempotency | Message ID, unique key/outbox |

### 11.2. Công cụ Java ít gây tác động

~~~bash
# Quan sát process/host, không thay runtime:
ps -eo pid,etime,%cpu,%mem,cmd | grep '[j]ava'
free -h
df -h
ss -s

# Khi JDK có jcmd và đã được phê duyệt:
jcmd <JAVA_PID> VM.version
# Thread dump cần đánh giá tác động và quyền:
# jcmd <JAVA_PID> Thread.print
~~~

`jcmd` có thể cần quyền process, làm tăng tải khi thu thông tin lớn. Không lấy heap dump trên host thiếu disk hoặc công khai dump: heap có thể chứa secrets/PII.

Với Spring Boot + Micrometer/Actuator, giám sát HTTP error/latency, JVM GC, thread states, Hikari active/idle/pending, thread/executor queue, downstream latency và SQL duration.

### 11.3. Retry storm và giao dịch không idempotent

Nếu dependency ngừng hoạt động, retry quá nhiều không backoff có thể **nhân tải lên chính dịch vụ đang lỗi**. Dùng deadline end-to-end, số lần thử giới hạn, exponential backoff + jitter, circuit breaker và bulkhead.

Với request **tạo đơn hàng hoặc thanh toán**, có thể database đã commit dù client nhận timeout. Chỉ retry an toàn khi có idempotency key/unique constraint và cơ chế kiểm tra kết quả. MQ thường có khả năng redelivery; consumer phải xử lý message lặp. Không xóa DLQ hoặc replay toàn bộ message production khi chưa kiểm tra side effects.

## 12. Correlation bằng CloudMonitor, SLS, ARMS và ActionTrail

### 12.1. CloudMonitor: health của lớp hạ tầng

- ALB request count, error rate, latency, healthy backends, throttling.
- ECS CPU/memory/disk/network, instance state (một số metric cần agent).
- ACK Pod Ready, node/pod saturation, restart và autoscaler capacity.
- RDS CPU, connections, slow SQL, failover/maintenance events.
- OSS error/latency, Tair/MQ backlog hoặc metrics sản phẩm tương ứng.

Độ phân giải metric trung bình theo phút có thể che burst vài giây; xem access logs/traces khi cần mốc chính xác.

### 12.2. SLS: logging có trace_id và index

Một application log JSON minh họa:

~~~json
{
  "timestamp": "2026-11-29T03:12:41Z",
  "level": "ERROR",
  "service": "orders-api",
  "environment": "prod",
  "trace_id": "trace-example",
  "request_id": "request-example",
  "http_status": 504,
  "route": "/api/orders",
  "error_code": "DOWNSTREAM_TIMEOUT",
  "duration_ms": 10123
}
~~~

Đây là format **do ứng dụng tự quy ước**, không phải format mặc định của Alibaba Cloud. Không log token, Cookie, credential, request body nhạy cảm.

SLS cần **index** phù hợp cho full-text/field/SQL. Index mới tạo thường chỉ áp dụng với **log mới ingest**; dữ liệu cũ có thể cần reindex. Nếu query trả 0, xác minh **time range, project/Logstore, ingestion, index và quyền**, không vội kết luận log không tồn tại. [Nguồn: SLS indexing](https://www.alibabacloud.com/help/en/sls/create-indexes).

Ví dụ query kiểu SLS trên một Logstore đã có field index thích hợp:

~~~sql
-- Ví dụ khái niệm, tên field tùy schema.
* | SELECT http_status, count(*) AS requests
    GROUP BY http_status
    ORDER BY requests DESC
~~~

### 12.3. ARMS/APM phân rã thời gian theo spans

Một trace có thể trông như:

~~~text
trace_id=example
ALB request:  10.4 s
  orders-api HTTP handler: 10.1 s
    validation: 50 ms
    Hikari pool acquire: 9.6 s
    SQL query: 20 ms
    serialization: 12 ms
~~~

Đây là ví dụ cho thấy **pool wait**, không phải SQL chậm. Nếu trace sampling thiếu hoặc dependency không được instrument, phải kết hợp logs, JDBC metrics và profiling được kiểm soát.

### 12.4. ActionTrail và change correlation

Khi sự cố xuất hiện gần một thay đổi, tra các sự kiện API/console về security group, ALB listener, ECS restart, RDS whitelist, OSS policy, RAM role và deployment. Đối chiếu **timestamp + account + region + resource ID** với metric.

Một ActionTrail event gần thời điểm lỗi chỉ là **tương quan**, chưa chứng minh nguyên nhân; cần config diff và phép thử độc lập. ActionTrail không thay thế application logs hay traces.

### 12.5. Chuẩn hóa thời gian

Dùng UTC hoặc ghi timezone rõ ràng. Kiểm tra NTP và đồng hồ giữa máy/collector. Clock skew có thể gây STS expiry, signature failure và khiến trace/log không khớp. So sánh trên cùng khoảng và độ phân giải đủ mẫu.

## 13. Viết runbook có nhánh quyết định

Runbook không nên chỉ ghi "xem log rồi restart". Nó cần **điều kiện vào, giả thuyết, phép thử, kết quả dự kiến, điều kiện dừng, mitigation và bước xác minh**. Người trực ca khác có thể chạy cùng runbook và thu được bằng chứng so sánh được.

### 13.1. Mẫu runbook

~~~yaml
# PSEUDOCODE MÔ TẢ QUY TRÌNH, KHÔNG PHẢI OOS TEMPLATE CHẠY ĐƯỢC
name: diagnose-orders-api-504
entry_condition:
  - "HTTP 504 rate above alert threshold"
scope:
  environment: prod
  service: orders-api
  region: ap-southeast-1
safety:
  - "read-only checks first"
  - "do not print credentials or request body"
  - "no RAM/SG/whitelist changes without approval"
evidence:
  - "UTC window, request ID, trace ID, release version"
  - "ALB status, upstream_status, upstream timing"
  - "backend health, Pod events, Java logs, RDS metrics"
branches:
  - if: "request did not reach ALB"
    then: "DNS/TLS/WAF/client network tree"
  - if: "ALB could not reach backend"
    then: "listener/server group/route/security group tree"
  - if: "backend slow"
    then: "ARMS trace/Hikari/RDS dependency tree"
mitigation:
  - "approved rollback or traffic shift only after impact check"
verify:
  - "synthetic user request passes"
  - "5xx and latency return to baseline"
  - "dependency and data checks pass"
exit:
  - "incident timeline, root cause, owner, follow-up"
~~~

### 13.2. Hành động nào có thể dùng trong sự cố?

| Loại hành động | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| **Chỉ đọc** | `get`, `describe`, đọc logs/metrics, DNS lookup, health GET | Dùng role read-only; không thu thập quá nhiều dữ liệu nhạy cảm |
| **Chẩn đoán có tác động nhỏ** | Tăng log có kiểm soát, thread dump giới hạn, synthetic probe | Đánh giá phí, hiệu năng và retention |
| **Mitigation có kiểm soát** | Rollback artifact tương thích, traffic shift, rate limit, bổ sung capacity | Theo runbook và người chỉ huy sự cố |
| **Thay đổi rủi ro cao** | Sửa RAM/SG/ACL, restore DB, reboot host, xóa node/pod/message | Có đánh giá dữ liệu, rollback và phê duyệt |

**Read-only không hoàn toàn đồng nghĩa không tác động:** một log query cực lớn có thể tốn phí, một lần dump có thể làm tăng tải. Giới hạn concurrency, timeouts và khối lượng thu thập.

### 13.3. Điều kiện dừng/chuyển giao

Dừng nhánh chẩn đoán khi:

- Phép thử đã **bác bỏ** giả thuyết: chuyển sang nhánh đúng, không tiếp tục cố chứng minh nó.
- Đã xác định lớp lỗi nhưng cần quyền hoặc chuyên môn chủ sở hữu khác.
- Phép thử tiếp theo đòi hỏi thay đổi nguy hiểm chưa được duyệt.
- Hết cửa sổ an toàn; ưu tiên phục hồi dịch vụ và ghi nhận điều chưa biết.
- Xuất hiện nguy cơ mất dữ liệu hoặc lộ bí mật, chuyển quy trình incident chuyên biệt.

Ghi người nhận bàn giao, mốc thời gian, evidence và phép thử đã thực hiện để nhóm sau không lặp lại thử nghiệm nguy hiểm.

## 14. Năm ca chẩn đoán liên tầng

### 14.1. Ca A — Sau deploy, ALB 503 và Pod vẫn Ready

**Triệu chứng:** sau deployment mới, API `/api/orders` trả 503; Kubernetes hiển thị ba Pod `Running/Ready`.

**Cây suy luận:**

1. ALB access log có request, loại trừ một số lỗi DNS.
2. Xem ALB path rule/server group; một route mới có thể không match URL.
3. Kiểm tra Service có Endpoints/EndpointSlices không.
4. Đối chiếu `selector` của Service với labels pod.
5. Nếu endpoint rỗng, không cần thay RDS whitelist hay mở port Internet.
6. So manifest revision trước/sau từ GitOps/CI.

**Nguyên nhân minh họa:** Service selector đổi thành `app=orders` nhưng Pod label vẫn là `app=orders-api` nên Service không có endpoint. Khắc phục bằng manifest/pipeline được phép; verify EndpointSlice, healthy backend và external request.

### 14.2. Ca B — ALB 504 nhưng RDS query rất nhanh

**Triệu chứng:** p95 API tăng lên 10 giây; 504 ngắt quãng, nhưng RDS slow query log hầu như không thấy SQL chậm.

~~~text
ALB upstream duration: cao
Spring service duration: cao
SQL execution: thấp khi query chạy được
Hikari active: bằng maximumPoolSize
Hikari pending: tăng mạnh
~~~

**Giả thuyết:** request **chờ lấy connection pool** chứ không phải SQL execution chậm. Kiểm tra thread dump, transaction duration, connection leak, số Pod và DB max connections. Chỉ tăng pool sau khi đã chứng minh RDS còn capacity và tác động đã được đánh giá.

### 14.3. Ca C — ACK ImagePullBackOff sau khi CI báo xanh

CI build/push ACR thành công nhưng Pod mới chưa chạy. Event `Failed to pull image ... denied` hoặc `lookup registry ... no such host`.

- Image tag/digest có tồn tại không?
- `denied` nghiêng về pull permission/secret/credential helper.
- `no such host` nghiêng về hostname/DNS.
- `i/o timeout` nghiêng về route/egress.
- Repo Enterprise/Personal Edition và phương thức pull có tương thích ACK không?

Sửa image URI hoặc quyền pull trong phạm vi sandbox; **không chuyển ACR thành public**. Sau sửa, verify pod Ready và traffic qua Service/Ingress.

### 14.4. Ca D — RDS lỗi sau rotate credential

Một nhóm Pod mới trả authentication error, Pod cũ còn hoạt động.

1. DNS và TCP OK trên cả hai nhóm nên ít khả năng là lỗi network chung.
2. SQL error là authentication failure, không phải TCP timeout.
3. So secret version/refresh/cách inject giữa Pod mới và cũ, không in plaintext.
4. Xác minh user DB/privileges, Hikari pool có giữ connection cũ không.
5. Đối chiếu rotate mode, tránh rollback password khi dịch vụ khác đã dùng secret mới.

Khắc phục cơ chế secret refresh/restart theo runbook, test login/query trên sandbox rồi theo dõi error rate. Không cấp admin DB cho ứng dụng để "thử".

### 14.5. Ca E — OSS 403 sau khi sửa RAM policy

Java API tạo presigned URL nhưng browser GET object nhận HTTP 403.

1. Thu OSS error code và RequestId, tránh suy chỉ từ 403.
2. Xác định chủ thể **PutObject**, **GetObject** và principal ký URL.
3. Xem HTTP method, URL expiry, header signing, bucket/key/region.
4. Kiểm tra bucket policy, RAM, KMS hoặc restriction; đối chiếu thay đổi qua audit.
5. Nếu browser báo CORS thay vì HTTP access error thực, kiểm tra OPTIONS preflight và Origin.

Chỉ sửa policy/URL generator tối thiểu theo phê duyệt; không bật ACL public-read.

## 15. Bài thực hành: thiết kế và chạy cây chẩn đoán

### 15.1. Môi trường lab

Dùng **sandbox** không chứa dữ liệu production:

- Một ALB hoặc HTTP endpoint test dẫn tới Spring Boot demo trên ECS/ACK tùy tài nguyên sẵn có.
- Ứng dụng có `/actuator/health/readiness`, `/version` và một API đọc đơn giản `/api/items`.
- SLS hoặc hệ logging có field `trace_id`, `request_id`, `status`, `duration_ms`.
- Quyền chỉ đọc tới logs/metrics; quyền chỉnh cấu hình chỉ dùng trong lab.
- Dashboard success rate, p95 latency và healthy backends.

Nếu không có ngân sách ACK/RDS/OSS, có thể dùng tình huống giả lập và log mẫu; **phải ghi rõ phần nào không được kiểm chứng trên cloud thật**.

### 15.2. Kịch bản 1 — Health check sai

1. Ghi baseline: ALB backend healthy, `/version` và readiness trả đúng.
2. Trên ALB **lab**, đổi health check path sang một đường không tồn tại; ghi change ID.
3. Quan sát health check failure/request errors và timestamp.
4. Theo cây B: port vẫn listen, direct backend readiness OK nhưng probe ALB 404.
5. Kết luận lỗi ở health check config, không phải JVM.
6. Phục hồi path đúng, đợi health status cập nhật rồi thử lại từ client.

Không thử trên ALB production. Nếu tất cả backend unhealthy, lưu ý cơ chế fail-open khi đánh giá request routing.

### 15.3. Kịch bản 2 — Pod không pull được image

1. Trên namespace sandbox, tạo workload demo dùng tag image không tồn tại.
2. Chạy `kubectl describe pod`, đọc Events và mã lỗi.
3. Rẽ nhánh ACK: Image URL/tag, ACR, DNS/credential/egress.
4. Đổi lại image hợp lệ, kiểm tra Ready và EndpointSlice.
5. Xác minh end-to-end nếu có Service/Ingress.

Không tắt credential helper/NetworkPolicy của production để tạo lỗi.

### 15.4. Kịch bản 3 — Java timeout hoặc auth DB lỗi

1. Dùng DB sandbox hoặc dependency mô phỏng delay; không chặn RDS production.
2. Thu trace/request ID; xem thời gian connection acquisition và SQL execution.
3. Tạo một tình huống auth error bằng credential **test** không hợp lệ, không rotate password thật.
4. Dùng cây RDS để phân biệt DNS/TCP với auth error.
5. Phục hồi config, verify health, query đọc và error rate.

### 15.5. Bảng ghi bằng chứng

| Bước | Giả thuyết | Phép thử ít tác động | Nếu đúng sẽ thấy | Quan sát thực | Quyết định |
| --- | --- | --- | --- | --- | --- |
| 1 | DNS lỗi | `dig` từ client | NXDOMAIN | ... | Giữ/bác bỏ |
| 2 | ALB không tới app | Access log + health | Upstream rỗng/unhealthy | ... | Giữ/bác bỏ |
| 3 | Java chưa ready | `curl` nội bộ + logs | Readiness fail | ... | Giữ/bác bỏ |
| 4 | RDS timeout | TCP + RDS event | Network/failover issue | ... | Giữ/bác bỏ |
| 5 | Fix đã phục hồi | Synthetic GET + SLI | 2xx và p95 đạt | ... | Nghiệm thu |

Yêu cầu tối thiểu có **ít nhất một giả thuyết bị bác bỏ bằng phép thử** để chứng minh người học làm chẩn đoán thay vì chỉ đoán trúng.

### 15.6. Tiêu chí nghiệm thu

- [ ] Có scope, môi trường, account/region/namespace và người phụ trách.
- [ ] Cây quyết định có ít nhất năm lớp từ client tới dependency.
- [ ] Mỗi nhánh có phép thử và điều kiện PASS/FAIL rõ ràng.
- [ ] Có log/trace/request ID và timeline cho từng kịch bản.
- [ ] Không nới RAM/SG/RDS whitelist/OSS ACL bừa bãi.
- [ ] Chỉ thử lỗi trong sandbox, phục hồi cấu hình sau lab.
- [ ] Đã verify từ endpoint client, không chỉ process local.
- [ ] Thu error rate/latency/trạng thái app và tác động dữ liệu.
- [ ] Báo cáo có root cause, contributing factors và cải tiến runbook.
- [ ] Bằng chứng đã che secrets/PII.

## 16. Các sai lầm làm chẩn đoán kéo dài

| Sai lầm | Vì sao nguy hiểm | Hành động đúng |
| --- | --- | --- |
| Coi triệu chứng là nguyên nhân | "504 nghĩa là ALB hỏng" | So upstream status và trace downstream |
| Restart mọi Pod/ECS khi chưa thu log | Mất dấu vết, tăng downtime | Capture evidence trước; mitigation có chủ đích |
| Mở RDS whitelist toàn Internet | Mở rộng rủi ro tấn công | Xác minh IP nguồn, cấp quyền tối thiểu |
| Bật OSS public ACL xử lý 403 | Có thể làm lộ object | Dùng ErrorCode/RequestId/principal |
| Dùng `curl -k` và kết luận HTTPS an toàn | Bỏ qua certificate validation | Sửa TLS chain/SNI đúng |
| Chỉ xem CPU trung bình | Không thấy pool wait, lock, GC | Trace và saturation metrics |
| Không phân biệt ALB client/upstream status | Điều tra nhầm lớp | Đọc access log có correlation |
| Coi Pod Running là Ready | Bỏ qua probes và Service endpoints | Readiness + synthetic request |
| SLS query 0 mà không kiểm index/time | Kết luận log không tồn tại | Xem Logstore, ingestion, index |
| Gắn lỗi với deploy gần nhất ngay | Tương quan không luôn là nhân quả | Phép thử phản chứng, so healthy/broken |
| Tăng timeout không giới hạn | Làm cạn thread/connection lâu hơn | Đo critical path, deadline end-to-end |
| Retry mọi POST sau timeout | Có thể xử lý ghi trùng | Idempotency và kiểm tra kết quả |
| Dùng admin role khi test API | Che lỗi quyền và tạo rủi ro | Test bằng identity runtime thật |
| Fix rồi chỉ thử localhost | DNS/ALB/client vẫn có thể lỗi | Synthetic test + SLO |
| Không có owner cho từng lớp | Bàn giao lòng vòng | Ranh giới ownership và incident timeline |

## 17. Checklist trực ca

- [ ] Có incident ID, impact, SEV, thời gian UTC và phạm vi đúng.
- [ ] Đã ghi request ID/trace ID, app release và thay đổi gần nhất.
- [ ] Tái hiện từ client và một điểm kiểm tra độc lập.
- [ ] Phân biệt DNS/TLS/connection với HTTP response.
- [ ] Với ALB 502/503/504 đã so `status`, `upstream_status` và timing.
- [ ] Listener/rule/server group/health path/Host/port đã được đối chiếu.
- [ ] VPC/security group/route/RDS whitelist theo đúng đường đi.
- [ ] ECS/ACK/SAE có bằng chứng instance/Pod/agent/deploy/readiness.
- [ ] Java logs/ARMS xác định nơi phát sinh exception hoặc độ trễ.
- [ ] RDS/OSS/Tair/MQ được kiểm tra bằng mã lỗi và principal đúng.
- [ ] Có CloudMonitor/SLS/ActionTrail khi phù hợp, timestamp đã chuẩn hóa.
- [ ] Có giả thuyết và phép thử xác nhận/bác bỏ.
- [ ] Không thay cấu hình quyền, mạng hay dữ liệu khi chưa đánh giá rủi ro.
- [ ] Mitigation và rollback tương thích với dữ liệu/schema hiện tại.
- [ ] Sau sửa verify end-to-end, error rate, latency và nghiệp vụ.
- [ ] Incident report có root cause, contributing factors và action owner.

## 18. Câu hỏi tự kiểm tra

1. Vì sao HTTP 504 không đủ để kết luận ALB có lỗi?
2. `dig` trả kết quả DNS nhưng `curl` timeout, nên kiểm tra lớp nào?
3. Phân biệt `status` và `upstream_status` trong ALB access log.
4. Tại sao backend Unhealthy không chắc chắn có nghĩa ALB không gửi request khi tất cả backend đều Unhealthy?
5. Pod `Pending` và `ImagePullBackOff` khác nhau về nhánh chẩn đoán thế nào?
6. Pod Ready nhưng Service không có EndpointSlice: nên kiểm tra gì?
7. Khi ECS SSH timeout, vì sao không nên mở 22 từ `0.0.0.0/0`?
8. TCP connect RDS thành công đã chứng minh JDBC user, TLS và SQL hoạt động chưa?
9. Hikari pending cao nhưng SQL execution nhanh gợi ý gì?
10. Vì sao không pin IP đã resolve của RDS thay cho endpoint?
11. OSS 403 cần bằng chứng nào ngoài HTTP status?
12. Lỗi CORS trong browser có luôn tái hiện bằng `curl GET` không?
13. Khi SLS query ra 0, các nguyên nhân có thể là gì?
14. Vì sao retry request tạo đơn sau timeout mà không có idempotency key nguy hiểm?
15. Với SEV-1, ưu tiên mitigation an toàn hay root cause hoàn hảo?
16. ActionTrail và ARMS cung cấp hai loại thông tin khác nhau nào?
17. SAE publish thành công nhưng app chưa Ready: phải xem trạng thái gì?
18. Chỉ thử `curl localhost` thành công có đủ đóng incident không?

**Gợi ý:** (1) 504 có thể do app/downstream chậm. (2) TCP/TLS/route/firewall. (3) Client response và backend response. (4) ALB có hành vi fail-open theo điều kiện. (5) Scheduling và image pull. (6) Selector/labels/targetPort. (7) Tăng bề mặt tấn công; dùng Workbench/diagnostics và giới hạn IP. (8) Chưa. (9) Pool wait/leak/concurrency. (10) Failover thay IP. (11) OSS ErrorCode/RequestId/role/policy/KMS/key. (12) Không, xem OPTIONS/Origin. (13) Time range/project/Logstore/index/ingestion. (14) Transaction có thể đã commit. (15) Mitigation an toàn, song song giữ bằng chứng. (16) Audit API và traces ứng dụng. (17) Application/change order/health. (18) Chưa, cần client path, metrics và smoke test.

## 19. Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu **sản phẩm, mã lỗi và đường chẩn đoán**. API, tính năng, region và cách hiển thị console có thể thay đổi, nên luôn xác minh theo môi trường đang vận hành.

1. [ALB — Troubleshoot health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors) — path, port, SG, route và backend load.
2. [ALB — Error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description) — 502/503/504, `status` và `upstream_status`.
3. [ALB — Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check) — thresholds, trạng thái và fail-open.
4. [ECS — Troubleshoot SSH connection failures](https://www.alibabacloud.com/help/en/ecs/troubleshooting-guidelines-when-you-cannot-remotely-log-on-to-a-linux-instance-through-ssh) — Workbench, security group và VNC.
5. [ECS — Cloud Assistant execution results](https://www.alibabacloud.com/help/en/ecs/user-guide/check-execution-results-and-troubleshoot-common-issues) — Agent, invocation và errors.
6. [ACK — Troubleshoot pod issues](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/pod-troubleshooting-1) — Pending, ImagePullBackOff và CrashLoopBackOff.
7. [ACK — Pod troubleshooting SOP](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/pod-troubleshooting) — Events và các nhánh chẩn đoán.
8. [RDS MySQL — Troubleshoot connection failures](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-failures-in-connecting-to-an-apsaradb-rds-for-mysql-instance) — VPC, whitelist, DNS.
9. [RDS — Troubleshoot instance connection issues](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-i-fail-to-connect-to-an-apsaradb-rds-instance) — lỗi MySQL và connectivity.
10. [RDS — Diagnose connection issues](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-self-service-diagnostics-feature-for-an-apsaradb-rds-for-mysql-instance) — self-service connectivity.
11. [OSS — Product documentation](https://www.alibabacloud.com/help/en/oss/) — ErrorCode, RAM/bucket policy, signature và RequestId.
12. [SLS — Create indexes](https://www.alibabacloud.com/help/en/sls/create-indexes) — chỉ mục và dữ liệu lịch sử.
13. [SLS — Query and analysis quick start](https://www.alibabacloud.com/help/en/sls/quick-guide-to-query-and-analysis) — index và log search.
14. [CloudMonitor](https://www.alibabacloud.com/help/en/cms/) — metrics và alert.
15. [ARMS](https://www.alibabacloud.com/help/en/arms/) — application tracing.
16. [ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/) — audit API/config changes.
17. [Kubernetes — Debug running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — logs/events và chẩn đoán.
18. [Spring Boot — Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — readiness, liveness và health checks.
