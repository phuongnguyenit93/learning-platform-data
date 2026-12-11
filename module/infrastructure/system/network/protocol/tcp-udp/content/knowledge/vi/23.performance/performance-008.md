# Checksum offload và cảnh báo checksum giả trong bản chụp

Khi dùng Wireshark hoặc tcpdump để phân tích TCP/UDP, bạn có thể thấy cảnh báo như “TCP checksum incorrect” hoặc “UDP checksum bad” trên packet vừa được máy local gửi đi. Cảnh báo đó không phải lúc nào cũng có nghĩa packet bị hỏng trên đường truyền. Nhiều card mạng hỗ trợ **checksum offload**: hệ điều hành giao việc tính hoặc kiểm tra checksum cho NIC. Nếu công cụ capture lấy packet trước khi NIC hoàn tất checksum, bản chụp có thể chứa giá trị tạm thời và bị analyzer đánh dấu sai.

Muốn kết luận chính xác, cần hiểu checksum nằm ở đâu, TX/RX offload hoạt động thế nào và packet được capture tại điểm nào. Một checksum sai thật vẫn có thể do ứng dụng tạo packet không đúng, driver/NIC lỗi, thiết bị trung gian sửa packet mà không cập nhật checksum hoặc dữ liệu bị thay đổi trên đường truyền. Vì vậy, hãy so sánh capture ở hai đầu và kiểm tra trạng thái offload trước khi quy lỗi cho mạng.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, chương **Hiệu năng**. Nội dung giúp phân biệt cảnh báo giả do vị trí capture với lỗi checksum thực, sử dụng Wireshark, tcpdump và ethtool để chẩn đoán có căn cứ.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích checksum IPv4, TCP và UDP bảo vệ phần dữ liệu nào.
- Phân biệt TX checksum offload với RX checksum offload.
- Giải thích vì sao capture trên máy gửi có thể hiển thị checksum chưa hoàn tất.
- Phân biệt checksum offload với TSO, GSO, GRO và LRO.
- Nhận biết khác biệt giữa checksum bad, checksum unverified và packet bị capture thiếu.
- So sánh capture ở sender, receiver và điểm TAP/SPAN để xác định lỗi.
- Kiểm tra trạng thái offload bằng công cụ hệ điều hành.
- Thực hiện thử nghiệm có kiểm soát mà không nhầm việc tắt kiểm tra trong analyzer với việc sửa packet.

## 1. Checksum dùng để làm gì?

Checksum là giá trị được tính từ một vùng dữ liệu để receiver có thể phát hiện một số dạng lỗi bit. TCP và UDP dùng checksum để kiểm tra header và payload; checksum của chúng còn bao gồm một phần thông tin từ IP header gọi là **pseudo-header**.

Checksum giúp phát hiện lỗi truyền dữ liệu, nhưng không phải cơ chế xác thực mật mã. Một packet có checksum hợp lệ vẫn có thể đến từ nguồn giả mạo hoặc chứa nội dung do kẻ tấn công tạo ra.

### IPv4 header checksum

IPv4 có trường Header Checksum, tính trên riêng IPv4 header. Router giảm TTL khi chuyển tiếp packet nên phải cập nhật checksum IPv4 header tương ứng.

Checksum IPv4 header không bao phủ TCP/UDP payload. Vì vậy, IPv4 header checksum hợp lệ không chứng minh TCP/UDP segment bên trong hợp lệ.

### IPv6 không có header checksum

IPv6 bỏ trường header checksum trong base header. Các giao thức tầng trên như TCP và UDP vẫn có checksum theo quy tắc riêng. Điều này giúp router IPv6 không phải tính lại checksum header ở mỗi hop khi Hop Limit thay đổi.

### TCP checksum

TCP checksum bao phủ:

- TCP header.
- TCP payload.
- Pseudo-header lấy thông tin từ IP layer, gồm địa chỉ nguồn, địa chỉ đích, protocol number và chiều dài TCP segment theo định nghĩa của IP version.

Pseudo-header giúp phát hiện một số trường hợp segment bị chuyển nhầm đến địa chỉ hoặc giao thức khác. TCP checksum luôn được dùng; không có chế độ tắt checksum TCP tương tự UDP checksum bằng 0 trong IPv4.

### UDP checksum

UDP checksum bao phủ UDP header, UDP payload và pseudo-header.

- Với **IPv4**, UDP checksum có thể được bỏ qua. Trường checksum bằng 0 biểu thị sender không cung cấp UDP checksum.
- Với **IPv6**, UDP checksum thông thường là bắt buộc. Có một số ngoại lệ hẹp được tiêu chuẩn hóa cho những loại tunnel cụ thể; không nên coi checksum bằng 0 là hợp lệ cho mọi UDP/IPv6 traffic.

Khi phân tích packet, phải biết IP version trước khi kết luận một UDP checksum bằng 0 là lỗi.

## 2. Checksum được tính như thế nào?

TCP, UDP và IPv4 header checksum dùng phép cộng bù một trên các word 16 bit, sau đó lấy bù một của kết quả. Nếu vùng dữ liệu có số byte lẻ, byte cuối được ghép với một byte zero để tính toán.

Ở mức khái niệm, quy trình là:

1. Chuẩn bị vùng dữ liệu cần kiểm tra.
2. Đặt trường checksum về 0 khi tính checksum mới.
3. Với TCP/UDP, thêm pseudo-header tương ứng.
4. Chia dữ liệu thành các word 16 bit theo network byte order.
5. Cộng theo quy tắc one's-complement, xử lý carry vòng lại.
6. Lấy one's-complement của tổng và ghi vào trường checksum.

Receiver thực hiện phép kiểm tra tương ứng. Các chi tiết cụ thể phụ thuộc giao thức và IP version.

Một điểm quan trọng khi NAT thay đổi địa chỉ IP hoặc port: pseudo-header của TCP/UDP cũng thay đổi theo. Thiết bị NAT phải cập nhật checksum TCP/UDP tương ứng, ngoài các trường checksum IPv4 header nếu có thay đổi IPv4 header.

## 3. Checksum offload là gì?

**Checksum offload** cho phép NIC thực hiện một phần công việc checksum thay CPU. Hệ điều hành chuẩn bị packet và metadata, sau đó NIC tính hoặc xác minh checksum khi gửi/nhận.

### TX checksum offload

Khi TX checksum offload bật, kernel có thể đưa packet cho NIC với trường checksum chưa được điền giá trị cuối cùng. Kernel cung cấp metadata cho biết NIC cần tính checksum ở offset nào và dùng pseudo-header ra sao.

NIC tính checksum sau khi nhận packet từ driver và trước khi truyền packet ra mạng. Vì thế, packet capture ở một điểm nằm trước bước đó có thể thấy trường checksum chưa hoàn chỉnh.

Đây là nguyên nhân phổ biến khiến Wireshark trên máy gửi đánh dấu packet outbound là checksum bad dù packet trên dây có checksum đúng.

### RX checksum offload

Với RX checksum offload, NIC có thể tự kiểm tra checksum của packet nhận vào rồi ghi trạng thái vào descriptor hoặc metadata cho driver/kernel. Dữ liệu checksum trong packet thường vẫn được giữ nguyên; NIC báo kết quả kiểm tra để hệ điều hành xử lý hiệu quả hơn.

RX offload không phải nguyên nhân phổ biến nhất của cảnh báo checksum giả trên packet outbound. Tuy nhiên, vị trí capture, driver, virtual NIC và cách hệ điều hành biểu diễn trạng thái checksum có thể ảnh hưởng thông tin analyzer nhìn thấy. Không nên suy luận chỉ từ tên tính năng offload; hãy kiểm tra capture thực tế ở từng điểm.

## 4. Vì sao capture trên máy gửi có thể báo checksum sai?

Capture trên host thường được lấy từ đường xử lý packet bên trong kernel/driver. Với packet outbound, capture có thể diễn ra trước khi NIC tính checksum.

~~~text
Ứng dụng
   |
   v
TCP/IP stack trong kernel
   |
   +---- Packet capture hook
   |       |
   |       +---- Bản chụp thấy checksum chưa hoàn tất
   |
   v
Driver / NIC
   |
   +---- NIC tính TCP/UDP checksum (TX offload)
   |
   v
Packet hợp lệ được phát ra mạng
~~~

Ví dụ, ứng dụng gửi một TCP segment. Kernel tạo packet nhưng đánh dấu checksum cần được NIC tính. Wireshark capture packet ở host trước khi NIC xử lý có thể đọc trường checksum tạm thời và hiển thị cảnh báo.

Sau khi NIC tính xong, packet trên dây có checksum hợp lệ. Nếu capture thêm ở máy nhận hoặc dùng TAP/SPAN bên ngoài và checksum tại đó hợp lệ, cảnh báo ở capture phía gửi nhiều khả năng là artifact do TX offload.

### Vì sao packet capture vẫn thấy packet trước khi NIC hoàn tất?

Packet capture là bản quan sát tại một điểm trong đường xử lý, không phải ảnh chụp bắt buộc của chính xác frame đã rời cổng vật lý. Tùy hệ điều hành, driver, NIC, virtual switch và capture mechanism, điểm quan sát có thể nằm trước hoặc sau một số thao tác offload.

Do đó, không có quy tắc rằng mọi capture trên host đều hiển thị checksum chưa hoàn tất. Cần xác định điểm capture và đối chiếu với một điểm độc lập.

## 5. Phân biệt checksum offload với TSO, GSO, GRO và LRO

Các tính năng offload thường được bật cùng nhau, nhưng chúng không có cùng chức năng.

| Tính năng | Hướng | Chức năng |
|---|---|---|
| TX checksum offload | Gửi | NIC tính checksum cho packet/segment |
| RX checksum offload | Nhận | NIC kiểm tra checksum và báo trạng thái |
| TSO (TCP Segmentation Offload) | Gửi | NIC chia một buffer TCP lớn thành các segment phù hợp |
| GSO (Generic Segmentation Offload) | Gửi | Kernel giữ packet lớn và phân đoạn ở tầng thích hợp, NIC có thể hỗ trợ một phần |
| GRO (Generic Receive Offload) | Nhận | Kernel gộp packet nhận tương thích thành buffer lớn hơn |
| LRO (Large Receive Offload) | Nhận | NIC/driver gộp nhiều TCP packet thành đơn vị lớn hơn |

### TSO và GSO

Với TSO, host có thể giao một buffer TCP lớn cho NIC. NIC tự chia thành nhiều TCP segment, cập nhật sequence number, length và checksum cho từng segment.

Capture trước NIC có thể thấy một packet lớn hơn MTU thông thường. Đó có thể là super-packet trước segmentation, không phải một Ethernet frame khổng lồ đã xuất hiện trên dây.

GSO là cơ chế segmentation tổng quát hơn ở kernel. Việc phân đoạn có thể diễn ra ở kernel hoặc được đẩy xuống NIC tùy khả năng thiết bị.

### GRO và LRO

GRO/LRO gộp các packet nhận tương thích để giảm số lần xử lý. Capture tại một số điểm trong host có thể thấy đơn vị dữ liệu lớn hơn các frame thực tế đã đi qua mạng.

Điều này có thể làm packet boundary trong capture khác với packet boundary trên dây. Nó không đồng nghĩa ứng dụng nhận sai byte stream.

### Tại sao phải tách các khái niệm?

- Checksum offload liên quan đến tính/kiểm tra checksum.
- TSO/GSO liên quan đến chia packet khi gửi.
- GRO/LRO liên quan đến gộp packet khi nhận.

Nếu capture cho thấy packet lớn bất thường, hãy xem TSO/GSO/GRO/LRO. Nếu analyzer báo checksum chưa hợp lệ trên packet outbound, hãy kiểm tra TX checksum offload và capture point. Một vấn đề có thể xuất hiện đồng thời với nhiều tính năng offload, nhưng không nên coi chúng là một tính năng duy nhất.

## 6. Bad, unverified và incomplete không giống nhau

Analyzer có thể đưa ra nhiều trạng thái checksum khác nhau. Tên hiển thị phụ thuộc phiên bản công cụ và protocol dissector.

| Trạng thái | Ý nghĩa thường gặp | Cách xử lý |
|---|---|---|
| Good/Valid | Checksum tính lại khớp | Packet vượt qua phép kiểm tra tại điểm capture |
| Bad/Incorrect | Checksum trong packet không khớp với dữ liệu capture | Kiểm tra offload, capture point và packet thực tế |
| Unverified/Not checked | Analyzer không kiểm tra hoặc không đủ thông tin | Không kết luận packet đúng hay sai |
| Incomplete/Truncated | Capture không chứa đủ byte để kiểm tra toàn bộ vùng checksum | Capture lại với snaplen đầy đủ |

Một số công cụ có thể ghi nhận checksum offload metadata khác nhau. Không phải mọi công cụ đều hiển thị cùng trạng thái, vì vậy hãy kiểm tra cách công cụ đang cấu hình xác minh checksum.

### Capture bị cắt cụt

Nếu tcpdump dùng snaplen quá nhỏ, bản chụp có thể không chứa toàn bộ packet. Analyzer có thể không thể kiểm tra checksum của toàn bộ payload. Trạng thái này khác với một packet đầy đủ có checksum sai.

Khi điều tra, capture với snaplen đầy đủ, ví dụ dùng `-s 0` trong tcpdump, và kiểm tra packet có bị truncated hay không.

## 7. Khi nào checksum bad là lỗi thật?

Không nên bỏ qua mọi cảnh báo checksum. Cảnh báo có ý nghĩa nếu packet capture độc lập ở phía nhận hoặc trên đường truyền cũng cho thấy checksum sai.

Các nguyên nhân có thể gồm:

- Ứng dụng hoặc raw-socket code tự dựng TCP/UDP/IP header sai.
- Pseudo-header dùng sai địa chỉ, protocol number hoặc chiều dài.
- Độ dài UDP/TCP không khớp dữ liệu thực tế.
- Code tính checksum xử lý sai byte order hoặc byte lẻ cuối.
- NIC, firmware hoặc driver có lỗi.
- NAT/ALG sửa địa chỉ hoặc port nhưng cập nhật checksum sai.
- Một thiết bị trung gian thay đổi packet ngoài dự kiến.
- Packet bị hỏng trên đường truyền hoặc bộ nhớ bị ghi đè trước khi gửi.

### Dấu hiệu gợi ý artifact do TX offload

- Cảnh báo xuất hiện chủ yếu trên packet outbound ở máy gửi.
- Capture ở máy nhận hoặc TAP/SPAN cho thấy checksum hợp lệ.
- Vấn đề biến mất khi tắt TX checksum offload trong một thử nghiệm có kiểm soát.
- Packet vẫn được TCP peer chấp nhận và không có dấu hiệu tương ứng về lỗi truyền thực tế.

### Dấu hiệu cần điều tra lỗi thật

- Capture ngoài host hoặc phía nhận cũng xác nhận checksum sai.
- Packet bị loại bỏ, UDP datagram không đến ứng dụng hoặc TCP retransmission tăng bất thường.
- Chỉ một NIC/driver hoặc một đường đi cụ thể có lỗi.
- Lỗi bắt đầu sau khi thay đổi NAT, firewall, tunnel, firmware hoặc code tạo packet.
- Checksum sai lặp lại ở cùng loại packet và cùng điều kiện.

Một capture ở máy nhận cũng cần được hiểu theo vị trí hook và trạng thái offload của NIC nhận. Nếu cần bằng chứng độc lập nhất, dùng TAP mạng hoặc SPAN trên switch phù hợp và so sánh với capture ở hai endpoint.

## 8. Quy trình chẩn đoán từng bước

### Bước 1: Xác định packet và chiều truyền

Ghi lại:

- TCP hay UDP.
- IPv4 hay IPv6.
- Địa chỉ/cổng nguồn và đích.
- Packet outbound hay inbound tại host capture.
- Checksum field và trạng thái analyzer.
- Packet có đầy đủ payload trong file capture hay không.

Đừng kết luận chỉ từ dòng “bad checksum” trong danh sách packet. Mở packet details để biết trường checksum nào bị đánh dấu.

### Bước 2: Kiểm tra cấu hình checksum validation

Trong Wireshark, kiểm tra phần Preferences của giao thức TCP/UDP/IP và tùy chọn validate checksum nếu phiên bản đang dùng có cung cấp. Nếu tắt validation, trạng thái có thể là unverified; nếu bật, analyzer tính lại checksum từ byte capture.

Tắt validation chỉ thay đổi việc analyzer kiểm tra và hiển thị. Nó không sửa packet, không thay đổi NIC offload và không chứng minh checksum hợp lệ.

### Bước 3: Capture cùng flow ở hai phía

Capture tại sender và receiver trong cùng khoảng thời gian. Nếu có thể, thêm một capture độc lập bằng TAP hoặc SPAN trên switch.

So sánh:

1. Packet outbound ở sender.
2. Packet xuất hiện trên đường truyền.
3. Packet inbound ở receiver.
4. Trạng thái checksum tại mỗi điểm.

Nếu sender capture báo bad nhưng TAP/receiver capture báo good, TX offload là giả thuyết mạnh. Nếu packet vẫn bad ở capture ngoài host, tiếp tục điều tra checksum thật hoặc lỗi thiết bị trung gian.

### Bước 4: Kiểm tra trạng thái offload trên Linux

Dùng ethtool để xem các tính năng của interface:

~~~bash
sudo ethtool -k eth0
~~~

Tìm các mục liên quan như:

- `tx-checksumming`
- `rx-checksumming`
- `tx-checksum-ip-generic`
- `tx-checksum-ipv4`
- `tx-checksum-ipv6`
- `tcp-segmentation-offload`
- `generic-segmentation-offload`
- `generic-receive-offload`
- `large-receive-offload`

Tên và khả năng hỗ trợ phụ thuộc driver/NIC. Một số mục có thể là fixed hoặc không thể thay đổi.

Có thể xem thống kê NIC:

~~~bash
sudo ethtool -S eth0
~~~

Tên counter phụ thuộc thiết bị. Tìm các bộ đếm lỗi, drop, checksum hoặc queue nếu driver cung cấp.

### Bước 5: Thử nghiệm TX offload có kiểm soát

Trong môi trường lab hoặc cửa sổ bảo trì được phép, có thể tắt tạm TX checksum offload để so sánh capture:

~~~bash
sudo ethtool -K eth0 tx off
~~~

Sau khi thử, khôi phục đúng trạng thái ban đầu. Nếu trạng thái ban đầu là bật:

~~~bash
sudo ethtool -K eth0 tx on
~~~

Trước khi thay đổi, lưu output của `ethtool -k eth0`. Không giả định mọi tính năng đều bật sẵn hoặc có thể bật lại bằng cùng một lệnh. Một số driver có tên tính năng riêng hoặc ràng buộc giữa các offload.

Nếu cảnh báo biến mất khi TX offload tắt và packet capture độc lập trước đó đã cho thấy packet trên dây hợp lệ, đó là bằng chứng hỗ trợ giả thuyết false warning. Việc tắt offload không phải giải pháp mặc định cho production vì có thể tăng CPU và giảm throughput.

### Bước 6: Kiểm tra capture bằng tcpdump

Capture đầy đủ TCP/UDP:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w transport-checksum.pcap 'tcp or udp'
~~~

Đọc file mà không yêu cầu tcpdump xác minh checksum:

~~~bash
tcpdump -K -nn -r transport-checksum.pcap
~~~

Tùy chọn `-K` yêu cầu tcpdump bỏ qua việc xác minh checksum khi đọc/hiển thị. Nó chỉ thay đổi kiểm tra của tcpdump, không thay đổi packet đã capture và không sửa checksum. Dùng nó để tránh kết luận sai từ capture trước NIC, nhưng vẫn phải xác minh bằng capture độc lập.

### Bước 7: Kiểm tra Windows và virtual NIC

Trên Windows, có thể liệt kê thuộc tính adapter có liên quan:

~~~powershell
Get-NetAdapterAdvancedProperty -Name "Ethernet" |
  Where-Object { $_.DisplayName -match "Checksum|Offload" }
~~~

Tên thuộc tính và giá trị có thể khác theo nhà sản xuất NIC, driver và phiên bản Windows. Kiểm tra tài liệu adapter hoặc tab Advanced trong thuộc tính card mạng trước khi thay đổi. Không giả định một lệnh PowerShell chung có thể tắt mọi loại checksum offload trên mọi adapter.

Trong máy ảo, offload có thể xuất hiện ở guest virtual NIC, virtual switch, hypervisor hoặc NIC vật lý của host. Capture trong guest có thể khác capture tại host hoặc trên switch. Hãy ghi rõ capture được lấy ở lớp nào.

### Bước 8: Nếu checksum vẫn sai trên đường truyền

Kiểm tra theo thứ tự:

1. Xác minh checksum field bằng analyzer độc lập trên packet capture đầy đủ.
2. Kiểm tra pseudo-header, IP address, protocol và length nếu ứng dụng tự tạo packet.
3. Kiểm tra NAT/ALG có sửa IP/port và cập nhật checksum tương ứng không.
4. So sánh packet trước và sau firewall, load balancer hoặc tunnel.
5. Kiểm tra driver, firmware, NIC counters và lỗi interface.
6. Kiểm tra code raw socket, memory corruption và buffer length.
7. Tái hiện với một ứng dụng tối giản hoặc một NIC/driver khác trong lab.

Không tắt checksum validation trên receiver để che lỗi thật. TCP/UDP stack cần phát hiện packet không hợp lệ theo quy tắc giao thức.

## 9. Ví dụ đọc tình huống

### Tình huống A: Wireshark trên sender báo TCP checksum bad

Capture trên máy client cho thấy mọi TCP segment outbound có checksum bad. Server vẫn nhận dữ liệu bình thường.

Cách kiểm tra:

- Capture cùng flow tại server hoặc TAP.
- Xác nhận packet ở điểm độc lập có checksum hợp lệ.
- Kiểm tra TX checksum offload trên NIC client.
- Nếu các điểm độc lập xác nhận checksum tốt, ghi nhận cảnh báo phía sender là artifact do capture trước NIC.

### Tình huống B: sender và receiver đều báo checksum bad

Capture ở hai endpoint đều cho thấy checksum không khớp. Server có retransmission hoặc packet không được ứng dụng nhận.

Cách kiểm tra:

- Xác minh file capture không bị truncated.
- Dùng TAP/SPAN để xác nhận byte trên dây.
- Kiểm tra code tạo packet, NAT/ALG và thiết bị trung gian.
- Xem NIC/driver counters và thử đường đi khác.

Đây là trường hợp cần điều tra lỗi thực, không nên bỏ qua cảnh báo.

### Tình huống C: chỉ UDP/IPv4 checksum bằng 0

Nếu packet là UDP/IPv4 và checksum field bằng 0, đó có thể là lựa chọn hợp lệ của sender vì UDP checksum có thể được bỏ qua trong IPv4. Với UDP/IPv6 thông thường, checksum bằng 0 không được phép trừ những ngoại lệ hẹp được tiêu chuẩn hóa.

Hãy kiểm tra IP version và loại tunnel trước khi kết luận.

### Tình huống D: packet capture có TCP packet lớn bất thường

Capture trên host hiển thị một TCP packet có payload lớn hơn MTU interface. Có thể host capture đang nhìn thấy super-packet trước khi TSO/GSO phân đoạn. Capture ngoài host có thể cho thấy nhiều segment nhỏ hơn.

Đây là vấn đề packet segmentation offload, không nhất thiết là checksum error. Kiểm tra TSO/GSO và vị trí capture.

## 10. Những lỗi diễn giải thường gặp

- **“Wireshark báo checksum bad thì packet chắc chắn bị hỏng trên dây.”** Sai. Capture outbound có thể diễn ra trước khi NIC hoàn tất TX checksum offload.
- **“Tắt checksum validation trong Wireshark sửa checksum.”** Sai. Nó chỉ ngừng kiểm tra hoặc hiển thị cảnh báo.
- **“Checksum offload và TSO là một tính năng.”** Sai. Một tính năng tính/kiểm tra checksum, tính năng kia phân đoạn dữ liệu TCP.
- **“RX checksum offload luôn làm thay đổi checksum field.”** Sai. Thông thường NIC báo trạng thái kiểm tra qua metadata; packet bytes không nhất thiết bị sửa.
- **“IPv6 có IPv6 header checksum.”** Sai. IPv6 base header không có trường checksum.
- **“UDP checksum bằng 0 luôn sai.”** Sai. UDP/IPv4 có thể dùng giá trị 0 để biểu thị không tính checksum; UDP/IPv6 thông thường yêu cầu checksum.
- **“Checksum hợp lệ nghĩa packet an toàn.”** Sai. Checksum không phải xác thực hoặc mã hóa.
- **“tcpdump -K làm packet hợp lệ.”** Sai. Tùy chọn này chỉ bỏ qua bước xác minh checksum trong tcpdump.
- **“Packet lớn hơn MTU trong capture chắc chắn đã đi trên dây.”** Sai. TSO/GSO có thể khiến capture trên host thấy super-packet trước segmentation.
- **“Một cảnh báo checksum có thể bỏ qua mà không kiểm tra.”** Sai. Cần đối chiếu capture độc lập và trạng thái offload trước khi kết luận.

## 11. Tự kiểm tra

**Câu 1:** Vì sao packet outbound có thể bị Wireshark trên sender đánh dấu TCP checksum bad dù server nhận dữ liệu bình thường?

**Trả lời:** Capture có thể lấy packet trước NIC. Kernel đánh dấu checksum cần được tính bằng TX offload, NIC mới tính giá trị cuối trước khi phát ra mạng.

**Câu 2:** Capture ở TAP/SPAN và receiver đều cho checksum hợp lệ, còn sender capture báo bad. Giả thuyết nào phù hợp nhất?

**Trả lời:** Cảnh báo giả do capture trước bước TX checksum offload là giả thuyết mạnh. Vẫn cần ghi nhận driver và vị trí capture để xác nhận.

**Câu 3:** TX checksum offload khác RX checksum offload thế nào?

**Trả lời:** TX offload để NIC tính checksum trước khi gửi; RX offload để NIC kiểm tra checksum khi nhận và báo trạng thái cho driver/kernel.

**Câu 4:** TSO/GSO có phải checksum offload không?

**Trả lời:** Không. TSO/GSO chia buffer TCP lớn thành segment; checksum offload tính hoặc kiểm tra checksum. Hai tính năng có thể cùng hoạt động.

**Câu 5:** UDP/IPv4 checksum bằng 0 có luôn là lỗi không?

**Trả lời:** Không. IPv4 cho phép bỏ qua UDP checksum bằng cách đặt trường này bằng 0. UDP/IPv6 thông thường yêu cầu checksum, trừ các ngoại lệ được tiêu chuẩn hóa.

**Câu 6:** Vì sao tắt TX checksum offload không nên là giải pháp mặc định?

**Trả lời:** Nó có thể tăng tải CPU và giảm hiệu năng. Trước hết cần xác nhận cảnh báo chỉ là artifact; nếu packet trên dây thực sự sai, phải tìm và sửa nguyên nhân.

## Ghi nhớ

Checksum TCP/UDP bảo vệ header và payload cùng pseudo-header; IPv4 còn có checksum riêng cho header, còn IPv6 không có base-header checksum. TX checksum offload cho NIC tính checksum sau điểm capture trong một số đường xử lý, nên Wireshark trên sender có thể báo lỗi giả. RX offload thường báo trạng thái kiểm tra cho kernel. TSO/GSO và GRO/LRO ảnh hưởng segmentation/coalescing, không đồng nghĩa checksum offload. Hãy xác định điểm capture, kiểm tra snaplen và checksum validation, so sánh sender với receiver hoặc TAP/SPAN, rồi mới quyết định đó là artifact hay lỗi thật. Chỉ thử tắt offload trong môi trường kiểm soát, lưu cấu hình ban đầu và khôi phục sau đo; không dùng việc tắt cảnh báo để che lỗi packet trên dây.

