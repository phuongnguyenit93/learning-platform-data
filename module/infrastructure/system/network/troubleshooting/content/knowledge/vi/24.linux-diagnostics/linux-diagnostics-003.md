# Đọc socket, hàng đợi và tiến trình liên quan bằng ss

## Mục tiêu học tập

Trong chương **Chẩn đoán Linux** của mô-đun **NETWORK_TROUBLESHOOTING**, có những tình huống service đã lắng nghe cổng nhưng client vẫn timeout, TCP đã kết nối nhưng TLS/HTTP không trả kết quả, hay một tiến trình để tồn đọng hàng nghìn socket. Muốn khoanh vùng chính xác, phải biết **socket nào đang tồn tại, hàng đợi nào bị dồn, và tiến trình nào thực sự giữ socket**.

`ss` (socket statistics) là công cụ Linux truy vấn thông tin socket từ kernel. Nó giúp điều tra **TCP, UDP, listener, accepted connections, TCP states, Recv-Q/Send-Q, RTT, timer, memory và process owners**, nhưng không thay thế log ứng dụng, DNS, TLS, HTTP hoặc packet capture. Bài học này dùng **đọc trước, nêu giả thuyết, ghép bằng chứng**; không sửa cấu hình mạng theo phỏng đoán.

Học xong, bạn có thể:

1. Đọc đúng `State`, `Recv-Q`, `Send-Q`, `Local Address:Port`, `Peer Address:Port` và `Process`.
2. Phân biệt queue của **TCP LISTEN** với queue của **TCP ESTAB** và UDP.
3. Dùng `ss -ltnp`, `-tanp`, `-uanp`, `-ti`, `-o`, `-m`, `-s` với bộ lọc mục tiêu.
4. Hiểu các state `SYN-SENT`, `SYN-RECV`, `ESTAB`, `CLOSE-WAIT`, `TIME-WAIT` và nhiều trạng thái đóng.
5. Ghép socket với PID/process/fd, systemd socket activation và network namespace/container.
6. Đánh giá listener bind loopback, IPv4/IPv6 wildcard, proxy, port và kết nối tới upstream.
7. Đọc TCP RTT, RTO, MSS, PMTU, congestion window, retransmission, timer và memory đúng giới hạn.
8. Thiết kế snapshot có giới hạn, ghép packet capture/log rồi đưa ra kết luận có căn cứ.

> **Nguyên tắc:** `ss` cho một **ảnh chụp trạng thái kernel socket trong một network namespace**. Không thấy socket trong một snapshot không chứng minh kết nối chưa từng diễn ra; `ESTAB` không chứng minh TLS/HTTP thành công; queue lớn không tự chỉ ra router nào gây lỗi.

## 1. Vị trí của ss trong quy trình chẩn đoán

~~~text
DNS trả A/AAAA, client chọn destination IP
                    |
                    v
Route/source IP và kết nối TCP SYN/SYN-ACK/ACK
                    |
                    v
Server TCP listener (LISTEN, accept backlog)
                    |
                    v
Accepted socket (ESTAB, Recv-Q, Send-Q)
                    |
                    v
TLS handshake, HTTP/gRPC request, worker và upstream
                    |
                    v
Response, ACK/FIN/RST, connection close
~~~

| Câu hỏi | Thông tin từ `ss` | Cần đối chiếu thêm |
| --- | --- | --- |
| Có TCP listener trên port 8443 không? | `ss -ltnp` | Application/service logs, bind address, firewall |
| Process nào giữ port? | `-p`, PID, FD | systemd, process/container mapping |
| Client có socket chờ handshake không? | `SYN-SENT` | TCP SYN packet, route, ACL |
| Server có áp lực accept không? | LISTEN Recv-Q/Send-Q | ListenOverflows/Drops, CPU, accept loop |
| Application có đọc data kịp không? | TCP ESTAB Recv-Q | Worker logs/CPU/flow control |
| Gửi data có tồn đọng không? | TCP ESTAB Send-Q, `-i` | ACK/retrans trace, receiver logs |
| TLS đã chứng thực certificate chưa? | Không đo | cURL/openssl/TLS logs |
| HTTP 504 bắt nguồn từ đâu? | Có thể đọc socket proxy→backend | Request IDs, reverse proxy logs, upstream |
| WAN có rơi packet không? | Một số dấu hiệu retrans/RTT | Capture hai điểm, NIC/router counters |

**Không chạy tất cả công cụ ngay từ đầu**. Bắt đầu bằng triệu chứng gốc, thời gian UTC, client/server/IP:port, rồi chỉ đọc socket ở vị trí có thể phân biệt các giả thuyết.

## 2. Tùy chọn ss và các lệnh nền tảng

~~~bash
# Summary TCP/UDP sockets và states theo kernel.
ss -s

# TCP listeners cùng owner nếu có quyền.
sudo ss -ltnp

# UDP sockets, numeric IP:port, owner.
sudo ss -uanp

# Tất cả TCP sockets kể cả LISTEN/TIME-WAIT.
ss -tan

# TCP ESTAB hiện tại.
ss -tn state established

# Chỉ IPv4 hoặc IPv6.
ss -4 -ltn
ss -6 -ltn
~~~

| Flag | Tác dụng | Giới hạn |
| --- | --- | --- |
| `-t` | TCP sockets | Không hiển thị UDP/QUIC |
| `-u` | UDP sockets | UDP UNCONN không phải lỗi handshake |
| `-l` | Listening sockets | LISTEN queue khác ESTAB queue |
| `-a` | Các sockets trong phạm vi chọn | Output có thể lớn |
| `-n` | Giữ IP/port dạng số | Giảm nhầm DNS/service name |
| `-p` | Owner process/PID/FD nếu backend cho phép | Thiếu PID không chứng minh vô chủ |
| `-i` | TCP internals | Field tùy kernel/iproute2 |
| `-o` | Timer information | Một timer chưa xác định root cause |
| `-m` | Socket memory | Không đồng nghĩa Recv-Q/Send-Q |
| `-e` | Extended info, có thể UID/inode | Output phụ thuộc phiên bản/quyền |
| `-s` | Summary | Không thay log ứng dụng |
| `-H` | Bỏ header | Cẩn trọng khi xuất báo cáo |
| `-4` / `-6` | Giới hạn family | Không tự xác nhận kết nối thành công |

### 2.1. Bộ lọc mục tiêu

~~~bash
# TCP listener có local port 8443.
sudo ss -ltnp '( sport = :8443 )'

# Các TCP connections ESTAB có local hoặc remote port 443.
ss -Htn state established '( dport = :443 or sport = :443 )'

# Chỉ connections tới IP đích cụ thể.
ss -tn 'dst 198.51.100.20'

# TCP sockets đang đợi handshake.
ss -Htn state syn-sent
~~~

`sport` và `dport` là **source/destination port trong socket filter**; ý nghĩa local/peer cần xem dòng output và hướng socket. Filter của `ss` không phải tcpdump BPF hay Wireshark display filter.

Dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` trong bài dành cho tài liệu. Khi thực hành chỉ thay bằng endpoint được phép quan sát.

### 2.2. Vì sao ưu tiên -n và lệnh hẹp?

`-n` tránh dịch địa chỉ/port thành tên gây nhầm và có thể giảm overhead. Lệnh `ss -tanp` trên host có hàng trăm nghìn sockets có output lớn, chứa IP và process data nhạy cảm; lọc theo state/port/peer trước sẽ dễ đối chiếu hơn.

## 3. Cách đọc một dòng output

Dữ liệu minh họa:

~~~text
State      Recv-Q Send-Q Local Address:Port         Peer Address:Port       Process
LISTEN     0      128    127.0.0.1:8080            0.0.0.0:*               users:(("api",pid=2345,fd=9))
LISTEN     122    128    0.0.0.0:8443              0.0.0.0:*               users:(("proxy",pid=2460,fd=6))
ESTAB      0      1536   192.0.2.10:48014         198.51.100.20:443      users:(("client",pid=3001,fd=11))
ESTAB      512    0      192.0.2.10:8443          203.0.113.55:52000     users:(("proxy",pid=2460,fd=18))
CLOSE-WAIT 0      0      192.0.2.10:8080          203.0.113.60:49000     users:(("api",pid=2345,fd=13))
~~~

- **State**: trạng thái TCP/UDP của socket tại thời điểm đọc.
- **Recv-Q/Send-Q**: queue, nhưng **đơn vị/ý nghĩa phụ thuộc state và protocol**.
- **Local Address:Port**: đầu local của socket trong namespace đang xem.
- **Peer Address:Port**: đối tác khi socket có peer; listener thường hiện wildcard.
- **Process**: process name, PID, fd khi `-p` và quyền cho phép.

Client thường dùng **ephemeral local port** như 48014 khi kết nối remote :443. Server accepted socket ở local :8443 có peer :52000. Nếu có NAT hoặc L7 proxy, hai đầu có thể nhìn thấy IP:port khác nhau; phải ghép mapping/log, không lấy một dòng ở client và một dòng ở proxy rồi mặc nhiên cho là cùng TCP connection.

### 3.1. Một TCP ESTAB không đồng nghĩa API thành công

TCP `ESTAB` chỉ cho biết transport handshake đã hoàn tất. TLS certificate có thể sai, ALPN không khớp, request HTTP chưa vào worker, DB backend bị treo hoặc server đã trả HTTP 503. Đừng lấy `ss` để “chứng minh HTTPS 200”.

### 3.2. Thiếu Process không chứng minh socket vô chủ

Process có thể không hiển thị vì quyền, PID đã thoát, TIME-WAIT do kernel quản lý, procfs hạn chế, namespace mismatch hoặc backend không cung cấp. `sudo ss -p` đôi khi hiển thị thêm nhưng không giải quyết mọi trường hợp.

## 4. Recv-Q và Send-Q: TCP LISTEN khác TCP ESTAB

### 4.1. Socket ESTAB: dữ liệu byte

Với TCP **ESTAB**, về cơ bản:

- **Recv-Q**: bytes đã vào receive buffer TCP local **nhưng ứng dụng local chưa đọc hết**.
- **Send-Q**: lượng dữ liệu TCP đang tồn đọng/chưa được remote ACK theo cách kernel báo. Bao gồm trạng thái send buffering/ACK và có thể thay đổi theo TCP stack.

~~~text
Remote TCP DATA ----> Kernel receive queue ----> App read()/recv()
                              ^
                           Recv-Q

App send()/write() --> Kernel TCP send path ----> Peer ACK
                              ^
                           Send-Q
~~~

`Recv-Q=0` có thể vì app đọc rất nhanh, không phải server chưa nhận data. `Send-Q=0` có thể vì remote đã ACK hoặc connection đang idle, không chứng minh mạng không có loss.

### 4.2. Socket LISTEN: số connection và backlog

Với TCP **LISTEN** trên Linux:

- **Recv-Q** thường là **số connections đã hoàn tất handshake đang chờ application `accept()`**.
- **Send-Q** thường là **giới hạn accept backlog** được kernel báo, chịu ảnh hưởng ứng dụng và kernel limits.

~~~text
State  Recv-Q  Send-Q  Local Address:Port
LISTEN 0       128     127.0.0.1:8080
LISTEN 124     128     0.0.0.0:8443
~~~

Dòng thứ hai gần đầy accept queue: đáng xem **ứng dụng accept có kịp không**. Nhưng chỉ một snapshot không chứng minh bottleneck kéo dài; có thể burst kết nối vừa đến.

**Không nói listener Recv-Q=124 nghĩa là đang có 124 bytes data chờ đọc.** Và listener Send-Q=128 không phải 128 bytes đang chờ remote ACK.

### 4.3. SYN backlog không phải accept backlog

~~~text
Client SYN → server half-open/SYN-RECV tracking
Client ACK → TCP handshake hoàn tất
          → established connection vào accept queue
Application accept() → connection ra khỏi accept queue
~~~

SYN backlog quản lý handshake chưa hoàn tất theo cơ chế TCP stack; accept backlog giữ connections đã hoàn tất handshake đợi `accept()`. `ss -ltn` không đo trực tiếp toàn bộ SYN backlog. Khi SYN cookies được dùng, đếm SYN-RECV cũng không đại diện đầy đủ mọi SYN đã đến.

### 4.4. UDP queue có ý nghĩa khác

UDP không có TCP accept handshake. Socket `UNCONN` trên UDP thường vẫn là một UDP endpoint hoạt động; `ESTAB` của connected UDP socket cũng **không phải** TCP three-way handshake. Recv-Q UDP là dữ liệu/datagrams chờ ứng dụng đọc theo reporting của kernel; không áp công thức LISTEN backlog cho UDP.

## 5. TCP states: xác định giai đoạn, tránh gán nguyên nhân

| State | Điều mô tả từ phía local | Điều chưa chứng minh |
| --- | --- | --- |
| `LISTEN` | Socket đang lắng nghe | Remote có thể xuyên qua firewall |
| `SYN-SENT` | Local đang thử TCP connect | SYN đã tới server |
| `SYN-RECV` | Server đang xử lý pha handshake | Application đã accept |
| `ESTAB` | TCP connection đã established | TLS, HTTP/gRPC thành công |
| `FIN-WAIT-1` | Local đã gửi FIN, chờ hoàn tất xác nhận | Remote bị lỗi |
| `FIN-WAIT-2` | FIN local đã ACK, đợi remote đóng | Chắc chắn socket leak |
| `CLOSE-WAIT` | Remote FIN đã nhận, local app chưa close | Chắc chắn ứng dụng bug |
| `CLOSING` | Hai phía đóng gần đồng thời | Router đang drop |
| `LAST-ACK` | Local gửi FIN sau remote FIN, chờ ACK | Cần kill socket |
| `TIME-WAIT` | TCP giữ state bảo đảm semantics close | Process vẫn giữ fd |
| `CLOSED` | Socket đã đóng, thường không còn active entry | Máy chủ chưa từng nhận connection |

### 5.1. SYN-SENT tăng

~~~bash
ss -Htn state syn-sent
sudo ss -Htnp state syn-sent
~~~

Nhiều `SYN-SENT` tới cùng remote IP:443 có thể do remote listener/firewall, route, server không trả lời, SYN-ACK mất trên đường về, DNS chọn đích sai hoặc ứng dụng retry storm. Không chỉ từ state mà xác định được hop drop; cần client SYN capture, server ingress, ACK/return route và counters.

### 5.2. SYN-RECV không xuất hiện trong một snapshot

SYN-RECV có thể tồn tại cực ngắn hoặc bị ảnh hưởng bởi SYN cookies/implementation. Không thấy nó trong `ss` **không chứng minh server chưa bao giờ nhận SYN**. Muốn xác nhận, đọc firewall/NIC ingress counters hoặc capture giới hạn ở đúng thời điểm.

### 5.3. CLOSE-WAIT tăng dần

Nếu cùng PID có hàng trăm CLOSE-WAIT tăng qua nhiều snapshot, nghi ứng dụng không đóng sockets sau FIN, cleanup/connection pool lỗi hoặc worker blocked. Nhưng **một CLOSE-WAIT ngắn hạn** là bình thường. Cần trend, FD/CPU và application/thread logs.

### 5.4. TIME-WAIT nhiều

TIME-WAIT là thành phần TCP thiết kế bình thường. Số lượng cao sau batch kết nối ngắn không tự là sự cố. Chỉ xem giả thuyết ephemeral port exhaustion khi có lỗi connect/bind, source-port usage và resource counters. **Không chỉnh tcp_tw_reuse/timers hoặc kill sockets theo suy đoán.**

## 6. Kiểm tra địa chỉ bind và listener có đúng family?

~~~bash
sudo ss -ltnp '( sport = :8443 )'
sudo ss -4 -ltnp
sudo ss -6 -ltnp
sudo ss -ulnp
~~~

| Listener Local Address | Diễn giải điển hình | Điều cần kiểm tra |
| --- | --- | --- |
| `127.0.0.1:8080` | IPv4 loopback | Phải có local proxy/forwarding mới phục vụ remote |
| `192.0.2.10:8443` | Bind IPv4 cụ thể | IP có tồn tại trong namespace không |
| `0.0.0.0:8443` | IPv4 wildcard | ACL/firewall có cho remote vào không |
| `[::1]:8080` | IPv6 loopback | Không phải listener public |
| `[::]:8443` | IPv6 wildcard | Có thể IPv6-only hay dual-stack |
| `[2001:db8:10::20]:8443` | Bind IPv6 cụ thể | IPv6 route/source/security policy |

### 6.1. [::] không bảo đảm nghe IPv4

Một socket IPv6 wildcard có thể chấp nhận IPv4-mapped connections nếu `IPV6_V6ONLY` tắt, nhưng có thể chỉ IPv6 nếu option bật. Điều này tùy OS/kernel/app socket options. Không khẳng định `[::]:8443` nghĩa là tất cả IPv4/IPv6 đều reachable. Đối chiếu app bind config và TCP connect có giới hạn ở từng family nếu được phép.

### 6.2. LISTEN chưa chứng minh remote connect được

Port 8443 đang LISTEN trên host vẫn có thể bị firewall/security group chặn, sai NAT, route không tới, chỉ bind loopback, backend container namespace khác hoặc accept backlog đầy. Không tắt firewall hay mở 0.0.0.0 chỉ vì thấy listener; xem thiết kế bảo mật và end-to-end path.

## 7. Ghép PID, fd, process và systemd socket activation

~~~text
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("api",pid=2345,fd=9))
~~~

- `pid=2345` là PID theo hệ thống/namespaces.
- `fd=9` là file descriptor tiến trình đang giữ.
- `api` là process name, không chứng minh request handler đang khỏe.
- Khi socket được fork/inherit hoặc dùng `SO_REUSEPORT`, có thể có nhiều owners/listeners trên một port.

~~~bash
# Xem tiến trình PID do ss trả về, chỉ đọc.
ps -p 2345 -o pid,ppid,user,stat,comm

# Có thể hiện thêm UID/inode/socket info theo backend.
sudo ss -ltnpe '( sport = :8080 )'
~~~

PID có thể được tái sử dụng, nên kết quả từ hai thời điểm xa nhau không chắc cùng process; cần ghép start time/unit/container.

### 7.1. Khi chạy sudo

`ss -p` có thể cần quyền cao để biết PID của tiến trình không thuộc user hiện tại. Tuy vậy **thiếu process ngay cả sau sudo không đồng nghĩa vô chủ**, do TIME-WAIT kernel-managed, process exit, procfs restrictions hoặc namespaces.

### 7.2. systemd socket activation

systemd có thể tạo listener trước rồi bàn giao socket cho service khi cần. Có listener **không đồng nghĩa application worker đã chạy và accept thành công**.

~~~bash
# Tên unit chỉ minh họa, chạy khi được phép và biết unit thật.
systemctl status my-api.socket --no-pager
systemctl status my-api.service --no-pager
~~~

Đọc lịch sử unit, process và logs. Không restart service khi chưa xác định lỗi hoặc được phê duyệt.

### 7.3. Bảo vệ thông tin

`ss -p` có thể lộ remote IP, internal ports, process names, PIDs và UIDs. Dùng filter tối thiểu, lưu output ở nơi được phép, không chia sẻ nguyên văn log chứa dữ liệu nhạy cảm ra ngoài phạm vi đội vận hành.

## 8. Container và Linux network namespace

Lệnh `ss` cho socket trong **network namespace mà process thực thi đang ở**. Host có thể không thấy listener trong netns riêng của container.

~~~text
Host namespace:
  0.0.0.0:443  --> Nginx/port forward
       |
       v
Container namespace:
  0.0.0.0:8080 --> Application worker
~~~

### 8.1. Kiểm tra namespace chỉ đọc

~~~bash
# Dùng PID thật từ hệ thống được cấp quyền.
readlink /proc/2345/ns/net
readlink /proc/1/ns/net

# Chạy ss bên trong netns của process 2345 mà không đổi config.
sudo nsenter -t 2345 -n ss -ltnp
~~~

PID nhìn từ container và host có thể khác do PID namespace. `ss -p` cũng phụ thuộc procfs/permission. Không ghép PID số học giữa hai môi trường nếu chưa xác minh mapping.

### 8.2. Port published khác listener thật

Container port 8080 có thể không được publish, bị NAT/NetworkPolicy hạn chế, hoặc proxy định tuyến sai. Một socket host :443 ESTAB không chứng minh container app :8080 ESTAB; đó có thể là hai TCP connections qua L7 proxy. Chẩn đoán từng hop và namespace riêng.

### 8.3. Không vào namespace tùy tiện

`nsenter` đòi quyền và thay ngữ cảnh quan sát; chỉ dùng với PID/container thuộc phạm vi được cấp quyền. Không chỉnh route, iptables, namespaces hoặc restart container để “thử xem sao” khi chưa lưu bằng chứng.

## 9. TCP handshake: trạng thái không thay thế capture

~~~text
Client                         Server
  | SYN ------------------------>|
  |          server SYN-RECV       |
  |<---------------------- SYN-ACK |
  | ACK ------------------------>|
  |          accept queue          |
  |                 app accept()   |
  | client/server may show ESTAB   |
~~~

Trên client:

~~~bash
ss -Htn state syn-sent
ss -Htn state established
~~~

Trên server:

~~~bash
sudo ss -ltnp '( sport = :8443 )'
ss -Htn state syn-recv
~~~

**Không thấy SYN-SENT/SYN-RECV** trong một snapshot không chứng minh không có SYN. Nếu cần định vị trên dây, capture có giới hạn cùng timestamp và device counters mới có giá trị.

### 9.1. Connection refused dù server có listener

Có thể client kết nối sai IP/port/family, listener chỉ bind loopback, RST được tạo ở middlebox, server đổi trạng thái giữa hai lần đo hoặc NAT/proxy chưa forward. Ghép timestamp, TCP RST source và listener tại **đúng thời điểm/namespace**.

### 9.2. Timeout dù server vẫn LISTEN

Server LISTEN có thể vẫn bị ACL, route chiều về, firewall, SYN/accept backlog hoặc kernel resource pressure. Không kết luận ISP lỗi hoặc server khỏe chỉ từ cột LISTEN.

## 10. Chẩn đoán áp lực accept backlog

Ví dụ:

~~~text
State  Recv-Q Send-Q Local Address:Port
LISTEN 122    128    0.0.0.0:8443
~~~

Accept queue gần đạt mức báo. Để phân biệt burst ngắn với nghẽn kéo dài, lấy snapshot và kernel counters theo **cùng cửa sổ**.

~~~bash
# Các lệnh chỉ đọc.
ss -ltn '( sport = :8443 )'

# Limits/kernel settings hiện tại (không sửa).
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog

# TCP counters khi nstat có sẵn.
nstat -az | grep -E 'TcpExtListenOverflows|TcpExtListenDrops|TcpExtTCPSynRetrans'
~~~

**Chú ý:** `net.core.somaxconn` liên quan accept backlog cap; `tcp_max_syn_backlog` liên quan SYN tracking, không phải cùng queue. `ListenDrops/ListenOverflows` là các counter tích lũy; cần T0/T1 và kernel version để hiểu tăng trong incident.

### 10.1. Những giả thuyết cạnh tranh

- Application worker/accept loop bị CPU starvation, lock hoặc blocked I/O.
- File descriptor exhaustion hoặc resource pressure.
- Burst kết nối hợp lệ hoặc health checks.
- Proxy/backend connection pool bất thường.
- SO_REUSEPORT có nhiều listener riêng và backlog phân bố không đều.
- SYN cookies, half-open tracking hoặc firewall policy.

**Không tăng somaxconn theo phỏng đoán.** Buffer lớn hơn có thể trì hoãn triệu chứng mà không chữa worker không accept.

## 11. TCP ESTAB Recv-Q: application đọc chậm?

~~~text
ESTAB 65536 0 192.0.2.10:8443 203.0.113.55:52000
~~~

Recv-Q lớn trên accepted TCP socket có thể là data đã tới kernel nhưng app **chưa đọc hết**. Cần so thời gian, lượng traffic, worker CPU, GC pause, event loop, thread/connection pool và app logs.

- Recv-Q cao rồi giảm nhanh có thể là burst bình thường.
- Recv-Q tăng liên tục kèm read/backpressure có thể liên quan app tiêu thụ chậm.
- Recv-Q=0 không chứng minh ứng dụng không chậm: app có thể đọc hết TCP bytes rồi chờ DB hoặc HTTP worker.
- Recv-Q lớn không phải packet loss: dữ liệu trong queue **đã vào local TCP stack**.

Nếu TCP receive window thu hẹp, sender có thể bị backpressure; kiểm tra capture ACK/window và sender state khi có quyền. Không dùng Recv-Q một mình để chỉ định root cause.

## 12. TCP ESTAB Send-Q: data gửi tồn đọng

~~~text
ESTAB 0 262144 192.0.2.10:48014 198.51.100.20:443
~~~

Send-Q lớn qua nhiều snapshot có thể do TCP bytes chưa được remote ACK, send buffering, RTT cao, congestion, retransmissions, remote receive window, tunnel/NIC bottleneck hoặc local app ghi data nhanh.

Để phân biệt, chọn đúng connection rồi đọc:

~~~bash
# TCP metrics và internal info.
ss -tin state established '( dport = :443 )'

# Timer và process (cần quyền nếu muốn PID).
sudo ss -tnpo state established '( dport = :443 )'

# Socket memory, không giống Recv-Q/Send-Q.
ss -tnm state established '( dport = :443 )'
~~~

**Send-Q lớn không có nghĩa firewall đang drop đúng số bytes ấy.** Cần ghép `ss -ti`, remote Recv-Q, TCP ACK/retrans trace và host NIC counters trong cùng thời gian. Nếu sender Send-Q tăng nhưng receiver Recv-Q cũng tăng, giả thuyết receiver app chậm đọc đáng xem; tuy nhiên hai snapshot phải map **đúng flow/tuple**, tránh ghép nhầm qua NAT/proxy.

## 13. Đọc ss -i: RTT, RTO, cwnd, MSS, PMTU và retransmission

`ss -i` hiển thị thông tin nội bộ của TCP socket mà kernel có thể cung cấp. Đây là nguồn hữu ích khi TCP đã ESTAB nhưng request bị chậm hoặc data gửi tồn đọng.

~~~bash
# TCP flow đến port 443, một số trường có thể khác theo kernel.
ss -tin state established '( dport = :443 )'

# Nếu cần owner và được cấp quyền.
sudo ss -tinp state established '( dport = :443 )'
~~~

Output **minh họa**, không phải tiêu chuẩn bất biến:

~~~text
ESTAB 0 8192 192.0.2.10:48014 198.51.100.20:443
  cubic wscale:7,7 rto:240 rtt:32.4/3.1 ato:40 mss:1448
  pmtu:1500 rcvmss:1448 advmss:1460 cwnd:20
  bytes_sent:... bytes_acked:... retrans:0/2 ...
~~~

| Trường | Ý nghĩa ở mức chẩn đoán | Không tự chứng minh |
| --- | --- | --- |
| `rtt` | RTT ước tính của TCP flow | RTT tới từng router hoặc mọi ứng dụng |
| `rto` | Retransmission timeout đang được TCP dùng | Packet bị firewall drop |
| `cwnd` | Congestion window theo TCP algorithm | Receive window hoặc bandwidth tuyến |
| `mss` | Maximum Segment Size/segment size theo kernel | Độ dài toàn bộ IP packet |
| `pmtu` | Path MTU mà stack biết cho socket | MTU của mọi link/trạm |
| `advmss` | MSS được quảng bá/tính bởi kernel | TCP payload mỗi packet phải đúng số ấy |
| `bytes_acked` | TCP bytes đã được ACK | HTTP response đã hoàn tất |
| `retrans` | Thông tin TCP retransmission theo build | Router làm mất đúng N packets |
| `delivery_rate` | Ước tính tốc độ delivery, nếu có | Capacity cực đại của WAN |

### 13.1. Đọc RTT và RTO đúng phạm vi

`rtt` là ước tính round-trip của **socket này** theo thuật toán TCP; nó có thể khác ICMP ping, HTTP total time và latency trên ứng dụng khác. `rto` thường tính cả biến thiên/thuật toán, không phải “latency mạng thực”.

Nếu `cwnd` nhỏ hoặc rtt tăng, phải xem **lịch sử connection**: TCP vừa khởi động, vừa phục hồi loss, hay app không gửi đủ data? Không kết luận nghẽn chỉ từ một snapshot.

### 13.2. Retrans tăng có đủ để kết luận packet loss ở WAN?

Không. TCP có thể retransmit do mất ACK/data, reordering, congestion, PMTU black hole hoặc timer/recovery behavior. Một số field `retrans` in current/total theo version; không tự diễn giải `retrans:0/2` thành hai packets bị firewall làm rơi. Ghép mốc thời gian, packet capture và counters ở hai đầu để xác minh.

### 13.3. MSS, PMTU và IPv6

MSS là **TCP payload tối đa** phù hợp IP/TCP headers và PMTU. Một flow qua VPN/overlay có PMTU nhỏ hơn NIC vật lý; IPv6 dùng headers khác IPv4. **MSS nhỏ hơn 1460 không tự là lỗi**. Đừng thay TCP MSS clamp, interface MTU hoặc tắt ICMP dựa trên một con số.

## 14. Đọc ss -o: TCP timers và ý nghĩa giới hạn

~~~bash
# Timer của các flow established tới port 443.
ss -ton state established '( dport = :443 )'

# TIME-WAIT timers, chỉ đọc.
ss -ton state time-wait
~~~

Ví dụ khái niệm:

~~~text
ESTAB ... timer:(on,1.20sec,2)
ESTAB ... timer:(keepalive,35sec,0)
TIME-WAIT ... timer:(timewait,42sec,0)
~~~

Một số nhãn timer có thể là:

- `on`: liên quan cơ chế retransmission/early retransmission/tail loss probe tùy kernel và TCP state; không đồng nghĩa một packet xác định đang bị drop.
- `keepalive`: liên quan TCP keepalive nếu được bật.
- `timewait`: timer cho state TIME-WAIT.
- Một số timer khác như persist có thể xuất hiện tùy state và phiên bản.

**Đừng suy** “timer còn 1,2 giây nghĩa ứng dụng timeout sau đúng 1,2 giây”. Timeout của HTTP/gRPC, TLS, reverse proxy và TCP là những đồng hồ khác nhau; cần đối chiếu application deadline.

## 15. Đọc ss -m: socket memory khác Recv-Q và Send-Q

~~~bash
# Socket memory theo kernel cho các TCP flows phù hợp.
ss -tnm state established '( dport = :443 )'
~~~

Một dạng output:

~~~text
skmem:(r0,rb131072,t0,tb2626560,f4096,w0,o0,bl0,d0)
~~~

Các ký hiệu có thể liên quan receive allocated memory, receive buffer limit, transmit allocated memory/limit, forward allocations, write queue, opt/backlog memory và socket drops. **Tên và semantics cần đối chiếu kernel/iproute2 version**. Không mặc định toàn bộ counters là số bytes TCP data còn chờ.

### 15.1. Vì sao skmem:rb không phải Recv-Q?

`rb` có thể biểu diễn giới hạn buffer hoặc memory accounting, còn **TCP ESTAB Recv-Q** phản ánh bytes dữ liệu đang chờ app đọc theo kernel. Một socket có `rb=131072` không có nghĩa Recv-Q=131072.

### 15.2. Memory của process lớn hơn socket memory

Các cấu trúc TLS, heap, HTTP parser, application queue và cache không nằm trọn trong `skmem`. Khi process bị OOM hoặc worker blocked, cần process/container memory metrics và logs; `ss -m` không chỉ ra toàn bộ nguyên nhân.

## 16. UDP và Unix domain sockets: chọn đúng giao thức

### 16.1. UDP sockets

~~~bash
# UDP sockets, numeric IP:port, PID nếu có quyền.
sudo ss -uanp

# UDP listeners theo cách tool/kernel biểu diễn.
sudo ss -ulnp

# Local UDP port 53.
sudo ss -uanp '( sport = :53 )'
~~~

UDP không có SYN/SYN-ACK/ACK. State `UNCONN` là bình thường với UDP socket không gắn một remote peer; connected UDP socket cũng không chứng minh peer đã nhận datagram.

- UDP Recv-Q lớn có thể liên quan app đọc datagrams chậm, bursts hoặc scheduling.
- UDP Send-Q/queue memory phải đọc theo cách kernel báo; không áp quy tắc TCP established một cách máy móc.
- DNS UDP/53 có listener mà query vẫn timeout: cần DNS query ID/RCODE, capture, ACL, EDNS/fragmentation và resolver logs.
- QUIC/HTTP3 dùng UDP/443; `ss -tn` không hiển thị QUIC state hay ACK/packet loss bên trong QUIC stack.

### 16.2. Unix domain sockets

Reverse proxy có thể nói chuyện với backend qua path như `/run/my-api.sock`, không qua TCP/8080.

~~~bash
# Unix domain sockets, kết quả phụ thuộc quyền/backend.
sudo ss -xlnp
sudo ss -xap
~~~

Các Unix sockets có queue/state semantics khác TCP và không liên quan TCP RTT/MSS/PMTU. Nếu log Nginx báo upstream unix socket permission denied hoặc connection refused, việc `ss -ltnp` không thấy TCP/8080 có thể hoàn toàn đúng: cần quan sát đúng Unix socket path, owner và permissions.

## 17. Lấy một số snapshot ngắn thay vì tin một thời điểm

Socket states và queues đổi rất nhanh. Một snapshot `Recv-Q=0` có thể bỏ lỡ peak; ngược lại một burst ngay lúc chạy lệnh có thể khiến mọi thứ trông tệ hơn bình thường.

~~~bash
# Chỉ ba snapshot, cách nhau một giây; không tạo traffic mới.
for i in 1 2 3; do
  date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
  ss -ltn '( sport = :8443 )'
  ss -Htn state established '( sport = :8443 )'
  sleep 1
done
~~~

**Không chạy polling tần suất rất cao** hoặc `ss -tanp` xuất hàng trăm nghìn dòng liên tục trên production. Đọc socket tables rộng/tần suất cao tạo overhead và xuất nhiều thông tin nhạy cảm.

### 17.1. Ví dụ burst ở accept queue

~~~text
T0  LISTEN  Recv-Q=1    Send-Q=128
T1  LISTEN  Recv-Q=118  Send-Q=128
T2  LISTEN  Recv-Q=126  Send-Q=128
T3  LISTEN  Recv-Q=2    Send-Q=128
~~~

Dữ kiện ủng hộ **một burst connections chờ accept** rồi đã giảm. Muốn kết luận gây lỗi phải ghép client errors, ListenDrops/Overflows delta và app worker timing.

### 17.2. Ví dụ ESTAB Recv-Q tăng dần

~~~text
Flow local :8443 <-> remote :49100
T0  ESTAB Recv-Q=0       Send-Q=0
T1  ESTAB Recv-Q=32768   Send-Q=0
T2  ESTAB Recv-Q=65536   Send-Q=0
T3  ESTAB Recv-Q=131072  Send-Q=0
~~~

Có cơ sở cho giả thuyết **app local đọc chậm hơn data đến**; chưa chứng minh vì sao: worker blocked, backpressure cố ý, CPU/GC, socket read loop hay ứng dụng đang xử lý request trước.

### 17.3. Ghép đúng một socket qua nhiều mẫu

Khi có hàng nghìn connections, hai dòng cùng local port :8443 có thể là hai accepted sockets khác nhau. Ghép **local/peer IP:port, protocol, namespace, PID/inode nếu có, UTC**. Nếu client hoặc NAT tái sử dụng port về sau, cần request/connection ID của log để phân biệt.

## 18. Quy trình thực hành chẩn đoán theo triệu chứng

### Bước 1 — Ghi triệu chứng gốc

Ví dụ `Connection refused`, `Operation timed out`, `TLS handshake timeout`, HTTP 502/504 hoặc gRPC DEADLINE_EXCEEDED. Ghi thời điểm UTC, client/server, DNS IP đã chọn, source/destination ports, proxy path và người dùng bị ảnh hưởng.

### Bước 2 — Kiểm tra đúng namespace, route và family

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Route/source ở namespace hiện tại.
ip route get 198.51.100.20
ip -6 route get 2001:db8:20::10
~~~

Nếu service chạy trong container/VRF/VPN, lệnh trên host namespace có thể không đại diện route của process đang lỗi. Không tự sửa route.

### Bước 3 — Xem listener và owner

~~~bash
sudo ss -ltnp '( sport = :8443 )'
sudo ss -ulnp '( sport = :53 )'
~~~

Nếu thiếu listener, xét **IP bind, port, family, process stopped, systemd activation, namespace**. Nếu listener có mặt, chưa được kết luận client từ xa reach được.

### Bước 4 — Đọc state của connection đang lỗi

~~~bash
# Trên client.
ss -Htn state syn-sent
ss -tn state established '( dport = :443 )'

# Trên server.
ss -tn state established '( sport = :8443 )'
~~~

Để xác nhận đúng flow, cần remote IP:port và namespace; tránh ghép TCP client→proxy với proxy→backend như một connection.

### Bước 5 — Đọc queue, TCP info và timer

Nếu có ESTAB nhưng chậm, đọc Recv-Q/Send-Q, `ss -ti/-o/-m` theo đúng socket. Đặt ít nhất hai giả thuyết cạnh tranh, ví dụ **remote app đọc chậm** vs **TCP có loss/congestion**, rồi chọn bằng chứng phân biệt.

### Bước 6 — Đối chiếu logs/process metrics

Đọc worker/accept loop, thread, CPU, FD, connection pool, reverse proxy request IDs, TLS/HTTP status. Socket ESTAB chỉ là transport; phần ứng dụng nằm ở nguồn khác.

### Bước 7 — Capture khi cần bằng chứng trên dây

Nếu cần xem SYN/SYN-ACK/ACK/FIN/RST thực có đi qua interface, capture ngắn, có filter và quyền, kiểm tra collector dropped packets. So client và server timestamps, NAT/return route và firewall counters.

### Bước 8 — Kết luận có giới hạn

Không chỉnh `somaxconn`, SYN backlog, socket buffers, TIME-WAIT options, firewall hoặc restart process từ một dòng `ss`. Nếu cần thay đổi, có owner, baseline, canary, giám sát và rollback.

## 19. Các sai lầm suy luận cần tránh

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “LISTEN nghĩa là mọi client kết nối được” | Còn bind IP, namespace, ACL, firewall, route, backlog |
| “ESTAB là API trả HTTP 200” | TCP layer chưa chứng minh TLS/HTTP |
| “LISTEN Recv-Q là bytes chưa đọc” | Thường là số connections chờ accept |
| “LISTEN Send-Q là TCP bytes chờ ACK” | Thường là giới hạn accept backlog |
| “Không thấy SYN-RECV nghĩa không có SYN” | State có thể ngắn/SYN cookies/capture khác |
| “CLOSE-WAIT xuất hiện là connection leak” | Cần trend tăng và process logs |
| “TIME-WAIT nhiều phải tắt qua sysctl” | Là state TCP hợp lệ; cần user impact/port exhaustion |
| “Send-Q lớn là router drop” | Còn receiver window, congestion, RTT, send buffers |
| “Recv-Q=0 là app không chậm” | App có thể đọc xong rồi xử lý DB chậm |
| “Không có PID là socket vô chủ” | Quyền/procfs/namespace/TIME-WAIT |
| “Host ss thấy mọi socket container” | Network namespaces tách socket tables |
| “UDP UNCONN là connection chưa bắt tay” | UDP không có TCP handshake |
| “ss -m:rb là Recv-Q” | Buffer limits/memory accounting khác queue |
| “Một RTT cao chỉ ra chính router nào lỗi” | TCP RTT đo toàn flow, không định vị hop |
| “ss -K là lệnh xem trạng thái” | `ss -K` có thể **đóng/kill socket**, không dùng trong quan sát |
| “Đổi sysctl trước rồi đo sẽ nhanh hơn” | Dễ mất baseline và ảnh hưởng nhiều dịch vụ |

**Đặc biệt:** `ss -K` có thể ảnh hưởng kết nối đang hoạt động; **không chạy trong bài thực hành chẩn đoán**. Tương tự không kill/restart process, đổi route/firewall hoặc TCP tuning chỉ để xem lỗi có “hết tạm” không.

## 20. Mười hai tình huống chẩn đoán có lời giải

### Tình huống A — Listener chỉ bind loopback

~~~text
Server ss -ltnp:
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("api",pid=2345,fd=7))

Local health check tới 127.0.0.1:8080 -> HTTP 200
Client từ xa tới 192.0.2.10:8080 -> refused/timeout
~~~

**Diễn giải:** socket chỉ bind loopback; remote không thể trực tiếp dùng listener ấy qua NIC ngoài. Kiểm tra thiết kế reverse proxy/port forwarding trước khi đề nghị bind rộng 0.0.0.0. Không tự mở port vì có thể vi phạm boundary bảo mật.

### Tình huống B — IPv6 wildcard nhưng IPv4 lỗi

Server `ss -6 -ltn` hiển thị `[::]:8443`. IPv6 client kết nối được, IPv4 client refused.

**Diễn giải:** có thể `IPV6_V6ONLY` bật hoặc không có IPv4 socket, cũng có thể ACL/NAT/bind khác. Cần socket config và phép thử IPv4 riêng có quyền; không khẳng định [::] bao phủ mọi family.

### Tình huống C — Accept queue gần đầy

~~~text
T0: LISTEN Recv-Q=6   Send-Q=128  0.0.0.0:8443
T1: LISTEN Recv-Q=124 Send-Q=128  0.0.0.0:8443
T2: LISTEN Recv-Q=127 Send-Q=128  0.0.0.0:8443
~~~

**Diễn giải:** phù hợp accept backlog pressure; cần ListenOverflows/ListenDrops delta, worker/accept-loop CPU, FD và thời gian chờ. Không tăng `somaxconn` trước khi xác định app vì sao không accept.

### Tình huống D — SYN-SENT tăng nhưng server vẫn LISTEN

Client có nhiều SYN-SENT tới server:443. Server có listener nhưng không thấy ESTAB tương ứng trong vài snapshot.

**Diễn giải:** kiểm tra bốn bước client SYN egress → server SYN ingress → server SYN-ACK egress → client SYN-ACK ingress, route chiều về và firewall. Listener không chứng minh mọi SYN/ACK đi qua.

### Tình huống E — Recv-Q tăng trên API server

Accepted socket :8443 có Recv-Q tăng 0 → 64 KiB → 128 KiB; process đang CPU cao.

**Diễn giải:** có thể ứng dụng tiêu thụ TCP bytes chậm, event loop blocked hoặc backpressure. Đọc logs/threaddump/CPU và pattern qua thời gian; Recv-Q cao chưa chứng minh loss trên đường.

### Tình huống F — Send-Q tăng cùng retransmissions

Client Send-Q giữ ~500 KiB qua ba snapshot, `ss -ti` cho thấy RTT và TCP retrans tăng.

**Diễn giải:** nghi network congestion/loss, PMTU, remote window hoặc CPU/tunnel bottleneck. Dùng capture ACK/retrans trên đúng flow và receiver logs; không quy một hop chỉ từ `ss`.

### Tình huống G — CLOSE-WAIT tăng liên tục

Cùng PID proxy có 20, sau đó 200, rồi 1000 CLOSE-WAIT và FD usage tăng.

**Diễn giải:** phù hợp giả thuyết local app không close sockets sau FIN, có thể cleanup leak hoặc thread blocked. Kiểm tra application code path/log, không dùng `ss -K` trên production để “dọn”.

### Tình huống H — TIME-WAIT nhiều nhưng không có lỗi

Host giữ 15.000 TIME-WAIT sau batch HTTP ngắn; connect latency, error rate, FD và CPU vẫn bình thường.

**Diễn giải:** không đủ căn cứ gọi sự cố. TIME-WAIT là normal TCP state; chỉ điều tra ảnh hưởng khi có lỗi bind/connect, port-range pressure hoặc traffic pattern bất thường.

### Tình huống I — DNS UDP listener tồn tại nhưng query timeout

Server `ss -uanp` có UDP socket `UNCONN` tại :53, nhưng client DNS timeout.

**Diễn giải:** UDP socket không đảm bảo request được nhận/xử lý/response quay về. Đọc DNS logs/RCODE, query IDs, firewall, packet capture, EDNS/fragmentation và resolver behavior.

### Tình huống J — Host không thấy container listener

Host `ss -ltnp` không có :8080, nhưng app container log ghi đang nghe `0.0.0.0:8080`.

**Diễn giải:** network namespace tách socket tables. Quan sát bên trong đúng netns khi được phép, rồi kiểm tra publish port, proxy/NAT và NetworkPolicy.

### Tình huống K — TCP ESTAB nhưng TLS thất bại

Client/server có ESTAB cho TCP/443, cURL báo certificate verify failure hoặc TLS alert.

**Diễn giải:** TCP đã established; kiểm tra SNI, certificate SAN/chain/trust store, mTLS, TLS versions, ALPN và server logs. Không sửa TCP backlog/MTU từ thông báo certificate mismatch.

### Tình huống L — Proxy có hai sockets độc lập

Client→Nginx ESTAB trên :443, nhưng Nginx→backend :8080 đang SYN-SENT hoặc Send-Q cao; client nhận HTTP 504.

**Diễn giải:** cần phân biệt hai **TCP connections**, ghép request IDs, upstream address:port và các log. Client→proxy ESTAB không chứng minh backend connection khỏe.

## 21. Mẫu biên bản điều tra bằng ss

~~~text
Incident ID / người ghi:
Lỗi nguyên văn, application URL/RPC, thời gian UTC:
Client/server, IP:port, TCP/UDP/Unix socket:
Nút quan sát và network namespace/container/VRF:
Linux/kernel, iproute2/ss version nếu cần:
DNS A/AAAA, source/destination thực, IPv4/IPv6:
Route/interface/VPN/NAT/proxy mapping:
Command ss, state, filter, thời điểm T0/T1/T2:
Listener bind/state, Recv-Q/Send-Q:
ESTAB socket local/peer tuple, Recv-Q/Send-Q:
PID/fd/process/UID và systemd socket activation:
TCP -i: RTT/RTO/cwnd/MSS/PMTU/retrans:
TCP -o timer, -m socket memory nếu liên quan:
TCP ListenOverflows/ListenDrops delta:
Process CPU/thread/FD/worker/connection pool:
TLS/HTTP/gRPC logs và request/trace IDs:
Packet capture point/filter/time/capture drops:
Remote process/socket observation tương ứng:
Những dữ kiện quan sát được E1/E2/E3:
Các giả thuyết cạnh tranh H1/H2:
Dữ kiện ủng hộ/phản bác từng giả thuyết:
Phép đo đọc an toàn cần tiếp theo:
Nếu có sửa, owner, baseline, canary, rollback:
Kết luận đúng phạm vi và điều chưa chứng minh:
~~~

### 21.1. Kết luận mẫu đúng mức

> Từ 02:10:00 đến 02:10:15 UTC, backend Linux S trong namespace của service có TCP listener `0.0.0.0:8443` do PID 2345 giữ. Ba mẫu `ss -ltnp` cho thấy LISTEN Recv-Q tăng từ 9 lên 124/128. Counter `ListenOverflows` cũng tăng trong cùng cửa sổ, và application log ghi nhận worker accept bị block. Dữ kiện **ủng hộ giả thuyết accept backlog pressure tại S**, nhưng chưa chứng minh nguyên nhân worker block hay packet nào bị drop. Bước tiếp theo là xem thread/CPU logs và ingress SYN/ACK; chưa chỉnh `somaxconn` hoặc firewall theo phỏng đoán.

Một kết luận tốt luôn ghi tách **những gì kernel báo tại thời điểm đo** khỏi **nguyên nhân cần kiểm chứng**.

## 22. Bài tập tự đánh giá có đáp án

### Bài 1 — Recv-Q của LISTEN

`LISTEN Recv-Q=40 Send-Q=128` có phải 40 bytes payload chưa được ứng dụng đọc không?

**Đáp án:** không. Với TCP LISTEN, Recv-Q thường là **40 connections hoàn tất handshake chờ accept**, Send-Q là backlog limit báo được.

### Bài 2 — ESTAB Recv-Q

TCP ESTAB `Recv-Q=65536` trên server gợi ý gì?

**Đáp án:** kernel đã có bytes được nhận nhưng local app chưa đọc hết. Cần trend và app logs; không chứng minh packet loss.

### Bài 3 — ESTAB Send-Q

ESTAB Send-Q lớn có chắc outbound firewall đang drop không?

**Đáp án:** không. Có thể ACK/RTT/congestion/remote window/send rate hoặc buffer behavior; xem `ss -ti`, receiver/capture.

### Bài 4 — ESTAB và HTTP

TCP ESTAB nhưng HTTP 503. Có thể tuyên bố ss cho thấy service khỏe không?

**Đáp án:** không. ESTAB chỉ transport; HTTP 503 đòi proxy/backend/application log.

### Bài 5 — SYN-SENT không có trong snapshot

Client timeout nhưng một `ss state syn-sent` không có dòng. Có chứng minh client chưa phát SYN?

**Đáp án:** không. State có thể chuyển quá nhanh; cần đúng timestamp/packet trace.

### Bài 6 — CLOSE-WAIT tăng

Cùng PID tăng CLOSE-WAIT từ 20 lên 800 trong vài phút. Hướng điều tra?

**Đáp án:** application chưa close sau remote FIN, có thể cleanup leak/blocked worker; xác minh FD/thread logs và trend.

### Bài 7 — TIME-WAIT nhiều

10.000 TIME-WAIT nhưng không có connect errors. Có nên tắt TIME-WAIT?

**Đáp án:** không. Đây là TCP behavior hợp lệ; cần user impact/port pressure trước khi tuning.

### Bài 8 — Loopback listener

`127.0.0.1:8080` phục vụ trực tiếp client ở máy khác qua IP NIC không?

**Đáp án:** không qua chính listener loopback đó. Có thể có reverse proxy/forward, phải xem thiết kế trước khi đổi bind.

### Bài 9 — IPv6 wildcard

`[::]:8443` chứng minh IPv4 reachable?

**Đáp án:** không. Cần biết `IPV6_V6ONLY`, IPv4 socket và network/firewall policies.

### Bài 10 — Không có PID trong TIME-WAIT

Socket TIME-WAIT không có process field nghĩa là process leak?

**Đáp án:** không. TIME-WAIT do kernel duy trì sau close; mapping process không bắt buộc.

### Bài 11 — Container socket

Host ss không thấy TCP :8080 nhưng container có listener. Vì sao?

**Đáp án:** khác network namespace. Cần ss bên trong đúng netns và kiểm tra host publish/NAT/proxy.

### Bài 12 — UDP UNCONN

Socket UDP :53 là UNCONN có nghĩa chưa TCP handshake nên DNS không hoạt động?

**Đáp án:** không. UDP không có TCP handshake; UNCONN có thể là listener UDP bình thường.

### Bài 13 — Backlog gần đầy

`LISTEN Recv-Q=126 Send-Q=128` kéo dài. Nguồn đối chiếu?

**Đáp án:** ListenOverflows/Drops delta, worker/accept loop CPU, FD, connection rate và ingress packet trace nếu cần.

### Bài 14 — RTT trong ss -i

`rtt=30ms` có chứng minh mọi router trung gian latency dưới 30ms?

**Đáp án:** không. RTT là ước tính end-to-end của chính TCP flow, không phân rã các hop.

### Bài 15 — skmem rb

`skmem:rb131072` chắc là 131072 bytes data đang đợi app đọc?

**Đáp án:** không. Đó có thể là receive buffer limit/accounting theo kernel, khác TCP Recv-Q.

### Bài 16 — Hai flow qua proxy

Client→proxy ESTAB, proxy→backend SYN-SENT. Có thể kết luận backend ESTAB?

**Đáp án:** không. Hai sockets độc lập; cần upstream/backend listener, route, firewall và proxy logs.

## 23. Checklist trước khi kết luận từ ss

- [ ] Đã ghi lỗi nguyên văn, IP:port thực, protocol, thời gian UTC.
- [ ] Đã biết socket table thuộc network namespace/container/VRF nào.
- [ ] Đã phân biệt TCP, UDP và Unix domain socket.
- [ ] Đã dùng `-n` và filter hẹp; không xuất dữ liệu nhạy cảm không cần thiết.
- [ ] Đã đọc state trước khi diễn giải Recv-Q/Send-Q.
- [ ] Không đọc LISTEN Recv-Q như bytes payload hoặc Send-Q như bytes chờ ACK.
- [ ] Không đồng nhất SYN backlog với accept backlog.
- [ ] Biết ESTAB Recv-Q là data local stack chưa được app đọc theo snapshot.
- [ ] Biết ESTAB Send-Q là data tồn đọng/chờ ACK theo kernel, không phải router drop count.
- [ ] Đã xem local/remote IP:port và NAT/proxy route thực.
- [ ] Đã kiểm tra listener bind loopback, wildcard hay IP cụ thể.
- [ ] Không coi `[::]` luôn phục vụ IPv4.
- [ ] Không coi ESTAB nghĩa là TLS/HTTP/gRPC thành công.
- [ ] Không coi UDP UNCONN là TCP handshake lỗi.
- [ ] Khi `-p` thiếu PID, xét quyền/procfs/TIME-WAIT/namespace.
- [ ] Đã xét systemd socket activation và nhiều listener qua SO_REUSEPORT.
- [ ] Không coi TIME-WAIT nhiều hay CLOSE-WAIT đơn lẻ là bug ngay.
- [ ] Khi cần, đã đọc `ss -ti/-o/-m` với giới hạn của field/phiên bản.
- [ ] Đã lấy vài snapshot giới hạn thay vì suy từ một ảnh chụp.
- [ ] Đã ghép queue với process CPU/FD/worker/app logs.
- [ ] Nếu dùng packet capture, đã xác nhận filter, thời gian và capture drops.
- [ ] Không chạy `ss -K`, kill/restart hoặc sửa sysctl/firewall như bước quan sát.
- [ ] Nếu cần thay đổi, có owner, baseline, canary, metrics và rollback.
- [ ] Báo cáo tách quan sát kernel với nguyên nhân chưa chứng minh.

**Kết luận bài học:** `ss` là công cụ quan trọng để **đọc socket, hàng đợi và tiến trình liên quan** trên Linux. Muốn tránh kết luận sai, phải đặt queue trong đúng **protocol/TCP state**, xác định đúng địa chỉ/port, PID và network namespace, sau đó đọc thêm RTT/RTO/cwnd/retrans/timers/memory khi có câu hỏi cụ thể. Một listener không bảo đảm mọi client reachable, ESTAB không bảo đảm TLS/HTTP thành công, và một snapshot Send-Q lớn không xác định packet loss trên router. Kết hợp những quan sát của `ss` với log ứng dụng, device counters và packet capture có giới hạn giúp khoanh vùng nguyên nhân mà **không thay đổi cấu hình theo phỏng đoán**.


