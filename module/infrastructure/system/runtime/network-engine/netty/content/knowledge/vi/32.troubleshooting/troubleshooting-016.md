# Thu thập thread dump, JFR và trạng thái socket để xác minh nguyên nhân

Khi một dịch vụ Netty tăng độ trễ, mất khả năng nhận kết nối hoặc có nhiều request bị treo, cần xác định tầng nào đang giữ tiến trình: luồng Java, mã xử lý trên EventLoop, bộ lập lịch của JVM hay TCP socket trong kernel. Ba nguồn bằng chứng bổ trợ nhau:

- **Thread dump** chụp stack trace và trạng thái của các luồng tại một thời điểm, giúp nhận diện EventLoop đang chạy mã nào, chờ khóa hay bị chặn.
- **Java Flight Recorder (JFR)** ghi lại hoạt động theo thời gian, giúp tìm điểm nóng CPU, thời gian chờ, tranh chấp khóa, GC và các sự kiện I/O mà JVM có thể quan sát.
- **Trạng thái socket** cho biết kernel đang giữ những kết nối nào, hàng đợi TCP có tăng hay không và vòng đời đóng kết nối đang ở trạng thái nào.

Không nguồn nào tự nó chứng minh được toàn bộ nguyên nhân. Kết luận đáng tin cậy hình thành khi ba nguồn cùng chỉ về một giả thuyết, trên cùng tiến trình và cùng khoảng thời gian.

## 1. Chuẩn bị một lần thu thập có thể đối chiếu

Trước khi lấy dữ liệu, ghi lại:

- Thời điểm bắt đầu và kết thúc sự cố, múi giờ của máy, thời điểm triển khai gần nhất.
- Tên dịch vụ, node/container, PID JVM, phiên bản JDK, transport Netty đang dùng (NIO, epoll, kqueue hoặc transport khác).
- Triệu chứng đo được: request rate, p95/p99 latency, timeout, số kết nối, CPU, heap, GC và số lượng channel nếu ứng dụng có metric.
- Cổng lắng nghe, địa chỉ local/remote liên quan và một request hoặc correlation ID đại diện nếu có.

Đồng bộ thời gian giữa các node và hệ thống giám sát. Khi không thể đồng bộ, ghi rõ độ lệch đồng hồ để tránh ghép nhầm một stack trace với một đợt tăng socket queue khác thời điểm.

Xác định đúng PID trong cùng môi trường mà JVM đang chạy. Với container, PID nhìn từ host có thể khác PID bên trong container. Lệnh `jcmd` cần nhắm tới PID mà công cụ attach nhìn thấy trong cùng PID namespace; lệnh `ss` cũng cần chạy trong network namespace chứa socket của tiến trình. Có thể thực hiện lệnh ngay bên trong container hoặc dùng công cụ namespace phù hợp trên host.

Thu thập dữ liệu trong một cửa sổ ngắn, đủ bao phủ thời điểm lỗi. Thread dump và JFR có thể chứa tên luồng, đường dẫn, địa chỉ mạng, tên lớp và dữ liệu ứng dụng trong custom event; hãy lưu trữ theo chính sách vận hành và giới hạn người được truy cập.

## 2. Lấy thread dump để tìm luồng đang giữ công việc

### 2.1. Chụp nhiều snapshot

Ưu tiên `jcmd` vì đây là công cụ chẩn đoán đi kèm JDK và thường cung cấp kết quả rõ ràng:

```bash
jcmd <PID> Thread.print -l > /tmp/netty-threads-1.txt
sleep 5
jcmd <PID> Thread.print -l > /tmp/netty-threads-2.txt
sleep 5
jcmd <PID> Thread.print -l > /tmp/netty-threads-3.txt
```

Trên PowerShell, thay đường dẫn và cách ghi file cho phù hợp:

```powershell
$targetPid = 1234
jcmd $targetPid Thread.print -l | Out-File -Encoding utf8 C:\Temp\netty-threads-1.txt
Start-Sleep -Seconds 5
jcmd $targetPid Thread.print -l | Out-File -Encoding utf8 C:\Temp\netty-threads-2.txt
Start-Sleep -Seconds 5
jcmd $targetPid Thread.print -l | Out-File -Encoding utf8 C:\Temp\netty-threads-3.txt
```

Thay `1234` bằng PID thực tế. Ba snapshot cách nhau vài giây giúp phân biệt một luồng đang bận liên tục với một luồng chỉ tình cờ xuất hiện ở một stack. Nếu sự cố biến động nhanh, có thể giảm khoảng cách; nếu thao tác dump gây tải đáng kể, tăng khoảng cách và giảm số lần chụp.

Nếu `jcmd` không khả dụng, có thể dùng:

```bash
jstack -l <PID> > /tmp/netty-jstack.txt
```

Trên Linux/Unix, `kill -3 <PID>` gửi tín hiệu yêu cầu JVM in thread dump ra stdout/stderr của tiến trình; tín hiệu này không có nghĩa là kết thúc JVM. Chỉ dùng khi biết log đích và cách thu hồi output. Không dùng `kill -9` để lấy thread dump: nó kết thúc tiến trình mà không tạo snapshot hữu ích.

Nếu attach thất bại, kiểm tra PID, quyền người dùng, JDK/JRE trong container, khả năng attach của JVM và namespace. Thông thường, người chạy `jcmd` cần cùng người dùng hệ điều hành với tiến trình Java.

### 2.2. Đọc thread dump trong ứng dụng Netty

Tìm các luồng thuộc EventLoop trước. Tên luồng phụ thuộc `ThreadFactory` của ứng dụng, nhưng stack thường có các lớp hoặc phương thức như:

- `io.netty.channel.nio.NioEventLoop.run`
- `io.netty.channel.nio.NioEventLoop.processSelectedKeys`
- `io.netty.util.concurrent.SingleThreadEventExecutor`
- `io.netty.channel.epoll.EpollEventLoop.run` khi dùng native epoll transport.

Một EventLoop thường phục vụ nhiều Channel. Nếu một handler chạy lâu hoặc chặn luồng EventLoop, những Channel được gán cho EventLoop đó có thể cùng bị trễ đọc, ghi và xử lý sự kiện. Vì vậy, một request chậm đôi khi biểu hiện thành nhiều kết nối cùng tăng latency.

Đọc trạng thái luồng cùng stack trace:

| Trạng thái | Cách diễn giải | Điều cần xác minh |
|---|---|---|
| `RUNNABLE` | Luồng đang chạy hoặc đang ở trong lời gọi native có thể chạy | So sánh stack giữa các snapshot và đối chiếu CPU/JFR; `RUNNABLE` không đồng nghĩa chắc chắn đang tiêu thụ CPU |
| `BLOCKED` | Đang chờ monitor lock của Java | Tìm luồng giữ lock và đoạn mã đồng bộ liên quan |
| `WAITING` | Đang chờ vô thời hạn, thường qua `wait`, `park` hoặc cơ chế executor | Xác định đây là trạng thái nhàn rỗi bình thường hay chờ một công việc không hoàn tất |
| `TIMED_WAITING` | Đang chờ có thời hạn, ví dụ `sleep` hoặc timed park | Kiểm tra timeout, lịch tác vụ và cách chờ |

Một EventLoop nằm trong `Selector.select`, `epollWait` hoặc lời gọi chờ sự kiện tương đương thường là trạng thái nhàn rỗi bình thường. Đừng xem đó là bằng chứng EventLoop bị treo. Ngược lại, nếu cùng một EventLoop liên tục nằm trong JDBC, HTTP client đồng bộ, đọc file, DNS đồng bộ, `Future.get()`, `CompletableFuture.join()`, `Thread.sleep()` hoặc một lock của ứng dụng qua nhiều snapshot, đó là dấu hiệu mạnh của thao tác chặn trên EventLoop.

Đặc biệt chú ý các trường hợp:

- **Handler tự viết:** stack dừng lâu trong `channelRead`, `channelRead0`, `write`, `flush` hoặc một hàm nghiệp vụ được gọi từ handler.
- **Chờ Future:** EventLoop gọi `.sync()`, `.await()`, `.get()` hoặc `.join()` và chờ một tác vụ có thể cần chính EventLoop tiến triển.
- **Khóa dùng chung:** nhiều EventLoop hoặc worker cùng chờ một monitor/lock, trong khi một luồng khác giữ khóa khi thực hiện I/O hoặc xử lý lâu.
- **Log đồng bộ:** luồng EventLoop đi vào appender hoặc sink ghi log bị chậm.
- **TLS/codec/serialization:** stack nằm trong giải mã, mã hóa, nén hoặc xử lý TLS với thời gian CPU cao; cần đối chiếu JFR để xác định đây là tính toán tốn CPU hay đang chờ.

Một stack đơn lẻ chỉ là ảnh chụp. Hãy so sánh ba snapshot: stack không đổi có thể là chờ hợp lệ, nhưng stack không đổi trong một hàm nghiệp vụ chặn, đồng thời latency và queue tăng, là bằng chứng cần điều tra sâu.

Nếu CPU của JVM cao, xem CPU theo từng thread trên Linux:

```bash
top -H -p <PID>
```

Đối chiếu TID của thread với trường `nid` trong thread dump (thường được biểu diễn dạng hex). Việc chuyển đổi TID sang hex chỉ có ý nghĩa khi hai công cụ đang nhìn cùng PID namespace. Trên Windows, có thể dùng Process Explorer hoặc công cụ giám sát thread tương đương để xem luồng tiêu thụ CPU.

## 3. Ghi JFR để xác định hoạt động trong cả khoảng thời gian

Thread dump cho biết luồng đang ở đâu tại một vài thời điểm. JFR bổ sung mẫu thực thi và sự kiện có thời lượng, giúp kiểm tra liệu một stack có thực sự nóng, có chờ khóa kéo dài hay có khoảng dừng GC trùng với lúc latency tăng.

### 3.1. Bắt đầu và kết thúc recording

Với JDK có hỗ trợ JFR, bắt đầu một recording có giới hạn thời gian:

```bash
jcmd <PID> JFR.start name=netty-triage settings=profile duration=120s filename=/tmp/netty-triage.jfr
```

Trên Windows, dùng đường dẫn hợp lệ, ví dụ `C:\Temp\netty-triage.jfr`. Recording sẽ tự kết thúc sau 120 giây. Chọn khoảng thời gian đủ dài để bao phủ sự cố và đủ ngắn để kiểm soát dung lượng, overhead.

Nếu cần tự điều khiển thời điểm dump:

```bash
jcmd <PID> JFR.start name=netty-triage settings=profile
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=netty-triage filename=/tmp/netty-triage.jfr
jcmd <PID> JFR.stop name=netty-triage
```

`JFR.dump` ghi dữ liệu hiện có ra file; `JFR.stop` kết thúc recording. Nếu đã dùng `duration` và `filename`, chờ recording hoàn tất rồi kiểm tra file được tạo. Có thể dùng `jcmd <PID> JFR.check` để xác nhận trạng thái recording.

### 3.2. Đọc recording

Dùng công cụ `jfr` đi kèm JDK để kiểm tra tổng quan và in các event cần thiết:

```bash
jfr summary /tmp/netty-triage.jfr
jfr print --events jdk.ExecutionSample,jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.SocketRead,jdk.SocketWrite,jdk.GarbageCollection /tmp/netty-triage.jfr
```

Có thể mở file trong Java Mission Control (JMC) để xem biểu đồ theo thời gian, thread timeline, hot methods, lock contention, allocation và GC. Tên event và mức chi tiết phụ thuộc phiên bản JDK, cấu hình recording và runtime.

Tập trung vào các nhóm dữ liệu:

- **Execution samples / CPU:** phương thức nào xuất hiện thường xuyên trong các mẫu stack của EventLoop hoặc worker. Một handler, codec hay đoạn serialization xuất hiện dày đặc có thể giải thích CPU cao.
- **Thread park và monitor enter:** luồng nào chờ lâu, chờ vì điều kiện nào và có trùng với thời điểm request bị chậm không.
- **Socket read/write:** nếu JDK và đường I/O đang dùng phát sinh các event này, kiểm tra thời lượng, thread và endpoint. Việc không thấy event không chứng minh không có I/O; một số đường native/non-blocking của Netty có thể không được phản ánh đầy đủ bằng các event socket của JFR.
- **GC và allocation:** pause hoặc allocation rate tăng có trùng với đợt latency tăng không. Kiểm tra cả thời điểm và thời lượng, tránh quy mọi đợt trễ cho GC.
- **CPU load và exception:** dùng để xác định thời điểm CPU tăng hoặc lỗi lặp lại nếu recording có bật các event tương ứng.

Cấu hình `profile` có overhead và mức ghi nhận khác nhau giữa các phiên bản JDK. Khi thu thập trên production, ưu tiên recording ngắn, xác định trước nơi lưu file, dung lượng còn trống và quyền truy cập. Không bật recording vô thời hạn chỉ để chờ sự cố nếu chưa có kế hoạch quản lý dung lượng.

## 4. Chụp trạng thái socket từ kernel

Thread dump phản ánh trạng thái luồng Java; socket snapshot phản ánh trạng thái TCP mà kernel quan sát. Hai góc nhìn này giúp trả lời liệu ứng dụng không đọc/ghi kịp, kết nối đang chờ bắt tay hay peer đã đóng kết nối.

### 4.1. Linux

Lấy snapshot tổng quan và theo PID:

```bash
date -Ins
ss -s
ss -lntp
ss -antp
ss -tanp state established
ss -tanp state close-wait
ss -tanp state time-wait
ss -tanp state syn-recv
ss -tanp state syn-sent
ss -tinp
lsof -nP -p <PID> -i
```

- `ss -lntp` hiển thị TCP listener. Với socket đang listen, `Recv-Q` phản ánh số kết nối đang chờ được accept; `Send-Q` thể hiện giới hạn backlog đang áp dụng.
- `ss -antp` liệt kê socket TCP và thông tin tiến trình khi hệ điều hành cho phép.
- `ss -tinp` bổ sung thông tin TCP như hàng đợi, RTT, retransmission và thông số truyền tải tùy kernel.
- `lsof` giúp đối chiếu file descriptor/socket với PID; cần quyền phù hợp.
- `date -Ins` ghi thời điểm snapshot để ghép với thread dump và JFR.

Chụp lại các lệnh quan trọng sau vài giây để biết số lượng và hàng đợi đang tăng, giảm hay ổn định. Một con số đơn lẻ thiếu baseline thường không đủ để kết luận.

### 4.2. Windows

PowerShell có thể nhóm các TCP connection theo trạng thái và lọc theo PID:

```powershell
$targetPid = 1234
Get-NetTCPConnection -OwningProcess $targetPid |
  Group-Object -Property State |
  Select-Object Name, Count

Get-NetTCPConnection -OwningProcess $targetPid |
  Sort-Object State, RemoteAddress, RemotePort |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

Get-NetUDPEndpoint -OwningProcess $targetPid
netstat -ano -p tcp
```

`Get-NetTCPConnection` cho phép xem endpoint và trạng thái TCP; `netstat -ano` hữu ích khi cần đối chiếu nhanh PID với cổng. Chạy terminal với quyền thích hợp nếu hệ điều hành không hiển thị đầy đủ tiến trình hoặc endpoint.

### 4.3. Diễn giải trạng thái TCP

| Trạng thái | Ý nghĩa ở mức TCP | Hướng điều tra |
|---|---|---|
| `LISTEN` | Socket đang chờ kết nối mới | Kiểm tra cổng bind, backlog và tốc độ accept |
| `SYN_RECV` / `SYN_RECEIVED` | Đã nhận SYN và đang chờ hoàn tất bắt tay | So sánh số lượng theo thời gian, backlog, tải accept và các bộ đếm TCP |
| `SYN_SENT` | Kết nối outbound đang chờ phản hồi bắt tay | Kiểm tra đích, route, firewall, DNS và connect timeout |
| `ESTABLISHED` | Kết nối đã thiết lập | Đối chiếu với số Channel mong đợi, lưu lượng và hàng đợi; số lượng cao tự nó không chứng minh lỗi |
| `CLOSE_WAIT` | Peer đã gửi FIN, phía local chưa đóng socket | Kiểm tra đường xử lý `channelInactive`, logic close và nhánh lỗi/timeout |
| `TIME_WAIT` | Kernel giữ trạng thái sau khi một phía chủ động đóng TCP | Xem tốc độ tạo/đóng kết nối và baseline; nhiều `TIME_WAIT` có thể là hệ quả của connection churn bình thường |
| `FIN_WAIT*` / `LAST_ACK` | Kết nối đang trong quá trình đóng | Đối chiếu phía chủ động đóng, peer và thời điểm đóng |

`CLOSE_WAIT` tăng liên tục là dấu hiệu đáng chú ý vì phía local chưa hoàn tất đóng socket sau khi peer đóng. Với Netty, kiểm tra các nhánh xử lý đóng Channel, xử lý exception, timeout và việc ứng dụng có giữ reference tới Channel hay không. Một vài socket `CLOSE_WAIT` ngắn hạn có thể xuất hiện bình thường; xu hướng tăng kéo dài mới là bằng chứng mạnh hơn.

`TIME_WAIT` thường thuộc trạng thái kernel sau khi file descriptor đã đóng, vì vậy PID có thể không còn được gắn với socket đó trong kết quả `ss -p` hoặc công cụ tương đương. Đừng kết luận đó là leak chỉ từ tổng số `TIME_WAIT`; hãy so sánh tốc độ tạo kết nối, thời gian sống kết nối và mô hình client/server.

`SYN_RECV` tăng cùng hàng đợi accept đầy có thể chỉ ra server không accept kịp hoặc đang chịu áp lực kết nối. Trên Linux, nếu `Recv-Q` của listener tiến sát `Send-Q`, hãy đối chiếu với EventLoop accept, CPU, backlog cấu hình và bộ đếm TCP của kernel.

### 4.4. Đọc hàng đợi gửi/nhận

Trong `ss`, `Recv-Q` và `Send-Q` có ý nghĩa theo loại socket và trạng thái:

- Với socket TCP đang kết nối, hàng đợi nhận lớn kéo dài có thể cho thấy ứng dụng chưa đọc dữ liệu kịp hoặc EventLoop không xử lý read event đủ nhanh.
- Hàng đợi gửi lớn kéo dài có thể cho thấy kernel chưa gửi hết dữ liệu, peer đọc chậm, mạng bị nghẽn hoặc ứng dụng đang ghi nhanh hơn khả năng tiêu thụ.
- Với listener, `Recv-Q` là số kết nối đang chờ accept và `Send-Q` là backlog tối đa đang áp dụng.

Liên hệ với cơ chế backpressure của Netty: khi outbound buffer vượt ngưỡng high watermark, Channel có thể trở thành non-writable. Kiểm tra `Channel.isWritable()`, `ChannelOutboundBuffer`, `WriteBufferWaterMark`, số byte pending và việc ứng dụng có tiếp tục enqueue dữ liệu khi peer đọc chậm hay không. Socket queue và Netty outbound buffer là hai tầng khác nhau; cần quan sát cả hai nếu ứng dụng có metric.

TCP socket state không áp dụng cho UDP theo cùng cách. Với UDP, dùng `ss -uapn` trên Linux hoặc `Get-NetUDPEndpoint` trên Windows để kiểm tra endpoint, PID và cổng; không diễn giải UDP bằng `TIME_WAIT` hay `ESTABLISHED`.

## 5. Ghép ba nguồn bằng chứng để xác minh giả thuyết

Hãy lập một timeline chung theo thời gian, PID, node và endpoint. Ghép stack của EventLoop trong thread dump với execution sample/lock event trong JFR, sau đó kiểm tra socket state và queue ở cùng khoảng thời gian. Ví dụ:

| Dấu hiệu quan sát | Thread dump / JFR | Socket | Giả thuyết cần xác minh |
|---|---|---|---|
| Nhiều request cùng tăng latency | EventLoop lặp lại trong một handler hoặc lời gọi blocking; JFR có sample tại phương thức đó | `ESTABLISHED`, receive queue tăng hoặc read không tiến triển | EventLoop bị chặn hoặc xử lý read quá chậm |
| CPU JVM tăng cao | JFR tập trung execution sample ở codec, serialization, compression, TLS hoặc vòng lặp nghiệp vụ | Socket có thể vẫn `ESTABLISHED`; queue tăng nếu ứng dụng không theo kịp | Xử lý CPU-bound trên EventLoop/worker |
| Số `CLOSE_WAIT` tăng theo thời gian | Có thể thấy nhánh close/exception không hoàn tất; JFR không nhất thiết có event đặc biệt | Nhiều `CLOSE_WAIT` tồn tại qua nhiều snapshot | Ứng dụng chưa đóng Channel/socket sau khi peer đóng |
| Kết nối inbound mới bị timeout | EventLoop accept bận, bị chặn hoặc không được lập lịch kịp | `SYN_RECV` và listener `Recv-Q` tăng | Accept backlog chịu áp lực hoặc server không accept kịp |
| Kết nối outbound timeout | Stack có thể không bị chặn vì Netty connect bất đồng bộ; xem callback và timeout | `SYN_SENT` tồn tại lâu | Đích không phản hồi, route/firewall lỗi hoặc connect timeout không phù hợp |
| Ghi dữ liệu chậm | JFR cho thấy thời gian chờ hoặc xử lý write; ứng dụng có thể enqueue nhiều dữ liệu | `Send-Q` lớn, retransmission/RTT tăng; Channel có thể non-writable | Peer đọc chậm, mạng nghẽn hoặc thiếu backpressure |

### Ví dụ: latency tăng nhưng CPU không cao

Giả sử p99 tăng đột ngột, CPU JVM vẫn thấp và nhiều Channel cùng chậm. Ba thread dump cho thấy một EventLoop liên tục nằm trong `channelRead0` rồi đi vào một hàm gọi HTTP client đồng bộ. JFR ghi nhận thread đó chờ lâu trong cùng lời gọi; socket snapshot cho thấy các kết nối TCP vẫn `ESTABLISHED`, receive queue của một số socket tăng.

Tập hợp bằng chứng này ủng hộ giả thuyết EventLoop bị chặn bởi I/O đồng bộ. Cần kiểm tra lời gọi HTTP, timeout và vị trí gọi trong handler. Hướng khắc phục thường là chuyển thao tác blocking sang executor chuyên dụng, giữ việc cập nhật Channel trên đúng EventLoop khi cần, và trả kết quả về pipeline bằng cơ chế bất đồng bộ. Sau thay đổi, thu lại cùng ba nguồn dữ liệu để xác minh EventLoop quay lại xử lý sự kiện và queue không còn tăng.

### Ví dụ: nhiều kết nối CLOSE_WAIT

Nếu `CLOSE_WAIT` tăng qua nhiều snapshot trong khi số Channel ứng dụng không giảm, hãy đối chiếu tuple local/remote với log Channel ID và các sự kiện đóng. Tìm đường code bỏ qua `Channel.close()` khi exception, timeout hoặc client hủy request. Kiểm tra cả custom handler có giữ Channel/reference trong map hay registry sau khi kết nối đã kết thúc. Không đóng cưỡng bức tất cả socket đang hoạt động để làm giảm con số; cần sửa đúng vòng đời Channel và xác nhận bằng snapshot sau sửa.

### Ví dụ: listener có hàng đợi accept tăng

Nếu `Recv-Q` của listener tăng và gần chạm `Send-Q`, kiểm tra EventLoop xử lý accept có bị chiếm bởi handler khác hay không. Với Netty, `ServerBootstrap` có thể cấu hình `SO_BACKLOG`, nhưng tăng backlog chỉ giúp hấp thụ burst trong giới hạn; nó không sửa được EventLoop bị chặn hoặc năng lực xử lý thấp hơn tốc độ kết nối đến. Đối chiếu CPU, thread dump, tốc độ accept và bộ đếm retransmission/overflow trước khi thay đổi cấu hình hệ điều hành.

## 6. Quy trình thực hiện trong một incident

1. **Chốt phạm vi:** ghi thời gian, node/container, PID, JDK, transport, cổng và metric thể hiện sự cố.
2. **Chụp thread dump:** lấy ba snapshot cách nhau vài giây; lưu cùng timestamp và không thay đổi cấu hình ứng dụng giữa các lần chụp.
3. **Ghi JFR:** dùng recording có thời lượng giới hạn bao phủ incident; xác nhận recording đã hoàn tất và file có thể đọc.
4. **Chụp socket:** lấy listener, toàn bộ TCP state, các state đáng chú ý và hàng đợi; chụp lặp lại để thấy xu hướng.
5. **Ghép timeline:** đánh dấu thời điểm latency/timeout bắt đầu, EventLoop hoặc worker có stack bất thường, JFR event nổi bật và socket queue/state thay đổi.
6. **Viết giả thuyết có thể bác bỏ:** ví dụ “EventLoop X bị chặn bởi lời gọi HTTP đồng bộ từ handler Y trong khoảng 10:02–10:04”, kèm bằng chứng và dữ liệu còn thiếu.
7. **Kiểm chứng sau thay đổi:** thu lại các chỉ số trong điều kiện tải tương đương; xác nhận latency, stack, JFR và socket queue đã thay đổi theo dự đoán.

Khi có nhiều node, thu thập trên một node bị ảnh hưởng và một node khỏe mạnh làm đối chứng nếu điều kiện cho phép. So sánh cùng loại tải, phiên bản và thời gian; sự khác biệt giữa hai node thường giúp thu hẹp phạm vi nhanh hơn việc chỉ nhìn một snapshot.

## 7. Lỗi thường gặp khi đọc dữ liệu

- **Kết luận `RUNNABLE` là CPU cao:** trạng thái này cũng có thể xuất hiện khi luồng ở trong native I/O hoặc polling. Hãy đối chiếu CPU theo thread và JFR execution sample.
- **Xem `Selector.select` là EventLoop bị treo:** đó thường là trạng thái chờ sự kiện bình thường. Tìm stack ứng dụng lặp lại và queue tăng mới có ý nghĩa.
- **Dùng một thread dump để kết luận deadlock:** lấy nhiều snapshot, xem lock owner và kiểm tra phần deadlock report ở cuối dump nếu có.
- **Coi mọi `TIME_WAIT` là socket leak:** đây thường là trạng thái TCP hợp lệ sau khi đóng; xem tốc độ connection churn và baseline.
- **Coi mọi `ESTABLISHED` là kết nối bị rò rỉ:** dịch vụ Netty có thể chủ ý giữ kết nối lâu dài. Cần so với số Channel mong đợi, idle timeout và metric ứng dụng.
- **Chỉ tăng backlog hoặc timeout:** cấu hình lớn hơn có thể trì hoãn biểu hiện nhưng không giải quyết handler blocking, peer đọc chậm hay thiếu backpressure.
- **Ghép dữ liệu khác thời điểm hoặc namespace:** thread dump, JFR và socket snapshot phải cùng PID/node và có timestamp rõ ràng.
- **Đọc JFR như thể mọi I/O đều được ghi:** event có thể phụ thuộc JDK, cấu hình và đường transport; thiếu socket event không loại trừ vấn đề mạng.
- **Không ghi nhận baseline:** một số lượng socket hoặc thời gian chờ chỉ có ý nghĩa khi so với mức bình thường và xu hướng theo thời gian.

## 8. Mẫu ghi nhận kết quả

Có thể dùng mẫu ngắn sau trong ticket incident:

```text
Incident:
Node/container:
PID JVM / JDK / Netty transport:
Khoảng thời gian và múi giờ:
Triệu chứng và metric:
Thread dump:
- Snapshot 1:
- Snapshot 2:
- Snapshot 3:
- EventLoop/worker đáng chú ý:
JFR:
- Recording:
- Execution samples / lock / park / GC / socket events:
Socket:
- Listener và backlog:
- ESTABLISHED / CLOSE_WAIT / TIME_WAIT / SYN_RECV / SYN_SENT:
- Recv-Q / Send-Q / retransmission:
Giả thuyết:
Bằng chứng ủng hộ:
Bằng chứng phản bác hoặc còn thiếu:
Thay đổi kiểm chứng:
Kết quả sau thay đổi:
```

Một kết luận tốt nêu rõ luồng hoặc endpoint liên quan, khoảng thời gian, bằng chứng từ từng nguồn và phép kiểm chứng tiếp theo. Khi thread dump, JFR và socket state không cùng chỉ về một nguyên nhân, hãy giữ giả thuyết ở trạng thái chưa xác minh và thu thập thêm dữ liệu đúng khoảng thời gian.
