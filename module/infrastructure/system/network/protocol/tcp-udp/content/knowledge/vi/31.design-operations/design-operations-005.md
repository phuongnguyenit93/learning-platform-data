# Giữ ranh giới giữa xác nhận truyền tải và xác nhận nghiệp vụ

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta phân biệt TCP truyền luồng byte có kết nối với UDP chuyển datagram độc lập, cùng các đánh đổi về thứ tự, độ tin cậy và độ trễ. Khi thiết kế một dịch vụ mạng, có một ranh giới rất quan trọng: **xác nhận truyền tải** cho biết dữ liệu đã được tầng vận chuyển hoặc hệ điều hành tiếp nhận theo một mức nghĩa nhất định; **xác nhận nghiệp vụ** cho biết ứng dụng đã tiếp nhận, kiểm tra hoặc hoàn tất một hành động theo hợp đồng của hệ thống.

TCP ACK không có nghĩa server đã xử lý xong yêu cầu. UDP `sendto()` thành công cũng không chứng minh datagram đã đến máy nhận. Ngay cả khi server trả HTTP 200 hoặc gửi một ACK ở tầng ứng dụng, client vẫn cần biết ACK đó xác nhận điều gì: đã nhận byte, đã nhận message, đã chấp nhận yêu cầu, hay đã commit kết quả bền vững. Nếu trộn lẫn các mức xác nhận này, hệ thống dễ báo thành công quá sớm, mất dữ liệu khi lỗi, hoặc thực hiện một thao tác nhiều lần khi client retry.

## 1. Hai loại xác nhận trả lời hai câu hỏi khác nhau

Xác nhận truyền tải và xác nhận nghiệp vụ hoạt động ở các tầng khác nhau:

| Loại xác nhận | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Xác nhận truyền tải | Byte hoặc packet đã được tầng vận chuyển phía bên kia nhận theo cơ chế giao thức chưa? | TCP ACK xác nhận các byte trước một sequence number; QUIC ACK xác nhận packet number đã được nhận ở QUIC peer. |
| Xác nhận ở API/socket | Hệ điều hành cục bộ đã chấp nhận dữ liệu để gửi hoặc ứng dụng đã đọc dữ liệu khỏi socket chưa? | `send()`/`sendall()` trả về; `recv()` trả byte cho tiến trình. |
| Xác nhận nhận message | Ứng dụng đích đã nhận và nhận diện một message hoàn chỉnh chưa? | Ứng dụng gửi `ACK message_id=... received`. |
| Xác nhận chấp nhận | Ứng dụng đã kiểm tra sơ bộ và nhận trách nhiệm xử lý yêu cầu chưa? | Phản hồi `ACCEPTED` hoặc HTTP `202 Accepted`. |
| Xác nhận hoàn tất nghiệp vụ | Hành động đã hoàn tất theo điều kiện nghiệp vụ chưa? | Đơn hàng đã được tạo, giao dịch đã commit hoặc tác vụ đã hoàn thành. |
| Xác nhận bền vững | Kết quả đã được ghi vào nơi lưu trữ bền vững theo cam kết của hệ thống chưa? | Transaction database đã commit hoặc message đã được ghi vào durable queue. |

Một phản hồi có thể xác nhận nhiều mức cùng lúc, nhưng hợp đồng phải nói rõ. Ví dụ, phản hồi `ACCEPTED` có thể chỉ có nghĩa server đã đưa công việc vào queue; nó không có nghĩa công việc đã hoàn tất.

## 2. TCP ACK xác nhận byte, không xác nhận nghiệp vụ

TCP là giao thức truyền luồng byte tin cậy và đúng thứ tự. Mỗi byte trong luồng có sequence number. ACK thường mang acknowledgment number cho biết byte tiếp theo mà bên nhận mong đợi, qua đó xác nhận một dải byte liên tục đã được nhận ở tầng TCP.

Ví dụ:

```text
Client                                      Server
  |                                            |
  |--- TCP segment: Seq=1001, Len=100 -------->|
  |<-- ACK=1101 -------------------------------|
  |                                            |
  |--- application request bytes ------------>|
  |                                            |
  |        server application xử lý            |
  |        validate / database / commit         |
  |                                            |
  |<-- application response ------------------|
```

ACK `1101` cho biết TCP phía nhận đã nhận các byte đến `1100` theo luồng. Nó không cho biết:

- Tiến trình server đã gọi `recv()` và đọc các byte đó chưa.
- Server đã ghép đủ một thông điệp ứng dụng chưa.
- Parser đã chấp nhận định dạng và dữ liệu chưa.
- Quyền truy cập và điều kiện nghiệp vụ đã được kiểm tra chưa.
- Database đã commit hoặc message đã được ghi bền vững chưa.
- Hành động có tạo ra kết quả mà người dùng mong muốn hay không.

TCP stack có thể ACK dữ liệu trước khi ứng dụng đọc nó. Dữ liệu được giữ trong receive buffer của kernel; tiến trình server có thể đang bận, bị treo hoặc chưa được scheduler chạy. Vì vậy, không được dùng packet ACK để cập nhật trạng thái nghiệp vụ thành “đã xử lý”.

### `send()` và `sendall()` cũng không phải ACK từ server

Trong socket API, `send()` thường cho biết số byte đã được chấp nhận vào đường gửi của socket cục bộ. `sendall()` cố gắng gửi hết buffer được cung cấp hoặc báo lỗi. Cả hai đều không đợi server xác nhận nghiệp vụ. Việc `sendall()` trả về thành công không chứng minh server đã nhận, đọc, xử lý hoặc commit request.

Tương tự, `recv()` trả byte cho tiến trình client chỉ chứng minh client đã đọc dữ liệu từ socket. Ý nghĩa của response vẫn do giao thức ứng dụng định nghĩa.

## 3. UDP không có ACK truyền tải tích hợp

UDP gửi từng datagram độc lập. Khi `sendto()` trả về thành công, điều đó thường chỉ cho biết hệ điều hành cục bộ đã chấp nhận datagram để gửi. UDP không có handshake, sequence number, ACK, retransmission hoặc bảo đảm giao hàng tích hợp như TCP.

Nếu ứng dụng cần biết datagram đã đến nơi, nó phải định nghĩa phản hồi ở tầng ứng dụng. Ví dụ:

```text
Client                                      Server
  |                                            |
  |--- DATA id=7, payload=... ---------------->|
  |                                            |
  |<-- ACK id=7, status=RECEIVED --------------|
  |                                            |
```

Nhưng ACK UDP cũng là một datagram và có thể bị mất. Client có thể phải timeout và gửi lại DATA; server có thể nhận cùng một message nhiều lần. Vì vậy, ACK ở tầng ứng dụng cần đi cùng message ID ổn định, cơ chế chống trùng và quy tắc retry.

Một UDP ACK chỉ có ý nghĩa theo hợp đồng được ứng dụng định nghĩa. `ACK status=RECEIVED` khác với `ACK status=COMMITTED`. Nếu server chỉ nhận datagram vào bộ nhớ tạm rồi gửi `COMMITTED`, nhưng máy bị mất điện trước khi ghi bền vững, phản hồi đã nói quá mức so với thực tế.

## 4. Định nghĩa rõ trạng thái mà ACK xác nhận

Một giao thức ứng dụng nên dùng các trạng thái có ý nghĩa rõ ràng thay vì một ACK chung chung. Ví dụ với một tác vụ bất đồng bộ:

| Trạng thái | Ý nghĩa đề xuất | Client có thể suy ra |
|---|---|---|
| `RECEIVED` | Message đã được ứng dụng nhận và parse đủ để nhận diện. | Server biết message đã đến tầng ứng dụng; chưa chắc đã chấp nhận. |
| `REJECTED` | Message bị từ chối do định dạng, xác thực hoặc điều kiện nghiệp vụ. | Không nên retry nguyên trạng nếu lỗi không tạm thời. |
| `ACCEPTED` | Yêu cầu hợp lệ sơ bộ và đã được nhận vào quy trình xử lý. | Công việc sẽ được xử lý theo chính sách đã công bố; chưa hoàn tất. |
| `PROCESSING` | Tác vụ đang được thực hiện. | Client có thể truy vấn trạng thái sau; không nên tạo tác vụ mới. |
| `COMMITTED` | Thay đổi nghiệp vụ đã commit theo định nghĩa lưu trữ của hệ thống. | Kết quả đã đạt điểm commit được cam kết. |
| `COMPLETED` | Toàn bộ công việc đã hoàn tất theo hợp đồng, có thể bao gồm bước phụ trợ. | Client có thể trình bày kết quả cuối cùng. |
| `FAILED` | Tác vụ đã kết thúc thất bại. | Client cần đọc mã lỗi và quyết định có thể thử lại hay không. |

Không phải hệ thống nào cũng cần mọi trạng thái. Hãy chọn mức tối thiểu nhưng diễn đạt chính xác. Nếu server gửi `ACCEPTED`, nên cung cấp request ID hoặc operation ID để client truy vấn kết quả sau.

### ACK nên gắn với message ID hoặc operation ID

Không nên ghép ACK chỉ bằng địa chỉ IP/cổng nguồn hoặc thời điểm nhận. TCP có thể mang nhiều message trên cùng một connection; UDP có thể có nhiều datagram từ nhiều peer và datagram có thể đến sai thứ tự.

Một envelope ứng dụng có thể có dạng:

```json
{
  "message_id": "01J9M8K4V2A7",
  "operation_id": "order-4821",
  "type": "CREATE_ORDER",
  "payload": {
    "item": "book",
    "quantity": 2
  }
}
```

Phản hồi tương ứng:

```json
{
  "message_id": "01J9M8K4V2A7",
  "operation_id": "order-4821",
  "status": "COMMITTED",
  "result": {
    "order_id": "order-4821"
  }
}
```

`message_id` dùng để nhận diện lần gửi logic và phát hiện bản lặp. `operation_id` nhận diện hành động nghiệp vụ. Khi retry cùng một hành động, client phải giữ ID ổn định; tạo ID mới mỗi lần retry sẽ khiến server khó biết đó là cùng một thao tác.

## 5. Thời điểm gửi ACK ảnh hưởng độ tin cậy

Một quyết định quan trọng là server gửi ACK trước hay sau khi hoàn thành bước xử lý cần được bảo đảm.

### Gửi ACK ngay khi nhận dữ liệu

```text
Nhận message
    |
    v
Gửi ACK RECEIVED
    |
    v
Xử lý nghiệp vụ
    |
    v
Commit kết quả
```

Ưu điểm là client biết server đã nhận message sớm và có thể dừng retry dữ liệu. Nhưng nếu server crash sau ACK mà trước khi lưu message bền vững, message có thể mất. Mô hình này chỉ phù hợp nếu ACK có nghĩa “đã nhận tạm thời” và hệ thống chấp nhận rủi ro đó, hoặc message đã được lưu bền vững trước khi ACK.

### Gửi ACK sau khi commit

```text
Nhận message
    |
    v
Validate và xử lý
    |
    v
Commit kết quả bền vững
    |
    v
Gửi ACK COMMITTED
```

Client chỉ nhận xác nhận hoàn tất sau điểm commit. Nếu server commit thành công nhưng response bị mất trên đường về, client không biết kết quả và có thể retry. Do đó, server vẫn cần idempotency hoặc deduplication để retry không tạo tác dụng phụ lần thứ hai.

### Gửi ACK sau khi đưa vào durable queue

Một hệ thống xử lý nền có thể ghi message vào queue bền vững rồi trả `ACCEPTED`:

```text
Client gửi request
       |
       v
API validate request
       |
       v
Ghi message vào durable queue
       |
       v
Trả ACCEPTED + operation_id
       |
       v
Worker lấy message và xử lý
       |
       v
Commit kết quả nghiệp vụ
       |
       v
Trạng thái COMPLETED / FAILED
```

Điều kiện quan trọng là queue phải thực sự bền vững theo cam kết của hệ thống. Nếu chỉ ghi vào RAM rồi trả `ACCEPTED`, server restart có thể làm mất công việc. Client cũng cần API hoặc kênh sự kiện để truy vấn trạng thái cuối cùng.

## 6. Tình huống kinh điển: server commit nhưng ACK bị mất

Giả sử client gửi yêu cầu tạo đơn hàng `order-4821`. Server xử lý và commit đơn hàng, nhưng response bị mất trước khi đến client:

```text
Client                                      Server
  |                                            |
  |--- CREATE order-4821 --------------------->|
  |                                            | validate
  |                                            | commit order
  |<-- COMMITTED (response bị mất) --X          |
  |                                            |
  | timeout                                    |
  |--- retry CREATE order-4821 -------------->|
  |                                            |
```

Client không thể phân biệt hai trường hợp chỉ từ timeout:

1. Server chưa nhận hoặc chưa commit request.
2. Server đã commit nhưng response bị mất.

Đây là trạng thái kết quả không chắc chắn (ambiguous outcome). Nếu client gửi lại một yêu cầu tạo đơn hàng mới mà server không có cơ chế chống trùng, có thể tạo hai đơn hàng.

Giải pháp là gửi lại cùng `operation_id`/idempotency key. Server tra cứu kết quả đã ghi nhận; nếu thao tác đã commit, trả lại kết quả cũ thay vì thực hiện lại.

## 7. Idempotency và deduplication

Một thao tác là **idempotent** nếu thực hiện nhiều lần với cùng đầu vào logic vẫn cho kết quả tương đương với thực hiện một lần. Ví dụ, đặt trạng thái thiết bị thành `OFF` có thể idempotent; thao tác “giảm số dư 100” thường không idempotent nếu lặp lại.

### Idempotency key

Client tạo một key duy nhất cho một thao tác logic và dùng lại key đó trong mọi lần retry:

```http
POST /orders
Idempotency-Key: order-request-4821
Content-Type: application/json

{"item":"book","quantity":2}
```

Server lưu key cùng trạng thái và kết quả. Khi nhận lại cùng key:

- Nếu đang xử lý, trả trạng thái đang xử lý hoặc một response retryable theo hợp đồng.
- Nếu đã hoàn tất, trả lại kết quả đã lưu.
- Nếu key được dùng với payload khác, từ chối để tránh tái sử dụng key sai mục đích.
- Nếu chưa từng thấy key, tạo bản ghi và xử lý thao tác theo transaction phù hợp.

Ví dụ logic:

```text
handle(request):
    key = request.idempotency_key

    begin transaction
      existing = lookup key

      if existing is COMPLETED:
          return existing.result

      if existing is PROCESSING:
          return PROCESSING(existing.operation_id)

      insert key, payload_hash, PROCESSING
      apply business change
      save result and mark COMPLETED
    commit transaction

    return saved result
```

Đoạn trên là pseudocode. Trong triển khai thực tế, việc kiểm tra key, ghi trạng thái và áp dụng thay đổi phải được bảo vệ bằng transaction, unique constraint hoặc cơ chế đồng bộ tương đương để hai request đồng thời không cùng tạo thao tác. Cần lưu payload hash để phát hiện cùng key nhưng khác nội dung.

### Deduplication window

Server không thể giữ mọi message ID vô thời hạn trong hệ thống không giới hạn. Cần quy định thời gian lưu deduplication record dựa trên thời gian retry tối đa, thời hạn nghiệp vụ và yêu cầu audit. Nếu record hết hạn quá sớm, một retry muộn có thể bị xem như thao tác mới.

Với lệnh có tác dụng lâu dài hoặc giá trị cao, có thể cần lưu idempotency record theo vòng đời nghiệp vụ thay vì chỉ vài phút. Việc xóa record phải có chính sách và được kiểm thử với retry đến muộn.

## 8. Delivery semantics: at-most-once, at-least-once và effectively-once

Các hệ thống thường mô tả cách giao message bằng một trong các ngữ nghĩa sau:

| Ngữ nghĩa | Đặc điểm | Đánh đổi |
|---|---|---|
| At-most-once | Không xử lý lặp; message có thể bị mất nếu không retry. | Tránh duplicate nhưng không bảo đảm mọi yêu cầu được xử lý. |
| At-least-once | Retry cho đến khi có xác nhận hoặc hết chính sách; message có thể đến nhiều lần. | Tăng khả năng xử lý thành công nhưng cần idempotency/deduplication. |
| Effectively-once | Có thể giao hoặc thực thi lại ở tầng vận chuyển, nhưng tác dụng nghiệp vụ được kiểm soát để chỉ xuất hiện một lần theo khóa/idempotency và transaction. | Cần thiết kế lưu trạng thái, transaction và xử lý crash cẩn thận. |

“Exactly once” tuyệt đối qua mạng phân tán rất khó để khẳng định nếu không định nghĩa ranh giới và giả định lỗi. Client có thể mất response sau khi server commit; server có thể crash giữa các bước; queue có thể redeliver. Nhiều hệ thống đạt hiệu quả tương đương exactly-once bằng cách cho phép delivery lặp nhưng làm thao tác idempotent và ghi nhận kết quả một cách nguyên tử.

## 9. TCP framing và application ACK

TCP cung cấp byte stream, nên ứng dụng cần framing để xác định message hoàn chỉnh. Có thể dùng delimiter hoặc length prefix. Khi parser đã ghép đủ message, server mới có thể gửi application ACK cho message ID tương ứng.

Ví dụ frame có length prefix:

```text
+----------------+------------------------------+
| Length (4 byte)| Message payload              |
+----------------+------------------------------+
```

Một kết nối TCP có thể mang nhiều message liên tiếp. TCP ACK không gắn với một message ID ứng dụng, vì vậy không thể dùng nó để xác định message nào đã được xử lý. Ứng dụng cần response chứa request ID hoặc correlation ID.

Ví dụ giao thức:

```text
Client -> Server: length=42, request_id=abc123, operation=...
Server -> Client: length=31, request_id=abc123, status=COMMITTED
```

Nếu kết nối bị đóng sau khi server commit nhưng trước khi response đến client, client có thể kết nối lại và gửi lại cùng request ID. Server tra cứu idempotency record để trả kết quả cũ.

## 10. UDP ACK, timeout và retry ở tầng ứng dụng

Một giao thức request/response UDP cần quy định ít nhất:

- Message ID hoặc sequence number để ghép phản hồi với yêu cầu.
- Timeout cho phản hồi.
- Số lần retry tối đa và deadline tổng thể.
- Backoff và jitter để nhiều client không retry đồng loạt.
- Cách server nhận diện message trùng và trả lại ACK/kết quả đã lưu.
- Quy tắc xử lý datagram đến sai thứ tự hoặc phản hồi đến muộn.
- Giới hạn kích thước, tốc độ và số trạng thái peer để tránh tiêu thụ tài nguyên không giới hạn.

Ví dụ luồng:

```text
Client                                      Server
  |                                            |
  |--- REQUEST id=abc ------------------------>|
  |                                            | xử lý và commit
  |<-- ACK id=abc status=COMMITTED -----X       | response bị mất
  |                                            |
  | timeout                                    |
  |--- REQUEST id=abc (retry) ---------------->|
  |                                            | tìm thấy id=abc
  |<-- ACK id=abc status=COMMITTED ------------| trả kết quả đã lưu
```

Client phải dùng lại `id=abc` khi retry. Nếu tạo ID mới, server có thể coi đó là một thao tác khác và thực hiện lại nghiệp vụ.

### Backoff và jitter

Nếu phản hồi chưa đến, client có thể retry theo exponential backoff, ví dụ tăng thời gian chờ sau mỗi lần thử và thêm jitter ngẫu nhiên trong một khoảng giới hạn. Điều này tránh hàng nghìn client cùng retry theo một nhịp cố định sau sự cố mạng.

Không retry vô hạn. Dùng deadline tổng thể, số lần thử tối đa và phân loại lỗi. Lỗi xác thực hoặc dữ liệu không hợp lệ thường không thể khắc phục bằng retry; lỗi tạm thời có thể thử lại theo chính sách. ACK đến sau deadline cũng cần quy tắc rõ: client có thể cập nhật trạng thái nếu ID khớp, nhưng không được tạo tác dụng phụ lần nữa.

## 11. HTTP response cũng cần ngữ nghĩa rõ

HTTP status code là phản hồi tầng ứng dụng, nhưng mỗi status biểu thị một mức kết quả khác nhau:

| HTTP status | Ý nghĩa thường dùng | Không nên suy ra |
|---|---|---|
| `200 OK` | Request được xử lý thành công theo semantics của endpoint. | Mọi side effect bên ngoài đã hoàn tất nếu API không định nghĩa như vậy. |
| `201 Created` | Một hoặc nhiều tài nguyên đã được tạo theo kết quả endpoint. | Các tác vụ hậu xử lý không đồng bộ cũng đã xong. |
| `202 Accepted` | Request đã được chấp nhận để xử lý; có thể chưa hoàn tất. | Công việc đã commit hoặc hoàn thành. |
| `204 No Content` | Request thành công và không có response body. | Client biết mọi chi tiết kết quả nếu endpoint không cung cấp chúng ở nơi khác. |
| `4xx` | Có vấn đề từ request hoặc điều kiện phía client theo semantics cụ thể. | Tất cả lỗi 4xx đều không retry được; ví dụ `429` có thể retry sau thời gian chờ. |
| `5xx` | Server hoặc gateway không thể hoàn tất request theo cách mong muốn. | Server chắc chắn chưa thực hiện side effect; lỗi có thể xảy ra sau commit nhưng trước response. |

Đặc biệt, HTTP 500 không chứng minh thao tác chưa được thực hiện. Server có thể commit dữ liệu rồi lỗi khi tạo response hoặc khi gọi dịch vụ phụ trợ. Với thao tác không idempotent, client không nên tự động gửi lại request như một thao tác mới mà không có idempotency key hoặc cơ chế kiểm tra trạng thái.

## 12. Queue, worker và xác nhận bền vững

Trong kiến trúc bất đồng bộ, API thường nhận request rồi đưa message vào queue để worker xử lý sau. Cần phân biệt ACK của broker với ACK nghiệp vụ:

1. Producer gửi message đến broker.
2. Broker xác nhận message đã được nhận hoặc lưu theo cấu hình durability.
3. Worker nhận message và thực hiện xử lý.
4. Worker commit thay đổi nghiệp vụ.
5. Worker ACK message cho broker để broker không giao lại theo chính sách thông thường.

Nếu worker ACK broker trước khi commit, crash sau ACK có thể làm mất công việc. Nếu worker commit trước rồi crash trước ACK, broker có thể giao lại message và worker cần idempotency để tránh thực hiện tác dụng phụ lần thứ hai.

Mẫu xử lý phổ biến là commit kết quả và trạng thái xử lý trong transaction, sau đó ACK broker. Nếu thay đổi nghiệp vụ và trạng thái message nằm ở hai hệ thống lưu trữ khác nhau, cần thiết kế transactional outbox/inbox hoặc cơ chế phối hợp phù hợp; không giả định hai thao tác độc lập tự trở thành nguyên tử.

### Outbox pattern

Khi một transaction cập nhật database và cần phát message, ứng dụng có thể ghi thay đổi nghiệp vụ cùng một outbox record trong cùng transaction. Một publisher riêng đọc outbox và gửi message đến broker; sau đó đánh dấu đã gửi. Nếu publisher crash sau khi gửi nhưng trước khi đánh dấu, message có thể được gửi lại, nên consumer vẫn cần deduplication.

Outbox tránh trường hợp database commit nhưng message không bao giờ được phát do process crash giữa hai thao tác. Nó không tự tạo exactly-once delivery ở mọi hệ thống; nó tạo cơ sở bền vững để retry và xử lý trùng có kiểm soát.

## 13. Bảo mật và tính xác thực của application ACK

Một ACK ở tầng ứng dụng cũng là dữ liệu đi qua mạng. Nếu kênh không được bảo vệ, attacker có thể giả mạo phản hồi, sửa status hoặc replay một ACK cũ trong một số thiết kế yếu.

Các nguyên tắc cần cân nhắc:

- Bảo vệ kênh bằng TLS trên TCP, DTLS trên UDP, QUIC hoặc tunnel phù hợp.
- Xác thực peer theo danh tính mật mã; không chỉ dựa vào IP/cổng nguồn.
- Gắn ACK với message ID, operation ID và trạng thái có phạm vi rõ.
- Chống replay bằng nonce/sequence hoặc trạng thái phiên do giao thức bảo mật cung cấp.
- Không coi ACK nhận từ một endpoint chưa xác thực là bằng chứng hoàn tất nghiệp vụ.
- Kiểm tra authorization trước khi thực hiện side effect, ngay cả khi transport và TLS đều thành công.

TLS xác thực kênh theo cấu hình, không thay thế xác thực người dùng hoặc kiểm tra quyền nghiệp vụ. Một kết nối TLS hợp lệ vẫn có thể gửi request không được phép.

## 14. Log, metric và trace để chứng minh điều gì đã xảy ra

Để điều tra sự cố “client báo timeout nhưng server nói đã thành công”, hai phía cần dùng chung ID và timestamp có thể đối chiếu.

Thông tin log hữu ích:

- `request_id` hoặc `message_id` ổn định qua các lần retry.
- `operation_id` đại diện thao tác nghiệp vụ.
- `connection_id` hoặc thông tin peer để liên kết với socket/flow.
- Thời điểm nhận byte/message, validate, enqueue, bắt đầu xử lý, commit và gửi ACK.
- Trạng thái ACK đã gửi: `RECEIVED`, `ACCEPTED`, `COMMITTED`, `COMPLETED` hoặc lỗi.
- Số lần retry, số lần nhận trùng và kết quả deduplication.
- Mã lỗi có cấu trúc; tránh ghi payload bí mật hoặc token vào log.

Metric có thể theo dõi:

| Metric | Ý nghĩa |
|---|---|
| Transport retransmission / packet loss | Dấu hiệu ở tầng vận chuyển hoặc mạng; không phải số lần nghiệp vụ được chạy lại. |
| Application retry count | Số lần client gửi lại request ở tầng ứng dụng. |
| Duplicate message count | Số message ID đã thấy trước đó. |
| ACK latency | Thời gian từ lúc gửi request đến ACK theo từng trạng thái. |
| Commit latency | Thời gian từ lúc ứng dụng nhận request đến điểm commit. |
| Accepted-to-completed latency | Thời gian từ lúc chấp nhận công việc đến khi hoàn tất. |
| Unknown outcome count | Số thao tác client hết timeout nhưng chưa biết server đã commit hay chưa. |

Không dùng TCP ACK count thay cho application ACK count. Hai metric này đo những sự kiện khác nhau và có thể biến động độc lập.

## 15. Quy trình thiết kế hợp đồng ACK

Khi thiết kế một API hoặc giao thức message, hãy trả lời các câu hỏi sau trước khi triển khai:

1. **ACK xác nhận điều gì?** Đã nhận byte, nhận message, chấp nhận công việc, commit hay hoàn tất?
2. **ACK gắn với ID nào?** Có request/message ID ổn định qua retry và operation ID cho nghiệp vụ không?
3. **Điểm commit là gì?** Ghi vào RAM, durable queue, database transaction hay hệ thống bên ngoài?
4. **Nếu ACK bị mất thì sao?** Client retry cùng key, truy vấn trạng thái hay báo kết quả chưa xác định?
5. **Nếu message đến trùng thì sao?** Server có deduplication và trả lại kết quả đã lưu không?
6. **Nếu hai bản cùng ID đến đồng thời thì sao?** Unique constraint/transaction có ngăn xử lý song song trùng lặp không?
7. **Timeout và retry ra sao?** Có deadline, giới hạn số lần, backoff và jitter không?
8. **Nếu ACK đến muộn thì sao?** Client có thể cập nhật trạng thái từ kết quả đã xác thực mà không lặp side effect không?
9. **Ai được phép gửi ACK?** Kênh có xác thực và bảo vệ chống sửa đổi/replay không?
10. **Có thể quan sát được không?** Log và metric có ghi nhận cùng ID qua client, server, queue và worker không?

Viết các câu trả lời này thành hợp đồng giao thức/API để client và server cùng hiểu. Tránh dùng từ “success” nếu không nói rõ success ở tầng nào.

## 16. Kiểm thử các trường hợp lỗi ở ranh giới ACK

Một bài kiểm thử đáng tin cậy cần chủ động tạo lỗi tại những thời điểm quan trọng:

| Điểm lỗi mô phỏng | Điều cần xác minh |
|---|---|
| Request bị mất trước khi đến server | Client timeout/retry; server không tạo side effect khi chưa nhận request. |
| TCP segment bị retransmit nhưng byte cuối cùng đến đủ | Ứng dụng chỉ xử lý một message theo framing; không nhầm retransmission với request mới. |
| Server nhận message rồi crash trước khi ACK | Client retry cùng ID; server xử lý hoặc khôi phục theo durability contract. |
| Server commit rồi crash trước khi gửi ACK | Retry cùng idempotency key trả kết quả đã commit, không tạo side effect lần hai. |
| ACK bị mất trên UDP | Client retry; server nhận diện message trùng và gửi lại ACK/kết quả. |
| ACK đến sau khi client đã timeout | Client ghép đúng ID và cập nhật trạng thái; không tạo thao tác mới. |
| Hai retry cùng ID đến đồng thời | Chỉ một transaction tạo side effect; request còn lại nhận trạng thái/kết quả tương ứng. |
| Queue giao message lại sau worker crash | Consumer deduplicate hoặc xử lý idempotent. |
| Cùng idempotency key nhưng payload khác | Server từ chối xung đột thay vì trả nhầm kết quả. |

Các thử nghiệm nên chạy trong môi trường test với dữ liệu giả, fault injection có kiểm soát và log theo request ID. Đừng chỉ kiểm tra đường đi thành công; lỗi xảy ra giữa commit và ACK mới là nơi nhiều hệ thống bộc lộ sai lệch ngữ nghĩa.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| TCP ACK nghĩa là server đã xử lý request. | TCP ACK xác nhận byte ở tầng TCP; ứng dụng có thể chưa đọc hoặc xử lý byte đó. |
| `sendall()` thành công nghĩa là peer đã nhận dữ liệu. | Nó cho biết dữ liệu đã được chấp nhận qua API gửi cục bộ; không phải ACK từ peer. |
| UDP `sendto()` thành công nghĩa là datagram đã đến server. | Nó không xác nhận giao hàng; UDP không có ACK tích hợp. |
| Một application ACK chung chung đủ cho mọi tình huống. | ACK cần nói rõ nhận, chấp nhận, commit hay hoàn tất. |
| HTTP 202 nghĩa là công việc đã hoàn tất. | 202 thường biểu thị đã chấp nhận xử lý, có thể còn đang chạy. |
| HTTP 500 chứng minh server chưa commit. | Server có thể commit rồi lỗi khi tạo hoặc gửi response. |
| Retry chỉ xảy ra ở TCP. | Ứng dụng, curl, queue và worker cũng có thể retry ở mức message hoặc nghiệp vụ. |
| Retry thành công sẽ không tạo duplicate. | Nếu thao tác không idempotent và thiếu deduplication, retry có thể tạo side effect lần hai. |
| ACK bị mất nghĩa là thao tác thất bại. | Kết quả có thể đã commit; client đang ở trạng thái không chắc chắn. |
| Exactly-once chỉ cần gửi ACK sau commit. | ACK có thể mất sau commit; cần idempotency, deduplication và transaction để xử lý retry. |
| Queue ACK và business ACK là một. | Broker có thể xác nhận nhận message trước khi worker hoàn tất nghiệp vụ. |

## 18. Ghi nhớ

- TCP ACK xác nhận byte ở tầng vận chuyển; nó không xác nhận ứng dụng đã xử lý hoặc commit nghiệp vụ.
- `send()`/`sendall()` chỉ phản ánh kết quả gửi ở phía cục bộ; UDP `sendto()` cũng không xác nhận datagram đã đến đích.
- UDP muốn xác nhận nhận hoặc hoàn tất phải định nghĩa application ACK; ACK đó cũng có thể bị mất.
- Mỗi ACK cần có ngữ nghĩa rõ như `RECEIVED`, `ACCEPTED`, `COMMITTED` hoặc `COMPLETED`.
- Gắn request/message ID và operation ID ổn định để ghép phản hồi, retry và deduplication.
- ACK trước khi lưu bền vững có thể làm mất công việc khi server crash; ACK sau commit vẫn có thể bị mất trên đường về.
- Idempotency key và transaction giúp retry không lặp side effect; cùng key nhưng payload khác phải được phát hiện.
- At-most-once có thể mất message; at-least-once có thể giao trùng; effectively-once cần xử lý trùng và commit có kiểm soát.
- HTTP 202 thường là accepted, không phải completed; HTTP 5xx cũng không chứng minh side effect chưa xảy ra.
- Queue ACK, transport ACK và business ACK là các tín hiệu khác nhau.
- Log, metric và trace cần dùng chung ID để đối chiếu thời điểm nhận, xử lý, commit và gửi ACK.
- Kiểm thử các lỗi quanh thời điểm commit/ACK để phát hiện kết quả không chắc chắn và duplicate processing.

Thiết kế đúng ranh giới xác nhận giúp client biết điều gì đã thực sự xảy ra và biết cách hành động khi phản hồi bị mất. Hãy dùng TCP ACK cho việc theo dõi byte, application ACK cho trạng thái message/nghiệp vụ, và idempotency cùng deduplication để xử lý retry an toàn. Một thông điệp “đã nhận” chỉ nên được xem là “đã hoàn tất” khi hợp đồng và điểm commit của hệ thống xác nhận đúng điều đó.
