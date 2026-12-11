# Timestamp, đo RTT và PAWS

TCP Timestamp là một tùy chọn mở rộng giúp hai đầu kết nối ghi dấu thời gian vào segment. Nó có hai ứng dụng quan trọng: đo thời gian khứ hồi (RTT) chính xác hơn và bảo vệ TCP trước các segment cũ xuất hiện muộn sau khi không gian số thứ tự đã quay vòng. Cơ chế thứ hai được gọi là **PAWS** (*Protection Against Wrapped Sequences*).

Timestamp không thay thế sequence number, ACK, checksum hay congestion control. Nó bổ sung thông tin thời gian để TCP đo RTT và nhận diện dữ liệu có thể đã lỗi thời. Để đọc đúng một bản capture, cần hiểu cấu trúc tùy chọn Timestamp, cách trao đổi hai trường TSval/TSecr, điều kiện thương lượng trong handshake và giới hạn của PAWS.

## 1. TCP Timestamp giải quyết vấn đề gì?

TCP đánh số byte bằng trường Sequence Number 32 bit. Khi truyền dữ liệu liên tục ở tốc độ cao, không gian số thứ tự có thể quay vòng khá nhanh. Ví dụ, truyền 4 GiB dữ liệu ở tốc độ 1 Gbit/s chỉ mất khoảng vài chục giây. Một segment cũ bị giữ lại trong mạng hoặc hàng đợi có thể xuất hiện muộn, khi một phần sequence space đã được sử dụng lại.

Timestamp cung cấp một dấu thời gian tăng dần để bên nhận phân biệt segment mới với segment cũ. Ngoài ra, việc echo lại timestamp trong ACK giúp bên gửi đo RTT mà không cần dựa hoàn toàn vào việc ghép ACK với một lần truyền cụ thể bằng sequence number.

Hai chức năng chính:

- **RTTM (Round-Trip Time Measurement):** dùng timestamp được echo để lấy mẫu RTT của dữ liệu đã đi qua mạng.
- **PAWS:** dùng thứ tự timestamp để phát hiện và loại bỏ segment quá cũ có thể gây nhầm lẫn khi sequence number quay vòng.

## 2. Cấu trúc TCP Timestamp option

Timestamp là một TCP option có cấu trúc 10 byte:

| Thành phần | Kích thước | Ý nghĩa |
|---|---:|---|
| Kind | 1 byte | Loại tùy chọn; Timestamp dùng giá trị 8 |
| Length | 1 byte | Độ dài option, bằng 10 byte |
| TSval | 4 byte | Giá trị timestamp do bên gửi tạo |
| TSecr | 4 byte | Giá trị timestamp echo từ segment đã nhận gần nhất |

Sơ đồ cấu trúc:

~~~text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +---------------+---------------+-------------------------------+
 |   Kind = 8    |  Length = 10  |             TSval             |
 +---------------+---------------+-------------------------------+
 |                              TSecr                            |
 +---------------------------------------------------------------+
~~~

- **TSval** do đầu gửi đặt theo đồng hồ timestamp của chính nó.
- **TSecr** thường echo TSval gần nhất mà đầu gửi đã nhận từ peer.
- Cả hai trường dài 32 bit và được truyền theo thứ tự byte mạng.

Timestamp clock thường là bộ đếm tăng theo thời gian chạy của hệ thống. Đơn vị và độ phân giải phụ thuộc triển khai; nhiều hệ thống dùng tick cỡ mili giây hoặc một khoảng thời gian khác. TSval không phải thời gian lịch, không nhất thiết là Unix timestamp và không yêu cầu đồng hồ hai máy được đồng bộ.

### Padding và độ dài TCP header

Timestamp option dài 10 byte. TCP header phải được căn chỉnh theo đơn vị 32 bit, nên stack có thể thêm các byte NOP hoặc padding. Một cách bố trí thường gặp là hai byte NOP rồi đến Timestamp option, tổng cộng 12 byte.

TCP header cơ sở dài 20 byte. Nếu thêm 12 byte options và padding, header có thể dài 32 byte. Phần dữ liệu TCP phải giảm tương ứng để IP packet vẫn nằm trong MTU.

## 3. Thương lượng Timestamp trong three-way handshake

Hai đầu TCP thương lượng Timestamp bằng cách đưa option này vào các segment SYN trong quá trình bắt tay. Nếu cả hai đầu cùng hỗ trợ và gửi Timestamp option trong SYN, tùy chọn được thương lượng cho kết nối.

Ví dụ:

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN, TSval = 1000, TSecr = 0
    S-->>C: SYN-ACK, TSval = 7000, TSecr = 1000
    C->>S: ACK, TSval = 1010, TSecr = 7000
    Note over C,S: Timestamp được dùng trong kết nối
~~~

Trong ví dụ:

1. Máy khách gửi SYN với TSval của nó. TSecr trong SYN được đặt bằng 0.
2. Máy chủ gửi SYN-ACK với TSval của máy chủ và TSecr echo TSval từ SYN của máy khách.
3. Máy khách gửi ACK cuối với TSval mới và TSecr echo TSval từ SYN-ACK.

Sau khi Timestamp được thương lượng, TCP stack gửi option này trong các segment không phải RST trong suốt kết nối theo quy tắc của TCP. Nếu một đầu không quảng bá Timestamp trong SYN, hai bên không dùng option này cho kết nối đó.

Timestamp option có thể bị thiết bị trung gian loại bỏ hoặc sửa đổi. Điều này có thể làm mất khả năng RTTM/PAWS hoặc gây vấn đề tương thích với TCP stack kỳ vọng option đã thương lượng. Khi chẩn đoán, hãy so sánh packet ở hai phía nếu nghi ngờ middlebox can thiệp.

## 4. TSval và TSecr thay đổi như thế nào?

Mỗi lần gửi segment, đầu gửi điền TSval từ timestamp clock của nó. Khi đầu kia nhận segment có Timestamp option, nó ghi nhận TSval và thường echo giá trị đó trong TSecr của segment gửi ngược lại.

Ví dụ:

| Hướng | TSval | TSecr | Giải thích |
|---|---:|---:|---|
| Máy khách → máy chủ | 1000 | 0 | SYN đầu tiên của máy khách |
| Máy chủ → máy khách | 7000 | 1000 | Máy chủ echo timestamp của SYN |
| Máy khách → máy chủ | 1010 | 7000 | Máy khách echo timestamp của SYN-ACK |
| Máy khách → máy chủ | 1050 | 7000 | Segment tiếp theo của máy khách; echo giá trị máy chủ gần nhất đã nhận |
| Máy chủ → máy khách | 7040 | 1050 | Máy chủ echo TSval mới nhất từ máy khách |

Giá trị chỉ mang tính minh họa. Hai timestamp clock độc lập nên TSval của máy khách và máy chủ không cần cùng thang đo hoặc cùng mốc bắt đầu.

TSecr không phải timestamp do bên nhận tự tạo. Nó là bản echo của TSval mà bên nhận đã thấy từ peer. Nhờ vậy, bên gửi có thể đối chiếu TSecr trong ACK với timestamp mà nó đã gắn vào segment trước đó.

## 5. RTTM: đo thời gian khứ hồi bằng Timestamp

RTT là khoảng thời gian từ lúc bên gửi phát dữ liệu đến lúc nhận được phản hồi xác nhận tương ứng. RTT ảnh hưởng đến ước lượng thời gian truyền lại (RTO), đánh giá độ trễ và một số quyết định điều khiển tắc nghẽn.

Khi dùng Timestamp:

1. Bên gửi đặt TSval vào segment.
2. Bên nhận echo giá trị đó trong TSecr của segment gửi ngược lại.
3. Khi nhận được segment echo, bên gửi lấy timestamp clock hiện tại của mình.
4. Bên gửi tính hiệu giữa thời điểm hiện tại và giá trị TSecr đã được echo.

Công thức khái quát:

\[
RTT_{sample} \approx TS_{now} - TSecr
\]

Phép trừ được thực hiện theo đơn vị của timestamp clock phía gửi và có xử lý wraparound phù hợp. Ví dụ, nếu bên gửi đặt TSval bằng 1000, rồi nhận ACK có TSecr bằng 1000 khi timestamp clock hiện tại là 1045, RTT sample xấp xỉ 45 tick của clock đó.

### Timestamp giúp xử lý sự mơ hồ khi retransmission

Nếu một segment bị truyền lại, ACK đến sau đó có thể khó xác định là xác nhận bản truyền đầu hay bản truyền lại. Đây là lý do thuật toán Karn truyền thống tránh lấy RTT sample từ ACK có liên quan đến retransmission khi không thể phân biệt bản nào đã được nhận.

Timestamp có thể giúp phân biệt: mỗi lần truyền có thể mang TSval khác nhau. Nếu ACK echo TSval của bản truyền đầu, bên gửi biết bản đầu đã đến; nếu echo TSval của bản truyền lại, bên gửi biết bản truyền lại đã đến. Điều này có thể cho phép lấy RTT sample rõ ràng hơn trong trường hợp mà chỉ sequence number không đủ để phân biệt.

Không phải mọi ACK đều tạo ra một mẫu RTT độc lập hoặc chính xác như nhau. Delayed ACK, ACK gộp, ACK cho nhiều segment và độ phân giải timestamp clock đều ảnh hưởng đến cách diễn giải. TCP stack còn làm mượt các mẫu RTT và kết hợp biến thiên RTT để tính RTO; không dùng một mẫu đơn lẻ làm timeout cố định.

## 6. Từ RTT sample đến RTO

Timestamp hỗ trợ đo RTT, còn RTO là bộ định thời mà TCP dùng để quyết định khi nào truyền lại dữ liệu chưa được xác nhận. Hai khái niệm liên quan nhưng không đồng nhất:

- **RTT sample:** một phép đo thời gian khứ hồi quan sát được.
- **SRTT:** ước lượng RTT đã được làm mượt.
- **RTTVAR:** ước lượng độ biến thiên của RTT.
- **RTO:** thời gian chờ trước khi timeout retransmission kích hoạt, được tính từ các ước lượng và quy tắc của TCP.

Khi RTT tăng hoặc biến thiên lớn, RTO cần phản ánh sự không chắc chắn đó. Khi RTT ổn định, RTO có thể được điều chỉnh phù hợp hơn. Timestamp cung cấp thêm thông tin để lấy RTT sample, nhưng không tự quyết định RTO và cũng không thay thế thuật toán retransmission.

### Ví dụ đo RTT

Giả sử bên gửi có timestamp clock với tick mili giây:

~~~text
Thời điểm gửi:
  TSval = 250000

ACK phản hồi:
  TSecr = 250000

Timestamp clock hiện tại khi nhận ACK:
  TS_now = 250038

RTT sample:
  250038 - 250000 = 38 ms
~~~

Đây là ví dụ giả định clock có tick 1 ms. Một triển khai khác có thể dùng đơn vị hoặc độ phân giải khác, nên không thể mặc định mọi giá trị TSval đều biểu diễn mili giây.

## 7. PAWS: Protection Against Wrapped Sequences

Sequence Number TCP có 32 bit và đếm byte. Sau khi truyền đủ 2^32 vị trí, sequence number quay vòng về 0. Trên đường truyền tốc độ cao, việc quay vòng có thể diễn ra nhanh hơn nhiều so với thời gian tối đa một segment cũ có thể còn tồn tại trong mạng.

Nếu một segment cũ bị trì hoãn rồi xuất hiện sau khi sequence space đã quay vòng, sequence number đơn lẻ có thể khiến nó trông giống dữ liệu thuộc một vòng mới. TCP dùng Timestamp để bổ sung thông tin về độ mới của segment.

**PAWS** là cơ chế kiểm tra timestamp ở phía nhận:

- TCP lưu một giá trị timestamp gần nhất được chấp nhận, thường gọi là TS.Recent.
- Khi nhận segment có Timestamp option, stack so sánh TSval với TS.Recent bằng phép so sánh số thứ tự 32 bit.
- Nếu TSval quá cũ so với timestamp gần nhất theo quy tắc PAWS, segment có thể bị loại bỏ như một segment cũ.
- Timestamp gần nhất được cập nhật theo quy tắc của TCP khi segment phù hợp được chấp nhận.

PAWS bổ sung kiểm tra độ mới cho sequence number. Nó đặc biệt hữu ích trên kết nối tốc độ cao, nơi sequence space có thể quay vòng trong thời gian ngắn.

### Sơ đồ trực giác

~~~mermaid
flowchart TD
    A[Segment đến có TSval] --> B[So sánh với TS.Recent]
    B --> C{Timestamp còn mới?}
    C -->|Có| D[Tiếp tục kiểm tra sequence và cửa sổ]
    D --> E[Chấp nhận nếu các kiểm tra khác hợp lệ]
    C -->|Quá cũ| F[Loại bỏ segment cũ]
~~~

## 8. Vì sao sequence number quay vòng nhanh?

Không gian sequence number có 2^32 vị trí byte, tương đương khoảng 4,29 tỷ byte. Thời gian quay vòng phụ thuộc tốc độ truyền:

| Tốc độ truyền giả định | Thời gian truyền khoảng 2^32 byte |
|---:|---:|
| 100 Mbit/s | Khoảng 5,7 phút |
| 1 Gbit/s | Khoảng 34,4 giây |
| 10 Gbit/s | Khoảng 3,4 giây |
| 40 Gbit/s | Khoảng 0,86 giây |

Các con số dùng đơn vị thập phân và giả định luồng có thể truyền liên tục ở tốc độ nêu trên. Chúng minh họa vì sao sequence number có thể quay vòng nhanh trên liên kết tốc độ cao.

TCP dùng phép so sánh sequence number theo modulo và giới hạn cửa sổ để phân biệt số thứ tự cũ/mới. PAWS thêm timestamp để nhận diện segment đã tồn tại từ lâu, tránh việc segment cũ bị chấp nhận nhầm khi sequence space quay vòng.

## 9. Timestamp wraparound và giới hạn PAWS

TSval cũng là trường 32 bit nên chính nó có thể quay vòng. TCP phải so sánh timestamp bằng số học serial 32 bit, không dùng phép so sánh số nguyên thông thường trong mọi trường hợp.

Timestamp clock có độ phân giải càng cao thì càng quay vòng nhanh. Ví dụ, clock tick 1 ms có chu kỳ đầy đủ khoảng 49,7 ngày; ranh giới nửa không gian số để so sánh serial là khoảng 24,8 ngày. Các TCP stack cần xử lý việc timestamp cũ, wraparound và kết nối nhàn rỗi theo quy tắc PAWS.

Một số điểm cần lưu ý:

- Timestamp clock nên tiến theo thời gian và không tùy tiện lùi lại trong cùng ngữ cảnh kết nối.
- TSval không phải thời gian lịch và không cần đồng bộ giữa hai máy.
- TCP stack dùng phép so sánh serial và cơ chế aging để tránh coi timestamp hợp lệ sau một thời gian dài là cũ chỉ vì wraparound.
- Khi kết nối nhàn rỗi rất lâu, trạng thái timestamp gần nhất cần được xử lý theo quy tắc timeout/aging của TCP.
- PAWS giảm nguy cơ nhận nhầm segment cũ nhưng không phải cơ chế xác thực mật mã hoặc chống replay ở tầng ứng dụng.

## 10. Timestamp có bảo vệ kết nối khỏi mọi packet cũ không?

Không. PAWS có mục tiêu cụ thể là bảo vệ TCP sequence space khỏi các segment cũ trong những điều kiện phù hợp. Nó không cung cấp xác thực nguồn gửi và không chứng minh dữ liệu chưa bị sửa đổi.

Một kẻ tấn công có khả năng tạo packet giả có thể cố tạo timestamp phù hợp. TCP checksum cũng không phải mã xác thực mật mã. Các yêu cầu bảo vệ chống giả mạo, sửa đổi hoặc replay ở mức ứng dụng cần cơ chế bảo mật như TLS và xác thực phù hợp.

PAWS cũng phụ thuộc Timestamp option đã được thương lượng và được duy trì trên đường truyền. Nếu Timestamp không được thương lượng, TCP không thể dựa vào PAWS cho kết nối đó. Nếu middlebox xử lý option không nhất quán, việc đo RTT hoặc kiểm tra timestamp có thể bị ảnh hưởng.

## 11. Quan sát Timestamp và RTT trong Wireshark

Chọn một TCP packet trong Wireshark, mở **Transmission Control Protocol → Options → Timestamps**. Các trường cần đọc:

- **Timestamp value (TSval):** timestamp do bên gửi tạo.
- **Timestamp echo reply (TSecr):** timestamp mà bên gửi echo từ segment nhận được trước đó.
- **TCP options length:** độ dài options và padding trong header.
- **Sequence Number/Acknowledgment Number:** vị trí byte và tiến độ xác nhận tương ứng.
- **ACK RTT:** nếu Wireshark có thể tính được, đây là mẫu RTT suy ra từ quan hệ packet/ACK.

Các display filter thường hữu ích:

~~~text
# Các packet TCP có Timestamp option
tcp.options.timestamp

# Giá trị timestamp được gửi
tcp.options.timestamp.tsval

# Giá trị timestamp được echo
tcp.options.timestamp.tsecr

# ACK có RTT được Wireshark phân tích
tcp.analysis.ack_rtt

# Segment có retransmission
tcp.analysis.retransmission
~~~

Tên trường có thể thay đổi theo phiên bản Wireshark. Có thể dùng bộ chọn trường trong giao diện để xác nhận display filter đang được hỗ trợ.

### Đọc một ví dụ

Giả sử một packet từ máy khách có TSval 50000. Packet phản hồi từ máy chủ có TSecr 50000. Nếu timestamp clock phía máy khách hiện là 50032 khi nhận phản hồi, RTT sample theo clock đó xấp xỉ 32 tick.

Khi xem capture, cần xác định đúng chiều của kết nối. TSval của máy khách và máy chủ dùng clock riêng; không lấy TSval của máy khách trừ TSval của máy chủ để suy ra RTT. TSecr là giá trị echo, nên phép tính RTT được thực hiện bằng clock của đầu đã tạo TSval đó.

## 12. Quan sát bằng tcpdump

Trên Linux, có thể thu TCP traffic rồi xem thông tin options:

~~~bash
# Thu lưu lượng TCP trên giao diện cần kiểm tra
sudo tcpdump -ni eth0 -s 0 -w tcp-timestamps.pcap 'tcp'

# Đọc packet với thông tin TCP chi tiết
tcpdump -nn -tttt -vv -r tcp-timestamps.pcap
~~~

Thay eth0 bằng giao diện phù hợp. Tùy phiên bản tcpdump/libpcap, đầu ra chi tiết có thể hiển thị timestamp option dưới dạng TS val và echo. Mở file pcap bằng Wireshark nếu cần xem từng trường và so sánh hai chiều.

Khi capture ở máy gửi, lưu ý segmentation offload và vị trí bắt gói có thể làm packet quan sát được khác với segment thực tế trên dây. Để phân tích RTT và PAWS, bản capture ở cả hai đầu hoặc tại điểm trung gian thường giúp đối chiếu tốt hơn.

## 13. Phân biệt Timestamp với các trường và cơ chế khác

| Thành phần | Mục đích | Có phải đồng hồ thời gian thực? |
|---|---|---|
| Sequence Number | Đánh số byte trong luồng TCP | Không |
| Acknowledgment Number | Xác nhận vị trí byte tiếp theo đang chờ | Không |
| TSval | Giá trị timestamp do bên gửi tạo | Là bộ đếm thời gian tương đối theo triển khai, không phải giờ lịch |
| TSecr | Echo TSval từ peer | Không; nó lặp lại giá trị timestamp đã nhận |
| RTT sample | Ước lượng thời gian khứ hồi | Có, theo đơn vị clock dùng để tính |
| RTO | Thời gian chờ trước khi retransmission timeout | Là bộ định thời TCP, được tính từ các ước lượng RTT |
| PAWS | Loại bỏ segment có timestamp quá cũ | Không đo thời gian; dùng thứ tự timestamp để kiểm tra độ mới |

Không nhầm TSval với RTT. TSval là giá trị được đóng dấu trên segment; RTT sample được tính khi giá trị đó được echo trở lại. TSecr cũng không phải số ACK hoặc sequence number.

## 14. Những trường hợp có thể làm phép đo RTT sai lệch

Timestamp giúp lấy mẫu RTT thuận tiện hơn, nhưng phép đo vẫn có giới hạn:

- **Độ phân giải clock:** nếu clock chỉ tăng mỗi vài mili giây, RTT ngắn hơn độ phân giải có thể không được đo chính xác.
- **Delayed ACK:** đầu nhận có thể chờ trước khi gửi ACK; mẫu RTT có thể bao gồm thời gian trì hoãn này.
- **ACK aggregation:** một ACK có thể xác nhận nhiều segment, nên không phải lúc nào cũng xác định được RTT riêng của từng segment.
- **Middlebox sửa hoặc loại bỏ option:** TSecr có thể không còn phản ánh đúng TSval đã gửi.
- **Capture không đủ hai chiều:** chỉ thấy một chiều có thể không đủ để ghép timestamp với phản hồi.
- **Clock wraparound:** phép tính phải dùng serial arithmetic và xử lý wrap đúng cách.
- **Đường truyền bất đối xứng:** RTT là tổng thời gian hai chiều; không thể từ một mẫu RTT tách riêng độ trễ chiều đi và chiều về.

Vì vậy, RTTM là nguồn đo hữu ích cho TCP stack, nhưng không phải phép đo one-way delay và không cho biết chính xác độ trễ của từng router trên đường đi.

## 15. Tình huống chẩn đoán

Một kết nối TCP có RTT tăng đột ngột. Wireshark hiển thị Timestamp option trong các segment theo cả hai chiều. Người vận hành muốn xác định RTT sample và xem có retransmission hay không.

Quy trình:

1. Lọc một TCP stream và xác định packet gửi từ phía cần đo.
2. Ghi lại TSval của segment đó.
3. Tìm ACK hoặc segment ngược chiều có TSecr echo đúng TSval.
4. Đọc timestamp clock hiện tại ở phía đã tạo TSval nếu có thể suy ra từ chuỗi timestamp liên tiếp.
5. So sánh RTT sample qua nhiều ACK thay vì kết luận từ một packet.
6. Kiểm tra retransmission, duplicate ACK, delayed ACK và thay đổi đường đi.
7. Nếu nghi ngờ PAWS loại bỏ segment cũ, đối chiếu TSval, TS.Recent theo trạng thái TCP có thể quan sát và sequence number.

Không nên so sánh TSval giữa hai máy như hai thời điểm đồng bộ. Cũng không thể kết luận PAWS đã loại bỏ packet chỉ từ một segment có timestamp nhỏ trong một capture; cần biết trạng thái timestamp gần nhất ở đầu nhận và chuỗi packet trước đó.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| TSval là thời gian Unix | TSval là bộ đếm timestamp của TCP, đơn vị và mốc bắt đầu phụ thuộc triển khai. |
| Hai đầu phải đồng bộ đồng hồ | Không; mỗi đầu dùng clock riêng, TSecr chỉ echo giá trị của peer. |
| TSecr là ACK number | TSecr là timestamp echo, còn ACK number xác nhận sequence space. |
| Timestamp option luôn có mặt | Hai đầu cần thương lượng Timestamp trong SYN; nếu không, kết nối không dùng option này. |
| RTT bằng hiệu TSval của hai máy | RTT sample dùng clock của đầu tạo TSval và giá trị TSecr echo lại. |
| PAWS thay thế sequence number | PAWS bổ sung kiểm tra timestamp; TCP vẫn cần sequence number và receive window. |
| PAWS là cơ chế chống tấn công replay mật mã | PAWS giúp loại segment TCP cũ; nó không xác thực nguồn gửi hoặc bảo vệ dữ liệu như TLS. |
| TCP Timestamp clock là mili giây ở mọi hệ điều hành | Độ phân giải và đơn vị phụ thuộc triển khai. |
| Mỗi ACK tạo một RTT sample chính xác cho một segment | ACK có thể bị trì hoãn hoặc gộp; cần diễn giải theo chuỗi packet. |

## 17. Tự kiểm tra

1. **Máy khách gửi TSval = 1000 trong SYN.** Máy chủ có thể echo giá trị đó trong TSecr của SYN-ACK.
2. **Máy khách nhận ACK có TSecr = 1000 khi clock hiện tại là 1040.** RTT sample theo clock máy khách xấp xỉ 40 tick.
3. **Hai máy có TSval lần lượt là 5000 và 9000.** Không thể lấy hiệu 4000 để suy ra one-way delay vì hai clock không đồng bộ.
4. **Kết nối không thương lượng Timestamp trong SYN.** TCP không thể dùng RTTM/PAWS dựa trên Timestamp option cho kết nối đó.
5. **Sequence number quay vòng và một segment rất cũ xuất hiện muộn.** PAWS có thể dùng TSval so với TS.Recent để loại segment cũ.
6. **Một segment có TSval nhỏ hơn giá trị timestamp gần nhất.** Cần xét phép so sánh serial 32 bit, trạng thái kết nối và quy tắc aging trước khi kết luận segment bị loại.
7. **Wireshark hiển thị RTT tăng cùng lúc có retransmission.** Cần xem TSecr, ACK, delayed ACK và capture hai chiều để phân biệt RTT thực tăng với ảnh hưởng của mất gói hoặc quan sát thiếu packet.

TCP Timestamp bổ sung thông tin thời gian cho một giao thức vốn đánh số theo byte. TSval và TSecr hỗ trợ đo RTT; PAWS dùng tính mới của timestamp để bảo vệ sequence space khi số thứ tự quay vòng. Khi phân tích, hãy đọc Timestamp option theo đúng chiều, dùng TSecr để ghép với clock của bên tạo TSval và kết hợp với sequence number, ACK cùng trạng thái kết nối.
