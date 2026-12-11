# DSACK và nhận biết dữ liệu bị nhận trùng

TCP có thể nhận cùng một dải byte nhiều hơn một lần. Điều này thường xảy ra khi sender truyền lại dữ liệu vì chưa nhận được ACK, trong khi bản gửi đầu tiên thực ra đã đến receiver. Nó cũng có thể xảy ra khi packet bị đảo thứ tự hoặc mạng nhân bản packet. TCP loại bỏ byte trùng trước khi giao luồng dữ liệu cho ứng dụng, nhưng sender cần biết chuyện gì đã xảy ra để đánh giá việc retransmission có thật sự cần thiết hay không.

**Duplicate Selective Acknowledgment (DSACK)** mở rộng cách dùng TCP SACK để receiver thông báo rằng nó đã nhận một dải sequence number trùng với dữ liệu đã nhận trước đó. DSACK giúp sender nhận biết retransmission không cần thiết (spurious retransmission), phân biệt một số trường hợp mất ACK với mất dữ liệu và cải thiện cách TCP phản ứng với packet reordering.

## 1. SACK và DSACK giải quyết vấn đề gì?

TCP ACK thông thường là cumulative ACK: nó xác nhận tất cả byte liên tục đã nhận và chỉ ra byte tiếp theo đang được mong đợi. Nếu receiver nhận dữ liệu ngoài thứ tự, ACK tích lũy không thể mô tả đầy đủ những đoạn đã đến sau khoảng trống.

**Selective Acknowledgment (SACK)** cho phép receiver thông báo các khối dữ liệu đã nhận ngoài thứ tự. SACK option chứa các block, mỗi block mô tả một khoảng sequence number đã nhận. Hai biên của block biểu diễn khoảng nửa mở `[left edge, right edge)`: byte tại `left edge` đã nhận, còn `right edge` là vị trí ngay sau byte cuối cùng trong block.

**DSACK** sử dụng cùng TCP SACK option nhưng dành block đầu tiên để chỉ ra một dải dữ liệu đã được nhận trùng. Nhờ đó sender biết receiver đã nhìn thấy bản sao của những byte đó.

| Cơ chế | Thông tin được báo | Mục đích |
| --- | --- | --- |
| Cumulative ACK | Byte tiếp theo đang được mong đợi | Xác nhận dữ liệu liên tục đã nhận |
| SACK | Các khối byte đã nhận ngoài thứ tự | Cho sender biết phần nào đã đến để chỉ truyền lại phần còn thiếu |
| DSACK | Dải byte bị nhận trùng | Cho sender biết receiver đã thấy bản sao dữ liệu |

DSACK không phải một TCP flag riêng và cũng không dùng một TCP option kind mới. Nó được mã hóa trong SACK option (Kind 5), theo quy tắc của RFC 2883. Receiver chỉ có thể sử dụng cơ chế SACK/DSACK khi hai đầu đã thương lượng SACK-permitted trong quá trình bắt tay TCP.

## 2. DSACK được đặt trong SACK option như thế nào?

SACK option có thể chứa một hoặc nhiều block. Với DSACK, **block đầu tiên** trong SACK option mang ý nghĩa đặc biệt: nó mô tả dải sequence number đã bị nhận trùng. Cách bố trí block tiếp theo giúp phân biệt vị trí của dữ liệu trùng so với cumulative ACK và các khối dữ liệu đã nhận.

Hai trường hợp khái quát:

1. **Dải trùng nằm hoàn toàn dưới cumulative ACK:** block DSACK đầu tiên mô tả chính dải bị nhận trùng. Vì các byte này đã nằm trong vùng được ACK tích lũy, vị trí block dưới ACK cho biết đây là báo cáo duplicate.
2. **Dải trùng nằm trên cumulative ACK:** block đầu tiên mô tả dải bị nhận trùng. Nếu có block thứ hai, nó mô tả khối đã nhận chứa dải trùng đó; cặp block cho biết dữ liệu nằm ngoài vùng cumulative ACK nhưng receiver đã nhận nó trước đó.

Ví dụ về cách ghi một block:

```text
DSACK block: [1001, 1501)

Byte đầu tiên trong block: 1001
Byte cuối cùng trong block: 1500
Right edge: 1501 (vị trí ngay sau byte cuối)
```

Không nên chỉ nhìn thấy SACK option rồi kết luận đó là DSACK. Cần xem block đầu tiên, cumulative ACK trong cùng segment và các block còn lại để xác định nó có mô tả dữ liệu trùng hay dữ liệu ngoài thứ tự thông thường.

## 3. Ví dụ: ACK bị mất khiến sender retransmit không cần thiết

Giả sử client gửi 500 byte từ sequence number `1001` đến `1500`. Server nhận đủ dữ liệu và gửi `ACK=1501`, nhưng ACK bị mất trên đường về. Client không biết server đã nhận dữ liệu nên khi retransmission timer hết hạn, client gửi lại cùng dải byte.

Server nhận bản gửi lại, nhận ra dải `[1001,1501)` đã được nhận trước đó. Server không giao 500 byte này lần thứ hai cho ứng dụng. Nó gửi ACK hiện tại và kèm DSACK để báo rằng dải đó đã bị nhận trùng.

```mermaid
sequenceDiagram
    participant C as TCP sender
    participant S as TCP receiver
    C->>S: DATA Seq=1001 Len=500
    S-->>C: ACK=1501 (bị mất)
    Note over C: RTO hết hạn; sender chưa biết dữ liệu đã đến
    C->>S: Retransmission Seq=1001 Len=500
    Note over S: Nhận ra dải byte đã có
    S->>C: ACK=1501 + DSACK [1001,1501)
    Note over C: Biết receiver đã nhận bản sao
```

Vì cumulative ACK đã tiến đến `1501`, DSACK block `[1001,1501)` nằm hoàn toàn dưới ACK. Sender có thể suy ra rằng retransmission không cần thiết vì receiver đã nhận dải byte trước khi bản gửi lại đến.

Điều này không nhất thiết chứng minh packet đầu tiên và ACK bị mất ở vị trí nào. DSACK cho biết receiver đã nhận trùng sequence range; kết hợp timestamp, capture hai đầu và trạng thái retransmission mới giúp xác định nguyên nhân có khả năng nhất.

## 4. Ví dụ: packet reordering dẫn đến spurious retransmission

Không phải retransmission thừa nào cũng do ACK bị mất. Packet có thể đến sai thứ tự. Giả sử sender gửi hai segment liên tiếp:

- Segment A: `[1001,1501)`.
- Segment B: `[1501,2001)`.

Nếu B đến trước A, receiver chưa thể tăng cumulative ACK qua khoảng trống bắt đầu tại `1001`. Receiver có thể gửi duplicate ACK `1001` kèm SACK cho block B. Khi sender nhận đủ duplicate ACK, nó có thể fast retransmit A. Nhưng nếu bản A ban đầu chỉ bị chậm và đến ngay sau đó, bản retransmit của A trở thành dữ liệu trùng.

```text
Thứ tự sender gửi:      A [1001,1501)  ->  B [1501,2001)
Thứ tự receiver nhận:   B              ->  A ban đầu  ->  A retransmit

ACK khi chỉ có B:       ACK=1001, SACK=[1501,2001)
Sau khi nhận A:         ACK=2001
Khi A retransmit đến:   DSACK báo [1001,1501)
```

DSACK giúp sender nhận ra rằng retransmission A có thể là **spurious**: packet gốc không bị mất mà chỉ đến trễ. TCP triển khai DSACK-based loss recovery có thể dùng thông tin này để hoàn tác một số phản ứng congestion control đã áp dụng nhầm và điều chỉnh ước lượng reordering. Việc hoàn tác cụ thể phụ thuộc thuật toán và ngăn xếp TCP.

## 5. DSACK giúp sender biết điều gì?

DSACK cung cấp bằng chứng từ receiver rằng một sequence range đã được nhận hơn một lần. Sender có thể dùng thông tin này cùng trạng thái gửi để đánh giá nguyên nhân:

- **ACK bị mất hoặc đến trễ:** receiver đã nhận bản gửi đầu tiên nhưng sender retransmit vì chưa thấy ACK.
- **Packet bị đảo thứ tự:** packet gốc đến muộn sau khi sender đã retransmit.
- **Packet bị nhân bản trên đường truyền:** receiver nhận nhiều bản sao của cùng sequence range.
- **Retransmission do timeout hoặc fast retransmit không cần thiết:** sender có thể nhận ra dữ liệu đã được nhận trước khi bản gửi lại đến.

DSACK không tự xác định duy nhất nguyên nhân. Ví dụ, một capture có thể không nhìn thấy ACK vì điểm capture bỏ sót packet, trong khi DSACK chỉ chứng minh receiver đã nhận dữ liệu trùng. Cần đối chiếu các packet theo thời gian và hướng truyền.

## 6. DSACK không làm ứng dụng nhận dữ liệu hai lần

TCP dùng sequence number để ghép luồng byte và nhận diện các byte đã có. Nếu segment trùng được nhận, TCP loại bỏ phần dữ liệu trùng khỏi luồng giao cho ứng dụng. DSACK chỉ báo sự kiện duplicate ở tầng TCP; nó không phải thông điệp ứng dụng và không chuyển bản sao đến `recv()` thêm lần nữa.

Phải phân biệt hai loại trùng lặp:

| Loại trùng | Ví dụ | Cơ chế xử lý |
| --- | --- | --- |
| Trùng sequence range trong TCP | Sender retransmit cùng byte range hoặc mạng nhân bản segment | TCP nhận diện bằng sequence number, loại byte trùng và có thể báo DSACK |
| Trùng request ở tầng ứng dụng | Client gửi lại một yêu cầu thanh toán sau timeout trên kết nối mới | Ứng dụng cần request ID, idempotency key hoặc cơ chế chống xử lý lặp |

TCP bảo đảm byte stream không bị giao trùng do retransmission trong cùng kết nối, nhưng không bảo đảm một thao tác nghiệp vụ chỉ được thực hiện một lần qua nhiều kết nối hoặc nhiều lần thử của ứng dụng.

## 7. Điều kiện để DSACK xuất hiện

Một số điều kiện và giới hạn cần nhớ:

- Hai đầu cần thương lượng SACK-permitted trong SYN/SYN-ACK để sử dụng SACK option.
- Receiver phải phát hiện được một sequence range đã nhận trước đó rồi mới có thông tin để báo duplicate.
- DSACK được gửi trong SACK option của một ACK; không có cờ DSACK riêng trong TCP header.
- TCP option có giới hạn độ dài. Số block SACK có thể chứa trong một segment ACK bị giới hạn bởi không gian option còn lại.
- Nếu capture không bắt được ACK mang DSACK hoặc thiết bị loại bỏ TCP options, người phân tích có thể không thấy bằng chứng DSACK dù receiver từng nhận trùng.
- Hành vi dùng DSACK để điều chỉnh congestion control phụ thuộc hỗ trợ của ngăn xếp TCP và thuật toán đang hoạt động.

DSACK là thông tin phản hồi từ receiver. Nếu chỉ quan sát packet ở phía sender và không thấy ACK chứa DSACK, chưa thể kết luận receiver không nhận trùng; có thể capture thiếu packet hoặc SACK không được thương lượng.

## 8. Phân tích DSACK trong Wireshark

Trong Wireshark, chọn một ACK nghi ngờ có DSACK, mở **Packet Details → Transmission Control Protocol → Options → SACK** và xem các block được liệt kê. Đối chiếu block đầu tiên với cumulative ACK và các block còn lại.

Quy trình đọc:

1. Chọn đúng TCP stream và xác định chiều gửi/nhận.
2. Kiểm tra handshake có SACK Permitted ở cả hai phía hay không.
3. Tìm segment retransmission và ghi sequence range, payload length, timestamp.
4. Tìm ACK từ receiver sau đó; mở SACK option và xem block đầu tiên có mô tả đúng sequence range bị nhận trùng không.
5. So sánh cumulative ACK với DSACK block để xác định duplicate range nằm dưới hay trên ACK.
6. Đối chiếu thứ tự packet để xem nguyên nhân có thể là ACK mất, packet reordering hay duplication trên mạng.

Một số display filter hữu ích để khoanh vùng:

```text
# Chọn luồng TCP (thay 0 bằng stream thực tế)
tcp.stream eq 0

# Các packet có SACK block (field left edge)
tcp.options.sack_le

# Các retransmission được Wireshark nhận diện
tcp.analysis.retransmission

# Các duplicate ACK
tcp.analysis.duplicate_ack
```

Tên field và cách trình bày SACK có thể thay đổi theo phiên bản Wireshark. Nếu filter SACK không được hỗ trợ trong bản đang dùng, lọc theo stream rồi mở TCP Options trong Packet Details để kiểm tra trực tiếp.

## 9. Chẩn đoán spurious retransmission bằng capture hai đầu

Để biết retransmission có thực sự cần thiết, hãy so sánh thời điểm packet đi qua hai endpoint:

| Quan sát | Diễn giải có thể có |
| --- | --- |
| Sender retransmit; receiver đã nhận bản gốc trước đó; DSACK xuất hiện | Retransmission có thể do ACK mất/trễ hoặc do timer quá nhạy với độ trễ thực tế |
| Sender fast retransmit; receiver nhận bản gốc sau đó; DSACK xuất hiện | Packet reordering có thể đã bị hiểu nhầm là loss |
| Receiver nhận hai bản giống sequence range và gửi DSACK | Receiver đã quan sát dữ liệu trùng; kiểm tra sender retransmission và packet duplication |
| Capture ở sender không thấy ACK nhưng capture ở receiver có ACK | ACK có thể bị mất trên đường về hoặc capture sender bỏ sót packet |
| DSACK xuất hiện nhưng không có retransmission tương ứng trong capture | Capture có thể thiếu packet, có duplication trên mạng hoặc retransmission diễn ra ngoài điểm quan sát |

Trên Linux, có thể thu thập capture và trạng thái socket như sau:

```bash
# Ghi lưu lượng của một kết nối hoặc cổng cần kiểm tra
sudo tcpdump -nn -i any 'tcp port 443' -w dsack-check.pcap

# Xem trạng thái và timer TCP
ss -tino
```

Nên capture ở cả sender và receiver nếu có thể. Một capture duy nhất cho biết những gì đã đi qua điểm bắt gói đó, không nhất thiết cho biết toàn bộ những gì peer đã nhận.

## 10. Những điểm cần nhớ

- DSACK là Duplicate Selective Acknowledgment, dùng SACK option để báo một sequence range đã được receiver nhận trùng.
- Block đầu tiên trong SACK option mang thông tin DSACK; vị trí của nó so với cumulative ACK và block tiếp theo giúp diễn giải trường hợp duplicate.
- DSACK có thể giúp nhận biết retransmission không cần thiết do ACK mất/trễ, packet reordering hoặc packet duplication.
- Receiver loại bỏ byte trùng trước khi giao dữ liệu cho ứng dụng; DSACK không tạo ra dữ liệu ứng dụng trùng.
- DSACK cần SACK-permitted được thương lượng và ACK chứa TCP SACK option đến được điểm capture.
- Sender có thể dùng DSACK để đánh giá spurious retransmission và điều chỉnh một số phản ứng congestion control nếu ngăn xếp hỗ trợ.
- Khi phân tích, kết hợp SACK block, cumulative ACK, sequence range, timestamp, retransmission và capture ở cả hai đầu.
