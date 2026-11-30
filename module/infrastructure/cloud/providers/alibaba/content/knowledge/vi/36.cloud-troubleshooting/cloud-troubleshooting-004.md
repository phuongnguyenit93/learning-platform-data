# Load balancer báo backend unhealthy

Một hệ thống đặt hàng **Spring Boot** triển khai trên Alibaba Cloud có ba ECS backend, đặt sau **Application Load Balancer (ALB)**. Ứng dụng vẫn chạy và lệnh `curl localhost:8080` trả HTTP 200, nhưng console ALB hiển thị **Unhealthy** ở server group. Có nhóm vội đổi healthy status codes thành `2xx,3xx,4xx,5xx` hoặc tắt health check để đưa máy vào phục vụ. Cách này có thể khiến backend thực sự lỗi vẫn nhận đơn hàng, làm sự cố nghiêm trọng hơn.

Tình huống tương tự xuất hiện với **Network Load Balancer (NLB)**, **Classic Load Balancer (CLB)** hoặc **ACK ALB Ingress**: sai health check port/path/Host, JVM bind loopback, cấu hình Security Group/iptables, probe đi bằng HTTP vào cổng HTTPS, Pod chưa ready, RDS timeout gây chậm health response, hoặc áp lực CPU/kết nối vượt giới hạn. Muốn xử lý đúng phải tách bốn câu hỏi: **load balancer đang probe cái gì**, **probe có đến đúng backend không**, **backend phản hồi thế nào**, và **trạng thái đó có đại diện cho khả năng phục vụ khách hàng không**.

Bài thuộc chương **Khắc phục sự cố** của module **CLOUD_PROVIDERS_ALIBABA**. Phạm vi module là xây dựng và vận hành ứng dụng trên Alibaba Cloud từ RAM, VPC, ECS, OSS, RDS đến container, serverless, event integration, bảo mật, giám sát và chi phí. Bài tập trung vào quy trình **chẩn đoán, sửa và xác nhận** backend Unhealthy của ALB/NLB/CLB, đặc biệt với Java 17+/Spring Boot 3.x trên ECS và ACK. Các địa chỉ IP, hostname, namespace và ngưỡng trong ví dụ đều **giả định**, chỉ dùng trong sandbox hoặc thay bằng cấu hình đã xác minh của môi trường được phép.

**Quy tắc vận hành:** Không mở cổng backend ra `0.0.0.0/0`, không tắt TLS verification, không coi HTTP 4xx/5xx là healthy chỉ để bảng điều khiển chuyển màu xanh, và không vô hiệu hóa health check trong production để che nguyên nhân.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ALB, NLB, CLB và cách mỗi sản phẩm thực hiện health check ở Layer 4/Layer 7.
2. Đọc trạng thái **Healthy/Unhealthy/Initializing/Disabled**, xác định listener, server group, backend ID, port và failure reason.
3. Giải thích `interval`, `timeout`, `healthy threshold`, `unhealthy threshold`, method, path, Host, protocol và allowed status codes.
4. Hiểu sự khác biệt giữa **Unhealthy** và lỗi phía khách hàng **502/503/504**, đặc biệt hành vi **fail-open khi toàn bộ backend ALB/NLB đều unhealthy**.
5. Kiểm tra đường đi của probe từ load balancer đến private backend IP, gồm VPC/vSwitch, SG, NACL, iptables, route và K8s network.
6. Tái hiện probe thực bằng `curl`, `nc`, `ss`, logs và packet capture có quyền.
7. Tìm lỗi Java/Spring Boot liên quan `server.port`, `server.address`, Actuator `/readyz`/`/livez`, Spring Security, reverse proxy, JDK, CPU/heap, connection pool và thread starvation.
8. Chẩn đoán ACK ALB Ingress annotations, Service selector/targetPort, endpoints, Pod readiness và controller reconciliation.
9. Xây runbook khôi phục an toàn, không biến một lỗi health check thành lỗi truy cập công khai hoặc outage diện rộng.
10. Thiết lập observability, kiểm thử lỗi có kiểm soát, ngưỡng cảnh báo và xác nhận nghiệp vụ sau khi backend Healthy.

## 2. Health check là một giao thức riêng với traffic người dùng

~~~mermaid
flowchart LR
    C["Client qua HTTPS 443"] --> L["ALB HTTPS Listener"]
    L --> R["Forwarding rule / Server group"]
    R --> B1["ECS/ACK Backend A: 8080"]
    R --> B2["ECS/ACK Backend B: 8080"]
    HC["ALB health-check workers"] -. "HTTP HEAD/GET /readyz :8080" .-> B1
    HC -. "HTTP HEAD/GET /readyz :8080" .-> B2
    B1 --> J["Spring Boot"]
    B2 --> J
~~~

**Client → listener** và **health checker → backend** không nhất thiết dùng cùng protocol/port/path:

- Người dùng mở `https://api.example.invalid/orders` qua ALB listener 443.
- ALB có thể **terminate TLS** ở listener rồi nói HTTP tới backend `10.0.1.20:8080`.
- Health check có thể gửi **HTTP GET /readyz** vào port 8080; nó không truy cập URL công khai của client.
- Nếu backend cung cấp HTTPS, phải cấu hình backend protocol/TLS và health-check protocol phù hợp với edition hỗ trợ.
- Nếu check là TCP, nó chỉ chứng minh cổng chấp nhận kết nối, không chứng minh API có thể đặt hàng.
- Nếu một nhóm backend gắn với nhiều rules, trạng thái listener **có thể là tổng hợp**, không chỉ trạng thái server phục vụ route người dùng đang xem.

Do đó việc `curl https://public-domain/` thành công **không bác bỏ** tình trạng một backend cụ thể unhealthy: request có thể được route tới backend khác, hoặc vào một rule khác.

## 3. Phân biệt ALB, NLB, CLB và ACK Ingress

| Thành phần | Lớp và cơ chế phổ biến | Nơi tìm health check | Điểm cần nhớ |
|---|---|---|---|
| **ALB** | L7 HTTP/HTTPS/gRPC, hỗ trợ TCP check tùy edition | ALB → Server Groups → Health Check; Listener → status | Health check thường gắn server group; có status code, Host và path |
| **NLB** | L4 TCP/UDP/TCPSSL theo cấu hình, có TCP/HTTP/UDP probes | NLB → Server Groups/Listeners | NLB dùng Local IP; TCP probe có thể tạo log connection reset |
| **CLB** | Classic L4/L7 listener | CLB → Instances → Listener → Health Check | Listener Error có thể do chỉ **một** backend unhealthy |
| **ACK ALB Ingress** | K8s Ingress controller tạo/đồng bộ ALB rules/server groups | K8s Ingress + Service + EndpointSlice + ALB console | Chỉnh thủ công console có thể bị controller reconcile; annotation quyết định health-check config |
| **Spring Boot Actuator** | App-level health HTTP | `/actuator/health`, `/livez`, `/readyz` theo config | Có thể trả HTTP 200/503 tùy health group, không tự đồng nghĩa LB status |

**Không sử dụng annotation ALB cho NLB/CLB** hoặc lệnh Deployment rollback để chỉnh trực tiếp ALB server group nếu hạ tầng được GitOps/IaC quản lý. Xác định **product, resource owner/controller và Region** trước.

## 4. Một backend được đánh giá Healthy như thế nào?

Với ALB HTTP health check, hệ thống gửi probe theo khoảng thời gian; response phải đến trước timeout và thuộc allowed HTTP codes. Một backend thường chuyển trạng thái sau một **số phép đo liên tiếp**, nhằm tránh bị loại do một gói mạng lỗi tạm thời.

Các field cần ghi lại:

| Field | Ví dụ giả định | Cách gây Unhealthy |
|---|---|---|
| Protocol | `HTTP` | Probe HTTP vào HTTPS-only port → TLS mismatch |
| Method | `HEAD` | App endpoint chỉ hỗ trợ GET → 405 |
| HTTP version | `HTTP1.0`/`HTTP1.1` | Proxy/Host routing xử lý khác |
| Host/domain | `orders.example.invalid` | Backend virtual host khác → 404/403/421 |
| Path | `/readyz` | App expose `/actuator/health` hoặc `/api/health` → 404 |
| Backend port | `8080` | Java bind 8081 hoặc 127.0.0.1 → refused |
| Health-check port | Trống → dùng backend port | Override thành 80 trong khi app ở 8080 |
| Allowed status codes | `http_2xx` | Endpoint trả 301/302/401/503 |
| Response timeout | 5 giây | JVM stalled hoặc dependency làm probe chậm |
| Interval | 2 giây | Giãn quá dài làm phát hiện chậm; quá ngắn tăng tải |
| Healthy/Unhealthy threshold | 3/3 | Flapping nếu backend không ổn định |

Các giá trị 5s, 2s, 3/3 là **default ALB được tài liệu hóa tại 2026** cho nhiều cấu hình, không phải giá trị bắt buộc cho mọi product/edition. Phải xem server group thực và Ingress annotations; không suy từ bảng defaults nếu có template/override.

### 4.1. Healthy không bảo đảm nghiệp vụ đúng

Một endpoint `/health` luôn trả 200 ngay cả khi RDS đang mất kết nối sẽ làm máy Healthy mặc dù `POST /orders` lỗi. Ngược lại, nếu endpoint kiểm tra **mọi** dependency phụ và chỉ một hệ gửi email ngừng hoạt động, nó có thể trả 503 và rút toàn bộ app khỏi traffic dù đặt hàng vẫn hoạt động. Thiết kế check phải phản ánh **khả năng nhận request cho vai trò backend đó**, có timeout rẻ, không gây fan-out/cascading restart.

## 5. Bước đầu khi nhận cảnh báo Unhealthy

Làm các bước **read-only** trước khi đổi config:

1. Xác định **sự cố có thật không**: khách hàng đang gặp 5xx, request timeout hay chỉ listener tổng hợp báo một server unhealthy?
2. Ghi incident UTC/local time, scope dịch vụ, Region, ALB/NLB/CLB ID, listener port, server group ID, backend IDs/private IP/port.
3. Đếm backend **Healthy / Unhealthy / Initializing**, AZ distribution, target weight và thời điểm trạng thái bắt đầu xấu.
4. So sánh timeline với deploy Spring Boot, thay image/probe, security group/IaC change, RDS failover, node scale, certificate rotation.
5. Đọc config check hiện tại: protocol, method, version, Host, path, timeout/interval/threshold, status code.
6. Tái hiện probe tới **đúng backend** từ mạng có thể reach private IP; ghi status/latency và HTTP headers.
7. Kiểm tra listener/server group forwarding rules và số backend **có weight > 0**.
8. Xem logs/metrics: ALB access logs/SLS, Java/NGINX logs, CloudMonitor ECS/ALB, ARMS traces, ACK events.
9. Xác định mức rủi ro khi sửa: một target lỗi hay toàn bộ targets? Có thể giữ traffic qua healthy targets không?
10. Chọn thay đổi nhỏ nhất có căn cứ, canary/verify và lập hồ sơ trước–sau.

Không chạy ngay `systemctl restart` toàn bộ servers hoặc xóa security group rules, vì có thể làm mất evidence hoặc đẩy sự cố rộng hơn.

## 6. Mẫu hình triệu chứng: bắt đầu từ đâu?

| Tình huống | Khả năng cao | Chẩn đoán đầu tiên |
|---|---|---|
| Ngay sau tạo server group, **tất cả Unhealthy** | Sai path/method/port/protocol hoặc SG | So config health check với bind trên backend |
| Chỉ một ECS Unhealthy | Process chết, host firewall, disk/CPU, route | Probe trực tiếp ECS và xem host metrics |
| Sau rollout version mới | Health endpoint đổi, startup chậm, Spring Security | Compare old/new version config và readiness |
| Tất cả ở một AZ Unhealthy | vSwitch/NACL/route/network/ALB node | Scope theo AZ và source Local IP |
| Lúc peak traffic mới Unhealthy | CPU/heap/GC, connection/thread pool, RDS | p95/timeout/queues/FD/cgroup |
| 401/403 | Health endpoint bị auth/WAF/Nginx policy chặn | Kiểm tra security chain và Host/source |
| 404 | Wrong path/context-path/virtual host | HEAD/GET, host và route mapping |
| 405 | HEAD không được handler/proxy chấp nhận | Đổi check sang GET khi endpoint hỗ trợ |
| 301/302 | Chuyển HTTP→HTTPS hoặc redirect login | Xem Location; dùng probe đúng protocol/path |
| 502/503/504 từ client | Có thể khác health-check failure | ALB `status` vs `upstream_status` và target logs |
| K8s Pod Ready nhưng ALB Unhealthy | Hai cơ chế checks khác nhau, port/policy/annotation | Ingress–Service–Endpoints–ALB target |
| Health flapping | Timeout sát ngưỡng, connection leak, probes bị chặn từng node | Nhiều lần đo, timeline và packet capture |

### 6.1. Đừng nhầm listener status với từng backend

ALB có thể tổng hợp listener health status từ **nhiều server groups**: nếu một backend ở một server group unhealthy, trạng thái listener có thể hiển thị Unhealthy dù các backend còn lại đang phục vụ ổn. Với CLB, trạng thái **Error** ở listener cũng có thể bắt nguồn từ một backend; **Initializing** khi hệ thống đang kiểm tra lần đầu, **Disabled** khi health check bị tắt.

Vì vậy phải vào **backend-level health details**, không kết luận “toàn hệ thống down” chỉ từ một ô đỏ.

## 7. Điểm khác biệt rất quan trọng: fail-open khi toàn bộ backend lỗi

ALB và NLB có cơ chế **fail-open / best-effort** được tài liệu hóa: khi **toàn bộ server trong một server group** fail health check, load balancer vẫn có thể **chuyển request tới các backend không khỏe** theo thuật toán chia tải thay vì bỏ toàn bộ traffic. Đây là hành vi bảo toàn cơ hội phục vụ khi health checker có thể sai; nó **không bảo đảm requests thành công**.

Điều này dẫn tới:

- **“Tất cả Unhealthy” không đồng nghĩa chắc chắn ALB trả 503 cho mọi request.**
- Khách hàng có thể thấy 200 ở một số request và 502/504 ở request khác.
- Nếu nhóm chọn “tắt health check để tránh downtime”, có thể chỉ đang **che dấu tình trạng** chứ không giải quyết nguyên nhân.
- Nếu backend không tồn tại, không gắn server group hoặc **weight = 0**, đây là vấn đề cấu hình khác; ALB có thể trả 503 do không có target phù hợp.
- Hành vi của CLB cần đối chiếu product/listener docs, không bê nguyên giả định fail-open ALB sang CLB.

**Lưu ý:** Với ALB, backend weight 0 **không tham gia health check**. Một backend weight 0 xuất hiện trong server group không phải bằng chứng được kiểm tra/đang phục vụ.

## 8. Lệnh xác minh service trên ECS Linux

Chỉ chạy trên ECS được phép, **không sửa cấu hình** khi chưa có change plan.

~~~bash
# 1. Process nào đang lắng nghe cổng 8080?
sudo ss -ltnp | grep ':8080'

# 2. Health endpoint từ chính host:
curl -i --max-time 5 http://127.0.0.1:8080/readyz

# 3. Probe tới private IP của chính ECS (thay đúng địa chỉ):
curl -i --max-time 5 http://10.0.1.20:8080/readyz

# 4. TCP reachability ở host; cần netcat nếu chưa cài:
nc -vz -w 3 10.0.1.20 8080

# 5. Process/service status (nếu chạy qua systemd):
systemctl status order-api --no-pager
journalctl -u order-api -n 100 --no-pager

# 6. Listener và sockets theo process:
sudo ss -s
sudo ss -ant state close-wait | head -30
~~~

Diễn giải:

- `127.0.0.1:8080 OK` nhưng `10.0.1.20:8080 refused` thường do app bind loopback hoặc firewall/routing trên host.
- Cả hai refused: Java chưa start, bind port khác, container port mapping sai hoặc process crash.
- TCP OK nhưng HTTP 404/401/503: lớp application/proxy/route trả lời, không nhất thiết là SG.
- TCP timeout: lọc gói (SG/NACL/iptables), route/return path, congestion hoặc target không trả kịp.
- Nếu chỉ thử từ chính ECS, chưa chứng minh LB source IP được phép; cần test từ **một nguồn trong VPC được phép** và xem packet capture/backend logs theo đúng đường probe.

### 8.1. Phân biệt `server.address` sai

Ví dụ Spring Boot vô tình cấu hình:

~~~yaml
server:
  address: 127.0.0.1
  port: 8080
~~~

Lúc này service chỉ nhận request local loopback; ALB tới private ECS IP có thể bị refused. Trong kiến trúc private backend đúng, có thể bỏ `server.address` để Spring Boot bind theo mặc định tương thích hoặc cấu hình địa chỉ interface phù hợp.

Không sửa bằng cách mở public Internet cho port 8080; chỉ cần ứng dụng lắng nghe trên backend private network và network policy cho phép **đúng LB source**.

## 9. Tái hiện đúng HTTP probe: method, Host, path và version

Một lệnh `curl http://localhost:8080/` đơn giản dễ gây kết luận sai. ALB có thể gửi `HEAD /readyz HTTP/1.0` với Host là **private IP** hoặc domain đã cấu hình.

~~~bash
# Phỏng theo health check cụ thể:
curl -sS -v -I --http1.0 --max-time 5 \
  -H 'Host: orders.example.invalid' \
  http://10.0.1.20:8080/readyz

# Nếu health check method thực là GET:
curl -sS -v --http1.1 --max-time 5 \
  -H 'Host: orders.example.invalid' \
  http://10.0.1.20:8080/readyz

# In status và thời gian đo cho nhiều lần chạy:
curl -sS -o /dev/null -w 'code=%{http_code} time=%{time_total}\n' \
  --max-time 5 http://10.0.1.20:8080/readyz
~~~

Đừng dựa vào method `GET` nếu server group check `HEAD` và proxy/app không hỗ trợ HEAD; ngược lại, nếu muốn chuyển sang GET, phải đảm bảo endpoint **an toàn, idempotent, không ghi dữ liệu**.

### 9.1. Trường hợp virtual host

~~~text
HEAD /readyz HTTP/1.1
Host: 10.0.1.20

HTTP/1.1 404 Not Found
~~~

Nhưng với Host chính xác:

~~~text
HEAD /readyz HTTP/1.1
Host: orders.example.invalid

HTTP/1.1 200 OK
~~~

Đây là dấu hiệu upstream Nginx/Ingress virtual-host routing phụ thuộc `Host`. Cấu hình **Health Check Domain Name** đúng, hoặc tạo health route không phụ thuộc Host khi chính sách cho phép. Không đổi cả listener route production chỉ vì một health check chưa đặt Host.

### 9.2. Khi lỗi HTTP 301/302

Nếu check HTTP 80/8080 bị redirect tới HTTPS, ALB có thể chấp nhận `http_3xx` trong một số cấu hình, nhưng **redirect chỉ chứng minh web server có thể redirect**, không chứng minh backend API đã sẵn sàng. Ưu tiên kiểm tra thẳng **backend path/protocol** trả 200 thay vì mở rộng allowed codes mù quáng.

## 10. Nguồn IP health check: phân biệt ALB đời mới, ALB cũ, NLB, CLB

Đây là điểm dễ khiến sự cố kéo dài vì tài liệu cũ dùng một CIDR cho tất cả LB.

| Product/trạng thái | Nguồn health probe theo docs 2026 | Điều cần kiểm tra |
|---|---|---|
| **Upgraded ALB** | **Local IP** lấy từ **vSwitch CIDR** của ALB | Xem Local IP và vSwitch trên ALB console, cho phép đường private tới backend |
| **Non-upgraded ALB** | Dải reserved `100.64.0.0/10` | Không chặn bằng OS firewall/SG/NACL/custom route |
| **NLB** | **Local IP** của NLB trên VPC, có thể nhiều AZ/nhiều local IP | Xem và xét tất cả Local IP, OS firewall/route/ACL |
| **CLB** | Dải reserved `100.64.0.0/10` cho health checks | Kiểm tra iptables/third-party security, không mặc định cần thêm SG rule theo hướng dẫn CLB |

Các quy tắc trên phụ thuộc **đúng loại LB và phiên bản/upgrade state**. Với **ALB upgraded**, tài liệu xử lý lỗi yêu cầu backend ECS Security Group cho phép traffic từ vSwitch CIDR có Local IP đến port backend/check; với **NLB**, tài liệu thông thường nói không cần tạo ECS SG rule riêng cho health probe nhưng OS firewall/ACL phải cho phép Local IP. Với **CLB**, tài liệu CLB FAQ nói không cần thêm riêng ECS SG rule cho `100.64.0.0/10` nhưng vẫn phải xét host firewalls. **Không trộn quy tắc** giữa các sản phẩm.

Không copy một lệnh `iptables -D` trong runbook mà chưa xác minh rule đang ảnh hưởng và change approval: xóa nhầm firewall rule có thể mở đường truy cập ngoài ý muốn. Dùng **đối tượng/vùng IP tối thiểu theo product docs**, không mở toàn Internet vào backend.

## 11. Đường đi mạng và loại lỗi khi probe không tới server

~~~mermaid
flowchart TD
    LB["LB health-check source IP"] --> ROUTE["VPC/vSwitch/route"]
    ROUTE --> ACL["Network ACL / Security Group"]
    ACL --> HOST["Host firewall: iptables/nftables/firewalld"]
    HOST --> IFACE["ECS private NIC: port listener"]
    IFACE --> PROXY["Nginx/Envoy/Container port"]
    PROXY --> APP["Spring Boot endpoint"]
    APP --> RESP["HTTP status / TCP response"]
    RESP --> RETURN["Return path tới LB"]
~~~

Một quy trình xác định vị trí mất gói:

1. Lấy source IP thực từ ALB/NLB/CLB console và backend private IP; ghi vSwitch/Region/AZ.
2. Xem listener và server group mapping, backend port vs health-check port.
3. Kiểm tra Security Group inbound/outbound, NACL và custom route.
4. Trên ECS xem `ss -ltnp`: port/listening address đúng chưa?
5. Đo từ một probe client **được phép trong VPC**, không chỉ từ local host.
6. Nếu cần, dùng `tcpdump` ngắn hạn theo IP/port, tránh thu payload nhạy cảm.
7. Phân biệt **SYN không tới**, **SYN tới nhưng no SYN-ACK**, **HTTP tới nhưng server trả lỗi**, **response không quay lại**.
8. Nếu có VPN/Express Connect/on-prem backend, kiểm tra return path và asymmetric routing.

### 11.1. Gói tin TCP cho thấy điều gì?

| Quan sát | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Không thấy SYN đến backend | SG/NACL/VPC/route/LB target mapping | Network path và đúng IP |
| SYN đến, server RST | Port không listen, host rejects | Process/container/service binding |
| SYN đến, không SYN-ACK | Host firewall, backlog, kernel, return path | Packet capture/iptables/conntrack |
| TCP bắt tay xong, HTTP 404/401 | Path/Host/security filter | App/proxy |
| TCP bắt tay xong, response 503 | App readiness/dependency | JVM logs/RDS/metrics |
| HTTP 200 tại host nhưng LB Unhealthy | Khác source IP/probe method/Host/port, thresholds | Reproduce exact probe và LB logs |
| SYN/ACK bình thường nhưng request thật 504 | App chậm, upstream timeout hoặc MTU/large payload | Trace/per-request logs |

**Một packet capture trên host cần có quyền** và có thể chứa dữ liệu nhạy cảm. Chỉ capture tối thiểu metadata, time-window ngắn; lưu artifact theo policy, không tự tải lên kênh công khai.

### 11.2. Packet capture tối thiểu

~~~bash
# Chạy có quyền và được phê duyệt, thay source LB IP thật.
# -nn tránh DNS lookup; -c giới hạn số gói; -s 96 hạn chế payload.
sudo tcpdump -nn -s 96 -c 50 \
  'tcp and host 10.0.0.25 and port 8080'

# Không chụp mọi traffic trong thời gian dài;
# nếu không thấy packet, xác minh source IP/port trước.
~~~

Địa chỉ `10.0.0.25` chỉ là ví dụ. Một ALB/NLB có thể nhiều Local IP; lọc một IP không đủ chứng minh **không có probe** từ các IP còn lại.

## 12. Gỡ lỗi Security Group, NACL và firewall mà không giảm bảo mật

Kiểm tra theo thứ tự:

- **Security Group ECS:** inbound theo **source IP/CIDR của LB và port thực**; tránh any-port/any-source. Đảm bảo outbound/return traffic không bị chính sách đặc biệt chặn.
- **VPC NACL:** ACL có thể stateless; cần xét cả chiều đi/về và ephemeral source/destination ports theo thiết kế.
- **Linux firewall:** iptables/nftables/firewalld và security agent/host IDS có thể drop probe.
- **WAF/HTTP firewall:** các rule deny theo IP, rate, User-Agent hoặc hostname có thể chặn HEAD/GET; phân biệt LB→backend với client→LB.
- **Route tables:** custom routes của backend tới dải probe có thể gây asymmetric response; với non-upgraded ALB, kiểm tra route đặc biệt cho `100.64.0.0/10`.
- **Container policies:** Kubernetes NetworkPolicy hoặc CNI security rules phải cho phép traffic từ ALB tới Pods/Nodes theo target mode; đừng assume host SG đã đủ.
- **Nginx/Envoy:** allow/deny, `real_ip`/`X-Forwarded-For` trust, default server và health endpoints.

Không đưa dải `100.64.0.0/10` vào allowlist cho upgraded ALB **chỉ vì một bài blog cũ**; xác minh kiểu instance và Local IP trước.

## 13. Sai protocol HTTP/HTTPS, TLS và gRPC

Một ALB listener có thể là HTTPS 443 nhưng backend chỉ HTTP 8080. **Listener protocol**, **backend protocol** và **health-check protocol** là các thông số khác nhau.

| Listener → backend | Health check | Tình huống |
|---|---|---|
| HTTPS 443 → HTTP 8080 | HTTP `/readyz` 8080 | Hợp lý khi TLS terminate ở ALB và hop backend HTTP được cho phép bởi security design |
| HTTPS 443 → HTTPS 8443 | HTTPS `/readyz` 8443 | Cần edition ALB hỗ trợ HTTPS backend/health check và TLS hợp lệ |
| HTTP 80 → HTTP 8080 | HTTPS 8080 | Sai protocol nếu Java chỉ serve cleartext HTTP |
| HTTPS 443 → HTTP 8080 | TCP 8080 | Chỉ biết port mở, không biết app readiness |
| gRPC backend | gRPC health check với service/status semantics | Cần gRPC health service/protocol/edition tương thích |

**ALB Basic** không hỗ trợ HTTPS backend/HTTPS health check theo product docs; **ALB Standard và WAF-enhanced** có các khả năng tương ứng. Một số chức năng của **ALB Extensible Edition** chỉ hỗ trợ HTTP/TCP health check. Xem matrix edition/Region hiện hành, không suy từ việc listener HTTPS mặc nhiên có backend HTTPS.

### 13.1. Những lỗi dễ lẫn nhau

- `curl http://backend:8443` trả `400 Bad Request` vì server mong TLS.
- `curl https://backend:8080` có lỗi handshake vì port chỉ HTTP.
- HTTPS client→ALB hợp lệ nhưng backend mTLS thiếu client certificate, upstream fail.
- Backend certificate SAN/trust chain sai, nếu mode/proxy thực xác minh certificate thì handshake bị từ chối.
- gRPC app không implement health method, HTTP check vào port gRPC trả 404/405/415.

**Không dùng `curl -k` để kết luận TLS đã ổn**; lệnh đó bỏ qua một phần certificate verification. Với môi trường mTLS/CA riêng, phải dùng đúng CA bundle, SNI/Host và client certificate được cấp quyền.

## 14. Mã HTTP: mỗi mã gợi ý một lớp lỗi

| Response | Giải thích thường gặp | Hành động |
|---|---|---|
| **200** | Endpoint thành công | Vẫn xác nhận source IP/Host và business SLI |
| **204** | Endpoint OK không body | Có thể hợp lệ nếu allowed 2xx |
| **301/302** | Redirect HTTP→HTTPS/login | Kiểm tra Location; ưu tiên health route không redirect |
| **400** | Malformed HTTP/Host/protocol | Kiểm tra HTTP version/headers/port |
| **401** | Authentication required | Health route chưa được permit hoặc LB không có auth |
| **403** | Source IP/WAF/security policy deny | Kiểm tra allowlist theo LB source |
| **404** | Wrong health path/context path/vhost | Reproduce Host/method/path |
| **405** | HEAD/GET method mismatch | Sửa method hoặc handler |
| **429** | App/proxy rate limit | Exempt internal health probe có kiểm soát, tránh bypass security toàn cục |
| **500** | Bug/exception trong endpoint | Java stack traces, dependencies |
| **502** | Proxy/upstream không có response hợp lệ | Nginx/gateway/ALB logs và backend protocol |
| **503** | App Not Ready/maintenance/overload | Đọc readiness dependency/CPU/connection pool |
| **504** | Gateway timeout | Đo latency/network/JVM/RDS; tăng timeout chỉ khi có căn cứ |

**Không cấu hình allowed `http_4xx` hoặc `http_5xx` chỉ để lấy trạng thái Healthy.** ALB docs cảnh báo các mã này có thể làm load balancer tiếp tục gửi traffic tới backend thực sự không đủ điều kiện.

### 14.1. Khi HTTP check trả 405

Nếu endpoint `/readyz` chỉ xử lý `GET`, đổi ALB **Health Check Method** từ `HEAD` sang `GET` (khi policy và product hỗ trợ), thay vì thêm `405` vào success codes. Với Spring MVC, HEAD có thể được framework hỗ trợ gián tiếp cho GET, nhưng proxy/filter hoặc custom handler vẫn có thể xử lý khác; **đo hành vi thực trên đúng port/path**.

## 15. Thiết kế health endpoint Spring Boot đúng vai trò

Spring Boot Actuator có các health groups dành cho **liveness** và **readiness**. Trong môi trường Kubernetes, `liveness` hỏi “process có đang sống đúng?”, `readiness` hỏi “instance có nhận request được không?”. Nếu management server dùng **port khác** app, health HTTP ở management port có thể trả 200 dù main request connector bị lỗi; Spring Boot hỗ trợ map liveness/readiness lên **main application port**.

### 15.1. YAML cho Spring Boot 3.x minh họa

~~~yaml
server:
  port: 8080
  shutdown: graceful

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Với Actuator dependency và Spring Boot version hỗ trợ, `add-additional-paths: true` đặt `/livez` và `/readyz` ở **main server port**. Trong một số cấu hình, `/actuator/health/liveness` và `/actuator/health/readiness` cũng được expose theo rules tương ứng. **Kiểm tra mapping thực tế** bằng `curl`; không assume một path mặc định nếu Actuator chưa được thêm vào build hoặc security/filter đã đổi.

### 15.2. Chọn `/readyz` hay `/livez` cho LB?

- **ALB HTTP health check** nên kiểm tra endpoint **readiness đủ nhẹ và đúng khả năng phục vụ** của instance/backend role.
- **Kubernetes livenessProbe** thường dùng `/livez`, không nên gọi trực tiếp RDS/OSS/third-party API trong liveness để tránh reboot tất cả Pods khi dependency chung down.
- **Kubernetes readinessProbe** thường dùng `/readyz`, có thể thêm indicator cho dependency **thực sự bắt buộc** và được đo với timeout chặt.
- Nếu RDS outage chung khiến mọi Pod trả 503 readiness, ALB/NLB có thể vào fail-open hoặc failover traffic bất thường; phải cân nhắc **circuit breaker, degrade modes, caching, maintenance response và global incident**.
- **Synthetic business monitoring** nằm ngoài health endpoint: kiểm tra orders/DB/OSS/integration để đánh giá trải nghiệm người dùng.

**Đừng ép mọi dependency vào một health endpoint** nếu làm tình trạng xấu lan sang toàn hệ thống; nhưng cũng không trả 200 vô điều kiện khi app chưa thể nhận request.

## 16. Spring Security: health route bị 401 hoặc 403

Trên Spring Boot dùng Spring Security, các filter chain có thể yêu cầu JWT/OIDC session cho mọi request, kể cả ALB probe không gửi Authorization header. Giải pháp là **cho phép đọc một endpoint health giới hạn**, chỉ mở thông tin tối thiểu, kết hợp **network-level restriction** theo LB source.

Ví dụ Spring Security 6, trích đoạn **chỉ minh họa**:

~~~java
@Configuration
@EnableWebSecurity
class WebSecurityConfig {

    @Bean
    SecurityFilterChain appSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/readyz", "/livez").permitAll()
                .requestMatchers(HttpMethod.HEAD, "/readyz", "/livez").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

Cần các imports/dependencies và authentication strategy tương ứng; đây là **đoạn code giảng giải**, không phải file Java hoàn chỉnh. Một ứng dụng không dùng OAuth2 Resource Server không nên copy toàn bộ chain. Với nhiều filter chains hoặc Actuator mappings, kiểm tra **đúng thứ tự chain** và thực tế đường dẫn. Không làm `permitAll()` với `/actuator/env`, `/actuator/configprops`, `/actuator/heapdump`, `/actuator/shutdown` hoặc URL business vì mục đích mở health check.

### 16.1. Đường xử lý trước Spring Security

Nếu Nginx, API gateway hoặc Ingress có allow/deny/auth redirect, request có thể bị **401/403/404 trước khi tới JVM**. So sánh Nginx access logs và Spring logs; nếu JVM hoàn toàn không thấy probe, đừng chỉnh mỗi SecurityFilterChain rồi kỳ vọng giải quyết được.

## 17. Java overload: service còn chạy nhưng health timeout

ALB báo Unhealthy sau thời gian hoạt động lâu hoặc trong giờ peak thường có liên hệ với resource exhaustion:

| Tín hiệu | Nguyên nhân có thể | Bằng chứng |
|---|---|---|
| CPU 95–100% liên tục | Hot loop, GC, mã hóa, quá tải | ECS/ACK CPU, JVM profiles |
| Memory near limit/OOMKilled | Heap/off-heap/direct buffers, memory leak | Container events, GC, heap |
| Thread pool hết worker | Slow controller, blocking I/O, thread leak | Thread dump, Tomcat metrics |
| Hikari pending tăng | RDS pool saturation, slow queries/leaked connections | Hikari metrics, RDS max connections |
| `CLOSE_WAIT` tăng đều | Ứng dụng chưa đóng sockets khi peer đã đóng | `ss`/socket owners, code review |
| TCP SYN backlog drops | Listen backlog/cpu overloaded | `netstat -s`, `ss -s` |
| Disk I/O 100% | Logs/swap/temp files, disk full | `iostat`, disk usage |
| Probe timeout khi deploy | Cold start, class initialization, schema migration | Startup logs, readiness timeline |
| Nginx trả 502 | Java upstream crash hoặc Nginx config sai | Nginx error log + Java log |

### 17.1. Lệnh read-only cần biết

~~~bash
# Cần quyền shell, công cụ có thể chưa được cài trên image tối giản.
uptime
free -h
df -h
top -b -n 1 | head -25
ss -s
ss -tan state close-wait | head -30
netstat -s 2>/dev/null | grep -i -E 'listen|drop|overflow' | head

# Chỉ với Java process hợp lệ, có JDK tools:
jcmd <JAVA_PID> Thread.print > /tmp/order-api-thread-dump.txt
~~~

Lệnh dump threads có thể chứa tên request/URI nhạy cảm; lưu nội bộ và bảo vệ quyền đọc file. Không tạo dump hàng loạt ngay khi JVM thiếu disk/CPU. Nếu chạy container, `jcmd` có thể không nằm trong JRE image; dùng ARMS JVM instrumentation/diagnostic mechanism được phép.

### 17.2. Không chữa timeout bằng tăng check timeout vô hạn

Tăng timeout từ 5 lên 60 giây có thể giảm false negatives khi khởi động, nhưng cũng **kéo dài thời gian nhận diện server thật sự hỏng**. Cần xem phân phối response time của **health endpoint**, JVM GC, RDS pool wait và network; chỉ đổi ngưỡng sau khi hiểu nguyên nhân.

## 18. NLB: TCP/UDP check và Connection reset by peer

NLB khác ALB HTTP:

- **TCP check** xác nhận backend có port TCP đáp ứng; không thể kiểm tra controller/business readiness.
- **HTTP check** dùng HEAD/GET trên port/path tương ứng cho TCP listeners theo cấu hình.
- **UDP checks** có cách đánh giá dựa trên ICMP và UDP probe hoặc custom response; không kiểm tra như TCP.
- NLB sử dụng **Local IP**; phải xét tất cả Local IP across AZ và firewall routes.
- Khi **all backends unhealthy**, NLB có thể vào **best-effort mode** tiếp tục forward.
- Một NLB TCP health check có thể handshake rồi gửi **RST**; backend logs xuất hiện `Connection reset by peer` **chưa chắc là lỗi ứng dụng** nếu tương quan với probe. Không được bỏ qua mọi reset vì người dùng thật vẫn có thể gặp reset.

### 18.1. Khi TCP check Healthy nhưng Java API lỗi

Có thể Tomcat socket vẫn mở nhưng worker threads kẹt, DB pool cạn hoặc application chỉ trả 500. Với hệ HTTP trên NLB, cân nhắc health check HTTP thay cho TCP nếu service/protocol hỗ trợ; nếu cần kiểm tra đầy đủ phải kết hợp **synthetic tests/SLIs** độc lập.

## 19. CLB: trạng thái listener và nguồn probe cũ

Với CLB, trạng thái listener thường được thể hiện bằng **Healthy, Error, Initializing, Disabled**. `Error` không luôn có nghĩa tất cả backends down: vào listener chi tiết để xem backend/port/failure reason. CLB health checks dùng nguồn reserved `100.64.0.0/10`; một số security software/iptables trên ECS có thể chặn dù cấu hình SG nhìn có vẻ hợp lệ.

Theo tài liệu CLB, tần suất health checks có thể cao hơn trực giác vì cluster có nhiều node kiểm tra. Không tắt health check chỉ vì access log có nhiều GET/HEAD; lọc/phân loại health probes trong SLS để giảm nhiễu, nhưng vẫn giữ metrics tổng đủ phát hiện lỗi.

### 19.1. Diagnostics không thay thế capture ở thời điểm sự cố

Công cụ **CLB instance diagnostics** kiểm tra một time window gần đây (theo docs có giới hạn khoảng 15 phút vừa qua); chạy sau khi sự cố đã phục hồi lâu có thể bỏ lỡ nguyên nhân. Phần **further diagnostics** còn có giới hạn OS hỗ trợ. Ghi timestamp và log ngay khi sự cố xảy ra, không chỉ chạy diagnostics nhiều giờ sau.

## 20. ACK ALB Ingress: có hai lớp đánh giá health độc lập

Với ACK:

~~~mermaid
flowchart LR
    LB["Alibaba Cloud ALB"] --> SG["ALB target group"]
    SG --> ENDP["Pod IP hoặc Node target:port"]
    INGRESS["K8s Ingress + annotations"] --> CTRL["ALB Ingress Controller"]
    CTRL --> LB
    SERVICE["K8s Service selector/port/targetPort"] --> ENDP
    DEPLOY["Deployment/Pods + readinessProbe"] --> SERVICE
    ENDP --> JAVA["Spring Boot /readyz"]
~~~

Cần xác định **mục tiêu thực trong server group** theo controller/mode (Pod IP hoặc node/backend). Pod Ready không chứng minh **ALB health check** thông suốt; ALB có thể probe tới wrong target port, path, Host hoặc bị NetworkPolicy/SG chặn. Ngược lại, ALB thấy target TCP healthy chưa chắc Kubernetes Pod Ready.

### 20.1. Một điểm khác biệt của defaults

- Với **ALB server groups tự tạo qua console/API**, health check thông thường **được bật theo mặc định**.
- Trong **ACK ALB Ingress annotations**, tài liệu cấu hình liệt kê `alb.ingress.kubernetes.io/healthcheck-enabled` có **default "false"**. Khi cần chủ động dùng health checks cho Ingress-managed server group, hãy khai báo `"true"` và kiểm tra resource thực sau reconciliation.

Không suy từ defaults của product console sang defaults của Ingress controller.

### 20.2. Ví dụ Ingress có health check riêng

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: order-api
  namespace: shop-prod
  annotations:
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-path: "/readyz"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-httpversion: "HTTP1.1"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-code: "http_2xx"
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: "5"
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "2"
    alb.ingress.kubernetes.io/healthy-threshold-count: "3"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "3"
spec:
  ingressClassName: alb
  rules:
    - host: orders.example.invalid
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: order-api
                port:
                  number: 80
~~~

**Điều kiện:** ALB Ingress controller/AlbConfig và Service `order-api` đã tồn tại, có Cluster/IngressClass và đích đăng ký đúng. Ví dụ chỉ là cấu hình chức năng health check; không gồm TLS listener/certificate, AlbConfig, Security Group, Namespace provisioning, HPA, NetworkPolicy. Annotation `healthcheck-code` được tài liệu hiện hành ưu tiên nếu đồng thời có `healthcheck-httpcode`; tránh khai cả hai gây khó debug.

### 20.3. Service port và targetPort

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: shop-prod
spec:
  selector:
    app: order-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Giải thích:
- Ingress trỏ tới **Service port 80**, không nhất thiết trực tiếp port Pod.
- Service định tuyến đến **container target port 8080** khi EndpointSlice/pod selector phù hợp.
- ALB server group hiển thị port/target dựa trên cách controller đăng ký backend; phải xem **server group target thật** thay vì tự giả định “health check phải là 80”.
- Nếu Service `selector` sai, **Endpoints rỗng** dù Pods Running.
- Nếu `targetPort` sai, K8s có EndpointSlice nhưng app không listen cổng đích.

### 20.4. Các lệnh kiểm tra ACK có kiểm soát

~~~bash
# Chỉ chạy với kubeconfig có quyền đối với namespace của mình.
kubectl -n shop-prod get ingress order-api -o wide
kubectl -n shop-prod describe ingress order-api
kubectl -n shop-prod get svc order-api -o wide
kubectl -n shop-prod get endpointslices -l kubernetes.io/service-name=order-api
kubectl -n shop-prod get pods -l app=order-api -o wide
kubectl -n shop-prod describe deployment order-api
kubectl -n shop-prod get events --sort-by=.lastTimestamp | tail -30
~~~

Nếu Pod Ready nhưng ALB Unhealthy, ưu tiên kiểm tra **Ingress annotations → Service port/targetPort → server group targets → health path/source IP/network**. Nếu cả Pods NotReady và ALB Unhealthy, bắt đầu từ **Spring Boot readiness, startup logs/CrashLoop, image pull, resource limits, DB connectivity**.

Không chỉnh trực tiếp ALB console rồi quên cập nhật Ingress YAML: controller có thể reconcile đổi ngược, khiến health flapping.

## 21. Liveness, readiness, ALB health và synthetic tests phải bổ sung nhau

| Cơ chế | Đối tượng kiểm tra | Mục đích | Nếu cấu hình sai |
|---|---|---|---|
| K8s `startupProbe` | Pod/container | Cho JVM đủ thời gian khởi tạo | Pod restart loop vì cold start |
| K8s `livenessProbe` | Pod/container | Restart process kẹt/không phục hồi | Dependency down khiến toàn bộ Pod bị restart |
| K8s `readinessProbe` | Pod/container | Không đưa NotReady Pod vào K8s Service | Health quá chặt → 0 endpoints |
| **ALB health check** | LB backend target | Không gửi request mới tới backend lỗi khi còn healthy targets | Sai path/Host → rút nhầm backend |
| **Synthetic business monitor** | End-to-end user journey | Phát hiện lỗi RDS/OSS/order dù probe 200 | Tạo giao dịch thật nếu test sai |

Một design hợp lý với Spring Boot:
1. `/livez`: chỉ health nội bộ, tránh dependency chung.
2. `/readyz`: kiểm tra app chấp nhận requests, có thể đánh giá **critical dependencies** theo budget.
3. ALB check `GET /readyz` trên main server port nếu phù hợp.
4. Synthetic order/invoice test chạy ở tầng monitoring với tenant và idempotency key giả, không tạo payment thật.
5. SLI/alerts theo ALB, ARMS và RDS để biết nguyên nhân khi một layer xấu.

## 22. Lỗi 502/503/504 từ client: không đồng nghĩa backend health

### 22.1. ALB access logs giúp phân biệt

Trong ALB access logs gửi tới **Simple Log Service (SLS)**, so:

- `status`: HTTP code ALB trả về client.
- `upstream_status`: code backend trả về (nếu có).
- Các fields về request/target/time/host/path giúp xác định route; schema cụ thể tùy product/log version.

| `status` | `upstream_status` | Hướng suy luận |
|---|---|---|
| 502 | 502 | Backend Nginx/gateway có thể trực tiếp trả 502; xem app upstream |
| 502 | `-`/rỗng | ALB không nhận response hợp lệ, kiểm tra TCP/protocol/reset/timeout |
| 503 | 503 | Backend có thể trực tiếp trả 503 |
| 503 | `-` | ALB không forward: có thể QPS limit, empty/weight-0 target group hoặc unmatched route |
| 504 | `-`/khác | Backend chậm/timeout/network, cần trace và request timing |
| 200 | 200 | Request này thành công; backend khác vẫn có thể Unhealthy |

**Không kết luận từ status code duy nhất.** Một 503 client có thể đến từ ALB QPS throttling chứ không phải health status. Theo ALB docs, response header `ALB-QPS-Limited: Limited` gợi ý throttling; default forwarding rule của ALB Ingress có thể trỏ tới server group rỗng khi Host/path không match và trả 503.

### 22.2. Tại sao ALB ingress default rule gây 503?

Khi request không khớp domain/path Ingress, controller có thể dùng **default forwarding rule** có server group rỗng. Request bị trả 503 dù group ứng dụng chính Healthy. Cần test **đúng Host header và path**, không xóa default rule hoặc mở port để “khắc phục”. Nếu ALB báo Unhealthy cho group riêng, đó lại là một vấn đề khác cần tra server group.

### 22.3. Health 200 nhưng request 502

ALB health check ngắn, request thực có headers/body lớn, HTTP keep-alive, upload OSS hay DB call dài. Những lỗi có thể bỏ sót:

- Backend accept health request nhưng **connection pool đã đầy** khi xử lý order.
- Header/HTTP response malformed ở các routes khác.
- MTU/fragmentation chỉ ảnh hưởng payload lớn.
- Per-route auth/WAF/third-party connection timeout.
- ALB backend protocol mismatch ở một server group khác.
- Một target sai, còn target khác vẫn Healthy; request phân bố không đều.

Vì thế **health check và client SLI** phải được giám sát song song.

## 23. Log và metrics nào giúp rút ngắn MTTR?

| Nguồn | Tín hiệu cần lấy | Mục đích |
|---|---|---|
| ALB server group/Listener | Healthy/Unhealthy counts, reason, target ID, weight, check config | Biết health status thật |
| ALB access logs trong SLS | `status`, `upstream_status`, path, host, target, latency | Xác định 5xx do ALB hay backend |
| ALB CloudMonitor | QPS, 4xx/5xx, backend response time, connections | Xác nhận ảnh hưởng khách hàng |
| ECS CloudMonitor | CPU, memory, disk IOPS, network, instance status | Detect overload/host failures |
| ARMS Java application | Controller latency/error, JVM heap/GC, Hikari/dependencies, traces | Detect app cause |
| SLS Java structured logs | `requestId`, `traceId`, `releaseVersion`, exception, health path | Correlate deployment và lỗi |
| ACK events | Pod NotReady/CrashLoopBackOff, scheduling, image pull, OOMKilled | Detect K8s-specific failures |
| NIS diagnostics | Instance/network/health-check diagnostic summary | Hỗ trợ định vị cấu hình |

### 23.1. Structured logs Java tối thiểu

~~~json
{
  "service": "order-api",
  "environment": "prod",
  "releaseVersion": "2026.11.29-rc1",
  "requestId": "test-0001",
  "traceId": "trace-example",
  "path": "/readyz",
  "method": "GET",
  "status": 503,
  "durationMs": 1245,
  "healthGroup": "readiness",
  "errorCode": "READINESS_FAILED",
  "backendId": "ecs-example",
  "timestamp": "2026-11-29T08:00:00Z"
}
~~~

Đây là schema nội bộ minh họa, không phải ALB/SLS log format bắt buộc. Không log Authorization header, credentials, session token, database password hay thông tin người dùng. Với health probes số lượng lớn, có thể giảm log chi tiết thành metrics tổng hợp hoặc sampling, nhưng không làm mất tín hiệu về flapping.

### 23.2. Health check tần suất cao không mặc nhiên là DDoS

ALB/NLB/CLB dùng nhiều forwarding nodes thực hiện checks độc lập. Một cấu hình interval 5s không nhất thiết tương đương chính xác một request/5s **trên một backend**, vì nhiều nodes có thể gửi probes song song. Đừng chặn toàn bộ source LB chỉ vì access log nhiều HEAD/GET; điều đó có thể tự làm backend Unhealthy.

## 24. Tối ưu timeout/interval/threshold theo SLO

Mô hình gần đúng để hiểu độ trễ phát hiện:

\[
T_{\mathrm{detect}} \approx N_{\mathrm{fail}} \times I
\]

Với unhealthy threshold `N_fail = 3` và interval `I = 2s`, thời gian từ sau một phép đo thành công tới ba phép thất bại có thể vào khoảng **4–6 giây cộng timeout/jitter và scheduling**, không phải SLA cứng 6 giây. Nếu probe timeout 5s, các request có thể trùng lặp hoặc timing thay đổi theo số nodes/implementation.

### 24.1. Trade-off

- **Interval nhỏ**: phát hiện nhanh hơn, tăng probe QPS và sensitivity.
- **Timeout nhỏ**: dễ loại server chậm thoáng qua; phải dựa vào p99 health response và network.
- **Unhealthy threshold thấp**: loại target nhanh nhưng flapping khi jitter.
- **Healthy threshold cao**: phục hồi traffic chậm hơn nhưng tránh đưa server chưa ổn định vào.
- **Health protocol TCP**: ít tốn app CPU nhưng bỏ sót HTTP/application failures.
- **L7 /readyz**: sát khả năng phục vụ hơn nhưng chịu ảnh hưởng app/security/dependency.

Khuyến nghị chỉ chỉnh từng biến có evidence, tránh vừa tăng timeout vừa mở 5xx allowed codes và tắt checks: khi đó không thể xác định thay đổi nào thật sự hiệu quả.

## 25. Flowchart chẩn đoán theo lớp

~~~mermaid
flowchart TD
    A["ALB/NLB/CLB báo backend Unhealthy"] --> B{"Có đúng backend ID/port/group?"}
    B -->|"Không"| B1["Sửa registration/Ingress/Service mapping"]
    B -->|"Có"| C{"Local service listen ở private IP:port?"}
    C -->|"Không"| C1["Sửa process, port, bind, container mapping"]
    C -->|"Có"| D{"Probe source có tới backend?"}
    D -->|"Không"| D1["Kiểm tra LB Local IP, VPC, SG, ACL, route"]
    D -->|"Có"| E{"HTTP/TCP response đúng kỳ vọng?"}
    E -->|"Không"| E1["Kiểm tra protocol, method, Host, path, auth, TLS"]
    E -->|"Có"| F{"Status code/time trong ngưỡng?"}
    F -->|"Không"| F1["Kiểm tra JVM/RDS/pool/load/threshold"]
    F -->|"Có"| G["Đọc LB per-target health + wait thresholds"]
    G --> H{"Healthy và business SLI đạt?"}
    H -->|"Không"| I["ALB access log vs upstream + incident"]
    H -->|"Có"| J["Xác nhận + postmortem + guardrails"]
~~~

Quy trình nên **đi từ quan sát rẻ nhất đến hành động thay đổi**, tránh xóa/recreate ALB khi lỗi chỉ là `/readyz` bị 401.

## 26. Runbook ứng cứu theo mức nghiêm trọng

### Mức 1 — Một backend Unhealthy, còn backend Healthy

1. Xác minh traffic đã được chuyển sang backends khỏe, client 5xx có tăng không.
2. Ghi target, AZ, release, group, status và thời điểm.
3. Test trực tiếp target: bind, port, check method/Host/path, JVM health.
4. Nếu app lỗi riêng, đưa target ra khỏi vòng hoạt động theo runbook/controller; không sửa server group bằng tay nếu IaC/Ingress quản lý.
5. Sửa nguyên nhân trên một target/canary; chờ đủ healthy threshold.
6. Kiểm tra traffic, latency và logs khi target được đưa lại vào phục vụ.
7. Không xóa disk/data hoặc reset RDS vì một health endpoint sai.

### Mức 2 — Tất cả backend trong một group Unhealthy

1. Kích hoạt incident nếu có client impact; xem **fail-open** có khiến requests vẫn đi vào backend lỗi không.
2. So sánh một thay đổi chung: health-check template, SG/NACL, vSwitch/local IP, RDS outage, global deploy.
3. Test endpoint từ nhiều AZ/source, phân biệt path/method/Host và packet reachability.
4. Nếu dependency chung down, quyết định degrade/maintenance/route sang DR theo SLO thay vì restart toàn bộ JVM.
5. Nếu mất healthy targets vì sai check config, khôi phục **cấu hình chính xác đã được duyệt** qua IaC/Ingress/controller.
6. Duy trì audit, giữ logs và tránh bật `http_5xx`.
7. Chỉ tuyên bố hồi phục khi **per-target Healthy + business request success + SLI ổn định**.

### Mức 3 — Client 502/503/504 nhưng health status Healthy

1. Kiểm tra ALB access log `status`, `upstream_status` và target.
2. Xác nhận đúng DNS/Host/Ingress routing, empty default server group/weight0/QPS limit.
3. Kiểm tra traffic pattern, request bodies, keep-alive, MTU, backend timeout.
4. Correlate ARMS trace Java controller → RDS/OSS/queues và JVM pools.
5. Thử synthetic business request không có side effects thật.
6. Nếu lỗi chỉ xuất hiện sau deploy, canary abort/rollback theo GitOps/Rollouts và xác minh data compatibility.
7. Không kết luận đã sửa chỉ bằng đổi health check thành TCP.

## 27. Sửa lỗi có kiểm soát, tránh config drift

| Lỗi xác định | Sửa phù hợp | Việc không nên làm |
|---|---|---|
| Check path sai | Đổi thành endpoint thực, ví dụ `/readyz` | Chọn mọi 4xx làm healthy |
| HEAD bị 405 | Dùng GET hoặc hỗ trợ HEAD | Bật 405 là healthy |
| Backend bind loopback | Bind private interface hoặc `0.0.0.0` **trong private network**, SG giới hạn LB | Mở port 8080 ra Internet |
| SG không cho ALB Local IP | Allow chính xác nguồn vSwitch/port theo docs | Allow toàn bộ `0.0.0.0/0` |
| Host header không khớp | Đặt health-check domain đúng | Đổi tất cả virtual hosts production |
| HTTP vào HTTPS | Đồng bộ protocol và port | `curl -k` hoặc disable certificate checks |
| App startup chậm | Tối ưu startup, startupProbe/timeout hợp lý | Timeout vài phút vô hạn |
| JVM overloaded | Scale/repair pools/code, rollback release nếu cần | Chỉ tăng threshold che lỗi |
| ACK Service selector sai | Sửa label/selector và reconcile | Hand-edit target group mãi mãi |
| ALB Ingress chưa enable health check | Khai báo annotation đúng và verify | Mặc định rằng Pod Ready = ALB check |
| RDS outage gây readiness 503 | Xác định critical dependency/degrade behavior | Restart hàng loạt backend |
| 503 do unmatched Ingress route | Sửa Host/path/rules | Xóa default rule ALB bừa |
| Health flapping do security agent | Thay rule cho probe sources xác minh | Tắt toàn bộ security agent |

### 27.1. Cẩn trọng khi thay IaC/Ingress

Nếu ALB server group được Terraform/ACK Ingress tạo và quản lý, sửa bằng console có thể bị **reconciled** về cấu hình cũ. Chỉnh source of truth và lập plan/PR, test ở staging, áp vào một group, quan sát. Giữ khả năng rollback cấu hình theo commit/revision.

## 28. Tình huống thực tế: Spring Boot đổi từ `/health` sang `/readyz`

**Triệu chứng:** sau release mới, ALB check `HEAD /health` trả 404, tất cả ECS targets unhealthy.

Phân tích:
1. App version mới có Actuator và `/readyz` ở port 8080.
2. `curl -I http://10.0.1.20:8080/health` → 404.
3. `curl -I http://10.0.1.20:8080/readyz` → 200; nếu HEAD không được hỗ trợ thì thử GET.
4. Vào ALB Server Group → Health Check sửa path thành `/readyz` và method tương thích **qua IaC đã được duyệt**.
5. Sau số lần probe thành công, target trở Healthy.
6. Test `POST /orders` với dữ liệu giả và quan sát error/latency.

**RCA:** Application release thay đường health endpoint mà không cập nhật health check contract trong IaC/Ingress. Phòng ngừa bằng **contract test** kiểm tra endpoint/method/Host/port trong CI.

## 29. Tình huống thực tế: ACK Pod Ready nhưng ALB Unhealthy

**Triệu chứng:** Pod `order-api` Running/Ready, nhưng ALB backend `10.10.2.15:80` unhealthy.

Phân tích:
1. K8s Service `order-api` khai `port:80`, `targetPort:8080`; Pod thực sự listen 8080.
2. Kiểm tra controller target registration: ALB target có thể là Pod IP với port backend, không phải Service port 80; so theo mode thực.
3. Nếu target ở 80 do cấu hình sai, sửa Ingress/Service/backend mapping.
4. Nếu target đã là 8080, kiểm tra health path, method, Host, source IP trong network policy/SG.
5. Kiểm tra annotations `healthcheck-enabled`, `healthcheck-path`, `healthcheck-code` và controller logs/events.
6. Xác nhận endpoint count, Pod labels và routing sau reconcile.

**RCA:** Không thể dùng K8s Pod Ready để chứng minh ALB target hợp lệ; cần test cả **K8s service routing và external LB health**.

## 30. Tình huống thực tế: all unhealthy vì firewall sau ALB upgrade

**Triệu chứng:** health checks ổn trước upgrade, sau upgrade toàn bộ ECS ở một vSwitch Unhealthy; local `curl` trên ECS vẫn 200.

Phân tích:
1. Xác nhận ALB thuộc loại **upgraded** và dùng Local IP từ vSwitch CIDR, thay vì source `100.64.0.0/10` của non-upgraded.
2. Kiểm tra ECS SG/iptables/NACL chỉ allow range cũ, bỏ qua Local IP mới.
3. Dùng packet capture có giới hạn để xác nhận SYN tới/được drop.
4. Cập nhật allow policy **theo ALB Local IP/vSwitch CIDR và đúng backend/check ports**, không mở Internet.
5. Xem health status recovery sau threshold và test thực từ client.
6. Tài liệu hóa change trong IaC/security policy; thêm alert khi Local IP/source behavior thay đổi.

**RCA:** Mô hình cho phép health probes đã lỗi thời khi cấu hình/source IP ALB thay đổi, không phải Java app crash.

## 31. Tình huống thực tế: NLB TCP Healthy nhưng nghiệp vụ lỗi

**Triệu chứng:** NLB TCP probe `Healthy`, nhưng request tới Java API trả 504 khi RDS connection pool hết.

Phân tích:
1. TCP SYN/SYN-ACK chứng minh port đang listen; không chứng minh controller thread sẵn sàng.
2. Kiểm tra ARMS JVM threads, Hikari pool pending và RDS slow queries.
3. Dừng rollout nếu lỗi chỉ ở version mới, giảm load/scale đúng năng lực DB, sửa leak.
4. Nếu NLB mode hỗ trợ, cân nhắc L7 HTTP check tới một readiness endpoint phù hợp; vẫn cần synthetic/API SLI.
5. Xác nhận request real p95 và order success, không chỉ TCP health.

**RCA:** Health check quá nông so với SLA nghiệp vụ; cần đo đủ lớp mà không biến check thành truy vấn đắt tiền.

## 32. Bài thực hành sandbox: tái hiện và sửa backend unhealthy

**Phạm vi:** một Spring Boot service với `/readyz` và `/livez` chạy trên ECS Linux hoặc ACK sandbox, đặt sau ALB được phép sử dụng. Chỉ dùng **dữ liệu giả**, Security Group/NetworkPolicy tách biệt và một LB test; không gây lỗi production.

### Phần A — baseline

1. Tạo VPC/vSwitch, ECS hoặc ACK app sandbox, ALB listener/server group theo quyền và quota.
2. Khai báo port app `8080`; health check HTTP GET `/readyz`, allowed `http_2xx`.
3. Xác nhận probe tới đúng private IP/port, số backend healthy và business smoke.
4. Lưu ảnh/chứng cứ cấu hình, ID target, source LB IP và interval/threshold thực.
5. Bật access log/SLS tối thiểu và metric CPU/5xx/time.

### Phần B — tiêm lỗi có kiểm soát

1. Đổi health path sandbox thành `/unknown`, chờ tới unhealthy threshold; ghi response 404.
2. Khôi phục path đúng, chờ healthy threshold; đo thời gian phục hồi.
3. Chuyển method HEAD→GET hoặc GET→HEAD theo behavior app, tái hiện 405 khi có custom route.
4. Mô phỏng bind `127.0.0.1` trong ECS test, chứng minh local curl OK nhưng private IP refused.
5. Mô phỏng deny nguồn Local IP bằng rule firewall **sandbox đã có rollback command**, không tác động production; ghi packet path.
6. Nếu dùng ACK, đổi Service targetPort sandbox sai → sửa qua Git manifest, quan sát controller.
7. Gây readiness 503 có chủ đích bằng feature flag/test profile, không làm RDS production outage.
8. Kiểm tra trong tình huống all unhealthy ALB hành vi fail-open; **chỉ dùng sandbox** để tránh gửi traffic người dùng vào node lỗi.

### Phần C — phân biệt 502/503/504

1. Cấu hình một route sai Host trong Ingress sandbox, quan sát ALB default rule/503.
2. Tạo upstream backend 502 trong test app/proxy, so `status` và `upstream_status` trong SLS.
3. Mô phỏng slow endpoint read-only, đo ALB timeout và JVM thread utilization.
4. Chứng minh “Pod Ready” và “ALB target Healthy” là **hai phép kiểm khác nhau**.

### Phần D — post-fix và cleanup

1. Khôi phục tất cả security rules, health config và manifests sandbox về baseline.
2. Chờ backend Healthy; kiểm tra HTTP 2xx và business test với requestId/traceId.
3. Lưu RCA ngắn: triệu chứng, bằng chứng, nguyên nhân, bản sửa và guardrail phòng tái phát.
4. Ghi ước tính phí ALB/ECS/ACK/SLS trong thời gian lab, không coi health checks miễn phí là toàn bộ stack miễn phí.
5. Chỉ xóa **đúng sandbox resources** theo owner/cleanup approval; không xóa shared LB/VPC production.

**Bài nộp:** bảng thời gian incident, ảnh/trích health settings, log `curl`/`ss`/K8s/SLS đã redact, sơ đồ network/probe, root cause, fix patch, test pass sau sửa và kế hoạch rollback.

## 33. Ma trận kiểm thử xác nhận

| ID | Điều kiện | Kết quả kỳ vọng |
|---|---|---|
| H01 | ALB check HTTP đúng path/port/status 2xx | Backend Healthy sau đủ healthy threshold |
| H02 | App chỉ bind `127.0.0.1` | Local pass nhưng private-IP probe fail |
| H03 | App listen 8081, server group dùng 8080 | Unhealthy vì port mismatch |
| H04 | Check HEAD vào endpoint GET-only | 405; đổi GET hoặc handler, không allow 405 |
| H05 | Check Host sai virtual host | 404/403; sửa health check domain |
| H06 | Check HTTP vào HTTPS port | Protocol mismatch; sửa đúng TLS protocol/port |
| H07 | Check HTTPS nhưng ALB edition không hỗ trợ | Configuration gate fail |
| H08 | Health endpoint 401 do Spring Security | Narrow permit endpoint + network restriction |
| H09 | WAF/host firewall chặn LB source | Xác minh source, sửa minimal allowlist |
| H10 | Upgraded ALB Local IP bị chặn | Health fail; không dùng giả định `100.64.0.0/10` |
| H11 | Non-upgraded ALB dải reserved bị route sai | Kiểm tra custom route và ACL |
| H12 | NLB Local IP thứ hai bị chặn | Intermittent Unhealthy; allow đủ IP theo docs |
| H13 | CLB one backend bad | Listener có thể Error dù còn healthy targets |
| H14 | ALB server group all unhealthy | Kiểm tra fail-open, không mặc định 503 |
| H15 | Backend weight 0 | Không tham gia health check/forwarding |
| H16 | ALB default Ingress rule group rỗng | Unmatched Host/path trả 503 |
| H17 | ALB access log status=502/upstream_status=502 | Ưu tiên backend/proxy cause |
| H18 | ALB status=502/upstream_status=- | Network/handshake/backend no response |
| H19 | TCP check Healthy nhưng order endpoint 500 | Business SLI FAIL |
| H20 | K8s Pod Ready, ALB target Unhealthy | Kiểm tra Ingress/controller/target mapping |
| H21 | Service selector không match Pods | EndpointSlice rỗng, sửa label/selector |
| H22 | Service targetPort sai | Port mismatch phát hiện |
| H23 | ALB Ingress annotation default false | Không giả định checks enabled từ console default |
| H24 | Readiness phụ thuộc optional SMTP down | Không kéo toàn bộ app out nếu không cần thiết |
| H25 | Liveness kiểm tra RDS chung | Phát hiện nguy cơ restart storm |
| H26 | JVM Hikari pool chờ, health timeout | Điều tra pool/slow SQL/throttle, không chỉ tăng timeout |
| H27 | CPU/GC cao gây flapping | Metrics/time correlation và root cause |
| H28 | NLB TCP probe tạo RST | Phân biệt expected probe resets và user connection failures |
| H29 | Tắt health checks để chuyển xanh | Policy fail |
| H30 | Allow SG `0.0.0.0/0:8080` | Security gate FAIL |
| H31 | Sửa ALB console bị ACK controller đổi ngược | Chỉnh source of truth Ingress/Git |
| H32 | Revert release lỗi nhưng RDS schema không tương thích | Rollback dữ liệu cần plan riêng |
| H33 | Backend Healthy nhưng request p95/5xx xấu | Chưa đóng incident |
| H34 | SLS access logs không có telemetry | Phải kiểm tra ingestion freshness trước khi kết luận 0 lỗi |
| H35 | Cleanup lab | Không động đến shared production resources |

## 34. Checklist production khi ALB/NLB/CLB báo Unhealthy

- [ ] Xác nhận product, Region, LB/Listener/Server Group ID và backend owner.
- [ ] Phân biệt listener aggregate status với per-target Healthy/Unhealthy.
- [ ] Kiểm tra weight, target IDs, target ports và forwarding rules thực.
- [ ] Ghi health-check protocol/method/path/Host/version/codes/timeout/interval/threshold.
- [ ] Không coi toàn bộ Unhealthy đồng nghĩa chắc chắn mọi request trả 503; xét fail-open khi áp dụng.
- [ ] Tái hiện đúng probe với curl/nc trên backend private IP, từ đường mạng được phép.
- [ ] Kiểm tra bind address Java và port mapping Nginx/container.
- [ ] Phân biệt ALB upgraded Local IP với non-upgraded `100.64.0.0/10`.
- [ ] Xác minh NLB Local IP và CLB probe source theo tài liệu tương ứng.
- [ ] SG/NACL/iptables/route/NetworkPolicy cho phép **đúng nguồn và cổng**, không mở Internet.
- [ ] Không dùng `curl -k` để xác nhận TLS production; kiểm tra đúng CA/SNI/mTLS khi có.
- [ ] Không thêm HTTP 4xx/5xx vào allowed healthy codes để che lỗi.
- [ ] Spring Boot `/livez` và `/readyz` được expose trên main application port nếu phù hợp.
- [ ] Spring Security/NGINX cho phép đúng health route, không lộ actuator details/secret.
- [ ] Readiness không gây fan-out hoặc kiểm tra mọi optional dependency.
- [ ] Liveness không restart hàng loạt Pods vì dependency chung lỗi.
- [ ] Với ACK, kiểm tra Ingress annotations, Service selector/port/targetPort, EndpointSlices, Pod Ready.
- [ ] Không sửa tay console khi GitOps/IaC controller đang giữ ownership mà không cập nhật source of truth.
- [ ] Xem ALB SLS access logs `status` vs `upstream_status`, ARMS JVM/dependencies, CloudMonitor load.
- [ ] Nếu traffic lỗi sau rollout, có rollback artifact/manifest và data compatibility plan.
- [ ] Health check interval/timeout/threshold dựa trên p99 và detection budget, không chỉnh tùy tiện.
- [ ] Khi đổi config, kiểm tra một target/canary trước, chờ đủ healthy threshold và ghi evidence.
- [ ] Chỉ đóng incident khi backend status ổn **và** user/business SLI đạt trong observation window.
- [ ] Có RCA, action items, alert và regression tests cho health contract trong CI.

## 35. Câu hỏi tự kiểm tra

1. Một listener ALB Unhealthy có đồng nghĩa tất cả server groups đều lỗi không?
2. Vì sao check path `/` dễ trả 404/302 dù API đang hoạt động?
3. Health-check port khác backend port trong trường hợp nào?
4. `HEAD` và `GET` khác nhau thế nào khi backend custom handler?
5. Khi nào `Host` header làm một path Healthy trên domain nhưng 404 trên IP?
6. Vì sao ALB health checker có thể bắt source IP khác người dùng Internet?
7. Upgraded ALB dùng nguồn IP nào; non-upgraded ALB dùng nguồn nào?
8. Tại sao không nên mở SG `0.0.0.0/0` cho backend 8080?
9. NLB TCP health check xác nhận gì và bỏ sót gì?
10. Tại sao NLB có thể tạo `Connection reset by peer` trong log?
11. CLB Error khác Initializing và Disabled thế nào?
12. Khi ALB/NLB all unhealthy, có chắc mọi request bị drop không?
13. Backend weight 0 có được ALB health-check không?
14. `127.0.0.1` bind ảnh hưởng thế nào tới health probe đi qua private NIC?
15. Spring Boot `/readyz` và `/livez` khác nhau ở mục đích nào?
16. Vì sao expose Actuator health trên management port khác có thể gây false green?
17. Nếu RDS outage chung, đưa RDS vào liveness gây hậu quả gì?
18. Nếu health check bị Spring Security trả 401, nên sửa chính sách ra sao?
19. Vì sao không thêm HTTP 4xx/5xx vào allowed codes cho nhanh?
20. Trong ACK, Service `port:80` và `targetPort:8080` dùng cho những hop nào?
21. Vì sao Pod Ready không chắc ALB target Healthy?
22. Annotation ALB Ingress healthcheck-enabled có default gì theo docs?
23. Nếu sửa server group trong console bị controller khôi phục cấu hình cũ, cần làm gì?
24. Vì sao ALB Ingress default rule có thể trả 503 mà app group vẫn Healthy?
25. Đọc `status` và `upstream_status` trong SLS giúp phân biệt lỗi gì?
26. Khi CPU/GC hoặc CLOSE_WAIT tăng, health timeout có thể xảy ra thế nào?
27. Vì sao tăng timeout vô hạn làm giảm khả năng phát hiện sự cố?
28. Sau khi backend Healthy, còn phải kiểm tra những business SLIs nào?
29. Trong incident toàn bộ backend Unhealthy, thứ tự xử lý an toàn là gì?
30. Những bằng chứng nào phải giữ lại để viết RCA và kiểm thử phòng tái phát?

## 36. Tài liệu tham khảo chính thức

Các nguồn sau là tài liệu Alibaba Cloud và Spring Boot hiện hành vào 2026; **phải đối chiếu đúng product, Region, instance edition, vSwitch/local IP, ACK controller version và Spring Boot runtime thực**. Các giá trị và IP trong ví dụ dùng để giảng giải, không phải cấu hình áp dụng tự động.

### ALB: health check, status, diagnostics

- [Alibaba Cloud — ALB: Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check) — protocol, method, Host, path, timeout/interval, thresholds, Local IP/100.64.0.0/10, fail-open.
- [Alibaba Cloud — Troubleshoot ALB health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors) — health-check parameter, port, SG/iptables/route, server load, CLOSE_WAIT.
- [Alibaba Cloud — ALB error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description) — `status`, `upstream_status`, 502/503/504, QPS limits, empty default Ingress rule.
- [Alibaba Cloud — Diagnose ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/diagnose-alb-instances) — kiểm tra health, listener, configuration qua NIS.
- [Alibaba Cloud — ALB server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — backend protocol, server group health, listener compatibility.

### NLB và CLB

- [Alibaba Cloud — NLB health checks](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-overview/) — TCP/HTTP/UDP probes, Local IP, all-unhealthy best effort, TCP RST.
- [Alibaba Cloud — Troubleshoot NLB health check failures](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-exception-troubleshooting-method) — port, security software, route, resource saturation.
- [Alibaba Cloud — Diagnose NLB instances](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-instance-diagnostics) — NIS diagnostics và status.
- [Alibaba Cloud — CLB health checks](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/health-check-overview/) — health-check fundamentals.
- [Alibaba Cloud — CLB health-check FAQ](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/support/faq-about-health-checks) — source `100.64.0.0/10`, frequency và limitations.
- [Alibaba Cloud — Configure/manage CLB checks](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/configure-and-manage-health-checks) — listener Healthy/Error/Initializing/Disabled.
- [Alibaba Cloud — CLB instance diagnostics](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/diagnose-a-clb-instance) — time-window và OS limitations.

### ACK Ingress và Spring Boot Java

- [Alibaba Cloud — ALB Ingress configuration dictionary](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-configuration-dictionary) — health-check annotations/defaults, Service backend protocol, path và thresholds.
- [Alibaba Cloud — ALB Ingress user guide](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-alb-ingresses-to-expose-applications) — ALB/ACK integration và prerequisites.
- [Spring Boot — Actuator endpoints and Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — `/livez`, `/readyz`, additional paths on main port và dependency checks.
- [Kubernetes — Configure liveness/readiness/startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Pod readiness semantics, startup và liveness.

**Ghi nhớ:** “Load balancer báo backend unhealthy” là **kết quả của một phép kiểm tra cụ thể**, không tự chứng minh ứng dụng đã chết hoặc toàn bộ khách hàng đều thất bại. Hãy xác định **LB product/instance type**, **target ID/port**, **probe protocol/method/Host/path**, **nguồn IP và đường mạng**, **JVM/ACK readiness**, rồi đối chiếu **ALB access logs với business SLI**. Sửa đúng nguyên nhân, giữ security policy, chờ đủ threshold và kiểm tra request thật trước khi đóng sự cố.
