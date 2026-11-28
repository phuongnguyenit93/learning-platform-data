# Protocol inventory

Protocol inventory (kiểm kê giao thức) là hoạt động xác định, ghi nhận và quản lý các giao thức được sử dụng để truyền thông tin giữa người dùng, ứng dụng, máy chủ, thiết bị mạng, workload cloud và dịch vụ bên ngoài. Inventory cần cho biết giao thức nào đang được sử dụng, ở đâu, bởi thành phần nào, qua cổng hoặc điểm cuối nào, với phiên bản và cấu hình bảo mật ra sao.

Trong quản trị attack surface, một cổng đang mở chỉ là dấu hiệu ban đầu. Muốn hiểu bề mặt tấn công, cần xác định dịch vụ phía sau đang nói chuyện bằng giao thức gì, giao thức có được phê duyệt hay không, dữ liệu nào đi qua và bên nào có thể khởi tạo kết nối. Ví dụ, cổng TCP 443 thường được dùng cho HTTPS nhưng cũng có thể phục vụ giao thức khác; chỉ dựa vào số cổng sẽ không đủ để kết luận dịch vụ hoặc mức bảo vệ.

Kiểm kê giao thức giúp phát hiện giao thức lỗi thời, truyền dữ liệu không mã hóa, dịch vụ quản trị bị phơi lộ, cấu hình TLS yếu, giao tiếp không được tài liệu hóa và những kết nối bất thường giữa các vùng tin cậy. Kết quả cần được liên kết với tài sản, chủ sở hữu, luồng dữ liệu và quy trình thay đổi để có thể ưu tiên gia cố.

## 1. Giao thức là gì và vì sao cần kiểm kê?

Giao thức là tập quy tắc quy định cách các hệ thống thiết lập kết nối, trao đổi thông điệp, xác thực, điều khiển luồng và kết thúc phiên giao tiếp. Một kết nối thực tế thường sử dụng nhiều lớp giao thức cùng nhau.

Ví dụ, khi trình duyệt truy cập một ứng dụng web, quá trình có thể bao gồm:

1. DNS phân giải tên miền thành địa chỉ đích.
2. IP định tuyến gói tin tới mạng đích.
3. TCP thiết lập kết nối vận chuyển, hoặc QUIC sử dụng UDP trong HTTP/3.
4. TLS bảo vệ kênh truyền và xác thực máy chủ.
5. HTTP trao đổi request và response ở tầng ứng dụng.

Mỗi lớp có đặc điểm và rủi ro riêng. DNS có thể tiết lộ tên dịch vụ; IP và routing xác định phạm vi kết nối; TCP hoặc UDP xác định cách vận chuyển; TLS quyết định khả năng bảo vệ dữ liệu trên đường truyền; HTTP quyết định cách ứng dụng xử lý request. Một inventory hữu ích phải mô tả đủ ngữ cảnh thay vì chỉ ghi một số cổng.

Kiểm kê giao thức hỗ trợ các mục tiêu:

- Nhận biết giao thức đang hoạt động trên từng tài sản và phân đoạn mạng.
- Xác định giao thức được phê duyệt, giao thức cần ngoại lệ và giao thức không được phép.
- Phát hiện phiên bản cũ, thuật toán yếu hoặc kết nối không mã hóa.
- Hiểu luồng giao tiếp giữa client, server, dịch vụ nội bộ và bên thứ ba.
- Xác định giao thức quản trị có thể tiếp cận từ vùng không phù hợp.
- Hỗ trợ phân đoạn mạng, firewall policy, hardening và kiểm thử có phạm vi.
- Cung cấp bằng chứng khi điều tra sự cố hoặc rà soát thay đổi.

## 2. Phạm vi của protocol inventory

Không nên giới hạn inventory ở các giao thức Internet phổ biến. Tùy kiến trúc, cần xem xét các nhóm sau:

| Nhóm | Ví dụ | Nội dung cần quan tâm |
|---|---|---|
| Địa chỉ và định tuyến | IPv4, IPv6, ICMP, routing protocol | Phạm vi địa chỉ, khả năng định tuyến, thông điệp điều khiển và ranh giới mạng |
| Phân giải tên và cấu hình mạng | DNS, DHCP, NTP | Nguồn trả lời, tính toàn vẹn, đồng bộ thời gian và khả năng giả mạo |
| Vận chuyển | TCP, UDP, SCTP, QUIC | Cách thiết lập kết nối, trạng thái, timeout và bề mặt dịch vụ |
| Web và API | HTTP, HTTPS, HTTP/2, HTTP/3, WebSocket, gRPC | Phiên bản, xác thực, mã hóa, route và dữ liệu trao đổi |
| Truyền tệp và chia sẻ | SFTP, FTPS, FTP, SMB, NFS | Mã hóa, quyền truy cập, phiên bản và phạm vi chia sẻ |
| Quản trị và giám sát | SSH, RDP, SNMP, WinRM, VNC | Ai được phép quản trị, nguồn truy cập, xác thực và audit |
| Cơ sở dữ liệu và message | PostgreSQL protocol, MySQL protocol, TDS, AMQP, MQTT, Kafka protocol | Client, broker hoặc database, mã hóa, xác thực và quyền |
| Email và cộng tác | SMTP, IMAP, POP3, SIP | Relay, xác thực, bảo vệ phiên và dữ liệu |
| Định danh và liên kết | LDAP, LDAPS, Kerberos, RADIUS, TACACS+ | Trust relationship, xác thực, phân quyền và bảo vệ credential |
| Bảo mật đường hầm | IPsec, WireGuard, OpenVPN, TLS VPN | Peer, thuật toán, route được quảng bá và phạm vi mạng được kết nối |
| Cluster và dịch vụ nội bộ | Kubernetes API, etcd, service mesh protocol | Phạm vi quản trị, danh tính workload và phân đoạn control plane |

Danh sách trên là điểm bắt đầu, không phải danh sách đầy đủ hoặc mặc định cho mọi môi trường. Inventory cần phản ánh những gì thực sự tồn tại trong kiến trúc. Một giao thức không xuất hiện trong danh sách mẫu vẫn cần được ghi nhận nếu hệ thống đang sử dụng nó.

### 2.1. Phân biệt giao thức, cổng và dịch vụ

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

- **Giao thức:** quy tắc trao đổi dữ liệu, ví dụ HTTP, SSH, DNS hoặc PostgreSQL wire protocol.
- **Cổng:** số định danh logic của điểm cuối ở tầng vận chuyển, ví dụ TCP 443 hoặc UDP 53.
- **Dịch vụ:** chương trình hoặc chức năng đang lắng nghe và xử lý kết nối, ví dụ API gateway, SSH daemon hoặc DNS resolver.

Một dịch vụ có thể dùng cổng không chuẩn; nhiều giao thức có thể đi qua cùng một cổng; một cổng có thể được tunnel hoặc proxy tới dịch vụ khác. Vì vậy, cần ghi cả giao thức được xác minh, transport, port, endpoint và dịch vụ sở hữu.

Không suy đoán giao thức chỉ từ số cổng. Banner, handshake, cấu hình dịch vụ, log và telemetry có thể cung cấp bằng chứng tốt hơn, nhưng từng nguồn vẫn có giới hạn. Khi chưa đủ bằng chứng, ghi trạng thái chưa xác định và tiếp tục xác minh trong phạm vi được phép.

## 3. Xác định giao thức đang được sử dụng

Một inventory chính xác kết hợp dữ liệu khai báo với quan sát thực tế. Các nguồn thường dùng:

- **Cấu hình tài sản:** cấu hình hệ điều hành, listener, firewall, load balancer, ingress, proxy và service mesh.
- **Infrastructure as Code:** security group, network ACL, route, gateway, listener và policy được khai báo.
- **Cloud control plane:** tài nguyên mạng, managed service, endpoint, private link và flow log.
- **CMDB và service catalog:** chủ sở hữu, môi trường, mục đích và phụ thuộc đã khai báo.
- **Cấu hình ứng dụng:** protocol binding, TLS setting, database connection, message broker và API gateway.
- **Log và telemetry:** network flow, DNS query, proxy log, firewall event, load balancer log và service mesh telemetry.
- **Quan sát mạng:** packet capture hoặc phân tích handshake trong phạm vi được phê duyệt.
- **Quét khám phá:** kiểm tra host, port và dịch vụ trong dải địa chỉ được cho phép, theo giới hạn tốc độ và tác động đã thống nhất.

Mỗi nguồn trả lời một câu hỏi khác nhau. IaC mô tả trạng thái mong muốn; flow log cho biết luồng kết nối đã được quan sát; packet capture có thể làm rõ giao thức thực tế nhưng chỉ phản ánh khoảng thời gian và vị trí thu thập; service catalog mô tả mục đích và owner nhưng có thể chưa cập nhật. Cần đối chiếu các nguồn để giảm điểm mù.

### 3.1. Kết hợp phát hiện chủ động và thụ động

Phát hiện thụ động quan sát log, flow, cấu hình và lưu lượng đang tồn tại mà không chủ động tạo thêm kết nối tới mục tiêu. Phương pháp này hữu ích trong môi trường production nhạy cảm và có thể phát hiện luồng chỉ xuất hiện theo thời điểm.

Phát hiện chủ động gửi truy vấn hoặc kiểm tra tới tài sản để xác định cổng và dịch vụ. Phương pháp này có thể phát hiện listener không tạo lưu lượng thường xuyên, nhưng cần phạm vi, thời gian, tốc độ và người phê duyệt rõ ràng. Một số thiết bị OT, thiết bị cũ hoặc dịch vụ nhạy cảm có thể bị ảnh hưởng bởi probe không phù hợp.

Kết quả chủ động và thụ động nên được gắn nhãn nguồn, thời điểm và mức độ tin cậy. Không nên xem việc không quan sát thấy traffic là bằng chứng chắc chắn rằng giao thức không còn được sử dụng.

## 4. Chuẩn hóa và lập hồ sơ giao thức

Các tên giao thức có thể được ghi theo nhiều cách khác nhau. Ví dụ, một nhóm ghi HTTPS, nhóm khác ghi HTTP over TLS, còn hệ thống giám sát chỉ ghi TLS. Trước khi so sánh, cần chuẩn hóa tên, lớp giao thức, transport và phiên bản.

Một bản ghi giao thức tối thiểu nên có:

| Trường | Mục đích |
|---|---|
| Asset ID | Liên kết tới tài sản sở hữu kết nối |
| Source và destination | Host, workload, subnet hoặc định danh dịch vụ ở hai đầu |
| Direction | Inbound, outbound hoặc east-west |
| Protocol stack | Giao thức ứng dụng, bảo mật, vận chuyển và mạng khi xác định được |
| Transport và port | TCP, UDP hoặc transport khác; cổng nguồn/đích nếu cần |
| Version | Phiên bản giao thức hoặc phiên bản TLS, SSH, SMB, SNMP |
| Endpoint | Hostname, listener, service hoặc interface |
| Purpose | Lý do nghiệp vụ hoặc kỹ thuật của luồng |
| Data classification | Loại dữ liệu được truyền |
| Authentication | Cơ chế xác thực peer hoặc client |
| Encryption | Có mã hóa hay không; phiên bản và cấu hình liên quan |
| Owner | Nhóm chịu trách nhiệm cho hai đầu hoặc luồng |
| Approval status | Approved, exception, prohibited hoặc unknown |
| Evidence | Nguồn cấu hình, log, flow record hoặc kết quả xác minh |
| Last observed | Thời điểm gần nhất quan sát được |
| Review date | Thời điểm cần rà soát tiếp theo |

Không phải mọi trường đều có thể biết ngay. Ghi nhận giá trị unknown hoặc chưa xác minh tốt hơn điền giả định. Với luồng quan trọng, nên ghi rõ cả chủ sở hữu nguồn và đích vì trách nhiệm có thể thuộc hai nhóm khác nhau.

### 4.1. Ví dụ bản ghi

~~~json
{
  "flow_id": "orders-to-db-prod",
  "source_asset": "orders-api-prod",
  "destination_asset": "orders-db-prod",
  "direction": "east-west",
  "application_protocol": "PostgreSQL",
  "security_protocol": "TLS",
  "transport": "TCP",
  "destination_port": 5432,
  "environment": "production",
  "purpose": "read-and-write-order-records",
  "data_classification": "confidential",
  "authentication": "database-service-identity",
  "encryption": "TLS with certificate validation",
  "approval_status": "approved",
  "owner": "team-orders",
  "evidence": ["cloud-flow-log", "database-config"],
  "last_observed": "2026-11-28T08:30:00Z"
}
~~~

Đây là bản ghi minh họa, không phải cấu hình kết nối để sao chép. Không đưa mật khẩu, token, private key hoặc payload dữ liệu thật vào inventory. Chỉ ghi loại credential và nơi quản lý thông tin xác thực.

## 5. Đánh giá mức độ phơi lộ và rủi ro giao thức

Một giao thức không tự động nguy hiểm chỉ vì nó phổ biến hoặc cũ. Rủi ro phụ thuộc vào phiên bản, cấu hình, cách triển khai, dữ liệu, danh tính, vị trí và khả năng tiếp cận. Cần đánh giá giao thức trong ngữ cảnh của tài sản và luồng giao tiếp.

Các chiều đánh giá chính:

- **Exposure:** giao thức được mở ra Internet, đối tác, mạng người dùng, mạng quản trị hay chỉ một nhóm workload cụ thể?
- **Phiên bản và trạng thái hỗ trợ:** phiên bản có còn được nhà cung cấp hỗ trợ và nhận cập nhật bảo mật không?
- **Mã hóa và tính toàn vẹn:** dữ liệu có được bảo vệ khi truyền không? Peer có được xác thực đúng không?
- **Xác thực:** có dùng credential mặc định, mật khẩu yếu, shared secret lâu năm hoặc cơ chế không an toàn không?
- **Phân quyền:** tài khoản hoặc peer có quyền vượt quá nhu cầu của luồng không?
- **Dữ liệu:** giao thức truyền thông tin công khai, dữ liệu nội bộ, dữ liệu nhạy cảm hay credential?
- **Khả năng lạm dụng:** có thể bị lợi dụng để dò quét, relay, spoof, brute force, amplification hoặc di chuyển ngang không?
- **Khả năng giám sát:** có log và telemetry đủ để nhận biết kết nối bất thường không?
- **Phụ thuộc:** có thiết bị, đối tác hoặc ứng dụng cũ buộc phải duy trì giao thức không?

Một số ví dụ cần được chú ý:

| Giao thức hoặc cấu hình | Rủi ro thường gặp | Hướng xử lý |
|---|---|---|
| Telnet, FTP không mã hóa | Credential và dữ liệu có thể bị đọc trên đường truyền | Thay bằng SSH hoặc phương thức truyền tệp có mã hóa |
| HTTP không được bảo vệ | Nội dung và thông tin xác thực có thể bị quan sát hoặc sửa đổi | Dùng HTTPS và cấu hình TLS phù hợp |
| SSL hoặc TLS phiên bản cũ | Thuật toán và cơ chế đã lỗi thời có thể làm suy yếu kênh truyền | Tắt phiên bản không còn được chấp nhận; dùng cấu hình TLS hiện hành |
| SSH phiên bản 1 hoặc cấu hình yếu | Cơ chế cũ, thuật toán yếu hoặc xác thực không phù hợp | Dùng SSH phiên bản 2, thuật toán được hỗ trợ và quản lý khóa |
| SNMPv1/v2c | Community string không cung cấp bảo vệ tương đương xác thực và mã hóa hiện đại | Ưu tiên SNMPv3 với xác thực và privacy phù hợp |
| SMBv1 | Giao thức cũ, có lịch sử nhiều điểm yếu và rủi ro lan truyền | Loại bỏ khi có thể; giới hạn mạnh nếu còn phụ thuộc |
| RDP hoặc VNC mở rộng | Điểm quản trị từ xa dễ bị dò quét hoặc tấn công credential | Giới hạn nguồn, dùng gateway/VPN hoặc cơ chế truy cập đặc quyền và MFA phù hợp |
| DNS không có kiểm soát | Có thể bị lạm dụng cho giả mạo, tunneling hoặc rò rỉ thông tin | Phân tách resolver, kiểm soát truy vấn, logging và xác thực nơi phù hợp |

Bảng trên là gợi ý rà soát, không phải kết luận rằng mọi triển khai của một giao thức đều có cùng mức rủi ro. Cần xác minh cấu hình thực tế và yêu cầu tương thích trước khi thay đổi.

## 6. Kiểm kê TLS và cấu hình bảo vệ kênh truyền

TLS thường bảo vệ HTTPS, API, kết nối database, message broker và nhiều kênh giao tiếp khác. Chỉ ghi giao thức là TLS chưa đủ. Inventory nên ghi nhận phiên bản được thương lượng, certificate, xác thực peer và chính sách mật mã ở mức cần thiết.

Các điểm nên kiểm tra:

- Phiên bản TLS được cho phép và phiên bản thực tế được thương lượng.
- Cipher suite và nhóm trao đổi khóa được chấp nhận.
- Certificate chain, hostname validation, thời hạn và cơ chế gia hạn.
- Mutual TLS có được yêu cầu cho luồng service-to-service hoặc đối tác không.
- Client có xác minh chứng chỉ máy chủ hay bỏ qua lỗi xác minh không.
- Có cơ chế chuyển hướng từ HTTP sang HTTPS và ngăn downgrade phù hợp không.
- TLS termination diễn ra ở CDN, load balancer, gateway hay backend; đoạn phía sau có được bảo vệ không.
- Certificate private key được lưu giữ, phân quyền và xoay vòng như thế nào.

TLS 1.2 và TLS 1.3 thường là các phiên bản hiện đại được triển khai, nhưng lựa chọn cụ thể cần theo baseline bảo mật và khả năng tương thích của tổ chức. Không nên bật phiên bản cũ trên diện rộng chỉ để giải quyết một client không được quản lý; cần xác định client, chủ sở hữu và kế hoạch nâng cấp.

Cần phân biệt mã hóa tại điểm kết thúc và mã hóa xuyên suốt. Nếu TLS kết thúc tại load balancer rồi traffic đi plaintext tới backend, dữ liệu vẫn có thể bị quan sát trong mạng nội bộ. Mạng nội bộ cũng cần được xem xét theo ranh giới tin cậy, nhất là khi có nhiều tenant hoặc workload khác nhau.

## 7. Phân loại trạng thái và quản lý ngoại lệ

Inventory nên phân biệt trạng thái phê duyệt với trạng thái quan sát. Một luồng có thể đang hoạt động nhưng chưa được phê duyệt; một giao thức được phê duyệt có thể chưa xuất hiện trong kỳ quan sát.

Có thể sử dụng các trạng thái:

- **Approved:** giao thức và luồng đã được xác nhận cho mục đích, tài sản và phạm vi cụ thể.
- **Approved with exception:** được phép tạm thời với điều kiện, owner, biện pháp bù đắp và ngày hết hạn.
- **Prohibited:** không được sử dụng theo baseline hoặc chính sách của tổ chức.
- **Unknown:** chưa xác định được mục đích, owner hoặc trạng thái phê duyệt.
- **Retired:** luồng hoặc giao thức đã được thu hồi và có bằng chứng xác minh.

Ngoại lệ cần nêu lý do, phạm vi, tài sản liên quan, dữ liệu, rủi ro chấp nhận, biện pháp giảm thiểu, người phê duyệt và ngày hết hạn. Ví dụ, một thiết bị cũ chỉ hỗ trợ giao thức quản trị chưa được mã hóa có thể cần một ngoại lệ ngắn hạn trong mạng cô lập, với ACL giới hạn, truy cập qua jump host và giám sát bổ sung. Ngoại lệ phải có kế hoạch thay thế, không trở thành trạng thái vĩnh viễn do không ai theo dõi.

Khi phát hiện giao thức bị cấm hoặc chưa biết, cần xác minh trước khi xử lý. Có thể đó là traffic hợp lệ nhưng thiếu hồ sơ, hoặc một dịch vụ bị triển khai sai. Nếu giao thức tạo exposure nguy hiểm, cần ưu tiên hạn chế theo quy trình thay đổi hoặc ứng phó đã được phê duyệt.

## 8. Liên kết protocol inventory với network segmentation

Inventory chỉ hữu ích khi có thể chuyển thành quyết định kiểm soát. Dữ liệu về nguồn, đích, giao thức, cổng, owner và mục đích có thể dùng để xây dựng hoặc rà soát firewall policy, security group, network ACL, Kubernetes NetworkPolicy và service mesh authorization.

Một quy tắc mạng nên phản ánh nhu cầu giao tiếp cụ thể:

- Nguồn nào cần kết nối?
- Đích nào cần nhận kết nối?
- Giao thức và cổng nào thực sự cần thiết?
- Kết nối là một chiều hay hai chiều?
- Có cần xác thực workload hoặc mã hóa ở tầng ứng dụng không?
- Owner nào xác nhận nhu cầu?
- Khi nào cần rà soát hoặc hết hạn?

Tránh các rule quá rộng như cho phép mọi giao thức từ một subnet lớn tới toàn bộ mạng server nếu không có lý do được phê duyệt. Khi có thể, áp dụng allowlist theo dịch vụ và luồng cần thiết. Các rule tạm thời nên có ngày hết hạn và được rà soát tự động.

Không nên biến inventory thành danh sách cổng cố định áp dụng cho mọi môi trường. Một port có thể được dùng khác nhau giữa các nền tảng; cần căn cứ cấu hình và giao thức đã xác minh. Cũng cần xem xét traffic east-west giữa workload, vì không phải mọi rủi ro đều đến từ Internet.

## 9. Duy trì inventory theo thay đổi

Protocol inventory nhanh chóng lỗi thời nếu chỉ lập một lần. Mỗi thay đổi mạng, triển khai ứng dụng, tích hợp mới, thay đổi TLS hoặc nâng cấp thiết bị có thể làm xuất hiện giao thức hoặc luồng mới.

Nên cập nhật inventory khi:

- Tạo hoặc xóa tài sản, listener, endpoint hoặc network interface.
- Mở hoặc đóng cổng, thay đổi firewall, route hoặc security group.
- Thêm tích hợp, đối tác, API, database hoặc message broker.
- Thay đổi phiên bản giao thức, TLS policy, certificate hoặc cipher.
- Thay đổi danh tính, phương thức xác thực hoặc quyền của peer.
- Di chuyển workload giữa cloud account, subnet, cluster hoặc vùng.
- Ngừng dịch vụ, thay thế thiết bị hoặc thu hồi kết nối.

Đối chiếu định kỳ giữa cấu hình khai báo, log vận hành và dữ liệu khám phá để tìm chênh lệch. Phân loại thay đổi thành New, Changed, Removed, Unchanged hoặc Unknown. Chỉ đánh dấu Removed khi có bằng chứng thu hồi hoặc xác minh từ nguồn đáng tin cậy; việc một nguồn log ngừng gửi dữ liệu không đủ chứng minh luồng đã biến mất.

Tài sản quan trọng và luồng có exposure cao cần được cập nhật gần thời gian thực khi có sự kiện. Các luồng ít rủi ro có thể được rà soát theo chu kỳ. Tần suất phải dựa trên mức độ thay đổi, độ nhạy cảm dữ liệu và hậu quả nếu inventory lỗi thời.

## 10. Quy trình xử lý phát hiện giao thức bất thường

Khi phát hiện giao thức mới, không được phê duyệt hoặc có cấu hình yếu, có thể áp dụng quy trình:

1. **Ghi nhận bằng chứng:** thời điểm, nguồn phát hiện, source, destination, transport, port, protocol và mức tin cậy.
2. **Xác định tài sản:** liên kết hai đầu kết nối với service catalog, cloud resource, owner và môi trường.
3. **Xác minh:** kiểm tra giao thức thực tế, mục đích, consumer và liệu đây có phải traffic hợp lệ hay không.
4. **Đánh giá rủi ro:** xem exposure, dữ liệu, xác thực, mã hóa, phiên bản và khả năng di chuyển ngang.
5. **Chọn biện pháp:** cập nhật hồ sơ, giới hạn nguồn, tắt listener, nâng phiên bản, bật mã hóa hoặc tạo ngoại lệ có thời hạn.
6. **Phối hợp thay đổi:** xác định tác động tới ứng dụng, thiết bị, đối tác và dịch vụ phụ thuộc.
7. **Xác minh sau xử lý:** kiểm tra cấu hình, flow và khả năng truy cập thực tế đã thay đổi đúng.
8. **Cập nhật inventory:** ghi trạng thái mới, owner, bằng chứng, thời hạn rà soát và quyết định cuối cùng.

Nếu phát hiện cho thấy hoạt động xâm nhập hoặc credential có thể bị lộ, chuyển sang quy trình ứng phó sự cố. Inventory hỗ trợ điều tra bằng cách chỉ ra luồng hợp lệ, giao thức được phép và các kết nối bất thường cần xem xét.

## 11. Ví dụ: phát hiện giao thức quản trị không được phê duyệt

Một máy chủ ứng dụng production xuất hiện kết nối RDP từ một subnet người dùng. Theo kiến trúc, máy chủ chỉ nên nhận kết nối quản trị từ jump host trong mạng quản trị. Firewall flow log cho thấy kết nối RDP được thiết lập nhiều lần, nhưng catalog không có luồng này.

Nhóm vận hành và bảo mật thực hiện:

- Xác định máy chủ, subnet nguồn, thời gian và tài khoản liên quan.
- Đối chiếu rule firewall, cấu hình RDP và log xác thực.
- Xác minh nhóm nào tạo rule và liệu có yêu cầu hỗ trợ tạm thời không.
- Đánh giá xem kết nối có thể tiếp cận dữ liệu hoặc quyền quản trị nào.
- Nếu không có nhu cầu hợp lệ, giới hạn RDP về jump host, thu hồi rule rộng và rà soát credential liên quan.
- Nếu có nhu cầu tạm thời, ghi nhận ngoại lệ với owner, thời hạn, nguồn được phép và giám sát.
- Kiểm tra lại flow log và cấu hình sau khi xử lý; cập nhật inventory và bằng chứng.

Điểm quan trọng là phát hiện không chỉ là “cổng 3389 mở”. Cần hiểu giao thức thực tế, nguồn kết nối, đích, người chịu trách nhiệm và lý do nghiệp vụ để chọn biện pháp phù hợp.

## 12. Chỉ số chất lượng protocol inventory

Có thể theo dõi các chỉ số sau:

- **Độ bao phủ giao thức:** tỷ lệ tài sản hoặc phân đoạn quan trọng có dữ liệu giao thức được xác minh.
- **Tỷ lệ luồng có owner:** số luồng đang hoạt động có owner nguồn và đích được xác định.
- **Tỷ lệ luồng được phê duyệt:** số luồng quan sát được khớp với trạng thái phê duyệt hoặc ngoại lệ hợp lệ.
- **Số giao thức lỗi thời:** số luồng sử dụng phiên bản hoặc cấu hình không còn được chấp nhận.
- **Số giao thức không mã hóa:** số luồng truyền dữ liệu nhạy cảm mà không có bảo vệ phù hợp.
- **Thời gian phát hiện giao thức mới:** từ khi luồng xuất hiện đến khi inventory ghi nhận.
- **Thời gian xử lý phát hiện unknown hoặc prohibited:** từ khi phát hiện đến khi xác minh và khắc phục.
- **Tỷ lệ ngoại lệ quá hạn:** số ngoại lệ chưa được đóng hoặc gia hạn hợp lệ sau ngày hết hạn.
- **Tỷ lệ rule mạng được rà soát:** số rule liên quan đến luồng đã được xác nhận còn cần thiết.

Cần phân tích theo môi trường, mức độ quan trọng, vùng mạng và loại dữ liệu. Số giao thức tăng có thể phản ánh khả năng quan sát tốt hơn; hãy xem đồng thời độ bao phủ, chất lượng bằng chứng và số luồng rủi ro còn tồn tại.

## 13. Checklist thực hành

Khi tạo mới hoặc rà soát protocol inventory, hãy kiểm tra:

- [ ] Đã xác định tài sản nguồn, tài sản đích và owner của hai đầu chưa?
- [ ] Đã ghi giao thức ứng dụng, giao thức bảo mật, transport và port khi xác định được chưa?
- [ ] Đã phân biệt giao thức thực tế với suy đoán dựa trên port chưa?
- [ ] Đã ghi phiên bản và cấu hình TLS/SSH/SNMP hoặc giao thức liên quan chưa?
- [ ] Đã xác định inbound, outbound và luồng east-west chưa?
- [ ] Đã ghi mục đích nghiệp vụ và loại dữ liệu được truyền chưa?
- [ ] Đã xác minh xác thực peer, mã hóa và kiểm tra certificate khi phù hợp chưa?
- [ ] Giao thức có được phê duyệt hoặc có ngoại lệ với thời hạn rõ ràng không?
- [ ] Có nguồn bằng chứng, thời điểm quan sát và mức tin cậy cho bản ghi không?
- [ ] Các rule mạng có giới hạn theo nguồn, đích và nhu cầu thực tế không?
- [ ] Luồng đã ngừng có bằng chứng thu hồi và không còn phụ thuộc không?
- [ ] Inventory có được cập nhật khi cấu hình hoặc kiến trúc thay đổi không?

Protocol inventory cung cấp góc nhìn về cách các tài sản thực sự giao tiếp. Khi ghi nhận được giao thức, phiên bản, transport, điểm cuối, owner, dữ liệu và trạng thái phê duyệt, tổ chức có thể phát hiện kết nối không mong muốn, giảm giao thức lỗi thời và xây dựng chính sách phân đoạn dựa trên nhu cầu đã xác minh. Duy trì inventory cùng quy trình thay đổi giúp kiểm soát attack surface trong cả luồng inbound, outbound và east-west.
