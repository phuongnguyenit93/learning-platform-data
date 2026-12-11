# ACK, NACK và cơ chế truyền lại ở tầng ứng dụng

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu sự khác nhau giữa TCP truyền luồng byte có kết nối và UDP chuyển các datagram độc lập. TCP tự quản lý số thứ tự byte, ACK, truyền lại, điều khiển luồng và điều khiển tắc nghẽn. UDP cung cấp dịch vụ datagram gọn nhẹ: nó không xác nhận datagram đã đến, không tự truyền lại khi mất gói, không sắp xếp lại datagram và không loại bỏ bản sao trùng lặp.

Khi ứng dụng dùng UDP nhưng vẫn cần biết dữ liệu đã đến hay chưa, cần xây dựng cơ chế tin cậy ở tầng ứng dụng. Các thành phần thường gặp gồm **ACK (Acknowledgment)** để xác nhận, **NACK (Negative Acknowledgment)** để báo thiếu hoặc không chấp nhận dữ liệu, bộ định thời để phát hiện mất phản hồi, và **retransmission** để gửi lại dữ liệu. Thiết kế phải xử lý cả mất gói, gói đến trễ, gói trùng, gói sai thứ tự và tắc nghẽn mạng.

## 1. UDP không cung cấp ACK và retransmission

UDP thêm header 8 byte vào mỗi datagram và chuyển datagram xuống IP. Nếu ứng dụng gọi `sendto()`, thao tác gửi thành công thường chỉ cho biết dữ liệu đã được hệ điều hành chấp nhận để gửi; nó không chứng minh datagram đã đến máy đích hoặc ứng dụng đích đã xử lý dữ liệu.

Một datagram UDP có thể:

- Đến đích bình thường.
- Bị mất trên đường truyền hoặc bị loại bỏ bởi router, firewall hay máy nhận.
- Đến sau một datagram được gửi muộn hơn.
- Đến nhiều lần do bản sao trên đường truyền hoặc do ứng dụng chủ động truyền lại.
- Đến đích nhưng ứng dụng không xử lý được vì sai định dạng, thiếu tài nguyên hoặc lỗi logic.

UDP không gửi ACK tự động cho người gửi trong các trường hợp trên. Nếu ứng dụng cần biết trạng thái giao nhận, hai đầu phải thống nhất một giao thức ở tầng ứng dụng.

Ví dụ, máy khách gửi yêu cầu `READ_SENSOR` đến máy chủ:

```text
Máy khách                         Máy chủ
   |                                |
   |------ UDP: READ_SENSOR -------->|
   |                                | nhận và xử lý yêu cầu
   |<----- UDP: ACK message_id -----|
   |                                |
```

ACK trong sơ đồ là một datagram UDP do ứng dụng máy chủ tạo ra. Nó không phải ACK của TCP và không được UDP tự sinh.

## 2. ACK xác nhận điều gì?

ACK là thông điệp hoặc trường trong giao thức ứng dụng cho biết một đơn vị dữ liệu đã được nhận theo một quy tắc xác định. Điều quan trọng nhất khi thiết kế ACK là định nghĩa rõ **ACK xác nhận đến mức nào**.

Một ACK có thể biểu thị các mức khác nhau:

| Mức xác nhận | Ý nghĩa | Điều chưa được bảo đảm |
|---|---|---|
| Datagram đã đến socket | Ngăn xếp mạng của máy nhận đã chuyển datagram cho ứng dụng. | Nội dung có thể chưa được kiểm tra hoặc xử lý. |
| Thông điệp hợp lệ | Ứng dụng đã kiểm tra định dạng, độ dài và các điều kiện cơ bản. | Tác vụ nghiệp vụ có thể chưa hoàn tất. |
| Tác vụ đã xử lý | Ứng dụng đã thực hiện thao tác được yêu cầu. | Kết quả có thể chưa được lưu bền vững nếu chưa commit. |
| Kết quả đã commit | Kết quả đã được lưu theo mức bền vững mà giao thức cam kết. | Không tự bảo đảm các hệ thống bên ngoài cũng đã hoàn tất. |

Ví dụ, nếu máy chủ gửi ACK ngay khi nhận datagram nhưng trước khi ghi dữ liệu vào cơ sở dữ liệu, máy khách có thể hiểu nhầm rằng dữ liệu đã được lưu an toàn. Nếu máy chủ gặp sự cố sau ACK nhưng trước khi commit, dữ liệu có thể mất dù máy khách đã ngừng truyền lại.

Vì vậy, giao thức phải quy định ACK xác nhận việc nhận, kiểm tra, xử lý hay lưu bền vững. Tên ACK đơn thuần không nói lên mức cam kết đó.

### ACK phải tham chiếu đúng thông điệp

Một ACK cần mang định danh để người gửi biết nó xác nhận dữ liệu nào. Ví dụ, thông điệp có thể chứa:

```text
version       = 1
message_type  = DATA
session_id    = 0x7A21
message_id    = 1042
payload       = ...
```

Phản hồi tương ứng:

```text
version       = 1
message_type  = ACK
session_id    = 0x7A21
ack_message_id= 1042
```

Người gửi chỉ đánh dấu thông điệp `1042` đã được xác nhận nếu ACK thuộc đúng phiên và đúng thông điệp đang chờ. Một ACK không có định danh rõ ràng có thể bị ghép nhầm với yêu cầu khác khi nhiều datagram đang bay đồng thời.

## 3. NACK và sự khác nhau với timeout

NACK (Negative Acknowledgment) là thông điệp báo rằng một phần dữ liệu bị thiếu, không hợp lệ hoặc không thể xử lý. Tùy giao thức, NACK có thể chỉ rõ:

- Message ID không nhận được hoặc không đầy đủ.
- Khoảng sequence number bị thiếu.
- Fragment hoặc block cần gửi lại.
- Lý do từ chối, chẳng hạn sai định dạng hoặc không hỗ trợ phiên bản.

Ví dụ:

```text
Máy gửi                         Máy nhận
   |                               |
   |------ DATA id=20 ------------>|
   |------ DATA id=21 ------------>|
   |                               | phát hiện thiếu id=20
   |<----- NACK id=20 -------------|
   |                               |
   |------ DATA id=20 ------------>|
   |<----- ACK id=20 --------------|
```

NACK có thể giúp truyền lại sớm mà không phải chờ hết timeout. Tuy nhiên, NACK cũng là một datagram UDP nên chính NACK có thể bị mất hoặc đến trễ. Vì vậy, NACK không thay thế bộ định thời. Nếu người gửi không nhận ACK hợp lệ trước thời hạn, nó vẫn cần có cách xử lý timeout.

NACK cũng cần định danh và ngữ nghĩa rõ ràng. Ví dụ, “thiếu message 20” khác với “message 20 đã đến nhưng bị từ chối vì dữ liệu sai”. Gửi lại nguyên dữ liệu trong trường hợp sai định dạng sẽ không giúp ích; giao thức nên phân biệt lỗi tạm thời có thể thử lại với lỗi vĩnh viễn cần ứng dụng sửa yêu cầu.

## 4. Cơ chế stop-and-wait: gửi một thông điệp rồi chờ ACK

Một cách đơn giản để thêm độ tin cậy là **stop-and-wait**. Người gửi chỉ có một thông điệp chưa được xác nhận tại một thời điểm:

1. Gán một message ID duy nhất cho thông điệp.
2. Gửi datagram DATA chứa ID và payload.
3. Khởi động bộ định thời chờ ACK.
4. Nếu nhận ACK khớp ID trước timeout, đánh dấu thông điệp hoàn tất.
5. Nếu nhận NACK phù hợp, xử lý theo lý do: gửi lại phần thiếu hoặc báo lỗi cho ứng dụng.
6. Nếu timeout, gửi lại cùng thông điệp với cùng ID, trong giới hạn số lần thử và thời hạn đã quy định.

Sơ đồ:

```text
Người gửi                         Người nhận
   |                                  |
   |-------- DATA id=42 ------------->|
   |                                  | xử lý DATA
   |<------- ACK id=42 ---------------|
   |                                  |
   |-------- DATA id=43 ------------->|
   |                                  | ACK bị mất
   |          (timeout)               |
   |-------- DATA id=43 ------------->| nhận bản gửi lại
   |                                  | nhận diện bản trùng
   |<------- ACK id=43 ---------------|
```

Stop-and-wait dễ triển khai và dễ suy luận, nhưng hiệu suất thấp trên đường truyền có độ trễ lớn. Trong khi chờ ACK, người gửi không gửi thông điệp mới, nên phần lớn thời gian có thể không có dữ liệu đang truyền.

## 5. Timeout và retransmission

Người gửi không thể biết chắc một datagram đã mất chỉ vì chưa nhận ACK. Có thể DATA bị mất, ACK bị mất, ACK đang trên đường về, hoặc máy nhận xử lý chậm. Timeout chỉ cho biết **chưa có xác nhận trong khoảng thời gian chờ**, không chứng minh nguyên nhân là mất DATA.

Khi timeout, người gửi thường truyền lại thông điệp. Việc truyền lại tạo ra khả năng người nhận thấy cùng một thông điệp nhiều lần:

```text
Người gửi                         Người nhận
   |                                  |
   |-------- DATA id=77 ------------->| xử lý lần đầu
   |                                  |
   |<------- ACK id=77 ---X            | ACK bị mất
   |                                  |
   | (timeout)                        |
   |-------- DATA id=77 ------------->| nhận bản trùng
   |<------- ACK id=77 ---------------| gửi lại ACK
```

Người nhận cần nhận diện bản gửi lại bằng message ID hoặc sequence number. Nếu ID đã được xử lý, nó có thể gửi lại ACK mà không thực hiện tác vụ lần thứ hai.

### Chọn timeout

Timeout quá ngắn khiến người gửi truyền lại khi datagram hoặc ACK chỉ đang bị trễ. Điều này làm tăng lưu lượng và tạo bản sao không cần thiết. Timeout quá dài khiến ứng dụng phát hiện mất phản hồi chậm.

Với giao thức cần thích ứng, có thể ước lượng thời gian khứ hồi (RTT) từ các thông điệp chưa bị truyền lại và cập nhật bộ định thời theo RTT quan sát được. Một cách triển khai phổ biến là dùng RTT trung bình có làm mượt và độ biến thiên RTT để tính timeout. Khi timeout xảy ra, nên tăng thời gian chờ theo cấp số nhân (exponential backoff) và thêm jitter ngẫu nhiên để nhiều máy khách không cùng truyền lại một lúc.

Ví dụ lịch chờ minh họa:

| Lần chờ | Timeout minh họa |
|---:|---:|
| 1 | 500 ms |
| 2 | 1.000 ms |
| 3 | 2.000 ms |
| 4 | 4.000 ms |

Các con số chỉ là ví dụ, không phải giá trị phù hợp cho mọi ứng dụng. Giao thức cần đặt giới hạn tối đa, số lần thử, tổng thời hạn của yêu cầu và cách báo lỗi cuối cùng cho ứng dụng gọi.

Không phải mọi thông điệp đều nên được truyền lại vô hạn. Với dữ liệu thời gian thực đã hết hạn, bỏ qua dữ liệu cũ có thể tốt hơn gửi lại muộn. Với giao dịch quan trọng, ứng dụng có thể cần trạng thái truy vấn hoặc cơ chế khôi phục riêng thay vì chỉ lặp gửi.

## 6. Trùng lặp, thứ tự và idempotency

UDP có thể làm datagram đến trùng hoặc sai thứ tự. Retransmission ở tầng ứng dụng làm tình huống trùng lặp càng dễ xảy ra. Người nhận phải quyết định cách xử lý mỗi message ID.

Một cách phổ biến là duy trì bảng các ID đã xử lý trong phạm vi một session hoặc một khoảng thời gian:

- Nếu ID mới và hợp lệ, xử lý theo giao thức rồi lưu trạng thái.
- Nếu ID đã xử lý, không lặp lại tác vụ; gửi lại ACK hoặc trả kết quả đã lưu.
- Nếu ID cũ nằm ngoài cửa sổ chấp nhận, từ chối hoặc bỏ qua theo quy tắc giao thức.
- Nếu ID bị dùng lại cho payload khác, xem đó là xung đột hoặc lỗi giao thức.

Đối với thao tác có tác dụng phụ, như trừ tiền, tạo đơn hàng hoặc bật/tắt thiết bị, việc nhận diện trùng cần gắn với tính **idempotent**. Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả cuối cùng tương đương thực hiện một lần. Ví dụ, “đặt trạng thái thiết bị thành OFF” có thể idempotent; “giảm số dư 10 đơn vị” thường không idempotent nếu thực hiện lặp.

Với thao tác không idempotent, máy chủ nên dùng idempotency key hoặc transaction record để bảo đảm cùng một yêu cầu không tạo tác dụng phụ nhiều lần. Bảng chống trùng phải được lưu đủ bền vững nếu ứng dụng cần bảo đảm qua lần khởi động lại.

### Sequence number và xử lý dữ liệu sai thứ tự

Nếu ứng dụng gửi nhiều phần dữ liệu, sequence number giúp người nhận xác định thứ tự logic. Ví dụ, người nhận nhận các message ID `100`, `102`, `101`; nó có thể:

- Giao ngay từng thông điệp cho ứng dụng nếu thứ tự không quan trọng.
- Giữ `102` trong buffer cho đến khi nhận được `101` nếu cần giao theo thứ tự.
- Báo NACK cho `101` nếu phát hiện khoảng trống và giao thức hỗ trợ yêu cầu gửi lại.
- Bỏ thông điệp quá cũ khi đã vượt cửa sổ reorder hoặc deadline.

Message ID dùng để nhận diện một thông điệp; sequence number dùng để xác định vị trí trong chuỗi. Một giao thức có thể dùng cùng một trường cho cả hai mục đích, nhưng phải định nghĩa rõ phạm vi, cách tăng, cách quay vòng và cách phân biệt session mới với dữ liệu cũ.

## 7. ACK tích lũy, ACK chọn lọc và NACK

Khi gửi nhiều thông điệp đồng thời, ACK từng thông điệp là cách đơn giản nhưng tốn datagram điều khiển. Giao thức có thể dùng các kiểu xác nhận khác:

| Kiểu | Cách biểu diễn | Hữu ích khi |
|---|---|---|
| ACK riêng lẻ | Xác nhận một message ID cụ thể. | Số lượng thông điệp nhỏ hoặc cần xác nhận độc lập. |
| ACK tích lũy (cumulative ACK) | Xác nhận mọi sequence liên tục đến một vị trí. | Truyền dữ liệu theo thứ tự và muốn giảm số ACK. |
| ACK chọn lọc (selective ACK) | Liệt kê các ID hoặc khoảng sequence đã nhận ngoài thứ tự. | Có nhiều gói đang bay và muốn chỉ truyền lại phần thiếu. |
| NACK | Chỉ ra ID hoặc khoảng dữ liệu chưa nhận/không hợp lệ. | Có thể phát hiện khoảng trống trước khi timeout. |

Ví dụ, người gửi phát các message `10`, `11`, `12`, `13`. Người nhận đã nhận `10`, `11`, `13` nhưng thiếu `12`:

```text
Cumulative ACK: next_expected = 12
Selective ACK:  received = [13]
NACK:           missing = [12]
```

Ba trường trên mô tả cùng một trạng thái theo cách khác nhau. ACK tích lũy xác nhận dữ liệu liên tục đến trước 12; ACK chọn lọc báo rằng 13 đã đến; NACK yêu cầu gửi lại 12. Nếu ứng dụng dùng selective ACK hoặc NACK, nó vẫn cần xử lý trường hợp chính thông điệp điều khiển bị mất.

## 8. Từ stop-and-wait đến sliding window

Để tăng thông lượng, người gửi có thể cho phép nhiều thông điệp chưa được ACK cùng tồn tại. Cơ chế này thường gọi là **sliding window**. Người gửi giữ một cửa sổ các sequence đang chờ xác nhận; khi ACK đến, cửa sổ dịch chuyển và cho phép gửi thêm dữ liệu.

Ví dụ với cửa sổ 4 thông điệp:

```text
Đợt đầu:     gửi 20, 21, 22, 23
Đã nhận:     ACK 20, ACK 21, ACK 23
Đang thiếu:  22
Tiếp theo:   giữ hoặc buffer 23, truyền lại 22 theo chính sách
Khi ACK 22:  cửa sổ tiến lên và có thể gửi thêm 24, 25...
```

Sliding window tận dụng thời gian chờ RTT tốt hơn stop-and-wait, nhưng làm tăng độ phức tạp: phải quản lý buffer, ID, ACK đến sai thứ tự, retransmission, cửa sổ nhận và trạng thái phiên. Cửa sổ cũng cần giới hạn theo khả năng xử lý của người nhận và năng lực đường truyền.

**Flow control** ở tầng ứng dụng có thể giới hạn số thông điệp hoặc số byte chưa được xử lý để không làm tràn buffer của người nhận. **Congestion control** phải điều chỉnh tốc độ gửi theo tình trạng mạng, tránh tăng tải khi có dấu hiệu mất gói hoặc độ trễ tăng. Một ứng dụng UDP chạy trên Internet không nên gửi tốc độ không giới hạn chỉ vì UDP không có cơ chế congestion control tích hợp như TCP.

## 9. Một vòng gửi/nhận đáng tin cậy ở tầng ứng dụng

Pseudocode sau minh họa các quy tắc cơ bản cho một thông điệp. Nó không phải giao thức hoàn chỉnh; việc mã hóa gói, xác thực, quản lý session, timer và đồng bộ trạng thái cần được bổ sung theo yêu cầu thực tế.

```text
SENDER:
  id = allocate_message_id()
  packet = encode(DATA, session_id, id, payload)
  attempts = 0
  timeout = initial_timeout

  while attempts < MAX_ATTEMPTS and before_deadline():
      send_udp(packet)
      wait_for_ack_or_nack(id, timeout)

      if valid_ack_for(session_id, id):
          mark_completed(id)
          return SUCCESS

      if valid_nack_for(session_id, id):
          if nack_is_permanent():
              return REJECTED
          # NACK tạm thời có thể yêu cầu truyền lại ngay hoặc phần thiếu.

      attempts += 1
      timeout = min(timeout * 2, MAX_TIMEOUT) + jitter()

  return TIMEOUT_OR_FAILURE

RECEIVER:
  packet = receive_udp()
  validate_format_and_size(packet)
  authenticate_if_required(packet)

  if already_processed(packet.session_id, packet.message_id):
      resend_previous_ack_or_result(packet.message_id)
      return

  result = process_once(packet.payload)
  persist_result_and_message_id_if_required(packet.message_id, result)
  send_ack(packet.session_id, packet.message_id, result_status=result.status)
```

Điểm quan trọng trong ví dụ là người gửi truyền lại cùng message ID, còn người nhận kiểm tra bản trùng trước khi thực hiện tác vụ. Trong một hệ thống thực tế, việc lưu kết quả và message ID cần được thực hiện nguyên tử hoặc có cơ chế phục hồi tương đương; nếu lưu một phần rồi gặp sự cố, hệ thống có thể xử lý lặp hoặc ACK một tác vụ chưa hoàn tất.

## 10. Những giới hạn và rủi ro khi tự xây dựng độ tin cậy

Thêm ACK và retransmission không tự động làm UDP tương đương TCP. Ứng dụng cần thiết kế và vận hành nhiều chức năng:

- **Mất ACK:** người gửi truyền lại dù người nhận đã xử lý; phải chống trùng.
- **Mất NACK:** người gửi không biết phần nào thiếu; timeout vẫn cần thiết.
- **Đến sai thứ tự:** cần sequence number, buffer reorder hoặc chính sách bỏ qua dữ liệu cũ.
- **Máy nhận quá tải:** cần flow control, giới hạn queue và phản hồi quá tải.
- **Mạng tắc nghẽn:** cần rate control, pacing, backoff và phản ứng khi loss/RTT tăng.
- **Khởi động lại:** cần quy tắc session, ID không bị nhầm với yêu cầu cũ và trạng thái chống trùng phù hợp.
- **ACK giả mạo:** cần xác thực thông điệp điều khiển; không nên tin ACK chỉ vì nó đến từ địa chỉ IP/port dự kiến.
- **Khuếch đại lưu lượng:** tránh phản hồi lớn cho yêu cầu nhỏ chưa xác thực, và giới hạn tốc độ phản hồi.

Nếu cần một giao thức tin cậy tổng quát, kiểm soát tắc nghẽn, thứ tự và luồng đã được triển khai đầy đủ, TCP hoặc một giao thức cấp cao phù hợp có thể giảm đáng kể phần logic phải tự xây dựng. UDP phù hợp khi ứng dụng có lý do rõ ràng để dùng datagram và có thể chấp nhận hoặc tự quản lý các đánh đổi đó.

## 11. Quan sát ACK, NACK và retransmission bằng Wireshark

Vì ACK/NACK ở bài học này là thông điệp tầng ứng dụng, Wireshark không thể tự hiểu ý nghĩa nếu giao thức ứng dụng chưa được giải mã. Có thể bắt UDP và lọc theo cổng dịch vụ:

```text
udp.port == 9000
```

Nếu giao thức ứng dụng có trường loại thông điệp, message ID và sequence number, hãy dùng dissector phù hợp hoặc xem payload ở dạng hex/ASCII. Một quy ước minh họa:

```text
Type=0x01  DATA
Type=0x02  ACK
Type=0x03  NACK
Session ID: 4 byte
Message ID: 4 byte
Payload:    phần còn lại (chỉ với DATA)
```

Khi phân tích capture, hãy tìm:

1. DATA nào chưa có ACK tương ứng trong khoảng thời gian quan sát.
2. Message ID nào xuất hiện nhiều lần, có thể là retransmission.
3. ACK có tham chiếu đúng session và message ID không.
4. NACK chỉ ra khoảng thiếu hay lý do từ chối nào.
5. Khoảng thời gian giữa lần gửi đầu và lần gửi lại có phù hợp với timeout/backoff không.
6. Tốc độ gửi có tăng bất thường khi loss hoặc RTT tăng không.

Lưu ý rằng một gói DATA lặp lại có thể là retransmission có chủ đích của ứng dụng, không phải UDP tự truyền lại. Cần xem payload, ID và thời điểm để xác định. Với TCP, Wireshark có thể nhận diện retransmission dựa trên sequence number và trạng thái luồng; quy tắc đó không áp dụng trực tiếp cho các datagram UDP.

## 12. Quy trình chẩn đoán khi ứng dụng UDP không nhận được ACK

Giả sử máy khách gửi một yêu cầu UDP nhưng không nhận được ACK:

1. **Xác nhận DATA rời máy gửi:** bắt gói tại máy khách, kiểm tra địa chỉ, cổng, payload và message ID.
2. **Xác nhận DATA đến máy nhận:** bắt gói tại máy chủ hoặc điểm gần máy chủ; nếu không thấy, kiểm tra route, ACL, NAT và firewall.
3. **Kiểm tra xử lý ở máy nhận:** xác nhận socket bind đúng địa chỉ/cổng, ứng dụng đọc datagram và không từ chối do định dạng hoặc giới hạn kích thước.
4. **Xác nhận ACK được tạo:** kiểm tra log hoặc capture phía máy chủ; ACK có đúng session ID và message ID không?
5. **Theo dõi ACK trên đường về:** nếu máy chủ gửi ACK nhưng máy khách không thấy, kiểm tra firewall, NAT, route bất đối xứng và cổng đích.
6. **Kiểm tra timeout và retransmission:** xem người gửi có truyền lại cùng ID, backoff có hoạt động và số lần thử có bị giới hạn không.
7. **Kiểm tra xử lý trùng:** nếu máy chủ nhận nhiều bản DATA cùng ID, xác minh tác vụ chỉ được thực hiện một lần và ACK được gửi lại cho bản trùng.
8. **Đánh giá tải mạng:** kiểm tra tốc độ gửi, loss, RTT và queue; giảm tốc độ khi có dấu hiệu tắc nghẽn.

Một ACK không xuất hiện trong capture chưa đủ để kết luận DATA bị mất. Có thể DATA đã đến và được xử lý nhưng ACK bị mất; cũng có thể ACK đến sau thời gian chờ của máy khách. Cần quan sát cả hai chiều và đối chiếu message ID để xác định vị trí sự cố.

## 13. Những điều cần ghi nhớ

- UDP không tự cung cấp ACK, NACK, retransmission, sắp xếp thứ tự hay chống trùng lặp.
- ACK là thông điệp ứng dụng; cần định nghĩa nó xác nhận đã nhận, đã kiểm tra, đã xử lý hay đã lưu bền vững.
- NACK báo thiếu hoặc từ chối dữ liệu, nhưng NACK cũng có thể bị mất nên timeout vẫn cần thiết.
- Retransmission có thể tạo bản sao; dùng message ID/session ID và cơ chế chống trùng để tránh thực hiện tác vụ nhiều lần.
- Stop-and-wait dễ triển khai nhưng hạn chế thông lượng; sliding window cho phép nhiều thông điệp đang chờ ACK.
- Timeout cần tính đến RTT và biến thiên độ trễ; backoff và jitter giúp giảm retransmission đồng loạt.
- Sequence number, cumulative ACK, selective ACK và NACK hỗ trợ phát hiện khoảng trống hoặc dữ liệu đến sai thứ tự.
- Ứng dụng UDP phải tự quản lý flow control, congestion control, giới hạn retry, bảo mật ACK và trạng thái phiên.
- Khi chẩn đoán, bắt gói cả hai chiều và đối chiếu DATA/ACK/NACK theo session ID, message ID và thời gian.

Thiết kế độ tin cậy trên UDP là thiết kế một giao thức ứng dụng có trạng thái rõ ràng. Hãy xác định ACK cam kết điều gì, cách phát hiện mất dữ liệu, cách nhận diện bản trùng và cách giảm tốc độ khi mạng tắc nghẽn trước khi triển khai retransmission.
