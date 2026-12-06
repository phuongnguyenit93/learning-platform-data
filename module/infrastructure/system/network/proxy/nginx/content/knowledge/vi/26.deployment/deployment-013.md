# Nhiều máy Nginx, điểm lỗi đơn và vai trò của load balancer phía trước

## 1. Vì sao một máy Nginx có thể trở thành điểm lỗi đơn?

Một Nginx instance có thể phục vụ nhiều virtual host và proxy tới nhiều backend, nhưng nếu toàn bộ người dùng phải đi qua đúng một máy Nginx thì máy đó vẫn là **điểm lỗi đơn (Single Point of Failure — SPOF)**. Khi máy chủ, hệ điều hành, NIC, nguồn điện, vùng mạng hoặc tiến trình Nginx gặp sự cố, mọi domain đặt sau nó có thể mất khả năng truy cập dù các backend vẫn khỏe.

Một hệ thống có nhiều Nginx instance cũng chưa chắc đã có tính sẵn sàng cao. Nếu tất cả instance nằm trên cùng host vật lý, cùng rack, cùng availability zone, dùng chung một router hoặc cùng một load balancer duy nhất, một sự cố ở lớp chung vẫn có thể làm toàn hệ thống ngừng phục vụ.

Các câu hỏi cần đặt ra khi thiết kế:

- Nếu một Nginx node chết, traffic có tự chuyển sang node còn sống không?
- Nếu load balancer phía trước chết, client có đường vào thay thế không?
- Nếu một availability zone hoặc subnet mất kết nối, hệ thống còn đủ capacity không?
- Load balancer kiểm tra TCP port hay kiểm tra được ứng dụng thực sự sẵn sàng?
- Các Nginx node có cùng cấu hình, certificate, module và upstream policy không?
- Session, file upload, cache và kết nối dài có phụ thuộc vào một node cụ thể không?
- Khi deploy, restart hoặc gia hạn certificate, có node nào bị loại khỏi pool quá lâu không?

Tính sẵn sàng cao (High Availability — HA) cần được thiết kế xuyên suốt từ DNS, load balancer, Nginx, mạng, certificate, cấu hình, backend tới dữ liệu và hệ thống quan sát.

```mermaid
flowchart TD
    U["Client / Internet"]
    D["DNS / public entry point"]
    L["Load balancer HA"]
    N1["Nginx node A<br/>Zone A"]
    N2["Nginx node B<br/>Zone B"]
    N3["Nginx node C<br/>Zone B"]
    A["Application upstreams"]
    U --> D --> L
    L --> N1
    L --> N2
    L --> N3
    N1 --> A
    N2 --> A
    N3 --> A
```

Bài thuộc chương **Triển khai** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Giải thích vì sao nhiều Nginx instance vẫn có thể tồn tại SPOF ở lớp phía trước hoặc hạ tầng dùng chung.
- Phân biệt load balancing Layer 4 và Layer 7, health check và failover.
- Thiết kế mô hình active-active hoặc active-passive phù hợp với workload.
- Phân bổ Nginx node qua failure domain và tính capacity theo nguyên tắc N+1.
- Giữ đồng bộ cấu hình, certificate, module, log và chính sách bảo mật giữa các node.
- Xử lý TLS termination, forwarded headers, PROXY protocol và session affinity qua nhiều hop.
- Lập kế hoạch rollout, drain, kiểm thử lỗi và khôi phục dịch vụ.

## 2. Kiến trúc nhiều Nginx instance

Mô hình phổ biến đặt một lớp load balancer phía trước nhiều Nginx node. Client chỉ truy cập một endpoint ổn định; load balancer chọn một Nginx node còn khỏe để chuyển request. Mỗi Nginx node có thể phục vụ cùng virtual host và proxy tới cùng nhóm application upstream.

Có thể chia thành ba lớp:

1. **Entry layer:** DNS, public IP, VIP, cloud load balancer hoặc cặp load balancer tự quản lý. Lớp này nhận kết nối từ client và phân phối tới Nginx.
2. **Reverse proxy layer:** nhiều Nginx instance chạy cấu hình tương đương, kết thúc TLS hoặc tiếp tục TLS tùy thiết kế, áp dụng routing, cache, access control và proxy policy.
3. **Application layer:** các upstream backend xử lý nghiệp vụ, có health check, capacity và cơ chế phục hồi riêng.

Ví dụ:

```text
Client
  |
  v
api.example.test -> public endpoint / VIP
  |
  v
HA load balancer
  |-------------------|
  v                   v
Nginx A              Nginx B
  |                   |
  |------ app upstream pool ------|
             |       |
             v       v
          App 1     App 2
```

Hai tầng cân bằng tải có trách nhiệm khác nhau. Load balancer phía trước phân phối kết nối/request tới Nginx node. Nginx lại phân phối request tới application upstream. Không nên nhầm metric của hai tầng hoặc cấu hình retry vô hạn giữa chúng; một request có thể được thử lại ở cả LB và Nginx, làm số attempt lớn hơn số request client.

### Khi nào cần load balancer phía trước?

Load balancer phía trước hữu ích khi cần:

- Một public endpoint ổn định dù Nginx node thay đổi.
- Health check và tự động loại node không sẵn sàng.
- Chia traffic qua nhiều máy, subnet hoặc availability zone.
- TLS termination tập trung hoặc TLS pass-through.
- Quản lý connection draining khi deploy/scale.
- Chuyển traffic theo vùng, host, path, header hoặc policy.
- Một điểm quản trị thống nhất cho WAF, DDoS protection, certificate hoặc observability.

Load balancer không tự làm hệ thống HA nếu chính nó chỉ có một instance không dự phòng. Phải xem xét tính sẵn sàng của entry layer cùng lúc với Nginx tier.

## 3. Vai trò và lựa chọn load balancer phía trước

Load balancer có thể là dịch vụ managed của cloud provider, thiết bị mạng, HAProxy, Envoy, Nginx ở lớp edge hoặc một cặp appliance. Lựa chọn phụ thuộc giao thức, mô hình mạng, yêu cầu TLS, khả năng vận hành và failure domain.

### Layer 4 và Layer 7

| Tiêu chí | Layer 4 load balancer | Layer 7 load balancer |
| --- | --- | --- |
| Lớp xử lý | TCP/UDP và thông tin kết nối | HTTP/HTTPS, host, path, header và cookie |
| Định tuyến | Theo IP/port/protocol hoặc hash kết nối | Theo host/path/header/cookie và policy HTTP |
| TLS | Có thể pass-through hoặc terminate tùy sản phẩm | Thường terminate TLS để đọc HTTP; một số sản phẩm hỗ trợ pass-through |
| Health check | TCP connect, TLS handshake hoặc probe tùy sản phẩm | HTTP/HTTPS request tới endpoint cụ thể |
| Nội dung request | Không cần parse HTTP | Có thể kiểm tra HTTP status/header/path |
| Use case | TCP service, UDP service, TLS passthrough | Web/API, routing theo host/path, cookie affinity |

Layer 4 thường có overhead thấp và phù hợp khi cần chuyển tiếp kết nối mà không phân tích HTTP. Layer 7 linh hoạt hơn cho web/API, nhưng cần quản lý certificate, HTTP semantics, header forwarding, timeout và request body.

Tên Layer 4/7 không đảm bảo một sản phẩm chỉ có một nhóm tính năng. Hãy đọc tài liệu sản phẩm để biết nó terminate TLS ở đâu, hỗ trợ HTTP/2/HTTP/3 hay không, và health check có kiểm tra đúng ứng dụng hay chỉ kiểm tra socket.

### Load balancer tự quản lý và managed service

| Mô hình | Ưu điểm | Điểm cần quản lý |
| --- | --- | --- |
| Managed cloud LB | Nhà cung cấp vận hành control plane và HA của dịch vụ theo SLA | Quota, subnet, target health, zone, certificate, chi phí và phụ thuộc provider |
| HAProxy/Envoy/Nginx pair | Chủ động cấu hình, thuật toán và telemetry | Phải tự thiết kế HA cho chính cặp LB, patch, monitor và failover |
| Network appliance pair | Tích hợp với mạng doanh nghiệp và policy hiện có | License, hardware, upgrade, config sync và failure domain |
| DNS failover | Có thể đổi địa chỉ endpoint khi một vùng lỗi | TTL không bảo đảm client đổi ngay; cache DNS và resolver có thể giữ record cũ |

Nếu dùng một cặp LB active-passive với VIP, cần cơ chế phát hiện node active bị lỗi và chuyển VIP sang standby. Nếu dùng managed LB, cần xác minh endpoint của dịch vụ đã được triển khai đa zone và SLA/health behavior đáp ứng yêu cầu. Không suy ra HA chỉ từ tên gọi “load balancer”.

## 4. Active-active và active-passive

Hai mô hình thường dùng để triển khai nhiều Nginx node:

### Active-active

Nhiều node cùng nhận traffic:

```text
             +--> Nginx A (active) --+
Client -> LB +--> Nginx B (active) --+--> App upstreams
             +--> Nginx C (active) --+
```

Ưu điểm:

- Sử dụng capacity của nhiều node trong trạng thái bình thường.
- Có thể chịu mất một node nếu phần còn lại đủ capacity.
- Cho phép triển khai từng node theo kiểu rolling/canary.
- Không cần chờ standby mới bắt đầu phục vụ traffic.

Điểm cần lưu ý:

- Cấu hình, certificate, module và policy phải đồng nhất.
- Session hoặc file tạm không nên phụ thuộc vào local filesystem của một node.
- Load balancer phải phát hiện và loại node lỗi.
- Khi node trở lại, cần kiểm tra readiness và tránh đưa node chưa warm up vào nhận full traffic.

### Active-passive

Một node hoặc nhóm node active nhận traffic; node standby chờ tiếp quản:

```text
Client -> LB / VIP -> Nginx A (active)
                       Nginx B (standby)
                       |
                       +-- takeover khi A lỗi
```

Ưu điểm:

- Có thể giảm số node cùng xử lý traffic nếu capacity active đủ lớn.
- Một số hệ thống cũ cần giữ một node active để đơn giản hóa state hoặc license.
- Quy trình chuyển vai trò có thể rõ ràng nếu state đã được đồng bộ.

Hạn chế:

- Standby có thể không được kiểm chứng thường xuyên và phát hiện lỗi khi cần takeover.
- Chuyển đổi có thể mất thời gian; client đang kết nối tới node cũ vẫn có thể bị ngắt.
- Cần kiểm tra split-brain: hai node cùng nghĩ mình là active và cùng sở hữu VIP/state.
- Capacity standby phải đủ để gánh tải sau failover.

Active-passive không có nghĩa là node standby không cần patch, monitor hoặc test. Phải định kỳ diễn tập takeover và kiểm tra đồng bộ cấu hình, certificate, route và network.

### Không nhầm load balancing với failover

Load balancing phân phối traffic khi có nhiều node sẵn sàng. Failover chuyển traffic khỏi node/vùng đã lỗi sang node/vùng còn khả dụng. Một thiết kế tốt thường dùng cả hai: nhiều node active để chia tải, cùng health check để loại peer lỗi; entry layer vẫn phải có cơ chế HA riêng.

## 5. Tránh SPOF ở lớp load balancer, DNS và mạng

Sơ đồ nhiều Nginx sau một LB duy nhất vẫn có SPOF ở LB:

```text
Client -> Single LB -> Nginx A / Nginx B
             ^
             |
          SPOF
```

Có một số cách xử lý:

- Dùng managed load balancer có endpoint HA do nhà cung cấp vận hành và triển khai ở nhiều zone.
- Chạy cặp LB tự quản lý active-passive với VIP và cơ chế failover như VRRP/Keepalived.
- Dùng nhiều edge endpoint/region cùng cơ chế routing toàn cục nếu yêu cầu chịu lỗi vùng.
- Bảo đảm đường mạng, router, NAT gateway, firewall và DNS resolver không cùng phụ thuộc một thiết bị hoặc zone.

### VIP và VRRP/Keepalived

Trong một số hạ tầng tự quản lý, hai LB có thể dùng VRRP để một node sở hữu virtual IP tại một thời điểm. Keepalived giám sát trạng thái local và tham gia bầu chọn master/backup. Khi master mất, backup có thể tiếp quản VIP.

Cần lưu ý:

- VRRP/VIP chỉ giải quyết chuyển địa chỉ trong failure domain mạng mà nó hoạt động; không tự tạo load balancing đa vùng.
- Các node cần cấu hình priority, authentication/advertisement theo thiết kế mạng và health tracking phù hợp.
- Phải tránh split-brain, VIP trùng và trường hợp Nginx process chết nhưng host vẫn trả VRRP advertisement.
- Network phải cho phép VRRP hoặc cơ chế unicast/virtualization tương ứng.
- Failover có thể làm gián đoạn kết nối TCP hiện tại; client thường phải reconnect.

Không dùng VRRP/Keepalived trong môi trường cloud nếu network provider không hỗ trợ floating IP hoặc multicast/VRRP theo cách yêu cầu. Với cloud, dùng managed LB, floating IP hoặc cơ chế failover được provider hỗ trợ.

### DNS không phải failover tức thời

Có thể tạo nhiều A/AAAA record hoặc cập nhật DNS khi một endpoint lỗi, nhưng resolver, operating system và ứng dụng có thể cache record lâu hơn TTL công bố. Một số client giữ connection pool tới địa chỉ cũ. Vì vậy DNS failover phù hợp với chuyển vùng hoặc khôi phục theo thời gian, không nên được xem là thay thế health-based load balancing cho từng request/connection.

Cần kiểm tra:
- TTL và negative caching.
- Hành vi resolver của client/runtime.
- DNS provider và tính HA của authoritative nameserver.
- Cơ chế health check/update record và thời gian propagation.
- Client có resolve lại sau khi connection lỗi hay không.

## 6. Health check: kiểm tra đúng điều cần phục vụ

Load balancer chỉ có thể loại node lỗi nếu nó phát hiện node đó không khỏe. Một TCP connect thành công chỉ chứng minh port đang mở; nó không chứng minh Nginx route đúng, certificate hợp lệ hoặc application backend sẵn sàng.

### Các mức health check

| Kiểu kiểm tra | Xác minh điều gì | Hạn chế |
| --- | --- | --- |
| TCP connect | Listener có chấp nhận kết nối không | Nginx có thể sống nhưng route/backend lỗi |
| TLS handshake | Listener TLS và certificate có thể thương lượng | Không kiểm tra được ứng dụng |
| HTTP liveness | Nginx process có thể trả một response đơn giản | Không nhất thiết chứng minh upstream sẵn sàng |
| HTTP readiness | Route quan trọng và dependency cần thiết có thể phục vụ | Probe nặng có thể tạo tải hoặc gây false negative |
| Synthetic transaction | Một luồng người dùng quan trọng có hoạt động không | Chi phí cao hơn, cần thiết kế an toàn |

Nên tách liveness và readiness nếu nền tảng hỗ trợ. Liveness trả lời “process có còn sống để tiếp tục không?”. Readiness trả lời “instance có nên nhận traffic mới không?”. Không nên để một dependency phụ không thiết yếu làm tất cả Nginx node bị đánh dấu unhealthy nếu website vẫn có thể phục vụ các route khác.

### Endpoint health check cho Nginx

Có thể tạo endpoint tối giản, chỉ mở cho mạng quản trị/LB:

```nginx
server {
    listen 10.0.1.10:8081;
    server_name nginx-health.internal;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }
}
```

Địa chỉ bind và firewall phải giới hạn listener này cho load balancer/monitor tin cậy. Endpoint trên chỉ xác nhận Nginx có thể nhận và trả response; nó không kiểm tra application upstream.

Nếu muốn readiness kiểm tra backend, tạo endpoint riêng có logic phù hợp và timeout ngắn. Không làm health check gọi truy vấn nặng hoặc phụ thuộc tất cả service phụ nếu việc đó có thể khiến cả pool bị loại khỏi load balancer cùng lúc.

### Passive và active health check

Nginx Open Source có passive failure handling trong upstream, ví dụ `max_fails` và `fail_timeout`, dựa trên lỗi của request thực. Tính năng này không chủ động probe định kỳ từng server. Active health check qua directive `health_check` thuộc NGINX Plus.

Load balancer phía trước có thể chủ động gọi health endpoint của từng Nginx node. Cấu hình health check ở hai tầng cần thống nhất:
- LB phía trước kiểm tra Nginx node có nhận traffic không.
- Nginx kiểm tra application upstream theo policy riêng.
- Monitoring ngoài hệ thống kiểm tra luồng người dùng end-to-end.

Tránh để mọi lớp probe cùng một dependency sâu và cùng ngưỡng quá nhạy; một sự cố DB ngắn có thể khiến toàn bộ Nginx tier bị rút khỏi pool và làm sự cố lan rộng.

## 7. Thuật toán phân phối, sticky session và kết nối dài

Load balancer phía trước có thể phân phối theo round robin, weighted round robin, least connections, source IP hash hoặc cookie affinity tùy sản phẩm. Chọn thuật toán theo đặc điểm request và state.

- Round robin phù hợp khi node có capacity gần nhau và request tương đối đồng đều.
- Weighted round robin phù hợp khi node có capacity khác nhau đã được đo.
- Least connections hữu ích khi connection lifetime khác nhau, nhưng không trực tiếp đo CPU.
- Source IP hash có thể gom nhiều người dùng sau NAT vào cùng Nginx node.
- Cookie/session affinity hữu ích nếu ứng dụng thật sự cần state cục bộ, nhưng làm giảm tính linh hoạt khi node lỗi.

Ưu tiên thiết kế Nginx stateless: session lưu ở shared store, upload lưu ở object/shared storage, và cache có thể tái tạo hoặc dùng cache key nhất quán. Khi node bất kỳ có thể phục vụ request tiếp theo, failover đơn giản hơn.

### WebSocket, gRPC và HTTP/2

Kết nối dài thường gắn với một Nginx node cho tới khi đóng. Nếu LB đánh dấu node unhealthy, kết nối mới có thể được chuyển sang node khác nhưng kết nối đang mở không nhất thiết được di chuyển. Client cần hỗ trợ reconnect và khôi phục session/stream.

- Đặt idle timeout ở LB và Nginx phù hợp với ping/heartbeat của ứng dụng.
- Đảm bảo HTTP/2/gRPC timeout và deadline ở client, LB, Nginx và backend không mâu thuẫn.
- Hỗ trợ WebSocket reconnect và resume state nếu nghiệp vụ cần.
- Khi deploy hoặc drain, dừng nhận kết nối mới trước rồi chờ session hiện tại theo thời hạn đã chọn.
- Đo số kết nối dài theo từng node; request count không phản ánh đầy đủ tải.

Sticky session có thể che giấu lỗi phân phối. Nếu dùng affinity, kiểm tra hành vi khi node bị loại: client phải được gán sang peer còn sống và session phải khôi phục được.

## 8. TLS termination, re-encryption và PROXY protocol

Khi có load balancer phía trước Nginx, cần xác định chính xác nơi kết thúc TLS.

### TLS kết thúc tại load balancer

```text
Client -- HTTPS/TLS --> LB -- HTTP --> Nginx -- HTTP --> App
```

LB giải mã TLS, đọc HTTP và chuyển tiếp request tới Nginx bằng HTTP. Khi đó:
- TLS certificate và TLS policy phía client được quản lý tại LB.
- Nginx backend có thể thấy `$scheme` là `http`.
- LB nên ghi đè `X-Forwarded-Proto: https`.
- Backend chỉ tin forwarded header từ LB đã xác thực.
- TLS version client dùng tới LB phải được quan sát tại LB, không thể suy ra từ TLS variable ở backend.

### Re-encryption

```text
Client -- HTTPS --> LB -- HTTPS --> Nginx -- HTTP/HTTPS --> App
```

LB terminate TLS ở phía client rồi thiết lập TLS mới tới Nginx. Nginx có TLS session riêng với LB; certificate, SNI và trust chain của hop nội bộ cần được kiểm tra. TLS ở hai hop có thể dùng version/cipher khác nhau.

### TLS pass-through

```text
Client -- TLS connection (opaque) --> L4 LB --> Nginx TLS listener
```

L4 LB chuyển tiếp kết nối TLS mà không giải mã HTTP. Nginx là nơi terminate TLS và chịu trách nhiệm certificate, SNI và HTTP routing. Health check có thể chỉ kiểm tra TCP hoặc TLS handshake tùy LB; không mặc định có thể kiểm tra path HTTP nếu LB không terminate TLS.

### X-Forwarded-For và Real IP

Khi LB chuyển tiếp HTTP, nó nên ghi đè/làm sạch `X-Forwarded-For`, `X-Forwarded-Proto` và các header liên quan. Nginx chỉ tin địa chỉ của LB cụ thể:

```nginx
http {
    set_real_ip_from 10.0.0.10;
    set_real_ip_from 10.0.0.11;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;
        location / {
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
            proxy_pass http://app_backend;
        }
    }
}
```

Ví dụ này giả định request chỉ đến listener backend từ trusted LB và LB đã làm sạch các header. Không khai báo `set_real_ip_from 0.0.0.0/0` hoặc tin mọi peer. Nếu Nginx có thể nhận request trực tiếp từ Internet, client có thể giả mạo forwarded headers nếu trust boundary không chặt.

### PROXY protocol

Một LB Layer 4 có thể truyền client address bằng PROXY protocol. Khi dùng, listener Nginx phải bật `proxy_protocol`, và chỉ chấp nhận kết nối từ LB tin cậy. Không bật listener PROXY protocol trên cổng public cho client HTTP thông thường.

Xác định rõ LB có gửi PROXY protocol hay XFF; đừng bật cả hai theo cách không nhất quán. Với HTTP Real IP, cấu hình `real_ip_header proxy_protocol` khi listener nhận PROXY protocol. Với Stream, dùng `listen ... proxy_protocol` và Stream Real IP module tương ứng.

## 9. Đồng bộ cấu hình và certificate giữa các Nginx node

Nhiều Nginx node chỉ có thể thay thế lẫn nhau nếu chúng có cấu hình tương đương. Config drift là nguyên nhân phổ biến khiến request chỉ lỗi khi load balancer chọn đúng một node.

Các thành phần cần đồng bộ:

- Nginx version, build flags và module động/tĩnh.
- `nginx.conf`, file include, virtual host, location và upstream.
- TLS certificate, private key, chain, SNI và TLS policy.
- DNS resolver, trusted proxy CIDR và access control.
- Cache path, cache key, cache zone và quyền filesystem.
- Log format, log destination và request ID propagation.
- Environment variable, secret và quyền đọc file.
- Timeout, retry, rate limit và header forwarding.

### Quản lý cấu hình có version

Nên quản lý cấu hình trong version control hoặc configuration management. Mỗi lần triển khai có một revision xác định; không sửa thủ công từng node theo cách khó truy vết.

Một quy trình an toàn:

1. Tạo một bản cấu hình đã review.
2. Kiểm tra syntax và module trên cùng loại binary/version với production.
3. Triển khai lên một node canary hoặc một phần nhỏ của pool.
4. Chạy `nginx -t`, reload và smoke test.
5. So sánh response, error rate và log với node còn lại.
6. Tiếp tục rolling deployment theo từng batch.
7. Dừng rollout và rollback nếu canary lỗi.

Không reload tất cả node cùng lúc nếu chưa chứng minh node còn lại đủ capacity và cấu hình mới đã được kiểm chứng.

### Certificate và private key

Certificate cần được triển khai nhất quán tới các node terminate TLS. Dùng secret manager hoặc quy trình phân phối certificate có kiểm soát; hạn chế quyền đọc private key, không commit key vào repository và không ghi key vào log.

Nếu dùng ACME HTTP-01, cần bảo đảm challenge được phục vụ ở entry layer hoặc mọi node có thể nhận challenge tương ứng. Có thể terminate challenge tại LB, dùng shared challenge store hoặc DNS-01 tùy kiến trúc. Không giả định challenge chỉ được gửi tới một Nginx node cố định khi traffic đang phân phối trên nhiều node.

Theo dõi ngày hết hạn và xác minh certificate sau khi reload từng node. Certificate cũ và mới cùng tồn tại trong rollout có thể tạo kết quả không nhất quán nếu một số node chưa được cập nhật.

## 10. Capacity planning và nguyên tắc N+1

Nhiều node chỉ có HA nếu các node còn lại đủ sức nhận traffic sau sự cố. Nếu ba Nginx node đều chạy ở 90% capacity, mất một node sẽ khiến hai node còn lại quá tải.

Với N node giống nhau, mỗi node có capacity an toàn là C request/giây, và cần chịu được mất một node:

\[
(N-1) \times C \geq \frac{P}{U}
\]

Trong đó:
- P là peak traffic cần phục vụ.
- U là mức utilization tối đa mục tiêu sau failover (ví dụ 0,7 để giữ 30% headroom).
- C là capacity đã đo của một node trong điều kiện workload thực tế.

Ví dụ peak 6.000 request/giây, mục tiêu utilization tối đa 70%, ba node giống nhau:

\[
C \geq \frac{6000}{(3-1)\times 0.7} \approx 4286 \text{ request/giây}
\]

Mỗi node cần đạt tối thiểu khoảng 4.286 request/giây ở workload đã đo để hai node còn lại có thể gánh peak sau khi mất một node mà không vượt 70% utilization mục tiêu.

Không lấy capacity lý thuyết từ CPU core hoặc benchmark static file làm capacity production. Đo với TLS, compression, request body, cache hit/miss, log volume, WebSocket/gRPC connection và upstream latency gần với thực tế.

### Headroom và scaling

- Giữ headroom cho traffic burst và deploy.
- Tính cả số connection đồng thời, file descriptor, memory, bandwidth và TLS handshake rate.
- Khi scale out, kiểm tra warm-up, cache cold start và health check trước khi nhận full traffic.
- Khi scale in, drain connection và chờ worker shutdown theo thời hạn.
- Xác định giới hạn của LB: connection count, requests/sec, bandwidth, target count và quota API.
- Đảm bảo backend application cũng có capacity sau khi Nginx node failover.

HA không có nghĩa chỉ cần thêm một node; toàn bộ downstream phải có đủ năng lực sau khi topology thay đổi.

## 11. Session, cache, file và dữ liệu dùng chung

Nhiều Nginx node cần được thiết kế để request có thể đến bất kỳ node nào mà vẫn hoạt động đúng.

### Session và authentication

Nếu session được lưu trong memory của một Nginx/application node, request kế tiếp tới node khác có thể mất session. Ưu tiên session store dùng chung như database/cache service có HA hoặc token stateless đã được thiết kế phù hợp. Nếu bắt buộc dùng sticky session, vẫn cần xác định hành vi khi node bị loại và session phải được phục hồi ra sao.

### Upload và static files

Không lưu upload chỉ trên local disk của một Nginx node nếu client có thể được chuyển sang node khác. Dùng object storage, shared filesystem có HA hoặc để application backend quản lý file. Nếu dùng shared filesystem, đánh giá latency, locking, throughput và failure domain của chính storage đó.

Static asset nên được triển khai từ artifact/version nhất quán trên mọi node hoặc phục vụ qua CDN/object storage. Một rollout lệch phiên bản có thể khiến HTML mới tham chiếu file chưa được đồng bộ ở node khác.

### Cache

Nginx proxy cache trên local disk thường riêng cho từng node. Điều này có thể làm cache hit ratio khác nhau giữa các node, nhưng không nhất thiết là lỗi. Cần quyết định:
- Chấp nhận cache riêng và warm-up độc lập.
- Dùng shared cache storage nếu mô hình filesystem và locking phù hợp.
- Đặt cache ở CDN hoặc tầng cache chuyên dụng.
- Dùng cache key/version để tránh nội dung cũ sau rollout.

Không mặc định chia sẻ thư mục cache giữa nhiều Nginx process/host là an toàn hoặc tối ưu. Kiểm tra semantics của filesystem, cache loader/manager và quyền truy cập.

### Rate limiting và trạng thái dùng chung

Các zone `limit_req_zone` và `limit_conn_zone` dùng shared memory giữa worker trong cùng Nginx instance. Chúng không tự đồng bộ counter giữa nhiều máy Nginx độc lập. Khi traffic được chia qua nhiều node, giới hạn per-IP ở từng node có thể cho phép tổng rate cao hơn limit cấu hình trên một node. Nếu cần quota toàn cụm chính xác, áp dụng ở LB/API gateway hoặc dùng dịch vụ quota dùng chung.

## 12. Quan sát và kiểm thử khả năng chịu lỗi

Để chứng minh HA, cần có metric ở từng lớp:

| Lớp | Metric/sự kiện nên theo dõi |
| --- | --- |
| Load balancer | Target health, request/connection rate, failover event, 4xx/5xx, TLS error |
| Nginx node | CPU, memory, active connection, request rate, worker count, reload error |
| Nginx upstream | `$upstream_addr`, `$upstream_status`, connect/header/response time, retry |
| Backend | CPU, memory, queue, latency, error, dependency health |
| Network | Packet loss, retransmit, bandwidth, DNS resolution, route changes |
| Certificate | Expiry, chain validation, SNI mismatch, renewal status |
| Client | Connection reset, retry, timeout và reconnect success |

Gắn request ID xuyên suốt LB, Nginx và application để điều tra một request đi qua node nào. Đồng bộ thời gian bằng NTP/chrony để đối chiếu log giữa máy. Đưa log về hệ thống tập trung; local log có thể mất khi instance bị thay thế.

### Failure test có kiểm soát

Thử từng tình huống trong staging hoặc một đợt game day đã phê duyệt:

- Dừng Nginx process trên một node.
- Tắt network interface hoặc chặn port backend của một node.
- Làm một health endpoint trả lỗi.
- Drain một node rồi triển khai cấu hình mới.
- Giả lập mất một availability zone nếu nền tảng hỗ trợ.
- Làm LB active bị lỗi và xác minh standby/VIP tiếp quản.
- Thử certificate hết hạn hoặc thiếu file trên một canary, nhưng không gây lỗi ở production.
- Thử backend upstream lỗi để xác minh Nginx node vẫn phục vụ route không phụ thuộc backend đó.

Trong mỗi lần thử, ghi thời gian phát hiện, thời gian loại node, số request lỗi, thời gian phục hồi và số connection bị reset. Kiểm tra cả client mới và kết nối đang mở. Đừng chỉ xác nhận health dashboard chuyển màu xanh; hãy gửi synthetic request xuyên suốt từ entry endpoint tới backend.

## 13. Lab: triển khai hai Nginx node sau load balancer

Lab minh họa một LB Layer 7 đơn giản trước hai Nginx instance. Có thể dùng một managed LB, HAProxy hoặc môi trường lab có ba VM/container. Ví dụ dùng HAProxy làm LB; cấu hình chỉ là minh họa, điều chỉnh địa chỉ và package theo môi trường.

### Bước 1 — chuẩn bị hai Nginx node

- Nginx A: `10.0.1.11`, listen backend trên port 8080.
- Nginx B: `10.0.2.11`, listen backend trên port 8080.
- Hai node có cùng virtual host, static content và reverse proxy policy.
- Hai node được đặt ở hai failure domain khác nhau nếu môi trường hỗ trợ.
- Backend app có endpoint `/healthz` và `/api/`.

Ví dụ Nginx server block trên node A:

```nginx
server {
    listen 10.0.1.11:8080;
    server_name app.internal;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_pass http://app_backend;
    }
}
```

Trên node B, đổi địa chỉ bind thành `10.0.2.11:8080`. Trong môi trường thật, khai báo backend listener trên interface private và giới hạn firewall chỉ cho LB truy cập.

### Bước 2 — cấu hình HAProxy làm load balancer

Ví dụ cấu hình tối giản:

```haproxy
frontend nginx_http
    bind :80
    default_backend nginx_nodes

backend nginx_nodes
    balance roundrobin
    option httpchk GET /healthz
    http-check expect status 200
    server nginx_a 10.0.1.11:8080 check inter 2s fall 3 rise 2
    server nginx_b 10.0.2.11:8080 check inter 2s fall 3 rise 2
```

Health check gọi HTTP endpoint của từng Nginx node. `fall 3` yêu cầu ba lần kiểm tra thất bại liên tiếp trước khi đánh dấu node down; `rise 2` yêu cầu hai lần thành công liên tiếp để đưa node trở lại. Tham số cụ thể cần cân nhắc theo thời gian phát hiện và false positive chấp nhận được.

Không dùng cấu hình HTTP lab này làm edge public hoàn chỉnh: chưa có TLS, ACL, logging, timeout, rate limit hoặc bảo vệ HA cho chính HAProxy. Nếu đưa LB vào production, phải thiết kế HA cho LB và giới hạn backend port chỉ nhận traffic từ LB.

### Bước 3 — kiểm tra cấu hình và gửi request

Kiểm tra Nginx trên từng node bằng `nginx -t`; kiểm tra HAProxy bằng công cụ kiểm tra cấu hình của phiên bản đang cài (ví dụ `haproxy -c -f /etc/haproxy/haproxy.cfg`). Reload từng service theo quy trình của môi trường.

Gửi nhiều request qua public/lab endpoint của LB:

```bash
for i in $(seq 1 20); do
    curl -sS http://<LB_ADDRESS>/healthz
done
```

Có thể thêm header định danh node trong lab để nhìn thấy phân phối, nhưng không giữ header debug hoặc lộ topology trong response production.

### Bước 4 — giả lập một node lỗi

Trong lab, dừng Nginx A hoặc chặn LB kết nối tới port 8080 của node A. Quan sát:
- HAProxy phát hiện health check thất bại.
- Node A bị loại khỏi pool.
- Request mới tiếp tục tới node B.
- Kết nối đang mở tới A có thể bị reset; client cần retry/reconnect phù hợp.
- Khi A trở lại, nó chỉ được nhận traffic sau khi health check thành công đủ số lần.

Đo thời gian từ khi node lỗi tới khi LB ngừng gửi traffic. So sánh với mục tiêu RTO của dịch vụ.

### Bước 5 — kiểm tra capacity sau failover

Tạo traffic thử nghiệm ở mức gần peak dự kiến trong môi trường lab. Xác minh node B còn đủ CPU, memory, connection và bandwidth khi A bị loại. Nếu B quá tải, hệ thống có redundancy trên sơ đồ nhưng chưa có capacity HA thực tế.

### Bước 6 — khôi phục và hoàn nguyên

Khởi động lại Nginx A, kiểm tra health endpoint và đợi LB đưa node trở lại pool. Xóa rule firewall thử nghiệm, khôi phục cấu hình ban đầu và xác nhận cả hai node healthy. Không thực hiện thao tác failover phá hủy trên production khi chưa có kế hoạch và cửa sổ bảo trì.

## 14. Chẩn đoán lỗi HA và load balancer

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Cả hai Nginx node khỏe nhưng domain không truy cập được | LB hoặc DNS/entry endpoint lỗi | Kiểm tra DNS, public endpoint, listener và health của LB |
| Một Nginx node không nhận traffic | Health check sai path/host, firewall hoặc node bị đánh dấu down | Gọi trực tiếp health endpoint từ LB network; xem target health và access log |
| LB đánh dấu node healthy nhưng request vẫn 502 | Probe chỉ kiểm tra process, route/upstream thực tế lỗi | Dùng readiness/synthetic check phù hợp và xem Nginx error log |
| Một node trả response khác node còn lại | Config drift, content version, certificate hoặc module khác nhau | So sánh config revision, Nginx version, module và artifact |
| Client IP trong log thành IP LB | Chưa cấu hình Real IP hoặc trust CIDR sai | Kiểm tra XFF/PROXY protocol, `set_real_ip_from` và firewall |
| Header X-Forwarded-Proto sai | LB không ghi đè header hoặc TLS terminate ở hop khác dự kiến | Kiểm tra TLS topology và header tại từng hop |
| Node lỗi nhưng LB vẫn gửi traffic | Health interval/fall threshold quá chậm hoặc health check không đại diện | Điều chỉnh probe, timeout, fall/rise và kiểm thử lỗi |
| Node vừa phục hồi bị quá tải | Đưa node trở lại full traffic quá nhanh hoặc cache cold | Warm-up, gradual traffic ramp/slow start nếu LB hỗ trợ |
| Một node bị dồn traffic | Sticky session, source IP hash, weight hoặc connection lifetime | Kiểm tra thuật toán, NAT, affinity và active connection |
| WebSocket/gRPC bị reset khi failover | Connection hiện tại không thể chuyển sang node khác | Thiết kế reconnect/resume và drain trước maintenance |
| DNS đổi IP nhưng client vẫn tới endpoint cũ | Resolver cache, TTL hoặc connection pool | Kiểm tra resolver/client cache; dùng LB health-based endpoint cho failover nhanh |
| VIP không chuyển sang standby | VRRP/Keepalived, network advertisement hoặc health tracking lỗi | Kiểm tra peer state, priority, interface, firewall và split-brain |
| Hai LB cùng nhận mình là active | Split-brain hoặc network partition | Kiểm tra VRRP advertisement, fencing và cơ chế sở hữu VIP |
| Quota per-IP khác nhau giữa Nginx node | Rate limit zone chỉ chia sẻ trong một instance | Đặt quota toàn cụm ở gateway/service dùng chung hoặc tính tổng quota theo số node |
| ACME challenge thất bại ngẫu nhiên | Challenge chỉ tồn tại trên một node nhưng LB phân phối sang node khác | Phục vụ challenge ở edge, shared store hoặc DNS-01 |
| Failover hoạt động nhưng node còn lại trả 5xx | Capacity N+1 không đủ hoặc backend chung lỗi | Đo peak sau failover và kiểm tra downstream capacity |
| Load balancer trở thành SPOF | Chỉ có một LB instance/zone | Dùng managed HA LB hoặc cặp LB có failover được kiểm chứng |

### Trình tự khoanh vùng

1. Xác định client có resolve đúng DNS và kết nối tới entry endpoint không.
2. Kiểm tra LB listener, target pool, health state và failure domain.
3. Gọi health endpoint từng Nginx node từ đúng network của LB.
4. Đối chiếu cấu hình, certificate, version, module và artifact giữa các node.
5. Kiểm tra XFF/PROXY protocol, TLS termination và header ở từng hop.
6. Xem access/error log cùng request ID trên LB, Nginx và application.
7. Kiểm tra session affinity, long-lived connection, cache, quota và retry.
8. Đo capacity sau khi loại một node hoặc một zone.
9. Thử failover có kiểm soát và ghi RTO, lỗi request, connection reset, thời gian phục hồi.

## 15. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Vì sao hai Nginx node phía sau một load balancer duy nhất chưa loại bỏ mọi SPOF?

*Gợi ý:* Load balancer đó vẫn là điểm vào duy nhất; nếu nó chết, client không thể tới hai Nginx node.

**Bài 2.** Layer 4 load balancer khác Layer 7 ở điểm nào?

*Gợi ý:* Layer 4 xử lý theo kết nối/protocol; Layer 7 hiểu HTTP và có thể định tuyến theo host, path, header hoặc cookie.

**Bài 3.** Health check TCP thành công chứng minh điều gì?

*Gợi ý:* Chỉ chứng minh listener chấp nhận kết nối; không chứng minh route, certificate hoặc application upstream hoạt động.

**Bài 4.** Active-active có lợi thế gì so với active-passive?

*Gợi ý:* Các node đều phục vụ traffic và sử dụng capacity bình thường; khi một node lỗi, node còn lại có thể tiếp tục nếu đủ capacity.

**Bài 5.** Vì sao DNS failover không đảm bảo chuyển traffic ngay lập tức?

*Gợi ý:* Resolver, OS và ứng dụng có thể cache DNS lâu hơn TTL hoặc giữ connection tới IP cũ.

**Bài 6.** VRRP/Keepalived giải quyết vấn đề gì?

*Gợi ý:* Cho phép một node standby tiếp quản VIP khi node active lỗi trong môi trường mạng hỗ trợ cơ chế đó; không thay thế LB đa vùng.

**Bài 7.** Nếu TLS kết thúc tại LB, backend Nginx có thể ghi `$scheme` là gì?

*Gợi ý:* Có thể là `http` nếu hop LB → Nginx dùng HTTP; scheme bên ngoài cần được LB truyền bằng header tin cậy và ghi log ở edge.

**Bài 8.** Vì sao không nên tin mọi X-Forwarded-For?

*Gợi ý:* Client có thể tự gửi header giả; chỉ tin header từ LB đã xác thực và giới hạn network.

**Bài 9.** Session lưu trong local memory ảnh hưởng failover như thế nào?

*Gợi ý:* Request tiếp theo có thể tới node khác và mất session; nên dùng shared store hoặc token stateless.

**Bài 10.** N+1 capacity có ý nghĩa gì?

*Gợi ý:* Sau khi mất một node, capacity còn lại vẫn đủ phục vụ peak traffic ở mức utilization mục tiêu.

**Bài 11.** Vì sao WebSocket không tự chuyển sang Nginx node khác khi LB đánh dấu node hiện tại unhealthy?

*Gợi ý:* TCP connection đang mở gắn với node cũ; kết nối cần được đóng và client reconnect tới node còn sống.

**Bài 12.** Nginx `limit_req_zone` có đồng bộ counter giữa hai máy Nginx không?

*Gợi ý:* Không. Shared memory zone chỉ chia sẻ giữa worker của cùng instance; quota toàn cụm cần được áp dụng ở tầng dùng chung.

**Bài 13.** Nếu ACME HTTP-01 challenge chỉ nằm trên một node, điều gì có thể xảy ra?

*Gợi ý:* LB có thể chuyển challenge request tới node khác không có token và xác thực domain thất bại.

**Bài 14.** Cần đo gì khi kiểm thử failover một Nginx node?

*Gợi ý:* Thời gian phát hiện/loại node, request lỗi, connection reset, tải node còn lại và thời gian phục hồi.

**Bài 15.** Vì sao cần canary khi cập nhật cấu hình nhiều Nginx node?

*Gợi ý:* Phát hiện config drift hoặc lỗi cấu hình trên một node trước khi rollout làm ảnh hưởng toàn bộ pool.

## 16. Checklist triển khai và kết luận

- [ ] Vẽ đầy đủ entry layer, LB, Nginx nodes, application upstream và các dependency.
- [ ] Liệt kê SPOF ở DNS, LB, network, zone, certificate, storage, config và backend.
- [ ] Chọn active-active hoặc active-passive theo capacity, state và khả năng vận hành.
- [ ] Triển khai LB có HA thực sự; không để một LB instance đơn lẻ làm entry SPOF.
- [ ] Đặt Nginx node qua các host/rack/availability zone độc lập nếu có thể.
- [ ] Dùng health check phù hợp: TCP, TLS, liveness, readiness hoặc synthetic.
- [ ] Cấu hình trusted proxy, XFF/PROXY protocol và TLS topology nhất quán.
- [ ] Giữ cấu hình, version, module, certificate, content và secret đồng bộ giữa node.
- [ ] Thiết kế session, upload, cache và rate limit để hiểu rõ trạng thái local/shared.
- [ ] Tính N+1 capacity với peak traffic và headroom sau khi mất node/zone.
- [ ] Theo dõi target health, request/error rate, latency, connection, backend saturation và certificate expiry.
- [ ] Triển khai rolling/canary, drain node trước maintenance và có rollback.
- [ ] Kiểm thử node failure, LB failover, zone failure, DNS và reconnect của client.
- [ ] Đo RTO, số request lỗi, connection reset và thời gian phục hồi sau mỗi lần diễn tập.
- [ ] Bảo vệ health endpoint, status page, backend listener và log khỏi truy cập trái phép.

**Kết luận:** Nhiều Nginx instance chỉ tạo thành kiến trúc HA khi traffic có thể được chuyển tới node còn khỏe và các lớp dùng chung cũng không trở thành điểm lỗi đơn. Load balancer phía trước cung cấp endpoint ổn định, health-based routing và connection draining; bản thân LB phải có HA, health check phải phản ánh đúng readiness và các node phải được phân bố qua failure domain. Cấu hình, certificate, session, cache, log và quota cần được thiết kế cho nhiều instance; capacity phải đủ theo nguyên tắc N+1. Hãy kiểm chứng bằng failure test có kiểm soát, đo RTO và xác nhận client có thể reconnect trước khi xem hệ thống là sẵn sàng cao.

### Tài liệu tham khảo chính thức

- [NGINX — HTTP Load Balancing](https://nginx.org/en/docs/http/load_balancing.html): upstream load balancing và các thuật toán.
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream server, weight, health/failure parameters và shared zone.
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxy và client IP.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy headers, timeouts và upstream behavior.
- [NGINX Plus — Health Checks](https://nginx.org/en/docs/http/ngx_http_upstream_hc_module.html): active health check trong NGINX Plus.
- [Keepalived Documentation](https://www.keepalived.org/documentation/): VRRP, virtual IP và health tracking.
- [HAProxy Configuration Manual](https://docs.haproxy.org/): frontend/backend, health check, balancing và connection management.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): phân biệt probe và điều phối traffic.
