# Ngân sách file descriptor, socket, connection và bộ đệm

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Bài học này tập trung vào cách lập ngân sách cho **file descriptor, socket, connection và buffer** để ứng dụng có đủ tài nguyên trong điều kiện tải bình thường, tải đỉnh và khi hệ thống phục hồi sau sự cố.

Các tài nguyên này thường liên quan trực tiếp với nhau. Một socket trên Linux được biểu diễn bằng file descriptor trong tiến trình. Một kết nối cơ sở dữ liệu vật lý thường giữ một socket trong suốt vòng đời của nó. Mỗi kết nối hoặc request đồng thời có thể giữ thêm buffer, object và trạng thái xử lý. Vì vậy, tăng số connection có thể đồng thời làm tăng số descriptor, bộ nhớ kernel, bộ nhớ heap/off-heap và tải lên dịch vụ phụ thuộc.

**Ngân sách tài nguyên** là giới hạn sử dụng được thiết kế có chủ đích cho từng loại tài nguyên, kèm phần dự phòng và chính sách khi đạt giới hạn. Mục tiêu không phải tận dụng hết mọi giới hạn hệ điều hành, mà là giữ cho ứng dụng hoạt động ổn định, có khả năng hấp thụ burst hợp lý và thất bại có kiểm soát khi nhu cầu vượt năng lực.

## 1. Phân biệt các loại tài nguyên

### File descriptor

Trên các hệ điều hành Unix-like như Linux, **file descriptor (FD)** là một số nguyên mà tiến trình dùng để tham chiếu đến một đối tượng I/O do kernel quản lý. Đối tượng đó có thể là file thường, thư mục, pipe, thiết bị, socket hoặc một số loại handle khác. Các FD quen thuộc `0`, `1`, `2` lần lượt là standard input, standard output và standard error.

FD là tài nguyên ở cấp tiến trình. Khi ứng dụng mở file hoặc tạo socket, tiến trình nhận một FD; khi đóng đúng cách, FD được trả lại cho hệ điều hành. Nếu ứng dụng liên tục mở mà không đóng, số FD đang mở tăng dần và cuối cùng có thể chạm giới hạn.

Trên Windows, mô hình quản lý I/O chủ yếu dùng **handle** thay vì giao diện FD kiểu Unix. Khái niệm ngân sách và vòng đời vẫn áp dụng, nhưng tên chỉ số, công cụ quan sát và giới hạn hệ điều hành khác nhau. Các lệnh `/proc`, `lsof`, `ulimit` trong bài này là ví dụ dành cho Linux.

### Socket

**Socket** là endpoint giao tiếp, thường dùng cho TCP hoặc UDP. Với TCP, server thường có socket lắng nghe (listening socket); khi client kết nối, server accept và tạo socket kết nối riêng cho client. Phía client cũng có socket riêng. Trên Linux, mỗi socket được tiến trình mở thường chiếm một FD.

Một socket TCP có thể tồn tại trong nhiều trạng thái như `LISTEN`, `ESTABLISHED`, `CLOSE_WAIT`, `FIN_WAIT` hoặc `TIME_WAIT`. Không nên coi mọi socket đang xuất hiện trong bảng trạng thái mạng là một FD đang mở của ứng dụng. Ví dụ, socket ở `TIME_WAIT` thường đã được tiến trình đóng; kernel vẫn duy trì trạng thái TCP trong một khoảng thời gian để xử lý các gói tin đến muộn và tránh nhầm lẫn kết nối, nhưng tiến trình không còn giữ FD đó.

### Connection và connection pool

**Connection** là một phiên kết nối ở tầng giao thức hoặc ứng dụng. Trong dịch vụ Java, một JDBC connection thường đại diện cho một kết nối logic được mượn từ pool; connection vật lý bên dưới thường gắn với một socket TCP đến database. Một connection logic được trả về pool thường không đóng socket vật lý, mà chuyển trạng thái về nhàn rỗi để tái sử dụng.

Do đó cần phân biệt:

- **Connection logic đang được mượn:** số tác vụ hiện dùng connection từ pool.
- **Connection vật lý đang mở:** số kết nối thực tế mà pool duy trì đến database hoặc dịch vụ khác.
- **Socket/FD:** tài nguyên hệ điều hành mà kết nối vật lý có thể đang sử dụng.

Một pool có 20 connection vật lý thường chiếm khoảng 20 socket FD cho đích kết nối đó trên Linux, nhưng tổng FD của tiến trình còn bao gồm inbound socket, log, file, pipe, DNS, telemetry và các thư viện khác. Các giao thức hoặc thư viện cụ thể có thể tạo thêm socket phụ, vì vậy cần đo thực tế.

### Buffer

**Buffer** là vùng nhớ tạm để chứa dữ liệu khi đọc, ghi, mã hóa, giải mã hoặc truyền dữ liệu giữa các thành phần. Buffer có thể nằm trên heap JVM, ở vùng direct/off-heap do JVM quản lý, hoặc trong bộ nhớ kernel dành cho socket và I/O.

Một buffer có thể được cấp phát theo từng request, theo từng connection hoặc lấy từ pool dùng chung. Buffer pooled giúp giảm chi phí cấp phát và thu gom rác, nhưng nếu giữ buffer quá lâu hoặc quên trả lại pool, bộ nhớ khả dụng sẽ giảm dù số request đang hoạt động không cao.

## 2. Vì sao cần lập ngân sách?

Không có giới hạn rõ ràng, tải tăng có thể làm ứng dụng tạo thêm socket, connection, file hoặc buffer cho đến khi hệ điều hành hay dịch vụ phụ thuộc từ chối cấp phát. Các lỗi thường gặp gồm:

- `Too many open files` khi tiến trình chạm giới hạn FD.
- Không tạo được socket hoặc lỗi `EMFILE` (hết FD của tiến trình), `ENFILE` (hết bảng file dùng chung ở cấp hệ thống) trên Linux.
- Không thể bind hoặc tạo kết nối outbound do cạn cổng nguồn khả dụng, giới hạn hệ điều hành hoặc giới hạn mạng.
- Connection pool hết connection, request phải chờ hoặc timeout khi mượn connection.
- Database từ chối kết nối mới vì đạt giới hạn kết nối hoặc không còn năng lực xử lý.
- Bộ nhớ heap/direct/kernel tăng cao do buffer và connection đồng thời; container có thể bị OOM kill.
- Hàng đợi và buffer tích lũy khi producer tạo dữ liệu nhanh hơn consumer xử lý.

Ngân sách giúp trả lời trước các câu hỏi: một instance có thể phục vụ bao nhiêu kết nối đồng thời; mỗi dependency cần bao nhiêu connection; bao nhiêu FD phải dành cho hoạt động nền; buffer tối đa chiếm bao nhiêu bộ nhớ; và ứng dụng sẽ làm gì khi hết chỗ.

## 3. Xác định giới hạn ở từng tầng

### Giới hạn file descriptor trên Linux

Linux có một số giới hạn khác nhau, cần kiểm tra đúng tầng:

| Giới hạn | Phạm vi | Ý nghĩa |
|---|---|---|
| `RLIMIT_NOFILE` soft limit | Tiến trình | Số FD tối đa tiến trình được phép mở theo giới hạn mềm hiện tại; tiến trình có thể bị từ chối mở thêm khi chạm ngưỡng. |
| `RLIMIT_NOFILE` hard limit | Tiến trình | Trần mà tiến trình không đặc quyền có thể nâng soft limit lên. |
| `fs.nr_open` | Kernel | Giới hạn tối đa mà `RLIMIT_NOFILE` của một tiến trình có thể được đặt tới trên Linux. |
| `fs.file-max` | Toàn hệ thống | Giới hạn bảng file handle được cấp phát ở cấp kernel. |

Soft limit thường là giới hạn trực tiếp mà ứng dụng gặp trong lúc chạy. Hard limit và giới hạn kernel có thể ngăn việc nâng soft limit. Tăng một giới hạn không bảo đảm tài nguyên vật lý, bộ nhớ kernel hoặc các giới hạn khác cũng đủ để phục vụ thêm kết nối.

Có thể quan sát giới hạn của tiến trình và hệ thống bằng các lệnh sau:

```bash
# Giới hạn FD của shell hiện tại
ulimit -Sn
ulimit -Hn

# Số FD đang mở của tiến trình JVM
ls /proc/<PID>/fd | wc -l

# Giới hạn file handle toàn hệ thống
cat /proc/sys/fs/file-max
cat /proc/sys/fs/nr_open

# Phân loại file/socket mà tiến trình đang giữ
lsof -nP -p <PID>
```

Các lệnh cần quyền đọc phù hợp. Thay `<PID>` bằng PID của tiến trình cần kiểm tra. `ulimit` trong một shell chỉ cho biết giới hạn của shell và các tiến trình con được kế thừa từ nó; để xác minh ứng dụng đang chạy, hãy kiểm tra `/proc/<PID>/limits` hoặc thông tin tiến trình thực tế.

```bash
grep -i "open files" /proc/<PID>/limits
```

Trong container, cần kiểm tra giới hạn của tiến trình bên trong container. Không nên suy ra giới hạn tiến trình chỉ từ cấu hình tài nguyên CPU hoặc memory của container: quota CPU, memory limit và `RLIMIT_NOFILE` là các cơ chế khác nhau. Cách cấu hình giới hạn FD phụ thuộc container runtime, cấu hình dịch vụ và chính sách triển khai.

### Giới hạn socket và cổng mạng

Socket chịu nhiều giới hạn độc lập:

- Giới hạn FD của tiến trình vì socket TCP/UDP thường chiếm một FD trên Linux.
- Giới hạn socket/bộ nhớ mạng ở kernel và giới hạn tài nguyên của máy/container.
- Dải cổng nguồn ephemeral được hệ điều hành dùng cho kết nối outbound.
- Giới hạn backlog cho kết nối đang chờ accept hoặc chờ hoàn tất bắt tay TCP.
- Giới hạn kết nối của load balancer, proxy, NAT, firewall hoặc dịch vụ đích.

Một tiến trình có thể còn nhiều FD nhưng vẫn không mở thêm được kết nối vì cạn cổng nguồn hoặc bị giới hạn bởi NAT. Ngược lại, còn cổng nguồn không có nghĩa tiến trình còn FD để tạo socket. Cần theo dõi các tầng riêng biệt.

Trên Linux, có thể dùng:

```bash
# Tổng quan socket và trạng thái TCP
ss -s

# Kết nối TCP theo trạng thái, có tiến trình khi đủ quyền
ss -tanp

# Dải cổng nguồn ephemeral
cat /proc/sys/net/ipv4/ip_local_port_range

# Backlog tối đa được kernel chấp nhận cho một số hàng đợi listen
cat /proc/sys/net/core/somaxconn
```

`somaxconn` chỉ là một phần của cơ chế backlog; tham số backlog ứng dụng truyền khi gọi `listen()` và các giới hạn TCP liên quan cũng ảnh hưởng kết quả. Không tăng các tham số kernel một cách máy móc nếu chưa đo được giới hạn nào đang bị chạm.

### Giới hạn connection pool và dịch vụ phụ thuộc

Pool thường có cấu hình tối thiểu và tối đa. `maximumPoolSize` hoặc tên tương đương giới hạn số connection vật lý pool có thể duy trì; số connection đang được mượn phản ánh mức tải hiện tại. Khi tất cả connection đều bận, yêu cầu mới phải chờ tối đa theo thời gian timeout mượn connection hoặc bị từ chối.

Giới hạn pool của ứng dụng phải phù hợp với năng lực database hoặc dịch vụ đích. Ví dụ, nếu có 8 replica và mỗi replica có pool tối đa 30 connection đến cùng một database, riêng nhóm ứng dụng này có thể mở tối đa 240 connection vật lý. Cần cộng thêm connection từ worker, job scheduler, công cụ quản trị, migration, dịch vụ khác và phần dự phòng cho failover.

Đừng chỉ kiểm tra pool ở một instance. Hãy tính tổng trên toàn bộ replica và tất cả nhóm client có thể cùng kết nối tới một dependency. Một cấu hình pool hợp lý trên từng instance vẫn có thể làm database quá tải khi số replica tăng.

## 4. Quy trình lập ngân sách tài nguyên

Một quy trình có thể áp dụng cho FD, socket, connection và buffer gồm sáu bước:

1. **Liệt kê nơi cấp phát:** xác định thành phần nào mở file, tạo socket, mượn connection hoặc cấp buffer; ghi rõ vòng đời và chủ sở hữu.
2. **Đo baseline:** quan sát mức sử dụng khi ứng dụng khởi động, khi tải bình thường và khi các tác vụ nền hoạt động.
3. **Ước lượng tải đỉnh:** dự đoán số request đồng thời, kết nối client, job nền, dependency và kích thước dữ liệu ở điều kiện đỉnh.
4. **Tính phần cố định và phần biến đổi:** tách tài nguyên nền cần luôn có khỏi tài nguyên tăng theo concurrency, traffic hoặc kích thước payload.
5. **Cộng headroom và kiểm tra giới hạn chéo:** giữ chỗ cho burst, rolling deployment, retry, failover và công cụ vận hành; đối chiếu với giới hạn tiến trình, kernel, container và dịch vụ đích.
6. **Đặt ngưỡng và hành vi khi đầy:** cảnh báo trước khi cạn, giới hạn queue, timeout, backpressure hoặc từ chối có kiểm soát; kiểm thử lại bằng tải đại diện.

Ngân sách cần ghi rõ đơn vị, phạm vi và giả định. Ví dụ “tối đa 500 connection” phải nêu đó là mỗi instance hay toàn cụm, connection logic hay vật lý, đến một database hay tổng mọi dependency.

## 5. Lập ngân sách file descriptor

Hãy bắt đầu bằng cách chia FD thành nhóm. Với một dịch vụ Linux, các nhóm phổ biến gồm:

| Nhóm | Ví dụ | Cách ước lượng |
|---|---|---|
| FD nền | stdin/stdout/stderr, log file, file cấu hình, thư viện, pipe | Đo khi ứng dụng khởi động và khi tác vụ nền hoạt động |
| Inbound socket | Listening socket và socket client đã accept | Số listener cộng số kết nối client đồng thời trên mỗi instance |
| Outbound socket | Kết nối HTTP, RPC, cache, database, message broker | Tổng connection vật lý tối đa của các pool và client |
| File/tác vụ | File upload/download, file tạm, file đang xử lý | Số tác vụ đồng thời nhân số file có thể mở cùng lúc mỗi tác vụ |
| Telemetry và vận hành | Log collector, exporter, tracing, health check, pipe nội bộ | Đo thực tế và cộng phần tăng theo cấu hình |
| Dự phòng | Kết nối mới, thao tác deploy, chẩn đoán và biến động ngắn | Phần headroom được xác định từ kiểm thử và chính sách vận hành |

Một mô hình ngân sách đơn giản cho mỗi instance:

\[
FD_{budget} = FD_{base} + FD_{inbound} + FD_{outbound} + FD_{files} + FD_{ops} + FD_{reserve}
\]

Trong đó:

- `FD_base` là số FD nền đo được.
- `FD_inbound` là listener cộng số socket client đồng thời tối đa.
- `FD_outbound` là tổng socket vật lý đến các dependency.
- `FD_files` là FD tăng theo file đang mở bởi tác vụ đồng thời.
- `FD_ops` là FD cho telemetry và công cụ vận hành.
- `FD_reserve` là phần dự phòng được lựa chọn có căn cứ.

Ví dụ minh họa cho một instance:

| Thành phần | Ngân sách FD |
|---|---:|
| FD nền và log | 80 |
| Inbound: 1 listener và tối đa 350 client đồng thời | 351 |
| Outbound: HTTP/RPC | 120 |
| Database pool | 40 |
| Cache và message broker | 30 |
| File tạm và upload/download | 60 |
| Telemetry và công cụ vận hành | 25 |
| Dự phòng | 150 |
| **Tổng ngân sách** | **856** |

Nếu soft limit hiện tại là 1.024 FD, phần ngân sách còn lại theo ví dụ là 168 FD. Khoảng cách này chỉ là dự phòng số học; cần xác minh các giả định về client đồng thời, số file mở mỗi tác vụ và mức tăng của thư viện trong kiểm thử tải. Nếu một request mở đồng thời nhiều file hoặc client connection vượt 350, ngân sách phải được điều chỉnh.

Không nên đặt giới hạn ứng dụng bằng đúng soft limit. Cần chừa khoảng trống cho hoạt động chẩn đoán, log rotation, kết nối mới trong quá trình deploy và các biến động không dự đoán được. Mức dự phòng phù hợp phụ thuộc đặc tính workload và mức độ quan trọng của dịch vụ.

## 6. Lập ngân sách socket và connection

### Tính connection theo mỗi instance và toàn cụm

Với mỗi dependency, ghi nhận số pool, kích thước tối đa, số replica và connection ngoài pool. Công thức tổng quát:

\[
C_{cluster} = \sum_{i=1}^{N} (R_i \times P_i) + C_{other}
\]

Trong đó `R_i` là số replica của nhóm ứng dụng i, `P_i` là số connection vật lý tối đa mỗi replica đến dependency đang xét, và `C_other` là connection từ các client khác như worker, tác vụ quản trị hoặc dịch vụ khác.

Ví dụ: một database có giới hạn 500 connection. Dịch vụ API có 6 replica, pool tối đa 40 mỗi replica; worker có 2 replica, pool tối đa 25 mỗi replica; các client quản trị và dịch vụ khác cần khoảng 60 connection. Nhu cầu tối đa dự kiến:

\[
C_{cluster} = (6 \times 40) + (2 \times 25) + 60 = 350
\]

Nếu dành 50 connection cho failover, migration và hoạt động vận hành, phần còn lại cho tăng trưởng và biến động là 100 connection. Đây là ví dụ lập kế hoạch; cần dùng số liệu connection thực tế và giới hạn hiệu năng của database. Giới hạn `max_connections` là trần số lượng, không chứng minh database có thể xử lý tốt từng ấy truy vấn đồng thời.

Trong rolling deployment, phiên bản cũ và mới có thể cùng chạy trong một khoảng thời gian. Nếu autoscaling tăng replica hoặc hệ thống có hai vùng hoạt động, hãy tính cả số instance có thể tồn tại đồng thời trong tình huống chuyển đổi. Nếu chỉ tính số replica bình thường, tổng connection có thể vượt trần trong lúc deploy hoặc failover.

### Ước lượng pool theo thời gian giữ connection

Định luật Little có thể hỗ trợ ước lượng số connection đồng thời cần thiết:

\[
C_{active} \approx \lambda \times W_{hold}
\]

Trong đó \(\lambda\) là số thao tác cần connection mỗi giây và \(W_{hold}\) là thời gian trung bình một thao tác giữ connection tính bằng giây. Nếu có 300 thao tác/giây, mỗi thao tác giữ connection trung bình 40 ms, số connection đang bận trung bình theo mô hình là:

\[
C_{active} \approx 300 \times 0,04 = 12
\]

Pool cần tính thêm biến động, phân bố thời gian giữ connection, concurrency burst và số thao tác có thể chạy song song. Không nên lấy con số trung bình 12 rồi đặt pool tối đa đúng 12 mà không kiểm thử p95/p99 thời gian giữ connection và tải đỉnh.

Nếu một request thực hiện nhiều truy vấn tuần tự và trả connection về pool giữa các truy vấn, nó có thể không giữ một connection trong toàn bộ thời gian request. Ngược lại, transaction dài hoặc streaming result set có thể giữ connection lâu. Đo thời gian mượn/giữ connection thực tế sẽ đáng tin cậy hơn suy luận từ thời gian xử lý request tổng.

### Phân biệt số connection với số request đồng thời

Không phải mỗi request đều cần một connection database trong toàn bộ vòng đời. Một request có thể chỉ đọc cache, có thể thực hiện nhiều truy vấn tuần tự, hoặc gọi nhiều dependency khác nhau. Hãy đo tỷ lệ request thực sự cần từng pool và thời gian giữ connection. Nếu mọi request đều được phép giữ connection từ đầu đến cuối, pool có thể bị chiếm dù phần lớn thời gian request đang chờ dịch vụ khác.

Đặt timeout lấy connection và giới hạn concurrency phù hợp giúp pool không trở thành hàng đợi vô hạn. Khi pool cạn, cần có metric số borrower đang chờ và thời gian chờ; nếu không, độ trễ tăng có thể bị quy nhầm cho database query.

## 7. Lập ngân sách bộ đệm

Buffer thường là phần khó dự đoán vì kích thước dữ liệu thay đổi theo request và một công việc có thể giữ nhiều bản sao dữ liệu trong các giai đoạn xử lý.

### Tách buffer theo nơi sử dụng

- **Buffer theo connection:** vùng đọc/ghi, TLS, protocol hoặc socket buffer do ứng dụng/thư viện quản lý.
- **Buffer theo request:** payload sau khi đọc, dữ liệu deserialize, nội dung serialize trước khi gửi và các vùng làm việc tạm.
- **Buffer theo queue:** dữ liệu chờ consumer xử lý, có thể gồm payload cùng metadata/object wrapper.
- **Buffer dùng chung:** cache, pool buffer, segment hoặc vùng nhớ tái sử dụng.
- **Buffer phía kernel:** send/receive buffer của socket và bộ nhớ mạng; phần này không nhất thiết xuất hiện trong heap JVM.

### Công thức ước lượng

Một mô hình sơ bộ:

\[
M_{buffer} \approx (N_c \times B_c) + (N_r \times B_r) + (N_q \times B_q) + M_{shared}
\]

Trong đó:

- `N_c`, `N_r`, `N_q` lần lượt là số connection, request và phần tử queue đồng thời.
- `B_c`, `B_r`, `B_q` là dung lượng buffer trung bình hoặc giới hạn tối đa cho từng loại.
- `M_shared` là bộ nhớ dành cho buffer pool và cấu trúc dùng chung.

Nếu một instance có 400 connection và mỗi connection giữ tối đa 32 KiB buffer ứng dụng, riêng nhóm này có thể cần:

\[
400 \times 32\ \text{KiB} = 12.800\ \text{KiB} = 12,5\ \text{MiB}
\]

Nếu 100 request đồng thời giữ tối đa 256 KiB dữ liệu trung gian, nhóm request cần thêm tối đa 25 MiB. Hai khoản này chưa tính object overhead, bản sao payload, TLS, buffer kernel, queue và phần bộ nhớ khác của JVM.

Với queue, nên tính theo cả số phần tử và kích thước dữ liệu. Queue 1.000 phần tử có thể nhỏ nếu mỗi phần tử chỉ vài byte, nhưng có thể chiếm nhiều GB nếu mỗi phần tử giữ payload lớn và object graph phức tạp. Ước lượng bằng kích thước trung bình là hữu ích cho capacity planning; giới hạn an toàn nên dựa trên kích thước tối đa chấp nhận được hoặc cơ chế giới hạn theo byte.

### Tránh tính thiếu bộ nhớ

Một payload có thể đồng thời tồn tại ở nhiều dạng: byte array đầu vào, object sau deserialize, object trung gian, byte array đầu ra và buffer ghi socket. Nếu mỗi giai đoạn tạo bản sao đầy đủ, mức dùng thực tế có thể lớn hơn nhiều lần kích thước payload truyền qua mạng.

Khi lập ngân sách cần kiểm tra:

- Số bản sao payload có thể tồn tại cùng lúc.
- Buffer nằm trên heap hay direct/off-heap.
- Buffer pool giữ lại dung lượng nhàn rỗi tối đa bao nhiêu.
- Một connection có giữ buffer trong thời gian idle hay không.
- Queue lưu toàn bộ payload hay chỉ tham chiếu đến dữ liệu bên ngoài.
- Bộ nhớ kernel cho socket và page cache có được tính trong giới hạn container hay không theo môi trường triển khai.

Với JVM, `-Xmx` chỉ giới hạn heap Java. Direct memory, metaspace, thread stack, code cache, thư viện native và bộ nhớ kernel có thể làm tổng memory của tiến trình/container cao hơn heap. Vì vậy, cần lập ngân sách tổng thể cho container và theo dõi RSS/working set cùng các chỉ số JVM.

## 8. Quản lý vòng đời và thu hồi tài nguyên

Ngân sách chỉ có tác dụng khi tài nguyên được trả lại đúng lúc. Các quy tắc cơ bản gồm:

- Đóng file, stream, socket và selector khi không còn sử dụng.
- Dùng `try-with-resources` cho đối tượng Java triển khai `AutoCloseable`.
- Trả connection về pool trong `finally` hoặc thông qua cơ chế quản lý transaction phù hợp; không đóng connection vật lý theo cách phá vỡ pool.
- Trả buffer về pool đúng một lần; không tiếp tục truy cập buffer sau khi đã release.
- Không giữ tham chiếu đến payload, buffer hoặc connection trong cache/list/map lâu hơn vòng đời cần thiết.
- Đặt giới hạn kích thước và số lượng buffer pool; tránh cache không giới hạn.
- Đảm bảo luồng hủy/cancel request cũng giải phóng tài nguyên như luồng hoàn tất bình thường.

Ví dụ Java đọc file an toàn:

```java
import java.io.IOException;
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

public String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` đảm bảo reader được đóng cả khi đọc thành công lẫn khi có exception. Với socket, stream hoặc channel, cần xác định rõ thành phần nào sở hữu tài nguyên và chịu trách nhiệm đóng để tránh đóng sớm hoặc rò rỉ.

Ví dụ mượn connection từ pool theo kiểu JDBC:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "select id, name from customer where id = ?")) {
    statement.setLong(1, customerId);
    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return resultSet.getString("name");
        }
    }
}
```

Khi dùng connection pool, `close()` trên connection mượn thường trả connection về pool theo hợp đồng của thư viện pool. Cần kiểm tra cách triển khai cụ thể và không giữ connection qua các thao tác không cần truy cập database.

## 9. Timeout, giới hạn tải và backpressure

Các timeout khác nhau bảo vệ những giai đoạn khác nhau:

| Timeout/giới hạn | Mục đích | Nếu thiếu hoặc quá dài |
|---|---|---|
| Connect timeout | Giới hạn thời gian thiết lập kết nối mới | Thread hoặc tác vụ có thể chờ lâu khi mạng/đích lỗi |
| Connection acquisition timeout | Giới hạn thời gian chờ mượn connection từ pool | Request xếp hàng lâu khi pool đã kín |
| Read/write timeout | Giới hạn thời gian chờ dữ liệu từ socket | Kết nối treo có thể giữ FD, buffer và worker |
| Idle timeout | Thu hồi kết nối nhàn rỗi quá lâu theo chính sách | Giữ socket và FD không cần thiết hoặc kết nối stale |
| Request deadline | Giới hạn tổng thời gian một request được phép tồn tại | Công việc hết giá trị vẫn tiếp tục chiếm tài nguyên |
| Queue capacity | Giới hạn số phần tử hoặc byte đang chờ | Queue không giới hạn có thể làm heap/off-heap tăng liên tục |

Timeout nên được phối hợp theo deadline end-to-end. Ví dụ, nếu request có deadline 2 giây, không nên để mỗi lần retry hoặc mỗi dependency tự chờ 2 giây độc lập. Thời gian còn lại cần được truyền xuống các tầng để công việc dừng khi không còn khả năng hoàn thành hữu ích.

**Backpressure** là cơ chế điều tiết producer theo năng lực consumer. Khi queue gần đầy hoặc pool không còn headroom, hệ thống có thể giảm tốc độ nhận, tạm dừng đọc, giới hạn concurrency, trả lỗi retryable hoặc từ chối sớm. **Admission control** quyết định có nhận thêm công việc hay không dựa trên ngân sách hiện tại.

Queue cần có giới hạn theo số phần tử và/hoặc tổng byte. Khi đầy, chọn chính sách rõ ràng: chặn producer trong thời gian hữu hạn, từ chối công việc mới, drop dữ liệu có thể bỏ, hoặc chuyển sang lưu trữ bền vững nếu nghiệp vụ cho phép. Không dùng queue vô hạn để che giấu thiếu năng lực xử lý.

## 10. Theo dõi và cảnh báo

Để phát hiện tài nguyên tiến gần giới hạn, nên có metric theo từng instance và theo toàn cụm:

| Nhóm | Metric nên theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| FD | Số FD đang mở, soft/hard limit, tỷ lệ FD đã dùng, tốc độ tăng FD | Mức dùng tăng liên tục, tiến gần soft limit hoặc không giảm sau khi tải kết thúc |
| Socket | Số socket theo trạng thái, inbound/outbound active, lỗi tạo socket, cổng nguồn sử dụng | `CLOSE_WAIT` tăng kéo dài, kết nối tồn đọng, lỗi bind/connect hoặc cạn cổng nguồn |
| Connection pool | Active, idle, max, pending borrowers, acquisition latency, timeout và leak detection | Pool thường xuyên kín, pending tăng, thời gian mượn connection tăng |
| Buffer | Heap/direct buffer used, pooled/free capacity, queue size/bytes, allocation rate | Buffer giữ lại tăng, queue age kéo dài, allocation tăng hoặc OOM |
| Dịch vụ đích | Tổng connection, connection từ từng client, tỷ lệ query lỗi, latency và giới hạn còn lại | Nhu cầu toàn cụm tiến sát giới hạn hoặc latency tăng khi connection tăng |

Trên Linux, một số lệnh hỗ trợ điều tra:

```bash
# Đếm FD đang mở
find /proc/<PID>/fd -maxdepth 1 -type l | wc -l

# Xem giới hạn FD của tiến trình
grep -i "open files" /proc/<PID>/limits

# Xem socket TCP
ss -tanp

# Phân loại FD theo lệnh lsof
lsof -nP -p <PID>
```

Các lệnh này là công cụ điều tra tại thời điểm chạy, không thay thế metric liên tục. Nên xuất metric vào hệ thống giám sát và đặt cảnh báo dựa trên xu hướng, mức sử dụng kéo dài và ảnh hưởng đến SLO. Không đặt một ngưỡng phần trăm chung cho mọi dịch vụ; mức cảnh báo phải xét đến tốc độ tăng, thời gian cần để scale và lượng headroom tối thiểu.

Tránh tạo nhãn metric có cardinality cao như socket ID, remote port hoặc request ID. Dùng metric tổng hợp theo service, instance, pool và dependency; khi cần tìm kết nối cụ thể, dùng công cụ điều tra hoặc trace có kiểm soát.

## 11. Ví dụ tổng hợp: lập ngân sách cho một API JVM

Một dịch vụ API chạy 5 replica. Mỗi replica có một listener HTTP, tối đa 300 client socket đồng thời, pool database tối đa 24 connection, pool HTTP đến dịch vụ hồ sơ tối đa 40 connection và pool cache tối đa 16 connection. Ngoài ra, mỗi replica cần khoảng 70 FD cho log, file cấu hình, telemetry và hoạt động nền; tác vụ upload có thể mở tối đa 20 file cùng lúc.

Ước lượng FD trên mỗi replica:

| Thành phần | FD dự kiến |
|---|---:|
| Nền, log và telemetry | 70 |
| Listener và inbound client | 1 + 300 = 301 |
| Database pool | 24 |
| HTTP dependency pool | 40 |
| Cache pool | 16 |
| File upload/tạm | 20 |
| Dự phòng vận hành và burst | 120 |
| **Tổng** | **591** |

Với soft limit 1.024 FD, ngân sách 591 để lại 433 FD theo phép tính hiện tại. Trước khi chốt, nhóm vận hành cần xác minh 70 FD nền bằng đo thực tế, kiểm tra số file đồng thời trên một upload, và xác nhận thư viện HTTP/cache có đúng số socket vật lý như cấu hình pool. Nếu một thư viện duy trì thêm connection cho DNS, health check hoặc proxy, phải cộng vào.

Ở cấp cụm, số connection tối đa đến database là:

\[
5\ \text{replica} \times 24 = 120\ \text{connection}
\]

Nếu database dành tối đa 300 connection cho nhóm dịch vụ này và các client khác đã dùng 130, phần còn lại là 50 connection. Khi rolling deployment làm số replica tạm tăng từ 5 lên 10, pool có thể cần tới 240 connection, vượt phần ngân sách còn lại. Kế hoạch triển khai phải tính đến overlap giữa phiên bản cũ và mới, hoặc giảm pool/điều phối kết nối trong giai đoạn chuyển đổi.

Về buffer, giả sử mỗi inbound connection có thể giữ 24 KiB buffer ứng dụng và có tối đa 300 connection đồng thời:

\[
300 \times 24\ \text{KiB} = 7.200\ \text{KiB} = 7,03\ \text{MiB}
\]

Nếu có 80 request đồng thời, mỗi request giữ trung bình tối đa 192 KiB dữ liệu trung gian, phần này là 15 MiB. Hai khoản cộng lại khoảng 22,03 MiB, chưa bao gồm buffer direct của thư viện, TLS, object overhead, queue, bộ nhớ kernel và các bản sao payload. Con số này cần được xác minh bằng heap dump, Native Memory Tracking, metric direct buffer và số liệu container trong kiểm thử tải.

Ví dụ cho thấy một ngân sách phải được xem đồng thời theo instance và toàn cụm. FD của inbound socket được nhân theo client đồng thời mỗi replica; connection pool đến database được nhân theo replica; buffer có thể tăng theo cả connection và request đồng thời. Một giới hạn riêng lẻ hợp lý chưa chắc tạo ra một cấu hình tổng thể an toàn.

## 12. Kiểm thử ngân sách và xử lý khi chạm giới hạn

Sau khi lập ngân sách, cần kiểm chứng trong môi trường có thể kiểm soát:

1. Chạy tải nền và ghi lại FD, socket, connection pool, buffer, heap, direct memory và container memory.
2. Tăng dần số client đồng thời, số request cần dependency và kích thước payload.
3. Kiểm tra FD/socket tăng theo dự kiến; sau khi tải giảm, xác nhận tài nguyên được đóng hoặc trở về pool.
4. Làm chậm dependency có kiểm soát để quan sát pool pending, timeout, queue và backpressure.
5. Chạy soak test đủ lâu để phát hiện FD tăng liên tục, connection không trả về pool hoặc buffer bị giữ lại.
6. Thử giới hạn có kiểm soát trong môi trường kiểm thử để xác nhận ứng dụng từ chối hoặc giảm tải an toàn, không treo toàn bộ tiến trình.
7. Kiểm tra rolling deployment, autoscaling và failover để xác nhận tổng connection không vượt ngân sách dịch vụ đích.

Khi phát hiện FD tăng không giảm, hãy phân loại FD theo file/socket/pipe, tìm nơi mở và kiểm tra đường đi exception/cancel. Khi pool liên tục kín, đo thời gian giữ connection và truy vấn chậm trước khi tăng pool. Khi buffer tăng, xác định vùng heap/direct/kernel, kích thước payload và queue đang giữ tham chiếu. Khi lỗi tạo socket xuất hiện, kiểm tra đồng thời FD, cổng nguồn, trạng thái TCP và giới hạn ở proxy/NAT/dịch vụ đích.

Nếu đã chạm giới hạn trong production, ưu tiên bảo vệ phần chức năng quan trọng: từ chối sớm công việc mới, giảm concurrency, ngừng retry khuếch đại tải và giải phóng tài nguyên không còn cần thiết. Chỉ nâng giới hạn hệ điều hành sau khi đã xác minh các tầng khác còn đủ bộ nhớ, năng lực xử lý và connection capacity. Nâng một giới hạn mà không điều chỉnh ngân sách các tầng liên quan có thể chỉ chuyển sự cố sang một tài nguyên khác.

## 13. Những điểm cần ghi nhớ

- FD là tham chiếu I/O ở cấp tiến trình trên Linux; socket TCP/UDP thường chiếm một FD khi tiến trình còn mở socket.
- Connection logic được mượn từ pool khác với connection vật lý và socket/FD bên dưới.
- Socket và connection còn chịu giới hạn về cổng nguồn, backlog, kernel memory, proxy/NAT và năng lực dịch vụ đích.
- Ngân sách FD cần cộng tài nguyên nền, inbound, outbound, file, telemetry và phần dự phòng; phải tính theo từng instance.
- Ngân sách connection cần nhân pool tối đa với số replica và cộng mọi client khác, kể cả giai đoạn rolling deployment hoặc failover.
- Buffer tăng theo số connection, request, queue và kích thước payload; cần tính bản sao dữ liệu, heap, direct memory và bộ nhớ kernel.
- Vòng đời đúng, timeout, pool hữu hạn, queue giới hạn, backpressure và admission control giúp ngăn tài nguyên bị giữ vô hạn.
- Theo dõi xu hướng và tín hiệu chờ/từ chối cùng với mức sử dụng; kiểm thử tải và soak test để xác nhận ngân sách có headroom phù hợp.

Lập ngân sách file descriptor, socket, connection và buffer giúp runtime biết trước giới hạn ở từng tầng, phân bổ tài nguyên theo nhu cầu thực tế và duy trì hành vi có kiểm soát khi tải tăng hoặc dependency gặp sự cố.
