# Sequence Number và Acknowledgment Number

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích Sequence Number đánh số byte trong luồng TCP như thế nào.
- Xác định ý nghĩa của Initial Sequence Number (ISN) và cách SYN, FIN sử dụng không gian số thứ tự.
- Diễn giải Acknowledgment Number như vị trí byte tiếp theo mà bên nhận đang chờ.
- Tính sequence và acknowledgment number trong một trao đổi TCP đơn giản.
- Phân biệt ACK tích lũy với thông tin SACK khi dữ liệu đến sai thứ tự.
- Dùng các trường `tcp.seq`, `tcp.ack` và dấu hiệu retransmission trong Wireshark để phân tích kết nối.

## 1. Vì sao TCP cần Sequence Number và Acknowledgment Number?

TCP cung cấp một luồng byte có thứ tự giữa hai ứng dụng. IP có thể làm gói tin bị mất, đến sai thứ tự hoặc bị truyền lặp; vì vậy TCP cần cách xác định byte nào đã được gửi, byte nào đã nhận và byte nào còn thiếu.

Hai trường 32 bit trong header TCP thực hiện vai trò này:

| Trường | Độ dài | Ý nghĩa |
|---|---:|---|
| Sequence Number | 32 bit | Số thứ tự của byte đầu tiên trong phần dữ liệu của segment; khi segment mang SYN, số này xác định vị trí SYN trong không gian số thứ tự. |
| Acknowledgment Number | 32 bit | Khi cờ ACK được bật, cho biết số thứ tự của byte tiếp theo mà bên gửi ACK đang mong đợi từ đầu kia. |

TCP đánh số **byte**, không đánh số segment hay gói IP. Nếu một segment mang 500 byte dữ liệu, vùng số thứ tự mà dữ liệu đó chiếm sẽ dài 500 số liên tiếp. Nhờ vậy, TCP có thể ghép dữ liệu đến từ nhiều segment thành một luồng byte liên tục, ngay cả khi các segment đến không đúng thứ tự.

Sequence Number và Acknowledgment Number được tính độc lập theo từng chiều. Máy khách có không gian số thứ tự riêng; máy chủ cũng có không gian số thứ tự riêng. ACK của máy khách xác nhận dữ liệu do máy chủ gửi, còn ACK của máy chủ xác nhận dữ liệu do máy khách gửi.

## 2. Initial Sequence Number và cách đánh số byte

Khi thiết lập một kết nối TCP, mỗi đầu chọn một **Initial Sequence Number (ISN)** cho chiều gửi của mình. ISN là điểm bắt đầu của không gian số thứ tự cho kết nối đó. Hai đầu không cần chọn cùng một giá trị.

ISN được chọn theo cơ chế nhằm giảm khả năng các segment cũ từ kết nối trước bị nhầm là dữ liệu của kết nối mới. Vì vậy, khi bắt gói thực tế, sequence number thường không bắt đầu từ 0 hoặc 1.

Giả sử máy khách chọn ISN là 1000. SYN đầu tiên của máy khách có Sequence Number bằng 1000. SYN chiếm một vị trí trong không gian số thứ tự, nên byte dữ liệu đầu tiên gửi sau khi kết nối được thiết lập sẽ có Sequence Number là 1001.

Ví dụ, nếu máy khách gửi 300 byte dữ liệu bắt đầu tại Sequence Number 1001, vùng byte được mang trong segment là từ 1001 đến 1300. Số thứ tự tiếp theo là 1301.

~~~mermaid
flowchart LR
    A[SYN: Seq = 1000] --> B[Dữ liệu: Seq = 1001]
    B --> C[300 byte: 1001 đến 1300]
    C --> D[Byte tiếp theo: 1301]
~~~

Sequence Number trong header của một segment có payload là số thứ tự của byte đầu tiên trong payload đó. Nếu segment không mang dữ liệu, cần xem các cờ điều khiển: SYN và FIN vẫn tiêu thụ một số thứ tự dù chúng không phải byte dữ liệu ứng dụng.

## 3. Acknowledgment Number xác nhận điều gì?

Khi cờ **ACK** được bật, Acknowledgment Number cho biết byte tiếp theo mà bên nhận đang chờ. Đây là ACK tích lũy: giá trị `N` xác nhận rằng bên nhận đã nhận liên tục mọi byte có số thứ tự nhỏ hơn `N` trong luồng tương ứng.

Ví dụ, nếu máy khách gửi các byte từ 1001 đến 1300 và máy chủ nhận đủ, máy chủ gửi ACK với Acknowledgment Number bằng 1301. Giá trị này có nghĩa là máy chủ đã nhận đến byte 1300 và đang chờ byte 1301.

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: Data, Seq = 1001, Length = 300
    S-->>C: ACK = 1301
    Note over C,S: Máy chủ đã nhận liên tục đến byte 1300
~~~

ACK không có nghĩa là ứng dụng phía nhận đã đọc hoặc xử lý dữ liệu. Nó xác nhận dữ liệu đã được TCP phía nhận tiếp nhận theo thứ tự của luồng. Ứng dụng có thể đọc dữ liệu sau đó, và TCP vẫn có thể xác nhận dữ liệu trước khi ứng dụng gọi hàm đọc.

Trường Acknowledgment Number chỉ có ý nghĩa xác nhận khi cờ ACK được bật. Trong SYN đầu tiên, cờ ACK không được bật nên không có xác nhận hợp lệ từ đầu kia. Trong SYN-ACK, cờ ACK được bật và Acknowledgment Number xác nhận SYN của máy khách.

## 4. Tính số thứ tự trong three-way handshake

Giả sử:

- Máy khách chọn ISN là 1000.
- Máy chủ chọn ISN là 5000.

Trao đổi bắt tay ba bước sẽ có các giá trị sau:

| Bước | Hướng | Cờ | Sequence Number | Acknowledgment Number |
|---|---|---|---:|---:|
| 1 | Máy khách → Máy chủ | SYN | 1000 | Không có ACK hợp lệ |
| 2 | Máy chủ → Máy khách | SYN, ACK | 5000 | 1001 |
| 3 | Máy khách → Máy chủ | ACK | 1001 | 5001 |

Diễn giải:

1. Máy khách gửi SYN với `Seq = 1000`. SYN tiêu thụ một số thứ tự.
2. Máy chủ phản hồi SYN-ACK với `Seq = 5000` và `Ack = 1001`. Máy chủ xác nhận SYN của máy khách và quảng bá ISN của chính nó.
3. Máy khách gửi ACK với `Seq = 1001` và `Ack = 5001`. Máy khách xác nhận SYN của máy chủ.

Sau bắt tay, hai chiều có thể gửi dữ liệu độc lập. Byte dữ liệu đầu tiên từ máy khách bắt đầu ở 1001; byte dữ liệu đầu tiên từ máy chủ bắt đầu ở 5001.

~~~mermaid
sequenceDiagram
    participant C as Máy khách (ISN 1000)
    participant S as Máy chủ (ISN 5000)
    C->>S: SYN, Seq = 1000
    S->>C: SYN-ACK, Seq = 5000, Ack = 1001
    C->>S: ACK, Seq = 1001, Ack = 5001
    Note over C,S: Dữ liệu đầu tiên: C gửi từ 1001; S gửi từ 5001
~~~

## 5. Cách tính ACK khi truyền dữ liệu

Giả sử sau bắt tay, máy khách gửi ba segment liên tiếp:

| Segment | Sequence Number | Payload Length | Byte được mang |
|---|---:|---:|---|
| A | 1001 | 400 | 1001–1400 |
| B | 1401 | 300 | 1401–1700 |
| C | 1701 | 200 | 1701–1900 |

Nếu máy chủ nhận đủ cả ba segment theo thứ tự, ACK tích lũy sẽ là 1901. Nếu máy chủ mới nhận A và B, ACK sẽ là 1701 vì byte tiếp theo nó đang chờ là 1701.

Quy tắc tính nhanh:

`ACK tiếp theo = Sequence Number đầu tiên chưa được nhận liên tục`

Với một segment dữ liệu đơn lẻ được nhận đầy đủ và bắt đầu tại `Seq = S`, có `L` byte payload, ACK tích lũy mới sẽ là `S + L` nếu toàn bộ byte trước đó đã được nhận liên tục. Khi tính toán, phải tính cả các byte trước đó còn thiếu; không thể chỉ lấy segment mới nhất cộng độ dài nếu luồng đang có khoảng trống.

ACK có thể xác nhận nhiều segment cùng lúc. Ví dụ, nếu máy nhận xử lý ba segment liên tiếp trước khi gửi ACK, nó có thể gửi một ACK duy nhất cho toàn bộ vùng byte đã nhận. Đây là lý do số lượng ACK quan sát được không nhất thiết bằng số lượng segment.

## 6. Dữ liệu đến sai thứ tự và ACK lặp

IP có thể khiến các segment đến sai thứ tự. TCP giữ dữ liệu đến ngoài thứ tự trong bộ đệm và chỉ cung cấp cho ứng dụng luồng byte theo đúng thứ tự.

Giả sử máy nhận đang chờ byte 1501. Segment tiếp theo mang byte 2001–2500 đến trước, trong khi vùng 1501–2000 chưa đến. Máy nhận vẫn gửi ACK 1501 vì đó là byte đầu tiên còn thiếu trong luồng liên tục. Khi các segment ngoài thứ tự tiếp tục đến, máy nhận có thể gửi nhiều ACK có cùng giá trị; các ACK này thường được gọi là **duplicate ACK**.

~~~mermaid
sequenceDiagram
    participant S as Bên gửi
    participant R as Bên nhận
    S->>R: Seq 1001, Length 500 (đến đủ)
    R-->>S: ACK 1501
    S-xR: Seq 2001, Length 500 (vùng 1501–2000 còn thiếu)
    S->>R: Seq 2501, Length 500 (đến ngoài thứ tự)
    R-->>S: ACK 1501 (duplicate ACK)
    Note over R: Vẫn chờ byte 1501 để nối liền luồng
~~~

Các duplicate ACK có thể giúp bên gửi nhận ra một vùng dữ liệu bị thiếu. Trong một số điều kiện, TCP dùng chúng để kích hoạt **fast retransmit**, truyền lại segment bị nghi ngờ mất mà không cần chờ hết retransmission timeout. Cách kích hoạt cụ thể phụ thuộc thuật toán TCP và các cơ chế được hai đầu hỗ trợ.

### Selective Acknowledgment (SACK)

ACK tích lũy chỉ chỉ ra byte tiếp theo còn thiếu trong luồng liên tục. Nó không tự mô tả tất cả các vùng dữ liệu ngoài thứ tự mà bên nhận đã có. TCP có thể dùng tùy chọn **SACK** để bên nhận thông báo thêm các khối byte đã nhận được ngoài vùng liên tục.

Ví dụ, bên nhận đang chờ byte 1501 nhưng đã nhận vùng 2001–3000. ACK tích lũy vẫn là 1501; tùy chọn SACK có thể báo rằng vùng 2001–3000 đã đến. Bên gửi nhờ vậy có thể ưu tiên truyền lại vùng còn thiếu thay vì gửi lại mọi dữ liệu sau đó.

SACK bổ sung thông tin về các khối đã nhận, nhưng không thay thế ý nghĩa của Acknowledgment Number tích lũy. SACK cũng cần được hai đầu thương lượng hỗ trợ qua tùy chọn TCP trong quá trình bắt tay.

## 7. SYN và FIN cũng tiêu thụ số thứ tự

Sequence Number không chỉ đếm payload. Hai cờ điều khiển quan trọng là SYN và FIN cũng chiếm một vị trí trong không gian số thứ tự:

- **SYN** tiêu thụ một số thứ tự để đánh dấu việc bắt đầu kết nối.
- **FIN** tiêu thụ một số thứ tự để đánh dấu kết thúc chiều gửi của luồng byte.
- Segment chỉ mang ACK và không có payload thường không làm tăng Sequence Number của bên gửi.

Ví dụ, nếu một bên đã gửi 300 byte dữ liệu bắt đầu ở Seq 1001, byte tiếp theo là 1301. Nếu bên đó gửi FIN ở Seq 1301, đầu kia xác nhận FIN bằng ACK 1302. Nếu FIN được gửi sau một vùng dữ liệu khác, phải cộng toàn bộ byte dữ liệu đã gửi trước FIN rồi mới tính vị trí FIN.

FIN đóng một chiều luồng; đầu kia vẫn có thể gửi dữ liệu theo chiều ngược lại cho đến khi chiều đó cũng được đóng. Vì vậy, đóng TCP có thể diễn ra theo từng chiều thay vì kết thúc cả hai chiều cùng lúc.

## 8. Số thứ tự quay vòng

Sequence Number và Acknowledgment Number là các số nguyên không dấu 32 bit. Không gian số thứ tự có 4.294.967.296 giá trị (2 mũ 32). Khi byte được gửi vượt qua giá trị lớn nhất, số thứ tự quay vòng về 0 theo modulo 2 mũ 32.

Ví dụ, sau số thứ tự `4,294,967,295`, số tiếp theo sẽ là `0`. Điều này không có nghĩa dữ liệu cũ bị nhầm với dữ liệu mới: TCP sử dụng phép so sánh số thứ tự theo số học modulo và giới hạn cửa sổ truyền để phân biệt vùng dữ liệu đang hoạt động. Các cơ chế quản lý kết nối cũng giúp giảm nguy cơ segment cũ tồn tại quá lâu gây nhầm lẫn.

Khi xem trace, Wireshark có thể hiển thị số thứ tự tương đối bắt đầu từ 0 hoặc 1 để người đọc dễ theo dõi. Giá trị hiển thị tương đối không nhất thiết là ISN thực trong header. Có thể bật hoặc tắt tùy chọn relative sequence numbers trong phần thiết lập giao thức TCP của Wireshark để đối chiếu.

## 9. Đọc Sequence và ACK trong Wireshark

Trong Wireshark, chọn một gói TCP và mở phần **Transmission Control Protocol** để xem:

- Sequence Number: số thứ tự của byte đầu tiên trong segment, hoặc vị trí SYN/FIN nếu cờ đó được bật.
- Acknowledgment Number: byte tiếp theo mà bên gửi gói đang chờ từ đầu kia, khi ACK flag được bật.
- TCP segment Len: số byte payload TCP trong segment.
- Flags: xác định SYN, ACK, FIN và các cờ TCP khác.

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp` | Hiển thị các gói TCP. |
| `tcp.flags.syn == 1` | Tìm segment có cờ SYN. |
| `tcp.seq == 1001` | Tìm segment có Sequence Number bằng 1001. |
| `tcp.ack == 1301` | Tìm segment có Acknowledgment Number bằng 1301. |
| `tcp.analysis.duplicate_ack` | Tìm các duplicate ACK được Wireshark nhận diện. |
| `tcp.analysis.retransmission` | Tìm các segment được nhận diện là retransmission. |
| `tcp.stream == 0` | Lọc một TCP stream cụ thể theo chỉ số trong capture. |

Khi phân tích một kết nối:

1. Tìm SYN đầu tiên để xác định ISN của máy khởi tạo.
2. Tìm SYN-ACK và kiểm tra ACK có bằng ISN của máy khởi tạo cộng 1 hay không.
3. Kiểm tra ACK cuối của bắt tay để xác nhận SYN từ máy chủ đã được xác nhận.
4. Với segment có payload, đối chiếu Sequence Number và TCP segment Len để tính vùng byte được gửi.
5. So sánh ACK của chiều ngược lại với byte tiếp theo còn thiếu; nếu ACK lặp, kiểm tra các segment ngoài thứ tự và retransmission.
6. Nếu SACK được dùng, đọc các khối SACK để biết vùng nào đã đến dù ACK tích lũy chưa tiến lên.

Không nên kết luận mất gói chỉ từ một duplicate ACK hoặc một nhãn retransmission đơn lẻ. Capture có thể bị thiếu gói do vị trí bắt, mất gói trên máy phân tích hoặc offload của card mạng. Hãy xem toàn bộ stream và đối chiếu với bản bắt ở đầu kia nếu có thể.

## 10. Những nhầm lẫn thường gặp

- **“Sequence Number là số thứ tự của segment.”** Nó đánh số byte trong luồng; một segment có thể mang nhiều byte và chiếm một khoảng số thứ tự.
- **“ACK 1301 nghĩa là chỉ xác nhận byte 1301.”** ACK 1301 xác nhận liên tục mọi byte trước 1301 và cho biết byte 1301 là byte tiếp theo đang chờ.
- **“Hai chiều TCP dùng chung một bộ số thứ tự.”** Mỗi chiều có ISN và không gian số thứ tự riêng.
- **“SYN và FIN không có dữ liệu nên không ảnh hưởng Sequence Number.”** Mỗi cờ này tiêu thụ một số thứ tự.
- **“ACK đồng nghĩa ứng dụng đã xử lý dữ liệu.”** ACK xác nhận TCP phía nhận đã tiếp nhận byte vào luồng; nó không xác nhận logic nghiệp vụ của ứng dụng đã hoàn thành.
- **“Duplicate ACK luôn chứng minh segment bị mất.”** Nó có thể báo hiệu dữ liệu đến sai thứ tự hoặc có khoảng trống; cần xem các gói liên quan trước khi kết luận.

## Ghi nhớ

TCP đánh số từng byte bằng Sequence Number 32 bit. Mỗi chiều kết nối có ISN riêng; SYN và FIN đều tiêu thụ một số thứ tự. Khi cờ ACK được bật, Acknowledgment Number là byte tiếp theo mà bên nhận đang chờ, vì vậy ACK mang tính tích lũy. Khi dữ liệu đến sai thứ tự, ACK có thể lặp lại; SACK bổ sung thông tin về các khối đã nhận ngoài thứ tự. Hiểu hai trường này giúp đọc handshake, tính vùng byte, nhận diện dữ liệu thiếu và phân tích retransmission trong Wireshark.
