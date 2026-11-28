# Reduce protocol surface (giảm bề mặt giao thức)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích bề mặt giao thức và mối liên hệ giữa giao thức, cổng, endpoint, dịch vụ và ranh giới tin cậy.
- Kiểm kê giao thức đang được sử dụng trên mạng, ứng dụng, cloud, thiết bị, hệ thống quản trị và luồng dịch vụ.
- Xác định giao thức, phiên bản, phương thức, cipher suite và tính năng không còn cần thiết hoặc không đáp ứng yêu cầu bảo mật.
- Giảm điểm vào bằng cách tắt dịch vụ dư thừa, thu hẹp phạm vi truy cập và chuẩn hóa cấu hình an toàn.
- Kiểm soát negotiation, downgrade, xác thực, mã hóa và phân đoạn mạng.
- Lập kế hoạch thay đổi, kiểm thử tương thích, giám sát và ngăn giao thức yếu quay trở lại.

## 1. Bề mặt giao thức là gì?

Giao thức (protocol) quy định cách các thành phần thiết lập kết nối, trao đổi thông điệp, xác thực, thương lượng tham số và kết thúc phiên. Bề mặt giao thức của một hệ thống gồm các giao thức, phiên bản, phương thức, cổng, endpoint, listener và tính năng giao tiếp mà hệ thống chấp nhận.

Ví dụ về bề mặt giao thức:

- HTTP/HTTPS và các phiên bản HTTP được web server hoặc API gateway hỗ trợ.
- TLS và các phiên bản, cipher suite, extension hoặc cơ chế xác thực được thương lượng.
- SSH, RDP, WinRM và giao thức quản trị máy chủ.
- DNS, DHCP, NTP, SNMP và các dịch vụ hạ tầng.
- SMB, NFS, FTP/SFTP và giao thức truyền tệp.
- PostgreSQL, MySQL, Redis, MongoDB và giao thức truy cập dữ liệu.
- AMQP, MQTT, Kafka protocol, gRPC và giao thức messaging hoặc RPC.
- Kubernetes API, container runtime API, service mesh và giao thức điều khiển.

Mỗi giao thức được bật có thể tạo thêm cách để một chủ thể kết nối, gửi dữ liệu hoặc tương tác với thành phần. Một dịch vụ có thể mở nhiều cổng, hỗ trợ nhiều phiên bản giao thức và nhiều tính năng hơn nhu cầu thực tế. Các lựa chọn dư thừa làm tăng số đường xử lý phải bảo vệ, số cấu hình cần duy trì và khả năng tồn tại của giao thức yếu.

**Reduce protocol surface** là quá trình xác định giao thức thực sự cần thiết, loại bỏ hoặc tắt những phần không cần, thu hẹp nơi được phép sử dụng và áp dụng cấu hình an toàn cho phần còn lại. Mục tiêu là giảm số điểm vào và khả năng bị lạm dụng, đồng thời giữ các luồng nghiệp vụ được phê duyệt hoạt động ổn định.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, giảm bề mặt giao thức cần gắn với kiểm kê tài sản, điểm vào, luồng dữ liệu, ranh giới tin cậy và attack path. Một cổng đang mở chỉ là dấu hiệu ban đầu; cần xác định dịch vụ phía sau, chủ thể được phép kết nối, dữ liệu trao đổi và quyền mà giao thức cung cấp.

## 2. Phân biệt giao thức, cổng và dịch vụ

Ba khái niệm này liên quan nhưng không đồng nhất:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Giao thức | Quy tắc trao đổi thông điệp và trạng thái phiên. | HTTPS, SSH, DNS, PostgreSQL protocol. |
| Cổng | Điểm định danh logic để hệ điều hành hoặc thiết bị mạng phân phối lưu lượng tới ứng dụng. | TCP 443, TCP 22, UDP 53. |
| Dịch vụ/listener | Tiến trình hoặc thành phần nhận và xử lý kết nối. | Web server, SSH daemon, DNS resolver, database listener. |
| Endpoint | Địa chỉ hoặc giao diện cụ thể mà client sử dụng. | `https://api.example.test/v1/orders`, socket nội bộ hoặc broker endpoint. |
| Phiên bản/tính năng | Biến thể hoặc khả năng mà hai đầu có thể thương lượng. | TLS 1.2/1.3, HTTP methods, SSH algorithms. |

Một cổng có thể được dùng bởi nhiều dịch vụ ở các địa chỉ hoặc thời điểm khác nhau; một dịch vụ có thể lắng nghe trên nhiều interface và cổng. Tắt một cổng trên firewall không nhất thiết tắt listener. Ngược lại, dừng listener không đảm bảo rule mạng đã được thu hẹp. Cần kiểm tra cả lớp host, network và ứng dụng.

Một endpoint HTTP cũng không chỉ là một cổng. Nó có thể cung cấp nhiều path, method, content type, phiên bản API và cơ chế xác thực. Giảm bề mặt giao thức bao gồm cả việc loại bỏ endpoint, method hoặc tính năng không cần thiết ở lớp ứng dụng.

## 3. Vì sao cần giảm bề mặt giao thức?

Giao thức và dịch vụ dư thừa làm tăng rủi ro theo nhiều cách:

- **Tăng khả năng tiếp cận:** mỗi listener hoặc endpoint có thể trở thành điểm vào từ một vùng mạng mới.
- **Tăng độ phức tạp:** nhiều phiên bản và tính năng khiến cấu hình, kiểm thử và vá lỗi khó đồng nhất.
- **Giữ lại cơ chế lỗi thời:** giao thức cũ có thể thiếu xác thực mạnh, mã hóa phù hợp hoặc bảo vệ chống downgrade.
- **Mở rộng khả năng dò quét:** dịch vụ không cần thiết tiết lộ banner, phiên bản, hệ điều hành hoặc cấu trúc mạng.
- **Tạo đường pivot:** dịch vụ quản trị hoặc dữ liệu có thể cho phép truy cập tài sản khác khi bị chiếm.
- **Tăng nguy cơ cấu hình lệch:** các listener phụ, endpoint debug hoặc protocol fallback có thể bị bỏ sót khi cập nhật.
- **Làm phức tạp giám sát:** nhiều giao thức và đường đi làm tăng lượng log, cảnh báo và ngoại lệ phải quản lý.

Không phải mọi giao thức cũ đều có thể tắt ngay. Một hệ thống có thể cần tương thích với thiết bị cũ hoặc đối tác. Khi đó, cần xác định rõ chủ thể, mục đích, thời hạn, phạm vi mạng và biện pháp bù trừ. Ngoại lệ phải có người chịu trách nhiệm và ngày xem xét lại.

## 4. Kiểm kê bề mặt giao thức

Không thể giảm thứ mà đội ngũ chưa biết đang tồn tại. Bắt đầu bằng việc lập danh mục từ nhiều nguồn:

1. **Inventory tài sản:** máy chủ, VM, container, pod, thiết bị mạng, load balancer, database, broker, SaaS và endpoint cloud.
2. **Cấu hình khai báo:** firewall, security group, network ACL, Kubernetes Service/Ingress, service mesh, reverse proxy, web server và IaC.
3. **Quan sát thực tế:** listener trên host, network flow, scan trong phạm vi được phép, DNS record, load balancer target và telemetry ứng dụng.
4. **Nguồn vận hành:** service catalog, CMDB, owner, sơ đồ mạng, runbook, hợp đồng tích hợp và yêu cầu từ nhà cung cấp.
5. **Kiểm tra luồng:** client nào kết nối tới dịch vụ nào, qua vùng mạng nào, dùng giao thức/phiên bản nào và trao đổi loại dữ liệu gì.

### Mẫu danh mục giao thức

| Trường | Nội dung cần ghi |
|---|---|
| Asset/service | Tên, ID, môi trường, owner và mức quan trọng. |
| Listener/endpoint | IP, hostname, interface, port, path hoặc socket. |
| Protocol/version | Giao thức, phiên bản và tính năng đang được bật. |
| Transport | TCP, UDP, QUIC, Unix socket hoặc cơ chế tương ứng. |
| Source/consumer | Chủ thể hoặc vùng mạng được phép kết nối. |
| Destination | Dịch vụ, API, data store hoặc control plane nhận kết nối. |
| Authentication | Cơ chế nhận diện client/server và cách quản lý credential. |
| Protection | TLS, mTLS, ký thông điệp, encryption hoặc cơ chế bảo vệ khác. |
| Data/function | Loại dữ liệu và hành động có thể thực hiện. |
| Business need | Lý do giao thức phải tồn tại và hệ thống phụ thuộc. |
| Exposure | Public, partner, internal, management hoặc loopback. |
| Decision | Giữ, giới hạn, nâng cấp, thay thế hoặc tắt. |
| Evidence | Cấu hình, flow log, kết quả kiểm tra và thời điểm quan sát. |

### Kết hợp cấu hình và lưu lượng thực tế

Firewall rule cho biết lưu lượng được phép đi qua; flow log cho biết lưu lượng đã quan sát. Hai nguồn trả lời hai câu hỏi khác nhau. Một rule mở nhưng không có traffic vẫn có thể là điểm vào tiềm năng. Không thấy traffic trong một khoảng thời gian ngắn không chứng minh dịch vụ không còn phụ thuộc.

Trước khi tắt giao thức, hãy kiểm tra chu kỳ nghiệp vụ, tác vụ định kỳ, backup, failover, DR, tích hợp đối tác và truy cập quản trị khẩn cấp. Dùng dữ liệu quan sát đủ dài để bao phủ các chu kỳ quan trọng và xác nhận với owner.

## 5. Quy trình giảm bề mặt giao thức

Thực hiện theo một chu trình có thể lặp lại:

1. **Khám phá:** thu thập listener, endpoint, protocol version, rule mạng và luồng kết nối.
2. **Gán chủ sở hữu:** xác định owner kỹ thuật và owner nghiệp vụ của từng giao thức.
3. **Xác minh nhu cầu:** tìm consumer, dữ liệu, hành động và hợp đồng phụ thuộc.
4. **Đánh giá rủi ro:** xét exposure, phiên bản, xác thực, mã hóa, quyền và khả năng tạo attack path.
5. **Chọn quyết định:** giữ, thu hẹp, nâng cấp, thay thế hoặc tắt.
6. **Thiết kế thay đổi:** cập nhật cấu hình host, firewall, proxy, ứng dụng, cloud và tài liệu.
7. **Thử nghiệm:** kiểm tra tương thích, chức năng, failover, giám sát và khả năng rollback.
8. **Triển khai theo giai đoạn:** bắt đầu ở môi trường thử nghiệm hoặc nhóm nhỏ, theo dõi lỗi và mở rộng khi đạt tiêu chí.
9. **Xác minh sau thay đổi:** kiểm tra listener, scan trong phạm vi, flow log và negative test từ nguồn không được phép.
10. **Duy trì:** đưa quyết định vào baseline, IaC, change review và phát hiện drift.

```mermaid
flowchart TD
    A[Kiểm kê listener và endpoint] --> B[Đối chiếu luồng và owner]
    B --> C{Có nhu cầu nghiệp vụ?}
    C -- Không --> D[Tắt dịch vụ hoặc endpoint]
    C -- Có --> E{Phiên bản và cấu hình đáp ứng yêu cầu?}
    E -- Không --> F[Nâng cấp hoặc thay thế]
    E -- Có --> G[Giữ với phạm vi tối thiểu]
    D --> H[Kiểm thử và xác minh]
    F --> H
    G --> H
    H --> I[Baseline, monitoring và review định kỳ]
```

## 6. Loại bỏ giao thức và dịch vụ không cần thiết

Ưu tiên loại bỏ các thành phần không có owner hoặc không chứng minh được nhu cầu:

- Tắt listener, daemon, module và service không dùng.
- Gỡ sample service, test endpoint, debug listener và giao diện quản trị không cần thiết.
- Đóng port trên host firewall và network firewall sau khi xác minh dependency.
- Bỏ giao thức truyền tệp hoặc quản trị cũ khi đã có phương án thay thế được phê duyệt.
- Hạn chế bind address vào interface cần thiết; tránh lắng nghe trên mọi interface nếu không cần.
- Gỡ route, ingress, load balancer listener và DNS record không còn sử dụng.
- Xóa protocol fallback hoặc compatibility mode đã hết thời hạn.
- Không cài thêm dịch vụ chỉ để thuận tiện vận hành nếu có thể dùng kênh quản trị được kiểm soát.

Ví dụ: nếu một máy chủ ứng dụng không cần nhận kết nối SMB, hãy xác minh không có share, backup agent hoặc quy trình vận hành phụ thuộc. Sau đó tắt dịch vụ liên quan, thu hẹp firewall, kiểm tra listener và xác minh các tác vụ còn hoạt động. Chỉ chặn TCP port ở firewall mà vẫn để dịch vụ chạy có thể giữ rủi ro cấu hình và tiêu thụ tài nguyên, đồng thời gây nhầm lẫn khi rà soát sau này.

### Quản lý dịch vụ quản trị

SSH, RDP, WinRM, console quản trị và API control plane thường có quyền cao. Cần:

- Chỉ cho phép từ bastion, VPN hoặc mạng quản trị được kiểm soát.
- Dùng danh tính cá nhân, MFA hoặc cơ chế xác thực mạnh phù hợp.
- Tắt đăng nhập không cần thiết, tài khoản dùng chung và phương thức xác thực yếu.
- Giới hạn nhóm được phép quản trị, ghi audit và giám sát phiên.
- Dùng truy cập just-in-time khi phù hợp; thu hồi quyền sau khi hoàn thành.
- Tách kênh quản trị khỏi traffic ứng dụng và người dùng.

## 7. Loại bỏ phiên bản và tính năng giao thức yếu

Một dịch vụ có thể cần giữ giao thức nhưng không cần giữ tất cả phiên bản hoặc tính năng cũ. Rà soát:

- Phiên bản đã hết hỗ trợ hoặc có điểm yếu đã biết.
- Cipher suite, thuật toán trao đổi khóa, chữ ký hoặc hash yếu.
- Anonymous/guest mode và cơ chế xác thực legacy.
- Compression hoặc extension không cần thiết có thể tạo rủi ro bổ sung.
- Downgrade negotiation và fallback không được kiểm soát.
- HTTP method, content type hoặc API version không còn sử dụng.
- Tính năng quản trị, debug hoặc discovery không cần cho production.

Không chọn cấu hình chỉ dựa trên một nhãn “mới nhất”. Cần xem tiêu chuẩn hiện hành, khả năng của client, thư viện, thiết bị và yêu cầu của giao thức. Xác minh cấu hình trên server lẫn client, vì một phía vẫn có thể thương lượng về phiên bản yếu nếu phía còn lại cho phép.

### TLS và bảo vệ kênh truyền

- Ưu tiên phiên bản TLS còn được hỗ trợ theo baseline tổ chức và nền tảng.
- Tắt SSL và TLS phiên bản đã lỗi thời theo chính sách hiện hành.
- Loại bỏ cipher suite yếu và cấu hình không an toàn; dùng thư viện crypto được duy trì.
- Xác minh chứng thư, hostname, chain và thời hạn ở phía client.
- Quản lý vòng đời chứng thư, private key và quy trình rotation.
- Dùng mTLS khi cần xác thực workload hoặc đối tác ở cả hai đầu; giới hạn trust store và danh tính được chấp nhận.
- Không bỏ qua xác minh chứng thư trong môi trường production để sửa lỗi kết nối.
- Theo dõi handshake failure, protocol version và thay đổi cấu hình.

TLS bảo vệ kênh truyền theo cấu hình và danh tính đã xác minh; nó không thay thế phân quyền ở API hoặc bảo vệ dữ liệu sau khi đã giải mã.

## 8. Giảm bề mặt giao thức theo từng lớp

### 8.1 HTTP, HTTPS và API

- Chỉ công bố hostname, listener và path cần thiết.
- Chuyển hướng hoặc loại bỏ HTTP không mã hóa theo kế hoạch phù hợp; bảo đảm không tạo vòng lặp redirect hoặc phá vỡ callback hợp lệ.
- Chỉ bật HTTP methods cần thiết cho từng route; từ chối method không được hỗ trợ.
- Loại bỏ endpoint cũ, debug, health detail hoặc administrative API khỏi public ingress.
- Dùng API gateway hoặc reverse proxy để giới hạn path, method, content type, body size và rate.
- CORS chỉ cho origin cần thiết; CORS không thay thế xác thực hoặc phân quyền.
- Định nghĩa phiên bản API và thời hạn sunset; không giữ vô thời hạn endpoint legacy.
- Bảo vệ forwarded headers và chỉ tin proxy đã được xác định.

### 8.2 SSH, RDP và WinRM

- Giới hạn nguồn truy cập bằng network policy hoặc firewall.
- Tắt protocol version và authentication method lỗi thời theo baseline.
- Dùng khóa hoặc cơ chế xác thực mạnh, quản lý vòng đời credential và MFA khi nền tảng hỗ trợ.
- Hạn chế port forwarding, clipboard, drive redirection hoặc tính năng chia sẻ không cần thiết theo nhu cầu vận hành.
- Ghi audit, giới hạn session và theo dõi truy cập bất thường.
- Không phơi bày giao diện quản trị trực tiếp ra Internet nếu có kênh quản trị riêng an toàn hơn.

### 8.3 DNS, NTP và SNMP

- Chỉ cho phép resolver và authoritative DNS nhận truy vấn theo vai trò; tắt recursion công khai nếu không cung cấp dịch vụ resolver công cộng.
- Giới hạn zone transfer cho secondary server được phép và bảo vệ thay đổi record.
- Dùng nguồn NTP được phê duyệt; bảo vệ cấu hình và giám sát sai lệch thời gian.
- Ưu tiên SNMPv3 với xác thực và privacy phù hợp; tắt SNMP phiên bản yếu nếu thiết bị hỗ trợ phương án thay thế.
- Giới hạn management subnet, community hoặc credential; không để thiết bị mạng lộ management interface ra mạng người dùng.

### 8.4 SMB, NFS và giao thức truyền tệp

- Tắt phiên bản SMB lỗi thời và guest access theo baseline.
- Giới hạn share, export, client subnet và quyền file.
- Không dùng FTP không mã hóa để truyền dữ liệu nhạy cảm; chọn phương án được phê duyệt như SFTP hoặc cơ chế truyền tệp bảo vệ tương đương.
- Giới hạn tài khoản dịch vụ và quyền đọc/ghi theo thư mục.
- Kiểm tra signing, encryption và xác thực theo khả năng của phiên bản giao thức và hệ thống.
- Tách mạng lưu trữ khỏi mạng người dùng và mạng truy cập Internet.

### 8.5 Database, cache và message broker

- Bind listener vào interface nội bộ cần thiết; giới hạn nguồn kết nối.
- Bật xác thực và TLS phù hợp; tắt anonymous hoặc unauthenticated access.
- Dùng role riêng cho ứng dụng, migration, backup và vận hành.
- Chỉ bật extension, command, admin API hoặc protocol feature cần thiết.
- Giới hạn topic, queue, database và namespace theo principal.
- Bảo vệ control port, JMX, metrics endpoint và management console.
- Tắt giao thức hoặc endpoint cũ sau khi consumer đã chuyển đổi.

### 8.6 Container, Kubernetes và service mesh

- Chỉ công bố Service, Ingress, Gateway và port cần thiết.
- Tránh `hostNetwork` hoặc `hostPort` nếu không có nhu cầu rõ ràng.
- Giới hạn Kubernetes API và dashboard quản trị vào mạng/identity quản trị.
- Dùng NetworkPolicy hoặc cơ chế tương đương để giới hạn east-west traffic.
- Giới hạn port và protocol trong service mesh; tránh mở admin interface của sidecar.
- Dùng mTLS giữa workload khi cần xác thực service identity, nhưng vẫn kiểm tra authorization theo service và resource.
- Theo dõi port mới xuất hiện trong manifest hoặc image.

## 9. Phân đoạn mạng và ranh giới tin cậy

Giảm giao thức hiệu quả cần kiểm soát ai có thể dùng giao thức đó. Một dịch vụ nội bộ vẫn có thể bị truy cập từ workload đã bị xâm nhập nếu mạng quá phẳng.

Hãy phân đoạn theo vai trò và mức tin cậy:

- Public ingress chỉ tới gateway hoặc dịch vụ được thiết kế để tiếp nhận Internet.
- Application tier chỉ giao tiếp với data tier qua protocol và port cần thiết.
- Management plane có vùng truy cập riêng và danh tính quản trị riêng.
- Backup, monitoring và logging chỉ nhận kết nối từ principal hoặc agent được phê duyệt.
- Workload khác tenant hoặc namespace bị giới hạn east-west traffic.
- Egress chỉ tới dependency, API và endpoint ngoài cần thiết; theo dõi DNS và outbound connection bất thường.

```mermaid
flowchart TB
    I[Internet] --> P[Public ingress / API gateway]
    P --> A[Application zone]
    A --> D[Data zone]
    M[Management network] --> S[Admin services]
    A --> O[Approved external services]
    A -.->|Không được phép| M
    I -.->|Không được phép| D
```

Sơ đồ chỉ minh họa nguyên tắc. Trong triển khai thực tế, cần kiểm tra cả route, firewall, security group, network policy, proxy, identity và listener. Một rule mạng rộng có thể làm mất hiệu quả của việc tắt một endpoint ở lớp ứng dụng nếu dịch vụ khác cùng port hoặc cùng host vẫn có thể tiếp cận.

## 10. Protocol downgrade và negotiation

Nhiều giao thức thương lượng phiên bản, cipher, compression hoặc tính năng giữa client và server. Nếu cho phép fallback yếu, kẻ tấn công có thể cố làm hai bên chọn phương án kém an toàn hơn.

Các nguyên tắc:

1. Định nghĩa tập phiên bản và thuật toán được phép theo baseline.
2. Tắt fallback về phiên bản hoặc cơ chế đã bị loại bỏ.
3. Dùng cơ chế downgrade protection có trong giao thức và thư viện khi có.
4. Không cho client tự bỏ qua lỗi xác minh chứng thư hoặc lỗi xác thực để tiếp tục kết nối.
5. Kiểm tra negotiation ở cả client và server; kiểm tra reverse proxy hoặc load balancer có làm thay đổi chính sách không.
6. Ghi nhận handshake failure và lựa chọn phiên bản để phát hiện client hoặc server bất thường.
7. Kiểm thử tương thích với các client hợp lệ trước khi loại bỏ phiên bản cũ.

Nếu cần duy trì client cũ, cô lập luồng đó bằng endpoint hoặc gateway riêng, giới hạn nguồn, danh tính, dữ liệu và thời hạn. Tránh hạ cấu hình toàn hệ thống để hỗ trợ một client chưa được nâng cấp.

## 11. Ví dụ thực tế: giảm bề mặt giao thức của một API

Một dịch vụ API đang lắng nghe HTTP trên cổng công khai, HTTPS trên cổng khác, có endpoint debug, hỗ trợ nhiều HTTP methods và giữ API version cũ cho một client đã ngừng sử dụng.

Quy trình xử lý:

1. Dùng inventory và flow log xác định client, path, method và thời điểm sử dụng từng endpoint.
2. Xác nhận owner nghiệp vụ của API cũ và thời gian cuối cùng có request hợp lệ.
3. Chuyển client còn hoạt động sang HTTPS và phiên bản API được hỗ trợ.
4. Giới hạn HTTP methods theo route; từ chối method không cần thiết.
5. Gỡ debug endpoint khỏi production deployment và kiểm tra không còn listener phụ.
6. Đưa API version cũ vào giai đoạn sunset, gửi thông báo tới consumer và theo dõi lỗi tương thích.
7. Sau thời hạn, tắt route cũ, cập nhật gateway policy và xóa cấu hình khỏi IaC.
8. Kiểm tra từ Internet, mạng nội bộ và danh tính consumer; xác nhận chỉ endpoint được phép còn truy cập.

```mermaid
flowchart TD
    A[Inventory endpoint, method, client] --> B[Phân loại nhu cầu và owner]
    B --> C[Chuyển client sang HTTPS/API version mới]
    C --> D[Giới hạn method và path]
    D --> E[Sunset endpoint legacy và debug]
    E --> F[Deploy cấu hình mới]
    F --> G[Negative test và theo dõi lỗi]
    G --> H[Loại bỏ rule, route và listener dư thừa]
```

Không nên xóa route chỉ vì không thấy traffic trong một ngày. Xác minh các tác vụ định kỳ, batch, đối tác, DR và consumer ít hoạt động trước khi tắt. Giữ rollback plan trong giai đoạn chuyển đổi và đặt điều kiện rõ ràng để kết thúc ngoại lệ.

## 12. Ví dụ thực tế: thu hẹp giao thức quản trị

Một cụm máy chủ chỉ cần SSH từ bastion nhưng hiện port quản trị được phép từ toàn bộ dải mạng nội bộ. Một số máy còn bật RDP dù không có nhóm vận hành Windows sử dụng.

- Xác định host, owner, hệ điều hành, tài khoản quản trị và lịch truy cập thực tế.
- Kiểm tra automation, backup, monitoring và hỗ trợ khẩn cấp có phụ thuộc vào RDP hoặc nguồn mạng rộng không.
- Tắt RDP trên nhóm máy không cần; với máy cần RDP, giới hạn nguồn và yêu cầu xác thực mạnh.
- Thu hẹp SSH ingress về bastion hoặc management subnet; dùng identity cá nhân và audit.
- Tắt phương thức xác thực SSH yếu theo baseline, quản lý khóa và rotation.
- Thử truy cập hợp lệ từ bastion và thử truy cập bị từ chối từ mạng người dùng/Internet.
- Kiểm tra listener tại host, firewall rule và log sau thay đổi.

Việc thu hẹp nguồn truy cập làm giảm khả năng tiếp cận nhưng không thay thế bảo vệ danh tính. Bastion cũng cần được gia cố, giám sát và cấp quyền tối thiểu.

## 13. Quản lý tương thích và thay đổi

Tắt giao thức có thể làm hỏng tích hợp, thiết bị cũ, tác vụ nền hoặc quy trình khôi phục. Quản lý thay đổi cần bao gồm:

- Danh sách consumer và owner đã xác nhận.
- Phiên bản client/server và khả năng tương thích.
- Thời gian thử nghiệm và cửa sổ triển khai.
- Tiêu chí thành công: traffic hợp lệ hoạt động, traffic không hợp lệ bị từ chối, lỗi handshake trong ngưỡng.
- Kế hoạch thông báo và sunset cho đối tác hoặc người dùng.
- Rollback có giới hạn và người phê duyệt.
- Ngoại lệ có phạm vi mạng, danh tính, dữ liệu và ngày hết hạn.
- Cập nhật service catalog, sơ đồ luồng, baseline và IaC.

Không nên duy trì protocol yếu vô thời hạn vì một client không xác định. Hãy tìm owner, đo mức sử dụng, thông báo kế hoạch nâng cấp và đặt thời hạn rõ ràng. Nếu buộc phải giữ, cô lập client đó trong vùng riêng và tăng giám sát.

## 14. Kiểm thử và xác minh sau khi giảm

Kiểm thử phải xác nhận trạng thái mới ở cả lớp cấu hình lẫn hành vi thực tế:

| Kiểm tra | Câu hỏi | Bằng chứng mong đợi |
|---|---|---|
| Listener inventory | Dịch vụ hoặc cổng dư thừa còn lắng nghe không? | Kết quả kiểm tra host và service inventory. |
| Network reachability | Nguồn không được phép còn kết nối được không? | Kết quả kiểm tra từ vùng mạng được phê duyệt và flow log. |
| Protocol negotiation | Client có thể chọn phiên bản hoặc thuật toán đã cấm không? | Handshake test và cấu hình server/client. |
| Authentication | Kết nối không xác thực hoặc dùng credential yếu có được chấp nhận không? | Negative test và audit log. |
| Endpoint/method | Route hoặc method đã loại bỏ còn phản hồi không? | API test, gateway log và route configuration. |
| Business compatibility | Consumer hợp lệ có tiếp tục hoạt động? | Integration test, error rate và xác nhận owner. |
| Drift | Cấu hình có thể bị mở lại qua deploy hoặc thay đổi thủ công không? | IaC/policy check và alert khi drift. |

Chỉ scan từ một vị trí không đủ chứng minh mọi đường đã đóng. Kiểm tra từ các vùng đại diện như Internet, user network, application subnet và management network theo phạm vi được phê duyệt. Kết hợp scan với cấu hình listener và network policy.

## 15. Giám sát và duy trì bề mặt giao thức tối thiểu

Sau khi giảm, cần theo dõi những thay đổi làm giao thức quay trở lại hoặc mở rộng:

- Listener hoặc port mới xuất hiện trên host, container, pod hoặc cloud load balancer.
- Security group, firewall, ingress hoặc network policy được mở rộng.
- Endpoint, HTTP method, API version hoặc debug route mới được publish.
- TLS version, cipher suite, certificate hoặc trust store thay đổi.
- Dịch vụ quản trị bắt đầu nhận kết nối từ nguồn ngoài baseline.
- DNS record, service discovery hoặc public IP mới được tạo.
- Protocol negotiation lỗi tăng hoặc client liên tục yêu cầu fallback.
- Thay đổi IaC, image, package hoặc cấu hình service làm bật lại listener.

Log nên ghi thời điểm, tài sản, nguồn, đích, giao thức, phiên bản nếu quan sát được, principal, kết quả kết nối và policy liên quan. Tránh ghi dữ liệu payload hoặc bí mật không cần thiết. Định nghĩa ngưỡng cảnh báo dựa trên baseline và hành vi của dịch vụ.

Các chỉ số có thể theo dõi gồm số listener không có owner, số protocol/version ngoài baseline, số cổng public, số endpoint legacy còn traffic, số ngoại lệ sắp hết hạn và thời gian từ khi phát hiện drift đến khi xử lý.

## 16. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ đóng port trên firewall | Listener vẫn chạy và có thể bị lộ qua đường mạng khác. | Kiểm tra và tắt dịch vụ, đồng thời thu hẹp rule mạng. |
| Tắt giao thức mà không kiểm tra dependency | Có thể làm hỏng backup, monitoring, DR hoặc tích hợp đối tác. | Kiểm kê consumer, owner, chu kỳ và thử nghiệm trước khi tắt. |
| Chỉ kiểm tra từ Internet | Giao thức yếu vẫn có thể bị lạm dụng từ mạng nội bộ. | Kiểm tra nhiều trust zone và east-west traffic. |
| Giữ mọi phiên bản để tương thích | Client yếu có thể buộc server thương lượng cấu hình kém an toàn. | Sunset phiên bản, tách endpoint legacy và giới hạn ngoại lệ. |
| Dùng TLS nhưng bỏ qua xác minh chứng thư | Kênh được mã hóa nhưng client vẫn có thể tin nhầm server. | Bật hostname/chain validation và quản lý trust store. |
| Cho rằng giao thức nội bộ luôn an toàn | Workload nội bộ có thể bị xâm nhập hoặc giả mạo. | Xác thực workload, phân quyền và phân đoạn mạng. |
| Quên endpoint quản trị và metrics | Listener phụ có thể cung cấp thông tin hoặc quyền cao. | Kiểm kê cả management, health, metrics và debug interface. |
| Không đưa thay đổi vào IaC | Cấu hình yếu có thể quay lại ở lần deploy tiếp theo. | Cập nhật source of truth, baseline và drift detection. |

## 17. Checklist rà soát reduce protocol surface

- [ ] Đã kiểm kê giao thức, phiên bản, listener, port, endpoint và owner.
- [ ] Đã đối chiếu cấu hình khai báo với lưu lượng quan sát và dependency nghiệp vụ.
- [ ] Dịch vụ, listener, route, method và tính năng không cần thiết đã được loại bỏ.
- [ ] Giao thức quản trị chỉ truy cập từ mạng và danh tính được phê duyệt.
- [ ] Phiên bản, thuật toán và cơ chế xác thực yếu đã được loại bỏ theo baseline.
- [ ] TLS và chứng thư được xác minh ở cả client/server theo yêu cầu.
- [ ] Negotiation và downgrade fallback có chính sách rõ ràng.
- [ ] Ingress, egress và east-west traffic được giới hạn theo luồng cần thiết.
- [ ] API version và endpoint legacy có kế hoạch sunset và owner.
- [ ] Ngoại lệ tương thích có phạm vi, biện pháp bù trừ và thời hạn.
- [ ] Đã kiểm thử listener, reachability, handshake, authentication và business compatibility.
- [ ] Baseline/IaC và giám sát drift ngăn cấu hình yếu quay trở lại.

## 18. Tự kiểm tra

**Tình huống 1:** Một máy chủ không có traffic trên TCP 23 trong 30 ngày. Có thể tắt dịch vụ Telnet ngay không?

**Gợi ý trả lời:** Cần xác nhận owner, automation, thiết bị cũ, tác vụ định kỳ, DR và các chu kỳ ít xảy ra. Nếu không có nhu cầu hợp lệ, tắt listener, gỡ dịch vụ nếu phù hợp, thu hẹp firewall và xác minh sau thay đổi.

**Tình huống 2:** Một API chỉ sử dụng HTTPS nhưng client bỏ qua lỗi chứng thư. Kênh này đã được bảo vệ đúng chưa?

**Gợi ý trả lời:** Chưa. Mã hóa mà không xác minh danh tính server có thể khiến client thiết lập kênh với endpoint giả mạo. Cần kiểm tra hostname, certificate chain, trust store và xử lý lỗi xác minh theo hướng từ chối.

**Tình huống 3:** Một hệ thống phải giữ phiên bản giao thức cũ cho một đối tác. Cách giảm rủi ro phù hợp là gì?

**Gợi ý trả lời:** Tách endpoint hoặc gateway riêng, giới hạn nguồn và danh tính đối tác, chỉ cho phép dữ liệu/chức năng cần thiết, tăng giám sát và đặt thời hạn sunset. Không hạ cấu hình của toàn bộ hệ thống để hỗ trợ một client.

**Bài tập áp dụng:** Chọn một dịch vụ web, máy chủ quản trị hoặc cụm microservice. Lập danh mục ít nhất mười giao thức, listener, endpoint hoặc tính năng negotiation. Với mỗi mục, ghi owner, nguồn kết nối, dữ liệu, phiên bản, xác thực, lý do tồn tại và bằng chứng sử dụng. Chọn ba mục dư thừa hoặc yếu, lập kế hoạch loại bỏ/nâng cấp, thiết kế positive và negative test, sau đó xác định cảnh báo giúp phát hiện chúng quay trở lại.

## Kết luận

Giảm bề mặt giao thức bắt đầu bằng việc biết chính xác hệ thống đang lắng nghe và chấp nhận những gì. Khi loại bỏ dịch vụ dư thừa, thu hẹp nguồn truy cập, nâng cấp phiên bản, kiểm soát negotiation và phân đoạn luồng, tổ chức giảm số điểm vào và giới hạn các đường tấn công có thể đi qua. Mọi thay đổi cần dựa trên bằng chứng sử dụng, được kiểm thử với consumer hợp lệ và được duy trì bằng baseline, IaC cùng giám sát drift.
