# `ss` và `netstat`: cổng, trạng thái và hàng đợi socket

Khi một ứng dụng không thể mở cổng, client kết nối nhưng không nhận phản hồi, hoặc server có nhiều kết nối treo, bước đầu tiên là xem trạng thái socket ngay trên máy đang chạy dịch vụ. Trên Linux, `ss` là công cụ hiện đại để đọc socket table; `netstat` vẫn phổ biến trên nhiều hệ thống cũ và có sẵn trên Windows với cú pháp khác.

Hai công cụ cho biết socket nào đang lắng nghe, kết nối TCP đang ở trạng thái nào, địa chỉ/cổng local và peer, process nào sở hữu socket (nếu có quyền), cùng một số thông tin về hàng đợi. Chúng giúp thu hẹp phạm vi sự cố, nhưng không thay thế packet capture: socket table mô tả trạng thái ở host tại thời điểm quan sát, không cho biết đầy đủ packet nào đã đi qua từng router hoặc middlebox.

Sau bài học, bạn có thể:

- Dùng `ss` để liệt kê TCP listener, TCP connection và UDP socket trên Linux.
- Dùng `netstat` trên Linux/Windows và hiểu khác biệt nền tảng.
- Đọc `Local Address`, `Peer Address`, `State`, `Recv-Q` và `Send-Q`.
- Phân biệt các trạng thái TCP như `LISTEN`, `SYN-SENT`, `ESTAB`, `CLOSE-WAIT` và `TIME-WAIT`.
- Giải thích ý nghĩa hàng đợi accept, receive queue và send queue.
- Tìm process đang giữ một port và phát hiện bind conflict.
- Chẩn đoán backlog, ứng dụng đọc chậm, kết nối đóng không đúng và UDP endpoint.
- Kết hợp `ss`, `netstat`, `lsof`, PowerShell và packet capture để kiểm tra giả thuyết.

## 1. Socket table cho biết điều gì?

Socket là endpoint giao tiếp mà ứng dụng dùng để gửi/nhận dữ liệu. Hệ điều hành giữ trạng thái socket và cung cấp các thông tin như địa chỉ local, port local, peer, protocol, trạng thái TCP và bộ đệm.

Một socket TCP có thể là:

- **Listening socket:** server đã bind và listen, đang chờ kết nối mới.
- **Connecting socket:** client đã gọi `connect()` và đang thiết lập kết nối.
- **Established socket:** kết nối TCP đã thiết lập, có một peer cụ thể.
- **Closing socket:** một hoặc cả hai phía đang kết thúc kết nối.

Một UDP socket thường bind vào local address/port và nhận datagram từ nhiều peer. UDP không có trạng thái TCP như `ESTABLISHED`; Linux thường hiển thị socket UDP chưa gắn peer là `UNCONN`. Nếu ứng dụng gọi `connect()` trên UDP socket, kernel gắn peer mặc định ở mức API nhưng vẫn không thực hiện TCP handshake.

Ví dụ mô hình:

```text
TCP server
  0.0.0.0:8080  LISTEN
       |
       +-- 192.0.2.10:8080 <-> 198.51.100.20:53001  ESTAB
       +-- 192.0.2.10:8080 <-> 198.51.100.21:53002  ESTAB

UDP service
  0.0.0.0:50000  UNCONN
  (một socket có thể nhận datagram từ nhiều peer)
```

## 2. `ss` trên Linux

`ss` thuộc bộ công cụ `iproute2` và thường có sẵn trên các bản phân phối Linux hiện đại. Nó truy vấn thông tin socket từ kernel và thường nhanh, giàu bộ lọc hơn `netstat` cũ.

### Các lệnh thường dùng

```bash
# TCP listener, hiển thị số và process
sudo ss -ltnp

# Tất cả TCP socket, kể cả listener
sudo ss -tanp

# UDP socket
sudo ss -uanp

# Tóm tắt socket theo protocol/state
ss -s

# Chỉ TCP connection đã thiết lập
ss -tan state established

# Chỉ socket TCP ở TIME-WAIT
ss -tan state time-wait

# Chỉ socket TCP ở CLOSE-WAIT
ss -tan state close-wait
```

Ý nghĩa một số option:

| Option | Ý nghĩa |
|---|---|
| `-l` | Chỉ socket đang lắng nghe (với TCP) hoặc socket đang chờ datagram (với UDP) |
| `-a` | Hiển thị tất cả socket phù hợp, gồm listener và socket không lắng nghe |
| `-t` | TCP |
| `-u` | UDP |
| `-n` | Hiển thị địa chỉ/cổng dạng số, không phân giải DNS hoặc service name |
| `-p` | Hiển thị process/PID và file descriptor nếu có quyền |
| `-s` | Thống kê tổng hợp theo socket/protocol |
| `-o` | Hiển thị thông tin timer của TCP |
| `-i` | Hiển thị thông tin TCP nội bộ mở rộng |
| `-m` | Hiển thị thông tin bộ nhớ socket |
| `-4` / `-6` | Chỉ IPv4 hoặc IPv6 |

`-p` có thể cần quyền root hoặc quyền quan sát process tương ứng. Không có thông tin process không đồng nghĩa socket không thuộc process nào; có thể chỉ là thiếu quyền hoặc socket thuộc namespace khác.

## 3. Đọc output của `ss`

Ví dụ minh họa:

```text
State   Recv-Q  Send-Q  Local Address:Port  Peer Address:Port  Process
LISTEN  0       128     0.0.0.0:8080        0.0.0.0:*
ESTAB   0       0       192.0.2.10:8080    198.51.100.20:53001
```

Các cột:

- **State:** trạng thái TCP hoặc trạng thái socket được công cụ hiển thị.
- **Recv-Q:** dữ liệu/connection đang chờ ở phía nhận, với ý nghĩa khác nhau tùy socket listener hay connection đã thiết lập.
- **Send-Q:** dữ liệu đang chờ gửi/được xác nhận, hoặc giới hạn backlog với listener.
- **Local Address:Port:** địa chỉ và port local mà socket bind hoặc sử dụng.
- **Peer Address:Port:** địa chỉ và port của đầu bên kia; listener thường hiển thị wildcard `*`.
- **Process:** tên process, PID và FD nếu quyền cho phép.

### Recv-Q và Send-Q trên TCP established

Với một TCP connection đã thiết lập, các giá trị thường được diễn giải như sau:

- `Recv-Q`: số byte đã nhận từ peer nhưng ứng dụng chưa đọc khỏi receive buffer.
- `Send-Q`: số byte đã được gửi vào TCP nhưng chưa được peer xác nhận, theo cách công cụ/kernel báo cáo.

Nếu `Recv-Q` tăng liên tục, ứng dụng có thể đọc socket chậm, bị block ở xử lý khác hoặc không gọi `recv()` đủ nhanh. Nếu `Send-Q` tăng và kéo dài, peer có thể đọc chậm, đường truyền có vấn đề, congestion xảy ra hoặc ACK bị trì hoãn/mất. Cần kiểm tra thêm RTT, retransmission, cửa sổ nhận và packet capture.

### Recv-Q và Send-Q trên listener

Với Linux `ss` và các bản `netstat` thường gặp, listener hiển thị thông tin hàng đợi kết nối đang chờ `accept()` và giới hạn backlog được cấu hình/được kernel áp dụng. Trong output listener, `Recv-Q` thường biểu thị số connection đang nằm trong accept queue; `Send-Q` biểu thị giới hạn backlog. Chi tiết và cách trình bày có thể khác giữa kernel/tool version.

Hàng đợi kết nối hoàn tất chờ ứng dụng `accept()` khác với SYN queue chứa các kết nối đang trong quá trình bắt tay. Vì vậy, không suy ra toàn bộ tình trạng SYN backlog chỉ từ một cột `Recv-Q`. Khi nghi ngờ SYN flood hoặc listen overflow, kết hợp `nstat`, `netstat -s`, kernel counters và packet capture.

## 4. Lọc socket theo port, địa chỉ và trạng thái

`ss` có bộ lọc biểu thức cho địa chỉ và port. Ví dụ:

```bash
# Process đang listen TCP port 8080
sudo ss -ltnp 'sport = :8080'

# Socket TCP có source hoặc destination port 443
ss -tan '( sport = :443 or dport = :443 )'

# Kết nối đến một địa chỉ peer cụ thể
ss -tan dst 198.51.100.20

# Socket TCP gắn với một local address
ss -tan src 192.0.2.10

# Listener IPv6
ss -ltnp -6

# UDP socket ở port 50000
sudo ss -uanp 'sport = :50000'
```

Filter của `ss` có cú pháp riêng; không sao chép nguyên xi display filter của Wireshark. Nếu biểu thức phức tạp không chạy trên phiên bản đang dùng, kiểm tra `man ss` hoặc bắt đầu với lệnh đơn giản rồi thu hẹp từng bước.

## 5. Các trạng thái TCP cần nhận biết

Socket table hữu ích khi biết trạng thái TCP nói lên điều gì.

| State | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| `LISTEN` | Server đang chờ kết nối mới | Bind address, port, backlog, process sở hữu |
| `SYN-SENT` | Client đã gửi SYN và đang chờ phản hồi | Route, firewall, server listener, SYN/SYN-ACK trong capture |
| `SYN-RECV` | Server đã nhận SYN và đang chờ ACK hoàn tất handshake | SYN queue, client ACK, SYN flood hoặc packet loss |
| `ESTAB` / `ESTABLISHED` | Kết nối đã thiết lập | Queue, RTT, retransmission, ứng dụng đọc/ghi |
| `FIN-WAIT-1` | Local đã gửi FIN và chờ ACK/FIN từ peer | Peer có nhận FIN và phản hồi không |
| `FIN-WAIT-2` | FIN local đã được ACK, chờ peer gửi FIN | Peer còn mở chiều gửi hay ứng dụng peer chưa đóng |
| `CLOSE-WAIT` | Local đã nhận FIN từ peer, chờ ứng dụng local đóng socket | Ứng dụng có quên close hoặc giữ connection không |
| `CLOSING` | Hai phía gửi FIN gần như đồng thời | Trình tự đóng và timing |
| `LAST-ACK` | Local đã gửi FIN sau khi nhận FIN từ peer, chờ ACK cuối | ACK có về không, packet loss hoặc peer path |
| `TIME-WAIT` | Endpoint giữ trạng thái sau khi active close | Connection churn, port reuse và thời gian tồn tại state |
| `CLOSED` | Không còn connection TCP hoạt động | Thường không xuất hiện như socket đang mở trong bảng |

### `CLOSE-WAIT` kéo dài

`CLOSE-WAIT` có nghĩa TCP stack local đã nhận FIN từ peer, nhưng ứng dụng local chưa đóng socket. Một vài socket ở `CLOSE-WAIT` có thể là bình thường trong lúc ứng dụng đang hoàn tất xử lý. Nếu số lượng tăng liên tục và không giảm, có thể ứng dụng bỏ quên cleanup hoặc worker bị kẹt.

### `TIME-WAIT` không đồng nghĩa FD leak

`TIME-WAIT` thường xuất hiện sau khi endpoint active close. Kernel giữ state trong một khoảng thời gian để xử lý segment cũ và ACK cuối. Socket descriptor của ứng dụng có thể đã được đóng; `TIME-WAIT` không tự chứng minh process còn giữ FD.

## 6. Phân tích listen backlog

TCP server gọi `listen(backlog)` để yêu cầu kernel quản lý hàng đợi kết nối. Trên Linux, backlog chịu ảnh hưởng của giới hạn kernel như `net.core.somaxconn`; hàng đợi SYN có giới hạn và cơ chế riêng. Giá trị truyền vào `listen()` có thể bị kernel giới hạn.

Kiểm tra listener:

```bash
sudo ss -ltnp 'sport = :8080'
```

Nếu `Recv-Q` của listener thường xuyên gần `Send-Q`, accept queue có thể đang đầy hoặc ứng dụng accept chậm. Nhưng phải kết hợp với counter kernel và tốc độ accept để kết luận.

Các counter Linux có thể xem bằng:

```bash
nstat -az | grep -E 'ListenOverflows|ListenDrops|Syncookies|TCPReqQFull'
netstat -s
```

Tên counter có thể thay đổi theo kernel. `ListenOverflows`/`ListenDrops` tăng là dấu hiệu cần điều tra listen queue pressure; các counter SYN cookies và request queue giúp xem tình trạng SYN backlog. Không chỉ tăng backlog mà không kiểm tra worker/accept loop, vì ứng dụng chậm accept có thể tiếp tục tạo quá tải.

### Phân biệt SYN queue và accept queue

- **SYN queue:** giữ trạng thái các kết nối đang trong quá trình bắt tay, thường sau khi server nhận SYN và gửi SYN-ACK.
- **Accept queue:** giữ kết nối đã hoàn tất bắt tay, chờ ứng dụng gọi `accept()`.

`ss` hiển thị thông tin listener nhưng không phải mọi kernel/tool đều trình bày hai queue riêng thành hai cột. Dùng counter, `tcpdump` và metric ứng dụng để xác định queue nào đang bị áp lực.

## 7. UDP socket và hàng đợi nhận

UDP không có TCP state machine. Một UDP socket bind vào port thường xuất hiện với trạng thái `UNCONN`, dù ứng dụng có thể gửi/nhận datagram bình thường.

```bash
sudo ss -uanp
sudo ss -uanp 'sport = :50000'
```

Một UDP socket có thể nhận datagram từ nhiều peer. `ss` cho biết socket local và process sở hữu, nhưng không liệt kê từng datagram đang nằm trong buffer như một danh sách connection TCP.

Nếu receiver xử lý chậm, receive buffer của socket có thể đầy và kernel drop datagram mới. Để điều tra:

- Xem socket UDP có bind đúng địa chỉ/port không.
- Kiểm tra `Recv-Q`/memory thông tin mà kernel/tool cung cấp.
- Xem UDP receive errors và buffer errors trong `netstat -su` hoặc `/proc/net/snmp` trên Linux.
- So sánh packet capture tại interface với counter ứng dụng nhận được.
- Kiểm tra `SO_RCVBUF`, tốc độ đọc socket và queue nội bộ của ứng dụng.

Không có một UDP connection cho mỗi client trừ khi ứng dụng tự xây dựng session hoặc dùng socket riêng. UDP `connect()` đặt peer mặc định cho socket; nó không biến UDP thành TCP.

## 8. Xem TCP timers và thông tin mở rộng với `ss`

`ss -o` có thể hiển thị timer liên quan TCP; `ss -i` hiển thị thêm thông tin nội bộ như RTT, retransmission và congestion control tùy kernel.

```bash
# TCP timer
ss -tanpo

# Thông tin TCP mở rộng cho established socket
ss -ti state established

# Kết hợp memory information
ss -tamn
```

Thông tin có thể gồm:

- RTT và RTT variance ước lượng.
- Congestion window (`cwnd`) và advertised receive window.
- Retransmission counters hoặc trạng thái retransmission.
- RTO/timer đang chạy.
- Congestion control algorithm.
- Socket memory và buffer allocation.

Trường hiển thị phụ thuộc kernel, quyền và phiên bản `iproute2`. Đây là snapshot tại thời điểm chạy lệnh; giá trị thay đổi theo traffic. Dùng packet capture hoặc telemetry theo thời gian nếu cần phân tích chuỗi sự kiện.

## 9. Đọc socket memory với `ss -m`

`ss -m` hiển thị memory accounting của socket trên Linux. Output thường có dạng `skmem:(r...,rb...,t...,tb...,f...,w...,o...,bl...,d...)`.

Các trường thường gặp:

| Trường | Ý nghĩa khái quát |
|---|---|
| `r` | Bộ nhớ receive đang được socket sử dụng |
| `rb` | Giới hạn receive buffer |
| `t` | Bộ nhớ transmit đang được socket sử dụng |
| `tb` | Giới hạn send buffer |
| `f` | Bộ nhớ forward allocation |
| `w` | Bộ nhớ send queue đang chờ |
| `o` | Bộ nhớ cho các tùy chọn socket |
| `bl` | Bộ nhớ backlog |
| `d` | Số packet drop được socket accounting ghi nhận, nếu trường có sẵn |

Tên và cách accounting có thể khác theo kernel. Không cộng các trường này như thể tất cả là payload bytes; chúng là số liệu memory accounting. Đối chiếu với `SO_RCVBUF`, `SO_SNDBUF`, kernel counters và metric ứng dụng trước khi kết luận thiếu bộ nhớ.

## 10. `netstat` trên Linux

`netstat` thuộc gói `net-tools`. Nhiều hệ thống Linux hiện đại khuyến nghị `ss`, nhưng `netstat` vẫn hữu ích khi làm việc với máy cũ hoặc tài liệu vận hành hiện có.

```bash
# Tất cả TCP/UDP socket, dạng số
netstat -an

# TCP listener
sudo netstat -lntp

# Tất cả TCP connection
sudo netstat -antp

# UDP endpoint
sudo netstat -anup

# Thống kê protocol
netstat -s

# Thống kê riêng TCP hoặc UDP
netstat -st
netstat -su

# Bảng route và interface counters
netstat -rn
netstat -i
```

Các option thường gặp:

| Option | Ý nghĩa |
|---|---|
| `-a` | Tất cả socket hoặc endpoint |
| `-n` | Không phân giải tên |
| `-t` | TCP |
| `-u` | UDP |
| `-l` | Listening socket |
| `-p` | PID/program name nếu quyền cho phép |
| `-s` | Thống kê protocol |
| `-r` | Bảng route |
| `-i` | Thống kê interface |

`netstat` output và option có thể khác theo hệ điều hành và bản build. Trên Linux, một số thông tin process yêu cầu quyền root. `netstat -s` cung cấp counter tích lũy; cần ghi hai lần theo thời gian hoặc so sánh trước/sau phép thử để biết counter có tăng hay không.

## 11. `netstat` trên Windows

Windows có lệnh `netstat` tích hợp. Một số option thường dùng:

```powershell
# Tất cả connection và listener, dạng số
netstat -ano

# Chỉ TCP
netstat -ano -p tcp

# Chỉ UDP endpoint
netstat -ano -p udp

# Hiển thị executable (cần quyền phù hợp)
netstat -abno

# Thống kê protocol
netstat -s

# Bảng route
netstat -r
```

Ý nghĩa:

- `-a`: hiển thị connection và listening port.
- `-n`: địa chỉ/cổng dạng số.
- `-o`: hiển thị PID sở hữu connection.
- `-b`: hiển thị executable liên quan; thường cần quyền quản trị và có thể chạy chậm.
- `-p tcp` hoặc `-p udp`: lọc protocol.
- `-s`: thống kê theo protocol.
- `-r`: bảng route.

Ví dụ output TCP:

```text
Proto  Local Address       Foreign Address      State        PID
TCP    0.0.0.0:8080        0.0.0.0:0            LISTENING    4321
TCP    192.0.2.10:8080     198.51.100.20:53001  ESTABLISHED  4321
```

Sau khi lấy PID, có thể tra process:

```powershell
Get-Process -Id 4321
```

`netstat -ano` không cung cấp đầy đủ queue/memory detail như `ss -m` trên Linux. Dùng thêm `Get-NetTCPConnection`, `Get-NetUDPEndpoint`, `Get-Process` và công cụ Event/Performance Monitor khi cần.

## 12. PowerShell: cách lọc socket rõ ràng hơn

PowerShell NetTCPIP cmdlets giúp truy vấn connection có cấu trúc:

```powershell
# Tất cả TCP connection
Get-NetTCPConnection

# TCP listener tại port 8080
Get-NetTCPConnection -LocalPort 8080 -State Listen

# Kết nối established đến một peer
Get-NetTCPConnection -RemoteAddress 198.51.100.20 -State Established

# UDP endpoint tại port 50000
Get-NetUDPEndpoint -LocalPort 50000

# Tra process từ PID
Get-Process -Id 4321
```

Để xem cột quan trọng:

```powershell
Get-NetTCPConnection -LocalPort 8080 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Tên state trong Windows có thể khác cách viết rút gọn của Linux `ss`, ví dụ `Listen`, `Established`, `TimeWait` hoặc `CloseWait`. Không so sánh chuỗi state theo kiểu phân biệt hoa thường mà không chuẩn hóa.

## 13. Tìm process đang giữ port và bind conflict

Một lỗi phổ biến là ứng dụng báo `Address already in use` hoặc `Only one usage of each socket address...` khi bind port. Hãy tìm process đang giữ port trước khi kết luận port bị firewall chặn.

### Linux

```bash
sudo ss -ltnp 'sport = :8080'
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

Nếu thấy PID/program, kiểm tra process và cấu hình service manager. Đừng kill process chỉ vì nó giữ port; xác nhận đó là instance cũ, service khác hay listener hợp lệ.

### Windows

```powershell
netstat -ano -p tcp | Select-String ':8080'
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Sau đó:

```powershell
Get-Process -Id <PID>
```

Nếu PID là `4`/System, port có thể do thành phần kernel hoặc dịch vụ hệ thống sở hữu. Dùng công cụ phù hợp để xác định service, không dừng process hệ thống tùy tiện.

## 14. Wildcard address và port binding

Một listener `0.0.0.0:8080` thường bind trên mọi IPv4 interface phù hợp. Một listener `127.0.0.1:8080` chỉ nhận traffic loopback. Một listener gắn với IP cụ thể chỉ nhận trên địa chỉ đó.

Với IPv6, `:::8080` thường biểu thị wildcard IPv6. Việc socket IPv6 có nhận IPv4-mapped connection hay không phụ thuộc `IPV6_V6ONLY` và cấu hình hệ điều hành.

Ví dụ:

| Local endpoint | Ý nghĩa thường gặp |
|---|---|
| `127.0.0.1:8080` | Chỉ loopback IPv4 |
| `192.0.2.10:8080` | Địa chỉ IPv4 cụ thể trên host |
| `0.0.0.0:8080` | Wildcard IPv4 |
| `[::1]:8080` | Loopback IPv6 |
| `[::]:8080` hoặc `:::8080` | Wildcard IPv6; dual-stack phụ thuộc cấu hình |

Socket có thể không bind được nếu địa chỉ không được gán trên host hoặc port bị chiếm theo quy tắc reuse. `SO_REUSEADDR`/`SO_REUSEPORT` có semantics khác nhau giữa OS; không dùng chúng để che một bind conflict khi chưa hiểu mục tiêu.

## 15. Chẩn đoán bằng trạng thái và queue

### Trường hợp A: service không mở được port

1. Xem listener bằng `ss -ltnp 'sport = :PORT'` hoặc `Get-NetTCPConnection`.
2. Nếu có listener, xác định PID và process.
3. Kiểm tra địa chỉ bind: loopback, wildcard hay IP cụ thể.
4. Kiểm tra IPv4/IPv6 và port reuse.
5. Xem log lỗi bind chính xác của ứng dụng.

### Trường hợp B: client không kết nối được

1. Xác nhận server có `LISTEN` trên đúng IP/port/protocol.
2. Kiểm tra client có `SYN-SENT` kéo dài không.
3. Kiểm tra server có thấy `SYN-RECV` không.
4. Capture SYN/SYN-ACK/ACK ở hai đầu để phân biệt route, firewall, listener và return path.
5. Kiểm tra security group, host firewall, NAT và load balancer.

Nếu không có listener, packet SYN đến host có thể bị RST hoặc drop tùy firewall/kernel. Socket table chỉ cho biết listener local; không chứng minh packet từ client đã đến host.

### Trường hợp C: server có nhiều `CLOSE-WAIT`

1. Lọc `ss -tan state close-wait`.
2. Xem PID/FD và process đang giữ socket.
3. Kiểm tra code path nhận EOF (`recv()` trả `b""`) có đóng socket không.
4. Kiểm tra worker có bị giữ trong queue, callback hoặc exception path không.
5. Theo dõi số lượng theo thời gian để phân biệt burst bình thường với leak.

### Trường hợp D: listener queue tăng

1. Xem `Recv-Q` và `Send-Q` trên listener.
2. Kiểm tra accept loop có bị block bởi xử lý request hoặc enqueue job không.
3. Xem worker count, queue depth và thời gian xử lý.
4. Kiểm tra `ListenOverflows`/`ListenDrops` hoặc counter tương ứng.
5. Điều chỉnh accept architecture/backpressure trước khi tăng backlog một cách mù quáng.

### Trường hợp E: UDP datagram bị mất

1. Xác nhận UDP socket bind đúng local address/port bằng `ss -uanp`.
2. Capture tại interface để xác nhận packet đến host.
3. Kiểm tra UDP receive buffer, socket drop counters và ứng dụng có đọc đủ nhanh không.
4. Kiểm tra queue nội bộ bounded queue và metric drop của ứng dụng.
5. Kiểm tra firewall, NAT timeout và rate limiting.

## 16. Socket queue không phải packet capture

`ss` và `netstat` cung cấp snapshot socket state. Chúng không cho thấy đầy đủ:

- Packet nào bị drop ở router hoặc firewall trên đường đi.
- Một TCP segment cụ thể có retransmit bao nhiêu lần.
- Nội dung payload ứng dụng.
- Packet có đến NIC nhưng bị loại trước khi được gắn vào socket hay không.
- Flow mapping đang nằm trong NAT/load balancer bên ngoài host.

Kết hợp công cụ:

| Câu hỏi | Công cụ phù hợp |
|---|---|
| Process nào giữ port? | `ss -p`, `lsof`, `netstat -ano`, PowerShell |
| TCP đang ở state nào? | `ss -tan`, `netstat -ant`, `Get-NetTCPConnection` |
| Listener queue có áp lực? | `ss -ltn`, kernel counters, application accept metrics |
| Packet có đến interface? | `tcpdump`, Wireshark, pktmon |
| Có retransmission/duplicate ACK? | Wireshark, TCP info từ `ss -i`, endpoint counters |
| UDP packet bị drop ở socket? | `netstat -su`, `/proc/net/snmp`, socket memory/counters, application metrics |
| NAT/LB mapping còn không? | conntrack hoặc công cụ của load balancer/middlebox |

## 17. Ví dụ đọc một snapshot

Giả sử `ss -tanp` trả về:

```text
State       Recv-Q Send-Q Local Address:Port  Peer Address:Port
LISTEN      12     128    0.0.0.0:8080        0.0.0.0:*
ESTAB       65536  0      10.0.0.5:8080      10.0.2.8:52100
ESTAB       0      32768  10.0.0.5:8080      10.0.2.9:52101
CLOSE-WAIT  0      0      10.0.0.5:8080      10.0.2.10:52102
TIME-WAIT   0      0      10.0.0.5:8080      10.0.2.11:52103
```

Diễn giải có thể:

- Listener có 12 connection đang chờ accept trong accept queue so với backlog hiển thị 128; cần xem xu hướng và accept rate.
- Connection đầu có 65.536 byte trong receive queue chưa được ứng dụng đọc; kiểm tra worker, event loop và tốc độ đọc.
- Connection thứ hai có 32.768 byte trong send queue chưa được peer xác nhận; kiểm tra peer, RTT, retransmission và congestion.
- `CLOSE-WAIT` cho thấy peer đã đóng chiều gửi; ứng dụng local cần hoàn tất xử lý và đóng socket.
- `TIME-WAIT` có thể là trạng thái bình thường sau active close; không tính như FD leak.

Các con số chỉ minh họa. Một snapshot đơn lẻ không đủ kết luận root cause; cần lấy nhiều mẫu theo thời gian và đối chiếu metric/capture.

## 18. Những lưu ý về namespace và container

Socket table của host và container có thể khác nhau vì network namespace. Một process trong container có thể thấy socket table của namespace riêng, trong khi lệnh chạy trên host hiển thị endpoint ở namespace khác hoặc veth/bridge.

Khi chẩn đoán:

- Chạy `ss` trong đúng network namespace/container nếu có thể.
- Trên Linux, `nsenter -t <PID> -n ss -ltnp` có thể truy vấn network namespace của process nếu có quyền và công cụ.
- Xác định port publish/mapping từ container ra host; listener trong container không nhất thiết hiển thị cùng local port trên host.
- Kiểm tra service mesh, sidecar proxy và NAT rules nếu connection đi qua nhiều lớp.

Không nhầm `localhost` bên trong container với loopback của host. `127.0.0.1` trong mỗi network namespace là loopback riêng.

## 19. Bảo mật khi dùng công cụ socket diagnostics

Output của `ss -p`, `netstat -b` hoặc `lsof` có thể tiết lộ process name, command line, PID, port nội bộ và topology. Khi chia sẻ kết quả:

- Chỉ chạy với quyền cao khi cần; không dùng root/admin cho mọi thao tác thường lệ.
- Ẩn user name, command line, path và địa chỉ nội bộ không cần thiết.
- Không đăng nguyên output lên kênh công khai hoặc ticket có người nhận không phù hợp.
- Giữ timestamp và ngữ cảnh đủ để người xử lý hiểu kết quả.
- Tránh kill process hoặc đóng socket chỉ dựa trên một dòng output chưa xác minh.

Socket diagnostics thường không cần đọc payload. Nếu cần packet capture bổ sung, áp dụng quy tắc bảo vệ PCAP và log phù hợp.

## 20. Những nhầm lẫn thường gặp

- **“`LISTEN` nghĩa là client đã kết nối.”** Không. Nó chỉ cho biết server đang chờ connection mới.
- **“UDP `UNCONN` nghĩa là UDP socket không hoạt động.”** Không. Đây thường là trạng thái bình thường của UDP socket không gắn peer mặc định.
- **“`Recv-Q` luôn là số packet.”** Không. Với TCP established, nó thường là byte chưa được ứng dụng đọc; với listener, nó liên quan số connection chờ accept.
- **“`Send-Q` listener là số byte gửi.”** Không. Với listener, nó thường thể hiện giới hạn backlog; với established TCP, nó liên quan dữ liệu chưa được peer xác nhận.
- **“Nhiều `TIME-WAIT` nghĩa là ứng dụng quên close.”** Không. `TIME-WAIT` thường được kernel giữ sau khi descriptor đã đóng.
- **“Nhiều `CLOSE-WAIT` là bình thường như TIME-WAIT.”** Không. CLOSE-WAIT kéo dài thường cần kiểm tra ứng dụng local chưa đóng socket.
- **“`ss` thấy listener là firewall đã cho phép client.”** Không. Listener local không chứng minh packet đến được host hoặc response quay lại được client.
- **“`netstat` và `ss` hiển thị cùng mọi trường trên mọi OS.”** Không. Cú pháp, state name và queue detail khác theo nền tảng/version.
- **“Queue listener đầy nghĩa là SYN queue chắc chắn đầy.”** Không. Accept queue và SYN queue là hai hàng đợi khác nhau.
- **“UDP không có queue vì không có connection.”** Không. UDP socket có receive buffer và datagram có thể chờ ứng dụng đọc.
- **“Socket table cho biết packet nào bị mất trên Internet.”** Không. Cần capture ở các điểm mạng và counter liên quan.
- **“Không thấy PID nghĩa là socket không có process.”** Không. Có thể thiếu quyền hoặc socket thuộc namespace khác.

## 21. Bài thực hành

1. **Liệt kê listener:** mở một TCP server lab tại port `8080`, chạy `ss -ltnp` và xác định local address, port, PID và process.
2. **Quan sát connection:** tạo client TCP, chạy `ss -tan state established` và ghi tuple hai đầu.
3. **Tìm port conflict:** chạy hai server cùng bind một port trong lab. Dùng `ss` hoặc `netstat` tìm process giữ port và đọc lỗi bind của tiến trình thứ hai.
4. **Quan sát TCP state:** đóng client/server theo các chiều khác nhau và quan sát `FIN-WAIT`, `CLOSE-WAIT`, `TIME-WAIT` nếu xuất hiện. Không giả định state phải tồn tại đủ lâu để luôn bắt được.
5. **Tạo receive queue:** tạo receiver TCP đọc chậm trong lab, gửi dữ liệu có kiểm soát và quan sát `Recv-Q` tăng. Dừng gửi trước khi làm cạn tài nguyên.
6. **Quan sát listener queue:** làm accept loop chậm trong lab với số client nhỏ. Theo dõi `Recv-Q` listener và kernel counters; so sánh khi accept nhanh.
7. **UDP endpoint:** bind một UDP receiver và dùng `ss -uanp`/`netstat -anu` để tìm port. Gửi datagram từ hai peer và giải thích vì sao không có một TCP connection riêng cho mỗi peer.
8. **Windows comparison:** chạy `netstat -ano`, `Get-NetTCPConnection` và `Get-NetUDPEndpoint`; nối PID với process bằng `Get-Process`.
9. **Đối chiếu capture:** tạo một TCP handshake lab, dùng `ss` để xem state và Wireshark để xem SYN/SYN-ACK/ACK. Giải thích mỗi công cụ trả lời câu hỏi khác nhau.

Chỉ tạo traffic trên máy hoặc mạng bạn kiểm soát. Không cố tình làm đầy listen queue, socket buffer hoặc cạn port trên hệ thống đang phục vụ người dùng.

## 22. Kiểm tra mức độ nắm vững

Trước khi chuyển sang công cụ chẩn đoán tiếp theo, hãy tự trả lời:

- [ ] `ss -ltnp`, `ss -tanp` và `ss -uanp` khác nhau như thế nào?
- [ ] Vì sao nên dùng `-n` khi chẩn đoán port?
- [ ] `Local Address` và `Peer Address` biểu thị điều gì?
- [ ] Recv-Q/Send-Q khác ý nghĩa giữa listener và established socket ra sao?
- [ ] `LISTEN`, `SYN-SENT`, `SYN-RECV` và `ESTAB` khác nhau như thế nào?
- [ ] Vì sao `CLOSE-WAIT` kéo dài có thể chỉ ra lỗi cleanup?
- [ ] Vì sao `TIME-WAIT` không tự chứng minh FD leak?
- [ ] Accept queue khác SYN queue ở điểm nào?
- [ ] Vì sao UDP socket thường hiển thị `UNCONN` dù vẫn nhận datagram?
- [ ] Dùng `ss` hoặc `netstat` để tìm process giữ port như thế nào?
- [ ] Trên Windows, PID trong `netstat -ano` được tra ra sao?
- [ ] Khi nào cần `ss -i`, `ss -o` hoặc `ss -m`?
- [ ] Vì sao socket table không thay thế packet capture?
- [ ] Làm thế nào phân biệt lỗi ở host với lỗi firewall/NAT/middlebox?

Bạn đã nắm vững chủ đề khi có thể đọc một socket snapshot, xác định process/port/state/queue, đưa ra giả thuyết có thể kiểm chứng và chọn đúng công cụ tiếp theo để xác nhận.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Socket table | Bảng trạng thái socket mà hệ điều hành cung cấp cho công cụ chẩn đoán |
| `ss` | Công cụ Linux/iproute2 để xem socket và thông tin TCP mở rộng |
| `netstat` | Công cụ hiển thị connection, listener, route và protocol statistics |
| Local Address | Địa chỉ IP/port phía host đang quan sát |
| Peer Address | Địa chỉ IP/port phía đầu bên kia |
| Recv-Q | Dữ liệu hoặc connection đang chờ ở receive/accept queue tùy loại socket |
| Send-Q | Dữ liệu đang chờ gửi/xác nhận hoặc backlog limit đối với listener |
| Listen backlog | Giới hạn/hàng đợi connection hoàn tất chờ ứng dụng accept, theo semantics kernel |
| SYN queue | Hàng đợi trạng thái kết nối đang trong quá trình bắt tay TCP |
| Accept queue | Hàng đợi kết nối đã hoàn tất handshake chờ ứng dụng gọi `accept()` |
| `CLOSE-WAIT` | Peer đã gửi FIN; ứng dụng local chưa đóng socket |
| `TIME-WAIT` | TCP state kernel giữ sau active close để xử lý segment cũ/ACK cuối |
| UDP endpoint | UDP socket gắn với địa chỉ/cổng local; không có TCP connection state |
| Socket buffer | Bộ nhớ kernel dành cho dữ liệu gửi/nhận của socket |
| `ListenOverflows` | Counter Linux liên quan overflow của listen queue |
| Network namespace | Không gian mạng cô lập có socket table và interface riêng |
