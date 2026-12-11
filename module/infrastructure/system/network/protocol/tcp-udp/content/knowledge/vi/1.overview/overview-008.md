# Phân biệt kiểm soát lỗi, điều khiển luồng và điều khiển tắc nghẽn

Khi truyền dữ liệu qua mạng, một bên gửi có thể gặp ba vấn đề khác nhau: dữ liệu bị mất hoặc hỏng trên đường truyền, bên nhận không đủ khả năng xử lý dữ liệu đến, hoặc mạng trung gian đang phải gánh quá nhiều lưu lượng. **Kiểm soát lỗi**, **điều khiển luồng** và **điều khiển tắc nghẽn** lần lượt xử lý ba vấn đề đó.

Ba cơ chế thường xuất hiện cùng nhau trong TCP, nhưng chúng có mục tiêu và tín hiệu khác nhau. Phân biệt đúng giúp đọc được thông tin ACK và cửa sổ TCP, hiểu vì sao tốc độ truyền thay đổi, cũng như lựa chọn cách xử lý phù hợp khi dùng UDP.

## Ba câu hỏi cần phân biệt

| Cơ chế | Câu hỏi cần trả lời | Đối tượng được bảo vệ |
|---|---|---|
| Kiểm soát lỗi (error control) | Dữ liệu có bị mất, hỏng, trùng hoặc đến sai thứ tự không? | Tính toàn vẹn và độ tin cậy của dữ liệu truyền |
| Điều khiển luồng (flow control) | Bên nhận có đủ bộ đệm và khả năng tiếp nhận dữ liệu không? | Bên nhận |
| Điều khiển tắc nghẽn (congestion control) | Mạng trên đường đi còn khả năng chuyển thêm dữ liệu không? | Mạng và các luồng lưu lượng cùng chia sẻ mạng |

Có thể nhớ ngắn gọn: kiểm soát lỗi quan tâm đến **dữ liệu**, điều khiển luồng quan tâm đến **khả năng nhận**, còn điều khiển tắc nghẽn quan tâm đến **khả năng của mạng**.

## 1. Kiểm soát lỗi: phát hiện và khôi phục dữ liệu bị mất hoặc hỏng

Trong quá trình truyền, một segment có thể bị loại bỏ, bit dữ liệu có thể bị hỏng, hoặc segment có thể đến trễ và sai thứ tự. Kiểm soát lỗi gồm hai phần: phát hiện vấn đề và thực hiện hành động khôi phục khi giao thức hỗ trợ.

TCP phối hợp nhiều trường và cơ chế để cung cấp luồng byte tin cậy:

- **Checksum** giúp đầu nhận phát hiện segment bị hỏng. Segment có checksum không hợp lệ sẽ bị loại bỏ; checksum không tự sửa được bit sai.
- **Sequence number** xác định vị trí byte trong luồng TCP. TCP đánh số theo byte, không phải chỉ đánh số từng gói tin.
- **Acknowledgment (ACK)** cho bên gửi biết dữ liệu đã được nhận đến đâu. ACK cộng dồn thông thường cho biết byte tiếp theo mà bên nhận đang chờ.
- **Retransmission** gửi lại dữ liệu khi bên gửi xác định dữ liệu chưa được xác nhận. Việc gửi lại có thể được kích hoạt bởi bộ định thời retransmission timeout (RTO), hoặc bởi tín hiệu như các ACK trùng lặp trong cơ chế fast retransmit. SACK, nếu được hai bên hỗ trợ và thương lượng, có thể mô tả những khối dữ liệu đã nhận ngoài phần liên tục.

Ví dụ, bên gửi truyền các byte 0–999, 1000–1999 và 2000–2999. Nếu bên nhận chưa có đoạn thứ hai, ACK cộng dồn có thể tiếp tục chỉ byte 1000 là byte kế tiếp cần nhận. Bên gửi dựa vào ACK trùng lặp hoặc hết thời gian chờ để phát hiện khoảng trống và truyền lại phần còn thiếu. Khi nhận đủ dữ liệu liên tục, bên nhận có thể gửi ACK tiến lên byte 3000.

Điều này không có nghĩa TCP bảo đảm mọi ứng dụng luôn nhận được dữ liệu trong mọi tình huống. TCP cố gắng cung cấp luồng byte tin cậy trong thời gian kết nối còn hoạt động; nếu kết nối thất bại hoặc bị đóng, ứng dụng vẫn phải xử lý lỗi. ACK của TCP cũng xác nhận dữ liệu đã được ngăn xếp TCP ở đầu kia nhận, chứ không xác nhận ứng dụng bên kia đã đọc, lưu hoặc xử lý dữ liệu đó.

UDP có checksum để hỗ trợ phát hiện dữ liệu bị hỏng, nhưng bản thân UDP không xác nhận, không tự truyền lại datagram bị mất và không sắp xếp lại datagram đến sai thứ tự. Nếu ứng dụng UDP cần các khả năng này, ứng dụng hoặc một giao thức chạy phía trên UDP phải tự cung cấp chúng.

## 2. Điều khiển luồng: bảo vệ khả năng tiếp nhận của bên nhận

Ngay cả khi mạng truyền dữ liệu tốt, bên nhận vẫn có thể bị quá tải. Ví dụ, máy gửi có thể tạo dữ liệu nhanh hơn tốc độ ứng dụng ở máy nhận đọc dữ liệu khỏi bộ đệm. Nếu cứ gửi liên tục, bộ đệm nhận có thể đầy và dữ liệu mới sẽ không còn chỗ lưu.

TCP giải quyết vấn đề này bằng **cửa sổ nhận** (*receive window*, `rwnd`). Bên nhận quảng bá lượng dữ liệu mà nó còn có thể tiếp nhận trong trường Window của TCP. Bên gửi theo dõi giá trị đó và giới hạn lượng byte chưa được xác nhận đang lưu chuyển để không vượt quá cửa sổ nhận được quảng bá.

Khi ứng dụng bên nhận đọc dữ liệu, bộ đệm có thêm chỗ trống. Bên nhận có thể quảng bá cửa sổ lớn hơn trong ACK tiếp theo. Nếu bộ đệm tạm thời đầy, bên nhận có thể quảng bá cửa sổ bằng 0; bên gửi phải tạm dừng gửi dữ liệu mới cho đến khi cửa sổ mở lại và có thể dùng cơ chế thăm dò cửa sổ để phát hiện cập nhật.

Điều khiển luồng trả lời câu hỏi **bên nhận có nhận nổi không**. Nó không cho biết router, đường truyền hay mạng Internet đang còn bao nhiêu dung lượng. Một máy nhận có thể còn nhiều bộ đệm trong khi đường truyền đang tắc nghẽn; ngược lại, mạng có thể còn dư dung lượng nhưng ứng dụng nhận vẫn đọc dữ liệu quá chậm.

## 3. Điều khiển tắc nghẽn: hạn chế tải đưa vào mạng

Mạng thường được nhiều kết nối cùng chia sẻ. Nếu tổng lưu lượng vượt quá khả năng chuyển tiếp của các liên kết hoặc thiết bị trung gian, hàng đợi có thể tăng dài, độ trễ tăng và gói tin có thể bị loại bỏ. Đây là tắc nghẽn mạng.

TCP sử dụng **cửa sổ tắc nghẽn** (*congestion window*, `cwnd`) ở phía gửi để giới hạn lượng dữ liệu đang lưu chuyển trên mạng. Khác với `rwnd`, `cwnd` không được bên nhận quảng bá. Bên gửi điều chỉnh nó dựa trên các tín hiệu về tình trạng mạng, chẳng hạn mất gói hoặc thông báo Explicit Congestion Notification (ECN) khi đường truyền và các thiết bị hỗ trợ.

Các thuật toán TCP phổ biến thường kết hợp những hành vi sau, dù chi tiết và ngưỡng cụ thể tùy thuật toán:

- **Slow start** tăng nhanh cửa sổ khi bắt đầu hoặc sau một số sự kiện phục hồi để thăm dò dung lượng khả dụng.
- **Congestion avoidance** tăng thận trọng hơn khi luồng đã đạt đến vùng hoạt động ổn định.
- Khi phát hiện tín hiệu tắc nghẽn, TCP giảm tốc độ gửi bằng cách điều chỉnh `cwnd`; tùy thuật toán và tín hiệu, việc phục hồi có thể dùng fast recovery hoặc cơ chế tương ứng.

Mục tiêu là tránh đưa quá nhiều dữ liệu vào mạng, giảm nguy cơ hàng đợi kéo dài và giúp các luồng cùng chia sẻ tài nguyên công bằng hơn. Mất gói là một tín hiệu có thể được dùng để suy ra tắc nghẽn, nhưng không phải mọi mất gói đều do tắc nghẽn: nhiễu vô tuyến hoặc lỗi đường truyền cũng có thể làm mất dữ liệu. Một số cơ chế có thể nhận tín hiệu ECN để phản ứng với tắc nghẽn mà không cần đợi gói bị loại bỏ.

UDP không có `cwnd` hay thuật toán điều khiển tắc nghẽn tích hợp trong bản thân giao thức. Vì vậy, ứng dụng gửi lượng lớn datagram qua UDP cần tự thiết kế cơ chế điều chỉnh tốc độ phù hợp để không làm quá tải mạng. Không nên hiểu UDP là được phép gửi vô hạn hoặc luôn nhanh hơn TCP. Chẳng hạn, QUIC chạy trên UDP nhưng tự triển khai kiểm soát mất gói và điều khiển tắc nghẽn ở tầng giao thức của nó.

## 4. Ba cơ chế phối hợp trong TCP như thế nào?

Khi gửi dữ liệu, TCP phải xét cả khả năng tiếp nhận của bên nhận và tình trạng mạng. Một cách mô tả gần đúng là lượng byte đang lưu chuyển (*bytes in flight* hoặc *FlightSize*) phải nằm trong giới hạn nhỏ hơn giữa `rwnd` và `cwnd`:

\[
\text{FlightSize} \leq \min(\text{rwnd},\text{cwnd})
\]

`rwnd` giới hạn theo bộ đệm của bên nhận; `cwnd` giới hạn theo ước lượng tình trạng mạng của bên gửi. Hai cửa sổ có thể thay đổi độc lập.

Ví dụ giả định: bên nhận quảng bá `rwnd` là 64 KB, nhưng bên gửi hiện có `cwnd` là 20 KB. Bên gửi bị giới hạn ở khoảng 20 KB dữ liệu đang lưu chuyển. Nếu mạng báo hiệu tắc nghẽn và `cwnd` giảm còn 8 KB, giới hạn hiện tại giảm theo dù bên nhận vẫn còn 64 KB bộ đệm. Ngược lại, nếu ứng dụng bên nhận đọc chậm và `rwnd` giảm còn 4 KB, bên gửi chỉ có thể duy trì khoảng 4 KB dữ liệu đang lưu chuyển dù `cwnd` lớn hơn.

Kiểm soát lỗi hoạt động song song với hai giới hạn đó. Nếu một segment bị mất, TCP phát hiện khoảng trống qua ACK hoặc bộ định thời rồi truyền lại. Sự kiện mất gói cũng có thể khiến thuật toán điều khiển tắc nghẽn giảm `cwnd`. Vì vậy, một lần mất gói có thể vừa làm phát sinh công việc truyền lại, vừa làm thay đổi tốc độ gửi; hai phản ứng này có mục đích khác nhau.

```mermaid
sequenceDiagram
    participant App as Ứng dụng gửi
    participant S as TCP bên gửi
    participant N as Mạng
    participant R as TCP bên nhận
    participant AppR as Ứng dụng nhận
    App->>S: Cung cấp byte dữ liệu
    Note over S: Giới hạn dữ liệu đang lưu chuyển theo rwnd và cwnd
    S->>N: Gửi segment có sequence number và checksum
    N->>R: Chuyển segment
    R->>R: Kiểm tra checksum và vị trí byte
    R-->>S: ACK và thông tin cửa sổ nhận
    R->>AppR: Cung cấp byte theo thứ tự cho ứng dụng
    Note over S,N: Nếu phát hiện mất gói, TCP có thể truyền lại;
    Note over S,N: thuật toán tắc nghẽn có thể đồng thời điều chỉnh cwnd
```

Sơ đồ cho thấy ACK có thể mang nhiều ý nghĩa thực tế: xác nhận tiến độ nhận dữ liệu và quảng bá cửa sổ nhận. Tuy nhiên, ACK không phải là bản thân `cwnd`; `cwnd` là trạng thái điều khiển do bên gửi duy trì.

## 5. So sánh TCP và UDP theo từng cơ chế

| Khía cạnh | TCP | UDP |
|---|---|---|
| Kiểm soát lỗi | Checksum, sequence number, ACK và retransmission để cung cấp luồng byte tin cậy | Checksum để phát hiện lỗi; không có ACK hoặc retransmission tích hợp |
| Điều khiển luồng | Có; bên nhận quảng bá `rwnd` | Không có trong UDP; ứng dụng có thể tự bổ sung |
| Điều khiển tắc nghẽn | Có; bên gửi điều chỉnh `cwnd` theo thuật toán TCP | Không có trong UDP; ứng dụng hoặc giao thức phía trên phải xử lý khi cần |
| Dữ liệu ứng dụng nhìn thấy | Luồng byte liên tục, không giữ ranh giới từng lần gửi | Các datagram riêng biệt, giữ ranh giới thông điệp |

TCP phù hợp khi ứng dụng cần luồng byte tin cậy và có thứ tự, chẳng hạn truyền tệp hoặc trao đổi dữ liệu qua một kết nối. UDP phù hợp khi ứng dụng cần datagram gọn nhẹ và muốn tự quyết định cách xử lý mất gói, thứ tự hoặc thời hạn dữ liệu, chẳng hạn một số ứng dụng thoại, video thời gian thực hoặc trò chơi trực tuyến. Việc chọn giao thức còn phụ thuộc yêu cầu của ứng dụng và giao thức tầng trên; không thể kết luận UDP luôn có độ trễ thấp hơn trong mọi điều kiện.

## 6. Nhận biết cơ chế nào đang giới hạn kết nối

Khi chẩn đoán một kết nối TCP, hãy xem các dấu hiệu theo đúng câu hỏi mà từng cơ chế giải quyết:

| Dấu hiệu quan sát | Cơ chế liên quan | Cách diễn giải |
|---|---|---|
| Retransmission, duplicate ACK, khoảng trống sequence number | Kiểm soát lỗi; có thể liên quan điều khiển tắc nghẽn | Có dữ liệu chưa được xác nhận hoặc bị mất trên điểm quan sát. Cần kiểm tra thêm để xác định nguyên nhân mất gói. |
| Advertised window nhỏ hoặc zero window | Điều khiển luồng | Bên nhận đang có ít chỗ trong bộ đệm hoặc tạm thời không thể nhận thêm dữ liệu. |
| `cwnd` giảm, dấu hiệu ECN hoặc mất gói kèm thay đổi tốc độ gửi | Điều khiển tắc nghẽn | Bên gửi đang phản ứng với tín hiệu cho thấy mạng có thể bị quá tải. |

Wireshark có thể giúp kiểm tra sequence number, ACK, Window, SACK và các sự kiện như retransmission, duplicate ACK hoặc zero window. Trên Linux, `ss -ti` có thể hiển thị một số thông tin TCP nội bộ của kết nối, tùy phiên bản và quyền truy cập. `tcpdump` hữu ích để thu gói tin phục vụ phân tích; `iperf3` có thể đo thông lượng trong một phép thử có kiểm soát.

Không nên kết luận mạng tắc nghẽn chỉ từ một dòng retransmission trong Wireshark. Gói có thể mất do lỗi liên kết, điểm bắt gói có thể không quan sát được mọi segment, và các cơ chế như delayed ACK hoặc offload của card mạng có thể ảnh hưởng cách gói xuất hiện trong bản capture. Hãy đối chiếu cả cửa sổ nhận, dấu hiệu tắc nghẽn, RTT, vị trí bắt gói và tải thực tế.

## 7. Tự kiểm tra cách phân biệt

1. **Máy nhận đọc dữ liệu chậm, cửa sổ quảng bá giảm xuống.** Đây là điều khiển luồng vì giới hạn xuất phát từ khả năng tiếp nhận của máy nhận.
2. **Đường truyền có hàng đợi tăng và TCP giảm `cwnd`.** Đây là điều khiển tắc nghẽn vì bên gửi đang hạn chế tải đưa vào mạng.
3. **Một segment bị hỏng checksum và không được chấp nhận.** Đây là phát hiện lỗi. Với TCP, dữ liệu có thể được truyền lại khi bên gửi phát hiện phần byte còn thiếu.
4. **Ứng dụng UDP tự gắn số thứ tự và gửi lại thông điệp khi hết thời gian chờ.** Đây là cơ chế do ứng dụng xây dựng phía trên UDP; UDP không tự thực hiện việc đó.

Khi gặp một hiện tượng mạng, trước hết hãy hỏi dữ liệu có bị mất hoặc hỏng không, bên nhận có đủ chỗ để nhận không, và mạng có đang chịu tải quá lớn không. Ba câu hỏi này giúp xác định đúng cơ chế cần kiểm tra và tránh nhầm lẫn giữa ACK, cửa sổ nhận `rwnd` và cửa sổ tắc nghẽn `cwnd`.
