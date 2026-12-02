# Điểm lắng nghe công khai (Public listener)

Public listener là dịch vụ mạng chấp nhận kết nối từ một vùng mạng không hoàn toàn tin cậy, thường là Internet hoặc mạng đối tác bên ngoài. Một listener có thể là cổng HTTPS của website, API gateway, VPN endpoint, mail gateway, DNS resolver có chủ đích công khai, dịch vụ SSH quản trị hoặc load balancer chuyển tiếp tới ứng dụng phía sau. Việc một cổng đang mở không tự động có nghĩa là có lỗ hổng, nhưng mỗi listener mở rộng số đường mà bên ngoài có thể gửi dữ liệu, kích hoạt xử lý và tương tác với hệ thống.

Bề mặt tấn công không chỉ là danh sách port. Nó bao gồm địa chỉ IP và interface đang bind, IPv4/IPv6, hostname và DNS record, giao thức, TLS termination, firewall và security group, load balancer, reverse proxy, WAF, backend target, xác thực, giới hạn tài nguyên và nhóm chịu trách nhiệm. Một dịch vụ có thể không trực tiếp bind ra Internet nhưng vẫn trở thành public thông qua NAT, ingress controller, tunnel hoặc cấu hình load balancer.

Mục tiêu của rà soát public listener là biết chính xác dịch vụ nào có thể được truy cập từ đâu, vì lý do nghiệp vụ nào, qua chuỗi thành phần nào và ai chịu trách nhiệm. Từ đó có thể loại bỏ listener không cần thiết, giới hạn nguồn truy cập, giảm quyền của dịch vụ, bảo vệ giao thức và phát hiện thay đổi ngoài dự kiến.

## 1. Public listener trong bề mặt tấn công mạng

Listener là tiến trình hoặc thành phần mạng chờ kết nối trên một địa chỉ và cổng cụ thể. Một listener có thể được tạo bởi ứng dụng, web server, database, agent quản trị, container, load balancer hoặc thiết bị mạng.

Ví dụ thường gặp:

- HTTPS trên TCP/443 cho website hoặc API.
- HTTP trên TCP/80 để redirect hoặc phục vụ nội dung được giới hạn.
- SSH trên TCP/22 cho quản trị máy chủ.
- VPN endpoint cho truy cập từ xa.
- SMTP gateway hoặc mail relay.
- DNS authoritative server.
- Endpoint của API gateway hoặc ingress controller.
- Dịch vụ quản trị của firewall, hypervisor hoặc thiết bị lưu trữ.
- UDP listener cho DNS, VPN, QUIC hoặc giao thức chuyên biệt.

Cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Listening socket | Socket mà tiến trình đang chờ kết nối |
| Bind address | Địa chỉ interface mà socket gắn vào |
| Port | Điểm nhận kết nối trong một giao thức vận chuyển |
| Public exposure | Khả năng truy cập từ vùng mạng bên ngoài theo đường mạng thực tế |
| Ingress rule | Quy tắc cho phép lưu lượng đi vào |
| Backend target | Dịch vụ nhận lưu lượng sau proxy hoặc load balancer |
| Service owner | Nhóm chịu trách nhiệm về mục đích và rủi ro của listener |

Một socket bind vào `127.0.0.1` thường chỉ nhận kết nối loopback trên host; bind vào `0.0.0.0` thường nhận trên mọi interface IPv4; bind vào `::` có hành vi phụ thuộc cấu hình IPv6 và hệ điều hành. Tuy nhiên, bind address không đủ để kết luận public exposure: cần xem routing, NAT, firewall, cloud rules và proxy.

## 2. Chuỗi phơi lộ từ Internet tới dịch vụ

Để xác định listener thực sự public, lần theo đường đi của kết nối từ nguồn bên ngoài tới tiến trình nhận request.

~~~mermaid
flowchart LR
    I[Internet client] --> D[Public DNS]
    D --> E[Edge firewall or DDoS protection]
    E --> L[Load balancer]
    L --> W[WAF / reverse proxy]
    W --> N[Ingress or NAT]
    N --> S[Application listener]
    S --> B[Backend service]
    B --> R[(Data store)]
~~~

Ở mỗi chặng cần xác minh:

- Địa chỉ và hostname mà client có thể phân giải.
- Địa chỉ đích và cổng được công bố.
- Giao thức vận chuyển và giao thức ứng dụng.
- Firewall, ACL, security group và route liên quan.
- Thành phần nào kết thúc TLS.
- Header hoặc identity nào được proxy chuyển tiếp.
- Backend có thể được truy cập trực tiếp ngoài proxy không.
- Health check, admin path và debug endpoint có bị public không.

Không chỉ kiểm tra sơ đồ thiết kế. Cấu hình runtime có thể khác tài liệu do thay đổi DNS, NAT, ingress, security group hoặc triển khai tạm thời.

## 3. Lập inventory public listener

Tạo danh mục thống nhất giữa tài sản, listener, hostname và owner. Inventory nên bao gồm cả listener IPv4 và IPv6, TCP và UDP, production và môi trường phi production.

Các nguồn cần đối chiếu:

- Cloud asset inventory và API của nhà cung cấp.
- Firewall, router, NAT gateway và load balancer configuration.
- DNS zone và certificate inventory.
- Kubernetes Service, Ingress, Gateway API và node port.
- Container port mapping và orchestrator configuration.
- Host network socket inventory và service manager.
- Reverse proxy, web server và API gateway config.
- VPN, bastion, remote access và management plane.
- External attack surface monitoring được phê duyệt.
- CMDB, service catalog và deployment manifest.

Trường thông tin tối thiểu:

| Trường | Nội dung |
|---|---|
| Listener ID | Mã định danh duy nhất |
| Asset / hostname | Máy chủ, IP, domain hoặc service |
| Bind address | Interface và địa chỉ đang lắng nghe |
| IP family | IPv4, IPv6 hoặc dual-stack |
| Transport | TCP, UDP hoặc giao thức khác |
| Port | Cổng lắng nghe |
| Application protocol | HTTP, HTTPS, SSH, DNS, SMTP, VPN... |
| Exposure source | Internet, partner, VPN, internal hoặc restricted |
| Entry component | Firewall, LB, proxy, ingress hoặc NAT |
| Backend target | Service và port đích |
| TLS | Nơi kết thúc TLS và phiên bản được hỗ trợ |
| Authentication | Cơ chế xác thực và policy |
| Owner | Nhóm kỹ thuật và owner nghiệp vụ |
| Business purpose | Lý do listener cần tồn tại |
| Environment | Production, staging, development |
| Review date | Ngày rà soát và bằng chứng |

Không lưu private key, credential hoặc secret vào inventory. Nếu một trường chưa xác minh, ghi rõ unknown và tạo công việc điều tra thay vì suy đoán.

## 4. Phát hiện listener và xác minh exposure

Phát hiện cần kết hợp cấu hình khai báo và trạng thái runtime. Cấu hình có thể cho biết ý định; trạng thái runtime cho biết socket thực sự đang mở; kiểm tra từ vùng mạng bên ngoài xác nhận đường truy cập.

Các góc nhìn:

1. **Host view:** tiến trình nào đang listen, trên địa chỉ và port nào?
2. **Platform view:** container, pod, VM hoặc service nào công bố port?
3. **Network view:** route, NAT, firewall và security group có cho phép kết nối không?
4. **Edge view:** DNS, CDN, load balancer và proxy có chuyển tiếp request không?
5. **External view:** từ điểm kiểm tra được phê duyệt, hostname hoặc IP nào thực sự có thể truy cập?

Ví dụ lệnh kiểm kê cục bộ có thể dùng công cụ quản trị hệ điều hành để liệt kê socket và process owner. Với kiểm tra từ bên ngoài, cần dùng phạm vi hostname/IP và tốc độ đã được chủ sở hữu phê duyệt. Tránh quét diện rộng hoặc gửi payload khai thác vào hệ thống không thuộc phạm vi.

Một port xuất hiện trong cấu hình chưa chắc reachable; ngược lại, một listener không có trong CMDB vẫn có thể được công bố qua NAT hoặc load balancer. So sánh hai chiều giúp phát hiện shadow service và exposure ngoài ý muốn.

## 5. Bind address và interface

Bind address xác định interface hoặc địa chỉ mà listener nhận kết nối. Cấu hình quá rộng có thể làm dịch vụ quản trị hoặc backend vô tình nhận kết nối trên interface public.

Các dạng thường gặp:

| Bind address | Ý nghĩa phổ biến | Cần xác minh |
|---|---|---|
| `127.0.0.1` | Loopback IPv4 | Proxy local hoặc port forwarding có công bố dịch vụ không |
| `::1` | Loopback IPv6 | Cấu hình dual-stack của host |
| `0.0.0.0` | Mọi interface IPv4 | Firewall và interface nào có route public |
| `::` | Wildcard IPv6 | Hệ điều hành có nhận cả IPv4-mapped connection không |
| Private IP cụ thể | Interface nội bộ | NAT hoặc routing có đưa traffic từ ngoài vào không |
| Public IP cụ thể | Interface public | Ingress policy, source restriction và owner |

Nguyên tắc:

- Bind vào loopback hoặc interface riêng khi dịch vụ chỉ cần được truy cập nội bộ trên host.
- Bind vào private interface khi chỉ workload hoặc mạng nội bộ cần kết nối.
- Chỉ bind public interface khi có nhu cầu công khai được phê duyệt.
- Không dùng wildcard mặc định cho dịch vụ quản trị.
- Xác minh hành vi IPv4/IPv6 của runtime và hệ điều hành.
- Kiểm tra port mapping trong container và host network.
- Đối chiếu bind address với firewall; không coi firewall là lý do để bind rộng không cần thiết.

Một service bind vào private address vẫn có thể public nếu NAT, tunnel hoặc reverse proxy chuyển tiếp traffic. Cần xem toàn bộ đường mạng.

## 6. IPv4, IPv6 và dual-stack

IPv6 có thể tạo đường truy cập khác IPv4. Một hệ thống được kiểm soát chặt trên IPv4 vẫn có thể public qua IPv6 nếu firewall, DNS hoặc listener IPv6 chưa được cấu hình tương đương.

Rà soát:

- Bản ghi DNS A và AAAA.
- Public IPv4 và IPv6 address trên interface.
- Listener bind vào wildcard IPv6.
- Security group và network ACL cho từng IP family.
- Firewall host và network firewall.
- Route table và prefix delegation.
- Load balancer dual-stack.
- VPN và management endpoint.
- Log có phân biệt địa chỉ nguồn IPv4 và IPv6.

Không giả định firewall IPv4 tự động áp dụng cho IPv6. Nếu tổ chức chưa hỗ trợ IPv6 cho dịch vụ, cần tắt hoặc chặn exposure IPv6 theo chính sách thay vì để một đường truy cập không được quản lý.

## 7. DNS và hostname công khai

DNS không trực tiếp mở socket nhưng công bố cách client tìm tới listener và có thể làm lộ tài sản hoặc tạo đường truy cập ngoài dự kiến.

Kiểm tra:

- A, AAAA, CNAME, ALIAS và record liên quan.
- Subdomain cũ hoặc không còn owner.
- Wildcard DNS.
- Hostname staging, test, admin và debug.
- Record trỏ tới IP hoặc load balancer đã ngừng sử dụng.
- DNS delegation và quyền cập nhật zone.
- Split-horizon DNS giữa nội bộ và Internet.
- Certificate SAN có hostname không còn cần thiết.
- Dangling CNAME có nguy cơ bị chiếm nếu dịch vụ đích bị gỡ.

Một hostname không được quảng bá vẫn có thể truy cập nếu DNS record còn tồn tại hoặc người dùng biết IP. Việc bỏ record cần phối hợp với certificate, load balancer, monitoring và consumer phụ thuộc.

## 8. Port, protocol và dịch vụ mặc định

Mỗi listener cần có mục đích rõ ràng và giao thức được hỗ trợ. Port number không chứng minh dịch vụ là gì; dịch vụ có thể chạy trên port không chuẩn hoặc nhiều giao thức có thể được tunnel qua cùng port.

Cần kiểm tra:

- Service/process thực tế sở hữu socket.
- Protocol và phiên bản được hỗ trợ.
- Port có cần public hay chỉ cần nội bộ.
- Giao thức plaintext có còn được bật không.
- Service banner có tiết lộ phiên bản hoặc thông tin không cần thiết.
- Default endpoint, sample app và test route có tồn tại không.
- Admin console hoặc metrics endpoint có bị công bố không.
- Dịch vụ có cơ chế rate limit và connection limit không.

Loại bỏ dịch vụ mặc định, demo, debug và listener không có owner. Nếu cần một protocol legacy, ghi nhận ngoại lệ, giới hạn nguồn, giám sát và kế hoạch thay thế.

## 9. Firewall, security group và network ACL

Firewall và cloud security group quyết định nguồn nào được phép kết nối tới listener. Quy tắc nên mô tả rõ source, destination, protocol, port, direction, owner và lý do nghiệp vụ.

Nguyên tắc:

- Deny mặc định và chỉ mở ingress cần thiết.
- Tránh source `0.0.0.0/0` hoặc `::/0` cho dịch vụ quản trị.
- Dùng CIDR, security group reference hoặc identity-aware access phù hợp.
- Giới hạn egress của listener và backend theo nhu cầu.
- Loại bỏ rule trùng, rule không owner và rule tạm đã hết hạn.
- Tách production khỏi staging và development.
- Rà soát cả host firewall lẫn network firewall.
- Đánh giá thứ tự rule, stateful/stateless behavior và implicit allow.
- Theo dõi thay đổi rule qua audit log và change management.

Không mở rộng CIDR chỉ để xử lý kết nối lỗi mà chưa xác định nguồn traffic. Dùng log flow và thông tin owner để tìm đúng dependency.

## 10. Public load balancer và reverse proxy

Load balancer và reverse proxy thường là public listener thực tế, trong khi backend chỉ nên nhận traffic từ proxy hoặc network identity được chỉ định.

Kiểm tra:

- Listener public có đúng hostname và protocol không?
- Backend target có bị truy cập trực tiếp từ Internet không?
- Proxy có xác thực và chuẩn hóa header không?
- `Host`, `Forwarded` và `X-Forwarded-*` có được tin cậy đúng nguồn không?
- Client IP được xác định từ trusted proxy chain ra sao?
- TLS kết thúc ở edge hay backend?
- Health check và admin endpoint có bị public không?
- Proxy có giới hạn body size, timeout, request rate và connection không?
- Có route mặc định hoặc virtual host không mong muốn không?
- Có thể truy cập backend bằng IP hoặc hostname thay thế không?

Chỉ tin header proxy từ proxy đã xác thực hoặc network path được giới hạn. Nếu backend nhận traffic trực tiếp, attacker có thể giả mạo header và bỏ qua kiểm soát ở edge.

## 11. NAT, port forwarding và tunnel

Một listener private có thể được công bố ra ngoài qua NAT, port forwarding, reverse tunnel hoặc gateway. Rà soát chỉ trên host sẽ không phát hiện hết.

Các cấu hình cần kiểm kê:

- Static NAT và dynamic NAT.
- Port forwarding trên router hoặc firewall.
- Public load balancer target mapping.
- Kubernetes NodePort, LoadBalancer và ingress.
- SSH tunnel hoặc reverse tunnel.
- VPN split tunnel và remote access gateway.
- Cloud private link hoặc public endpoint.
- Container port publishing.
- Developer tunnel và temporary preview environment.

Mỗi mapping cần có owner, đích, protocol, port, nguồn được phép và thời hạn. Tunnel tạm thời cần tự hết hạn hoặc có quy trình đóng rõ ràng. Không để công cụ phát triển tạo public endpoint không được inventory.

## 12. Cloud public exposure

Cloud resource có thể trở thành public qua nhiều lớp cấu hình: public IP, route table, security group, network ACL, load balancer, API gateway, managed service endpoint và resource policy.

Rà soát:

- Public IP gắn vào VM, network interface hoặc service.
- Security group ingress và egress.
- Network ACL và route table.
- Public load balancer và target group.
- Managed database hoặc cache có public endpoint.
- Object storage static website hoặc public endpoint.
- Kubernetes service type LoadBalancer hoặc NodePort.
- API gateway route và custom domain.
- Firewall policy và cloud network policy.
- IAM/resource policy cho phép truy cập từ Internet.

Không chỉ dựa vào tag hoặc tên resource. Xác minh effective exposure sau khi tổng hợp route, policy và các lớp network. Public endpoint của managed service có thể vẫn yêu cầu authentication; tuy vậy, exposure cần có owner và lý do rõ ràng.

## 13. Kubernetes và container listener

Trong Kubernetes, một ứng dụng có thể được công bố qua Service, Ingress, Gateway API, NodePort hoặc LoadBalancer. Container port declaration không tự nó chứng minh port public, nhưng cấu hình service và network có thể tạo đường truy cập.

Cần kiểm tra:

- Pod nào đang listen và bind vào interface nào?
- Service port và targetPort có đúng không?
- NodePort có mở trên mọi node interface không?
- LoadBalancer có public hay internal?
- Ingress/Gateway hostname và route có đúng không?
- NetworkPolicy có giới hạn nguồn và đích không?
- Admin, metrics và health endpoint có bị công bố không?
- Pod có thể truy cập nhau hoặc host network không cần thiết không?
- Service account và secret của listener có quyền tối thiểu không?
- Cluster management endpoint có giới hạn IP hoặc identity không?

Tách service public khỏi service nội bộ. Không dùng một Service public cho cả API người dùng và admin/metrics. Kiểm tra cả cấu hình khai báo lẫn trạng thái thực tế sau deploy.

## 14. Dịch vụ quản trị và control plane

Dịch vụ quản trị thường có quyền cao và không nên public trực tiếp nếu có phương án truy cập an toàn hơn.

Ví dụ:

- SSH, RDP và remote desktop gateway.
- Kubernetes API server.
- Hypervisor và storage management.
- Database administration console.
- Firewall, router và switch management.
- Cloud control panel và internal dashboard.
- Metrics, tracing, profiling và debug endpoint.

Biện pháp:

- Đặt sau VPN, bastion hoặc zero-trust access gateway.
- Yêu cầu MFA và danh tính cá nhân có thể truy vết.
- Dùng just-in-time access và quyền có thời hạn.
- Giới hạn source network hoặc device posture theo policy.
- Tách tài khoản quản trị khỏi tài khoản thường.
- Ghi audit cho phiên và hành động quản trị.
- Không chia sẻ credential quản trị.
- Tắt listener khi không cần hoặc chỉ bật theo thời gian được phê duyệt.

Không coi việc đổi port mặc định là biện pháp bảo vệ chính. Kiểm soát danh tính, nguồn truy cập, cập nhật và giám sát mới quyết định mức an toàn.

## 15. TLS và bảo vệ giao thức

Listener public cần sử dụng giao thức và cấu hình mật mã phù hợp với dữ liệu và client hỗ trợ.

Với HTTPS/TLS:

- Dùng phiên bản TLS còn được hỗ trợ theo tiêu chuẩn tổ chức.
- Tắt SSL và TLS phiên bản cũ không cần thiết.
- Dùng certificate hợp lệ, đúng hostname và có vòng đời quản lý.
- Bảo vệ private key bằng KMS/HSM hoặc secret management phù hợp.
- Theo dõi expiry, renewal và certificate transparency khi thích hợp.
- Chọn cipher suite và key exchange theo baseline hiện hành.
- Bật HSTS cho domain phù hợp sau khi xác minh toàn bộ subdomain và HTTPS readiness.
- Xác minh TLS giữa proxy và backend nếu dữ liệu hoặc trust boundary yêu cầu.
- Không chuyển hướng HTTP rồi coi HTTP listener không còn rủi ro.
- Tránh để health check hoặc alternate port làm lộ nội dung nhạy cảm.

Với giao thức không phải HTTP, dùng phiên bản bảo mật và cơ chế xác thực phù hợp. TLS termination tại load balancer không tự động bảo vệ đoạn network phía sau.

## 16. Xác thực và giới hạn truy cập tại listener

Public listener không nên dựa vào việc khó đoán URL hoặc port. Các chức năng cần bảo vệ phải xác thực và phân quyền rõ ràng.

Kiểm tra:

- Listener có cần public không?
- Có endpoint công khai nào không yêu cầu authentication theo thiết kế?
- Admin và user route có được tách không?
- API có xác minh token, audience, scope và quyền object không?
- Rate limit có theo principal, IP, route và resource không?
- Connection limit và timeout có phù hợp không?
- Có chống brute force và credential stuffing cho login endpoint không?
- Có giới hạn upload/body size và request header size không?
- Có bảo vệ trước slow connection và request flooding không?

WAF có thể phát hiện một số mẫu request và giảm tải, nhưng không thay thế authentication, authorization, secure coding hoặc network restriction. Cần xác định rõ chức năng nào được public và vì sao.

## 17. Segmentation và bảo vệ backend

Public listener là ranh giới đầu vào, không nên trở thành cầu nối tự do tới toàn bộ mạng nội bộ.

Nguyên tắc:

- Đặt edge tier, application tier và data tier trong vùng mạng phù hợp.
- Chỉ cho phép proxy kết nối tới backend port được chỉ định.
- Backend không nhận trực tiếp Internet traffic nếu không cần.
- Giới hạn egress của ứng dụng theo dependency.
- Tách management plane khỏi data plane.
- Dùng network policy hoặc security group theo workload.
- Hạn chế lateral movement giữa service.
- Xác thực service-to-service bằng workload identity hoặc mTLS khi phù hợp.
- Không dựa vào private subnet như bằng chứng duy nhất rằng service đáng tin.

Mô hình phân vùng cần phản ánh luồng thực tế. Một backend trong private subnet vẫn có thể bị truy cập bởi workload khác đã bị xâm nhập nếu east-west policy quá rộng.

## 18. Health check, metrics và debug endpoint

Các endpoint vận hành có thể tiết lộ phiên bản, dependency, trạng thái nội bộ, cấu hình hoặc dữ liệu nhạy cảm.

Phân biệt:

- Liveness: xác định process còn sống.
- Readiness: xác định instance có thể nhận traffic.
- Startup: xác định ứng dụng khởi động xong.
- Metrics: cung cấp số liệu vận hành.
- Debug/profiling: hỗ trợ phân tích sâu.

Cần giới hạn response ở mức tối thiểu. Health check public không nên trả stack trace, hostname nội bộ, connection string hoặc trạng thái dependency chi tiết. Metrics và profiling thường nên nằm trong mạng quản trị riêng và yêu cầu xác thực. Tắt debug route ở production nếu không có mục đích được phê duyệt.

## 19. Listener tạm thời và shadow service

Listener có thể được tạo trong quá trình thử nghiệm, migration, incident response hoặc triển khai nhanh. Nếu không có owner và thời hạn, listener tạm thời dễ trở thành public exposure tồn tại lâu dài.

Nguồn thường gặp:

- Development server và hot reload.
- Preview environment.
- Temporary file transfer service.
- Debug console hoặc profiling endpoint.
- Database tunnel.
- Port-forwarding từ container hoặc Kubernetes.
- Công cụ remote support.
- Service mới được tạo bởi deployment tự động.

Mỗi listener tạm thời cần:

- Ticket hoặc change record.
- Owner và mục đích.
- Source CIDR hoặc identity được phép.
- Thời gian hết hạn.
- Cách đóng listener và xác minh sau khi đóng.
- Cảnh báo nếu còn tồn tại quá hạn.

Dùng policy tự động phát hiện port public không có inventory entry. Không xóa ngay listener chưa rõ tác động; xác định owner và dependency rồi thực hiện quy trình đóng có kiểm soát.

## 20. Kiểm thử exposure có phạm vi

Kiểm thử cần xác minh cấu hình và khả năng truy cập từ các vùng mạng đã được phê duyệt. Mục tiêu là phát hiện listener ngoài dự kiến, không thực hiện khai thác hoặc gây tải.

### 20.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Public web listener | Kết nối tới hostname public đã đăng ký | Chỉ route và protocol được phê duyệt phản hồi |
| Admin port | Kiểm tra từ Internet test point | Bị chặn hoặc yêu cầu access gateway |
| Backend target | Thử kết nối trực tiếp theo phạm vi | Không bypass edge control |
| IPv6 | Kiểm tra AAAA và listener IPv6 | Policy tương đương IPv4 |
| Unused port | Đối chiếu inventory và runtime | Không có listener ngoài dự kiến |
| Staging service | Kiểm tra public exposure | Private hoặc giới hạn nguồn theo thiết kế |
| TLS | Kiểm tra certificate và protocol config | Hostname, expiry và baseline hợp lệ |
| Health/metrics | Kiểm tra nội dung và access control | Không lộ dữ liệu nội bộ |
| Firewall rule | Đối chiếu effective rule và owner | Chỉ mở nguồn/port cần thiết |
| Temporary tunnel | Kiểm tra expiry và cleanup | Không còn listener quá hạn |

### 20.2. Cách thực hiện an toàn

- Dùng danh sách hostname, IP, port và protocol được phê duyệt.
- Chọn điểm kiểm tra đại diện cho Internet, partner, VPN và internal zone nếu được phép.
- Ưu tiên đọc cấu hình và kiểm tra kết nối nhẹ.
- Giới hạn tốc độ và số lần thử.
- Không gửi payload khai thác hoặc fuzz giao thức trên production.
- Không thử xác thực bằng credential thật ngoài quy trình.
- Ghi request ID, timestamp, source point và kết quả.
- Dừng khi phát hiện dịch vụ hoặc dữ liệu ngoài phạm vi.

Quét chủ động cần có cửa sổ kiểm thử, owner, nguồn quét và giới hạn rõ ràng. Không quét dải IP không thuộc phạm vi chỉ vì chúng cùng ASN hoặc cùng cloud account.

## 21. Logging và giám sát public listener

Theo dõi thay đổi exposure quan trọng không kém việc kiểm kê ban đầu. Listener mới có thể được tạo bởi deployment, rule firewall, NAT mapping hoặc thay đổi DNS.

Sự kiện cần giám sát:

- Listener mới xuất hiện hoặc bind address thay đổi.
- Public IP hoặc DNS record được thêm.
- Security group, firewall hoặc ACL được mở rộng.
- Load balancer target hoặc ingress route thay đổi.
- Admin/metrics endpoint trở nên public.
- Certificate sắp hết hạn hoặc hostname thay đổi.
- Traffic tăng đột biến hoặc nguồn truy cập mới.
- Kết nối thất bại, scan-like pattern hoặc brute force.
- Backend nhận traffic trực tiếp ngoài proxy.
- Tunnel hoặc preview endpoint quá hạn.

Trường log nên gồm:

| Trường | Mục đích |
|---|---|
| Timestamp | Thời điểm |
| Listener / asset ID | Tài sản và listener liên quan |
| Source IP / zone | Nguồn truy cập |
| Destination IP / port | Đích và cổng |
| Protocol | TCP, UDP, HTTP, TLS... |
| Hostname / SNI | Tên dịch vụ nếu có |
| Action / result | Allow, deny, reset, timeout |
| Rule / policy ID | Quy tắc áp dụng |
| Principal | Identity nếu giao thức cung cấp |
| Request / flow ID | Tương quan log |

Không ghi payload hoặc credential nhạy cảm không cần thiết. Đồng bộ thời gian giữa firewall, load balancer, proxy và backend để hỗ trợ điều tra.

## 22. Ứng phó khi phát hiện public listener ngoài dự kiến

Khi phát hiện listener không có owner, không có mục đích hoặc mở rộng ngoài policy:

1. Xác định IP, hostname, port, protocol, process và vùng mạng.
2. Lần theo NAT, firewall, load balancer, ingress và backend target.
3. Xác định owner, consumer và tác động nghiệp vụ.
4. Đánh giá listener có đang nhận traffic hoặc xử lý dữ liệu nhạy cảm không.
5. Nếu có thể, giới hạn source hoặc tạm chặn exposure theo quy trình change/incident.
6. Giữ log và cấu hình liên quan để điều tra.
7. Kiểm tra authentication, TLS, phiên bản service và lỗ hổng đã biết.
8. Xác minh backend không có đường truy cập bypass.
9. Đóng listener hoặc thu hẹp rule khi owner xác nhận không cần.
10. Kiểm tra từ điểm mạng bên ngoài rằng exposure đã thay đổi như dự kiến.
11. Cập nhật inventory, diagram và owner.
12. Tạo cảnh báo hoặc policy ngăn listener tương tự xuất hiện lại.

Nếu listener bị khai thác hoặc có dấu hiệu xâm nhập, xử lý theo incident response: cô lập workload, bảo toàn bằng chứng, thu hồi credential có thể bị lộ và rà soát lateral movement.

## 23. Sai lầm thường gặp

**Chỉ nhìn danh sách port trên máy chủ.** NAT, load balancer và ingress có thể công bố listener khác. Lần theo toàn bộ đường mạng.

**Cho rằng bind private nghĩa là không public.** NAT hoặc proxy có thể chuyển tiếp traffic. Xác minh exposure từ ngoài.

**Chỉ kiểm tra IPv4.** IPv6 có thể còn mở dù IPv4 đã được chặn. Kiểm kê A/AAAA, interface và rule cho cả hai.

**Mở port quản trị cho mọi địa chỉ.** Điều này làm tăng đáng kể khả năng dò quét và tấn công credential. Dùng VPN, bastion hoặc identity-aware gateway.

**Tin WAF thay thế firewall và authorization.** WAF không giới hạn mọi đường mạng hoặc mọi quyền backend. Dùng nhiều lớp kiểm soát.

**Để backend public ngoài load balancer.** Attacker có thể bỏ qua TLS, WAF hoặc header policy ở edge. Chỉ cho phép proxy đã xác minh truy cập backend.

**Dùng wildcard bind theo mặc định.** Dịch vụ có thể lắng nghe trên interface không cần thiết. Bind cụ thể theo mục đích.

**Bỏ quên listener tạm thời.** Preview, debug và tunnel có thể tồn tại sau khi công việc kết thúc. Gắn expiry và kiểm tra cleanup.

**Không có owner cho firewall rule.** Rule cũ tích tụ và mở rộng exposure. Mỗi rule cần owner, lý do và ngày review.

**Chỉ rà soát lúc triển khai.** DNS, security group và route có thể thay đổi sau đó. Theo dõi drift liên tục.

## 24. Checklist rà soát public listener

- [ ] Đã có inventory listener theo asset, IP, hostname, protocol và port.
- [ ] Đã xác định bind address và interface thực tế.
- [ ] Đã kiểm tra cả IPv4 và IPv6.
- [ ] DNS A, AAAA, CNAME và wildcard record có owner.
- [ ] Mỗi listener public có business purpose và technical owner.
- [ ] Firewall, security group và network ACL theo least privilege.
- [ ] Không có admin, debug, metrics hoặc management endpoint public ngoài policy.
- [ ] NAT, port forwarding, tunnel và container mapping được kiểm kê.
- [ ] Load balancer và reverse proxy là đường vào được quản lý.
- [ ] Backend không thể bị truy cập trực tiếp để bypass edge control.
- [ ] TLS và certificate đáp ứng baseline.
- [ ] Authentication, authorization, rate limit và timeout phù hợp.
- [ ] Public listener không tạo đường truy cập rộng tới mạng nội bộ.
- [ ] Health check chỉ trả dữ liệu tối thiểu.
- [ ] Cloud, Kubernetes và managed service exposure được rà soát.
- [ ] Listener tạm thời có expiry và cleanup.
- [ ] Log flow và audit change được thu thập.
- [ ] Có kiểm tra exposure từ vùng mạng được phê duyệt.
- [ ] Có quy trình đóng listener và xác minh sau thay đổi.
- [ ] Thay đổi DNS, firewall, route hoặc deployment kích hoạt rà soát.

## 25. Đầu ra cần có

Một hoạt động rà soát public listener nên tạo ra:

1. **Listener inventory:** asset, bind address, IP family, port, protocol, hostname và owner.
2. **Exposure map:** đường đi từ Internet hoặc partner tới edge, proxy, ingress và backend.
3. **Network rule matrix:** source, destination, protocol, port, direction, rule owner và lý do.
4. **DNS and certificate map:** record, hostname, certificate, expiry và service dependency.
5. **Service purpose register:** business purpose, environment, data sensitivity và authentication.
6. **Management plane register:** SSH, RDP, admin, metrics, debug và control plane access.
7. **IPv4/IPv6 review:** listener, route, firewall và DNS cho từng IP family.
8. **Test evidence:** nguồn kiểm tra, hostname/IP trong scope, thời điểm và kết quả.
9. **Monitoring plan:** listener drift, firewall change, traffic anomaly và owner xử lý.
10. **Remediation backlog:** listener thừa, rule rộng, backend bypass, TLS gap và endpoint thiếu owner.
11. **Exception register:** listener legacy hoặc public bắt buộc, kiểm soát bù và ngày review.

Các đầu ra cần liên kết listener với tài sản, mục đích, đường truy cập và owner. Khi một dịch vụ mới được triển khai hoặc một firewall rule thay đổi, nhóm có thể xác định listener nào được công bố, từ vùng nào, qua thành phần nào và cần bằng chứng gì để xác nhận cấu hình đúng.

Public listener là cửa tiếp nhận kết nối vào hệ thống. Khi từng listener có mục đích rõ ràng, bind và network rule được giới hạn, backend được bảo vệ khỏi truy cập bypass, giao thức được cấu hình an toàn và thay đổi exposure được giám sát, tổ chức có thể giảm bề mặt dò quét, hạn chế đường xâm nhập và kiểm soát tốt hơn ranh giới mạng.

