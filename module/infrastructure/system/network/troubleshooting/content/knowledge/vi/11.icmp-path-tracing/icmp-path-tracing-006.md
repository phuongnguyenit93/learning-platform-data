# Đánh giá giới hạn tốc độ ICMP và mức ưu tiên phản hồi của router

## 1. Vì sao một hop “mất 80% gói” nhưng ứng dụng vẫn chạy bình thường?

Khi chạy `traceroute` hoặc `mtr`, bạn có thể thấy một router trung gian không phản hồi 8/10 lần thăm dò, trong khi các hop phía sau và máy đích đều phản hồi bình thường. Một kết luận vội là “router này làm rơi 80% lưu lượng”. Thực tế, **việc router không gửi trả ICMP do chính nó tạo ra không đồng nghĩa router đã làm rơi gói người dùng mà nó chuyển tiếp**.

Ví dụ giả định:

~~~text
Host: app.example.test (198.51.100.20)
                           Loss%   Snt   Last   Avg   Best   Wrst
 1. 192.0.2.1                0.0%    50    1.0   1.2    0.8    2.5
 2. 203.0.113.1             76.0%    50    4.2  45.1    3.3  300.0
 3. 203.0.113.9              0.0%    50    8.0   8.4    7.5   10.6
 4. 198.51.100.20           0.0%    50   10.3  10.5    9.2   13.0
~~~

Router hop 2 có thể **giới hạn tốc độ (rate limit)** hoặc xếp mức ưu tiên thấp cho ICMP do router tạo ra; hop 3 và đích vẫn nhận đủ các gói thăm dò dành riêng cho chúng. Cột `Loss%` của hop 2 ở đây là **tỷ lệ phản hồi ICMP từ hop 2 không được máy đo nhận**, không phải phép đo trực tiếp số gói dữ liệu đi xuyên qua hop 2.

Trong module **NETWORK_TROUBLESHOOTING**, người học cần dùng phép đo, log và phân tích đường đi để khoanh vùng nguyên nhân, không chỉnh firewall hoặc thay route chỉ vì thấy dấu sao trong traceroute. Bài học ở chương **ICMP và đường đi** hướng dẫn đọc tín hiệu rate-limit và ưu tiên xử lý ICMP của router, rồi kiểm tra bằng các phép đo độc lập.

### Mục tiêu học tập

- Phân biệt **control plane** và **forwarding/data plane**, đặc biệt với gói ICMP dành cho router và gói được router chuyển tiếp.
- Giải thích cách `ping`, `traceroute`, `mtr`, `pathping` tạo phép đo và vì sao chúng có thể khác lưu lượng TCP/HTTPS thực tế.
- Nhận diện dấu hiệu **ICMP rate limiting**, **Control Plane Policing (CoPP)**, ưu tiên CPU thấp, lọc ICMP và khác biệt đường đi khứ hồi.
- Đọc cột `Loss%`, `Last`, `Avg`, `Best`, `Wrst` một cách thận trọng, kể cả trường hợp các hop có kết quả mâu thuẫn.
- Xây dựng quy trình xác minh với đích cuối, ứng dụng thật, log router/switch và capture đúng điểm đo.
- Nêu giới hạn kết luận, tránh gây tải bằng việc gửi ICMP dồn dập vào mạng sản xuất.

> Các hostname và IP minh họa thuộc `example.test`, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` hoặc `2001:db8::/32`. Chúng dùng để giảng giải cú pháp, không phải máy chủ thử tải. Chỉ đo trên mạng/thiết bị được phép, dùng tốc độ thăm dò thấp và giới hạn số mẫu.

## 2. Hai loại công việc khác nhau bên trong router

### 2.1. Chuyển tiếp một gói thông thường

Một router nhận gói IPv4 có TTL còn hợp lệ, tìm tuyến ra, áp dụng chính sách ACL/QoS và chuyển tiếp qua cổng đích. Với thiết bị hiện đại, phần lớn công việc chuyển tiếp có thể được xử lý bằng **phần cứng forwarding/ASIC** hoặc đường xử lý tối ưu.

Ví dụ: gói TCP/443 từ client tới server đi qua router với TTL lớn hơn 1. Nếu router không cần xử lý đặc biệt, gói được chuyển tiếp mà không cần CPU điều khiển tạo ra một phản hồi ICMP.

### 2.2. Tạo phản hồi ICMP từ chính router

Những tình huống dưới đây có thể đòi hỏi router **xử lý gói ngoại lệ (exception/punt)** hoặc tạo thông báo ở control plane:

- **ICMP Echo Request** gửi đến địa chỉ IP của router: thiết bị tự tạo **Echo Reply** nếu chính sách cho phép.
- Gói được định tuyến tới đích xa nhưng **TTL/hop limit hết** tại router: router có thể tạo **ICMP Time Exceeded**.
- Router gặp tình huống không thể chuyển tiếp theo các điều kiện nhất định: có thể tạo **Destination Unreachable** hoặc mã liên quan.
- Một số chức năng giao thức và điều khiển khác cần tài nguyên CPU/queue riêng.

Việc phát phản hồi này có thể bị **policing, rate limiting, giới hạn CPU, lọc security policy** hoặc mức ưu tiên xử lý thấp hơn công việc chuyển tiếp bình thường.

~~~mermaid
flowchart LR
    C["Client gửi gói tới server"] --> R{"Router nhận gói"}
    R -->|"TTL còn; tuyến/policy hợp lệ"| D["Forwarding/data plane<br/>chuyển tiếp gói"]
    R -->|"TTL hết hoặc gói dành cho router"| E["Exception/control plane<br/>tạo phản hồi ICMP nếu được phép"]
    E --> P{"CoPP / rate limit / ưu tiên?"}
    P -->|"Được xử lý"| I["ICMP Time Exceeded<br/>hoặc Echo Reply"]
    P -->|"Bị giới hạn/chặn"| X["Không nhận được phản hồi thăm dò"]
    D --> S["Hop tiếp theo / máy đích"]
~~~

**Điểm cốt lõi:** một router có thể chuyển tiếp các gói TCP và cả các gói thăm dò dành cho hop sau **bình thường**, nhưng chỉ gửi trả một phần các gói ICMP Time Exceeded hoặc Echo Reply mà nó phải tự tạo.

Sơ đồ giản lược: cách triển khai control plane, ASIC, queue và cơ chế punt phụ thuộc model/router OS. Một số thiết bị tạo phản hồi ICMP trong phần cứng, một số chuyển lên CPU hoặc có giới hạn ở nhiều lớp. Đừng cho rằng mọi router đều xử lý bằng một kiến trúc duy nhất.

### 2.3. CoPP và rate limit bảo vệ gì?

**Control Plane Policing (CoPP)** và các cơ chế bảo vệ control plane hạn chế lưu lượng đến CPU/route processor. Ngoài chống lạm dụng, chúng giúp giữ tài nguyên cho giao thức định tuyến, quản lý và các chức năng thiết yếu. Có thể áp dụng:

- Giới hạn **gói/giây** hoặc **bit/giây** đối với gói đến CPU.
- Giới hạn theo loại thông điệp ICMP, interface, VRF, nguồn hoặc nhóm class.
- Cơ chế **token bucket** cho phép một đợt burst ngắn rồi giảm mức phản hồi.
- Ưu tiên thấp cho việc tạo Echo Reply hoặc Time Exceeded so với tác vụ điều khiển quan trọng.
- Chính sách không trả lời hoặc giới hạn phản hồi đối với mạng nguồn không tin cậy.

Bộ giới hạn có thể áp dụng trên **đường vào CPU**, **đường tạo thông điệp ra**, hoặc cả hai; người đo chỉ thấy hiệu ứng đầu cuối là ít phản hồi. Nếu không có quyền đọc cấu hình/counter, chỉ có thể ghi “**phù hợp với giả thuyết ICMP rate limiting**”, chưa thể khẳng định CoPP chính là nguyên nhân.

### 2.4. Vì sao gửi quá nhiều ping có thể làm kết quả xấu hơn?

Khi số yêu cầu vượt tốc độ router dành cho ICMP, router có thể bỏ bớt hoặc trì hoãn **phản hồi dành cho công cụ đo**, khiến `ping` hoặc `mtr` hiển thị loss/RTT cao. Điều này không chứng minh router có khả năng xử lý lưu lượng chuyển tiếp thấp; có thể bạn đang đo **giới hạn của cơ chế bảo vệ**.

Vì vậy, mặc định dùng tốc độ thăm dò thấp, thời lượng vừa đủ và không chạy `ping -f`, script gửi gói ồ ạt hay nhiều phiên traceroute đồng thời lên thiết bị sản xuất. **Cố ý tăng tốc độ để vượt ngưỡng** là một phép kiểm thử tải có rủi ro, chỉ thực hiện trong lab hoặc theo quy trình đã phê duyệt.

## 3. ICMP, TTL và cách traceroute xác định hop

### 3.1. Gói TTL/hop limit giảm như thế nào?

Trong IPv4, trường **TTL** giảm khi gói đi qua một router; với IPv6 là **Hop Limit**. Khi gói đến router mà không thể tiếp tục chuyển tiếp vì TTL/hop limit đã hết, router có thể gửi thông điệp **Time Exceeded** ngược về nguồn.

`traceroute` khai thác đặc điểm này:

1. Gửi các gói thăm dò có TTL = 1 để kích hoạt phản hồi từ hop gần nhất.
2. Tăng TTL lên 2, 3, 4, ... để khám phá các hop tiếp theo.
3. Dừng khi nhận tín hiệu cho thấy đã tới đích hoặc đạt giới hạn hop/thời gian.
4. Đo RTT tới **thiết bị gửi phản hồi** cho từng TTL.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R1 as Router 1
    participant R2 as Router 2
    participant S as Server
    C->>R1: Probe TTL=1
    R1-->>C: ICMP Time Exceeded (nếu cho phép)
    C->>R1: Probe TTL=2
    R1->>R2: Forward TTL còn hợp lệ
    R2-->>C: ICMP Time Exceeded (nếu cho phép)
    C->>R1: Probe TTL đủ tới đích
    R1->>R2: Forward
    R2->>S: Forward
    S-->>C: Phản hồi theo kiểu probe
~~~

Cũng cần biết: gói thăm dò tới hop 3 **khác gói thăm dò tới hop 2**. Nếu hop 2 không trả lời gói với TTL=2, nó vẫn có thể chuyển tiếp gói với TTL=3 mà không gặp vấn đề.

### 3.2. Các kiểu thăm dò không tương đương

| Công cụ/kiểu probe | Cách hoạt động chính | Điều cần cẩn trọng |
| --- | --- | --- |
| `ping` đến IP router | ICMP Echo Request → Echo Reply từ router | Đo khả năng router trả lời gói gửi **cho router**, không trực tiếp đo forwarding qua nó |
| `ping` đến đích | ICMP Echo Request → Echo Reply từ đích | Đo khả năng nhận ICMP end-to-end; đích có thể chặn ICMP dù TCP tốt |
| `traceroute` UDP (phổ biến trên Unix) | Probe UDP với TTL tăng; hop trung gian có thể trả ICMP Time Exceeded, đích thường trả ICMP Port Unreachable | Firewall/ACL có thể đối xử với UDP khác TCP/443 |
| `traceroute -I` | ICMP Echo probe với TTL tăng | Router và đích có thể lọc/ưu tiên ICMP khác |
| `traceroute -T -p 443` | TCP probe hướng tới cổng 443 với TTL tăng | Trên nhiều mạng gần với đường TCP dịch vụ hơn, nhưng vẫn chịu cơ chế TTL-expired và xử lý phản hồi khác |
| `tracert` trên Windows | Thông thường dùng ICMP Echo Request và TTL tăng | Không giống UDP traceroute mặc định của nhiều bản Linux |
| `mtr` | Gửi probe lặp lại và tổng hợp theo từng hop | Loss tại hop trung gian không tự chỉ ra mức mất gói forwarding |
| `pathping` | Kết hợp xác định đường đi và gửi ICMP nhiều lần | Vẫn có cùng bẫy ICMP được xử lý ưu tiên thấp ở router |

**Phản hồi đích phụ thuộc loại probe**. Với TCP traceroute, có thể có SYN-ACK hoặc RST từ đích tùy cổng và firewall. Với UDP traceroute, ICMP Port Unreachable thường báo đã đến host nếu port UDP không được mở. Một dấu sao có thể chỉ router **không phát hoặc phản hồi chưa tới nguồn**, không nhất thiết mất đường truyền.

### 3.3. ICMP message types có ý nghĩa khi phân tích capture

| Sự kiện | IPv4 ICMP | IPv6 ICMPv6 | Ghi chú |
| --- | --- | --- | --- |
| Echo Request | Type 8 | Type 128 | Gửi thăm dò tới đích |
| Echo Reply | Type 0 | Type 129 | Phản hồi nếu được phép |
| Time Exceeded | Type 11 | Type 3 | Truy vết hop với TTL/hop limit |
| Destination Unreachable | Type 3 | Type 1 | Nhiều mã con với ý nghĩa khác nhau |
| Packet Too Big | IPv4 thường dùng Destination Unreachable code 4 (“fragmentation needed”) | Type 2 | Thiết yếu đối với Path MTU Discovery; không nên lọc vô điều kiện |

**Không xem mọi ICMP là “ping”.** Bên cạnh Echo, các thông điệp lỗi ICMP (nhất là Packet Too Big/Fragmentation Needed) là một phần hoạt động bình thường của IP. Việc cấu hình chặn toàn bộ ICMP có thể gây lỗi PMTUD, làm kết nối TCP/TLS bị treo với payload lớn dù ping nhỏ vẫn thành công.

## 4. Cách đọc số liệu ping, traceroute và mtr

### 4.1. Những đại lượng thực sự đang được tính

Với một tập thăm dò đến đúng đối tượng quan sát:

\[
\text{Loss}_\text{probe}(\%) =
\frac{N_\text{gửi}-N_\text{phản hồi nhận}}{N_\text{gửi}}\times100
\]

Công thức chỉ đo **tỷ lệ không nhận phản hồi cho các probe đó**. Nếu probe hỏi hop trung gian, kết quả còn phụ thuộc việc hop **tạo và gửi phản hồi**. Nếu probe tới máy đích, kết quả còn phụ thuộc chính sách ICMP của máy đích và đường về.

Các cột thường gặp trong báo cáo `mtr`:

| Trường | Ý nghĩa cơ bản | Không được suy ra |
| --- | --- | --- |
| `Loss%` | Phần trăm probe tới hop đó không có phản hồi trong mẫu | Tỷ lệ mất gói của mọi luồng qua hop đó |
| `Snt` | Số probe gửi tới hop ở cửa sổ đo | Không đồng nghĩa số gói ứng dụng |
| `Last` | RTT của phản hồi cuối nhận được | Không nhất thiết là độ trễ của gói xuyên qua router |
| `Avg` | Trung bình RTT các phản hồi nhận được | Có thể sai lệch nếu phản hồi chậm bị mất/giới hạn |
| `Best` / `Wrst` | RTT nhỏ nhất/lớn nhất trong số phản hồi nhận được | Không thể quy một giá trị lớn cho congestion data plane |
| `StDev` (nếu có) | Độ phân tán RTT phản hồi | Không thay thế đo jitter end-to-end của ứng dụng |

Khi `Loss%` cao, các thống kê RTT được tính từ **những gói đã trả lời**. Vì vậy RTT trung bình của một hop có rate limiting có thể không đại diện cho thời gian xử lý forwarding. Nếu ít mẫu, giá trị loss có biến động thống kê lớn; 0/30 phản hồi mất **không chứng minh** tỷ lệ mất thật sự bằng 0 trong mọi thời điểm.

### 4.2. Mẫu “hop giữa mất nhiều, đích không mất”

~~~text
Hop                 Loss% Snt  Avg
1  Gateway LAN        0.0   50    1 ms
2  Router transit    72.0   50  120 ms
3  Router transit     0.0   50   12 ms
4  Server             0.0   50   15 ms
~~~

**Giải thích hợp lý:** router hop 2 trả ICMP Time Exceeded chậm hoặc giới hạn số phản hồi; probe TTL lớn hơn đi xuyên qua router vẫn được chuyển tiếp. Không có đủ bằng chứng từ bảng này để kết luận hop 2 làm mất 72% lưu lượng đi tới đích.

**Cần kiểm tra:** ping máy đích và TCP/443 trong cùng cửa sổ; xem counter forwarding, drops/interface errors, CoPP nếu có quyền. Nếu đích và ứng dụng vẫn bình thường, hop 2 thường không phải ưu tiên xử lý sự cố.

### 4.3. Mẫu “RTT hop giữa tăng vọt, đích vẫn thấp”

~~~text
Hop                 Avg RTT     Worst RTT
1  Gateway LAN          1 ms           3 ms
2  Router transit     250 ms         800 ms
3  Router transit      12 ms          17 ms
4  Server              15 ms          21 ms
~~~

**Không thể** nói “hop 2 làm cộng thêm 250 ms vào tuyến” vì gói của hop 3 và máy đích không chịu độ trễ đó. Router hop 2 có thể chậm **khi tự tạo ICMP** nhưng chuyển tiếp các gói TTL còn hợp lệ bằng đường xử lý khác.

RTT các hop đo **đến nguồn gửi phản hồi và chiều quay về của chính phản hồi đó**, không phải một chuỗi thời gian chờ cộng dồn chính xác. Đường về của từng router có thể khác nhau; địa chỉ nguồn gửi ICMP có thể thuộc một interface khác với interface nhận gói.

### 4.4. Mẫu “mất gói kéo dài tới đích”

~~~text
Hop                 Loss% Snt  Avg
1  Gateway LAN        0.0   50    1 ms
2  Router transit     0.0   50    7 ms
3  Router transit    14.0   50   12 ms
4  Router transit    12.0   50   14 ms
5  Server            12.0   50   20 ms
~~~

**Đáng điều tra**, nhất là nếu ICMP đến đích và yêu cầu TCP thật cũng giảm chất lượng cùng thời điểm. Tuy nhiên **không chỉ từ bảng này xác định chắc chắn lỗi nằm ngay hop 3**: các probe tới từng hop vẫn nhận phản hồi do những thiết bị khác nhau tự tạo; có thể có ECMP, route bất đối xứng, bộ lọc hoặc loss trên đường trả lời.

Bước tiếp theo là đo từ điểm khác, so log/counter trên các ranh giới và đối chiếu với **lưu lượng dịch vụ**. Phát biểu đúng hơn: “có dấu hiệu loss end-to-end, vùng cần điều tra bắt đầu quanh ranh giới sau hop đã quan sát tốt và trước máy đích”, kèm điều kiện của phép thử.

### 4.5. Mẫu “đích không ping được nhưng HTTPS dùng được”

Nếu ping tới máy đích timeout 100%, trong khi TCP/443 bắt tay nhanh và HTTP 200, có thể đích hoặc firewall **không trả Echo Reply**. Lúc đó không gọi “mất 100% mạng”. Lưu lượng khác loại bị xử lý theo chính sách khác; xác minh đúng endpoint và đường TCP/TLS/HTTP.

## 5. Các lệnh đo cơ bản: Windows, Linux và macOS

### 5.1. Windows: ping, tracert, pathping và TCP

Trên Windows PowerShell/Command Prompt:

~~~powershell
# Đo ICMP Echo tới đích: 30 probe mặc định theo nhịp ping của Windows
ping -n 30 198.51.100.20

# Xác định đường đi, tránh chờ DNS reverse lookup ở từng hop
tracert -d -h 20 -w 1000 198.51.100.20

# Thống kê theo hop bằng ICMP, giới hạn mỗi hop 25 query
pathping -n -q 25 198.51.100.20

# Thử TCP đúng dịch vụ; kết quả khác ICMP
Test-NetConnection -ComputerName app.example.test -Port 443
~~~

`-w 1000` trên Windows `tracert` là thời gian chờ phản hồi tính theo mili giây. `pathping` có thể mất nhiều thời gian vì cần gửi nhiều probe; thông số hiển thị thay đổi theo phiên bản. Dù hiển thị “loss tại router”, **nó vẫn dựa vào phản hồi ICMP của router** nên phải diễn giải thận trọng.

`Test-NetConnection` chỉ chứng minh khả năng thiết lập TCP đến địa chỉ/cổng thử trong điều kiện hiện tại. Kết nối TCP thành công chưa chứng minh TLS, HTTP hoặc chức năng ứng dụng đã thành công.

### 5.2. Linux: ping, traceroute và mtr

~~~bash
# Nhịp ping thường 1 giây/probe, tối đa 30 probe
ping -n -c 30 -i 1 198.51.100.20

# Xem hop bằng probe ICMP; công cụ và quyền tùy bản Linux
traceroute -n -I 198.51.100.20

# Probe TCP tới cổng 443 nếu traceroute hỗ trợ chế độ TCP
traceroute -n -T -p 443 198.51.100.20

# MTR dạng báo cáo, 30 chu kỳ, khoảng 1 giây
mtr -n -r -w -c 30 -i 1 198.51.100.20

# MTR TCP probe tới cổng 443 (nếu phiên bản cho phép)
mtr -n -r -w -c 30 -i 1 -T -P 443 198.51.100.20
~~~

`mtr`/`traceroute` có thể chưa được cài và một số chế độ probe cần quyền đặc biệt. Kiểm tra tài liệu và `--help` của phiên bản tại chỗ; không chạy cài đặt phần mềm hoặc thay chính sách trên máy sản xuất chỉ để có một lệnh.

**Sự khác nhau giữa ICMP, UDP và TCP probe:** khi chọn TCP/443, đường đi/ACL/ECMP có thể gần hơn với luồng TCP của ứng dụng, nhưng hop trung gian vẫn phản hồi bằng **ICMP Time Exceeded** khi TTL hết. Vì vậy `mtr -T` **không loại bỏ được hoàn toàn** thiên lệch do rate-limit phản hồi ICMP ở hop trung gian.

### 5.3. macOS: chú ý khác biệt cờ

Trên macOS, các tùy chọn và công cụ đi kèm có thể khác Linux:

~~~bash
# ICMP Echo tới địa chỉ ví dụ
ping -c 30 198.51.100.20

# Traceroute cơ bản; có thể dùng chế độ ICMP nếu phiên bản hỗ trợ -I
traceroute -n 198.51.100.20

# Truy vết IPv6 khi đã xác minh địa chỉ/đường đi IPv6
traceroute6 -n 2001:db8::20
~~~

Không sao chép mọi cờ Linux sang macOS nếu chưa kiểm tra manual. Đặc biệt, kết quả traceroute IPv4 và IPv6 không tự tương đương vì có thể theo hai topology và chính sách khác nhau.

### 5.4. Đo dịch vụ thật bằng curl

Dùng công cụ HTTPS để xác minh tác động thực tế:

~~~bash
# Ví dụ Linux/macOS: đo kết nối và phản hồi HTTP
curl --noproxy '*' --connect-timeout 5 --max-time 15 -sS -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.test/health
~~~

Trên Windows:

~~~powershell
curl.exe --noproxy "*" --connect-timeout 5 --max-time 15 -sS -o NUL -w "remote=%{remote_ip} http=%{http_code} tcp=%{time_connect}s total=%{time_total}s\n" https://app.example.test/health
~~~

Các giá trị `time_...` của curl là **mốc tích lũy** từ lúc bắt đầu request, không phải khoảng thời gian cộng thẳng với nhau. `remote_ip` cho biết đích kết nối của curl trong phép thử (có thể là proxy nếu không bypass). `--noproxy '*'` cố ý bỏ proxy: nếu kiến trúc người dùng yêu cầu proxy, phải đo thêm **đường có proxy** để tránh bỏ qua cơ chế thật gây lỗi.

**HTTP 200 từ health check không đảm bảo mọi API đều khỏe**; với sự cố chỉ ở một chức năng, đo đúng request/endpoint có tác động, tuân thủ quyền truy cập và không tạo tải lớn.

## 6. Vì sao TTL probe, Echo Request và TCP có thể có đường/ưu tiên khác nhau?

### 6.1. Các router có thể xử lý ICMP khác nhau

Một router có thể áp dụng:

- Rate limit cho **Echo Reply** gửi đến IP của chính router.
- Rate limit riêng cho **Time Exceeded** khi traceroute hỏi hop.
- Chính sách không phát ICMP hoặc phát với ưu tiên thấp hơn.
- Giới hạn ICMP theo nguồn, giao diện, VRF hoặc class CoPP.
- Lựa chọn source IP cho ICMP reply khác interface mà gói thăm dò đi vào.

Do đó ngay cả `ping` tới IP router và `traceroute` quan sát cùng router cũng **không nhất thiết cho cùng tỷ lệ phản hồi**.

### 6.2. ICMP phản hồi từ hop đi theo đường về khác dữ liệu tới đích

RTT mỗi hop bằng thời gian từ nguồn gửi probe đến khi nguồn nhận **phản hồi do hop đó tạo ra**, bao gồm đường quay về của phản hồi. Phản hồi từ hop 2 có thể đi qua một upstream khác, bị ACL hoặc CoPP ở chiều về, trong khi gói dữ liệu đến đích đi và về theo đường khác.

Nếu router chọn IP nguồn phản hồi thuộc loopback/địa chỉ interface khác, ACL hoặc route quay về đối với IP nguồn đó cũng có thể khác. Không tự suy rằng địa chỉ IP xuất hiện trong traceroute là cổng vật lý mà gói đã đi qua.

### 6.3. ECMP, hash theo flow và thay đổi đường

Trong mạng có **Equal-Cost Multi-Path (ECMP)**, thiết bị có thể chọn next hop dựa trên địa chỉ IP, protocol, port và các trường khác. Một số công cụ traceroute truyền thống thay đổi source/destination port giữa các probe, khiến các TTL khác nhau có thể đo **những nhánh ECMP khác nhau**. Khi đó một danh sách hop tuyến tính có thể là hình ghép chứ không phải một tuyến duy nhất của TCP flow ứng dụng.

Nếu hệ thống hỗ trợ **Paris traceroute** hoặc công cụ điều khiển được flow identifier, có thể giữ định danh flow ổn định để giảm một loại sai lệch này. Cần ghi chế độ probe và cổng; kết quả vẫn bị ảnh hưởng bởi thay đổi route theo thời gian, NAT, load balancer hoặc chính sách ICMP.

### 6.4. MPLS, firewall và thiết bị trung gian

MPLS tunnel, các thiết bị ẩn hop, IPsec/VPN, NAT, firewall và load balancer có thể khiến traceroute không liệt kê đầy đủ thiết bị hoặc nhận ICMP từ địa chỉ không mong đợi. Một dấu sao không chứng minh có **một thiết bị vật lý bị mất**; có thể tuyến vẫn đi bình thường qua thiết bị không phát phản hồi.

Khi đường đi thay đổi theo thời gian, báo cáo hai lần traceroute khác nhau có thể cùng hợp lệ. Để so, cần ghi thời điểm, nguồn, đích, giao thức probe và thiết kế định tuyến.

## 7. Phân biệt ICMP rate limit với sự cố chuyển tiếp thật

Không có một dấu hiệu duy nhất chứng minh được rate limit nếu không có log/counter liên quan. Hãy kết hợp những tín hiệu độc lập.

| Quan sát | Phù hợp với rate-limit hoặc ưu tiên ICMP thấp? | Có chứng minh forwarding bình thường? |
| --- | --- | --- |
| Hop 4 mất 70% phản hồi nhưng hop 5, 6 và đích 0% | **Rất phù hợp** | Chưa tuyệt đối; nhưng không có bằng chứng loss tới đích từ mẫu ICMP đó |
| Hop 4 RTT 300 ms, hop 5 và đích RTT 15 ms | **Phù hợp** với chậm tạo/nhận phản hồi hop 4 | Chưa, nhưng không thể cộng 300 ms vào đường dữ liệu |
| Router không trả ping tới IP của nó nhưng TCP qua router hoạt động | Phù hợp với lọc/ưu tiên Echo | Chứng minh được một flow TCP cụ thể hoạt động, không phải mọi traffic |
| Loss ở hop 4 đến đích cùng thời gian, TCP retransmissions tăng | Cần điều tra forwarding hoặc đường về; **không chỉ** ICMP | Không, có dấu hiệu end-to-end bất thường |
| CoPP counter “ICMP punt/drop” tăng trùng thời điểm probe, đích tốt | **Bằng chứng mạnh** cho giới hạn phản hồi/control plane | Chưa thay kiểm tra ứng dụng, nhưng giúp giải thích hop ICMP |
| Interface CRC/FCS, discards hoặc queue drops tăng cùng lúc TCP giảm throughput | Hướng tới vấn đề data plane/media/congestion | Không; cần kiểm tra chính sách/hướng và điểm đứt |
| Thử ICMP 1 gói/giây ít loss hơn khi dùng tần suất cao trong lab | Có thể do token bucket/rate-limit | Chưa; còn phụ thuộc tải, đường, scheduling; cần log/counter để xác nhận |
| Traceroute có dấu sao nhưng HTTPS 200 và latency ổn định | Có thể do chặn/không ưu tiên ICMP | Có bằng chứng tích cực cho HTTPS trong điều kiện thử |

**Nguyên tắc:** kết luận mạnh nhất cần ít nhất một phép thử **đến đích cuối hoặc dịch vụ** cộng với quan sát **ở ranh giới nghi vấn**. Không dùng riêng tỷ lệ mất tại hop giữa làm “root cause”.

### 7.1. Phân biệt giới hạn cố ý và nghẽn CPU thực

Cùng biểu hiện “router trả ICMP chậm” có thể do:

1. **Chính sách cố ý:** CoPP/ICMP rate-limit loại bớt phản hồi, forwarding vẫn tốt.
2. **CPU/route processor quá tải:** tác vụ control plane chậm, có thể ảnh hưởng cả việc quản lý hoặc giao thức định tuyến.
3. **Mất gói đường về:** phản hồi ICMP tạo ra nhưng không về tới máy đo.
4. **Lỗi trong mạng data plane:** probe hoặc phản hồi mất trước khi tới nơi.

Phân biệt bằng log/counters, CPU usage, control-plane drops, trạng thái route adjacency, interface errors, đường về, và phép đo ứng dụng. **Không có quyền xem CoPP** thì ghi giả thuyết có điều kiện thay vì “router cấu hình CoPP 100 pps” nếu không có bằng chứng.

### 7.2. Điều kiện dừng điều tra hop trung gian

Nếu tất cả điều sau cùng đúng trong cửa sổ sự cố:

- ICMP loss/RTT cao chỉ xuất hiện ở một vài hop giữa;
- Các hop sau và đích vẫn ổn định, hoặc đích cố ý không hỗ trợ ICMP nhưng TCP/HTTPS ổn;
- Người dùng không có triệu chứng tương ứng;
- Không có lỗi interface/forwarding hay log bất thường liên quan;

thì **không nên dành nguồn lực xử lý hop đó chỉ vì traceroute đẹp/xấu**. Ghi nhận rằng giới hạn trả lời ICMP là một lời giải thích khả dĩ, bổ sung bằng chứng nếu có. Khi người dùng thực sự bị ảnh hưởng, tiếp tục khoanh vùng theo flow thật.

## 8. Quy trình đo có kiểm soát, không làm lệch kết quả

~~~mermaid
flowchart TD
    A["Ghi triệu chứng, nguồn/đích, thời gian, giao thức, đường VPN/proxy"] --> B["Đo đích và ứng dụng thật: TCP/TLS/HTTP"]
    B --> C["Chạy ICMP traceroute/mtr số mẫu vừa đủ"]
    C --> D{"Loss chỉ ở hop trung gian?"}
    D -->|Có| E["So hop sau/đích, xét rate-limit, CoPP, return path"]
    D -->|Không, đích cũng lỗi| F["Xác minh end-to-end và data plane"]
    E --> G["Đối chiếu loại probe, ECMP, log/CoPP/counters"]
    F --> G
    G --> H{"Có bằng chứng ảnh hưởng flow ứng dụng?"}
    H -->|Không| I["Ghi giới hạn ICMP, theo dõi khi cần"]
    H -->|Có| J["Cô lập ranh giới, đo log/capture/flow hai phía"]
    I --> K["Báo cáo quan sát, giả thuyết và điều chưa chứng minh"]
    J --> K
~~~

### Bước 1 — Định nghĩa vấn đề trước khi đo hop

Ví dụ báo cáo tốt:

> Từ 10:03–10:17 (UTC+7), người dùng chi nhánh B kết nối HTTPS tới app.example.test gặp timeout ở khoảng 15% yêu cầu, chỉ qua VPN. Truy cập từ DC không tái hiện. Đang đo TCP/443, ICMP và các điểm quan sát gateway/VPN cùng khoảng thời gian.

Báo cáo kém: “Hop 5 ping mất gói.” Câu đó chưa xác định **ảnh hưởng tới ai**, **giao thức gì** hay **điều cần sửa**.

### Bước 2 — Xác nhận hiệu năng end-to-end bằng đúng giao thức

Trước khi quy hop mạng, xác minh:

- IP đích thực từ DNS A/AAAA và IP client đã kết nối (có thể khác nếu CDN/proxy).
- Kết nối TCP đúng cổng ứng dụng, tỷ lệ kết nối thành công/thất bại và thời gian.
- TLS handshake và mã HTTP, TTFB và thời gian request.
- So máy bị lỗi và máy đối chứng cùng thời gian; ghi VPN và đường proxy.

Nếu TCP/443 từ máy bị lỗi thành công ổn định trong khi traceroute có loss hop 3, hiện **chưa có bằng chứng** rằng hop 3 gây tác động. Nếu HTTP TTFB cao nhưng TCP connect nhanh, cần kiểm tra ứng dụng/backend, không tự suy từ RTT của hop trung gian.

### Bước 3 — Chạy ICMP và đường đi với tải vừa đủ

Trên Linux có thể chạy tối đa vài chục probe trong cửa sổ đo:

~~~bash
ping -n -c 30 -i 1 198.51.100.20
mtr -n -r -w -c 30 -i 1 198.51.100.20
~~~

Trên Windows:

~~~powershell
ping -n 30 198.51.100.20
tracert -d 198.51.100.20
~~~

Không mặc định tăng tần suất khi thấy loss vì việc đó có thể làm rate-limit phản hồi ICMP trầm trọng hơn. Khi so các lần đo, giữ **số probe, nhịp gửi, timeout và độ dài gói** tương đương. Kết quả giữa các kiểu probe không bắt buộc giống nhau vì policy khác nhau.

### Bước 4 — Đối chiếu hop sau và đích, không nhìn một dòng độc lập

Hãy trả lời:

1. Hop đang có loss có tạo phản hồi Time Exceeded không?
2. Các hop phía sau có phản hồi đầy đủ hơn không?
3. Đích cuối có loss/RTT bất thường **trong đúng cửa sổ đo** không?
4. Nếu đích chặn ICMP, phép đo TCP/HTTPS có bình thường không?
5. Có sự khác biệt giữa ICMP, UDP và TCP traceroute do ACL/ECMP không?

Nếu hop 2 mất 75% nhưng hop 3 và đích 0%, ưu tiên giả thuyết **phản hồi của hop 2 bị hạn chế**, không suy rằng 75% ứng dụng sẽ lỗi.

### Bước 5 — Tìm bằng chứng ranh giới từ thiết bị

Nếu được quyền đọc switch/router, thu:

- **Interface counters:** ingress/egress errors, CRC/FCS, discards, queue drops, bandwidth utilization theo thời gian.
- **Control-plane policy statistics:** số packet match, police/drop, class ICMP nếu nền tảng có công bố.
- **CPU/control-plane load:** có quá tải, punt drops, control-plane event hay route flap liên quan không?
- **Routing/ECMP:** flow có đi nhánh nào; kiểm tra thay đổi route, trạng thái tunnel và hướng trả lời.
- **Log firewall/ACL:** phản hồi ICMP bị lọc hay TCP/UDP dịch vụ bị lọc; ghi đúng source/destination/port.

Lệnh minh họa **đọc trạng thái** trên một số thiết bị Cisco IOS/IOS-XE có thể bao gồm:

~~~text
show interfaces
show logging
show policy-map control-plane
show processes cpu
~~~

Tên lệnh, khả năng và cấu trúc CoPP thay đổi theo model/OS; không có output CoPP không chứng minh không có giới hạn ICMP. Nếu thiết bị không công bố thống kê, phải ghi rõ giới hạn quan sát. **Không thay đổi policer, vô hiệu CoPP hay clear counters trên mạng sản xuất chỉ để làm traceroute “đẹp hơn”.**

### Bước 6 — Capture khi thật sự cần phân biệt

Trên máy Linux được phép, ví dụ:

~~~bash
# Xác nhận giao diện thật trước; chỉ bắt gói liên quan trong số lượng giới hạn
sudo tcpdump -ni eth0 -c 100 'icmp or (tcp and port 443)'
~~~

Phân tích ICMP Echo Request/Reply, Time Exceeded, destination unreachable và TCP SYN/SYN-ACK/retransmission. Ở điểm capture **đầu nguồn**, việc không thấy ICMP Time Exceeded chỉ chứng minh **nguồn không quan sát phản hồi**; chưa chứng minh router không phát. Để phân định nó có rời router hay bị rơi trên đường về, cần log/capture tại ranh giới gần router hoặc thiết bị trung gian, với đồng hồ được chuẩn hóa.

Khi đo trên host sử dụng VPN, NAT, container hay offload, gói bắt được ở mỗi interface có thể đã bị biến đổi; ghi rõ interface, thời điểm, hướng và bộ lọc. Capture có thể chứa thông tin nhạy cảm nên chỉ thu dữ liệu tối thiểu và bảo vệ file theo quy trình.

## 9. Năm ca phân tích có lập luận đầy đủ

### Ca A — Hop trung gian có 85% loss nhưng API bình thường

**Bối cảnh:** giám sát chạy `mtr` 60 chu kỳ tới máy dịch vụ; hop 5 85% loss, hop 6 và máy đích 0%. `curl` từ cùng máy nguồn trả HTTP 200 với thời gian kết nối ổn định.

**Cách suy luận:**

1. Loss của hop 5 đo **phản hồi ICMP Time Exceeded do hop 5 tạo ra**, không đo trực tiếp forwarding xuyên qua hop 5.
2. Những probe với TTL lớn hơn vẫn tới hop 6 và đích, củng cố giả thuyết hop 5 chuyển tiếp bình thường.
3. Nếu có CoPP drop counters cho Time Exceeded tăng trùng thời điểm, giả thuyết rate-limit mạnh hơn.
4. Không cần đổi route/firewall khi không có tác động người dùng và không có bằng chứng bất thường data plane.

**Báo cáo hợp lệ:** “Hop 5 phản hồi ICMP không đầy đủ, phù hợp với rate-limit/ưu tiên thấp; đích và HTTPS không ghi nhận loss trong phép đo. Chưa chứng minh có lỗi forwarding.”

### Ca B — RTT hop 4 tăng 700 ms nhưng RTT đích chỉ 18 ms

**Bối cảnh:** hop 4 có RTT dao động 20–700 ms. Hop 5 ổn định 14 ms, đích 18 ms, không có timeouts ứng dụng.

**Cách suy luận:** hop 4 có thể mất thời gian xử lý **phản hồi ICMP của nó**, hoặc ICMP reply đi về theo đường khác. RTT hop 4 **không phải** chi phí cộng thêm bắt buộc của gói chuyển tiếp đến đích. Kiểm tra policy/CPU/log nếu người dùng có triệu chứng liên quan; không quy “tắc nghẽn hop 4” chỉ từ giá trị worst.

### Ca C — Loss đến tận đích và TCP retransmissions tăng

**Bối cảnh:** trong 15 phút, máy đích mất 10% ICMP replies; TCP transfer cũng có retransmissions và throughput giảm. Nhiều hop sau một ranh giới xuất hiện loss trong cùng cửa sổ.

**Cách suy luận:**

1. Có bằng chứng **dịch vụ bị ảnh hưởng end-to-end**, nên không gạt đi tất cả là rate-limit ICMP.
2. Cần xác định chính xác luồng: source/dest IP, port, VPN và hướng đi/về.
3. So counters/drops và log trên hai bên ranh giới nghi vấn; capture TCP retransmission từ client/server khi được phép.
4. Nếu router ở một nhánh ECMP có queue drops tăng và flow dịch vụ đi qua nhánh đó, giả thuyết congestion mạnh lên.

**Giới hạn:** không thể chỉ từ “hop 3 mất gói lần đầu” tuyên bố lỗi chính xác tại hop 3. ICMP TTL probe và luồng TCP có thể khác path, còn phản hồi ICMP có đường về riêng.

### Ca D — Ping tới router timeout, ping xuyên qua tới đích tốt

**Bối cảnh:** ping IP interface của router R không nhận reply. Ping server bên kia router không mất gói; TCP/443 đến server hoạt động.

**Cách suy luận:** router có thể chặn Echo Request tới chính nó hoặc giới hạn Echo Reply. Điều này **khác** việc chuyển tiếp packet qua R. Nếu thiết kế yêu cầu router trả ping phục vụ giám sát, kiểm tra chính sách control-plane và địa chỉ nguồn giám sát, nhưng không coi đây là lỗi LAN forwarding.

### Ca E — Chặn ICMP Packet Too Big làm kết nối HTTPS treo khi tải lớn

**Bối cảnh:** ping gói nhỏ và traceroute hoạt động; tải HTTPS với payload nhỏ thành công, nhưng tải lớn qua đường VPN bị treo.

**Dữ liệu có thể thu:** capture cho thấy lưu lượng TCP lớn cần điều chỉnh MTU, nhưng thông báo ICMPv6 Packet Too Big hoặc IPv4 fragmentation needed không tới nguồn theo mong đợi; thiết bị trung gian có chính sách chặn lỗi ICMP.

**Cách suy luận:** “ICMP không quan trọng cho dữ liệu” là quan niệm sai. ICMP **Time Exceeded** và **Echo Reply** có thể bị giới hạn để bảo vệ CPU, nhưng các thông điệp **Packet Too Big/Fragmentation Needed** cần cho PMTUD. Phải xác định đúng **ICMP type/code** trước khi đề xuất chính sách; không vô hiệu tất cả ICMP để chống ping.

**Phép thử tiếp:** theo dõi MTU/PMTUD, kiểm tra đúng rule và counters, so đường VPN với không VPN, phối hợp nhóm mạng sửa theo chính sách có kiểm soát.

## 10. Các lỗi diễn giải thường gặp

| Kết luận vội | Vì sao chưa đúng | Cách sửa cách nghĩ |
| --- | --- | --- |
| “Hop 3 mất 70%, nghĩa là mất 70% TCP qua nó.” | Chỉ đo số phản hồi ICMP từ hop 3 | Xem loss đích, ứng dụng TCP và counter forwarding |
| “Router không ping được nghĩa là không định tuyến.” | Echo Reply gửi cho router chịu chính sách control-plane | Thử traffic xuyên qua router tới đích |
| “Hop 4 RTT 300 ms, hop 5 RTT 20 ms là không thể.” | Mỗi hop có phản hồi và đường về riêng | RTT hop không cộng tuyến tính; kiểm tra RTT đích |
| “Dấu sao traceroute chắc chắn là đứt đường.” | Router có thể chặn Time Exceeded | Xem hop sau và kết quả ở đích |
| “`mtr -T` đã loại hết bẫy ICMP.” | Hop TTL-expired vẫn có thể trả ICMP Time Exceeded | Diễn giải hop giữa cẩn thận, đối chứng ứng dụng |
| “Chạy ping càng nhanh càng chính xác.” | Có thể kích hoạt rate-limit và gây tải | Dùng số mẫu vừa đủ, nhịp đều, điều kiện được phép |
| “ICMP là traffic vô ích, chặn hết cho an toàn.” | PMTUD và các thông báo lỗi IP cần ICMP | Phân loại message type/code và chính sách phù hợp |
| “MTR báo loss hop trước, vậy link sau hop đó lỗi.” | ECMP, response path và CoPP làm kết luận vị trí sai | Đặt probe/log hai đầu ranh giới và so flow thật |
| “TCP connect được nên mọi ứng dụng khỏe.” | TLS/HTTP/DB vẫn có thể lỗi | Test đúng URL, status, TTFB và log |
| “CPU router cao chắc chắn gây ICMP loss.” | Tương quan chưa phải nguyên nhân; nhiều nguồn gây CPU tăng | So control-plane counters, thời gian và end-to-end |
| “Mất gói ở đích luôn do hạ tầng trung gian.” | Đích cũng có thể giới hạn Echo hoặc ICMP return path lỗi | So TCP/UDP dịch vụ, log đích và route hai chiều |
| “Một lần 0/20 mất gói chứng minh mạng không có packet loss.” | Cửa sổ mẫu ngắn, có sai số và biến động tải | Đo theo thời điểm tái hiện lỗi, đủ số mẫu và đối chứng |

## 11. Thực hành phân tích số liệu và thiết kế phép thử

### Bài 1 — Hop nào cần điều tra trước?

Cho báo cáo giả định:

~~~text
Hop                Loss%     Avg RTT    Snt
1  LAN gateway       0%       1 ms       40
2  ISP edge         65%      80 ms       40
3  ISP core          0%       9 ms       40
4  App server        0%      13 ms       40
HTTPS /health     100% HTTP 200, TCP connect ổn định
~~~

**Câu hỏi:** Có thể nói ISP edge làm rơi 65% lưu lượng không? Cần thêm bằng chứng nào?

**Gợi ý:** không. Hop 2 có vẻ giới hạn hoặc ưu tiên thấp việc trả ICMP. Cần xem hop sau và đích cùng lúc (ở đây ổn định), đo TCP/HTTPS thật và CoPP/interface counters nếu cần. Không thay tuyến chỉ từ dòng hop 2.

### Bài 2 — Mất gói tiếp diễn tới đích

Bảng giả định:

~~~text
Hop                Loss%     Snt
1  LAN gateway       0%       50
2  Router A          0%       50
3  Router B         16%       50
4  Router C         14%       50
5  Server           14%       50
TCP/443: tỷ lệ timeout tăng cùng cửa sổ, ứng dụng bị ảnh hưởng.
~~~

**Câu hỏi:** Hãy viết một giả thuyết **có điều kiện**, hai phép đo kế tiếp và một điều chưa thể kết luận.

**Gợi ý:** giả thuyết có suy giảm end-to-end trên một đoạn/chiều của đường giữa nguồn và server, có thể gần ranh giới sau router A. Kế tiếp: so capture/flow TCP hai đầu, xem interface drops/queue/CoPP và route/ECMP của luồng; đo từ nguồn đối chứng. Chưa thể nói “Router B hỏng” chỉ vì loss xuất hiện đầu tiên trong báo cáo.

### Bài 3 — Vì sao router có 400 ms mà đích 17 ms?

**Dữ liệu:** ping tới IP router trung gian có p95 400 ms; traceroute tới máy đích cho RTT khoảng 17 ms; HTTP có TTFB 60 ms.

**Câu hỏi:** Giải thích ít nhất ba nguyên nhân hợp lý.

**Gợi ý:** ưu tiên thấp/queue của control-plane Echo Reply; đường về từ router khác đường về của server; rate-limit hoặc CPU scheduling đối với ICMP; số mẫu không cùng thời gian. Không được cộng RTT của các hop như các đoạn độc lập.

### Bài 4 — ICMP Rate limit hay CoPP thật sự?

Trên thiết bị thử nghiệm có quyền xem:

~~~text
CoPP class ICMP exception:
  matched: 1250 packets
  conform: 400 packets
  drop: 850 packets
Trong cùng cửa sổ:
  router hop RTT/loss xấu, server TCP/443 không lỗi.
~~~

**Câu hỏi:** kết luận nào có bằng chứng trực tiếp, kết luận nào vẫn cần kiểm tra?

**Gợi ý:** số liệu CoPP cho thấy chính sách control plane đã loại gói thuộc class đó; nếu xác nhận class và thời điểm đúng với probe, có bằng chứng mạnh giải thích phản hồi ICMP thiếu. Tuy vậy vẫn cần xác minh tất cả traffic mà class bao gồm, các counters data plane và phạm vi thành công của HTTPS; không suy CoPP là nguyên nhân của mọi sự cố người dùng.

### Bài 5 — Thiết kế ca thực hành không gây quá tải

Bạn nhận yêu cầu “chạy mtr để chứng minh ISP làm mất gói”. Viết một kế hoạch an toàn gồm:

1. Ghi source IP, destination IP, protocol/port, VPN/proxy, thời điểm và triệu chứng.
2. Đo một tập nhỏ ping đến **đích cuối** và TCP/HTTPS thật.
3. Chạy mtr với vài chục chu kỳ, khoảng 1 probe/giây, lưu số gửi/nhận từng hop.
4. So hop giữa với hop sau và đích; nếu đích không trả ICMP, dùng TCP/HTTPS.
5. Khi có dấu hiệu ảnh hưởng end-to-end, so counters/log/capture ở ranh giới thay vì tự động tăng tần suất ICMP.
6. Ghi hai giả thuyết cạnh tranh và phép thử có thể phân biệt chúng.

**Tiêu chí đạt:** kế hoạch không làm tăng tải bất hợp lý, không nhầm ICMP response loss với forwarding loss, và cung cấp bằng chứng có thể bàn giao.

## 12. Mẫu phiếu báo cáo kiểm tra ICMP và đường đi

~~~text
Mã sự cố, triệu chứng, đối tượng bị ảnh hưởng:
Nguồn đo (thiết bị, IP/interface, LAN/VPN/proxy):
Đích (hostname, IP A/AAAA, protocol, port):
Khoảng thời gian, múi giờ, tải hệ thống khi đo:
Điều kiện phép thử ping: count, interval, timeout, payload:
Điều kiện traceroute/mtr: probe ICMP/UDP/TCP, port, count, interval:
Các hop có phản hồi và các hop không phản hồi:
Số probe gửi/nhận, Loss%, RTT theo từng hop:
End-to-end loss/RTT ở đích và mức độ tin cậy:
TCP connect, TLS/HTTP/TTFB hoặc metric ứng dụng:
Đường đi và chiều về (nếu biết), ECMP/VPN/VRF:
Chính sách CoPP/rate limit/filter được xác minh (nếu có):
CPU/router interface/queue/CRC/drops counters và timestamp:
Firewall flow, log router, capture point, loại ICMP type/code:
Đối chứng cùng thời gian và cùng nguồn/đích:
Quan sát xác thực:
Giả thuyết chính và bằng chứng ủng hộ:
Giả thuyết khác, điều chưa được chứng minh:
Phép thử phân biệt kế tiếp và người tiếp nhận:
Thay đổi đã phê duyệt (nếu có), kiểm tra lại và tác động còn lại:
~~~

Phiếu phải tách rõ **không nhận ICMP từ hop trung gian**, **không nhận ICMP từ máy đích** và **lỗi TCP/HTTP ở người dùng**. Ba hiện tượng có thể trùng nhau nhưng không tương đương.

## 13. Ghi nhớ và cách ra quyết định

- **Router chuyển tiếp gói người dùng** và **router tự tạo phản hồi ICMP** là hai đường xử lý có thể được bảo vệ và ưu tiên khác nhau.
- **Loss/RTT tại một hop của `traceroute` hoặc `mtr`** chủ yếu mô tả phản hồi thăm dò từ hop đó. Nếu các hop sau và máy đích vẫn tốt, **không thể quy ngay** lỗi forwarding cho hop giữa.
- **CoPP, rate limit, CPU scheduling, ACL/ICMP filtering, return path và ECMP** đều có thể làm traceroute xấu mà ứng dụng không bị ảnh hưởng; cần xác minh với log/counter đúng thời điểm.
- **Không phải mọi ICMP đều có thể chặn vô hại**: Time Exceeded, Echo và Packet Too Big phục vụ các chức năng khác nhau; lọc sai các thông báo phục vụ PMTUD có thể làm hỏng dịch vụ.
- Để quyết định có cần xử lý mạng hay không, ưu tiên **bằng chứng end-to-end từ DNS/IP/TCP/TLS/HTTP và người dùng**, rồi mới dùng traceroute để khoanh ranh giới. Không “sửa” một hop bằng cách thay route, tắt CoPP hoặc gửi ping nhanh hơn khi chưa có căn cứ.

Cách chẩn đoán đúng là **đo điều người dùng đang gặp, kiểm tra phản hồi ICMP như một tín hiệu hỗ trợ, nhận ra giới hạn của tín hiệu đó và tìm bằng chứng độc lập trước khi kết luận**.
