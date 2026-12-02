# Phối hợp xác nhận đầu vào với ghi đầu ra

> **Bảo đảm kết quả · DATA_PROCESSING** — Trong pipeline xử lý dữ liệu, đọc được một bản ghi **không đồng nghĩa** đã xử lý xong bản ghi đó. Nếu consumer xác nhận đầu vào (*ACK/commit source progress*) trước khi kết quả được ghi bền vững, sự cố có thể làm **mất đóng góp**. Nếu ghi kết quả trước rồi ACK, sự cố giữa hai thao tác có thể khiến nguồn **phát lại** và sink **cộng hai lần**. Vì vậy bảo đảm kết quả đòi hỏi thiết kế nhất quán giữa **nguồn, xử lý, trạng thái và đầu ra**, chứ không chỉ một câu lệnh `save()` và một lệnh `ack()`. Bài thuộc module **DATA_PROCESSING**, nơi dữ liệu được chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp với Java Collections/Stream API, batch, streaming và xử lý phân tán. Trọng tâm là **phối hợp xác nhận đầu vào với ghi đầu ra**, bao gồm cơ chế bền vững, idempotency, inbox/outbox, transaction, checkpoint, retry, dữ liệu đến muộn và đối soát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **nhận bản ghi**, **xử lý**, **ghi kết quả bền vững**, **xác nhận nguồn** và **công bố kết quả cho người đọc**.
2. Giải thích hai thứ tự thao tác dễ sai: **ACK trước khi ghi** và **ghi trước khi ACK nhưng không chống trùng**.
3. Phân tích các cửa sổ sự cố: trước transaction, sau commit trước ACK, sau gửi outbox trước khi đánh dấu đã gửi, và khi coordinator/worker ngừng hoạt động.
4. Mô tả **at-most-once**, **at-least-once**, **exactly-once effect** và giới hạn phạm vi các bảo đảm; không đồng nhất “không nhận hai lần” với “không tạo hiệu ứng hai lần”.
5. Thiết kế khóa **idempotency** ở mức event và mutation; phân biệt **offset/position nguồn** với **eventId nghiệp vụ**.
6. Áp dụng **transactional inbox/outbox** hoặc cơ chế commit/checkpoint của engine phù hợp để ACK mà vẫn bảo vệ output.
7. Xử lý **invalid, filtered, unmatched, duplicate, retryable failures** theo chính sách mà không bỏ dữ liệu âm thầm.
8. Viết ví dụ Java 17 mô phỏng một nguồn có partition/offset, giao dịch inbox/outbox, ACK, relay và sink idempotent, sau đó đối soát các nhánh lỗi.
9. Liên hệ các bảo đảm này với batch, micro-batch, streaming, xử lý phân tán, event-time window, watermark, state và backpressure.

## 2. Đặt đúng tên cho từng mốc

Xét một event thanh toán:

```text
Source log P0:offset=17  E101  PAID 100000
        ↓
[1] Consumer nhận (DELIVERED)
        ↓
[2] Parse / validate / dedup / filter / join / calculate
        ↓
[3] Ghi durable inbox + outbox/state (COMMITTED)
        ↓
[4] Xác nhận input (ACK / commit source position)
        ↓
[5] Relay chuyển outbox tới sink (có thể retry)
        ↓
[6] Sink áp dụng mutation duy nhất (APPLIED)
        ↓
[7] Đánh dấu outbox đã chuyển (DELIVERED_TO_SINK)
        ↓
[8] Người đọc thấy kết quả hiện hành (VISIBLE / PUBLISHED)
```

**Các mốc không tương đương.** Sau bước [3], bản ghi đã được ghi bền vững vào inbox/outbox nhưng **chưa chắc đã có mặt trên dashboard**. Sau bước [4], nguồn có thể không phát lại bản ghi nữa; vì vậy hệ thống phải có cơ chế **tự phục hồi phần outbox chưa gửi**. Sau bước [6], relay có thể chưa kịp ghi dấu [7], nên lần gửi sau phải được sink nhận diện là **cùng mutation**.

| Mốc | Điều đã xảy ra | Điều *chưa* thể kết luận |
|---|---|---|
| `RECEIVED` | Consumer nhìn thấy thông điệp | Dữ liệu đã hợp lệ hoặc xử lý bền vững |
| `PROCESSED_IN_MEMORY` | Phép biến đổi chạy xong trong RAM | Kết quả sẽ tồn tại sau crash |
| `DB_COMMITTED` | Transaction inbox/outbox của ví dụ đã commit | Sink ngoài đã áp dụng và dashboard thấy |
| `SOURCE_ACKED` | Progress nguồn được chấp nhận theo protocol | Mọi đầu ra ngoài transaction đã giao xong |
| `OUTBOX_APPLIED` | Sink đã ghi mutation theo khóa idempotency | Relay đã biết và dọn thông điệp |
| `OUTBOX_MARKED` | Hệ thống ghi nhận đã giao thành công | Kỳ nghiệp vụ đã chốt hoặc không có correction |
| `BUSINESS_FINAL` | Kỳ đã thỏa điều kiện đối soát/phê duyệt | Không còn khả năng phát sinh bút toán điều chỉnh |

### 2.1. ACK trong queue và commit offset trong log không giống nhau

Một queue kiểu message acknowledgment có thể xác nhận **từng thông điệp** theo protocol. Log phân vùng kiểu Kafka thường quản lý **vị trí đã xử lý** theo partition: committed offset thường biểu thị **vị trí tiếp theo sẽ đọc**. ACK riêng một bản ghi ở offset lớn **không đồng nghĩa** tất cả offset thấp hơn đã xử lý.

Ví dụ:

```text
Partition P0:
offset 0  COMMITTED
offset 1  IN_PROGRESS
offset 2  COMMITTED

Vị trí liên tục có thể xác nhận an toàn:
nextCommittedOffset = 1
KHÔNG PHẢI 3
```

Nếu nhảy tới offset 3, sau restart event ở offset 1 có thể bị bỏ qua. Consumer chạy song song trong một partition cần **theo dõi các offset đã xử lý và chỉ tiến tới đoạn liên tục không có lỗ hổng**.

### 2.2. ACK trước khi output hoàn thành có thể đúng khi nào?

ACK sau khi **inbox + outbox đã được commit bền vững** có thể đúng, dù sink cuối chưa có output: hệ thống đã nhận trách nhiệm chuyển outbox về sau. Ngược lại, ACK sau một tính toán còn nằm trong RAM thường **không đủ**.

Đặt câu hỏi chính xác: **“Tại thời điểm ACK, dữ liệu hoặc ý định ghi đầu ra đã nằm ở đâu, có thể khôi phục và chứng minh được không?”**

## 3. Hai thứ tự thực hiện và hai kiểu mất tính đúng

### 3.1. ACK trước khi ghi kết quả: nguy cơ mất

```text
read E01
ACK offset E01       ← nguồn tiến lên
crash
ghi DB chưa xảy ra

Sau restart: E01 có thể không được phát lại.
Doanh thu thiếu 100000.
```

Đây là kiểu lỗi *lost effect*. Không phải cứ có retry là cứu được; khi nguồn đã xác nhận E01 và retention không còn dữ liệu, hệ thống có thể **không có đầu vào để chạy lại**.

### 3.2. Ghi trước ACK, không chống trùng: nguy cơ nhân kết quả

```text
read E01
UPDATE revenue = revenue + 100000   ← database commit
crash trước ACK
source phát lại E01
UPDATE revenue = revenue + 100000   ← cộng lần nữa

Doanh thu sai +200000 thay vì +100000.
```

Đây là kiểu lỗi *duplicate effect*. Thứ tự “ghi rồi ACK” là hướng cần thiết cho nhiều mô hình at-least-once, nhưng **không đủ** nếu thao tác ghi không idempotent.

### 3.3. Một bảng sự cố tối thiểu

| Sự cố | Source có thể phát lại? | Output có thể đã ghi? | Bảo vệ cần có |
|---|---|---|---|
| Crash trước commit | Có, nếu chưa ACK | Chưa ghi bền vững trong transaction đó | Retry cùng nguồn/phạm vi |
| Commit thành công, crash trước ACK | Có | **Có** | Inbox/idempotency, không ghi lần hai |
| ACK thành công, crash trước khi relay outbox | Nguồn có thể không phát lại | Chưa chắc sink ngoài có output | Outbox bền vững và worker relay phục hồi |
| Sink nhận mutation, relay crash trước mark delivered | Relay có thể gửi lại | **Có** | Sink idempotent theo mutationId |
| Sink ghi lỗi không rõ đã commit | Có thể retry | Không biết | Tra idempotency key hoặc outcome trước khi cộng |
| Worker cũ trở lại sau failover | Có thể tiếp tục gửi | Có thể ghi đè state mới | Fencing token, conditional write, version |
| Đầu ra đã công bố, event lịch sử bị sửa | Không nhất thiết liên quan retry | Kết quả cũ có thể cần sửa | Version/retraction/correction generation |

Bảng trên không thay thế semantics của từng broker hay database. Mỗi bước phải dựa vào **cam kết cụ thể của hạ tầng** và phạm vi transaction mà chúng thật sự hỗ trợ.

## 4. Các mức bảo đảm: áp dụng cho *điều gì*?

| Thuật ngữ | Ý nghĩa thường dùng | Điều cần nêu rõ |
|---|---|---|
| **At-most-once** | Một thông điệp có thể bị mất tác động khi lỗi, không chủ động xử lý lại trong phạm vi đã chọn | Mất ở bước nào? |
| **At-least-once delivery/processing** | Có cơ chế phát lại để tránh bỏ mất, nhưng cùng message/event có thể được xử lý nhiều lần | Dedup/idempotency tại đâu? |
| **Exactly-once processing/effect** | Kết quả logic được áp dụng đúng một lần trong phạm vi bảo đảm | Nguồn, state, sink nào cùng tham gia? |
| **Effectively-once** | Delivery có thể lặp, nhưng tác động nghiệp vụ là một nhờ idempotency/reconciliation | Khóa, TTL, transaction, định nghĩa “một” |

**Không hứa exactly-once toàn hệ thống nếu source, state và sink ngoài không cùng có giao thức nhất quán.** Một engine có exactly-once cho state và topic nội bộ không tự khiến HTTP gửi email, gọi API thanh toán hoặc database bên ngoài chỉ bị tác động một lần.

Một câu phát biểu đủ điều kiện thường có dạng:

> “Nguồn có thể redeliver theo at-least-once; với eventId duy nhất và unique constraint trong cùng transaction, dữ liệu report chỉ có một đóng góp cho mỗi event trong phạm vi lưu inbox. Relay có thể gửi lặp; sink có unique mutationId và cập nhật aggregate nguyên tử, nên một mutation chỉ được áp dụng một lần.”

Câu này nói rõ **phạm vi**, thay vì dùng khẩu hiệu “xử lý đúng một lần”.

### 4.1. Transport duplication khác business duplication

- Cùng **source partition + offset** được đọc lại sau crash: redelivery của cùng vị trí nguồn.
- Hai source positions khác nhau cùng **eventId**: có thể là producer gửi lặp cùng event logic.
- Hai eventId khác nhau cùng **orderId/version**: có thể là trùng nghiệp vụ, cần hợp đồng business key.
- `OrderPaid` và `RefundIssued` cùng `orderId`: thường là hai bút toán hợp lệ, **không** xóa theo `distinct(orderId)`.
- Hai bản snapshot `O101/v1` và `O101/v2`: cần logic chọn version thắng và rút đóng góp cũ nếu KPI là trạng thái hiện hành.

**ACK theo offset không thay thế dedup theo eventId, và dedup theo eventId không thay thế logic business version.**

## 5. Thiết kế khóa để xác nhận và ghi đúng

Một event nguồn có thể mang:

```json
{
  "sourceSystem": "order-service",
  "partition": "P0",
  "offset": 17,
  "eventId": "E101",
  "orderId": "O101",
  "orderVersion": 2,
  "type": "OrderPaid",
  "amountVnd": "100000",
  "occurredAt": "2026-11-01T09:02:00Z"
}
```

Các khóa phục vụ việc khác nhau:

| Khóa | Ví dụ | Ý nghĩa |
|---|---|---|
| **Source position** | `(topic,P0,17)` | Tiến độ đọc/khôi phục |
| **Event identity** | `(order-service,E101)` | Cùng event logic dù nguồn gửi lại |
| **Business state** | `(orderId,orderVersion)` | Kiểm soát thứ tự cập nhật thực thể |
| **Mutation identity** | `contribution:order-service:E101` | Gửi output nhiều lần nhưng áp dụng một lần |
| **Aggregate key** | `(metric,windowStart,region)` | Nơi cộng đóng góp |
| **Output result version** | `v5` trên một aggregate key | Chọn bản kết quả hiện hành, tránh ghi đè cũ |
| **Run/generation** | `G17/S42` | Phân biệt lần tái tính, snapshot và hợp đồng |

**Yêu cầu:** idempotency key phải **ổn định qua retry**. Nếu mỗi retry sinh một UUID mới cho cùng thao tác, sink không thể biết hai mutation giống nhau. Ngược lại, cùng key mà payload khác phải được phát hiện là **xung đột**, không được âm thầm “coi là duplicate bình thường”.

### 5.1. Khóa phải có namespace

Nếu hai nguồn cùng phát `eventId=E101`, chỉ lưu `E101` có thể loại nhầm một sự kiện hợp lệ. Thường dùng `(sourceSystem,eventId)`, hoặc định danh toàn cục được nguồn bảo đảm.

Nếu event thiếu ID, có thể ghi bản lỗi theo **source position** để không bị kẹt vĩnh viễn; nhưng không được tự suy rằng source position là ID nghiệp vụ ổn định khi producer xuất lại cùng event ở vị trí khác.

### 5.2. Retention của idempotency

Nếu inbox chỉ lưu ID bảy ngày nhưng nguồn có thể replay ba mươi ngày, một event cũ sẽ có nguy cơ bị tính như mới sau khi ID hết hạn.

Do đó cần định nghĩa:

- Thời gian replay/retention của nguồn.
- Thời gian lưu inbox/unique constraints.
- Khả năng chạy backfill theo generation.
- Cách phân biệt duplicate ở phiên bản business mới.
- Quy trình phục hồi khi duplicate xuất hiện ngoài phạm vi retention.

Dọn ID là một quyết định ảnh hưởng **tính đúng**, không chỉ một tối ưu về dung lượng.

## 6. Mô hình transactional inbox/outbox

Một giải pháp thực dụng khi consumer ghi vào **một database có transaction** rồi phải chuyển kết quả tới **sink khác** là mô hình **inbox + outbox**.

```mermaid
flowchart LR
    S["Broker / source<br/>at-least-once"] --> C["Consumer<br/>validate + dedup"]
    C --> T["Một DB transaction<br/>inbox + outbox/quarantine"]
    T -->|COMMIT thành công| A["ACK source / offset"]
    T -->|Lỗi| N["Không ACK<br/>retry/defer"]
    T --> O["Outbox durable"]
    O --> R["Relay có thể retry"]
    R --> K["Sink idempotent<br/>mutationId UNIQUE"]
    K --> D["Đánh dấu outbox delivered"]
    K --> M["Materialized report"]
```

### 6.1. Giao dịch số 1: consumer nhận trách nhiệm

Trong **một transaction trên cùng database**, xử lý hợp lệ có thể:

1. Kiểm tra/chèn `inbox(sourceSystem,eventId,payloadFingerprint,decision)` với khóa duy nhất.
2. Nếu event mới và đóng góp hợp lệ, ghi `outbox(mutationId,groupKey,amount,...)`.
3. Nếu invalid hoặc unmatched vĩnh viễn theo hợp đồng, ghi trạng thái **rejected/quarantine có lý do**.
4. Commit transaction.
5. **Chỉ sau commit thành công**, ACK nguồn hoặc cho phép tiến offset liên tục.

Nếu event đã có trong inbox với **cùng fingerprint**, transaction không tạo outbox mới; vẫn có thể ACK **vị trí nguồn mới** vì sự kiện logic đã được xử lý bền vững. Nếu fingerprint khác, báo **CONFLICT** và không tiếp tục ACK như một duplicate lành tính cho tới khi có chính sách xử lý.

### 6.2. Giao dịch số 2: relay chuyển outbox

Relay đọc các mục `PENDING`, gọi sink với **mutationId ổn định**, chờ sink xác nhận rồi đánh dấu `DELIVERED` trong database nguồn. Vì sink và outbox thường không cùng một transaction, sẽ có cửa sổ:

```text
sink áp dụng mutation thành công
relay crash
outbox chưa được đánh dấu delivered
relay restart, gửi lại cùng mutationId
```

Giải pháp là **sink tự chống lặp bằng mutationId**; không dựa vào việc relay “chắc chắn chỉ gửi một lần”.

### 6.3. ACK ngay sau outbox commit không có nghĩa output đã hiển thị

Outbox là **cam kết bền vững sẽ giao**. Nếu relay chậm hoặc bị lỗi, source có thể đã ACK nhưng dashboard chưa có bản ghi.

Phải có metric:

- `outbox_pending_count`, độ tuổi mục pending.
- `relay_attempts_total`, `relay_failures_total`.
- `sink_applied_count`, `sink_duplicate_mutations_total`.
- Độ trễ từ **source event → inbox commit → sink apply → publish**.
- Cảnh báo khi outbox tăng liên tục hoặc bị kẹt do sink.

Nếu sản phẩm yêu cầu ACK chỉ sau khi **sink cuối thực sự áp dụng**, hãy dùng giao thức phù hợp với yêu cầu đó, không đánh đồng transactional outbox với một transaction xuyên mọi hệ thống.

## 7. SQL minh họa: input inbox, output intent và ACK

Ví dụ khái niệm với PostgreSQL:

```sql
CREATE TABLE processed_event (
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    outcome TEXT NOT NULL,
    reason TEXT,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source_system, event_id)
);

CREATE TABLE contribution_outbox (
    mutation_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    region TEXT NOT NULL,
    amount_vnd NUMERIC(20,0) NOT NULL,
    delivered_at TIMESTAMPTZ
);
```

Phác thảo transaction ở consumer:

```text
BEGIN;
    INSERT processed_event(source,event_id,payload_hash,outcome,reason)
    ... ON CONFLICT DO NOTHING;

    Nếu insert thành công và event INCLUDED:
        INSERT contribution_outbox(mutation_id,source,event_id,...)
        -- cùng transaction, mutation_id ổn định

    Nếu insert bị conflict:
        SELECT payload_hash/outcome của bản đã có
        Nếu khác payload → báo CONFLICT, không coi là duplicate

COMMIT;
ACK source position nếu COMMIT xác nhận thành công.
```

Các thao tác đọc/check conflict và ghi outbox cần được thực hiện đúng tính cô lập và ràng buộc unique. Nếu xảy ra lỗi commit **không rõ đã thành công hay chưa**, consumer nên kiểm tra theo idempotency key trước khi quyết định; **không ACK dựa trên giả định**.

### 7.1. Sink áp dụng mutation nguyên tử

Một sink dùng database có thể thực hiện **một transaction duy nhất**:

```text
BEGIN;
    INSERT INTO applied_mutation(mutation_id)
    VALUES (:mutation_id)
    ON CONFLICT DO NOTHING;

    CHỈ KHI chèn mới thành công:
        UPSERT aggregate(metric, window_start, region):
            count = count + 1
            sum_vnd = sum_vnd + :amount
COMMIT;
```

Nếu `applied_mutation` được chèn nhưng `SUM` chưa cập nhật, transaction **phải rollback cả hai**. Nếu hai thao tác được commit riêng, crash ở giữa vẫn có thể mất hoặc cộng trùng đóng góp. Mã Java bên dưới mô phỏng tính nguyên tử bằng **thay thế một đối tượng state duy nhất trong bộ nhớ**, không thay cho transaction DB thật.

### 7.2. Bản ghi bị từ chối cũng phải có điểm bền vững

- **Invalid:** payload sai định dạng, amount không hợp lệ → ghi lý do/quarantine rồi ACK theo hợp đồng; retry vô hạn không tự sửa dữ liệu xác định.
- **Filtered:** bản hợp lệ nhưng không thuộc KPI, ví dụ `CANCELLED` → ghi outcome rồi ACK.
- **Unmatched:** thiếu khách tham chiếu. Có thể là **lỗi tạm thời** do bảng tham chiếu chậm cập nhật, khi ấy nên defer/retry; hoặc là **lỗi vĩnh viễn** theo snapshot đã chốt, khi ấy quarantine rồi ACK.
- **Duplicate:** cùng eventId, cùng fingerprint → không tạo output, ACK source position.
- **Conflict:** cùng eventId, fingerprint khác → cách ly/điều tra; không tùy tiện giữ “bản đến cuối”.

**Không ACK một lỗi hạ tầng chưa được ghi bền vững chỉ bằng cách trả `null` từ `catch`.**

## 8. Java 17: mô phỏng ACK, inbox/outbox và ba cửa sổ lỗi

Chương trình Java 17 sau là **một mô phỏng xác định trong một JVM**, dùng `record`, `Map`, `Set`, `BigDecimal`, Java Streams và phép gom nhóm. Không có broker, transaction database hay network thực. Mục tiêu là làm rõ **quyết định tại từng mốc** và xây phép đối soát có thể đọc được.

### 8.1. Hợp đồng dữ liệu

- Nguồn có **hai partition** P0 và P1, mỗi partition có offset bắt đầu từ 0; tổng cộng **11 source positions duy nhất**.
- Có **10 eventId logic** E01 đến E10. E02 xuất hiện ở **P0:1 và P1:4**, tức producer/source gửi cùng event ở hai vị trí.
- Event E07 tại P1:0 được database commit nhưng consumer crash **trước ACK**; nguồn phát lại và inbox phát hiện duplicate.
- E02 tại P0:1 lần đầu lỗi **trước DB commit**; không ACK, retry rồi commit một lần.
- Khi relay gửi mutation E01, sink đã áp dụng nhưng relay crash **trước khi đánh dấu outbox delivered**; retry mutation E01 được sink loại khỏi lần cộng thứ hai.
- E03 có trạng thái `CANCELLED` → FILTERED; E04 có khách C99 không trong snapshot → UNMATCHED; E05 có amount `"bad"` → INVALID.
- Các event còn lại là `PAID`, amount VND nguyên dương. Khu vực tham chiếu: `C01 → Bắc`, `C02 → Nam`.
- Tổng hợp theo **cửa sổ event time 5 phút UTC**: `[09:00,09:05)`, `[09:05,09:10)`. Đây là lát cắt hữu hạn; demo không có watermark, late policy hay cập nhật business version.
- Chỉ mutation thực sự được sink áp dụng mới xuất hiện trong báo cáo hiện hành.

### 8.2. Bảng nguồn

| Position | Event | Khách | Trạng thái | Amount (VND) | Event time | Outcome mới |
|---|---|---|---|---:|---|---|
| P0:0 | E01 | C01 | PAID | 100000 | 09:00:10 | INCLUDED / Bắc 09:00 |
| P0:1 | E02 | C02 | PAID | 80000 | 09:01:20 | INCLUDED / Nam 09:00 |
| P0:2 | E03 | C01 | CANCELLED | 30000 | 09:02:10 | FILTERED |
| P0:3 | E04 | C99 | PAID | 50000 | 09:03:00 | UNMATCHED/quarantine |
| P0:4 | E05 | C01 | PAID | `"bad"` | 09:04:00 | INVALID/quarantine |
| P0:5 | E06 | C02 | PAID | 70000 | 09:06:40 | INCLUDED / Nam 09:05 |
| P1:0 | E07 | C01 | PAID | 50000 | 09:02:30 | INCLUDED / Bắc 09:00 |
| P1:1 | E08 | C02 | PAID | 40000 | 09:07:30 | INCLUDED / Nam 09:05 |
| P1:2 | E09 | C01 | PAID | 30000 | 09:08:00 | INCLUDED / Bắc 09:05 |
| P1:3 | E10 | C02 | PAID | 60000 | 09:04:50 | INCLUDED / Nam 09:00 |
| P1:4 | E02 | C02 | PAID | 80000 | 09:01:20 | DUPLICATE của P0:1 |

**Kỳ vọng:** 11 vị trí nguồn, 13 lần deliver do hai lần thử lại, **10 bản inbox duy nhất**, trong đó **7 INCLUDED, 1 FILTERED, 1 INVALID, 1 UNMATCHED**; có 7 outbox mutation và 7 lần áp dụng thực sự ở sink, tổng **430.000 VND**.

### 8.3. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;

public class InputAckOutputCommitDemo {
    enum Kind { INCLUDED, FILTERED, INVALID, UNMATCHED }
    enum CommitKind { NEW, DUPLICATE }
    enum Fault {
        NONE, BEFORE_DB_COMMIT, AFTER_DB_COMMIT_BEFORE_ACK
    }

    record SourceRecord(
        String partition, long offset, String eventId,
        String orderId, String customerId, String statusText,
        String amountText, String occurredAtText
    ) {}

    record Payload(
        String orderId, String customerId, String status,
        String amount, String occurredAt
    ) {}

    record GroupKey(Instant windowStart, String region) {}
    record Totals(long count, BigDecimal amount) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.amount().add(b.amount()));
        }
    }

    record Decision(
        Kind kind, String reason,
        GroupKey group, BigDecimal amount
    ) {}
    record InboxRow(
        Payload payload, Kind kind, String reason
    ) {}
    record OutboxEntry(
        String mutationId, GroupKey group, BigDecimal amount
    ) {}

    record DbState(
        Map<String, InboxRow> inbox,
        Map<String, OutboxEntry> outbox,
        Set<String> markedDelivered
    ) {}

    record SinkState(
        Set<String> appliedMutationIds,
        Map<GroupKey, Totals> report
    ) {}

    static final Map<String, String> REGIONS = Map.of(
        "C01", "Bắc", "C02", "Nam");

    static String upper(String input) {
        return input == null
            ? "" : input.strip().toUpperCase(Locale.ROOT);
    }

    static String trimmed(String input) {
        return input == null ? "" : input.strip();
    }

    static String normalizedTime(String input) {
        String t = trimmed(input);
        try {
            return OffsetDateTime.parse(t).toInstant().toString();
        } catch (DateTimeParseException ex) {
            // Invalid time vẫn giữ dạng chuẩn hóa để so conflict.
            return t;
        }
    }

    static Payload payloadOf(SourceRecord raw) {
        return new Payload(
            upper(raw.orderId()),
            upper(raw.customerId()),
            upper(raw.statusText()),
            trimmed(raw.amountText()),
            normalizedTime(raw.occurredAtText()));
    }

    static String inboxKey(SourceRecord raw) {
        String eventId = upper(raw.eventId());
        // Demo một nguồn. Production phải thêm sourceSystem.
        if (!eventId.isBlank()) {
            return "EVT:" + eventId;
        }
        // Không có eventId: lưu invalid theo source position.
        return "POS:" + raw.partition() + ":" + raw.offset();
    }

    static Instant windowStart(Instant t) {
        long sec =
            Math.floorDiv(t.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(sec);
    }

    static Decision classify(SourceRecord raw, Payload value) {
        if (upper(raw.eventId()).isBlank() ||
                value.orderId().isBlank() ||
                value.customerId().isBlank()) {
            return new Decision(
                Kind.INVALID, "MISSING_KEY", null, null);
        }
        if (!value.status().equals("PAID") &&
                !value.status().equals("CANCELLED")) {
            return new Decision(
                Kind.INVALID, "INVALID_STATUS", null, null);
        }
        if (!value.amount().matches("[0-9]+")) {
            return new Decision(
                Kind.INVALID, "INVALID_AMOUNT", null, null);
        }
        BigDecimal amount = new BigDecimal(value.amount());
        if (amount.signum() <= 0) {
            return new Decision(
                Kind.INVALID, "INVALID_AMOUNT", null, null);
        }

        Instant time;
        try {
            time = OffsetDateTime.parse(
                value.occurredAt()).toInstant();
        } catch (DateTimeParseException ex) {
            return new Decision(
                Kind.INVALID, "INVALID_TIME", null, null);
        }

        if (value.status().equals("CANCELLED")) {
            return new Decision(
                Kind.FILTERED, "NOT_PAID", null, null);
        }
        String region = REGIONS.get(value.customerId());
        if (region == null) {
            return new Decision(
                Kind.UNMATCHED, "NO_REFERENCE", null, null);
        }

        return new Decision(
            Kind.INCLUDED, "OK",
            new GroupKey(windowStart(time), region), amount);
    }

    static final class SimulatedFailure
            extends RuntimeException {
        SimulatedFailure(String message) { super(message); }
    }

    static final class Database {
        // Copy-on-write thay một state object trong một JVM.
        // KHÔNG phải transaction qua nhiều process/database.
        private DbState state = new DbState(
            Map.of(), Map.of(), Set.of());

        synchronized CommitKind commit(
            SourceRecord raw, boolean failBeforeCommit
        ) {
            String key = inboxKey(raw);
            Payload payload = payloadOf(raw);
            InboxRow existing = state.inbox().get(key);

            if (existing != null) {
                if (!existing.payload().equals(payload)) {
                    throw new IllegalStateException(
                        "EVENT_ID_CONFLICT " + key);
                }
                return CommitKind.DUPLICATE;
            }

            Decision decision = classify(raw, payload);
            Map<String, InboxRow> newInbox =
                new HashMap<>(state.inbox());
            Map<String, OutboxEntry> newOutbox =
                new HashMap<>(state.outbox());

            newInbox.put(
                key,
                new InboxRow(
                    payload, decision.kind(), decision.reason()));
            if (decision.kind() == Kind.INCLUDED) {
                // ID ổn định kể cả khi relay gửi lại.
                newOutbox.put(
                    key, new OutboxEntry(
                        key, decision.group(), decision.amount()));
            }

            if (failBeforeCommit) {
                throw new SimulatedFailure(
                    "BEFORE_DB_COMMIT");
            }

            // Mô phỏng commit nguyên tử inbox + outbox.
            state = new DbState(
                Map.copyOf(newInbox),
                Map.copyOf(newOutbox),
                state.markedDelivered());
            return CommitKind.NEW;
        }

        synchronized List<OutboxEntry> pending() {
            return state.outbox().values().stream()
                .filter(e -> !state.markedDelivered()
                    .contains(e.mutationId()))
                .sorted(Comparator.comparing(
                    OutboxEntry::mutationId))
                .toList();
        }

        synchronized void markDelivered(String mutationId) {
            if (!state.outbox().containsKey(mutationId)) {
                throw new IllegalStateException(
                    "UNKNOWN_OUTBOX_ID");
            }
            Set<String> marked =
                new HashSet<>(state.markedDelivered());
            marked.add(mutationId);
            state = new DbState(
                state.inbox(), state.outbox(),
                Set.copyOf(marked));
        }

        synchronized int inboxCount() {
            return state.inbox().size();
        }

        synchronized int outboxCount() {
            return state.outbox().size();
        }

        synchronized int deliveredCount() {
            return state.markedDelivered().size();
        }

        synchronized Map<Kind, Long> classificationCounts() {
            EnumMap<Kind, Long> counts =
                new EnumMap<>(Kind.class);
            for (Kind kind : Kind.values()) {
                counts.put(kind, 0L);
            }
            for (InboxRow row : state.inbox().values()) {
                counts.merge(row.kind(), 1L, Long::sum);
            }
            return counts;
        }
    }

    static final class SourceCursor {
        // Offset đã ACK có thể có lỗ hổng.
        // Chỉ commit được prefix liên tục bắt đầu từ 0.
        private final Map<String, Long> next =
            new TreeMap<>();
        private final Map<String, Set<Long>> ackedAhead =
            new HashMap<>();

        void ack(SourceRecord raw) {
            String p = raw.partition();
            long cursor = next.getOrDefault(p, 0L);
            if (raw.offset() < cursor) {
                return; // ACK lặp ở vị trí đã qua.
            }
            Set<Long> pending = ackedAhead.computeIfAbsent(
                p, ignored -> new HashSet<>());
            pending.add(raw.offset());

            while (pending.remove(cursor)) {
                cursor++;
            }
            next.put(p, cursor);
        }

        long nextOffset(String partition) {
            return next.getOrDefault(partition, 0L);
        }
    }

    static final class Consumer {
        final Database db;
        final SourceCursor source;
        int deliveries, failBefore, failAfter;
        int inboxNew, inboxDuplicates, ackCalls;

        Consumer(Database db, SourceCursor source) {
            this.db = db;
            this.source = source;
        }

        void deliver(SourceRecord raw, Fault fault) {
            deliveries++;
            try {
                CommitKind result = db.commit(
                    raw, fault == Fault.BEFORE_DB_COMMIT);
                if (result == CommitKind.NEW) {
                    inboxNew++;
                } else {
                    inboxDuplicates++;
                }

                if (fault == Fault.AFTER_DB_COMMIT_BEFORE_ACK) {
                    failAfter++;
                    System.out.printf(
                        "FAIL_AFTER_COMMIT_BEFORE_ACK %s:%d%n",
                        raw.partition(), raw.offset());
                    return; // Không ACK: nguồn sẽ phát lại.
                }

                source.ack(raw);
                ackCalls++;
            } catch (SimulatedFailure injected) {
                failBefore++;
                System.out.printf(
                    "FAIL_BEFORE_COMMIT %s:%d%n",
                    raw.partition(), raw.offset());
                // Không ACK, DB không ghi gì từ lần thử này.
            }
        }
    }

    static final class ReportingSink {
        private SinkState state = new SinkState(
            Set.of(), Map.of());
        int duplicateMutations;

        synchronized void apply(OutboxEntry entry) {
            if (state.appliedMutationIds().contains(
                    entry.mutationId())) {
                duplicateMutations++;
                return;
            }

            Set<String> applied =
                new HashSet<>(state.appliedMutationIds());
            applied.add(entry.mutationId());

            Map<GroupKey, Totals> report =
                new HashMap<>(state.report());
            report.merge(
                entry.group(),
                new Totals(1L, entry.amount()),
                Totals::merge);

            // Mô phỏng unique mutation + aggregate trong
            // một atomic transaction ở sink.
            state = new SinkState(
                Set.copyOf(applied), Map.copyOf(report));
        }

        synchronized Map<GroupKey, Totals> report() {
            return state.report();
        }

        synchronized int appliedCount() {
            return state.appliedMutationIds().size();
        }
    }

    static final class Relay {
        final Database db;
        final ReportingSink sink;
        int attempts, failureAfterSink;

        Relay(Database db, ReportingSink sink) {
            this.db = db;
            this.sink = sink;
        }

        void sendOne(
            OutboxEntry entry, boolean failBeforeMark
        ) {
            attempts++;
            sink.apply(entry);
            if (failBeforeMark) {
                failureAfterSink++;
                System.out.println(
                    "RELAY_CRASH_AFTER_SINK " +
                    entry.mutationId());
                return;
            }
            db.markDelivered(entry.mutationId());
        }

        void drain() {
            for (OutboxEntry entry : db.pending()) {
                sendOne(entry, false);
            }
        }
    }

    static SourceRecord row(
        String partition, long offset, String id,
        String customer, String status, String amount,
        String time
    ) {
        // Dữ liệu mẫu có eventId dạng E01, E02, ...
        return new SourceRecord(
            partition, offset, id,
            "O" + id.substring(1),
            customer, status, amount, time);
    }

    public static void main(String[] args) {
        List<SourceRecord> p0 = List.of(
            row("P0", 0, "E01", "C01", "PAID", "100000",
                "2026-11-01T09:00:10Z"),
            row("P0", 1, "E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:20Z"),
            row("P0", 2, "E03", "C01", "CANCELLED", "30000",
                "2026-11-01T09:02:10Z"),
            row("P0", 3, "E04", "C99", "PAID", "50000",
                "2026-11-01T09:03:00Z"),
            row("P0", 4, "E05", "C01", "PAID", "bad",
                "2026-11-01T09:04:00Z"),
            row("P0", 5, "E06", "C02", "PAID", "70000",
                "2026-11-01T09:06:40Z")
        );
        List<SourceRecord> p1 = List.of(
            row("P1", 0, "E07", "C01", "PAID", "50000",
                "2026-11-01T09:02:30Z"),
            row("P1", 1, "E08", "C02", "PAID", "40000",
                "2026-11-01T09:07:30Z"),
            row("P1", 2, "E09", "C01", "PAID", "30000",
                "2026-11-01T09:08:00Z"),
            row("P1", 3, "E10", "C02", "PAID", "60000",
                "2026-11-01T09:04:50Z"),
            row("P1", 4, "E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:20Z")  // eventId trùng P0:1
        );

        Database db = new Database();
        SourceCursor source = new SourceCursor();
        Consumer c = new Consumer(db, source);

        // P0:2 xong nhưng P0:1 còn trống.
        c.deliver(p0.get(0), Fault.NONE);
        c.deliver(p0.get(2), Fault.NONE);
        System.out.println(
            "ACK_GAP P0 nextOffset=" + source.nextOffset("P0"));

        // P0:1 lỗi TRƯỚC khi DB commit; retry đúng event.
        c.deliver(p0.get(1), Fault.BEFORE_DB_COMMIT);
        c.deliver(p0.get(1), Fault.NONE);
        for (int i = 3; i < p0.size(); i++) {
            c.deliver(p0.get(i), Fault.NONE);
        }

        // P1:0 DB commit nhưng crash trước ACK.
        // Retry thấy inbox có E07, không tạo outbox lần hai.
        c.deliver(
            p1.get(0), Fault.AFTER_DB_COMMIT_BEFORE_ACK);
        c.deliver(p1.get(0), Fault.NONE);

        // Ack offset 2 trước 1: con trỏ phải đứng ở 1.
        c.deliver(p1.get(2), Fault.NONE);
        System.out.println(
            "ACK_GAP P1 nextOffset=" + source.nextOffset("P1"));
        c.deliver(p1.get(1), Fault.NONE);
        c.deliver(p1.get(3), Fault.NONE);
        c.deliver(p1.get(4), Fault.NONE);

        ReportingSink sink = new ReportingSink();
        Relay relay = new Relay(db, sink);

        // E01 đã được sink apply nhưng chưa mark outbox.
        OutboxEntry e01 = db.pending().stream()
            .filter(e -> e.mutationId().equals("EVT:E01"))
            .findFirst().orElseThrow();
        relay.sendOne(e01, true);

        // Gửi lại E01 và mọi mutation pending khác.
        relay.drain();

        Map<Kind, Long> kinds = db.classificationCounts();
        Map<GroupKey, Totals> report = sink.report();

        long reportCount = report.values().stream()
            .mapToLong(Totals::count).sum();
        BigDecimal revenue = report.values().stream()
            .map(Totals::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "deliveries=%d preCommitFaults=%d " +
            "postCommitAckFaults=%d inboxNew=%d " +
            "inboxDuplicates=%d ackCalls=%d%n",
            c.deliveries, c.failBefore, c.failAfter,
            c.inboxNew, c.inboxDuplicates, c.ackCalls);

        System.out.printf(
            "sourceNextOffset P0=%d P1=%d%n",
            source.nextOffset("P0"), source.nextOffset("P1"));

        System.out.printf(
            "inbox=%d INCLUDED=%d FILTERED=%d " +
            "INVALID=%d UNMATCHED=%d%n",
            db.inboxCount(),
            kinds.get(Kind.INCLUDED),
            kinds.get(Kind.FILTERED),
            kinds.get(Kind.INVALID),
            kinds.get(Kind.UNMATCHED));

        System.out.printf(
            "outboxCreated=%d outboxDelivered=%d " +
            "relayAttempts=%d sinkApplied=%d " +
            "sinkDuplicateMutations=%d%n",
            db.outboxCount(), db.deliveredCount(),
            relay.attempts, sink.appliedCount(),
            sink.duplicateMutations);

        report.entrySet().stream()
            .sorted(Comparator
                .comparing(
                    (Map.Entry<GroupKey, Totals> e) ->
                        e.getKey().windowStart())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                entry.getKey().windowStart(),
                entry.getKey().region(),
                entry.getValue().count(),
                entry.getValue().amount().toPlainString()));

        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            reportCount, revenue.toPlainString());

        long classified = kinds.values().stream()
            .mapToLong(Long::longValue).sum();
        if (p0.size() + p1.size() != 11
                || c.deliveries != 13
                || c.failBefore != 1 || c.failAfter != 1
                || c.inboxNew != 10 || c.inboxDuplicates != 2
                || c.ackCalls != 11
                || source.nextOffset("P0") != 6
                || source.nextOffset("P1") != 5
                || db.inboxCount() != classified
                || kinds.get(Kind.INCLUDED) != 7
                || kinds.get(Kind.FILTERED) != 1
                || kinds.get(Kind.INVALID) != 1
                || kinds.get(Kind.UNMATCHED) != 1
                || db.outboxCount() != 7
                || db.deliveredCount() != 7
                || relay.attempts != 8
                || sink.appliedCount() != 7
                || sink.duplicateMutations != 1
                || reportCount != 7
                || revenue.compareTo(
                    new BigDecimal("430000")) != 0) {
            throw new AssertionError(
                "RECONCILIATION_FAILED");
        }
    }
}
```

### 8.4. Kết quả dự kiến

```text
ACK_GAP P0 nextOffset=1
FAIL_BEFORE_COMMIT P0:1
FAIL_AFTER_COMMIT_BEFORE_ACK P1:0
ACK_GAP P1 nextOffset=1
RELAY_CRASH_AFTER_SINK EVT:E01
deliveries=13 preCommitFaults=1 postCommitAckFaults=1 inboxNew=10 inboxDuplicates=2 ackCalls=11
sourceNextOffset P0=6 P1=5
inbox=10 INCLUDED=7 FILTERED=1 INVALID=1 UNMATCHED=1
outboxCreated=7 outboxDelivered=7 relayAttempts=8 sinkApplied=7 sinkDuplicateMutations=1
2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
2026-11-01T09:00:00Z | Nam | count=2 | revenue=140000
2026-11-01T09:05:00Z | Bắc | count=1 | revenue=30000
2026-11-01T09:05:00Z | Nam | count=2 | revenue=110000
reportCount=7 reportRevenue=430000
```

### 8.5. Giải thích ba sự cố và hai kiểu duplicate

**Sự cố 1 — Trước DB commit ở P0:1.** Lần xử lý đầu của E02 bị dừng trước khi thay `DbState` nên **không có inbox/outbox** và **không ACK**. Retry E02 ghi dữ liệu bền vững, rồi ACK P0:1. ACK trước đó cho P0:2 đã được lưu vào bộ đệm nhưng con trỏ nguồn không được nhảy qua khoảng trống.

**Sự cố 2 — Sau DB commit, trước ACK ở P1:0.** E07 đã có inbox và outbox. Lần đầu không ACK nên nguồn redeliver P1:0. Lần retry thấy cùng eventId/fingerprint, không tạo outbox lần nữa, nhưng **ACK vị trí P1:0**.

**Sự cố 3 — Sau sink apply, trước outbox mark.** E01 đã được sink cộng 100.000 VND. Relay crash trước khi đánh dấu đã gửi; `drain()` chuyển E01 lần nữa. Sink đã có `mutationId=EVT:E01`, nên lần hai **không cộng tiền** và relay mới đánh dấu outbox delivered.

Hai kiểu duplicate của inbox:

- **Redelivery cùng source position:** E07 tại P1:0 phát lại sau mất ACK.
- **Duplicate event ở source position khác:** E02 tại P0:1 và P1:4.

Trong cả hai trường hợp, nguồn có **vị trí riêng cần ACK**, còn event nghiệp vụ chỉ tạo **một outbox mutation**.

### 8.6. Bất biến và phép đối soát

```text
Source positions duy nhất:
  P0 = 6 (offset 0..5)
  P1 = 5 (offset 0..4)
  tổng = 11

Delivery attempts:
  11 vị trí được gửi ít nhất một lần
  + 1 retry sau PRE-DB-COMMIT fault (E02)
  + 1 retry sau POST-COMMIT/PRE-ACK fault (E07)
  = 13

Database attempts:
  13 deliveries
  = 1 failed before DB commit
  + 10 newly committed inbox rows
  + 2 deduplicated inbox deliveries

Inbox:
  10 event logic = 7 INCLUDED
                 + 1 FILTERED
                 + 1 INVALID
                 + 1 UNMATCHED

Source acknowledgment:
  11 unique positions acknowledged
  P0 next committed offset = 6
  P1 next committed offset = 5

Outbox:
  7 mutation records created
  7 marked delivered
  8 relay sends = 7 first-time sink applications
                + 1 duplicate E01 ignored by sink

Bắc / [09:00,09:05):
  E01 100000 + E07 50000 = 150000 (2)

Nam / [09:00,09:05):
  E02 80000 + E10 60000 = 140000 (2)

Bắc / [09:05,09:10):
  E09 30000 = 30000 (1)

Nam / [09:05,09:10):
  E06 70000 + E08 40000 = 110000 (2)

SUM(report.count)   = 7
SUM(report.revenue) = 430000 VND
```

Ở đây **inbox count (10)** khác **source positions (11)** và khác **delivery attempts (13)**. **Outbox entries (7)** khác **relay sends (8)**. Sự khác biệt là đúng với hợp đồng idempotency, không phải dấu hiệu mất dữ liệu.

### 8.7. Giới hạn cố ý của ví dụ

- `Database` và `ReportingSink` chỉ thay **một đối tượng state trong RAM** dưới `synchronized` để mô phỏng tính nguyên tử. Chúng **không sống qua restart process**, không có durability, isolation đa máy hoặc crash recovery thật.
- `SourceCursor` chỉ minh họa logic offset liên tục. Kafka/queue thực tế có API, ownership và kiểu ack/commit riêng; sample không giao tiếp với broker.
- `row()` dùng eventId mẫu có dạng `E01` để dựng orderId. Khi dữ liệu đầu vào không có eventId, parser vẫn có thể ghi invalid theo source position, nhưng code tạo mẫu không sinh trường hợp đó.
- Payload fingerprint được mô phỏng bằng `record Payload`; triển khai production cần chuẩn hóa/schema và hash/so sánh nội dung đáng tin, namespace theo sourceSystem và kiểm tra conflict trong transaction.
- Snapshot khách được cố định; `UNMATCHED` được coi là trạng thái từ chối bền vững trong ví dụ. Trong production, nếu reference có thể đến sau, cần defer/retry/backfill, không tự ACK theo quy tắc demo.
- Mọi `PAID` trong ví dụ là **một event giao dịch độc lập**, không phải snapshot phiên bản của một order. Không thể áp dụng máy móc nếu có update/cancel/refund cần retraction.
- Cửa sổ 5 phút theo **event time UTC** chỉ để group; không có watermark, allowed lateness, state TTL hay phát kết quả sớm/correction.
- Sink thực tế phải có **unique mutation + thay đổi aggregate trong cùng transaction**; chỉ kiểm tra ID trong RAM không bảo vệ được nhiều process.
- Outbox được relay một lần theo thứ tự `mutationId`; production có thể dùng nhiều relay, cần locking/claim/lease và bảo đảm idempotency ở sink.
- Ví dụ chứng minh luồng điều khiển **trên dữ liệu mô phỏng**; không chứng minh exactly-once end-to-end ở một hệ thống thực, không chạy tải và không thay thế QA/compile ở bước tiếp theo.

## 9. Cách xử lý đúng khi source commit offset không liên tục

Một consumer xử lý các offset trong cùng partition song song:

```text
offset 10: đã ghi DB
offset 11: đang gọi enrich
offset 12: đã ghi DB
offset 13: đã ghi DB
```

Không commit vị trí `14` khi offset 11 chưa hoàn tất theo chính sách. Nếu crash rồi resume ở 14, có thể mất offset 11.

Một cách làm là giữ:

```text
nextCommittable = 11
completedAhead = {12,13}

Khi offset 11 DB commit:
  completedAhead nhận 11
  while nextCommittable thuộc completedAhead:
      bỏ offset đó và tăng con trỏ

nextCommittable = 14
```

Cần lưu tiến độ/ownership theo **từng partition** và điều phối khi rebalance. Một consumer không còn sở hữu partition thường không được tiếp tục commit offset thay consumer mới; cần đúng protocol group membership/epoch của broker.

### 9.1. Không nhảy offset để “né” poison record

Nếu offset 11 chứa payload sai xác định, lựa chọn an toàn là **ghi durable outcome** `INVALID`/DLQ/quarantine, ghi source position và reason, sau đó cho con trỏ tiến. Nếu lỗi là timeout hạ tầng tạm thời, giữ bản ghi để retry/defer theo budget; không đánh dấu “đã xử lý” khi đầu ra chưa có nơi bền vững.

Tùy yêu cầu thứ tự, consumer có thể tạm dừng cả partition, dùng retry queue riêng hoặc xử lý xen kẽ; mỗi lựa chọn cần ngăn mất thứ tự nghiệp vụ và đếm trùng.

## 10. Các giao thức thay thế inbox/outbox

Inbox/outbox là một thiết kế hữu ích, **không phải phương án duy nhất**.

### 10.1. Transactional read–process–write trong cùng nền tảng

Một số hệ thống streaming cho phép ghi output sang topic và commit source offsets **trong một transaction tương thích**. Khi cấu hình đúng, downstream theo chế độ isolation phù hợp sẽ chỉ thấy các kết quả đã commit của transaction đó.

Điều này không tự mở rộng tới database hoặc HTTP bên ngoài. Cần xem rõ:

- Source và output topic có được transaction coordinator quản lý không?
- Consumer offset được đưa vào cùng transaction bằng cơ chế của nền tảng không?
- State store/changelog được khôi phục theo checkpoint thế nào?
- Sink ngoài có transactional connector phù hợp không?
- Điều gì xảy ra khi producer/worker bị fence hoặc rebalance?

**Transaction bên trong broker không tự đồng bộ nguyên tử với một API ngoài broker.**

### 10.2. Two-phase commit / checkpoint-aligned sink

Một streaming engine có thể phối hợp:

```text
1. Nhận và xử lý event.
2. Tạo checkpoint barrier / snapshot state.
3. Sink prepare hoặc ghi transaction chưa công bố.
4. Checkpoint hoàn tất thành công.
5. Commit output và source progress theo protocol.
6. Sau lỗi, restore state + source position phù hợp.
```

Chi tiết phụ thuộc engine/connector; không phải mọi sink hỗ trợ `prepare/commit` hoặc phục hồi transaction cũ. Cần xử lý coordinator crash, transaction timeout, fencing và việc checkpoint đã lưu nhưng một bước commit đang chờ.

### 10.3. Idempotent upsert trực tiếp

Khi source và database có ràng buộc phù hợp, consumer có thể thực hiện một transaction:

```text
INSERT eventId into applied_events if absent
UPDATE aggregate only if eventId new
COMMIT
ACK source
```

Cách này **không cần outbox** nếu **database chính là sink cuối duy nhất** và mọi thao tác cần bảo vệ đều ở trong transaction đó. Nếu sau đó còn gửi notification đến dịch vụ khác, bài toán side effect ngoài DB xuất hiện lại; có thể cần outbox.

### 10.4. Chạy lại nguyên một generation

Với batch theo manifest cố định, một lựa chọn khác là:

```text
S42 / G17 → xây output trong staging
Đủ mọi partition + đối soát → publish generation G17
Retry một partition → thay partial staging của partition đó
Không append hai lần vào báo cáo đã publish
```

“ACK input” ở đây có thể mang nghĩa **task/partition đã được coordinator accept**, không phải broker ACK từng event. Cần phân biệt hai cấp độ.

## 11. Batch: xác nhận một partition sau khi partial bền vững

Trong batch phân tán, mỗi logical partition có thể có nhiều attempt do straggler/node failure:

```text
P1#1 chậm
P1#2 chạy speculation, ghi partial staging
Coordinator ACCEPT P1#2
P1#1 trả kết quả muộn → IGNORE
```

Coordinator chỉ nên xác nhận hoàn thành logical partition nếu:

1. Partial khớp **manifest, source checksum/object version** và thuật toán.
2. Đã ghi **bền vững** vào staging.
3. Có **một winner** cho `(runId,partitionId,contractVersion)`.
4. Các bản parse/reject được đối soát theo chính sách.
5. Các side effect không bị ghi thẳng ra sink trước khi chọn winner.

Nếu chỉ 3/4 partition được accept, không được công bố báo cáo hoàn chỉnh theo manifest 4 partition. Khi hoàn tất, merge các partial, global dedup nếu cần, rồi publish generation có transaction/CAS và fencing.

### 11.1. ACK task và ACK sự kiện là hai tầng độc lập

Chọn đúng một partial cho P1 **không tự loại duplicate eventId** có mặt ở cả P1 và P2. Ngược lại, dedup global E01 **không tự bảo đảm** coordinator chỉ accept một attempt cho cùng P1.

Cần thiết kế riêng:

- **Tầng scheduler:** một kết quả được chọn mỗi logical partition.
- **Tầng dữ liệu:** mỗi event logic đóng góp theo đúng hợp đồng.
- **Tầng công bố:** một generation/report hiện hành, chống worker cũ ghi đè.

## 12. Streaming và checkpoint: không chỉ ACK một bản ghi

Một pipeline streaming có thể giữ state:

```text
sourcePosition per partition
seenEventIds / inbox
orderId → businessVersion/currentContribution
(windowStart,region) → count,sum
watermark / timers / allowed lateness
output mutation sequence / resultVersion
```

Nếu crash, chỉ restore offset mà không restore state là nguy hiểm. Chỉ restore state mà không biết offset cũng nguy hiểm.

| State sau restore | Source position sau restore | Nguy cơ |
|---|---|---|
| Có E01 | Trước E01 | Replay, phải idempotent |
| Chưa có E01 | Sau E01 | Bỏ mất đóng góp |
| Cặp nhất quán | Mốc checkpoint | Có cơ sở khôi phục đúng theo contract |

### 12.1. Event time và processing acknowledgment khác nhau

Một event có `occurredAt=09:02` nhưng tới consumer `09:17` vẫn thuộc cửa sổ event-time `[09:00,09:05)`. Việc nó có được sửa cửa sổ đã phát hay không phụ thuộc watermark, allowed lateness và resultVersion.

Không dùng `ACK offset` để suy rằng:

- Mọi event có event time trước `09:05` đã đến.
- Không còn dữ liệu trễ từ partition khác.
- Báo cáo đã thỏa **business close**.
- Kết quả `FINAL_BY_POLICY` vĩnh viễn không cần correction.

ACK nói về **tiến độ đọc/nhận trách nhiệm**, watermark nói về **mức tiến triển event time**, còn chốt nghiệp vụ nói về **quy trình dữ liệu/tài chính**.

### 12.2. Cửa sổ có thể được công bố nhiều phiên bản

Ví dụ:

```text
(window=09:00, region=Bắc)
v1 PRELIMINARY 100000
v2 ON_TIME     100000
v3 CORRECTION  150000
```

Nếu output là **snapshot/upsert**, chỉ có **v3=150000** là giá trị hiện hành; không cộng cả v1+v2+v3. Nếu output là **delta**, cần mutationId/sequence để áp dụng mỗi delta một lần. Việc redelivery từ nguồn không làm thay đổi nghĩa output.

### 12.3. Khi event đã bị coi quá hạn

Nếu pipeline từ chối một event vì `windowEnd + allowedLateness` đã qua, cần ghi durable:

```text
eventId, sourcePosition, eventTime, windowKey,
reason=TOO_LATE, amount, processingPolicyVersion
```

rồi ACK nếu hợp đồng cho phép chuyển trách nhiệm sang side output. Nếu báo cáo cần đầy đủ theo hậu kiểm, phải có **backfill/correction generation** hoặc bút toán điều chỉnh thay vì bỏ yên lặng.

## 13. Xử lý phân tán: rebalance, fencing và failover

Khi worker mất heartbeat, coordinator có thể giao lại partition cho worker khác. Worker cũ không chắc đã dừng, nên có thể xảy ra:

```text
Owner A / epoch 11 đọc P0
Coordinator chuyển P0 sang owner B / epoch 12
A tỉnh lại và cố commit offset/output cũ
```

Nếu source/sink không kiểm tra ownership/epoch, A có thể ghi đè progress hoặc output của B. Cần:

- Protocol consumer group/generation đúng với broker.
- Fencing token tăng đơn điệu hoặc một cơ chế ownership có thẩm quyền.
- CAS/conditional writes ở storage/sink theo source/business version và generation.
- Checkpoint và state transfer trong lúc rebalance.
- Idempotency theo event/mutation xuyên mọi node.
- Không xem `cancel(true)` là chứng minh RPC bên ngoài đã dừng.

### 13.1. Split brain coordinator

Nếu hai coordinator cùng tưởng mình là leader, một coordinator có thể ACK quá sớm và coordinator kia publish bản cũ. Cần leader election/storage transaction/fencing ở nơi ghi. Một `HashMap` nằm trong một leader không tự bảo vệ khi leader bị thay.

### 13.2. Đổi worker không đổi nghĩa idempotency key

Nếu E01 lần đầu xử lý trên Worker A, retry trên Worker B, hai worker phải sử dụng **cùng eventId/mutationId và cùng source snapshot/contract**. Khóa kiểu `workerId+randomUuid` tạo ở mỗi attempt thường không phù hợp.

## 14. Khi sink bị chậm: backpressure và ACK

Giả sử nguồn gửi 5.000 event/s nhưng pipeline chỉ ghi bền vững 3.000 event/s. Trong 10 phút, backlog lý tưởng hóa có thể tăng:

\[
(5000-3000)\times600=1{,}200{,}000\ \text{event}.
\]

Không thể “giải quyết” backlog bằng cách ACK mọi event trước khi ghi nếu yêu cầu không mất dữ liệu. Cần:

- **Bounded in-flight** và queue, có hạn mức byte và số bản ghi.
- **Rate limit** và concurrency limit theo tài nguyên thật.
- **Backpressure** từ sink về stage trước, từ consumer về source/broker khi có thể.
- Retry có **exponential backoff + jitter**, tổng thời gian và số lần có giới hạn.
- Giám sát retention broker; backlog lâu có thể vượt thời gian lưu.
- Outbox relay có quota và DLQ/alert cho mục tồn đọng.
- Cấu hình batch size/flush/transaction timeout theo SLA.
- Đối soát pending vs committed để biết backlog **có còn trên nơi lưu bền vững hay đã bị mất**.

**Timeout của caller không chứng minh sink chưa commit.** Nếu gọi database hay HTTP timeout, phải xử lý **outcome không xác định** bằng idempotency, tra trạng thái hoặc giao thức transaction trước khi retry.

## 15. Quản lý lỗi ở từng vị trí

### 15.1. Lỗi đầu vào

- Parse/validate sai: **invalid** bền vững, có reason.
- Dữ liệu nghiệp vụ không thuộc KPI: **filtered** có thể ACK sau khi lưu outcome theo quy định.
- Thiếu reference: **unmatched** có thể deferred hoặc rejected theo snapshot đã chốt.
- Duplicate: **không tạo đóng góp** nhưng vẫn ACK source position tương ứng.
- Conflict: **không âm thầm bỏ** nếu cùng ID payload khác; xử lý điều tra/quarantine.

### 15.2. Lỗi giữa pipeline

- Timeout join với dịch vụ ngoài: retryable nếu còn deadline và hợp đồng cho phép, không biến thành `filtered`.
- Kết quả partial mất trước commit: không ACK; tính lại.
- Lỗi transaction DB: không ACK nếu chưa xác định đã commit.
- Worker crash: source redelivery/recovery theo checkpoint; sink phải idempotent.

### 15.3. Lỗi đầu ra

- Sink trả ACK: relay có thể đánh dấu delivered.
- Sink commit nhưng ACK bị mất: relay có thể gửi lại với **mutationId cũ**, sink không áp dụng hai lần.
- Sink từ chối do quota: backoff/retry theo budget; giữ outbox bền vững.
- Sink trả conflict cùng mutationId khác payload: **dừng/cách ly**, không coi là duplicate lành tính.
- Sink trả một resultVersion cũ: conditional UPSERT phải ngăn bản cũ ghi đè bản mới.
- Quá thời hạn retention/idempotency: cần reconcile/rebuild theo generation, không tuyên bố exactly-once vô hạn.

### 15.4. Cảnh giác với side effect đa hệ thống

Nếu consumer phải vừa ghi DB, vừa gọi REST, vừa gửi email, không có transaction phân tán đáng tin thì một lần xử lý có thể hoàn thành hai tác động nhưng lỗi ở tác động thứ ba.

Dùng **outbox cho từng ý định tác động**, mutationId/idempotency tại từng nơi nhận, và một **workflow/saga/reconciliation** nếu cần bù thao tác không thể đảo ngược. Một cờ `done=true` trong database không tự khẳng định mọi hệ thống ngoài đã hoàn thành.

## 16. Đối soát không chỉ bằng tổng doanh thu

Một báo cáo có thể đúng `SUM` trên 7 sự kiện đã nhận, nhưng vẫn sai nếu nguồn có partition chưa đọc hoặc một số event hợp lệ bị loại như invalid. Phải kiểm chứng theo nhiều lớp.

### 16.1. Bất biến ở cấp nguồn

```text
sourcePositions
 = positionsAcked + positionsUnacked

Per-partition:
  committedNextOffset không vượt offset
  đầu tiên chưa có durable outcome.
```

Nếu xử lý song song, phải xét bộ đệm offset đã xử lý phía sau lỗ hổng và bảo đảm ownership/rebalance không làm mất thông tin ấy.

### 16.2. Bất biến ở cấp inbox/outbox

```text
inboxNew
 = INCLUDED + FILTERED + INVALID + UNMATCHED
 = 7 + 1 + 1 + 1 = 10

outboxCreated = INCLUDED = 7

inboxDuplicateDeliveries = 2
  (1 source redelivery E07 + 1 cross-position duplicate E02)

deliveredMutations <= outboxCreated
```

Nếu có business update/retraction, quan hệ `outboxCreated=INCLUDED` có thể không còn đúng; một event có thể phát nhiều mutation có dấu hoặc nhiều group. Bất biến phải **phù hợp với hợp đồng grain**, không áp dụng máy móc.

### 16.3. Bất biến ở cấp sink

```text
relayAttempts = sinkFirstApply + sinkDuplicateApply
              = 7 + 1 = 8

SUM(report.count) = 7
SUM(report.amount) = 430000 VND

Kết quả theo (windowStart,region):
09:00 Bắc = 150000
09:00 Nam = 140000
09:05 Bắc =  30000
09:05 Nam = 110000
```

Nếu sink nhận snapshot/correction thay vì delta, **không cộng mọi bản output lịch sử**. Hãy chọn bản có hiệu lực cao nhất theo `(groupKey,resultVersion,generation)` hoặc tiêu thụ changelog đúng semantics.

### 16.4. Những metric nên giám sát

| Metric | Ý nghĩa |
|---|---|
| `source_delivery_attempts_total` | Số lượt nhận, có thể gồm replay |
| `source_position_committed{partition}` | Tiến độ đã được nguồn xác nhận |
| `offset_gap_count` | Số khoảng trống khi xử lý concurrent trong partition |
| `inbox_new_total` | Event logic mới được ghi bền vững |
| `inbox_duplicate_total` | Redelivery/duplicate event đã ngăn |
| `inbox_conflict_total` | Cùng eventId nhưng khác fingerprint |
| `invalid/quarantine/unmatched_total` | Các nhánh không được cộng vào KPI |
| `outbox_pending_count` | Mutation đang chờ chuyển |
| `outbox_oldest_age_seconds` | Mức độ trì hoãn output |
| `relay_retry_total` | Số lần gửi lại outbox |
| `sink_applied_mutations_total` | Mutation thực sự được sink chấp nhận mới |
| `sink_duplicate_mutations_total` | Mutation retry bị loại đúng |
| `db_unknown_commit_total` | Giao dịch không rõ đã commit |
| `source_to_sink_latency_p99` | SLA từ nguồn tới kết quả hiện hành |
| `checkpoint_duration_ms` | Thời gian snapshot state và vị trí nguồn |
| `consumer_lag/watermark_lag` | Chậm nguồn và tiến triển event time |
| `published_generation` | Phiên bản báo cáo hiện hành |

Không dùng eventId hoặc mutationId làm metric label không giới hạn; đặt trong trace/log có retention và quyền truy cập phù hợp.

## 17. Bài kiểm thử lỗi bắt buộc

| Kịch bản | Cách mô phỏng | Kết quả đúng |
|---|---|---|
| Crash trước DB commit | Throw trước transaction commit | Không ACK, không có inbox/outbox, retry tạo một bản |
| Crash sau DB commit trước ACK | Throw sau transaction, không ACK | Redelivery phát hiện inbox duplicate; không ghi outbox mới |
| ACK offset cao có lỗ hổng | Xử lý offset 2 trước 1 | Source progress không vượt offset 1 |
| Duplicate ở hai source positions | Cùng E02 tại P0 và P1 | Một mutation, ACK cả hai vị trí sau durable outcome |
| Cùng eventId khác payload | Thay amount của E02 ở bản gửi lại | Conflict, không âm thầm bỏ |
| Invalid payload | Amount `"bad"` | Quarantine durable, không tạo doanh thu |
| Reference tạm thiếu | Cho bảng khách chưa cập nhật | Defer/backfill, không tùy tiện gán vùng |
| Sink commit rồi mất ACK | Relay crash sau `apply` trước `mark` | Retry không cộng hai lần |
| Sink idempotency key hết hạn | Replay sau TTL | Có chính sách giữ ID/reconcile/backfill |
| Crash khi cập nhật aggregate | Giữa insert mutationId và UPDATE sum | Transaction rollback cả hai hoặc commit cả hai |
| Nhiều relay cùng gửi một mutation | Chạy hai worker relay | Unique/CAS tại sink vẫn chỉ áp dụng một lần |
| Consumer group rebalance | Worker cũ còn xử lý | Ownership/fencing không commit offset cũ |
| Checkpoint lùi offset | Restore state cũ và replay | Không đếm trùng |
| Batch retry partition | Chạy lại một partial đã accept | Một winner, không nhân tổng |
| Join N:M | Nhân item và promotion | Không cộng doanh thu đơn hàng theo dòng nhân chéo |
| Late event sửa cửa sổ | Phát correction sau ON_TIME | Sink chọn resultVersion mới đúng |
| Backfill kết thúc sau live | G2 build từ snapshot cũ | Catch-up/CAS/fencing trước publish |
| Outbox backlog lớn | Chặn sink, nguồn vẫn gửi | Backpressure, theo dõi retention và độ trễ |
| Coordinator chết | Khởi động lại từ lưu trữ | Không mất accepted partial, inbox hoặc position |
| End-to-end đối soát | So source/inbox/outbox/sink | Đúng số event và đúng group/revenue |

## 18. Sai lầm thường gặp

1. **“Đã gọi `ack()` tức là đã xuất được kết quả.”** ACK chỉ nói về tiến độ theo protocol nguồn.
2. **“Ghi DB rồi ACK nên không thể cộng trùng.”** Vẫn có cửa sổ crash sau commit trước ACK.
3. **“ACK trước để tăng throughput.”** Có thể mất event khi worker chết trước durable output.
4. **“Ghi outbox là sink cuối đã có dữ liệu.”** Relay còn có thể đang backlog.
5. **“Relay chỉ gửi một lần.”** Mất ACK giữa relay–sink sẽ làm gửi lại.
6. **“Dùng eventId ngẫu nhiên mới cho mỗi retry.”** Làm mất khả năng idempotency.
7. **“Offset là eventId.”** Một event logic có thể xuất hiện ở nhiều offset.
8. **“Một eventId được gửi lại nhưng amount khác chỉ là duplicate.”** Đây có thể là conflict.
9. **“Đã có inbox thì không cần xử lý source offsets liên tục.”** Có thể commit vượt lỗ hổng của partition.
10. **“Cứ gặp invalid là không ACK mãi.”** Poison record có thể kẹt partition; nên có durable quarantine.
11. **“Missing reference nghĩa là lọc.”** Có thể là dữ liệu hợp lệ cần defer/backfill.
12. **“Có exactly-once trong broker thì API ngoài tự exactly-once.”** Bảo đảm không tự vượt ranh giới.
13. **“HashSet trong JVM là dedup bền vững.”** Sau restart có thể mất ID.
14. **“Một worker bị cancel thì không thể ghi nữa.”** RPC có thể đang chạy; cần fencing/conditional sink write.
15. **“Hai attempt của một partition đều tính đúng thì cộng cả hai.”** Đây là hai lần của một task logic.
16. **“Mọi bản snapshot output đều là giao dịch mới.”** Phải dùng upsert/resultVersion hoặc changelog.
17. **“ACK nguồn cho phép đóng mọi event-time window.”** Watermark và late policy là cơ chế khác.
18. **“Chỉ cần so tổng tiền toàn cục.”** Có thể thiếu nguồn, sai vùng, sai cửa sổ hoặc ghi trùng version.
19. **“Khi không rõ commit thì retry với mutation ID mới.”** Có thể nhân side effect.
20. **“Chỉ cần retry vô hạn khi sink chậm.”** Có thể tạo retry storm và vượt retention.
21. **“Lưu inbox ít ngày không ảnh hưởng.”** Replay ngoài TTL có thể bị tính mới.
22. **“Trả `SUCCESS` cho mọi exception.”** Che mất các lỗi dữ liệu hoặc giao dịch chưa commit.

## 19. Câu hỏi và bài tập vận dụng

1. Giải thích khác nhau giữa `RECEIVED`, `DB_COMMITTED`, `SOURCE_ACKED`, `OUTBOX_APPLIED` và `PUBLISHED`.
2. Vì sao ACK nguồn **trước** khi ghi bền vững có thể làm mất sự kiện?
3. Vì sao ghi sink **trước** ACK nhưng thiếu idempotency có thể cộng trùng khi crash?
4. Một client gửi transaction, mất kết nối trước khi nhận COMMIT ACK. Cần xác định trạng thái bằng cách nào trước khi retry?
5. So sánh `(partition,offset)`, `(sourceSystem,eventId)` và `mutationId`. Vì sao cần cả ba?
6. Hai bản E02 tại P0:1 và P1:4 có cùng eventId/payload. Phải tạo bao nhiêu inbox/outbox mutation và ACK bao nhiêu source positions?
7. Nếu P0:2 được xử lý trước P0:1, next committed offset nào là an toàn? Giải thích bằng tập completedAhead.
8. Trong ví dụ, vì sao có 13 delivery attempts nhưng chỉ 11 source positions và 10 inbox rows?
9. Tại sao E07 có thể được inbox lưu một lần dù client/source chưa ACK lần đầu?
10. Vì sao outbox có 7 mục nhưng relay gửi 8 lần mà sink vẫn chỉ áp dụng 7 mutation?
11. Tính lại bốn nhóm doanh thu và chứng minh tổng `430000 VND` từ bảng nguồn.
12. Nếu bỏ unique mutationId ở sink, điều gì xảy ra khi relay gửi lại E01?
13. Nếu E02 lặp với amount `90000`, code đang làm gì? Vì sao không nên tự chọn “amount mới hơn”?
14. Thiết kế transaction xử lý `INVALID_AMOUNT` sao cho có thể ACK mà không mất khả năng điều tra.
15. Khi C99 chưa có trong bảng reference vì CDC chậm, chính sách nào phù hợp hơn: ACK sau quarantine hay defer? Điều kiện nghiệp vụ nào quyết định?
16. Một consumer có offset 10,11,12,13; chỉ 10,12,13 đã commit DB. Khi nào được commit next offset=14?
17. Khi nào có thể không cần outbox mà chỉ dùng transaction inbox + aggregate ngay trên một database?
18. Vì sao Kafka transaction giữa nguồn và topic output không tự bảo đảm database ngoài đã ghi chính xác một lần?
19. Xây output contract có `resultVersion` cho cửa sổ doanh thu phát PRELIMINARY → ON_TIME → CORRECTION; làm sao tránh SUM các phiên bản?
20. Một stateful stream processor crash giữa checkpoint và commit sink. Cần khôi phục những state/offset nào để chống trùng/mất?
21. Nếu event time đã quá watermark và state cửa sổ đã bị dọn, nên ghi outcome bền vững ở đâu trước ACK?
22. Thiết kế idempotency retention khi broker lưu 7 ngày nhưng hệ thống cho phép backfill 90 ngày.
23. Worker cũ tiếp tục ghi sau rebalance. Fencing token phải được kiểm tra ở đâu?
24. Một batch có 4 partitions, chỉ 3 partial được accept. Được công bố full report hay chưa? Điều gì khác ACK của message broker?
25. Với nguồn 5000 event/s và sink 3000 event/s trong 10 phút, backlog tăng khoảng bao nhiêu? Tại sao ACK trước không phải cách bảo toàn dữ liệu?
26. Đề xuất ít nhất 12 metric để giám sát source progress, inbox/outbox, sink idempotency, checkpoint, lag và lỗi.
27. Viết một test gửi lại cùng mutationId qua hai relay song song. Ràng buộc nào đảm bảo sink không áp dụng hai lần?
28. Nếu inbox đã ghi event nhưng outbox chưa ghi, mô hình transaction nào bị vi phạm? Hậu quả là gì?
29. Vẽ state machine cho input event từ DELIVERED tới SOURCE_ACKED và output mutation từ PENDING tới APPLIED/MARKED; thêm nhánh crash/retry.
30. Đề xuất checklist để xác minh “mỗi event góp một lần” qua **source → validate → dedup → join → aggregate → sink**, ngay cả khi dữ liệu đến muộn hoặc update business version.

**Ghi nhớ:** **Phối hợp xác nhận đầu vào với ghi đầu ra** không phải chỉ chọn gọi `ack()` trước hay sau `save()`. Phải xác định **điểm đã nhận trách nhiệm bền vững**. Nếu ACK trước khi có điểm đó, dữ liệu có thể mất; nếu ghi trước ACK mà thiếu idempotency, dữ liệu có thể bị nhân. Transactional **inbox/outbox**, commit offset liên tục theo partition, sink có **mutationId duy nhất**, checkpoint và fencing giúp hệ thống chịu được retry, mất ACK và node failure. Trong **DATA_PROCESSING**, hãy kết hợp bảo đảm ấy với chuẩn hóa, lọc, join, tổng hợp, event-time windows, backpressure và đối soát theo **tập nguồn, đóng góp hợp lệ, mutation đã áp dụng và kết quả hiện hành**, không nhầm nhiều lần giao nhận với nhiều giao dịch nghiệp vụ.
