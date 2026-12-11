# Đồng bộ thời gian và đối chiếu bản chụp hai đầu

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao đồng hồ của hai máy cần được đồng bộ trước khi so sánh timestamp packet và log.
- Phân biệt wall clock, monotonic clock, clock offset, drift, độ phân giải và độ chính xác của timestamp.
- Chọn NTP/chrony hoặc PTP theo yêu cầu độ chính xác và môi trường mạng.
- Thu thập packet capture ở sender và receiver với metadata, filter và thời gian được ghi nhận rõ ràng.
- Đối chiếu cùng một TCP segment hoặc UDP datagram qua hai điểm quan sát.
- Hiệu chỉnh chênh lệch đồng hồ trước khi tính one-way delay và xác định vị trí packet bị mất.
- Nhận biết các yếu tố làm sai lệch kết luận như NAT, retransmission, offload, capture drops và đường đi bất đối xứng.
- Xây dựng timeline có thể kiểm chứng bằng timestamp UTC, sequence number và log ứng dụng.

## 1. Vì sao cần đồng bộ thời gian?

Khi điều tra một sự cố mạng, thường cần trả lời các câu hỏi: packet rời client lúc nào, đến server lúc nào, server xử lý trong bao lâu, response rời server lúc nào và client nhận được lúc nào. Nếu chỉ có capture tại một đầu, ta có thể quan sát thứ tự sự kiện ở đầu đó nhưng khó xác định packet đã bị trì hoãn hoặc mất ở chặng nào.

Capture ở hai đầu giúp nhìn cùng một luồng tại hai vị trí. Tuy nhiên, timestamp của hai capture chỉ so sánh trực tiếp được khi đồng hồ của hai máy có độ lệch đã biết và đủ nhỏ so với độ trễ cần đo. Nếu đồng hồ receiver nhanh hơn sender 80 ms, phép trừ timestamp thô có thể khiến one-way delay bị cộng thêm khoảng 80 ms dù mạng không hề chậm đến mức đó.

Đồng bộ thời gian không làm packet đi nhanh hơn. Nó giúp đặt các sự kiện lên cùng một trục thời gian để phân biệt:

- Thời gian packet đi qua mạng.
- Thời gian chờ trong hàng đợi hoặc thiết bị trung gian.
- Thời gian xử lý tại ứng dụng hoặc kernel.
- Khoảng chờ do retransmission, timeout hoặc retry.
- Mất packet trên đường truyền so với mất packet do công cụ capture không ghi kịp.

~~~mermaid
sequenceDiagram
    participant A as Sender
    participant N as Network
    participant B as Receiver
    Note over A: Capture A ghi timestamp tA
    A->>N: TCP segment / UDP datagram
    N->>B: Packet đi qua mạng
    Note over B: Capture B ghi timestamp tB
    B-->>A: Response hoặc ACK
    Note over A,B: Chỉ so sánh tA và tB sau khi biết clock offset
~~~

## 2. Các khái niệm về đồng hồ

### Wall clock và monotonic clock

- **Wall clock (đồng hồ lịch):** biểu diễn ngày giờ như UTC hoặc giờ địa phương. Đây là loại timestamp thường xuất hiện trong log và packet capture. Wall clock có thể được điều chỉnh bởi NTP, quản trị viên hoặc hệ thống khi phát hiện sai lệch.
- **Monotonic clock:** đồng hồ chỉ dùng để đo khoảng thời gian; giá trị không lùi lại theo các lần chỉnh giờ wall clock. Nó phù hợp để đo duration, timeout và latency bên trong một process.

Không nên lấy hai giá trị monotonic từ hai máy khác nhau rồi trừ cho nhau. Monotonic clock có origin riêng trên từng máy và không được thiết kế để so sánh xuyên máy. Dùng wall clock đã đồng bộ hoặc một nguồn timestamp chung khi cần đối chiếu hai host.

Trong ứng dụng, cách làm tốt là ghi cả timestamp UTC cho tương quan liên hệ thống và duration đo bằng monotonic clock cho thời gian xử lý nội bộ. Ví dụ, log thời điểm nhận request bằng UTC, nhưng đo thời gian xử lý bằng `monotonic_ns()` hoặc API monotonic tương ứng.

### Offset, drift và skew

- **Clock offset:** chênh lệch giữa đồng hồ của một máy và nguồn thời gian tham chiếu tại cùng thời điểm.
- **Clock drift:** tốc độ đồng hồ chạy nhanh hoặc chậm hơn thời gian tham chiếu. Drift tích lũy theo thời gian nếu không được hiệu chỉnh.
- **Clock skew:** độ khác nhau giữa tốc độ chạy của hai đồng hồ; trong vận hành, thuật ngữ này đôi khi cũng được dùng để chỉ độ lệch thời gian nói chung.
- **Jitter:** biến động của phép đo offset hoặc thời gian đến giữa các lần lấy mẫu.
- **Path asymmetry:** độ trễ chiều đi và chiều về khác nhau; đây là một nguồn sai số khi NTP ước lượng offset.

Đồng hồ có thể được đồng bộ tại thời điểm bắt đầu nhưng lệch dần nếu nguồn thời gian mất kết nối hoặc oscillator có drift. Vì vậy, cần kiểm tra trạng thái đồng bộ trước, trong và sau khoảng capture, không chỉ kiểm tra một lần lúc khởi động.

### Độ phân giải không đồng nghĩa độ chính xác

Một timestamp hiển thị đến microsecond hoặc nanosecond không có nghĩa đồng hồ chính xác đến mức đó. Cần phân biệt:

| Thuộc tính | Ý nghĩa |
|---|---|
| Resolution | Bước nhỏ nhất mà đồng hồ hoặc định dạng timestamp có thể biểu diễn. |
| Precision | Mức độ lặp lại/độ chi tiết của phép đo. |
| Accuracy | Mức gần với thời gian thực hoặc nguồn tham chiếu. |
| Synchronization error | Độ lệch còn lại giữa đồng hồ host và nguồn thời gian hoặc giữa hai host. |

Capture có timestamp nanosecond nhưng host lệch 5 ms vẫn không phù hợp để kết luận packet mất 100 microsecond ở chặng mạng. Hãy ghi nhận cả độ phân giải timestamp và sai số đồng bộ ước lượng.

## 3. Chuẩn hóa timestamp và múi giờ

Để ghép log từ nhiều host, hãy lưu timestamp theo UTC và dùng định dạng không mơ hồ, ví dụ ISO 8601/RFC 3339:

~~~text
2026-12-11T11:42:18.392Z
2026-12-11T18:42:18.392+07:00
~~~

Hai timestamp trên biểu diễn cùng một thời điểm. Ký hiệu `Z` là UTC; `+07:00` là độ lệch múi giờ so với UTC. Không lưu chuỗi ngày giờ địa phương thiếu offset vì khi ghép log từ các máy ở múi giờ khác nhau hoặc sau khi đổi DST, thứ tự sự kiện có thể bị hiểu sai.

Khuyến nghị:

- Đồng bộ host với UTC; chỉ chuyển sang múi giờ địa phương ở giao diện hiển thị.
- Ghi timestamp có timezone offset hoặc hậu tố `Z`.
- Dùng định dạng nhất quán và giữ độ phân giải đủ cho mục tiêu điều tra.
- Ghi tên host, interface, vị trí capture và clock source cùng dữ liệu capture.
- Không dùng thời gian file được copy sang máy khác làm timestamp packet; giữ timestamp gốc bên trong pcap/pcapng.

## 4. NTP và chrony

**Network Time Protocol (NTP)** đồng bộ đồng hồ qua mạng bằng cách trao đổi timestamp giữa client và time server. NTP ước lượng offset và round-trip delay, đồng thời điều chỉnh đồng hồ theo thuật toán phù hợp. Kết quả phụ thuộc chất lượng nguồn thời gian, số hop, tải mạng, bất đối xứng đường truyền và cách cấu hình.

NTP thường phù hợp cho server, workstation và hệ thống doanh nghiệp cần đồng bộ ở mức mili giây hoặc tốt hơn trong điều kiện mạng thích hợp. Không nên cam kết một độ chính xác cố định chỉ dựa vào việc “đã bật NTP”; hãy kiểm tra offset thực tế.

`chrony` là một triển khai NTP phổ biến trên Linux. Các lệnh chỉ đọc hữu ích:

~~~bash
chronyc tracking
chronyc sources -v
timedatectl status
~~~

- `chronyc tracking` cho biết nguồn tham chiếu, trạng thái đồng bộ, system time offset và các ước lượng sai số.
- `chronyc sources -v` hiển thị các nguồn thời gian, trạng thái lựa chọn và thông tin đo lường.
- `timedatectl status` hiển thị trạng thái đồng bộ thời gian của hệ thống nếu systemd-timesyncd hoặc dịch vụ liên quan cung cấp thông tin đó.

Không chỉ nhìn dòng `System clock synchronized: yes`. Hãy xem offset, root delay, root dispersion, nguồn được chọn và thời điểm kiểm tra. Nếu nguồn NTP không reachable hoặc chất lượng thấp, đồng hồ có thể tiếp tục chạy nhưng độ tin cậy của phép đối chiếu giảm.

### NTP trên Windows

Trên Windows, có thể kiểm tra trạng thái Windows Time service bằng PowerShell hoặc Command Prompt chạy với quyền phù hợp:

~~~powershell
w32tm /query /status
w32tm /query /source
w32tm /query /peers
~~~

`/status` hiển thị trạng thái và thời điểm đồng bộ gần nhất; `/source` cho biết nguồn thời gian hiện tại; `/peers` hiển thị các peer được cấu hình. Lệnh `w32tm /resync` yêu cầu đồng bộ lại, là thao tác thay đổi trạng thái; chỉ chạy theo quy trình quản trị của môi trường, không dùng tùy tiện trong lúc đang thu thập bằng chứng vì nó có thể làm wall clock được điều chỉnh.

## 5. PTP cho yêu cầu độ chính xác cao

**Precision Time Protocol (PTP, IEEE 1588)** được dùng khi hệ thống cần đồng bộ chính xác hơn NTP thông thường, thường trong mạng được kiểm soát như viễn thông, công nghiệp, tài chính hoặc hệ thống đo lường. PTP có thể đạt độ chính xác microsecond hoặc tốt hơn trong hạ tầng phù hợp, đặc biệt khi NIC và switch hỗ trợ hardware timestamping và thiết bị mạng hỗ trợ boundary/transparent clock.

Các thành phần thường gặp:

- **Grandmaster clock:** nguồn thời gian chính trong PTP domain.
- **Ordinary clock:** endpoint như server hoặc thiết bị đo tham gia PTP.
- **Boundary clock:** switch/router nhận thời gian từ upstream và phân phối cho downstream.
- **Transparent clock:** thiết bị đo residence time của packet PTP và cập nhật thông tin hiệu chỉnh.
- **Hardware timestamping:** NIC hoặc phần cứng mạng ghi nhận thời điểm packet tại điểm gần PHY/MAC hơn so với timestamp hoàn toàn ở user space/kernel.

PTP không tự động chính xác cao chỉ vì được bật. Cần thiết bị hỗ trợ, cấu hình domain/profile đúng, nguồn grandmaster đáng tin cậy và kiểm tra offset thực tế. Nếu một endpoint dùng timestamp phần mềm còn endpoint kia dùng hardware timestamping, phải hiểu vị trí timestamp và sai số của từng phép đo.

| Tiêu chí | NTP/chrony | PTP |
|---|---|---|
| Môi trường thường gặp | LAN/WAN doanh nghiệp, server và workstation | Mạng được quản lý, công nghiệp, viễn thông, đo lường |
| Cơ chế | Trao đổi timestamp qua NTP | Đồng bộ clock theo IEEE 1588 với cơ chế clock role và delay measurement |
| Độ chính xác | Thường đủ cho tương quan log ở mức ms; phụ thuộc mạng và cấu hình | Có thể đạt µs hoặc tốt hơn khi hạ tầng và timestamping hỗ trợ |
| Phần cứng đặc biệt | Không bắt buộc cho nhu cầu thông thường | Hardware timestamping và PTP-aware switch thường cải thiện đáng kể |
| Vận hành | Tương đối đơn giản | Cần quản lý domain, profile, grandmaster và topology |

## 6. Kiểm tra chất lượng đồng bộ trước khi capture

Trước khi thu thập packet ở hai đầu, ghi lại trạng thái đồng hồ của cả hai máy. Ví dụ checklist vận hành:

1. Xác nhận cả hai máy đồng bộ với nguồn thời gian được phê duyệt.
2. Ghi nguồn NTP/PTP đang được chọn.
3. Ghi offset hiện tại và ước lượng sai số/dispersion nếu công cụ cung cấp.
4. Ghi timezone, định dạng timestamp và trạng thái UTC.
5. Kiểm tra không có thao tác chỉnh giờ thủ công hoặc resync đột ngột trong cửa sổ capture.
6. Ghi lại trạng thái đồng bộ sau khi kết thúc capture để phát hiện drift hoặc mất nguồn.

Ví dụ ghi nhận thông tin Linux:

~~~bash
date --utc --iso-8601=ns
timedatectl status
chronyc tracking
chronyc sources -v
~~~

Ví dụ trên Windows:

~~~powershell
Get-Date -AsUTC -Format o
w32tm /query /status
w32tm /query /source
~~~

Lưu output kèm ticket hoặc thư mục điều tra. Không cần ghi lại mọi thông tin cấu hình nhạy cảm; chỉ lưu nguồn thời gian, offset, trạng thái và metadata cần để đánh giá độ tin cậy của timestamp.

## 7. Thu thập packet capture ở hai đầu

Để so sánh cùng một luồng, cần capture tại sender và receiver trong cùng khoảng thời gian, chọn đúng interface và dùng filter đủ rộng để không bỏ mất packet cần điều tra.

Ví dụ Linux với `tcpdump`:

~~~bash
# Trên sender: thay eth0 và tuple theo môi trường thực tế.
sudo tcpdump -i eth0 -nn -s 0 -B 4096 \
  'host 203.0.113.20 and tcp port 443' \
  -w sender.pcap

# Trên receiver: dùng interface phía nhận và cùng điều kiện lọc phù hợp.
sudo tcpdump -i eth0 -nn -s 0 -B 4096 \
  'host 203.0.113.10 and tcp port 443' \
  -w receiver.pcap
~~~

Địa chỉ trong ví dụ thuộc dải tài liệu; thay bằng địa chỉ thật. Ở receiver, hướng source/destination có thể đảo ngược, vì vậy filter `host` thường thuận tiện hơn filter chỉ định một chiều. Với NAT, địa chỉ nhìn thấy trước và sau NAT khác nhau; filter phải phù hợp với vị trí capture.

Ý nghĩa tùy chọn:

- `-i`: interface capture; chọn đúng NIC hoặc interface logic.
- `-nn`: không phân giải địa chỉ và cổng thành tên, giúp output ổn định và tránh DNS lookup.
- `-s 0`: yêu cầu snap length đầy đủ theo khả năng công cụ/phiên bản, tránh cắt payload cần phân tích.
- `-B 4096`: tăng buffer capture của kernel theo đơn vị công cụ; điều chỉnh theo tốc độ traffic và bộ nhớ.
- `-w`: lưu packet capture để phân tích sau.

Với UDP, thay filter TCP bằng `udp` và port phù hợp. Khi chưa biết chính xác luồng nào lỗi, capture rộng hơn trong khoảng ngắn rồi lọc offline có thể an toàn hơn việc dùng capture filter quá hẹp. Tuy nhiên, capture rộng cần dung lượng đĩa, quyền truy cập và chính sách bảo vệ dữ liệu phù hợp.

### Ghi nhận packet drops

Khi dừng `tcpdump`, kiểm tra phần thống kê cuối: packets captured, packets received by filter và packets dropped by kernel. Cách diễn giải bộ đếm phụ thuộc OS/libpcap và capture method. Nếu công cụ hoặc NIC drop packet, việc không thấy packet trong file capture không chứng minh packet đã mất trên mạng.

Nếu traffic lớn, dùng file rotation hoặc giới hạn thời gian/dung lượng. Đồng thời ghi interface, filter, snap length, timestamp type và host name. Không chạy capture kéo dài không giới hạn trên production.

## 8. Chọn đúng điểm capture và loại timestamp

Một host có thể có nhiều vị trí quan sát:

- Capture ở interface vật lý trước hoặc sau một số xử lý offload tùy driver.
- Capture trên interface VLAN, bridge, bond/team hoặc VPN logic.
- Capture tại virtual switch hoặc hypervisor.
- Capture qua SPAN/mirror port hoặc network tap.
- Hardware timestamp tại NIC nếu thiết bị và driver hỗ trợ.

Các vị trí này có thể nhìn thấy packet khác nhau. Ví dụ, capture trên host gửi có thể thấy một packet lớn trước khi TSO chia thành segment trên NIC; capture tại receiver thấy nhiều segment nhỏ hơn. GRO/LRO có thể làm nhiều segment nhận được gộp lại trước khi phần mềm capture quan sát. Checksum offload cũng có thể khiến checksum ở capture sender trông chưa hoàn chỉnh.

Do đó, khi so sánh hai capture, ghi rõ vị trí capture và trạng thái offload. Nếu cần đo chính xác packet trên dây, ưu tiên tap hoặc thiết bị có hardware timestamp phù hợp thay vì mặc định timestamp của ứng dụng là thời điểm packet xuất hiện trên dây.

## 9. Ghép cùng một packet ở hai đầu

Không nên chỉ ghép packet bằng timestamp. Cần nhận diện cùng một dữ liệu qua các thuộc tính giao thức:

### TCP

- Protocol và hai endpoint (5-tuple); nếu đi qua NAT, tuple có thể thay đổi giữa hai điểm.
- TCP sequence number và acknowledgment number.
- TCP flags, payload length và một phần payload nếu được phép lưu.
- TCP options như timestamp option nếu có.
- Nội dung ứng dụng hoặc request ID nếu dữ liệu đã được giải mã và được phép sử dụng.

TCP retransmission tạo nhiều lần xuất hiện của cùng một dải sequence number. Khi đối chiếu hai đầu, cần phân biệt bản truyền đầu tiên với retransmission; không đếm chúng thành hai thông điệp ứng dụng khác nhau.

### UDP

UDP không có sequence number hoặc ACK trong header. Có thể ghép dựa trên:

- Source/destination IP và port, có xét NAT.
- UDP payload length và hash/fingerprint payload nếu chính sách dữ liệu cho phép.
- Sequence number, message ID hoặc timestamp do ứng dụng đặt trong payload.
- Nội dung protocol ID và request ID.
- Thời điểm tương đối sau khi đã hiệu chỉnh clock offset.

Nếu UDP payload không có ID, hai datagram giống nhau gửi gần nhau có thể khó phân biệt. Khi thiết kế protocol ứng dụng, sequence number và message ID giúp quan sát loss, duplicate và reorder đáng tin cậy hơn.

## 10. Hiệu chỉnh clock offset trước khi tính one-way delay

Giả sử capture tại máy A ghi packet ở thời điểm `tA`, capture tại máy B ghi cùng packet ở `tB`. Định nghĩa:

- `offsetA`: đồng hồ A trừ thời gian tham chiếu.
- `offsetB`: đồng hồ B trừ thời gian tham chiếu.
- `delta = offsetB - offsetA`: đồng hồ B nhanh/chậm hơn A bao nhiêu.
- `d`: độ trễ thực từ điểm capture A đến điểm capture B.

Khi đó:

`tB - tA = d + delta`

Và độ trễ đã hiệu chỉnh là:

`d = (tB - tA) - delta`

Ví dụ: capture B ghi packet muộn hơn capture A 14 ms. Nếu clock B nhanh hơn clock A 9 ms (`delta = +9 ms`), one-way delay ước lượng là `14 - 9 = 5 ms`.

Nếu không biết `delta`, phép trừ timestamp thô không cho ra one-way delay đáng tin cậy. Hãy lấy offset từ NTP/PTP monitoring gần thời điểm capture và ghi lại sai số ước lượng. Nếu offset thay đổi đáng kể trong phiên capture, một giá trị hiệu chỉnh cố định có thể không đủ; cần mô hình offset theo thời gian hoặc thu thập lại sau khi ổn định.

### Ví dụ với offset âm

Nếu B chậm hơn A 3 ms, `delta = -3 ms`. Nếu timestamp B trễ hơn timestamp A 8 ms, độ trễ thực ước lượng là `8 - (-3) = 11 ms`. Dấu của offset rất quan trọng; hãy ghi rõ quy ước thay vì chỉ ghi “lệch 3 ms”.

### Sai số của phép đo

Giả sử sai số offset tương đối giữa hai host có thể lên tới ±2 ms, timestamp có thể thêm sai số 0,2 ms mỗi điểm và capture point không hoàn toàn tương đương. Khi đó, kết quả one-way delay phải được báo kèm khoảng sai số; không nên trình bày 5,137 ms như một con số chính xác tuyệt đối.

Độ trễ mạng nhỏ hơn hoặc cùng cỡ với sai số đồng hồ không thể đo tin cậy bằng cách trừ hai timestamp host thông thường. Hãy dùng PTP/hardware timestamping hoặc đo RTT tại cùng một host nếu phù hợp.

## 11. RTT và one-way delay khác nhau

- **RTT (Round-Trip Time):** thời gian từ lúc một endpoint gửi packet/request đến khi nhận response/ACK tương ứng. Nếu đo bằng cùng một monotonic clock tại một host, không cần đồng bộ đồng hồ với host kia.
- **One-way delay:** thời gian packet đi từ một điểm capture đến điểm khác. Muốn tính bằng timestamp của hai host, cần đồng bộ và biết sai số offset.

RTT bao gồm chiều đi, xử lý tại đầu xa và chiều về. Không thể chia RTT cho hai rồi khẳng định đó là one-way delay nếu đường đi bất đối xứng hoặc thời gian xử lý ở đầu xa đáng kể.

Trong TCP, RTT estimator của TCP stack được tính từ ACK và các quy tắc đo riêng; giá trị Wireshark hiển thị có thể là ước lượng từ packet capture. Với UDP, ứng dụng có thể đo RTT bằng request/response có ID, dùng monotonic clock tại sender.

## 12. Đối chiếu hai capture bằng công cụ

### Hợp nhất file capture

Nếu cả hai file có timestamp từ đồng hồ đã đồng bộ và metadata được ghi rõ, có thể hợp nhất để xem timeline chung bằng `mergecap`:

~~~bash
mergecap -w combined.pcapng sender.pcap receiver.pcap
~~~

`mergecap` sắp xếp packet theo timestamp được lưu trong file; nó không tự hiệu chỉnh clock offset giữa hai máy. Nếu chưa đồng bộ hoặc chưa hiệu chỉnh, file hợp nhất có thể đặt packet sai thứ tự thời gian. Giữ bản gốc và ghi lại offset hiệu chỉnh bên ngoài hoặc dùng bản sao đã được điều chỉnh bằng công cụ phù hợp.

### Trích xuất timestamp và trường TCP bằng tshark

~~~bash
tshark -r sender.pcap -Y "tcp.stream == 0" \
  -T fields -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.seq -e tcp.ack -e tcp.len
~~~

Ví dụ lọc IPv4 TCP stream. Với IPv6, dùng trường `ipv6.src`/`ipv6.dst`; với UDP, trích `udp.srcport`, `udp.dstport`, `udp.length` và các trường ứng dụng nếu Wireshark giải mã được. Tên field phụ thuộc protocol và phiên bản Wireshark.

### So sánh thủ công có kiểm soát

1. Chọn một packet có dấu hiệu nhận diện tốt, chẳng hạn TCP sequence range hoặc application message ID.
2. Ghi timestamp tại capture A và capture B.
3. Ghi clock offset tương đối giữa hai host gần thời điểm đó.
4. Tính one-way delay đã hiệu chỉnh và khoảng sai số.
5. Lặp lại trên nhiều packet để xem độ trễ ổn định hay tăng dần.
6. Kiểm tra retransmission, reordering, capture drops và các khác biệt do NAT/offload.

## 13. Xác định vị trí packet bị mất hoặc trì hoãn

Giả sử cùng một TCP segment có sequence range `1000–1499`:

| Quan sát | Kết luận có thể |
|---|---|
| Có ở sender capture, không có ở receiver capture | Packet có thể mất trên đường đi, bị lọc, hoặc receiver capture bỏ lỡ. Kiểm tra drop counters và điểm capture. |
| Có ở receiver capture nhưng ứng dụng không log nhận | Packet đã đến host capture point; kiểm tra kernel socket queue, firewall cục bộ, process và parser. |
| Có ở receiver nhưng timestamp trễ sau hiệu chỉnh | Có thể có queueing delay hoặc đường đi chậm; kiểm tra các điểm capture trung gian. |
| Có retransmission ở sender và segment gốc không thấy ở receiver | Có thể packet gốc mất trên đường đi hoặc receiver capture không ghi được. |
| Receiver gửi ACK nhưng sender không thấy ACK | Chiều về có thể mất hoặc sender capture bị drop; kiểm tra capture hai chiều. |

Một capture ở hai endpoint chỉ khoanh vùng mất packet trong đoạn giữa hai điểm quan sát. Muốn tìm chính xác thiết bị hoặc hop gây mất, cần thêm capture tại các điểm trung gian hoặc telemetry của switch/router/firewall.

Đừng nhầm “không thấy packet trong pcap” với “packet chắc chắn bị mất trên mạng”. Capture có thể drop do CPU, buffer, filter, NIC offload hoặc interface được chọn không phải đường đi thực tế.

## 14. Ví dụ timeline kết hợp packet và log ứng dụng

Một request TCP có thể được ghi nhận ở các điểm sau:

| Sự kiện | Host | Timestamp UTC |
|---|---|---|
| Client bắt đầu gửi request | Client | 10:00:00.100Z |
| Segment mang byte cuối request rời interface | Client capture | 10:00:00.102Z |
| Segment cuối đến interface server | Server capture | 10:00:00.109Z |
| Ứng dụng server đọc đủ frame | Server log | 10:00:00.110Z |
| Server hoàn tất xử lý | Server log | 10:00:00.125Z |
| Response rời server | Server capture | 10:00:00.127Z |
| Response đến client | Client capture | 10:00:00.134Z |

Các con số chỉ minh họa. Trước khi tính chênh lệch giữa Client và Server, cần hiệu chỉnh offset của hai clock. Timestamp capture tại interface cũng không đồng nghĩa thời điểm ứng dụng gọi `read()`; log ứng dụng cần ghi thời điểm riêng. Đoạn thời gian giữa “packet đến server” và “ứng dụng đọc đủ frame” có thể gồm xử lý kernel, scheduling và thời gian chờ dữ liệu còn thiếu.

Nên thêm request ID hoặc trace ID vào log ứng dụng để ghép packet với request. Không ghi payload nhạy cảm chỉ để tương quan; dùng ID không nhạy cảm và giới hạn quyền truy cập pcap.

## 15. Những nhầm lẫn thường gặp

- **“Timestamp nanosecond nghĩa là chính xác nanosecond.”** Độ phân giải timestamp không phải độ chính xác của đồng hồ.
- **“Chỉ cần bật NTP là hai máy có cùng thời gian tuyệt đối.”** NTP có offset và sai số; cần đọc trạng thái đồng bộ gần thời điểm capture.
- **“Có thể trừ monotonic clock giữa hai máy.”** Monotonic clock có origin riêng theo host; dùng cho duration nội bộ, không dùng để ghép timestamp xuyên máy.
- **“RTT chia đôi bằng one-way delay.”** Đường đi có thể bất đối xứng và đầu xa có thời gian xử lý.
- **“`mergecap` tự sửa clock skew.”** Công cụ hợp nhất theo timestamp có sẵn; nó không biết offset giữa host.
- **“Packet không có trong capture là packet mất trên mạng.”** Capture drops, filter, offload và sai interface có thể làm packet biến mất khỏi file.
- **“TCP packet ở hai đầu phải có kích thước giống hệt.”** TSO/GSO/GRO/LRO và vị trí capture có thể làm packet được quan sát với segmentation khác nhau.
- **“NAT làm mất khả năng đối chiếu.”** NAT có thể đổi tuple; sequence number, payload/message ID và mapping log vẫn hỗ trợ ghép packet.
- **“Một điểm capture đủ xác định hop gây mất.”** Hai endpoint chỉ khoanh vùng đoạn giữa chúng; cần thêm điểm quan sát để xác định thiết bị cụ thể.
- **“Thời gian file pcap là thời gian packet.”** Thời gian file copy/modified khác timestamp packet lưu bên trong pcap/pcapng.

## Ghi nhớ

Muốn đối chiếu capture hai đầu, trước hết phải biết clock offset và sai số giữa hai host. Dùng NTP/chrony cho đồng bộ hệ thống thông thường; dùng PTP và hardware timestamping khi cần độ chính xác cao và hạ tầng hỗ trợ. Ghi timestamp UTC có timezone, đồng thời dùng monotonic clock để đo duration nội bộ. Capture ở đúng interface với filter, snap length và buffer phù hợp; kiểm tra packet drops. Ghép cùng packet bằng 5-tuple, TCP sequence/ACK hoặc application message ID, có xét NAT và offload. One-way delay được tính bằng chênh lệch timestamp sau khi trừ clock offset tương đối; RTT nên đo tại cùng một host và không mặc định bằng hai lần one-way delay. `mergecap` chỉ hợp nhất theo timestamp đã lưu, không tự hiệu chỉnh clock. Khi packet không xuất hiện ở một capture, kiểm tra chất lượng capture và thêm điểm quan sát trước khi kết luận mất trên mạng.
