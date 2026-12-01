# Lập bản đồ luồng kết nối, cổng và quyền truy cập mạng

Trước khi đưa một dịch vụ vào production, nhóm cần biết chính xác thành phần nào kết nối đến dịch vụ, dịch vụ gọi đi đâu, giao thức và cổng nào được sử dụng, lưu lượng đi qua những lớp kiểm soát nào và danh tính nào được phép truy cập. Một sơ đồ kiến trúc có các hộp và mũi tên là điểm khởi đầu; hồ sơ vận hành cần đi xa hơn bằng cách mô tả từng luồng kết nối, mục đích, chủ sở hữu, quyền truy cập và bằng chứng xác minh trong môi trường triển khai thực tế.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, bản đồ kết nối là đầu vào cho đánh giá mức sẵn sàng vận hành của dịch vụ. Module xem xét quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy nhóm cần hiểu đường đi của lưu lượng để dự báo phụ thuộc, xác định bề mặt tấn công, kiểm tra khả năng quan sát và chuẩn bị xử lý sự cố mạng. Operational Readiness Review (ORR) cần dựa trên bằng chứng rằng các luồng cần thiết hoạt động đúng và các luồng không cần thiết bị chặn.

Một dịch vụ có thể chạy tốt trong môi trường thử nghiệm nhưng không khởi động được ở production vì thiếu DNS record, route, firewall rule, quyền security group, certificate hoặc quyền gọi dịch vụ phụ thuộc. Ngược lại, một rule mạng mở quá rộng có thể khiến dịch vụ hoạt động nhưng tạo ra bề mặt truy cập không cần thiết. Bản đồ kết nối giúp nhóm phát hiện cả hai loại vấn đề trước khi phát hành.

## 1. Mục tiêu và phạm vi của bản đồ kết nối

Bản đồ kết nối mô tả những đường truyền dữ liệu mà dịch vụ cần để thực hiện hành vi nghiệp vụ và vận hành. Mỗi đường kết nối cần trả lời được:

- Thành phần nguồn nào khởi tạo kết nối và thành phần đích nào nhận kết nối?
- Kết nối đi theo hướng nào, qua mạng hoặc ranh giới tin cậy nào?
- Dùng giao thức, port, hostname, DNS và cơ chế mã hóa nào?
- Danh tính nào được xác thực và quyền nào được cấp?
- Lớp kiểm soát mạng nào cho phép hoặc chặn lưu lượng?
- Timeout, retry, connection pool và giới hạn lưu lượng được cấu hình ra sao?
- Ai sở hữu hai đầu kết nối và ai chịu trách nhiệm khi đường truyền lỗi?
- Có thể chứng minh kết nối hoạt động và được kiểm soát bằng nguồn dữ liệu nào?

Phạm vi cần bao gồm các luồng sau:

| Nhóm luồng | Mô tả | Ví dụ |
|---|---|---|
| North-south ingress | Lưu lượng từ bên ngoài ranh giới môi trường đi vào | Client → CDN/WAF → Load Balancer → API |
| North-south egress | Lưu lượng từ môi trường đi ra hệ thống bên ngoài | Service → Payment Provider |
| East-west | Giao tiếp giữa workload hoặc service trong môi trường | API → Database, Service A → Service B |
| Control plane | Kết nối phục vụ quản trị, điều khiển hoặc cấu hình hạ tầng | Cluster → API server, agent → control endpoint |
| Operations/management | Kết nối của operator và công cụ vận hành | Bastion/VPN → Admin endpoint |
| Data/replication | Kết nối truyền dữ liệu, đồng bộ hoặc backup | Database primary → replica, workload → object storage |
| Observability | Kết nối gửi metric, log, trace hoặc nhận cấu hình giám sát | Agent → telemetry collector |

Đừng bỏ qua luồng ít xuất hiện như backup, certificate renewal, DNS, identity provider, secret manager, health check, telemetry export hoặc truy cập khẩn cấp. Các luồng này có thể không nằm trên request path thông thường nhưng cần thiết để dịch vụ vận hành và phục hồi.

## 2. Xác định ranh giới mạng và vùng tin cậy

Trước khi liệt kê port, cần xác định dịch vụ được triển khai ở đâu và những ranh giới nào phân tách các vùng có mức tin cậy khác nhau. Ranh giới có thể là VPC/VNet, subnet, security zone, namespace, cluster, network segment, vùng public/private hoặc ranh giới giữa tổ chức với nhà cung cấp.

### 2.1. Những vùng thường gặp

| Vùng | Thành phần điển hình | Câu hỏi cần làm rõ |
|---|---|---|
| Internet/public edge | CDN, WAF, public load balancer, API gateway | Endpoint nào được công khai? TLS kết thúc ở đâu? |
| DMZ/edge subnet | Reverse proxy, ingress controller, gateway | Lưu lượng được chuyển tiếp đến backend nào? |
| Application/private subnet | API, worker, service nội bộ | Workload nào được phép gọi nhau? |
| Data subnet | Database, cache, broker, storage endpoint | Chỉ workload nào được phép kết nối? Có private endpoint không? |
| Management zone | Bastion, VPN, admin tools, control plane | Ai được truy cập và mọi thao tác có audit không? |
| Shared platform zone | DNS, identity, secrets, observability, artifact registry | Dịch vụ phụ thuộc vào endpoint dùng chung nào? |
| External provider zone | Payment, email, SaaS, partner API | Kết nối qua internet, private link hay VPN? Ai sở hữu allowlist? |

Đây là cách phân vùng khái niệm. Tên vùng, cách chia subnet và cơ chế cô lập tùy nền tảng. Một VPC không mặc nhiên là ranh giới tin cậy duy nhất; workload trong cùng VPC vẫn có thể cần network policy và xác thực riêng.

### 2.2. Sơ đồ vùng và luồng kết nối

Sơ đồ nên thể hiện vùng mạng, ranh giới tin cậy, điểm kiểm soát và hướng lưu lượng. Ví dụ khái niệm:

```mermaid
flowchart LR
    U[External Client] -->|HTTPS 443| EDGE[Public Edge / WAF]
    EDGE -->|HTTPS 443| GW[API Gateway / Ingress]
    GW -->|HTTPS 8443| APP[Application Service]
    APP -->|TLS DB 5432| DB[(Private Database)]
    APP -->|TLS Broker 9093| MQ[(Message Broker)]
    APP -->|HTTPS 443 egress| EXT[External Provider]
    APP -->|HTTPS 4317| OBS[Telemetry Collector]
    OPS[Operator via VPN] -->|HTTPS 9443| ADMIN[Management Endpoint]
```

Port trong sơ đồ chỉ là ví dụ minh họa, không phải giá trị mặc định bắt buộc. Khi lập hồ sơ thật, dùng port và giao thức đã xác minh từ cấu hình triển khai. Nếu TLS kết thúc ở edge rồi được thiết lập lại đến backend, hãy vẽ hai đoạn kết nối riêng và ghi rõ nơi mã hóa kết thúc/bắt đầu.

### 2.3. Ranh giới tin cậy và dữ liệu nhạy cảm

Đánh dấu nơi lưu lượng đi qua ranh giới tổ chức, internet, nhà cung cấp hoặc vùng có quyền quản trị khác nhau. Ghi rõ loại dữ liệu được truyền qua từng luồng: dữ liệu công khai, dữ liệu nghiệp vụ, dữ liệu cá nhân, thông tin xác thực hoặc bí mật. Không đưa secret, private key, token hay dữ liệu cá nhân thật vào sơ đồ và bảng kiểm kê.

Luồng dữ liệu nhạy cảm cần có biện pháp phù hợp như TLS, xác thực service identity, authorization, quản lý certificate, logging an toàn và hạn chế quyền truy cập. Network segmentation giảm phạm vi tiếp cận nhưng không thay thế xác thực và phân quyền ở tầng ứng dụng.

## 3. Lập danh mục từng luồng kết nối

Mỗi mũi tên trên sơ đồ cần tương ứng với một bản ghi có thể kiểm tra. Không chỉ ghi “Application kết nối Database”; cần nêu nguồn, đích, hướng, protocol, port, mục đích, quyền và owner.

### 3.1. Trường thông tin tối thiểu

| Trường | Nội dung |
|---|---|
| `flow_id` | Mã định danh ổn định cho luồng |
| Tên/mục đích | Chức năng nghiệp vụ hoặc vận hành cần kết nối |
| Source | Workload, subnet, namespace, account hoặc nhóm người dùng khởi tạo |
| Destination | Service, hostname, IP range, endpoint hoặc hệ thống nhận |
| Direction | Ingress, egress hoặc east-west; chiều khởi tạo kết nối |
| Protocol | TCP, UDP, HTTP, HTTPS, gRPC, DNS, SSH hoặc protocol chuyên biệt |
| Port | Port đích và dải port nguồn nếu có yêu cầu đặc biệt |
| DNS/endpoint | FQDN, service discovery name, private/public endpoint |
| Encryption | TLS/mTLS, phiên bản/chính sách và nơi terminate TLS |
| Authentication | Workload identity, certificate, token hoặc cơ chế tương đương |
| Authorization | Role, scope, policy hoặc quyền tài nguyên cần thiết |
| Network control | Firewall, security group, ACL, route, network policy, WAF hoặc proxy |
| Timeout/retry | Timeout kết nối, timeout request, retry và backoff |
| Capacity | Connection limit, concurrency, rate limit và bandwidth nếu cần |
| Owner | Nhóm sở hữu nguồn, đích và rule mạng |
| Criticality | Mức độ ảnh hưởng nếu luồng không hoạt động |
| Evidence | Cấu hình, log kết nối, test, dashboard và ngày xác minh |

Một luồng có thể cần nhiều bản ghi nếu đi qua nhiều hop hoặc có các chính sách khác nhau. Ví dụ, Client → WAF và WAF → Gateway là hai kết nối riêng. Không gộp thành một dòng “Client truy cập API” nếu cách mã hóa, owner hoặc firewall policy khác nhau.

### 3.2. Xác định chiều kết nối

Ghi chiều theo bên khởi tạo kết nối, không chỉ theo hướng dữ liệu phản hồi. Một kết nối TCP do application mở đến database là egress từ application và ingress vào database; response của database quay lại trên cùng phiên kết nối. Với stateful firewall, rule cho kết nối khởi tạo và lưu lượng trả về có thể được xử lý khác nhau.

Với callback hoặc webhook, xác định bên nào thực sự mở kết nối. Nếu provider gọi webhook endpoint của dịch vụ, đó là ingress từ provider. Nếu dịch vụ polling provider, đó là egress từ dịch vụ. Cách phân biệt này ảnh hưởng trực tiếp đến firewall rule, allowlist, TLS và trách nhiệm xử lý.

## 4. Kiểm kê protocol và port

Port xác định điểm nhận của một dịch vụ trên transport protocol. Port TCP và UDP là hai không gian riêng; cùng một số port có thể được sử dụng cho ứng dụng khác nhau trên hai protocol. Một bản ghi port cần gắn với source, destination, protocol và mục đích cụ thể.

### 4.1. Các port thường gặp

| Port/protocol thường gặp | Công dụng phổ biến | Lưu ý vận hành |
|---|---|---|
| TCP 80 | HTTP không mã hóa | Thường chỉ dùng để redirect hoặc trong mạng được kiểm soát theo chính sách |
| TCP 443 | HTTPS | Xác minh TLS, hostname, certificate và nơi kết thúc TLS |
| UDP/TCP 53 | DNS | UDP thường dùng cho truy vấn; TCP cũng cần cho một số phản hồi/transfer theo cấu hình |
| TCP 22 | SSH | Hạn chế nguồn truy cập, ưu tiên bastion/VPN và audit |
| TCP 25/465/587 | SMTP hoặc submission theo cấu hình | Phụ thuộc nhà cung cấp và phương thức mã hóa/xác thực |
| TCP 5432 | PostgreSQL mặc định thường dùng | Chỉ mở từ workload cần truy cập; có thể được thay đổi |
| TCP 3306 | MySQL mặc định thường dùng | Xác minh cấu hình thực tế và TLS |
| TCP 6379 | Redis mặc định thường dùng | Không công khai trực tiếp; xác minh ACL/TLS nếu nền tảng hỗ trợ |
| TCP 5672/5671 | AMQP thường dùng, 5671 thường dành cho TLS | Xác minh listener, vhost, authentication và TLS |
| TCP 9092/9093 | Kafka listener thường dùng trong một số cấu hình | Listener/port phụ thuộc cấu hình; kiểm tra advertised listener và TLS |
| TCP 4317/4318 | OpenTelemetry OTLP gRPC/HTTP thường dùng | Xác minh protocol, endpoint và chính sách truyền telemetry |

Các số port trên là quy ước phổ biến, không phải bằng chứng rằng hệ thống đang dùng chúng. Dịch vụ có thể dùng port khác, proxy hoặc service mesh có thể thay đổi đường đi. Luôn lấy giá trị từ cấu hình runtime, manifest, service catalog hoặc tài liệu endpoint được owner xác nhận.

### 4.2. Port đích và port nguồn tạm thời

Trong kết nối client-server thông thường, client chọn một ephemeral source port và kết nối đến destination port của server. Firewall stateful thường cho phép traffic trả về của phiên đã được khởi tạo, nhưng stateless ACL có thể cần rule chiều về rõ ràng.

Không mở toàn bộ dải port nguồn như port dịch vụ đích. Ghi rõ port đích cần cho phép và cách xử lý traffic trả về theo loại firewall. Nếu ứng dụng cần inbound callback trên port riêng, đó là một listener khác và phải được kiểm kê như một điểm vào.

### 4.3. Port listener, container port và service port

Trong môi trường container/orchestrator, cần phân biệt:

- **Container/listener port:** port mà tiến trình thực sự bind bên trong container hoặc host.
- **Service port:** port được expose qua service abstraction hoặc load balancer.
- **Target port:** port đích mà service chuyển tiếp đến workload.
- **NodePort/host port:** port được expose trên node hoặc host nếu kiến trúc sử dụng.
- **External port:** port mà client bên ngoài nhìn thấy.

Các port có thể khác nhau. Ví dụ, client kết nối HTTPS đến external port 443, load balancer chuyển đến service port 443, sau đó target port 8443 trong container. Ghi một giá trị duy nhất là 443 sẽ không đủ để debug nếu target port bị cấu hình sai.

## 5. DNS, service discovery và định tuyến

Kết nối thường bắt đầu bằng tên dịch vụ, không phải IP cố định. DNS hoặc service discovery chuyển tên thành địa chỉ đích và có thể thay đổi theo môi trường, region, health hoặc topology.

### 5.1. Những điều cần ghi nhận

- FQDN hoặc service name mà caller sử dụng.
- DNS zone và resolver được sử dụng.
- Public hay private DNS, split-horizon nếu có.
- TTL, caching behavior và thời gian hội tụ khi thay đổi record.
- CNAME, A/AAAA record hoặc cơ chế discovery liên quan.
- Endpoint thực tế được trả về theo từng môi trường/region.
- Route table, NAT gateway, proxy hoặc private endpoint trên đường đi.
- Hành vi khi DNS không phân giải được hoặc trả địa chỉ không còn hợp lệ.

Không hard-code IP nếu endpoint có thể thay đổi theo load balancer, autoscaling hoặc failover, trừ khi kiến trúc yêu cầu và có quy trình cập nhật. Nếu dùng IP allowlist của nhà cung cấp, cần biết IP egress thực tế sau NAT và quy trình cập nhật khi thay đổi.

### 5.2. Định tuyến và điểm trung gian

Vẽ các hop quan trọng như CDN, WAF, load balancer, ingress, reverse proxy, service mesh sidecar, NAT, firewall, VPN hoặc private link. Ghi rõ mỗi hop có thay đổi source IP, terminate TLS, rewrite header, áp dụng policy hay giới hạn lưu lượng không.

```mermaid
flowchart LR
    C[Client] --> DNS[DNS Resolution]
    DNS --> W[WAF / Edge]
    W --> LB[Load Balancer]
    LB --> ING[Ingress / Gateway]
    ING --> S[Service Workload]
    S --> NAT[NAT / Egress Gateway]
    NAT --> P[External API]
```

Nếu có proxy, service mesh hoặc NAT, log ở hai đầu có thể hiển thị source IP khác nhau. Bản đồ cần nêu vị trí NAT/proxy và header hoặc identity được dùng để truy vết nguồn gọi. Không tin cậy header client-provided như `X-Forwarded-For` nếu chưa xác định proxy tin cậy nào được phép thiết lập hoặc ghi đè.

## 6. Kiểm soát truy cập mạng

Kiểm soát mạng quyết định nguồn nào được phép mở kết nối đến đích nào. Cần áp dụng nguyên tắc quyền tối thiểu: chỉ cho phép luồng có mục đích, giới hạn nguồn, đích, protocol và port; các luồng còn lại bị chặn theo chính sách.

### 6.1. Các lớp kiểm soát thường gặp

| Lớp kiểm soát | Vai trò | Cần xác minh |
|---|---|---|
| Firewall/network ACL | Cho phép hoặc chặn traffic theo IP, protocol, port và direction | Rule, thứ tự ưu tiên, stateful/stateless, log deny |
| Security group | Policy gắn với workload/interface/resource trong cloud | Inbound/outbound source/destination và port |
| Route table | Quyết định next hop của traffic | Default route, peering, NAT, gateway và blackhole route |
| Network policy | Cô lập workload/pod/namespace trong cluster | Selector, ingress/egress policy và default deny |
| WAF/API gateway | Kiểm soát HTTP/API ở tầng ứng dụng | Host/path, method, authentication, rate limit, payload rules |
| Proxy/egress gateway | Kiểm soát outbound và quan sát đích gọi | Allowed domains, TLS policy, identity và audit |
| VPN/private link | Tạo đường kết nối riêng giữa vùng hoặc tổ chức | Peer, route, encryption, failover và owner |
| Service mesh policy | Kiểm soát giao tiếp service-to-service | mTLS, workload identity, authorization policy |

Một luồng có thể đi qua nhiều lớp kiểm soát. Không chỉ ghi “đã mở firewall” mà cần xác định rule cụ thể và cách kiểm tra từ nguồn đến đích. Một security group cho phép kết nối không bảo đảm route tồn tại, DNS phân giải đúng hoặc ứng dụng đang listen trên port đó.

### 6.2. Quy tắc allowlist

Một rule mạng nên có:

- Nguồn cụ thể: workload identity, security group, subnet hoặc CIDR đã được phê duyệt.
- Đích cụ thể: service, resource, hostname hoặc IP range có owner.
- Protocol và port cần thiết.
- Direction và mục đích nghiệp vụ/vận hành.
- Người yêu cầu, người phê duyệt và owner duy trì rule.
- Ngày tạo, thời hạn rà soát hoặc điều kiện hết hiệu lực.
- Bằng chứng kiểm thử và log cho phép/từ chối.

Tránh rule `0.0.0.0/0` hoặc `::/0` cho cổng quản trị, database, broker hay endpoint nội bộ. Nếu một endpoint cần public access, giới hạn ở đúng listener, áp dụng TLS, authentication, WAF/rate limit và kiểm tra các route quản trị không bị expose cùng host.

### 6.3. Ingress và egress

**Ingress** là lưu lượng đi vào workload hoặc vùng mạng. Kiểm kê endpoint public/internal, nguồn được phép, TLS termination, xác thực, giới hạn request và health check. Xác minh load balancer chỉ chuyển tiếp đến backend khỏe và không expose port nội bộ ngoài dự kiến.

**Egress** là lưu lượng workload khởi tạo ra ngoài. Liệt kê mọi dependency như API provider, DNS, identity, telemetry, secrets, package/artifact registry, time service và storage. Egress allowlist theo hostname có thể cần proxy hoặc gateway hỗ trợ DNS-aware policy; firewall chỉ hỗ trợ IP cần tính đến thay đổi địa chỉ và CDN.

Egress rộng làm tăng khả năng workload bị lợi dụng để kết nối đến đích không mong muốn. Hãy xác định danh sách đích cần thiết và cách xử lý khi dependency mới được thêm. Nếu dịch vụ cần truy cập internet tổng quát, phải có lý do, kiểm soát và giám sát rõ ràng.

## 7. Bảo vệ kết nối bằng TLS và danh tính

Network reachability chỉ chứng minh gói tin có thể đi đến endpoint. Nó không chứng minh bên gọi là hợp lệ hoặc được phép thực hiện thao tác.

### 7.1. TLS

Với từng luồng, ghi rõ:

- Có mã hóa khi truyền hay không.
- TLS được terminate ở CDN, load balancer, ingress, proxy hay ứng dụng.
- Có mã hóa lại trên hop tiếp theo không.
- Certificate được cấp, lưu trữ, phân phối và gia hạn thế nào.
- Hostname có khớp certificate không và trust chain có hợp lệ không.
- Chính sách phiên bản TLS/cipher được quản lý ở đâu.
- Alert nào phát hiện certificate sắp hết hạn hoặc handshake failure.

Nếu dùng mTLS, xác định cả server certificate và client certificate, nguồn cấp phát, cách xoay vòng, identity mapping và authorization policy. mTLS xác thực danh tính workload ở tầng kết nối; quyền truy cập tài nguyên vẫn cần được giới hạn theo policy.

### 7.2. Xác thực và phân quyền

Các mô hình thường gặp gồm workload identity, client certificate, OAuth2 access token, signed request hoặc credential do nền tảng quản lý. Không ghi token hoặc private key vào bản đồ kết nối; chỉ ghi loại credential, nguồn cấp phát, cách rotation và owner.

Xác minh riêng:

- Network policy cho phép kết nối từ đâu.
- Authentication xác nhận caller là ai.
- Authorization quyết định caller được làm gì.
- Audit log ghi nhận ai đã truy cập và hành động nào.

Ba lớp đầu giải quyết các câu hỏi khác nhau. Một service nằm trong private subnet vẫn có thể bị truy cập bởi workload không phù hợp nếu policy nội bộ quá rộng. Một token hợp lệ cũng không nên được cấp quyền vượt quá phạm vi cần thiết.

## 8. Kết nối trong môi trường container và Kubernetes

Với workload chạy trong Kubernetes hoặc nền tảng container tương tự, cần lập bản đồ cả kết nối ở cấp cluster và kết nối thực tế giữa pod/service.

### 8.1. Các thành phần cần phân biệt

- Pod/container listener port.
- Service port và targetPort.
- Ingress/Gateway và external load balancer.
- NodePort hoặc hostNetwork nếu có sử dụng.
- CoreDNS hoặc DNS resolver của cluster.
- NetworkPolicy ingress/egress.
- CNI và route giữa node/pod.
- Service mesh sidecar, proxy port và mTLS policy.
- Kết nối từ workload ra database, broker và hệ thống bên ngoài.

Ví dụ Service có thể expose port 80 và chuyển đến container port 8080; Ingress nhận HTTPS 443 rồi forward đến Service. Khi debug, cần kiểm tra từng đoạn: DNS, load balancer, ingress rule, service selector/endpoints, pod readiness, targetPort, network policy và listener trong container.

### 8.2. Ví dụ NetworkPolicy

Đoạn YAML dưới đây minh họa ý tưởng chỉ cho phép pod API nhận kết nối từ namespace ingress trên TCP 8080 và cho phép egress đến DNS resolver. Cần điều chỉnh label, namespace, port DNS và các dependency theo cluster thực tế; NetworkPolicy chỉ có hiệu lực nếu CNI hỗ trợ thực thi.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-restricted-traffic
  namespace: application
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Ví dụ này chưa cho phép API kết nối database, broker, telemetry hoặc external provider. Các luồng đó cần được bổ sung theo đúng dependency đã xác minh. Một policy chọn pod nhưng không có rule phù hợp có thể chặn traffic hợp lệ; hãy kiểm thử cả đường được phép và đường phải bị chặn trước khi áp dụng production.

## 9. Xác minh kết nối từ đầu đến cuối

Một cấu hình có mặt trong repository chưa chứng minh kết nối hoạt động. Cần kiểm tra từ đúng nguồn, trong đúng môi trường và với đúng danh tính.

### 9.1. Các lớp kiểm tra

| Lớp | Công cụ/phương pháp thường dùng | Điều cần xác nhận |
|---|---|---|
| DNS | `dig`, `nslookup`, resolver logs | Tên phân giải đến endpoint mong đợi |
| Route | Route table, `ip route`, flow logs | Có next hop và đường đi hợp lệ |
| TCP reachability | `nc`, `Test-NetConnection`, connection test | Có thể mở TCP đến destination port |
| UDP reachability | Protocol-specific probe, packet/flow logs | Traffic UDP đến đúng endpoint và có phản hồi phù hợp |
| TLS | `openssl s_client`, client handshake logs | Certificate, hostname, chain và TLS policy hợp lệ |
| HTTP/API | `curl`, integration test, synthetic probe | Endpoint, status, auth và response contract đúng |
| Application | Application log, trace, dependency metrics | Request thực sự được xử lý và có kết quả đúng |
| Policy | Firewall/security group/network policy logs | Chỉ luồng được phê duyệt được cho phép |

Các lệnh là ví dụ; dùng công cụ có sẵn và được phép trong môi trường. Một TCP connect thành công không chứng minh API có authentication đúng, database query được phép hay ứng dụng xử lý đúng nghiệp vụ. Cần kiểm tra qua nhiều lớp.

### 9.2. Kiểm tra dương tính và âm tính

- **Positive test:** từ nguồn hợp lệ, kết nối đến đích và port được phê duyệt phải hoạt động.
- **Negative test:** từ nguồn không hợp lệ, kết nối đến port hoặc endpoint không được phép phải bị chặn.
- **Identity test:** caller hợp lệ được xác thực; caller sai hoặc thiếu credential bị từ chối.
- **Authorization test:** identity hợp lệ nhưng thiếu quyền không thể truy cập tài nguyên ngoài scope.
- **Failover test:** khi endpoint hoặc route chính mất, đường dự phòng hoạt động theo thiết kế.
- **Rotation test:** certificate/credential được gia hạn hoặc xoay vòng mà không làm gián đoạn vượt mức chấp nhận.

Negative test rất quan trọng. Chỉ kiểm tra kết nối được phép có thể chứng minh chức năng, nhưng không chứng minh policy đã chặn đúng những đường không cần thiết.

### 9.3. Lưu bằng chứng

Ghi lại môi trường, source workload, destination, thời điểm, protocol/port, identity sử dụng, kết quả, phiên bản cấu hình và người thực hiện. Nếu test thất bại, ghi rõ lớp lỗi: DNS, route, firewall, TLS, authentication, authorization hay application. Tránh đính kèm packet capture hoặc log có chứa credential và payload nhạy cảm vào hồ sơ review.

## 10. Thiết kế timeout, connection pool và giới hạn lưu lượng

Kết nối mạng có thể hoạt động nhưng không đáp ứng được tải production nếu timeout, pool và giới hạn không phù hợp.

Với mỗi luồng quan trọng, xem xét:

- DNS resolution timeout và caching.
- TCP connect timeout và TLS handshake timeout.
- Request/read/write timeout.
- Keep-alive, idle timeout và connection lifetime.
- Maximum connection pool và giới hạn connection ở server.
- Concurrency, queueing và rate limit.
- Retry, backoff, jitter và deadline tổng.
- Circuit breaker và hành vi khi dependency không sẵn sàng.
- MTU, fragmentation và giới hạn payload nếu liên quan.

Timeout ở client, proxy, load balancer và server cần tương thích. Ví dụ, load balancer đóng kết nối trước khi server hoàn tất có thể tạo lỗi 502/504 hoặc kết quả không chắc chắn. Connection pool quá nhỏ gây queueing; pool quá lớn có thể làm database cạn connection. Đặt giá trị dựa trên thử nghiệm tải, giới hạn dependency và ngân sách latency.

Không retry mọi lỗi mạng vô điều kiện. Với thao tác ghi, kết nối bị reset có thể xảy ra sau khi server đã commit. Dùng idempotency key hoặc khả năng tra cứu trạng thái để retry an toàn. Retry nhiều tầng cần có budget chung để tránh khuếch đại tải khi dependency đang suy giảm.

## 11. Các phụ thuộc mạng thường bị bỏ sót

Khi kiểm kê egress và platform dependency, đừng chỉ liệt kê API nghiệp vụ. Một số endpoint phụ trợ rất quan trọng đối với khởi động, xác thực, vận hành và khôi phục.

| Phụ thuộc | Mục đích | Hậu quả khi mất kết nối |
|---|---|---|
| DNS/resolver | Phân giải service name và external hostname | Không tìm được dependency dù dịch vụ đích vẫn khỏe |
| Identity provider/JWKS | Xác thực token hoặc lấy signing keys | Request bị từ chối hoặc token validation lỗi |
| Secrets manager | Lấy credential và certificate | Workload không khởi động hoặc không xoay vòng secret |
| NTP/time service | Đồng bộ thời gian | Token/certificate và timestamp có thể sai |
| Telemetry collector | Gửi metrics/logs/traces | Mất khả năng quan sát hoặc telemetry bị buffer đầy |
| Artifact/package registry | Tải image/package khi deploy hoặc scale | Deployment/scale-out thất bại |
| Certificate authority | Cấp/gia hạn certificate | Kết nối TLS có thể gián đoạn khi certificate hết hạn |
| Backup/object storage | Lưu bản sao và dữ liệu phục hồi | Không thể thực hiện backup/restore đúng kế hoạch |
| License/config/control endpoint | Lấy cấu hình hoặc kiểm tra entitlement | Một số chức năng hoặc workload không thể hoạt động |
| External provider | Thanh toán, email, partner API | Chức năng nghiệp vụ phụ thuộc bị suy giảm |

Với từng dependency, ghi endpoint, DNS, port, protocol, owner, mức quan trọng, timeout, fallback, alert và runbook. Nếu dependency có nhiều endpoint theo region hoặc failover, lập bản đồ cả đường chính và dự phòng.

## 12. Quản lý thay đổi firewall và quyền truy cập

Network rule thường tồn tại lâu hơn thay đổi ứng dụng nếu không có quy trình rà soát. Mỗi yêu cầu mở kết nối nên gắn với mục đích và owner để có thể thu hồi khi không còn cần.

Quy trình thay đổi tham khảo:

1. Người yêu cầu nêu source, destination, direction, protocol, port và lý do nghiệp vụ.
2. Owner của dịch vụ đích và owner mạng xác nhận luồng cần thiết.
3. Security reviewer đánh giá ranh giới tin cậy, dữ liệu và phạm vi quyền.
4. Rule được triển khai qua quy trình quản lý cấu hình/IaC có review.
5. Chạy positive và negative test từ môi trường phù hợp.
6. Lưu change record, rule ID, người phê duyệt và bằng chứng.
7. Đặt thời điểm rà soát hoặc hết hạn cho rule tạm thời.

Không mở rule rộng để “thử cho chạy” rồi quên thu hồi. Nếu cần chẩn đoán, dùng flow logs, firewall logs hoặc test có giới hạn và time-box. Rule khẩn cấp phải có owner, thời hạn và review sau thay đổi.

## 13. Ví dụ ma trận kết nối

Bảng sau minh họa cách mô tả một dịch vụ đặt hàng. Hostname, port và subnet là giả định để trình bày cấu trúc; cần thay bằng giá trị đã xác minh trong hệ thống thực tế.

| ID | Source | Destination | Protocol/port | Mục đích | Kiểm soát chính |
|---|---|---|---|---|---|
| NET-01 | Internet client | `orders.example.test` / public edge | TCP 443 HTTPS | Gọi API đặt hàng | WAF, TLS, rate limit, OIDC |
| NET-02 | Edge gateway | Order API service | TCP 8443 HTTPS | Chuyển tiếp request | Private route, backend TLS, service identity |
| NET-03 | Order API workload | Order database | TCP 5432 TLS | Đọc/ghi đơn hàng | Workload allowlist, DB auth, TLS |
| NET-04 | Order API workload | Message broker | TCP 9093 TLS | Publish event | Egress policy, broker ACL, certificate |
| NET-05 | Notification worker | Email provider endpoint | TCP 443 HTTPS | Gửi thông báo | Egress proxy, provider credential, domain allowlist |
| NET-06 | Workload namespace | Cluster DNS | UDP/TCP 53 | Service discovery | DNS policy và resolver monitoring |
| NET-07 | Workload | Telemetry collector | TCP 4317 gRPC/TLS | Gửi telemetry | Namespace policy, collector auth |
| NET-08 | Operator qua VPN | Admin endpoint | TCP 9443 HTTPS | Vận hành có kiểm soát | VPN group, MFA, RBAC, audit |

### 13.1. Mẫu YAML cho flow record

```yaml
network_flows:
  - id: NET-03
    purpose: "Order API reads and writes order data"
    source:
      workload: order-api
      environment: production
      zone: application-private
    destination:
      service: order-database
      endpoint: "[private database endpoint]"
      zone: data-private
    direction: egress_from_source
    transport:
      protocol: TCP
      destination_port: 5432
      application_protocol: PostgreSQL
      encryption: TLS
    identity:
      authentication: workload_or_database_identity
      authorization: least_privilege_database_role
    controls:
      - source_security_group_or_network_policy
      - destination_firewall_or_security_group
    timeout:
      connect: "[approved value]"
      query: "[approved value]"
    owner:
      source_team: "[application owner]"
      destination_team: "[database owner]"
      network_team: "[network rule owner]"
    evidence:
      config: "[IaC or policy reference]"
      test: "[connectivity and authorization test]"
      verified_at: "[timestamp]"
```

Đây là mẫu hồ sơ, không phải cấu hình triển khai. Không lưu password, token, private key hoặc dữ liệu kết nối bí mật trong file kiểm kê.

## 14. Đưa bản đồ kết nối vào Operational Readiness Review

Reviewer cần xác nhận bản đồ khớp với cấu hình và runtime, đồng thời mỗi luồng quan trọng có owner, kiểm soát và phương án xử lý khi lỗi.

| Câu hỏi ORR | Bằng chứng cần xem |
|---|---|
| Các ingress/egress/east-west flow quan trọng đã được liệt kê? | Network flow inventory, architecture diagram, service catalog |
| Source, destination, protocol và port có chính xác? | Deployment config, listener config, DNS record và endpoint owner |
| Rule mạng có quyền tối thiểu? | Firewall/security group/network policy/IaC và review record |
| Các endpoint quản trị được bảo vệ? | VPN/bastion, MFA, RBAC, audit log và negative test |
| TLS và certificate được quản lý? | TLS config, certificate inventory, rotation test và expiry alert |
| DNS và route có hỗ trợ failover? | DNS/route config, resolver test, failover exercise |
| Egress đến provider có kiểm soát? | Egress allowlist/proxy logs, provider endpoint list và owner |
| Có thể xác định lớp lỗi mạng? | Flow logs, firewall deny logs, DNS/TLS/application metrics |
| Các luồng được phép và bị cấm đã được kiểm thử? | Positive/negative connectivity test và change record |
| Có timeout, capacity và alert phù hợp? | Connection pool config, load test, timeout metrics và runbook |
| Bản đồ có được cập nhật khi thay đổi? | Change process, IaC review và ngày xác minh |

Các phát hiện nên được phân loại theo tác động. Một port database bị expose ra internet, một endpoint admin không có xác thực mạnh hoặc một dependency thiết yếu không có đường dự phòng có thể là điều kiện chặn phát hành. Một rule tạm thời chưa hết hạn có thể cần owner và thời hạn khắc phục. Mọi ngoại lệ phải có người chấp nhận rủi ro theo thẩm quyền, biện pháp giảm thiểu và thời hạn xem xét.

## 15. Runbook cho sự cố kết nối

Runbook mạng cần giúp người trực xác định lớp lỗi và khôi phục dịch vụ an toàn. Không nên bắt đầu bằng việc mở rộng firewall một cách tùy tiện.

Một trình tự điều tra thường dùng:

1. Xác định hành vi người dùng bị ảnh hưởng, thời điểm bắt đầu và phạm vi môi trường/region.
2. Kiểm tra SLI, error rate, latency, timeout và dependency health để xác định tác động.
3. Xác minh DNS: hostname có phân giải được và trả endpoint mong đợi không?
4. Kiểm tra route, NAT, VPN, peering hoặc private endpoint trên đường đi.
5. Kiểm tra firewall/security group/network policy và log allow/deny.
6. Kiểm tra TCP/UDP reachability, listener và service endpoint.
7. Kiểm tra TLS handshake, certificate expiry, hostname và trust chain.
8. Kiểm tra authentication/authorization và credential rotation.
9. Kiểm tra proxy, load balancer, service mesh và health check.
10. Xác minh bằng request nghiệp vụ hoặc synthetic test sau khi khôi phục.

Runbook nên nêu lệnh hoặc dashboard phù hợp với nền tảng, quyền cần thiết, cách escalation và thao tác rollback rule/config. Ghi lại mọi thay đổi mạng trong incident/change record. Nếu một thay đổi tạm thời giải quyết sự cố, đặt hạn thu hồi và review sau sự cố.

### 15.1. Những tình huống cần chuẩn bị

| Tình huống | Dấu hiệu | Hướng điều tra/khắc phục |
|---|---|---|
| DNS resolution failure | Unknown host, NXDOMAIN, timeout | Resolver, zone, record, TTL, upstream DNS |
| Connection refused | Host reachable nhưng không có listener hoặc bị reject | Service health, target port, listener, load balancer target |
| Connection timeout | Không nhận được phản hồi trong thời gian chờ | Route, firewall drop, NAT, endpoint health, network path |
| TLS handshake failure | Certificate/handshake error | Expiry, hostname, CA chain, protocol/cipher, mTLS identity |
| 502/503/504 tại gateway | Backend unhealthy, upstream error hoặc timeout | Gateway route, health check, backend latency, pool và dependency |
| Intermittent packet loss | Lỗi không ổn định, latency dao động | Network telemetry, MTU, congestion, zone/region path |
| Egress blocked | Provider hoặc telemetry endpoint không truy cập được | Egress policy, proxy, DNS, NAT IP allowlist |
| Certificate sắp hết hạn | TLS errors tăng hoặc cảnh báo expiry | Rotation, CA reachability, secret mount/reload |
| Connection exhaustion | Too many connections, pool wait tăng | Pool sizing, leak, server limit, concurrency và retry |
| Rule bị thay đổi ngoài dự kiến | Flow logs deny hoặc đường truy cập mới xuất hiện | IaC/change history, rule owner, rollback và audit |

## 16. Duy trì bản đồ theo vòng đời dịch vụ

Bản đồ kết nối phải được cập nhật khi có thay đổi ảnh hưởng đến đường truyền hoặc quyền truy cập, gồm:

- Thêm/bỏ API, listener, port, hostname hoặc webhook.
- Thay đổi subnet, VPC/VNet, route, NAT, firewall hoặc network policy.
- Thay load balancer, ingress controller, proxy, service mesh hoặc DNS zone.
- Thêm/bỏ dependency, nhà cung cấp, private endpoint hoặc VPN peer.
- Thay đổi TLS termination, certificate, identity hoặc authorization policy.
- Thay đổi deployment topology, namespace, node pool hoặc region.
- Thay đổi quy trình backup, telemetry, secrets hoặc control plane.

Gắn cập nhật bản đồ với pull request/IaC review, change request và release checklist. Tự động thu thập một phần dữ liệu từ cloud inventory, Kubernetes service/ingress/network policy, firewall rule, DNS zone và flow logs có thể giảm bỏ sót; owner vẫn cần xác nhận mục đích, tính cần thiết và quyền truy cập.

Định kỳ đối chiếu bản đồ với cấu hình thực tế và quan sát runtime. Tìm các rule không còn được sử dụng, port listener không có trong hồ sơ, destination mới xuất hiện hoặc traffic bị từ chối bất thường. Không xóa rule chỉ vì không thấy traffic trong một cửa sổ ngắn; cần xác nhận owner và chu kỳ sử dụng, đặc biệt với backup, disaster recovery và tác vụ định kỳ.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ vẽ sơ đồ service, không ghi port/protocol | Không thể triển khai rule hoặc debug chính xác | Có flow inventory gắn với từng hop |
| Chỉ liệt kê ingress, bỏ qua egress | DNS, provider, telemetry hoặc secrets endpoint bị chặn | Kiểm kê outbound và shared platform dependency |
| Ghi port theo mặc định | Cấu hình sai khi listener thực tế đã đổi | Xác minh runtime và phân biệt service/target/external port |
| Không xác định bên khởi tạo | Firewall rule chiều sai hoặc callback bị bỏ sót | Ghi source, destination và direction theo kết nối mở đầu |
| Mở CIDR/port quá rộng | Tăng bề mặt tấn công | Least privilege, allowlist và thời hạn rule |
| Coi private network là đủ bảo mật | Workload nội bộ có thể truy cập lẫn nhau quá rộng | Kết hợp network policy, identity và authorization |
| Không kiểm tra DNS/TLS | TCP hoạt động nhưng request vẫn thất bại | Kiểm tra theo từng lớp từ name resolution đến application |
| Không kiểm thử negative path | Không biết policy có chặn đúng traffic trái phép | Thực hiện negative connectivity và authorization test |
| Không có owner cho rule | Không biết ai xác nhận hoặc thu hồi | Gắn source/destination/network owner và expiry |
| Không cập nhật sau thay đổi | Bản đồ và production drift | Gắn inventory với IaC/change/release process |
| Không có runbook kết nối | Người trực thử mở firewall tùy tiện | Có trình tự điều tra, escalation và rollback |

## 18. Tiêu chí hoàn thành bản đồ kết nối

Bản đồ có thể đưa ra ORR khi đáp ứng các điều kiện sau:

1. Ranh giới mạng, vùng tin cậy và các điểm kiểm soát được mô tả.
2. Các ingress, egress, east-west, management, data và observability flow quan trọng đã được kiểm kê.
3. Mỗi flow có source, destination, direction, protocol, destination port, DNS/endpoint và mục đích.
4. TLS, authentication, authorization và network policy được ghi rõ ở từng ranh giới phù hợp.
5. Firewall/security group/route/network policy có owner, lý do, phạm vi và bằng chứng.
6. Các dependency DNS, identity, secrets, time, telemetry, backup và provider đã được xem xét.
7. Positive test, negative test và các kiểm tra TLS/identity quan trọng đã có kết quả.
8. Timeout, connection pool, capacity, retry và failover được đánh giá cho luồng trọng yếu.
9. Có dashboard, flow logs, alert và runbook hỗ trợ điều tra sự cố kết nối.
10. Có quy trình cập nhật, rà soát và thu hồi rule khi kiến trúc hoặc nhu cầu thay đổi.

Khi từng luồng kết nối có mục đích, chủ sở hữu, quyền tối thiểu và bằng chứng xác minh, nhóm có thể triển khai dịch vụ nhất quán giữa các môi trường, phát hiện sớm phụ thuộc bị thiếu và xử lý sự cố theo từng lớp. Đây là cơ sở để ORR đánh giá mạng và quyền truy cập một cách có thể truy vết trước khi dịch vụ đi vào production.
