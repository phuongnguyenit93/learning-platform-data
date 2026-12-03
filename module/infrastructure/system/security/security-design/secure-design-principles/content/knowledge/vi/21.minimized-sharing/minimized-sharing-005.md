# Giới hạn field trong event

## 1. Vấn đề: một event có thể chia sẻ nhiều dữ liệu hơn người phát dự định

Trong kiến trúc hướng sự kiện (*event-driven architecture*), một service công bố sự kiện như `GradePublished`, `StudentEnrolled` hoặc `CertificateIssued` để các hệ thống khác biết rằng **một sự việc đã xảy ra**. Event thường đi qua broker, consumer group, retry, dead-letter queue, hệ thống quan sát, kho lưu lâu dài và các pipeline phân tích. Vì vậy, một field được đưa vào event có thể có **nhiều bản sao và nhiều người nhận hơn** so với một response API trực tiếp.

**Minimized sharing (giảm thiểu chia sẻ)** trong bài này có nghĩa: **chỉ đưa vào event những field thực sự cần cho hợp đồng và mục đích của người nhận được phép; không mặc định đưa nguyên entity, hồ sơ hay credential của hệ thống nguồn vào message**.

Giả sử nền tảng học tập phát event khi một bảng điểm đã được công bố:

```json
{
  "event_type": "GradePublished",
  "tenant_id": "school-A",
  "class_id": "class-18",
  "student_id": "student-92",
  "student_email": "learner@example.test",
  "score": 8.5,
  "teacher_notes": "Internal review comment",
  "session_token": "SECRET-DO-NOT-PUBLISH",
  "published_at": "2026-11-28T10:30:00Z"
}
```

Nếu mục tiêu của consumer chỉ là **làm mới danh sách trạng thái lớp học**, email, điểm số, nhận xét nội bộ và session token đều không cần. Việc phát tán các field ấy có thể tạo **đường rò dữ liệu**, làm rộng phạm vi các principal có thể tiếp cận thông tin và gây khó khăn khi thu hồi/xóa dữ liệu.

Một event tối thiểu hơn cho trường hợp này có thể là:

```json
{
  "event_id": "evt-0471",
  "event_type": "GradeBatchPublished",
  "schema_version": 1,
  "occurred_at": "2026-11-28T10:30:00Z",
  "tenant_scope": "school-A",
  "aggregate_id": "grade-batch-18",
  "aggregate_version": 7
}
```

Đây vẫn **không mặc nhiên là event công khai**: tenant ID, aggregate ID và sự tồn tại của lần công bố có thể là thông tin nhạy cảm trong một số ngữ cảnh. Chúng chỉ được đưa vào nếu consumer được phép biết và cần chúng để xử lý. Nếu một consumer phải lấy dữ liệu chi tiết, nó cần đi qua một API/nguồn dữ liệu có **authorization theo mục đích và tài nguyên**, không suy ra quyền từ việc biết `aggregate_id`.

> **Nguyên tắc trung tâm:** event là một **hợp đồng chia sẻ dữ liệu và sự kiện**, không phải bản sao vô điều kiện của đối tượng nội bộ. Hãy giới hạn từ nguồn phát, không chỉ hy vọng consumer tự bỏ qua field thừa.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao event payload mở rộng bề mặt tấn công và phạm vi lan truyền dữ liệu qua broker, replay, DLQ, audit, analytics và log.
2. Xác định **tập field tối thiểu** dựa trên use case, nhóm consumer và phân loại dữ liệu.
3. Phân biệt **event business fact**, command và data snapshot; tránh biến event thành kênh chứa token, thông tin riêng tư hoặc quyền tự khai.
4. Thiết kế event envelope, schema, serializer và producer allowlist để giảm lỗi vô tình công bố field mới.
5. Đánh giá **tenant boundary, broker ACL, service/workload identity, event retention, data residency, encryption và lifecycle**.
6. So sánh mô hình event đầy đủ và mô hình **notification/reference + authorized fetch** theo độ tin cậy, khả dụng và consistency.
7. Viết security objectives, kiểm thử âm tính, schema-evolution tests và thước đo cho kiến trúc trước triển khai.

Bài thuộc chương **Minimized sharing** trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`: vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ; xác định trust boundary, giảm bề mặt tấn công và đánh giá quyết định kiến trúc.

## 2. Event không giống API response một-một

Một API response thường gửi dữ liệu từ service tới **một caller cụ thể** ở một thời điểm xác định. Một event có thể được **lưu giữ, phát lại, sao chép và nhận bởi nhiều consumer** không có cùng quyền hay nhu cầu.

| Đặc điểm | API response | Event từ broker |
| --- | --- | --- |
| **Người nhận** | Caller đã được xác minh ở thời điểm request | Một hoặc nhiều consumer được subscribe, có thể thay đổi theo thời gian. |
| **Thời gian sử dụng** | Chủ yếu tại thời điểm gọi, dù có cache/log | Có thể replay sau nhiều ngày/tháng, theo retention và lưu trữ. |
| **Phạm vi sao chép** | Client, proxy, cache và observability | Broker partitions, consumer storage, retry/DLQ, connector, analytics, backups. |
| **Quyền truy cập dữ liệu** | Có thể kiểm tra trực tiếp subject/action/resource | Thường được kiểm soát ở topic/stream/consumer; không tự có authorization theo từng record. |
| **Thay đổi schema** | Client/API versioning | Một producer có thể ảnh hưởng nhiều consumer, cả nhóm chưa rõ hoặc thay đổi muộn. |
| **Thu hồi dữ liệu** | Hạn chế ở cache/client đã nhận | Khó thu hồi toàn bộ những bản sao đã phát tán. |

Không có nghĩa API luôn an toàn hơn: nó cũng có thể leak qua cache/log. Điểm khác ở event là **tính fan-out, thời gian tồn tại và khả năng tái sử dụng** làm rủi ro chia sẻ thừa tăng rõ rệt.

### 2.1. “Consumer không dùng field đó” không phải biện pháp bảo vệ

Một Notification Worker có thể chỉ đọc `email_template` và bỏ qua `national_id` trong cùng message. Nhưng message vẫn có thể nằm trong broker, DLQ và log của worker; principal có quyền đọc topic vẫn có thể đọc toàn payload. Không dùng trong business code **không đồng nghĩa không tiếp cận được**.

### 2.2. Event field cũng là một phần của attack surface

Một field thừa có thể làm tăng các khả năng:

- **Lộ bí mật:** access token, refresh token, API key, signed URL, khóa cá nhân hoặc mã khôi phục.
- **Lộ dữ liệu riêng tư:** thông tin định danh học viên, điểm, nhận xét giáo viên, dữ liệu sức khỏe hoặc thanh toán tùy hệ thống.
- **Suy luận thông tin:** trạng thái cấp chứng chỉ, thời điểm kỷ luật, tồn tại một lớp nhạy cảm, lượng học viên.
- **Giả thẩm quyền:** field `is_admin=true`, `approved=true` được consumer xem như lệnh có quyền.
- **Nhầm tenant:** consumer xử lý record của tenant khác do topic chung hoặc thiếu scope.
- **Lan lỗi:** message quá lớn, chứa cấu trúc dữ liệu chưa có ràng buộc, làm hỏng consumer hoặc tăng chi phí lưu trữ.

Giảm field tại nguồn thường **hiệu quả hơn sửa tất cả nơi nhận** sau khi một dữ liệu nhạy cảm đã bị phát tán.

## 3. Xác định sự kiện thực sự muốn thông báo

Trước khi viết schema, hãy hoàn thành câu:

> “Khi sự kiện X xảy ra, consumer Y cần biết **điều gì** để thực hiện nhiệm vụ Z, và caller/workload Y có **thẩm quyền** biết phần thông tin ấy không?”

Ví dụ, khi bảng điểm được công bố, các use case có thể khác nhau:

| Consumer | Mục đích | Dữ liệu có thể đủ | Không nên tự đưa vào event chung |
| --- | --- | --- | --- |
| **Learning Dashboard** | Cập nhật trạng thái bảng điểm | ID batch, tenant scope, version, loại thay đổi | Điểm từng học viên, nhận xét giáo viên. |
| **Notification Service** | Gửi thông báo “đã có điểm” | ID batch/job, loại notification, version; lấy danh sách người nhận theo API có quyền | Địa chỉ email đầy đủ của cả lớp hoặc access token. |
| **Reporting Worker** | Chạy báo cáo theo job được phép | ID job/aggregate, revision và context tối thiểu | Full report/PII nếu có thể lấy có phân quyền. |
| **Audit Service** | Ghi sự kiện nghiệp vụ có thể đối soát | Event ID, actor/service ID được phép, action, resource, outcome | Raw payload nhạy cảm, token hoặc điểm toàn bộ. |
| **Analytics Pipeline** | Thống kê số batch đã công bố | Loại sự kiện, tenant/group nếu được cấp, timestamp đã giảm chi tiết khi phù hợp | Danh sách học viên hoặc nội dung bài nộp. |

**Một event chung phục vụ mọi consumer** rất dễ phải chứa “tất cả field để ai cũng tiện”. Với các nhu cầu có mức nhạy cảm khác nhau, nên cân nhắc **hợp đồng riêng, topic/stream riêng theo audience, hoặc reference + authorized fetch**.

### 3.1. Không nhất thiết event nào cũng chỉ có ID

Một số hệ thống cần event là **fact bất biến** đủ dữ liệu để xây projection hoặc đối soát lịch sử độc lập với source service. Khi đó có thể cần một snapshot dữ liệu **được chọn có chủ đích**, thay vì tham chiếu luôn tới trạng thái mới nhất.

Ví dụ, hệ thống kế toán cần giá trị giao dịch, currency, immutable transaction identifier và business timestamp để lập bút toán chính xác. Nhưng **nhu cầu đó không tự cấp quyền phát cả hồ sơ khách hàng**. Tập field nên là phần tối thiểu để tái dựng đúng nghiệp vụ đã cam kết cho đúng audience.

### 3.2. Không gọi “minimized” là “empty”

Event không có dữ liệu đủ để phân biệt loại thay đổi, version hoặc correlation có thể buộc consumer gọi nhiều API hoặc đoán sai trạng thái. Bài toán là **tối thiểu nhưng đủ** cho hợp đồng, chứ không phải cắt mọi field dù làm mất tính đúng.

## 4. Phân loại field trước khi quyết định publish

Không nên đánh giá mức nhạy cảm của field chỉ dựa trên tên. `student_id`, `tenant_id`, `record_count`, thậm chí timestamp có thể trở nên nhạy cảm khi kết hợp dữ liệu khác.

| Nhóm | Ví dụ | Quyết định mặc định khi thiết kế event |
| --- | --- | --- |
| **Secret / credential** | Password, bearer token, refresh token, API key, private key, OTP, signed URL có quyền | **Không publish**; sử dụng kênh cấp quyền/secret riêng. |
| **Dữ liệu cá nhân nhạy cảm theo bối cảnh** | Điểm cá nhân, nội dung bài nộp, số định danh, nhận xét riêng | Không đưa vào topic chung; chỉ chia sẻ nếu có mục đích, audience và kiểm soát rõ. |
| **PII thông thường** | Email, số điện thoại, tên đầy đủ, địa chỉ | Cân nhắc reference + fetch, định danh thay thế và phạm vi consumer. |
| **Thông tin liên kết/định danh nội bộ** | User ID, tenant ID, class ID, order ID | Chỉ nếu cần; có thể giúp liên kết hoặc suy ra thông tin cá nhân. |
| **Metadata nghiệp vụ** | Event type, aggregate version, status transition | Thường cần, nhưng vẫn phân loại theo ngữ cảnh. |
| **Metadata kỹ thuật** | Event ID, schema version, timestamp, trace/correlation ID | Dùng tối thiểu; không nhét token, email, query string nhạy cảm vào ID. |
| **Dữ liệu đã tổng hợp** | Số lớp đã công bố theo ngày | Có thể ít nhạy hơn, nhưng nhóm rất nhỏ và ngữ cảnh phụ có thể lộ thông tin. |
| **Dữ liệu công khai** | Tên khóa học được phép xuất bản | Có thể chia sẻ rộng hơn nếu thật sự công khai theo policy hiện hành. |

### 4.1. Field-level threat modeling

Với mỗi field dự kiến, hỏi:

1. Ai **sinh ra** field và có thể làm giả nó không?
2. Nó là **sự thật nghiệp vụ** hay **bằng chứng quyền**?
3. Consumer nào cần nó, dùng cho hành động gì?
4. Field có thể tiết lộ **danh tính, quan hệ, trạng thái hoặc sự tồn tại của đối tượng** không?
5. Field có thể dùng làm **bearer capability** hoặc dẫn tới quyền truy cập khi biết giá trị không?
6. Nếu message bị replay hoặc nằm DLQ 90 ngày, dữ liệu còn phù hợp với chính sách lưu trữ không?
7. Nếu thêm consumer mới, việc đọc field này có làm rộng nhóm người tiếp cận thông tin không?

Không nên gắn nhãn `public` cho toàn bộ event chỉ vì các tên field trông giống metadata.

### 4.2. Không nên dùng hash như cách “xóa PII” mặc định

Hash email hoặc student ID bằng thuật toán thông thường có thể vẫn cho phép dò từ tập giá trị nhỏ, liên kết bản ghi giữa các sự kiện hoặc tái định danh khi có dữ liệu bổ sung. **Pseudonymization** là giảm khả năng nhận diện trong một số điều kiện, không đồng nghĩa dữ liệu đã ẩn danh hoàn toàn.

Nếu dùng token/opaque ID, cần đánh giá có thể ánh xạ ngược ở đâu, ai giữ bảng ánh xạ, thời hạn và quyền; không coi ID khó đoán là giấy phép xem tài nguyên.

## 5. Event envelope: metadata cần thiết, không phải nơi chứa quyền rộng

Một envelope là phần khung mô tả sự kiện. Thiết kế tốt giúp routing, tracing và xử lý idempotency mà không phát tán quá nhiều ngữ cảnh.

```json
{
  "event_id": "evt-000083",
  "event_type": "GradeBatchPublished",
  "schema_version": 1,
  "occurred_at": "2026-11-28T10:30:00Z",
  "producer": "grade-service",
  "tenant_scope": "school-A",
  "aggregate_id": "batch-18",
  "aggregate_version": 7
}
```

Đây là ví dụ minh họa, **không phải schema bắt buộc cho mọi nền tảng**. Một số consumer không được biết `tenant_scope`; khi đó nên phân tách topic/audience hoặc dùng handle không tiết lộ theo threat model.

### 5.1. Phân biệt các trường envelope

- **`event_id`:** để nhận biết/dedupe và đối soát; không phải credential.
- **`event_type`:** ý nghĩa fact đã xảy ra, không nên mô tả lệnh chưa được hoàn tất như fact.
- **`schema_version`:** hỗ trợ consumer diễn giải đúng hợp đồng, không chứng minh event đáng tin.
- **`occurred_at`:** thời điểm nghiệp vụ; khi cần, phân biệt với `published_at` và `processed_at`.
- **`producer`:** nhãn nguồn để vận hành; phải kiểm tra producer identity ở transport/broker, không tin nhãn string tự khai.
- **`tenant_scope`:** metadata routing/authorization khi phù hợp; không dùng nó như bằng chứng phân quyền từ caller.
- **`aggregate_id/version`:** cho consumer xác định fact/version; không phải quyền đọc toàn bộ aggregate.

### 5.2. Correlation ID không nên làm lộ dữ liệu người dùng

Dùng ID ngẫu nhiên hoặc định danh đã được kiểm soát, không nối trực tiếp `email`, token, query URL, số điện thoại hoặc nội dung trả lời học viên vào correlation ID. ID có thể bị sao chép rộng tới log/metrics nhiều service.

### 5.3. Không tạo quyền bằng metadata

Một field `approved=true`, `role=admin` hoặc `producer=trusted-app` trong event **chỉ là dữ liệu** cho tới khi được gắn với bằng chứng và kênh phát có thẩm quyền. Consumer không được tự coi field đó tương đương quyết định chính sách còn hiệu lực.

## 6. Event business fact khác command và snapshot

Ba loại message rất dễ bị trộn lẫn:

| Loại | Ý nghĩa | Ví dụ | Rủi ro nếu thiết kế sai |
| --- | --- | --- | --- |
| **Event** | Một sự thật đã xảy ra/được cam kết | `GradeBatchPublished` | Gọi `PublishGradeRequested` là “đã công bố” dù DB chưa commit. |
| **Command** | Yêu cầu một actor/service thực hiện hành động | `PublishApprovedBatch(job_id)` | Caller tự gửi `approved=true` làm thẩm quyền. |
| **Snapshot/data transfer** | Bản biểu diễn dữ liệu để đồng bộ/khôi phục | `GradeProjectionSnapshot` | Sao chép toàn bộ entity/PII vào topic dùng chung. |

Một event nên mô tả **đúng sự việc**; một command cần xác thực chủ thể và quyền được yêu cầu; một snapshot chứa dữ liệu phải có chính sách audience, quyền, retention và tính toàn vẹn phù hợp.

### 6.1. Anti-pattern: event chứa cả hồ sơ và instruction

```json
{
  "type": "StudentProfileChanged",
  "student": {
    "id": "student-92",
    "name": "Example Learner",
    "email": "learner@example.test",
    "grades": [8.5, 9.0],
    "private_notes": "Internal-only text"
  },
  "should_notify": true,
  "send_to": "arbitrary@example.test",
  "admin_override": true
}
```

Đoạn này trộn dữ liệu cá nhân, state nội bộ và chỉ thị gửi mail. Một consumer thiếu kiểm tra có thể coi `send_to` và `admin_override` là mệnh lệnh, trong khi producer hoặc publisher có thể bị chiếm quyền.

### 6.2. Hướng thiết kế rõ hơn

```text
Business event:
  StudentProfileChanged(student_ref, version, changed_fields_category)

Separate authorized notification job:
  NotificationJob(job_id, template_id, recipient_scope, expiry)

Recipient resolution:
  service with approved access fetches current contact data
  and applies consent/preferences as required by business policy.
```

Không cần đưa địa chỉ email mọi người nhận vào sự kiện công khai để Notification Service hoạt động. Tuy nhiên, nếu một workflow cần **bằng chứng lịch sử bất biến về người nhận tại thời điểm gửi**, nó phải lưu trong một kho/job có quyền phù hợp, không suy từ state mới nhất sau này.

## 7. Allowlist field ở producer: đừng serialize nguyên entity

Biện pháp mạnh nhất để giảm field thừa là thiết kế **hàm projection tường minh ở phía phát sự kiện**, chỉ lấy những thuộc tính hợp đồng cần.

### 7.1. Anti-pattern: `asdict` hoặc ORM auto-serialization

```python
# Pseudocode CÓ NGUY CƠ: không dùng trong production.
def on_grade_batch_published(batch):
    message = vars(batch)       # Hoặc model.__dict__, asdict, to_json().
    broker.publish("grades.events", message)
```

Ban đầu `batch` chỉ có ID, status và timestamp. Sau một lần migration, model được thêm `student_scores`, `reviewer_comments` hoặc `internal_secret`. Event có thể **âm thầm phát tán field mới** khi serializer lấy toàn bộ entity.

### 7.2. Projection allowlist

```python
# Pseudocode: mapping rõ từng field, không lấy raw DB model.
def to_grade_batch_published_event(batch):
    return {
        "event_id": new_event_id(),
        "event_type": "GradeBatchPublished",
        "schema_version": 1,
        "occurred_at": batch.published_at_iso,
        "tenant_scope": batch.tenant_id,
        "aggregate_id": batch.publication_reference,
        "aggregate_version": batch.version,
    }

def publish_after_commit(batch):
    event = to_grade_batch_published_event(batch)
    validate_against_producer_schema(event)
    broker.publish(authorized_topic_for(batch.tenant_id), event)
```

**Quan trọng:** cách triển khai thật phải bảo đảm event chỉ mô tả một publication **đã commit**; `publish_after_commit` là tên minh họa, không tự giải quyết dual-write failure. Phần transaction/outbox sẽ được phân tích bên dưới.

### 7.3. Dùng object DTO riêng

Có thể khai báo `GradeBatchPublishedV1` bất biến với các trường cố định, constructor nằm trong module producer và serializer chỉ duyệt đúng những field đó. Điều này hỗ trợ review và tránh schema drift vô tình.

Tuy vậy, nếu một actor không đáng tin có thể deserialize JSON trực tiếp vào `TrustedEvent`, tên class không tạo bảo đảm an toàn. **Producer authentication, runtime policy, broker ACL và consumer validation** vẫn bắt buộc.

### 7.4. Không cho field tùy ý qua `metadata`

Một field `metadata: dict<string, any>`, `context`, `extra` hoặc `payload_raw` dễ trở thành đường chui cho PII/secret:

```json
{
  "event_type": "GradeBatchPublished",
  "aggregate_id": "batch-18",
  "metadata": {
    "debug_dump": "...full SQL row...",
    "access_token": "...",
    "private_notes": "..."
  }
}
```

Nếu cần extension metadata, nên định nghĩa **allowlist trường, kiểu, kích thước, mục đích và mức nhạy cảm**, không mặc nhiên cho string/map bất kỳ.

## 8. Schema contract: giới hạn hình dạng và tương thích phiên bản

Một schema có thể giúp producer/consumer cùng hiểu payload, phát hiện field ngoài hợp đồng và thay đổi không tương thích.

### 8.1. JSON Schema minh họa

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "GradeBatchPublishedV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "event_id",
    "event_type",
    "schema_version",
    "occurred_at",
    "tenant_scope",
    "aggregate_id",
    "aggregate_version"
  ],
  "properties": {
    "event_id": { "type": "string", "minLength": 1, "maxLength": 80 },
    "event_type": { "const": "GradeBatchPublished" },
    "schema_version": { "const": 1 },
    "occurred_at": { "type": "string", "format": "date-time" },
    "tenant_scope": { "type": "string", "minLength": 1, "maxLength": 80 },
    "aggregate_id": { "type": "string", "minLength": 1, "maxLength": 128 },
    "aggregate_version": { "type": "integer", "minimum": 1 }
  }
}
```

**Schema validation không tự bảo đảm bảo mật.** Nó kiểm tra hình dạng/kiểu theo trình validator thực tế; field hợp lệ vẫn có thể chứa ID không đúng tenant, nội dung sai authority hoặc một handle có thể bị lạm dụng. `format: date-time` cũng phụ thuộc validator có thực thi kiểm tra format hay không. Cần phân biệt kiểm tra contract với **authentication, authorization, semantics và classification**.

### 8.2. `additionalProperties: false` giúp gì?

Nếu producer cố gửi `student_email`, `access_token` hoặc `debug_context` ngoài schema, validator ở đường phát có thể chặn trước khi message tới broker. Nhưng điều này chỉ có hiệu lực nếu **đúng serializer/validator thực sự được gọi ở mọi producer**, và không có escape hatch đưa raw messages vào topic.

### 8.3. Avro, Protobuf và schema registry

Các hệ thống có thể dùng Avro/Protobuf và schema registry thay vì JSON Schema. Cơ chế quản lý schema giúp kiểm soát compatibility, nhưng **schema registry không tự thay quyết định field nào nên được chia sẻ**. Một schema hợp lệ chứa toàn bộ PII vẫn là thiết kế chia sẻ thừa.

### 8.4. Backward compatibility không bằng privacy compatibility

Thêm một field mới có thể **không phá consumer cũ** về mặt kỹ thuật, nhưng vẫn mở rộng dữ liệu được phân phối đến consumer hiện tại. Mỗi thay đổi schema cần review **data classification và audience**, kể cả khi schema change được coi là compatible.

## 9. Consumer need-to-know: một topic chung không phải quyền đọc tất cả

Broker thường có quyền ở mức **topic, group, stream, queue hoặc principal**, không mặc định có chính sách theo từng field. Nếu topic chứa dữ liệu nhạy cảm của nhiều tenant, một consumer có quyền subscribe có thể thấy **toàn bộ message mà broker phân phối cho nó**, trừ khi có cơ chế phân quyền/lọc đáng tin riêng.

### 9.1. Ma trận quyền đọc event

| Principal | Topic hoặc nguồn hợp lệ | Dữ liệu cần | Quyền không cần |
| --- | --- | --- | --- |
| `learning-dashboard-prod` | Event trạng thái batch theo phạm vi được cấp | Batch ref, version, status fact | Điểm cá nhân và thông tin liên hệ. |
| `notification-prod` | Notification jobs đã được cấp quyền | Job ref, template ref, recipient scope | Toàn bộ hồ sơ học viên trong event chung. |
| `reporting-prod` | Event công việc/report được phê duyệt | Job ref, scoped data fetch | Quyền đọc mọi topic private khác. |
| `security-audit-prod` | Event audit dành riêng | Action/resource/outcome, danh tính được phép | Raw secret/credential và payload PII không cần. |
| `analytics-prod` | Topic/stream thống kê được cấp quyền | Metadata hoặc aggregate được cho phép | Raw student grades khi nhiệm vụ chỉ là đếm. |
| `preview-worker-prod` | Job preview file | Preview job ref | Topic cấp quyền/công bố điểm hoặc KMS key signing. |

**Least privilege** ở broker quan trọng nhưng chưa đủ: nếu mọi consumer cần một topic chung có payload chứa nhiều field nhạy cảm, quyền subscribe topic có thể làm lộ những field không thuộc use case. Lúc này phải giảm payload hoặc tách theo **audience/data classification**.

### 9.2. Khi nào tách topic?

Tách topic/stream có thể phù hợp khi:

- Consumer có **phạm vi dữ liệu hoặc mục đích khác nhau rõ rệt**.
- Một tập event có PII/secret được phê duyệt cho số ít principal.
- Tenant/nhóm khách hàng có yêu cầu cách ly, retention hoặc region khác.
- Workload xử lý dữ liệu không tin cậy không được tiếp cận message nhạy cảm.
- Có yêu cầu audit và thu hồi quyền theo luồng độc lập.

Nhưng **tách topic không tự bảo đảm an toàn** nếu producer vẫn viết nhầm field, ACL rộng, bridge/connector sao chép mọi topic hoặc nhiều service dùng chung credential `broker-admin`.

### 9.3. Cần kiểm tra đường nối/connector

Kafka Connect, ETL, CDC, mirror replication, webhook delivery, serverless trigger hoặc monitoring agent có thể là consumer **không xuất hiện trong sơ đồ nghiệp vụ**. Hãy tính cả những thành phần này khi xác định “ai đọc được event”.

## 10. Tenant isolation: hạn chế field và giới hạn người nhận cùng lúc

Event chứa `tenant_scope=school-A` nhưng được phát lên topic mà mọi tenant có thể đọc là **không được cô lập chỉ nhờ nhãn tenant**. Tương tự, một consumer A nhận event B rồi “tự lọc” ở code có thể không đáp ứng yêu cầu bảo mật vì message B đã đến process của A.

### 10.1. Ba lớp tách biệt

1. **Routing/broker authorization:** principal nào được publish/subscribe những topic hoặc partitions đã định?
2. **Business/tenant authorization:** producer được phát event cho tenant/resource nào; consumer được xử lý action/resource nào?
3. **Data minimization:** những field được phép có mặt trong message tới phạm vi người nhận đó?

Nếu muốn bảo đảm một tenant **không nhìn thấy payload tenant khác**, chỉ kiểm `if event.tenant_id != my_tenant: ignore` sau khi nhận không đủ. Có thể cần topic, namespace, keying, bridge filtering hoặc event delivery riêng **với boundary thực thi có kiểm chứng**, tùy nền tảng và threat model.

### 10.2. Broker ACL không thay quyền trên tài nguyên

Consumer có thể được phép đọc event `GradeBatchPublished` nhưng không được phép gọi API tải bảng điểm. Khi consumer cần chi tiết, backend phải kiểm tra quyền theo **consumer identity, action, resource/tenant và trạng thái**. Event ID hoặc aggregate ID không tạo quyền.

### 10.3. Sai tenant từ nguồn input

Nếu API cho người dùng tự gửi `tenant_id` rồi producer đưa nguyên nó vào event, lỗi kiểm tra có thể dẫn tới **event giả thuộc tenant khác**. Tenant/resource scope phải đến từ identity và nguồn nghiệp vụ có thẩm quyền; producer phải ràng buộc nó với aggregate thực.

## 11. Mô hình “notification + authorized fetch”

Một phương án giảm field là phát **thông báo ngắn** chỉ chứa loại sự kiện, reference và version; consumer cần thêm dữ liệu sẽ gọi service sở hữu dữ liệu qua một API có phân quyền.

```mermaid
sequenceDiagram
    participant P as Grade Service
    participant B as Broker
    participant C as Authorized Consumer
    participant A as Grade API / PEP
    participant D as Grade Store

    P->>D: Commit publication
    P->>B: GradeBatchPublished(ref, version)
    B->>C: Minimal event
    C->>A: Fetch permitted details by ref
    A->>A: Verify workload + action + tenant scope
    A->>D: Query only allowed resource/fields
    D-->>A: Authorized projection
    A-->>C: Minimal data needed for this use case
```

### 11.1. Ưu điểm

- Event không phải mang email/điểm/nhận xét cho mọi subscriber.
- Service dữ liệu có thể kiểm tra quyền tại **thời điểm consumer thực sự cần**.
- Có thể tạo **projection theo consumer** thay vì một full entity chung.
- Thay đổi field nội bộ không tự lan ra broker.
- Dễ tách retention của event fact và retention của dữ liệu nhạy cảm.

### 11.2. Giới hạn và đánh đổi

- Thêm API calls, latency, độ phức tạp và phụ thuộc availability của source service.
- Dữ liệu khi fetch có thể đã thay đổi so với thời điểm event phát, gây **consistency gap**.
- Một consumer không có quyền fetch có thể cần thay đổi mô hình ủy quyền hoặc hợp đồng use case.
- Event ID/reference vẫn có thể là metadata nhạy cảm.
- Nếu cung cấp **pre-signed URL có quyền dài hạn** ngay trong event, quyền bearer đó có thể bị replay/lộ rộng, làm mất lợi ích minimization.

### 11.3. Xử lý consistency đúng cách

Nếu consumer phải xử lý **chính xác snapshot tại thời điểm phát sinh**, API có thể hỗ trợ truy vấn theo version hoặc lưu một **versioned projection** có quyền. Không nên để consumer lặng lẽ fetch bản ghi mới nhất rồi coi đó là nội dung của sự kiện cũ.

Với fact không cần snapshot chi tiết (ví dụ refresh dashboard), có thể chấp nhận chỉ biết “batch thay đổi, hãy tải state mới” theo contract. Ghi rõ semantics để consumer không suy luận sai.

### 11.4. Reference không phải capability

`aggregate_id`, `job_id`, `student_id` chỉ là định danh trừ khi được thiết kế rõ như một capability có bảo vệ. Consumer biết chúng **không được tự động cấp quyền** đọc dữ liệu tương ứng; endpoint dữ liệu vẫn phải kiểm tra AuthN/AuthZ.

## 12. Khi phải có payload: tối thiểu theo mục đích và audience

Không phải trường hợp nào cũng phù hợp reference-only. Một service có thể ngừng tồn tại, API dữ liệu có thể không bảo đảm lưu lịch sử, hoặc consumer cần dữ liệu nguyên trạng để xử lý trong một bounded context độc lập.

### 12.1. Một cách đánh giá field

Với một field `f`, hãy viết:

```text
Purpose:
  Consumer nào dùng f để ra quyết định gì?
Authority:
  Consumer có quyền biết và xử lý f không?
Necessity:
  Không có f có đạt mục tiêu một cách an toàn không?
Time:
  f cần được giữ bao lâu và có bị stale không?
Alternatives:
  Có thể thay bằng category, opaque reference, aggregate,
  projection hoặc authorized fetch không?
Impact:
  Nếu broker/topic/DLQ bị đọc trái phép thì f gây hậu quả gì?
```

Nếu không trả lời được *necessity* hoặc *authority*, đó là dấu hiệu cần loại field khỏi event cho tới khi có yêu cầu rõ.

### 12.2. Ví dụ giữ một field nhạy cảm có căn cứ

Event kế toán có thể cần **số tiền giao dịch và loại tiền** làm fact bất biến cho hệ thống sổ cái được ủy quyền; chỉ gửi reference có thể không đủ nếu nguồn thay đổi/hết thời gian lưu. Trong trường hợp này, nên dùng **topic dành riêng cho hệ thống kế toán**, quyền broker/consumer giới hạn, thời hạn lưu và mã hóa phù hợp, không phát cùng payload cho Notification Service hoặc hệ thống analytics chung.

### 12.3. Tách public và restricted event contracts

```text
Public/domain-status event:
  GradeBatchPublishedV1(batch_ref, version, occurred_at)

Restricted accounting/official record:
  AuthorizedGradeReportSnapshotV1(
    job_ref, approved_scope, required_fields, immutable_version
  )

Khác audience, khác ACL, khác retention,
không cùng một message "full_entity" rồi để consumer tự bỏ field.
```

Từ “public” ở đây chỉ là ví dụ **mức chia sẻ trong domain**, không có nghĩa đưa ra Internet. Nên dùng phân loại chính thức như `general-internal`, `restricted`, `tenant-private` theo policy tổ chức, nếu có.

## 13. Không phát bearer token, secret và quyền tạm thời vào event

Một số giá trị đặc biệt nguy hiểm vì người nắm giữ có thể **thực hiện hành động ngay mà không cần kiểm tra thêm**, ví dụ access token, API key, reset link hoặc signed download URL.

### 13.1. Ví dụ nguy hiểm

```json
{
  "event_type": "DocumentUploaded",
  "document_id": "doc-12",
  "download_url": "https://files.example.test/download?signature=SECRET",
  "authorization_header": "Bearer SECRET"
}
```

Nếu event lưu 30 ngày hoặc một consumer không cần quyền vẫn đọc được topic, token/URL ký có thể bị lộ và dùng lại cho đến khi hết hạn hoặc thu hồi (nếu được hỗ trợ).

### 13.2. Thiết kế thay thế

- Phát `document_ref`/job reference thay vì URL có quyền.
- Consumer xác thực bằng **workload identity** và quyền theo job/resource.
- Tại thời điểm cần tải, service có thể cấp **download capability ngắn hạn và scope hẹp** trực tiếp tới đúng principal đã xác minh.
- Nếu yêu cầu truyền credential bất khả tránh, dùng cơ chế secret delivery được thiết kế riêng, không trộn nó vào broad fan-out event.
- Không ghi token vào log khi message bị lỗi; cần redaction ở producer/broker/consumer/DLQ phù hợp.

**Mã hóa ở mức lưu trữ không biến token thành vô hại** nếu consumer được phép giải mã toàn payload và log nó ra nơi khác.

## 14. Field-level encryption, pseudonymization và giới hạn của chúng

Một số kiến trúc mã hóa riêng các field nhạy cảm trong message. Điều này có thể giúp **thu hẹp tập principal giải mã được nội dung**, nhưng phải hiểu đúng các giới hạn.

| Biện pháp | Có thể giúp | Không tự giải quyết |
| --- | --- | --- |
| TLS broker/client | Bảo vệ traffic theo cấu hình và peer trust | Consumer có quyền đọc topic nhìn thấy plaintext sau giải mã. |
| Encryption at rest | Giảm rủi ro lộ dữ liệu qua thiết bị lưu/chụp snapshot | Broker admin/consumer hợp lệ có quyền thấy payload. |
| Field-level encryption | Chỉ principal có key được decrypt field đó | Metadata, routing, kích thước/timing vẫn có thể lộ; cần key management và hợp đồng. |
| Opaque/pseudonymous identifiers | Giảm việc lộ trực tiếp tên/email | Có thể vẫn liên kết/tái định danh theo mapping hoặc dữ liệu phụ. |
| Masking/redaction | Giảm dữ liệu xuất tới một audience cụ thể | Không xóa được bản sao đã phát trước đó; redaction sai có thể leak. |
| Retention controls | Hạn chế thời gian dữ liệu nằm trong broker/DLQ | Không thu hồi được mọi bản sao consumer đã lưu. |

### 14.1. Đừng dùng mã hóa để biện hộ gửi thừa

Nếu Notification Worker không cần `student_score`, tốt hơn **không gửi score** cho nó. Mã hóa score rồi gửi trong broad event vẫn làm schema, retention và key lifecycle phức tạp, đồng thời có nguy cơ giải mã nhầm ở service khác.

### 14.2. Không có quyền decrypt toàn bộ cho mọi workload

Field-level encryption chỉ có ích nếu key/grants tách đúng **mục đích, tenant, nhóm consumer hoặc data classification** theo rủi ro. Một `platform-decrypt-all` shared role có thể làm sụp ranh giới. Cần đánh giá rotation, thu hồi, backup và những người có thể thay key policy.

## 15. Transactional outbox: giảm rò từ trước cả broker

Trong nhiều hệ thống, event được tạo khi entity thay đổi. Nếu service ghi DB rồi publish trực tiếp, có thể xảy ra **dual-write inconsistency**: DB đã commit nhưng event chưa được phát, hoặc event phát trước khi DB rollback.

**Transactional outbox** là một mẫu giúp ghi event cùng transaction với thay đổi nghiệp vụ khi dùng chung database transaction. Tuy nhiên outbox là **nơi chứa dữ liệu**; nếu ghi nguyên entity vào outbox, payload nhạy cảm đã bị sao chép **trước khi tới broker**.

### 15.1. Luồng khuyến nghị về mặt ý tưởng

```mermaid
flowchart LR
    CMD["Authorized domain command"]
    TX["DB transaction"]
    STATE[("Business state")]
    OUT[("Minimal outbox event")]
    RELAY["Outbox relay"]
    BROKER[("Restricted broker topic")]
    C1["Dashboard consumer"]
    C2["Notification consumer"]

    CMD --> TX
    TX --> STATE
    TX --> OUT
    OUT --> RELAY --> BROKER
    BROKER --> C1
    BROKER --> C2
```

### 15.2. Pseudocode

```python
# Pseudocode: domain command phải có authorization trước khi ghi.
def publish_grade_batch(actor, batch_id, expected_version):
    with db.transaction() as tx:
        batch = tx.load_authoritative_batch(batch_id)
        require_publish_permission(actor, batch)
        require_approval_matches_revision(batch, expected_version)

        if not tx.publish_if_version(batch_id, expected_version):
            raise Conflict()

        event = grade_published_projection(
            batch_id=batch.id,
            tenant=batch.tenant_id,
            committed_version=expected_version + 1,
            occurred_at=server_time(),
        )
        validate_schema_and_classification(event)
        tx.insert_outbox(event)

    return {"status": "committed"}
```

Producer không nên `tx.insert_outbox(vars(batch))`. Relay cần đọc đúng outbox record, giữ event ID/ordering/version theo contract và phát vào topic có ACL phù hợp. Outbox relay có thể gửi lặp khi lỗi, nên consumer cần idempotency/dedupe.

### 15.3. Phân biệt thời điểm commit và thời điểm publish

- **Business commit:** dữ liệu đã thay đổi và outbox record được ghi nguyên tử trong giới hạn một transaction.
- **Broker publish:** relay gửi tới broker về sau; có thể retry hoặc trễ.
- **Consumer process:** thêm một thời điểm, có thể lặp/lỗi.
- **Side effect downstream:** có thể đòi transaction/idempotency riêng, không được đồng nhất với publish.

Event `GradeBatchPublished` chỉ nên được tạo dựa trên fact đã thực sự cam kết theo semantics của hệ thống; không biến `RequestPublish` thành event đã thành công trước khi transaction hoàn tất.

### 15.4. Outbox cũng cần retention

Giữ outbox record chứa field tối thiểu, quyền truy cập đọc/xóa riêng, thời hạn dọn dẹp, audit và backup policy. Nếu phải giữ vết lịch sử, tránh lưu bản sao payload nhạy cảm đầy đủ ở nhiều lớp không cần thiết.

## 16. Retry, DLQ, replay và backup: các bản sao thường bị quên

Một event có thể đi qua nhiều nơi **ngoài happy path**:

```mermaid
flowchart TD
    P["Producer"]
    B[("Broker topic")]
    C["Consumer"]
    DLQ[("Dead-letter topic")]
    LOG[("Error logs / traces")]
    ARC[("Archive / backup")]
    ETL["ETL / connector"]

    P --> B --> C
    C -->|"Processing failed"| DLQ
    C -.-> LOG
    B --> ARC
    B --> ETL
    DLQ -.-> LOG
```

Mỗi mũi tên là một **điểm chia sẻ dữ liệu**. Đảm bảo payload tối thiểu ở nguồn làm giảm rủi ro trên mọi đường, nhưng vẫn cần giới hạn quyền và lưu trữ của từng nơi.

### 16.1. Dead-letter queue không phải “thùng rác không nhạy cảm”

DLQ có thể chứa **nguyên message lỗi**, stack trace và metadata về nguyên nhân. Nếu quyền xem DLQ rộng hơn topic gốc, dữ liệu nhạy cảm có thể lộ khi một consumer lỗi. Cần:

- DLQ ACL ít nhất nghiêm ngặt tương ứng mức nhạy cảm của payload.
- Không đưa toàn bộ message hoặc exception có secret vào log khi retry.
- Giới hạn retention và quy trình xem lại/re-drive.
- Khi re-drive, kiểm tra lại identity, schema, trạng thái/quyền theo semantics; không dùng “đã từng hợp lệ” làm quyền vĩnh viễn.

### 16.2. Replay có thể làm lộ dữ liệu quá hạn

Một consumer mới có quyền đọc lịch sử broker có thể tiếp cận những event phát trước khi consumer được cấp quyền. Cần xác định **phạm vi replay** và chấp thuận cho audience được đọc dữ liệu lịch sử đó, không chỉ hiện tại.

Một topic chỉ chứa reference có thể giúp giảm nội dung nhạy cảm lưu lâu dài, nhưng vẫn có thể tiết lộ lịch sử sự kiện, liên kết tài nguyên hoặc pattern hoạt động.

### 16.3. Backups, mirrors và consumer-owned copies

Retention ở broker không xóa được dữ liệu trong object storage, data lake, analytics, consumer DB, mirror cluster hoặc backup. Nếu cần giảm/xóa dữ liệu theo chính sách, phải kiểm kê **tất cả hệ thống nhận**, hợp đồng lifecycle và quyền vận hành tương ứng.

Không tuyên bố “xóa topic là dữ liệu biến mất” khi connector hoặc consumer đã sao chép trước đó.

## 17. Data lifecycle: sửa, xóa và thu hồi trên event bất biến

Event log thường được xem là **append-only** để hỗ trợ replay và lịch sử. Điều này có thể xung đột với nhu cầu giới hạn thời gian giữ dữ liệu cá nhân hoặc xóa khi mục đích không còn.

### 17.1. Thiết kế vòng đời ngay từ đầu

Cần quyết định cho từng loại event:

1. **Retention:** broker giữ bao lâu? DLQ, outbox, logs, archive giữ bao lâu?
2. **Purpose:** dữ liệu được dùng cho tác vụ nào; có được tái sử dụng ở analytics/ML không?
3. **Deletion strategy:** dữ liệu nhạy cảm có thể được giữ ngoài event và xóa/cập nhật tại nguồn không?
4. **Consumer obligations:** consumer được phép sao chép trường nào, lưu ở đâu, trong bao lâu?
5. **Replay:** event cũ có đủ ý nghĩa khi primary data đã xóa hoặc thay đổi không?
6. **Recovery:** bản sao/backup được quản lý và khôi phục theo chính sách nào?
7. **Verification:** có kiểm tra được dữ liệu nhạy cảm không còn xuất hiện ở DLQ/log/connector mới không?

### 17.2. Event bất biến không có nghĩa lưu PII mãi

Một thiết kế chỉ chứa **reference và fact tối thiểu** dễ giảm phức tạp quyền riêng tư hơn event chứa nguyên hồ sơ. Với use case phải giữ fact nhạy cảm theo nghĩa vụ nghiệp vụ, cần quyền truy cập/retention rõ ràng và quản lý bản sao, không che giấu sự tồn tại của dữ liệu.

### 17.3. Xóa dữ liệu và tombstone

Một event kiểu `StudentRecordDeleted` có thể báo các hệ thống downstream xóa dữ liệu dẫn xuất. Nhưng **phát event xóa không tự xóa mọi bản sao**: consumer có thể offline, topic có retention khác, DLQ có event cũ hoặc analytics lưu dữ liệu riêng. Cần cơ chế đối soát, retry, theo dõi kết quả và hợp đồng về deletion semantics.

Tránh để `Deleted` event chứa nguyên dữ liệu vừa được yêu cầu xóa.

## 18. Schema evolution không được vô tình tăng chia sẻ

Một thay đổi nhỏ ở model nội bộ có thể trở thành sự cố lớn nếu event serializer tự lấy mọi field. Dù schema quản lý tốt, thay đổi của event vẫn cần review **đối tượng nhận và dữ liệu**.

### 18.1. Một thay đổi nguy hiểm

Hợp đồng trước:

```json
{
  "event_type": "StudentEnrolled",
  "student_ref": "ref-12",
  "course_ref": "course-8"
}
```

Hợp đồng sau:

```json
{
  "event_type": "StudentEnrolled",
  "student_ref": "ref-12",
  "course_ref": "course-8",
  "email": "learner@example.test",
  "date_of_birth": "2008-01-01",
  "private_support_notes": "restricted"
}
```

Thay đổi có thể **backward-compatible** đối với consumer parser vì chúng bỏ qua field mới, nhưng vẫn **privacy-incompatible**: mọi principal đọc topic nay có thêm dữ liệu mà chưa được phê duyệt.

### 18.2. Quy tắc governance với event schema

- Mỗi field mới phải có **business owner, consumer nhu cầu, classification và retention**.
- Kiểm tra trên payload mẫu của producer có field nào nằm ngoài allowlist.
- Review sự thay đổi audience/topic ACL và connector.
- Nếu thêm field nhạy cảm, cân nhắc **event type/topic mới dành riêng** thay vì mở rộng broad event.
- Có versioning và compatibility tests, nhưng tách **tính tương thích kỹ thuật** khỏi **phê duyệt bảo mật**.
- Không tùy tiện thêm `extra: any` để né quy trình schema review.
- Kiểm tra consumer cũ có log raw payload hay không khi nhận field mới.

### 18.3. Phân biệt field bị xóa khỏi schema và dữ liệu đã lưu

Xóa field trong version mới không làm những event cũ trên broker/archive biến mất. Khi sửa sự cố lộ dữ liệu, cần **kiểm kê và xử lý tồn lưu** theo policy, không chỉ deploy serializer đã được sửa.

## 19. Observability: không “redact” ở producer rồi để log tái tạo dữ liệu

Một message tối thiểu có thể vẫn bị log trọn vẹn vào một hệ thống rộng. Ngược lại, một message nhạy cảm được gửi tới consumer có quyền có thể bị lộ nếu debug log, tracing hoặc error handling lưu payload.

### 19.1. Mẫu log tốt

```json
{
  "event_id": "evt-000083",
  "event_type": "GradeBatchPublished",
  "consumer": "dashboard-projection",
  "processing_result": "SUCCESS",
  "duration_ms": 24
}
```

Đối với các trường hợp cần theo dõi tenant, có thể dùng reference đã được cấp phép và bảo đảm quyền xem log tương ứng. Không log raw score, PII hoặc token chỉ để “dễ debug”. Trong metrics, tránh đưa `student_id`, email hoặc các ID có cardinality lớn vào label nếu không cần, vì có thể vừa lộ dữ liệu vừa làm tăng chi phí quan sát.

### 19.2. Logging thất bại

Tránh:

```python
# Pseudocode nguy hiểm: exception handler ghi trọn payload.
except Exception:
    logger.error("Cannot process event: %s", json.dumps(event))
    raise
```

Thay thế bằng `event_id`, loại lỗi, vị trí, correlation và những trường đã được phân loại an toàn. Với tình huống điều tra đặc biệt cần raw payload, phải có quy trình hạn quyền/retention tách riêng, không mặc định log mọi message.

### 19.3. Audit khác raw telemetry

Audit có thể cần actor, action, resource, decision và outcome; nó không nhất thiết cần mọi field nghiệp vụ. Nên thiết kế **audit schema có chủ đích**, không lấy raw event rồi tự coi đó là audit record. Khi actor là user và executor là workload, cần liên kết có kiểm soát mà không nhồi access token vào message.

## 20. Case study: event `GradeBatchPublished` trong nền tảng học tập

Giả sử nền tảng phục vụ Trường A và B, có các service:

- `Grade Service` quản lý điểm và công bố bảng điểm.
- `Learning Dashboard` hiển thị trạng thái.
- `Notification Service` thông báo người học.
- `Reporting Worker` xuất báo cáo được duyệt.
- `Analytics` thống kê tình trạng công bố.
- Broker, outbox, DLQ, log/trace và archive.

### 20.1. Thiết kế ban đầu

Producer gọi `broker.publish("all-events", grade_batch.to_json())`. `grade_batch` chứa tenant ID, danh sách học viên, điểm cá nhân, email, nhận xét nội bộ, thông tin reviewer và `download_link` có signed token. Những consumer không cần các trường ấy vẫn có thể subscribe topic chung; retry logger in cả JSON khi xảy ra lỗi.

Thêm nữa, producer có thể nhận `tenant_id` từ request body; việc công bố được đưa vào queue trước khi DB commit và worker tin field `approved=true` do message mang đến.

**Rủi ro gồm cả chia sẻ dữ liệu, authorization và tính đúng của event:**

- Nhiều consumer/connector được xem PII không cần thiết.
- Signed URL có thể bị replay từ broker/log.
- Tenant scope có thể bị giả bằng body.
- Event `Published` có thể xuất hiện dù business transaction rollback.
- Một message chứa field approval có thể bị consumer dùng làm quyền.
- DLQ/archive giữ dữ liệu lâu hơn primary DB.
- Đổi model nội bộ vô tình thêm field vào event.

### 20.2. Security objectives

> **OBJ-EVT-01 – Payload minimization:** Event `GradeBatchPublishedV1` trên status topic chỉ chứa event metadata và batch reference/version đã được phê duyệt; không chứa điểm, email, nhận xét, access token hoặc signed download capability.

> **OBJ-EVT-02 – Audience and tenant boundary:** Chỉ producer và consumer được cấp quyền mới có thể publish/subscribe topic; không có đường nhận payload tenant khác trái chính sách. Việc biết batch ref không cấp quyền đọc grade details.

> **OBJ-EVT-03 – Truthfulness:** Event `GradeBatchPublished` chỉ đại diện cho trạng thái đã được cam kết; event ID/version giúp xử lý duplicate và không biến message thành approval.

> **OBJ-EVT-04 – Lifecycle:** Outbox, broker, DLQ, audit, connector và archive giữ dữ liệu theo phân loại/thời hạn được quy định; không lưu raw PII không cần thiết.

> **OBJ-EVT-05 – Failure security:** Nếu schema validation, tenant authorization hoặc broker policy không xác minh được, producer/consumer không phát hành hay xử lý tác động trái quyền.

### 20.3. Thiết kế đề xuất

```mermaid
flowchart TB
    TEACH["Authorized teacher"]
    GRADE["Grade Service: domain + PEP"]
    DB[("Grade DB")]
    OUT[("Minimal transactional outbox")]
    B[("Status event topic")]
    DASH["Dashboard"]
    NOTI["Notification Worker"]
    REPORT["Restricted Report API"]
    DATA[("Scoped grade details")]
    AUD[("Audit / schema checks")]

    TEACH --> GRADE
    GRADE -->|"Commit approved publication"| DB
    GRADE --> OUT
    OUT --> B
    B --> DASH
    B --> NOTI
    NOTI -->|"Authorized recipient resolution"| REPORT
    REPORT -->|"Business authorization"| DATA
    GRADE -.-> AUD
    NOTI -.-> AUD
```

Từng thành phần có công việc rõ:

1. Grade Service xác minh actor, tenant, class, approval và revision trước commit.
2. Outbox lưu **event projection tối thiểu** đồng transaction với trạng thái publication.
3. Relay phát event đúng topic, xác thực producer và dùng schema allowlist.
4. Dashboard cập nhật trạng thái theo batch ref/version.
5. Notification Worker xác minh nhiệm vụ, lấy danh sách người nhận qua API/Job Store có quyền thay vì nhận email hàng loạt.
6. Reporting chỉ nhận job có scope/approval; không đọc toàn DB chỉ vì thấy event.
7. Log và DLQ không tái ghi raw PII hoặc token.
8. Mọi consumer có retry/idempotency, audit và retention theo yêu cầu.

### 20.4. Event contract

```json
{
  "event_id": "evt-000083",
  "event_type": "GradeBatchPublished",
  "schema_version": 1,
  "occurred_at": "2026-11-28T10:30:00Z",
  "tenant_scope": "school-A",
  "aggregate_id": "batch-18",
  "aggregate_version": 7
}
```

Event này phù hợp **giả định** rằng những consumer status được phép biết `tenant_scope`, batch ref và thời điểm công bố. Nếu bản thân thông tin đó không được phép chia sẻ với một consumer cụ thể, phải giảm tiếp field hoặc tách audience.

### 20.5. Phân biệt nghĩa của các ID

- `event_id` phục vụ dedupe, không phải bearer permission.
- `aggregate_id` là reference, không chứng minh quyền đọc grade.
- `tenant_scope` để xác định phạm vi routing/context, không phải JWT claim đã được xác minh.
- `aggregate_version` giúp consumer tránh ghi đè state mới bằng event cũ, tùy chiến lược projection.
- `schema_version` giúp diễn giải payload, không tự chứng minh nguồn gửi.

## 21. Ma trận kiểm thử giới hạn field trong event

Bộ test phải kiểm tra **payload thực được producer phát và bản sao được lưu**, không chỉ kết quả API nghiệp vụ. Nên dùng dữ liệu giả trong môi trường kiểm soát.

| ID | Kịch bản | Bằng chứng cần đạt |
| --- | --- | --- |
| `MSH-01` | Producer phát event publish đúng contract | Chỉ field trong allowlist, đầy đủ field bắt buộc. |
| `MSH-02` | Model nội bộ thêm `student_email` | Event projection không tự xuất hiện email. |
| `MSH-03` | Model thêm `reviewer_private_note` | Không có field nhạy cảm trong message/outbox. |
| `MSH-04` | Code thử publish `access_token` | Schema/security guard từ chối hoặc loại bỏ an toàn trước phát. |
| `MSH-05` | Thêm `metadata.debug_dump` không được phép | Producer không phát arbitrary extra payload. |
| `MSH-06` | Consumer status nhận event hợp lệ | Xử lý được chỉ với reference/version. |
| `MSH-07` | Consumer không đủ quyền biết score | Không được nhận score qua topic, DLQ, log hay projection. |
| `MSH-08` | Consumer mới được thêm vào broad status topic | Quyền subscribe và dữ liệu được review trước khi cấp. |
| `MSH-09` | Tenant A tự gửi ID/tenant của B vào API công bố | Không tạo event mang scope B trái quyền. |
| `MSH-10` | Consumer tenant A thử đọc topic/event của B | Boundary broker/delivery ngăn payload trái scope theo thiết kế. |
| `MSH-11` | Consumer biết aggregate ref B rồi gọi Grade API | AuthZ theo resource/tenant từ chối dữ liệu B. |
| `MSH-12` | Publisher identity không có quyền publish status topic | Broker ACL từ chối. |
| `MSH-13` | Workload không được phép subscribe topic | Broker ACL từ chối. |
| `MSH-14` | Publish xảy ra rồi DB transaction rollback | Không có event fact `Published` trái trạng thái. |
| `MSH-15` | Outbox relay retry do mất xác nhận | Có thể phát lặp, consumer dedupe đúng event ID/version. |
| `MSH-16` | Message nhận sai thứ tự version | Projection không ghi đè state mới bằng state cũ trái contract. |
| `MSH-17` | Consumer lỗi và message chuyển DLQ | DLQ có ACL/retention đúng; không thêm raw sensitive dump. |
| `MSH-18` | Exception handler của consumer được kích hoạt | Log không chứa token, email, raw event nhạy cảm. |
| `MSH-19` | Một field bị loại khỏi schema version mới | Event mới không có field; xử lý tồn lưu event cũ theo policy. |
| `MSH-20` | Thêm field mới hợp lệ về kỹ thuật nhưng nhạy cảm | Security review không tự coi backward-compatible là được chia sẻ. |
| `MSH-21` | Connector/ETL được thêm làm consumer | Có audience/ACL/data-classification review và quyền tối thiểu. |
| `MSH-22` | Replay event lịch sử cho consumer mới | Không cho consumer xem dữ liệu ngoài audience/thời hạn được phê duyệt. |
| `MSH-23` | Data deletion/tombstone được phát | Event xóa không mang nguyên dữ liệu bị xóa; consumer có lifecycle. |
| `MSH-24` | Notification Worker cần email | Email lấy qua nguồn có quyền thay vì nằm trong broad status event. |
| `MSH-25` | Authorized fetch API không khả dụng | Consumer retry/hoãn có giới hạn, không tự dùng credential admin hoặc cache sai quyền. |
| `MSH-26` | Reference có version, source đã cập nhật sau event | Consumer xử lý đúng snapshot/latest semantics đã quy định. |
| `MSH-27` | Message chứa `approved=true` tự khai | Không được coi là thẩm quyền để tạo side effect. |
| `MSH-28` | KMS/field decryption từ consumer thiếu quyền | Principal thiếu key grant không giải mã được field được bảo vệ. |
| `MSH-29` | Broker retention hết hạn nhưng archive còn dữ liệu | Chính sách lưu trữ và bản sao được đối chiếu, không tuyên bố xóa toàn bộ sai. |
| `MSH-30` | Job hợp lệ chạy end-to-end | Event chính xác, tối thiểu; consumer cập nhật đúng, không lộ dữ liệu. |

### 21.1. Kiểm tra cấu trúc event ở producer

```python
# Pseudocode test với contract được cấu hình độc lập với ORM.
ALLOWED = {
    "event_id",
    "event_type",
    "schema_version",
    "occurred_at",
    "tenant_scope",
    "aggregate_id",
    "aggregate_version",
}
FORBIDDEN = {
    "email", "student_email", "score", "teacher_notes",
    "access_token", "refresh_token", "signed_url",
}

def test_grade_published_event_contains_only_allowed_fields(fixture):
    batch = fixture.published_batch_with_private_fields()
    event = producer.render_grade_published(batch)

    assert set(event) == ALLOWED
    assert not (set(event) & FORBIDDEN)
    assert event["event_type"] == "GradeBatchPublished"
    assert event["aggregate_version"] == batch.version
```

Để tránh test “cùng sai với code”, danh sách field cho phép nên đến từ **contract/security specification được review**, không tính bằng cách lấy chính danh sách field mà production serializer đang dùng.

### 21.2. Kiểm tra nested metadata, header và binary payload

Đếm field ở top-level chưa đủ nếu event chứa JSON lồng, `attributes`, `headers`, `metadata`, byte payload hoặc `data` được encode. Cần kiểm tra **toàn bộ message được ghi ra broker** theo định dạng serialization thực tế, kể cả envelope, headers và thông tin được connector bổ sung.

### 21.3. Kiểm tra side effect của consumer

Nếu consumer từ chối message sai quyền nhưng đã gửi email, ghi bảng hoặc export file trước đó, test chưa đạt. Kiểm tra DB, outbox, queue, object storage và các hành động muộn sau retry. Event có payload tối thiểu **không thay thế authorization ở consumer**.

## 22. Thước đo để chứng minh giảm chia sẻ

| Chỉ số | Cách đo | Cần quan sát gì? |
| --- | --- | --- |
| **Field count theo event type/version** | So schema với yêu cầu consumer | Field thêm có owner/mục đích rõ không? |
| **Sensitive-field presence** | Schema/content checks trên dữ liệu test hoặc scan được phép | Secret/PII xuất hiện ngoài topic phê duyệt. |
| **Consumer audience size** | Danh sách principal/connector có quyền đọc topic | Một consumer mới mở rộng phạm vi tiếp cận. |
| **Cross-tenant delivery violations** | Negative tests về broker/bridge và downstream access | Event tenant B tới consumer A trái chính sách. |
| **Payload size p95/p99** | Đo message bytes theo event type | Entity serialization làm tăng kích thước bất thường. |
| **Outbox/DLQ retention age** | Đo tuổi record còn giữ và số bản sao | Dữ liệu tồn lâu hơn mục đích được chấp thuận. |
| **Raw-payload logging events** | Kiểm tra logging/schema contract và guard | Error handler in nguyên payload chứa dữ liệu riêng tư. |
| **Schema changes with security review** | Tỷ lệ field mới được phân loại và phê duyệt | Backward-compatible change bỏ qua data review. |
| **Fetch authorization denials** | API consumer fetch details theo quyền | Consumer thiếu quyền đang cố đọc dữ liệu gốc. |
| **Replay/deletion reconciliation** | Số bản sao/consumer hoàn thành lifecycle | Event cũ được tái phát làm dữ liệu đã xóa xuất hiện lại. |
| **Consumer correctness** | Projection lag, duplicate handling, fetch failures | Cắt field quá mạnh làm consumer sai nghiệp vụ. |
| **Operational cost** | Broker storage, egress, API fetch load và latency | Trade-off giữa event tối thiểu và dependency mới. |

### 22.1. Ví dụ số liệu minh họa

Giả sử một event `GradeBatchPublished` trước thay đổi có **28 field**, kích thước trung bình **8 KB**, được đọc bởi **6 consumer**. Sau khi chuyển sang status event tối thiểu, còn **7 field**, khoảng **0,3 KB**. Đây là **số liệu giả định** giúp minh họa cách đo, không đại diện cho mọi hệ thống.

Kết quả nên được đánh giá cùng **số API fetch bổ sung, độ trễ xử lý, khả năng replay, quyền của consumer và nhu cầu nghiệp vụ**. Giảm kích thước message là lợi ích phụ; mục tiêu bảo mật chính là **giảm những thông tin người nhận có thể biết hoặc lưu ngoài nhu cầu được phép**.

### 22.2. Chỉ số không thay phép kiểm tra quyền

Một message chỉ còn 7 field có thể vẫn nguy hiểm nếu một field là access token. Ngược lại, một message 12 field cho consumer được ủy quyền có thể phù hợp hơn một event 3 field không đủ điều kiện tái dựng chính xác và buộc consumer dùng service account toàn quyền để fetch.

**Đo chất lượng bằng field necessity, audience và hậu quả**, không chỉ đếm field.

## 23. Quy trình thiết kế event minimization từng bước

### Bước 1. Nêu business fact và hậu quả bảo mật

Chọn event như `GradeBatchPublished`, `CertificateIssued`, `DocumentUploaded` hoặc `UserRoleRevoked`. Ghi rõ fact, lúc commit, người phát và dữ liệu nào phải bảo vệ.

### Bước 2. Kiểm kê audience thật

Liệt kê consumer trực tiếp, ETL/CDC, analytics, monitoring, mirror, DLQ, replay tools và archive. Với mỗi principal, xác định **lý do cần đọc và mức dữ liệu được phép**.

### Bước 3. Lập ma trận field-by-consumer

Tạo hàng là field có thể có, cột là consumer. Đánh dấu `required`, `optional`, `not permitted`; ghi owner và phân loại. Nếu một field chỉ dành cho một nhóm hẹp, cân nhắc topic/contract riêng hoặc authorized fetch.

### Bước 4. Viết security objective có thể test

Ví dụ “status topic không chứa điểm/emails/token”; “consumer đọc event B không đồng nghĩa có quyền đọc grade details B”; “schema thay đổi không thêm PII nếu chưa được review”.

### Bước 5. Thiết kế event envelope và payload tối thiểu

Chọn `event_id`, `event_type`, version, thời điểm, aggregate reference và những field thật sự cần. Tránh `entity_dump`, `metadata:any` và bearer capability. Kiểm tra ID/metadata cũng có thể nhạy cảm.

### Bước 6. Chọn sơ đồ delivery và phân quyền

Đánh giá shared topic, restricted topic hoặc per-audience delivery; IAM/broker ACL, tenant boundary, retention, mirror, encryption và workload identities. Xác định nguồn tin cậy của tenant/resource scope.

### Bước 7. Tạo projection allowlist và schema validation

Không serialize nguyên ORM/entity. Validate message trước khi ghi outbox/broker; kiểm tra nested fields, headers, data classification và giới hạn kích thước; có đường review với mỗi schema version.

### Bước 8. Ràng buộc với transaction và consistency

Event fact chỉ phát khi state đã commit theo semantics đã định; cân nhắc transactional outbox, dedupe, ordering/version, retry và state snapshot khi consumer yêu cầu.

### Bước 9. Kiểm tra lifecycle đầy đủ

Outbox, broker, DLQ, replay, logs, archive, backup, analytics và consumer copies: ai xem được, giữ bao lâu, có xóa/đối soát được không? Xác định cách xử lý event cũ khi dữ liệu gốc bị xóa/thay quyền.

### Bước 10. Test dương tính và âm tính

Chạy schema/property/contract tests, cross-tenant ACL tests, no-PII tests, timeout/failure/replay tests, authorized-fetch tests và đánh giá side effect; thử cả thay đổi schema compatible nhưng sai policy.

### Bước 11. Đo và giám sát sau triển khai

Theo dõi field changes, size, consumer ACL drift, retention, raw payload logging, DLQ growth, authorized fetch denials và projection correctness. Có owner cho event type, schema và broker permissions.

### Bước 12. Review khi thêm consumer hoặc use case

Consumer mới không tự được phép đọc mọi lịch sử hoặc mọi field; thay đổi data purpose cần review cả contract và lifecycle. Khi cần dữ liệu khác, ưu tiên **một audience contract có kiểm soát** hơn mở rộng message chung tùy tiện.

## 24. Bài tập thực hành: thiết kế lại event `CertificateIssued`

Một nền tảng cấp chứng chỉ có `Certificate Issuer`, `Notification Worker`, `Analytics Pipeline`, `Student Portal`, `KMS`, `Certificate DB` và một broker dùng chung.

Producer hiện phát:

```json
{
  "event": "CertificateIssued",
  "student_id": "student-27",
  "student_name": "Example Learner",
  "student_email": "learner@example.test",
  "tenant_id": "school-A",
  "course_id": "course-7",
  "score": 9.1,
  "private_reviewer_notes": "Internal note",
  "certificate_pdf_base64": "BASE64_BYTES",
  "certificate_download_signed_url": "https://example.test/file?token=SECRET",
  "kms_key_id": "issuer-key-1",
  "issuer_access_token": "SECRET",
  "issued_at": "2026-11-28T10:00:00Z",
  "approved": true
}
```

Thông điệp được gửi tới topic `learning.events.all` và lưu 180 ngày; Notification Worker, Analytics và một service hỗ trợ đều subscribe. Khi lỗi, message được đưa vào DLQ và error logger ghi nguyên JSON. Analytics chỉ cần đếm số chứng chỉ đã cấp; Notification Service cần biết ai sẽ nhận thông báo; Student Portal cần biết trạng thái chứng chỉ của người dùng đã đăng nhập.

### 24.1. Yêu cầu

1. Phân loại **từng field** theo: cần cho broad event, chỉ có thể có trong restricted workflow, hoặc không được đưa vào event.
2. Viết hai **security objectives** về giảm PII/secret và bảo vệ quyền giữa tenant.
3. Thiết kế event tối thiểu cho Analytics/Portal; quyết định tách topic hay không.
4. Đề xuất quy trình Notification Service lấy email đúng người được phép mà không cần email ở broad event.
5. Giải thích tại sao `approved=true` trong message không chứng minh thẩm quyền cấp chứng chỉ và vì sao signed URL vẫn là dữ liệu nhạy cảm.
6. Đặt schema/allowlist tại producer, giới hạn DLQ/log/archive, tính tới event đã phát trong lịch sử.
7. Viết bốn negative tests, một failure/replay test, một positive test và một schema-evolution test.
8. Nêu ba metrics bảo mật và hai metrics vận hành để đánh giá thay đổi.

### 24.2. Hướng giải mẫu

| Field | Quyết định tham khảo | Lý do |
| --- | --- | --- |
| `event`, `issued_at` | Giữ nếu consumer cần fact và thời gian | Có giá trị cho projection, phải xác định mức tiết lộ thời gian. |
| `student_id` | Chỉ giữ ở audience được cấp hoặc dùng ref có phạm vi | Có thể liên kết danh tính; Analytics thường không cần. |
| `student_name`, `student_email` | Không đưa vào broad status topic | Notification có thể fetch qua API đã phân quyền. |
| `tenant_id`, `course_id` | Chỉ khi cần routing/aggregation, có kiểm soát audience | Metadata cũng có thể tiết lộ quan hệ. |
| `score`, `private_reviewer_notes` | Loại khỏi broad event | Dữ liệu học tập và nhận xét riêng không cần cho event đã cấp chứng chỉ. |
| `certificate_pdf_base64` | Loại khỏi broad event | Base64 không bảo vệ dữ liệu; lưu file trong private storage. |
| `certificate_download_signed_url` | Loại khỏi broad event | Bearer capability dễ bị replay và lưu lâu trong broker/log. |
| `kms_key_id` | Thường không cần trong broad event | Chi tiết thực thi nhạy cảm/không phục vụ consumer. |
| `issuer_access_token` | **Không publish** | Secret có thể bị lạm dụng ngay. |
| `approved` | Không dùng làm quyền; thay bằng authoritative job state | Flag tự khai không chứng minh approval hoặc revision. |

**Event status minh họa:**

```json
{
  "event_id": "evt-cert-119",
  "event_type": "CertificateIssued",
  "schema_version": 1,
  "occurred_at": "2026-11-28T10:00:00Z",
  "certificate_ref": "certificate-72",
  "certificate_version": 1
}
```

Ví dụ này chỉ phù hợp nếu nhóm người nhận được phép biết `certificate_ref` và thời điểm. Analytics chỉ cần số lượng theo ngày có thể nhận **projection tổng hợp riêng**, không phải toàn bộ certificate events. Student Portal dùng event làm tín hiệu refresh nhưng phải kiểm tra quyền khi tải chi tiết.

**Notification job:** Issuer tạo event fact tối thiểu và một job gửi thông báo có authority riêng; Notification Worker xác thực workload/job, resolve recipient từ Certificate DB/Contact API được cấp quyền, kiểm tra ngữ cảnh thông báo cần thiết, gửi đúng người và ghi kết quả mà không log email/token không cần thiết.

**Negative tests:** schema ngăn field `issuer_access_token`; Notification Worker không thể đọc private score từ event; tenant B không xem certificate A dù biết reference; DLQ/log không lưu signed URL. **Failure/replay:** relay retry/consumer replay không gửi thông báo nhiều lần ngoài semantics và không khôi phục dữ liệu nhạy cảm đã loại. **Positive:** chứng chỉ hợp lệ được phát, event đủ cho consumer và notification đúng scope. **Evolution:** thêm field `student_email` bị chặn nếu chưa có hợp đồng/audience phù hợp.

**Metrics:** số secret/PII trong event/contract, số principal có quyền đọc, cross-tenant negative-test coverage; thêm payload size và consumer processing/fetch latency. Cần cân bằng minimization với khả năng tái dựng fact, độ trễ fetch và độ phức tạp vận hành.

## 25. Những sai lầm thường gặp

**Sai lầm 1 – Phát toàn bộ entity để tiện cho mọi consumer.** Có thể vô tình thêm field nhạy cảm khi schema dữ liệu nội bộ thay đổi. Dùng projection allowlist riêng theo event contract.

**Sai lầm 2 – Cho rằng consumer bỏ qua field là đủ.** Principal đọc topic vẫn có thể nhìn thấy payload, DLQ và logs; cần giảm tại producer và kiểm soát audience.

**Sai lầm 3 – Giấu PII trong `metadata`, `attributes` hoặc Base64.** Đổi chỗ/encoding không làm dữ liệu ít nhạy cảm; kiểm tra nested fields và binary payload.

**Sai lầm 4 – Xem tenant ID như quyền.** Có nhãn tenant không tự chặn consumer khác đọc topic hay gọi API chi tiết; cần broker ACL và authorization thực.

**Sai lầm 5 – Dùng `approved=true` trong event làm lệnh.** Event không thay authorization và approval có hiệu lực; worker phải đối chiếu nguồn thẩm quyền.

**Sai lầm 6 – Đẩy signed URL/credential vào event.** Giá trị bearer có thể tồn tại lâu ở broker, DLQ, archive và bị sử dụng lại; cấp capability ngắn hạn qua kênh riêng nếu cần.

**Sai lầm 7 – Tin encryption at rest có thể thay minimization.** Consumer được phép vẫn giải mã toàn payload; metadata và bản sao vẫn có rủi ro.

**Sai lầm 8 – Dùng hash ID và tuyên bố đã ẩn danh.** Giá trị có thể bị dò/ghép nối; xem xét re-identification và mapping.

**Sai lầm 9 – Chỉ nhìn retention của topic chính.** Outbox, DLQ, replay archive, mirror, analytics và log có vòng đời khác; phải quản lý tất cả đường sao chép.

**Sai lầm 10 – Cắt field tới mức event không còn đúng nghiệp vụ.** Consumer có thể cần immutable version hoặc snapshot fact; lựa chọn tối thiểu phải dựa trên use case và correctness.

**Sai lầm 11 – Event chỉ chứa ref nên consumer tự có quyền fetch.** Reference không phải authorization; API phải kiểm tra principal/resource/scope.

**Sai lầm 12 – Schema tương thích nghĩa là thay đổi an toàn.** Thêm PII có thể không phá parser nhưng mở rộng dữ liệu được chia sẻ. Bắt buộc review field classification và audience.

**Sai lầm 13 – Audit bằng cách log toàn message.** Audit nên có schema riêng, không cần token, nội dung điểm và dữ liệu riêng vượt mục đích.

**Sai lầm 14 – Bỏ qua lỗi và replay.** Re-drive DLQ có thể tái phát hành dữ liệu cũ, gọi API sai scope hoặc tạo side effect trùng; cần xác minh hiệu lực và idempotency.

**Sai lầm 15 – Chỉ chia topic nhưng giữ một broker-admin credential cho mọi service.** Tách topic hình thức không giới hạn hậu quả khi identity/ACL vẫn quá rộng.

## 26. Checklist review “Giới hạn field trong event”

- [ ] Đã xác định event là fact nào, được commit khi nào và khác command/snapshot ra sao.
- [ ] Có danh sách producer, consumer, connector, ETL, mirror, DLQ và archive thực tế.
- [ ] Mỗi field có mục đích, consumer cần, phân loại nhạy cảm, owner và thời hạn lưu phù hợp.
- [ ] Không mặc định serialize nguyên ORM entity/model hoặc cho phép `payload_raw`, `metadata:any` không kiểm soát.
- [ ] Event contract dùng allowlist, kiểu và kích thước rõ; producer validate trước khi outbox/publish.
- [ ] Secret, access/refresh token, private key, OTP, signed URL không được đưa vào broad event.
- [ ] Email, điểm, nhận xét riêng và thông tin định danh được giới hạn theo audience; cân nhắc ref + authorized fetch.
- [ ] Aggregate/tenant/reference IDs được đánh giá như metadata có thể nhạy cảm, không coi là vô hại hoặc permission.
- [ ] Producer lấy tenant/resource/actor từ nguồn có thẩm quyền, không từ body/headers tự khai.
- [ ] Broker/stream/topic ACL giới hạn publish/subscribe theo service workload; connector được review.
- [ ] Cô lập tenant được thực thi ở delivery/broker hoặc boundary phù hợp, không chỉ filter sau khi nhận dữ liệu trái quyền.
- [ ] Consumer xác thực/ủy quyền cho mọi hành động nhạy cảm; event `approved=true` không tự cho phép side effect.
- [ ] Event fact phản ánh trạng thái đã commit; dùng outbox/consistency protocol và xử lý retry phù hợp.
- [ ] Outbox cũng chứa projection tối thiểu; relay không tự mở rộng payload.
- [ ] Event ID/version hỗ trợ dedupe, ordering hoặc consistency semantics đã quy định.
- [ ] Notification/Report Worker có quyền fetch theo scope, không dùng service account admin để lấy mọi dữ liệu.
- [ ] Replay/history access có giới hạn; consumer mới không tự được quyền mọi thông tin quá khứ.
- [ ] DLQ, log, tracing, analytics, backup, mirror và archive có quyền, retention và redaction tương ứng.
- [ ] Không khẳng định xóa ở broker đã xóa dữ liệu trong consumer-owned stores và backup.
- [ ] Với dữ liệu cần deletion/retention, có lifecycle/đối soát thay vì giữ raw PII mãi trong event bất biến.
- [ ] Field-level encryption nếu dùng có key grants đúng nhóm; không thay thế việc bỏ field không cần.
- [ ] Schema evolution có review dữ liệu nhạy cảm và audience, không chỉ compatibility test.
- [ ] Có negative tests trên forbidden fields, nested metadata, cross-tenant, unauthorized subscription và fetch.
- [ ] Có positive, failure, retry, replay, DLQ, retention và schema-change tests cùng kiểm tra side effect.
- [ ] Metrics về field necessity, quyền đọc, payload, retention, raw logging, fetch denials và consumer correctness có owner.
- [ ] Quyết định trade-off, rủi ro còn lại và kế hoạch review khi thêm consumer hoặc use case đã được ghi nhận.

**Kết luận:** **Giới hạn field trong event** là một biện pháp thiết kế giảm chia sẻ dữ liệu ngay tại nguồn. Event càng được fan-out, lưu giữ và replay nhiều, hậu quả của một field thừa càng khó kiểm soát. Hãy bắt đầu từ **fact và mục đích của consumer**, phân loại từng field, tạo payload bằng allowlist, dùng topic/audience có quyền rõ, và chuyển dữ liệu chi tiết sang API có authorization khi phù hợp. Đồng thời bảo vệ outbox, broker, DLQ, log, archive và các bản sao; định nghĩa thời hạn, schema evolution và test cả những đường lỗi. Minimized sharing không có nghĩa event vô dụng, mà là **mỗi người nhận chỉ có thể tiếp cận lượng thông tin cần thiết để thực hiện đúng nhiệm vụ đã được cấp quyền**.
