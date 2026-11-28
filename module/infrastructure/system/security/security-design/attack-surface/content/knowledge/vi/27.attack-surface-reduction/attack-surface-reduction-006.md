# Restrict network exposure

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Attack surface reduction**. Bài học hướng dẫn cách giảm số lượng hệ thống, cổng, giao thức và đường mạng có thể được truy cập từ bên ngoài hoặc từ các vùng không cần thiết. Mỗi dịch vụ có thể truy cập qua mạng là một điểm vào tiềm năng. Giới hạn exposure giúp giảm khả năng bị dò quét, khai thác, di chuyển ngang và truy cập trái phép vào tài sản quan trọng.

## 1. Network exposure là gì?

**Network exposure** là mức độ một tài sản hoặc dịch vụ có thể được tiếp cận qua mạng, xét theo nguồn kết nối, địa chỉ, cổng, giao thức, tuyến đường và chính sách truy cập. Một dịch vụ có thể phơi bày công khai ra Internet, chỉ mở trong mạng nội bộ, chỉ cho một subnet hoặc workload cụ thể, hoặc chỉ truy cập qua kênh quản trị được kiểm soát.

Exposure không chỉ được xác định bởi việc máy chủ có địa chỉ public hay private. Một dịch vụ dùng địa chỉ private vẫn có thể bị truy cập từ nhiều workload nội bộ nếu routing và firewall quá rộng. Một endpoint công khai có thể được bảo vệ bởi gateway và xác thực, nhưng vẫn cần đánh giá xem nó có thực sự phải công khai hay không.

Các điểm thường tạo network exposure gồm:

- Listener TCP/UDP, cổng quản trị, giao diện debug và dịch vụ mặc định.
- Public IP, load balancer, NAT, port forwarding và route ra Internet.
- API gateway, reverse proxy, ingress controller và endpoint webhook.
- Security group, firewall rule, network ACL và Kubernetes NetworkPolicy.
- SSH, RDP, database console, orchestration dashboard và control plane.
- Egress từ workload đến Internet, dịch vụ cloud hoặc mạng của đối tác.
- IPv4, IPv6, DNS record, domain phụ và endpoint tạm thời.

Mục tiêu là chỉ để lộ các dịch vụ và đường kết nối cần thiết cho nghiệp vụ, với nguồn truy cập và quyền hạn rõ ràng.

## 2. Vì sao cần hạn chế exposure?

Kẻ tấn công thường bắt đầu bằng cách tìm địa chỉ, cổng, dịch vụ và phiên bản có thể truy cập. Một dịch vụ không cần công khai nhưng vẫn mở có thể cung cấp thông tin, cho phép thử mật khẩu, khai thác lỗ hổng hoặc làm điểm pivot sang mạng nội bộ.

| Exposure không cần thiết | Rủi ro |
|---|---|
| SSH/RDP mở cho toàn Internet | Dò mật khẩu, khai thác dịch vụ quản trị hoặc lạm dụng credential bị lộ |
| Database listener mở rộng | Truy cập trực tiếp dữ liệu hoặc thử khai thác engine database |
| Admin dashboard công khai | Chiếm tài khoản quản trị và thay đổi cấu hình hệ thống |
| Port debug hoặc metrics công khai | Lộ stack trace, biến môi trường, topology hoặc thông tin vận hành |
| East-west traffic quá rộng | Workload bị xâm nhập có thể di chuyển ngang đến service khác |
| Egress không giới hạn | Mã độc hoặc service bị xâm nhập có thể kết nối C2 và gửi dữ liệu ra ngoài |
| IPv6 không có policy tương đương IPv4 | Bỏ qua firewall hoặc rule chỉ áp dụng cho IPv4 |
| DNS và endpoint cũ chưa thu hồi | Tài nguyên không còn chủ sở hữu vẫn có thể bị truy cập hoặc chiếm dụng |

Giảm exposure không thay thế xác thực, phân quyền, vá lỗi hay giám sát. Đây là lớp giảm số đường vào và giới hạn khả năng tiếp cận khi một thành phần bị xâm nhập.

## 3. Kiểm kê tài sản và điểm nghe mạng

Trước khi thay đổi firewall, cần biết dịch vụ nào đang nghe, ai sở hữu và luồng nào cần thiết. Kết hợp inventory cloud, cấu hình load balancer, DNS, firewall, service discovery, Kubernetes, host agent và kết quả quét được phép để xác định exposure thực tế.

Với mỗi endpoint hoặc listener, ghi lại:

| Trường | Nội dung |
|---|---|
| Asset / service | Tên tài sản và dịch vụ sở hữu listener |
| Address and family | Public/private IP, hostname, IPv4/IPv6 |
| Protocol and port | TCP, UDP, HTTP(S), SSH hoặc giao thức khác |
| Exposure zone | Internet, partner, corporate, application, data hoặc management |
| Allowed sources | CIDR, security group, identity hoặc workload được phép kết nối |
| Destination | Service, process, pod, host hoặc database nhận kết nối |
| Business purpose | Lý do cần mở và người chịu trách nhiệm |
| Authentication | Cơ chế xác thực ở lớp mạng và ứng dụng |
| Owner and review date | Chủ sở hữu và ngày rà soát gần nhất |
| Evidence | Rule, route, listener, DNS record và kết quả xác minh |

Đặc biệt kiểm tra tài sản tạm thời như preview environment, test server, container service, load balancer cũ và public IP còn gắn với tài nguyên không hoạt động. Những tài sản này thường bị bỏ sót khi quy trình tạo và hủy không cập nhật inventory.

## 4. Thiết kế các vùng mạng và luồng được phép

Chia mạng theo chức năng và mức độ nhạy cảm của tài sản. Một mô hình tham khảo gồm vùng Internet/edge, vùng ứng dụng, vùng dữ liệu và vùng quản trị. Chỉ mở các luồng cần thiết giữa các vùng.

```mermaid
flowchart TB
    I[Internet] -->|HTTPS 443| E[Edge / WAF / Load balancer]
    E -->|Chỉ API cần thiết| A[Application subnet]
    A -->|DB port từ app identity| D[(Database subnet)]
    M[Admin via ZTNA / VPN / Bastion] -->|Quản trị có xác thực| G[Management plane]
    G -->|Port và nguồn giới hạn| A
    G -->|Quyền quản trị được phê duyệt| D
```

Trong mô hình này, Internet không kết nối trực tiếp đến database. Chỉ edge nhận HTTPS công khai; ứng dụng chỉ nhận lưu lượng từ edge hoặc service được phê duyệt; database chỉ nhận kết nối từ workload cần truy cập. Kênh quản trị đi qua một đường riêng có xác thực mạnh, audit và quyền giới hạn.

Đối với mỗi luồng, xác định nguồn, đích, giao thức, cổng, danh tính workload, mục đích và chủ sở hữu. Tránh tạo rule kiểu `any-to-any` hoặc mở toàn bộ subnet khi chỉ một service cần kết nối. Dùng nhóm bảo mật hoặc danh tính workload làm nguồn khi nền tảng hỗ trợ, vì địa chỉ IP có thể thay đổi theo autoscaling.

## 5. Hạn chế ingress từ Internet

### Chỉ công khai endpoint cần thiết

Đặt dịch vụ công khai phía sau load balancer, reverse proxy, WAF hoặc API gateway phù hợp. Chỉ publish hostname và port cần thiết. Các giao diện quản trị, debug, metrics và database nên ở mạng riêng hoặc truy cập qua kênh quản trị được kiểm soát.

Không gắn public IP cho workload nếu không có yêu cầu rõ ràng. Dùng private subnet và route có kiểm soát cho backend. Khi cần endpoint công khai, xác định loại request được phép, giới hạn kích thước, timeout, rate limit và yêu cầu xác thực ở lớp ứng dụng.

### Default deny và allowlist nguồn

Chính sách firewall nên mặc định từ chối lưu lượng không được khai báo. Chỉ cho phép nguồn và cổng cần thiết. Với truy cập quản trị, ưu tiên ZTNA, VPN hoặc bastion có xác thực đa yếu tố, ghi audit và quyền theo người dùng. Nếu dùng allowlist IP, quản lý dải địa chỉ có chủ sở hữu và thời hạn rà soát; không dùng dải tạm thời không kiểm soát.

### Đóng listener và dịch vụ mặc định

Tắt dịch vụ không sử dụng, gỡ cổng debug, giới hạn binding vào loopback hoặc interface cần thiết, và bảo đảm container không publish cổng ngoài ý muốn. Kiểm tra cả process đang nghe và rule mạng: đóng firewall mà vẫn giữ dịch vụ thừa có thể gây rủi ro khi rule thay đổi sau này.

## 6. Giới hạn lưu lượng nội bộ và east-west

Mạng nội bộ không đồng nghĩa mọi workload đều đáng tin. Nếu một web server bị xâm nhập, kẻ tấn công có thể thử kết nối đến database, cache, message broker, metadata endpoint hoặc control plane. Phân đoạn east-west giúp giảm khả năng di chuyển ngang.

Các biện pháp gồm:

- Chia subnet, security group hoặc network segment theo vai trò và mức độ nhạy cảm.
- Dùng Kubernetes NetworkPolicy để giới hạn pod-to-pod traffic theo namespace, label và port khi CNI hỗ trợ.
- Chỉ cho phép service account hoặc workload identity đã xác minh gọi service cần thiết.
- Giới hạn cổng quản trị và giao thức điều khiển giữa các vùng.
- Tách môi trường dev, test, staging và production; không cho phép kết nối chéo mặc định.
- Hạn chế quyền truy cập metadata service và control plane từ workload không cần thiết.

Network policy là một lớp kiểm soát. Service vẫn cần xác thực peer, phân quyền theo tài nguyên và bảo vệ dữ liệu ở tầng ứng dụng. Không dựa duy nhất vào địa chỉ IP để chứng minh danh tính.

## 7. Kiểm soát egress và outbound

Egress là lưu lượng từ hệ thống đi ra ngoài. Nếu không giới hạn, một workload bị xâm nhập có thể tải payload, kết nối máy chủ điều khiển, gửi dữ liệu nhạy cảm hoặc gọi API không được phép.

Thiết kế egress theo mục đích:

- Chỉ cho phép workload truy cập các dịch vụ và hostname cần thiết.
- Dùng egress gateway, proxy hoặc firewall tập trung để áp dụng policy và ghi log.
- Giới hạn DNS resolver, theo dõi truy vấn bất thường và ngăn truy cập DNS server tùy ý khi phù hợp.
- Chặn kết nối đến địa chỉ loopback, link-local, metadata endpoint và mạng nội bộ không được phép.
- Tách quyền giữa tải dependency, gửi telemetry, gọi API đối tác và truy cập Internet thông thường.
- Giám sát lưu lượng outbound bất thường về đích, cổng, thời lượng, kích thước hoặc tần suất.

Nếu ứng dụng tải URL do người dùng cung cấp, cần kiểm soát SSRF tại lớp ứng dụng và mạng. Allowlist hostname phải kết hợp kiểm tra IP sau DNS resolution, xử lý redirect an toàn, giới hạn scheme/port, timeout và chặn địa chỉ nội bộ. Egress policy giúp giảm tác động nếu kiểm tra ứng dụng bị bỏ sót.

## 8. Bảo vệ IPv4, IPv6, DNS và dịch vụ cloud

Không giả định rule IPv4 tự động áp dụng cho IPv6. Kiểm kê cả hai address family, route table, security group, network ACL, host firewall và listener. Nếu không sử dụng IPv6, tắt hoặc kiểm soát theo chính sách nền tảng; nếu sử dụng, áp dụng rule tương đương và kiểm thử độc lập.

Rà soát DNS record công khai và nội bộ: A, AAAA, CNAME, wildcard, record cũ và subdomain trỏ đến tài nguyên đã bị xóa. Khi gỡ dịch vụ, thu hồi record, certificate, listener và public IP liên quan. Tránh để hostname còn trỏ đến một dịch vụ không còn được quản lý.

Trong cloud, kiểm tra đồng thời:

- Public IP và cấu hình public access của load balancer, VM, container service và database.
- Security group, firewall rule, network ACL, route table, NAT gateway và peering.
- Private endpoint, service endpoint và quyền truy cập giữa cloud account/project.
- Kubernetes ingress, service type, node port, host network và policy của CNI.
- Metadata service, control plane, console quản trị và endpoint tự động cấp phát.

Một cấu hình có thể được mở lại bởi autoscaling, deployment manifest hoặc Infrastructure as Code. Vì vậy, cần sửa ở nguồn cấu hình quản lý thay vì chỉ thay đổi thủ công trên một instance.

## 9. Quản trị truy cập từ xa và control plane

Truy cập quản trị có thể dẫn đến thay đổi firewall, route, secret, workload hoặc dữ liệu. Không nên để SSH, RDP, database console, hypervisor dashboard hay Kubernetes API công khai nếu không có nhu cầu và kiểm soát đặc biệt.

Thiết kế kênh quản trị nên có:

- ZTNA, VPN hoặc bastion được phê duyệt làm điểm truy cập tập trung.
- MFA và danh tính cá nhân; tránh tài khoản dùng chung.
- Quyền tạm thời hoặc just-in-time access cho thao tác nhạy cảm.
- Ghi nhận phiên, lệnh hoặc audit event theo chính sách.
- Giới hạn nguồn, đích và cổng; tách kênh quản trị khỏi lưu lượng ứng dụng.
- Quy trình thu hồi quyền khi người dùng hoặc nhà thầu kết thúc nhiệm vụ.

Control plane cần được bảo vệ như tài sản có giá trị cao. Chỉ cho phép pipeline và operator được phê duyệt truy cập API quản trị; bảo vệ credential, certificate và endpoint điều khiển bằng policy riêng.

## 10. Ví dụ: giảm exposure của một ứng dụng web

Giả sử ứng dụng có frontend, API, worker, database và dashboard quản trị. Ban đầu VM, database và dashboard đều có public IP. Nhiều port mở cho toàn Internet để thuận tiện vận hành.

Thiết kế lại theo các bước:

1. Chỉ giữ public load balancer ở edge với HTTPS 443.
2. Đưa API, worker và database vào private subnet; bỏ public IP khỏi các workload này.
3. Chỉ cho load balancer kết nối đến API trên port ứng dụng đã định nghĩa.
4. Chỉ cho API và worker cần thiết kết nối database trên port database; worker không cần truy cập Internet trực tiếp.
5. Chuyển dashboard quản trị vào management network và yêu cầu ZTNA/VPN cùng MFA.
6. Thiết lập egress gateway để API chỉ gọi các dịch vụ ngoài đã phê duyệt; worker chỉ truy cập queue và storage cần thiết.
7. Cập nhật IaC, route, DNS và security policy; sau đó kiểm tra lại public exposure từ bên ngoài và luồng nội bộ từ từng vùng.

Ví dụ policy ở mức khái niệm:

```text
INGRESS:
  internet -> edge-load-balancer : TCP/443 ALLOW
  edge-load-balancer -> api      : TCP/8443 ALLOW
  admin-ztna -> management       : approved ports ALLOW
  any -> database                : DENY

EAST_WEST:
  api -> database                : TCP/5432 ALLOW
  worker -> database             : TCP/5432 ALLOW (only required tables/role)
  api -> queue                   : broker port ALLOW
  worker -> queue                : broker port ALLOW
  other workload -> database    : DENY

EGRESS:
  api -> approved-provider       : TCP/443 ALLOW
  worker -> internet             : DENY
  any -> metadata endpoint       : DENY unless explicitly required
  other outbound                 : DENY by default
```

Đây là ví dụ minh họa, không phải cấu hình có thể áp dụng trực tiếp. Port, nguồn, đích và nhu cầu egress phải được xác nhận với kiến trúc thực tế. Nếu worker cần tải artifact hoặc gọi dịch vụ ngoài, cấp một luồng riêng có giới hạn thay vì mở Internet tổng thể.

## 11. Triển khai thay đổi và tránh gián đoạn

Thay đổi network policy có thể làm gián đoạn dịch vụ hợp lệ. Trước khi áp dụng, thu thập baseline lưu lượng, xác định phụ thuộc, owner và luồng nghiệp vụ. Thử policy ở chế độ quan sát hoặc môi trường staging nếu nền tảng hỗ trợ. Áp dụng theo từng nhóm workload, theo dõi lỗi kết nối và chuẩn bị rollback có kiểm soát.

Không giữ rule tạm thời vô thời hạn. Mỗi exception cần có lý do, owner, nguồn/đích/cổng cụ thể, biện pháp bù và ngày hết hạn. Khi dịch vụ thay đổi, xóa rule không còn cần thiết và cập nhật sơ đồ luồng.

Đưa cấu hình vào Infrastructure as Code và review thay đổi như code. Dùng policy-as-code để phát hiện rule `0.0.0.0/0` hoặc `::/0` không được phê duyệt, public database, port quản trị công khai và egress không giới hạn. Cảnh báo drift khi cấu hình thực tế khác với trạng thái mong muốn.

## 12. Kiểm thử và giám sát network exposure

Kiểm thử từ nhiều góc nhìn: Internet, mạng văn phòng, subnet ứng dụng, subnet dữ liệu và management network. Một số tình huống cần xác minh:

1. Quét có phạm vi các địa chỉ và hostname được phép để xác nhận chỉ listener công khai đã phê duyệt xuất hiện.
2. Thử truy cập database, cache, broker và dashboard từ Internet; kết nối phải bị chặn.
3. Thử truy cập east-west từ workload không có quan hệ; network policy và authorization phải từ chối.
4. Kiểm tra SSH/RDP và control plane chỉ truy cập qua kênh quản trị được duyệt.
5. Xác minh IPv4 và IPv6 có policy tương đương; không có listener hoặc route bị bỏ sót.
6. Kiểm tra DNS record, public IP, load balancer và endpoint cũ sau khi gỡ dịch vụ.
7. Kiểm tra egress đến hostname, port và IP không được phép; xác nhận DNS và proxy policy được áp dụng.
8. Mô phỏng workload bị xâm nhập trong môi trường thử nghiệm và đánh giá khả năng kết nối sang hệ thống khác.
9. Thay đổi IaC hoặc deployment manifest theo hướng mở cổng ngoài policy; pipeline phải cảnh báo hoặc chặn.
10. Kiểm tra exception hết hạn và phát hiện cấu hình drift.

Giám sát các chỉ số như số listener công khai, số rule mở rộng, số public IP chưa có owner, số kết nối bị từ chối, egress bất thường, thay đổi security group và thời gian xử lý exception. Kết hợp flow log, firewall log, DNS log, cloud audit và inventory để xác định nguồn, đích, port, principal và thời điểm.

## 13. Checklist hạn chế network exposure

- [ ] Có inventory listener, hostname, IP, protocol, port và owner.
- [ ] Chỉ dịch vụ có mục đích rõ ràng mới được công khai.
- [ ] Database, cache, broker, dashboard và control plane nằm trong vùng phù hợp.
- [ ] Ingress dùng default deny và allowlist nguồn/đích/cổng cần thiết.
- [ ] East-west traffic được phân đoạn theo workload và mức độ nhạy cảm.
- [ ] Egress được giới hạn theo nhu cầu; có kiểm soát SSRF và metadata endpoint.
- [ ] IPv4, IPv6, DNS, route và public IP được kiểm kê đồng bộ.
- [ ] Truy cập quản trị dùng kênh riêng, MFA, audit và quyền giới hạn.
- [ ] Cấu hình firewall và network policy được quản lý bằng IaC/policy-as-code.
- [ ] Exception có owner, lý do, thời hạn và biện pháp bù.
- [ ] Kiểm thử từ bên ngoài và giữa các vùng xác nhận policy thực tế.
- [ ] Có giám sát thay đổi, drift, listener mới và lưu lượng bất thường.

## Kết luận

Giảm network exposure bằng cách biết chính xác dịch vụ nào đang nghe, ai cần truy cập và luồng nào phục vụ nghiệp vụ. Công khai tối thiểu, mặc định từ chối, phân đoạn lưu lượng nội bộ, giới hạn egress và bảo vệ kênh quản trị giúp thu hẹp đường vào và giảm khả năng di chuyển ngang. Kiểm thử từ nhiều vùng cùng quản lý cấu hình bằng IaC giúp duy trì trạng thái này khi hệ thống thay đổi.
