# Duplicate ACK và ý nghĩa của khoảng trống dữ liệu

TCP đánh số từng byte trong luồng dữ liệu. Bên nhận dùng trường **Acknowledgment Number (ACK number)** để báo byte tiếp theo mà nó đang chờ. Khi các segment đến sai thứ tự, bên nhận có thể giữ những byte đến trước trong bộ đệm nhưng chưa thể giao một luồng liên tục cho ứng dụng. Khoảng byte còn thiếu tạo thành **gap (khoảng trống dữ liệu)**. Trong TCP truyền thống, bên nhận thường gửi lại cùng một ACK number để báo rằng nó vẫn đang chờ phần dữ liệu bị thiếu; các phản hồi lặp này được gọi là **Duplicate ACK (Dup ACK)**.

Duplicate ACK là tín hiệu quan trọng để TCP phát hiện khả năng mất segment và khởi động fast retransmit. Tuy nhiên, nó không tự chứng minh rằng mạng đã làm mất dữ liệu: segment có thể chỉ đến trễ hoặc bị đảo thứ tự. Muốn chẩn đoán chính xác, cần đọc ACK number, sequence number, dữ liệu đến sai thứ tự, SACK block và các lần truyền lại trong cùng một TCP stream.

## 1. Sequence number và cumulative ACK

TCP cung cấp luồng byte, vì vậy `Sequence Number` chỉ vị trí byte đầu tiên trong payload của segment. Nếu một segment bắt đầu tại sequence number `1000` và mang 500 byte dữ liệu, nó chứa các byte trong khoảng `[1000, 1500)`. Segment tiếp theo trong luồng có thể bắt đầu tại `1500`.

`Acknowledgment Number` thường xác nhận **byte kế tiếp mà bên nhận mong đợi**. Nếu bên nhận đã nhận liên tục mọi byte đến `1499`, ACK number sẽ là `1500`. Đây là **cumulative ACK (ACK tích lũy)**: một ACK xác nhận toàn bộ dải byte liên tục đứng trước số ACK đó, chứ không chỉ xác nhận một segment riêng lẻ.

Ví dụ:

| Dữ liệu đã nhận liên tục | ACK number được gửi |
|---|---:|
| Chưa nhận byte nào từ vị trí bắt đầu `1000` | `1000` |
| Đã nhận `[1000, 1500)` | `1500` |
| Đã nhận liên tục `[1000, 2000)` | `2000` |
| Đã nhận liên tục `[1000, 3000)` | `3000` |

ACK number tính theo byte, không phải số thứ tự segment hay số packet. Sequence number và ACK number có độ dài 32 bit; khi tăng đến cuối không gian số, chúng quay vòng theo modulo `2^32`. Các ví dụ trong bài dùng số đơn giản để dễ theo dõi và không đi qua điểm quay vòng.

## 2. Khoảng trống dữ liệu hình thành như thế nào?

Giả sử sender truyền ba segment liên tiếp:

- Segment 1 mang byte `[1000, 1500)`.
- Segment 2 mang byte `[1500, 2000)`.
- Segment 3 mang byte `[2000, 2500)`.

Nếu segment 1 bị mất nhưng segment 2 và 3 đến nơi, receiver đã có dữ liệu từ byte `1500` trở đi nhưng vẫn thiếu `[1000, 1500)`. Nó không thể tăng cumulative ACK vượt qua khoảng trống này. ACK number vẫn là `1000`, tức byte đầu tiên còn thiếu.

```mermaid
flowchart LR
    A[Byte 1000–1499<br/>bị thiếu] --> G[Gap tại 1000–1499]
    B[Byte 1500–1999<br/>đã đến] --> H[Đệm dữ liệu đến sai thứ tự]
    C[Byte 2000–2499<br/>đã đến] --> H
    G --> D[ACK tích lũy vẫn là 1000]
    H --> D
```

TCP receiver thường giữ các segment đến sai thứ tự trong bộ đệm out-of-order. Khi segment còn thiếu đến, receiver có thể nối các vùng byte đã đệm thành một dải liên tục, sau đó tăng ACK number qua toàn bộ phần dữ liệu liên tục mới có. Ứng dụng đọc từ socket TCP vẫn nhận được luồng byte đúng thứ tự; nó không nhìn thấy các segment riêng lẻ hoặc khoảng trống như một phần của giao diện luồng.

## 3. Duplicate ACK được tạo ra ra sao?

Khi receiver nhận một segment có dữ liệu nằm sau byte đang chờ, nó chưa thể tăng cumulative ACK. Nó có thể gửi một ACK khác với cùng ACK number để nhắc sender rằng byte đầu tiên còn thiếu vẫn chưa đến. ACK lặp này được gọi là Duplicate ACK.

Tiếp tục ví dụ trên:

| Sự kiện tại receiver | Byte đang chờ đầu tiên | ACK number | Ý nghĩa |
|---|---:|---:|---|
| Chưa nhận segment nào | 1000 | 1000 | Chờ byte 1000 |
| Segment `[1500, 2000)` đến trước | 1000 | 1000 | Có gap `[1000, 1500)`; ACK lặp |
| Segment `[2000, 2500)` đến tiếp | 1000 | 1000 | Gap chưa được lấp; ACK lặp tiếp |
| Segment `[2500, 3000)` đến tiếp | 1000 | 1000 | Gap vẫn còn; thêm một ACK lặp |
| Segment `[1000, 1500)` được truyền lại và đến nơi | 3000 | 3000 | Dải byte đã liên tục đến 2999; ACK tiến lên |

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S--xR: Segment [1000,1500) bị mất
    S->>R: Segment [1500,2000)
    R-->>S: ACK 1000 (duplicate)
    S->>R: Segment [2000,2500)
    R-->>S: ACK 1000 (duplicate)
    S->>R: Segment [2500,3000)
    R-->>S: ACK 1000 (duplicate)
    Note over S: Nhận đủ 3 duplicate ACK trong ví dụ cổ điển
    S->>R: Fast retransmit [1000,1500)
    R-->>S: ACK 3000 (cumulative ACK tiến lên)
```

Khi khoảng trống được lấp, receiver có thể tăng ACK từ `1000` lên `3000` vì các byte `[1000, 3000)` giờ đã liên tục. ACK nhảy lên không có nghĩa receiver vừa nhận một packet dài 2000 byte; nó xác nhận toàn bộ dải byte liên tục đã có trong bộ đệm TCP.

### Duplicate ACK theo định nghĩa giao thức

Trong thực tế, không phải mọi ACK có cùng số đều tự động được xem là Dup ACK. Định nghĩa TCP cổ điển còn xét các điều kiện như ACK không mang dữ liệu, không có cờ SYN hoặc FIN, ACK number bằng giá trị ACK lớn nhất đã nhận trước đó, cửa sổ quảng bá không thay đổi, và sender còn dữ liệu chưa được ACK đang nằm ngoài mạng. Những điều kiện này giúp tránh coi các ACK lặp bình thường hoặc ACK do cửa sổ thay đổi là tín hiệu mất segment.

Các hệ điều hành và công cụ phân tích có thể áp dụng quy tắc nhận diện chi tiết khác nhau. Vì vậy, Wireshark gắn nhãn `TCP Dup ACK` là một kết quả phân tích packet capture, cần được đối chiếu với trình tự byte và các segment xung quanh.

## 4. Ba Duplicate ACK và Fast Retransmit

Trong thuật toán TCP cổ điển, sender thường dùng **ba Duplicate ACK** làm tín hiệu đủ mạnh để nghi ngờ một segment đã mất. Khi nhận Dup ACK thứ ba, sender thực hiện **Fast Retransmit**: truyền lại segment sớm nhất đang chưa được ACK, thay vì chờ retransmission timeout (RTO).

Tại sao không truyền lại ngay sau Dup ACK đầu tiên? Một segment có thể đến sai thứ tự do các đường đi khác nhau hoặc do hàng đợi mạng. Một ACK lặp đơn lẻ chưa đủ phân biệt mất dữ liệu với reordering. Nhiều ACK lặp cho thấy receiver tiếp tục nhận dữ liệu phía sau gap trong khi byte đầu tiên còn thiếu vẫn chưa đến, nên khả năng mất segment cao hơn.

Fast Retransmit giúp giảm thời gian phục hồi so với chờ RTO, nhất là khi sender còn nhiều segment phía sau đã được receiver nhận. Tuy vậy, ngưỡng ba Dup ACK là quy tắc kinh điển, không phải quy luật bất biến cho mọi TCP stack. Các thuật toán hiện đại có thể kết hợp SACK, đo thời gian, RACK hoặc các tín hiệu khác để phát hiện mất dữ liệu.

### Fast Recovery

Trong TCP Reno cổ điển, sau khi fast retransmit, sender thường bước vào **Fast Recovery**. Nó điều chỉnh `ssthresh` và `cwnd` để phản ứng với tắc nghẽn nhưng vẫn tiếp tục tận dụng các ACK mới đến. Khi ACK xác nhận dữ liệu bị mất và tiến qua vùng đang phục hồi, sender thoát Fast Recovery theo quy tắc của thuật toán.

Điểm cần nhớ:

- Fast Retransmit là hành động truyền lại segment bị nghi mất dựa trên tín hiệu ACK lặp.
- Fast Recovery là cơ chế điều chỉnh trạng thái gửi và congestion window sau khi phát hiện mất dữ liệu.
- Cả hai liên quan đến congestion control, nhưng chúng không làm thay đổi ý nghĩa cumulative ACK: ACK vẫn xác nhận byte kế tiếp đang được chờ.

Không nên giả định mọi hệ điều hành đang dùng đúng TCP Reno. CUBIC, NewReno, các cơ chế SACK-based recovery và RACK có hành vi phục hồi khác nhau. Khi đánh giá hiệu năng, cần xác định thuật toán TCP và cấu hình thực tế của hệ thống.

## 5. Duplicate ACK không đồng nghĩa chắc chắn với mất gói

Duplicate ACK thường được xem là dấu hiệu của gap, nhưng gap có thể xuất hiện vì nhiều nguyên nhân:

1. **Segment bị mất:** packet không đến receiver do lỗi liên kết, tắc nghẽn, hàng đợi tràn hoặc thiết bị trung gian loại bỏ. Đây là trường hợp fast retransmit thường muốn xử lý.
2. **Packet reordering:** segment có sequence number cao hơn đến trước segment thấp hơn. Segment thấp hơn vẫn đang trên đường truyền; khi nó đến, gap được lấp mà không cần retransmission.
3. **Segment bị trùng:** receiver nhận lại dữ liệu đã có. ACK lặp có thể được gửi để nhắc sender về byte tiếp theo còn thiếu hoặc xác nhận dải dữ liệu đã nhận.
4. **ACK hoặc dữ liệu bị ảnh hưởng bởi đường truyền bất đối xứng:** các packet đến theo thứ tự khác dự kiến, làm sender quan sát ACK lặp dù nguyên nhân không phải mất dữ liệu ở chiều đang phân tích.

Ví dụ reordering: segment `[1500, 2000)` đến trước `[1000, 1500)`, receiver gửi ACK 1000. Một lúc sau segment `[1000, 1500)` đến, gap biến mất và ACK tiến đến 2000. Trong tình huống này, duplicate ACK phản ánh thứ tự đến của packet, không nhất thiết là mất gói.

Ngược lại, nếu segment đầu không đến sau một khoảng thời gian, sender có thể truyền lại nó theo fast retransmit hoặc RTO. Một bản bắt gói chỉ ở sender đôi khi không thể xác định segment bị mất trên đường đi hay chỉ bị trễ; bắt gói ở cả hai đầu giúp phân biệt tốt hơn.

## 6. SACK bổ sung thông tin về các vùng đã nhận

Cumulative ACK chỉ cho biết byte đầu tiên còn thiếu. Khi có nhiều gap, ACK tích lũy không mô tả đầy đủ những vùng dữ liệu receiver đã có. **Selective Acknowledgment (SACK)** bổ sung thông tin về các khối byte đã nhận ngoài dải liên tục được xác nhận.

Để dùng SACK, hai đầu quảng bá khả năng SACK bằng option `SACK Permitted` trong SYN. Sau khi thương lượng, receiver có thể đưa các SACK block vào TCP ACK. Mỗi block chỉ ra một vùng byte đã nhận; biên trái là byte đầu tiên trong block, biên phải là byte ngay sau byte cuối cùng.

Ví dụ receiver đang chờ byte 1000 nhưng đã nhận các vùng `[1500, 2000)` và `[2500, 3000)`:

| Thông tin | Giá trị |
|---|---|
| Cumulative ACK | `1000` |
| SACK block 1 | `[1500, 2000)` |
| SACK block 2 | `[2500, 3000)` |
| Các gap còn thiếu | `[1000, 1500)` và `[2000, 2500)` |

Sender có thể dùng SACK block để tránh truyền lại những vùng receiver đã nhận, tập trung vào các gap còn thiếu. SACK đặc biệt hữu ích khi nhiều segment bị mất trong cùng một cửa sổ truyền. Tuy nhiên, SACK là thông tin bổ sung; cumulative ACK vẫn là cơ sở để xác định phần luồng byte đã được nhận liên tục.

SACK block có thể thay đổi giữa các ACK và bị giới hạn bởi không gian TCP option. Nếu receiver loại bỏ dữ liệu out-of-order do hết bộ đệm, thông tin SACK cũng có thể khác với tình huống giữ lại đầy đủ các vùng đã nhận.

## 7. Quan sát Duplicate ACK và gap trong Wireshark

Khi phân tích, hãy bắt đầu từ một TCP stream cụ thể. Dùng `Follow TCP Stream` để xem hai chiều, rồi kiểm tra các trường sequence number, acknowledgment number, payload length và TCP option. Các display filter sau thường hữu ích:

| Display filter | Mục đích |
|---|---|
| `tcp.analysis.duplicate_ack` | Tìm ACK được Wireshark nhận diện là duplicate ACK |
| `tcp.analysis.out_of_order` | Tìm segment đến sai thứ tự theo phân tích của Wireshark |
| `tcp.analysis.retransmission` | Tìm segment được nhận diện là truyền lại |
| `tcp.analysis.fast_retransmission` | Tìm retransmission được nhận diện là fast retransmission |
| `tcp.options.sack_le` | Tìm trường biên phải của SACK block |
| `tcp.stream eq 0` | Giới hạn vào một stream (thay `0` bằng số stream cần xem) |

Các nhãn `tcp.analysis.*` là kết quả suy luận của Wireshark dựa trên packet capture và thứ tự packet được ghi nhận. Chúng không phải cờ được truyền trực tiếp trong TCP header. Nếu bắt gói bị thiếu packet, capture bị đảo thứ tự hoặc có offload ở máy bắt, công cụ có thể gắn nhãn gây hiểu nhầm.

### Quy trình đọc một chuỗi Duplicate ACK

1. Xác định segment đầu tiên tạo ra gap bằng sequence number và payload length.
2. Ghi ACK number lặp lại; đó là byte đầu tiên receiver đang chờ.
3. Xem các segment sau có sequence number lớn hơn ACK number và có được receiver giữ lại hay không.
4. Kiểm tra số lượng Duplicate ACK và thời điểm sender truyền lại segment còn thiếu.
5. Xem ACK sau retransmission có tiến lên qua gap hay không.
6. Kiểm tra SACK block nếu có để biết những vùng dữ liệu nào đã đến trước khi gap được lấp.

Đừng chỉ đếm nhãn Dup ACK. Cần đối chiếu byte range, hướng truyền và thời gian giữa các packet. ACK lặp có thể đến từ reordering; retransmission có thể do RTO thay vì fast retransmit; một segment bị truyền lại cũng có thể là retransmission giả do ACK bị trễ.

## 8. Chẩn đoán từ dòng lệnh

Trên Linux, `tcpdump` có thể ghi lại toàn bộ luồng TCP đến một endpoint để phân tích sau:

```bash
sudo tcpdump -nn -i any -s 0 -w tcp-stream.pcap 'host 198.51.100.20 and tcp port 443'
```

Thay địa chỉ và cổng ví dụ bằng endpoint thực tế. `-s 0` yêu cầu chụp toàn bộ packet thay vì chỉ một phần đầu packet; `-w` lưu capture để mở trong Wireshark. Cần bắt đầu trước khi sự cố xảy ra để không bỏ lỡ segment tạo gap và các ACK đầu tiên.

Có thể xem thống kê TCP tổng thể trên Linux bằng:

```bash
nstat -az | grep -E 'TcpRetransSegs|TcpInSegs|TcpOutSegs'
netstat -s | grep -i retrans
```

Các bộ đếm này cung cấp bối cảnh về retransmission ở cấp máy, nhưng không xác định được một kết nối cụ thể hoặc chứng minh nguyên nhân là mất gói. Hãy kết hợp với packet capture theo từng stream, log ứng dụng và số liệu giao diện mạng.

Trên Windows, có thể xem thống kê TCP tổng thể bằng:

```powershell
Get-NetTCPStatistics
netstat -s -p tcp
```

Các bộ đếm retransmission là chỉ báo tổng quan. Để tìm đúng gap và Duplicate ACK của một kết nối, hãy bắt gói bằng Wireshark/Npcap hoặc công cụ capture phù hợp, rồi lọc theo địa chỉ, cổng và TCP stream.

## 9. Ví dụ phân tích ba tình huống

### Tình huống A: mất segment và fast retransmit

Receiver nhận ba segment phía sau cùng gap, phát ra ít nhất ba Dup ACK với ACK number không đổi. Sender nhận đủ ngưỡng Dup ACK của thuật toán đang dùng và retransmit segment đầu tiên chưa được xác nhận. Khi segment đến, cumulative ACK tiến qua các byte đã được giữ trong bộ đệm. Đây là mẫu điển hình của fast retransmit.

### Tình huống B: packet reordering

Segment có sequence number cao hơn đến trước, tạo ra ACK lặp. Segment bị đảo thứ tự đến ngay sau đó và lấp gap trước khi sender retransmit. ACK tiến lên bình thường. Nếu chỉ nhìn thấy Dup ACK mà không theo dõi thời gian và retransmission, có thể kết luận nhầm rằng mạng làm mất packet.

### Tình huống C: mất nhiều segment

Receiver có thể giữ nhiều vùng dữ liệu nằm sau nhiều gap. Cumulative ACK vẫn đứng tại byte đầu tiên còn thiếu; SACK block cho biết các vùng đã nhận. Sender dùng thông tin SACK để chọn dữ liệu cần truyền lại. Nếu không có SACK, sender có ít thông tin hơn và có thể cần nhiều vòng ACK/retransmission để phục hồi.

## 10. Những hiểu lầm cần tránh

**“Duplicate ACK có nghĩa chắc chắn packet đã mất.”** Không đúng. Reordering hoặc segment trùng cũng có thể tạo ACK lặp. Cần xem liệu gap có được lấp mà không cần retransmission hay không.

**“ACK number xác nhận packet có số đó.”** Không đúng. ACK number xác nhận byte kế tiếp mà receiver đang chờ; nó xác nhận các byte liên tục trước số đó.

**“Ba Duplicate ACK là quy tắc bắt buộc của mọi TCP.”** Không đúng. Đây là ngưỡng fast retransmit kinh điển. Thuật toán TCP hiện đại có thể dùng thêm SACK, RACK, timer và các tín hiệu khác.

**“Receiver gửi ACK lặp nghĩa là nó bỏ dữ liệu đến sai thứ tự.”** Không nhất thiết. TCP thường đệm các segment out-of-order để chờ gap được lấp, nhưng hành vi còn phụ thuộc bộ đệm và triển khai.

**“SACK thay thế cumulative ACK.”** Không đúng. SACK bổ sung các khối dữ liệu đã nhận; cumulative ACK vẫn xác định phần luồng liên tục đã được xác nhận.

**“Wireshark đánh dấu Duplicate ACK nghĩa là header có cờ Dup ACK.”** Không đúng. TCP không có cờ Dup ACK riêng. Đây là nhãn phân tích do Wireshark suy ra từ ACK number và thứ tự packet.

## 11. Cách kết luận từ một bản bắt gói

Khi thấy Duplicate ACK, hãy xác định ACK number đang giữ ở byte nào, segment nào đã đến sau gap và liệu segment còn thiếu có xuất hiện dưới dạng retransmission hay không. Nếu gap tự được lấp bởi segment đến trễ, khả năng cao là reordering. Nếu sender truyền lại sau một chuỗi Dup ACK, đó có thể là fast retransmit; nếu truyền lại sau một khoảng timeout, đó có thể là RTO-based retransmission.

Sử dụng SACK block để hiểu các vùng dữ liệu đã đến, và so sánh capture ở sender với receiver để biết packet bị mất ở chiều nào. Cuối cùng, kết hợp thông tin TCP với bộ đếm retransmission, tình trạng giao diện mạng, firewall/NAT và log ứng dụng. Duplicate ACK là một tín hiệu chẩn đoán hữu ích; chỉ khi đặt nó trong chuỗi sequence number, ACK và thời gian, ta mới xác định được khoảng trống dữ liệu phản ánh mất gói, đảo thứ tự hay một hiện tượng khác.
