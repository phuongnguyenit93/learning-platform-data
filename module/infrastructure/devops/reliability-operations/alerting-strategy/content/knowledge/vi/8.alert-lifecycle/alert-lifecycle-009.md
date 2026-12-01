# Giữ lịch sử chuyển trạng thái để điều tra và đánh giá

Khi một cảnh báo xuất hiện rồi biến mất, trạng thái hiện tại chỉ cho biết điều gì đang xảy ra lúc này. Nó không giải thích cảnh báo bắt đầu lúc nào, đã qua những bước nào, ai acknowledge, notification có gửi thành công không, có bị silence hay inhibition không, và sự cố được đóng lúc nào. Nếu chỉ lưu trạng thái mới nhất, đội vận hành mất bằng chứng để dựng lại dòng thời gian, tìm điểm chậm trong đường truyền cảnh báo và đánh giá chất lượng phản ứng.

Trong DEVOPS_ALERTING_STRATEGY, lịch sử chuyển trạng thái là một phần của khả năng quan sát vòng đời cảnh báo. Cần lưu các sự kiện chuyển trạng thái có cấu trúc, liên kết chúng với alert, notification và incident tương ứng, bảo đảm thứ tự và tính duy nhất, đồng thời kiểm soát quyền truy cập và thời gian lưu. Lịch sử này hỗ trợ điều tra sự cố, hậu kiểm, đo thời gian phản ứng và cải thiện SLO cũng như quy trình trực.

## 1. Vì sao phải lưu lịch sử thay đổi?

Một bản ghi trạng thái hiện tại có thể cho biết incident đang `acknowledged` hoặc alert đang `resolved`. Nhưng nó không trả lời được các câu hỏi quan trọng:

- Điều kiện alert bắt đầu đúng và chuyển sang firing lúc nào?
- Alertmanager nhận alert lúc nào, đã group theo khóa nào và route tới receiver nào?
- Notification bị silence hoặc inhibition hay đã được gửi đi?
- Lần gửi nào thành công, lần nào thất bại, có retry bao nhiêu lần?
- Provider đã nhận request, tạo incident và gửi tới người trực lúc nào?
- Ai acknowledge, ai escalation, ai đóng incident và vì sao?
- Điều kiện alert resolved trước hay sau khi incident được đóng?
- Thời gian bị ảnh hưởng của người dùng kéo dài bao lâu và hệ thống phát hiện/chuyển thông báo chậm ở bước nào?

Lịch sử chuyển trạng thái cho phép dựng lại chuỗi sự kiện theo thời gian thay vì suy luận từ một snapshot cuối cùng. Nó cũng giúp phân biệt các vòng đời liên quan nhưng độc lập: trạng thái alert rule, trạng thái notification và trạng thái incident/on-call.

## 2. Phân biệt snapshot trạng thái và lịch sử sự kiện

**Snapshot** lưu trạng thái hiện tại của một đối tượng. Ví dụ, một hàng incident có `status = acknowledged`, `assignee = team-checkout` và `updated_at` là thời điểm cập nhật gần nhất. Snapshot giúp đọc nhanh trạng thái hiện tại.

**Event history** lưu từng thay đổi đã xảy ra. Ví dụ: `incident.created`, `incident.assigned`, `incident.acknowledged`, `incident.escalated`, `incident.resolved` và `incident.closed`. Mỗi event là một bản ghi riêng, không ghi đè event trước đó.

Hai dạng dữ liệu phục vụ hai nhu cầu khác nhau và nên được dùng cùng nhau:

| Dữ liệu | Mục đích | Đặc điểm |
|---|---|---|
| Snapshot | Hiển thị trạng thái mới nhất, lọc danh sách incident đang mở | Có thể được cập nhật khi trạng thái thay đổi |
| Event history | Dựng lại timeline, audit, tính thời gian và điều tra | Append-only theo chính sách; giữ các chuyển đổi trước đó |
| Derived metrics | Đánh giá xu hướng vận hành như MTTA, MTTR, delivery latency | Được tính từ event history và dữ liệu liên quan |

Nếu chỉ dùng event history, việc truy vấn trạng thái mới nhất của hàng triệu incident có thể tốn kém. Nếu chỉ dùng snapshot, lịch sử và nguyên nhân chuyển đổi sẽ mất. Một mô hình thực tế lưu event như nguồn lịch sử và cập nhật snapshot/derived view để phục vụ truy vấn nhanh.

```mermaid
flowchart LR
    A[Alert rule / Alertmanager / On-call] --> B[Phát lifecycle event]
    B --> C[Validate schema và định danh]
    C --> D[Append-only event history]
    D --> E[Projector / consumer]
    E --> F[Current state snapshot]
    E --> G[Operational metrics]
    D --> H[Incident timeline và audit]
    D --> I[Điều tra / postmortem]
```

Event history nên được ghi bền vững trước hoặc cùng giao dịch với việc cập nhật trạng thái quan trọng. Nếu trạng thái thay đổi nhưng event không được lưu, snapshot và lịch sử sẽ mâu thuẫn.

## 3. Xác định các loại đối tượng và trạng thái

Không nên dùng một trường `status` cho toàn bộ vòng đời cảnh báo. Ít nhất cần phân biệt ba đối tượng:

| Đối tượng | Ví dụ chuyển trạng thái | Ý nghĩa |
|---|---|---|
| Alert instance | `inactive → pending → firing → resolved` | Điều kiện đo lường có đang thỏa hay không |
| Notification/group | `created → queued → sent`, hoặc `suppressed`, `failed`, `retrying` | Hệ thống có gửi thông báo và receiver phản hồi ra sao |
| Incident | `open → acknowledged → escalated → resolved → closed` | Con người/đội trực đang tiếp nhận và xử lý sự cố như thế nào |

Các hệ thống khác nhau có thể đặt tên trạng thái khác nhau. Hãy ghi lại trạng thái nguồn do hệ thống phát ra và ánh xạ sang trạng thái chuẩn nội bộ nếu cần báo cáo xuyên nhiều công cụ. Không làm mất giá trị gốc khi chuẩn hóa.

Một event history tốt cũng lưu các thay đổi không phải trạng thái, chẳng hạn `notification.retry_scheduled`, `silence.created`, `silence.expired`, `route.changed`, `assignee.changed` hoặc `runbook.opened` nếu những sự kiện đó có giá trị cho điều tra. Chỉ ghi những hành động cần thiết và có nguồn đáng tin cậy; không biến mọi thao tác giao diện thành event nếu không có mục đích vận hành.

## 4. Thiết kế schema cho lifecycle event

Mỗi event cần có định danh, đối tượng liên quan, loại thay đổi, thời gian, nguồn phát và dữ liệu chuyển đổi. Một schema tham khảo:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `event_id` | ID duy nhất của event | UUID |
| `event_type` | Loại sự kiện ổn định | `incident.acknowledged` |
| `aggregate_type` | Loại đối tượng được thay đổi | `alert`, `notification`, `incident` |
| `aggregate_id` | ID của đối tượng | `inc-8421` |
| `sequence` | Thứ tự event trong một đối tượng | `7` |
| `occurred_at` | Thời điểm hành động thực sự xảy ra theo nguồn | UTC timestamp |
| `recorded_at` | Thời điểm kho lịch sử ghi nhận event | UTC timestamp |
| `actor_type` / `actor_id` | Ai hoặc hệ thống nào thực hiện | `user`, `oncall-user-17` |
| `source` | Hệ thống phát event | `pager-service` |
| `previous_state` / `new_state` | Trạng thái trước và sau | `open` → `acknowledged` |
| `correlation_id` | Liên kết các event trong cùng incident/luồng xử lý | `inc-8421` |
| `causation_id` | Event hoặc hành động dẫn tới event hiện tại | ID của event trước đó |
| `idempotency_key` | Nhận diện lần phát lại cùng một thay đổi | Khóa do producer tạo |
| `schema_version` | Phiên bản cấu trúc payload | `1` |
| `payload` | Thuộc tính bổ sung có cấu trúc | JSON object |

Ví dụ event acknowledge:

```json
{
  "event_id": "evt-7d4c9a",
  "event_type": "incident.acknowledged",
  "aggregate_type": "incident",
  "aggregate_id": "inc-8421",
  "sequence": 7,
  "occurred_at": "2026-12-01T10:03:00Z",
  "recorded_at": "2026-12-01T10:03:00.180Z",
  "actor_type": "user",
  "actor_id": "oncall-user-17",
  "source": "oncall-platform",
  "previous_state": "open",
  "new_state": "acknowledged",
  "correlation_id": "inc-8421",
  "causation_id": "evt-2a81bf",
  "idempotency_key": "inc-8421:ack:7",
  "schema_version": 1,
  "payload": {
    "team": "checkout-oncall",
    "ack_channel": "mobile"
  }
}
```

Không phải event nào cũng có người dùng làm actor. Với thay đổi tự động, `actor_type` có thể là `system` hoặc tên service. Nếu một trường không áp dụng, biểu diễn bằng null hoặc bỏ theo schema đã thống nhất; không điền chuỗi giả như `unknown` nếu điều đó làm sai ý nghĩa.

### Tách dữ liệu cốt lõi và payload mở rộng

Các trường dùng để lọc, join, kiểm soát thứ tự và audit nên là trường cốt lõi có kiểu dữ liệu rõ ràng. `payload` dành cho thuộc tính phụ thuộc loại event. Không nhét toàn bộ thông tin vào một chuỗi log tự do vì khó truy vấn, kiểm tra schema và tính thời gian.

Không ghi password, API token, secret, dữ liệu thanh toán đầy đủ hoặc nội dung cá nhân không cần thiết vào event history. Actor ID nên là định danh nội bộ có kiểm soát; khi xuất báo cáo rộng, có thể dùng vai trò hoặc nhóm thay vì tên cá nhân nếu không cần nhận diện người thao tác.

## 5. Thời gian, thứ tự và event đến muộn

Mỗi event có thể có ít nhất hai mốc thời gian:

- `occurred_at`: thời điểm sự kiện xảy ra ở nguồn.
- `recorded_at`: thời điểm kho lịch sử ghi nhận sự kiện.

Chênh lệch giữa hai mốc cho biết độ trễ ingest gần đúng, nhưng có thể bao gồm clock skew nếu đồng hồ nguồn không được đồng bộ. Lưu UTC với offset rõ ràng; không lưu timestamp địa phương thiếu múi giờ.

Không dựa riêng vào timestamp để xác định thứ tự tuyệt đối. Nhiều event có thể có cùng timestamp, đồng hồ các nguồn có thể lệch, hoặc event cũ có thể đến muộn do retry. Dùng `sequence` tăng đơn điệu theo từng aggregate nếu producer hỗ trợ. Khi không có sequence, có thể kết hợp version, event ID và quy tắc chuyển trạng thái để phát hiện xung đột.

Ví dụ: incident chuyển `open → acknowledged` với sequence 7, rồi `acknowledged → resolved` với sequence 8. Do một lần retry, event sequence 7 được gửi lại sau event sequence 8. Consumer phải nhận diện đây là event trùng hoặc đến muộn, không được đưa snapshot từ `resolved` quay ngược về `acknowledged`.

Quy tắc xử lý nên gồm:

1. Chấp nhận event mới khi ID chưa tồn tại và sequence hợp lệ.
2. Bỏ qua lần phát lại có cùng `event_id` hoặc `idempotency_key`, nhưng ghi nhận số lượng duplicate để theo dõi producer.
3. Đưa event có sequence thấp hơn trạng thái đã xử lý vào luồng kiểm tra hoặc ghi nhận là stale; không âm thầm làm lùi trạng thái.
4. Với sequence bị thiếu, phát hiện khoảng trống và thử lấy lại event từ nguồn nếu hệ thống hỗ trợ.
5. Khi event đến muộn làm thay đổi kết quả điều tra, giữ nguyên lịch sử và ghi event hiệu chỉnh riêng; không sửa lại event cũ không có dấu vết.

## 6. Đảm bảo ghi nhận đúng khi cập nhật trạng thái

Một lỗi phổ biến là cập nhật snapshot trong database rồi gửi event sang message broker bằng hai thao tác độc lập. Nếu cập nhật snapshot thành công nhưng gửi event thất bại, trạng thái hiện tại thay đổi mà lịch sử không có bản ghi. Nếu gửi event thành công nhưng transaction cập nhật snapshot rollback, consumer có thể dựng một trạng thái chưa từng được commit.

Với hệ thống cần độ tin cậy cao, cân nhắc transactional outbox:

1. Trong cùng một database transaction, cập nhật trạng thái và thêm event vào bảng outbox.
2. Một publisher đọc các bản ghi outbox chưa gửi và chuyển chúng sang broker hoặc event store.
3. Sau khi publish được xác nhận, đánh dấu outbox đã gửi; nếu publisher retry, consumer phải idempotent.
4. Theo dõi tuổi bản ghi outbox cũ nhất, số lần retry và lỗi publish.

```mermaid
flowchart TD
    A[Nhận lệnh chuyển trạng thái] --> B[Database transaction]
    B --> C[Cập nhật snapshot]
    B --> D[Thêm lifecycle event vào outbox]
    C --> E[Commit cùng transaction]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker / event store]
    G --> H[Consumer idempotent]
    H --> I[Timeline và projection]
```

Transactional outbox không tự đảm bảo broker chỉ nhận một lần; publisher có thể gửi trùng nếu bị dừng sau publish nhưng trước khi đánh dấu đã gửi. Vì vậy, event ID, idempotency key và consumer idempotent vẫn cần thiết.

## 7. Lưu trữ event history theo mô hình append-only

Event history nên được lưu theo cách chỉ thêm bản ghi mới. Việc sửa hoặc xóa lịch sử cần quyền đặc biệt, lý do và audit riêng theo chính sách dữ liệu. Một bảng quan hệ đơn giản có thể như sau:

```sql
CREATE TABLE alert_lifecycle_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    sequence BIGINT,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_type TEXT,
    actor_id TEXT,
    source TEXT NOT NULL,
    previous_state TEXT,
    new_state TEXT,
    correlation_id TEXT,
    causation_id UUID,
    idempotency_key TEXT,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE UNIQUE INDEX alert_lifecycle_idempotency
    ON alert_lifecycle_events (source, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE INDEX alert_lifecycle_aggregate_timeline
    ON alert_lifecycle_events (aggregate_type, aggregate_id, sequence);

CREATE INDEX alert_lifecycle_recorded_time
    ON alert_lifecycle_events (recorded_at);
```

Đây là schema tham khảo cho PostgreSQL. Cần điều chỉnh kiểu ID, partitioning, index và uniqueness theo nguồn event thực tế. Nếu sequence chỉ duy nhất trong một aggregate, có thể dùng unique constraint trên `(aggregate_type, aggregate_id, sequence)` sau khi xác nhận producer không tạo sequence trùng hợp lệ.

Với lượng event lớn, có thể partition theo `recorded_at` hoặc một khóa phù hợp để quản lý lưu trữ và truy vấn. Cần cân nhắc truy vấn timeline theo aggregate, báo cáo theo thời gian và chi phí xóa/archive partition hết hạn. Không partition theo nhãn có cardinality cao như event ID.

## 8. Truy vấn timeline và dựng lại trạng thái

Để điều tra một incident, truy vấn toàn bộ event theo aggregate và thứ tự sequence:

```sql
SELECT
    sequence,
    event_type,
    occurred_at,
    recorded_at,
    actor_type,
    actor_id,
    previous_state,
    new_state,
    source,
    payload
FROM alert_lifecycle_events
WHERE aggregate_type = 'incident'
  AND aggregate_id = 'inc-8421'
ORDER BY sequence ASC, recorded_at ASC;
```

Truy vấn này cho phép xem incident đã được tạo, giao, acknowledge, escalation và đóng như thế nào. `recorded_at` giúp phát hiện event tới kho trễ; `occurred_at` phản ánh thời điểm nguồn cho biết hành động đã xảy ra.

Để xem các lần gửi notification thất bại trong một khoảng thời gian:

```sql
SELECT
    aggregate_id AS notification_id,
    occurred_at,
    source,
    payload->>'receiver' AS receiver,
    payload->>'error_code' AS error_code,
    payload->>'attempt' AS attempt
FROM alert_lifecycle_events
WHERE aggregate_type = 'notification'
  AND event_type = 'notification.delivery_failed'
  AND occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+00'
ORDER BY occurred_at DESC;
```

Tên event và payload trong ví dụ phải khớp schema thực tế. Không dựa vào câu chữ của error message để phân loại nếu hệ thống có thể phát `error_code` ổn định.

### Dựng trạng thái hiện tại

Snapshot có thể được cập nhật bởi consumer khi nhận event hợp lệ. Nếu cần dựng lại trạng thái từ lịch sử, đọc event theo sequence và áp dụng state transition đã định nghĩa. Có thể lưu snapshot định kỳ (checkpoint) để không phải phát lại toàn bộ event từ đầu.

Khi replay, consumer phải xác định rõ event nào là bản gốc, event nào là duplicate, event nào đã bị thay thế bởi một hiệu chỉnh có audit. Không áp dụng event cũ lên snapshot mới hơn chỉ vì nó đến sau theo thời gian ghi nhận.

## 9. Liên kết alert, notification và incident

Một sự cố có thể tạo nhiều alert instance; Alertmanager có thể group chúng thành một notification; nền tảng on-call có thể tạo một incident hoặc nhiều incident tùy chính sách. Vì vậy, không nên dùng một ID duy nhất thay cho tất cả đối tượng.

Các định danh nên được giữ riêng:

- `alert_fingerprint` hoặc ID alert instance: định danh một alert theo labels.
- `group_key` hoặc notification ID: định danh nhóm thông báo.
- `provider_message_id`: ID message ở nhà cung cấp nếu có.
- `incident_id`: ID incident trong hệ thống on-call.
- `correlation_id`: khóa liên kết các event có liên quan trong cùng quá trình xử lý.
- `trace_id`: liên kết với request trace nếu sự cố có trace tương ứng.

Lưu mapping giữa các ID khi tích hợp. Một notification có thể bao gồm nhiều alert fingerprint; một incident có thể nhận nhiều notification cập nhật; một alert có thể firing và resolved nhiều lần theo các chu kỳ khác nhau. Hãy giữ `occurrence_id` hoặc ID vòng kích hoạt nếu cần phân biệt từng lần firing/resolved của cùng fingerprint.

Không giả định notification được gửi đồng nghĩa incident đã được tạo. Nếu provider tạo incident bất đồng bộ, event mapping có thể tới muộn. Lưu các trạng thái `notification.accepted`, `incident.created` và `incident.linked` riêng để điều tra khoảng trễ giữa các hệ thống.

## 10. Dùng lịch sử để đánh giá chất lượng vận hành

Event history cho phép tính các khoảng thời gian dựa trên mốc cụ thể. Một số chỉ số thường dùng:

| Chỉ số | Cách tính khái quát | Ý nghĩa |
|---|---|---|
| Time to detect (TTD) | Thời điểm alert firing trừ thời điểm tác động bắt đầu được xác định | Khả năng phát hiện sự cố |
| Notification latency | Thời điểm receiver/provider chấp nhận trừ thời điểm alert firing | Độ trễ đường truyền thông báo |
| MTTA (Mean Time to Acknowledge) | Thời điểm acknowledge trừ thời điểm incident được tạo hoặc page được gửi, theo định nghĩa đã chọn | Tốc độ tiếp nhận trách nhiệm |
| Time to engage | Thời điểm người trực bắt đầu hành động trừ thời điểm page được gửi | Thời gian từ thông báo tới hành động thực tế |
| MTTR (Mean Time to Resolve/Recover) | Thời điểm phục hồi hoặc resolved trừ thời điểm tác động bắt đầu, theo định nghĩa đã thống nhất | Khả năng khôi phục dịch vụ |
| Escalation rate | Số incident phải escalation chia cho tổng incident thuộc phạm vi | Chất lượng định tuyến và khả năng tiếp nhận |
| Delivery failure rate | Số delivery attempt thất bại chia cho tổng attempt | Độ tin cậy notification pipeline |

Các tổ chức có thể định nghĩa MTTR khác nhau: có nơi đo tới thời điểm service restored, có nơi đo tới khi incident đóng. Phải chọn một mốc thống nhất và lưu cả `resolved_at` lẫn `closed_at` nếu hai việc khác nhau. Không so sánh số liệu giữa các nhóm khi định nghĩa thời gian không giống nhau.

Không chỉ dùng giá trị trung bình. Phân bố p50, p90 hoặc p95 giúp thấy các incident chậm bất thường mà mean có thể che khuất. Phân đoạn theo severity, service, giờ trực, kênh gửi hoặc nguyên nhân delivery giúp tìm nơi cần cải thiện. Khi tính thời gian, xử lý event thiếu mốc, event đến muộn và clock skew; ghi rõ mẫu nào bị loại khỏi báo cáo.

## 11. Dùng timeline cho điều tra và postmortem

Khi xảy ra sự cố, đội trực cần dựng một timeline thống nhất từ các nguồn:

1. Thời điểm người dùng bắt đầu chịu tác động hoặc SLI bắt đầu suy giảm.
2. Thời điểm alert condition chuyển pending và firing.
3. Thời điểm Alertmanager nhận, group, route, silence hoặc inhibit alert.
4. Các lần gửi notification và phản hồi của receiver/provider.
5. Thời điểm incident được tạo, assigned, acknowledged và escalated.
6. Các hành động giảm thiểu như rollback, chuyển traffic, tắt feature flag hoặc khôi phục phụ thuộc.
7. Thời điểm SLI phục hồi, alert resolved và incident closed.

Timeline nên phân biệt sự kiện quan sát được với giả thuyết nguyên nhân. Ví dụ, “deployment hoàn tất lúc 10:02” là event; “deployment gây ra lỗi” là kết luận cần bằng chứng từ metrics, logs, traces và phạm vi tác động. Giữ source và correlation ID giúp người hậu kiểm truy ngược bằng chứng gốc.

Postmortem có thể dùng lịch sử để trả lời:

- Cảnh báo có phát hiện đúng tác động và đúng mức độ không?
- Điều kiện `for`, cửa sổ, grouping hoặc inhibition có làm chậm/che mất notification không?
- Receiver có lỗi, provider có nhận message, người trực có acknowledge đúng thời gian không?
- Escalation có tới đúng người dự phòng không?
- Runbook có hỗ trợ hành động đầu tiên không?
- Điều kiện resolved có phản ánh phục hồi thật hay chỉ là thiếu dữ liệu?
- Thay đổi nào sẽ giảm thời gian phát hiện, delivery latency hoặc thời gian khôi phục?

Không dùng event history để quy lỗi cá nhân chỉ vì một người acknowledge chậm. Cần xem lịch trực, khả năng nhận thông báo, mức độ rõ ràng của page, tải công việc, quyền xử lý và các điều kiện hệ thống. Mục tiêu là cải thiện quy trình và độ tin cậy, không tạo động cơ che giấu hoặc sửa lịch sử.

## 12. Bảo mật, quyền truy cập và thời gian lưu

Event history có thể chứa actor ID, tên đội, nội dung sự cố, liên kết dashboard và thông tin vận hành nhạy cảm. Cần áp dụng nguyên tắc tối thiểu quyền:

- Chỉ đội cần điều tra hoặc kiểm toán mới được đọc chi tiết lịch sử.
- Chỉ service identity được phép ghi event từ integration; không cho client tùy ý ghi event giả.
- Hạn chế sửa/xóa lịch sử; mọi thao tác quản trị phải có audit riêng.
- Che hoặc loại bỏ token, secret, dữ liệu cá nhân và payload không cần thiết trước khi ghi.
- Mã hóa khi truyền và khi lưu theo tiêu chuẩn hạ tầng.
- Đặt retention theo mục đích vận hành, hợp đồng và yêu cầu tuân thủ; archive dữ liệu cũ nếu cần giữ lâu.
- Kiểm tra backup/restore và khả năng replay event sau khi phục hồi.

Không nên giữ mọi payload vô thời hạn. Một chính sách có thể giữ event chi tiết trong thời gian cần cho điều tra, sau đó chuyển sang archive hoặc chỉ giữ metadata đã giảm nhạy cảm theo quy định. Thời hạn cụ thể phải do chủ sở hữu dữ liệu và chính sách tổ chức quyết định.

## 13. Kiểm thử tính đầy đủ và độ tin cậy của lịch sử

Kiểm thử không chỉ xác nhận event được ghi, mà còn xác nhận timeline có thể dựng lại chính xác:

1. **Kiểm tra chuyển trạng thái hợp lệ:** tạo alert pending, firing, resolved và incident open, acknowledged, escalated, closed; xác nhận mỗi thay đổi tạo đúng event.
2. **Kiểm tra event ID và idempotency:** gửi lại cùng event nhiều lần; xác nhận không nhân đôi trạng thái hoặc chỉ số thời gian.
3. **Kiểm tra thứ tự:** gửi event sequence 8 trước sequence 7; xác nhận snapshot không quay lùi và event cũ được ghi nhận để xử lý.
4. **Kiểm tra mất kết nối:** làm publisher hoặc broker tạm dừng; xác nhận outbox giữ event và publish lại sau khi phục hồi.
5. **Kiểm tra cập nhật nguyên tử:** mô phỏng lỗi giữa cập nhật snapshot và ghi event; xác nhận không có trạng thái thay đổi mà không có lịch sử tương ứng.
6. **Kiểm tra mapping:** group nhiều alert thành một notification và incident; xác nhận các ID được liên kết nhưng không bị ghi đè thành một ID chung.
7. **Kiểm tra timestamp:** tạo event đến muộn hoặc clock skew; xác nhận `occurred_at` và `recorded_at` được giữ riêng và timeline thể hiện đúng giới hạn dữ liệu.
8. **Kiểm tra replay:** dựng lại snapshot từ event history và so sánh với trạng thái hiện tại.
9. **Kiểm tra quyền:** xác nhận người không có quyền không thể đọc payload nhạy cảm hoặc sửa/xóa event.
10. **Kiểm tra retention/restore:** archive và khôi phục một khoảng dữ liệu thử; xác nhận timeline và chỉ số có thể truy vấn lại.
11. **Kiểm tra báo cáo:** tính MTTA, notification latency và MTTR trên một tập incident đã biết; đối chiếu thủ công các mốc thời gian.

Sau diễn tập, theo dõi event bị thiếu, duplicate, stale, ingest trễ, lỗi schema, khoảng sequence bị đứt và độ trễ consumer. Những tín hiệu này phản ánh sức khỏe của chính hệ thống lưu lịch sử; nếu event history ngừng hoạt động, khả năng audit và điều tra cũng suy giảm.

## 14. Mẫu đặc tả lịch sử chuyển trạng thái

Có thể dùng mẫu dưới đây khi thiết kế event schema hoặc tích hợp hệ thống cảnh báo:

```text
Đối tượng: alert / notification / incident
Nguồn phát event:
Danh sách event_type và state transition hợp lệ:
event_id và idempotency_key:
aggregate_id và sequence/version:
occurred_at và recorded_at:
actor_type / actor_id:
source và schema_version:
previous_state / new_state:
correlation_id / causation_id:
Liên kết alert fingerprint, group key, provider message ID và incident ID:
Quy tắc duplicate, out-of-order và late event:
Snapshot/projection và cách replay:
Outbox hoặc cơ chế đảm bảo ghi nhận:
Metric theo dõi event ingest, publish và consumer lag:
Quyền ghi, quyền đọc và audit thay đổi:
Trường nhạy cảm cần loại bỏ hoặc che:
Retention, archive, backup và restore:
Truy vấn timeline và báo cáo MTTA/MTTR:
Kịch bản kiểm thử và người sở hữu:
```

Trước khi đưa vào production, hãy xác nhận mọi chuyển trạng thái quan trọng đều tạo event có định danh và thời gian; lịch sử không bị ghi đè; duplicate và event đến sai thứ tự không làm sai snapshot; các ID liên kết được alert, notification và incident; quyền truy cập và retention được kiểm soát; và timeline có thể dùng để điều tra cũng như tính các chỉ số vận hành. Khi lịch sử đầy đủ và đáng tin cậy, đội vận hành có thể giải thích không chỉ cảnh báo đang ở trạng thái nào mà còn toàn bộ quá trình từ phát hiện tới phục hồi.
