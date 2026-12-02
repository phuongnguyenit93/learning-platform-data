# Tách bản ghi lỗi lặp lại khỏi luồng xử lý chính

> **Chương:** Lỗi và khôi phục  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Nhận diện bản ghi gây lỗi lặp lại (*poison record/poison message*), phân biệt lỗi dữ liệu vĩnh viễn với lỗi hạ tầng tạm thời, thiết kế retry hữu hạn và tuyến cách ly (*quarantine/dead-letter*) có thể kiểm toán; tiếp tục xử lý dữ liệu hợp lệ mà không bỏ sót nguồn, không ghi lặp đầu ra và không đánh dấu sai tiến độ. Vận dụng Java Collections và Stream API để mô phỏng luồng, rồi mở rộng sang batch, streaming và hệ phân tán.

Một pipeline nhận các sự kiện thanh toán theo thứ tự. Bản ghi đầu tiên hợp lệ; bản ghi thứ hai có trường amount là chuỗi **abc**. Worker parse lỗi, consumer không xác nhận offset, broker giao lại **chính bản ghi đó**. Nếu mã cứ thử lại ngay mà không phân loại nguyên nhân, partition có thể đứng lại vô hạn ở cùng một message: những thanh toán hợp lệ phía sau bị chặn, số lượt retry tăng và sink cũng bị quá tải.

Giải pháp không phải “bỏ qua tất cả lỗi”. Cần **đưa bản ghi không thể xử lý theo chính sách ra khỏi đường xử lý chính một cách bền vững, có lý do và có khả năng sửa/phát lại**, đồng thời giữ an toàn cho source progress và kết quả nghiệp vụ.

**Trọng tâm:** Cách ly một bản ghi gây lỗi lặp lại để giải phóng luồng chính **chỉ được xem là thành công khi bản ghi ấy vẫn có dấu vết, có nơi chịu trách nhiệm xử lý tiếp và tiến độ nguồn không vượt quá tác động chưa được bảo đảm**.

## 1. “Bản ghi lỗi lặp lại” nghĩa là gì?

Cần phân biệt ít nhất ba hiện tượng:

- **Poison record:** Chính nội dung/schema của bản ghi không được processor hiện tại chấp nhận; thử lại cùng payload, code và cấu hình thường vẫn lỗi. Ví dụ amount=abc, timestamp không đúng ISO, thiếu khóa bắt buộc.
- **Repeated transient failure:** Bản ghi hợp lệ, nhưng một dependency đang lỗi, bị rate limit hoặc request timeout. Việc thử lại có thể hữu ích **nếu** có deadline, backoff và idempotency.
- **Replay/duplicate:** Cùng event logic được giao lại do cơ chế at-least-once hoặc nguồn thực sự phát lại. Có thể hoàn toàn hợp lệ, không phải poison; cần dedup/inbox ở ranh giới nghiệp vụ.

Bản ghi gây lỗi có thể xuất hiện nhiều lần do hai nguyên nhân khác nhau:

1. **Một source position được giao lại:** Topic P0 offset 102 cứ được broker gửi lại vì consumer không commit được quyết định xử lý.
2. **Nhiều source positions cùng mang một logical event hoặc cùng kiểu lỗi:** Các bản sao cùng eventId, hoặc nhiều hàng của một file có schema không tương thích.

Cả hai đều cần điều tra, nhưng **không được đồng nhất offset với eventId**: offset nhận diện vị trí nguồn; eventId nhận diện sự kiện logic theo hợp đồng. Hai offset khác nhau có thể là replay, còn một offset duy nhất có thể bị giao lại nhiều attempts.

### Ví dụ một partition bị kẹt

~~~text
Partition payments/0:
  offset 100 -> E01, amount=100.00 -> SUCCESS
  offset 101 -> E02, amount=abc    -> PARSE_ERROR
  offset 102 -> E03, amount=40.00  -> chờ
  offset 103 -> E04, amount=25.00  -> chờ

Nếu không có quarantine:
  poll 101 -> parse error -> no commit -> poll 101 -> ...
~~~

Nếu hệ thống cho phép cách ly E02 bền vững, ghi quyết định đã xử lý offset 101 rồi tiếp tục đọc offset 102, partition không cần bị khóa vĩnh viễn. Nhưng việc cho phép **đi tiếp** không có nghĩa ta đã sửa hoặc chấp nhận E02 thành thanh toán hợp lệ.

## 2. Phân loại lỗi trước khi chọn hành động

| Lỗi/tình huống | Ví dụ | Có nên retry ngay? | Cách xử lý thường phù hợp |
| --- | --- | --- | --- |
| Sai định dạng vĩnh viễn | amount=abc | Không | Quarantine có reason và raw reference |
| Thiếu trường bắt buộc | eventId rỗng | Không với cùng payload | Cách ly, liên hệ nguồn hoặc schema evolution |
| Enum/đơn vị ngoài contract | currency không hỗ trợ | Không nếu lỗi contract | Tách nhánh unsupported/invalid theo policy |
| Validation nghiệp vụ có thể dự kiến | status=PENDING không thuộc PAID metric | Không | FILTER/ROUTE, không gán lỗi hệ thống |
| HTTP 429/rate limit | Sink giới hạn request | Có, theo Retry-After | Backoff + jitter + retry budget |
| HTTP 503/outage ngắn | DB hoặc API tạm lỗi | Có thể | Bounded retry, circuit breaker, defer |
| Client timeout sau DB COMMIT | ACK bị mất | Chỉ nếu an toàn | Tra operation key hoặc retry idempotent |
| Hai bản cùng eventId, payload khác | E01=100 và E01=90 | Không tự chọn | Conflict side output hoặc version-resolution policy |
| Bản replay y hệt | E01 được giao hai lần | Không phải lỗi dữ liệu | Already-applied/REPLAY, không nhân effect |
| Thiếu dimension nhưng nguồn sẽ cập nhật | SKU chưa có catalog | Tùy SLA | Pending/deferred enrichment, không bịa category |
| Code bug làm mọi bản lỗi | NullPointerException hàng loạt | Không nên cách ly toàn nguồn như poison | Dừng/deploy fix, giữ nguồn để replay |
| State store corrupt/không restore | Checkpoint lỗi | Không phải lỗi một record | Dừng operator và khôi phục state |
| Worker bị cancel | Shutdown/rebalance | Không tự retry trong worker cũ | Propagate cancellation, chuyển ownership an toàn |

**Không catch mọi Exception rồi coi là INVALID_INPUT.** Việc nuốt lỗi database, thiếu quyền hoặc bug logic có thể làm hàng nghìn bản hợp lệ bị chuyển vào DLQ thay vì báo một incident hạ tầng.

Ngược lại, không thử lại một bản chắc chắn không parse được hàng nghìn lần chỉ để cuối cùng phát hiện vẫn là chuỗi abc.

### Hai nhãn bắt buộc tách biệt

- **Error class:** PERMANENT_DATA, TRANSIENT_DEPENDENCY, CONTRACT_CONFLICT, UNKNOWN_OUTCOME, SYSTEM_FATAL, CANCELLED.
- **Processing decision:** COMMITTED, FILTERED, QUARANTINED, RETRY_DEFERRED, FAILED_RUN, REPLAY.

Một error class có thể dẫn đến nhiều quyết định tùy chính sách. Ví dụ lỗi dữ liệu không hợp lệ có thể làm dừng **cả batch** nếu báo cáo đòi đủ 100% thanh toán, thay vì quarantine từng hàng và tiếp tục.

## 3. Vì sao retry vô hạn làm giảm độ tin cậy?

~~~mermaid
flowchart TD
    A["Một bản ghi lỗi tại đầu partition"] --> B["Worker parse / gọi sink"]
    B --> C["Exception"]
    C --> D{"Phân loại & giới hạn retry?"}
    D -- "Không" --> E["Retry ngay cùng bản ghi"]
    E --> B
    E --> F["Lag, log, CPU, I/O tăng"]
    F --> G["Bản hợp lệ phía sau không tiến"]
    D -- "Có" --> H{"Lỗi dữ liệu hay tạm thời?"}
    H -- "Dữ liệu vĩnh viễn" --> I["Quarantine bền vững"]
    H -- "Dependency tạm thời" --> J["Backoff / defer có ngân sách"]
    I --> K["Xác nhận quyết định & tiến độ an toàn"]
    J --> L["Retry khi đủ điều kiện"]
~~~

Một poison message có thể dẫn đến:

- **Head-of-line blocking:** Những events đứng sau trong cùng partition không được xử lý.
- **Retry amplification:** Một logical record sinh hàng nghìn attempts.
- **Resource exhaustion:** CPU parse, network, threads và log giữ tài nguyên vô ích.
- **Duplicate effect:** Nếu lỗi xảy ra sau khi sink đã commit, retry có thể ghi hai lần.
- **Checkpoint starvation:** Một source position chưa được giải quyết ngăn frontier tiến.
- **Noise:** Log chứa cùng stack trace, che nguyên nhân chính hoặc sự cố mới.
- **Dữ liệu bị “giải quyết” sai:** Một catch rộng rồi ack mà không lưu quyết định làm mất cơ hội sửa dữ liệu.

**Không có một số lần retry cố định phù hợp cho mọi lỗi.** Với lỗi parser chắc chắn theo cùng schema, có thể quarantine ngay. Với lỗi mạng tạm, vài attempts kèm backoff hợp lý. Với hệ thống lỗi diện rộng, cần circuit breaker/admission control thay vì chỉ tăng maxAttempts.

## 4. Mô hình ba tầng: Luồng chính, luồng hoãn và luồng cách ly

Một thiết kế rõ ràng tách:

1. **Main processing path:** Chuẩn hóa, validate, lọc, dedup, biến đổi, aggregate và ghi sink cho bản hợp lệ.
2. **Retry/deferred path:** Bản hợp lệ nhưng chưa thể hoàn tất vì lỗi có khả năng phục hồi; được giữ bền vững với deadline, attempts và nextEligibleAt.
3. **Quarantine/dead-letter path:** Bản cần điều tra/sửa hoặc đã hết chính sách xử lý; có source identity, reason, payload reference và khả năng replay có kiểm soát.

~~~mermaid
flowchart TD
    S["Source event"] --> V["Decode + validate + classify"]
    V -->|"Valid"| M["Main transform / dedup / sink"]
    V -->|"Permanent data error"| Q["Quarantine / DLQ"]
    M -->|"Commit success"| A["Safe source progress"]
    M -->|"Transient failure"| R["Retry policy: budget / backoff"]
    R -->|"Có thể thử tiếp"| M
    R -->|"Đã tới ngưỡng hoãn"| D["Durable deferred task"]
    Q --> X["Durable decision / audit"]
    D --> Y["Durable retry ownership"]
    X --> A
    Y --> A
    Q --> O["Investigate + repair + controlled replay"]
~~~

**Không phải mọi lỗi bị cách ly đều là dead-letter cuối cùng.** Một bản thiếu catalog có thể nằm trong pending queue chờ dimension tới. Bản sai schema có thể vào quarantine. Một task đã hết thời hạn tương tác có thể bị defer sang batch reconciliation. Cách đặt tên nhánh phải phản ánh ý nghĩa thật.

### Khi nào được rời khỏi main path?

Chỉ khi có một trong các bằng chứng:

- Tác động nghiệp vụ đã được commit idempotently.
- Một quyết định FILTERED/REPLAY hợp lệ đã được ghi theo hợp đồng.
- Dữ liệu lỗi đã được bàn giao bền vững vào quarantine.
- Công việc hoãn đã được giao bền vững cho retry queue có chủ sở hữu, SLA và recovery.
- Toàn bộ job/partition được giữ FAILED để retry từ ranh giới an toàn mà không ack vượt dữ liệu.

Nếu quarantine sink đang lỗi, việc bỏ bản ghi khỏi memory rồi commit offset không phải một bàn giao an toàn.

## 5. Source key, business key và failure fingerprint

Một bản ghi cần nhiều loại khóa khác nhau:

| Khóa | Ví dụ | Dùng để |
| --- | --- | --- |
| Source identity | (topic,partition,offset) | Đối soát ACK/cursor và redelivery |
| Logical event identity | (tenantId,eventId) | Ngăn ghi nghiệp vụ lặp |
| Processing contract version | (schemaVersion,ruleVersion) | Biết parser/logic nào đã từ chối |
| Quarantine decision key | (sourceIdentity,ruleVersion,decisionType) | Không tạo nhiều bản cách ly cho cùng quyết định |
| Retry task key | (sourceIdentity,stage,operationVersion) | Retry giữ identity qua attempts |
| Attempt ID | (taskKey,attemptNo) | Truy vết số lần thử, không làm output key |
| Failure fingerprint | (reasonCode,stage,exceptionClass,parserVersion) | Nhóm các lỗi giống nhau để phân tích |

**Không dùng failure fingerprint để dedup thanh toán.** Hai giao dịch khác nhau đều có amount=abc có thể có cùng fingerprint lỗi nhưng vẫn phải có **hai** quyết định quarantine theo source identity.

Ngược lại, một source position bị giao lại nhiều lần nên không tạo hàng nghìn bản DLQ độc lập nếu nội dung và policy không đổi. Dùng stable decision key ở nơi lưu quarantine.

### Cùng eventId nhưng payload khác

Nếu event E01 đã có canonical amount=100.00, một thông điệp khác mang E01 và amount=90.00 là **conflict**, không phải replay y hệt. Cần lưu chi tiết để điều tra hoặc thực hiện version-resolution theo hợp đồng cập nhật.

Chọn “bản đến trước” hoặc “bản đến cuối” theo thứ tự worker hoàn tất có thể gây sai kết quả không xác định khi chạy nhiều nút.

### Không giữ raw payload trong metric label

Event data có thể nhạy cảm. ReasonCode nên là giá trị hữu hạn như NON_NUMERIC_AMOUNT, MISSING_ID, CONFLICT_EVENT_ID. Payload có thể lưu một tham chiếu được bảo vệ bằng ACL, mã hóa và retention, không in toàn bộ vào log/metric.

## 6. Chính sách quyết định theo từng giai đoạn xử lý

Một bản ghi có thể lỗi ở parser, validator, join, sink hoặc tại thời điểm checkpoint. Không thể áp một retry policy chung cho tất cả.

| Stage | Lỗi cụ thể | Quyết định gợi ý | Điều kiện để tiếp tục |
| --- | --- | --- | --- |
| Decode | JSON invalid, thiếu field | QUARANTINE_DATA | Lưu raw reference/reason bền vững |
| Normalize | Amount sai định dạng | QUARANTINE_DATA | Ghi schemaVersion/parserVersion |
| Filter | PENDING hợp lệ ngoài PAID report | FILTERED | Quyết định route bền vững theo policy |
| Dedup | Cùng ID/payload | REPLAY | Không sinh thêm hiệu lực |
| Dedup | Cùng ID, payload khác | CONFLICT | Không tự chọn số tiền |
| Join | Chưa có dimension được kỳ vọng sẽ tới | RETRY_DEFERRED/PENDING | Pending state/TTL và deadline |
| Join | Dimension match nhiều rows | DATA_QUALITY_FAILURE | Dừng hoặc quarantine theo hợp đồng |
| Aggregate | Overflow, unit mismatch | DATA_QUALITY_FAILURE | Không publish tổng sai |
| Sink | 429/503/connection error | RETRYABLE | Idempotent key, deadline, backoff |
| Sink | Timeout sau commit có thể xảy ra | UNKNOWN_OUTCOME | Tra kết quả hoặc retry idempotent |
| Checkpoint | Không ghi được state/progress | OPERATOR_FAILURE | Không ack vượt ranh giới bền vững |
| Quarantine sink | Không ghi được bản lỗi | DELIVERY_FAILURE | Không “skip” input mà chưa có handoff |
| Publish | Một shard bắt buộc chưa hoàn tất | INCOMPLETE_RESULT | Giữ staging, không publish final |

**Giao thức phải nêu rõ nhánh nào là bắt buộc.** Ví dụ audit quyết định INVALID có thể là phần không thể thiếu để cho phép source progress tiến; một side metric optional bị lỗi thì có thể không cần giữ cả partition.

### Retry tổng bao nhiêu lần?

Một policy thực dụng có thể kết hợp:

- Lỗi dữ liệu rõ: tối đa **một lượt phân loại**, rồi quarantine nếu không có dependency ngoài.
- Lỗi tạm: tối đa **3 attempts** trong một operation; exponential backoff có jitter.
- Nếu chưa hoàn tất: chuyển RETRY_DEFERRED với nextEligibleAt và durable ownership; không coi là INVALID.
- Có **global retry budget** và concurrency limit để không đẩy dependency đang lỗi vào retry storm.
- Có deadline, max age và circuit breaker; sau ngưỡng cần escalated/manual review hoặc batch reconciliation theo policy.

Các con số là **ví dụ giảng dạy**, không phải mặc định cho mọi hệ.

## 7. Fixture: Luồng chính tiến tiếp dù có bản ghi hỏng

Nguồn ví dụ là một partition duy nhất, bắt đầu từ offset **0**. Mỗi bản ghi có một source position khác nhau, nhưng eventId E01 xuất hiện hai lần do replay logic. Output là các thanh toán PAID bằng USD.

| Offset | eventId | status | amount | currency | Kết quả |
| ---: | --- | --- | ---: | --- | --- |
| 0 | E01 | PAID | 100.00 | USD | COMMITTED |
| 1 | E02 | PAID | abc | USD | QUARANTINED:NON_NUMERIC_AMOUNT |
| 2 | E03 | PAID | 40.00 | USD | COMMITTED sau hai lỗi sink tạm |
| 3 | E04 | PENDING | 80.00 | USD | FILTER_STATUS |
| 4 | E01 | PAID | 100.00 | USD | REPLAY, không cộng lại |
| 5 | E05 | PAID | -5.00 | USD | QUARANTINED:NON_POSITIVE_AMOUNT |
| 6 | E06 | PAID | 25.00 | USD | COMMITTED |
| 7 | E07 | PAID | 20.00 | USD | RETRY_DEFERRED do sink chưa phục hồi |
| 8 | E08 | PAID | 30.00 | EUR | FILTER_CURRENCY |
| 9 | E09 | PAID | 10.00 | USD | COMMITTED |

Để làm rõ hai loại “lặp”, ta còn mô phỏng **giao lại chính source position offset 1** sau khi E02 đã được quarantine. Lần giao lại ấy phải trả **ALREADY_DECIDED** và **không thêm một bản quarantine mới**. Nó không được coi là một source record mới ở offset 10.

### Đối soát sau một lượt xử lý

| Nhánh | Số source records |
| --- | ---: |
| COMMITTED mới | 4 |
| REPLAY cùng business eventId tại offset khác | 1 |
| QUARANTINED do lỗi dữ liệu | 2 |
| FILTER_STATUS | 1 |
| FILTER_CURRENCY | 1 |
| RETRY_DEFERRED | 1 |
| **Tổng source positions** | **10** |

\[
10=4+1+2+1+1+1.
\]

Sink đã commit bốn khoản PAID unique:

\[
100+40+25+10=175{,}00\ \mathrm{USD}.
\]

E07=20.00 chưa được ghi thành công; tổng PAID duy nhất **nếu sau đó xử lý được E07** sẽ là 195.00 USD. Không được công bố 175.00 là báo cáo final đầy đủ khi E07 còn pending.

### Contiguous commit frontier

Nếu các quyết định ở offset 0–6 đã được lưu bền vững và offset 7 vẫn DEFERRED **chưa có handoff durable**, thì next safe contiguous offset là **7**, dù offsets 8 và 9 đã xử lý xong.

~~~text
offset 0 .. 6: terminal decisions safely committed
offset 7     : deferred, no durable handoff
offset 8 .. 9: terminal decisions, but frontier cannot jump
safeNextOffset = 7
~~~

Một consumer có thể xử lý records phía sau trong RAM hoặc ghi kết quả idempotent, nhưng không thể chỉ lấy **max processed offset = 9** và commit nextOffset=10. Làm vậy có thể bỏ sót E07 khi restart.

Nếu E07 được bàn giao vào retry queue **bền vững** bằng một protocol phù hợp, nó có thể được xem là đã chuyển quyền trách nhiệm, và frontier có thể tiến khi các records 8–9 cũng hoàn tất bền vững. Khi đó E07 vẫn có nghĩa vụ xử lý ở retry subsystem, không phải SUCCESS.

## 8. Thiết kế tuyến cách ly bằng các quyết định tường minh

Một processor không nên “xử lý lỗi” bằng cách chỉ ghi log rồi tiếp tục. Hãy biểu diễn kết quả của từng source position thành **quyết định có kiểu**:

~~~text
COMMITTED        : hiệu lực nghiệp vụ mới đã xác nhận
REPLAY           : cùng eventId/payload đã được áp, không cộng lại
FILTER_STATUS    : dữ liệu hợp lệ nhưng không thuộc nhánh PAID
FILTER_CURRENCY  : dữ liệu hợp lệ nhưng ngoài nhánh USD
QUARANTINED      : dữ liệu hỏng đã có quyết định cách ly bền vững
RETRY_DEFERRED   : phụ thuộc tạm lỗi, event còn trách nhiệm xử lý
FAILED_RUN       : không thể đạt ranh giới an toàn; giữ để phục hồi
~~~

**RETRY_DEFERRED không phải một quyết định cuối** nếu chưa có nơi lưu bền vững. Trong một job/consumer, nó chỉ có thể được đánh dấu là *đã bàn giao an toàn* khi retry subsystem thực sự sở hữu event và có thể tiếp tục xử lý sau crash.

### Quy trình quyết định

1. Kiểm tra **source identity** có quyết định đã commit trong inbox/decision store hay chưa.
2. Decode và validate schema; lỗi permanent thành quarantine decision theo policy.
3. Phân loại status/currency; bản hợp lệ nhưng không thuộc nhánh vẫn có route/reason.
4. Kiểm tra logical eventId của thanh toán; cùng payload là REPLAY, khác payload là CONFLICT.
5. Ghi fact/sink nghiệp vụ với idempotency key.
6. Nếu dependency lỗi, áp retry hữu hạn, deadline, budget và backoff.
7. Khi hết điều kiện thử ngay, **defer bền vững** hoặc giữ source progress chưa commit.
8. Chỉ tiến frontier/ACK khi mọi ranh giới trước đó được giải quyết an toàn.

Không phải mọi hệ cần một bảng duy nhất chứa tất cả trạng thái, nhưng **mỗi quyết định phải truy được**: “source position này đi đâu, theo rule nào và ai chịu trách nhiệm xử lý tiếp?”.

### Cách chuyển từ poison loop sang xử lý tiếp

~~~mermaid
sequenceDiagram
    participant S as Source partition
    participant W as Worker
    participant Q as Quarantine store
    participant D as Decision/progress store
    S->>W: Offset 101, E02 amount=abc
    W->>W: Parse -> PERMANENT_DATA
    W->>Q: PutIfAbsent stable quarantine key
    Q-->>W: Durable confirm
    W->>D: Record terminal QUARANTINED decision
    D-->>W: Durable confirm
    W->>S: Ack/advance safe position per protocol
    S->>W: Offset 102, E03 valid
    W->>W: Continue main processing
~~~

Sơ đồ trên là **mô hình khái niệm**. Hai ghi Q và D **không tự nguyên tử** nếu nằm ở hai hệ khác nhau. Nếu crash giữa chúng, cần **at-least-once delivery, idempotent PutIfAbsent, retry và reconcile**. Khi Q/D nằm trong cùng DB transaction, có thể ghi một bản quyết định cùng quarantine metadata và progress atomically. Nếu nguồn broker khác DB, không được gọi đó là exactly-once end-to-end chỉ vì một transaction DB đã commit.

## 9. Java 17: Cách ly poison records, nhận diện redelivery và giữ frontier

Ví dụ sau mô phỏng các quyết định ở phần 7 bằng **Java Collections và Stream API**. Đây là một **trình diễn trong RAM** để hiểu logic, không phải kết nối broker, DLQ và checkpoint production.

Những điểm cần quan sát:

- Một **SourceKey** định danh source partition/offset; redelivery cùng source position không tạo một quyết định quarantine thứ hai.
- Một **eventId** định danh payment logic; E01 xuất hiện ở offset 0 và 4, nhưng chỉ một fact được commit.
- E02/E05 sai dữ liệu được cách ly, không gửi xuống business sink.
- E03 được mô phỏng lỗi sink tạm hai lần rồi thành công.
- E07 gặp lỗi sink qua cả ba attempts, được đánh dấu RETRY_DEFERRED và **không có quyết định nguồn cuối**.
- E08/E09 vẫn có thể được tính trong mô phỏng, nhưng safe frontier **không vượt qua offset 7**.
- Các kết quả được kiểm chứng bằng groupingBy, reducing và đối chiếu state.
- Full jitter và sleep được minh họa với vài mili giây; **random timing không ảnh hưởng kết quả nghiệp vụ**, nhưng môi trường thật cần budget/timeout tổng, scheduler và retry queue bền vững.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;
import java.util.stream.Collectors;

public class QuarantinePoisonRecordsDemo {
    enum Outcome {
        COMMITTED,
        REPLAY,
        QUARANTINED,
        FILTER_STATUS,
        FILTER_CURRENCY,
        RETRY_DEFERRED,
        ALREADY_DECIDED
    }

    record SourceKey(String stream, int partition, long offset) {}

    record Raw(
        SourceKey source,
        String eventId,
        String statusText,
        String amountText,
        String currencyText
    ) {}

    record Normalized(
        String eventId,
        String status,
        String currency,
        BigDecimal amount
    ) {}

    record Payment(String eventId, BigDecimal amount) {}

    record Decision(Outcome outcome, String reason) {}

    record SavedDecision(Raw original, Decision decision) {}

    record QuarantineRecord(
        SourceKey source,
        String eventId,
        String reasonCode
    ) {}

    static final class DataError extends IllegalArgumentException {
        private final String reasonCode;

        DataError(String reasonCode) {
            super(reasonCode);
            this.reasonCode = reasonCode;
        }

        String reasonCode() {
            return reasonCode;
        }
    }

    static String required(String value, String reason) {
        if (value == null || value.isBlank()) {
            throw new DataError(reason);
        }
        return value.trim();
    }

    static Normalized normalize(Raw raw) {
        Objects.requireNonNull(raw, "raw");
        Objects.requireNonNull(raw.source(), "source");

        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(
            raw.statusText(), "MISSING_STATUS"
        ).toUpperCase(Locale.ROOT);

        String currency = required(
            raw.currencyText(), "MISSING_CURRENCY"
        ).toUpperCase(Locale.ROOT);

        if (!Set.of("PAID", "PENDING").contains(status)) {
            throw new DataError("UNSUPPORTED_STATUS");
        }
        if (!Set.of("USD", "EUR").contains(currency)) {
            throw new DataError("UNSUPPORTED_CURRENCY");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(required(
                raw.amountText(), "MISSING_AMOUNT"
            )).setScale(2, RoundingMode.UNNECESSARY);
        } catch (NumberFormatException ex) {
            throw new DataError("NON_NUMERIC_AMOUNT");
        } catch (ArithmeticException ex) {
            throw new DataError("INVALID_AMOUNT_SCALE");
        }

        if (amount.signum() <= 0) {
            throw new DataError("NON_POSITIVE_AMOUNT");
        }

        return new Normalized(id, status, currency, amount);
    }

    static final class TemporarySinkFailure extends Exception {
        TemporarySinkFailure(String message) {
            super(message);
        }
    }

    static final class DemoSink {
        private final Map<String, Payment> committed =
            new TreeMap<>();

        private final Map<String, Integer> attemptCounts =
            new HashMap<>();

        private int totalCalls;

        boolean upsert(Payment payment)
                throws TemporarySinkFailure {
            totalCalls++;
            int current = attemptCounts.merge(
                payment.eventId(), 1, Integer::sum
            );

            // Sink của E03 hết lỗi sau hai lần.
            if (payment.eventId().equals("E03")
                    && current <= 2) {
                throw new TemporarySinkFailure(
                    "503: temporary unavailable"
                );
            }

            // E07 tiếp tục thất bại trong toàn fixture.
            if (payment.eventId().equals("E07")) {
                throw new TemporarySinkFailure(
                    "429: rate limited"
                );
            }

            Payment existing = committed.putIfAbsent(
                payment.eventId(), payment
            );

            if (existing != null
                    && !existing.equals(payment)) {
                throw new IllegalStateException(
                    "CONFLICT_EVENT_ID: " + payment.eventId()
                );
            }

            // true = insert mới; false = replay giống hệt.
            return existing == null;
        }

        Map<String, Payment> snapshot() {
            return Map.copyOf(committed);
        }

        int totalCalls() {
            return totalCalls;
        }
    }

    static final class Processor {
        private final DemoSink sink = new DemoSink();

        // Trong production: dùng durable decision/inbox store.
        private final Map<SourceKey, SavedDecision> finalized =
            new HashMap<>();

        // Trong production: dùng durable quarantine/DLQ store.
        private final Map<SourceKey, QuarantineRecord> quarantine =
            new LinkedHashMap<>();

        // Trong production: retry queue bền vững.
        private final Map<SourceKey, Raw> deferred =
            new LinkedHashMap<>();

        private int retryCalls;

        Decision finalizeSource(Raw raw, Decision decision) {
            finalized.put(
                raw.source(), new SavedDecision(raw, decision)
            );
            deferred.remove(raw.source());
            return decision;
        }

        Decision handle(Raw raw)
                throws InterruptedException {
            Objects.requireNonNull(raw, "raw");

            SavedDecision previous = finalized.get(raw.source());
            if (previous != null) {
                if (!previous.original().equals(raw)) {
                    throw new IllegalStateException(
                        "SOURCE_POSITION_CONFLICT: " + raw.source()
                    );
                }
                return new Decision(
                    Outcome.ALREADY_DECIDED, "SOURCE_REDELIVERY"
                );
            }

            Normalized value;
            try {
                value = normalize(raw);
            } catch (DataError badData) {
                QuarantineRecord record = new QuarantineRecord(
                    raw.source(),
                    raw.eventId(),
                    badData.reasonCode()
                );
                quarantine.putIfAbsent(raw.source(), record);

                // Mô phỏng decision + quarantine trong RAM.
                return finalizeSource(
                    raw,
                    new Decision(
                        Outcome.QUARANTINED,
                        badData.reasonCode()
                    )
                );
            }

            if (value.status().equals("PENDING")) {
                return finalizeSource(
                    raw,
                    new Decision(
                        Outcome.FILTER_STATUS, "NOT_PAID"
                    )
                );
            }

            if (!value.currency().equals("USD")) {
                return finalizeSource(
                    raw,
                    new Decision(
                        Outcome.FILTER_CURRENCY, "NOT_USD"
                    )
                );
            }

            Payment payment = new Payment(
                value.eventId(), value.amount()
            );

            // Tổng cộng ba attempts tối đa; không lặp vô hạn.
            for (int attempt = 1; attempt <= 3; attempt++) {
                if (Thread.currentThread().isInterrupted()) {
                    throw new InterruptedException(
                        "Processor cancelled"
                    );
                }

                if (attempt > 1) {
                    retryCalls++;
                }

                try {
                    boolean newEffect = sink.upsert(payment);
                    return finalizeSource(
                        raw,
                        new Decision(
                            newEffect
                                ? Outcome.COMMITTED
                                : Outcome.REPLAY,
                            newEffect
                                ? "NEW_PAYMENT"
                                : "ALREADY_APPLIED"
                        )
                    );
                } catch (TemporarySinkFailure failure) {
                    if (attempt == 3) {
                        deferred.put(raw.source(), raw);
                        // Chưa finalize source position.
                        return new Decision(
                            Outcome.RETRY_DEFERRED,
                            "TRANSIENT_SINK_EXHAUSTED"
                        );
                    }

                    // Full jitter rất nhỏ để minh họa, không
                    // phải scheduler vận hành production.
                    long capMs = 5L << (attempt - 1);
                    long pauseMs = ThreadLocalRandom
                        .current().nextLong(capMs + 1);
                    Thread.sleep(pauseMs);
                }
            }

            throw new AssertionError("Unreachable");
        }

        long contiguousSafeNextOffset() {
            long next = 0L;
            while (finalized.containsKey(
                    new SourceKey("payments", 0, next))) {
                next++;
            }
            return next;
        }

        Map<SourceKey, QuarantineRecord> quarantine() {
            return Map.copyOf(quarantine);
        }

        Map<SourceKey, Raw> deferred() {
            return Map.copyOf(deferred);
        }

        Map<String, Payment> committed() {
            return sink.snapshot();
        }

        int sinkCalls() {
            return sink.totalCalls();
        }

        int retryCalls() {
            return retryCalls;
        }
    }

    static Raw r(
            long offset, String id, String status,
            String amount, String currency) {
        return new Raw(
            new SourceKey("payments", 0, offset),
            id, status, amount, currency
        );
    }

    public static void main(String[] args)
            throws InterruptedException {
        List<Raw> source = List.of(
            r(0, "E01", "PAID",    "100.00", "USD"),
            r(1, "E02", "PAID",    "abc",    "USD"),
            r(2, "E03", "PAID",    "40.00",  "USD"),
            r(3, "E04", "PENDING", "80.00",  "USD"),
            r(4, "E01", "PAID",    "100.00", "USD"),
            r(5, "E05", "PAID",    "-5.00",  "USD"),
            r(6, "E06", "PAID",    "25.00",  "USD"),
            r(7, "E07", "PAID",    "20.00",  "USD"),
            r(8, "E08", "PAID",    "30.00",  "EUR"),
            r(9, "E09", "PAID",    "10.00",  "USD")
        );

        Processor processor = new Processor();

        List<Decision> decisions = new ArrayList<>();
        for (Raw raw : source) {
            decisions.add(processor.handle(raw));
        }

        // Cùng offset 1 được giao lại từ broker:
        // Không sinh thêm một bản quarantine.
        Decision again = processor.handle(source.get(1));

        Map<Outcome, Long> counts = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::outcome,
                () -> new EnumMap<Outcome, Long>(
                    Outcome.class
                ),
                Collectors.counting()
            ));

        BigDecimal committedTotal =
            processor.committed().values().stream()
                .map(Payment::amount)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );

        if (decisions.size() != 10
                || counts.get(Outcome.COMMITTED) != 4
                || counts.get(Outcome.REPLAY) != 1
                || counts.get(Outcome.QUARANTINED) != 2
                || counts.get(Outcome.FILTER_STATUS) != 1
                || counts.get(Outcome.FILTER_CURRENCY) != 1
                || counts.get(Outcome.RETRY_DEFERRED) != 1
                || again.outcome() != Outcome.ALREADY_DECIDED
                || processor.quarantine().size() != 2
                || processor.deferred().size() != 1
                || processor.sinkCalls() != 10
                || processor.retryCalls() != 4
                || processor.contiguousSafeNextOffset() != 7
                || committedTotal.compareTo(
                    new BigDecimal("175.00")
                ) != 0) {
            throw new AssertionError(
                "Isolation or accounting failed"
            );
        }

        System.out.println("sourceRecords=" + source.size());
        System.out.println("outcomes=" + counts);
        System.out.println(
            "sameOffsetRedelivery=" + again.outcome()
        );
        System.out.println(
            "quarantineEntries=" + processor.quarantine().size()
        );
        System.out.println(
            "deferredEntries=" + processor.deferred().size()
        );
        System.out.println(
            "sinkCalls=" + processor.sinkCalls()
            + ", retries=" + processor.retryCalls()
        );
        System.out.println(
            "committedTotal=" + committedTotal
        );
        System.out.println(
            "safeNextOffset="
            + processor.contiguousSafeNextOffset()
        );
    }
}
~~~

Kết quả trọng tâm kỳ vọng (thứ tự các nhãn trong EnumMap theo khai báo enum):

~~~text
sourceRecords=10
outcomes={COMMITTED=4, REPLAY=1, QUARANTINED=2, FILTER_STATUS=1, FILTER_CURRENCY=1, RETRY_DEFERRED=1}
sameOffsetRedelivery=ALREADY_DECIDED
quarantineEntries=2
deferredEntries=1
sinkCalls=10, retries=4
committedTotal=175.00
safeNextOffset=7
~~~

### Tại sao bài học này không kết thúc bằng “đã xử lý hết 10 bản ghi”?

- Chương trình đã **đưa ra quyết định tạm cho 10 source positions**, nhưng **E07 chưa được ghi sink**.
- Quarantine của E02/E05 nằm **trong RAM**, không bền vững qua process crash.
- Source frontier bằng 7 chỉ là phép tính minh họa từ Map quyết định đã finalize; **chưa phải broker ACK thật**.
- Khi nguồn giao lại offset 1 trong cùng tiến trình, việc đã có SavedDecision giúp không tạo quarantine record thứ ba. Trong production phải có inbox/decision store bền vững mới giữ được tính chất đó sau restart.
- Có tổng **10 sink calls**, trong đó **6 primary calls** từ các source messages hợp lệ cần gọi sink và **4 retries**: E03 hai retry, E07 hai retry.
- Các thanh toán unique đã commit là E01, E03, E06, E09, tổng 175.00. E07=20.00 vẫn pending, không được cộng như đã thành công.
- Một replay E01 tại offset 4 được xác nhận nhờ eventId, khác với **source redelivery** offset 1 được xác nhận nhờ SourceKey.

### Những gì Java Stream API có và không có

Ví dụ dùng Stream API để đếm nhánh và reduce tổng **trên các collections hữu hạn**. Nó **không phải** engine streaming:

- Không có broker consumer group, offset commit hoặc checkpoint.
- Không có transactional DLQ, durable retry queue, external sink.
- Không có backpressure, watermark, keyed state restore.
- Không có fencing khi worker cũ mất quyền.
- Không bảo đảm exactly-once effect qua nhiều tiến trình.

Ví dụ minh họa **hợp đồng phân loại và bất biến**, không triển khai cơ chế persistence/commit thực. Không copy nguyên hàm finalizeSource bằng hai thao tác Map in-memory để thay cho transaction DB trong production.

## 10. Từ bản demo sang giao thức cách ly bền vững

Ở production cần định nghĩa **một atomic boundary** cho “bản này đã được cách ly, có thể tiến source progress”.

### Trường hợp một database quản lý decision/quarantine

Nếu output business, quarantine, inbox và cursor đều trong **một relational database có transaction**, có thể tổ chức một transaction logic:

~~~text
BEGIN TRANSACTION
  upsert source_decision by (source,partition,offset,ruleVersion)
  if invalid:
      insert quarantine record by stable decision key
  if accepted:
      insert canonical event by logical event key
      update aggregate/outbox if truly new
  update safe contiguous cursor only for resolved ranges
COMMIT
~~~

Cần unique constraints, xử lý conflict và isolation phù hợp. Với hai commits đồng thời cùng logical key, không chỉ kiểm tra “chưa có” rồi insert ở một bước không nguyên tử; sử dụng database constraints/transaction và phát hiện xung đột.

### Trường hợp broker nguồn và DLQ khác hệ

Không có transaction chung một cách mặc định. Một protocol thực tế có thể là:

1. Nhận source message với source position cố định.
2. Tạo quarantine message có **stable key** và đầy đủ provenance.
3. Gửi đến DLQ có xác nhận bền vững theo cơ chế producer/broker thích hợp.
4. Chỉ sau khi nhận xác nhận và có phương án chống trường hợp ACK mơ hồ, commit tiến độ nguồn.
5. Nếu crash sau DLQ publish nhưng trước source ACK, bản gốc được giao lại; producer/consumer hoặc DLQ sink phải idempotent theo source decision key.
6. Nếu DLQ publish thất bại, **không ack nguồn** như đã cách ly thành công.

**Producer idempotence của broker không nhất thiết dedup được hai lần publish có operation identity giống nhau qua hai producer sessions khác nhau.** Cần xác định phạm vi bảo đảm thật của nền tảng hoặc dùng bảng inbox/outbox/transactional integration.

### Handoff sang durable retry queue

Nếu một valid event chưa thể ghi business sink vì dependency lỗi, có thể chuyển sang retry queue thay vì chặn partition:

~~~text
BEGIN durable handoff
  create deferred task keyed by original source identity
  store immutable payload reference + nextEligibleAt + attempts
  transfer ownership to retry subsystem
  mark original source position resolved-by-handoff
COMMIT/HANDOFF CONFIRMATION
~~~

**Resolved-by-handoff không phải COMMITTED business effect.** Báo cáo cuối phải tính cả số deferred tasks chưa giải quyết; không publish “hoàn tất 100%” chỉ vì mọi source offsets đã có quyết định chuyển giao.

## 11. Thiết kế bản ghi quarantine/DLQ có thể điều tra và sửa

Một bản cách ly cần **nhiều hơn exception.message**. Nó phải trả lời:

- Bản nào lỗi, từ nguồn nào và ở vị trí nào?
- SchemaVersion, ruleVersion và processor build nào đã xử lý?
- Stage, reasonCode và errorClass là gì?
- Payload gốc hoặc tham chiếu bất biến có còn dùng để replay được không?
- Có bao nhiêu attempts; lần thử mới nhất đã xảy ra khi nào?
- Ai được quyền sửa/phát lại và điều kiện đánh dấu RESOLVED là gì?

### Ví dụ schema metadata

~~~yaml
quarantineKey: payments-p0-o1-validate-v3
source:
  stream: payments
  partition: 0
  offset: 1
logicalEventId: E02
schemaVersion: payment-v3
ruleVersion: paid-usd-v2
processorBuild: example-build-17
stage: NORMALIZE
reasonCode: NON_NUMERIC_AMOUNT
errorClass: PERMANENT_DATA
deliveryAttemptCount: 1
payloadReference: secure-immutable-object-reference
payloadHash: sha256-of-canonical-raw-bytes
status: QUARANTINED
replayStatus: NOT_REQUESTED
~~~

Bản trên **chỉ là cấu trúc minh họa**, không phải dữ liệu thật của một sự cố. Timestamp, mã build và phiên bản phải lấy từ môi trường vận hành, không điền giá trị tưởng tượng rồi coi là bằng chứng kiểm toán.

### Payload đầy đủ hay tham chiếu?

| Cách lưu | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Payload inline trong DLQ | Dễ replay độc lập | Broker storage lớn, dữ liệu nhạy cảm |
| Tham chiếu object bất biến | Lưu payload lớn, quyền riêng biệt | Link hết hạn/object bị xóa |
| Payload redacted + hash | Giám sát an toàn hơn | Không đủ để replay |
| Payload mã hóa + checksum | Replay và kiểm toán chính xác | Quản lý khóa, retention và phân quyền |

Nếu payload chỉ còn trong broker retention vài ngày mà đội vận hành thường điều tra một tuần sau, **source offset không còn đủ để khôi phục dữ liệu**. Cần retention phù hợp hoặc immutable snapshot khác.

Không đặt raw payload, token, customer identifier hoặc dữ liệu nhạy cảm vào metric labels. Quarantine có thể chứa input chưa được tin cậy, nên cần kiểm tra kích thước, phân quyền, mã hóa, audit truy cập và hạn chế thao tác replay.

### Các vòng đời retention khác nhau

Tách TTL của:

- Payload và metadata quarantine, phục vụ điều tra/replay.
- Inbox/source-decision key, tránh tạo bản cách ly lặp lại khi redelivery.
- Dedup state của eventId, tránh nhân effect khi replay dữ liệu đã sửa.
- Retry/deferred task, cần chính sách deadline và escalation.
- Audit history theo yêu cầu nghiệp vụ.

Không dùng một TTL chung mà không xét replay horizon, quy định bảo quản dữ liệu và khả năng correction lịch sử.

## 12. Quy trình sửa, xác thực và phát lại bản đã cách ly

Một bản quarantine có ích khi có tuyến phục hồi rõ ràng; nhưng replay không được biến cùng payment thành hai thanh toán.

~~~mermaid
flowchart TD
    Q["Quarantined record"] --> I["Inspect reason/source/rule"]
    I --> D{"Dữ liệu sai hay processor lỗi?"}
    D -- "Processor/config bug" --> F["Fix code/config with version"]
    D -- "Invalid payload" --> G["Repair from authoritative source"]
    F --> V["Validate with new rule"]
    G --> V
    V --> R["Create controlled replay task"]
    R --> S["Idempotent processing/staging"]
    S --> C{"Business effect present?"}
    C -- "Same effect" --> A["Mark already applied"]
    C -- "New valid effect" --> B["Commit effect/correction"]
    C -- "Conflict" --> X["Hold for manual review"]
    A --> Z["Close quarantine with audit"]
    B --> Z
    X --> I
~~~

### Các bước xử lý

1. Chọn tập quarantine theo source identity, reasonCode, schemaVersion và khoảng dữ liệu rõ ràng.
2. Giữ bản gốc bất biến; tạo bản sửa hoặc sự kiện correction có provenance.
3. Kiểm tra bằng chứng từ nguồn authoritative và quyền phê duyệt nếu cần.
4. Chạy lại validate/normalize với ruleVersion đích được chốt.
5. Phân biệt **replay cùng event** với **update/correction** thay đổi nội dung.
6. Tạo replay task có id ổn định, actor, deadline và immutable source reference.
7. Ghi business effect idempotent, phát hiện conflict theo eventId/version.
8. Đối soát accepted, rejected, replay, sum và coverage.
9. Chỉ chuyển quarantine sang RESOLVED khi có bằng chứng output đã commit hoặc có quyết định terminal được phép.

### Ví dụ sửa amount từ nguồn đáng tin

E02 có amount=abc. Giả sử điều tra xác nhận từ nguồn gốc rằng amount đúng là **40.00 USD**, ta tạo bản sửa:

~~~text
Original:
  sourcePosition=payments/0/1
  eventId=E02
  amountText=abc
  decision=QUARANTINED

Repair:
  repairId=REP-001
  originalSourcePosition=payments/0/1
  correctedAmount=40.00 USD
  evidenceReference=verified-source-reference
  targetRuleVersion=paid-usd-v3
  action=REPROCESS_WITH_PROVENANCE
~~~

Nếu E02 được commit mới một lần, tổng 175.00 USD ở fixture tăng thành **215.00 USD**. Nếu sau đó E07=20.00 USD cũng được ghi thành công, tổng theo các payment PAID unique hợp lệ sẽ đạt **235.00 USD**.

**Không tự suy ra amount=abc thành 40.00** khi không có bằng chứng. Con số này chỉ minh họa quy trình sửa có thông tin mới. Nếu chưa xác minh được, bản ghi phải tiếp tục ở quarantine hoặc cần escalation.

### Một parser chạy không lỗi chưa chứng minh kết quả đúng

Code mới có thể đọc thành công payload nhưng áp sai currency hoặc version dimension. Sau mỗi replay cần kiểm tra identity, amount, status, join cardinality, tổng theo key, source cutoff và side effects; không chỉ xác nhận không còn exception.

### Replay topic và offset mới

Nếu gửi bản đã sửa vào một replay topic, nó nhận **source position mới**. Vẫn cần liên kết originalSourceKey và business eventId để giữ lineage. Không dựa vào offset mới để coi đó là payment độc lập chưa từng xuất hiện.

## 13. Batch: Cách ly dòng lỗi nhưng giữ độ đầy đủ của job

Trong batch, một poison record có thể khiến cả file được thử lại liên tục. Một file 1.000 dòng, 997 hợp lệ và 3 dòng amount không parse được có thể được xử lý theo hai hợp đồng khác nhau:

| Hợp đồng | Cách xử lý | Trạng thái cuối |
| --- | --- | --- |
| **Strict all-or-nothing** | Ghi staging, phát hiện 3 lỗi, không publish final | FAILED/REQUIRES_FIX |
| **Tolerant with quarantine** | Ghi 997 bản hợp lệ, cách ly bền vững 3 bản, công bố coverage | PARTIAL hoặc SUCCESS_WITH_QUARANTINE theo contract |

**Không mặc nhiên gọi 997/1000 là xử lý hoàn tất 100%.** Một báo cáo tài chính phải đủ tất cả khoản bắt buộc có thể yêu cầu fail cả batch; dashboard vận hành có thể cho phép số partial được gắn nhãn rõ.

### Ranh giới chunk

Nếu file chia chunk [0,100), [100,200), ...:

- Chỉ đánh dấu chunk COMMITTED khi mọi source row trong chunk có terminal decision bền vững hoặc handoff an toàn.
- Với strict report, staging có thể được ghi trước nhưng không được publish khi còn invalid chưa sửa.
- Với tolerant report, công bố cùng raw/valid/quarantined counts, tỷ lệ coverage và scope.
- Không retry toàn file chỉ vì một dòng poison chắc chắn sai.
- Khi retry chunk, giữ stable chunk identity, tránh append lại dữ liệu đã commit.
- Nếu một dòng lỗi có quan hệ order/entity với các dòng sau, cần kiểm tra tính toàn vẹn trước khi cho nhánh chính tiến tiếp.

### Chunk bị lỗi giữa file

| Chunk | Source range | State |
| --- | --- | --- |
| C0 | [0,100) | COMMITTED |
| C1 | [100,200) | QUARANTINE_WRITE_FAILED |
| C2 | [200,300) | COMMITTED |
| C3 | [300,400) | STAGED |

C1 chưa có quyết định bền vững, nên contiguous frontier vẫn là **100**, không phải 300. Metadata có thể giữ C2 đã commit để reuse, nhưng không được lấy max committed end làm safe cursor và bỏ C1.

### Java Collections và Stream API cho thống kê lỗi

Sau khi tạo một **Decision** cho từng row, có thể dùng:

~~~java
Map<Outcome, Long> counts = decisions.stream()
    .collect(Collectors.groupingBy(
        Decision::outcome,
        () -> new EnumMap<Outcome, Long>(Outcome.class),
        Collectors.counting()
    ));
~~~

Không viết một hàm map gặp Exception rồi trả null, sau đó filter(Objects::nonNull) và gọi số còn lại là đầu vào đầy đủ. Cần side output reason/source location cho bản invalid. Khi dùng parallelStream, không cập nhật một ArrayList hoặc HashMap dùng chung không thread-safe trong callback; dùng collector hoặc sink có giao thức concurrency phù hợp.

## 14. Streaming: Poison record và committed offset của partition

Trong nguồn log phân vùng, offset thường chỉ có nghĩa **trong từng partition**. Không sử dụng offset của partition 0 để suy ra progress của partition 1.

~~~text
Partition 0:
  100 COMMITTED
  101 QUARANTINED (durable)
  102 COMMITTED
  103 RETRY_DEFERRED (chưa có durable handoff)
  104 FILTERED (durable)

Safe nextOffset = 103, not 105
~~~

Một consumer có thể xử lý nhiều offsets song song nhưng phải giữ **committed ranges/decisions** để không nhảy qua offset 103 còn pending. Nếu consumer duy trì thứ tự partition, có thể pause đúng partition đó trong khi các partitions khác vẫn tiến.

### Bản ghi bị cách ly có thể ảnh hưởng các sự kiện sau

Với quy trình CREATE → UPDATE → CANCEL trên cùng entity, một CREATE bị lỗi nhưng UPDATE vẫn được áp ngay có thể tạo trạng thái không tồn tại về mặt nghiệp vụ.

Cần phân biệt:

- **Independent events:** Có thể handoff poison rồi xử lý tiếp.
- **Keyed state phụ thuộc predecessor:** Tạm giữ riêng các event cùng entity cho đến khi prerequisite được giải quyết.
- **Strict ordered workflow:** Phải dừng phạm vi liên quan hoặc có correction/compensation được thiết kế.
- **Optional side branch:** Có thể tiếp tục nhánh độc lập nhưng vẫn giữ quyết định/tiến độ nhất quán.

**Cách ly một event không chứng minh tất cả events phía sau đủ điều kiện cập nhật state.**

### Consumer rebalance và redelivery

Khi worker A mất quyền sở hữu partition, worker B có thể nhận lại offset đã có quarantine decision nhưng chưa ACK. B cần nhận diện **ALREADY_DECIDED** nhờ durable inbox/sourceKey, không ghi thêm bản DLQ hoặc tự áp business effect mới.

Worker cũ có thể vẫn gửi side output sau khi bị revoke. Cần fencing/lease/epoch hoặc idempotent constraints ở sink để ngăn các quyết định mâu thuẫn.

### Checkpoint của micro-batch

Một micro-batch có 1.000 records, trong đó ba invalid. Map/filter xong chưa có nghĩa đủ để commit checkpoint. Phải bảo đảm main outputs, quarantine side outputs, keyed state và source positions theo giao thức của engine và sinks thực tế.

Nếu main sink có transaction với framework nhưng DLQ ở một hệ khác, **checkpoint PASS không tự chứng minh mọi DLQ records đã lưu bền vững**. Cần protocol handoff/retry riêng.

### Quarantine sink đang lỗi

Khi quarantine sink không hoạt động, có thể cần pause source thay vì ack vô điều kiện. Khi sink hồi phục, worker cần retry **ghi quyết định cách ly**, không nhất thiết retry phép parse của cùng poison record hàng nghìn lần.

## 15. Late events, JOIN và lỗi schema là những trục khác nhau

Một event cần side output không nhất thiết là poison:

- **Late event:** Hợp lệ nhưng eventTime cũ so với watermark; có thể cần correction/backfill.
- **Malformed timestamp:** Không parse được eventTime; lỗi dữ liệu schema.
- **Missing JOIN match:** Reference chưa đến hoặc chưa đủ hiệu lực; có thể pending.
- **Conflicting update:** Source version/payload mâu thuẫn, cần resolution.
- **Replay:** Cùng event logic được gửi lại, không được cộng hai lần.

### Cửa sổ đã chốt

Một payment PAID hợp lệ có eventTime 09:04 và đến sau khi window [09:00,09:05) final theo policy. Nó phải theo **late side output hoặc correction**, không được gắn reason NON_NUMERIC_AMOUNT chỉ vì đến muộn.

Nếu amount=abc, đó vẫn là lỗi parse bất kể window đã final hay chưa. Ghi reasonCode theo đúng bản chất để đội vận hành sửa được.

### Chờ dimension khác với retry một poison record

Một fact hợp lệ với productId=SKU-7 có thể chưa JOIN được nếu catalog cập nhật chậm. Có thể giữ pending keyed state, deadline/TTL và deferred enrichment thay vì tự đặt category giả rồi cho qua.

Ngược lại, nếu fact JOIN khớp **hai dimension rows** cùng valid-time interval, kết quả có thể nhân đôi tiền. Đây là vi phạm cardinality của reference, không nên chữa bằng việc retry JOIN vô hạn.

### Các TTL không bằng nhau

Window state có thể xóa sau final, nhưng identity của payment vẫn cần bảo vệ xuyên replay horizon. Một replay sau 24 giờ không được biến thành giao dịch mới chỉ vì window state cleanup sau vài phút. Giữ durable fact store/inbox key hoặc quy trình reconciliation thích hợp.

## 16. Phân tán: Ngăn nhiều worker tạo trùng quyết định cách ly

Trong một hệ nhiều node, cùng source position có thể bị xử lý song song do rebalance, timeout hoặc speculative execution. Hai worker có thể phân loại cùng reasonCode nhưng DLQ chỉ append sẽ có hai bản cách ly.

Stable decision key có thể là:

~~~text
decisionKey = (
  sourceNamespace,
  topicOrFile,
  partitionOrChunk,
  sourcePosition,
  ruleVersion,
  decisionType
)
~~~

Tính idempotent của quarantine write giúp hai attempts tạo **một quyết định logic** trong cùng phạm vi policy. Khi parser/ruleVersion thay đổi hoặc bản lỗi đã được sửa, tạo recovery revision có lineage thay vì overwrite kết quả điều tra cũ.

### Lease và fencing

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Worker A epoch12
    participant B as Worker B epoch13
    participant Q as Quarantine store
    A->>C: Timeout / lease lost
    C->>B: Assign partition epoch13
    B->>Q: Put decision for offset101
    Q-->>B: Durable confirmation
    A->>Q: Late write with epoch12
    Q-->>A: Reject stale epoch or idempotent duplicate
    B->>C: Commit safe progress
~~~

Chỉ đưa epoch vào message không đủ nếu **nơi nhận không kiểm tra token**. Sink/state store phải áp unique/version checks hoặc fencing thực sự.

### Khi nâng cấp parser

Một record INVALID ở schema v1 có thể trở thành hợp lệ ở v2. Cần giữ lịch sử:

~~~text
sourceKey=payments/0/101
decision(v1)=QUARANTINED/NON_NUMERIC_AMOUNT
decision(v2)=COMMITTED_AFTER_VERIFIED_REPAIR
businessEffectKey=(tenant,eventId,operationVersion)
~~~

Quarantine decision history và business effect identity khác nhau. Bản sửa phải liên kết về bản gốc, phân biệt replay đúng nghĩa với một correction/update hợp lệ.

### Retry budget toàn cụm

Nếu mỗi worker retry 100 lần mỗi phút, tăng 5 lên 50 workers có thể tạo tổng retry traffic gấp mười khi capacity DB không đổi. Cần global/per-dependency retry budget, bounded concurrency, backpressure và circuit breaker.

**Quarantine bảo vệ main path khỏi poison; giới hạn transient retries bảo vệ dependency khỏi retry storm.** Cả hai vẫn phải giữ event identity, source progress và side effects nhất quán.

## 17. Metrics và cảnh báo để biết poison đã thực sự được cách ly

Không nên chỉ đo số exception. Một hệ thống có thể “ghi nhận rất nhiều lỗi” nhưng không cho biết có bao nhiêu **source records riêng biệt** đang chặn tiến độ hoặc đã được chuyển giao an toàn.

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| source_records_seen_total | Source positions đã được nhận | Redelivery có thể khiến attempts > unique positions |
| source_redeliveries_total | Cùng source identity được giao lại | Khác replay cùng eventId ở offset khác |
| business_replay_total | Logical eventId đã được áp trước đó | Không phải poison record |
| validation_invalid_total{reason} | Lỗi dữ liệu theo reason | Giữ nhãn có cardinality hữu hạn |
| quarantine_decisions_total{reason} | Quyết định cách ly được ghi thành công | Không tính cùng sourceKey nhiều lần |
| quarantine_delivery_attempts_total | Số lần gửi tới DLQ/quarantine | Có thể lớn hơn decisions unique |
| quarantine_write_failures_total | Lỗi ghi/quyết định cách ly | Nguy cơ không thể advance source |
| quarantine_pending_count | Số bản đang chờ sửa | Phải có age/owner |
| quarantine_oldest_age_seconds | Bản chưa giải quyết lâu nhất | Phát hiện không ai xử lý |
| quarantine_replayed_total | Số replay jobs đã được thực hiện | Không mặc nhiên thành công |
| quarantine_resolved_total | Số bản đã đóng sau xác minh | Cần bằng chứng business effect |
| retry_attempts_total | Attempts bổ sung vì transient failure | Không lẫn với poison redelivery |
| retry_deferred_count | Công việc hợp lệ chưa xử lý được | Không coi là invalid |
| retry_budget_exhausted_total | Hết năng lực retry ngay | Cần backlog/recovery policy |
| source_safe_next_offset | Ranh giới tiến độ bền vững | Không lấy fetched max |
| source_partition_lag | Độ chậm của main path | Poison có thể chặn chỉ một partition |
| dlq_storage_bytes | Dung lượng payload/metadata | Có quota và retention |
| checkpoint_failures_total | Checkpoint không thành công | Phát hiện state/progress thiếu |
| sink_idempotent_replays_total | Write trùng được nhận diện | Đừng cộng doanh thu lần hai |
| failure_classification_unknown_total | Lỗi chưa được phân loại | Nên alert trước khi auto quarantine |

### Đọc đúng các con số từ fixture

Trên 10 source positions:

\[
N_{\mathrm{source}}=
4\ \mathrm{COMMITTED}
+1\ \mathrm{REPLAY}
+2\ \mathrm{QUARANTINED}
+1\ \mathrm{FILTER\_STATUS}
+1\ \mathrm{FILTER\_CURRENCY}
+1\ \mathrm{DEFERRED}
=10.
\]

- Có **2 quarantine decisions unique**: E02 ở offset 1, E05 ở offset 5.
- Khi offset 1 được gửi lại lần nữa, có **thêm một source delivery attempt**, nhưng **không tăng số bản cách ly unique**.
- Có 1 business replay E01 ở offset 4; khác với source redelivery offset 1.
- Có **10 sink calls**: 6 primary calls từ các source records đi tới business sink và 4 retry calls.
- Có **1 deferred record** E07; nếu chưa có durable handoff thì source frontier dừng tại **nextOffset 7**.
- Giá trị thanh toán đã commit là **175.00 USD**, không phải tổng dự kiến sau repair/retry.

**Không gọi một bản poison “đã xử lý thành công nghiệp vụ” chỉ vì quarantine delivery đã thành công.** Đó là quyết định vận hành cho phép tách khỏi main path, không phải tạo ra một payment fact hợp lệ.

### Cảnh báo khi nào?

Kết hợp nhiều tín hiệu để phân biệt sự cố:

1. Cùng sourceKey bị giao lại quá nhiều lần, consumer lag của partition tăng.
2. Quarantine unique count tăng đột biến sau deploy schema/rule mới.
3. Quarantine write fail và safe frontier không tiến.
4. Nhiều source positions có cùng reason/fingerprint, gợi ý producer schema drift.
5. Retry amplification tăng trong khi sink goodput giảm; khả năng lỗi hạ tầng đang bị ngụy trang thành poison.
6. Bản quarantine quá lâu chưa được phân công hoặc replay task đã thất bại nhiều lần.
7. Source offsets đã ACK nhưng không tìm được durable decision/side output: **incident mất dấu vết dữ liệu**.
8. Consumer rebalance lặp, stale workers cố ghi và conflict decisions tăng.

Không dùng eventId hoặc nguyên payload làm nhãn metric tự do vì cardinality cao và nguy cơ lộ dữ liệu. Chi tiết theo source identity nên nằm trong audit logs có phân quyền.

## 18. Ma trận kiểm thử: Không mất dữ liệu, không kẹt luồng, không nhân effect

Chỉ test “ném exception” chưa đủ. Cần chứng minh **decision, resource lifecycle, source progress, sink effect** đều đúng khi lỗi lặp lại và khi hệ thống phục hồi.

| Test case | Đầu vào/tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Dòng đầu hợp lệ | E01=100.00 | Một payment mới |
| Poison amount=abc | E02 ở offset 1 | Quarantine NON_NUMERIC_AMOUNT |
| Dòng số tiền âm | E05=-5.00 | Quarantine NON_POSITIVE_AMOUNT |
| PENDING hợp lệ | E04 | FILTER_STATUS, không DLQ |
| EUR ngoài nhánh USD | E08 | FILTER_CURRENCY, không gắn invalid |
| Replay logical payment | E01 ở offsets 0 và 4 | Một business effect, offset 4 REPLAY |
| Giao lại cùng source position | Offset 1 sau quarantine | ALREADY_DECIDED; không thêm DLQ |
| Cùng source position, payload khác | Offset 1 nhưng content thay đổi | Báo SOURCE_POSITION_CONFLICT |
| Cùng eventId, amount khác | E01=100 rồi E01=90 | Không tự coi duplicate; báo conflict/update policy |
| E03 sink lỗi 2 lần | 503,503,success | 3 calls; 2 retries; một effect |
| E07 sink lỗi cả 3 attempts | 429/503 liên tục | RETRY_DEFERRED, không final source |
| Retry budget bằng 0 | Sink transient failure | Không gửi lại vô hạn; giữ pending |
| Retry-After lớn hơn deadline | Server yêu cầu đợi | Handoff/defer, không ngủ không giới hạn |
| Parser gặp bug mới | Exception hệ thống ở mọi records | Dừng operator; không đẩy cả nguồn vào quarantine |
| Quarantine store timeout | E02 invalid nhưng DLQ không ack | Không commit source như đã cách ly |
| DLQ đã commit nhưng ACK mất | Cùng source redelivery | Idempotent decision key, một quarantine logic |
| Crash giữa DLQ và progress store | Hai hệ không có chung transaction | Resume/handoff an toàn, không mất source |
| Source ACK trước durable handoff | Gây crash đúng khoảng hở | Test phát hiện nguy cơ mất event |
| E07 deferred chưa bền vững | Offset 7, offsets 8/9 đã xong | Frontier vẫn là 7 |
| E07 durable handoff | Retry queue đã nhận trách nhiệm | Source có thể tiến theo protocol, business vẫn pending |
| Chunk giữa file lỗi | C1 pending, C2 committed | Frontier không vượt C1 |
| Required entity event bị cách ly | CREATE rồi UPDATE | Không tự áp UPDATE sai predecessor |
| Side metric optional lỗi | Main payment success | Phụ thuộc policy, không ép cancel tất cả |
| Hai workers cùng sourceKey | Concurrent decision write | Một quyết định logic, conflict được quản lý |
| Worker cũ sau rebalance | Epoch cũ gửi late write | Fencing/version check từ chối |
| SchemaVersion mới | Record từng invalid thành valid | Replay có provenance; giữ audit cũ |
| Window đã final | Late valid payment | Late/correction side output, không gán poison |
| Join missing reference | Dimension chưa tới | Pending/timeout policy, không bịa dimension |
| Source snapshot bị thay | File cũ đã ghi đè | Không resume bằng row index cũ không kiểm tra |
| DLQ retention hết hạn | Payload đã bị xóa | Alert mất khả năng replay, có retention policy |
| Poison count tăng sau deploy | 90% messages invalid | Dừng xem là lỗi từng record, điều tra schema drift |
| Toàn nguồn offline | Dependency outage | Circuit breaker/backpressure, không DLQ hàng loạt |
| Backfill E02 đã sửa | Có evidence 40.00 USD | Commit một lần, tổng 215.00 |
| Retry E07 sau phục hồi | Commit thêm 20.00 USD | Tổng 235.00 nếu E02 đã sửa |
| Crash sau sink commit/trước ACK | E01 được phát lại | Một business effect nhờ idempotency |

### Bất biến 1 — Bảo toàn nguồn theo nhánh

Với fixture:

\[
10=4\ \mathrm{newCommitted}+1\ \mathrm{replay}
+2\ \mathrm{quarantined}+2\ \mathrm{filtered}
+1\ \mathrm{deferred}.
\]

Một bản có thể đi qua nhiều **delivery attempts**, nhưng được ghi ở đúng một **primary processing outcome** tại lần thống kê này.

### Bất biến 2 — Quarantine quyết định có khóa ổn định

Với sourceKey K ở cùng ruleVersion:

\[
\mathrm{quarantinePut}(K);
\mathrm{quarantinePut}(K)
\Longrightarrow
\text{một quyết định logic}.
\]

Điều này đòi unique constraint/idempotent write ở nơi lưu quarantine; một List.append không có bảo vệ không thỏa mãn.

### Bất biến 3 — Safe cursor không vượt khoảng chưa giải quyết

Với các offsets 0..9 và offset 7 chưa terminal:

\[
\mathrm{safeNextOffset}=7.
\]

Nếu đã có durable handoff cho offset 7 và mọi quyết định khác bền vững, frontier có thể tiến tới 10 theo source protocol. Đây là **trách nhiệm đã chuyển giao**, không phải thanh toán E07 đã ghi thành công.

### Bất biến 4 — Thanh toán không nhân vì retry

Bốn khoản đã ghi:

\[
100+40+25+10=175\ \mathrm{USD}.
\]

Không cộng offset 4 (replay E01) thêm 100. Nếu sửa E02 bằng bằng chứng mới và commit 40, tổng thành 215; sau khi E07 hoàn thành và commit thêm 20, tổng thành 235. Không gộp các bước này thành một “kết quả cuối” nếu chưa xảy ra.

### Bất biến 5 — So baseline và recovery trên cùng input scope

Một run không lỗi của tất cả payment facts hợp lệ có thể cho tổng khác run đã có quarantine/deferred vì **tập accepted khác nhau**. Phải so trên cùng snapshot, ruleVersion, repair decisions và cutoff; hoặc đối soát thêm quarantine/deferred side outputs.

## 19. Bài thực hành theo độ khó tăng dần

### Bài 1 — Phân biệt poison, transient và replay

Với các ví dụ amount=abc, HTTP 503, cùng eventId được gửi lại, missing JOIN dimension, status=PENDING và state store corrupt, hãy gán error class, decision type và chính sách retry.

**Đạt khi:** Không gọi mọi dữ liệu chưa vào payment aggregate là poison; không retry permanent lỗi vô hạn.

### Bài 2 — Chạy Java 17 fixture

Chạy QuarantinePoisonRecordsDemo. Đổi vị trí E02 và E05 nhưng giữ source positions nhất quán với bộ dữ liệu mới, sau đó so outcome counts và tổng đã commit.

**Đạt khi:** Quarantine counts/logic vẫn chính xác, nguồn có source identity ổn định và các invariants rõ ràng.

### Bài 3 — Thử source redelivery

Gọi lại Processor.handle cho Raw ở offset 1 sau lần xử lý đầu. Thêm một lần gọi cho offset 1 nhưng amountText khác.

**Đạt khi:** Bản giống hệt trả ALREADY_DECIDED, không tạo thêm quarantine; payload khác gây SOURCE_POSITION_CONFLICT.

### Bài 4 — Thiết kế durable quarantine

Thay Map in-memory bằng bảng quyết định và quarantine có unique key. Mô phỏng crash sau insert quarantine nhưng trước progress, và sau progress nhưng trước insert quarantine trong một thiết kế lỗi.

**Đạt khi:** Nhìn ra khoảng hở; thiết kế transaction hoặc at-least-once + idempotent handoff không làm mất bản ghi.

### Bài 5 — Retry hữu hạn với backoff/jitter

Giữ E03 fail hai lần rồi thành công; E07 fail suốt. Bổ sung retry budget theo dependency và Retry-After tối thiểu.

**Đạt khi:** E07 vẫn deferred, không bị gắn INVALID; không có vòng lặp tạo attempts vô hạn.

### Bài 6 — Chia batch thành chunk

Chia 400 rows thành bốn chunks; cho một dòng invalid thuộc C1 nhưng DLQ sink bị lỗi, còn C2 đã commit.

**Đạt khi:** Chỉ ra frontier không vượt C1, biết cách reuse C2 và không publish final report thiếu shard/dòng bắt buộc.

### Bài 7 — Phát lại sau sửa dữ liệu

Theo evidence mới, sửa E02 từ amount=abc thành 40.00 và xử lý qua replay task có provenance. Sau đó cho E07 ghi thành công.

**Đạt khi:** Giá trị đã commit qua các bước là 175 → 215 → 235 USD, không cộng E01 replay, và quarantine có status RESOLVED chỉ sau validation.

### Bài 8 — Streaming event-time và thứ tự entity

Một CREATE của order O01 bị quarantine, UPDATE của O01 theo sau. Trong một partition khác, một payment đến muộn sau window final.

**Đạt khi:** Biết khi nào phải chặn cùng business key; không nhầm late event với malformed event.

### Bài 9 — Hai workers cùng xử lý một source position

Worker A đang gửi DLQ rồi mất lease; worker B nhận lại partition, ghi quyết định thành công; A gửi ACK muộn. Thiết kế fencing và unique decision key.

**Đạt khi:** Chỉ có một quarantine decision logic, không nhảy source offset sai và không cho stale worker ghi đè revision.

### Bài 10 — Monitoring và runbook

Thiết kế dashboard phân biệt source redeliveries, business replays, quarantine unique count, DLQ delivery attempts, safe offset, retry deferred backlog và sink committed facts. Đặt alert nếu một reasonCode tăng mạnh sau deploy.

**Đạt khi:** Có hành động xử lý sự cố nguồn/schema drift, backpressure phù hợp và khả năng truy vết để sửa/replay có kiểm soát.

## 20. Checklist tách bản ghi lỗi lặp lại an toàn

- [ ] Phân biệt poison record, repeated transient failure và replay/duplicate.
- [ ] Phân biệt source position, logical eventId và business entity/version.
- [ ] Ghi errorClass, stage, reasonCode và rule/schema version.
- [ ] Không retry dữ liệu sai định dạng rõ ràng vô hạn.
- [ ] Không nuốt lỗi hạ tầng hoặc code bug rồi gán INVALID_INPUT hàng loạt.
- [ ] Xác định strict, tolerant, partial và mức completeness trước khi chạy.
- [ ] Có quyết định tường minh COMMITTED/REPLAY/FILTERED/QUARANTINED/DEFERRED.
- [ ] Dùng stable source decision key khi ghi quarantine, chống DLQ duplicates.
- [ ] Cùng sourceKey nhưng payload khác phải được xem là source conflict.
- [ ] Same eventId nhưng canonical payload khác phải có conflict/version policy.
- [ ] Quarantine có source identity, payload reference/hash, reason và provenance.
- [ ] Bảo vệ payload nhạy cảm: ACL, encryption, retention và audit.
- [ ] Không dùng raw payload/customer ID làm metric label.
- [ ] Chỉ xác nhận tiến độ khi quyết định cách ly/handoff đã bền vững theo protocol.
- [ ] Nếu quarantine sink lỗi, không ack nguồn như đã xử lý thành công.
- [ ] Source progress không vượt lỗ hổng chưa giải quyết trong partition/chunk.
- [ ] Bản RETRY_DEFERRED có owner, deadline và retry queue bền vững hoặc giữ offset.
- [ ] Retry tạm thời có max attempts, backoff + jitter, budget và circuit breaker.
- [ ] Hạn chế concurrency và queue bằng backpressure, không giữ vô hạn workers ngủ.
- [ ] Cách ly poison không phá thứ tự các business events phụ thuộc nhau.
- [ ] Không nhầm late event, missing JOIN hoặc status filter với lỗi schema.
- [ ] Tách retention của DLQ, dedup eventId, retry task và state cửa sổ.
- [ ] Rebalance/speculative execution có lease/fencing chống stale writers.
- [ ] Sink ghi nghiệp vụ idempotent khi source redelivery hoặc ACK mơ hồ.
- [ ] Có quy trình kiểm chứng/sửa/phát lại dữ liệu đã cách ly với approval/provenance.
- [ ] Không tự sinh dữ liệu sửa mà thiếu bằng chứng nguồn.
- [ ] Đóng quarantine chỉ khi replay/correction có kết quả đã được xác minh.
- [ ] Đối soát raw source count, outcomes, quarantine, deferred và committed facts.
- [ ] Test crash trước/sau DLQ publish, source ACK, sink commit, checkpoint.
- [ ] Theo dõi poison-loop lag, duplicate DLQ attempts, backlog age và unknown failures.
- [ ] Khi tỷ lệ lỗi tăng hàng loạt sau deploy, điều tra schema drift thay vì auto DLQ toàn nguồn.
- [ ] Chỉ publish final khi hợp đồng completeness và quality gates đều đạt.

**Điểm cốt lõi:** Một bản ghi sai bị xử lý lặp lại có thể chặn cả partition hoặc gây retry storm, nhưng **bỏ qua nó mà không ghi nhận cũng là mất dữ liệu**. Pipeline DATA_PROCESSING cần **phân loại nguyên nhân, dùng retry hữu hạn cho lỗi tạm, cách ly bền vững bản poison, lưu source identity và lý do, chỉ tiến offset sau handoff an toàn, và có tuyến sửa/phát lại với idempotency**. Khi áp các nguyên tắc này cho Java Collections/Stream API, batch, streaming và hệ phân tán, ta có thể tiếp tục xử lý những bản hợp lệ mà vẫn bảo đảm **mỗi nguồn có quyết định truy vết được, mỗi logical event có đúng tác động nghiệp vụ được phép, và mọi dữ liệu chưa hoàn tất đều còn đường phục hồi**.









