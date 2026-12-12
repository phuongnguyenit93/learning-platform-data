# Kiểm tra replay và idempotency ở consumer

Message broker thường giao message theo mô hình ít nhất một lần (at-least-once). Consumer có thể nhận lại cùng một message khi xử lý xong nhưng chưa kịp xác nhận (ack), khi kết nối bị ngắt, khi broker redeliver hoặc khi vận hành replay từ dead-letter queue (DLQ). Vì vậy, một consumer an toàn phải giả định message có thể xuất hiện nhiều lần và bảo đảm việc xử lý lặp không tạo thêm tác động ngoài ý muốn.

Replay và duplicate có liên quan nhưng không hoàn toàn giống nhau. Duplicate thường là cùng một message được giao lại; replay có thể là việc phát lại có chủ đích một message cũ hoặc một request đã từng hợp lệ. Idempotency bảo đảm một thao tác được thực hiện lặp lại vẫn có kết quả nghiệp vụ tương đương một lần. Replay detection giúp nhận ra một message hoặc thao tác đã được xử lý trong một phạm vi thời gian/chính sách nhất định. Cả hai cần được thiết kế ở consumer và storage, không chỉ dựa vào broker.

Trong phạm vi kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, consumer phải xác minh nguồn và schema của message, dùng định danh ổn định để nhận diện thao tác, ghi dấu xử lý bền vững và phối hợp commit dữ liệu với ack. Với side effect ở hệ thống ngoài, cần cơ chế idempotency tương ứng hoặc outbox/inbox để tránh gửi lặp.

## 1. Vì sao consumer có thể nhận cùng message nhiều lần?

Một luồng message thường có các bước: broker giao message, consumer xử lý, consumer lưu kết quả rồi xác nhận message. Nếu consumer chết hoặc mất kết nối ở giữa các bước, broker có thể không biết xử lý đã hoàn tất hay chưa và giao lại message.

Các tình huống phổ biến:

- Consumer đã commit database nhưng crash trước khi gửi ack; broker giao lại message.
- Consumer gửi ack trước khi commit dữ liệu; process crash khiến message bị mất dù thay đổi nghiệp vụ chưa được lưu.
- Ack bị mất trên đường truyền hoặc consumer mất kết nối trước khi broker ghi nhận.
- Broker redeliver message khi visibility timeout hoặc lease hết hạn trong lúc xử lý còn chạy.
- Consumer group rebalance khiến message đang xử lý được giao cho consumer khác.
- Operator hoặc workflow tự động đưa message từ DLQ trở lại queue.
- Một producer gửi lại cùng event sau timeout vì không biết lần publish trước đã thành công hay chưa.

Do đó, không nên giả định mỗi message chỉ đến đúng một lần. Ngay cả khi broker cung cấp một số tính năng exactly-once hoặc transaction, phạm vi bảo đảm thường chỉ nằm trong ranh giới cụ thể của broker và không tự động bao phủ database, email, payment provider hay API bên ngoài.

## 2. Phân biệt message ID, idempotency key và business key

Ba loại định danh có mục đích khác nhau:

| Định danh | Mục đích | Ví dụ |
|---|---|---|
| Message ID | Nhận diện một message cụ thể qua các lần giao lại | UUID do producer tạo và giữ nguyên khi retry publish |
| Idempotency key | Nhận diện một lần thực hiện thao tác nghiệp vụ | `payment-capture:order-123:attempt-1` theo hợp đồng nghiệp vụ |
| Business key | Nhận diện đối tượng hoặc hành động nghiệp vụ duy nhất | `order_id`, `invoice_id`, `shipment_id` |

Nếu producer retry publish, message ID phải ổn định qua các lần retry của cùng event. Nếu mỗi lần retry tạo ID mới, consumer không thể nhận ra đó là cùng một message chỉ bằng message ID.

Message ID cũng có thể chưa đủ. Hai message khác ID có thể yêu cầu cùng một thao tác nghiệp vụ, ví dụ hai event cùng yêu cầu capture một khoản thanh toán cho một order. Khi nghiệp vụ chỉ cho phép capture một lần, cần ràng buộc business key hoặc idempotency key riêng cho thao tác capture.

Không dùng một key chung cho nhiều loại thao tác. Ví dụ `order-123` có thể có các hành động reserve, capture và refund; mỗi hành động cần namespace hoặc operation type riêng để không chặn nhầm thao tác hợp lệ.

## 3. Xác định idempotency semantics trước khi viết consumer

Idempotent không chỉ có nghĩa là bỏ qua message trùng. Cần định nghĩa trạng thái cuối cùng mà thao tác phải tạo ra khi được gọi nhiều lần.

Ví dụ:

- `SET account.status = 'active'` có thể idempotent nếu cùng một giá trị được đặt nhiều lần.
- `balance = balance + amount` không idempotent nếu mỗi lần xử lý đều cộng thêm tiền.
- Gửi email, tạo shipment hoặc gọi API thanh toán thường tạo side effect mới mỗi lần nếu không có deduplication.
- Ghi một bản ghi audit mới cho mỗi lần giao message có thể tạo nhiều bản ghi dù nghiệp vụ chỉ cần một event đã xử lý.

Hãy mô tả invariant nghiệp vụ: một order chỉ được capture một lần; một invoice chỉ được phát hành một lần; một event chỉ tạo một transition; hoặc một thông báo có thể gửi lại nhưng phải dùng cùng provider idempotency key. Sau đó chọn key, transaction và unique constraint để thực thi invariant.

Idempotency không đồng nghĩa với việc mọi lần xử lý đều phải trả cùng response byte-for-byte. Consumer có thể ghi nhận duplicate và kết thúc thành công mà không chạy lại side effect; điều quan trọng là trạng thái nghiệp vụ không bị nhân đôi.

## 4. Tạo khóa deduplication ổn định

Một idempotency key tốt có các đặc điểm:

- Được tạo ở producer hoặc tại ranh giới tiếp nhận thao tác, không sinh mới mỗi lần retry.
- Có namespace theo consumer, tenant hoặc loại thao tác nếu các phạm vi đó độc lập.
- Không phụ thuộc vào thứ tự field trong JSON hoặc một biểu diễn payload không ổn định.
- Có độ dài và định dạng giới hạn; không dùng trực tiếp chuỗi tùy ý làm tên file hoặc SQL fragment.
- Không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- Có quy tắc rõ khi cùng key xuất hiện với payload khác.

Ví dụ một key nghiệp vụ có thể được tạo từ operation type và ID của đối tượng: `invoice.issue:inv-4821`. Nếu một invoice có thể phát hành nhiều phiên bản hợp lệ, thêm version hoặc sequence nghiệp vụ vào key.

Không chỉ hash toàn bộ payload rồi dùng hash làm idempotency key một cách mặc định. Hai thao tác hợp lệ có thể có payload giống hệt nhau nhưng cần được thực hiện riêng; ngược lại, cùng một thao tác có thể có representation JSON khác thứ tự field. Hash payload hữu ích để phát hiện cùng key nhưng nội dung khác, sau khi canonicalize theo schema, nhưng không thay thế business identity.

## 5. Lưu dấu đã xử lý một cách bền vững

Consumer cần một kho deduplication bền vững, thường là bảng inbox hoặc processed-message. Dấu đã xử lý phải tồn tại lâu hơn khoảng thời gian broker, DLQ và quy trình vận hành có thể phát lại message.

Một bảng đơn giản:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name   TEXT NOT NULL,
    message_id      TEXT NOT NULL,
    payload_hash    TEXT NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Khóa chính tạo ràng buộc duy nhất ở database. Điều này quan trọng khi hai consumer instance nhận cùng message gần như đồng thời. Một bước `SELECT` để kiểm tra trước rồi mới `INSERT` không đủ an toàn: cả hai instance có thể cùng thấy chưa tồn tại và cùng thực hiện side effect. Unique constraint hoặc thao tác atomic tương đương phải là trọng tài cuối cùng.

`consumer_name` phân tách trạng thái xử lý của các consumer độc lập. Cùng một event có thể cần được xử lý một lần bởi consumer gửi email và một lần bởi consumer cập nhật search index; khóa chỉ dựa trên message ID toàn hệ thống có thể chặn nhầm consumer thứ hai.

Nếu cần deduplicate theo thao tác nghiệp vụ, tạo unique constraint riêng trên operation key hoặc business key, ví dụ `(operation_type, invoice_id)`. Chọn phạm vi key theo invariant nghiệp vụ, không chỉ theo cấu trúc broker.

## 6. Ghi inbox và thay đổi nghiệp vụ trong cùng transaction

Với side effect nằm trong cùng database, thao tác ghi dấu đã nhận và cập nhật dữ liệu nghiệp vụ nên nằm trong một transaction. Khi transaction commit, cả hai cùng tồn tại; khi rollback, cả hai cùng bị hủy.

Ví dụ PostgreSQL:

~~~sql
BEGIN;

INSERT INTO consumer_inbox
    (consumer_name, message_id, payload_hash)
VALUES
    ('order-projection', $1, $2)
ON CONFLICT (consumer_name, message_id) DO NOTHING
RETURNING message_id;

-- Chỉ tiếp tục cập nhật projection nếu INSERT trả về một hàng.
UPDATE order_projection
SET status = $3, updated_at = now()
WHERE order_id = $4;

COMMIT;
~~~

Đây là phác thảo transaction; ứng dụng phải kiểm tra kết quả `RETURNING`. Nếu không có hàng được trả về, message đã được ghi nhận trước đó và consumer không chạy lại thay đổi nghiệp vụ. Nếu insert thành công nhưng cập nhật projection thất bại, rollback cả transaction để broker có thể giao lại.

Pseudo-code:

~~~text
begin database transaction
  insert inbox key with unique constraint
  if key already exists:
      compare stored payload fingerprint if available
      if same operation: mark as duplicate and stop
      if key reused with different content: raise integrity alert
  validate and apply business state transition
commit transaction
acknowledge broker message
~~~

Ack chỉ nên được gửi sau khi transaction đã commit. Nếu process crash sau commit nhưng trước ack, broker giao lại; lần xử lý sau gặp inbox key đã tồn tại và không lặp thay đổi nghiệp vụ. Nếu ack trước commit, crash có thể làm mất message mà không có thay đổi bền vững.

## 7. Ví dụ consumer với transaction và deduplication

Ví dụ Node.js với PostgreSQL minh họa việc insert inbox key, xử lý duplicate và commit trước ack:

~~~js
async function consumeOrderEvent(message, broker) {
  const event = validateOrderEvent(message.value);
  const payloadHash = hashCanonicalEvent(event);
  const client = await pool.connect();

  try {
    await client.query('BEGIN');

    const inserted = await client.query(
      `INSERT INTO consumer_inbox
         (consumer_name, message_id, payload_hash)
       VALUES ($1, $2, $3)
       ON CONFLICT (consumer_name, message_id) DO NOTHING
       RETURNING message_id`,
      ['order-projection', event.messageId, payloadHash]
    );

    if (inserted.rowCount === 0) {
      const previous = await client.query(
        `SELECT payload_hash FROM consumer_inbox
         WHERE consumer_name = $1 AND message_id = $2`,
        ['order-projection', event.messageId]
      );

      if (previous.rows[0].payload_hash !== payloadHash) {
        throw new Error('Message ID reused with different payload');
      }

      await client.query('COMMIT');
      await broker.ack(message);
      return { duplicate: true };
    }

    await applyOrderTransition(client, event);
    await client.query('COMMIT');
    await broker.ack(message);
    return { duplicate: false };
  } catch (error) {
    await client.query('ROLLBACK');
    throw error;
  } finally {
    client.release();
  }
}
~~~

Ví dụ giả định `validateOrderEvent`, `hashCanonicalEvent`, `applyOrderTransition` và `broker.ack` đã được triển khai theo hợp đồng hệ thống. Trong code production, cần xử lý riêng trường hợp ack thất bại sau commit: không rollback được transaction đã commit; để broker redeliver và dựa vào inbox key để bỏ qua side effect lần sau.

Không nên ném lỗi cho mọi duplicate hợp lệ vì broker có thể retry vô hạn. Duplicate cùng key và cùng nội dung thường được ack như đã xử lý. Cùng key nhưng payload khác là tình huống vi phạm integrity; cần quarantine/DLQ hoặc cảnh báo theo chính sách, không âm thầm coi là duplicate bình thường.

## 8. Side effect bên ngoài: email, payment và API khác

Transaction database không thể tự động rollback một email đã gửi hoặc một payment API đã thực hiện. Nếu consumer gọi dịch vụ ngoài rồi mới commit inbox, crash giữa hai bước có thể làm side effect được lặp khi message redeliver.

Có ba cách tiếp cận thường dùng:

1. **Idempotency key ở provider:** gửi cùng một key ổn định cho mọi retry của cùng thao tác. Provider phải cam kết deduplicate key trong một phạm vi và thời gian được tài liệu hóa.
2. **Transactional outbox:** trong cùng transaction với thay đổi nghiệp vụ và inbox, ghi một outbox command. Dispatcher gửi command ra ngoài và retry; consumer phía nhận hoặc provider cần idempotency key.
3. **Saga/compensation:** với workflow nhiều dịch vụ, mô hình hóa từng bước và hành động bù khi không thể hoàn tác trực tiếp. Compensation không xóa được mọi side effect, nên từng bước vẫn cần idempotency.

Ví dụ luồng transaction outbox (các bước có điều kiện được điều khiển bởi ứng dụng):

~~~text
BEGIN;

INSERT INTO consumer_inbox
    (consumer_name, message_id, payload_hash)
VALUES ('billing-consumer', :message_id, :payload_hash)
ON CONFLICT (consumer_name, message_id) DO NOTHING
RETURNING message_id;

if INSERT returned no row:
    COMMIT;                 -- duplicate: không cập nhật invoice, không tạo outbox
    stop processing;

UPDATE invoices
SET status = 'payment_requested'
WHERE invoice_id = :invoice_id
  AND status = 'approved'
RETURNING invoice_id;

if UPDATE did not change the expected row:
    ROLLBACK;               -- trạng thái không hợp lệ hoặc đối tượng không tồn tại
    handle business conflict;

INSERT INTO outbox
    (event_id, event_type, idempotency_key, payload, created_at)
VALUES
    (:event_id, 'CapturePayment', :idempotency_key, :payload, now());

COMMIT;
~~~

Ứng dụng phải kiểm tra số hàng được `RETURNING` ở cả inbox insert và invoice update. Chỉ khi inbox insert mới thành công và chuyển trạng thái invoice hợp lệ thì outbox command mới được ghi. Dispatcher đọc outbox, gửi yêu cầu capture với key ổn định như `invoice.capture:inv-4821`, rồi đánh dấu đã gửi. Nếu dispatcher crash sau khi provider xử lý nhưng trước khi cập nhật outbox, nó có thể gửi lại; provider cần deduplicate cùng key. Nếu provider không hỗ trợ idempotency, cần một giao thức đối soát hoặc trạng thái truy vấn để xác định kết quả trước khi retry mù.

Không đánh dấu outbox hoàn tất trước khi biết kết quả gửi. Cũng không giữ transaction database mở trong lúc gọi mạng lâu; transaction ngắn giúp giảm lock và tránh cạn connection.

## 9. Replay detection cho webhook và message có chữ ký

Một message có chữ ký hợp lệ vẫn có thể bị phát lại. Chữ ký chứng minh payload được tạo bởi bên có khóa và chưa bị sửa theo thuật toán ký; nó không tự chứng minh message mới hoặc chưa được xử lý.

Với webhook hoặc message ký ở tầng ứng dụng, thường cần kết hợp:

- Xác minh chữ ký trên đúng byte/canonical representation theo đặc tả producer.
- Kiểm tra timestamp nằm trong cửa sổ chấp nhận để hạn chế replay cũ.
- Dùng nonce, event ID hoặc idempotency key duy nhất và lưu bền vững.
- Ràng buộc key với producer/tenant/endpoint để không va chạm giữa các nguồn.
- Từ chối timestamp quá cũ hoặc quá xa trong tương lai theo chính sách đồng hồ.
- Bảo đảm thời gian hệ thống được đồng bộ và có dung sai được định nghĩa.

Timestamp window một mình không đủ: cùng một message có thể bị gửi lại nhiều lần trong cửa sổ hợp lệ. Nonce chỉ hữu ích nếu consumer lưu và kiểm tra tính duy nhất một cách atomic. Idempotency record bền vững vẫn cần thiết cho các thao tác có tác động nghiệp vụ.

Không dùng message timestamp do producer kiểm soát làm thời điểm xử lý hoặc bằng chứng duy nhất về tính mới. Dùng broker metadata và thời gian server để quan sát, nhưng định danh thao tác phải đến từ hợp đồng event đã xác thực.

## 10. Xử lý đồng thời và race condition

Hai instance có thể nhận cùng message đồng thời do rebalance, lease timeout hoặc retry. Mẫu `SELECT` trước rồi `INSERT` sau có race condition. Cần unique constraint và thao tác insert-if-absent/compare-and-set được database thực thi atomic.

Với các thao tác nghiệp vụ cần duy nhất theo business key, thêm constraint tương ứng. Ví dụ một invoice chỉ được capture một lần:

~~~sql
CREATE UNIQUE INDEX one_capture_per_invoice
ON payment_operations (invoice_id, operation_type)
WHERE operation_type = 'capture';
~~~

Transaction isolation và locking phải phù hợp với invariant. Unique constraint thường là hàng rào rõ ràng cho uniqueness; với chuyển trạng thái phức tạp, có thể cần row lock, optimistic version hoặc điều kiện update như `WHERE status = 'pending'`. Kiểm tra số hàng bị cập nhật và xử lý conflict rõ ràng.

Nếu dùng Redis `SET NX` hoặc distributed lock, hãy xem xét TTL, failover, network partition và việc lock hết hạn trong lúc tác vụ vẫn chạy. Cache lock có thể hỗ trợ điều phối nhưng không nên thay thế constraint bền vững trong database cho một invariant tài chính hoặc dữ liệu quan trọng.

## 11. Thứ tự message và idempotency

Idempotency không tự bảo đảm thứ tự. Một event cũ có thể đến sau event mới và ghi đè trạng thái mới nếu consumer chỉ áp dụng payload.

Các lựa chọn:

- Dùng partition key theo aggregate/business entity để broker giữ thứ tự trong phạm vi partition.
- Đưa sequence/version vào event và chỉ áp dụng transition nếu version mới hơn version hiện tại.
- Dùng optimistic concurrency, ví dụ `UPDATE ... WHERE version = expected_version`.
- Từ chối hoặc quarantine event đến sai thứ tự nếu không thể áp dụng an toàn.
- Thiết kế event dạng state transition có version, không chỉ là snapshot không có thứ tự.

Không giả định thứ tự toàn cục nếu broker chỉ bảo đảm thứ tự trong partition. Khi thay đổi partition count hoặc key strategy, cần đánh giá lại ordering semantics.

## 12. Retention của deduplication record

Nếu xóa inbox record quá sớm, một message cũ được replay sau thời hạn đó có thể được xử lý lại. Thời gian lưu cần dựa trên:

- Retention của broker và thời gian message có thể tồn tại trong queue.
- Thời hạn DLQ và chính sách redrive.
- Cửa sổ retry của producer/consumer.
- Khả năng operator replay event từ archive hoặc backup.
- Thời hạn idempotency mà provider bên ngoài cam kết.
- Quy định lưu trữ, quyền riêng tư và chi phí dữ liệu.

Nếu hệ thống cho phép replay lịch sử nhiều tháng, inbox key phải được lưu đủ lâu hoặc business table phải có unique constraint bền vững để ngăn thao tác lặp. Với dữ liệu lớn, có thể partition inbox theo thời gian nhưng phải giữ uniqueness trong phạm vi replay được hỗ trợ.

Không đặt TTL ngắn chỉ để tiết kiệm storage mà không xem xét đường replay. Nếu cần xóa payload, có thể giữ key, fingerprint và metadata tối thiểu theo retention policy để deduplicate mà giảm dữ liệu nhạy cảm.

## 13. Retry, poison message và DLQ

Không phải lỗi nào cũng nên retry giống nhau:

| Loại lỗi | Hành vi phù hợp |
|---|---|
| Lỗi mạng hoặc dịch vụ tạm thời | Retry có exponential backoff và jitter |
| Database unavailable | Không ack; retry theo chính sách và giới hạn thời gian |
| Message sai schema hoặc chữ ký | Từ chối/quarantine; không retry vô hạn |
| Cùng message ID nhưng payload khác | Cảnh báo integrity, quarantine hoặc DLQ |
| Business conflict có thể giải quyết sau | Retry có điều kiện hoặc đưa vào workflow xử lý |
| Lỗi code lặp lại/poison message | Giới hạn số lần thử, DLQ và cảnh báo |

Khi redrive từ DLQ, giữ nguyên message ID và idempotency key gốc nếu đó vẫn là cùng một thao tác. Nếu tạo một thao tác nghiệp vụ mới, phải tạo key mới theo quy tắc domain và ghi audit về việc redrive. Không sửa payload rồi giữ nguyên key cũ; nếu nội dung thay đổi, cần một event/version mới hoặc quy trình correction được định nghĩa.

DLQ không phải nơi bỏ quên message. Cần quy trình phân loại, quyền truy cập, redrive có phê duyệt khi cần, retention, audit và cảnh báo. Khi replay, consumer vẫn phải chạy validation, authorization và deduplication như đường xử lý bình thường.

## 14. Bảo mật message và dữ liệu deduplication

Idempotency chỉ trả lời liệu thao tác đã được ghi nhận hay chưa; nó không xác minh message có được phép thực hiện hay không. Consumer vẫn cần:

- Xác thực producer hoặc chữ ký theo mô hình tin cậy.
- Validate schema, version, field, kiểu và giới hạn kích thước.
- Kiểm tra tenant, owner và quyền trên đối tượng bị tác động.
- Kiểm tra event type có hợp lệ cho trạng thái hiện tại hay không.
- Chống mass assignment: chỉ map field được phép vào model.
- Không dùng message payload để chọn SQL identifier, shell command hoặc filesystem path tùy ý.
- Redact dữ liệu nhạy cảm trong log, inbox metadata và DLQ.

Bảng inbox thường chỉ cần consumer, message ID, payload fingerprint, trạng thái và timestamp. Tránh lưu toàn bộ payload nhạy cảm nếu không có nhu cầu. Nếu cần lưu payload để điều tra, áp dụng encryption, quyền truy cập tối thiểu, retention và audit.

Cùng một idempotency key với payload khác có thể là lỗi producer, replay bị biến đổi hoặc hành vi độc hại. So sánh fingerprint theo canonical schema và phát cảnh báo; không log toàn bộ payload để giải thích conflict.

## 15. Quan sát và vận hành

Theo dõi các chỉ số:

- Số message được xử lý mới và số duplicate bị bỏ qua.
- Số conflict: cùng key nhưng payload fingerprint khác.
- Số lần redelivery, retry, timeout và ack failure.
- Độ trễ xử lý, tuổi message và consumer lag.
- Số message vào DLQ, số lần redrive và kết quả.
- Số outbox command đang chờ, retry hoặc bị kẹt.
- Tuổi của inbox record và thời gian retention còn lại.

Log nên ghi message ID, consumer name, operation key đã được che/mã hóa nếu cần, kết quả dedupe và correlation ID. Không log secret, token, toàn bộ message hoặc dữ liệu cá nhân không cần thiết. Dùng metric để phát hiện spike duplicate/replay mà không biến log thành kho dữ liệu nhạy cảm.

## 16. Kiểm thử replay và idempotency

Bộ kiểm thử nên bao phủ failure point và concurrency, không chỉ gọi consumer hai lần tuần tự:

- Gửi cùng message hai lần tuần tự; side effect nghiệp vụ chỉ xảy ra một lần.
- Hai consumer instance xử lý cùng message đồng thời; unique constraint chỉ cho một transaction thắng.
- Crash sau DB commit nhưng trước ack; redelivery không lặp thay đổi.
- Crash trước commit; retry có thể xử lý lại vì inbox và thay đổi nghiệp vụ cùng rollback.
- Ack thất bại sau commit; duplicate được nhận diện và ack lại.
- Cùng message ID nhưng payload khác; phát hiện conflict và quarantine.
- Hai message ID khác nhau nhưng cùng business operation; business constraint ngăn thao tác lặp.
- Retry publish giữ nguyên message ID và idempotency key.
- Replay message cũ sau khi DLQ redrive hoặc sau thời gian dài; kiểm tra retention.
- Gọi provider ngoài rồi timeout; retry dùng cùng provider idempotency key.
- Out-of-order event; version/sequence ngăn trạng thái cũ ghi đè trạng thái mới.
- Chữ ký hợp lệ nhưng nonce/event ID đã dùng; replay bị từ chối.
- Payload sai schema, sai tenant hoặc chữ ký không hợp lệ; không tạo side effect.

Fault injection có thể dừng process ở các điểm trước insert, sau insert, sau business update, sau commit và trước/sau ack. Kiểm tra database state, outbox, broker offset và provider result để chứng minh invariant, thay vì chỉ kiểm tra response của handler.

## 17. Checklist triển khai

- [ ] Giả định broker có thể giao lại message; không dựa vào exactly-once end-to-end.
- [ ] Định nghĩa invariant idempotency cho từng thao tác nghiệp vụ.
- [ ] Dùng message ID ổn định qua retry và idempotency/business key phù hợp.
- [ ] Namespace key theo consumer, tenant hoặc operation khi cần.
- [ ] Lưu inbox/dedup record bền vững với unique constraint.
- [ ] Ghi inbox và thay đổi database trong cùng transaction.
- [ ] Chỉ ack sau commit; duplicate hợp lệ được ack mà không lặp side effect.
- [ ] Phát hiện cùng key nhưng payload fingerprint khác và xử lý như integrity conflict.
- [ ] Dùng outbox và provider idempotency key cho side effect bên ngoài.
- [ ] Xác minh chữ ký, timestamp, nonce và event ID với webhook/message có replay risk.
- [ ] Xử lý concurrency bằng unique constraint/atomic update; không dùng check-then-act.
- [ ] Kiểm soát ordering bằng partition key, sequence hoặc version.
- [ ] Đặt retention đủ dài cho broker retry, DLQ và replay policy.
- [ ] Giới hạn retry, dùng backoff/jitter, DLQ và redrive có audit.
- [ ] Validate schema, producer, tenant và quyền trước side effect.
- [ ] Theo dõi duplicate, conflict, redelivery, lag, DLQ và outbox backlog.
- [ ] Kiểm thử crash point, concurrent delivery, ack loss, provider timeout và replay lịch sử.

Consumer an toàn phải coi redelivery và replay là tình huống bình thường của hệ thống phân tán. Hãy định nghĩa idempotency theo invariant nghiệp vụ, dùng key ổn định và dedup record có unique constraint, rồi commit dấu inbox cùng thay đổi database trước khi ack. Với side effect bên ngoài, dùng outbox và idempotency key của provider; với message có chữ ký, kết hợp xác minh nguồn, timestamp và nonce. Những kiểm soát này giúp retry và replay không tạo thêm tác động nghiệp vụ ngoài dự kiến.
