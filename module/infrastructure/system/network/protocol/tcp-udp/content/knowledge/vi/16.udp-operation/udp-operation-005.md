# Tràn bộ đệm nhận và mất gói trong máy đích

UDP gửi datagram độc lập và không có cơ chế flow control ở tầng vận chuyển. Khi datagram đến nhanh hơn tốc độ ứng dụng đọc socket, các datagram được xếp trong hàng đợi nhận của kernel. Nếu hàng đợi hoặc tài nguyên mạng liên quan đầy, máy đích có thể loại bỏ datagram trước khi ứng dụng nhận được. Hiện tượng này thường được gọi là **receive buffer overflow** hoặc socket receive queue drop.

Mất datagram ở máy đích không nhất thiết có nghĩa packet đã mất trên đường truyền. Packet có thể đã đến card mạng và được kernel xử lý, nhưng bị loại bỏ ở hàng đợi socket vì ứng dụng đọc chậm, bộ đệm quá nhỏ hoặc máy đang thiếu tài nguyên. Ngược lại, packet cũng có thể bị mất trước khi đến máy đích do mạng, firewall, checksum hoặc IP reassembly.

Sau bài học, bạn có thể:

- Mô tả đường đi của UDP datagram từ NIC đến hàng đợi socket và ứng dụng.
- Phân biệt mất gói trên mạng, drop trong kernel và datagram bị ứng dụng đọc thiếu.
- Giải thích vì sao tốc độ đọc chậm hoặc burst dữ liệu làm đầy receive buffer.
- Kiểm tra và điều chỉnh `SO_RCVBUF` theo tải thực tế.
- Nhận biết datagram bị truncate khi buffer của lần `recvfrom()` nhỏ hơn datagram.
- Dùng sequence number ở tầng ứng dụng để đo khoảng trống và tỷ lệ mất datagram.
- Quan sát drop bằng `ss`, `netstat`, `nstat`, Wireshark, tcpdump và công cụ Windows.
- Thiết kế batching, queue có giới hạn và chính sách xử lý khi quá tải.

## 1. Đường đi của một UDP datagram trong máy nhận

Một datagram đi qua nhiều lớp trước khi ứng dụng nhận được. Tùy hệ điều hành và driver, chi tiết nội bộ có thể khác nhau, nhưng mô hình khái quát như sau:

```text
Mạng
  |
  v
NIC receive ring / driver
  |
  v
Kernel networking backlog và IP processing
  |
  +--> kiểm tra IP, checksum và tái lắp fragment nếu cần
  |
  v
UDP demultiplexing theo địa chỉ/cổng socket
  |
  v
Socket receive queue / receive buffer
  |
  v
recvfrom() / recvmsg() / async receive
  |
  v
Ứng dụng xử lý datagram
```

Datagram có thể bị drop ở nhiều điểm:

- NIC không có đủ descriptor hoặc ring buffer để nhận packet.
- Driver hoặc kernel backlog bị quá tải.
- IP loại bỏ packet do lỗi header, checksum hoặc không tái lắp được fragment.
- UDP không tìm được socket phù hợp hoặc packet bị chính sách firewall loại bỏ.
- Socket receive queue đầy, không còn chỗ xếp datagram.
- Ứng dụng nhận datagram vào buffer quá nhỏ, làm payload bị truncate ở tầng API.

Các điểm drop này có nguyên nhân và bộ đếm khác nhau. Chỉ nhìn thấy ứng dụng thiếu datagram chưa đủ để kết luận socket receive buffer bị tràn.

## 2. Vì sao UDP receive buffer bị đầy?

UDP không yêu cầu sender chờ receiver xác nhận từng datagram. Sender có thể tiếp tục gửi theo tốc độ của nó, trong khi receiver phải xử lý lượng dữ liệu đến. Kernel giữ datagram trong hàng đợi socket cho đến khi ứng dụng đọc chúng.

Nếu tốc độ đến cao hơn tốc độ đọc trong một khoảng thời gian đủ dài, số datagram chờ tăng lên. Khi dung lượng receive buffer đã cấp cho socket không còn đủ, kernel thường loại bỏ datagram mới đến socket đó và tăng bộ đếm drop/error tương ứng.

Ví dụ:

- Sender gửi trung bình 20.000 datagram/giây.
- Mỗi datagram có payload 800 byte.
- Ứng dụng receiver chỉ đọc và xử lý được 12.000 datagram/giây.
- Hàng đợi tăng thêm khoảng 8.000 datagram mỗi giây trong khi burst kéo dài.

Nếu tính riêng payload, chênh lệch là khoảng 6,4 MB/s. Nhưng dung lượng socket cần thiết thường lớn hơn tổng payload vì mỗi datagram còn có metadata và chi phí quản lý bộ nhớ kernel. Vì vậy, không thể lấy kích thước payload nhân số datagram rồi coi đó là kích thước buffer chính xác.

Những nguyên nhân thường gặp:

- Ứng dụng gọi `recvfrom()` không đủ thường xuyên.
- Một luồng vừa nhận vừa xử lý công việc nặng, chẳng hạn ghi đĩa hoặc giải mã.
- CPU bị quá tải, thread bị block hoặc event loop bị chiếm lâu.
- Sender gửi burst lớn trong thời gian ngắn dù tốc độ trung bình có vẻ thấp.
- Có quá nhiều socket hoặc tiến trình cạnh tranh CPU và bộ nhớ.
- Receive buffer được cấu hình quá nhỏ so với burst và thời gian ứng dụng không thể đọc.
- Ứng dụng nhận dữ liệu rồi đẩy vào hàng đợi nội bộ không giới hạn, làm tăng RAM dù socket queue chưa đầy.

## 3. Burst quan trọng không kém tốc độ trung bình

Một receiver có thể xử lý đủ tốc độ trung bình nhưng vẫn mất datagram nếu sender gửi thành burst vượt dung lượng buffer tạm thời.

Ví dụ, ứng dụng nhận có thể xử lý 10.000 datagram mỗi giây. Sender cũng chỉ gửi trung bình 10.000 datagram mỗi giây, nhưng phát 5.000 datagram trong 50 ms rồi im lặng 450 ms. Nếu buffer không đủ chứa burst 5.000 datagram trong lúc ứng dụng chưa kịp đọc, một phần packet có thể bị drop dù tốc độ trung bình hai bên bằng nhau.

```text
Tốc độ đến
   ^
   |       ███████████████                 ███████████████
   |       ███████████████                 ███████████████
   |_______███████████████_________________███████████████___> thời gian
             burst 1                         burst 2

Ứng dụng đọc đều; receive queue phải hấp thụ phần burst vượt tốc độ đọc.
```

Do đó, khi thiết kế buffer cần đo:

- Tốc độ datagram trung bình và cao điểm.
- Kích thước payload và phân bố kích thước datagram.
- Độ dài burst và khoảng cách giữa các burst.
- Thời gian dài nhất ứng dụng có thể không đọc socket.
- Chi phí bộ nhớ thực tế cho mỗi datagram trong kernel.

Tăng buffer có thể hấp thụ burst ngắn, nhưng không giải quyết được tình trạng sender liên tục nhanh hơn receiver. Nếu chênh lệch kéo dài, buffer cuối cùng vẫn đầy.

## 4. Receive buffer khác buffer của một lần recv

Hai loại dung lượng thường bị nhầm:

- **Socket receive buffer (`SO_RCVBUF`):** dung lượng kernel dành để xếp các datagram đang chờ ứng dụng đọc.
- **Buffer truyền cho `recvfrom()` hoặc `recvmsg()`:** vùng nhớ ứng dụng dùng để nhận payload của một datagram cụ thể.

Nếu socket receive queue đầy, kernel có thể drop datagram trước khi ứng dụng gọi hàm nhận. Nếu socket queue còn chỗ nhưng buffer của lần `recvfrom()` quá nhỏ, ứng dụng có thể chỉ nhận được phần đầu của datagram; phần còn lại bị cắt bỏ theo ngữ nghĩa API.

Ví dụ, datagram có payload 1.400 byte nhưng ứng dụng gọi `recvfrom(512)`. Ứng dụng chỉ nhận tối đa 512 byte. Datagram vẫn được lấy khỏi hàng đợi; phần payload còn lại không được trả về trong lần đọc tiếp theo như một datagram thứ hai.

Với UDP, mỗi lần nhận tương ứng tối đa một datagram. Nếu ứng dụng cần giữ toàn bộ payload, buffer của lần nhận phải đủ lớn cho kích thước datagram tối đa mà giao thức cho phép. `recvmsg()` trên nhiều nền tảng có thể cung cấp cờ báo truncation như `MSG_TRUNC`; chi tiết phụ thuộc API và hệ điều hành.

## 5. UDP không có flow control để yêu cầu sender chậm lại

TCP quảng bá receive window (`rwnd`) để báo cho peer biết còn bao nhiêu dung lượng nhận. Khi ứng dụng TCP đọc chậm, `rwnd` có thể giảm về 0 và sender tạm dừng dữ liệu mới.

UDP không có trường receive window và không có cơ chế flow control tích hợp. Khi socket nhận gần đầy, kernel không gửi thông báo chuẩn nào yêu cầu sender giảm tốc độ. Sender có thể tiếp tục phát datagram; receiver phải đọc kịp, tăng khả năng hấp thụ burst hoặc chấp nhận mất dữ liệu.

| Tình huống | TCP | UDP |
|---|---|---|
| Ứng dụng nhận đọc chậm | Receive window giảm, có thể về 0 | Datagram có thể tích lũy trong queue rồi bị drop |
| Báo dung lượng nhận cho sender | Có `rwnd` trong TCP header | Không có cơ chế tương đương ở UDP |
| Tự retransmit khi mất dữ liệu | TCP retransmit byte chưa được ACK | UDP không retransmit datagram |
| Giữ thứ tự dữ liệu | Giao byte stream theo thứ tự | Không bảo đảm thứ tự datagram |
| Điều tiết tốc độ | Flow control và congestion control TCP | Ứng dụng hoặc giao thức phía trên tự điều tiết |

Vì vậy, ứng dụng UDP thường cần một chính sách riêng: giới hạn tốc độ, phản hồi congestion, giảm chất lượng, bỏ dữ liệu cũ hoặc gửi lại những thông điệp quan trọng nếu giao thức cho phép.

## 6. Phân biệt mất gói trên mạng và drop tại socket

Một datagram không xuất hiện trong ứng dụng có thể đã mất ở nhiều nơi. Cần đặt điểm quan sát để khoanh vùng:

| Quan sát | Khả năng |
|---|---|
| Sender ghi nhận đã gửi, capture gần sender không thấy packet | Packet có thể chưa được phát ra NIC hoặc capture không đúng giao diện |
| Capture ở sender có packet, capture ở receiver không có | Packet có thể mất trên đường truyền, bị firewall hoặc thiết bị trung gian loại bỏ |
| Capture tại NIC/host receiver có packet, ứng dụng không nhận | Có thể bị drop trong kernel/socket, không có socket phù hợp hoặc ứng dụng chưa đọc |
| Ứng dụng nhận datagram nhưng payload ngắn hơn kích thước dự kiến | Có thể bị truncate do buffer nhận của ứng dụng quá nhỏ hoặc framing sai |
| UDP checksum không hợp lệ tại receiver | Datagram có thể bị loại bỏ ở tầng UDP trước khi vào socket |
| IP fragment không đầy đủ | IP reassembly thất bại; UDP không nhận được datagram hoàn chỉnh |

Capture trên host receiver thường được thực hiện ở một điểm trong network stack trước khi ứng dụng lấy dữ liệu khỏi socket. Vì thế, thấy packet trong Wireshark trên máy đích không chứng minh `recvfrom()` đã nhận được packet đó. Cần kết hợp bộ đếm kernel và số liệu ứng dụng.

## 7. Dùng sequence number ở tầng ứng dụng để đo mất datagram

UDP không có sequence number trong header UDP. Nếu cần phát hiện datagram bị mất, ứng dụng hoặc giao thức phía trên có thể thêm sequence number vào payload.

Ví dụ header ứng dụng đơn giản:

```text
+------------------+-------------------+-------------------+
| Message ID (32b) | Sequence (32b)    | Payload ...       |
+------------------+-------------------+-------------------+
```

Receiver theo dõi sequence number để nhận biết:

- Khoảng trống: có thể đã mất một hoặc nhiều datagram.
- Số lặp: datagram bị gửi trùng hoặc ứng dụng retransmit.
- Đến sai thứ tự: datagram đến không theo thứ tự gửi.
- Độ trễ: timestamp ứng dụng có thể giúp ước lượng thời gian từ lúc gửi đến lúc nhận nếu đồng hồ và cách đo phù hợp.

Không nên kết luận một sequence gap chắc chắn là mất trên mạng. Datagram có thể đang đến trễ và xuất hiện sau đó. Ứng dụng cần quy định thời gian chờ reordering, cách xử lý duplicate và thời điểm chốt một datagram là mất.

Ví dụ Python tạo sequence number 32 bit:

```python
import socket
import struct

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sequence = 0

payload = b"sensor-reading"
message = struct.pack("!I", sequence) + payload
sock.sendto(message, ("198.51.100.100", 9000))
```

Receiver có thể dùng `struct.unpack("!I", data[:4])` để lấy sequence number. Trong ứng dụng thật, cần xử lý wrap-around, xác thực độ dài payload và phân biệt message ID giữa các phiên hoặc sender.

## 8. Điều chỉnh SO_RCVBUF

`SO_RCVBUF` yêu cầu hệ điều hành cấp dung lượng receive buffer cho socket. Tăng giá trị có thể giúp hấp thụ burst hoặc khoảng thời gian ứng dụng tạm thời không đọc. Tuy nhiên, kích thước được yêu cầu và dung lượng kernel thực tế cấp có thể chịu giới hạn hệ thống và cách triển khai.

Trên Linux, kernel thường áp dụng giới hạn `net.core.rmem_max` cho giá trị mà ứng dụng có thể yêu cầu qua `SO_RCVBUF`. Linux cũng có thể báo kích thước đọc lại khác giá trị yêu cầu do cách tính overhead và bookkeeping của socket. Không nên giả định con số cấu hình bằng đúng số byte payload có thể xếp.

Ví dụ Python:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# Yêu cầu receive buffer 4 MiB; giá trị thực tế phụ thuộc OS và giới hạn hệ thống.
requested = 4 * 1024 * 1024
sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, requested)

actual = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
print("SO_RCVBUF reported by OS:", actual)

sock.bind(("0.0.0.0", 9000))
```

Nên đọc lại giá trị sau khi đặt để biết hệ điều hành báo gì. Đây vẫn không phải phép đo trực tiếp dung lượng payload hữu dụng; cần theo dõi drop counter dưới tải thực tế.

### 8.1. Xem giới hạn trên Linux

```bash
sysctl net.core.rmem_default
sysctl net.core.rmem_max
```

Hai giá trị này là mặc định và giới hạn chung liên quan đến receive buffer. Việc thay đổi sysctl ảnh hưởng phạm vi hệ thống và có thể làm tăng bộ nhớ tiêu thụ khi có nhiều socket. Hãy đo trước và thay đổi trong môi trường kiểm soát.

### 8.2. Vì sao không nên chỉ tăng buffer?

Nếu sender liên tục gửi 30.000 datagram/giây còn receiver chỉ đọc được 10.000, buffer lớn hơn chỉ kéo dài thời gian trước khi đầy. Khi hệ thống có hàng nghìn socket, tăng buffer mỗi socket còn có thể làm mức tiêu thụ bộ nhớ tối đa tăng rất lớn.

Tăng buffer phù hợp để hấp thụ burst ngắn có giới hạn. Nếu tốc độ trung bình đến lâu dài cao hơn tốc độ xử lý, cần điều tiết sender, tăng năng lực xử lý hoặc chủ động loại bỏ dữ liệu theo chính sách ứng dụng.

## 9. Tăng tốc độ đọc mà không tạo hàng đợi vô hạn

Một cách giảm socket drop là làm ứng dụng đọc datagram đều và nhanh hơn. Tuy nhiên, đọc nhanh rồi đẩy toàn bộ dữ liệu vào queue không giới hạn chỉ chuyển điểm quá tải từ kernel sang bộ nhớ ứng dụng.

Thiết kế nên dùng hàng đợi có giới hạn:

1. Task nhận UDP đọc datagram từ socket.
2. Task kiểm tra header, sequence number và độ dài.
3. Datagrams được đưa vào queue nội bộ có dung lượng giới hạn.
4. Worker lấy datagram và xử lý.
5. Khi queue đầy, ứng dụng áp dụng chính sách rõ ràng: drop dữ liệu cũ, drop dữ liệu mới, giảm tốc sender hoặc giảm chất lượng.

Với dữ liệu thời gian thực như telemetry hoặc âm thanh, dữ liệu mới đôi khi có giá trị hơn dữ liệu cũ. Có thể chọn drop-oldest để tránh xử lý backlog đã lỗi thời. Với dữ liệu giao dịch, drop có thể không chấp nhận được; cần ACK/retry ở tầng ứng dụng hoặc dùng một giao thức tin cậy hơn.

Ví dụ Python với queue giới hạn và chính sách bỏ datagram mới khi đầy:

```python
import queue
import socket
import threading

incoming = queue.Queue(maxsize=1024)
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))


def receive_loop():
    while True:
        data, peer = sock.recvfrom(2048)
        try:
            incoming.put_nowait((data, peer))
        except queue.Full:
            # Ghi metric/log có giới hạn; tránh log từng packet gây quá tải.
            record_application_drop()


def worker_loop():
    while True:
        data, peer = incoming.get()
        try:
            process_datagram(data, peer)
        finally:
            incoming.task_done()


threading.Thread(target=receive_loop, daemon=True).start()
threading.Thread(target=worker_loop, daemon=True).start()
```

Đây là ví dụ cấu trúc; ứng dụng thực tế cần có cơ chế dừng thread, xử lý lỗi socket, quản lý số worker và metric. `recvfrom(2048)` cũng đặt giới hạn buffer payload của một lần nhận; nếu datagram có thể lớn hơn, cần chọn kích thước phù hợp và phát hiện truncation theo API nền tảng.

## 10. Batch receive và giảm overhead

Nếu packet rate cao, chi phí một system call cho mỗi datagram có thể trở thành giới hạn. Một số hệ điều hành cung cấp API nhận nhiều datagram trong một lần gọi, chẳng hạn `recvmmsg()` trên Linux. Các framework async hoặc thư viện networking cũng có thể hỗ trợ batching.

Batching giúp:

- Giảm số lần chuyển user/kernel mode.
- Giảm overhead gọi hàm và đánh thức thread.
- Cho phép ứng dụng xử lý một nhóm datagram liên tiếp.
- Cải thiện khả năng bắt kịp burst ngắn.

Nhưng batch quá lớn có thể tăng độ trễ xử lý từng datagram và làm ứng dụng giữ dữ liệu lâu hơn trước khi xử lý. Hãy đo batch size, packet rate, CPU và latency đầu-cuối.

Trên Linux, `recvmmsg()` có thể nhận nhiều message vào một mảng `mmsghdr`. API này đặc thù Linux; ứng dụng portable có thể dùng abstraction của thư viện networking. Không nên giả định batching loại bỏ được mọi drop nếu CPU hoặc downstream worker vẫn quá tải.

## 11. Phân tích drop trên Linux

### 11.1. Thống kê UDP tổng hợp

```bash
# Thống kê UDP từ netstat
netstat -su

# Bộ đếm kernel theo thời gian
nstat -az | grep -E 'UdpInErrors|UdpRcvbufErrors|UdpInDatagrams|UdpNoPorts'
```

Các bộ đếm thường hữu ích:

- `UdpInDatagrams`: số datagram UDP được chuyển lên xử lý nhận thành công theo cách bộ đếm của kernel định nghĩa.
- `UdpInErrors`: tổng lỗi nhận UDP, có thể bao gồm nhiều loại lỗi.
- `UdpRcvbufErrors`: lỗi liên quan đến không đủ receive buffer để xếp datagram.
- `UdpNoPorts`: datagram đến cổng không có socket phù hợp.

Ý nghĩa và cách nhóm bộ đếm có thể khác theo kernel. Hãy đọc tài liệu của phiên bản đang chạy và so sánh chênh lệch trước/sau trong cùng khoảng đo. `UdpInErrors` tăng không đồng nghĩa mọi lỗi đều do socket receive buffer.

### 11.2. Kiểm tra socket bằng ss

```bash
# Liệt kê UDP socket
ss -u -a

# Xem thêm thông tin bộ nhớ socket
ss -u -a -m

# Lọc socket đang bind cổng 9000
ss -u -a -m '( sport = :9000 )'
```

Đầu ra có thể hiển thị `Recv-Q`, thông tin bộ nhớ socket (`skmem`) và giới hạn liên quan. `Recv-Q` tăng liên tục trong khi ứng dụng không đọc kịp là dấu hiệu queue tích lũy. Tuy nhiên, một lần quan sát không đủ chứng minh drop; cần xem bộ đếm và xu hướng theo thời gian.

### 11.3. Phân biệt drop ở socket với drop trước socket

Nếu `UdpRcvbufErrors` tăng trong lúc tải, đó là bằng chứng mạnh cho thấy socket receive buffer đang bị thiếu dung lượng ở phạm vi kernel ghi nhận. Nếu bộ đếm này không tăng nhưng ứng dụng vẫn thiếu sequence number, hãy kiểm tra NIC, driver, softnet backlog, IP reassembly, firewall và đường mạng.

Không nên chỉ tăng `SO_RCVBUF` khi bộ đếm chỉ ra drop ở NIC hoặc IP layer. Mỗi lớp cần công cụ và cách khắc phục riêng.

## 12. Phân tích bằng Wireshark và tcpdump

### 12.1. Wireshark

Lọc datagram theo cổng:

```text
udp.port == 9000
```

Nếu payload có sequence number ứng dụng, dùng Decode As hoặc protocol dissector phù hợp để hiển thị trường sequence. So sánh sequence giữa sender và receiver để tìm khoảng trống, datagram lặp và datagram đến sai thứ tự.

Wireshark không thể suy ra chính xác socket drop chỉ từ một packet capture. Nếu capture ở receiver thấy datagram nhưng ứng dụng không nhận, đối chiếu `UdpRcvbufErrors`, socket queue và log sequence number của ứng dụng.

### 12.2. tcpdump

```bash
# Bắt UDP đến cổng 9000
sudo tcpdump -nn -i any 'udp port 9000' -s 0 -w udp-receive.pcap

# Xem nhanh địa chỉ, cổng và kích thước
sudo tcpdump -nn -vv 'udp port 9000'
```

Để xác định packet mất trên đường truyền, bắt cùng lúc tại sender và receiver nếu có thể. Nếu sender capture có sequence 100, 101, 102 nhưng receiver capture chỉ có 100 và 102, packet 101 có thể mất trước điểm bắt receiver. Nếu receiver capture có đủ 100, 101, 102 nhưng ứng dụng chỉ ghi nhận 100 và 102, cần điều tra các lớp bên trong host nhận.

## 13. Chẩn đoán trên Windows

Trên Windows, có thể bắt đầu bằng thống kê UDP và endpoint:

```powershell
# Thống kê UDP tổng hợp
netstat -s -p udp

# Liệt kê UDP endpoint và PID sở hữu
Get-NetUDPEndpoint |
    Format-Table LocalAddress, LocalPort, OwningProcess

# Tra tiến trình
Get-Process -Id 4240
```

`Get-NetUDPEndpoint` giúp xác định tiến trình đang bind cổng, nhưng không hiển thị đầy đủ độ sâu receive queue của từng socket. Để điều tra drop sâu hơn, có thể dùng Windows Performance Recorder/Analyzer, ETW networking provider, `pktmon` hoặc Wireshark/Npcap tùy môi trường.

Ví dụ bắt packet bằng `pktmon` cần được điều chỉnh theo phiên bản Windows và quyền quản trị:

```powershell
pktmon start --capture --comp nics --pkt-size 0
# Tái hiện tải UDP trong khoảng thời gian ngắn
pktmon stop
pktmon etl2pcap PktMon.etl --out udp-receive.pcapng
```

Tên file ETL mặc định và tham số có thể khác theo phiên bản. Kiểm tra `pktmon help` trên máy đích trước khi dùng trong môi trường vận hành. Capture ở NIC vẫn cần đối chiếu với metric ứng dụng để xác định socket có nhận datagram hay không.

## 14. Thử nghiệm tái hiện receive buffer overflow

Có thể dùng `iperf3` ở chế độ UDP để tạo lưu lượng thử nghiệm trong mạng được phép. Trên máy nhận:

```bash
iperf3 -s
```

Trên máy gửi, phát UDP đến cổng mặc định của iperf3 với tốc độ thử nghiệm:

```bash
iperf3 -c 198.51.100.110 -u -b 50M -t 20 -l 1200
```

Thử nghiệm cần được thực hiện trong lab hoặc cửa sổ đã được cho phép vì UDP load test có thể làm nghẽn liên kết và ảnh hưởng dịch vụ khác. Tăng tốc độ từng bước, theo dõi loss, CPU, socket queue và drop counters. Không nên bắt đầu ở tốc độ cao nhất.

Một phép thử có kiểm soát:

1. Ghi lại bộ đếm UDP và socket memory trước khi chạy.
2. Chạy một mức bitrate thấp để xác định baseline.
3. Tăng bitrate hoặc tạo burst theo từng bước.
4. Theo dõi loss ở iperf3, `UdpRcvbufErrors`, `Recv-Q` và CPU receiver.
5. Tăng `SO_RCVBUF` trong một lượt thử riêng để xem burst tolerance thay đổi thế nào.
6. Tăng tốc độ đọc hoặc batching trong lượt khác để đo tác động.
7. So sánh số liệu trước/sau và khôi phục cấu hình thử nghiệm nếu không phù hợp.

Iperf3 loss là ước lượng dựa trên datagram thử nghiệm và sequence number của chính công cụ. Nó không xác định packet mất ở NIC, kernel hay mạng; cần kết hợp capture và bộ đếm hệ thống.

## 15. Chính sách ứng dụng khi quá tải

Không phải ứng dụng UDP nào cũng cần giữ mọi datagram. Chính sách nên dựa trên ý nghĩa dữ liệu:

| Loại dữ liệu | Khi quá tải có thể chọn | Lưu ý |
|---|---|---|
| Telemetry định kỳ | Gộp mẫu, drop dữ liệu cũ hoặc chỉ giữ mẫu mới nhất | Tránh xử lý backlog đã lỗi thời |
| Audio/video thời gian thực | Drop frame/datagram quá hạn, giảm bitrate hoặc chất lượng | Retransmit có thể đến quá muộn để còn giá trị |
| Discovery/broadcast | Giới hạn tốc độ và xử lý trùng | Không để burst discovery chiếm hết queue |
| Giao dịch hoặc lệnh quan trọng | ACK/retry ở tầng ứng dụng, sequence ID và idempotency | Cần phát hiện mất và tránh thực hiện lặp |
| Log/metrics | Sampling, batching hoặc spool có giới hạn | Cần cân bằng giữa mất log và áp lực bộ nhớ |

Nếu giao thức có feedback, receiver có thể báo mức tải, tỷ lệ mất hoặc tốc độ khuyến nghị để sender giảm bitrate. Feedback phải được thiết kế chống giả mạo và có cơ chế tránh dao động quá nhanh. Nếu không thể thay đổi sender, receiver cần chính sách drop có chủ đích và metric rõ ràng.

## 16. Checklist điều tra datagram bị mất ở máy đích

1. **Thêm sequence number ứng dụng:** xác định chính xác datagram nào không đến tầng ứng dụng.
2. **Capture ở sender:** xác nhận sender đã phát datagram ra điểm quan sát.
3. **Capture ở receiver:** xác định datagram có đến giao diện/host hay không.
4. **Kiểm tra UDP/IP counters:** tìm `UdpRcvbufErrors`, `UdpInErrors`, NIC drop và softnet drop.
5. **Kiểm tra socket:** xem `Recv-Q`, `SO_RCVBUF`, PID và số socket đang mở.
6. **Kiểm tra tốc độ đọc:** đo datagram/giây, byte/giây và thời gian ứng dụng không gọi receive.
7. **Kiểm tra burst:** xem phân bố packet rate theo mili giây, không chỉ throughput trung bình.
8. **Kiểm tra truncation:** xác nhận buffer của `recvfrom()` đủ lớn cho datagram và API không báo `MSG_TRUNC`.
9. **Kiểm tra tài nguyên:** CPU, thread scheduling, disk I/O, memory pressure và queue nội bộ.
10. **Thử thay đổi riêng từng yếu tố:** receive buffer, batch receive, worker count, rate limiting hoặc drop policy.
11. **Đo lại:** so sánh sequence gap, drop counters, latency và mức sử dụng tài nguyên dưới cùng tải.

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Receiver capture có đủ packet nhưng `UdpRcvbufErrors` tăng | Socket receive queue bị đầy | Tăng tốc đọc, điều chỉnh buffer có kiểm soát, giảm burst |
| Receiver capture có packet nhưng ứng dụng thiếu sequence | Drop trong host, socket không đúng hoặc lỗi ứng dụng | Kiểm tra counters, bind, socket queue và receive loop |
| Sender capture có packet, receiver capture không có | Mất trên mạng hoặc thiết bị trung gian | Kiểm tra route, firewall, NIC và capture các điểm giữa |
| `Recv-Q` tăng liên tục | Ứng dụng đọc chậm hơn tốc độ đến | Tối ưu receive loop, batching hoặc worker scheduling |
| Payload ứng dụng ngắn hơn datagram dự kiến | Receive buffer của lần đọc quá nhỏ | Tăng buffer của `recvfrom()` và kiểm tra truncation |
| `UdpInErrors` tăng nhưng `UdpRcvbufErrors` không tăng | Có lỗi UDP khác như checksum/length hoặc lỗi nhận khác | Xem thống kê chi tiết và capture tại receiver |
| Drop chỉ xảy ra trong burst | Buffer hoặc khả năng xử lý đỉnh không đủ | Giới hạn burst, batch receive hoặc tăng buffer theo đo đạc |

## 17. Những nhầm lẫn thường gặp

- **“Ứng dụng thiếu datagram nghĩa là mạng đã mất packet.”** Packet có thể đến host nhưng bị drop trong kernel hoặc socket queue.
- **“Tăng SO_RCVBUF giải quyết mọi loại drop.”** Nó không sửa drop ở NIC, firewall, IP reassembly hoặc lỗi checksum.
- **“Tốc độ trung bình thấp hơn năng lực receiver thì không thể mất gói.”** Burst ngắn vẫn có thể làm đầy buffer.
- **“Buffer của recvfrom là socket receive buffer.”** Một cái là vùng nhớ của lần đọc; cái kia là queue kernel giữ datagram đang chờ.
- **“recvfrom(512) sẽ trả phần còn lại ở lần gọi sau.”** UDP giữ ranh giới datagram; payload dư có thể bị truncate và mất phần còn lại.
- **“UDP tự yêu cầu sender giảm tốc độ khi queue đầy.”** UDP không có receive window hay flow control tích hợp.
- **“Wireshark thấy packet trên máy đích chứng minh ứng dụng nhận được.”** Capture có thể diễn ra trước khi socket enqueue hoặc trước khi ứng dụng đọc.
- **“Tăng số worker luôn làm throughput tốt hơn.”** Worker quá nhiều có thể tăng tranh chấp CPU, context switch và lock contention.
- **“Drop counter bằng 0 chứng minh không mất datagram.”** Drop có thể xảy ra ở mạng, NIC, thiết bị trung gian hoặc tầng ứng dụng ngoài bộ đếm đang xem.

## 18. Ghi nhớ

UDP datagram có thể bị mất ở mạng, NIC, kernel, IP reassembly hoặc socket receive queue. Khi ứng dụng đọc chậm hơn tốc độ đến, datagram tích lũy trong receive buffer; nếu queue đầy, kernel có thể drop datagram mới. Burst ngắn cũng có thể làm tràn buffer dù tốc độ trung bình không cao. UDP không có receive window để yêu cầu sender tạm dừng.

Hãy phân biệt socket receive buffer với buffer của từng lần `recvfrom()`: queue đầy gây drop datagram, còn buffer đọc quá nhỏ có thể truncate payload. Dùng sequence number ở tầng ứng dụng, capture hai đầu, `UdpRcvbufErrors`, `ss`, Wireshark và metric tốc độ đọc để xác định điểm mất. Tăng buffer giúp hấp thụ burst có giới hạn; nếu receiver liên tục xử lý chậm, cần điều tiết sender, tăng năng lực đọc hoặc áp dụng chính sách drop/backpressure phù hợp với loại dữ liệu.
