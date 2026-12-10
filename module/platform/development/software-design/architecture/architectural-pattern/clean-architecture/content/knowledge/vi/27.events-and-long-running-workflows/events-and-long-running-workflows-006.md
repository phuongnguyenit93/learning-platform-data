# Xử lý message trùng lặp, sai thứ tự và bảo đảm idempotency

## 1. Vì sao consumer phải giả định message có thể đến nhiều lần?

Một hệ thống học tập phát sự kiện EnrollmentConfirmed sang billing, analytics và notification. Broker có thể giao lại message khi consumer đã xử lý nhưng ACK bị mất; relay outbox cũng có thể gửi lại sau khi crash. Ngoài ra, nhiều worker, retry hoặc partition rebalancing có thể khiến message đến sai thứ tự.

Ví dụ consumer nhận cùng message hai lần:

~~~text
EnrollmentConfirmed(evt-101)
EnrollmentConfirmed(evt-101)  // redelivery
~~~

Nếu mỗi lần đều tạo invoice hoặc cộng số lượng đăng ký, dữ liệu sẽ bị nhân đôi.

Một trường hợp khác:

~~~text
EnrollmentUpdated(sequence=12)
EnrollmentUpdated(sequence=11)
~~~

Nếu event 12 ghi đè trạng thái mới rồi event 11 được áp dụng sau, projection có thể quay về trạng thái cũ.

Trong hệ thống phân tán, cần thiết kế theo giả định **at-least-once delivery và có thể out-of-order**. Mục tiêu là hiệu ứng nghiệp vụ chỉ được áp dụng đúng một lần trong phạm vi consumer, đồng thời phát hiện và xử lý thứ tự không hợp lệ.

Sau bài, người học có thể:

- Phân biệt duplicate delivery, duplicate business command và message out-of-order.
- Dùng event ID và inbox/deduplication để xử lý message lặp.
- Dùng stream sequence/cursor để phát hiện message cũ, message thiếu và message sai thứ tự.
- Bảo vệ side effect bằng transaction và idempotency key.
- Thiết kế retry, defer, replay và dead-letter có kiểm soát.
- Kiểm thử concurrency, crash sau commit và duplicate delivery.

## 2. Ba khái niệm không nên đánh đồng

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Duplicate delivery | Cùng một message có được giao nhiều lần? | event ID evt-101 xuất hiện hai lần |
| Duplicate command | Client gửi lại cùng yêu cầu nghiệp vụ? | POST tạo Enrollment được retry |
| Out-of-order delivery | Các message của cùng luồng có đến sai thứ tự? | sequence 12 đến trước 11 |

**Event ID** nhận diện một sự kiện cụ thể. **Idempotency key** nhận diện một thao tác logic mà caller muốn thực hiện một lần. Hai giá trị có thể liên hệ nhưng không nhất thiết giống nhau.

Ví dụ một command RegisterEnrollment có idempotency key do client tạo. Sau khi xử lý, hệ thống phát event EnrollmentConfirmed với event ID riêng. Retry command phải trả lại cùng kết quả logic; redelivery event phải không áp dụng side effect lần nữa.

## 3. Thiết kế message envelope có identity và sequence

Một integration event nên mang metadata đủ để consumer nhận diện, kiểm tra version và thứ tự:

~~~json
{
  "eventId": "evt-101",
  "eventType": "EnrollmentConfirmed",
  "schemaVersion": 1,
  "aggregateId": "enr-42",
  "streamSequence": 12,
  "occurredAt": "2026-12-10T09:00:00Z",
  "payload": {
    "studentId": "stu-7",
    "courseId": "course-42"
  }
}
~~~

Các trường quan trọng:

- eventId: ID ổn định của message qua mọi lần retry/redelivery.
- aggregateId: khóa phân vùng thứ tự, ví dụ Enrollment ID.
- streamSequence: số thứ tự tăng dần trong stream mà consumer cần xử lý.
- schemaVersion: phiên bản contract của payload.
- occurredAt: thời điểm nghiệp vụ xảy ra; không dùng timestamp làm cơ chế ordering duy nhất.

**Không mặc định aggregate version là stream sequence liên tục.** Aggregate có thể tăng version cho thay đổi không phát integration event. Nếu consumer đòi hỏi sequence liền kề, producer phải cấp sequence riêng cho stream event đó hoặc công bố rõ những version bị bỏ qua.

## 4. Inbox: ghi nhận message đã xử lý trong cùng transaction

Cách phổ biến để deduplicate là lưu event ID cùng tên consumer:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    stream_sequence BIGINT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id),
    UNIQUE (consumer_name, aggregate_id, stream_sequence)
);
~~~

Hai unique constraints bảo vệ hai điều:
- Một consumer không xử lý cùng event ID hai lần.
- Một sequence trong cùng aggregate stream không bị gán cho hai event khác nhau.

Consumer phải ghi inbox và cập nhật local state **trong cùng transaction**:

~~~java
public ProcessResult handle(EnrollmentConfirmed event) {
    return transactions.inTransaction(() -> {
        InboxClaim claim = inbox.claim(
            "billing-projection",
            event.eventId(),
            event.aggregateId(),
            event.streamSequence(),
            hash(event)
        );

        if (claim == InboxClaim.DUPLICATE) {
            return ProcessResult.DUPLICATE;
        }
        if (claim == InboxClaim.ID_REUSED_WITH_DIFFERENT_PAYLOAD) {
            throw new InvalidMessageException("EVENT_ID_PAYLOAD_MISMATCH");
        }

        billingProjection.recordEnrollment(event);
        return ProcessResult.APPLIED;
    });
}
~~~

Đây là phác thảo application consumer. Port Inbox và projection repository thuộc application; adapter database thực hiện insert/unique constraint. Nếu projection update thất bại, transaction rollback cả inbox insert, nên broker có thể giao lại.

### Xử lý race khi hai worker nhận cùng event

Không dùng mẫu “SELECT trước rồi INSERT” vì hai worker có thể cùng thấy chưa tồn tại. Hãy dùng một insert nguyên tử:

~~~sql
INSERT INTO processed_messages (
    consumer_name, event_id, aggregate_id,
    stream_sequence, payload_hash, processed_at
)
VALUES (
    :consumer, :event_id, :aggregate_id,
    :sequence, :payload_hash, now()
)
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

Nếu không có row trả về, adapter phải đọc record xung đột để phân biệt:
- Cùng event ID và cùng payload hash: duplicate hợp lệ.
- Cùng event ID nhưng payload khác: producer vi phạm contract hoặc dữ liệu bị sửa.
- Cùng aggregate/sequence nhưng event ID khác: sequence collision, cần quarantine/alert.

Với PostgreSQL, ON CONFLICT DO NOTHING không làm transaction rơi vào trạng thái aborted như một unique violation thông thường. Khi cần query record hiện có, có thể đọc tiếp trong transaction.

## 5. ACK broker sau khi local transaction commit

Thứ tự đúng cho consumer xử lý local database:

~~~text
receive message
  -> BEGIN local transaction
  -> claim event ID in inbox
  -> apply local business/projection change
  -> COMMIT
  -> ACK broker
~~~

Nếu ACK trước commit rồi process crash, broker nghĩ message đã xử lý trong khi database rollback: message bị mất khỏi consumer.

Nếu commit thành công nhưng process crash trước ACK, broker giao lại message. Inbox nhận diện duplicate và consumer ACK mà không lặp side effect.

Đây là **at-least-once delivery với idempotent processing**, không phải exactly-once delivery của toàn hệ thống.

Nếu consumer cần gọi email/payment provider, local inbox transaction không thể atomically bao phủ external service. Hãy ghi một outbox command trong cùng transaction với inbox và local state; relay gửi command với idempotency key ổn định. Không gọi external side effect giữa inbox insert và local commit rồi giả định transaction database có thể rollback tác động đó.

## 6. Idempotency key cho command và external side effect

Event ID chống xử lý lặp một event. Idempotency key chống thực hiện lặp một **logical operation** ở API/provider.

Ví dụ API tạo đăng ký:

~~~http
POST /courses/course-42/enrollments
Idempotency-Key: register-stu-7-course-42-term-2026
Content-Type: application/json

{ "studentId": "stu-7" }
~~~

Server lưu key, request fingerprint và kết quả:

~~~sql
CREATE TABLE idempotency_records (
    scope TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('IN_PROGRESS', 'COMPLETED', 'FAILED')),
    response_status INTEGER,
    response_body JSONB,
    operation_id UUID,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (scope, idempotency_key)
);
~~~

Quy tắc:
- Cùng scope, key và payload: trả lại kết quả operation trước.
- Cùng key nhưng payload khác: từ chối, không thực thi operation mới.
- Hai request đồng thời cùng key: chỉ một request được quyền thực hiện; request còn lại chờ hoặc nhận trạng thái IN_PROGRESS.
- Lưu key lâu hơn cửa sổ retry/replay đã công bố.
- Không tạo key mới mỗi lần client retry.

Với payment provider, dùng một key ổn định cho một lần authorize/capture logic. Nếu timeout khiến outcome chưa rõ, tra cứu operation hoặc retry cùng key theo contract provider; không gửi command mới với key khác.

## 7. Phát hiện message cũ và sai thứ tự bằng cursor

Inbox giải quyết duplicate event ID, nhưng chưa đủ để bảo đảm thứ tự. Consumer cần lưu sequence cuối đã áp dụng cho mỗi aggregate:

Producer nên dùng aggregate ID làm broker partition key khi cần giữ thứ tự truyền tải trong một partition. Đây là lớp tối ưu delivery; cursor ở consumer vẫn là lớp bảo vệ cuối vì retry, replay, nhiều partition hoặc thao tác vận hành vẫn có thể làm thứ tự quan sát khác dự kiến.

~~~sql
CREATE TABLE consumer_cursors (
    consumer_name TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    last_sequence BIGINT NOT NULL,
    PRIMARY KEY (consumer_name, aggregate_id)
);
~~~

Giả sử cursor đang ở sequence 10:

| Message đến | Xử lý |
| --- | --- |
| sequence 10 | Cũ/đã áp dụng; bỏ qua an toàn |
| sequence 11 | Kế tiếp; xử lý và nâng cursor lên 11 |
| sequence 12 | Nếu cursor đã 11 thì xử lý |
| sequence 13 khi cursor là 11 | Có gap: sequence 12 chưa đến |
| sequence 9 | Stale; không áp dụng lại |

Trong transaction, khóa cursor row:

~~~sql
SELECT last_sequence
FROM consumer_cursors
WHERE consumer_name = :consumer
  AND aggregate_id = :aggregate_id
FOR UPDATE;
~~~

Một consumer xử lý delta event có thể kết hợp inbox và cursor trong cùng transaction:

~~~java
public ProcessResult handleOrdered(Envelope event) {
    return transactions.inTransaction(() -> {
        InboxClaim claim = inbox.claim(event);
        if (claim == InboxClaim.DUPLICATE) {
            return ProcessResult.DUPLICATE;
        }
        if (claim == InboxClaim.PAYLOAD_MISMATCH) {
            throw new InvalidMessageException("EVENT_ID_PAYLOAD_MISMATCH");
        }

        long last = cursors.lockAndRead(CONSUMER, event.aggregateId());
        if (event.streamSequence() <= last) {
            return ProcessResult.STALE;
        }
        if (event.streamSequence() != last + 1) {
            // Exception rollback cả inbox claim; message chưa được ACK.
            throw new SequenceGapException(last + 1, event.streamSequence());
        }

        projection.apply(event);
        cursors.advance(CONSUMER, event.aggregateId(), last,
                        event.streamSequence());
        return ProcessResult.APPLIED;
    });
}
~~~

`inbox.claim` dùng unique constraint cho event ID và stream sequence. `lockAndRead` khóa cursor row; `advance` cập nhật trong cùng transaction. Nếu có gap, exception làm rollback inbox claim nên message chưa bị đánh dấu processed. Cursor khởi tạo theo sequence bắt đầu của stream (thường là 0); nếu consumer mới tham gia giữa stream, phải bootstrap snapshot và cursor watermark trước khi nhận delta tiếp theo.

Sau đó:
- Nếu sequence nhỏ hơn hoặc bằng last_sequence: đánh dấu duplicate/stale và không áp dụng projection lần nữa.
- Nếu sequence bằng last_sequence + 1: áp dụng event, ghi inbox và cập nhật cursor trong cùng transaction.
- Nếu sequence lớn hơn last_sequence + 1: **không đánh dấu processed**; rollback/defer để chờ gap được lấp.

Cursor row phải được provision hoặc tạo an toàn khi consumer gặp aggregate lần đầu. Tất cả worker xử lý cùng consumer/aggregate phải khóa cùng row. Nếu event stream được lọc, sequence phải liên tục trong stream mà consumer thực sự nhận; không dùng aggregate version có thể bỏ số.

### Vì sao không chỉ sort theo occurredAt?

Timestamp có thể lệch giữa máy, có độ phân giải thấp, hoặc event được publish trễ. Broker partition ordering cũng chỉ bảo đảm thứ tự trong phạm vi partition và điều kiện producer cụ thể. Sequence do producer cấp cho aggregate stream là căn cứ rõ ràng hơn.

## 8. Xử lý gap: retry, durable inbox hoặc replay

Khi nhận sequence 13 nhưng đang chờ 12, có ba lựa chọn:

1. **Retry/defer message:** rollback transaction, không ACK hoặc gửi lại sau delay. Phù hợp khi gap ngắn và broker hỗ trợ retry không chặn toàn partition.
2. **Durable pending inbox:** lưu message đã nhận vào bảng pending, ACK broker sau khi lưu bền vững; worker sequencer chỉ áp dụng sequence kế tiếp. Khi event 12 đến, worker xử lý 12 rồi 13.
3. **Replay từ source of truth:** yêu cầu producer/event store phát lại sequence còn thiếu; phù hợp khi có event log lưu trữ.

Ví dụ pending table:

~~~sql
CREATE TABLE pending_messages (
    consumer_name TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    stream_sequence BIGINT NOT NULL,
    event_id UUID NOT NULL,
    payload JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id),
    UNIQUE (consumer_name, aggregate_id, stream_sequence)
);
~~~

Durable inbox tách hai thời điểm: **đã nhận bền vững** và **đã áp dụng nghiệp vụ**. Đừng đánh dấu processed khi mới nhận. Worker sequencer phải transactionally cập nhật projection, cursor và trạng thái pending thành processed.

Nếu gap kéo dài, alert và chuyển sang replay/manual investigation; không bỏ qua sequence âm thầm.

## 9. Event snapshot và event delta cần chiến lược ordering khác nhau

Không phải mọi event đều cần chờ sequence liền kề.

- **Delta event** mô tả thay đổi cần áp dụng đúng thứ tự, ví dụ BalanceDebited(amount=20). Bỏ qua sequence 11 có thể làm số dư sai; cần gap detection.
- **Snapshot event** chứa toàn bộ trạng thái liên quan, ví dụ CourseAvailabilityChanged(remainingSeats=8). Consumer có thể chấp nhận snapshot có version mới hơn và bỏ snapshot cũ, nếu contract bảo đảm snapshot đầy đủ và thay thế được trạng thái trước.

Ví dụ điều kiện cho snapshot:

~~~sql
UPDATE course_projection
SET remaining_seats = :remaining,
    last_sequence = :sequence
WHERE course_id = :course_id
  AND last_sequence < :sequence;
~~~

Câu update này chỉ phù hợp khi payload là snapshot đầy đủ cho projection đó. Không dùng để áp dụng delta event hoặc bỏ qua event mang side effect riêng.

## 10. Bảo vệ side effect tiếp theo bằng outbox và idempotency

Consumer billing có thể nhận EnrollmentConfirmed rồi phát lệnh tạo invoice. Nếu consumer commit inbox trước nhưng gọi billing API sau đó thất bại, cần lưu công việc gửi tiếp:

~~~text
consumer transaction:
  insert inbox(eventId)
  update billing projection
  insert outbox(CreateInvoice, idempotencyKey=eventId)
  COMMIT

outbox relay:
  send CreateInvoice with same key on every retry
  mark delivered after provider ACK
~~~

Như vậy local state, inbox và lệnh cần phát cùng commit. External provider phải hỗ trợ idempotency hoặc có API tra cứu operation; nếu không, vẫn tồn tại unknown outcome khi timeout.

Idempotency là chuỗi bảo vệ theo từng boundary, không phải một flag toàn cục. Mỗi consumer/operation cần key scope và retention phù hợp.

## 11. Kiểm thử duplicate, ordering và concurrency

### Duplicate delivery chỉ áp dụng local effect một lần

Gửi cùng event ID hai lần. Xác minh:
- Inbox có một record cho consumer/event ID.
- Projection chỉ thay đổi một lần.
- Lần giao thứ hai trả DUPLICATE và được ACK sau transaction.

### Hai worker xử lý cùng event đồng thời

Dùng hai connection/database transaction cùng nhận event ID. Xác minh unique constraint cho phép một transaction claim; transaction còn lại nhận duplicate sau khi transaction đầu commit. Nếu transaction đầu rollback, transaction sau có thể claim và xử lý.

### Out-of-order và gap

Thiết lập cursor sequence 10:
1. Gửi event 12; consumer không áp dụng và không đánh dấu processed.
2. Gửi event 11; consumer áp dụng, cursor thành 11.
3. Replay event 12; consumer áp dụng, cursor thành 12.
4. Gửi lại event 11; consumer nhận stale/duplicate và không đổi projection.

~~~java
@Test
void sequenceGapRollsBackInboxClaim() {
    fixture.seedCursor(CONSUMER, aggregateId, 10);

    assertThrows(SequenceGapException.class,
        () -> consumer.handleOrdered(event(aggregateId, 12)));

    assertFalse(fixture.inboxContains(CONSUMER, eventId(12)));
    assertEquals(10, fixture.lastSequence(CONSUMER, aggregateId));

    consumer.handleOrdered(event(aggregateId, 11));
    consumer.handleOrdered(event(aggregateId, 12));
    assertEquals(12, fixture.lastSequence(CONSUMER, aggregateId));
}
~~~

`fixture`, `consumer` và `event(...)` là test helpers; integration test cần chạy với transaction/database thật để chứng minh inbox insert rollback cùng cursor/projection.

### Crash sau commit trước ACK

Cho consumer commit inbox + projection, rồi giả lập crash trước ACK. Broker giao lại; consumer dedupe, không lặp effect và ACK.

### Payload/key mismatch

Gửi cùng event ID với payload hash khác; consumer phải quarantine/alert, không coi là duplicate hợp lệ. Gửi cùng idempotency key với request hash khác; API phải từ chối.

### External side effect

Giả lập provider đã xử lý nhưng response bị mất. Consumer retry cùng idempotency key hoặc query operation; xác minh provider chỉ tạo một logical invoice/payment.

Dùng database thật (ví dụ PostgreSQL/Testcontainers) cho unique constraint, row lock và concurrent transactions. Mock đơn thuần không chứng minh các đặc tính này.

## 12. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Giả định broker chỉ giao một lần | Duplicate side effect | Inbox + idempotent consumer |
| SELECT inbox rồi INSERT | Race giữa worker | Unique constraint + atomic insert |
| ACK trước local commit | Message mất khi rollback | ACK sau commit |
| Chỉ dedupe event ID, không kiểm sequence | Projection có thể lùi/sai thứ tự | Cursor/stream sequence |
| Dùng timestamp làm ordering key | Clock skew và publish delay | Sequence do producer cấp |
| Đánh dấu processed khi còn gap | Event thiếu bị bỏ qua vĩnh viễn | Rollback/defer hoặc pending inbox |
| Dùng aggregate version không liên tục | Báo gap giả | Sequence riêng cho integration stream |
| Retry external API bằng key mới | Side effect nhân đôi | Stable idempotency key |
| Consumer gọi provider trước local commit | DB rollback nhưng provider đã chạy | Local outbox rồi relay |
| Xóa inbox quá sớm | Replay cũ tạo side effect lại | Retention theo replay window |
| Snapshot xử lý như delta (hoặc ngược lại) | Bỏ event sai hoặc state sai | Quy định semantics payload |

Checklist review:
- Event ID có ổn định qua retry/redelivery?
- Payload hash có phát hiện cùng ID nhưng nội dung khác?
- Inbox và local effect có cùng transaction?
- Broker chỉ ACK sau commit?
- Event stream có sequence liên tục, có scope rõ?
- Cursor có khóa khi xử lý đồng thời cùng aggregate?
- Gap được defer/replay hay pending inbox?
- Snapshot và delta có semantics riêng?
- External side effect có outbox/idempotency key?
- Retention đủ dài cho replay và disaster recovery?
- Có metrics duplicate, stale, gap, retry và pending backlog?
- Tests có concurrency, crash-before-ACK, gap và payload mismatch?

## 13. Tổng kết

**Inbox/event ID** ngăn cùng một message được áp dụng lặp; **idempotency key** bảo vệ một logical command hoặc external side effect; **stream sequence/cursor** phát hiện message cũ, sai thứ tự hoặc bị thiếu. Ba cơ chế giải quyết ba vấn đề khác nhau.

Trong Clean Architecture, consumer adapter nhận message và xác thực envelope; application điều phối use case/ports; persistence adapter ghi inbox, cursor và local state trong transaction; outbox relay gửi side effect tiếp theo. Không giả định broker exactly-once, không dùng timestamp thay sequence, và không đánh dấu message đã xử lý khi gap chưa được giải quyết.

Một consumer đáng tin cậy phải chịu được duplicate, concurrency, crash và replay mà vẫn giữ đúng invariant nghiệp vụ. **Idempotency không đến từ một annotation; nó đến từ identity ổn định, transaction, constraint và cách xử lý failure được thiết kế rõ ràng.**
