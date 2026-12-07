# Lùi thời gian thử lại, giới hạn lần thử và bản ghi lỗi kéo dài

## Mục tiêu bài học

Trong **Dataflow Programming**, một record có thể đi qua nhiều operator và dịch vụ bên ngoài. Một bước xử lý đôi khi thất bại vì lỗi mạng, dịch vụ tạm ngừng, giới hạn tốc độ, dữ liệu sai định dạng hoặc vi phạm quy tắc nghiệp vụ. Nếu mọi lỗi đều được retry ngay lập tức và vô hạn, pipeline có thể tạo retry storm, giữ queue đầy và làm lỗi lan rộng.

Một chiến lược phục hồi cần phân loại lỗi, chọn thời điểm thử lại, giới hạn tổng số lần thử và xác định nơi lưu những record không thể xử lý thành công. **Exponential backoff** làm khoảng chờ tăng dần; **retry limit/budget** ngăn một record chiếm tài nguyên vô hạn; **dead-letter queue (DLQ)** giữ lại record lỗi kéo dài để điều tra hoặc xử lý lại có kiểm soát.

Sau bài học, người học có thể:

- Phân biệt lỗi tạm thời, lỗi vĩnh viễn và lỗi chưa xác định.
- Thiết kế exponential backoff, jitter và xử lý Retry-After.
- Xác định max attempts, deadline, retry budget và giới hạn đồng thời.
- Tránh retry storm, head-of-line blocking và khuếch đại tải.
- Phân biệt poison record với lỗi hạ tầng kéo dài.
- Thiết kế DLQ envelope, retention, quan sát và redrive.
- Bảo toàn ACK, checkpoint, ordering và idempotency khi retry.
- Hiện thực retry policy bằng Java 17 và kiểm thử các trường hợp biên.

## 1. Vì sao retry cần có giới hạn?

Giả sử một dataflow xử lý đơn hàng:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> E["Enrich"]
    E --> P["Persist"]
    P --> A["Acknowledge"]
    E -.->|"failure"| R["Retry policy"]
    R -.->|"retry"| E
    R -.->|"exhausted / permanent"| D["Dead-letter queue"]
~~~

Retry giúp xử lý lỗi tạm thời mà không cần người vận hành can thiệp. Ví dụ database vừa restart, kết nối TCP bị reset hoặc API trả HTTP 503 trong thời gian ngắn. Nhưng retry không sửa được mọi lỗi:

- Record thiếu trường bắt buộc sẽ tiếp tục thất bại dù thử lại 100 lần.
- Credential sai sẽ không tự đúng sau một khoảng chờ.
- Database quá tải có thể càng quá tải nếu mọi worker retry cùng lúc.
- Một record lỗi có thể giữ partition và ngăn các record sau tiến triển.

Retry phải trả lời bốn câu hỏi:

1. Lỗi này có khả năng tự phục hồi không?
2. Khi nào được phép thử lại?
3. Thử tối đa bao nhiêu lần hoặc trong bao lâu?
4. Nếu vẫn thất bại, record và tiến độ source được xử lý thế nào?

### Retry là một phần của flow control

Một record đang chờ retry vẫn chiếm tài nguyên: memory, retry queue, timer, connection pool hoặc slot xử lý. Vì vậy retry policy phải phối hợp với backpressure, bounded queue, concurrency limit và deadline.

Nếu worker nhận 10.000 record/giây nhưng downstream chỉ xử lý được 5.000 record/giây, retry không thể tạo thêm năng lực. Nó chỉ làm tăng lượng công việc đang chờ.

## 2. Phân loại lỗi trước khi retry

Không nên quyết định retry chỉ dựa trên việc có exception. Cần phân loại theo nguyên nhân và khả năng phục hồi:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Transient | Connection reset, timeout ngắn, HTTP 503 | Retry có backoff |
| Throttling | HTTP 429, quota tạm thời | Tôn trọng Retry-After, giảm tốc |
| Permanent/data error | Schema không hợp lệ, thiếu field bắt buộc | Không retry; DLQ hoặc reject |
| Authorization/configuration | Token hết hạn, permission sai, endpoint sai | Dừng hoặc retry sau khi config được sửa |
| Resource pressure | Pool hết connection, queue đầy | Backpressure, giảm concurrency; retry có giới hạn |
| Unknown | Exception chưa phân loại | Chính sách bảo thủ, log và giới hạn thử |

Phân loại còn phụ thuộc contract của dịch vụ. Ví dụ HTTP 400 thường là lỗi request, nhưng một API có thể dùng 400 cho một tình huống có thể khắc phục. HTTP 500 thường có thể tạm thời, nhưng lỗi logic ứng dụng trả 500 có thể lặp lại mãi.

### Retryable và non-retryable

~~~text
if failure is transient:
    schedule retry if budget remains
else:
    route to permanent-failure handling
~~~

Một classifier nên xét:

- Loại exception và nguyên nhân gốc.
- Mã phản hồi từ remote service.
- Thông tin Retry-After hoặc quota reset.
- Trạng thái circuit breaker.
- Deadline còn lại.
- Số lần thử đã dùng.

Không retry các lỗi lập trình như NullPointerException hoặc invariant violation một cách mặc định. Chúng thường cần sửa code hoặc dữ liệu.

### Phân biệt lỗi của record và lỗi của partition

Một record có thể bị lỗi độc lập, ví dụ JSON sai schema. Một partition có thể bị lỗi do broker mất kết nối hoặc state backend không sẵn sàng. Hai loại lỗi cần phạm vi phục hồi khác nhau:

- Record-level failure có thể được đưa vào DLQ mà không dừng các record khác nếu semantics cho phép.
- Partition-level failure thường cần pause/retry partition, phục hồi state hoặc fail task để runtime restart.

Không nên đưa toàn bộ record trong partition vào DLQ chỉ vì broker tạm mất kết nối.

## 3. Exponential backoff

**Exponential backoff** tăng thời gian chờ sau mỗi lần thất bại. Với:

- d0: thời gian chờ ban đầu.
- n: số lần thất bại đã xảy ra.
- dmax: thời gian chờ tối đa.

Khoảng chờ cơ sở:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Ví dụ d0 = 500 ms, dmax = 8 giây:

| Lần thất bại | Khoảng chờ cơ sở |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 giây |
| 3 | 2 giây |
| 4 | 4 giây |
| 5 | 8 giây |
| 6 trở đi | 8 giây |

Khoảng chờ tăng giúp hệ thống có thời gian phục hồi và tránh liên tục gửi request tới dịch vụ đang quá tải.

### Vì sao không retry ngay?

Nếu 5.000 worker cùng gặp timeout và retry sau 100 ms, tất cả có thể đồng loạt gọi lại cùng một dịch vụ. Nếu dịch vụ chưa phục hồi, đợt retry tiếp theo lại tạo tải lớn hơn. Backoff giãn các lần gọi và giúp giảm áp lực.

### Cap là bắt buộc

Không để delay tăng vô hạn. Cần giới hạn:

- Max delay cho một lần chờ.
- Max attempts cho một record.
- Max elapsed time/deadline cho toàn bộ công việc.
- Retry budget cho worker, partition, tenant hoặc service.

Max delay giới hạn thời gian giữa hai lần thử; nó không thay thế max attempts hoặc deadline.

## 4. Jitter để tránh retry đồng loạt

Backoff thuần túy vẫn có thể khiến nhiều worker retry cùng thời điểm nếu chúng cùng thất bại và dùng cùng cấu hình. **Jitter** thêm biến thiên ngẫu nhiên vào delay để phân tán request theo thời gian.

Một dạng symmetric jitter:

\[
d'_n = d_n \times U(1-j,\;1+j)
\]

Trong đó U là số ngẫu nhiên đều và j là jitter ratio từ 0 đến 1. Kết quả cuối vẫn bị giới hạn bởi max delay.

Một dạng full jitter:

\[
d'_n = U(0,\;d_n)
\]

Full jitter chọn delay ngẫu nhiên từ 0 đến backoff cap. Một dạng decorrelated jitter chọn delay mới dựa trên delay trước và giới hạn cấu hình, giúp tránh nhiều client đồng bộ ở cùng một chu kỳ.

### Minh họa

~~~text
Không jitter:
  worker A retry lúc 10:00:02
  worker B retry lúc 10:00:02
  worker C retry lúc 10:00:02

Có jitter:
  worker A retry lúc 10:00:01.4
  worker B retry lúc 10:00:02.2
  worker C retry lúc 10:00:01.8
~~~

Các mốc trên chỉ minh họa. Jitter không làm tăng năng lực của dịch vụ; nó giảm sự đồng bộ của retry traffic.

### Retry-After

Một số API trả Retry-After hoặc thông tin quota reset. Client nên tôn trọng hướng dẫn này khi hợp lệ:

- Không retry trước thời điểm dịch vụ yêu cầu.
- Vẫn áp dụng deadline và max delay của client.
- Thêm jitter nhỏ sau thời điểm được phép nếu nhiều client có thể cùng thức dậy.
- Xử lý giá trị header sai định dạng hoặc vượt giới hạn theo policy.

Không dùng Retry-After để bỏ qua deadline hoặc retry budget của pipeline.

## 5. Max attempts, deadline và retry budget

Ba giới hạn này giải quyết ba vấn đề khác nhau:

| Giới hạn | Ý nghĩa | Ví dụ |
|---|---|---|
| Max attempts | Tổng số lần gọi operation tối đa, tính cả lần đầu | 5 attempts |
| Deadline | Thời điểm muộn nhất operation còn được phép tiếp tục | Hoàn tất trong 20 giây |
| Retry budget | Tổng lượng retry được phép trong một phạm vi/tỷ lệ | Tối đa 100 retry mỗi phút |

### Đếm attempts nhất quán

Nếu maxAttempts = 4, nghĩa là:

~~~text
Attempt 1: lần xử lý ban đầu
Attempt 2: retry thứ nhất
Attempt 3: retry thứ hai
Attempt 4: retry thứ ba
Sau thất bại ở attempt 4: hết lượt
~~~

Một số thư viện dùng maxRetries để đếm số lần retry ngoài lần đầu. Khi cấu hình qua nhiều lớp, phải xác định rõ cách đếm để không vô tình cho phép nhiều lần gọi hơn dự kiến.

### Deadline end-to-end

Deadline nên được truyền qua các stage downstream thay vì mỗi stage tự tạo timeout mới:

~~~text
remaining = deadline - now

Nếu remaining <= 0:
  không bắt đầu attempt mới
Nếu retryDelay >= remaining:
  không schedule retry đó
~~~

Nếu mỗi stage có timeout 10 giây và pipeline có 5 stage, tổng thời gian có thể vượt 50 giây. Deadline chung giúp pipeline tôn trọng SLA đầu-cuối.

### Retry budget

Max attempts cho từng record vẫn có thể tạo tải lớn khi hàng triệu record cùng thất bại. Retry budget giới hạn retry ở phạm vi rộng hơn:

- Per request/record.
- Per partition hoặc worker.
- Per service/tenant.
- Toàn hệ thống theo cửa sổ thời gian.

Ví dụ cho phép tối đa 10% số request gần đây là retry. Khi vượt budget, worker có thể fail fast, mở circuit breaker hoặc chuyển một số record sang trạng thái chờ dài hơn.

### Không để retry kéo dài vô hạn

Một record không nên chiếm tài nguyên mãi mãi. Hãy kết hợp max attempts, deadline và retry budget. Khi hết giới hạn, quyết định rõ: DLQ, fail partition, dừng pipeline hay yêu cầu can thiệp.

## 6. Retry queue, backpressure và head-of-line blocking

Nếu một worker giữ record lỗi trong bộ nhớ và sleep để chờ retry, nó có thể không xử lý record khác. Khi số record lỗi tăng, worker pool bị chiếm hết bởi các công việc đang chờ.

~~~mermaid
flowchart LR
    I["Input"] --> W["Worker"]
    W -->|"success"| O["Output / ACK"]
    W -->|"transient failure"| Q["Delayed retry queue"]
    Q -->|"due and budget available"| W
    W -->|"permanent / exhausted"| D["DLQ"]
~~~

### Delayed retry queue

Thay vì giữ thread ngủ, có thể lưu retry item cùng due time rồi để scheduler phát lại khi tới hạn. Queue nên có giới hạn theo count và byte.

Thông tin tối thiểu của retry item:

- Event ID và payload/reference tới payload.
- Attempt count.
- Next eligible time.
- Deadline và retry policy version.
- Partition/key/sequence nếu cần giữ thứ tự.
- Last failure classification và error code.

### Head-of-line blocking

Nếu partition yêu cầu strict ordering, một record lỗi có thể chặn các record sau. Có các lựa chọn:

- Pause partition tới khi record thành công hoặc được đưa vào DLQ bền vững.
- Đưa record sang retry lane riêng và tiếp tục record sau nếu nghiệp vụ cho phép out-of-order.
- Dùng sequence/version để downstream phát hiện gap.
- Chia partition nhỏ hơn theo key để một key lỗi không chặn mọi key khác.

Không tự ý bỏ qua record lỗi nếu phép tính phụ thuộc thứ tự hoặc state của các record trước đó.

### Bounded retry queue

Retry queue cũng là một buffer. Nếu queue đầy:

- Dừng nhận thêm hoặc pause source partition.
- Áp dụng backpressure ngược upstream.
- Ghi retry state bền vững nếu kiến trúc hỗ trợ.
- Từ chối hoặc route theo overflow policy đã định nghĩa.

Không chuyển retry queue thành một bộ nhớ vô hạn.

## 7. Poison record và lỗi kéo dài

**Poison record** là record liên tục làm một stage thất bại do nội dung hoặc điều kiện gắn với chính record đó. Ví dụ:

- JSON không parse được.
- Field bắt buộc bị thiếu.
- Enum có giá trị không được hỗ trợ.
- Payload vượt giới hạn.
- Tham chiếu tới entity không tồn tại và không có khả năng xuất hiện.
- Một record kích hoạt bug có thể tái hiện trong logic xử lý.

Một record có thể là poison với phiên bản consumer hiện tại nhưng xử lý được sau khi schema hoặc code được sửa. Vì vậy cần lưu record gốc và metadata đủ để redrive.

### Poison record khác transient failure

| Dấu hiệu | Transient failure | Poison record |
|---|---|---|
| Phụ thuộc hạ tầng | Thường có | Không nhất thiết |
| Retry có thể tự thành công | Có thể | Thường không |
| Phạm vi ảnh hưởng | Có thể nhiều record | Thường một record hoặc nhóm payload |
| Hướng xử lý | Backoff và retry | Reject/DLQ hoặc sửa dữ liệu |
| Điều tra | Service health, network, quota | Payload, schema, business rule, code |

Không kết luận một record là poison chỉ vì nó đã retry nhiều lần. Một dependency outage kéo dài có thể làm hàng loạt record cùng thất bại. Cần phân loại nguyên nhân để tránh đưa dữ liệu tốt vào DLQ trong lúc dịch vụ đang ngừng.

## 8. Dead-letter queue (DLQ)

DLQ là nơi lưu bền vững các record không thể tiếp tục theo luồng xử lý bình thường sau khi policy quyết định dừng retry hoặc record bị xác định là permanent failure.

~~~mermaid
flowchart TD
    E["Incoming record"] --> H["Handler"]
    H --> S{"Success?"}
    S -->|"Yes"| A["Commit output and ACK"]
    S -->|"No"| C{"Failure classification"}
    C -->|"Transient + budget"| R["Backoff / retry"]
    R --> H
    C -->|"Permanent or exhausted"| D["Persist DLQ envelope"]
    D --> K["ACK source after durable handoff"]
    K --> I["Inspect / repair / redrive"]
~~~

### DLQ envelope nên chứa gì?

| Trường | Mục đích |
|---|---|
| Original payload hoặc immutable reference | Giữ dữ liệu có thể điều tra và phát lại |
| Event ID / source key | Nhận diện record và chống duplicate |
| Source topic/partition/offset hoặc sequence | Truy vết vị trí nguồn |
| Schema/version | Biết cách giải mã payload |
| First/last failure time | Biết lỗi kéo dài bao lâu |
| Attempt count | Biết đã thử bao nhiêu lần |
| Error class/code và classification | Phân loại nguyên nhân |
| Sanitized error message/stack reference | Hỗ trợ điều tra |
| Pipeline/operator/version | Xác định logic đã xử lý record |
| Trace/correlation ID | Liên kết log và trace |
| Retry policy version | Biết policy đã áp dụng |
| Redrive metadata | Ghi nhận ai/khi nào/phương thức phát lại |

Không lưu bí mật, token xác thực hoặc dữ liệu nhạy cảm không cần thiết trong error message. Áp dụng kiểm soát truy cập, encryption, retention và audit cho DLQ như một kho dữ liệu vận hành.

### Khi nào ACK source?

Không ACK source trước khi record đã có kết quả bền vững:

- Xử lý thành công và output đã commit theo contract.
- Hoặc DLQ envelope đã được ghi bền vững.

Nếu ghi DLQ thất bại, source record vẫn cần được giữ lại/retry theo semantics của source. Nếu ACK trước rồi process crash, record có thể mất vĩnh viễn.

Nếu source và DLQ không cùng transaction, có thể cần idempotent DLQ write theo event ID và cơ chế đối soát để xử lý trường hợp ghi DLQ thành công nhưng ACK source thất bại.

## 9. Redrive: phát lại record từ DLQ

**Redrive** là quá trình đưa record từ DLQ trở lại pipeline sau khi nguyên nhân lỗi đã được sửa hoặc có policy xử lý mới.

Trước khi redrive:

1. Phân loại nguyên nhân: payload, schema, business rule, code hay dependency.
2. Xác định phạm vi record bị ảnh hưởng.
3. Sửa nguyên nhân hoặc chọn consumer/version có thể xử lý.
4. Kiểm tra schema compatibility và idempotency.
5. Chọn tốc độ, batch size và concurrency cho redrive.
6. Theo dõi kết quả và giới hạn số lần redrive.

### Redrive không phải replay mù quáng

Nếu record lỗi do schema cũ, phát lại vào cùng consumer mà không migrate hoặc hỗ trợ schema sẽ tiếp tục thất bại. Nếu record đã tạo side effect một phần trước khi lỗi, redrive có thể tạo duplicate.

### Tốc độ redrive

Không đẩy toàn bộ DLQ vào production cùng lúc. Redrive cần:

- Rate limit riêng.
- Bounded queue và backpressure.
- Batch size có giới hạn.
- Circuit breaker hoặc pause khi lỗi tăng.
- Theo dõi tỷ lệ thành công, retry và DLQ mới phát sinh.

Một redrive job có thể chạy theo lô nhỏ, bắt đầu với một tập record kiểm thử, rồi tăng tốc khi metrics ổn định.

### Giữ identity qua redrive

Giữ event ID gốc để idempotency/deduplication nhận ra đây là cùng một event. Có thể thêm redrive attempt ID hoặc replay generation để truy vết, nhưng không đổi business identity.

## 10. Idempotency và side effects khi retry

Retry có thể gọi operation nhiều lần. Nếu operation tạo side effect không idempotent, một record có thể bị tính hai lần.

Ví dụ:

~~~text
Tài khoản ban đầu: 1.000
Event E: trừ 100

Attempt 1:
  database trừ 100 thành công
  response bị timeout trước khi client nhận được

Attempt 2:
  client gửi lại E
  database trừ thêm 100

Số dư sai: 800 thay vì 900
~~~

Timeout không chứng minh operation đã thất bại; server có thể đã commit nhưng response bị mất.

### Idempotency key

Gửi event ID hoặc idempotency key ổn định tới sink:

~~~text
apply(eventId, command):
  nếu eventId đã commit:
    trả lại kết quả đã lưu
  nếu chưa:
    thực hiện side effect và lưu eventId trong cùng transaction
~~~

Các cách khác:

- Upsert theo business key và version.
- Unique constraint chống ghi trùng.
- Transactional inbox/outbox.
- Compare-and-set theo sequence.
- Lưu processed-event marker cùng state update.

### Idempotency không thay thế ordering

Hai event khác ID nhưng tới sai thứ tự vẫn có thể tạo state sai. Nếu nghiệp vụ yêu cầu thứ tự, cần sequence number, version hoặc partition ordering. Idempotency ngăn cùng một event có hiệu lực nhiều lần; nó không tự sắp xếp các event khác nhau.

## 11. Retry storm, circuit breaker và giảm tải

Khi downstream mất khả năng phục vụ, retry từ nhiều upstream có thể khuếch đại tải. Một số cơ chế phối hợp:

- **Exponential backoff + jitter:** giãn và phân tán thời điểm thử lại.
- **Retry budget:** giới hạn tổng retry.
- **Concurrency limit:** giới hạn số request đồng thời.
- **Rate limiter:** giới hạn tốc độ gửi.
- **Circuit breaker:** tạm ngừng gọi dependency khi tỷ lệ lỗi vượt ngưỡng, sau đó thử lại ở trạng thái half-open.
- **Bulkhead:** cô lập pool/tài nguyên để một dependency lỗi không chiếm toàn bộ worker.
- **Backpressure:** giảm tốc độ upstream khi queue hoặc downstream đã đầy.

~~~mermaid
flowchart TD
    U["Upstream"] --> Q["Bounded queue"]
    Q --> L["Rate / concurrency limiter"]
    L --> CB["Circuit breaker"]
    CB --> D["Dependency"]
    D -->|"transient failure"| R["Retry scheduler"]
    R --> Q
    CB -->|"open"| P["Pause / fail fast"]
    P --> Q
~~~

Circuit breaker không thay thế retry policy. Khi breaker open, không nên tiếp tục tạo nhiều retry timer ngắn cho cùng dependency. Có thể giữ công việc trong bounded delayed queue hoặc để source retry theo cơ chế riêng.

### Phân biệt retry và redrive

- Retry là thử lại tự động trong giới hạn của một lần xử lý.
- Redrive là phát lại record đã được chuyển vào DLQ sau khi có quyết định vận hành.

Hai luồng cần budget, rate limit và metric riêng để redrive không cạnh tranh vô hạn với traffic bình thường.

## 12. Java 17: tính exponential backoff có jitter

Ví dụ sau mô tả policy thuần: maxAttempts tính cả lần đầu; delay cơ sở tăng gấp đôi sau mỗi lần thất bại và bị chặn bởi maxDelay; symmetric jitter phân tán thời điểm retry.

~~~java
import java.time.Duration;
import java.util.Random;

record RetryPolicy(
    int maxAttempts,
    Duration baseDelay,
    Duration maxDelay,
    double jitterRatio
) {
    RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be >= 1");
        }
        if (baseDelay.isNegative() || maxDelay.isNegative()
                || baseDelay.compareTo(maxDelay) > 0) {
            throw new IllegalArgumentException("Invalid delay range");
        }
        if (jitterRatio < 0.0 || jitterRatio > 1.0) {
            throw new IllegalArgumentException("jitterRatio must be in [0, 1]");
        }
    }

    boolean hasAnotherAttempt(int failedAttempt) {
        return failedAttempt < maxAttempts;
    }

    Duration delayAfterFailure(int failedAttempt, Random random) {
        if (failedAttempt < 1) {
            throw new IllegalArgumentException("failedAttempt must be >= 1");
        }

        long cap = baseDelay.toMillis();
        long max = maxDelay.toMillis();

        for (int i = 1; i < failedAttempt && cap < max; i++) {
            cap = cap > max / 2 ? max : Math.min(max, cap * 2);
        }

        double multiplier =
            1.0 - jitterRatio + (2.0 * jitterRatio * random.nextDouble());
        long jittered = Math.round(cap * multiplier);
        return Duration.ofMillis(Math.min(max, jittered));
    }
}

public class RetryPolicyDemo {
    public static void main(String[] args) {
        RetryPolicy policy = new RetryPolicy(
            5,
            Duration.ofMillis(500),
            Duration.ofSeconds(8),
            0.25
        );

        Random random = new Random(42); // Seed cố định để minh họa lặp lại.
        for (int failedAttempt = 1; failedAttempt <= 5; failedAttempt++) {
            if (!policy.hasAnotherAttempt(failedAttempt)) {
                System.out.println("Attempts exhausted");
                break;
            }
            Duration delay = policy.delayAfterFailure(failedAttempt, random);
            System.out.printf(
                "Failure %d -> wait %d ms before next attempt%n",
                failedAttempt, delay.toMillis()
            );
        }
    }
}
~~~

Điểm cần nhớ:

- Attempt đầu tiên không có delay trước khi chạy.
- Sau failure ở attempt 1, policy tính delay cho attempt 2.
- Với maxAttempts=5, thất bại ở attempt 5 kết thúc retry.
- Jitter làm thời gian cụ thể thay đổi; seed cố định chỉ giúp ví dụ dễ lặp lại.
- Policy này chưa triển khai scheduler, deadline, retry budget hoặc DLQ; worker/orchestrator phải phối hợp các giới hạn đó.

### Pseudocode cho retry trong một dataflow worker

~~~text
onRecord(record):
  attempt = 1

  while attempt <= maxAttempts and before(deadline):
    result = invoke(record)

    if result.success:
      commitOutput()
      acknowledgeSource()
      return

    failure = classify(result.error)

    if failure is permanent:
      persistToDLQ(record, failure, attempt)
      acknowledgeSourceOnlyAfterDLQCommit()
      return

    if attempt == maxAttempts or retryBudgetExhausted():
      persistToDLQ(record, failure, attempt)
      acknowledgeSourceOnlyAfterDLQCommit()
      return

    delay = backoffWithJitter(attempt)
    if now + delay >= deadline:
      persistToDLQ(record, failure, attempt)
      acknowledgeSourceOnlyAfterDLQCommit()
      return

    scheduleRetry(record, attempt + 1, delay)
    return
~~~

Pseudocode nhấn mạnh rằng retry là một tác vụ được schedule; worker không nhất thiết phải giữ thread ngủ trong suốt delay. Việc ACK chỉ xảy ra sau output commit hoặc DLQ commit theo contract.

## 13. Quan sát và vận hành retry/DLQ

Các metric nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| retry_attempts_total | Tổng số attempt bổ sung |
| retry_success_total | Số record thành công sau retry |
| retry_exhausted_total | Số record hết attempts/deadline |
| retry_delay_seconds | Phân phối thời gian chờ |
| retry_queue_depth | Số record đang chờ retry |
| retry_queue_oldest_age | Tuổi record chờ lâu nhất |
| retry_budget_remaining | Retry budget còn lại |
| dependency_error_rate | Tỷ lệ lỗi của dependency |
| circuit_breaker_state | Closed/open/half-open |
| dlq_records_total | Số record được đưa vào DLQ |
| dlq_oldest_age | Tuổi record lâu nhất trong DLQ |
| redrive_success_total | Số record redrive thành công |
| redrive_failure_total | Số record redrive lại thất bại |

### Alert nên dựa vào xu hướng và tuổi dữ liệu

- Retry rate tăng nhanh so với baseline.
- Retry queue tăng liên tục hoặc vượt capacity.
- Oldest pending age vượt SLA.
- DLQ tăng đột biến theo pipeline/operator/error class.
- Một dependency liên tục ở circuit-open.
- Redrive tạo thêm DLQ với cùng error fingerprint.

Không chỉ alert theo tổng số DLQ; một số pipeline có tỷ lệ reject nghiệp vụ bình thường. Cần phân biệt permanent business rejection đã dự kiến với poison record bất thường hoặc lỗi hệ thống.

### Error fingerprint

Có thể nhóm lỗi theo:

- Operator/stage.
- Error class/code.
- Schema version.
- Dependency/endpoint.
- Sanitized message template.

Tránh dùng toàn bộ exception message hoặc event ID làm metric label vì cardinality cao và có thể lộ dữ liệu. Payload và stack trace đầy đủ nên nằm trong log có kiểm soát hoặc error store.

## 14. Kiểm thử retry và phục hồi

### Test cases

1. Operation thành công ở attempt đầu: không schedule retry.
2. Transient failure rồi thành công: retry theo delay đã tính.
3. Permanent failure: không retry, chuyển DLQ.
4. Thất bại tới maxAttempts: DLQ hoặc fail theo policy.
5. Deadline hết trước khi retry tới hạn: không schedule attempt mới.
6. Retry budget hết dù record còn attempts: dừng theo budget.
7. Retry-After lớn hơn max delay/deadline: áp dụng giới hạn đã định nghĩa.
8. DLQ write thất bại: source chưa được ACK.
9. DLQ write thành công nhưng source ACK thất bại: retry không tạo bản ghi DLQ trùng không kiểm soát.
10. Side effect đã commit nhưng response timeout: idempotency ngăn áp dụng hai lần.
11. Retry queue đầy: backpressure hoặc overflow policy hoạt động.
12. Redrive tạo lại cùng event ID: deduplication và trace vẫn đúng.

### Invariant

- Attempt count không vượt maxAttempts.
- Không bắt đầu attempt mới sau deadline.
- Delay không vượt maxDelay sau jitter/cap.
- Retry budget không bị âm hoặc bị dùng vượt giới hạn.
- Permanent failure không bị retry vô hạn.
- Source chỉ ACK sau khi output hoặc DLQ đã bền vững.
- Cùng event ID không tạo side effect lặp ngoài contract.
- Retry queue có giới hạn count/byte.
- DLQ envelope đủ thông tin để điều tra và redrive.
- Redrive có rate limit và không phá ordering đã yêu cầu.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Retry mọi exception | Lỗi dữ liệu lặp vô hạn | Classify transient/permanent |
| Retry ngay lập tức | Retry storm | Exponential backoff và jitter |
| Không có max attempts | Một record chiếm worker vô hạn | Max attempts và deadline |
| Chỉ giới hạn từng record | Cả hệ thống vẫn retry quá nhiều | Retry budget theo worker/service |
| Sleep trên worker thread | Cạn worker pool | Delayed queue/scheduler |
| Retry queue không giới hạn | Memory tăng vô hạn | Bounded queue và backpressure |
| Đưa mọi timeout vào DLQ ngay | Mất khả năng phục hồi lỗi hạ tầng | Retry transient có budget |
| Không lưu old payload/error metadata | Không thể điều tra hoặc redrive | DLQ envelope đầy đủ |
| ACK trước khi ghi DLQ | Record có thể mất | ACK sau durable handoff |
| Redrive toàn bộ cùng lúc | Gây quá tải lần nữa | Rate limit và batch nhỏ |
| Retry side effect không idempotent | Duplicate payment/update | Idempotency key và transaction |
| Bỏ qua ordering | State downstream sai | Sequence và partition policy |

## 16. Bài tập vận dụng

### Bài 1 — Tính exponential backoff

Một worker dùng initial delay 250 ms, multiplier 2 và max delay 4 giây. Hãy tính delay cơ sở sau năm lần thất bại. Nếu có symmetric jitter ratio 20%, khoảng delay có thể nằm trong miền nào trước khi áp dụng cap?

**Gợi ý:** các delay cơ sở là 250 ms, 500 ms, 1 s, 2 s, 4 s. Với cap 4 s, symmetric jitter 20% cho khoảng 3,2–4,8 s trước cap; delay cuối không vượt 4 s.

### Bài 2 — Max attempts và deadline

Policy cho phép 4 attempts tính cả lần đầu, deadline còn 3 giây. Sau attempt 2, delay dự kiến là 2 giây và timeout cho attempt tiếp theo là 2 giây. Có nên schedule attempt 3 không? Giải thích theo deadline end-to-end.

### Bài 3 — Phân loại lỗi

Phân loại các tình huống: HTTP 503, HTTP 429 kèm Retry-After, JSON thiếu field bắt buộc, database connection reset, credential hết hạn và NullPointerException. Nêu trường hợp nào retry, trường hợp nào cần sửa cấu hình hoặc đưa DLQ.

### Bài 4 — Poison record và dependency outage

Một partition có 10.000 record cùng thất bại vì database unavailable. Làm sao phân biệt outage với một poison record riêng lẻ? Vì sao không nên đưa toàn bộ 10.000 record vào DLQ ngay?

### Bài 5 — ACK và DLQ

Worker ghi DLQ thành công nhưng crash trước khi ACK source. Khi restart, record được đọc lại. Hãy thiết kế DLQ key/idempotency để không tạo bản ghi trùng và vẫn không mất record.

### Bài 6 — Retry storm

1.000 worker cùng gọi API và nhận timeout. Đề xuất kết hợp backoff, jitter, retry budget, rate limiter, circuit breaker và concurrency limit để giảm tải.

### Bài 7 — Redrive

DLQ có 2 triệu record do một schema version cũ. Sau khi consumer hỗ trợ schema mới, hãy thiết kế quy trình redrive theo lô, giữ event identity, kiểm soát tốc độ và theo dõi record thất bại lần nữa.

### Checklist trước khi triển khai retry

- Lỗi đã được phân loại transient, throttling, permanent hay unknown chưa?
- Max attempts có tính cả lần đầu và được cấu hình nhất quán không?
- Backoff có initial delay, multiplier và max delay không?
- Có jitter để tránh retry đồng loạt không?
- Có tôn trọng Retry-After và deadline end-to-end không?
- Retry budget được giới hạn theo record và phạm vi hệ thống chưa?
- Retry queue có bounded capacity và backpressure không?
- Poison record có được chuyển DLQ theo policy rõ ràng không?
- DLQ có payload/reference, event ID, source position, schema và error metadata không?
- Source ACK chỉ sau output commit hoặc DLQ durable handoff chưa?
- Side effect có idempotency key và ordering/version khi cần không?
- Redrive có rate limit, audit, dedupe và giới hạn lần phát lại không?
- Metrics/alert có theo dõi retry rate, queue age, exhausted attempts và DLQ growth không?

Retry an toàn cần kết hợp phân loại lỗi, exponential backoff có jitter, max attempts, deadline và retry budget. Lỗi dữ liệu không thể tự phục hồi cần được chuyển vào DLQ với metadata đủ để điều tra và redrive; lỗi hạ tầng cần được giữ trong luồng phục hồi có backpressure để không làm tăng tải. Khi source ACK, output commit, idempotency và ordering được thiết kế cùng nhau, retry giúp dataflow phục hồi mà không làm mất hoặc nhân đôi tác động của record.
