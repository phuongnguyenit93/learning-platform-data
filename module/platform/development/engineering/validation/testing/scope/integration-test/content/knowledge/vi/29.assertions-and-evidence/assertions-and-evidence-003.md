# Xác minh không phát sinh message, bản ghi hoặc lời gọi ngoài dự kiến

## 1. Vì sao khẳng định “không có gì xảy ra” lại khó trong integration test?

Một học viên gửi yêu cầu ghi danh vào khóa học đã khóa đăng ký. API phải trả lỗi nghiệp vụ, không tạo enrollment, không phát sự kiện `EnrollmentCreated`, không gọi dịch vụ thanh toán và không gửi email. Nhìn qua, việc kiểm thử có vẻ chỉ cần assert mã HTTP và đếm số hàng trong database bằng 0.

Nhưng trong một hệ thống thật, có những ranh giới dễ khiến kết luận đó sai:

- API trả `409` hoặc `403` ngay, trong khi worker bất đồng bộ vẫn còn đang xử lý một message đã xếp hàng.
- Transaction của request rollback, nhưng lệnh gọi HTTP ra ngoài đã diễn ra **trước rollback**.
- Producer đã gửi Kafka message, consumer xử lý rất nhanh, nên kiểm tra queue rỗng không phát hiện message từng tồn tại.
- Test query một bảng bằng transaction/snapshot cũ nên không thấy row đã commit từ luồng khác.
- Test assert “không có message” ngay sau request, trước khi outbox publisher kịp chạy.
- Hai tests chia sẻ topic, queue hoặc WireMock; request journal bị reset hoặc consumer của test khác lấy message.
- Mock được verify `never()` nhưng service thật gọi qua một HTTP client/bean khác không được mock.
- Retry từ request cũ chạy sau khi test kết thúc và tạo side effect mà test chưa quan sát.

Những sai lệch này dẫn đến **false positive**: test xanh dù hệ thống đã tạo tác dụng phụ không được phép. Ngược lại, dữ liệu từ một test khác có thể làm phép đếm khác 0 và tạo **false negative**.

Bài học thuộc chương **Assertion và bằng chứng**, trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module tập trung thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Chúng ta sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xây dựng phép kiểm tra đáng tin trong CI.

Trọng tâm là một kỹ năng: **chứng minh không phát sinh side effect sai phạm vi bằng bằng chứng đủ mạnh**, thay vì chỉ lấy một ảnh chụp trạng thái tại thời điểm còn quá sớm.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Định nghĩa một negative assertion có đủ **đối tượng, hành vi bị cấm, cửa sổ quan sát và ranh giới hoàn tất**.
2. Phân biệt “không có bản ghi cuối cùng” với “chưa từng thực hiện bất kỳ thao tác ghi nào”.
3. Kiểm tra không sinh row/outbox event bằng transaction độc lập, query có scope và cơ chế xác nhận worker đã hoàn tất.
4. Kiểm tra không có Kafka/RabbitMQ message ngoài dự kiến mà không nhầm queue rỗng với “chưa từng publish”.
5. Kiểm tra không gọi HTTP dependency qua WireMock request journal, đồng thời phát hiện stub hoặc routing bị sai.
6. Biết khi nào dùng Mockito `verifyNoInteractions` và khi nào cần test qua dependency thật.
7. Thiết kế positive control, failure injection, idempotency và concurrency để tránh false positive trong CI.
8. Viết báo cáo bằng chứng có thể truy nguyên: `runId`, `requestId`, `eventId`, HTTP attempts, DB state và trace/log.

## 2. Negative assertion là một mệnh đề có phạm vi, không phải chân lý vô hạn

Phát biểu “không có message” chưa đủ để trở thành yêu cầu test. Một mệnh đề kiểm chứng được phải nêu rõ:

- **Đối tượng:** request, transaction, job, tenant, business key hoặc run ID nào?
- **Hành vi bị cấm:** insert row, publish event, gửi HTTP POST, ghi tệp hay thay cache?
- **Đích quan sát:** bảng nào, topic/partition nào, exchange/queue nào, dependency endpoint nào?
- **Thời điểm bắt đầu:** ngay trước trigger, sau baseline, sau khi listener được gắn hay sau commit?
- **Thời điểm kết thúc:** API response, terminal job status, outbox đã drain, consumer barrier hoặc hết deadline quan sát?
- **Tính bền vững cần chứng minh:** không có side effect đã commit, hay không có bất kỳ attempt nào kể cả attempt rollback?
- **Chứng cứ:** query độc lập, log append-only, broker probe, request journal, metric hoặc trace?

Ví dụ contract có thể kiểm tra:

> Khi một yêu cầu ghi danh mang `operationId=op-42` bị từ chối vì khóa học đóng, sau khi tất cả xử lý thuộc operation này đạt trạng thái kết thúc, không tồn tại enrollment đã commit, không tồn tại outbox event `EnrollmentCreated`, không có event `EnrollmentCreated` mang `operationId=op-42` trên topic nghiệp vụ, và không có HTTP POST đến dịch vụ thanh toán cho operation đó.

Mệnh đề này khác với “trong 100 ms tiếp theo, queue rỗng”. Nó nêu rõ dữ liệu và phạm vi nhân quả. Không thể chứng minh rằng **không bao giờ trong tương lai** có side effect chỉ bằng một phép quan sát hữu hạn. Điều có thể chứng minh là hệ thống đã đi qua một ranh giới hoàn tất đáng tin và không có side effect bị cấm **trong phạm vi đã khai báo**.

### Cửa sổ quan sát và ranh giới hoàn tất

```mermaid
flowchart LR
    A["Fixture/observer ready"] --> B["Trigger request"]
    B --> C["API response"]
    C --> D["Async retry / outbox / worker"]
    D --> E["Terminal state / watermark"]
    E --> F["Negative assertions"]
    F --> G["Recovery/cleanup"]
```

Nếu sự kiện có thể được phát ở bước D, việc kiểm tra ở bước C là **quá sớm**. Nếu job có lịch retry sau nhiều phút, một cửa sổ chờ 500 ms không bảo đảm side effect sẽ không xảy ra muộn hơn. Ranh giới kết thúc phải phản ánh **hợp đồng xử lý và retry**, không chỉ ý muốn kết thúc test nhanh.

## 3. Ba dạng bằng chứng “không có”

| Mệnh đề cần chứng minh | Quan sát đúng | Điều chưa được chứng minh |
| --- | --- | --- |
| **Không có trạng thái durable sai** | Query database cuối cùng theo business key, sau commit | Một INSERT đã rollback có thể từng xảy ra |
| **Không có lời gọi tới dependency** | Request journal/recording proxy hoặc audit outbound theo operation ID | Không chứng minh nếu client đi đường khác hoặc journal bị reset |
| **Không có message được publish** | Audit producer/outbox + consumer/probe có coverage đúng, sau barrier | Queue rỗng không chứng minh producer chưa gửi |

Bổ sung một loại quan trọng: **không có business effect kép**. Với Kafka at-least-once, một message có thể được delivery hai lần nhưng consumer chỉ tạo một row. Khi contract là exactly-once **business outcome**, không được viết assertion “broker chỉ delivery một lần” nếu hệ thống không cam kết điều đó.

Cần phân biệt:

- *Attempt:* code đã thử ghi DB hoặc gửi HTTP.
- *Committed effect:* transaction thành công và có trạng thái durable.
- *Published event:* broker đã chấp nhận message hoặc producer đã commit transaction theo contract.
- *Delivered message:* consumer đã nhận bản gửi.
- *Applied effect:* consumer đã cập nhật DB/storage.
- *Observed effect:* phép thử thực sự nhìn thấy kết quả.

Một `rollback` có thể xóa committed effect nhưng **không hủy HTTP request đã gửi**. Một `ack` của producer không đồng nghĩa consumer đã applied effect.

## 4. Cấu trúc một assertion đáng tin: positive control + negative oracle + completion evidence

Một negative assertion mạnh gồm ba phần:

1. **Positive control:** chứng minh ranh giới quan sát đang hoạt động. Ví dụ WireMock nhận một request khỏe cùng gateway, DB query thấy fixture được commit, Kafka test observer nhận một marker.
2. **Negative oracle:** kiểm tra chính xác side effect bị cấm với `operationId` hoặc business key.
3. **Completion evidence:** chứng minh request/worker/retry thuộc operation đã kết thúc hoặc đã đi qua watermark mà các side effect trước đó chắc chắn được quan sát.

```mermaid
flowchart TD
    H["Hypothesis: rejected enrollment không gây side effect"] --> P["Positive control"]
    P --> V{"Observer hoạt động?"}
    V -->|Không| X["Fail setup: chưa thể kết luận"]
    V -->|Có| T["Trigger rejected request"]
    T --> C["Chờ completion/barrier phù hợp"]
    C --> N["Query DB + broker journal + HTTP journal"]
    N --> Q{"Side effect bị cấm = 0?"}
    Q -->|Có| O["PASS trong phạm vi đã định"]
    Q -->|Không| F["FAIL + evidence IDs"]
```

Nếu positive control thất bại, việc “không thấy message” có thể chỉ chứng tỏ consumer probe chưa subscribe đúng topic. Khi đó test phải fail hoặc coi setup không hợp lệ; tuyệt đối không báo xanh.

### Ma trận phạm vi

| Operation | DB enrollment | Outbox `EnrollmentCreated` | Kafka message | Payment POST |
| --- | --- | --- | --- | --- |
| Ghi danh hợp lệ | 1 | 1 | 1 logical event (nếu contract) | Theo quy trình thanh toán |
| Khóa học đóng | 0 | 0 | 0 | 0 |
| User không có quyền | 0 | 0 | 0 | 0 |
| Request duplicate cùng idempotency key | Tổng vẫn 1 | Tổng vẫn 1 | Không thêm event mới | Không gọi thêm nếu policy yêu cầu |
| Đầu vào không hợp lệ | 0 | 0 | 0 | 0 |

Không mặc định HTTP status xác định tất cả các ô. API có thể trả `202 Accepted` cho lệnh bị xử lý bất đồng bộ và sau đó job chuyển `REJECTED`; test phải dựa trên **business contract** thực tế.

## 5. Cô lập danh tính kiểm thử để phép đếm 0 có nghĩa

Nếu test dùng `studentId="demo"`, `courseId="java"` và chạy cùng nhiều CI shards, DB có thể đã có dữ liệu của test khác. Một query như `SELECT COUNT(*) FROM enrollments` không có ý nghĩa để chứng minh một operation không tạo row.

Cấp metadata riêng:

```java
import java.util.UUID;

String runId = "it-" + UUID.randomUUID();
String tenantId = "tenant-" + runId;
String studentId = "student-" + runId;
String courseId = "course-" + runId;
String operationId = "enroll-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
```

Ở mỗi ranh giới, metadata cần đi tới đúng đối tượng quan sát:

- DB: lưu `tenant_id`, `operation_id` hoặc business key có thể truy vấn.
- Outbox: giữ `aggregate_id`, `event_id` và correlation/business ID.
- Message: payload/header có operation ID hoặc event ID, không phụ thuộc thread-local request sau khi worker chuyển thread.
- HTTP tới downstream: correlation ID hoặc idempotency key nếu contract cho phép.
- Storage: prefix/object key gắn run/job ID.

**Không đưa ID test thành bằng chứng authorization.** Tenant phải được xác minh bằng policy riêng; correlation ID chỉ giúp cô lập và đối chiếu. Nếu dữ liệu nhạy cảm, báo cáo chỉ lưu identifier an toàn và không chứa access token.

### Ghi rõ ownership

Fixture A chỉ được test A tạo, sửa và cleanup. Nếu dùng PostgreSQLContainer hoặc KafkaContainer chung, không được `TRUNCATE` bảng, xóa topic, `resetAll()` của WireMock, `flushAll()` cache hoặc stop container khi test khác đang sử dụng.

## 6. Database: “không có row” phải được kiểm tra sau commit

Đối với DB, có hai câu hỏi khác nhau:

1. **Trạng thái cuối:** có row đã commit cho operation bị từ chối không?
2. **Lịch sử thao tác:** một row có từng được INSERT rồi rollback/xóa sau đó không?

Câu hỏi thứ nhất trả lời bằng query từ transaction/connection độc lập. Câu hỏi thứ hai cần audit log, change data capture, trigger/audit table hoặc instrumentation được thiết kế riêng; đếm row cuối cùng không trả lời được.

Ví dụ SQL cho trạng thái durable:

```sql
SELECT COUNT(*)
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id;

SELECT COUNT(*)
FROM outbox_events
WHERE tenant_id = :tenant_id
  AND operation_id = :operation_id
  AND event_type = 'EnrollmentCreated';
```

Nếu outbox event không lưu `operation_id`, cần map từ business aggregate/event payload theo schema thực tế. Đừng invent filter không tồn tại; hãy định nghĩa schema/test data sao cho oracle đủ chính xác.

### Kết nối độc lập quan trọng hơn annotation

Một `@Transactional` trên test method chỉ bao phủ transaction do Spring TestContext mở trên **thread chạy test**. HTTP controller hoặc `@Async` worker thường chạy thread khác và mở transaction riêng. Chúng có thể không thấy fixture chưa commit, và transaction rollback của test không thu hồi những side effect đã commit ở thread khác.

Vì thế test HTTP/worker nên:

1. Tạo fixture được commit trước khi gửi request.
2. Trigger API thật hoặc worker thật.
3. Chờ ranh giới xử lý thích hợp.
4. Query từ transaction mới hoặc JDBC connection nhìn thấy dữ liệu đã commit.
5. Cleanup theo các ID của chính test, sau khi background tasks kết thúc.

### Ví dụ một negative DB oracle bằng JDBC

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

static long countForbiddenEnrollments(
        NamedParameterJdbcTemplate jdbc,
        String tenantId, String studentId, String courseId) {

    String sql = """
        SELECT COUNT(*)
        FROM enrollments
        WHERE tenant_id = :tenantId
          AND student_id = :studentId
          AND course_id = :courseId
        """;

    Long count = jdbc.queryForObject(sql,
            Map.of("tenantId", tenantId,
                   "studentId", studentId,
                   "courseId", courseId), Long.class);
    return count == null ? 0L : count;
}
```

Hàm này chỉ trả về snapshot của DB. **Không** gọi nó một lần ngay sau khi gửi một async job rồi kết luận job sẽ không bao giờ ghi row. Phải có completion evidence ở trước assertion.

## 7. Cần phân biệt rollback đúng với “không hề thử ghi”

Ví dụ transaction:

```mermaid
sequenceDiagram
    participant API as Enrollment service
    participant DB as PostgreSQL
    participant PAY as Payment HTTP
    participant OUT as Outbox

    API->>DB: INSERT enrollment (chưa commit)
    API->>PAY: POST /charge
    PAY-->>API: 200 OK
    API->>DB: ROLLBACK do lỗi khác
    Note over DB: Không còn row đã commit
    Note over PAY: Payment call vẫn đã xảy ra
    API-->>OUT: Không có outbox row
```

Nếu yêu cầu là “không thu tiền khi enrollment bị rollback”, query DB bằng 0 **không đủ**. Cần verify **không có payment POST** hoặc có compensation đúng theo contract. Nếu business flow cần gọi dependency trước commit, có thể phải thiết kế saga/compensation hoặc trạng thái trung gian; test phải thể hiện hợp đồng đó.

Nếu muốn xác minh **không INSERT nào được thử**, cần dùng SQL recording/proxy hoặc test instrumentation tại repository/connection. SQL logs có thể hữu ích để chẩn đoán nhưng không nên coi là oracle duy nhất khi logging không đầy đủ hoặc bị sampling.

## 8. Kết hợp trạng thái terminal và negative assertion

Trường hợp service tạo một job rồi worker xử lý async, chỉ sau khi job đạt `REJECTED` hoặc `FAILED` theo business policy mới có thể kiểm tra không có side effect tương ứng.

Ví dụ Awaitility:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        JobRecord job = jobRepository.findById(jobId).orElseThrow();
        assertEquals("REJECTED", job.getStatus());
    });

// Giả định contract: REJECTED chỉ được commit sau khi
// mọi side effect và retry liên quan đã dừng hoặc đã được bù trừ.
assertEquals(0L, countForbiddenEnrollments(
        jdbc, tenantId, studentId, courseId));

assertEquals(0L,
        outboxRepository.countCreatedEventsFor(operationId));
```

`JobRecord`/repository là kiểu của ứng dụng minh họa. Điều kiện quan trọng nằm ở chú thích: **status terminal phải là mốc hoàn tất đáng tin**. Nếu code gán `REJECTED` trước rồi vẫn dispatch email trên thread khác, assertion sau status vẫn có thể quá sớm. Khi ấy cần thêm outbox/worker barrier, task accounting hoặc trạng thái khác phản ánh hoàn tất.

### Một anti-pattern nguy hiểm với Awaitility

```java
// SAI: predicate đúng ngay lúc đầu nên test hoàn tất tức thì.
await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() -> assertEquals(0L, repository.countByOperationId(opId)));
```

Câu này không “đợi 5 giây để chứng minh không có row”. Nếu lúc đầu count bằng 0, Awaitility hoàn tất ngay. Sau đó worker có thể tạo row.

Nếu hợp đồng chỉ cần xác nhận **không có row trong một cửa sổ quan sát liên tục**, có thể dùng:

```java
// CHỈ là quan sát liên tục hữu hạn; không chứng minh không bao giờ xuất hiện.
await()
    .during(Duration.ofMillis(700))
    .atMost(Duration.ofSeconds(3))
    .pollInterval(Duration.ofMillis(50))
    .untilAsserted(() ->
            assertEquals(0L, repository.countByOperationId(opId)));
```

Vẫn có giới hạn: polling có thể bỏ lỡ một row được tạo rồi xóa giữa hai lần poll. Với bất biến “không từng phát sinh”, cần event/audit instrumentation hoặc sự kết hợp của barrier + trạng thái durable.

## 9. Outbox: không phát message phải bắt đầu từ bản ghi sự kiện

Trong kiến trúc transactional outbox, flow thường là:

```text
HTTP request
  -> kiểm tra điều kiện và quyền
  -> transaction DB
       -> INSERT enrollment
       -> INSERT outbox event
     COMMIT
  -> publisher poll outbox
  -> publish Kafka/RabbitMQ
  -> consumer xử lý
```

Nếu một request bị từ chối trước transaction thành công, negative assertion có giá trị cao là **không có outbox event `EnrollmentCreated` tương ứng**. Nhưng cần cẩn thận nếu publisher có cơ chế khác hoặc event được gửi trực tiếp ngoài outbox.

Đối với test sử dụng outbox thật:

- Đảm bảo request/transaction đã hoàn tất; nếu có worker, cần ranh giới retry/terminal.
- Query outbox theo `operationId` hoặc `aggregateId` có định danh riêng.
- Nếu publisher xóa outbox sau khi publish, bảng outbox rỗng **không chứng minh event chưa từng publish**. Khi đó cần audit/outbox history hoặc broker observation.
- Nếu outbox event đổi từ `PENDING` sang `PUBLISHED`, query **mọi trạng thái** nếu contract muốn kiểm tra không từng tạo event.
- Không dùng `DELETE FROM outbox_events` trong cleanup của một test trên DB chung.

### Truy vấn sai và đúng

```sql
-- Yếu: publisher có thể đã xóa sự kiện đã gửi.
SELECT COUNT(*) FROM outbox_events WHERE status = 'PENDING';

-- Tốt hơn cho yêu cầu "không có event của operation này",
-- nhưng chỉ khi outbox giữ lịch sử đủ lâu theo contract.
SELECT COUNT(*) FROM outbox_events
WHERE operation_id = :operation_id
  AND event_type = 'EnrollmentCreated';
```

Nếu schema chỉ giữ pending rows, nên bổ sung observation tại producer/broker, không tự tuyên bố câu query thứ hai luôn đủ.

## 10. Kafka: vì sao topic/consumer rỗng không chứng minh “không publish”?

Kafka giữ records trong partition log; consumer đọc theo offset và group. Một consumer không nhận message có thể vì:

- Nó không được gán partition chứa event.
- Nó bắt đầu ở cuối log và bỏ qua record đã publish trước khi subscribe.
- Nó dùng cùng group với consumer khác, nên record bị chia partition.
- Nó lọc event type hoặc header sai.
- Nó chưa sẵn sàng khi test bắt đầu.
- Producer đã fail/chưa flush, nhưng request khác sẽ publish muộn.
- Test dùng topic sai hoặc container endpoint không khớp.
- Record được publish nhưng consumer test đọc trong cửa sổ quá ngắn.

Vì vậy, **không có record trong collector** chỉ có nghĩa nếu collector có coverage đúng và đã đọc qua cửa sổ cần xét.

### Các bước quan sát Kafka có kiểm soát

1. Tạo topic/namespace thuộc test, hoặc có event ID và partition strategy rõ.
2. Chuẩn bị observer độc lập với consumer nghiệp vụ, gắn đủ partitions cần theo dõi.
3. Xác nhận observer đã được assignment/seek ở offset bắt đầu phù hợp **trước trigger**.
4. Kiểm tra positive control: một event marker/test event hợp lệ được observer nhìn thấy.
5. Trigger operation bị từ chối.
6. Đợi API, outbox, producer/retry đạt mốc kết thúc theo contract.
7. Dùng marker/watermark hoặc offset boundary hợp lệ để xác nhận observer đã đi qua các records trước mốc.
8. Lọc event theo `operationId`/`eventType`, assert không có loại bị cấm.
9. Dọn observer, group/topic và fixture thuộc test.

### Marker không phải “phép màu”

Nếu producer của test gửi một marker vào **cùng partition sau operation**, với producer ordering và cấu hình phù hợp, observer đọc marker có thể xác nhận đã đọc các records được append **trước marker** trên partition đó. Nhưng marker **không** chứng minh:

- Các record ở partition khác đã được đọc.
- Một producer khác sẽ không publish event muộn hơn marker.
- Retry đã lên lịch sau marker sẽ không phát event.
- Consumer nghiệp vụ đã commit tất cả side effects.

Với nhiều partitions/producers hoặc retry bất đồng bộ, cần watermark phù hợp từng partition và ranh giới hoàn tất upstream, hoặc chọn bài test có topic riêng và audit producer đáng tin.

### Hai tính chất cần tách

- **Không publish `EnrollmentCreated` cho request lỗi:** cần audit producer/outbox/broker.
- **Consumer không áp dụng effect ngoài dự kiến:** cần query database đích sau consumer completion.

Một hệ thống có thể publish message sai nhưng consumer bỏ qua; DB đích không có row **không** chứng minh producer đúng.

## 11. Testcontainers Kafka: kiểm tra broker thật nhưng giữ scope đúng

Một bài integration test có thể dùng Kafka Testcontainers để xác minh serializer, headers, producer, listener và transaction boundary. Bố cục:

```text
JUnit + SpringBootTest
  + PostgreSQLContainer:
      enrollment row, outbox, projection
  + Kafka container:
      topic có namespace riêng
  + Spring producer thật:
      publish từ outbox
  + Observer:
      consumer/group riêng, biết partitions và offsets
  + Application consumer:
      cập nhật projection
```

Oracle nên bao gồm:

| Phép thử | Bằng chứng |
| --- | --- |
| Request hợp lệ | Có enrollment/outbox, observer thấy đúng event ID, consumer tạo projection |
| Request bị từ chối | Không có durable enrollment, không có outbox event đúng loại, observer không thấy event sau barrier |
| Retry sau lỗi tạm | Logical event ID ổn định; không có business effect kép |
| Hai tenants song song | Observer lọc đúng tenant + operation ID; DB không trộn rows |
| Consumer reconnect | Không mất hoặc nhân đôi business outcome ngoài policy |

**Không bắt buộc** mỗi negative assertion phải tạo Kafka container mới. Một container dùng chung theo suite vẫn ổn khi các tests có topic/group/event IDs riêng, không reset offset hay xóa topic của nhau. Ngược lại, một test stop broker dùng chung để chứng minh “không có message” có thể làm toàn suite báo xanh giả vì producer không còn khả năng publish.

### Khi nào dùng audit thay vì poll?

Nếu yêu cầu bảo đảm “không có bất kỳ publish attempt nào” cho một operation, Kafka consumer có thể không nhìn thấy attempt bị broker reject. Cần producer interceptor/audit/test seam ở tầng publish. Nếu yêu cầu “không có record được broker nhận”, observer đọc log là sát hơn. Đặt tên test phản ánh chính xác level.

## 12. RabbitMQ: queue depth bằng 0 không chứng minh chưa gửi

RabbitMQ có routing, exchange, binding, queue, ack và competing consumers. Một queue rỗng có thể do:

- Không message nào được publish.
- Message đã được consumer nhận và ack.
- Message bị expire/dead-letter.
- Routing key không match queue.
- Queue auto-delete hoặc test khác đã purge.
- Message được giao cho competing consumer khác.

Để kiểm chứng “không publish event ngoài dự kiến”:

1. Dùng exchange/routing được xác định trong contract.
2. Tạo **audit queue độc lập** có binding phù hợp trước khi trigger, hoặc instrument publisher.
3. Bảo đảm audit queue không có consumer khác lấy message.
4. Positive control chứng minh binding và observer hoạt động.
5. Đợi publisher/retry hoàn tất.
6. Quan sát message theo `operationId`, event type và cửa sổ hữu hạn đã định.
7. Không kết luận từ `messageCount=0` của queue nghiệp vụ nếu consumer đang xử lý.

Với RabbitMQ, việc không thấy message trong audit queue vẫn không chứng minh event chưa được publish nếu audit binding sai, exchange có đường routing khác hoặc message có TTL rất ngắn. Cần đối chiếu topology/route/headers và đưa test probe vào đúng vị trí.

### Test dead-letter

Một event bị từ chối có thể được publish vào DLT/DLQ theo **hợp đồng lỗi**; đây không nhất thiết là “message ngoài dự kiến”. Negative assertion phải nói rõ loại bị cấm, ví dụ “không có `EnrollmentCreated` thành công”, trong khi `EnrollmentRejected` hoặc audit failure event có thể hợp lệ. Assert `mọi message = 0` thường quá rộng và sai.

## 13. WireMock: kiểm tra không gọi HTTP ra ngoài bằng request journal

Với một integration test qua HTTP dependency giả lập, WireMock ghi nhận các request đi tới server. Ví dụ test có luồng từ chối thanh toán, cần xác minh không có HTTP POST đến `/payments`:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

void assertNoPaymentCall(
        com.github.tomakehurst.wiremock.WireMockServer payments,
        String operationId) {

    payments.verify(0, postRequestedFor(urlEqualTo("/payments"))
            .withHeader("X-Operation-Id", equalTo(operationId)));
}
```

Điều kiện:

- Client thật được cấu hình dùng `payments.baseUrl()`, không gọi môi trường bên ngoài.
- Request header `X-Operation-Id` thực sự được forward theo contract; nếu code quên header, phép verify có thể xanh **dù vẫn gọi payment**.
- Journal chưa bị reset giữa trigger và assert.
- Không có background retry chưa hoàn tất.
- WireMockServer được test sở hữu hoặc các requests được lọc theo `operationId` để tránh interference.

### Hai phép verify để tránh bỏ sót khi correlation header mất

```java
payments.verify(0, postRequestedFor(urlEqualTo("/payments"))
        .withHeader("X-Operation-Id", equalTo(operationId)));

// Với server RIÊNG hoàn toàn cho test, có thể kiểm tra rộng hơn:
payments.verify(0, postRequestedFor(urlEqualTo("/payments")));
```

Phép thứ hai mạnh hơn nếu server chỉ thuộc một test và không có payment request khác hợp lệ; trên server dùng chung, nó có thể tạo false negative vì test khác đang gọi. Chọn một trong hai theo **ownership và contract**, không áp dụng máy móc.

### Positive control cho đúng routing

Trước khi thử negative scenario, nên có một request khỏe đến cùng WireMock để chứng minh client trỏ đúng stub. Có thể dùng cùng client bean và endpoint `GET /health` hoặc một operation được phép, rồi verify journal thấy request. Nếu chỉ gọi WireMock bằng client test trực tiếp, nó chỉ chứng minh WireMock hoạt động, **chưa chứng minh application gateway đã được cấu hình đến WireMock**.

Một phép thử quan sát đáng tin sẽ có ít nhất một positive scenario đi qua **cùng application HTTP client/gateway**.

## 14. Ví dụ SpringBootTest: response bị từ chối, DB bằng 0 và HTTP call bằng 0

Đây là khung thực hành với Java 17+, Spring Boot 3.x, JUnit Jupiter, PostgreSQL/JDBC và WireMock. Các kiểu `EnrollmentRequest`, `EnrollmentController` và security fixture là **thành phần của ứng dụng minh họa**, không phải API có sẵn của Spring.

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Execution(ExecutionMode.SAME_THREAD)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ForbiddenEnrollmentIT {

    static final WireMockServer payments =
            new WireMockServer(options().dynamicPort());

    static {
        payments.start();
    }

    @DynamicPropertySource
    static void downstream(DynamicPropertyRegistry registry) {
        registry.add("app.payments.base-url", payments::baseUrl);
    }

    @Autowired TestRestTemplate http;
    @Autowired NamedParameterJdbcTemplate jdbc;

    @BeforeEach
    void resetOwnedJournal() {
        payments.resetAll(); // Chỉ class này sở hữu server này.
    }

    @AfterAll
    static void stop() {
        payments.stop();
    }

    @Test
    void rejectedEnrollmentHasNoDurableWriteAndNoPaymentCall() {
        String suffix = UUID.randomUUID().toString();
        String tenantId = "t-" + suffix;
        String studentId = "s-" + suffix;
        String courseId = "c-" + suffix;
        String operationId = "op-" + suffix;

        // App-specific helper: tạo và COMMIT fixture,
        // bao gồm course đã đóng và principal có quyền gọi API.
        // createCommittedClosedCourseFixture(...);

        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Operation-Id", operationId);
        // Gắn credential test thực sự được ứng dụng chấp nhận;
        // @WithMockUser trên test thread KHÔNG xác thực HTTP request.
        headers.setContentType(MediaType.APPLICATION_JSON);

        var request = Map.of("tenantId", tenantId,
                             "studentId", studentId,
                             "courseId", courseId);

        ResponseEntity<String> result =
                http.exchange("/enrollments", HttpMethod.POST,
                    new HttpEntity<>(request, headers), String.class);

        assertEquals(HttpStatus.CONFLICT, result.getStatusCode());

        Long enrollments = jdbc.queryForObject("""
                SELECT COUNT(*) FROM enrollments
                WHERE tenant_id = :tenant
                  AND student_id = :student
                  AND course_id = :course
                """,
                Map.of("tenant", tenantId,
                       "student", studentId,
                       "course", courseId), Long.class);

        Long createdEvents = jdbc.queryForObject("""
                SELECT COUNT(*) FROM outbox_events
                WHERE operation_id = :operation
                  AND event_type = 'EnrollmentCreated'
                """,
                Map.of("operation", operationId), Long.class);

        assertEquals(0L, enrollments);
        assertEquals(0L, createdEvents);

        payments.verify(0, postRequestedFor(urlEqualTo("/payments")));
    }
}
```

**Giới hạn của ví dụ:** code trên là khung minh họa, không thể chạy độc lập nếu chưa có controller, schema, fixture và security test setup. Trong một ứng dụng thật, cần:

- Tạo fixture course đóng **và commit** trước khi gọi API.
- Dùng token/identity thật phù hợp hoặc cấu hình test auth của app; `@WithMockUser` trên test thread không tự xác thực request gửi qua `TestRestTemplate`.
- Dùng DB container test thật, nối Spring DataSource đúng endpoint.
- Bảo đảm `409` là contract thực tế, không phải `401` do thiếu credential.
- Nếu còn retry/worker theo operation, phải đợi **mốc xử lý hoàn tất** rồi mới assert các giá trị 0.
- Dọn fixture đúng ID sau khi mọi background task kết thúc.
- Nếu outbox publisher xóa events đã publish, query `outbox_events` cần được hỗ trợ bằng audit/broker observer.

Mục tiêu ở đây là cấu trúc oracle của phép thử: **HTTP result + DB durable state + outbound HTTP journal**. Không phải chỉ một câu `assertEquals(0, count)`.

## 15. Mockito.verifyNoInteractions hữu ích ở đâu và không đủ ở đâu?

Ở unit/component test, có thể dùng Mockito:

```java
import static org.mockito.Mockito.*;

@Test
void invalidInputNeverCallsPaymentGateway() {
    PaymentGateway paymentGateway = mock(PaymentGateway.class);
    EnrollmentService service =
            new EnrollmentService(paymentGateway /* và các phụ thuộc khác */);

    assertThrows(ValidationException.class,
            () -> service.enroll(invalidRequest()));

    verifyNoInteractions(paymentGateway);
}
```

Code trên là **pseudocode minh họa**, vì constructor và các helper/domain classes phụ thuộc ứng dụng. Nó hữu ích để kiểm tra nhánh logic đã dừng trước adapter. Tuy nhiên:

- `verifyNoInteractions` chỉ thấy các lời gọi đi qua đúng mock instance.
- Nếu Spring service thật dùng bean khác, HTTP client khác hoặc self-invocation, verify có thể xanh sai.
- Mock không chứng minh request được serialize, DNS/connection được dùng hay API ngoài có nhận request.
- Với async callback, verify ngay sau method sync có thể quá sớm.
- `verifyNoMoreInteractions` có semantics khác `verifyNoInteractions`; nó kiểm tra ngoài các interactions đã verify, không có thêm tương tác trên **mock được chọn**.

Khi bài test có mục tiêu integration với dependency HTTP, dùng WireMock/recording proxy ở transport boundary để quan sát request thật. Khi mục tiêu chỉ là đơn vị logic ngăn dispatch, Mockito là đủ và chạy nhanh hơn.

### Không mở rộng kết luận quá phạm vi mock

Một lời gọi `verifyNoInteractions(mockEmail)` không cho phép kết luận “ứng dụng không phát message”. Nó chỉ chứng minh mockEmail chưa được gọi trong khoảng quan sát. Nếu code publish Kafka trực tiếp hoặc gửi email qua bean khác, mock không thấy.

## 16. Không có thêm lời gọi: so sánh delta thay vì tổng

Nhiều hệ thống có background health checks, metrics scrape hoặc requests hợp lệ từ test khác. Assert “WireMock có 0 requests tổng cộng” có thể sai. Có hai cách thích hợp:

1. **Server riêng cho test:** reset journal khi không còn request chạy, trigger operation, assert journal của server chỉ chứa các calls được phép.
2. **Server dùng chung có điều phối:** lọc theo run/operation ID và chỉ loại HTTP method/path/headers mục tiêu; không reset journal của test khác.

Để kiểm tra “không có **thêm** payment call sau duplicate request”, đếm trước và sau theo idempotency key:

```text
Gọi lần đầu hợp lệ:
  payment attempts cho key K = 1

Gọi lại duplicate với đúng key K:
  payment attempts cho key K vẫn = 1
  enrollment count vẫn = 1
  outbox logical event count vẫn = 1
```

Nếu HTTP retry tự động được phép, cần phân biệt số physical attempts với số logical payment effect. Hệ thống thanh toán có thể nhận hai requests cùng idempotency key và trả cùng kết quả; trong trường hợp đó assert **không có charge thứ hai**, thay vì assert không có HTTP request thứ hai.

## 17. Test replay, duplicate và idempotency: “0 mới phát sinh” không có nghĩa tổng bằng 0

Bài toán duplicate request khác request bị từ chối ngay:

| Trạng thái | Trước replay | Sau replay đúng |
| --- | --- | --- |
| Enrollment durable | 1 | **Vẫn 1** |
| Outbox `EnrollmentCreated` logical event | 1 | **Vẫn 1** |
| Payment business charge | 1 | **Vẫn 1** |
| Kafka physical delivery | Có thể >=1 | Có thể tăng do at-least-once |
| Consumer projection | 1 | **Vẫn 1** |

Phép thử phù hợp là **delta = 0** đối với các business effects cần idempotent. Ví dụ:

```java
long before = enrollmentRepository.countByBusinessKey(key);

repeatSameRequestWithIdempotencyKey(key, idempotencyKey);
awaitRequestOrJobCompletion(operationId);

long after = enrollmentRepository.countByBusinessKey(key);
assertEquals(0L, after - before,
        "Replay must not create another enrollment");
```

Đây là đoạn minh họa; các helper do ứng dụng triển khai. Nếu một job/event còn pending, lấy `after` ngay sẽ tạo false positive; completion evidence phải có ở trước đó.

Đối với event, nên so sánh theo `eventId`/`operationId`, kiểm tra bản ghi deduplication/consumer effect và chính sách publish đã công bố.

## 18. Negative assertion phải đi qua cùng security và tenant boundary

Yêu cầu sai quyền thường là đường quan trọng nhất để bảo đảm **không có side effect**. Một request tenant A không được tạo enrollment cho tenant B, kể cả khi downstream fail hoặc API trả lỗi đúng.

Ma trận test:

| Given | When | Then |
| --- | --- | --- |
| Principal không có quyền | POST enrollment | 403; không row, event, payment |
| Principal có quyền ở tenant A | POST body mạo nhận tenant B | 403/404 theo contract; không ghi B |
| Token không hợp lệ | Gọi API | 401; không dispatch worker hoặc HTTP downstream |
| Thiếu course ID | Gửi payload lỗi schema | 400; không outbox và business side effect |
| Khóa học đã đóng | POST enrollment | 409/422 theo contract; không enrollment |
| Course ở tenant khác | POST enrollment | Không đọc/ghi dữ liệu tenant khác |

Không tin `tenantId` đến từ request header/body để gắn “owner” của test; test phải xác minh authorization/membership như production. Khi gửi request qua HTTP thật, dùng token hoặc test security fixture được ứng dụng hỗ trợ. Nếu dùng `MockMvc`, hãy nói rõ đây là web layer/in-process boundary, không tương đương giao tiếp network từ `TestRestTemplate`.

### Assertion theo tenant riêng

```sql
SELECT COUNT(*)
FROM enrollments
WHERE tenant_id = :forbidden_tenant
  AND student_id = :student_id
  AND course_id = :course_id;

SELECT COUNT(*)
FROM audit_events
WHERE operation_id = :operation_id
  AND event_type = 'EnrollmentCreated';
```

Có thể **hợp lệ** khi hệ thống ghi `SecurityAuditDenied` để phục vụ tuân thủ. Vì vậy đừng assert “không có mọi audit record”; hãy nói rõ **event nghiệp vụ thành công bị cấm**, còn audit từ chối có thể là hiệu ứng được phép.

## 19. Quan sát bất đồng bộ bằng marker, status và drain có kiểm soát

Khi service có worker hoặc outbox, ta cần biết **khi nào phép quan sát âm tính đủ chín**.

Các ranh giới khả thi:

- HTTP request synchronous kết thúc **sau** toàn bộ business logic và DB commit.
- Job có terminal status đáng tin và không còn scheduled retries.
- Outbox publisher có watermark/offset của các events đã đọc đến mốc quan sát.
- Kafka observer đã đọc qua marker cùng partition, theo ordering được đảm bảo.
- RabbitMQ audit queue/consumer đã ghi nhận marker route phù hợp.
- Executor test-owned có thể chờ tất cả futures thuộc operation hoàn thành.
- Consumer side effect đã commit vào database với completion signal tương ứng.

Nhưng không có một dấu hiệu đơn lẻ bảo đảm cho mọi kiến trúc. Ví dụ “queue hiện trống” không phản ánh in-flight message mà consumer đã nhận nhưng chưa ack. “Thread pool activeCount bằng 0” có thể không tính scheduled retries đang đợi. “HTTP response đã trả” có thể đến trước outbox publish.

### Quy trình barrier cụ thể

```mermaid
sequenceDiagram
    participant T as JUnit
    participant API as Enrollment API
    participant DB as PostgreSQL/outbox
    participant PUB as Publisher
    participant OBS as Broker observer

    T->>OBS: Subscribe/assign và xác minh readiness
    T->>API: POST invalid enrollment (operationId)
    API-->>T: 409 / reject
    T->>DB: Xác nhận terminal/committed boundary
    DB-->>T: Complete
    T->>PUB: Chờ producer/outbox watermark thuộc operation
    PUB-->>T: Watermark reached
    T->>OBS: Chờ marker/offset boundary (nếu phù hợp)
    OBS-->>T: Observed through boundary
    T->>DB: Query không enrollment/outbox thành công
    T->>OBS: Assert không event bị cấm
```

Nếu application không có terminal marker/watermark, cần lựa chọn có nhận thức: thêm test-observable completion seam, dùng bounded quiescence với SLA retry rõ, hoặc hạ mức khẳng định từ “không phát” xuống “không quan sát trong khoảng X”. Không được đặt tên test vượt quá bằng chứng đang có.

## 20. Giới hạn của “không xuất hiện trong N giây”

Quan sát một điều kiện âm tính liên tục trong thời gian hữu hạn không tự chứng minh bất biến dài hạn. Ví dụ:

```text
t=0.0  API trả 409
t=0.1  Test bắt đầu kiểm tra DB count=0
t=0.7  Test kết luận không có record
t=5.0  Retry worker tạo enrollment sai
```

Nếu retry policy có thể lên lịch sau 5 giây, test quan sát 700 ms là không đủ. Phải:

- Đợi retry chain kết thúc theo chính sách.
- Kiểm tra trạng thái durable và pending tasks/outbox.
- Dùng instrumentation/audit để không bỏ lỡ transient events.
- Tách test kiểm tra **trong cửa sổ SLA** với test kiểm tra **sau completion**.
- Có timeout của test harness để tránh treo, nhưng không nhầm timeout đó với bằng chứng sự kiện không xảy ra.

Một `Thread.sleep(5000)` chỉ làm test chậm và vẫn không biết completion khi nào. Ưu tiên điều kiện quan sát được và coordination thay vì delay cứng.

## 21. Test một lời gọi ngoài dự kiến sau rollback bằng fault injection

Tạo lỗi đúng thời điểm là cách phát hiện side effect rò ra ngoài transaction.

Ví dụ test luồng:

1. Catalog hợp lệ cho phép tạo enrollment.
2. Repository chuẩn bị INSERT enrollment trong transaction.
3. Gây exception có chủ đích trước commit.
4. API trả lỗi theo contract.
5. DB rollback -> không enrollment durable.
6. Verify outbox/producer không gửi `EnrollmentCreated` đã commit.
7. Verify payment/email outbound không chạy hoặc có compensation đúng contract.

Nếu payment đã được gọi trước khi exception, test phải **fail** cho hợp đồng “không charge khi rollback”, dù DB count bằng 0. Đây là lý do phối hợp **fault injection + outbound journal + DB oracle**.

### Sai lầm khi fault quá rộng

Đừng stop toàn bộ Kafka broker rồi kết luận producer không publish event. Producer có thể đã thử gửi nhưng bị reject; phép thử đang kiểm tra lỗi dependency, không kiểm tra nhánh code “không dispatch event”. Tạo fault tại đúng operation/transaction boundary, giữ control path khỏe và log rõ nguyên nhân.

## 22. Negative assertions cho tệp, cache và notification

“Không phát sinh side effect” không chỉ ở DB/message/HTTP:

| Boundary | Điều cần kiểm tra | Bẫy |
| --- | --- | --- |
| File export | Không có file mới trong thư mục job cụ thể | File đã tạo rồi xóa trước khi assert |
| Object storage | Không có object key trong prefix test-owned | Eventual consistency/lifecycle và wrong prefix |
| Redis/cache | Không có key bị cấm, hoặc giá trị cũ không bị thay đổi | Key dùng chung giữa tests, TTL hết hạn tự nhiên |
| Email | Không có send attempt qua transport sandbox | Mock email không bao phủ SMTP/HTTP provider khác |
| Payment | Không có charge mới cho idempotency key | HTTP retry không đồng nghĩa charge mới |
| Search index | Không có document/projection mới | Index có độ trễ; một query quá sớm báo xanh |
| Audit | Không có **success audit** sai | Security-denial audit hợp lệ có thể tồn tại |

Với file, dùng `@TempDir`/operation directory riêng. Với object storage, dùng prefix duy nhất và chờ task cleanup; nếu mục tiêu “chưa từng tạo file”, phải có audit/adapter recorder chứ không chỉ `Files.exists(path)==false` ở cuối.

Đối với email và payment, tích hợp provider sandbox/recording API có thể cho phép query outgoing calls thực tế theo operation ID. Việc chọn test double hay provider thật tùy phạm vi integration test; luôn mô tả ranh giới đã được kiểm chứng.

## 23. Trace, log và metrics: bằng chứng hỗ trợ, không thay thế source of truth

Một trace có thể cho thấy không có span `payment.charge`, nhưng điều đó **không chứng minh** HTTP call chưa xảy ra:

- Instrumentation có thể không bao phủ HTTP client được dùng.
- Sampling có thể loại span.
- Span exporter có thể chậm hoặc mất dữ liệu.
- Context propagation có thể bị đứt giữa thread/process.
- Span name/tag thay đổi theo version thư viện.

Tương tự, log không thấy “Published EnrollmentCreated” có thể do log level, async appender hoặc code path không ghi log. Metrics counter không tăng có thể do label/cardinality/filter hoặc thời điểm scrape.

Do đó mức ưu tiên:

1. **Durable business state:** query DB/storage/provider outcome.
2. **Boundary evidence:** broker log/audit, WireMock journal, producer acknowledgments, recording proxy.
3. **Observability correlation:** trace, structured logs, metrics để giải thích nguyên nhân/thời điểm.

Dùng `traceId`, `operationId`, `eventId` để nối bằng chứng nhưng không coi sự vắng mặt của một span là negative oracle duy nhất.

### Báo cáo evidence ngắn gọn

```text
test=ForbiddenEnrollmentIT.rejectClosedCourse
runId=it-74a...
operationId=op-74a...
request HTTP=409
completion=validation rejected; no async task scheduled
DB enrollment count (business key)=0
outbox EnrollmentCreated count (operationId)=0
Kafka audit observer: assigned; marker reached; matching events=0
WireMock payment journal: owned server; POST /payments count=0
control request: catalog GET reached stub and returned 200
result=PASS within declared operation boundary
```

Chỉ báo `completion=no async task scheduled` khi có bằng chứng thiết kế/instrumentation cho điều đó; không điền dòng này theo suy đoán.

## 24. Kiểm thử đồng thời: không biến fixture trùng thành lỗi ứng dụng

Khi hai request được gửi đồng thời, negative assertion có thể có ý nghĩa khác:

- Hai requests cùng business key, một winner -> **request thua** không tạo business effect thứ hai.
- Hai tests độc lập vô tình cùng business key -> **fixture collision**; không được kết luận ngay sản phẩm có race.
- Một event bị replay -> consumer không thêm projection record mới.
- Một failed attempt được retry -> không tạo row/message duplicate sau eventual success.

### Ví dụ invariant cạnh tranh

```text
Given:
  tenant=T, student=S, course=C
  database chưa có enrollment
  hai HTTP requests cùng idempotency key K

When:
  hai requests đến gần đồng thời

Then:
  số enrollment với (T,S,C) = 1
  số logical EnrollmentCreated events = 1
  số business payment charges = 0 hoặc 1 theo contract
  không có event "thành công" thứ hai ngoài dự kiến
```

**Lưu ý:** nếu at-least-once broker giao cùng event hai lần, test nên assert một business effect, không mặc định `consumer invocation count=1`. Với retry, đếm attempts là một oracle khác nhằm xác minh policy chứ không phải đếm business side effects.

### Coordination đúng

Dùng `CountDownLatch`/`CyclicBarrier` và Future có timeout khi cần chủ động tạo overlap. Nhưng start gate chỉ khiến threads bắt đầu gần nhau, không bảo đảm hai transaction cùng đến SQL boundary. Khi cần deterministic interleaving, đặt seam có kiểm soát tại điểm service/DB cần kiểm thử.

## 25. Những false positive thường gặp và cách thay thế

| Cách làm yếu hoặc sai | Vì sao test có thể xanh giả | Oracle mạnh hơn |
| --- | --- | --- |
| `assertEquals(0, repository.count())` ngay sau request async | Worker chưa chạy | Chờ terminal/barrier, rồi query độc lập |
| Awaitility `untilAsserted(count==0)` | Điều kiện đúng ngay lúc đầu | Chờ completion; `during` chỉ cho bounded observation |
| `KafkaConsumer.poll(100ms)` trả empty | Wrong group/partition/offset hoặc consumer chưa ready | Observer coverage + positive control + watermark |
| Rabbit queue depth bằng 0 | Consumer đã ack hoặc route sai | Audit queue/binding + publisher evidence |
| WireMock `verify(0)` trên server không được app dùng | Client kết nối endpoint khác | Positive call qua cùng gateway + dynamic property |
| Mockito `verifyNoInteractions(mock)` | Code có thể dùng bean/client khác | Verify transport boundary nếu là integration goal |
| Outbox `PENDING` bằng 0 | Event đã published và xóa/đổi status | Audit/full history + broker observation |
| DB không có row | Đã INSERT rồi rollback/delete | Phân biệt durable effect với attempt; audit nếu cần |
| Không thấy trace span | Sampling/instrumentation thiếu | DB, broker, request journal |
| `Thread.sleep(1s)` rồi assert zero | Side effect có thể xuất hiện sau 1s | Completion condition/retry budget có contract |
| Đếm toàn topic/bảng | Dữ liệu test khác chen vào | Scope theo run/business ID |
| Test có `@Transactional` rồi rollback | Worker transaction độc lập | Committed fixture và query sau commit |
| Chỉ assert HTTP 4xx | Controller có thể đã gọi external API trước lỗi | DB/outbox + outbound calls |
| Reset toàn bộ stub/topic trước verify | Xóa bằng chứng | Per-test resource owner, journal lifecycle |
| Consumer không ghi projection | Có thể message sai đã publish nhưng consumer bỏ qua | Quan sát cả producer/broker và DB đích |

Không cần đưa mọi oracle vào mọi bài test. Chọn đủ ranh giới để chứng minh chính xác mệnh đề được nêu, rồi tách các phép thử lớn thành các test có mục tiêu hẹp nếu việc debug trở nên khó.

## 26. Quy trình chẩn đoán khi negative assertion fail hoặc pass đáng ngờ

1. **Phát biểu lại mệnh đề:** không có effect loại nào, ở đâu, cho operation nào, đến lúc nào?
2. **Kiểm tra preconditions:** request thực sự bị từ chối vì lý do đúng hay vì authentication/setup sai?
3. **Kiểm tra observer:** WireMock, broker consumer, DB connection có trỏ tới đúng dependency không? Có positive control không?
4. **Đọc trạng thái xử lý:** request/job/transaction/outbox/retry đã đạt completion chưa?
5. **Kiểm tra scope query:** có filter theo tenant, operation ID, event ID và loại event không?
6. **Phân biệt attempt và committed effect:** DB row vắng mặt nhưng HTTP outbound từng xảy ra?
7. **Kiểm tra timing:** probe đã ready trước trigger chưa, có side effect muộn không?
8. **Kiểm tra parallelism:** test khác có reset journal, dùng cùng Kafka group hoặc cleanup row không?
9. **Thu log/trace/metrics:** nối các timestamps với audit và request journal để xác định nguyên nhân.
10. **Thu hẹp thử nghiệm:** chạy một test với fixture riêng, tắt parallelism để chẩn đoán, sau đó bật lại sau khi sửa nguyên nhân.

### Triệu chứng và hướng kiểm tra

| Triệu chứng | Nghi ngờ đầu tiên | Bằng chứng cần xem |
| --- | --- | --- |
| DB count=0 nhưng payment vẫn được gọi | External call trước rollback | Payment journal và transaction logs |
| Kafka observer không thấy cả marker | Consumer chưa ready/route sai | Assignment, topic/partition/offset |
| WireMock 0 calls dù API hoạt động | Client không trỏ đúng WireMock | Dynamic property, endpoint, control call |
| Outbox count=0 nhưng consumer xử lý event | Outbox xóa sau publish hoặc publish trực tiếp | Outbox history, broker journal |
| Test pass riêng, fail cả suite | Fixture/resource collision | run IDs, topic/group, context cache, reset calls |
| Test xanh ngay khi bắt đầu await | Negative predicate đúng quá sớm | Awaitility usage và worker state |
| Đếm event đôi khi là 1 | Retry/replay, producer duplicate, test event khác | Event ID và attempts |
| Test treo khi chờ completion | Consumer/broker chưa ready, deadlock hoặc marker không thể tới | Thread dump, lag, transaction state |
| HTTP status 401 thay vì 409 | Test token/spring security setup sai | Auth logs và request headers |
| Queue rỗng nhưng có email thật | Observer ở sai route/boundary | Publisher transport và provider sandbox |

## 27. Bài thực hành: “Ghi danh bị từ chối nhưng không được có side effect”

### Bối cảnh

Nền tảng học tập cung cấp:

- `POST /enrollments` để ghi danh.
- Catalog HTTP API xác định khóa học đang mở hay đóng.
- PostgreSQL lưu `enrollments` và `outbox_events`.
- Kafka phát `EnrollmentCreated`.
- Notification consumer lưu `notification_jobs`.
- Payment HTTP service nhận `POST /payments`.

Một học viên thử ghi danh vào khóa học đã đóng. Contract: API trả `409`, không tạo enrollment, không tạo `EnrollmentCreated`, không gửi payment và không tạo notification success. Audit từ chối có thể được ghi hợp lệ.

### Thiết kế fixture

1. Cấp `runId`, `operationId`, `tenantId`, `studentId` và `courseId` riêng.
2. Ghi/commit khóa học ở trạng thái CLOSED vào DB hoặc cấu hình Catalog stub trả CLOSED.
3. Dùng token/principal hợp lệ để request đến đúng **business rejection path**, tránh fail vì authentication.
4. Khởi động Kafka observer, bảo đảm đã assign partitions phù hợp trước trigger.
5. Dựng WireMock payment server riêng, cấu hình app gateway dùng đúng dynamic port.
6. Xác nhận positive control của HTTP route và message observer bằng operation khác/test marker.
7. Ghi nhận baseline counts theo business key và operation ID (thường bằng 0).

### Thực hiện

1. Gọi HTTP API thật với `operationId` đã chọn.
2. Assert 409 + error body theo contract, không chấp nhận 401/500 thay thế.
3. Đợi request/transaction hoàn tất. Nếu có async worker, chờ terminal state hoặc producer/outbox watermark.
4. Query PostgreSQL độc lập: enrollments bằng 0, outbox `EnrollmentCreated` bằng 0.
5. Dùng Kafka observer/audit kiểm tra không có matching event sau boundary phù hợp.
6. Verify WireMock không có `POST /payments` theo operation ID hoặc trên owned server.
7. Query notification_jobs theo operation ID: không có success job.
8. Assert audit `EnrollmentRejected` được phép, nếu contract yêu cầu.
9. Gửi một request hợp lệ **với fixture khác**, xác minh producer/broker/payment observers có thể nhìn thấy đường thành công.
10. Gửi lại request bị từ chối để kiểm tra không phát thêm side effects; nếu policy rate-limit/retry, assert đúng semantics.
11. Cho test chạy song song với test khác có fixture khác, không dùng shared reset/delete.
12. Cleanup theo ID, chỉ sau khi các operation liên quan đạt completion.

### Ma trận Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| Course CLOSED | POST enrollment hợp lệ về auth | 409, không enrollment/outbox created/payment |
| Course OPEN | POST enrollment | Positive control: 1 enrollment, 1 logical event |
| Principal sai tenant | POST enrollment | 403/404 theo policy, không ghi tenant khác |
| Không có session/token | POST enrollment | 401 và không dispatch side effect |
| Validation lỗi | POST payload thiếu courseId | 400, không business event |
| Transaction rollback sau chuẩn bị INSERT | POST | DB row=0 và outbound effect đúng policy |
| Producer retry theo event bị từ chối | Trigger | Không có `EnrollmentCreated` sai sau completion |
| Consumer đã đọc message | Kiểm tra queue | Không kết luận chỉ từ depth=0 |
| Kafka observer chưa ready | Trigger test | Fail setup, không báo xanh |
| Duplicate request | Gửi lại cùng idempotency key | Không có logical effect mới |
| Hai test chạy song song | Fixtures riêng | Không đếm/truy cập state của nhau |
| WireMock server sai URL | Kiểm tra 0 requests | Positive control fail, phát hiện sai routing |

### Câu hỏi tự đánh giá

1. Vì sao “không thấy message” là một mệnh đề yếu nếu không chỉ rõ topic, partition và thời điểm?
2. Phân biệt “DB không có row cuối cùng” với “chưa từng INSERT” như thế nào?
3. Tại sao `await().untilAsserted(count==0)` thường trả về quá sớm?
4. Khi nào `during(...)` hữu ích, và vì sao vẫn chưa chứng minh không có event ở tương lai?
5. Kafka producer ack chứng minh điều gì? Consumer DB commit chứng minh điều gì?
6. Queue depth=0 ở RabbitMQ có thể xảy ra ngay cả khi message đã được gửi như thế nào?
7. Tại sao phải xác minh observer đã ready trước khi trigger operation?
8. Marker Kafka ở một partition không chứng minh gì về các partition khác?
9. Nếu WireMock `verify(0)` xanh nhưng app đang gọi payment thật, lỗi nằm ở đâu?
10. `verifyNoInteractions` trên Mockito chứng minh điều gì và không chứng minh điều gì?
11. Khi outbox publisher xóa row sau publish, truy vấn outbox rỗng có đủ không?
12. Một HTTP 409 có thể xuất hiện sau payment call không?
13. Replay của Kafka có nên khiến test assert physical delivery count=1 không?
14. Vì sao fixture IDs và tenant namespace riêng là tiền đề của negative assertions?
15. Nên kiểm tra dấu hiệu nào để xác nhận retry chain đã kết thúc?
16. Vì sao thiếu trace span không phải chứng cứ đủ rằng không có outbound request?
17. Nếu audit ghi `EnrollmentRejected` hợp lệ, assertion “mọi event = 0” sai ở đâu?
18. Bạn sẽ thu những bằng chứng nào nếu test pass local nhưng fail khi chạy song song trên CI?

## 28. Checklist review negative assertions trong integration test

- [ ] Mệnh đề “không có” nêu rõ operation, tenant, loại effect, đích và cửa sổ quan sát.
- [ ] Có fixture, request ID, event ID, business key hoặc run ID riêng.
- [ ] Preconditions đúng: authentication hợp lệ, course state/tenant policy được thiết lập và commit.
- [ ] Có positive control chứng minh observer và routing hoạt động.
- [ ] API status/body được xác minh theo đúng business contract.
- [ ] Có completion evidence trước khi kiểm tra negative async result.
- [ ] Không dùng `Awaitility.untilAsserted(count==0)` như bằng chứng duy nhất.
- [ ] Nếu dùng `during`, đã nêu rõ đây chỉ là quan sát hữu hạn/polling.
- [ ] DB query theo business key hoặc operation ID, bằng transaction độc lập sau commit.
- [ ] Đã phân biệt durable DB state với lịch sử INSERT rồi rollback/delete.
- [ ] Outbox assertion tính cả các trạng thái/retention phù hợp.
- [ ] Kafka observer có đúng partitions/offsets, readiness và barrier; không chỉ poll rỗng.
- [ ] RabbitMQ không dùng queue depth=0 làm bằng chứng duy nhất chưa publish.
- [ ] WireMock verify journal từ server thật sự được application dùng.
- [ ] Mockito assertions không bị trình bày quá mức phạm vi mock instance.
- [ ] Đã xác định logical business effect so với physical delivery/retry attempts.
- [ ] Đã xét nguy cơ side effect phát sinh sau timeout hoặc sau API response.
- [ ] Có test concurrency/replay và ID isolation nếu phạm vi yêu cầu.
- [ ] Không reset/journal/delete topic hoặc database của test khác.
- [ ] Cleanup đợi worker/consumer hoàn tất và chỉ đụng dữ liệu thuộc test.
- [ ] Log/report có operation ID, timestamps, DB/broker/HTTP evidence nhưng không có secrets.
- [ ] Nếu observation coverage không đạt, test fail setup thay vì báo PASS.
- [ ] Kết luận được viết chính xác với những gì đã đo, không hứa “không bao giờ có event”.

## 29. Tổng kết

**Không phát hiện side effect không đồng nghĩa đã chứng minh side effect không tồn tại.** Với hệ thống tích hợp bất đồng bộ, một DB query đếm 0, một Kafka poll rỗng hay một `verifyNoInteractions` đều có phạm vi rất cụ thể. Kết luận đáng tin cần observer đặt đúng ranh giới, fixture cô lập, positive control và bằng chứng rằng các bước xử lý liên quan đã đạt completion hoặc đã vượt qua watermark quan sát.

Hãy phối hợp **HTTP response, database đã commit, outbox/audit, broker observation và outbound request journal** theo đúng contract. Khi kiểm thử retry, rollback, idempotency hoặc concurrency, phân biệt attempt với effect, physical delivery với logical business outcome, và bounded observation với bảo đảm xử lý hoàn tất. Cách tiếp cận đó giúp bộ integration test JUnit, Spring TestContext và Testcontainers phát hiện các side effect không được phép mà không báo xanh giả do thời gian, transaction hoặc fixture dùng chung trong CI.
