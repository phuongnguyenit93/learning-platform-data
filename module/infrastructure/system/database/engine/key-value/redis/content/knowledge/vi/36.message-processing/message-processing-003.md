# Xác nhận sau xử lý và tránh mất thông điệp

Trong Redis Streams, consumer group ghi nhận những thông điệp đã giao nhưng chưa được xác nhận. Consumer gọi `XACK` để thông báo rằng group không cần tiếp tục theo dõi một bản ghi như công việc đang chờ hoàn tất. Chính vị trí của lệnh này trong luồng xử lý quyết định liệu lỗi ứng dụng gây xử lý lại hay gây bỏ sót nghiệp vụ.

Quy tắc cốt lõi là chỉ xác nhận sau khi trách nhiệm xử lý đã được hoàn tất hoặc đã được chuyển bền vững sang một nơi chịu trách nhiệm tiếp theo. Hoàn tất một lời gọi hàm, đưa tác vụ vào thread pool hoặc gửi yêu cầu HTTP chưa chắc đã đạt điều kiện đó. Bài học phân tích ranh giới xác nhận, các cửa sổ lỗi và cách thực hiện trong một dịch vụ Java dùng Redis.

## 1. Xác định rõ điều gì cần được bảo vệ

Giả sử một sự kiện `OrderPaid` phải làm dịch vụ hóa đơn ghi một hóa đơn vào cơ sở dữ liệu. Thông điệp có:

```text
eventId: evt-order-815-paid-1
eventType: OrderPaid
orderId: order-815
schemaVersion: 1
payload: dữ liệu cần lập hóa đơn
```

Thông điệp được thêm vào Stream:

```text
msg:{prod|commerce|orders|p07}:stream
```

Dịch vụ hóa đơn đọc bằng group `invoice-v1`. Một consumer trong group có tên `invoice-pod-a-worker-1`.

Có ít nhất ba loại trạng thái khác nhau:

| Trạng thái | Nơi lưu | Điều nó chứng minh |
|---|---|---|
| Sự kiện tồn tại trong Stream | Redis Stream | Redis đang giữ một bản ghi để đọc hoặc đọc lại |
| Sự kiện đang pending | PEL của group | Group đã giao bản ghi nhưng chưa nhận xác nhận tương ứng |
| Hóa đơn đã được commit | Cơ sở dữ liệu nghiệp vụ | Tác dụng phụ cần thiết đã hoàn tất theo transaction của cơ sở dữ liệu |

PEL là Pending Entries List. Nó không phải bản sao độc lập bảo đảm payload luôn còn tồn tại. Payload nằm trong Stream và có thể bị xóa bởi trim, xóa bản ghi, xóa khóa hoặc chính sách hết hạn.

Trong ví dụ này, mục tiêu là không để sự kiện đã được chấp nhận dẫn tới việc thiếu hóa đơn mà hệ thống không có đường phục hồi. Đồng thời, khi sự kiện được giao lại, hệ thống không tạo hai hóa đơn cho cùng hành động nghiệp vụ.

Trước khi viết code, cần xác định nguồn sự thật của sự kiện và điều kiện producer coi việc phát thành công. Nếu sự kiện chỉ tồn tại trong bộ nhớ producer rồi bị mất trước khi `XADD`, một consumer được viết đúng cũng không thể khôi phục nó.

## 2. Vòng đời giao nhận của consumer group

Tạo group từ đầu phần lịch sử hiện đang giữ:

```redis
XGROUP CREATE msg:{prod|commerce|orders|p07}:stream invoice-v1 0 MKSTREAM
```

Producer thêm sự kiện:

```redis
XADD msg:{prod|commerce|orders|p07}:stream * eventId evt-order-815-paid-1 eventType OrderPaid orderId order-815 schemaVersion 1
```

Consumer nhận thông điệp mới của group:

```redis
XREADGROUP GROUP invoice-v1 invoice-pod-a-worker-1 COUNT 10 BLOCK 2000 STREAMS msg:{prod|commerce|orders|p07}:stream >
```

Ở chế độ này, bản ghi được đưa vào PEL khi Redis giao cho consumer. Ký hiệu `>` chỉ những thông điệp chưa được giao trong group. Nó không có nghĩa là đọc lại mọi thông điệp chưa được xác nhận.

Sau khi commit hóa đơn:

```redis
XACK msg:{prod|commerce|orders|p07}:stream invoice-v1 1795900000000-0
```

Message ID trong ví dụ chỉ biểu diễn định dạng. Ứng dụng phải xác nhận ID thực tế nhận được từ kết quả đọc, trên đúng Stream và đúng group.

`XACK` loại mục pending của group; nó không xóa bản ghi khỏi Stream. Group khác, như `analytics-v1`, vẫn có tiến độ và PEL riêng. Redis cũng không kiểm tra cơ sở dữ liệu hóa đơn trước khi chấp nhận `XACK`: lời xác nhận là cam kết của ứng dụng.

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as Redis Stream và group
    participant C as Consumer Java
    participant D as Cơ sở dữ liệu
    P->>R: XADD eventId ổn định
    C->>R: XREADGROUP với >
    R-->>C: Message ID và payload, thêm vào PEL
    C->>D: Transaction idempotent
    D-->>C: Commit thành công
    C->>R: XACK đúng message ID
    R-->>C: Kết quả xác nhận
```

Đây là thứ tự mục tiêu. Các lỗi xảy ra giữa hai mũi tên là phần cần được thiết kế chủ động.

## 3. Vì sao xác nhận sớm làm mất công việc

Một cách triển khai sai thường có hình dạng:

```text
đọc thông điệp
XACK
gọi dịch vụ hoặc cập nhật cơ sở dữ liệu
```

Giả sử tiến trình chết sau `XACK` và trước khi commit hóa đơn. Redis không còn mục pending để vòng phục hồi của group claim lại. Bản ghi có thể vẫn ở trong lịch sử Stream, nhưng luồng đọc `>` của group không tự giao lại nó. Nếu không có replay hoặc đối soát độc lập, hóa đơn bị bỏ sót.

Các biến thể khác của xác nhận sớm cũng nguy hiểm:

- Xác nhận ngay sau khi parse JSON thành công.
- Xác nhận sau khi gọi `executor.submit()` vì tác vụ đã được xếp vào hàng đợi trong bộ nhớ.
- Xác nhận khi đã tạo `CompletableFuture`, trước khi future hoàn tất.
- Xác nhận sau khi gửi HTTP request nhưng chưa biết hệ thống đích đã lưu kết quả hay chưa.
- Xác nhận trong khối `finally`, kể cả khi xử lý thất bại.
- Xác nhận cả batch dù chỉ một phần batch được commit.

Điểm chung là group từ bỏ trách nhiệm trong khi công việc vẫn có thể biến mất mà không còn đường giao lại tự động.

Chuyển thông điệp sang một hàng đợi trong bộ nhớ là tối ưu thực thi, không phải chuyển giao bền vững. Nếu consumer muốn xác nhận sau khi giao cho hệ thống khác, hệ thống nhận phải cam kết lưu bền phù hợp và có trách nhiệm retry riêng. Khi đó ranh giới nghiệp vụ của consumer là hoàn tất chuyển giao, thay vì hoàn tất toàn bộ tác dụng phụ cuối cùng.

## 4. Xác nhận sau commit dẫn tới xử lý lại

Đảo thứ tự đúng hơn:

```text
đọc thông điệp
commit hóa đơn
XACK
```

Nếu tiến trình chết sau commit nhưng trước `XACK`, Redis vẫn giữ thông điệp ở PEL. Một worker khác có thể nhận lại và cố lập hóa đơn lần hai. Đây không phải lỗi của cơ chế phục hồi: Redis không có cách nhìn xuyên qua transaction của cơ sở dữ liệu để biết tác dụng phụ đã thành công.

Vì thế, chiến lược thông thường kết hợp hai thuộc tính:

1. Xác nhận sau xử lý để giảm nguy cơ bỏ sót.
2. Xử lý idempotent để lần giao lại không áp dụng tác dụng phụ lần hai.

Có thể đạt một kết quả nghiệp vụ chỉ được áp dụng một lần trong phạm vi transaction và ràng buộc đã thiết kế. Điều đó không đồng nghĩa Redis Streams cung cấp một transaction duy nhất bao trùm producer, Stream, consumer và cơ sở dữ liệu bên ngoài.

### 4.1. Những cửa sổ lỗi cần dự đoán

| Thời điểm lỗi | Trạng thái có thể còn lại | Cách phục hồi |
|---|---|---|
| Trước khi Redis nhận `XADD` | Chưa có bản ghi | Producer phát lại từ nguồn bền vững |
| Redis ghi `XADD`, phản hồi bị mất | Có bản ghi nhưng producer chưa biết | Gửi lại với cùng event ID, consumer chống lặp |
| Redis giao bản ghi, phản hồi đọc bị mất | Bản ghi có thể đã vào PEL | Quét pending và claim theo chính sách |
| Consumer chết trước commit nghiệp vụ | Pending, chưa có tác dụng phụ | Giao lại rồi thực hiện transaction |
| Consumer chết sau commit, trước `XACK` | Pending, tác dụng phụ đã có | Giao lại, nhận ra đã xử lý rồi xác nhận |
| Redis xử lý `XACK`, phản hồi bị mất | Có thể không còn pending | Retry xác nhận an toàn, không áp dụng lại nghiệp vụ vì timeout |
| Redis failover làm mất một phần ghi chưa được bảo vệ | Có thể mất bản ghi hoặc trạng thái xác nhận gần nhất | Lưu bền, replication, nguồn replay và idempotency phải cùng tham gia |
| Payload bị trim khi còn cần xử lý | Có thể còn dấu pending nhưng không có nội dung | Phát hiện thiếu dữ liệu và khôi phục từ nguồn khác |

Timeout chỉ chứng minh phía gọi chưa nhận được kết quả trong hạn chờ. Nó không chứng minh lệnh chưa được thực thi.

## 5. Thiết kế event ID để nhận ra cùng một công việc

Redis tạo message ID cho từng bản ghi trong một Stream. Nếu producer gọi `XADD *` hai lần cho cùng sự kiện nghiệp vụ, hai bản ghi có hai message ID khác nhau.

Do đó, envelope nên chứa `eventId` ổn định qua retry. Khóa chống lặp của một handler thường gồm:

```text
(handler_name, event_id)
```

Ví dụ:

```text
(invoice-v1, evt-order-815-paid-1)
```

Đưa handler vào khóa cho phép cùng sự kiện được dịch vụ hóa đơn và dịch vụ phân tích xử lý độc lập. Dùng duy nhất `eventId` cho toàn hệ thống có thể vô tình ngăn một handler khác thực hiện công việc hợp lệ.

Event ID phải xác định một nội dung nghiệp vụ bất biến. Nếu producer gửi hai payload khác nhau với cùng event ID, consumer cần phát hiện hoặc có quy tắc giải quyết rõ ràng. Có thể lưu loại sự kiện, phiên bản hoặc fingerprint của payload cùng dấu đã xử lý để hỗ trợ điều tra.

Không đổi event ID mỗi lần retry. Cũng không dùng timestamp hiện tại của consumer làm ID, vì mỗi lần giao lại sẽ trông như một công việc mới.

## 6. Ghi dấu đã xử lý cùng transaction với nghiệp vụ

Với tác dụng phụ nằm trong cơ sở dữ liệu quan hệ, một bảng ghi nhận sự kiện đã xử lý có thể nằm cùng cơ sở dữ liệu và cùng transaction với thay đổi nghiệp vụ.

Ví dụ dưới đây dùng cú pháp PostgreSQL để minh họa ràng buộc:

```sql
CREATE TABLE processed_event (
    handler_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (handler_name, event_id)
);
```

Quy trình trong một transaction:

```sql
BEGIN;

INSERT INTO processed_event (handler_name, event_id)
VALUES ('invoice-v1', 'evt-order-815-paid-1')
ON CONFLICT (handler_name, event_id) DO NOTHING;

-- Chỉ khi INSERT thực sự thêm một dòng mới:
-- kiểm tra điều kiện nghiệp vụ và ghi hóa đơn trong transaction này.

COMMIT;
```

Ứng dụng phải kiểm tra số dòng được thêm, không thực hiện thay đổi nghiệp vụ vô điều kiện sau câu lệnh trên. Nếu sự kiện đã có trong `processed_event`, transaction không cần áp dụng lại thay đổi và có thể đi tới bước xác nhận Redis.

Nếu ghi hóa đơn thất bại, cả dấu đã xử lý và thay đổi nghiệp vụ phải rollback. Không bắt ngoại lệ rồi commit một phần. Khi gặp timeout ở thời điểm commit, trạng thái có thể chưa rõ; lần thử sau cần quay lại kiểm tra bằng event ID và ràng buộc trong cơ sở dữ liệu.

Ràng buộc nghiệp vụ riêng vẫn có giá trị. Chẳng hạn, một hóa đơn cho một đơn hàng có thể có unique constraint theo `order_id` và loại hóa đơn. Dấu chống lặp theo event ID không thay thế quy tắc nghiệp vụ khi producer vô tình phát hai event ID khác nhau cho cùng một hành động.

### 6.1. Mã Java thể hiện ranh giới xác nhận

Đoạn mã sau là giả mã Java ở tầng ứng dụng. `database.inTransaction` phải chỉ trả về sau commit thành công; các API cụ thể phụ thuộc thư viện truy cập dữ liệu và Redis client đang dùng.

```java
void handle(StreamMessage message) {
    Event event = decodeAndValidate(message.fields());

    database.inTransaction(tx -> {
        int inserted = tx.insertProcessedEventIfAbsent(
                "invoice-v1", event.eventId());

        if (inserted == 1) {
            tx.createInvoiceAccordingToBusinessRules(event);
        }
        return null;
    });

    // Chỉ chạy sau khi transaction đã commit hoặc đã xác định
    // cùng eventId được xử lý hoàn tất trong một transaction trước.
    redis.ack(message.streamKey(), "invoice-v1", message.id());
}
```

Nếu `decodeAndValidate` lỗi, cần đi theo chính sách thông điệp không hợp lệ. Nếu transaction lỗi, không xác nhận và không đánh dấu hoàn tất ngoài transaction. Nếu `ack` lỗi sau commit, giữ khả năng retry xác nhận hoặc để vòng phục hồi nhận lại; không tạo lại hóa đơn chỉ vì lệnh xác nhận bị timeout.

Không viết:

```java
try {
    process(message);
} finally {
    redis.ack(message.streamKey(), "invoice-v1", message.id());
}
```

`finally` thực hiện cả khi `process` ném lỗi. Nó phù hợp để đóng tài nguyên, không thể hiện điều kiện nghiệp vụ đã hoàn tất.

## 7. Vì sao một khóa Redis chống lặp chưa đủ

Một giải pháp dễ nghĩ tới là:

```redis
SET done:evt-order-815-paid-1 1 NX EX 86400
```

Nếu đặt dấu trước khi ghi hóa đơn, tiến trình có thể chết sau `SET` và trước commit. Lần nhận lại thấy dấu rồi bỏ qua công việc chưa hoàn tất.

Nếu ghi hóa đơn trước rồi mới đặt dấu, tiến trình có thể chết ở giữa. Lần nhận lại chưa có dấu và lập hóa đơn thêm lần nữa.

TTL một ngày còn tạo một ranh giới khác: nếu sự kiện được phát lại sau hai ngày, dấu đã mất. Cần chọn thời gian giữ dấu phù hợp với retry và replay, hoặc dựa vào tính idempotent của chính hệ thống đích.

Một dấu `processing` hoặc khóa lease cũng không đồng nghĩa hoàn tất. Lease có thể giúp giảm xử lý song song, nhưng sau khi hết hạn, worker cũ vẫn có thể tiếp tục chạy. Tùy nghiệp vụ, cần kết hợp ràng buộc trong cơ sở dữ liệu, fencing hoặc idempotency key được hệ thống đích thực thi.

Nếu toàn bộ tác dụng phụ nằm trong Redis và các khóa cùng slot, Lua có thể phối hợp kiểm tra chống lặp, cập nhật và xác nhận trong một thao tác nguyên tử đối với các client khác. Tuy nhiên, cần kiểm tra kiểu dữ liệu và điều kiện đầu vào trước các thay đổi: Redis không cung cấp rollback tổng quát cho những ghi đã thực hiện trước một lỗi runtime trong script. Tính nguyên tử của Redis cũng không mở rộng sang cơ sở dữ liệu hoặc API bên ngoài.

## 8. Tác dụng phụ là một lời gọi hệ thống bên ngoài

Giả sử xử lý `OrderPaid` cần gửi lệnh chuyển tiền. Consumer gọi API và bị timeout. Có ít nhất hai khả năng:

- Yêu cầu chưa tới hệ thống đích, chưa có chuyển tiền.
- Hệ thống đích đã thực hiện chuyển tiền, nhưng phản hồi bị mất.

Retry vô điều kiện có thể chuyển tiền hai lần. Xác nhận vô điều kiện có thể bỏ sót lần chuyển tiền duy nhất.

Một thiết kế an toàn hơn thường cần:

1. Ghi một yêu cầu nghiệp vụ bền vững với ID thao tác ổn định.
2. Truyền ID đó làm idempotency key nếu API đích hỗ trợ.
3. Phân biệt kết quả thành công, thất bại chắc chắn và chưa rõ kết quả.
4. Với trạng thái chưa rõ, tra cứu hoặc đối soát theo ID trước khi quyết định retry.
5. Xác nhận khi điều kiện hoàn tất của handler đã đạt được.

Nếu handler chỉ chịu trách nhiệm tạo một yêu cầu chuyển tiền trong cơ sở dữ liệu và một bộ xử lý khác chịu trách nhiệm thực hiện, có thể xác nhận sau khi yêu cầu đó được commit cùng dấu chống lặp. Lúc này hệ thống đã chuyển trách nhiệm bền vững; bộ xử lý tiếp theo phải có retry, giám sát và đối soát riêng.

Không đặt tên trạng thái `DONE` cho một yêu cầu mới chỉ được gửi đi nếu nghiệp vụ vẫn cần biết kết quả thực sự. Tên trạng thái và điểm xác nhận phải phản ánh đúng trách nhiệm của từng tầng.

## 9. Tìm và phục hồi những thông điệp chưa xác nhận

Xem tổng quan pending của group:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1
```

Xem một số bản ghi chi tiết:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 - + 20
```

Với phiên bản Redis hỗ trợ `XAUTOCLAIM` từ 6.2, worker phục hồi có thể nhận những mục đã idle đủ lâu:

```redis
XAUTOCLAIM msg:{prod|commerce|orders|p07}:stream invoice-v1 invoice-pod-b-worker-1 60000 0-0 COUNT 20
```

Trong ví dụ này, một mục phải idle ít nhất 60 giây mới đủ điều kiện. Ngưỡng thực tế cần lớn hơn thời gian xử lý hợp lệ mà hệ thống muốn bảo vệ, kể cả độ trễ đuôi, JVM pause và thời gian chờ downstream. Ngưỡng quá ngắn gây xử lý chồng lấn; quá dài làm phục hồi chậm.

Vòng quét cần dùng cursor trả về để tiếp tục, đồng thời tuân thủ cấu trúc kết quả của phiên bản Redis và client đang chạy. Đừng giả định một lần gọi đã quét hết PEL hoặc một batch rỗng luôn có nghĩa không còn gì cần quét.

Một consumer cũng có thể đọc lại pending đã thuộc về chính nó bằng ID khác `>` theo giao thức `XREADGROUP`. Tuy nhiên, cách đó không thay thế việc claim các mục thuộc consumer đã chết. Nếu đổi consumer name sau mỗi lần khởi động, phải có đường phục hồi pending của các tên cũ.

Quy trình phục hồi vẫn giống xử lý bình thường:

```text
nhận lại pending
kiểm tra và áp dụng nghiệp vụ idempotent
commit hoặc xác định đã hoàn tất
XACK
```

Không dùng việc xóa consumer cũ hoặc xóa group để làm mất số pending trên bảng giám sát. Cần xử lý hoặc chuyển quyền sở hữu công việc trước. Xóa trạng thái theo dõi có thể biến lỗi đang nhìn thấy thành lỗi bị che giấu.

## 10. Batch và xử lý bất đồng bộ trong Java

Consumer đọc được 20 thông điệp không có nghĩa cả 20 đã hoàn tất cùng lúc. Khi dùng thread pool, mỗi message ID cần gắn với kết quả xử lý riêng.

Giả sử một batch có ba bản ghi:

```text
A: commit thành công
B: lỗi cơ sở dữ liệu, rollback
C: commit thành công
```

Chỉ A và C đủ điều kiện xác nhận. B cần còn đường retry. `XACK` có thể nhận nhiều ID, nên có thể gộp các ID đã thành công để giảm số lần gọi, nhưng không được xác nhận cả batch theo kết quả của một tác vụ đại diện.

Nếu cả batch được xử lý bằng một transaction cơ sở dữ liệu duy nhất, chỉ xác nhận sau khi transaction đó commit thành công. Khi không biết chắc commit đã xảy ra hay chưa, idempotency theo từng sự kiện vẫn là cơ chế phục hồi cần thiết.

Trong ứng dụng bất đồng bộ, có thể biểu diễn ranh giới như sau:

```text
read message
    -> future xử lý transaction
    -> khi future thành công: đưa ID vào tập cần ack
    -> khi future thất bại: ghi lỗi và giữ đường retry
```

Các điểm cần chú ý trong Java:

- Callback phải gắn với bước hoàn tất transaction, không chỉ bước tạo hoặc gửi câu lệnh SQL.
- `RejectedExecutionException` khi thread pool đầy không được biến thành xác nhận thành công.
- Shutdown phải ngừng nhận thêm, chờ các tác vụ đang chạy trong giới hạn, xác nhận các tác vụ đã commit; phần chưa hoàn tất được phục hồi qua PEL.
- Không cho phép hàng đợi trong bộ nhớ tăng vô hạn. Số lượng thông điệp đang xử lý phải được giới hạn theo năng lực downstream.
- Nếu yêu cầu thứ tự, thread pool không được áp dụng các sự kiện cùng thực thể theo thứ tự hoàn tất ngẫu nhiên.

Nếu ứng dụng dừng sau khi commit nhưng trước khi gom đủ batch `XACK`, các bản ghi đó có thể được giao lại. Batching xác nhận là tối ưu hiệu năng, không thay đổi yêu cầu idempotency.

## 11. Xử lý kết quả và lỗi của XACK

`XACK` trả về số mục pending được loại bỏ. Giá trị này không phải số tác dụng phụ nghiệp vụ đã thành công.

Nếu lần xác nhận đầu tiên thành công nhưng phản hồi bị mất, lần xác nhận lại có thể trả về `0` vì mục đã không còn pending. Retry xác nhận cùng Stream, group và ID không tự áp dụng lại nghiệp vụ.

Tuy nhiên, không suy luận rằng mọi kết quả `0` đều chứng minh nghiệp vụ đã thành công. Có thể ứng dụng dùng sai group, sai ID, group đã bị thay đổi hoặc mục pending không còn vì một nguyên nhân vận hành khác. Muốn biết tác dụng phụ đã hoàn tất, cần tra trạng thái nghiệp vụ hoặc dấu idempotency đáng tin cậy.

Nếu `XACK` gặp lỗi group không tồn tại, cần điều tra thay vì tự tạo group ở cuối Stream rồi tiếp tục. Việc tự sửa sai điểm bắt đầu có thể bỏ qua lịch sử cần xử lý.

Nên tách hai loại lỗi trong log và số liệu:

```text
business_processing_failed
ack_failed_after_business_commit
```

Loại thứ hai cho biết nghiệp vụ có thể đã hoàn tất nhưng thông điệp còn có thể được giao lại. Nếu gộp cả hai thành một lỗi chung rồi luôn chạy lại tác dụng phụ không idempotent, hệ thống dễ tạo bản ghi trùng hoặc gọi API nhiều lần.

## 12. Thông điệp lỗi và chuyển giao sang DLQ

Một số thông điệp không thể hoàn tất bằng retry ngay: schema không hỗ trợ, dữ liệu thiếu trường bắt buộc hoặc điều kiện nghiệp vụ không hợp lệ. Để chúng pending mãi không phải chính sách xử lý đầy đủ; xác nhận và bỏ qua cũng làm mất khả năng điều tra.

Có thể chuyển chúng sang dead-letter stream, gọi tắt là DLQ, với các thông tin:

```text
eventId
sourceStream
sourceMessageId
handlerName
errorCode
attemptCount
firstSeenAt
lastFailedAt
payload hoặc tham chiếu payload an toàn
```

Chỉ xác nhận bản gốc khi thông tin cần thiết đã được chuyển giao bền vững theo chính sách. Nếu ghi DLQ thất bại, bản gốc phải còn đường phục hồi.

Hai thao tác `XADD` DLQ và `XACK` bản gốc gửi riêng rẽ có cửa sổ lỗi. Ghi DLQ trước rồi chết có thể tạo mục DLQ trùng khi retry; xác nhận trước rồi chết có thể mất bản lỗi. Có thể dùng Lua hoặc transaction Redis để phối hợp các thao tác trên khóa cùng slot, đồng thời kiểm soát lỗi lệnh và chống ghi DLQ trùng.

Ví dụ các khóa cùng hash tag:

```text
msg:{prod|commerce|orders|p07}:stream
msg:{prod|commerce|orders|p07}:dlq:invoice-v1
```

Trong Redis Cluster, đây là điều kiện để thao tác nhiều khóa có thể cùng thực hiện trên một slot. Transaction Redis không rollback toàn bộ khi một lệnh gặp lỗi lúc thực thi, nên phải kiểm tra kết quả từng lệnh và không coi `EXEC` trả lời là bằng chứng mọi lệnh đều thành công.

DLQ là một nơi tiếp nhận trách nhiệm, không phải nơi đảm bảo cuối cùng công việc sẽ được thực hiện. Nó cần retention, cảnh báo, chủ sở hữu và đường replay. Khi replay cùng sự kiện, giữ nguyên event ID để chống lặp; nếu tạo một sự kiện sửa lỗi mới có ý nghĩa nghiệp vụ khác, phải định nghĩa rõ ID mới và liên hệ với sự kiện gốc.

## 13. Không để chính sách bộ nhớ xóa mất đường phục hồi

Xác nhận sau xử lý chỉ hữu ích khi dữ liệu cần phục hồi vẫn còn. Các quyết định vận hành sau có thể phá vỡ giả định đó:

### 13.1. Trim quá sớm

`MAXLEN` hoặc `XTRIM` có thể xóa payload của bản ghi đang pending hoặc chưa được group chậm đọc tới. Trạng thái pending không buộc Redis giữ payload mãi.

Cửa sổ giữ dữ liệu cần bao phủ downtime dự kiến, backlog lớn nhất, thời gian retry và khoảng replay. Nếu ứng dụng cho phép ngừng 12 giờ nhưng chỉ giữ lượng dữ liệu tương đương một giờ cao điểm, PEL không thể bù lại phần bị xóa.

### 13.2. TTL trên khóa Stream

TTL hết hạn xóa toàn bộ Stream cùng các trạng thái group gắn với nó. Không dùng TTL ngắn trên Stream đang hoạt động như một cách thay thế chính sách retention theo bản ghi.

### 13.3. Eviction

Nếu Streams dùng chung Redis với cache và chính sách eviction cho phép loại các khóa này, áp lực bộ nhớ có thể làm mất cả Stream. Cần tách vai trò hoặc cấu hình chính sách phù hợp với dữ liệu cần giữ.

Chính sách `noeviction` giúp tránh việc Redis tự chọn khóa để loại khi chạm giới hạn bộ nhớ, nhưng khi đó những lệnh ghi cần thêm bộ nhớ có thể bị từ chối. Producer phải quan sát lỗi và retry từ nguồn bền vững; không được coi lệnh thất bại là đã phát sự kiện.

### 13.4. Xóa sau khi một group xử lý xong

`XACK` không xóa bản ghi vì các group khác có thể vẫn cần nó. Gọi `XDEL` ngay sau xác nhận của `invoice-v1` có thể phá công việc của `analytics-v1`. Việc dọn lịch sử cần dựa trên chính sách chung cho mọi bên còn được bảo vệ.

## 14. Lưu bền và replication bảo vệ một lớp khác

`XACK` trả lời rằng trạng thái pending đã được cập nhật theo lệnh Redis. Nó không phải cam kết rằng mọi bản ghi và xác nhận gần nhất đã được lưu an toàn trên mọi thiết bị hoặc mọi replica.

Nếu chỉ dùng snapshot định kỳ, các ghi sau snapshot gần nhất có thể mất khi xảy ra sự cố phù hợp. AOF với chính sách đồng bộ khác nhau thay đổi cửa sổ rủi ro và chi phí I/O. Chính sách đồng bộ khoảng mỗi giây vẫn có thể mất các ghi gần nhất khi lỗi xảy ra; nó không tương đương đồng bộ đĩa cho mọi lệnh.

Replication Redis thường là bất đồng bộ. Một replica được promote có thể chưa có toàn bộ các ghi mà primary cũ đã trả lời. `WAIT` có thể giúp chờ xác nhận replication trong những điều kiện được cấu hình, nhưng không biến Redis thành hệ thống có tính nhất quán mạnh và không tự loại bỏ mọi khả năng mất ghi khi failover.

Cần xem riêng hai tình huống:

- Mất `XADD`: consumer có thể không còn bản ghi để xử lý. Cần nguồn phát lại, lưu bền và chính sách xác nhận producer thích hợp.
- Mất `XACK`: bản ghi có thể xuất hiện lại như pending hoặc cần xử lý lại. Consumer idempotent giúp tránh lặp tác dụng phụ.

Thiết kế thường ưu tiên có thể phát lại và chịu được trùng hơn là giả định không bao giờ có trùng. Phải nêu rõ RPO, tức mức mất dữ liệu chấp nhận được, và nguồn khôi phục khi Redis không còn giữ đủ lịch sử.

## 15. Producer outbox và giới hạn của nó

Nếu dịch vụ đơn hàng vừa commit trạng thái `PAID` trong cơ sở dữ liệu vừa phát sự kiện Redis, hai thao tác riêng rẽ có thể bị chia cắt bởi lỗi:

```text
commit đơn hàng
producer chết
chưa XADD OrderPaid
```

Consumer không thể nhận một thông điệp chưa được phát. Mẫu transactional outbox giải quyết khoảng hở giữa thay đổi nghiệp vụ và việc lưu ý định phát sự kiện:

1. Trong cùng transaction cơ sở dữ liệu, cập nhật đơn hàng và thêm một dòng outbox có event ID ổn định.
2. Publisher đọc outbox và gửi Redis.
3. Publisher theo dõi trạng thái gửi và retry khi kết quả chưa rõ.
4. Consumer chống lặp vì publisher có thể gửi cùng sự kiện nhiều lần.

Outbox không tự bảo vệ một bản ghi Redis khỏi việc bị trim, eviction hoặc mất trong failover sau khi publisher đã coi gửi thành công. Chính sách giữ outbox, khả năng replay và điều kiện ghi nhận đã gửi phải phù hợp với cam kết bền vững của đường truyền.

Một nguồn sự kiện bền vững còn được giữ lại để đối soát có thể giúp phát lại các sự kiện bị thiếu. Nếu xóa outbox ngay sau một phản hồi không đủ mạnh cho mức bảo vệ mong muốn, hệ thống có thể vẫn mất đường phục hồi.

## 16. Quan sát tiến triển thay vì chỉ đếm xác nhận

Một pipeline khỏe không chỉ có số `XACK` tăng. Nó phải tạo ra tác dụng phụ đúng, còn backlog được kiểm soát và lỗi có đường xử lý.

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| Số sự kiện phát thành công và số lần retry | Producer có duy trì được đầu vào không | Outbox tăng nhưng Stream không tăng tương ứng |
| Pending count và tuổi pending | Công việc đã giao chưa hoàn tất | Mục rất cũ, không có tiến triển claim |
| Số commit nghiệp vụ theo event ID | Tiến triển thực | Xác nhận tăng nhưng không có kết quả nghiệp vụ |
| Số lần nhận trùng bị loại | Mức giao lại hoặc producer retry | Tăng đột biến sau lỗi kết nối, failover hoặc ngưỡng claim quá thấp |
| Lỗi ack sau commit | Khoảng hở giữa nghiệp vụ và xác nhận | Pending tăng trong khi cơ sở dữ liệu đã có kết quả |
| DLQ và tuổi mục DLQ | Trách nhiệm đang chờ can thiệp | Lỗi lặp lại không có người xử lý |
| Dữ liệu thiếu khi phục hồi | Retention hoặc mất dữ liệu đang phá cam kết | Pending không còn payload |

Không dùng `XLEN` làm số việc còn lại của group. Độ dài Stream gồm cả các bản ghi đã xử lý. Pending cũng không phản ánh những bản ghi chưa được giao. Cần kết hợp tiến độ group, pending, số liệu nghiệp vụ và chính sách retention.

Log nên chứa event ID, Stream, message ID, group và mã lỗi. Tránh ghi toàn bộ payload có dữ liệu nhạy cảm. Cùng một event ID đi qua nhiều message ID giúp nhận diện retry của producer; cùng một message ID xuất hiện nhiều lần cho thấy giao lại hoặc phục hồi ở consumer.

## 17. Các tình huống cần kiểm chứng trước vận hành

Có thể dựng các thử nghiệm lỗi theo ranh giới thay vì chỉ kiểm tra trường hợp xử lý thành công:

1. Dừng consumer trước commit: thông điệp còn đường phục hồi và hóa đơn cuối cùng được tạo.
2. Dừng consumer ngay sau commit, trước `XACK`: hóa đơn không bị tạo lần hai khi claim.
3. Làm mất phản hồi `XACK`: retry xác nhận không làm lặp tác dụng phụ.
4. Làm mất phản hồi `XADD`: producer dùng cùng event ID và consumer xử lý trùng đúng.
5. Cho một tác vụ chạy lâu hơn ngưỡng claim: xử lý chồng lấn vẫn không phá ràng buộc nghiệp vụ.
6. Làm đầy thread pool: tác vụ bị từ chối không bị xác nhận thành công.
7. Gây lỗi ở một phần batch: chỉ các thông điệp đã commit được xác nhận.
8. Tạm dừng consumer lâu hơn bình thường: dữ liệu còn đủ theo cửa sổ retention đã cam kết.
9. Cho Redis từ chối ghi vì hết khả năng cấp bộ nhớ: producer không làm mất ý định phát sự kiện.
10. Phát lại một sự kiện cũ: chính sách giữ dấu chống lặp và ràng buộc nghiệp vụ cho kết quả đã định.

Không dùng một lần chạy không lỗi để kết luận không mất thông điệp. Điều cần chứng minh là ở mỗi điểm tiến trình có thể dừng, hệ thống vẫn có một nơi bền vững giữ trách nhiệm hoặc có đủ thông tin để khôi phục.

Thiết kế xác nhận tốt nối liền nguồn phát bền vững, Stream còn giữ dữ liệu, PEL có đường phục hồi, tác dụng phụ idempotent và bước `XACK` sau điều kiện hoàn tất. Mỗi lớp giải quyết một khoảng hở khác nhau; bỏ một lớp có thể khiến một xác nhận trông hợp lệ che đi một công việc chưa được thực hiện.