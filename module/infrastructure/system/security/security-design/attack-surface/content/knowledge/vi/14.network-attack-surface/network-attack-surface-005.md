# DNS resolver

DNS (Domain Name System) giúp ứng dụng tìm địa chỉ IP và các thông tin dịch vụ từ tên miền. Khi người dùng mở một website hoặc một workload gọi API, thiết bị thường gửi truy vấn tới một DNS resolver để tìm câu trả lời. Resolver có thể trả kết quả từ cache, hỏi các máy chủ DNS khác hoặc chuyển truy vấn tới một forwarder được cấu hình.

**DNS resolver** là thành phần nhận truy vấn DNS từ client hoặc workload, tìm câu trả lời bằng cách sử dụng cache, truy vấn các máy chủ DNS có thẩm quyền hoặc chuyển tiếp truy vấn tới resolver khác. Resolver là một phần quan trọng của network attack surface vì nó ảnh hưởng đến nơi ứng dụng kết nối, dữ liệu tên miền được tiết lộ, cách phân tách mạng nội bộ và khả năng truy cập dịch vụ.

Một resolver cấu hình sai có thể cho phép truy vấn đệ quy từ Internet, bị lợi dụng để khuếch đại lưu lượng, làm lộ tên miền nội bộ, trả kết quả sai do cache poisoning hoặc giúp một yêu cầu SSRF tiếp cận địa chỉ mạng không mong muốn. Vì vậy, cần quản lý resolver như một dịch vụ hạ tầng có owner, chính sách truy cập, logging, giám sát và quy trình thay đổi rõ ràng.

## 1. Vai trò của DNS resolver

DNS là hệ thống phân tán dùng để ánh xạ tên miền và các tên dịch vụ sang dữ liệu như địa chỉ IPv4, IPv6, máy chủ mail hoặc thông tin dịch vụ. Resolver giúp client không cần tự truy vấn toàn bộ hệ thống DNS.

Các loại thành phần thường gặp:

- **Stub resolver:** thành phần trên máy trạm hoặc hệ điều hành nhận yêu cầu từ ứng dụng và gửi truy vấn tới recursive resolver được cấu hình.
- **Recursive resolver:** nhận truy vấn từ client, tìm câu trả lời thay cho client bằng cách dùng cache và truy vấn các máy chủ DNS khác.
- **Forwarder:** resolver chuyển truy vấn tới một resolver upstream đã chỉ định thay vì tự thực hiện toàn bộ quá trình phân giải.
- **Authoritative DNS server:** máy chủ có thẩm quyền trả lời cho một zone cụ thể. Nó cung cấp dữ liệu DNS đã được quản lý cho zone đó.
- **Caching resolver:** lưu câu trả lời trong thời gian TTL để giảm độ trễ và số truy vấn upstream.

Một hệ thống có thể kết hợp nhiều vai trò. Ví dụ, workload gửi truy vấn tới resolver nội bộ của VPC; resolver nội bộ chuyển tiếp một số zone tới DNS doanh nghiệp và các truy vấn Internet tới upstream resolver.

### 1.1. Resolver khác authoritative server

Authoritative server trả lời dữ liệu có thẩm quyền cho zone mà nó quản lý. Recursive resolver tìm câu trả lời cho client và thường không phải nguồn gốc dữ liệu của zone.

Không nên mở recursion trên máy chủ authoritative công khai nếu không có nhu cầu và thiết kế riêng. Một authoritative server công khai thường chỉ cần trả lời các truy vấn cho zone của mình; recursive resolver nội bộ nên được giới hạn cho client được phép.

### 1.2. DNS không chỉ trả về địa chỉ IP

Resolver có thể xử lý nhiều loại record:

- A và AAAA: địa chỉ IPv4 và IPv6.
- CNAME: bí danh trỏ tới tên khác.
- MX: máy chủ nhận thư.
- NS: máy chủ tên của zone.
- TXT: dữ liệu văn bản, có thể phục vụ xác minh và chính sách email.
- SRV: thông tin dịch vụ và cổng.
- PTR: tra cứu ngược địa chỉ.
- CAA: chính sách tổ chức được phép cấp chứng thư cho tên miền.
- HTTPS/SVCB: thông tin kết nối dịch vụ và endpoint theo khả năng hỗ trợ.

Một truy vấn DNS có thể tiết lộ tên service, môi trường, nhà cung cấp hoặc cấu trúc nội bộ ngay cả khi không trả về địa chỉ IP nhạy cảm.

## 2. Luồng phân giải DNS

Một luồng phổ biến bắt đầu từ ứng dụng, đi qua stub resolver và recursive resolver:

~~~mermaid
sequenceDiagram
  participant App as Ứng dụng
  participant Stub as Stub resolver
  participant Rec as Recursive resolver
  participant Root as Root DNS
  participant TLD as TLD DNS
  participant Auth as Authoritative DNS
  App->>Stub: Yêu cầu phân giải tên
  Stub->>Rec: DNS query
  alt Cache còn hiệu lực
    Rec-->>Stub: Trả câu trả lời từ cache
  else Cache miss
    Rec->>Root: Hỏi root
    Root-->>Rec: Referral tới TLD
    Rec->>TLD: Hỏi TLD
    TLD-->>Rec: Referral tới authoritative
    Rec->>Auth: Hỏi authoritative
    Auth-->>Rec: Câu trả lời có thẩm quyền
    Rec->>Rec: Cache theo TTL và policy
    Rec-->>Stub: Trả câu trả lời
  end
  Stub-->>App: Trả kết quả phân giải
~~~

Luồng thực tế có thể khác khi dùng forwarder, DNS nội bộ, split-horizon DNS, DoT hoặc DoH. Ứng dụng cũng có thể dùng thư viện resolver riêng hoặc kết nối tới DNS-over-HTTPS endpoint thay vì dùng resolver hệ điều hành.

### 2.1. Cache và TTL

Resolver lưu câu trả lời theo TTL (Time to Live). Cache giúp giảm độ trễ và giảm tải cho authoritative server, nhưng cũng tạo ra trạng thái cần quản lý.

Các điểm cần hiểu:

- Câu trả lời chỉ nên được sử dụng trong thời gian TTL còn hiệu lực, theo quy tắc của resolver.
- TTL thấp có thể làm tăng truy vấn upstream và độ trễ khi upstream chậm.
- TTL cao có thể kéo dài thời gian một thay đổi DNS được nhìn thấy ở client.
- Negative caching có thể lưu kết quả không tồn tại trong thời gian được xác định.
- Một số resolver có cơ chế serve-stale để trả dữ liệu cache cũ khi upstream tạm thời không sẵn sàng; cần hiểu policy và giới hạn của nó.

Không nên dùng DNS TTL như cơ chế thu hồi quyền truy cập duy nhất. DNS cache có thể tồn tại ở nhiều lớp và không thay thế kiểm tra danh tính, authorization hoặc chính sách kết nối.

### 2.2. UDP và TCP

DNS thường dùng UDP cổng 53 cho truy vấn thông thường, nhưng TCP cũng cần thiết, ví dụ khi phản hồi bị truncate hoặc trong một số hoạt động truyền dữ liệu DNS. DNS-over-TLS thường dùng TCP cổng 853; DNS-over-HTTPS dùng HTTPS, thường qua TCP 443 hoặc transport HTTP/3 tùy triển khai.

Firewall cần phản ánh đúng giao thức và vai trò. Không nên mở DNS từ mọi nguồn chỉ vì một máy chủ cần phân giải tên. Client chỉ nên truy cập resolver được chỉ định; resolver chỉ được phép truy vấn upstream cần thiết.

## 3. Các mô hình resolver trong doanh nghiệp và cloud

### 3.1. Resolver nội bộ

Resolver nội bộ phục vụ máy trạm, server, container hoặc workload trong mạng tổ chức. Nó có thể phân giải tên miền nội bộ và chuyển tiếp truy vấn Internet.

Cần xác định:

- Dải mạng hoặc workload nào được phép truy vấn.
- Zone nội bộ nào được resolver phục vụ.
- Upstream nào được tin cậy.
- Client có được truy vấn đệ quy hay chỉ được truy vấn zone cụ thể.
- Cách xác thực, phân vùng và ghi log.

### 3.2. Forwarding resolver

Forwarder chuyển truy vấn tới một upstream resolver. Mô hình này giúp áp dụng policy tập trung, lọc tên miền, logging hoặc dùng dịch vụ DNS bảo mật của nhà cung cấp.

Rủi ro gồm upstream bị cấu hình sai, truy vấn nội bộ bị gửi ra ngoài, vòng lặp forwarding và phụ thuộc vào một điểm lỗi. Cần xác định rõ zone nào đi tới upstream nào và kiểm thử khi upstream mất kết nối.

### 3.3. Split-horizon DNS

Split-horizon DNS trả lời khác nhau tùy nguồn truy vấn hoặc view mạng. Ví dụ, tên service nội bộ có thể phân giải thành địa chỉ private trong mạng doanh nghiệp và không được công bố hoặc có câu trả lời khác từ Internet.

Thiết kế này hữu ích nhưng cần tránh:

- Câu trả lời nội bộ bị gửi ra resolver công cộng.
- Client ở sai network view nhận địa chỉ không thể truy cập.
- DNS search suffix làm lộ hoặc phân giải nhầm tên nội bộ.
- Cấu hình khác nhau giữa môi trường khiến kiểm thử không phản ánh production.
- Một resolver có thể truy cập zone mà client không được phép biết.

### 3.4. Resolver trong cloud

Cloud provider thường cung cấp resolver nội bộ cho VPC/VNet, private zone và kết nối hybrid. Một số môi trường cho phép cấu hình forwarding rule, inbound endpoint hoặc outbound endpoint.

Phải quản lý resolver cùng với cloud account, network, IAM và private DNS zone. Quyền tạo hoặc sửa forwarding rule có thể thay đổi nơi workload kết nối, vì vậy đó là một quyền hạ tầng nhạy cảm.

## 4. DNS resolver là một phần của attack surface

Resolver có ảnh hưởng tới cả chiều vào và chiều ra của mạng:

- Client gửi truy vấn tới resolver.
- Resolver gửi truy vấn tới upstream.
- Resolver lưu cache và trả câu trả lời cho client.
- Client sử dụng địa chỉ nhận được để mở kết nối.
- Công cụ quản trị thay đổi zone, forwarder, policy và cache.

Các thành phần liên quan cần được đưa vào inventory:

- Resolver endpoint và địa chỉ IP.
- Listener UDP/TCP và DoT/DoH endpoint.
- ACL hoặc network policy cho client.
- Forwarder và upstream resolver.
- Private zone và split-horizon view.
- Cache, DNSSEC validation và negative caching.
- Log, telemetry và DNS filtering policy.
- Cloud IAM và tài khoản quản trị DNS.
- DHCP, VPN, endpoint configuration và resolver distribution.

Ranh giới tin cậy không chỉ ở cổng 53. Một máy trạm có thể dùng resolver khác do DHCP, VPN, proxy, browser hoặc cấu hình ứng dụng; cần xác minh đường truy vấn thực tế.

## 5. Các rủi ro bảo mật thường gặp

### 5.1. Open recursive resolver

Open recursive resolver là resolver cho phép client không được kiểm soát trên Internet gửi truy vấn đệ quy. Nếu bị lạm dụng, nó có thể trở thành nguồn phản xạ/khuếch đại DNS hoặc bị dùng để tiêu thụ tài nguyên.

Biện pháp:

- Chỉ bật recursion cho dải mạng hoặc identity được phép.
- Tách recursive resolver nội bộ khỏi authoritative DNS công khai.
- Dùng ACL và firewall ở cả host lẫn network.
- Không cho Internet truy cập resolver nội bộ.
- Kiểm thử từ các vùng mạng được phê duyệt để xác nhận recursion bị từ chối với nguồn không được phép.
- Theo dõi lưu lượng truy vấn bất thường và số lượng client.

### 5.2. DNS reflection và amplification

DNS có thể bị lợi dụng trong tấn công phản xạ/khuếch đại: kẻ tấn công giả mạo địa chỉ nguồn trong truy vấn tới resolver hoặc authoritative server, khiến phản hồi lớn được gửi tới nạn nhân.

Các kiểm soát gồm:

- Không vận hành open recursive resolver.
- Giới hạn recursion theo nguồn tin cậy.
- Áp dụng response rate limiting trên authoritative server khi phù hợp.
- Dùng network anti-spoofing/egress filtering ở hạ tầng.
- Theo dõi kích thước và tỷ lệ truy vấn/phản hồi bất thường.
- Phối hợp với nhà cung cấp khi có lưu lượng DDoS.

Rate limiting không thay thế cấu hình ACL đúng. Cần tránh làm ảnh hưởng truy vấn hợp lệ hoặc các resolver dùng chung.

### 5.3. Cache poisoning

DNS cache poisoning là việc làm resolver lưu câu trả lời giả hoặc không hợp lệ, khiến client nhận thông tin phân giải sai. Kết quả có thể chuyển người dùng hoặc workload tới máy chủ do kẻ tấn công kiểm soát.

Các lớp phòng vệ:

- Dùng resolver được duy trì và cập nhật.
- Bật DNSSEC validation khi phù hợp.
- Bảo đảm resolver dùng transaction ID và source port entropy theo triển khai hiện đại.
- Áp dụng bailiwick checking và quy tắc chấp nhận dữ liệu bổ sung đúng chuẩn.
- Giới hạn truy vấn recursion từ client.
- Theo dõi thay đổi bất thường của record và upstream.
- Không tự xây dựng DNS resolver hoặc cache nếu không có năng lực duy trì an toàn.

DNSSEC giúp xác minh tính xác thực và toàn vẹn của dữ liệu DNS đã ký; nó không bảo vệ mọi tên miền và không thay thế TLS, xác thực ứng dụng hoặc kiểm soát endpoint.

### 5.4. DNS rebinding

DNS rebinding là kỹ thuật trong đó một tên miền có thể trả về các địa chỉ IP khác nhau theo thời gian hoặc theo truy vấn. Trong một số kịch bản, trình duyệt hoặc dịch vụ có thể ban đầu truy cập một địa chỉ công khai rồi sau đó kết nối tới địa chỉ private hoặc localhost dưới cùng tên miền.

Rủi ro đặc biệt liên quan tới ứng dụng có thể fetch URL do người dùng cung cấp, preview link, webhook validator, image proxy hoặc document converter. Đây là một con đường dẫn tới SSRF.

Biện pháp:

- Chỉ cho phép scheme và host theo allowlist khi chức năng có thể fetch URL.
- Resolve tên miền và kiểm tra tất cả địa chỉ A/AAAA trả về.
- Chặn loopback, link-local, private, multicast, unspecified và dải địa chỉ dành riêng theo policy.
- Kiểm tra lại đích sau mỗi redirect và trước khi mở kết nối.
- Giữ kết nối gắn với địa chỉ đã xác minh hoặc dùng egress proxy có policy để giảm DNS time-of-check/time-of-use.
- Không cho parser hoặc worker truy cập trực tiếp cloud metadata endpoint.
- Không dựa vào kiểm tra URL string hoặc một lần DNS lookup duy nhất.

Việc chặn dải private cần phù hợp kiến trúc: một service nội bộ có thể cần truy cập private service được phê duyệt. Trong trường hợp đó, dùng allowlist cụ thể thay vì cho phép toàn bộ private network.

### 5.5. DNS tunneling và exfiltration

DNS tunneling có thể mã hóa dữ liệu trong tên truy vấn hoặc dùng phản hồi DNS để truyền dữ liệu. Kỹ thuật này có thể bị dùng để điều khiển malware hoặc đưa dữ liệu ra ngoài qua một kênh mà firewall cho phép.

Dấu hiệu có thể gồm:

- Tên truy vấn dài hoặc có entropy cao bất thường.
- Số lượng truy vấn TXT hoặc truy vấn tới một domain hiếm tăng đột biến.
- Subdomain duy nhất xuất hiện với tần suất cao.
- Tỷ lệ NXDOMAIN hoặc truy vấn bất thường tăng.
- Một workload truy vấn nhiều domain mới hoặc domain có tuổi đời thấp.
- Kích thước và tần suất truy vấn không phù hợp hành vi ứng dụng.

Biện pháp:

- Buộc workload dùng resolver được quản lý.
- Hạn chế DNS outbound trực tiếp tới Internet từ workload.
- Theo dõi query log và áp dụng detection theo baseline.
- Dùng DNS filtering hoặc policy cho domain rủi ro.
- Giới hạn loại record hoặc kích thước theo policy nếu không ảnh hưởng nghiệp vụ.
- Điều tra theo host, workload identity và thời điểm thay đổi.

Không nên chặn TXT toàn cục chỉ vì một số hoạt động tunneling dùng TXT; nhiều dịch vụ hợp lệ cần TXT cho SPF, DKIM, xác minh domain và các chức năng khác.

### 5.6. Rò rỉ tên miền nội bộ

Tên máy, service, môi trường và zone nội bộ có thể bị tiết lộ qua:

- Truy vấn bị gửi tới resolver công cộng do cấu hình sai.
- Search suffix và truy vấn tên ngắn.
- Log DNS được chia sẻ quá rộng.
- Zone transfer hoặc authoritative server cấu hình sai.
- Certificate transparency và dữ liệu công khai khác kết hợp với DNS.
- Tên miền trong email, log hoặc tài liệu.

Biện pháp:

- Dùng private zone cho tên nội bộ.
- Không gửi truy vấn nội bộ tới upstream công cộng nếu không cần.
- Giới hạn quyền xem query log.
- Hạn chế AXFR/IXFR cho secondary DNS được phép.
- Không dựa vào tính bí mật của hostname như một biện pháp authorization.

### 5.7. Dangling DNS và subdomain takeover

Một record CNAME hoặc record tương tự có thể tiếp tục trỏ tới dịch vụ cloud/SaaS đã bị xóa hoặc không còn được tổ chức kiểm soát. Nếu bên khác có thể đăng ký lại tài nguyên đích, họ có thể chiếm quyền phục vụ nội dung dưới subdomain của tổ chức.

Biện pháp:

- Inventory DNS record và dependency đích.
- Khi ngừng dịch vụ, xóa hoặc cập nhật record liên quan.
- Theo dõi CNAME trỏ tới resource không còn tồn tại.
- Xác minh ownership của dịch vụ đích trước khi tạo record.
- Gắn owner và quy trình decommission cho mỗi record.

### 5.8. DNS hijacking và thay đổi trái phép

Kẻ tấn công có thể thay đổi record, nameserver, registrar setting, forwarding rule hoặc cấu hình resolver nếu chiếm được tài khoản quản trị.

Biện pháp:

- Bảo vệ registrar, DNS hosting account và cloud IAM bằng MFA.
- Dùng quyền tối thiểu và tách vai trò sửa zone, quản lý billing và quản trị tài khoản.
- Bật audit log và cảnh báo thay đổi record/NS/DS.
- Dùng change approval cho zone quan trọng.
- Khóa chuyển registrar và quản lý domain renewal.
- Có quy trình khôi phục zone và xác minh bản ghi chuẩn.

## 6. DNSSEC validation

DNSSEC bổ sung chữ ký số cho dữ liệu DNS để resolver xác minh dữ liệu nhận được có nguồn gốc hợp lệ và không bị sửa đổi trên đường truyền hoặc trong quá trình phân giải.

### 6.1. Các khái niệm cơ bản

- **DNSKEY:** record chứa khóa công khai của zone.
- **RRSIG:** chữ ký số cho một tập record.
- **DS:** record ở zone cha liên kết với khóa của zone con.
- **NSEC/NSEC3:** cơ chế chứng minh một tên hoặc record không tồn tại theo DNSSEC.
- **Trust anchor:** điểm bắt đầu mà validator tin cậy để xây dựng chuỗi xác thực.
- **Validating resolver:** resolver thực hiện kiểm tra DNSSEC trước khi trả kết quả.

### 6.2. DNSSEC bảo vệ điều gì?

DNSSEC giúp phát hiện dữ liệu DNS giả mạo hoặc bị thay đổi đối với zone đã ký và chuỗi trust được cấu hình đúng. Nó không mã hóa truy vấn, không che tên miền khỏi người quan sát và không chứng minh website hoặc dịch vụ đích an toàn.

DNSSEC cũng không ngăn chủ sở hữu một domain hợp lệ công bố địa chỉ IP private hoặc thay đổi record theo chính sách của họ. Vì vậy, ứng dụng chống SSRF vẫn cần kiểm tra địa chỉ đích.

### 6.3. Triển khai và vận hành

- Xác định zone nào cần ký và resolver nào thực hiện validation.
- Quản lý khóa ký, DS record và lịch rotation.
- Theo dõi trạng thái hết hạn chữ ký.
- Kiểm thử trust chain sau khi thay đổi registrar hoặc DNS provider.
- Theo dõi SERVFAIL tăng đột biến do lỗi DNSSEC.
- Có kế hoạch xử lý khi rollover hoặc DS configuration sai.

Không nên tắt DNSSEC validation toàn cục để khắc phục một domain cấu hình lỗi. Hãy xác định zone và chuỗi trust bị ảnh hưởng, sửa dữ liệu hoặc áp dụng ngoại lệ có phạm vi, owner và thời hạn rõ ràng.

## 7. DNS encryption: DoT và DoH

DNS truyền thống thường không mã hóa truy vấn trên đường truyền. DNS-over-TLS (DoT) và DNS-over-HTTPS (DoH) bảo vệ kênh giữa client và resolver bằng TLS.

### 7.1. Lợi ích và giới hạn

DoT/DoH giúp giảm khả năng bên trung gian trên đường truyền đọc hoặc sửa truy vấn DNS. Tuy nhiên:

- Resolver vẫn nhìn thấy truy vấn mà nó xử lý.
- Metadata về kết nối vẫn có thể quan sát ở một số lớp.
- DoH có thể dùng chung HTTPS với lưu lượng web, gây khó khăn cho policy mạng nếu không có quản lý endpoint.
- Malware hoặc ứng dụng có thể tự chọn resolver ngoài policy nếu egress không được kiểm soát.
- Mã hóa không xác minh rằng domain đích an toàn hoặc phù hợp nghiệp vụ.

### 7.2. Quản lý resolver được phép

Tổ chức cần quyết định:

- Client có được dùng DoH/DoT công cộng tùy ý không?
- Resolver nào được phép cho từng nhóm thiết bị và workload?
- Cách quản lý browser secure DNS và resolver riêng của ứng dụng.
- Cách xử lý thiết bị roaming hoặc làm việc từ xa.
- Logging và retention ở resolver nào.
- Cách ngăn bypass DNS filtering bằng kết nối trực tiếp tới resolver khác.

Không nên chặn DoH/DoT một cách tùy tiện nếu tổ chức cần chúng để bảo vệ quyền riêng tư. Hãy quản lý endpoint, identity, policy và logging nhất quán.

## 8. DNS forwarding và split-horizon an toàn

### 8.1. Quy tắc forwarding theo zone

Xác định zone nào được chuyển tới upstream nào. Ví dụ:

| Zone | Resolver đích | Mục đích |
|---|---|---|
| Zone nội bộ doanh nghiệp | Corporate DNS | Phân giải tên nội bộ |
| Private zone cloud | Cloud VPC resolver | Phân giải workload trong cloud |
| Public Internet | Approved recursive upstream | Phân giải domain công cộng |
| Zone đối tác | Resolver/endpoint theo kết nối riêng | Tích hợp đã phê duyệt |

Tránh cấu hình forwarding quá rộng khiến truy vấn nội bộ bị gửi ra upstream không phù hợp. Cần phát hiện forwarding loop và xác định hành vi khi upstream lỗi.

### 8.2. Split-horizon và view

Nếu dùng nhiều view, xác định tiêu chí chọn view: source network, client identity, interface hoặc policy. Tránh dựa trên một địa chỉ nguồn có thể bị giả mạo nếu kiến trúc không bảo đảm nguồn đó.

Kiểm thử từ từng vùng mạng và loại client để xác nhận nhận đúng câu trả lời. Ghi lại trường hợp cùng tên có kết quả khác nhau để tránh nhầm khi điều tra sự cố.

### 8.3. DNS search suffix

Search suffix giúp client phân giải tên ngắn bằng cách thêm suffix. Cấu hình quá rộng hoặc không cần thiết có thể khiến hostname nội bộ được gửi tới resolver ngoài tổ chức, gây rò rỉ thông tin và tạo cơ hội cho domain bên ngoài trả lời tên chưa tồn tại.

Giới hạn suffix theo môi trường và domain nội bộ; tránh danh sách suffix dài hoặc có tên miền không thuộc tổ chức.

## 9. Hardening resolver

### 9.1. Giới hạn client và recursion

- Chỉ cho phép subnet, interface hoặc workload được phê duyệt truy vấn resolver nội bộ.
- Tắt recursion trên listener công khai nếu không cần.
- Tách resolver nội bộ và authoritative public DNS.
- Chặn truy cập trực tiếp tới resolver khác từ workload nếu policy yêu cầu tập trung.
- Dùng firewall, ACL và security group để giới hạn UDP/TCP 53, DoT và DoH endpoint.
- Giới hạn truy vấn theo client và áp dụng rate limit phù hợp.

### 9.2. Bảo vệ resolver host và service

- Cập nhật phần mềm resolver và hệ điều hành.
- Chạy bằng tài khoản không đặc quyền.
- Giới hạn filesystem, capability và service permission.
- Tắt module hoặc plugin không cần.
- Bảo vệ file cấu hình, zone transfer key và DNSSEC key.
- Quản lý secret bằng kho phù hợp.
- Giới hạn management interface vào mạng quản trị.
- Đồng bộ thời gian để hỗ trợ log và DNSSEC validation.

### 9.3. Cache và response policy

- Dùng resolver có cache implementation được duy trì.
- Bật DNSSEC validation khi phù hợp.
- Theo dõi cache hit/miss, SERVFAIL và NXDOMAIN.
- Không cho client tùy ý flush cache toàn cục.
- Có quy trình xử lý record sai hoặc thay đổi khẩn cấp.
- Dùng response rate limiting trên authoritative server khi phù hợp.
- Xác định policy cho serve-stale và negative caching.

### 9.4. Quản trị và thay đổi

- MFA cho registrar và DNS hosting account.
- Role riêng cho thay đổi zone, nameserver và resolver config.
- Phê duyệt thay đổi đối với domain quan trọng.
- Audit mọi thay đổi record, forwarding rule, ACL và DNSSEC.
- Backup zone và cấu hình resolver.
- Kiểm thử restore định kỳ.
- Có quy trình khẩn cấp khi tài khoản DNS bị chiếm.

## 10. Kiểm soát DNS trong ứng dụng và workload

Không phải mọi truy vấn đều đi qua resolver hệ điều hành. Một số runtime, browser, agent hoặc ứng dụng có thể dùng DNS client riêng.

### 10.1. Quản lý DNS egress

Nếu tổ chức cần kiểm soát truy vấn tập trung:

- Chỉ cho workload truy vấn resolver được chỉ định.
- Chặn DNS trực tiếp tới Internet từ subnet không cần.
- Quản lý DoH/DoT endpoint qua policy.
- Theo dõi ứng dụng dùng resolver riêng.
- Xác minh DNS qua VPN và khi thiết bị roaming.

### 10.2. DNS và SSRF

Khi backend fetch URL, kiểm soát DNS cần nằm trong cùng policy với kiểm soát HTTP:

1. Parse URL và chỉ chấp nhận scheme cần thiết.
2. Xác minh hostname theo allowlist nếu nghiệp vụ có thể.
3. Resolve A và AAAA.
4. Kiểm tra tất cả địa chỉ trả về với policy IP.
5. Kết nối tới địa chỉ đã xác minh, tránh resolve lại không kiểm soát.
6. Kiểm tra lại khi redirect hoặc mở kết nối mới.
7. Giới hạn port, thời gian, số lần redirect và kích thước phản hồi.
8. Dùng egress proxy hoặc network policy để thực thi giới hạn ở lớp mạng.

Không chỉ kiểm tra hostname bằng regex. DNS có thể trả nhiều địa chỉ, CNAME chain và kết quả khác theo thời gian.

### 10.3. Service discovery

Microservice có thể dùng DNS để tìm service nội bộ. Cần:

- Đặt tên service và zone theo quy ước.
- Giới hạn ai có thể tạo hoặc sửa record.
- Đồng bộ lifecycle của service với record.
- Kiểm tra record stale khi workload bị xóa.
- Không dùng hostname như bằng chứng authorization.
- Xác thực service identity ở lớp kết nối hoặc ứng dụng.

## 11. DNS logging và giám sát

DNS query log có thể tiết lộ người dùng, workload, ứng dụng và hoạt động nghiệp vụ. Vì vậy, logging phải cân bằng khả năng điều tra với quyền riêng tư.

### 11.1. Trường log hữu ích

- Thời điểm và resolver instance.
- Client IP hoặc workload identity theo policy.
- Query name và query type.
- Response code và answer category.
- Upstream hoặc forwarding rule được sử dụng.
- DNSSEC validation status.
- Latency, cache hit/miss và retry.
- Policy action: allow, block, sinkhole hoặc rate limited.
- Correlation ID hoặc workload metadata nếu có.

Không nên lưu query log vô thời hạn hoặc chia sẻ rộng. Đặt retention, masking, access control và quy trình cung cấp log cho điều tra.

### 11.2. Chỉ số vận hành

- Query volume theo resolver và client.
- Cache hit ratio.
- Latency p50/p95/p99.
- SERVFAIL, NXDOMAIN và timeout rate.
- Upstream availability.
- DNSSEC validation failure.
- Số client truy vấn resolver ngoài policy.
- Số lượng query dài hoặc entropy cao.
- Tỷ lệ domain mới hoặc domain bị policy block.
- Lưu lượng UDP/TCP 53 và DoT/DoH.

### 11.3. Phát hiện bất thường

Theo dõi:

- Một client tạo số lượng truy vấn tăng đột biến.
- Truy vấn liên tục tới domain ngẫu nhiên hoặc subdomain dài.
- Một workload truy vấn resolver không được phê duyệt.
- Thay đổi record quan trọng ngoài change window.
- CNAME trỏ tới dịch vụ không còn tồn tại.
- Resolver trả lời đệ quy cho nguồn Internet không được phép.
- DNSSEC validation failure tăng bất thường.
- Query log chứa tên nội bộ bị gửi tới upstream công cộng.

Một tín hiệu đơn lẻ không đủ kết luận có tấn công. Cần kết hợp identity, process, network flow, thời điểm deploy và baseline nghiệp vụ.

## 12. Inventory cho DNS resolver

Inventory cần bao phủ resolver, upstream, zone, client, policy và quyền quản trị.

### 12.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Resolver ID | Định danh resolver |
| Role | Stub, recursive, forwarding hoặc authoritative |
| Endpoint | IP, hostname, interface và port |
| Network scope | Subnet, VPC/VNet, region hoặc site |
| Allowed clients | Dải mạng hoặc identity được phép |
| Recursion policy | Client nào được recursion |
| Forwarding rules | Zone và upstream tương ứng |
| Private zones/views | Zone nội bộ và tiêu chí chọn view |
| DNSSEC | Validation, signing và trust anchor |
| Transport | UDP/TCP 53, DoT hoặc DoH |
| Cache policy | TTL, negative cache và serve-stale |
| Logging | Query log, retention và access control |
| Admin access | IAM role, account và management network |
| Software version | Resolver version và patch status |
| Owner | Nhóm chịu trách nhiệm |
| Last reviewed | Ngày rà soát và bằng chứng |

### 12.2. Ví dụ bản ghi resolver

Ví dụ YAML minh họa:

~~~yaml
resolver_id: corp-recursive-prod-01
role: recursive_forwarding
listeners:
  - address: 10.20.0.10
    transport: udp_tcp
    port: 53
allowed_clients:
  - 10.20.0.0/16
recursion:
  enabled: true
  scope: approved_internal_networks
forwarding:
  internal_zone: corp.example
  internal_upstream: 10.10.0.53
  public_upstream: approved_dns_provider
dnssec_validation: enabled
logging:
  query_log: enabled
  retention_days: 14
owner: network-platform-team
status: active
~~~

Giá trị chỉ mang tính minh họa. Không đưa secret, private key hoặc thông tin nhạy cảm không cần thiết vào inventory.

## 13. Quy trình triển khai hoặc thay đổi resolver

### Bước 1: Xác định nhu cầu

Xác định client, workload, zone, loại truy vấn, độ sẵn sàng và yêu cầu quyền riêng tư. Phân biệt nhu cầu recursive, forwarding và authoritative.

### Bước 2: Xác định network và client scope

Liệt kê subnet, VPC/VNet, site, VPN và workload được phép truy vấn. Xác định các nguồn không được phép và nơi cần chặn DNS outbound trực tiếp.

### Bước 3: Thiết kế upstream và forwarding

Chọn upstream có owner, SLA và chính sách phù hợp. Tạo quy tắc theo zone, tránh forwarding loop và bảo đảm zone nội bộ không bị gửi ra ngoài ngoài ý muốn.

### Bước 4: Cấu hình recursion, cache và DNSSEC

Chỉ bật recursion cho client được phép. Xác định cache policy, negative caching, serve-stale và DNSSEC validation. Có kế hoạch xử lý lỗi trust chain.

### Bước 5: Bảo vệ transport và quản trị

Chọn DoT/DoH khi phù hợp, bảo vệ endpoint quản trị, giới hạn quyền sửa cấu hình và bật audit. Đồng bộ thời gian và bảo vệ khóa.

### Bước 6: Kiểm thử

Kiểm thử phân giải hợp lệ, truy vấn bị từ chối, cache, DNSSEC, split-horizon, upstream failure và khả năng chống open recursion. Kiểm tra cả IPv4 và IPv6.

### Bước 7: Triển khai có giám sát

Triển khai theo nhóm client hoặc vùng mạng, theo dõi latency, lỗi, query volume và policy action. Có rollback configuration đã kiểm chứng.

### Bước 8: Ghi inventory và xác nhận owner

Lưu endpoint, client scope, upstream, zone, version, policy, owner và bằng chứng kiểm thử.

## 14. Kiểm thử DNS resolver có kiểm soát

Chỉ kiểm thử resolver và vùng mạng được tổ chức cho phép. Dùng domain thử nghiệm do tổ chức kiểm soát, tránh tạo lưu lượng phản xạ tới bên thứ ba hoặc gửi truy vấn thử nghiệm vào hạ tầng không thuộc phạm vi.

### 14.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Allowed client | Client thuộc subnet được phép truy vấn | Nhận câu trả lời theo policy |
| Denied client | Nguồn không được phép yêu cầu recursion | Bị từ chối |
| Open recursion | Kiểm tra từ vùng Internet hoặc test network được phê duyệt | Resolver không cung cấp recursion công khai |
| Forwarding | Truy vấn từng zone | Được chuyển đúng upstream |
| Split horizon | Cùng tên từ hai network view | Trả đúng câu trả lời theo view |
| Cache | Truy vấn lặp trong TTL | Cache hoạt động đúng |
| Negative cache | Truy vấn tên không tồn tại | Hành vi và TTL đúng policy |
| DNSSEC valid | Zone thử nghiệm có chữ ký hợp lệ | Validation thành công |
| DNSSEC invalid | Zone thử nghiệm có chuỗi chữ ký lỗi | Resolver từ chối theo policy |
| Upstream failure | Upstream không sẵn sàng trong lab | Hành vi failover/serve-stale đúng thiết kế |
| IPv6 | Truy vấn và kết nối qua AAAA | Không bỏ qua policy IPv6 |
| DNS egress | Workload cố dùng resolver ngoài policy | Bị chặn hoặc phát cảnh báo |
| Rebinding defense | URL thử nghiệm đổi giữa IP public và private | Fetcher không kết nối tới IP bị cấm |
| Query logging | Truy vấn thử nghiệm | Log đủ thông tin và không lộ quá mức |
| Admin change | Thay record hoặc forwarding rule | Có phê duyệt và audit |
| Dangling record | Dependency đích đã bị xóa trong lab | Phát hiện record không còn owner |

### 14.2. Kiểm thử DNSSEC

Dùng zone thử nghiệm có trạng thái hợp lệ và trạng thái lỗi được kiểm soát. Xác minh resolver trả kết quả đúng theo validation policy và log cho biết lý do khi validation thất bại. Không tạo lỗi DNSSEC trên zone production để thử nghiệm.

### 14.3. Kiểm thử rebinding và SSRF

Sử dụng hostname và endpoint do tổ chức kiểm soát trong lab. Xác minh ứng dụng kiểm tra cả A và AAAA, chặn địa chỉ không được phép, kiểm tra redirect và không resolve lại tới đích khác sau khi đã phê duyệt.

### 14.4. Kiểm thử vận hành

Đo latency, cache hit ratio, timeout, SERVFAIL và khả năng xử lý khi một upstream ngừng hoạt động. Kiểm tra resolver mới không tạo vòng lặp forwarding hoặc làm lộ truy vấn nội bộ.

## 15. Ứng phó sự cố DNS

### 15.1. Khi nghi ngờ DNS hijacking

1. Xác định domain, zone, resolver và record bị ảnh hưởng.
2. Bảo toàn audit log từ registrar, DNS provider, cloud control plane và resolver.
3. Xác minh tài khoản, MFA, API key và principal đã thay đổi cấu hình.
4. So sánh record hiện tại với zone baseline đã xác minh.
5. Khôi phục record và nameserver theo quy trình có kiểm soát.
6. Thu hồi credential bị lộ và bảo vệ registrar/hosting account.
7. Xử lý cache theo kế hoạch, lưu ý resolver downstream có thể còn giữ câu trả lời cũ.
8. Kiểm tra certificate, TLS endpoint và traffic đã đi tới địa chỉ nào.
9. Thông báo cho owner dịch vụ và các bên chịu ảnh hưởng.
10. Cập nhật inventory, finding và biện pháp phòng ngừa.

### 15.2. Khi nghi ngờ DNS tunneling

- Xác định client/workload tạo truy vấn bất thường.
- Liên kết query log với process, user, container và network flow.
- Cách ly workload theo quy trình nếu có dấu hiệu compromise.
- Chặn domain hoặc resolver liên quan bằng policy có phạm vi.
- Kiểm tra dữ liệu có thể đã được đưa ra ngoài.
- Thu hồi credential nếu workload bị xâm phạm.
- Giữ log và mẫu truy vấn cần thiết theo chính sách bảo toàn chứng cứ.

### 15.3. Khi resolver bị quá tải hoặc lạm dụng

- Xác định nguồn truy vấn và loại traffic.
- Giới hạn client không hợp lệ và chặn recursion công khai.
- Áp dụng rate limit phù hợp.
- Phối hợp với upstream/provider để giảm lưu lượng tấn công.
- Bảo đảm resolver dự phòng và không thay đổi policy một cách tùy tiện.
- Theo dõi cache, queue, CPU, network và latency trong quá trình phục hồi.

## 16. Những sai lầm thường gặp

- **Mở recursion cho mọi nguồn:** biến resolver thành mục tiêu lạm dụng hoặc amplification.
- **Dùng authoritative server làm recursive resolver công khai:** trộn vai trò và tăng rủi ro.
- **Không quản lý upstream:** truy vấn nội bộ có thể rò rỉ hoặc đi qua resolver không tin cậy.
- **Chỉ kiểm tra DNS một lần trong SSRF defense:** bỏ qua rebinding, redirect và nhiều địa chỉ trả về.
- **Cho rằng DNSSEC ngăn mọi DNS attack:** DNSSEC không mã hóa truy vấn và không thay thế kiểm tra IP hoặc TLS.
- **Cho phép ứng dụng dùng resolver tùy ý:** bypass DNS filtering và logging tập trung.
- **Không kiểm tra IPv6:** policy chỉ chặn IPv4 nhưng bỏ sót đường kết nối IPv6.
- **Lưu query log quá rộng hoặc quá lâu:** làm lộ hành vi người dùng và tên service nội bộ.
- **Không rà soát dangling record:** tạo cơ hội subdomain takeover.
- **Không audit thay đổi DNS:** khó xác định ai đã sửa record hoặc forwarding rule.
- **Dùng DNS TTL làm cơ chế authorization:** cache cũ có thể tiếp tục tồn tại sau thay đổi.
- **Chặn record type một cách máy móc:** gây gián đoạn các dịch vụ hợp lệ như email và xác minh domain.

## 17. Checklist thiết kế và vận hành

Trước khi đưa resolver vào vận hành, hãy kiểm tra:

- [ ] Resolver có role và owner rõ ràng.
- [ ] Listener chỉ mở trên interface và network cần thiết.
- [ ] Recursion chỉ được phép từ client đã phê duyệt.
- [ ] Recursive resolver được tách khỏi authoritative public DNS khi phù hợp.
- [ ] Upstream và forwarding rule có owner, mục đích và policy.
- [ ] Private zone và split-horizon được kiểm thử từ từng network view.
- [ ] DNSSEC validation được bật và có quy trình quản lý trust chain khi phù hợp.
- [ ] Cache, negative caching và serve-stale có policy rõ.
- [ ] UDP/TCP 53, DoT và DoH được quản lý theo network policy.
- [ ] Workload không thể tùy ý bypass resolver đã chọn.
- [ ] Ứng dụng fetch URL có biện pháp chống DNS rebinding và SSRF.
- [ ] IPv4 và IPv6 đều được bao phủ bởi policy.
- [ ] Query log có retention, access control và privacy policy.
- [ ] Resolver software, host và management plane được cập nhật, harden.
- [ ] Registrar, DNS provider và cloud IAM có MFA, least privilege và audit.
- [ ] Có inventory zone, record, upstream, client scope và dependency.
- [ ] Có kiểm thử open recursion, forwarding, DNSSEC, cache và upstream failure.
- [ ] Có quy trình ứng phó DNS hijacking, tunneling và resolver abuse.

## 18. Ví dụ thực hành: resolver cho workload cloud

Giả sử một nền tảng chạy trong hai VPC: production và staging. Workload cần phân giải service nội bộ, private database endpoint và domain Internet.

### 18.1. Thiết kế

1. Mỗi VPC dùng resolver nội bộ của nền tảng cloud hoặc resolver doanh nghiệp đã phê duyệt.
2. Production và staging có private zone riêng hoặc view được phân tách rõ.
3. Truy vấn zone doanh nghiệp được forward tới corporate DNS qua kết nối riêng.
4. Truy vấn Internet đi qua upstream resolver được quản lý.
5. Workload không được gửi UDP/TCP 53 trực tiếp tới resolver Internet.
6. DNSSEC validation được bật ở resolver phù hợp với mô hình upstream.
7. Quyền sửa forwarding rule và private zone chỉ cấp cho platform DNS role.
8. Query log được lưu theo retention policy và giới hạn người xem.
9. Service discovery record được tạo/xóa cùng vòng đời workload.
10. Backend fetch URL dùng egress proxy và kiểm tra địa chỉ đích để chống SSRF.

### 18.2. Kiểm thử

- Workload production phân giải được service production nhưng không tự động nhìn thấy service staging.
- Workload staging không truy cập private zone production nếu không có yêu cầu được phê duyệt.
- Truy vấn từ subnet không được phép không nhận recursion.
- Resolver không gửi zone nội bộ tới public upstream.
- Workload không thể bypass resolver qua DNS trực tiếp.
- IPv6 không tạo đường đi ngoài policy.
- Thay đổi record và forwarding rule có audit.
- Backend fetcher từ chối endpoint private hoặc metadata không được phép, kể cả khi hostname đổi IP qua các lần phân giải.

Ví dụ cho thấy resolver cần được thiết kế cùng network segmentation, identity, cloud IAM và egress control. DNS cung cấp khả năng tìm dịch vụ; quyền truy cập vẫn phải được xác minh ở lớp mạng và ứng dụng.

## 19. Tự kiểm tra

1. Recursive resolver khác authoritative DNS server ở điểm nào?
2. Vì sao open recursive resolver có thể bị dùng trong DNS amplification?
3. DNSSEC bảo vệ dữ liệu nào và không giải quyết những rủi ro nào?
4. DNS rebinding liên quan tới SSRF như thế nào?
5. Vì sao split-horizon DNS cần được kiểm thử từ nhiều network view?
6. Những dấu hiệu nào có thể gợi ý DNS tunneling?
7. Vì sao cần kiểm soát cả UDP/TCP 53, DoT, DoH và IPv6?
8. DNS inventory cần ghi những thông tin nào để xác định owner và đường truy vấn?

DNS resolver ảnh hưởng trực tiếp tới cách ứng dụng tìm và kết nối dịch vụ, đồng thời có thể tiết lộ thông tin về hệ thống qua truy vấn. Một thiết kế an toàn xác định rõ role, client scope, upstream, forwarding, cache và DNSSEC; ngăn open recursion; kiểm soát DNS egress; chống rebinding ở ứng dụng; bảo vệ quyền quản trị và theo dõi thay đổi. Inventory và kiểm thử định kỳ giúp phát hiện cấu hình lệch, dependency cũ và đường phân giải không còn phù hợp với ranh giới mạng.
