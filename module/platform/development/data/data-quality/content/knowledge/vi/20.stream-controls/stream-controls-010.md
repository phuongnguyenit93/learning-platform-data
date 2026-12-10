# Xử lý áp lực ngược và suy giảm khả năng kiểm tra

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **áp lực ngược (backpressure)** trong luồng dữ liệu, phân biệt nó với **độ trễ nguồn, consumer lag, tắc nghẽn đầu ra, bộ nhớ trạng thái tăng và quá tải dịch vụ tham chiếu**.
2. Phân biệt **khả năng xử lý dữ liệu** với **khả năng hoàn thành kiểm tra chất lượng** theo sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**.
3. Sử dụng hàng đợi **có giới hạn**, giới hạn đồng thời, cơ chế credits/rate limiting, tạm dừng và tiếp tục tiêu thụ, điều chỉnh lưu lượng, phân vùng và ưu tiên công việc **không làm mất khả năng truy vết**.
4. Thiết kế **chính sách suy giảm có kiểm soát**: phân loại rule bắt buộc, rule có thể trì hoãn, kết quả chưa đủ căn cứ, review, replay và data product tạm thời; **không báo PASS khi chưa chạy rule**.
5. Định nghĩa **ngân sách năng lực xử lý, độ trễ, backlog, checkpoint, thời hạn dữ liệu và nguồn tham chiếu**, xác định khi nào hệ thống có nguy cơ tràn bộ nhớ hoặc hết thời gian lưu message.
6. Xử lý đúng **offset/ack, at-least-once + idempotency, retry, dead-letter, checkpoint, transaction/outbox** để quá tải không gây mất hoặc nạp trùng bản ghi.
7. Thực hành **PostgreSQL** lưu bằng chứng từng cửa sổ/phiên kiểm tra luồng, so số record nhận/đã kiểm/chờ/bị cách ly, phát hiện thiếu rule và giám sát backlog, lag, trạng thái suy giảm.
8. Thực hành **Java 17+** xây dựng mô hình worker với bounded queue và chính sách từ chối rõ ràng; bảo toàn mã định danh source/record, chỉ ack sau khi xử lý/lưu kết quả được xác nhận và phát hiện quá tải.
9. Xây dựng runbook, cảnh báo, kiểm thử sự cố, khôi phục và kiểm toán cho **stream data quality** theo nguyên tắc fail-closed ở các cổng phát hành quan trọng.

**Bối cảnh:** Bài thuộc chương **Kiểm soát luồng** của module **DATA_QUALITY**. Module hướng đến data profiling, quy tắc, chỉ số, phát hiện bất thường, xử lý dữ liệu lỗi và giám sát pipeline bằng **SQL/Java**; chất lượng phải được đánh giá qua sáu chiều chứ không chỉ định dạng. Chủ đề trực tiếp là **áp lực ngược và suy giảm khả năng kiểm tra** khi lượng dữ liệu đến lớn hơn năng lực tiếp nhận, kiểm tra, lưu bằng chứng hoặc phát hành.

> **Nguyên tắc cốt lõi:** Khi quá tải, có thể **chậm hơn, giảm tốc, tạm dừng, chuyển việc sang hàng đợi bền vững hoặc công bố tạm với nhãn và quyền cho phép**. Không được biến **“chưa kiểm tra”** thành **“đã đạt”**, không mất bản ghi nguồn, không mất bằng chứng và không tự xóa cổng kiểm soát bắt buộc.

## 1. Tình huống: 10.000 sự kiện/giây đến hệ thống chỉ kiểm được 6.000

Một luồng đơn hàng từ broker đến liên tục:

```text
Incoming rate                   = 10.000 events/second
Full DQ validation throughput   =  6.000 events/second
Net backlog growth              =  4.000 events/second
Configured in-memory queue     = 60.000 events
```

Nếu các tốc độ được xem là **ổn định** và hàng đợi **ban đầu rỗng**, thời gian lấp đầy về mặt lý thuyết là:

\[
t_{\mathrm{fill}}
=\frac{60\,000}{10\,000-6\,000}
=15\ \text{giây}.
\]

Đây là **xấp xỉ minh họa**, chưa kể biến động burst, message size, partition skew, GC, chi phí retry và producer throttling. Một hàng đợi 60.000 records không có nghĩa được bảo vệ 15 giây trong mọi điều kiện.

Nếu hệ thống cố tiếp tục nhận vô hạn:

- Bộ nhớ tăng, GC chậm, thậm chí out-of-memory.
- Phép kiểm chậm, reference lookup timeout làm tăng các lần thử lại.
- Consumer lag tăng; dữ liệu đến quá thời hạn sử dụng hoặc quá retention của broker.
- Worker có thể commit offset trước khi lưu DQ evidence, gây **mất khả năng kiểm tra lại**.
- Một số nhóm/partition nhiều dữ liệu chiếm hết tài nguyên và khiến nhóm quan trọng bị đói xử lý.

Hai “cách chữa” sai:

```text
if overloaded:
    skip_all_quality_rules()
    label_output("PASS")  # SAI: biến chưa kiểm thành PASS

if overloaded:
    commit_source_offset()
    drop_message()       # SAI: mất dữ liệu và lineage
```

Giải pháp đúng phụ thuộc hợp đồng hệ thống: **áp backpressure lên upstream khi có thể, giới hạn inflight, bảo đảm lưu bền vững, theo dõi số record chưa kiểm và dùng trạng thái chất lượng chưa đủ căn cứ**. Nếu một data product cho phép dữ liệu tạm thời, phải ghi rõ `PROVISIONAL`, mức độ bao phủ, kiểm tra còn thiếu và policy/owner đã phê duyệt.

### 1.1. Khi hạ tầng xử lý xong nhưng kiểm tra chưa xong

Giả sử có 10.000 messages:

| Loại xử lý | Số messages | Ý nghĩa |
| --- | ---: | --- |
| Đã kiểm hết rule và đạt | 5.800 | `PASS` theo snapshot và policy |
| Đã kiểm hết rule và vi phạm | 200 | `FAIL/QUARANTINED` |
| Đã lưu durable để kiểm sau | 3.500 | `PENDING_VALIDATION` |
| Đang retry vì reference timeout | 500 | `EVALUATION_ERROR/REFERENCE_NOT_READY` theo bằng chứng |
| **Tổng** | **10.000** | Cần đồng nhất grain/identity của các nhóm |

Hệ thống **chưa được** báo tỷ lệ dữ liệu đạt bằng `5800/6000=96,67%` như thể đã kiểm tất cả 10.000. Có thể báo **tỷ lệ PASS trong 6.000 records đã đánh giá conclusive**, nhưng phải hiển thị **coverage 6.000/10.000=60%** và **4.000 records chưa có kết luận**. Nếu nhóm record chưa kiểm chứa nhiều lỗi, tỷ lệ thật của toàn tập có thể khác lớn.

Trên cùng record, một số rule có thể đã hoàn thành, một số chưa. Khi ấy tổng `evaluated_record_n` phải được định nghĩa theo **bộ rule bắt buộc áp dụng**; không lấy “đã chạy một rule” làm “record fully validated”.

## 2. Áp lực ngược là gì và đi theo hướng nào?

**Backpressure** là cơ chế tầng xử lý **hạ nguồn** báo hoặc thực thi giới hạn đối với tầng **thượng nguồn**, để tốc độ đưa công việc mới vào hệ thống không vượt khả năng xử lý/lưu trữ an toàn. Nó có thể là:

- Consumer tự **giảm số message lấy thêm** hoặc tạm dừng một số partitions.
- Request/response server trả `429/503` với retry policy rõ thay vì giữ vô hạn request.
- Reactive Streams cho subscriber **chỉ request N items** và không request thêm trước khi xử lý xong.
- Producer nhận tín hiệu giảm tốc qua queue fullness, credits hoặc rate limit.
- Hệ thống dừng checkpoint/publish khi evidence store không xác nhận ghi bền vững.

**Backpressure không có nghĩa đơn giản là “tăng queue size”.** Queue lớn hơn chỉ **đổi chỗ và thời điểm xảy ra quá tải**. Nó có thể giúp hấp thụ burst ngắn, nhưng không giải quyết chênh lệch lâu dài giữa arrival rate và service rate.

### 2.1. Sơ đồ điểm nghẽn

```mermaid
flowchart LR
    P["Producers"] --> B["Broker / durable log"]
    B --> C["Consumer poll / in-flight credits"]
    C --> Q["Bounded validation queue"]
    Q --> V["DQ validators"]
    V --> R["Reference lookups"]
    V --> E["Evidence + result store"]
    E --> O["Release gate / output"]
    R -. "reference latency" .-> V
    E -. "write latency / errors" .-> V
    Q -. "queue full" .-> C
    C -. "pause or limit intake" .-> B
```

Áp lực có thể khởi phát ở nhiều nơi: quy tắc kiểm tra chậm, reference store quá tải, sink ghi findings nghẽn, broker mất partition, CPU/GC hoặc downstream publication bị chặn. Cần **đo từng tầng** trước khi tăng concurrency; tăng số validation workers có thể làm **reference DB càng chậm**.

### 2.2. Các số đo phải phân biệt

| Metric | Đơn vị | Đo điều gì? | Không tự nói lên |
| --- | --- | --- | --- |
| `arrival_rate` | msg/s | Tốc độ nguồn đến | Chất lượng dữ liệu |
| `ingest_rate` | msg/s | Tốc độ consumer poll/nhận | Đã kiểm đủ rule chưa |
| `validation_completion_rate` | records/s | Số record đã hoàn tất bộ rule áp dụng | Đã lưu evidence durable chưa |
| `durable_commit_rate` | records/s | Tốc độ kết quả/evidence đã xác nhận | Bản ghi có PASS không |
| `queue_depth` | records/bytes | Công việc đợi trong queue nội bộ | Broker còn bao nhiêu |
| `inflight_count` | records | Công việc đã nhận chưa ack/checkpoint | Số record nguồn khác nhau nếu retry |
| `consumer_lag` | offsets / messages | Chênh lệch offset theo broker và consumer | Thời gian trễ chính xác nếu message không đều |
| `lag_time` | seconds | Ước tính thời gian chậm nhận/xử lý | Không tự chứng minh event-time coverage |
| `watermark_lag` | seconds | Trễ tiến độ event-time watermark | Không tự chứng minh completeness nếu watermark yếu |
| `validation_p95_latency` | ms | Trễ hoàn thành kiểm tra | Độ đúng của rule |
| `reference_timeout_rate` | % | Phần kiểm bị dependency lỗi | Source invalid rate |
| `evidence_write_failure_rate` | % | Lỗi lưu bằng chứng | Lỗi dữ liệu nguồn |
| `pending_validation_records` | distinct records | Chưa có full conclusive checks | “Sạch” hay “bẩn” |
| `quarantined_records` | distinct records | Đã xác minh vi phạm policy và cách ly | Mọi record có lỗi (còn pending) |
| `retry_attempts` | attempts | Số lần retry | Distinct records |

**Consumer lag đo ở broker khác lag của quality evaluation.** Một hệ có thể poll rất nhanh làm broker lag gần 0, nhưng đẩy 1 triệu messages vào queue memory và DQ chưa kiểm. Do đó cần đo **validation lag**, queue/inflight và vị trí **durable checkpoint** riêng.

## 3. Các mô hình năng lực và thời hạn

### 3.1. Luật bảo toàn backlog

Giả sử trong một khoảng thời gian, arrival và completion tính trên **cùng grain distinct records**:

\[
B(t+\Delta t)
\approx \max(0,\ B(t)+\lambda\Delta t-\mu\Delta t),
\]

trong đó:

- `B`: backlog chưa hoàn tất validation.
- `λ`: arrival rate, records/s.
- `μ`: completed-and-durable-validation rate, records/s.

Trong trường hợp `λ=10.000` và `μ=6.000`, backlog tăng **4.000/s**. Chỉ khi có backpressure/throttle hoặc năng lực xử lý tăng đến `μ≥λ` theo trung bình dài hạn mới tránh backlog tăng mãi.

**Giới hạn:** Công thức bỏ qua variance, retries, sampling, source correction, duplicate messages, partition skew và storage degradation. Dùng nó làm **ước lượng năng lực**, không làm phép chứng minh rằng records đã được kiểm đúng.

### 3.2. Little's Law và cách sử dụng đúng

Trong hệ **ổn định**, với arrival throughput `λ` và thời gian ở hệ thống `W`:

\[
L=\lambda W.
\]

Nếu hoàn thành 5.000 distinct records/s và mean time trong hệ là 2 giây, số công việc trung bình trong hệ xấp xỉ `L=10.000` (tùy phạm vi đo). **Không áp luật như một dự báo chính xác khi backlog đang tăng không ổn định**. Khi có retry, phải thống nhất đang đếm **attempts** hay **logical records**.

### 3.3. Ngân sách retention và thời gian bắt kịp

Với backlog `B=2.000.000` records, khi arrival giảm còn `λ=3.000/s` và service capacity `μ=5.000/s`:

\[
t_{\mathrm{drain}}
\approx \frac{2\,000\,000}{5\,000-3\,000}
=1\,000\,s
\approx 16{,}67\ \text{phút}.
\]

Nếu `μ≤λ`, **không có thời gian drain hữu hạn** trong mô hình ổn định; tăng queue không giải quyết.

Hệ phải so ước lượng `t_drain` với **broker retention còn lại**, deadline dữ liệu, SLO và thời gian lưu raw/evidence. Nếu dữ liệu cũ sắp bị broker xóa trước khi consumer đọc, cần kế hoạch **capture durable, tăng capacity hoặc phục hồi từ nguồn có quyền**. Không cam kết replay một message khi nó đã rời retention và không còn bản nguồn hợp lệ.

### 3.4. Bộ nhớ phải được tính theo bytes, không chỉ records

Một queue 50.000 records có thể chứa:

```text
50.000 × 1 KiB  ≈  48,8 MiB raw payload
50.000 × 40 KiB ≈ 1.907 MiB raw payload
```

Đây mới là **payload bytes**; object headers, Java references, decoded strings, field maps và state của parser có thể dùng nhiều bộ nhớ hơn. Đặt cả **message-count cap**, **byte budget**, **max record size**, thời gian xử lý tối đa và giới hạn fan-out vào rule findings. Không dùng một `BlockingQueue` không giới hạn cho đầu vào không tin cậy.

## 4. Phân biệt các loại suy giảm khả năng kiểm tra

Một pipeline có thể **vẫn xử lý messages** nhưng khả năng kết luận chất lượng giảm:

| Trạng thái thực tế | Bằng chứng | Outcome đúng | Tránh |
| --- | --- | --- | --- |
| Một rule chậm nhưng đang chạy | Inflight và deadline rõ | `PENDING_VALIDATION` | Tự PASS sớm |
| Hàng đợi đầy, chưa thể nhận thêm | Queue high watermark, pause reason | `BACKPRESSURED`/đang chờ | Drop rồi ack |
| Reference store timeout | Attempt timeout, reference version chưa xác thực | `EVALUATION_ERROR` | Gắn source invalid |
| Nguồn chuẩn chưa finalized | Reference manifest state | `REFERENCE_NOT_READY` | So với table rỗng rồi báo 0 sai lệch |
| Chỉ kiểm một tập rule nền tảng | Expected required checks manifest đầy đủ | `PARTIALLY_VALIDATED` | Gọi “fully clean” |
| Một rule bắt buộc có FAIL | Evidence + threshold | `FAIL/BLOCKED` | Dùng quality score bù |
| Sampling fallback có duyệt | Sampling frame, seed, N, n, uncertainty | `SAMPLED_ESTIMATE`/provisional | Coi 0/100 lỗi là 0 lỗi toàn tập |
| Khó lưu bằng chứng | Sink errors, failed artifact pointer | `INCOMPLETE_EVIDENCE` | Mark PASS chỉ vì validator chạy |
| Message đã được durable nhưng đang chờ replay | Raw ref, queue offset, retry schedule | `DEFERRED_VALIDATION` | Xóa raw sớm |
| Hết broker retention mà chưa capture | Missing source/offset evidence | `SOURCE_GAP/INCIDENT` | Bịa record và PASS |

### 4.1. “Suy giảm” không là một nhãn duy nhất

Tách tối thiểu:

```text
execution_health = NORMAL | PRESSURED | DEGRADED | FAILED
validation_coverage = COMPLETE | PARTIAL | NONE | UNKNOWN
rule_outcome = PASS | FAIL | NOT_EVALUATED |
               EVALUATION_ERROR | REFERENCE_NOT_READY |
               REVIEW_REQUIRED | NOT_APPLICABLE
release_state = BLOCKED | INDETERMINATE |
                PROVISIONAL_BY_POLICY | ELIGIBLE
```

**Execution health NORMAL** có thể đi với **rule FAIL** vì dữ liệu thật sự không hợp lệ. **Execution health DEGRADED** có thể đi với **rule PASS trên tập đã kiểm**, nhưng toàn batch chưa đủ coverage. Đừng gộp hai kiểu trạng thái rồi làm dashboard khó hiểu.

### 4.2. Một record có thể có nhiều trạng thái ở các rule khác nhau

Một order:

```text
schema_validity       = PASS
required_fields       = PASS
amount_reconciliation = PENDING_VALIDATION
customer_reference    = REFERENCE_NOT_READY
uniqueness            = PENDING_WINDOW_FINALIZATION
```

Kết luận **record fully validated = false**. Một status `record_state=PASS` được tạo từ hai rule đầu có thể gây mất kiểm soát khi amount hoặc uniqueness trở nên FAIL sau đó.

### 4.3. Độ đầy đủ theo thời gian cửa sổ

Trong luồng, một rule consistency hoặc uniqueness có thể cần **cửa sổ event-time**:

- Chưa tới watermark đóng cửa sổ: outcome `PENDING_WINDOW`.
- Watermark đã vượt end+allowed lateness theo contract: có thể finalize snapshot hiện tại.
- Late event xuất hiện sau finalize: xử lý theo **late data/retraction/correction policy**, không tự sửa mọi kết quả lịch sử.

**Watermark thường là giả định về tiến độ, không chứng minh tuyệt đối rằng không còn late events.** Nếu nguồn có producer completeness manifest/commitment mạnh hơn, cần ghi rõ ngữ nghĩa và version của nó. Không dùng `MAX(event_time)` thay cho watermark được thiết kế.

## 5. Các chiến lược áp backpressure và giới hạn năng lực

Không có một cơ chế “bật backpressure” dùng cho mọi kiến trúc. Phải xét **upstream có thể giảm tốc không, dữ liệu đã bền vững chưa, thứ tự theo partition có bắt buộc không và độ trễ được phép**.

| Cơ chế | Công dụng | Rủi ro/cần bổ sung |
| --- | --- | --- |
| **Bounded queue** | Giới hạn số/bytes work items nội bộ | Queue full phải có hành vi rõ; không drop và ack |
| **Consumer pause/resume** | Tạm dừng nhận thêm ở partition bị nghẽn | Không tự làm mất các messages đã trả từ `poll` |
| **Semaphore/credits** | Chỉ cho N validation tasks đang chạy | Quên release permit dễ deadlock |
| **Rate limiting** | Giữ lookup/validation QPS trong ngân sách dependency | Có thể tăng lag; phải theo dõi retention |
| **Bulkhead** | Phân lập năng lực theo source, tenant, rule tier | Cần fairness và guard chống starvation |
| **Circuit breaker** | Tránh retry dồn lên reference service đang lỗi | OPEN không có nghĩa rule PASS; ghi dependency pending |
| **Retry có backoff + jitter** | Giảm thundering herd khi lỗi tạm thời | Retry storm hoặc vượt deadline nếu không có giới hạn |
| **Batching/chunking** | Giảm overhead của remote calls và writes | Batch quá lớn gây memory spikes/head-of-line blocking |
| **Autoscaling** | Tăng workers khi CPU/sink/broker còn capacity | Không hiệu quả nếu nghẽn reference/quota/partition count |
| **Priority scheduling** | Ưu tiên mandatory gates hoặc deadlines | Rule/source ít ưu tiên có thể bị bỏ đói |
| **Durable buffer / log** | Chuyển việc chờ sang kho có retention/replay | Cần checkpoint, idempotency, chi phí và bảo mật |
| **Controlled provisional output** | Một số consumer nhận dữ liệu tạm theo policy | Không được mang nhãn FINAL/PASS hoặc qua hard gates bị cấm |

### 5.1. Thứ tự ứng phó gợi ý

1. **Quan sát** điểm nghẽn theo chiều CPU, IO, reference, evidence writes, broker partition skew và SLA.
2. **Bảo vệ ranh giới an toàn**: giới hạn inflight và queue bytes; chặn hoặc tạm dừng intake trước khi OOM.
3. **Giữ dữ liệu bền vững**: broker/raw storage và offset checkpoint phải đủ để replay nếu chưa kiểm xong.
4. **Giảm áp lực lên dependency**: circuit breaker, bounded concurrency, timeout có ngân sách, retry có backoff/jitter.
5. **Nâng năng lực nếu thật sự giúp**: scale workers, tăng batch efficiency, phân chia partitions, tối ưu rule/index.
6. **Nếu vẫn quá tải**, kích hoạt chế độ suy giảm **đã được phê duyệt**, vẫn lưu expected rule coverage và chặn publish khi bắt buộc.
7. **Khôi phục**: drain backlog, re-evaluate deferred records, đối soát source/offset/evidence, công bố bản đủ điều kiện với lineage.

Không tăng concurrency vô điều kiện. Ví dụ từ 20 lên 100 workers sẽ làm reference DB quá tải hơn nếu DB vốn chỉ chịu được 500 QPS. Khi đó throughput **giảm**, thời gian xử lý tăng do timeout/retry, một vòng lặp khuếch đại tắc nghẽn.

### 5.2. Bounded queue và admission control

Một API xử lý streaming có thể cho:

```text
AVAILABLE_CREDITS = bounded_queue_free_slots
                  ∧ downstream_validation_permits
                  ∧ evidence_sink_capacity
```

Khi không còn credit:

- **Synchronous API:** trả `429 Too Many Requests` hoặc `503 Service Unavailable` với semantics retry rõ, và **chưa ghi nhận request là accepted**.
- **Kafka consumer:** tạm dừng lấy thêm ở các partitions cần thiết; duy trì polls/heartbeats theo client contract; không commit offsets của records chưa durable.
- **Reactive streams:** không request tiếp khi demand=0; downstream hoàn thành và giải phóng credit thì request thêm.
- **Durable event queue:** nếu upstream không thể chậm lại, dùng persistent buffering có hạn mức và chính sách overflow, thay vì queue vô hạn trong RAM.

Một source adapter **đã trả batch từ `poll`** thì `pause` **không đẩy các messages đã trả ngược vào broker**. Adapter phải giữ chúng trong buffer có giới hạn hoặc `seek`/redeliver đúng offset theo contract; tuyệt đối không bỏ tham chiếu rồi commit offset đã nhảy qua.

### 5.3. High/low watermark có hysteresis

Ví dụ một queue có capacity 10.000:

```text
queue >= 8.000 -> pause fetching new work
queue <= 3.000 -> resume fetching
```

Dùng hai ngưỡng khác nhau để tránh **pause/resume liên tục** quanh cùng một giá trị. Ngưỡng nên xét **bytes**, task latency, available broker retention và inflight; không coi 8.000/3.000 là giá trị tối ưu cho mọi hệ.

**Cẩn trọng:** Queue depth về 3.000 nhưng reference service vẫn lỗi thì chưa nên resume mọi partition. Admission decision cần xét **điểm nghẽn thực** và thời gian drain của pending work.

### 5.4. Fairness giữa tenants, partitions và rule tiers

Nếu tenant A gửi 90% traffic, một global FIFO queue có thể đẩy tenant B ra khỏi SLA. Có thể chọn:

- Queue hoặc credit budget theo tenant/source; **không cho một nguồn dùng hết** memory và workers.
- Weighted fair scheduling hoặc round-robin theo partitions.
- Resource pools riêng cho **mandatory checks** và các analytic checks tùy chọn.
- Cơ chế aging để nhóm ít ưu tiên không bị **starvation vô hạn**.
- Rate limits per dependency (reference service) độc lập với CPU workers.

Tuy nhiên fairness không cho phép **bỏ hard gates của tenant bị chậm**. Nó quyết định **thứ tự xử lý**, còn quyền công bố phải dựa trên đúng expected checks và policy của từng data product.

### 5.5. Tác động của retry storm

Một request reference lookup timeout sau 2 giây rồi retry ngay 5 lần có thể làm tăng QPS ở dependency mà không tạo thêm kết quả. Nên thiết kế:

```text
max_attempts / total_retry_budget
per-attempt timeout
exponential backoff with jitter
retryable vs permanent error classification
circuit-breaker OPEN state
dead-letter or deferred validation record when exhausted
idempotent result write keys
```

Hết retry budget **không** đồng nghĩa dữ liệu invalid. Nếu không có kết quả tin cậy, ghi `EVALUATION_ERROR/DEFERRED_VALIDATION`, owner và deadline, bảo toàn source locator để xử lý lại.

## 6. Chính sách suy giảm kiểm tra theo mức độ rủi ro

### 6.1. Phân loại theo tính bắt buộc và khả năng trì hoãn

| Nhóm rule | Ví dụ | Khi quá tải |
| --- | --- | --- |
| **Mandatory integrity** | Raw capture đúng, schema/encoding an toàn, message identity | Không bỏ; nếu chưa thực thi thì giữ PENDING/BLOCKED |
| **Mandatory business gate** | Khóa thanh toán bắt buộc, tổng debit-credit, unique active order ID | Trì hoãn và chặn phát hành; hoặc kiểm đầy đủ trước publish |
| **Mandatory reference-dependent** | Đối chiếu tài khoản đã xác thực/ledger finalized | `REFERENCE_NOT_READY`, không ngầm PASS |
| **Mandatory windowed** | Duplicate toàn cửa sổ 5 phút, kiểm điều kiện giữa events | Chờ event-time watermark và allowed lateness theo policy |
| **Review / anomaly candidate** | Distribution drift, rare pattern, outlier score | Có thể trì hoãn hoặc tính estimate với nhãn, tùy policy |
| **Optional diagnostics** | Profiling bổ sung, debug histograms, enriched context | Có thể hoãn/giảm tần suất có ghi lại |

**Suy giảm không chỉ nghĩa tắt rule.** Có thể giảm CPU bằng việc **đổi lịch chạy**: record-level basic checks ngay, expensive reference/aggregation checks sau trên durable raw; chỉ publish khi **tất cả rule bắt buộc áp dụng đã có kết quả đáng tin**.

### 6.2. Cổng quyết định khi partial validation

Giả sử một cửa sổ có 20.000 records:

```text
Expected mandatory rules: 5
Rules conclusive for full window: 3
Rules pending due to backpressure: 2
Confirmed mandatory FAIL: 0
```

`CONCLUSIVE_RULE_COVERAGE=3/5=60%`. **Không** thể quyết định `PASS` từ 3 rules đã chạy. Outcome đúng là **`INDETERMINATE`** hoặc `BLOCKED_PENDING_VALIDATION`. Nếu một trong 3 rules đã chạy FAIL, kết luận **BLOCKED_MANDATORY**, đồng thời giữ `pending=2` cho điều tra.

### 6.3. Provisional output khác final output

Một data product phục vụ **quan sát thời gian gần thực** có thể cho phép dữ liệu tạm:

```json
{
  "data_product": "live_operations_preview",
  "source_window": "2026-12-10T01:00:00Z/2026-12-10T01:01:00Z",
  "snapshot_version": "preview-v1",
  "release_class": "PROVISIONAL",
  "quality_state": "PARTIALLY_VALIDATED",
  "expected_required_rules": 5,
  "conclusive_required_rules": 3,
  "pending_required_rules": 2,
  "affected_records_pending": 4000,
  "source_coverage_state": "INDETERMINATE",
  "approved_policy_ref": "restricted:policy/live-preview-v2",
  "recheck_required": true,
  "consumer_restrictions": [
    "NOT_FOR_FINANCIAL_SETTLEMENT",
    "NOT_FOR_FINAL_REGULATORY_REPORTING"
  ]
}
```

**Không dùng provisional để lách mandatory gate của sản phẩm final.** Chính sách phải nêu **data product nào**, ai phê duyệt, trường/rule nào được trì hoãn, thời hạn re-evaluation, consumer được dùng vào mục đích gì, cách sửa/retract và thông báo khi kết quả cuối khác dự báo.

### 6.4. Sampling fallback — rất dễ tạo ngộ nhận

Giả sử một rule accuracy kiểm ngẫu nhiên 100 records từ 100.000:

```text
sample_size = 100
observed_errors = 0
sample_estimate_error_rate = 0/100
```

Điều này **không chứng minh** mọi 100.000 records không có lỗi. Nếu dùng fallback sampling:

- Lưu sampling frame, phương pháp chọn, seed/version, `N`, `n`, strata/weights và các loại record bị loại khỏi khung.
- Lưu bound/uncertainty theo mô hình thống kê và đơn vị đo.
- Không ghi sampling result là `FULL_CENSUS PASS`.
- Nếu rule bắt buộc **zero defects toàn tập**, sample không thay thế được gate trừ khi policy đã được thiết kế và duyệt riêng để chấp nhận rủi ro suy luận.

**Không chọn mẫu từ records đã qua basic validation rồi suy chất lượng toàn nguồn**, vì đó là selection bias; records khó parse hoặc đến muộn có thể tập trung phần lớn lỗi.

## 7. Kafka/stream offsets: ack sau khi nào và điều gì được bảo đảm?

### 7.1. Những offset cần phân biệt

Với Kafka, offset commit thường thể hiện **offset kế tiếp** mà consumer sẽ đọc lại khi resume. Khi có xử lý bất đồng bộ, nên theo dõi ít nhất:

```text
broker_log_end_offset       = vị trí cuối quan sát được của partition
fetched_next_offset        = offset kế tiếp đã poll/fetch
raw_durable_next_offset    = mốc liên tiếp đã capture raw bền vững
validated_next_offset      = mốc liên tiếp có quyết định DQ/hold bền vững
committed_next_offset      = checkpoint tiêu thụ an toàn đã commit
```

Các mốc này có thể **khác nhau**. Ví dụ:

```text
broker_end_next      = 1000
fetched_next         = 950
raw_durable_next     = 850
validated_next       = 700
committed_next       = 700
```

Nếu contract chỉ cho ack sau khi DQ đủ và evidence durable, `committed_next≤validated_next`. Nếu kiến trúc dùng **durable raw capture làm điểm handoff** cho một pipeline kiểm tra bất đồng bộ có sổ việc riêng, có thể commit đến `raw_durable_next` **chỉ khi** nơi kiểm downstream có replay, lineage và reconciliation chắc chắn; lúc đó cần checkpoint riêng của DQ, không được coi messages đã hoàn tất validation.

**Kafka offset thực tế có thể có gaps** theo read-committed/transactional visibility, compaction và semantics của broker. Không thiết kế một counter `n+1` giả định mọi số offset đều xuất hiện mà không xét **tập offsets đã được giao cho consumer, skip records có bằng chứng và tiến độ contiguous an toàn**.

### 7.2. Xử lý bất đồng bộ và contiguous commit

Một partition có events offset 100, 101, 102, 103. Worker hoàn tất 100, 102, 103 nhưng **101 chưa hoàn tất**. Nếu chỉ commit **104** vì “offset lớn nhất đã xử lý là 103”, khi crash có thể **mất 101**.

Sổ checkpoint phải chỉ tiến qua **một dải xử lý bền vững liên tục theo contract**, ví dụ mốc commit từ 100 lên 101, chờ 101 trước khi lên 104. Nếu có khoảng cách offset do broker semantics, phải có **evidence về positions đã được cấp và những vị trí được bỏ qua theo quy tắc**, không tự coi gap là record đã xử lý.

### 7.3. Một thứ tự ghi an toàn

```text
1. Receive message + source locator (cluster/topic/partition/offset).
2. Validate parser and rules, or capture raw durably for later validation.
3. Persist per-rule outcomes, evidence references, quarantine/hold state.
4. Persist downstream side effects or an outbox event atomically where possible.
5. Confirm durable writes, update contiguous completion ledger.
6. Commit source checkpoint according to the documented handoff contract.
```

Nếu crash ở bước 4 trước commit, consumer có thể đọc lại message: **unique source identity + idempotent result keys** giúp không nhân findings. Nếu commit trước bước 3 và crash, kết quả DQ có thể **không còn khôi phục được**; đó là sai lầm nghiêm trọng khi overload.

### 7.4. At-least-once không phải “mỗi record chỉ xử lý một lần”

Một sự kiện:

```text
topic=orders.v1
partition=2
offset=441
record_version_id=R441
```

Có thể được nhìn thấy ở **nhiều attempts**; logical source identity vẫn là một. Khóa DQ result có thể gồm:

```text
(stream_run_id, source_namespace, topic, partition, offset,
 rule_id, rule_version, scope_key)
```

Nếu cùng key nhận **cùng kết quả và cùng content fingerprint**, đó có thể là retry vô hại. Nếu cùng key có outcome/evidence khác, báo `CONFLICTING_RESULT` để điều tra, không tự `ON CONFLICT DO NOTHING` rồi bỏ qua.

### 7.5. Dead-letter không tự là bãi chứa mọi vấn đề

Phân biệt:

- **Invalid source record xác minh:** quarantine/DLQ có raw ref, rule reasons, owner và release policy.
- **Transient evaluation error:** bounded retry hoặc deferred validation, không gán producer “dữ liệu sai”.
- **Reference not ready:** hold theo dependency và cutoff, retry khi source được chốt.
- **Poison message/parsing failure:** giữ bytes trong vùng có quyền và bounded attempts, reason code có cấu trúc.
- **System overloaded:** áp backpressure và lưu trạng thái; không copy vô hạn payload vào DLQ rồi commit source.

Nếu DLQ cũng bị quá tải hoặc lỗi ghi, không được xem “đã gửi DLQ” là thành công khi chưa có **durability confirmation**. Dùng transactional outbox hoặc reconciliation giữa raw ledger, findings và queue.

## 8. Event-time windows, state store và kiểm soát suy giảm

### 8.1. Một cửa sổ có thể chưa kết luận được dù records đã vào queue

Giả sử rule:

```text
Trong 5 phút event-time, mỗi order_id active chỉ được xuất hiện
1 lần, sau khi tính correction/upsert theo version contract.
```

Không thể đánh uniqueness cuối cùng bằng cách kiểm mỗi event riêng rẽ ngay lúc nhận: một record trùng có thể đến muộn ở cùng window. Cần ghi **window ID, source partitions, event-time bounds, watermark, allowed lateness, state store snapshot và rule version**.

### 8.2. Các cửa sổ và quyết định phát hành

```mermaid
flowchart TD
    A["Record received + durable lineage"] --> B["Record-level mandatory checks"]
    B --> C{"Can validation finish within budget?"}
    C -->|"Không"| D["DEFERRED: pending evidence + pause/throttle"]
    C -->|"Có"| E["Store conclusive check outcomes"]
    D --> F["Durable retry / re-evaluation"]
    F --> E
    E --> G["Stateful event-time window checks"]
    G --> H{"Window watermark/inputs finalized?"}
    H -->|"Không"| I["PENDING_WINDOW / partial coverage"]
    H -->|"Có"| J["Reconcile expected rules + source coverage"]
    I --> J
    J --> K{"Any mandatory FAIL?"}
    K -->|"Có"| L["BLOCKED + findings"]
    K -->|"Không"| M{"Unknown/pending/evidence gaps?"}
    M -->|"Có"| N["INDETERMINATE / policy provisional"]
    M -->|"Không"| O["ELIGIBLE_TO_RELEASE_APPROVAL"]
```

### 8.3. TTL của state store và lateness policy

Một stateful rule có thể cần giữ key/window state đến khi:

```text
window_end
  + allowed_lateness
  + checkpoint/recovery safety margin
  + any approved correction/replay horizon
```

**Không lấy TTL ngắn hơn khả năng đến muộn rồi báo “không trùng” vì state đã bị dọn**. TTL quá dài làm state store phình và tăng chi phí checkpoint. Lựa chọn phải dựa trên dữ liệu profiling về lateness, hợp đồng producer, nguồn replay, memory/storage budget và rủi ro.

### 8.4. Late data và retraction/correction

Một event đến sau khi output `window-v1` đã phát hành:

- Nếu data product cho phép **updates/retractions**, ghi `window-v2`/change event và downstream phải hiểu revision.
- Nếu là kết quả sổ cái không được chỉnh trực tiếp, cần **adjustment record** hoặc quy trình correction đã phê duyệt.
- Nếu không thể replay do state/raw đã hết retention, ghi sự cố **EVIDENCE_EXPIRED/SOURCE_GAP** và giới hạn tái hiện; không tự bịa một lần đánh giá PASS.

### 8.5. Watermark chậm do backpressure khác nguồn gửi trễ

Nếu consumer nghẽn, event-time watermark có thể chậm **vì chưa xử lý được events đã tới**, không hẳn producer phát muộn. Cần tách:

```text
producer/event generation lag
broker append/arrival lag
consumer fetch lag
validation completion lag
event-time watermark lag
window finalization lag
```

Mỗi loại có owner và biện pháp khác nhau. Một pipeline đo freshness chỉ từ `NOW()-MAX(event_at in processed)` có thể nhầm **consumer backpressure** với **producer không gửi dữ liệu**.

## 9. Thiết kế bằng chứng cho một giai đoạn kiểm tra luồng

Đối với batch, ta có thể chốt một danh sách file; đối với stream không ngừng, thường cần **epoch**, **event-time window**, **checkpoint interval** hoặc một đơn vị snapshot có thể xác định. Tên `epoch` dưới đây là **giai đoạn kiểm tra do pipeline định nghĩa**, không mặc định là Kafka consumer group generation hoặc transaction epoch.

### 9.1. Các đối tượng phải lưu

| Đối tượng | Grain và khóa | Điều được chứng minh |
| --- | --- | --- |
| **Stream epoch/window** | `epoch_id + source snapshot + window` | Phạm vi dữ liệu/quy tắc/cutoff |
| **Partition progress** | `epoch_id + cluster/topic/partition` | Broker end, fetched, raw durable, validated, committed offsets |
| **Record journal** | `epoch_id + source partition + offset` | Raw ref, status kiểm tra, kết quả, bằng chứng |
| **Expected rule manifest** | `epoch_id + rule_id + rule_version` | Những rule bắt buộc phải chạy |
| **Rule result** | `epoch + record_version + rule` | PASS/FAIL/UNKNOWN, evidence và phiên bản |
| **Execution attempt** | `run/epoch + attempt ID` | Lỗi timeout, retry, worker/version |
| **Degradation event** | `epoch + sequence` | Lý do pause/throttle/defer/resume |
| **Release decision** | `epoch + policy version + decision ID` | Vì sao được hoặc bị chặn phát hành |

### 9.2. Evidence envelope khi bật chế độ suy giảm

```json
{
  "epoch_id": "stream-epoch-20261210-0100-v1",
  "stream_id": "orders-live",
  "source_snapshot_id": "broker-orders-partitions-asof-v1",
  "policy_version": "stream-dq-policy-v3",
  "expected_rule_manifest_version": "rules-v4",
  "evaluation_mode": "FULL_CENSUS_REQUIRED",
  "window_start": "2026-12-10T01:00:00Z",
  "window_end": "2026-12-10T01:01:00Z",
  "evaluation_as_of": "2026-12-10T01:01:15Z",
  "health": "DEGRADED",
  "degradation_reason": "EVIDENCE_SINK_BACKPRESSURE",
  "queue_depth": 8000,
  "queue_capacity": 10000,
  "validated_record_n": 6000,
  "pending_record_n": 4000,
  "mandatory_rule_coverage": "PARTIAL",
  "release_decision": "INDETERMINATE",
  "raw_snapshot_ref": "restricted:stream/raw-snapshot-v1",
  "remediation_action": "PAUSE_AND_REPLAY",
  "owner": "stream-data-quality"
}
```

Đây là ví dụ **giả lập**, không phải số đo thật. `validated_record_n=6000` phải đến từ **distinct source identities có đủ toàn bộ rule bắt buộc**, không tính một record đã chạy duy nhất rule schema. `queue_depth` là tín hiệu nội bộ, không thay cho consumer lag hay số bản ghi chưa được broker cung cấp.

### 9.3. Những trường quan trọng khi chuyển trạng thái

Một event `PAUSE` nên ghi:

```text
event_id, epoch_id, stream/partition scope
from_health, to_health
queue_depth, inflight_count, reference_latency
broker_end_next, raw_durable_next, validated_next, committed_next
trigger_metric + threshold/policy version
reason_code + severity
actor/process identity
occurred_at + evidence_ref
recovery_condition
```

Để tái hiện lịch sử, không chỉ lưu `stream_health='NORMAL'` sau khi khôi phục. Bằng chứng phải trả lời **đã bị pause khi nào, vì metric nào, phần backlog nào được replay, có late records/retention gaps không và ai cho phép publish**.

## 10. PostgreSQL: schema ghi trạng thái và bằng chứng của stream

Các ví dụ dưới đây dùng **PostgreSQL** và quy ước một record nguồn bằng **một message thuộc namespace/cluster/topic/partition/offset**. Hệ thống thực tế có thể một message chứa nhiều business records; khi ấy cần thêm `logical_record_ordinal` vào khóa và phải xác định grain lại. Đây là mô hình bài thực hành, không thay transaction/checkpoint/watermark của Kafka/Flink hoặc thư viện stream processing cụ thể.

### 10.1. Giai đoạn, snapshot và trạng thái

```sql
CREATE TABLE dq_stream_epochs (
    epoch_id                 TEXT PRIMARY KEY,
    stream_id                TEXT NOT NULL,
    cluster_id               TEXT NOT NULL,
    source_snapshot_ref      TEXT NOT NULL,
    policy_version           TEXT NOT NULL,
    policy_state             TEXT NOT NULL
        CHECK (policy_state IN ('APPROVED','DRAFT','REVOKED')),
    expected_rule_manifest_version TEXT NOT NULL,
    expected_rule_manifest_state TEXT NOT NULL
        CHECK (expected_rule_manifest_state IN (
            'FINALIZED','DRAFT','REVOKED'
        )),
    window_start             TIMESTAMPTZ NOT NULL,
    window_end               TIMESTAMPTZ NOT NULL,
    evaluation_as_of         TIMESTAMPTZ NOT NULL,
    watermark_at             TIMESTAMPTZ,
    processing_state         TEXT NOT NULL
        CHECK (processing_state IN (
            'COLLECTING','DEGRADED','FINALIZED',
            'FAILED','REVOKED'
        )),
    created_at               TIMESTAMPTZ NOT NULL,
    finalized_at             TIMESTAMPTZ,
    CHECK (window_end > window_start),
    CHECK (
        processing_state <> 'FINALIZED'
        OR finalized_at IS NOT NULL
    )
);
```

**Lưu ý:** `watermark_at` là tiến độ với semantics của framework/producer, không tự chứng minh đủ mọi message. `source_snapshot_ref` phải chỉ đến offset ranges/manifests có thể truy hồi và kiểm quyền; chỉ có trường TEXT không tạo snapshot bất biến.

### 10.2. Tiến độ theo từng partition

```sql
CREATE TABLE dq_stream_partition_progress (
    epoch_id                 TEXT NOT NULL
        REFERENCES dq_stream_epochs(epoch_id),
    topic                    TEXT NOT NULL,
    partition_id             INTEGER NOT NULL
        CHECK (partition_id >= 0),
    start_next_offset        BIGINT NOT NULL
        CHECK (start_next_offset >= 0),
    broker_end_next_offset   BIGINT NOT NULL,
    fetched_next_offset      BIGINT NOT NULL,
    raw_durable_next_offset  BIGINT NOT NULL,
    validated_next_offset    BIGINT NOT NULL,
    committed_next_offset    BIGINT NOT NULL,
    queue_depth              BIGINT NOT NULL
        CHECK (queue_depth >= 0),
    inflight_count           BIGINT NOT NULL
        CHECK (inflight_count >= 0),
    pause_state              TEXT NOT NULL
        CHECK (pause_state IN ('RUNNING','PAUSED','RESUMING')),
    pause_reason             TEXT,
    measured_at              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (epoch_id, topic, partition_id),
    CHECK (
        start_next_offset <= committed_next_offset
        AND committed_next_offset <= validated_next_offset
        AND validated_next_offset <= raw_durable_next_offset
        AND raw_durable_next_offset <= fetched_next_offset
        AND fetched_next_offset <= broker_end_next_offset
    )
);
```

Mô hình áp **hợp đồng commit sau full DQ validation**, nên `committed_next≤validated_next`. Nếu chọn pipeline raw-capture-first với commit trước DQ, **đừng sửa giả số** để thỏa check; cần một schema/checkpoint contract khác minh bạch hơn với checkpoint DQ độc lập. Các mốc là **next offsets trong một snapshot tiến độ**; vì broker có thể có gaps, chúng chỉ là bằng chứng **điểm tiến độ**, không phải số record distinct cho mọi trường hợp.

### 10.3. Record journal gắn source locator và trạng thái chất lượng

```sql
CREATE TABLE dq_stream_record_journal (
    epoch_id            TEXT NOT NULL,
    topic               TEXT NOT NULL,
    partition_id        INTEGER NOT NULL,
    message_offset      BIGINT NOT NULL
        CHECK (message_offset >= 0),
    record_version_id   TEXT NOT NULL,
    raw_evidence_ref    TEXT NOT NULL,
    event_at            TIMESTAMPTZ,
    received_at         TIMESTAMPTZ NOT NULL,
    validation_state    TEXT NOT NULL
        CHECK (validation_state IN (
            'COMPLETE_PASS','COMPLETE_FAIL',
            'PENDING','EVALUATION_ERROR',
            'REFERENCE_NOT_READY'
        )),
    decision_evidence_ref TEXT,
    updated_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        epoch_id, topic, partition_id, message_offset
    ),
    UNIQUE (epoch_id, record_version_id),
    FOREIGN KEY (epoch_id, topic, partition_id)
        REFERENCES dq_stream_partition_progress(
            epoch_id, topic, partition_id
        ),
    CHECK (
        validation_state NOT IN (
            'COMPLETE_PASS','COMPLETE_FAIL'
        )
        OR NULLIF(BTRIM(decision_evidence_ref),'') IS NOT NULL
    )
);
```

`COMPLETE_PASS` trong bảng là **nhận định của producer DQ**; muốn kiểm chứng phải **join từng required rule và evidence**. Không lấy status trên journal làm chân lý khi kết quả rule bị mất. Các dòng `PENDING/EVALUATION_ERROR` vẫn giữ raw ref để tái xử lý. Trong production cần append-only status events thay vì UPDATE âm thầm, tenant/source namespace và kiểm chữ ký/quyền cho raw.

### 10.4. Danh mục rules kỳ vọng, outcomes và attempts

```sql
CREATE TABLE dq_stream_expected_rules (
    epoch_id              TEXT NOT NULL
        REFERENCES dq_stream_epochs(epoch_id),
    rule_id               TEXT NOT NULL,
    rule_version          TEXT NOT NULL,
    required              BOOLEAN NOT NULL DEFAULT TRUE,
    applies_to            TEXT NOT NULL,
    evaluation_mode       TEXT NOT NULL
        CHECK (evaluation_mode IN (
            'FULL_CENSUS','SAMPLE','WINDOW'
        )),
    PRIMARY KEY (epoch_id, rule_id)
);

CREATE TABLE dq_stream_rule_results (
    epoch_id             TEXT NOT NULL,
    record_version_id    TEXT NOT NULL,
    rule_id              TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    outcome              TEXT NOT NULL
        CHECK (outcome IN (
            'PASS','FAIL','EVALUATION_ERROR',
            'REFERENCE_NOT_READY','REVIEW_REQUIRED',
            'NOT_APPLICABLE'
        )),
    reason_code          TEXT,
    evidence_ref         TEXT,
    evaluated_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (epoch_id, record_version_id, rule_id),
    FOREIGN KEY (epoch_id, record_version_id)
        REFERENCES dq_stream_record_journal(
            epoch_id, record_version_id
        ),
    FOREIGN KEY (epoch_id, rule_id)
        REFERENCES dq_stream_expected_rules(epoch_id, rule_id),
    CHECK (
        outcome <> 'FAIL'
        OR NULLIF(BTRIM(reason_code),'') IS NOT NULL
    ),
    CHECK (
        outcome NOT IN ('PASS','FAIL')
        OR NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    )
);

CREATE TABLE dq_stream_validation_attempts (
    epoch_id            TEXT NOT NULL,
    record_version_id   TEXT NOT NULL,
    attempt_id          TEXT NOT NULL,
    worker_build        TEXT NOT NULL,
    attempt_state       TEXT NOT NULL
        CHECK (attempt_state IN (
            'STARTED','SUCCEEDED','FAILED_RETRYABLE',
            'FAILED_PERMANENT','CANCELLED'
        )),
    error_code          TEXT,
    started_at          TIMESTAMPTZ NOT NULL,
    finished_at         TIMESTAMPTZ,
    diagnostic_ref      TEXT,
    PRIMARY KEY (epoch_id, record_version_id, attempt_id),
    FOREIGN KEY (epoch_id, record_version_id)
        REFERENCES dq_stream_record_journal(
            epoch_id, record_version_id
        )
);
```

**Điểm còn cần kiểm ở service/trigger:** `dq_stream_rule_results.rule_version` phải khớp expected rule version; `NOT_APPLICABLE` phải có applicability evidence theo record/scope; một record `COMPLETE_PASS` phải có đủ tất cả required applicable rules PASS và nguồn có hiệu lực. Schema còn thiếu bảng `window-level rule results` cho rules stateful nhiều records; chúng phải có key theo window/source scope, **không nhét kết quả uniqueness toàn cửa sổ vào từng record rồi coi độc lập**.

### 10.5. Lưu chuyển trạng thái suy giảm và quyết định phát hành

```sql
CREATE TABLE dq_stream_degradation_events (
    epoch_id             TEXT NOT NULL
        REFERENCES dq_stream_epochs(epoch_id),
    event_seq            INTEGER NOT NULL
        CHECK (event_seq > 0),
    event_type           TEXT NOT NULL
        CHECK (event_type IN (
            'PRESSURE_DETECTED','PAUSED','RESUMED',
            'CIRCUIT_OPEN','DEFERRED_VALIDATION',
            'RECOVERY_VERIFIED'
        )),
    reason_code          TEXT NOT NULL,
    affected_scope       TEXT NOT NULL,
    observed_queue_depth BIGINT,
    observed_lag         BIGINT,
    policy_version       TEXT NOT NULL,
    evidence_ref         TEXT NOT NULL,
    occurred_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (epoch_id, event_seq)
);

CREATE TABLE dq_stream_release_decisions (
    epoch_id              TEXT PRIMARY KEY
        REFERENCES dq_stream_epochs(epoch_id),
    decision              TEXT NOT NULL
        CHECK (decision IN (
            'BLOCKED_MANDATORY','INDETERMINATE',
            'PROVISIONAL_BY_POLICY','ELIGIBLE_TO_RELEASE'
        )),
    reason_code           TEXT NOT NULL,
    expected_record_n     BIGINT NOT NULL,
    fully_validated_n     BIGINT NOT NULL,
    confirmed_invalid_n   BIGINT NOT NULL,
    pending_record_n      BIGINT NOT NULL,
    evidence_ref          TEXT NOT NULL,
    policy_version        TEXT NOT NULL,
    decided_at            TIMESTAMPTZ NOT NULL,
    publication_allowed   BOOLEAN NOT NULL,
    CHECK (
        expected_record_n >= 0
        AND fully_validated_n >= 0
        AND confirmed_invalid_n >= 0
        AND pending_record_n >= 0
    )
);
```

**Không nên cho application tùy ý điền `publication_allowed=true`.** Decision service phải kiểm nguồn/offset/evidence/rule-coverage và approval theo policy. Với một record `COMPLETE_FAIL`, cổng mandatory có thể chặn **toàn cửa sổ** tùy use case; không tự suy mọi consumer được dùng phần còn lại.

**Lưu ý snapshot:** Những bảng progress/health có thể cập nhật để hiển thị hiện tại, nhưng **sự kiện và evaluation evidence lịch sử phải giữ**. Muốn so tình trạng ở cutoff trước, cần snapshot/version history; bảng chỉ có progress mới nhất không đủ.

## 11. PostgreSQL: fixture 10 records có backlog và kiểm tra dở

Để dễ tái lập bằng SQL, giả lập **một epoch với một Kafka partition**, messages được cấp các offsets **0 đến 9 liên tục**. Trong hệ thật, Kafka offsets có thể không liền nhau; số `10` dưới đây là **kích thước fixture**, không phải thuật toán production đếm messages bằng offset subtraction vô điều kiện.

### 11.1. Epoch và mốc tiến độ

```sql
INSERT INTO dq_stream_epochs (
    epoch_id, stream_id, cluster_id,
    source_snapshot_ref, policy_version, policy_state,
    expected_rule_manifest_version,
    expected_rule_manifest_state,
    window_start, window_end, evaluation_as_of,
    watermark_at, processing_state, created_at, finalized_at
) VALUES (
    'E1','orders-live','cluster-demo',
    'restricted:stream-snapshot-E1',
    'stream-dq-v3','APPROVED','rules-v4','FINALIZED',
    TIMESTAMPTZ '2026-12-10 01:00:00+00',
    TIMESTAMPTZ '2026-12-10 01:01:00+00',
    TIMESTAMPTZ '2026-12-10 01:01:15+00',
    TIMESTAMPTZ '2026-12-10 01:00:50+00',
    'DEGRADED',
    TIMESTAMPTZ '2026-12-10 01:00:00+00',NULL
);

INSERT INTO dq_stream_partition_progress (
    epoch_id, topic, partition_id, start_next_offset,
    broker_end_next_offset, fetched_next_offset,
    raw_durable_next_offset, validated_next_offset,
    committed_next_offset, queue_depth, inflight_count,
    pause_state, pause_reason, measured_at
) VALUES (
    'E1','orders.v1',0,0,10,10,10,6,6,
    4,2,'PAUSED','VALIDATION_CAPACITY_EXCEEDED',
    TIMESTAMPTZ '2026-12-10 01:01:15+00'
);
```

Mốc `validated_next=6` cho biết chỉ các offsets `0..5` có **kết luận DQ bền vững liên tiếp**. Offsets 6..9 đã capture raw durable nhưng chưa fully validated. `queue_depth=4` và `inflight_count=2` là **số đo minh họa độc lập**; trong thực tế inflight có thể là một phần của work queue hoặc ở bên ngoài, phải định nghĩa tránh cộng trùng.

### 11.2. Record journal: 5 PASS, 1 FAIL, 4 chưa kết luận

```sql
INSERT INTO dq_stream_record_journal (
    epoch_id, topic, partition_id, message_offset,
    record_version_id, raw_evidence_ref, event_at,
    received_at, validation_state, decision_evidence_ref,
    updated_at
)
SELECT
    'E1','orders.v1',0,n,
    'E1-R' || n::text,
    'restricted:raw/E1/offset-' || n::text,
    TIMESTAMPTZ '2026-12-10 01:00:00+00'
        + n * INTERVAL '1 second',
    TIMESTAMPTZ '2026-12-10 01:00:20+00'
        + n * INTERVAL '1 second',
    CASE
        WHEN n BETWEEN 0 AND 4 THEN 'COMPLETE_PASS'
        WHEN n = 5 THEN 'COMPLETE_FAIL'
        WHEN n IN (6,7) THEN 'PENDING'
        WHEN n = 8 THEN 'EVALUATION_ERROR'
        ELSE 'REFERENCE_NOT_READY'
    END,
    CASE WHEN n <= 5
        THEN 'restricted:dq/E1/result-' || n::text
        ELSE NULL END,
    TIMESTAMPTZ '2026-12-10 01:01:15+00'
FROM generate_series(0::bigint,9::bigint) AS g(n);
```

**Tại đây `COMPLETE_PASS/FAIL` là trạng thái dự kiến**; ở mục 12, truy vấn expected-rule audit sẽ kiểm xem nó có thực sự khớp từng kết quả rule. Không lấy journal status làm phép chứng minh độc lập.

### 11.3. Hai rule required áp dụng cho mọi message trong fixture

```sql
INSERT INTO dq_stream_expected_rules (
    epoch_id, rule_id, rule_version, required,
    applies_to, evaluation_mode
) VALUES
('E1','RAW_SCHEMA_VALID','1.0.0',TRUE,
 'ALL_MESSAGES','FULL_CENSUS'),
('E1','CUSTOMER_REFERENCE_VALID','2.0.0',TRUE,
 'ALL_MESSAGES','FULL_CENSUS');

-- Schema check hoàn tất ở offsets 0..5,8,9.
INSERT INTO dq_stream_rule_results (
    epoch_id, record_version_id, rule_id,
    rule_version, outcome, reason_code,
    evidence_ref, evaluated_at
)
SELECT
    'E1','E1-R' || n::text,'RAW_SCHEMA_VALID',
    '1.0.0','PASS',NULL,
    'restricted:dq/E1/schema-' || n::text,
    TIMESTAMPTZ '2026-12-10 01:01:00+00'
FROM generate_series(0::bigint,9::bigint) AS g(n)
WHERE n NOT IN (6,7);

-- Reference rule: 0..4 PASS, offset 5 FAIL.
INSERT INTO dq_stream_rule_results (
    epoch_id, record_version_id, rule_id,
    rule_version, outcome, reason_code,
    evidence_ref, evaluated_at
)
SELECT
    'E1','E1-R' || n::text,'CUSTOMER_REFERENCE_VALID',
    '2.0.0',
    CASE WHEN n = 5 THEN 'FAIL' ELSE 'PASS' END,
    CASE WHEN n = 5 THEN 'CUSTOMER_REF_MISMATCH'
         ELSE NULL END,
    'restricted:dq/E1/customer-' || n::text,
    TIMESTAMPTZ '2026-12-10 01:01:01+00'
FROM generate_series(0::bigint,5::bigint) AS g(n);

-- Offset 8: execution error, offset 9: reference not ready.
INSERT INTO dq_stream_rule_results (
    epoch_id, record_version_id, rule_id,
    rule_version, outcome, reason_code,
    evidence_ref, evaluated_at
) VALUES
('E1','E1-R8','CUSTOMER_REFERENCE_VALID','2.0.0',
 'EVALUATION_ERROR','REFERENCE_TIMEOUT',
 'restricted:attempts/E1-R8',
 TIMESTAMPTZ '2026-12-10 01:01:02+00'),
('E1','E1-R9','CUSTOMER_REFERENCE_VALID','2.0.0',
 'REFERENCE_NOT_READY','REFERENCE_SNAPSHOT_NOT_FINALIZED',
 'restricted:reference/E1-R9-pending',
 TIMESTAMPTZ '2026-12-10 01:01:02+00');
```

**Số rows:** 8 kết quả schema + 6 kết quả customer conclusive + 2 kết quả customer unready = **16 actual rule rows**, trong khi có **10 records × 2 required rules = 20 expected record-rule pairs**. Offsets 6,7 chưa có result ở cả hai rule. Offset 8/9 có schema PASS nhưng customer chưa kết luận. **Không** gọi hai record 8,9 là fully validated chỉ vì schema đã PASS.

### 11.4. Ghi một attempt lỗi và event backpressure

```sql
INSERT INTO dq_stream_validation_attempts (
    epoch_id, record_version_id, attempt_id,
    worker_build, attempt_state, error_code,
    started_at, finished_at, diagnostic_ref
) VALUES (
    'E1','E1-R8','A-R8-1',
    'validator-v4','FAILED_RETRYABLE','REFERENCE_TIMEOUT',
    TIMESTAMPTZ '2026-12-10 01:01:00+00',
    TIMESTAMPTZ '2026-12-10 01:01:02+00',
    'restricted:attempts/E1-R8'
);

INSERT INTO dq_stream_degradation_events (
    epoch_id, event_seq, event_type, reason_code,
    affected_scope, observed_queue_depth, observed_lag,
    policy_version, evidence_ref, occurred_at
) VALUES (
    'E1',1,'PRESSURE_DETECTED',
    'VALIDATION_CAPACITY_EXCEEDED','orders.v1/partition-0',
    4,4,'stream-dq-v3',
    'restricted:degradation/E1/event-1',
    TIMESTAMPTZ '2026-12-10 01:01:13+00'
),(
    'E1',2,'PAUSED',
    'QUEUE_HIGH_WATERMARK','orders.v1/partition-0',
    4,4,'stream-dq-v3',
    'restricted:degradation/E1/event-2',
    TIMESTAMPTZ '2026-12-10 01:01:15+00'
);
```

Trong fixture, `4` là số records chưa có kết luận đầy đủ, không phải một ngưỡng global queue capacity từ tình huống mục 1. Khi đánh giá theo thời gian, cần giữ **đúng scope và đơn vị đo** trước khi so alert thresholds.

## 12. PostgreSQL: đo rule coverage mà không giấu việc chưa kiểm

Mấu chốt là **bắt đầu từ nguồn đã capture và bộ rule kỳ vọng**, không từ bảng results. Nếu record 6/7 chưa được validator xử lý, phép `LEFT JOIN` vẫn phải tạo các dòng expected có result `NULL`.

### 12.1. View kiểm từng cặp record–rule

```sql
CREATE VIEW dq_stream_record_rule_audit AS
SELECT
    j.epoch_id,
    j.topic,
    j.partition_id,
    j.message_offset,
    j.record_version_id,
    j.validation_state AS journal_state,
    e.rule_id,
    e.rule_version AS expected_rule_version,
    e.evaluation_mode,
    r.rule_version AS actual_rule_version,
    r.outcome AS recorded_outcome,
    r.evidence_ref,
    CASE
        WHEN r.rule_id IS NULL
            THEN 'NOT_EVALUATED'
        WHEN r.rule_version IS DISTINCT FROM e.rule_version
            THEN 'INCOMPLETE_EVIDENCE'
        WHEN r.outcome IN ('PASS','FAIL')
          AND NULLIF(BTRIM(r.evidence_ref),'') IS NULL
            THEN 'INCOMPLETE_EVIDENCE'
        WHEN r.outcome IN ('PASS','FAIL')
            THEN r.outcome
        WHEN r.outcome IN (
            'EVALUATION_ERROR', 'REFERENCE_NOT_READY',
            'REVIEW_REQUIRED'
        ) THEN r.outcome
        WHEN r.outcome = 'NOT_APPLICABLE'
            THEN 'N_A_NEEDS_SCOPE_EVIDENCE'
        ELSE 'INDETERMINATE'
    END AS audited_outcome
FROM dq_stream_record_journal AS j
JOIN dq_stream_expected_rules AS e
  ON e.epoch_id = j.epoch_id
 AND e.required
 AND e.applies_to = 'ALL_MESSAGES'
 AND e.evaluation_mode = 'FULL_CENSUS'
LEFT JOIN dq_stream_rule_results AS r
  ON r.epoch_id = j.epoch_id
 AND r.record_version_id = j.record_version_id
 AND r.rule_id = e.rule_id;
```

**Giới hạn của view:** Chỉ minh họa hai rule `FULL_CENSUS` trên **mọi message**. Với `WINDOW` rules, rule chỉ áp dụng cho một số country/payment types hoặc rules có dependencies, cần **expected scope manifest/applicability evidence** riêng. Không được bỏ rule khác khỏi view rồi lấy hai rule có mặt làm bằng chứng toàn data product đã đủ. `evidence_ref` trong bảng cũng chỉ là metadata: production phải kiểm artifact thực và quyền truy cập.

### 12.2. Truy vấn kết quả từng record

```sql
WITH per_record AS (
    SELECT
        epoch_id, record_version_id,
        COUNT(*) AS expected_rule_n,
        COUNT(*) FILTER (
            WHERE audited_outcome IN ('PASS','FAIL')
        ) AS conclusive_rule_n,
        COUNT(*) FILTER (
            WHERE audited_outcome = 'FAIL'
        ) AS failed_rule_n,
        COUNT(*) FILTER (
            WHERE audited_outcome NOT IN ('PASS','FAIL')
        ) AS pending_rule_n
    FROM dq_stream_record_rule_audit
    WHERE epoch_id = 'E1'
    GROUP BY epoch_id, record_version_id
)
SELECT
    record_version_id, expected_rule_n,
    conclusive_rule_n, failed_rule_n, pending_rule_n,
    CASE
        WHEN pending_rule_n > 0 AND failed_rule_n > 0
            THEN 'BLOCKED_BUT_NOT_FULLY_VALIDATED'
        WHEN pending_rule_n > 0
            THEN 'NOT_FULLY_VALIDATED'
        WHEN failed_rule_n > 0
            THEN 'COMPLETE_FAIL'
        ELSE 'COMPLETE_PASS'
    END AS audited_record_state
FROM per_record
ORDER BY record_version_id;
```

**Kỳ vọng:**

| Record versions | Expected | Conclusive | Pending | Audited record state |
| --- | ---: | ---: | ---: | --- |
| E1-R0 đến E1-R4 | 2 | 2 | 0 | COMPLETE_PASS |
| E1-R5 | 2 | 2, trong đó 1 FAIL | 0 | COMPLETE_FAIL |
| E1-R6 và E1-R7 | 2 | 0 | 2 | NOT_FULLY_VALIDATED |
| E1-R8 và E1-R9 | 2 | 1 | 1 | NOT_FULLY_VALIDATED |

**Tổng:** 10 records, **6 fully validated**, 4 chưa hoàn tất. Khi có record vừa FAIL vừa pending, decision tổng có thể **BLOCKED** ngay nhưng **không được nói record đã kiểm đầy đủ**.

### 12.3. Tổng hợp rule-level và record-level coverage

```sql
WITH pairs AS (
    SELECT *
    FROM dq_stream_record_rule_audit
    WHERE epoch_id = 'E1'
),
record_rollup AS (
    SELECT
        record_version_id,
        BOOL_AND(audited_outcome IN ('PASS','FAIL'))
            AS fully_evaluated,
        BOOL_OR(audited_outcome = 'FAIL')
            AS has_confirmed_fail
    FROM pairs
    GROUP BY record_version_id
),
rule_rollup AS (
    SELECT
        COUNT(*) AS expected_record_rule_pairs,
        COUNT(*) FILTER (
            WHERE audited_outcome IN ('PASS','FAIL')
        ) AS conclusive_rule_pairs,
        COUNT(*) FILTER (
            WHERE audited_outcome = 'PASS'
        ) AS pass_rule_pairs,
        COUNT(*) FILTER (
            WHERE audited_outcome = 'FAIL'
        ) AS fail_rule_pairs,
        COUNT(*) FILTER (
            WHERE audited_outcome NOT IN ('PASS','FAIL')
        ) AS unknown_rule_pairs
    FROM pairs
),
record_counts AS (
    SELECT
        COUNT(*) AS total_record_n,
        COUNT(*) FILTER (
            WHERE fully_evaluated
        ) AS fully_validated_record_n,
        COUNT(*) FILTER (
            WHERE fully_evaluated AND has_confirmed_fail
        ) AS confirmed_invalid_record_n,
        COUNT(*) FILTER (
            WHERE NOT fully_evaluated
        ) AS pending_record_n
    FROM record_rollup
)
SELECT
    rc.*,
    rr.*,
    ROUND(
        100.0 * rc.fully_validated_record_n
            / NULLIF(rc.total_record_n,0),2
    ) AS fully_validated_pct,
    ROUND(
        100.0 * rr.conclusive_rule_pairs
            / NULLIF(rr.expected_record_rule_pairs,0),2
    ) AS conclusive_rule_pair_pct
FROM record_counts AS rc
CROSS JOIN rule_rollup AS rr;
```

**Kỳ vọng fixture:** 

| Metric | Giá trị |
| --- | ---: |
| `total_record_n` | 10 |
| `fully_validated_record_n` | 6 |
| `confirmed_invalid_record_n` | 1 |
| `pending_record_n` | 4 |
| `expected_record_rule_pairs` | 20 |
| `conclusive_rule_pairs` | 14 |
| `pass_rule_pairs` | 13 |
| `fail_rule_pairs` | 1 |
| `unknown_rule_pairs` | 6 |
| `fully_validated_pct` | 60,00% |
| `conclusive_rule_pair_pct` | 70,00% |

`record_state=COMPLETE_PASS` của journal và phép kiểm đủ rule **không phải hai phép đo độc lập nếu cùng engine ghi ra**, nên production nên bổ sung artifact digest, source identity reconciliations và audit writes để phát hiện lỗi logic hoặc ghi thiếu.

**Không lấy `1/6` làm tỷ lệ lỗi trên toàn 10 records mà không ghi scope.** `1/6≈16,67%` là tỷ lệ lỗi **trong 6 records đã được đánh giá đầy đủ**; mẫu có thể **biased** do các records khó kiểm bị chờ. `1/10=10%` mới là tỷ lệ **đã biết chắc có lỗi** trong 10 captured, **không phải ước lượng chính xác tỷ lệ lỗi cuối cùng** của 10 records.

### 12.4. Tìm từng cặp chưa có kết luận

```sql
SELECT
    record_version_id,
    rule_id,
    recorded_outcome,
    audited_outcome,
    expected_rule_version,
    actual_rule_version
FROM dq_stream_record_rule_audit
WHERE epoch_id = 'E1'
  AND audited_outcome NOT IN ('PASS','FAIL')
ORDER BY record_version_id, rule_id;
```

**Kỳ vọng:** 6 rows: mỗi record E1-R6, E1-R7 có hai rule `NOT_EVALUATED`; E1-R8 có `CUSTOMER_REFERENCE_VALID=EVALUATION_ERROR`; E1-R9 có `CUSTOMER_REFERENCE_VALID=REFERENCE_NOT_READY`. Đây là **danh sách công việc còn nợ**, không phải danh sách data source invalid.

### 12.5. Kiểm journal status có phù hợp các results không

```sql
WITH per_record AS (
    SELECT
        epoch_id, record_version_id,
        BOOL_AND(audited_outcome IN ('PASS','FAIL'))
            AS conclusive_all_rules,
        BOOL_OR(audited_outcome = 'FAIL')
            AS any_rule_failed
    FROM dq_stream_record_rule_audit
    WHERE epoch_id = 'E1'
    GROUP BY epoch_id, record_version_id
)
SELECT
    j.record_version_id,
    j.validation_state,
    p.conclusive_all_rules,
    p.any_rule_failed
FROM dq_stream_record_journal AS j
JOIN per_record AS p
  ON p.epoch_id = j.epoch_id
 AND p.record_version_id = j.record_version_id
WHERE j.epoch_id = 'E1'
  AND (
      (j.validation_state = 'COMPLETE_PASS'
       AND (NOT p.conclusive_all_rules OR p.any_rule_failed))
      OR (j.validation_state = 'COMPLETE_FAIL'
       AND (NOT p.conclusive_all_rules OR NOT p.any_rule_failed))
      OR (j.validation_state NOT IN (
           'COMPLETE_PASS','COMPLETE_FAIL'
       ) AND p.conclusive_all_rules)
  );
```

**Kỳ vọng:** 0 hàng. Nếu một message được ghi `COMPLETE_PASS` nhưng thiếu result của reference rule, query sẽ báo mismatch. **Giới hạn:** Query vẫn giả định manifest hai rule đủ và kết quả PASS/FAIL có bằng chứng thật; các cổng source, window, privacy và publication được kiểm riêng.

## 13. PostgreSQL: đo các loại lag và phát hiện checkpoint nguy hiểm

### 13.1. Broker fetch lag và DQ validation lag không giống nhau

```sql
SELECT
    epoch_id, topic, partition_id, measured_at,
    broker_end_next_offset - fetched_next_offset
        AS fetch_position_gap,
    fetched_next_offset - raw_durable_next_offset
        AS raw_capture_position_gap,
    raw_durable_next_offset - validated_next_offset
        AS dq_validation_position_gap,
    validated_next_offset - committed_next_offset
        AS validated_not_committed_gap,
    broker_end_next_offset - committed_next_offset
        AS broker_commit_position_gap,
    queue_depth, inflight_count, pause_state, pause_reason
FROM dq_stream_partition_progress
WHERE epoch_id = 'E1';
```

**Kỳ vọng fixture:** fetch position gap=0, raw capture gap=0, **DQ validation position gap=4**, validated not committed gap=0, broker commit position gap=4. **Nếu chỉ xem fetch lag=0**, người vận hành có thể tưởng mọi dữ liệu đã kiểm xong. Dù `fetched_next=10`, DQ mới hoàn tất liên tiếp đến next offset=6.

**Cảnh báo:** Những phép trừ offset là **position gaps**, không luôn bằng **đúng số logical messages**; một partition có gaps, compaction/read-committed semantics hoặc một message chứa nhiều records có thể làm chúng khác nhau. Dashboard nên nêu đơn vị và dùng journal/broker metadata để tính distinct logical work khi cần.

### 13.2. Phát hiện offset commit vượt dải đã validate

```sql
SELECT *
FROM dq_stream_partition_progress
WHERE committed_next_offset > validated_next_offset
   OR validated_next_offset > raw_durable_next_offset
   OR raw_durable_next_offset > fetched_next_offset
   OR fetched_next_offset > broker_end_next_offset;
```

Trong schema mẫu có `CHECK` nên SQL bình thường không cho lưu những giá trị sai trật tự này. Truy vấn vẫn hữu ích cho **migration, ingest telemetry ngoài bảng hoặc audit snapshots không có constraints**. Hơn nữa, một offset **được báo đã validate** có thể không thực sự đủ evidence; cần kiểm dải contiguous cùng record journal/rule results trước khi tin `validated_next_offset`.

### 13.3. Dải offset đã báo hoàn tất nhưng thiếu evidence

Ví dụ fixture offsets 0..5 liên tục, có thể kiểm trực tiếp:

```sql
SELECT
    j.topic, j.partition_id, j.message_offset,
    j.record_version_id, j.validation_state
FROM dq_stream_record_journal AS j
JOIN dq_stream_partition_progress AS p
  ON p.epoch_id = j.epoch_id
 AND p.topic = j.topic
 AND p.partition_id = j.partition_id
WHERE j.epoch_id = 'E1'
  AND j.message_offset < p.validated_next_offset
  AND j.validation_state NOT IN (
      'COMPLETE_PASS','COMPLETE_FAIL'
  );
```

**Kỳ vọng:** 0 hàng. Nhưng query này **chưa chứng minh mọi offset trước validated marker đều có journal row**; nếu một row bị mất hoàn toàn, nó không xuất hiện để báo lỗi. Muốn kiểm **không có vị trí thiếu** trong fixture offset liên tiếp, dùng:

```sql
WITH expected_positions AS (
    SELECT
        p.epoch_id, p.topic, p.partition_id,
        g.message_offset
    FROM dq_stream_partition_progress AS p
    CROSS JOIN LATERAL generate_series(
        p.start_next_offset,
        p.validated_next_offset - 1
    ) AS g(message_offset)
    WHERE p.epoch_id = 'E1'
)
SELECT e.*
FROM expected_positions AS e
LEFT JOIN dq_stream_record_journal AS j
  ON j.epoch_id = e.epoch_id
 AND j.topic = e.topic
 AND j.partition_id = e.partition_id
 AND j.message_offset = e.message_offset
WHERE j.record_version_id IS NULL;
```

**Giới hạn rất quan trọng:** `generate_series` chỉ hợp lý cho **fixture offset liền nhau và dải nhỏ**. Không áp cho broker production có offset gaps hoặc hàng tỷ offsets: cần **assigned/processed offset ledger**, interval/range audit và cơ chế xác nhận broker semantics; sinh tất cả offsets có thể gây tải rất lớn và báo false gaps.

### 13.4. Dấu hiệu backlog đang tăng

Giả sử metrics theo phút:

| Minute | Arrival distinct msg/s | Full DQ durable msg/s | Net delta msg/s | Hành động |
| --- | ---: | ---: | ---: | --- |
| 01:00 | 6.000 | 6.500 | -500 | Có thể drain |
| 01:01 | 9.000 | 6.000 | +3.000 | Theo dõi high watermark |
| 01:02 | 10.000 | 5.000 | +5.000 | Pause/rate limit theo policy |
| 01:03 | 10.000 | 4.000 | +6.000 | Dependency/queue critical |

**Dữ liệu này giả lập, không phải đo trực tiếp từ SQL fixture E1.** Ngưỡng alert không chỉ dựa vào `queue_depth`: khi `arrival_rate>durable_validation_rate` trong nhiều cửa sổ, cần dự báo `time_to_queue_full` và `time_to_retention_risk`. Sự cố ở reference store làm completion throughput giảm, vì vậy scale validator workers không phải lúc nào cũng giúp.

## 14. PostgreSQL: ghi quyết định khi chất lượng chưa đủ

Trong E1 có **một mandatory FAIL đã xác minh**, đồng thời bốn record chưa fully validated. Cổng phát hành final theo ví dụ phải **BLOCKED_MANDATORY**, giữ `pending_record_n=4` để không bỏ quên nghĩa vụ re-evaluate.

```sql
INSERT INTO dq_stream_release_decisions (
    epoch_id, decision, reason_code,
    expected_record_n, fully_validated_n,
    confirmed_invalid_n, pending_record_n,
    evidence_ref, policy_version, decided_at,
    publication_allowed
) VALUES (
    'E1','BLOCKED_MANDATORY','CUSTOMER_REF_MISMATCH',
    10,6,1,4,
    'restricted:decisions/E1/blocking-proof',
    'stream-dq-v3',
    TIMESTAMPTZ '2026-12-10 01:01:15+00',
    FALSE
);
```

Một bản quyết định thật cần đối chiếu **source snapshot/manifest, mọi required rule scopes, window-level gates, source completeness, evidence refs, owner/approval** trước khi kết luận. Dữ liệu fixture chưa có window-level uniqueness/reconciliation, vì vậy **không được suy từ record-level outcomes rằng toàn cửa sổ đã đạt tất cả chất lượng**.

### 14.1. Kiểm consistency trong decision row

```sql
SELECT
    epoch_id, decision, expected_record_n,
    fully_validated_n, confirmed_invalid_n,
    pending_record_n, publication_allowed
FROM dq_stream_release_decisions
WHERE epoch_id = 'E1'
  AND (
       expected_record_n
           <> fully_validated_n + pending_record_n
       OR confirmed_invalid_n > fully_validated_n
       OR (
           decision <> 'ELIGIBLE_TO_RELEASE'
           AND publication_allowed
       )
  );
```

**Kỳ vọng:** không có hàng. Đây chỉ là các ràng buộc **tự nhất quán**; một decision có thể trông hợp lệ về số học nhưng sai về nguồn, rule versions, as-of hoặc artifact. Bắt buộc đối soát **từ expected → captured → per-rule results → decision** với một snapshot đã chốt.

### 14.2. Tính lại số record từ outcomes, không tin số đã nhập tay

```sql
WITH r AS (
    SELECT
        epoch_id, record_version_id,
        BOOL_AND(audited_outcome IN ('PASS','FAIL'))
            AS complete,
        BOOL_OR(audited_outcome = 'FAIL')
            AS failed
    FROM dq_stream_record_rule_audit
    WHERE epoch_id = 'E1'
    GROUP BY epoch_id, record_version_id
),
counts AS (
    SELECT
        COUNT(*) AS expected_record_n,
        COUNT(*) FILTER (
            WHERE complete
        ) AS fully_validated_n,
        COUNT(*) FILTER (
            WHERE complete AND failed
        ) AS confirmed_invalid_n,
        COUNT(*) FILTER (
            WHERE NOT complete
        ) AS pending_record_n
    FROM r
)
SELECT
    d.epoch_id,
    d.expected_record_n AS decision_expected,
    c.expected_record_n AS audit_captured,
    d.fully_validated_n AS decision_fully_validated,
    c.fully_validated_n AS audit_fully_validated,
    d.confirmed_invalid_n AS decision_invalid,
    c.confirmed_invalid_n AS audit_invalid,
    d.pending_record_n AS decision_pending,
    c.pending_record_n AS audit_pending
FROM dq_stream_release_decisions AS d
CROSS JOIN counts AS c
WHERE d.epoch_id = 'E1';
```

**Kỳ vọng:** decision và audit cùng `10/6/1/4`. Nhưng `audit_captured=10` chỉ là số **record journal** đang có; **không** thay thế expected producer frame nếu một message **không bao giờ được capture**. Trong production, phải so với broker source manifest, offset deliveries và committed snapshot.

## 15. Java 17+: bounded worker queue, không ack công việc bị từ chối

Mô hình Java sau là một **demo độc lập chỉ dùng JDK 17**, không sử dụng Kafka client thật. Nó minh họa:

- Hàng đợi worker **có giới hạn**, `AbortPolicy` từ chối task khi hết slots.
- Cổng `trySubmit` trả `RETRY_LATER`; caller **giữ message để nộp lại**, không coi đã xử lý.
- Worker thực hiện **hai rule bắt buộc** trên một record rồi gửi kết quả tới **durable sink mô phỏng**.
- Chỉ sau khi sink **xác nhận persist** mới đánh dấu offset đã xử lý và đề xuất **contiguous next offset** để commit.
- Kết quả FAIL cũng có thể hoàn tất xử lý nếu đã **ghi được findings/quarantine disposition**; nó không tự được phép publish.
- Ghi lại cùng source key mà kết quả khác bị coi là **conflict**, không âm thầm ghi đè.

**Quan trọng:** `InMemoryJournal` trong code chỉ là mock cho bài thực hành: nó **không bền vững sau crash**, nên output `safeNextOffset` **không được thực sự dùng commit Kafka trong production**. Khi triển khai phải thay bằng transaction/outbox/offset ledger bền vững với khả năng kiểm chứng, quản lý consumer group rebalance và commit trên đúng poll thread.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedDqBackpressureDemo {
    enum Admission { ACCEPTED, RETRY_LATER }
    enum RuleOutcome { PASS, FAIL }

    record SourceKey(
        String cluster, String topic, int partition, long offset
    ) {}

    record SourceRecord(
        SourceKey key,
        String recordVersionId,
        String rawEvidenceRef,
        String customerId,
        String currencyCode
    ) {}

    record DurableDisposition(
        SourceKey source,
        String recordVersionId,
        String rawEvidenceRef,
        String ruleSetVersion,
        Map<String, RuleOutcome> ruleOutcomes,
        List<String> reasonCodes,
        String resultEvidenceRef
    ) {
        DurableDisposition {
            ruleOutcomes = Map.copyOf(ruleOutcomes);
            reasonCodes = List.copyOf(reasonCodes);
        }

        boolean hasFail() {
            return ruleOutcomes.values().stream()
                .anyMatch(o -> o == RuleOutcome.FAIL);
        }
    }

    static DurableDisposition validate(SourceRecord record) {
        Map<String, RuleOutcome> outcomes = new HashMap<>();
        List<String> reasons = new ArrayList<>();

        boolean customerPresent =
            record.customerId() != null
                && !record.customerId().isBlank();
        outcomes.put(
            "REQUIRED_CUSTOMER_ID",
            customerPresent ? RuleOutcome.PASS
                            : RuleOutcome.FAIL
        );
        if (!customerPresent) {
            reasons.add("MISSING_REQUIRED_CUSTOMER_ID");
        }

        boolean currencyValid =
            "VND".equals(record.currencyCode())
                || "USD".equals(record.currencyCode());
        outcomes.put(
            "APPROVED_CURRENCY",
            currencyValid ? RuleOutcome.PASS
                          : RuleOutcome.FAIL
        );
        if (!currencyValid) {
            reasons.add("CURRENCY_OUTSIDE_APPROVED_DOMAIN");
        }

        // Không trả payload/PII dưới dạng text trong evidence.
        return new DurableDisposition(
            record.key(),
            record.recordVersionId(),
            record.rawEvidenceRef(),
            "stream-rules-v1",
            outcomes, reasons,
            "restricted:evidence/"
                + record.recordVersionId()
        );
    }

    // MOCK ONLY: giả lập một giao dịch atomic bền vững
    // cho result, findings và quarantine/hold disposition.
    // In-memory ConcurrentHashMap KHÔNG survive crash.
    static final class InMemoryJournal {
        private final Map<SourceKey, DurableDisposition> stored =
            new ConcurrentHashMap<>();

        void persistAndConfirm(DurableDisposition next) {
            if (next.source() == null
                    || next.recordVersionId() == null
                    || next.rawEvidenceRef() == null
                    || next.resultEvidenceRef() == null
                    || next.ruleOutcomes().size() != 2) {
                throw new IllegalStateException(
                    "Incomplete mandatory evidence"
                );
            }
            DurableDisposition previous =
                stored.putIfAbsent(next.source(), next);
            if (previous != null && !previous.equals(next)) {
                throw new IllegalStateException(
                    "CONFLICTING_RESULT_FOR_SOURCE_KEY"
                );
            }
        }

        int distinctSourceRecords() {
            return stored.size();
        }

        long invalidSourceRecords() {
            return stored.values().stream()
                .filter(DurableDisposition::hasFail)
                .count();
        }
    }

    // Minh họa partition offsets LIÊN TIẾP 0..N như fixture.
    // Production phải dựa vào delivered/assigned-offset ledger,
    // xử lý broker gaps và consumer group ownership.
    static final class ContiguousCompletionTracker {
        private long nextSafeOffset;
        private final TreeSet<Long> completedOutOfOrder =
            new TreeSet<>();

        ContiguousCompletionTracker(long firstOffset) {
            nextSafeOffset = firstOffset;
        }

        synchronized void markDurablyCompleted(long offset) {
            if (offset < nextSafeOffset) return;
            completedOutOfOrder.add(offset);
            while (completedOutOfOrder.remove(nextSafeOffset)) {
                nextSafeOffset++;
            }
        }

        synchronized long nextSafeOffset() {
            return nextSafeOffset;
        }
    }

    static final class BoundedEngine {
        private final ThreadPoolExecutor workers;
        private final InMemoryJournal journal;
        private final ContiguousCompletionTracker tracker;
        private final AtomicInteger rejectedCount =
            new AtomicInteger();
        private final Set<SourceKey> processingFailures =
            ConcurrentHashMap.newKeySet();

        BoundedEngine(
            InMemoryJournal journal,
            ContiguousCompletionTracker tracker
        ) {
            this.journal = journal;
            this.tracker = tracker;
            this.workers = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(2),
                new ThreadPoolExecutor.AbortPolicy()
            );
        }

        Admission trySubmit(SourceRecord input) {
            if (input == null
                    || input.key() == null
                    || input.recordVersionId() == null
                    || input.rawEvidenceRef() == null) {
                throw new IllegalArgumentException(
                    "Missing source provenance"
                );
            }
            try {
                workers.execute(() -> {
                    try {
                        DurableDisposition candidate =
                            validate(input);
                        // Chỉ đánh dấu completed sau khi mock
                        // ghi result/findings có xác nhận.
                        journal.persistAndConfirm(candidate);
                        tracker.markDurablyCompleted(
                            input.key().offset()
                        );
                    } catch (RuntimeException error) {
                        // Không đánh dấu completed, không tự ack.
                        // Adapter production phải schedule replay
                        // và alert bằng sanitized reason code.
                        processingFailures.add(input.key());
                    }
                });
                return Admission.ACCEPTED;
            } catch (RejectedExecutionException full) {
                // Queue full: KHÔNG xóa message hoặc ack.
                rejectedCount.incrementAndGet();
                return Admission.RETRY_LATER;
            }
        }

        void closeAndDrain() throws InterruptedException {
            workers.shutdown();
            if (!workers.awaitTermination(
                    30, TimeUnit.SECONDS
                )) {
                workers.shutdownNow();
                throw new IllegalStateException(
                    "Worker drain deadline exceeded"
                );
            }
        }

        int rejectedAttempts() {
            return rejectedCount.get();
        }

        int failedProcessingSourceKeys() {
            return processingFailures.size();
        }
    }

    public static void main(String[] args)
        throws InterruptedException {
        InMemoryJournal journal = new InMemoryJournal();
        ContiguousCompletionTracker tracker =
            new ContiguousCompletionTracker(0);
        BoundedEngine engine =
            new BoundedEngine(journal, tracker);

        List<SourceRecord> messages = List.of(
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,0),
                "R0","restricted:raw/R0","C-001","VND"
            ),
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,1),
                "R1","restricted:raw/R1","C-002","USD"
            ),
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,2),
                "R2","restricted:raw/R2","","VND"
            ),
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,3),
                "R3","restricted:raw/R3","C-004","VND"
            ),
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,4),
                "R4","restricted:raw/R4","C-005","EUR"
            )
        );

        // Chỉ là DRIVER giả lập có danh sách nguồn giữ sẵn.
        // KHÔNG đặt vòng sleep/retry như vậy trực tiếp trên
        // poll thread Kafka: sẽ gây heartbeat/max.poll issues.
        for (SourceRecord message : messages) {
            boolean admitted = false;
            while (!admitted) {
                Admission state = engine.trySubmit(message);
                if (state == Admission.ACCEPTED) {
                    admitted = true;
                } else {
                    // Record vẫn do caller sở hữu.
                    Thread.sleep(5);
                }
            }
        }
        engine.closeAndDrain();

        System.out.println(
            "journaled_records=" + journal.distinctSourceRecords()
        ); // 5 nếu mock sink không lỗi.
        System.out.println(
            "invalid_records=" + journal.invalidSourceRecords()
        ); // 2 (R2 thiếu customer, R4 sai currency).
        System.out.println(
            "next_safe_offset_proposal="
                + tracker.nextSafeOffset()
        ); // 5 vì tất cả offsets 0..4 có disposition.
        System.out.println(
            "rejected_admission_attempts="
                + engine.rejectedAttempts()
        ); // Giá trị có thể khác do scheduling.
        System.out.println(
            "processing_failures="
                + engine.failedProcessingSourceKeys()
        ); // 0 trong fixture nếu không có lỗi mock.
    }
}
```

### 15.1. Những gì ví dụ chứng minh

1. **Queue bounded:** Chỉ một worker và queue hai pending tasks; khi đầy, `trySubmit` không nhận thêm. Không tạo queue vô hạn trong RAM.
2. **Có trả lời cho admission:** `RETRY_LATER` nghĩa chưa được nhận vào worker pool, caller phải giữ nguồn để thử lại; không có offset ack ở nhánh này.
3. **Mỗi record chạy hai required rules:** Currency và customer; một record có thể có nhiều findings.
4. **FAIL không bị drop:** R2 và R4 vẫn có disposition được lưu; worker không biến chúng thành PASS.
5. **Lưu kết quả trước rồi mới mark completed:** Khi sink mock ném exception, offset **không** được đánh dấu completed, tạo điều kiện replay.
6. **Contiguous completion:** Tracker chỉ nâng next safe offset qua **các offsets liên tiếp đã hoàn tất**, không lấy offset lớn nhất.
7. **Idempotent mock journal:** Cùng source key/content là replay vô hại; khác kết quả/source version là conflict.
8. **Không có Kafka commit trong worker:** Driver chỉ in một **đề xuất next offset**; consumer thật phải commit an toàn theo partition ownership và checkpoint transaction contract.

### 15.2. Những giới hạn cần hiểu trước production

| Giới hạn của demo | Hậu quả nếu bê nguyên vào hệ thật | Bổ sung cần thiết |
| --- | --- | --- |
| `ConcurrentHashMap` thay durable DB | Crash mất toàn bộ evidence | PostgreSQL transactions/outbox, immutable refs |
| Driver có `messages` in-memory | Crash có thể mất items chưa ack nếu nguồn không durable | Broker/source replay, durable buffer/seek |
| Một partition offsets 0..4 liên tục | Kafka có gaps/read-committed semantics | Assigned offset ledger/checkpoint reconciliation |
| Một queue giới hạn theo số records | Record có size rất khác nhau | Byte budget, max payload/field size |
| Retry tại caller với `Thread.sleep(5)` | Có thể block Kafka poll thread và vi phạm max.poll interval | Pause/resume, heartbeat-friendly polling, scheduled retries |
| Exception trong worker chỉ lưu key trong memory | Không khôi phục chính xác sau crash | Durable retry records, exponential backoff, failure reason |
| Không có cancellation/rebalance epoch | Worker cũ có thể ghi/commit sau khi mất partition ownership | Fencing/lease/generation check, drain/revoke handling |
| Rule demo chỉ check 2 fields | Không đánh giá Accuracy/Consistency/Uniqueness/Timeliness | Rule manifest đầy đủ và window/reference checks |
| Evidence ref demo không có bytes | Không thể audit source/validator | Immutable artifact + digest + access policy |
| `shutdownNow` có thể hủy tasks in-flight | Không bảo đảm work hoàn tất | Không commit, durable replay và controlled shutdown |

**Tính đúng đắn khi consumer rebalance:** Kafka consumer không thread-safe; worker thread **không nên gọi `commitSync` trực tiếp**. Cần chuyển **completion events** về coordinator/poll thread, kiểm partition lease/generation và chỉ commit **offset next** an toàn cho partition còn thuộc quyền. Khi partition bị revoke, phải drain/flush theo deadline; các tasks chưa durable sẽ được replay theo checkpoint phù hợp.

### 15.3. Nếu mất kết nối với evidence store

Giả sử `persistAndConfirm` thất bại, code đánh dấu `processingFailures` nhưng không mark offset. Đó là **hành vi an toàn ở mặt không ack**, nhưng chưa phải toàn bộ recovery workflow. Production cần:

```text
worker result produced
  -> evidence sink write FAIL
  -> record remains unacknowledged or durable-DEFERRED
  -> backoff + circuit breaker
  -> operator alert if SLA/retention risk
  -> retry with same source/rule/version identity
  -> compare stored evidence on duplicate key
  -> only then advance contiguous checkpoint
```

Nếu sink đã ghi thành công nhưng worker nhận timeout **trước khi thấy acknowledgment**, retry phải **idempotent và so content fingerprint**. Không xóa nguyên nhân cũ và không tạo findings mới chỉ vì attempt mới.

## 16. Giám sát áp lực ngược và chất lượng kiểm tra

Một dashboard DQ streaming nên có **ba lớp chỉ số**: tải hệ thống, tiến độ kiểm tra, và mức độ đáng tin của kết luận. Chỉ nhìn CPU hoặc consumer lag là chưa đủ.

### 16.1. Bảng giám sát tối thiểu

| Nhóm | Metric | Ý nghĩa và lưu ý |
| --- | --- | --- |
| **Tải vào** | `incoming_records_per_second` | Tính trên source identities và khoảng đo; tách duplicate attempts |
| Tải vào | `incoming_bytes_per_second` | Byte budget quan trọng khi kích thước record thay đổi |
| **Xử lý** | `validated_durable_records_per_second` | Số distinct records có kết quả/evidence bền vững |
| Xử lý | `validation_p50/p95/p99_latency` | Độ trễ kiểm hoàn tất, phân theo rule tiers/tenants |
| Xử lý | `active_worker_count`, `queue_depth_records/bytes` | Năng lực và mức căng của bộ đệm |
| Xử lý | `admission_rejected_attempts` | Số lần không tiếp nhận do queue full, **không là data failures** |
| **Broker** | `broker_end_next_offset`, `fetched_next_offset` | Fetch position, không tự là DQ completion |
| Broker | `committed_next_offset`, `consumer_lag` | Vị trí checkpoint; record counts cần semantics |
| **DQ coverage** | `fully_validated_distinct_records` | Full required-rule outcome coverage |
| DQ coverage | `pending_validation_distinct_records` | Công việc chờ hoặc thiếu rule results |
| DQ coverage | `conclusive_required_rule_pair_pct` | PASS+FAIL / expected applicable record-rule pairs |
| DQ coverage | `reference_not_ready_records` | Dependency chưa chốt, không phải source invalid |
| DQ coverage | `evaluation_error_records` | Engine/reference timeout, không phải source invalid |
| **Nguồn** | `source_manifest_expected_partitions` | Tránh coi mọi file đã tới là đủ nguồn |
| Nguồn | `raw_capture_missing_source_records` | Record thiếu trước cả bước validation |
| **Kết quả** | `confirmed_invalid_record_n` | Distinct records có FAIL đã được xác minh |
| Kết quả | `failed_rule_finding_n` | Số vi phạm rule, có thể lớn hơn số records |
| **Cửa sổ** | `event_time_watermark_lag_seconds` | Tiến độ đóng window; cần semantics watermark |
| Cửa sổ | `late_events_n`, `window_revision_n` | Rủi ro corrected/retracted outputs |
| **Lưu evidence** | `evidence_write_error_rate` | Lỗi lưu kết quả có thể buộc dừng ack |
| Lưu evidence | `orphan_artifact_n` | Results và artifacts không khớp ledger |
| **Rủi ro** | `oldest_pending_record_age` | SLO và nguy cơ mất retention |
| Rủi ro | `time_to_queue_full_estimate` | Dự báo saturation dưới assumptions |
| Rủi ro | `time_to_broker_retention_loss` | Phần thời gian còn có thể replay nguồn |
| **Chế độ** | `pause_duration_seconds` | Phạm vi và thời gian paused |
| Chế độ | `degraded_mode_seconds` | Khoảng chưa kiểm đầy đủ và tác động |
| **Công bố** | `provisional_release_n` | Bản tạm có policy và consumer restrictions |
| Công bố | `publication_without_required_gates_n` | Sự cố kiểm soát nghiêm trọng |

### 16.2. Ba mẫu số phải giữ riêng

\[
\mathrm{CapturedCoverage} =
\frac{\#\text{distinct records captured}}
{\#\text{expected source records (nếu có manifest hợp lệ)}},
\]

\[
\mathrm{FullValidationCoverage} =
\frac{\#\text{distinct captured records đủ các required checks}}
{\#\text{distinct eligible captured records}},
\]

\[
\mathrm{ConclusiveRulePairCoverage} =
\frac{\#\text{required applicable record-rule pairs PASS hoặc FAIL}}
{\#\text{required applicable record-rule pairs kỳ vọng}}.
\]

**Không ép chia cho 0 thành 100%.** Một stream với không có expected source manifest hoặc expected scope chưa chốt phải báo `INDETERMINATE/NOT_APPLICABLE` theo hợp đồng. Nếu không có events vì kỳ nghỉ được xác nhận, đó là **empty population hợp lệ có evidence**, không phải hệ thống đã tự động kiểm tất cả records.

### 16.3. Ví dụ đọc dashboard E1

```text
Stream:                  orders-live
Epoch:                   E1
Broker fetched:          10/10 message positions (fixture contiguous)
Raw durable:             10/10
Full DQ validated:        6/10
Record-level DQ pending:  4/10
Confirmed invalid:        1/10
Expected rule pairs:     20
Conclusive rule pairs:   14
Queue state:             PAUSED
Release:                 BLOCKED_MANDATORY
```

**Không nên lấy `6/10=60%` làm quality score.** Đó là **coverage**. Trong 6 đã kiểm, một record FAIL và năm PASS; còn bốn record chưa có kết luận. Khi scale, cần tách **coverage deficit** và **defect rate trên phần đã kiểm**, không cộng chúng thành một số “lỗi” duy nhất.

### 16.4. Dự báo cạn queue và không thể replay

Giả sử queue còn 20.000 slots, arrival giữ 7.000/s và full-validation durable giữ 5.000/s:

\[
t_{\mathrm{queue\ full}}
\approx\frac{20\,000}{7\,000-5\,000}=10\,s.
\]

Alert cần tính tại **nhiều cửa sổ và theo thực tế sử dụng bytes**. Nếu thời gian còn đến broker retention của oldest unprocessed record chỉ 9 giây, phải coi đó là **rủi ro mất nguồn rất cao**, ngay cả khi queue memory còn trống. Nếu tốc độ xử lý bị reference timeout làm rơi xuống 2.000/s, ước lượng 10 giây không còn đúng.

### 16.5. Alert phải có owner và next action

| Trigger | Cách giải thích | Action/owner |
| --- | --- | --- |
| Queue high watermark, completion rate thấp hơn arrival | Bắt đầu tích backlog | Pause/throttle, owner streaming |
| Broker lag thấp nhưng DQ lag cao | Hệ poll nhanh hơn validation | Giảm intake/giới hạn inflight, owner DQ |
| Evidence sink liên tục timeout | Không thể chứng minh kết quả durable | Circuit breaker, ngừng ack, owner storage |
| Reference timeout tăng | Hạ tầng/nguồn chuẩn suy giảm | Throttle lookup, pending state, owner reference |
| Watermark đứng dù broker nhận events | Consumer stalled hoặc event-time semantics | Kiểm partition/watermark implementation |
| Oldest pending sát broker retention | Nguy cơ không replay được | Ưu tiên durable capture/incident |
| Mandatory rule pending quá SLO | Chưa đủ điều kiện release | Chặn final; owner data product |
| Nhóm có cực nhiều events làm nguồn khác bị chậm | Starvation/fairness issue | Per-tenant credits và aging |
| Same result key nhưng digest khác | Replay conflict/nondeterminism | Integrity incident và freeze release |
| DQ score tăng mạnh sau khi skip checks | Metric sai mẫu số/chính sách | Audit expected rules + coverage |
| Provisional output được downstream dùng làm final | Vi phạm release contract | Chặn/quarantine product, consumer communication |

Một alert nhóm nên giữ `stream_id,epoch_id,topic/partition,rule_id,policy_version,reason_code,first_seen,last_seen,lag,queue_depth,oldest_pending_age,evidence_ref`. Không gửi raw payload hoặc PII vào kênh cảnh báo rộng.

## 17. Runbook khi backlog và chất lượng kiểm tra suy giảm

### Bước 1 — Tách nguồn lỗi từ tín hiệu

So `incoming`, `fetched`, `validated-and-durable` và `committed`:

1. `incoming_rate` tăng do producer burst?
2. `validation_latency` tăng do rule tính chậm, data skew hoặc state store?
3. `reference_timeout_rate` tăng do nguồn chuẩn?
4. `evidence_write_latency` tăng do output storage?
5. `consumer_lag` tăng do poll/commit chậm hay DQ downstream?
6. Có recent deploy/rule version mới làm nặng chi phí per record?
7. Một partition/tenant có kích thước payload rất lớn hoặc messages gây parser quadratic behavior?

**Đừng suy từ “lag tăng” rằng phải tăng consumer count** khi rule gọi một shared reference service đang nghẽn.

### Bước 2 — Bảo vệ ranh giới không mất dữ liệu

- Ghi `epoch_id/source/offset ranges`, queue depth, consumer group ownership, durable raw refs.
- Xác định **điểm commit hiện tại** và **earliest record chưa durable**.
- Bật bounded admission, pause theo partitions hoặc rate limit upstream.
- Kiểm source retention và replay availability.
- Không commit trước khi ghi/ack theo hợp đồng; không xóa queue/dead-letter khi chưa có nguồn phục hồi.
- Nếu phải restart workers, giữ nguyên **consumer ownership/checkpoint policy**; không reset offsets tùy ý.

### Bước 3 — Bảo toàn kết quả chưa đủ và phân loại quyền phát hành

Lập danh sách:

```text
source captured but validation pending
mandatory rules with no result
mandatory rules with confirmed FAIL
reference not ready
evaluation errors/retry budgets exhausted
window not finalized
evidence artifact missing/unavailable
```

Trả `INDETERMINATE` nếu thiếu evidence mà chưa có mandatory FAIL; trả `BLOCKED_MANDATORY` khi đã có FAIL xác minh, **không giấu pending rules**. Nếu business cho phép provisional, cần policy, consumer restrictions và kế hoạch recheck trước khi phát hành.

### Bước 4 — Xử lý bottleneck

- CPU-bound: profile/optimize validation rules, giảm allocation, tăng workers nếu compute còn dư.
- IO-bound: bounded async requests, connection pooling, timeouts theo ngân sách.
- Reference-bound: cache **có version/TTL đúng**, circuit breaker, bulkhead và hạn chế QPS.
- Evidence-bound: batch writes an toàn, partitioned storage, outbox, tăng sink capacity hoặc chặn admission.
- Partition skew: cân bằng nguồn/keys theo contract; cân nhắc partitioning mới nhưng giữ ordering/identity.
- State-store blowup: review window/TTL/correctness; không xóa state cần cho required checks chỉ để giảm RAM.

**Tối ưu phải giữ ngữ nghĩa rule.** Ví dụ chuyển full unique check thành Bloom filter approximate có false positives/negatives khác nhau; không ghi `PASS` tương đương khi thay đổi thuật toán mà không có policy/version và kiểm chứng.

### Bước 5 — Khôi phục, drain và kiểm chứng

```mermaid
flowchart TD
    A["Pressure mitigated"] --> B["Confirm source retention and replay plan"]
    B --> C["Resume bounded intake"]
    C --> D["Replay deferred records with same source identity"]
    D --> E["Persist required rule results and evidence"]
    E --> F["Reconcile captured/validated/pending per scope"]
    F --> G{"All mandatory gates conclusive?"}
    G -->|"Không"| H["Keep blocked/indeterminate; retry or review"]
    H --> D
    G -->|"Có"| I{"Any mandatory FAIL?"}
    I -->|"Có"| J["BLOCKED + remediation"]
    I -->|"Không"| K["Finalize window/source and release approval"]
    K --> L["Publish corrected/versioned output if permitted"]
```

Kiểm:

1. Backlog đã drain theo **distinct source identities**, không chỉ queue depth gần 0.
2. Source/captured vs validated/pending/quarantine khớp tại snapshot.
3. Expected rule manifest có đủ results, evidence refs và rule versions.
4. Tất cả window-level gates đã finalized theo watermark/allowed lateness.
5. Kết quả retry không làm nhân đôi record findings.
6. Checkpoint tiến đúng contiguous boundary, không bỏ offset chưa xử lý.
7. Những provisional outputs đã được re-evaluate và downstream nhận correction nếu cần.
8. SLA/timeliness failure lịch sử vẫn được lưu, dù hiện hệ trở lại bình thường.

### Bước 6 — Post-incident

Phân biệt:

```text
Detected symptom:    VALIDATION_LAG_INCREASED
Initial hypothesis:  TOO_FEW_WORKERS
Verified root cause: REFERENCE_DB_CONNECTION_EXHAUSTION
Impact:              4.000 records delayed / 2 required rules pending
Containment:         THROTTLE_AND_PAUSE
Recovery:            CIRCUIT_BREAKER + REPLAY
Preventive control:  PER_REFERENCE_QPS_BUDGET
Evidence:            epoch IDs, offset snapshots, rule/evidence refs
```

**Không gọi nguyên nhân gốc đã xác minh nếu chỉ thấy symptom.** Backpressure có thể do batch data mới, một rule bug, hot key, network, evidence sink hoặc chính cơ chế retry không giới hạn gây ra.

## 18. Bảo mật và retention của dữ liệu chờ kiểm tra

Dữ liệu chưa kiểm/parse thất bại thường chứa thông tin **chưa được sanitize**. Khi tăng buffer hoặc bật DLQ để xử lý quá tải, số bản sao dữ liệu có thể tăng:

| Vùng | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Bounded in-memory queue | PII có thể nằm trong heap/heap dump | Giới hạn payload, quyền dump, xử lý an toàn |
| Broker retention | Messages raw trong log dài ngày | ACL, encryption, retention theo policy |
| Durable deferred store | Bản sao dữ liệu phục vụ replay | Source versioning, RBAC/ABAC, retention/erase |
| DLQ | Payload lỗi chưa lọc bị phát rộng | Chỉ reason code + restricted raw ref nếu phù hợp |
| Validation artifact | Có bad values/record identifiers | Mask/limit, audit truy cập |
| Monitoring/tracing | Span tags dễ vô tình chứa payload | Chỉ ID đã được cho phép, không log raw secrets |
| Provisional output | Người dùng hiểu nhầm chất lượng và phạm vi | Label, access control, consumer usage policy |

### 18.1. Quá tải không cho phép giữ dữ liệu vô hạn

Một stream có broker retention 7 ngày nhưng evidence policy chỉ cho giữ raw 2 ngày **không thể tự copy sang DLQ giữ 90 ngày** để tránh backlog mà bỏ qua quyền riêng tư. Phải thiết kế **replay horizon, retention, data classification và deletion request** ngay từ đầu.

Nếu source hết retention trước khi DQ hoàn tất:

- Ghi `SOURCE_RETENTION_GAP`, offset/partition/source scope và thời điểm.
- Phân biệt **chưa kiểm** với **không còn dữ liệu để kiểm**.
- Không âm thầm xóa expected rules hoặc kết luận dữ liệu đã đạt.
- Thực hiện quy trình tìm lại nguồn có thẩm quyền nếu còn hợp lệ; nếu không, ghi **replay unavailable** và chặn/đánh dấu incomplete theo policy.

### 18.2. Không đưa raw payload vào exception/alerts

Không nên:

```java
// Anti-pattern: KHÔNG làm trong production.
// log.error("Queue full for record: " + rawMessage);
// metrics.tag("customer_email", emailFromMessage);
// dlq.publish(allSensitiveFieldsWithoutAccessControls);
```

Nên ghi **source locator + code đã sanitize**:

```json
{
  "epoch_id": "E1",
  "topic": "orders.v1",
  "partition": 0,
  "offset": 8,
  "record_version_id": "E1-R8",
  "reason_code": "REFERENCE_TIMEOUT",
  "validation_state": "EVALUATION_ERROR",
  "source_ref": "restricted:raw/E1/offset-8",
  "attempt_ref": "restricted:attempts/E1-R8"
}
```

Trong hệ thật, cả source refs và record IDs có thể nhạy cảm; dashboard cần **giới hạn quyền** theo tenant/source. Một hash của email hoặc số giấy tờ không tự làm dữ liệu hoàn toàn ẩn danh.

### 18.3. Audit của chế độ suy giảm

Một thay đổi `NORMAL→DEGRADED` cần log/ledger:

```text
who/what enabled degraded mode
approved policy version and rule categories affected
start/end time and source/partition scopes
queue/lag/throughput values at transition
durable source/checkpoint positions
which checks were deferred and why
whether provisional outputs were issued
replay completion and final quality decision
```

Nếu ai đó tắt mandatory rule bằng một toggle không có audit, dashboard có thể đẹp lên mà chất lượng thật giảm. Chính sách phải tách **quyền vận hành capacity** khỏi **quyền thay đổi nghĩa của quality gate**.

## 19. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Vì sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| Queue vô hạn để “đỡ rớt message” | OOM, GC và mất dữ liệu khi crash | Bounded count/bytes + durable replay |
| Queue càng lớn càng giải quyết overload | Chỉ trì hoãn tắc nghẽn nếu `λ>μ` dài hạn | Capacity planning, admission/rate control |
| Consumer poll nhanh ⇒ DQ đã xong | Broker lag thấp, validation lag vẫn cao | Theo dõi completion durable và pending |
| Queue full thì drop và commit | Mất record không thể kiểm lại | REJECT/PAUSE hoặc durable buffering; không ack |
| Pause Kafka là đủ để giữ messages đã poll | `pause` không requeue returned records | Bounded adapter buffer hoặc seek/replay đúng |
| Worker nào xong offset lớn nhất thì commit theo nó | Bỏ qua gaps chưa xử lý | Contiguous validated/durable checkpoint |
| Dùng offset subtraction làm đúng số messages ở mọi broker | Offset gaps/compaction/multiple logical records | Ledger về assigned positions và record grain |
| Có retry nên tự tin “exactly once” | Results/side effects có thể nhân bản | At-least-once + idempotency + outbox |
| `ON CONFLICT DO NOTHING` không so payload | Che nguồn bị overwrite/result nondeterministic | Content comparison và integrity incident |
| Tăng workers khi shared reference DB nghẽn | Khuếch đại timeout, retry storm | Bounded dependency QPS, breaker, bulkhead |
| Retry ngay không giới hạn | Thundering herd, cạn quota | Backoff+jitter, retry budget |
| Hết retry ⇒ source invalid | Hạ tầng lỗi bị gán thành lỗi dữ liệu | EVALUATION_ERROR và deferred/review |
| Reference chưa chốt ⇒ `COALESCE(result,0)` | Chưa đo bị coi là 0 lỗi | REFERENCE_NOT_READY |
| Skip mandatory rule rồi báo PASS | Vi phạm data product contract | Pending + block final |
| Đếm PASS trên tập đã kiểm làm PASS toàn nguồn | Selection bias từ records khó kiểm | Coverage riêng và expected frame |
| Có một rule PASS ⇒ record đầy đủ | Rules khác có thể pending/FAIL | Full applicable required-rule manifest |
| Sampling 0 lỗi ⇒ tất cả records đúng | Không phản ánh uncertainty | Sample design, bound và label provisional |
| Tổng DQ score cao bù hard gate | Lỗi nghiêm trọng vẫn bị publish | Independent mandatory gates |
| Watermark là `MAX(event_at)` | Max không chứng minh đủ events trước đó | Defined watermark/producer completeness |
| TTL state store ngắn hơn late/replay horizon | Mất dữ liệu đối chiếu/duplicate keys | TTL theo window/allowed lateness/recovery |
| Hết window thì luôn vĩnh viễn PASS | Late events/retractions có thể đổi kết quả | Revision và correction policy |
| Sau recovery đổi mọi status lịch sử thành NORMAL | Mất SLA/incident evidence | Append-only degradation events |
| Vùng DLQ là nơi lưu vô hạn raw | PII leak, retention violation | Restricted refs, bounded retention, access controls |
| Checkpoint được ghi nhưng evidence upload chưa durable | Không còn chứng cứ hoặc replay | Artifact-before-finalize/outbox |
| Recheck chỉ records đã PASS trước | Nhóm pending có thể nhiều lỗi hơn | Replay mọi deferred/unknown theo scope |
| Autoscale theo CPU dù partition count nhỏ | Không tăng work hữu ích | Per-stage bottleneck/partition analysis |
| Global FIFO bỏ đói tenant nhỏ | SLA không công bằng | Fair scheduling/quotas |
| Tắt logging/evidence khi quá tải | Không điều tra được quyết định | Sanitize/batch writes, tối ưu sink, không bỏ audit |
| Đánh dấu FINISHED khi queue depth=0 | Có thể còn in-flight/raw source/broker lag | End-to-end ledger reconciliation |
| Không giới hạn payload/field lengths | Record độc hại có thể chiếm memory/CPU | Resource budgets, parser timeouts |
| Thay nghĩa rule nhưng giữ rule version | Metrics giữa các runs không so được | Versioned rule/policy and shadow run |
| Phát dữ liệu tạm nhưng gắn nhãn FINAL | Downstream dùng sai mức tin cậy | PROVISIONAL + restrictions + correction |
| Không theo dõi retention của oldest pending | Broker xóa trước replay | Retention risk monitor/incident |
| Tự tạo result PASS cho event chưa đến | Che source completeness gap | Expected source manifest/partition incident |
| Một source missing được coi là “0 lỗi” | Không có dữ liệu để đánh giá | MISSING_SOURCE/INDETERMINATE |

## 20. Bộ kiểm thử chức năng và khả năng phục hồi

Các trường hợp sau áp dụng cho kiến trúc có broker bền vững và pipeline kiểm tra có source identity. Mục tiêu là chứng minh **không âm thầm bỏ mất dữ liệu hoặc kết luận sai khi suy giảm**, chứ không chỉ chứng minh code worker chạy nhanh.

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Arrival 10.000/s, completion 6.000/s trong thời gian dài | Backlog +4.000/s; alert và backpressure |
| T02 | Queue capacity 60.000, backlog growth 4.000/s | Time-to-full xấp xỉ 15s nếu đầu rỗng và rates ổn định |
| T03 | Queue full khi submit record R | Không accepted, không ack R; caller retain/retry |
| T04 | Producer/API nhận 429 | Retry policy đúng, không coi accepted |
| T05 | Kafka consumer pause sau poll batch | Các messages đã poll vẫn được giữ hoặc redelivered |
| T06 | Queue depth giảm dưới low watermark | Resume nếu dependency khỏe và credits đủ |
| T07 | Queue depth high nhưng sink khỏe | Diagnose CPU/rule cost trước khi scale |
| T08 | Queue low nhưng reference circuit breaker OPEN | Chưa resume vô điều kiện |
| T09 | Input payload 50 MB trong queue cap 10.000 items | Byte/max-message budget chặn memory blowup |
| T10 | Tenant A có 90% traffic | Tenant B không starve theo fairness policy |
| T11 | Reference DB timeout tăng sau scale validators | Giảm QPS/bulkhead; không tự tăng retries vô hạn |
| T12 | Retry budget hết | EVALUATION_ERROR/DEFERRED, không source-invalid |
| T13 | Reference chưa finalized | REFERENCE_NOT_READY, không PASS |
| T14 | Schema validator PASS, uniqueness pending | Record không được FULLY_VALIDATED |
| T15 | Mandatory FAIL cộng 2 required rules pending | BLOCKED, vẫn giữ pending count/reasons |
| T16 | Không FAIL nhưng một mandatory result mất | INDETERMINATE, không publish FINAL |
| T17 | Rule sampling 100/100 PASS | Không coi full census |
| T18 | Optional profiling chậm | Có thể hoãn có policy; không thay hard gates |
| T19 | Provisional release có nhãn, consumer restrictions | Chỉ cho permitted use cases; cần recheck |
| T20 | Provisional output bị gửi sang settlement | Policy/security gate chặn |
| T21 | Message offset 100,102,103 xong; 101 chưa | Không commit next=104 trước khi 101 durable |
| T22 | Offset gaps do broker visibility | Checkpoint logic hiểu assigned positions/gaps |
| T23 | Raw sink xác nhận, DQ chưa xong | Raw handoff có DQ checkpoint riêng hoặc tiếp tục giữ source uncommitted |
| T24 | DQ result persist fail sau khi validate thành công | Không mark durable/ack; retry |
| T25 | Sink commit thành công nhưng ack response timeout | Replay idempotent, so evidence |
| T26 | Same logical key replay cùng content | Không nhân duplicate findings |
| T27 | Same key replay nhưng rule output khác | Conflict/incident, không `DO NOTHING` |
| T28 | Consumer rebalance giữa chừng | Không commit từ worker mất partition ownership |
| T29 | Worker shutdown khi còn queue/inflight | Drain hoặc để source replay; không ack chưa durable |
| T30 | Broker fetch lag=0, DQ lag>0 | Dashboard báo pending validation |
| T31 | Window watermark chưa đóng | Window-level gate PENDING, không FINAL |
| T32 | Late event tới sau finalized window | Re-evaluate/retract/version theo policy |
| T33 | State TTL ngắn hơn allowed lateness | Test bắt nguy cơ false uniqueness PASS |
| T34 | Source producer gửi trễ nhưng consumer nhanh | Timeliness source trễ; không đổ cho DQ |
| T35 | Producer gửi đúng hạn nhưng DQ nghẽn | Validation processing lag, không quy trách nhiệm producer |
| T36 | Broker retention sắp hết và backlog dài | Alert critical, durable capture/recovery plan |
| T37 | Raw source đã hết retention | SOURCE_GAP/REPLAY_UNAVAILABLE, không bịa PASS |
| T38 | E1 có 10 records, 2 required rules, 16 result rows | Audit view tạo 20 expected pairs và 6 unknown |
| T39 | E1 journal ghi 6 COMPLETE, 4 unready | Rule-level audit xác nhận 6/10 |
| T40 | Một COMPLETE_PASS bị xóa customer rule result | Journal/evidence audit mismatch |
| T41 | Source manifest thiếu partition hoàn toàn | Source-level incident, không tự PASS vì không có record |
| T42 | Rule version không khớp expected | INCOMPLETE_EVIDENCE; không dùng result cũ |
| T43 | Source count bằng expected nhưng duplicate bù missing | Identity reconciliation phát hiện |
| T44 | Một record có ba findings từ một rule | 1 affected record, 3 findings |
| T45 | Tiếp tục nhận bằng bounded credits nhưng worker queue burst | Không OOM, admission decisions có evidence |
| T46 | Một nguồn chiếm hết reference permits | Resource isolation/fairness hoạt động |
| T47 | Evidence artifact có raw PII | Truy đúng quyền/audit, không log plaintext |
| T48 | DLQ sink lỗi khi producer đã ack | Test phát hiện lost-message risk; outbox/transaction |
| T49 | Recovery sau 10 phút, backlog drain về 0 | Reconcile mọi distinct source records và mandatory results |
| T50 | Run mới đầy đủ sau backfill | Giữ lịch sử degraded/late của run cũ |
| T51 | Score tăng sau khi bypass expensive checks | Coverage audit phát hiện thay đổi rule set |
| T52 | Timeout liên tục gây retry storm | Circuit breaker và backoff chặn hiệu ứng khuếch đại |
| T53 | Event bị trễ do out-of-order partition | Watermark theo semantics, window không đóng quá sớm |
| T54 | Zero messages trong giờ không có traffic hợp lệ | Có expected source/calendar evidence, không tự 100% |
| T55 | Kafka message chứa nhiều business items | Count/identity grain gồm item ordinal khi cần |
| T56 | Final release khi có pending required gate | Fail-closed/block final và alert |

### 20.1. Các invariant nên kiểm liên tục

```text
For each source record version in an approved epoch:
    raw_durable + full_validation + release accounting
    must be traceable by source identity.

For each required applicable rule:
    missing result != PASS
    evaluation error != source data FAIL
    reference not ready != value zero

For each partition:
    committed checkpoint must not skip non-durable work
    under the declared handoff contract.

For each finalized quality decision:
    all required source/rule/window/score gates
    must have evidence or explicit BLOCK/UNKNOWN reasons.

For each retry:
    same logical result key + different content
    is a conflict, never silent dedup.

For each provisional release:
    purpose, scope, restrictions, expiry/recheck and
    downstream correction policy must be recorded.
```

**Lưu ý mô hình:** `raw_durable + full_validation + release accounting` ở đây là một chuỗi trạng thái, **không phải phép cộng ba số**. Một record có thể đồng thời đã durable raw và đã validated, nên không dùng cách diễn đạt đó làm đẳng thức thống kê. Phải định nghĩa các bucket rời nhau tại cùng cutoff nếu muốn lập phương trình conservation.

### 20.2. Kiểm thử khả năng đo lường, không chỉ kết quả

Cho một record bị chậm vì queue full, kiểm tra:

1. Có `source locator` và raw ref tại đúng epoch/source version không?
2. Có **admission/rejection/pause event** giải thích nguyên nhân chưa kiểm?
3. Có lưu **kết quả của những rule đã chạy**, mà không tự gán rule chưa chạy PASS?
4. Có phân biệt **attempt retry** và **logical result**?
5. Có thể tìm được earliest unfinished offset/record mà không nhầm fetch position?
6. Có đủ bằng chứng để biết việc dừng do **CPU, reference, sink hay source**?
7. Sau hồi phục, có thể đối soát số records conclusive theo cùng grain?
8. Nếu raw hết retention, hệ thống có nói rõ không thể replay thay vì tạo kết quả mới không?

## 21. Bài tập thực hành

### 21.1. Tình huống A — tính tốc độ, backlog và capacity

Một pipeline kiểm tra nguồn sự kiện:

```text
Input rate  = 12.000 distinct events/second
DQ completion + durable evidence rate = 8.000/second
In-memory bounded queue capacity = 100.000 events
Queue currently contains 20.000 events
```

Giả định hai tốc độ không đổi trong khoảng ngắn và queue depth ở cùng grain.

1. Backlog tăng bao nhiêu events mỗi giây?
2. Từ mức queue 20.000, mất bao nhiêu giây để đạt 100.000 nếu không throttle?
3. Nếu producer giảm còn 5.000/s, DQ giữ 8.000/s, mất khoảng bao lâu để drain 60.000 events?
4. Nếu completion rate tụt xuống 3.000/s do reference timeout, việc tăng queue lên 200.000 có giải quyết được overload dài hạn không?
5. Với payload trung bình 20 KiB/record, queue 100.000 records có payload bytes khoảng bao nhiêu GiB, chưa kể object overhead?
6. Vì sao `Little's Law L=λW` phải được dùng thận trọng khi backlog đang tăng không ổn định?
7. Đề xuất high/low watermark cho queue 100.000 và giải thích vì sao phải có hysteresis.
8. Nếu broker retention của record cũ nhất chỉ còn 15 giây nhưng dự báo queue đầy trong 20 giây, cảnh báo nào phải ưu tiên?

### 21.2. Tình huống B — kiểm tra tập dữ liệu E1

Dữ liệu SQL `E1` có:

```text
Captured source messages:   10 (offsets 0..9, contiguous in fixture)
Expected mandatory rules:    2 for every message
Logical rule results:       16
Conclusive rule pairs:      14
Fully validated records:     6
Confirmed-invalid records:   1
Pending records:             4
```

9. Có bao nhiêu **expected record-rule pairs**?
10. Có bao nhiêu rule pairs chưa có kết luận? Phân loại những records nào là `NOT_EVALUATED` và `REFERENCE_NOT_READY/EVALUATION_ERROR`.
11. Tính full validation coverage của record và conclusive rule-pair coverage.
12. `1/6≈16,67%` là tỷ lệ gì? Có được gọi là tỷ lệ lỗi toàn nguồn E1 không?
13. `1/10=10%` cho phép kết luận gì? Điều gì còn chưa biết?
14. Nếu rule `CUSTOMER_REFERENCE_VALID` của E1-R2 bị xóa result nhưng journal vẫn ghi COMPLETE_PASS, truy vấn nào phải phát hiện?
15. Nếu `RAW_SCHEMA_VALID` của E1-R9 PASS nhưng customer reference vẫn NOT_READY, record đó có fully validated không?
16. Viết SQL liệt kê các cặp expected record–rule chưa có kết luận mà không bỏ qua records chưa có result row.
17. Viết SQL đếm conclusive results theo rule_id và phân biệt `PASS/FAIL` với `EVALUATION_ERROR`.
18. Nếu source manifest có 11 records expected nhưng journal chỉ có 10, có được dùng `10/10 full coverage` sau khi E1 drain không? Cần thêm kiểm soát gì?

### 21.3. Tình huống C — offset, checkpoint và idempotency

Một Kafka consumer xử lý offsets liên tiếp 200, 201, 202, 203 của partition 2:

```text
offset 200 -> persisted validated PASS
offset 201 -> evidence sink timeout, not durable
offset 202 -> persisted validated PASS
offset 203 -> persisted validated FAIL and quarantine durable
```

19. Nếu mốc checkpoint trước đó là `200`, `committed_next_offset` cao nhất được đề xuất là bao nhiêu khi 201 chưa hoàn tất?
20. Vì sao không được commit `204` dù worker xử lý 203 đã hoàn tất?
21. Khi 201 được persist thành công sau retry, mốc checkpoint có thể chuyển đến đâu theo fixture offset liên tiếp?
22. Nếu consumer vừa poll được một batch rồi gọi `pause`, có phải các messages đã poll tự trở về broker không?
23. Nếu dùng handoff raw-durable-first và commit trước validation, cần thêm ledger và điều kiện gì để không mất khả năng đánh giá?
24. Nếu cùng `cluster/topic/partition/offset` retry trả evidence khác, vì sao `ON CONFLICT DO NOTHING` không an toàn?
25. Điều gì thay đổi khi consumer rebalance và partition 2 được giao cho worker khác?

### 21.4. Tình huống D — degraded mode, rules và watermark

Một data product có 5 mandatory rules, 3 rules đã conclusive PASS, 2 rules còn pending vì quá tải. Một bộ anomaly profiling tùy chọn cũng chậm.

26. Kết luận cuối có được là PASS không? Nêu outcome phù hợp.
27. Có thể trì hoãn optional profiling theo policy không? Điều đó có nghĩa được trì hoãn 2 mandatory rules và publish final không?
28. Nếu một trong 3 mandatory rules đã kiểm có FAIL, kết luận tổng thay đổi như thế nào khi vẫn có 2 pending?
29. Nếu buộc phải công bố một dashboard tạm, evidence envelope cần ghi các trường nào?
30. Với mẫu 100/100 không thấy lỗi trong 100.000 records, điều gì không được phép kết luận?
31. Nếu watermark chưa vượt cửa sổ + allowed lateness, rule uniqueness stateful có thể được finalize chưa?
32. Nếu event đến muộn sau khi window output đã công bố, cần record/retraction/version nào?
33. Tại sao một event-time watermark tiến xa không tự chứng minh producer đã gửi đủ mọi events trước đó?

### 21.5. Tình huống E — vận hành và bảo mật

34. Queue depth cao, broker lag thấp, reference timeout cao. Bạn điều tra nguyên nhân nào trước khi tăng workers?
35. Nếu evidence store lỗi, validator đã tính PASS trong memory nhưng không thể persist, checkpoint nên làm gì?
36. Nêu cách phân biệt một lỗi producer không phát sinh dữ liệu với consumer bị backpressure.
37. Một tenant gửi 95% traffic và chiếm tất cả worker slots. Đề xuất chính sách fairness nhưng không bỏ mandatory checks.
38. Broker raw retention còn 10 phút, backlog dự báo drain mất 40 phút. Quy trình recovery cần thay đổi gì?
39. Một record chứa PII và làm validator ném exception khi quá tải. Cần giữ gì trong log và nơi nào giữ raw?
40. Sau khi backlog về 0, làm sao chứng minh thật sự không còn việc DQ đang pending?

## 22. Đáp án và cách lý giải

### 22.1. Đáp án tình huống A — câu 1–8

1. `λ−μ=12.000−8.000=4.000` records/s; backlog tăng 4.000/s nếu không có throttle và rates ổn định.
2. Queue còn `100.000−20.000=80.000` slots. Với net growth 4.000/s, `t≈80.000/4.000=20` giây; chưa tính bursts/overheads.
3. Khi arrival 5.000/s, completion 8.000/s, tốc độ drain ròng 3.000/s. `60.000/3.000=20` giây trong mô hình ổn định.
4. Không. Nếu arrival 12.000/s và completion 3.000/s, backlog tăng 9.000/s; tăng queue chỉ trì hoãn hết chỗ. Cần giảm intake, khôi phục dependency hoặc tăng throughput thực.
5. `100.000×20 KiB=2.000.000 KiB≈1,907 GiB` payload, chưa gồm Java objects, decoded strings, retry state. Cần byte budget và max record size.
6. Little's Law áp cho hệ thống **ổn định** với phạm vi đo nhất quán. Khi backlog tăng không giới hạn, thời gian chờ thay đổi liên tục; không thể dùng nó như SLA chính xác.
7. Ví dụ pause khi ≥80.000, resume khi ≤30.000, nhưng phải kết hợp reference/sink health và latency. Hysteresis tránh dao động pause/resume liên tục.
8. **Broker retention loss risk** phải cảnh báo nghiêm trọng trước, vì record có thể bị broker xóa **trước** khi queue đạt capacity. Phải xác minh nguồn replay/durable capture và kế hoạch recovery.

### 22.2. Đáp án tình huống B — câu 9–18

9. `10×2=20` expected record-rule pairs trong fixture hai rules áp dụng cho mọi message.
10. `20−14=6` pairs chưa conclusive: E1-R6/7 mỗi record thiếu **hai** results (4 NOT_EVALUATED), E1-R8 có customer EVALUATION_ERROR và E1-R9 có customer REFERENCE_NOT_READY (2 results unready).
11. Full validation record coverage `6/10=60%`; conclusive rule pair coverage `14/20=70%`.
12. `1/6≈16,67%` là tỷ lệ confirmed-invalid trong **6 records đã fully validated**; không được mặc định nó đại diện cho toàn nguồn vì records pending có thể không ngẫu nhiên.
13. `1/10=10%` là tỷ lệ **đã xác nhận có lỗi trong toàn 10 captured records** tại as-of, không phải final true defect rate. Có 4 records chưa fully validated nên có thể còn lỗi chưa được phát hiện.
14. Truy vấn mục 12.5: so `journal_state` với `conclusive_all_rules/any_rule_failed` từ expected-rule audit. Nếu E1-R2 thiếu customer result, nó phải trở thành `NOT_FULLY_VALIDATED` trong audit và xuất hiện mismatch.
15. Không. E1-R9 có schema PASS nhưng customer reference `REFERENCE_NOT_READY`; status chưa conclusive.
16. Sử dụng view `dq_stream_record_rule_audit` (mục 12.1) và lọc `audited_outcome NOT IN ('PASS','FAIL')`; view bắt đầu từ journal × expected rules và `LEFT JOIN` results. Truy vấn mẫu:

```sql
SELECT record_version_id, rule_id, audited_outcome
FROM dq_stream_record_rule_audit
WHERE epoch_id = 'E1'
  AND audited_outcome NOT IN ('PASS','FAIL')
ORDER BY record_version_id, rule_id;
```

17. Ví dụ:

```sql
SELECT rule_id,
       COUNT(*) FILTER (
           WHERE audited_outcome IN ('PASS','FAIL')
       ) AS conclusive_pairs,
       COUNT(*) FILTER (
           WHERE audited_outcome = 'PASS'
       ) AS pass_pairs,
       COUNT(*) FILTER (
           WHERE audited_outcome = 'FAIL'
       ) AS fail_pairs,
       COUNT(*) FILTER (
           WHERE audited_outcome NOT IN ('PASS','FAIL')
       ) AS unknown_pairs
FROM dq_stream_record_rule_audit
WHERE epoch_id = 'E1'
GROUP BY rule_id;
```

`RAW_SCHEMA_VALID` có 8 conclusive/2 unknown; `CUSTOMER_REFERENCE_VALID` có 6 conclusive/4 unknown.

18. Không. Nếu producer manifest expected 11 distinct records nhưng journal chỉ có 10, còn **source coverage gap**. Phải dùng source/partition manifest hoặc delivery ledger có thẩm quyền, không lấy journal tự làm expected population.

### 22.3. Đáp án tình huống C — câu 19–25

19. Khi 200 đã hoàn tất, next safe offset là **201**; record 201 chưa durable nên không tiến qua nó.
20. Offset 202/203 hoàn tất out of order không bảo đảm record 201 đã được lưu. Commit 204 có thể làm consumer crash rồi resume sau record 201, dẫn đến mất việc cần kiểm.
21. Khi 201 thành công, toàn bộ offsets 200..203 đã hoàn tất bền vững theo fixture, nên next safe offset có thể là **204**.
22. Không. `pause` ngăn lấy thêm ở các partitions, **không requeue tự động batch đã trả từ poll**. Adapter cần giữ trong bounded buffer hoặc đảm bảo replay/seek, không ack rồi drop.
23. Cần raw capture thực sự **durable và truy hồi được**, source locator, DQ work ledger/checkpoint độc lập, idempotent results, retention và reconciliation. Commit nguồn chỉ được sau **handoff contract** đã được xác minh; DQ vẫn phải báo pending cho đến khi xong.
24. Conflict cùng khóa mà content khác có thể do source version thay, nondeterministic evaluator, rule version không được bump hoặc storage corruption. `DO NOTHING` che sự kiện cần điều tra; phải so fingerprint/evidence và mở incident.
25. Commit phải xét **partition ownership/consumer group generation**. Worker mất quyền không được tiếp tục commit offset theo kết quả cũ. Tasks chưa durable phải có replay; coordinator/fencing bảo vệ checkpoint.

### 22.4. Đáp án tình huống D — câu 26–33

26. Không. Ba PASS và hai pending mandatory ⇒ `INDETERMINATE/PARTIALLY_VALIDATED`, không đủ final gate coverage.
27. Optional profiling có thể trì hoãn nếu policy cho phép và có audit. Điều này **không cho phép** bỏ hai mandatory rules trong bản final. Có thể publish provisional **chỉ** khi data product/policy cho phép, cùng nhãn/restrictions.
28. Kết luận tổng nên là **BLOCKED_MANDATORY**, đồng thời lưu **hai pending reasons**. Không tự gán các pending rules FAIL hay PASS.
29. Cần `data product/scope/window,run/epoch,source snapshot,rule-set/policy version,expected/conclusive/pending checks,record coverage,owner,reason,approved provisional policy,permitted consumers,recheck deadline,correction/retraction plan,release version`.
30. Không thể kết luận **0 lỗi trên 100.000 records** từ 0 lỗi trong 100 sampled records; cần sampling frame/selection/uncertainty và chính sách suy luận.
31. Thường chưa thể finalize window-level uniqueness theo contract nếu watermark/các nguồn chưa đủ. Cần chờ end+allowed lateness hoặc áp policy provisional/partial với chứng cứ.
32. Ghi `window-v2` hoặc retraction/correction event theo data product contract, downstream lineage và lịch sử `window-v1`; không xóa bản cũ âm thầm.
33. Watermark có thể là ước lượng tiến độ hoặc maximum observed event time, không có nghĩa mọi event trước mốc đã tới. Cần source completeness commitment/manifest mạnh hơn nếu muốn chứng minh đầy đủ.

### 22.5. Đáp án tình huống E — câu 34–40

34. Kiểm reference service latency/QPS/connection pool trước. Broker lag thấp chỉ nói fetch; DQ lag cao có thể do reference timeout. Tăng workers có thể làm DB càng nghẽn.
35. Không mark result durable và không commit vượt record chưa có evidence. Dùng bounded retry/breaker/deferred state, outbox và cảnh báo storage; chỉ tiến checkpoint sau xác nhận handoff.
36. So upstream producer manifest/send timestamps, broker append offsets, consumer fetch progress, validated/durable progress. Thiếu trước broker khác tồn tại trong broker nhưng chưa hoàn tất validator.
37. Per-tenant quotas/credits, weighted fair scheduling, aging và dependency bulkheads. Tenant nhỏ vẫn được xử lý; mọi required rules vẫn được ghi expected và cuối cùng phải đạt theo policy trước final release.
38. Với 40 phút drain vượt 10 phút retention, **không thể chỉ chờ**. Bật kiểm soát admission, tìm đường capture raw bền vững có quyền hoặc nâng năng lực/giảm traffic, báo incident/rủi ro nguồn mất, đối soát sau phục hồi. Không hứa replay broker sau khi TTL đã hết.
39. Log `epoch/source/topic/partition/offset,reason_code,attempt_id,rule_version` đã được phép; raw để trong kho có ACL/retention và audit. Không đưa customer PII vào exception/metrics tags/alerts.
40. Chứng minh từ **expected source frame → captured identities → expected applicable rules → per-rule conclusive/evidence → window gates → checkpoint → decision** theo đúng snapshot. Queue depth=0 là chưa đủ nếu còn work inflight, source chưa fetch, reference pending hoặc artifacts chưa durable.

## 23. Checklist triển khai kiểm soát áp lực ngược và suy giảm DQ

- [ ] Xác định rõ **source/data product, consumer group, broker/topic/partition, record grain và epoch/window/cutoff**.
- [ ] Có **source identity + immutable raw reference + retention policy** đủ để replay theo hợp đồng.
- [ ] Phân biệt `event_at,broker_append_at,received_at,validated_at,evidence_durable_at,committed_at,published_at`.
- [ ] Định nghĩa **expected source/partition/record frame** có thẩm quyền; không lấy records đã poll làm toàn bộ nguồn.
- [ ] Định nghĩa **expected required rule manifest** và applicability theo source, tenant, record, window.
- [ ] Rule outcomes phân biệt `PASS,FAIL,NOT_EVALUATED,EVALUATION_ERROR,REFERENCE_NOT_READY,REVIEW_REQUIRED,NOT_APPLICABLE`.
- [ ] Không tự gán PASS cho rule chưa chạy, bị timeout, reference chưa chốt hoặc evidence không tồn tại.
- [ ] Có chính sách **hard gates** tách khỏi quality score/diagnostics có thể trì hoãn.
- [ ] Nếu có mandatory FAIL, BLOCK final; nếu thiếu rule/evidence mà chưa FAIL, INDETERMINATE.
- [ ] Không dùng kết quả sampling làm full-census PASS nếu không có policy thống kê phù hợp.
- [ ] Có **bounded queue theo records và bytes**, giới hạn max message size, parser field size và timeouts.
- [ ] Có **admission result** rõ; từ chối công việc đồng nghĩa chưa nhận, **không ack**.
- [ ] Thiết kế `pause/resume` có high/low watermark và health conditions tránh oscillation.
- [ ] Không coi `pause` là cơ chế requeue những messages đã được `poll` trả về.
- [ ] Có **fairness/credit budgets** theo tenant/source/rule tier, không bỏ đói nguồn nhỏ.
- [ ] Phân biệt CPU, reference, evidence-sink và state-store bottlenecks trước khi autoscale.
- [ ] Giới hạn concurrency/QPS của reference service, dùng circuit breaker và retry backoff+jitter.
- [ ] Có retry budget, schedule và durable state khi lỗi không thể retry ngay.
- [ ] Tách **logical record/result** khỏi **execution attempts**, không cộng retry vào invalid count.
- [ ] Idempotency key gắn source namespace/cluster/topic/partition/offset hoặc item ordinal và rule/version/scope.
- [ ] Compare-on-conflict; **same key different content** phải báo integrity incident.
- [ ] Định nghĩa cụ thể raw-durable handoff hay validation-complete handoff trước commit source.
- [ ] Giữ **fetched,raw durable,validated,committed next offsets** và bằng chứng scope theo partition.
- [ ] Chỉ commit contiguous safely completed positions; không lấy max completed offset của workers.
- [ ] Xử lý Kafka offset gaps/transactional visibility; không mặc định mọi offset đều chứa một logical record.
- [ ] Consumer rebalance/revoke có **fencing/partition ownership check** trước commit.
- [ ] Worker không gọi Kafka consumer commit từ thread bất đồng bộ không được phép.
- [ ] Checkpoint chỉ tiến sau khi results, evidence/quarantine và side effects đã durable theo contract.
- [ ] Khi dùng nhiều storage, có outbox, reconciliation, recovery của orphan artifacts và durable work ledger.
- [ ] Raw capture nếu được commit sớm phải có **DQ checkpoint độc lập** và khả năng replay downstream.
- [ ] Giám sát **broker fetch lag** riêng với **DQ validation lag**, queue, inflight và durable evidence rate.
- [ ] Đo arrival bytes/sec, msg/sec, validation latency/throughput và tỷ lệ reference/evidence errors.
- [ ] Dự báo time-to-full, time-to-drain và retention loss risk trên đúng grain/assumptions.
- [ ] Ghi rõ `FULLY_VALIDATED` chỉ khi đủ mọi required applicable rules cho record/scope.
- [ ] Record-level gates và **window-level/stateful gates** phải cùng có evidence trước final release.
- [ ] Watermark có ngữ nghĩa được khai báo; `MAX(event_at)` không tự là completeness watermark.
- [ ] TTL/state-store lifecycle bao phủ allowed lateness, checkpoint/recovery và correction horizon.
- [ ] Có policy xử lý late events/retractions/backfills, không âm thầm sửa kết quả đã phát hành.
- [ ] Nếu phát dữ liệu `PROVISIONAL`, ghi scope, conclusive/pending coverage, owner, restrictions, expiry/recheck và version.
- [ ] Không cho dùng dữ liệu tạm vào mục đích final/settlement nếu hợp đồng cấm.
- [ ] Ghi degradation events, nguyên nhân, metrics tại thời điểm chuyển trạng thái và action của người/hệ thống.
- [ ] Dashboard giữ **source completeness, full-validation coverage, conclusive rule-pair coverage, confirmed invalid** là các số khác nhau.
- [ ] Không chia cho mẫu số `0/unknown` rồi hiển thị 100%; giữ `UNKNOWN/N_A` có evidence.
- [ ] Khi hồi phục, replay **mọi deferred/unknown records**, không chỉ những record dễ kiểm hoặc đã PASS.
- [ ] Đối soát distinct source records từ expected/captured đến pending/validated/quarantined và release.
- [ ] Kiểm mọi source epoch/run version, policy version, evaluator version và artifact reference có hiệu lực.
- [ ] Không coi queue depth=0 là chứng cứ công việc đã xong nếu còn broker/source/validation/window lag.
- [ ] Có phân quyền raw/DLQ/artifacts, masking/sanitization logs, PII retention và audit access.
- [ ] Không gia hạn giữ raw vô hạn chỉ để tránh broker retention, không khôi phục dữ liệu đã xóa trái policy.
- [ ] Test overload, retry storms, partial failure, rebalance, offset gaps, lost evidence, late arrivals và source gaps.
- [ ] Có owner/runbook/cảnh báo cho trạng thái DEGRADED kéo dài, critical mandatory gates và retention risk.
- [ ] Giữ nguyên quyết định tại cutoff lịch sử sau backfill, kể cả khi chất lượng cuối cùng đã được khôi phục.

## 24. Ghi nhớ

**Áp lực ngược là vấn đề điều khiển lưu lượng; suy giảm khả năng kiểm tra là vấn đề độ tin cậy của quyết định chất lượng.** Một hệ thống có thể bớt tải nhờ giảm tốc nhận dữ liệu, giới hạn concurrency, tạm dừng partition hoặc chuyển sang replay bền vững, nhưng nó **không được xóa nghĩa vụ kiểm tra**, bỏ qua mandatory rule hoặc giả định “không có FAIL” tương đương “đã PASS”.

Trong module **DATA_QUALITY**, hãy bảo vệ chuỗi **nguồn có định danh → bản ghi raw bền vững → danh mục rule bắt buộc → kết quả và bằng chứng theo từng scope → checkpoint an toàn → quyết định phát hành có quyền**. Dùng PostgreSQL để nhìn thấy chính xác các records/rules còn nợ kiểm tra; dùng Java 17 và bounded admission để chống OOM và không ack khi chưa hoàn tất; đo riêng broker lag, validation lag, reference/evidence health và event-time watermark. **Khi hệ thống quá tải, chậm nhưng minh bạch và có thể phục hồi tốt hơn nhanh mà làm mất dữ liệu hoặc đưa ra kết luận chất lượng không có bằng chứng.**








