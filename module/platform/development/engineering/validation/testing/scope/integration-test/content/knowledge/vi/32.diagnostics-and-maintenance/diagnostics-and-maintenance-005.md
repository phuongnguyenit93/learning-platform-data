# Tái hiện tối thiểu mà vẫn giữ ranh giới tích hợp liên quan

## 1. Vấn đề: “thu nhỏ” bài test có thể vô tình làm biến mất lỗi

Một bài integration test trên nền tảng học tập kiểm tra quá trình ghi danh:

1. HTTP `POST /enrollments` nhận yêu cầu từ học viên.
2. Controller gọi service để kiểm tra khóa học và ghi `enrollments` vào PostgreSQL.
3. Transaction tạo đồng thời một outbox event `EnrollmentCreated`.
4. Outbox publisher gửi event sang Kafka.
5. Consumer xử lý event, ghi projection và phát notification qua HTTP dependency.
6. JUnit chờ kết quả cuối rồi kiểm tra database, message và số lần gọi HTTP.

Trên CI, phép thử thất bại vì notification được gửi **hai lần** khi Kafka consumer nhận lại một event. Nhóm cố “tối thiểu hóa” bằng cách thay PostgreSQL thành `Map`, Kafka thành mock và gọi thẳng `NotificationService.send()`. Test mới chỉ còn 20 dòng, chạy rất nhanh và luôn xanh.

Vấn đề là test đã **xóa chính các ranh giới làm lỗi xuất hiện**: transaction commit, at-least-once delivery, consumer offset, idempotency table và HTTP client thực. Một bản tái hiện ngắn nhưng không đi qua cơ chế gây lỗi **không phải tái hiện tối thiểu của lỗi ban đầu**.

Ngược lại, không nhất thiết phải chạy lại toàn bộ hệ thống, nhiều khóa học, hàng nghìn học viên và mọi background worker chỉ để tái hiện một duplicate notification. Mục tiêu là xây dựng **minimal faithful integration reproducer**: nhỏ nhất có thể về fixture, các bước, components và độ trễ, nhưng vẫn giữ đủ **ranh giới nhân quả** để thất bại được quan sát và chẩn đoán chính xác.

Bài thuộc chương **Chẩn đoán và bảo trì**, của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module tập trung học thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài, với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm có bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Xác định **failure signature** và bất biến nghiệp vụ trước khi thu nhỏ một integration test.
2. Vẽ chuỗi nhân quả, nhận diện boundary nào phải giữ thật và boundary nào có thể dùng test double.
3. Thu gọn dữ liệu, số requests, cấu hình Spring, container, retry, concurrency và thời gian mà không làm sai semantics.
4. Dùng JUnit, SpringBootTest, Testcontainers, fixture đã commit, HTTP client, PostgreSQL/Kafka và WireMock để tạo reproducer độc lập.
5. Áp dụng phương pháp **delta debugging** có kiểm soát và phát hiện false minimization.
6. Kiểm tra positive/negative controls và oracle sau commit, nhất là khi có asynchronous side effects.
7. Đóng gói command, seed, topology và evidence để người khác chạy lại trên local và CI.
8. Đưa reproducer thành regression test ổn định sau khi sửa bug, hoặc giữ lại một case chẩn đoán có thời hạn.

## 2. Định nghĩa “tối thiểu” đúng với kiểm thử tích hợp

Một reproducer tốt cần thỏa bốn điều kiện:

- **Nhỏ:** chỉ giữ các thành phần, dữ liệu và bước cần cho lỗi.
- **Trung thực:** giữ semantics của mọi boundary có liên quan (HTTP, DB, transaction, broker, scheduler, dependency side effect).
- **Xác định hoặc kiểm soát được:** khi trigger đúng điều kiện, lỗi xuất hiện đủ ổn định để kiểm tra và giải thích; với race hiếm, có thể cần synchronization seam.
- **Có bằng chứng:** test khẳng định đúng business invariant và thu được trạng thái/attempts chứng minh lỗi, không chỉ thấy một exception giống tên.

Tính tối thiểu **không đồng nghĩa ít dòng code nhất, số container ít nhất hoặc chỉ có một test method**. Một test có 200 dòng nhưng giữ một PostgreSQLContainer và một KafkaContainer đúng semantics có thể là reproducer tốt hơn một test 15 dòng dùng mocks.

### Định nghĩa theo phạm vi lỗi

| Lỗi gốc | Boundary cần bảo toàn | Có thể cắt giảm |
| --- | --- | --- |
| SQL unique key sai ở transaction thực | PostgreSQL engine, schema, constraint, transaction/commit | UI, email, Kafka nếu không liên quan |
| Duplicate event do outbox retry | DB/outbox, publisher, broker acknowledgment hoặc seam tương đương | Catalog HTTP, file exports |
| Consumer idempotency bị mất khi redelivery | Kafka/RabbitMQ delivery và DB deduplication thật | API ngoài và nhiều event types khác |
| HTTP client retry quá số lần | HTTP client thật, retry configuration, WireMock request journal | Broker và database không tham gia |
| Tenant data leak qua cache | API/security boundary, cache key/adapter thật | Mailer, object storage |
| Background worker không thấy fixture | Transaction commit/connection isolation, worker threading | Phần trình bày HTML, lịch cron nếu trigger chủ động |
| Timeout do transport thực | HTTP socket/client thật, WireMock delay hoặc Toxiproxy | Fake business time không liên quan |
| Race cập nhật số ghế | DB transactions/concurrency, unique/check constraints | Broker nếu không nằm trên đường lỗi |

**Câu hỏi quyết định:** nếu thay boundary này bằng mock, còn cùng cơ chế gây bug không? Nếu không, **không được cắt** boundary đó.

## 3. Phân biệt bốn artefact liên quan đến lỗi

Đừng trộn:

1. **Report lỗi:** “Expected 1 notification, actual 2”, stack trace, CI shard, timestamp.
2. **Failure signature:** mẫu quan sát phân biệt lỗi này với lỗi khác, ví dụ hai HTTP POST đến mailer cùng `operationId` sau một Kafka replay.
3. **Reproducer:** test + fixture + dependency topology + trigger + oracle đủ để tạo lại signature.
4. **Regression test:** phép thử được chuẩn hóa sau sửa lỗi, kiểm tra invariant dưới điều kiện được cô lập và có khả năng chạy trong CI lâu dài.

Reproducer ban đầu có thể dùng fault injection hoặc instrumentation để kéo lỗi hiếm ra ánh sáng. Regression test cuối cùng nên bền vững và có mục tiêu rõ, không phụ thuộc một race ngẫu nhiên nếu có thể tạo interleaving xác định.

### Một failure signature cụ thể

```text
Scenario:
  duplicate delivery of EnrollmentCreated event e-42

Evidence:
  inbound eventId e-42 observed twice by consumer
  DB notification_jobs count(operationId=op-42) = 2
  WireMock POST /mail count(X-Operation-Id=op-42) = 2

Invariant:
  exactly one logical notification effect per eventId

Non-equivalent failures:
  Kafka cannot start
  HTTP 401 due to invalid test credentials
  PostgreSQL connection refused
  Awaitility timed out before consumer assignment
```

Một bài thu nhỏ chỉ tạo `Connection refused` không phải tái hiện lỗi double notification, dù vẫn “đỏ”.

## 4. Chụp bằng chứng trước khi thay đổi test

Thu nhỏ ngay bằng cách xóa code khi chưa hiểu cơ chế sẽ làm mất dấu vết. Trước tiên ghi:

- Test class/method, commit SHA, Gradle task, JUnit selector, Spring profile, shard manifest và các parallel settings.
- Assertion/exception, stack trace, SQLSTATE, HTTP status, error body hoặc broker exception.
- `runId`, `tenantId`, `operationId`, `eventId`, `traceId` thuộc phép thử.
- Database row/outbox/projection state **sau commit**, cùng schema và transaction isolation nếu liên quan.
- Kafka topic/partition/group/offset hoặc RabbitMQ exchange/queue/routing/ack state.
- WireMock request journal hoặc recording proxy, bao gồm request count/attempts và correlation headers.
- Thời điểm producer/consumer/worker đã ready, hoạt động nào còn pending, retry/backoff/timeout.
- Testcontainers images, startup/readiness và CI resource pressure nếu nghi có contention.

Không log credentials, JWT, pre-signed storage URLs hay dữ liệu thật của học viên. Dùng IDs an toàn hoặc masking. Nếu một nguồn log không có, ghi **chưa biết**, đừng điền giả định.

### Ghi topology trước khi cắt

```mermaid
flowchart LR
    HTTP["HTTP API"] --> S["EnrollmentService"]
    S --> DB[("PostgreSQL enrollments")]
    S --> OUT[("Transactional outbox")]
    OUT --> PUB["Outbox publisher"]
    PUB --> K["Kafka topic"]
    K --> C["Enrollment consumer"]
    C --> DEDUP[("Deduplication table")]
    C --> MAIL["HTTP notification gateway"]
    MAIL --> W["WireMock request journal"]
```

Tô đậm về mặt logic các cạnh đang **mang bằng chứng của lỗi**: DB commit, outbox publish, Kafka delivery, deduplication và outbound HTTP. Đây là các cạnh được ưu tiên bảo toàn khi giảm topology.

## 5. Chọn “đường cắt” dựa trên ranh giới nhân quả

Việc thu gọn có thể được nhìn như một đồ thị có hướng:

- **Nút**: API, service, DB, publisher, broker, consumer, external service.
- **Cạnh**: HTTP call, SQL transaction, broker publish/delivery, scheduler trigger.
- **Observation**: nơi thấy sai, như một row trùng hoặc hai HTTP requests.
- **Cause candidate**: vùng nghi lỗi, như “đánh dấu dedup sau khi gọi HTTP”.

Một reproducer không nhất thiết giữ tất cả các nút từ UI đến notification. Nó cần giữ **đường liên hệ từ trigger tới observation**, cùng những cạnh bảo đảm lỗi giữ nguyên semantics.

Ví dụ, nếu bug chỉ ở Kafka consumer idempotency:

```mermaid
flowchart LR
    T["JUnit test"] --> K["Kafka container"]
    K --> C["Consumer thật"]
    C --> DB[("PostgreSQL dedup + projection")]
    C --> H["HTTP client thật"]
    H --> WM["WireMock"]
```

Có thể **bỏ API và outbox publisher** nếu gửi một record đúng schema trực tiếp tới Kafka vẫn gây cùng bug. Nhưng nếu bug là producer ghi hai events vì outbox transaction race, bỏ outbox là **sai**. Ranh giới cần giữ được quyết định bởi **giả thuyết lỗi đang kiểm tra**, không phải danh sách công nghệ trong production.

### Ranh giới bắt buộc được mô tả như một hợp đồng

```text
Boundary contract:
  Source: Kafka topic enrollment-events
  Input: one logical eventId, possibly delivered twice
  Real component: Spring Kafka listener + deserializer
  Transactional target: PostgreSQL deduplication table
  External effect: HTTP POST to WireMock via real gateway bean
  Oracle: exactly one logical notification, no duplicate row/charge
  Excluded: enrollment API, catalog lookup, object storage export
```

Đặt tên cả những thành phần đã **cắt có chủ đích**, giúp người đọc biết test chứng minh gì và không chứng minh gì.

## 6. Chọn mức tái hiện: unit, slice, component hay full integration?

| Mức | Ví dụ | Khi phù hợp | Không đủ khi |
| --- | --- | --- | --- |
| Unit | Gọi `DeduplicationPolicy` với fake repo | Tìm logic thuần, branch conditions | Bug do transaction/broker |
| Spring component | Context nhỏ với real service + DB | Test wiring, database semantics | Bug ở HTTP network/consumer |
| Integration slice | Kafka listener thật + Postgres + WireMock | Bug event delivery/idempotency | Bug phụ thuộc outbox producer |
| API-to-DB | HTTP server thật + Postgres | Bug commit/HTTP contract | Bug Kafka redelivery |
| End-to-end subset | API + Postgres + outbox + Kafka + consumer | Bug xuyên transaction/broker | Khi chỉ cần một boundary nhỏ hơn |

Một bài có thể bắt đầu từ full integration và giảm xuống integration slice. Khi việc cắt một component làm lỗi biến mất, có hai khả năng:

1. Component vừa cắt **tham gia cơ chế lỗi** và phải giữ.
2. Cách cắt đã thay đổi timing/fixture/config/observation dù component không cần thiết.

Cần phép thử đối chứng để phân biệt hai trường hợp thay vì lập tức kết luận “component X là root cause”.

## 7. Thu nhỏ theo nhiều trục, mỗi lượt chỉ một trục

Bộ integration test cồng kềnh thường có nhiều chiều có thể giảm:

| Trục | Từ | Về | Điều phải kiểm tra |
| --- | --- | --- | --- |
| Dữ liệu | 100 learners, 30 courses | 1–2 learners, 1 course | Còn business key và constraint gây lỗi |
| Calls | 50 API requests | 1 trigger + 1 replay | Còn sequence/overlap cần thiết |
| Dependency | Nhiều HTTP services | Một WireMock endpoint | Còn transport semantics nếu lỗi HTTP |
| Broker | Nhiều topics/consumer groups | Một topic và group riêng | Còn offset, ack/redelivery |
| Database | Nhiều bảng | Bảng liên quan + schema migration | Còn unique/index/foreign key/transaction |
| Worker | Cả scheduler và batch jobs | Trigger đúng worker/service | Không che bug trigger/scheduling |
| Thời gian | Chờ nhiều phút | Test clock/scheduler có kiểm soát | Không giả đồng hồ của DB/broker |
| Parallelism | 20 threads | 2 threads với barrier | Còn cùng critical interleaving |
| Hạ tầng | Nhiều containers | Chỉ Postgres/Kafka liên quan | Không đổi engine thật sang mock |
| Assertion | 40 assertions | Một invariant và controls | Vẫn nhận diện đúng failure signature |

**Thứ tự gợi ý:** cắt log/UI/ngoại vi không liên quan → giảm fixture → giảm requests → giảm classes/background workers → giảm dependency topology. Mỗi lần thay đổi phải rerun và so sánh **cùng failure signature**, không chỉ kiểm tra exit code.

## 8. Một thuật toán thu nhỏ có kiểm soát

Phiên bản thực dụng của *delta debugging*:

1. Đóng băng bản test gốc và execution metadata; không sửa tại chỗ mà mất baseline.
2. Mô tả mệnh đề `failsSameWay(candidate)` dựa trên oracle và signature.
3. Chia một tập đầu vào (fixtures, actions, classes, config) thành các nhóm.
4. Thử bỏ một nhóm; nếu **lỗi tương đương vẫn xảy ra**, chấp nhận cắt bỏ.
5. Nếu không, khôi phục nhóm; thử nhóm nhỏ hơn hoặc thay cách cắt.
6. Lặp lại đến khi không thể bỏ tiếp một phần nhỏ mà vẫn giữ signature.
7. Kiểm chứng cuối dưới cùng topology, seed, CI/local command và dependency versions.

```text
Baseline: 6 HTTP requests, 7 fixture rows, 4 background jobs
  remove extra learners -> SAME_FAILURE    keep reduction
  remove enrollment API -> SAME_FAILURE     if consumer bug, keep reduction
  replace Kafka with mock -> NO_FAILURE     restore Kafka
  remove dedup table -> DIFFERENT_FAILURE  restore table
  shrink to 1 event + 1 replay -> SAME_FAILURE
  remove replay -> NO_FAILURE              keep replay

Candidate:
  1 Kafka topic
  1 real listener
  1 PostgreSQL schema
  1 eventId delivered twice
  1 WireMock endpoint
```

Thuật toán có thể đạt “**1-minimal**” theo các bước cắt đã thử, không bảo đảm nghiệm tối ưu toàn cục. Điều này đặc biệt đúng khi các phần phụ thuộc nhau: bỏ riêng A hoặc B làm mất lỗi nhưng bỏ **cả hai cùng lúc** có thể vẫn giữ lỗi. Ghi rõ giới hạn thay vì gọi tuyệt đối “reproducer nhỏ nhất”.

### Lỗi không xác định: không đánh giá từ một lần chạy

Nếu bản gốc chỉ fail 1/20 lần, một candidate pass 3 lần chưa đủ kết luận đã cắt mất nguyên nhân. Có thể:

- Chạy nhiều lần trong cùng điều kiện có seed/timeout được ghi.
- So tỷ lệ tái hiện và failure signature; không chỉ pass/fail một mẫu.
- Dùng barrier/fault injection để biến điều kiện race thành deterministic khi có thể.
- Ghi `confidence` và số lần thử; không tuyên bố “cắt an toàn” khi chưa đủ bằng chứng.

Không cần đưa kiểm định thống kê phức tạp vào mọi bài, nhưng bắt buộc **thành thật về mức ổn định của bằng chứng**.

## 9. Bắt đầu bằng một business invariant rõ ràng

Giả sử event `EnrollmentCreated` có một ID duy nhất `event-17`. Quy tắc:

> Dù event được Kafka giao lại, hệ thống chỉ được tạo **một notification job hoặc một logical external notification** cho event đó, tùy hợp đồng sản phẩm.

Cần xác định đúng “một”:

- **Physical deliveries:** Kafka có thể giao một record nhiều lần; không nên assert `consumer invocation count=1` nếu at-least-once là hành vi cho phép.
- **Logical event:** event ID xác định cùng một ý nghĩa nghiệp vụ.
- **Durable effect:** bảng `notification_jobs` không được có hai rows cùng `eventId`.
- **Outbound attempt:** HTTP gateway có thể retry hai lần theo policy; nếu contract cho phép retries idempotent, hai POST attempts không đồng nghĩa hai logical charges/emails.
- **External effect:** nếu provider hỗ trợ idempotency key, cần quan sát outcome tương ứng thay vì chỉ đếm calls.

Một reproducer không nên tạo false failure bằng cách yêu cầu “Kafka phải exactly-once delivery” nếu hệ thống chỉ hứa exactly-once **business outcome**.

## 10. Thiết kế fixture nhỏ nhưng có transaction và ownership thật

Fixture tối thiểu cho duplicate consumer:

```text
Test namespace: it-<random token>
Tenant: tenant-<token>
Student: student-<token>
Course: course-<token>
Event: event-<token>
Operation: op-<token>

PostgreSQL:
  1 tenant (nếu schema cần)
  1 student
  1 course
  0 notification jobs
  0 deduplication rows

Kafka:
  1 topic owned by test/context
  1 consumer group owned by listener/context
  1 event schema compatible record
  no pre-existing offsets/records from other tests

WireMock:
  1 /notifications endpoint
  request journal enabled
```

Nếu những bảng foreign key đòi thêm dữ liệu, giữ **số rows tối thiểu để thỏa schema thật**. Không xóa foreign key hoặc unique constraint chỉ để seed dễ hơn, vì chính constraint có thể tham gia lỗi.

Tạo fixture **đã commit** trước khi consumer đọc. `@Transactional` trên JUnit test method không làm worker thread nhìn thấy uncommitted rows, và rollback cuối test không rollback transaction do Kafka listener thực hiện. Với Testcontainers PostgreSQL, nên tạo fixture qua `TransactionTemplate` hoặc repository service quản lý transaction rõ ràng.

### Mẫu tạo fixture đã commit

```java
import org.springframework.transaction.support.TransactionTemplate;

void seedCommittedFixture(TransactionTemplate transactions,
                         Runnable insertFixture) {
    transactions.executeWithoutResult(status -> insertFixture.run());
    // TransactionTemplate hoàn tất (commit hoặc ném exception)
    // trước khi hàm trả về.
}
```

Mẫu này minh họa transaction boundary; trong code thật, `insertFixture` phải sử dụng đúng transaction manager/DataSource và không bất đồng bộ tự thoát ra trước commit. Sau đó gửi event qua Kafka/HTTP từ một boundary độc lập.

## 11. Giữ PostgreSQL thật khi bug nằm ở transaction/SQL

Một HashMap hoặc H2 in-memory có thể khác PostgreSQL ở:

- Isolation levels, `SELECT ... FOR UPDATE`, advisory locks.
- Unique/partial indexes, `ON CONFLICT` và constraint timing.
- Transaction snapshot, visibility giữa connections.
- Row-level locking, deadlock detection, serialization failures.
- Timestamp types/precision và `now()` semantics.
- Outbox poller sử dụng `SKIP LOCKED` hoặc batch update.

Nếu bug gốc xuất hiện khi hai transactions tranh unique constraint, **không thay PostgreSQL bằng mock repository**. Một reproducer đúng có thể dùng PostgreSQLContainer và chỉ giữ bảng/index/queries tối thiểu, nhưng migrations phải tương thích với production schema relevant.

### Một SQL oracle đi qua connection độc lập

```sql
SELECT COUNT(*)
FROM notification_jobs
WHERE tenant_id = :tenant_id
  AND event_id = :event_id;

SELECT COUNT(*)
FROM processed_events
WHERE consumer_name = :consumer_name
  AND event_id = :event_id;
```

Hai câu query chỉ chứng minh final durable state ở thời điểm query. Nếu bug là INSERT rồi rollback, cần thêm audit/instrumentation để quan sát attempt; nếu bug gửi HTTP trước rollback, phải giữ HTTP request journal.

## 12. Giữ broker thật nếu lỗi phụ thuộc delivery và offset

Một mock `KafkaTemplate` hoặc lời gọi trực tiếp `listener.onMessage(record)` có thể kiểm tra logic trong listener, nhưng không tái hiện đầy đủ:

- Consumer group/partition assignment.
- Offset commit và redelivery sau restart/failure.
- Serializer/deserializer, headers và schema.
- Partition ordering, retry topics/DLT.
- Transaction boundary giữa listener, DB và broker.
- Background scheduling và consumer lifecycle.

Vì vậy, để test lỗi **at-least-once delivery và idempotency**, giữ Kafka thật qua Testcontainers (hoặc RabbitMQ thật nếu hệ thống dùng RabbitMQ). Không bắt buộc giữ **toàn bộ** broker cluster production nếu một partition và một consumer đủ tạo lỗi; nhưng phải giữ những semantics có liên quan.

### Hai cách kích hoạt duplicate cần phân biệt

1. **Gửi hai records với cùng logical event ID:** dễ kiểm thử idempotency dựa trên `eventId`, nhưng **không chứng minh** consumer đã bị Kafka redelivery do offset/ack failure.
2. **Gửi một record rồi cố ý gây failure trước offset commit:** gần hơn với cơ chế redelivery thực, cần fault injection và xác nhận listener đã chạy/offset chưa commit.

Nếu bug report nói “duplicate khi broker redelivery”, reproducer chỉ publish hai records khác nhau cùng ID có thể hữu ích để khoanh vùng policy, nhưng cần **test thứ hai** giữ redelivery/offset boundary nếu đang muốn xác nhận nguyên nhân production.

## 13. Không nhầm “same event twice” với “same logical effect twice”

| Quan sát | Có thể hợp lệ? | Oracle phù hợp |
| --- | --- | --- |
| Kafka listener nhận cùng event hai lần | Có, với at-least-once | Đếm deliveries để xác nhận thử nghiệm |
| DB ghi hai `processed_events` cùng key | Thường không, tùy schema | Unique key/count theo eventId |
| Một business notification được tạo hai lần | Thường không nếu contract idempotent | Durable job/provider outcome |
| HTTP client gửi lại request sau timeout | Có thể được phép | Kiểm tra idempotency key và business effect |
| Một `EnrollmentRejected` audit event xuất hiện | Có thể hợp lệ | Không assert mọi message = 0 |

Không cố giảm test bằng cách bỏ tất cả headers/idempotency key của event: nếu policy dedup dựa trên chúng, bạn đang thay đổi input semantics và có thể sinh lỗi khác.

## 14. Chọn Testcontainers theo nguyên nhân, không theo kiến trúc toàn hệ thống

Một reproducible integration slice có thể chỉ cần:

```text
JUnit Jupiter
  + SpringBootTest / minimal Spring context
  + PostgreSQLContainer
  + Kafka container
  + WireMockServer

No external catalog
No object storage
No production scheduler running every minute
One test namespace / topic / group / database fixture
```

**Giảm container cần thiết**, nhưng phải xác nhận:

- Application/DataSource thực sự trỏ vào PostgreSQLContainer, không phải H2.
- Kafka listener nhận từ topic namespace đã cấu hình **trước khi Spring context được tạo**.
- WireMock request journal là server mà HTTP gateway thật đang gọi.
- Resource lifecycle không kết thúc trước background worker.
- Testcontainers image được pin theo chính sách dự án và sẵn có tại CI/local.
- Các classes khác không dùng chung topic/group hoặc reset WireMock/Redis khi test đang chạy.

Một container dùng chung suite có thể nhanh hơn container-per-method; cô lập bằng unique schema/topic IDs có thể đủ. Ngược lại, fault test restart broker cần container riêng để không phá các tests khác.

## 15. Spring TestContext: thu nhỏ cấu hình nhưng không đổi đường dây

Có ba lựa chọn thường gặp:

| Cách | Giữ được | Rủi ro |
| --- | --- | --- |
| `@SpringBootTest` đầy đủ | Wiring thật, proxies, listeners, transactions | Startup chậm, nhiều bean ngoài scope |
| Import configuration chọn lọc | Các service/adapter/transaction manager cần thiết | Vô tình thiếu AOP/security/retry configuration |
| Unit/component test với mocks | Logic nhanh, dễ cô lập | Có thể loại bỏ boundary sinh lỗi |

Nếu bug liên quan `@Transactional`, `@Retryable`, `@Async`, validation hoặc Spring AOP, gọi `new Service(...)` trực tiếp có thể bỏ proxies và làm lỗi biến mất. Đừng cắt Spring context trước khi biết nó có tham gia failure signature không.

### Cẩn thận khi thay bean trong test

`@MockBean`, `@MockitoBean` hoặc test configuration có thể được dùng tùy Spring Boot/Spring Framework version; không mặc định API có sẵn ở mọi version. Nếu mock một bean gateway nhưng code dùng HTTP client khác (hoặc gọi qua một bean khác), verify mock có thể xanh giả. Với lỗi outbound HTTP, dùng WireMock/recording boundary và positive control sẽ gần production hơn.

### TestContext cache

Spring cache `ApplicationContext` theo configuration; nếu một class đổi test properties/topic/container endpoint trong khi context được reuse, listeners có thể đọc topic cũ. Namespace phải tương thích **context lifetime**. `@DirtiesContext` có thể tránh reuse sai nhưng tăng chi phí; không dùng như chữa trị chung cho fixture collisions.

## 16. Ví dụ: một reproducer giữ HTTP và PostgreSQL boundary

Giả sử bug gốc: hai HTTP requests đồng thời ghi danh cùng learner/course tạo **hai enrollment rows** do check-then-insert không an toàn. Không cần Kafka nếu message không tham gia vào invariant bị lỗi; chỉ cần API server thật, service, PostgreSQL và hai requests.

Bố cục:

```mermaid
flowchart LR
    TEST["JUnit: 2 HTTP clients + barrier"]
    TEST --> API["Spring Boot random port"]
    API --> SERVICE["EnrollmentService + Tx proxy"]
    SERVICE --> DB[("PostgreSQLContainer")]
    DB --> ASSERT["Query after commit"]
```

Khung JUnit/Spring Boot (các types/repositories/fixture helpers thuộc ứng dụng minh họa):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Future;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ConcurrentEnrollmentReproIT {

    @Autowired TestRestTemplate http;
    @Autowired EnrollmentFixture fixture;
    @Autowired EnrollmentRepository repository;

    @Test
    void concurrentEnrollmentsMustNotCreateTwoRows() throws Exception {
        String token = UUID.randomUUID().toString();
        String studentId = "student-" + token;
        String courseId = "course-" + token;

        // Fixture helper phải commit trước khi server threads truy cập.
        fixture.createCommittedStudentAndCourse(studentId, courseId);

        var start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            java.util.concurrent.Callable<ResponseEntity<String>> call = () -> {
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start gate timeout");
                }
                var body = java.util.Map.of(
                        "studentId", studentId,
                        "courseId", courseId);
                return http.postForEntity(
                        "/enrollments", body, String.class);
            };

            Future<ResponseEntity<String>> one = pool.submit(call);
            Future<ResponseEntity<String>> two = pool.submit(call);
            start.countDown();

            // Test yêu cầu outcomes theo contract (success/conflict/
            // idempotent response), không nhất thiết hai HTTP 201.
            ResponseEntity<String> r1 = one.get(15, TimeUnit.SECONDS);
            ResponseEntity<String> r2 = two.get(15, TimeUnit.SECONDS);

            assertNotNull(r1.getStatusCode());
            assertNotNull(r2.getStatusCode());
        } finally {
            pool.shutdownNow();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Executor did not stop");
            }
        }

        // Query sau khi requests/transactions đã hoàn tất; helper
        // phải dùng một transaction/connection độc lập.
        assertEquals(1L,
                repository.countCommittedByStudentAndCourse(
                        studentId, courseId));
    }
}
```

**Đây là ví dụ khung Java 17+ cần điều chỉnh theo dự án.** `EnrollmentFixture`, `EnrollmentRepository` và endpoint không thuộc JUnit/Spring mặc định. Test thực tế cần cung cấp PostgreSQL/Testcontainers wiring, thông tin xác thực HTTP nếu có security, timeouts của HTTP client và cleanup fixture riêng. `finally` giải phóng executor ngay cả khi Future/response assertion thất bại; xem thêm lưu ý ở phần tiếp theo.

**Giới hạn quan trọng:** start gate chỉ làm hai requests khởi phát gần nhau; không buộc cả hai cùng đọc “không có enrollment” trước khi insert. Nếu bug hiếm, thêm một test seam/barrier **tại điểm check-then-insert** và giữ transaction/DB thật. Đừng xem một lần pass là chứng minh đã sửa race.

## 17. Java 17: quản lý executor và timeout rõ ràng

Khi dùng Java 17, quản lý executor bằng `finally` thay vì `try-with-resources`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

ExecutorService pool = Executors.newFixedThreadPool(2);
try {
    // Submit two concurrent HTTP calls, release start latch,
    // wait on Future.get(timeout) and assert the DB invariant.
} finally {
    pool.shutdownNow();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        // Báo lỗi resource teardown, không để leaked thread
        // tiếp tục mutate fixture của test khác.
        throw new IllegalStateException("Executor did not stop");
    }
}
```

Đây chỉ là đoạn quản lý lifecycle; trong code thực, một exception từ teardown có thể che exception assertion ban đầu. Nên lưu/suppress cleanup failure thích hợp hoặc dùng test extension có cơ chế aggregate failures. Đồng thời, `shutdownNow` không bảo đảm ngắt được blocked socket/DB operation; HTTP client timeouts phải được cấu hình ở transport và background work cần được dừng đúng.

Không sử dụng `Thread.sleep(200)` để “tạo overlap”. Đo business invariant ở DB sau commit, và điều khiển interleaving nếu muốn reproduction xác định.

## 18. Tiêu chí “không được cắt” đối với API và transaction

Có những điều kiện làm việc gọi thẳng service **không còn tương đương**:

- **Security filter/tenant context:** bug chỉ xuất hiện khi principal thiếu quyền hoặc tenant từ HTTP token được truyền qua filters.
- **Serialization/validation:** JSON mapping, null/default values và validation annotations tạo input khác với Java object tự dựng.
- **Transaction proxy:** controller gọi service qua Spring-managed bean, còn test dùng `new Service` bỏ `@Transactional`.
- **Request scope:** correlation/tenant context có lifecycle theo HTTP request và thread.
- **Transport timeout/retry:** HTTP client xử lý socket khác lời gọi method.
- **Commit visibility:** HTTP thread và JUnit thread có transaction khác nhau, trong khi test gọi service trực tiếp có thể chung transaction.
- **Error mapping:** API trả 409/422 qua exception handler, nhưng service call chỉ throw exception.

Do đó nếu failure signature liên quan response code, security, transaction hoặc HTTP serialization, giữ API boundary thật bằng `TestRestTemplate`, `WebTestClient` hoặc client phù hợp với stack. Nếu bug chỉ ở repository SQL, có thể giảm đến data access integration test trên PostgreSQL mà không cần HTTP server.

## 19. Ví dụ: tái hiện lỗi Kafka consumer idempotency mà không cần toàn bộ API

Giả sử lỗi đã được khoanh vào `EnrollmentCreatedConsumer`: khi nhận cùng `eventId` lần thứ hai, consumer vẫn tạo thêm một notification job. Một reproducer có thể giảm toàn workflow xuống:

- PostgreSQL thật với các bảng `notification_jobs` và `processed_events`.
- Kafka thật với topic và consumer group riêng.
- Spring listener/transaction service/serializer thật.
- Một event payload hợp lệ được gửi hai lần.
- Oracle ở DB sau commit.

```mermaid
sequenceDiagram
    participant T as JUnit
    participant K as KafkaContainer topic riêng
    participant C as Spring Kafka listener
    participant DB as PostgreSQLContainer

    T->>DB: Insert fixture và COMMIT
    T->>K: Send eventId=E
    K->>C: Deliver E
    C->>DB: Commit first logical effect
    T->>DB: Await first completion
    T->>K: Send same logical eventId=E again
    K->>C: Deliver E again
    C->>DB: Dedup check + transaction
    T->>DB: Await second processing boundary
    T->>DB: Assert jobs count(E) = 1
```

**Điều kiện bắt buộc:** sau lần gửi thứ hai phải có **bằng chứng consumer đã xử lý hoặc đã từ chối E**, không phải query count=1 ngay sau publish rồi test xanh. Có thể có một bảng audit `consumer_attempts` trong test fixture, metric/latch test hook hoặc observer offset/watermark đáng tin.

### Khung test dùng KafkaTemplate và PostgreSQL

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.core.KafkaTemplate;

@SpringBootTest
class DuplicateEventReproIT {

    @Autowired KafkaTemplate<String, EnrollmentCreated> events;
    @Autowired CommittedFixture fixture;
    @Autowired NotificationJobQueries jobs;
    @Autowired ConsumerAttemptProbe attempts;
    @Autowired TestTopicSettings topics;

    @Test
    void replayMustNotCreateSecondNotificationJob() throws Exception {
        String operationId = UUID.randomUUID().toString();
        String eventId = UUID.randomUUID().toString();
        String topic = topics.enrollmentCreated();

        fixture.createCommittedEnrollment(operationId);

        var event = new EnrollmentCreated(eventId, operationId);

        events.send(topic, eventId, event).get(10, TimeUnit.SECONDS);

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                assertEquals(1L, jobs.countCommittedByEventId(eventId));
                assertTrue(attempts.countFor(eventId) >= 1L);
            });

        events.send(topic, eventId, event).get(10, TimeUnit.SECONDS);

        // Quan sát *processing attempt thứ hai* được commit hoặc
        // được probe ghi nhận sau listener chạy, không chỉ poll DB.
        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() ->
                assertTrue(attempts.countFor(eventId) >= 2L));

        assertEquals(1L, jobs.countCommittedByEventId(eventId));
    }
}
```

**Đây là khung minh họa, không phải file có thể chạy độc lập.** `EnrollmentCreated`, `CommittedFixture`, `NotificationJobQueries`, `ConsumerAttemptProbe` và `TestTopicSettings` là các thành phần phải được ứng dụng/test-support định nghĩa. Probe nên ghi nhận attempts **sau khi listener đi vào code path mục tiêu** và có khả năng quan sát xuyên thread; đếm in-memory trên một listener khác trong Spring context khác có thể sai.

Lệnh `KafkaTemplate.send(...).get()` chỉ cho biết kết quả gửi theo acknowledgment của producer, **không** đợi consumer commit DB. Hai records cùng logical ID hữu ích để kiểm tra dedup policy, nhưng chưa tái hiện chính xác cơ chế Kafka *redelivery một record do offset chưa commit*. Nếu root cause cần điều này, hãy giữ lại test restart/nack/commit-offset phù hợp.

## 20. Tạo redelivery có chủ đích mà không dựa vào ngủ ngẫu nhiên

Đối với bug chỉ xuất hiện khi consumer xử lý một record rồi crash trước offset commit:

1. Tạo topic và consumer group có ownership riêng; xác nhận listener assigned.
2. Publish **một** event hợp lệ có `eventId` riêng.
3. Chặn/tiêm lỗi sau một side effect tại điểm đã chọn, nhưng trước bước offset commit dự kiến.
4. Đợi consumer failure/rebalance/restart **theo trạng thái hoặc event cụ thể**.
5. Cho cùng record được giao lại theo semantics của listener/ack/retry config đang kiểm thử.
6. Chứng minh đã có hai consumer attempts đối với **cùng topic/partition/offset hoặc eventId**, tùy cơ chế redelivery.
7. Kiểm tra committed DB/external effect vẫn tuân thủ invariant.
8. Gỡ fault, chờ quiescence và cleanup đúng namespace.

Không được giả định mọi Spring Kafka listener đều commit offset ở cùng thời điểm: ack mode, transaction manager, error handler và retry topic cấu hình khác nhau. Test phải ghi lại chính các config ấy.

### Lưu lại failure signature đúng loại

```text
EXPECTED REPRO SIGNATURE:
  Kafka record topic/partition/offset = X/Y/Z
  delivery attempt >= 2 for same record
  logical eventId = E
  notification job count(E) = 2  <-- bug

NOT EQUIVALENT:
  Two *different* event IDs published
  Consumer never received first event
  Kafka broker unavailable
  Test fixture not committed
```

**Chỉ giảm thử nghiệm theo nguyên nhân đang chứng minh.** Nếu hai delivery attempts sinh từ việc gửi hai records khác nhau, báo cáo phải gọi đó là “idempotency under duplicate logical inputs”, không khẳng định đã tái hiện offset redelivery.

## 21. Giữ HTTP dependency thật ở mức transport nhưng không gọi nhà cung cấp thật

Khi bug liên quan ngoại vi (payment, notification, catalog), thường nên giữ **HTTP client production adapter** và thay server bằng WireMock:

```text
Service thật -> RestClient / WebClient / Feign thật
             -> HTTP socket
             -> WireMockServer
             -> request journal + stub responses
```

Có thể cắt bỏ authentication server hoặc payment provider thật vì không cần thanh toán/gửi email thật. Nhưng đừng thay HTTP client bằng Mockito nếu failure signature là retry, timeout, header propagation hoặc serialization.

### Ví dụ verify request count

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

void verifyOneLogicalNotification(
        com.github.tomakehurst.wiremock.WireMockServer mailStub,
        String operationId) {

    mailStub.verify(1,
        postRequestedFor(urlEqualTo("/notifications"))
            .withHeader("X-Operation-Id", equalTo(operationId)));
}
```

Số physical HTTP POST = 1 chỉ đúng nếu contract **cấm retry attempts**. Nếu client được phép retry với cùng idempotency key, một notification business effect có thể có hơn một HTTP attempt. Khi ấy dùng provider sandbox/audit hoặc stub có idempotency semantics để kiểm tra **logical effect**, và đo attempts riêng.

### Positive control

Nếu WireMock journal ghi 0 requests, không kết luận “không gọi notification” cho đến khi xác minh app thật sự trỏ tới `mailStub.baseUrl()`. Một positive scenario qua cùng application gateway chứng minh transport observer hoạt động.

## 22. Fault injection: giữ đúng pha gây lỗi

Có nhiều điểm tiêm lỗi tương tự về kết quả HTTP 500 nhưng khác về nguyên nhân:

| Fault | Pha lỗi | Hệ quả cần giữ |
| --- | --- | --- |
| Repository throw trước INSERT | Trước DB write | Không có DB attempt hoặc commit |
| Throw sau INSERT trước commit | Trong transaction | Row có thể rollback |
| HTTP timeout sau server đã nhận request | Network/read | External effect có thể đã xảy ra |
| Kafka producer fails trước ack | Publish | Không biết broker đã nhận record hay chưa |
| Consumer throws trước DB commit | Consume transaction | DB rollback, offset semantics tùy config |
| Consumer crashes sau DB commit trước offset commit | Cross-boundary | Có thể redeliver và duplicate effect |
| Broker down/rebalance | Infrastructure | Liveness/retry, cần broker thật |
| Storage write rồi error | File/object | Phải kiểm tra effect và compensation |

Thu gọn test bằng cách thay **“consumer crash sau DB commit”** thành **“service throw trước transaction”** thay đổi hoàn toàn mốc commit; đó không còn là reproducer tương đương.

### Đặt fault ở seam được test sở hữu

Có thể dùng test-only latch, adapter wrapper, Toxiproxy hoặc WireMock fault. Không chặn bằng `synchronized` trên resource mà worker cần giữ lock dẫn đến deadlock do test tự tạo. Đặt timeout hữu hạn cho barrier và luôn release trong `finally`.

## 23. Thu gọn không có nghĩa bỏ hết xử lý bất đồng bộ

Một test nhỏ vẫn có thể cần JUnit chờ producer/consumer hoàn tất. Sai lầm phổ biến:

```java
// Yếu: assert quá sớm sau publish/HTTP 202.
publishEvent(event);
assertEquals(0L, repository.countByEventId(eventId));
```

Một cách thích hợp nếu hệ thống có terminal status:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

await().atMost(Duration.ofSeconds(10))
       .untilAsserted(() ->
           assertEquals("PROCESSED",
               jobRepository.findStatusByEventId(eventId)));

assertEquals(1L,
    notificationJobs.countCommittedByEventId(eventId));
```

**Giới hạn:** `PROCESSED` chỉ là completion evidence nếu trạng thái được commit **sau** những side effects liên quan và không còn retry bất đồng bộ. Nếu status được cập nhật trước khi dispatch HTTP, nó không đủ.

### Negative assertion phải có ranh giới quan sát

`await().untilAsserted(count==0)` có thể pass ngay thời điểm đầu. Nếu lỗi là “không được có event”, cần chờ upstream operation/outbox/retry đạt terminal hoặc watermark, rồi kiểm tra DB/broker/journal đúng scope. Quan sát “không có trong 500 ms” chỉ có giá trị trong cửa sổ đó, không chứng minh không bao giờ publish.

Giữ đúng completion boundary là một phần của **tính trung thực**, không phải “phần phụ” có thể bỏ vì test nhỏ.

## 24. Virtual time và thời gian thật: tối thiểu hóa thời lượng mà không đổi semantics

Có thể giảm 15 phút business expiry xuống vài microseconds **nếu policy dùng Clock inject được**. Nhưng:

- `Clock.fixed`/`MutableClock` không làm PostgreSQL `now()` thay đổi.
- Kafka retention, RabbitMQ TTL, Redis TTL và HTTP socket timeout vẫn chạy theo timer ngoài.
- Reactor `VirtualTimeScheduler` chỉ điều khiển các operators/schedulers thuộc phạm vi ảo hóa.
- JUnit/Awaitility timeout cho network/worker vẫn dựa trên elapsed real time.
- Spring `@Scheduled` không tự trigger khi bạn advance một app Clock bean, trừ khi scheduler được điều khiển đúng cách.

Khi muốn thu nhỏ test timeout/retry:

1. Xác định timer nào thuộc application policy có thể điều khiển ảo.
2. Xác định timer nào thuộc DB/broker/HTTP client thật.
3. Nếu dùng test config rút ngắn TTL/backoff ở dependency, **ghi nhận đây là config đã được thay** và xác minh invariant không phụ thuộc đúng giá trị production.
4. Không giảm timeout đến sát latency CI khiến test flaky do scheduler load.
5. Nếu root cause là production backoff ordering/timeout budget, giữ nguyên giá trị logic liên quan hoặc một tỉ lệ tương đương được chứng minh.

“Test chạy nhanh” không có giá trị nếu vì fake time đã làm mất retry/timing gây lỗi.

## 25. Thu gọn concurrency từ 20 requests xuống hai requests

Đối với lỗi race “hai enrollment rows cho một business key”, 20 requests không nhất thiết cần thiết. Nếu hai transactions đủ tạo một conflict, giữ hai requests và điều khiển overlap:

```mermaid
sequenceDiagram
    participant T as JUnit gate
    participant A as Request A
    participant B as Request B
    participant DB as PostgreSQL

    T->>A: Release
    T->>B: Release
    A->>DB: SELECT no enrollment
    B->>DB: SELECT no enrollment
    A->>DB: INSERT + COMMIT
    B->>DB: INSERT/UPDATE competing
    DB-->>T: Final committed rows
```

### Hai oracle khác nhau

- **Business invariant:** số enrollment đã commit cho `(tenant, student, course)` tối đa 1.
- **Overlap evidence:** A và B thực sự đã ở cùng vùng check-then-act hoặc cùng lock/transaction window.

Nếu không có overlap evidence, test có thể pass khi A kết thúc trước B, nên chưa chứng minh xử lý cạnh tranh đúng. Nếu code có unique index, DB sẽ từ chối duplicate; test còn nên kiểm tra API responses/idempotency/error mapping theo contract, không chỉ row count.

### Đừng cố tạo concurrency bằng Thread.sleep

`Thread.sleep(50)` giữa hai requests phụ thuộc CPU/CI load, thường khó tái hiện. Start latch/barrier giúp tăng overlap, nhưng để bảo đảm cả hai cùng qua read-before-write cần seam tại boundary hoặc điều phối database phù hợp. Dùng timeout để tránh test deadlock.

## 26. Cô lập reproducer khỏi những bài test khác

Một reproducer tối thiểu không nên có side effects tới shared fixtures. Cấp namespace riêng:

```text
testRunId = it-<uuid>
PostgreSQL schema or tenant IDs = unique per test
Kafka topic = it.enrollment.<uuid>
Kafka group = it.consumer.<uuid>
Rabbit queue = it.notifications.<uuid>
Redis prefix = it:<uuid>:
Filesystem root = @TempDir / <uuid>
WireMockServer = dynamicPort, owned by test/context
```

Tùy scope, có thể không cần tất cả. Điều quan trọng là **những resource còn lại** phải thuộc một owner và được cleanup chính xác.

Không sử dụng `TRUNCATE CASCADE`, `redis FLUSHDB`, Kafka topic delete hoặc WireMock `resetAll()` trên tài nguyên dùng chung với tests khác. Nếu test cần destructive migration, broker restart hoặc network partition, dùng container/proxy riêng.

### Cleanup sau async work

Cleanup chỉ sau khi:

1. HTTP request/transaction đã hoàn tất.
2. Listener/worker đã đến terminal hoặc được dừng an toàn.
3. Oracle đã quan sát trạng thái cuối.
4. Consumers/subscriptions thuộc owner được đóng.
5. File streams/connections được release.

Xóa topic/row khi worker còn retry có thể tạo **lỗi mới do test harness**, làm mất khả năng tái hiện bug gốc.

## 27. Ma trận quyết định: thành phần nào giữ, thành phần nào có thể thay?

| Thành phần | Nếu cơ chế lỗi phụ thuộc nó | Nếu chỉ là đầu vào/ngoại vi không liên quan |
| --- | --- | --- |
| HTTP API | Giữ server + HTTP client thật | Có thể gọi service/consumer trực tiếp |
| Spring AOP/transactions | Giữ Spring-managed beans/proxies | Có thể giảm context khi logic thuần |
| PostgreSQL | Giữ engine, schema, isolation/constraint | Có thể dùng fake repo cho policy test |
| Kafka/RabbitMQ | Giữ khi redelivery/offset/ack/routing quan trọng | Có thể gửi event trực tiếp để isolate handler, nhưng đổi scope |
| Redis/cache | Giữ nếu key/TTL/eviction là nguyên nhân | Có thể bỏ nếu cache không ảnh hưởng bug |
| WireMock/HTTP transport | Giữ nếu retry/timeout/header/serialization quan trọng | Mock adapter nếu external call chỉ là input |
| Cron scheduler | Giữ nếu trigger/misfire là bug | Manual trigger service nếu chỉ kiểm tra business cleanup |
| Object storage | Giữ nếu upload/presigned URL là bug | Fake storage nếu không liên quan |
| Concurrency | Giữ overlap/interleaving gây race | Chạy một thread nếu lỗi hoàn toàn tuần tự |
| Full dataset | Chỉ giữ rows tạo điều kiện | Thu còn fixture tối thiểu thỏa constraints |

Đánh giá luôn dựa trên **failure signature**. Một service có thể “không liên quan đến logic” nhưng lại giữ transaction mở thêm 300 ms khiến race lộ ra; bỏ nó có thể làm mất điều kiện timing. Lúc này thử thay bằng một delay/test seam có kiểm soát, rồi kiểm tra có còn cùng bug cơ chế không, thay vì giữ cả một external service chỉ để chờ.

## 28. Dùng đối chứng A/B để kiểm tra bước cắt là hợp lệ

Khi muốn bỏ dependency X:

1. Chạy baseline với X, ghi signature và state.
2. Thay X bằng test double hoặc bỏ hẳn.
3. Chạy candidate **cùng trigger, seed, business IDs theo strategy tương đương**.
4. So sánh failure type, business invariant, transaction timing và boundary evidence.
5. Nếu candidate vẫn fail cùng cách, X có thể không cần cho reproducer hiện tại.
6. Nếu không còn fail, chưa chắc X chứa bug; có thể khác latency/wiring/lifecycle. Tiếp tục đối chứng hoặc phục hồi X.

### Phân loại kết quả thay vì nhị phân

| Kết quả candidate | Ý nghĩa |
| --- | --- |
| `SAME_FAILURE` | Có thể chấp nhận reduction sau đủ lần kiểm chứng |
| `DIFFERENT_FAILURE` | Candidate sai precondition hoặc gây lỗi mới |
| `PASS_STABLE` | Có thể đã cắt nguyên nhân hoặc loại điều kiện kích hoạt |
| `PASS_INTERMITTENT` | Chưa đủ dữ liệu; có thể là race khó lộ |
| `INFRA_FAILURE` | Không có bằng chứng về bug gốc |
| `INCOMPLETE_OBSERVATION` | Probe/barrier không hoạt động; không kết luận |

Nên lưu changelog quá trình reduce:

```text
Candidate C0: 5 services + DB + Kafka, 2 notifications => SAME_FAILURE
C1: remove object storage => SAME_FAILURE
C2: remove catalog HTTP => SAME_FAILURE
C3: remove outbox publisher, publish direct => SAME_FAILURE
C4: replace Kafka with mock => PASS_STABLE; restore broker
C5: drop dedup constraint => DIFFERENT_FAILURE; restore constraint
Result: Kafka listener + PostgreSQL + notification WireMock
```

Kết luận cần nêu rõ “reproducer này chứng minh consumer idempotency”, không tự khẳng định “outbox publisher hoàn toàn đúng” chỉ vì đã cắt publisher khỏi test.

## 29. Chạy được local và CI bằng một execution contract

Một bài test tối thiểu chỉ hữu ích nếu người khác có thể chạy lại cùng conditions. Lưu:

```yaml
reproducer:
  name: "DuplicateNotificationReproIT"
  targetFailure: "duplicate logical notification for same eventId"
  gradleTask: ":backend:integrationTest"
  selector: "com.example.it.DuplicateNotificationReproIT"
  sourceCommit: "<commit-sha>"
  javaRuntime: "21"
  springProfile: "integration"
  parallelism:
    junit: "disabled for this deterministic reproducer"
    gradleForks: 1
  dependencies:
    postgres: "<pinned image reference>"
    kafka: "<pinned image reference>"
    wireMock: "test owned dynamic port"
  fixture:
    namespace: "generated per run"
    seed: 41852
    requiresCommittedData: true
  observation:
    - "two consumer attempts for eventId"
    - "one committed notification job expected"
  artifacts:
    - "JUnit XML"
    - "eventId + topic/offset evidence"
    - "PostgreSQL rows"
    - "WireMock journal"
```

Thông số trên chỉ là template; task, test class và container refs cần được lấy từ dự án thật. Đừng lưu secrets hoặc dữ liệu cá nhân trong execution contract.

### Ví dụ chạy một class

Linux/macOS:

```bash
./gradlew :backend:integrationTest \
  --tests 'com.example.it.DuplicateNotificationReproIT' \
  --stacktrace
```

Windows PowerShell:

```powershell
.\gradlew.bat :backend:integrationTest --tests "com.example.it.DuplicateNotificationReproIT" --stacktrace
```

Đây là lệnh **minh họa**, không được chạy trong bước soạn bài. Đảm bảo task đúng và JUnit XML thực sự có test được thực thi; Gradle exit 0 với 0 tests không phải bằng chứng reproducible regression.

## 30. Từ reproducer đến regression test bảo trì được

Sau khi bug được sửa:

1. Giữ business invariant và boundary cần thiết làm test dài hạn.
2. Loại bỏ fault injection **chỉ dùng để cưỡng ép bug** nếu nó không còn có ý nghĩa regression; hoặc giữ nó với tên rõ “recovery after offset commit failure” nếu đây là requirement.
3. Giảm sleeps/ngưỡng sát nhau; dùng barrier/terminal markers.
4. Tạo namespace riêng và idempotent cleanup.
5. Kiểm tra baseline xanh trên code đã sửa, đỏ trên code cũ nếu có thể thử an toàn (*mutation/bug repro validation*).
6. Chạy nhiều lần với JUnit method/class parallelism phù hợp để kiểm tra flaky.
7. Gắn tên test với invariant, không gắn tên theo ticket hoặc triệu chứng khó hiểu.
8. Thu artifact khi fail: correlation IDs, DB state, broker offsets và request journal.
9. Đặt test vào đúng layer/task; đừng dồn mọi reproducer vào một full end-to-end suite nếu slice đủ chứng minh.
10. Ghi lại lý do giữ từng dependency trong comment ngắn hoặc tài liệu test; tránh người bảo trì sau “đơn giản hóa” làm mất boundary.

### Kế hoạch bảo trì khi bug chưa tái hiện được

Nếu bug chỉ xuất hiện trên CI, không nên merge một reproducer **luôn pass** rồi tuyên bố regression đã được thêm. Có thể giữ một diagnostic test tạm thời ở task/profile riêng, với owner, thời hạn xử lý và evidence requirements. Không quarantine vô thời hạn hoặc bỏ hẳn CI evidence.

## 31. Bài thực hành: thu nhỏ lỗi duplicate notification

### Bối cảnh

Một bài end-to-end có sáu services, PostgreSQL, Redis, Kafka, WireMock và object storage. Failure signature: một `EnrollmentCreated` event được retry làm `notification_jobs` có hai rows cùng `eventId`. CI chạy cả shard và fail 1/10 lần.

### Nhiệm vụ thực hành

1. Chụp CI execution record: commit, Gradle task, JUnit selection, JDK, Spring profile, images, retry policy và parallel settings.
2. Ghi failure signature bao gồm event ID, DB row count, HTTP journal count và trạng thái consumer.
3. Vẽ đồ thị API → DB/outbox → Kafka → consumer → notification DB/HTTP.
4. Đặt hai giả thuyết: lỗi từ producer publish trùng và lỗi từ consumer idempotency.
5. Giảm fixture xuống một tenant, một student, một course và một logical event ID; commit.
6. Bỏ object storage rồi đối chiếu same failure.
7. Bỏ catalog HTTP bằng fixture pre-seeded rồi đối chiếu.
8. Thử publish trực tiếp vào Kafka để isolate consumer. Nếu signature còn, ghi rõ điều đó **không chứng minh producer đúng**.
9. Thử dùng Kafka broker thật với một record được redeliver do fault; so sánh với trường hợp gửi hai records cùng logical ID.
10. Giữ PostgreSQL schema/unique constraints và transaction manager thực.
11. Nếu HTTP side effect là oracle, cấu hình WireMock qua gateway thật và positive control.
12. Đợi hai consumer attempts hoặc terminal marker trước khi query final state.
13. Thu nhỏ số concurrent requests/partitions đến mức thấp nhất vẫn gây lỗi.
14. Chạy baseline và candidates nhiều lần; ghi `SAME_FAILURE`/`DIFFERENT_FAILURE`/`PASS`.
15. Cấp namespace riêng cho DB/topic/group/HTTP journal; chứng minh chạy cùng suite không nhiễu.
16. Sau sửa bug, biến candidate cuối thành regression test và kiểm tra độ ổn định trong CI.

### Given–When–Then

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Baseline CI | Full workflow | Kafka replay | Reproduce đúng duplicate notification signature |
| Không có object storage | Cùng business event | Replay | Signature không đổi nếu storage không liên quan |
| Không có catalog HTTP | Fixture course đã commit | Replay | Cùng lỗi nếu catalog chỉ cấp input |
| Thay Kafka thành mock | Không có broker/offset | Gọi listener trực tiếp | Không được khẳng định redelivery đã kiểm thử |
| PostgreSQL thật | Constraint/dedup schema | Hai deliveries | Business effect <= 1 sau fix |
| Kafka thật | Record được listener nhận hai lần | Commit/redelivery | Chứng minh cùng event ID và boundary |
| WireMock | App gateway trỏ stub | Processing event | Request journal phản ánh outbound attempts |
| Worker chưa hoàn tất | Probe count chưa tăng lần hai | Query DB | Không kết luận quá sớm |
| Fixture chưa commit | Consumer đọc | Probe setup | Fail setup/transaction visibility |
| Chạy cùng suite | Test namespace riêng | Parallel execution | Không ảnh hưởng DB/topic của test khác |
| Cleanup A | Namespace B vẫn hoạt động | Xóa A | B không bị xóa nhầm |
| Code fix | Reproducer tối thiểu | Chạy nhiều lần | Invariant đúng và test ổn định |

### Câu hỏi tự đánh giá

1. Thế nào là một **minimal faithful integration reproducer**?
2. Vì sao thay Kafka bằng mock có thể làm mất bug idempotency do redelivery?
3. Failure signature khác assertion cuối cùng như thế nào?
4. Vì sao phải chụp CI logs và commit trước khi cắt test?
5. Nếu bỏ catalog HTTP làm lỗi biến mất, có thể kết luận catalog chứa bug ngay không?
6. Vì sao test Kafka cần chứng minh consumer đã xử lý event lần hai trước khi assert DB count?
7. Gửi hai records cùng event ID có tương đương broker redeliver cùng record không?
8. Khi nào có thể bỏ HTTP API khỏi test mà vẫn giữ nguyên lỗi?
9. Vì sao `@Transactional` test fixture có thể không nhìn thấy từ worker thread?
10. Với race check-then-insert, start latch có bảo đảm interleaving tại SQL boundary không?
11. Nếu dùng PostgreSQL trong production, đổi H2 có thể làm mất những semantics gì?
12. Vì sao `Clock.fixed` không tua được Kafka retention/Redis TTL?
13. Khi nào một WireMock request journal mạnh hơn Mockito mock?
14. Làm sao phân biệt false negative do wrong observer topic với việc không publish?
15. Khi cắt một component gây `Connection refused`, đó có phải same failure không?
16. Một reproducer chỉ fail 1/20 lần nên được đánh giá reduction bằng cách nào?
17. Bài test nhỏ nhất về số dòng có luôn là tốt nhất không?
18. Cần lưu metadata nào để local và CI chạy cùng reproducer?
19. Khi nào nên giữ fault injection trong regression test lâu dài?
20. Vì sao cần kiểm tra kết quả sau commit từ connection/transaction khác?
21. Tại sao cleanup khi consumer còn retry có thể tạo lỗi giả?
22. Làm sao biến reproducer thành tài sản bảo trì thay vì một script tạm không ai hiểu?

## 32. Checklist trước khi chấp nhận bản tái hiện tối thiểu

- [ ] Business invariant và failure signature được mô tả cụ thể.
- [ ] Có baseline lỗi với evidence từ đúng commit/task/profile.
- [ ] Cơ chế gây lỗi và đường trigger → observation được vẽ rõ.
- [ ] Chỉ cắt dependency/fixture sau khi đối chiếu same failure.
- [ ] Không thay DB engine/transaction semantics khi bug phụ thuộc database.
- [ ] Không thay broker redelivery/ack/offset bằng mock nếu chúng là nguyên nhân.
- [ ] HTTP adapter/network boundary còn thật nếu timeout/retry/header là trọng tâm.
- [ ] Spring proxies, transactional annotations và security filter được giữ khi liên quan.
- [ ] Fixture tối thiểu vẫn thỏa schema, FK, unique constraints.
- [ ] Fixture đã commit trước khi server/consumer thread truy cập.
- [ ] Mỗi test có namespace riêng cho rows/topic/group/queue/cache/file nếu sử dụng.
- [ ] Producer/consumer/subscription sẵn sàng trước khi trigger.
- [ ] Assertion về async effect có terminal/completion evidence.
- [ ] Negative oracle không chỉ poll empty hoặc assert count 0 tức thì.
- [ ] Phân biệt physical delivery/attempt với logical business effect.
- [ ] Fault được tiêm đúng pha, không làm thay đổi loại lỗi.
- [ ] Virtual Clock và external dependency timers không bị nhập làm một.
- [ ] Có positive control cho đúng DataSource/topic/HTTP gateway.
- [ ] Concurrency được kiểm soát ở boundary phù hợp, không dùng sleep đoán mò.
- [ ] Một reduction pass hiếm không bị coi là nguyên nhân bị loại trừ chắc chắn.
- [ ] Report lưu các candidate reductions và kết quả `SAME_FAILURE`/`DIFFERENT_FAILURE`.
- [ ] Cleanup chỉ xóa resource thuộc owner sau background completion.
- [ ] Có Gradle/JUnit selector, commit, image refs và command local/CI rõ ràng.
- [ ] Test được discover và execute thực sự, không chỉ Gradle exit 0.
- [ ] Sau fix, reproducer trở thành regression test ổn định với tên phản ánh invariant.
- [ ] Không chạy Content QA học thuật chuyên biệt ở giai đoạn viết bài; quy trình QA tiếp theo sẽ kiểm tra chuyên môn.

## 33. Tổng kết

**Một bản tái hiện tối thiểu đáng tin phải nhỏ về phạm vi nhưng chính xác về ranh giới tích hợp.** Bớt dữ liệu, requests và dependencies không liên quan giúp tìm nguyên nhân nhanh hơn; nhưng bỏ PostgreSQL transaction, Kafka offset/redelivery, HTTP transport hoặc Spring proxy khi chúng tạo ra bug sẽ biến integration test thành một phép thử khác và dễ báo xanh giả.

Hãy bắt đầu từ **failure signature + đồ thị nhân quả**, thu nhỏ từng chiều bằng delta debugging có đối chứng, giữ business invariant và oracle sau commit, chờ async completion bằng barrier/terminal evidence, rồi đo lại tính ổn định trên cùng command và môi trường. Sử dụng JUnit, Spring TestContext, Testcontainers, fixture namespace và cleanup theo owner để biến lỗi CI khó tái hiện thành một regression test gọn, dễ chẩn đoán, có thể duy trì lâu dài mà vẫn kiểm chứng chính xác tương tác thật giữa API, service, database, messaging và dependency ngoài.



