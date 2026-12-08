# Đánh giá socket buffer, gói bị bỏ và tốc độ bên nhận

## 1. Mục tiêu bài học

Một dịch vụ thu nhận sự kiện qua UDP đôi khi không xử lý đủ bản tin vào giờ cao điểm. Hệ thống giám sát cho thấy mạng vẫn up, CPU trung bình của máy nhận còn thấp, nhưng số liệu `UdpRcvbufErrors` tăng. Một ứng dụng HTTP/3 dựa trên QUIC khác báo throughput giảm trong một vùng mạng; kỹ sư thử TCP 443 thấy kết nối tốt nên vội kết luận “đường mạng không có vấn đề”.

Hai tình huống trên minh họa một nguyên tắc: **gói đã tới card mạng, gói được kernel UDP nhận, dữ liệu được ứng dụng đọc và dữ liệu QUIC được giao cho tầng ứng dụng là những mốc khác nhau**. Một phép thử TCP thành công hoặc một bộ đếm interface bằng 0 không đủ khẳng định UDP/QUIC hoạt động bình thường.

Bài học thuộc chương **UDP và QUIC** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là chẩn đoán theo dữ kiện: xác định triệu chứng, hướng lưu lượng, đo socket buffer, packet drops, tốc độ bên nhận, packet capture và log; nối kết bằng chứng IP/routing, DNS, UDP, QUIC, TLS và HTTP/3 trước khi đề xuất thay đổi.

Sau bài học, bạn có thể:

- Phân biệt **UDP datagram**, socket receive buffer, hàng đợi NIC/driver, buffer ứng dụng và bộ đệm/flow control của QUIC.
- Đọc các thống kê `Recv-Q`, `skmem`, `UdpInDatagrams`, `UdpInErrors`, `UdpRcvbufErrors`, `UdpNoPorts`, lỗi ở NIC và bộ đếm ứng dụng.
- Tính tốc độ nhận theo **datagram/giây**, **bit/giây** và lượng chênh lệch giữa tốc độ đến với tốc độ ứng dụng xử lý; hiểu giới hạn của phép tính khi bộ đếm khác tầng.
- Phân biệt lỗi mạng trên đường đi với gói đã tới máy nhưng bị bỏ **trước hoặc tại socket**, và với lỗi **sau khi ứng dụng đã đọc gói**.
- Kiểm tra sự khác nhau giữa UDP 443/QUIC và TCP 443, QUIC packet loss/congestion control/flow control và application backpressure.
- Lập phương án đo hai đầu trong Linux, Windows, Docker và Kubernetes mà không tạo tải phá hoại trên môi trường sản xuất.

> **Nguyên tắc:** Trước khi gọi một hiện tượng là “packet loss trên mạng”, hãy chỉ rõ **điểm đo, đơn vị đo, thời gian, chiều lưu lượng và tầng đã làm mất dữ liệu**. Bộ đếm `drop` trên NIC, socket UDP và HTTP/3 không thể tự cộng thành số gói bị mất duy nhất.

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` sử dụng dưới đây là dải dành cho tài liệu, không phải thiết bị thực. Thay bằng địa chỉ và dịch vụ **được phép quan sát** khi thực hành.

## 2. Điểm rơi của một gói UDP trên máy nhận

UDP cung cấp vận chuyển datagram dựa trên địa chỉ/cổng, **không tự bảo đảm giao hàng, đúng thứ tự hoặc truyền lại**. Một ứng dụng có thể xây dựng ACK/retry ở lớp riêng; QUIC là một giao thức có cơ chế truyền tin đáng tin cậy, kiểm soát tắc nghẽn và mã hóa trên nền UDP, không đồng nghĩa “QUIC không xử lý mất gói”.

~~~text
Sender / ứng dụng phát
        |
        v
IP routing / firewall / switch / Wi-Fi / WAN
        |
        v
NIC RX trên máy nhận
  PHY/MAC, CRC/FCS, RX ring, driver, interrupt/NAPI
        |
        v
Kernel network path
  IP, fragmentation/reassembly, policy, UDP checksum
        |
        v
UDP demultiplex theo địa chỉ/cổng/namespace
  socket receive queue / memory accounting / drop
        |
        v
Ứng dụng gọi recvfrom()/recvmsg()/recvmmsg()...
  đọc datagram và xử lý hoặc lưu vào queue riêng
        |
        +--- UDP app thường: parse, xử lý, lưu DB, ACK riêng nếu có
        |
        +--- QUIC app: giải mã, ACK/loss/congestion/flow control,
                       stream reassembly, HTTP/3 hoặc logic ứng dụng
~~~

**Điểm quan sát quan trọng:** Nếu card NIC nhận được frame hợp lệ, kernel vẫn có thể bỏ gói do buffer, checksum, filter hoặc không có socket phù hợp. Nếu kernel đưa datagram vào socket thành công, ứng dụng vẫn có thể **không đọc đủ nhanh**. Và nếu ứng dụng QUIC đã nhận UDP datagram, nó có thể loại một packet QUIC không hợp lệ hoặc trì hoãn giao dữ liệu stream vì lý do giao thức; đây không nhất thiết là lỗi bộ đệm UDP của kernel.

### Bốn cách nói dễ nhầm

| Câu nói | Câu hỏi phải làm rõ | Tầng liên quan |
| --- | --- | --- |
| “Mạng mất 2% gói” | So số gói tại điểm phát và nhận nào? Hai đầu đếm cùng loại đơn vị, cùng khoảng thời gian? | Link, IP, kernel hoặc ứng dụng |
| “UDP socket bị drop” | Có `RcvbufErrors`, `sk_drops` hoặc per-socket drop tăng không? | Kernel UDP/socket receive path |
| “Ứng dụng nhận chậm” | Nó `recvmsg()` ít lần, xử lý queue nội bộ chậm hay đã nhận nhưng ghi xuống DB chậm? | Runtime/worker/queue ứng dụng |
| “QUIC packet loss cao” | Đây là QUIC loss event suy ra từ ACK, UDP drop thực hay packet không được ACK vì đường đi/lập lịch? | QUIC transport và đường mạng |

Không kết luận nguyên nhân chỉ từ tên metric, đặc biệt nếu exporter không ghi định nghĩa, scope và cách lấy mẫu.

## 3. Socket receive buffer là gì và nó không phải gì?

Một UDP socket có vùng bộ nhớ để giữ datagram đã được kernel tiếp nhận nhưng **chưa được ứng dụng lấy ra**. Khi traffic vào nhanh hơn tốc độ ứng dụng tiêu thụ trong một khoảng thời gian, lượng dữ liệu đang chờ có thể tăng. Nếu giới hạn/nguồn bộ nhớ cho phép không còn đáp ứng, datagram mới có thể bị bỏ.

Điều này khác với:

- **NIC RX descriptor/ring buffer:** tài nguyên trước khi frame/gói vào đầy đủ kernel network stack. Thiếu RX ring có thể làm `rx_missed_errors`, `rx_no_buffer` hoặc các counter phụ thuộc NIC tăng.
- **Kernel backlog/softnet processing:** quá tải xử lý packet khi driver giao gói lên kernel. Các thống kê này không tự đồng nhất với UDP `RcvbufErrors`.
- **Socket send buffer:** bộ nhớ phục vụ quá trình gửi ở đầu phát; không phải receive queue của đầu nhận.
- **Buffer ứng dụng:** hàng đợi trong process, pool worker hoặc bộ nhớ của thư viện QUIC sau khi đã đọc datagram khỏi kernel.
- **QUIC stream receive window:** cơ chế flow control ở tầng QUIC nhằm giới hạn dữ liệu stream/connection mà peer được phép gửi; không phải dung lượng socket UDP của hệ điều hành.

### 3.1. Địa chỉ bind vẫn quan trọng với UDP

UDP socket được bind vào địa chỉ/cổng cục bộ. Trên Linux, tùy ứng dụng và quyền, có thể quan sát:

~~~text
UNCONN  0  0  127.0.0.1:9000     0.0.0.0:*
UNCONN  0  0  0.0.0.0:9001       0.0.0.0:*
UNCONN  0  0  [::]:9002         [::]:*
~~~

- `127.0.0.1:9000` chỉ nhận lưu lượng gửi tới IPv4 loopback của **cùng network namespace** theo đường thông thường.
- `0.0.0.0:9001` là wildcard IPv4, không phải IP đích mà một client bên ngoài nên sử dụng.
- `[::]:9002` là wildcard IPv6; việc socket đó có nhận IPv4-mapped traffic không còn phụ thuộc `IPV6_V6ONLY`/runtime.
- UDP không có trạng thái `LISTEN` và `accept()` như TCP. `UNCONN` trong `ss` **không có nghĩa socket không hoạt động**; đó có thể là socket UDP đã bind, sẵn sàng nhận datagram.

Nếu ứng dụng trong container bind `127.0.0.1`, port publishing của runtime không tự làm socket đó nhận được lưu lượng qua IP interface container. Nếu mạng dùng Kubernetes Service hoặc load balancer, cũng phải đối chiếu **protocol UDP**, port/targetPort và địa chỉ ứng dụng thực bind.

### 3.2. `SO_RCVBUF`, `rmem_default` và `rmem_max`

Trên Linux, ứng dụng có thể sử dụng `setsockopt(SO_RCVBUF)` để yêu cầu dung lượng receive buffer; kernel cũng có giá trị mặc định và giới hạn liên quan:

~~~bash
# Chỉ đọc các giá trị kernel, không sửa cấu hình
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.ipv4.udp_rmem_min
sysctl net.ipv4.udp_mem
~~~

**Cần diễn giải đúng:**

1. `net.core.rmem_default` là giá trị mặc định liên quan receive socket buffer khi không bị tùy chỉnh; không có nghĩa mọi socket đang dùng chính xác số này.
2. `net.core.rmem_max` giới hạn yêu cầu receive buffer thông thường từ ứng dụng. Các cơ chế socket/kernel có đặc quyền có thể khác; phải xét đúng môi trường.
3. Linux thường **nhân đôi giá trị yêu cầu `SO_RCVBUF`** để hạch toán phần overhead và có thể báo giá trị đã nhân đôi qua `getsockopt()`. Không coi số byte hiển thị là dung lượng payload UDP thuần có thể xếp hàng.
4. `udp_rmem_min` và `udp_mem` liên quan bộ nhớ UDP ở mức hệ thống; `udp_mem` thông thường là ngưỡng theo số trang bộ nhớ và áp lực tổng thể, **không phải kích thước receive queue của một socket**.
5. Các giá trị phụ thuộc kernel, container, memory pressure và cấu hình ứng dụng; quan sát `ss -m`/thông tin socket và log thực quan trọng hơn suy luận từ một sysctl duy nhất.

Không tự tăng `rmem_max` hoặc đặt buffer cực lớn chỉ vì thấy drop: thêm bộ nhớ có thể hấp thụ burst ngắn nhưng **không sửa** ứng dụng đọc chậm kéo dài hoặc thiết bị mạng đang mất gói trước khi tới kernel.

## 4. Công cụ Linux: nhìn từ interface đến socket

### 4.1. Kiểm tra IP, interface và UDP socket

~~~bash
# Xác định tên interface, địa chỉ, đường về phía peer
ip -br link
ip -br addr
ip -4 route
ip -4 route get 198.51.100.20

# Xem tất cả UDP sockets và tiến trình sở hữu nếu đủ quyền
ss -u -a -n -p

# Thông tin memory accounting của UDP socket
ss -u -a -n -m -p

# Lọc socket dùng cổng cục bộ 9000, cú pháp lọc của ss/iproute2
ss -u -a -n -m -p 'sport = :9000'

# Các UDP sockets có cả IPv4 và IPv6
ss -u -a -n -m -p -4
ss -u -a -n -m -p -6
~~~

Nếu `ss -p` không hiển thị PID, có thể do thiếu quyền, socket được mở ở namespace khác, quy tắc visibility hoặc tiến trình đã thay đổi. Đừng suy rằng “không có process”. Với UDP socket có thể có nhiều process tham gia chia sẻ hoặc nhiều socket `SO_REUSEPORT` cùng endpoint, nên cần đối chiếu **từng socket**, không chỉ tổng số trên cổng.

### 4.2. Đọc `Recv-Q` và `skmem` trên UDP

Đầu ra sau **hoàn toàn minh họa** hình thức từ Linux; chi tiết trường thay đổi theo phiên bản kernel và `ss`:

~~~text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
UNCONN 262144  0      0.0.0.0:9000      0.0.0.0:*    users:(("collector",pid=4242,fd=8))
       skmem:(r262144,rb4194304,t0,tb212992,f0,w0,o0,bl0,d42)
~~~

| Trường | Cách hiểu cơ bản trên Linux | Giới hạn |
| --- | --- | --- |
| `Recv-Q` trên UDP | Lượng dữ liệu đang chờ ứng dụng đọc ở socket, được hiển thị theo đơn vị byte/độ dài queue theo kernel và tool | Không đơn giản bằng số datagram và không phải datagram đã mất |
| `Send-Q` | Dữ liệu nằm trong đường gửi tương ứng khi có; với UDP thường không giống TCP send/ACK queue | Không dùng làm giới hạn receive buffer |
| `skmem r...` | Bộ nhớ đang hạch toán cho đường nhận của socket | Bao gồm overhead; không đồng nhất payload byte |
| `skmem rb...` | Ngưỡng/bộ nhớ receive buffer của socket theo kernel | Không đồng nhất “số datagram còn chứa được” |
| `skmem d...` | Bộ đếm packet drop gắn với socket (nếu kernel/tool hỗ trợ) | Cần tính delta và hiểu không phải toàn bộ drop trên đường mạng |
| `t, tb, f, w, o, bl` | Các loại bộ nhớ/queue khác do kernel hạch toán | Ý nghĩa chính xác thay theo phiên bản; không tự cộng thành traffic |

**Lưu ý về số giả định:** `r262144` là bộ nhớ đang hạch toán, `rb4194304` là receive buffer limit được hiển thị và `d42` là giá trị tích lũy theo socket. Không dùng `262144 / 4194304` để khẳng định buffer “còn chính xác 93,75% chỗ trống cho payload”: mỗi datagram cần overhead, mức sử dụng và cơ chế hạch toán khác payload thuần. Nếu ghi `d42` ở 10:00 và `d102` ở 10:05, chỉ số liên quan socket đã **tăng 60**, không phải 102 gói vừa mất trong 5 phút.

### 4.3. Bộ đếm UDP của kernel

~~~bash
# nstat là công cụ iproute2; -az liệt kê số hiện có (nếu hỗ trợ)
nstat -az | grep -E 'Udp(InDatagrams|InErrors|RcvbufErrors|NoPorts|InCsumErrors|OutDatagrams|SndbufErrors)'

# Cách đọc thay thế nếu net-tools có sẵn
netstat -su

# File thống kê kernel (các trường Udp: được đọc theo header/value)
cat /proc/net/snmp

# Xem thống kê và lỗi interface
ip -s -s link show dev eth0

# Tên counter NIC phụ thuộc driver
ethtool -S eth0 | grep -Ei 'rx.*(drop|miss|no.buff|over|err)|crc|fifo'
~~~

**Mô tả các chỉ số cần thiết:**

| Bộ đếm | Ý nghĩa thực hành thường gặp | Cảnh báo |
| --- | --- | --- |
| `UdpInDatagrams` | UDP datagram đã được giao tới socket/ứng dụng theo ngữ nghĩa thống kê kernel | Không phải toàn bộ gói tới NIC, cũng không bảo đảm app đã xử lý thành công |
| `UdpInErrors` | Tổng hợp một số lỗi trong đường nhận UDP | Có thể bao gồm `RcvbufErrors` và nhóm lỗi khác; **không cộng** hai số như các tập độc lập |
| `UdpRcvbufErrors` | UDP datagram bị bỏ liên quan thiếu chỗ/bộ nhớ receive socket buffer | Gợi ý receiver buffer pressure; không chứng minh chính xác ứng dụng nào nếu nhiều socket |
| `UdpInCsumErrors` | Lỗi checksum UDP được kernel thống kê | Không tự gán cho cáp; xét hardware offload, path và packet capture |
| `UdpNoPorts` | UDP datagram tới nơi không có socket/port phù hợp theo đường xử lý | Không có nghĩa “buffer đầy”; cần kiểm tra IP, port, namespace, firewall/policy |
| `UdpSndbufErrors` | Vấn đề send buffer của UDP ở đầu đo, nếu kernel hỗ trợ | Không cùng lỗi receive buffer |
| `rx_dropped` / NIC missed/no-buffer | Các gói/frame bị bỏ ở lớp interface/NIC/driver | Có thể xảy ra **trước** UDP socket; chưa biết port/application nào bị ảnh hưởng |

Các kernel/version có thể thêm hoặc không xuất một số counter. Nếu tên không hiện trong kết quả, kiểm tra tính sẵn có của metric trước khi ghi bằng 0. **`nstat` và `/proc/net/snmp` không phải phép đo từng socket**. Trong container hoặc host nhiều workload, việc gán lỗi của toàn namespace/host cho một app cần thêm bằng chứng socket-specific, telemetry hoặc đối chứng traffic.

### 4.4. Tìm drops riêng cho socket và namespace

Trên một số Linux kernel, `/proc/net/udp` và `/proc/net/udp6` có cột `drops`, cùng địa chỉ/cổng local ở dạng hex và inode socket:

~~~bash
# Chỉ đọc các bảng UDP của network namespace nơi lệnh đang chạy
cat /proc/net/udp
cat /proc/net/udp6

# Nếu đã xác minh PID (host PID) của process app
APP_PID=4242
readlink /proc/$APP_PID/ns/net
sudo nsenter -t "$APP_PID" -n -- ss -u -a -n -m -p
~~~

`/proc/<PID>/net/udp` phản ánh network namespace của PID đó, **không phải chỉ một process PID**; nhiều socket có thể nằm trong cùng namespace. Với `SO_REUSEPORT`, cùng địa chỉ/cổng có thể tương ứng nhiều socket/inode và tình trạng drop khác nhau. Nếu `ss` ở host không thấy socket của pod/container, phải kiểm tra **đúng network namespace**; đừng thay file cấu hình host vì không thấy port ở host.

### 4.5. Snapshot có timestamp quan trọng hơn số tuyệt đối

Ghi ít nhất hai lần đo trong một cửa sổ thực có traffic, ví dụ 10:00 và 10:05:

~~~text
Mốc t1: IP nguồn/đích, app/socket, interface, namespace, thời gian
        ss UDP Recv-Q, skmem r/rb/d
        UdpInDatagrams, UdpInErrors, UdpRcvbufErrors, UdpNoPorts
        NIC rx_packets/rx_dropped, rx_missed/no_buffer
        Số datagram app đọc, xử lý thành công, lỗi parse, queue depth

Mốc t2: lặp lại cùng các chỉ số, cùng phạm vi và loại lưu lượng

Chỉ với counter lũy kế:
  delta = giá trị(t2) - giá trị(t1)
  tốc độ = delta / số giây của cửa sổ
~~~

`Recv-Q` và memory usage là **snapshot của lượng đang chờ**, không phải counter lũy kế. Khi số counter giảm do restart, network namespace mới, clear/reset hoặc wrap, đừng tính delta âm là không mất gói; bắt đầu cửa sổ đo mới và ghi sự kiện reset.

## 5. Windows: quan sát UDP endpoint và số liệu hệ điều hành

Windows không dùng cùng công cụ `ss -m`/`nstat` và cách hạch toán Linux. Các lệnh đọc cơ bản:

~~~powershell
# Endpoint UDP mà Windows công bố, địa chỉ/port/PID
Get-NetUDPEndpoint |
    Sort-Object LocalPort |
    Format-Table LocalAddress, LocalPort, OwningProcess

# Chỉ cổng 9000
Get-NetUDPEndpoint -LocalPort 9000 |
    Format-Table LocalAddress, LocalPort, OwningProcess

# Tìm process theo PID đã đọc
Get-Process -Id 4242

# Thống kê UDP/IP do netstat cung cấp
netstat -s -p udp

# Network interface, địa chỉ và route
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
~~~

Với Windows container, WSL2 hoặc VM, phải xác định endpoint đang nằm trong network compartment/host nào. `Get-NetUDPEndpoint` cho biết endpoint địa chỉ/cổng, **không phải chỉ số receive queue riêng của ứng dụng**. Dùng thêm performance counters/ETW, log runtime, metric UDP server, thông tin drop/overrun trên NIC và công cụ monitoring đã được tổ chức chuẩn hóa. Tên performance counter và số liệu sẵn có thay đổi theo phiên bản/locale/driver; không tự dịch số liệu Linux sang Windows.

**UDP không có kết nối bắt tay như TCP.** Việc một UDP endpoint xuất hiện không bảo đảm packet từ client đến được nó hoặc ứng dụng đã đọc gói; việc `Test-NetConnection -Port 9000` cho kết quả TCP không có ý nghĩa kiểm tra dịch vụ chỉ dùng UDP 9000.

## 6. Đo tốc độ bên nhận: phải biết số nào được đếm

Tốc độ nhận có thể là **bit/giây tại interface**, **datagram/giây đưa vào UDP socket**, **datagram/giây do ứng dụng đọc** hoặc **số sự kiện/giây ứng dụng xử lý thành công**. Đây là những đại lượng khác nhau.

| Metric | Đơn vị phù hợp | Tầng đo | Câu hỏi nó trả lời |
| --- | --- | --- | --- |
| NIC RX bytes/packets | bit/s; frame/s hoặc packet/s | Interface/NIC | Bao nhiêu traffic đã tới interface và được NIC/driver đếm? |
| `UdpInDatagrams` delta | datagram/s | Kernel UDP | Bao nhiêu UDP datagram được thống kê giao ở tầng socket? |
| `UdpRcvbufErrors` delta | lỗi/s | Kernel UDP | Có thêm drop do thiếu receive buffer không? |
| `ss Recv-Q`, `skmem r/rb` | byte / bộ nhớ hoặc độ dài queue | Socket | Tại thời điểm này có áp lực bộ đệm không? |
| `recvmsg()/recvmmsg()` count | datagram/s | Ứng dụng | Bao nhiêu datagram đã được app lấy ra khỏi socket? |
| Parser/worker queue depth | phần tử, byte, thời gian chờ | Ứng dụng | Ứng dụng có đọc rồi nhưng xử lý chậm không? |
| QUIC ACKed bytes, delivery rate | byte/s, bit/s | QUIC transport | Bao nhiêu dữ liệu QUIC được peer xác nhận/ước tính delivered? |
| HTTP/3 request thành công | request/s, latency | Ứng dụng | Người dùng có nhận kết quả mong đợi không? |

### 6.1. Công thức nền

Gọi `C` là bộ đếm lũy kế, `T` là số giây trong cửa sổ:

~~~text
ΔC = C(t2) - C(t1)

Tốc độ datagram nhận (datagram/s) = Δdatagram_đã_nhận / T
Tốc độ payload (bit/s) = Δpayload_bytes * 8 / T

Nếu đo tại interface:
  tốc độ link bit/s ≈ Δrx_bytes * 8 / T

Tốc độ mất tương ứng (lỗi/s) = Δdrop / T
~~~

**Không** lấy số UDP datagram nhân kích thước một packet giả định khi payload thực có nhiều kích thước khác nhau và bạn cần kết quả chính xác. `rx_bytes` trên NIC có thể có khác biệt so với payload UDP do header/frame/định nghĩa driver; phải ghi rõ **tầng và định nghĩa của byte counter**.

### 6.2. Bài toán tốc độ đến lớn hơn tốc độ đọc

Giả sử cùng một receiver nhận bình quân **50.000 UDP datagram/s**, mỗi datagram mang **1.000 byte payload**. Ứng dụng chỉ lấy khỏi socket **35.000 datagram/s** vì khối xử lý chạy chậm.

- Tốc độ payload đưa tới receiver: `50.000 × 1.000 × 8 = 400.000.000 bit/s` (khoảng **400 Mbit/s payload**, chưa tính header Ethernet/IP/UDP và overhead).
- Tốc độ ứng dụng đọc tương đương: `35.000 × 1.000 × 8 = 280 Mbit/s payload`.
- Chênh lệch: `15.000 datagram/s`, tương đương **15 MB/s payload đang có xu hướng tồn đọng** nếu không có drop, flow control ở tầng khác hoặc thay đổi lưu lượng.
- Nếu giả sử một queue **chứa được 60.000 datagram giống hệt** và ban đầu trống, thì lý tưởng nó đầy sau khoảng `60.000 / 15.000 = 4 giây`.

**Đây là mô hình đơn giản để hiểu tốc độ, không phải cách tính kích thước `SO_RCVBUF`.** Socket buffer Linux hạch toán cả metadata/overhead và từng datagram có thể chiếm bộ nhớ nhiều hơn payload; phân phối burst không đều, nhiều socket/worker, kernel scheduling và packet drop cũng làm thời gian thực khác phép chia.

Điểm quan trọng: **tăng buffer chỉ mua thêm thời gian hấp thụ burst**, không thể bền vững nếu tốc độ đến tiếp tục cao hơn tốc độ lấy dữ liệu ra.

### 6.3. Bảng đo ví dụ trong 5 phút

Các số dưới đây là dữ liệu giả định từ cùng network namespace, cùng server, cùng interface và cùng cửa sổ `10:00–10:05`:

| Chỉ số | 10:00 | 10:05 | Mức tăng/nhận định |
| --- | ---: | ---: | --- |
| `UdpInDatagrams` | 4.000.000 | 7.600.000 | +3.600.000 (12.000 datagram/s tính theo 300 giây) |
| `UdpRcvbufErrors` | 2.000 | 14.000 | +12.000 (40 lỗi/s) |
| `UdpInErrors` | 2.300 | 14.550 | +12.250 |
| `UdpNoPorts` | 30 | 30 | +0 |
| `rx_dropped` ở interface | 100 | 100 | +0 |
| `ss skmem d` của socket thu 9000 | 100 | 12.100 | +12.000 |
| `Recv-Q` của socket (snapshot) | 32.768 byte | 1.048.576 byte | Đang tích tụ nhiều dữ liệu chờ ở t2 |
| App: datagram đọc qua recv | 3.800.000 | 7.390.000 | +3.590.000 (11.967 datagram/s) |
| App: message xử lý thành công | 3.770.000 | 7.330.000 | +3.560.000 |

### Đọc kết quả không cộng trùng

1. `UdpRcvbufErrors` tăng **12.000** và `UdpInErrors` tăng **12.250**. Hai bộ đếm **có thể chồng lấp**: không cộng thành 24.250 packet lỗi.
2. `skmem d` của socket tăng **12.000** tương ứng thời gian lỗi, gợi ý socket đó chịu áp lực nhận; cần kiểm tra kernel/driver để hiểu quan hệ với `RcvbufErrors`. Việc số giả định bằng nhau **không chứng minh** hai metric luôn đồng nhất trong mọi kernel.
3. NIC `rx_dropped` không tăng **không phủ nhận** drop ở socket UDP, vì drop xảy ra ở tầng sau.
4. `Recv-Q` lớn hơn ở t2 là dấu hiệu lượng dữ liệu **đang chờ** tăng; không nên gọi chênh lệch Recv-Q là “số gói mất”.
5. `UdpInDatagrams` ở namespace có thể bao gồm **nhiều socket/app**; app count có thể chỉ một socket, hoặc tính theo thời gian sau khi parse. Chưa thể lấy `3.600.000 - 3.590.000` khẳng định chính xác 10.000 packet bị mất trong app nếu scope, mốc đo và định nghĩa khác.
6. Muốn tính **tỷ lệ mất có nghĩa**, cần mẫu số của **cùng luồng, cùng tầng đo**, chẳng hạn số thứ tự ứng dụng phát/nhận hoặc counter đầu phát và đầu nhận đã căn chỉnh, sau khi loại trừ trùng/lặp/tái gửi.

## 7. Định vị nguyên nhân theo bộ đếm tăng

| Dấu hiệu cùng lúc | Hướng nghi vấn ưu tiên | Phép thử phân biệt |
| --- | --- | --- |
| `rx_missed_errors`, `rx_no_buffer` hoặc `rx_dropped` trên NIC tăng; `RcvbufErrors` không tăng | NIC RX ring/driver/CPU/NAPI/interrupt hoặc policy ở tầng trước UDP | NIC per-queue counters, CPU/softirq, interface/switch, capture ở hai điểm |
| `UdpRcvbufErrors` và per-socket `sk_drops` tăng | Socket receive memory chạm giới hạn, app không đọc kịp hoặc áp lực kernel | `ss -m`, tốc độ `recvmsg()`, app queue/CPU, socket options, thời điểm burst |
| `UdpNoPorts` tăng, không có socket phù hợp | UDP gói tới port chưa được bind hoặc sai địa chỉ/namespace | `ss -u -a`, IP:port, Docker publish UDP, K8s Service/targetPort, capture |
| `UdpInCsumErrors` tăng | Checksum UDP lỗi hoặc vấn đề đường tiếp nhận packet | Capture phù hợp, checksum offload, NIC/PHY, counter interface, so hai đầu |
| Không có UDP error mới, app throughput giảm | App worker, parser, DB, disk, QUIC flow/congestion, upstream phụ thuộc | App events, queue depth, lock/GC, QUIC telemetry, retry/latency |
| NIC và socket sạch, QUIC loss event tăng | Congestion/loss ở các hop trung gian, reordering/ACK dynamics hoặc path migration | QUIC ACK/loss metrics, RTT, capture hai đầu, firewall/QoS/NAT path |
| UDP 443 timeout, TCP 443/HTTP2 tốt | Chính sách UDP 443, QUIC listener hoặc thiết bị middlebox; fallback TCP | Gửi/nhận UDP, firewall, LB UDP, HTTP/3 advertisement/negotiation, log |
| Only one kernel socket trong `SO_REUSEPORT` group drop nhiều | Phân phối lưu lượng không đều, worker khác nhau, socket buffer từng worker | Per-socket `skmem`, CPU thread/worker, 5-tuple hash, SO_REUSEPORT policy |

**Không mặc định một counter tổng hợp của host bằng vấn đề của một ứng dụng.** Một máy có DNS server, syslog collector và QUIC proxy cùng dùng UDP. Khi `UdpRcvbufErrors` tăng, cần chỉ ra socket/port, namespace và mốc lỗi; dùng per-socket `skmem d`/runtime metrics nếu có.

### 7.1. CPU tổng thấp không loại trừ nghẽn receiver

Trên máy nhiều core, một thread đọc socket có thể đạt 100% ở **một core** trong khi CPU trung bình của cả máy chỉ 12%. Các tình huống tương tự gồm lock contention, GC pause, event loop bị chặn, file descriptor limit, quá nhiều datagram nhỏ hoặc queue worker nội bộ.

Khi nghi nghẽn:

- Xem CPU per-thread/core, ngắt/softirq RX, độ trễ event loop, số batch đọc và số lỗi từ `recvmsg()`.
- Đo tốc độ arrival và tốc độ app **đọc** trước khi kết luận tốc độ app **xử lý**.
- So `Recv-Q` và `RcvbufErrors` khi traffic burst. Nếu app đọc đủ nhưng queue nội bộ/DB backlog tăng, bottleneck nằm **sau socket**.
- Kiểm tra datagram size: cùng 100 Mbit/s nhưng gói 200 byte tạo nhiều packet/s hơn gói 1.200 byte, tăng áp lực trên mỗi lần xử lý.

### 7.2. Vòng queue ngắn có thể bị che bởi lấy mẫu dài

Một burst 300 ms đủ làm đầy receive buffer có thể gây mất hàng nghìn datagram, trong khi CPU trung bình 5 phút thấp và `Recv-Q` ở lúc snapshot bằng 0. Vì vậy ưu tiên **delta counter theo thời gian ngắn**, histogram queue depth/poll interval hoặc log event được lấy mẫu phù hợp. Tăng tần suất polling hợp lý, tránh làm tải giám sát gây thêm sự cố.

## 8. UDP khác QUIC ở đâu khi nói đến “gói mất”?

QUIC chạy trên UDP nhưng có lớp transport riêng: mã hóa, packet number, ACK, phát hiện loss, retransmit **thông tin cần thiết** trong frame mới, congestion control, flow control và nhiều stream. Một UDP datagram có thể chứa một hoặc nhiều packet QUIC theo giai đoạn và cấu trúc; **UDP datagram count, QUIC packet count, QUIC stream byte và HTTP request count không phải đại lượng tương đương 1:1**.

### 8.1. Ba nơi có thể gây chậm trên QUIC

| Nhóm | Quan sát hữu ích | Diễn giải |
| --- | --- | --- |
| **UDP socket receive pressure** | `RcvbufErrors`, `skmem d`, socket Recv-Q, số datagram app đọc | QUIC endpoint có thể không nhận packet đã tới máy vì kernel drop |
| **QUIC congestion/loss recovery** | Packet lost/ACKed, RTT/RTT variation, bytes-in-flight, congestion window, PTO, delivery rate, retransmission | Đường mạng hoặc biến động gói làm endpoint giảm pacing/send rate, dù socket buffer không đầy |
| **QUIC flow control/app backpressure** | Stream/connection MAX_DATA, MAX_STREAM_DATA, stream blocked, app read/consume rate | Peer còn khả năng gửi theo congestion nhưng bị giới hạn lượng dữ liệu ứng dụng được phép nhận hoặc tiêu thụ |

**Congestion control** hạn chế lượng/tốc độ gửi vì nguy cơ tắc nghẽn theo phản hồi của mạng; **flow control** hạn chế lượng dữ liệu stream/connection có thể gửi khi receiver chưa sẵn sàng tiêu thụ. **UDP socket buffer** nằm dưới QUIC, là giới hạn bộ nhớ của hệ điều hành. Ba cơ chế liên quan nhưng không thể gộp thành “tăng buffer sẽ tăng throughput”.

### 8.2. Mô hình data flow của HTTP/3 trên QUIC

~~~text
Client HTTP/3
   |
   +---- UDP datagram chứa QUIC packets -----> Server UDP socket
   |                                            |
   |                                      QUIC endpoint đọc datagram
   |                                            |
   |                                      Giải mã, ACK/loss, stream
   |                                            |
   |                                      HTTP/3 request / app
   |
   <------- QUIC ACK / STREAM / MAX_DATA ... --+

Nếu server không đọc UDP đủ nhanh:
  socket buffer drop → QUIC packet không được ứng dụng xử lý.

Nếu app server xử lý stream chậm:
  flow-control credit/queue app có thể hạn chế sender,
  dù UDP socket không báo drop.

Nếu mạng bị tắc nghẽn:
  RTT/loss/congestion control giới hạn sender, không cần
  socket receive buffer phải đầy.
~~~

QUIC có cơ chế phát hiện mất gói dựa trên packet number và ACK; một packet được đánh dấu lost không phải lúc nào cũng là bằng chứng “frame đã bị bỏ ở switch X” — có thể có reordering, ACK delay/loss và đặc tính đường đi. Cần so telemetry của endpoint và capture hợp lệ tại các điểm.

### 8.3. UDP 443 và TCP 443 là hai đường khác nhau

HTTP/3 thông thường dùng QUIC qua **UDP 443**; HTTPS qua HTTP/1.1 hoặc HTTP/2 thường dùng **TCP 443**. Doanh nghiệp có thể cho TCP 443 qua nhưng chặn UDP 443. Trình duyệt đôi khi tự fallback sang HTTP/2, làm người dùng thấy website vẫn mở nhưng latency hoặc behavior khác.

~~~bash
# TCP 443: phép thử này KHÔNG kiểm tra UDP/QUIC
nc -vz -w 4 192.0.2.20 443

# Chỉ khi curl được build với hỗ trợ HTTP/3 và môi trường cho phép:
curl -v --http3-only --connect-timeout 4 --max-time 12 \
  https://app.example.com/

# Phép thử HTTP/2 qua TCP (nếu bản curl có hỗ trợ)
curl -v --http2 --connect-timeout 4 --max-time 12 \
  https://app.example.com/
~~~

`--http3-only` có thể **không được bản curl cài đặt hỗ trợ**; lỗi “option unsupported” không có nghĩa mạng chặn QUIC. `--http3` (nếu dùng thay) có thể cho phép fallback tùy cách triển khai; khi chẩn đoán cần ghi rõ giao thức thực sự đã được thương lượng. HTTP/3 yêu cầu điểm đích, load balancer/firewall và ứng dụng đều hỗ trợ đường UDP phù hợp. Đừng coi `curl --http2` tốt là bằng chứng QUIC khỏe.

### 8.4. Đo loss/latency theo QUIC thay vì đếm UDP toàn host

Nếu thư viện QUIC/runtime hỗ trợ **qlog**, connection metrics hoặc transport telemetry được cấu hình theo chính sách, nên thu:

- Connection ID/phiên ở mức an toàn để đối chiếu mà không lộ dữ liệu nhạy cảm; QUIC connection IDs có thể thay đổi khi migration.
- Số packet QUIC sent/acked/declared lost theo **connection và path**, RTT hiện tại/min/smoothed, packet pacing và congestion window.
- `bytes_in_flight`, PTO/loss events, stream send/receive window, blocked reasons.
- UDP socket drops và app read rate trong cùng thời gian.
- Các thay đổi IP:port, NAT rebinding hoặc connection migration và đường Wi-Fi/VPN/tunnel.

**Không cộng** `QUIC lost packets` với `UdpRcvbufErrors`. Một packet QUIC không được ACK có thể là do socket drop tại receiver, nhưng cũng có thể do mất trên đường, ACK thất lạc hoặc detection heuristic. Ngược lại, một UDP datagram chứa nhiều packet QUIC không thể được coi tương đương một packet loss ở transport.

### 8.5. MTU, fragmentation và gói lớn

Datagram UDP lớn có thể chịu ảnh hưởng bởi PMTU, IPv4 fragmentation, chính sách drop fragment, hoặc QUIC packetization. UDP/IP reassembly thất bại có thể xảy ra **trước** khi gói được thống kê giao cho socket, nên `UdpRcvbufErrors` không nhất thiết tăng.

Với QUIC, endpoint cần thực thi các yêu cầu về kích thước và path validation/PMTU theo phiên bản giao thức; không nên cố phát datagram kích thước lớn tùy ý để “thử mạng”. Khi nghi PMTU black hole, kiểm tra packet size/ICMP Packet Too Big, thống kê IP fragmentation/reassembly, tunnel overhead, log QUIC và so hai chiều; đừng mặc định mọi QUIC timeout là do buffer thiếu.

## 9. Container, Kubernetes và network policy: đo ở đâu?

### 9.1. Docker: phải publish đúng UDP

Giả sử UDP collector trong container bind `0.0.0.0:9000`. Docker publish cổng cần **đúng protocol UDP**; cấu hình publish TCP 9000 không có nghĩa UDP 9000 cũng được chuyển tiếp.

~~~bash
# Chỉ đọc runtime settings và port mappings
docker inspect --format '{{.HostConfig.NetworkMode}} {{.State.Pid}}' collector
docker port collector

# Container có công cụ:
docker exec collector sh -c 'ip -br addr; ss -u -a -n -m -p'

# Host: per-namespace UDP/socket có thể khác container
ss -u -a -n -m -p
~~~

Kiểm tra xem mapping có dạng `9000/udp` (không nhầm với `9000/tcp`), IP/cổng host gắn vào và listener trong container. Docker có thể xử lý NAT, user-mode forwarding hoặc network stack khác nhau theo chế độ bridge/host/rootless/Desktop. Nếu cổng UDP trên host không xuất hiện như một socket `UNCONN` trong `ss`, **không tự suy ra NAT mapping không tồn tại**.

Ở phía nhận, `UdpRcvbufErrors` trên **host** không tự đồng nhất với thống kê trong **netns của container**. Ưu tiên đo từ đúng namespace/workload đang đọc datagram, song song với NIC/cổng uplink trên host.

### 9.2. Kubernetes: Service UDP không giống Service TCP

Một Kubernetes Service muốn chuyển UDP phải khai báo protocol đúng, ví dụ `protocol: UDP`; `port` và `targetPort` phải trỏ tới socket UDP thực của pod. Một tên Service có record A/AAAA chỉ cung cấp địa chỉ; nó **không đảm bảo UDP listener khỏe hoặc Pod IP có thể được policy cho phép**.

~~~bash
# Đọc Service, EndpointSlice và pod tương ứng
kubectl get svc -n demo
kubectl get svc -n demo collector -o yaml
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=collector
kubectl get pod -n demo -o wide

# Nếu image có công cụ ss
kubectl exec -n demo collector-abc123 -c app -- ss -u -a -n -m -p

# Policy có thể phụ thuộc CNI thực thi
kubectl get networkpolicy -n demo
~~~

Khi dùng `kubectl get ... -o yaml`, chỉ trích các trường cần thiết và không chia sẻ toàn bộ metadata/credential. Image tối giản thiếu `ss` không chứng minh socket không tồn tại; sử dụng metric ứng dụng hoặc quy trình debug được duyệt.

**Cảnh báo QUIC trong cụm:** Load balancer, ingress/gateway hoặc firewall phải hỗ trợ đường UDP/QUIC nếu dịch vụ yêu cầu HTTP/3; một ingress chỉ phục vụ TCP/TLS không tự trở thành HTTP/3 endpoint. QUIC connection migration, NAT rebinding và thay đổi source port có thể ảnh hưởng cách load balancer định tuyến; chỉ kết luận sau khi xác định giao thức, 5-tuple và thiết kế affinity/path thực tế.

### 9.3. Khi cần capture ở pod và node

Một CNI có thể chuyển packet qua veth, tunnel, eBPF hoặc thiết bị ảo; IP nguồn có thể thay đổi sau NAT. Cần ghi rõ:

- Capture trong netns pod/ứng dụng: datagram đã tới interface ảo chưa?
- Node uplink/cổng switch: datagram vào node chưa, có counter NIC drops không?
- Gateway/Service LB: đã chuyển tiếp qua chính sách UDP port và Service endpoint chưa?
- Ứng dụng: datagram có được đọc (`recvmsg()`) không, hay bị loại sau parse/QUIC validation?

**Không thấy packet ở một capture không chứng minh packet không hề tồn tại.** Có thể đo sai interface, namespace, thời điểm, dùng DNS/proxy/ngữ cảnh nguồn khác, hay packet được xử lý trong một đường data plane đặc biệt.

## 10. Packet capture và lỗi của chính công cụ quan sát

Trên máy được phép theo dõi, giới hạn traffic theo địa chỉ, cổng và số gói:

~~~bash
# Quan sát datagram UDP đến collector port 9000
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 198.51.100.20 and udp port 9000'

# Quan sát UDP 443 cho một endpoint QUIC cụ thể
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 192.0.2.20 and udp port 443'
~~~

Khi `tcpdump` dừng, công cụ có thể báo số gói **captured**, **received by filter** và **dropped by kernel**. Số “dropped by kernel” ở đây liên quan **hàng đợi capture của chính công cụ/libpcap trong quá trình thu**, không đồng nhất với `UdpRcvbufErrors` của socket ứng dụng hoặc loss của QUIC. Capture có thể mất gói khi tải cao dù ứng dụng nhận tốt; ngược lại capture đầy đủ ở một điểm không chứng minh ứng dụng đã xử lý.

| Quan sát từ capture và counter | Diễn giải đúng | Điều chưa thể kết luận |
| --- | --- | --- |
| Packet thấy ở node uplink, không thấy ở pod interface | Nghi đường CNI/bridge/namespace/policy hoặc capture sai vị trí | Chính xác CNI rule nào drop |
| Packet thấy ở pod interface, `UdpRcvbufErrors` tăng | Nghi kernel socket receive pressure/đường xử lý UDP | Packet quan sát có chắc thuộc đúng socket? |
| Packet thấy ở NIC, `rx_missed_errors` tăng | Nghi áp lực RX NIC/driver hoặc bottleneck trước UDP | Mọi frame lỗi đều thuộc app đang điều tra |
| Capture thấy tất cả UDP datagram nhưng app báo thiếu event | App parse, sequence tracking, buffer, threading hoặc QUIC frame mapping | Không có mất gói trước chỗ capture hoặc không có mất ở app |
| Capture báo dropped by kernel, app counter không tăng | Capture bị quá tải có thể giải thích thiếu packet trong pcap | App cũng mất tương đương |
| QUIC capture có UDP datagrams đều, HTTP/3 chậm | QUIC loss recovery, flow control, TLS hoặc backend vẫn có thể là yếu tố | UDP socket buffer chắc chắn đầy |

Vì QUIC payload được mã hóa, packet capture không đọc được nội dung stream HTTP/3 theo cách xem HTTP thuần. Khi được phép, dùng **telemetry endpoint/qlog** để liên hệ packet/ACK/loss với luồng ứng dụng. Log và pcap có thể chứa IP, metadata khách hàng, connection IDs hoặc dữ liệu nhạy cảm; thu thập tối thiểu, giới hạn truy cập và không chia sẻ credential.

### 10.1. Quan sát checksum offload đúng cách

Một capture ở máy phát có thể đánh dấu checksum “bad” vì phần cứng sẽ điền checksum sau điểm bắt gói (*checksum offload*). Không nên chỉ nhìn cảnh báo checksum trong pcap phía phát rồi kết luận gói đến receiver bị lỗi. Đối chiếu capture phía nhận nếu có, counter NIC và `UdpInCsumErrors` thực trên máy nhận. Không tự tắt offload để thử trên production khi chưa có kế hoạch thay đổi.

### 10.2. Không dùng một lệnh `nc -u` làm kiểm thử mất gói

Một số biến thể netcat có tùy chọn `-u` gửi UDP, nhưng UDP không có three-way handshake; một lệnh báo “succeeded” không bảo đảm server có ứng dụng nhận datagram. Cần **phản hồi ứng dụng**, counter nhận hoặc thử nghiệm có định danh/sequence ở lớp ứng dụng để xác nhận giao hàng. Tương tự, `ping` dùng ICMP và `Test-NetConnection -Port ...` chủ yếu kiểm tra TCP, không thay phép thử UDP/QUIC.

## 11. Đo bằng lưu lượng thử nghiệm: chỉ trong lab hoặc cửa sổ cho phép

Một số công cụ như `iperf3` có thể tạo lưu lượng UDP với tốc độ mục tiêu và thống kê receiver/jitter/lost datagrams. Việc tạo tải có thể làm **mạng sản xuất hoặc dịch vụ đang lỗi tệ hơn**; chỉ thực hiện khi có sự cho phép, giới hạn băng thông, thời lượng và điểm đích thử nghiệm riêng.

Ví dụ trong **mạng lab cô lập**, khi hai đầu đã được cấu hình đúng:

~~~bash
# Ở lab receiver, chạy phiên iperf3 server qua công cụ hiện có
iperf3 -s -p 5201

# Ở lab sender, một lần thử UDP tốc độ đặt trước trong 10 giây
iperf3 -c 192.0.2.20 -p 5201 -u -b 5M -t 10
~~~

Chú ý:

- Tham số `-b 5M` chỉ **tốc độ gửi mục tiêu**, không bảo đảm receiver thật sự nhận 5 Mbit/s.
- Công cụ có thể dùng một kết nối **TCP điều khiển** phiên kiểm tra, dù dữ liệu đo là UDP; firewall phải cho phép đường điều khiển phù hợp. Không suy từ việc TCP điều khiển thành công rằng lưu lượng UDP tới đủ.
- Đọc thống kê **phía receiver** và cách công cụ tính lost/jitter; so với packet/socket/NIC counters, đồng hồ và số liệu phía phát nếu cần.
- Một phiên iperf3 khác luồng QUIC thật: packet size, burst pattern, congestion/flow control, mã hóa và load balancer path có thể khác. Không lấy UDP iperf3 tốt để bảo đảm HTTP/3 khỏe.
- Các bản phát hành và cấu hình iperf3 có thể khác về tùy chọn/định dạng output; ghi phiên bản cùng kết quả.

**Phép thử thực tế có giá trị hơn tạo tải tùy ý:** Khi ứng dụng đã có sequence number, timestamp hoặc telemetry gửi/nhận, đo số phát, số nhận, độ trễ, trùng/lặp và khoảng gap **theo chính luồng thật**. Nếu ứng dụng cho phép, bổ sung kiểm thử ở mức lưu lượng an toàn và cân chỉnh đồng hồ hai đầu.

## 12. Quy trình chẩn đoán theo bằng chứng

~~~text
Ứng dụng UDP/QUIC báo giảm tốc độ hoặc thiếu dữ liệu
                         |
                         v
    Đúng IP:port/protocol (UDP), namespace, thời điểm?
           | Không → sửa phép đo, không sửa mạng
           | Có
           v
    Datagrams tới NIC / interface đích không?
           | Không → route, VLAN, Wi-Fi, firewall, LB, NAT,
           |          QUIC/UDP protocol support và đường về
           | Có
           v
    NIC/driver/softnet có rx_missed/rx_dropped tăng?
           | Có → NIC ring, CPU softirq, driver, burst, RX queue
           | Không/không rõ
           v
    UDP socket có tồn tại và nhận đúng endpoint?
           | Không → bind, namespace, UDP port mapping, NoPorts
           | Có
           v
    RcvbufErrors / per-socket drops có tăng?
           | Có → app read rate, socket memory, SO_RCVBUF,
           |       worker/CPU, burst và queue sizing
           | Không
           v
    Ứng dụng có đọc datagram đúng tốc độ và xử lý tốt?
           | Không → parser/worker/queue/DB/GC hoặc thư viện QUIC
           | Có
           v
    Với QUIC: loss/RTT/cwnd/PTO/flow control/HTTP3?
           | Có vấn đề → đối chiếu network path, QUIC và backend
           | Không rõ → thu thêm metric cùng khoảng thời gian
~~~

### Các bước thực hiện

1. **Chốt triệu chứng:** Tên dịch vụ, client, endpoint UDP/QUIC, IP nguồn/đích, port, hướng truyền, thời gian và mối liên hệ với lỗi nghiệp vụ (mất sự kiện, jitter, HTTP/3 latency).
2. **Xác minh giao thức thật:** Ứng dụng dùng UDP thuần, giao thức ứng dụng trên UDP hay QUIC/HTTP3? TCP 443 và UDP 443 phải kiểm riêng; không coi fallback HTTP/2 là cùng đường truyền.
3. **Xác định đúng socket/namespace:** `ss -u -a -m` hoặc `Get-NetUDPEndpoint`; địa chỉ bind, UDP port, PID, container/pod, socket options, nhóm `SO_REUSEPORT`.
4. **Chụp hai mốc đo:** NIC RX/errors/drops, kernel UDP counters, per-socket drops, buffer occupancy, số datagram ứng dụng đọc và kết quả xử lý, telemetry QUIC nếu có.
5. **Đối chiếu gói ở các điểm:** Client phát, uplink/gateway, interface nhận, netns ứng dụng, log socket/worker. Ghi chính xác điểm capture, source/dest 5-tuple và biến NAT.
6. **Phân loại ranh giới:** Chưa tới NIC; NIC/driver bị miss; kernel UDP/sock buffer drop; app đọc/parse chậm; QUIC loss/congestion/flow control; backend nghiệp vụ chậm.
7. **Đưa giả thuyết có thể bác bỏ:** Mỗi giả thuyết cần dự đoán dấu hiệu nào sẽ thay đổi trong phép thử kế tiếp. Ưu tiên đọc telemetry hoặc thử ở lab trước khi điều chỉnh cấu hình.
8. **Nếu được phê duyệt thay đổi:** Ghi baseline, xác định rủi ro, thao tác theo quy trình và đo lại bằng cùng luồng/tải, cùng điểm đo, cùng thời gian tương đương. Đừng thay đồng thời buffer, NIC ring, CNI và cấu hình app.

## 13. Năm tình huống thực hành có lời giải

### Tình huống A — UDP collector đầy receive socket buffer

**Bối cảnh giả định:** Máy chủ nhận sự kiện UDP trên cổng 9000. Trong giờ cao điểm, người dùng báo dashboard thiếu một số sự kiện.

| Chỉ số trong 2 phút lỗi | Kết quả |
| --- | --- |
| NIC `rx_dropped` và `rx_missed` | Không tăng |
| `UdpRcvbufErrors` | +9.600 |
| `ss skmem d` của socket `0.0.0.0:9000` | +9.580 |
| `Recv-Q`/`skmem r` | Tăng sát ngưỡng memory limit trong nhiều mẫu |
| App `recvmsg()`/giây | Giảm khi thread xử lý ghi DB bị block |
| Hàng đợi ghi DB | Tăng cùng thời điểm |

**Nhận định:** Có bằng chứng mạnh về **receive socket pressure do app không lấy datagram đủ nhanh**, nhiều khả năng gắn với khối xử lý backend. Không có chứng cứ NIC mất packet trong cửa sổ đo. Cần tách goroutine/thread đọc socket khỏi DB operation nếu thiết kế cho phép, xem batch receive, worker queue/GC/locks, phân phối tải và buffer theo kịch bản burst; kiểm tra trên lab trước khi tăng `SO_RCVBUF`.

**Giới hạn:** Chênh lệch giữa `RcvbufErrors` và `skmem d` không nhất thiết là sai; scope và cách tính khác nhau. Không tuyên bố đúng 9.600 sự kiện nghiệp vụ bị mất nếu không có sequence/ID đếm tại sender và receiver.

### Tình huống B — NIC mất gói trước khi tới UDP socket

**Bối cảnh giả định:** Máy nhận video UDP có mức RX 8 Gbit/s trên đường 10 Gbit/s, nhưng datagram mất khi traffic burst dù `UdpRcvbufErrors` không tăng.

**Bằng chứng:** Driver báo `rx_missed_errors` và `rx_no_buffer` tăng ở một RX queue; CPU softirq trên core phục vụ queue đó cao; capture trên upstream switch cho thấy traffic tới port, còn capture sau NIC thiếu một phần burst.

**Nhận định:** Hướng ưu tiên là **NIC/driver RX queue, CPU/interrupt affinity hoặc khả năng xử lý burst trước UDP**. Tăng socket buffer có thể không giải quyết mất gói đã xảy ra ở NIC. Kiểm tra per-queue telemetry, IRQ/NAPI, offload và CPU scheduling theo quy trình; việc thay ring size/interrupt coalescing cần benchmark và kế hoạch rollback.

### Tình huống C — Chuyển UDP port sai trong Kubernetes

**Bối cảnh giả định:** Pod UDP receiver chạy cổng 9000. Trên node, ứng dụng được `kubectl exec` xác nhận có socket `0.0.0.0:9000`; Service lại chỉ khai báo `port: 9000, protocol: TCP`.

**Bằng chứng:** Client gửi UDP tới Service không có response ứng dụng; `kubectl get svc -o yaml` cho thấy Service protocol TCP, EndpointSlice và Pod listener UDP không khớp giao thức; truyền UDP trực tiếp tới endpoint trong lab có phản hồi.

**Nhận định:** Có bằng chứng **Service forwarding sai giao thức**, không phải socket receive buffer đầy. Cần phối hợp sửa Service `protocol: UDP` theo thiết kế được phê duyệt, kiểm tra NetworkPolicy và đường LB rồi đo lại từ client được phép. Không tăng `rmem_max` khi packet còn chưa được định tuyến đến UDP listener.

### Tình huống D — HTTP/3 chậm nhưng HTTP/2 tốt

**Bối cảnh giả định:** Từ mạng khách tại site A, HTTPS HTTP/2 qua TCP 443 tốt, trong khi HTTP/3 qua QUIC/UDP 443 timeout hoặc fallback. Từ site B, HTTP/3 hoạt động.

**Bằng chứng:** Firewall site A chặn UDP 443 ra ngoài theo chính sách; TCP 443 được cho phép. Server QUIC không ghi nhận UDP datagram tương ứng từ site A; socket drops ở server không tăng.

**Nhận định:** Lỗi được khoanh vùng vào **khả năng đi UDP 443 từ site A theo chính sách**, không có bằng chứng receive buffer server quá nhỏ. Đội vận hành phải xác định liệu HTTP/3 có phải yêu cầu nghiệp vụ tại site A hay fallback TCP là thiết kế mong đợi; không mở UDP 443 đại trà khi chưa đánh giá policy.

### Tình huống E — QUIC flow control hạn chế throughput, không có UDP drops

**Bối cảnh giả định:** Server QUIC nhận datagram đều, `RcvbufErrors`/NIC drops không tăng, nhưng tốc độ gửi stream của client giảm. Qlog/metric ghi nhiều sự kiện blocked bởi stream/connection flow control, trong khi RTT/loss ở mức tương đối ổn định. Consumer phía server đọc dữ liệu stream chậm do xử lý tuần tự.

**Nhận định:** Nghi vấn nằm ở **tốc độ tiêu thụ dữ liệu stream hoặc flow-control credit của QUIC**, không có bằng chứng socket UDP bị đầy. Cần đo app stream read rate, `MAX_DATA/MAX_STREAM_DATA`, queue/worker và backend; không giải quyết bằng cách tăng kernel socket buffer một cách tự động. Nếu dữ liệu cho thấy congestion control mới là giới hạn (cwnd/RTT/loss cao), nhánh điều tra cần chuyển sang path và congestion thay vì flow control.

### Tình huống F — Gói đến ứng dụng nhưng bộ đếm sự kiện vẫn thiếu

**Bối cảnh giả định:** Ứng dụng telemetry UDP đọc cùng số datagram như sender đã phát trong lab, socket drops không tăng, nhưng dashboard ghi thiếu 3% sự kiện.

**Bằng chứng:** Log parser/validation ghi từ chối một số message do schema lỗi; downstream queue ghi DB cũng bị bỏ có chủ đích khi dữ liệu hết TTL. Không có gap ở sequence datagram theo phép thử đã đồng bộ.

**Nhận định:** “Thiếu sự kiện” có thể nằm **sau khi đã đọc UDP**, ở tầng parse/queue/persistence. Đây là lý do phải tách receiver `recvmsg()` rate, parse success và durable store count; số liệu dashboard một mình không đủ kết luận network packet loss.

## 14. Mẫu ghi chép để bàn giao sự cố

~~~text
Thời điểm/múi giờ và phạm vi người dùng/site: ...
Giao thức và ứng dụng: UDP thuần / QUIC / HTTP/3 / khác: ...
Máy nguồn / IP:port nguồn / destination IP:port / transport: ...
Tên DNS, proxy/LB/NAT/ingress nếu có: ...
Host/node, interface, network namespace/container/pod: ...
UDP socket bind, PID, SO_REUSEPORT/worker count nếu biết: ...
Mốc t1, t2, cùng định nghĩa lưu lượng: ...
NIC RX packets/bytes/drops/missed/error (delta): ...
Kernel UdpInDatagrams/UdpInErrors/UdpRcvbufErrors/UdpNoPorts (delta): ...
Socket Recv-Q, skmem r/rb snapshot, skmem d delta: ...
SO_RCVBUF thực hoặc socket options; rmem_default/rmem_max: ...
Tốc độ sender (datagram/s, payload Mbit/s), packet-size distribution: ...
Tốc độ app recv (datagram/s), parse success, queue depth, DB write rate: ...
Nếu QUIC: ACKed/lost, RTT, cwnd, PTO, flow-control blocked, stream read rate: ...
Capture: tại sender, gateway, NIC, pod, socket/app; số gói capture dropped: ...
Biến đối chứng: site, node, workload, IPv4/IPv6, UDP/TCP, LB: ...
Giả thuyết ưu tiên, bằng chứng và điều chưa loại trừ: ...
Phép thử phân biệt tiếp theo, đội phụ trách, giới hạn an toàn: ...
~~~

**Quy tắc bàn giao:** “`UdpRcvbufErrors` tăng 9.600 trong 2 phút tại namespace của collector, cùng lúc app read rate giảm và socket queue gần ngưỡng” là mô tả có thể kiểm chứng. “Mạng mất 9.600 packet vì buffer nhỏ” là kết luận quá mức khi chưa biết có bao nhiêu socket, traffic thực của ứng dụng và số packet đầu phát gửi.

Không đính kèm packet payload nhạy cảm, thông tin người dùng, token, cookie, khóa mã hóa QUIC/TLS hoặc file trace chưa được kiểm soát. Chỉ thu thập trên thiết bị, interface và ứng dụng có quyền; hạn chế lưu trữ log/pcap và áp dụng chính sách dữ liệu nội bộ.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** `ss -u -a -m` trên Linux cho `UNCONN 0.0.0.0:9000`. Có phải UDP server chưa lắng nghe?

**Đáp án:** Không. UDP không có `LISTEN/accept()` như TCP; `UNCONN` có thể là socket đã bind hợp lệ. Kiểm tra IP/port/namespace, app `recvmsg()` và phản hồi giao thức thật.

**Câu 2.** `UdpRcvbufErrors` tăng 5.000 và `UdpInErrors` tăng 5.200. Có được kết luận 10.200 datagram lỗi?

**Đáp án:** Không. `UdpInErrors` là thống kê tổng hợp và có thể bao gồm `RcvbufErrors`. Phải xem định nghĩa/counter cụ thể và không cộng các tập trùng.

**Câu 3.** `rx_dropped` NIC bằng 0 nhưng `UdpRcvbufErrors` tăng. Có mâu thuẫn không?

**Đáp án:** Không. Gói có thể qua NIC thành công rồi bị bỏ ở UDP receive socket vì memory pressure hoặc app đọc chậm.

**Câu 4.** `skmem rb=4194304` có nghĩa socket nhận chính xác 4 MiB UDP payload trước khi drop?

**Đáp án:** Không. Linux hạch toán socket memory gồm overhead; `SO_RCVBUF` còn có cơ chế nhân đôi giá trị yêu cầu và các giới hạn khác. Dung lượng payload/packet thực phụ thuộc kích thước datagram, overhead và áp lực bộ nhớ.

**Câu 5.** Receiver nhận 40.000 datagram/s nhưng app chỉ đọc 30.000 datagram/s. Nếu lưu lượng kéo dài không đổi và không có cơ chế giảm tốc, điều gì sẽ xảy ra?

**Đáp án:** Lượng tồn trong receive queue có xu hướng tăng khoảng 10.000 datagram/s cho tới khi bị giới hạn và phát sinh drop. Tăng buffer chỉ tăng khả năng hấp thụ burst, không giải quyết chênh lệch bền vững.

**Câu 6.** TCP 443 thành công, UDP 443 thất bại. Có thể nói HTTP/3 hoạt động tốt vì HTTPS tốt?

**Đáp án:** Không. HTTP/3 thông thường chạy trên QUIC/UDP 443, còn HTTP/2 có thể chạy TCP 443. Cần xác minh UDP path, HTTP/3 handshake/protocol thực và khả năng fallback.

**Câu 7.** `tcpdump` in “dropped by kernel: 300” nhưng `UdpRcvbufErrors` không tăng. Có thể kết luận UDP app mất 300 datagram?

**Đáp án:** Không. “Dropped by kernel” của tcpdump thường mô tả packet bị mất trong **đường thu capture**, không phải drop tại socket ứng dụng. Cần đọc counters và telemetry của đúng app.

**Câu 8.** QUIC qlog ghi nhiều packet lost nhưng `UdpRcvbufErrors` bằng 0. Có chứng minh đường mạng hoàn toàn không mất gói?

**Đáp án:** Không. QUIC loss inference còn phụ thuộc ACK, retransmission/reordering, congestion và mất ở các hop khác. Socket buffer không đầy không loại trừ mất gói trên đường.

**Câu 9.** Kubernetes Service đã có A record, pod có UDP socket cổng 9000, nhưng Service khai báo `protocol: TCP`. Nên điều tra ở đâu trước?

**Đáp án:** Kiểm tra protocol/port/targetPort của Service/EndpointSlice và policy/LB, bởi tên DNS và pod socket không chứng minh Service đang chuyển lưu lượng **UDP**.

**Câu 10.** QUIC flow-control blocked tăng còn kernel UDP drop không tăng. Có nên tăng `rmem_max` ngay?

**Đáp án:** Chưa. Kiểm tra stream/connection credit, tốc độ app đọc stream, worker/queue và telemetry QUIC. Flow control khác với bộ đệm UDP của kernel.

**Câu 11.** Vì sao throughput 100 Mbit/s gồm nhiều datagram nhỏ có thể gây tải CPU lớn hơn 100 Mbit/s gồm datagram lớn?

**Đáp án:** Nhiều datagram nhỏ có packet/second cao hơn, tăng số lần xử lý packet, metadata, interrupt/poll, syscall hoặc parse; throughput theo bit/giây không phản ánh trực tiếp năng lực xử lý packet/giây.

**Câu 12.** Vì sao không thể lấy `UdpInDatagrams` toàn host trừ số event app ghi DB để kết luận packet loss?

**Đáp án:** Hai metric khác tầng, phạm vi và định nghĩa: kernel có thể đếm nhiều socket, app có thể parse một datagram thành nhiều event hoặc loại message hợp lệ theo policy. Cần chỉ số cùng luồng, cùng cửa sổ và instrumentation tại ranh giới đo.

**Bài thực hành cuối bài:** Trong lab được phép, chọn một UDP receiver hoặc QUIC server có khả năng xuất metric. Đo **hai cửa sổ**: lưu lượng bình thường và một burst an toàn đã được phê duyệt. Ở mỗi cửa sổ ghi IP:port/protocol, network namespace, socket `Recv-Q/skmem`, delta `UdpRcvbufErrors/NoPorts/InErrors`, NIC drops, sender datagram/s và receiver app read/s; nếu là QUIC ghi thêm RTT/loss/flow-control/HTTP3 status. Tính tốc độ và nêu **ít nhất hai giả thuyết cạnh tranh** cho bất kỳ dữ liệu bị thiếu. Kết luận đạt yêu cầu khi phân biệt được **gói chưa tới NIC**, **gói bị bỏ trước/ở socket**, **gói đã đọc nhưng xử lý chậm** và **hạn chế do transport QUIC**, kèm phép đo tiếp theo có thể bác bỏ giả thuyết mà không làm gián đoạn hệ thống sản xuất.
