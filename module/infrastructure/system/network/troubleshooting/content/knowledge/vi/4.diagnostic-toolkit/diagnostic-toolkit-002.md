# Dùng ping, traceroute, tracepath hoặc tracert để thăm dò đường đi

Khi người dùng báo “truy cập ứng dụng rất chậm” hoặc “không kết nối được máy chủ”, câu hỏi đầu tiên không phải “chạy lệnh nào để sửa?”, mà là **gói tin đi được tới đâu, theo đường nào, dưới điều kiện thử nào và bằng chứng còn thiếu là gì?** `ping` và các công cụ truy vết hop giúp quan sát một phần đường đi ở tầng IP, nhưng bản thân chúng không xác nhận được một dịch vụ TCP, TLS hoặc HTTP đang hoạt động tốt.

Bài thuộc chương **Bộ công cụ** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn khả năng thu thập triệu chứng và phạm vi ảnh hưởng, dùng công cụ đo đạc và log để lần theo đường đi, rồi kết hợp kiểm tra DNS, IP/routing, TCP, TLS và HTTP khi cần. Toàn bộ ví dụ dùng địa chỉ và kết quả **giả lập**; hãy thay bằng đích mà bạn có quyền kiểm tra trong môi trường thực tế.

## 1. Sau bài học này, bạn làm được gì?

1. Phân biệt `ping`, `traceroute`, `tracepath` và `tracert` về loại probe, kết quả và giới hạn.
2. Giải thích vì sao tăng **TTL / Hop Limit** giúp phát hiện các router trung gian, và vì sao một hop trả dấu `*` chưa chứng minh lưu lượng bị chặn tại đó.
3. Chạy các lệnh phổ biến trên Linux, macOS và Windows; lựa chọn IPv4/IPv6, phân giải tên, thời gian chờ, số probe và loại giao thức.
4. Đọc đúng **RTT, packet loss, ICMP unreachable, time exceeded, PMTU** và dấu hiệu không ổn định theo từng chặng.
5. Ghép kết quả thăm dò với thử nghiệm **đúng dịch vụ** và bằng chứng từ nhiều vị trí để khoanh vùng sự cố mà không thay cấu hình theo phỏng đoán.

## 2. Hiểu chính xác điều đang được đo

### 2.1. `ping`: có phản hồi ICMP Echo hay không?

Với IPv4, `ping` thường gửi **ICMP Echo Request** và chờ **ICMP Echo Reply**. Với IPv6, nó dùng ICMPv6 Echo Request/Reply. Nếu có phản hồi, lệnh thường cung cấp:

- **RTT (Round-Trip Time):** thời gian từ lúc gửi probe tới lúc nhận phản hồi tại máy đo; gồm cả chiều đi, xử lý phản hồi và chiều về.
- **Số gói gửi/nhận, tỷ lệ mất gói quan sát được:** chỉ phản ánh các probe ICMP của bài thử, không phải tỷ lệ mất gói của mọi ứng dụng.
- **TTL/Hop Limit trong phản hồi** (tùy hệ điều hành): là giá trị còn lại của **gói Echo Reply** ở chiều về; không thể lấy trực tiếp con số này làm số hop chính xác nếu không biết TTL/Hop Limit ban đầu của máy đích.

`ping` thành công là bằng chứng rằng probe ICMP và phản hồi của nó đã đi qua mạng tại thời điểm đo. `ping` thất bại **không đủ** để kết luận “máy chủ chết” hoặc “dịch vụ HTTPS hỏng”: firewall có thể chặn ICMP, thiết bị ưu tiên thấp việc trả lời ICMP, hoặc mạng có thể giới hạn tốc độ phản hồi.

### 2.2. `traceroute` và `tracert`: thử tăng giới hạn số hop

Thiết bị định tuyến giảm trường **TTL** của gói IPv4 hoặc **Hop Limit** của gói IPv6 khi chuyển tiếp. Khi giá trị giảm về 0, router thường bỏ gói và *có thể* gửi lại **ICMP Time Exceeded** về phía nguồn.

Công cụ truy vết khai thác điều đó:

1. Gửi probe có TTL/Hop Limit bằng `1`; router đầu tiên có thể trả `Time Exceeded`.
2. Gửi probe tiếp với giới hạn `2`, `3`, ... để quan sát các hop xa hơn.
3. Dừng khi nhận được phản hồi phù hợp từ đích hoặc đạt giới hạn số hop/thời gian chờ.
4. In địa chỉ router **đã gửi phản hồi** và RTT của từng probe, nếu có.

```text
Máy khách A             R1                 R2                 Máy đích B
  |                     |                  |                      |
  |-- TTL=1 ----------->|                  |                      |
  |<-- Time Exceeded ---|                  |                      |
  |                     |                  |                      |
  |-- TTL=2 ----------->|----------------->|                      |
  |<---------------------- Time Exceeded --|                      |
  |                     |                  |                      |
  |-- TTL=3 ----------->|----------------->|--------------------->|
  |<-------------------------- phản hồi từ B (tùy loại probe) ----|
```

Phản hồi ở hop trung gian đo **RTT từ A tới router đó và quay lại A**, không đo riêng độ trễ của liên kết R1→R2. Các probe ở các hop khác nhau có thể đi các đường khác nhau khi mạng dùng ECMP, cân bằng tải hoặc policy routing.

### 2.3. Đến đích sẽ phản hồi gì?

Điều kiện kết thúc phụ thuộc vào **loại probe**:

| Probe | Phản hồi thường dùng để nhận biết đích | Điều cần nhớ |
|---|---|---|
| **ICMP Echo** | Echo Reply từ đích | Có thể bị policy/firewall chặn dù dịch vụ TCP còn chạy |
| **UDP tới cổng không có listener** | ICMP Destination Unreachable: Port Unreachable | Trên Linux, `traceroute` mặc định thường dùng UDP tới các cổng cao; firewall có thể chặn |
| **TCP SYN tới cổng được chọn** | SYN-ACK nếu có listener, hoặc RST nếu bị từ chối; tùy cách công cụ diễn giải | Truy vết TCP/443 sát với đường đi HTTPS/TCP hơn, nhưng **không kiểm thử TLS/HTTP** |

Router hoặc firewall có thể giới hạn/gạt bỏ ICMP lỗi; NAT và thiết bị an ninh có thể thay đổi phản hồi. Vì vậy kết quả truy vết là **quan sát theo phương pháp thử**, không phải sơ đồ tuyệt đối của toàn bộ mạng.

## 3. Chọn công cụ phù hợp

| Công cụ | Hệ điều hành thường gặp | Cơ chế thông dụng | Điểm mạnh | Giới hạn đáng nhớ |
|---|---|---|---|---|
| `ping` | Linux, macOS, Windows | ICMP/ICMPv6 Echo | Đo thời gian phản hồi và mức mất gói ICMP của một đích | Không chỉ ra hop hỏng; ICMP có thể bị chặn |
| `traceroute` | Linux, macOS | Linux thường mặc định probe UDP; có thể chọn ICMP hoặc TCP nếu triển khai hỗ trợ | Quan sát các hop, so sánh loại probe và đường đi | Kết quả thay đổi theo giao thức, port, ECMP và chính sách ICMP |
| `tracepath` | Linux (gói iputils, tùy bản phân phối) | Thường dùng UDP probe và phản hồi ICMP | Truy vết hop và thu thập gợi ý **Path MTU**; thường không cần quyền root | Ít tùy chọn hơn `traceroute`, không nhất thiết có sẵn |
| `tracert` | Windows | ICMP Echo với TTL/Hop Limit tăng dần | Tích hợp sẵn, thuận tiện truy vết Windows | Không chọn TCP/443; dấu `*` thường do thiết bị không phản hồi ICMP |

**Không mặc định công cụ nào “thật hơn” công cụ nào.** Chúng thử các dạng lưu lượng khác nhau. Với sự cố chỉ xảy ra trên HTTPS/TCP 443, một truy vết bằng TCP tới cổng 443 (nếu được hỗ trợ) có thể bổ sung thông tin mà `tracert` ICMP không cung cấp. Nếu ứng dụng dùng HTTP/3 qua QUIC/UDP 443, TCP/443 không đại diện cho cùng luồng ứng dụng.

## 4. Trước khi chạy lệnh: cố định điều kiện kiểm thử

Thu thập thông tin tối thiểu:

| Thông tin | Cần ghi gì? | Vì sao? |
|---|---|---|
| **Máy nguồn** | Hostname, IP nguồn, mạng LAN/Wi-Fi, VLAN/VPN, thời điểm và múi giờ | Xác định phép đo bắt đầu từ đâu |
| **Máy đích** | FQDN, IP hiện tại, IPv4 hay IPv6, giao thức/cổng ứng dụng | Tránh kiểm sai đích hoặc sai luồng |
| **Triệu chứng** | Timeout, chậm, mất kết nối từng lúc, chỉ lỗi người dùng nào | Định hướng việc đo lặp và so sánh |
| **Mẫu đối chứng** | Máy cùng mạng còn hoạt động, cùng máy nhưng dùng mạng khác, IP khác của dịch vụ | Nhận diện khác biệt do mạng nguồn hay đích |
| **Giới hạn truy cập** | Firewall ICMP, proxy, VPN, chính sách bắt gói và quyền trên thiết bị | Giải thích kết quả `*`, permission denied và khác biệt đường đi |

Nếu thử bằng **hostname**, công cụ có thể phân giải thành IP khác theo DNS, thời điểm, địa điểm hoặc họ địa chỉ. Hãy ghi **IP mà lệnh thực tế đã chọn** và thử theo IP trực tiếp khi cần tách vấn đề phân giải tên. Địa chỉ trong các lệnh sau, chẳng hạn `10.20.8.15`, là địa chỉ ví dụ của một dịch vụ nội bộ giả lập.

Một phép đo duy nhất dễ bị ảnh hưởng bởi tải mạng tức thời hoặc ICMP rate limiting. Nên đo nhiều lần trong cùng khoảng xảy ra lỗi, ghi thời điểm bắt đầu và giữ nguyên máy nguồn, IP đích, giao thức, số probe, timeout khi so sánh.

## 5. Thực hành `ping` trên Linux và Windows

### 5.1. Linux

```bash
# 5 probe ICMPv4; hiện địa chỉ dạng số, không reverse DNS
ping -4 -n -c 5 -W 2 10.20.8.15

# Thử IPv6 nếu thực sự có địa chỉ và route IPv6
ping -6 -c 5 2001:db8::15

# Xem IP nguồn và route mà kernel chọn cho đích IPv4
ip route get 10.20.8.15
```

`-c 5` giới hạn số Echo Request; `-W 2` đặt thời gian chờ phản hồi (giây, trên triển khai Linux iputils phổ biến); `-4`/`-6` chọn họ địa chỉ; `-n` tránh tra tên từ IP nhận được. Linux `ping` thường chạy liên tục nếu không có `-c`.

### 5.2. Windows CMD hoặc PowerShell

```powershell
# 5 Echo Request, chờ tối đa 2000 mili giây cho từng phản hồi
ping -n 5 -w 2000 10.20.8.15

# Chọn họ địa chỉ, kiểm tra route và DNS khi cần
ping -4 app.internal.test
ping -6 app.internal.test
route print
ipconfig /all
```

Trên Windows, `-n 5` là **số lượng probe**, còn `-w 2000` là **timeout tính bằng mili giây**. Cùng một tên tùy máy có thể ưu tiên IPv6 hoặc IPv4; lỗi chỉ ở một họ địa chỉ dễ bị che nếu chỉ thử họ còn hoạt động.

### 5.3. Đọc ví dụ đầu ra đúng cách

**Kết quả giả lập trên Linux:**

```text
$ ping -4 -n -c 5 -W 2 10.20.8.15
64 bytes from 10.20.8.15: icmp_seq=1 ttl=57 time=17.3 ms
64 bytes from 10.20.8.15: icmp_seq=2 ttl=57 time=16.9 ms
64 bytes from 10.20.8.15: icmp_seq=4 ttl=57 time=34.8 ms
64 bytes from 10.20.8.15: icmp_seq=5 ttl=57 time=17.0 ms

--- 10.20.8.15 ping statistics ---
5 packets transmitted, 4 received, 20% packet loss
rtt min/avg/max/mdev = 16.900/21.500/34.800/7.684 ms
```

Quan sát được: **4 trong 5** probe đã nhận phản hồi; `icmp_seq=3` không có phản hồi trong thời gian chờ; một RTT 34,8 ms cao hơn các probe còn lại. **Chưa đủ** để nói “đường truyền mất 20% lưu lượng TCP” hoặc “router thứ ba hỏng”. Mẫu năm gói quá nhỏ để kết luận về tỷ lệ mất gói dài hạn; cần đo lặp, so với máy đối chứng và xác nhận qua kết nối ứng dụng.

Trong những môi trường đã cho phép ICMP, một chuỗi RTT ổn định gần baseline giúp loại bớt một số nghi vấn. Tuy nhiên RTT là **hai chiều**, và đường đi Echo Request/Echo Reply có thể bất đối xứng.

### 5.4. Đọc các thông báo không thành công

| Hiện tượng | Điều có thể xảy ra | Phép thử bổ sung |
|---|---|---|
| `Request timed out` hoặc không nhận Echo Reply | ICMP bị lọc/rate limit, mất gói, không có route chiều về, đích không hồi đáp | Kiểm tra route nguồn, probe TCP đúng port, trace và log hai đầu |
| `Destination host unreachable` | Máy nguồn hoặc router báo không tới được host; có thể liên quan ARP/NDP, route hoặc chính sách | Xem **địa chỉ bên gửi ICMP unreachable**, route và neighbor |
| `Network is unreachable` (Linux) | Kernel nguồn không có route khả dụng cho đích/họ địa chỉ được chọn | `ip route` / `ip -6 route`, VPN, interface |
| `Time to live exceeded` | Gói đã hết TTL/Hop Limit trước khi tới đích; có thể liên quan loop hoặc giới hạn TTL quá nhỏ | Kiểm tra router/route, thử truy vết có giới hạn số hop phù hợp |
| Có Echo Reply nhưng HTTPS lỗi | ICMP tới được đích; lỗi có thể ở TCP/443, TLS, HTTP hoặc chặng proxy/backend | `curl`, TCP connect, TLS và log ứng dụng |
| Mất gói chỉ khi test dồn dập | Có thể là ICMP rate limit hoặc mức ưu tiên xử lý ICMP | Giảm tốc độ thử, đối chiếu RTT/throughput ứng dụng, log thiết bị |

Phản hồi `Destination host unreachable` do **máy nguồn** tạo ra khác về ý nghĩa với thông báo do **gateway/router** trả về. Luôn đọc địa chỉ nguồn của thông báo trước khi suy luận.

## 6. Thực hành `traceroute` trên Linux/macOS

### 6.1. Truy vết theo IP, giới hạn thời gian và số probe

**Linux với triển khai `traceroute` thông dụng:**

```bash
# -n: in IP, không tra reverse DNS
# -q 3: 3 probe ở mỗi hop
# -w 2: thời gian chờ mỗi probe (giây)
# -m 20: giới hạn tối đa 20 hop
traceroute -n -q 3 -w 2 -m 20 10.20.8.15
```

Trên nhiều bản Linux, `traceroute` mặc định dùng **UDP tới các cổng đích cao**; macOS cũng thường dùng UDP. Cài đặt, mặc định và tùy chọn có thể khác theo phiên bản/hệ điều hành. Lệnh phải chạy ở chính máy hoặc vùng mạng bị ảnh hưởng để có ý nghĩa đối chứng.

### 6.2. So sánh UDP, ICMP và TCP khi được hỗ trợ

```bash
# Traceroute kiểu ICMP Echo: gần với ICMP được Windows tracert sử dụng
traceroute -I -n -q 2 -w 2 10.20.8.15

# Traceroute kiểu TCP SYN tới 443 trên Linux với bản traceroute hỗ trợ
traceroute -T -p 443 -n -q 2 -w 2 10.20.8.15
```

`-I`, `-T`, `-p` trong ví dụ dùng cú pháp của một số triển khai `traceroute` trên Linux; các mode có thể cần quyền phù hợp hoặc không được hỗ trợ trên bản cài đặt hiện có. Tra `traceroute --help` hoặc `man traceroute` của **máy đang dùng** khi gặp lỗi tham số.

Nếu UDP trace có nhiều dấu `*` nhưng TCP/443 tới đúng đích có phản hồi, đó có thể là sự khác biệt **chính sách với loại probe**, không phải “mạng lúc tốt lúc hỏng”. Traceroute bằng TCP vẫn chỉ cho biết thông tin đường đi/phản hồi; cần kiểm tra bắt tay dịch vụ, TLS và HTTP bằng công cụ ứng dụng để xác nhận chức năng.

### 6.3. Ví dụ đầu ra và cách đọc

**Dữ liệu minh họa, không phải đo thật:**

```text
$ traceroute -n -q 3 -w 2 -m 20 10.20.8.15
traceroute to 10.20.8.15 (10.20.8.15), 20 hops max
 1  10.10.0.1     0.9 ms   1.1 ms   1.0 ms
 2  172.16.1.1    3.8 ms   4.2 ms   4.0 ms
 3  *             *        *
 4  10.20.8.15   12.0 ms  12.6 ms  12.2 ms
```

Các cột số `1`, `2`, `3`, `4` là **giá trị TTL/Hop Limit của probe**, thường tương ứng khoảng cách theo hop trong mạng ổn định. Mỗi dòng có các phép đo RTT riêng biệt tới thiết bị **đã phản hồi probe ở TTL đó**. Ba dấu `*` ở hop 3 chỉ nói công cụ **không nhận được phản hồi phù hợp trước timeout**. Vì hop 4 vẫn trả lời, ít nhất những probe tới đích đã đi qua mạng; không có bằng chứng mọi gói bị chặn ở hop 3.

Trường hợp “hop 2 = 180 ms, hop 3 = 15 ms, đích = 18 ms” cũng **không chứng minh** liên kết tại hop 2 gây thêm 165 ms cho mọi lưu lượng. Router hop 2 có thể xử lý/giới hạn ICMP gửi tới CPU chậm trong khi vẫn chuyển tiếp datagram bình thường.

**Lưu ý:** traceroute cho biết IP của **interface phản hồi**; một hop có thể mang địa chỉ loopback, interface khác, thiết bị NAT hoặc không trả lời. Không suy vị trí địa lý hay “đường tải dữ liệu chính xác” chỉ từ tên/IP in ra.

### 6.4. Dấu unreachable trong traceroute

Một số triển khai `traceroute` hiển thị ký hiệu dạng `!H` (host unreachable), `!N` (network unreachable), `!X` (communication administratively prohibited) hoặc tương đương theo ICMP code. Đây là **thông điệp ICMP được một thiết bị gửi lại** và có thể gợi ý route/policy đang từ chối luồng thử.

Ví dụ `!X` ở hop 3 là manh mối để kiểm tra ACL/firewall của vùng đó, nhưng chưa xác nhận chính xác rule hoặc chặng tạo lỗi cho luồng HTTPS thật. Cần đối chiếu IP nguồn/đích, protocol, cổng, thời điểm và firewall log/counters.

## 7. Thực hành `tracert` trên Windows

```powershell
# Mặc định Windows dùng ICMP Echo, in cả tên DNS ngược khi có thể
tracert app.internal.test

# Tắt tra tên DNS ngược để dễ đọc IP; tối đa 20 hop; chờ 1500 ms
tracert -d -h 20 -w 1500 10.20.8.15

# Chọn IPv4 hoặc IPv6 cho hostname có nhiều bản ghi
tracert -4 -d app.internal.test
tracert -6 -d app.internal.test
```

**Phân biệt ý nghĩa tham số:** `-d` tránh reverse DNS cho từng hop, giảm nhiễu thời gian và tên; `-h` giới hạn hop; `-w` là thời gian chờ **mili giây**; `-4`/`-6` chọn họ địa chỉ. Windows `tracert` không có tùy chọn đổi sang probe TCP/443 như `traceroute -T` ở một số Linux.

**Đầu ra minh họa:**

```text
Tracing route to 10.20.8.15 over a maximum of 20 hops

  1     1 ms     1 ms     1 ms  10.10.0.1
  2     4 ms     4 ms     5 ms  172.16.1.1
  3     *        *        *     Request timed out.
  4    12 ms    13 ms    12 ms  10.20.8.15

Trace complete.
```

Kết luận phù hợp: **trong lần thử này**, ICMP Echo probe có TTL đủ lớn đã được đích phản hồi, dù thiết bị ở TTL 3 không cung cấp phản hồi theo timeout đã chọn. Không kết luận “hop 3 mất 100% gói dữ liệu”; đây là ba probe có TTL cố ý kết thúc tại hop đó, và phản hồi ICMP bị thiếu.

Khi Windows dùng VPN hoặc có nhiều interface, đối chiếu `route print`, `ipconfig /all` và tuyến mà hệ điều hành chọn. Kết quả `tracert` từ máy Windows ở mạng khác không thay thế đo trực tiếp từ máy gặp lỗi.

## 8. `tracepath`: lần theo hop và nhận biết Path MTU

`tracepath` trên Linux giúp xem đường đi và thường báo **Path MTU (PMTU)** ước lượng tới đích. Đây là kích thước lớn nhất của **gói IP** có thể đi qua đường hiện tại mà không cần phân mảnh theo cơ chế đang áp dụng. PMTU có thể nhỏ hơn MTU của card mạng do VPN, tunnel, PPPoE hoặc liên kết trung gian.

```bash
# Nếu bản Linux đã có công cụ tracepath
tracepath -n 10.20.8.15

# Hoặc quan sát đường IPv6 khi có kết nối IPv6
tracepath -6 -n 2001:db8::15
```

`tracepath` thường dựa vào probe UDP và thông tin ICMP lỗi, không đòi hỏi đặc quyền root trên Linux thông dụng. Một số máy chỉ có `traceroute` mà không có `tracepath`; không tự cài phần mềm vào máy sản xuất nếu chưa có quy trình cho phép.

**Ví dụ rút gọn minh họa (format thay đổi theo phiên bản):**

```text
 1?: [LOCALHOST]                      pmtu 1500
 1:  10.10.0.1                         1.1ms
 2:  172.16.1.1                        4.2ms
 3:  172.16.2.1                        7.1ms
 3:  172.16.2.1                        pmtu 1400
 4:  10.20.8.15                       12.0ms reached
     Resume: pmtu 1400
```

Điều có thể suy ra: đường quan sát báo PMTU **khoảng 1400 byte**; ứng dụng gửi gói IP vượt PMTU có thể cần phân mảnh (IPv4 nếu cho phép) hoặc điều chỉnh kích thước theo Path MTU Discovery. Nếu ICMP “Fragmentation Needed” (IPv4) hay “Packet Too Big” (IPv6) bị lọc, một số kết nối có thể **bị treo khi gửi payload lớn** dù các yêu cầu nhỏ thành công.

Không lấy kết quả PMTU làm nguyên nhân gốc ngay: cần kiểm tra kích thước thực tế, cấu hình tunnel, MSS/PMTUD, capture và tình trạng HTTPS khi gửi payload khác nhau.

### Thử MTU bằng ping trên Linux: chỉ là phép bổ trợ

Trên IPv4 với **header IP 20 byte và ICMP 8 byte** (không tính các IP option), payload Echo Request `1472` byte tạo một gói IP `1500` byte. `ping -M do` trên Linux yêu cầu không phân mảnh gói IPv4 của probe:

```bash
# Thử gói 1500 byte trên đường IPv4 (1472 + 8 ICMP + 20 IP)
ping -4 -c 3 -M do -s 1472 10.20.8.15

# Nếu đường có PMTU 1400: kích thước tương ứng 1372 byte payload
ping -4 -c 3 -M do -s 1372 10.20.8.15
```

Nếu cỡ lớn lỗi còn cỡ nhỏ hoạt động, đây là **manh mối** về MTU hoặc cơ chế xử lý gói lớn; ICMP policy/rate limit, đường không đối xứng và thiết bị trung gian vẫn có thể tác động. Không suy “PMTU chính xác = payload lớn nhất ping được + 28” trong mọi tình huống, đặc biệt khi có IP options, IPv6, tunnel hoặc thiết bị lọc ICMP. Không thay MTU giao diện chỉ dựa trên một lần ping.

## 9. Sơ đồ quyết định dùng công cụ

```mermaid
flowchart TD
    A["Xác nhận triệu chứng, nguồn, đích, IP, thời điểm"] --> B["Kiểm tra IP nguồn và route thực tế"]
    B --> C["Ping IP đích: có nhận Echo Reply?"]
    C -->|Có| D["Ghi RTT và mất gói ICMP"]
    C -->|Không| E["Chưa thể kết luận đường bị đứt"]
    D --> F["Truy vết hop theo probe phù hợp"]
    E --> F
    F --> G["So sánh traceroute / tracepath / tracert và đối chứng"]
    G --> H["Thử dịch vụ thật: TCP/UDP, TLS, HTTP"]
    H --> I["Đối chiếu log và capture tại chặng nghi vấn"]
    I --> J["Ghi bằng chứng, giả thuyết, bước xác minh"]
```

Quy trình không bắt buộc phải chạy tất cả lệnh. Nếu HTTP trả `502` kèm request ID, ưu tiên log proxy/upstream. Nếu máy không có route tới mạng đích, kiểm tra routing trước khi chạy hàng trăm probe.

## 10. Những bẫy đọc kết quả thường gặp

| Quan sát | Kết luận sai thường gặp | Cách suy luận đúng |
|---|---|---|
| `ping` đích timeout | “Server đã chết” | Chỉ biết không nhận Echo Reply đúng hạn; thử TCP/UDP của dịch vụ và đối chứng |
| Hop 3 trong trace là `* * *`, hop 4 trả lời | “Mạng bị đứt ở hop 3” | Dòng 3 không gửi ICMP phù hợp/đúng hạn; các probe tới hop 4 vẫn nhận phản hồi |
| Hop 2 RTT 250 ms, đích RTT 20 ms | “Hop 2 thêm 230 ms vào đường truyền” | Router có thể xử lý ICMP chậm; so RTT từ hop sau và đích |
| Chỉ traceroute UDP thất bại, TCP/443 trace tới đích | “Mạng chập chờn” | Chính sách có thể đối xử UDP và TCP khác nhau |
| `tracert` kết thúc ở firewall nhưng curl HTTPS OK | “Firewall chặn ứng dụng” | Firewall có thể chặn ICMP Echo/Time Exceeded nhưng cho phép TCP/443 |
| Ping IPv4 OK, tên miền trong trình duyệt vẫn lỗi | “DNS và ứng dụng đều ổn” | Kiểm tra A/AAAA, IPv6, DNS cache, proxy, TCP/TLS/HTTP |
| Chỉ một hop báo loss, các hop sau và đích không mất | “Liên kết sau hop đó đang mất gói” | Thường là router giảm ưu tiên/rate limit phản hồi ICMP tới chính nó |
| Đích báo packet loss lặp lại từ nhiều nguồn | “Chắc chắn lỗi router ngay trước đích” | Cần kiểm tra đường hai chiều, đích, tải, policy, capture và log |

### 10.1. Các phép đo có thể khác nhau dù “cùng một đích”

- **Load balancing/ECMP:** đường đi có thể chọn theo bộ năm tuple (IP nguồn/đích, cổng nguồn/đích, giao thức) hoặc dữ liệu khác; các probe mặc định của traceroute có thể thay đổi cổng và nhận những đường khác nhau.
- **Đường đi bất đối xứng:** Time Exceeded đi về theo route khác; RTT và việc mất phản hồi phụ thuộc cả đường về.
- **NAT/proxy/VPN:** traceroute có thể thấy IP tunnel, gateway, địa chỉ trung gian hoặc không nhìn thấy các hop bên trong tunnel.
- **MPLS/tunnel và thiết bị trung gian:** một số hop vật lý không hiển thị như bạn kỳ vọng; số dòng không phải số thiết bị thật trên tuyến.
- **DNS/CDN:** cùng hostname có thể trả IP khác nhau tại các nguồn và thời điểm; so sánh hai trace cần chốt cùng IP đích.
- **Control plane so với forwarding plane:** router có thể chuyển gói ứng dụng bình thường nhưng trả ICMP chậm, ít hoặc không trả.

Một hop `*` xuất hiện **liên tục** trong khi đích cũng thất bại là lý do để điều tra vùng đó và các hop trước/sau; tự nó vẫn chưa xác định được thiết bị nào gây mất gói.

## 11. Kịch bản thực hành: thu hẹp lỗi truy cập qua VLAN

**Bối cảnh giả lập:** Nhân viên tại văn phòng A dùng mạng `10.10.0.0/24`, gateway `10.10.0.1`. Dịch vụ nội bộ `https://app.internal.test` được phân giải thành `10.20.8.15`, sử dụng TCP/443. Người dùng báo ứng dụng timeout từ VLAN 20 nhưng mạng quản trị truy cập được.

### Bước 1 — Chốt thông tin nguồn và đích

```bash
# Linux: lấy route và địa chỉ nguồn sẽ sử dụng
ip route get 10.20.8.15

# Truy vấn tên miền để đối chiếu IP, nếu có công cụ dig
dig +short app.internal.test A
dig +short app.internal.test AAAA
```

**Kết quả giả lập:**

```text
10.20.8.15 via 10.10.0.1 dev eth0 src 10.10.0.25
10.20.8.15
```

Ghi nhận **máy nguồn** `10.10.0.25`, **đích** `10.20.8.15`, **gateway dự kiến** `10.10.0.1` và thời điểm. Route tồn tại **không chứng minh** gói đã tới đích.

### Bước 2 — Thử ping và truy vết

```bash
ping -4 -n -c 4 -W 2 10.20.8.15
traceroute -n -q 2 -w 2 -m 15 10.20.8.15
traceroute -T -p 443 -n -q 2 -w 2 -m 15 10.20.8.15
```

**Giả sử** ping không nhận Echo Reply và traceroute UDP trả `*` sau hop 2, nhưng traceroute TCP/443 trả phản hồi từ firewall ở hop 3 với dấu liên quan policy. Khi đó:

- **Quan sát:** đường probe ICMP/UDP và TCP/443 có kết quả khác nhau; với loại probe TCP được chọn, có thiết bị ở hop 3 trả thông tin chính sách.
- **Giả thuyết:** ACL/firewall phân biệt loại giao thức hoặc mạng nguồn; cũng có thể có route/policy khác ở vùng đó.
- **Chưa chứng minh:** ứng dụng thực sự bị chặn bởi chính firewall đó hoặc rule nào.

### Bước 3 — Kiểm tra dịch vụ thật

```bash
# Dùng hostname để giữ đúng SNI và HTTP Host khi kết nối
curl -v --connect-timeout 5 --max-time 15 \
  https://app.internal.test/health
```

Nếu `curl` báo **TCP connection timed out**, cần đối chiếu SYN và SYN-ACK trên đúng đường dịch vụ. Nếu `curl` trả `HTTP 403`, kết nối đã tới một thành phần HTTP và trọng tâm chuyển sang chính sách truy cập/WAF/xác thực. Nếu TLS lỗi chứng chỉ, xem SNI, SAN và CA. Không dùng `ping` hoặc `traceroute` để kết luận thay cho các bước này.

### Bước 4 — Thu bằng chứng đối chứng

Nhờ nhóm quản trị kiểm tra cùng IP/port từ **VLAN đang hoạt động**, cùng thời điểm; so sánh firewall log khớp `10.10.0.25 → 10.20.8.15 TCP/443` và capture phía đích (nếu có quyền). Nếu firewall log hiển thị rule deny khớp chính xác luồng và capture chứng minh SYN không tới server, có cơ sở điều chỉnh rule theo quy trình thay đổi. Nếu SYN tới server và SYN-ACK rời server nhưng máy khách không thấy, ưu tiên đường về/NAT/ACL thay vì chỉ nhìn route chiều đi.

### Bước 5 — Đóng vòng xác minh

Sau khi có thay đổi được phê duyệt, lặp lại phép đo trên đúng máy nguồn và kiểm tra **HTTPS hoàn thành yêu cầu nghiệp vụ**, đồng thời ghi timestamp, HTTP status, RTT và log. `traceroute` đẹp hơn trước nhưng ứng dụng còn timeout vẫn **chưa** được xem là giải quyết.

## 12. Kịch bản thực hành: ping được nhưng tải dữ liệu lớn bị treo

**Bối cảnh giả lập:** Người dùng qua VPN mở được trang nhỏ, còn upload hoặc tải bản ghi lớn bị treo. `ping -c 4` ổn định khoảng 25 ms; `tracepath` báo PMTU 1400 ở một chặng tunnel.

Quy trình:

1. Ghi loại VPN, IP nguồn, IP đích, IPv4/IPv6, thời điểm và kích thước payload gây lỗi.
2. Chạy `tracepath -n IP_ĐÍCH`; quan sát mọi thông báo `pmtu` và hop tương ứng.
3. Thử probe IPv4 có DF với `ping -M do` ở các kích thước hợp lý, nhưng **không lấy ping làm xác nhận cuối cùng**.
4. So sánh truyền payload nhỏ/lớn của **ứng dụng thật**, capture ICMP “Fragmentation Needed”/“Packet Too Big”, SYN/SYN-ACK, MSS TCP, retransmission.
5. Xác minh chính sách ICMP cần cho PMTUD, MTU tunnel hoặc MSS clamping với nhóm quản trị. Chỉ đề xuất chỉnh cấu hình khi đã đối chiếu bằng chứng và dự kiến tác động.

**Điểm học:** Thăm dò đường đi có thể gợi ý vấn đề PMTU, nhưng mức độ ảnh hưởng thực tế phải được chứng minh qua traffic ứng dụng và log/capture, không suy từ một dòng `pmtu`.

## 13. Mẫu ghi nhận sự cố và ví dụ điền

Dùng biểu mẫu này để người tiếp nhận ca tiếp theo có thể **lặp lại phép thử**:

| Trường | Ví dụ |
|---|---|
| Ticket / thời điểm / múi giờ | INC-123 / 2026-12-08 09:15 GMT+7 (giả lập) |
| Nguồn / mạng | `10.10.0.25` / VLAN 20 / VPN tắt |
| Đích / dịch vụ | `app.internal.test` → `10.20.8.15` / TCP 443 |
| Triệu chứng | Người dùng không mở được `/health`, client timeout |
| Công cụ + tham số | `ping -4 -n -c 4 -W 2`; `traceroute -T -p 443 -n -q 2 -w 2` |
| Kết quả thực đo | Ping không nhận Echo Reply; TCP trace có ICMP policy ở hop 3 |
| Đối chứng | Mạng quản trị `10.30.0.25` curl HTTPS thành công |
| Đã loại trừ / chưa loại trừ | DNS trả IP dự kiến; chưa loại trừ ACL, route chiều về, listener |
| Bước tiếp theo | Lấy log rule/counter trên firewall tại 09:15 và capture tại server |

Nên lưu bản kết quả đầy đủ cùng timestamp, giao diện nguồn, hostname/IP đã chọn và phương pháp thử. Khi chia sẻ trace ra ngoài nhóm vận hành, che IP nội bộ, thông tin nhận dạng và dữ liệu nhạy cảm theo quy định tổ chức.

## 14. Bài tập tự kiểm tra (có lời giải)

**Bài 1.** `ping` tới `10.20.8.15` mất 100% Echo Reply, nhưng `curl https://app.internal.test/health` trả `200` ổn định. Có thể nói “mạng đứt” không?

*Đáp án:* Không. Kết nối HTTPS đã hoạt động; ICMP Echo có thể bị lọc hoặc không được server trả lời. Kiểm tra kết quả tại tầng dịch vụ, phân biệt ICMP với TCP/TLS/HTTP.

**Bài 2.** `traceroute` hiển thị hop 3 là `* * *`, hop 4/5 phản hồi khoảng 15–20 ms. Có nên sửa router hop 3 ngay?

*Đáp án:* Không. Các gói probe với TTL lớn hơn vẫn đi tới hop sau. Hop 3 có thể không tạo hoặc không gửi phản hồi ICMP đúng hạn. Chỉ điều tra tiếp nếu đích hoặc dịch vụ có lỗi thực, đối chiếu loại probe, nguồn khác và log.

**Bài 3.** Dùng `tracert` từ Windows không tới đích, nhưng `traceroute -T -p 443` từ Linux khác mạng lại tới. Có thể kết luận sự cố đã hết?

*Đáp án:* Chưa. Khác máy nguồn, khác mạng, khác giao thức probe. Cần thử từ đúng máy Windows bị lỗi, so sánh cùng IP đích và kiểm tra TCP/443, TLS, HTTP tại đó; đường tới hai nguồn có thể khác nhau.

**Bài 4.** Hop 2 đo 190 ms còn đích đo 22 ms. Độ trễ tăng có chắc do hop 2 không?

*Đáp án:* Không. RTT tới router hop 2 phụ thuộc khả năng phản hồi ICMP của router; nếu các hop sau thấp và ổn định thì chưa có bằng chứng nó làm chậm lưu lượng transit. So sánh RTT cuối đường, lặp phép thử và đo ứng dụng.

**Bài 5.** `tracepath` báo PMTU 1400, ping IPv4 payload 1472 byte với DF thất bại nhưng payload 1372 byte thành công. Có thể chỉnh MTU mọi máy xuống 1400 không?

*Đáp án:* Không đủ căn cứ. Đây là tín hiệu phù hợp với giới hạn 1400 byte ở một đường IPv4 không có IP options, nhưng vẫn phải kiểm tra tunnel, PMTUD, kết quả lặp lại, ICMP policy, MSS và vấn đề tải dữ liệu thật. Phạm vi thay đổi cần được xác định và xác minh trước.

## 15. Checklist sử dụng an toàn và kết luận

- [ ] Đã mô tả lỗi thực tế, thời điểm, nhóm bị ảnh hưởng và dịch vụ cần kiểm tra.
- [ ] Đã xác nhận IP nguồn, IP đích **thực sự được chọn**, IPv4/IPv6, route/VPN.
- [ ] Đã dùng `ping` để đo ICMP Echo và hiểu RTT/loss chỉ áp dụng cho phép thử.
- [ ] Đã dùng `traceroute`, `tracepath` hoặc `tracert` với timeout, hop limit và loại probe phù hợp.
- [ ] Không đồng nhất `*`, ICMP rate limit hay RTT của một router với mất gói của luồng ứng dụng.
- [ ] Đã so sánh đối chứng theo mạng nguồn, giao thức, port và cùng thời gian.
- [ ] Đã kiểm tra đúng **TCP/UDP, TLS, HTTP** khi cần, thay vì kết luận từ ICMP.
- [ ] Nếu nghi lỗi PMTU, đã đo với payload phù hợp và kiểm chứng qua ứng dụng.
- [ ] Có log/capture và thông tin rule/route ở chặng nghi vấn trước mọi đề xuất thay đổi.
- [ ] Đã lưu lệnh, kết quả, giả thuyết, điều chưa biết và cách xác nhận sau khắc phục.

**Ghi nhớ:** `ping` trả lời câu hỏi “probe ICMP này có được hồi đáp không?”, `traceroute`/`tracert` trả lời “những hop nào có phản hồi với probe TTL tăng dần?”, còn `tracepath` bổ sung quan sát về đường đi và khả năng giới hạn PMTU. Chẩn đoán đáng tin cậy phải nối các kết quả đó với **dịch vụ thật, đối chứng và log/capture** để xác định nơi cần hành động.
