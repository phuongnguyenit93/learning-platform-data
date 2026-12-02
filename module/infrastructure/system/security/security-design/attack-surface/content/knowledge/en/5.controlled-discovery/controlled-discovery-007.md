# IP và host mapping

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích IP mapping và host mapping trong quá trình khám phá attack surface.
- Phân biệt địa chỉ IP, hostname, FQDN, DNS record, virtual host và tài sản thực tế.
- Thu thập và đối chiếu thông tin từ DNS, cloud inventory, chứng thư TLS, CDN, log và danh mục tài sản.
- Hiểu quan hệ một hostname tới nhiều IP và nhiều hostname cùng sử dụng một IP.
- Xác minh ánh xạ trong phạm vi được phép, ghi nhận thời điểm, nguồn và độ tin cậy.
- Nhận diện các trường hợp dễ gây nhầm như IP dùng chung, CDN, NAT, load balancer, split-horizon DNS và bản ghi cũ.
- Duy trì bản đồ IP-host có thể kiểm tra lại để hỗ trợ kiểm kê, phân tích đường tấn công và ưu tiên xử lý.

## 1. IP và host mapping là gì?

**IP mapping** là quá trình xác định mối quan hệ giữa địa chỉ IP và các dịch vụ hoặc tài sản mạng có liên quan. **Host mapping** là quá trình xác định hostname, tên miền đầy đủ (FQDN), ứng dụng hoặc virtual host được phục vụ qua một địa chỉ IP hay một hạ tầng cụ thể.

Trong quản lý attack surface, hai hoạt động này bổ sung cho nhau. DNS có thể cho biết hostname đang phân giải tới IP nào; dữ liệu cloud có thể cho biết IP đó thuộc load balancer hoặc máy ảo nào; cấu hình web và TLS có thể cho biết những hostname nào đang được phục vụ trên endpoint.

Ví dụ minh họa:

~~~text
portal.example.com  --A/AAAA-->  203.0.113.20
api.example.com     --CNAME-->   edge.example-cdn.net
edge.example-cdn.net --A/AAAA--> 203.0.113.40
                                  2001:db8:10::40
~~~

Các địa chỉ trong ví dụ thuộc dải dành cho tài liệu. Chúng không đại diện cho hệ thống thật.

Một ánh xạ không phải lúc nào cũng là quan hệ một-một:

- Một hostname có thể phân giải tới nhiều địa chỉ IPv4 hoặc IPv6.
- Một địa chỉ IP có thể phục vụ nhiều hostname thông qua virtual hosting.
- Một hostname có thể trả về IP khác nhau theo vị trí địa lý, thời điểm hoặc resolver.
- Một IP có thể đại diện cho CDN, load balancer, NAT gateway hoặc hạ tầng dùng chung thay vì một máy chủ duy nhất.
- Một IP cũ có thể còn xuất hiện trong dữ liệu lịch sử dù DNS hiện tại đã thay đổi.

Vì vậy, IP-host mapping cần được hiểu là một tập hợp quan hệ có thời điểm và nguồn bằng chứng, không phải kết luận cố định về quyền sở hữu.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| IP address | Địa chỉ IPv4 hoặc IPv6 dùng để định tuyến | 203.0.113.20 |
| Hostname | Tên định danh máy hoặc dịch vụ | portal |
| FQDN | Tên miền đầy đủ của host | portal.example.com |
| DNS record | Bản ghi DNS liên kết tên với dữ liệu | A, AAAA, CNAME, PTR |
| Virtual host | Cấu hình phục vụ nhiều website hoặc ứng dụng trên cùng endpoint | portal và helpdesk cùng dùng một IP |
| SNI | Tên máy chủ client gửi trong quá trình bắt tay TLS | portal.example.com |
| HTTP Host | Header xác định hostname mà client muốn truy cập | Host: portal.example.com |
| Reverse DNS | Tra cứu PTR từ IP về hostname | 203.0.113.20 → host.example.com |
| Asset attribution | Xác định tài sản, tenant và owner thực sự | IP thuộc load balancer của project production |

Hostname là tên logic. IP là địa chỉ mạng. Virtual host là cách máy chủ hoặc proxy chọn ứng dụng dựa trên hostname. Asset attribution là bước xác minh IP hoặc hostname thực sự thuộc tài sản và chủ sở hữu nào.

Không nên coi việc hai hostname phân giải cùng một IP là bằng chứng chúng thuộc cùng một ứng dụng hoặc owner. Tương tự, PTR record trỏ tới một hostname không chứng minh hostname đó là dịch vụ duy nhất trên IP.

## 3. Vai trò của IP-host mapping trong attack surface inventory

IP-host mapping hỗ trợ nhiều hoạt động quản lý bảo mật:

### 3.1. Tìm tài sản chưa được ghi nhận

Một IP công khai mới có thể chưa có trong CMDB. Một hostname mới có thể xuất hiện trong DNS nhưng chưa được đăng ký trong danh mục ứng dụng. Đối chiếu hai chiều giúp tìm ra tài sản cần xác minh.

### 3.2. Xác định điểm vào và dịch vụ công khai

Khi biết hostname và endpoint liên quan, đội bảo mật có thể xác định ứng dụng, API, cổng đăng nhập hoặc giao diện quản trị nào được đưa ra bên ngoài. Thông tin này giúp kiểm tra exposure và xác định chủ sở hữu phù hợp.

### 3.3. Hiểu phụ thuộc hạ tầng

Hostname có thể trỏ tới CDN, WAF, load balancer hoặc dịch vụ cloud. Bản đồ quan hệ giúp xác định lớp nào do tổ chức quản lý, lớp nào do nhà cung cấp vận hành và nơi cần kiểm tra cấu hình.

### 3.4. Phân tích thay đổi theo thời gian

So sánh các lần quan sát giúp phát hiện IP thay đổi, hostname mới, bản ghi bị xóa, endpoint chuyển nhà cung cấp hoặc DNS record cũ còn tồn tại.

### 3.5. Hỗ trợ xử lý sự cố

Khi log ghi nhận một IP hoặc hostname đáng ngờ, bản đồ lịch sử có thể giúp liên kết sự kiện với ứng dụng, môi trường, owner và các dịch vụ liên quan tại thời điểm xảy ra sự kiện.

## 4. DNS và các loại bản ghi thường gặp

DNS (Domain Name System) ánh xạ tên miền sang dữ liệu phục vụ định tuyến và khám phá dịch vụ. Khi lập bản đồ, cần hiểu loại record và ý nghĩa của chúng.

| Record | Chức năng | Ý nghĩa với IP-host mapping |
|---|---|---|
| A | Ánh xạ tên tới IPv4 | Xác định IPv4 được trả về cho hostname |
| AAAA | Ánh xạ tên tới IPv6 | Xác định IPv6 được trả về |
| CNAME | Bí danh trỏ tới hostname khác | Theo dõi chuỗi tên tới đích cuối |
| PTR | Ánh xạ IP tới tên trong reverse DNS | Cung cấp manh mối hostname |
| NS | Chỉ định máy chủ DNS có thẩm quyền | Xác định nơi quản lý zone |
| MX | Chỉ định máy chủ nhận email | Nhận diện hạ tầng email liên quan |
| TXT | Chứa dữ liệu văn bản, xác minh và chính sách | Có thể cung cấp thông tin quản trị hoặc cấu hình |
| SRV | Công bố host và port của dịch vụ | Tìm các endpoint dịch vụ theo tên |
| CAA | Giới hạn CA được phép cấp chứng thư | Hỗ trợ hiểu kiểm soát cấp chứng thư |
| HTTPS/SVCB | Công bố thông tin kết nối dịch vụ | Có thể cung cấp gợi ý endpoint và tham số kết nối |

### 4.1. A và AAAA

A record trả về địa chỉ IPv4. AAAA record trả về địa chỉ IPv6. Một hostname có thể có cả hai loại record và client có thể chọn đường kết nối khác nhau tùy mạng và khả năng hỗ trợ.

Không nên chỉ kiểm tra IPv4 rồi kết luận toàn bộ endpoint đã được lập bản đồ. IPv6 có thể được công bố và truy cập độc lập với cấu hình IPv4.

### 4.2. CNAME và chuỗi phân giải

CNAME cho biết một hostname là bí danh của tên khác. Ví dụ, một hostname ứng dụng có thể trỏ tới hostname của CDN hoặc nền tảng SaaS.

Khi ghi nhận, cần lưu cả hostname ban đầu, chuỗi CNAME và IP cuối cùng được resolver trả về. Chuỗi có thể thay đổi theo thời gian và không chứng minh tổ chức sở hữu toàn bộ hạ tầng đích.

### 4.3. PTR và reverse DNS

PTR record cung cấp tên được gắn với địa chỉ IP trong vùng reverse DNS. Việc có PTR hữu ích để tìm manh mối, nhưng nhiều IP không có PTR hoặc chỉ có một tên kỹ thuật chung.

Một IP dùng chung có thể phục vụ nhiều hostname dù PTR chỉ trả về một tên. Vì vậy, reverse DNS không phải phương pháp đầy đủ để liệt kê virtual host.

### 4.4. TTL và thời điểm quan sát

TTL (Time To Live) cho biết resolver có thể lưu câu trả lời DNS trong bao lâu. TTL thấp có thể đi cùng hạ tầng thay đổi nhanh, cân bằng tải hoặc failover.

Bản đồ cần lưu thời điểm truy vấn và TTL. Nếu hai lần truy vấn trả về IP khác nhau, điều đó không nhất thiết là lỗi; có thể là hành vi bình thường của DNS động hoặc phân phối lưu lượng.

## 5. Các mô hình quan hệ giữa hostname và IP

### 5.1. Một hostname tới nhiều IP

Một hostname có thể trả về nhiều IP để phân phối tải, dự phòng hoặc phục vụ nhiều vùng địa lý.

~~~text
app.example.com
   |-- A     --> 203.0.113.21
   |-- A     --> 203.0.113.22
   |-- AAAA  --> 2001:db8:10::21
   |-- AAAA  --> 2001:db8:10::22
~~~

Các IP có thể thuộc nhiều node hoặc một dịch vụ phân phối. Không nên giả định tất cả IP là máy chủ riêng biệt có cùng cấu hình.

### 5.2. Nhiều hostname tới một IP

Virtual hosting cho phép một địa chỉ IP phục vụ nhiều website hoặc ứng dụng. Web server, reverse proxy hoặc load balancer chọn ứng dụng dựa trên SNI và HTTP Host.

~~~text
                 +--> portal.example.com
203.0.113.30 ----+--> api.example.com
                 +--> help.example.com
~~~

Một IP có nhiều hostname không có nghĩa mọi hostname đều thuộc cùng một owner. Cần xác minh từng hostname và phạm vi quản lý.

### 5.3. Một hostname qua CDN hoặc WAF

Hostname có thể phân giải tới edge node của CDN hoặc WAF. IP quan sát được là IP edge, không nhất thiết là địa chỉ origin của ứng dụng.

~~~text
client
  |
  v
portal.example.com
  |
  v
CDN / WAF edge
  |
  v
load balancer
  |
  v
application origin
~~~

Trong mô hình này, cần phân biệt edge asset, origin và dịch vụ phía sau. Không cố tìm hoặc kiểm thử origin bằng cách suy đoán IP; chỉ sử dụng thông tin inventory và cấu hình được phép truy cập.

### 5.4. IP động, NAT và load balancer

Public IP có thể được cấp động, thay đổi khi tài nguyên khởi động lại hoặc được gắn vào load balancer. NAT gateway có thể đại diện cho nhiều máy nội bộ khi kết nối ra ngoài.

Vì vậy, IP quan sát ở phía Internet có thể không xác định được máy nguồn bên trong. Cần đối chiếu cloud resource ID, network interface, NAT mapping và log tại thời điểm quan sát.

### 5.5. Split-horizon DNS

Một hostname có thể trả về địa chỉ khác nhau tùy resolver hoặc mạng truy vấn. Ví dụ, nhân viên trong mạng doanh nghiệp nhận địa chỉ private IP trong khi resolver công cộng nhận địa chỉ của reverse proxy.

Bản đồ cần ghi nguồn truy vấn, vị trí hoặc loại resolver và bối cảnh mạng. Kết quả từ một resolver không đại diện cho tất cả người dùng.

## 6. Nguồn dữ liệu để lập bản đồ

Nên kết hợp nhiều nguồn vì mỗi nguồn có góc nhìn và giới hạn riêng.

| Nguồn | Dữ liệu có thể thu thập | Lưu ý |
|---|---|---|
| DNS authoritative zone | Record hiện hành và cấu hình zone | Phản ánh zone mà người truy vấn có quyền xem |
| Recursive DNS resolver | Kết quả phân giải theo resolver | Có thể bị ảnh hưởng bởi cache và split-horizon |
| Cloud inventory/API | Public IP, load balancer, network interface, resource ID | Cần bao phủ đúng account/project/subscription |
| CMDB và danh mục ứng dụng | Owner, môi trường, mức quan trọng | Có thể chưa đồng bộ với thực tế |
| Certificate inventory | SAN, hostname, issuer và hạn chứng thư | Chứng thư không chứng minh dịch vụ còn hoạt động |
| Certificate Transparency | Tên miền xuất hiện trong chứng thư công khai | Có thể chứa tên miền cũ hoặc ngoài phạm vi |
| Passive DNS | Quan hệ hostname-IP theo thời gian | Dữ liệu có thể trễ, thiếu hoặc không chính xác |
| CDN/WAF configuration | Hostname, origin, edge và route | Phân biệt rõ hạ tầng edge và origin |
| Load balancer inventory | Listener, hostname rule và backend pool | Không tự suy ra quyền kiểm thử backend |
| Web server/reverse proxy config | Virtual host và hostname được phục vụ | Cần quyền đọc cấu hình |
| Firewall, NAT và flow logs | Luồng mạng và ánh xạ tại thời điểm ghi log | Có thể chứa nhiều IP dùng chung |
| EDR và network telemetry | Endpoint nội bộ và kết nối | Không đại diện đầy đủ cho tài sản Internet |

### 6.1. Bắt đầu từ danh mục đã biết

Tạo danh sách tên miền gốc, hostname, IP, cloud resource và owner đã được xác nhận. Danh sách này là điểm neo để so sánh với các nguồn khám phá khác.

Không tự mở rộng phạm vi từ tên miền gốc sang mọi hostname có vẻ liên quan. Wildcard, subdomain và tài sản bên thứ ba cần được xác nhận theo chính sách phạm vi.

### 6.2. Thu thập theo hai chiều

Thực hiện hai hướng đối chiếu:

- **Hostname → IP:** hostname phân giải tới những IP nào, qua chuỗi CNAME nào và tại thời điểm nào?
- **IP → Hostname:** IP được liên kết với những hostname nào theo DNS, cấu hình virtual host, chứng thư, CDN hoặc dữ liệu lịch sử?

Kết hợp hai chiều giúp tìm ra quan hệ thiếu, record cũ và trường hợp một IP phục vụ nhiều hostname.

### 6.3. Chuẩn hóa dữ liệu

Trước khi so sánh, chuẩn hóa:

- Chữ hoa/chữ thường trong hostname.
- Dấu chấm cuối của FQDN.
- IPv4 và IPv6 ở định dạng nhất quán.
- CNAME chain và hostname cuối.
- Thời điểm theo một múi giờ thống nhất.
- Môi trường và định danh cloud.
- Trạng thái hiện hành hoặc lịch sử.

Không xóa dữ liệu lịch sử chỉ vì nó khác với kết quả hiện tại. Hãy giữ thời điểm và nguồn để có thể giải thích thay đổi.

## 7. Xác minh IP và hostname có kiểm soát

Mọi hoạt động xác minh chủ động phải nằm trong phạm vi được ủy quyền. Trước khi chạy lệnh, xác nhận hostname, IP, resolver, phương pháp và giới hạn tốc độ. Nếu chưa rõ quyền sở hữu hoặc phạm vi, chỉ ghi nhận dữ liệu thụ động và yêu cầu xác minh.

### 7.1. Tra cứu DNS

Trên hệ thống có công cụ dig:

~~~bash
# Tra cứu IPv4
dig +short A portal.example.com

# Tra cứu IPv6
dig +short AAAA portal.example.com

# Tra cứu CNAME
dig +short CNAME portal.example.com

# Tra cứu PTR từ một IP minh họa
dig +short -x 203.0.113.20
~~~

Trên Windows PowerShell có thể dùng:

~~~powershell
Resolve-DnsName portal.example.com -Type A
Resolve-DnsName portal.example.com -Type AAAA
Resolve-DnsName portal.example.com -Type CNAME
Resolve-DnsName 203.0.113.20 -Type PTR
~~~

Kết quả cần được lưu cùng thời điểm và resolver. Nếu kết quả khác nhau giữa các resolver, ghi lại từng kết quả thay vì chọn một địa chỉ rồi loại bỏ phần còn lại.

### 7.2. Kiểm tra thông tin TLS theo hostname

Khi được phép xác minh endpoint HTTPS, có thể xem chứng thư và SNI bằng:

~~~bash
openssl s_client -connect 203.0.113.20:443 \
  -servername portal.example.com </dev/null
~~~

Tham số SNI giúp máy chủ chọn chứng thư hoặc virtual host tương ứng với hostname. Khi truy cập một IP dùng chung, cùng IP có thể trả về chứng thư khác nhau tùy SNI.

Không coi hostname trong Subject Alternative Name (SAN) là bằng chứng duy nhất về owner hoặc endpoint đang hoạt động. Chứng thư có thể còn hiệu lực nhưng dịch vụ đã chuyển đi, hoặc chứa tên miền được cấp cho bên thứ ba.

### 7.3. Xác minh HTTP Host trong môi trường được phép

Một reverse proxy có thể định tuyến theo HTTP Host. Khi kiểm tra ứng dụng đã được phê duyệt, cần bảo đảm yêu cầu gửi đúng hostname và không vô tình chuyển sang virtual host khác.

Ví dụ lệnh sau gửi yêu cầu HTTPS tới hostname đã nêu:

~~~bash
curl -sS -D - -o /dev/null https://portal.example.com/
~~~

Đây là yêu cầu đọc thông tin phản hồi cơ bản, không phải bằng chứng rằng toàn bộ ứng dụng đã được kiểm tra. Không thử hostname ngẫu nhiên trên IP dùng chung hoặc gửi payload kiểm thử khi chưa có quyền cụ thể.

### 7.4. Phân biệt kết quả quan sát với kết luận

Kết quả DNS, TLS hoặc HTTP chỉ cho biết điều được quan sát tại một thời điểm. Chúng không tự xác nhận:

- Ai là chủ sở hữu pháp lý của tài sản.
- IP có thuộc máy chủ origin hay CDN edge.
- Hostname còn được sử dụng cho nghiệp vụ hay không.
- Dịch vụ có lỗ hổng hay an toàn.
- Mọi địa chỉ IP hoặc virtual host đã được tìm thấy.

Mỗi kết luận cần có bằng chứng bổ sung phù hợp.

## 8. Host mapping ở lớp TLS và HTTP

### 8.1. SNI trong TLS

SNI (Server Name Indication) là thông tin hostname client gửi trong quá trình TLS handshake. Máy chủ có thể dùng nó để chọn chứng thư và cấu hình virtual host phù hợp.

Một IP có thể phục vụ nhiều hostname qua TLS. Nếu client không gửi SNI hoặc gửi hostname khác, máy chủ có thể trả về chứng thư mặc định hoặc ứng dụng khác.

### 8.2. HTTP Host

Sau khi thiết lập kết nối, HTTP Host cho biết hostname mà client muốn truy cập. Với HTTP/1.1, đây là header Host. Với HTTP/2 và HTTP/3, thông tin tương đương được biểu diễn bằng pseudo-header authority.

SNI và HTTP Host thường cùng chỉ một hostname, nhưng chúng là hai phần khác nhau của quá trình kết nối. Cấu hình proxy sai có thể khiến chúng không nhất quán.

### 8.3. Default virtual host

Khi request không khớp hostname đã cấu hình, web server có thể trả về default virtual host. Phản hồi này không chứng minh rằng hostname tùy ý là một tài sản hợp lệ.

Trong quá trình kiểm kê, ghi rõ hostname đã được xác nhận từ DNS hoặc cấu hình và kết quả trả về khi sử dụng hostname đó. Không suy luận một danh sách đầy đủ từ phản hồi mặc định.

## 9. IPv4, IPv6 và các trường hợp đặc biệt

### 9.1. IPv4 và IPv6

IPv4 và IPv6 có thể cùng phục vụ một hostname. Chính sách firewall, logging và định tuyến giữa hai giao thức có thể khác nhau.

Khi kiểm kê, ghi riêng:

- Địa chỉ IPv4 và IPv6.
- Nguồn quan sát và thời điểm.
- Mạng hoặc provider sở hữu dải địa chỉ.
- Tài nguyên cloud hoặc endpoint liên quan.
- Trạng thái exposure và kiểm soát tương ứng.

Không giả định IPv6 được bảo vệ giống IPv4. Cần đối chiếu cấu hình firewall và security group cho từng giao thức.

### 9.2. Private IP và public IP

Private IP chỉ có ý nghĩa trong phạm vi mạng riêng hoặc mạng được kết nối. Một hostname nội bộ có thể phân giải sang private IP khi truy vấn từ mạng doanh nghiệp.

Ghi rõ loại địa chỉ, phạm vi mạng và nguồn truy vấn. Không đưa private IP vào danh sách mục tiêu Internet công khai nếu chưa xác định được bối cảnh và quyền kiểm thử.

### 9.3. NAT và địa chỉ đại diện

Nhiều máy nội bộ có thể đi ra Internet qua một public IP NAT. Một public IP không đồng nghĩa với một máy chủ. Cần dùng NAT table, flow log hoặc cloud network inventory để liên kết tới tài nguyên bên trong nếu có quyền truy cập.

### 9.4. Anycast và CDN

Anycast có thể khiến cùng một IP được phục vụ từ nhiều điểm hiện diện. CDN cũng có thể trả về địa chỉ khác nhau theo khu vực hoặc thời điểm.

Không coi sự khác biệt về IP là bằng chứng của thay đổi owner. Ghi lại resolver, vùng quan sát và nhà cung cấp nếu xác minh được.

### 9.5. IP dùng chung

Một địa chỉ có thể phục vụ nhiều khách hàng hoặc tenant. Reverse DNS, WHOIS/RDAP và thông tin ASN chỉ cung cấp manh mối về nhà mạng hoặc tổ chức quản lý dải IP, không xác định chắc chắn owner của từng ứng dụng.

Không quét toàn bộ IP hoặc thử virtual host ngoài phạm vi chỉ vì một hostname thuộc tổ chức phân giải tới IP đó.

## 10. Đánh giá độ tin cậy của ánh xạ

Mỗi quan hệ hostname-IP nên có độ tin cậy dựa trên nguồn và bằng chứng.

| Mức | Tiêu chí tham khảo | Cách sử dụng |
|---|---|---|
| Cao | Được xác nhận bởi DNS hiện hành và inventory/cấu hình của owner | Có thể dùng làm quan hệ đã xác minh |
| Trung bình | Có từ một nguồn kỹ thuật đáng tin cậy nhưng chưa đối chiếu owner | Giữ trạng thái cần xác nhận |
| Thấp | Dựa trên dữ liệu lịch sử, PTR, passive DNS hoặc suy luận gián tiếp | Chỉ dùng làm manh mối khám phá |
| Chưa rõ | Nguồn mâu thuẫn hoặc không xác định được thời điểm | Không dùng làm căn cứ cho hành động chủ động |

Độ tin cậy cần gắn với từng quan hệ và thời điểm, không nhất thiết gắn cho toàn bộ tài sản. Một hostname có thể có A record hiện hành độ tin cậy cao nhưng quan hệ với một owner cụ thể vẫn chưa được xác minh.

### 10.1. Xử lý dữ liệu mâu thuẫn

Nếu DNS công khai và cloud inventory cho kết quả khác nhau, hãy kiểm tra:

- Thời điểm đồng bộ và TTL.
- Split-horizon DNS hoặc resolver khác nhau.
- IP động, failover và load balancing.
- Record cũ hoặc cache chưa hết hạn.
- CDN, proxy và origin.
- Tài khoản cloud hoặc tenant chưa được đưa vào nguồn inventory.

Không ghi đè một kết quả bằng kết quả khác mà không lưu nguồn và thời điểm.

## 11. Bản ghi IP-host mapping nên có những trường nào?

Một bản ghi hữu ích cần trả lời được hostname nào liên kết với IP nào, bằng chứng từ đâu, tại thời điểm nào và ai chịu trách nhiệm xác minh.

| Trường | Nội dung |
|---|---|
| Mapping ID | Mã định danh quan hệ |
| Hostname/FQDN | Tên máy hoặc dịch vụ |
| IP address | IPv4 hoặc IPv6 |
| Record type | A, AAAA, CNAME, PTR hoặc quan hệ cấu hình |
| CNAME chain | Chuỗi bí danh nếu có |
| Port/protocol | Cổng và giao thức được xác nhận |
| Service/virtual host | Ứng dụng hoặc dịch vụ được xác định |
| Environment | Production, staging, development hoặc unknown |
| Provider/network | Nhà cung cấp, ASN hoặc cloud resource nếu xác minh được |
| Asset owner | Owner nghiệp vụ và kỹ thuật |
| Scope state | In-scope, out-of-scope, conditional hoặc unknown |
| Source | DNS, cloud inventory, TLS, configuration, log hoặc passive source |
| Observed at | Thời điểm quan sát |
| TTL | TTL của record nếu có |
| Confidence | Mức độ tin cậy |
| Evidence reference | ID tham chiếu tới bằng chứng |
| Review status | Confirmed, pending, stale hoặc disputed |

Ví dụ dữ liệu minh họa:

~~~yaml
mapping_id: MAP-001
hostname: portal.example.com
records:
  - type: A
    value: 203.0.113.20
    ttl: 300
  - type: AAAA
    value: 2001:db8:10::20
    ttl: 300
service:
  type: web_application
  environment: production
owner:
  team: customer-platform
scope_state: in_scope
evidence:
  source: authoritative_dns_and_cloud_inventory
  observed_at: "2026-11-20T09:30:00Z"
  confidence: high
review_status: confirmed
~~~

Ví dụ trên dùng tên miền và địa chỉ dành cho tài liệu. Trong inventory thật, dùng định danh tài sản và tham chiếu bằng chứng nội bộ; không đưa token, mật khẩu hoặc dữ liệu nhạy cảm vào bản ghi.

## 12. Phân tích thay đổi và phát hiện bất thường

So sánh mapping theo thời gian có thể giúp phát hiện:

- Hostname mới phân giải tới public IP.
- Hostname production bất ngờ trỏ sang IP hoặc provider khác.
- AAAA record mới xuất hiện nhưng chưa có kiểm soát IPv6.
- CNAME trỏ tới dịch vụ không còn được tổ chức quản lý.
- IP cũ vẫn còn trong cấu hình hoặc tài liệu.
- Một IP được chia sẻ bởi nhiều hostname chưa xác minh.
- Hostname biến mất khỏi DNS nhưng vẫn được tham chiếu trong ứng dụng hoặc chứng thư.
- PTR hoặc ASN thay đổi do nhà cung cấp chuyển dải.

Không phải mọi thay đổi đều là sự cố. Có thể là triển khai, chuyển vùng, thay CDN hoặc failover hợp lệ. Cần đối chiếu change ticket, owner và lịch triển khai trước khi kết luận.

### 12.1. Nhận diện DNS record mồ côi

Một record có thể trở thành mồ côi khi dịch vụ đích đã bị xóa nhưng CNAME hoặc A record vẫn còn. Nếu đích là dịch vụ bên thứ ba cho phép đăng ký lại tài nguyên, có thể phát sinh nguy cơ chiếm quyền hostname.

Quy trình xử lý:

1. Xác minh record còn tồn tại và ghi lại chuỗi phân giải.
2. Xác định dịch vụ đích và owner bằng nguồn được phép.
3. Kiểm tra xem dịch vụ còn được tổ chức sử dụng hay không.
4. Đánh giá phụ thuộc và nguy cơ chiếm quyền.
5. Yêu cầu owner xử lý record hoặc tài nguyên theo quy trình thay đổi.
6. Xác minh lại DNS sau khi khắc phục.

Không tự ý đăng ký tài nguyên ở nhà cung cấp hoặc thay đổi DNS nếu chưa có quyền quản lý.

## 13. Quy trình IP-host mapping có kiểm soát

Một quy trình vận hành có thể gồm các bước sau:

1. **Xác nhận phạm vi:** xác định domain, IP, cloud account, môi trường và phương pháp được phép.
2. **Thu thập danh mục ban đầu:** lấy hostname, IP và owner đã biết từ CMDB hoặc nguồn chính thức.
3. **Thu thập DNS:** ghi A, AAAA, CNAME, PTR và các record liên quan từ resolver phù hợp.
4. **Đối chiếu hạ tầng:** liên kết IP với cloud resource, load balancer, CDN, NAT hoặc provider.
5. **Xác định virtual host:** dùng DNS, TLS, cấu hình proxy và dữ liệu ứng dụng được phép.
6. **Xác minh có kiểm soát:** chỉ thực hiện truy vấn hoặc request chủ động trên mục tiêu được phê duyệt.
7. **Chuẩn hóa và gắn bằng chứng:** lưu nguồn, thời điểm, TTL, độ tin cậy và trạng thái phạm vi.
8. **Đối chiếu với danh mục:** phát hiện hostname hoặc IP mới, record cũ và quan hệ chưa xác minh.
9. **Giao owner xử lý:** phân loại, đánh giá rủi ro và tạo việc khắc phục.
10. **Theo dõi thay đổi:** cập nhật khi DNS, cloud, CDN hoặc kiến trúc thay đổi.

### 13.1. Giới hạn an toàn khi khám phá

- Không quét dải IP rộng chỉ vì một IP trong dải có liên quan tới tổ chức.
- Không thử hostname ngẫu nhiên trên IP dùng chung hoặc CDN.
- Không truy cập origin bằng IP suy đoán.
- Không gửi payload, thử đăng nhập hoặc khai thác trong bước mapping cơ bản.
- Giới hạn tốc độ và số lượng request theo phê duyệt.
- Dừng khi có dấu hiệu tác động tới dịch vụ hoặc phát hiện mục tiêu ngoài phạm vi.
- Lưu bằng chứng tối thiểu và tránh thu thập dữ liệu người dùng không cần thiết.

IP-host mapping giúp mô tả bề mặt quan sát được. Các bước kiểm thử lỗ hổng hoặc khai thác cần phạm vi và ủy quyền riêng.

## 14. Ví dụ thực tế: lập bản đồ hostname qua CDN

Một tổ chức có hostname portal.example.com và api.example.com. Cả hai được cấu hình qua một CDN. Nhóm kiểm kê muốn xác định quan hệ giữa hostname, edge IP và ứng dụng phía sau.

Quy trình:

1. Tra cứu DNS trong phạm vi được phép và ghi nhận CNAME của từng hostname.
2. Ghi các A và AAAA record mà resolver trả về, kèm resolver, TTL và thời điểm.
3. Đối chiếu hostname với cấu hình CDN/WAF được owner cung cấp để xác định edge service.
4. Đối chiếu cấu hình load balancer và origin inventory để hiểu tuyến kết nối phía sau.
5. Xác định virtual host, listener và ứng dụng bằng cấu hình được phép đọc.
6. Ghi rõ IP quan sát là edge, load balancer hay origin; không gộp chúng thành một tài sản.
7. Xác minh owner và trạng thái phạm vi cho từng lớp.
8. Cập nhật mapping và theo dõi thay đổi khi CDN hoặc origin được chuyển đổi.

Kết quả có thể là:

~~~text
portal.example.com --> CDN edge --> portal load balancer --> portal app
api.example.com    --> CDN edge --> API load balancer    --> API service
~~~

Sơ đồ chỉ minh họa kiến trúc. Một IP edge có thể được dùng chung bởi nhiều hostname và khách hàng; không dùng IP đó để suy ra danh sách tài sản đầy đủ.

## 15. Checklist kiểm tra IP và host mapping

Trước khi hoàn tất một đợt mapping, hãy kiểm tra:

- [ ] Phạm vi domain, IP, môi trường và phương pháp đã được xác nhận.
- [ ] Danh sách hostname có FQDN và trạng thái owner.
- [ ] A và AAAA record đã được kiểm tra.
- [ ] CNAME chain được lưu đầy đủ.
- [ ] PTR được dùng như manh mối và không coi là bằng chứng owner duy nhất.
- [ ] Resolver và thời điểm quan sát được ghi lại.
- [ ] TTL và khả năng DNS động được xem xét.
- [ ] CDN, WAF, load balancer, NAT và origin được phân biệt.
- [ ] IP dùng chung và virtual host được xử lý thận trọng.
- [ ] SNI và HTTP Host được hiểu đúng khi xác minh HTTPS.
- [ ] IPv4 và IPv6 được đánh giá riêng.
- [ ] Mapping có nguồn, bằng chứng và độ tin cậy.
- [ ] Tài sản chưa xác minh được giữ trạng thái unknown.
- [ ] Tài sản ngoài phạm vi không bị kiểm tra chủ động.
- [ ] Thay đổi DNS được đối chiếu với owner và lịch triển khai.
- [ ] Phát hiện record mồ côi được giao xử lý và xác minh sau khắc phục.

## 16. Những sai lầm thường gặp

**Coi một hostname chỉ có một IP:** DNS có thể trả về nhiều địa chỉ theo giao thức, vùng địa lý, thời điểm hoặc chính sách cân bằng tải.

**Coi một IP chỉ có một hostname:** virtual hosting, CDN và reverse proxy cho phép nhiều hostname dùng chung IP.

**Chỉ tra cứu IPv4:** bỏ qua AAAA có thể khiến endpoint IPv6 không được ghi nhận và kiểm soát.

**Coi PTR là nguồn sự thật:** PTR có thể cũ, thiếu hoặc chỉ là tên kỹ thuật chung.

**Coi IP CDN là origin:** IP edge thường không xác định được máy chủ ứng dụng phía sau.

**Gộp edge, load balancer và origin thành một tài sản:** mỗi lớp có owner, ranh giới và kiểm soát khác nhau.

**Không lưu thời điểm và resolver:** kết quả DNS thay đổi theo cache, vị trí và thời gian; thiếu bối cảnh khiến dữ liệu khó tái kiểm tra.

**Thử hostname ngẫu nhiên trên IP dùng chung:** việc này có thể chạm tới tenant hoặc tài sản ngoài phạm vi.

**Xem mapping là bằng chứng quyền sở hữu:** quan hệ DNS hoặc TLS chỉ là bằng chứng kỹ thuật; owner cần được xác minh bằng nguồn quản lý phù hợp.

**Không theo dõi record cũ:** bản ghi còn tồn tại sau khi dịch vụ kết thúc có thể tạo exposure hoặc nguy cơ chiếm quyền hostname.

## 17. Kết luận

IP và host mapping là nền tảng để hiểu hostname, địa chỉ mạng, dịch vụ và các lớp hạ tầng đang tạo nên attack surface. Việc lập bản đồ chính xác cần kết hợp DNS, cloud inventory, cấu hình CDN/WAF, load balancer, TLS, log và danh mục tài sản.

Mỗi quan hệ cần có nguồn, thời điểm, TTL, độ tin cậy, owner và trạng thái phạm vi. Phân biệt rõ edge với origin, IP dùng chung với tài sản riêng, IPv4 với IPv6 và dữ liệu hiện hành với lịch sử giúp tránh kết luận sai. Khi thực hiện trong phạm vi được ủy quyền và cập nhật liên tục, IP-host mapping hỗ trợ phát hiện tài sản mới, phân tích đường tấn công và ưu tiên xử lý exposure.

## Thuật ngữ cần nhớ

- **IP mapping:** xác định quan hệ giữa địa chỉ IP và dịch vụ hoặc tài sản mạng.
- **Host mapping:** xác định hostname, FQDN và virtual host được phục vụ qua hạ tầng.
- **FQDN:** tên miền đầy đủ của một host.
- **A/AAAA:** bản ghi DNS ánh xạ hostname tới IPv4/IPv6.
- **CNAME:** bản ghi bí danh trỏ tới hostname khác.
- **PTR:** bản ghi reverse DNS ánh xạ IP tới hostname.
- **TTL:** thời gian resolver có thể lưu câu trả lời DNS.
- **SNI:** hostname client gửi trong TLS handshake.
- **Virtual hosting:** phục vụ nhiều hostname hoặc ứng dụng trên cùng endpoint.
- **CDN edge:** điểm hiện diện của mạng phân phối nội dung nhận request từ client.
- **Origin:** máy chủ hoặc dịch vụ nguồn phía sau CDN/reverse proxy.
- **Split-horizon DNS:** trả về câu trả lời DNS khác nhau tùy resolver hoặc mạng truy vấn.

