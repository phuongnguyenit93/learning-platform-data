# Phân tích thứ tự chọn địa chỉ và cơ chế Happy Eyeballs ở máy khách

## Mục tiêu học tập

Trong chương **IPv6 và dual-stack** của mô-đun **NETWORK_TROUBLESHOOTING**, một hostname thường có cả bản ghi **AAAA (IPv6)** và **A (IPv4)**. Người dùng có thể thấy website tải nhanh dù IPv6 đang lỗi, hoặc chỉ một số ứng dụng bị treo khi truy cập cùng hostname. Hai máy cùng mạng có thể dùng hai địa chỉ đích khác nhau; một client thậm chí có thể thử IPv6 trước rồi hoàn thành kết nối qua IPv4.

Để phân tích đúng, phải tách **DNS resolution**, **thứ tự địa chỉ sau xử lý chính sách**, **chọn địa chỉ nguồn/route**, **thứ tự khởi tạo các kết nối** và **ứng dụng chọn connection nào để dùng**. **Happy Eyeballs** là cơ chế giúp client có hỗ trợ tìm và thử các địa chỉ thuộc hai họ IP một cách có kiểm soát nhằm giảm độ trễ khi một đường kém; nó không sửa DNS, route, firewall hay TLS ở hạ tầng.

Bài học này thuộc module **NETWORK_TROUBLESHOOTING**: xác định triệu chứng và phạm vi, dùng log, công cụ đo và packet capture để khoanh vùng nguyên nhân qua DNS, IP, TCP, TLS và HTTP, **không thay đổi cấu hình theo phỏng đoán**.

Học xong, bạn có thể:

1. Phân biệt **DNS A/AAAA trả về**, **danh sách địa chỉ mà hệ điều hành/API cung cấp**, **địa chỉ đích được thử** và **địa chỉ thực sự kết nối thành công**.
2. Giải thích mục đích các quy tắc **RFC 6724** về chọn địa chỉ nguồn và sắp xếp địa chỉ đích cùng giới hạn của chính sách cụ thể trên từng hệ điều hành.
3. Mô tả cách Happy Eyeballs (đặc biệt cơ chế được mô tả trong **RFC 8305**) phối hợp kết quả DNS A/AAAA và các lần thử kết nối IPv6/IPv4.
4. Đọc timeline IPv6 SYN, IPv4 SYN, SYN-ACK và xác định “đường thắng” khi các attempt so le; không nhầm DNS query order với connection order.
5. Dùng công cụ đọc trên **Linux, Windows, macOS**, `curl -4/-6`, cURL timing, TCP capture và log ứng dụng để so sánh có kiểm soát.
6. Phân biệt IPv6 route/Neighbor Discovery, firewall, PMTU, DNS64/NAT64, proxy và TLS lỗi với hiện tượng fallback do client.
7. Viết kết luận có căn cứ, chỉ ra giới hạn khi hệ điều hành/browser/runtime có thuật toán hoặc cache riêng.

> **Nguyên tắc:** “AAAA có trước A” **không chứng minh** client sẽ dùng IPv6; “client gửi IPv6 SYN trước” **không chứng minh** IPv6 thắng; “web vẫn mở được” **không chứng minh** IPv6 khỏe nếu client đã fallback sang IPv4.

## 1. Một hostname có thể dẫn đến nhiều đường kết nối

Giả sử hostname `api.example.test` có dữ liệu DNS minh họa:

~~~text
api.example.test.  60 IN AAAA 2001:db8:20::10
api.example.test.  60 IN AAAA 2001:db8:20::11
api.example.test.  60 IN A    192.0.2.20
api.example.test.  60 IN A    192.0.2.21
~~~

Đây là **địa chỉ dành cho tài liệu**, không phải máy chủ để chạy probe. Một ứng dụng có thể:

- Nhận tất cả hoặc một phần địa chỉ từ DNS resolver/cache.
- Nhận danh sách đã **được sắp xếp theo chính sách chọn đích** do API/runtime áp dụng.
- Kiểm tra khả năng chọn **source IPv6/IPv4** và route tới các đích tương ứng.
- Thử kết nối tới `2001:db8:20::10`, rồi đến `192.0.2.20`, hoặc thử so le theo thuật toán Happy Eyeballs.
- Thắng với IPv4 ngay cả khi IPv6 SYN đã được gửi trước.
- Tiếp tục TLS/HTTP trên connection thắng hoặc thử các kết nối khác theo logic của thư viện.

### 1.1. Năm khái niệm cần ghi riêng

| Khái niệm | Ví dụ | Không tự chứng minh |
| --- | --- | --- |
| **DNS answers** | AAAA và A cùng hiện diện | Máy có usable IPv6 route |
| **Address order** | AAAA được API trả trước A | App dùng địa chỉ đầu tiên, không có Happy Eyeballs |
| **Connection attempt** | Client gửi SYN tới IPv6 | SYN-ACK sẽ tới và IPv6 thắng |
| **Connection selected** | TCP/443 kết nối tới `192.0.2.20` | Server IPv6 không tồn tại |
| **Request outcome** | HTTP 200 trên IPv4 | Cùng request qua IPv6 sẽ thành công |

**Thứ tự DNS response trên dây** không nhất thiết bằng **thứ tự địa chỉ trong API**, và không nhất thiết bằng **thứ tự SYN trên mạng**. Đây là điểm quan trọng nhất để tránh chẩn đoán nhầm.

### 1.2. Các mốc trong một phép truy cập thực tế

~~~text
T0   Ứng dụng cần truy cập https://api.example.test/health
T1   Resolver trả/đưa A và AAAA cho ứng dụng
T2   Client có danh sách và chọn địa chỉ thử đầu
T3   Bắt đầu một hoặc nhiều TCP connection attempts
T4   Một TCP connection hoàn tất và được chọn
T5   TLS handshake (SNI, certificate, ALPN) hoàn tất hoặc lỗi
T6   HTTP request gửi đi
T7   HTTP response nhận/hoàn tất
~~~

Một client Happy Eyeballs chủ yếu tác động vào **giai đoạn tìm và thử connection**. Nếu TLS certificate sai ở T5, không được tự kết luận thuật toán sẽ tiếp tục thử IPv4 và che lỗi TLS; hành vi này tùy thư viện và chính sách, còn Happy Eyeballs **không phải giải pháp xác thực TLS**.

## 2. Dual-stack không đồng nghĩa IPv6 luôn ưu tiên

Máy **dual-stack** có thể có IPv4 và IPv6. Nhưng khả năng thật sự kết nối tới một destination còn phụ thuộc:

- Interface có IPv6 **global unicast**, ULA hay chỉ có link-local?
- Default route IPv6 có hoạt động và trả gói đúng chiều không?
- Source address IPv6 nào sẽ được dùng và source đó có khả năng đi qua mạng đích không?
- DNS trả AAAA/A thế nào và máy dùng resolver nào?
- Client/browser/runtime có implement Happy Eyeballs không, delay và scheduling policy ra sao?
- Có VPN, policy routing, proxy, NAT64/DNS64, service mesh hay egress firewall không?
- Endpoint AAAA có listener/TLS/SNI/certificate giống endpoint A không?

### 2.1. Link-local IPv6 không phải đường ra Internet mặc định

Một host có thể có `fe80::` link-local trên interface, vẫn có IPv4 Internet, nhưng **không có IPv6 default route/global source**. Việc nhìn thấy IPv6 address trong `ip -6 addr` hay `ipconfig /all` **không đủ** để nói host có IPv6 Internet.

Link-local có **phạm vi giao diện**. Một lệnh tới `fe80::...` thường cần chỉ rõ scope/zone interface theo cú pháp OS. Không dùng link-local của một máy trong ví dụ làm đích Internet công cộng.

### 2.2. Global, ULA, temporary và deprecated addresses

| Loại IPv6 | Tình huống | Điều cần kiểm tra |
| --- | --- | --- |
| Global unicast | Truy cập Internet IPv6 theo route/policy | Source, gateway, firewall, return route |
| ULA `fc00::/7` | Mạng nội bộ riêng | Scope/policy; có route tới service không |
| Link-local `fe80::/10` | Neighbor Discovery, liên kết cục bộ | Zone/interface bắt buộc trong nhiều lệnh |
| Temporary/privacy source | Client chọn source IPv6 thay đổi theo thời gian | Log source, địa chỉ đã chọn tại thời điểm lỗi |
| Deprecated source | Địa chỉ còn tồn tại nhưng không ưu tiên mở kết nối mới | Preferred lifetime, source selection, RA |
| Tentative/DAD | Địa chỉ chưa hoàn tất Duplicate Address Detection | Chưa thể dùng như source bình thường |

Nếu cùng đích AAAA nhưng một client dùng source tạm thời còn client khác dùng source ổn định, firewall/ACL nguồn hoặc routing có thể ảnh hưởng khác nhau. Luôn ghi **source IP thật** của connection, không chỉ danh sách IPv6 có trên host.

## 3. DNS A và AAAA: kết quả, cache và thời điểm

Bản ghi **A** chứa IPv4; **AAAA** chứa IPv6. Resolver có thể truy vấn cả hai, truy vấn song song hoặc tuần tự, dùng cache, chia sẻ kết quả theo ứng dụng/OS, hoặc nhận phản hồi qua DoH/DoT thay vì UDP/53 thông thường.

### 3.1. Những trạng thái DNS phải phân biệt

| Quan sát | Ý nghĩa khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| A và AAAA đều có | Hostname có hai họ địa chỉ | Route/source, thứ tự selection, attempt timeline |
| A có nhưng AAAA không có | Đích được công bố qua IPv4 hoặc resolver lọc AAAA | DNS response RCODE, resolver policy |
| AAAA có nhưng A không có | Đích IPv6-only hoặc DNS64/policy khác | Khả năng IPv6, NAT64, thiết kế endpoint |
| AAAA query timeout nhưng A thành công | Đường DNS/query path hoặc resolver ứng xử khác theo type | DNS timing, retry/cache, client wait policy |
| AAAA trả NODATA | Tên hợp lệ nhưng không có record type đó | Không đồng nghĩa NXDOMAIN toàn tên |
| NXDOMAIN | Resolver nói tên không tồn tại theo dữ liệu/policy hiện tại | DNS caching/search domain/split horizon |
| SERVFAIL | Resolver không thể trả lời thành công | DNSSEC/upstream/resolver logs |
| AAAA trỏ tới IPv6 backend hỏng | DNS có record nhưng service không reachable | IPv6 SYN/TLS/backend ở IP cụ thể |

Không gộp **NXDOMAIN**, **NODATA**, **SERVFAIL** và **timeout** thành “DNS không trả AAAA”. Hệ quả với application resolver, caching và fallback có thể khác.

### 3.2. Thứ tự hiển thị không nhất thiết là thứ tự dùng

Một lệnh DNS có thể in AAAA trước A do cách công cụ thực hiện query hoặc cách output được sắp. Một API như `getaddrinfo()` có thể trả danh sách đã áp dụng address selection/sorting. Browser có thể dùng **DNS cache và connection pool riêng**; proxy có thể phân giải tên **tại proxy**, không phải tại client.

**Lệnh `dig AAAA` không chứng minh browser đã sử dụng kết quả đó.** Để điều tra một request, phải ghi ứng dụng, resolver thực, địa chỉ được chọn và connection remote address.

### 3.3. DNS response timing và Happy Eyeballs

Một client có thể tránh đợi AAAA quá lâu trước khi làm việc với A, nhưng **cách query A/AAAA và trì hoãn attempts** do RFC/implementation quy định. Một số resolver trả cache AAAA rất nhanh và A chậm, hoặc ngược lại. Nếu đo DNS qua tool khác ứng dụng, đừng giả định thời điểm query trên ứng dụng trùng như vậy.

Để khoanh vùng “chậm vì DNS” hay “chậm vì IPv6 connect”, cần tách:

~~~text
DNS query sent  -> DNS answer received
Address list built / sorted
First TCP SYN   -> SYN-ACK / connect error / timeout
Second TCP SYN  -> SYN-ACK / connect error / timeout
TLS handshake   -> completed or error
HTTP response   -> completed or error
~~~

Nếu request mất 300 ms trước SYN đầu tiên, đó có thể là resolver/cache/scheduling; không mặc định IPv6 TCP timeout.

## 4. RFC 6724: chọn địa chỉ nguồn và sắp địa chỉ đích

**RFC 6724** mô tả các thuật toán mặc định cho **IPv6 Default Address Selection**, gồm **source address selection** và **destination address selection**. Nhiều hệ điều hành có chính sách/điều chỉnh riêng, và nhiều runtime còn bổ sung Happy Eyeballs trên danh sách đã có.

### 4.1. Chọn địa chỉ nguồn không phải bước vô nghĩa

Trước khi kết nối tới một địa chỉ IPv6, host thường cần xác định **source address** hợp lệ cho route/interface ấy. Nếu chỉ có link-local hoặc source có scope không phù hợp, việc thử địa chỉ AAAA có thể bị lỗi ngay ở local stack.

Ví dụ minh họa:

~~~text
Host:
  eth0: 192.0.2.40/24
  eth0: 2001:db8:10::40/64
  wg0 : 2001:db8:90::40/64
Routes:
  IPv4 default via 192.0.2.1
  IPv6 default via 2001:db8:10::1
  IPv6 2001:db8:50::/48 via wg0

Destination: 2001:db8:50::20
=> Source/interface có thể được chọn theo route/policy của wg0,
   không mặc định là 2001:db8:10::40 của eth0.
~~~

Đây chỉ là ví dụ logic; cách cụ thể còn do network configuration, source selection rules và policy routing. **Không cố định source bằng suy luận từ interface được liệt kê đầu tiên**.

### 4.2. Destination selection: thứ tự có nhiều điều kiện

Một số nguyên tắc cần hiểu ở mức vận hành:

- Tránh chọn địa chỉ đích không thể dùng vì **scope hoặc khả năng có source phù hợp**.
- Có thể ưu tiên địa chỉ đích có **scope/label/precedence** thích hợp theo policy table.
- Có thể ảnh hưởng bởi **source address** được chọn cho từng destination.
- Sự sắp xếp mặc định có thể đặt một IPv6 global destination trước IPv4-mapped representation, nhưng **không có quy tắc cố định “IPv6 đầu tiên trong mọi trường hợp”**.
- Chính sách IPv6 prefix có thể được **tùy chỉnh bởi OS/quản trị viên**; application API có thể dùng flags khác (ví dụ không trả địa chỉ nếu không có family interface phù hợp).

### 4.3. Precedence/label: không đọc như bảng priority chung cho mọi máy

RFC 6724 dùng một **policy table** có các prefix, precedence và label. Ví dụ mặc định theo RFC cho các prefix phổ biến:

| Prefix theo policy | Precedence mặc định minh họa | Vai trò |
| --- | ---: | --- |
| `::1/128` | 50 | Loopback |
| `::/0` | 40 | IPv6 chung |
| `::ffff:0:0/96` | 35 | IPv4-mapped representation |
| `2002::/16` | 30 | 6to4 (lịch sử) |
| `fc00::/7` | 3 | ULA |

**Bảng chỉ là một phần chính sách mặc định trong RFC, không phải output được xác minh trên mọi OS.** Các hệ thống hiện đại có thể tùy chỉnh, đặc biệt chính sách prefix hoặc cơ chế chuyển tiếp. Precedence không phải “chọn địa chỉ có số lớn nhất rồi kết thúc”; thuật toán còn dùng các quy tắc source/destination và scope/label.

### 4.4. Vì sao getaddrinfo khác dig?

- `dig` thường hiển thị câu trả lời DNS của query cụ thể và không phải bản mô phỏng RFC 6724.
- `getaddrinfo()` trên nhiều hệ thống chuẩn bị danh sách địa chỉ theo resolver/OS policies.
- **Browser/runtime** có thể có DNS engine, cache, sorting, network change detection và connection racing riêng.
- API flags như `AI_ADDRCONFIG` có thể ảnh hưởng danh sách family dựa trên cấu hình interface; **kết quả tùy thư viện/hệ điều hành**.

Không dùng một dòng `getent ahosts` rồi kết luận Chromium, cURL, Java và .NET có cùng danh sách/thứ tự. Phải kiểm tra application thực tế.

## 5. Happy Eyeballs giải quyết vấn đề gì?

**Happy Eyeballs** là tên gọi cho chiến lược client thử kết nối tới địa chỉ **IPv6 và IPv4** theo lịch so le/racing để người dùng không phải chờ một đường lỗi quá lâu khi đường còn lại hoạt động. Cơ chế đầu tiên được trình bày trong RFC 6555; **RFC 8305** mô tả Happy Eyeballs Version 2 với các cải tiến ở việc phân giải và xếp lịch.

### 5.1. Vì sao không “thử IPv6 tới timeout rồi mới IPv4”?

Nếu AAAA tồn tại nhưng IPv6 route/firewall có vấn đề dạng **silent drop**, một TCP connect có thể chờ nhiều lần SYN retransmission. Chờ đủ TCP connect timeout trước khi thử A có thể làm website mở rất chậm.

~~~text
Cách thử tuần tự đơn giản:
IPv6 SYN ------- retry ------- retry ----- timeout (nhiều giây)
IPv4 SYN ---------------------------------------- SYN-ACK OK
Tổng delay lớn dù IPv4 khỏe.

Happy Eyeballs (minh họa):
IPv6 SYN ----- đang chờ...
       một khoảng trễ có chủ đích
IPv4 SYN ----- SYN-ACK OK
=> chọn connection IPv4; không cần đợi IPv6 timeout dài.
~~~

### 5.2. Thành công là kết nối, không phải “IPv6 phải thắng”

Mục tiêu là **độ trễ truy cập tốt và khả năng kết nối**, không ép giao thức IPv6 thắng. Nếu IPv6 hoạt động và phản hồi nhanh, client có thể chọn IPv6. Nếu IPv6 bị blackhole và IPv4 nhanh, client có thể chọn IPv4. Cần đánh giá cả **user experience** lẫn **sức khỏe IPv6 riêng**, vì Happy Eyeballs có thể che lỗi hạ tầng khỏi người dùng.

### 5.3. Không phải mọi ứng dụng dùng cùng thuật toán

- Browser có thể có connection pool/HTTP2/HTTP3 và logic race riêng.
- cURL/libcurl có Happy Eyeballs cho các trường hợp/transport thích hợp; độ trễ/config chịu ảnh hưởng phiên bản/build.
- Một ứng dụng socket tự viết có thể chỉ gọi `connect()` tới địa chỉ đầu của `getaddrinfo()` và đợi timeout.
- Một số runtime hỗ trợ IPv4/IPv6 racing trong connector riêng; số lượng attempts/độ trễ có thể khác.
- DNS-over-HTTPS, proxy hoặc caching khiến việc quan sát DNS ở mạng client khác hành vi nội bộ ứng dụng.

**Không kết luận “Windows/Linux hỗ trợ IPv6 nên ứng dụng chắc chắn có Happy Eyeballs”.** Đây là hành vi của **client/application/network library** trong bối cảnh cụ thể, không chỉ là một bit của OS.

## 6. Happy Eyeballs Version 2: quy trình mô hình hóa

RFC 8305 mô tả các ý tưởng về **phân giải A/AAAA không để một family chặn family kia**, xử lý danh sách địa chỉ và các connection attempts được bắt đầu theo khoảng trễ phù hợp. Chi tiết phụ thuộc implementation, hệ điều hành và phiên bản.

### 6.1. Sơ đồ quyết định mức khái niệm

~~~text
Ứng dụng cần https://api.example.test
                  |
                  v
           Query DNS AAAA và A
           (có thể cùng/khác thời điểm)
                  |
                  v
    Xây dựng danh sách địa chỉ ứng viên
       + policy destination/source
       + khả năng sử dụng từng family
                  |
                  v
     Bắt đầu attempt ưu tiên đầu tiên
                  |
                  +---- TCP connect thành công -> giữ connection phù hợp
                  |
                  +---- Chưa thành công sau delay thích hợp
                  |       -> bắt đầu attempt địa chỉ tiếp theo
                  |
                  +---- Các attempts khác có thể tiếp tục trong chốc lát
                  |
                  v
        Chọn một connection thành công
                  |
                  v
          TLS / HTTP / gRPC riêng
~~~

**“Racing” không nhất thiết bắt đầu hai SYN đồng thời**. Thông thường có **delay có chủ đích** trước attempt tiếp theo để tránh nhân đôi connection khi đường ưu tiên đang hoạt động bình thường.

### 6.2. Các delay thường được nhắc tới

RFC 8305 đưa ra các giá trị khuyến nghị cho triển khai (chẳng hạn **Connection Attempt Delay** khoảng **250 ms** mặc định trong mô tả và **Resolution Delay** ngắn khoảng **50 ms** ở tình huống áp dụng). **Đây không phải một hằng số thời gian bắt buộc cho mọi client.**

Một triển khai có thể:

- Dùng delay nhỏ hơn hoặc lớn hơn theo lịch sử RTT/connect performance.
- Thử một số địa chỉ đầu tiên trước địa chỉ family khác theo sắp xếp.
- Ưu tiên family vừa thành công trong một số khoảng thời gian theo chính sách.
- Có DNS cache/pool và không cần connect mới cho mỗi HTTP request.
- Giới hạn số attempts đồng thời để tránh tải thừa.

**Không đọc một khoảng chờ 250 ms trong capture rồi kết luận chắc chắn đó là RFC 8305.** Phải có bằng chứng client đã thử địa chỉ nào, kết quả ra sao và phiên bản implementation.

### 6.3. Timeline giả định khi IPv6 bị silent drop

~~~text
Mốc (minh họa)        Client                         Hạ tầng
T+0 ms               Resolver có A và AAAA
T+10 ms              SYN -> 2001:db8:20::10:443   (không có SYN-ACK)
T+260 ms             SYN -> 192.0.2.20:443        <- SYN-ACK lúc 290ms
T+300 ms             Chọn connection IPv4
T+310..430 ms        TLS handshake IPv4
T+450 ms             Gửi HTTP request
T+500 ms             Nhận HTTP 200

IPv6 SYN có thể retransmit hoặc bị hủy tùy implementation;
không nên giả định mọi attempt đều tạo TCP ESTABLISHED.
~~~

Từ trace này có thể nói **client đã thử IPv6 trước và hoàn tất TCP qua IPv4**, trong thời gian khoảng 290 ms. Không thể chỉ từ nó nói nguyên nhân IPv6 blackhole là firewall; còn route, host/listener, return path, packet loss và capture thiếu.

### 6.4. Timeline IPv6 thắng

~~~text
T+0 ms    Đã có AAAA 2001:db8:20::10 và A 192.0.2.20
T+10 ms   Client gửi IPv6 SYN
T+35 ms   IPv6 SYN-ACK tới, TCP connected
T+40 ms   Client chọn IPv6; có thể không cần mở IPv4 attempt
T+...     TLS/HTTP dùng IPv6 connection
~~~

Kết quả này không có nghĩa A record vô ích; IPv4 vẫn là lựa chọn khi route/policy/tình huống thay đổi. Cũng không chứng minh **mọi destination AAAA** đều khỏe, nếu hostname có nhiều IPv6 addresses.

## 7. Điều gì là “thứ tự chọn địa chỉ” và điều gì là “thứ tự thử kết nối”?

Hãy tách ba chuỗi khác nhau khi đọc trace:

~~~text
Chuỗi DNS answers:
  AAAA 2001:db8:20::10, AAAA 2001:db8:20::11,
  A 192.0.2.20, A 192.0.2.21

Chuỗi ứng viên client/API (ví dụ):
  2001:db8:20::10, 192.0.2.20,
  2001:db8:20::11, 192.0.2.21

Chuỗi attempts trên wire (ví dụ):
  T10 IPv6 SYN -> 2001:db8:20::10
  T260 IPv4 SYN -> 192.0.2.20
  T510 IPv6 SYN -> 2001:db8:20::11
  T540 IPv4 SYN-ACK <- 192.0.2.20  (được chọn)
~~~

Chuỗi thứ hai không có nghĩa là output thô của DNS; chuỗi thứ ba không nhất thiết là mọi địa chỉ trong danh sách vì client có thể dừng thử khi có connection thành công.

### 7.1. Multiple A/AAAA: chọn backend nào cũng quan trọng

Nếu hai AAAA khác nhau, một IPv6 address có thể khỏe và một address khác lỗi. Trong khi đó A address có thể trỏ tới một CDN edge khác.

**Không kết luận “IPv6 của cả hostname hỏng”** từ một lần kết nối thất bại tới `2001:db8:20::10` nếu `2001:db8:20::11` vẫn hoạt động. Ghi exact remote IP từ client log/cURL, không chỉ hostname.

### 7.2. Đường đi có thể khác theo nguồn truy cập

Cùng hostname:

- Client văn phòng: AAAA qua IPv6 ISP A.
- Client tại nhà: AAAA qua IPv6 ISP B.
- Client VPN: IPv4 qua VPN, IPv6 qua LAN hoặc ngược lại tùy route/policy.
- Client mobile: IPv6-only với DNS64/NAT64.
- Client behind HTTP proxy: TCP connection tới **proxy**, còn proxy tự phân giải và chọn upstream family.

Vì vậy, kết quả “máy tôi không lỗi” chỉ có giá trị khi đường nguồn/địa chỉ/proxy tương đương với máy người dùng đang lỗi.

## 8. Linux: quan sát DNS, source và route theo từng family

Các lệnh là **read-only** và dùng IP/hostname minh họa. Không đổi `gai.conf`, sysctl, route, DNS hay IPv6 privacy setting để “test” trong giai đoạn đầu.

### 8.1. Mốc thời gian, addresses, routes

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Địa chỉ trên interface hiện tại; chú ý global/link-local/temporary/deprecated.
ip -br addr
ip -6 addr show

# Routing IPv6 và IPv4.
ip -6 route show
ip -4 route show

# Kiểm tra kernel chọn route/source nào tới địa chỉ cụ thể.
ip -6 route get 2001:db8:20::10
ip -4 route get 192.0.2.20

# Rule-based routing khi có nhiều bảng/VRF.
ip -6 rule show
ip -4 rule show
~~~

**Giới hạn:** lệnh `ip route get` dùng namespace/policy context của shell. Ứng dụng chạy trong container, VPN namespace hoặc dùng source bind có thể đi đường khác. Với IPv6, route output có thể nêu `src` cụ thể; nếu app tự bind source thì phải ghi source thực trên socket.

### 8.2. DNS A/AAAA và resolver

~~~bash
# Nếu dig được cài; chỉ query đọc, giới hạn retries.
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA

# Kiểm tra kết quả theo libc (nếu hệ thống có getent).
getent ahosts api.example.test

# Nếu systemd-resolved có sẵn.
resolvectl query api.example.test
~~~

**Cảnh báo rất quan trọng:** `getent ahosts` tùy `getaddrinfo()`/flags và cấu hình interface; trên một số hệ thống không hiển thị AAAA như bạn dự đoán, dù DNS AAAA tồn tại. `dig` có thể dùng resolver/config khác so với ứng dụng có DoH, container DNS hoặc cache riêng. Không kết luận browser không có AAAA từ kết quả duy nhất của một công cụ.

Ghi DNS server được dùng, TTL, response code, CNAME chain và IP trả về. Nếu cùng tên trả dữ liệu khác nhau theo DNS split-horizon/geolocation, phải ghi nơi/giờ truy vấn.

### 8.3. Khả năng kết nối IPv4/IPv6 không đồng nghĩa DNS

~~~bash
# Chỉ khi endpoint được phép đáp lại Echo; số gói giới hạn.
ping -4 -c 2 -W 2 192.0.2.20
ping -6 -c 2 -W 2 2001:db8:20::10

# Neighbor Discovery trên local segment (không sửa).
ip -6 neigh show

# Trạng thái TCP sockets trên máy hiện tại.
ss -tan
~~~

Ping có thể bị chặn/rate-limit, nên **ping timeout không chứng minh TCP connect fail**. Neighbor Discovery lỗi trên một link có thể ngăn IPv6 next-hop reachable, nhưng một bảng neighbor rỗng/STALE đơn lẻ không chứng minh đường IPv6 hỏng. Cần so TCP SYN/SYN-ACK và route.

## 9. Windows: DNS, IPv6 prefix policy và route

PowerShell dùng các lệnh **quan sát**, không chỉnh registry/netsh prefix policies hoặc tắt IPv6.

### 9.1. Đọc DNS và interface

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Xem riêng A và AAAA, gồm loại response khi có.
Resolve-DnsName -Name "api.example.test" -Type A
Resolve-DnsName -Name "api.example.test" -Type AAAA

# Interface IPv4/IPv6 và metrics.
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, ConnectionState, InterfaceMetric, NlMtu

# IPv6 addresses: kiểm tra PrefixOrigin, SuffixOrigin, AddressState.
Get-NetIPAddress -AddressFamily IPv6 |
  Select-Object InterfaceAlias, IPAddress, AddressState, PrefixOrigin, SuffixOrigin

# Routes ở hai family (có thể nhiều dòng).
Get-NetRoute -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
~~~

Windows `Resolve-DnsName` cho kết quả DNS theo điều kiện hiện tại, nhưng browser/app có cache hoặc resolver khác; không coi nó là bằng chứng browser đã kết nối địa chỉ được in.

### 9.2. Prefix policy là cấu hình chọn đích, không phải proof về connection

~~~powershell
# CHỈ ĐỌC bảng IPv6 prefix policy trên Windows.
netsh interface ipv6 show prefixpolicies

# Kiểm tra TCP connect cho hostname hoặc IP, không chứng minh TLS.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed

# Một địa chỉ IPv6 literal chỉ để minh họa:
Test-NetConnection -ComputerName "2001:db8:20::10" -Port 443 -InformationLevel Detailed
~~~

Bảng prefix policy có thể ảnh hưởng thứ tự sắp địa chỉ theo chính sách của Windows, **không phải lịch sử SYN** của một ứng dụng. `Test-NetConnection` có hành vi lựa chọn địa chỉ riêng; kết quả không thay thế log/browser trace. Nếu một app chạy qua system proxy, nó có thể không tạo trực tiếp TCP connection tới IP được DNS resolve trên máy.

**Không chạy** `netsh interface ipv6 set prefixpolicy`, tắt IPv6 adapter hoặc thay interface metric chỉ để kiểm tra giả thuyết; điều đó thay đường đi của mọi ứng dụng khác.

## 10. macOS: kiểm tra resolver, routes và interface

Trong macOS, có thể thấy nhiều resolver (VPN, split DNS, scoped resolver). Các lệnh dưới đây chỉ để **đọc**:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Resolver configuration, bao gồm scoped/supplemental nếu có.
scutil --dns

# Xem IPv6 trên interface được dùng thật (ví dụ en0).
ifconfig en0

# DNS query riêng cho A và AAAA nếu có dig.
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA

# Tra route IPv6/IPv4 cho IP minh họa.
route -n get -inet6 2001:db8:20::10
route -n get 192.0.2.20
~~~

**Giới hạn:** `scutil --dns` có thể có nhiều resolver theo domain/interface; `dig` không luôn dùng cùng **scoped resolver** như một ứng dụng qua system APIs. Mac có thể đi qua `utun` khi VPN đang bật, không phải `en0`. Cần đọc route thực và source IP ở kết nối ứng dụng.

Không tự flush DNS cache hoặc đổi service order trên máy người dùng để “kiểm tra thứ tự” khi chưa lưu baseline; thay đổi có thể làm hiện tượng biến mất nhưng không chứng minh root cause.

## 11. cURL: phép thử chủ động nhỏ với IPv4, IPv6 và chế độ bình thường

cURL rất hữu ích để **giữ URL, SNI và HTTP Host** giống nhau trong khi thay family được phép. Nhưng việc `curl -4` thành công, `curl -6` thất bại chỉ chứng minh **phép thử từ host/cURL hiện tại**; chưa chắc một browser sử dụng cùng proxy, TLS backend, DNS hoặc Happy Eyeballs policy.

### 11.1. Đọc phiên bản/build

~~~bash
curl --version

# Thử bình thường: cho cURL sử dụng family theo resolver/policy.
curl --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'family=auto remote_ip=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

Ghi `remote_ip` của connection được dùng. Nếu IP là IPv4, **không tự suy** cURL đã thử IPv6 trước; cần thêm verbose/trace/capture. Một request có thể sử dụng connection reuse, DNS cache hoặc proxy, không tạo SYN mới.

### 11.2. So IPv4 và IPv6 riêng, giữ nguyên hostname

~~~bash
# IPv4-only ở connection path tương ứng.
curl -4 --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'family=v4 remote_ip=%{remote_ip} http=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.example.test/health'

# IPv6-only ở connection path tương ứng.
curl -6 --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'family=v6 remote_ip=%{remote_ip} http=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

**Không sử dụng `http_code=000` như HTTP status**; cURL ghi 000 nếu chưa nhận HTTP response status. Tách `curl exit code`, error text và các mốc timing. Các trường `time_namelookup`, `time_connect`, `time_appconnect`, `time_total` là **thời điểm cộng dồn tính từ lúc bắt đầu phép đo**, không cộng chúng lại để lấy tổng.

Nếu `curl -6` báo `Network is unreachable` ngay, đây khác với SYN IPv6 được gửi rồi silent timeout. Cần đọc route/source, VPN và packet trace. Nếu TCP IPv6 connected nhưng TLS verify fail, lỗi nằm **sau lựa chọn địa chỉ**, không phải bằng chứng Happy Eyeballs chọn sai.

### 11.3. Kiểm tra đúng một backend IP với --resolve

Khi hostname có nhiều A/AAAA, cách hữu ích là giữ URL hostname nhưng chỉ định IP ở phép thử cURL:

~~~bash
# IPv4 backend cụ thể; hostname/SNI vẫn là api.example.test.
curl --resolve api.example.test:443:192.0.2.20 \
  --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'

# IPv6 backend cụ thể; dùng IPv6 literal trong brackets.
curl --resolve 'api.example.test:443:[2001:db8:20::10]' \
  --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

**Cảnh báo:** `--resolve` ghi đè IP trong cURL đối với hostname:port đã chỉ định, **không sửa DNS hệ thống**. Nó giúp giữ URL/SNI/`:authority` theo hostname khi kết nối trực tiếp. Nếu có HTTP(S) proxy, gateway hoặc chính sách DNS tại proxy, ý nghĩa đường đi có thể khác; cần biết proxy environment/config thật.

**Không dùng `--insecure`** để bỏ qua certificate verification nhằm “chứng minh IPv6”, vì như vậy thay điều kiện phép thử và có thể che lỗi TLS thực.

### 11.4. cURL -v giúp quan sát attempts nhưng có giới hạn

~~~bash
# Một request GET đọc an toàn, chỉ verbose trong thời gian ngắn.
curl -v --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  'https://api.example.test/health'
~~~

Một bản cURL có thể in các dòng liên quan tới thử địa chỉ như `Trying [IPv6]:443` rồi `Trying IPv4:443`, hoặc kết nối đã chọn. **Không có dòng không đồng nghĩa không có attempt** nếu phiên bản/build/proxy/logging khác. Verbose logs có thể chứa headers/cookies/tokens, nên hạn chế chia sẻ và ẩn metadata nhạy cảm.

Nếu cần chứng minh khoảng delay giữa các attempts, dùng timestamp trong cURL trace phù hợp phiên bản hoặc **packet capture SYN**. Không suy delay chính xác từ hai dòng verbose không có timestamp.

## 12. Packet capture: chứng minh family nào được thử và connection nào thắng

Khi DNS/route và cURL không giải thích được, capture **có giới hạn** ở chính máy khách hoặc điểm mạng thích hợp. Ghi interface, VPN, proxy, thời gian UTC và NAT/CLAT nếu có.

### 12.1. Tcpdump theo hai địa chỉ cụ thể

~~~bash
# Chỉ khi được phép. Thay IP/interface tài liệu bằng giá trị thật.
# Giới hạn 15 giây hoặc 180 packets; lấy headers/timing.
sudo timeout 15 tcpdump -ni eth0 -c 180 -s 128 -tttt \
  '((host 192.0.2.20 or host 2001:db8:20::10) and tcp port 443) or icmp6'
~~~

Từ pcap, hỏi:

- Có **IPv6 SYN** tới AAAA nào không, lúc mấy giờ?
- Có **IPv4 SYN** tới A nào không, lúc mấy giờ?
- Có SYN-ACK mỗi family, RTT tương ứng và TCP handshake completion không?
- Client có gửi RST/FIN tới attempt thua hay nó timeout tự nhiên?
- Connection nào tiếp tục **TLS application data/HTTP**?
- Có ICMPv6 **Destination Unreachable** hoặc **Packet Too Big** liên quan không?
- Nếu proxy được dùng, SYN thực tới **proxy IP** hay service IP?

**Không ngầm suy IPv6 thất bại chỉ vì pcap có IPv4 response**: IPv6 có thể chưa được thử do policy, chưa có DNS result, bị local error hoặc client chọn IPv4 trước.

### 12.2. Filter Wireshark để nhìn attempts

~~~text
dns.qry.type == 1
dns.qry.type == 28
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
ipv6.addr == 2001:db8:20::10
ip.addr == 192.0.2.20
icmpv6
tcp.analysis.retransmission
~~~

- DNS type **1** là A; type **28** là AAAA.
- SYN không ACK hỗ trợ tìm connect attempts; SYN+ACK hỗ trợ tìm reply.
- Lọc theo IPv6/IPv4 **đúng remote IP**, không chỉ hostname trong DNS.
- Retransmission analysis là heuristic của Wireshark; cần xét captures, RTT, offload và thứ tự gói.

**Nếu DNS chạy qua DoH/DoT hoặc đã ở cache**, pcap mạng có thể không chứa A/AAAA queries bình thường. Đừng coi việc không thấy DNS packet là bằng chứng ứng dụng không resolve hostname.

### 12.3. Một capture một phía có thể đánh lừa

Client capture thấy IPv6 SYN gửi ra nhưng không thấy SYN-ACK. Có thể:

- SYN bị drop ở outbound firewall, VPN/ISP/router.
- Server không có listener IPv6 hoặc backend bị lỗi.
- SYN-ACK được gửi nhưng đi đường về khác/mất.
- Route/Neighbor Discovery không tiến triển.
- Capture thiếu gói do filter/offload/SPAN drops.
- Server có policy source IP, rate limit, anti-DDoS theo family.

Để phân biệt, cần server/edge logs/capture hoặc firewall counters theo thời gian, chứ không lập tức xóa AAAA record hay tắt IPv6.

## 13. Phân biệt lỗi DNS, IPv6 local, TCP connect, TLS và HTTP

Một Happy Eyeballs trace giúp tách nhiều loại lỗi:

| Quan sát | Giai đoạn | Hướng điều tra |
| --- | --- | --- |
| AAAA query SERVFAIL/timeout, A thành công | DNS | Resolver, DNSSEC, split DNS, query timeout |
| AAAA có, nhưng `connect` báo no route/ENETUNREACH ngay | Local IP/routing | IPv6 source, default route, VPN, namespace |
| IPv6 SYN lặp không SYN-ACK | TCP/network | ACL, route, endpoint listener, return path |
| IPv6 SYN-ACK nhanh; TLS verify fails | TLS | SNI, certificate chain/SAN, trust store, mTLS |
| IPv6 TCP/TLS OK, HTTP 503 | HTTP/application | LB/upstream health, policy, backend |
| IPv4 được chọn sau IPv6 chậm | Connection scheduling | Client Happy Eyeballs và nguyên nhân IPv6 chậm riêng |
| HTTP request nhanh trong browser nhưng `curl -6` fail | Dual-stack masked failure | Browser có thể fallback; kiểm tra exact backend/proxy/OS |
| IPv4 và IPv6 đều TCP connected, response body chậm | Transport/application | PMTU, TCP loss, proxy, HTTP/2 flow control |

### 13.1. Happy Eyeballs không bảo đảm retry sau TLS failure

Nếu hai candidates đều có TCP listeners, ứng dụng có thể chọn kết nối đầu tiên hoàn tất TCP. Sau đó TLS certificate lỗi. Không nên mặc định client tiếp tục thử mọi địa chỉ khác rồi “tự chữa” chứng chỉ. Hành vi retry ở TLS/HTTP phụ thuộc ứng dụng, library và chính sách. **Một IPv6 listener với cert sai có thể gây lỗi ngay cả khi IPv4 backend đúng**, dù Happy Eyeballs vẫn hoạt động ở cấp TCP.

### 13.2. Happy Eyeballs không đồng nghĩa load balancing tối ưu

Một client thường chọn kết nối phù hợp để hoàn thành nhanh, **không tự đánh giá** backend nào có CPU thấp, ít lỗi HTTP 500 hay gRPC đáp ứng tốt nhất. DNS load balancing/CDN health checks/app retries là lớp khác.

Nếu AAAA trỏ tới backend HTTP lỗi nhưng TCP accept cực nhanh, Happy Eyeballs có thể chọn IPv6 và ứng dụng nhận HTTP 503. Điều cần khắc phục là **endpoint IPv6/backend health**, không chỉ connection scheduling delay.

### 13.3. Happy Eyeballs cũng không đảm bảo bảo mật giống nhau

Khi so IPv4/IPv6, giữ nguyên **URL hostname, SNI, certificate verification, Authorization, HTTP method và proxy policy**. Nếu dùng IP literal làm URL, TLS hostname verification có thể khác; kết quả không còn so tương đương.

Không giải quyết “IPv6 TLS certificate fail” bằng cách bỏ kiểm tra chứng chỉ hoặc ép HTTP cleartext trên production. Đó là thay đổi an toàn bảo mật, không phải sửa address selection.

## 14. DNS64/NAT64, 464XLAT và mạng IPv6-only: đừng gọi mọi kết nối IPv4 là dual-stack

Trong mạng **IPv6-only**, client có thể truy cập service IPv4-only qua **DNS64/NAT64** hoặc cơ chế dịch địa chỉ như **464XLAT** tùy nền tảng. Tình huống này cần phân tích riêng với một host có cả IPv4 route thật và IPv6 route thật.

### 14.1. DNS64 có thể tạo AAAA tổng hợp

~~~text
Service chỉ có A:
  v4only.example.test -> 192.0.2.20

Resolver DNS64 trong mạng NAT64 (minh họa dùng Pref64::/96):
  trả AAAA tổng hợp từ prefix NAT64 + IPv4

Client IPv6-only:
  gửi IPv6 packet đến AAAA tổng hợp
NAT64 gateway:
  chuyển tiếp sang IPv4 server theo policy
~~~

Prefix NAT64 thực tế **không nhất thiết là một giá trị cố định**; phải xem cấu hình/thuật toán phát hiện của mạng. Một AAAA tổng hợp có thể **không có bản ghi AAAA thật tại authoritative DNS**, nên so với public `dig AAAA` từ mạng khác dễ gây nhầm.

### 14.2. 464XLAT và ứng dụng chỉ biết IPv4

Một số thiết bị/mạng có CLAT ở phía client, cho phép ứng dụng IPv4-only đi qua IPv6-only access network tới NAT64/PLAT. Packet capture trên interface application và cellular/Wi-Fi underlay có thể thấy **hai họ địa chỉ khác nhau**.

**Không kết luận “Happy Eyeballs đã chọn IPv4 Internet”** chỉ vì ứng dụng gửi IPv4 qua CLAT; đường transport ngoài có thể vẫn là IPv6-only. Phải nhận diện CLAT/NAT64, source/destination tại từng hook và proxy.

### 14.3. NAT64 không thay thế kiểm tra dịch vụ hai family

Nếu một service thực publish cả A và AAAA, client có thể kết nối native IPv6 vào AAAA thay vì NAT64 tới A. Lỗi endpoint IPv6 thật và lỗi đường NAT64 là hai nhánh khác nhau. Đọc địa chỉ đích được thử và loại AAAA (thật hay tổng hợp) theo resolver cụ thể.

## 15. VPN, proxy, CDN và connection pooling có thể che dấu kết quả

### 15.1. VPN split tunnel và family asymmetry

Một VPN có thể:

- Route IPv4 qua VPN nhưng IPv6 đi trực tiếp Wi-Fi/LAN.
- Route IPv6 qua tunnel nhưng DNS resolver vẫn ngoài VPN.
- Chỉ advertise IPv4 routes; IPv6 global source vẫn hiện hữu nhưng bị firewall/VPN policy chặn.
- Thay DNS suffix/split-horizon và trả A/AAAA khác bên ngoài.
- Có tunnel MTU/PMTU khác khiến IPv6 TCP connect thành công nhưng data lớn lỗi.

**Đừng kết luận “IPv6 do OS ưu tiên là nguyên nhân”** trước khi kiểm tra route, source và tunnel traffic. Happy Eyeballs chỉ có thể làm lộ/che bất đối xứng family chứ không quyết định routing policy của VPN.

### 15.2. HTTP proxy và CONNECT

Khi client cấu hình HTTP(S) proxy:

~~~text
Client browser -> Proxy P (TCP/TLS)
Proxy P -> api.example.test (resolve/connect)
~~~

Địa chỉ remote của TCP connection tại client có thể là **Proxy P**, không phải endpoint AAAA/A của site. Happy Eyeballs hoặc DNS của **upstream connection** có thể do proxy điều khiển. Một phép `curl -4/-6` với proxy environment chưa được kiểm soát không tự buộc **proxy→origin** dùng family nào.

Trước khi so sánh, ghi `HTTPS_PROXY`/`HTTP_PROXY`/`NO_PROXY` nếu phù hợp và bảo vệ credentials; xem policy ứng dụng/system proxy. Không tự bỏ qua proxy doanh nghiệp trong thử nghiệm nếu policy không cho phép.

### 15.3. HTTP/2 pool và connection coalescing

Browser có thể tái sử dụng HTTP/2 connection hiện có cho nhiều requests, thậm chí có quy tắc connection coalescing khi origin/certificate/policy cho phép. Một request mở nhanh **không nhất thiết có DNS query hay SYN mới**. Nếu muốn phân tích Happy Eyeballs, phải quan sát một **connection establishment thật**, tránh lấy timeline của request đã reuse socket để suy fallback delay.

Không nên flush mọi browser cache/cookies hoặc làm gián đoạn phiên người dùng chỉ để tạo SYN; ưu tiên client debug/netlog được phê duyệt, một phiên lab riêng hoặc phép thử cURL độc lập.

### 15.4. QUIC/HTTP/3 dùng UDP, không áp máy móc TCP SYN timeline

Happy Eyeballs trong mô hình RFC 8305 được mô tả rõ cho connection attempts, đặc biệt TCP; **QUIC/HTTP/3 qua UDP** có cơ chế probe/connection establishment, address family selection và protocol racing do client/library triển khai. Không có TCP SYN trong QUIC/UDP.

Nếu browser ưu tiên HTTP/3 ở một endpoint, so sánh với cURL chỉ dùng HTTP/2/TCP có thể trả kết quả khác do **UDP/443 bị chặn, QUIC path/PMTU, 0-RTT/caching hoặc protocol negotiation**, không đơn giản do IPv6 selection.

## 16. Ma trận phép thử ít tác động để tách lỗi

| Phép thử | Kiểm tra | Không chứng minh |
| --- | --- | --- |
| `dig A`, `dig AAAA` | DNS answers của resolver/cách query đang dùng | Browser đã kết nối một IP cụ thể |
| `ip -6 route get IPv6` | Local route/source được chọn trong context | TCP IPv6 tới endpoint hoạt động |
| `ping -6 -c 2` | ICMPv6 Echo ở kích thước nhỏ | HTTP/TLS hoặc TCP listener sống |
| `curl -4 URL` | cURL ép IPv4 trong path/phạm vi phù hợp | Mọi ứng dụng dùng IPv4 giống cURL |
| `curl -6 URL` | cURL ép IPv6 trong path/phạm vi phù hợp | AAAA nào khác trên hostname đều khỏe |
| `curl --resolve host:port:IP URL` | Một endpoint IP với URL hostname cố định | CDN/backends khác cùng family khỏe |
| cURL bình thường + `remote_ip` | Family/IP của connection cURL đã dùng | Đã có attempt tới family kia |
| Client SYN capture | Attempt thật tới IP:port, timing | Backend có nhận SYN hay nguyên nhân drop |
| Server SYN capture | Endpoint có nhận attempt đó không | Client nhận SYN-ACK đúng hạn |
| HTTP/TLS logs | Kết quả sau khi TCP connected | Happy Eyeballs selection logic trực tiếp |

### 16.1. Trình tự đề xuất cho một incident thực tế

1. **Ghi triệu chứng gốc:** tên ứng dụng, lỗi nguyên văn, timestamp UTC, latency/timeout, phạm vi ảnh hưởng và loại mạng.
2. **Ghi endpoint thật:** hostname, A/AAAA trả về từ resolver đang dùng, TTL/cache, source/remote IP của request.
3. **Kiểm tra local readiness:** IPv4/IPv6 addresses, default/specific route, source selection, VPN/proxy.
4. **So kết nối qua từng family:** `curl -4/-6` với cùng URL/credentials nếu được phép; không bỏ TLS verification.
5. **Quan sát actual attempts:** client log hoặc SYN capture có giới hạn để biết IPv6/IPv4 được thử khi nào.
6. **Tách thời gian DNS/connect/TLS/HTTP:** không gán TTFB hay TLS handshake lỗi cho Happy Eyeballs nếu connect đã xong.
7. **Đối chiếu endpoint và đường trả:** route/ACL/server listener ở IPv6/IPv4 cụ thể, chưa mặc định “AAAA sai”.
8. **Chỉ sau khi có bằng chứng mới đề xuất thay đổi**, có canary/rollback và kiểm tra tác động từ cả hai family.

## 17. Mười tình huống thực hành

### Tình huống A — AAAA tồn tại, IPv6 SYN timeout, IPv4 hoàn tất nhanh

**Dữ kiện minh họa:**

~~~text
DNS AAAA: 2001:db8:20::10
DNS A:    192.0.2.20

T+10ms   IPv6 SYN to 2001:db8:20::10
T+260ms  IPv4 SYN to 192.0.2.20
T+290ms  IPv4 SYN-ACK
T+310ms  TLS begins on IPv4
T+450ms  HTTP 200 from IPv4
IPv6 SYN retransmitted; no SYN-ACK seen at client.
~~~

**Diễn giải:** phù hợp với client đã thử IPv6 trước nhưng chọn connection IPv4 sau khi IPv6 chưa hoàn tất. Đây là hiệu ứng Happy Eyeballs có thể **che IPv6 failure khỏi người dùng**. **Không đủ nói firewall đã drop IPv6**; cần server/edge logs, route, Neighbor Discovery, return path hoặc capture hai đầu.

### Tình huống B — API tuần tự chờ IPv6 rồi mới thử IPv4

Ứng dụng custom gọi `getaddrinfo()`, lấy AAAA đầu tiên, gọi `connect()` và chờ timeout 12 giây rồi mới thử địa chỉ A. Browser trên cùng máy mở website trong vài trăm ms.

**Giải thích:** có bằng chứng ứng dụng custom **không có connection racing hiệu quả** hoặc dùng logic tuần tự, còn browser có thể dùng Happy Eyeballs. Không kết luận IPv6 route của browser khỏe chỉ vì browser nhanh; muốn sửa ứng dụng cần dùng connector hỗ trợ racing/timeout hợp lý, vẫn đồng thời điều tra IPv6 path hỏng.

### Tình huống C — IPv6 TCP connected nhưng HTTPS certificate lỗi

cURL `-6` kết nối tới AAAA, TCP handshake thành công, TLS verify báo hostname mismatch. cURL `-4` kết nối TCP/TLS tới A thành công và HTTP 200.

**Giải thích:** đây là khác biệt **TLS/certificate hoặc vhost trên IPv6 endpoint**, không phải IPv6 TCP blackhole. Happy Eyeballs không có nghĩa sẽ luôn fallback sau khi TCP IPv6 thắng nhưng TLS fail. Kiểm tra SNI, SAN, certificate chain, endpoint config, CDN edge; không dùng `--insecure` làm sửa chữa.

### Tình huống D — AAAA có, nhưng host chỉ có IPv6 link-local

Linux host `ip -6 addr` có `fe80::...`, không có usable global IPv6 route, còn `ip -6 route get 2001:db8:20::10` báo unreachable. IPv4 default route hoạt động.

**Giải thích:** máy có IPv6 link-local **không đồng nghĩa** có IPv6 Internet. Client có thể loại AAAA/sớm báo no route hoặc thử IPv4 theo policy. Cần kiểm tra RA, default route, global address, interface/VPN settings theo quyền, không tự tắt IPv6.

### Tình huống E — DNS query AAAA chậm nhưng A có nhanh

Resolver A query trả sau 20 ms, AAAA query mất 2 giây do DNSSEC/upstream issue; một thư viện đợi cả hai rồi mới connect, thư viện khác ưu tiên xử lý A đúng lúc theo strategy riêng.

**Giải thích:** chậm có thể nằm ở **DNS resolution/wait policy**, không phải IPv6 TCP timeout. Quan sát DNS query/answer time, cache và thời điểm SYN đầu tiên; xem cấu hình resolver/source DNS trước khi sửa Happy Eyeballs connect delay.

### Tình huống F — Chỉ một AAAA backend lỗi

Hostname có AAAA `2001:db8:20::10` và `2001:db8:20::11`; IP đầu thất bại TCP, IP thứ hai và IPv4 A đều khỏe. Browser có lúc chọn IPv4, có lúc chọn IPv6 tùy cache/attempt order.

**Giải thích:** không có cơ sở kết luận toàn bộ IPv6 của service hỏng. Cần đo **từng AAAA**, logs/load balancer health và DNS rotation; điều tra endpoint ::10 riêng trước khi đổi policy global.

### Tình huống G — VPN làm IPv6 đi trực tiếp, IPv4 đi tunnel

Khi bật VPN, IPv4 tới service đi qua egress enterprise và thành công; IPv6 default route vẫn đi ISP local, bị firewall đích hạn chế theo source. Khi tắt VPN, triệu chứng thay đổi.

**Giải thích:** đây có thể là **family-dependent routing/source selection**. Happy Eyeballs có thể chọn IPv4 qua VPN vì IPv6 chậm, nhưng root cause cần xác minh VPN split-tunnel policies, source IP và return route. Không chỉnh prefix precedence để che egress bất đối xứng.

### Tình huống H — Browser nhanh nhưng cURL bình thường lại chậm

Browser reuse một HTTP/2 connection IPv4 có sẵn; cURL tạo connection mới, thử IPv6 SYN rồi sau đó IPv4. Người dùng nói “cả hai dùng cùng URL nên phải cùng kết quả”.

**Giải thích:** **connection reuse và client implementation** khiến hai phép thử khác nhau. So remote IP, socket reuse, DNS resolver/proxy và actual SYN attempts; không lấy browser page-load time làm phép đo Happy Eyeballs nếu không có connect mới.

### Tình huống I — IPv6-only mobile dùng DNS64/NAT64

Mobile network chỉ có IPv6; một server IPv4-only có A nhưng không có authoritative AAAA. Resolver DNS64 tạo synthesized AAAA; mobile kết nối IPv6 tới NAT64 và truy cập được server.

**Giải thích:** đây **không phải** dual-stack native IPv4-vs-IPv6 race; IPv4 server được truy cập qua NAT64. Kiểm tra DNS64 prefix, NAT64 gateway, CLAT nếu có và địa chỉ thật tại từng điểm. Không gán synthesized AAAA là DNS record bị xâm phạm.

### Tình huống J — IPv6 TCP nhanh, HTTP 503 trong khi IPv4 HTTP 200

IPv6 SYN-ACK về nhanh hơn IPv4; client dùng IPv6, TLS thành công nhưng backend IPv6 trả HTTP 503. IPv4 endpoint HTTP 200.

**Giải thích:** Happy Eyeballs đã chọn một TCP connection thành công; HTTP 503 là lỗi **sức khỏe ứng dụng/backend ở IPv6 endpoint**, không nhất thiết là lỗi scheduling. Cần điều tra IPv6 load balancer route/upstream/policy, không tăng Connection Attempt Delay theo phỏng đoán.

## 18. Những sai lầm suy luận thường gặp

### 18.1. “DNS trả AAAA trước, nên client chắc chắn dùng IPv6”

Không đúng. DNS answer order, API sorting, source policy và connection attempt scheduler là các bước khác nhau. Đọc remote IP và SYN timeline thực.

### 18.2. “Có IPv6 link-local là có IPv6 Internet”

Không đúng. Link-local dùng trong phạm vi liên kết, không chứng minh global IPv6 route/source. Đọc địa chỉ và `ip -6 route get` trên đúng network namespace.

### 18.3. “Client thử IPv4 nghĩa IPv6 hỏng”

Không chắc. Client có thể thử so le theo Happy Eyeballs bình thường, chọn IPv4 vì SYN-ACK nhanh hơn, hoặc policy/IPv6 routing không có family candidate. Cần kết quả IPv6 attempt và log.

### 18.4. “Browser mở nhanh chứng minh IPv6 không lỗi”

Không đúng. Browser có thể fallback sang IPv4, reuse connection hoặc dùng proxy. Phải đo riêng IPv6 path.

### 18.5. “Cứ đặt ưu tiên IPv4 cao hơn là giải quyết”

Thay prefix policy có thể che sự cố IPv6, làm thay đường app khác và giảm khả năng dùng IPv6. Trước hết điều tra AAAA endpoint, route, firewall, PMTU, DNS resolver và client-specific behavior.

### 18.6. “Happy Eyeballs tự sửa TLS certificate lỗi”

Không đúng. Nó chủ yếu là cơ chế kết nối. Nếu TCP IPv6 connected nhưng TLS certificate sai, hành vi retry/fallback sau lỗi TLS là logic ứng dụng riêng; không được mặc định xảy ra.

### 18.7. “cURL -6 timeout chứng minh DNS AAAA sai”

Không chắc. AAAA có thể hoàn toàn đúng, nhưng source route, firewall, upstream listener, PMTU hoặc proxy path làm connect lỗi. Ghép DNS answer với route và SYN/ACK.

### 18.8. “Cứ thấy hai SYN là client đã tạo hai sessions sử dụng”

Không đúng. Happy Eyeballs có thể có attempts chồng lấn, trong đó chỉ một được chọn. Attempt thua có thể chưa hoàn tất TCP; không đồng nhất TCP SYN với application session.

### 18.9. “Sử dụng Wireshark không thấy DNS AAAA nên không có AAAA”

Không đúng nếu DNS đã cache hoặc app dùng DoH/DoT. Cần resolver/app logs; filter/capture scope cũng có thể sai.

### 18.10. “Hai máy cùng Wi-Fi phải có cùng address selection”

Không chắc. OS prefix policy, VPN, IPv6 source/privacy state, resolver, cache, proxy, application build và route có thể khác.

### 18.11. “IPv6 ping pass nghĩa HTTPS IPv6 khỏe”

Không đúng. ICMP Echo không kiểm tra TCP port, TLS certificate, SNI hoặc backend HTTP. Mặt khác, ICMP Echo có thể bị chặn dù TCP/443 hoạt động.

### 18.12. “RFC 8305 bắt buộc mọi client dùng delay 250 ms”

Không đúng. Đây là giá trị khuyến nghị/thiết kế, không phải hằng số chung. Implementation có thể điều chỉnh, và connection pooling làm không phát sinh attempt mới.

## 19. Mẫu nhật ký điều tra chọn địa chỉ và Happy Eyeballs

~~~text
Incident ID / người điều tra:
Thời gian UTC và cửa sổ lỗi; timezone của logs:
User/client OS/version, app/browser/runtime và version:
Hostname, URL/RPC, port, protocol TCP/QUIC:
Proxy/VPN/DNS-over-HTTPS / DoT / split DNS có không:
Resolver thực của app, DNS server (nếu biết):
A answers + TTL + RCODE + thời điểm:
AAAA answers + TTL + RCODE + thời điểm:
CNAME/DNS64 synthesized AAAA nếu liên quan:
Danh sách địa chỉ trả cho API (nếu có trace):
RFC6724 prefix policy/route/source lựa chọn:
IPv4 local/source, route, interface:
IPv6 local/source, preferred/deprecated/tentative, route:
Client implementation Happy Eyeballs/version/config nếu biết:
DNS query start/end; SYN IPv6 first time:
SYN IPv4 first time; SYN-ACK từng family:
TCP connect error/timeout từng IP:port:
Remote IP:port của connection được chọn:
Attempts bị hủy/closed, có connection reuse không:
TLS SNI/certificate verify/ALPN, HTTP status và outcome:
gRPC status/deadline nếu là RPC:
TCP retrans, ICMPv6 errors/PTB, firewall counters:
Proxy->upstream address selection nếu có proxy:
Capture interface/namespace/filter/capture dropped packets:
Quan sát E1/E2/E3, nguồn và timestamp:
Giả thuyết H1/H2 và phép thử có thể bác bỏ:
Phép thử đọc an toàn, thời gian giới hạn:
Cấu hình cũ/chính sách nếu đề xuất thay đổi, rollback:
Kết luận theo endpoint/flow/client cụ thể:
~~~

**Ví dụ kết luận có bằng chứng:**

> Trong cửa sổ 02:10–02:12 UTC, client C phân giải `api.example.test` được AAAA `2001:db8:20::10` và A `192.0.2.20`. Capture trên C cho thấy IPv6 SYN tới AAAA lúc T+10 ms, IPv4 SYN tới A lúc T+260 ms, và IPv4 SYN-ACK lúc T+290 ms. cURL báo `remote_ip=192.0.2.20` và HTTP 200. Dữ kiện phù hợp với client thử hai family theo lịch so le và chọn IPv4; **chưa xác định** vì sao IPv6 SYN không có SYN-ACK tại C. Bước tiếp theo là đối chiếu server/firewall IPv6 ingress và return path, không đổi DNS hay prefix policy trước khi có bằng chứng.

Đây là kết luận về **một client, hai IP và một cửa sổ**; không mở rộng thành “IPv6 của cả công ty bị hỏng”.

## 20. Bài tập tự đánh giá có đáp án

### Bài 1 — AAAA có trước có buộc IPv6 thắng không?

DNS tool hiển thị AAAA rồi A. Client phát IPv6 SYN ở T10, IPv4 SYN ở T260 và nhận IPv4 SYN-ACK ở T290. Connection nào được dùng nếu ứng dụng chọn attempt đầu tiên hoàn tất?

**Đáp án:** IPv4 có thể được chọn. DNS order không buộc family nào thắng; cần xác minh remote IP và kết nối thực.

### Bài 2 — Thứ tự DNS, API và SYN

Hãy nêu ba danh sách/chuỗi khác nhau khi một client kết nối dual-stack.

**Đáp án:** **DNS answers**, **ordered address candidates sau API/source/destination policy**, và **connection attempts thật trên mạng**. Chúng không bắt buộc cùng thứ tự.

### Bài 3 — Vì sao browser nhanh nhưng client custom chậm?

Browser nhanh vì IPv4 fallback, còn client custom thử AAAA duy nhất và đợi TCP timeout 12 giây trước khi thử A.

**Đáp án:** ứng dụng custom có thể không dùng Happy Eyeballs hoặc thiếu connection racing/delay hợp lý. Vẫn cần điều tra vì sao IPv6 attempt không hoàn tất.

### Bài 4 — IPv6 link-local có đủ ra Internet không?

Host có `fe80::...` nhưng không có global IPv6 default route; hostname có AAAA. Có thể kết luận host IPv6 ready không?

**Đáp án:** không. Link-local không chứng minh usable IPv6 Internet route/source. Kiểm tra global/ULA scope, RA/default route, interface/VPN và local error.

### Bài 5 — RFC 6724 có chỉ một quy tắc “luôn ưu tiên IPv6” không?

**Đáp án:** không. Nó xét source/destination scope, matching label, precedence, route/source suitability và policy table; OS/runtime có thể tùy chỉnh. Happy Eyeballs còn có scheduling riêng sau đó.

### Bài 6 — Kết nối IPv6 TCP thành công nhưng TLS fail

TCP IPv6 SYN-ACK đến nhanh, client chọn IPv6, certificate SAN không khớp hostname; IPv4 HTTPS thành công. Có chắc Happy Eyeballs tự fallback sang IPv4 khi TLS fail?

**Đáp án:** không. Happy Eyeballs chủ yếu xử lý connection establishment; retry sau TLS failure tùy application. Cần sửa certificate/vhost IPv6 hoặc TLS policy, không bỏ verify.

### Bài 7 — getent ahosts không có AAAA nhưng dig AAAA có

Có thể kết luận máy bị DNS cache hỏng không?

**Đáp án:** chưa. `getent ahosts` phụ thuộc libc/AI_ADDRCONFIG/config và source address availability; `dig` là DNS query riêng. So resolver, flags, interface, cache và app.

### Bài 8 — Đâu là bằng chứng Happy Eyeballs fallback?

Chọn quan sát mạnh hơn: (a) DNS có A/AAAA, (b) client capture có IPv6 SYN trước, IPv4 SYN sau và IPv4 connection được dùng.

**Đáp án:** (b) mạnh hơn để chứng minh attempt scheduling/fallback ở client. Nhưng chỉ thế chưa chứng minh nguyên nhân IPv6 thất bại.

### Bài 9 — Thời gian 250 ms có bắt buộc không?

Trace cho thấy IPv4 SYN sau IPv6 SYN 180 ms. Có thể kết luận client không dùng Happy Eyeballs vì không đúng 250 ms?

**Đáp án:** không. Delay phụ thuộc implementation, mạng và chính sách; 250 ms là một giá trị tham khảo/khuyến nghị, không phải hằng số bắt buộc.

### Bài 10 — Vì sao cURL -6 lỗi mà curl auto vẫn HTTP 200?

**Đáp án:** cURL bình thường có thể thử/được chọn IPv4, trong khi `-6` ép IPv6 path. Cần đọc lỗi cụ thể của IPv6 (no route, TCP timeout, TLS, HTTP), remote IP và proxy settings.

### Bài 11 — DNS64/NAT64 có phải A/AAAA dual-stack thường không?

Một mạng IPv6-only tạo synthesized AAAA cho server IPv4-only thông qua DNS64/NAT64. Client thực dùng họ nào trên access network?

**Đáp án:** client có thể dùng **IPv6** tới NAT64 prefix, dù đích cuối là IPv4 server. Không gọi đây là native dual-stack race giữa IPv4/IPv6 Internet path.

### Bài 12 — Host route IPv4/IPv6 qua hai đường khác nhau

VPN chỉ route IPv4 qua tunnel; IPv6 đi ra ISP local. IPv6 HTTPS timeout, IPv4 HTTPS thành công. Hướng kiểm tra?

**Đáp án:** source address/route, VPN split tunnel, egress policy, firewall IPv6 và return path. Không đổi prefix policy/disable IPv6 trước khi xác định chặng lỗi.

### Bài 13 — Vì sao SYN thành công không chứng minh HTTP khỏe?

IPv6 TCP/TLS hoàn tất nhanh nhưng backend trả HTTP 503, IPv4 backend trả HTTP 200.

**Đáp án:** Happy Eyeballs chọn connection, không kiểm tra application health; cần điều tra IPv6 backend/LB/proxy route và HTTP logs.

### Bài 14 — Connection reuse gây sai phép đo gì?

Browser đã có HTTP/2 connection IPv4 trước khi người học bắt pcap rồi mở thêm tab. Không có SYN mới. Có thể đo Happy Eyeballs scheduling của tab mới không?

**Đáp án:** chưa. Tab có thể reuse connection, không tạo address race mới. Cần quan sát một connection establishment thực với logging/lab phù hợp.

## 21. Checklist chẩn đoán trước khi thay chính sách

- [ ] Đã ghi **ứng dụng, OS/runtime/version, hostname, URL/RPC, thời gian UTC, lỗi nguyên văn**.
- [ ] Đã phân biệt A và AAAA, DNS RCODE, TTL/cache, split DNS, DoH/DoT và DNS64 nếu có.
- [ ] Không lấy thứ tự DNS tool output làm thứ tự `getaddrinfo()` hay thứ tự SYN.
- [ ] Đã ghi **remote IP thật được dùng** và source address của từng attempt.
- [ ] Đã kiểm tra IPv6 link-local/global/ULA/temporary/deprecated và route phù hợp.
- [ ] Đã đọc OS prefix/address selection policies, không giả định IPv6 luôn ưu tiên.
- [ ] Đã phân biệt **RFC 6724 address selection** với **Happy Eyeballs connection racing**.
- [ ] Đã biết ứng dụng có Happy Eyeballs hay chỉ thử tuần tự; không mặc định browser và CLI giống nhau.
- [ ] Không coi 250 ms là delay bắt buộc trên mọi implementation.
- [ ] Đã đo DNS timings, SYN IPv6/IPv4, SYN-ACK, connect errors, TLS và HTTP separately.
- [ ] Đã so `curl -4` và `curl -6` với **cùng URL/SNI/TLS verify** khi được phép.
- [ ] Với multiple A/AAAA, đã xác định endpoint IP cụ thể lỗi chứ không gộp cả family.
- [ ] Với proxy/CDN/VPN, đã biết **ai resolve/connect thật** và kết nối nào được tái sử dụng.
- [ ] Với IPv6-only, đã xét DNS64/NAT64/464XLAT trước khi kết luận dual-stack behavior.
- [ ] Khi có TCP IPv6 success nhưng TLS/HTTP fail, không quy lỗi cho RFC 6724/Happy Eyeballs.
- [ ] Khi pcap không có DNS packet, đã kiểm tra cache/DoH/DoT/filter trước khi kết luận không query.
- [ ] Khi SYN IPv6 không có reply, đã xét route, firewall, listener, return path và capture quality.
- [ ] Không xóa AAAA, tắt IPv6, đổi prefix precedence, vô hiệu TLS verify hoặc sửa DNS production theo phỏng đoán.
- [ ] Nếu cần sửa hạ tầng/app policy, đã có owner, baseline, canary, metrics cả hai family và rollback.
- [ ] Kết luận chỉ ra **địa chỉ nào được trả, địa chỉ nào được thử, địa chỉ nào thắng, ở đâu chậm/lỗi và điều chưa chứng minh**.

**Kết luận bài học:** để phân tích **thứ tự chọn địa chỉ và cơ chế Happy Eyeballs ở máy khách**, phải tách **DNS A/AAAA**, **RFC 6724 source/destination address selection**, **routing/source thực tế**, **lịch thử connection của ứng dụng** và **kết quả TCP/TLS/HTTP**. Happy Eyeballs giúp client giảm độ trễ khi một họ địa chỉ chậm, nhưng có thể che sự cố IPv6 khỏi người dùng và không bảo đảm sửa lỗi DNS, TLS hoặc backend. Bằng cách ghép địa chỉ IP được chọn, timeline IPv6/IPv4 SYN, cURL theo từng family, route/conntrack/proxy logs và packet capture có giới hạn, người học có thể đưa ra kết luận có bằng chứng mà không tắt IPv6 hoặc thay policy theo phỏng đoán.

