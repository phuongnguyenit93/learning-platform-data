# Dùng ss, netstat và công cụ hệ điều hành để xem socket

Trong xử lý sự cố mạng, câu hỏi “cổng 443 có mở không?” chưa đủ để chẩn đoán. Cần biết **tiến trình nào đang lắng nghe trên IP/cổng nào**, kết nối TCP đang ở trạng thái gì, máy có thực sự cố gắng kết nối đến đích hay không, và thông tin đó được quan sát **trong network namespace nào, tại thời điểm nào**. Bộ công cụ `ss`, `netstat`, `lsof` và lệnh tích hợp hệ điều hành giúp trả lời những câu hỏi này ngay trên máy nguồn hoặc máy đích.

Bài học thuộc chương **Bộ công cụ** trong `NETWORK_TROUBLESHOOTING`. Mục tiêu là dùng quan sát socket để khoanh vùng lỗi DNS, IP, routing, TCP, TLS và HTTP theo bằng chứng; không sửa cấu hình theo phỏng đoán. Sau bài này, người học có thể:

- Đọc địa chỉ nguồn/đích, cổng, giao thức, trạng thái và PID/process từ danh sách socket.
- Phân biệt cổng có tiến trình lắng nghe với một kết nối thực sự truy cập được từ máy khác.
- Dùng `ss` trên Linux, `netstat`/`lsof` khi cần, PowerShell trên Windows và công cụ tương đương trên macOS.
- Nhận diện các trạng thái TCP giúp định vị điểm nghẽn: `LISTEN`, `SYN-SENT`, `SYN-RECV`, `ESTAB`, `CLOSE-WAIT`, `TIME-WAIT`.
- Kết hợp trạng thái socket với route, thử kết nối, packet capture và log để kiểm chứng giả thuyết.

> Các lệnh và kết quả minh họa được viết cho môi trường kiểm tra có quyền phù hợp. Địa chỉ `203.0.113.10` và `198.51.100.25` là địa chỉ dành cho tài liệu; `10.20.0.15` là địa chỉ mạng riêng giả định. Thay bằng địa chỉ thuộc hệ thống được phép chẩn đoán.

## 1. Socket cho biết điều gì?

**Socket** là điểm cuối giao tiếp mạng mà hệ điều hành quản lý. Với TCP, một kết nối được nhận dạng theo bộ năm thường gọi là *5-tuple*: giao thức, IP nguồn, cổng nguồn, IP đích, cổng đích. Khi xem từ một host, công cụ thường hiển thị:

| Trường | Ý nghĩa | Cần lưu ý |
|---|---|---|
| `Netid` / protocol | TCP, UDP, UNIX socket… | UDP không có TCP three-way handshake và không dùng cùng tập trạng thái TCP. |
| `State` | Trạng thái của socket/kết nối tại thời điểm quan sát | `LISTEN` khác `ESTAB`; `TIME-WAIT` không đồng nghĩa có kết nối ứng dụng đang dùng. |
| `Local Address:Port` | IP và cổng tại **máy đang chạy lệnh** | Với server, thường là cổng dịch vụ; với client, thường là cổng nguồn tạm thời (*ephemeral*). |
| `Peer Address:Port` / `Foreign Address` | Đầu bên kia của kết nối | Địa chỉ có thể là proxy, load balancer hoặc NAT, không nhất thiết là ứng dụng cuối cùng. |
| `PID/Program` / `OwningProcess` | Tiến trình sở hữu hoặc liên quan đến socket | Có thể bị ẩn vì thiếu quyền, PID namespace hoặc socket đã đóng; PID có thể được tái sử dụng. |
| `Recv-Q`, `Send-Q` | Hàng đợi nhận/gửi theo loại socket, trạng thái và kernel | Không tự suy ra độ trễ đường truyền hoặc rớt gói chỉ từ một giá trị hàng đợi. |

Ví dụ minh họa trên Linux:

```text
State   Recv-Q Send-Q Local Address:Port     Peer Address:Port Process
LISTEN  0      4096   0.0.0.0:8080           0.0.0.0:*         users:(("api",pid=742,fd=8))
ESTAB   0      0      10.20.0.15:8080        10.20.0.25:51748 users:(("api",pid=742,fd=12))
ESTAB   0      0      10.20.0.15:48316       10.20.0.30:5432  users:(("api",pid=742,fd=23))
```

Từ các dòng này có thể nói:

- Tiến trình `api` có socket TCP **lắng nghe trên mọi địa chỉ IPv4 của namespace đang quan sát** tại port 8080.
- Có một kết nối đã thiết lập từ `10.20.0.25:51748` tới `10.20.0.15:8080`.
- Tiến trình `api` còn có một kết nối đi ra từ cổng tạm thời `48316` đến `10.20.0.30:5432`, có thể là cơ sở dữ liệu nếu kiến trúc xác nhận như vậy.

**Chưa thể nói:** client ở Internet chắc chắn truy cập được port 8080; API trả HTTP 200; database truy vấn tốt; TLS được xác minh; mọi yêu cầu đều thành công. Socket chỉ là một lớp bằng chứng, phải kiểm tra các chặng tiếp theo.

### 1.1. Phân biệt socket lắng nghe và socket kết nối

Server thường tạo socket ở trạng thái `LISTEN` để nhận kết nối mới. Khi client kết nối thành công, kernel tạo một socket TCP của kết nối đó ở trạng thái `ESTAB`; socket `LISTEN` vẫn tồn tại để nhận kết nối khác.

Ví dụ trên cùng máy chủ:

```text
LISTEN  0.0.0.0:8080            0.0.0.0:*            # socket lắng nghe
ESTAB   10.20.0.15:8080         10.20.0.25:51748    # kết nối được chấp nhận
```

Ở máy client, cùng một kết nối được nhìn theo hướng ngược lại:

```text
ESTAB   10.20.0.25:51748        10.20.0.15:8080
```

Vì vậy **lọc `sport = :8080`** trên server và **lọc `dport = :8080`** trên client có ý nghĩa khác nhau. Việc hiểu chiều của địa chỉ/cổng giúp tránh kết luận nhầm “server không có kết nối” khi chỉ đang xem sai phía.

### 1.2. Ý nghĩa địa chỉ bind

| Địa chỉ lắng nghe | Ý nghĩa thường gặp | Điều cần kiểm tra thêm |
|---|---|---|
| `127.0.0.1:8080` | Chỉ nhận qua loopback IPv4 trong namespace | Truy cập từ host/gateway khác tới IP NIC sẽ không tới listener này. |
| `10.20.0.15:8080` | Bind trên địa chỉ IPv4 cụ thể | IP/interface còn tồn tại không, route/ACL/firewall có cho phép truy cập không. |
| `0.0.0.0:8080` | Wildcard trên các IPv4 interface phù hợp trong namespace | Không tự chứng minh cổng được mở qua firewall, NAT, cloud security group hay ingress. |
| `[::1]:8080` | Loopback IPv6 | Truy cập IPv4 cần socket/bind khác. |
| `[::]:8080` | Wildcard IPv6 | Có nhận cả IPv4-mapped address hay không phụ thuộc `IPV6_V6ONLY`, cài đặt và OS; phải thử cả hai họ địa chỉ. |

Một socket wildcard nằm trong container hoặc network namespace riêng **không tương đương** một listener trên toàn bộ IP của host.

## 2. Linux: dùng ss làm công cụ chính

`ss` (*socket statistics*) thường nằm trong gói `iproute2` và truy vấn thông tin socket từ kernel. So với `netstat` từ gói `net-tools` cũ, `ss` thường là lựa chọn phù hợp hơn trên Linux hiện đại. Tùy bản phân phối, một vài tùy chọn mở rộng có thể khác; xác minh bằng `ss --help` và phiên bản công cụ đang có.

### 2.1. Các tùy chọn cần nhớ

| Tùy chọn | Công dụng | Ví dụ |
|---|---|---|
| `-t` | Xem TCP | `ss -t` |
| `-u` | Xem UDP | `ss -u` |
| `-l` | Chỉ socket đang lắng nghe / nhận dữ liệu theo hỗ trợ của loại socket | `ss -lnt`, `ss -lun` |
| `-a` | Tất cả socket, kể cả listening và non-listening | `ss -ant` |
| `-n` | Hiện IP và cổng dạng số, tránh tra tên/service gây chậm hoặc nhầm | `ss -nt` |
| `-p` | Hiện tiến trình liên quan nếu đủ quyền và cùng phạm vi quan sát | `sudo ss -lntp` |
| `-4`, `-6` | Chỉ IPv4 hoặc IPv6 | `ss -4 -lnt`, `ss -6 -lnt` |
| `-s` | Tổng quan thống kê socket | `ss -s` |
| `-o` | Thông tin timer TCP nếu có | `ss -nto` |
| `-i` | Thông tin nội bộ TCP như RTT, retransmission, congestion tùy kernel | `ss -tin` |
| `-m` | Thông tin socket memory | `ss -tnm` |
| `-H` | Bỏ dòng header để thuận tiện xử lý script | `ss -Hnt` |

Để ưu tiên kết quả ổn định, dùng `-n` khi chẩn đoán. Phân giải tên trong công cụ hiển thị có thể che mất IP thực, tăng độ trễ quan sát, hoặc làm người đọc tưởng hai kết nối khác nhau là một tên chung.

### 2.2. Xem server có mở cổng lắng nghe hay không

```bash
# Liệt kê listener TCP kèm process
sudo ss -lntp

# Chỉ listener tại local port 8080
sudo ss -lntp '( sport = :8080 )'

# Phân biệt hai họ địa chỉ
sudo ss -4 -lntp '( sport = :8080 )'
sudo ss -6 -lntp '( sport = :8080 )'
```

Ví dụ đầu ra giả định:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      128    127.0.0.1:8080      0.0.0.0:*    users:(("api",pid=742,fd=7))
```

**Diễn giải đúng:** ứng dụng đang nghe trên `127.0.0.1:8080`. Nếu gateway gọi `10.20.0.15:8080`, listener loopback này không nhận được kết nối gửi tới IP NIC. Bước tiếp theo là xác nhận địa chỉ gateway gọi thực tế, kiểm tra thử từ gateway và đối chiếu cấu hình bind; chưa nên sửa bind khi chưa xác định được yêu cầu bảo mật của dịch vụ.

Cần lưu ý `Recv-Q` và `Send-Q` ở dòng `LISTEN` trên Linux có ý nghĩa khác dòng `ESTAB`: với TCP listener, chúng thường thể hiện hàng đợi kết nối đã hoàn tất chờ chấp nhận và giới hạn backlog tương ứng; với socket đã kết nối, chúng liên quan dữ liệu nhận/chưa đọc và dữ liệu gửi/chưa được ACK. Cách biểu diễn phụ thuộc kernel. **Không diễn giải `Send-Q=4096` của listener là “4096 byte chưa gửi”.**

### 2.3. Xem TCP connections đang tồn tại

```bash
# Tất cả TCP socket (kể cả LISTEN), không phân giải tên
ss -ant

# Các kết nối TCP hiện còn tồn tại, kèm process nếu được phép
sudo ss -tnp

# Kết nối tới remote port 443 (phía client)
sudo ss -tnp '( dport = :443 )'

# Kết nối có local port 8080 (phía server)
sudo ss -tnp '( sport = :8080 )'

# Lọc theo TCP state cụ thể
ss -nt state established
ss -nt state syn-sent
ss -nt state close-wait
ss -nt state time-wait
```

Lệnh `ss -tnp` không bật `-a` hay `-l`, nên mặc định không dùng nó để kết luận “không có listener”. Để xem listener phải có `-l`; để liệt kê cả trạng thái khác dùng `-a`.

Một kết nối HTTPS đi ra thường có:

```text
ESTAB 0 0 10.20.0.25:51638 203.0.113.10:443 users:(("curl",pid=2113,fd=5))
```

Ở đây `51638` là cổng tạm thời của client; `443` là cổng đích. Quan sát `ESTAB` xác nhận **handshake TCP hoàn tất cho socket đang hiển thị**, không bảo đảm chứng chỉ TLS hợp lệ hoặc server đã trả HTTP response.

### 2.4. Ghép địa chỉ, cổng, state và process

Khi có nhiều ứng dụng cùng kết nối tới một IP, nên lọc theo địa chỉ/cổng để tránh nhầm tiến trình:

```bash
# Các kết nối TCP tới địa chỉ máy chủ cụ thể
sudo ss -ntp '( dst 203.0.113.10 )'

# Các kết nối TCP có remote port 5432
sudo ss -ntp '( dport = :5432 )'

# Hàng đợi/kết nối TCP tại port nội bộ
sudo ss -ant '( sport = :8080 )'

# Thống kê tổng quan (không gắn từng bản ghi với ứng dụng)
ss -s
```

Khi lọc theo địa chỉ, quan sát **IP thật của phiên kết nối**. Nếu ứng dụng gọi proxy, `ss` trên client chỉ hiển thị kết nối client → proxy. Để xem proxy → origin, phải đo thêm tại proxy hoặc nhờ nhóm quản trị cung cấp log. Không tìm thấy `api.example.net:443` trong socket table không có nghĩa ứng dụng không gửi yêu cầu: có thể tên đã được đổi thành IP khác, kết nối đã đóng, được tái sử dụng, hoặc app đang nói chuyện với proxy.

### 2.5. TCP state giúp đặt giả thuyết gì?

| Trạng thái TCP | Cơ chế | Hướng điều tra hợp lý | Điều **không** được kết luận chỉ từ trạng thái |
|---|---|---|---|
| `LISTEN` | Socket sẵn sàng nhận kết nối tới local IP/port phù hợp | Bind address, backlog, tiến trình, network namespace | Máy khác chắc chắn kết nối được |
| `SYN-SENT` | Phía chủ động đã gửi SYN, chưa hoàn tất handshake | IP/route, ACL, NAT, mất gói, listener đầu xa, đường về | Chắc chắn bị firewall chặn |
| `SYN-RECV` | Phía nhận đã nhận SYN, đang ở giai đoạn hoàn tất handshake | Tình trạng SYN backlog, phản hồi SYN-ACK/ACK, tải và network path | Chắc chắn đang bị tấn công |
| `ESTAB` | TCP handshake đã hoàn tất và kết nối còn tồn tại | TLS, ứng dụng, I/O, queue và dữ liệu đang truyền | HTTPS đã xác thực hoặc request thành công |
| `CLOSE-WAIT` | Kernel nhận FIN từ peer; phía ứng dụng local chưa đóng socket | Ứng dụng có đóng file descriptor/connection đúng không, có xử lý treo không | Tự động chứng minh memory leak |
| `FIN-WAIT-1` / `FIN-WAIT-2` | Phía local đang đóng kết nối, chờ bước xác nhận/kết thúc từ peer | Hành vi đóng kết nối, timeout, peer, network | Có lỗi nếu chỉ xuất hiện ngắn hạn |
| `LAST-ACK` | Phía local đã gửi FIN cuối và chờ ACK | Peer có phản hồi không, socket có tồn đọng lâu không | Một trạng thái là đủ biết nguyên nhân |
| `TIME-WAIT` | Phía chủ động đóng thường giữ trạng thái tạm thời để xử lý gói trễ | Tần suất mở/đóng kết nối, connection reuse, áp lực cổng tạm thời | Cứ nhiều `TIME-WAIT` là cần chỉnh kernel |

`SYN-SENT` xuất hiện thoáng qua trong lần kết nối bình thường; `TIME-WAIT` nhiều trên máy có lưu lượng lớn cũng có thể là hoạt động dự kiến. Khi nghi vấn, **lấy nhiều snapshot theo thời gian** và so với baseline, yêu cầu mới, latency, lỗi ở client và log OS. Việc tăng số lượng một trạng thái không chứng minh ngay nguyên nhân.

### 2.6. Xem timer, retransmission, RTT và socket memory

```bash
# Bổ sung TCP internal metrics cho kết nối đang hoạt động
ss -tin state established

# Xem TCP timer để hỗ trợ đánh giá retry/retransmission
ss -nto state established

# Thống kê bộ nhớ socket khi nghi áp lực tài nguyên
ss -tnm state established
```

Tùy kernel và thời điểm, đầu ra `ss -i` có thể hiển thị `rtt`, `rto`, `cwnd`, `bytes_sent`, `retrans` hoặc metric tương tự. Đây là **tình trạng TCP do kernel nguồn quan sát**; không phải phép đo độ trễ HTTP hay bằng chứng xác định router gây loss. Một kết nối có retransmission vẫn có thể do lỗi ở phía đích, hàng đợi, congestion hoặc đường truyền. Tránh kết luận từ một snapshot; so sánh nhiều mốc và cùng kết nối.

Ví dụ câu hỏi:

- `rtt` tăng trong nhiều phiên cùng đích, so với baseline có thay đổi gì?
- `retrans` tăng theo thời gian hay chỉ là lịch sử của một phiên?
- `Recv-Q` cao trên socket `ESTAB` do ứng dụng không đọc kịp hay do luồng xử lý có chủ đích?
- `Send-Q` có tồn đọng kéo dài cùng với thời gian chờ ở tầng ứng dụng không?

Nếu cần chứng minh gói bị mất trên đoạn nào, phải đối chiếu capture/log ở những điểm phù hợp, không chỉ dùng một metric của socket.

## 3. UDP và UNIX sockets: không áp giả định TCP

### 3.1. UDP socket

UDP không có handshake tương đương TCP và thường hiển thị `UNCONN` khi socket đang bound. Một socket UDP có thể gửi/nhận datagram dù không hiển thị `ESTAB`. `ss -ulpn` hữu ích để kiểm tra socket UDP phía dịch vụ đang bound vào đâu:

```bash
# UDP socket thuộc các ứng dụng đang sử dụng cổng
sudo ss -uanp

# UDP socket ở local port 53 (chẳng hạn DNS service)
sudo ss -ulpn '( sport = :53 )'
```

Ví dụ giả định:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
UNCONN 0      0      127.0.0.53:53       0.0.0.0:*    users:(("resolver",pid=521,fd=13))
```

Điều này chỉ xác nhận có socket UDP bind vào `127.0.0.53:53` trong namespace đang quan sát. Nó **không chứng minh** DNS resolver trả lời đúng, gói UDP từ máy khác tới được, hay truy vấn tới upstream thành công. Phải gửi truy vấn DNS thực tế, ví dụ `dig @127.0.0.53 example.net A` từ đúng nơi và so kết quả với log/capture khi có vấn đề. UDP với `connect()` cũng không tạo TCP handshake; trạng thái hiển thị tùy API/kernel.

### 3.2. UNIX domain sockets

Một dịch vụ có thể giao tiếp qua file socket nội bộ thay vì TCP:

```bash
# UNIX domain sockets
ss -xap
```

Ví dụ web server có thể chuyển tiếp tới UNIX socket của ứng dụng tại `/run/app.sock`. Khi đó, chỉ tìm TCP port 8080 sẽ không phát hiện được điểm tiếp nhận của ứng dụng. Hãy xác định cấu hình gateway thực sự dùng TCP/IP hay UNIX socket, kiểm tra quyền truy cập file socket và log ứng dụng. Socket path tồn tại không đồng nghĩa tiến trình đang hoạt động tốt.

## 4. netstat, lsof và nguồn dữ liệu hệ điều hành trên Linux

### 4.1. netstat — công cụ có thể gặp trên hệ thống cũ

Một số máy vẫn có `netstat` thuộc `net-tools`:

```bash
# TCP và UDP sockets đang lắng nghe, PID/program nếu đủ quyền
sudo netstat -tulpn

# Các kết nối TCP và trạng thái (tất cả, dạng số)
netstat -ant

# Chỉ TCP port local 8080 theo kết quả số
sudo netstat -lntp
```

Lưu ý lệnh cuối liệt kê **tất cả** listener TCP; lọc theo port bằng cách đọc cột local address hoặc dùng bộ lọc phù hợp. Không so sánh máy móc các tùy chọn `netstat` giữa Linux, Windows và macOS: tên lệnh giống nhau nhưng cú pháp và cột khác nhau. Khi Linux không cài `net-tools`, không cần cài thêm chỉ để xem socket nếu `ss` đã có.

### 4.2. lsof — quy chiếu socket về file descriptor và process

`lsof` có thể trả lời “PID nào đang giữ cổng?” và có ích khi cần tìm file descriptor:

```bash
# Process lắng nghe TCP 8080
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN

# Các kết nối mạng thuộc PID cụ thể (ví dụ 742)
sudo lsof -nP -p 742 -i

# Các socket TCP nói chung
sudo lsof -nP -iTCP
```

`-nP` ngăn tra cứu DNS và tên dịch vụ, giúp thấy IP/port số. Nếu máy không có `lsof`, dùng `ss -p` hoặc API OS tương ứng. Một PID gắn với socket không nhất thiết là “thủ phạm”: nó cho biết tiến trình liên quan tại thời điểm đo, còn nguyên nhân có thể nằm phía bên kia đường truyền.

### 4.3. /proc, log OS và giới hạn quan sát

Trên Linux, `/proc/net/tcp`, `/proc/net/tcp6` và `/proc/net/udp` cung cấp dữ liệu kernel ở dạng khó đọc hơn (ví dụ IP/port mã hóa hex). Đây là nguồn kỹ thuật nâng cao, hữu ích khi không có công cụ tiện lợi nhưng cần giải mã đúng định dạng, inode và namespace; trong đa số sự cố hãy dùng `ss` trước.

Nếu nghi tiến trình mới khởi động lại hoặc không bind được cổng, xem log service có quyền:

```bash
# Đổi my-api thành tên service thật
systemctl status my-api --no-pager

# Khoanh cửa sổ thời gian xảy ra lỗi
journalctl -u my-api --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager
```

Các timestamp ở đây chỉ minh họa. Xác minh múi giờ máy ghi log và đồng bộ đồng hồ giữa client/server trước khi đối chiếu dòng sự kiện.

## 5. Windows: netstat, PowerShell và PID

### 5.1. Kiểm tra TCP, UDP trên Windows

Từ Command Prompt hoặc PowerShell:

```powershell
# Tất cả TCP connections và UDP endpoints dạng số, kèm PID
netstat -ano

# Chỉ TCP connections và listeners (cú pháp Windows)
netstat -ano -p TCP

# Có thể lọc qua findstr, nhưng phải đọc đầy đủ cột
netstat -ano | findstr ":8080"

# Chạy PowerShell với quyền phù hợp khi muốn thêm thông tin process
Get-NetTCPConnection -State Listen
Get-NetTCPConnection -LocalPort 8080
Get-NetUDPEndpoint -LocalPort 53
```

Trên Windows, `netstat -a` liệt kê kết nối và listener, `-n` hiện địa chỉ/cổng số, `-o` hiện PID, còn `-p TCP` lọc giao thức TCP. **Đừng lấy `-t` của Linux áp sang Windows:** tùy phiên bản, `-t` trên Windows dùng hiển thị trạng thái offload thay vì chọn TCP. Để xem UDP hoặc lấy dữ liệu có cấu trúc, dùng:

```powershell
netstat -ano -p UDP

# Chọn trường của TCP endpoint
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess
```

Với PowerShell, muốn tìm kết nối đi đến DB port 5432:

```powershell
Get-NetTCPConnection |
  Where-Object { $_.RemotePort -eq 5432 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

# Tra PID thực tế tìm được, ví dụ 4240
Get-Process -Id 4240
```

Không dùng `$PID` làm biến đệm cho PID đang điều tra vì đó là biến tự động của PowerShell. Chỉ một cột `OwningProcess` cũng chưa đủ chứng minh request nào thuộc về process đó; cần đối chiếu thời gian và log ứng dụng.

**Quan trọng khi lọc với `findstr`:** chuỗi `:8080` có thể xuất hiện trong cột local hoặc remote; phải đọc cả dòng và đúng chiều trước khi nói máy đang *listen* tại port 8080. Tương tự, netstat không liệt kê được kết nối đã kết thúc trước thời điểm lấy snapshot.

### 5.2. Ghép socket với thử kết nối thật

```powershell
# Kiểm tra từ đúng máy khách đang lỗi
Test-NetConnection api.example.net -Port 443 -InformationLevel Detailed

# Kiểm tra DNS và route nếu nghi vấn
Resolve-DnsName api.example.net -Type A
Get-NetRoute -AddressFamily IPv4
```

`TcpTestSucceeded: True` chỉ chứng minh kết nối TCP đến đích được công cụ thử hoàn tất vào thời điểm đó. Nếu client báo lỗi TLS hoặc HTTP, cần tiếp tục dùng `curl.exe -v` hoặc log ứng dụng. Nếu `TcpTestSucceeded: False`, thử IP thực tế và kiểm tra DNS, proxy, chính sách mạng, route và trạng thái phía server thay vì kết luận một firewall cụ thể đang chặn.

### 5.3. Resource Monitor và công cụ đồ họa

Windows **Resource Monitor** (`resmon.exe`) có tab **Network** hiển thị TCP connections, listening ports và tiến trình tương ứng. Công cụ TCPView (Sysinternals) có thể hỗ trợ quan sát các phiên thay đổi nhanh nếu được phép sử dụng/cài đặt. Ghi lại endpoint, PID, timestamp và kết quả tương ứng; giao diện đồ họa cũng chỉ là **snapshot hoặc dữ liệu quan sát theo khoảng**, không tự xác minh nguyên nhân gốc.

## 6. macOS: lsof và netstat với cú pháp riêng

macOS thường cung cấp `lsof` và `netstat`; `ss` không phải công cụ mặc định như trên Linux. Ví dụ:

```bash
# TCP listeners và tiến trình
sudo lsof -nP -iTCP -sTCP:LISTEN

# Chỉ TCP listener tại port 8080
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN

# TCP endpoints/trạng thái theo cú pháp macOS
netstat -anv -p tcp

# Route tới một địa chỉ cụ thể
route -n get 203.0.113.10
```

Nếu `lsof` cho thấy service chỉ listen trên `127.0.0.1`, phép thử từ máy khác vẫn có thể không truy cập được dù `curl http://127.0.0.1:8080` thành công ngay trên Mac. Cần kiểm tra đúng network interface, firewall và dịch vụ phía ngoài tương tự Linux.

## 7. Container và Kubernetes: cùng cổng, khác network namespace

Một nguyên nhân phổ biến khiến điều tra đi sai hướng là chạy `ss` ở **host** nhưng ứng dụng nằm trong **container/pod network namespace**.

```text
[Host namespace]                         [Pod / container namespace]
ss -lntp                                 ss -lntp
port publish / ingress?  ---->          app listens on 0.0.0.0:8080
                                             |
                                      127.0.0.1 belongs to pod namespace
```

Với Docker (nếu image có `ss`):

```bash
docker exec example-api ss -lntp
```

Với Kubernetes (nếu có quyền và binary `ss` trong container):

```bash
kubectl exec -n demo pod/example-api -- ss -lntp
```

Tên container/pod chỉ là ví dụ. Pod Kubernetes thường chia sẻ cùng một network namespace giữa các container của pod, nhưng không nhất thiết chia sẻ PID namespace; `ss -p` có thể không hiển thị PID/process như mong đợi. Các image tối giản có thể không cài `ss` hoặc `netstat`. Khi thiếu công cụ, đội vận hành có thể dùng phương tiện debug hợp lệ, log/hạ tầng hoặc công cụ trên host gắn đúng namespace; không tự suy luận từ output của host namespace.

Với Linux và quyền quản trị thích hợp, có thể xem namespace của một tiến trình từ host:

```bash
# PID 742 minh họa: phải xác minh là tiến trình chứa namespace cần quan sát
sudo nsenter -t 742 -n ss -lntp
```

Lệnh chạy `ss` trong **network namespace** của target, nhưng ánh xạ PID/process vẫn phụ thuộc PID namespace và quyền quan sát. Nếu container dùng port mapping/NAT, service chỉ lắng nghe ở namespace container nhưng host có cơ chế chuyển tiếp khác; phải kiểm tra cùng lúc port publish/service/ingress, IP và chiều lưu lượng. Không thấy listener trên host không tự chứng minh ứng dụng trong pod đã dừng.

## 8. Biến một snapshot socket thành phép thử chẩn đoán

### 8.1. Quy trình quan sát theo bốn câu hỏi

**Câu 1 — Có socket tại điểm mong đợi không?**

Tại server, chạy `ss -lntp` hoặc `Get-NetTCPConnection -State Listen`. Ghi cụ thể local IP:port, protocol, PID, namespace và timestamp. Nếu không có listener, kiểm tra process đã chạy chưa, bind lỗi không và liệu service có dùng UNIX socket/UDP/namespace khác.

**Câu 2 — Socket ở trạng thái nào?**

Tại client, khi ứng dụng đang thực hiện request, xem `SYN-SENT`, `ESTAB` hay socket biến mất. Trạng thái thay đổi nhanh; một lệnh chạy **sau** khi timeout có thể không còn dấu vết. Có thể lấy vài snapshot với thời điểm rõ ràng, nhưng tránh ghi liên tục quá nhiều gây ồn hoặc thu thập dữ liệu nhạy cảm.

**Câu 3 — Đầu kia nhìn thấy gì?**

Với cùng khoảng thời gian, xem listener/connections ở server hoặc proxy. Khi qua NAT/LB/proxy, phải tính đến địa chỉ và cổng bị biến đổi, TLS/HTTP termination và connection reuse. Không dựa vào việc “địa chỉ remote không giống nhau” để kết luận request không tới nơi.

**Câu 4 — Có đáp ứng ở tầng cao hơn không?**

Nếu TCP `ESTAB`, chạy phép thử phù hợp như `curl -v` cho TLS/HTTP hoặc client protocol dành riêng cho DB, kết hợp request ID/log. **TCP thành công không đồng nghĩa ứng dụng hoạt động tốt.** Nếu TCP chưa kết nối, ưu tiên IP, route, firewall, listener, network policy và capture trước.

### 8.2. Ghép các bằng chứng theo tầng

| Kết quả socket tại client | Quan sát tại server/gateway | Bước tiếp theo |
|---|---|---|
| Không có socket nhìn thấy trong snapshot | Không có request log | Xác minh thời điểm thử, DNS, proxy, tiến trình có thực sự phát request không; snapshot có thể bỏ lỡ phiên ngắn. |
| `SYN-SENT` kéo dài | Không thấy SYN tại interface đích | Kiểm tra route, NAT, ACL và capture tại hai đầu của đoạn nghi lỗi. |
| `SYN-SENT` | Server nhận SYN nhưng không gửi SYN-ACK | Kiểm tra host firewall, kernel, listener, SYN queue và capture/flow phù hợp. |
| `ESTAB` tới proxy | Origin không thấy kết nối | Kiểm tra chính sách, log upstream và cách proxy thiết lập kết nối tới origin. |
| `ESTAB` với endpoint HTTPS | `curl` báo lỗi certificate/handshake | Kiểm tra TLS: SNI, CA, hostname, thời gian hệ thống và điểm termination. |
| `ESTAB`, HTTP 504 | Gateway ghi `upstream_connect_timeout` | Đo tiếp tại gateway→backend; kiểm tra upstream IP, route, policy, listener và log. |
| Nhiều `CLOSE-WAIT` tồn đọng theo thời gian | Cùng một PID giữ socket | Điều tra ứng dụng có xử lý FIN/đóng kết nối và luồng cleanup không; đừng mặc định do mạng. |
| Nhiều `TIME-WAIT` | Không có lỗi ứng dụng | Theo dõi baseline và nhu cầu kết nối; chưa có căn cứ để chỉnh timeout/kernel. |

Đây là bảng **hướng điều tra**, không phải phép suy ra nguyên nhân từ một dòng output. Khi log hoặc capture mâu thuẫn, xác minh múi giờ, hệ địa chỉ, network namespace, bộ lọc và thời điểm lấy mẫu trước.

## 9. Ca thực hành 1: ứng dụng lắng nghe nhưng gateway không thể kết nối

### 9.1. Hiện tượng

Sau khi triển khai phiên bản mới, client truy cập `https://api.example.net/health` nhận HTTP 502. Gateway ghi `connect() failed: connection refused` khi kết nối tới upstream `10.20.0.15:8080`. Người vận hành nói: “Em đã kiểm tra trên server, `curl http://127.0.0.1:8080/health` trả 200”.

### 9.2. Thu bằng chứng đúng phía

Trên server:

```bash
sudo ss -4 -lntp '( sport = :8080 )'
curl -sS -i --connect-timeout 2 --max-time 8 http://127.0.0.1:8080/health
```

Giả sử có:

```text
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("api",pid=742,fd=7))
HTTP/1.1 200 OK
```

Trên gateway, từ **network namespace và địa chỉ nguồn thực**:

```bash
ip route get 10.20.0.15
nc -vz -w 3 10.20.0.15 8080
```

Giả sử TCP bị từ chối; packet capture/gateway log cho biết SYN tới `10.20.0.15:8080` nhận RST, phù hợp khi IP NIC không có listener và không có policy khác che kết quả. **Kết luận đủ mạnh:** dịch vụ chỉ bind loopback trên server; trong điều kiện này gateway kết nối tới IP NIC không thể gặp listener. Điều đó giải thích sự khác biệt giữa phép thử loopback và đường truy cập từ gateway.

Trước khi sửa, xác minh thiết kế mong muốn: có bắt buộc dùng local reverse proxy/sidecar thay vì mở port 8080 trên NIC không? Nếu kiến trúc yêu cầu gateway kết nối trực tiếp và thay đổi được phê duyệt, cấu hình bind phù hợp theo phạm vi truy cập mong muốn rồi kiểm tra lại. Không tùy tiện đổi sang `0.0.0.0` trên máy có cổng nhạy cảm mà chưa xét ACL và policy mạng.

**Xác minh sau thay đổi:** `ss` hiển thị đúng IP bind, gateway TCP connect thành công, HTTP request qua gateway trả mã và nội dung dự kiến, và client ban đầu không còn nhận 502 qua đủ lượt thử.

## 10. Ca thực hành 2: kết nối tới database bị timeout

### 10.1. Hiện tượng

Ứng dụng trên `10.20.0.25` gọi database `10.20.0.30:5432` và chờ timeout. DBA nói database “đang chạy”. Phải phân biệt việc process trên DB chạy với việc client truy cập được cổng DB.

Tại client khi đang thử kết nối:

```bash
ss -nt state syn-sent '( dport = :5432 )'
ip route get 10.20.0.30
nc -vz -w 3 10.20.0.30 5432
```

Giả sử trạng thái `SYN-SENT` kéo dài và `nc` timeout. Tại host DB:

```bash
sudo ss -lntp '( sport = :5432 )'
```

Nếu có listener `10.20.0.30:5432`, **không thể** kết luận đường truyền từ client đã tốt: listener chỉ chứng minh kernel tại DB có socket sẵn nhận. Tiếp tục so khớp capture SYN/SYN-ACK hai phía, route chiều về, firewall host, security group và ACL theo IP nguồn. Nếu client ở container, xác minh IP nguồn sau NAT và namespace.

Ngược lại, nếu DB chỉ listen `127.0.0.1:5432`, kết quả đó ủng hộ giả thuyết bind address không phù hợp với kết nối mạng. Dù vậy vẫn cần xác minh đây là thiết kế có chủ đích hay thay đổi sai, rồi mới đề xuất cách khắc phục an toàn.

### 10.2. Vì sao `ESTAB` chưa chứng minh truy vấn thành công?

Giả sử client có socket `ESTAB` tới `10.20.0.30:5432` nhưng ứng dụng vẫn timeout. TCP handshake đã xong; hướng kiểm tra chuyển sang TLS/auth của database, pool kết nối, câu truy vấn, khóa, tài nguyên và log server. Có thể ứng dụng đợi kết quả do query chậm dù mạng TCP hoạt động. Cần dùng đúng client giao thức DB và thời gian xử lý thực tế; `nc` hoặc `ss` không thay thế phép thử nghiệp vụ.

## 11. Ca thực hành 3: CLOSE-WAIT tăng sau mỗi lần gọi API

Dịch vụ `worker` có các yêu cầu HTTP outbound liên tục. Người vận hành phát hiện nhiều socket `CLOSE-WAIT` giữ bởi cùng một PID.

```bash
sudo ss -ntp state close-wait
sudo lsof -nP -p 742 -i
```

Giả sử số socket `CLOSE-WAIT` của `worker` tăng sau mỗi đợt xử lý và không giảm trong nhiều phút. Điều này cho thấy nhiều peer đã gửi FIN, còn phía ứng dụng local chưa đóng socket tương ứng. Ưu tiên kiểm tra cách ứng dụng đóng response body/connection, cleanup khi exception, luồng bị chặn và timeout; có thể dùng profiler/log ứng dụng nếu phù hợp.

Tuy nhiên, **sự hiện diện của `CLOSE-WAIT` không đủ để kết luận bug**: một số phiên tồn tại trong thời gian xử lý hợp lệ. Dấu hiệu cần điều tra là tồn đọng bất thường so baseline, đi cùng tăng file descriptors, lỗi “too many open files”, hiệu năng giảm hoặc quy luật tăng theo thời gian.

Một trường hợp khác là nhiều `TIME-WAIT` sau workload dùng kết nối ngắn. Thông thường đây là cơ chế đóng TCP bình thường. Trước khi nghĩ tới đổi sysctl, đo số lượng kết nối mới mỗi giây, cổng tạm thời khả dụng, connection reuse/keep-alive, lỗi thực tế và baseline. Chỉnh kernel khi không có bằng chứng có thể che triệu chứng, tăng rủi ro và gây khó phục hồi.

## 12. Hạn chế của ảnh chụp socket và cách đối chiếu chứng cứ

### 12.1. Socket snapshot có tính thời điểm

Một `curl` kết thúc sau 40 ms có thể không xuất hiện khi chạy `ss` sau đó. Connection pooling giữ socket lâu hơn một request; một socket `ESTAB` có thể phục vụ nhiều HTTP requests theo tuần tự hoặc multiplex (HTTP/2). Vì vậy:

- Chạy phép thử đúng thời gian lỗi; ghi timestamp có múi giờ.
- Với lỗi gián đoạn, lấy nhiều mẫu cách nhau hợp lý và giới hạn tần suất.
- Đối chiếu endpoint và PID với application log, request ID, connection ID nếu có.
- Không ghép hai dòng socket chỉ dựa trên port: cổng nguồn có thể được tái sử dụng sau khi socket cũ đóng.

### 12.2. Quyền truy cập và phạm vi quan sát

`ss -p`, `lsof` và `netstat -o` có thể cho thông tin khác nhau vì quyền, container/PID namespace hoặc việc process đã thoát. Nếu không thấy tên process, **không có nghĩa socket không có chủ**. Trên Linux, chạy dưới quyền phù hợp khi cần kiểm tra process, tránh thu thập quá rộng trên hệ thống production. Trên Windows, quyền quản trị có thể cần để xem một số chi tiết tiến trình.

### 12.3. Không coi kết quả socket là phép xác thực TLS/HTTP

Ví dụ:

```bash
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.net/health
```

Dòng `Connected to ...` trong `curl -v` tương ứng TCP đã kết nối cho yêu cầu dùng TCP; các lỗi chứng chỉ/TLS hoặc mã HTTP phải đọc **phần sau**. Không dùng `curl -k` để vượt lỗi chứng chỉ rồi kết luận đường HTTPS an toàn. Nếu request thực sự dùng HTTP/3/QUIC, đó là UDP: phải xác nhận giao thức và công cụ/capture tương ứng, không suy ra tình trạng QUIC từ `ss -t`.

### 12.4. Khi cần packet capture và log

Nếu client ở `SYN-SENT` nhưng server có listener, xác định:

1. Client có gửi SYN trên interface đúng không?
2. Server có **nhận SYN tương ứng** không?
3. Server có gửi SYN-ACK hoặc RST không?
4. Client có nhận phản hồi không?
5. NAT, proxy hoặc LB có đổi tuple hay kết thúc kết nối ở giữa không?

Một mẫu capture nhỏ khi có quyền:

```bash
# Chạy ở điểm quan sát thích hợp, giới hạn tối đa 40 packet
sudo tcpdump -ni any -tttt -c 40 \
  'host 10.20.0.30 and tcp port 5432'
```

Bắt gói chỉ ở một phía không chứng minh chính xác nơi packet bị mất. Quan sát socket là bước mở đầu; quyết định về ACL, firewall, routing, TLS hoặc mã ứng dụng nên dựa trên nhiều điểm chứng cứ khớp thời gian và hướng lưu lượng.

## 13. Bài luyện tập và lời giải

### Bài 1 — Nhìn cột local/peer

Client có đầu ra:

```text
ESTAB 0 0 10.20.0.25:52120 203.0.113.10:443
```

**Hỏi:** Cổng 52120 có phải server đang listen trên client? **Đáp:** Không; trong kết nối này, đó là cổng local tạm thời của client. Máy đang kết nối tới peer `203.0.113.10:443`. Muốn biết client có listener trên 52120 phải kiểm tra riêng với `ss -lnt`; dòng `ESTAB` không cho thấy điều ấy.

### Bài 2 — Listener của server và timeout của client

Server có:

```text
LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:*
```

Client `nc -vz -w 3 10.20.0.15 8080` vẫn timeout. **Hỏi:** Server có hoạt động tốt và lỗi chắc chắn do firewall không?

**Đáp:** Chưa thể xác nhận cả hai. Listener chỉ chứng minh socket bind ở network namespace server. Cần xác minh client dùng đúng IP/port, route hai chiều, host/container namespace, firewall/NAT/policy và thu packet/log ở hai đầu. Nếu TCP hoàn tất vẫn chưa chứng minh HTTP response khỏe.

### Bài 3 — Windows tìm process sở hữu cổng

Kết quả `Get-NetTCPConnection -State Listen` có `LocalPort=9000`, `OwningProcess=4240`. **Hỏi:** Dùng lệnh gì để xác định process và kiểm tra từ client?

**Đáp:** Chạy `Get-Process -Id 4240` trên máy Windows được phép quản trị, đồng thời kiểm tra local bind address; từ client chạy `Test-NetConnection <server-ip> -Port 9000` và ghi kết quả. Nếu TCP connect thành công, kiểm tra tiếp giao thức ứng dụng theo port 9000.

### Bài 4 — Container và host

Host chạy `sudo ss -lntp` không thấy port 8080. Trong pod, `ss -lntp` lại có `0.0.0.0:8080`. **Hỏi:** Hai kết quả mâu thuẫn không?

**Đáp:** Không nhất thiết. Host và pod có network namespace khác nhau; listener của pod không tự xuất hiện như host listener. Phải xác định luồng qua Service/ingress/port mapping và thử từ nơi gửi yêu cầu thật. Kèm theo đó kiểm tra app log và endpoint phù hợp.

### Bài 5 — Phân biệt SYN-SENT và CLOSE-WAIT

Một service có nhiều `SYN-SENT` tới DB A nhưng nhiều `CLOSE-WAIT` tới HTTP server B. **Hỏi:** Có nên xử lý hai nhóm bằng cùng một thay đổi timeout mạng?

**Đáp:** Không. `SYN-SENT` liên quan TCP handshake chưa hoàn tất trên đường A, cần route/firewall/listener/packet evidence. `CLOSE-WAIT` liên quan socket đã nhận FIN nhưng phía ứng dụng chưa đóng, cần kiểm tra xử lý connection và tài nguyên của process. Thay đổi timeout tùy tiện có thể che dấu hai vấn đề khác nhau.

## 14. Checklist xem socket trong một ca sự cố

- [ ] Xác định đang chạy lệnh ở **máy nào và network namespace nào**; ghi giờ và múi giờ.
- [ ] Ghi giao thức TCP/UDP/UNIX, local IP:port, peer IP:port, state và PID/process nếu có.
- [ ] Với server: kiểm tra `LISTEN`, bind address, IPv4/IPv6 và quyền truy cập từ **đúng client**.
- [ ] Với client: quan sát kết nối đi ra tới **IP đích thực**, cổng remote, state và proxy/VPN.
- [ ] Phân biệt socket `SYN-SENT`, `ESTAB`, `CLOSE-WAIT`, `TIME-WAIT` đúng ý nghĩa; không suy nguyên nhân từ state đơn lẻ.
- [ ] Với UDP: không áp kỳ vọng TCP handshake/ESTAB; kiểm tra request/response ứng dụng thật.
- [ ] Với container: đối chiếu host/pod namespace, Service/ingress, NAT/port mapping và PID namespace.
- [ ] Khi cần: liên kết socket với route, DNS, TCP connect, TLS/HTTP, log và packet capture tại nhiều điểm.
- [ ] Đối chiếu ca lỗi với ca khỏe và số liệu baseline; đánh dấu phần đã chứng minh và phần còn giả thuyết.
- [ ] Sau thay đổi hợp lệ: thử lại từ client bị lỗi và điểm trung gian/server, xác minh mã ứng dụng và tỷ lệ lỗi theo thời gian.

**Kết luận thực hành:** `ss` và `netstat` là “kính hiển vi” cho trạng thái socket của **hệ điều hành tại nơi quan sát**. Giá trị của chúng nằm ở việc trả lời rõ “ai đang lắng nghe, ai đang kết nối, đến đâu, ở trạng thái nào và vào lúc nào”, rồi dùng kết quả đó chọn phép thử tiếp theo. Trong chẩn đoán mạng, thông tin socket phải được nối với DNS, route, TCP/TLS/HTTP, packet capture và log để khoanh vùng chính xác thay vì đoán từ tên lỗi.
