# RACK và phát hiện mất gói theo thời gian

TCP cần phát hiện segment bị mất để truyền lại dữ liệu và khôi phục luồng byte. Cách truyền thống thường dựa vào duplicate ACK: receiver nhận được dữ liệu phía sau khoảng trống và lặp lại ACK đang chờ byte còn thiếu. Cách này hoạt động tốt trong nhiều trường hợp, nhưng có thể phát hiện chậm khi ít dữ liệu đang bay, khi gói cuối luồng bị mất hoặc khi packet bị đảo thứ tự.

**RACK (Recent ACKnowledgment)** là cơ chế phát hiện mất gói dựa trên thời điểm truyền và bằng chứng dữ liệu mới hơn đã được xác nhận. RACK xem xét packet nào đã được giao nhận gần đây, packet nào được gửi trước đó nhưng vẫn chưa được xác nhận, và khoảng thời gian chênh lệch giữa chúng. Cơ chế này được mô tả cùng **TLP (Tail Loss Probe)** trong thuật toán RACK-TLP, giúp TCP xử lý mất gói trong nhiều tình huống mà không phải chờ RTO quá lâu.

RACK-TLP được đặc tả trong RFC 8985. Các chi tiết timer và chính sách reordering có thể thay đổi theo phiên bản TCP stack; bài học tập trung vào nguyên lý và cách đọc dấu hiệu trên luồng TCP.

Sau bài học, bạn có thể:

- Giải thích vì sao duplicate ACK không phải lúc nào cũng phát hiện mất gói nhanh.
- Mô tả cách RACK dùng thời điểm truyền và ACK/SACK để suy luận packet bị mất.
- Giải thích vai trò của reordering window khi mạng có packet đến sai thứ tự.
- Phân biệt RACK loss detection, TLP probe và retransmission timeout (RTO).
- Đọc một timeline đơn giản để xác định vì sao RACK đánh dấu một packet là mất.
- Phân tích giới hạn của packet capture và số liệu TCP khi chẩn đoán RACK.

## 1. Vì sao cần phát hiện mất gói theo thời gian?

### 1.1. Phát hiện dựa trên duplicate ACK

Trong mô hình TCP truyền thống, receiver gửi ACK tích lũy cho byte tiếp theo đang chờ. Nếu một segment bị mất nhưng các segment phía sau đến nơi, receiver có thể gửi nhiều duplicate ACK với cùng acknowledgment number. Sender dùng chuỗi duplicate ACK làm dấu hiệu cho thấy một khoảng byte đang thiếu.

Ví dụ, sender phát:

```text
Seq=1000, Len=500   bytes 1000-1499
Seq=1500, Len=500   bytes 1500-1999   <-- mất
Seq=2000, Len=500   bytes 2000-2499
Seq=2500, Len=500   bytes 2500-2999
```

Receiver nhận segment đầu, sau đó nhận hai segment phía sau khoảng trống. ACK tích lũy vẫn ở `1500`; các ACK lặp có thể giúp sender kích hoạt fast retransmit.

Phương pháp này có một số giới hạn:

- Nếu chỉ có một hoặc hai segment phía sau vùng bị mất, sender có thể không nhận đủ duplicate ACK để kích hoạt fast retransmit.
- Nếu segment cuối cùng của một burst bị mất, không có dữ liệu phía sau để tạo duplicate ACK.
- Nếu packet đến sai thứ tự, duplicate ACK có thể xuất hiện dù packet chưa mất.
- Mất ACK hoặc ACK bị trì hoãn có thể làm tín hiệu quan sát trở nên khó diễn giải.

RACK bổ sung cách nhìn dựa trên thời gian truyền, giúp phát hiện mất gói trong những trường hợp không có đủ duplicate ACK.

### 1.2. ACK/SACK cho biết dữ liệu nào đã được giao nhận

TCP ACK xác nhận byte liên tục đã nhận. Nếu SACK được thương lượng, receiver còn có thể báo các block byte đã nhận ngoài thứ tự. Sender có thêm thông tin về những vùng dữ liệu đã đến dù ACK tích lũy vẫn đang chờ một khoảng trống.

RACK sử dụng bằng chứng giao nhận này để cập nhật packet mới nhất đã được xác nhận, đồng thời liên hệ bằng chứng đó với thời điểm packet được truyền. Nếu một packet được gửi sớm hơn đáng kể vẫn chưa được xác nhận trong khi packet gửi sau đã được xác nhận, packet cũ có khả năng đã mất.

## 2. Nguyên lý RACK

### 2.1. RACK theo dõi thời điểm truyền

TCP sender có thể lưu metadata cho mỗi packet hoặc vùng dữ liệu được truyền, bao gồm thời điểm truyền. Đây là thông tin nội bộ của TCP stack, không phải một trường sequence number mới trong TCP header.

Khi ACK hoặc SACK cho biết một packet đã được giao nhận, RACK ghi nhận thời điểm truyền của packet vừa được xác nhận. Packet được xác nhận gần đây nhất về thời điểm truyền trở thành mốc để so sánh với các packet vẫn đang chờ ACK.

Nếu một packet cũ hơn vẫn chưa được xác nhận sau khi đã có bằng chứng một packet được gửi muộn hơn đã đến nơi, RACK có thể xem packet cũ là bị mất khi khoảng cách thời gian đủ lớn theo **reordering window**.

### 2.2. Điều kiện thời gian ở mức khái quát

Có thể hình dung điều kiện suy luận đơn giản như sau:

```text
Packet A: được gửi lúc t=10 ms, chưa được xác nhận
Packet B: được gửi lúc t=20 ms, đã được xác nhận

Nếu B được xác nhận và đã qua đủ khoảng dung sai đảo thứ tự,
RACK có thể đánh dấu A là mất.
```

Một cách biểu diễn khái niệm:

\[
TransmitTime(A) \leq TransmitTime(B) - ReorderingWindow
\]

Trong đó B là packet đã được xác nhận và được gửi sau A; A vẫn chưa được xác nhận. Công thức chỉ minh họa phép so sánh thời gian cốt lõi, không thay thế đầy đủ thuật toán và các điều kiện quản lý timer trong TCP stack.

RACK không đơn giản đánh dấu mọi packet cũ hơn là mất ngay khi một ACK mới đến. Nó cần xét thời điểm truyền, trạng thái xác nhận và khoảng dung sai để tránh nhầm packet bị đảo thứ tự với packet thực sự bị mất.

### 2.3. Ví dụ theo timeline

Giả sử sender phát ba packet có payload TCP liên tiếp:

| Packet | Thời điểm gửi | Vùng byte | Kết quả tại receiver |
|---|---:|---|---|
| A | 10 ms | 1000–1499 | Chưa được xác nhận |
| B | 20 ms | 1500–1999 | Đã đến và được xác nhận bằng SACK trong khi khoảng trống A còn tồn tại |
| C | 30 ms | 2000–2499 | Đã đến và được xác nhận |

Nếu B hoặc C đã được xác nhận nhưng A vẫn chưa được xác nhận, sender có bằng chứng dữ liệu gửi sau đã đến. Khi thời gian chờ theo reordering window đã đủ, RACK có thể đánh dấu A là mất và đưa vùng byte 1000–1499 vào quá trình phục hồi.

Nếu A chỉ bị trễ và sau đó đến trong reordering window, RACK có thể chờ thêm thay vì retransmit quá sớm. Mục tiêu là cân bằng giữa phát hiện mất nhanh và tránh retransmission không cần thiết.

### 2.4. RACK hoạt động trên packet, TCP vẫn bảo đảm byte stream

RACK phát hiện mất ở mức packet/segment dựa trên thời điểm truyền. Tuy nhiên, TCP vẫn quản lý dữ liệu bằng sequence number và byte range. Khi cần phục hồi, TCP retransmit phần dữ liệu chưa được xác nhận; cách phân đoạn lại có thể khác lần gửi đầu.

Do đó, không nên hiểu RACK là cơ chế đánh số packet thay cho sequence number. Sequence number vẫn xác định byte trong luồng; RACK bổ sung thông tin thời gian để quyết định khi nào một packet đang chờ đủ khả năng được coi là mất.

## 3. Reordering window: dung sai cho packet đảo thứ tự

### 3.1. Vì sao cần dung sai?

Mạng không bảo đảm mọi packet đi theo cùng một tuyến hoặc có cùng thời gian xử lý. Hai packet được gửi theo thứ tự A rồi B có thể đến receiver theo thứ tự B rồi A. Đây là hiện tượng **packet reordering**.

Nếu sender retransmit A ngay khi thấy B đã được xác nhận, có thể tạo ra retransmission thừa: A chưa mất, chỉ đang đi chậm hơn B. Reordering window cho phép RACK chờ một khoảng thời gian trước khi kết luận packet cũ bị mất.

### 3.2. Reordering window thích ứng

RACK có thể điều chỉnh dung sai dựa trên bằng chứng về việc packet bị đảo thứ tự. Nếu kết nối từng quan sát reordering, TCP có thể giữ một khoảng dung sai phù hợp để giảm nguy cơ retransmit quá sớm.

Ở mức khái quát:

- Dung sai quá nhỏ: phát hiện nhanh nhưng dễ retransmit packet chỉ bị trễ hoặc đảo thứ tự.
- Dung sai quá lớn: ít retransmission thừa hơn nhưng có thể chậm phát hiện mất thật.
- Dung sai thích ứng: sử dụng lịch sử quan sát để cân bằng tốc độ phục hồi và độ chính xác.

Giá trị và cách cập nhật reordering window phụ thuộc thuật toán TCP và phiên bản triển khai. Không nên mặc định mọi hệ điều hành dùng cùng một hằng số hoặc cùng chính sách.

### 3.3. Reordering không giống loss

| Hiện tượng | Dấu hiệu | Ý nghĩa |
|---|---|---|
| Packet loss | Một vùng byte không đến receiver; packet gửi sau có thể đã đến | Cần phục hồi dữ liệu còn thiếu. |
| Packet reordering | Packet đến muộn hơn packet được gửi sau | Dữ liệu có thể vẫn đến đầy đủ, nhưng thứ tự đến khác thứ tự gửi. |
| ACK loss | Dữ liệu có thể đã đến receiver nhưng xác nhận không đến sender | Sender có thể không biết dữ liệu đã được nhận. |
| ACK delay | ACK đến muộn do delayed ACK hoặc đường về chậm | Chưa đủ căn cứ kết luận mất dữ liệu hoặc ACK. |

RACK tập trung vào việc phân biệt packet cũ chưa được xác nhận với packet gửi sau đã được xác nhận, đồng thời dùng reordering window để giảm nhầm lẫn do đảo thứ tự.

## 4. RACK so với duplicate ACK và SACK

### 4.1. Duplicate ACK là tín hiệu gián tiếp

Duplicate ACK cho thấy receiver vẫn chờ cùng một byte đầu tiên. Nếu nhiều segment phía sau đến, sender có thể suy luận khoảng trống là mất dữ liệu. Nhưng nếu không có đủ dữ liệu phía sau, duplicate ACK không xuất hiện đủ để kích hoạt fast retransmit.

RACK không cần dựa duy nhất vào số lượng duplicate ACK. Nó sử dụng bằng chứng ACK/SACK cùng thời điểm truyền để nhận biết packet nào đã được giao nhận và packet nào vẫn còn cũ trong hàng đợi chưa xác nhận.

### 4.2. SACK cung cấp vùng byte đã nhận

SACK cho biết các block byte đã nhận ngoài thứ tự. Đây là dữ liệu hữu ích cho RACK vì sender có thể biết packet nào hoặc vùng byte nào đã đến receiver dù cumulative ACK chưa tiến qua khoảng trống.

SACK và RACK giải quyết hai phần bổ sung cho nhau:

- SACK mô tả **những vùng byte đã đến**.
- RACK dùng **thời điểm truyền** của packet và bằng chứng đã đến để suy luận packet nào chưa được xác nhận có thể đã mất.

SACK không tự quyết định một packet bị mất vào thời điểm nào. RACK cũng không thay thế ACK/SACK trong TCP header.

### 4.3. RACK và fast retransmit có thể cùng tồn tại

RACK là thuật toán phát hiện mất gói có thể hoạt động cùng các cơ chế ACK/SACK và recovery của TCP. Các TCP stack hiện đại có thể dùng RACK-TLP làm cơ chế loss detection, trong khi các tín hiệu duplicate ACK vẫn hữu ích cho việc theo dõi và tương thích.

Không nên giả định cứ bật RACK thì duplicate ACK không còn được gửi hoặc SACK không còn cần thiết. Chúng có vai trò khác nhau trong việc thông báo trạng thái dữ liệu và phát hiện mất.

## 5. TLP: thăm dò mất gói ở cuối luồng

### 5.1. Tail loss khó phát hiện

**Tail loss** là trường hợp packet cuối hoặc một packet gần cuối của burst dữ liệu bị mất. Không có packet dữ liệu phía sau đến receiver để tạo duplicate ACK, nên sender có thể phải chờ RTO mới phát hiện vấn đề.

Ví dụ:

```text
Sender -> Receiver
  Data A -------------------------------> nhận
  Data B -------------------------------> nhận
  Data C --------X (packet cuối bị mất)

  Không còn dữ liệu phía sau để tạo duplicate ACK.
  Sender có thể phải chờ RTO nếu không có probe khác.
```

Với các ứng dụng request/response hoặc các burst ngắn, chờ toàn bộ RTO có thể làm tăng đáng kể độ trễ hoàn tất giao dịch.

### 5.2. TLP gửi probe để tạo thêm bằng chứng

**Tail Loss Probe (TLP)** là cơ chế gửi một probe khi có dữ liệu chưa được xác nhận ở cuối luồng và sender nghi ngờ có tail loss. Probe thường là dữ liệu mới nếu còn dữ liệu ứng dụng để gửi; nếu không, TCP có thể retransmit dữ liệu cuối cùng chưa được xác nhận.

Mục tiêu của probe là khiến receiver phản hồi ACK/SACK. Phản hồi này có thể cung cấp bằng chứng để RACK xác định packet cũ bị mất và phục hồi sớm hơn RTO.

TLP không đồng nghĩa với việc đã kết luận packet cuối bị mất. Nó là một phép thăm dò có kiểm soát để tránh phải chờ RTO trong trường hợp tail loss.

### 5.3. TLP và RACK phối hợp

Quy trình khái quát:

1. Sender có dữ liệu đã gửi nhưng chưa được xác nhận.
2. Không có ACK mới trong khoảng thời gian dự kiến và không có dữ liệu phía sau để tạo duplicate ACK.
3. TLP timer hết hạn trước RTO trong điều kiện phù hợp.
4. Sender gửi probe: dữ liệu mới hoặc retransmission của vùng cuối chưa xác nhận.
5. Receiver phản hồi ACK/SACK nếu nhận được probe hoặc dữ liệu liên quan.
6. RACK dùng bằng chứng ACK/SACK và thời điểm truyền để xác định packet nào thực sự bị mất; nếu không có tiến triển, RTO vẫn là cơ chế dự phòng.

TLP giúp kích thích phản hồi; RACK dùng phản hồi và thời gian để phát hiện mất. Hai cơ chế bổ sung nhau trong RACK-TLP.

## 6. Phân biệt RACK, TLP và RTO

| Cơ chế | Vai trò chính | Khi nào hữu ích? | Có phải retransmission không? |
|---|---|---|---|
| RACK | Phát hiện packet chưa được xác nhận có khả năng bị mất dựa trên thời điểm truyền và ACK/SACK mới hơn | Mất gói khi dữ liệu đến sai thứ tự hoặc duplicate ACK không đủ rõ | Không phải bản thân một thao tác gửi; nó quyết định packet/range nào được coi là mất để recovery xử lý. |
| TLP | Gửi probe để kích thích ACK/SACK khi nghi ngờ tail loss | Packet cuối burst bị mất, không có dữ liệu phía sau tạo duplicate ACK | Probe có thể là dữ liệu mới hoặc retransmission tùy trạng thái gửi. |
| RTO | Bộ định thời dự phòng cho dữ liệu chưa được xác nhận | Không có ACK tiến triển trong khoảng timeout | Khi RTO hết hạn, sender retransmit dữ liệu chưa được xác nhận và điều chỉnh timer theo thuật toán. |

Không nên nhầm ba cơ chế này thành ba tên gọi cho cùng một retransmission. RACK là loss detector, TLP là probe strategy, còn RTO là timeout fallback.

## 7. Timeline minh họa RACK-TLP

### 7.1. Mất một packet ở giữa luồng

```text
Thời gian      Sender                         Receiver
   |              |                               |
  10 ms           |---- Packet A ---------------->| nhận A
  20 ms           |---- Packet B ----X             | B mất
  30 ms           |---- Packet C ---------------->| nhận C
  35 ms           |<--- ACK/SACK -----------------| báo C đã đến,
   |              |                               | vẫn thiếu B
   |              | RACK so sánh thời điểm gửi    |
   |              | của B với packet đã được ACK |
   |              | chờ reordering window         |
   |              |---- retransmit B ------------>| nhận B
   |              |<--- ACK tiến lên -------------| xác nhận vùng liên tục
```

Packet C được xác nhận dù B vẫn thiếu. Khi đủ thời gian dung sai đảo thứ tự, RACK có thể đánh dấu B là mất và kích hoạt recovery.

### 7.2. Mất packet cuối luồng

```text
Thời gian      Sender                         Receiver
   |              |                               |
  10 ms           |---- Packet A ---------------->| nhận A
  20 ms           |---- Packet B ---------------->| nhận B
  30 ms           |---- Packet C ----X             | C mất
   |              |                               |
   |              | không có packet sau C         |
   |              | không có duplicate ACK mới   |
   |              |                               |
  sau đó          |---- TLP probe --------------->| nhận probe
   |              |<--- ACK/SACK -----------------| phản hồi
   |              |                               |
   |              | RACK đánh giá packet C        |
   |              | và thực hiện recovery nếu mất |
```

Nếu probe hoặc ACK cũng bị mất, TCP vẫn dựa vào RTO để bảo đảm có cơ hội phục hồi. TLP giảm thời gian chờ trong trường hợp phù hợp nhưng không loại bỏ RTO.

## 8. Tác động của RACK-TLP đến hiệu năng

### 8.1. Phục hồi nhanh hơn trong một số trường hợp

RACK có thể phát hiện packet bị mất mà không cần chờ một số lượng duplicate ACK cố định. TLP có thể tạo phản hồi cho tail loss khi không còn dữ liệu phía sau. Điều này đặc biệt hữu ích cho kết nối có burst ngắn, request/response và các luồng có ít packet đang bay.

### 8.2. Giảm retransmission thừa do reordering

Reordering window giúp TCP chờ đủ lâu để phân biệt packet bị trễ với packet bị mất. Điều này có thể giảm retransmission không cần thiết trong mạng có hiện tượng đảo thứ tự.

### 8.3. Không loại bỏ mọi độ trễ hoặc mất gói

RACK-TLP không bảo đảm phát hiện tức thời mọi packet loss. Hiệu quả phụ thuộc ACK/SACK, lịch gửi, RTT, reordering, trạng thái cửa sổ, timer và cách TCP stack triển khai. Nếu đường truyền mất cả dữ liệu lẫn ACK hoặc probe không nhận được phản hồi, TCP vẫn có thể phải chờ RTO.

RACK cũng không làm mạng vật lý bớt mất packet. Nó cải thiện cách sender nhận biết và phục hồi khi có bằng chứng về mất gói.

## 9. Phân tích RACK-TLP trong thực tế

### 9.1. Đừng nhầm RACK timestamp với TCP Timestamp option

RACK dựa trên thời điểm truyền mà TCP stack ghi nhận nội bộ cho packet. Đây là metadata của sender dùng trong loss detection.

TCP Timestamp option (TSval/TSecr) là option trên dây có thể hỗ trợ đo RTT và PAWS. Nó không phải cùng một trường với thời điểm truyền nội bộ RACK. Một packet capture có TCP Timestamp option không tự cho biết chính xác giá trị thời gian truyền mà RACK dùng để quyết định loss.

### 9.2. Wireshark

Wireshark có thể giúp quan sát sequence number, ACK/SACK, thời điểm packet, retransmission và out-of-order. Một số display filter hữu ích:

```text
tcp.stream eq 0
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.options.sack_le
tcp.options.sack_re
```

Thay `0` bằng TCP stream cần phân tích. Các nhãn phân tích của Wireshark dựa trên packet capture và heuristic; chúng không trực tiếp chứng minh kernel đã sử dụng RACK hoặc cho biết chính xác reordering window nội bộ.

### 9.3. tcpdump

Có thể thu một luồng TCP để phân tích sau:

```bash
sudo tcpdump -ni eth0 -s 0 -w rack-analysis.pcap 'tcp and host 192.0.2.20'
```

Thay giao diện và địa chỉ bằng môi trường kiểm thử được phép. Khi mở capture trong Wireshark, theo dõi sequence range, SACK block, thời gian giữa packet gửi và ACK, cùng các retransmission.

### 9.4. Quan sát trạng thái TCP trên Linux

Lệnh `ss` có thể hiển thị một số thống kê TCP của socket:

```bash
ss -ti dst 192.0.2.20
```

Đầu ra tùy kernel và iproute2; có thể gồm RTT, retransmission, RTO, congestion window và thông tin TCP khác. Không phải mọi phiên bản đều hiển thị trực tiếp trạng thái RACK hoặc mọi bộ đếm liên quan. Hãy dùng số liệu này cùng packet capture và tài liệu của kernel đang chạy.

### 9.5. Quy trình khoanh vùng

1. Xác định TCP stream và hướng gửi đang có retransmission.
2. Ghi lại sequence range, payload length và thời điểm truyền ban đầu.
3. Tìm ACK/SACK xác nhận các packet được gửi sau đó.
4. Xác định packet cũ nào vẫn chưa được xác nhận.
5. Xem độ trễ giữa các lần gửi và ACK; cân nhắc packet reordering trước khi kết luận loss.
6. Kiểm tra có TLP probe ở cuối burst hay không, và probe có tạo ACK/SACK mới không.
7. Nếu retransmission chỉ xuất hiện sau một khoảng timeout dài, kiểm tra khả năng RTO đã kích hoạt.
8. So sánh capture ở sender và receiver nếu cần xác định packet hoặc ACK mất ở đoạn nào.
9. Đối chiếu với thống kê socket và phiên bản TCP stack; capture đơn lẻ không thể khẳng định chắc chắn thuật toán nội bộ nào đã ra quyết định.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| RACK chỉ đếm duplicate ACK | RACK dùng thời điểm truyền và bằng chứng ACK/SACK để suy luận loss. |
| RACK retransmit ngay mọi packet cũ hơn packet vừa được ACK | RACK xét trạng thái xác nhận và reordering window để tránh kết luận quá sớm. |
| TLP và RACK là cùng một thuật toán | TLP gửi probe; RACK dùng ACK/SACK và thời gian để phát hiện packet bị mất. |
| TLP chỉ retransmit packet cuối | Probe có thể là dữ liệu mới nếu còn dữ liệu để gửi, hoặc retransmission của vùng cuối chưa xác nhận. |
| RACK làm RTO không còn cần thiết | RTO vẫn là cơ chế timeout dự phòng khi không có tiến triển hoặc probe không thành công. |
| TCP Timestamp option chính là timestamp RACK sử dụng | RACK dùng metadata thời điểm truyền nội bộ; TCP Timestamp option là trường trên dây cho mục đích khác. |
| Wireshark gắn nhãn retransmission nghĩa là đã xác định chắc chắn packet mất | Nhãn là phân tích dựa trên capture; reordering, capture drop và offload có thể ảnh hưởng kết quả. |
| Packet đến sai thứ tự luôn là packet loss | Packet có thể chỉ bị trễ; reordering window giúp giảm retransmission thừa. |

## 11. Tự kiểm tra

**Tình huống 1:** Sender gửi packet A trước packet B. B được xác nhận nhưng A vẫn chưa được xác nhận. RACK sẽ xem xét thông tin nào trước khi đánh dấu A là mất?

**Gợi ý:** RACK xem thời điểm truyền của A và B, trạng thái ACK/SACK của chúng và reordering window. Nếu A đã cũ hơn đủ lâu mà vẫn chưa được xác nhận, A có thể được coi là mất.

**Tình huống 2:** Một burst kết thúc bằng packet C bị mất. Không có packet sau C để tạo duplicate ACK. Cơ chế nào có thể giúp sender nhận phản hồi sớm hơn RTO?

**Gợi ý:** TLP có thể gửi probe để kích thích ACK/SACK. Phản hồi này tạo thêm bằng chứng để RACK đánh giá packet cuối.

**Tình huống 3:** Packet A được gửi trước B nhưng đến sau B. Vì sao reordering window quan trọng?

**Gợi ý:** Nó cho phép một khoảng dung sai để A có cơ hội đến trước khi sender đánh dấu A là mất, giảm retransmission thừa do đảo thứ tự.

**Tình huống 4:** Wireshark hiển thị TCP Timestamp option trong packet. Có thể đọc giá trị đó như transmit timestamp nội bộ của RACK không?

**Gợi ý:** Không. TCP Timestamp option là trường trên dây; RACK dùng metadata thời điểm truyền nội bộ của TCP stack.

**Tình huống 5:** Capture chỉ thấy retransmission sau một khoảng chờ dài. Có thể khẳng định RACK đã tắt không?

**Gợi ý:** Không. Capture không trực tiếp cho biết cấu hình hoặc trạng thái nội bộ của TCP stack. Cần kiểm tra kernel, số liệu socket, timer và capture ở cả hai đầu.

## Kết luận

RACK phát hiện mất gói bằng cách kết hợp thời điểm truyền của packet với bằng chứng ACK/SACK cho thấy packet được gửi sau đã đến receiver. Reordering window giúp tránh nhầm packet bị đảo thứ tự với packet bị mất. TLP gửi probe để tạo ACK/SACK khi packet cuối của burst có thể đã mất mà không có dữ liệu phía sau tạo duplicate ACK. RTO vẫn là cơ chế dự phòng nếu không có tiến triển. Khi chẩn đoán, hãy đối chiếu sequence range, ACK/SACK, thời điểm truyền, retransmission và số liệu TCP; TCP Timestamp option trên dây không phải transmit timestamp nội bộ mà RACK sử dụng.
