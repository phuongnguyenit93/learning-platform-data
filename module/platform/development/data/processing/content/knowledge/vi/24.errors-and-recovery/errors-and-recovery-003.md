# Phân biệt lỗi tạm thời với lỗi không thể sửa bằng thử lại

Một pipeline Java đang đọc sự kiện thanh toán từ broker, chuẩn hóa dữ liệu, tra cứu phân khúc khách hàng, lọc trạng thái `PAID`, tổng hợp doanh thu theo ngày rồi ghi xuống database. Có ba sự kiện xảy ra cùng lúc: dịch vụ tra cứu trả `503 Service Unavailable` trong vài giây; một bản ghi chứa `amountVnd=-10` trái hợp đồng; và một lệnh ghi database đã được commit nhưng phản hồi bị mất do timeout.

Nếu chương trình **retry mọi lỗi như nhau**, bản ghi sai tiền sẽ chiếm tài nguyên vô hạn, còn lệnh ghi đã thành công có thể **cộng doanh thu hai lần**. Nếu chương trình **không retry bất cứ lỗi nào**, sự cố mạng thoáng qua có thể làm mất giao dịch hợp lệ. Vì vậy, xử lý lỗi đúng không phải đặt một vòng lặp `catch (Exception e) { retry(); }`, mà phải **phân loại nguyên nhân, xác định khả năng phục hồi, thời hạn, ảnh hưởng tới side effect và nơi lưu trạng thái chờ**.

Bài thuộc chương **Lỗi và khôi phục** của module **DATA_PROCESSING**. Mục tiêu là vận dụng Java Collections và Stream API để thiết kế pipeline **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp**, đồng thời giữ đúng kết quả trong **batch, streaming và hệ phân tán**, kể cả khi có trạng thái, cửa sổ thời gian, backpressure, retry, checkpoint và dữ liệu đến muộn.

## 1. Phân biệt bản chất lỗi và quyết định có retry hay không

Có hai câu hỏi **không được gộp làm một**:

1. **Nguyên nhân có thể tự thay đổi theo thời gian mà không sửa chính bản ghi hay không?** Ví dụ kết nối mạng có thể phục hồi, còn một chuỗi ngày giờ sai cú pháp thường không tự trở thành đúng sau vài giây.
2. **Thử lại có an toàn và hữu ích tại thời điểm này không?** Ngay cả khi nguyên nhân tạm thời, retry lệnh ghi tiền không idempotent sau timeout vẫn có thể gây trùng hiệu ứng; khi hết retry budget, phải chuyển trạng thái chờ/điều tra, **không tự tuyên bố dữ liệu sai vĩnh viễn**.

Các khái niệm:

- **Lỗi tạm thời** (*transient failure*): điều kiện có khả năng phục hồi trong phạm vi xử lý được định nghĩa, ví dụ mạng gián đoạn, 503 do service bảo trì, database lock timeout hoặc quá tải 429.
- **Lỗi không thể sửa bằng thử lại nguyên trạng** (*non-retryable as-is*): chạy lại **cùng payload, cùng schema, cùng rule và cùng dependency state** không tạo ra kết quả khác hữu ích; ví dụ amount âm khi hợp đồng chỉ cho phép không âm, chuỗi ngày giờ không hợp lệ, khóa nghiệp vụ thiếu, revision xung đột.
- **Lỗi cấu hình/vận hành** (*operational/configuration failure*): có thể cần người vận hành sửa secret, ACL, schema, deployment, không phải lỗi dữ liệu. Nó có thể kéo dài, nhưng **không được tự đưa dữ liệu hợp lệ vào REJECTED**.
- **Kết quả không chắc chắn** (*ambiguous outcome*): client bị timeout hoặc mất response nên **không biết** side effect ở sink đã commit hay chưa. Cần truy vấn trạng thái, idempotency key hoặc transaction trước khi lặp một phép ghi có hiệu ứng.
- **Retry budget exhausted**: đã hết số lần hoặc thời hạn thử lại; đây là **trạng thái điều phối** (pending, escalated, dead-letter theo chính sách), **không chứng minh nguyên nhân đã biến thành lỗi nghiệp vụ vĩnh viễn**.

| Phân loại | Ví dụ | Quyết định thường phù hợp | Điều không được làm |
| --- | --- | --- | --- |
| **Transient dependency** | 503, connection reset trước khi có response | Retry giới hạn, backoff+jitter, giữ input bền | Thử lại liên tục không giới hạn |
| **Throttling** | 429 kèm `Retry-After` | Giảm tốc theo hướng dẫn, giới hạn concurrency | Mở thêm 100 worker để retry nhanh hơn |
| **Permanent data violation** | Tiền âm, timestamp sai, trạng thái không thuộc enum | REJECTED/QUARANTINE có lý do và sourceRef | Retry cùng dữ liệu vô hạn |
| **Unresolved reference** | Không tìm thấy customer trong snapshot **chưa hoàn tất** | PENDING/retry khi dimension có thể đến muộn | Khẳng định khách không tồn tại vĩnh viễn |
| **Stable reference mismatch** | Customer thật sự không có trong snapshot đã chốt | REJECTED hoặc tuyến ngoại lệ nghiệp vụ | Retry lookup mù dù snapshot không đổi |
| **Configuration failure** | Sai token, quyền truy cập, schema version | PAUSE/BLOCKED và báo vận hành; khắc phục config rồi tiếp tục | Đánh dấu toàn bộ record là INVALID_DATA |
| **Ambiguous side effect** | DB đã commit nhưng client timeout | Dò idempotency/transaction, retry có khóa ổn định | Lặp `UPDATE total=total+amount` không bảo vệ |
| **Deterministic code bug** | `NullPointerException` do code lỗi mọi record | Dừng lane/chạy hotfix, giữ dữ liệu để replay | Retry vô hạn mà không sửa code |

**Không quyết định chỉ bằng tên exception hay HTTP status.** `404` có thể là resource thực sự không tồn tại, nhưng cũng có thể là dimension chưa đồng bộ ở hệ eventual consistency. `401` thường cần token/credential được sửa hoặc refresh trước khi thử lại, còn `403` thường cần xử lý quyền. Một `500` có thể thoáng qua hoặc là lỗi lặp theo cùng payload. Phân loại phải dựa trên **hợp đồng API, ngữ cảnh nghiệp vụ, attempt history và tín hiệu vận hành**.

## 2. Bản ghi xấu không giống dịch vụ xấu

Trong DATA_PROCESSING, nên tách ít nhất ba tầng xác minh:

```mermaid
flowchart TD
    A["Source record + sourceRef"] --> B{"Validate schema / normalize"}
    B -->|"Sai hợp đồng dữ liệu"| R["REJECTED: audit/quarantine bền"]
    B -->|"Hợp lệ"| C{"Dependency / join có sẵn?"}
    C -->|"503, 429, timeout"| P["PENDING: retry có ngân sách"]
    C -->|"Thiếu trong snapshot đã chốt"| R
    C -->|"Có dữ liệu tham chiếu"| D["Tạo decision / contribution"]
    D --> E{"Sink đã commit?"}
    E -->|"Thành công bền"| F["APPLIED: chốt progress"]
    E -->|"Timeout không rõ kết quả"| U["Tra idempotency/commit status"]
    U -->|"Có / chưa commit"| E
    P -->|"Phục hồi"| C
    P -->|"Hết budget"| H["Durable pending / DLQ / cảnh báo"]
```

### 2.1. Lỗi dữ liệu không thể tự sửa bằng lặp lại

Ví dụ hợp đồng của event thanh toán:

```text
tenantId: nonblank
eventId: nonblank
status: PAID | CANCELLED
amountVnd: chuỗi số nguyên >= 0
eventTime: ISO-8601 có offset timezone
customerId: nonblank, phải khớp dimension đã chốt
```

Những bản ghi sau **không tự biến thành đúng** nếu chạy lại cùng logic:

| Input | Vì sao sai? | Cách xử lý |
| --- | --- | --- |
| `amountVnd="-10"` | Vi phạm quy tắc tiền không âm | REJECTED với `INVALID_AMOUNT` |
| `status="COMPLETEDD"` | Giá trị ngoài enum | REJECTED với `INVALID_STATUS` |
| `eventTime="2026-13-99"` | Không parse được offset timestamp | REJECTED với `INVALID_EVENT_TIME` |
| `eventId=""` | Thiếu định danh chống trùng | REJECTED với `MISSING_EVENT_ID` |
| Cùng `(tenantId,eventId)` nhưng amount khác | Mâu thuẫn logical identity | CONFLICT/REJECTED theo hợp đồng |
| `revision=2` nhưng event sửa thành revision cũ `1` | Bản cũ, không phải hỏng mạng | STALE theo version policy, không retry để thành bản mới |

**REJECTED không đồng nghĩa xóa bỏ mọi dấu vết.** Phải ghi sourceRef, mã lỗi, quy tắc/schema version và trạng thái xử lý vào audit/quarantine bền **trước khi xác nhận nguồn đã xử lý xong**. Nếu tuyến quarantine cũng lỗi, đó lại là **lỗi hạ tầng có thể retry/dừng**, không được coi bản dữ liệu đã được từ chối thành công.

### 2.2. Dữ liệu tham chiếu thiếu: cần biết snapshot có hoàn chỉnh không

Pipeline join `payment.customerId` với `customer.segment`:

```text
Payment: (tenant=T1, customer=C99)

Trường hợp A:
  dimensionSnapshot=2026-11-29-v7 đã chốt
  C99 không tồn tại và business contract bắt buộc C99 tồn tại
  -> lỗi nghiệp vụ không sửa bằng retry cùng snapshot

Trường hợp B:
  dimensionSnapshot đang được tải, C99 dự kiến đến sau
  -> PENDING theo event-time deadline / reference watermark

Trường hợp C:
  dimension service trả 503
  -> chưa biết C99 có tồn tại hay không
  -> lỗi hạ tầng, KHÔNG được gắn UNKNOWN_CUSTOMER
```

Một lookup thất bại vì **dịch vụ không truy cập được** không cung cấp bằng chứng rằng **key nghiệp vụ thiếu**. Nếu tự gán `UNKNOWN_CUSTOMER` cho cả 503, bạn có thể làm mất giao dịch hợp lệ và khó phục hồi vì đã chốt offset quá sớm.

### 2.3. Lỗi kết quả ghi khác lỗi input

```text
Sink nhận:
  upsert (tenant=T1,eventId=E5,amount=125)

Sink commit: SUCCESS
Response: LOST
Client nhận: TIMEOUT
```

Nếu client lặp `INSERT` hoặc `UPDATE total=total+125` không có idempotency, tiền có thể tăng hai lần. Đây là **uncertain write outcome**, không phải bản ghi thanh toán sai, và không thể xử lý chỉ bằng việc hỏi “timeout có retryable không?”.

Giải pháp thường là **idempotency key ổn định theo logical effect** và transaction/versioned upsert. Khi retry, sink phải có thể đáp “đã nhận hiệu ứng E5” mà **không cộng lần thứ hai**. Với commit giữa nhiều nhóm/window, cần hợp đồng atomic/changelog đủ mạnh để tránh áp nửa correction.

## 3. Chính sách quyết định: retry, reject, pending, block hay commit?

Không nhất thiết phải chỉ có hai trạng thái `SUCCESS` và `FAILED`. Một pipeline cần **trạng thái điều phối** đủ để giữ tính đúng khi bản ghi lỗi hoặc hạ tầng chập chờn.

| Decision | Nghĩa | Khi có thể chốt source progress? |
| --- | --- | --- |
| `APPLIED` | Hiệu ứng logic đã được ghi/đảm bảo bền vững | Khi state/sink và source progress có giao thức an toàn |
| `EXCLUDED` | Dữ liệu hợp lệ, bị loại khỏi **metric cụ thể** | Sau khi quyết định được audit/ghi nhận đúng hợp đồng |
| `DUPLICATE` | Logical event đã có hiệu ứng, delivery gửi lặp | Sau khi xác minh trạng thái trước đủ bền |
| `REJECTED` | Bản ghi vi phạm hợp đồng, đã cách ly có lý do | **Chỉ khi** quarantine/audit cần thiết đã ghi bền |
| `PENDING_RETRY` | Lỗi có thể phục hồi, chưa xử lý xong | Không commit vượt nếu chưa chuyển sang durable pending |
| `BLOCKED_CONFIG` | Chưa thể xử lý do secret/schema/quyền/systemic fault | Giữ/replay, chờ sửa cấu hình và đánh giá lại |
| `UNKNOWN_COMMIT` | Không biết side effect đã commit hay chưa | Kiểm tra idempotency hoặc transaction status trước |
| `STALE_REVISION` | Thay đổi cũ hơn state mới nhất | Theo hợp đồng revision, có audit cần thiết |

**Điểm khó:** Chuyển một sự kiện sang `PENDING_RETRY` rồi commit source offset **chỉ an toàn** nếu chính record, lý do, attempts, deadline và khả năng replay đã được chuyển **bền vững** sang một inbox/pending queue độc lập. Nếu chỉ giữ `PENDING` trong `ArrayList` RAM và commit offset, crash có thể làm mất bản ghi.

### 3.1. Khả năng retry không phải thuộc tính vĩnh viễn của payload

```text
Attempt 1: service trả HTTP 503 -> RETRYABLE
Attempt 2: service trả HTTP 503 -> RETRYABLE
Attempt 3: hết retry budget  -> PENDING/ESCALATED

Không được đổi nhãn thành INVALID_DATA
chỉ vì đã thử 3 lần không được.
```

Khi service phục hồi hoặc operator xử lý, bản gốc có thể được thử lại trong một **run khác**, với ngân sách và dấu vết riêng. Ngược lại, bản âm tiền `-10` không nên tiêu tốn cả ba attempt khi cùng schema/rule không đổi.

### 3.2. Retry phải là một phép toán có thể chạy lại an toàn

Trước khi retry cần hỏi:

1. **Có thực sự phục hồi không?** Nếu cùng input và cùng trạng thái tất định luôn fail, retry là lãng phí.
2. **Phép toán có side effect không?** Đọc dimension có thể retry tương đối dễ, còn ghi tổng tiền phải có idempotency.
3. **Kết quả lần trước có chắc chắn thất bại không?** Timeout sau write thường **không xác định**.
4. **Có deadline hoặc freshness SLO không?** Retry quá lâu khiến event hết hạn cửa sổ, API token hết hạn hoặc source vượt retention.
5. **Có nguồn giữ được dữ liệu khi worker crash không?** Cần durable retry và checkpoint đúng.
6. **Retry một record có chặn cả partition không?** Cần xử lý thứ tự, poison pill và đường pending/DLQ theo hợp đồng.

### 3.3. Nhãn lỗi ổn định để vận hành

Mỗi lỗi nên có thông tin tối thiểu:

```text
sourceRef
tenantId / logicalEventId (nếu được phép log)
stage = VALIDATE | NORMALIZE | JOIN | AGGREGATE | SINK
errorCode = INVALID_AMOUNT | LOOKUP_UNAVAILABLE | ...
classification = DATA_PERMANENT | TRANSIENT | CONFIG | AMBIGUOUS
attemptNumber, maxAttempts, firstSeenAt, lastAttemptAt
nextRetryAt (nếu có), deadline
schemaVersion / ruleVersion / referenceSnapshot
sourcePartition/offset hoặc file/chunk ID
idempotencyKey, lastKnownCommitStatus
decision = REJECTED | PENDING | APPLIED | ...
```

Chỉ log định danh cần thiết theo chính sách bảo mật; không ghi access token, số thẻ, thông tin nhạy cảm hoặc toàn bộ payload nếu không có lý do và quyền phù hợp. Dấu vết phục vụ **đối soát và phục hồi**, không phải một lý do để vô hạn hóa lưu trữ.

## 4. Retry policy: giới hạn, backoff, jitter và Retry-After

Một retry policy phải có **ngân sách tài nguyên** thay vì chỉ `while (true)`.

| Thành phần | Vai trò | Ví dụ chính sách |
| --- | --- | --- |
| `maxAttempts` | Giới hạn số **lần thử tổng cộng**, gồm lần đầu | 3 attempt, không phải 3 retry bổ sung |
| `maxElapsedTime` | Giới hạn thời gian tồn tại một đợt retry | Không vượt freshness/dependency SLO |
| `initialDelay` | Tránh retry ngay sau lỗi mạng/quota | 100 ms theo phép đo |
| `exponentialBackoff` | Tăng độ trễ để dependency có cơ hội phục hồi | Base × 2^retryIndex, có cap |
| `jitter` | Phân tán thời điểm thử để tránh đồng loạt | Random trong khoảng có kiểm soát |
| `Retry-After` | Tôn trọng gợi ý throttling/service nếu hợp lệ | 429/503 có thể cung cấp delta hoặc HTTP-date |
| `retryBudget` toàn hệ | Không để retry đè tải mới và sink | Max retry in-flight/bytes/requests per second |
| `deadline/TTL` | Không tiếp tục khi đã vượt mục tiêu nghiệp vụ | Đưa PENDING/DLQ/backfill theo policy |

Một dãy định hướng:

```text
attempt 1 -> 503
wait ~100 ms + jitter
attempt 2 -> 503
wait ~200 ms + jitter
attempt 3 -> SUCCESS

Đây chỉ là lịch minh họa, không phải sleep bắt buộc trên mọi workload.
```

**Không dùng `Thread.sleep` trong một worker CPU-bound mỗi khi dependency chậm** nếu điều đó giữ hàng ngàn thread chỉ để chờ. Trong streaming thực, ưu tiên **scheduler/backoff queue có giới hạn** hoặc connector async phù hợp, có kiểm soát thứ tự và ranh giới checkpoint.

### 4.1. Công thức và các rào chắn

Một dạng exponential backoff:

```text
baseDelay(k) = min(maxDelay, initialDelay × 2^(k-1))
actualDelay(k) = jitter(baseDelay(k))
```

Chỉ áp cho lần **retry thứ k** sau một attempt thất bại. Khi triển khai, tránh overflow số học, chuẩn hóa đơn vị ms/s, giới hạn tổng thời gian, và phối hợp `Retry-After` theo hợp đồng. Không cho phép một header Retry-After lỗi hoặc quá lớn khiến worker treo vô hạn: cần validation và upper bound.

### 4.2. Retry storm và circuit breaker

Giả sử 10.000 event/s gọi một dịch vụ lookup đang lỗi. Mỗi event được retry ba lần trong một giây thì số call có thể vọt lên gần **30.000 call/s**. Dịch vụ vừa hồi phục có thể lập tức bị đánh sập lần nữa.

Các biện pháp:

- Giới hạn **retry concurrency**, queue bytes và rate;
- Jitter để nhiều worker không thử đúng cùng một mốc;
- Circuit breaker khi dependency lỗi diện rộng, sau đó thử **một lượng probe hạn chế**;
- Bulkhead: một dependency chậm không chiếm hết thread/connection của sink khác;
- Retry tập trung theo exception/code đã phân loại, **không retry mọi Exception**;
- Theo dõi success-after-retry, số attempt và backlog của từng dependency;
- Khi nhận `429`, tôn trọng quota và phản hồi `Retry-After` thay vì tăng song song.

Circuit breaker **không thay thế** durable pending/inbox: mở circuit chỉ ngăn gọi dependency đang hỏng, còn dữ liệu bắt buộc vẫn phải được giữ an toàn hoặc từ chối có thông báo.

## 5. Bộ dữ liệu xuyên suốt: phân biệt lỗi thật với lỗi đang chờ

Giả sử một snapshot nguồn có **16 delivery** của hai tenant. Dữ liệu đầu vào phải được chuẩn hóa `status`, `eventTime` và `amountVnd`, join với **customer dimension snapshot đã chốt**, rồi mới gom nhóm doanh thu theo `(businessDay,tenantId,segment)`. Trong ví dụ, tất cả amount là VND nguyên, nguồn ghi timestamp có offset, ngày nghiệp vụ theo `Asia/Ho_Chi_Minh`.

| STT | Event key | Amount VND | Diễn biến mô phỏng | Quyết định cuối của lượt xử lý |
| ---: | --- | ---: | --- | --- |
| 1 | T1/E1 | 100 | PAID hợp lệ | INCLUDED |
| 2 | T1/E2 | 200 | Lookup 503 **hai lần**, lần ba thành công | INCLUDED sau retry |
| 3 | T2/E3 | 50 | PAID hợp lệ | INCLUDED |
| 4 | T1/E4 | 75 | Lookup 429 **một lần**, lần hai thành công | INCLUDED sau retry |
| 5 | T1/E5 | 125 | Sink **đã áp hiệu ứng**, nhưng response đầu timeout | INCLUDED sau idempotent retry |
| 6 | T2/E6 | 80 | PAID hợp lệ | INCLUDED |
| 7 | T1/E7 | 120 | PAID hợp lệ | INCLUDED |
| 8 | T1/E8 | -10 | Sai quy tắc tiền không âm | REJECTED ngay |
| 9 | T1/E9 | 30 | `status=BOGUS` không thuộc enum | REJECTED ngay |
| 10 | T1/E10 | 65 | Customer C9 không có trong snapshot **hoàn chỉnh** | REJECTED, không retry |
| 11 | T2/E11 | 40 | Lookup luôn trả 503 trong **3 attempts** | PENDING, **không phải INVALID_DATA** |
| 12 | T1/E12 | 500 | CANCELLED hợp lệ | EXCLUDED khỏi metric PAID |
| 13 | T1/E1 | 100 | Gửi lại E1, cùng payload sau chuẩn hóa | DUPLICATE |
| 14 | T1/E1 | 999 | Cùng event key, nhưng amount mâu thuẫn | REJECTED/CONFLICT |
| 15 | T2/E15 | 60 | PAID hợp lệ | INCLUDED |
| 16 | T1/E16 | 25 | PAID lúc 23:58 ngày **28/11** | INCLUDED |

Trong snapshot:

```text
receivedDeliveries = 16
includedPaid = 9
excludedCancelled = 1
duplicate = 1
rejected = 4
pending = 1

16 = 9 + 1 + 1 + 4 + 1
```

**E11 chưa giải quyết xong.** Vì thế tổng xử lý ở cuối lượt chạy **không phải báo cáo cuối cùng đã đủ dữ liệu nguồn**. Nếu E11 sau này được xử lý thành công với số tiền 40 VND, tổng tăng thêm 40 VND; nếu nó thật sự không thể phục hồi, cần quyết định xử lý theo hợp đồng dữ liệu, không tự lặng lẽ bỏ.

### 5.1. Các nhóm đã áp thành công trong lượt chạy

| Ngày nghiệp vụ | Tenant | Segment | Count | Sum VND |
| --- | --- | --- | ---: | ---: |
| 2026-11-28 | T1 | VIP | 1 | 25 |
| 2026-11-29 | T1 | NEW | 2 | 325 |
| 2026-11-29 | T1 | VIP | 3 | 295 |
| 2026-11-29 | T2 | TRIAL | 3 | 190 |
| **Tổng đã áp** | | | **9** | **835** |

Nếu E11 được xử lý thành công trong một đợt retry sau, nhóm `2026-11-29 / T2 / TRIAL` trở thành **count=4, sum=230**, tổng **10 PAID, 875 VND**. Sự khác biệt giữa 835 và 875 là **40 VND pending**, không được tự gọi là `REJECTED` hay `DUPLICATE`.

### 5.2. Những con số về retry

Trong Java demo dưới đây:

```text
maxAttemptsPerRecord = 3

E2: 503, 503, SUCCESS          -> 3 attempts, 2 retries
E4: 429, SUCCESS               -> 2 attempts, 1 retry
E5: AMBIGUOUS_TIMEOUT, SUCCESS -> 2 attempts, 1 retry
E11: 503, 503, 503             -> 3 attempts, 2 retries, PENDING

serviceAttempts (cả record không lỗi) = 18
retryTransitions = 6
retryableFailuresObserved = 7
sinkCalls = 10
uniqueSinkEffects = 9
```

**Số lượt thử dịch vụ không bằng số delivery nguồn**: bản lỗi parse được từ chối trước khi gọi dependency, bản trùng được nhận diện trước khi lookup, còn một event có thể cần nhiều attempt. Đây là lý do phải theo dõi **delivery count, logical event count, attempt count và sink effect count** riêng biệt.

## 6. Java 17: retry lỗi phục hồi được, từ chối dữ liệu sai, giữ pending

Mã dưới đây tự chứa, sử dụng Java 17, `Map`, `List`, `record`, `BigDecimal` và Stream API cho đối soát. Không kết nối tới HTTP/DB thật: một lookup giả lập tạo 503/429 **theo số lần gọi**, còn sink giả lập có một **idempotency map** để tránh cộng tiền hai lần sau timeout.

Quy trình mỗi delivery:

1. **Normalize và validate** trước khi gọi dịch vụ: lỗi dữ liệu `INVALID_*` bị từ chối ngay, không retry.
2. **So logical event key với các event đã hoàn tất:** cùng payload là `DUPLICATE`, payload mâu thuẫn là `REJECTED/CONFLICT`.
3. **Lookup dimension** trong snapshot hoàn chỉnh: lỗi 503/429 là transient; không có C9 thật sự là data mismatch.
4. Với `PAID`, **ghi effect theo idempotency key** `(tenant,eventId)`. Mô phỏng E5: sink ghi trước rồi ném timeout ở attempt đầu, lần sau trả kết quả thành công mà không cộng lại.
5. Khi hết 3 attempts mà dependency vẫn chưa phục hồi, ghi **PENDING**. Một hệ thật chỉ được commit source progress khi pending đã được giữ bền vững.

### 6.1. Chương trình hoàn chỉnh

Lưu dưới tên `RetryClassificationDemo.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class RetryClassificationDemo {
    static final int MAX_ATTEMPTS = 3;
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record CustomerKey(String tenantId, String customerId) {}
    record EventKey(String tenantId, String eventId) {}
    record Raw(String sourceRef, String tenantId, String eventId,
               String customerId, String status, String amountVnd,
               String eventTime) {}

    record Event(EventKey key, String customerId, String status,
                 BigDecimal amountVnd, Instant eventTime) {}

    record GroupKey(LocalDate businessDay, String tenantId,
                    String segment) implements Comparable<GroupKey> {
        @Override public int compareTo(GroupKey other) {
            int d = businessDay.compareTo(other.businessDay);
            if (d != 0) return d;
            int t = tenantId.compareTo(other.tenantId);
            return t != 0 ? t : segment.compareTo(other.segment);
        }
    }

    record Effect(Event event, GroupKey group) {}
    record Audit(String sourceRef, String decision,
                 String reason, int attempts) {}

    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(Math.addExact(count, other.count),
                             sum.add(other.sum));
        }
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }
    static final class TransientFailure extends RuntimeException {
        TransientFailure(String code) { super(code); }
    }
    static final class OperationalBlocker extends RuntimeException {
        OperationalBlocker(String code) { super(code); }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(
            raw.customerId(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        // Mô hình dữ liệu: VND nguyên không âm.
        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);
        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, id), customer, status, amount, time);
    }

    // Reference snapshot đã hoàn tất theo hợp đồng demo.
    static final class DemoLookup {
        final Map<CustomerKey, String> snapshot = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T2", "C1"), "TRIAL"
        );
        final Map<EventKey, Integer> calls = new HashMap<>();

        String segment(Event event) {
            int call = calls.merge(event.key(), 1, Integer::sum);
            String id = event.key().eventId();
            String tenant = event.key().tenantId();
            if (tenant.equals("T1") && id.equals("E2") && call <= 2) {
                throw new TransientFailure("LOOKUP_503");
            }
            if (tenant.equals("T1") && id.equals("E4") && call == 1) {
                throw new TransientFailure("LOOKUP_429");
            }
            if (tenant.equals("T2") && id.equals("E11")) {
                throw new TransientFailure("LOOKUP_503");
            }

            String segment = snapshot.get(new CustomerKey(
                tenant, event.customerId()));
            if (segment == null) {
                throw new DataProblem(
                    "UNKNOWN_CUSTOMER_COMPLETE_SNAPSHOT");
            }
            return segment;
        }
    }

    // Sink giả lập: một logical effect chỉ được cộng một lần.
    // Trong production, map + phép cộng cần transaction/constraint
    // thực sự ở durable storage; Map RAM không bảo đảm qua crash.
    static final class DemoSink {
        final Map<EventKey, Effect> applied = new HashMap<>();
        final Map<GroupKey, Stats> groups = new TreeMap<>();
        final Map<EventKey, Integer> calls = new HashMap<>();

        void applyIdempotently(Event event, GroupKey group) {
            int call = calls.merge(event.key(), 1, Integer::sum);
            Effect desired = new Effect(event, group);
            Effect previous = applied.putIfAbsent(
                event.key(), desired);
            if (previous == null) {
                groups.merge(group,
                    new Stats(1, event.amountVnd()), Stats::plus);
            } else if (!previous.equals(desired)) {
                throw new OperationalBlocker(
                    "SINK_IDEMPOTENCY_CONFLICT");
            }

            // E5: effect được áp rồi response bị mất (timeout).
            if (event.key().equals(new EventKey("T1", "E5"))
                    && call == 1) {
                throw new TransientFailure(
                    "SINK_TIMEOUT_AFTER_COMMIT");
            }
        }

        long count() {
            return groups.values().stream()
                .mapToLong(Stats::count).sum();
        }
        BigDecimal sum() {
            return groups.values().stream()
                .map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        int callCount() {
            return calls.values().stream().mapToInt(i -> i).sum();
        }
    }

    static final class Processor {
        final DemoLookup lookup = new DemoLookup();
        final DemoSink sink = new DemoSink();
        final Map<EventKey, Event> completed = new LinkedHashMap<>();
        final List<Audit> audit = new ArrayList<>();
        int serviceAttempts = 0;
        int retryTransitions = 0;
        int retryableFailures = 0;

        void consume(Raw raw) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem problem) {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED",
                    problem.getMessage(), 0));
                return; // Không retry input sai hợp đồng.
            }

            Event previous = completed.get(event.key());
            if (previous != null) {
                String decision = previous.equals(event)
                    ? "DUPLICATE" : "REJECTED";
                String reason = previous.equals(event)
                    ? "SAME_EVENT" : "CONFLICTING_EVENT_ID";
                audit.add(new Audit(
                    raw.sourceRef(), decision, reason, 0));
                return;
            }

            for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
                serviceAttempts++;
                try {
                    // Một attempt có thể gọi cả lookup và sink.
                    String segment = lookup.segment(event);
                    if (event.status().equals("CANCELLED")) {
                        completed.put(event.key(), event);
                        audit.add(new Audit(
                            raw.sourceRef(), "EXCLUDED",
                            "CANCELLED_NOT_PAID", attempt));
                        return;
                    }

                    GroupKey group = new GroupKey(
                        event.eventTime().atZone(BUSINESS_ZONE)
                            .toLocalDate(),
                        event.key().tenantId(), segment);
                    sink.applyIdempotently(event, group);
                    completed.put(event.key(), event);
                    audit.add(new Audit(
                        raw.sourceRef(), "INCLUDED",
                        "SINK_EFFECT_CONFIRMED", attempt));
                    return;
                } catch (TransientFailure failure) {
                    retryableFailures++;
                    if (attempt < MAX_ATTEMPTS) {
                        retryTransitions++;
                        // Demo: lập tức thử lại để deterministic.
                        // Production: backoff+jitter, Retry-After,
                        // bounded scheduler và durable pending.
                        continue;
                    }
                    audit.add(new Audit(
                        raw.sourceRef(), "PENDING",
                        "RETRY_BUDGET_EXHAUSTED:"
                            + failure.getMessage(), attempt));
                    return;
                } catch (DataProblem problem) {
                    audit.add(new Audit(
                        raw.sourceRef(), "REJECTED",
                        problem.getMessage(), attempt));
                    return;
                } catch (OperationalBlocker blocker) {
                    audit.add(new Audit(
                        raw.sourceRef(), "BLOCKED",
                        blocker.getMessage(), attempt));
                    return;
                }
            }
        }

        long decisions(String label) {
            return audit.stream()
                .filter(a -> a.decision().equals(label))
                .count();
        }
    }

    static Raw raw(int sequence, String tenant, String eventId,
                   String customer, String status, String amount,
                   String eventTime) {
        return new Raw("source#" + sequence, tenant, eventId,
                       customer, status, amount, eventTime);
    }

    static List<Raw> sample() {
        return List.of(
            raw(1, "T1", "E1", "C1", "PAID", "100",
                "2026-11-29T10:01:00+07:00"),
            raw(2, "T1", "E2", "C2", "PAID", "200",
                "2026-11-29T10:02:00+07:00"),
            raw(3, "T2", "E3", "C1", "PAID", "50",
                "2026-11-29T10:03:00+07:00"),
            raw(4, "T1", "E4", "C1", "PAID", "75",
                "2026-11-29T10:04:00+07:00"),
            raw(5, "T1", "E5", "C2", "PAID", "125",
                "2026-11-29T10:05:00+07:00"),
            raw(6, "T2", "E6", "C1", "PAID", "80",
                "2026-11-29T10:06:00+07:00"),
            raw(7, "T1", "E7", "C1", "PAID", "120",
                "2026-11-29T10:07:00+07:00"),
            raw(8, "T1", "E8", "C1", "PAID", "-10",
                "2026-11-29T10:08:00+07:00"),
            raw(9, "T1", "E9", "C1", "BOGUS", "30",
                "2026-11-29T10:09:00+07:00"),
            raw(10, "T1", "E10", "C9", "PAID", "65",
                "2026-11-29T10:10:00+07:00"),
            raw(11, "T2", "E11", "C1", "PAID", "40",
                "2026-11-29T10:11:00+07:00"),
            raw(12, "T1", "E12", "C2", "CANCELLED", "500",
                "2026-11-29T10:12:00+07:00"),
            // Gửi lại E1 cùng Instant (UTC), status có whitespace.
            raw(13, "T1", "E1", "C1", " paid ", "100",
                "2026-11-29T03:01:00Z"),
            // Cùng event key nhưng payload amount mâu thuẫn.
            raw(14, "T1", "E1", "C1", "PAID", "999",
                "2026-11-29T10:01:00+07:00"),
            raw(15, "T2", "E15", "C1", "PAID", "60",
                "2026-11-29T10:15:00+07:00"),
            raw(16, "T1", "E16", "C1", "PAID", "25",
                "2026-11-28T23:58:00+07:00")
        );
    }

    static void checkGroup(DemoSink sink, String day, String tenant,
                           String segment, long count, String sum) {
        GroupKey key = new GroupKey(
            LocalDate.parse(day), tenant, segment);
        Stats found = sink.groups.get(key);
        if (found == null || found.count() != count
                || found.sum().compareTo(new BigDecimal(sum)) != 0) {
            throw new IllegalStateException("WRONG_GROUP:" + key);
        }
    }

    public static void main(String[] args) {
        List<Raw> source = sample();
        Processor processor = new Processor();
        source.forEach(processor::consume);
        DemoSink sink = processor.sink;

        long included = processor.decisions("INCLUDED");
        long excluded = processor.decisions("EXCLUDED");
        long duplicate = processor.decisions("DUPLICATE");
        long rejected = processor.decisions("REJECTED");
        long pending = processor.decisions("PENDING");
        long blocked = processor.decisions("BLOCKED");

        if (source.size() != 16
                || processor.audit.size() != source.size()
                || included + excluded + duplicate + rejected
                    + pending + blocked != source.size()
                || included != 9 || excluded != 1
                || duplicate != 1 || rejected != 4
                || pending != 1 || blocked != 0
                || processor.completed.size() != 10
                || processor.serviceAttempts != 18
                || processor.retryTransitions != 6
                || processor.retryableFailures != 7
                || sink.applied.size() != 9
                || sink.callCount() != 10
                || sink.groups.size() != 4
                || sink.count() != included
                || sink.sum().compareTo(
                    new BigDecimal("835")) != 0) {
            throw new IllegalStateException(
                "DEMO_RECONCILIATION_FAILED");
        }

        checkGroup(sink, "2026-11-28", "T1", "VIP", 1, "25");
        checkGroup(sink, "2026-11-29", "T1", "NEW", 2, "325");
        checkGroup(sink, "2026-11-29", "T1", "VIP", 3, "295");
        checkGroup(sink, "2026-11-29", "T2", "TRIAL", 3, "190");

        System.out.printf(
            "received=%d included=%d excluded=%d duplicate=%d"
            + " rejected=%d pending=%d blocked=%d%n",
            source.size(), included, excluded, duplicate,
            rejected, pending, blocked);
        System.out.printf(
            "serviceAttempts=%d retryTransitions=%d"
            + " retryableFailures=%d sinkCalls=%d uniqueEffects=%d%n",
            processor.serviceAttempts,
            processor.retryTransitions,
            processor.retryableFailures,
            sink.callCount(), sink.applied.size());
        sink.groups.forEach((key, value) ->
            System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                key.businessDay(), key.tenantId(), key.segment(),
                value.count(), value.sum().toPlainString()));
        System.out.printf("appliedCount=%d appliedSum=%s%n",
            sink.count(), sink.sum().toPlainString());
        System.out.println("RECONCILIATION=PASS");
        System.out.println("FINAL_COMPLETENESS=PENDING_E11");
    }
}
```

### 6.2. Biên dịch và kết quả dự kiến

Thực hành với Java 17:

```text
javac RetryClassificationDemo.java
java RetryClassificationDemo
```

```text
received=16 included=9 excluded=1 duplicate=1 rejected=4 pending=1 blocked=0
serviceAttempts=18 retryTransitions=6 retryableFailures=7 sinkCalls=10 uniqueEffects=9
2026-11-28 | T1 | VIP | count=1 sum=25 VND
2026-11-29 | T1 | NEW | count=2 sum=325 VND
2026-11-29 | T1 | VIP | count=3 sum=295 VND
2026-11-29 | T2 | TRIAL | count=3 sum=190 VND
appliedCount=9 appliedSum=835
RECONCILIATION=PASS
FINAL_COMPLETENESS=PENDING_E11
```

### 6.3. Đọc kết quả đúng nghĩa

- `E2` là một **giao dịch hợp lệ**: lookup 503 hai lần rồi thành công, được áp **một hiệu ứng 200 VND**.
- `E4` có 429 ở lần đầu: sau khi dịch vụ cho phép lại, xử lý thành công **75 VND**, không tạo hai sự kiện.
- `E5` được sink ghi **125 VND** rồi trả timeout mô phỏng. Lần gọi thứ hai thấy **idempotency key và payload trùng**, không tăng sum lần nữa.
- `E8` và `E9` bị từ chối **trước dependency call**; lặp lại cùng input sẽ vẫn vi phạm schema/rule.
- `E10` bị từ chối vì customer không tồn tại trong **snapshot đã chốt**. Nếu snapshot chưa hoàn chỉnh thì quyết định phải khác.
- `E11` thử 3 lần vẫn gặp 503: chương trình chọn **PENDING**, không đổi lỗi kỹ thuật thành `UNKNOWN_CUSTOMER`.
- `E12` hợp lệ nhưng `CANCELLED`, được **EXCLUDED**, không nằm trong 9 giao dịch PAID.
- `E13` là một delivery trùng đã chuẩn hóa; `E14` cùng logical ID nhưng money khác, được cách ly theo **conflict policy**.
- `E16` thuộc ngày **28/11** dù được xử lý sau các event ngày 29; ngày nhóm dùng **event time**, không phải lúc retry.

### 6.4. Giới hạn chủ ý của demo

1. `DemoLookup` dùng **kịch bản lỗi định sẵn**, không phải HTTP client. 429/503 chỉ được **giả lập**, không có header Retry-After thực.
2. Các attempt chạy **ngay lập tức** để bài toán có kết quả xác định. Production phải dùng **backoff+jitter, scheduler có giới hạn**, không copy vòng lặp này như retry policy vận hành.
3. `DemoSink` lưu idempotency và group trong **RAM**; việc thêm hiệu ứng và map dedup chỉ là mô phỏng. Qua crash, cần **transaction hoặc durable unique constraint** và tiến độ nguồn nhất quán.
4. `PENDING` mới nằm trong `List<Audit>` RAM; **không được commit source offset cho E11** như đã hoàn tất trong production. Cần chuyển sang durable pending/inbox hoặc để source giữ record để replay.
5. Phần mềm không thực hiện actual Kafka partition assignment, consumer offset commit, window trigger, distributed checkpoint, DLQ, circuit breaker hoặc service authentication.
6. Demo giả sử nguồn được duyệt **tuần tự**, nên `completed` và `DemoSink` không có thread đồng thời. Muốn xử lý nhiều thread, phải giữ **logical key ownership/atomicity**; `HashMap` thường không thread-safe.
7. `RECONCILIATION=PASS` chỉ chứng minh **16 source deliveries đã được phân loại** và **9 applied effects** khớp golden dataset của lượt chạy; dòng `FINAL_COMPLETENESS=PENDING_E11` nhắc rằng snapshot **chưa thể xem là kết thúc đầy đủ**.

## 7. Giữ đúng tiến độ nguồn khi một record phải chờ

Phân loại lỗi chỉ là **bước đầu**. Một pipeline còn phải xác định được **record đang ở đâu sau khi không xử lý xong** và **khi nào có thể xác nhận nguồn**.

### 7.1. Một partition có offset liên tiếp

Giả sử consumer nhận:

```text
partition p0:
  offset 100: valid, applied
  offset 101: lookup 503, pending
  offset 102: valid, applied
  offset 103: valid, applied
```

Không được commit `nextOffset=104` chỉ vì handler đã chạy đến 103 nếu bản 101 **chỉ nằm trong RAM**, bởi khi crash, source có thể không phát lại 101. Có hai hướng:

**Hướng A — giữ thứ tự nghiêm ngặt:** dừng tiến partition tại 101, retry/backoff có giới hạn, để broker giữ các offset sau trong phạm vi retention. Ưu điểm đơn giản hóa thứ tự và khả năng replay; nhược điểm gây **head-of-line blocking** cho 102–103.

**Hướng B — chuyển sang durable pending:** ghi bền `offset=101`, payload hoặc reference nguồn có thể replay, reason, attempts, deadline và idempotency key vào một kho pending riêng; chỉ khi handoff đó đã commit đúng hợp đồng, consumer mới có thể tiếp tục qua 101 và các offset sau. Khi pending phục hồi, xử lý lại **một hiệu ứng logic**. Ưu điểm tránh chặn toàn partition; nhược điểm phức tạp hóa đối soát, ordering và tính đầy đủ của kết quả.

**Không phải hai hướng luôn hoán đổi được.** Nếu 101 và 102 là hai revision của **cùng order**, xử lý 102 trong khi 101 đang pending có thể phải dựa trên revision/state policy để không ghi lùi hoặc thiếu correction. Nếu 101 có thể tạo giá trị cần cho join downstream, bản 102 cũng có thể cần chờ theo key.

### 7.2. ACK/commit đối với bản bị từ chối

Một bản `amount=-10` bị REJECTED **không nhất thiết phải chặn partition mãi mãi**. Có thể:

```text
validate -> REJECTED
  -> durable quarantine/audit
  -> commit source position
```

Nhưng nếu ghi quarantine lỗi:

```text
validate -> REJECTED (quyết định trong RAM)
  -> quarantine storage 503
  -> KHÔNG commit như đã xử lý lỗi hoàn tất
```

Phần bị lỗi ở bước sau là **dịch vụ quarantine**, không phải bản dữ liệu đột nhiên chuyển từ permanent sang transient. Phải phân loại **lỗi của từng tầng**, không gộp toàn pipeline vào một biến `retryable` duy nhất.

### 7.3. Source–state–sink không tự atomic khi gọi nối tiếp

```text
1. Đọc input
2. Tính state / ghi sink
3. Commit source offset
```

Nếu crash sau bước 2 trước bước 3, cùng input có thể được phát lại. Nếu sink dùng `UPDATE total=total+amount` không idempotent, kết quả tăng hai lần. Đổi thành:

```text
1. Đọc input
2. Commit source offset
3. Ghi sink
```

lại tạo cửa sổ mất dữ liệu khi crash sau 2 trước 3 (**at-most-once risk**). Muốn giữ hiệu ứng đúng một lần phải dùng **transaction phù hợp, idempotent effect với source progress nhất quán**, hoặc một giao thức state/checkpoint được engine hỗ trợ. Không thể giải quyết chỉ bằng đổi thứ tự hai dòng code và mặc định không có crash.

### 7.4. Replay từ DLQ

Nếu một record đã được cách ly/đưa pending bền vững rồi quyết định chạy lại:

- Giữ **logical event key và sourceRef gốc**; thêm `replayRunId/attemptId` riêng, không bịa eventId mới.
- Kiểm tra schema/rule/reference version; có thể cần thay parser hoặc chốt snapshot mới.
- Áp idempotency dựa trên **effect identity**, không dựa trên delivery attempt.
- Nếu record đã từng ghi một phần ở sink, xử lý **ambiguous effect** trước khi replay.
- Nếu sửa được bản dữ liệu bằng quy trình nghiệp vụ, lưu **bản sửa và audit trail** thay vì im lặng ghi đè sự kiện gốc.

DLQ không phải “thùng rác vô hạn”. Nó cần retention, quyền truy cập, phân loại nguyên nhân, khả năng xem/chọn/replay, cảnh báo khi tăng nhanh và kiểm chứng sau xử lý.

## 8. Batch: lỗi một bản ghi không đồng nghĩa hỏng toàn bộ lô

Một batch `[100,150)` có 50 record. Trong đó:

- 47 record hợp lệ, có thể hoàn tất;
- 1 record `INVALID_AMOUNT` cố định;
- 1 record lookup `503` cần retry;
- 1 record ghi sink timeout chưa rõ đã commit hay chưa.

Cách triển khai sai:

```java
for (Raw record : batch) {
    try {
        process(record);
    } catch (Exception exception) {
        retryWholeBatch(batch); // Có thể cộng 47 record lần nữa.
    }
}
```

Một chính sách đúng phải chọn **granularity retry** theo tính nguyên tử của batch:

| Tình huống | Phương án |
| --- | --- |
| Batch là transaction all-or-nothing | Retry toàn batch nếu rollback được xác nhận, cùng idempotency/transaction key |
| Sink có partial success theo từng row | Lưu kết quả row đã commit và retry chỉ phần chưa xong, hoặc idempotent upsert toàn bộ |
| Một record sai schema | Cách ly record có sourceRef, tiếp tục phần khác nếu hợp đồng cho phép |
| Lookup 503 của một nhóm record | Giữ pending per record/key; hạn chế chặn toàn batch nếu được phép |
| Batch không cho phép partial outcome | Dừng/rollback toàn batch với dấu vết rõ ràng |
| Ghi partial aggregate trước crash | Đánh dấu attempt, chỉ merge **logical partial** một lần |

**Một batch chưa được định nghĩa là transaction** chỉ vì API trả về một danh sách kết quả. Một JDBC batch chẳng hạn có thể có tình huống thực thi một phần tùy cơ chế transaction/driver/database, nên cần xác minh commit status theo ứng dụng cụ thể.

### 8.1. Partial aggregation và retry

Trong xử lý dữ liệu, batch A có `(count=3,sum=150)` cho nhóm T1/VIP, batch B có `(count=2,sum=200)`. Tổng đúng là `(count=5,sum=350)`. Nếu batch B bị gửi hai lần sau timeout, cộng partial hai lần cho ra `(count=7,sum=550)`.

Một partial nên có:

```text
partialId = (sourceSnapshot, partition, startOffset, endOffset,
             metricVersion, groupKey)
attemptId = ID của lần chạy hiện tại

source coverage: [startOffset,endOffset)
commitStatus: STAGED | COMMITTED | ABORTED
```

Chỉ **một phiên bản logical partial** được công bố cho mỗi phạm vi/metric khi phạm vi đó thực sự hoàn chỉnh. Nếu được chạy lại với rule version mới, phải xuất **version mới** hoặc rebuild có kiểm soát; không cộng kết quả của hai phiên bản định nghĩa khác nhau.

### 8.2. Vấn đề khi hết retry budget ở batch

Nếu 49/50 record đã hoàn tất, bản thứ 50 còn pending, không được gọi batch đã **đối soát đầy đủ**. Có thể:

- Công bố một bản **PRELIMINARY** hoặc `partial` với `pendingCount=1`;
- Giữ output chưa final đến khi pending được giải quyết;
- Tách pending thành hợp đồng bù/changelog, nhưng downstream phải chấp nhận **versioned correction**;
- Đánh dấu `INCOMPLETE` và cảnh báo nếu vượt deadline.

Chọn phương án phụ thuộc nghiệp vụ. Báo cáo tài chính yêu cầu “đầy đủ đến offset n” không thể bỏ âm thầm bản pending trong khi vẫn đánh dấu snapshot final.

## 9. Streaming: retry, backpressure và dữ liệu đến muộn

Trong streaming, nguồn có thể phát liên tục, nên một lỗi tạm thời không chỉ ảnh hưởng một bản ghi mà có thể gây **backlog**.

### 9.1. Lỗi tạm thời kéo dài thành quá tải

Giả sử:

```text
sourceOffered = 12.000 records/s
processor/sink lúc bình thường = 15.000 records/s
sink khi 503 liên tục = 0 records/s
```

Nếu sink dừng 30 giây, có thể tích lũy tới **360.000 records chưa hoàn tất** khi nguồn tiếp tục phát. **Không** để mỗi record retry liên tục trong một thread: cần bounded queue, giảm admission/poll, durable backlog và retry budget theo tổng tài nguyên.

Khi sink phục hồi, cần:

- Xác định tốc độ catch-up thực: `capacity - newArrivalRate`;
- Điều tiết replay để không làm sink tiếp tục quá tải;
- Theo dõi `oldestUnprocessedAge` và nguy cơ hết broker retention;
- Chốt source progress sau khi hiệu ứng hoặc durable handoff đạt điều kiện an toàn;
- Phân biệt retry do lỗi với redelivery do consumer restart;
- Kiểm tra completeness sau khi backlog giảm về mức bình thường.

### 9.2. Event time không đổi vì retry chậm

Event `E4` có `eventTime=10:07`, đến processor lúc 10:07 nhưng lookup 503 đến 10:18 mới phục hồi. Nếu số liệu định nghĩa theo event time, E4 vẫn thuộc các cửa sổ:

```text
W=10 phút; S=5 phút
[10:00,10:10)
[10:05,10:15)
```

Không chuyển sang window 10:15–10:25 chỉ vì **processing time** là 10:18. Cửa sổ cũ có thể đã được phát, do đó cần **watermark/allowed lateness, upsert/retraction hoặc backfill** theo hợp đồng. Watermark phản ánh tiến độ event time theo giả định engine; không phải bằng chứng mọi event cũ đều đã đến.

### 9.3. Một event pending có thể ảnh hưởng nhiều cửa sổ

Nếu event chưa được xử lý và thuộc **hai cửa sổ chồng lấn**, trạng thái source có **1 pending logical event**, nhưng aggregate có thể thiếu **2 window memberships**. Phép đối soát phải tính:

```text
uniqueIncludedEvents
validWindowMemberships
expectedContributionsPerWindow
appliedContributionsPerWindow
lateOrPendingContributions
```

Đừng áp `sum(window.count)=uniqueIncludedEvents` khi sliding windows có overlap. Nếu correction sửa event time từ 10:07 sang 10:16, phải **rút** đóng góp khỏi cửa sổ cũ và **thêm** vào các cửa sổ mới; retry không thể chỉ cộng amount lần nữa.

### 9.4. Watermark và nguồn partition chậm

Một partition p0 có watermark 10:25, partition p1 đang backlog với watermark 10:05. Nếu engine tổng hợp cả hai, không được tự kết luận mọi cửa sổ trước 10:20 đều final chỉ từ p0. Có thể cần idle-partition handling và luật phối hợp watermark chính xác của framework.

Nếu p1 bị chậm vì dependency 503, việc tăng số threads của p0 không giải quyết event time lag chung. Nên đo **backlog/lag từng partition, lỗi theo dependency, state bytes và watermark lag**, rồi đưa ra chính sách pause/retry/backfill phù hợp.

## 10. Xử lý phân tán: ownership, poison record và lỗi một phần

### 10.1. Partition độc lập và thứ tự theo khóa

Trong cluster, lỗi lookup của bản ghi trên partition p2 không nhất thiết làm toàn bộ p0/p1 dừng. Nhưng nếu chuỗi sự kiện cùng `(tenantId,orderId)` nằm trên p2, chuyển một revision sang worker khác để “vượt qua” bản lỗi có thể phá **thứ tự revision**.

Những lựa chọn:

| Đơn vị đang lỗi | Điều phối phù hợp |
| --- | --- |
| Stateless parse một record | Cách ly record lỗi, các record khác tiếp tục nếu không có quan hệ thứ tự |
| Lookup của một customer key | Pending theo key, có thể giữ các fact cùng key khi join chưa đầy đủ |
| Latest order revision | Giữ ownership theo `(tenantId,orderId)`, giải quyết gap/revision |
| Hot group key aggregation | Partial/salting khi phép toán merge được, không salt order state tùy tiện |
| Sink database lỗi toàn vùng | Giảm toàn pipeline admission, backoff và durable backlog |
| Một source partition bị poison record | Quarantine bền và tiến offset có audit, hoặc dừng partition theo contract |

### 10.2. Một bản ghi gây lỗi không thể retry mãi

**Poison pill** là một record khiến cùng bước xử lý liên tục thất bại, ví dụ parser không chịu được schema mới hoặc một payload gây exception tất định. Nếu runtime cứ redeliver vô hạn trước một cursor, toàn partition có thể **không tiến được**.

Quy trình khắc phục:

1. Xác định đây là **data-contract violation** hay **bug/configuration**.
2. Nếu data sai thật, ghi **durable quarantine** với sourceRef và reason, rồi tiến source theo chính sách.
3. Nếu bug/code không tương thích, **dừng xử lý hoặc đưa pending để deploy bản sửa**; không tự gọi mọi record là dữ liệu xấu.
4. Nếu message không thể đọc được vì format/version, lưu raw bytes/manifest ở nơi có quyền phù hợp để có thể replay sau khi nâng parser.
5. Chỉ tăng offset sau khi quyết định lỗi và khả năng phục hồi đã có **dấu vết bền vững**.

**Không phải mọi bản ghi gây lỗi nhiều lần đều là poison pill vĩnh viễn.** Một dịch vụ trả 503 100 lần cho cùng record vẫn có thể phục hồi sau khi sửa hệ thống; đó là sự cố hạ tầng kéo dài, không chứng minh payload sai.

### 10.3. Rebalance và phép thử lại có thể bị chạy song song

Giả sử worker A đang xử lý E5 và timeout ở sink; consumer group rebalance đưa partition sang worker B, B phát lại E5. Trong một khoảng giao thời:

- A có thể vẫn đang retry ghi;
- B có thể bắt đầu xử lý lại;
- Hai worker có thể thấy những phiên bản state khác nhau;
- Nếu sink chỉ dùng phép cộng không idempotent, doanh thu có thể tăng **hai lần**.

Cần:

- **Fencing token/owner epoch** hoặc cơ chế runtime ngăn owner cũ commit;
- **Idempotent effect key** ổn định qua rebalance/restart;
- **State checkpoint** tương ứng source positions;
- **Logical partial ID** khác attempt ID;
- **Monitoring** stale ownership, duplicate effect attempts và reconciliation mismatch.

Không thể đảm bảo exactly-once effect chỉ bằng cách tăng số worker hoặc sử dụng `ConcurrentHashMap` tại một JVM.

### 10.4. Lỗi toàn hệ không nên biến thành hàng triệu lỗi dữ liệu

Khi credential database sai, secret hết hạn, schema registry bị lỗi hoặc network toàn vùng mất kết nối, có thể thấy hàng triệu events “không xử lý được”. Nếu mọi record đều bị ghi `REJECTED`, pipeline sẽ mất khả năng phục hồi tự động sau khi config được sửa.

Phải có **phân loại cấp dependency/system**, dừng/circuit-breaker, giữ/replay nguồn và cảnh báo theo **incident**, thay vì tăng số bản ghi bị loại vì “data quality”. Sau sửa cấu hình, cần đối soát phạm vi backlog đã xử lý và hiệu ứng đã ghi.

## 11. Đối soát trạng thái lỗi và hiệu ứng thực tế

Trong ví dụ Java:

```text
sourceDeliveries
  = included + excluded + duplicate + rejected + pending + blocked

16 = 9 + 1 + 1 + 4 + 1 + 0

completedUnique = included + excluded = 10
appliedSinkUnique = included = 9
sum(group.count) = appliedSinkUnique = 9
sum(group.sum) = 835 VND
```

**Đây là đối soát lượt chạy, không phải chứng minh nguồn đã hoàn tất**: E11 vẫn pending. Bản ghi đã chuyển pending bền và được xác nhận sau này phải có một **run/version ID mới**, nhưng **không tạo business event ID mới**.

### 11.1. Vì sao so tổng toàn hệ là chưa đủ?

Một giao dịch 100 VND có thể bị mất ở nhóm T1/VIP và một giao dịch 100 VND khác bị cộng thừa vào nhóm T2/TRIAL: tổng toàn hệ vẫn bằng nhau nhưng hai nhóm sai.

Nên so:

```text
sourceSnapshot / sourcePartitionOffsetVector
schemaVersion / filterRuleVersion / joinReferenceSnapshot
businessTimezone / windowConfig
pendingLedgerVersion / quarantineVersion
sourceEffectId / sinkOutputVersion
latestEntityState / groupCount / groupSum
```

Với một tập nguồn đã chốt và **không còn pending**, có thể chạy full recompute độc lập và so **hợp mọi GroupKey, count, sum, logical event identity**, không chỉ một con số toàn cục. Với pending còn tồn tại, phải phân biệt `PRELIMINARY` với `FINAL`.

### 11.2. Các phương trình không được áp sai phạm vi

- `received=accepted+duplicate+rejected` **không đầy đủ** nếu còn `PENDING/BLOCKED`.
- `accepted=paid+excluded` chỉ đúng nếu “accepted” là tập logical events đã quyết định xong theo định nghĩa này.
- `sum(group.count)=included` đúng trong ví dụ **không có join fanout hoặc window overlap**; với sliding window cần dùng **membership count**.
- `sink.writeCalls=appliedEvents` thường **sai** khi có retry: E5 tạo **hai calls**, nhưng một effect.
- `retryAttempts=sourceDeliveries` thường **sai**: một delivery có thể đi qua nhiều attempt hoặc bị từ chối trước khi gọi dependency.
- `checkpointNextOffset=processedCount` thường **sai** nếu có nhiều partition, gaps, pending hoặc nguồn retry.

### 11.3. Đảm bảo tính đầy đủ của tuyến lỗi

Mỗi quyết định `REJECTED` phải có dữ liệu đủ để truy vết và quyết định replay. Nếu quarantine/audit bị lỗi, đó là bản ghi đang **PENDING/UNCOMMITTED**, không phải “từ chối đã hoàn tất”. Nếu một record đã gửi sang DLQ, cần giữ identity gốc để không ghi một business effect mới khi replay.

Nên tách dashboard:

```text
INPUT HEALTH:
  received, accepted unique, duplicate, rejected
  pending, blocked, oldest pending age

RETRY HEALTH:
  attempts, retries, exhausted budget, success-after-retry
  429/503, retry-after, circuit state, dependency latency

SINK HEALTH:
  unique committed effects, ambiguous outcomes
  idempotent no-op, commit failures, retries

COMPLETENESS:
  input snapshot/offset vector, output version
  pending contribution count/sum
  reconciliation diff by group and event key
```

## 12. Quan sát lỗi: đo khả năng phục hồi thay vì chỉ đếm exception

Một dashboard chỉ có `exceptions_total` không trả lời được “pipeline có đang mất dữ liệu không?”, “retry có giúp được không?” hay “khi sink phục hồi có bắt kịp nguồn không?”.

| Metric | Mục đích | Dấu hiệu bất thường |
| --- | --- | --- |
| `data_rejected_by_code` | Các lỗi hợp đồng dữ liệu đã được phân loại | Tăng đột biến sau schema change |
| `transient_failure_by_dependency` | Lỗi kỹ thuật theo lookup, broker, sink | 503/timeout tập trung một dependency |
| `retry_attempts_total` | Tổng lần thử, gồm các lần lặp | Nhiều attempt nhưng ít success |
| `success_after_retry_total` | Retry mang lại kết quả hữu ích | Giảm mạnh dù tải nguồn không đổi |
| `retry_budget_exhausted_total` | Bản ghi phải chuyển pending/escalation | Pending già đi, không có recovery |
| `pending_records/bytes` | Khối lượng chưa giải quyết | Tăng không giới hạn, vượt capacity |
| `oldest_pending_age` | Bản pending lâu nhất chưa được xử lý | Nguy cơ vượt SLO, retention, lateness |
| `quarantine_write_failures` | Quyết định REJECTED chưa có dấu vết bền | Không thể commit source an toàn |
| `idempotency_noop_count` | Retry hợp lệ của effect đã áp trước đó | Tăng sau sink timeout |
| `ambiguous_commit_outcome_count` | Chưa biết write lần trước thành công chưa | Có nguy cơ double effect nếu retry bừa |
| `sink_committed_effects` | Số logical effects được ghi bền | Không khớp số hoàn tất |
| `source_lag_per_partition` | Backlog sau retry/pause | Partition bị poison hoặc service outage |
| `retry_queue_depth/bytes` | Tài nguyên dành cho retry | Retry chiếm hết ngân sách input mới |
| `checkpoint_age/failures` | Khả năng khôi phục chính xác | Replay nhiều, commit không tiến |
| `watermark_lag` và `late_records` | Độ trễ event time do backlog | Window bị chốt muộn hoặc cần backfill |
| `reconciliation_diff_by_group` | Kết quả nghiệp vụ sai từng nhóm | Mất, nhân đôi, join fanout hoặc sửa thời gian |

### 12.1. Cần tách error rate khỏi data quality rate

Nếu một đợt database 503 kéo dài 2 phút khiến 200.000 records không ghi được, việc báo “200.000 dữ liệu lỗi” là **chẩn đoán sai**. Metric nên chỉ ra:

```text
Incident: SINK_UNAVAILABLE, affectedRecords=200000
Data quality errors: không nhất thiết tăng
Recovery: đang pending/replay sau khi sink phục hồi
```

Ngược lại, nếu một bản release thay đổi parser khiến nhiều giá trị trạng thái hợp lệ trước đây bị từ chối, **data_rejected_by_code** có thể tăng mạnh; đây có thể là **lỗi tương thích phần mềm/schema**, không hẳn nguồn bỗng phát dữ liệu sai. Phải đối chiếu `schemaVersion` và `ruleVersion` trước khi kết luận.

### 12.2. Cảnh báo theo nguyên nhân và mức độ ảnh hưởng

Nên tránh alert một triệu lần cho một triệu record cùng vấp 503. Một thiết kế tốt có:

- Cảnh báo **dependency incident** ở mức dịch vụ, kèm số partition/tenant và backlog bị ảnh hưởng;
- Cảnh báo **data contract** theo reason code, source và schema version;
- Cảnh báo **pending vượt hạn**, nguy cơ retention, độ trễ cửa sổ và số tiền chưa quyết toán;
- Cảnh báo **idempotency conflict**, vì cùng logical event key nhưng payload/hiệu ứng khác có thể chỉ ra lỗi nguồn hoặc data corruption;
- Cảnh báo **completeness mismatch** khi kết quả đã được công bố FINAL mà đối soát còn thiếu hoặc thừa.

## 13. Ma trận kiểm thử lỗi và phục hồi

Một hệ thống chỉ chạy happy path chưa chứng minh retry đúng. Cần **tiêm lỗi ở từng ranh giới** và quan sát cả số attempt, trạng thái record, source progress và hiệu ứng thực tế.

| Kịch bản | Kỳ vọng | Bất biến cần kiểm |
| --- | --- | --- |
| Amount âm | REJECTED ngay, không lookup/sink retry | Một audit record, không tăng tiền |
| Status ngoài enum | REJECTED trước dependency call | Không đốt retry budget |
| Timestamp sai offset | REJECTED có `INVALID_EVENT_TIME` | Không dùng processing time để thay thế |
| Customer không có trong snapshot đã chốt | REJECTED/UNKNOWN_CUSTOMER đúng policy | Không retry vô hạn cùng snapshot |
| Customer chưa có vì dimension chưa tải xong | PENDING theo key/snapshot | Không đánh đồng với không tồn tại |
| Lookup 503 hai lần rồi success | Retry giới hạn và áp đúng một effect | Attempts=3, effectCount=1 |
| Lookup 429 và Retry-After hợp lệ | Giảm tốc, thử lại sau thời hạn phù hợp | Không gây retry storm |
| Lookup 503 liên tục hết budget | PENDING/ESCALATED, không REJECTED | Pending được giữ/replay bền |
| Token/ACL sai | BLOCKED_CONFIG và báo vận hành | Không biến toàn bộ event thành dữ liệu xấu |
| HTTP response timeout sau sink commit | Kiểm tra idempotency và retry an toàn | Một logical effect |
| Sink chưa commit và timeout | Retry một effect key ổn định | Cuối cùng áp một lần hoặc pending có dấu vết |
| Sink commit xong, worker crash trước offset commit | Replay được xử lý idempotent | Không cộng tiền hai lần |
| Quarantine storage 503 | Không commit như đã cách ly thành công | Raw/sourceRef còn phục hồi được |
| Batch có 49 valid + 1 invalid | Partial success/rollback theo contract | Đối soát đủ 50 decisions |
| Batch partial success và retry toàn batch | Transaction hoặc idempotency bảo vệ từng effect | Không nhân các row đã commit |
| Hai revision cùng order đến lệch | Quy tắc revision/stale/conflict đúng | Latest entity state chính xác |
| Một partition có poison message | Cách ly bền hoặc dừng đúng policy | Không bỏ offset im lặng |
| Rebalance giữa retry sink | Owner epoch/fencing và idempotent write | Không có hai writer áp trùng |
| Dependency quá tải toàn vùng | Backoff, circuit breaker, durable backlog | Bounded in-flight/bytes |
| Event đến muộn sau window đã phát | Upsert/retraction/backfill theo policy | Cùng event-time membership |
| Retry DLQ sau sửa schema | Giữ original ID và audit replay | Không phát sinh business event giả |

### 13.1. Test “không xử lý lỗi dữ liệu như transient”

Với bản `amount=-10`:

```text
normalizeAttempts = 1
lookupCalls = 0
sinkCalls = 0
decision = REJECTED/INVALID_AMOUNT
```

Nếu hệ lặp nó 10.000 lần rồi cuối cùng vẫn REJECTED, retry policy đã **làm lãng phí tài nguyên** và có thể chặn các bản hợp lệ. Cách sửa là phân loại tại stage parse/validation trước khi tạo task retry.

### 13.2. Test “không xử lý lỗi hạ tầng như dữ liệu xấu”

Với lookup `503`:

```text
Input E11 vẫn đúng schema.
Snapshot dimension chứa customer của E11.
Lookup trả 503 trong mọi attempt của đợt hiện tại.

expectedDecision = PENDING
not REJECTED/UNKNOWN_CUSTOMER
```

Nếu một hệ báo `UNKNOWN_CUSTOMER` trong khi không thể truy vấn reference, nó có thể chốt sai và làm mất một record hợp lệ. Kết quả test phải bao gồm **nơi giữ pending** và điều kiện source offset tiến.

### 13.3. Test timeout sau commit

Giả lập hai pha:

```text
Attempt 1:
    sink.commit(effectId=E5, amount=125)
    response bị mất -> client thấy TIMEOUT

Attempt 2:
    sink.apply(effectId=E5, amount=125)
    thấy effectId đã commit -> NO-OP/SUCCESS

expected:
    sinkCalls=2
    uniqueEffectCount=1
    sumAdded=125
```

Chạy thêm biến thể **cùng effectId nhưng amount=999**: sink phải có **conflict policy**, không tự coi payload khác là cùng hiệu ứng hợp lệ để bỏ qua hoặc ghi đè bừa. Có thể cần tạm dừng và điều tra nguồn.

### 13.4. Test backpressure và retention

Giữ sink lỗi 60 giây trong khi nguồn phát 10.000 event/s:

- Xác nhận **không có queue RAM nào tăng vô hạn**;
- Nguồn giảm tốc hoặc backlog được giữ trong broker/inbox theo contract;
- `retryAttempts` không tăng thành một vòng lặp CPU nóng;
- Có cảnh báo `oldestPendingAge` và khoảng cách tới retention;
- Sau hồi phục, backlog giảm với tốc độ phù hợp công suất dư;
- Đối soát mọi logical effect theo cùng source snapshot/offset cutoff.

Nếu không thể giữ backlog đủ lâu, phải có **sự lựa chọn có công bố và xử lý hậu quả**. Không được vừa chấp nhận dữ liệu tài chính “không mất”, vừa để source retention hết hạn và xóa record trước khi sink hoàn tất.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| `catch(Exception) -> retry` | Lỗi dữ liệu, code bug cũng bị retry | Phân loại theo stage, exception/code/contract |
| `catch(Exception) -> REJECTED` | Lỗi mạng/config thành dữ liệu xấu | Tách TRANSIENT/CONFIG/AMBIGUOUS |
| Coi 503 là khách hàng không tồn tại | Mất giao dịch hợp lệ | Phân biệt dependency unavailable và stable absence |
| Coi mọi 404 luôn permanent | Sai với eventual consistency hoặc resource tạm chưa đồng bộ | Kiểm tra API/snapshot contract |
| Retry 429 ngay lập tức | Tăng tải và bị throttle lâu hơn | Respect Retry-After, backoff+jitter |
| Retry vô hạn một poison record | Chặn partition và tăng backlog | Quarantine bền hoặc stop/hotfix |
| Hết budget thì đổi thành INVALID_DATA | Mất trạng thái lỗi thật | PENDING/ESCALATED, có sourceRef |
| Retry `UPDATE total=total+amount` sau timeout | Double count nếu lần đầu đã commit | Idempotency/transaction/versioned upsert |
| Dùng delivery attempt ID làm logical event ID | Retry có ID khác vẫn cộng thêm tiền | Stable business event key |
| ACK khi pending chỉ nằm trong RAM | Crash làm mất event | Durable pending handoff hoặc giữ source uncommitted |
| ACK khi quarantine chưa ghi bền | Không còn lý do/bản gốc để truy vết | Chỉ commit sau durable quarantine |
| Mọi lỗi cùng một retry queue | Một dependency chết chặn cả pipeline | Bulkhead, key/partition budgets |
| Dùng queue unbounded để tránh drop | OOM khi lỗi kéo dài | Bounded records/bytes, source backpressure |
| Retry quá nhanh sau service phục hồi | Gây retry storm lần nữa | Jitter, circuit breaker, rate control |
| Thấy ít duplicate thì coi đúng | Có thể thiếu/pending hiệu ứng | Source-to-sink reconciliation |
| Chỉ so sum toàn cục | Các nhóm lệch bù trừ nhau | So union GroupKey, count/sum |
| Dùng processing time cho event retry muộn | Sai window nghiệp vụ | Event time, lateness, correction |
| Cộng partial đã fail và partial retry | Nhân đôi aggregate | Logical partial ID + commit status |
| Nâng số threads để sửa lỗi 503 | Có thể ép dependency tải nặng hơn | Điều tiết, backoff, phục hồi dependency |
| Gọi `RECONCILIATION=PASS` khi còn pending mà không ghi chú | Người dùng tưởng snapshot final | Công bố `PRELIMINARY/PENDING` rõ ràng |

## 15. Bài tập vận dụng

**Bài 1 — Phân loại.** Hãy phân loại những tình huống: (a) `amount=-10`, (b) lookup 503, (c) token hết hạn khiến API trả 401, (d) sink timeout sau khi ghi, (e) record có eventTime sai cú pháp. Với mỗi trường hợp, chọn retry/reject/pending/block/kiểm tra commit và giải thích.

**Bài 2 — Retry budget.** `maxAttempts=3`, một event lookup trả 503 ở cả ba lần. Event nên được đánh dấu `INVALID_DATA` hay `PENDING`? Nếu consumer vẫn muốn commit vượt offset của event đó, điều kiện bền vững nào bắt buộc phải có?

**Bài 3 — HTTP 404.** Một payment tham chiếu customer C99 nhưng lookup trả 404. Cùng mã 404 có thể dẫn đến hai quyết định khác nhau trong trường hợp nào? Hãy dựa trên tính đầy đủ của reference snapshot và chính sách eventual consistency.

**Bài 4 — Timeout sau commit.** Lệnh ghi `T1/E5=125 VND` đã thực sự commit, response bị mất. Ứng dụng thử lại hai lần nữa. Nếu chỉ dùng `UPDATE sum=sum+125`, tổng có thể tăng bao nhiêu? Hãy nêu khóa và giao thức tránh nhân đôi.

**Bài 5 — Java demo.** Với 16 delivery của bài, xác định `INCLUDED`, `EXCLUDED`, `DUPLICATE`, `REJECTED`, `PENDING`. Vì sao số `serviceAttempts=18` lớn hơn số delivery, còn `uniqueSinkEffects=9` nhỏ hơn `sinkCalls=10`?

**Bài 6 — 429.** Service trả 429 kèm Retry-After 2 giây, trong khi 1.000 worker cùng bị throttle. Nếu tất cả worker thử lại ngay, điều gì xảy ra? Nêu cách dùng jitter, retry budget, quota và circuit breaker.

**Bài 7 — Poison record.** Một message gây lỗi parse tất định và consumer liên tục được redeliver nó. Hai cách giải quyết là gì nếu lỗi là payload xấu thật và nếu lỗi là bug parser sau triển khai schema mới?

**Bài 8 — Offset theo partition.** Partition p0 có offsets 100,101,102; bản 101 bị lookup 503, bản 102 xử lý được. Vì sao commit nextOffset=103 có thể nguy hiểm? So sánh dừng partition tại 101 với chuyển 101 sang durable pending.

**Bài 9 — Batch partial.** Batch A tạo partial `(count=3,sum=150)`, batch B `(count=2,sum=200)`. Sau timeout, B được gửi lại và cả hai bản B đều được merge. Count/sum sai ra sao? Cần `partialId` và trạng thái commit thế nào?

**Bài 10 — Đối soát pending.** Một snapshot có 100 records; handler quyết định 90 INCLUDED, 5 EXCLUDED, 2 REJECTED, 1 DUPLICATE và 2 PENDING. Có được ghi `FINAL_COMPLETE` không? Nếu doanh thu pending có thể là 300 VND thì báo cáo nên nêu gì?

**Bài 11 — Event time và retry.** E4 có eventTime 10:07; lookup chỉ phục hồi lúc 10:18. Với sliding window dài 10 phút trượt 5 phút, E4 thuộc các cửa sổ nào? Cần làm gì nếu window đã phát và state đã cleanup?

**Bài 12 — Revision.** Order O1 có rev1 PAID 100, rev2 PAID 150, rev3 CANCELLED. Nếu rev2 đang pending nhưng rev3 đã tới, cách chia theo eventId và xử lý song song tùy ý có rủi ro gì? Hãy đề xuất keyed state/revision policy.

**Bài 13 — Load test.** Sink bị lỗi trong 30 giây, nguồn gửi 12.000 records/s. Ước lượng số record backlog nếu không làm rơi và sink không xử lý gì. Tại sao queue RAM 10.000 record không đủ nếu không có durable source/backpressure?

**Bài 14 — Quarantine lỗi.** Bản amount âm được xác định là REJECTED, nhưng lúc ghi quarantine thì storage 503. Có được commit source offset không? Lỗi nào cần retry và vì sao?

**Bài 15 — Thiết kế test.** Hãy chọn năm điểm tiêm lỗi để phân biệt: retry data bug, transient recoverable, ambiguous commit, pending loss và replay double count. Nêu ít nhất hai bất biến phải kiểm cho từng nhóm.

**Bài 16 — Chọn chính sách theo nghiệp vụ.** Một luồng telemetry được phép sampling, còn luồng thanh toán không được mất event. Cả hai gặp sink 503. Có nhất thiết cùng một hành vi retry/queue/DLQ không? Giải thích dựa trên tính đầy đủ, retention và loss budget.

### Gợi ý đối chiếu

1. (a) và (e) là lỗi dữ liệu không sửa bằng retry cùng payload; (b) transient; (c) operational/config cần refresh/sửa quyền trước retry; (d) ambiguous, cần kiểm tra effect/idempotency.
2. **PENDING/ESCALATED**, không phải INVALID_DATA; muốn commit vượt phải có durable pending handoff và khả năng replay.
3. Snapshot chưa hoàn chỉnh thì có thể pending; snapshot hoàn chỉnh với hợp đồng key bắt buộc thì có thể REJECTED.
4. Nếu áp ba lần không idempotent, tăng **375 VND** thay vì 125; effect key ổn định với transaction/unique constraint/version.
5. **9 INCLUDED, 1 EXCLUDED, 1 DUPLICATE, 4 REJECTED, 1 PENDING**; retries làm attempts nhiều hơn deliveries, E5 ghi một effect qua hai sink calls.
6. Retry storm khiến service tiếp tục quá tải; tôn trọng Retry-After, jitter và giới hạn concurrency/rate.
7. Payload sai: quarantine bền rồi tiến offset theo policy; bug parser: dừng/giữ/replay sau hotfix, không gắn data invalid bừa.
8. Nếu 101 chỉ pending trong RAM, commit tới 103 rồi crash làm mất 101; dừng partition hoặc durable handoff.
9. Kết quả đúng `count=5,sum=350`, sai nếu merge B hai lần thành `count=7,sum=550`; chỉ một committed logical partial được tính.
10. **Chưa**, còn 2 pending; báo cáo trạng thái PRELIMINARY và nêu số/tiền pending, không tự cộng vào sum đã commit.
11. `[10:00,10:10)` và `[10:05,10:15)`; event-time window, late correction/backfill nếu đã cleanup.
12. Cần route theo `(tenantId,orderId)` và revision-state để không áp lùi, rút/cộng đúng, xử lý gap/pending.
13. Có thể phát sinh **360.000 records backlog**; phải giữ ở durable broker/inbox hoặc điều tiết nguồn, không đặt tất cả vào RAM.
14. **Không** xem quarantine đã hoàn tất; retry lỗi hạ tầng của quarantine, giữ source record để replay.
15. Crash trước/sau sink commit, 503→success, permanent bad payload, crash sau pending RAM, rebalance sau write; kiểm uniqueness và completeness theo source/commit/GroupKey.
16. Telemetry best-effort có thể drop có metric và loss budget, thanh toán cần durability, retry an toàn, idempotency, reconcile và đủ retention.

## 16. Checklist trước khi đưa retry policy vào vận hành

| Câu hỏi | Điều cần được trả lời |
| --- | --- |
| **Định nghĩa lỗi** | Có error taxonomy theo stage, dữ liệu, hạ tầng, config, ambiguous commit? |
| **Phạm vi retry** | Retry record, batch, logical effect hay toàn task? |
| **Idempotency** | Retry một sink call đã commit có tạo hiệu ứng mới không? |
| **Ngân sách** | Max attempts, elapsed time, bytes, concurrency, retry age được giới hạn? |
| **Backoff** | Có jitter/Retry-After và không gây retry storm? |
| **Giữ dữ liệu** | Pending, DLQ và quarantine có thật sự bền qua crash? |
| **Checkpoint** | Source progress không vượt trạng thái chưa được giữ an toàn? |
| **Reference** | Phân biệt chưa có vì snapshot chậm với thật sự không khớp? |
| **Schema/config** | Không biến code bug, token và ACL thành data REJECTED? |
| **State/key** | Giữ identity, revision, ordering và owner khi retry/rebalance? |
| **Window** | Event time, lateness và correction/backfill được định nghĩa? |
| **Metrics** | Tách deliveries, attempts, retries, pending, committed effects? |
| **Đối soát** | So cùng source snapshot/offset vector, version và các GroupKey? |
| **Recovery** | Có runbook điều tra, replay, giới hạn retention, tiêu chí FINAL? |

### Ghi nhớ

- **Lỗi tạm thời** là điều kiện có thể phục hồi; **lỗi không thể sửa bằng thử lại nguyên trạng** là bản ghi/điều kiện chắc chắn không đổi kết quả nếu cứ lặp. Hết retry budget **không biến lỗi mạng thành lỗi dữ liệu**.
- **Phân loại theo stage và hợp đồng**: parse/validation sai → REJECTED có audit; dependency 503/429 → retry có giới hạn hoặc PENDING; config/ACL → BLOCKED; sink timeout sau ghi → xử lý **ambiguous outcome** bằng idempotency.
- **Retry không đủ để giữ tính đúng** nếu ACK, checkpoint, state và sink chưa được phối hợp. Một record pending chỉ trong RAM không thể được coi là đã xử lý xong khi commit source progress.
- Với **batch, streaming và xử lý phân tán**, cần ngăn retry storm, poison record, hot partition và nhân partial sau crash/rebalance; đồng thời giữ event time, late-event policy, revision state và retraction đúng.
- **Đối soát phải tính cả PENDING và BLOCKED**, tách **số lần thử** khỏi **số hiệu ứng đã commit**, so đầy đủ logical identity và count/sum theo từng nhóm. Khi còn pending, không công bố kết quả là **FINAL đầy đủ** nếu hợp đồng yêu cầu tất cả dữ liệu.
