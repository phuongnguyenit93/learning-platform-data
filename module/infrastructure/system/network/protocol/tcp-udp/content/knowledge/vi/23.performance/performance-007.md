# TSO, GSO, GRO, LRO và sai khác khi quan sát trên máy

Khi bắt gói TCP trên chính máy gửi hoặc máy nhận, Wireshark đôi khi hiển thị segment lớn hơn MTU, packet có checksum sai hoặc số lượng packet khác với những gì một thiết bị capture độc lập nhìn thấy. Điều đó không nhất thiết có nghĩa mạng truyền packet sai. Card mạng và kernel có thể dùng các cơ chế **offload** để gộp hoặc chia dữ liệu ở những điểm khác nhau trong đường xử lý.

Các tên thường gặp là **TSO (TCP Segmentation Offload)**, **GSO (Generic Segmentation Offload)**, **GRO (Generic Receive Offload)** và **LRO (Large Receive Offload)**. TSO/GSO giúp trì hoãn việc chia khối dữ liệu lớn thành segment khi gửi; GRO/LRO giúp gộp packet nhận được để giảm chi phí xử lý. Checksum offload chuyển việc tính hoặc kiểm tra checksum sang NIC.

Những cơ chế này thay đổi cách kernel/NIC xử lý packet và cách packet xuất hiện tại điểm capture. Chúng không làm thay đổi byte stream TCP mà ứng dụng nhận, và packet thực sự đi trên dây vẫn phải tuân theo MTU cùng các quy tắc giao thức của đường truyền.

Sau bài học, bạn có thể:

- Mô tả đường đi TX/RX từ socket qua kernel, driver và NIC.
- Phân biệt TSO với GSO, GRO với LRO và checksum offload.
- Giải thích vì sao packet capture trên endpoint có thể hiển thị packet lớn hơn MTU hoặc checksum chưa hoàn chỉnh.
- Phân biệt segment được kernel tạo, segment NIC phát trên dây và aggregate kernel giao lên TCP.
- Đọc `ethtool`, `ss`, Wireshark và công cụ Windows để kiểm tra trạng thái offload.
- Thiết kế phép thử so sánh capture endpoint với TAP/SPAN một cách có kiểm soát.
- Chẩn đoán cảnh báo checksum, packet size bất thường và sai khác packet count mà không kết luận nhầm có lỗi mạng.
- Biết khi nào nên giữ offload để đạt hiệu năng và khi nào có thể tắt tạm thời trong lab để cô lập vấn đề.

## 1. Vì sao NIC và kernel cần offload?

Mỗi packet cần công việc xử lý: tạo header, tính checksum, phân đoạn dữ liệu, nhận interrupt hoặc xử lý queue, phân loại và chuyển dữ liệu lên tầng trên. Ở tốc độ mạng cao, xử lý từng packet riêng lẻ có thể tiêu thụ nhiều CPU và tạo nhiều lần chuyển ngữ cảnh hoặc interrupt.

Offload chuyển một phần công việc sang NIC hoặc gộp nhiều packet để kernel xử lý hiệu quả hơn. Ví dụ, thay vì yêu cầu CPU tạo hàng chục TCP segment nhỏ, kernel có thể đưa một buffer lớn cùng metadata cho NIC; NIC chia buffer thành các segment phù hợp với MSS và tính checksum trước khi truyền.

Lợi ích thường gặp:

- Giảm số lần kernel phải xử lý packet riêng lẻ.
- Giảm số descriptor hoặc lần gọi driver cần thiết cho một lượng dữ liệu lớn.
- Giảm tải CPU và tăng throughput.
- Tăng hiệu quả nhận dữ liệu nhờ gộp nhiều packet trước khi xử lý ở tầng trên.

Đổi lại, packet capture lấy tại endpoint có thể nằm trước hoặc sau một bước offload. Công cụ bắt gói có thể nhìn thấy buffer lớn ở dạng chưa phân đoạn hoặc một aggregate đã được gộp, thay vì từng Ethernet frame đúng như trên dây.

## 2. Đường đi dữ liệu khi gửi và nhận

Đường đi đơn giản hóa của TCP khi gửi:

```text
Ứng dụng
   |
   | write()/send()
   v
TCP stack trong kernel
   |
   | tạo metadata và buffer; có thể dùng GSO/TSO
   v
Network driver / TX descriptor ring
   |
   | NIC nhận buffer lớn hoặc các buffer đã phân đoạn
   v
NIC
   |
   | TSO chia TCP data thành segment; checksum offload tính checksum
   v
Ethernet frame thực sự trên dây
```

Đường đi đơn giản hóa khi nhận:

```text
Ethernet frame trên dây
   |
   v
NIC
   |
   | checksum validation; có thể LRO
   v
RX descriptor / driver
   |
   | GRO có thể gộp các packet tương thích
   v
IP và TCP stack trong kernel
   |
   v
Socket receive buffer
   |
   v
Ứng dụng đọc byte stream
```

Sơ đồ là mô hình khái niệm. Thứ tự chi tiết và điểm capture phụ thuộc hệ điều hành, driver, NIC, virtual switch, hypervisor, container và công cụ bắt gói. Một số offload chạy ở NIC, một số chạy trong kernel hoặc virtual networking stack.

## 3. TSO — TCP Segmentation Offload

**TSO** cho phép kernel giao một khối TCP data lớn cho NIC thay vì tự tạo mọi TCP segment riêng. NIC chia dữ liệu thành các segment TCP phù hợp với MSS đã cấu hình, cập nhật sequence number và các trường liên quan, rồi tạo frame để truyền.

Ví dụ, ứng dụng ghi 64 KB vào TCP socket. Với MSS khoảng 1460 byte, dữ liệu cần được phát thành nhiều segment. Khi TSO hoạt động, kernel có thể giao một buffer lớn cùng metadata cho NIC; NIC thực hiện phân đoạn trước khi phát các frame trên đường truyền.

```text
Trước TSO tại host:
  một buffer TCP lớn: [---------------- 64 KB ----------------]
                              |
                              v
NIC thực hiện segmentation:
  [MSS][MSS][MSS][MSS] ... [segment cuối]
     |    |    |    |            |
     +----+----+----+------------+
                  |
                  v
             Các frame trên dây
```

TSO chủ yếu áp dụng cho TCP. Không nên gọi TSO là cơ chế chia mọi loại UDP datagram; một số hệ thống có UDP segmentation offload hoặc tính năng UDP GSO riêng, nhưng đó là cơ chế khác và phụ thuộc nền tảng.

### TSO không làm packet trên dây vượt MTU

Một buffer lớn mà host capture nhìn thấy không phải một Ethernet frame 64 KB được truyền nguyên vẹn trên Ethernet MTU 1500. NIC chia buffer thành các segment phù hợp với MSS/MTU trước khi phát. Vì vậy, packet capture tại host gửi có thể hiển thị một TCP packet lớn hơn MTU trong khi capture trên TAP/SPAN cho thấy nhiều frame nhỏ.

## 4. GSO — Generic Segmentation Offload

**GSO** là cơ chế tổng quát trong kernel cho phép các tầng mạng làm việc với một buffer lớn (thường gọi là super-packet hoặc skb lớn) và trì hoãn việc phân đoạn đến một điểm muộn hơn trong đường gửi.

Nếu thiết bị hỗ trợ TSO phù hợp, kernel/driver có thể chuyển buffer lớn xuống NIC để NIC phân đoạn. Nếu không có hardware offload tương ứng hoặc packet đi qua đường xử lý cần phân đoạn bằng phần mềm, kernel có thể thực hiện segmentation trước khi giao xuống thiết bị.

Điểm cần phân biệt:

- **GSO** là cơ chế tổng quát ở software/kernel để trì hoãn segmentation.
- **TSO** là khả năng NIC thực hiện segmentation TCP ở phần cứng.
- Một buffer GSO có thể được chia ở kernel hoặc được ánh xạ sang offload phần cứng tùy thiết bị và đường đi.

GSO không có nghĩa kernel bỏ qua MSS hoặc MTU. Trước khi packet được phát ra interface vật lý, dữ liệu phải được chia theo giới hạn của đường truyền và giao thức.

## 5. GRO — Generic Receive Offload

**GRO** gộp các packet nhận được có thể ghép liên tiếp thành một aggregate để giảm số lần xử lý ở tầng trên. Với TCP, các segment tương thích có thể được gộp thành một buffer lớn hơn trước khi chuyển tiếp lên các tầng tiếp theo trong kernel.

Ví dụ, NIC nhận nhiều TCP segment liên tiếp:

```text
Trên dây:
  Frame 1: SEQ 1000, payload 1460 byte
  Frame 2: SEQ 2460, payload 1460 byte
  Frame 3: SEQ 3920, payload 1460 byte

Sau GRO trong host:
  Aggregate: byte stream liên tục 4380 byte
```

GRO giảm overhead xử lý packet nhưng làm một số điểm capture trong host nhìn thấy aggregate lớn hơn một frame vật lý. TCP vẫn nhận cùng chuỗi byte theo thứ tự; GRO không biến TCP stream thành một message ứng dụng.

GRO cần kiểm tra điều kiện tương thích trước khi gộp. Không phải mọi packet liền nhau đều được ghép chung; flow, sequence, header, checksum và metadata phải đáp ứng quy tắc của triển khai.

## 6. LRO — Large Receive Offload

**LRO** cũng nhằm gộp packet nhận thành khối lớn để giảm tải xử lý. Khác biệt phổ biến là LRO được thực hiện trong NIC hoặc driver/hardware receive path, còn GRO là cơ chế generic ở kernel có khả năng xử lý linh hoạt hơn trong software stack.

LRO có thể gộp mạnh nhưng thường có giới hạn về loại traffic và điều kiện packet. Vì aggregate LRO có thể không giữ được mọi đặc tính của từng packet ban đầu, LRO có thể không phù hợp ở các hệ thống cần forward hoặc xử lý chính xác từng packet. Một số driver/hệ điều hành ưu tiên GRO và tắt LRO trong các vai trò routing/bridging hoặc môi trường ảo hóa; hành vi cụ thể tùy nền tảng.

Không nên coi GRO và LRO là hai tên gọi cho cùng một công tắc:

- GRO: aggregation ở receive path tổng quát của kernel.
- LRO: aggregation ở NIC/driver hoặc receive path chuyên biệt.
- Cả hai có thể khiến capture trên endpoint hiển thị packet aggregate lớn hơn frame trên dây.

## 7. So sánh TSO, GSO, GRO và LRO

| Cơ chế | Hướng | Nơi thực hiện thường gặp | Công việc | Dấu hiệu có thể thấy trong capture endpoint |
|---|---|---|---|---|
| TSO | TX | NIC | NIC chia TCP buffer lớn thành các TCP segment | Packet outgoing có payload lớn hơn MSS/MTU trước khi NIC phân đoạn |
| GSO | TX | Kernel/software, có thể phối hợp TSO | Trì hoãn segmentation đến điểm muộn hơn trong stack | Buffer outgoing lớn được capture trước điểm segmentation |
| GRO | RX | Kernel/software receive path | Gộp packet tương thích thành aggregate | Packet incoming lớn hơn frame trên dây sau điểm GRO |
| LRO | RX | NIC/driver hoặc receive path chuyên biệt | Gộp nhiều packet nhận | Aggregate lớn xuất hiện ở điểm capture sau LRO |

Một cách nhớ nhanh: **TSO/GSO chia khi gửi; GRO/LRO gộp khi nhận.** TSO/GRO là các tên thường gặp trong đường xử lý TCP; GSO/GRO là cơ chế tổng quát của kernel Linux, còn TSO/LRO thường gắn với khả năng NIC/driver.

## 8. Checksum offload

Checksum offload chuyển việc tính hoặc kiểm tra checksum IP/TCP/UDP sang NIC.

### TX checksum offload

Khi gửi, kernel có thể để trường checksum ở trạng thái chưa hoàn thiện và đánh dấu metadata cho driver/NIC biết vị trí cần tính. NIC tính checksum cuối cùng trước khi phát frame.

Nếu capture được lấy ở host gửi trước khi NIC tính checksum, Wireshark có thể đánh dấu TCP/UDP checksum là incorrect hoặc unverified. Packet trên dây vẫn có thể mang checksum hợp lệ do NIC đã hoàn tất sau điểm capture.

### RX checksum offload

Khi nhận, NIC có thể kiểm tra checksum và báo kết quả qua metadata. Kernel dùng thông tin đó để tránh tính lại checksum bằng CPU. Công cụ capture có thể hiển thị trạng thái checksum dựa trên metadata hoặc cách driver cung cấp packet.

Checksum offload không bỏ qua quy tắc checksum của TCP/UDP. Nó chuyển công việc tính/kiểm tra sang phần cứng. Với UDP/IPv4, trường checksum bằng 0 có ý nghĩa đặc biệt là checksum không được dùng; không nhầm trường hợp đó với checksum offload. UDP/IPv6 thông thường vẫn yêu cầu checksum hợp lệ.

## 9. Vì sao Wireshark hiển thị packet lớn hơn MTU?

Giả sử interface có MTU 1500. TCP MSS IPv4 thường có thể là 1460 byte khi IP header 20 byte và TCP header 20 byte, không có option. Một capture trên host gửi có thể hiển thị `tcp.len` lớn hơn 1460 hoặc `frame.len` lớn hơn 1500.

Điều đó có thể xảy ra khi capture hook nhận buffer trước TSO/GSO. Host đã giao một buffer lớn xuống tầng dưới, nhưng NIC chưa chia thành các segment vật lý ở thời điểm capture.

Ở host nhận, GRO/LRO có thể gộp nhiều frame sau khi NIC nhận. Capture được thực hiện sau điểm gộp có thể hiển thị aggregate lớn hơn MTU.

```text
Capture tại host gửi (trước TSO):
  một packet/buffer lớn
            |
            v
       NIC segmentation
            |
Capture trên TAP/SPAN:
  nhiều frame <= MTU
            |
            v
       NIC nhận
            |
         GRO/LRO
            |
Capture tại host nhận (sau aggregation):
  một aggregate lớn
```

Vì vậy, packet lớn trong capture endpoint không tự chứng minh có frame Ethernet vượt MTU trên dây. Cần biết capture được lấy ở đâu so với driver/NIC và offload đang bật hay tắt.

## 10. Vì sao checksum sai chỉ ở capture phía gửi?

Một tình huống phổ biến:

1. Ứng dụng gửi TCP data.
2. Kernel tạo packet và để NIC tính TCP checksum.
3. Capture trên host gửi diễn ra trước khi NIC điền checksum cuối.
4. Wireshark đọc packet buffer và tính lại checksum từ nội dung đang thấy.
5. Công cụ báo checksum incorrect.
6. NIC tính checksum đúng rồi phát frame.
7. Capture độc lập trên đường truyền thấy checksum hợp lệ.

Đây là dấu hiệu có thể liên quan TX checksum offload. Không nên tắt offload chỉ vì một cảnh báo checksum ở capture phía gửi. Hãy so sánh capture phía nhận hoặc TAP/SPAN trước khi kết luận.

Nếu capture ở điểm độc lập và receiver đều thấy checksum sai, cần điều tra sâu hơn: packet thực sự bị hỏng, driver/NIC lỗi, thiết bị trung gian sửa header không cập nhật checksum, capture thiếu byte hoặc phần mềm tạo packet sai.

## 11. MSS, MTU và segmentation

MTU là kích thước tối đa của IP packet mà một interface có thể truyền trên một link mà không cần phân mảnh ở tầng IP. MSS là lượng TCP payload tối đa trong một TCP segment, thường được thương lượng trong SYN và được tính dựa trên MTU cùng kích thước IP/TCP header.

Với Ethernet MTU 1500 và header cơ bản:

| Trường hợp | Tính toán | MSS ví dụ |
|---|---|---:|
| IPv4, header IP 20 byte, TCP 20 byte | 1500 - 20 - 20 | 1460 byte |
| IPv6, header IP 40 byte, TCP 20 byte | 1500 - 40 - 20 | 1440 byte |

TCP options như timestamps làm header TCP dài hơn trong packet thực tế; cách stack áp dụng MSS và padding/options cần được hiểu theo TCP implementation. Tunnel/VPN/encapsulation có thể làm Path MTU thấp hơn MTU của interface vật lý.

TSO/GSO không cho phép dữ liệu trên dây vượt MSS/MTU. Chúng chỉ trì hoãn nơi thực hiện segmentation. GRO/LRO gộp packet sau khi nhận; aggregate nội bộ có thể lớn hơn MTU vì nó không phải một frame được truyền trên dây.

## 12. UDP và các cơ chế segmentation offload

TSO là TCP Segmentation Offload nên không áp dụng trực tiếp cho UDP. Một số hệ thống có UDP segmentation offload hoặc hỗ trợ UDP GSO để giảm chi phí gửi nhiều datagram. Tuy nhiên, semantics UDP vẫn là từng datagram riêng biệt khi ra khỏi đường gửi; không được nhầm một buffer UDP lớn nội bộ với một UDP datagram khổng lồ được truyền trên dây.

Nếu ứng dụng gửi một UDP datagram vượt khả năng MTU, IP có thể phân mảnh hoặc packet có thể bị lỗi/loại tùy IP version, đường đi và cấu hình. UDP segmentation offload, nếu được hỗ trợ, cho phép kernel/NIC tạo nhiều datagram UDP từ buffer lớn theo metadata; đây là cơ chế khác với TSO và phải được xác minh theo NIC/driver.

GRO cũng có thể hỗ trợ các loại traffic ngoài TCP tùy kernel và loại GSO/GRO tương ứng, nhưng không nên giả định mọi UDP flow đều được gộp. Khi phân tích UDP, kiểm tra chính xác tính năng offload của driver và capture point.

## 13. Kiểm tra offload trên Linux

`ethtool` thường là công cụ đầu tiên để xem tính năng offload của Ethernet interface.

```bash
ip link show
sudo ethtool -k eth0
```

Thay `eth0` bằng tên interface thật. Output có thể liệt kê:

- `tcp-segmentation-offload` (TSO).
- `generic-segmentation-offload` (GSO).
- `generic-receive-offload` (GRO).
- `large-receive-offload` (LRO), nếu driver hỗ trợ.
- `tx-checksumming` và `rx-checksumming`.
- Các tính năng liên quan như scatter-gather hoặc UDP segmentation.

Trạng thái có thể là `on`, `off` hoặc `fixed`; `fixed` thường có nghĩa driver/NIC không cho thay đổi qua lệnh đó. Một số tính năng có thể phụ thuộc vào tính năng khác.

### Tắt tạm thời trong lab

Để cô lập ảnh hưởng của segmentation/aggregation trong một phép thử được kiểm soát, có thể tắt các tính năng được driver hỗ trợ:

```bash
sudo ethtool -K eth0 tso off gso off gro off lro off
```

Không phải interface nào cũng hỗ trợ tất cả tùy chọn; lệnh có thể báo lỗi cho tính năng không tồn tại hoặc không thay đổi được. Ghi lại trạng thái ban đầu trước khi thử và khôi phục đúng trạng thái sau đó.

Có thể kiểm tra riêng checksum offload:

```bash
sudo ethtool -K eth0 tx off rx off
```

Lệnh này có thể ảnh hưởng hiệu năng và một số driver không cho tắt riêng từng hướng. Chỉ dùng trong lab hoặc cửa sổ bảo trì được phép. Không thay đổi offload trên interface đang phục vụ production chỉ để làm capture “đẹp” hơn.

### Khôi phục

Nếu trước thử nghiệm tất cả tính năng được bật, có thể bật lại các tính năng được hỗ trợ:

```bash
sudo ethtool -K eth0 tso on gso on gro on lro on
sudo ethtool -K eth0 tx on rx on
```

Không chạy lệnh khôi phục mù quáng nếu trạng thái ban đầu khác. Dùng output `ethtool -k` đã lưu để khôi phục đúng cấu hình trước đó.

## 14. Kiểm tra trên Windows

Windows NIC driver có thể cung cấp các tính năng tương tự với tên khác, chẳng hạn:

- **Large Send Offload (LSO):** tương tự vai trò TSO ở đường gửi TCP.
- **Receive Segment Coalescing (RSC):** gộp segment nhận ở receive path.
- **Checksum Offload:** NIC tính/kiểm tra checksum.
- Các tính năng RSS, VMQ hoặc offload khác có thể ảnh hưởng phân phối xử lý, nhưng không đồng nghĩa với segmentation/coalescing.

PowerShell có thể dùng các cmdlet NetAdapter nếu driver và phiên bản Windows hỗ trợ:

```powershell
Get-NetAdapter
Get-NetAdapterLso
Get-NetAdapterRsc
Get-NetAdapterChecksumOffload
Get-NetAdapterAdvancedProperty -Name "Ethernet"
```

Thay `Ethernet` bằng tên adapter thực tế. Không phải driver nào cũng công bố mọi thuộc tính hoặc cmdlet trả cùng một bộ trường. Có thể kiểm tra Device Manager → Network Adapter → Properties → Advanced để xem tên tính năng mà driver cung cấp.

Muốn thay đổi cấu hình, dùng giao diện quản trị hoặc cmdlet tương ứng sau khi đã lưu trạng thái ban đầu và có quyền phù hợp. Việc disable LSO/RSC/checksum offload có thể làm giảm throughput hoặc tăng CPU; chỉ nên thực hiện trong phép thử có kiểm soát rồi khôi phục cấu hình.

## 15. Quan sát bằng Wireshark

Khi phân tích capture, hãy đọc packet cùng bối cảnh offload và điểm capture.

Các trường thường hữu ích:

| Trường/Filter | Ý nghĩa |
|---|---|
| `frame.len` | Độ dài frame mà capture ghi nhận; không phải lúc nào cũng là kích thước frame vật lý nếu capture ở endpoint sau/trước offload |
| `ip.len` | Tổng độ dài IPv4 packet theo header |
| `ipv6.plen` | Payload length của IPv6 packet |
| `tcp.len` | Số byte TCP payload được giải mã trong packet/aggregate |
| `tcp.checksum.status` | Trạng thái kiểm tra TCP checksum theo dữ liệu capture và khả năng giải mã |
| `udp.checksum.status` | Trạng thái kiểm tra UDP checksum nếu có |
| `tcp.analysis.retransmission` | Segment Wireshark nhận diện là retransmission |
| `tcp.analysis.out_of_order` | Packet được nhận diện là đến sai thứ tự |
| `tcp.stream == 0` | Giới hạn vào một TCP stream cụ thể |

### Quy trình kiểm tra packet lớn bất thường

1. Xác định capture được lấy trên host gửi, host nhận, virtual switch hay TAP/SPAN.
2. Kiểm tra MTU của interface và Path MTU nếu biết.
3. Xem `tcp.len`, `ip.len` và `frame.len`; phân biệt TCP payload với tổng IP/frame length.
4. Trên host gửi, kiểm tra TSO/GSO và TX checksum offload.
5. Trên host nhận, kiểm tra GRO/LRO và RX checksum offload.
6. Nếu cần xác nhận packet trên dây, lấy capture độc lập ở TAP/SPAN hoặc port mirror.
7. So sánh cùng flow, cùng khoảng thời gian và cùng chiều truyền.

### Quy trình kiểm tra checksum warning

1. Xác định cảnh báo xảy ra trên packet outgoing hay incoming.
2. Nếu outgoing tại sender, kiểm tra TX checksum offload trước.
3. So sánh với capture tại receiver hoặc TAP/SPAN.
4. Nếu checksum hợp lệ ở điểm độc lập, cảnh báo ở endpoint có thể do capture trước khi NIC hoàn thiện checksum.
5. Nếu checksum sai ở nhiều điểm độc lập, điều tra packet thực sự bị hỏng, thiết bị trung gian, driver hoặc packet generator.

Không kết luận retransmission chỉ từ việc capture host gửi hiển thị packet lớn. Dùng sequence number, ACK, timing và capture ở điểm phù hợp để xác định mất gói thật.

## 16. Capture point quyết định điều bạn nhìn thấy

Một packet capture là ảnh chụp dữ liệu tại một điểm trong pipeline. Các điểm thường gặp:

- **Application/socket tracing:** thấy buffer ứng dụng gửi/nhận; không nhất thiết thấy IP/TCP header hoặc frame.
- **Kernel capture trên TX:** có thể thấy buffer trước NIC segmentation hoặc sau một số bước GSO, tùy hook.
- **NIC/driver RX capture:** có thể thấy packet sau một số bước hardware processing.
- **Capture sau GRO/LRO:** có thể thấy aggregate thay vì từng packet vật lý.
- **TAP hoặc SPAN:** thường thấy frame đã phát/đến tại điểm mạng đó; vẫn cần hiểu vị trí TAP/SPAN, VLAN tag, packet truncation và cấu hình switch mirror.

Không phải mọi TAP/SPAN đều hoàn hảo: SPAN port có thể drop khi oversubscribed, capture NIC có thể mất packet, VLAN tag có thể được xử lý riêng và timestamp có thể khác. Khi điều tra sự cố, ghi rõ vị trí, hướng, tốc độ capture và trạng thái offload.

## 17. Phân biệt offload với lỗi MTU hoặc fragmentation

Một packet lớn trong capture endpoint có thể là aggregate do TSO/GSO/GRO/LRO. Một packet lớn thật sự trên đường truyền hoặc fragmentation là vấn đề khác.

| Hiện tượng | Offload là khả năng? | Cách kiểm tra |
|---|---|---|
| Host gửi capture thấy TCP payload lớn hơn MSS | Có, TSO/GSO thường là nguyên nhân | So sánh với TAP/SPAN hoặc capture receiver; kiểm tra TSO/GSO |
| Host nhận capture thấy aggregate lớn hơn MTU | Có, GRO/LRO có thể gộp | Kiểm tra GRO/LRO và capture trước/sau aggregation |
| IPv4 có nhiều fragment với cùng identification | Không phải TSO; có thể là IP fragmentation thật | Xem IPv4 flags/fragment offset và capture trên đường truyền |
| Packet bị drop do PMTU black hole | Không thể kết luận từ packet lớn ở endpoint | Kiểm tra ICMP Fragmentation Needed/Packet Too Big, PMTU và retransmission |
| UDP datagram lớn bị phân mảnh | Có thể là fragmentation IP thật; UDP GSO là khả năng riêng nếu được hỗ trợ | Kiểm tra IP fragments, UDP length và tính năng UDP segmentation |

Với IPv4, fragmentation có thể xảy ra nếu DF không đặt và packet vượt MTU; với IPv6, router không phân mảnh thay cho nguồn gửi. TCP thường dùng MSS và Path MTU Discovery để tránh IP fragmentation. Offload segmentation diễn ra ở đường gửi để tạo segment phù hợp; nó không giống IP fragmentation.

## 18. Tình huống thực tế: Wireshark báo TCP checksum incorrect

Một kỹ sư bắt gói trên máy gửi và thấy nhiều TCP packet có checksum incorrect. Ứng dụng vẫn truyền file thành công, máy nhận không báo lỗi và capture ở switch mirror cho thấy checksum hợp lệ.

Phân tích hợp lý:

1. Capture tại máy gửi có thể xảy ra trước TX checksum offload.
2. Wireshark nhìn thấy checksum chưa được NIC tính xong nên báo incorrect.
3. NIC hoàn thiện checksum trước khi phát frame.
4. TAP/SPAN thấy checksum đúng, xác nhận packet trên dây hợp lệ.

Kết luận: đây nhiều khả năng là khác biệt điểm capture do checksum offload, không phải lỗi checksum trên mạng. Nếu chỉ có capture ở sender, kết luận cần giữ ở mức giả thuyết cho đến khi kiểm chứng.

## 19. Tình huống thực tế: packet count ở sender và receiver khác nhau

Capture sender cho thấy 10.000 packet, capture receiver chỉ thấy 2.000 packet lớn. Điều này không tự chứng minh 8.000 packet bị mất. Receiver có thể dùng GRO/LRO và capture sau aggregation, nên nhiều segment trên dây được biểu diễn thành ít aggregate.

Để xác định loss:

- So sánh sequence number và byte range TCP, không chỉ đếm số dòng packet.
- Kiểm tra ACK, retransmission và khoảng trống sequence.
- Kiểm tra capture drop counter ở mỗi điểm.
- Capture tại TAP/SPAN nếu cần packet count trên dây.
- Tắt tạm aggregation trong lab để kiểm tra xem packet count có thay đổi tương ứng không.

Packet count khác nhau giữa các capture point có thể do offload, capture drop, filter hoặc khác biệt thời điểm. Cần dùng byte sequence và timing để xác định mất gói thực.

## 20. Bảo toàn hiệu năng khi chẩn đoán

Tắt offload có thể hữu ích để cô lập một lỗi driver hoặc làm capture endpoint dễ đọc hơn, nhưng không nên trở thành cấu hình mặc định cho production.

Khi tắt TSO/GSO/GRO/LRO/checksum offload:

- CPU có thể tăng do kernel xử lý nhiều packet hơn.
- Throughput có thể giảm.
- Interrupt/packet processing rate có thể tăng.
- Latency có thể thay đổi vì batching và scheduling thay đổi.
- Kết quả đo trước/sau không còn phản ánh cùng cấu hình vận hành.

Quy trình tốt là lưu trạng thái ban đầu, thay đổi một nhóm tính năng tại một thời điểm, chạy lại cùng workload, ghi metric, rồi khôi phục cấu hình. Nếu sự cố chỉ xuất hiện khi một offload bật, thu thập driver version, NIC firmware, OS version và packet capture để điều tra tương thích trước khi quyết định tắt lâu dài.

## 21. Checklist chẩn đoán

Khi packet capture cho thấy packet lớn, checksum sai hoặc packet count khác thường, hãy kiểm tra theo thứ tự:

1. **Xác định capture point:** sender, receiver, virtual switch, TAP hay SPAN?
2. **Xác định chiều truyền:** TX hay RX? Cảnh báo checksum thường có ý nghĩa khác nhau theo chiều.
3. **Kiểm tra MTU/MSS:** phân biệt TCP payload, IP length và Ethernet frame length.
4. **Kiểm tra offload:** TSO/GSO ở TX; GRO/LRO ở RX; TX/RX checksum offload.
5. **So sánh byte sequence:** dùng TCP sequence/ACK và reassembly thay vì chỉ đếm packet.
6. **Kiểm tra fragmentation:** xem IPv4 fragment offset/flags hoặc IPv6 fragmentation header.
7. **Kiểm tra capture loss:** xem drop counter của tcpdump/Wireshark/NIC và khả năng oversubscribe SPAN.
8. **Thử phép đo độc lập:** capture TAP/SPAN hoặc endpoint đối diện.
9. **Thay đổi một biến:** tắt tạm một offload trong lab và lặp lại đúng workload.
10. **Khôi phục và ghi nhận:** bật lại theo trạng thái ban đầu; ghi OS, driver, NIC, MTU, feature flags và kết quả.

## 22. Bài thực hành

1. **Đọc trạng thái Linux:** chạy `ip link show` và `ethtool -k <interface>`. Ghi trạng thái TSO, GSO, GRO, LRO và checksum offload.
2. **Capture khi gửi TCP:** chạy một phép truyền file hoặc `iperf3` trong lab, bắt gói trên host gửi và ghi lại `tcp.len`, `ip.len` và `frame.len`.
3. **So sánh điểm capture:** nếu có hai host, bắt gói cùng flow trên sender và receiver. Nếu có TAP/SPAN, so sánh với frame trên đường truyền.
4. **Thử tắt segmentation/aggregation:** trong lab, lưu trạng thái ban đầu rồi tắt TSO/GSO/GRO/LRO được hỗ trợ. Chạy lại cùng workload và so sánh packet count, CPU và throughput.
5. **Khôi phục offload:** bật lại đúng các tính năng ban đầu. Xác nhận trạng thái bằng `ethtool -k`.
6. **Kiểm tra checksum offload:** so sánh cảnh báo checksum outgoing ở sender với checksum tại receiver/TAP. Xác định cảnh báo có biến mất sau NIC hay không.
7. **Phân biệt fragmentation:** tạo một phép thử có MTU thấp trong lab và quan sát IP fragmentation/PMTU; phân biệt fragment thật với super-packet nội bộ do offload.
8. **Windows adapter:** dùng `Get-NetAdapterLso`, `Get-NetAdapterRsc` và `Get-NetAdapterChecksumOffload` nếu hệ thống hỗ trợ; ghi tên driver và trạng thái.

Chỉ thay đổi offload trên interface lab hoặc trong cửa sổ bảo trì được phép. Không tắt hàng loạt tính năng trên NIC đang phục vụ production. Sau thử nghiệm, khôi phục đúng trạng thái đã ghi lại.

## 23. Những nhầm lẫn thường gặp

- **“TSO và GSO là cùng một thứ.”** Không hoàn toàn. TSO dùng khả năng segmentation của NIC; GSO là cơ chế tổng quát trong kernel để trì hoãn segmentation.
- **“GRO và LRO là cùng một thứ.”** Không hoàn toàn. GRO là aggregation ở kernel; LRO thường ở NIC/driver hoặc receive path chuyên biệt.
- **“Packet lớn hơn MTU trong capture chứng minh frame trên dây vượt MTU.”** Không. Có thể capture trước TSO/GSO hoặc sau GRO/LRO.
- **“Checksum incorrect ở sender chắc chắn packet hỏng.”** Không. TX checksum offload có thể chưa hoàn tất tại điểm capture.
- **“Offload thay đổi byte stream TCP.”** Không. TCP vẫn giao byte theo thứ tự; offload thay đổi cách xử lý packet nội bộ.
- **“TSO áp dụng trực tiếp cho UDP.”** Không. TSO là TCP Segmentation Offload; UDP có cơ chế segmentation riêng trên một số nền tảng.
- **“GRO/LRO làm mất packet.”** Không nhất thiết. Chúng gộp packet tương thích; packet count trong capture có thể giảm dù byte stream không mất.
- **“Packet count sender/receiver khác nhau chứng minh network loss.”** Không. Capture point, aggregation và capture drop đều có thể tạo khác biệt.
- **“Tắt offload luôn giúp hiệu năng hoặc chẩn đoán tốt hơn.”** Không. Tắt offload có thể tăng CPU và giảm throughput; chỉ dùng như phép thử có kiểm soát.
- **“TAP/SPAN luôn là nguồn dữ liệu hoàn hảo.”** Không. SPAN có thể drop khi quá tải; vị trí capture và cấu hình VLAN vẫn quan trọng.

## 24. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung hiệu năng tiếp theo, hãy tự trả lời:

- [ ] Vì sao NIC/kernel dùng packet offload?
- [ ] TSO chia dữ liệu ở đâu và dành cho loại traffic nào?
- [ ] GSO khác TSO như thế nào?
- [ ] GRO và LRO gộp packet ở đâu?
- [ ] Vì sao packet capture ở sender có thể thấy TCP payload lớn hơn MSS?
- [ ] Vì sao capture ở receiver có thể thấy aggregate lớn hơn MTU?
- [ ] TX checksum offload tạo cảnh báo checksum giả như thế nào?
- [ ] Vì sao offload không làm thay đổi byte stream TCP mà ứng dụng nhận?
- [ ] Làm thế nào phân biệt super-packet nội bộ với IP fragmentation thật?
- [ ] Dùng `ethtool -k` để kiểm tra feature nào?
- [ ] Trên Windows, LSO và RSC liên quan đến cơ chế nào?
- [ ] Vì sao nên so sánh endpoint capture với TAP/SPAN?
- [ ] Tại sao cần lưu trạng thái ban đầu và khôi phục sau phép thử?

Bạn đã nắm vững chủ đề khi có thể giải thích packet capture khác wire ra sao, phân biệt đúng bốn cơ chế TSO/GSO/GRO/LRO, kiểm tra checksum offload và xây dựng một phép thử có thể lặp lại mà không nhầm offload với packet loss hoặc lỗi MTU.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Offload | Chuyển một phần công việc xử lý packet từ CPU/kernel sang NIC hoặc một tầng xử lý chuyên biệt |
| TSO | TCP Segmentation Offload; NIC chia TCP buffer lớn thành các segment phù hợp để truyền |
| GSO | Generic Segmentation Offload; cơ chế kernel trì hoãn segmentation đến điểm muộn hơn |
| GRO | Generic Receive Offload; kernel gộp packet nhận tương thích trước khi xử lý ở tầng trên |
| LRO | Large Receive Offload; NIC/driver hoặc receive path chuyên biệt gộp packet nhận |
| Checksum offload | NIC tính checksum khi gửi hoặc kiểm tra checksum khi nhận |
| MSS | Maximum Segment Size; lượng TCP payload tối đa trong một segment theo thương lượng/cấu hình |
| MTU | Maximum Transmission Unit; kích thước IP packet tối đa trên một link/interface |
| Super-packet | Buffer/aggregate nội bộ lớn hơn một packet vật lý, được xử lý trước hoặc sau segmentation/aggregation |
| TX | Hướng truyền ra từ host/interface |
| RX | Hướng nhận vào host/interface |
| RSC | Receive Segment Coalescing trên Windows; cơ chế gộp segment nhận |
| LSO | Large Send Offload trên Windows; cơ chế segmentation TCP khi gửi |
| TAP | Thiết bị lấy bản sao lưu lượng trên đường truyền để capture độc lập |
| SPAN | Port mirroring trên switch để sao chép traffic đến cổng giám sát |
