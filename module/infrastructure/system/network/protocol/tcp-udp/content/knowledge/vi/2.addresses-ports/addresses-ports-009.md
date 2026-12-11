# IPv4, IPv6 và ứng dụng dùng hai ngăn xếp

Một ứng dụng mạng cần xác định máy đích và tiến trình đích. Địa chỉ IP giúp định vị giao diện mạng để router chuyển gói đến đúng mạng; số cổng ở tầng vận chuyển giúp hệ điều hành chuyển dữ liệu đến đúng socket của tiến trình. Hai phiên bản IP đang được sử dụng song song là IPv4 và IPv6. Một ứng dụng hỗ trợ **dual stack** có thể giao tiếp qua cả hai phiên bản, tùy địa chỉ mà hệ thống phân giải được và khả năng của mạng.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**. Nội dung tập trung vào IPv4, IPv6 và cách xây dựng ứng dụng dùng hai ngăn xếp; đồng thời liên hệ địa chỉ và cổng với socket TCP/UDP, DNS và việc phân tích gói tin.

## Mục tiêu

Sau bài học, bạn có thể:

- Đọc và phân biệt cách biểu diễn địa chỉ IPv4, IPv6.
- Hiểu địa chỉ, subnet/prefix, địa chỉ cục bộ và địa chỉ định tuyến.
- Giải thích vai trò của cổng và socket bên cạnh địa chỉ IP.
- Mô tả cách DNS cung cấp bản ghi A và AAAA cho ứng dụng.
- Giải thích dual stack, socket IPv6 nhận kết nối IPv4 và các cơ chế chuyển đổi IPv4/IPv6.
- Kiểm tra một ứng dụng có kết nối được qua IPv4 hoặc IPv6 và khoanh vùng lỗi thường gặp.

## 1. Vì sao có IPv4 và IPv6?

IP là giao thức ở tầng mạng. Nó cung cấp địa chỉ nguồn, địa chỉ đích và cơ chế chuyển tiếp gói qua nhiều mạng. TCP và UDP nằm phía trên IP, sử dụng địa chỉ IP cùng số cổng để dữ liệu đến đúng đầu cuối.

**IPv4** sử dụng địa chỉ dài 32 bit. Địa chỉ thường được viết thành bốn số thập phân, mỗi số biểu diễn một octet từ 0 đến 255, ngăn cách bằng dấu chấm. Ví dụ `192.0.2.25`.

**IPv6** sử dụng địa chỉ dài 128 bit. Địa chỉ được viết bằng các nhóm chữ số hệ thập lục phân, ngăn cách bằng dấu hai chấm. Ví dụ `2001:db8:12:34::25`.

IPv6 được thiết kế để cung cấp không gian địa chỉ lớn hơn nhiều và cải thiện một số khía cạnh của kiến trúc mạng. IPv4 vẫn hiện diện rộng rãi; vì vậy, Internet đang vận hành trong thời kỳ cả hai phiên bản cùng tồn tại. Một máy tính, mạng hoặc ứng dụng có thể chỉ hỗ trợ IPv4, chỉ hỗ trợ IPv6 hoặc hỗ trợ cả hai.

| Thuộc tính | IPv4 | IPv6 |
|---|---|---|
| Độ dài địa chỉ | 32 bit | 128 bit |
| Cách viết | Bốn octet thập phân, ví dụ `192.0.2.25` | Tám nhóm hex, có thể rút gọn, ví dụ `2001:db8::25` |
| Không gian địa chỉ | Nhỏ hơn; địa chỉ công cộng khan hiếm | Rất lớn |
| Broadcast | Có broadcast IPv4 | Không dùng broadcast; có multicast và anycast |
| Tìm địa chỉ cùng liên kết | ARP | Neighbor Discovery qua ICMPv6 |
| Cấu hình tự động | DHCPv4 hoặc cấu hình thủ công | SLAAC, DHCPv6 hoặc cấu hình thủ công |
| Phân mảnh | Nguồn và router có thể phân mảnh trong điều kiện cho phép | Chỉ nút nguồn phân mảnh; router không phân mảnh IPv6 packet |

Không nên hiểu rằng IPv6 tự động làm mọi kết nối nhanh hơn hoặc an toàn hơn. Chất lượng kết nối còn phụ thuộc định tuyến, nhà cung cấp, cấu hình, ứng dụng và chính sách bảo mật.

## 2. Cách đọc địa chỉ IPv4

Địa chỉ IPv4 có 32 bit, thường hiển thị dưới dạng bốn octet. Ví dụ:

~~~text
192.0.2.25
11000000.00000000.00000010.00011001
~~~

Địa chỉ IP thường được chia thành phần tiền tố mạng (network prefix) và phần còn lại xác định giao diện trong mạng đó. Độ dài tiền tố được viết bằng CIDR, sau dấu gạch chéo. Ví dụ `192.0.2.0/24` biểu diễn tiền tố 24 bit; 8 bit còn lại thuộc phần địa chỉ trong subnet.

Subnet mask là cách biểu diễn tương đương thường gặp trong cấu hình IPv4. Tiền tố `/24` tương ứng subnet mask `255.255.255.0`. Khi một máy cần gửi gói đến địa chỉ khác, nó dùng subnet mask/prefix và bảng định tuyến để quyết định gửi trực tiếp trên liên kết hay chuyển gói đến default gateway.

Một số dải IPv4 thường gặp:

- `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`: địa chỉ riêng (private), thường dùng trong mạng nội bộ và không được định tuyến trực tiếp trên Internet công cộng.
- `127.0.0.0/8`: loopback; `127.0.0.1` thường được dùng để kết nối đến chính máy hiện tại.
- `169.254.0.0/16`: link-local IPv4, thường xuất hiện khi thiết bị tự cấu hình địa chỉ trong một số tình huống không nhận được cấu hình DHCP.
- `0.0.0.0`: địa chỉ không xác định trong một số ngữ cảnh; khi bind socket, nó thường biểu thị mọi giao diện IPv4 cục bộ.
- `255.255.255.255`: limited broadcast IPv4 trong phạm vi liên kết cục bộ.

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` được dành cho tài liệu và ví dụ. Không dùng chúng làm địa chỉ máy chủ Internet thật.

### Prefix và định tuyến

Giả sử máy A có địa chỉ `192.168.10.20/24` và máy B có địa chỉ `192.168.10.80/24`. Cả hai có cùng 24 bit tiền tố mạng nên có thể liên lạc trực tiếp trên cùng subnet nếu cấu hình liên kết phù hợp. Nếu máy A gửi đến `192.168.20.30`, địa chỉ đó nằm ngoài subnet `/24`; máy A thường chuyển gói đến default gateway.

Bảng định tuyến có thể chứa nhiều tiền tố. Router chọn tuyến khớp dài nhất (longest-prefix match), tức tuyến có số bit tiền tố cụ thể nhất trong các tuyến phù hợp. Tuyến mặc định IPv4 là `0.0.0.0/0`, được dùng khi không có tuyến cụ thể hơn.

## 3. Cách đọc địa chỉ IPv6

IPv6 có 128 bit, được viết thành tám nhóm hex, mỗi nhóm tối đa bốn chữ số. Ví dụ đầy đủ:

~~~text
2001:0db8:0012:0034:0000:0000:0000:0025
~~~

Có hai quy tắc rút gọn phổ biến:

1. Có thể bỏ các số `0` ở đầu mỗi nhóm. Ví dụ `0db8` thành `db8`, `0025` thành `25`.
2. Một chuỗi liên tiếp gồm các nhóm `0000` có thể được thay bằng `::`. Việc rút gọn `::` chỉ được dùng **một lần** trong một địa chỉ để có thể khôi phục chính xác số nhóm.

Vì vậy, ví dụ trên có thể viết là:

~~~text
2001:db8:12:34::25
~~~

Không thể biết số nhóm số 0 đã bị rút gọn nếu dùng `::` nhiều lần; đó là lý do quy tắc chỉ cho phép xuất hiện một lần.

### Các loại địa chỉ IPv6 thường gặp

- **Global Unicast:** địa chỉ unicast có thể được định tuyến toàn cục theo chính sách Internet, thường thuộc không gian `2000::/3`.
- **Link-local:** thuộc `fe80::/10`, dùng để giao tiếp trên cùng liên kết. Router không chuyển tiếp gói có địa chỉ link-local như một địa chỉ đích toàn cục.
- **Loopback:** `::1`, tương tự `127.0.0.1` của IPv4.
- **Unspecified:** `::`, biểu thị địa chỉ chưa xác định trong một số thao tác khởi tạo; không phải địa chỉ đích thông thường để liên lạc với máy khác.
- **Multicast:** thuộc `ff00::/8`, dùng để gửi đến một nhóm giao diện tham gia.
- **Unique Local Address (ULA):** thường thuộc `fc00::/7`, dùng trong phạm vi mạng riêng; phần lớn địa chỉ được triển khai thực tế thuộc `fd00::/8`.

IPv6 không có broadcast. Những nhu cầu gửi đến nhiều nút được đáp ứng bằng multicast. IPv6 cũng có anycast: cùng một địa chỉ được gán cho nhiều giao diện và định tuyến đưa gói đến một giao diện phù hợp theo cấu trúc định tuyến.

### Prefix IPv6

CIDR cũng được dùng với IPv6. Ví dụ `2001:db8:1234:1::/64` biểu diễn tiền tố 64 bit. `/64` là độ dài subnet phổ biến trên các mạng LAN IPv6, đặc biệt trong triển khai SLAAC, nhưng không phải mọi loại prefix IPv6 đều bắt buộc là `/64`.

Địa chỉ link-local thường cần biết giao diện hoặc zone khi máy có nhiều liên kết. Trên một số hệ điều hành, địa chỉ được ghi kèm zone identifier, ví dụ `fe80::1%eth0`. Phần `%eth0` chỉ giao diện cần dùng trên máy cục bộ; nó không phải một phần của 128 bit địa chỉ IPv6 và không được gửi như dữ liệu địa chỉ trên mạng.

## 4. Địa chỉ IP, cổng và socket xác định đầu cuối

Địa chỉ IP định vị giao diện mạng ở tầng IP. Nó chưa xác định ứng dụng nào sẽ nhận dữ liệu. Số cổng tầng vận chuyển giúp hệ điều hành phân phối dữ liệu đến socket phù hợp.

TCP và UDP có không gian cổng 16 bit riêng, từ 0 đến 65535. Cùng một con số cổng có thể được sử dụng đồng thời bởi TCP và UDP vì chúng là hai giao thức vận chuyển khác nhau. Các nhóm cổng thường được phân loại như sau:

- `0–1023`: well-known ports, thường gắn với dịch vụ phổ biến và có thể cần quyền đặc biệt khi bind trên một số hệ điều hành.
- `1024–49151`: registered ports.
- `49152–65535`: dynamic/private ports theo cách phân chia thường dùng.

Một endpoint thường được mô tả bằng địa chỉ IP, giao thức vận chuyển và cổng. Ví dụ `192.0.2.25:443` chỉ endpoint TCP hoặc UDP tùy giao thức được nêu. Với IPv6, cần đặt địa chỉ trong dấu ngoặc vuông khi ghép với cổng theo cú pháp endpoint phổ biến:

~~~text
[2001:db8::25]:443
~~~

Dấu ngoặc vuông giúp phân biệt dấu hai chấm bên trong địa chỉ IPv6 với dấu hai chấm phân tách số cổng. Trong URL, ví dụ `https://[2001:db8::25]:443/`, địa chỉ IPv6 literal cũng được đặt trong ngoặc vuông.

Socket là đối tượng/giao diện mà tiến trình dùng để gửi và nhận dữ liệu. Một kết nối TCP được nhận diện bởi bộ giá trị gồm giao thức, địa chỉ IP nguồn, cổng nguồn, địa chỉ IP đích và cổng đích (thường gọi là 5-tuple). Nhiều kết nối đến cùng một máy chủ có thể dùng cùng cổng máy chủ nhưng vẫn phân biệt được nhờ địa chỉ/cổng phía khách.

## 5. DNS cung cấp địa chỉ IPv4 và IPv6

Ứng dụng thường dùng tên miền thay vì yêu cầu người dùng nhập địa chỉ IP. DNS có các loại bản ghi địa chỉ chính:

- **A:** ánh xạ tên miền sang địa chỉ IPv4.
- **AAAA:** ánh xạ tên miền sang địa chỉ IPv6.

Một tên miền có thể có bản ghi A, AAAA, cả hai hoặc không có loại nào tại một thời điểm. Resolver có thể trả về nhiều địa chỉ cho cùng một tên. Thứ tự và tập địa chỉ phụ thuộc cấu hình DNS, resolver, cache và chính sách của hệ thống.

Khi ứng dụng cần kết nối đến `service.example`, hệ điều hành hoặc thư viện phân giải tên có thể trả về một danh sách địa chỉ IPv4 và IPv6. Ứng dụng phải thử các địa chỉ phù hợp với socket và mạng hiện có. Chỉ có bản ghi AAAA không đảm bảo máy khách có đường IPv6 hoạt động; tương tự, có bản ghi A không chứng minh dịch vụ có thể truy cập được từ mọi mạng IPv4.

DNS chỉ cung cấp thông tin tên và địa chỉ. Việc thiết lập kết nối TCP hoặc gửi UDP vẫn cần thành công qua định tuyến, firewall, socket và dịch vụ đích.

## 6. Dual stack: ứng dụng hỗ trợ cả IPv4 và IPv6

Một máy hoặc ứng dụng **dual stack** có thể sử dụng cả IPv4 lẫn IPv6. Ví dụ, máy chủ web có thể lắng nghe trên địa chỉ IPv4 và IPv6; máy khách có thể nhận bản ghi A và AAAA rồi kết nối bằng phiên bản IP khả dụng.

Dual stack là hai ngăn xếp giao thức cùng tồn tại trên thiết bị và mạng. Nó **không tự động chuyển đổi** một gói IPv4 thành IPv6. Nếu một phía chỉ có IPv4 và phía kia chỉ có IPv6, hai bên cần cơ chế chuyển đổi hoặc trung gian phù hợp mới có thể giao tiếp.

### Socket IPv4 và IPv6

Trong API socket kiểu BSD/POSIX, họ địa chỉ thường được chọn khi tạo socket:

- `AF_INET`: socket IPv4.
- `AF_INET6`: socket IPv6.

Với TCP, ứng dụng thường tạo socket stream; với UDP, tạo socket datagram. Ứng dụng dùng `getaddrinfo` để phân giải tên dịch vụ và nhận danh sách địa chỉ phù hợp thay vì tự phân tích chuỗi địa chỉ hoặc chỉ giả định kết quả là IPv4.

Một máy chủ có thể triển khai dual stack theo hai cách thường gặp:

1. Mở socket IPv4 và socket IPv6 riêng, bind vào từng địa chỉ hoặc địa chỉ wildcard tương ứng. Cách này cho phép cấu hình, logging và chính sách firewall riêng theo từng họ địa chỉ.
2. Mở socket IPv6 wildcard `::` với chế độ chấp nhận IPv4-mapped address nếu hệ điều hành cho phép. Trong trường hợp này, kết nối IPv4 có thể được biểu diễn bên trong API socket dưới dạng địa chỉ IPv6 ánh xạ.

Hành vi của socket IPv6 đối với kết nối IPv4 phụ thuộc hệ điều hành và tùy chọn `IPV6_V6ONLY`. Khi tùy chọn này bật, socket IPv6 chỉ nhận IPv6. Khi tắt, một số hệ thống cho phép socket nhận cả IPv4 thông qua địa chỉ IPv4-mapped IPv6, thường có dạng `::ffff:192.0.2.25`. Giá trị mặc định có thể khác nhau giữa hệ điều hành hoặc cấu hình, vì vậy ứng dụng máy chủ cần đặt và kiểm tra hành vi này một cách rõ ràng.

Địa chỉ IPv4-mapped IPv6 là cách biểu diễn địa chỉ IPv4 trong API/socket IPv6. Nó không biến gói IPv4 thành gói IPv6 trên đường truyền. Ứng dụng cũng cần chuẩn hóa cách ghi log và kiểm tra quyền truy cập để không xử lý nhầm cùng một máy khách dưới hai cách biểu diễn địa chỉ.

### Ví dụ luồng xử lý ở ứng dụng máy khách

Một máy khách kết nối đến tên miền có thể làm theo trình tự:

~~~text
1. Nhận tên máy chủ và cổng dịch vụ.
2. Gọi getaddrinfo(host, service, ...) để lấy các địa chỉ IPv4/IPv6.
3. Tạo socket tương ứng với họ địa chỉ của từng kết quả.
4. Thử kết nối theo chiến lược phù hợp, có timeout.
5. Dùng kết nối thành công để trao đổi dữ liệu.
6. Đóng các socket thử nghiệm còn lại.
~~~

Một ứng dụng có thể thử tuần tự các địa chỉ, nhưng nếu chờ một đường IPv6 bị lỗi quá lâu trước khi thử IPv4, người dùng sẽ cảm thấy dịch vụ chậm dù IPv4 hoạt động. **Happy Eyeballs** là phương pháp được chuẩn hóa để khởi động các lần thử IPv6/IPv4 có độ trễ ngắn giữa chúng và ưu tiên kết nối thành công sớm, giúp giảm thời gian chờ khi một họ địa chỉ hoạt động kém. Ứng dụng nên dùng thư viện hoặc cơ chế đã triển khai đúng chuẩn thay vì tự viết một thuật toán đua kết nối đơn giản thiếu xử lý hủy và tài nguyên.

### Máy chủ cần lắng nghe trên địa chỉ nào?

- Bind vào `127.0.0.1` chỉ nhận kết nối IPv4 loopback từ chính máy đó.
- Bind vào `::1` chỉ nhận kết nối IPv6 loopback từ chính máy đó.
- Bind vào `0.0.0.0` thường lắng nghe trên mọi giao diện IPv4.
- Bind vào `::` thường lắng nghe trên mọi giao diện IPv6; khả năng nhận cả IPv4 phụ thuộc `IPV6_V6ONLY` và hệ điều hành.

Wildcard address không phải địa chỉ để máy khách ở xa dùng làm địa chỉ đích. Nó là địa chỉ bind phía máy chủ để yêu cầu hệ điều hành lắng nghe trên nhiều giao diện cục bộ.

## 7. Cơ chế cùng tồn tại và chuyển đổi IPv4/IPv6

Trong quá trình chuyển đổi, không phải mạng nào cũng nâng cấp cùng lúc. Một số cơ chế thường gặp:

- **Dual stack:** thiết bị chạy cả IPv4 và IPv6. Đây là cách cùng tồn tại trực tiếp khi cả hai đầu và đường mạng hỗ trợ.
- **Tunneling:** đóng gói gói của một phiên bản IP bên trong gói của phiên bản khác để đi qua một phần mạng chưa hỗ trợ giao thức mong muốn. Tunneling cần cấu hình và có thể làm thay đổi MTU, đường đi hoặc điểm xử lý sự cố.
- **NAT64/DNS64:** hỗ trợ một số máy khách chỉ có IPv6 truy cập dịch vụ IPv4. DNS64 có thể tổng hợp bản ghi AAAA từ bản ghi A; NAT64 chuyển đổi lưu lượng giữa IPv6 và IPv4. Cần triển khai đúng ở phía mạng.
- **Các cơ chế dịch khác:** một số nhà mạng dùng giải pháp như 464XLAT để hỗ trợ thiết bị hoặc ứng dụng IPv4-only trên mạng truy cập IPv6.

Các cơ chế này có mục tiêu và giới hạn khác nhau. Khi chẩn đoán, cần xác định máy khách, máy chủ và mạng trung gian đang dùng IPv4, IPv6 hay cơ chế chuyển đổi. Không nên giả định rằng chỉ cần thêm bản ghi AAAA là một dịch vụ IPv4-only sẽ tự trở thành dịch vụ IPv6.

## 8. Kiểm tra kết nối IPv4 và IPv6

Khi một tên miền không truy cập được, hãy tách quá trình thành các bước: phân giải tên, chọn địa chỉ, định tuyến, kết nối đến cổng và xử lý của ứng dụng.

Một số lệnh hữu ích:

~~~bash
# Kiểm tra cấu hình địa chỉ và giao diện (Linux)
ip address
ip -6 route

# Kiểm tra phân giải DNS
nslookup -type=A example.com
nslookup -type=AAAA example.com

# Ép curl sử dụng từng họ địa chỉ
curl -4 -v https://example.com/
curl -6 -v https://example.com/

# Thử ping theo từng họ địa chỉ
ping -4 192.0.2.25
ping -6 2001:db8::25
~~~

Trên Windows, `ipconfig /all` hiển thị cấu hình giao diện và DNS; `route print` hiển thị bảng định tuyến. Tùy phiên bản hệ điều hành và công cụ, cú pháp có thể khác. Ping thất bại không luôn đồng nghĩa dịch vụ TCP/UDP không hoạt động vì ICMP có thể bị lọc; hãy kiểm tra thêm kết nối đến cổng dịch vụ và log máy chủ.

Trong Wireshark, có thể dùng các display filter:

- `ip` — lưu lượng IPv4.
- `ipv6` — lưu lượng IPv6.
- `tcp.port == 443` — TCP có cổng 443.
- `udp.port == 53` — UDP có cổng 53.
- `dns` — thông điệp DNS.
- `icmp` — ICMPv4.
- `icmpv6` — ICMPv6.

Khi so sánh hai lần kết nối, hãy kiểm tra địa chỉ nguồn/đích, phiên bản IP, cổng, DNS response, SYN/SYN-ACK nếu là TCP, và các thông báo ICMP liên quan. Nếu IPv4 thành công nhưng IPv6 thất bại, hãy kiểm tra bản ghi AAAA, địa chỉ và prefix IPv6 trên giao diện, default route IPv6, firewall, Neighbor Discovery và khả năng lắng nghe IPv6 của máy chủ.

### ICMPv6 và Neighbor Discovery

IPv6 sử dụng ICMPv6 cho nhiều chức năng nền tảng, trong đó có Neighbor Discovery (NDP), Router Advertisement và thông báo Packet Too Big phục vụ Path MTU Discovery. NDP đảm nhiệm các chức năng tìm hàng xóm trên liên kết và phát hiện router, thay cho vai trò mà ARP thường đảm nhiệm trong IPv4.

Không nên chặn toàn bộ ICMPv6 một cách tùy tiện. Việc lọc sai có thể làm hỏng Neighbor Discovery, cấu hình tự động, chẩn đoán hoặc Path MTU Discovery, dẫn đến kết nối có vẻ được thiết lập nhưng dữ liệu lớn không truyền được. Firewall nên áp dụng chính sách có hiểu biết về các loại ICMPv6 cần thiết.

## 9. Những nhầm lẫn thường gặp

- **“IPv6 chỉ là địa chỉ IPv4 dài hơn.”** IPv6 có cấu trúc địa chỉ, Neighbor Discovery, multicast và một số quy tắc vận hành khác; ứng dụng cần hỗ trợ đúng API và hành vi.
- **“Có bản ghi AAAA nghĩa là kết nối IPv6 chắc chắn hoạt động.”** Còn cần địa chỉ trên giao diện, route, firewall, máy chủ lắng nghe và đường truyền IPv6.
- **“Dual stack tự dịch IPv4 sang IPv6.”** Dual stack chỉ có nghĩa thiết bị chạy được cả hai ngăn xếp. Chuyển đổi giữa hai họ cần cơ chế như NAT64 hoặc gateway thích hợp.
- **“Bind vào `::` luôn nhận IPv4.”** Điều này phụ thuộc `IPV6_V6ONLY`, hệ điều hành và cấu hình socket.
- **“Địa chỉ IP xác định duy nhất một tiến trình.”** Địa chỉ định vị giao diện; cổng và giao thức vận chuyển giúp chọn socket/tiến trình.
- **“IPv6 không cần firewall vì không cần NAT.”** NAT và firewall là hai chức năng khác nhau. Mạng IPv6 vẫn cần chính sách firewall phù hợp.
- **“Có thể chặn mọi ICMPv6.”** ICMPv6 hỗ trợ các chức năng thiết yếu của IPv6; lọc sai có thể làm hỏng kết nối.

## 10. Tự kiểm tra

**Tình huống 1:** Một máy có địa chỉ IPv4 `192.168.1.20/24` và gateway `192.168.1.1`. Khi gửi đến `192.168.2.30`, máy thường làm gì?

**Trả lời:** Đích nằm ngoài subnet `192.168.1.0/24`, nên máy thường gửi gói đến default gateway `192.168.1.1` để router chuyển tiếp. Quyết định này dựa trên prefix và bảng định tuyến.

**Tình huống 2:** DNS trả về cả bản ghi A và AAAA, nhưng `curl -4` thành công còn `curl -6` thất bại. Có thể kết luận DNS sai không?

**Trả lời:** Chưa thể. DNS đã cung cấp địa chỉ cho cả hai họ, nhưng đường IPv6 có thể thiếu route, firewall có thể chặn, máy chủ có thể chưa lắng nghe IPv6 hoặc một thành phần trung gian có vấn đề. Cần kiểm tra riêng từng bước.

**Tình huống 3:** Một máy chủ bind socket IPv6 vào `::`, nhưng máy khách IPv4 không kết nối được. Cần kiểm tra điều gì?

**Trả lời:** Kiểm tra tùy chọn `IPV6_V6ONLY`, mặc định của hệ điều hành và cấu hình socket. Nếu socket chỉ nhận IPv6, máy chủ cần mở thêm socket IPv4 hoặc cấu hình dual-stack phù hợp.

**Tình huống 4:** Vì sao một máy khách dual stack nên có chiến lược thử nhiều địa chỉ thay vì chờ vô hạn một địa chỉ?

**Trả lời:** Một tên miền có thể có nhiều địa chỉ và một họ IP có thể gặp sự cố định tuyến. Chiến lược như Happy Eyeballs cho phép thử IPv4/IPv6 có kiểm soát, giảm thời gian chờ và dùng đường kết nối hoạt động tốt hơn.

## Ghi nhớ

IPv4 dùng địa chỉ 32 bit, IPv6 dùng địa chỉ 128 bit; cả hai định vị giao diện mạng và tham gia định tuyến gói. Cổng TCP/UDP cùng socket xác định tiến trình nhận dữ liệu trên máy đích. DNS có thể cung cấp cả A và AAAA, còn ứng dụng dual stack cần xử lý danh sách địa chỉ, họ socket và hành vi của hệ điều hành. Khi chẩn đoán, hãy kiểm tra riêng phân giải tên, địa chỉ/prefix, route, firewall, socket và dịch vụ trên từng họ IP.

