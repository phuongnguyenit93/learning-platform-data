# Security group

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích security group trong môi trường cloud và vai trò của nó trong việc giới hạn luồng mạng đến và đi; đọc, phân loại và đánh giá ingress/egress rule; nhận diện các cấu hình mở rộng quá mức như `0.0.0.0/0`, `::/0`, port quản trị công khai hoặc quyền outbound không cần thiết; đồng thời thiết kế phân đoạn theo workload, danh tính và luồng nghiệp vụ. Bạn cũng sẽ biết cách quản lý quyền thay đổi security group, kiểm tra đường mạng thực tế, phát hiện drift, theo dõi flow log và kiểm thử trong phạm vi được phê duyệt.

## 1. Security group là gì?

**Security group** là một cơ chế kiểm soát lưu lượng mạng ở lớp cloud, được gắn với tài nguyên hoặc giao diện mạng để xác định loại kết nối nào được phép đi vào hoặc đi ra. Tùy nhà cung cấp, cơ chế này có thể được gọi là security group, network security group hoặc cloud firewall policy; cách gắn, thứ tự rule và semantics có thể khác nhau.

Security group thường được dùng để:

- Giới hạn nguồn được phép kết nối đến máy ảo, load balancer, database hoặc workload.
- Giới hạn đích mà workload được phép kết nối ra ngoài.
- Tách luồng giữa các lớp web, application, data và management.
- Cho phép giao tiếp giữa các nhóm workload đã được xác định.
- Giảm khả năng di chuyển ngang nếu một tài nguyên bị xâm nhập.
- Thực thi baseline mạng cho môi trường production, staging và development.

Một security group không thay thế toàn bộ network security. Nó thường hoạt động cùng route table, subnet, network ACL, host firewall, load balancer, WAF, proxy, private endpoint và identity policy. Một rule cho phép traffic chỉ là một điều kiện trong đường đi; route, listener, DNS, firewall khác và chính sách ở ứng dụng vẫn quyết định kết nối có thành công và được phép thực hiện hành động hay không.

## 2. Ingress và egress rule

Security group thường mô tả hai hướng lưu lượng:

- **Ingress:** kết nối đi vào tài nguyên được bảo vệ. Rule xác định nguồn, protocol và port được phép đến.
- **Egress:** kết nối do tài nguyên khởi tạo đi ra ngoài. Rule xác định đích, protocol và port được phép.

Ví dụ một kiến trúc ba lớp:

```mermaid
flowchart LR
    U[Internet clients] -->|HTTPS 443| LB[Public load balancer]
    LB -->|App port| APP[Application instances]
    APP -->|Database port| DB[(Private database)]
    APP -->|HTTPS allowlist| EXT[Approved external APIs]
```

Các rule có thể được mô tả ở mức ý tưởng như sau:

| Security group | Hướng | Nguồn/đích | Protocol/port | Mục đích |
|---|---|---|---|---|
| `sg-public-lb` | Ingress | Internet theo yêu cầu sản phẩm | TCP 443 | Nhận HTTPS từ client |
| `sg-app` | Ingress | `sg-public-lb` | TCP 8080 | Chỉ nhận traffic từ load balancer |
| `sg-db` | Ingress | `sg-app` | TCP 5432 | Chỉ cho phép app truy cập database |
| `sg-app` | Egress | API provider được phê duyệt | TCP 443 | Gọi dịch vụ bên ngoài |

Đây là mô hình minh họa. Port, source, destination và cách tham chiếu security group phải khớp kiến trúc thực tế. Không mở database ra Internet chỉ để ứng dụng có thể kết nối thuận tiện.

## 3. Stateful filtering và semantics theo nhà cung cấp

Nhiều security group cloud phổ biến có tính chất **stateful**: khi một kết nối được cho phép, traffic phản hồi của kết nối đó được chấp nhận tự động theo trạng thái kết nối. Điều này khác với một số network ACL stateless, nơi cần cấu hình rule cho cả chiều đi và chiều về.

Ví dụ, nếu app instance khởi tạo kết nối đến database trên TCP 5432 và rule egress/ingress cho phép kết nối đó, traffic phản hồi của kết nối đã thiết lập thường được xử lý theo connection state. Không cần mở một rule ingress rộng từ database về app chỉ để cho phép phản hồi.

Tuy nhiên, cần kiểm tra semantics của nền tảng đang dùng:

- AWS Security Groups là stateful và rule theo mô hình allow; không có rule deny riêng trong security group.
- Azure Network Security Groups có rule allow/deny theo priority và theo dõi trạng thái kết nối.
- Google Cloud VPC firewall rules có semantics và phạm vi áp dụng riêng, gồm hierarchical firewall policy.
- Network ACL hoặc firewall ở subnet/host có thể có semantics khác security group.

Không sao chép cấu hình giữa các nhà cung cấp mà không kiểm tra cách xử lý state, rule priority, implicit deny, explicit deny và phạm vi áp dụng. Một policy trông giống nhau trên giao diện có thể có hiệu lực khác nhau trong dataplane.

### 3.1. Allow và deny

Một số security group kiểu AWS chỉ có rule allow; traffic không khớp rule được phép sẽ bị từ chối ngầm. Với nền tảng có rule deny và priority, thứ tự rule có thể quyết định kết quả. Cần hiểu rõ:

- Có implicit deny hay không?
- Có explicit deny không và deny có ưu tiên hơn allow không?
- Rule nào được kế thừa từ cấp tổ chức, project, subnet hoặc NIC?
- Có rule mặc định được nền tảng thêm tự động không?
- Khi nhiều security group cùng gắn vào một interface, quyền được hợp nhất theo cách nào?

Đối với AWS, nhiều security group gắn cùng một network interface thường tạo tập hợp các rule allow; một rule allow ở bất kỳ group nào có thể mở luồng. Không nên giả định group thứ hai sẽ phủ định rule của group thứ nhất. Với nhà cung cấp khác, hãy kiểm tra semantics và effective rule thực tế.

## 4. Phân biệt security group với các lớp kiểm soát mạng khác

| Thành phần | Phạm vi thường gặp | Vai trò |
|---|---|---|
| Security group | Network interface, resource hoặc workload | Kiểm soát traffic đến/đi theo rule gắn với tài nguyên |
| Network ACL | Subnet hoặc ranh giới mạng | Kiểm soát traffic ở lớp subnet; có thể stateless và có thứ tự rule |
| Route table | Subnet/network | Quyết định next hop và đường đi của traffic |
| Host firewall | Hệ điều hành hoặc workload | Kiểm soát traffic ở bên trong máy/host |
| WAF | HTTP(S) application layer | Phân tích request web và chặn mẫu tấn công ở lớp ứng dụng |
| Load balancer policy | Listener/backend | Điều khiển listener, TLS, backend pool và health check |
| Proxy/egress gateway | Luồng outbound | Kiểm soát destination, identity, protocol và logging |
| IAM/resource policy | Control plane hoặc dịch vụ | Quyết định principal nào được phép thay đổi hoặc truy cập tài nguyên |

Security group không hiểu đầy đủ ý nghĩa HTTP path, user identity hoặc nội dung request. Cho phép TCP 443 chỉ cho phép một kết nối mạng đến port đó; ứng dụng vẫn cần xác thực, authorization, WAF hoặc policy phù hợp.

## 5. Security group gắn với tài nguyên nào?

Tùy dịch vụ cloud, security group có thể gắn trực tiếp vào network interface (ENI/NIC), máy ảo, load balancer, database, function có network attachment hoặc endpoint dịch vụ. Một số dịch vụ quản lý trừu tượng hóa interface và áp dụng security group ở lớp khác.

Khi kiểm kê, cần biết:

- Security group ID và tên hiển thị.
- Account/subscription/project và region.
- VPC/VNet/network và subnet liên quan.
- Resource hoặc network interface đang gắn group.
- Có bao nhiêu tài nguyên dùng chung group?
- Group có được gắn cùng lúc với group khác không?
- Có attachment do service-managed hoặc controller tự tạo không?
- Owner, môi trường và mục đích nghiệp vụ.

Không nên chỉ dựa vào tên group như `web-prod` để hiểu phạm vi. Tên có thể cũ hoặc sai; phải đối chiếu attachment thực tế và rule hiệu lực. Một group được dùng chung cho nhiều loại tài nguyên có thể khiến việc mở một rule để phục vụ một service vô tình mở đường cho các service khác.

## 6. Đọc và phân tích một rule

Một rule thường có các thành phần:

- Direction: ingress hoặc egress.
- Protocol: TCP, UDP, ICMP hoặc all/any theo nền tảng.
- Port hoặc port range: cổng đích hoặc dải cổng được phép.
- Source/destination: CIDR, prefix list, service tag, security group reference hoặc network object.
- Description/comment: lý do và mục đích.
- Priority hoặc rule ID nếu nền tảng hỗ trợ.
- Owner, ticket, thời hạn và môi trường.

Ví dụ rule cần review:

```yaml
security_group: sg-app-prod
direction: ingress
protocol: tcp
port: 8080
source:
  security_group: sg-public-lb
purpose: application traffic from approved load balancer
owner: platform-team
environment: production
```

Ví dụ này dùng security group reference thay vì cho phép cả subnet hoặc Internet. Tham chiếu group chỉ hoạt động theo phạm vi và điều kiện mà nhà cung cấp hỗ trợ; cần xác minh VPC/VNet, peering, account, region và loại attachment.

### 6.1. CIDR source/destination

CIDR xác định một dải địa chỉ IP. Các dải rộng như `0.0.0.0/0` và `::/0` thường có nghĩa là mọi địa chỉ IPv4 hoặc IPv6 tương ứng. Nếu gắn với port quản trị hoặc database, chúng có thể làm tài nguyên có thể tiếp cận từ Internet nếu các lớp mạng khác cho phép.

Khi review CIDR:

- Kiểm tra cả IPv4 và IPv6.
- Xác định địa chỉ có thực sự thuộc mạng quản trị hoặc partner không.
- Tránh dùng dải lớn hơn nhu cầu.
- Kiểm tra dải có thay đổi theo VPN, NAT hoặc nhà cung cấp không.
- Ghi owner và thời hạn cho ngoại lệ tạm thời.
- Không coi private CIDR là đáng tin tuyệt đối; mạng nội bộ cũng có thể bị xâm nhập.

### 6.2. Security group reference

Một số cloud cho phép dùng security group khác làm source hoặc destination. Cách này giúp mô tả quan hệ workload-to-workload rõ hơn CIDR tĩnh. Ví dụ database chỉ nhận TCP 5432 từ group của ứng dụng.

Nhưng group reference không tự chứng minh workload được phép ở tầng ứng dụng. Nếu một interface không liên quan được gắn cùng group app, nó có thể thừa hưởng quyền mạng. Vì vậy, cần bảo vệ quyền attach/detach group và review tài nguyên thực tế đang sử dụng group đó.

### 6.3. Prefix list và service tag

Prefix list hoặc service tag có thể đại diện dải IP của dịch vụ cloud hoặc nhà cung cấp. Chúng giảm công việc cập nhật CIDR thủ công nhưng có thể mở rộng theo danh sách do provider quản lý. Cần biết danh sách bao gồm dịch vụ/vùng nào, có thay đổi tự động không và workload có thực sự cần toàn bộ phạm vi đó không.

### 6.4. Port và protocol

Không dùng `all traffic` nếu chỉ cần một port. Kiểm tra port range, protocol number, ICMP type/code và các giao thức không dùng TCP/UDP. Với một số dịch vụ, port động hoặc ephemeral port cần được hiểu theo chiều kết nối và stateful behavior; không mở một dải rộng ở cả hai hướng chỉ để xử lý lỗi kết nối.

## 7. Ingress exposure và cổng nhạy cảm

Ingress rule quyết định tài nguyên nào có thể được tiếp cận từ bên ngoài hoặc từ mạng khác. Các cổng cần được xem xét kỹ gồm:

- SSH (thường TCP 22) và RDP (thường TCP 3389).
- Database như PostgreSQL, MySQL, SQL Server, Redis hoặc cổng quản trị tương ứng.
- Kubernetes API server, control plane hoặc dashboard quản trị.
- Monitoring, metrics, debug, profiler và admin console.
- Remote management agent, file sharing và service discovery.
- Port ứng dụng nội bộ không được thiết kế để public.

Không có một danh sách port cố định bao quát mọi hệ thống. Hãy lập inventory listener thực tế và so sánh với ingress rule. Một port không phổ biến vẫn có thể là cổng quản trị hoặc service nhạy cảm.

### 7.1. Quản trị từ xa

Tránh mở SSH/RDP trực tiếp cho toàn Internet. Ưu tiên VPN, bastion, zero-trust access gateway, cloud-native session management hoặc private management network. Nếu có ngoại lệ, giới hạn nguồn, yêu cầu MFA/identity mạnh, ghi audit, giới hạn thời gian và có owner.

### 7.2. Database và data plane

Database thường không cần public ingress. Chỉ cho phép application tier hoặc data processing workload đã xác định. Cần kết hợp security group với database authentication, TLS, database grants và network segmentation. Rule cho phép app-to-db không thay thế kiểm tra user/tenant trong ứng dụng.

### 7.3. Load balancer và backend

Với kiến trúc có public load balancer, backend instance nên nhận traffic từ security group của load balancer hoặc nguồn tương đương được kiểm soát. Không nên giữ thêm rule cho phép toàn bộ Internet vào backend chỉ vì trước đây instance được truy cập trực tiếp.

Health check, management endpoint và traffic từ service khác có thể cần rule riêng. Ghi rõ mục đích và nguồn để tránh mở cả subnet khi chỉ cần một luồng cụ thể.

## 8. Egress rule và giới hạn kết nối đi ra

Nhiều môi trường có egress mặc định rộng. Điều này tiện cho cài package, gọi API và cập nhật hệ thống nhưng làm tăng khả năng workload bị xâm nhập có thể gửi dữ liệu ra ngoài hoặc kết nối đến dịch vụ không cần thiết.

Review egress theo các câu hỏi:

- Workload cần gọi destination nào để thực hiện chức năng?
- Có thể dùng private endpoint hoặc service endpoint không?
- Có cần đi qua egress proxy hoặc firewall tập trung không?
- Có destination cố định, prefix list hoặc service tag phù hợp không?
- Có kết nối đến metadata service, control plane hoặc management network không?
- Có thể giới hạn theo workload identity và purpose không?
- Có log và owner cho từng luồng không?

Không nên áp dụng một egress allowlist quá chặt mà không hiểu dependency; điều đó có thể làm hệ thống lỗi và dẫn đến ngoại lệ mở rộng không được quản lý. Bắt đầu bằng inventory, quan sát traffic, phân loại destination, triển khai theo môi trường và có rollback.

## 9. Phân đoạn workload bằng security group

Phân đoạn tốt thể hiện luồng nghiệp vụ thay vì chỉ chia theo subnet hoặc môi trường. Ví dụ:

- Public load balancer chỉ nhận HTTPS từ client.
- Application tier chỉ nhận port ứng dụng từ load balancer.
- Worker chỉ nhận traffic từ queue/service cần thiết.
- Database chỉ nhận kết nối từ application identity.
- Management plane chỉ nhận kết nối từ VPN hoặc access gateway.
- Monitoring agent chỉ gửi telemetry đến collector được phê duyệt.

### 9.1. Tránh group dùng chung quá rộng

Một security group tên `internal` được gắn cho nhiều VM, database và worker có thể làm mất ranh giới giữa các lớp. Khi thêm rule để phục vụ một workload, các tài nguyên còn lại cũng có thể nhận quyền đó.

Tách group theo chức năng, mức nhạy cảm, môi trường và luồng cần thiết. Tránh tạo một group cho mỗi tài nguyên nếu điều đó làm policy khó vận hành; chọn ranh giới đủ nhỏ để quyền có thể giải thích và review.

### 9.2. Kiểm soát cả hai chiều

Mô hình stateful giúp traffic phản hồi của kết nối đã thiết lập hoạt động mà không cần mở rộng rule ngược chiều. Tuy nhiên, kết nối mới do workload khác khởi tạo vẫn cần được cho phép. Hãy mô hình hóa ai khởi tạo kết nối, ai nhận và port đích; đừng suy luận rằng một rule ingress đã cho phép toàn bộ giao tiếp hai chiều.

### 9.3. Môi trường và tenant

Production, staging, development và tenant có mức tin cậy khác nhau. Không dùng chung group có quyền production cho workload thử nghiệm. Với multi-tenant, security group thường là lớp phân đoạn hạ tầng; authorization theo tenant vẫn cần ở ứng dụng, database và storage.

## 10. IPv4, IPv6 và đường mạng thay thế

Một policy chỉ kiểm soát IPv4 có thể bỏ sót IPv6. Nếu tài nguyên có địa chỉ IPv6 hoặc route IPv6, cần review rule `::/0`, subnet IPv6, route table, firewall và log tương ứng.

Kiểm tra:

- Security group có rule IPv4 và IPv6 riêng không?
- Resource có public IPv6 address hoặc global unicast address không?
- Có route IPv6 đến Internet gateway hoặc egress-only gateway không?
- Host firewall và monitoring có áp dụng cho cả hai họ địa chỉ không?
- DNS có trả bản ghi AAAA và client ưu tiên IPv6 không?
- Có đường peering, transit gateway hoặc VPN khác bỏ qua policy dự kiến không?

Không giả định xóa public IPv4 là tài nguyên đã private. Cần kiểm tra mọi interface, address family và route thực tế.

## 11. Security group và các đường truy cập dịch vụ cloud

Cloud service có thể được truy cập qua public endpoint, private endpoint, service endpoint, peering hoặc network gateway. Security group có thể kiểm soát một phần đường đi nhưng resource policy, IAM và DNS cũng có vai trò.

Ví dụ, một workload được phép kết nối đến object storage qua private endpoint vẫn cần IAM policy giới hạn bucket/container và object. Ngược lại, resource policy cho phép principal truy cập không có nghĩa network path đang được giới hạn đúng.

Khi review:

- Kiểm tra public access setting và private endpoint.
- Đối chiếu security group với route, endpoint policy và resource policy.
- Xác định DNS name phân giải sang public hay private address.
- Kiểm tra peering/transit route có mở rộng phạm vi không.
- Xác minh service-managed interface hoặc endpoint có security group riêng không.
- Không coi private IP là bằng chứng duy nhất về quyền truy cập an toàn.

## 12. Quyền quản trị security group trong control plane

Security group là cấu hình mạng, nhưng việc ai được tạo, sửa, xóa hoặc gắn group cũng là một phần của attack surface. Một principal có quyền thay đổi rule có thể mở cổng quản trị, cho phép outbound đến destination bất kỳ hoặc gắn group quyền cao vào interface khác.

Các quyền cần kiểm kê:

- Tạo, sửa và xóa security group hoặc rule.
- Gắn/tháo group khỏi network interface hoặc resource.
- Thay đổi subnet, route table, network ACL hoặc public IP.
- Tạo peering, transit gateway, VPN hoặc private endpoint.
- Thay đổi policy tổ chức, tag, permission boundary hoặc role.
- Chạy automation/pipeline có quyền cập nhật network policy.

Áp dụng least privilege theo account/project, region, môi trường và tài nguyên. Tách quyền yêu cầu thay đổi, review/phê duyệt và triển khai khi mức rủi ro yêu cầu. Bảo vệ pipeline và service account; không cấp quyền sửa mọi security group cho một bot chỉ vì nó cần cập nhật một nhóm cụ thể.

### 12.1. Tag và ownership

Tag như `Environment`, `Owner`, `Application`, `DataClassification` và `ManagedBy` giúp inventory và policy automation. Nhưng tag chỉ đáng tin khi quyền sửa được kiểm soát và quy tắc được xác minh. Không dùng tag do người dùng tùy ý sửa làm căn cứ duy nhất để cấp quyền network.

### 12.2. Audit control-plane changes

Ghi nhận principal, action, security group ID, rule ID, resource attachment, giá trị trước/sau, thời gian, source IP, request ID và ticket/change reference. Cảnh báo khi có rule mở rộng phạm vi, thay đổi group production hoặc gắn group nhạy cảm vào resource mới.

## 13. IaC, policy as code và configuration drift

Security group nên được quản lý qua IaC hoặc một quy trình thay đổi có thể review, version và audit. Điều này giúp so sánh trạng thái mong muốn với trạng thái thực tế và phát hiện thay đổi thủ công.

Các kiểm soát:

- Định nghĩa rule trong module/template có owner.
- Review pull request cho thay đổi mở port, CIDR hoặc destination.
- Dùng policy-as-code để chặn rule nguy hiểm như port quản trị mở toàn Internet.
- Kiểm tra cả IPv4 và IPv6.
- Tách module và state theo môi trường/account khi phù hợp.
- Không lưu secret trong IaC state hoặc plan artifact ngoài cơ chế bảo vệ.
- Đối chiếu cloud state định kỳ với source of truth.
- Ghi nhận ngoại lệ có owner, lý do và expiry date.
- Phát hiện resource hoặc rule được tạo ngoài IaC.

### 13.1. Drift

Drift xảy ra khi cấu hình thực tế khác baseline đã phê duyệt. Nguyên nhân có thể là thao tác console, automation khác, incident response, tài khoản bị xâm nhập hoặc lỗi pipeline.

Không tự động xóa mọi rule khác baseline khi chưa hiểu tác động. Phân loại drift, xác định owner, kiểm tra change record và quyết định hoàn nguyên hoặc cập nhật source of truth. Với rule nguy hiểm đang phơi lộ tài nguyên, có thể cần xử lý khẩn cấp theo quy trình incident/change management.

### 13.2. Default security group

Security group mặc định của VPC/VNet/project có thể được tự động gắn vào tài nguyên hoặc được tham chiếu bởi cấu hình cũ. Cần kiểm tra rule mặc định và việc tài nguyên có đang sử dụng group đó không. Không giả định default group luôn an toàn hoặc luôn bị cấm; thiết lập phù hợp tùy provider và kiến trúc. Nên có baseline rõ ràng và hạn chế sử dụng ngoài mục đích đã định.

## 14. Các lỗi cấu hình và kịch bản rủi ro

| Vấn đề | Tác động có thể có | Hướng xử lý |
|---|---|---|
| SSH/RDP mở `0.0.0.0/0` hoặc `::/0` | Dò quét và tấn công dịch vụ quản trị | VPN/bastion/access gateway, allowlist nguồn và MFA |
| Database port mở công khai | Lộ dữ liệu hoặc tấn công database | Chỉ cho phép application tier hoặc private workload |
| Egress cho phép mọi destination | SSRF, exfiltration hoặc command channel | Default-deny/allowlist theo workload và proxy |
| Group dùng chung cho nhiều lớp | Mất phân đoạn, mở rộng blast radius | Tách group theo chức năng và luồng |
| Rule source CIDR quá rộng | Nhiều hệ thống ngoài nhu cầu có thể truy cập | Thu hẹp CIDR hoặc dùng group reference |
| IPv6 không được kiểm soát | Bypass rule IPv4 | Inventory và áp dụng rule/route tương đương |
| Group quyền cao gắn nhầm interface | Tài nguyên mới thừa hưởng quyền không cần thiết | Kiểm soát attach permission và audit |
| Rule không có owner/description | Không biết lý do và khó dọn dẹp | Gán owner, purpose, ticket và expiry |
| Admin API có quyền sửa mọi group | Thay đổi mạng diện rộng khi bị chiếm | Least privilege và separation of duties |
| IaC và cloud state lệch nhau | Rule ngoài baseline tồn tại lâu | Drift detection và remediation có owner |
| Mở toàn bộ protocol/port | Tăng khả năng khai thác và lateral movement | Chỉ định protocol/port cần thiết |
| Rule tạm thời không hết hạn | Ngoại lệ trở thành cấu hình vĩnh viễn | TTL, expiry alert và review định kỳ |

## 15. Kiểm thử security group có kiểm soát

Kiểm thử cần có scope rõ ràng: cloud account/subscription/project, region, VPC/VNet, resource, security group, môi trường, source test và destination test. Không sửa rule production, mở cổng Internet hoặc quét địa chỉ không thuộc phạm vi nếu chưa có phê duyệt cụ thể.

Quy trình tham khảo:

1. **Xác nhận scope:** ghi tài khoản cloud, region, network, group ID, resource attachment và owner.
2. **Thu thập cấu hình:** đọc ingress/egress rule, rule ID, source/destination, protocol, port và tag.
3. **Kiểm tra attachment:** xác định mọi interface/resource đang dùng group và các group khác được gắn cùng lúc.
4. **Kiểm tra effective path:** đối chiếu route, subnet, NACL, firewall, load balancer, host firewall và listener thực tế.
5. **Đánh giá exposure:** tìm CIDR rộng, port nhạy cảm, all traffic, IPv6 và rule không có owner.
6. **Kiểm tra segmentation:** xác minh app-to-db hoặc service-to-service chỉ cho phép nguồn cần thiết.
7. **Kiểm tra egress:** đối chiếu destination thực tế với dependency inventory và policy.
8. **Kiểm tra control plane:** review IAM permission, automation và audit log cho thay đổi group.
9. **Xác minh allow/deny:** dùng tài nguyên thử nghiệm và source/destination do tổ chức kiểm soát; không tạo kết nối ngoài scope.
10. **Kiểm tra drift:** so sánh IaC với cloud state và phân loại khác biệt.
11. **Retest:** xác minh rule mới, attachment và effective path sau khắc phục.

Có thể dùng cloud configuration export, policy scanner, flow log và test workload trong staging. Không cần mở cổng công khai để chứng minh một rule có rủi ro; có thể xác minh CIDR, attachment và đường route bằng dữ liệu cấu hình. Nếu cần connectivity test, dùng hai tài nguyên thử nghiệm do tổ chức sở hữu.

## 16. Monitoring và network telemetry

Security group review không chỉ là kiểm tra cấu hình tại một thời điểm. Cần quan sát traffic thực tế và thay đổi control plane.

Nguồn telemetry có thể gồm:

- Cloud audit trail cho create/modify/delete/associate/disassociate rule.
- VPC/VNet flow logs hoặc network flow records.
- Firewall, NAT, proxy và load balancer logs.
- Cloud configuration history hoặc resource change feed.
- IaC plan/state diff và policy-as-code result.
- Host firewall và endpoint detection telemetry.
- Kubernetes/CNI network policy logs nếu group áp dụng cho node/pod.

Các tín hiệu cần theo dõi:

- Rule mới mở port nhạy cảm ra CIDR rộng.
- Egress mới đến Internet hoặc destination không có owner.
- Security group quyền cao được gắn vào interface mới.
- Rule bị xóa khiến network segmentation thay đổi.
- Default group hoặc shared group được dùng ngoài baseline.
- Traffic thực tế không khớp dependency inventory.
- Một resource nhận traffic từ source không dự kiến.
- Rule tạm thời quá hạn hoặc không có owner.
- Thay đổi security group ngoài pipeline hoặc change window.

Flow log cho biết metadata kết nối được quan sát tại điểm ghi log; nó không nhất thiết chứng minh ứng dụng đã xử lý request thành công hoặc request được authorization. Kết hợp flow log với application log, identity và control-plane audit để điều tra.

## 17. Ứng phó sự cố liên quan security group

Khi phát hiện rule bị mở rộng trái phép hoặc tài nguyên bị truy cập bất thường:

1. Xác định group, rule, resource attachment, principal thay đổi và thời điểm.
2. Đối chiếu change record, IaC, audit trail và owner.
3. Xác định tài nguyên, port, source/destination và dữ liệu có thể bị ảnh hưởng.
4. Cân nhắc thu hẹp hoặc thu hồi rule theo quy trình ứng phó, tránh làm gián đoạn luồng thiết yếu ngoài dự kiến.
5. Kiểm tra group khác được gắn vào cùng interface và đường mạng thay thế.
6. Thu hồi credential hoặc session nếu có dấu hiệu truy cập trái phép.
7. Bảo toàn flow log, application log và cloud audit evidence.
8. Xác minh rule đã được áp dụng ở dataplane và không còn đường bypass qua IPv6, peering hoặc public endpoint khác.
9. Sửa IaC/source of truth và thêm detection để ngăn tái diễn.
10. Ghi nhận owner, tác động, thời gian phơi lộ và kết quả retest.

Không chỉ xóa rule trên console rồi kết luận sự cố đã kết thúc. Automation có thể tạo lại rule; một group khác có thể tiếp tục cho phép traffic; hoặc tài nguyên có thể còn public qua route khác.

## 18. Ví dụ: security group cho ứng dụng ba lớp

Một ứng dụng SaaS chạy trên cloud có public load balancer, application instances và database private. Đội ngũ thiết kế ba nhóm:

| Group | Ingress | Egress | Mục đích |
|---|---|---|---|
| `sg-edge-prod` | TCP 443 từ client theo yêu cầu | Backend app port và dịch vụ health/telemetry cần thiết | Public entry point |
| `sg-app-prod` | App port từ `sg-edge-prod` | Database port đến `sg-data-prod`, API được duyệt và telemetry | Xử lý nghiệp vụ |
| `sg-data-prod` | Database port từ `sg-app-prod` | Luồng quản trị/backup được phê duyệt | Lưu trữ dữ liệu |

SSH/RDP không được mở trực tiếp. Quản trị sử dụng access gateway hoặc session management qua mạng quản trị riêng. Database không có public IP và không nhận ingress từ Internet. App egress được kiểm kê theo API provider và private service cần thiết.

Trong review, nhóm phát hiện một group cũ `sg-internal` vẫn gắn vào database và cho phép port rộng từ cả VPC. Họ xác minh attachment, dependency và flow log, sau đó tách rule database theo application group và loại bỏ group cũ theo change plan. Họ cũng phát hiện rule IPv6 chưa được kiểm soát trên một interface dual-stack và bổ sung policy tương đương.

Sau thay đổi, nhóm xác minh từ test workload rằng load balancer truy cập app được, app truy cập database được, workload ngoài scope bị chặn và quản trị chỉ hoạt động qua access gateway. IaC, audit log và flow log được đối chiếu để xác nhận trạng thái thực tế.

## 19. Theo dõi thay đổi security group

Security group thay đổi khi tạo service, thêm subnet, thay load balancer, mở integration, triển khai container hoặc cập nhật kiến trúc. Mọi thay đổi nên có lý do, owner, môi trường và thời hạn nếu là ngoại lệ.

Nên theo dõi:

- Ingress/egress rule mới hoặc thay đổi source/destination.
- Port range hoặc protocol mở rộng.
- CIDR `0.0.0.0/0`, `::/0` hoặc prefix list thay đổi.
- Security group được gắn/tháo khỏi interface hoặc resource.
- Group dùng chung được mở thêm rule.
- Public IP, route, peering, NAT hoặc private endpoint thay đổi.
- IAM principal được cấp quyền sửa hoặc attach security group.
- IaC drift và resource được tạo ngoài pipeline.
- Ngoại lệ tạm thời hết hạn nhưng chưa được thu hồi.
- Traffic flow mới không khớp inventory.

Chỉ số có thể gồm:

- Tỷ lệ security group có owner, purpose và environment tag.
- Số ingress rule nhạy cảm mở cho CIDR công khai.
- Số egress rule `all traffic` chưa có justification.
- Số resource dùng chung group ngoài baseline.
- Số group/rule không còn attachment hoặc owner.
- Số drift chưa được xác minh.
- Số thay đổi control plane ngoài IaC/change process.
- Thời gian trung bình xử lý rule rủi ro cao.
- Tỷ lệ luồng mạng quan trọng có flow log và owner.

## 20. Những hiểu lầm thường gặp

- **“Security group thay thế firewall và WAF.”** Nó thường kiểm soát network flow; WAF và application authorization xử lý lớp khác.
- **“Private IP nghĩa là không thể truy cập từ bên ngoài.”** Peering, VPN, transit route hoặc proxy có thể tạo đường truy cập.
- **“Một group có tên internal luôn an toàn.”** Cần xem rule và mọi tài nguyên đang gắn group.
- **“Rule ingress mở thì traffic phản hồi cần rule ngược.”** Với security group stateful, response của kết nối đã thiết lập thường được xử lý theo connection state; semantics cần xác minh theo provider.
- **“Một rule deny ở group này sẽ chặn allow ở group khác.”** Với mô hình allow-only như AWS SG, không có deny rule để phủ định; nhiều group có thể hợp nhất quyền allow.
- **“Chỉ cần kiểm tra IPv4.”** IPv6 có thể tạo đường truy cập riêng.
- **“Security group reference đảm bảo danh tính ứng dụng.”** Nó thể hiện network membership; authorization vẫn cần ở service.
- **“NAT gateway chặn outbound không mong muốn.”** NAT không tự thực thi allowlist theo ứng dụng hoặc hostname.
- **“Rule tồn tại trong IaC nghĩa là runtime đúng.”** Console, automation và drift có thể làm cloud state khác source of truth.
- **“Xóa rule là đã đóng đường tấn công.”** Group khác, route khác hoặc public endpoint khác có thể tiếp tục cho phép traffic.

## 21. Checklist security group review

- [ ] Đã kiểm kê security group, account/project, region, network và owner chưa?
- [ ] Đã xác định mọi resource/network interface đang gắn từng group chưa?
- [ ] Đã kiểm tra group được gắn cùng lúc và semantics hợp nhất rule chưa?
- [ ] Ingress chỉ cho phép source, protocol và port cần thiết chưa?
- [ ] Egress có được giới hạn theo destination và purpose phù hợp không?
- [ ] Có rule quản trị hoặc database mở cho `0.0.0.0/0` hay `::/0` không?
- [ ] IPv4 và IPv6 đã được kiểm tra đồng thời chưa?
- [ ] CIDR, wildcard, prefix list và service tag có owner/phạm vi rõ ràng không?
- [ ] Security group reference có dựa trên group được kiểm soát và attachment đúng không?
- [ ] Có group dùng chung quá rộng giữa web, app, database hoặc môi trường không?
- [ ] Đường đi thực tế đã được đối chiếu với route, NACL, firewall, proxy và listener chưa?
- [ ] Public/private endpoint, peering, VPN và NAT có được xem xét không?
- [ ] IAM permission tạo/sửa/attach group có least privilege và audit không?
- [ ] IaC, policy-as-code và drift detection có được áp dụng không?
- [ ] Rule tạm thời có owner, lý do và expiry date không?
- [ ] Flow log và control-plane audit có đủ để điều tra không?
- [ ] Kiểm thử allow/deny dùng resource và endpoint thuộc scope được phê duyệt chưa?
- [ ] Sau remediation đã kiểm tra dataplane, attachment, IPv6 và đường bypass chưa?

## Kết luận

Security group giúp giới hạn đường mạng đến và đi của tài nguyên cloud, nhưng hiệu quả phụ thuộc vào rule, attachment, route và quyền quản trị thực tế. Khi kiểm kê theo workload, phân tích ingress/egress, thu hẹp CIDR và port, tách nhóm theo luồng nghiệp vụ, kiểm soát IPv4/IPv6, bảo vệ quyền thay đổi, quản lý bằng IaC và đối chiếu flow log, đội ngũ có thể giảm phơi lộ dịch vụ, hạn chế di chuyển ngang và kiểm soát tốt hơn tác động khi một tài nguyên cloud bị xâm nhập.
