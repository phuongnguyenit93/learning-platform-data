# Remove unused port: giảm bề mặt mạng bằng cách loại bỏ listener không cần thiết

Mỗi network port đang lắng nghe có thể tạo một điểm vào cho ứng dụng, hệ điều hành hoặc dịch vụ hạ tầng. Một port có thể được dùng cho API, database, remote administration, monitoring, debug, service discovery hoặc giao tiếp giữa các workload. Nếu listener không còn phục vụ mục đích hợp lệ nhưng vẫn chạy, nó làm tăng số đường mà attacker có thể dò tìm, xác thực, khai thác hoặc dùng để di chuyển ngang.

Remove unused port là quá trình xác định port và listener không còn cần thiết, xác minh dependency, loại bỏ dịch vụ hoặc đường công bố tương ứng, rồi kiểm tra lại để bảo đảm chức năng hợp lệ vẫn hoạt động. Việc đóng port chỉ ở firewall có thể giảm reachability nhưng không nhất thiết loại bỏ process, credential hoặc listener. Ngược lại, dừng một service mà không kiểm tra dependency có thể làm gián đoạn health check, monitoring, replication hoặc nghiệp vụ.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê port theo host, process, protocol, bind address, owner, purpose, consumer, network path và environment. Mục tiêu là giữ lại listener có owner và use case rõ ràng, thu hẹp phạm vi truy cập của listener cần thiết, loại bỏ listener dư thừa và chứng minh thay đổi không tạo outage hoặc mở đường thay thế.

## 1. Port, listener và exposure là gì?

Port là số định danh logic trong transport protocol, thường là TCP hoặc UDP. Một process có thể bind một socket vào địa chỉ IP và port để nhận kết nối hoặc datagram. Khi socket ở trạng thái lắng nghe, nó tạo một listener. Listener có thể chỉ truy cập được từ loopback, một interface private, một network namespace hoặc có thể được công bố ra mạng rộng hơn qua routing, firewall, NAT, proxy, load balancer hay ingress.

Phân biệt các khái niệm:

- **Port:** số định danh trong TCP/UDP, ví dụ 443/TCP hoặc 53/UDP.
- **Socket:** endpoint giao tiếp gắn với protocol, địa chỉ và port.
- **Listener:** socket đang chờ kết nối hoặc datagram đến.
- **Process/service:** chương trình sở hữu hoặc sử dụng socket.
- **Bind address:** địa chỉ/interface mà process lắng nghe.
- **Exposure:** tập hợp đường mạng cho phép client tiếp cận listener.
- **Port mapping:** ánh xạ port giữa host, container, service hoặc proxy.
- **Firewall rule:** điều kiện cho phép hoặc chặn traffic; không đồng nghĩa listener đã bị tắt.

Một port có listener không tự động có nghĩa Internet có thể truy cập. Một port không xuất hiện trong danh sách listener ở host cũng không chứng minh dịch vụ không được công bố qua proxy, container, load balancer hoặc thiết bị mạng khác.

## 2. Vì sao cần loại bỏ port không sử dụng?

Listener dư thừa có thể:

- Tiết lộ banner, version, hostname hoặc thông tin dịch vụ.
- Tạo điểm vào cho lỗ hổng của daemon, framework hoặc giao thức cũ.
- Cho phép truy cập debug, admin, metrics hoặc management interface ngoài dự kiến.
- Tạo đường di chuyển ngang từ workload đã bị compromise.
- Mở rộng phạm vi quét và xác định mục tiêu của attacker.
- Giữ lại credential, cấu hình hoặc dữ liệu nhạy cảm trong dịch vụ không còn owner.
- Làm phức tạp firewall, monitoring và incident response.
- Tạo khác biệt giữa môi trường development, staging và production.

Giảm số listener giúp giảm bề mặt có thể tiếp cận và giảm số thành phần cần harden, patch, monitor và review. Tuy nhiên, số lượng port không phải thước đo duy nhất: một listener nội bộ có quyền cao có thể rủi ro hơn một listener public được bảo vệ tốt.

### 2.1. Port mở không đồng nghĩa port có thể khai thác

Rủi ro phụ thuộc vào process, protocol, bind address, authentication, authorization, network path, patch level và dữ liệu mà service xử lý. Cần phân biệt:

1. Process có socket đang lắng nghe.
2. Host firewall cho phép traffic đến socket.
3. Route/NAT/load balancer đưa traffic đến host.
4. Proxy hoặc ingress chuyển tiếp request đến listener.
5. Service chấp nhận kết nối.
6. Caller được authentication và authorization.
7. Caller có thể thực hiện hành động hoặc truy cập dữ liệu.

Đóng port có thể cắt một số bước nhưng không thay thế kiểm soát identity và authorization ở các service vẫn cần hoạt động.

## 3. Phân loại port và listener

### 3.1. Theo transport protocol

- **TCP:** kết nối có trạng thái, thường dùng cho HTTPS, SSH, database, message broker và nhiều API.
- **UDP:** datagram không có kết nối theo cách TCP; thường dùng cho DNS, DHCP, NTP, QUIC và một số giao thức media.
- **Other IP protocols:** một số dịch vụ dùng protocol IP khác TCP/UDP; inventory cần bao gồm nếu hạ tầng sử dụng.

Không giả định mọi port number có một ứng dụng duy nhất. Cùng số port có thể được dùng bởi service khác nhau ở host, container hoặc network namespace khác nhau.

### 3.2. Theo phạm vi bind

| Bind address | Ý nghĩa thường gặp | Câu hỏi cần kiểm tra |
|---|---|---|
| 127.0.0.1 | Loopback IPv4 | Có proxy/local process nào chuyển tiếp ra ngoài không? |
| ::1 | Loopback IPv6 | Có IPv6 listener riêng không? |
| 0.0.0.0 | Tất cả IPv4 interface | Host có interface public/private nào? |
| :: | Wildcard IPv6 | Stack có chấp nhận IPv4-mapped connection không? |
| Private interface IP | Một interface nội bộ | Network nào route được đến interface? |
| Public interface IP | Interface public | Có cần public exposure không? |

Bind vào loopback có thể giảm exposure nhưng không thay authentication nếu local process không tin cậy hoặc host đã bị compromise. Bind vào private IP cũng không đồng nghĩa chỉ một service được phép kết nối.

### 3.3. Theo mục đích

- Application/API listener.
- Database/cache listener.
- Remote administration: SSH, RDP, WinRM hoặc management protocol.
- Monitoring/metrics/debug.
- Service discovery và control plane.
- Message broker, queue và replication.
- File transfer hoặc legacy integration.
- Temporary test, development hoặc troubleshooting listener.

Port được gọi là “unused” khi không còn consumer hoặc use case được owner xác nhận trong phạm vi và thời gian phù hợp. Không đánh dấu unused chỉ vì không thấy traffic trong một khoảng ngắn.

## 4. Phân biệt host port, container port và service port

Trong môi trường container, một service có thể được mô tả ở nhiều lớp:

- Process trong container bind một port.
- Container image khai báo port metadata.
- Runtime publish port ra host.
- Kubernetes Pod khai báo containerPort.
- Kubernetes Service ánh xạ port đến targetPort.
- NodePort hoặc LoadBalancer công bố service.
- Ingress/Gateway định tuyến đến service.
- Service mesh sidecar mở listener phụ.

Khai báo containerPort không tự động công bố port ra host hoặc Internet. Ngược lại, port có thể được publish qua runtime hoặc proxy dù metadata trong image không thể hiện rõ.

### 4.1. Docker và container runtime

Review:

- Port được process bind bên trong container.
- Host port mapping và bind address.
- Compose/stack configuration.
- Network mode, host networking và shared namespace.
- Sidecar hoặc proxy listener.
- Health check và monitoring endpoint.
- Container restart policy và service owner.

Một mapping bind vào mọi host interface có thể mở listener ra network rộng hơn dự kiến. Khi cần service nội bộ, chỉ publish trong network scope phù hợp và dùng firewall/network policy bổ sung.

### 4.2. Kubernetes

Phân biệt:

- Pod IP và container listener.
- Service ClusterIP, NodePort và LoadBalancer.
- Ingress/Gateway listener và route.
- hostPort và hostNetwork.
- Sidecar/service mesh admin hoặc metrics port.
- Kubelet, API server và control plane port.

Một ClusterIP thường không public trực tiếp nhưng workload trong cluster có thể truy cập nếu network policy cho phép. NodePort hoặc LoadBalancer có thể mở đường ngoài dự kiến. Ingress có thể chuyển tiếp đến targetPort mà không có port public tương ứng trên Pod.

## 5. Inventory port và listener

Trước khi đóng port, lập inventory đủ để biết process nào sở hữu socket và ai phụ thuộc vào nó.

| Trường inventory | Nội dung cần ghi |
|---|---|
| Asset/host | Hostname, asset ID hoặc workload |
| Environment | Development, staging, production hoặc lab |
| Protocol | TCP, UDP hoặc protocol khác |
| Local address | Bind address/interface |
| Port | Số port |
| Process/service | PID, process name, service unit hoặc container |
| Owner | Team/service owner và contact |
| Purpose | Use case cụ thể |
| Consumers | Client, monitoring, health check, integration hoặc downstream |
| Network path | Route, firewall, NAT, proxy, ingress và load balancer |
| Authentication | Cơ chế xác thực |
| Authorization | Quyền caller và resource scope |
| Data classification | Dữ liệu được xử lý |
| Exposure | Loopback, private, shared network hoặc public |
| Last observed | Thời điểm listener/traffic được quan sát |
| Decision | Keep, restrict, remove hoặc investigate |
| Evidence | Config, process owner, traffic, change record và test |

Không lưu credential, token hoặc payload nhạy cảm trong inventory. Dùng reference và metadata đã redacted.

## 6. Phát hiện listener trên host

Việc kiểm kê cần xem cả TCP và UDP, IPv4 và IPv6, process owner và service manager.

### 6.1. Windows

Các lệnh đọc trạng thái phổ biến:

~~~powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess

Get-Process -Id 1234

netstat -ano
~~~

Thay PID minh họa bằng PID được quan sát. Đối chiếu PID với service/process owner, executable path, service account và startup configuration. PID có thể thay đổi sau restart, vì vậy inventory nên lưu service identity và thời điểm quan sát.

### 6.2. Linux

Các lệnh đọc trạng thái phổ biến:

~~~bash
ss -lntup
lsof -nP -iTCP -sTCP:LISTEN
systemctl list-units --type=service --state=running
~~~

Quyền đọc process ownership có thể yêu cầu quyền quản trị. Dùng quyền tối thiểu cần thiết và không chạy lệnh thay đổi service trong giai đoạn discovery. Đối chiếu socket với systemd unit, container runtime, supervisor hoặc process manager.

### 6.3. Lưu ý khi đọc kết quả

- Một process có thể bind nhiều address/port.
- Một port number có thể xuất hiện ở IPv4 và IPv6.
- UDP endpoint không có trạng thái LISTEN giống TCP nhưng vẫn có thể nhận datagram.
- PID có thể thuộc process supervisor hoặc proxy.
- Container network namespace có bảng socket riêng.
- Service có thể mở listener động sau khi khởi động hoặc chỉ trong một workflow.
- Host scan không thấy listener không có nghĩa load balancer hoặc gateway không công bố route.

## 7. Phát hiện exposure ngoài host

Inventory host cần được đối chiếu với network control plane:

- Cloud security group, network ACL và firewall.
- On-premises firewall, router và NAT.
- Public/private load balancer.
- Reverse proxy, API gateway và ingress.
- Service mesh gateway và sidecar.
- Kubernetes Service, Ingress, Gateway API và NetworkPolicy.
- DNS record và service discovery.
- VPN, bastion, private endpoint và peering.
- Port forwarding, tunnel và remote access tooling.

### 7.1. Listener và network exposure

Một port có thể:

- Lắng nghe nhưng firewall chặn.
- Không lắng nghe ở host nhưng load balancer vẫn có target khác.
- Chỉ public qua proxy/gateway.
- Chỉ reachable từ một subnet hoặc workload identity.
- Được tunnel qua một kênh khác.

Do đó, cần xác định cả listener và đường tiếp cận. Khi loại bỏ port, phải kiểm tra mọi lớp publish/forward để tránh giữ lại một route mồ côi hoặc một listener chưa được kiểm soát.

## 8. Xác định port thực sự không sử dụng

Không có traffic trong log không đủ để kết luận một port không cần thiết. Có thể consumer chỉ hoạt động theo lịch, trong failover, khi backup, khi deploy hoặc khi incident.

Thu thập:

- Owner xác nhận purpose và consumer.
- Application/service dependency map.
- Firewall, proxy và load balancer flow logs.
- NetFlow/VPC flow logs hoặc network telemetry.
- DNS/service discovery record.
- Monitoring scrape target và health check.
- Backup, replication, DR và failover schedule.
- Job, cron, scheduled task và batch integration.
- Deployment/maintenance procedure.
- Change history và thời điểm listener được tạo.

### 8.1. Cửa sổ quan sát

Chọn cửa sổ đủ bao phủ chu kỳ nghiệp vụ. Một hệ thống chạy batch cuối tháng hoặc DR test hàng quý không thể được đánh giá chỉ từ log một ngày. Ghi rõ cửa sổ quan sát và những hoạt động hiếm chưa xuất hiện.

### 8.2. Phân loại quyết định

| Decision | Tiêu chí |
|---|---|
| Keep | Có owner, consumer và use case được xác nhận |
| Restrict | Cần listener nhưng exposure rộng hơn yêu cầu |
| Remove | Không còn consumer/use case và có kế hoạch rollback |
| Investigate | Owner hoặc dependency chưa rõ, evidence chưa đủ |
| Exception | Cần giữ vì lý do nghiệp vụ có owner, scope và expiry |

Unknown không đồng nghĩa unused. Port không rõ owner cần được điều tra và gán trách nhiệm trước khi thay đổi.

## 9. Phân tích dependency trước khi đóng port

Các consumer dễ bị bỏ sót:

- Load balancer health check.
- Monitoring, metrics scraper và synthetic probe.
- Service discovery và cluster membership.
- Database replication, backup và restore.
- Message broker, queue consumer và event streaming.
- DNS, DHCP, NTP và identity service.
- Deployment agent, configuration management và endpoint management.
- Service mesh control plane và sidecar.
- Legacy integration, partner connection và scheduled batch.
- Incident response, remote support và break-glass.

Với mỗi consumer, ghi source, destination, protocol, port, thời gian sử dụng, authentication, owner và hành vi khi kết nối thất bại.

## 10. Ưu tiên port cần loại bỏ

Không nên ưu tiên chỉ dựa vào số port. Xem xét:

- Public exposure và phạm vi network.
- Authentication và authorization.
- Process privilege và service account.
- Data classification và hành động có thể thực hiện.
- Patch status và tuổi của component.
- Owner và trạng thái support.
- Traffic quan sát được và dependency confidence.
- Khả năng bị dùng làm lateral movement.
- Tác động nếu đóng nhầm.
- Khả năng rollback và giám sát.

Listener public không có authentication, management interface hoặc debug endpoint cũ thường cần review sớm. Listener nội bộ có quyền cao cũng cần ưu tiên nếu nhiều workload không tin cậy có thể tiếp cận.

## 11. Cách giảm exposure trước khi xóa listener

Trong một số trường hợp, service vẫn cần hoạt động nhưng không cần public exposure. Có thể giảm phạm vi trước:

- Bind vào loopback hoặc interface private phù hợp.
- Chuyển management interface sang network quản trị riêng.
- Giới hạn source CIDR hoặc workload identity.
- Bỏ port khỏi public load balancer/ingress.
- Thay NodePort/hostPort bằng internal Service khi kiến trúc hỗ trợ.
- Dùng private endpoint hoặc VPN/bastion có kiểm soát.
- Bật TLS/mTLS và authentication phù hợp.
- Giới hạn method, route và operation.
- Dùng firewall/NetworkPolicy allowlist.

Đây là biện pháp giảm exposure. Nếu service không còn use case, cần tắt service/listener và dọn các cấu hình publish liên quan.

## 12. Quy trình loại bỏ port an toàn

### 12.1. Trước thay đổi

1. Xác nhận port, protocol, bind address và process owner.
2. Xác nhận service owner và use case.
3. Kiểm tra traffic và dependency trong cửa sổ phù hợp.
4. Kiểm tra health check, monitoring, backup, DR và deployment.
5. Xác định mọi lớp publish: host firewall, cloud rule, NAT, LB, proxy, ingress và container mapping.
6. Xác định thứ tự thay đổi và rollback.
7. Tạo change record và thông báo consumer bị ảnh hưởng.

### 12.2. Thực hiện

Tùy nguyên nhân, có thể:

- Tắt feature hoặc module mở listener.
- Disable service hoặc scheduled task không còn cần.
- Xóa port mapping hoặc service exposure.
- Xóa route/ingress/load balancer listener.
- Thu hồi firewall/security group rule.
- Bỏ hostPort/NodePort hoặc service endpoint.
- Thu hồi DNS/service discovery record không còn hợp lệ.
- Xóa secret/credential chỉ dùng cho service đã nghỉ theo quy trình quản lý secret.

Thực hiện theo change plan đã duyệt. Không dừng process chỉ dựa trên số port hoặc tên process chưa được xác minh.

### 12.3. Sau thay đổi

- Kiểm tra listener không còn tồn tại trên đúng host/interface.
- Kiểm tra port không còn được publish qua proxy/LB/ingress.
- Kiểm tra TCP và UDP, IPv4 và IPv6.
- Kiểm tra consumer hợp lệ và health check.
- Kiểm tra log lỗi, timeout, retry và service degradation.
- Kiểm tra firewall/network policy không có rule thay thế mở rộng hơn.
- Cập nhật inventory và change record.
- Xác nhận rollback không cần thiết hoặc thực hiện rollback nếu có lỗi.

## 13. Ví dụ kiểm tra trên Windows và Linux

Các lệnh dưới đây chỉ đọc trạng thái và giúp discovery. Chúng không tự đóng port.

### 13.1. Windows

~~~powershell
Get-NetTCPConnection -State Listen |
  Sort-Object LocalPort |
  Format-Table LocalAddress, LocalPort, OwningProcess

Get-NetUDPEndpoint |
  Sort-Object LocalPort |
  Format-Table LocalAddress, LocalPort, OwningProcess

Get-Service |
  Where-Object Status -eq 'Running' |
  Select-Object Name, DisplayName, StartType
~~~

Sau khi tìm PID, xác minh process, service name, executable path, service account, startup type và owner. Nếu listener thuộc service dùng chung, cần xác minh các chức năng khác trước khi disable.

### 13.2. Linux

~~~bash
ss -lntup
systemctl list-units --type=service --state=running
systemctl list-sockets
~~~

Đối chiếu socket activation, systemd unit, container và process supervisor. Một service có thể chỉ khởi chạy khi socket nhận kết nối; tắt process hiện tại mà giữ socket activation có thể khiến listener xuất hiện lại.

## 14. Docker và Kubernetes port cleanup

### 14.1. Docker

Review port mapping, network mode và service definition:

~~~bash
docker ps
docker port CONTAINER_ID
docker inspect CONTAINER_ID
~~~

Các kết quả inspect có thể chứa environment variable hoặc metadata nhạy cảm; chỉ trích xuất field cần thiết và không đưa output nguyên bản vào báo cáo. Kiểm tra compose/stack configuration và nơi cấu hình được quản lý để thay đổi bền vững qua lần deploy sau.

### 14.2. Kubernetes

Các lệnh đọc trạng thái phổ biến:

~~~bash
kubectl get svc -A
kubectl get ingress -A
kubectl get gateway -A
kubectl get pods -A -o wide
kubectl get networkpolicy -A
~~~

Xem Service type, port, targetPort, nodePort, selector, ingress route, gateway listener, Pod port, hostPort và sidecar. Thay đổi source of truth như Helm values, Kustomize hoặc manifest quản lý; không chỉ sửa tài nguyên runtime nếu controller sẽ khôi phục cấu hình cũ.

## 15. Firewall và cloud network rule

Sau khi xác nhận port không cần thiết, dọn rule ở đúng lớp:

- Host firewall.
- Cloud security group.
- Network ACL.
- Firewall appliance.
- Router/NAT.
- Load balancer listener.
- Proxy route.
- Kubernetes NetworkPolicy.
- Service mesh authorization/network rule.

Không xóa rule rộng nếu rule đang bảo vệ nhiều service. Ưu tiên thay đổi rule cụ thể theo source, destination, protocol và port. Xác minh rule precedence, stateful connection, IPv6 và alternate route.

### 15.1. Firewall rule không thay service lifecycle

Chặn traffic ở firewall có thể là containment hoặc defense-in-depth. Nếu process không còn cần thiết, nên tắt listener và dọn exposure để giảm resource, patch burden và khả năng bị truy cập từ một đường nội bộ khác.

### 15.2. Không tạo shadow rule

Khi thay đổi rule, kiểm tra rule trùng, rule cũ, broad allow và rule ở lớp khác. Một deny rule có thể bị allow rule ưu tiên cao hơn hoặc route khác bỏ qua. Ghi rõ policy set và vị trí áp dụng.

## 16. TCP, UDP và port động

TCP và UDP cần kiểm tra riêng. Một service có thể dùng cùng số port trên cả hai protocol; firewall rule TCP không tự động bảo vệ UDP.

Port động hoặc ephemeral port thường được hệ điều hành cấp cho kết nối outbound. Không đóng một dải ephemeral chỉ vì không thấy listener cố định. Phân biệt:

- Server listening port.
- Client source/ephemeral port.
- Dynamic RPC range.
- Service discovery allocated port.
- Temporary port do application tạo.

Một số hệ thống dùng dải port động cho RPC, media, cluster hoặc data transfer. Cần hiểu protocol và dependency trước khi thu hẹp dải.

## 17. Monitoring và phát hiện port mới

Sau khi giảm bề mặt, cần phát hiện listener mới xuất hiện ngoài baseline.

Theo dõi:

- New listening socket hoặc process bind.
- Process owner/PID thay đổi bất thường.
- Bind address chuyển từ loopback/private sang wildcard/public.
- Cloud firewall/security group mở port mới.
- Load balancer listener hoặc ingress route mới.
- Kubernetes NodePort, hostPort hoặc service type thay đổi.
- Service account hoặc container mở management endpoint.
- DNS record hoặc port forwarding mới.

Tạo baseline theo asset/environment và cảnh báo theo change window. Một port mới có thể hợp lệ khi deploy; cần gắn owner, change ID và thời gian hết hạn cho exception.

## 18. Rollback và xử lý gián đoạn

Nếu đóng port gây lỗi:

1. Xác định consumer bị ảnh hưởng và thời điểm lỗi bắt đầu.
2. So sánh với change record và listener/rule đã thay đổi.
3. Kiểm tra health check, DNS, proxy, firewall và service discovery.
4. Khôi phục rule hoặc listener theo rollback plan đã duyệt.
5. Xác minh service phục hồi và không mở rộng exposure quá mức.
6. Ghi nhận dependency bị bỏ sót và cập nhật inventory.
7. Tạo remediation mới để thu hẹp exposure mà không làm gián đoạn chức năng.

Rollback không nên trở thành lý do giữ port public vô thời hạn. Nếu cần exception, ghi owner, purpose, source scope, compensating control và expiry date.

## 19. Ví dụ thực tế: management port cũ trên ứng dụng

Một ứng dụng có API public trên HTTPS và một management listener cũ trên port 9000. Listener được dùng trong giai đoạn troubleshooting nhưng không còn owner. Một load balancer nội bộ vẫn chuyển tiếp traffic đến port này; firewall chỉ giới hạn một số subnet.

### 19.1. Discovery

- Xác minh process và service sở hữu port 9000.
- Xác minh bind address và listener trên IPv4/IPv6.
- Kiểm tra load balancer, target group và proxy route.
- Kiểm tra monitoring, health check và support runbook.
- Yêu cầu owner xác nhận use case hiện tại.

### 19.2. Decision

Owner xác nhận không còn consumer. Monitoring chỉ dùng HTTPS health endpoint. Management listener có thể được disable trong release kế tiếp.

### 19.3. Change

1. Tắt management feature trong cấu hình service.
2. Xóa listener port 9000 khỏi load balancer và proxy.
3. Thu hồi firewall rule chỉ dành cho port 9000.
4. Deploy qua change window và theo dõi health/traffic.
5. Kiểm tra process không còn bind port trên host/container.
6. Kiểm tra từ các network zone được phép rằng port không còn reachable.
7. Cập nhật inventory, owner và evidence.

Nếu listener không còn nhưng load balancer rule vẫn tồn tại, cần dọn rule để tránh route mồ côi. Nếu firewall rule bị xóa nhưng listener vẫn chạy, cần tắt service để giảm bề mặt tại host.

## 20. Baseline quản lý port

| Miền | Baseline khuyến nghị |
|---|---|
| Inventory | Mọi listener có host, protocol, address, process, owner và purpose |
| Ownership | Port không rõ owner được điều tra và gán trách nhiệm |
| Exposure | Bind address và network scope tối thiểu |
| Public listener | Có business need, owner, authentication và review |
| Management | Network quản trị riêng, MFA/strong auth và audit |
| Debug/metrics | Không public; chỉ consumer được duyệt |
| Containers | Review port mapping, host network, hostPort và sidecar |
| Kubernetes | Review Service, NodePort, LoadBalancer, Ingress, Gateway và NetworkPolicy |
| Firewall | Rule cụ thể theo source/destination/protocol/port |
| Lifecycle | Có change plan, maintenance window và rollback |
| Verification | Kiểm tra listener, exposure, consumer và health sau thay đổi |
| Monitoring | Alert listener hoặc exposure mới ngoài baseline |
| Exceptions | Owner, purpose, scope, expiry và compensating control |
| Review | Định kỳ và sau deploy, migration hoặc thay đổi network |

## 21. Quy trình review remove unused port

1. **Chốt phạm vi:** host, workload, account, cluster, environment và network zone.
2. **Phát hiện listener:** TCP, UDP, IPv4, IPv6, process và bind address.
3. **Truy owner:** service owner, team, deployment config và startup mechanism.
4. **Lập dependency map:** consumer, health check, monitoring, backup, DR và integration.
5. **Xác định exposure:** firewall, route, NAT, LB, proxy, ingress, service mesh và port mapping.
6. **Đánh giá use case:** traffic window, scheduled job, failure mode và owner confirmation.
7. **Phân loại:** keep, restrict, remove, investigate hoặc exception.
8. **Thiết kế change:** disable service/listener, dọn publish route và rule, chuẩn bị rollback.
9. **Thực hiện:** thay đổi theo source of truth và change window.
10. **Xác minh:** listener, reachability, health, consumer và log.
11. **Dọn cấu hình:** DNS, LB, firewall, service discovery và credential liên quan.
12. **Cập nhật inventory:** evidence, owner, decision và review date.

## 22. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Listener TCP được inventory | Có protocol, address, port, process và owner |
| UDP endpoint được inventory | Không bỏ sót vì không có TCP LISTEN state |
| IPv4 và IPv6 | Cả hai stack được kiểm tra |
| Bind wildcard | Được đánh giá theo mọi interface và route |
| Container port | Phân biệt metadata, internal port và host publish |
| Kubernetes Service | Xác minh type, port, targetPort, NodePort và ingress |
| Port không có traffic gần đây | Chưa bị kết luận unused nếu chưa đủ cửa sổ quan sát |
| Health check/monitoring | Consumer được xác minh trước khi đóng |
| Backup/DR/replication | Dependency định kỳ được xem xét |
| Firewall rule | Source, destination, protocol, port và precedence được kiểm tra |
| Listener đã disable | Không còn bind sau restart/deploy |
| Load balancer/proxy | Không còn route đến listener cũ |
| Negative network test | Port không reachable từ zone không được phép |
| Positive functional test | Consumer hợp lệ vẫn hoạt động |
| IPv6/alternate route | Không còn đường publish khác |
| Rollback | Có thể khôi phục trong điều kiện đã duyệt |
| New listener detection | Alert phát hiện port ngoài baseline |
| Exception | Có owner, scope, expiry và compensating control |

Ghi asset ID, protocol, port, bind address, process/service, source network, test time, change ID và kết quả. Không lưu payload hoặc credential nhạy cảm trong báo cáo.

## 23. Sai lầm thường gặp

- **Đóng port chỉ vì không thấy traffic:** bỏ sót batch, failover hoặc DR.
- **Chỉ đóng firewall:** process và listener vẫn tồn tại.
- **Chỉ dừng process:** service manager hoặc socket activation có thể mở lại listener.
- **Chỉ kiểm tra TCP:** bỏ sót UDP hoặc protocol khác.
- **Bỏ qua IPv6:** listener vẫn có thể reachable qua IPv6.
- **Nhầm containerPort với public exposure:** metadata không phải network publish.
- **Bỏ qua load balancer/ingress:** route vẫn tồn tại sau khi host rule thay đổi.
- **Xóa rule rộng:** làm gián đoạn service khác dùng chung rule.
- **Không kiểm tra health check:** service bị đánh dấu unhealthy hoặc bị loại khỏi pool.
- **Coi private network là an toàn:** workload nội bộ bị compromise vẫn có thể truy cập.
- **Không xác định owner:** không biết ai có thể xác nhận dependency.
- **Không chuẩn bị rollback:** gây outage khó khôi phục.
- **Không cập nhật source of truth:** controller hoặc IaC tái tạo port đã xóa.
- **Không phát hiện listener mới:** bề mặt mạng tăng trở lại sau deploy.

## 24. Tự kiểm tra

1. Port, socket, listener và exposure khác nhau như thế nào?
2. Vì sao listener trên 0.0.0.0 hoặc :: cần được review kỹ?
3. Host port, container port, Service port và ingress route khác nhau ra sao?
4. Những consumer nào có thể bị bỏ sót khi xác định port unused?
5. Vì sao cửa sổ quan sát cần bao phủ batch, backup và DR?
6. Khi nào nên restrict exposure và khi nào nên disable service?
7. Vì sao firewall deny không chứng minh listener đã bị loại bỏ?
8. Cần kiểm tra IPv4, IPv6, TCP và UDP như thế nào?
9. Kubernetes NodePort, LoadBalancer, hostPort và sidecar tạo ra đường publish nào?
10. Làm thế nào xác minh sau thay đổi mà không gây outage?
11. Khi nào cần rollback và ghi exception?
12. Làm thế nào phát hiện port mới xuất hiện ngoài baseline?

Khi trả lời được các câu hỏi này, bạn có thể inventory listener theo process và network path, xác minh consumer, phân biệt port thực sự không dùng với port ít hoạt động, loại bỏ service và exposure theo change plan, rồi chứng minh chức năng hợp lệ vẫn chạy. Một port chỉ nên được giữ khi có owner, purpose và phạm vi truy cập rõ ràng; một port đã nghỉ cần được dọn ở cả listener lẫn các lớp publish liên quan.
