# Phân biệt quản lý tài nguyên mạng với kiểm chứng kết nối thực tế

Terraform mô tả và quản lý trạng thái mong muốn của hạ tầng mạng: VPC/VNet, subnet, route table, gateway, firewall rule, load balancer, DNS và các liên kết giữa chúng. Khi terraform plan và terraform apply thành công, Terraform xác nhận các thao tác quản lý tài nguyên đã được thực hiện theo provider và state. Kết quả đó chưa chứng minh ứng dụng thực sự có thể kết nối từ nguồn tới đích.

Kết nối thực tế phụ thuộc đồng thời vào cấu hình mạng, trạng thái resource, route hai chiều, firewall ở mọi lớp, DNS, địa chỉ và port lắng nghe, TLS, hệ điều hành, ứng dụng và vị trí phát probe. Một route có thể tồn tại nhưng next hop không hoạt động; security group có thể cho phép traffic nhưng process đích không listen; DNS có thể trả về IP cũ; một phép thử từ runner ngoài VPC có thể thất bại dù workload nội bộ kết nối bình thường.

Vì vậy, cần tách hai nhiệm vụ: Terraform quản lý resource và quan hệ phụ thuộc; hệ thống kiểm chứng mạng đo hành vi kết nối từ đúng vị trí và theo giao thức thực tế. Hai phần phải được liên kết trong pipeline và observability để có thể giải thích từ HCL tới trải nghiệm của workload.

## 1. Hai câu hỏi khác nhau: resource có đúng và kết nối có chạy?

Quản lý tài nguyên mạng trả lời các câu hỏi như:

- VPC/VNet và subnet có được tạo đúng CIDR không?
- Route table có route tới gateway hoặc network đích không?
- Firewall rule có đúng source, destination, protocol và port không?
- Peering, VPN, transit gateway hoặc private endpoint đã được cấu hình chưa?
- DNS record và load balancer có đúng target không?
- Resource có nằm trong state và có đúng thuộc tính mong muốn không?

Kiểm chứng kết nối thực tế trả lời những câu hỏi khác:

- Máy nguồn có phân giải đúng hostname không?
- Có thiết lập được TCP connection tới địa chỉ và port đích không?
- TLS handshake và chứng thư có hợp lệ không?
- HTTP request có nhận được response mong đợi không?
- Kết nối có hoạt động theo cả hai chiều và qua đúng đường đi không?
- Latency, packet loss, throughput và availability có đạt SLO không?

Terraform có thể xác nhận cấu hình route hoặc firewall đã được gửi tới provider. Một probe từ workload thật mới cho biết traffic có đi qua toàn bộ đường truyền và được dịch vụ đích xử lý hay không.

## 2. Mô hình nhiều lớp của một kết nối

Một kết nối giữa hai workload thường đi qua nhiều lớp:

~~~text
Application / client
        |
        v
DNS resolution
        |
        v
Source host / subnet
        |
        v
Source route table
        |
        v
Firewall / security policy
        |
        v
Gateway / peering / VPN / transit
        |
        v
Destination route table
        |
        v
Destination firewall
        |
        v
Host firewall / listener
        |
        v
Application response
~~~

Một request chỉ thành công khi các lớp cần thiết đều cho phép. Với TCP, cần đường đi và đường về; với UDP, ứng dụng phải xử lý datagram và phản hồi theo giao thức; với HTTPS, DNS, TCP và TLS đều phải hoạt động trước khi kiểm tra được response ở tầng ứng dụng.

Không phải mọi môi trường đều có cùng các thành phần. Cloud provider có thể dùng security group, network security group, network ACL, route table, firewall appliance, service endpoint hoặc policy khác nhau. Hãy xác định các lớp áp dụng cho topology cụ thể thay vì giả định một mô hình duy nhất.

## 3. Resource graph trong Terraform mô tả điều gì?

Terraform xây dựng dependency graph từ tham chiếu giữa resource, data source, module và các biểu thức. Ví dụ, subnet tham chiếu VPC ID, route tham chiếu route table ID và gateway ID, security group rule tham chiếu security group ID.

Ví dụ HCL minh họa trên AWS:

~~~hcl
resource "aws_vpc" "app" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "app-vpc"
  }
}

resource "aws_subnet" "private_a" {
  vpc_id            = aws_vpc.app.id
  cidr_block        = "10.40.10.0/24"
  availability_zone = "ap-southeast-1a"
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.app.id
}

resource "aws_route_table_association" "private_a" {
  subnet_id      = aws_subnet.private_a.id
  route_table_id = aws_route_table.private.id
}
~~~

Terraform hiểu subnet cần VPC và association cần subnet cùng route table. Dependency graph quyết định thứ tự thao tác và giúp Terraform biết resource nào cần cập nhật khi đầu vào thay đổi.

Graph này là graph quản lý resource. Nó không phải bản đồ packet forwarding đầy đủ và không mô phỏng mọi điều kiện runtime như firewall trên host, process listener, DNS resolver thực tế, policy của thiết bị trung gian hoặc trạng thái đường truyền vật lý.

## 4. Route table tồn tại chưa chứng minh đường đi hoạt động

Một route table có thể chứa route tới internet gateway, NAT gateway, virtual appliance, peering connection hoặc transit gateway. Terraform có thể quản lý route và association, nhưng kết nối vẫn có thể thất bại vì:

- Gateway chưa được attach hoặc trạng thái chưa sẵn sàng.
- Route ở chiều ngược lại bị thiếu.
- Network đích không có route quay về source CIDR.
- Firewall hoặc network ACL chặn traffic.
- Next hop không chuyển tiếp protocol/port cần thiết.
- Overlapping CIDR khiến route chọn sai đường.
- BGP session hoặc VPN tunnel chưa hoạt động.
- Route propagation chưa hội tụ.

Kiểm tra cả hai chiều. Với TCP, SYN có thể đi tới đích nhưng SYN-ACK không quay lại nếu route hoặc firewall chiều về bị thiếu. Một route trong bảng nguồn không đủ để kết luận đường đi end-to-end hợp lệ.

## 5. Firewall rule là điều kiện cho phép, không phải phép thử kết nối

Security group, network security group, network ACL và firewall policy mô tả traffic nào được phép theo các thuộc tính như:

- Source/destination CIDR hoặc security identity.
- Protocol: TCP, UDP, ICMP hoặc protocol cụ thể.
- Destination port hoặc port range.
- Hướng ingress/egress.
- Stateful hay stateless behavior.
- Rule priority và thứ tự đánh giá.

Ví dụ security group cho phép HTTPS tới workload:

~~~hcl
resource "aws_security_group" "web" {
  name        = "web-ingress"
  description = "Allow HTTPS from approved clients"
  vpc_id      = aws_vpc.app.id

  ingress {
    description = "HTTPS from corporate network"
    protocol    = "tcp"
    from_port   = 443
    to_port     = 443
    cidr_blocks = ["198.51.100.0/24"]
  }

  egress {
    description = "Outbound traffic"
    protocol    = "-1"
    from_port   = 0
    to_port     = 0
    cidr_blocks = ["0.0.0.0/0"]
  }
}
~~~

CIDR trong ví dụ dùng dải TEST-NET dành cho tài liệu, không phải địa chỉ mạng vận hành. Rule này chỉ thể hiện ý định cho phép traffic; nó không xác nhận client thuộc dải đó có route tới workload hoặc ứng dụng đang listen trên port 443.

Với firewall stateful, response traffic thường được cho phép theo trạng thái kết nối. Với ACL stateless, có thể cần rule riêng cho ephemeral return ports. Phải hiểu semantics của provider và thiết bị trước khi kết luận thiếu hay thừa rule.

## 6. DNS là một lớp độc lập

DNS có thể được quản lý bằng Terraform thông qua zone, record, resolver rule, private hosted zone hoặc forwarding configuration. Tuy nhiên, tạo record thành công không chứng minh client đang truy vấn đúng resolver hoặc nhận được câu trả lời mong muốn.

Các nguyên nhân thường gặp:

- Client dùng resolver khác với resolver đã cấu hình.
- Private zone chưa được liên kết với VPC/VNet nguồn.
- Resolver forwarding rule không áp dụng cho subnet hoặc network đó.
- Cache DNS giữ record cũ.
- TTL khiến thay đổi chưa được nhìn thấy ở mọi client.
- Split-horizon DNS trả lời khác nhau tùy vị trí truy vấn.
- DNSSEC, search suffix hoặc hostname sai.

Kiểm tra từ đúng workload bằng dig hoặc nslookup:

~~~bash
dig app.internal.example
nslookup app.internal.example
~~~

Ghi nhận resolver được sử dụng, CNAME chain, record type, TTL và địa chỉ trả về. So sánh kết quả từ source network và từ một mạng bên ngoài nếu hệ thống có DNS view khác nhau.

## 7. Load balancer và health check

Terraform có thể quản lý listener, target group/backend pool, health check, certificate và rule định tuyến. Việc resource được tạo thành công không chứng minh target đang healthy hoặc ứng dụng nhận được traffic.

Kiểm tra các lớp:

1. Listener có đúng port và protocol không?
2. Certificate và TLS policy có hợp lệ không?
3. Backend/target có được đăng ký đúng không?
4. Health check path, port, protocol và expected status có khớp ứng dụng không?
5. Firewall cho phép load balancer tới backend không?
6. Backend có phản hồi health check từ source address thực tế của load balancer không?
7. Client có resolve đúng endpoint và kết nối tới listener không?

Một health check có thể thành công từ load balancer nhưng request từ client vẫn thất bại do DNS, routing hoặc firewall ở lớp trước. Ngược lại, client có thể kết nối tới listener nhưng tất cả backend đều unhealthy và nhận lỗi 5xx.

## 8. Peering, VPN và transit network

Với kết nối giữa các network, Terraform có thể quản lý peering connection, VPN gateway, customer gateway, transit gateway, route propagation và attachment. Kết nối chỉ hoạt động khi cả hai phía có cấu hình tương ứng và trạng thái control plane/data plane phù hợp.

Checklist cơ bản:

- CIDR hai phía không overlap theo giới hạn của dịch vụ.
- Peering/attachment/tunnel ở trạng thái active.
- Route tới CIDR bên kia tồn tại ở cả hai phía.
- Security group, ACL và firewall appliance cho phép traffic.
- BGP peer và prefix advertisement đúng nếu dùng dynamic routing.
- DNS resolution giữa các network được cấu hình nếu cần.
- Return path không bị asymmetric hoặc bị policy chặn.

Đối với VPN, tunnel status up chưa chứng minh mọi prefix và port đều truyền được. Đối với BGP, session established chưa bảo đảm route mong muốn đã được quảng bá và chọn làm best path. Cần kiểm tra route table thực tế và probe end-to-end.

## 9. Terraform plan/apply xác nhận điều gì?

Terraform plan cho biết Terraform dự kiến tạo, thay đổi, thay thế hoặc xóa resource theo cấu hình, state và dữ liệu provider đọc được. Terraform apply thực thi các hành động được chấp thuận và cập nhật state khi provider báo kết quả.

Chúng hữu ích để xác minh:

- Resource và thuộc tính đã được khai báo đúng.
- Tham chiếu ID và dependency được kết nối.
- Thay đổi route, firewall, DNS hoặc load balancer có trong plan.
- Provider operation hoàn tất theo phản hồi nhận được.
- State phản ánh các resource Terraform quản lý.

Chúng không tự xác minh:

- Client thực sự dùng route hoặc resolver nào.
- Packet có tới được host đích hay không.
- Host firewall có cho phép hay không.
- Process có listen trên port yêu cầu không.
- TLS chain có được client tin cậy không.
- Ứng dụng có trả đúng response và đạt latency/SLO không.

Sau apply, một plan không còn thay đổi có thể cho thấy Terraform configuration đã hội tụ với state. Nó không phải bằng chứng rằng ứng dụng hoạt động end-to-end.

## 10. Thiết kế connectivity matrix

Trước khi viết probe, mô tả rõ luồng cần kiểm tra. Một connectivity matrix có thể gồm:

| Source | Destination | Protocol/port | Expected behavior | Probe location |
|---|---|---|---|---|
| App subnet | Database endpoint | TCP/5432 | TCP handshake thành công | Agent trong app VPC |
| Corporate client | Public HTTPS endpoint | TCP/443 + TLS | Certificate hợp lệ, HTTP 200/3xx theo thiết kế | Corporate network |
| Private workload | Internal DNS resolver | UDP/TCP 53 | Trả đúng private record | Workload subnet |
| Monitoring subnet | Metrics endpoint | TCP/9100 | Endpoint reachable và authenticated | Monitoring VPC |
| VPC A | Service trong VPC B | TCP/8443 | Kết nối qua peering/transit | Workload VPC A |

Ma trận nên nêu rõ source identity, destination hostname/IP, protocol, port, expected status, timeout, tần suất và owner. Không dùng một probe từ laptop hoặc public runner để đại diện cho mọi source network.

## 11. Chọn đúng vị trí chạy probe

Vị trí probe quyết định kết quả có ý nghĩa hay không. Một probe cần chạy từ network vantage point tương ứng với workload thật:

- Private subnet: dùng agent, runner hoặc ephemeral test host trong subnet đó.
- On-premises: chạy từ mạng doanh nghiệp hoặc điểm kết nối VPN/Direct Connect/ExpressRoute.
- Cross-region: probe từ region nguồn thực tế.
- Public endpoint: kiểm tra từ internet vantage point phù hợp với người dùng.
- Service-to-service: probe từ namespace, node hoặc network identity mà ứng dụng sử dụng.

Nếu probe runner nằm ngoài VPC, nó có thể không có route tới private IP. Nếu chạy trong cùng subnet với server, nó có thể bỏ qua firewall hoặc gateway mà client thực tế phải đi qua. Chọn vị trí theo luồng cần xác minh, không theo nơi chạy CI tiện nhất.

## 12. Kiểm tra theo từng tầng giao thức

Một chuỗi kiểm tra nên tăng dần từ network tới application:

| Lớp | Công cụ hoặc phép thử | Điều được xác minh |
|---|---|---|
| DNS | dig, nslookup | Hostname phân giải đúng |
| IP reachability | ping khi ICMP được cho phép | Có phản hồi ICMP từ đích |
| TCP | nc -vz host port, TCP connect probe | Có thể thiết lập TCP connection |
| TLS | openssl s_client, HTTPS client | Handshake, certificate và SNI |
| HTTP | curl -v, health endpoint | Status code, header và response |
| Application | Synthetic transaction | Luồng nghiệp vụ cơ bản hoạt động |

Không phải dịch vụ nào cũng cho phép ICMP. Ping thất bại không chứng minh TCP/HTTPS không hoạt động; ping thành công cũng không chứng minh port ứng dụng mở. Chọn probe theo giao thức mà workload thực sự sử dụng.

## 13. Ví dụ probe TCP và HTTPS

Từ một Linux runner nằm trong source network:

~~~bash
nc -vz db.internal.example 5432
curl --connect-timeout 5 --max-time 15 \
  --fail --show-error https://api.internal.example/health
~~~

Probe TCP chỉ xác nhận kết nối tới port có thể được thiết lập. Nó không xác thực database credentials, query hoặc quyền truy cập. Health endpoint cần được thiết kế để phản ánh dependency phù hợp, không nên trả success khi thành phần thiết yếu đã lỗi.

Để kiểm tra TLS:

~~~bash
openssl s_client \
  -connect api.internal.example:443 \
  -servername api.internal.example \
  -verify_return_error
~~~

Lệnh cần được chạy từ môi trường có CA trust store đúng. Kết quả phải xem xét hostname/SNI, certificate chain, expiration và trust; chỉ thấy TCP connect thành công là chưa đủ.

## 14. Kiểm tra route và đường đi thực tế

Khi probe thất bại, xác minh route tại source và destination:

- Route table gắn với subnet/interface thực tế.
- Next hop được chọn cho destination prefix.
- Route propagation và dynamic route state.
- Network appliance hoặc firewall route.
- Return route từ destination về source.
- NAT translation và source IP sau NAT nếu có.
- Asymmetric routing và policy-based routing.

Các lệnh như ip route, ip route get, traceroute hoặc tracepath có thể giúp trên Linux. Trong cloud, dùng công cụ phân tích đường đi và flow log của provider khi có sẵn. Traceroute có thể bị firewall chặn hoặc hiển thị không đầy đủ; không coi các hop không trả lời là bằng chứng tuyệt đối về điểm đứt.

## 15. Kiểm tra firewall và flow logs

Khi route có vẻ đúng nhưng kết nối thất bại, kiểm tra firewall ở cả hai phía:

- Cloud security group/NSG.
- Network ACL hoặc stateless firewall.
- Host firewall như nftables, iptables hoặc Windows Firewall.
- Firewall appliance, WAF và policy của service mesh.
- Egress policy ở workload hoặc Kubernetes network policy.

Flow log có thể cho biết traffic được accept/reject, source/destination address, port, protocol và interface tùy nền tảng. Flow log thường không giải thích toàn bộ lý do ứng dụng không phản hồi; kết hợp với host logs, firewall logs và packet capture khi được phép.

Nếu rule được Terraform quản lý đã tồn tại nhưng flow log cho thấy reject, kiểm tra rule priority, source IP sau NAT, ephemeral ports, protocol và rule thực tế gắn với interface. Đừng thêm rule rộng cho toàn bộ CIDR chỉ để làm probe thành công.

## 16. Kiểm chứng DNS từ đúng resolver

Để xác minh private DNS:

1. Chạy query từ workload hoặc agent nằm trong network cần kiểm tra.
2. Ghi nhận resolver IP và search domain.
3. Kiểm tra A/AAAA/CNAME/PTR tùy use case.
4. So sánh câu trả lời với record và zone được quản lý.
5. Kiểm tra TTL, cache và thời điểm thay đổi.
6. Kiểm tra forwarding, delegation và liên kết private zone.

Nếu DNS trả đúng IP nhưng TCP probe thất bại, chuyển sang kiểm tra route/firewall/listener. Nếu TCP tới IP hoạt động nhưng hostname không hoạt động, tập trung vào resolver, record, TLS SNI và certificate hostname.

## 17. Kiểm tra ứng dụng và port listener

Ngay cả khi network path thông suốt, service có thể không listen hoặc không xử lý request:

- Process chưa khởi động hoặc crash loop.
- Service chỉ bind vào 127.0.0.1 thay vì interface phù hợp.
- Port thực tế khác port trong security rule.
- Application protocol không khớp listener.
- TLS certificate hoặc SNI không đúng.
- Authentication/authorization từ chối request.
- Dependency như database hoặc cache không reachable.

Trên Linux, ss -lntup có thể cho biết process đang listen ở địa chỉ/port nào. Kiểm tra service logs và health endpoint để tách lỗi mạng khỏi lỗi ứng dụng.

## 18. Dùng Terraform output để cấp thông tin cho probe

Module có thể xuất endpoint hoặc ID cần thiết cho bước kiểm chứng:

~~~hcl
output "private_api_endpoint" {
  value       = aws_lb.internal.dns_name
  description = "DNS name của internal API load balancer"
}
~~~

Pipeline có thể đọc output:

~~~bash
terraform output -raw private_api_endpoint
~~~

Output chỉ cung cấp giá trị mà Terraform biết. Nó không chạy probe và không chứng minh endpoint reachable. Hạn chế output chứa secret; không đưa giá trị nhạy cảm vào artifact hoặc log công khai. Với nhiều environment, xác minh working directory/backend/workspace trước khi đọc output để tránh lấy nhầm endpoint.

## 19. Tổ chức probe trong CI/CD

Một pipeline triển khai mạng có thể tách các stage:

~~~text
Validate HCL and policy
          |
          v
Create and review Terraform plan
          |
          v
Approved Terraform apply
          |
          v
Wait for control-plane convergence
          |
          v
Run probes from source network
          |
          v
Verify DNS, TCP, TLS and application
          |
          v
Publish evidence and deployment result
~~~

Probe nên chạy sau khi provider operation hoàn tất và dịch vụ có thời gian hội tụ hợp lý. Với DNS, route propagation hoặc load balancer target registration, có thể cần retry có giới hạn với backoff. Retry chỉ chấp nhận lỗi transient trong thời gian chờ đã định; không che giấu lỗi cấu hình kéo dài.

Nếu probe bắt buộc thất bại, pipeline cần đánh dấu deployment là chưa đạt và tạo cảnh báo. Không tự động rollback mọi network resource vì rollback cũng có thể làm mất đường quản trị hoặc ảnh hưởng workload đang chạy. Quyết định rollback cần dựa trên blast radius và runbook.

## 20. Kiểm tra hội tụ và retry có giới hạn

Một số dịch vụ cloud có thời gian hội tụ sau khi tạo hoặc cập nhật resource. Probe nên:

- Có connect timeout và total timeout rõ ràng.
- Retry với exponential backoff và jitter.
- Có deadline tổng thể để job không treo vô hạn.
- Phân biệt DNS failure, connection refused, timeout, TLS failure và HTTP error.
- Lưu số lần thử và thời điểm thành công.
- Dừng retry khi lỗi rõ ràng là cấu hình hoặc certificate sai.

Ví dụ pseudocode:

~~~text
deadline = now + 3 minutes
delay = 2 seconds
while now < deadline:
    run DNS and TCP probe
    if expected result:
        mark connectivity passed
        stop
    if failure is non-retryable:
        stop with diagnostic
    sleep(delay + jitter)
    delay = min(delay * 2, 20 seconds)
~~~

Retry không thay thế kiểm tra. Ghi lại thời gian hội tụ giúp phân biệt provisioning chậm với cấu hình sai và giúp đặt timeout hợp lý cho pipeline.

## 21. Observability sau khi triển khai

Probe trong CI là kiểm tra tại một thời điểm. Sau deploy, cần duy trì quan sát liên tục:

- Synthetic monitoring từ nhiều network vantage points.
- DNS query success, latency và answer changes.
- TCP connection success rate và connect latency.
- TLS certificate expiry và handshake errors.
- Load balancer target health và response code.
- VPC/VNet flow logs và firewall deny counters.
- VPN tunnel/BGP status và route count.
- Application health, error rate và latency.

Kết hợp control-plane state với data-plane metrics. Terraform state cho biết resource được quản lý như thế nào; flow log, synthetic probe và application telemetry cho biết traffic thực tế diễn ra ra sao.

## 22. Phân loại lỗi theo triệu chứng

| Triệu chứng | Lớp nên kiểm tra đầu tiên | Bằng chứng cần thu thập |
|---|---|---|
| Hostname không resolve | DNS | Resolver, record, TTL, forwarding |
| Resolve đúng nhưng TCP timeout | Route/firewall/return path | Route table, flow log, probe location |
| TCP connection refused | Host/listener | Port bind, process, host firewall |
| TCP thành công nhưng TLS lỗi | TLS/certificate/SNI | Certificate chain, hostname, trust store |
| TLS thành công nhưng HTTP 5xx | Load balancer/application | Target health, application logs, dependency |
| Chỉ một subnet bị lỗi | Subnet route/ACL/association | Route table association, NACL, source IP |
| Chỉ một chiều bị lỗi | Return route/stateful policy | Route hai chiều, NAT, firewall state |
| Kết nối chập chờn | Capacity/convergence/packet loss | Metrics, flow logs, route changes, saturation |
| Probe CI fail nhưng app hoạt động | Probe vantage point | Runner route, DNS view, source identity |

Phân loại theo triệu chứng giúp thu hẹp phạm vi điều tra trước khi thay đổi Terraform. Mỗi thay đổi hạ tầng cần có plan và review tương ứng; không sửa route/firewall theo phỏng đoán.

## 23. Giới hạn của Terraform check và test

Terraform có các cơ chế như variable validation, precondition, postcondition, check block và terraform test. Chúng hữu ích để kiểm tra điều kiện dữ liệu, quan hệ và behavior của module trong phạm vi mà Terraform/provider có thể đánh giá.

- Variable validation kiểm tra giá trị đầu vào theo biểu thức.
- Preconditions/postconditions kiểm tra điều kiện gắn với resource hoặc data source và có thể làm operation thất bại khi điều kiện không đạt.
- Check block đánh giá assertion và phát cảnh báo khi assertion thất bại; không nên dùng nó làm cổng duy nhất để chặn apply cho mọi yêu cầu.
- terraform test chạy test configuration và assertions theo test files; test có thể dùng mock provider hoặc resource thật tùy cách thiết kế.

Các cơ chế này không tự tạo ra probe từ mọi network source. Một biểu thức so sánh port hoặc CIDR không chứng minh packet tới được đích. Probe runtime cần chạy từ agent/runner có đường đi và identity phù hợp, hoặc dùng công cụ network reachability chuyên dụng của cloud.

Không đặt lệnh kết nối mạng phụ thuộc môi trường vào provisioner chỉ để biến Terraform apply thành bài kiểm tra connectivity. Việc đó trộn lifecycle resource với kiểm chứng dịch vụ, làm retry và destroy khó dự đoán. Tổ chức probe thành bước riêng sau apply và lưu kết quả như deployment evidence.

## 24. Ví dụ ma trận kiểm chứng cho private API

Giả sử một API nội bộ được đặt sau internal load balancer và chỉ workload trong hai subnet ứng dụng được truy cập:

| Nguồn | Đích | Probe | Tiêu chí đạt |
|---|---|---|---|
| App subnet A | api.internal.example:443 | DNS + TCP + TLS + HTTPS | Đúng private IP, certificate hợp lệ, health response đạt |
| App subnet B | api.internal.example:443 | DNS + TCP + TLS + HTTPS | Cùng behavior như subnet A |
| Bastion subnet | api.internal.example:443 | TCP + TLS | Kết nối theo quyền quản trị được phép |
| Public internet | api.internal.example | DNS/public probe | Không có public route/endpoint ngoài thiết kế |

Probe từ subnet A không đại diện cho subnet B nếu hai subnet có route table hoặc network policy khác nhau. Probe public không resolve được private DNS có thể là hành vi đúng; cần đánh giá theo security requirement thay vì coi mọi failure là lỗi.

## 25. Checklist review trước khi apply network change

Trước khi phê duyệt plan:

- [ ] VPC/VNet, subnet và CIDR không overlap ngoài thiết kế.
- [ ] Route table association đúng với subnet.
- [ ] Route hai chiều và next hop đã được xem xét.
- [ ] Gateway, peering, VPN hoặc transit attachment ở trạng thái phù hợp.
- [ ] Firewall rule giới hạn đúng source, destination, protocol và port.
- [ ] Stateful/stateless behavior và ephemeral return ports đã được tính đến.
- [ ] DNS zone, resolver, forwarding và private link đúng phạm vi.
- [ ] Load balancer listener, target, health check và certificate phù hợp.
- [ ] Không có public exposure ngoài mục tiêu.
- [ ] Thay đổi có kế hoạch kiểm chứng sau apply và phương án xử lý lỗi.

## 26. Checklist connectivity verification sau apply

Sau khi Terraform apply hoàn tất:

- [ ] Xác minh đúng account, region, backend và workspace.
- [ ] Đợi control plane và route/DNS propagation hội tụ trong thời hạn quy định.
- [ ] Chạy probe từ đúng source network/vantage point.
- [ ] Kiểm tra DNS resolution và record trả về.
- [ ] Kiểm tra TCP tới đúng destination port.
- [ ] Kiểm tra TLS, hostname, certificate chain và SNI khi dùng HTTPS.
- [ ] Kiểm tra HTTP/application response và dependency thiết yếu.
- [ ] Đối chiếu flow log, firewall log và load balancer health khi probe fail.
- [ ] Lưu timestamp, source, destination, protocol, kết quả và latency.
- [ ] Chỉ đánh dấu deployment đạt khi cả resource checks và connectivity criteria bắt buộc đều đạt.

## 27. Thực hành tốt

Dùng Terraform để quản lý resource, thuộc tính và dependency của network. Dùng plan review để hiểu route, firewall, DNS, gateway và load balancer sẽ thay đổi ra sao. Sau apply, kiểm chứng từ đúng network vantage point bằng các probe theo tầng DNS, TCP, TLS và application; kết hợp flow logs, route diagnostics và telemetry để xác định điểm lỗi.

Giữ connectivity matrix và expected behavior cùng quy trình triển khai. Không suy ra kết nối hoạt động chỉ từ việc resource tồn tại hoặc plan không còn thay đổi. Không mở firewall rộng để làm probe thành công và không tự động rollback network khi chưa hiểu tác động. Lưu bằng chứng kiểm chứng để lần triển khai sau có thể so sánh và điều tra.

Quản lý tài nguyên mạng và kiểm chứng kết nối là hai phần bổ sung cho nhau. Terraform tạo ra cấu hình hạ tầng có thể quản lý và lặp lại; probe thực tế chứng minh workload có thể sử dụng đường kết nối đó theo yêu cầu của dịch vụ.
