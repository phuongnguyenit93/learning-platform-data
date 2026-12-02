# Non-standard port review (rà soát cổng không chuẩn)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích cổng mạng, listener, transport protocol và lý do dịch vụ có thể sử dụng cổng khác mặc định.
- Phân biệt cổng không chuẩn với dịch vụ không được phép hoặc cấu hình sai.
- Kiểm kê listener TCP/UDP và đối chiếu cổng với process, container, service, endpoint và owner.
- Xác định exposure qua host firewall, network firewall, NAT, load balancer, cloud security group và IPv6.
- Đánh giá rủi ro của cổng không rõ mục đích, cổng quản trị, dịch vụ lỗi thời và giao thức không được bảo vệ.
- Xây dựng quy trình xác minh, thu hẹp truy cập, kiểm thử và quản lý ngoại lệ an toàn.

## 1. Non-standard port review là gì?

Một dịch vụ mạng thường lắng nghe trên một cổng được biết đến rộng rãi, chẳng hạn HTTPS thường dùng TCP 443 hoặc SSH thường dùng TCP 22. Tuy nhiên, ứng dụng có thể được cấu hình chạy trên cổng khác vì yêu cầu triển khai, nhiều instance trên cùng host, reverse proxy, môi trường thử nghiệm, tương thích hoặc thiết kế của nhà cung cấp.

**Non-standard port review** là quá trình kiểm kê và đánh giá các cổng đang được sử dụng khác với cổng mặc định hoặc khác với baseline đã phê duyệt. Mục tiêu không phải tự động coi cổng lạ là độc hại, mà xác định:

- Cổng và transport protocol nào đang lắng nghe?
- Process, service, container hoặc workload nào sở hữu listener?
- Ai có thể kết nối từ đâu và qua đường mạng nào?
- Dịch vụ có mục đích nghiệp vụ, owner và cấu hình bảo mật hợp lệ không?
- Cổng có vô tình công khai giao diện quản trị, debug, database hoặc dịch vụ lỗi thời không?
- Có thể đóng, giới hạn, thay thế hoặc giám sát cổng đó như thế nào?

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, cổng không chuẩn cần được nối với inventory tài sản, điểm vào, luồng dữ liệu, ranh giới tin cậy và attack path. Một cổng không có trong tài liệu nhưng vẫn truy cập được có thể là điểm vào bị bỏ sót; một cổng khác mặc định nhưng được kiểm soát chặt chẽ có thể là cấu hình hợp lệ.

## 2. Cổng mạng và transport protocol

Cổng (port) là số định danh logic giúp hệ điều hành phân phối lưu lượng tới socket hoặc ứng dụng. TCP và UDP có không gian cổng riêng; cùng một số cổng TCP và UDP có thể phục vụ hai dịch vụ khác nhau.

### 2.1 Các dải cổng

Theo cách phân loại phổ biến của IANA:

| Dải | Tên | Ý nghĩa |
|---|---|---|
| 0–1023 | System / well-known ports | Các cổng thường gắn với dịch vụ phổ biến và có quy ước rộng rãi. |
| 1024–49151 | User / registered ports | Cổng được đăng ký hoặc thường dùng bởi ứng dụng và sản phẩm. |
| 49152–65535 | Dynamic / private ports | Thường được dùng cho kết nối động hoặc ephemeral port; cách chọn thực tế phụ thuộc hệ điều hành. |

Việc một số cổng nằm trong dải registered không chứng minh ứng dụng đang chạy là dịch vụ được đăng ký tương ứng. Tương tự, dịch vụ có thể chạy trên cổng khác với quy ước phổ biến. Luôn xác minh process, giao thức và mục đích thực tế thay vì suy luận chỉ từ số cổng.

### 2.2 TCP, UDP và các transport khác

- **TCP:** có thiết lập kết nối và trạng thái phiên; nhiều dịch vụ ứng dụng và quản trị sử dụng TCP.
- **UDP:** không thiết lập kết nối theo cách TCP; thường dùng cho DNS, NTP, streaming, discovery và một số giao thức truyền tải hiện đại.
- **QUIC:** chạy trên UDP và thường được dùng cho HTTP/3; chỉ kiểm tra TCP có thể bỏ sót endpoint QUIC.
- **SCTP hoặc transport khác:** có thể xuất hiện trong môi trường chuyên biệt; cần nhận diện theo kiến trúc thực tế.

Một dịch vụ có thể mở cùng số cổng trên TCP và UDP, hoặc có listener IPv4 nhưng không có listener IPv6. Inventory phải ghi rõ protocol, address family, bind address và trạng thái listener.

## 3. Cổng không chuẩn không đồng nghĩa với cổng trái phép

Các tình huống hợp lệ:

- Nhiều instance của cùng ứng dụng chạy trên các cổng khác nhau phía sau reverse proxy.
- API hoặc admin console dùng cổng riêng trong mạng nội bộ.
- Service mesh, sidecar, metrics endpoint hoặc health check dùng cổng chuyên dụng.
- Ứng dụng legacy hoặc sản phẩm của vendor có cổng cấu hình riêng.
- Môi trường staging cần tách biệt với production.
- Load balancer hoặc container platform ánh xạ cổng ngoài sang cổng trong khác nhau.

Các tình huống đáng nghi:

- Listener không có owner hoặc không có tài liệu.
- Cổng quản trị, database, debug hoặc metrics bị mở ra mạng không phù hợp.
- Dịch vụ không còn được sử dụng nhưng process vẫn chạy.
- Firewall rule quá rộng hoặc cổng được công khai do thay đổi tạm thời.
- Dịch vụ dùng giao thức không mã hóa hoặc xác thực yếu.
- Cổng mới xuất hiện sau deployment mà không có change record.
- Cổng nội bộ có thể truy cập từ Internet, partner hoặc workload không liên quan.

Đánh giá phải dựa trên mục đích, exposure, quyền và bằng chứng. Không đóng cổng chỉ vì số cổng không phổ biến; thay đổi vội vàng có thể làm gián đoạn dịch vụ hoặc phá vỡ dependency.

## 4. Vì sao cần rà soát cổng không chuẩn?

### 4.1 Tăng điểm vào và khả năng bị dò tìm

Mỗi listener có thể tạo thêm một điểm tiếp nhận kết nối. Nếu không được quản lý, listener có thể không được vá, giám sát hoặc đưa vào kiểm thử bảo mật.

### 4.2 Dịch vụ nhạy cảm bị công khai

Database, cache, message broker, admin console, metrics hoặc remote management có thể được cấu hình trên cổng không mặc định. Nếu firewall chỉ chặn một số cổng phổ biến, dịch vụ trên cổng khác có thể bị bỏ sót.

### 4.3 Kiểm soát mạng không nhất quán

Rule có thể chỉ bao phủ IPv4, TCP hoặc một load balancer. Dịch vụ vẫn có thể tiếp cận qua IPv6, UDP, host port, NAT, VPN, bastion hoặc interface phụ.

### 4.4 Bỏ sót trong giám sát và ứng phó

SOC hoặc công cụ monitoring có thể chỉ theo dõi cổng chuẩn. Một listener mới trên cổng khác có thể không được phân loại, làm giảm khả năng phát hiện và điều tra.

### 4.5 Khó quản lý vòng đời

Cổng tạm thời có thể tồn tại sau migration, thử nghiệm hoặc troubleshooting. Khi owner thay đổi, dịch vụ có thể không còn người chịu trách nhiệm và trở thành technical debt.

## 5. Kiểm kê listener và service mapping

Rà soát bắt đầu từ trạng thái thực tế trên host và nền tảng, không chỉ từ tài liệu firewall.

### 5.1 Các trường cần thu thập

| Trường | Nội dung |
|---|---|
| Asset ID | Host, VM, node, container, pod, appliance hoặc cloud resource. |
| Address family | IPv4, IPv6 hoặc socket nội bộ. |
| Bind address | Loopback, private interface, public interface hoặc wildcard. |
| Transport | TCP, UDP, QUIC hoặc transport khác. |
| Port | Số cổng local và cổng được công bố bên ngoài nếu có. |
| Process/service | Tên process, PID, service unit, image hoặc workload. |
| Protocol/application | HTTP, HTTPS, SSH, database protocol, custom protocol hoặc chưa rõ. |
| Owner | Technical owner và business owner. |
| Purpose | Mục đích, consumer và dependency. |
| Exposure | Local, internal, partner, management hoặc public. |
| Controls | Firewall, security group, authentication, TLS, monitoring và rate limit. |
| Evidence | Thời điểm quan sát, nguồn dữ liệu, command/API result và change record. |
| Decision | Keep, restrict, migrate, monitor hoặc remove. |

### 5.2 Xác định process sở hữu cổng

Trên Linux, các công cụ read-only thường dùng để xem socket và process:

~~~bash
ss -lntup
ss -lnup
lsof -nP -i
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
Get-Process -Id <PID>
~~~

Các lệnh này cần quyền phù hợp để hiển thị đầy đủ process. Kết quả có thể thay đổi theo thời điểm và namespace. Với container hoặc Kubernetes, cần đối chiếu host socket, container port, pod port, Service, Ingress và node port; một listener trong container không nhất thiết được công bố ra ngoài.

### 5.3 Xác định dịch vụ từ nhiều bằng chứng

Không nên nhận diện dịch vụ chỉ bằng số cổng hoặc banner. Kết hợp:

- Process executable, command line, service manager và package.
- Container image, pod metadata, deployment manifest và owner label.
- Application configuration, service catalog và IaC.
- Protocol handshake hoặc phản hồi dịch vụ trong giới hạn an toàn.
- Firewall log, flow log, load balancer listener và network telemetry.
- Consumer, dependency và change record.

Nếu không xác định được service, đánh dấu unknown và điều tra owner. Không gửi payload tùy ý hoặc thực hiện fingerprint mạnh trên production chỉ để nhận diện.

## 6. Xác định đường tiếp cận và exposure

Một listener chỉ có thể bị tiếp cận qua những đường mạng cho phép. Cần theo dõi từ nguồn tới đích qua các lớp:

1. DNS hoặc service discovery công bố hostname.
2. Public IP, private IP, IPv6 hoặc địa chỉ nội bộ.
3. Internet gateway, NAT, VPN, peering hoặc transit route.
4. Firewall, security group, network ACL và host firewall.
5. Load balancer, reverse proxy, ingress hoặc API gateway.
6. Node, host, container, pod và process listener.

~~~mermaid
flowchart LR
    A[Internet / Partner / User zone] --> B[Edge firewall / Cloud security group]
    B --> C[Load balancer / NAT / Proxy]
    C --> D[Host or node]
    D --> E[Non-standard listener]
    E --> F[Application / Data / Admin service]
    G[Management network] --> H[Bastion]
    H --> E
~~~

Sơ đồ minh họa các lớp cần kiểm tra. Một rule ở edge không đủ nếu host firewall, IPv6 hoặc đường nội bộ vẫn cho phép kết nối ngoài dự kiến.

### 6.1 Bind address và wildcard listener

- Listener trên loopback thường chỉ nhận kết nối cục bộ, nhưng vẫn cần xem proxy hoặc local process nào có thể gọi.
- Listener trên private interface chỉ giới hạn theo interface; cần xác minh routing và firewall.
- Listener trên public interface có thể nhận kết nối từ Internet nếu đường mạng cho phép.
- Bind vào wildcard address có thể lắng nghe trên nhiều interface; kiểm tra cả IPv4 và IPv6.

Không kết luận listener an toàn chỉ vì địa chỉ hiển thị là private. Một mạng nội bộ rộng hoặc kết nối VPN/peering có thể cho phép nhiều chủ thể tiếp cận.

### 6.2 NAT, port mapping và load balancer

Cổng public có thể được ánh xạ sang cổng khác ở backend. Ví dụ, load balancer nhận TCP 443 rồi chuyển tới cổng ứng dụng 8443. Cần ghi cả frontend port, backend port, protocol, health check, source range và policy.

Port forwarding trên router, firewall hoặc container runtime có thể công bố dịch vụ mà host inventory không thể hiện đầy đủ. Đối chiếu cấu hình NAT và listener thực tế để tránh bỏ sót đường truy cập.

### 6.3 IPv4, IPv6 và UDP

Kiểm tra cả hai address family và transport cần thiết. Một policy chỉ áp dụng IPv4 có thể để hở listener IPv6; một scan chỉ TCP có thể bỏ sót UDP hoặc QUIC. Không giả định các rule IPv4 tự động tương đương với IPv6.

## 7. Đánh giá mức độ cần thiết và rủi ro

Với mỗi cổng không chuẩn, đặt câu hỏi:

- Dịch vụ có mục đích nghiệp vụ rõ ràng không?
- Owner có xác nhận và còn chịu trách nhiệm không?
- Có consumer thực tế hay chỉ là cấu hình tồn dư?
- Có thể bind vào loopback hoặc private interface thay vì wildcard/public không?
- Nguồn kết nối có được giới hạn theo subnet, identity hoặc workload không?
- Có authentication mạnh và authorization phù hợp không?
- Kênh truyền có mã hóa và xác minh chứng thư khi cần không?
- Dịch vụ, runtime và thư viện có được cập nhật không?
- Log và alert có bao phủ listener cùng hành vi truy cập không?
- Có phương án thay thế an toàn hơn hoặc cổng chuẩn qua gateway không?

### Ma trận quyết định tham khảo

| Tình trạng | Hướng xử lý |
|---|---|
| Có owner, mục đích và consumer; kiểm soát tốt | Giữ, ghi baseline và giám sát thay đổi. |
| Có nhu cầu nhưng exposure quá rộng | Thu hẹp bind address, source range, route hoặc identity. |
| Dịch vụ hợp lệ nhưng giao thức/cấu hình yếu | Nâng cấp, thêm TLS/authentication hoặc chuyển qua gateway. |
| Không rõ owner hoặc mục đích | Đưa vào hàng đợi xác minh, tăng giám sát và đặt hạn xử lý. |
| Không còn dependency và được owner xác nhận | Lập kế hoạch tắt listener, gỡ rule và xác minh sau thay đổi. |
| Có dấu hiệu public exposure ngoài dự kiến | Ưu tiên containment theo quy trình được phê duyệt và giữ bằng chứng. |

## 8. Rà soát theo môi trường

### 8.1 Máy chủ và hệ điều hành

- Đối chiếu listener với service manager, package và process.
- Kiểm tra service tự khởi động, scheduled task và daemon phụ.
- Xác minh host firewall cùng bind address.
- Gỡ dịch vụ không dùng theo change process; không chỉ dừng process tạm thời nếu service sẽ tự khởi động lại.
- Kiểm tra socket do ứng dụng tự tạo và cổng do agent/monitoring mở.

### 8.2 Cloud

- Kiểm tra security group, network ACL, route table, load balancer và public IP.
- Đối chiếu cổng frontend/backend, target group, health check và listener rule.
- Kiểm tra IPv6, internet gateway, NAT gateway và peering.
- Rà soát cloud-managed service, database endpoint, cache và control plane.
- Xác minh thay đổi bằng cloud audit log và IaC; phát hiện rule mở thủ công ngoài source of truth.

### 8.3 Container và Kubernetes

- Phân biệt containerPort, hostPort, NodePort, Service port và targetPort.
- Kiểm tra Ingress/Gateway, LoadBalancer Service và host networking.
- Xác minh NetworkPolicy và service mesh authorization.
- Kiểm tra debug port, metrics port, admin endpoint và sidecar listener.
- Đối chiếu manifest với runtime; cấu hình khai báo có thể khác trạng thái đang chạy.

### 8.4 Thiết bị mạng và hệ thống quản trị

- Rà soát SSH, HTTPS management, SNMP, API quản trị và console.
- Chỉ cho phép từ management network, bastion hoặc identity được phê duyệt.
- Tắt giao diện quản trị không cần thiết và giới hạn giao thức yếu.
- Ghi audit thay đổi cấu hình và phiên quản trị.
- Không để management listener dùng chung phạm vi truy cập với user network nếu không có lý do.

### 8.5 Ứng dụng và dịch vụ dữ liệu

- Xác định cổng của API, database, cache, broker, search engine và metrics.
- Kiểm tra authentication, TLS, role và network allowlist.
- Giới hạn listener tới consumer cần thiết.
- Tách cổng quản trị, replication, metrics và application traffic khi kiến trúc hỗ trợ.
- Không công khai giao diện quản trị hoặc giao thức dữ liệu chỉ để thuận tiện debug.

## 9. Cổng quản trị và dịch vụ nhạy cảm

Một số dịch vụ có thể xuất hiện trên cổng không chuẩn nhưng vẫn mang quyền cao hoặc dữ liệu nhạy cảm. Đặc biệt chú ý:

- Remote administration và remote shell.
- Database listener và management console.
- Cache hoặc message broker không có authentication.
- Metrics, tracing, profiling và debug endpoint.
- Container runtime, orchestration API và control plane.
- Backup, replication và storage management.
- Service discovery, configuration server và secret-related endpoint.

Không dựa vào việc đổi cổng để bảo vệ dịch vụ. Security by obscurity không thay thế authentication, authorization, encryption, segmentation và logging. Nếu dịch vụ cần truy cập quản trị, hãy giới hạn nguồn và principal; nếu không cần, tắt listener.

## 10. Kiểm tra an toàn và có phạm vi

### 10.1 Xác minh từ cấu hình

Ưu tiên nguồn ít tác động: process list, socket inventory, IaC, firewall rule, cloud API, container manifest, service catalog và audit log. Các nguồn này giúp xác định cổng mà không cần tạo nhiều kết nối chủ động.

### 10.2 Kiểm tra reachability

Nếu được phê duyệt, kiểm tra từ các điểm đại diện trong scope:

- Nguồn hợp lệ có thể kết nối tới cổng cần thiết.
- Nguồn không được phép bị từ chối.
- Kết quả đúng với IPv4/IPv6 và TCP/UDP được công bố.
- Load balancer và backend có cùng policy mong muốn.
- Kết quả có thể đối chiếu với firewall/flow log.

Scan chủ động cần giới hạn host, port, tốc độ, thời gian và phương pháp. Không quét dải địa chỉ rộng hoặc tài sản bên thứ ba chỉ vì chúng nằm gần mục tiêu.

### 10.3 Ví dụ lệnh kiểm tra có kiểm soát

Các lệnh sau chỉ minh họa kiểm tra read-only trên máy hoặc phạm vi do tổ chức quản lý:

~~~bash
ss -lntup
ss -lnup
~~~

~~~powershell
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
~~~

Nếu cần network scan, phải có phê duyệt riêng cho đúng target và cửa sổ kiểm thử. Ghi lại scope, rate limit và kết quả; không dùng scan như bằng chứng duy nhất để xác định owner hoặc mục đích dịch vụ.

## 11. Ví dụ thực tế: ứng dụng nội bộ trên cổng 8443

Một ứng dụng quản trị chạy trên TCP 8443. Inventory chỉ ghi nhận HTTPS 443 ở load balancer, nhưng host scan nội bộ phát hiện listener 8443 trên wildcard address.

Quy trình rà soát:

1. Xác định PID, process, service unit và owner của listener.
2. Đối chiếu cấu hình load balancer: 443 có chuyển tới 8443 hay không.
3. Xác định listener 8443 có thể truy cập từ user subnet, VPN, partner hoặc Internet không.
4. Xác minh ứng dụng có authentication, authorization và TLS phù hợp không.
5. Xác định consumer hợp lệ và dependency; hỏi owner về lý do bind wildcard.
6. Nếu chỉ load balancer cần truy cập, thu hẹp bind address hoặc host firewall tới nguồn đó.
7. Kiểm tra truy cập hợp lệ qua 443 vẫn hoạt động và truy cập trực tiếp từ nguồn không được phép bị từ chối.
8. Cập nhật service catalog, IaC, firewall baseline và monitoring.

Không tắt listener ngay khi chưa xác minh backend dependency. Mục tiêu là giảm khả năng tiếp cận trực tiếp, không làm hỏng luồng phục vụ hợp lệ.

## 12. Ví dụ thực tế: phát hiện cổng UDP ngoài baseline

Một node có UDP listener mà không xuất hiện trong tài liệu. Kết quả kiểm tra TCP trước đó không phát hiện dịch vụ này.

- Xác định process hoặc container sở hữu socket.
- Kiểm tra protocol, cấu hình và consumer dự kiến.
- Đối chiếu flow log, firewall và network policy.
- Xác định listener bind trên IPv4, IPv6 hay cả hai.
- Kiểm tra dịch vụ có phải discovery, telemetry hoặc giao thức ứng dụng hợp lệ không.
- Nếu không có nhu cầu, xác nhận owner và dependency trước khi tắt.
- Nếu hợp lệ, cập nhật inventory và giới hạn nguồn truy cập.

Không gửi datagram tùy ý hoặc payload không rõ tác động để nhận diện dịch vụ trên production. Ưu tiên cấu hình và telemetry; chỉ thực hiện protocol probe có kiểm soát khi được cho phép.

## 13. Quản lý thay đổi và drift

Non-standard port review không phải hoạt động một lần. Listener có thể xuất hiện sau deploy, cài package, thay đổi container image, mở rule cloud hoặc troubleshooting.

Đưa kiểm soát vào vòng đời:

- Yêu cầu khai báo port/protocol, owner, purpose và consumer trong service catalog hoặc deployment manifest.
- Kiểm tra IaC và policy trước khi tạo listener hoặc mở rule.
- Review thay đổi firewall, security group, load balancer, ingress và port mapping.
- Phát hiện listener mới hoặc listener thay đổi bind address.
- Cảnh báo cổng public mới, cổng quản trị từ nguồn bất thường và dịch vụ không có owner.
- Định kỳ xác nhận ngoại lệ, consumer và ngày hết hạn.
- Khi decommission, gỡ listener, port mapping, firewall rule, DNS và monitoring exception liên quan.

Một thay đổi được allowlist vẫn cần được ghi audit. Không tắt cảnh báo chỉ vì một pipeline hoặc team thường xuyên mở cổng; credential hoặc automation có thể bị lạm dụng.

## 14. Bằng chứng và báo cáo review

Mỗi kết luận nên có:

- Asset ID, hostname, environment và owner.
- Local port, externally exposed port, transport và address family.
- Bind address, process/service, protocol và thời điểm quan sát.
- Source/destination zone, firewall rule, NAT hoặc load balancer mapping.
- Consumer, business purpose và dependency.
- Authentication, encryption, authorization và logging controls.
- Bằng chứng từ cấu hình, API, flow log hoặc kiểm tra reachability.
- Quyết định keep/restrict/migrate/remove và lý do.
- Owner hành động, thời hạn và tiêu chí xác minh.

Tránh lưu credential, payload nhạy cảm hoặc dữ liệu ứng dụng không cần thiết. Nếu không xác định được dịch vụ, ghi trạng thái unknown và mức tin cậy thay vì đoán tên service.

## 15. Kiểm thử và xác minh sau thay đổi

| Ca kiểm thử | Mục tiêu | Kết quả mong đợi |
|---|---|---|
| Listener inventory | Xác nhận process và cổng đang lắng nghe. | Khớp service catalog hoặc có finding cần xác minh. |
| IPv4/IPv6 | Kiểm tra cả hai address family. | Không có listener hoặc đường truy cập ngoài baseline. |
| TCP/UDP | Xác minh đúng transport. | Chỉ transport cần thiết được công bố. |
| Source restriction | Kiểm tra từ vùng được phép và không được phép. | Positive path hoạt động; negative path bị từ chối. |
| NAT/LB mapping | Đối chiếu frontend và backend port. | Mapping đúng, không có backend bypass ngoài dự kiến. |
| Container exposure | Kiểm tra hostPort, NodePort, Ingress và Service. | Chỉ endpoint cần thiết được công bố. |
| Authentication/TLS | Xác minh kiểm soát dịch vụ. | Kết nối phải xác thực và bảo vệ theo baseline. |
| Drift detection | Thêm listener hoặc rule test trong môi trường kiểm thử. | Hệ thống phát hiện, gán owner và tạo cảnh báo. |
| Decommission | Tắt dịch vụ theo change plan. | Listener, mapping và rule dư thừa được gỡ; dependency hợp lệ vẫn chạy. |

Kiểm thử sau thay đổi phải bao gồm cả positive và negative case. Việc cổng không còn phản hồi từ một nguồn không chứng minh listener đã bị tắt; xác minh cả host state và các đường mạng liên quan.

## 16. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Coi mọi cổng không chuẩn là độc hại | Có thể làm gián đoạn ứng dụng hợp lệ. | Xác minh owner, purpose và dependency trước khi thay đổi. |
| Coi đổi cổng là biện pháp bảo mật | Dịch vụ vẫn có thể bị phát hiện và khai thác. | Dùng authentication, authorization, TLS và segmentation. |
| Chỉ scan TCP/IPv4 | Bỏ sót UDP, QUIC hoặc IPv6. | Kiểm kê transport và address family đầy đủ. |
| Chỉ xem firewall rule | Không biết process thực tế và đường NAT/LB. | Đối chiếu host listener, cloud config, mapping và flow log. |
| Chỉ xem host listener | Có thể bỏ sót public mapping hoặc service mesh. | Kiểm tra toàn bộ đường từ source tới backend. |
| Dựa vào banner để gán service | Banner có thể sai, bị ẩn hoặc giả mạo. | Kết hợp process, config, owner và protocol evidence. |
| Đóng cổng không kiểm tra dependency | Có thể làm hỏng backup, monitoring hoặc tích hợp. | Xác minh consumer và thử nghiệm theo change plan. |
| Bỏ qua ngoại lệ tạm thời | Cổng mở có thể tồn tại vô thời hạn. | Gắn owner, expiry, review và drift alert. |

## 17. Checklist non-standard port review

- [ ] Đã kiểm kê listener TCP/UDP và address family trên tài sản trong scope.
- [ ] Đã xác định bind address, process, service, container và owner.
- [ ] Đã đối chiếu cổng local với frontend/backend port, NAT và load balancer.
- [ ] Đã kiểm tra IPv4, IPv6, UDP, QUIC và các đường mạng liên quan khi áp dụng.
- [ ] Mỗi cổng có business purpose, consumer và dependency được xác nhận.
- [ ] Cổng quản trị, database, debug, metrics và control plane được bảo vệ riêng.
- [ ] Source range, identity, authentication, TLS và authorization phù hợp.
- [ ] Không có listener hoặc port mapping không rõ owner bị công khai ngoài dự kiến.
- [ ] Thay đổi được ghi trong IaC/service catalog và có audit.
- [ ] Ngoại lệ có approver, owner, scope và ngày hết hạn.
- [ ] Đã kiểm thử positive/negative reachability và xác minh host state.
- [ ] Listener/rule dư thừa được decommission có kiểm chứng.

## 18. Tự kiểm tra

**Tình huống 1:** Một ứng dụng nội bộ dùng TCP 8443 thay vì 443. Có thể kết luận đây là rủi ro cao và đóng cổng ngay không?

**Gợi ý trả lời:** Không. Cần xác định service, owner, consumer, mapping, exposure, authentication và TLS. Nếu cổng chỉ phục vụ backend hợp lệ, có thể giữ nhưng giới hạn nguồn và ghi baseline. Nếu không có nhu cầu, lên kế hoạch decommission sau khi kiểm tra dependency.

**Tình huống 2:** Firewall chỉ cho phép TCP 443 từ Internet. Có thể kết luận không có dịch vụ public nào khác không?

**Gợi ý trả lời:** Chưa. Cần kiểm tra UDP, IPv6, NAT, load balancer, host firewall, cloud security group và các interface khác. Rule ở một lớp không chứng minh toàn bộ đường truy cập đã được đóng.

**Tình huống 3:** Một UDP listener không có trong inventory. Bước đầu tiên nên là gì?

**Gợi ý trả lời:** Xác định process/container và owner bằng nguồn read-only, đối chiếu cấu hình cùng flow log, sau đó xác định purpose và consumer. Không gửi payload tùy ý hoặc tắt dịch vụ trước khi hiểu dependency và phạm vi.

**Bài tập áp dụng:** Chọn một máy chủ hoặc namespace thử nghiệm do tổ chức quản lý. Thu thập listener TCP/UDP, xác định process, bind address, IPv4/IPv6, owner và consumer. Đối chiếu host firewall với network/cloud policy và port mapping. Chọn một cổng không chuẩn, lập quyết định keep/restrict/remove, thiết kế positive/negative test, tiêu chí dừng và bằng chứng cần lưu. Chỉ thực hiện trong phạm vi được phép.

## Kết luận

Non-standard port review giúp phát hiện listener và đường truy cập không được phản ánh đầy đủ trong baseline. Cần xác minh số cổng cùng transport, process, bind address, owner, consumer và toàn bộ đường mạng qua firewall, NAT, load balancer, cloud và container. Cổng khác mặc định không tự động là nguy hiểm, nhưng cổng không rõ mục đích hoặc bị công khai sai có thể trở thành điểm vào bị bỏ sót. Quyết định giữ, giới hạn hay loại bỏ phải dựa trên bằng chứng, dependency, kiểm thử có phạm vi và giám sát drift liên tục.
