# Port inventory

Port inventory là danh mục có cấu trúc về các cổng mạng và dịch vụ đang sử dụng hoặc có khả năng được tiếp cận trong một môi trường. Trong quản lý attack surface, nó giúp trả lời: máy chủ hoặc workload nào đang lắng nghe trên cổng nào, giao thức gì được sử dụng, dịch vụ nào đứng phía sau, ai sở hữu, nguồn nào có thể kết nối và việc mở cổng có đúng mục đích hay không.

Kiểm kê cổng không chỉ là chạy một công cụ quét rồi lưu danh sách số cổng. Một cổng đang lắng nghe trên máy chủ chưa chắc có thể truy cập từ mạng bên ngoài; một firewall cho phép cổng cũng không chứng minh dịch vụ đang chạy; một dịch vụ có thể được công khai qua load balancer hoặc NAT dù tiến trình backend chỉ lắng nghe trên địa chỉ riêng. Vì vậy, cần kết hợp dữ liệu từ máy chủ, container, cloud control plane, firewall, load balancer, DNS và kết quả kiểm tra mạng trong phạm vi được phê duyệt.

Mục tiêu là duy trì bức tranh chính xác về các điểm giao tiếp mạng, xác định dịch vụ không cần thiết hoặc phơi lộ ngoài dự kiến, hiểu luồng truy cập và ưu tiên gia cố theo khả năng tiếp cận cùng tác động. Port inventory là một thành phần của attack surface inventory, cần liên kết với tài sản, chủ sở hữu, danh tính, dữ liệu và phụ thuộc dịch vụ.

## 1. Cổng mạng là gì và port inventory ghi nhận điều gì?

Trong TCP và UDP, số cổng là một giá trị 16-bit dùng để phân biệt các điểm cuối dịch vụ trên một địa chỉ IP. Giá trị cổng nằm trong khoảng 0 đến 65535. Một kết nối mạng thường được xác định bằng địa chỉ IP, giao thức truyền tải và số cổng ở mỗi đầu. Ví dụ, một máy chủ có thể cung cấp HTTPS qua TCP port 443 và một dịch vụ DNS có thể nhận truy vấn qua UDP port 53; DNS cũng có thể sử dụng TCP trong một số tình huống.

Port inventory cần mô tả nhiều hơn số cổng. Một bản ghi hữu ích cho biết:

- Tài sản hoặc địa chỉ mạng đang sở hữu điểm cuối.
- Giao thức truyền tải, số cổng và trạng thái quan sát.
- Tiến trình, container hoặc dịch vụ được cho là đang sử dụng cổng.
- Địa chỉ bind hoặc interface mà dịch vụ lắng nghe.
- Nguồn mạng được phép truy cập và đích đến thực tế.
- Cơ chế công khai qua firewall, NAT, load balancer, ingress hoặc gateway.
- Chủ sở hữu, mục đích, môi trường, mức độ quan trọng và dữ liệu liên quan.
- Nguồn phát hiện, thời điểm quan sát và bằng chứng xác minh.

Phân biệt ba khái niệm:

1. **Listening port:** cổng mà một tiến trình hoặc dịch vụ đang lắng nghe trên một máy hoặc network namespace.
2. **Reachable port:** cổng có thể được tiếp cận từ một nguồn mạng cụ thể, xét đến định tuyến, firewall, security group, NAT và các lớp kiểm soát khác.
3. **Exposed service:** dịch vụ thực tế có thể được sử dụng qua một điểm vào, có thể nằm sau reverse proxy, load balancer, API gateway hoặc thiết bị chuyển tiếp.

Ba khái niệm này liên quan nhưng không đồng nghĩa. Một dịch vụ chỉ bind vào loopback có thể không tiếp nhận kết nối trực tiếp từ interface mạng; một cổng lắng nghe trên mọi interface vẫn có thể bị firewall chặn; một cổng backend không công khai có thể được truy cập gián tiếp qua load balancer.

## 2. Phân biệt TCP, UDP và các giao thức khác

Port inventory phải ghi cả giao thức vì cùng một số cổng TCP và UDP là hai điểm cuối khác nhau. Không nên lưu `53` mà thiếu thông tin TCP/UDP.

| Giao thức | Đặc điểm | Ví dụ sử dụng |
|---|---|---|
| TCP | Thiết lập kết nối, có cơ chế truyền tin cậy và kiểm soát thứ tự | HTTPS, SSH, SMTP, cơ sở dữ liệu |
| UDP | Không thiết lập kết nối theo cách của TCP; ứng dụng tự xử lý độ tin cậy khi cần | DNS query, DHCP, NTP, một số dịch vụ thoại/video |
| SCTP | Giao thức truyền tải hỗ trợ nhiều luồng và nhiều địa chỉ trong một association | Một số hệ thống viễn thông và signaling |
| ICMP/ICMPv6 | Thông điệp điều khiển mạng, không dùng số port TCP/UDP | Ping, báo lỗi định tuyến và Path MTU Discovery |

Trong nhiều môi trường doanh nghiệp, TCP và UDP là hai nhóm chính cần kiểm kê. Tuy nhiên, đừng kết luận rằng một máy chủ không có dịch vụ mở chỉ vì công cụ chỉ kiểm tra TCP. UDP, SCTP, ICMP và các giao thức IP khác có thể tạo ra bề mặt giao tiếp riêng. Với giao thức không dùng port, hãy quản lý ở danh mục giao thức, rule mạng và luồng truy cập tương ứng.

### Các dải số cổng

IANA phân chia các dải cổng TCP/UDP thường được nhắc đến như sau:

| Dải | Tên gọi | Ý nghĩa |
|---|---|---|
| 0–1023 | System/Well-Known Ports | Các cổng hệ thống phổ biến, thường gắn với dịch vụ chuẩn |
| 1024–49151 | User/Registered Ports | Các cổng được đăng ký cho ứng dụng hoặc dịch vụ |
| 49152–65535 | Dynamic/Private Ports | Dải thường dùng cho cổng động hoặc cổng tạm thời |

Đây là quy ước phân loại của IANA; hệ điều hành và ứng dụng có thể cấu hình dải ephemeral port thực tế khác nhau. Cổng nằm trong dải cao không mặc nhiên là cổng nguy hiểm, và cổng nổi tiếng như 22, 80 hoặc 443 cũng không mặc nhiên an toàn. Rủi ro phụ thuộc vào dịch vụ, phiên bản, cấu hình, xác thực, quyền và khả năng tiếp cận.

Một kết nối client thường dùng cổng nguồn tạm thời để kết nối đến cổng đích của dịch vụ. Cổng nguồn tạm thời xuất hiện trong socket hoặc flow log nhưng không nhất thiết là một dịch vụ cần đưa vào danh mục listener. Khi phân tích, hãy phân biệt cổng đích đang cung cấp dịch vụ với cổng nguồn được hệ điều hành cấp cho một kết nối đi.

## 3. Xác định phạm vi kiểm kê cổng

Trước khi thu thập, cần xác định rõ tài sản và mạng nằm trong phạm vi. Một port inventory có thể áp dụng cho một máy chủ, một cụm ứng dụng, một cloud account, một subnet, một môi trường hoặc toàn bộ tổ chức. Phạm vi phải bao gồm các ranh giới kết nối liên quan để tránh bỏ sót điểm công khai nằm ở lớp trung gian.

Các nhóm tài sản nên xem xét:

- Máy chủ vật lý, máy ảo, bare metal và thiết bị mạng.
- Container, pod, Kubernetes service, ingress và node port.
- Serverless function, managed runtime và dịch vụ nền tảng có endpoint.
- Load balancer, reverse proxy, API gateway, WAF và ingress controller.
- Firewall, NAT gateway, VPN concentrator, bastion và thiết bị quản trị từ xa.
- Database, cache, message broker, queue, search service và hệ thống telemetry.
- Dịch vụ nội bộ, endpoint quản trị, monitoring, backup và công cụ vận hành.
- Tài sản của nhà cung cấp hoặc đối tác có kết nối vào môi trường tổ chức.

Phạm vi kiểm tra cần ghi rõ:

| Thành phần phạm vi | Ví dụ cần xác định |
|---|---|
| Đơn vị và owner | Nhóm ứng dụng, nhóm nền tảng, nhóm mạng và đầu mối phê duyệt |
| Môi trường | Production, staging, development, sandbox, disaster recovery |
| Tài sản | Hostname, IP, resource ID, cluster, namespace, load balancer |
| Dải mạng | CIDR, VPC/VNet, subnet, VLAN hoặc vùng mạng được phê duyệt |
| Góc nhìn kiểm tra | Từ Internet, VPN, mạng nội bộ, subnet ứng dụng hoặc điểm quản trị |
| Giao thức | TCP, UDP và các giao thức IP khác cần xem xét |
| Thời gian | Thời điểm, cửa sổ kiểm tra và giới hạn lưu lượng |
| Loại trừ | Hệ thống bên thứ ba, thiết bị nhạy cảm hoặc tài sản chưa được phép kiểm tra |

Kết quả từ một vị trí kiểm tra chỉ cho biết khả năng tiếp cận từ vị trí đó. Một cổng bị chặn từ Internet vẫn có thể mở từ mạng nội bộ; một cổng chỉ dành cho quản trị có thể được truy cập qua VPN hoặc bastion. Với tài sản quan trọng, cần kiểm tra từ các vùng mạng đại diện đã được phê duyệt.

## 4. Nguồn dữ liệu cho port inventory

Không có một nguồn duy nhất luôn phản ánh đúng tất cả các cổng. Nên kết hợp dữ liệu cấu hình, trạng thái máy chủ và quan sát mạng để đối chiếu.

| Nguồn | Thông tin có thể thu thập | Giới hạn cần hiểu |
|---|---|---|
| Hệ điều hành | Socket đang listen, PID, tiến trình, địa chỉ bind | Chỉ phản ánh host hoặc network namespace được truy vấn |
| Container runtime/Kubernetes | Container port, service port, targetPort, nodePort, ingress | Khai báo port không chứng minh ứng dụng đang lắng nghe hoặc có thể truy cập |
| Cloud control plane | Security group, firewall rule, load balancer listener, NAT, endpoint | Cấu hình cho phép không chứng minh backend có dịch vụ hoạt động |
| Firewall và thiết bị mạng | Rule nguồn/đích, protocol, port, NAT và routing | Rule có thể không phản ánh đúng đường đi nếu thiếu route hoặc policy khác |
| DNS và certificate inventory | Hostname, record, certificate và liên kết endpoint | DNS record không chứng minh cổng đang mở hoặc dịch vụ còn hoạt động |
| Flow log và network telemetry | Kết nối thực tế, nguồn, đích, protocol, port, thời gian | Chỉ thấy lưu lượng đã đi qua điểm thu thập và trong thời gian lưu log |
| Scanner được phê duyệt | Trạng thái cổng nhìn từ vị trí kiểm tra, service fingerprint | Có thể bị firewall, rate limit hoặc cấu hình scanner ảnh hưởng |
| CMDB và service catalog | Owner, mục đích, ứng dụng, môi trường và phụ thuộc | Thông tin thủ công có thể chậm hơn trạng thái thực tế |

Nên xác định nguồn có thẩm quyền cho từng trường. Ví dụ, hệ điều hành là nguồn tốt để xác nhận tiến trình đang bind; cloud control plane cho biết listener và policy được cấu hình; phép đo từ một mạng được xác định cho biết khả năng tiếp cận từ góc nhìn đó. Lưu nguồn và thời điểm cho mỗi quan sát để giải thích được sự khác biệt.

### Kiểm tra trên máy chủ

Trên Linux, lệnh `ss` có thể hiển thị socket đang lắng nghe:

```bash
sudo ss -lntup
```

Trong đó, `-l` lọc socket listen, `-n` hiển thị số thay vì phân giải tên, `-t` chọn TCP, `-u` chọn UDP và `-p` hiển thị tiến trình nếu quyền cho phép. Cần chạy trong đúng host hoặc network namespace; container có thể có góc nhìn khác với host.

Trên Windows PowerShell, có thể xem TCP listener:

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

Với UDP endpoint:

```powershell
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

Để xác định tiến trình trên Windows, có thể đối chiếu PID với `Get-Process -Id <PID>`. Trên Linux, `ss -p` hoặc công cụ hệ thống tương ứng có thể hiển thị thông tin tiến trình. Việc truy vấn cần quyền phù hợp; thiếu thông tin PID không có nghĩa là không có dịch vụ.

### Kiểm tra từ góc nhìn mạng

Scanner mạng giúp xác minh cổng có thể tiếp cận từ một điểm cụ thể. Ví dụ sau chỉ dùng cho một host thuộc phạm vi kiểm tra đã được phê duyệt:

```bash
nmap -sT -sV -p 22,80,443 192.0.2.10
```

Lệnh minh họa kiểm tra kết nối TCP và nhận diện dịch vụ trên ba cổng đã chỉ định. Địa chỉ `192.0.2.10` thuộc dải dành cho tài liệu, cần thay bằng địa chỉ thử nghiệm được cấp phép. Kiểm tra UDP thường tốn thời gian hơn và có thể cho kết quả không xác định do dịch vụ không phản hồi; chỉ thực hiện khi nằm trong phạm vi và có giới hạn phù hợp. Không quét dải mạng hoặc tài sản bên thứ ba nếu chưa có phê duyệt rõ ràng.

## 5. Đọc đúng trạng thái cổng

Kết quả quét thường mô tả trạng thái cổng từ góc nhìn của scanner. Không nên diễn giải trạng thái đó thành kết luận tuyệt đối về cấu hình toàn môi trường.

| Trạng thái thường gặp | Ý nghĩa thực tế | Cách xử lý trong inventory |
|---|---|---|
| Open | Có ứng dụng nhận kết nối hoặc phản hồi phù hợp trên cổng từ góc nhìn kiểm tra | Ghi nhận điểm cuối, dịch vụ nhận diện, vị trí kiểm tra và thời điểm |
| Closed | Host phản hồi nhưng không có ứng dụng lắng nghe tại cổng đó ở thời điểm kiểm tra | Ghi nhận kết quả quan sát; không kết luận rằng cổng sẽ luôn đóng |
| Filtered | Scanner không xác định được trạng thái do lọc hoặc không nhận được phản hồi cần thiết | Giữ trạng thái chưa xác định và kiểm tra firewall/route từ nguồn khác |
| Open\|Filtered (UDP) | Không đủ phản hồi để phân biệt dịch vụ đang mở với gói tin bị lọc | Cần đối chiếu cấu hình host, log hoặc phương pháp kiểm tra phù hợp |
| Unfiltered | Có thể tiếp cận nhưng chưa xác định ứng dụng có lắng nghe hay không trong một số phương pháp scan | Kết hợp với dữ liệu host và kiểm tra dịch vụ |

Với UDP, nhiều dịch vụ không phản hồi một gói thăm dò không hợp lệ. Kết quả `open|filtered` vì thế không chứng minh cổng đang mở và cũng không chứng minh firewall đang chặn. Cần đối chiếu từ host, log hoặc một phép kiểm tra ứng dụng an toàn đã được phê duyệt.

Trạng thái cổng có thể thay đổi theo thời gian vì service restart, autoscaling, deployment, firewall update hoặc địa chỉ IP được tái sử dụng. Luôn lưu `observed_at`, nguồn và vị trí kiểm tra. Khi cần đánh giá xu hướng, so sánh các lần quan sát có cùng phạm vi và phương pháp.

## 6. Hiểu địa chỉ bind và khả năng tiếp cận

Địa chỉ bind cho biết dịch vụ lắng nghe trên interface hoặc địa chỉ nào của máy chủ. Đây là thông tin quan trọng để diễn giải mức phơi lộ.

| Địa chỉ bind | Diễn giải phổ biến |
|---|---|
| `127.0.0.1` | Loopback IPv4; thường chỉ nhận kết nối từ cùng host |
| `::1` | Loopback IPv6; thường chỉ nhận kết nối từ cùng host |
| `0.0.0.0` | Lắng nghe trên mọi địa chỉ IPv4 cục bộ của network namespace |
| `::` | Lắng nghe trên mọi địa chỉ IPv6 cục bộ; hành vi dual-stack phụ thuộc hệ điều hành và cấu hình socket |
| Địa chỉ IP cụ thể | Lắng nghe trên interface hoặc địa chỉ được chỉ định |

Bind vào `0.0.0.0` hoặc `::` không tự động có nghĩa dịch vụ được công khai trên Internet. Khả năng tiếp cận còn phụ thuộc địa chỉ có thể định tuyến, firewall, security group, NAT, proxy và các lớp kiểm soát khác. Ngược lại, bind vào địa chỉ riêng không đủ để kết luận dịch vụ không thể được truy cập từ vùng mạng khác.

Khi xác định exposure, cần lần theo đường đi từ nguồn đến dịch vụ:

1. Host hoặc workload có listener trên địa chỉ và port nào?
2. Interface hoặc network namespace nào sở hữu listener?
3. Địa chỉ đích có thể định tuyến từ nguồn kiểm tra không?
4. Firewall, security group, network policy và ACL cho phép nguồn nào?
5. Có NAT, load balancer, ingress hoặc reverse proxy chuyển tiếp đến cổng backend không?
6. Dịch vụ có xác thực, phân quyền và giới hạn truy cập phù hợp không?

Điểm quan trọng là đánh giá đường truy cập hoàn chỉnh. Một dịch vụ backend không có public IP vẫn có thể phục vụ người dùng Internet thông qua load balancer công khai; inventory nên liên kết listener công khai với target group và port backend.

## 7. Thiết kế schema cho port inventory

Mỗi bản ghi nên đại diện cho một điểm cuối cụ thể hoặc một rule/đường truy cập cụ thể. Nếu một dịch vụ lắng nghe trên nhiều địa chỉ hoặc giao thức, hãy lưu các endpoint riêng hoặc mô hình quan hệ đủ rõ để không làm mất thông tin.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Port record ID, asset ID, endpoint ID | Liên kết bản ghi với tài sản và điểm cuối |
| Giao thức | Transport protocol, port number | Phân biệt TCP, UDP và giao thức khác |
| Listener | Bind address, interface, namespace, process/PID | Xác định dịch vụ đang lắng nghe ở đâu |
| Dịch vụ | Service name, process, product, version, banner/fingerprint | Hiểu chức năng và công nghệ phía sau cổng |
| Đường truy cập | Source zone/CIDR, destination, firewall rule, NAT/LB mapping | Xác định ai có thể kết nối và qua lớp nào |
| Trạng thái | Listening, reachable, filtered, closed, unknown | Phân biệt quan sát host và quan sát mạng |
| Môi trường | Production, staging, development, region, subnet | Đặt cổng vào đúng ngữ cảnh |
| Trách nhiệm | Service owner, technical owner, operations contact | Giao rà soát và xử lý |
| Mục đích | Business purpose, approved/exception status | Xác định cổng có cần thiết không |
| Kiểm soát | Authentication, TLS, segmentation, logging, rate limit | Ghi nhận biện pháp bảo vệ liên quan |
| Bằng chứng | Source, scanner vantage point, observed_at, scan ID | Truy vết và đánh giá độ mới |

Ví dụ bản ghi cho một dịch vụ HTTPS:

```yaml
port_record_id: web-orders-prod-tcp-443
asset_id: orders-api-prod
environment: production
endpoint:
  address: 10.20.4.15
  bind_address: 0.0.0.0
  transport: tcp
  port: 443
listener:
  service: orders-api
  process: orders-api
  version: "4.8.2"
exposure:
  reachable_from: internet
  public_frontend: orders-public-lb
  backend_mapping: tcp-443-to-tcp-8443
controls:
  tls: required
  authentication: oauth2
  logging: enabled
ownership:
  service_owner: commerce-platform
  operations_team: platform-oncall
approval:
  status: approved
  review_date: 2026-11-28
discovery:
  host_source: os-socket-inventory
  network_source: approved-external-scan
  observed_at: 2026-11-28T09:00:00Z
```

Các giá trị chỉ minh họa. Không lưu secret, token hoặc thông tin xác thực trong port inventory. Nếu dịch vụ được công khai qua load balancer, ghi liên kết giữa listener frontend và backend mapping thay vì chỉ ghi một cổng duy nhất.

## 8. Ánh xạ cổng với dịch vụ và owner

Số cổng thường gợi ý một dịch vụ, nhưng không chứng minh dịch vụ thực tế đang chạy. Ví dụ, TCP 443 thường được dùng cho HTTPS, nhưng có thể là giao thức khác; một ứng dụng HTTPS cũng có thể chạy trên cổng tùy chỉnh. Vì vậy, hãy dùng thông tin tiến trình, cấu hình ứng dụng, service discovery, banner hoặc fingerprint được thu thập hợp lệ để xác minh.

Port inventory nên liên kết cổng với:

- **Service catalog:** tên dịch vụ, mục đích nghiệp vụ, môi trường và mức độ quan trọng.
- **Asset inventory:** host, VM, container, pod, load balancer hoặc managed service.
- **Ownership:** business owner, technical owner và nhóm vận hành.
- **Configuration as Code:** nguồn khai báo listener, firewall, ingress hoặc service port.
- **Change record:** ticket hoặc pull request phê duyệt mở, đóng hoặc thay đổi cổng.
- **Dependency map:** caller, backend, database, broker và dịch vụ được gọi.

Nếu không tìm được owner, đánh dấu `owner_unknown`, ghi nguồn phát hiện và giao đầu mối xác minh. Không tự gán owner theo hostname, người tạo VM hoặc nhóm đang sở hữu subnet khi chưa xác nhận trách nhiệm của dịch vụ.

## 9. Kiểm kê cổng trong cloud, container và Kubernetes

Trong hạ tầng hiện đại, cổng có thể được ánh xạ qua nhiều lớp. Một port inventory chỉ đọc trạng thái socket trong container sẽ không phản ánh đầy đủ cách dịch vụ được công khai.

### Cloud và load balancer

Kiểm tra listener của load balancer, target group, health check, security group, network ACL, firewall, route table, NAT và private endpoint. Phân biệt listener frontend với port backend. Ví dụ, load balancer có thể nhận HTTPS trên TCP 443 rồi chuyển tiếp đến ứng dụng ở TCP 8443. Nếu chỉ kiểm kê port backend, có thể bỏ lỡ điểm vào Internet; nếu chỉ kiểm kê port 443, có thể không biết backend nào nhận lưu lượng.

### Container

Phân biệt:

- Port mà tiến trình lắng nghe bên trong container.
- Port được khai báo trong image hoặc manifest.
- Port được publish ra host.
- Port mà service hoặc proxy sử dụng để chuyển tiếp.

Khai báo `EXPOSE` trong image không tự động mở cổng ra mạng. Cần kiểm tra cấu hình runtime, network mode, published port, host firewall và đường truy cập thực tế.

### Kubernetes

Các trường thường cần đối chiếu:

- `containerPort`: cổng được khai báo cho container; bản thân khai báo không đảm bảo tiến trình đang listen.
- `Service.port`: cổng mà Kubernetes Service cung cấp.
- `targetPort`: cổng đích trên pod.
- `nodePort`: cổng được mở trên node cho loại Service tương ứng.
- `Ingress` hoặc Gateway listener: điểm nhận lưu lượng HTTP/HTTPS hoặc giao thức được hỗ trợ.
- `NetworkPolicy`: quy tắc cho phép hoặc giới hạn luồng giữa pod/namespace.

Một Service kiểu `ClusterIP` thường chỉ được truy cập trong cluster theo cấu hình mạng; `NodePort` hoặc `LoadBalancer` có thể mở rộng khả năng tiếp cận ra node hoặc mạng bên ngoài. Kết quả thực tế còn phụ thuộc CNI, cloud integration, firewall và cấu hình cluster. Cần liên kết service, ingress, pod, node và listener cloud để thấy đầy đủ đường đi.

## 10. Đánh giá rủi ro của cổng và dịch vụ

Không nên đánh giá rủi ro chỉ dựa trên số cổng. Cùng một cổng có thể phục vụ dịch vụ khác nhau, với mức bảo vệ và tác động khác nhau. Cần kết hợp khả năng tiếp cận, chức năng, phiên bản, xác thực, quyền và giá trị tài sản.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Exposure | Cổng có thể truy cập từ Internet, mạng nội bộ, VPN hay chỉ từ workload được chỉ định? |
| Service identity | Tiến trình nào đang sử dụng cổng? Phiên bản và cấu hình có được xác minh không? |
| Authentication | Dịch vụ có yêu cầu xác thực? Có giao diện quản trị hoặc anonymous access không? |
| Authorization | Người gọi có bị giới hạn theo hành động, đối tượng và tenant không? |
| Data sensitivity | Dịch vụ xử lý dữ liệu công khai, nội bộ hay nhạy cảm? |
| Privilege | Dịch vụ chạy với quyền hệ điều hành, cloud hoặc database nào? |
| Vulnerability | Phiên bản có lỗ hổng đã biết hoặc đã hết hỗ trợ không? |
| Segmentation | Cổng có thể được tiếp cận từ những vùng mạng nào? Egress có bị giới hạn không? |
| Monitoring | Có log kết nối, cảnh báo bất thường và owner tiếp nhận không? |
| Business need | Cổng có còn cần thiết và được phê duyệt không? |

Các trường hợp thường cần ưu tiên:

- Cổng quản trị hoặc remote access công khai mà không có kiểm soát truy cập phù hợp.
- Database, cache, message broker hoặc giao diện điều khiển được mở rộng ra Internet ngoài dự kiến.
- Dịch vụ không xác thực hoặc dùng credential mặc định.
- Cổng không rõ owner, không rõ mục đích hoặc không còn được sử dụng.
- Dịch vụ cũ, phiên bản hết hỗ trợ hoặc có lỗ hổng nghiêm trọng.
- Cổng nội bộ có thể tiếp cận từ nhiều vùng không cần thiết và chạy với quyền rộng.

Một cổng public 443 có thể được chấp nhận nếu đó là frontend ứng dụng được phê duyệt và có kiểm soát phù hợp. Một cổng quản trị chỉ mở nội bộ vẫn có thể có rủi ro cao nếu nhiều máy trạm hoặc workload không tin cậy truy cập được. Đánh giá phải dựa trên ngữ cảnh.

## 11. Xử lý cổng không cần thiết hoặc phơi lộ sai

Khi phát hiện cổng không cần thiết, cần xác minh mục đích và phụ thuộc trước khi đóng. Tắt listener hoặc xóa firewall rule quá vội có thể làm gián đoạn dịch vụ, health check, replication hoặc luồng vận hành.

Quy trình xử lý đề xuất:

1. Xác minh tài sản, tiến trình, dịch vụ và owner.
2. Đối chiếu với service catalog, IaC, firewall rule, load balancer và change record.
3. Xác định caller, nguồn mạng, lịch chạy, health check và phụ thuộc liên quan.
4. Xác nhận cổng còn cần thiết; nếu cần, xác định nguồn truy cập tối thiểu.
5. Lập thay đổi có phê duyệt, kế hoạch triển khai và phương án rollback phù hợp.
6. Đóng listener hoặc giới hạn nguồn truy cập; cập nhật policy ở đúng lớp.
7. Kiểm tra lại từ host và các góc nhìn mạng liên quan, xác minh ứng dụng vẫn hoạt động.
8. Cập nhật inventory, trạng thái phê duyệt và bằng chứng sau thay đổi.

Ưu tiên loại bỏ listener không sử dụng, giới hạn phạm vi nguồn, tách giao diện quản trị, dùng private endpoint và áp dụng segmentation. Nếu cổng cần tồn tại, hãy bảo vệ dịch vụ phía sau bằng xác thực mạnh, phân quyền tối thiểu, mã hóa, cập nhật phiên bản và logging phù hợp.

## 12. Kiểm thử port inventory có phạm vi

Kiểm tra cổng có thể ảnh hưởng đến tính sẵn sàng hoặc tạo lưu lượng bất thường. Trước khi quét, cần xác định rõ quyền kiểm tra, tài sản, nguồn phát sinh lưu lượng và giới hạn.

Kế hoạch nên ghi:

- Mục tiêu: xác minh listener, kiểm tra exposure, đối chiếu firewall hay tìm dịch vụ không được khai báo.
- Danh sách IP, hostname, resource ID, subnet và môi trường được phép.
- Giao thức và cổng cần kiểm tra; lý do chọn phạm vi.
- Điểm đặt scanner: Internet, VPN, subnet ứng dụng hoặc mạng quản trị.
- Thời gian, tốc độ, số kết nối và giới hạn ảnh hưởng.
- Hệ thống loại trừ, thiết bị nhạy cảm và dịch vụ bên thứ ba.
- Đầu mối liên hệ, điều kiện dừng, cách xử lý phát hiện ngoài dự kiến.
- Cách lưu kết quả, bảo vệ thông tin và thời hạn lưu bằng chứng.

Phối hợp các phương pháp:

1. **Host-based discovery:** lấy socket, PID, process, bind address và network namespace.
2. **Configuration review:** kiểm tra firewall, security group, load balancer, NAT, ingress và NetworkPolicy.
3. **Network observation:** kiểm tra từ các vùng được phê duyệt để xác định khả năng tiếp cận.
4. **Service verification:** đối chiếu tiến trình, cấu hình và fingerprint để xác định dịch vụ thực tế.
5. **Change validation:** so sánh kết quả trước và sau khi đóng hoặc giới hạn cổng.

Không nên coi một lần quét là bằng chứng đầy đủ cho toàn bộ môi trường. Scanner có thể không thấy tài sản đang tắt, bị chặn, chỉ hoạt động theo lịch hoặc chỉ được truy cập từ một mạng khác. Ghi rõ giới hạn quan sát để người đọc hiểu kết quả.

## 13. Theo dõi thay đổi và duy trì inventory

Port inventory nhanh chóng lỗi thời nếu chỉ thu thập một lần. Deployment mới có thể tạo listener; một rule firewall có thể mở thêm nguồn; autoscaling có thể tạo instance; một load balancer có thể thêm target; một dịch vụ thử nghiệm có thể bị để lại sau khi dự án kết thúc.

Nên theo dõi sự kiện:

- Listener, port mapping hoặc service endpoint mới được tạo.
- Firewall, security group, network ACL hoặc NetworkPolicy thay đổi.
- Load balancer, ingress, NAT, public IP hoặc DNS mapping thay đổi.
- Container image, Kubernetes Service, NodePort hoặc Gateway listener thay đổi.
- Tiến trình mới bắt đầu lắng nghe trên cổng nhạy cảm.
- Dịch vụ ngừng hoạt động nhưng firewall rule hoặc public mapping vẫn tồn tại.
- Cổng được mở tạm thời nhưng ngoại lệ đã hết hạn.
- Owner, môi trường hoặc mục đích của dịch vụ thay đổi.

Với Infrastructure as Code, kiểm tra thay đổi listener và rule mạng trong pull request, kết hợp policy-as-code để phát hiện cổng quản trị hoặc database bị mở sai phạm vi. Với tài sản được cấu hình thủ công, dùng cloud audit log, network configuration management và host telemetry. Kết hợp event-driven monitoring với đồng bộ định kỳ để phát hiện sự kiện bị bỏ lỡ.

Mỗi phát hiện mới nên được đối chiếu với inventory hiện có. Nếu một cổng chưa được phê duyệt xuất hiện, tạo yêu cầu xác minh owner và mục đích. Nếu một listener biến mất, xác nhận service đã được ngừng hoặc chuyển đi trước khi đánh dấu đã đóng; một lần scan không thấy phản hồi không đủ chứng minh cổng đã bị loại bỏ.

## 14. Chỉ số theo dõi port inventory

Các chỉ số nên giúp nhóm biết phạm vi quan sát, mức phơi lộ và hiệu quả xử lý.

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản trong phạm vi có dữ liệu port inventory mới | Đo độ bao phủ và độ mới |
| Số listener chưa ánh xạ được service hoặc owner | Phát hiện điểm cuối chưa rõ trách nhiệm |
| Số cổng public chưa được phê duyệt | Theo dõi exposure ngoài dự kiến |
| Số cổng quản trị có thể truy cập từ vùng không cần thiết | Theo dõi rủi ro truy cập quản trị |
| Số dịch vụ hết hỗ trợ hoặc có lỗ hổng nghiêm trọng | Đo rủi ro kỹ thuật của dịch vụ |
| Số cổng không hoạt động nhưng policy vẫn cho phép | Phát hiện rule dư thừa |
| Thời gian từ phát hiện đến khi có owner | Đo khả năng điều phối xử lý |
| Thời gian xử lý cổng phơi lộ ngoài dự kiến | Đo hiệu quả giảm attack surface |
| Tỷ lệ ngoại lệ cổng được rà soát đúng hạn | Đo chất lượng quản trị ngoại lệ |

Mỗi chỉ số cần có định nghĩa, mẫu số, phạm vi, nguồn dữ liệu và chu kỳ đo. Không nên đặt mục tiêu giảm số cổng bằng mọi giá; một số cổng cần thiết cho hoạt động kinh doanh. Mục tiêu là loại bỏ hoặc giới hạn cổng không cần thiết và bảo đảm mọi điểm giao tiếp quan trọng có owner cùng kiểm soát phù hợp.

## 15. Ví dụ thực hành: tìm dịch vụ quản trị phơi lộ ngoài dự kiến

Một nhóm bảo mật kiểm tra một môi trường cloud production từ góc nhìn Internet và phát hiện một endpoint quản trị trên TCP 8443. CMDB chỉ ghi nhận cổng HTTPS 443 của ứng dụng. Nhóm đối chiếu DNS, load balancer listener, target group, security group và host socket để xác định endpoint 8443 được chuyển tiếp đến một giao diện quản trị trên máy chủ ứng dụng.

Kết quả xác minh cho thấy listener được tạo trong một thay đổi thử nghiệm trước đó. Rule security group cho phép nguồn rộng hơn dự kiến; giao diện quản trị dùng xác thực nhưng không thuộc danh sách endpoint công khai được phê duyệt. Owner xác nhận không cần truy cập trực tiếp từ Internet.

| Phát hiện | Ý nghĩa | Hành động |
|---|---|---|
| TCP 8443 không có trong inventory | Điểm giao tiếp chưa được ghi nhận | Bổ sung bản ghi, owner và nguồn phát hiện |
| Load balancer chuyển tiếp đến host port 8443 | Backend có thể tiếp cận qua frontend | Ghi mapping frontend/backend và đường truy cập |
| Rule cho phép nguồn quá rộng | Phạm vi tiếp cận lớn hơn nhu cầu | Giới hạn nguồn theo vùng quản trị được duyệt |
| Giao diện quản trị không cần public | Public exposure không có mục đích | Gỡ listener công khai và xác minh đường quản trị thay thế |
| Thay đổi thử nghiệm chưa được thu hồi | Quy trình vòng đời ngoại lệ chưa đầy đủ | Bổ sung ngày hết hạn và kiểm tra sau thay đổi |

Nhóm phối hợp với owner để cập nhật cấu hình, xác minh truy cập từ Internet không còn thành công và kiểm tra quản trị qua VPN vẫn hoạt động. Sau đó, inventory được cập nhật trạng thái, bằng chứng, change record và cảnh báo cho listener mới trên cổng quản trị.

## 16. Sai lầm thường gặp

- **Chỉ lưu số cổng:** thiếu giao thức, địa chỉ bind, tài sản, dịch vụ và owner nên không thể đánh giá đúng điểm cuối.
- **Đồng nhất listener với exposure:** bỏ qua firewall, route, NAT, load balancer và góc nhìn nguồn truy cập.
- **Đồng nhất firewall allow với dịch vụ đang chạy:** policy cho phép không chứng minh có tiến trình nhận kết nối.
- **Chỉ quét TCP:** bỏ qua UDP và các giao thức không dùng port khi chúng liên quan đến phạm vi.
- **Dùng tên dịch vụ theo số cổng mà không xác minh:** ứng dụng có thể chạy trên cổng tùy chỉnh hoặc dùng giao thức khác.
- **Không phân biệt cổng nguồn và cổng đích:** đưa ephemeral port của client vào danh sách listener.
- **Bỏ qua IPv6:** chỉ kiểm tra IPv4 có thể bỏ sót đường tiếp cận qua IPv6.
- **Coi `0.0.0.0` là Internet-facing:** bind all-interface chỉ mô tả listener cục bộ; cần xác minh đường mạng.
- **Quét không có phạm vi hoặc giới hạn:** có thể ảnh hưởng thiết bị và dịch vụ ngoài mục tiêu.
- **Không cập nhật sau deployment:** inventory nhanh chóng không còn phản ánh trạng thái môi trường.

## 17. Checklist triển khai port inventory

- [ ] Phạm vi tài sản, subnet, môi trường và góc nhìn kiểm tra đã được xác định.
- [ ] TCP, UDP và giao thức liên quan đã được xem xét.
- [ ] Listener được thu thập từ host, container hoặc network namespace phù hợp.
- [ ] Địa chỉ bind, interface, port và process/service đã được ghi nhận.
- [ ] Firewall, security group, NAT, load balancer, ingress và network policy đã được đối chiếu.
- [ ] Phân biệt trạng thái listening, reachable, filtered và unknown.
- [ ] Cổng frontend được liên kết với backend mapping và owner.
- [ ] Mỗi cổng quan trọng có mục đích, owner và trạng thái phê duyệt.
- [ ] Cổng quản trị, database, cache và broker được rà soát exposure đặc biệt.
- [ ] Dịch vụ được xác minh bằng cấu hình hoặc fingerprint phù hợp, không chỉ dựa vào số cổng.
- [ ] Kế hoạch quét có phạm vi, thời gian, giới hạn và điều kiện dừng.
- [ ] Thay đổi listener, firewall và load balancer được theo dõi.
- [ ] Cổng không cần thiết được đóng hoặc giới hạn sau khi xác minh phụ thuộc.
- [ ] Kết quả sau khắc phục được kiểm tra lại và inventory được cập nhật.

Port inventory hiệu quả cần kết hợp listener trên tài sản với đường truy cập qua mạng và dịch vụ thực tế phía sau cổng. Khi mỗi điểm cuối có giao thức, owner, mục đích, exposure, bằng chứng và lịch sử thay đổi, nhóm bảo mật có thể phát hiện cổng không cần thiết, giới hạn các đường tiếp cận và duy trì attack surface phù hợp với nhu cầu vận hành.
