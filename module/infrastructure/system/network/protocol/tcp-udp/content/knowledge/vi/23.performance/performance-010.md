# Cổng tạm thời, conntrack và giới hạn số kết nối

Một ứng dụng có thể mở nhiều socket TCP/UDP nhưng số kết nối đồng thời không tăng vô hạn. Khi tạo kết nối outbound, hệ điều hành thường cấp một **ephemeral port** (cổng tạm thời) làm cổng nguồn. Firewall, NAT và Linux netfilter có thể cần một **conntrack entry** cho mỗi flow. Ở phía server, mỗi socket đang mở cũng tiêu thụ file descriptor, bộ nhớ kernel và năng lực xử lý; hàng đợi `listen()` chỉ giữ các kết nối đang chờ được `accept()`.

Các giới hạn này khác nhau và tạo ra lỗi khác nhau. Port exhaustion xảy ra khi không còn tuple nguồn phù hợp để mở kết nối mới; conntrack exhaustion xảy ra khi bảng theo dõi flow của firewall/router đầy; file descriptor exhaustion xảy ra khi tiến trình hoặc hệ thống không còn handle; backlog overflow xảy ra khi server không nhận kết nối pending đủ nhanh. Tăng một giới hạn không tự giải quyết các giới hạn còn lại.

## 1. Ephemeral port là gì?

Khi client mở kết nối TCP đến server, ứng dụng thường chỉ chỉ định địa chỉ và cổng đích. Hệ điều hành tự chọn một cổng nguồn tạm thời từ dải port động để phân biệt socket outbound.

Ví dụ:

```text
Client                                      Server
192.0.2.10:53024  ------------------------>  198.51.100.20:443
       source port                         destination port
```

`53024` là ví dụ về ephemeral source port. Nó không phải cổng dịch vụ cố định và có thể thay đổi giữa các kết nối. Server thường lắng nghe trên cổng đã biết như `443`, trong khi client dùng cổng nguồn động.

Một flow TCP được nhận diện bởi protocol và bộ tuple gồm địa chỉ/cổng nguồn cùng địa chỉ/cổng đích. Với cùng địa chỉ nguồn và cùng endpoint đích, một kết nối TCP đang tồn tại không thể được phân biệt với một kết nối khác nếu toàn bộ tuple giống hệt. Vì vậy, client thường cần một source port khác cho mỗi kết nối đồng thời đến cùng một địa chỉ IP và cổng đích từ cùng địa chỉ IP local.

## 2. Dải ephemeral port và giới hạn lý thuyết

Hệ điều hành có dải port động riêng. Dải này có thể cấu hình và khác giữa Linux, Windows, macOS và các phiên bản. Không nên hardcode một dải port dựa trên máy khác.

Trên Linux, có thể xem dải IPv4 ephemeral port bằng:

```bash
sysctl net.ipv4.ip_local_port_range
```

Ví dụ output có dạng:

```text
net.ipv4.ip_local_port_range = 32768 60999
```

Đây chỉ là ví dụ; hãy dùng giá trị thực trên host. Nếu dải gồm `L` đến `H`, số port trong dải là:

\[
N = H - L + 1
\]

Với ví dụ trên, dải có `28.232` port. Đây là số port danh nghĩa trong dải, không phải cam kết có thể mở đúng số kết nối đến mọi đích. Port có thể đang được sử dụng, bị loại khỏi lựa chọn bởi cấu hình reserved port, bị ràng buộc bởi socket khác hoặc bị giữ trong trạng thái như `TIME_WAIT`.

Trên Windows, có thể kiểm tra dải dynamic port riêng cho TCP và UDP:

```powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv4 show dynamicport udp
```

IPv6 có thể có cấu hình tương ứng riêng. Hãy kiểm tra đúng giao thức và family địa chỉ đang dùng.

## 3. Vì sao ephemeral port có thể cạn?

Một tình huống điển hình là client tạo rất nhiều kết nối TCP ngắn đến cùng một server endpoint rồi đóng chúng ngay. Khi client chủ động đóng kết nối, socket có thể đi vào `TIME_WAIT` để TCP xử lý các segment trễ và bảo vệ kết nối mới khỏi nhầm dữ liệu cũ. Trong thời gian này, một phần tuple nguồn chưa thể được tái sử dụng cho kết nối cùng endpoint theo cách thông thường.

Ví dụ:

```text
Client 192.0.2.10                 API 198.51.100.20:443
  53001 ------------------------------> connection 1
  53002 ------------------------------> connection 2
  53003 ------------------------------> connection 3
  ...
  53001 -> TIME_WAIT
  53002 -> TIME_WAIT
  53003 -> TIME_WAIT
```

Nếu ứng dụng liên tục tạo kết nối mới nhanh hơn tốc độ tuple được giải phóng, nó có thể không tìm được source port phù hợp. Trên Linux, `connect()` có thể thất bại với `EADDRNOTAVAIL`; bind một cổng đã được sử dụng có thể gây `EADDRINUSE`.

Không phải mọi kết nối TCP đóng đều tạo ra `TIME_WAIT` trên cùng máy: trạng thái này thường nằm ở endpoint thực hiện active close, và cách hiển thị phụ thuộc socket state cùng hệ điều hành. Hãy đo thay vì giả định.

## 4. TIME_WAIT không phải kết nối ứng dụng còn hoạt động

`TIME_WAIT` là trạng thái TCP sau khi đóng, không phải socket đang phục vụ request mới. Nó giữ thông tin cần thiết trong một khoảng thời gian để xử lý segment cũ và đảm bảo lần đóng được hoàn tất an toàn.

Một lượng `TIME_WAIT` lớn có thể là dấu hiệu ứng dụng tạo quá nhiều kết nối ngắn, nhưng bản thân `TIME_WAIT` không nhất thiết là lỗi. Vấn đề xuất hiện khi số tuple bị giữ lại gây áp lực lên dải ephemeral port hoặc tài nguyên hệ thống.

Trên Linux, có thể đếm socket `TIME_WAIT`:

```bash
ss -tan state time-wait | wc -l
```

Để giảm churn kết nối, thường nên ưu tiên:

- Dùng HTTP keep-alive hoặc connection pooling để tái sử dụng TCP connection.
- Tái sử dụng client/session thay vì tạo socket mới cho từng request.
- Đặt giới hạn số kết nối đồng thời và tốc độ tạo kết nối.
- Dùng timeout hợp lý và đóng socket đúng vòng đời.
- Kiểm tra connection reuse ở proxy, load balancer và thư viện client.

Không nên tùy tiện rút ngắn `TIME_WAIT` hoặc bật kernel option cũ chỉ để che triệu chứng. Việc tái sử dụng tuple không an toàn có thể gây nhầm segment cũ với kết nối mới; các option phụ thuộc phiên bản kernel và cần hiểu rõ tác động trước khi thay đổi.

## 5. Một source port có thể dùng cho nhiều kết nối không?

Port không đứng một mình; TCP phân biệt connection bằng tuple. Cùng một source port có thể xuất hiện trong các kết nối đến endpoint khác nhau nếu toàn bộ tuple không xung đột và hệ điều hành cho phép bind/reuse tương ứng.

Ví dụ, cùng client source port `53024` có thể xuất hiện trong hai tuple khác nhau:

```text
192.0.2.10:53024 -> 198.51.100.20:443
192.0.2.10:53024 -> 203.0.113.30:443
```

Điều này không có nghĩa ứng dụng có thể tự bind tùy ý cùng một port cho mọi socket. Quy tắc phân bổ ephemeral port và reuse phụ thuộc API, socket options, địa chỉ local/remote và trạng thái kết nối. Khi tất cả kết nối đi đến cùng một endpoint từ cùng một địa chỉ nguồn, số tuple khả dụng thường bị giới hạn rõ hơn bởi dải port động.

Thêm địa chỉ IP nguồn có thể tăng số tuple khả dụng trong một số kiến trúc, nhưng kéo theo định tuyến, policy firewall, NAT và vận hành phức tạp hơn. Đây không phải lựa chọn đầu tiên thay cho connection pooling.

## 6. NAT có thể làm giới hạn port chặt hơn

Khi nhiều máy client đi qua cùng một NAT gateway, các kết nối outbound có thể được dịch sang một hoặc một nhóm địa chỉ IP public. NAT phải duy trì mapping để chuyển packet trả về đúng máy và socket bên trong.

```text
Client A 10.0.0.10:51001 ----\
                              \       NAT public IP
                               >---- 203.0.113.5:62001 ----> Server:443
                              /
Client B 10.0.0.11:51001 ----/
```

Ví dụ trên chỉ minh họa việc NAT có thể dịch địa chỉ/cổng nguồn. Mapping thực tế phụ thuộc loại NAT, endpoint đích, giao thức và chính sách thiết bị.

Một NAT có ít địa chỉ public hoặc ít port khả dụng có thể cạn mapping dù từng client riêng lẻ vẫn còn ephemeral port. Các dấu hiệu thường gặp là nhiều kết nối mới timeout, reset hoặc không thiết lập được khi tải tăng. Cần kiểm tra cả client source port lẫn bảng mapping trên NAT.

## 7. Conntrack là gì?

Conntrack (connection tracking) là cơ chế theo dõi trạng thái flow trong Linux netfilter và các firewall/router có stateful inspection. Thiết bị tạo entry để biết packet thuộc flow nào, chiều đi/về, trạng thái giao thức và thông tin NAT liên quan nếu có.

Conntrack không chỉ theo dõi TCP. Nó cũng có thể theo dõi UDP dưới dạng flow với trạng thái và timeout do hệ thống suy ra từ traffic; UDP bản thân không có handshake hay close handshake như TCP.

Một conntrack entry thường giúp firewall xác định packet trả về có thuộc flow đã được cho phép hay không. Với NAT, entry còn giữ thông tin cần thiết để dịch packet chiều ngược lại.

Conntrack entry không đồng nghĩa một socket ứng dụng đang mở. Một TCP socket có thể đã đóng nhưng entry còn tồn tại trong timeout; UDP flow cũng có thể được theo dõi dù ứng dụng không gọi API kết nối UDP. Ngược lại, traffic được cấu hình NOTRACK hoặc không đi qua conntrack có thể không tạo entry tương ứng.

## 8. Conntrack table exhaustion

Bảng conntrack có giới hạn số entry. Khi số flow được theo dõi tăng đến giới hạn, kernel không thể thêm entry mới. Packet thuộc flow mới có thể bị drop hoặc không được xử lý như mong đợi; các kết nối mới bắt đầu timeout dù server đích vẫn khỏe.

Trên Linux, các giá trị thường được kiểm tra gồm:

```bash
# Số conntrack entry hiện tại
cat /proc/sys/net/netfilter/nf_conntrack_count

# Giới hạn tối đa
cat /proc/sys/net/netfilter/nf_conntrack_max

# Thống kê conntrack nếu công cụ conntrack-tools đã cài
sudo conntrack -S
```

Nếu `nf_conntrack_count` tiến sát `nf_conntrack_max`, thiết bị đang gần giới hạn entry. Kernel log có thể xuất hiện thông báo tương tự `nf_conntrack: table full, dropping packet`. Cần kiểm tra log đúng thời điểm lỗi.

`nf_conntrack_max` không phải giới hạn số TCP socket của một tiến trình. Nó giới hạn entry mà conntrack quản lý trong phạm vi cấu hình liên quan. Một entry có thể là TCP flow, UDP flow hoặc flow giao thức khác; timeout và trạng thái ảnh hưởng thời gian entry được giữ.

## 9. Điều gì làm conntrack table tăng nhanh?

Một số tình huống thường tạo áp lực conntrack:

- Rất nhiều kết nối TCP ngắn được tạo và đóng liên tục.
- Nhiều UDP flow từ nhiều cặp địa chỉ/cổng khác nhau.
- UDP timeout quá dài so với đặc tính traffic, khiến entry cũ tồn tại lâu.
- NAT gateway tập trung traffic của nhiều client.
- Traffic scan, burst hoặc tấn công tạo nhiều flow mới.
- Một dịch vụ bị retry storm và tạo nhiều kết nối mới khi upstream đang lỗi.

Không nên chỉ tăng `nf_conntrack_max` mà không xem memory và flow churn. Mỗi entry tiêu thụ bộ nhớ kernel; tăng giới hạn có thể khiến thiết bị dùng thêm RAM. Hãy xác định flow nào chiếm bảng, thời gian tồn tại, tốc độ tạo mới và liệu có traffic không mong muốn.

## 10. Giới hạn số kết nối ở server

Một TCP listening socket có thể nhận nhiều kết nối. Khi client kết nối, server tạo một accepted socket riêng cho mỗi kết nối thành công; các socket được phân biệt bằng tuple nguồn/đích. Do đó, server không bị giới hạn chỉ bởi việc cổng `443` có một listener.

Số kết nối server phục vụ được phụ thuộc nhiều giới hạn:

| Giới hạn | Ý nghĩa | Dấu hiệu khi chạm giới hạn |
| --- | --- | --- |
| File descriptor per process | Mỗi socket/connection thường cần một FD | `EMFILE` khi tiến trình hết FD |
| System-wide file handles | Tổng handle toàn hệ thống | `ENFILE` hoặc lỗi tạo socket/file ở nhiều process |
| Socket memory | Buffer và cấu trúc kernel cho mỗi socket | Áp lực RAM, allocation failure hoặc hiệu năng giảm |
| Listen accept queue | Kết nối đã bắt tay nhưng chưa được ứng dụng `accept()` | Queue tăng, connection setup chậm hoặc bị ảnh hưởng khi overflow |
| SYN backlog | Yêu cầu kết nối TCP chưa hoàn tất handshake | SYN queue đầy, retransmission hoặc handshake timeout |
| CPU/worker capacity | Năng lực accept, TLS handshake, request processing | CPU cao, latency tăng, queue ứng dụng tăng |
| Conntrack/NAT | Flow được firewall/router theo dõi | Flow mới bị drop hoặc timeout ở thiết bị trung gian |

## 11. listen backlog không phải giới hạn tổng kết nối

Tham số `listen(backlog)` quy định kích thước hàng đợi kết nối đang chờ được ứng dụng chấp nhận, không phải tổng số established connection mà server có thể giữ. Trên Linux, backlog thực tế còn bị giới hạn bởi `net.core.somaxconn`; hàng đợi SYN chưa hoàn tất có tham số riêng như `net.ipv4.tcp_max_syn_backlog`.

Nếu event loop hoặc thread accept không gọi `accept()` đủ nhanh, accept queue có thể đầy trong burst. Điều đó khác với việc server đã đạt giới hạn tổng số socket đang mở. Tăng backlog có thể hấp thụ burst lớn hơn nhưng không làm ứng dụng xử lý request nhanh hơn và không sửa giới hạn FD hay RAM.

Kiểm tra trên Linux:

```bash
# Xem listener và queue
ss -lnt

# Giới hạn backlog accept
sysctl net.core.somaxconn

# Hàng đợi SYN chưa hoàn tất
sysctl net.ipv4.tcp_max_syn_backlog
```

Trong output `ss -lnt`, `Recv-Q` của listener thường thể hiện số kết nối đang chờ accept; `Send-Q` thể hiện backlog tối đa được áp dụng cho listener. Hãy xác nhận theo phiên bản công cụ/kernel.

## 12. File descriptor và giới hạn tiến trình

Trên Unix-like systems, socket được đại diện bởi file descriptor. Một server có 20.000 TCP connections thường cần xấp xỉ 20.000 FD chỉ cho các accepted sockets, chưa tính listener, log file, pipe, database connections và file khác.

Kiểm tra giới hạn trong shell Linux:

```bash
# Giới hạn FD mềm của shell hiện tại
ulimit -n

# Giới hạn hệ thống về file handles
cat /proc/sys/fs/file-max

# Số FD đang mở của một process (thay PID bằng process ID thực)
ls /proc/PID/fd | wc -l
```

Nếu tiến trình hết giới hạn FD, `accept()` hoặc `socket()` có thể thất bại với `EMFILE`. Nếu toàn hệ thống hết file handles, có thể gặp `ENFILE`. Tăng `ulimit -n` cho service cần cập nhật đúng service manager/container limit; thay đổi ở terminal hiện tại không nhất thiết áp dụng cho process đã chạy.

Trên Windows, có thể xem connection và PID:

```powershell
Get-NetTCPConnection | Group-Object State | Sort-Object Count -Descending
Get-NetTCPConnection -State Established | Measure-Object
```

Windows không dùng cùng mô hình `ulimit -n` của POSIX; cần xem giới hạn handle, socket và tài nguyên của process/hệ thống theo công cụ Windows.

## 13. Phân biệt bốn kiểu cạn tài nguyên

| Triệu chứng | Nơi cần kiểm tra trước | Lỗi/dấu hiệu có thể gặp |
| --- | --- | --- |
| Client không mở thêm outbound connection đến cùng endpoint | Ephemeral port và `TIME_WAIT` trên client | `EADDRNOTAVAIL`, số `TIME_WAIT` cao |
| Nhiều client qua NAT không mở được flow mới | NAT mapping/port capacity và conntrack table trên gateway | Flow mới timeout, conntrack table full, mapping allocation failure |
| Server không tạo/accept thêm socket dù port còn | FD limit, system handles, memory, accept loop | `EMFILE`, `ENFILE`, accept queue tăng |
| Kết nối mới thất bại theo burst dù server còn tài nguyên | SYN backlog/accept backlog hoặc firewall | SYN retransmission, queue overflow, setup timeout |

Một lỗi timeout không tự chỉ ra thành phần nào đã đầy. Hãy so sánh thời điểm, vị trí phát sinh lỗi và trạng thái ở cả client, server, NAT/firewall/load balancer.

## 14. Quy trình chẩn đoán theo từng lớp

1. Xác định lỗi xảy ra ở client mở outbound connection, server nhận inbound hay NAT/firewall chuyển tiếp.
2. Ghi lại tuple nguồn/đích, protocol, thời điểm lỗi và mã lỗi socket.
3. Trên client, xem ephemeral range, số kết nối `TIME_WAIT` và tốc độ tạo kết nối mới.
4. Trên gateway, xem conntrack count/max, thống kê drop và log table full; kiểm tra NAT mapping nếu có.
5. Trên server, xem established sockets, listener queues, FD đang dùng, FD limit và RAM.
6. Nếu backlog tăng, kiểm tra tốc độ `accept()` và thời gian xử lý trước khi tăng backlog.
7. Đối chiếu packet capture ở hai phía để biết SYN, SYN-ACK, ACK hoặc traffic trả về mất ở đâu.
8. Thay đổi một giới hạn tại đúng lớp, đo lại và kiểm tra memory/latency sau thay đổi.

## 15. Lệnh quan sát nhanh trên Linux

```bash
# Tóm tắt TCP/UDP socket
ss -s

# Đếm kết nối TCP established
ss -tan state established | wc -l

# Đếm TIME_WAIT
ss -tan state time-wait | wc -l

# Xem listener và backlog
ss -lnt

# Xem ephemeral port range
sysctl net.ipv4.ip_local_port_range

# Xem conntrack occupancy và capacity
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Xem file descriptor limits
ulimit -n
cat /proc/sys/fs/file-max
```

Nếu cài `conntrack-tools`, `conntrack -S` cho thêm thống kê như insert failure và drop. Dùng `conntrack -L` để liệt kê entry cần điều tra; trên gateway nhiều traffic, output có thể rất lớn nên lọc theo protocol, địa chỉ hoặc port thay vì dump toàn bảng.

## 16. Giảm port churn và tăng năng lực có kiểm soát

Các biện pháp nên cân nhắc theo thứ tự từ ứng dụng đến hệ điều hành:

- Tái sử dụng TCP connection qua keep-alive, connection pool hoặc multiplexing khi giao thức hỗ trợ.
- Giới hạn số kết nối đồng thời và tạo kết nối theo rate phù hợp.
- Đặt timeout và retry budget để lỗi upstream không tạo retry storm.
- Dùng nhiều worker/accept loop phù hợp nhưng tránh vượt năng lực CPU và RAM.
- Điều chỉnh ephemeral range hoặc FD limit chỉ sau khi xác nhận đó là nút thắt thực tế.
- Tăng conntrack capacity khi đủ RAM và hiểu rõ lượng entry dự kiến; đồng thời xem timeout, traffic churn và NAT capacity.
- Scale gateway/NAT hoặc phân bổ traffic qua nhiều địa chỉ public khi mapping capacity thực sự là giới hạn.

Không nên bật `SO_REUSEADDR` hoặc `SO_REUSEPORT` với kỳ vọng chúng tự giải quyết mọi ephemeral port exhaustion. `SO_REUSEADDR` chủ yếu ảnh hưởng quy tắc bind/restart theo nền tảng; `SO_REUSEPORT` hỗ trợ nhiều listener cùng bind một endpoint trong các điều kiện cho phép. Chúng không làm tăng vô hạn số tuple outbound khả dụng và không mở rộng conntrack table.

## 17. Những điểm cần nhớ

- Ephemeral port là cổng nguồn động thường được hệ điều hành cấp cho kết nối outbound.
- Khả năng mở kết nối phụ thuộc tuple nguồn/đích, không chỉ một con số port; cùng endpoint đích có thể làm source port trở thành giới hạn.
- Kết nối ngắn tạo churn và `TIME_WAIT`; connection pooling thường giảm áp lực tốt hơn tinh chỉnh timer.
- NAT có thể làm nhiều client chia sẻ một tập port public và mapping capacity.
- Conntrack theo dõi flow TCP/UDP và có giới hạn entry riêng; table full có thể làm flow mới bị drop.
- Conntrack entry không đồng nghĩa socket ứng dụng đang mở.
- `listen(backlog)` là hàng đợi kết nối pending, không phải giới hạn tổng established connections.
- Số socket server còn phụ thuộc FD, system handles, kernel memory, CPU và năng lực `accept()`/worker.
- Phân biệt `EADDRNOTAVAIL`, `EADDRINUSE`, `EMFILE`, `ENFILE` với conntrack drop và backlog overflow.
- Chẩn đoán từ client, server và NAT/firewall trước khi tăng giới hạn; mọi thay đổi cần tính cả bộ nhớ và tải vận hành.
