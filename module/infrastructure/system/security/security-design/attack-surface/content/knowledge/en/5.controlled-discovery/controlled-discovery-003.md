# DNS discovery

DNS là lớp định danh và định tuyến giúp người dùng, ứng dụng và dịch vụ tìm thấy nhau trên mạng. Một tên miền có thể dẫn đến website công khai, API, cổng quản trị, mail gateway, dịch vụ cloud hoặc hệ thống thử nghiệm. Các bản ghi DNS vì thế cung cấp manh mối quan trọng để nhận diện tài sản và điểm tiếp xúc của tổ chức.

**DNS discovery (khám phá tài sản qua DNS)** là quá trình thu thập, xác minh và liên kết tên miền, hostname cùng các bản ghi DNS với tài sản và dịch vụ tương ứng trong một phạm vi được phép. Mục tiêu là xây dựng danh mục có thể kiểm chứng về những tên miền và điểm phân giải mà tổ chức sở hữu hoặc quản lý, phát hiện cấu hình không còn phù hợp và hiểu những dịch vụ có thể tiếp cận qua các tên đó.

DNS discovery thuộc hoạt động quản lý attack surface vì hostname có thể để lộ ứng dụng, môi trường, nhà cung cấp, địa chỉ IP và quan hệ giữa các dịch vụ. Một tên cũ trỏ tới tài nguyên đã bị xóa, một bản ghi wildcard quá rộng hoặc một CNAME không còn đích hợp lệ có thể tạo ra rủi ro. Kết quả khám phá cần được xác minh với chủ sở hữu và hệ thống thực tế trước khi đưa ra kết luận.

## 1. DNS và những thông tin có thể khám phá

DNS (Domain Name System) ánh xạ tên miền sang thông tin cần thiết để tìm dịch vụ. Khi người dùng truy cập app.example.com, resolver tra cứu DNS để tìm bản ghi phù hợp rồi trả lời theo cấu hình của zone và chính sách phân giải.

Một tên miền có thể có nhiều loại bản ghi. Mỗi loại cung cấp một phần thông tin khác nhau:

| Loại bản ghi | Chức năng | Giá trị đối với discovery |
|---|---|---|
| A | Ánh xạ hostname sang địa chỉ IPv4 | Tìm địa chỉ IPv4 mà hostname đang phân giải tới |
| AAAA | Ánh xạ hostname sang địa chỉ IPv6 | Phát hiện đường truy cập IPv6 có thể bị bỏ sót |
| CNAME | Tạo bí danh trỏ tới hostname khác | Nhận diện phụ thuộc vào dịch vụ hoặc nhà cung cấp bên ngoài |
| MX | Chỉ định máy chủ nhận email | Xác định hạ tầng email và nhà cung cấp liên quan |
| NS | Chỉ định máy chủ DNS có thẩm quyền cho zone | Nhận diện nơi quản lý và phân giải zone |
| SOA | Chứa thông tin quản trị và đồng bộ zone | Hỗ trợ xác định máy chủ chính, serial và thông tin quản trị DNS |
| TXT | Lưu văn bản phục vụ nhiều mục đích | Có thể cho biết cấu hình xác minh tên miền, SPF hoặc thông tin dịch vụ |
| SRV | Công bố máy chủ và cổng cho một dịch vụ | Tìm các dịch vụ được công bố theo tên dịch vụ |
| CAA | Giới hạn tổ chức phát hành chứng thư cho tên miền | Hiểu chính sách phát hành chứng thư |
| PTR | Ánh xạ địa chỉ IP ngược về hostname | Đối chiếu tên máy chủ khi quản lý vùng reverse DNS |

Không phải bản ghi nào cũng công khai hoặc được cấu hình cho mọi hostname. DNS nội bộ có thể trả lời khác DNS công khai; một số dịch vụ dùng service discovery riêng. Do đó, kết quả từ một resolver không đại diện cho toàn bộ góc nhìn của tổ chức.

### 1.1. Domain, zone và hostname

- **Domain (tên miền):** tên trong không gian DNS, ví dụ example.com.
- **DNS zone:** phần không gian tên được quản lý như một đơn vị cấu hình và ủy quyền. Một zone có thể chứa nhiều bản ghi và có thể ủy quyền một nhánh cho zone khác.
- **Hostname:** tên của một máy chủ hoặc dịch vụ, ví dụ api.example.com.
- **FQDN (Fully Qualified Domain Name):** tên đầy đủ xác định vị trí của một tên trong hệ thống DNS, ví dụ api.example.com.
- **Subdomain:** tên nằm dưới một domain khác, ví dụ api.example.com là subdomain của example.com.

Một domain có thể được chia thành nhiều zone hoặc được quản lý bởi nhiều nhà cung cấp. Việc biết domain gốc không có nghĩa tổ chức có quyền kiểm soát mọi subdomain hoặc mọi hostname liên quan. Cần xác minh quyền sở hữu và phạm vi ủy quyền trước khi kiểm thử.

## 2. Vì sao DNS discovery quan trọng?

DNS thường phản ánh lịch sử triển khai và những thay đổi của hệ thống. Tên hostname có thể được tạo cho dự án thử nghiệm, migration, đối tác hoặc một dịch vụ tạm thời rồi bị quên sau khi dự án kết thúc.

DNS discovery giúp:

1. **Nhận diện hostname chưa có trong inventory:** tìm subdomain, API, môi trường staging, cổng quản trị hoặc dịch vụ phụ chưa được ghi nhận.
2. **Liên kết tên với hạ tầng:** xác định hostname đang trỏ đến IP, load balancer, CDN, cloud resource hoặc nhà cung cấp nào.
3. **Phát hiện cấu hình lỗi thời:** tìm bản ghi trỏ tới tài nguyên đã ngừng sử dụng, địa chỉ không còn được quản lý hoặc đích CNAME không còn tồn tại.
4. **Hiểu phụ thuộc bên ngoài:** nhận diện email provider, CDN, SaaS, dịch vụ xác thực và các tích hợp được công bố qua DNS.
5. **Hỗ trợ kiểm thử có phạm vi:** cung cấp danh sách hostname đã xác minh để nhóm kiểm thử biết hệ thống nào thuộc phạm vi được phép.
6. **Theo dõi thay đổi:** phát hiện hostname mới, địa chỉ thay đổi, zone mới hoặc bản ghi bị xóa.
7. **Ưu tiên gia cố:** tập trung vào tên miền công khai dẫn đến dịch vụ quan trọng, môi trường quản trị hoặc tài nguyên có dữ liệu nhạy cảm.

DNS discovery không tự xác định một hostname có lỗ hổng. Nó cung cấp dữ liệu để liên kết tên, tài sản, điểm tiếp xúc, chủ sở hữu và kiểm soát cần xác minh.

## 3. Xác định phạm vi và quyền trước khi khám phá

DNS discovery phải bắt đầu từ phạm vi được tổ chức cho phép. Việc một hostname có thể truy vấn công khai không chứng minh rằng người thực hiện có quyền kiểm thử hệ thống phía sau hostname đó.

Trước khi thu thập, cần ghi rõ:

- Domain gốc và các zone thuộc quyền quản lý của tổ chức.
- Subdomain, tenant, tài khoản cloud và môi trường được bao gồm.
- Những tên miền của đối tác hoặc nhà cung cấp bị loại trừ.
- Nguồn dữ liệu được phép sử dụng, ví dụ hồ sơ nội bộ, passive DNS hoặc truy vấn DNS thông thường.
- Hoạt động chủ động được phép, số lượng truy vấn, giới hạn tốc độ và khoảng thời gian.
- Máy chủ DNS hoặc resolver được phép truy vấn.
- Người phê duyệt, người liên hệ khi có sự cố và cách báo cáo phát hiện.
- Điều kiện dừng nếu có dấu hiệu ảnh hưởng dịch vụ hoặc vượt khỏi phạm vi.

Nếu phạm vi chỉ cho phép thu thập thụ động và truy vấn DNS thông thường, không tự ý mở rộng sang quét cổng, kiểm thử ứng dụng, thử xác thực hoặc kiểm tra khai thác. Các hoạt động đó cần phạm vi và phê duyệt riêng.

### 3.1. Phân biệt khám phá thụ động và chủ động

| Phương pháp | Mô tả | Đặc điểm |
|---|---|---|
| Passive DNS | Sử dụng dữ liệu phân giải được quan sát và lưu bởi nguồn dữ liệu | Ít tạo truy vấn trực tiếp tới hạ tầng mục tiêu; dữ liệu có thể trễ hoặc không đầy đủ |
| Certificate Transparency | Tìm tên miền xuất hiện trong log chứng thư công khai | Có thể phát hiện hostname được nêu trong chứng thư; không chứng minh hostname còn hoạt động |
| Hồ sơ nội bộ | Thu thập từ DNS provider, cloud inventory, IaC, CMDB và hồ sơ vận hành | Có thể cho biết quyền sở hữu và cấu hình có thẩm quyền |
| Truy vấn DNS thông thường | Hỏi resolver về một tên hoặc loại bản ghi cụ thể | Xác minh trạng thái phân giải tại thời điểm truy vấn |
| Khám phá danh sách tên có giới hạn | Kiểm tra các hostname được suy ra từ danh sách đã phê duyệt | Cần giới hạn tốc độ, số lượng và phạm vi domain |
| Zone transfer | Nhận bản sao dữ liệu zone từ máy chủ có thẩm quyền | Chỉ thực hiện khi có quyền và được phê duyệt rõ ràng |

Passive DNS và Certificate Transparency là nguồn gợi ý, không phải nguồn xác nhận cuối cùng. Dữ liệu có thể cũ, chứa hostname không thuộc quyền quản lý hoặc phản ánh tên đã ngừng hoạt động.

### 3.2. Tránh mở rộng phạm vi ngoài ý muốn

Không nên suy ra quyền kiểm thử chỉ từ một kết quả DNS, một chứng thư hoặc một liên kết CNAME. Nếu một domain trỏ tới hạ tầng của nhà cung cấp, việc tổ chức sử dụng dịch vụ đó không đồng nghĩa tổ chức được phép kiểm thử hạ tầng của nhà cung cấp.

Khi phát hiện tên miền hoặc đích nằm ngoài phạm vi, ghi nhận mối quan hệ và chuyển cho chủ sở hữu xem xét. Không tiếp tục tương tác chủ động với hệ thống ngoài phạm vi.

## 4. Nguồn dữ liệu cho DNS discovery

Một inventory đáng tin cậy nên kết hợp nhiều nguồn, đồng thời ghi lại nguồn và thời điểm thu thập.

### 4.1. DNS provider và zone nội bộ

Nguồn có thẩm quyền nhất thường là tài khoản quản lý DNS của tổ chức, dữ liệu export zone được cấp phép, cấu hình DNS-as-Code hoặc hệ thống quản lý hạ tầng. Các nguồn này có thể cung cấp:

- Danh sách zone và hostname đã khai báo.
- Loại bản ghi, giá trị, TTL và trạng thái.
- Người hoặc nhóm quản lý zone.
- Lịch sử thay đổi nếu nền tảng hỗ trợ.
- Quan hệ ủy quyền giữa zone cha và zone con.

Đây là nguồn quan trọng để xác định cấu hình mong muốn và chủ sở hữu. Tuy nhiên, một bản ghi có trong zone không chứng minh dịch vụ đích còn hoạt động hoặc được cấu hình an toàn.

### 4.2. Passive DNS

Passive DNS tổng hợp quan sát về câu trả lời DNS theo thời gian. Nó có thể giúp tìm hostname cũ, địa chỉ từng được sử dụng hoặc quan hệ giữa tên miền và IP.

Khi sử dụng, cần lưu ý:

- Dữ liệu có thể có độ trễ và thời gian lưu khác nhau.
- Không phải mọi truy vấn đều được quan sát.
- Một IP dùng chung có thể phục vụ nhiều tổ chức.
- Bản ghi lịch sử không chứng minh tài sản vẫn hoạt động.
- Cần tuân thủ điều kiện sử dụng và quyền truy cập của nguồn dữ liệu.

### 4.3. Certificate Transparency

Certificate Transparency (CT) là hệ thống log công khai ghi nhận chứng thư số TLS. Tìm kiếm theo domain gốc có thể phát hiện hostname từng được đưa vào chứng thư, kể cả tên chưa xuất hiện trong danh mục hiện tại.

CT log chỉ là nguồn khám phá. Chứng thư có thể đã hết hạn, bị thu hồi hoặc được cấp cho một hostname không còn được sử dụng. Cần đối chiếu với DNS hiện tại, cấu hình chứng thư và chủ sở hữu trước khi kết luận.

### 4.4. Cloud inventory và cấu hình triển khai

Đối chiếu DNS với:

- Load balancer, ingress, API gateway và CDN.
- Cloud resource, static hosting, object storage và managed service.
- Kubernetes ingress, service và cấu hình service mesh.
- Infrastructure as Code, pipeline triển khai và biến môi trường.
- Certificate manager, WAF và cấu hình reverse proxy.

Việc đối chiếu giúp trả lời hostname đang trỏ đến tài nguyên nào và tài nguyên đó có owner hay không.

### 4.5. Log và quan sát vận hành

DNS resolver log, log gateway, log CDN và telemetry ứng dụng có thể cho biết hostname nào thực sự được sử dụng. Những nguồn này hữu ích để phân biệt cấu hình còn tồn tại với tên được gọi trong hoạt động thực tế.

Log cần được xử lý theo chính sách quyền riêng tư và lưu giữ. Không đưa nội dung truy vấn hoặc dữ liệu nhạy cảm vào báo cáo nếu không cần thiết.

## 5. Quy trình DNS discovery có kiểm soát

Một quy trình thực tế nên kết hợp dữ liệu cấu hình, nguồn thụ động và truy vấn xác minh trong phạm vi đã phê duyệt.

### Bước 1: Xác nhận domain và zone được phép

Lập danh sách domain gốc, zone con, tổ chức sở hữu, nhà cung cấp DNS và người liên hệ. Xác minh quyền quản lý bằng hồ sơ nội bộ hoặc xác nhận từ chủ sở hữu có thẩm quyền. Đánh dấu rõ các domain bên thứ ba và ngoại lệ.

### Bước 2: Thu thập hostname từ nguồn có sẵn

Lấy danh sách bản ghi từ DNS provider hoặc cấu hình DNS-as-Code. Bổ sung hostname từ CMDB, cloud inventory, certificate inventory, CT log và passive DNS trong phạm vi cho phép.

### Bước 3: Chuẩn hóa tên và loại bỏ trùng lặp

Chuẩn hóa chữ hoa/chữ thường, dấu chấm cuối FQDN và cách biểu diễn IDN nếu có. Giữ nguyên hostname gốc và nguồn phát hiện. Không gộp các tên khác nhau chỉ vì chúng đang phân giải tới cùng một IP.

### Bước 4: Xác minh DNS hiện tại

Với từng hostname trong phạm vi, truy vấn các loại bản ghi cần thiết qua resolver được phép. Ghi lại câu trả lời, TTL, resolver, thời gian và trạng thái phân giải. Có thể đối chiếu với máy chủ DNS có thẩm quyền nếu quy trình cho phép.

Ví dụ truy vấn DNS thông thường cho domain tài liệu example.com:

~~~bash
dig example.com A
dig example.com AAAA
dig example.com NS
dig example.com MX
dig example.com TXT
dig example.com SOA
dig +dnssec example.com A
~~~

Các lệnh trên minh họa cách hỏi resolver về bản ghi cụ thể; chúng không kiểm thử dịch vụ phía sau hostname. Thay domain ví dụ bằng domain thuộc phạm vi đã được phê duyệt và sử dụng resolver theo quy định của tổ chức.

### Bước 5: Phân giải quan hệ và liên kết tài sản

Theo dõi CNAME chain, IP đích, NS delegation và quan hệ giữa hostname với ứng dụng, cloud resource, API hoặc nhà cung cấp. Ghi rõ đích nội bộ hay bên thứ ba. Nếu hostname phân giải qua CDN hoặc load balancer dùng chung, không mặc định IP trả về là máy chủ riêng của tổ chức.

### Bước 6: Xác minh chủ sở hữu và trạng thái dịch vụ

Đối chiếu hostname với đội sở hữu ứng dụng, cấu hình triển khai và người quản lý domain. Nếu cần kiểm tra dịch vụ phía sau, thực hiện riêng trong phạm vi kiểm thử đã được phê duyệt. Không coi câu trả lời DNS thành công là bằng chứng ứng dụng đang hoạt động bình thường hoặc an toàn.

### Bước 7: Phân loại phát hiện và giao xử lý

Phân loại tên đang hoạt động, tên chưa xác minh, bản ghi lỗi thời, CNAME có dấu hiệu mồ côi, hostname không rõ owner và cấu hình cần rà soát. Ghi mức tin cậy, bằng chứng và hành động tiếp theo.

### Bước 8: Cập nhật inventory và lưu bằng chứng

Lưu bản ghi đã chuẩn hóa, nguồn dữ liệu, thời điểm truy vấn, resolver và trạng thái xác minh. Gắn owner và ngày cần rà soát. Giữ lịch sử thay đổi để có thể so sánh theo thời gian.

## 6. Các loại bản ghi cần chú ý

### 6.1. A và AAAA

A và AAAA cho biết hostname đang phân giải đến địa chỉ IPv4 hoặc IPv6. Cần kiểm tra cả hai vì một dịch vụ có thể được công bố qua IPv6 dù inventory cũ chỉ có IPv4.

Không nên kết luận rằng một IP là tài sản riêng của tổ chức chỉ từ bản ghi A/AAAA. IP có thể thuộc CDN, cloud load balancer, shared hosting hoặc nhà cung cấp. Cần xác minh quyền sở hữu và quan hệ dịch vụ qua nguồn có thẩm quyền.

### 6.2. CNAME

CNAME cho biết một hostname là bí danh của hostname khác. Điều này thường xuất hiện khi dùng CDN, SaaS, website hosting hoặc dịch vụ cloud.

Một CNAME trỏ tới đích không còn tồn tại hoặc tài nguyên nhà cung cấp đã bị giải phóng có thể tạo nguy cơ **dangling DNS**. Trong một số điều kiện, kẻ khác có thể đăng ký lại tài nguyên đích và nhận lưu lượng dành cho hostname cũ. Đây là tình huống cần xác minh với nhà cung cấp và chủ sở hữu, không phải bằng chứng rằng hostname chắc chắn có thể bị chiếm.

Khi phát hiện CNAME đáng ngờ:

- Xác minh hostname còn được sử dụng không.
- Xác định nhóm sở hữu và dịch vụ đích.
- Kiểm tra trạng thái tài nguyên qua bảng điều khiển hoặc API quản trị được cấp quyền.
- Nếu không còn sử dụng, gỡ hoặc cập nhật bản ghi theo quy trình thay đổi DNS.
- Nếu vẫn cần sử dụng, khôi phục liên kết tới tài nguyên hợp lệ và xác minh quyền sở hữu.

Không đăng ký tài nguyên đích hoặc thực hiện thao tác chiếm quyền thử nghiệm khi chưa có phê duyệt rõ ràng.

### 6.3. MX và TXT

MX giúp xác định hạ tầng nhận email. TXT thường được dùng cho SPF, xác minh domain, chính sách email và nhiều tích hợp khác. Các bản ghi này có thể tiết lộ nhà cung cấp hoặc cấu hình bảo mật.

Khi rà soát email, cần xem xét tính nhất quán của SPF, DKIM và DMARC cùng với nhà cung cấp thực tế. Không xóa TXT record chỉ vì không hiểu mục đích; có thể làm gián đoạn xác minh dịch vụ hoặc gửi nhận email. Hãy xác định owner trước khi thay đổi.

TXT record đôi khi chứa giá trị xác minh hoặc thông tin cấu hình. Không công bố lại các giá trị có thể hỗ trợ lạm dụng trong báo cáo công khai; chỉ lưu phần cần thiết trong hệ thống có kiểm soát.

### 6.4. NS và SOA

NS cho biết máy chủ DNS có thẩm quyền cho zone. SOA chứa thông tin quản trị và đồng bộ. Cần rà soát:

- Zone có được ủy quyền đúng tới nhà cung cấp đang quản lý không?
- Máy chủ DNS có còn thuộc quyền kiểm soát của tổ chức hoặc nhà cung cấp hợp lệ không?
- Zone con có owner và quy trình thay đổi riêng không?
- Serial và thông tin SOA có nhất quán theo mô hình vận hành không?
- Có bản ghi NS cũ hoặc delegation không còn được quản lý không?

### 6.5. SRV, CAA và PTR

SRV có thể công bố vị trí dịch vụ như hệ thống thoại, chat hoặc dịch vụ nội bộ. CAA thể hiện chính sách CA được phép cấp chứng thư cho domain. PTR hỗ trợ đối chiếu tên máy chủ qua reverse DNS.

Các loại bản ghi này cần được diễn giải theo kiến trúc thực tế. Một SRV record không tự chứng minh dịch vụ có thể truy cập từ Internet; một PTR record cũng không phải nguồn xác nhận duy nhất về chủ sở hữu IP.

## 7. Wildcard, split-horizon và DNSSEC

### 7.1. Wildcard DNS

Wildcard record có thể làm nhiều hostname chưa được khai báo riêng vẫn phân giải tới cùng một đích. Điều này hữu ích cho một số kiến trúc nhưng làm discovery khó hơn: câu trả lời DNS thành công không chứng minh hostname đó là một ứng dụng đã được triển khai.

Khi gặp wildcard, cần:

- Xác định wildcard được cấu hình ở zone nào và có mục đích gì.
- So sánh hostname đã biết với tên ngẫu nhiên trong môi trường kiểm thử được phép để hiểu hành vi wildcard.
- Đối chiếu với cấu hình ingress, virtual host và ứng dụng thực tế.
- Không đưa mọi tên được wildcard phân giải vào inventory như một dịch vụ riêng.

### 7.2. Split-horizon DNS

Split-horizon DNS trả lời khác nhau tùy resolver, mạng hoặc vị trí của người truy vấn. Ví dụ, internal.example.com có thể phân giải thành địa chỉ private khi truy vấn từ mạng nội bộ nhưng không có câu trả lời công khai.

Để inventory đầy đủ, cần ghi rõ góc nhìn truy vấn: resolver công khai, resolver nội bộ, mạng VPN hoặc môi trường cloud. Chỉ ghi một câu trả lời mà không ghi nguồn có thể khiến nhóm hiểu sai phạm vi tiếp cận.

### 7.3. DNSSEC

DNS Security Extensions (DNSSEC) bổ sung cơ chế xác thực tính toàn vẹn và nguồn gốc dữ liệu DNS thông qua chữ ký số trong chuỗi phân giải. DNSSEC giúp resolver xác minh câu trả lời có được ký hợp lệ theo chuỗi tin cậy hay không.

DNSSEC không mã hóa truy vấn DNS, không bảo vệ nội dung website và không thay thế TLS. Khi rà soát, cần kiểm tra việc ký zone, DS record ở zone cha, trạng thái xác thực và quy trình luân chuyển khóa. Cấu hình sai trong chuỗi DNSSEC có thể khiến resolver xác thực từ chối câu trả lời hợp lệ.

## 8. Rủi ro thường gặp được phát hiện qua DNS

| Phát hiện | Vì sao cần quan tâm | Hướng xác minh |
|---|---|---|
| Hostname không rõ owner | Không có nhóm chịu trách nhiệm theo dõi và gia cố | Đối chiếu CMDB, cloud inventory và nhóm triển khai |
| Bản ghi trỏ tới IP cũ | Có thể dẫn tới tài nguyên không còn quản lý hoặc sai định tuyến | Kiểm tra quyền sở hữu IP và cấu hình hạ tầng |
| Dangling CNAME | Có thể tham chiếu tới tài nguyên nhà cung cấp đã bị giải phóng | Xác minh trạng thái resource qua kênh quản trị được phép |
| Subdomain thử nghiệm bị bỏ quên | Có thể chứa mã cũ, dữ liệu thử nghiệm hoặc cấu hình yếu | Xác nhận môi trường, owner và mục đích |
| Wildcard quá rộng | Có thể khiến tên không tồn tại vẫn phân giải | Đối chiếu wildcard với virtual host và ứng dụng |
| Delegation lỗi thời | Zone con có thể được quản lý sai hoặc mất kiểm soát | Xác minh NS, DS và chủ sở hữu zone |
| TXT record cũ | Có thể để lại cấu hình xác minh hoặc thông tin tích hợp không còn cần | Xác nhận với owner trước khi thay đổi |
| Thiếu AAAA hoặc quản lý IPv6 không rõ | Một đường tiếp cận có thể không được inventory theo dõi | Đối chiếu DNS với cấu hình mạng IPv6 |
| DNSSEC không nhất quán | Có thể gây lỗi phân giải hoặc giảm khả năng xác thực câu trả lời | Kiểm tra chuỗi ký và DS qua resolver xác thực |
| Hostname trỏ tới dịch vụ bên thứ ba | Có thể tạo phụ thuộc và rủi ro nhà cung cấp | Xác minh hợp đồng, cấu hình và dữ liệu trao đổi |

DNS discovery phát hiện dấu hiệu cần điều tra. Mức độ rủi ro cuối cùng phải xét khả năng tiếp cận, giá trị tài sản, quyền, cấu hình dịch vụ và bằng chứng từ hệ thống có thẩm quyền.

## 9. Cấu trúc DNS inventory

Một bản ghi hostname nên có đủ thông tin để nhóm vận hành nhận biết, xác minh và quản lý thay đổi.

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| FQDN | Tên đầy đủ | api.example.com |
| Domain / zone | Zone quản lý | example.com |
| Record type | Loại bản ghi | A, AAAA, CNAME |
| Record value | Giá trị trả về | Địa chỉ IP hoặc hostname đích |
| TTL | Thời gian cache câu trả lời | 300 giây |
| Resolver / source | Nguồn truy vấn hoặc phát hiện | Resolver nội bộ, DNS provider |
| First seen / last seen | Lần đầu và lần cuối quan sát | Ngày phát hiện, ngày xác minh |
| Environment | Môi trường | Production, staging, development |
| Service / asset | Ứng dụng hoặc tài sản liên quan | Checkout API |
| Owner | Nhóm chịu trách nhiệm | Nhóm nền tảng thanh toán |
| Provider | Nhà cung cấp DNS hoặc dịch vụ đích | DNS provider / CDN |
| Exposure | Góc nhìn tiếp cận | Public, internal, split-horizon |
| Status | Trạng thái xác minh | Active, stale, unknown, retired |
| Evidence | Bằng chứng liên kết | Zone export, query result, IaC |
| Review date | Ngày cần rà soát | Ngày theo chu kỳ nội bộ |

Ví dụ bản ghi giả định:

~~~yaml
fqdn: api.example.com
zone: example.com
records:
  - type: CNAME
    value: api-edge.vendor.example
    ttl: 300
environment: production
service: checkout-api
owner: payments-platform
exposure: public
source:
  - approved-zone-export
  - dns-query
status: verified
last_verified: 2026-11-20
~~~

Inventory không nên chứa secret, token hoặc dữ liệu nhạy cảm. Nếu cần ghi nhận TXT record phục vụ xác minh, chỉ lưu metadata và tham chiếu được bảo vệ theo chính sách tổ chức.

## 10. Đánh giá độ tin cậy của kết quả

Không phải mọi phát hiện đều có độ tin cậy như nhau. Có thể gắn mức bằng chứng:

- **Đã xác minh:** bản ghi được đối chiếu với zone có thẩm quyền và owner hoặc cấu hình triển khai.
- **Có bằng chứng hỗ trợ:** xuất hiện trong nhiều nguồn độc lập, nhưng chưa xác nhận được quyền sở hữu hoặc trạng thái dịch vụ.
- **Chưa xác minh:** chỉ xuất hiện trong nguồn thụ động, CT log hoặc quan sát lịch sử.
- **Đã ngừng sử dụng:** owner xác nhận đã gỡ và có bằng chứng cấu hình hoặc trạng thái tương ứng.

Khi ghi kết quả, cần lưu thời điểm, resolver, nguồn, loại truy vấn, câu trả lời và TTL. DNS có thể thay đổi theo thời gian, cache và vị trí địa lý. Cùng một hostname có thể trả nhiều địa chỉ hoặc câu trả lời khác nhau giữa các resolver.

Một số nguyên nhân khiến kết quả khác nhau:

- TTL và cache của resolver.
- Geo-DNS hoặc load balancing.
- Split-horizon và private DNS.
- CDN hoặc anycast.
- Cấu hình thay đổi trong lúc thu thập.
- Bản ghi lịch sử từ passive DNS.

Vì vậy, một lần truy vấn không đủ để kết luận một hostname đã bị gỡ hoặc một tài nguyên đã ngừng hoạt động. Với phát hiện quan trọng, cần xác minh qua nguồn có thẩm quyền và lặp lại theo thời điểm phù hợp.

## 11. Theo dõi thay đổi DNS

DNS là cấu hình động. Hostname mới có thể được thêm khi triển khai tính năng, địa chỉ IP có thể đổi khi chuyển cloud, và bản ghi cũ có thể còn lại sau migration.

Nên theo dõi:

- Zone mới hoặc thay đổi quyền quản lý zone.
- Hostname mới và bản ghi mới được tạo.
- Thay đổi A/AAAA, CNAME, MX, NS, TXT, SRV, CAA hoặc PTR.
- Thay đổi TTL hoặc wildcard.
- Thay đổi delegation, DS và trạng thái DNSSEC.
- Bản ghi không còn khớp với cấu hình cloud hoặc IaC.
- Hostname không có owner hoặc không được xác minh trong thời hạn.

Có thể tích hợp kiểm tra DNS vào quy trình change management và CI/CD. Khi một bản ghi được thêm hoặc sửa, yêu cầu cần có owner, mục đích, môi trường, đích phân giải và phê duyệt phù hợp. Sau thay đổi, xác minh kết quả từ góc nhìn resolver cần thiết và cập nhật inventory.

Một số chỉ số hữu ích:

- Tỷ lệ hostname có owner và môi trường được xác định.
- Tỷ lệ bản ghi được xác minh với zone có thẩm quyền.
- Số bản ghi không rõ owner hoặc không còn khớp tài nguyên.
- Số CNAME có đích không còn được xác minh.
- Thời gian xử lý phát hiện DNS lỗi thời.
- Số thay đổi DNS ngoài quy trình được phê duyệt.

## 12. Xử lý phát hiện và thay đổi an toàn

Không nên xóa hoặc sửa bản ghi chỉ vì một công cụ đánh dấu là bất thường. Một bản ghi có thể đang phục vụ hệ thống cũ, quy trình email, xác minh nhà cung cấp hoặc luồng khôi phục.

Quy trình xử lý:

1. Ghi nhận phát hiện, nguồn, thời điểm và bằng chứng.
2. Xác định owner của domain, zone và dịch vụ đích.
3. Xác minh bản ghi còn được sử dụng qua cấu hình, log và trao đổi với owner.
4. Đánh giá tác động nếu xóa, sửa hoặc để nguyên.
5. Chọn hành động: giữ và ghi nhận, sửa đích, thu hẹp cấu hình, hoặc gỡ theo change process.
6. Có kế hoạch khôi phục nếu thay đổi gây ảnh hưởng.
7. Xác minh sau thay đổi từ resolver và hệ thống phụ thuộc.
8. Cập nhật inventory, trạng thái finding và bằng chứng hoàn tất.

Với phát hiện có dấu hiệu chiếm quyền hoặc rò rỉ, cần chuyển tới nhóm ứng phó theo quy trình tổ chức. Tránh tự thực hiện thao tác trên tài nguyên của nhà cung cấp hoặc bên thứ ba khi chưa có quyền rõ ràng.

## 13. Checklist DNS discovery

Trước khi kết thúc một đợt discovery, hãy kiểm tra:

- [ ] Domain, zone và phạm vi được phê duyệt rõ ràng.
- [ ] Domain của bên thứ ba và ngoại lệ được đánh dấu.
- [ ] Nguồn thụ động, nguồn nội bộ và resolver truy vấn được ghi nhận.
- [ ] Hostname và bản ghi A, AAAA, CNAME, MX, NS, SOA, TXT, SRV, CAA và PTR được xem xét khi phù hợp.
- [ ] CNAME chain, wildcard, delegation và split-horizon được đánh giá.
- [ ] IPv4 và IPv6 được đối chiếu.
- [ ] DNSSEC được xem xét nếu zone có sử dụng.
- [ ] Hostname được liên kết với ứng dụng, tài sản, môi trường và owner.
- [ ] Phát hiện lịch sử được xác minh trước khi xem là tài sản đang hoạt động.
- [ ] Dangling record và hostname không rõ owner được giao xử lý.
- [ ] Không có tương tác chủ động ngoài phạm vi hoặc vượt giới hạn đã phê duyệt.
- [ ] Inventory có nguồn, thời điểm, bằng chứng và ngày rà soát tiếp theo.

## 14. Ví dụ thực hành: rà soát domain của một ứng dụng

Giả sử tổ chức quản lý example.com và được phép rà soát các zone của mình. Một đợt DNS discovery có thể diễn ra như sau:

1. Lấy danh sách zone từ DNS provider và xác nhận nhóm quản lý.
2. Thu thập hostname từ zone export, CMDB, IaC và certificate inventory.
3. Bổ sung tên gợi ý từ passive DNS hoặc CT log trong phạm vi domain đã phê duyệt.
4. Chuẩn hóa và loại bỏ tên trùng, giữ lại nguồn của từng phát hiện.
5. Truy vấn DNS cho các hostname đã chọn, ghi nhận A/AAAA/CNAME và loại bản ghi liên quan.
6. Đối chiếu CNAME với CDN hoặc cloud resource tương ứng.
7. Phát hiện một hostname staging không có owner và một CNAME trỏ tới đích cũ.
8. Gửi phát hiện cho nhóm phụ trách xác minh trạng thái, mục đích và tác động.
9. Nếu được xác nhận không còn sử dụng, tạo thay đổi DNS theo quy trình được phê duyệt và kiểm tra lại sau khi áp dụng.
10. Cập nhật inventory, lưu bằng chứng và đưa hostname vào lịch rà soát.

Kết quả của hoạt động này là một danh mục DNS có thể truy vết, gắn với tài sản và người chịu trách nhiệm. Nó giúp nhóm bảo mật biết hostname nào cần kiểm thử tiếp, nhóm vận hành biết bản ghi nào cần duy trì và tổ chức biết thay đổi nào làm mở rộng bề mặt tiếp xúc.

## 15. Những sai lầm thường gặp

- **Coi kết quả passive DNS là trạng thái hiện tại:** bản ghi lịch sử có thể đã lỗi thời.
- **Chỉ thu thập A record:** bỏ qua IPv6, CNAME, email, delegation và các loại bản ghi dịch vụ.
- **Coi mọi hostname phân giải được là dịch vụ đang chạy:** wildcard hoặc CDN có thể trả lời cho tên không có ứng dụng riêng.
- **Không ghi nguồn và thời điểm:** không thể đánh giá độ mới hoặc tái lập kết quả.
- **Nhầm IP dùng chung là tài sản riêng:** CDN và cloud provider có thể dùng chung địa chỉ cho nhiều khách hàng.
- **Không xác minh CNAME:** bỏ sót phụ thuộc nhà cung cấp hoặc đích đã bị giải phóng.
- **Tự ý thử zone transfer hoặc quét hệ thống phía sau:** vượt quá phạm vi discovery đã phê duyệt.
- **Xóa bản ghi theo cảnh báo tự động:** có thể làm gián đoạn email, xác minh domain hoặc dịch vụ production.
- **Không liên kết owner:** phát hiện tồn tại nhưng không có người chịu trách nhiệm.
- **Không theo dõi thay đổi:** inventory nhanh chóng lỗi thời khi triển khai và migration diễn ra.

## 16. Tự kiểm tra

1. DNS discovery khác kiểm thử ứng dụng ở điểm nào?
2. Vì sao kết quả từ passive DNS hoặc Certificate Transparency cần được xác minh?
3. CNAME trỏ tới đích không còn tồn tại có thể tạo ra rủi ro gì?
4. Wildcard DNS và split-horizon ảnh hưởng thế nào đến kết quả inventory?
5. Vì sao cần ghi resolver, TTL, nguồn và thời điểm của mỗi kết quả DNS?
6. Trước khi sửa hoặc xóa một bản ghi, cần xác minh những thông tin nào?

DNS discovery có kiểm soát giúp tổ chức nhận diện hostname và dịch vụ liên quan, hiểu quan hệ giữa domain với tài sản, phát hiện bản ghi lỗi thời và duy trì danh mục có thể kiểm chứng. Giá trị của kết quả phụ thuộc vào phạm vi được ủy quyền, nguồn dữ liệu, xác minh với chủ sở hữu và việc theo dõi thay đổi theo thời gian.
