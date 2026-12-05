# Retry queue, dead-letter queue và giới hạn dữ liệu lỗi

## 1. Vì sao cần retry queue và dead-letter queue?

Trong hệ thống xử lý bất đồng bộ, một message có thể thất bại vì dependency tạm thời không sẵn sàng, request timeout, database deadlock, quota bị giới hạn hoặc dữ liệu đầu vào không hợp lệ. Nếu consumer chỉ thử lại ngay lập tức, một lỗi ngắn có thể biến thành vòng lặp tải lớn hơn: message được giao lại liên tục, worker bận với cùng công việc, queue tăng và dependency đang lỗi càng khó phục hồi.

Retry queue và dead-letter queue (DLQ) giúp tách hai nhóm tình huống:

- **Retry queue:** giữ message có khả năng xử lý thành công sau một khoảng chờ hoặc sau khi điều kiện phụ thuộc được phục hồi.
- **Dead-letter queue:** giữ message đã vượt chính sách retry hoặc gặp lỗi không thể tự khắc phục, để điều tra, sửa dữ liệu hoặc redrive có kiểm soát.

Hai queue này vẫn tiêu thụ tài nguyên. Message có thể giữ payload, header, metadata, stack trace, buffer và reference tới object. Nếu không giới hạn số message, tổng byte, tuổi message và tốc độ redrive, retry/DLQ chỉ chuyển overload từ queue chính sang một nơi khác.

Thiết kế cần kiểm soát đồng thời retry policy, queue capacity, payload size, waiter/in-flight work, retention và quy trình xử lý DLQ. Mục tiêu là giữ message đáng tin cậy, giới hạn tài nguyên và giúp dependency có thời gian phục hồi.

## 2. Phân loại lỗi trước khi quyết định retry

Không phải mọi exception đều nên retry. Hãy phân loại lỗi dựa trên semantics của operation và trạng thái dependency:

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Transient | Connection reset, timeout ngắn, HTTP 503, database deadlock đã rollback | Retry có backoff và giới hạn |
| Throttling/quota | HTTP 429, broker quota, database connection limit | Retry sau thời gian chờ; tôn trọng `Retry-After` nếu có |
| Permanent input | Schema không hợp lệ, thiếu field bắt buộc, dữ liệu vượt domain rule | DLQ hoặc quarantine ngay; không lặp lại cùng payload |
| Configuration/authorization | Sai credential, endpoint hoặc quyền truy cập | Dừng/giảm consumer, cảnh báo operator; retry mù không sửa được cấu hình |
| Unknown | Lỗi chưa phân loại được | Retry hữu hạn với budget bảo thủ, sau đó DLQ |
| Expired/obsolete | Message đã quá deadline hoặc không còn ý nghĩa nghiệp vụ | Expire/drop theo policy đã định nghĩa và audit nếu cần |

HTTP 5xx không phải lúc nào cũng retry an toàn; 4xx cũng có ngoại lệ như 429. Tương tự, một SQL exception có thể là transient hoặc permanent tùy SQLState, database và operation. Failure classifier cần dựa trên mã lỗi/contract cụ thể, không chỉ dựa vào loại exception chung.

Với lỗi permanent như schema sai, retry cùng payload không làm dữ liệu đúng hơn. Đưa message vào DLQ kèm nguyên nhân rõ ràng giúp xử lý nguyên nhân gốc thay vì tiêu thụ worker vô ích.

## 3. Retry queue khác với việc ngủ trong consumer

Một cách làm không phù hợp là giữ worker thread rồi `Thread.sleep()` giữa các lần thử. Khi nhiều message cùng thất bại, worker bị chiếm trong thời gian chờ và không thể xử lý message khác. Thread, request context và resource liên quan cũng bị giữ lâu.

Retry queue hoặc delayed delivery cho phép consumer:

1. Phân loại lỗi và tính thời điểm thử lại.
2. Ghi message retry cùng metadata vào nơi lưu trữ bền vững.
3. Chỉ xác nhận message gốc sau khi việc chuyển retry đã được lưu thành công.
4. Trả worker và resource hiện tại để xử lý công việc khác.
5. Để scheduler/broker giao lại message khi đến hạn.

Nếu broker hỗ trợ delayed delivery hoặc scheduled message, có thể dùng cơ chế đó. Nếu không, dùng retry topic/queue theo các khoảng delay hoặc một scheduler bền vững. Không dùng một `ScheduledExecutorService` trong RAM làm nơi duy nhất lưu retry quan trọng vì process restart sẽ làm mất lịch.

## 4. Envelope retry cần giữ thông tin gì?

Không chỉ đẩy payload thô vào retry queue. Một envelope có thể gồm:

| Field | Mục đích |
|---|---|
| `messageId` | Định danh message gốc, ổn định qua các lần retry |
| `idempotencyKey` | Khóa chống thực hiện side effect trùng lặp |
| `payload` hoặc `payloadRef` | Nội dung gốc hoặc tham chiếu tới object storage |
| `schemaVersion` | Phiên bản schema để chọn decoder tương thích |
| `attempt` | Số lần delivery/processing đã thử theo định nghĩa thống nhất |
| `firstEnqueuedAt` | Thời điểm message vào hệ thống lần đầu |
| `nextAttemptAt` | Thời điểm sớm nhất được phép thử lại |
| `expiresAt` / `deadline` | Thời điểm message không còn giá trị xử lý |
| `lastFailureCode` | Mã lỗi đã phân loại |
| `lastFailureAt` | Thời điểm lỗi gần nhất |
| `correlationId` / `traceId` | Liên kết log và trace xuyên các lần giao |
| `sourceQueue` | Queue/topic ban đầu |
| `redriveGeneration` | Số lần message được operator đưa từ DLQ trở lại luồng xử lý |

Giữ `messageId` và idempotency key ổn định; tăng attempt/generation theo quy tắc rõ ràng. Không tạo message ID mới ở mỗi lần retry nếu điều đó làm mất khả năng nhận diện cùng một nghiệp vụ.

Metadata phải có giới hạn kích thước. Stack trace, response body hoặc exception message đầy đủ không nên được sao chép vô hạn vào mỗi retry. Chỉ giữ error code, message đã rút gọn, một phần stack trace cần thiết và reference tới log/trace chi tiết.

## 5. Exponential backoff và jitter

Nếu retry liên tục sau cùng một khoảng thời gian cố định, nhiều message có thể thức dậy cùng lúc và tạo burst tới dependency. Exponential backoff tăng dần thời gian chờ theo số lần thất bại:

\[
cap_n = \min(maxDelay, baseDelay \times 2^{n-1})
\]

Trong đó `n` là số thứ tự lần retry, bắt đầu từ 1. Jitter chọn một delay ngẫu nhiên trong khoảng cho phép để phân tán các lần retry:

\[
delay_n \sim Uniform(0, cap_n)
\]

Ví dụ `baseDelay=1s`, `maxDelay=1m`: cap tăng xấp xỉ 1s, 2s, 4s, 8s rồi dừng ở 60s. Full jitter có thể chọn thời gian ngẫu nhiên từ 0 đến cap. Một số policy dùng equal jitter hoặc decorrelated jitter; quan trọng là tránh mọi worker retry cùng một thời điểm.

Khi tính toán, phải tránh overflow ở phép nhân/lũy thừa và giới hạn `maxDelay` theo deadline nghiệp vụ. Nếu upstream trả `Retry-After`, có thể dùng giá trị đó làm mức chờ tối thiểu hoặc theo contract của API, nhưng vẫn cần clamp để không vượt retention/deadline của message.

## 6. Ví dụ tính retry delay an toàn

Đoạn Java sau minh họa full jitter với giới hạn cấu hình hữu hạn:

```java
static Duration retryDelay(
        int retryNumber,
        Duration baseDelay,
        Duration maxDelay,
        RandomGenerator random) {
    if (retryNumber < 1 || baseDelay.isNegative()
            || baseDelay.isZero() || maxDelay.compareTo(baseDelay) < 0) {
        throw new IllegalArgumentException("Invalid retry policy");
    }

    long baseMillis = baseDelay.toMillis();
    long maxMillis = maxDelay.toMillis();
    if (baseMillis <= 0 || maxMillis <= 0 || maxMillis == Long.MAX_VALUE) {
        throw new IllegalArgumentException("Delays must fit positive millisecond bounds");
    }
    int shift = Math.min(retryNumber - 1, 62);

    long cap;
    if (baseMillis > (maxMillis >> shift)) {
        cap = maxMillis;
    } else {
        cap = Math.min(maxMillis, baseMillis << shift);
    }

    // Cấu hình phải giữ maxMillis nhỏ hơn Long.MAX_VALUE.
    long delayMillis = random.nextLong(cap + 1);
    return Duration.ofMillis(delayMillis);
}
```

Ví dụ giả định cấu hình `maxDelay` nhỏ hơn `Long.MAX_VALUE` milliseconds và `baseDelay` có độ phân giải milliseconds. Production code cần validate duration sau khi chuyển đơn vị, vì `Duration.toMillis()` có thể overflow với giá trị cực lớn. Với yêu cầu chính xác hơn, có thể tính bằng `Duration`/số nanosecond có kiểm tra overflow.

Không dùng `Math.pow(2, attempt)` rồi cast tùy tiện; attempt lớn có thể overflow hoặc tạo số không biểu diễn chính xác. Luôn clamp ở `maxDelay` và kiểm tra giới hạn.

## 7. Giới hạn số lần thử và tổng tuổi message

Backoff chỉ điều chỉnh thời gian, không giới hạn tổng công việc. Cần đặt:

- `maxAttempts`: số lần xử lý tối đa, định nghĩa rõ có tính lần đầu hay chỉ retry.
- `maxElapsedTime`: tổng thời gian từ lần enqueue đầu tiên đến khi hoàn tất hoặc DLQ.
- `messageDeadline`: hạn nghiệp vụ sau đó message không còn hữu ích.
- `maxRedrives`: số lần operator được phép đưa message từ DLQ trở lại.

Ví dụ policy: một message có tối đa 6 lần delivery tổng cộng, tuổi tối đa 20 phút và mỗi retry có backoff tối đa 2 phút. Nếu deadline nghiệp vụ còn 10 giây, không nên lên lịch retry sau 30 giây chỉ vì attempt còn lại.

Phải thống nhất cách đếm. Ví dụ `attempt=1` có thể nghĩa là lần xử lý đầu tiên, còn `retryCount=0`; hoặc `attempt=0` là lần đầu. Hai cách đều dùng được nếu producer, consumer, dashboard và DLQ cùng hiểu giống nhau.

Khi message hết hạn, chuyển sang expired/dead-letter state hoặc bỏ theo policy nghiệp vụ. Không để message cũ quay lại xử lý sau khi kết quả nghiệp vụ đã lỗi thời.

## 8. Retry budget để tránh retry storm

Giới hạn retry theo từng message chưa đủ. Khi toàn bộ dependency bị lỗi, hàng triệu message khác nhau vẫn có thể mỗi message retry trong giới hạn riêng, tạo tổng retry rate rất lớn.

Retry budget giới hạn lượng retry trên toàn hệ thống hoặc theo dependency:

- Tỷ lệ retry tối đa so với request gốc trong một cửa sổ thời gian.
- Token bucket cho phép một lượng retry burst hữu hạn và refill theo tốc độ ổn định.
- Global/per-tenant/per-downstream concurrency limit cho loader/consumer.
- Circuit breaker để tạm dừng gọi dependency khi lỗi vượt ngưỡng.
- Retry budget riêng cho operation quan trọng và operation có thể trì hoãn.

Khi budget hết, có thể giữ message trong retry queue với delay dài hơn, tạm dừng consumer hoặc chuyển sang DLQ/quarantine theo policy. Không tiếp tục retry nhanh chỉ vì message vẫn còn attempt.

Retry budget cần phối hợp với circuit breaker: circuit breaker ngăn lời gọi tới dependency đang hỏng; retry queue giữ công việc để thử lại sau. Nếu circuit đang open, consumer không nên lấy hàng loạt message rồi tạo thêm waiter trong lúc không thể gọi source.

## 9. Retry chỉ an toàn khi side effect có tính idempotent

Queue thường cung cấp at-least-once delivery: message có thể được giao lại nếu consumer đã thực hiện side effect nhưng acknowledgement bị mất hoặc consumer crash trước khi xác nhận. Do đó, cùng một message có thể được xử lý nhiều lần.

Consumer cần idempotency:

- Dùng `messageId` hoặc `idempotencyKey` ổn định.
- Ghi nhận key đã xử lý trong inbox/deduplication table có unique constraint.
- Thực hiện ghi nhận dedupe và thay đổi nghiệp vụ trong cùng database transaction khi có thể.
- Với external API, truyền idempotency key nếu provider hỗ trợ.
- Nếu side effect không thể idempotent, cần operation state hoặc reconciliation.

Không khẳng định retry queue tạo exactly-once processing. Broker transaction có thể giúp atomic giữa consume/publish trong phạm vi broker hỗ trợ, nhưng side effect tới database, email hoặc payment service vẫn cần cơ chế nhất quán riêng.

## 10. Xác nhận message gốc sau khi chuyển retry

Một quy tắc quan trọng: chỉ acknowledge message gốc sau khi retry message đã được lưu bền vững.

Luồng đơn giản:

```text
Receive original
      |
      v
Classify failure and calculate nextAttemptAt
      |
      v
Persist retry envelope durably
      |
      +---- persist failed ----> Do not ack original; retry/alert by broker policy
      |
      v
Ack original
```

Nếu publish retry thành công nhưng acknowledgement message gốc thất bại, message gốc có thể được giao lại và tạo retry envelope trùng. Vì vậy, thao tác chuyển phải idempotent theo `messageId + retryNumber` hoặc một transfer ID ổn định.

Nếu retry queue và queue gốc nằm trong cùng broker hỗ trợ transaction consume-publish, có thể dùng transaction của broker để chuyển và ack nguyên tử trong phạm vi broker. Nếu ghi retry vào database hoặc broker khác, cân nhắc transactional outbox/inbox hoặc reconciliation; không có một transaction JDBC đơn giản nào tự bao phủ hai hệ thống độc lập.

Không ack message gốc trước rồi mới thử publish retry. Nếu process crash giữa hai bước, message có thể bị mất.

## 11. Dead-letter queue là nơi quarantine, không phải queue retry vô hạn

DLQ nhận message khi:

- Đã vượt `maxAttempts` hoặc `maxElapsedTime`.
- Payload/schema không hợp lệ và cần sửa dữ liệu.
- Lỗi permanent hoặc lỗi không thể tự khắc phục.
- Message hết hạn nghiệp vụ.
- Operator chủ động chuyển message để điều tra.

DLQ cần được xem là một hàng đợi có lifecycle riêng:

1. Giữ payload gốc hoặc reference tới payload bất biến.
2. Ghi failure code, attempt history và timestamp.
3. Gắn source queue, schema version, correlation ID và redrive generation.
4. Giới hạn kích thước record và tổng dung lượng DLQ.
5. Đặt retention và quy trình xóa/archival.
6. Cảnh báo khi số lượng, byte hoặc tuổi message tăng.
7. Cho phép operator xem, sửa, replay hoặc đóng message theo quyền.

DLQ không tự sửa message. Nếu cứ tự động lấy từ DLQ rồi gửi lại queue chính, lỗi permanent có thể tạo vòng lặp vô hạn giữa main queue, retry queue và DLQ.

## 12. Poison message và giới hạn dữ liệu lỗi

Poison message là message liên tục làm consumer thất bại hoặc gây lỗi nghiêm trọng. Ví dụ:

- JSON/XML sai cú pháp hoặc schema version không được hỗ trợ.
- Payload chứa số lượng phần tử, độ sâu lồng nhau hoặc kích thước vượt giới hạn.
- Field có giá trị khiến parser hoặc business logic ném exception.
- Dữ liệu tham chiếu tới resource đã bị xóa hoặc trạng thái không thể chuyển tiếp.
- Message gây CPU/memory tiêu thụ bất thường hoặc làm consumer crash.
- Payload hợp lệ về cú pháp nhưng vi phạm invariant nghiệp vụ.

Giới hạn dữ liệu lỗi cần áp dụng từ ingress tới DLQ:

- Maximum message bytes trước và sau giải nén.
- Maximum header/attribute count và tổng header bytes.
- Maximum nesting depth, collection length, string length và blob size.
- Maximum error detail/stack trace bytes.
- Maximum attempts, message age và redrive generation.
- Maximum DLQ bytes, record count và retention.

Không chỉ kiểm tra `Content-Length` hoặc kích thước encoded payload. Nếu message nén, cần giới hạn cả decoded bytes để tránh decompression bomb. Đếm byte thực tế khi đọc và dừng parser khi vượt quota.

## 13. Giới hạn message size trước khi enqueue

Nên từ chối hoặc chuyển sang storage tham chiếu nếu payload vượt giới hạn ngay tại ingress, trước khi nó chiếm queue capacity.

Các lựa chọn:

- Reject với lỗi rõ ràng nếu payload vượt contract.
- Lưu payload lớn trong object storage, queue chỉ giữ URI/object key, checksum, size và metadata.
- Chia payload thành chunk có giới hạn và dùng manifest để quản lý thứ tự/lifecycle.
- Chuyển dữ liệu lớn qua file/object store rồi phát event nhỏ báo đã sẵn sàng.

Reference tới object storage phải có lifecycle, quyền truy cập, checksum, retention và cleanup rõ ràng. Không dùng URL công khai có token dài hạn trong message hoặc log. Consumer phải xác thực object size/checksum trước khi xử lý.

Không lưu bản sao payload đầy đủ trong mỗi retry envelope nếu payload bất biến có thể được tham chiếu an toàn. Tuy nhiên, reference phải còn tồn tại ít nhất bằng thời gian retry/DLQ và redrive được phép.

## 14. Retry queue cũng phải bounded theo count và bytes

Giới hạn số message không đủ nếu kích thước payload biến thiên. Ví dụ 10.000 message × 4 KiB khoảng 40 MiB payload thô; 10.000 message × 2 MiB đã khoảng 20 GiB, chưa tính index, replication, broker metadata và disk overhead.

Một retry queue nên có:

- Maximum message count.
- Maximum total payload bytes hoặc storage quota.
- Maximum single-message bytes.
- Maximum delayed-message age.
- Maximum in-flight deliveries.
- Maximum consumer concurrency.
- Maximum waiter/pending task count ở ứng dụng.
- Retention và overflow policy.

Khi queue đầy, không tự động bỏ message đáng tin cậy. Có thể backpressure producer, dừng/giảm consumer, reject enqueue mới hoặc ghi vào durable overflow storage theo contract. Với dữ liệu loss-tolerant, drop policy chỉ được dùng khi nghiệp vụ cho phép và phải có metric/audit.

## 15. Giới hạn DLQ và xử lý khi DLQ đầy

DLQ cũng có thể đầy nếu một schema deployment lỗi làm hàng loạt message bị chuyển vào đó. Cần giới hạn:

- Record count và total bytes.
- Maximum payload/error detail per record.
- Retention theo loại dữ liệu và yêu cầu pháp lý.
- Tốc độ nhận và tốc độ operator redrive.
- Số lần redrive và generation tối đa.
- Dung lượng archive/object storage.

Nếu DLQ đầy, không được âm thầm ack và xóa message gốc khi message cần bảo toàn. Có thể pause consumer hoặc giữ message unacked để backpressure, nhưng cần tránh vòng redelivery nóng. Phương án khác là durable quarantine storage đã được cấp quota và xác nhận ghi thành công.

DLQ full là một tình trạng vận hành cần cảnh báo mức cao. Cần có runbook để tăng quota có kiểm soát, archive, sửa nguyên nhân hoặc xử lý message cũ. Tăng dung lượng chỉ trì hoãn vấn đề nếu poison message vẫn tiếp tục phát sinh.

## 16. Retry queue theo delay tier

Một cách triển khai là dùng nhiều queue/topic cho các khoảng chờ:

| Queue | Delay mục tiêu | Dùng khi |
|---|---:|---|
| `retry-short` | 1–5 giây | Lỗi mạng ngắn, throttling nhẹ |
| `retry-medium` | 30–60 giây | Dependency đang phục hồi hoặc quota reset |
| `retry-long` | 5–15 phút | Sự cố kéo dài nhưng message vẫn còn giá trị |
| `dead-letter` | Không tự giao lại | Cần điều tra hoặc redrive có kiểm soát |

Các giá trị chỉ là ví dụ, không phải cấu hình mặc định. Mỗi queue phải có capacity, retention, consumer rate và monitoring riêng. Nếu dùng delay tier, message có thể được giao sớm/muộn hơn thời điểm chính xác tùy broker; consumer vẫn phải kiểm tra `nextAttemptAt` hoặc contract thời gian.

Tránh để consumer lấy message từ queue dài hạn rồi giữ trong RAM/sleep đến lúc đến hạn. Điều đó biến delayed queue thành waiter không bounded trong process.

## 17. Retry và thứ tự message

Retry có thể làm thay đổi thứ tự xử lý. Giả sử cùng một account có event A rồi B. A thất bại và được đưa sang retry queue; B ở main queue có thể được xử lý trước A. Khi A quay lại, thứ tự nghiệp vụ đã bị đảo.

Nếu thứ tự quan trọng:

- Partition theo aggregate/key và chỉ cho một operation active theo key.
- Dùng sequence number/version để từ chối event cũ hoặc phát hiện gap.
- Giữ partition/key blocked cho đến khi event trước hoàn tất nếu contract yêu cầu strict ordering.
- Thiết kế event handler để xử lý out-of-order khi nghiệp vụ cho phép.
- DLQ event có thể tạo gap; cần policy pause partition, skip có audit hoặc compensation.

Không mặc định retry queue bảo toàn ordering của main queue. Với broker FIFO/partitioned, hãy kiểm tra semantics của delayed retry, visibility timeout và dead-letter transfer theo đúng sản phẩm/phiên bản.

## 18. Visibility timeout, lease và xử lý lâu

Một số broker dùng visibility timeout/lease: sau khi giao message, broker tạm ẩn message khỏi consumer khác trong một khoảng thời gian. Consumer phải ack trước khi lease hết hoặc gia hạn lease nếu xử lý lâu.

Nếu xử lý vượt lease mà không gia hạn, message có thể được giao lại trong khi consumer đầu vẫn đang làm việc. Hai consumer có thể thực hiện cùng side effect.

Chính sách cần:

- Chọn visibility timeout lớn hơn thời gian xử lý thường gặp nhưng không quá dài.
- Gia hạn lease theo heartbeat khi operation còn tiến triển.
- Có hard deadline tổng để worker không giữ message vô hạn.
- Dùng idempotency vì duplicate delivery vẫn có thể xảy ra.
- Khi retry được schedule bền vững, ack delivery hiện tại đúng thời điểm.
- Khi worker crash, lease hết hạn cho phép message được giao lại.

Không dùng heartbeat để kéo dài một operation đã treo vô hạn. Theo dõi progress và giới hạn tổng thời gian xử lý.

## 19. Redrive DLQ an toàn

Redrive là thao tác đưa message từ DLQ trở lại luồng xử lý. Đây là một thay đổi vận hành có thể tạo tải lớn và lặp side effect nếu thực hiện không kiểm soát.

Quy trình redrive nên:

1. Xác định nguyên nhân gốc đã được sửa: code, schema, credential, dependency hoặc dữ liệu.
2. Chọn tập message theo thời gian, failure code, source, tenant hoặc schema version.
3. Kiểm tra payload size, checksum, schema compatibility và idempotency key.
4. Chạy dry-run để đếm message, tổng bytes và dự báo tốc độ.
5. Redrive theo batch nhỏ với rate limit và concurrency cap.
6. Ghi `redriveGeneration`, operator/action ID và timestamp.
7. Theo dõi success, retry, duplicate, DLQ return và downstream latency.
8. Dừng redrive tự động nếu failure rate hoặc queue depth vượt ngưỡng.

Không xóa record DLQ gốc trước khi message được publish lại bền vững và trạng thái redrive được ghi nhận. Nếu publish thành công nhưng đánh dấu nguồn thất bại, có thể redrive trùng; dùng transfer ID/idempotency để reconcile.

Giữ lịch sử gốc để audit. Nếu payload cần sửa, lưu bản sửa cùng provenance và checksum thay vì ghi đè mất nội dung ban đầu.

## 20. Bảo mật và dữ liệu nhạy cảm trong DLQ

DLQ thường chứa payload lỗi mà hệ thống bình thường không xử lý được; đây có thể là nơi lưu dữ liệu nhạy cảm lâu hơn dự kiến.

Áp dụng:

- Encryption at rest và in transit.
- Access control theo role; quyền đọc payload tách khỏi quyền xem metrics.
- Audit mọi thao tác inspect, export, sửa và redrive.
- Mask/redact secret, token, credential và dữ liệu cá nhân trong error detail.
- Retention/TTL phù hợp với phân loại dữ liệu và quy định nội bộ.
- Không đưa payload đầy đủ hoặc token vào log/metric label.
- Nếu dùng object storage, giới hạn bucket policy, object retention và URL access.

Không giả định DLQ là vùng debug tự do. Operator chỉ nên truy cập phần dữ liệu cần thiết và phải có quy trình xóa/archive đúng policy.

## 21. Ví dụ luồng xử lý retry/DLQ

Pseudocode sau thể hiện thứ tự quyết định; API publish/ack thực tế phụ thuộc broker:

```java
void handle(Delivery delivery) throws Exception {
    Message message = delivery.message();
    try {
        validateEnvelopeAndPayload(message);
        processIdempotently(message);
    } catch (Exception failure) {
        FailureClass kind = classifier.classify(failure);

        if (kind.isRetryable()
                && retryPolicy.withinAttemptBudget(message)
                && retryPolicy.withinDeadline(message)) {
            RetryEnvelope retry = retryPolicy.nextEnvelope(message, failure);
            retryPublisher.publishDurably(retry);
        } else {
            DeadLetterRecord dead = deadLetterFactory.create(message, failure);
            deadLetterPublisher.publishDurably(dead);
        }
    }
    delivery.ack();
}
```

Đây là pseudocode, không phải implementation hoàn chỉnh. Không nên bắt `Throwable` rồi luôn retry; các lỗi fatal của JVM như `OutOfMemoryError` thường không thể xử lý an toàn bằng logic ứng dụng. Production code cần phân biệt exception nghiệp vụ, lỗi hạ tầng và lỗi fatal; chỉ ack sau khi kết quả hoặc việc chuyển queue đã được xác nhận bền vững.

Ack được đặt sau nhánh xử lý thành công hoặc sau khi chuyển retry/DLQ bền vững. Nếu ack thất bại sau khi side effect đã hoàn tất, broker có thể giao lại message; idempotency của consumer phải ngăn side effect lặp. Nếu ack thất bại sau khi transfer đã publish, transfer ID phải ngăn tạo envelope trùng. Không phân loại lỗi ack thành lỗi xử lý nghiệp vụ rồi tạo một retry mới.

Nếu `publishDurably()` thất bại, không ack delivery gốc. Broker có thể giao lại; transfer ID/idempotency phải ngăn tạo nhiều bản retry/DLQ giống nhau.

## 22. Xử lý batch và partial failure

Một batch có thể chứa nhiều message, trong đó chỉ một phần thất bại. Nếu broker/API hỗ trợ partial acknowledgement, xác nhận riêng message thành công và retry/DLQ riêng message lỗi.

Nếu chỉ có batch-level ack:

- Xử lý từng message idempotently để duplicate không gây side effect trùng.
- Chỉ ack batch khi mọi message đã được xử lý hoặc chuyển bền vững theo policy.
- Không để một poison message khiến toàn batch bị retry mãi mà không tách được phần lỗi.
- Giới hạn batch size và tổng payload bytes; batch count nhỏ vẫn có thể chứa payload lớn.

Khi batch retry, message đã thành công có thể bị giao lại. Inbox/dedupe key giúp consumer nhận diện chúng.

## 23. Retention, TTL và dọn queue

Retry/DLQ cần retention riêng:

- Retry message chỉ tồn tại đến deadline hoặc max elapsed time.
- DLQ giữ theo thời gian cần điều tra và redrive, có thể archive trước khi xóa.
- Payload lớn có thể nằm ở object storage với TTL tương ứng.
- Metadata/audit có thể cần retention lâu hơn payload nhạy cảm.
- Expired message cần cause riêng để phân biệt với permanent failure.

Không giữ retry message vô thời hạn. Message không còn giá trị nghiệp vụ vẫn chiếm disk, index, replication bandwidth và chi phí vận hành.

Không xóa DLQ theo TTL quá ngắn khiến operator chưa kịp điều tra. Cũng không giữ payload nhạy cảm vô thời hạn chỉ vì chưa có quy trình xử lý. Cần định nghĩa retention theo loại dữ liệu và khả năng archive.

## 24. Metrics và cảnh báo

Theo dõi main queue, retry queue và DLQ cùng lúc:

| Metric | Ý nghĩa |
|---|---|
| `queue_ready_messages` | Số message sẵn sàng xử lý |
| `queue_in_flight_messages` | Số delivery đang được consumer giữ |
| `queue_payload_bytes` | Tổng byte payload trong queue nếu broker cung cấp |
| `queue_oldest_message_age` | Tuổi message lâu nhất |
| `retry_scheduled_total` | Số message được schedule retry |
| `retry_attempt_total` | Số lần retry thực tế |
| `retry_delay` | Phân bố thời gian chờ retry |
| `retry_budget_remaining` | Ngân sách retry còn lại |
| `retry_queue_waiters` | Số tác vụ đang chờ retry capacity nếu ứng dụng quản lý |
| `retry_publish_failure_total` | Số lần không ghi được retry envelope |
| `dead_letter_total` | Số message vào DLQ |
| `dead_letter_bytes` | Tổng byte DLQ |
| `dead_letter_oldest_age` | Tuổi record DLQ lâu nhất |
| `dead_letter_by_failure_code` | Phân bố lỗi theo mã đã chuẩn hóa |
| `redrive_total` | Số message được redrive |
| `redrive_failure_total` | Số redrive thất bại hoặc quay lại DLQ |
| `consumer_processing_duration` | Thời gian xử lý message |
| `consumer_ack_failure_total` | Số lần ack thất bại |
| `duplicate_delivery_total` | Số delivery trùng được nhận diện |

Đặt cảnh báo khi retry rate tăng đột biến, oldest age vượt SLA, DLQ bytes gần quota, DLQ oldest age tăng, retry publish failure xuất hiện hoặc redrive làm downstream latency tăng.

Không dùng message ID, user ID hoặc full payload làm metric label vì cardinality và dữ liệu nhạy cảm. Dùng queue name, failure class, schema version/tier có tập giá trị hữu hạn.

## 25. Kiểm thử retry queue và DLQ

Một bộ test nên bao gồm:

1. Lỗi transient được schedule với backoff/jitter và attempt tăng đúng.
2. Lỗi permanent đi thẳng DLQ mà không retry vô ích.
3. Max attempts và max elapsed time được áp dụng đúng.
4. Message hết deadline không quay lại xử lý.
5. Retry queue đầy: message gốc không bị ack trước khi transfer bền vững.
6. Publish retry thành công nhưng ack gốc thất bại: duplicate transfer được dedupe.
7. DLQ đầy: message không bị mất âm thầm; consumer pause/backpressure theo policy.
8. Payload vượt byte limit bị reject/quarantine trước khi tạo allocation lớn.
9. Payload nén vượt decoded limit bị dừng.
10. Nhiều message lỗi cùng lúc không vượt retry budget và source concurrency.
11. Redrive theo batch/rate limit không tạo retry storm.
12. Redrive generation và idempotency key được giữ đúng.
13. Message có ordering key không vi phạm sequence policy sau retry.
14. Visibility timeout hết hạn không tạo side effect trùng nhờ idempotency.
15. Consumer crash ở các điểm trước/sau publish, ack và commit được recovery đúng.
16. Retention/archival xóa payload đúng hạn và giữ audit theo policy.

Dùng fake clock cho backoff/deadline, broker test container hoặc test broker có semantics tương đương production, và failure injection để crash ở từng bước transfer. Test không nên chỉ mock `publish()` thành công; cần xác minh durability, redelivery và duplicate behavior.

## 26. Những sai lầm thường gặp

- **Retry mọi exception:** lỗi permanent tạo vòng lặp. Phân loại lỗi trước.
- **Retry ngay lập tức:** gây retry storm. Dùng exponential backoff, jitter và retry budget.
- **Sleep trong consumer:** giữ thread và resource khi chờ. Dùng delayed queue/scheduler bền vững.
- **Chỉ giới hạn max attempts:** message có thể tồn tại quá lâu. Thêm max elapsed time/deadline.
- **Ack trước khi publish retry/DLQ:** crash giữa hai bước làm mất message. Persist transfer trước rồi ack.
- **Cho rằng delivery exactly-once:** ack có thể mất và message được giao lại. Consumer phải idempotent.
- **Chỉ giới hạn queue count:** payload lớn làm tổng bytes vượt quota. Giới hạn count và bytes.
- **DLQ không có retention:** disk/index tăng mãi. Có archive và TTL rõ ràng.
- **Tự động redrive toàn bộ DLQ:** lặp lỗi và tạo burst. Dry-run, filter, rate limit và theo dõi.
- **Không giữ schema/version gốc:** không thể decode hoặc điều tra message cũ. Ghi schema metadata.
- **Lưu toàn bộ stack trace mỗi lần retry:** metadata phình to và có thể lộ secret. Giữ error detail có giới hạn.
- **Bỏ qua ordering:** message sau có thể vượt message trước. Dùng sequence/version hoặc policy partition.
- **Dùng retry queue để che source đang hỏng:** queue tăng không giới hạn. Circuit breaker, backpressure và cảnh báo.
- **Coi DLQ là nơi lưu dữ liệu nhạy cảm vô thời hạn:** áp dụng access control, encryption và retention.

## 27. Checklist thiết kế và vận hành

- Đã phân loại lỗi transient, throttling, permanent và configuration chưa?
- Retry policy có exponential backoff, jitter, max delay và max attempts không?
- Có max elapsed time/deadline và retry budget toàn cục không?
- Có tránh sleep/block worker trong thời gian chờ retry không?
- Retry envelope có message ID, idempotency key, attempt, timestamp và schema version không?
- Chỉ ack message gốc sau khi retry/DLQ được ghi bền vững không?
- Transfer retry/DLQ có idempotent khi ack bị mất không?
- Consumer có idempotency/deduplication cho duplicate delivery không?
- Main queue, retry queue và DLQ có giới hạn count, bytes và single-message size không?
- Payload có giới hạn cả trước và sau giải nén không?
- DLQ có retention, archive, access control và encryption không?
- DLQ full có backpressure/pause thay vì mất message âm thầm không?
- Redrive có dry-run, filter, rate limit, generation và audit không?
- Ordering/partition semantics có được xác định sau retry không?
- Visibility timeout/lease có phù hợp processing time và heartbeat không?
- Metrics có oldest age, retry rate, DLQ bytes, failure code và redrive rate không?
- Đã kiểm thử crash giữa publish/ack/commit, duplicate delivery và source chậm chưa?

## 28. Kết luận

Retry queue dành cho lỗi có khả năng phục hồi; DLQ giữ message đã vượt retry policy hoặc cần điều tra. Retry cần phân loại lỗi, exponential backoff, jitter, max attempts, deadline và retry budget để không khuếch đại sự cố. Message gốc chỉ được acknowledge sau khi retry/DLQ đã được lưu bền vững, và consumer vẫn phải idempotent vì duplicate delivery có thể xảy ra.

Giới hạn phải áp dụng cho cả số message, tổng byte, kích thước từng payload, tuổi message, số lần redrive và tốc độ xử lý. Poison message cần được quarantine với metadata có giới hạn, không lặp vô hạn. DLQ cần retention, bảo mật, quota và quy trình redrive có kiểm soát. Khi đo queue depth, oldest age, retry rate, DLQ bytes, loader/consumer concurrency và publish/ack failure, đội vận hành có thể nhận ra backlog hoặc dependency suy giảm trước khi queue, disk và runtime resource cạn kiệt.
