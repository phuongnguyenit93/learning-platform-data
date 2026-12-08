# Đánh giá backlog, giới hạn file descriptor và số lượng socket

Một API Linux vẫn chạy, DNS trả đúng IP và vài client hiện hữu tiếp tục trao đổi dữ liệu. Nhưng vào giờ cao điểm, client mới nhận `Connection refused`, timeout trong bước TCP connect hoặc chờ rất lâu mới được server trả HTTP. Nhóm vận hành chạy `ss -s` thấy nhiều TCP socket, người khác xem `ulimit -n` báo 1024 và lập tức đề xuất “tăng `somaxconn`, tăng `nofile` rồi restart”. Làm như vậy có thể che triệu chứng trong vài phút mà không giải quyết nguyên nhân: **hàng đợi nhận kết nối, giới hạn file descriptor và số lượng socket là các tài nguyên khác nhau**, được đo bằng các công cụ và counters khác nhau.

Bài thuộc chương **Chẩn đoán Linux** của module **NETWORK_TROUBLESHOOTING**. Ta sẽ đi từ triệu chứng và phạm vi ảnh hưởng, kiểm DNS → IP/routing → TCP → TLS → HTTP, dùng `ss`, `/proc`, `nstat`, log ứng dụng và packet capture để khoanh vùng vấn đề trước khi thay đổi cấu hình. Bài tập trung vào cách **đọc đúng số liệu Linux**, không biến một dòng `LISTEN` hoặc `Too many open files` thành kết luận vội vàng.

> **Phạm vi và an toàn:** `api.lab.test`, `192.0.2.10`, `198.51.100.20`, `203.0.113.25` và các PID/log trong bài chỉ dùng để minh họa. Các lệnh quan sát là read-only nếu chạy đúng như ví dụ; một số cần quyền theo chính sách hệ thống. Không quét cổng, tạo flood kết nối, cố làm đầy backlog, nâng giới hạn hoặc restart service trên production nếu chưa được phê duyệt. Danh sách FD/PCAP/log có thể chứa đường dẫn và thông tin nhạy cảm; chỉ thu phạm vi tối thiểu được cho phép.

## 1. Mục tiêu học tập

Sau bài này, bạn sẽ có thể:

1. Phân biệt **TCP SYN/request backlog** với **accept queue** của một listener Linux, và hiểu vai trò thực tế của `listen(backlog)`, `net.core.somaxconn`, `net.ipv4.tcp_max_syn_backlog`.
2. Đọc đúng **Recv-Q/Send-Q ở dòng LISTEN** của `ss -lnt` và không nhầm với receive/send buffer của socket ESTABLISHED.
3. Giải thích giới hạn `RLIMIT_NOFILE` soft/hard, `EMFILE`, `ENFILE`, global file table, file descriptors mở bởi socket, file, pipe và eventfd.
4. Đếm/định danh **FD của đúng process**, socket ở các TCP states khác nhau, và nhận diện dấu hiệu `CLOSE_WAIT` leak, `TIME_WAIT` accumulation hay accept queue saturation.
5. Kết hợp `ss`, `/proc/<pid>/limits`, `/proc/<pid>/fd`, `prlimit`, `systemctl show`, `nstat` và packet capture với log `accept4`/`socket` để chọn giả thuyết có căn cứ.
6. Phân biệt thiếu FD với **SYN backlog pressure, conntrack exhaustion, ephemeral-port exhaustion, memory/CPU pressure, firewall drop, proxy timeout** và giới hạn theo container/namespace.
7. Viết báo cáo bằng **trạng thái trước–sau, cửa sổ đo, phạm vi nguồn–đích**, có kiểm tra hồi quy và phương án rollback thay vì chỉ tăng các tham số cho “nhiều”.

## 2. Bản đồ các tài nguyên: nhìn đúng lớp trước

```text
Client -> DNS/A/AAAA -> route/firewall/NAT -> TCP SYN
                                             |
                                      Kernel server TCP
                               +-------------+--------------+
                               |                            |
                         SYN/half-open                Handshake thành công
                         request state                      |
                               |                       Accept queue
                               |                      (established chờ
                               |                       ứng dụng accept)
                               |                            |
                               +--------------------> process accept()/accept4()
                                                            |
                                                   New accepted socket FD
                                                            |
                                                TLS / HTTP / application work
                                                            |
                                               close() hoặc giữ connection
```

Ba lớp chính:

| Tài nguyên | Ai quản lý | Dấu hiệu cần xem | Điều **không** đồng nghĩa |
|---|---|---|---|
| **SYN/request queue** | TCP stack trước khi hoàn tất handshake | SYN-RECV, `tcp_max_syn_backlog`, SYN cookies/retry counters | Số FD của application |
| **Accept queue** | Socket listener sau handshake, trước khi app gọi `accept()` | `ss -lnt` LISTEN Recv-Q/Send-Q, ListenOverflows/ListenDrops | Tổng số TCP ESTABLISHED của server |
| **File descriptors** | Bảng FD của từng process; kernel file objects toàn hệ thống | `/proc/PID/fd`, `/proc/PID/limits`, `EMFILE`/`ENFILE` | Số socket TIME_WAIT bằng số FD |
| **Active sockets/connections** | Kernel TCP + application | `ss -tan` states, process ownership | Một dòng `ss -s` là số client đang phục vụ |
| **Ephemeral ports/NAT state** | TCP source-port selection, NAT/conntrack | `EADDRNOTAVAIL`, port range, conntrack count | RLIMIT_NOFILE hoặc listen backlog |
| **CPU/memory/app queue** | Scheduler, process/event loop, cgroup | CPU, memory, event-loop lag, logs | Chỉ cần tăng backlog là hết lỗi |

**Nguyên tắc:** một request fail trước TCP SYN-ACK và một request đã TCP/TLS thành công nhưng HTTP 503 **không được gom làm cùng một “socket overload”**. Chốt đầu tiên là client dừng ở DNS, TCP connect, TLS hay HTTP; tiếp theo mới chọn hàng đợi/FD/socket cần đo.

## 3. `listen(backlog)` là gì và không phải gì?

### 3.1. Luồng thông thường của một TCP listener

Ứng dụng gọi `socket()`, `bind()`, `listen(backlog)` để bắt đầu nhận kết nối; sau đó gọi `accept()` hoặc `accept4()`. Linux quản lý phần xử lý các yêu cầu TCP chưa hoàn tất handshake và các kết nối đã hoàn tất **đang chờ được accept**.

```text
Client                         Kernel TCP Linux                    App process
  |                                  |                                  |
  | SYN ---------------------------->|                                  |
  |<------------------------- SYN-ACK |                                  |
  | ACK ---------------------------->|                                  |
  |                                  | đưa accepted-ready vào queue     |
  |                                  | (nếu còn chỗ và hợp lệ)           |
  |                                  |                                  |
  |                                  |<----------- accept4() ------------|
  |                                  |------ connected socket FD ------->|
  |                                  |                                  |
  |<------------------------ TLS/HTTP từ application khi app xử lý -----|
```

Từ Linux 2.2, tham số `backlog` của `listen()` được dùng để giới hạn **hàng đợi các socket đã hoàn tất kết nối đang chờ accept** theo semantics Linux; giới hạn request chưa hoàn tất handshake được điều khiển bởi các cơ chế/giới hạn khác, trong đó có `tcp_max_syn_backlog`. Đừng dùng một định nghĩa “backlog = số SYN tối đa” áp cho mọi Linux hiện đại.

### 3.2. `somaxconn` là trần, không phải số connection hiện có

Ứng dụng có thể yêu cầu `listen(fd, 8192)`, nhưng kernel Linux có trần `net.core.somaxconn`; yêu cầu vượt trần sẽ được hạn chế theo implementation. Cần xem:

- App/framework đã gọi `listen()` với backlog **bao nhiêu**; `somaxconn` cao **không ép** app sử dụng toàn bộ nếu app yêu cầu thấp.
- Kernel/namespace nào chứa listener; các sysctl network có phạm vi network namespace tùy tham số và phiên bản.
- `ss -lnt` ở đúng host/namespace báo **queue limit hiệu lực nào**, thay vì suy từ mỗi sysctl.
- Nếu nhiều worker cùng dùng `SO_REUSEPORT`, có thể có **nhiều listener sockets/accept queues** trên cùng IP:port; phải xem từng socket, không gộp nhầm.

`somaxconn` không giới hạn tổng mọi client mà server có thể giữ **sau `accept()`**. Một service có backlog 256 hoàn toàn có thể phục vụ hàng chục nghìn established connections đã được nhận, miễn ứng dụng, FD/memory và hạ tầng hỗ trợ.

### 3.3. Dịch vụ có thể tắc tại tầng sau accept

Nếu event loop accept rất nhanh nhưng worker xử lý TLS/HTTP chậm, accept queue có thể gần 0 trong khi **active socket FD, application task queue, memory** tăng mạnh. Vì thế `Recv-Q=0` ở dòng LISTEN không chứng minh ứng dụng đáp ứng tốt; nó chỉ cho biết snapshot queue chờ accept của listener trong điều kiện công cụ/OS phù hợp.

Ngược lại, accept queue full có thể vì app **không gọi accept kịp** do CPU, thread pool, GC pause, scheduling hoặc giới hạn FD; tăng backlog mà không sửa tốc độ tiêu thụ chỉ kéo dài thời gian trước khi queue đầy.

## 4. Hai hàng đợi TCP: SYN backlog và accept queue

### 4.1. Phân biệt theo trạng thái handshake

| Pha | Client gửi gì? | Bên server thường có gì? | Giới hạn/thông số liên quan |
|---|---|---|---|
| SYN tới listener | SYN, chờ SYN-ACK | Request state kiểu SYN-RECV/`request_sock`, trừ SYN cookies và ngoại lệ | `tcp_max_syn_backlog`, SYN cookies, policy |
| SYN-ACK đã gửi, chờ ACK hợp lệ | Client có thể gửi ACK | Chưa nhất thiết có accepted socket FD ở process | Retransmit SYN-ACK, request queue |
| ACK hợp lệ hoàn tất handshake | ACK | Server cần đưa connected socket vào **accept queue** | `listen(backlog)`, `somaxconn`, application accept rate |
| App gọi `accept4()` thành công | Không cần thêm packet ngay | Connected socket được trả về cho process với **FD mới** | RLIMIT_NOFILE, process CPU/memory |
| App nhận/đọc/đóng | TLS/HTTP data | Established/closing socket, FD theo thời gian sống | Read/write path, keep-alive, close handling |

**SYN cookies:** Khi pressure trên SYN queue và cơ chế được bật, Linux có thể mã hóa một số trạng thái trong SYN-ACK thay vì giữ request entry theo cách thông thường. Khi đó **SYN_RECV count không đo đầy đủ lượng SYN đang gặp**; đọc `SyncookiesSent`/`Recv` cùng rate và counters. SYN cookies là cơ chế bảo vệ/fallback, không giải quyết accept queue hoặc FD exhaustion.

### 4.2. Khi accept queue đầy, phản hồi client có thể gây hiểu lầm

Một pattern Linux điển hình khi queue accept đầy: server nhận final ACK nhưng không đưa connected socket vào queue được; tùy cờ/cơ chế kernel, có thể **bỏ qua ACK đó** và retransmit SYN-ACK. Client có thể đã coi `connect()` thành công hoặc thấy TLS/HTTP chờ; server chưa accept kết nối tương ứng. Nếu chính sách `tcp_abort_on_overflow` có hiệu lực, hành vi có thể khác, chẳng hạn chủ động reset trong một số tình huống.

**Không áp một mẫu duy nhất cho mọi kernel, offload, proxy và phiên bản Linux.** `tcp_abort_on_overflow` không phải “bật lên để chữa backlog” vì nó thay failure mode và có thể gây lỗi cho khách hàng; chỉ xem giá trị và cân nhắc dưới quyền owner.

### 4.3. Một kết nối thành công không loại trừ accept backlog overload

Nếu app có thể `accept()` xen kẽ rất nhanh/ rất chậm, một số client mới vẫn vào được trong khi số khác timeout. Một load balancer hoặc client có retry còn khiến lỗi trông như ngẫu nhiên. Phải lấy **mẫu lặp trong đúng cửa sổ cao điểm**, đối chiếu Recv-Q và ListenOverflow delta, không dùng một lần `curl /health` khi tải đã dừng.

## 5. Đọc `ss -lnt`: Recv-Q và Send-Q ở LISTEN

### 5.1. Lệnh quan sát tối thiểu

```bash
# Đọc socket LISTEN của đúng network namespace
ss -lnt

# Khi được phép xem process/FD (có thể cần sudo)
sudo ss -lntp

# Lọc theo local port, ví dụ TCP/443
sudo ss -lntp 'sport = :443'
```

Ví dụ output **mô phỏng**:

```text
State   Recv-Q  Send-Q  Local Address:Port  Peer Address:Port Process
LISTEN      23     128  0.0.0.0:443         0.0.0.0:*         users:(("api",pid=2101,fd=7))
LISTEN       0     512  [::]:8443           [::]:*            users:(("proxy",pid=3400,fd=11))
```

Trên các Linux/`ss` thông dụng, đối với **TCP LISTEN**:
- **Recv-Q:** số kết nối đã hoàn tất và đang **chờ application accept**, tại lúc lấy mẫu.
- **Send-Q:** giới hạn backlog hiệu lực được báo cho **accept queue**.

Vì vậy `Recv-Q 23 / Send-Q 128` **không** phải “23 byte đã nhận / 128 byte đã gửi”. Recv-Q ở LISTEN khác cách hiểu khi `ESTABLISHED` (dữ liệu chưa được ứng dụng đọc); Send-Q của LISTEN không phải “băng thông tối đa”.

### 5.2. Một snapshot đẹp có thể che overflow khi burst

Khi app gọi `accept()` rất nhanh, queue có thể từ 0 tăng lên 128 rồi giảm về 0 **giữa hai lần lấy mẫu 5 giây**. `Recv-Q=0` không chứng minh từng thời điểm đều không đầy. Ghép snapshot với **`TcpExtListenOverflows`/`ListenDrops` delta** và application accept metrics, cùng timestamp. Hãy đo khoảng thời gian vừa đủ và theo quyền; không chạy lệnh vô hạn trên server tải cao.

### 5.3. `Recv-Q == Send-Q` chưa đủ kết luận nguyên nhân gốc

Một listener sát giới hạn là dấu hiệu pressure, nhưng cần biết:
1. Queue của **đúng PID/port/namespace** mà request đi tới hay không?
2. Counter `ListenOverflows` tăng trong cùng cửa sổ lỗi không?
3. App có bị ngừng `accept()` vì CPU, GC, thread pool hoặc `EMFILE`?
4. SYN/ACK có thực tới đúng backend không, hay LB/firewall đã chặn trước?
5. Một socket với `SO_REUSEPORT` có overload riêng trong khi socket khác còn chỗ không?

Nếu không thể lấy process PID do thiếu quyền, ghi hạn chế; đừng suy từ một listener thuộc process khác chỉ cùng port.




## 6. SYN backlog, SYN cookies và những giới hạn trước `accept()`

### 6.1. `SYN-RECV` không phải số connection đã accept

Khi server đã gửi SYN-ACK và chưa xử lý hoàn tất handshake theo thông lệ, `ss -nt state syn-recv` có thể liệt kê các socket/request ở trạng thái `SYN-RECV`:

```bash
# Chỉ quan sát; không tạo kết nối mới
ss -nt state syn-recv

# Lọc local TCP/443 trong network namespace hiện hành
ss -Hnt state syn-recv 'sport = :443'

# Đọc các giới hạn/cơ chế có liên quan
sysctl -n net.ipv4.tcp_max_syn_backlog
sysctl -n net.ipv4.tcp_syncookies
sysctl -n net.core.somaxconn
```

Một số lượng `SYN-RECV` lớn có thể do **burst client hợp lệ, RTT cao, SYN flood, packet loss hoặc SYN-ACK/ACK chiều về bị chặn**. Không kết luận DDoS chỉ từ số socket. Ngược lại, **SYN cookies** có thể khiến số request state ít hơn lượng SYN thực tế; vì vậy count `SYN-RECV` không phải phép đo đầy đủ tình trạng SYN pressure.

### 6.2. Phân tích đúng SYN cookies

`net.ipv4.tcp_syncookies` điều khiển một cơ chế kernel có thể dùng SYN cookies trong một số điều kiện để không cần giữ state đầy đủ khi nhận SYN. Trong chế độ thông dụng, cookie xuất hiện khi SYN request queue có áp lực; hành vi chi tiết phụ thuộc kernel, cấu hình và TCP extensions. Khi `SyncookiesSent` tăng, có tín hiệu bảo vệ đang được sử dụng, **không tự chứng minh attack** hoặc giải thích chính xác vì sao client lỗi.

Đừng tắt SYN cookies hoặc đổi `tcp_max_syn_backlog` để “thử” khi chưa có baseline, kiểm packet và chính sách an ninh. Tăng request backlog không sửa được **accept queue full** hoặc **EMFILE**. Trái lại, chỉnh `somaxconn` không nhất thiết giải quyết SYN flood.

### 6.3. `net.core.netdev_max_backlog` là hàng đợi khác

Tên cũng có chữ `backlog` nhưng `net.core.netdev_max_backlog` liên quan **hàng đợi input packets xử lý trong networking stack** ở một số đường xử lý, không phải `listen(backlog)` hoặc số socket chờ `accept()`. Một server quá tải softirq/packet processing có thể mất packet trước TCP listener và phát sinh drop ở `softnet`/NIC, nhưng không nên gán điều đó cho accept queue.

Mỗi tham số phải khớp **giai đoạn** packet bị mất và bằng chứng cùng thời điểm. Không thay `netdev_max_backlog` vì `ss -lnt` báo accept queue đầy.

## 7. Counters Linux cho listener: đọc delta, không đếm từ lúc boot

### 7.1. Quan sát `ListenOverflows` và `ListenDrops`

Trên Linux, `TcpExtListenOverflows` và `TcpExtListenDrops` thường hữu ích khi điều tra listener pressure. Các kernel có thể tăng counters ở những code paths gần nhau; **không giả định hai counter là hai số lượng connection độc lập để cộng**, hoặc mỗi increment tương đương đúng một request của ứng dụng.

```bash
# iproute2 nstat có thể cung cấp extended TCP counters
nstat -az | grep -E 'TcpExt(ListenOverflows|ListenDrops|SyncookiesSent|SyncookiesRecv|SyncookiesFailed)'

# Đọc định dạng thô từ proc khi cần xác nhận tên trường
cat /proc/net/netstat

# Quan sát một listener đang gặp lỗi (đúng namespace/host)
ss -lntp 'sport = :443'
```

**Cách đo:** lấy snapshot **trước** và **sau** cửa sổ lỗi, tính delta trên cùng host/network namespace. Tùy phiên bản, `nstat` có cơ chế lịch sử/delta và các flag riêng, cần ghi phiên bản/cách đọc, không tự so số đã bị tool reset baseline. `/proc/net/netstat` là nguồn kernel tổng hợp và cần ghép **header + dòng giá trị** tương ứng; không lấy vị trí cột mù quáng. Counters có phạm vi host/network namespace và không chỉ ra chính PID/port gây lỗi khi host có nhiều listener.

### 7.2. Suy luận theo nhiều nguồn

| Dấu hiệu cùng cửa sổ | Giả thuyết ưu tiên | Chưa chứng minh |
|---|---|---|
| LISTEN Recv-Q chạm Send-Q; ListenOverflows delta tăng; `accept()` xử lý chậm | Accept queue saturation | Nguyên nhân app chậm accept là FD, CPU hay code |
| SYN-RECV tăng; SyncookiesSent tăng, accept queue chưa đầy | SYN request pressure/handshake issue | Có tấn công hay chỉ burst hợp lệ |
| ListenDrops tăng nhưng qdisc/CPU cũng đang quá tải | Có loss/drop khi xử lý listener/network stack | Điểm drop cụ thể nếu chưa có logs/capture |
| FD process sát soft limit, log `accept4: EMFILE` | Per-process FD exhaustion | Chỉ socket TCP gây ra, hay file/pipe leak |
| TCP connect thành công, TLS/HTTP timeout, accept queue rỗng | Sau accept hoặc backend/proxy bottleneck | Chắc chắn kernel backlog không liên quan |

Không suy “không có overflow” chỉ từ một sample giữa các đợt traffic: có thể missed interval hoặc counter scope khác. Dùng cùng **timestamp, target IP/port, nguồn và điểm capture** cho các phép đo.

## 8. File descriptor (FD): socket chỉ là một loại FD

### 8.1. FD thuộc process, không phải thuộc một cổng dịch vụ

Khi Linux process mở một file, socket, pipe, eventfd, epoll FD hoặc các object khác, kernel cấp một **số FD trong bảng của process**. Một TCP listener cần FD; mỗi TCP connection được `accept()` trả về thường có một connected socket FD trong process, có thể được chuyển/chia sẻ giữa worker processes. Những FD này cạnh tranh cùng **`RLIMIT_NOFILE`** với file log, UNIX sockets, pipes và object khác.

```text
Process API (PID 2101)
  FD 0,1,2       stdin/stdout/stderr (tùy service)
  FD 7           LISTEN socket TCP/443
  FD 8           epoll object
  FD 9           log file
  FD 10          UNIX socket to DB proxy
  FD 11..N       accepted sockets and other open files
```

Không được đếm `ss -s` rồi kết luận process dùng đúng từng ấy FD: `ss` quan sát **sockets/kernel TCP states**, còn `/proc/PID/fd` quan sát **FD table của một process**. Nhiều FD có thể trỏ tới cùng open file description, các worker có thể share/inherit listener FD, và kernel giữ TCP TIME_WAIT sau khi process đã đóng FD.

### 8.2. Soft limit và hard limit

`RLIMIT_NOFILE` gồm:
- **Soft limit:** giới hạn hiện áp dụng với process đối với số FD được cấp (từ 0 tới `soft−1` theo cách diễn giải phổ biến); khi vượt có thể gặp `EMFILE`.
- **Hard limit:** trần mà process không có quyền tương ứng không thể nâng soft limit vượt qua; việc thay hard limit cần capability/quyền và chịu `fs.nr_open`.
- Process con thường **kế thừa** limit khi fork/exec, trừ khi init/service manager/ứng dụng đặt lại; giá trị của shell quản trị không tự phản ánh service đã khởi chạy.

```bash
# Giá trị của shell ĐANG chạy lệnh: không đại diện mặc nhiên cho API service
ulimit -Sn
ulimit -Hn

# Limit thật của PID service ở /proc
cat /proc/2101/limits

# Có prlimit và quyền tương ứng: đọc nofile cho đúng PID
prlimit --pid 2101 --nofile
```

`ulimit -n` trong một SSH shell báo 1024 **không** tự chứng minh API dưới systemd có limit 1024. `sudo`, systemd unit, container runtime, login PAM, wrapper script và code runtime có thể đặt limit khác. Chỉ đọc **process thật**, PID có thể thay khi restart; ghi thời gian và command/process identity.

### 8.3. `EMFILE` khác `ENFILE` và `ENOBUFS`

| Lỗi có thể thấy ở syscall/log | Diễn giải thông dụng | Phép kiểm cần làm |
|---|---|---|
| `EMFILE — Too many open files` | Process đã chạm giới hạn FD của **chính nó** | `/proc/PID/limits`, `/proc/PID/fd`, log `open/socket/accept` |
| `ENFILE — Too many open files in system` | Giới hạn file table/toàn hệ thống có thể bị đạt | `fs.file-max`, `/proc/sys/fs/file-nr`, host-wide pressure |
| `ENOBUFS` | Không đủ buffer/resource networking theo đường gọi | Socket memory, skb/driver, cgroup/memory, kernel logs |
| `ENOMEM` | Không đủ memory cho allocation liên quan | Host/container memory, kernel allocation, OOM/log |
| `EADDRNOTAVAIL` | Địa chỉ/ephemeral port không thể cấp cho outbound connect trong trường hợp cụ thể | `ip_local_port_range`, 4-tuple, source bind/NAT |
| `EADDRINUSE` | Địa chỉ/port đã được sử dụng theo quy tắc bind hoặc collision | Existing bind/listener, reuse options/port allocation |
| `ECONNREFUSED` / `ETIMEDOUT` | Client bị từ chối/chờ TCP, nhiều nguyên nhân có thể | SYN/SYN-ACK/RST, route, firewall, listener/accept |

**Quan trọng:** thông báo “Too many open files” từ app có thể xuất hiện ở thao tác **mở log file**, không chỉ `accept4()`; nó có thể khiến server ngừng ghi log và che lỗi chính. Cần thông tin syscall/stack trace hoặc log phù hợp.

## 9. Đếm FD của đúng PID mà không thay đổi hệ thống

### 9.1. Các lệnh chỉ đọc

```bash
PID=2101

# Đếm entry FD ở process; chỉ là snapshot
ls -U /proc/"$PID"/fd | wc -l

# Xem soft/hard FD limits
cat /proc/"$PID"/limits

# Lọc socket open files (có thể cần sudo và thấy path nhạy cảm)
sudo lsof -nP -p "$PID"

# Đọc tiến trình và PID liên quan; chú ý service có nhiều workers
ps -p "$PID" -o pid,ppid,comm,etime,%cpu,%mem
```

`/proc/PID/fd` là bảng FD **của một process tại thời điểm đọc**. FD có thể mở/đóng liên tục, nên kết quả đếm giữa hai lệnh có thể khác. Thiếu quyền vào `/proc/PID/fd` hoặc `lsof` không thấy PID vì ptrace/hidepid/namespace **không có nghĩa không có FD**. Nếu process đã chết giữa hai lần đo, đừng đổi PID rồi gộp số liệu như một service liên tục.

**Lưu ý lsof:** output gồm các loại record đặc biệt như `cwd`, `rtd`, `mem` có thể không phải **FD đánh số**, nên không đếm mọi dòng `lsof` rồi so thẳng với `RLIMIT_NOFILE`. Tùy `lsof`/quyền, socket path/filename có thể chứa thông tin nhạy cảm; chỉ xuất dữ liệu cần thiết.

### 9.2. Tỷ lệ sử dụng FD và đường phát triển theo thời gian

Nếu một process có soft limit 1024, quan sát 960 FD, tỷ lệ snapshot khoảng `960/1024 ≈ 93,8%`. Nhưng **số FD còn lại 64** không bảo đảm server nhận thêm chính xác 64 client: app còn mở file, pipe, timerfd/epoll, kết nối DB, worker khác, và mỗi kết nối có thể dùng nhiều FD tùy mô hình.

Quan trọng hơn: trong cùng cửa sổ 5 phút, FD tăng đều từ 300→600→900 **trong khi traffic active giảm** có thể gợi ý leak; nhưng cũng có thể connection pool/keep-alive tăng theo thiết kế. Muốn phân biệt cần phân loại FD/socket states, duration, application metrics, request count và close/error logs.

### 9.3. Multi-process/multi-worker và FD kế thừa

Một master process có thể có 20 FD, trong khi 8 worker mỗi worker có hàng nghìn accepted socket FDs; chỉ đọc master sẽ bỏ sót giới hạn thực. Ngược lại cùng listener FD có thể được kế thừa ở nhiều workers, khiến đếm tổng FD **trùng bản chất tài nguyên**. Ghi PID, process role, worker/thread model, `SO_REUSEPORT` và namespace; không chỉ chạy `ls /proc/$(pidof app)/fd` với một PID ngẫu nhiên.



## 10. Giới hạn FD theo systemd, container và network namespace

### 10.1. Giá trị `ulimit` trong shell không phải limit của service

Với ứng dụng chạy từ systemd, service manager có thể đặt `LimitNOFILE=` khi tạo process. Các process có thể tự hạ/nâng giới hạn trong phạm vi quyền, hoặc chạy qua wrapper. Lệnh xem thông tin (không sửa):

```bash
# Với một systemd unit ví dụ do bạn có quyền quan sát
systemctl show api.service -p MainPID -p LimitNOFILE -p LimitNOFILESoft

# So với LIMIT THẬT trên process PID đang chạy
cat /proc/2101/limits

# Không thực hiện "systemctl restart" khi đang điều tra
```

Nếu unit có nhiều worker PID, `MainPID` chưa chắc là process chạm limit. Nếu service được **socket activated** qua unit `.socket`, việc tạo listener/backlog có thể do systemd quản lý trước khi service nhận FD; cần xác định **ai sở hữu listening socket** và đơn vị cấu hình, không chỉ đọc service unit. Chạy bằng Docker/Kubernetes/runtime khác có thể tạo RLIMIT_NOFILE khác systemd host.

Một giá trị `LimitNOFILE` được hiển thị trong cấu hình **không thay cho** `/proc/PID/limits` của tiến trình đang gặp lỗi: limit runtime có thể đã được process thay đổi hoặc được kế thừa khác.

### 10.2. Container: hostname, PID và network namespace khác nhau

```text
Client -> Host/VIP 192.0.2.10:443
               |
        Host proxy/NAT/service
               |
      Container namespace A
        app 0.0.0.0:8080
        PID container = 1
        Host PID = 2101 (ví dụ)
```

`ss -lnt` trên **host** có thể chỉ thấy proxy/listener 443, còn backend `8080` nằm trong network namespace container; `ss` trong container chỉ thấy namespace đó. `/proc/1/limits` trong container có thể là **app**; `/proc/1/limits` trên host lại là init/systemd. Ghi namespace/PID mapping từ công cụ container theo quyền, rồi quan sát đúng process.

Trong Kubernetes/service mesh, ingress/sidecar có thể giữ **nhiều FD và connection pools riêng**. Một proxy có `EMFILE` trong khi backend vẫn còn FD, hoặc backend bị backlog full trong khi public LB nhận kết nối tốt. Chia nhỏ theo **client→proxy, proxy→backend, backend→dependency**, không suy “API không nghe cổng” từ một connection timeout ở phía ngoài.

### 10.3. Cgroup limit khác RLIMIT_NOFILE

`pids.max` giới hạn số task/process/thread thuộc cgroup, còn `memory.max` giới hạn bộ nhớ trong cgroup v2; chúng **không thay thế** `RLIMIT_NOFILE`. Thiếu memory/thread có thể khiến server không tạo worker mới hoặc accept chậm, nhưng triệu chứng/log khác `EMFILE`. Không tăng FD limit để sửa thiếu CPU hoặc cgroup pids cap. Cần xác nhận runtime/cgroup version và đúng process trước khi đọc những số đó.

## 11. Giới hạn file table toàn host và ý nghĩa `file-nr`

### 11.1. `fs.file-max` và `fs.nr_open`

`fs.file-max` liên quan số file handles/open file objects tối đa ở cấp kernel/toàn hệ thống theo cơ chế Linux; `fs.nr_open` là giới hạn trần cho **`RLIMIT_NOFILE` của một process**. Chúng có vai trò khác nhau, và Linux kernel thực tế có thể áp dụng nhiều giới hạn memory/resource trước khi chạm đúng các trần đó.

```bash
# Chỉ đọc; nếu thiếu quyền sẽ báo lỗi tương ứng
sysctl -n fs.file-max
sysctl -n fs.nr_open
cat /proc/sys/fs/file-nr

# Khi nghi có process chạm giới hạn, đọc limits của CHÍNH PID đó
cat /proc/2101/limits
```

`/proc/sys/fs/file-nr` truyền thống có ba giá trị: **allocated file handles**, **allocated-but-unused file handles**, và **maximum file handles**. Trên nhiều kernel hiện đại, giá trị thứ hai thường bằng 0; không coi ba cột là “đang mở / đang đóng / số TCP sockets” hoặc cộng chúng để tính FD của service.

### 11.2. Không cộng `/proc/PID/fd` của mọi process rồi so thẳng `file-nr`

FD và kernel file objects không luôn tương ứng 1:1: fork/dup/sendmsg có thể chia sẻ object giữa nhiều FD/process; một số kernel resource và file table accounting không là một cột `ss`. Khi nghi `ENFILE`, cần **error từ syscall**, delta số liệu global, kernel logs, cgroup/memory pressure và ảnh hưởng nhiều process. Chỉ có `file-nr` lớn không chứng minh lỗi global table, cũng như `EMFILE` là lỗi per-process dù host còn vô số file objects.

### 11.3. Cách phân biệt một process lỗi với lỗi toàn host

| Quan sát | Nghi hơn | Đọc thêm |
|---|---|---|
| Chỉ API PID 2101 báo `EMFILE`, process khác còn mở FD | Limit hoặc leak FD của API | `/proc/2101/fd`, limits, socket states, app logs |
| Nhiều process độc lập đồng thời nhận `ENFILE` | File table/kernel resource cấp host | `file-nr`, `fs.file-max`, kernel messages |
| Service có FD thấp nhưng `accept()` chậm, Recv-Q cao | App scheduling/worker/CPU | CPU, thread pool, GC, accept rate |
| Nhiều FD nhưng lỗi là `ENOMEM` | Memory pressure hoặc cgroup | OOM/memory metrics và failure path |
| `TIME_WAIT` nhiều nhưng process FD thấp | TCP close/reuse/kernel state | Outbound 4-tuple, ephemeral port range, NAT |

Tăng `fs.file-max` theo phỏng đoán không sửa leak của một process đang bị `RLIMIT_NOFILE` giới hạn. Tăng `RLIMIT_NOFILE` có thể chỉ kéo dài thời gian trước khi leak làm cạn memory/socket resources. Cần xác định **tại sao FD tăng** và còn chỗ để vận hành an toàn hay không.

## 12. Đếm socket và đọc TCP states trong Linux

### 12.1. `ss -s` là tổng hợp, không phải số FD hoặc concurrent users

```bash
# Tổng hợp socket state ở namespace đang xem
ss -s

# Tất cả TCP sockets, bao gồm LISTEN
ss -tan

# Theo state và theo port local (nếu bộ lọc hỗ trợ trên bản ss hiện tại)
ss -Htan state established 'sport = :443'
ss -Htan state close-wait 'sport = :443'
ss -Htan state time-wait

# Ví dụ đếm rows TCP ESTABLISHED phía local 443 tại thời điểm đo
ss -Htan state established 'sport = :443' | wc -l
```

**Hạn chế:** output `ss` là snapshot, socket đóng/mở liên tục; `wc -l` đếm **dòng hiển thị**, không đếm unique user, HTTP requests, TLS sessions, container workloads hay file descriptors. `ss -s` được kernel/ss tổng hợp theo cách tùy version; nếu muốn chẩn đoán đúng dịch vụ phải lọc **port, PID, namespace, local IP và remote IP**. TCP đã bị proxy terminate ở frontend là một connection khác với proxy→backend.

### 12.2. Những TCP states cần phân biệt

| TCP state | Ý nghĩa tóm tắt | Liên quan tài nguyên |
|---|---|---|
| `LISTEN` | Socket thụ động nhận kết nối mới | FD của listener, accept queue/request state |
| `SYN-SENT` | Chủ động connect đang chờ SYN-ACK | Outbound socket FD thường còn mở; route/firewall/port issues |
| `SYN-RECV` | Request handshake server-side chưa hoàn tất theo state thường | Kernel request state, không đồng nghĩa một accepted app FD |
| `ESTABLISHED` | Handshake xong, TCP stream có thể truyền | Thường có app socket FD nếu đã accept, còn proxy/kernel caveats |
| `CLOSE-WAIT` | Local đã nhận FIN từ peer, chờ app gọi close | Nếu kéo dài với FD sở hữu, nghi app không close |
| `FIN-WAIT-1/2` | Local đã bắt đầu close và chờ các bước FIN/ACK | Cần phân tích chu kỳ đóng, socket lifetime |
| `LAST-ACK` | Local đã gửi FIN sau khi peer đóng, chờ ACK | Có thể phản ánh shutdown/ACK path |
| `TIME-WAIT` | TCP giữ trạng thái bảo vệ sau close chủ động trong trường hợp thích hợp | Chủ yếu kernel timewait objects/port reuse, **không phải một app FD cho mỗi entry** |
| `CLOSING` | Hai phía đóng gần nhau trong một số chu trình | Đối chiếu FIN/ACK và app close logs |

**CLOSE_WAIT vs TIME_WAIT:** hàng nghìn `CLOSE_WAIT` gắn với một app và tăng mãi có thể báo ứng dụng **không đóng socket sau khi peer FIN**, làm FD tăng; trong khi hàng nghìn `TIME_WAIT` có thể có ở client tạo outbound TCP connections ngắn, nhưng bản thân state này không có nghĩa process còn giữ từng socket FD.

### 12.3. Đếm theo thời gian, không chọn một peak

Một service với 20.000 `ESTABLISHED` có thể hoàn toàn bình thường nếu thiết kế long-lived keep-alive/websocket và FD/memory đủ. Một service với 300 `CLOSE_WAIT` có thể có vấn đề nghiêm trọng nếu con số **không giảm qua nhiều chu kỳ tải** và app báo EMFILE. Đánh giá tốc độ tăng/giảm, phân bố tuổi connection, số request và tải app, không đặt một ngưỡng số socket chung cho mọi phần mềm.

## 13. Ephemeral port exhaustion khác hết FD

### 13.1. Outbound clients và giới hạn local port

Khi process chủ động gọi `connect()` tới server, kernel thường chọn một **local ephemeral port** cho địa chỉ nguồn theo range/config và quy tắc tuple. Nếu không có local port/địa chỉ phù hợp hoặc app bind cố định sai, `connect()` có thể gặp `EADDRNOTAVAIL` hay lỗi port allocation khác, **dù process còn FD**.

```bash
# Chỉ đọc range TCP/UDP ephemeral port IPv4/IPv6 liên quan
sysctl -n net.ipv4.ip_local_port_range

# Quan sát kết nối outbound và TIME_WAIT theo namespace
ss -tan state time-wait
ss -tan state established

# Đọc địa chỉ nguồn/route thực tới peer
ip route get 198.51.100.20
```

`ip_local_port_range` là một trong các giới hạn liên quan, không phải “số TCP sockets tối đa trên Linux”: port có thể tái sử dụng theo **bộ địa chỉ nguồn/đích và port đích**, các option/rules hiện hành, TIME_WAIT và NAT state. Không lấy độ rộng port range nhân một giá trị rồi coi là hard cap cho mọi connection. Vấn đề có thể nằm ở **NAT gateway port mapping** ngoài host dù host còn ephemeral ports.

### 13.2. So `EMFILE` và `EADDRNOTAVAIL` trên cùng app

Một API dùng 500 FD nhưng tạo hàng nghìn outbound TCP connections ngắn tới một peer/IP cố định có thể gặp **ephemeral port/tuple exhaustion**. Một API giữ 4.000 accepted sockets tới nhiều clients có thể gặp **FD soft limit**. Hai tình huống cần biện pháp khác nhau:
- FD: kiểm close handling, connection pool, RLIMIT_NOFILE và memory.
- Ephemeral port/tuple: kiểm pooling/keep-alive outbound, source addresses, TIME_WAIT, NAT and backend fan-out.
Không đề xuất bật các cơ chế TCP timewait reuse hoặc đổi kernel port ranges trên production trước khi đo và được owner phê duyệt.

## 14. Conntrack, socket memory, CPU và các giới hạn không nằm trong `nofile`

### 14.1. Conntrack table có thể đầy khi server vẫn còn FD

Firewall/NAT ở trước API có thể dùng connection tracking. Nếu table đầy, packet SYN có thể bị drop trước khi tới server; `ss -lnt` trên server vẫn đẹp và `/proc/PID/fd` còn nhiều headroom. Đối chiếu log gateway và counters, không tăng backlog ở server để sửa device upstream.

```bash
# Nếu tính năng netfilter conntrack được bật và có quyền đọc
sysctl -n net.netfilter.nf_conntrack_count
sysctl -n net.netfilter.nf_conntrack_max
```

Trên một số kernel/namespace, sysctl này **không tồn tại hoặc không thể truy cập**, không phải bằng chứng conntrack trống. Thiết bị có thể dùng state engine khác hoặc offload. Giá trị `count/max` gần nhau là tín hiệu capacity pressure, cần phân tích **delta drops/inserts/evictions**, tuple và traffic thực.

### 14.2. Socket memory và cgroup

Một process có thể chưa hết FD nhưng thiếu socket buffer memory, bị cgroup memory pressure hoặc OOM. `ss -m`/`ss -tinm` trong phiên bản hỗ trợ có thể hiển thị socket memory accounting; kernel/system logs có thể ghi `ENOBUFS`/`ENOMEM` hoặc memory pressure. Một accepted TCP socket không chỉ tiêu thụ một FD; nó còn kernel socket structures, send/recv buffers, app/TLS state và có thể thread/worker resources.

Đừng nâng FD limit gấp 100 lần nếu memory budget không chịu nổi số connection tương ứng. Capacity review cần **FD, socket memory, CPU, RTT, load balancer, timeout và ứng dụng** cùng nhau.

### 14.3. Đường lỗi không nhất thiết qua listener được nhìn thấy

Trong kiến trúc `client→L4 LB→TLS proxy→backend`, frontend có thể nhận TCP thành công nhưng bị timeout khi cố mở connection **proxy→backend** vì ephemeral ports, FD hoặc worker limit ở proxy. Server backend `ss -lnt` Recv-Q=0 không có nghĩa frontend đã phục vụ tốt. Phân tách mỗi hop với own tuple, logs và process.



## 15. Runbook: từ “kết nối mới lỗi” đến giới hạn đúng tầng

### 15.1. Bước 1 — Định nghĩa sự cố và đối chứng

Ghi ít nhất: thời gian theo múi giờ, source IP/VLAN/VPN, FQDN, DNS A/AAAA, destination IP:port, TCP/UDP, đi qua LB/proxy nào, số client bị ảnh hưởng, loại lỗi đầu tiên và request ID nếu đã tới ứng dụng. Tách **kết nối mới** với **keep-alive đang tồn tại**.

| Kết quả phía client | Lớp đã chứng minh | Hướng kiểm |
|---|---|---|
| DNS `NXDOMAIN`/timeout | Chưa có kết nối IP | DNS resolver, view, route đến DNS |
| SYN retransmit, không có SYN-ACK | TCP connect chưa hoàn tất | Path, firewall, SYN backlog/queue, host ingress |
| TCP RST sớm | Có bên từ chối chủ động | Listener bind, firewall REJECT, LB, overflow mode |
| TCP connect OK nhưng TLS treo | Có TCP endpoint, chưa tới HTTP | Accept path, TLS workers/queue, PMTU, backend |
| TLS OK nhưng HTTP 503 | Đã tới HTTP responder | Proxy, thread pool, dependency, app overload |
| Connection hiện có tốt, kết nối mới timeout | Phù hợp listener/accept/conntrack pressure | Accept queue, rate/counter, load balancer retries |
| `accept4() = -1 EMFILE` | Process chạm FD limit khi accept | /proc/PID/fd, limits, FD leak/lifecycle |
| `connect() = -1 EADDRNOTAVAIL` | Outbound allocation issue có thể liên quan source port | Port range, tuples, NAT, source addresses |

Đây là hướng ưu tiên, không phải bảng chẩn đoán tuyệt đối: một LB có thể trả 503 vì backend hết FD, một firewall có thể RST dù listener vẫn mở, hoặc client có thể báo “connect success” trước khi Linux backend ứng dụng nhận kết nối hoàn tất trong một số overflow cases.

### 15.2. Bước 2 — Vẽ topology của chính flow lỗi

```text
Client C -- edge firewall/NAT -- VIP L4 LB -- TCP/TLS Proxy -- API App -- DB/Cache
  |               |                |              |             |          |
Socket C       Conntrack         Listen L       Listen P      Listen A   Outbound A
                                               + app pool      + FD       + ephemeral ports
```

Mỗi chặng có **backlog, FD, worker pool, connect timeout và TCP tuple riêng**. Nếu proxy đã nhận TCP rồi thất bại mở upstream, **backend LISTEN Recv-Q=0** không cho phép kết luận upstream lỗi hay không lỗi. Ghi nơi TCP terminated, nơi TLS terminated và host/namespace ứng dụng.

### 15.3. Bước 3 — Chốt listener/process và giới hạn

Trên server/namespace đang phục vụ:

```bash
# Đúng local port 443 của API hoặc proxy
sudo ss -lntp 'sport = :443'

# PID thật từ process ownership; ví dụ 2101
cat /proc/2101/limits
ls -U /proc/2101/fd | wc -l

# Các tham số có liên quan (không ghi)
sysctl -n net.core.somaxconn
sysctl -n net.ipv4.tcp_max_syn_backlog
sysctl -n net.ipv4.tcp_syncookies
```

Nếu process có nhiều workers, lấy snapshot cho **từng worker phù hợp**. Ghi `Recv-Q/Send-Q` cho **từng listener**. Không tự chọn một PID chỉ vì tên tiến trình giống nhau; container/host namespace phải khớp.

### 15.4. Bước 4 — Counters, socket states và host resource

```bash
# Dòng LISTEN theo thời điểm và các socket states
ss -lnt
ss -s
ss -Htan state syn-recv 'sport = :443'
ss -Htan state established 'sport = :443'
ss -Htan state close-wait 'sport = :443'

# Extended TCP counters; nstat behavior theo phiên bản
nstat -az | grep -E 'TcpExt(ListenOverflows|ListenDrops|SyncookiesSent)'

# Kernel file handle accounting nếu có quyền đọc
cat /proc/sys/fs/file-nr
```

Đọc ít nhất **nhiều mẫu có timestamp** ngay khi lỗi, không lấy snapshot khi traffic đã giảm. Dùng log ứng dụng từ cùng thời điểm để phân biệt `accept4` báo EMFILE, accept loop stall hay backend timeout. Nếu số `CLOSE_WAIT` tăng liên tục, đó là đầu mối app lifecycle chứ không phải SYN backlog.

### 15.5. Bước 5 — Capture/timeline và phân tầng tiếp

Capture SYN/SYN-ACK/ACK/RST ở client và server/gateway khi được phép. So với `ListenOverflows`/`SyncookiesSent` delta và logs; nếu SYN không đến server, quay về route/ACL/LB/NAT; nếu SYN đến nhưng server xử lý khác thường ở lúc queue full, xem accept queue/FD. Nếu TCP/TLS đã tốt, chuyển sang **HTTP queue, DB pool, proxy upstream**; đừng tiếp tục thay TCP knobs.

### 15.6. Bước 6 — Khuyến nghị và hậu kiểm có trách nhiệm

Đề xuất phải trả lời: **tài nguyên nào chạm trần, vì sao rate tăng/consumption giảm, ở PID/host/namespace nào, dữ liệu từ đâu, biện pháp nào sửa cơ chế đó**. Mọi thay đổi backlog/FD/worker/connection timeout có quyền owner, rollout/rollback và đối chứng cả kết nối cũ/mới, TLS/HTTP, CPU/memory, nguồn khác.

## 16. Bộ lệnh chỉ đọc để ghép một cửa sổ sự cố

**Không cần chạy tất cả lệnh nếu đã có bằng chứng từ ít nguồn hơn.** Chọn theo quyền, giữ thời gian thử ngắn; các giá trị PID/IP là ví dụ:

```bash
# Bối cảnh host và route
date -Is
hostname
ip -br addr
ip -4 route get 198.51.100.20

# Chỉ một local port / process
sudo ss -lntp 'sport = :443'
ss -s
ss -Htan state syn-recv 'sport = :443'
ss -Htan state close-wait 'sport = :443'

# Giới hạn process và số FD tại lúc đó
cat /proc/2101/limits
ls -U /proc/2101/fd | wc -l

# Kernel limits/counters
sysctl -n net.core.somaxconn
sysctl -n net.ipv4.tcp_max_syn_backlog
sysctl -n fs.file-max
cat /proc/sys/fs/file-nr
nstat -az

# Khi service chạy với systemd, đọc metadata nếu có quyền
systemctl show api.service -p MainPID -p LimitNOFILE -p LimitNOFILESoft

# Đọc log theo cửa sổ đúng service, tránh dump toàn journal
journalctl -u api.service --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:05:00' --no-pager
```

`date -Is`/timezone phải được thống nhất giữa client, LB, backend và PCAP. `journalctl` có thể chứa credentials/token; lọc tối thiểu và không chuyển log ra ngoài kênh được phép. `ip route get` là route của **host chạy lệnh**, không xác nhận route từ client khác subnet.

### 16.1. Khi cần lấy mẫu lặp

Nếu hệ thống có giám sát sẵn, dùng metrics từ Prometheus/agent để lấy time series và labels (PID/port/ns). Nếu không, đọc nhiều snapshot `ss -lnt`/FD count **có giới hạn thời gian**, ghi giá trị cùng timestamp. Không sử dụng vòng `while true` không dừng, `watch` kéo dài không kiểm soát hoặc lệnh tạo hàng nghìn connects để ép backlog đầy trên production.

Giới hạn quan sát của mỗi công cụ phải được ghi: `ss` nhìn namespace đang chạy; `/proc/PID/fd` nhìn process; `nstat` counters nhiều flow; packet capture có thể bỏ sót/offload; app logs có thể không ghi lỗi nếu chính nó đã hết FD để mở logfile.

## 17. Packet capture: phân biệt SYN backlog, accept queue và firewall

### 17.1. Capture đủ hai chiều handshake

```bash
# Tại server interface có traffic thật, thay eth0/source IP phù hợp
sudo tcpdump -ni eth0 -tttt -c 200 -s 128 \
  'tcp and host 203.0.113.25 and port 443'

# Khi flow có IPv6, chọn địa chỉ client IPv6 và interface đúng
sudo tcpdump -ni eth0 -tttt -c 200 \
  'ip6 and tcp port 443'
```

`-s 128` có thể hạn chế phần TCP/TLS options ở một số trường hợp; nhưng với mục tiêu xem IP/TCP flags thường đủ, tùy encapsulation. Nếu cần full capture đã phê duyệt, ghi chính sách về payload nhạy cảm. Không lọc chỉ `dst port 443` nếu muốn nhìn SYN-ACK/RST chiều trả lời. Trên host có TSO/GRO/NAT/virtual NIC, phải biết **vị trí** packet được capture.

### 17.2. Những pattern cần đối chiếu với `ss` và counter

| Capture và quan sát | Hướng giả thuyết | Chú ý |
|---|---|---|
| SYN gửi nhưng không tới server ingress | Path/LB/firewall/conntrack | Chưa liên quan accept queue của server |
| SYN tới server; không có SYN-ACK; `SYN-RECV`/Syncookies pressure | SYN handling/host resource/filter | Cần logs, flags, rate, source validity |
| SYN, SYN-ACK, ACK; server retransmit SYN-ACK; LISTEN queue full | Có thể accept queue overflow/ACK bị bỏ qua | Cần ListenOverflows delta và kernel behavior |
| Client connect thành công nhưng TLS timeout; app log EMFILE | App không accept/tạo FD kịp | Log syscall + PID limit/FD count |
| RST ngay với SYN | No listener hoặc active reject | Xác định source RST, host firewall/LB |
| TCP/TLS hoàn thành, HTTP 503 | Service đã xử lý tới HTTP layer | App/proxy/backend queue; có thể upstream FD issue |

**TCP handshake trong client capture không bảo đảm API application đã nhận socket**, vì kernel/proxy có thể xử lý trước app, và accept queue overload có nhiều failure modes. Muốn khẳng định phải theo `accept()`/app log, socket queue và request ID.

### 17.3. Wireshark filters cho handshake và retransmission

```text
tcp.port == 443
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.stream == 7
```

Dán từng display filter độc lập, không paste toàn bộ. `tcp.stream` chỉ là index của **file PCAP hiện tại**. Wireshark gắn nhãn retransmission theo heuristic, không tự chứng minh backlog full hoặc server FD exhausted. Ghép flow đúng tuple/time với kernel counters và app logs.

## 18. Sizing và công thức: backlog không thay được tốc độ accept

### 18.1. Khi arrivals vượt acceptance rate

Giả sử trong lab, client tạo **600 TCP handshakes/s**, nhưng process chỉ `accept()` được **400/s**, một queue ban đầu rỗng có capacity 256. Trong mô hình xấp xỉ liên tục:

```text
Arrival λ = 600 connections/s
Acceptance μ = 400 connections/s
Net queue growth = λ − μ = 200 connections/s

Time to fill 256-slot queue ≈ 256 / 200 = 1,28 s
```

Đây **chỉ là mô hình trực giác**: TCP retransmit/SYN cookies, multiple worker/listener, kernel admission, connection churn, bursting và scheduling làm hệ thực khác. Nếu `μ < λ` duy trì lâu, tăng backlog từ 256 lên 4096 chỉ **kéo dài** thời gian đầy từ ~1,28 s thành ~20,48 s; không giải quyết tốc độ xử lý thiếu. Cần tăng khả năng accept/giảm arrival hoặc kiến trúc điều tiết/cân bằng tải.

### 18.2. Active sockets phụ thuộc connection lifetime

Trong trạng thái ổn định, Little's law có thể dùng xấp xỉ:

```text
Average concurrent connections ≈
    successful connection arrivals per second × average connection lifetime

Ví dụ: 100 connections/s × 30 s = 3.000 active connections
```

Đây là **connection concurrency**, không phải accept queue occupancy. Nếu một connection HTTP/2 multiplex nhiều requests, số HTTP requests/s khác connections/s; nếu proxy tạo nhiều upstream connections, FD count ở mỗi process khác nhau. Cần ước lượng **FD/socket memory trên từng process, file/log overhead, idle keep-alive, DB pool và spike**, không lấy 3.000 làm mức `somaxconn` bắt buộc.

### 18.3. Backlog lớn có thể tăng tail latency khi app không xử lý kịp

Accept queue lớn cho phép nhiều TCP handshakes chờ application accept, nhưng nếu queue tồn tại lâu và app workers không đủ, các request có thể **đợi lâu rồi hết hạn TLS/HTTP**. Đó là một dạng queueing/backpressure ở tầng accept. SLO không chỉ là “ít ECONNREFUSED” mà còn gồm **TCP connect success, accept-to-first-byte, TLS/HTTP p95/p99, memory/FD và fairness**.

Nếu app đã có scheduler/pool queue rất lớn sau accept, tăng kernel backlog có thể làm overload dồn sâu hơn. Cần đo **accept rate, request processing rate, worker occupancy, queue wait time, retry storm**, rồi chọn biện pháp theo kiến trúc.



## 19. Case study A — Accept queue đầy vì ứng dụng không `accept()` kịp

**Bối cảnh giả lập:** API `192.0.2.10:443` trước đó hoạt động ổn, nhưng lúc traffic tăng một số client mới TCP connect chậm hoặc TLS timeout; các connection keep-alive cũ vẫn trả lời. Một nhóm muốn tăng `somaxconn` lên 65535.

### 19.1. Dữ liệu cùng cửa sổ 09:00–09:05

```text
09:00:01  ss -lntp sport=:443   LISTEN Recv-Q=8   Send-Q=256 PID=2101
09:00:10  ss -lntp sport=:443   LISTEN Recv-Q=250 Send-Q=256 PID=2101
09:00:11  TcpExtListenOverflows delta +130; ListenDrops delta +130
09:00:11  app instrumentation: accept loop lag tăng, CPU core worker 100%
09:00:12  client SYN/SYN-ACK; ACK retransmission pattern theo kernel
09:00:13  existing HTTP keep-alive request vẫn có một phần thành công
```

Đây là các số mô phỏng. Quan sát `Recv-Q` sát `Send-Q` và overflow delta tăng khi lỗi mới xuất hiện hỗ trợ giả thuyết **accept queue saturation**. Tuy nhiên lý do app accept chậm vẫn cần chứng minh: CPU, GC, lock, thread pool, I/O blocking, FD limit hoặc `SO_REUSEPORT` imbalance.

### 19.2. Phép phân biệt

- `/proc/2101/limits` còn nhiều headroom và `accept4()` không báo EMFILE → không ưu tiên FD exhaustion.
- Worker event loop bị block bởi một tác vụ synchronous, accept rate tụt trong 30 giây → giải thích tốc độ `μ` thấp hơn `λ`.
- TCP capture + counter khớp flow/thời gian, nhưng không kết luận mọi timeout do overflow nếu path có firewall drops riêng.

### 19.3. Hướng xử lý

Nhóm ứng dụng cần xem event loop blocking, số worker và cơ chế backpressure/connection admission; nhóm mạng có thể xem phân phối traffic/LB. Tăng backlog là **capacity buffer hỗ trợ burst ngắn**, không sửa được worker không tiêu thụ queue. Không nâng đồng thời backlog, FD và worker rồi không biết thay đổi nào tạo khác biệt.

**Hậu kiểm:** kết nối mới tốt dưới tải hợp lệ, queue không giữ gần trần kéo dài, overflow delta thấp theo tiêu chí, TLS/HTTP p95 đáp ứng SLO, CPU/memory và những nguồn cũ ổn.

## 20. Case study B — SYN pressure và SYN cookies, accept queue không đầy

**Bối cảnh:** gateway thấy tăng SYN tới một service, nhưng `ss -lntp` báo LISTEN Recv-Q thấp và FD app không tăng; nhiều client báo timeout.

```text
09:20 SYN rate: tăng mạnh qua L4 firewall
ss -lntp :443: Recv-Q=2 Send-Q=512
ss state syn-recv: count thay đổi; không phản ánh đầy đủ SYN cookies
TcpExtSyncookiesSent: delta tăng nhanh
Server packet capture: nhiều SYN, nhiều SYN-ACK,
  một phần không thấy final ACK hợp lệ
Application accept rate: gần baseline
```

**Điều đã biết:** traffic/hành vi handshake trước accept bị áp lực; SYN cookies đang được dùng theo cơ chế kernel. **Điều chưa biết:** burst của client hợp lệ, NAT/source, packet loss chiều về, SYN flood, SYN-ACK filter hay do ISP. Một counter SyncookiesSent tăng **không tự chứng minh tấn công**, và việc Recv-Q thấp không phủ nhận SYN request pressure.

**Phép thử tiếp:** so nguồn/đích, rate/unique 5-tuple, SYN-ACK/ACK chiều về tại firewall/server, TCP retransmission và security logs theo quyền. Kiểm `net.ipv4.tcp_max_syn_backlog` và `tcp_syncookies` chỉ để hiểu cơ chế; không tắt cookies, thay `tcp_abort_on_overflow` hoặc chặn cả dải client mà không có bằng chứng/policy.

**Kết luận mẫu:** “Handshake/SYN pressure xảy ra trước accept queue; chưa chứng minh overload do FD hoặc một SYN flood chủ ý.” Hậu kiểm gồm success rate TCP connect của nguồn hợp lệ và an toàn trước traffic bất thường.

## 21. Case study C — Process chạm `RLIMIT_NOFILE`, `accept4()` trả `EMFILE`

**Bối cảnh giả lập:** Nginx/API proxy có nhiều inbound keep-alive connections; log `accept4() failed (24: Too many open files)` trong giờ cao điểm, những clients mới bị từ chối/chờ.

| Bằng chứng | Ví dụ giả lập |
|---|---|
| `/proc/3400/limits` | Max open files soft=1024, hard=4096 |
| `ls /proc/3400/fd \| wc -l` | ~1015 entries ở cùng thời điểm |
| Log process PID 3400 | `accept4() = -1 EMFILE` |
| `ss -lntp` | Listener còn tồn tại, Recv-Q có thể tăng khi app không accept |
| CPU | 40% (không giải thích trực tiếp EMFILE) |
| `/proc/sys/fs/file-nr` | Host file table còn dư nhiều |

### 21.1. Phân tích

`EMFILE` là **giới hạn FD cấp process**, không phải `somaxconn`. Khi accept không thể cấp FD mới, application có thể ngừng tiêu thụ accept queue; sau đó queue đầy, khiến client thấy timeout dù nguyên nhân **bắt đầu từ FD exhaustion**. Mối quan hệ có thể là:

```text
FD tăng tới soft limit
       |
accept4() -> EMFILE
       |
accept loop không tiến triển / không tạo FD mới
       |
Recv-Q tăng, ListenOverflow có thể tăng
       |
client mới connect/TLS timeout
```

Tăng backlog một mình chỉ kéo dài thời gian chờ; không khiến `accept4()` cấp được FD khi process hết slot.

### 21.2. Điều cần làm trước khi đề xuất tăng FD limit

Phân loại **FD nào đang chiếm**: accepted client sockets, outbound DB/Redis sockets, files/logs, pipes/eventfd, sockets `CLOSE_WAIT`. Nếu số socket/FD phù hợp thiết kế (ví dụ 900 long-lived clients và mỗi client một socket) thì owner có thể đánh giá `LimitNOFILE`, worker model, memory/socket capacity để tăng giới hạn có kiểm soát. Nếu có leak, tăng limit có thể làm leak kéo dài tới mức tốn memory nghiêm trọng hơn.

**Hậu kiểm:** process mới thực sự có limit cần thiết, PID không thay bất ngờ, `EMFILE` ngừng, FD headroom ổn dưới tải, app/TLS/HTTP đáp ứng, memory không suy giảm. Không chỉ xem `ulimit -n` trong shell người quản trị.

## 22. Case study D — `CLOSE_WAIT` tích tụ do ứng dụng không đóng socket

**Bối cảnh:** dịch vụ có pool outbound HTTPS/DB nhưng tài nguyên tăng theo giờ. `/proc/PID/fd` từ 400 lên 5.000 trong vài giờ; `ss` thấy `CLOSE_WAIT` nhiều tới upstream port. Tăng `nofile` khiến service chạy thêm vài giờ rồi lỗi lại.

### 22.1. Bằng chứng phân biệt

```text
T=08:00   PID=2101  FD=400   CLOSE_WAIT(local client->upstream)=20
T=10:00   PID=2101  FD=1900  CLOSE_WAIT=1500
T=12:00   PID=2101  FD=4900  CLOSE_WAIT=4500

App logs:
  peer upstream đã đóng sau request (FIN tới client)
  application không close outbound socket ở error path
FD limit:
  soft=5000; sau đó open()/socket() báo EMFILE
```

`CLOSE_WAIT` nghĩa local TCP đã **nhận FIN từ peer** nhưng local app chưa đóng socket; nhiều entry gắn với cùng PID và ngày càng tăng là dấu hiệu mạnh về **lifecycle/cleanup bug**. Không khẳng định từ một snapshot vì vài connection CLOSE_WAIT trong ngắn hạn là bình thường.

### 22.2. Không sửa bằng `tcp_fin_timeout` hay dọn TIME_WAIT

`CLOSE_WAIT` chờ **application close()**, không đơn giản do `tcp_fin_timeout` dành cho trường hợp khác. Đổi `tcp_fin_timeout` hoặc `tcp_tw_reuse` không sửa việc app bỏ sót `close()`. Phân tích code path xử lý exception/timeout, connection pool disposal, use-after-close và app logs; một số sockets có thể share FD/process hay thuộc sidecar nên phải ghép đúng PID.

**Hậu kiểm:** sau sửa code có test, số CLOSE_WAIT/FD không tăng không giới hạn qua nhiều chu kỳ tải; outbound requests thành công, inbound accept không còn EMFILE; không tăng file limit như biện pháp duy nhất.



## 23. Case study E — Global `ENFILE`: nhiều process bị ảnh hưởng cùng lúc

**Bối cảnh mô phỏng:** một Linux host chạy nhiều dịch vụ và agent; trong một cửa sổ ngắn, cả API và một daemon không liên quan báo lỗi mở file. Một kỹ sư tăng `LimitNOFILE` chỉ cho API nhưng vấn đề không giảm.

```text
API PID 2101:       open("/path/log") -> ENFILE
Agent PID 4002:     socket(...)      -> ENFILE
API FD count:       600 / soft limit 8192
Agent FD count:     220 / soft limit 4096
/proc/sys/fs/file-nr: allocated file handles gần trần fs.file-max
Kernel log:         file table / allocation pressure khớp thời điểm
```

**Phân biệt:** `ENFILE` liên quan giới hạn cấp hệ thống đối với file objects; `EMFILE` liên quan FD table/limit từng process. Khi nhiều process độc lập cùng báo ENFILE và global accounting gần trần, giả thuyết host-wide resource exhaustion mạnh hơn một API riêng thiếu FD.

**Giới hạn:** số liệu `file-nr` còn chịu kernel accounting, `fs.file-max` và memory availability; thiếu file handles có thể đi cùng memory/cgroup pressure và những resource limits khác. Không sửa `fs.file-max` ngay khi chưa xác định **process/file object growth source**, có thể do leak ở một daemon khác, eBPF/sidecar hoặc workload tăng hợp lệ.

**Hậu kiểm:** lỗi ENFILE ngừng trong tất cả process liên quan, file table có headroom, memory và workloads ổn định qua peak. Chỉ tăng soft limit của API không giải quyết nguyên nhân toàn host.

## 24. Case study F — Nhiều `TIME_WAIT` và outbound port exhaustion, không phải EMFILE

**Bối cảnh:** service A mở TCP mới tới một backend `198.51.100.20:443` cho từng request, không reuse keep-alive. Sau giờ cao điểm, số TIME_WAIT của source A tăng; outbound `connect()` báo `EADDRNOTAVAIL`, còn inbound listener Recv-Q thấp và FD A chưa chạm soft limit.

| Quan sát mô phỏng | Kết quả |
|---|---|
| Error syscall | `connect() -> EADDRNOTAVAIL` |
| Inbound LISTEN | `Recv-Q=0 Send-Q=512` |
| FD A | `1200 / soft limit 8192` |
| Outbound state | `TIME_WAIT` rất nhiều tới cùng backend IP:port |
| Source port range | Có hạn; cần đọc `ip_local_port_range` thực |
| NAT gateway | Có thể cũng bị áp lực mapping/port |

**Phân tích:** vấn đề là **port allocation/reuse cho outbound tuple**, không phải accept backlog. TIME_WAIT có thể là tài nguyên kernel sau close, không giữ một process FD cho mỗi entry. Đếm `ss -s` “100.000 TCP” rồi đề xuất tăng `nofile` là sai tầng.

**Hướng xử lý:** điều tra connection pooling, HTTP keep-alive/HTTP2 multiplexing, số destination tuples/source IPs, NAT capacity, retry storm và chính sách timeout; sau đó chỉnh theo kiến trúc. Không bật `tcp_tw_reuse`, giảm TIME_WAIT hoặc mở rộng ephemeral range trên production tùy tiện — các biện pháp đó có rủi ro và còn phụ thuộc kernel/path/NAT.

**Hậu kiểm:** outbound requests thành công qua peak, EADDRNOTAVAIL không tăng, pool reuse hoạt động, memory/socket state ổn, không ảnh hưởng traffic khác.

## 25. Case study G — Conntrack gateway đầy nhưng server `ss` trống

**Bối cảnh:** client ở Internet gửi SYN tới API sau NAT/firewall F. Người dùng thấy TCP connect timeout, nhưng server chỉ có vài TCP connections và accept queue rỗng.

```text
Client:     SYN to public VIP 203.0.113.25:443; no SYN-ACK
Firewall F: nf_conntrack_count gần nf_conntrack_max,
            log "table full, dropping packet" (ví dụ minh họa)
Server:     không nhìn thấy SYN đó trong capture ingress
ss -lntp:   API LISTEN Recv-Q=0 Send-Q=512
FD API:     còn nhiều headroom
```

**Giải thích:** packet bị từ chối/drop **trước khi tới Linux listener**, có bằng chứng khớp conntrack/firewall. Tăng `net.core.somaxconn` trên API **không thay đổi** conntrack capacity của F. Cần nhóm sở hữu firewall kiểm traffic abnormal, session aging, NAT mapping, SYN policy, phần cứng/offload và cgroup/zone đúng; không xóa toàn bảng conntrack vì có thể phá các connection hợp lệ.

**Hậu kiểm:** client TCP connect đến được server, F counters/error logs ổn, CPU/memory và các kết nối NAT hợp lệ tiếp tục; luôn ghi liệu count/max là **của đúng firewall/namespace** chứ không phải một Linux host khác.

## 26. Case study H — Đọc sai namespace/process và `SO_REUSEPORT` imbalance

**Bối cảnh mô phỏng:** public `api.lab.test:443` được terminate tại proxy trên host H, rồi proxy chuyển vào container A port8080. Có nhiều worker process cùng bind `SO_REUSEPORT` ở container A. Một worker bị block/FD gần trần trong khi các worker khác rảnh.

### 26.1. Vì sao một snapshot `ss` trên host đánh lừa?

```text
External Client -> Host H:443 -> Reverse proxy P -> Container A:8080

Host ss -lntp :443:
  proxy P LISTEN Recv-Q=0 Send-Q=1024

Container A namespace, service port8080:
  worker 1 LISTEN Recv-Q=250 Send-Q=256  CPU=100% FD near limit
  worker 2 LISTEN Recv-Q=0   Send-Q=256  CPU=20%  FD headroom
  worker 3 LISTEN Recv-Q=1   Send-Q=256  CPU=15%  FD headroom
```

Một `ss` từ host chỉ chứng minh **frontend listener** đang tiếp nhận tốt; backend có thể quá tải. Với `SO_REUSEPORT`, kernel có thể phân phối connections giữa nhiều listener, nhưng load balancing phụ thuộc implementation và workload; nếu một worker bị kẹt, queue của worker đó có thể đầy trong khi các worker khác còn chỗ.

### 26.2. Phép thử

- Lấy đúng **host PID/container PID/namespace**, local port8080 và từng worker socket; không chọn ngẫu nhiên một PID.
- So `Recv-Q/Send-Q` từng listener, FD/limits từng worker, CPU/event-loop lag, số successful accepts và log proxy upstream.
- Capture đúng **proxy→backend connection**, không chỉ TCP client→proxy đã thành công.
- Kiểm load distribution, worker scheduling, config `SO_REUSEPORT` và LB health theo owner.

**Hậu kiểm:** các worker accept đều trong tải bình thường, proxy upstream errors giảm, client TCP/TLS/HTTP đi hết đường, các nguồn IPv4/IPv6 nếu được hỗ trợ không suy giảm.

## 27. Sơ đồ quyết định: backlog, FD hay socket resource?

```mermaid
flowchart TD
    A["Client mới connect timeout/refused hoặc HTTP chậm"] --> B["Chốt FQDN/IP, nguồn, 5-tuple, thời gian, proxy/LB"]
    B --> C{"SYN tới Linux listener không?"}
    C -->|"Không"| D["Kiểm DNS, route, firewall/NAT/conntrack, LB"]
    C -->|"Có"| E["Kiểm SYN-ACK/ACK, LISTEN Recv-Q/Send-Q, TcpExt counters"]
    E --> F{"Accept queue sát trần, ListenOverflow tăng?"}
    F -->|"Có"| G["Xem accept rate/worker, CPU, EMFILE, reuseport"]
    F -->|"Không"| H{"SYN-RECV/SyncookiesSent tăng?"}
    H -->|"Có"| I["Xem SYN pressure, packet loss, handshake path, security"]
    H -->|"Không"| J["Xem process logs và thời điểm TLS/HTTP"]
    G --> K{"App log EMFILE?"}
    K -->|"Có"| L["/proc/PID/fd, RLIMIT_NOFILE, CLOSE_WAIT, leak"]
    K -->|"Không"| M["Worker/event-loop/backpressure, app queues"]
    J --> N{"App outbound connect EADDRNOTAVAIL?"}
    N -->|"Có"| O["Ephemeral ports, TIME_WAIT, NAT, connection pool"]
    N -->|"Không"| P["Backend/HTTP/TLS, CPU/memory, ENFILE/ENOBUFS"]
    D --> Q["Ghi bằng chứng và giả thuyết còn mở"]
    I --> Q
    L --> Q
    M --> Q
    O --> Q
    P --> Q
    Q --> R["Change có owner/rollback, kiểm lại TCP/TLS/HTTP và tài nguyên"]
```

**Ghi nhớ:** sơ đồ phân loại **tầng và phép đo tiếp theo**, không tự động chứng minh root cause. Một sự cố có thể bắt đầu từ FD leak rồi dẫn tới accept queue overflow; một sự cố khác do conntrack table đầy ở firewall dù server không có queue. Kết luận cần bám **chuỗi nhân quả theo thời gian**.

### 27.1. Biểu mẫu giả thuyết tối thiểu

| Điều đang thấy | Điều cần đo thêm | Không nên sửa ngay |
|---|---|---|
| `Recv-Q≈Send-Q` | ListenOverflow delta, accept rate, worker CPU, app EMFILE | Tăng `somaxconn` mọi host |
| `SYN-RECV` nhiều | SYN-ACK/ACK path, SyncookiesSent, source validity | Tắt SYN cookies |
| FD gần soft limit | FD categories, lifecycle, close waits, app syscall error | Tăng limit 100x rồi bỏ qua leak |
| `TIME_WAIT` nhiều | Outbound 4-tuple, connect errors, local port availability | Hạ TIME_WAIT kernel tùy tiện |
| `ss -s` TCP total lớn | Phân state/PID/ns, traffic model, memory | Kết luận tất cả là app FDs |
| TLS/HTTP timeout sau TCP OK | App/proxy workers, backend pool, PMTU và queue | Đổi listen backlog trước |



## 28. Bài luyện tập kèm đáp án

**Bài 1.** `ss -lnt` trên Linux hiển thị `LISTEN Recv-Q=120 Send-Q=128`. Hai số có phải 120 byte nhận và 128 byte gửi không?

*Đáp án:* Không. Với TCP **LISTEN**, Recv-Q thường là số connected sockets đang chờ `accept()`; Send-Q là giới hạn accept backlog hiệu lực. Cần nhiều mẫu và `ListenOverflows` delta để biết queue có thực sự đầy trong cửa sổ lỗi hay không.

**Bài 2.** Service gọi `listen(fd, 4096)` nhưng `somaxconn` hiện chỉ 512. Có thể nói kernel chắc chắn dùng accept backlog 4096?

*Đáp án:* Không. Linux giới hạn yêu cầu `listen(backlog)` theo `somaxconn` và các quy tắc implementation. Đọc `ss -lnt` của đúng listener để kiểm giới hạn hiệu lực, không suy chỉ từ app config.

**Bài 3.** Vì sao SYN backlog và accept queue không giống nhau?

*Đáp án:* SYN backlog liên quan request/handshake chưa hoàn tất; accept queue chứa kết nối đã hoàn tất đang chờ app accept. Trên Linux hiện đại, `listen(backlog)` chủ yếu chi phối accept queue; `tcp_max_syn_backlog` và SYN cookies thuộc xử lý request trước đó.

**Bài 4.** `ss -nt state syn-recv` có 2.000 entries nhưng LISTEN Recv-Q=0. Có khẳng định app đã accept 2.000 kết nối không?

*Đáp án:* Không. SYN-RECV là giai đoạn handshake/request state trước app accept. Số này có thể do burst hợp lệ, packet loss hoặc hành vi bất thường; cần SYN/SYN-ACK/ACK capture, SYN cookie counters và traffic sources.

**Bài 5.** `TcpExtSyncookiesSent` tăng rất nhanh. Kết luận “đang bị SYN flood có chủ đích” đã đủ chưa?

*Đáp án:* Chưa. Counter hỗ trợ **SYN queue pressure/fallback**, không xác minh mục đích của traffic. Cần nguồn/packet rate/behavior, ACK completion, firewall logs và baseline theo thời gian.

**Bài 6.** `TcpExtListenOverflows` tăng cùng LISTEN Recv-Q sát Send-Q. Có nghĩa mọi client failure đều do server backlog không?

*Đáp án:* Không. Có bằng chứng accept queue pressure trong cửa sổ; vẫn phải ghép đúng backend, PID/namespace/flow và loại trừ những failures ở DNS/firewall/TLS. Một counter host có thể tổng hợp nhiều listeners.

**Bài 7.** Vì sao `Recv-Q=0` khi lấy mẫu không chứng minh không từng đầy queue?

*Đáp án:* Queue có thể đầy rồi được drain trong một burst ngắn giữa hai lần lấy mẫu. Đọc time series, kernel overflow/drops counters, app accept latency và client timeline.

**Bài 8.** Shell của kỹ sư báo `ulimit -Sn=1024`; API systemd PID có `Max open files soft=65536`. Giới hạn nào quan trọng khi API accept?

*Đáp án:* Soft limit của **process API đang chạy**, theo `/proc/PID/limits`; giá trị shell không đại diện cho process ấy nếu chúng khởi chạy qua các cơ chế khác.

**Bài 9.** `EMFILE` và `ENFILE` khác nhau thế nào?

*Đáp án:* `EMFILE` thường là **per-process FD limit**; `ENFILE` thường liên quan **system-wide file handles/file table exhaustion**. Kiểm syscall error, PID FD/limits và host `file-nr`/`fs.file-max` tương ứng.

**Bài 10.** Process có 980 FD và soft `RLIMIT_NOFILE`=1024. Có thể chắc rằng còn đúng 44 client được accept?

*Đáp án:* Không. Headroom snapshot khoảng 44 FD nhưng app còn mở log, pipes, upstream sockets, timerfd; một client có thể dùng tài nguyên khác, và nhiều FD có thể thay đổi giữa hai mẫu.

**Bài 11.** `lsof -nP -p PID | wc -l` có bằng chính xác số FD đánh số của PID không?

*Đáp án:* Không. Output lsof còn có record như `cwd`, `rtd`, `mem`; quyền, số socket/FD thay đổi theo thời gian. Dùng `/proc/PID/fd` để lấy snapshot các entry FD thực và đối chiếu lsof để phân loại.

**Bài 12.** `accept4()` báo `EMFILE`, sau đó LISTEN Recv-Q tăng và client timeout. Lỗi xuất phát từ đâu?

*Đáp án:* Có thể **FD exhaustion làm accept loop không cấp được FD mới**, khiến hàng đợi chờ accept tăng và overflow. Tăng backlog không sửa `EMFILE`; cần phân loại FD, leaks và limit/capacity phù hợp.

**Bài 13.** Vì sao `CLOSE_WAIT` tăng dần nhiều giờ ở một process đáng nghi?

*Đáp án:* Peer đã gửi FIN, nhưng local app chưa gọi `close()` tương ứng; tích tụ dài và FD tăng gợi ý lifecycle/cleanup bug. Cần xem owner socket và error path; một ít CLOSE_WAIT ngắn là bình thường.

**Bài 14.** Có nên thay `tcp_fin_timeout` để chữa `CLOSE_WAIT` leak?

*Đáp án:* Không theo cơ chế trực tiếp. CLOSE_WAIT đang chờ **application close()**, không phải TCP timewait timeout. Cần sửa cleanup code/pool và hậu kiểm FD.

**Bài 15.** `ss -s` có 50.000 `TIME_WAIT`, nhưng API đang dùng 700 FD / limit 8192. Có khẳng định API đã dùng 50.000 FD không?

*Đáp án:* Không. TIME_WAIT objects có thể tồn tại trong kernel **sau khi FD đóng**; `ss -s` cũng có thể tổng hợp sockets từ các process/flows khác. Ghi scope/tuple trước khi suy.

**Bài 16.** Outbound `connect()` báo `EADDRNOTAVAIL` tới một backend, inbound LISTEN Recv-Q vẫn 0. Giả thuyết ưu tiên?

*Đáp án:* Cấp nguồn địa chỉ/ephemeral port/tuple hoặc NAT port mapping bị giới hạn; đọc local port range, source IP, connection pooling, TIME_WAIT và gateway NAT. Không mặc định hết `somaxconn`.

**Bài 17.** Một service chạy 6 workers, mỗi worker có FD và socket khác nhau. Vì sao không chỉ đọc `MainPID`?

*Đáp án:* `MainPID` có thể là master, ít FD; worker mới là process sở hữu accepted connections hoặc listener. Cần map roles/PIDs và giới hạn **từng process**, kể cả listener `SO_REUSEPORT`.

**Bài 18.** Một SYN đến firewall nhưng không tới server, conntrack gateway báo đầy. Tăng `tcp_max_syn_backlog` ở server có giúp flow này không?

*Đáp án:* Không. Gói chưa đến server TCP stack; phải điều tra conntrack/drop ở firewall/NAT theo owner và traffic source/zone.

**Bài 19.** App nhận 600 kết nối mới/s nhưng chỉ accept được 400/s, queue capacity 256 và ban đầu rỗng. Tính thời gian đầy trong mô hình đơn giản.

*Đáp án:* Net growth=200 kết nối/s; `256 / 200 = 1,28 s`. Thực tế còn bursts, SYN cookies, multiple workers, kernel policy và kết nối đóng; chỉ dùng để minh họa vì sao tăng backlog không đủ khi tải duy trì vượt service rate.

**Bài 20.** Process giữ trung bình 100 TCP connections mới mỗi giây, lifetime 30 s. Concurrency xấp xỉ theo Little's law?

*Đáp án:* `100 × 30 = 3.000` active connections, nếu mô hình ổn định và mỗi connection có lifetime tương ứng. Đó không phải số slot accept backlog phải đặt; mỗi process/worker có thể giữ số FD khác.

**Bài 21.** `net.core.netdev_max_backlog` tăng có giúp chắc chắn hết accept overflow?

*Đáp án:* Không. Netdev input backlog thuộc xử lý packet trước TCP; accept backlog thuộc socket listener. Chỉ xem/thay đúng cơ chế có chứng cứ.

**Bài 22.** Client TCP connect thành công và HTTP 503 từ proxy, backend LISTEN Recv-Q=0. Đã loại trừ thiếu FD chưa?

*Đáp án:* Chưa. Proxy upstream có thể `EMFILE`, ephemeral port exhaustion hoặc worker pool quá tải; backend có thể không nhận request. Phải kiểm **cả client→proxy và proxy→backend**.

**Bài 23.** Một Linux service có 15.000 `ESTABLISHED` sockets và FD usage cao. Có thể coi đó là leak?

*Đáp án:* Không ngay. Có thể là long-lived WebSocket/keep-alive theo thiết kế. Cần thời gian sống, request rate, owner/process, close behavior, memory và headroom; một leak thường thể hiện FD tăng không tương xứng với hoạt động và không hồi phục.

**Bài 24.** Kernel `file-nr` giá trị thứ hai bằng 0. Có nghĩa mọi FD đều đã được cấp kín hết không?

*Đáp án:* Không. Giá trị thứ hai là allocated-but-unused file handles theo accounting truyền thống và trên nhiều kernel hiện đại thường luôn 0. Cần hiểu cả ba cột và limit/current load, không nhầm với số slot FD trống.

**Bài 25.** Sau thay đổi `LimitNOFILE` cho service, `systemctl show` báo 65536 nhưng `/proc/PID/limits` process vẫn 1024. Có thể đóng ticket?

*Đáp án:* Chưa. Process đang chạy có giới hạn thực 1024, có thể chưa được recreate, runtime override hoặc đang đọc sai PID. Chủ quản trị phải xác nhận rollout, process identity và hậu kiểm accept/FD dưới tải trước khi hoàn tất.




## 29. Mẫu biên bản sự cố backlog/FD/socket

### 29.1. Phiếu thu thập bằng chứng

| Trường | Ví dụ điền (toàn bộ số liệu giả lập) |
|---|---|
| Ticket và thời gian | INC-LINUX-009, 2026-12-08T09:00:00+07:00 → 09:10 |
| Đơn vị chịu trách nhiệm | API Platform, Linux Operations, Network team |
| Triệu chứng | Kết nối TCP mới tới API đôi lúc timeout, keep-alive cũ vẫn chạy |
| Phạm vi | C1/C2 qua LB A; frontend B không gặp lỗi |
| FQDN/IP/port | `api.lab.test` → VIP `192.0.2.10:443/TCP` |
| Đường TCP | Client → LB frontend → API container port8080 |
| Client lỗi ở bước nào | TCP client→LB OK; proxy→backend connect có retry/timeouts |
| Backend host/namespace | Host H1, container namespace A, worker PID 2101 |
| Listener ở backend | `0.0.0.0:8080 LISTEN`, `Recv-Q=250 Send-Q=256` |
| Kernel counters | `TcpExtListenOverflows` delta +130 trong 10 s (scope namespace đã ghi) |
| Process FD | 1015 FD, soft nofile 1024, hard nofile 4096 |
| App syscall/log | `accept4() = -1 EMFILE` cùng cửa sổ |
| TCP states | Nhiều ESTABLISHED đã accept; CLOSE_WAIT tăng nhẹ/chưa rõ |
| CPU/memory | CPU 50%, không OOM; cần đối chiếu backlog accept loop |
| SYN/SYN-ACK/ACK | Capture có handshake backend, hiện tượng retransmit khi queue pressure |
| DNS/routing/firewall | Không phát hiện drop khớp flow trước backend trong cửa sổ |
| Giả thuyết mạnh | FD exhaustion làm worker không accept kịp, accept queue tiến tới trần |
| Điều chưa chứng minh | FD tăng do leak hay lượng keep-alive hợp lệ; các worker khác thế nào |
| Thay đổi cần đánh giá | Phân loại FD, xử lý cleanup/connection pool; LimitNOFILE khi sizing hợp lý |
| Change/rollback | ID/phê duyệt của owner; lưu baseline và điều kiện rollback |
| Hậu kiểm | Không còn EMFILE; FD headroom, accept Q/overflow ổn; TCP/TLS/HTTP p95 tốt |
| Những nguồn khác | Kiểm IPv4/IPv6 và LB backends khác nếu thiết kế yêu cầu |

**Đây là ví dụ giáo dục, không phải log production.** Không tự ghi `root cause=FD leak` khi mới chỉ biết PID chạm limit; một process hợp lệ có thể cần nhiều FD hơn cấu hình. Nếu thiếu app logs hoặc FD snapshot từ đúng PID, ghi **UNKNOWN** và phép thử còn thiếu thay vì kết luận chắc.

### 29.2. Cách viết kết luận có thể tái kiểm

> Trong cửa sổ 09:00–09:10, backend API worker PID 2101 có 1015 FD so với soft limit 1024, đồng thời log ghi `accept4() -> EMFILE`. Cùng lúc, listener port8080 trong namespace A tăng Recv-Q tới gần Send-Q=256 và kernel ghi thêm ListenOverflows. Client→LB TCP hoạt động nhưng proxy→backend có timeout. Chuỗi dữ liệu hỗ trợ **FD exhaustion của worker làm giảm khả năng accept và khiến hàng đợi kết nối backend bị quá tải**. Cần phân loại nguồn FD tăng để phân biệt traffic hợp lệ và leak, sau đó triển khai biện pháp có owner/rollback; không chỉ tăng backlog kernel.

Nếu chỉ có `Recv-Q=250/256` và chưa có error/log, kết luận đúng hơn là: “Listener đang có accept queue pressure; chưa biết app accept chậm do CPU, FD, worker deadlock hay burst. Cần đo `accept()` rate, `ListenOverflows` delta, process FD và app worker metrics.”

Nếu chỉ có `ss -s` TCP total lớn, **không** gọi đó là “file descriptor đã đầy” khi chưa đọc process limit/FD count.

### 29.3. Kiểm soát thay đổi phù hợp từng nguyên nhân

| Root cause được xác nhận | Lựa chọn có thể cân nhắc theo owner | Điều phải kiểm sau |
|---|---|---|
| Accept loop chậm do blocking/worker starvation | Sửa code, scale worker/replica, backpressure, cân bằng tải | Accept latency, CPU, fairness, TLS/HTTP |
| Burst ngắn hợp lệ vượt accept queue | Tối ưu app acceptance, backlog/somaxconn sizing có kiểm soát | Không tăng tail latency/FD/memory |
| SYN request pressure | Kiểm ACL/SYN policy/traffic source, SYN cookies theo thiết kế | Legitimate TCP success, security protection |
| FD leak trong app | Sửa `close()`/pool disposal, bổ sung lifecycle metrics | FD không tăng mãi qua nhiều peak |
| Legitimate FD concurrency vượt soft limit | Tính capacity, thay per-service limit cùng memory/worker planning | Runtime limit thật, FD headroom, no EMFILE |
| Global ENFILE | Tìm process/object growth, global file table/memory planning | Nhiều process phục hồi, không ENFILE |
| Ephemeral port/tuple exhaustion | Reuse connections, giảm retry storms, NAT/source design | Outbound connect và pool latency |
| Conntrack upstream full | Xem session capacity/aging, traffic/counter, policy at owner device | NAT gateway ổn, không tác động connections hợp lệ |

**Không sửa bằng một “combo” 10 sysctls**: như vậy mất phép đối chứng, có thể tạo vấn đề bảo mật/tài nguyên mới và khó rollback. Mỗi thay đổi phải có một giả thuyết rõ, phạm vi áp dụng và số đo thành công.

### 29.4. Hậu kiểm theo cả giao thức lẫn tài nguyên

Một kết quả `curl` thành công sau restart **không đủ đóng incident**; restart tạm xóa FD/socket state và reset nhiều biểu hiện. Cần kiểm lại khi tải đại diện quay lại (không tự gây stress production ngoài quyền):

1. **TCP:** connection attempts mới thành công, SYN/ACK/RST pattern không bất thường, queue/ListenOverflow delta ổn.
2. **FD:** process/worker thật có headroom, FD không leak theo thời gian, không `EMFILE`/`ENFILE`.
3. **Application:** TLS handshake, HTTP response/request ID, login/transaction thật đáp ứng p95/p99 SLO.
4. **Dependency:** proxy→backend/DB/Redis connections không cạn ephemeral ports hoặc connection pool.
5. **Host:** CPU/memory/socket buffers, kernel counters, cgroup resources và process restarts không bất thường.
6. **Regression:** các nguồn vốn hoạt động, IPv4/IPv6, VLAN/VPN và chính sách truy cập không được phép vẫn đúng theo thiết kế.

Không tạo hàng chục nghìn kết nối thử ngay trên dịch vụ để “chứng minh capacity” nếu chưa có quyền, giới hạn rate, monitoring và tiêu chí dừng.

## 30. Checklist chẩn đoán và thông điệp kết thúc

- [ ] Đã ghi thời gian theo múi giờ, client/source, FQDN/IP thực, port/protocol, VIP/LB/proxy và mức ảnh hưởng.
- [ ] Đã xác nhận lỗi xuất hiện tại **DNS, SYN/TCP connect, TLS hay HTTP**, không gộp tất cả thành “Linux socket lỗi”.
- [ ] Đã vẽ các chặng **client→proxy/LB→backend→dependency** với tuple và namespace riêng.
- [ ] Đã xác định socket listener **đúng host, PID/worker, port và network namespace**.
- [ ] Biết TCP **SYN/request queue** khác **accept queue**; `listen(backlog)` trên Linux hiện đại chủ yếu nói về accept-ready queue.
- [ ] Với LISTEN, hiểu **Recv-Q=current accept queue, Send-Q=effective limit** theo bản Linux/ss đang dùng.
- [ ] Đã so nhiều snapshot Recv-Q/Send-Q trong cửa sổ lỗi thay vì một lần khi tải hết.
- [ ] Đã đo delta `TcpExtListenOverflows`/`ListenDrops` theo cùng host/namespace/time.
- [ ] Đã xét `SYN-RECV`, `SyncookiesSent` và handshake capture khi nghi SYN pressure; không coi một counter là dấu attack.
- [ ] Không nhầm `net.core.netdev_max_backlog` với backlog listener hay `tcp_max_syn_backlog`.
- [ ] Đã đọc **soft/hard RLIMIT_NOFILE của process thật**, không lấy `ulimit -n` từ SSH shell làm bằng chứng.
- [ ] Đã xác định process role và **từng worker** khi ứng dụng multi-process hoặc `SO_REUSEPORT`.
- [ ] Đã đếm FD từ `/proc/PID/fd` đúng PID, ghi snapshot/time và không đếm `lsof` lines mù quáng.
- [ ] Đã phân loại FD thành accepted/outbound sockets, file, pipe, eventfd/epoll và other resources nếu cần.
- [ ] Phân biệt **EMFILE per-process** với **ENFILE system-wide** và `ENOBUFS/ENOMEM`.
- [ ] Đã đọc `fs.file-max`, `fs.nr_open`, `file-nr` khi nghi global FD, và không nhầm file objects với FD entries.
- [ ] Đã phân loại TCP `LISTEN`, `SYN-RECV`, `ESTABLISHED`, `CLOSE-WAIT` và `TIME-WAIT` theo đúng lifecycle.
- [ ] Không coi số `TIME_WAIT` tương đương FD của application; đã kiểm outbound 4-tuple và ephemeral ports khi có `EADDRNOTAVAIL`.
- [ ] Khi `CLOSE_WAIT` tăng, đã xem app close/cleanup path và FD growth, không đổi `tcp_fin_timeout` tùy tiện.
- [ ] Đã kiểm conntrack/firewall, route và TCP packet arrival trước khi quy drop cho backlog server.
- [ ] Đã cân nhắc socket memory, CPU/event loop, worker pool, cgroup memory/pids và application queues.
- [ ] Đã ghép packet capture hai chiều với kernel counters **cùng timestamp** và app syscall/log, không suy từ màu Wireshark.
- [ ] Đã xác định `accept()` rate vs arrival rate; hiểu tăng backlog không sửa được tải dài hạn lớn hơn capacity.
- [ ] Chỉ dùng lệnh đọc và phép thử nhỏ trong quyền; không tạo SYN flood, không xóa conntrack, không restart hay thay sysctl khi chưa có duyệt.
- [ ] Biên bản phân biệt quan sát, giả thuyết, điều chưa đo và nguyên nhân được chứng minh.
- [ ] Change có owner, scope và rollback; hậu kiểm cả TCP/TLS/HTTP, FD/socket state, host resource và nguồn đối chứng.

### Ghi nhớ

**Backlog là hàng đợi chờ ứng dụng accept, FD là giới hạn cấp handle của từng process, số socket là trạng thái kết nối/kernel trên một phạm vi quan sát**. Chúng có thể ảnh hưởng lẫn nhau nhưng **không thể thay thế nhau**. Một process chạm `EMFILE` có thể ngừng accept làm queue đầy; một SYN flood có thể làm request state căng mà app FD vẫn thấp; hàng nghìn TIME_WAIT có thể không chiếm hàng nghìn app FD; conntrack đầy ngoài gateway khiến SYN thậm chí chưa tới server.

Cách điều tra đáng tin cậy là **chốt flow lỗi → xác định đúng listener/PID/namespace → đo Recv-Q/Send-Q và counters delta → đọc RLIMIT_NOFILE/FD count/socket states → đối chiếu SYN/ACK, kernel/app logs và tài nguyên → chỉ thay đổi có chứng cứ, phê duyệt, hậu kiểm TCP/TLS/HTTP cùng nguồn đối chứng**. Tránh tăng mọi giới hạn theo phản xạ; hãy sửa cơ chế khiến hàng đợi không được tiêu thụ hoặc tài nguyên không được giải phóng.

