# Tắc nghẽn mạng, hàng đợi và dấu hiệu mất gói

Tắc nghẽn mạng (*network congestion*) xảy ra khi lượng dữ liệu các thiết bị muốn truyền qua một tài nguyên mạng vượt quá khả năng phục vụ của tài nguyên đó trong một khoảng thời gian. Router, switch, modem hoặc giao diện mạng phải xếp packet vào hàng đợi để chờ truyền. Khi hàng đợi dài, độ trễ tăng; khi bộ đệm đầy, packet mới có thể bị loại bỏ. Đây là một nguyên nhân quan trọng gây retransmission, thông lượng giảm và trải nghiệm ứng dụng không ổn định.

TCP dùng congestion control để điều chỉnh tốc độ gửi theo tín hiệu từ mạng. UDP không tự có cơ chế congestion control tương đương ở tầng giao vận; ứng dụng dùng UDP vẫn cần cân nhắc tải mạng và có thể phải tự điều chỉnh tốc độ. Để hiểu các cơ chế này, trước hết cần nhận biết cách hàng đợi hình thành, vì sao packet bị trễ hoặc mất, và làm thế nào phân biệt tắc nghẽn với các lỗi mạng khác.

Sau bài học, bạn có thể:

- Giải thích tắc nghẽn hình thành khi lưu lượng đến vượt khả năng phục vụ của một liên kết hoặc thiết bị.
- Phân biệt độ trễ truyền, độ trễ xử lý, độ trễ xếp hàng và độ trễ lan truyền.
- Mô tả tail drop, bufferbloat, microburst và các cơ chế quản lý hàng đợi.
- Nhận biết các dấu hiệu thường gặp của tắc nghẽn như RTT tăng khi tải cao, packet loss và retransmission.
- Phân biệt congestion với flow control, lỗi vật lý, giới hạn tốc độ và vấn đề ở ứng dụng.
- Giải thích vai trò của AQM, ECN và congestion control trong việc giảm tác động của tắc nghẽn.
- Dùng ping, traceroute, thống kê giao diện, Wireshark và công cụ hàng đợi để thu thập bằng chứng.

## 1. Tắc nghẽn mạng hình thành như thế nào?

Mỗi liên kết mạng có một tốc độ phục vụ hữu hạn, thường được biểu diễn bằng bit/giây. Khi tổng tốc độ dữ liệu đến một điểm nghẽn thấp hơn tốc độ mà điểm đó có thể truyền đi, hàng đợi thường ngắn hoặc rỗng. Khi lưu lượng đến tăng nhanh hơn tốc độ phục vụ, packet phải chờ trong buffer.

Ví dụ, nhiều máy khách cùng tải dữ liệu qua một uplink Internet 100 Mbit/s. Nếu tổng tốc độ mà chúng đưa vào router đạt 150 Mbit/s trong một khoảng thời gian đủ dài, router không thể truyền hết ngay lập tức. Dữ liệu dư sẽ tích lũy trong hàng đợi. Khi buffer đầy, router phải loại bỏ packet hoặc áp dụng một cơ chế quản lý hàng đợi khác.

```text
Các luồng dữ liệu
      |       |       |
      v       v       v
  +-----------------------+
  | Router / điểm nghẽn   |  tốc độ ra: 100 Mbit/s
  |   [packet queue]      |
  +-----------------------+
              |
              v
        Liên kết đầu ra

  Tốc độ đến tổng cộng > tốc độ phục vụ
          -> hàng đợi tăng
          -> trễ tăng
          -> buffer đầy: packet có thể bị loại
```

Tắc nghẽn thường xuất hiện tại nơi nhiều luồng cùng tranh chấp một tài nguyên: cổng uplink của switch, router biên, đường truyền Wi-Fi, modem cáp, liên kết WAN hoặc giao diện máy chủ. Không nhất thiết toàn bộ Internet hay toàn bộ mạng đều tắc nghẽn; chỉ một đoạn trên đường đi cũng có thể làm chậm luồng dữ liệu.

### Lưu lượng trung bình và burst

Ngay cả khi tốc độ trung bình của lưu lượng thấp hơn tốc độ liên kết, hàng đợi vẫn có thể tăng trong những đợt burst ngắn. Nhiều packet có thể đến gần như đồng thời, trong khi giao diện chỉ truyền từng bit theo tốc độ cố định. Nếu buffer đủ để hấp thụ burst, packet chỉ bị trễ tạm thời. Nếu burst vượt dung lượng buffer, một số packet bị loại bỏ.

Vì vậy, không nên chỉ nhìn biểu đồ thông lượng trung bình theo phút để kết luận không có tắc nghẽn. Một microburst chỉ kéo dài vài mili giây có thể gây mất packet hoặc tăng trễ đáng kể mà biểu đồ lấy mẫu thưa không thể hiện rõ.

## 2. Bốn thành phần của độ trễ mạng

Thời gian một packet đi qua mạng gồm nhiều thành phần. Để chẩn đoán congestion, cần biết phần nào đang tăng.

| Thành phần | Ý nghĩa | Phụ thuộc chủ yếu vào |
|---|---|---|
| Processing delay | Thời gian thiết bị kiểm tra header, tra bảng và quyết định chuyển tiếp | Tải CPU, kiến trúc và chức năng thiết bị |
| Queueing delay | Thời gian packet chờ các packet trước được phục vụ | Mức tải, kích thước hàng đợi và tốc độ liên kết |
| Transmission delay | Thời gian đẩy toàn bộ packet lên liên kết | Kích thước packet và tốc độ bit của liên kết |
| Propagation delay | Thời gian tín hiệu đi qua môi trường truyền | Khoảng cách và tốc độ lan truyền trong môi trường |

Với packet có kích thước (L) bit trên liên kết tốc độ (R) bit/giây, transmission delay xấp xỉ:

\[
T_{transmission} = \frac{L}{R}
\]

Propagation delay phụ thuộc khoảng cách vật lý; tăng tải không làm tín hiệu lan truyền nhanh hơn hay chậm hơn đáng kể. Queueing delay lại biến đổi mạnh theo tải. Khi đường truyền gần bão hòa, một packet có thể phải chờ nhiều packet khác truyền xong trước khi đến lượt.

### Ví dụ tính queueing delay

Giả sử một hàng đợi có 1 MB dữ liệu đang chờ trên liên kết 100 Mbit/s. Bỏ qua overhead và giả định liên kết phục vụ liên tục:

\[
T \approx \frac{1\;\text{MB} \times 8}{100\;\text{Mbit/s}} \approx 80\;\text{ms}
\]

Một packet mới đến cuối hàng đợi có thể phải chờ khoảng 80 ms trước khi bắt đầu được truyền. Nếu hàng đợi tăng lên 5 MB, thời gian chờ tương ứng có thể xấp xỉ 400 ms. Đó là lý do một buffer lớn đôi khi giữ packet khỏi bị mất nhưng làm ứng dụng tương tác cảm thấy chậm.

## 3. Hàng đợi, tail drop và packet loss

Thiết bị mạng thường có buffer để hấp thụ chênh lệch ngắn hạn giữa tốc độ packet đến và tốc độ truyền ra. Cách đơn giản nhất để quản lý một hàng đợi FIFO là giữ packet đến cho đến khi buffer đầy; khi đầy, packet mới bị loại bỏ. Cách loại bỏ khi hàng đợi đã đầy này thường được gọi là **tail drop**.

```text
Packet đến -> [P1][P2][P3][P4] -> liên kết đầu ra
                         ^
                  buffer đã đầy

Packet mới đến -> bị loại bỏ (tail drop)
```

Khi tail drop xảy ra, packet loss có thể khiến TCP truyền lại dữ liệu. Nếu nhiều TCP flow cùng đi qua một hàng đợi và cùng bị loại packet, chúng có thể đồng thời giảm tốc độ rồi cùng tăng lại. Hiện tượng các luồng phản ứng đồng bộ như vậy được gọi là *global synchronization* và có thể làm thông lượng dao động.

Packet loss không nhất thiết chỉ do congestion. Packet cũng có thể bị mất vì lỗi vật lý, nhiễu Wi-Fi, cáp hoặc cổng hỏng, route thay đổi, firewall/ACL, policer, buffer của hệ điều hành đầy hoặc tiến trình nhận không đọc dữ liệu kịp. Cần kết hợp dấu hiệu ở nhiều lớp để xác định nguyên nhân.

## 4. Bufferbloat: buffer lớn có thể làm mạng chậm

Buffer lớn giúp thiết bị hấp thụ burst và giảm packet loss trong một số tình huống. Nhưng nếu thiết bị giữ quá nhiều packet trong hàng đợi, packet có thể chờ rất lâu trước khi được truyền. Hiện tượng độ trễ tăng mạnh do hàng đợi lớn kéo dài được gọi là **bufferbloat**.

Một đường truyền có thể vẫn đạt tốc độ tải xuống cao trong khi độ trễ tương tác tăng rõ rệt. Ví dụ, khi một máy tải tệp lớn, router gia đình có thể xếp nhiều packet vào hàng đợi uplink hoặc downlink. Cuộc gọi thoại, trò chơi và thao tác web phải chờ phía sau các packet tải tệp, dẫn đến âm thanh trễ, thao tác phản hồi chậm hoặc jitter tăng.

Các dấu hiệu thường gặp:

- RTT khi mạng rảnh thấp, nhưng tăng mạnh khi tải lên hoặc tải xuống gần bão hòa.
- Thông lượng tải tệp vẫn cao, nhưng cuộc gọi hoặc phiên tương tác trở nên giật, trễ.
- Hàng đợi có độ sâu lớn trong thời gian dài dù không nhất thiết có packet loss ngay lập tức.
- Khi ngừng tải nặng, độ trễ trở lại mức bình thường.

Giải pháp có thể gồm cấu hình AQM, quản lý hàng đợi theo từng flow, shaping hợp lý hoặc nâng cấp liên kết. Chỉ tăng kích thước buffer thường không giải quyết gốc rễ của độ trễ do xếp hàng.

## 5. Microburst và vì sao số liệu trung bình có thể che giấu mất gói

**Microburst** là đợt lưu lượng đến với tốc độ rất cao trong khoảng thời gian rất ngắn. Một liên kết có thể có mức sử dụng trung bình chỉ 40% nhưng vẫn gặp microburst vượt quá tốc độ đầu ra trong vài mili giây.

Ví dụ, nhiều máy chủ cùng gửi dữ liệu đến một cổng switch 1 Gbit/s. Mỗi máy gửi qua một cổng tốc độ cao hơn hoặc gửi đồng bộ theo nhịp ứng dụng. Các packet dồn vào một cổng đầu ra nhanh hơn khả năng cổng đó truyền đi. Buffer tăng nhanh; nếu buffer không đủ, switch loại bỏ packet.

Để phát hiện microburst, cần số liệu có độ phân giải thời gian cao, thống kê queue drop theo cổng hoặc telemetry từ switch/router. Biểu đồ SNMP lấy mẫu mỗi vài phút có thể bỏ qua một burst ngắn. Packet capture ở máy chủ cũng có thể không nhìn thấy packet bị loại trước khi đến giao diện đó.

## 6. Cách thiết bị quản lý hàng đợi

FIFO và tail drop dễ triển khai, nhưng có hạn chế khi tải cao. Các kỹ thuật quản lý hàng đợi chủ động (*Active Queue Management — AQM*) theo dõi tình trạng hàng đợi và có thể đánh dấu hoặc loại packet trước khi buffer đầy.

### 6.1. FIFO

FIFO (*First In, First Out*) phục vụ packet theo thứ tự đến. Cách này đơn giản nhưng các flow lớn có thể chiếm phần lớn hàng đợi, khiến flow tương tác phải chờ lâu. Nếu chỉ có một hàng đợi chung, thiết bị khó phân biệt lưu lượng nhạy với độ trễ với lưu lượng truyền tệp lớn.

### 6.2. AQM

AQM quan sát độ dài hoặc thời gian chờ của hàng đợi và chủ động phản ứng khi hàng đợi có dấu hiệu tăng quá mức. Tùy thuật toán, thiết bị có thể loại một số packet hoặc đánh dấu ECN để sender điều chỉnh tốc độ trước khi hàng đợi đầy.

Một thuật toán thường được nhắc đến là CoDel (*Controlled Delay*), hướng đến kiểm soát thời gian packet nằm trong hàng đợi thay vì chỉ dựa trên số byte đang xếp. FQ-CoDel kết hợp phân loại flow với CoDel để giảm ảnh hưởng của một flow lớn lên các flow khác và giữ độ trễ thấp hơn trong nhiều tình huống tải.

AQM không tạo thêm băng thông vật lý. Nó quản lý hàng đợi và tín hiệu congestion tốt hơn, giúp tránh việc packet bị giữ quá lâu hoặc nhiều flow phản ứng đồng bộ.

### 6.3. Fair Queueing và phân loại lưu lượng

Fair Queueing chia lưu lượng thành các hàng đợi, thường theo flow, rồi luân phiên phục vụ để một flow không dễ chiếm toàn bộ thời gian truyền. Một số thiết bị kết hợp phân loại theo ứng dụng, lớp dịch vụ hoặc chính sách QoS.

QoS không tự làm liên kết nhanh hơn. Nó quyết định cách phân bổ tài nguyên khi có tranh chấp. Nếu phân loại hoặc cấu hình ưu tiên sai, lưu lượng khác có thể bị đói băng thông; vì vậy cần đo đạc và đặt chính sách phù hợp.

### 6.4. Shaping và policing

- **Traffic shaping** làm mượt lưu lượng bằng cách giữ packet trong hàng đợi và phát theo tốc độ được cấu hình. Shaping thường tạo thêm queueing delay nhưng giúp tránh burst quá mức ở điểm kế tiếp.
- **Policing** đo tốc độ hoặc burst theo chính sách; packet vượt ngưỡng có thể bị loại hoặc đánh dấu. Policing thường không giữ packet để chờ truyền sau.

Packet loss do policer có thể trông giống congestion trong TCP capture, nhưng nguyên nhân là chính sách giới hạn tốc độ. Hãy kiểm tra counter và cấu hình thiết bị để phân biệt.

## 7. ECN: báo hiệu tắc nghẽn mà không cần loại packet

Explicit Congestion Notification (**ECN**) cho phép một số thiết bị mạng báo hiệu congestion bằng cách đánh dấu packet thay vì loại bỏ packet. ECN cần được hỗ trợ và bật ở các endpoint, đồng thời các thiết bị trung gian trên đường đi phải xử lý đúng các trường ECN.

Trong IP header, các bit ECN có thể biểu thị packet có khả năng ECN (*ECT*) hoặc chưa hỗ trợ ECN (*Not-ECT*). Khi router có hỗ trợ ECN phát hiện hàng đợi đang có dấu hiệu tắc nghẽn, nó có thể đánh dấu packet bằng mã **CE (Congestion Experienced)** thay vì drop.

Endpoint nhận thông báo congestion cho TCP bằng cơ chế ECN-Echo trong TCP; sender phản hồi bằng cách giảm tốc độ/congestion window theo thuật toán congestion control và gửi tín hiệu CWR để cho biết đã phản ứng. Cách trao đổi chi tiết phụ thuộc phiên bản và chế độ ECN được thương lượng.

ECN không bảo đảm không bao giờ mất packet. Packet vẫn có thể bị loại do buffer đầy, lỗi vật lý hoặc chính sách khác. ECN chỉ bổ sung một kênh báo hiệu congestion có thể giúp phát hiện sớm hơn và giảm mất gói trong mạng hỗ trợ.

## 8. Congestion control khác flow control

Hai cơ chế đều có thể làm sender giảm lượng dữ liệu đang gửi, nhưng chúng bảo vệ những tài nguyên khác nhau:

| Cơ chế | Bảo vệ | Tín hiệu/giới hạn chính | Ví dụ |
|---|---|---|---|
| Flow control | Bộ đệm và khả năng tiếp nhận của peer | Receive Window (`rwnd`) | Receiver quảng bá zero window vì ứng dụng chưa đọc dữ liệu |
| Congestion control | Mạng và các hàng đợi trên đường đi | Congestion Window (`cwnd`), loss, ECN và các tín hiệu congestion | Sender giảm tốc độ khi phát hiện mất gói hoặc CE mark |

Một receiver có thể còn nhiều buffer nhưng mạng ở giữa đang tắc nghẽn; khi đó `rwnd` lớn không có nghĩa sender được phép tăng tốc. Ngược lại, mạng có thể rảnh nhưng receiver đang bận xử lý và quảng bá cửa sổ nhỏ; đó là giới hạn flow control.

TCP thường bị ràng buộc bởi cả hai giới hạn. UDP không có `rwnd` hay `cwnd` do giao thức UDP quản lý. Một ứng dụng UDP cần tự đặt giới hạn tốc độ, theo dõi mất gói/jitter nếu cần và phản ứng để không làm tăng congestion cho các flow khác.

## 9. Dấu hiệu nhận biết tắc nghẽn

Không có một chỉ số đơn lẻ đủ để kết luận congestion. Hãy tìm nhiều dấu hiệu đồng thời và so sánh khi mạng rảnh với khi tải cao.

| Dấu hiệu | Có thể gợi ý | Cần kiểm tra thêm |
|---|---|---|
| RTT tăng khi tải tăng | Queueing delay tại một điểm nghẽn | Ping nhiều thời điểm, tải lên/tải xuống, queue depth |
| Packet loss khi liên kết gần bão hòa | Buffer đầy hoặc AQM drop/mark | Interface drop counters, queue drop, ECN counters |
| TCP retransmission/duplicate ACK | Segment bị mất hoặc đến sai thứ tự | Sequence range, ACK, SACK, capture hai đầu |
| TCP congestion window giảm | Sender phản ứng với tín hiệu congestion | Loss, ECN, RTO, thuật toán congestion control |
| Throughput không tăng dù có thêm sender | Liên kết hoặc tài nguyên đã bão hòa | Link utilization, CPU, shaping/policing |
| Jitter tăng mạnh | Queueing biến động hoặc đường đi thay đổi | Đo theo thời gian, Wi-Fi retries, route changes |
| Zero window | Receiver không tiếp nhận kịp | Socket buffer và tốc độ ứng dụng đọc; không tự kết luận congestion mạng |

Một dấu hiệu mạnh của bufferbloat là RTT khi tải nặng tăng rõ rệt so với RTT khi rảnh, trong khi packet loss có thể vẫn thấp. Một dấu hiệu mạnh của mất packet do queue overflow là drop counter tại đúng cổng hoặc hàng đợi tăng đồng thời với retransmission ở endpoint.

## 10. Phân biệt congestion với các nguyên nhân khác

Packet loss và latency có nhiều nguyên nhân. Hãy kiểm tra các khả năng cạnh tranh trước khi thay đổi cấu hình mạng.

### Lỗi vật lý hoặc liên kết

Lỗi CRC, frame error, symbol error, cáp lỏng, cổng hỏng hoặc nhiễu Wi-Fi có thể làm packet/frame bị loại. Kiểm tra interface error counters, Wi-Fi retry rate, chất lượng tín hiệu và lịch sử link flap. Nếu counter lỗi vật lý tăng trong khi mức sử dụng thấp, congestion có thể không phải nguyên nhân chính.

### Firewall, ACL, NAT và chính sách lọc

Firewall hoặc ACL có thể loại một số luồng theo địa chỉ, cổng hoặc trạng thái. NAT có thể hết tài nguyên hoặc gặp vấn đề ánh xạ. Policer có thể drop packet vượt chính sách tốc độ. Kiểm tra log, counter rule và thiết bị trung gian tại đúng đường đi.

### Giới hạn ở máy chủ hoặc ứng dụng

Máy chủ CPU cao, thread pool đầy, disk chậm hoặc ứng dụng xử lý chậm có thể làm phản hồi trễ dù mạng không tắc nghẽn. Kiểm tra CPU, memory, socket queue, thời gian xử lý và log ứng dụng. Nếu packet đến host đúng lúc nhưng phản hồi ứng dụng vẫn chậm, vấn đề có thể nằm sau tầng mạng.

### ICMP bị hạn chế

Ping dùng ICMP Echo và một số router có thể giới hạn tốc độ hoặc bỏ qua phản hồi ICMP. Một hop không trả lời ping không có nghĩa packet chuyển tiếp qua hop đó bị mất; router có thể vẫn forward traffic bình thường. Hãy kiểm tra đích cuối và các luồng ứng dụng thật.

## 11. Quy trình chẩn đoán thực tế

Khi người dùng báo mạng chậm, hãy chuyển từ triệu chứng sang bằng chứng theo trình tự:

1. **Xác định phạm vi:** một máy, một VLAN, một ứng dụng, một đích hay nhiều người dùng? Vấn đề xảy ra liên tục hay chỉ vào giờ cao điểm?
2. **Đo baseline:** đo RTT và packet loss khi mạng rảnh; ghi lại đường đi, interface và tốc độ liên kết.
3. **Tạo tải có kiểm soát:** nếu được phép, đo RTT trong lúc tải lên hoặc tải xuống. So sánh độ trễ rảnh và độ trễ khi tải.
4. **Kiểm tra mức sử dụng:** xem link utilization, queue depth, queue drops, interface errors, CPU và counter của policer/AQM.
5. **Đối chiếu TCP:** tìm duplicate ACK, retransmission, RTO, ECN mark và thay đổi congestion window nếu có telemetry.
6. **So sánh hai đầu:** capture tại sender và receiver hoặc tại hai điểm mạng để xác định packet biến mất ở đâu.
7. **Kiểm tra ứng dụng:** nếu packet đến đầy đủ nhưng phản hồi chậm, xem socket queue, tốc độ đọc và thời gian xử lý của ứng dụng.
8. **Thay đổi từng yếu tố:** chỉ điều chỉnh shaping, queue discipline, QoS hoặc cấu hình ứng dụng sau khi có bằng chứng; đo lại để xác nhận tác động.

Không nên kết luận congestion chỉ vì một lần ping mất gói. Cũng không nên kết luận mạng tốt chỉ vì ping không mất gói: ICMP có thể đi theo chính sách khác và không phản ánh tải của ứng dụng.

## 12. Công cụ và lệnh quan sát

### Ping và traceroute

```bash
ping <dia_chi_dich>
traceroute <ten_mien>
```

Trên Windows:

```powershell
ping <dia_chi_dich>
tracert <ten_mien>
```

Ping giúp đo RTT và quan sát mất phản hồi ICMP theo thời gian. Traceroute giúp khám phá các hop phản hồi gói thăm dò. Cả hai có giới hạn do ICMP filtering, rate limiting, ECMP và đường về khác đường đi.

### Linux: thống kê giao diện và hàng đợi

```bash
ip -s link
ss -s
tc -s qdisc show
```

- `ip -s link` hiển thị số liệu RX/TX, lỗi và drop ở giao diện.
- `ss -s` tóm tắt socket.
- `tc -s qdisc show` hiển thị thống kê queue discipline, gồm số packet/byte, drop hoặc backlog tùy qdisc.

Muốn xem thống kê chi tiết phần cứng, có thể dùng `ethtool -S <interface>` nếu driver hỗ trợ. Counter cần được đọc theo khoảng thời gian: ghi giá trị trước và sau một bài đo để biết counter nào thực sự tăng.

### Windows: adapter và counter

```powershell
Get-NetAdapterStatistics
Get-NetAdapter
Get-NetTCPConnection
```

`Get-NetAdapterStatistics` cung cấp một số counter packet/byte/error/discard theo adapter. Có thể dùng Performance Monitor hoặc `Get-Counter` để theo dõi throughput, packet error và TCP counters tùy phiên bản Windows. Các lệnh này không thay thế telemetry queue của router/switch; nếu điểm nghẽn nằm trên thiết bị trung gian, cần lấy counter từ thiết bị đó.

### Wireshark

Các display filter hữu ích khi điều tra TCP:

| Filter | Mục đích |
|---|---|
| `tcp.analysis.retransmission` | Tìm segment được nhận diện là retransmission |
| `tcp.analysis.fast_retransmission` | Tìm Fast Retransmit |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK |
| `tcp.analysis.lost_segment` | Tìm dấu hiệu segment bị thiếu trong capture/luồng quan sát |
| `tcp.analysis.out_of_order` | Tìm segment đến sai thứ tự |
| `tcp.flags.ece == 1` | Tìm TCP segment có cờ ECE |
| `ip.dsfield.ecn == 3` | Tìm packet IPv4 có ECN codepoint CE, nếu trường được giải mã theo phiên bản Wireshark |
| `ipv6.tclass.ecn == 3` | Tìm packet IPv6 có ECN codepoint CE, nếu trường được giải mã theo phiên bản Wireshark |

Tên field filter có thể khác giữa phiên bản Wireshark. Dùng autocomplete trong thanh display filter hoặc mở packet details để xác nhận trường thực tế. Capture tại một endpoint có thể bị ảnh hưởng bởi checksum/segmentation offload; khi nghi ngờ, so sánh capture ở hai đầu hoặc trên thiết bị trung gian.

## 13. Bài thực hành

1. **Đo RTT khi rảnh và khi tải:** ping một đích ổn định trong lúc mạng rảnh, sau đó thực hiện một phép truyền tệp lớn trong mạng lab được phép. So sánh RTT trung vị và mức dao động. Giải thích vì sao queueing delay có thể tăng khi tải cao.
2. **Tính thời gian chờ hàng đợi:** giả sử có 2 MB packet đang chờ trên liên kết 200 Mbit/s. Tính thời gian phục vụ xấp xỉ và nêu các giả định đã dùng.
3. **Phân biệt loss và lỗi giao diện:** ghi counter `ip -s link` hoặc `Get-NetAdapterStatistics` trước/sau bài đo. Kiểm tra counter error và drop nào tăng; không gộp mọi loại drop thành congestion.
4. **Quan sát TCP retransmission:** bắt một TCP stream trong lab, tìm retransmission và duplicate ACK. Đối chiếu với RTT và mức tải tại thời điểm xảy ra.
5. **Tìm dấu hiệu bufferbloat:** đo RTT khi rảnh, sau đó đo khi tải uplink gần bão hòa. Nếu RTT tăng mạnh nhưng throughput vẫn cao, xem xét hàng đợi dài ở uplink/router.
6. **Quan sát AQM/queue stats:** trong một router hoặc Linux host lab có quyền quản trị, xem `tc -s qdisc show` trước và sau khi tạo tải. So sánh backlog, drop và các counter của qdisc.
7. **So sánh TCP với UDP:** chạy thử nghiệm bằng công cụ như iperf3 giữa hai máy bạn kiểm soát. Quan sát TCP điều chỉnh tốc độ theo congestion control; với UDP, đặt bitrate rõ ràng và ghi nhận loss/jitter ở receiver. Không tăng bitrate vượt mức có kiểm soát trên mạng dùng chung.

Khi ghi kết quả, nêu rõ topology, tốc độ liên kết, điểm đo, thời gian lấy mẫu, RTT khi rảnh/tải, throughput, packet loss và counter hàng đợi. Không thay đổi qdisc hoặc chính sách router trên mạng đang phục vụ người dùng nếu chưa có môi trường thử nghiệm và quy trình vận hành phù hợp.

## 14. Những nhầm lẫn thường gặp

- **“Packet loss luôn là congestion.”** Không đúng. Lỗi vật lý, firewall, policer, route và buffer ứng dụng cũng có thể làm mất packet.
- **“RTT tăng nghĩa là propagation delay tăng.”** Không nhất thiết. Trong congestion, queueing delay thường là thành phần tăng mạnh.
- **“Buffer càng lớn thì mạng càng tốt.”** Không đúng. Buffer lớn có thể giữ packet quá lâu và gây bufferbloat.
- **“Thông lượng cao nghĩa là độ trễ thấp.”** Không đúng. Một liên kết có thể truyền nhiều dữ liệu nhưng hàng đợi dài khiến tương tác chậm.
- **“Một hop traceroute không trả lời là nơi packet bị mất.”** Không đúng. Router có thể giới hạn hoặc không gửi phản hồi ICMP nhưng vẫn chuyển tiếp traffic.
- **“Ba duplicate ACK chứng minh chắc chắn congestion.”** Không. Chúng là tín hiệu mất dữ liệu hoặc reordering; cần xem thêm bối cảnh.
- **“UDP không cần quan tâm congestion vì không có ACK.”** Không đúng. UDP không tự điều chỉnh congestion; ứng dụng phải tránh gửi quá mức và tuân thủ cơ chế congestion control phù hợp.
- **“QoS tạo thêm băng thông.”** Không. QoS phân bổ hoặc ưu tiên tài nguyên đang có; nó không tăng tốc độ vật lý của liên kết.
- **“ECN loại bỏ hoàn toàn packet loss.”** Không. ECN có thể báo congestion bằng dấu CE thay vì drop trong mạng hỗ trợ, nhưng các nguyên nhân mất packet khác vẫn tồn tại.
- **“Counter drop trên giao diện luôn là queue drop do congestion.”** Không. Cần biết counter đó đại diện cho loại drop nào và thiết bị ghi nhận ở tầng nào.

## 15. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung congestion control của TCP, hãy tự trả lời:

- [ ] Tắc nghẽn hình thành khi quan hệ giữa tốc độ đến và tốc độ phục vụ như thế nào?
- [ ] Queueing delay khác transmission delay và propagation delay ra sao?
- [ ] Vì sao tail drop xảy ra khi buffer đầy?
- [ ] Bufferbloat làm ứng dụng tương tác chậm như thế nào dù throughput vẫn cao?
- [ ] Microburst có thể bị bỏ qua bởi số liệu trung bình ra sao?
- [ ] AQM và Fair Queueing giải quyết vấn đề nào?
- [ ] Shaping khác policing như thế nào?
- [ ] ECN báo congestion bằng cách nào và cần điều kiện hỗ trợ gì?
- [ ] Congestion control khác flow control ở tài nguyên được bảo vệ nào?
- [ ] Những bằng chứng nào giúp phân biệt congestion với lỗi vật lý hoặc chính sách lọc?
- [ ] Làm thế nào kết hợp RTT, retransmission, interface counters và queue stats để chẩn đoán?

Bạn đã nắm vững chủ đề khi có thể giải thích đường đi từ quá tải đến hàng đợi, độ trễ và mất packet; nhận diện được các dấu hiệu congestion; đồng thời biết kiểm tra những nguyên nhân khác trước khi quy lỗi cho mạng.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Network congestion | Tình trạng lưu lượng đến vượt khả năng phục vụ của tài nguyên mạng |
| Queueing delay | Thời gian packet chờ trong hàng đợi trước khi được truyền |
| Tail drop | Loại packet mới khi hàng đợi đã đầy |
| Bufferbloat | Độ trễ tăng cao do packet bị giữ lâu trong buffer lớn |
| Microburst | Đợt lưu lượng rất cao trong khoảng thời gian ngắn |
| AQM | Quản lý hàng đợi chủ động bằng cách đánh dấu hoặc loại packet trước khi hàng đợi đầy |
| CoDel | Thuật toán AQM hướng đến kiểm soát thời gian packet nằm trong hàng đợi |
| FQ-CoDel | Kết hợp phân luồng công bằng với CoDel |
| Traffic shaping | Làm mượt tốc độ gửi bằng cách xếp packet và phát theo tốc độ quy định |
| Policing | Giám sát tốc độ và loại hoặc đánh dấu lưu lượng vượt chính sách |
| ECN | Cơ chế báo hiệu congestion bằng cách đánh dấu packet thay vì nhất thiết phải loại bỏ |
| CE mark | Codepoint báo packet đã gặp congestion |
