# ACK xác nhận TCP đã nhận dữ liệu, chưa chứng minh nghiệp vụ hoàn tất

Trong TCP, ACK (*acknowledgment*) xác nhận tiến độ nhận byte trong luồng dữ liệu. Khi máy khách gửi dữ liệu và nhận được ACK, điều đó cho biết ngăn xếp TCP ở đầu bên kia đã nhận phần sequence space tương ứng. ACK **không chứng minh ứng dụng đã đọc dữ liệu, đã xử lý yêu cầu, hay đã lưu kết quả bền vững**.

Sự khác biệt này rất quan trọng khi thiết kế API, truyền tệp, xử lý thanh toán, tạo đơn hàng hoặc gửi lệnh làm thay đổi dữ liệu. Muốn biết một thao tác nghiệp vụ đã hoàn tất, ứng dụng cần một phản hồi ở tầng ứng dụng với ý nghĩa được định nghĩa rõ ràng. Nếu phản hồi bị mất, hệ thống còn phải xử lý khả năng máy chủ đã thực hiện thao tác nhưng máy khách chưa biết kết quả.

## 1. Ba mức xác nhận có ý nghĩa khác nhau

Khi gửi một yêu cầu qua TCP, có thể phân biệt ba mức xác nhận:

| Mức | Tín hiệu | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|---|
| Gửi ở máy khách | `send()` hoặc `sendall()` trả về thành công | Dữ liệu đã được chấp nhận vào bộ đệm gửi của hệ điều hành ở máy khách (theo ngữ nghĩa API) | Máy chủ đã nhận, ứng dụng máy chủ đã đọc hoặc nghiệp vụ đã hoàn tất |
| Nhận ở TCP phía máy chủ | Máy khách nhận TCP ACK bao phủ các byte đã gửi | Ngăn xếp TCP ở đầu kia đã xác nhận phần byte tương ứng trong luồng | Ứng dụng đã đọc, xác thực, xử lý hoặc lưu dữ liệu |
| Xác nhận ở ứng dụng | Máy khách nhận phản hồi ứng dụng tương ứng với yêu cầu | Điều mà giao thức ứng dụng cam kết trong phản hồi, ví dụ đã tiếp nhận, đã xử lý hoặc đã commit | Các bảo đảm mạnh hơn nội dung phản hồi, chẳng hạn tính bền vững nếu giao thức không cam kết điều đó |

Không nên dùng ba tín hiệu này thay thế cho nhau. `send()` thành công chỉ nói về phía gửi cục bộ. TCP ACK nói về việc nhận dữ liệu ở tầng TCP. Phản hồi ứng dụng mới có thể xác nhận trạng thái xử lý mà ứng dụng quan tâm.

## 2. TCP ACK xác nhận điều gì?

TCP đánh số theo byte. Trường `Acknowledgment Number` khi cờ ACK được bật thường chứa số thứ tự của byte tiếp theo mà bên gửi ACK đang mong đợi. Vì vậy, ACK cộng dồn xác nhận rằng tất cả byte liên tục trước số đó đã được nhận ở tầng TCP.

Ví dụ, máy khách gửi 500 byte bắt đầu tại `Sequence Number = 1000`. Dải byte được gửi là 1000–1499. Nếu máy chủ nhận liên tục đủ dữ liệu, nó có thể gửi `ACK = 1500`:

```text
Máy khách -> Máy chủ
  Data: Seq = 1000, Length = 500

Máy chủ -> Máy khách
  ACK: Ack = 1500
```

ACK `1500` cho biết vị trí tiếp theo mà TCP phía máy chủ đang chờ. Nó xác nhận sequence space đến byte 1499, nhưng không cho biết ứng dụng máy chủ đã gọi `recv()`, đã phân tích nội dung hay đã thực hiện thao tác nào.

Trong triển khai thông thường, TCP có thể xác nhận dữ liệu sau khi ngăn xếp TCP đã tiếp nhận và lưu dữ liệu trong bộ đệm nhận của kernel. Ứng dụng có thể chưa được lập lịch để chạy hoặc chưa đọc byte đó. Bộ đệm này thường nằm trong bộ nhớ; ACK không tự tạo cam kết rằng dữ liệu đã được ghi xuống đĩa hoặc sẽ còn tồn tại sau khi máy chủ mất điện hay khởi động lại.

ACK cũng không nhất thiết xuất hiện thành một packet riêng ngay sau mỗi packet dữ liệu. TCP có thể trì hoãn ACK trong giới hạn giao thức, gộp xác nhận cho nhiều segment hoặc mang ACK cùng dữ liệu đi theo chiều ngược lại. Cần đọc trường ACK và ngữ cảnh luồng thay vì giả định một packet gửi luôn có một packet ACK riêng tương ứng.

## 3. Vì sao ACK không chứng minh ứng dụng đã xử lý dữ liệu?

TCP và ứng dụng có trách nhiệm khác nhau:

- TCP nhận segment, kiểm tra checksum, sắp xếp byte theo sequence number, xử lý dữ liệu trùng lặp và cung cấp luồng byte có thứ tự cho ứng dụng.
- Ứng dụng đọc byte từ socket, giải mã định dạng thông điệp, kiểm tra quyền và dữ liệu, rồi thực hiện logic nghiệp vụ.
- Hệ thống lưu trữ hoặc dịch vụ phụ trợ có thể cần ghi dữ liệu, commit transaction, phát sự kiện hoặc cập nhật một hệ thống khác.

Các bước sau ACK có thể vẫn chưa diễn ra. Ví dụ, máy chủ nhận đủ byte của yêu cầu tạo đơn hàng và TCP gửi ACK. Tiến trình ứng dụng có thể đang bận, chưa đọc socket, từ chối dữ liệu do sai định dạng, hoặc đọc xong nhưng gặp lỗi khi ghi cơ sở dữ liệu.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant T as TCP phía máy chủ
    participant A as Ứng dụng máy chủ
    participant DB as Cơ sở dữ liệu
    C->>T: Gửi byte của yêu cầu
    T-->>C: TCP ACK xác nhận byte đã nhận
    Note over C,T: ACK không xác nhận xử lý nghiệp vụ
    T->>A: Cung cấp byte qua socket khi ứng dụng đọc
    A->>A: Giải mã, xác thực và kiểm tra yêu cầu
    A->>DB: Thực hiện cập nhật
    DB-->>A: Commit thành công
    A-->>C: Phản hồi ứng dụng: đã hoàn tất
```

Sơ đồ minh họa một trường hợp trong đó ứng dụng chỉ trả phản hồi thành công sau khi cơ sở dữ liệu commit. Một ứng dụng khác có thể phản hồi sớm hơn, chẳng hạn ngay khi đã xếp công việc vào hàng đợi. Cả hai cách đều có thể hợp lệ nếu giao thức nói rõ ý nghĩa của trạng thái trả về.

## 4. Phản hồi ứng dụng phải nói rõ mức hoàn tất

Phản hồi ứng dụng không tự động có nghĩa là nghiệp vụ đã hoàn tất. Ý nghĩa phụ thuộc vào hợp đồng của giao thức. Hãy phân biệt ít nhất các trạng thái sau:

| Trạng thái phản hồi | Ý nghĩa nên quy định |
|---|---|
| `received` | Ứng dụng đã nhận được thông điệp ở tầng ứng dụng |
| `validated` | Cấu trúc, quyền và các điều kiện đầu vào đã được kiểm tra |
| `accepted` hoặc `queued` | Công việc đã được tiếp nhận hoặc đưa vào hàng đợi; có thể chưa thực thi xong |
| `processing` | Công việc đang được xử lý |
| `committed` hoặc `completed` | Thao tác đã đạt điều kiện hoàn tất được định nghĩa, ví dụ transaction đã commit |
| `rejected` hoặc `failed` | Ứng dụng từ chối hoặc không thể hoàn tất thao tác; phản hồi nên có mã lỗi và thông tin phù hợp |

Ví dụ, nếu máy chủ trả `202 Accepted`, ứng dụng thường chỉ cam kết đã tiếp nhận yêu cầu để xử lý bất đồng bộ. Máy khách cần một cơ chế tra cứu trạng thái hoặc nhận thông báo kết quả sau đó. Nếu máy chủ trả `committed`, hợp đồng phải xác định chính xác dữ liệu nào đã được commit và mức bền vững nào được bảo đảm.

Với một thao tác quan trọng, phản hồi nên gắn với mã yêu cầu duy nhất để máy khách biết phản hồi thuộc thao tác nào. Không nên chỉ trả một thông điệp chung như `OK` nếu kết nối có thể mang nhiều yêu cầu đang chờ đồng thời.

## 5. Tình huống khó: máy chủ đã commit nhưng phản hồi bị mất

Một vấn đề thường gặp là máy khách không nhận được phản hồi và không biết yêu cầu đã được thực hiện hay chưa. Hãy xét trình tự:

1. Máy khách gửi yêu cầu tạo đơn hàng.
2. TCP phía máy chủ nhận byte và gửi ACK.
3. Ứng dụng máy chủ tạo đơn hàng và commit transaction thành công.
4. Máy chủ gửi phản hồi `committed`.
5. Phản hồi ứng dụng bị mất do kết nối đứt hoặc máy khách timeout.

Từ góc nhìn máy khách, kết quả đang **chưa xác định**. Máy khách biết TCP đã xác nhận dữ liệu, nhưng không nhận được phản hồi nghiệp vụ. Nếu gửi lại yêu cầu như một thao tác mới, máy chủ có thể tạo đơn hàng thứ hai.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    participant DB as Cơ sở dữ liệu
    C->>S: Yêu cầu tạo đơn hàng (request_id = R42)
    S-->>C: TCP ACK
    S->>DB: Tạo đơn hàng và commit
    DB-->>S: Commit thành công
    S-->>C: Phản hồi committed (R42)
    Note over C: Phản hồi bị mất; máy khách timeout
    C->>S: Gửi lại yêu cầu với request_id = R42
    S->>DB: Tra cứu request_id = R42
    DB-->>S: Đã xử lý, trả kết quả đã lưu
    S-->>C: Phản hồi committed (R42)
```

TCP retransmission tự xử lý việc truyền lại segment chưa được xác nhận trong một kết nối đang hoạt động. Nhưng nếu kết nối đã thất bại và ứng dụng tạo yêu cầu mới, TCP không thể tự biết hai yêu cầu ở hai kết nối là cùng một thao tác nghiệp vụ. Việc nhận diện và xử lý lặp phải được thực hiện ở tầng ứng dụng.

## 6. Dùng request ID và tính idempotent để xử lý retry

Với thao tác có tác dụng phụ như tạo đơn hàng, trừ tiền hoặc tạo tài nguyên, ứng dụng nên thiết kế cơ chế chống thực hiện trùng. Một cách phổ biến là dùng **idempotency key** hoặc `request_id` duy nhất cho mỗi thao tác logic.

Quy trình ở phía máy khách:

1. Tạo một `request_id` cho thao tác mới.
2. Gửi yêu cầu kèm `request_id`.
3. Chờ phản hồi ứng dụng có cùng `request_id`.
4. Nếu timeout hoặc kết nối đứt trước khi nhận phản hồi, coi kết quả là chưa xác định.
5. Tra cứu trạng thái hoặc gửi lại cùng yêu cầu với **cùng `request_id`** theo chính sách retry của API.

Quy trình phía máy chủ:

1. Kiểm tra `request_id` đã được xử lý hay chưa.
2. Nếu đã xử lý, trả lại kết quả đã lưu thay vì thực hiện tác dụng phụ lần nữa.
3. Nếu chưa xử lý, xác thực và thực hiện thao tác.
4. Lưu kết quả gắn với `request_id` một cách nhất quán với thay đổi nghiệp vụ, rồi commit.
5. Chỉ sau khi đạt điều kiện hoàn tất đã định nghĩa, trả phản hồi tương ứng.

Ví dụ thông điệp dạng JSON:

```json
{
  "type": "request",
  "request_id": "R42",
  "operation": "create_order",
  "payload": {
    "product_id": "P17",
    "quantity": 2
  }
}
```

Phản hồi có thể là:

```json
{
  "type": "result",
  "request_id": "R42",
  "status": "committed",
  "order_id": "O9001"
}
```

Nếu máy khách gửi lại `R42`, máy chủ trả cùng kết quả `O9001`. Nếu đây là `request_id` mới, máy chủ có thể coi đó là thao tác mới theo hợp đồng API.

Để chống trùng thực sự, việc ghi nhận `request_id` và commit thay đổi nghiệp vụ cần được thiết kế nhất quán. Nếu lưu dấu đã xử lý ở một bước tách rời, máy chủ có thể gặp lỗi giữa hai bước và vẫn tạo kết quả không nhất quán. Với thao tác trải qua nhiều dịch vụ, cần cơ chế phối hợp như transactional outbox, workflow có trạng thái hoặc quy trình bù trừ tùy yêu cầu.

Idempotency không có nghĩa mọi yêu cầu đều chạy đúng một lần ở mọi tầng. Nó giúp nhiều lần gửi cùng một thao tác logic tạo ra kết quả nghiệp vụ tương đương theo hợp đồng đã định nghĩa. Hệ thống vẫn cần thời hạn lưu idempotency key, phạm vi khóa, kiểm tra nội dung yêu cầu trùng khớp và cách xử lý hai request cùng đến đồng thời.

## 7. Phản hồi thành công nên được gửi ở thời điểm nào?

Thời điểm trả phản hồi phụ thuộc vào điều mà bên gọi cần biết:

| Mục tiêu | Thời điểm có thể trả phản hồi | Nội dung cam kết |
|---|---|---|
| Xác nhận đã nhận thông điệp | Sau khi ứng dụng đọc và giải mã thông điệp | Ứng dụng đã nhận thông điệp; chưa cam kết thực hiện |
| Xác nhận đã đưa vào hàng đợi | Sau khi hệ thống hàng đợi xác nhận tiếp nhận theo chính sách lưu trữ của nó | Công việc sẽ được xử lý theo bảo đảm của hàng đợi; chưa chắc đã hoàn tất |
| Xác nhận xử lý xong | Sau khi logic xử lý hoàn tất | Công việc đã hoàn tất theo định nghĩa của dịch vụ |
| Xác nhận dữ liệu đã commit | Sau khi transaction commit và đạt yêu cầu bền vững của hệ thống lưu trữ | Thay đổi đã commit theo chính sách durability đã công bố |

Không nên trả trạng thái `completed` ngay sau khi chỉ nhận byte hoặc xếp công việc vào hàng đợi. Nếu hệ thống xử lý bất đồng bộ, hãy trả trạng thái `accepted` kèm mã công việc, rồi cung cấp endpoint hoặc thông điệp riêng để tra cứu trạng thái cuối.

Đối với cơ sở dữ liệu, `COMMIT` thường có nghĩa transaction đã được xác nhận bởi hệ quản trị cơ sở dữ liệu. Mức bền vững sau sự cố còn phụ thuộc cấu hình durability, replication và chính sách xác nhận của hệ thống. Phản hồi ứng dụng cần diễn đạt đúng cam kết thực tế.

## 8. Phân biệt ACK TCP, ACK ứng dụng và xác nhận lưu trữ

| Tín hiệu | Tầng | Ví dụ | Dùng để quyết định điều gì? |
|---|---|---|---|
| TCP ACK | Transport | `Ack = 1500` | TCP đã nhận liên tục byte đến vị trí trước 1500 |
| ACK ứng dụng | Application | `received`, `accepted` | Ứng dụng đã tiếp nhận hoặc chấp nhận thông điệp theo định nghĩa |
| Kết quả nghiệp vụ | Application | `completed`, `rejected`, `committed` | Trạng thái xử lý của thao tác nghiệp vụ |
| Xác nhận lưu trữ | Storage/service | Commit hoặc durable write confirmation | Dữ liệu đã đạt mức lưu trữ mà hệ thống cam kết |

Các tín hiệu này có thể xuất hiện trong cùng một kết nối TCP nhưng có ý nghĩa riêng. Ví dụ, TCP ACK có thể đến trước phản hồi ứng dụng. Phản hồi `accepted` có thể đến trước khi worker xử lý xong. Phản hồi `committed` chỉ có ý nghĩa mạnh khi dịch vụ thực sự gửi nó sau điều kiện commit đã quy định.

## 9. TCP ACK, timeout và retry ở tầng ứng dụng

Khi ứng dụng không nhận được phản hồi, có một số tình huống khác nhau:

| Tình huống | Điều máy khách biết | Hướng xử lý |
|---|---|---|
| `send()` thất bại ngay | Dữ liệu không được API chấp nhận đầy đủ; mức đã gửi cần xét theo API và số byte trả về | Xử lý lỗi cục bộ, không giả định yêu cầu đã đến máy chủ |
| `send()` thành công nhưng không quan sát được TCP ACK | Chưa có bằng chứng từ ACK ở capture; dữ liệu có thể đang trên đường hoặc ACK bị mất | Để TCP xử lý retransmission trong kết nối; điều tra kết nối nếu timeout |
| TCP ACK đã đến nhưng không có phản hồi ứng dụng | TCP phía kia đã xác nhận byte; trạng thái nghiệp vụ chưa biết | Chờ theo timeout hợp lý, tra cứu trạng thái hoặc retry có idempotency |
| Máy chủ trả `accepted` | Yêu cầu đã được tiếp nhận theo hợp đồng | Theo dõi mã công việc đến trạng thái cuối nếu cần |
| Kết nối đứt sau khi gửi yêu cầu, trước phản hồi cuối | Kết quả có thể chưa xác định, kể cả khi máy chủ đã commit | Tra cứu hoặc gửi lại cùng request ID; tránh tạo thao tác mới không kiểm soát |

Không nên cố điều khiển retry nghiệp vụ chỉ bằng cách quan sát TCP ACK. TCP có thể retransmit segment trong cùng kết nối, nhưng retry ở tầng ứng dụng là một quyết định khác và phải tính đến tác dụng phụ của yêu cầu.

## 10. Ví dụ luồng trao đổi có xác nhận nghiệp vụ

Giả sử máy khách gửi yêu cầu lưu một tài liệu. Giao thức ứng dụng định nghĩa:

- `request_id`: mã duy nhất của thao tác logic.
- `accepted`: máy chủ đã kiểm tra và đưa tài liệu vào hàng đợi xử lý.
- `completed`: tài liệu đã được ghi và xác nhận theo chính sách lưu trữ của dịch vụ.
- `failed`: thao tác không hoàn tất, có mã lỗi có thể xử lý.

Một luồng có thể diễn ra như sau:

```text
Máy khách                         Máy chủ
   |                                 |
   |--- request R42 ---------------->| TCP nhận byte
   |<-- TCP ACK ----------------------| Xác nhận sequence space
   |<-- accepted: R42 ---------------| Ứng dụng tiếp nhận
   |                                 | Xử lý và lưu tài liệu
   |<-- completed: R42 --------------| Đạt điều kiện hoàn tất
   |                                 |
```

Nếu phản hồi `completed` bị mất, máy khách tra cứu `R42` hoặc gửi lại yêu cầu với `R42`. Máy chủ trả trạng thái đã lưu mà không tạo tài liệu thứ hai. Nếu phản hồi chỉ là `accepted`, máy khách vẫn cần theo dõi trạng thái công việc.

TCP là giao thức luồng byte, không bảo toàn ranh giới thông điệp ứng dụng. Khi xây dựng giao thức như ví dụ trên, cần dùng framing rõ ràng, chẳng hạn độ dài tiền tố, delimiter hoặc định dạng frame có header. Không được giả định một lần `send()` tương ứng một lần `recv()` hoặc một packet TCP.

## 11. Quan sát bằng Wireshark và log ứng dụng

### Trong Wireshark

Để xem ACK ở tầng TCP:

```text
tcp.flags.ack == 1
tcp.len > 0
tcp.analysis.retransmission
tcp.stream == 0
```

Chọn packet và đối chiếu `Sequence Number`, `Acknowledgment Number`, `TCP Segment Len`, địa chỉ/cổng và timestamp. Nếu ACK tiến lên đến byte tiếp theo sau dữ liệu, TCP đã xác nhận sequence space tương ứng. Wireshark không thể từ trường ACK suy ra ứng dụng đã commit nghiệp vụ.

### Đối chiếu với log ứng dụng

Một cách điều tra hữu ích là ghi cùng `request_id` ở máy khách và máy chủ tại các mốc:

1. Máy khách tạo và gửi yêu cầu.
2. Máy chủ đọc và giải mã yêu cầu.
3. Máy chủ xác thực và chấp nhận hoặc từ chối.
4. Worker bắt đầu và kết thúc xử lý.
5. Cơ sở dữ liệu commit hoặc trả lỗi.
6. Máy chủ tạo và gửi phản hồi.
7. Máy khách nhận và kiểm tra phản hồi.

Khi ghép log với packet capture, có thể phân biệt sự cố vận chuyển với sự cố xử lý. Ví dụ, capture cho thấy TCP ACK đến nhưng log máy chủ chưa có sự kiện xử lý thường hướng điều tra vào hàng đợi socket, lịch chạy ứng dụng hoặc tiến trình đọc dữ liệu. Nếu log cho thấy đã commit nhưng máy khách timeout, hãy kiểm tra đường trả phản hồi và cơ chế retry/idempotency.

Tránh ghi dữ liệu nhạy cảm hoặc toàn bộ payload vào log nếu không cần thiết. `request_id`, trạng thái, thời điểm và mã lỗi thường đủ để liên kết các bước mà không làm lộ nội dung nghiệp vụ.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| `send()` thành công nghĩa là máy chủ đã nhận dữ liệu | Nó thường chỉ cho biết dữ liệu đã được chấp nhận vào bộ đệm gửi cục bộ. |
| TCP ACK nghĩa là ứng dụng đã đọc yêu cầu | ACK xác nhận byte ở tầng TCP; ứng dụng có thể chưa đọc socket. |
| TCP ACK nghĩa là dữ liệu đã được lưu xuống đĩa | ACK không cam kết dữ liệu đã được ghi bền vững. |
| Không nhận được phản hồi nghĩa là máy chủ chưa thực hiện yêu cầu | Máy chủ có thể đã commit nhưng phản hồi bị mất. |
| Retry sau timeout luôn an toàn | Retry thao tác có tác dụng phụ có thể tạo kết quả trùng nếu không có idempotency. |
| Phản hồi `accepted` nghĩa là xử lý xong | `accepted` thường chỉ xác nhận tiếp nhận; cần theo dõi trạng thái cuối. |
| TCP bảo đảm một lần thực hiện nghiệp vụ đúng một lần | TCP bảo đảm luồng byte tin cậy trong kết nối; tính duy nhất của thao tác phải được thiết kế ở tầng ứng dụng. |

## 13. Tự kiểm tra

1. **Máy khách gửi 100 byte và nhận ACK xác nhận đủ 100 byte.** Có thể kết luận TCP phía máy chủ đã xác nhận các byte đó; chưa thể kết luận ứng dụng đã xử lý yêu cầu.
2. **`sendall()` trả về nhưng máy chủ chưa đọc socket.** Điều này vẫn có thể xảy ra vì dữ liệu đã được chấp nhận vào bộ đệm gửi cục bộ.
3. **Máy chủ gửi `accepted` ngay sau khi đưa công việc vào queue.** Máy khách biết công việc đã được tiếp nhận theo hợp đồng, nhưng chưa biết kết quả xử lý cuối.
4. **Máy chủ commit đơn hàng rồi phản hồi bị mất.** Máy khách không thể suy ra thao tác thất bại; cần tra cứu hoặc retry bằng cùng idempotency key.
5. **Máy khách gửi lại cùng `request_id` sau timeout.** Máy chủ nên trả lại kết quả đã lưu nếu thao tác đó đã được xử lý, thay vì thực hiện tác dụng phụ lần nữa.
6. **Wireshark hiển thị `Ack = 1500`.** Đây là vị trí byte tiếp theo mà TCP đang mong đợi ở chiều được xác nhận, không phải mã xác nhận nghiệp vụ.

Khi đánh giá một yêu cầu TCP, hãy tách rõ dữ liệu đã được gửi từ máy khách, byte đã được TCP phía máy chủ xác nhận, thông điệp đã được ứng dụng tiếp nhận và thao tác đã đạt điều kiện hoàn tất hay chưa. Chỉ phản hồi ứng dụng với hợp đồng rõ ràng mới cho máy khách biết trạng thái nghiệp vụ; request ID và idempotency giúp xử lý an toàn khi phản hồi bị mất và cần retry.
