# SYN Flood, SYN Cookie và giới hạn hàng đợi

TCP thiết lập kết nối bằng three-way handshake: client gửi SYN, server trả SYN-ACK, rồi client gửi ACK cuối. Trước khi handshake hoàn tất, server thường phải giữ trạng thái tạm cho yêu cầu kết nối. **SYN Flood** khai thác chi phí giữ trạng thái này bằng cách tạo rất nhiều yêu cầu bắt tay không hoàn tất, làm hàng đợi kết nối chưa hoàn thành bị cạn và khiến client hợp lệ khó kết nối.

**SYN Cookie** giảm nhu cầu lưu trạng thái cho từng SYN đang chờ. Server mã hóa thông tin cần thiết vào initial sequence number trong SYN-ACK; khi ACK cuối quay lại với cookie hợp lệ, server mới tạo trạng thái kết nối. Cơ chế này giúp chống cạn SYN backlog, nhưng không thay thế việc giới hạn tài nguyên, lọc lưu lượng, bảo vệ upstream hoặc xử lý accept queue và ứng dụng.

Sau bài học, bạn có thể:

- Giải thích vì sao server giữ trạng thái trong quá trình TCP handshake.
- Phân biệt SYN backlog với accept queue.
- Mô tả cách SYN Flood làm cạn tài nguyên kết nối chưa hoàn tất.
- Giải thích nguyên lý xác thực SYN Cookie mà không lưu state cho từng SYN ban đầu.
- Phân biệt SYN Cookie, SYN Proxy, firewall rate limiting và tăng backlog.
- Theo dõi `SYN_RECV`, ListenOverflows, ListenDrops và các counter liên quan.
- Chọn biện pháp phòng vệ nhiều lớp và kiểm chứng hiệu quả mà không gây gián đoạn dịch vụ.

## 1. TCP handshake và trạng thái kết nối tạm thời

### 1.1. Three-way handshake

TCP dùng three-way handshake để hai đầu đồng bộ sequence number và xác nhận khả năng trao đổi. Một kết nối thông thường có trình tự:

```text
Client                                      Server
  |                                            |
  |------------- SYN, Seq=x ----------------->|
  |                                            | giữ trạng thái SYN nhận được
  |<------------ SYN-ACK, Seq=y, Ack=x+1 ------|
  |                                            |
  |------------- ACK, Ack=y+1 ---------------->|
  |                                            | handshake hoàn tất
  |<=========== dữ liệu TCP hai chiều =========>|
```

SYN và ACK tiêu thụ sequence number dù không mang payload ứng dụng. Sau khi nhận SYN, server cần nhớ thông tin để kiểm tra ACK cuối và thiết lập socket kết nối. Trong nhiều TCP stack, kết nối ở phía server trải qua trạng thái `SYN-RECEIVED` (`SYN_RECV`) trước khi handshake hoàn tất.

### 1.2. Vì sao cần giữ trạng thái trước khi kết nối hoàn tất?

Server phải theo dõi các thông tin như tuple nguồn/đích, sequence number, tùy chọn TCP đã thương lượng và timer retransmission SYN-ACK. Nếu client không gửi ACK cuối, server vẫn có thể phải giữ trạng thái trong một khoảng thời gian rồi mới loại bỏ yêu cầu.

Trạng thái tạm này tiêu thụ bộ nhớ và tài nguyên xử lý. Hàng đợi dành cho các kết nối chưa hoàn tất có giới hạn; nếu có quá nhiều SYN không được hoàn tất trong cùng thời gian, yêu cầu mới có thể bị drop hoặc không được phục vụ kịp.

### 1.3. SYN-ACK có thể được gửi lại

Nếu SYN-ACK bị mất hoặc ACK cuối không quay lại, server có thể retransmit SYN-ACK theo timer của TCP. Việc giữ state có thời hạn là cần thiết để hỗ trợ packet loss thông thường, nhưng cũng tạo bề mặt bị khai thác khi có số lượng lớn handshake dở dang.

SYN Flood tận dụng đặc điểm này bằng cách tạo tải yêu cầu kết nối lớn hơn khả năng giữ và xử lý trạng thái của server hoặc thiết bị trung gian.

## 2. SYN Flood ảnh hưởng đến hàng đợi nào?

### 2.1. Hàng đợi kết nối chưa hoàn tất (SYN backlog)

SYN backlog là cách gọi phổ biến cho nơi TCP stack theo dõi các yêu cầu đã nhận SYN nhưng chưa hoàn tất handshake. Tên cấu trúc và cách quản lý cụ thể phụ thuộc hệ điều hành.

Khi server nhận SYN, nó có thể tạo trạng thái `SYN_RECV` và gửi SYN-ACK. Nếu ACK cuối không đến, mục đó tiếp tục chiếm tài nguyên cho đến khi handshake hoàn tất hoặc trạng thái hết hạn. Một lượng lớn yêu cầu dở dang có thể làm hàng đợi này đầy.

### 2.2. Accept queue (hàng đợi kết nối đã hoàn tất)

Sau khi handshake hoàn tất, kết nối được đưa vào hàng đợi các kết nối đã thiết lập đang chờ ứng dụng gọi `accept()`. Hàng đợi này thường được gọi là **accept queue** hoặc completed connection queue.

Nếu ứng dụng accept quá chậm, bị treo, hoặc không có đủ worker xử lý, accept queue có thể đầy dù SYN backlog không phải điểm nghẽn chính. Đây là một dạng quá tải khác với SYN Flood.

### 2.3. So sánh hai hàng đợi

| Tiêu chí | SYN backlog | Accept queue |
|---|---|---|
| Chứa gì? | Yêu cầu bắt tay chưa hoàn tất | Kết nối đã hoàn tất handshake, đang chờ `accept()` |
| Thời điểm | Sau SYN, trước ACK cuối hợp lệ | Sau khi handshake hoàn tất |
| Triệu chứng thường gặp | Nhiều `SYN_RECV`, SYN-ACK retransmit hoặc syncookie counter tăng | ListenOverflows/ListenDrops, Recv-Q của listener tăng, ứng dụng accept chậm |
| Hướng điều tra | SYN rate, handshake completion, filtering, SYN Cookie/SYN Proxy | Accept loop, worker pool, scheduling, backlog listener và thời gian xử lý |

Không nên gộp hai hàng đợi thành một khái niệm “backlog”. Khi chẩn đoán, cần xác định kết nối đang mắc ở giai đoạn nào.

### 2.4. `listen(backlog)` không phải toàn bộ giới hạn SYN backlog

Ứng dụng gọi `listen(fd, backlog)` để yêu cầu giới hạn hàng đợi kết nối đã hoàn tất đang chờ `accept()`. Giá trị thực tế có thể bị hệ điều hành giới hạn; trên Linux, `net.core.somaxconn` giới hạn backlog mà ứng dụng yêu cầu.

Hàng đợi SYN chưa hoàn tất có cơ chế và giới hạn riêng. Trên Linux, `net.ipv4.tcp_max_syn_backlog` là một tham số liên quan đến số yêu cầu kết nối chưa hoàn tất được theo dõi, nhưng cách áp dụng cụ thể phụ thuộc kernel và việc SYN Cookie có được dùng hay không.

Vì vậy, tăng `listen(backlog)` hoặc `somaxconn` không tự giải quyết được mọi SYN Flood. Ngược lại, tăng `tcp_max_syn_backlog` cũng không sửa được ứng dụng accept quá chậm.

## 3. Cơ chế của SYN Flood

### 3.1. Nguyên lý cạn trạng thái

Trong SYN Flood, server hoặc thiết bị stateful nhận nhiều SYN nhưng không nhận được ACK cuối tương ứng. Các yêu cầu chưa hoàn tất chiếm slot và tài nguyên trong khoảng thời gian chờ.

Khi số yêu cầu đồng thời vượt khả năng hàng đợi, SYN hợp lệ mới có thể bị drop, SYN-ACK có thể không được gửi hoặc kết nối hợp lệ bị chậm. Tùy hệ thống, ảnh hưởng còn có thể lan sang CPU, bộ nhớ, conntrack, firewall hoặc load balancer.

### 3.2. Dấu hiệu vận hành

Các dấu hiệu cần điều tra gồm:

- Số kết nối ở `SYN_RECV` tăng bất thường so với baseline.
- Tỷ lệ SYN nhận được so với handshake hoàn tất giảm.
- SYN-ACK retransmission hoặc counter liên quan tăng.
- Client hợp lệ gặp timeout khi kết nối đến dịch vụ.
- ListenOverflows/ListenDrops tăng, hoặc hàng đợi listener thường xuyên đầy.
- CPU, softirq, firewall/conntrack hoặc NIC queue tăng tải cùng thời điểm.
- Nhiều SYN đến từ nhiều địa chỉ nguồn hoặc có phân bố bất thường về tốc độ/đích.

Không có một dấu hiệu đơn lẻ đủ để kết luận SYN Flood. Flash crowd, health check lỗi, packet loss chiều về, route bất ổn hoặc ứng dụng accept chậm cũng có thể tạo một phần triệu chứng tương tự.

### 3.3. Vì sao giả mạo địa chỉ nguồn có thể xuất hiện?

Trong một số cuộc tấn công, địa chỉ nguồn của SYN có thể bị giả mạo. Khi đó, SYN-ACK được gửi đến địa chỉ không thực sự khởi tạo yêu cầu và ACK cuối không quay lại server. Tuy nhiên, không phải mọi SYN Flood đều dùng spoofing; lưu lượng có thể đến từ các nguồn thật hoặc mạng bị xâm nhập.

Lọc ingress/egress ở các mạng nguồn (BCP 38/84) giúp giảm khả năng packet có địa chỉ nguồn giả mạo rời mạng. Đây là biện pháp ở cấp mạng/nhà cung cấp, không phải thứ một server đơn lẻ có thể tự áp dụng cho toàn Internet.

## 4. SYN Cookie hoạt động như thế nào?

### 4.1. Tránh lưu trạng thái cho SYN ban đầu

Với SYN Cookie, server không cần tạo một entry trạng thái đầy đủ cho từng SYN trước khi biết client có thể hoàn tất handshake. Thay vào đó, server tạo một giá trị cookie dựa trên thông tin kết nối và một bí mật nội bộ, rồi đặt cookie vào Initial Sequence Number (ISN) của SYN-ACK.

Ở mức khái quát:

```text
Client                                      Server
  |                                            |
  |------------- SYN, Seq=x ----------------->|
  |                                            | tạo cookie từ tuple,
  |                                            | thời gian và secret
  |<------------ SYN-ACK, Seq=cookie ----------|
  |                                            | chưa giữ state đầy đủ
  |                                            |
  |------------- ACK, Ack=cookie+1 ----------->|
  |                                            | xác thực cookie
  |                                            | hợp lệ: tạo connection state
  |<=========== kết nối được thiết lập =========|
```

Server có thể xác minh ACK cuối bằng cách tái tính cookie từ tuple và thông tin đã mã hóa trong giá trị sequence. Nếu cookie hợp lệ và còn trong cửa sổ thời gian chấp nhận, server mới tạo trạng thái kết nối.

### 4.2. Cookie không phải token ứng dụng

SYN Cookie là cơ chế nội bộ của TCP stack, được trao đổi trong sequence number của handshake. Ứng dụng không cần tạo, lưu hoặc gửi token cookie riêng. Nó cũng không thay thế TLS, xác thực người dùng hoặc bảo vệ dữ liệu ứng dụng.

Cookie giúp server tránh giữ một lượng lớn trạng thái chưa được xác nhận. Nó không ngăn mọi loại DDoS: attacker vẫn có thể tiêu thụ băng thông, CPU xử lý packet hoặc tài nguyên upstream.

### 4.3. Cookie phụ thuộc tuple và thời gian

Thiết kế cookie thường kết hợp thông tin địa chỉ/port hai đầu, trạng thái TCP cần thiết, một giá trị thời gian hoặc bộ đếm và secret chỉ server biết. Secret giúp người ngoài khó tự tạo ACK hợp lệ; thành phần thời gian giới hạn thời gian cookie có thể được chấp nhận.

Chi tiết mã hóa và số bit được dùng phụ thuộc triển khai. Không nên tự thiết kế hoặc tự tái tạo thuật toán cookie trong ứng dụng. Hãy dùng triển khai TCP của hệ điều hành đã được kiểm chứng.

### 4.4. Đánh đổi về TCP options

Do server không giữ toàn bộ trạng thái thương lượng ban đầu, một số thông tin TCP options có thể bị giới hạn khi dùng SYN Cookie. Các kernel hiện đại có thể mã hóa hoặc khôi phục một số thông tin như MSS và hỗ trợ thêm một số tùy chọn tùy phiên bản, nhưng không nên giả định mọi option được giữ đầy đủ trên mọi hệ thống.

Nếu cần phân tích hiệu năng hoặc một option không được thương lượng như mong đợi, kiểm tra kernel, cấu hình và packet capture trên chính hệ thống đang chạy.

## 5. Khi nào SYN Cookie được sử dụng?

### 5.1. Cơ chế dự phòng khi hàng đợi bị áp lực

Trên Linux, `net.ipv4.tcp_syncookies` điều khiển hỗ trợ SYN Cookie. Khi bật chế độ phù hợp, kernel có thể dùng cookie khi SYN backlog bị overflow thay vì tiếp tục giữ state cho mọi SYN chưa hoàn tất.

SYN Cookie thường được xem là cơ chế bảo vệ khi có áp lực bất thường lên SYN backlog. Nó không nên được coi là cách tăng hiệu năng mặc định cho mọi workload hoặc thay thế cho việc theo dõi hàng đợi.

### 5.2. Kiểm tra cấu hình Linux

```bash
sysctl net.ipv4.tcp_syncookies
sysctl net.ipv4.tcp_max_syn_backlog
sysctl net.core.somaxconn
```

Các lệnh trên chỉ đọc cấu hình hiện tại. Giá trị và hành vi mặc định phụ thuộc phiên bản kernel, bản phân phối và chính sách hệ thống.

### 5.3. Xác minh cookie thực sự được dùng

Không nên chỉ nhìn `tcp_syncookies=1` rồi kết luận server đang phát SYN Cookie. Giá trị đó cho biết cơ chế được bật theo cấu hình; để biết nó có được kích hoạt trong giai đoạn đo hay không, cần theo dõi counter như `TcpExtSyncookiesSent`, `TcpExtSyncookiesRecv` và `TcpExtSyncookiesFailed`.

Các counter có thể xem qua:

```bash
nstat -az | grep -E 'Syncookies|ListenOverflows|ListenDrops'
```

Hoặc kiểm tra các dòng TCP extended statistics trong `/proc/net/netstat`. Hãy ghi lại counter trước và sau một khoảng đo rồi so sánh delta; giá trị tích lũy từ lúc boot không tự cho biết hiện tại có đang bị tấn công hay không.

### 5.4. Cookie không thay thế accept queue

SYN Cookie giúp giảm trạng thái ở giai đoạn SYN chưa hoàn tất. Khi client gửi ACK hợp lệ và kết nối được tạo, connection vẫn cần được đưa qua quy trình accept. Nếu ứng dụng không gọi `accept()` đủ nhanh, accept queue vẫn có thể đầy.

Vì vậy, có thể thấy syncookie counter tăng đồng thời ListenOverflows tăng nếu hệ thống vừa chịu nhiều SYN vừa có ứng dụng accept chậm. Cần điều tra từng hàng đợi riêng.

## 6. SYN Cookie, SYN Proxy và firewall

### 6.1. SYN Cookie ở TCP stack đích

Với SYN Cookie, chính server đích trả SYN-ACK cookie và xác minh ACK cuối. Cơ chế này giảm trạng thái half-open tại TCP stack của server.

### 6.2. SYN Proxy ở thiết bị trung gian

SYN Proxy là cơ chế mà firewall hoặc thiết bị trung gian đứng giữa client và server, tự hoàn tất handshake với client trước. Sau khi xác minh client có thể trả lời SYN-ACK, thiết bị mới thiết lập hoặc cho phép handshake tương ứng đến server phía sau.

Thiết bị proxy có thể dùng cookie hoặc cơ chế state validation riêng. Mục tiêu là giảm lượng SYN chưa xác minh đi đến server backend. SYN Proxy có thể hữu ích khi bảo vệ server cũ hoặc khi cần xử lý ở biên mạng, nhưng thêm trạng thái, độ trễ và độ phức tạp cho thiết bị trung gian.

### 6.3. So sánh các biện pháp

| Biện pháp | Vị trí | Tác dụng chính | Giới hạn |
|---|---|---|---|
| SYN Cookie | TCP stack server | Giảm state cần lưu trước ACK cuối | Không chặn băng thông/CPU/upstream exhaustion; có thể giới hạn TCP options tùy triển khai. |
| SYN Proxy | Firewall/load balancer | Xác minh handshake ở biên trước khi chuyển đến backend | Thiết bị trung gian phải đủ capacity và cấu hình đúng. |
| Rate limiting | Firewall, router hoặc edge | Giới hạn tốc độ/nguồn/đích theo chính sách | Giới hạn quá chặt có thể chặn client hợp lệ trong flash crowd hoặc NAT lớn. |
| SYN backlog tuning | TCP stack | Hấp thụ thêm yêu cầu chưa hoàn tất trong burst | Không xử lý được tải vượt kéo dài hoặc upstream link bị bão hòa. |
| Accept-loop/worker tuning | Ứng dụng | Giải phóng completed queue nhanh hơn | Không giải quyết trực tiếp SYN backlog bị cạn. |
| Upstream DDoS mitigation | ISP/scrubbing/CDN/edge | Lọc trước khi traffic đến đường truyền/server | Cần dịch vụ và phối hợp hạ tầng; cấu hình phải phù hợp dịch vụ. |

Các biện pháp này bổ sung nhau. Một server được cấu hình SYN Cookie vẫn có thể không truy cập được nếu đường truyền upstream bị bão hòa.

## 7. Giới hạn hàng đợi và cấu hình server

### 7.1. Tăng backlog có thể giúp trong burst hợp lệ

Nếu ứng dụng có burst kết nối hợp lệ, tăng backlog trong giới hạn hệ điều hành có thể giúp hấp thụ các kết nối hoàn tất đang chờ `accept()`. Tăng SYN backlog có thể giúp giữ thêm yêu cầu handshake trong một số tình huống.

Nhưng tăng hàng đợi chỉ tăng khả năng hấp thụ trong thời gian ngắn. Nếu tốc độ yêu cầu kéo dài vượt tốc độ xử lý, hàng đợi lớn hơn chỉ trì hoãn thời điểm đầy và có thể làm client chờ lâu hơn.

### 7.2. Linux: các tham số cần phân biệt

| Tham số | Vai trò khái quát |
|---|---|
| `net.ipv4.tcp_syncookies` | Bật/tắt chế độ SYN Cookie theo hỗ trợ kernel. |
| `net.ipv4.tcp_max_syn_backlog` | Giới hạn liên quan đến yêu cầu kết nối chưa hoàn tất. |
| `net.core.somaxconn` | Giới hạn trên cho backlog mà ứng dụng yêu cầu qua `listen()`. |
| `net.ipv4.tcp_synack_retries` | Số lần thử lại SYN-ACK theo chính sách TCP của kernel. |
| `net.ipv4.tcp_abort_on_overflow` | Ảnh hưởng cách xử lý khi accept queue overflow; cần hiểu kỹ trước khi thay đổi. |

Tên tham số và cách áp dụng có thể thay đổi theo kernel. Đọc tài liệu kernel của phiên bản đang chạy và kiểm tra tác động trước khi điều chỉnh production.

### 7.3. Không tăng mọi giới hạn một cách máy móc

Tăng SYN backlog hoặc accept backlog có thể tăng bộ nhớ dành cho kết nối và giữ thêm state trong thời gian chờ. Nếu nguyên nhân là ứng dụng không accept, CPU bị bão hòa hoặc NIC không nhận kịp, tăng backlog có thể che triệu chứng trong thời gian ngắn mà không giải quyết gốc rễ.

Trước khi đổi cấu hình, xác định hàng đợi nào đang đầy, tốc độ kết nối hợp lệ, thời gian handshake, tốc độ accept và tài nguyên bộ nhớ/CPU.

## 8. Chẩn đoán SYN Flood và quá tải handshake

### 8.1. Đếm trạng thái SYN_RECV

Trên Linux:

```bash
ss -ant state syn-recv
```

Lệnh liệt kê các TCP socket ở trạng thái `SYN_RECV`. Có thể đếm số dòng hoặc theo dõi theo thời gian. Số lượng cao bất thường là một dấu hiệu, nhưng không tự chứng minh có tấn công; server tải cao hoặc client có packet loss cũng có thể làm trạng thái này tăng.

Xem listener và queue:

```bash
ss -lnt
```

Với listener Linux, `Recv-Q` thường phản ánh số kết nối đã hoàn tất đang chờ `accept()`, còn `Send-Q` hiển thị backlog tối đa hiện được áp dụng. Cách hiển thị chi tiết phụ thuộc phiên bản `ss`/kernel.

### 8.2. Theo dõi counter TCP

```bash
nstat -az | grep -E 'Syncookies|ListenOverflows|ListenDrops|TCPReqQFull'
```

Các counter hữu ích tùy kernel có thể gồm:

- `TcpExtSyncookiesSent`: số SYN Cookie được gửi.
- `TcpExtSyncookiesRecv`: số ACK/cookie hợp lệ được nhận và xử lý.
- `TcpExtSyncookiesFailed`: số lần xác minh cookie thất bại.
- `TcpExtListenOverflows`: số lần listen queue overflow được ghi nhận.
- `TcpExtListenDrops`: số lần yêu cầu kết nối bị drop liên quan listen queue.
- `TcpExtTCPReqQFullDoCookies` hoặc `TcpExtTCPReqQFullDrop`: counter liên quan đầy request queue và hành động cookie/drop trên một số kernel.

Không phải kernel nào cũng xuất hiện đầy đủ mọi counter hoặc cùng tên. Dùng `nstat -az` để xem tên thật trên hệ thống, ghi lại delta và đối chiếu với log ứng dụng.

### 8.3. Capture SYN và SYN-ACK

Có thể thu header TCP ở interface server:

```bash
sudo tcpdump -ni eth0 'tcp[tcpflags] & (tcp-syn|tcp-ack) != 0'
```

Trong Wireshark, filter tham khảo:

```text
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.analysis.retransmission
```

Quan sát tỷ lệ SYN đến, SYN-ACK phát ra và ACK cuối quay lại. Một lượng lớn SYN không có handshake hoàn tất cần được đối chiếu với source distribution, packet loss, route bất đối xứng, firewall và client hợp lệ.

### 8.4. Phân biệt tấn công với flash crowd

Flash crowd là lượng client hợp lệ tăng đột ngột, ví dụ khi một dịch vụ được quảng bá hoặc sự kiện lớn bắt đầu. Nó cũng có thể làm queue và CPU tăng.

| Tín hiệu | Câu hỏi điều tra |
|---|---|
| Nhiều SYN từ nhiều mạng | Có tương ứng với chiến dịch truy cập/traffic hợp lệ không? |
| SYN tăng nhưng ACK cuối giảm | Có packet loss chiều về, firewall state issue hoặc nguồn không hoàn tất handshake không? |
| `SYN_RECV` tăng và syncookie counter tăng | SYN backlog có đang chịu áp lực? Tỷ lệ cookie được xác minh ra sao? |
| ListenOverflows tăng nhưng SYN_RECV không cao | Accept queue có thể đầy do ứng dụng accept chậm. |
| NIC/CPU/upstream link bão hòa | Có thể là volumetric flood vượt khả năng xử lý trước khi TCP stack áp dụng cookie. |
| Nhiều request từ cùng NAT/proxy | Có thể nhiều người dùng hợp lệ dùng chung địa chỉ nguồn; tránh chặn theo IP đơn giản. |

### 8.5. Đo baseline và delta

Ghi lại số SYN/s, handshake completion rate, số `SYN_RECV`, counter syncookie/listen, accept latency, CPU/softirq, NIC drops và tỷ lệ kết nối hợp lệ thất bại. So sánh các khoảng thời gian tương đương và lưu mốc trước/sau thay đổi.

Không chỉ dựa vào một snapshot. Counter tích lũy cần được đọc theo delta; trạng thái queue thay đổi nhanh và có thể bỏ lỡ nếu chỉ kiểm tra một lần.

## 9. Phòng vệ nhiều lớp

### 9.1. Bật và xác minh SYN Cookie

Trên Linux, kiểm tra cấu hình:

```bash
sysctl net.ipv4.tcp_syncookies
```

Nếu chính sách hệ thống yêu cầu bật, thay đổi cấu hình qua quy trình quản trị đã được kiểm thử và quản lý cấu hình. Không áp dụng lệnh thay đổi kernel parameter một cách mù quáng trên máy production; cần xác minh phiên bản kernel, workload và baseline.

Sau khi bật, theo dõi counter `SyncookiesSent/Recv/Failed` cùng tỷ lệ handshake hoàn tất. Mục tiêu là xác minh cơ chế bảo vệ hoạt động khi cần và không làm giảm khả năng kết nối hợp lệ.

### 9.2. Giới hạn lưu lượng ở biên

Firewall hoặc edge provider có thể áp dụng rate limit và lọc theo dịch vụ, giao thức, nguồn hoặc đặc điểm traffic. Chính sách cần tính đến NAT/proxy lớn, health check và flash crowd để tránh chặn người dùng hợp lệ.

Rate limit quá thấp ở server có thể gây false positive khi nhiều người dùng chia sẻ một public IP. Trong volumetric attack, lọc tại upstream hoặc dịch vụ scrubbing thường hiệu quả hơn vì packet đã làm nghẽn đường truyền trước khi đến host.

### 9.3. SYN Proxy hoặc load balancer

Một firewall/load balancer có thể xác minh handshake trước khi chuyển kết nối đến backend. Thiết bị phải đủ capacity cho packet rate và trạng thái kiểm tra, có cấu hình timeout phù hợp và tránh trở thành điểm nghẽn mới.

Kiểm tra tính tương thích với TCP options, proxy protocol, source address preservation và health check trước khi triển khai.

### 9.4. Tối ưu accept path

Nếu accept queue đầy do ứng dụng chậm, hãy xem:

- Listener có gọi `accept()` đều đặn không?
- Có worker pool đủ khả năng tiếp nhận connection mới không?
- Công việc nặng có diễn ra đồng bộ trước khi accept tiếp không?
- Có giới hạn file descriptor hoặc process/thread nào bị chạm không?
- Có quá nhiều connection churn do client reconnect liên tục không?

Một accept loop nhanh có thể nhận socket mới rồi chuyển xử lý sang worker, nhưng worker queue cũng cần giới hạn để tránh chuyển quá tải từ kernel sang ứng dụng.

### 9.5. Bảo vệ upstream và địa chỉ nguồn

Nếu băng thông Internet hoặc router biên bị bão hòa, SYN Cookie trên server không thể khôi phục packet đã bị drop trước khi đến host. Phối hợp ISP, CDN, DDoS scrubbing hoặc cloud edge để lọc trước đường truyền có thể cần thiết.

Lọc địa chỉ nguồn giả mạo ở mạng phát (BCP 38/84) giúp giảm spoofed traffic. Server operator nên phối hợp với nhà cung cấp mạng thay vì kỳ vọng host firewall tự giải quyết spoofing toàn Internet.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| SYN backlog và accept queue là một | SYN backlog chứa handshake chưa hoàn tất; accept queue chứa kết nối đã hoàn tất đang chờ ứng dụng nhận. |
| Tăng `listen(backlog)` luôn chống được SYN Flood | Nó chủ yếu liên quan completed queue; SYN backlog có giới hạn và cơ chế riêng. |
| SYN Cookie chặn mọi DDoS | Cookie giảm state half-open, nhưng không ngăn bão hòa băng thông, CPU, NIC hoặc upstream. |
| SYN Cookie tạo connection state ngay khi nhận SYN | Ý tưởng cốt lõi là trì hoãn tạo state đầy đủ đến khi ACK cookie hợp lệ quay lại. |
| Bật `tcp_syncookies=1` nghĩa cookie luôn được dùng | Cấu hình bật không có nghĩa counter cookie luôn tăng; thường cần áp lực lên SYN queue để kích hoạt. |
| Có nhiều `SYN_RECV` chắc chắn là SYN Flood | Có thể do burst hợp lệ, packet loss hoặc server chậm; cần kết hợp nhiều tín hiệu. |
| Syncookie giải quyết accept queue đầy | Không. Kết nối sau handshake vẫn phải được ứng dụng accept. |
| Tăng backlog vô hạn là tốt | Queue lớn tiêu thụ tài nguyên và có thể tăng thời gian chờ; cần xác định nút thắt trước. |
| Chặn mọi IP có nhiều SYN là an toàn | NAT/proxy có thể đại diện nhiều client hợp lệ; cần chính sách theo ngữ cảnh và upstream telemetry. |
| SYN Proxy và SYN Cookie giống hệt nhau | Cookie nằm trong TCP stack đích; SYN Proxy xác minh handshake tại thiết bị trung gian. |

## 11. Quy trình xử lý sự cố

Khi dịch vụ TCP khó nhận kết nối mới, thực hiện theo thứ tự:

1. Xác nhận phạm vi ảnh hưởng: một listener hay nhiều dịch vụ; một vùng mạng hay toàn hệ thống.
2. Kiểm tra link, NIC drops, CPU/softirq, firewall/conntrack và băng thông upstream.
3. Đếm `SYN_RECV`, xem `ss -lnt` và xác định SYN backlog hay accept queue đang chịu áp lực.
4. Ghi delta của `SyncookiesSent/Recv/Failed`, `ListenOverflows`, `ListenDrops` và counter có sẵn.
5. Capture SYN, SYN-ACK và ACK cuối ở server hoặc edge; xem handshake completion rate và retransmission.
6. Đối chiếu source distribution, route bất đối xứng, packet loss, health check và lịch sự kiện traffic hợp lệ.
7. Nếu SYN backlog bị cạn, xác minh SYN Cookie/SYN Proxy và năng lực edge; nếu accept queue đầy, điều tra accept loop/worker.
8. Nếu upstream bị bão hòa, phối hợp ISP hoặc dịch vụ DDoS mitigation để lọc trước host.
9. Thay đổi từng chính sách, ghi lại cấu hình cũ và đo lại tỷ lệ kết nối hợp lệ, latency và counter.
10. Sau sự cố, lưu timeline, counter delta, packet capture phù hợp và biện pháp đã xác minh để cập nhật runbook.

## 12. Tự kiểm tra

**Tình huống 1:** Server nhận SYN, gửi SYN-ACK nhưng không nhận ACK cuối. Trạng thái nào có thể được giữ và vì sao nó tiêu tốn tài nguyên?

**Gợi ý:** Server có thể giữ yêu cầu ở `SYN_RECV` để chờ ACK cuối hoặc retransmit SYN-ACK. Mỗi yêu cầu chiếm state/timer và tài nguyên hàng đợi.

**Tình huống 2:** `SYN_RECV` thấp nhưng `ListenOverflows` tăng và `Recv-Q` listener gần giới hạn. Nên điều tra điều gì trước?

**Gợi ý:** Accept queue có thể đầy vì ứng dụng không gọi `accept()` đủ nhanh. Kiểm tra accept loop, worker, file descriptor và thời gian xử lý connection.

**Tình huống 3:** `tcp_syncookies` được bật nhưng `SyncookiesSent` không tăng. Điều đó có chứng minh cấu hình sai không?

**Gợi ý:** Không. Cơ chế có thể chỉ phát cookie khi SYN backlog chịu áp lực/overflow. Kiểm tra counter trong khoảng có tải và tài liệu kernel đang chạy.

**Tình huống 4:** SYN Cookie đang hoạt động nhưng client vẫn không truy cập được vì đường truyền upstream bão hòa. Vì sao?

**Gợi ý:** Cookie giảm state half-open tại TCP stack, nhưng không thể khôi phục packet bị drop hoặc băng thông đã bị chiếm trước khi đến server. Cần upstream filtering/scrubbing.

**Tình huống 5:** Có lượng SYN tăng đột ngột từ một địa chỉ public lớn. Có nên chặn ngay địa chỉ đó không?

**Gợi ý:** Chưa đủ căn cứ. Địa chỉ có thể là NAT/proxy của nhiều client hợp lệ. Đối chiếu handshake completion, nguồn traffic, lịch sự kiện và chính sách rate limit.

**Tình huống 6:** Tăng `tcp_max_syn_backlog` nhưng lỗi kết nối vẫn tiếp diễn và ứng dụng accept rất chậm. Vì sao thay đổi không giải quyết gốc rễ?

**Gợi ý:** Tham số này liên quan yêu cầu chưa hoàn tất; ứng dụng accept chậm làm completed queue đầy. Cần xử lý accept path và worker capacity.

## Kết luận

SYN Flood gây áp lực lên trạng thái handshake chưa hoàn tất, còn accept queue đầy thường phản ánh ứng dụng không nhận kết nối đã thiết lập đủ nhanh. SYN Cookie dùng ISN trong SYN-ACK để xác minh ACK cuối trước khi tạo state đầy đủ, giúp giảm nguy cơ cạn SYN backlog. Nó không thay thế SYN Proxy, rate limiting, upstream DDoS mitigation hoặc một accept loop khỏe mạnh. Khi điều tra, hãy đo riêng `SYN_RECV`, accept queue, syncookie/listen counters, NIC/CPU và tỷ lệ handshake hoàn tất. Chỉ điều chỉnh backlog hoặc firewall sau khi xác định đúng hàng đợi và điểm nghẽn, rồi kiểm chứng bằng delta counter và kết nối hợp lệ.
