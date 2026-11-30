# Đối soát số lượng đã nhận, đã ghi, bị từ chối và chưa xác định

## 1. Vấn đề: lỗi batch không đồng nghĩa mọi record đều thất bại

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập nhiều mô hình NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column), Neo4j (graph), đồng thời có thể thao tác với DynamoDB và những kho chuyên dụng. Ở chương **Thao tác hàng loạt**, khó khăn cốt lõi không chỉ là gửi nhiều lệnh một lúc mà là phải **chứng minh từng bản ghi đã được xử lý tới đâu**.

Một job nạp 10.000 đơn hàng:

~~~text
10.000 source records
  -> 9.970 hợp lệ, 30 bị từ chối ở validation
  -> Gửi 9.970 records theo các batch
  -> Một phần batch được xác nhận ghi
  -> Một batch lỗi từng phần
  -> Một batch timeout sau khi server có thể đã commit
~~~

Báo cáo kiểu “9.500 thành công, 500 thất bại” không đáng tin nếu 500 bao gồm records chưa gửi, lỗi không retry được, duplicates hợp lệ và **writes đã commit nhưng client mất ACK**. Retry toàn bộ không điều kiện có thể gây double effects, ghi đè phiên bản mới hoặc làm sai số lượng.

Bài học xây dựng một **sổ trạng thái (ledger) theo logical record identity**, định nghĩa mẫu số, các trạng thái loại trừ lẫn nhau, quy trình đối soát và bằng chứng kết quả. API trả <code>200</code>, số lệnh driver gửi hoặc số batch completed đều không đủ để kết luận số records đã ghi.

### 1.1. Mục tiêu

Người học có thể:

- Phân biệt “đã nhận”, “đã chấp nhận”, “đã gửi”, “đã ghi”, “bị từ chối”, “chưa xác định”.
- Tách physical delivery, logical record, attempt và database effect.
- Xây bất biến số lượng, xử lý duplicates và so expected IDs với actual IDs.
- Phân loại partial success, ordered/unordered behavior, timeout và error taxonomy.
- Ghi ledger bền, retry idempotent và reconcile UNKNOWN bằng bằng chứng.
- So sánh MongoDB bulkWrite, Redis pipeline, Cassandra BATCH, Neo4j UNWIND và DynamoDB BatchWriteItem.
- Thiết kế Java ingestion có state transition, checkpoint, backoff, observability, fault injection.
- Hoàn thành một báo cáo batch có denominator, thời điểm chốt, unresolved và action owner.

## 2. Một ví dụ đủ thấy vì sao cần phân loại từng record

Giả sử tám logical records:

~~~text
Input: r1 r2 r3 r4 r5 r6 r7 r8

Validation:
  r1..r7 được nhận bền để ghi
  r8 sai schema -> REJECTED_PRE

Batch A (ordered): r1,r2,r3,r4
  r1: confirmed applied
  r2: confirmed applied
  r3: duplicate-key business conflict
  r4: chưa được thực thi vì ordered batch dừng

Batch B: r5,r6,r7
  client timeout, không rõ server đã commit đến đâu
~~~

Nếu driver trả bằng chứng đủ cho Batch A, ledger ở một snapshot:

| Trạng thái | Records | Số |
|---|---|---:|
| CONFIRMED_APPLIED | r1, r2 | 2 |
| REJECTED_PRE | r8 | 1 |
| REJECTED_POST | r3 | 1 |
| PENDING | r4 | 1 |
| UNKNOWN | r5, r6, r7 | 3 |
| **Tổng distinct inputs** | r1–r8 | **8** |

Đây là minh họa; duplicate key ở r3 được coi là **business conflict** chỉ nếu payload/ownership hiện tại không khớp yêu cầu. Nếu r3 chính là thành quả của attempt trước, readback có thể chứng minh <code>CONFIRMED_ALREADY_APPLIED</code> thay vì rejection.

Sai lầm thường gặp là đếm <code>batchSuccess=0</code> nên bỏ qua r1/r2, hoặc cho rằng batch A “một request đã thành công một phần” nên tất cả r1–r4 đều được ghi.

## 3. Bốn đơn vị đếm khác nhau

| Đơn vị | Key nhận diện | Ý nghĩa |
|---|---|---|
| Physical delivery | broker delivery tag, lần nhận HTTP/file occurrence | Một lần quan sát payload |
| Logical record | jobId + stable recordId | Một đầu vào cần đạt postcondition |
| Attempt | jobId + recordId + attemptNo | Một lần cố thực hiện lệnh |
| Database effect | insert/update/delete thực sự commit | Thay đổi trạng thái destination |

Một record có thể nhận ba lần nhưng chỉ cần ghi đúng một lần:

~~~text
Record r17:
  delivery 1 -> attempt 1 -> server commit, response lost
  delivery 2 -> attempt 2 -> condition conflict, đúng payload
  delivery 3 -> dedupe locally, không phát DB call

physicalDeliveries = 3
distinctLogicalRecords = 1
attemptsStarted = 2
canonicalOutcome = một trạng thái CONFIRMED_*
~~~

Không cộng redeliveries, retries hoặc physical writes vào **distinctInputCount**. Nếu muốn đo những điều này, tạo các metric khác nhau.

### 3.1. Mẫu số từ source

Phân biệt:

- <code>sourceExpectedCount</code>: số records dự kiến từ manifest/source snapshot.
- <code>physicalReceivedCount</code>: số occurrences nhận, kể cả redelivery.
- <code>distinctInputCount</code>: số identities đã đăng ký trong ledger.

Nếu source dự kiến 10.000 records nhưng thực tế chỉ nhận 9.998, việc phân loại 9.998 thành công vẫn **không** chứng minh source đã được ingest đủ. Đối soát gồm hai lớp: *source coverage* và *destination disposition*.

### 3.2. Bản ghi lỗi không parse được

Ngay cả row không parse được JSON cũng cần <code>rawInputId</code> bền, ví dụ <code>fileId + rowNumber</code> hoặc <code>topic+partition+offset</code>, để tính vào đầu vào và có reason rejected. Nếu producer đã cấp eventId đáng tin, dùng identity đó; không tự sinh UUID mới trong mỗi retry rồi biến một event thành nhiều records.

Một payload hash chỉ là fingerprint; **không** tự là business identity phù hợp mọi nguồn. Hai đơn hàng độc lập có payload giống nhau vẫn là hai giao dịch; hai retries có metadata khác có thể có hash khác.

## 4. “Đã nhận” phải gắn với độ bền của intake

Có ít nhất năm mốc:

1. Server đọc bytes từ socket.
2. Parser tạo Java object.
3. Validator chấp nhận schema và quyền.
4. Record được ghi bền vào inbox/queue/job ledger có thể replay.
5. Destination database nhận request ghi.

Một HTTP 202 “đã tiếp nhận” nên tương ứng với **mốc bền vững** mà service cam kết. ACK khi dữ liệu mới ở heap có thể làm mất dữ liệu sau crash.

### 4.1. Thuật ngữ dùng trong bài

~~~text
OBSERVED:
  Đã nhận diện input occurrence, chưa xác nhận intake bền.

ACCEPTED:
  Hợp lệ và đã có durable ownership để tiếp tục ghi.

CONFIRMED_APPLIED:
  Postcondition ở destination đã được xác nhận.

CONFIRMED_ALREADY_APPLIED:
  Postcondition đã đúng từ trước, retry không cần tạo effect mới.

UNKNOWN:
  Không có bằng chứng đủ để xác nhận hoặc loại trừ commit.
~~~

“Accepted” **không** đồng nghĩa “đã ghi”. Một record bị rejected ở validation vẫn có thể giữ raw audit nếu privacy policy cho phép, nhưng không tính vào accepted-for-write.

### 4.2. Trách nhiệm của intake API

Nếu nhận một file batch, trả kết quả gồm <code>jobId</code>, <code>acceptedCount</code>, <code>rejectedCount</code>, nguồn checksum và đường tra cứu trạng thái. Không hứa “100% inserted” từ HTTP 202. Mốc job complete chỉ đạt khi mọi record có terminal outcome hoặc một chính sách hoàn thành với unresolved được công bố rõ.

## 5. State machine theo logical record

~~~mermaid
flowchart TD
    O["OBSERVED"] --> V{"Validation + durable intake"}
    V -->|Invalid| RP["REJECTED_PRE"]
    V -->|Accepted| P["PENDING"]
    P --> I["IN_FLIGHT"]
    I -->|Applied| W["CONFIRMED_APPLIED"]
    I -->|Already satisfied| D["CONFIRMED_ALREADY_APPLIED"]
    I -->|Terminal error| R["REJECTED_POST"]
    I -->|Outcome ambiguous| X["UNKNOWN"]
    I -->|Proven not applied, retryable| P
    X -->|Readback confirms| W
    X -->|Readback matches previous| D
    X -->|Safe bounded retry| P
    X -->|Definitive permanent rejection| R
~~~

Mỗi logical record có **một canonical state tại một ledger snapshot**. Không dùng <code>FAILED</code> chung cho validation error, temporary throttling và unknown outcome: chúng dẫn đến những hành động khác nhau.

| State | Ý nghĩa | Bằng chứng |
|---|---|---|
| OBSERVED | Input đã nhận diện | Source position/raw hash |
| REJECTED_PRE | Không chấp nhận để ghi | Validation code/schema |
| PENDING | Accepted bền, chưa gửi | Durable payload/reference |
| IN_FLIGHT | Attempt đang thực hiện | attemptId, start, lease |
| CONFIRMED_APPLIED | Đã xác minh postcondition | ACK/readback/transaction evidence |
| CONFIRMED_ALREADY_APPLIED | Trạng thái đích vốn đã đúng | Business ID + hash/version |
| REJECTED_POST | Bị từ chối vĩnh viễn sau intake | Conflict/constraint policy |
| UNKNOWN | Không đủ chứng cứ commit/failure | Timeout/connection loss/ambiguous response |

### 5.1. IN_FLIGHT và lease

Worker có thể crash khi state là <code>IN_FLIGHT</code>. Khi lease hết hạn, **không** kết luận database chưa ghi. Chuyển sang UNKNOWN cần reconcile hoặc retry an toàn khi operation đã idempotent; không để in-flight tồn tại vô hạn.

### 5.2. Thành công có hai loại

- **Applied:** có bằng chứng thao tác tạo/sửa effect mục tiêu.
- **Already applied:** record cùng identity/payload/version đã ở trạng thái đúng từ trước.

<code>confirmedSatisfied = applied + alreadyApplied</code> đo records đã đạt postcondition. Nó **không** đồng nghĩa số inserts vật lý mới. Số insert/update/delete vật lý phải theo semantics của từng driver, độc lập với logical record success.

### 5.3. UNKNOWN không phải reject

Timeout sau write có thể xảy ra sau commit. UNKNOWN phải có owner, SLA đối soát, attempt history và next action. Không chuyển thành rejected chỉ để số liệu dashboard cân.

## 6. Công thức đối soát hai tầng

Với một snapshot của **distinct registered inputs**:

~~~text
U = distinctInputCount
Rpre = REJECTED_PRE
A = ACCEPTED

Invariant 1:
U = Rpre + A
~~~

Với các accepted records được chia thành states cuối/đang xử lý:

~~~text
P = PENDING
I = IN_FLIGHT
W = CONFIRMED_APPLIED
D = CONFIRMED_ALREADY_APPLIED
R = REJECTED_POST
X = UNKNOWN

Invariant 2:
A = P + I + W + D + R + X

Suy ra:
U = Rpre + P + I + W + D + R + X

confirmedSatisfied = W + D
terminalRejected = Rpre + R
unresolvedAccepted = P + I + X
~~~

Không cộng attempt count, redelivery count hoặc duplicate network responses vào U. Các công thức đòi **mỗi record có đúng một state** trong cùng snapshot và không còn OBSERVED chưa phân loại. Nếu OBSERVED còn tồn tại, phải đưa nó vào phương trình <code>U = OBSERVED + Rpre + A</code> cho giai đoạn intake chưa hoàn tất.

### 6.1. Ví dụ có số thật

~~~text
sourceExpectedCount          = 10000
physicalReceivedCount        = 10200
distinctInputCount           = 10000
REJECTED_PRE                 = 30
ACCEPTED                     = 9970

PENDING                      = 80
IN_FLIGHT                    = 20
CONFIRMED_APPLIED            = 9700
CONFIRMED_ALREADY_APPLIED    = 100
REJECTED_POST                = 40
UNKNOWN                      = 30

Check: 80 + 20 + 9700 + 100 + 40 + 30 = 9970
Check: 30 + 9970 = 10000
~~~

| Nhóm | Số lượng | Ý nghĩa |
|---|---:|---|
| Distinct input | 10.000 | Mẫu số |
| Postcondition satisfied | 9.800 | W+D |
| Terminal rejected | 70 | Rpre+R |
| Unresolved | 130 | P+I+X |
| Physical received | 10.200 | Có 200 redeliveries |
| Source missing | 0 | Theo manifest và IDs, giả sử match đầy đủ |

**9.800 + 70 + 130 = 10.000.** Không đặt nhãn “9.800 inserts mới” cho chỉ số này.

### 6.2. Snapshot nhất quán

Đừng lấy ACCEPTED lúc 10:00, APPLIED lúc 10:05 và UNKNOWN lúc 09:59 rồi mong tổng bằng nhau. Ledger query cần một consistent snapshot/ledgerVersion hoặc <code>asOf</code> và checkpoint. Materialized counters phải được kiểm tra ngược bằng truy vấn theo canonical states.

## 7. Postcondition là tiêu chuẩn “đã ghi”

| Operation | Postcondition |
|---|---|
| Insert-only Order | Có đúng orderId + payload/schemaVersion |
| Replace document | Document hiện có đúng revision được chấp nhận |
| Upsert read model | Stable key có fingerprint/version đúng |
| Delete by key | Key không còn theo consistency contract |
| Increment counter | Chỉ một effect logic cho operation ID |
| Append event | Event ID ghi đúng một lần logic |
| Update graph | Node/relationship theo business identity |
| Cache refresh | Value/version đúng trong phạm vi TTL |

### 7.1. ACK của từng backend có nghĩa riêng

MongoDB write concern, Cassandra consistency level, Neo4j commit và DynamoDB acknowledgement có guarantees khác nhau về replicas/durability/visibility. Một API tầng Java trả 200 **không** chứng minh tất cả stores và read projections đã đồng bộ. Định nghĩa “confirmed” theo write concern/consistency và business SLA, không dùng một nhãn mơ hồ.

### 7.2. Ghi thành công và đọc thấy không luôn đồng thời

Search indexes, GSI và các analytics projections có thể có refresh/propagation lag. Readback phải dùng đường đọc/consistency phù hợp, hoặc chờ visibility window. Một truy vấn eventual chưa thấy item ngay sau write không tự chứng minh write chưa commit.

### 7.3. Điều kiện idempotent success

Retry insert-only trả duplicate/conditional conflict có thể là **đã tồn tại đúng** nếu cùng stable ID, tenant, normalized payload hash và domain version. Nếu cùng ID nhưng payload khác, phải báo conflict hoặc thực hiện merge rule; không tự biến mọi duplicate key thành success.

## 8. So từng identity, không chỉ so count

~~~text
Expected IDs: [a,b,c,d]
Actual IDs:   [a,b,c,c]

Expected count = 4
Actual count   = 4
~~~

Nếu chỉ so tổng, job tưởng đã đủ. Thực tế d thiếu, c trùng. Đối soát cần:

~~~text
missingIds = expectedIds - confirmedIds
unexpectedIds = destinationIds - expectedIds
wrongPayload = sameId, different content hash/version
duplicateEffects = count per identity vượt contract
~~~

### 8.1. Manifest và checksum

~~~json
{
  "jobId": "import-2026-11-29-01",
  "sourceId": "orders-export-v3",
  "expectedRows": 10000,
  "schemaVersion": 3,
  "inputChecksum": "sha256:...",
  "createdAt": "2026-11-29T08:00:00Z"
}
~~~

Checksum của source hỗ trợ phát hiện thiếu/thay bytes, nhưng không thay identity-level reconciliation. Dữ liệu nhập có duplicate IDs có thể cần giữ **source occurrence count** và chính sách reject/gộp logic đúng.

### 8.2. Một logical record sinh nhiều projections

~~~text
Order r17:
  MongoDB authoritative: CONFIRMED_APPLIED
  Redis cache:           PENDING
  Cassandra timeline:    CONFIRMED_APPLIED
  Neo4j graph:           UNKNOWN
~~~

Không cộng <code>1 + 1 + 1 + 1</code> rồi gọi là bốn orders đã ghi. Job có thể coi Order đạt postcondition khi MongoDB authoritative xác nhận, còn convergence của từng projection phải có **status và SLA riêng**. MongoDB transaction không biến Redis/Cassandra/Neo4j writes thành một transaction chung.

## 9. Durable ledger: sổ trạng thái có thể khôi phục

Một bộ đếm tổng trong memory không đủ để đối soát. Cần lưu **một canonical row/document mỗi logical input**, cùng lịch sử attempts độc lập. Có thể chọn MongoDB collection với unique index, một bảng SQL, key-value store có CAS và durability thích hợp, hay event log bền; thiết kế phải đáp ứng khả năng truy vấn theo <code>jobId</code> và <code>state</code>.

~~~json
{
  "jobId": "job-20261129-01",
  "recordId": "orders.csv:79",
  "businessKey": "TENANT#tenant-a#ORDER#ord-079",
  "payloadHash": "sha256:...",
  "schemaVersion": 3,
  "state": "UNKNOWN",
  "stateVersion": 8,
  "attemptCount": 2,
  "lastAttemptId": "att-079-02",
  "lastErrorCode": "NETWORK_TIMEOUT",
  "leaseUntil": null,
  "nextReconcileAt": "2026-11-29T08:03:00Z",
  "confirmedAt": null
}
~~~

Một attempt entry riêng:

~~~json
{
  "jobId": "job-20261129-01",
  "recordId": "orders.csv:79",
  "attemptId": "att-079-02",
  "operationId": "import-01:orders.csv:79",
  "startedAt": "2026-11-29T08:02:00Z",
  "finishedAt": "2026-11-29T08:02:05Z",
  "outcome": "ACK_MISSING"
}
~~~

<code>attemptId</code> thay đổi theo lần thử; <code>operationId</code>, <code>businessKey</code> và intended postcondition **giữ ổn định** trong retry. <code>stateVersion</code> giúp compare-and-set tránh các workers cập nhật lùi trạng thái.

### 9.1. Fields quan trọng

| Field | Lý do |
|---|---|
| jobId, recordId | Identity duy nhất của logical record |
| sourcePosition | Đối chiếu dòng/offset gốc |
| businessKey | Readback postcondition ở destination |
| payloadHash, schemaVersion | Xác minh correct content |
| state, stateVersion | State hiện tại và optimistic concurrency |
| attemptCount, lastAttemptId | Phân biệt submission history |
| leaseUntil | Phát hiện worker mất kết nối/crash |
| lastErrorCode | Retry/permanent/ambiguous classification |
| proofReference, confirmedAt | Dẫn chứng kết luận |
| nextReconcileAt | SLA xử lý UNKNOWN |
| updatedAt | Báo cáo age và stuck states |

Một unique constraint trên <code>(jobId,recordId)</code> tránh tạo hai ledger records khi redelivery, nhưng **không tự ngăn hai effects ở destination** nếu key ghi khác nhau hoặc write là non-idempotent.

### 9.2. Sổ trạng thái và counter materialized

Counters <code>writtenCount++</code> trong callback dễ bị cộng lại khi retry, hoặc mất cập nhật sau crash. Chân lý là **canonical ledger**; counters/dashboard là read model tái tính được bằng group-by-state trên một snapshot. Nếu cùng một database hỗ trợ transaction giữa state và counter, có thể tối ưu cập nhật đồng thời; vẫn cần periodic reconciliation.

## 10. State transitions phải có điều kiện

Một worker:

~~~text
PENDING --claim(CAS + lease)--> IN_FLIGHT
  -> send remote write with stable businessKey
  -> confirmed ACK -> CONFIRMED_APPLIED
  -> existing matching postcondition -> CONFIRMED_ALREADY_APPLIED
  -> permanent business reject -> REJECTED_POST
  -> ambiguous response -> UNKNOWN
  -> provably no effect, retryable -> PENDING
~~~

### 10.1. Race giữa worker cũ và worker mới

~~~text
Worker A claim version 5, gửi write, treo.
Lease hết hạn.
Worker B claim version 6, reconcile và xác nhận write.
Worker A nhận response muộn và cố ghi UNKNOWN.
~~~

Nếu worker A update vô điều kiện, state có thể lùi từ CONFIRMED sang UNKNOWN. State transition cần kiểm tra expected stateVersion, attemptId và allowed-from-state. Khi CAS fail, đọc state mới; không ghi đè.

### 10.2. IN_FLIGHT hết lease không có nghĩa write thất bại

Khi lease expired, state nên chuyển sang UNKNOWN hoặc reconciliation task trước khi tiếp tục. Server có thể đã commit nhưng caller mất ACK. Không tự chuyển PENDING rồi phát INSERT có ID mới. Nếu write đã idempotent và chính sách cho phép retry ngay, vẫn cần giữ attempt history.

### 10.3. Terminal status là kết luận theo job target version

Một Order đã nhập đúng trong job tháng 11 có thể được cập nhật hoặc xóa bởi nghiệp vụ tháng 12. Ledger của job vẫn ghi “postcondition đạt tại thời điểm xác nhận” kèm targetVersion/asOf/proof. Nếu cần xác minh **hiện tại còn đúng**, thực hiện một đợt reconciliation mới và lưu version, không tự thay đổi lịch sử job vô tội vạ.

## 11. Phân loại lỗi: retry, reject và UNKNOWN

| Tình huống | Bằng chứng | State/hành động |
|---|---|---|
| Input sai schema trước khi gửi | Validation result | REJECTED_PRE |
| Driver từ chối request local trước khi phát I/O | Local validation | PENDING hoặc rejection theo policy |
| Duplicate key, same payload/version | Authoritative readback | CONFIRMED_ALREADY_APPLIED |
| Duplicate key, conflicting payload | Authoritative readback | REJECTED_POST/conflict review |
| Business invariant không thỏa | Confirmed condition failure | REJECTED_POST |
| Auth/IAM cấu hình sai | Permission error | Job OPERATIONAL_BLOCKED, giữ records unresolved |
| Throttling, có bằng chứng không áp | API/driver semantics | PENDING, backoff |
| Network timeout sau send | Không có reliable ACK | UNKNOWN |
| Connection reset khi server xử lý | Không rõ commit | UNKNOWN |
| Partial bulk response | Per-item evidence | Phân loại từng record, phần còn lại pending/unknown |
| ACK theo write concern mong muốn | Commit evidence phù hợp | CONFIRMED_APPLIED |
| Search index chưa phản ánh mới | Eventual visibility | Chờ/read authoritative, không kết luận fail |

**Lưu ý:** permission denied không nhất thiết là lỗi dữ liệu cố hữu; có thể cần sửa IAM rồi retry hàng loạt. Trong state model tối giản, giữ records PENDING/UNKNOWN và đặt job-level <code>OPERATIONAL_BLOCKED</code>. Không ép mọi lỗi cấu hình thành REJECTED_POST chỉ để dọn dashboard.

### 11.1. ACK bị mất sau khi server đã commit

~~~mermaid
sequenceDiagram
    participant J as Java Worker
    participant DB as Destination
    participant L as Ledger
    J->>L: IN_FLIGHT attempt=1
    J->>DB: Write stable key r17
    DB->>DB: Commit
    DB--xJ: ACK lost
    J->>L: UNKNOWN
    J->>DB: Readback r17
    DB-->>J: Key + version + hash match
    J->>L: CONFIRMED_ALREADY_APPLIED
~~~

Nếu backend đọc eventual (GSI/search projection), không thấy ngay không chứng minh chưa ghi. Phải dùng đường đọc và consistency phù hợp, hoặc giữ UNKNOWN trong bounded visibility window.

### 11.2. Retry có ngân sách

Max attempts, max elapsed time, exponential backoff + jitter, per-backend concurrency, retryable classifier, stable operationId và UNKNOWN SLA là các thành phần cần thiết. Không áp <code>retry()</code> vô hạn cho increment/counter hoặc một lệnh đã có thể commit.

## 12. Reconciliation algorithm cho UNKNOWN

~~~mermaid
flowchart TD
    X["UNKNOWN"] --> K["Derive stable business key"]
    K --> R["Read destination with appropriate consistency"]
    R --> M{"Postcondition matches?"}
    M -->|Yes| Y["CONFIRMED_ALREADY_APPLIED"]
    M -->|Different content| C["Conflict / review"]
    M -->|Not found| V{"Negative read reliable?"}
    V -->|No| T["Wait / use authoritative read / recheck"]
    V -->|Yes| I{"Operation idempotent?"}
    I -->|Yes| P["Bounded retry with same key"]
    I -->|No| H["Manual review / compensating workflow"]
~~~

### 12.1. Positive proof và negative proof

Tìm thấy record đúng key, tenant, hash và version trên **nguồn đọc phù hợp** là bằng chứng postcondition đạt. Không tìm thấy không đủ chắc nếu:

- Read replica/secondary index chưa đồng bộ.
- Thực hiện lookup sai tenant/shard/partition.
- TTL/retention đã xóa dữ liệu.
- Quyền đọc không cho thấy item.
- Có concurrent delete/update.
- Application đã đổi key encoding sau khi write.

Không chuyển UNKNOWN → REJECTED chỉ vì một eventual read trả empty.

### 12.2. Non-idempotent operations đòi operation log

Một Redis <code>INCR balance</code> đã có thể áp trước timeout. Giá trị balance hiện tại không chứng minh chính attempt nào đã tăng vì nhiều writers cùng sửa. Nếu thiếu stable operation history/dedupe, giữ UNKNOWN và manual workflow; tránh retry mù gây double effect.

### 12.3. Sự thật “đã ghi” không cần gán nhầm attempt

Nếu readback chứng minh dữ liệu đúng, ledger có thể ghi <code>confirmedBy=READBACK</code> và “postcondition satisfied” dù không biết attempt 1 hay 2 tạo ra effect. Không bịa một physical insert count.

### 12.4. SLA và owner

Ví dụ UNKNOWN sau 1 phút được đọc lại; sau 10 phút được alert; quá một giờ chuyển manual review. Đây là ví dụ, không phải policy bắt buộc. Với thanh toán, có thể không cho job completed khi UNKNOWN > 0; với analytics có thể phát báo cáo partial có warning và follow-up.

## 13. Dedupe identity và payload revision

~~~text
logicalInputKey = jobId + sourceRecordId
businessKey = tenantId + orderId
operationId = stable ID for intended effect
attemptId = unique per remote submission
normalizedPayloadHash = SHA-256 of business content
~~~

Cùng recordId/hash là redelivery. Cùng recordId nhưng khác hash có thể là nguồn thay đổi và cần conflict hoặc versioned correction policy. Cùng businessKey ở hai input rows có thể là duplicate, hai revisions, hoặc hai events loại khác nhau; không thể tự gộp chỉ vì Order ID giống.

### 13.1. Dedupe retention phải bao phủ replay

Nếu dedupe IDs chỉ giữ 24 giờ còn import job có thể replay 30 ngày, event cũ được xử lý lần nữa như mới. Cần retention đủ dài hoặc conditional postcondition idempotent lâu dài. TTL không phải correctness mechanism duy nhất.

### 13.2. Normalization quan trọng

Hai payload JSON với field order khác nhau hoặc số tiền <code>10.00</code> và <code>10.0</code> có thể cùng nội dung theo business rule. Hash nên tính theo canonical encoding/schemaVersion, không hash cả receivedAt/tracing. Nếu có field nhạy cảm, audit chỉ giữ hash và metadata theo chính sách.

## 14. Tiến độ và tỷ lệ thành công không được che UNKNOWN

~~~text
intakeCoverage = distinctInputCount / sourceExpectedCount

resolvedRatio = (confirmedSatisfied + terminalRejected)
                / distinctInputCount

successAmongResolved = confirmedSatisfied
                       / (confirmedSatisfied + terminalRejected)

unresolvedRatio = (pending + inFlight + unknown)
                  / distinctInputCount
~~~

Cần xử lý mẫu số 0 và source không cung cấp expectedCount. Các tỷ lệ là ví dụ naming contract.

### 14.1. Hai con số dễ gây hiểu lầm

~~~text
Distinct 10000
Satisfied 8000
Rejected 0
UNKNOWN 2000

Success among resolved = 100%
Overall satisfied = 80%
Unresolved = 20%
~~~

Nếu dashboard chỉ ghi “100% success”, người dùng sẽ hiểu nhầm job đã hoàn tất. Bắt buộc hiển thị mẫu số, thời điểm <code>asOf</code>, số pending/in-flight/unknown.

### 14.2. Nhiều mốc hoàn thành

- <code>ingestionComplete</code>: đã nhận đủ source manifest.
- <code>submissionComplete</code>: không còn work của vòng submit hiện tại.
- <code>reconciliationComplete</code>: mọi unknown được phân loại hoặc có unresolved handoff rõ.
- <code>businessComplete</code>: postconditions và tỷ lệ rejects đạt policy.
- <code>projectionComplete</code>: MongoDB/Redis/Cassandra/Neo4j read models hội tụ theo SLA.

Một cờ <code>done=true</code> không đủ diễn đạt các mốc khác nhau.

## 15. Checkpoint nguồn khác checkpoint ghi đích

~~~text
File 10000 rows
  source checkpoint: đã đưa tới row 6000 vào durable ledger
  destination status: các rows 1..6000 vẫn có PENDING/UNKNOWN
~~~

Không dùng “đã gửi đến row 6000” để kết luận đích đã commit tới row đó. Khi restart:

1. Tiếp tục scan nguồn theo offset/line và kiểm tra checksum.
2. Dedupe redelivery vào ledger có sẵn.
3. Chuyển expired IN_FLIGHT thành UNKNOWN.
4. Requeue PENDING theo policy.
5. Resolve UNKNOWN bằng readback/retry idempotent.
6. Không replay terminal records khi chưa có corrective job.
7. Đối soát coverage và counts ở snapshot mới.

### 15.1. ACK broker và durability

Một design có thể ACK Kafka/Redis Streams sau khi append inbox/ledger bền, rồi project async. Design khác ACK sau khi destination đã đạt postcondition và dùng redelivery/idempotency. Phải chọn và test crash points; không ACK sớm khi message còn chỉ nằm trong heap.

### 15.2. Manifest bất biến

Khi source file thay đổi trong lúc ingest, expected count/checksum có thể trôi. Dùng immutable version của source, snapshot hoặc cutoff offset. Với stream không có điểm kết thúc tự nhiên, xác định một phạm vi đối soát bằng watermark/cutoff để có mẫu số hữu hạn.

## 16. Batch size, byte budget và concurrency

~~~text
maxItemsPerBatch = 100
maxBatchBytes = 4 MiB
maxConcurrentBatches = 4
maxAttemptsPerRecord = 3
maxRetryWallTime = 15 min
maxPendingQueue = 2000
reconcileUnknownEvery = 1 min
~~~

Các số trên là **ví dụ**, không phải quotas chung cho mọi backend. Batch quá lớn tăng ambiguity scope khi timeout, memory và transaction limits. Batch quá nhỏ tăng RPC overhead. Số batch song song và retries vẫn có thể làm một partition/index nóng dù page/batch size nhỏ.

### 16.1. Batching không tự nghĩa atomicity

Một request chứa 100 mutations không tự bảo đảm “hoặc cả 100 thành công, hoặc không cái nào”. MongoDB bulkWrite ordered/unordered, Redis pipeline, Cassandra BATCH, Neo4j transaction và DynamoDB BatchWriteItem có semantics khác nhau. Cần giữ mapping **source record → request operation/index → result evidence** để cập nhật ledger từng record chính xác.

### 16.2. Memory budget

Một xấp xỉ:

\[
M \approx C \times B \times S
\]

<code>C</code> = số batches in-flight, <code>B</code> = items/batch, <code>S</code> = decoded bytes/item. Với 8 batches × 100 records × 16 KiB/record, riêng records có thể dùng ~12,5 MiB, chưa tính mapping, network buffers, queue, response và GC. Phải đo size distribution thực, đặt giới hạn bytes chứ không chỉ count.

### 16.3. Tải toàn deployment

20 pods mỗi pod gửi tối đa 8 batches đồng thời = tối đa 160 batches in-flight ở cấp application (chưa kể retries/driver). Không coi 160 là số TCP connections hay throughput bảo đảm; cần capacity planning theo backend/tenant/partition và bounded backoff.

## 17. MongoDB bulkWrite: ordered, unordered và partial error

MongoDB Java Driver có <code>bulkWrite</code> với danh sách <code>WriteModel</code> như <code>InsertOneModel</code>, <code>UpdateOneModel</code> và <code>DeleteOneModel</code>. Có hai cách thực thi quan trọng:

- **Ordered:** xử lý theo thứ tự logic và khi một write error xảy ra, driver/server có thể ngừng những operations còn lại thuộc phạm vi ordered bulk.
- **Unordered:** cố gắng thực hiện các operations khác dù một số bị lỗi; **không cam kết thứ tự thực thi** và có thể chia thành các groups/batches ở tầng driver/server.

Một <code>MongoBulkWriteException</code> có thể chứa thông tin về những operations lỗi và kết quả phần đã thực hiện, nhưng phải đọc đúng loại lỗi, write concern và result acknowledgment; không chỉ catch exception rồi tăng <code>failedCount</code> cho toàn batch.

### 17.1. Java minh họa mapping index về source record

~~~java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

record InputOrder(String recordId, String orderId, String tenantId) {}

void sendBulk(MongoCollection<Document> collection,
              List<InputOrder> sourceRecords) {

    List<WriteModel<Document>> operations = new ArrayList<>();
    for (InputOrder row : sourceRecords) {
        operations.add(new InsertOneModel<>(
            new Document("_id", row.tenantId() + ":" + row.orderId())
                .append("tenantId", row.tenantId())
                .append("orderId", row.orderId())));
    }

    try {
        var result = collection.bulkWrite(
            operations,
            new BulkWriteOptions().ordered(false));

        // ACK theo write concern cấu hình; không chỉ dựa vào số
        // insertedCount để gán trạng thái các operations hỗn hợp.
        recordSuccessfulBulkResult(sourceRecords, result);

    } catch (MongoBulkWriteException ex) {
        Set<Integer> failedIndexes = new HashSet<>();
        for (BulkWriteError e : ex.getWriteErrors()) {
            int index = e.getIndex();
            failedIndexes.add(index);
            String recordId = sourceRecords.get(index).recordId();
            recordItemWriteError(recordId, e.getCode());
        }

        // Các indices KHÔNG ở failedIndexes không thể được
        // tự động xác nhận trong mọi loại exception.
        // Xem ordered/unordered, write concern và remote outcome.
        reconcileUnprovenOperations(
            sourceRecords, failedIndexes, ex);
    }
}
~~~

Các hàm <code>recordSuccessfulBulkResult</code>, <code>recordItemWriteError</code>, <code>reconcileUnprovenOperations</code> là **application helpers minh họa**, không phải MongoDB SDK methods. Đoạn code chưa triển khai ghi ledger; nó nhấn mạnh mapping <code>sourceRecords[i]</code> với <code>WriteModel[i]</code> và việc không suy tất cả indices còn lại đã ghi.

### 17.2. Bulk result counts không đủ cho mọi postcondition

<code>insertedCount</code>, <code>matchedCount</code>, <code>modifiedCount</code>, <code>deletedCount</code> đo những loại mutation khác nhau và có thể là **aggregate counters**. Đặc biệt:

- Update matched nhưng modified=0 có thể là no-op đúng postcondition, không mặc định thất bại.
- Update matched=0 có thể do item không tồn tại, filter version không khớp hoặc condition mong muốn.
- Delete matched=0 có thể vẫn đạt postcondition “không còn item”.
- Nếu dùng <code>upsert</code>, cần phân biệt insert mới, update có sẵn và idempotent no-op.
- Với mixed operations, aggregate count không luôn gắn một-một với từng logical record.

Muốn báo từng record, dùng identity/version readback, kết quả per-op nơi driver cung cấp và policy đã định. Không chia tổng modifiedCount theo thứ tự input để suy individual status.

### 17.3. Ordered bulk: vị trí trước và sau lỗi

Với ordered batch [r1,r2,r3,r4], write error ở r3:

- Có thể xác nhận r1/r2 nếu result+write concern đáng tin.
- r3 cần phân loại duplicate/conflict/validation.
- r4 có thể **chưa được thử**, theo ordered execution semantics của trường hợp lỗi đã được xác nhận.
- Nếu exception là network timeout không có per-op progress rõ, không tự đánh dấu r4 chắc chắn pending; những operations được gửi có thể UNKNOWN.

### 17.4. Unordered bulk: không dùng vị trí cuối để kết luận

Với unordered batch, r3 lỗi không có nghĩa r4 chưa được thử. Các write errors phải map theo index; các other operations cần evidence phù hợp. Vì unordered có thể chạy khác order, cùng business key trong một bulk có thể gây kết quả phụ thuộc thứ tự nếu operations xung đột; tốt hơn chuẩn hóa/dedupe theo key/version trước khi gửi.

### 17.5. Write concern error khác per-item write error

Nếu server thực hiện writes nhưng báo write concern không đạt, trạng thái durability/replication chưa đáp ứng mong muốn. Không thể gộp write concern error với “payload invalid” rồi reject tất cả. Có thể cần readback/retry policy theo write concern và SLA mong muốn; giữ UNKNOWN cho những effects không có bằng chứng.

### 17.6. MongoDB transaction không biến bulkWrite mặc định thành all-or-nothing

<code>bulkWrite</code> ngoài transaction có thể có partial success. Nếu đặt thao tác trong transaction được MongoDB hỗ trợ và commit thành công theo policy, phạm vi atomicity khác, nhưng phải xử lý transaction commit ambiguous outcome, size/time limits và concurrency. Không mặc định mọi bulkWrite nhiều collections có semantics transaction.

## 18. Redis pipeline: tiết kiệm RTT nhưng không phải transaction

Redis pipeline gửi nhiều commands theo đường kết nối để giảm round trips. **Pipelining không tự tạo atomicity hoặc rollback**. Một command có thể thành công trong khi command khác trả lỗi. Client phải đọc và gắn response **đúng với command**; nếu network mất giữa chừng, outcome của các commands đã gửi có thể chưa xác định.

Ví dụ conceptual command sequence:

~~~text
SET order:r1 payload-r1
SET order:r2 payload-r2
INCR metrics:processed
SET order:r3 payload-r3
~~~

Nếu connection đứt sau khi Redis xử lý ba commands đầu nhưng trước khi client nhận reply, retry cả pipeline có thể khiến <code>INCR</code> bị cộng đôi, dù hai SET operations có thể idempotent nếu dùng cùng value/key.

### 18.1. Mô hình kết quả pipeline

| Command | Response nhận đủ | Phân loại |
|---|---|---|
| SET stable key với điều kiện đúng | OK | Có evidence postcondition |
| SET NX trả không thực hiện | Nil/false theo API | Dedupe hay conflict cần readback |
| INCR trả số mới | Có effect | Không an toàn để blind retry nếu ACK mất |
| Command sai kiểu | Error reply | Permanent rejection cho command |
| Connection lost trước replies | Không có reliable per-command evidence | UNKNOWN cho commands có thể đã gửi |

Không suy “pipeline call đã hoàn thành” là mọi business records đạt trạng thái đúng; readback phải có key/expected version/fingerprint khi cần.

### 18.2. MULTI/EXEC không phải rollback SQL

Redis <code>MULTI/EXEC</code> thực hiện transaction-style command serialization nhưng không có rollback cho mọi runtime command error giống ACID SQL. Commands trong EXEC có thể trả error riêng trong khi commands khác đã chạy. Vì vậy vẫn phải xét **response từng command** và runtime errors. <code>WATCH</code> hỗ trợ optimistic check trong những trường hợp phù hợp; không bảo đảm transaction đa kho.

### 18.3. Lua script/Functions và idempotency

Lua/Redis Functions có thể hỗ trợ logic read-check-write nguyên tử trong phạm vi execution của Redis, ví dụ set-if-version-greater hoặc dedupe trước increment. Tuy nhiên script runtime error sau khi đã có writes **không đồng nghĩa tự rollback mọi writes**. Thiết kế cần validate trước mutations, idempotency key và test partial/error behavior; khi response mất vẫn có thể phải readback operation history.

### 18.4. Redis Streams không là kết quả ghi destination

<code>XREADGROUP</code> nhận message, <code>XACK</code> xác nhận xử lý trong consumer group. Việc đọc/ACK stream **không chứng minh MongoDB/Cassandra đã commit** nếu không có durable ownership/recovery design. Nếu consumer crash sau DB commit trước XACK, entry có thể được giao lại; idempotent writes là bắt buộc.

## 19. Cassandra BATCH: không dùng như bulk insert đa partition thông thường

Cassandra có <code>BEGIN BATCH</code>/<code>APPLY BATCH</code> và driver <code>BatchStatement</code>. **Cassandra batch không phải một bản sao của JDBC batch**; nó được thiết kế chủ yếu cho nhóm mutations có yêu cầu atomicity trong phạm vi semantics của Cassandra, không phải mặc định là cách tăng throughput của hàng nghìn unrelated partition writes.

### 19.1. Logged và unlogged BATCH

- **Logged batch** dùng batch log để hỗ trợ eventual completion của các mutations khi có lỗi node, trong phạm vi được hỗ trợ; không tương đương một transaction có isolation như RDBMS.
- **Unlogged batch** không có batch-log bảo đảm tương đương cho nhiều partitions; khi lỗi có thể có subset mutations đã áp. Batches cùng partition có những semantics cụ thể khác theo phiên bản và thao tác, cần kiểm chứng.
- Những thao tác conditional/LWT có constraints và semantics riêng; không trộn chúng vào một “bulk all-or-nothing” policy khi chưa đọc đúng CQL/driver contract.

Không dùng <code>BATCH</code> chỉ để gom thousands of independent keys nhằm giảm số RPC: có thể làm coordinator quá tải hoặc có warning/limits về batch size.

### 19.2. Java Driver 4.x minh họa xây statement

~~~java
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BatchStatementBuilder;
import com.datastax.oss.driver.api.core.cql.BatchType;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

BatchStatementBuilder builder =
    BatchStatement.builder(BatchType.LOGGED);

for (BoundStatement mutation : mutationsForOneBusinessOperation) {
    builder.addStatement(mutation);
}

BatchStatement batch = builder.build();
cqlSession.execute(batch);
~~~

Ở đây <code>mutationsForOneBusinessOperation</code> là danh sách đã được chuẩn bị ở application, không phải API của driver; ví dụ cũng không khuyến nghị LOGGED batch cho mọi hàng loạt nhiều partitions. Lựa chọn batch type/consistency cần dựa trên scope nghiệp vụ và cluster characteristics.

### 19.3. CQL timestamp không là domain revision

Cassandra write conflict resolution chịu ảnh hưởng của write timestamps theo storage semantics. Nếu rev2 của business đến sau rev3 nhưng writer cấp write timestamp mới hơn, rev2 có thể ghi đè logical value ngoài ý định. Khi đối soát phải so **domain version/payload**, không chỉ coi ACK ghi value là đã đúng ordering. Dùng conditional update/LWT hoặc versioned row/model phù hợp nếu invariant yêu cầu.

### 19.4. Timeout không cho phép kết luận rollback

Một Cassandra WriteTimeout/Unavailable cần được phân loại theo stage/consistency và driver semantics, nhưng nói chung **không thể khẳng định tất cả replicas đều chưa nhận write chỉ vì client timeout**. Khi dùng BATCH, readback postcondition trên các keys cần thiết có thể hữu ích; không dùng aggregate “batch succeeded=false” để tự coi mọi record rejected.

### 19.5. Đếm logical events khác số mutations

Một Order có thể tạo hai Cassandra rows (by_customer, by_status). Batch kết quả có 2 mutations không có nghĩa 2 Orders. Ledger cần ghi <code>recordId</code> và tập postconditions; khi một projection còn pending, không công bố cả Order business đã ghi bền nếu contract yêu cầu cả hai.

## 20. Neo4j UNWIND: nhiều rows trong một Cypher statement

Neo4j cho phép truyền nhiều input rows vào Cypher bằng <code>UNWIND</code>. Ví dụ schema cần unique constraint phù hợp trên business identity, và mỗi input row có stable recordId:

~~~cypher
UNWIND $rows AS row
MERGE (o:Order {
  tenantId: row.tenantId,
  orderId: row.orderId
})
SET o.status = row.status,
    o.payloadHash = row.payloadHash
RETURN row.recordId AS recordId,
       o.orderId AS orderId
~~~

Đây là ví dụ shape để hiểu mapping, **không phải** production code đảm bảo version ordering hoặc idempotent conditional merge. Blind <code>SET</code> có thể cho dữ liệu revision thấp ghi đè revision cao khi nhiều writers; cần version guard/transaction design và uniqueness constraints.

### 20.1. Transaction boundary quyết định atomicity

Nếu toàn bộ <code>UNWIND</code> được chạy trong **một Neo4j transaction** và transaction commit thành công, có thể có bằng chứng commit cho tất cả mutations thuộc transaction theo semantics Neo4j. Nếu dùng nhiều transactions hoặc <code>CALL {...} IN TRANSACTIONS</code> chia workload, có thể có **một số subtransactions commit, số khác không**. Không gộp chúng thành một boolean job-level.

### 20.2. RETURN trước commit chưa phải proof bền

Cypher có thể trả <code>recordId</code> trong result stream, nhưng ứng dụng còn phải đảm bảo transaction commit thành công. Nếu stream dừng giữa chừng hoặc commit acknowledgment mất, không kết luận từng row đã persist chỉ từ việc row đã được RETURN. Với managed transaction retries, callback có thể chạy lại; side effects ngoài Neo4j không tự rollback.

### 20.3. MERGE không tự chứng minh business identity độc quyền

Nếu không có unique constraints/transaction guard phù hợp, concurrent writers có thể tạo duplicate nodes/relationships theo business identity tùy model. <code>MERGE</code> không là thay thế cho thiết kế constraint và conflict handling; Neo4j graph match semantics còn có thể làm query nhân rows khi paths fan-out.

### 20.4. Khi dùng nhiều WRITE queries song song

Nếu service chia một job thành nhiều Neo4j transactions, phải lưu mapping transactionId/recordIds và postconditions; một transaction timeout có thể thành UNKNOWN cho tập rows của transaction đó. Không retry bằng cách tạo random node IDs khác mỗi lần.

## 21. DynamoDB BatchWriteItem: UnprocessedItems không phải write failure terminal

DynamoDB <code>BatchWriteItem</code> hỗ trợ nhiều <code>PutRequest</code>/<code>DeleteRequest</code> trong một API call, với các service limits như tối đa **25 operations/request** và giới hạn payload request; item vẫn có limit kích thước theo DynamoDB. API **không hỗ trợ conditional writes** bên trong BatchWriteItem. Một Put có thể thay item đã có cùng primary key; delete item không tồn tại có thể được coi là no-op phù hợp semantics.

### 21.1. Response có UnprocessedItems

Khi request được xử lý và trả response thành công, một số writes có thể được thực hiện, còn một số trả về trong <code>UnprocessedItems</code> do capacity/throttling/internal constraints.

~~~text
BatchWriteItem request:
  r1, r2, r3, r4, r5

Response:
  UnprocessedItems = [r4, r5]

Theo response phù hợp:
  r1, r2, r3: processed
  r4, r5: not processed in this attempt -> retryable
~~~

Đừng gọi r4/r5 là “permanent rejected”; chúng là **chưa được xử lý trong attempt** và cần bounded exponential backoff/jitter. Ngược lại, nếu **cả HTTP call timeout** trước khi client nhận response, không có danh sách UnprocessedItems đáng tin và có thể phải đánh dấu phạm vi đã gửi là UNKNOWN.

### 21.2. Không tính response processed là một new insert tự động

Một PutRequest có thể **overwrite** item hiện có; nếu job yêu cầu insert-only, BatchWriteItem không đủ. Cần dùng <code>PutItem</code> với <code>ConditionExpression</code> hoặc <code>TransactWriteItems</code> theo giới hạn/semantics phù hợp, hay một mô hình idempotent stable key có thể readback.

### 21.3. Java AWS SDK v2: dùng exact UnprocessedItems

~~~java
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;
import java.util.List;
import java.util.Map;

Map<String, List<WriteRequest>> requestItems =
    preparedRequestsByTable;

BatchWriteItemRequest req = BatchWriteItemRequest.builder()
    .requestItems(requestItems)
    .build();

BatchWriteItemResponse response =
    dynamoDbClient.batchWriteItem(req);

Map<String, List<WriteRequest>> unprocessed =
    response.unprocessedItems();

// Retry đúng tập unprocessed với bounded backoff.
// Đừng retry lại tất cả đã processed chỉ vì còn unprocessed.
// Mapping WriteRequest -> input record cần giữ từ khi build batch.
~~~

Biến <code>preparedRequestsByTable</code> và <code>dynamoDbClient</code> đã được tạo/inject từ ngoài ví dụ. Khi SDK có helper/paginator cho unprocessed retries, vẫn cần kiểm soát retry budget và business correctness. Không dùng <code>WriteRequest</code> object reference như permanent identity; tạo map từ business key/operation index sang recordId.

### 21.4. UnprocessedItems và duplicate keys

BatchWriteItem có restrictions, bao gồm không gửi nhiều operations xung đột trên cùng item trong một request. Nên dedupe/prevalidate request items, kiểm tra item sizes và table names trước submit. Những lỗi validation toàn request có thể khiến không có item nào xử lý, nhưng phải căn cứ response/error contract cụ thể thay vì suy từ tên “Batch”.

### 21.5. BatchGetItem: UnprocessedKeys

Đối với readback theo batch, <code>BatchGetItem</code> có <code>UnprocessedKeys</code>. Readback nhận thiếu keys do chưa processed **không** phải bằng chứng items không tồn tại. Phải retry unprocessed keys với budget rồi mới phân loại những keys đã thực sự được đọc.

## 22. Search, time-series và analytics: ingest accepted không đồng nghĩa query visible

Các kho Elasticsearch/OpenSearch, ClickHouse, InfluxDB/TimescaleDB hoặc search/time-series read models có batch ingestion và refresh/compaction/retention riêng.

| Kho | Rủi ro khi đối soát |
|---|---|
| Elasticsearch/OpenSearch bulk index | Bulk response có thể có per-item errors, một HTTP 200 không bảo đảm tất cả items thành công |
| ClickHouse async insert | Accepted queue/ACK theo cấu hình khác visible/durable outcomes; phải kiểm tra mode |
| InfluxDB time-series | Same measurement/tags/time có thể merge/overwrite point theo engine/version |
| TimescaleDB/PostgreSQL | Transaction có thể atomic theo DB, nhưng hypertable uniqueness/time partitions có constraints |
| Search projection qua outbox | Index lag làm readback thiếu tạm thời |
| Object storage batch export | Upload multipart/versioning/manifest finalize cần checksum |

### 22.1. Bulk search: parse từng item

Một response bulk search có thể chứa status/error cho mỗi operation. Phải map <code>_id</code> hoặc request position → logical record; phân loại version conflicts, mapping errors, transient unavailable, và ambiguity sau timeout. Một HTTP-level success mà body có item errors không cho phép đánh dấu toàn batch CONFIRMED_APPLIED.

### 22.2. TSDB duplicate timestamp có thể làm sai count

Nếu hai logical events khác nhau cùng event time nhưng schema TSDB dùng point identity theo measurement/tag/time, một record có thể overwrite record khác mà server vẫn ACK writes. Nếu postcondition yêu cầu lưu **cả hai events**, cần stable event identity, raw history hoặc schema phù hợp; count writes accepted không chứng minh count events hiện diện.

### 22.3. Refresh lag và verified reads

Search/analytics indexing có thể trễ. Đối soát bằng query ngay sau insert không thấy item chưa đủ để kết luận chưa ghi. Chọn refresh/consistency/read path phù hợp, versioned expected state và bounded lag SLA.

## 23. Tóm tắt semantics: cùng “batch” nhưng khác bằng chứng

| Hệ | Phạm vi operation | Partial outcome | Cách xác minh |
|---|---|---|---|
| MongoDB bulkWrite | Ordered/unordered write models | Có write errors, write concern và result counts | Per-index errors + postcondition/readback |
| Redis pipeline | Nhiều commands qua một kết nối | Commands có thể thành công riêng, ACK lost | Per-command replies + keys/version |
| Redis MULTI/EXEC | Commands trong Redis transaction-style scope | Runtime errors không rollback mọi commands | Per-command results/readback |
| Cassandra BATCH | Logged/unlogged theo semantics CQL | Timeout/partial visibility và consistency | Postconditions từng key, LWT/version |
| Neo4j UNWIND trong transaction | Nhiều rows trong transaction | Commit boundary; split transactions partial | Commit ACK + identity readback |
| DynamoDB BatchWriteItem | Tối đa 25 put/delete | UnprocessedItems trả rõ trong successful response | Retry unprocessed, verify constraints |
| Search bulk API | Nhiều index operations | Per-item status/error trong response | Parse từng item + refresh/readback |
| Time-series ingest | Batch points theo engine | Point identity/collision/late policies | Verify canonical events, không chỉ response |

**Đừng suy từ tên API là transaction**, và đừng đánh đồng trạng thái request với trạng thái logical records. Mỗi driver cần một **result adapter** chuyển bằng chứng cấp request/operation thành ledger state đúng, còn những trường hợp không chứng minh được phải giữ UNKNOWN.

## 24. Batch result adapter: hợp đồng thống nhất ở application layer

Một abstraction hữu ích cho nhiều backends:

~~~java
public enum ItemOutcome {
    CONFIRMED_APPLIED,
    CONFIRMED_ALREADY_APPLIED,
    REJECTED_PERMANENT,
    NOT_PROCESSED_RETRYABLE,
    UNKNOWN
}

public record ItemResult(
        String recordId,
        String attemptId,
        ItemOutcome outcome,
        String code,
        String proofReference
) {}
~~~

<code>NOT_PROCESSED_RETRYABLE</code> là kết quả **attempt**, chưa chắc một canonical ledger state terminal; nó thường chuyển record trở lại PENDING với backoff. <code>UNKNOWN</code> giữ riêng. Một adapter không được biến aggregate mutation count thành individual success nếu driver thiếu bằng chứng.

### 24.1. Một request-level response có thể sinh nhiều ItemResults

~~~text
Request:
  r1,r2,r3,r4

Results:
  r1 -> CONFIRMED_APPLIED
  r2 -> CONFIRMED_ALREADY_APPLIED
  r3 -> REJECTED_PERMANENT
  r4 -> NOT_PROCESSED_RETRYABLE
~~~

Nếu request timeout mà không có reliable per-item evidence:

~~~text
r1,r2,r3,r4 -> UNKNOWN (nếu cả bốn có thể đã được gửi)
~~~

Những items chưa được đưa vào request do bounded queue/ordered stop được giữ PENDING. Cần ghi chính xác **submitted set**, không đánh dấu UNKNOWN cả file 10.000 records khi chỉ 100 được gửi.

### 24.2. Split unknown theo phạm vi nhỏ nhất có bằng chứng

Nếu driver đã xác nhận r1/r2, nhưng mất response cho phần còn lại, **không** hạ r1/r2 thành UNKNOWN. Ngược lại, nếu response toàn request mất trước khi parse, không tự giữ “success” từ log debug không chắc chắn. Evidence phải có nguồn, version, operationId và bối cảnh consistency.

## 25. Java: mô hình RecordState, kết quả và ledger

Một hợp đồng Java 17 để tách source ingestion khỏi driver:

~~~java
public enum RecordState {
    OBSERVED,
    REJECTED_PRE,
    PENDING,
    IN_FLIGHT,
    CONFIRMED_APPLIED,
    CONFIRMED_ALREADY_APPLIED,
    REJECTED_POST,
    UNKNOWN
}

public record LedgerRecord(
        String jobId,
        String recordId,
        String businessKey,
        String payloadHash,
        RecordState state,
        long stateVersion,
        String lastAttemptId
) {}

public record OperationIntent(
        String jobId,
        String recordId,
        String operationId,
        String businessKey,
        String payloadHash,
        int attemptNumber
) {}
~~~

Các types nên nằm trong files Java tương ứng khi triển khai. <code>OperationIntent</code> cố ý chứa **stable operationId** và <code>attemptNumber</code> riêng; business key/hash không thay đổi khi retry cùng operation.

### 25.1. Repository interface

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

interface JobLedgerRepository {
    void registerObserved(
            String jobId, String recordId,
            String businessKey, String payloadHash);

    // CAS: transition chỉ thành công nếu state/version
    // của row vẫn đúng như caller quan sát.
    boolean changeState(
            String jobId,
            String recordId,
            long expectedVersion,
            RecordState expectedState,
            RecordState nextState,
            String attemptId,
            String proofReference);

    Optional<LedgerRecord> find(
            String jobId, String recordId);

    List<LedgerRecord> snapshot(String jobId);

    List<LedgerRecord> claimDueUnknown(
            String workerId, Instant now, int limit);
}
~~~

<code>claimDueUnknown</code> nên có lease/fencing hoặc CAS, tránh hai reconcilers nhận cùng record mà không biết nhau. Interface không tự định nghĩa transaction giữa ledger và remote NoSQL; application cần lựa chọn authoritative store và recovery policy.

### 25.2. Chuyển trạng thái theo optimistic concurrency

Nếu ledger dùng MongoDB, có thể dùng filter gồm <code>_id</code>, <code>state</code>, <code>stateVersion</code> và update với <code>$set</code>/<code>$inc</code> nguyên tử trên một document:

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;

var match = Filters.and(
    Filters.eq("_id", stableLedgerId),
    Filters.eq("state", expectedState.name()),
    Filters.eq("stateVersion", expectedVersion)
);

var change = Updates.combine(
    Updates.set("state", nextState.name()),
    Updates.set("lastAttemptId", attemptId),
    Updates.inc("stateVersion", 1L)
);

// Dùng updateOne hoặc findOneAndUpdate từ collection đã inject.
// Kiểm tra matchedCount/returned document; 0 nghĩa CAS không thắng.
// Không blind retry transition với expectedVersion cũ.
~~~

Biến <code>stableLedgerId</code>, <code>expectedState</code>, <code>nextState</code>... đến từ application. Mẫu này chỉ minh họa cách dùng filter có điều kiện; production cần validation state transition, auth scope, proof metadata và xử lý write concern. <code>matchedCount=0</code> có thể do stale version hoặc ledger ID không tồn tại, phải readback để biết.

### 25.3. Cấm cập nhật từ terminal state xuống UNKNOWN

Một policy:

~~~text
Allowed:
  OBSERVED -> REJECTED_PRE / PENDING
  PENDING -> IN_FLIGHT
  IN_FLIGHT -> PENDING / UNKNOWN / CONFIRMED_* / REJECTED_POST
  UNKNOWN -> PENDING / CONFIRMED_* / REJECTED_POST

Denied without corrective job:
  CONFIRMED_APPLIED -> PENDING
  CONFIRMED_ALREADY_APPLIED -> UNKNOWN
  REJECTED_PRE -> IN_FLIGHT
  REJECTED_POST -> CONFIRMED_APPLIED
~~~

Một job correction mới nên có <code>newJobId</code> hoặc <code>revision</code>/audit chain, không “sửa lại quá khứ” vô dấu vết để chống counters.

## 26. Java: tính báo cáo từ snapshot, không từ số callback

Một hàm đếm từ các <code>LedgerRecord</code> mà không tăng counter theo mỗi attempt:

~~~java
import java.util.Collection;
import java.util.EnumMap;
import java.util.Map;

public record BatchReport(
        long distinct,
        long observed,
        long accepted,
        long satisfied,
        long rejected,
        long unresolved,
        long applied,
        long alreadyApplied,
        long pending,
        long inFlight,
        long unknown
) {}

static BatchReport computeReport(
        Collection<LedgerRecord> rows) {

    Map<RecordState, Long> counts =
        new EnumMap<>(RecordState.class);

    for (RecordState s : RecordState.values()) {
        counts.put(s, 0L);
    }

    // Caller phải đưa một row/identity từ một snapshot.
    for (LedgerRecord row : rows) {
        counts.merge(row.state(), 1L, Long::sum);
    }

    long observed = counts.get(RecordState.OBSERVED);
    long rejectedPre = counts.get(RecordState.REJECTED_PRE);
    long applied = counts.get(RecordState.CONFIRMED_APPLIED);
    long already = counts.get(
        RecordState.CONFIRMED_ALREADY_APPLIED);
    long rejectedPost = counts.get(RecordState.REJECTED_POST);
    long pending = counts.get(RecordState.PENDING);
    long inFlight = counts.get(RecordState.IN_FLIGHT);
    long unknown = counts.get(RecordState.UNKNOWN);

    long distinct = rows.size();
    long accepted = pending + inFlight
        + applied + already + rejectedPost + unknown;

    if (distinct != observed + rejectedPre + accepted) {
        throw new IllegalStateException(
            "Batch count invariant failed");
    }

    return new BatchReport(
        distinct,
        observed,
        accepted,
        applied + already,
        rejectedPre + rejectedPost,
        observed + pending + inFlight + unknown,
        applied,
        already,
        pending,
        inFlight,
        unknown
    );
}
~~~

Ở đây <code>unresolved</code> bao gồm OBSERVED vì trước khi intake hoàn tất những rows đó chưa được phân loại; nếu dashboard chỉ xét **accepted unresolved**, dùng <code>pending+inFlight+unknown</code> và hiển thị OBSERVED riêng. Báo cáo từ <code>snapshot()</code> cần bảo đảm không có hai rows cùng <code>(jobId,recordId)</code>; một database GROUP BY hoặc index unique hỗ trợ, còn Java nên có assertion nếu dữ liệu từ nhiều sources.

### 26.1. Không lấy rows từ các snapshots lệch nhau

Nếu paging ledger trong lúc states thay đổi, có thể đọc cùng record hai lần hoặc bỏ record tùy cursor/consistency. Muốn báo cáo chốt, lấy snapshot transactionally consistent ở backend hỗ trợ, hoặc dừng job writes tại cutoff và reconcile stable version. Nếu chỉ có eventual materialized view, hiển thị <code>asOf</code>, <code>isProvisional=true</code> và recompute khi kết thúc.

### 26.2. Kiểm tra source expected IDs

Một snapshot có 100 ledger rows không tự chứng minh manifest có 100 IDs giống nhau. Cần so:

~~~text
manifest IDs:
  set expected

ledger IDs:
  set observed

missingLedgerIds = expected - observed
unexpectedLedgerIds = observed - expected
duplicateLedgerEntries = countPerId > 1
~~~

Nếu manifest chỉ có expected count mà không có IDs, đối chiếu bằng source positions/checksum; không thể suy missing identities chỉ từ tổng.

### 26.3. Mối liên hệ với audit metrics

Metric <code>batch_attempts_total</code> tăng mỗi attempt; <code>batch_records_state</code> nên là gauge theo canonical state từ ledger; <code>batch_unknown_age_seconds</code> là histogram/gauge theo policy. Không tăng <code>batch_written_total</code> mỗi lần callback nhận cùng ACK vì retry/resubscription có thể khiến callback lặp. Dùng sự kiện **chuyển trạng thái duy nhất** hoặc periodic recomputation.

## 27. Java: điều phối theo batch, mapping index và backoff

Một cấu trúc không phụ thuộc vendor:

~~~java
import java.util.List;
import java.util.Map;

public record PlannedBatch(
        String batchId,
        List<OperationIntent> operations
) {}

public record BatchAttemptResult(
        String batchId,
        List<ItemResult> knownItems,
        List<String> ambiguousRecordIds
) {}

interface BatchTransport {
    BatchAttemptResult submit(PlannedBatch batch);
}

interface BatchReconciler {
    ItemResult resolveUnknown(OperationIntent intent);
}
~~~

Backend adapter phải:

1. Lưu thứ tự/identity mapping input trước khi gửi.
2. Tách operations chưa được gửi do local validation/budget.
3. Khi response thành công, diễn giải individual semantics của backend.
4. Khi exception có partial evidence, giữ mọi bằng chứng đó.
5. Khi network timeout, chỉ đánh UNKNOWN cho **submitted/possibly submitted** records.
6. Không suy “no item error” = success nếu write concern/response ambiguous.
7. Đăng ký retry đúng subsets và giữ stable keys.
8. Persist ledger state/proof bằng CAS.

### 27.1. Không dùng list index như identity bền

Trong MongoDB bulkWrite, lỗi có operation index tương ứng với danh sách models đã dựng. Index có ích để map về recordId **trong attempt đó**. Nhưng khi retry chỉ phần thất bại, indices thay đổi. Audit phải ghi recordId/attemptId, không dùng <code>bulkIndex=3</code> làm khóa vĩnh viễn.

### 27.2. Backoff có jitter

~~~text
Attempt 1 -> lỗi transient
Delay ≈ 100ms (+jitter)
Attempt 2 -> lỗi transient
Delay ≈ 200ms (+jitter)
Attempt 3 -> UNKNOWN hoặc stop theo budget
~~~

Các con số minh họa. Dùng deadline toàn batch/job, quotas theo backend, không để nhiều workers retry cùng lúc gây thundering herd. Với DynamoDB UnprocessedItems, retry đúng phần chưa processed; với Redis pipeline timeout, không có subset đáng tin thì reconcile trước.

### 27.3. Retry state và scheduler

Một durable work queue có thể chứa reference tới ledger row; scheduler chỉ claim nếu state PENDING và <code>nextAttemptAt</code> đến hạn. Chỉ số in-flight phải bao gồm timeout/lease handling. Không lưu mọi retry timer chỉ trong JVM memory khi job cần tiếp tục qua restart.

## 28. Ranh giới atomicity: ledger, destination và outbox

Một pipeline điển hình:

~~~mermaid
flowchart TD
    A["Immutable source manifest"] --> B["Durable inbox + ledger"]
    B --> C["Batch planner"]
    C --> D["NoSQL destination"]
    D --> E["Response adapter"]
    E --> F["CAS ledger transition"]
    F --> G["Job report"]
    H["Reconciler UNKNOWN"] --> D
    H --> F
    I["Backoff scheduler"] --> C
~~~

### 28.1. Crash giữa destination commit và ledger update

~~~text
T0 Ledger r7=IN_FLIGHT.
T1 Worker gửi Put/Insert.
T2 Destination commit.
T3 Process crash trước khi ledger CONFIRMED_APPLIED.
T4 Lease expires -> r7 UNKNOWN.
T5 Readback r7 theo stable businessKey và version.
T6 Kết quả match -> CONFIRMED_ALREADY_APPLIED.
~~~

Không coi r7 lost hoặc failed, không tăng business count hai lần. Một hệ nếu có transaction chung giữa ledger và destination có thể giảm cửa sổ này; nhưng cross-store writes không thể tự atomic chỉ vì nằm cùng một Java method.

### 28.2. Crash giữa ledger accepted và dispatch

~~~text
T0 Durable inbox + ledger=PENDING.
T1 Process crash trước khi gửi batch.
T2 Worker restart, claim PENDING.
T3 Gửi cùng businessKey/operationId.
~~~

Đây là lý do intake ACK chỉ sau durable ledger commit. Không cần replay file từ đầu nếu ledger + payload/ref đã đủ; nếu replay, stable recordId giúp dedupe.

### 28.3. Transactional outbox

Nếu source-of-truth là MongoDB/SQL, có thể ghi business mutation và outbox event trong **transaction được hỗ trợ tại nguồn**. Projectors xử lý Cassandra/Redis/Neo4j idempotently và ghi projection ledger. Outbox giúp tránh “đã commit nguồn nhưng không phát event”, nhưng không biến destination updates thành cùng ACID transaction.

### 28.4. Sagas và compensations

Nếu một business operation cần nhiều kho có thể bị partial failure, có thể dùng saga/compensating actions phù hợp. Compensation cũng có thể timeout/UNKNOWN và đòi ID/ledger riêng; không chỉ gọi <code>rollback()</code> của MongoDB rồi coi Redis/Neo4j đã được khôi phục.

## 29. Bảo mật và quyền truy cập trong batch reconciliation

- Tenant/source identity phải từ authenticated context hoặc manifest đã được xác thực.
- <code>recordId</code> và <code>businessKey</code> phải có namespace để không collision giữa tenants.
- Reconciliation queries cần IAM/DB permissions riêng, không cho user dùng cursor/record ID để đọc tenant khác.
- Raw rejected payload có thể chứa PII; áp retention, encryption, redaction và restricted audit.
- Không log credentials, full access tokens hoặc payload chứa thẻ/secret.
- Export báo cáo batch cần role checking; các lỗi duplicate key có thể tiết lộ sự tồn tại của dữ liệu tenant khác.
- Idempotency key do caller gửi phải được bound vào principal, operation type và payload fingerprint; không cho một key cũ được tái sử dụng với payload khác.
- Retry controller và worker cần service-to-service authentication, hạn chế quyền ghi state terminal không kiểm chứng.
- Audit log ghi ai/worker nào thay đổi stateVersion và proofRef, tránh forge “đã ghi” qua API không xác thực.

### 29.1. Khi thông tin readback bị hạn chế

Không phải mọi worker được phép đọc toàn payload để so hash. Có thể dùng server-side fingerprint/version field hoặc một readback service có quyền được cấp tối thiểu, trả boolean proof có audit. Không mở rộng quyền admin cho mọi batch worker chỉ để làm đối soát.

### 29.2. Ẩn thông tin trong error codes

Một API trả “Order ID đã tồn tại ở tenant khác” có thể là rò rỉ dữ liệu. Public error nên đủ để caller hành động, còn audit detail nằm ở backend được bảo vệ. Đừng lấy exception message thô của DB in vào response cho mọi record.

## 30. Observability và SLO: UNKNOWN là chỉ số sản xuất quan trọng

| Metric | Mục đích | Hành động khi bất thường |
|---|---|---|
| sourceExpected vs distinctInput | Phát hiện mất input | Kiểm tra manifest/offset |
| physicalReceived vs distinct | Thấy redelivery/duplicates | Điều tra broker/retries |
| accepted, rejectedPre | Chất lượng schema/source | Validate schema contract |
| applied, alreadyApplied | Số records đạt postcondition | Báo cáo thành công theo mẫu số |
| rejectedPost by reason | Business/data conflicts | Review policy/source |
| pending/inFlight/UNKNOWN | Backlog và ambiguity | Dispatch/sweeper/reconcile |
| UNKNOWN age p95/p99 | Mức kéo dài unresolved | Escalate |
| attempts per record | Retry amplification | Throttle/backoff |
| lease expired count | Workers crash/stuck | Recovery |
| driver partial errors | Backend item failures | Phân tích write errors |
| destination throttle/latency | Backend capacity | Giảm concurrency/tối ưu keys |
| reconciliation mismatches | Ledger vs destination lệch | Backfill/rebuild |
| source checksum mismatch | Input drift | Freeze/re-issue job |
| projection lag | Outbox/read model stale | Restart/fix projector |
| DLQ size/age | Records cần can thiệp | Manual action |
| wrong-tenant rejection | Quyền truy cập | Security incident review |

### 30.1. Counter drift là một alert

Nếu job materialized successCount=9.700 nhưng ledger query có 9.699 confirmed applied records, không “chữa” bằng cách cộng bù một lần không có evidence. Đưa ra mismatch alert, đối chiếu snapshot/version và sửa nguyên nhân transition/counter update. Nếu cần rebuild metrics, regenerate từ ledger.

### 30.2. Không làm nổ metric cardinality

<code>recordId</code>, <code>orderId</code>, full payload hash và cursor token không nên trở thành labels vô hạn trong Prometheus-style metrics. Dùng backend/operation/outcome/error class/tenant tier; chi tiết từng item nằm trong job ledger và audit có quyền.

### 30.3. Mức hoàn thành theo SLA

Một bảng điều khiển nên hiển thị:

~~~text
Job import-2026-11-29-01
Source expected:       10,000
Distinct received:     10,000
Confirmed satisfied:    9,800
Terminal rejected:         70
Unresolved:               130
  Pending:                 80
  In-flight:               20
  Unknown:                 30
As of: 2026-11-29T08:10:00Z
Next reconciliation: 08:11
Status: PARTIAL / RECONCILING
~~~

Nếu business cho phép hoàn thành với rejects, phải có threshold và explicit approval; nếu yêu cầu 100% postcondition satisfied, <code>businessComplete</code> chỉ khi rejected/unresolved được xử lý theo policy. Không tự báo COMPLETED để che UNKNOWN.

## 31. Kiểm soát khả năng phục hồi: diễn tập và chốt job

Một job nên có quy trình chốt:

1. Xác minh manifest/cutoff, checksum và source expected IDs.
2. Chấm dứt intake hoặc ghi rõ snapshot version.
3. Chờ các leases hết/hoàn tất; không đóng job khi còn tác vụ chưa kiểm tra.
4. Reconcile UNKNOWN bằng đọc authoritative, retry idempotent hoặc manual review.
5. Phân loại conflict và DLQ có owner/reason/next action.
6. Tính lại ledger state counts từ một snapshot nhất quán.
7. Đối chiếu IDs/hash/version với destination và source manifest.
8. Kiểm tra downstream projection lag nếu job contract yêu cầu.
9. Xuất báo cáo với <code>asOf</code>, evidence refs, unresolved exceptions và approval.
10. Ghi trạng thái job cuối cùng không sửa ngầm; correction tiếp theo dùng job revision/report version mới.

### 31.1. Kết thúc kỹ thuật khác kết thúc nghiệp vụ

Có thể “không còn retryable work” nhưng còn 30 UNKNOWN cần manual review. Đó không phải thành công 100%. Một trạng thái <code>COMPLETE_WITH_EXCEPTIONS</code> chỉ được dùng khi business chấp nhận và báo cáo chi tiết unresolved, không gộp chúng vào rejected.

### 31.2. Review đối soát định kỳ

Ngay cả khi ledger báo mọi record applied, có thể cần nightly reconciliation để phát hiện destination bị xóa sai, TTL hết hạn, data corruption, hoặc projections không hội tụ. Đây là **current-state data quality check** mới, không được làm hỏng audit lịch sử của job ingest.

### 31.3. Nếu nguồn đã hết retention

Khi source/broker không còn payload gốc để replay nhưng ledger chứa UNKNOWN, có thể không có cách xác minh/khôi phục đầy đủ. Cần sao lưu manifest, raw payload/ref và idempotency metadata tối thiểu lâu hơn reconciliation horizon, đồng thời cảnh báo trước khi retention cắt mất khả năng cứu dữ liệu.

## 32. Anti-pattern và cách sửa

| Anti-pattern | Vì sao nguy hiểm | Hướng sửa |
|---|---|---|
| Count HTTP 200 như số inserted records | Một response có thể chứa nhiều operations và per-item errors | Đọc evidence theo từng item |
| Count exception như cả batch failed | Partial writes có thể đã commit | Per-index error mapping và UNKNOWN |
| Coi timeout là “chưa ghi” | Response có thể mất sau commit | Readback/idempotent retries |
| Gộp UNKNOWN vào REJECTED | Che ambiguity, dễ mất dữ liệu | Giữ state riêng + SLA |
| Coi mọi duplicate key là error | Có thể đã đạt postcondition từ attempt trước | Compare business ID/hash/version |
| Coi mọi duplicate key là success | Có thể cùng key nhưng sai payload | Conflict detection |
| Coi mỗi attempt là một record | Retry làm inflate mẫu số | Stable record identity |
| Coi physical deliveries là distinct inputs | Broker redelivery làm sai coverage | Dedupe theo source ID |
| Không giữ raw rejected row ID | Không thể đối soát source manifest | Durable rejected ledger |
| ACK intake khi payload còn ở heap | Crash làm mất việc đã nhận | Durable inbox trước ACK |
| Chỉ lưu counters, không có per-item ledger | Không giải thích missing/duplicate IDs | Canonical state theo record |
| Tăng writtenCount trong mỗi callback | Callback có thể chạy lại | State transition duy nhất + recompute |
| Update ledger state vô điều kiện | Stale worker ghi đè kết luận mới | CAS stateVersion/fencing |
| IN_FLIGHT lease expired = PENDING không kiểm tra | Server có thể đã commit | UNKNOWN/readback |
| Retry với UUID mới | Ghi trùng logical effects | Stable operationId/businessKey |
| Dedupe TTL ngắn hơn replay | Event cũ bị áp lại | Retention/conditional postcondition |
| So source count = destination count | Missing và duplicates có thể triệt tiêu | Compare IDs/hashes/versions |
| Trộn counters từ các timestamps khác nhau | Tổng không cân | Consistent snapshot/asOf |
| Dùng aggregate modifiedCount làm per-item ACK | Không biết item nào modified | Per-op evidence/readback |
| MongoDB ordered error nghĩa toàn batch rollback | Writes trước lỗi vẫn có thể commit | Parse partial result |
| MongoDB unordered error nghĩa sau index lỗi không chạy | Unordered vẫn thử các operations khác | Per-index classification |
| Redis pipeline = ACID transaction | Commands thành công riêng lẻ | Per-command results/dedupe |
| Redis MULTI có rollback như SQL | Runtime errors có thể không rollback trước đó | Read replies, design idempotent |
| Cassandra BATCH để tăng throughput mọi partition | Coordinator/batch log overhead | Async statements đúng key, bounded concurrency |
| Cassandra write timestamp là business revision | Stale event có thể thắng | Domain version/CAS |
| Neo4j UNWIND có RETURN nên đã commit | Commit còn có thể fail/ambiguous | Verify transaction commit |
| DynamoDB BatchWriteItem thành insert-only | Put có thể overwrite | Conditional PutItem/transaction |
| Bỏ UnprocessedItems | Dữ liệu chưa được ghi bị mất | Retry exact subset có budget |
| Re-run toàn BatchWriteItem khi có UnprocessedItems | Repeat processed writes không cần thiết | Retry only unprocessed |
| Không xem GSI/search index lag | Readback missing giả | Authoritative/strong read khi phù hợp |
| Dùng một job success cho bốn projections | Cross-store có partial state | Per-projection ledger |
| Retry đến vô hạn | Hot backend càng quá tải | Backoff/jitter/attempt cap |
| Bỏ rejected/conflict khỏi báo cáo | Số lượng trông thành công giả | Reason counts và manual review |
| Đóng job khi còn UNKNOWN mà không ghi rõ | Không ai chịu trách nhiệm xử lý | Exceptions report + owner |
| Metrics có label từng recordId | Cardinality/privacy problem | Aggregated metrics, protected audit |

### 32.1. Ba câu hỏi phải trả lời trong code review

1. **Nếu một write đã commit nhưng response bị mất:** record thuộc trạng thái nào, bằng chứng phục hồi là gì?
2. **Nếu một batch có 100 operations và 3 errors:** hệ có biết chính xác operations nào thành công, chưa thử và UNKNOWN không?
3. **Nếu source và destination đều báo 10.000:** đã so identity/hash/version hay chỉ so tổng count?

Nếu code chỉ có <code>successCount++</code> và <code>failureCount++</code> mà không trả lời được ba câu hỏi, báo cáo chưa đủ để đối soát đáng tin.

## 33. Case study: import đơn hàng qua MongoDB và ba read models

Một service nhập Orders từ file theo ngày. MongoDB giữ nguồn sự thật, Redis cache chi tiết đơn, Cassandra giữ timeline và Neo4j giữ quan hệ khách hàng–đơn hàng.

~~~mermaid
flowchart TD
    A["Signed CSV manifest"] --> B["Durable job inbox"]
    B --> C["Validate + ledger"]
    C --> D["MongoDB order write"]
    D --> E["MongoDB outbox"]
    E --> F["Projector workers"]
    F --> G["Redis cache"]
    F --> H["Cassandra timeline"]
    F --> I["Neo4j graph"]
    J["Independent reconciler"] --> C
    J --> D
    J --> G
    J --> H
    J --> I
~~~

### 33.1. Input cụ thể

Giả sử manifest có 12 logical records <code>o01..o12</code> và physical deliveries gồm 14 occurrences vì <code>o04</code> và <code>o09</code> bị gửi lại một lần.

~~~text
Manifest expected distinct IDs: 12
Physical received occurrences: 14
Distinct registered inputs:    12

Validation:
  o11: invalid currency code -> REJECTED_PRE
  o12: missing tenant source -> REJECTED_PRE

Accepted: o01..o10 (10 records)
~~~

Batch A (ordered MongoDB) gồm <code>o01,o02,o03,o04,o05</code>:

~~~text
o01 -> confirmed insert
o02 -> confirmed insert
o03 -> duplicate business key, payload conflict
o04 -> not attempted after ordered error
o05 -> not attempted after ordered error
~~~

Batch B (unordered) gồm <code>o06,o07,o08,o09,o10</code>:

~~~text
o06 -> confirmed insert
o07 -> confirmed insert
o08 -> readback shows identical existing Order (retry)
o09 -> timeout, cannot prove outcome
o10 -> timeout, cannot prove outcome
~~~

Đây là **một giả định có evidence per-item** trong case study; nếu toàn bộ Batch B trả network timeout không có partial response, không tự phân loại o06–o08 như trên. Cần có ACK/authoritative readback đã được ghi trước timeout để khẳng định.

### 33.2. Snapshot báo cáo ban đầu

| State | IDs | Số lượng |
|---|---|---:|
| CONFIRMED_APPLIED | o01, o02, o06, o07 | 4 |
| CONFIRMED_ALREADY_APPLIED | o08 | 1 |
| REJECTED_POST | o03 | 1 |
| PENDING | o04, o05 | 2 |
| UNKNOWN | o09, o10 | 2 |
| REJECTED_PRE | o11, o12 | 2 |
| IN_FLIGHT | — | 0 |
| **Tổng distinct** | o01–o12 | **12** |

Check:

~~~text
accepted = 10
accepted states = 4 + 1 + 1 + 2 + 2 = 10

satisfied = 4 + 1 = 5
rejected = 1 + 2 = 3
unresolved = 2 + 2 = 4

satisfied + rejected + unresolved = 5 + 3 + 4 = 12
~~~

Nếu reporter ghi “8 successes” vì physical deliveries/requests đã ACK, số liệu đã sai. Nếu reporter ghi “8 failures” vì exception count, cũng sai.

### 33.3. Reconciliation sau restart

- o04 và o05 được claim từ PENDING, gửi theo stable key; cả hai được xác nhận ghi.
- o09 đọc authoritative MongoDB thấy cùng <code>orderId</code>, <code>tenantId</code> và hash/version → CONFIRMED_ALREADY_APPLIED.
- o10 không thấy qua authoritative read đã đủ tin cậy và operation insert-only idempotent → retry cùng ID; được xác nhận ghi.
- o03 có ID đã tồn tại nhưng khác payload; vẫn REJECTED_POST chờ business resolution.

Snapshot mới:

~~~text
CONFIRMED_APPLIED         = 7 (o01,o02,o04,o05,o06,o07,o10)
CONFIRMED_ALREADY_APPLIED = 2 (o08,o09)
REJECTED_POST             = 1 (o03)
REJECTED_PRE              = 2 (o11,o12)
PENDING                   = 0
IN_FLIGHT                 = 0
UNKNOWN                   = 0

satisfied = 9
rejected = 3
unresolved = 0
distinct = 12
~~~

Tổng 9+3=12. Việc báo job “COMPLETED_WITH_REJECTIONS” có hợp lệ không phụ thuộc business acceptance policy; nếu yêu cầu 12/12 Orders hợp lệ thì còn phải sửa nguồn và tạo corrective job.

### 33.4. Projections không chia sẻ MongoDB transaction

Sau khi authoritative MongoDB xác nhận o09, có thể:

~~~text
o09:
  MongoDB:  CONFIRMED_ALREADY_APPLIED
  Redis:    CONFIRMED_APPLIED
  Cassandra: UNKNOWN
  Neo4j:    PENDING
~~~

Không báo tất cả read models đã hội tụ; tách projection-level <code>sourceRecordId + projectionName</code> keys, retry idempotently và đo lag. Nếu Neo4j đang ngưng hoạt động, job ingest Orders có thể vẫn đạt authoritative postcondition nhưng projection job cần trạng thái riêng.

### 33.5. Dashboard phù hợp

~~~text
Job: import-orders-2026-11-29
Expected input: 12
Physical deliveries: 14
Distinct input: 12
Accepted: 10
Rejected pre-validation: 2
Confirmed postcondition: 9
Rejected after intake: 1
Unknown: 0
Pending/inflight: 0
As-of: 2026-11-29T08:30:00Z
Job result: COMPLETED_WITH_REJECTIONS
Projection convergence: PARTIAL (tracked separately)
~~~

Một báo cáo đầy đủ cho phép người vận hành giải thích *o03 là conflict*, *o11/o12 là invalid*, và *o09 đã commit trước khi mất ACK*. Không cần suy đoán từ tổng số.

## 34. Bài thực hành: xây Batch Reconciliation Service

**Mục tiêu:** xây một Java service/CLI nhận manifest, tạo durable ledger, gửi nhiều writes tới một kho NoSQL, phân loại partial errors và tái lập báo cáo đúng sau crash/retry.

### Phần A — Chuẩn bị dữ liệu

Tạo 1.000 logical records có IDs ổn định:

~~~json
{
  "jobId": "demo-import-001",
  "recordId": "row-0001",
  "tenantId": "tenant-a",
  "businessKey": "tenant-a:order-0001",
  "schemaVersion": 1,
  "payloadHash": "sha256:...",
  "amountCents": 129900
}
~~~

Gắn <code>sourcePosition</code> cho mỗi record và manifest với expectedIds/expectedCount/checksum. Tạo 100 physical redeliveries không đổi ID, 20 validation errors, 10 business conflicts và 20 potential timeout cases. Các counts mô tả dữ liệu sinh cho test, **không phải expected terminal report** khi chưa định nghĩa chính xác effect của mỗi timeout.

### Phần B — State machine và schema

Thiết kế ledger với unique <code>(jobId,recordId)</code>, stateVersion, attempt history, businessKey/hash, lease và proofRef. Viết:

~~~java
interface ReconciliationService {
    void registerSourceManifest(String jobId, SourceManifest manifest);
    void ingestRecord(InputEnvelope input);
    void submitPending(String jobId, int maxItems);
    void reconcileUnknown(String jobId, int maxItems);
    BatchReport report(String jobId);
}
~~~

<code>SourceManifest</code> và <code>InputEnvelope</code> là application types người học tự định nghĩa. Đặt rule: không có sourceId/recordId cũng phải giữ raw input position để REJECTED_PRE có thể được đếm.

### Phần C — Mock backend có lỗi từng phần

Một fake <code>BatchTransport</code> nhận 10 operations, trả:

~~~text
r1,r2,r3 -> success with valid proof
r4       -> terminal conflict
r5,r6    -> not processed
r7,r8    -> unknown (lost ACK)
r9,r10   -> confirmed already-applied
~~~

Chứng minh:

- Không mark cả 10 records thành success.
- Retry chỉ r5/r6 nếu backend xác nhận chưa processed.
- Reconcile r7/r8 qua stable businessKey/expected hash.
- r4 không được retry vô hạn.
- r9/r10 được count satisfied nhưng không count new inserts.
- Mỗi logical record chỉ có một state snapshot.

### Phần D — MongoDB integration test

Sử dụng MongoDB test container/replica set khi cần transaction semantics. Test <code>bulkWrite</code> ordered và unordered:

1. Insert hai Orders đầu.
2. Tạo duplicate-key ở item thứ ba.
3. Quan sát operation indexes/write errors/partial result.
4. Đối chiếu ordered item thứ tư chưa attempted và unordered item thứ tư có thể đã executed.
5. Dùng same stable <code>_id</code> để thử retry.
6. Cho same <code>_id</code> nhưng hash khác để thử conflict.
7. Tạo timeout/crash mô phỏng sau destination commit trước ledger update.
8. Readback và xác nhận UNKNOWN được phân loại đúng.

Nếu test chỉ dựa vào mock exception, chưa chứng minh driver result semantics thực.

### Phần E — Thêm backend thứ hai

Chọn một:

| Backend | Bài kiểm thử chính |
|---|---|
| DynamoDB | UnprocessedItems exact subset, Put không có condition |
| Redis | Pipeline partial replies, INCR retry không idempotent |
| Cassandra | Logged/unlogged BATCH semantics và WriteTimeout uncertainty |
| Neo4j | UNWIND transaction commit/rollback boundary, version conflicts |
| Search | Bulk response HTTP 200 nhưng per-item errors |
| Time-series | Same-timestamp logical collision và readback |

Mỗi adapter phải trả <code>ItemResult(recordId,attemptId,outcome,...)</code> hoặc một UNKNOWN scope có lý do. Không xây common adapter che mất semantics quan trọng của backend.

### Phần F — Fault injection

| Fault | Kỳ vọng |
|---|---|
| Crash trước intake commit | Không ACK nhận bền, có thể redeliver |
| Crash sau ledger PENDING trước submit | Resume và submit đúng một logical record |
| Crash sau DB commit trước ledger ACK | UNKNOWN → readback → satisfied |
| Hai workers claim cùng PENDING | CAS cho một winner |
| Worker cũ nhận ACK sau lease expired | Không overwrite state mới |
| Batch timeout toàn response | Chỉ submitted scope thành UNKNOWN |
| Duplicate redelivery 10 lần | Distinct count không đổi |
| Dedupe TTL hết hạn | Stable backend identity vẫn bảo vệ |
| Cursor/readback eventual delay | Không kết luận rejected quá sớm |
| Retry throttle storm | Backoff+concurrency budgets áp dụng |
| Source checksum mismatch | Chặn finalize/điều tra |
| Projection ghi một phần | Source vs projection ledgers tách riêng |

### Phần G — Assert các bất biến

Với mỗi snapshot:

~~~text
U = OBSERVED + REJECTED_PRE + ACCEPTED
ACCEPTED = PENDING + IN_FLIGHT + APPLIED
         + ALREADY_APPLIED + REJECTED_POST + UNKNOWN

SATISFIED = APPLIED + ALREADY_APPLIED
REJECTED = REJECTED_PRE + REJECTED_POST
UNRESOLVED = OBSERVED + PENDING + IN_FLIGHT + UNKNOWN

U = SATISFIED + REJECTED + UNRESOLVED
~~~

Và so distinct source identities, ledger identities, destination business keys và hashes/versions. Không chỉ assert counters; kiểm tra rằng từng <code>recordId</code> có expected state và reason.

### Phần H — Báo cáo nghiệm thu

| Tiêu chí | Bằng chứng |
|---|---|
| Source coverage | Manifest checksum, expected/received IDs |
| Logical identity | Stable recordId, dedupe redeliveries |
| Intake durability | Crash/restart không mất accepted inputs |
| State correctness | CAS transitions, exclusive states |
| Batch result mapping | Per-operation index/ID → outcome |
| Partial writes | Ordered/unordered behavior được nhận diện |
| UNKNOWN handling | Readback, bounded retry, owner/SLA |
| Idempotency | Retry không double effects |
| Security | Tenant-bound IDs/cursors, audit redaction |
| Multi-store | Projection status riêng |
| Metrics | Unknown age, attempts, mismatches |
| Final report | As-of, counts, equations, approval policy |

**Tiêu chí đạt:** source coverage khớp manifest, mỗi distinct logical record có đúng một state và reason, tổng các trạng thái cân bằng tại cùng snapshot, UNKNOWN không bị nuốt hoặc biến thành rejection giả, và chạy lại sau crash/retry không tạo duplicate business effects.

## 35. Câu hỏi tự đánh giá

1. Tại sao một batch request thất bại không đồng nghĩa mọi item thất bại?
2. Physical delivery khác logical record ở điểm nào?
3. Một logical record có thể có nhiều attempts không?
4. Số inserts vật lý có luôn bằng số records đạt postcondition không?
5. Source expected count khác distinct received count như thế nào?
6. Nếu source 10.000 records nhưng ledger 9.998, vì sao chưa được gọi complete?
7. Record không parse được có nên biến mất khỏi mẫu số không?
8. Tại sao cần durable inbox trước HTTP 202 hoặc broker ACK theo policy?
9. Accepted có đồng nghĩa database đã commit không?
10. Các trạng thái nào nên mutually exclusive trong canonical ledger?
11. UNKNOWN khác REJECTED_POST ở điểm nào?
12. Tại sao lease expired của IN_FLIGHT không chứng minh write chưa áp?
13. CONFIRMED_ALREADY_APPLIED có phải một insert mới không?
14. Khi nào duplicate-key conflict là idempotent success?
15. Khi nào cùng business key cần coi là business conflict?
16. Hai công thức chính cho distinct/accepted counts là gì?
17. Vì sao materialized counters phải được đối chiếu với ledger?
18. Vì sao cộng trạng thái từ nhiều timestamps làm tổng không cân?
19. Một job có thể có 100% resolved success nhưng còn nhiều UNKNOWN không?
20. Làm thế nào phân biệt intakeComplete với businessComplete?
21. Vì sao chỉ so expectedCount và actualCount không phát hiện missing+duplicate?
22. Manifest checksum hỗ trợ điều gì, và không thay thế điều gì?
23. Postcondition của insert-only khác increment counter như thế nào?
24. Timeout sau remote write có thể tạo unknown outcome vì sao?
25. Positive readback proof khác negative readback proof ở độ tin cậy nào?
26. Tại sao eventual index read không thấy item không chứng minh chưa ghi?
27. Với Redis INCR timeout, blind retry có thể gây hậu quả gì?
28. CAS stateVersion bảo vệ khỏi race giữa những worker nào?
29. Stable operationId khác attemptId thế nào?
30. Dedupe TTL phải liên hệ thế nào với replay window?
31. MongoDB ordered và unordered bulkWrite khác nhau ra sao?
32. MongoBulkWriteException cần map lỗi theo thông tin nào?
33. Vì sao aggregate modifiedCount không đủ cho per-record outcome?
34. Write concern error có đồng nghĩa validation reject không?
35. Redis pipeline có bảo đảm rollback toàn bộ commands không?
36. MULTI/EXEC có rollback mọi runtime errors như SQL transaction không?
37. Cassandra BATCH có phải cách tăng tốc mọi writes đa partition không?
38. Cassandra write timestamp có cùng ý nghĩa business revision không?
39. Neo4j UNWIND RETURN có chứng minh transaction commit không?
40. Khi chia Neo4j writes thành nhiều transactions, job có thể có partial commit không?
41. DynamoDB BatchWriteItem giới hạn operations/request thường là bao nhiêu?
42. UnprocessedItems của DynamoDB phải được xử lý ra sao?
43. BatchWriteItem có hỗ trợ conditional Put như PutItem không?
44. Bulk search HTTP 200 có bảo đảm mỗi item đã index không?
45. Same timestamp point collision ở TSDB có thể làm sai đối soát nào?
46. Vì sao cần per-projection ledger cho MongoDB/Redis/Cassandra/Neo4j?
47. Những metric nào giúp phát hiện UNKNOWN tích lũy?
48. Vì sao không dùng recordId làm metric label vô hạn?
49. Một job có UNKNOWN=0 nhưng rejected>0 có luôn thành công không?
50. Báo cáo cần những bằng chứng gì để người vận hành tin rằng **không thiếu, không ghi trùng và không che trạng thái chưa xác định**?

**Kết luận:** Đối soát batch đáng tin phải bắt đầu từ **mẫu số và logical identity**, không từ số HTTP requests hoặc exceptions. “Đã nhận” là cam kết intake bền; “đã ghi” là postcondition có bằng chứng; “bị từ chối” là kết luận terminal có lý do; “chưa xác định” là trạng thái riêng cần readback/reconciliation. MongoDB, Redis, Cassandra, Neo4j, DynamoDB và các kho chuyên dụng có partial-result/atomicity/visibility khác nhau, nên Java phải giữ per-item ledger, mapping operation–record, stable idempotency keys, CAS transitions, bounded retry và audit. Một job chỉ có thể được xem là đã đối soát khi **tổng các trạng thái cân bằng trên cùng snapshot, từng ID được kiểm chứng và những ngoại lệ chưa giải quyết có người chịu trách nhiệm**.
