# Xác định lỗi ảnh hưởng một người dùng, một máy, một vùng hay toàn hệ thống

## Mục tiêu học tập

Khi nhận thông báo “không vào được hệ thống”, kỹ sư vận hành cần xác định **ai bị ảnh hưởng, ở đâu, bằng thiết bị nào, khi thực hiện thao tác gì và từ thời điểm nào**. Đây là bước khoanh vùng sự cố trước khi đi sâu vào DNS, IP, routing, TCP, TLS hoặc HTTP. Sau bài học, bạn có thể:

- Phân biệt phạm vi ảnh hưởng theo **người dùng/tài khoản**, **máy/thiết bị**, **mạng hoặc vùng**, **dịch vụ trên diện rộng**.
- Thiết kế các phép thử đối chứng để thay đổi **một biến mỗi lần**, tránh suy đoán nguyên nhân từ một phép thử đơn lẻ.
- Thu thập và diễn giải bằng chứng từ máy trạm, DNS, kết nối TCP, HTTP, hệ thống giám sát và log.
- Viết nhận định phạm vi ảnh hưởng có mức độ tin cậy, ngoại lệ, bước xác minh tiếp theo và thông tin bàn giao rõ ràng.

> **Nguyên tắc:** “Không truy cập được” là **triệu chứng**, chưa phải tên nguyên nhân. Khoanh vùng là xác định ranh giới nơi triệu chứng xuất hiện và nơi nó không xuất hiện; việc tìm nguyên nhân gốc cần những kiểm chứng tiếp theo.

## 1. Hiểu đúng các cấp độ ảnh hưởng

| Phạm vi bước đầu | Biểu hiện gợi ý | Giả thuyết nên kiểm tra | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| **Một người dùng/tài khoản** | Cùng tài khoản lỗi trên nhiều thiết bị; tài khoản khác dùng được trong điều kiện tương đương | Quyền truy cập, trạng thái tài khoản, SSO, MFA, phiên đăng nhập, chính sách theo nhóm | Chưa đủ bằng chứng để kết luận mạng hoặc máy hoàn toàn bình thường |
| **Một máy/thiết bị** | Nhiều tài khoản lỗi trên một máy; các máy khác trong cùng mạng truy cập được | Cấu hình IP, DNS, proxy, VPN, route, firewall, chứng chỉ tin cậy, thời gian hệ thống, ứng dụng cục bộ | Không mặc nhiên quy lỗi cho card mạng hoặc hệ điều hành |
| **Một mạng, địa điểm hoặc vùng** | Nhiều người và nhiều máy lỗi tại cùng LAN/VLAN/chi nhánh/ISP/vùng địa lý; ngoài phạm vi đó truy cập được | DHCP/DNS cục bộ, gateway, routing, NAT, firewall, WAN, ISP, CDN/WAF hoặc chính sách định tuyến theo vùng | “Vùng” có thể là vùng mạng logic, không trùng ranh giới địa lý |
| **Diện rộng/toàn hệ thống** | Nhiều mạng, địa điểm và loại thiết bị độc lập cùng lỗi đối với một dịch vụ | Thành phần dịch vụ dùng chung, danh tính tập trung, DNS authoritative, load balancer, API/backend, cấu hình phát hành | Chưa thể tuyên bố “toàn hệ thống” nếu chỉ thấy vài báo cáo hoặc một dashboard |

Các cấp độ trên là **giả thuyết phân loại**, không phải bốn nguyên nhân loại trừ nhau. Ví dụ một thay đổi quyền truy cập có thể làm lỗi cả nhóm tài khoản; một lỗi CDN có thể ảnh hưởng khách hàng từ một số ISP nhưng không theo tỉnh thành; lỗi một chức năng thanh toán có thể xảy ra toàn quốc trong khi trang chủ vẫn hoạt động. Luôn ghi rõ **dịch vụ/chức năng nào** và **nhóm đối tượng nào** đang được xét.

### Sáu chiều cần khóa lại khi so sánh

1. **Danh tính:** tài khoản, vai trò, nhóm quyền, trạng thái đăng nhập và cách xác thực.
2. **Thiết bị:** tên máy đã ẩn thông tin nhạy cảm, hệ điều hành, trình duyệt/ứng dụng, VPN/proxy và thời điểm cập nhật gần đây.
3. **Đường truy cập:** Wi-Fi hay dây, VLAN, DNS resolver, gateway, VPN, ISP, chi nhánh, vùng cloud hoặc điểm CDN.
4. **Đích và hành động:** hostname, cổng, URL/API, GET/POST, đăng nhập/xem dữ liệu/tải tệp; các đường dẫn khác nhau có thể có backend khác nhau.
5. **Thời gian:** mốc bắt đầu, múi giờ, lỗi liên tục hay gián đoạn, thay đổi vừa triển khai, thời điểm thử lại.
6. **Lớp quan sát:** phân giải tên, địa chỉ/route, TCP, TLS, mã HTTP, phản hồi ứng dụng và log máy chủ.

Muốn kết luận “một máy”, hãy cố giữ **người dùng, đích, thời điểm, mạng** tương đương và đổi máy. Muốn kết luận “một mạng”, hãy giữ **máy, tài khoản, đích** tương đương và chuyển sang một mạng đối chứng được phép sử dụng. Nếu đổi đồng thời tài khoản, máy, mạng và URL, kết quả chỉ có giá trị gợi ý vì không biết biến nào tạo ra khác biệt.

## 2. Tiếp nhận sự cố: chuẩn hóa cùng một phép thử

Một bản ghi ban đầu nên có:

| Câu hỏi | Ví dụ ghi nhận đủ cụ thể |
| --- | --- |
| Ai báo lỗi và có bao nhiêu người tương tự? | 3/5 nhân viên được hỏi tại chi nhánh A; tổng số chưa xác minh |
| Thiết bị và đường mạng nào? | Laptop Windows qua Wi-Fi doanh nghiệp, VPN đang bật |
| Đích và thao tác nào? | Đăng nhập tại https://app.example.com/login; các chức năng khác chưa kiểm tra |
| Lỗi quan sát được? | Trình duyệt báo không phân giải được tên miền; ghi nguyên văn thông điệp |
| Khi nào? | 09:12 ngày 08/12/2026, UTC+7; vẫn xảy ra lúc 09:16 |
| Có điểm đối chứng nào thành công? | Cùng người dùng, cùng URL, chuyển sang mạng di động được phép dùng thì truy cập thành công |
| Bằng chứng kèm theo? | Mã lỗi, request ID nếu có, thời gian lệnh chạy, DNS server được dùng, log đã loại bỏ dữ liệu nhạy cảm |

Tên miền **app.example.com** trong bài chỉ là ví dụ; khi thực hành thay bằng hostname thật do đơn vị vận hành cho phép kiểm tra. Không lưu mật khẩu, cookie, access token, mã MFA, dữ liệu khách hàng hoặc nội dung phiên TLS vào ticket. Khi chụp màn hình hay trích log, chỉ giữ thông tin cần thiết để đối chiếu.

Trước khi mở rộng phạm vi, thống nhất **một kiểm tra có thể lặp lại**: cùng URL hoặc endpoint, cùng kỳ vọng (ví dụ đăng nhập thành công hay trả mã HTTP cụ thể), cùng khoảng thời gian và cùng cách ghi nhận. Một trang trả HTTP 200 nhưng người dùng vẫn không đăng nhập được **không** được đánh dấu thành công cho phép thử đăng nhập.

## 3. Ma trận đối chứng để phân biệt người dùng, máy và mạng

Giả sử tài khoản **A** trên máy **M1**, mạng **N1** đang lỗi. Tạo các phép thử có chủ đích:

| Phép thử | Giữ nguyên | Chỉ thay đổi | Diễn giải nếu kết quả tốt |
| --- | --- | --- | --- |
| A trên M2, vẫn N1 | Tài khoản A, mạng N1, thao tác | Thiết bị M1 → M2 | Nghiêng về vấn đề của M1 hoặc cấu hình gắn với M1 |
| B trên M1, vẫn N1 | Máy M1, mạng N1, thao tác | Tài khoản A → B | Nghiêng về danh tính, quyền hoặc phiên của A |
| A trên M1, qua N2 | Tài khoản A, máy M1, thao tác | Mạng N1 → N2 | Nghiêng về N1 hoặc chính sách phụ thuộc đường mạng |
| A trên M1, N1, một endpoint khác | Tài khoản A, máy M1, mạng N1 | Dịch vụ/đường dẫn | Có thể chỉ một tính năng, backend hoặc hostname lỗi |

**Cách đọc kết quả phải xét cả chiều lỗi và chiều thành công:**

- **A lỗi trên M1 và M2; B thành công trên cả hai**: thiên về tài khoản A hoặc nhóm quyền. Cần kiểm tra log xác thực và chính sách trên máy chủ.
- **A và B đều lỗi trên M1; cùng tài khoản thành công trên M2 cùng mạng**: thiên về M1. Tiếp tục kiểm tra proxy, DNS, route, VPN, firewall và chứng chỉ của máy.
- **A và B trên nhiều máy lỗi ở N1, nhưng chính các máy đó dùng được ở N2**: thiên về N1 hoặc tương tác giữa mạng nguồn và dịch vụ. Cần kiểm tra resolver, gateway, firewall, WAN, ISP và hệ thống đích phân loại theo IP nguồn.
- **Nhiều mạng độc lập lỗi cùng thao tác**: mở rộng điều tra sang thành phần chung của dịch vụ; chưa thể gọi là “toàn hệ thống” khi chưa đo các vùng, chức năng và tuyến truy cập đại diện.

Ví dụ một máy chỉ lỗi khi đăng nhập bằng tài khoản A **không đủ** để kết luận tài khoản A bị hỏng: trình duyệt M1 có thể lưu cookie hoặc chứng chỉ dành riêng cho A. Tương tự, chuyển sang 4G làm hết lỗi chưa chứng minh ISP cũ hỏng; có thể thay đổi DNS, địa chỉ IP nguồn, tuyến CDN, WAF và việc có đi qua VPN hay không. Đó là lý do phải ghi nhận từng biến đi kèm.

### Chọn mẫu theo phạm vi nghi ngờ

| Phạm vi nghi ngờ | Mẫu tối thiểu có ý nghĩa | Nguồn kiểm chứng bổ sung |
| --- | --- | --- |
| Một người dùng | Tài khoản lỗi và tài khoản đối chứng, trên ít nhất hai thiết bị phù hợp | Log SSO/IdP, quyền và lỗi phiên |
| Một máy | Máy lỗi và máy tốt cùng mạng; thử nhiều tài khoản nếu được phép | Log hệ điều hành, VPN, proxy, endpoint agent |
| Một VLAN/chi nhánh | Nhiều máy và ít nhất hai kiểu kết nối tại đó; một mạng ngoài chi nhánh | DHCP/DNS, gateway, firewall, WAN, giám sát thiết bị |
| Một vùng/ISP | Các điểm đo độc lập trong và ngoài vùng; cùng URL, cùng mốc thời gian | Synthetic monitoring, RUM, CDN edge, WAF, ASN, log cân bằng tải |
| Diện rộng | Điểm đo từ nhiều vùng và mạng độc lập, kiểm tra nhiều chức năng trọng yếu | SLO/error rate toàn dịch vụ, backend, control plane, deployment timeline |

“Tối thiểu” ở đây có nghĩa là **các đối chứng cần có về mặt logic**, không phải cỡ mẫu thống kê cố định. Một báo cáo khẩn cấp có thể được xử lý ngay trước khi đủ mẫu; khi đó ghi rõ phạm vi **tạm xác nhận** và phạm vi **chưa kiểm tra**.

## 4. Đo từ lớp ngoài vào lớp trong

Để so sánh công bằng, chạy cùng phép thử ở **điểm bị lỗi** và **điểm đối chứng hoạt động tốt**, ghi cả thời điểm và kết quả. Các lệnh sau phục vụ chẩn đoán đọc thông tin; tùy hệ điều hành và môi trường có thể cần công cụ tương đương.

### Trên Windows

~~~powershell
# Xem IP, gateway, DNS server, DHCP và tình trạng adapter
ipconfig /all

# Kiểm tra route IPv4 trên máy
route print -4

# Hỏi DNS theo resolver mà máy đang sử dụng
Resolve-DnsName app.example.com

# Chỉ xác nhận khả năng thiết lập TCP tới cổng 443
Test-NetConnection app.example.com -Port 443

# Đo kết nối HTTPS và mã phản hồi; đường dẫn /health phải được đơn vị vận hành xác nhận
curl.exe -sS -o NUL -w "http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n" --connect-timeout 3 --max-time 12 https://app.example.com/health
~~~

### Trên Linux có systemd-resolved

~~~bash
ip -br addr
ip route
resolvectl status
resolvectl query app.example.com

curl -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 3 --max-time 12 https://app.example.com/health
~~~

Nếu máy không dùng **systemd-resolved**, thay **resolvectl** bằng công cụ phù hợp như **getent hosts**, **dig** hoặc **nslookup**, đồng thời kiểm tra cấu hình resolver thực tế. Trên macOS có thể dùng **scutil --dns**, **route -n get** và **curl**. Một số endpoint không triển khai đường dẫn /health; khi đó thử URL nghiệp vụ đã được phép và xác định rõ phản hồi mong đợi.

| Quan sát | Gợi ý khoanh vùng | Hạn chế cần nhớ |
| --- | --- | --- |
| Máy không có IP hợp lệ hoặc sai subnet/gateway | Thiết bị, DHCP, VLAN, cổng switch, Wi-Fi | Truy cập qua IPv6 hoặc VPN vẫn có thể khác |
| DNS trả SERVFAIL/NXDOMAIN hoặc timeout chỉ trong một mạng | Resolver, DNS forwarding, split DNS, policy theo mạng | NXDOMAIN có thể là phản hồi đúng cho tên không tồn tại; cần so với hostname hợp lệ |
| DNS thành công nhưng kết nối TCP 443 timeout tại một site | Route, ACL/firewall, WAN, NAT, nhà mạng hoặc đích lọc IP nguồn | Timeout không tự xác định hop nào hỏng |
| TCP 443 thành công nhưng TLS handshake/chứng chỉ lỗi | SNI, chuỗi chứng chỉ, thời gian máy, proxy kiểm tra TLS, chính sách TLS | TCP thành công không chứng minh HTTPS hoạt động |
| HTTP 401/403 trên một nhóm tài khoản | Xác thực, phân quyền, token, WAF hoặc chính sách phía ứng dụng | 401/403 đôi khi là phản hồi mong đợi với endpoint cần đăng nhập |
| HTTP 5xx tăng trên nhiều nguồn độc lập | Load balancer, reverse proxy, dịch vụ phụ thuộc hoặc backend | Mã 5xx có thể phát sinh tại edge cục bộ, không nhất thiết backend toàn cầu |
| HTTP 200 nhưng chức năng vẫn lỗi | JavaScript, API phụ, dữ liệu, quyền hoặc logic ứng dụng | Không dùng 200 của trang chủ thay cho kết quả nghiệp vụ |

Khi đọc thời gian **curl**, các mốc DNS/TCP/TLS/total là thời gian tích lũy từ đầu request; muốn biết khoảng chênh lệch từng giai đoạn phải lấy hiệu giữa các mốc tương ứng. Mã **http=000** chỉ cho biết chưa nhận được phản hồi HTTP hợp lệ; cần đọc lỗi kèm theo để biết DNS, TCP hay TLS đang thất bại. Không dùng tùy chọn bỏ qua xác minh chứng chỉ để “chứng minh đã sửa” lỗi TLS.

**Ping và traceroute:** ping thất bại có thể chỉ do ICMP bị lọc; traceroute có thể không hiện các hop do thiết bị không phản hồi TTL exceeded. Chúng là dấu hiệu hỗ trợ, không đủ để kết luận dịch vụ HTTPS bị ngắt. Khi kiểm tra HTTP có chuyển hướng đăng nhập, mã 302 cũng không mặc nhiên là lỗi. Với endpoint trả 405 cho HEAD, hãy dùng phương thức được hỗ trợ thay vì coi 405 là sự cố mạng.

## 5. Từ kết quả đo tới nhận định về phạm vi

Một quy trình thực hành nhất quán:

1. **Xác nhận triệu chứng:** tái hiện một thao tác cụ thể, ghi lỗi nguyên văn, thời gian, tài khoản/thiết bị/mạng/URL và kết quả thực tế.
2. **Tạo điểm tốt và điểm lỗi:** chọn đối chứng tương tự nhất; nếu chỉ có một điểm lỗi, ghi rõ rằng phạm vi chưa xác nhận.
3. **Thử từng biến:** đổi tài khoản, đổi máy, đổi mạng, đổi vị trí đo hoặc endpoint, mỗi lần giữ các biến còn lại ổn định nhất có thể.
4. **Phân lớp kỹ thuật:** so sánh IP và route → DNS → TCP → TLS → HTTP → chức năng ứng dụng. Không kiểm tra các lớp sâu hơn bằng giả định lớp trước đã thành công.
5. **Đối chiếu với telemetry:** kiểm tra log và metric theo site/VLAN/ASN/vùng, hostname, HTTP status, request ID, phiên bản ứng dụng và thời gian triển khai; xác minh các nhóm “không lỗi”.
6. **Chốt phạm vi tạm thời cùng độ tin cậy:** ghi số lượng mẫu đã kiểm, nơi có và không có lỗi, điều kiện kiểm tra, giả thuyết và bước xác minh tiếp theo; cập nhật khi có chứng cứ mới.

<details>
<summary>Cách xác định nhanh nhánh điều tra</summary>

~~~text
Cùng tài khoản lỗi ở nhiều thiết bị?
  Có → thử tài khoản khác trong cùng điều kiện.
        Tài khoản khác tốt → kiểm tra danh tính/nhóm quyền.
  Không → thử nhiều tài khoản trên đúng máy lỗi.
        Nhiều tài khoản cùng lỗi → kiểm tra thiết bị.

Nhiều máy trong cùng mạng lỗi?
  Có → chuyển một máy sang mạng đối chứng được phép.
        Mạng khác tốt → kiểm tra mạng nguồn, DNS, tuyến, firewall, CDN/WAF.

Nhiều mạng độc lập ở nhiều vùng cùng lỗi?
  Có → đối chiếu metric và log của dịch vụ dùng chung.
        Xác nhận cùng thao tác cùng lỗi → cân nhắc sự cố diện rộng.
~~~

</details>

Đây là **cây định hướng**, không phải luật suy diễn tuyệt đối. Khi các kết quả mâu thuẫn, xem lại tác động của cache DNS, cookie, VPN, policy theo tài khoản/thiết bị, IPv4/IPv6, cân bằng tải và cách thu thập mẫu trước khi khẳng định phạm vi.

## 6. Tình huống thực hành: chi nhánh không vào được ứng dụng

**Bối cảnh giả định:** Lúc 09:12 (UTC+7), tổng đài nhận báo cáo ứng dụng quản lý kho tại **app.example.com** không mở được từ văn phòng Đà Nẵng. Một người dùng mô tả “mạng công ty hỏng hết”. Nhóm trực ca thực hiện cùng phép thử truy cập trang đăng nhập, thu được:

| Điểm thử | Tài khoản/thiết bị/mạng | DNS | Kết quả HTTPS |
| --- | --- | --- | --- |
| P1 | A / laptop M1 / Wi-Fi công ty Đà Nẵng | SERVFAIL qua DNS nội bộ chi nhánh | Không truy cập được |
| P2 | B / laptop M2 / LAN dây Đà Nẵng | SERVFAIL qua cùng DNS nội bộ | Không truy cập được |
| P3 | A / laptop M1 / mạng di động được phép dùng | Phân giải thành công qua resolver của mạng đối chứng | Trang đăng nhập tải được |
| P4 | C / laptop M3 / LAN công ty Hà Nội | Phân giải thành công | Trang đăng nhập tải được |
| P5 | Synthetic monitor từ vùng cloud độc lập | Phân giải thành công | Kết quả kiểm tra thành công |

Giả sử dịch vụ đã xác nhận hostname hợp lệ và thời điểm thử gần nhau. **Nhận định hợp lý:** hiện có bằng chứng lỗi tập trung trên mạng doanh nghiệp tại chi nhánh Đà Nẵng, rõ nhất ở **khâu phân giải tên qua DNS nội bộ**. Chưa có bằng chứng cho thấy tài khoản A hỏng, máy M1 hỏng, đường HTTPS toàn hệ thống hỏng hoặc bản thân ISP là nguyên nhân gốc.

**Kiểm chứng tiếp theo:**

1. Kiểm tra cấu hình DNS đang cấp cho máy P1/P2, tình trạng resolver và log truy vấn đúng mốc lỗi.
2. So sánh truy vấn qua resolver nội bộ ở chi nhánh với resolver doanh nghiệp khỏe mạnh được phê duyệt; không tự đổi DNS sản xuất sang máy chủ công cộng.
3. Xác định resolver lỗi ở cache, vùng DNS nội bộ, forwarder, đường tới upstream hay chính sách chặn; xem liệu các tên miền khác cũng chịu ảnh hưởng không.
4. Đo bao nhiêu VLAN/nhóm máy trong chi nhánh có triệu chứng giống nhau và xác nhận chi nhánh/vùng khác vẫn hoạt động.
5. Chỉ thực hiện thay đổi cấu hình hoặc chuyển đường dự phòng theo quy trình vận hành khi có đủ bằng chứng và đánh giá tác động.

Mẫu thông báo trạng thái lúc 09:20:

> Đã xác nhận lỗi phân giải app.example.com từ hai máy trên Wi-Fi và LAN doanh nghiệp tại chi nhánh Đà Nẵng. Cùng máy và tài khoản truy cập được từ mạng di động; điểm thử Hà Nội và hệ thống giám sát ngoài chi nhánh hoạt động. **Phạm vi tạm thời:** mạng doanh nghiệp chi nhánh Đà Nẵng, chưa xác định hết các VLAN/ứng dụng liên quan. **Giả thuyết ưu tiên:** DNS resolver hoặc đường chuyển tiếp DNS của chi nhánh. Đang kiểm tra log resolver và mở rộng lấy mẫu; sẽ cập nhật khi xác minh thêm.

Nếu sau đó toàn bộ 40 điểm synthetic trên nhiều khu vực đều trả HTTP 503 cùng một API, trong khi DNS và TCP/TLS của các điểm này bình thường, phải **mở rộng phạm vi** sang lớp ứng dụng/đích dùng chung. Không cố bảo vệ giả thuyết “lỗi chi nhánh” khi có chứng cứ mới.

## 7. Những bẫy thường dẫn đến kết luận sai

- **Một người phản ánh đầu tiên ≠ chỉ một người bị ảnh hưởng.** Hỏi thêm đại diện cùng nhóm và kiểm tra telemetry.
- **Nhiều ticket ≠ nhiều nơi lỗi độc lập.** Các ticket có thể đến từ một văn phòng, một subnet, một ISP hoặc một trình duyệt.
- **Đổi mạng thành công ≠ chắc chắn hỏng router.** Có thể đồng thời đổi DNS resolver, tuyến, IP nguồn, CDN edge, VPN hoặc WAF policy.
- **Nhiều người lỗi ≠ sự cố toàn hệ thống.** Một lỗi quyền theo nhóm hay một VLAN chung có thể ảnh hưởng hàng trăm người.
- **DNS phân giải ra IP ≠ truy cập ứng dụng thành công.** Vẫn phải xác minh route, TCP, TLS, HTTP và hành động nghiệp vụ.
- **Trạng thái dashboard xanh ≠ tất cả người dùng đều tốt.** Probe có thể chạy trong cùng data center, không đại diện cho chi nhánh/ISP/thiết bị của người dùng.
- **Không có log lỗi ≠ không có lỗi.** Gói tin có thể chưa đến thành phần ghi log; đồng hồ của các nguồn log cũng có thể lệch.
- **Một lần kiểm tra thành công ≠ sự cố đã kết thúc.** Lỗi gián đoạn hoặc cân bằng tải đến một backend hỏng có thể yêu cầu kiểm tra lặp lại và theo tỷ lệ.

Đối với môi trường có nhiều tenant, phân vùng dữ liệu hay chính sách truy cập khác nhau, thêm **tenant, role, phiên bản ứng dụng, HTTP method và endpoint** vào tiêu chí lấy mẫu. Với ứng dụng truy cập cả IPv4 và IPv6, kết quả trên hai họ địa chỉ cũng cần được phân biệt.

## 8. Cách ghi nhận và bàn giao khi đang xử lý

Một nhận định tốt cần phân tách **quan sát**, **suy luận** và **điều chưa xác minh**. Mẫu ngắn có thể dùng trong ticket:

~~~text
Sự cố: [Tên ứng dụng + thao tác bị lỗi]
Bắt đầu quan sát: [Ngày giờ và múi giờ]
Triệu chứng: [Thông báo lỗi/mã HTTP/thao tác thất bại]
Phạm vi tạm xác nhận: [Tài khoản/máy/VLAN/site/vùng/chức năng]
Điểm lỗi: [Số mẫu, nhóm đối tượng, mạng, thời điểm]
Điểm tốt đối chứng: [Số mẫu, nhóm đối tượng, mạng, thời điểm]
Bằng chứng kỹ thuật: [DNS/IP/TCP/TLS/HTTP, log, request ID đã làm sạch]
Giả thuyết ưu tiên: [Phát biểu có điều kiện]
Chưa kiểm tra: [Vùng/mạng/chức năng/tenant chưa có dữ liệu]
Bước tiếp theo và chủ sở hữu: [Phép thử cụ thể + đội thực hiện]
Cập nhật gần nhất: [Ngày giờ và múi giờ]
~~~

Nếu mức ảnh hưởng đến nghiệp vụ nghiêm trọng, vẫn phải ưu tiên thông báo và điều phối xử lý ngay cả khi số mẫu còn ít. **Độ nghiêm trọng** và **độ rộng phạm vi** là hai tiêu chí khác nhau: một máy vận hành giao dịch trọng yếu có thể tạo sự cố nghiêm trọng; ngược lại một lỗi hiển thị nhẹ trên diện rộng có thể chưa chặn nghiệp vụ.

Khi bàn giao, người nhận phải đọc được **cái gì thất bại, cái gì thành công trong điều kiện tương đương, dữ liệu đã lấy ở đâu và câu hỏi nào còn mở**. Nhờ vậy nhóm xử lý có thể kiểm chứng giả thuyết thay vì thử sửa DNS, reset router, tắt firewall hoặc đổi cấu hình theo phỏng đoán.

## 9. Bài tập tự kiểm tra

**Tình huống A.** Người dùng A đăng nhập thất bại trên laptop và điện thoại, ở Wi-Fi văn phòng và mạng di động; người dùng B đăng nhập thành công trên cùng các thiết bị và mạng. Bạn ưu tiên đội nào?  
**Gợi ý:** kiểm tra log IdP/SSO, quyền và chính sách của A; phạm vi tạm thời là danh tính A. Vẫn xác minh cùng hành động và không bỏ qua cấu hình/phiên gắn riêng với A.

**Tình huống B.** Cả A và B đều không truy cập được ứng dụng trên laptop M1 ở hai mạng; họ dùng được trên M2 ở cùng hai mạng. Bước tiếp theo?  
**Gợi ý:** thu IP/DNS, route, cấu hình VPN/proxy, chứng chỉ và log endpoint trên M1; chưa có căn cứ mở sự cố toàn công ty.

**Tình huống C.** 90% request thanh toán trả 503 từ ba ISP khác nhau trong hai khu vực; đăng nhập và đọc danh mục vẫn 200. Bạn ghi phạm vi thế nào?  
**Gợi ý:** sự cố diện rộng **ở chức năng thanh toán**, không viết “toàn bộ website sập”; đối chiếu request ID, API/backend thanh toán, load balancer và metric theo vùng.

**Tiêu chí hoàn thành bài học:** Với một sự cố mới, bạn tạo được ít nhất một cặp **lỗi/tốt** có điều kiện so sánh rõ ràng, đề xuất phép thử tách các chiều người dùng–máy–mạng–dịch vụ, xác định lớp kỹ thuật đang thất bại và viết được câu mô tả **phạm vi tạm xác nhận cùng giới hạn bằng chứng**.
