# TIME-WAIT nhiều, cạn cổng tạm thời và giới hạn thiết kế

Khi một ứng dụng tạo rồi đóng rất nhiều TCP connection trong thời gian ngắn, hệ điều hành có thể hiển thị số socket ở trạng thái `TIME_WAIT` tăng cao. Đây thường là hành vi đúng của TCP: endpoint chủ động đóng kết nối giữ trạng thái này trong một khoảng thời gian để ACK cuối có thể được truyền lại và segment cũ không bị nhầm vào một connection mới.

Vấn đề vận hành xuất hiện khi tốc độ tạo connection mới vượt khả năng sử dụng lại tuple địa chỉ/port, đặc biệt với client liên tục kết nối đến cùng một server. Khi đó, dải ephemeral port có thể bị sử dụng hết tạm thời và thao tác `connect()` thất bại. Cách xử lý bền vững thường bắt đầu từ thiết kế vòng đời connection: giữ kết nối lâu hơn, dùng connection pool hoặc multiplexing, giới hạn connection churn và đo đúng phạm vi cạn cổng.

Sau bài học, bạn có thể:

- Giải thích mục đích và vòng đời của TCP `TIME_WAIT`.
- Xác định endpoint nào thường đi vào `TIME_WAIT` và vì sao.
- Phân biệt `TIME_WAIT`, `FIN_WAIT_2`, `CLOSE_WAIT` và accept backlog.
- Giải thích ephemeral port và giới hạn tuple TCP khi tạo nhiều kết nối đến cùng đích.
- Phân biệt cạn cổng trên host với cạn port mapping tại NAT hoặc load balancer.
- Chẩn đoán bằng `ss`, `nstat`, `/proc`, `netstat` và PowerShell.
- Chọn connection pooling, keep-alive, multiplexing, giới hạn concurrency và mở rộng port range khi phù hợp.
- Đánh giá rủi ro của các sysctl liên quan thay vì tắt `TIME_WAIT` một cách máy móc.

## 1. TIME_WAIT là trạng thái TCP có chủ đích

### 1.1. TCP cần giữ trạng thái sau khi đóng

TCP là giao thức có trạng thái. Khi hai endpoint đóng connection, FIN và ACK được trao đổi để xác nhận từng chiều của luồng byte đã kết thúc. Endpoint chủ động đóng thường đi vào `TIME_WAIT` sau khi nhận FIN cuối và gửi ACK cuối cùng.

`TIME_WAIT` thường được duy trì trong khoảng **2 × MSL** (Maximum Segment Lifetime) theo mô hình TCP. MSL là giới hạn thời gian một segment cũ có thể còn tồn tại trong mạng. Giá trị timer thực tế và cách triển khai phụ thuộc hệ điều hành; không nên giả định mọi nền tảng giữ đúng cùng một số giây.

### 1.2. Hai lý do quan trọng của TIME_WAIT

TIME_WAIT có hai mục đích chính:

1. **Cho phép retransmit ACK cuối:** nếu ACK cuối bị mất, peer còn ở `LAST_ACK` có thể retransmit FIN. Endpoint ở `TIME_WAIT` vẫn còn trạng thái để nhận FIN lặp lại và gửi lại ACK.
2. **Ngăn segment cũ làm nhiễu connection mới:** giữ tuple trong một khoảng thời gian giúp segment trễ thuộc connection trước không bị hiểu nhầm là dữ liệu của một connection mới dùng lại cùng tuple.

Vì vậy, `TIME_WAIT` không phải một lỗi hay một connection ứng dụng còn mở. Nó là một phần của quy trình đóng TCP an toàn.

### 1.3. Sơ đồ đóng kết nối thông thường

```text
Endpoint chủ động đóng                    Endpoint thụ động đóng
        |                                          |
        |---------------- FIN -------------------->|
        |<--------------- ACK ---------------------|
        |                                          |
        |<--------------- FIN ---------------------|
        |---------------- ACK -------------------->|
        |                                          |
        |  TIME_WAIT                               |  CLOSED
        |  giữ trạng thái trong 2 MSL              |
        |                                          |
        +---------------- hết timer ----------------+
```

Endpoint gửi FIN đầu tiên thường là active closer và thường đi vào `TIME_WAIT`. Endpoint nhận FIN đầu tiên thường là passive closer và thường kết thúc qua `LAST_ACK`. Nếu hai phía đóng gần như đồng thời (simultaneous close), cả hai có thể đi vào `TIME_WAIT`.

### 1.4. TIME_WAIT không đồng nghĩa file descriptor vẫn mở

Sau khi ứng dụng `close()` socket, file descriptor hoặc socket handle của ứng dụng thường đã được giải phóng. Kernel vẫn giữ một cấu trúc trạng thái TCP rút gọn để xử lý timer và segment liên quan. Do đó, đếm số dòng `TIME_WAIT` không đồng nghĩa có cùng số file descriptor đang mở trong tiến trình.

Điều này cũng có nghĩa tăng `ulimit -n` không trực tiếp giải quyết tình trạng cạn ephemeral port do nhiều tuple đang ở TIME_WAIT.

## 2. Phân biệt các trạng thái đóng TCP

### 2.1. TIME_WAIT

Endpoint đã hoàn thành phần lớn quá trình đóng và đang giữ tuple trong thời gian chờ. Trạng thái này thường xuất hiện ở phía active closer. Một số lượng lớn có thể là kết quả tự nhiên của connection churn.

### 2.2. FIN_WAIT_1 và FIN_WAIT_2

- `FIN_WAIT_1`: endpoint đã gửi FIN và đang chờ ACK cho FIN hoặc các bước đóng tiếp theo.
- `FIN_WAIT_2`: FIN đã được ACK, nhưng endpoint chưa nhận FIN từ chiều còn lại.

`FIN_WAIT_2` tồn tại lâu có thể chỉ ra peer không đóng chiều gửi còn lại hoặc ứng dụng/protocol có half-close. Đây là vấn đề khác với TIME_WAIT.

Trên Linux, `net.ipv4.tcp_fin_timeout` liên quan đến thời gian giữ một số connection orphan ở `FIN_WAIT_2`; nó **không phải** tham số rút ngắn TIME_WAIT. Không thay đổi tham số này với kỳ vọng làm giảm số TIME_WAIT.

### 2.3. CLOSE_WAIT và LAST_ACK

- `CLOSE_WAIT`: peer đã gửi FIN, local TCP stack đã xác nhận, nhưng ứng dụng local chưa đóng socket của mình. Nếu số lượng tăng liên tục, ứng dụng có thể quên `close()` hoặc giữ socket quá lâu.
- `LAST_ACK`: endpoint đã gửi FIN sau khi nhận FIN từ peer và đang chờ ACK cuối.

`CLOSE_WAIT` kéo dài thường là dấu hiệu cần kiểm tra vòng đời socket trong ứng dụng. `TIME_WAIT` cao thường liên quan tốc độ đóng connection và phía chủ động đóng.

### 2.4. Bảng trạng thái để chẩn đoán

| Trạng thái | Ý nghĩa khái quát | Hướng điều tra |
|---|---|---|
| `TIME_WAIT` | Đóng TCP gần hoàn tất; đang chờ hết timer | Connection churn, active closer, port tuple và thời gian giữ trạng thái. |
| `FIN_WAIT_1` | Đã gửi FIN, chờ xác nhận | ACK bị mất, peer chậm hoặc đường truyền có vấn đề. |
| `FIN_WAIT_2` | FIN đã được ACK, chờ FIN chiều kia | Half-close, peer không đóng hoặc ứng dụng giữ chiều gửi. |
| `CLOSE_WAIT` | Peer đã đóng chiều gửi, ứng dụng local chưa đóng | Leak socket hoặc xử lý close thiếu trong ứng dụng. |
| `LAST_ACK` | Đã gửi FIN sau khi nhận FIN, chờ ACK cuối | ACK cuối bị mất hoặc peer không phản hồi. |
| `SYN_RECV` | Đang chờ hoàn tất handshake | SYN backlog, packet loss hoặc tải handshake. |
| `ESTABLISHED` | Connection đang hoạt động | Connection pool, concurrency và số phiên đang dùng. |

Không gộp mọi trạng thái có chữ `WAIT` thành một vấn đề. Mỗi trạng thái biểu thị một giai đoạn khác nhau của TCP.

## 3. Ephemeral port và giới hạn tuple TCP

### 3.1. Ephemeral port là gì?

Khi client mở kết nối outbound mà không chỉ định local port, hệ điều hành thường chọn một port tạm (ephemeral port) làm source port. Ví dụ:

```text
Client: 10.1.2.30:53014  --->  Server: 203.0.113.40:443
```

Port `53014` là ví dụ về ephemeral source port. Server lắng nghe trên port `443`; mỗi connection được phân biệt bởi địa chỉ và port hai đầu cùng giao thức.

### 3.2. TCP connection được nhận diện bằng tuple

Một TCP connection được phân biệt bởi bộ bốn:

```text
(local IP, local port, remote IP, remote port)
```

Giao thức TCP cũng là một phần của ngữ cảnh socket. Cùng local port có thể được dùng cho nhiều connection nếu remote endpoint khác nhau và hệ điều hành cho phép, vì tuple đầy đủ khác nhau. Nhưng khi một client tạo nhiều connection liên tiếp đến **cùng một remote IP:port** từ cùng local IP, số local source port có thể dùng là hữu hạn.

### 3.3. Vì sao TIME_WAIT làm chậm việc tái sử dụng port?

Khi client chủ động đóng connection, tuple của connection có thể tiếp tục ở TIME_WAIT. Một connection mới đến cùng remote endpoint không thể luôn lập tức dùng lại đúng tuple đó một cách an toàn. Nếu client tạo connection mới quá nhanh, nhiều source port sẽ bị giữ trong TIME_WAIT cùng lúc.

Ví dụ:

```text
10.1.2.30:53014 -> 203.0.113.40:443  TIME_WAIT
10.1.2.30:53015 -> 203.0.113.40:443  TIME_WAIT
10.1.2.30:53016 -> 203.0.113.40:443  TIME_WAIT
...
```

Nếu dải port khả dụng nhỏ và tốc độ connection churn cao, client có thể không còn source port phù hợp để mở connection mới đến cùng đích.

### 3.4. Không phải mọi TIME_WAIT đều chiếm một ephemeral port theo cùng cách

Tác động phụ thuộc tuple và cách hệ điều hành quản lý port. TIME_WAIT trên một server nhận connection không giống trường hợp một client outbound liên tục kết nối đến cùng một đích. Server có thể dùng cùng listening port cho nhiều client vì remote tuple khác nhau; cạn ephemeral source port thường rõ hơn ở phía khởi tạo nhiều kết nối outbound.

Một máy cũng có thể có nhiều local IP. Mỗi local IP tạo thêm không gian tuple, nhưng chỉ thêm địa chỉ nguồn khi route, bind policy, NAT và kiến trúc ứng dụng thực sự sử dụng được chúng.

## 4. Cạn ephemeral port và các triệu chứng

### 4.1. Khi nào có nguy cơ cạn port?

Nguy cơ tăng khi một tiến trình hoặc nhiều tiến trình:

- Mở TCP connection mới cho mỗi request nhỏ.
- Đóng connection ngay sau khi nhận response.
- Gửi lượng lớn request đến cùng một remote IP:port.
- Có nhiều worker cùng tạo connection mà không có pool hoặc giới hạn concurrency.
- Chạy sau một NAT/load balancer có port mapping hữu hạn dùng chung cho nhiều client.

Số TIME_WAIT cao là tín hiệu cần quan sát, nhưng chưa đủ để kết luận ephemeral port đã cạn. Cần đo tỷ lệ tạo/đóng connection, số port đang được dùng, lỗi `connect()` và phân bố remote endpoint.

### 4.2. Lỗi có thể gặp

Tùy hệ điều hành và cách gọi socket, ứng dụng có thể gặp:

- `EADDRNOTAVAIL`: không còn địa chỉ/port local khả dụng cho thao tác kết nối hoặc bind trong điều kiện hiện tại.
- `EADDRINUSE`: địa chỉ/port được yêu cầu đã được sử dụng hoặc không thể bind theo quy tắc reuse hiện hành.
- Timeout khi thiết lập connection do backlog, NAT, firewall hoặc mạng quá tải; timeout không tự chứng minh cạn port.
- Lỗi NAT/load balancer hết port mapping dù host client vẫn còn ephemeral port.

Thông điệp lỗi khác nhau giữa Linux, Windows, runtime và thư viện. Ghi lại mã lỗi gốc (`errno`, Winsock error) thay vì chỉ log một chuỗi “connection failed”.

### 4.3. Ví dụ churn

Một API client tạo một TCP connection cho mỗi request:

```text
Request 1: connect -> request/response -> close
Request 2: connect -> request/response -> close
Request 3: connect -> request/response -> close
...
```

Nếu tốc độ request cao, số tuple đang hoạt động và TIME_WAIT tích lũy có thể tăng. Một connection pool giữ một số connection mở và tái sử dụng chúng sẽ giảm số lần handshake/close, giảm áp lực ephemeral port và thường giảm latency.

### 4.4. Cạn port ở host khác với cạn port ở NAT

NAT/PAT thay đổi source port khi nhiều máy nội bộ dùng chung một địa chỉ public. NAT cần duy trì mapping cho các flow. Nếu mapping port hoặc tài nguyên translation cạn, nhiều máy phía trong có thể không mở thêm outbound connection dù từng host vẫn còn port local.

Load balancer, proxy egress hoặc service mesh sidecar cũng có thể tạo thêm một tầng connection và port allocation. Khi điều tra, xác định chính xác nơi phát sinh lỗi: process, host kernel, container namespace, node, NAT gateway, proxy hay load balancer.

## 5. Đo mức sử dụng port và TIME_WAIT trên Linux

### 5.1. Đếm TIME_WAIT

```bash
ss -tan state time-wait
```

Lệnh liệt kê TCP socket ở trạng thái TIME_WAIT. Đếm số dòng để theo dõi tổng quan:

```bash
ss -tan state time-wait | wc -l
```

Đây là snapshot. Lặp lại theo interval để xem số lượng tăng, giảm hay ổn định. Một giá trị lớn nhưng ổn định có thể là đặc điểm bình thường của workload; tốc độ tăng nhanh đi kèm lỗi connect đáng quan tâm hơn.

### 5.2. Xem phân bố trạng thái

```bash
ss -s
```

`ss -s` tóm tắt socket theo trạng thái. Kết hợp với:

```bash
ss -tan state established
ss -tan state close-wait
ss -tan state fin-wait-2
```

để phân biệt TIME_WAIT với connection đang hoạt động hoặc socket ứng dụng chưa đóng.

### 5.3. Kiểm tra dải ephemeral port

```bash
cat /proc/sys/net/ipv4/ip_local_port_range
sysctl net.ipv4.ip_local_reserved_ports
```

`ip_local_port_range` cho biết khoảng port mà Linux thường dùng khi tự cấp local port cho connection. `ip_local_reserved_ports` liệt kê các port được loại khỏi việc cấp tự động. Phạm vi hiệu dụng cần tính đến reserved ports, port đã bind và chính sách namespace/hệ thống.

Không giả định dải mặc định giống nhau trên mọi bản phân phối hoặc kernel. Đọc giá trị đang chạy trên chính host.

### 5.4. Đọc socket statistics

```bash
cat /proc/net/sockstat
nstat -az
```

Các nguồn này giúp xem số socket và counter TCP/IP. Tên counter phụ thuộc kernel. Có thể theo dõi TCP active opens, passive opens, attempt failures, resets và retransmission để hiểu connection churn cùng lỗi transport.

### 5.5. Tìm đích có nhiều TIME_WAIT

```bash
ss -tan state time-wait
```

Xem cột Local Address:Port và Peer Address:Port để xác định nhiều TIME_WAIT có tập trung vào cùng remote IP:port hay phân bố rộng. Nếu nhiều tuple tập trung vào một API endpoint, kiểm tra client connection pool, keep-alive và tốc độ request đến endpoint đó.

Không dùng một lệnh lọc duy nhất làm kết luận. Nếu có container hoặc network namespace, cần chạy công cụ trong đúng namespace đang tạo connection.

## 6. Đo trên Windows

### 6.1. Đếm TIME_WAIT

PowerShell:

```powershell
Get-NetTCPConnection -State TimeWait | Measure-Object
```

Xem một số tuple:

```powershell
Get-NetTCPConnection -State TimeWait |
  Select-Object -First 30 LocalAddress,LocalPort,RemoteAddress,RemotePort,State
```

Kết hợp `netstat -ano` để xem trạng thái và PID khi cần. Một số thông tin TIME_WAIT không còn gắn với PID ứng dụng vì socket handle đã đóng.

### 6.2. Kiểm tra dynamic port range

```powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
```

Các lệnh hiển thị dải dynamic port hiện hành theo họ địa chỉ. Đừng áp dụng một con số mặc định từ máy khác; kiểm tra cấu hình trên đúng host và phiên bản Windows.

### 6.3. Kiểm tra thống kê TCP

```powershell
netstat -s -p tcp
Get-NetTCPSetting
```

Các lệnh cung cấp thống kê TCP và một số TCP settings. Dùng Event Viewer, ETW hoặc công cụ giám sát phù hợp để bổ sung timeline khi lỗi chỉ xuất hiện trong burst.

## 7. Thiết kế giảm connection churn

### 7.1. Connection pooling

Connection pool giữ một tập TCP connection đã thiết lập và cho nhiều request tái sử dụng. Thay vì mở/đóng một connection cho mỗi request, client lấy connection rảnh từ pool, gửi request, đọc response rồi trả connection về pool.

Lợi ích:

- Giảm số lần three-way handshake và close handshake.
- Giảm tốc độ tạo TIME_WAIT tuple.
- Giảm chi phí CPU và latency thiết lập connection.
- Tận dụng keep-alive và congestion state ổn định hơn.

Pool cần giới hạn kích thước, thời gian idle, lifetime, thời gian chờ lấy connection và cách loại bỏ connection hỏng. Pool không giới hạn có thể tạo quá nhiều connection và chuyển vấn đề sang server hoặc NAT.

### 7.2. HTTP keep-alive và multiplexing

HTTP/1.1 keep-alive cho phép nhiều request/response dùng lại một TCP connection theo quy tắc giao thức. HTTP/2 multiplex nhiều stream logic trên một TCP connection; gRPC thường có thể tái sử dụng HTTP/2 channel/connection cho nhiều RPC.

Multiplexing giảm số TCP connection cần mở, nhưng cần quản lý giới hạn stream, flow control, head-of-line blocking ở TCP và tải trên một connection. Không nên mở vô hạn channel/client instance nếu mục tiêu là giảm churn.

### 7.3. Giới hạn concurrency và queue request

Nếu mỗi request tạo connection mới, tăng số worker có thể làm port churn tăng đột biến. Giới hạn số connection đồng thời và dùng queue/backpressure giúp tốc độ tạo connection không vượt năng lực hệ thống.

Thiết kế cần xác định:

- Số connection tối đa mỗi process và mỗi host.
- Số connection tối đa đến mỗi remote endpoint.
- Thời gian chờ lấy connection từ pool.
- Timeout connect, read và toàn request.
- Chính sách retry/backoff để tránh reconnect storm.
- Cách loại bỏ connection đã idle quá lâu hoặc bị peer đóng.

### 7.4. Đóng connection đúng lúc

Giữ connection mãi mãi cũng không đúng. Server, firewall hoặc NAT có thể đóng connection idle; connection có thể hỏng sau network change. Dùng keepalive hoặc health check theo chính sách phù hợp, kiểm tra lỗi I/O và loại connection hỏng khỏi pool.

Không retry mọi request ngay lập tức khi nhiều connection lỗi cùng lúc. Backoff có jitter và giới hạn retry giúp tránh tạo reconnect storm làm tăng thêm TIME_WAIT và tải handshake.

## 8. Khi nào mở rộng ephemeral port range?

### 8.1. Kiểm tra trước khi thay đổi

Mở rộng dải port có thể tăng số tuple khả dụng cho client outbound, nhưng cần kiểm tra:

- Dải hiện tại và port reserved.
- Port ứng dụng/service đã bind tĩnh.
- Firewall, NAT, proxy và load balancer có giới hạn riêng không.
- Nhiều process/container có chia sẻ cùng network namespace không.
- Connection churn có thể giảm bằng pool hoặc multiplexing không.
- Tốc độ connection mới có còn vượt giới hạn sau khi mở rộng không.

### 8.2. Linux: điều chỉnh có kiểm soát

Tham số:

```bash
sysctl net.ipv4.ip_local_port_range
sysctl net.ipv4.ip_local_reserved_ports
```

Nếu cần thay đổi, chọn khoảng không xung đột với reserved/static ports và theo quy trình cấu hình của hệ thống. Ví dụ lệnh đặt giá trị chỉ nên được chạy sau khi đã đánh giá port đang sử dụng và chính sách vận hành; không sao chép một dải tùy ý vào production.

Sau thay đổi, xác minh giá trị thực tế, theo dõi lỗi bind/connect, socket state, memory và NAT mapping. Mở rộng range tăng không gian port nhưng không loại bỏ giới hạn của một NAT gateway hoặc proxy phía sau.

### 8.3. Windows: dynamic port range

Windows cho phép cấu hình dynamic port range theo IPv4/IPv6 và giao thức bằng `netsh`. Trước khi đổi, lưu giá trị hiện tại và kiểm tra port tĩnh/ứng dụng. Sau thay đổi, xác minh bằng `netsh int ipv4 show dynamicport tcp` hoặc lệnh IPv6 tương ứng.

Không áp dụng lệnh thay đổi chỉ dựa trên hướng dẫn cho một phiên bản Windows khác. Tham khảo tài liệu Microsoft của đúng phiên bản và kiểm thử trước khi triển khai rộng.

### 8.4. Thêm local IP hoặc phân phối đích

Nhiều local IP có thể mở rộng tuple space nếu client bind và route đúng cách. Phân phối request đến nhiều remote IP/port cũng tạo tuple khác nhau. Tuy nhiên, đây là thay đổi kiến trúc mạng: cần xem routing, source address selection, TLS, allowlist, observability và khả năng cân bằng tải.

Không thêm IP chỉ để che connection churn nếu ứng dụng vẫn tạo connection mới cho mọi request. Giảm churn thường đem lại hiệu quả tốt hơn và ít phụ thuộc hạ tầng hơn.

## 9. Những sysctl và socket option thường bị hiểu nhầm

### 9.1. `tcp_fin_timeout` không phải TIME_WAIT timer

Trên Linux, `net.ipv4.tcp_fin_timeout` liên quan đến thời gian giữ một số socket orphan ở `FIN_WAIT_2`. Nó không điều khiển thời gian TIME_WAIT. Thay đổi tham số này để “xóa TIME_WAIT nhanh hơn” là không đúng mục tiêu và có thể ảnh hưởng connection half-close.

### 9.2. `tcp_tw_reuse` phụ thuộc kernel và điều kiện an toàn

Linux có tham số `net.ipv4.tcp_tw_reuse` liên quan việc tái sử dụng một số TIME_WAIT socket trong điều kiện giao thức cho phép. Hành vi, giá trị hợp lệ và mặc định đã thay đổi giữa các phiên bản kernel; một số phiên bản có chế độ áp dụng riêng cho loopback.

Không bật tham số này như giải pháp mặc định cho mọi ứng dụng. Trước khi cân nhắc, đọc tài liệu kernel đang chạy, xác định đây là outbound connection hay listener, kiểm tra timestamp/PAWS và đánh giá tương thích với NAT/peer. Ưu tiên sửa connection churn và đo lại trước khi thay đổi kernel policy.

### 9.3. Tránh `tcp_tw_recycle`

`tcp_tw_recycle` từng tồn tại trong các kernel Linux cũ nhưng đã bị loại bỏ khỏi kernel chính thống do gây lỗi với client đứng sau NAT khi timestamp TCP không tăng theo một thứ tự tương thích. Không dùng hướng dẫn cũ khuyến nghị bật tham số này.

### 9.4. `tcp_max_tw_buckets` không phải cách mở rộng port

Linux có giới hạn số TIME_WAIT socket được giữ. Nếu vượt giới hạn, kernel có thể loại bỏ TIME_WAIT state và ghi cảnh báo. Tăng hoặc giảm giới hạn này không làm tăng số ephemeral port có thể dùng cho cùng một tuple; nó điều chỉnh mức tài nguyên TIME_WAIT được giữ. Thay đổi cần dựa trên memory, traffic và tài liệu kernel.

### 9.5. SO_REUSEADDR và SO_REUSEPORT

Hai option này thường bị nhầm với cơ chế “tái sử dụng ephemeral port”:

- `SO_REUSEADDR` có semantics khác nhau giữa hệ điều hành và tình huống bind. Nó thường được dùng cho hành vi bind/listener, restart server hoặc các quy tắc địa chỉ đã sử dụng; không phải cách portable để bỏ qua tính duy nhất của TCP 4-tuple cho outbound connection.
- `SO_REUSEPORT` thường cho phép nhiều socket bind cùng địa chỉ/port theo quy tắc hệ điều hành, ví dụ phân phối kết nối đến nhiều listener. Nó không tạo thêm source port cho cùng một tuple outbound.

Đọc tài liệu socket API của hệ điều hành mục tiêu và kiểm tra chính xác socket đang bind local port hay kết nối outbound bằng port tự cấp.

### 9.6. Không dùng RST để né TIME_WAIT

Đóng socket kiểu abortive bằng linger/RST có thể bỏ qua quá trình đóng TCP graceful và làm peer mất dữ liệu chưa được xác nhận. Nó thay đổi semantics ứng dụng và không phải cách an toàn để giải quyết port exhaustion. Hãy sửa connection lifecycle thay vì cố tránh trạng thái TCP hợp lệ.

## 10. NAT, proxy và container tạo thêm giới hạn

### 10.1. NAT port mapping

Một host có thể còn local ephemeral port nhưng NAT gateway đã cạn mapping port public. Nhiều client dùng chung một public IP cạnh tranh không gian port cho cùng remote endpoint. Theo dõi NAT translation table, allocation failure và per-destination mapping nếu thiết bị cung cấp.

### 10.2. Proxy egress và service mesh

Nếu ứng dụng kết nối qua HTTP proxy, egress gateway hoặc sidecar, số connection được tạo ở mỗi hop có thể khác nhau. Ứng dụng có thể dùng một connection đến proxy, trong khi proxy mở nhiều connection đến backend; hoặc ngược lại.

Đếm TIME_WAIT ở host ứng dụng chưa chắc cho biết điểm cạn port. Cần đo ở từng hop, xem connection pool của proxy, upstream keep-alive, NAT và số remote endpoint.

### 10.3. Container và network namespace

Container có thể chia sẻ network namespace với host hoặc có namespace riêng. Ephemeral port range và socket table cần được kiểm tra trong namespace tạo connection. Nếu nhiều container đi qua cùng node SNAT, port mapping có thể trở thành giới hạn dùng chung ở node/NAT.

Khi điều tra, ghi rõ process, container, namespace, node và egress gateway. Không chỉ nhìn socket table của host rồi kết luận mọi container đều có cùng port space.

## 11. Quy trình chẩn đoán thực tế

Khi ứng dụng báo không thể mở TCP connection mới:

1. Ghi mã lỗi gốc từ `connect()`/bind và thời điểm xảy ra.
2. Xác định client local IP, remote IP:port, network namespace và đường egress.
3. Đếm `TIME_WAIT`, `ESTABLISHED`, `CLOSE_WAIT`, `FIN_WAIT_2` và xem phân bố remote endpoint.
4. Kiểm tra ephemeral/dynamic port range và reserved ports.
5. Theo dõi active opens, attempt failures, resets và retransmission theo delta.
6. Đo tốc độ tạo/đóng connection, số connection đồng thời và tỷ lệ reuse từ pool.
7. Kiểm tra NAT/proxy/load balancer port allocation nếu có nhiều lớp egress.
8. Capture SYN, SYN-ACK, FIN, ACK và RST để xác định handshake/close diễn ra ở đâu.
9. Thử tái hiện bằng workload có kiểm soát, cùng destination và connection rate.
10. Giảm churn bằng pool/keep-alive hoặc giới hạn concurrency trước khi thay đổi port range.
11. Nếu vẫn cần, mở rộng port range hoặc thêm nguồn địa chỉ theo thiết kế và kiểm thử tương thích.
12. So sánh lỗi connect, latency, TIME_WAIT count, NAT allocation và CPU trước/sau.

### 11.1. Bảng định hướng nguyên nhân

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| TIME_WAIT tăng nhanh, tập trung cùng remote IP:port, `connect()` lỗi | Client connection churn và ephemeral port pressure. |
| TIME_WAIT cao nhưng connect ổn định | Workload tạo nhiều kết nối ngắn; chưa chắc cạn port. |
| CLOSE_WAIT tăng và không giảm | Ứng dụng chưa đóng socket sau khi peer gửi FIN. |
| FIN_WAIT_2 kéo dài | Peer không đóng chiều còn lại hoặc half-close bị giữ lâu. |
| Host còn port nhưng NAT báo allocation failure | Cạn port mapping hoặc resource ở NAT/PAT. |
| Một proxy có TIME_WAIT lớn, app host không có | Connection churn nằm ở proxy/upstream hop. |
| Lỗi chỉ xảy ra trong burst | Rate tạo connection vượt khả năng cấp port/accept/translation tức thời. |
| Tăng `ulimit -n` không thay đổi lỗi | Vấn đề có thể là tuple/ephemeral port, không phải file descriptor. |

## 12. Thiết kế giới hạn connection

### 12.1. Tính ngân sách connection theo đích

Khi thiết kế client, cần xem số connection đồng thời và tốc độ tạo connection đến cùng remote endpoint. Ngân sách thực tế phụ thuộc:

- Số local IP được phép dùng.
- Số port khả dụng sau khi loại reserved/static ports.
- Số remote IP/port mà traffic phân phối đến.
- Thời gian giữ tuple trong trạng thái hoạt động và TIME_WAIT.
- Chính sách reuse của hệ điều hành.
- Giới hạn NAT/proxy ở mỗi hop.

Không thể chỉ lấy tổng số port trong dải rồi coi đó là số request/giây an toàn. Cần mô hình hóa connection lifetime, connection rate, remote tuple distribution và timer thực tế.

### 12.2. Giới hạn pool theo host và endpoint

Một service có thể được nhiều process gọi đồng thời. Nếu mỗi process tạo pool lớn, tổng connection đến backend có thể vượt giới hạn. Đặt giới hạn ở cấp process, host hoặc workload và tính tổng số instance khi scale ngang.

Pool nên có giới hạn theo endpoint để một backend không bị quá tải. Với nhiều backend, cân bằng connection có thể giúp phân phối tuple nhưng không thay thế kiểm soát tổng concurrency.

### 12.3. Backoff và jitter khi reconnect

Khi server hoặc mạng lỗi, mọi client reconnect cùng lúc có thể tạo connection storm. Dùng exponential backoff có jitter, giới hạn retry và circuit breaker để phân tán lần thử lại.

Retry chỉ an toàn khi biết request có thể được thực thi lặp hay chưa. Với thao tác không idempotent, dùng request ID hoặc idempotency key để tránh thực hiện nghiệp vụ hai lần.

### 12.4. Theo dõi SLO

Nên có metric cho:

- Connection creation rate và close rate.
- Connection pool active/idle/waiting và timeout khi lấy connection.
- `connect()` latency, error code và retry count.
- TIME_WAIT count theo local/remote endpoint.
- Ephemeral port usage hoặc dấu hiệu port allocation failure.
- NAT/proxy allocation failure và upstream connection count.
- Request latency p50/p95/p99 và tỷ lệ lỗi.

Một dashboard chỉ có tổng TIME_WAIT không đủ để vận hành. Ghép trạng thái socket với connection rate và lỗi connect để xác định tác động thực tế.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| TIME_WAIT là connection bị leak | TIME_WAIT thường là trạng thái kernel giữ sau khi đóng graceful; leak ứng dụng thường biểu hiện ở socket còn mở như CLOSE_WAIT. |
| TIME_WAIT luôn là lỗi cần xóa | Đây là cơ chế TCP bảo vệ tính đúng đắn; số lượng cao cần được đặt trong bối cảnh workload. |
| `tcp_fin_timeout` rút ngắn TIME_WAIT | Nó liên quan FIN_WAIT_2 orphan trên Linux, không phải TIME_WAIT timer. |
| Tăng `ulimit -n` giải quyết cạn ephemeral port | File descriptor và port tuple là hai giới hạn khác nhau. |
| `SO_REUSEADDR` cho phép mọi client dùng lại cùng source port | Semantics phụ thuộc OS; không bỏ qua tính duy nhất của tuple TCP. |
| `SO_REUSEPORT` tạo thêm ephemeral port | Nó chủ yếu hỗ trợ bind nhiều socket/listener theo quy tắc hệ điều hành. |
| Tăng `tcp_max_tw_buckets` làm rộng port range | Nó điều chỉnh giới hạn số TIME_WAIT state được giữ, không mở rộng dải port. |
| Tắt TIME_WAIT là giải pháp tối ưu | Có thể làm mất bảo vệ trước segment cũ và ACK cuối; không phải thiết kế TCP an toàn. |
| TIME_WAIT cao luôn nằm ở server | Active closer thường đi vào TIME_WAIT; phía nào chủ động đóng phụ thuộc ứng dụng và luồng giao thức. |
| Host hết port thì chắc chắn NAT cũng hết port | Host ephemeral range và NAT public mapping là hai không gian tài nguyên riêng. |

## 14. Tự kiểm tra

**Tình huống 1:** Client gửi FIN đầu tiên, nhận FIN từ server rồi gửi ACK cuối. Trạng thái nào client thường đi vào và vì sao?

**Gợi ý:** Client thường đi vào TIME_WAIT để có thể gửi lại ACK nếu FIN bị retransmit và để segment cũ hết thời gian tồn tại.

**Tình huống 2:** Một server có nhiều socket CLOSE_WAIT tăng liên tục. Có nên giảm TIME_WAIT timer không?

**Gợi ý:** Không. CLOSE_WAIT cho biết peer đã đóng nhưng ứng dụng local chưa đóng socket. Kiểm tra code cleanup và vòng đời socket.

**Tình huống 3:** Client mở connection mới cho từng request đến cùng `203.0.113.40:443`; TIME_WAIT tăng nhanh và `connect()` trả `EADDRNOTAVAIL`. Điều gì cần kiểm tra?

**Gợi ý:** Kiểm tra ephemeral range, tuple tập trung vào cùng remote endpoint, connection churn và NAT/proxy. Ưu tiên keep-alive/connection pool và giới hạn concurrency.

**Tình huống 4:** `tcp_fin_timeout` được giảm nhưng số TIME_WAIT không đổi. Vì sao?

**Gợi ý:** Tham số này liên quan một số socket FIN_WAIT_2 orphan, không điều khiển thời gian TIME_WAIT.

**Tình huống 5:** Ứng dụng host còn nhiều ephemeral port nhưng outbound connection vẫn lỗi khi đi qua NAT gateway. Nguyên nhân có thể là gì?

**Gợi ý:** NAT có thể cạn public port mapping hoặc tài nguyên translation dùng chung. Cần kiểm tra counter và bảng mapping trên NAT.

**Tình huống 6:** Tăng pool từ 20 lên 2.000 connection làm TIME_WAIT giảm nhưng backend quá tải. Bài học thiết kế là gì?

**Gợi ý:** Pool cần giới hạn theo năng lực backend và tổng số instance. Giảm churn không có nghĩa mở connection vô hạn; cần backpressure và connection budget.

## Kết luận

TIME_WAIT là trạng thái TCP hợp lệ giúp xử lý retransmission của ACK cuối và ngăn segment cũ ảnh hưởng connection mới. Nó trở thành vấn đề khi connection churn cao làm nhiều tuple bị giữ, đặc biệt client mở liên tục connection đến cùng remote endpoint và dần cạn ephemeral source port. Hãy phân biệt TIME_WAIT với CLOSE_WAIT/FIN_WAIT_2, xác định host hay NAT/proxy đang cạn tài nguyên, rồi đo connection rate, port range, socket states và lỗi connect. Connection pool, keep-alive, multiplexing, giới hạn concurrency và backoff thường xử lý nguyên nhân gốc tốt hơn việc cố xóa TIME_WAIT. Chỉ thay đổi port range hoặc kernel reuse policy sau khi kiểm tra tài liệu đúng phiên bản, đánh giá tuple và xác minh bằng phép đo trước/sau.
