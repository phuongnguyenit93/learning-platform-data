# Cách ly thao tác gửi thông báo hoặc gọi dịch vụ ngoài

> **Chương:** Công bố đầu ra  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một hệ thống xử lý giao dịch thanh toán từ broker. Khi gặp event `PAID`, pipeline chuẩn hóa dữ liệu, khử trùng lặp, làm giàu mã khu vực, cộng vào doanh thu theo cửa sổ năm phút, ghi một phiên bản kết quả vào cơ sở dữ liệu rồi gửi thông báo cho người phụ trách. Một lần triển khai đơn giản có thể làm tất cả trong một hàm:

```java
// PHẢN VÍ DỤ: minh họa sự ghép chặt giữa nghiệp vụ và side effect.
PaymentResult result = calculateAndWritePayment(event);
notificationClient.sendEmail(result);
ackSource(event);
```

Nếu `sendEmail` timeout sau khi cơ sở dữ liệu đã commit, liệu giao dịch chính đã thất bại? Có cần rollback kết quả đã ghi không? Nếu source giao lại event, việc gọi `calculateAndWritePayment` có làm doanh thu tăng lần nữa không? Nếu email đã được nhà cung cấp nhận nhưng phản hồi mạng mất, thử gửi lại có thể tạo hai email không?

Đó là lý do **cách ly thao tác gửi thông báo hoặc gọi dịch vụ ngoài** (*isolating outbound side effects*) là một phần quan trọng của thiết kế pipeline. Một công đoạn tính toán dữ liệu có thể đúng hoàn toàn nhưng hệ thống cuối vẫn không đáng tin nếu nó coi một lời gọi HTTP, SMTP, webhook hoặc API đối tác là bước đồng bộ không thể tách rời, rồi phản ứng sai khi dịch vụ ngoài chậm hoặc trả kết quả không rõ ràng.

**Nguyên tắc trung tâm:** xác định rõ **điểm commit của kết quả cốt lõi** và **nghĩa vụ thực hiện tác động ngoài**. Ghi ý định gửi bền vững khi cần, giao việc gửi cho một thành phần độc lập, có retry và idempotency theo hợp đồng, quan sát riêng trạng thái giao hàng, và chỉ công bố trạng thái toàn bộ đã hoàn tất khi **những nghĩa vụ thật sự bắt buộc** đã đạt.

Cách ly không có nghĩa mọi notification đều được phép mất, cũng không có nghĩa mọi cuộc gọi ngoài đều có thể đẩy sau transaction. Phải phân biệt **phụ thuộc cần để tính đúng kết quả** với **side effect sau khi kết quả đã có**, và phân biệt **best-effort** với **nghĩa vụ bắt buộc**.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt tính toán/biến đổi dữ liệu cốt lõi với I/O có side effect, và phân biệt `computed`, `committed`, `publication pending`, `sent/accepted`, `delivered`, `acknowledged`.
2. Giải thích vì sao gọi email/webhook/API ngay bên trong vòng lặp `Stream`, transaction DB hoặc lock của accumulator thường tạo lỗi lan truyền và rủi ro duplicate.
3. Nhận diện tác vụ bên ngoài nào là **bước cần trước commit** (ví dụ xác minh bắt buộc để ra quyết định) và tác vụ nào là **hậu xử lý** (notification, webhook, indexing, analytics).
4. Lựa chọn giao thức `afterCommit` đơn giản, durable queue, **transactional outbox**, idempotent consumer/inbox hoặc workflow/saga tùy SLA và khả năng mất dữ liệu.
5. Thiết kế message với `operationId`, `eventId`, `revision`, `outputVersion`, `recipient`, `policyVersion`, payload snapshot và trạng thái retry rõ ràng.
6. Viết ví dụ Java 17 dùng `record`, `Map`, `Set`, `BigDecimal` và mô phỏng outbox, delivery retry, lỗi trước gửi, mất phản hồi sau gửi và chống gửi trùng.
7. Giới hạn tài nguyên bằng queue hữu hạn, timeout, retry budget, backoff, circuit breaker, bulkhead và rate limit mà không chặn vô hạn pipeline chính.
8. Giữ đúng thứ tự theo entity/key hoặc revision, phối hợp checkpoint, batch manifest, event-time window, late correction và distributed ownership.
9. Thiết kế metric, đối soát, kiểm thử fault injection và runbook để chứng minh dữ liệu cốt lõi không bị nhân/mất khi dịch vụ thông báo không ổn định.

## 2. Hai luồng cần được tách về trách nhiệm

Một kiến trúc hữu ích chia thành:

- **Data-processing path:** nhận dữ liệu, parse, normalize, validate, dedup, join/enrich, group/aggregate, ghi kết quả và commit theo hợp đồng.
- **Outbound-effects path:** đọc một **ý định đã được ghi nhận**, gửi email, webhook hoặc gọi API bên ngoài; quản lý retry, trạng thái xác nhận và việc cần người vận hành can thiệp.

```mermaid
flowchart LR
    S["Source: file / broker / API"] --> P["Normalize · Validate · Dedup"]
    P --> A["Transform · Join · Aggregate"]
    A --> T["Business transaction"]
    T --> B["Committed business result"]
    T --> O["Outbox intent cùng transaction"]
    O --> W["Independent delivery worker"]
    W --> X["Email / webhook / partner API"]
    X --> R["Delivery acknowledgment / reconciliation"]
    B --> V["Report / downstream business reader"]
    R --> M["Delivery status & metrics"]
```

Đối với **transactional outbox**, hai nhánh `Business result` và `Outbox intent` phải được ghi **cùng một transaction** trong nguồn sự thật có hỗ trợ atomicity. Cổng đảm bảo ở đây là: *nếu kết quả cốt lõi commit, ý định gửi cũng tồn tại bền*. Cổng này **không chứng minh đã gửi** và không tự tạo transaction bao trùm dịch vụ email ở ngoài.

Nếu giao dịch cốt lõi không thể được thực hiện trong một storage hỗ trợ transaction cùng outbox, cần lựa chọn khác như durable log là nguồn sự thật, workflow orchestration, transactional sink của engine hoặc một giao thức reconciliation phù hợp. Chỉ gọi hai API liên tiếp rồi ghi chữ “atomic” không làm chúng thành atomic.

### Những câu hỏi phải chốt trước khi viết code

1. **Kết quả cốt lõi là gì?** Doanh thu, trạng thái đơn hàng, bảng kết quả phân tích, manifest báo cáo hay một event downstream?
2. **Ai cần biết điều gì?** Người dùng, dịch vụ tìm kiếm, kiểm toán, đối tác vận chuyển, hệ thống thanh toán?
3. **Nếu thông báo không đến, kết quả cốt lõi có còn hợp lệ không?**
4. **Nếu lời gọi ngoài tạo thêm một tác động tiền hoặc hàng hóa, có bắt buộc phải đưa nó vào trạng thái của workflow không?**
5. **Có thể retry không?** Dịch vụ nhận có hỗ trợ idempotency key hoặc tra cứu operation status không?
6. **Thế nào là hoàn tất?** Đã enqueue, nhà cung cấp đã nhận, khách đã xem, hay đối tác đã xác nhận nghiệp vụ?
7. **Thứ tự có quan trọng không?** Có cần revision 5 được xử lý sau revision 4 của cùng đơn hàng?
8. **Tồn đọng được giữ ở đâu và bao lâu?** RAM, outbox table, broker, object storage, DLQ có quota?
9. **Ai làm reconciliation?** Worker delivery, orchestrator, người vận hành hay đối tác?

## 3. Không phải mọi lời gọi dịch vụ ngoài đều là hậu xử lý

Một điểm thường bị bỏ sót: một pipeline có thể gọi bên ngoài **để tính kết quả** hoặc **để phát sinh tác động mới sau kết quả**. Hai trường hợp khác nhau về hợp đồng.

| Lời gọi | Vai trò | Hành vi khi lỗi |
| --- | --- | --- |
| Đọc snapshot bảng tỷ giá để tính tiền | Phụ thuộc để tính đúng kết quả | Không công bố số tiền chưa đủ dữ liệu; cache có version hoặc retry/fail theo policy |
| Tra thông tin sản phẩm để join | Phụ thuộc dữ liệu | Phân biệt lookup timeout với key không tồn tại |
| Kiểm tra quyền/fraud bắt buộc trước khi chấp nhận giao dịch | Điều kiện nghiệp vụ cốt lõi | Không tự cho qua khi service lỗi; trạng thái pending/unknown |
| Gửi email “báo cáo đã sẵn sàng” | Thường là side effect hậu commit | Có thể phát qua outbox mà không tính lại báo cáo |
| Gửi webhook cho đối tác đã đăng ký | Hậu commit nhưng có nghĩa vụ giao hàng theo SLA | Durable queue + retries + audit + endpoint policy |
| Ghi telemetry debug | Tác động phụ có loss policy | Sampling/drop theo chính sách, không làm sai business output |
| Ghi audit bắt buộc | Thành phần của bằng chứng nghiệp vụ | Thường cần commit bền cùng transaction/ledger hoặc protocol tương đương |
| Gọi cổng thanh toán để thu tiền | Tác động nghiệp vụ bên ngoài, không phải email phụ | Cần state machine, operation ID, idempotency và reconciliation; có thể là saga/workflow |
| Gọi dịch vụ vận chuyển để tạo đơn | Một bước orchestration có business side effect | Không đơn giản “fire and forget” nếu tạo đơn là nghĩa vụ bắt buộc |

**Tách luồng lỗi không đồng nghĩa hạ mức bảo đảm.** Nếu người dùng yêu cầu “đã thanh toán và đã đặt vận chuyển”, trạng thái toàn workflow chỉ được `COMPLETED` sau khi hai nghĩa vụ có bằng chứng tương ứng hoặc đã thực hiện compensation có kiểm chứng.

### Nên đưa điều kiện nào vào transaction cốt lõi?

Không nên giữ một transaction DB mở trong khi chờ mạng:

```text
BEGIN TRANSACTION
  UPDATE order
  CALL remote payment service  ← có thể timeout hoặc kéo dài
  INSERT audit
COMMIT
```

Đây là mẫu dễ gặp: giữ lock/kết nối DB lâu, nhưng transaction DB **không thể rollback tác động của API bên ngoài** chỉ bằng `ROLLBACK` cục bộ. Thay vào đó, hãy thiết kế một trạng thái `PAYMENT_PENDING`, ý định gọi `paymentOperationId` và một workflow rõ các trạng thái/compensation khi có yêu cầu đồng bộ nghiệp vụ phức tạp.

Với một phụ thuộc **chỉ đọc** cần trước tính toán, việc dùng snapshot/caching có version và timeout có thể hợp lý. Không được đẩy một lookup bắt buộc sang sau công bố, rồi vẫn tuyên bố dữ liệu đã được enrich đầy đủ.

## 4. Các mốc công bố: accepted, sent, delivered không giống nhau

Một cuộc gọi gửi thông báo có thể đi qua:

```text
BUSINESS_COMMITTED
  → INTENT_RECORDED
  → DELIVERY_PENDING
  → DISPATCHING
  → PROVIDER_ACCEPTED
  → DELIVERED / ACKNOWLEDGED (nếu có tín hiệu đáng tin)
  → CONSUMED / BUSINESS_CONFIRMED (nếu hợp đồng có bước này)
```

| Mốc | Bằng chứng thường có | Điều không được suy ra |
| --- | --- | --- |
| Business committed | DB transaction/manifest commit | Email/webhook đã gửi |
| Intent recorded | Outbox row hoặc durable message | Delivery worker đã nhận |
| Dispatching | Worker đã gọi client API | Remote đã áp dụng |
| Provider accepted | HTTP 2xx/SMTP acceptance/broker ack theo contract | Người nhận cuối chắc chắn đã đọc hoặc thực thi |
| Delivered | Callback/trạng thái từ provider, nếu đáng tin và có | Toàn bộ workflow nghiệp vụ đã hoàn tất |
| Business confirmed | Đối tác trả xác nhận một hành động nghiệp vụ | Source checkpoint/state đã đồng bộ nếu chưa có protocol |

**HTTP 200/202, SMTP accepted hoặc broker acknowledgment có thể chỉ nói về phạm vi của nhà cung cấp.** Email được server nhận không có nghĩa người dùng đã mở; webhook được HTTP endpoint nhận không chắc nghiệp vụ nội bộ của đối tác đã commit nếu endpoint của họ chỉ enqueue.

Một status tối giản cho outbox có thể là:

```text
PENDING → CLAIMED → ACCEPTED / RETRY_PENDING
                     ↘ DEAD_LETTER / MANUAL_REVIEW

COMMIT_UNKNOWN → QUERY_STATUS hoặc RETRY_IDEMPOTENT
```

`CLAIMED` thường cần lease/owner epoch với hạn; nếu worker chết trong lúc giữ lease, message phải được giao lại. Khi message được giao lại, consumer có thể thấy **ít nhất một lần**, vì không thể dựa vào việc claim một message là bảo đảm chỉ có một side effect ở remote.

## 5. Vì sao gọi network trực tiếp trong stream dễ sai?

Một cách viết “trông gọn”:

```java
events.parallelStream()
    .map(this::normalize)
    .filter(this::isPaid)
    .forEach(event -> notificationClient.send(event));
```

Đoạn code minh họa vấn đề; `events` và các hàm là API ứng dụng.

Các rủi ro:

- **Side effect lẫn trong transformation:** một lần chạy lại có thể gửi lại thông báo, dù kết quả phân tích đã có.
- **Thứ tự callback không bảo đảm:** `forEach` của parallel stream có thể gọi theo thứ tự khác encounter order.
- **Số request đồng thời khó kiểm soát:** common fork-join pool không phải là concurrency budget riêng cho dịch vụ email.
- **Blocking network ở thread tính toán:** worker tính toán bị giữ chờ socket, làm throughput và watermark lag xấu đi.
- **Một exception phá toàn bộ terminal operation:** vài request có thể đã gửi, vài request chưa gửi; không có ledger để phân biệt.
- **Không có durable intent:** process chết sau khi DB commit nhưng trước `forEach` thì thông báo có thể biến mất mãi.
- **Không biết commit outcome:** timeout có thể xảy ra sau khi remote đã áp dụng.
- **Khó test:** phép tính tiền và HTTP retries bị kết dính trong cùng một function.

### Dùng `forEachOrdered` có giải quyết được không?

Không. Với ordered stream, `forEachOrdered` có thể bảo đảm **thứ tự gọi action** theo encounter order, nhưng nếu action chỉ enqueue request bất đồng bộ rồi trả về, **thứ tự commit ở remote** vẫn có thể khác. Nó cũng không biến một lời gọi side effect thành giao dịch atomic hoặc cho phép replay an toàn.

### Không phải Stream API là vấn đề

Java Collections và Stream API rất phù hợp cho các phép:

```java
List<NotificationIntent> intents = events.stream()
    .map(this::validateAndNormalize)
    .filter(this::shouldNotify)
    .map(this::makeImmutableIntent)
    .toList();
```

Ở đây các hàm minh họa nên **thuần hoặc không có side effect ngoại vi**. `toList()` tạo danh sách kết quả theo encounter order của ordered stream nhưng không tự lưu bền. **Bước lưu intent** phải là một hoạt động có ownership, transaction/idempotency và giới hạn tài nguyên rõ, không phải một tác dụng phụ vô hình của `map`.

## 6. Các phương án cách ly và mức bảo đảm

| Thiết kế | Lợi ích | Khoảng lỗi cần xét | Phù hợp khi |
| --- | --- | --- | --- |
| Gọi trực tiếp đồng bộ sau DB commit | Dễ viết, ít hạ tầng | Crash giữa commit và call → mất thông báo; timeout có duplicate | Thử nghiệm hoặc nghĩa vụ được phép best-effort |
| Đăng callback `afterCommit` trong process | Không gọi trước khi DB commit | Process có thể chết sau commit trước callback; không durable | Tối ưu latency phụ, **không** dùng làm bằng chứng giao hàng bắt buộc |
| Ghi vào queue RAM | Giảm blocking ở request thread | Crash mất queue; queue đầy | Telemetry/thông báo có loss policy rõ |
| Ghi vào broker durable **sau** DB commit | Có thể retry và scale delivery | Dual-write gap: DB commit rồi chết trước khi publish broker | Có reconciliation/outbox hoặc mất message được chấp nhận |
| **Transactional outbox** | Business result và delivery intent cùng transaction | Delivery có thể lặp, vẫn cần idempotent consumer | Workflow cần không mất ý định gửi sau business commit |
| Transactional outbox + idempotent receiver | Recovery an toàn hơn với retry và lost ack | Không đảm bảo mọi API ngoài hỗ trợ atomic/idempotency | Webhook/integration có operation ID |
| Workflow/saga với compensation | Theo dõi chuỗi business actions ngoài | Compensation không luôn đảo ngược hoàn toàn | Payment, shipping, reservation nhiều dịch vụ |
| Engine transaction/source-sink protocol | Phối hợp source position/state/output | Phụ thuộc semantics của connector/sink | Streaming có checkpoint và transactional sink phù hợp |

**Chọn phương án theo hợp đồng, không chọn outbox cho mọi log debug.** Outbox có chi phí storage, polling, retention, idempotency, vận hành và phân loại lỗi. Với dữ liệu cốt lõi hoặc nghĩa vụ thông báo quan trọng, chi phí ấy có thể đáng.

### “Lưu vào outbox” không phải “đã gửi”

Ghi intent chỉ đảm bảo một công việc giao hàng đã được **lên lịch bền**, không xác nhận remote đã nhận. Với hệ thống cần báo cho người dùng, nên hiển thị trạng thái riêng như `REPORT_READY` và `NOTIFICATION_PENDING`, không đổi report thành `FAILED` chỉ vì email tạm chậm nếu hợp đồng cho phép.

## 7. Transactional outbox: mô hình trách nhiệm

Một transaction cốt lõi điển hình:

```sql
-- SQL minh họa, cú pháp upsert/constraint tùy DB.
BEGIN;

INSERT INTO processed_events
    (tenant_id, event_id, revision, amount, rule_version)
VALUES
    (:tenant, :event_id, :revision, :amount, :rule_version);

UPDATE business_totals
SET amount_total = amount_total + :amount
WHERE tenant_id = :tenant AND region = :region;

INSERT INTO notification_outbox
    (operation_id, event_id, revision, channel, payload,
     status, created_at)
VALUES
    (:operation_id, :event_id, :revision, :channel,
     :immutable_payload, 'PENDING', :now);

COMMIT;
```

Đây là phác thảo minh họa **không thể chạy nguyên trạng**, vì giả định đã có bảng, constraint, xử lý duplicate và cú pháp phù hợp. Production phải đặt unique constraint hoặc inbox/idempotency logic cho **logical contribution** và xử lý trường hợp `processed_events` đã tồn tại; không được để replay chạy `UPDATE total += amount` lại nếu `INSERT` chỉ bị bỏ qua. Transaction phải gắn **đúng một kết quả nghiệp vụ** với **các intent đã được xác định**.

### Những cột quan trọng

| Trường | Vai trò |
| --- | --- |
| `operationId` | ID logic của một hành động gửi; giữ nguyên qua retry |
| `tenantId, eventId, revision` | Danh tính sự kiện và phiên bản nghiệp vụ |
| `sourcePosition` | Namespace nguồn: source, partition, offset hoặc file row |
| `channel` | Email, webhook, SMS, search-index, partner API |
| `recipientId/destinationId` | Người nhận/dịch vụ đích có scope hợp lệ |
| `payloadVersion` | Phiên bản cấu trúc dữ liệu outbound |
| `businessOutputVersion` | Version của kết quả mà thông báo tham chiếu |
| `payloadSnapshot/ref` | Nội dung bền hoặc reference bất biến để tái lập |
| `status` | PENDING, CLAIMED, RETRY_PENDING, SENT, DEAD_LETTER... |
| `attemptCount, nextAttemptAt` | Retry có ngân sách và lịch |
| `leaseOwner, leaseUntil, ownerEpoch` | Điều phối nhiều delivery worker |
| `providerMessageId` | Bằng chứng provider accepted nếu có |
| `createdAt, lastErrorCode` | Observability, cảnh báo, audit |
| `retentionUntil` | Thời gian cần giữ phục vụ replay/đối soát |

Không dùng `attemptId` làm `operationId` vì một retry tạo attempt mới nhưng phải chỉ đại diện **một nghĩa vụ giao hàng logic**. Có thể xây deterministic ID theo `(tenant,eventId,revision,channel,recipient,notificationType)` và version policy, với quy tắc tránh trùng nhưng không làm mất thông báo mới hợp lệ.

### Payload snapshot và dữ liệu thay đổi

Outbox nên giữ nội dung đã được quyết định **đúng theo thời điểm commit**, hoặc một reference tới snapshot có version bất biến. Nếu delivery worker tải “trạng thái mới nhất” và lắp email dựa trên dữ liệu hiện tại mà không xét revision, một sự kiện cũ đang retry có thể gửi nội dung của revision mới và làm người nhận hiểu sai lịch sử.

Ngược lại, không phải lúc nào cũng nên sao chép toàn bộ dữ liệu nhạy cảm vào outbox. Có thể lưu ID, commit/version và tra nguồn có quyền truy cập phù hợp; nhưng cần bảo đảm snapshot còn tồn tại trong suốt replay horizon.

### Khi nào cập nhật status SENT?

Chỉ khi provider trả xác nhận theo phạm vi đã công bố, hoặc workflow xác minh được hành động qua operation status. Nếu timeout và không có idempotency, phải giữ trạng thái **UNKNOWN** chứ không tự gọi SENT hoặc UNSENT chắc chắn.

## 8. Java 17: kết quả cốt lõi không bị ảnh hưởng khi thông báo lỗi

Ví dụ độc lập minh họa một transaction và outbox **trong RAM**, không kết nối DB, SMTP hoặc HTTP thật. Dữ liệu gồm bốn giao dịch, ba `PAID` và một `CANCELLED`. Mỗi giao dịch `PAID` tạo một `Intent` bền **trong mô hình**; `CANCELLED` chỉ lưu quyết định xử lý.

Chuỗi sự kiện:

1. Core xử lý cả bốn record và tạo outbox cho ba giao dịch `PAID`.
2. Delivery worker gửi `e1` nhưng dịch vụ ngoài lỗi **trước khi ghi nhận**; intent vẫn pending.
3. `e2` được dịch vụ ngoài ghi nhận nhưng phản hồi thất lạc (**unknown outcome**); intent vẫn pending.
4. `e4` gửi thành công; intent được đánh dấu sent.
5. Ở đợt sau, `e1` gửi thành công, `e2` được retry cùng ID và remote nhận diện duplicate, trả xác nhận an toàn.
6. Kết quả doanh thu cốt lõi không đổi trong toàn bộ quá trình gửi.

**Giới hạn:** `Store`, `Outbox` và `SimulatedRemote` là state in-memory trong một JVM. `synchronized` trong demo chỉ đồng bộ các lời gọi trong process, **không đảm bảo atomic transaction, fsync hoặc survives-crash**. Dịch vụ ngoài giả lập có dedup theo operation ID; email/SMS/HTTP endpoint thật có thể không hỗ trợ điều đó. Ví dụ chứng minh **cách phân tách trách nhiệm và kết quả retry**, không hứa exactly-once end-to-end.

Lưu thành `IsolatedOutboundEffectsDemo.java` và chạy trên Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class IsolatedOutboundEffectsDemo {
    enum DecisionType { PAID, REJECTED }

    record Event(
        String eventId, String region,
        String status, BigDecimal amount
    ) {
        Event {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(status, "status");
            Objects.requireNonNull(amount, "amount");

            if (!eventId.matches("[a-z0-9-]{1,32}")
                    || !Set.of("HCM", "HN").contains(region)
                    || !Set.of("PAID", "CANCELLED").contains(status)
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Bad event");
            }
            amount = amount.setScale(
                2, RoundingMode.UNNECESSARY);
        }
    }

    record Decision(Event event, DecisionType type) {}

    record Intent(
        String operationId,
        String eventId,
        String channel,
        String payload,
        long revision
    ) {
        Intent {
            Objects.requireNonNull(operationId, "operationId");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(channel, "channel");
            Objects.requireNonNull(payload, "payload");
        }
    }

    static final class Store {
        private final Map<String, Decision> decisions =
            new LinkedHashMap<>();
        private final Map<String, Intent> outbox =
            new LinkedHashMap<>();
        private final Set<String> sent = new HashSet<>();
        private final Map<String, BigDecimal> totals =
            new HashMap<>();

        // Atomic NỘI BỘ đối với các thread gọi cùng Store,
        // KHÔNG phải DB transaction/durable commit thật.
        synchronized void apply(Event event) {
            Decision existing = decisions.get(event.eventId());
            if (existing != null) {
                if (!existing.event().equals(event)) {
                    throw new IllegalStateException(
                        "Conflicting logical event");
                }
                return; // Replay cùng event: không cộng lại.
            }

            DecisionType type = event.status().equals("PAID")
                ? DecisionType.PAID
                : DecisionType.REJECTED;

            if (type == DecisionType.PAID) {
                BigDecimal next = totals.getOrDefault(
                    event.region(), BigDecimal.ZERO)
                    .add(event.amount());

                String operationId =
                    "notify:v1:" + event.eventId();
                Intent intent = new Intent(
                    operationId,
                    event.eventId(),
                    "WEBHOOK",
                    "Paid:" + event.eventId()
                        + ":" + event.amount(),
                    1L
                );

                totals.put(event.region(), next);
                outbox.put(operationId, intent);
            }

            decisions.put(
                event.eventId(), new Decision(event, type));
        }

        synchronized List<Intent> pending() {
            return outbox.values().stream()
                .filter(intent ->
                    !sent.contains(intent.operationId()))
                .toList();
        }

        synchronized void markSent(String operationId) {
            if (!outbox.containsKey(operationId)) {
                throw new IllegalStateException(
                    "Unknown notification operation");
            }
            sent.add(operationId);
        }

        synchronized int decisionCount() {
            return decisions.size();
        }

        synchronized int paidCount() {
            return (int) decisions.values().stream()
                .filter(d -> d.type() == DecisionType.PAID)
                .count();
        }

        synchronized int pendingCount() {
            return outbox.size() - sent.size();
        }

        synchronized Map<String, BigDecimal> totals() {
            return Map.copyOf(totals);
        }
    }

    static final class ServiceUnavailable
            extends RuntimeException {
        ServiceUnavailable() {
            super("Injected error before delivery");
        }
    }

    static final class OutcomeUnknown
            extends RuntimeException {
        OutcomeUnknown() {
            super("Injected lost delivery response");
        }
    }

    static final class SimulatedRemote {
        private final Map<String, Intent> delivered =
            new LinkedHashMap<>();
        private final Set<String> failBeforeOnce =
            new HashSet<>();
        private final Set<String> loseAckAfterOnce =
            new HashSet<>();
        int calls;
        int duplicatesPrevented;

        void injectFailBefore(String operationId) {
            failBeforeOnce.add(operationId);
        }

        void injectLostAckAfter(String operationId) {
            loseAckAfterOnce.add(operationId);
        }

        void send(Intent intent) {
            calls++;
            Intent previous = delivered.get(intent.operationId());

            if (previous != null) {
                if (!previous.equals(intent)) {
                    throw new IllegalStateException(
                        "Conflicting operation payload");
                }
                duplicatesPrevented++;
                return; // Remote chấp nhận retry idempotent.
            }

            if (failBeforeOnce.remove(intent.operationId())) {
                throw new ServiceUnavailable();
            }

            // Mô phỏng provider đã nhận thao tác.
            delivered.put(intent.operationId(), intent);

            if (loseAckAfterOnce.remove(intent.operationId())) {
                throw new OutcomeUnknown();
            }
        }

        int deliveredUnique() {
            return delivered.size();
        }
    }

    static final class DeliveryWorker {
        int transientFailures;
        int unknownResponses;
        int acknowledged;

        void dispatchOnce(Store store, SimulatedRemote remote) {
            // Chỉ đọc pending intent đã tồn tại;
            // KHÔNG tính lại/tái áp dụng business event.
            for (Intent intent : store.pending()) {
                try {
                    remote.send(intent);
                    store.markSent(intent.operationId());
                    acknowledged++;
                } catch (ServiceUnavailable transientError) {
                    transientFailures++;
                    // Giữ PENDING cho đợt retry sau.
                } catch (OutcomeUnknown unknown) {
                    unknownResponses++;
                    // Không tự markSent vì response mất.
                }
            }
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Store store = new Store();
        List<Event> input = List.of(
            new Event("e1", "HCM", "PAID",
                new BigDecimal("100.00")),
            new Event("e2", "HN", "PAID",
                new BigDecimal("50.00")),
            new Event("e3", "HCM", "CANCELLED",
                new BigDecimal("0.00")),
            new Event("e4", "HCM", "PAID",
                new BigDecimal("20.00"))
        );

        // Business commit TRƯỚC mọi lời gọi ngoài.
        input.forEach(store::apply);
        check(store.decisionCount() == 4
                && store.paidCount() == 3
                && store.pendingCount() == 3,
            "Wrong business/outbox state");

        Map<String, BigDecimal> baseline =
            store.totals();
        check(baseline.get("HCM").compareTo(
                new BigDecimal("120.00")) == 0
                && baseline.get("HN").compareTo(
                    new BigDecimal("50.00")) == 0,
            "Wrong committed revenue");

        SimulatedRemote remote = new SimulatedRemote();
        remote.injectFailBefore("notify:v1:e1");
        remote.injectLostAckAfter("notify:v1:e2");

        DeliveryWorker worker = new DeliveryWorker();
        worker.dispatchOnce(store, remote);

        // e1: fail trước nhận; e2: đã nhận nhưng ack mất;
        // e4: đã nhận và local markSent.
        check(store.pendingCount() == 2
                && remote.deliveredUnique() == 2,
            "Wrong first delivery round");

        System.out.println(
            "Core committed: records=4, paid=3");
        System.out.println(
            "After first delivery: pending=2, delivered=2");

        // Retry chỉ thao tác ngoài, không replay revenue.
        worker.dispatchOnce(store, remote);
        check(store.pendingCount() == 0
                && remote.deliveredUnique() == 3,
            "Expected three unique delivered operations");

        check(remote.calls == 5
                && remote.duplicatesPrevented == 1
                && worker.transientFailures == 1
                && worker.unknownResponses == 1,
            "Wrong delivery/retry accounting");

        // Replay event cốt lõi được dedup theo eventId.
        store.apply(input.get(0));
        check(store.totals().equals(baseline),
            "Notification failures changed business result");

        boolean conflict = false;
        try {
            store.apply(new Event(
                "e2", "HN", "PAID",
                new BigDecimal("60.00")));
        } catch (IllegalStateException expected) {
            conflict = true;
        }
        check(conflict, "Payload conflict must be detected");
        check(store.totals().equals(baseline),
            "Conflict must not change revenue");

        System.out.println(
            "After recovery: pending=0, delivered=3");
        System.out.println(
            "Delivery calls=5, transient=1, unknown=1, "
                + "deduplicated=1");
        System.out.println(
            "Revenue HCM=120.00 HN=50.00");
        System.out.println("Business isolation: PASS");
    }
}
```

Kết quả dự kiến (thứ tự cố định của chương trình mô phỏng):

```text
Core committed: records=4, paid=3
After first delivery: pending=2, delivered=2
After recovery: pending=0, delivered=3
Delivery calls=5, transient=1, unknown=1, deduplicated=1
Revenue HCM=120.00 HN=50.00
Business isolation: PASS
```

### 8.1. Đối soát hai luồng khác nhau

Đối với business result:

\[
N_{\text{business input}}
= N_{\text{PAID}}+N_{\text{REJECTED}}
=3+1=4.
\]

Trong ví dụ, ba `PAID` có hai khoản HCM là `100.00` và `20.00`, một khoản HN là `50.00`. Tổng HCM `120.00` và HN `50.00` không thay đổi khi nhà cung cấp thông báo lỗi.

Đối với delivery:

\[
N_{\text{intents}}
=N_{\text{sent confirmed}}
+N_{\text{pending}}
\]

trong một snapshot đã phân loại hết, không có message bị dead-letter hay bị hủy theo policy. Sau vòng đầu, ba intent có **một** `SENT` và **hai** `PENDING`, dù remote đã nhận hai thao tác. Sau vòng hai, cả ba được xác nhận trong mô hình.

**Remote calls không phải số notification unique.** Có năm lời gọi và ba operation được remote nhận duy nhất; không thể coi hai lời gọi thêm là hai giao dịch mới.

### 8.2. Vì sao mất phản hồi vẫn giữ PENDING?

Remote đã ghi `notify:v1:e2`, nhưng client chỉ thấy `OutcomeUnknown`. Không có bằng chứng từ client rằng nhà cung cấp đã nhận, nên worker không được `markSent` theo phỏng đoán. Lần sau nó gửi lại **cùng operation ID**; remote giả lập chặn duplicate và trả xác nhận. Đây là hợp đồng **idempotent receiver** được mô hình hóa, không phải khả năng mặc định của mọi email service.

Nếu provider không có dedup, lần thứ hai có thể gửi ra hai email. Khi đó hệ thống thường chỉ hứa **at-least-once delivery attempts**, hoặc cần một API có operation status/idempotency, hoặc chấp nhận rủi ro trùng và có quy trình giảm thiểu.

### 8.3. Không nhầm Java `synchronized` với transaction bền

`Store.apply` cập nhật nhiều map trong một critical section trong cùng JVM, nhưng không có transaction log, rollback, durable storage hoặc recovery sau crash. Nếu có exception/kill giữa các lần cập nhật, trạng thái có thể dở dang. Trong production, dùng transaction thực để commit **business decision + outbox intent cùng lúc**, đồng thời có unique constraint cho logical event và operation.

### 8.4. Một business event có thể tạo nhiều channel

Trong demo mỗi `PAID` có một webhook. Production có thể cần:

```text
eventId=e1, revision=1:
  operationId=email:e1:v1:recipient-A
  operationId=webhook:e1:v1:partner-B
  operationId=index:e1:v1:search
```

Mỗi operation có lifecycle/ack riêng. Không được để email thành công khiến webhook bị đánh dấu thành công. Nếu webhook quan trọng còn email là optional, trạng thái tổng hợp cần phản ánh đúng điều kiện hoàn tất của nghiệp vụ.

## 9. Idempotency: tránh gửi trùng khi retry và crash

Bản chất của giao hàng qua hai hệ riêng biệt thường có một khoảng không thể biết:

```text
Worker gửi request → remote thực hiện
                  → remote gửi ACK
                  → ACK bị mất
```

Sau timeout, worker không biết remote đã thực hiện hay chưa. Chọn không retry có thể mất thông báo; retry mù có thể nhân tác động. Một cơ chế mạnh cần **danh tính logic** cho operation và khả năng tra/idempotent apply ở phía nhận.

### Các lớp identity khác nhau

| Danh tính | Cách dùng | Không được nhầm với |
| --- | --- | --- |
| `eventId/revision` | Sự kiện nghiệp vụ cần công bố | ID của request attempt |
| `notificationOperationId` | Một nghĩa vụ gửi cụ thể đến một recipient/channel | Mỗi lần scheduler chạy |
| `deliveryAttemptId` | Một lượt HTTP/SMTP/broker send | Logical notification mới |
| `providerMessageId` | Mã provider trả về theo API | Business event ID nếu provider tự sinh ngẫu nhiên |
| `sourcePosition` | Nguồn và offset/file record | Identity xuyên partition |
| `ownerEpoch` | Quyền worker claim/gửi | ID payload |
| `outputVersion` | Snapshot báo cáo/kết quả được tham chiếu | Processing timestamp |

Đặt `operationId` ổn định xuyên retry, gắn với recipient và loại notification. Nếu cần gửi **một thông báo mới** cho revision mới, ID phải thay đổi theo version/nghĩa vụ. Nếu event đã được replay cùng revision, ID không đổi.

### Idempotency ở bên gửi chưa đủ

Bên gửi lưu `SENT` sau HTTP 200 giúp tránh gửi lại những bản đã xác nhận. Nhưng nếu HTTP 200 bị mất, bên gửi không biết đã SENT; nó có thể retry. **Bên nhận** hoặc giao thức dịch vụ ngoài phải giúp nhận diện operation lặp nếu cần tránh tác động trùng.

Ví dụ DB phía nhận:

```sql
BEGIN;
INSERT INTO inbox_operations(operation_id, payload_hash)
VALUES (:operation_id, :payload_hash)
ON CONFLICT (operation_id) DO NOTHING;

-- Chỉ áp dụng tác động nếu đây là lần chấp nhận mới,
-- và phải nằm trong CÙNG transaction.
COMMIT;
```

Đây chỉ là **phác thảo khái niệm**, không phải code tự hoàn chỉnh: phải thực sự kiểm tra kết quả insert, kiểm tra conflict cùng ID khác payload và áp dụng business effect trong cùng transaction. Nếu làm `INSERT` xong rồi `UPDATE business` ở transaction khác, vẫn có khoảng lỗi.

### Tác vụ nào không thể làm idempotent đơn giản?

Một email đã được chuyển tới người nhận không thể “thu hồi khỏi hộp thư” chỉ bằng xóa flag nội bộ. Tương tự, API tạo vận đơn hoặc trừ tiền nếu không hỗ trợ operation ID có thể không cho đảm bảo exactly-once effect từ client. Khi không có cơ chế phía nhận, phải công bố giới hạn bảo đảm và dùng reconciliation/manual review cho trường hợp commit unknown.

## 10. Claim/lease outbox để nhiều worker cùng gửi

Khi outbox có hàng triệu message, một delivery worker có thể không đủ. Nhiều worker cùng poll đòi hỏi giao thức **claim** để tránh gửi cùng bản trong điều kiện bình thường:

1. Chọn message `PENDING` hoặc `RETRY_PENDING` đã đến `nextAttemptAt`.
2. Claim bằng transaction/atomic update có `leaseOwner`, `leaseUntil` và `ownerEpoch`.
3. Worker chỉ gửi nếu lease còn hiệu lực theo protocol.
4. Sau xác nhận, cập nhật `SENT` với provider receipt.
5. Nếu worker chết, lease hết hạn và message được giao lại cho worker khác.
6. Nếu worker cũ vẫn trả callback muộn, dùng owner epoch/fencing để chặn cập nhật trạng thái stale.

**Lease không ngăn tuyệt đối hai HTTP request cùng đến remote.** Worker cũ có thể đã gửi khi lease hết hạn; worker mới gửi lại. Do đó vẫn cần idempotency của operation ở phía nhận hoặc chấp nhận at-least-once.

### Không giữ DB lock khi gọi remote

Một anti-pattern:

```text
BEGIN TX
SELECT outbox FOR UPDATE
HTTP POST (đợi 30 giây)
UPDATE outbox SET status='SENT'
COMMIT
```

Gọi network bên trong transaction làm lock/kết nối DB bị giữ dài, tăng deadlock, giảm throughput và có thể tạo dây chuyền timeout. Thiết kế thường là **claim ngắn → commit lease → gọi remote → transaction ngắn cập nhật trạng thái**.

Có thể dùng `SKIP LOCKED` hoặc optimistic CAS/version ở các DB hỗ trợ, nhưng phải hiểu semantics và không phụ thuộc vào một cú pháp SQL duy nhất trong bài toán phân tán.

### Tránh mất thông báo vì worker chết

Mọi message chưa có quyết định delivery terminal cần ở storage bền cho đến khi có xác nhận đủ nghĩa vụ hoặc chính sách xử lý lỗi cuối rõ. Không đặt toàn bộ backlog chỉ ở một queue RAM hoặc future list.

## 11. Timeout, retry, backoff và trạng thái không xác định

Một delivery attempt thường có timeout kết nối, timeout đọc và deadline tổng. Sau timeout:

- **Thất bại được chứng minh trước khi remote nhận**: có thể retry khi action phù hợp.
- **Remote trả 429/503 theo contract**: retry có giới hạn, tôn trọng `Retry-After`/rate limit.
- **Remote trả 4xx không retryable**: đánh dấu lỗi cấu hình/payload/auth, sửa trước khi retry.
- **Response mất sau khi request gửi**: outcome có thể unknown; cần status query/idempotent retry hoặc escalation.
- **Remote trả 2xx nhưng payload/receipt không hợp lệ**: không mặc định business confirmation nếu contract đòi receipt cụ thể.

### Backoff theo ngân sách

Công thức minh họa:

\[
d_n=\min(d_{\max},d_0\,2^{n-1})+\operatorname{jitter}_n.
\]

Cần ghi rõ `maxAttempts` có tính lần đầu hay không, deadline tổng, retention, per-destination limits và cách xử lý hết budget. Jitter giảm việc toàn bộ worker retry cùng lúc. Không retry vô hạn vì một endpoint đang từ chối xác thực hoặc URL đã bị xóa.

### Phân loại hậu quả khi hết retry

| Kết quả | Ví dụ | Xử lý |
| --- | --- | --- |
| `RETRY_PENDING` | 503 tạm, còn ngân sách và retention | Backoff, cho cơ hội phục hồi |
| `PERMANENT_FAILURE` | Recipient invalid, payload contract sai | Dead-letter/manual review theo SLA |
| `COMMIT_UNKNOWN` | Mất response sau HTTP POST | Tra status hoặc retry idempotent |
| `CANCELLED_BY_POLICY` | Người nhận rút đăng ký trước khi gửi | Ghi lý do có version; không giữ retry vô hạn |
| `SENT` | Provider xác nhận theo contract | Giữ receipt đủ thời gian đối soát |
| `BUSINESS_CONFIRMED` | Đối tác đã hoàn tất tác vụ nghiệp vụ | Trạng thái khác SENT nếu workflow cần |

Không cho `FAILED` ở kênh email tự đổi transaction thanh toán sang `FAILED` nếu payment đã commit và notification không phải điều kiện hoàn tất cốt lõi. Nếu thông báo bắt buộc về pháp lý, nó vẫn là một **nghĩa vụ chưa hoàn thành**, nhưng phải thể hiện bằng trạng thái phù hợp thay vì giả vờ rollback một giao dịch không thể rollback.

## 12. Bulkhead, circuit breaker và bounded queue

**Cách ly logic cần đi kèm cách ly tài nguyên.** Nếu mọi notification gọi chung một pool với xử lý dữ liệu, dịch vụ email chậm có thể chiếm hết thread/kết nối, khiến các công đoạn parse/join/commit bị tắc.

Một cấu hình thường có:

- Executor hoặc worker group **riêng** cho outbound delivery.
- `maxInFlight` trên từng channel/recipient/tenant.
- Queue/broker durable có `maxPendingRecords` và quota bytes/age.
- Timeout, circuit breaker và retry budget theo từng dependency.
- Giới hạn connection pool, DNS/TLS concurrency, socket và CPU.
- Worker có phép dừng/cancel rõ ràng, không block vô hạn trong `put`.
- Ưu tiên/fair scheduling để một recipient chậm không chặn tất cả recipient khác.

### Java 17: giới hạn lời gọi ngoài bằng `Semaphore`

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore slots = new Semaphore(8);

boolean permitted = slots.tryAcquire(
    200, TimeUnit.MILLISECONDS);

if (!permitted) {
    // Không xóa outbox intent chỉ vì hết slot.
    // Lên lịch lại hoặc giữ message PENDING.
    return;
}

try {
    sendWithTimeoutAndIdempotency(intent);
} finally {
    slots.release();
}
```

Đoạn snippet là **minh họa theo ngữ cảnh**: `intent` và `sendWithTimeoutAndIdempotency` do ứng dụng định nghĩa; `return` phải nằm trong method. `Semaphore` chỉ giới hạn concurrency, không giới hạn queue chờ nếu scheduler cứ tạo thêm task mới. Cần giới hạn cả số message đã claim và số `Future` đang chờ.

### Backpressure ở đâu?

Nếu outbox tăng nhanh hơn tốc độ remote xử lý lâu dài, local queue hoặc storage cuối cùng sẽ đầy. Một số lựa chọn:

- Tăng khả năng delivery trong giới hạn rate limit thật của provider.
- Coalesce thông báo theo key/version **nếu** hợp đồng cho phép: ví dụ UI chỉ cần snapshot trạng thái mới nhất.
- Drop log debug theo loss policy nhưng **không** drop hóa đơn/audit bắt buộc.
- Throttle/admission rejection ở upstream nếu nghĩa vụ thông báo bắt buộc và không còn capacity.
- Đưa ra durable broker/spill có quota với retention, kiểm tra backlog age.
- Tách channel quan trọng khỏi channel best-effort để lỗi không lan.

Không thể hứa “không bao giờ mất message” với storage hữu hạn và producer không thể dừng khi input vượt throughput dài hạn. Phải định nghĩa hành vi khi **mọi quota đều đầy**.

## 13. Thứ tự thông báo và revision của cùng entity

Một đơn hàng có thể đi qua:

```text
revision 1: CREATED
revision 2: PAID
revision 3: CANCELLED
```

Nếu gửi các webhook bằng nhiều worker, revision 3 có thể tới đối tác trước revision 2. Một email “đã thanh toán” có thể tới người nhận sau email “đơn đã hủy”.

Có vài lựa chọn:

1. **Không yêu cầu thứ tự:** mỗi notification có version, consumer áp dụng last-write-wins theo revision đáng tin hoặc chỉ cập nhật UI khi version mới hơn.
2. **Thứ tự theo entity:** partition/queue theo `orderId` và chỉ dispatch revision kế tiếp sau khi đã có đủ điều kiện cho revision trước.
3. **Event log đầy đủ:** consumer phải nhận mọi sự kiện tuần tự; giữ offset/sequence và retry theo tiền tố.
4. **Snapshot mới nhất:** chỉ giữ trạng thái cuối, chấp nhận mất lịch sử trung gian theo hợp đồng.

**Không dùng arrival/completion time làm thứ tự nghiệp vụ.** Một webhook revision 2 hoàn thành sau revision 3 không làm revision 2 trở thành bản mới.

### Theo key không bằng toàn cục

Thông báo của `order-A` có thể phải tuần tự, còn `order-B` độc lập và được gửi song song. Bắt cả outbox đợi một retry chậm của order A trước khi gửi order B tạo head-of-line blocking không cần thiết.

### Khi một notification bị huỷ

Nếu nghiệp vụ hủy thông báo revision 1 vì revision 2 đã thay thế, lưu trạng thái `SUPERSEDED` hoặc `CANCELLED_BY_POLICY` với reason/version. Không im lặng xóa để metric “pending” thấp đi, đặc biệt khi hợp đồng có audit nghĩa vụ gửi.

## 14. Batch: chỉ tạo thông báo sau khi báo cáo publish hợp lệ

Một batch cuối ngày có thể tạo 20 output part. Nếu worker gửi email “báo cáo đã sẵn sàng” sau khi part thứ 19 xong nhưng manifest final chưa commit, người dùng có thể bấm vào một báo cáo thiếu dữ liệu.

Thiết kế hợp lý:

```mermaid
flowchart TD
    I["Input manifest / source snapshot"] --> P["Parse · Validate · Transform"]
    P --> S["Stage all output parts"]
    S --> V{"Count, amount, schema, versions PASS?"}
    V -->|Không| F["FAILED / INCOMPLETE"]
    V -->|Có| C["Commit publish manifest vN"]
    C --> O["Outbox: report-ready(vN)"]
    O --> D["Delivery worker: email/webhook"]
    D --> R["Provider receipt / retry"]
```

Để tránh khoảng lỗi “publish manifest thành công rồi chết trước khi tạo outbox intent”, có thể ghi intent cùng transaction với publication metadata khi storage hỗ trợ. Nếu manifest nằm trong object store và metadata nằm trong DB, cần protocol hoặc reconciliation định kỳ: **một sơ đồ có hai mũi tên liên tiếp không tự cung cấp atomicity xuyên hai storage**.

### Gửi một thông báo cho một phiên bản đã publish

Ý định nên tham chiếu `reportId`, `manifestVersion` và checksum/source snapshot được xác nhận. Khi report được sửa lại với version mới, quyết định xem gửi một thông báo mới hay cập nhật notification cũ phải theo chính sách, không do một retry vô tình thay nội dung.

Một message cũ đang retry có thể đến khi người dùng đã nhận email cho version mới. Nếu cần tránh thông báo lỗi thời, delivery worker có thể kiểm tra version/recipient policy và chuyển `SUPERSEDED` trước khi gửi; nhưng nếu nghĩa vụ phải cung cấp mọi phiên bản, không được tự bỏ.

### “Đã gửi email” khác “đã publish báo cáo”

Có thể báo cáo đã `PUBLISHED` trong khi notification ở trạng thái `RETRY_PENDING`. Nếu UI hiển thị một cờ `DONE` không rõ nghĩa, người dùng sẽ không phân biệt được “report không có” với “email chưa đến”. Phải giữ hai trạng thái và timestamp/bằng chứng riêng.

## 15. Streaming: checkpoint, window và outbound effects

Một streaming pipeline có source offset và keyed/window state, tạo cập nhật doanh thu theo event-time window rồi phát webhook:

```text
source offset
  → parse/normalize/dedup
  → keyed/window aggregate
  → commit window result + outbox intent
  → checkpoint/source ack
  → asynchronous delivery
```

Nếu nguồn đã ack nhưng kết quả/outbox intent chưa commit bền, crash có thể **mất lời hứa notification** hoặc mất contribution. Nếu window state đã tính nhưng offset rollback, replay có thể tạo duplicate trừ khi state/checkpoint được restore nhất quán hoặc sink có idempotency phù hợp.

Một engine có checkpoint/source-state-sink transaction có thể giải quyết các ranh giới này theo protocol riêng; không tự giả định mọi connector đến email/webhook đều tham gia giao dịch exactly-once.

### Event-time window và late correction

Cửa sổ `[10:00,10:05)` có thể phát tổng doanh thu `100` khi watermark đến trigger. Sau đó event muộn hợp lệ cập nhật thành `120`. Nếu outbound webhook được gửi cho snapshot 100, rồi gửi tiếp snapshot 120, phải phân biệt:

- Notification `WINDOW_RESULT:v1=100`.
- Notification `WINDOW_CORRECTION:v2=120`, nghĩa là **thay thế** snapshot trước.
- Hoặc delta `+20` với một logical contribution ID được xử lý idempotent.

Consumer không được cộng hai **snapshot** 100 và 120 thành 220. Payload nên có `windowKey`, `eventTimeRange`, `version`, `operationType=UPSERT/RETRACT/DELTA` và checksum/version của rule.

### Partition idle và watermark

Một partition im lặng có thể làm watermark không tiến, khiến window chưa phát và vì vậy chưa có notification intent. Không nên tạo thông báo “đã đóng cửa sổ” chỉ dựa trên processing time khi framework yêu cầu event-time progress.

Khi partition được đánh dấu idle theo policy và watermark tiến, late event quay lại có thể gây correction. Outbox và sink phải đủ khả năng phát bản điều chỉnh hoặc lưu reason vì sao không điều chỉnh theo allowed lateness.

### Không gửi trong hàm cập nhật state

Trong keyed/window operator, tránh:

```java
state.update(newValue);
webhookClient.post(newValue);
```

nếu webhook không nằm trong checkpoint transaction. Khi operator replay và `state.update` được thực hiện lại, webhook có thể gửi trùng; khi webhook lỗi, operator có thể block progress và tăng state. Thay bằng phát một **outbound intent có key/version** qua sink được tích hợp với checkpoint hoặc một storage bền theo protocol.

## 16. Xử lý phân tán: retry attempt và owner fencing

Một job có nhiều worker có thể có:

```text
logical task: (job-9, partition-2, offsets=[100,200))
attempt A: tính xong, tạo outbox, timeout
attempt B: retry cùng logical range, commit
attempt A: callback trễ tiếp tục gửi message
```

Nếu mỗi attempt sinh operation ID mới theo `attemptId`, remote có thể nhận **hai tác động** dù chúng cùng nguồn. Gate cần phân biệt:

- **Logical contribution ID:** xác định dữ liệu nghiệp vụ duy nhất.
- **Delivery operation ID:** xác định nghĩa vụ gửi duy nhất.
- **Attempt ID:** xác định lượt thực thi.
- **Owner epoch:** quyền commit hiện tại.
- **Payload version:** bản nội dung nào được phép gửi.

Outbox commit nên chịu unique constraint theo logical operation. Delivery claim nên dùng lease/fencing; downstream nên có idempotency để xử lý trường hợp request cũ vẫn tới remote sau khi owner đổi.

### Không để worker gửi thông báo trước khi attempt được chọn commit

Một speculative task có thể tính kết quả đúng nhưng **không phải attempt được chọn**. Nếu nó gửi webhook ngay sau khi tính, webhook có thể được phát dù output của attempt đó bị coordinator loại. Chỉ tạo intent từ **trạng thái nghiệp vụ/manifest đã commit**; không dùng callback “task success” làm giấy phép gửi.

### Tách pool, quota và sự cố theo dependency

Khi provider A lỗi, không để toàn bộ worker xử lý phụ thuộc B bị giữ vì chung một hàng đợi không giới hạn. Có thể dùng bulkhead theo `provider` và `tenant`, circuit breaker riêng và fair scheduling. Nhưng cần duy trì audit/retention cho các nghĩa vụ còn pending của provider A.

## 17. Nhiều channel và chính sách hoàn tất

Một giao dịch có thể phát ba tác động:

```text
Business: invoice-42 COMMITTED
  ├─ audit-log  : REQUIRED
  ├─ webhook    : REQUIRED_FOR_PARTNER_SLA
  └─ email      : OPTIONAL
```

Tùy hợp đồng:

- **Business committed:** giao dịch tài chính đã ghi bền.
- **Publication ready:** output nghiệp vụ đã công bố.
- **Audit completed:** bản audit bắt buộc đã ghi bền, có thể cần thuộc cùng transaction.
- **Partner notified:** webhook đã được đối tác xác nhận theo giao thức.
- **User email accepted:** provider mail đã nhận message.
- **Workflow completed:** mọi nghĩa vụ được đánh dấu required đã đạt hoặc có resolution hợp lệ.

Chỉ ghi một `status=SUCCESS` không đủ để giải thích các trạng thái này. Có thể dùng state machine của workflow:

```mermaid
stateDiagram-v2
    [*] --> BUSINESS_COMMITTED
    BUSINESS_COMMITTED --> NOTIFICATION_PENDING
    NOTIFICATION_PENDING --> PARTIALLY_DELIVERED
    NOTIFICATION_PENDING --> DELIVERY_FAILED
    PARTIALLY_DELIVERED --> ALL_REQUIRED_DELIVERED
    DELIVERY_FAILED --> NOTIFICATION_PENDING: retry / manual fix
    ALL_REQUIRED_DELIVERED --> [*]
```

Sơ đồ minh họa việc theo dõi nghĩa vụ sau commit. Trong thực tế, optional notification có thể vẫn pending ngay khi required đã hoàn tất. Nếu một nghĩa vụ bắt buộc **không bao giờ** có thể hoàn tất, cần trạng thái escalation/compensation chính thức; không đổi một payment đã commit thành “chưa từng tồn tại”.

### Không để channel phụ thay đổi thống kê dữ liệu

Chỉ số doanh thu được tính từ logical business contributions đã được commit, **không** từ số notification đã gửi. Nếu delivery retry email ba lần, doanh thu không được tăng ba lần. Tương tự, một báo cáo có 12 dòng output không có nghĩa tạo 12 logical payments mới.

## 18. Bảo mật và dữ liệu nhạy cảm trong outbox

Outbox thường chứa email, số điện thoại, webhook URL, tenant ID hoặc thông tin giao dịch. Vì được lưu để retry nhiều lần, nó tạo thêm một **bản sao dữ liệu nhạy cảm** cần kiểm soát:

- Chỉ lưu payload cần thiết; tránh sao chép toàn bộ raw event khi không cần.
- Mã hóa dữ liệu at-rest/in-transit theo chính sách hệ thống.
- Giới hạn quyền của delivery worker theo channel/tenant.
- Không đưa token, API key, chữ ký webhook hoặc payload chứa bí mật vào log.
- Lưu reference tới secret manager thay vì nhúng secret vào intent.
- Ký webhook, xác thực đích, quản lý rotation và chống replay ở phía nhận.
- Với webhook URL do người dùng cung cấp, áp chính sách chống SSRF: hạn chế host/IP nội bộ, redirect và DNS rebinding theo môi trường.
- Đặt retention cho outbox, receipts, failed attempts và DLQ đúng yêu cầu pháp lý/kinh doanh.
- Có quy trình hủy subscription/xóa dữ liệu khi hợp đồng yêu cầu; việc bỏ notification phải có reason.
- Ghi version/recipient-scope để không gửi thông báo của tenant A cho recipient tenant B.
- Lưu message fingerprint khi cần để phát hiện cùng operation ID nhưng payload khác.

**Retry phải giữ nguyên quyền truy cập và chính sách gửi phù hợp.** Một thông báo được lên lịch khi người dùng còn đăng ký có thể bị hạn chế sau khi họ hủy đăng ký; cần version/quy tắc hủy rõ, không tiếp tục gửi mù chỉ vì outbox còn PENDING.

## 19. Chi phí, độ trễ và mô hình tài nguyên

Gọi:

- `λ_b`: tốc độ business events được commit.
- `p`: tỷ lệ events tạo notification.
- `F`: số channel/recipient trung bình trên một event có notification.
- `λ_n≈λ_b×p×F`: tốc độ tạo outbound intent, khi các giả định và đơn vị đã thống nhất.
- `μ_d`: thông lượng delivery được nhà cung cấp xác nhận bền theo contract.
- `B(t)`: số intent đang chờ trong outbox.
- `S_n`: kích thước trung bình của intent/receipt.
- `R`: số lần retry trung bình theo mỗi logical operation.

Khi `λ_n > μ_d` kéo dài và không có chính sách điều tiết, backlog tăng xấp xỉ:

\[
\Delta B \approx (\lambda_n-\mu_d)\,\Delta t.
\]

Một broker hoặc outbox có thể hấp thụ **burst hữu hạn**, nhưng không thể hấp thụ chênh lệch kéo dài mãi với dung lượng hữu hạn. Retry làm lưu lượng request tới provider tăng thêm; thông lượng gửi attempt không phải thông lượng **logical operations delivered**.

### Không tối ưu chỉ bằng count

Outbox có 10.000 message mà mỗi payload vài trăm byte khác rất xa 10.000 message chứa các tệp đính kèm hàng MB. Đo cả `outbox_bytes`, `oldest_pending_age`, `provider_latency`, `attempts_per_operation`, `disk_quota` và `checkpoint_age`.

### Bulkhead và giới hạn worker

Giả sử có 16 worker tính toán, 4 worker gửi webhook, 2 worker gửi email. Đây không phải cấu hình tối ưu chung; số worker phải dựa trên latency, rate limits, network, connection pool và p95/p99. Nhưng **tách budget** giúp email chậm không chiếm hết thread/connection dành cho tính doanh thu.

### Little's Law để hiểu backlog ổn định

Trong một hệ thống ổn định, với cùng phạm vi đo:

\[
L=\lambda_{\mathrm{effective}} W.
\]

Ví dụ 1.000 logical notifications/s hoàn tất và thời gian ở trạng thái pending trung bình 2 s tương ứng khoảng 2.000 intent trung bình trong phạm vi đo, nếu điều kiện áp dụng phù hợp. Đây là quan hệ **trung bình**, không đảm bảo p99 hoặc capacity đủ mọi burst. Khi đầu vào vượt năng lực kéo dài, backlog tăng và không còn giả định ổn định để suy diễn SLA cố định.

## 20. Quan sát vận hành và phép đối soát

| Metric | Ý nghĩa |
| --- | --- |
| `business_committed_events_total` | Số logical business events đã commit |
| `business_revenue_by_currency` | Tổng đóng góp nghiệp vụ theo currency, không lấy từ notification |
| `outbox_intents_created_total` | Số nghĩa vụ outbound mới |
| `outbox_pending_count` | Số intent chưa xác nhận/giải quyết |
| `outbox_pending_bytes` | Tài nguyên lưu pending |
| `oldest_outbox_age_seconds` | Message chờ lâu nhất |
| `outbox_claimed_count` | Intent đang được worker giữ lease |
| `delivery_attempts_total{channel,provider}` | Lượt gọi dịch vụ, có thể tăng do retry |
| `delivery_acknowledged_unique_total` | Logical operation đã có xác nhận theo contract |
| `delivery_unknown_outcome_total` | Trường hợp response timeout/mất không chắc |
| `delivery_duplicate_suppressed_total` | Replay được remote/inbox chặn khi có evidence |
| `delivery_transient_errors_total` | Lỗi có khả năng phục hồi |
| `delivery_permanent_errors_total` | Lỗi cần sửa/quarantine/escalate |
| `delivery_retry_exhausted_total` | Hết ngân sách retry |
| `provider_rate_limited_total` | Bị throttling/429 |
| `provider_circuit_open_seconds` | Thời gian circuit breaker ngừng gửi |
| `delivery_latency_seconds` | Thời gian từ outbox commit đến ack provider |
| `business_to_notification_lag_seconds` | Độ trễ giữa core publish và notification |
| `delivery_inflight_count` | Lời gọi ngoài đang chạy |
| `owner_fencing_rejects_total` | Attempt stale bị từ chối |
| `notification_superseded_total` | Bản bị thay theo version/policy |
| `outbox_dlq_count` | Các intent không còn auto retry |
| `reconciliation_missing_operations` | Nghĩa vụ đã tạo nhưng chưa tìm được bằng chứng giải quyết |

**Metric phải tách logical operation và attempt.** Một operation gửi ba lần nhưng remote dedup có thể có `delivery_attempts=3`, `unique_delivered=1`. Không cộng `spilled`, `retried` hoặc `deduplicated` vào số outbound intents như chúng là các nhóm loại trừ.

### Đối soát hai tầng

Với mỗi business event đủ điều kiện tạo notification theo một policy cố định:

\[
N_{\mathrm{intents\ expected}}
=N_{\mathrm{intents\ recorded}}+
N_{\mathrm{missing\ intents}}
\]

khi phạm vi và thời điểm đối chiếu đã xác định; trong một thiết kế transactional outbox đúng, `missing intents` phải bằng 0 sau khi business transaction commit (đối với những event yêu cầu intent).

Với outbox tại một thời điểm:

\[
N_{\mathrm{outbox}}
=N_{\mathrm{pending}}
+N_{\mathrm{claimed}}
+N_{\mathrm{sent}}
+N_{\mathrm{deadletter}}
+N_{\mathrm{superseded}}
\]

nếu các trạng thái được định nghĩa **loại trừ** và chỉ đếm một bản logical operation. Một intent có lịch sử nhiều attempt không được cộng vào phương trình nhiều lần. Với cơ chế có trạng thái `UNKNOWN` hoặc `CANCELLED` riêng, đưa chúng vào phân hoạch tương ứng.

### Dashboard nên tách bảng trạng thái

Người vận hành cần thấy:

```text
Business result: PUBLISHED (version v8)
Webhook partner-A: SENT (receipt xyz)
Email customer-B: RETRY_PENDING (429, nextAttemptAt ...)
Search index: PENDING (outbox backlog)
Audit required: COMMITTED
```

Đây là ví dụ trạng thái. Không gộp mọi dòng thành `PROCESSING_FAILED` khi phần dữ liệu cốt lõi đã đúng và một channel phụ còn pending.

## 21. Kiểm thử: chèn lỗi đúng giữa các ranh giới

Một bộ kiểm thử tốt phải chứng minh **business effect không bị lặp hoặc mất** dù outbound effect retry, và phát hiện các chỗ chưa có idempotency.

| Tình huống | Thiết lập | Bất biến cần đạt |
| --- | --- | --- |
| Không có input | Batch rỗng hợp lệ | Không tạo intent giả |
| Event bị filter | `CANCELLED` | Không gửi notification PAID |
| Một event paid | Input hợp lệ | Một business decision và một operation theo policy |
| Duplicate cùng ID/payload | Replay event | Không cộng doanh thu và không tạo intent trùng |
| Cùng ID khác payload | Event conflict | Từ chối hoặc resolver theo revision, không im lặng |
| DB rollback trước commit | Lỗi trong transaction business | Không tồn tại output chính hoặc outbox intent bị mồ côi |
| Crash sau business commit | Ngay trước delivery | Outbox bền vẫn được worker khác xử lý |
| Crash sau gửi trước ack | Remote đã nhận nhưng client chưa biết | Idempotent retry/status lookup, không báo chắc sai |
| Remote lỗi trước gửi | 503/timeout được xác minh | Pending, retry có hạn; core result giữ nguyên |
| Remote nhận request nhưng 2xx mất | Commit unknown | Không tự gửi một business operation mới |
| Provider từ chối 4xx | Payload hoặc auth sai | Không retry nóng vô hạn; sửa/escalate |
| Rate limited | HTTP 429/Retry-After | Điều tiết tốc độ, giữ intent |
| Endpoint chậm | Read timeout lâu | Không giữ business transaction lock |
| Queue đầy | Hết slot delivery pool | Bounded backlog, không xóa nghĩa vụ bắt buộc |
| Outbox disk quota đầy | Nguồn tiếp tục nhận | Admission/backpressure/fail rõ |
| Lease hết hạn | Worker cũ chưa xong | Reclaim được, idempotency/fencing chặn stale state |
| Nhiều delivery worker | Claim cùng lúc | Không sai state; remote chống trùng khi lease race |
| Revision đảo thứ tự | v3 trước v2 | Receiver giữ version mới hoặc có ordered delivery |
| Key nóng | Một entity có nhiều messages | Không chặn entity độc lập nếu không cần |
| Report chưa publish | 19/20 output part | Không tạo report-ready intent sai |
| Manifest commit timeout | Không rõ version publish | Reconcile, không gửi thông báo sớm |
| Window late correction | Snapshot v1=100, v2=120 | Upsert/delta đúng; không cộng snapshot hai lần |
| Source replay | Input offset cũ được giao lại | Outbox và business dedup theo logical IDs |
| Multi-tenant | Recipient tenant A/B | Không rò dữ liệu; đúng scope identity |
| Thay payload version | Producer deploy v2 | Consumer schema compatibility hoặc dead-letter rõ |
| Unsubscribe | Recipient huỷ trước retry | Cancellation/suppression theo policy |
| Producer shutdown | Outbox pending | Không báo hết nghĩa vụ; worker có thể resume |
| Worker shutdown trong HTTP | Request còn ở remote | Không suy abort chắc chắn; idempotency |
| Provider không hỗ trợ idempotency | Timeout sau send | Bộc lộ giới hạn at-least-once, có manual reconciliation |
| Bị mất cấu hình/secret | Auth lỗi hoặc token hết hạn | Không log secret, pause và cảnh báo |
| Retry storm | Nhiều provider lỗi cùng lúc | Circuit breaker/bulkhead, không kéo sập core |
| Replay cả batch | Chạy lại cùng snapshot | Không gửi notification mới nếu operation ID/version không đổi |

### Fault injection theo thứ tự

```text
parse/normalize
  → business decision
  → DB business + outbox commit
  → outbox claim
  → remote request
  → remote effect
  → remote response
  → local mark SENT
  → cleanup/retention
```

Chèn lỗi **trước và sau** mỗi ranh giới, sau đó khôi phục bằng **state bền thật** (không chỉ object RAM) khi test production. So số business contributions, số logical notification operations, số attempts, số delivered receipts và trạng thái pending.

### Kiểm thử concurrency

- Hai worker poll cùng message: chỉ một claim hợp lệ tại thời điểm, nhưng xử lý race/lease expiry.
- Worker A mất lease, worker B takeover, A trả callback: fencing chặn cập nhật stale.
- Một operation nhận ACK trễ sau khi retry đã thành công: không ghi đè trạng thái bằng response cũ.
- Payload/recipient cùng operation ID bị thay sau deploy: phát hiện conflict/version, không im lặng nhận nội dung khác.

## 22. Runbook khi người dùng thấy kết quả nhưng không có thông báo

Khi báo cáo đã hiển thị nhưng email/webhook chưa tới:

1. **Xác định business status:** có transaction/manifest `PUBLISHED` thật không, hay chỉ `processed` trong RAM?
2. **Xác định nghĩa vụ:** event/output version có yêu cầu gửi cho recipient/channel đó theo policy tại thời điểm commit không?
3. **Tìm operation ID:** intent đã tồn tại bền chưa, payload snapshot/version khớp không?
4. **Kiểm tra outbox:** trạng thái PENDING/CLAIMED/SENT/UNKNOWN/DLQ, next retry, age, lease owner.
5. **Kiểm tra worker:** backlog, quota, connection pool, circuit breaker, lỗi cấu hình, timeout.
6. **Kiểm tra provider:** đã accepted chưa, có receipt/message ID/status lookup không?
7. **Nếu commit unknown:** tra cứu hoặc retry **cùng operation ID**, không tạo operation mới tùy ý.
8. **Nếu provider từ chối vĩnh viễn:** xác định payload/recipient/auth/policy, sửa dữ liệu hoặc manual intervention.
9. **Đối soát:** core result không thay đổi, không cộng doanh thu vì delivery retry; số nghĩa vụ expected vs recorded vs resolved.
10. **Khôi phục và báo cáo:** giữ trạng thái riêng “đã có kết quả, thông báo còn pending” nếu đúng hợp đồng; không tuyên bố đã delivered khi chỉ có enqueue.
11. **Chốt incident:** root cause, affected operations, bảo đảm duplicate/loss, cleanup và test chống tái diễn.

Khi provider không hỗ trợ idempotency hoặc status lookup, không được khẳng định sẽ tự động bảo đảm “không gửi trùng và không mất” trong mọi crash window. Cần chọn giới hạn ưu tiên (at-least-once hay at-most-once), quan sát và đường xử lý thủ công hoặc thay API.

## 23. Bài tập vận dụng

Một nền tảng bán hàng xử lý dữ liệu bằng Java 17 trên nhiều partition. Pipeline:

```text
source (partition + offset)
 → parse / normalize / validate
 → dedup / resolve revision
 → join product / exchange-rate snapshot
 → filter eligible transactions
 → group by (tenant, region, currency, 5-minute window)
 → commit business result + outbox
 → source checkpoint
 → delivery workers (email, webhook, partner API)
```

Mỗi transaction có `tenantId`, `eventId`, `revision`, `amount`, `currency`, `eventTime` và `sourcePosition`. Ngoài việc tính doanh thu, hệ thống gửi email cho khách, webhook cập nhật dashboard đối tác và API tạo phiếu vận chuyển; một số loại thông báo chỉ cần snapshot cuối, trong khi ledger thanh toán phải đủ mọi đóng góp.

Tình huống:

- Provider email trả 429 trong ba phút.
- Webhook partner-A đã nhận request nhưng client mất response.
- Partner-B không hỗ trợ idempotency key.
- Worker A mất lease khi đang gửi, worker B lấy lại cùng operation.
- Event revision 3 đến trước revision 2.
- Cửa sổ 10:00–10:05 đã on-time fire rồi nhận correction muộn.
- Một batch report 20 part mới commit 19 part.
- Outbox disk gần đầy và broker upstream vẫn nhận 10.000 event/giây.
- Một API tạo phiếu vận chuyển bắt buộc cho workflow, khác với email optional.

Yêu cầu:

1. Phân loại các cuộc gọi ngoài thành **critical dependency trước commit**, **side effect sau commit** hoặc **business workflow step cần state riêng**. Giải thích cho API vận chuyển và email.
2. Vẽ sơ đồ source → business transaction → outbox → delivery, chỉ rõ phạm vi transaction và điểm ack/checkpoint.
3. Định nghĩa `eventId`, `revision`, `operationId`, `attemptId`, `providerMessageId`, `ownerEpoch`, `outputVersion` và các namespace để tránh trùng xuyên partition/tenant.
4. Thiết kế schema outbox, unique constraints, claim lease, retry scheduling, status và retention.
5. Chỉ ra crash window trong `DB commit → broker publish` nếu không có outbox; đề xuất cách xử lý theo storage/framework.
6. Viết Java 17 mô phỏng ba message: một gửi thành công, một lỗi trước gửi, một đã nhận nhưng mất response. So số logical intents và delivery attempts.
7. Mô tả trường hợp provider không hỗ trợ idempotency và lựa chọn giới hạn bảo đảm trung thực, không tự tuyên bố exactly-once end-to-end.
8. Đề xuất backoff/jitter, circuit breaker, `maxInFlight`, queue/disk quota và fairness giữa tenant/provider; giải thích khi nào backpressure upstream là cần thiết.
9. Thiết kế per-order revision ordering hoặc last-value policy; nêu vì sao completion order không chứng minh version mới hơn.
10. Đề xuất payload cho webhook event-time window có `windowKey`, `version` và `UPSERT/RETRACT/DELTA`; xử lý late correction mà không nhân snapshot.
11. Thiết kế flow batch chỉ tạo report-ready intent sau khi manifest vN đã commit và các part đạt count/amount/schema validation.
12. Đề xuất state machine riêng cho business status, email status và partner API status; nêu khi nào workflow tổng thể được `COMPLETED`.
13. Thiết kế test hai delivery worker chạy cùng message, lease hết hạn và callback stale; kiểm tra quyền commit và remote idempotency.
14. Xây bảng metric cho `business_committed`, `outbox_intents`, `pending_age`, `delivery_attempts`, `remote_accepted_unique`, `unknown_outcomes`, `retries`, `dlq` và `source_checkpoint`; phân biệt metric chồng lấp.
15. Viết ít nhất mười hai bài test fault injection từ trước transaction, sau business commit, trước/giữa/sau remote call, lost response, worker crash, rebalance đến cleanup.
16. Lập một runbook cho ca “báo cáo đã publish nhưng email chưa tới”, giải thích cách tìm operation ID, kiểm tra provider receipt và retry mà không làm thay đổi business result.
17. Đề xuất chính sách mã hóa, retention, secret rotation, webhook signing, callback authorization và chống URL nội bộ cho outbox chứa PII.
18. Viết một quyết định kiến trúc ngắn: vì sao **transactional outbox + idempotent delivery** là lựa chọn phù hợp hoặc không phù hợp với từng channel, và giới hạn bảo đảm còn lại là gì.

**Tiêu chí hoàn thành:** reviewer có thể chỉ ra **điểm commit của dữ liệu chính, nơi giữ nghĩa vụ gửi bền, danh tính chống trùng qua retry, điều kiện xác nhận remote, cách ngăn lỗi bên ngoài lan sang business processing, và bằng chứng cho biết một tác động nào đang pending, đã được nhận hay còn chưa xác định**.

## Ghi nhớ

**Gửi email, webhook hoặc gọi API ngoài là một tác động độc lập với phép tính dữ liệu và transaction cốt lõi, trừ khi hợp đồng nghiệp vụ yêu cầu nó là một bước bắt buộc trong workflow.** Không nhúng network call trực tiếp vào `Stream.map/forEach`, lock/transaction DB hoặc hàm cập nhật keyed state rồi coi kết quả đã được bảo đảm. Thay vào đó, thiết kế ranh giới rõ giữa **business commit**, **durable delivery intent**, **delivery attempt**, **provider acknowledgment** và **business confirmation**.

Trong DATA_PROCESSING, transactional outbox cho phép ghi ý định gửi cùng kết quả cốt lõi trong một transaction thích hợp; delivery worker riêng xử lý retry, backoff, quota, idempotency, lease/fencing và metrics. Nhưng outbox **không tự ngăn remote nhận duplicate**, không biến email/HTTP thành exactly-once, và không chứng minh người nhận cuối đã đọc. Với batch, chỉ gửi report-ready sau khi manifest đã publish; với streaming, kết hợp checkpoint/window version, late correction và source replay; với distributed, phân biệt logical operation với attempt và owner epoch. **Một thiết kế tốt giữ cho lỗi bên ngoài không làm sai dữ liệu chính, đồng thời không che giấu những nghĩa vụ thông báo vẫn chưa hoàn tất hoặc có kết quả chưa xác định.**

