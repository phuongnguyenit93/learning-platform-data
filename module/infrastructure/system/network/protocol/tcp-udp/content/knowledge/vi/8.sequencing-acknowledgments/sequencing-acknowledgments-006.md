# Nhận đoạn đến sai thứ tự và ghép lại luồng

TCP truyền dữ liệu dưới dạng một luồng byte có thứ tự. Trên đường mạng, các TCP segment có thể đến máy nhận muộn, đến sai thứ tự hoặc bị lặp lại. TCP phải nhận diện vị trí byte của từng segment, giữ tạm dữ liệu đến trước nhưng nằm sau một khoảng trống, rồi ghép dữ liệu thành luồng liên tục trước khi giao cho ứng dụng.

Cơ chế này dựa trên **Sequence Number**, **Acknowledgment Number (ACK)**, bộ đệm nhận và các tùy chọn như **Selective Acknowledgment (SACK)**. Nhờ đó, ứng dụng TCP đọc dữ liệu theo đúng thứ tự byte đã gửi, dù thứ tự segment quan sát trên mạng có thể khác. Đổi lại, khi một vùng byte còn thiếu, dữ liệu phía sau vùng đó có thể phải chờ, tạo ra hiện tượng head-of-line blocking trong một kết nối TCP.

Trong module NETWORK_PROTOCOL_TCP_UDP, cần nhớ TCP là giao thức hướng kết nối và cung cấp luồng byte tin cậy, còn UDP giao từng datagram độc lập. UDP không tự sắp xếp lại datagram; ứng dụng UDP phải tự thêm số thứ tự và cơ chế ghép nếu cần. Bài học này tập trung vào cách TCP nhận dữ liệu ngoài thứ tự và khôi phục luồng byte.

## 1. Vì sao segment có thể đến sai thứ tự?

TCP đánh số byte trong luồng, nhưng IP chuyển các packet độc lập. Mạng không cam kết packet đến theo đúng thứ tự gửi. Một số nguyên nhân thường gặp:

- **Đường đi khác nhau:** định tuyến nhiều đường, multipath hoặc cân bằng tải có thể khiến các packet đi qua các tuyến có độ trễ khác nhau.
- **Hàng đợi khác nhau:** các packet gặp mức xếp hàng và thời gian xử lý khác nhau tại router, switch hoặc thiết bị trung gian.
- **Truyền lại ở tầng liên kết:** một frame Wi-Fi bị lỗi có thể được truyền lại ở tầng liên kết, trong khi frame khác tiếp tục đến đích.
- **Thay đổi tuyến:** mạng thay đổi đường đi khi có sự cố hoặc hội tụ định tuyến.
- **Gói bị chậm:** một segment bị trì hoãn có thể đến sau các segment được gửi sau nó, dù không bị mất.
- **Truyền lại ở TCP:** segment gốc hoặc bản truyền lại có thể đến sau một số segment khác.

Ví dụ, bên gửi phát các byte theo thứ tự A, B, C, D. Nếu segment chứa B bị chậm nhưng C và D đến trước, máy nhận quan sát C, D trước B. Đây là **out-of-order delivery**. Hiện tượng này không nhất thiết có nghĩa B đã mất; B có thể chỉ đang đi chậm hơn.

## 2. Sequence Number định vị byte trong luồng

Sequence Number trong TCP header xác định số thứ tự của byte đầu tiên trong phần dữ liệu của segment. Nó không đánh số thứ tự segment theo kiểu 1, 2, 3; thay vào đó, nó đánh số vị trí byte trong luồng.

Giả sử một kết nối có dữ liệu bắt đầu từ sequence number 1000:

- Segment thứ nhất mang 500 byte, có Sequence Number 1000. Nó chứa các byte ở khoảng [1000, 1500).
- Segment tiếp theo mang 500 byte, có Sequence Number 1500. Nó chứa các byte ở khoảng [1500, 2000).
- Segment thứ ba mang 400 byte, có Sequence Number 2000. Nó chứa các byte ở khoảng [2000, 2400).

Ký hiệu khoảng nửa mở [a, b) nghĩa là gồm byte bắt đầu ở a và kết thúc ngay trước b. Vì vậy, segment có Sequence Number 1000 và độ dài payload 500 byte kết thúc tại ranh giới 1500; byte tiếp theo được chờ là 1500.

~~~text
Luồng byte theo sequence space:

1000                  1500                  2000          2400
 |---------------------|---------------------|--------------|
       500 byte               500 byte           400 byte
       segment 1              segment 2          segment 3
~~~

Sequence Number có độ rộng 32 bit và tăng theo modulo 2^32. Khi vượt qua giá trị lớn nhất, số thứ tự quay vòng về đầu không gian số. TCP sử dụng phép so sánh sequence number có xét modulo và cửa sổ hợp lệ, không thể chỉ so sánh như các số nguyên thông thường trong mọi trường hợp.

SYN và FIN cũng tiêu thụ một vị trí trong sequence space dù chúng không mang byte payload ứng dụng. Khi tính ranh giới dữ liệu, cần phân biệt sequence number của SYN/FIN với số byte payload trong segment.

## 3. ACK cộng dồn cho biết byte tiếp theo đang được chờ

Acknowledgment Number trong TCP thường xác nhận cộng dồn. Giá trị ACK chỉ ra **sequence number của byte tiếp theo mà bên nhận đang chờ**. Do đó, ACK bằng 1500 có nghĩa bên nhận đã nhận liên tục các byte trước 1500 trong luồng tương ứng.

Ví dụ:

| Dữ liệu đã nhận liên tục | ACK được gửi |
|---|---:|
| Byte 1000 đến 1499 | 1500 |
| Byte 1000 đến 1999 | 2000 |
| Byte 1000 đến 2399 | 2400 |

ACK cộng dồn rất hiệu quả khi dữ liệu đến đúng thứ tự. Một ACK có thể xác nhận nhiều segment đã nhận liên tục. Tuy nhiên, nếu có một khoảng trống, ACK thường vẫn giữ ở vị trí đầu tiên còn thiếu, ngay cả khi các byte phía sau đã đến và được lưu tạm.

ACK xác nhận rằng TCP ở đầu nhận đã tiếp nhận dữ liệu vào cơ chế nhận của nó theo quy tắc giao thức. Nó không chứng minh ứng dụng đã đọc, xử lý hay ghi dữ liệu xuống đĩa. Nếu nghiệp vụ cần xác nhận xử lý hoặc lưu bền vững, ứng dụng phải có phản hồi ở tầng ứng dụng.

## 4. TCP xử lý segment đến ngoài thứ tự như thế nào?

Khi nhận segment, TCP kiểm tra header, checksum, sequence number và cửa sổ nhận. Nếu payload nằm trong vùng sequence space được chấp nhận nhưng bắt đầu sau byte đang được chờ, TCP có thể lưu phần dữ liệu đó trong bộ đệm nhận ngoài thứ tự (out-of-order receive queue).

Giả sử bên nhận đang chờ byte 1500:

1. Segment [2000, 2500) đến trước. TCP giữ 500 byte này trong bộ đệm ngoài thứ tự vì khoảng [1500, 2000) vẫn thiếu.
2. ACK cộng dồn vẫn chỉ ra 1500, tức byte đầu tiên chưa nhận liên tục.
3. Segment [1500, 2000) đến sau. TCP lấp đầy khoảng trống.
4. TCP có thể ghép vùng [1500, 2000) với vùng [2000, 2500) đã lưu, rồi cập nhật ACK lên 2500.
5. Luồng byte liên tục đến 2500 trở nên sẵn sàng cho ứng dụng đọc.

~~~mermaid
flowchart TD
    A["Đang chờ byte 1500"] --> B["Nhận segment 2000-2500"]
    B --> C["Lưu dữ liệu ngoài thứ tự"]
    C --> D["ACK cộng dồn vẫn là 1500"]
    D --> E["Nhận segment 1500-2000"]
    E --> F["Lấp khoảng trống và ghép vùng liên tục"]
    F --> G["ACK tăng lên 2500"]
    G --> H["Giao luồng byte liên tục cho ứng dụng"]
~~~

Việc lưu dữ liệu ngoài thứ tự tiêu thụ bộ nhớ ở máy nhận. TCP chỉ chấp nhận dữ liệu phù hợp với cửa sổ nhận; dữ liệu nằm ngoài cửa sổ có thể bị loại bỏ và phải được gửi lại sau khi cửa sổ thay đổi hoặc dữ liệu thiếu được xử lý.

TCP không giao các byte nằm sau khoảng trống cho ứng dụng như thể chúng đã liên tục. Ứng dụng có thể đọc phần byte liên tục hiện có trước điểm thiếu, nhưng không thể đọc vượt qua khoảng trống để lấy những byte phía sau. Khi khoảng trống được lấp đầy, phần dữ liệu đã đệm có thể trở nên liên tục và được giao tiếp.

## 5. Ví dụ đầy đủ: segment thứ hai đến trước segment thứ nhất

Giả sử máy gửi phát ba segment liên tiếp:

| Segment | Sequence Number | Payload length | Khoảng byte |
|---|---:|---:|---|
| A | 1000 | 500 | [1000, 1500) |
| B | 1500 | 500 | [1500, 2000) |
| C | 2000 | 400 | [2000, 2400) |

Máy nhận quan sát thứ tự đến là A, C, B:

| Sự kiện | Dữ liệu liên tục đã có | Dữ liệu ngoài thứ tự đang giữ | ACK cộng dồn |
|---|---|---|---:|
| Nhận A | [1000, 1500) | Không có | 1500 |
| Nhận C | [1000, 1500) | [2000, 2400) | 1500 |
| Nhận B | [1000, 2400) | Không còn khoảng trống | 2400 |

~~~text
Sau khi nhận A:
1000 [ AAAAA ] 1500
ACK = 1500

Sau khi nhận C trước B:
1000 [ AAAAA ] 1500 [ thiếu B ] 2000 [ CCCC ] 2400
ACK = 1500

Sau khi B đến:
1000 [ AAAAA ][ BBBBB ][ CCCC ] 2400
ACK = 2400
~~~

Ví dụ này cho thấy ACK cộng dồn không nhảy qua khoảng trống. Dù C đã đến, bên nhận vẫn chờ byte 1500 vì chưa có B. Sau khi B đến, dữ liệu đã nhận có thể được ghép thành một vùng liên tục.

## 6. Duplicate ACK và phát hiện khoảng trống

Khi một segment đến ngoài thứ tự, bên nhận có thể gửi ACK lặp lại cùng một Acknowledgment Number để báo rằng vẫn đang chờ byte đầu tiên còn thiếu. Các ACK lặp này thường được gọi là **duplicate ACKs**.

Ví dụ, bên nhận đang chờ 1500 nhưng nhận được segment bắt đầu ở 2000. ACK vẫn là 1500. Nếu sau đó nhận thêm segment bắt đầu ở 2500, ACK cộng dồn vẫn là 1500. Bên gửi nhận được nhiều ACK cùng giá trị và có thể suy luận rằng dữ liệu bắt đầu tại 1500 đang bị thiếu hoặc chậm.

Trong TCP truyền thống, **fast retransmit** thường được kích hoạt sau khi bên gửi nhận ba duplicate ACK phù hợp. Bên gửi truyền lại segment bị nghi ngờ mất mà không cần chờ retransmission timeout (RTO). Cơ chế này giúp phục hồi nhanh khi các segment phía sau vẫn tiếp tục đến và tạo đủ ACK lặp.

Tuy nhiên, duplicate ACK không chứng minh chắc chắn một segment đã mất. Một gói có thể chỉ bị đảo thứ tự và đến muộn. Nếu truyền lại quá sớm, bên gửi có thể phát thêm một bản sao dù segment gốc vẫn đang trên đường đi. Các thuật toán TCP hiện đại kết hợp ACK, SACK, thời gian và thông tin RTT để phân biệt mất gói với đảo thứ tự tốt hơn.

Không phải mọi ACK có cùng số ACK đều nhất thiết là duplicate ACK theo định nghĩa thuật toán. Việc phân loại còn xét các điều kiện như payload, cờ và cửa sổ nhận. Khi phân tích capture, nên dùng nhãn phân tích của công cụ cùng ngữ cảnh luồng thay vì chỉ đếm các dòng ACK giống nhau.

## 7. SACK cho biết những vùng dữ liệu đã nhận

ACK cộng dồn chỉ cho biết byte liên tục tiếp theo đang được chờ. Khi có nhiều khoảng trống, bên gửi sẽ khó biết chính xác những vùng nào phía nhận đã có. **Selective Acknowledgment (SACK)** bổ sung thông tin về các khối byte đã nhận ngoài khoảng liên tục được ACK.

Hai đầu TCP thương lượng khả năng dùng SACK thông qua tùy chọn SACK Permitted trong quá trình bắt tay. Khi được hỗ trợ, bên nhận có thể đưa các SACK block vào TCP options để báo những khoảng sequence space đã nhận thành công.

Ví dụ, bên nhận đã có vùng liên tục đến 1500, đồng thời nhận các vùng [2000, 2500) và [3000, 3500). ACK cộng dồn vẫn là 1500, nhưng SACK có thể báo các block phía sau:

~~~text
Cumulative ACK = 1500
SACK block 1   = [2000, 2500)
SACK block 2   = [3000, 3500)
~~~

Nhờ đó, bên gửi biết rằng các vùng đã được nhận và có thể tập trung truyền lại các khoảng còn thiếu, chẳng hạn [1500, 2000) và [2500, 3000), thay vì gửi lại toàn bộ dữ liệu sau ACK.

SACK không thay thế ACK cộng dồn. ACK vẫn cho biết điểm liên tục tiếp theo; SACK chỉ bổ sung thông tin về các block nhận được ngoài điểm đó. Bên gửi vẫn cần lưu thông tin truyền và xử lý các trường hợp SACK block bị lặp, thay đổi hoặc cần xác minh theo quy tắc TCP.

### SACK giúp gì khi có nhiều khoảng trống?

Không có SACK, nhiều duplicate ACK chỉ cho thấy điểm đầu tiên đang thiếu. Nếu dữ liệu đến ngoài thứ tự theo nhiều cụm, bên gửi khó xác định toàn bộ vùng đã có. Có SACK, bên gửi có thể xây dựng bản đồ các byte đã nhận và chỉ truyền lại những vùng cần thiết.

SACK đặc biệt hữu ích trên đường truyền có băng thông cao hoặc độ trễ lớn, nơi nhiều segment có thể đang trên đường đi cùng lúc. Khi một vài segment bị mất, các segment còn lại vẫn có thể đến và được báo qua SACK. Cơ chế này giảm truyền lại không cần thiết và giúp phục hồi hiệu quả hơn.

## 8. Khi segment bị mất thay vì chỉ đến muộn

Đảo thứ tự và mất gói có thể tạo dấu hiệu giống nhau lúc đầu: bên nhận thấy một khoảng trống trong sequence space. Khác biệt là segment bị đảo thứ tự có thể đến sau đó mà không cần truyền lại; segment bị mất cần được phục hồi từ bên gửi.

TCP có các cơ chế phát hiện và khôi phục:

- **Duplicate ACK / fast retransmit:** phát hiện một khoảng trống khi các segment phía sau tiếp tục đến.
- **SACK:** báo chính xác hơn những vùng byte đã đến ngoài thứ tự, giúp bên gửi chọn vùng cần truyền lại.
- **Retransmission timeout (RTO):** nếu không nhận được ACK phù hợp trong thời gian chờ được tính từ RTT và độ biến thiên RTT, bên gửi truyền lại dữ liệu chưa được xác nhận.
- **Các thuật toán phát hiện mất gói hiện đại:** một số triển khai dùng thông tin thời gian, ACK và SACK để nhận biết mất gói mà không phụ thuộc hoàn toàn vào ngưỡng duplicate ACK cố định.

Nếu segment bị mất và không có đủ segment phía sau để tạo duplicate ACK, fast retransmit có thể không được kích hoạt. Khi đó, RTO là cơ chế dự phòng quan trọng, nhưng chờ RTO thường làm tăng độ trễ đáng kể.

Sau khi dữ liệu bị thiếu được truyền lại và nhận thành công, TCP cập nhật ACK cộng dồn qua vùng dữ liệu đã đệm. Ứng dụng tiếp tục đọc luồng byte theo thứ tự. Ứng dụng không cần tự yêu cầu segment nào phải được gửi lại; đây là trách nhiệm của TCP.

## 9. Head-of-line blocking trong một luồng TCP

Vì TCP giao luồng byte theo thứ tự, dữ liệu phía sau một khoảng trống không thể vượt qua byte còn thiếu để đến ứng dụng. Hiện tượng này gọi là **head-of-line blocking (HOL blocking)**.

Ví dụ, ứng dụng gửi một thông điệp điều khiển nhỏ sau một khối dữ liệu lớn. Nếu segment chứa byte ở giữa khối dữ liệu lớn bị mất, các byte điều khiển được gửi sau nó vẫn nằm phía sau trong cùng luồng TCP. Dù segment điều khiển đã đến máy nhận, ứng dụng không thể đọc vượt qua khoảng trống trước đó.

~~~text
Thứ tự gửi:
[ dữ liệu A ][ dữ liệu B ][ lệnh C ]

Trên mạng:
[ dữ liệu A ] [ B bị mất ] [ lệnh C đã đến ]

Ứng dụng đọc:
[ dữ liệu A ] -> chờ B -> chưa thể đọc lệnh C
~~~

HOL blocking là hệ quả của bảo đảm thứ tự trong một luồng TCP. Nó có thể làm tăng độ trễ của ứng dụng nhạy thời gian thực, nhất là khi nhiều loại dữ liệu có mức ưu tiên khác nhau cùng dùng một kết nối.

Một số cách giảm ảnh hưởng:

- Tách loại dữ liệu có yêu cầu độ trễ khác nhau sang các kết nối TCP riêng, nếu chi phí tài nguyên và kiến trúc cho phép.
- Dùng giao thức có multiplexing ở tầng vận chuyển với khả năng phục hồi độc lập giữa các luồng, chẳng hạn QUIC.
- Thiết kế thông điệp nhỏ và giới hạn kích thước dữ liệu lớn để giảm thời gian một khoảng trống có thể chặn các byte phía sau.
- Dùng UDP cho dữ liệu có thể chấp nhận mất hoặc đảo thứ tự, nếu ứng dụng tự xử lý số thứ tự, thời hạn và phục hồi phù hợp.

HTTP/2 multiplex nhiều stream trên cùng một TCP connection, nhưng các stream vẫn chia sẻ một luồng byte TCP. Một segment TCP bị mất có thể chặn dữ liệu của nhiều stream phía sau cho đến khi được phục hồi. HTTP/3 dùng QUIC trên UDP; QUIC cung cấp các stream độc lập ở tầng giao thức và tránh việc mất dữ liệu của một stream luôn chặn giao dữ liệu của các stream khác. UDP cơ bản không tự cung cấp các cơ chế tin cậy và sắp thứ tự này.

## 10. Cửa sổ nhận và giới hạn bộ đệm ngoài thứ tự

TCP không thể giữ vô hạn dữ liệu đến ngoài thứ tự. Bên nhận quảng bá **Receive Window (rwnd)** để thông báo lượng dữ liệu mà nó sẵn sàng nhận thêm. Cửa sổ này dựa trên dung lượng bộ đệm nhận còn trống và được cập nhật qua trường Window trong TCP header, có thể mở rộng bằng Window Scale đã thương lượng.

Nếu một segment nằm ngoài cửa sổ nhận hợp lệ, TCP có thể loại bỏ nó. Bên gửi sẽ cần truyền lại khi dữ liệu nằm trong phạm vi có thể nhận hoặc khi cửa sổ được mở rộng. Cửa sổ nhận là cơ chế flow control để tránh làm tràn bộ đệm bên nhận.

Cần phân biệt:

- **Receive window (rwnd):** giới hạn do bên nhận quảng bá, phản ánh khả năng tiếp nhận của máy nhận.
- **Congestion window (cwnd):** giới hạn do bên gửi duy trì để điều khiển lượng dữ liệu đang bay trên mạng, nhằm tránh gây nghẽn.
- **Flight size:** lượng dữ liệu đã gửi nhưng chưa được xác nhận cộng dồn, theo cách tính của TCP sender.

Số dữ liệu đang bay bị giới hạn bởi các cơ chế điều khiển luồng và tắc nghẽn. Khi có mất gói, congestion control có thể giảm tốc độ gửi hoặc cửa sổ tắc nghẽn. Việc đệm dữ liệu ngoài thứ tự ở receiver không thay thế các cơ chế điều khiển này.

## 11. Dữ liệu trùng lặp và vùng byte chồng lấn

Một segment có thể được truyền lại sau khi bên gửi chưa nhận được ACK, dù bản gốc thực tế đã đến máy nhận. Khi cả bản gốc và bản truyền lại xuất hiện, TCP dùng Sequence Number để nhận diện vùng byte đã nhận.

Nếu một segment chứa các byte đã có, TCP không giao những byte đó lần thứ hai cho ứng dụng. Nếu segment mới chứa một phần byte cũ và một phần byte mới, TCP xử lý phần trùng và phần chưa nhận theo sequence space, cửa sổ nhận và quy tắc triển khai.

Ví dụ:

~~~text
Đã nhận:       [1000----------------1500)
Segment mới:          [1300----------------1800)

Vùng trùng:           [1300---1500)
Vùng byte mới:                     [1500---1800)
~~~

Ứng dụng vẫn nhận một luồng byte đúng thứ tự và không thấy byte 1300–1499 được giao hai lần. Tuy nhiên, packet capture có thể hiển thị hai segment có vùng sequence number chồng lấn. Điều đó không nhất thiết là lỗi ứng dụng; có thể là retransmission hoặc cách mạng làm các bản sao đến theo thứ tự khác nhau.

Khi phân tích segment chồng lấn, cần xét chiều truyền, sequence number, payload length, ACK, SACK và thời điểm. Không nên kết luận dữ liệu đã bị nhân đôi ở ứng dụng chỉ vì capture có hai segment chứa một phần byte giống nhau.

## 12. Đọc out-of-order và retransmission bằng Wireshark

Wireshark cung cấp các nhãn phân tích hữu ích để tìm dữ liệu đến sai thứ tự, ACK lặp và truyền lại. Một số display filter thường dùng:

~~~text
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.options.sack
~~~

Khi chọn một TCP segment, hãy xem:

1. Sequence Number và TCP segment length để xác định khoảng byte mà segment mang.
2. Acknowledgment Number để biết byte liên tục tiếp theo mà bên nhận đang chờ.
3. Các SACK block nếu có để nhận diện vùng đã nhận ngoài thứ tự.
4. Timestamp của segment và ACK để phân biệt gói đến muộn với gói bị truyền lại.
5. Các segment tiếp theo để xác định khoảng trống có được lấp đầy mà không cần retransmission hay không.

Các nhãn phân tích là suy luận dựa trên capture. Nếu bắt gói ở một máy đầu cuối, điểm capture có thể nằm trước hoặc sau các chức năng offload như GRO, GSO và TSO. Một segment lớn hoặc thứ tự quan sát khác thường có thể là hệ quả của điểm bắt gói, không nhất thiết là dạng packet thực tế trên dây.

### Ví dụ capture

Giả sử capture cho thấy:

~~~text
Sender -> Receiver  Seq=1000 Len=500
Sender -> Receiver  Seq=2000 Len=500
Receiver -> Sender  Ack=1500
Sender -> Receiver  Seq=2500 Len=500
Receiver -> Sender  Ack=1500
Sender -> Receiver  Seq=1500 Len=500 (retransmission)
Receiver -> Sender  Ack=3000
~~~

Diễn giải:

- Segment đầu tiên lấp vùng [1000, 1500), nên ACK là 1500.
- Segment [2000, 2500) đến khi vùng [1500, 2000) còn thiếu; receiver giữ dữ liệu ngoài thứ tự và ACK vẫn là 1500.
- Segment [2500, 3000) cũng đến phía sau khoảng trống; ACK cộng dồn tiếp tục là 1500.
- Sender truyền lại vùng [1500, 2000).
- Khi khoảng trống được lấp, receiver có thể ghép liên tục đến 3000 và gửi ACK 3000.

Trong một capture thực tế, SACK có thể xuất hiện để báo các block [2000, 2500) và [2500, 3000), giúp sender nhận ra những vùng đã đến.

## 13. Quan sát bằng tcpdump và công cụ hệ điều hành

Có thể bắt TCP traffic trên Linux bằng:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/tcp-order.pcap 'tcp'
~~~

Thay **eth0** bằng giao diện mạng phù hợp. Mở tệp PCAP bằng Wireshark để xem sequence number, ACK, SACK và các nhãn phân tích.

Để xem trạng thái và thông tin socket trên Linux:

~~~bash
ss -ti
~~~

Lệnh này có thể hiển thị thông tin TCP nội bộ như RTT, retransmission, congestion window và các thông số khác tùy kernel/iproute2. Dữ liệu cụ thể phụ thuộc phiên bản và quyền truy cập.

Khi điều tra, nên bắt gói ở cả máy gửi và máy nhận nếu có thể. Nếu segment xuất hiện ở máy gửi nhưng không có trong capture phía nhận, có thể đã mất trên đường đi hoặc bị loại ở một thiết bị trung gian. Nếu segment có ở cả hai capture nhưng ứng dụng vẫn bị chậm, hãy kiểm tra bộ đệm socket, scheduling, CPU và thời điểm ứng dụng đọc dữ liệu.

## 14. TCP và UDP xử lý thứ tự khác nhau

| Khía cạnh | TCP | UDP |
|---|---|---|
| Đơn vị dữ liệu | Luồng byte; segment được đánh số theo vị trí byte | Datagram độc lập; mỗi datagram giữ ranh giới riêng |
| Đến sai thứ tự | TCP giữ dữ liệu ngoài thứ tự và ghép lại trước khi giao luồng liên tục | UDP giao datagram theo thứ tự đến; không tự sắp xếp lại |
| ACK | ACK cộng dồn, có thể bổ sung SACK | Không có ACK ở tầng UDP |
| Truyền lại | TCP có cơ chế phát hiện mất và truyền lại | Ứng dụng tự xây dựng nếu cần |
| Tác động khoảng trống | Byte phía sau khoảng trống không thể được đọc vượt qua trong cùng luồng | Ứng dụng có thể xử lý datagram sau độc lập nếu thiết kế cho phép |
| Trách nhiệm ứng dụng | Thường không cần tự ghép segment TCP | Tự thêm số thứ tự, bộ đệm sắp xếp hoặc chính sách bỏ dữ liệu nếu cần |

UDP phù hợp với dữ liệu thời gian thực khi ứng dụng có thể bỏ qua datagram đến muộn hoặc thiếu, chẳng hạn âm thanh trực tiếp, trạng thái trò chơi và telemetry. Nếu ứng dụng cần thứ tự hoặc độ tin cậy, nó phải thêm sequence number, ACK, timeout, retry và giới hạn bộ đệm ở tầng ứng dụng. Khi dùng UDP, không nên mặc định rằng datagram đến đúng thứ tự chỉ vì chúng được gửi theo thứ tự.

## 15. Tình huống thực tế

### Tải tệp qua TCP

Một máy khách tải tệp lớn. Một segment giữa luồng bị mất, nhưng nhiều segment phía sau vẫn đến máy nhận. Receiver giữ dữ liệu ngoài thứ tự và tiếp tục báo ACK tại byte đầu tiên còn thiếu. SACK giúp sender biết những vùng nào đã đến; sender truyền lại phần thiếu. Khi vùng trống được lấp, ứng dụng tiếp tục nhận luồng byte đầy đủ và đúng thứ tự.

### Cuộc gọi video qua UDP

Ứng dụng nhận các datagram mang số thứ tự của frame. Một datagram đến muộn sau thời hạn phát. Ứng dụng có thể bỏ qua datagram đó và hiển thị frame mới hơn để giảm độ trễ. UDP không tự sắp xếp hay truyền lại; logic thời hạn và bộ đệm jitter do ứng dụng quyết định.

### Nhiều ACK lặp nhưng không có mất gói thật

Capture cho thấy nhiều ACK cùng giá trị. Segment bị nghi ngờ mất thực tế chỉ bị chậm do một tuyến có độ trễ cao. Khi segment gốc đến, TCP có thể ghép dữ liệu mà không cần dùng bản truyền lại. Người phân tích cần kiểm tra thời gian và capture ở hai đầu trước khi kết luận có mất gói.

### Ứng dụng TCP bị chậm dù băng thông còn dư

Một khoảng trống nhỏ trong luồng TCP làm các byte phía sau không thể được giao cho ứng dụng. Băng thông vật lý có thể vẫn còn, nhưng ứng dụng chờ retransmission hoặc segment đến muộn. Kiểm tra out-of-order, duplicate ACK, SACK, RTO và RTT giúp tìm nguyên nhân thay vì chỉ nhìn mức sử dụng băng thông.

## 16. Ghi nhớ

- Sequence Number đánh vị trí byte trong luồng TCP; nó không phải số thứ tự segment đơn giản.
- ACK cộng dồn cho biết byte tiếp theo mà bên nhận đang chờ. Một khoảng trống giữ ACK ở vị trí đầu tiên còn thiếu.
- TCP có thể lưu dữ liệu ngoài thứ tự trong bộ đệm và chỉ giao luồng byte liên tục cho ứng dụng.
- Duplicate ACK có thể báo khoảng trống, nhưng không tự chứng minh gói đã mất; gói có thể chỉ đến muộn.
- Fast retransmit, RTO và SACK giúp phát hiện và phục hồi dữ liệu thiếu. SACK bổ sung các vùng đã nhận, không thay thế ACK cộng dồn.
- Head-of-line blocking xảy ra khi byte phía sau khoảng trống phải chờ byte thiếu trong cùng luồng TCP.
- Receive window bảo vệ bộ đệm bên nhận; congestion window điều khiển lượng dữ liệu đang bay để hạn chế nghẽn mạng.
- TCP loại bỏ tác động của byte trùng ở luồng ứng dụng bằng sequence number; capture vẫn có thể hiển thị các segment retransmission chồng lấn.
- UDP không tự sắp xếp lại datagram. Nếu cần thứ tự, ứng dụng phải tự quản lý sequence number, bộ đệm và thời hạn.

Khi thấy dữ liệu TCP đến sai thứ tự, hãy xác định byte đầu tiên còn thiếu, theo dõi ACK cộng dồn và SACK, rồi kiểm tra xem khoảng trống được lấp bởi segment gốc hay retransmission. Cách đọc theo sequence space giúp phân biệt đảo thứ tự với mất gói và giải thích vì sao ứng dụng có thể bị chặn dù nhiều dữ liệu phía sau đã đến máy nhận.
