# Bộ đếm lỗi mạng, dropped packets và bộ đệm hệ điều hành

Khi ứng dụng báo mất dữ liệu, timeout hoặc throughput thấp, câu hỏi đầu tiên không nên chỉ là “mạng có packet loss không?”. Packet có thể bị loại ở nhiều vị trí: NIC không có receive descriptor trống, driver không xử lý kịp, kernel backlog bị đầy, IP/TCP/UDP loại packet, socket receive buffer hết chỗ hoặc hàng đợi nội bộ của ứng dụng quá tải. Mỗi vị trí có counter và cách khắc phục khác nhau.

Các bộ đếm lỗi mạng thường là số tích lũy kể từ lúc boot, reset interface hoặc reset driver. Một con số lớn chưa đủ chứng minh đang có sự cố; cần đo mức tăng trong một khoảng thời gian và đối chiếu với traffic thực tế. Tương tự, tăng kích thước buffer có thể hấp thụ burst ngắn, nhưng không làm một hệ thống xử lý chậm hơn trở nên có throughput cao hơn. Buffer quá lớn còn có thể kéo dài thời gian chờ và tăng memory pressure.

Sau bài học, bạn có thể:

- Lần theo đường đi packet từ NIC đến socket và ứng dụng.
- Phân biệt NIC/driver drops, kernel backlog drops, protocol errors, socket buffer drops và application queue drops.
- Đọc counter Linux bằng `ip -s link`, `ethtool -S`, `nstat`, `/proc/net/snmp`, `ss -m` và `netstat -s`.
- Đọc counter Windows bằng `Get-NetAdapterStatistics`, `Get-NetTCPStatistics`, `Get-NetUDPStatistics` và Performance Monitor.
- Hiểu NIC RX/TX ring, NAPI/softnet backlog, listen backlog và socket receive/send buffer.
- Phân biệt TCP flow control với UDP datagram drops khi receive buffer đầy.
- Đo delta counter theo thời gian thay vì kết luận từ một snapshot.
- Chọn buffer phù hợp và kiểm tra tác động đến latency, memory và packet loss.
- Xây dựng quy trình xác định lớp đầu tiên bắt đầu tăng drop/error counter.

## 1. Packet có thể bị loại ở đâu?

Một packet đi qua nhiều hàng đợi và tầng xử lý trước khi đến ứng dụng. Mỗi tầng có giới hạn tài nguyên riêng.

```text
                         HƯỚNG NHẬN (RX)

 Mạng / dây
     |
     v
 NIC RX ring / DMA descriptors
     |
     v
 Driver + interrupt moderation + NAPI
     |
     v
 Kernel receive backlog (softnet)
     |
     v
 Ethernet / IP processing
     |
     v
 TCP hoặc UDP processing
     |
     v
 Socket receive buffer
     |
     v
 Application recv()/recvfrom()
     |
     v
 Application work queue / worker


                         HƯỚNG GỬI (TX)

 Application send()/sendto()
     |
     v
 Socket send buffer
     |
     v
 TCP/UDP + IP output processing
     |
     v
 Kernel qdisc / device transmit queue
     |
     v
 Driver + NIC TX ring
     |
     v
 Mạng / dây
```

Tên và thứ tự chi tiết có thể thay đổi theo OS, driver, offload, virtual switch, container và kiến trúc NIC. Sơ đồ giúp xác định các lớp chính cần kiểm tra.

Các điểm thường gây drop:

1. **NIC RX ring:** NIC nhận packet nhưng không có descriptor/buffer để DMA dữ liệu vào.
2. **Driver/NAPI/softnet:** CPU hoặc receive processing không theo kịp tốc độ packet đến.
3. **Kernel network backlog:** packet chờ xử lý bị loại khi hàng đợi đầy hoặc CPU bị ép thời gian xử lý.
4. **Protocol layer:** packet lỗi header, checksum, fragment hoặc không hợp lệ bị loại.
5. **Socket receive buffer:** ứng dụng không đọc đủ nhanh; UDP datagram có thể bị drop khi buffer đầy.
6. **Application queue:** ứng dụng nhận được packet nhưng queue/worker không nhận thêm work item.
7. **Đường truyền hoặc middlebox:** switch, router, firewall, NAT hay load balancer loại packet trước khi đến host.

Counter ở host không nhìn thấy mọi drop trên đường truyền. Nếu packet bị switch loại trước NIC, host có thể không có counter nào tăng tương ứng.

## 2. Error, drop, discard và packet loss khác nhau thế nào?

Các công cụ dùng từ ngữ khác nhau. Thông thường:

- **Error:** có lỗi ở packet hoặc trong quá trình truyền/nhận, ví dụ CRC/FCS error, framing error, malformed packet hoặc lỗi driver.
- **Drop:** packet bị loại, thường do thiếu buffer, queue đầy, policy hoặc resource pressure.
- **Discard:** packet bị bỏ theo chính sách hoặc do điều kiện xử lý; không nhất thiết có lỗi vật lý.
- **Packet loss:** packet gửi đi không đến được điểm đích mà ứng dụng kỳ vọng. Đây là kết quả quan sát end-to-end, không xác định sẵn vị trí mất.
- **Retransmission:** TCP gửi lại dữ liệu vì chưa nhận được ACK đúng hạn hoặc phát hiện loss. Retransmission là dấu hiệu có thể liên quan loss/congestion, nhưng không phải counter drop trực tiếp.

Một interface có `RX errors = 0` vẫn có thể mất packet ở socket buffer hoặc router. Một interface có `RX dropped` tăng cũng chưa chứng minh packet bị mất trên dây; drop có thể xảy ra sau khi NIC đã nhận packet.

### Counter tích lũy và rate

Giả sử `rx_dropped` có giá trị 1.000.000. Nếu counter đã tích lũy từ nhiều tháng trước và không tăng trong lúc sự cố, nó không phải bằng chứng cho packet loss hiện tại.

Hãy đo delta:

\[
\text{drop rate} = \frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

Trong đó `C(t)` là counter tại thời điểm `t`. Có thể tính thêm tỷ lệ drop so với packet nhận:

\[
\text{drop ratio} = \frac{\Delta drops}{\Delta packets + \Delta drops}
\]

Chỉ dùng công thức khi hai counter cùng phạm vi và semantics phù hợp. Không cộng counter từ nhiều tầng với nhau vì cùng một packet có thể được đếm ở nhiều điểm hoặc các counter có đơn vị khác nhau.

## 3. NIC ring và descriptor

NIC thường dùng ring buffer chứa descriptor để phối hợp DMA với driver. Ở RX, descriptor cho NIC biết vùng nhớ nào có thể nhận packet. Driver bổ sung descriptor mới sau khi xử lý packet cũ.

Nếu packet đến nhanh hơn khả năng driver/CPU tái cấp phát descriptor, RX ring có thể hết chỗ. NIC hoặc driver có thể ghi nhận missed packet, no-buffer hoặc ring overflow tùy phần cứng.

Ở TX, driver đưa descriptor chứa buffer cần gửi vào TX ring. Nếu thiết bị hoặc queue không xử lý kịp, transmit queue có thể bị nghẽn; hành vi cụ thể phụ thuộc driver và qdisc.

### Kiểm tra ring trên Linux

```bash
sudo ethtool -g eth0
```

Output thường hiển thị `Pre-set maximums` và `Current hardware settings` cho RX/TX ring. Không phải NIC nào cũng cho phép thay đổi ring size; số queue và giới hạn phần cứng khác nhau.

Trong lab, có thể thử tăng RX ring nếu driver hỗ trợ:

```bash
sudo ethtool -G eth0 rx 2048
```

Giá trị `2048` chỉ là ví dụ. Chỉ dùng mức driver/NIC cho phép, ghi cấu hình ban đầu và đo lại drop, latency, memory. Ring lớn hơn hấp thụ burst tốt hơn nhưng cũng giữ packet lâu hơn và tiêu thụ tài nguyên; nó không giải quyết tình trạng CPU xử lý chậm kéo dài.

### Counter NIC/driver

```bash
sudo ethtool -S eth0
```

Driver có thể xuất counter như:

- `rx_missed_errors`, `rx_no_buffer`, `rx_discards`.
- `rx_crc_errors`, `rx_length_errors`, `rx_frame_errors`.
- `tx_dropped`, `tx_errors`, `tx_timeout`.
- Counter riêng từng RX/TX queue.

Tên trường không chuẩn hóa hoàn toàn; mỗi NIC/driver có thể dùng tên và semantics riêng. Đọc tài liệu driver hoặc mô tả counter tương ứng, không suy luận chỉ từ tên gần giống.

## 4. Driver, interrupt moderation và NAPI

NIC có thể báo packet đến qua interrupt. Nếu tạo interrupt cho từng packet ở tốc độ cao, CPU sẽ tốn nhiều thời gian xử lý interrupt. Interrupt moderation cho phép NIC gộp thông báo theo thời gian hoặc số packet. Linux NAPI kết hợp interrupt với polling để xử lý một batch packet hiệu quả hơn.

Khi tải tăng, receive processing có thể không theo kịp:

- CPU dành nhiều thời gian cho softirq/network processing.
- Một RX queue hoặc CPU bị quá tải trong khi CPU khác còn rảnh.
- NAPI poll đạt budget và cần xử lý tiếp ở vòng sau.
- Packet tích tụ trong backlog hoặc bị drop.

Không nên tắt interrupt moderation một cách tùy tiện. Giảm batching có thể giảm latency ở tải thấp nhưng tăng interrupt rate và làm CPU quá tải ở tải cao.

### Kiểm tra CPU và interrupt trên Linux

```bash
cat /proc/interrupts
cat /proc/softirqs
top
mpstat -P ALL 1
```

`mpstat` thuộc gói sysstat và có thể chưa được cài. Quan sát CPU `NET_RX`/`NET_TX` trong `/proc/softirqs` và các IRQ của NIC trong `/proc/interrupts`. Counter tăng nhanh trên một CPU đơn lẻ có thể gợi ý mất cân bằng queue/IRQ affinity; cần đối chiếu RSS và cấu hình driver.

## 5. Kernel receive backlog và `softnet_stat`

Sau khi driver nhận packet, kernel cần xử lý packet trong receive path. Linux có per-CPU backlog và các cơ chế scheduling/polling. Nếu packet đến nhanh hơn khả năng xử lý, backlog có thể bị drop hoặc kernel phải trì hoãn xử lý.

Một số counter Linux được cung cấp trong `/proc/net/softnet_stat`. File này thường có một dòng cho mỗi CPU. Các trường được biểu diễn dạng hexadecimal và thứ tự/ý nghĩa chi tiết phụ thuộc kernel version.

Các trường thường được quan tâm trong Linux:

- `processed`: số packet đã được xử lý ở softnet path.
- `dropped`: packet bị drop vì backlog/processing resource không đáp ứng.
- `time_squeeze`: số lần xử lý bị dừng/hoãn do hết budget hoặc hết thời gian trong vòng xử lý.

Không nên dùng một script cố định giả định mọi kernel có cùng số cột. Hãy kiểm tra tài liệu kernel hoặc công cụ giám sát phù hợp với phiên bản đang chạy. Giá trị trong file là counter tích lũy và được ghi theo từng CPU.

### Đọc nhanh bằng `nstat` và `/proc`

```bash
nstat -az
cat /proc/net/softnet_stat
```

`nstat` đọc các SNMP/IP/TCP counters mà kernel xuất ra; `softnet_stat` bổ sung thông tin xử lý receive path. Đo hai snapshot và so sánh từng CPU để biết counter nào tăng trong khoảng sự cố.

### `net.core.netdev_max_backlog`

Linux có sysctl `net.core.netdev_max_backlog`, điều khiển giới hạn backlog packet ở một phần receive path khi packet đến nhanh hơn tốc độ xử lý. Kiểm tra:

```bash
sysctl net.core.netdev_max_backlog
```

Tăng giá trị có thể hấp thụ burst lớn hơn, nhưng cũng có thể làm packet chờ lâu hơn và tăng memory use. Nếu CPU xử lý không theo kịp trong thời gian dài, backlog lớn chỉ trì hoãn thời điểm drop.

## 6. IP layer: lỗi header, fragment và discard

Packet có thể bị loại trước khi đến TCP/UDP vì lỗi IP hoặc chính sách routing/filter.

Các tình huống:

- Header IPv4/IPv6 không hợp lệ.
- Checksum IPv4 header sai (IPv4; IPv6 không có header checksum).
- Fragment không thể lắp ráp do thiếu fragment hoặc timeout.
- Packet bị loại do route/policy, firewall hoặc giới hạn resource.
- TTL/Hop Limit hết hoặc packet bị loại theo quy tắc mạng.

Counter IP có thể xuất hiện trong `nstat`, `/proc/net/snmp`, `/proc/net/netstat` hoặc công cụ OS. Ví dụ một số tên Linux:

| Counter | Ý nghĩa khái quát |
|---|---|
| `IpInReceives` | Datagram IP được nhận ở tầng IP |
| `IpInHdrErrors` | Lỗi header IP khi nhận |
| `IpInAddrErrors` | Lỗi địa chỉ đích/định tuyến theo cách kernel thống kê |
| `IpInDiscards` | Datagram IP bị loại dù không nhất thiết do lỗi header |
| `IpReasmFails` | Lỗi lắp ráp fragment IPv4 |
| `IpOutDiscards` | Datagram IP đầu ra bị loại |

Tên và khả năng có mặt tùy kernel/OS. Counter IP không cho biết đầy đủ drop do firewall netfilter, XDP hoặc thiết bị mạng khác; cần kiểm tra counter của lớp tương ứng.

## 7. TCP counters: retransmission và lỗi kết nối

TCP có cơ chế ACK, retransmission, flow control và congestion control. Nếu packet bị mất hoặc ACK không về, TCP có thể gửi lại dữ liệu. Vì vậy, TCP retransmission là một tín hiệu hữu ích nhưng không chỉ ra chính xác vị trí drop.

Một số counter Linux phổ biến trong `nstat` hoặc `netstat -s`:

| Counter | Ý nghĩa khái quát |
|---|---|
| `TcpActiveOpens` | Số lần TCP active open, thường do client gọi connect |
| `TcpPassiveOpens` | Số lần TCP passive open, thường do server nhận kết nối |
| `TcpAttemptFails` | Kết nối thử thiết lập thất bại theo cách kernel thống kê |
| `TcpEstabResets` | Kết nối established bị reset |
| `TcpRetransSegs` | Segment TCP được retransmit |
| `TcpInErrs` | Segment TCP nhận có lỗi theo thống kê kernel |
| `TcpOutRsts` | Segment TCP RST được gửi |

Counter `TcpRetransSegs` tăng có thể do loss, congestion, reorder, peer không phản hồi hoặc vấn đề capture/stack. Để hiểu nguyên nhân, xem RTT, RTO, duplicate ACK, SACK, congestion window, packet capture hai đầu và trạng thái socket.

### Retransmission ratio

Có thể theo dõi delta `TcpRetransSegs` so với delta segment gửi, nhưng phải dùng counter cùng phạm vi và hiểu cách kernel đếm. Một tỷ lệ cao kéo dài là tín hiệu cần điều tra; một vài retransmission trong mạng có loss không nhất thiết là sự cố ứng dụng.

## 8. UDP counters: receive errors và buffer errors

UDP không tự retransmit datagram. Nếu datagram đến socket nhưng receive buffer không còn chỗ, kernel có thể loại datagram và tăng counter liên quan.

Một số counter Linux thường thấy:

| Counter | Ý nghĩa khái quát |
|---|---|
| `UdpInDatagrams` | Datagram UDP được chuyển lên socket/được xử lý theo cách kernel thống kê |
| `UdpNoPorts` | Datagram đến port không có listener phù hợp |
| `UdpInErrors` | Lỗi nhận UDP tổng hợp, có thể gồm buffer/error conditions |
| `UdpRcvbufErrors` | Datagram bị loại do receive buffer/socket queue không đủ chỗ |
| `UdpSndbufErrors` | Lỗi gửi liên quan send buffer/resource |
| `UdpOutDatagrams` | Datagram UDP được gửi ra theo cách kernel thống kê |

Counter có thể khác giữa kernel version và OS. Trên Linux, `UdpRcvbufErrors` tăng trong lúc traffic đến socket là manh mối quan trọng cho receive buffer pressure, nhưng cần đối chiếu socket cụ thể, namespace và ứng dụng.

Kiểm tra:

```bash
nstat -az | grep -E 'Udp|IpInDiscards|IpInErrors'
netstat -su
cat /proc/net/snmp
```

`UdpNoPorts` thường chỉ ra packet đến một port không có socket nhận tương ứng; nó không giống receive buffer drop. Nếu sender không nhận phản hồi, không mặc định là buffer đầy: receiver có thể không bind, firewall có thể drop, hoặc datagram chưa đến host.

## 9. Socket receive buffer và send buffer

Socket buffer là bộ nhớ kernel dành cho dữ liệu đang chờ ứng dụng đọc hoặc chờ hệ điều hành gửi. Đây là tầng khác với NIC ring và kernel network backlog.

- **Receive buffer (`SO_RCVBUF`):** giữ dữ liệu nhận cho đến khi ứng dụng đọc.
- **Send buffer (`SO_SNDBUF`):** giữ dữ liệu ứng dụng gửi trước/trong khi transport xử lý và truyền.

Nếu ứng dụng đọc chậm, receive buffer tăng. Với TCP, receive window có thể co lại khi buffer đầy, tạo flow control và làm sender giảm tốc hoặc chờ. Với UDP, datagram không được giữ lại vô hạn; khi receive queue đầy, datagram mới có thể bị drop.

### Kiểm tra socket memory trên Linux

```bash
ss -u -a -m -n
ss -t -a -m -n
```

Kết hợp `ss -p` để liên hệ socket với process nếu có quyền:

```bash
sudo ss -uanmp
sudo ss -tanmp
```

`Recv-Q` trên TCP established thường là byte đang chờ ứng dụng đọc. `ss -m` cung cấp memory accounting và giới hạn buffer. Đừng coi mọi giá trị `skmem` là payload byte; đó là số liệu kernel accounting.

### Đặt buffer trong Python

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

requested = 1 * 1024 * 1024  # 1 MiB, chỉ là giá trị thử nghiệm
sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, requested)

effective = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
print("requested receive buffer:", requested)
print("reported receive buffer:", effective)

sock.bind(("127.0.0.1", 50000))
```

Giá trị trả về và cách kernel áp dụng phụ thuộc OS. Trên Linux, kernel thường tính thêm overhead và có thể báo giá trị lớn hơn tham số ứng dụng yêu cầu; mức tối đa còn bị giới hạn bởi sysctl và quyền. Đừng giả định `getsockopt()` sẽ luôn trả đúng số byte đã truyền vào `setsockopt()`.

## 10. Linux sysctl liên quan đến buffer

Một số tham số thường được kiểm tra:

```bash
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.core.wmem_default
sysctl net.core.wmem_max
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.udp_mem
sysctl net.core.netdev_max_backlog
```

Ý nghĩa khái quát:

| Tham số | Phạm vi |
|---|---|
| `net.core.rmem_default` | Receive buffer mặc định ở mức core/socket theo Linux |
| `net.core.rmem_max` | Giới hạn cho `SO_RCVBUF` do ứng dụng yêu cầu, theo semantics Linux |
| `net.core.wmem_default` | Send buffer mặc định |
| `net.core.wmem_max` | Giới hạn cho `SO_SNDBUF` do ứng dụng yêu cầu |
| `net.ipv4.tcp_rmem` | Min/default/max cho TCP receive autotuning |
| `net.ipv4.tcp_wmem` | Min/default/max cho TCP send buffer autotuning |
| `net.ipv4.udp_mem` | Ngưỡng bộ nhớ UDP toàn hệ thống, thường tính theo trang nhớ |
| `net.core.netdev_max_backlog` | Giới hạn backlog packet ở receive path khi xử lý không theo kịp |

TCP autotuning và socket option có tương tác riêng. Tăng `rmem_max` không đồng nghĩa mọi TCP socket lập tức nhận buffer lớn hơn; ứng dụng, autotuning, memory pressure và các giới hạn khác cùng quyết định.

### Kiểm tra trước khi thay đổi

- Ghi giá trị hiện tại.
- Xác định counter nào tăng và ở lớp nào.
- Ước lượng số socket đồng thời và bộ nhớ mỗi socket có thể dùng.
- Thử trên một host hoặc service lab trước.
- Theo dõi throughput, latency, memory, drop và queue depth sau thay đổi.
- Có kế hoạch khôi phục nếu kết quả xấu.

Không tăng mọi buffer lên mức tối đa chỉ để giảm một counter. Một dịch vụ có hàng chục nghìn socket với buffer lớn có thể tiêu thụ lượng RAM đáng kể.

## 11. NIC ring, kernel backlog và socket buffer không thay thế nhau

Ba loại buffer thường bị nhầm:

| Buffer/queue | Giữ gì? | Khi đầy thường gặp | Kiểm tra |
|---|---|---|---|
| NIC RX ring | Descriptor/buffer để NIC nhận frame | Missed/no-buffer/driver drop | `ethtool -g`, `ethtool -S` |
| Kernel receive backlog | Packet chờ kernel xử lý | softnet drop/time squeeze | `/proc/net/softnet_stat`, `nstat`, sysctl backlog |
| Socket receive buffer | Dữ liệu đã đến socket chờ ứng dụng đọc | UDP RcvbufErrors; TCP receive window giảm/flow control | `ss -m`, `nstat`, socket metrics |
| Application work queue | Work item/payload chờ worker | Drop/reject theo policy ứng dụng | Queue depth/drop metrics của app |
| TCP listen accept queue | Connection hoàn tất chờ `accept()` | Listen overflow/drop, client delay/failure | `ss -ltn`, `nstat`, application accept rate |

Tăng socket buffer không sửa NIC RX ring overflow. Tăng NIC ring không sửa ứng dụng không đọc socket. Tăng listen backlog không sửa worker pool bị kẹt. Trước khi thay đổi, xác định queue nào thực sự đầy.

## 12. TCP flow control khi receive buffer đầy

TCP có receive window để receiver thông báo khả năng nhận thêm dữ liệu. Nếu ứng dụng đọc chậm, receive buffer có thể gần đầy và advertised window giảm. Sender sẽ điều chỉnh lượng dữ liệu chưa được xác nhận theo window; nếu window về 0, sender có thể tạm dừng và dùng persist mechanism để kiểm tra khi nào receiver sẵn sàng trở lại.

Đây là backpressure được TCP hỗ trợ giữa hai endpoint. Nó không phải packet loss theo nghĩa thông thường, dù ứng dụng có thể thấy throughput giảm hoặc latency tăng.

Khi chẩn đoán:

- Xem `Recv-Q` và socket memory trên receiver.
- Kiểm tra ứng dụng có đọc socket liên tục hay bị block ở xử lý khác.
- Xem advertised window và zero-window event trong Wireshark.
- Kiểm tra sender có bị window-limited hay congestion-limited.

Không chỉ tăng receive buffer mà bỏ qua consumer chậm. Nếu ứng dụng không xử lý kịp dữ liệu, buffer lớn chỉ làm dữ liệu chờ lâu hơn.

## 13. UDP receive buffer đầy và datagram bị drop

UDP không có receive window hoặc retransmission tự động. Nếu datagram đến socket trong khi receive queue đã đầy, kernel có thể loại datagram. Sender có thể không biết điều đó nếu protocol ứng dụng không có ACK hoặc feedback.

Để giảm drop:

- Đảm bảo receive loop đọc socket nhanh và không xử lý công việc nặng trực tiếp trong loop.
- Tách nhận datagram khỏi xử lý bằng queue có giới hạn và chính sách drop/reject rõ ràng.
- Chọn `SO_RCVBUF` dựa trên burst size và memory budget.
- Giới hạn datagram rate ở sender và dùng congestion control phù hợp.
- Theo dõi `UdpRcvbufErrors`, socket drop counter và application queue drops.
- Nếu message cần tin cậy, xây dựng ACK/retry/deduplication hoặc dùng transport phù hợp.

Tăng `SO_RCVBUF` có thể giúp hấp thụ burst ngắn. Nếu arrival rate trung bình lớn hơn tốc độ ứng dụng xử lý, buffer vẫn sẽ đầy sau một thời gian.

## 14. Send buffer và nghẽn chiều gửi

Nếu ứng dụng ghi nhanh hơn khả năng kernel/NIC/peer xử lý, send buffer có thể tăng. Với TCP, `send()` có thể block hoặc trả về `EAGAIN` trên non-blocking socket khi không còn chỗ; dữ liệu đã nhận vào stack vẫn cần được ACK. Với UDP, send buffer/resource pressure có thể khiến thao tác gửi lỗi; UDP không có cơ chế tự chờ peer đọc.

Kiểm tra:

- `Send-Q` của TCP socket.
- Socket memory với `ss -m`.
- `TcpRetransSegs`, RTT và congestion window.
- TX queue/driver counters và qdisc drops.
- CPU, NIC link speed và tốc độ peer nhận.

Không kết luận `Send-Q` cao luôn là NIC TX ring đầy. Dữ liệu có thể đang chờ ACK do peer/đường truyền hoặc bị giới hạn bởi congestion/receive window.

## 15. Queueing delay và bufferbloat

Buffer giúp hấp thụ burst, nhưng buffer quá lớn có thể làm packet chờ lâu trước khi được xử lý hoặc truyền. Hiện tượng này thường được gọi là bufferbloat khi hàng đợi lớn tạo latency cao dưới tải.

Ví dụ, một queue chứa nhiều megabyte packet ở link tốc độ thấp có thể làm packet mới chờ đáng kể dù không có packet loss. Ping latency tăng khi upload/download bão hòa là một dấu hiệu cần xem queueing và qdisc.

Điều cần cân bằng:

- Buffer đủ lớn để hấp thụ burst hợp lý.
- Queue có giới hạn để tránh latency không kiểm soát.
- AQM/qdisc phù hợp để quản lý queue và congestion.
- Application deadline để bỏ dữ liệu đã quá cũ.
- Đo latency percentile dưới tải, không chỉ throughput.

Với traffic realtime UDP, packet quá cũ đôi khi không còn giá trị. Bỏ packet stale hoặc chỉ giữ trạng thái mới nhất có thể tốt hơn tích lũy một queue dài.

## 16. Linux: bộ lệnh điều tra theo lớp

### 16.1. Interface counters

```bash
ip -s link show dev eth0
cat /proc/net/dev
```

`ip -s link` thường hiển thị RX/TX bytes, packets, errors và dropped. `/proc/net/dev` cung cấp counter interface dạng text. Đây là điểm bắt đầu để biết interface có lỗi hoặc drop đang tăng không.

### 16.2. NIC/driver counters

```bash
sudo ethtool -S eth0
sudo ethtool -g eth0
sudo ethtool -l eth0
```

`-S` xem statistics riêng driver; `-g` xem ring parameters; `-l` xem channel/queue count nếu hỗ trợ.

### 16.3. Kernel/protocol counters

```bash
nstat -az
netstat -s
cat /proc/net/snmp
cat /proc/net/netstat
cat /proc/net/softnet_stat
```

`nstat -az` hiển thị giá trị tuyệt đối của các counter SNMP và bao gồm cả counter bằng 0; tùy chọn `-a` bỏ qua lịch sử delta của `nstat`. `netstat -s` là snapshot thống kê protocol. Muốn đo delta, hãy lấy hai snapshot có timestamp rồi trừ giá trị, đồng thời phát hiện interface/host reset counter. `/proc` files hữu ích khi công cụ khác không có.

### 16.4. Socket buffers và queue

```bash
sudo ss -tuanmp
sudo ss -ti
```

Kiểm tra `Recv-Q`, `Send-Q`, socket memory, RTT, retransmission và state theo PID/port.

### 16.5. Qdisc và TX queue

```bash
tc -s qdisc show dev eth0
```

Counter qdisc có thể cho thấy backlog, drops, overlimits và requeues. Drop ở qdisc là tầng TX software queue; nó khác RX ring hoặc socket receive buffer.

## 17. Windows: interface và protocol counters

Windows cung cấp nhiều counter qua PowerShell và Performance Monitor.

### Adapter statistics

```powershell
Get-NetAdapter
Get-NetAdapterStatistics -Name "Ethernet"
```

Các trường thường gặp có thể gồm:

- `ReceivedBytes`, `ReceivedUnicastPackets` và các packet count khác.
- `ReceivedDiscarded` và `ReceivedErrors`.
- `OutboundBytes`, `OutboundUnicastPackets`.
- `OutboundDiscarded` và `OutboundErrors`.

Tên trường có thể khác theo Windows build và driver. `Discarded` thường biểu thị packet bị bỏ; `Errors` biểu thị lỗi theo cách driver báo cáo. Xem output thực tế và tài liệu adapter để hiểu semantics.

### TCP và UDP statistics

```powershell
Get-NetTCPStatistics
Get-NetUDPStatistics
netstat -s
```

Các object có thể cung cấp counter connection failure/reset, segment received/sent/retransmitted, datagram received/sent và receive errors. Tên property có thể thay đổi theo phiên bản Windows; dùng `Get-NetTCPStatistics | Format-List *` hoặc `Get-NetUDPStatistics | Format-List *` để kiểm tra trường khả dụng.

### Performance Monitor

Một số counter hữu ích trong Performance Monitor:

- `Network Interface`: packet/byte sent/received, packets received discarded/errors, output queue length nếu driver cung cấp.
- `TCPv4`/`TCPv6`: connection failures, segments retransmitted và segment rate.
- `UDPv4`/`UDPv6`: datagrams received, received errors và datagrams sent.
- Process: thread count, CPU, working set và handle count.

Counter object/instance có thể khác theo OS language, adapter và build. Chọn đúng NIC instance; `_Total` có thể che một adapter cụ thể đang có lỗi.

### Packet Monitor (PktMon)

Trên các bản Windows hỗ trợ PktMon, công cụ này giúp theo dõi packet qua các component network stack và thống kê drop reason. Có thể xem trợ giúp của phiên bản đang chạy:

```powershell
pktmon help
pktmon counters
```

Cú pháp capture, filter và chuyển ETL sang PCAPNG phụ thuộc phiên bản Windows. Trước khi chạy capture, kiểm tra `pktmon help start`, `pktmon help filter` và `pktmon help etl2pcap`. PktMon có thể cho thấy packet bị drop ở component nào trong host; nó không tự cho biết mọi drop trên mạng bên ngoài.

## 18. Đo counter theo thời gian

Không chỉ chụp một lần. Hãy lấy hai hoặc nhiều snapshot với khoảng thời gian và tải đã biết.

Ví dụ Linux:

```bash
ip -s link show dev eth0
nstat -az | grep -E 'TcpRetransSegs|UdpRcvbufErrors|UdpInErrors|IpInDiscards'
sleep 10
ip -s link show dev eth0
nstat -az | grep -E 'TcpRetransSegs|UdpRcvbufErrors|UdpInErrors|IpInDiscards'
```

`sleep 10` chỉ để minh họa khoảng đo. Trong môi trường thật, dùng hệ thống metrics để lấy snapshot đều đặn và timestamp chính xác. Không chạy shell polling quá dày trên host đang quá tải.

Ví dụ PowerShell:

```powershell
$before = Get-NetAdapterStatistics -Name "Ethernet"
Start-Sleep -Seconds 10
$after = Get-NetAdapterStatistics -Name "Ethernet"

[pscustomobject]@{
    RxErrorsDelta = $after.ReceivedErrors - $before.ReceivedErrors
    RxDiscardedDelta = $after.ReceivedDiscarded - $before.ReceivedDiscarded
    TxErrorsDelta = $after.OutboundErrors - $before.OutboundErrors
    TxDiscardedDelta = $after.OutboundDiscarded - $before.OutboundDiscarded
}
```

Tên property cần xác nhận trên adapter/Windows thực tế. Nếu property không có, dùng `Get-NetAdapterStatistics | Format-List *` để xem tên tương ứng. Khi adapter reset hoặc counter wrap, delta đơn giản có thể âm; cần phát hiện reset và bắt đầu baseline mới.

## 19. Từ triệu chứng đến lớp có thể gây drop

| Triệu chứng | Counter/lớp cần xem đầu tiên | Kiểm tra tiếp |
|---|---|---|
| RX errors tăng | NIC/driver | CRC/FCS, cable/optics, port switch, driver và link negotiation |
| RX dropped hoặc missed tăng | NIC ring/driver | Ring size, queue distribution, CPU/NAPI, RX queue drops |
| softnet drops tăng | Kernel receive processing | CPU, per-CPU backlog, IRQ/RSS, `netdev_max_backlog` |
| `IpInHdrErrors` tăng | IP layer | Header/fragment, offload/driver, packet capture |
| `UdpRcvbufErrors` tăng | UDP socket receive buffer | `SO_RCVBUF`, receive loop, app queue và datagram rate |
| `TcpRetransSegs` tăng | TCP/đường truyền | RTT, congestion, ACK, receiver window và capture hai đầu |
| `Recv-Q` tăng | Socket/application consumer | Worker, event loop, blocking I/O, queue nội bộ |
| `Send-Q` tăng | TCP send path/peer/đường truyền | Peer đọc chậm, zero window, loss, congestion, qdisc |
| qdisc drops tăng | TX software queue | Egress rate, shaping, qdisc/AQM và NIC queue |
| Packet đến NIC nhưng app không nhận | Kernel/socket/app | Firewall, protocol counters, socket buffer, bind/port và application queue |

Đây là hướng điều tra, không phải ánh xạ tuyệt đối. Một số driver cộng nhiều loại drop vào cùng counter; một số OS không xuất counter ở mọi lớp.

## 20. Quy trình xác định điểm drop đầu tiên

Thực hiện theo thứ tự từ ngoài vào trong, lấy counter trước và sau cùng một khoảng tải:

1. **Xác nhận nguồn phát:** ứng dụng sender có thực sự gọi send/sendto thành công và ghi nhận số byte/datagram không?
2. **Xác nhận đường truyền:** capture tại sender hoặc switch mirror có thấy packet rời host không?
3. **Kiểm tra NIC RX/TX:** interface/driver errors, drops, missed/no-buffer và queue-specific stats có tăng không?
4. **Kiểm tra kernel backlog:** softnet dropped/time_squeeze và receive processing CPU có tăng không?
5. **Kiểm tra protocol:** IP/UDP errors, TCP retransmission, reset và fragment counters có tăng không?
6. **Kiểm tra socket:** `Recv-Q`, `Send-Q`, `ss -m`, `SO_RCVBUF`/`SO_SNDBUF` và socket drop counters.
7. **Kiểm tra ứng dụng:** receive loop, worker pool, bounded queue, drop/reject counter và handler latency.
8. **Đối chiếu hai đầu:** nếu sender thấy packet rời nhưng receiver không thấy ở NIC, kiểm tra switch/router/firewall/NAT/LB giữa hai điểm.
9. **Thay đổi một biến:** chỉ thay ring, backlog hoặc socket buffer khi counter cho thấy đúng tầng đó bị giới hạn.
10. **Đo lại:** so sánh drop rate, throughput, P95/P99 latency, CPU và memory dưới cùng workload.

Nếu nhiều counter cùng tăng, tìm counter ở tầng sớm nhất trong packet path và thời điểm bắt đầu tăng. Một packet bị loại ở tầng sớm có thể không bao giờ xuất hiện ở counter tầng sau.

## 21. Những nhầm lẫn thường gặp

- **“RX dropped bằng packet mất trên dây.”** Không. Packet có thể đã đến NIC rồi bị drop ở driver, backlog hoặc host processing.
- **“RX errors bằng 0 nghĩa là không có packet loss.”** Không. Socket buffer, kernel queue hoặc middlebox vẫn có thể drop.
- **“Counter lớn chứng minh sự cố đang xảy ra.”** Không. Counter thường tích lũy; phải xem delta trong cửa sổ sự cố.
- **“Tăng mọi buffer sẽ hết packet loss.”** Không. Buffer chỉ hấp thụ burst; overload kéo dài vẫn làm queue đầy và latency tăng.
- **“NIC ring, netdev backlog và socket receive buffer là cùng một queue.”** Không. Chúng nằm ở các tầng khác nhau và có counter/cấu hình riêng.
- **“TCP retransmission counter là số packet bị drop chính xác.”** Không. Nó đếm retransmitted segments theo semantics kernel, không chỉ ra điểm loss.
- **“UDP sender sendto() thành công nghĩa receiver nhận được.”** Không. UDP không có ACK transport tự động.
- **“TCP receive buffer đầy sẽ drop byte giống UDP.”** Không theo cách thông thường. TCP flow control có thể làm receive window giảm và tạo backpressure.
- **“Tăng `net.core.netdev_max_backlog` sửa CPU receive quá tải.”** Không. Nó có thể trì hoãn drop và tăng queueing delay nếu CPU vẫn không xử lý kịp.
- **“`SO_RCVBUF` lớn bảo đảm app không mất UDP.”** Không. App vẫn có thể đọc chậm hơn arrival rate hoặc queue nội bộ đầy.
- **“Một counter của driver có semantics giống trên mọi NIC.”** Không. Tên và cách đếm phụ thuộc driver/hardware.
- **“Counter từ `ss`, `/proc` và NIC có thể cộng lại thành tổng packet loss.”** Không. Chúng đo các tầng và phạm vi khác nhau; có thể trùng hoặc không cùng đơn vị.
- **“Capture không thấy packet nghĩa packet chưa đến host.”** Chưa chắc. Capture có thể bị drop, lọc sai, đặt ở điểm không phù hợp hoặc bị ảnh hưởng bởi offload.

## 22. Bài thực hành

1. **Baseline interface:** trên Linux lab, ghi `ip -s link`, `ethtool -S` và `ethtool -g`. Chạy traffic bình thường trong một cửa sổ thời gian cố định rồi tính delta.
2. **Quan sát protocol counters:** lấy `nstat -az`, `netstat -su` và `/proc/net/snmp` trước/sau khi gửi UDP datagram đến port đang lắng nghe và đến port không có listener. Phân biệt `UdpNoPorts` với receive buffer errors.
3. **Thử UDP receiver chậm:** trong lab, làm receiver xử lý chậm có kiểm soát và gửi datagram ở tốc độ thấp tăng dần. Quan sát `UdpRcvbufErrors`, `Recv-Q` và application queue drops; dừng trước khi làm cạn tài nguyên.
4. **Thử receive buffer:** lưu `SO_RCVBUF` hiện tại, thay đổi ở socket lab và lặp lại cùng traffic. So sánh drop, memory và latency; khôi phục giá trị ban đầu.
5. **Quan sát TCP flow control:** tạo TCP receiver đọc chậm trong lab, xem `Recv-Q`, `ss -ti` và Wireshark zero-window/advertised-window behavior. Giải thích vì sao throughput giảm mà không nhất thiết có UDP-style socket drop.
6. **Kiểm tra softnet:** ghi `/proc/net/softnet_stat` theo từng CPU trước/sau tải được kiểm soát. Xem `dropped` và `time_squeeze` theo định dạng kernel đang chạy.
7. **Windows counters:** lấy `Get-NetAdapterStatistics`, `Get-NetTCPStatistics`, `Get-NetUDPStatistics` và so sánh delta sau một phép thử loopback/LAN nhỏ.
8. **Tách lớp drop:** dùng capture tại sender/receiver cùng counter NIC, protocol, socket và application để xác định packet biến mất ở tầng nào.
9. **Đánh giá bufferbloat:** đo RTT khi link rảnh và khi upload/download lab có giới hạn. So sánh queue depth và latency trước khi thay đổi buffer/qdisc.

Chỉ thử nghiệm trên host và mạng bạn kiểm soát. Không cố tình làm đầy ring, backlog hoặc socket buffer trên production; dùng traffic nhỏ, có timeout và theo dõi memory/CPU.

## 23. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung chẩn đoán tiếp theo, hãy tự trả lời:

- [ ] Packet có thể bị drop ở những lớp nào từ NIC đến application queue?
- [ ] Error, drop, discard và TCP retransmission khác nhau ra sao?
- [ ] Vì sao cần đo delta counter thay vì chỉ đọc giá trị tuyệt đối?
- [ ] RX ring và descriptor có vai trò gì?
- [ ] Driver/NAPI/softnet backlog có thể gây drop như thế nào?
- [ ] `net.core.netdev_max_backlog` kiểm soát phần nào của receive path?
- [ ] `UdpRcvbufErrors` gợi ý vấn đề gì và khác `UdpNoPorts` ra sao?
- [ ] `TcpRetransSegs` có chứng minh packet bị drop ở NIC không?
- [ ] Socket receive buffer khác kernel backlog và NIC ring như thế nào?
- [ ] TCP flow control phản ứng ra sao khi receiver đọc chậm?
- [ ] Vì sao UDP có thể drop datagram khi receive buffer đầy?
- [ ] `SO_RCVBUF`, `tcp_rmem` và `udp_mem` khác phạm vi thế nào?
- [ ] Buffer lớn có thể gây latency/bufferbloat ra sao?
- [ ] Dùng công cụ nào trên Linux và Windows để tìm lớp đầu tiên tăng drop?
- [ ] Làm thế nào đối chiếu counter với capture và application metrics?

Bạn đã nắm vững chủ đề khi có thể lần theo packet path, chọn đúng counter cho từng tầng, đo mức tăng trong cửa sổ sự cố và giải thích được vì sao một thay đổi buffer có thể giảm burst drop nhưng không chữa được overload kéo dài.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| RX/TX | Hướng nhận vào và truyền ra của interface/host |
| NIC ring | Vòng descriptor/buffer để NIC và driver phối hợp nhận hoặc gửi packet |
| RX descriptor | Mục mô tả vùng nhớ mà NIC có thể dùng để nhận packet |
| NAPI | Cơ chế Linux kết hợp interrupt và polling để xử lý packet theo batch |
| Softnet backlog | Hàng đợi receive processing trong kernel Linux |
| `softnet_stat` | Counter per-CPU của Linux cho xử lý receive path |
| `netdev_max_backlog` | Giới hạn backlog packet trong một phần receive path Linux |
| Socket receive buffer | Bộ nhớ kernel giữ dữ liệu nhận chờ ứng dụng đọc |
| Socket send buffer | Bộ nhớ kernel giữ dữ liệu gửi đang chờ xử lý/truyền |
| `SO_RCVBUF` | Socket option điều chỉnh receive buffer |
| `SO_SNDBUF` | Socket option điều chỉnh send buffer |
| `UdpRcvbufErrors` | Counter Linux liên quan UDP datagram bị drop do receive buffer không đủ |
| `UdpNoPorts` | Counter Linux cho datagram đến port không có listener phù hợp |
| `TcpRetransSegs` | Counter TCP segment retransmitted theo cách kernel thống kê |
| `ethtool -S` | Xem NIC/driver statistics trên Linux |
| `ethtool -g` | Xem RX/TX ring parameters trên Linux |
| `nstat` | Công cụ đọc và theo dõi các IP/TCP/UDP SNMP counters |
| Bufferbloat | Latency tăng do queue/buffer tích lũy quá nhiều dữ liệu |
| Delta counter | Mức thay đổi của counter giữa hai thời điểm |
