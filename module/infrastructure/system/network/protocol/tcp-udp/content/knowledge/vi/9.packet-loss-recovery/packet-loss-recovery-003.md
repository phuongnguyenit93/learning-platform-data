# Fast Retransmit dựa trên ACK trùng

TCP cung cấp luồng byte tin cậy bằng cách đánh số dữ liệu và xác nhận các byte đã nhận. Khi một segment bị mất, bên nhận thường tiếp tục gửi ACK có cùng giá trị để báo rằng vẫn đang chờ byte đầu tiên còn thiếu. Những ACK lặp lại này được gọi là **duplicate ACK (ACK trùng)**. Bên gửi có thể dùng chúng làm tín hiệu phát hiện mất segment sớm và truyền lại dữ liệu trước khi bộ định thời retransmission hết hạn. Cơ chế đó được gọi là **Fast Retransmit**.

Trong TCP Reno cổ điển, khi bên gửi nhận ba duplicate ACK liên tiếp cho cùng một điểm xác nhận, nó retransmit segment đầu tiên chưa được xác nhận. Việc này thường giảm thời gian chờ so với việc đợi retransmission timeout (RTO). Tuy nhiên, ACK trùng chỉ là dấu hiệu suy đoán mất gói: dữ liệu đến sai thứ tự hoặc ACK bị nhân đôi cũng có thể tạo ra tín hiệu tương tự.

Sau bài học, bạn có thể:

- Giải thích cumulative ACK và vì sao ACK number giữ nguyên khi bên nhận gặp khoảng trống dữ liệu.
- Nhận biết duplicate ACK và phân biệt nó với ACK mới xác nhận thêm dữ liệu.
- Mô tả cách TCP Reno dùng ba duplicate ACK để kích hoạt Fast Retransmit.
- Theo dõi ví dụ mất segment bằng sequence number, ACK number và dữ liệu đến sai thứ tự.
- Phân biệt Fast Retransmit, Fast Recovery và retransmission do timeout.
- Giải thích giới hạn của duplicate ACK, vai trò của SACK và cách quan sát bằng Wireshark.

## 1. Cumulative ACK cho biết byte kế tiếp đang chờ

TCP đánh số từng byte trong luồng. Trường Acknowledgment Number trong segment có cờ ACK cho biết số thứ tự kế tiếp mà bên gửi ACK đang mong đợi từ peer. Đây là cơ chế **cumulative acknowledgment**: ACK xác nhận vùng byte liên tục đã nhận, tính từ vị trí trước đó cho đến byte ngay trước ACK number.

Ví dụ, nếu bên nhận đã nhận liên tục các byte từ 1000 đến 1999, nó gửi `ACK=2000`. Điều đó có nghĩa byte 2000 là byte kế tiếp đang được mong đợi; ACK không có nghĩa byte 2000 đã được nhận.

```text
Byte sequence:  1000 ........ 1999 | 2000 ........
                <--- đã nhận --->   <--- đang chờ

ACK = 2000
```

Nếu dữ liệu đến theo đúng thứ tự, ACK number thường tiến lên sau khi nhận thêm dữ liệu liên tục. Nếu một đoạn dữ liệu bị thiếu, ACK number không thể vượt qua khoảng trống đó, ngay cả khi các byte ở phía sau đã đến.

### Ví dụ về khoảng trống trong luồng

Giả sử bên nhận đang chờ byte 2000. Nó nhận được segment chứa byte 3000–3999 trước khi nhận byte 2000–2999. Bên nhận có thể giữ dữ liệu đến sai thứ tự trong buffer, nhưng vùng byte liên tục vẫn kết thúc ở 1999. Vì thế, ACK tiếp tục là `ACK=2000`.

Nếu segment tiếp theo chứa byte 4000–4999 cũng đến, bên nhận vẫn chưa thể giao một luồng byte liên tục vượt qua khoảng trống 2000–2999. ACK vẫn là 2000. Các ACK lặp lại cho cùng vị trí đang chờ cung cấp tín hiệu cho bên gửi rằng có thể một segment ở trước đã bị mất.

## 2. Duplicate ACK là gì?

**Duplicate ACK** là ACK lặp lại cùng một Acknowledgment Number mà bên nhận đã gửi trước đó, thường vì nó nhận được dữ liệu nằm sau khoảng trống trong luồng. ACK number không tăng vì byte kế tiếp đang chờ vẫn chưa đến.

Trong định nghĩa dùng cho thuật toán TCP chuẩn hóa tại RFC 5681, một ACK được tính là duplicate ACK khi đáp ứng các điều kiện chính sau:

1. Bên gửi ACK đang có dữ liệu chưa được xác nhận (*outstanding data*).
2. Segment mang ACK không chứa dữ liệu.
3. Các cờ SYN và FIN không được đặt.
4. Acknowledgment Number bằng giá trị ACK lớn nhất mà bên gửi đã nhận trước đó.
5. Giá trị advertised receive window không thay đổi so với ACK trước.

Các điều kiện này tránh việc đếm nhầm một ACK hợp lệ khác là ACK trùng. Trong thực tế, TCP stack có thể có biến thể triển khai hoặc thuật toán phục hồi hiện đại bổ sung thêm tín hiệu; khi học Fast Retransmit cổ điển, hãy dùng định nghĩa và ngưỡng được nêu ở trên.

### Vì sao bên nhận gửi ACK trùng?

Khi nhận segment không bắt đầu tại byte đang chờ, TCP nhận ra dữ liệu đến sai thứ tự. Nó chưa thể tăng cumulative ACK qua khoảng trống, nên gửi lại ACK cho byte đầu tiên còn thiếu. ACK đó nhắc bên gửi rằng bên nhận vẫn đang chờ cùng một vị trí.

Ví dụ:

| Sự kiện | Dữ liệu đến | Byte kế tiếp bên nhận cần | ACK gửi về |
|---|---|---:|---:|
| Ban đầu | Đã nhận đến byte 1999 | 2000 | `ACK=2000` |
| Segment tiếp theo | Byte 3000–3999 | 2000 | `ACK=2000` |
| Segment tiếp theo | Byte 4000–4999 | 2000 | `ACK=2000` |
| Segment tiếp theo | Byte 5000–5999 | 2000 | `ACK=2000` |

Ba ACK lặp lại sau ACK ban đầu cho thấy bên nhận vẫn thấy dữ liệu đến sau vị trí 2000 trong khi khoảng trống chưa được lấp. Đây là tín hiệu thường dùng để kích hoạt Fast Retransmit.

## 3. Fast Retransmit hoạt động như thế nào?

Fast Retransmit cho phép bên gửi truyền lại dữ liệu bị nghi ngờ mất khi nhận đủ số duplicate ACK, thay vì chỉ chờ RTO hết hạn. Trong TCP Reno cổ điển, ngưỡng thông dụng là **ba duplicate ACK** cho cùng một ACK number.

Quy trình khái quát:

1. Bên gửi phát nhiều segment liên tiếp.
2. Một segment ở giữa bị mất trên đường truyền.
3. Các segment sau vẫn đến bên nhận, nhưng nằm sau khoảng trống sequence number.
4. Bên nhận gửi các duplicate ACK có cùng ACK number, chỉ ra byte đầu tiên còn thiếu.
5. Khi bên gửi nhận duplicate ACK thứ ba, nó suy đoán segment đầu tiên chưa được xác nhận đã mất.
6. Bên gửi retransmit ngay segment đó, không chờ RTO.
7. Khi bên nhận có đủ dữ liệu liên tục, cumulative ACK tiến lên để xác nhận vùng byte đã được lấp.

```text
Bên gửi                                      Bên nhận
   |                                            |
   |  Segment A: SEQ=1000, 1000 byte            |
   |------------------------------------------->|
   |                                            | nhận A
   |  Segment B: SEQ=2000, 1000 byte            |
   |------------------- X (bị mất)              |
   |                                            |
   |  Segment C: SEQ=3000, 1000 byte            |
   |------------------------------------------->|
   |  <-----------------------------------------| ACK=2000 (trùng 1)
   |                                            |
   |  Segment D: SEQ=4000, 1000 byte            |
   |------------------------------------------->|
   |  <-----------------------------------------| ACK=2000 (trùng 2)
   |                                            |
   |  Segment E: SEQ=5000, 1000 byte            |
   |------------------------------------------->|
   |  <-----------------------------------------| ACK=2000 (trùng 3)
   |                                            |
   |  Fast Retransmit: SEQ=2000                 |
   |------------------------------------------->|
   |                                            | nhận đủ B; dữ liệu C-E
   |                                            | đã buffer theo thứ tự
   |  <-----------------------------------------| ACK=6000
   |                                            |
```

Trong ví dụ, mỗi segment mang 1.000 byte. Segment B chứa byte 2000–2999 bị mất. Bên nhận đã nhận A nên chờ byte 2000. Khi C, D và E đến, nó gửi ba duplicate ACK bằng 2000. Sau khi B được truyền lại và nhận thành công, bên nhận có thể ghép vùng byte liên tục từ 1000 đến 5999 và gửi `ACK=6000`.

Số segment, kích thước segment và số ACK trong một capture thực tế có thể khác ví dụ. Delayed ACK, ACK aggregation, packet loss bổ sung hoặc dữ liệu đến sai thứ tự có thể làm chuỗi quan sát phức tạp hơn.

## 4. Vì sao ngưỡng thường là ba duplicate ACK?

Một ACK trùng đơn lẻ chưa đủ để kết luận segment đã mất. Nó có thể xuất hiện vì packet đến sai thứ tự hoặc một ACK bị nhân đôi. Hai duplicate ACK cũng có thể do một đợt reordering ngắn.

Ba duplicate ACK cho thấy bên nhận đã tiếp tục nhận nhiều segment nằm sau khoảng trống, trong khi vẫn chưa nhận được byte đầu tiên đang chờ. Đây là bằng chứng mạnh hơn rằng segment bị thiếu trên đường truyền, nên TCP Reno cổ điển dùng ngưỡng ba để kích hoạt Fast Retransmit.

Ngưỡng ba là quy tắc thuật toán TCP Reno truyền thống, không phải định luật cho mọi giao thức hoặc mọi TCP stack. Các thuật toán phục hồi hiện đại có thể kết hợp SACK, thời gian đến, ước lượng RTT và các tín hiệu khác để phát hiện mất gói.

### Trường hợp không có đủ duplicate ACK

Nếu segment bị mất là segment cuối cùng đang có trong flight, có thể không còn segment sau nó để đến bên nhận. Khi không có dữ liệu đến sau khoảng trống, bên nhận không có lý do gửi nhiều duplicate ACK. Bên gửi có thể phải đợi retransmission timeout để phát hiện mất dữ liệu.

Đây là lý do Fast Retransmit hoạt động tốt khi còn dữ liệu phía sau segment bị mất, nhưng không thay thế được RTO. TCP vẫn cần timer để phục hồi khi không có đủ ACK trùng hoặc khi ACK phản hồi bị mất.

## 5. Fast Retransmit và Fast Recovery

Hai khái niệm thường xuất hiện cùng nhau nhưng có nhiệm vụ khác nhau:

- **Fast Retransmit** quyết định truyền lại segment bị nghi ngờ mất ngay khi đạt ngưỡng duplicate ACK.
- **Fast Recovery** điều chỉnh cách TCP gửi tiếp và quản lý congestion window sau khi phát hiện mất gói, nhằm tránh quay về trạng thái khởi động chậm như sau timeout trong thuật toán Reno cổ điển.

Trong TCP Reno cổ điển, khi nhận duplicate ACK thứ ba, bên gửi:

1. Tính `ssthresh` dựa trên lượng dữ liệu đang bay (*FlightSize*), thường lấy khoảng một nửa nhưng không thấp hơn giới hạn tối thiểu theo MSS.
2. Retransmit segment đầu tiên chưa được xác nhận.
3. Đặt congestion window (`cwnd`) vào vùng fast recovery, thường là `ssthresh + 3 × MSS` để tính đến ba segment mà duplicate ACK cho thấy đã rời mạng và đến được bên nhận.
4. Với mỗi duplicate ACK bổ sung trong fast recovery, Reno cổ điển có thể tăng `cwnd` thêm một MSS và gửi thêm dữ liệu nếu được phép.
5. Khi nhận ACK mới xác nhận dữ liệu bị mất và tiến lên, TCP rời fast recovery và đặt `cwnd` về `ssthresh` theo thuật toán Reno.

Các chi tiết chính xác phụ thuộc biến thể TCP và thuật toán congestion control đang dùng. NewReno xử lý partial ACK trong fast recovery khác Reno cổ điển; SACK-based recovery sử dụng thông tin khối dữ liệu đã nhận để quản lý nhiều segment bị mất hiệu quả hơn. Mục tiêu của phần này là phân biệt vai trò: Fast Retransmit gửi lại dữ liệu, Fast Recovery điều chỉnh cách tiếp tục truyền sau khi phát hiện mất.

## 6. Phân biệt Fast Retransmit với retransmission timeout

TCP có thể phát hiện mất dữ liệu theo nhiều cách. Hai cơ chế nền tảng là duplicate ACK và RTO:

| Đặc điểm | Fast Retransmit | Retransmission timeout (RTO) |
|---|---|---|
| Tín hiệu kích hoạt | Thường là ba duplicate ACK liên tiếp trong Reno cổ điển | Bộ định thời chờ ACK hết hạn |
| Thời điểm | Có thể xảy ra trước khi RTO hết hạn | Xảy ra khi không nhận được ACK kịp thời |
| Cần segment phía sau? | Thường cần các segment sau khoảng trống đến để tạo ACK trùng | Không cần segment sau đến |
| Dữ liệu truyền lại | Thường là segment đầu tiên chưa được xác nhận | Segment hoặc vùng dữ liệu chưa được xác nhận theo trạng thái TCP |
| Phản ứng congestion | Đi vào fast recovery theo thuật toán phù hợp | Thường phản ứng thận trọng hơn, chẳng hạn giảm `cwnd` và khởi động lại theo quy tắc congestion control |

Fast Retransmit thường giảm độ trễ phục hồi vì không phải chờ RTO. Tuy nhiên, nếu ACK trùng được tạo do reordering, bên gửi có thể retransmit dữ liệu vốn không bị mất. Nếu duplicate ACK không xuất hiện, RTO vẫn là cơ chế dự phòng quan trọng.

## 7. Duplicate ACK không phải bằng chứng tuyệt đối của mất gói

Duplicate ACK thường gợi ý một khoảng trống dữ liệu, nhưng có một số nguyên nhân khác có thể tạo ra cùng mẫu quan sát:

- **Packet reordering:** segment đến sai thứ tự do các đường truyền có độ trễ khác nhau, cân bằng tải hoặc thay đổi route. Segment không bị mất nhưng đến sau segment mới hơn.
- **ACK duplication:** một ACK bị nhân đôi trong mạng hoặc do hành vi của thiết bị trung gian. Bên gửi có thể nhận nhiều ACK cùng giá trị mà không có nhiều segment mới đến bên nhận.
- **Packet duplication:** một segment bị nhân đôi; bên nhận có thể phản hồi ACK cho byte đang chờ mà không nhận thêm dữ liệu mới.
- **Capture không đầy đủ:** điểm bắt gói bỏ lỡ một segment hoặc ACK, khiến chuỗi packet nhìn thấy không phản ánh chính xác những gì TCP stack nhận được.

Nếu Fast Retransmit xảy ra trong khi segment gốc chỉ bị trễ, việc truyền lại được gọi là **spurious retransmission**. TCP có thể xử lý bản sao dựa trên sequence number và trạng thái nhận, nhưng retransmission thừa vẫn tiêu tốn băng thông và có thể làm congestion control phản ứng mạnh hơn cần thiết.

Vì vậy, khi chẩn đoán, hãy kết hợp duplicate ACK với thời gian packet, sequence range, SACK blocks nếu có, retransmission và capture ở cả hai đầu. Không nên chỉ nhìn một ACK lặp lại rồi kết luận chắc chắn có packet loss.

## 8. Vai trò của SACK trong phục hồi mất gói

Với cumulative ACK đơn thuần, bên nhận chỉ cho bên gửi biết byte đầu tiên còn thiếu. Khi dữ liệu đến sai thứ tự, bên nhận có thể giữ các khối byte phía sau khoảng trống, nhưng ACK number vẫn đứng tại điểm thiếu.

**Selective Acknowledgment (SACK)** cho phép bên nhận thông báo thêm những khối dữ liệu đã nhận ngoài vùng liên tục được cumulative ACK xác nhận. SACK giúp bên gửi biết segment nào đã đến và vùng nào còn thiếu, đặc biệt khi có nhiều segment bị mất trong cùng một cửa sổ truyền.

Ví dụ bên nhận đang chờ byte 2000, nhưng đã nhận các vùng 3000–3999 và 5000–5999. Cumulative ACK vẫn có thể là 2000. Nếu SACK được thương lượng, ACK có thể kèm các block mô tả những vùng đã nhận, giúp bên gửi tránh retransmit không cần thiết và tập trung vào khoảng trống.

SACK không thay thế cumulative ACK và không làm thay đổi ý nghĩa sequence number. Nó bổ sung thông tin về các khối đã nhận; cumulative ACK vẫn chỉ ra byte kế tiếp của vùng liên tục đang được xác nhận.

## 9. Quan sát Fast Retransmit bằng Wireshark

Wireshark có thể giúp nhận diện chuỗi duplicate ACK và retransmission. Bắt đầu capture trước khi tạo kết nối hoặc truyền dữ liệu trong môi trường lab để thấy đầy đủ ngữ cảnh.

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.analysis.duplicate_ack` | Hiển thị ACK mà Wireshark nhận diện là duplicate ACK |
| `tcp.analysis.fast_retransmission` | Tìm segment được Wireshark nhận diện là Fast Retransmission |
| `tcp.analysis.retransmission` | Tìm các retransmission được nhận diện |
| `tcp.analysis.out_of_order` | Tìm segment Wireshark nhận diện đến sai thứ tự |
| `tcp.analysis.lost_segment` | Tìm dấu hiệu thiếu segment trong luồng quan sát |
| `tcp.stream == 0` | Giới hạn vào một TCP stream cụ thể; thay `0` bằng số stream cần xem |
| `tcp.len > 0` | Chỉ hiển thị segment có payload TCP |

Quy trình phân tích:

1. Chọn một TCP stream và xác định chiều dữ liệu bị nghi ngờ mất.
2. Ghi lại sequence number và payload length của segment trước khoảng trống.
3. Tìm ACK lặp lại cùng một Acknowledgment Number ở chiều ngược lại.
4. Đếm các duplicate ACK theo chuỗi thời gian; kiểm tra chúng có cùng ACK number và không phải ACK tiến lên hay không.
5. Tìm segment truyền lại có sequence range trùng với byte range đang thiếu.
6. Kiểm tra ACK sau retransmission có tiến lên qua khoảng trống hay không.
7. Nếu có SACK, đọc các block để xác định vùng đã nhận ngoài cumulative ACK.

Wireshark suy luận các nhãn phân tích từ packet capture và có thể phân loại sai nếu capture thiếu packet, bắt ở vị trí không phù hợp hoặc có offload. Một segment được gắn nhãn `Fast Retransmission` là dấu hiệu để điều tra, không phải bằng chứng độc lập về nguyên nhân gốc.

## 10. Ví dụ phân tích chuỗi ACK trùng

Giả sử bên gửi phát các segment, mỗi segment mang 1.000 byte:

| Segment | Sequence Number | Byte range | Kết quả tại bên nhận |
|---|---:|---|---|
| A | 10000 | 10000–10999 | Đến nơi |
| B | 11000 | 11000–11999 | Bị mất |
| C | 12000 | 12000–12999 | Đến nơi, ngoài thứ tự |
| D | 13000 | 13000–13999 | Đến nơi, ngoài thứ tự |
| E | 14000 | 14000–14999 | Đến nơi, ngoài thứ tự |

Sau A, bên nhận đã nhận liên tục đến 10999 và gửi `ACK=11000`. Khi C, D và E đến nhưng B còn thiếu, bên nhận tiếp tục gửi `ACK=11000`.

| ACK | Giá trị ACK | Ý nghĩa |
|---|---:|---|
| ACK ban đầu | 11000 | Đang chờ byte 11000 |
| Duplicate ACK 1 | 11000 | C đến nhưng khoảng trống chưa được lấp |
| Duplicate ACK 2 | 11000 | D đến nhưng vẫn thiếu byte 11000 |
| Duplicate ACK 3 | 11000 | E đến; sender có tín hiệu đủ ngưỡng Fast Retransmit |

Trong Reno cổ điển, sau duplicate ACK thứ ba, bên gửi retransmit segment bắt đầu tại sequence number 11000. Khi B đến, bên nhận đã có sẵn C, D và E trong buffer nên có thể xác nhận liên tục đến byte 14999 bằng `ACK=15000`.

Nếu B không bị mất mà chỉ bị trễ, C, D và E vẫn có thể tạo duplicate ACK. Khi sender retransmit B trước khi bản gốc đến, đây có thể là spurious retransmission do reordering.

## 11. Bài thực hành

1. **Đọc cumulative ACK:** dùng capture có segment đến sai thứ tự. Ghi ACK number trước và sau khi khoảng trống được lấp. Giải thích vì sao ACK đứng yên trong khi các segment phía sau vẫn đến.
2. **Nhận diện ba duplicate ACK:** lọc `tcp.analysis.duplicate_ack`, chọn một chuỗi cùng ACK number và xác định segment dữ liệu nào có thể đã bị thiếu.
3. **Tìm Fast Retransmit:** lọc `tcp.analysis.fast_retransmission`, ghi sequence number và payload length của segment truyền lại. Đối chiếu với byte range mà ACK trùng đang chờ.
4. **So sánh với timeout:** tìm một capture có retransmission sau khoảng chờ dài hoặc tạo lab kiểm soát để làm mất segment cuối cùng trong flight. Quan sát trường hợp không có đủ segment sau để tạo ba duplicate ACK.
5. **Quan sát SACK:** trong kết nối có SACK được thương lượng, tìm SACK option ở ACK và ghi các block đã nhận ngoài cumulative ACK.
6. **Điều tra reordering:** dùng capture hoặc lab có packet đến sai thứ tự. So sánh nhãn out-of-order, duplicate ACK và retransmission; giải thích vì sao duplicate ACK không luôn chứng minh packet đã mất.

Chỉ tạo tình huống mất gói hoặc bắt lưu lượng trên máy và mạng bạn được phép kiểm soát. Khi ghi kết quả, nêu rõ TCP stream, chiều dữ liệu, sequence range và ACK number.

## 12. Những nhầm lẫn thường gặp

- **“Mỗi ACK lặp lại đều chứng minh một packet đã mất.”** Không đúng. Reordering, packet duplication hoặc capture thiếu dữ liệu cũng có thể tạo ACK trùng.
- **“ACK=2000 xác nhận byte 2000 đã đến.”** Không đúng. ACK=2000 cho biết byte 2000 là byte kế tiếp đang được mong đợi.
- **“Fast Retransmit chờ RTO hết hạn.”** Không đúng. Nó dùng duplicate ACK làm tín hiệu để retransmit sớm; RTO là cơ chế phục hồi khác.
- **“Chỉ cần một duplicate ACK là retransmit.”** Không theo Reno cổ điển. Ngưỡng Fast Retransmit thường là ba duplicate ACK liên tiếp.
- **“Fast Retransmit và Fast Recovery là cùng một việc.”** Không. Fast Retransmit truyền lại dữ liệu; Fast Recovery điều chỉnh congestion window và cách gửi tiếp.
- **“Fast Retransmit luôn phát hiện mọi packet loss.”** Không. Nếu không có segment sau đến để tạo ACK trùng, TCP có thể phải dựa vào RTO.
- **“SACK thay cumulative ACK.”** Không. SACK bổ sung block đã nhận; cumulative ACK vẫn chỉ ra byte kế tiếp của vùng liên tục.
- **“Wireshark gắn nhãn Fast Retransmission là đủ để biết nguyên nhân.”** Không. Cần kiểm tra packet gốc, điểm capture, reordering, offload và ACK ở cả hai chiều.

## 13. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung phục hồi mất gói tiếp theo, hãy tự trả lời:

- [ ] Cumulative ACK biểu thị byte nào đang được mong đợi?
- [ ] Vì sao ACK number không tăng khi segment đến sau một khoảng trống?
- [ ] Duplicate ACK là gì và những điều kiện nào giúp phân biệt nó với ACK mới?
- [ ] Trong TCP Reno cổ điển, bao nhiêu duplicate ACK thường kích hoạt Fast Retransmit?
- [ ] Sau ba duplicate ACK, bên gửi retransmit byte range nào?
- [ ] Vì sao segment đến sai thứ tự có thể tạo duplicate ACK dù không có mất gói?
- [ ] Fast Retransmit khác retransmission timeout ở tín hiệu và thời điểm ra sao?
- [ ] Fast Recovery đảm nhiệm phần nào sau khi phát hiện mất gói?
- [ ] SACK bổ sung thông tin gì ngoài cumulative ACK?
- [ ] Làm thế nào dùng Wireshark để nối chuỗi duplicate ACK với segment retransmission?

Bạn đã nắm vững chủ đề khi có thể theo dõi một khoảng trống sequence number, giải thích các ACK trùng, xác định thời điểm Fast Retransmit được kích hoạt và đánh giá được liệu retransmission có thể do mất gói hay do dữ liệu đến sai thứ tự.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Cumulative ACK | ACK xác nhận vùng byte liên tục và chỉ ra byte kế tiếp đang được mong đợi |
| Duplicate ACK | ACK lặp lại cùng điểm xác nhận, thường vì bên nhận chưa có byte đầu tiên của khoảng trống |
| Fast Retransmit | Cơ chế truyền lại sớm segment bị nghi ngờ mất dựa trên duplicate ACK |
| Fast Recovery | Cơ chế điều chỉnh congestion window và tiếp tục truyền sau khi phát hiện mất gói |
| RTO | Retransmission timeout; bộ định thời kích hoạt truyền lại khi ACK không đến kịp |
| SACK | Selective Acknowledgment; thông báo các block dữ liệu đã nhận ngoài vùng cumulative ACK |
| Reordering | Segment đến không theo thứ tự gửi |
| Spurious retransmission | Truyền lại không cần thiết vì dữ liệu gốc chỉ bị trễ hoặc đã đến |
| FlightSize | Lượng dữ liệu đã gửi nhưng chưa được xác nhận |
| MSS | Maximum Segment Size; kích thước payload TCP tối đa được dùng trong một segment theo thỏa thuận |
