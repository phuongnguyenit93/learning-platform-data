# Egress path

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích egress path là gì và vì sao kết nối đi ra cũng là một phần quan trọng của bề mặt tấn công mạng; lập bản đồ luồng outbound từ workload đến DNS, proxy, firewall, NAT và đích; đánh giá rủi ro từ SSRF, truy cập cloud metadata, rò rỉ dữ liệu và kênh điều khiển trái phép; đồng thời thiết kế chính sách egress theo danh tính, đích đến, giao thức và mục đích nghiệp vụ. Bạn cũng sẽ biết cách kiểm soát egress trong cloud, container và Kubernetes, theo dõi thay đổi, điều tra kết nối bất thường và kiểm thử trong phạm vi được phê duyệt.

## 1. Egress path là gì?

**Egress path** là đường đi mà một hệ thống, ứng dụng, máy chủ, container hoặc workload sử dụng để thiết lập kết nối ra khỏi ranh giới mạng hoặc môi trường quản lý của nó. Kết nối có thể đi đến dịch vụ nội bộ ở mạng khác, dịch vụ cloud, API của đối tác, nhà cung cấp SaaS, repository phần mềm hoặc Internet.

Egress không chỉ là một rule firewall. Một luồng outbound thường đi qua nhiều thành phần:

- Ứng dụng hoặc tiến trình khởi tạo kết nối.
- DNS resolver hoặc cơ chế phân giải tên.
- Routing table, subnet và network interface.
- Network firewall, security group, network ACL hoặc policy của host.
- NAT gateway, egress gateway hoặc forward proxy.
- TLS inspection, service mesh hoặc thiết bị bảo vệ mạng nếu có.
- Đích đến, ví dụ API, database, object storage, SaaS hoặc endpoint công khai.

```mermaid
flowchart LR
    A[Application / workload] --> B[DNS resolver]
    A --> C[Host / pod network policy]
    C --> D[Subnet route]
    D --> E[Firewall / security group]
    E --> F[Proxy / egress gateway]
    F --> G[NAT / internet gateway]
    G --> H[External destination]
    H --> I[Response path]
```

Một workload có thể có nhiều đường egress: kết nối trực tiếp qua NAT, qua proxy, qua service mesh, qua private endpoint hoặc qua một gateway dùng chung. Một số đường chỉ xuất hiện khi ứng dụng chuyển sang fallback, khi proxy không khả dụng hoặc khi DNS trả về địa chỉ khác.

Egress path là một phần của attack surface vì kết nối outbound có thể làm lộ dữ liệu, truy cập tài nguyên nội bộ ngoài dự kiến, tải mã hoặc cấu hình không đáng tin, hoặc cho phép một tiến trình bị xâm nhập liên lạc với hạ tầng bên ngoài.

## 2. Vì sao cần kiểm soát kết nối outbound?

Nhiều tổ chức tập trung vào inbound firewall để ngăn kết nối từ bên ngoài vào. Tuy nhiên, một ứng dụng bị khai thác có thể sử dụng quyền mạng sẵn có của workload để kết nối đến đích khác. Nếu outbound được mở rộng, sự cố tại một dịch vụ có thể trở thành đường đi đến hệ thống khác hoặc kênh đưa dữ liệu ra ngoài.

Các rủi ro thường gặp:

- **Server-side request forgery (SSRF):** ứng dụng bị dụ gửi request đến địa chỉ nội bộ, metadata service hoặc control plane.
- **Data exfiltration:** dữ liệu nhạy cảm bị gửi đến dịch vụ, domain hoặc IP không được phê duyệt.
- **Command-and-control traffic:** tiến trình bị xâm nhập thiết lập kết nối outbound đến hạ tầng điều khiển bên ngoài.
- **Dependency compromise:** workload tải package, image, script hoặc cấu hình từ nguồn không đáng tin.
- **Credential exposure:** token hoặc header nội bộ bị gửi nhầm đến destination hoặc redirect khác.
- **Lateral movement:** một workload có thể kết nối đến database, admin API hoặc service khác ngoài nhu cầu.
- **Policy bypass:** ứng dụng bỏ qua proxy hoặc egress gateway thông qua route trực tiếp, IPv6, DNS-over-HTTPS hoặc protocol khác.
- **Resource abuse:** tiến trình tạo nhiều kết nối, truyền dữ liệu lớn hoặc retry liên tục làm tăng chi phí và ảnh hưởng dịch vụ.

Kiểm soát egress giúp giới hạn tác động sau khi một workload bị xâm nhập, giảm khả năng truy cập ngoài phạm vi và làm cho luồng dữ liệu có thể quan sát, giải thích và kiểm toán.

## 3. Egress path inventory

Để kiểm soát outbound, trước tiên cần biết workload nào được phép kết nối đến đâu, qua giao thức nào, vì mục đích gì và ai chịu trách nhiệm.

Một bản ghi egress nên có:

| Trường | Mục đích |
|---|---|
| Flow ID | Định danh ổn định của luồng outbound |
| Source workload | Service, pod, VM, function hoặc tiến trình khởi tạo |
| Source identity | Service account, workload identity hoặc principal |
| Source network | VPC/VNet, subnet, namespace, cluster và môi trường |
| Destination | FQDN, IP/CIDR, private endpoint hoặc service reference |
| Port/protocol | TCP, UDP, HTTPS, DNS, database protocol hoặc protocol khác |
| Purpose | API call, telemetry, package retrieval, webhook hoặc update |
| Path | Direct, proxy, egress gateway, NAT hoặc private link |
| Data classification | Loại dữ liệu có thể được gửi đi |
| Authentication | mTLS, OAuth token, API key hoặc workload identity |
| Policy | Allowlist, firewall rule, proxy policy và quota |
| Owner | Nhóm chịu trách nhiệm source và destination |
| Evidence/last verified | Nguồn phát hiện, log và thời điểm xác minh |

Ví dụ các luồng cần kiểm kê:

- API backend gọi payment provider qua HTTPS.
- Worker gửi webhook đến endpoint do tenant cấu hình.
- Container tải package từ registry trong quá trình build hoặc runtime.
- Workload gửi log và metric đến telemetry collector.
- Service gọi cloud object storage qua private endpoint.
- Pod truy vấn DNS resolver và gọi service trong namespace khác.
- Máy chủ cập nhật hệ điều hành qua repository được quản lý.

Không nên dùng một rule “allow Internet” cho cả nhóm workload chỉ vì tất cả cần cập nhật hoặc gọi API. Tách luồng theo chức năng, owner và mức độ nhạy cảm để có thể cấp quyền vừa đủ.

## 4. Xác định ranh giới và đường đi thực tế

Sơ đồ mạng logic không phải lúc nào cũng phản ánh đường đi thực tế. Một request có thể được chuyển hướng qua proxy theo biến môi trường, route table, service mesh hoặc cấu hình của thư viện. Một số tiến trình con có thể không kế thừa proxy config; một số ứng dụng có thể dùng DNS resolver riêng.

Khi lập bản đồ, hãy xác định:

- Workload nào khởi tạo kết nối và bằng user/service identity nào?
- DNS được phân giải ở đâu và resolver nào được tin cậy?
- Destination được xác định bằng hostname, IP, service discovery hay cấu hình tenant?
- Kết nối có đi qua proxy hoặc egress gateway bắt buộc không?
- Có đường direct egress hoặc IPv6 riêng không?
- NAT, firewall và security group nào áp dụng?
- Có private endpoint hoặc peering route cho dịch vụ cloud không?
- Response có thể quay lại qua đường khác hoặc qua proxy khác không?
- Khi proxy hoặc resolver lỗi, ứng dụng có fallback sang direct connection không?
- Có sidecar, agent hoặc SDK tự tạo kết nối ngoài luồng chính không?

### 4.1. Direct egress và centralized egress

Với direct egress, mỗi subnet hoặc workload có thể ra ngoài qua NAT hoặc internet gateway. Cách này đơn giản nhưng khó áp dụng chính sách theo hostname, principal và mục đích nếu không có lớp kiểm soát bổ sung.

Centralized egress đưa outbound qua proxy, firewall hoặc egress gateway tập trung. Cách này giúp thống nhất policy, logging và kiểm soát destination, nhưng cần thiết kế availability, capacity, routing và xử lý lỗi. Nếu gateway là điểm nghẽn hoặc có fail-open path, chính sách có thể bị bỏ qua khi sự cố xảy ra.

Không phải mọi luồng đều cần đi qua Internet gateway. Với dịch vụ cloud hỗ trợ private endpoint, private link hoặc service endpoint, có thể giữ traffic trong mạng riêng và giới hạn route công khai.

### 4.2. DNS là một phần của egress control

Hostname được phân giải thành IP trước khi kết nối. Một allowlist theo hostname có thể không đủ nếu ứng dụng phân giải DNS ở một thời điểm rồi kết nối đến IP khác, theo redirect hoặc qua DNS rebinding.

Hãy xác định resolver, split-horizon DNS, DNS forwarding, cache TTL và cách proxy thực hiện resolution. Nếu policy dựa trên FQDN, cần hiểu nơi policy được áp dụng: tại resolver, proxy, firewall hỗ trợ FQDN hay ứng dụng. Kiểm tra IP sau khi phân giải và trước khi kết nối khi threat model yêu cầu.

Không dùng một lần kiểm tra hostname lúc lưu cấu hình làm bảo đảm vĩnh viễn. DNS record có thể thay đổi sau đó; cần kiểm soát ở thời điểm sử dụng và giới hạn network egress ở lớp hạ tầng.

## 5. Destination allowlist và nguyên tắc least privilege

Egress policy tốt chỉ cho phép destination và protocol cần thiết cho nhiệm vụ của workload. Policy có thể dựa trên:

- FQDN hoặc domain đã được phê duyệt.
- IP/CIDR hoặc private endpoint.
- Port và protocol.
- Workload identity, namespace hoặc service account.
- Môi trường, tenant và mục đích nghiệp vụ.
- Proxy route hoặc egress gateway cụ thể.
- Thời hạn và owner của ngoại lệ.

Ưu tiên destination cụ thể và ổn định. Tránh allow toàn bộ `0.0.0.0/0`, `::/0`, mọi port hoặc mọi protocol nếu workload chỉ cần một vài dịch vụ. Nếu nhà cung cấp sử dụng IP động, cân nhắc FQDN-aware proxy, private connectivity hoặc danh sách prefix chính thức được cập nhật tự động và có kiểm soát.

### 5.1. Domain allowlist

Domain allowlist cần xác định chính xác domain gốc, subdomain, wildcard và redirect behavior. Cho phép `*.example.com` có thể mở rộng đến nhiều subdomain do các nhóm khác nhau quản lý. Cần kiểm tra domain ownership và phân loại subdomain có thể được tenant hoặc nhà cung cấp bên thứ ba tạo.

Không chỉ so khớp chuỗi bằng `endsWith` hoặc `contains`. Parse hostname theo quy tắc URL, chuẩn hóa chữ hoa/thường và dấu chấm cuối, xử lý IDN/Punycode, rồi so sánh theo ranh giới label. Ví dụ `trusted.example.evil.test` không thuộc `trusted.example`.

### 5.2. IP/CIDR allowlist

IP allowlist có thể phù hợp với dịch vụ có dải địa chỉ ổn định. Cần tính cả IPv4 và IPv6, địa chỉ public/private, NAT và thay đổi prefix của nhà cung cấp. Tránh chỉ bảo vệ IPv4 trong khi workload có route IPv6 ra ngoài.

Danh sách IP cần có owner, nguồn cập nhật và thời điểm hết hiệu lực. Dải IP rộng có thể bao gồm nhiều dịch vụ không liên quan; cần xác minh phạm vi thực tế trước khi cho phép.

### 5.3. Policy theo workload identity

Hai workload trong cùng subnet không nhất thiết cần cùng quyền outbound. Có thể áp dụng policy theo service account, pod label được kiểm soát, workload identity hoặc principal ở proxy. Điều này giảm phạm vi ảnh hưởng khi một workload bị chiếm quyền.

Không dựa hoàn toàn vào label do người dùng hoặc pipeline không tin cậy có thể tự đặt. Cần bảo vệ quyền sửa manifest, namespace, service account và policy binding.

## 6. Proxy và egress gateway

Forward proxy hoặc egress gateway có thể thực thi chính sách destination, xác thực workload, giới hạn request và ghi log. Nó cũng có thể hỗ trợ TLS inspection theo chính sách và yêu cầu pháp lý, nhưng inspection cần cân nhắc quyền riêng tư, certificate pinning và dữ liệu nhạy cảm.

Các kiểm soát cần có:

- Chỉ workload được phép mới có thể sử dụng proxy.
- Proxy xác thực principal hoặc nhận identity assertion từ lớp đáng tin cậy.
- Policy áp dụng theo FQDN, port, protocol, category và workload.
- Chặn CONNECT hoặc tunnel đến destination/port không được phép.
- Giới hạn request size, response size, timeout, connection count và bandwidth.
- Ghi log source identity, destination, protocol, byte count, policy result và correlation ID.
- Bảo vệ proxy management API và policy store.
- Có HA, capacity planning và quy trình xử lý khi proxy không khả dụng.
- Không cho phép fallback direct egress ngoài policy.

### 6.1. Proxy environment variables

Nhiều công cụ sử dụng `HTTP_PROXY`, `HTTPS_PROXY` và `NO_PROXY` hoặc biến tương đương. Cần xác định tiến trình nào đọc các biến này và giá trị được cung cấp từ đâu. Nếu attacker có thể sửa proxy setting, họ có thể chuyển traffic qua máy chủ do họ kiểm soát hoặc bỏ qua proxy bằng `NO_PROXY`.

Không đặt credential proxy trong biến hoặc command line nếu có nguy cơ bị lộ qua process listing, log hoặc crash dump. Dùng cơ chế secret phù hợp và giới hạn quyền đọc.

### 6.2. TLS inspection và certificate pinning

TLS inspection có thể cho proxy quan sát nội dung sau khi giải mã, nhưng làm thay đổi mô hình trust và tạo điểm có thể truy cập dữ liệu nhạy cảm. Cần có CA inspection được quản lý, giới hạn loại traffic, bảo vệ private key và xác định ngoại lệ cho dịch vụ yêu cầu end-to-end TLS.

Certificate pinning ở client có thể làm proxy inspection thất bại hoặc khiến kết nối bị chặn. Không nên vô hiệu hóa kiểm tra chứng thư để khắc phục nhanh; cần thiết kế policy và trust path phù hợp.

## 7. SSRF và outbound request do ứng dụng tạo

Server-side request forgery xảy ra khi ứng dụng gửi request đến destination mà attacker có thể tác động, thường thông qua URL, hostname, webhook, import URL, image fetch hoặc callback. Tác động phụ thuộc quyền mạng của server.

SSRF có thể cho phép truy cập:

- Loopback hoặc service chỉ lắng nghe trên localhost.
- Mạng private, subnet nội bộ hoặc service management.
- Cloud metadata endpoint cung cấp thông tin workload hoặc credential.
- Control plane, admin API, database hoặc dashboard nội bộ.
- Dịch vụ của tenant khác hoặc endpoint của nhà cung cấp.
- Destination công khai dùng để đưa dữ liệu ra ngoài hoặc gây tải.

### 7.1. Bảo vệ tại ứng dụng

Nếu nghiệp vụ cần URL do người dùng cung cấp:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Parse URL bằng thư viện chuẩn; từ chối URL không hợp lệ hoặc có userinfo không cần thiết.
- Áp dụng allowlist hostname hoặc destination đã được xác minh.
- Resolve DNS và kiểm tra mọi địa chỉ trả về theo policy; tính cả IPv4 và IPv6.
- Chặn loopback, link-local, private, multicast, unspecified và metadata ranges theo threat model.
- Kiểm tra lại đích sau redirect hoặc tắt redirect nếu không cần.
- Không gửi credential, cookie hoặc header nội bộ sang destination khác.
- Giới hạn port, timeout, số redirect, response size và content type.
- Dùng egress proxy/network policy như lớp kiểm soát độc lập.

Chỉ kiểm tra chuỗi URL lúc người dùng lưu cấu hình là chưa đủ. DNS có thể đổi, redirect có thể trỏ đến host khác và địa chỉ có thể được biểu diễn theo nhiều dạng. Cần xác minh ở thời điểm kết nối.

### 7.2. Cloud metadata endpoint

Cloud metadata service có thể cung cấp thông tin instance, identity hoặc credential cho workload. Nếu ứng dụng có SSRF và metadata endpoint có thể truy cập từ workload, attacker có thể tìm cách lấy dữ liệu nhạy cảm hoặc credential theo quyền của instance.

Biện pháp bảo vệ gồm:

- Dùng metadata service phiên bản/bảo vệ mới nhất do cloud provider hỗ trợ, ví dụ yêu cầu session token hoặc cơ chế tương đương.
- Giới hạn quyền instance/workload role theo least privilege.
- Chặn truy cập metadata từ workload không cần dùng nó bằng host firewall, network policy hoặc proxy policy phù hợp.
- Không cấp credential dài hạn hoặc quyền quản trị rộng cho instance profile.
- Tránh cho ứng dụng fetch URL tùy ý từ server có thể truy cập metadata.
- Theo dõi truy cập metadata bất thường và hành vi sử dụng credential sau đó.

Không nên dựa duy nhất vào việc chặn một địa chỉ IPv4 metadata. Cần kiểm tra cả cơ chế metadata của nền tảng, IPv6 nếu có, route thực tế và khả năng truy cập từ namespace/container.

## 8. Egress và nguy cơ rò rỉ dữ liệu

Outbound là đường dữ liệu rời khỏi hệ thống. Một workload có thể gửi dữ liệu qua HTTPS, DNS, email, object storage, webhook, telemetry hoặc dịch vụ được phép nhưng bị lạm dụng.

Để giảm rủi ro exfiltration:

- Phân loại dữ liệu và xác định service nào có quyền gửi từng loại dữ liệu.
- Giới hạn destination theo mục đích và owner.
- Dùng workload identity và credential scope hẹp.
- Áp dụng DLP hoặc kiểm tra dữ liệu tại điểm phù hợp với yêu cầu tổ chức.
- Giới hạn lượng dữ liệu, tốc độ, số kết nối và loại file khi cần.
- Giám sát destination mới, volume bất thường và pattern truyền dữ liệu khác baseline.
- Không gửi secret hoặc dữ liệu nhạy cảm vào telemetry, error tracking hoặc webhook nếu không cần.
- Kiểm tra redirect và third-party SDK để tránh chuyển dữ liệu ngoài dự kiến.

Không phải mọi traffic lớn hoặc destination mới đều là exfiltration. Cần đối chiếu owner, deployment, change record và hành vi nghiệp vụ trước khi kết luận. DLP và network telemetry bổ sung cho nhau; mã hóa TLS khiến việc kiểm tra payload ở mạng có giới hạn nếu không có điểm kiểm soát phù hợp.

## 9. Kênh điều khiển và kết nối bất thường

Một tiến trình bị xâm nhập có thể cố thiết lập kết nối định kỳ đến destination bên ngoài để nhận lệnh hoặc gửi trạng thái. Không nên dựa vào việc “chỉ cho phép HTTPS” để kết luận traffic outbound an toàn: nhiều giao thức ứng dụng có thể chạy qua TLS.

Các tín hiệu cần theo dõi:

- Kết nối định kỳ đến domain hoặc IP mới, không có owner.
- Destination có tuổi domain mới, reputation bất thường hoặc thay đổi DNS đột ngột.
- Workload kết nối đến nhiều ASN/quốc gia không phù hợp chức năng.
- DNS query có pattern hoặc volume khác baseline.
- Kết nối đến port hiếm, protocol không được khai báo hoặc tunnel bất thường.
- Process vốn không cần Internet lại tạo outbound connection.
- Lượng upload tăng mạnh hoặc tỷ lệ upload/download thay đổi bất thường.
- Retry hoặc beacon pattern lặp lại sau khoảng thời gian đều đặn.

Các tín hiệu này là đầu mối điều tra, không tự chứng minh compromise. Hãy liên kết network flow với process, pod, service account, image digest, deployment và change record để xác định nguồn.

## 10. DNS egress và các đường bypass

DNS vừa là dịch vụ thiết yếu vừa là một kênh có thể bị lạm dụng. Nếu workload được phép truy vấn resolver tùy ý, nó có thể bỏ qua DNS policy tập trung hoặc dùng DNS tunneling để trao đổi dữ liệu.

Kiểm soát:

- Chỉ cho phép workload truy vấn resolver được phê duyệt.
- Giới hạn DNS outbound TCP/UDP 53 theo kiến trúc; quản lý DoT/DoH nếu tổ chức cần kiểm soát resolver.
- Theo dõi domain mới, NXDOMAIN, query volume, độ dài label và entropy bất thường.
- Bảo vệ DNS forwarding, resolver config và quyền thay đổi zone.
- Áp dụng DNS filtering theo threat intelligence và policy đã review.
- Kiểm tra ứng dụng không dùng resolver hardcoded hoặc DoH riêng để bypass policy ngoài dự kiến.

Không chặn DoH/DoT một cách mù quáng nếu ứng dụng hoặc hệ điều hành cần chúng theo policy. Hãy xác định resolver được phép, phương thức mã hóa, logging và tác động đến privacy trước khi triển khai.

## 11. Egress trong cloud

Cloud network có nhiều thành phần điều khiển outbound: route table, internet gateway, NAT gateway, firewall, security group, network ACL, private endpoint và service endpoint. Một cấu hình sai ở một lớp có thể mở đường đi ngoài dự kiến.

### 11.1. VPC/VNet và subnet

Xác định subnet public/private, default route, NAT, internet gateway và route propagation. Workload không cần inbound public vẫn có thể có outbound Internet qua NAT. “Private subnet” không tự động có nghĩa không thể truy cập Internet.

### 11.2. Security group và network ACL

Security group thường có stateful behavior và áp dụng cho network interface hoặc workload theo cloud provider; network ACL có thể stateless và áp dụng ở subnet. Cần hiểu thứ tự và phạm vi thực tế của từng lớp. Không giả định một rule ở security group bảo vệ mọi đường đi nếu route hoặc policy khác cho phép traffic.

### 11.3. NAT gateway

NAT cho phép workload private khởi tạo kết nối đến đích bên ngoài mà không cần địa chỉ public trực tiếp. NAT không tự thực thi allowlist theo hostname và không thay thế egress firewall. Cần theo dõi flow log, quota, route và destination.

### 11.4. Private endpoint và service endpoint

Private endpoint có thể giữ traffic đến dịch vụ cloud trong mạng riêng. Cần giới hạn principal, subnet và DNS mapping; nếu endpoint tồn tại nhưng policy dịch vụ cho phép public access, dữ liệu vẫn có thể bị truy cập qua đường khác. Kiểm tra cả network path lẫn resource policy.

### 11.5. Cloud firewall và centralized inspection

Firewall tập trung có thể áp dụng FQDN, application protocol và threat policy. Cần kiểm tra HA, route symmetry, logging, TLS inspection và hành vi khi firewall không khả dụng. Tránh fail-open ngoài ý muốn.

## 12. Egress trong container và Kubernetes

Container và pod có thể có outbound qua node, CNI, NAT, service mesh hoặc egress gateway. Network policy chỉ có hiệu lực nếu CNI hỗ trợ và policy được áp dụng đúng namespace/pod.

### 12.1. Kubernetes NetworkPolicy

Có thể dùng default-deny egress rồi mở các luồng DNS, service nội bộ và destination cần thiết. Cần nhớ:

- NetworkPolicy thường áp dụng theo pod/namespace selector và port/protocol, không phải lúc nào cũng hỗ trợ FQDN allowlist.
- DNS cần được cho phép đến resolver được chỉ định; nếu không, ứng dụng có thể lỗi hoặc tìm đường resolver khác.
- Host network, node-level process và traffic từ node có thể nằm ngoài phạm vi policy pod thông thường.
- CNI implementation quyết định hành vi thực tế; cần kiểm tra và test trên nền tảng đang dùng.
- Policy chồng lấn cần được hiểu đúng theo semantics của CNI.

### 12.2. Egress gateway và service mesh

Service mesh có thể định tuyến outbound qua egress gateway để áp dụng identity, TLS và logging. Cần xác minh pod không thể đi thẳng ra ngoài bằng route khác, sidecar không bị bypass và policy gateway khớp với service identity.

Nếu dùng FQDN-based service entry, cần kiểm tra DNS refresh, IP rotation, SNI và redirect. Một service entry không nên tự động trở thành quyền kết nối đến mọi IP mà hostname có thể phân giải nếu policy cần chặn private hoặc link-local ranges.

### 12.3. Image pull và package retrieval

Image pull thường do node hoặc runtime thực hiện, không nhất thiết đi theo egress policy của pod. Tách luồng registry access khỏi runtime egress, dùng registry mirror/private registry khi phù hợp, pin image digest và kiểm tra nguồn artifact. Không cấp cho mọi workload quyền kết nối tới mọi package repository.

## 13. Egress của CI/CD và software supply chain

Build agent và deployment pipeline thường cần truy cập source control, package registry, artifact store, container registry, cloud API và signing service. Nếu runner có outbound rộng, một build bị xâm nhập có thể đưa source, secret hoặc artifact ra ngoài.

Kiểm soát:

- Tách runner theo mức độ tin cậy và dự án; không dùng chung runner đặc quyền cho code không tin cậy.
- Allowlist SCM, package registry, artifact store và cloud endpoint cần thiết.
- Dùng token ngắn hạn, scope hẹp và workload identity.
- Pin dependency, verify checksum/signature và ưu tiên registry mirror được quản lý.
- Không cho build script tùy ý truy cập metadata service hoặc management network.
- Tách egress của job pull request không tin cậy khỏi job phát hành production.
- Ghi log destination, principal, job ID và artifact reference.
- Kiểm tra package manager, plugin và script lifecycle có tạo outbound không khai báo.

## 14. Egress và webhook/integration do tenant cấu hình

Webhook và integration là luồng outbound quan trọng trong SaaS. Tenant có thể nhập URL để nhận sự kiện, nhưng worker gửi request thường có quyền mạng lớn hơn trình duyệt của tenant.

Thiết kế an toàn:

- Người cấu hình phải có quyền quản lý integration của đúng tenant.
- Xác minh destination và mục đích trước khi kích hoạt.
- Chỉ cho phép HTTPS và port theo policy.
- Chặn loopback, private, link-local, metadata và destination nội bộ ngoài allowlist.
- Resolve DNS và kiểm tra đích tại thời điểm gửi; kiểm tra lại sau redirect hoặc tắt redirect.
- Không gửi cookie, authorization header nội bộ hoặc secret không thuộc integration.
- Dùng signing secret riêng cho tenant và quản lý rotation.
- Giới hạn timeout, response size, retry, concurrency và số lần giao lại.
- Có thể pause/revoke integration và audit mọi thay đổi.

Không dùng URL webhook làm bằng chứng rằng tenant có quyền trên host đích. Nếu nghiệp vụ yêu cầu callback đến domain của tenant, cần quy trình domain verification phù hợp và vẫn áp dụng kiểm tra network destination tại thời điểm gửi.

## 15. Bảo vệ credential và identity khi outbound

Kết nối outbound thường mang credential như OAuth access token, API key, client certificate hoặc cloud workload identity. Credential cần được gắn với đúng destination và quyền cần thiết.

Nguyên tắc:

- Không gửi credential cho host khác chỉ vì có redirect.
- Giới hạn token theo audience, scope, thời hạn và resource server.
- Dùng mTLS hoặc workload identity khi phù hợp thay cho secret dài hạn.
- Không đặt credential trong URL query string.
- Không log Authorization header, cookie, private key hoặc query chứa secret.
- Xoay vòng credential và thu hồi khi destination hoặc owner thay đổi.
- Phân biệt credential của ứng dụng với credential của proxy hoặc service mesh.
- Kiểm tra TLS certificate và hostname của destination; không tắt verification để vượt lỗi.

Nếu proxy thực hiện TLS termination hoặc inspection, cần xác định proxy có nhìn thấy credential nào và ai có thể truy cập log hoặc nội dung đã giải mã. Bảo vệ proxy như một hệ thống xử lý dữ liệu nhạy cảm.

## 16. Kiểm soát tài nguyên và giới hạn outbound

Outbound không chỉ là vấn đề destination. Một workload có thể kết nối đúng host nhưng tạo quá nhiều request, mở quá nhiều socket hoặc gửi/nhận payload lớn.

Áp dụng giới hạn phù hợp:

- Connection timeout, request timeout và overall deadline.
- Số kết nối đồng thời và connection pool size.
- Rate limit theo workload, tenant, destination và API credential.
- Giới hạn upload/download size và response body.
- Retry có backoff, jitter và maximum attempts.
- Circuit breaker và backpressure khi destination lỗi.
- Quota theo chi phí dịch vụ và dung lượng truyền.
- Hủy request khi job hoặc caller đã bị hủy.

Retry không kiểm soát có thể khuếch đại sự cố của đối tác hoặc làm cạn tài nguyên nội bộ. Đặt giới hạn và quan sát lỗi theo destination để tránh retry storm.

## 17. Monitoring và network telemetry

Để phát hiện egress bất thường, cần kết hợp nhiều lớp telemetry:

- VPC/VNet flow logs hoặc network flow records.
- Firewall, proxy, NAT và egress gateway logs.
- DNS query logs và resolver telemetry.
- Endpoint detection hoặc process-to-network telemetry.
- Kubernetes/CNI network policy logs.
- Service mesh access logs và workload identity.
- Cloud audit log cho route, firewall, security group và endpoint changes.
- Application logs có destination reference, request ID và kết quả, đã loại bỏ secret.

Các trường hữu ích gồm source workload, principal, namespace, pod/VM ID, source IP/port, destination FQDN/IP/port, protocol, bytes sent/received, action, policy ID, timestamp, process hoặc job reference và deployment version.

### 17.1. Baseline và anomaly detection

Thiết lập baseline theo workload: destination thường dùng, port, thời gian, volume, tần suất và tỷ lệ upload/download. Cảnh báo khi workload tạo kết nối mới, kết nối đến destination không có owner, volume tăng đột biến hoặc DNS pattern bất thường.

Baseline cần được cập nhật qua change management. Không tự động coi mọi destination mới là độc hại; xác minh release, dependency update, thay đổi nhà cung cấp và maintenance window trước khi kết luận.

### 17.2. Bảo vệ log

Log egress có thể tiết lộ hostname nội bộ, IP, tenant, endpoint và metadata người dùng. Giới hạn quyền truy cập, retention và nội dung log theo mục đích. Không lưu URL query, body, authorization header hoặc token nguyên dạng nếu có thể chứa dữ liệu nhạy cảm.

## 18. Ứng phó sự cố egress

Khi phát hiện outbound bất thường, cần xác định nguồn và giới hạn đường đi mà không làm mất bằng chứng quan trọng.

Quy trình tham khảo:

1. Xác định source workload, principal, process, deployment, destination và khoảng thời gian.
2. Đối chiếu egress inventory, change record và owner để phân biệt traffic hợp lệ với bất thường.
3. Đánh giá dữ liệu có thể đã gửi đi, credential có thể đã được sử dụng và tài nguyên nội bộ có thể đã bị truy cập.
4. Cô lập workload hoặc chặn destination theo quy trình ứng phó; cân nhắc ảnh hưởng dịch vụ.
5. Thu hồi credential, token hoặc certificate có nguy cơ bị lộ.
6. Bảo toàn flow log, DNS, proxy, endpoint và cloud audit log.
7. Xác minh không có đường egress bypass qua IPv6, direct route, proxy khác hoặc protocol khác.
8. Khôi phục theo image/config đã xác minh và kiểm tra lại egress policy.
9. Cập nhật inventory, detection rule, owner và bài học sau sự cố.

Nếu nghi ngờ exfiltration, phối hợp incident response, privacy và data owner để xác định dữ liệu, người nhận và nghĩa vụ thông báo. Không xóa log hoặc tắt telemetry trước khi bảo toàn bằng chứng theo quy trình.

## 19. Kiểm thử egress path có kiểm soát

Kiểm thử cần xác định rõ source workload, network, destination, protocol, thời gian, tài khoản thử nghiệm và giới hạn traffic. Không quét Internet, gửi dữ liệu nhạy cảm ra ngoài hoặc thử truy cập metadata/control plane production nếu chưa có ủy quyền và môi trường kiểm thử phù hợp.

Quy trình tham khảo:

1. **Xác nhận scope:** ghi source, destination allowlist, subnet/namespace, proxy, firewall và môi trường.
2. **Thu thập cấu hình:** đọc route, security group, network ACL, NAT, proxy, DNS và NetworkPolicy.
3. **Xác minh đường đi:** dùng flow log hoặc trace để xác nhận request thực tế đi qua lớp kiểm soát dự kiến.
4. **Kiểm tra allow case:** xác nhận workload gọi được destination cần thiết qua đúng proxy/private endpoint.
5. **Kiểm tra deny case:** dùng destination thử nghiệm được kiểm soát để xác nhận host/port/protocol không được phép bị chặn.
6. **Kiểm tra DNS:** xác minh resolver được dùng, xử lý IPv4/IPv6 và hành vi khi DNS record thay đổi theo test plan.
7. **Kiểm tra proxy failure:** xác minh khi proxy lỗi, workload không tự fallback sang direct egress ngoài policy.
8. **Review SSRF defense:** dùng mock destination trong staging để kiểm tra URL validation, redirect, DNS resolution và metadata blocking.
9. **Kiểm tra cloud/container:** xác minh network policy, host route, node egress và private endpoint theo nền tảng.
10. **Kiểm tra telemetry:** xác nhận allow/deny event có source identity, destination và policy ID.
11. **Retest:** kiểm tra lại sau thay đổi và xác nhận không có đường bypass mới.

Ưu tiên review cấu hình, test harness, mock endpoint và staging network. Không cần gửi request đến địa chỉ metadata thật hoặc thử truy cập tài nguyên không thuộc scope để chứng minh policy. Với kiểm tra deny, dùng endpoint thử nghiệm do tổ chức kiểm soát và không tạo tải gây ảnh hưởng dịch vụ.

## 20. Ghi nhận phát hiện và ưu tiên xử lý

Một finding egress cần nêu source workload, principal, destination, protocol/port, đường đi, policy áp dụng, bằng chứng và tác động. Không đưa token hoặc payload nhạy cảm vào báo cáo.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Workload có direct Internet egress ngoài policy | SSRF, exfiltration hoặc C2 bypass | Default-deny và bắt buộc proxy/egress gateway |
| Allowlist domain dùng wildcard quá rộng | Kết nối đến subdomain ngoài kiểm soát | Thu hẹp domain và xác minh ownership |
| SSRF không kiểm tra DNS/redirect | Truy cập private hoặc metadata endpoint | Validate tại thời điểm kết nối và chặn network layer |
| Metadata service truy cập từ workload không cần thiết | Rò rỉ credential/identity | Chặn route, giảm IAM role và dùng metadata protection |
| Proxy failure cho phép direct fallback | Bỏ qua logging và destination policy | Fail closed hoặc route dự phòng có cùng policy |
| IPv6 không có egress control | Bypass rule IPv4 | Inventory và áp dụng policy IPv6 tương đương |
| CI runner outbound quá rộng | Exfiltrate source/secret hoặc tải dependency độc hại | Tách runner và allowlist registry/service |
| Tenant webhook không kiểm tra destination | SSRF hoặc gửi dữ liệu ngoài dự kiến | Domain verification, DNS/redirect validation và egress policy |
| Không có flow/DNS log | Khó phát hiện và điều tra | Bật telemetry tối thiểu và gán owner |

Ưu tiên theo quyền của workload, dữ liệu có thể gửi, khả năng tiếp cận metadata/control plane, phạm vi mạng và khả năng bypass. Một workload có quyền đọc dữ liệu nhạy cảm nhưng outbound mở rộng có thể tạo rủi ro lớn ngay cả khi inbound được bảo vệ tốt.

## 21. Ví dụ: egress policy cho nền tảng SaaS

Giả sử nền tảng SaaS có ba loại workload: API backend, document worker và CI runner.

| Workload | Outbound cần thiết | Kiểm soát đề xuất |
|---|---|---|
| API backend | Payment API, identity provider, internal services | FQDN allowlist qua egress proxy; private path đến dịch vụ nội bộ; token audience hẹp |
| Document worker | Object storage, malware scanner, conversion service | Không có direct Internet chung; private endpoint; sandbox và quota |
| CI runner | Source control, package registry, artifact store | Runner riêng theo trust level; allowlist; token ngắn hạn; pin artifact |

Một tenant có thể cấu hình webhook cho API backend. Server kiểm tra quyền quản lý integration, xác minh domain và lưu cấu hình có version. Khi worker gửi sự kiện, proxy kiểm tra destination theo policy, DNS được resolve lại theo thời điểm sử dụng, redirect bị tắt hoặc kiểm tra lại, và header nội bộ không được chuyển tiếp. Flow log ghi tenant reference, workload identity và destination đã chuẩn hóa.

Trong review, nhóm phát hiện document worker có IPv6 route trực tiếp dù IPv4 đi qua proxy. Họ đưa IPv6 vào inventory, áp dụng policy tương đương và kiểm tra bằng endpoint thử nghiệm. Nhóm cũng xác minh proxy không khả dụng thì worker không tự chuyển sang đường Internet trực tiếp. Sau thay đổi, họ đối chiếu flow log, DNS log và application telemetry để xác nhận mọi luồng cần thiết vẫn hoạt động.

## 22. Theo dõi thay đổi egress path

Egress surface thay đổi khi thêm service, dependency, cloud resource, SaaS integration, DNS record, proxy, route hoặc network policy. Mọi thay đổi cần có owner và lý do.

Nên theo dõi:

- Destination, port hoặc protocol mới.
- Workload mới có direct egress hoặc public IP.
- Route table, NAT, firewall, security group hoặc NetworkPolicy thay đổi.
- DNS resolver, forwarding rule, DoH/DoT hoặc domain allowlist thay đổi.
- Proxy bypass, `NO_PROXY` hoặc fallback behavior thay đổi.
- Tenant webhook, callback hoặc integration endpoint mới.
- IAM/workload role được cấp thêm quyền truy cập cloud service.
- Private endpoint, peering hoặc service mesh egress route mới.
- CI runner hoặc package registry thay đổi.
- Egress volume, destination pattern hoặc DNS behavior khác baseline.

Có thể đưa egress policy và cloud network diff vào CI/CD hoặc policy-as-code. Thay đổi mở rộng destination hoặc bỏ qua proxy cần review bổ sung. Với ngoại lệ khẩn cấp, đặt thời hạn, owner và tự động cảnh báo trước khi hết hạn.

Chỉ số hữu ích:

- Tỷ lệ workload có egress inventory và owner.
- Số workload có direct Internet egress ngoài baseline.
- Số destination không có owner hoặc purpose.
- Số rule `0.0.0.0/0` hoặc `::/0` chưa có justification.
- Tỷ lệ outbound đi qua proxy/egress gateway theo policy.
- Số lần proxy bypass hoặc deny event bất thường.
- Số request bị chặn do SSRF/destination policy.
- Số truy cập metadata từ workload không cần thiết.
- Độ trễ phát hiện và xử lý egress anomaly.

## 23. Những hiểu lầm thường gặp

- **“Private subnet không có Internet egress.”** Private subnet có thể đi ra Internet qua NAT hoặc proxy.
- **“Chỉ cần firewall inbound.”** Workload bị xâm nhập vẫn có thể dùng outbound để truy cập nội bộ hoặc gửi dữ liệu ra ngoài.
- **“Chỉ cho phép HTTPS là đủ.”** HTTPS có thể mang API, tunnel hoặc dữ liệu exfiltration; cần kiểm soát identity, destination và hành vi.
- **“Allowlist hostname lúc lưu cấu hình là đủ.”** DNS và redirect có thể thay đổi; cần kiểm tra tại thời điểm kết nối.
- **“Proxy luôn được sử dụng nếu có biến môi trường.”** Tiến trình có thể bỏ qua proxy hoặc dùng đường direct/IPv6 khác.
- **“NAT gateway là egress firewall.”** NAT chuyển đổi địa chỉ; nó không tự áp dụng allowlist theo mục đích hoặc hostname.
- **“mTLS nghĩa là outbound an toàn.”** mTLS xác thực hai phía nhưng không quyết định dữ liệu nào được gửi và quyền ứng dụng.
- **“Chặn metadata IPv4 là đủ.”** Cần kiểm tra cơ chế metadata và mọi đường IPv4/IPv6 theo nền tảng.
- **“NetworkPolicy Kubernetes luôn chặn mọi đường egress.”** Host network, node traffic và khả năng CNI có thể nằm ngoài policy pod thông thường.
- **“Traffic đến domain quen thuộc luôn hợp lệ.”** Domain có thể bị chiếm, thay đổi DNS hoặc phục vụ nhiều tenant; cần theo dõi và xác minh.

## 24. Checklist egress path review

- [ ] Đã lập inventory source workload, principal, destination, port, protocol và purpose chưa?
- [ ] Đã xác định DNS resolver, route, firewall, NAT, proxy và egress gateway thực tế chưa?
- [ ] Workload có default-deny hoặc least-privilege egress phù hợp không?
- [ ] Allowlist FQDN/IP có chính xác, có owner và xử lý wildcard/IPv6 không?
- [ ] DNS resolution, redirect và DNS rebinding có được kiểm soát ở thời điểm kết nối không?
- [ ] SSRF defense có chặn loopback, private, link-local, metadata và control plane không?
- [ ] Cloud metadata access có bị giới hạn và workload IAM role có least privilege không?
- [ ] Proxy failure có thể làm workload fallback sang direct egress không?
- [ ] `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` và resolver config có được bảo vệ không?
- [ ] TLS, destination identity và credential forwarding có được xác minh không?
- [ ] Dữ liệu nhạy cảm outbound có policy, DLP hoặc telemetry phù hợp không?
- [ ] Cloud route, NAT, security group, private endpoint và firewall có được review không?
- [ ] Kubernetes NetworkPolicy/CNI, host network và service mesh egress đã được xác minh chưa?
- [ ] CI/CD runner và package retrieval có egress scope riêng không?
- [ ] Webhook/tenant integration có domain verification, redirect control và quota không?
- [ ] Connection timeout, retry, bandwidth và concurrency có giới hạn không?
- [ ] Flow log, DNS log, proxy log và process-to-network telemetry có owner không?
- [ ] Kiểm thử allow/deny, proxy failure và bypass dùng môi trường/đích thử nghiệm được phê duyệt chưa?
- [ ] Thay đổi egress policy có version, approval, expiry và rollback không?

## Kết luận

Egress path xác định workload có thể kết nối đến đâu, qua giao thức nào và dữ liệu nào có thể rời khỏi hệ thống. Khi lập inventory theo source identity và destination, áp dụng allowlist cùng default-deny, kiểm soát DNS/proxy/redirect, giảm quyền truy cập metadata, cách ly workload, bảo vệ credential và giám sát flow thực tế, đội ngũ có thể giảm nguy cơ SSRF, data exfiltration, command-channel traffic và di chuyển ngang qua các kết nối outbound.
