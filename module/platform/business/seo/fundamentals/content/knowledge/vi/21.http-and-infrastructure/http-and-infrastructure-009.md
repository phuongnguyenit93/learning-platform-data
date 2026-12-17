# Phân tích DNS, thời gian ngừng hoạt động và lỗi kết nối

DNS, khả năng kết nối và tính ổn định của máy chủ là lớp nền tảng để người dùng và công cụ tìm kiếm truy cập website. Một trang có nội dung tốt vẫn có thể mất lượt truy cập tự nhiên nếu tên miền không phân giải được, máy chủ thường xuyên timeout, chứng chỉ TLS hết hạn hoặc hệ thống CDN và firewall chặn nhầm crawler.

Sự cố hạ tầng thường biểu hiện khác nhau ở từng lớp. DNS lỗi có thể khiến trình duyệt không tìm được địa chỉ IP nên chưa thể gửi HTTP request. Lỗi TCP hoặc TLS khiến kết nối không thiết lập được hoặc không hoàn tất bắt tay bảo mật. Lỗi HTTP như 500, 502, 503 hay 504 xảy ra sau khi đã kết nối đến một máy chủ có thể trả phản hồi. Nếu không phân biệt được các lớp này, đội vận hành có thể sửa sai nơi, kéo dài downtime và làm quá trình crawl, indexing bị gián đoạn.

Bài học này hướng dẫn phân tích DNS, thời gian ngừng hoạt động và lỗi kết nối trong bối cảnh SEO. Nội dung đi từ chuỗi phân giải tên miền, record và cache DNS, qua TCP/TLS/CDN/HTTP, đến tác động của downtime với Googlebot. Người học sẽ thực hành các lệnh kiểm tra, đọc tín hiệu Search Console và server logs, xây dựng ma trận chẩn đoán, khôi phục website và thiết lập giám sát để giảm rủi ro tái diễn.

## 1. DNS, kết nối và HTTP trong đường đi của một request

Khi người dùng mở https://www.example.com/bai-viet/, trình duyệt cần hoàn thành nhiều bước trước khi hiển thị nội dung:

1. Phân tích URL để xác định scheme, hostname, port và path.
2. Phân giải hostname thành địa chỉ IP bằng DNS nếu chưa có kết quả phù hợp trong cache.
3. Thiết lập kết nối mạng đến IP và port, thường là TCP port 443 với HTTPS.
4. Thực hiện TLS handshake để xác minh máy chủ và thiết lập kênh mã hóa.
5. Gửi HTTP request.
6. Nhận status code, headers và nội dung phản hồi.
7. Phân tích HTML, tải tài nguyên và render trang.

HTTP/3 sử dụng QUIC trên UDP thay vì TCP theo cách truyền thống, nhưng vẫn cần phân giải DNS, thiết lập kết nối bảo mật và trao đổi HTTP. Vì vậy, không nên giả định mọi request HTTPS đều đi qua TCP trong mọi môi trường.

### 1.1. Phân biệt các lớp lỗi

| Lớp | Nhiệm vụ | Ví dụ sự cố |
|---|---|---|
| DNS | Tìm địa chỉ IP cho hostname | NXDOMAIN, SERVFAIL, timeout |
| TCP/QUIC | Thiết lập đường truyền | Connection refused, timeout, reset |
| TLS | Xác minh máy chủ và mã hóa | Certificate expired, hostname mismatch |
| HTTP | Trao đổi request và response | 403, 404, 429, 500, 503, 504 |
| Ứng dụng | Tạo nội dung và xử lý nghiệp vụ | API lỗi, database chậm, render thiếu |
| CDN/WAF | Phân phối và bảo vệ request | Cache sai, bot bị chặn, origin timeout |

DNS lỗi thường xảy ra trước HTTP, nên không có HTTP status code từ website cho request đó. Ngược lại, nếu nhận được 503 thì DNS và kết nối đến một thành phần HTTP đã đi đủ xa để có phản hồi.

### 1.2. Vì sao phân biệt lớp lỗi quan trọng với SEO?

- Nếu DNS không phân giải được, Googlebot không thể truy cập hostname để crawl trang.
- Nếu TLS handshake thất bại, bot không thể đọc nội dung HTTPS.
- Nếu máy chủ trả 5xx hoặc timeout, Googlebot có thể giảm tốc độ crawl để tránh gây thêm tải.
- Nếu WAF trả 403 cho Googlebot hợp lệ, người dùng có thể truy cập trong khi crawler bị chặn.
- Nếu trang bảo trì trả 200 với nội dung rỗng, công cụ tìm kiếm có thể xử lý nó như một trang thành công nhưng không có nội dung mong muốn.

Mỗi nguyên nhân cần một cách khắc phục khác nhau. Đổi canonical, gửi lại sitemap hoặc viết lại nội dung không giải quyết được DNS hay kết nối máy chủ bị lỗi.

## 2. DNS hoạt động như thế nào?

DNS (Domain Name System) là hệ thống phân giải tên miền thành thông tin định tuyến, thường là địa chỉ IP. Người dùng nhập hostname dễ nhớ; trình duyệt và hệ điều hành cần địa chỉ mạng để kết nối.

### 2.1. Các thành phần tham gia phân giải

Một luồng DNS điển hình gồm:

1. **Stub resolver:** thành phần trên thiết bị hoặc hệ điều hành gửi yêu cầu DNS.
2. **Recursive resolver:** máy chủ DNS thực hiện truy vấn thay người dùng và lưu cache.
3. **Root DNS server:** chỉ dẫn resolver đến máy chủ quản lý TLD.
4. **TLD nameserver:** chỉ dẫn đến authoritative nameserver của domain.
5. **Authoritative nameserver:** trả record có thẩm quyền cho zone được quản lý.

Trong thực tế, recursive resolver có thể đã cache câu trả lời nên không cần truy vấn lại toàn bộ chuỗi mỗi lần.

### 2.2. DNS cache và TTL

TTL (Time to Live) quy định khoảng thời gian một DNS record có thể được cache trước khi cần làm mới. TTL thường được biểu diễn bằng giây.

Ví dụ:
- TTL 300 giây tương đương 5 phút.
- TTL 3600 giây tương đương 1 giờ.
- TTL 86400 giây tương đương 24 giờ.

TTL thấp có thể giúp thay đổi DNS được nhận biết sớm hơn sau khi cache hết hạn, nhưng làm tăng số truy vấn DNS. TTL cao giảm tải truy vấn nhưng có thể khiến một số resolver tiếp tục dùng địa chỉ cũ lâu hơn sau khi thay đổi.

Không phải mọi resolver đều làm mới đúng cùng thời điểm. Ngoài TTL dương, DNS còn có negative caching cho câu trả lời như NXDOMAIN hoặc NODATA. Vì vậy, sửa record không có nghĩa tất cả người dùng lập tức nhận kết quả mới.

### 2.3. DNS propagation không phải một thao tác đồng bộ toàn Internet

Cụm từ DNS propagation thường được dùng để mô tả khoảng thời gian các resolver cập nhật cache sau khi record hoặc delegation thay đổi. Thực chất, resolver làm mới dữ liệu theo TTL, cache và cơ chế riêng.

Khi chuyển IP:
- Resolver còn cache record cũ có thể tiếp tục kết nối IP cũ.
- Resolver đã hết TTL có thể nhận IP mới.
- Một số người dùng truy cập được trong khi nơi khác vẫn gặp lỗi.
- CDN, ISP và resolver doanh nghiệp có thể có cache khác nhau.

Vì vậy, kiểm tra từ một máy tính hoặc một DNS resolver chưa đủ để kết luận thay đổi đã được nhìn thấy đồng nhất.

### 2.4. DNS công khai và DNS nội bộ

Doanh nghiệp có thể sử dụng split-horizon DNS: cùng một hostname trả IP khác nhau tùy mạng nội bộ hay bên ngoài. Điều này hữu ích cho hệ thống private, nhưng có thể gây lỗi nếu cấu hình nhầm hostname public.

Hãy kiểm tra từ:
- Mạng văn phòng.
- Mạng di động.
- Resolver công cộng.
- Vùng địa lý khác.
- Mạng hoặc môi trường crawler khi có thể xác minh.

Nếu website chỉ phân giải được trong VPN nội bộ, Googlebot và người dùng Internet công cộng sẽ không truy cập được.

## 3. Các DNS record thường gặp trong vận hành website

Record DNS xác định cách hostname được phân giải và một số chính sách liên quan.

| Record | Vai trò | Lưu ý vận hành |
|---|---|---|
| A | Ánh xạ hostname đến địa chỉ IPv4 | Kiểm tra IP đúng và còn hoạt động |
| AAAA | Ánh xạ hostname đến địa chỉ IPv6 | Không để IPv6 lỗi trong khi IPv4 vẫn chạy |
| CNAME | Bí danh trỏ đến hostname khác | Không tạo chuỗi alias dài hoặc vòng lặp |
| NS | Chỉ định nameserver có thẩm quyền | Delegation sai có thể làm domain không phân giải |
| SOA | Thông tin quản trị zone và tham số refresh | Kiểm tra serial và authoritative zone |
| TXT | Lưu văn bản xác minh/chính sách như SPF, DKIM, DMARC | Không xóa record xác minh khi thay đổi DNS |
| MX | Chỉ định máy chủ nhận email | Không ảnh hưởng trực tiếp web nhưng cần giữ khi migration |
| CAA | Giới hạn CA được phép cấp chứng chỉ | Cấu hình sai có thể ảnh hưởng cấp mới TLS |

### 3.1. A và AAAA

A record cung cấp IPv4; AAAA cung cấp IPv6. Nếu hostname có cả hai, client có thể thử kết nối theo khả năng mạng và thuật toán lựa chọn địa chỉ.

Một lỗi phổ biến là IPv4 hoạt động nhưng IPv6 trỏ đến máy chủ cũ hoặc firewall chưa mở. Một số người dùng truy cập tốt, số khác gặp timeout tùy mạng và cách client chọn IP.

Kiểm tra riêng từng loại record và thử kết nối đến cả hai đường mạng khi có thể.

### 3.2. CNAME và hostname đích

CNAME cho biết hostname là alias của một hostname khác. Ví dụ www.example.com có thể trỏ đến hostname do CDN cung cấp.

Nếu CNAME đích bị xóa, sai hoặc không phân giải được, hostname nguồn cũng có thể không truy cập được. Khi điều tra, phải theo toàn bộ chuỗi CNAME đến địa chỉ cuối, không chỉ nhìn record đầu tiên.

### 3.3. NS và delegation

NS record xác định nameserver quản lý zone. Nếu registrar hoặc parent zone trỏ đến nameserver cũ trong khi record mới đã được tạo ở nameserver khác, resolver có thể nhận dữ liệu không nhất quán.

Khi chuyển nhà cung cấp DNS, kiểm tra:
- Nameserver tại registrar.
- Delegation từ parent zone.
- Zone trên authoritative nameserver mới.
- Record quan trọng đã được sao chép đầy đủ.
- DNSSEC DS record nếu đang bật.

### 3.4. SOA và serial

SOA chứa thông tin quản trị zone, trong đó có serial dùng để nhận biết phiên bản zone trong nhiều mô hình DNS. Với hệ thống authoritative có secondary nameserver, serial và quá trình đồng bộ zone cần nhất quán.

Lỗi đồng bộ authoritative có thể khiến các nameserver trả lời khác nhau. Dùng truy vấn trực tiếp từng nameserver để kiểm tra.

### 3.5. DNSSEC

DNSSEC bổ sung cơ chế xác thực tính toàn vẹn và nguồn gốc dữ liệu DNS. Nếu DS ở parent zone không khớp với DNSKEY của zone, resolver xác thực có thể trả SERVFAIL dù record có vẻ tồn tại trên authoritative server.

Khi bật hoặc thay đổi DNSSEC:
- Kiểm tra DS và DNSKEY.
- Xác minh quy trình rollover key.
- Kiểm tra trạng thái validation qua resolver.
- Không xóa DNSSEC record một cách tùy tiện khi chưa hiểu ảnh hưởng delegation.

DNSSEC sai có thể khiến domain không phân giải được với resolver có validation.

## 4. Nhận diện các kết quả và lỗi DNS

Các lỗi DNS không giống nhau. Mã phản hồi giúp khoanh vùng nguyên nhân.

| Kết quả | Ý nghĩa khái quát | Hướng kiểm tra |
|---|---|---|
| NOERROR có answer | Truy vấn thành công và có record phù hợp | Kiểm tra IP/hostname có đúng |
| NOERROR, không có answer (NODATA) | Tên tồn tại nhưng không có record loại được hỏi | Kiểm tra A/AAAA/CNAME và zone |
| NXDOMAIN | Tên được hỏi không tồn tại theo DNS | Kiểm tra hostname, zone và record |
| SERVFAIL | Resolver không thể hoàn tất truy vấn | DNSSEC, authoritative server, delegation |
| REFUSED | Server từ chối truy vấn | ACL, policy và loại resolver |
| Timeout | Không nhận phản hồi trong thời gian chờ | Network, firewall, nameserver availability |
| CNAME chain lỗi | Alias không phân giải đến đích hợp lệ | Theo từng CNAME đến cuối |
| Stale answer | Resolver còn dùng dữ liệu cache cũ | TTL, negative cache và resolver |

### 4.1. NXDOMAIN

NXDOMAIN có nghĩa hostname được hỏi không tồn tại theo câu trả lời DNS. Các nguyên nhân có thể:
- Gõ sai hostname.
- Record bị xóa.
- Zone chưa được tạo.
- Subdomain chưa được khai báo.
- Delegation sai.
- Resolver đang giữ negative cache từ trước.

Nếu www.example.com trả NXDOMAIN nhưng example.com hoạt động, kiểm tra record cho www riêng biệt.

### 4.2. NODATA

NODATA không giống NXDOMAIN. Tên có thể tồn tại nhưng không có record của loại được hỏi. Ví dụ domain có A nhưng không có AAAA.

Nếu công cụ chỉ hỏi AAAA, NODATA không có nghĩa toàn bộ website không truy cập được. Cần kiểm tra record phù hợp và hành vi client.

### 4.3. SERVFAIL

SERVFAIL là lỗi tổng quát khi resolver không thể hoàn tất truy vấn. Nguyên nhân thường gặp:
- DNSSEC validation thất bại.
- Authoritative nameserver không phản hồi.
- Delegation hoặc zone bị lỗi.
- Cấu hình nameserver không đồng nhất.
- Resolver không thể truy vấn upstream.

Không tự động thêm A record khi thấy SERVFAIL. Cần xác định lớp gây lỗi bằng cách hỏi nhiều resolver và truy vấn authoritative nameserver trực tiếp.

### 4.4. Timeout và REFUSED

Timeout cho biết không nhận được phản hồi trong khoảng thời gian chờ; REFUSED cho biết máy chủ chủ động từ chối truy vấn. Có thể do firewall, ACL, cấu hình recursion hoặc nameserver quá tải.

Một authoritative nameserver không nên mở recursion công khai nếu không có nhu cầu và kiểm soát phù hợp. Khi điều tra, phân biệt recursive resolver với authoritative server.

## 5. TTL, thay đổi DNS và kế hoạch migration

Thay đổi DNS là hoạt động cần lập kế hoạch, đặc biệt khi chuyển IP, CDN, nameserver hoặc nhà cung cấp hosting.

### 5.1. Chuẩn bị trước khi chuyển IP

Quy trình tham khảo:
1. Kiểm kê toàn bộ record cần giữ.
2. Xác nhận máy chủ đích đã sẵn sàng.
3. Kiểm tra HTTPS, redirect và nội dung trên IP mới bằng cách phù hợp.
4. Giảm TTL trước thời điểm chuyển nếu cần giảm thời gian cache cũ.
5. Chờ ít nhất khoảng TTL cũ trước khi chuyển, có dự phòng cho resolver và cache khác.
6. Thay A/AAAA hoặc CNAME theo kế hoạch.
7. Kiểm tra từ nhiều resolver và mạng.
8. Theo dõi traffic, lỗi và log trên cả máy chủ cũ lẫn mới.
9. Chỉ ngừng máy chủ cũ khi lưu lượng và thời gian cache cũ đã được đánh giá an toàn.

Giảm TTL ngay sát thời điểm chuyển không xóa được cache đã lưu với TTL cũ. Cần tính ngược thời gian chuẩn bị.

### 5.2. Chuyển nameserver

Khi đổi NS:
- Sao chép A, AAAA, CNAME, MX, TXT, CAA và các record cần thiết.
- Kiểm tra subdomain.
- Kiểm tra record xác minh Search Console hoặc dịch vụ bên thứ ba.
- Kiểm tra DNSSEC và DS.
- Xác nhận authoritative nameserver mới trả zone chính xác.
- Chỉ cập nhật delegation khi zone mới sẵn sàng.

Đừng chỉ sao chép record web và bỏ sót TXT hoặc MX nếu domain còn dùng email, xác minh hoặc các dịch vụ khác.

### 5.3. Chuyển CDN

Khi thay CDN, hostname có thể đổi CNAME hoặc IP đích. Cần kiểm tra:
- CNAME chain.
- SSL certificate.
- Origin hostname.
- Host header.
- Cache rules.
- Redirect.
- WAF và bot management.
- IPv4/IPv6.
- DNS TTL.
- Health check của origin.

Nếu CDN mới trả 403 hoặc 5xx cho bot, DNS đã hoạt động nhưng website vẫn có thể mất crawl.

### 5.4. Giữ domain cũ khi đổi domain

Nếu website đổi domain, cần duy trì domain cũ và redirect từng URL tương đương đến URL mới. Không chỉ chuyển DNS domain cũ sang máy chủ mới rồi để nội dung biến mất.

Đảm bảo:
- Domain cũ vẫn phân giải.
- TLS certificate của domain cũ còn hợp lệ.
- Redirect 301/308 đi đến URL tương đương.
- Không tạo redirect chain dài.
- Internal links và sitemap dùng domain mới.
- Hreflang và canonical cập nhật phù hợp.
- Theo dõi cả hai domain trong Search Console.

DNS migration và site migration là hai công việc liên quan nhưng khác nhau. Thay đổi DNS không tự động chuyển tín hiệu SEO nếu URL và redirect không được xử lý.

## 6. Kết nối mạng: TCP, QUIC và TLS

Sau khi DNS trả địa chỉ, client cần thiết lập kết nối đến máy chủ.

### 6.1. Connection refused

Connection refused thường có nghĩa đích mạng có thể phản hồi nhưng không có dịch vụ lắng nghe ở port được yêu cầu hoặc firewall chủ động từ chối.

Kiểm tra:
- Web server có đang chạy không?
- Port 80/443 có được bind không?
- Firewall có cho phép không?
- Load balancer có listener đúng không?
- Container hoặc service có restart không?
- Health check có loại backend khỏi pool không?

### 6.2. Connection timeout

Timeout xảy ra khi kết nối hoặc phản hồi không đến trong thời gian chờ. Nguyên nhân:
- Route mạng lỗi.
- Firewall drop packet.
- Server quá tải.
- Load balancer không có backend khỏe.
- Origin phản hồi chậm.
- DNS trỏ đến IP không còn hoạt động.
- IPv6 path lỗi.

Timeout khác refused: refused thường có phản hồi từ chối rõ; timeout thường không có phản hồi kịp thời.

### 6.3. Connection reset

Connection reset nghĩa kết nối bị đóng đột ngột. Có thể do:
- Server process crash.
- Reverse proxy đóng kết nối.
- Firewall hoặc middlebox reset.
- TLS negotiation thất bại.
- Server quá tải hoặc giới hạn kết nối.

Cần đối chiếu client error với log proxy, load balancer và origin tại cùng thời điểm.

### 6.4. TLS handshake và chứng chỉ

HTTPS yêu cầu TLS handshake trước khi gửi HTTP request được mã hóa. Các lỗi thường gặp:
- Chứng chỉ hết hạn.
- Hostname không khớp Subject Alternative Name.
- Thiếu intermediate certificate.
- Certificate chain không được tin cậy.
- Cấu hình protocol/cipher không tương thích.
- SNI không được xử lý đúng.
- TLS termination ở CDN sai cấu hình.

Kiểm tra chứng chỉ cho đúng hostname và đúng endpoint mà client kết nối. Website có thể có certificate hợp lệ ở origin nhưng certificate ở CDN đã hết hạn, hoặc ngược lại.

### 6.5. SNI và nhiều hostname trên cùng IP

Server có thể phục vụ nhiều domain trên cùng IP. SNI cho phép client cho biết hostname cần kết nối trong quá trình TLS handshake. Nếu cấu hình virtual host hoặc SNI sai, client có thể nhận certificate của domain khác.

Khi kiểm tra IP trực tiếp, phải truyền đúng hostname/SNI và Host header. Nếu không, kết quả có thể khác request thực tế đến domain.

### 6.6. HTTP/2 và HTTP/3

Một website có thể phục vụ HTTP/1.1, HTTP/2 hoặc HTTP/3 tùy client và hạ tầng. Lỗi chỉ xuất hiện trên một protocol có thể liên quan cấu hình CDN, proxy hoặc network path.

Không nên kết luận website không truy cập được chỉ vì một công cụ không hỗ trợ HTTP/3. Hãy kiểm tra bằng client tương thích và so sánh với HTTP/2 hoặc HTTP/1.1 khi cần.

## 7. Các HTTP status code liên quan đến downtime và crawl

Status code cho biết server xử lý request thế nào. Một số mã có ý nghĩa đặc biệt với SEO.

| Status | Ý nghĩa | Cách xử lý trong bối cảnh SEO |
|---|---|---|
| 200 | Request thành công | Đảm bảo nội dung thật sự hợp lệ, không phải trang bảo trì rỗng |
| 301/308 | Redirect vĩnh viễn | Dùng khi URL đã thay đổi vĩnh viễn và có đích tương đương |
| 302/307 | Redirect tạm thời | Dùng cho thay đổi tạm thời có chủ đích |
| 400 | Request không hợp lệ | Kiểm tra URL, proxy và request parser |
| 401 | Cần xác thực | Xác định trang có thực sự công khai không |
| 403 | Bị từ chối | Kiểm tra quyền, WAF, firewall và bot policy |
| 404 | Không tìm thấy | Chỉ dùng khi tài nguyên không tồn tại |
| 410 | Đã bị gỡ vĩnh viễn | Dùng khi tài nguyên đã bị loại bỏ vĩnh viễn |
| 429 | Quá nhiều request | Kiểm tra rate limit và Retry-After |
| 500 | Lỗi ứng dụng/máy chủ | Điều tra log và dependency |
| 502 | Gateway nhận phản hồi không hợp lệ từ upstream | Kiểm tra reverse proxy và origin |
| 503 | Dịch vụ tạm thời không sẵn sàng | Có thể dùng trong bảo trì hoặc quá tải; cân nhắc Retry-After |
| 504 | Gateway timeout khi chờ upstream | Kiểm tra thời gian xử lý và kết nối origin |

### 7.1. 5xx và khả năng crawl

Khi Googlebot gặp nhiều lỗi máy chủ hoặc network timeout, Google có thể giảm tốc độ crawl để tránh làm tình trạng quá tải nặng hơn. Nếu sự cố kéo dài, URL có thể dần bị ảnh hưởng trong chỉ mục.

Một vài lỗi 5xx ngắn hạn không đồng nghĩa toàn bộ website sẽ bị loại khỏi index. Cần đánh giá:
- Tỷ lệ lỗi.
- Thời lượng sự cố.
- Phạm vi URL.
- Tần suất Googlebot gặp lỗi.
- Tình trạng máy chủ theo thời gian.
- Các lần crawl và trạng thái index sau đó.

### 7.2. 503 cho bảo trì hoặc quá tải tạm thời

Nếu website cần bảo trì ngắn hạn, 503 Service Unavailable thường phù hợp hơn việc trả 200 với trang bảo trì hoặc trả 404 cho toàn bộ URL.

Có thể gửi Retry-After để gợi ý thời điểm thử lại:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 3600
Content-Type: text/html; charset=utf-8
~~~

Giá trị 3600 là ví dụ một giờ. Chỉ khai báo khoảng thời gian dự kiến có căn cứ; không dùng Retry-After như bảo đảm crawler sẽ quay lại đúng giây đó.

Giữ nguyên URL và phục vụ 503 trong thời gian bảo trì tạm thời. Khi dịch vụ phục hồi, trả nội dung thật với status phù hợp.

### 7.3. Không trả 200 cho trang bảo trì rỗng

Nếu trang bảo trì trả 200 nhưng chỉ có thông báo “đang nâng cấp”, công cụ tìm kiếm có thể xem đó là nội dung thành công và xử lý trang không như mong muốn.

Hãy trả 503 cho downtime tạm thời. Không đổi toàn bộ URL thành 404 hoặc redirect về trang chủ chỉ để hiển thị thông báo bảo trì.

### 7.4. Không dùng 404 cho sự cố tạm thời

Nếu database hoặc API tạm thời không hoạt động, không nên trả 404 cho tất cả trang sản phẩm. 404 có nghĩa tài nguyên không tồn tại; sự cố hạ tầng không phải bằng chứng trang đã bị xóa.

Hãy trả status phản ánh đúng bản chất sự cố, thường là 5xx khi máy chủ không thể phục vụ request.

### 7.5. 429 và giới hạn tốc độ

429 cho biết client gửi quá nhiều request theo chính sách giới hạn. Có thể áp dụng cho crawler hoặc người dùng, nhưng cần bảo đảm:
- Không chặn nhầm Googlebot hợp lệ.
- Rate limit có ngưỡng hợp lý.
- Retry-After được sử dụng khi phù hợp.
- CDN và origin không áp dụng hai chính sách xung đột.
- Log cho biết rule nào tạo 429.

Nếu website bị quá tải, tăng capacity hoặc cache có thể phù hợp hơn việc giới hạn mọi request quá chặt.

## 8. CDN, reverse proxy, load balancer và WAF

Nhiều website không kết nối trực tiếp người dùng đến origin server. Request có thể đi qua nhiều lớp trung gian.

### 8.1. CDN

CDN phân phối nội dung gần người dùng, cache tài nguyên và có thể xử lý TLS. CDN giúp cải thiện tốc độ và giảm tải origin, nhưng cấu hình sai có thể gây:
- DNS trỏ sai CDN hostname.
- Certificate không hợp lệ.
- Cache HTML cũ.
- Origin không truy cập được.
- Header hoặc redirect sai.
- Bot bị chặn.
- Khác biệt theo vùng địa lý.

Khi một số người dùng truy cập được và số khác không, hãy so sánh edge location và cache status.

### 8.2. Reverse proxy

Reverse proxy nhận request rồi chuyển đến ứng dụng hoặc origin. Lỗi 502/504 thường có thể phát sinh tại lớp này.

Kiểm tra:
- Upstream hostname/IP.
- Port và protocol.
- TLS giữa proxy và origin.
- Timeout.
- Connection pool.
- Health check.
- Header Host và forwarded headers.
- DNS cache của proxy.

### 8.3. Load balancer

Load balancer phân phối request đến nhiều backend. Một backend lỗi có thể khiến tỷ lệ 5xx tăng dù phần lớn máy chủ vẫn hoạt động.

Kiểm tra:
- Health check status.
- Backend pool.
- Phân phối request.
- Session affinity nếu có.
- Vùng triển khai.
- Connection draining khi deploy.
- Khả năng phục vụ khi một node mất.

### 8.4. WAF và bot management

WAF có thể chặn request dựa trên IP, ASN, user-agent, hành vi hoặc rule bảo mật. Một rule quá chặt có thể trả 403 hoặc challenge cho Googlebot hợp lệ.

Cần:
- Xác minh Googlebot thật bằng quy trình reverse DNS rồi forward DNS hoặc danh sách IP chính thức.
- Kiểm tra WAF event logs.
- Xem rule nào khớp request.
- Không tin user-agent tự khai báo.
- Tạo exception có phạm vi hẹp khi đã xác minh.
- Không tắt toàn bộ WAF chỉ vì crawler gặp lỗi.

Googlebot có nhiều loại crawler phục vụ các sản phẩm khác nhau. Hãy xác định loại bot và mục đích trước khi thay đổi chính sách.

### 8.5. Khác biệt giữa edge và origin

Khi điều tra:
- Gọi domain công khai để kiểm tra edge.
- Kiểm tra origin qua phương thức được cấp quyền và giữ đúng Host/SNI.
- So sánh response headers.
- So sánh body và status.
- Kiểm tra cache hit/miss.
- Đối chiếu log CDN và origin.

Không truy cập hoặc thay đổi firewall, origin hay DNS ngoài phạm vi được cấp quyền. Việc kiểm tra phải tuân theo quy trình vận hành của hệ thống.

## 9. Tác động của DNS và downtime đến SEO

Sự cố hạ tầng có thể ảnh hưởng từ khả năng truy cập đến crawl, index và traffic.

### 9.1. DNS failure

Nếu hostname không phân giải được:
- Người dùng không thể kết nối website qua hostname đó.
- Googlebot không thể truy cập URL.
- Không có HTTP status từ website cho request thất bại ở bước DNS.
- Crawl Stats có thể ghi nhận lỗi DNS hoặc host availability.
- Sự cố kéo dài có thể ảnh hưởng việc crawl và trạng thái URL.

DNS failure không thể sửa bằng meta robots hoặc canonical vì bot chưa tải được trang để đọc các chỉ thị này.

### 9.2. Downtime ngắn và downtime kéo dài

Downtime ngắn có thể chỉ gây một số request thất bại và ảnh hưởng tạm thời. Downtime kéo dài hoặc lặp lại có thể khiến Google giảm crawl, không cập nhật nội dung và cuối cùng ảnh hưởng việc giữ URL trong chỉ mục.

Không có một mốc thời gian duy nhất áp dụng cho mọi website. Tác động phụ thuộc vào thời lượng, mức độ lỗi, tần suất crawl, quy mô website và khả năng phục hồi.

### 9.3. Lỗi theo template hoặc khu vực

Nếu chỉ trang sản phẩm trả 503 trong khi bài viết hoạt động:
- Lỗi có thể nằm ở product service hoặc database.
- Không nên coi toàn bộ domain đã downtime.
- Cần phân nhóm URL và log theo template.

Nếu chỉ một vùng địa lý gặp lỗi:
- Kiểm tra DNS geo-routing.
- CDN edge.
- WAF rule.
- Network route.
- Origin region.

### 9.4. Crawl rate và host availability

Google có thể điều chỉnh tốc độ crawl dựa trên sức khỏe máy chủ. Khi host liên tục trả lỗi hoặc phản hồi chậm, Google có thể giảm request. Khi hệ thống ổn định lại, crawl có thể phục hồi theo nhu cầu.

Không nên cố tăng crawl rate trong khi server đang lỗi. Hãy khôi phục tính ổn định trước.

### 9.5. Downtime không phải tín hiệu ranking trực tiếp đơn giản

Một sự cố ngắn không có nghĩa website tự động bị phạt hoặc tụt hạng theo một công thức cố định. Tác động SEO thường xuất phát từ việc người dùng không truy cập được, bot không crawl được, nội dung không cập nhật hoặc URL bị ảnh hưởng trong chỉ mục.

Khi traffic giảm sau downtime, hãy xác định:
- Sự cố có ảnh hưởng URL quan trọng không?
- Googlebot có gặp lỗi không?
- URL còn index không?
- Có thay đổi DNS hoặc redirect không?
- Traffic giảm ở tất cả trang hay một nhóm?
- Nhu cầu tìm kiếm và mùa vụ có thay đổi không?

## 10. Kiểm tra DNS bằng công cụ dòng lệnh

Lệnh DNS giúp kiểm tra record từ resolver cụ thể hoặc truy vấn authoritative server.

### 10.1. Windows PowerShell

Kiểm tra A:

~~~powershell
Resolve-DnsName www.example.com -Type A
~~~

Kiểm tra AAAA:

~~~powershell
Resolve-DnsName www.example.com -Type AAAA
~~~

Kiểm tra CNAME:

~~~powershell
Resolve-DnsName www.example.com -Type CNAME
~~~

Kiểm tra NS:

~~~powershell
Resolve-DnsName example.com -Type NS
~~~

Dùng nslookup:

~~~powershell
nslookup www.example.com
nslookup -type=AAAA www.example.com
nslookup -type=NS example.com
~~~

Chỉ định resolver:

~~~powershell
nslookup www.example.com 1.1.1.1
nslookup www.example.com 8.8.8.8
~~~

### 10.2. Linux và macOS

~~~bash
dig example.com A
dig www.example.com AAAA
dig www.example.com CNAME
dig example.com NS
dig @1.1.1.1 www.example.com A
dig @8.8.8.8 www.example.com A
dig +trace www.example.com
~~~

dig +trace giúp quan sát quá trình truy vấn từ root đến authoritative nameserver. Truy vấn trực tiếp resolver công cộng giúp so sánh kết quả cache giữa các resolver.

### 10.3. Kiểm tra từng authoritative nameserver

Lấy danh sách NS, sau đó hỏi từng nameserver:

~~~bash
dig @ns1.example-dns.net www.example.com A
dig @ns2.example-dns.net www.example.com A
~~~

Tên nameserver chỉ là ví dụ. Nếu các authoritative nameserver trả dữ liệu khác nhau, kiểm tra zone replication và cấu hình provider.

### 10.4. Đọc output DNS

Các trường hữu ích:
- status: NOERROR, NXDOMAIN, SERVFAIL...
- ANSWER SECTION: record trả về.
- AUTHORITY SECTION: thông tin authoritative hoặc SOA.
- TTL: thời gian cache còn lại trong câu trả lời.
- SERVER: resolver đã trả kết quả.
- Query time: thời gian truy vấn.

Đừng chỉ ghi lại IP; hãy lưu status, TTL, resolver và thời điểm kiểm tra để có thể so sánh.

## 11. Kiểm tra kết nối, TLS và HTTP

Sau khi DNS trả IP, cần xác minh port, TLS và phản hồi HTTP.

### 11.1. Windows: kiểm tra port

~~~powershell
Test-NetConnection www.example.com -Port 443
Test-NetConnection www.example.com -Port 80
~~~

Kết quả TcpTestSucceeded cho biết có thể thiết lập TCP connection đến port từ máy đang kiểm tra. Nó không xác minh chứng chỉ TLS, nội dung HTTP hoặc khả năng Googlebot truy cập.

### 11.2. Dùng curl kiểm tra HTTP

Trong PowerShell, gọi curl.exe để tránh alias curl:

~~~powershell
curl.exe -I https://www.example.com/
curl.exe -I -L --max-time 20 https://www.example.com/
curl.exe -v --max-time 20 https://www.example.com/
~~~

Ý nghĩa:
- -I: yêu cầu headers.
- -L: theo redirect.
- --max-time: giới hạn thời gian.
- -v: hiển thị chi tiết kết nối và TLS.

Nếu request đầu tiên trả redirect, kiểm tra từng Location và URL cuối cùng. Không chỉ xem status cuối khi cần chẩn đoán redirect chain.

### 11.3. Linux và macOS

~~~bash
curl -I -L --max-time 20 https://www.example.com/
curl -v --max-time 20 https://www.example.com/
~~~

Có thể kiểm tra response header, thời gian DNS, connect, TLS và first byte bằng các tùy chọn output phù hợp của curl.

### 11.4. Kiểm tra TLS certificate

Trên hệ thống có OpenSSL:

~~~bash
openssl s_client -connect www.example.com:443 -servername www.example.com -showcerts
~~~

Kiểm tra:
- Subject và Subject Alternative Name.
- Issuer.
- Not Before / Not After.
- Certificate chain.
- Verify return code.
- SNI hostname.

Lệnh này giúp quan sát handshake và chain, nhưng cần đọc kết quả xác minh chứng chỉ chứ không chỉ thấy socket đã kết nối.

### 11.5. Kiểm tra DNS và HTTP theo từng IP

Nếu nghi ngờ một IP trong A/AAAA record lỗi, có thể dùng curl với --resolve để thử một IP cụ thể mà vẫn giữ hostname và SNI:

~~~bash
curl --resolve www.example.com:443:203.0.113.10 -I https://www.example.com/
~~~

Địa chỉ 203.0.113.10 là IP dành cho tài liệu minh họa, không phải IP website thật. Chỉ dùng phương pháp này với IP đã được xác minh và được phép kiểm tra.

## 12. Đọc lỗi trong trình duyệt và phân biệt nguyên nhân

Thông báo trình duyệt có thể giúp định hướng nhưng không phải lúc nào cũng cho biết nguyên nhân gốc.

| Thông báo thường gặp | Lớp có thể liên quan | Kiểm tra tiếp |
|---|---|---|
| ERR_NAME_NOT_RESOLVED | DNS | A/AAAA/CNAME, resolver, NXDOMAIN |
| DNS_PROBE_FINISHED_NXDOMAIN | DNS | Hostname, zone và negative cache |
| ERR_CONNECTION_REFUSED | TCP/service | Listener, port, firewall |
| ERR_CONNECTION_TIMED_OUT | Network/server | Route, firewall, load balancer, origin |
| ERR_CONNECTION_RESET | Connection/proxy | Server log, proxy, firewall |
| ERR_CERT_DATE_INVALID | TLS | Hạn certificate và thời gian hệ thống |
| ERR_CERT_COMMON_NAME_INVALID | TLS/SNI | SAN, hostname và certificate được phục vụ |
| ERR_SSL_PROTOCOL_ERROR | TLS/protocol | TLS config, proxy và certificate chain |
| ERR_TOO_MANY_REDIRECTS | HTTP/application | Redirect rule, cookie, HTTPS enforcement |
| HTTP 403 | HTTP/WAF/auth | Permission, bot rule, authentication |
| HTTP 502/504 | Gateway/origin | Upstream health, timeout và DNS của proxy |

Một thông báo có thể có nhiều nguyên nhân. Hãy kết hợp Network panel, DNS query, curl và server logs.

### 12.1. Lỗi CORS không đồng nghĩa website mất kết nối

CORS là chính sách trình duyệt kiểm soát việc JavaScript từ origin này đọc phản hồi của origin khác. Một request có thể đến server và nhận response nhưng trình duyệt không cho JavaScript truy cập response vì header CORS không phù hợp.

Cần phân biệt:
- DNS/network failure: request không hoàn tất ở tầng kết nối.
- HTTP error: server trả status lỗi.
- CORS: trình duyệt chặn việc sử dụng response theo chính sách cross-origin.

Crawler hoặc server-side renderer có thể có hành vi khác browser đối với CORS, nhưng không nên bỏ qua chính sách bảo mật để làm nội dung hiển thị.

### 12.2. Lỗi trình duyệt cá nhân và lỗi toàn hệ thống

Nếu chỉ một người dùng gặp lỗi:
- Thử resolver khác.
- Thử mạng khác.
- Kiểm tra VPN/proxy.
- Kiểm tra DNS cache cục bộ.
- Kiểm tra thời gian hệ thống và certificate store.

Nếu nhiều vùng hoặc nhiều người dùng cùng gặp:
- Kiểm tra authoritative DNS.
- CDN và load balancer.
- Origin.
- Certificate.
- WAF.
- Hạ tầng cloud và network provider.

Không kết luận website downtime toàn cầu từ một máy hoặc một mạng duy nhất.

## 13. Phân tích bằng Google Search Console

Search Console giúp hiểu Googlebot đã gặp sự cố gì trong quá trình crawl. Đây là nguồn bổ sung cho giám sát hạ tầng và logs.

### 13.1. Crawl Stats report

Báo cáo Crawl Stats có thể cung cấp:
- Tổng số crawl request theo thời gian.
- Tổng dung lượng tải xuống.
- Thời gian phản hồi trung bình.
- Tình trạng host availability.
- Phân loại request theo response, file type, purpose và Googlebot type trong phạm vi báo cáo.

Khi DNS hoặc server gặp sự cố, hãy kiểm tra:
- Host status.
- DNS resolution errors.
- Server connectivity errors.
- Server response errors.
- Thời gian phản hồi trung bình.
- Thời điểm request giảm hoặc thay đổi đột ngột.

Tên nhóm hiển thị có thể thay đổi theo giao diện Search Console. Hãy mở chi tiết và đối chiếu với log hạ tầng.

### 13.2. Phân biệt host availability và URL cụ thể

Một lỗi host-level có thể ảnh hưởng nhiều URL cùng lúc. Một lỗi URL-level có thể chỉ liên quan một template hoặc route.

Ví dụ:
- DNS domain lỗi có thể làm toàn bộ hostname không truy cập được.
- API sản phẩm lỗi có thể chỉ làm nội dung product thiếu.
- Một URL trả 404 không có nghĩa host đang downtime.
- Một CDN edge lỗi có thể chỉ ảnh hưởng một vùng.

Phân loại đúng phạm vi giúp tránh thay đổi toàn website khi sự cố chỉ nằm ở một nhóm URL.

### 13.3. URL Inspection

Dùng URL Inspection để kiểm tra:
- URL có được crawl không?
- Lần crawl gần nhất được báo cáo khi nào?
- Có lỗi fetch không?
- Indexing có được phép không?
- Google-selected canonical là gì?
- Live Test có truy cập được URL tại thời điểm kiểm tra không?

Live Test thành công không chứng minh các lần crawl trước không gặp sự cố. Ngược lại, lỗi trong dữ liệu đã index có thể phản ánh một lần crawl cũ, trong khi website hiện đã phục hồi.

### 13.4. Page Indexing report

Theo dõi các nhóm trạng thái có thể liên quan:
- Server error (5xx).
- Not found (404).
- Soft 404.
- Page with redirect.
- Blocked by robots.txt.
- Crawled – currently not indexed.
- Discovered – currently not indexed.

Không gộp tất cả thành “lỗi DNS”. Cần xem status code, mẫu URL và thời điểm Google ghi nhận.

### 13.5. Search Console Performance

Nếu organic clicks giảm sau downtime, kiểm tra:
- Page và query nào giảm.
- Device và country nào bị ảnh hưởng.
- Impression hay chỉ click giảm.
- URL còn index không.
- Có thay đổi canonical hoặc redirect không.
- Có sự kiện mùa vụ, cạnh tranh hoặc SERP không.

Performance giúp đo kết quả tìm kiếm, nhưng không xác định trực tiếp nguyên nhân DNS hay network. Cần kết hợp logs và monitoring.

## 14. Phân tích server logs và xác minh Googlebot

Logs cho biết request nào đã đến được hạ tầng ghi log. Chúng hữu ích để xác định Googlebot có truy cập được không và lớp nào trả lỗi.

### 14.1. Các trường log nên có

- Timestamp có timezone.
- Client IP.
- Hostname.
- Request method và path.
- HTTP status.
- User-agent.
- Response time.
- Upstream status.
- Cache status.
- Request ID hoặc trace ID.
- Edge location nếu qua CDN.
- Origin hostname hoặc backend nếu được ghi nhận.

Một ví dụ log rút gọn:

~~~text
2026-12-15T09:00:01Z host=www.example.com path=/ status=200 edge=HCM upstream=200 duration=120ms
2026-12-15T09:00:04Z host=www.example.com path=/san-pham/a/ status=503 edge=HCM upstream=503 duration=3100ms
2026-12-15T09:00:08Z host=www.example.com path=/bai-viet/ status=200 edge=HCM upstream=200 duration=180ms
~~~

Đây là dữ liệu giả định. Cần xác định log đến từ CDN, reverse proxy hay origin vì mỗi lớp có thể ghi status khác nhau.

### 14.2. Xác minh Googlebot thật

User-agent có thể bị giả mạo. Không nên tin request là Googlebot chỉ vì header chứa Googlebot.

Có thể xác minh bằng:
1. Reverse DNS lookup địa chỉ IP để kiểm tra hostname phù hợp với miền crawler của Google.
2. Forward DNS lookup hostname đó để xác nhận nó phân giải ngược về đúng IP ban đầu.
3. Hoặc đối chiếu với danh sách IP crawler chính thức của Google theo hướng dẫn hiện hành.

Phân biệt Googlebot Search với các crawler khác của Google. Chỉ sau khi xác minh mới dùng request đó để đánh giá hành vi crawl của Google.

### 14.3. Phân tích theo thời gian

Đối chiếu:
- Thời điểm DNS record thay đổi.
- Thời điểm certificate thay đổi.
- Thời điểm deploy.
- Thời điểm CDN/WAF rule thay đổi.
- Thời điểm 5xx hoặc timeout tăng.
- Thời điểm Googlebot request giảm hoặc lỗi tăng.
- Thời điểm Search Console ghi nhận host error.

Dùng cùng timezone hoặc chuẩn hóa UTC. Nếu các hệ thống ghi thời gian khác nhau, cần quy đổi trước khi so sánh.

### 14.4. Request không xuất hiện trong origin logs

Nếu Googlebot báo lỗi nhưng không thấy request trong origin logs, request có thể thất bại ở:
- DNS.
- Network trước origin.
- CDN edge.
- WAF.
- Load balancer.
- Reverse proxy.

Kiểm tra logs ở từng lớp, không giả định mọi request đều đến origin.

## 15. Ma trận chẩn đoán DNS, downtime và lỗi kết nối

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng cần lấy | Hành động |
|---|---|---|---|
| Hostname trả NXDOMAIN | Record bị xóa hoặc hostname sai | Truy vấn nhiều resolver, authoritative NS | Khôi phục record/delegation đúng |
| SERVFAIL ở resolver công cộng | DNSSEC hoặc authoritative lỗi | DNSSEC validation, NS, DS/DNSKEY | Sửa DNSSEC hoặc nameserver |
| A hoạt động, AAAA timeout | IPv6 sai hoặc firewall chưa mở | Query AAAA, test IPv6 path | Sửa AAAA hoặc cấu hình IPv6 |
| Resolver trả IP cũ | Cache chưa hết TTL | So sánh TTL và nhiều resolver | Chờ cache hợp lệ, duy trì host cũ trong migration |
| Một NS trả khác NS khác | Zone replication/delegation không nhất quán | Query từng authoritative NS | Đồng bộ zone và delegation |
| Connection refused | Service không listen hoặc firewall reject | Port test, listener, firewall logs | Khôi phục service hoặc rule |
| Connection timeout | Route, firewall drop hoặc server quá tải | Test nhiều mạng, load balancer, logs | Sửa network/origin và capacity |
| TLS certificate error | Certificate hết hạn hoặc sai hostname | Certificate chain, SAN, SNI | Cấp và triển khai certificate đúng |
| 403 chỉ với Googlebot | WAF/bot policy chặn nhầm | Verified IP, WAF events | Điều chỉnh rule hẹp cho crawler hợp lệ |
| 429 tăng | Rate limit quá chặt hoặc bot gửi nhiều request | Rate-limit logs, Retry-After | Điều chỉnh capacity và giới hạn |
| 502 tăng | Gateway nhận upstream lỗi | Proxy và origin logs | Sửa upstream/health check |
| 504 tăng | Origin hoặc dependency phản hồi quá chậm | Timing, database/API, timeout | Tối ưu hoặc phục hồi dependency |
| 503 toàn site khi deploy | Maintenance hoặc quá tải | Release timeline, health checks | Phục hồi dịch vụ, dùng 503 đúng cách |
| Chỉ một template 5xx | Ứng dụng hoặc database theo template | Logs theo route và backend | Sửa service/template liên quan |
| Người dùng truy cập được, bot không | WAF, geo, auth hoặc user-agent rules | Bot verification, edge logs | Mở truy cập công khai đúng phạm vi |
| Browser báo CORS | Cross-origin response không được phép đọc | Console, preflight, response headers | Sửa CORS theo origin hợp lệ |
| Redirect loop | HTTP/HTTPS, proxy header hoặc app rule | Chuỗi Location và forwarded headers | Chuẩn hóa redirect một nơi |
| Google crawl giảm sau downtime | Host errors hoặc capacity giảm | Crawl Stats và logs | Khôi phục ổn định, theo dõi crawl phục hồi |

Một dấu hiệu không đủ để kết luận nguyên nhân. Cần kết hợp ít nhất dữ liệu từ lớp lỗi nghi ngờ và một nguồn xác minh độc lập.

## 16. Quy trình ứng phó sự cố hạ tầng ảnh hưởng SEO

Khi website không truy cập được hoặc Googlebot gặp lỗi, ưu tiên khôi phục khả năng phục vụ và giữ nguyên URL có giá trị.

### Bước 1: Xác định phạm vi ảnh hưởng

Ghi nhận:
- Hostname nào bị ảnh hưởng?
- Tất cả URL hay chỉ một nhóm?
- Người dùng ở vùng nào?
- IPv4, IPv6 hay cả hai?
- HTTP, HTTPS hay cả hai?
- Browser, bot hoặc cả hai?
- Bắt đầu và kết thúc khi nào?
- Có deploy, DNS change hoặc CDN change gần đây không?

### Bước 2: Xác định lớp lỗi

Kiểm tra theo thứ tự:
1. DNS resolution.
2. TCP/QUIC và port.
3. TLS handshake.
4. CDN/WAF/load balancer.
5. Reverse proxy và origin.
6. Ứng dụng, API và database.
7. Nội dung và response status.

Thứ tự này giúp tránh điều tra ứng dụng khi request chưa đến được máy chủ.

### Bước 3: Thu thập bằng chứng

Lưu:
- DNS answers từ nhiều resolver.
- TTL và authoritative response.
- Test kết nối.
- TLS certificate và handshake.
- HTTP headers và redirect chain.
- Browser Network/Console.
- CDN/WAF logs.
- Origin logs.
- Google Search Console Crawl Stats.
- URL Inspection của URL quan trọng.

Ghi timestamp và timezone cho từng dữ liệu.

### Bước 4: Giảm tác động

Tùy nguyên nhân:
- Khôi phục record DNS hoặc delegation.
- Khôi phục listener và network route.
- Sửa certificate.
- Khôi phục backend khỏe.
- Tắt rule WAF gây false positive trong phạm vi hẹp.
- Tăng capacity hoặc cache khi quá tải.
- Dùng 503 cho bảo trì hoặc downtime tạm thời.
- Giữ URL cũ hoạt động trong quá trình DNS migration khi cần.

Không thực hiện thay đổi diện rộng khi chưa xác định nguyên nhân; đặc biệt không tắt toàn bộ bảo mật hoặc đổi hàng loạt URL để né lỗi hạ tầng.

### Bước 5: Xác minh phục hồi

Kiểm tra:
- DNS nhất quán từ nhiều resolver.
- A/AAAA/CNAME đúng.
- TLS hợp lệ cho mọi hostname.
- Port 80/443 và HTTP response hoạt động.
- Redirect không có vòng lặp.
- Trang chính và template quan trọng trả status phù hợp.
- Robots.txt và sitemap truy cập được.
- API công khai và tài nguyên cần thiết hoạt động.
- WAF không chặn crawler hợp lệ.

### Bước 6: Theo dõi sau phục hồi

Theo dõi:
- Tỷ lệ 5xx, 429 và timeout.
- DNS error và host availability.
- Response time.
- Googlebot verified requests.
- Crawl Stats.
- Page Indexing.
- URL Inspection.
- Organic impressions và clicks.

Không yêu cầu index hàng loạt URL ngay khi server vừa phục hồi. Để Google crawl lại theo nhu cầu; dùng URL Inspection cho một số trang quan trọng khi cần xác minh.

### Bước 7: Ghi nhận hậu kiểm

Sau sự cố, ghi:
- Timeline.
- Nguyên nhân gốc.
- Phạm vi URL và người dùng.
- Thời lượng.
- Tín hiệu Googlebot bị ảnh hưởng.
- Hành động giảm thiểu.
- Thay đổi lâu dài.
- Người phụ trách.
- Cảnh báo cần bổ sung.
- Cách ngăn tái diễn.

## 17. Thiết kế giám sát để phát hiện sớm

Một hệ thống giám sát tốt kiểm tra nhiều lớp thay vì chỉ ping trang chủ.

### 17.1. DNS monitoring

Theo dõi:
- A và AAAA.
- CNAME chain.
- NS delegation.
- DNSSEC validation.
- Thời gian truy vấn.
- Kết quả từ nhiều resolver.
- Chênh lệch giữa authoritative nameserver.
- TTL và thay đổi record.

Cảnh báo khi hostname quan trọng không phân giải được hoặc kết quả khác biệt bất thường giữa các vùng.

### 17.2. Synthetic availability checks

Thực hiện request định kỳ từ nhiều vùng để kiểm tra:
- DNS resolution.
- TCP connection.
- TLS certificate.
- HTTP status.
- Redirect chain.
- Thời gian phản hồi.
- Nội dung marker quan trọng.

Một endpoint trả 200 nhưng nội dung rỗng vẫn có thể là sự cố. Vì vậy, synthetic check nên kiểm tra cả status và nội dung cơ bản.

### 17.3. Theo dõi certificate

Theo dõi:
- Ngày hết hạn.
- SAN/hostname.
- Issuer và chain.
- Certificate được phục vụ ở CDN và origin.
- Thay đổi sau renew.
- SNI.

Cảnh báo trước thời hạn đủ để khắc phục, không đợi đến khi người dùng nhận lỗi certificate.

### 17.4. Theo dõi HTTP và ứng dụng

Theo dõi theo template và hostname:
- 2xx, 3xx, 4xx, 5xx.
- 429.
- Timeout.
- TTFB và response time.
- API errors.
- Database latency.
- Origin health.
- Cache hit ratio.
- CDN edge errors.

Không chỉ theo dõi trung bình. P95/P99 latency và tỷ lệ lỗi theo route có thể cho thấy vấn đề bị che khuất trong số trung bình toàn site.

### 17.5. Cảnh báo theo mức độ

Có thể chia:
- **Critical:** hostname không phân giải, HTTPS không truy cập, phần lớn URL trả 5xx.
- **High:** một template quan trọng lỗi diện rộng, 429/403 tăng với crawler hợp lệ.
- **Warning:** response time tăng, một edge region lỗi, certificate sắp hết hạn.
- **Info:** DNS record thay đổi, deploy hoặc migration sắp diễn ra.

Ngưỡng cảnh báo nên dựa trên baseline, SLO và mức độ quan trọng của từng dịch vụ. Không áp một con số cố định cho mọi website.

## 18. Checklist cho DNS migration và downtime

### DNS
- [ ] A và AAAA trỏ đúng địa chỉ.
- [ ] CNAME chain kết thúc ở hostname hợp lệ.
- [ ] NS delegation đúng.
- [ ] Authoritative nameservers trả lời nhất quán.
- [ ] SOA và zone synchronization phù hợp.
- [ ] DNSSEC DS/DNSKEY hợp lệ nếu được bật.
- [ ] TTL được lập kế hoạch trước khi thay đổi.
- [ ] Đã kiểm tra từ nhiều resolver và mạng.

### Kết nối và TLS
- [ ] Port 80/443 hoạt động theo thiết kế.
- [ ] Firewall và route không chặn nhầm.
- [ ] TLS certificate còn hạn.
- [ ] SAN khớp hostname.
- [ ] Certificate chain hợp lệ.
- [ ] SNI và virtual host đúng.
- [ ] IPv4 và IPv6 đều được kiểm tra nếu công bố.

### HTTP và ứng dụng
- [ ] Trang chính trả status phù hợp.
- [ ] Không có redirect loop hoặc chain dài không cần thiết.
- [ ] Bảo trì tạm thời trả 503 thay vì 200/404 sai bản chất.
- [ ] URL chưa xóa không bị trả 404 do sự cố database.
- [ ] API và dependency quan trọng hoạt động.
- [ ] CDN, load balancer, WAF và origin nhất quán.

### SEO và Googlebot
- [ ] Googlebot thật được xác minh trước khi điều chỉnh firewall.
- [ ] Không chặn nhầm crawler hợp lệ.
- [ ] robots.txt và sitemap truy cập được.
- [ ] URL quan trọng trả status phù hợp.
- [ ] Canonical và internal links vẫn trỏ đúng URL.
- [ ] Crawl Stats và Page Indexing được theo dõi.
- [ ] URL Inspection được dùng cho một số URL quan trọng.
- [ ] Traffic được phân tích theo page, query, device và country.

### Sau sự cố
- [ ] Đã lưu timeline và bằng chứng.
- [ ] Đã xác định nguyên nhân gốc.
- [ ] Đã khôi phục DNS, network, TLS và ứng dụng.
- [ ] Đã kiểm tra lại từ nhiều vùng.
- [ ] Đã theo dõi Googlebot và trạng thái index.
- [ ] Đã cập nhật monitoring và quy trình ứng phó.

## 19. Ví dụ thực hành: DNS thay đổi nhưng một số người dùng vẫn vào IP cũ

Một website chuyển origin từ IP cũ sang IP mới. Đội kỹ thuật cập nhật A record và thấy máy tính văn phòng truy cập được. Tuy nhiên, một số người dùng và crawler vẫn nhận lỗi hoặc thấy nội dung cũ.

### 19.1. Dữ kiện ban đầu

- A record mới đã trỏ đến IP mới.
- TTL trước migration là 86.400 giây.
- Một số resolver trả IP cũ.
- Website ở IP mới trả 200 và TLS hợp lệ.
- Một số request đến IP cũ vẫn được ghi nhận.
- Crawler ở một vùng báo timeout.

Các con số là dữ liệu giả định để minh họa.

### 19.2. Giả thuyết

- Một số resolver vẫn cache A record cũ do TTL trước migration.
- IP cũ đã bị tắt quá sớm.
- Crawler ở vùng khác vẫn kết nối đến IP cũ.
- Có thể tồn tại AAAA record trỏ đến một máy chủ chưa được chuyển.

### 19.3. Kiểm tra

1. Query A và AAAA qua nhiều resolver.
2. Query authoritative nameserver.
3. Kiểm tra TTL còn lại trong câu trả lời.
4. Kiểm tra log tại cả IP cũ và IP mới.
5. Test TLS và HTTP đến từng IP với đúng hostname/SNI.
6. Kiểm tra CDN hoặc proxy có cache DNS riêng không.
7. Đối chiếu thời điểm thay đổi DNS với Crawl Stats và server logs.

### 19.4. Hành động

- Khôi phục IP cũ trong thời gian cache cũ còn hiệu lực nếu có thể.
- Bảo đảm IP cũ phục vụ cùng nội dung hoặc redirect đúng khi cần.
- Sửa AAAA nếu record IPv6 sai.
- Duy trì certificate và virtual host trên cả hai endpoint trong giai đoạn chuyển.
- Chờ cache cũ hết hạn theo TTL và xác minh từ nhiều resolver.
- Chỉ ngừng IP cũ sau khi traffic và request đến IP cũ đã giảm về mức an toàn.

### 19.5. Bài học

Thay DNS không đồng nghĩa mọi client lập tức chuyển sang IP mới. Kế hoạch migration cần tính đến TTL cũ, resolver cache, AAAA, CDN và thời gian duy trì hạ tầng cũ.

## 20. Ví dụ thực hành: Googlebot gặp 403 trong khi người dùng truy cập bình thường

Một website triển khai WAF mới. Người dùng vẫn mở trang bình thường nhưng Search Console bắt đầu ghi nhận lỗi truy cập và log có nhiều request 403 từ user-agent chứa Googlebot.

### 20.1. Không kết luận ngay rằng đó là Googlebot thật

User-agent có thể bị giả mạo. Cần xác minh IP bằng reverse DNS/forward DNS hoặc nguồn IP chính thức trước khi điều chỉnh WAF.

### 20.2. Kiểm tra bằng chứng

- Đối chiếu IP và hostname crawler.
- Kiểm tra WAF event logs.
- Xem rule ID tạo 403.
- Kiểm tra request path và tần suất.
- Kiểm tra CDN edge và origin logs.
- So sánh với thời điểm triển khai WAF.
- Kiểm tra URL Inspection và Crawl Stats.

### 20.3. Hành động

Nếu xác nhận request là Googlebot hợp lệ và bị false positive:
- Sửa rule hoặc tạo exception có phạm vi hẹp.
- Không cho phép mọi request chỉ dựa trên user-agent.
- Kiểm tra lại các URL quan trọng.
- Giữ nguyên các rule bảo vệ khác.
- Theo dõi 403 và crawl request sau thay đổi.

Nếu IP không xác minh được, xử lý như traffic không đáng tin cậy và tiếp tục điều tra thay vì mở firewall.

## 21. Tài liệu tham khảo chính thức

- [Google Search Central – HTTP status codes, and network and DNS errors](https://developers.google.com/search/docs/crawling-indexing/http-network-errors): cách Google xử lý status code, network errors và DNS errors khi crawl.
- [Google Search Central – Troubleshoot crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors): cách phân tích lỗi host, server và URL trong quá trình crawl.
- [Google Search Central – Crawl Stats report](https://support.google.com/webmasters/answer/9679690): theo dõi request crawl, thời gian phản hồi và host status trong Search Console.
- [Google Crawling Infrastructure – Optimize your crawl budget](https://developers.google.com/crawling/docs/crawl-budget): mối quan hệ giữa năng lực crawl, nhu cầu crawl và sức khỏe máy chủ.
- [Google Crawling Infrastructure – Verify Googlebot and other Google crawlers](https://developers.google.com/search/docs/crawling-indexing/verifying-googlebot): cách xác minh request thực sự đến từ Google.
- [ICANN – Domain Name System (DNS)](https://www.icann.org/resources/pages/dns-2012-02-25-en): tổng quan về DNS và hệ thống tên miền.
- [Cloudflare Learning Center – What is DNS?](https://www.cloudflare.com/learning/dns/what-is-dns/): giải thích resolver, authoritative nameserver, record và cache.
- [Let's Encrypt – Documentation](https://letsencrypt.org/docs/): hướng dẫn vận hành chứng chỉ TLS và xử lý các vấn đề liên quan.

Phân tích DNS và lỗi kết nối cần đi từ lớp thấp lên lớp cao: phân giải tên miền, kết nối mạng, TLS, CDN/proxy, HTTP và ứng dụng. Khi xác định đúng lớp lỗi, đội vận hành có thể khôi phục truy cập mà không thay đổi nhầm URL hoặc tín hiệu SEO. Kết hợp kiểm tra từ nhiều resolver, công cụ dòng lệnh, server logs, Search Console và giám sát liên tục giúp phát hiện sự cố sớm, đánh giá đúng ảnh hưởng đến Googlebot và duy trì khả năng crawl ổn định cho những trang quan trọng.
