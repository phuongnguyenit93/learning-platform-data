# Thử lại tác dụng phụ mà không kiểm soát ghi trùng

Trong dataflow, một record có thể được xử lý nhiều lần dù producer chỉ gửi một lần. Consumer có thể hoàn thành cập nhật database nhưng mất kết nối trước khi xác nhận offset; HTTP service có thể đã tạo đơn nhưng response bị timeout; worker có thể ghi thành công rồi crash trước khi checkpoint. Khi runtime thử lại, cùng một tác vụ có thể thực hiện side effect lần nữa.

Vấn đề không nằm ở retry tự thân. Retry là cơ chế cần thiết để phục hồi lỗi tạm thời. Rủi ro xuất hiện khi hệ thống không biết lần thực thi trước đã tạo tác dụng phụ hay chưa và không có cách nhận diện cùng một thao tác nghiệp vụ. Kết quả có thể là trừ tiền hai lần, tạo hai hóa đơn, gửi thông báo lặp, tăng số dư nhiều lần hoặc ghi trùng record.

Bài học này thuộc chương **Lỗi thường gặp** của module DATAFLOW_PROGRAMMING. Mục tiêu là hiểu cửa sổ lỗi tạo ra kết quả không rõ ràng, phân biệt delivery semantics với effect semantics, và thiết kế idempotency, inbox/outbox, retry policy cùng quy trình replay để một thao tác được áp dụng an toàn khi message bị giao lại.

## 1. Retry có thể lặp lại side effect

Xét một consumer nhận OrderPaid và gọi dịch vụ tạo hóa đơn. Luồng đơn giản có thể là:

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant I as Invoice service
    B->>C: OrderPaid(event-42)
    C->>I: Create invoice
    I-->>C: Invoice created
    Note over C: Worker crashes before offset/checkpoint commit
    B->>C: Redeliver event-42
    C->>I: Create invoice again
    I-->>C: Second invoice created
~~~

Ở lần đầu, dịch vụ invoice đã tạo hóa đơn nhưng consumer chưa lưu được tiến độ xử lý. Broker không thể biết side effect bên ngoài đã hoàn tất; nó chỉ biết offset chưa được xác nhận. Khi message được giao lại, consumer thực hiện lại lời gọi.

Đây là tình huống phổ biến trong hệ thống phân tán: kết quả của thao tác và việc xác nhận kết quả là hai hành động ở hai ranh giới khác nhau. Không có transaction chung thì một bên có thể thành công trong khi bên kia thất bại.

## 2. Cửa sổ kết quả không rõ ràng

Một lời gọi side effect thường có nhiều bước:
1. Consumer gửi request.
2. Server nhận và xử lý request.
3. Server commit thay đổi bền vững.
4. Server gửi response.
5. Consumer nhận response và cập nhật checkpoint/offset.

Lỗi mạng hoặc process crash có thể xảy ra giữa bất kỳ hai bước nào. Đặc biệt, timeout ở client không chứng minh server chưa thực hiện thao tác. Server có thể đã commit ở bước 3 nhưng response bị mất ở bước 4.

Vì vậy, sau timeout, consumer thường chỉ biết **không nhận được kết quả**, chứ không biết **thao tác chưa xảy ra**. Đây là ambiguous outcome (kết quả không xác định). Gửi lại request với một operation identity ổn định giúp server nhận ra đó là lần thử tiếp theo của cùng thao tác.

## 3. Phân biệt delivery semantics và side-effect semantics

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| At-most-once delivery | Message có thể bị mất nhưng không giao lại không? | Commit offset trước khi xử lý |
| At-least-once delivery | Message có thể được giao lại cho tới khi xác nhận không? | Xử lý xong rồi commit offset |
| Exactly-once processing trong phạm vi runtime | State/output được commit nhất quán theo transaction/checkpoint nào? | Transactional sink được runtime hỗ trợ |
| Idempotent side effect | Áp dụng cùng một operation nhiều lần có tạo thêm hiệu ứng không? | Upsert theo business key hoặc API có idempotency key |

At-least-once delivery thường chấp nhận duplicate để giảm nguy cơ mất message. Nhưng nó không tự bảo đảm side effect chỉ xảy ra một lần. Exactly-once trong một engine cũng không tự mở rộng sang HTTP service, email provider hoặc database khác nếu các hệ thống đó không tham gia cùng transaction/protocol.

Phải nêu rõ phạm vi của guarantee: source offset, operator state, sink transaction, database mutation hay external API. Cụm từ exactly-once không có ý nghĩa đủ chính xác nếu không nói rõ phạm vi và failure model.

## 4. Side effect nào dễ bị lặp?

Side effect là thao tác làm thay đổi trạng thái bên ngoài hoặc tạo hành động mà người khác quan sát được.

| Side effect | Khi retry thiếu kiểm soát |
|---|---|
| INSERT bản ghi mới | Tạo nhiều dòng giống nhau |
| UPDATE số dư bằng phép cộng/trừ | Cộng/trừ nhiều lần |
| Charge/payment API | Có thể tạo nhiều giao dịch |
| Gửi email/SMS/push | Người nhận nhận nhiều thông báo |
| Tạo đơn, hóa đơn, shipment | Tạo nhiều tài nguyên |
| Publish event downstream | Consumer downstream nhận duplicate |
| Gọi webhook | Đối tác xử lý cùng thông báo nhiều lần |
| Cấp phát tài nguyên/cloud job | Tạo nhiều resource và chi phí |

Không phải mọi lần ghi lặp đều gây lỗi. Ghi lại cùng một giá trị bằng PUT có thể idempotent nếu semantics được thiết kế như vậy. Nhưng INSERT mới, tăng counter hoặc gửi email thường không idempotent nếu không có cơ chế bổ sung.

## 5. Idempotency là gì?

Một operation là idempotent nếu áp dụng một hay nhiều lần với cùng định danh và cùng ý nghĩa đầu vào vẫn tạo cùng trạng thái cuối như áp dụng một lần.

Ví dụ:
- `SET status = 'PAID'` có thể idempotent nếu nó chỉ đặt trạng thái về một giá trị xác định.
- `balance = balance - 100` không idempotent vì mỗi lần chạy lại tiếp tục trừ 100.
- `INSERT invoice` không idempotent nếu mỗi lần tạo một ID mới.
- `PUT /profiles/123` với cùng representation có thể idempotent theo semantics API.
- `POST /payments` chỉ an toàn khi API hỗ trợ operation identity/idempotency key hoặc cơ chế tương đương.

Idempotency không có nghĩa handler được gọi đúng một lần. Handler có thể chạy nhiều lần; điều cần bảo đảm là cùng một logical operation chỉ được áp dụng một lần về mặt hiệu ứng nghiệp vụ, hoặc các lần lặp trả lại cùng kết quả đã lưu.

## 6. Operation identity và idempotency key

Để nhận diện retry, mỗi thao tác nghiệp vụ cần một key ổn định qua mọi lần thử. Key thường được tạo từ event ID hoặc business operation ID, cộng với scope của thao tác.

Ví dụ:

~~~text
idempotency_key = tenant_id + operation_type + event_id

tenant-7:create-invoice:event-42
tenant-7:reserve-stock:event-42
~~~

Không tạo UUID mới mỗi lần retry. Nếu key thay đổi theo attempt, server sẽ xem mỗi lần thử là một thao tác mới và idempotency mất tác dụng.

Key nên:
- Ổn định qua retry, redelivery, restart và replay.
- Có scope rõ ràng theo tenant, operation type và resource.
- Được tạo từ ID có tính duy nhất theo nghiệp vụ.
- Không chứa secret hoặc thông tin cá nhân nhạy cảm.
- Có giới hạn độ dài và charset.
- Được truyền xuyên các stage tới nơi thực hiện side effect.

Không dùng timestamp hiện tại hoặc random value tạo tại consumer cho mỗi attempt làm operation identity. Nếu producer không phát event ID ổn định, hãy tạo ID bền vững tại nơi ghi nhận command/event đầu tiên.

## 7. Cùng key nhưng payload khác nhau

Idempotency key chỉ đại diện cho một thao tác cụ thể. Nếu cùng key xuất hiện với payload khác, hệ thống cần phát hiện xung đột thay vì trả lại kết quả cũ một cách âm thầm.

Ví dụ event `event-42` lần đầu yêu cầu charge 100.000 VND, nhưng retry sau đó lại mang payload 150.000 VND. Đây không phải retry giống hệt; có thể là producer bug, key reuse hoặc dữ liệu bị sửa.

Giải pháp thường là lưu payload hash/canonical request hash cùng key:
- Cùng key, cùng hash: trả kết quả đã lưu, không áp dụng side effect lần nữa.
- Cùng key, khác hash: trả conflict và phát cảnh báo.
- Key chưa tồn tại: xử lý như operation mới.

Canonicalization phải ổn định. Nếu JSON field order thay đổi nhưng nội dung logic không đổi, hash raw bytes có thể khác; hãy hash representation chuẩn hóa hoặc các field nghiệp vụ đã định nghĩa.

## 8. Lưu trạng thái idempotency bền vững

Deduplication trong memory không đủ khi worker restart hoặc message được replay sau nhiều giờ. Trạng thái đã xử lý cần nằm trong nơi lưu bền vững và có uniqueness constraint để nhiều worker không đồng thời áp dụng cùng operation.

Một bảng idempotency có thể lưu:
- Scope/tenant và operation type.
- Idempotency key.
- Payload hash.
- Processing status.
- Result/resource ID đã tạo.
- Thời điểm bắt đầu và hoàn tất.
- Error category và attempt metadata nếu cần.

Trạng thái thường gồm `IN_PROGRESS`, `SUCCEEDED` và đôi khi `FAILED_FINAL`. Không nên đánh dấu `SUCCEEDED` trước khi side effect được commit. Nếu lưu trạng thái riêng với side effect trong hai transaction khác nhau, lại xuất hiện cửa sổ lỗi mới.

## 9. Inbox pattern: deduplicate và cập nhật nghiệp vụ trong cùng transaction

Với side effect nằm trong cùng database, cách an toàn là ghi nhận message đã xử lý và cập nhật dữ liệu nghiệp vụ trong một transaction. Unique constraint trên operation key bảo vệ cả trường hợp hai worker xử lý cùng message đồng thời.

Ví dụ schema PostgreSQL:

~~~sql
CREATE TABLE processed_operation (
    consumer_name  text        NOT NULL,
    operation_key text        NOT NULL,
    payload_hash  text        NOT NULL,
    result_id     text,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, operation_key)
);

CREATE TABLE invoice (
    invoice_id text PRIMARY KEY,
    order_id   text NOT NULL UNIQUE,
    amount     numeric(14, 2) NOT NULL,
    currency   text NOT NULL
);
~~~

Luồng transaction ở mức khái niệm:

~~~text
BEGIN
  attempt to insert (consumer_name, operation_key, payload_hash)
  if key already exists:
      read stored payload_hash and result_id
      if hash differs: return IDEMPOTENCY_CONFLICT
      otherwise: return previously stored result
  else:
      apply domain mutation
      store result_id on processed_operation
COMMIT
~~~

Insert key và domain mutation phải commit hoặc rollback cùng nhau. Nếu worker crash trước commit, cả hai thay đổi rollback; lần retry có thể xử lý lại. Nếu commit thành công nhưng response bị mất, lần retry gặp unique key và trả lại result đã lưu.

Không triển khai bằng chuỗi thao tác SELECT key rồi nếu chưa có thì INSERT mà không có unique constraint. Hai worker có thể cùng đọc thấy key chưa tồn tại và cùng thực hiện side effect. Database constraint/transaction là lớp bảo vệ race condition.

## 10. Ví dụ SQL cho inbox transaction

Ví dụ pseudocode PostgreSQL sau minh họa nguyên tắc. Ứng dụng cần kiểm tra số dòng được insert/return và xử lý conflict trong transaction:

~~~sql
BEGIN;

INSERT INTO processed_operation
    (consumer_name, operation_key, payload_hash)
VALUES
    ('invoice-consumer', :operation_key, :payload_hash)
ON CONFLICT DO NOTHING
RETURNING operation_key;

-- Nếu INSERT trả về một dòng:
INSERT INTO invoice (invoice_id, order_id, amount, currency)
VALUES (:invoice_id, :order_id, :amount, :currency);

UPDATE processed_operation
SET result_id = :invoice_id
WHERE consumer_name = 'invoice-consumer'
  AND operation_key = :operation_key;

COMMIT;
~~~

Nếu INSERT không trả dòng, đọc record đã có trong transaction mới hoặc theo isolation policy, so sánh payload hash và trả result ID đã lưu. Nếu hash khác, rollback và báo conflict. Không chạy INSERT invoice lần nữa.

Trong code thật, nhánh conflict phải được xử lý rõ ràng; đoạn SQL trên minh họa nhánh key mới. Với READ COMMITTED, unique constraint sẽ điều phối các insert cạnh tranh; ứng dụng vẫn phải xử lý deadlock/serialization failure bằng retry transaction an toàn.

## 11. Transactional outbox khi cần publish event

Một lỗi thường gặp khác là cập nhật database rồi publish message ở hai thao tác riêng:

~~~text
UPDATE orders SET status = 'PAID'
PUBLISH OrderPaid
~~~

Nếu database commit thành công nhưng broker publish thất bại, hệ thống có trạng thái PAID nhưng không có event. Nếu publish thành công rồi database rollback, consumer nhận event cho thay đổi chưa tồn tại.

Transactional outbox giải quyết dual-write gap bằng cách ghi domain state và outbox row trong cùng transaction:

~~~mermaid
flowchart TD
    C["Command handler"] --> T["Database transaction"]
    T --> D["Update domain state"]
    T --> O["Insert outbox event"]
    D --> X["Commit together"]
    O --> X
    X --> R["Outbox relay"]
    R --> B["Message broker"]
    B --> K["Consumer inbox / idempotency"]
~~~

Relay đọc các outbox row chưa publish, gửi message rồi đánh dấu đã gửi. Nếu relay publish thành công nhưng crash trước khi đánh dấu, nó có thể publish lại. Vì vậy outbox bảo đảm event không bị mất trong dual-write gap, nhưng relay vẫn thường hoạt động at-least-once; consumer cần idempotency/inbox.

Outbox row nên có event ID ổn định, aggregate ID, event type, schema version, payload và created_at. Relay cần batch, lock/claim strategy, retry/backoff, retention và metric cho oldest unpublished event.

## 12. External API và idempotency key

Khi side effect nằm ở dịch vụ HTTP bên ngoài, transaction database của consumer không thể tự rollback thao tác remote. Hãy kiểm tra API có hỗ trợ idempotency key hoặc client-supplied request ID hay không.

Ví dụ request:

~~~http
POST /v1/invoices
Idempotency-Key: tenant-7:create-invoice:event-42
Content-Type: application/json

{
  "orderId": "order-42",
  "amount": "150000.00",
  "currency": "VND"
}
~~~

Consumer phải gửi cùng key và cùng request semantics ở mọi attempt. API provider cần lưu key, payload hash và kết quả, đồng thời bảo đảm các request đồng thời cùng key không tạo hai tài nguyên.

Đọc kỹ contract của provider:
- Key được scope theo account, endpoint hay tenant?
- Key được giữ trong bao lâu?
- Request cùng key nhưng body khác trả lỗi gì?
- Request đang xử lý có trả trạng thái in-progress không?
- Kết quả cũ có thể được truy vấn lại bằng key không?
- Có giới hạn kích thước key hoặc rate limit không?

Nếu provider chỉ hỗ trợ idempotency key trong 24 giờ, replay sau 7 ngày có thể tạo side effect mới. Retention phía client và replay policy phải phù hợp với retention thật của provider.

## 13. Khi API bên ngoài không hỗ trợ idempotency

Nếu remote API không có idempotency key, không thể tự tạo exactly-once chỉ bằng cách ghi một cờ local trước hoặc sau HTTP call. Cả hai thứ tự đều có failure window:

| Thứ tự | Failure window |
|---|---|
| Ghi local sent=true rồi gọi API | Crash sau ghi local nhưng trước call: side effect bị bỏ sót |
| Gọi API rồi ghi local sent=true | API thành công nhưng crash trước ghi local: retry có thể lặp side effect |

Những lựa chọn thực tế:
- Dùng remote natural idempotency, ví dụ PUT tới resource ID do client định trước.
- Tạo resource bằng unique business reference mà provider kiểm tra uniqueness.
- Query/reconcile trạng thái remote trước khi quyết định retry sau ambiguous outcome.
- Dùng workflow có trạng thái UNKNOWN và yêu cầu đối soát khi không thể xác định.
- Thiết kế compensation/saga nếu nghiệp vụ cho phép hoàn tác một side effect đã thực hiện.
- Chấp nhận at-least-once và xử lý duplicate ở phía nhận nếu có thể.

Không tự động gửi lại một lệnh không idempotent chỉ vì client timeout. Nếu không có cách xác định kết quả, đưa operation vào reconciliation queue và tra cứu theo business reference.

## 14. Deduplication retention phải bao phủ replay horizon

Idempotency record không thể bị xóa quá sớm. Thời gian giữ cần lớn hơn khoảng thời gian tối đa mà message có thể được redeliver, retry hoặc replay.

Xem xét:
- Broker retention và thời gian consumer có thể bị offline.
- Retry schedule và thời gian circuit breaker mở.
- Checkpoint restore hoặc disaster recovery.
- Manual replay/backfill từ archive.
- Thời gian provider giữ idempotency key.
- Quy định audit và nghiệp vụ về duplicate.

Nếu dedup state hết hạn sau 7 ngày nhưng archive cho phép replay 30 ngày, event cũ có thể tạo side effect mới ở ngày thứ 20. Có thể cần giữ tombstone lâu hơn payload đầy đủ, hoặc dùng unique business constraint lâu dài.

Không xóa idempotency record chỉ theo TTL chung nếu mỗi loại operation có replay horizon khác nhau. Hãy xác định retention theo operation type và policy replay.

## 15. Race condition khi nhiều worker retry cùng key

Idempotency key chỉ có tác dụng khi nơi thực hiện side effect xử lý cạnh tranh đúng cách. Hai worker có thể nhận cùng message do rebalance, visibility timeout hoặc retry song song. Nếu cả hai cùng đọc trạng thái chưa xử lý rồi cùng gọi API, side effect vẫn có thể bị lặp.

Các lớp bảo vệ thường dùng:
- Unique constraint trên consumer và operation_key trong database.
- Atomic insert-if-absent hoặc compare-and-set.
- Row lock/lease có thời hạn nếu cần serialize operation dài.
- Provider-side idempotency key với xử lý atomic.
- Fencing token/version để worker cũ không ghi đè kết quả của worker mới.

Không giữ database transaction mở trong thời gian gọi network dài nếu có thể tránh. Thay vào đó, claim operation bằng lease/claim token, thực hiện remote call với idempotency key, rồi cập nhật kết quả; lease expiry và worker takeover phải vẫn dùng cùng operation identity. Nếu không có remote idempotency, takeover sau timeout cần reconciliation trước khi gửi lại.

## 16. Retry loại lỗi nào?

Không phải lỗi nào cũng nên retry. Phân loại theo nguyên nhân và khả năng thành công khi thử lại:

| Lỗi | Hướng xử lý thường gặp |
|---|---|
| Network timeout/reset | Có thể retry, nhưng outcome có thể ambiguous; dùng idempotency key hoặc reconcile |
| HTTP 429 | Tôn trọng Retry-After, giảm tốc và retry có giới hạn |
| HTTP 5xx | Có thể transient; retry với backoff và budget |
| HTTP 400 validation | Permanent failure; sửa dữ liệu hoặc quarantine |
| HTTP 401/403 | Kiểm tra credential/permission; tránh retry liên tục |
| Unique conflict | Đọc operation đã tồn tại và xác minh cùng payload |
| Deadlock/serialization failure | Có thể retry toàn transaction nếu transaction không tạo external side effect |
| Business rejection | Không retry nếu điều kiện nghiệp vụ chưa thay đổi |
| Unknown schema/version | Route theo compatibility policy, không retry vô hạn |

Retry chỉ an toàn khi operation có thể lặp hoặc khi hệ thống biết chắc lần trước chưa thực hiện. Với lỗi không rõ outcome, xử lý như một trạng thái riêng thay vì coi mọi timeout là thất bại chắc chắn.

## 17. Exponential backoff, jitter và retry budget

Retry liên tục có thể làm hệ thống đang lỗi càng quá tải. Exponential backoff tăng khoảng chờ theo số attempt; jitter phân tán các lần thử để tránh hàng nghìn worker cùng retry tại một thời điểm.

~~~text
delay = random(0, min(maxDelay, baseDelay * 2^attempt))
~~~

Đặt rõ:
- Maximum attempts.
- Maximum elapsed retry time.
- Maximum delay.
- Jitter strategy.
- Retry budget theo service hoặc tenant.
- Deadline còn lại của operation.
- Điều kiện dừng và nơi chuyển operation sau khi hết budget.

Không retry vượt deadline của command. Nếu operation hết hạn, đánh dấu timeout/unknown theo policy và chuyển sang reconciliation hoặc DLQ. Retry budget giúp tránh một message lỗi tiêu thụ vô hạn worker, connection và queue capacity.

## 18. Cancellation và timeout không đồng nghĩa rollback

Hủy Future, cancel subscription hoặc timeout ở client không tự hoàn tác side effect đã được server commit. Hủy chỉ có thể ngăn công việc chưa bắt đầu hoặc yêu cầu downstream dừng nếu API hỗ trợ cancellation.

Ví dụ: consumer gửi POST tạo shipment, sau 2 giây client timeout và cancel future. Server vẫn có thể hoàn thành tạo shipment ở giây thứ 3. Nếu consumer lập tức retry bằng key mới, sẽ có hai shipment.

Khi timeout:
1. Giữ nguyên idempotency key.
2. Tra cứu trạng thái operation nếu API hỗ trợ.
3. Nếu remote báo đã hoàn tất, lưu kết quả và tiếp tục.
4. Nếu remote xác nhận chưa nhận/không thực hiện, có thể retry.
5. Nếu outcome vẫn unknown, giữ trạng thái UNKNOWN và reconciliation thay vì tạo operation mới.

## 19. Ordering và side effect theo key

Deduplication không tự bảo đảm thứ tự. Hai event khác nhau của cùng order có thể được xử lý đồng thời hoặc retry lệch thứ tự.

Ví dụ:
- OrderCreated(version=1) tạo order.
- OrderCancelled(version=2) hủy order.

Nếu event version 2 được áp dụng trước version 1, retry của event 1 có thể vô tình khôi phục trạng thái cũ. Cần sequence/version check, partition theo business key hoặc state transition có điều kiện.

Ví dụ update có điều kiện:

~~~sql
UPDATE orders
SET status = :new_status, version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;
~~~

Nếu update không ảnh hưởng dòng nào, kiểm tra event đã được áp dụng, event đến sai thứ tự hay version bị thiếu. Không đơn giản retry mãi một transition không thể hợp lệ.

## 20. Side effect nhiều bước: Saga và compensation

Một workflow có thể thực hiện nhiều side effect trên nhiều hệ thống: giữ hàng, thu tiền, tạo shipment và gửi thông báo. Không có một transaction ACID chung cho toàn bộ dịch vụ.

Saga chia workflow thành các bước có trạng thái và hành động bù:

~~~mermaid
flowchart TD
    A["Reserve inventory"] --> B["Charge payment"]
    B --> C["Create shipment"]
    C --> D["Complete order"]
    B -->|failure| X["Release inventory"]
    C -->|failure| Y["Refund or manual review"]
~~~

Compensation không phải rollback vật lý. Hoàn tiền là một side effect mới; nó cũng cần idempotency key và retry policy. Mỗi bước saga nên có operation ID ổn định, trạng thái durable và compensation tương ứng nếu nghiệp vụ cho phép.

Không giả định mọi side effect đều có thể bù. Email đã gửi không thể thu hồi; webhook đã được đối tác xử lý không thể xóa khỏi hệ thống của họ. Với những bước này, cần thiết kế nội dung có thể gửi lặp an toàn hoặc chấp nhận at-least-once với cơ chế xử lý duplicate ở phía nhận.

## 21. Exactly-once phải nêu rõ ranh giới

Không nên tuyên bố toàn bộ pipeline exactly-once chỉ vì broker có transaction hoặc engine có checkpoint. Guarantee cần được kiểm tra tại từng ranh giới:

| Ranh giới | Cơ chế có thể cung cấp guarantee |
|---|---|
| Source offset + operator state | Checkpoint/transaction do runtime hỗ trợ |
| Database mutation | Database transaction + inbox/unique key |
| Database state + event publish intent | Transactional outbox |
| Broker publish | Broker transaction/idempotent producer theo broker contract |
| External HTTP side effect | Provider-side idempotency key hoặc natural unique operation |
| Email/webhook | Provider/receiver deduplication hoặc chấp nhận duplicate |

Checkpoint có thể bảo đảm state operator và source position được khôi phục nhất quán trong phạm vi runtime. Nhưng nếu operator gọi HTTP API rồi checkpoint chưa hoàn tất, restore có thể gọi API lần nữa. Muốn side effect bên ngoài an toàn, phải đưa operation identity qua ranh giới đó.

Guarantee end-to-end là kết quả phối hợp của mọi thành phần. Một mắt xích không idempotent có thể làm toàn workflow tạo duplicate dù các stage khác có exactly-once state.

## 22. Tình huống end-to-end: xử lý OrderPaid

Giả sử hệ thống nhận OrderPaid và cần cập nhật order, tạo invoice, sau đó phát InvoiceCreated.

~~~mermaid
flowchart LR
    B["Broker: OrderPaid"] --> C["Consumer"]
    C --> I["Inbox + DB transaction"]
    I --> D["Update order / create invoice"]
    I --> O["Insert outbox event"]
    O --> R["Outbox relay"]
    R --> E["InvoiceCreated topic"]
    E --> K["Downstream inbox"]
~~~

Thiết kế:
1. Producer tạo eventId ổn định khi phát OrderPaid.
2. Consumer tạo operation key từ tenant, operation type và eventId.
3. Trong một database transaction, consumer insert inbox key với payload hash.
4. Nếu key mới, cập nhật order và tạo invoice theo unique order reference.
5. Ghi InvoiceCreated vào outbox trong cùng transaction.
6. Commit transaction, rồi mới xác nhận source offset theo semantics của consumer.
7. Outbox relay publish event với eventId ổn định.
8. Consumer downstream dùng inbox riêng để deduplicate InvoiceCreated.

Các failure window:

| Điểm crash | Kết quả và hành động khi retry |
|---|---|
| Trước transaction | Không có thay đổi; xử lý lại từ đầu |
| Trong transaction trước commit | DB rollback; xử lý lại từ đầu |
| Sau commit trước offset ack | Broker redeliver; inbox trả kết quả đã lưu, không tạo invoice lần nữa |
| Sau publish outbox trước khi relay đánh dấu sent | Có thể publish duplicate; downstream inbox deduplicate |
| Sau downstream commit trước ack | Redelivery; downstream inbox ngăn side effect lặp |

Thiết kế này không yêu cầu broker và database dùng chung một transaction phân tán. Mỗi ranh giới dùng cơ chế durable phù hợp và các consumer xử lý duplicate an toàn.

## 23. Ví dụ Java 17: giữ idempotency key qua HTTP retry

Ví dụ sau dùng Java HttpClient để gửi request với một key được tạo từ event identity. Nếu client timeout và cần thử lại, hãy tạo request mới nhưng giữ nguyên key và body logic.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class InvoiceClient {
    private final HttpClient client = HttpClient.newHttpClient();
    private final URI endpoint = URI.create("https://billing.example.test/v1/invoices");

    public CompletableFuture<HttpResponse<String>> createInvoice(
            String tenantId, String eventId, String jsonBody) {
        String key = tenantId + ":create-invoice:" + eventId;

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(3))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", key)
                .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
                .build();

        return client.sendAsync(request, HttpResponse.BodyHandlers.ofString());
    }
}
~~~

Đoạn code chỉ minh họa việc giữ key ổn định. Nó chưa tự triển khai retry, lưu kết quả hay reconciliation. An toàn khi retry phụ thuộc vào việc billing provider thực sự hỗ trợ header này, lưu key bền vững, xử lý concurrent request atomic và trả lại cùng kết quả cho request lặp.

Không sinh key trong từng lần gọi createInvoice từ một UUID ngẫu nhiên. Trong ví dụ, key được suy ra từ tenant và eventId nên cùng một event tạo cùng operation key qua restart.

## 24. Kiểm thử failure window và duplicate

Unit test chỉ gọi handler hai lần liên tiếp chưa đủ để kiểm tra toàn bộ rủi ro. Cần mô phỏng crash và timeout ở các điểm trước/sau commit:

1. Gửi cùng event hai lần tuần tự; xác minh chỉ có một domain mutation.
2. Gửi cùng event đồng thời từ hai worker; xác minh unique constraint chỉ cho một operation thắng.
3. Crash trước database commit; xác minh retry có thể thực hiện side effect.
4. Crash ngay sau commit nhưng trước offset ack; xác minh retry trả kết quả đã lưu.
5. Giả lập remote API commit nhưng response bị mất; retry cùng key phải trả cùng resource ID.
6. Gửi cùng key với payload hash khác; xác minh conflict và không áp dụng payload thứ hai.
7. Làm outbox relay crash sau publish nhưng trước đánh dấu sent; downstream phải deduplicate.
8. Replay event sau thời gian dài; xác minh dedup retention còn hiệu lực.
9. Làm DLQ hoặc reconciliation store unavailable; xác minh source không ack theo cách gây mất operation.
10. Gửi event version sai thứ tự; xác minh conditional update không ghi đè trạng thái mới.

Fault injection có thể đặt hook sau mỗi bước quan trọng: trước request, sau server commit, trước client ack, trước checkpoint và sau outbox publish. Test nên kiểm tra cả số lần side effect thực sự được tạo, không chỉ số lần handler được gọi.

## 25. Quan sát retry và idempotency trong production

Metrics cần giúp phân biệt retry bình thường với duplicate hoặc retry storm:
- Message delivery count và handler attempt count.
- Idempotency hit/miss/conflict count.
- Duplicate event rate theo consumer và operation type.
- Side effect success/failure/unknown count.
- Retry count theo error category.
- Retry delay và elapsed retry time.
- In-progress operation age.
- Outbox oldest unpublished age và backlog count.
- DLQ/reconciliation backlog.
- Provider timeout, 429, 5xx và idempotency response rate.

Log có cấu trúc nên chứa run ID, consumer, operation type, event ID đã mask hoặc correlation ID, idempotency key hash, attempt, error category và trạng thái operation. Không log token, credential hoặc payload nhạy cảm.

Không dùng event ID hoặc idempotency key thô làm metric label nếu cardinality cao. Metric label nên là consumer, operation type, provider, result category; key cụ thể phù hợp hơn với log/trace được kiểm soát.

Alert khi duplicate rate tăng bất thường, idempotency conflict xuất hiện, UNKNOWN operation tồn tại quá lâu, outbox backlog tăng hoặc retry budget bị tiêu thụ nhanh. Các tín hiệu này thường chỉ ra producer bug, provider contract thay đổi hoặc dependency đang lỗi.

## 26. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo idempotency key mới mỗi attempt | Server xem retry là operation mới | Dùng event/business operation ID ổn định |
| Chỉ deduplicate trong memory | Restart làm mất lịch sử | Lưu bền vững với unique constraint |
| Check-then-insert không atomic | Hai worker cùng thực hiện side effect | Atomic insert/CAS hoặc transaction |
| Lưu processed flag tách khỏi domain mutation | Crash tạo trạng thái lệch | Commit inbox và mutation cùng transaction |
| Publish event sau DB commit bằng hai lệnh rời | Mất event hoặc phát event giả | Transactional outbox |
| Cho rằng outbox relay không thể duplicate | Consumer downstream có thể áp dụng lặp | Inbox/idempotency ở consumer |
| Retry mọi timeout bằng key mới | Tạo side effect sau ambiguous outcome | Giữ key, query/reconcile trạng thái |
| Xóa dedup key trước replay horizon | Replay cũ tạo side effect mới | Retention theo operation/replay policy |
| Retry poison/permanent failure vô hạn | Tắc partition và tăng tải | Phân loại lỗi, retry budget và DLQ |
| Bỏ qua payload mismatch cùng key | Trả kết quả cũ cho command khác | Lưu hash và báo conflict |
| Coi cancel là rollback | Remote operation vẫn có thể commit | Trạng thái UNKNOWN và reconciliation |
| Chỉ kiểm thử handler chạy hai lần | Bỏ sót crash/concurrency window | Fault injection quanh commit/ack/publish |

## 27. Checklist thiết kế retry an toàn

- Side effect nào được tạo và hệ thống nào sở hữu nó?
- Operation identity có ổn định qua retry, restart và replay không?
- Key có scope theo tenant, resource và operation type không?
- Cùng key nhưng payload khác có bị phát hiện không?
- Dedup state có bền vững và có unique constraint không?
- Inbox và domain mutation có nằm trong cùng transaction không?
- Database update và publish event có dùng outbox không?
- Consumer downstream có deduplicate message từ outbox relay không?
- Provider bên ngoài có hỗ trợ idempotency key và retention bao lâu?
- Timeout/ambiguous outcome có chuyển sang query hoặc reconciliation không?
- Retry có phân loại lỗi, max attempts, backoff, jitter và deadline không?
- Dedup retention có bao phủ broker retention và manual replay horizon không?
- Ordering/version check có bảo vệ state transition không?
- Metrics/log có cho thấy duplicate, conflict, unknown và retry storm không?
- Có test crash trước/sau commit, publish và ack không?

## 28. Bài tập vận dụng

Một consumer nhận PaymentRequested từ broker. Consumer gọi payment provider bằng HTTP POST. Nếu response đến trong 2 giây, consumer ghi payment_status = SUCCEEDED và commit offset. Nếu timeout, framework tự retry handler với một request mới. Hiện tại mỗi request tạo UUID mới và provider không nhận idempotency key.

**Câu hỏi:**

1. Vì sao timeout không chứng minh payment chưa được tạo?
2. Vì sao UUID mới ở mỗi attempt không chống được duplicate?
3. Event cần field identity nào để tạo operation key ổn định?
4. Nếu provider hỗ trợ idempotency key, consumer cần gửi gì qua mọi attempt?
5. Nếu provider không hỗ trợ idempotency, nên xử lý ambiguous outcome thế nào?
6. Vì sao ghi payment_status sau HTTP call vẫn có failure window?
7. Inbox/outbox giúp gì trong workflow này và giới hạn ở đâu?
8. Dedup state cần được giữ trong bao lâu?
9. Những lỗi nào nên retry và lỗi nào nên quarantine?
10. Cần test những điểm crash nào để chứng minh side effect không bị lặp?

**Đáp án gợi ý:**

1. Provider có thể đã commit payment nhưng response bị mất trên đường về consumer.
2. Mỗi UUID được xem là operation mới; provider không thể biết các request là cùng một payment intent.
3. Dùng paymentRequestId/eventId ổn định, kết hợp tenant và operation type.
4. Gửi cùng key và cùng request payload; provider phải lưu key/result atomic và có retention đủ dài.
5. Tra cứu theo business reference, đưa operation vào trạng thái UNKNOWN/reconciliation và chỉ retry khi biết an toàn.
6. Consumer có thể crash sau provider commit nhưng trước database update/offset commit; broker redeliver và HTTP call lặp.
7. Inbox giúp deduplicate message và atomic hóa cập nhật DB; outbox giúp phát event sau DB commit. Chúng không tự làm payment provider tham gia transaction; provider vẫn cần idempotency hoặc reconciliation.
8. Ít nhất phải bao phủ thời gian retry, broker retention, disaster recovery và replay horizon; đối chiếu với provider key retention.
9. Timeout/429/5xx có thể transient nhưng cần key/reconciliation và budget; validation/business rejection thường là permanent, nên quarantine hoặc trả lỗi cuối.
10. Test crash trước call, sau provider commit nhưng trước response, sau response nhưng trước DB commit, sau DB commit nhưng trước offset ack và replay sau retention.

### Ghi nhớ

**Retry làm tăng khả năng phục hồi nhưng cũng có thể lặp side effect khi kết quả lần trước không rõ ràng.** Dùng operation identity ổn định, idempotency key, unique constraint, inbox/outbox và transaction ở đúng ranh giới. Phân loại lỗi, giới hạn retry, giữ dedup state đủ lâu và reconciliation các outcome không xác định. Mục tiêu là cho phép handler chạy lại mà không tạo thêm hiệu ứng nghiệp vụ ngoài ý muốn.
