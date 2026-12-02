# Retry phần chưa thành công mà không tạo bản ghi trùng

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java thực hành truy cập những mô hình lưu trữ NoSQL gồm **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column) và **Neo4j** (graph). Khi dữ liệu được ghi theo lô, một lỗi thường không có nghĩa **toàn bộ lô thất bại**: một số bản ghi có thể đã được commit, vài phần tử bị từ chối rõ ràng, vài phần tử chưa được gửi, và một số phần tử đã gửi nhưng mất phản hồi nên **chưa biết kết quả**. Nếu gửi lại toàn bộ mà không có cơ chế chống trùng, hệ thống có thể tạo hai document, hai relationship hoặc thực hiện hai lần một tác động không thể hoàn tác.

Đề bài của chương **Thao tác hàng loạt** là:

> **Làm thế nào chỉ retry phần cần retry, giữ nguyên định danh của thao tác, phân biệt kết quả chưa chắc chắn và chứng minh không xuất hiện dữ liệu trùng khi nhiều workers, timeout hoặc restart?**

Một giải pháp đúng cần thiết kế **ngữ nghĩa từng phần tử**, **khóa chống trùng tại nguồn có thẩm quyền**, **sổ theo dõi tiến độ bền**, **retry có giới hạn**, **đối soát trước các trường hợp mơ hồ**, và kiểm thử cả **concurrency/failure**. Những yếu tố này quan trọng hơn việc chọn một API tên `bulkWrite`, `pipeline`, `BATCH` hay `UNWIND`.

Mục tiêu học tập:

- Phân biệt **thành công đã xác nhận**, **lỗi có thể thử lại**, **lỗi vĩnh viễn** và **kết quả chưa xác định** của *từng item*.
- Chọn **business key**, `operationId`, `payloadHash` và uniqueness constraint thích hợp để replay không tạo duplicate.
- Biết lúc nào retry **subset** và lúc nào phải **đọc đối soát** trước khi ra quyết định.
- Hiểu ranh giới transaction/atomicity của bulk ở MongoDB, pipeline Redis, Cassandra batch và Neo4j transaction.
- Viết **Java batch processor** với bounded attempts, deadline, backoff/jitter, progress ledger và restart-safe recovery.
- Thiết kế metrics, dead-letter queue (DLQ), negative tests và fault injection có bằng chứng.

Bài minh họa Java 17+, các Java drivers tương ứng và một số API tiêu biểu. Cấu hình thực tế, driver/server versions, write concerns và topology phải được xác minh theo môi trường. Mọi ví dụ chỉnh dữ liệu chỉ chạy trong **database/tenant test được cách ly**. Phạm vi bài là **xử lý đúng một batch ở cấp ứng dụng**, không giả định giao dịch xuyên MongoDB–Redis–Cassandra–Neo4j.

## 1. Tình huống: nhập 1.000 sự kiện đơn hàng

Một hệ thống nhận lô 1.000 sự kiện `OrderCreated` từ một kênh nhập dữ liệu. Mỗi sự kiện có:

~~~json
{
  "tenantId": "shop-a",
  "eventId": "event-000123",
  "orderId": "O-101",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "payload": {
    "totalMinor": 1599000,
    "currency": "VND"
  }
}
~~~

Trước khi ghi, pipeline có thể tạo bốn projections:

~~~text
Input event (stable tenantId + eventId)
              |
              v
    Validate/schema + normalize
              |
              v
      Durable input/operation log
              |
              +---- MongoDB order-events
              +---- Redis projection/cache
              +---- Cassandra history
              +---- Neo4j Order relationships
              |
              v
     Progress + reconciliation
~~~

**Mỗi kho có một kết quả ghi riêng.** Ghi MongoDB xong không chứng minh Redis, Cassandra hoặc Neo4j đã ghi. Đặt tất cả lời gọi trong một method Java không tạo transaction phân tán.

### 1.1. Batch gặp lỗi sau khi đã ghi một phần

Giả sử **lô ghi vào một kho** được chia thành các item:

| Trạng thái quan sát được | Số item minh họa | Ý nghĩa |
| --- | ---: | --- |
| `CONFIRMED_APPLIED` | 930 | Có phản hồi thành công theo write concern/quy tắc đã chọn |
| `PERMANENT_REJECTED` | 20 | Sai schema/quy tắc, không retry nguyên payload |
| `RETRYABLE_FAILED` | 30 | Lỗi có bằng chứng request chưa được áp dụng hoặc được phép replay nhờ idempotency |
| `INDETERMINATE` | 20 | Có thể đã commit; response bị mất/timeout hay nguồn chưa thể xác nhận |
| **Tổng** | **1.000** | Mỗi item đúng một trạng thái theo sổ theo dõi |

Nếu chương trình làm:

~~~java
try {
    bulkInsert(events);
} catch (Exception error) {
    bulkInsert(events); // SAI: retry tất cả 1.000 item!
}
~~~

thì 930 item đã thành công có thể bị ghi lại. Nếu sử dụng `insertOne` với ID tự sinh mới, duplicate là hiển nhiên. Nếu dùng một lệnh `INCR` trên Redis hoặc gửi email, việc lặp còn **tăng counter hoặc tạo side effect** dù tồn tại unique index ở một kho khác.

### 1.2. Không được hiểu “HTTP 500” bằng “0 item được ghi”

Một API upload có thể trả HTTP 500 vì socket timeout **sau khi server commit 970/1.000 item**. Client chỉ nhìn một status code không đủ xác định từng item. Cần endpoint/batch receipt và status cho phép tra cứu:

~~~text
POST /imports
  Idempotency-Key: import-2026-11-29-01

GET /imports/import-2026-11-29-01/status

=> batchStatus: PARTIAL
   applied: 930
   permanentRejected: 20
   retryableFailed: 30
   indeterminate: 20
~~~

Các số trên chỉ là ví dụ, không phải hợp đồng mặc định của MongoDB hay driver nào. Batch có thể trả **accepted** trước khi backend xử lý xong; API phải phân biệt accepted/processing/finalized.

## 2. Định nghĩa một item và danh tính ổn định

Một item là **một ý định nghiệp vụ có identity riêng**, không phải “hàng thứ 15 trong mảng Java”. Khi lô được chia nhỏ, reorder, retry hoặc chạy trên worker khác, **chỉ số mảng có thể đổi** nhưng danh tính thao tác phải giữ nguyên.

~~~java
import java.util.Map;

record BatchItem(
    String tenantId,
    String operationId,
    String aggregateId,
    int schemaVersion,
    String canonicalPayloadHash,
    Map<String, Object> payload
) {}
~~~

Một `operationId` nên:

- Được cấp **một lần trước lần gửi đầu tiên**.
- Ổn định qua attempts, worker restart, phân trang, queue redelivery và recovery.
- Được **scope theo tenant** (ví dụ khóa duy nhất trên `(tenantId, operationId)`) để tránh nhầm giữa tenants.
- Gắn với **cùng ý nghĩa/payload**. Cùng ID nhưng payload khác là xung đột, không phải một retry hợp lệ.
- Không phụ thuộc vào vị trí của item trong một batch cụ thể.
- Không tái dùng để mô tả một **ý định nghiệp vụ mới** chỉ vì hai ý định cùng nhắc tới Order.

### 2.1. Phân biệt bốn loại key

| Key | Ví dụ | Vai trò |
| --- | --- | --- |
| **Business key** | `(tenantId, orderId)` | Xác định một Order nghiệp vụ |
| **Operation ID** | `(tenantId, eventId)` | Xác định một lần quyết định/apply event |
| **Batch ID** | `import-2026-11-29-01` | Nhóm các items để theo dõi tiến độ |
| **Attempt ID** | `attempt-5c8d` | Theo dõi một lần gửi thử, không dùng chống trùng |

Không thay `operationId` bằng `attemptId` khi retry. Nếu mỗi attempt sinh một ID mới và nguồn dùng ID đó làm unique key, tất cả attempts trông như những lệnh mới.

### 2.2. Payload hash: kiểm tra idempotency key bị tái sử dụng sai

~~~text
op=event-000123
  payload A -> canonicalHash=sha256:AAA -> APPLIED

retry op=event-000123
  payload A -> canonicalHash=sha256:AAA -> ALREADY_APPLIED

new request op=event-000123
  payload B -> canonicalHash=sha256:BBB -> CONFLICT
~~~

Hash phải tính từ **dạng biểu diễn canonical của các trường quyết định**, gồm những trường cần bảo vệ như tenant, action, aggregate ID, quantity, currency, schema version và normalized values. Không hash trực tiếp một JSON text với thứ tự properties bất kỳ rồi kết luận payload khác; cũng không loại bỏ những field làm thay đổi nghiệp vụ chỉ để hai hash giống nhau. SHA-256 là ví dụ về digest; hash không thay thế xác thực, ACL hoặc validation.

### 2.3. Chống trùng ở nơi có thẩm quyền, không chỉ trong bộ nhớ Java

~~~java
Set<String> seenInThisJVM = new HashSet<>();

if (seenInThisJVM.add(item.operationId())) {
    save(item); // Không an toàn giữa 2 workers/restart.
}
~~~

Set này có thể giảm trùng trong một batch đã được normalize, nhưng **không đủ làm idempotency ledger**: một worker khác có Set riêng, JVM restart sẽ mất state, và network timeout sau commit không được giải quyết.

## 3. Phân loại outcome theo từng item

Mỗi item phải được ghi nhận theo **bằng chứng thực có**, không suy từ một exception chung:

| Outcome | Bằng chứng cần có | Hành động |
| --- | --- | --- |
| `CONFIRMED_APPLIED` | ACK đáp ứng write concern + contract đã chọn; hoặc reconcile tìm thấy đúng operation/payload | Không gửi lại chỉ để chắc ăn |
| `ALREADY_APPLIED` | Operation ID đã tồn tại **và payload khớp** | Coi là dedupe thành công về mặt lệnh |
| `PERMANENT_REJECTED` | Schema không hợp lệ, sai policy, ID được tái dùng sai | Ghi lỗi có cấu trúc; sửa dữ liệu/quy trình |
| `RETRYABLE_FAILED` | Thất bại tạm thời, có retry budget và operation replay-safe | Retry phần tử này với cùng operation ID |
| `INDETERMINATE` | Timeout/mất ACK/commit không rõ; chưa đủ bằng chứng | Tra ledger/nguồn, không khẳng định fail |
| `NOT_SENT` | Chưa được gửi qua driver hoặc pipeline stage | Có thể gửi lần đầu khi có budget |

Các trạng thái `NOT_SENT` và `RETRYABLE_FAILED` không đồng nghĩa: một item có thể còn nằm trong hàng chờ **chưa gửi**, trong khi item khác **đã gửi nhưng nhận lỗi**. Nếu driver không cung cấp per-item ACK, không được tự tạo danh sách confirmed bằng cách lấy tổng trừ số errors.

### 3.1. Lỗi tạm thời không tự bảo đảm write chưa áp dụng

“Network timeout” là một loại lỗi có thể phục hồi, nhưng **kết quả của write** có thể chưa xác định. Ví dụ server đã ghi, rồi connection mất khi trả response. Do đó:

~~~text
Transient infrastructure failure
           |
           v
Was a write possibly submitted?
     /                 \
    no                 yes/unknown
    |                       |
 NOT_SENT          INDETERMINATE
    |                       |
 send safely       reconcile or replay
                   only with durable idempotency
~~~

Đặc biệt nguy hiểm với `INSERT` ID tự sinh, `INCR`, thanh toán, gửi email hoặc bulk tạo edge không có constraint. Với operation replay-safe tại nguồn, một retry có thể hợp lệ *ngay cả khi commit trước đã xảy ra*, vì nguồn có cách nhận ra “đã áp dụng”; khi đó vẫn cần phát hiện **payload mismatch**.

### 3.2. Kết quả theo item không đồng nhất với trạng thái toàn batch

Một batch có thể là:

~~~text
RUNNING
  -> COMPLETED_ALL_APPLIED
  -> COMPLETED_WITH_REJECTIONS
  -> PARTIAL_NEEDS_RETRY
  -> PARTIAL_INDETERMINATE
  -> ABORTED
~~~

Trạng thái tổng phải **được tính từ các trạng thái item đã ghi bền**, không chỉ lấy HTTP status của lần gửi gần nhất. Nếu hệ có nhiều kho đích, mỗi cặp `(operationId, targetStore)` còn có trạng thái riêng.

### 3.3. Tránh ba cách kết luận sai

~~~text
Wrong #1: bulk API threw => all records failed
Wrong #2: bulk API returned partial result => every other record succeeded
Wrong #3: no record found from stale projection => source did not commit
~~~

Để kết luận chắc, phải biết semantics chính xác của **driver, API, acknowledgment, write concern, consistent read và source-of-truth**.

## 4. Idempotency phải được thiết kế từ câu lệnh ghi

Một thao tác là **idempotent theo mục tiêu nghiệp vụ** nếu thực hiện lại cùng ý định không tạo thêm hiệu ứng ngoài ý định đó. Điều đó không có nghĩa database trả kết quả “inserted” hai lần; lần sau có thể trả “already applied” hoặc “matched”.

| Thao tác | Replay mặc định | Thay bằng |
| --- | --- | --- |
| `INSERT` với _id mới mỗi attempt | **Tạo trùng** | Stable business/operation key + uniqueness |
| `SET status='READY'` theo key | Thường idempotent về giá trị cuối | Thêm version guard khi state chuyển đồng thời |
| `SET quantity = quantity + 1` | **Không idempotent** | Operation ledger + CAS/conditional write |
| Redis `INCR` | **Không idempotent** | Lua/transaction kiểm tra operation ID trước increment |
| Cassandra counter increment | **Không idempotent** | Thiết kế khác có dedupe bền; không retry mù |
| Neo4j `CREATE (a)-[:LINK]->(b)` | Có thể tạo nhiều edges | `MERGE` + invariant/lock/constraint theo case |
| Email/payment HTTP request | Có thể có tác động lặp | Provider idempotency key hoặc outbox/decision ledger |

### 4.1. Insert-if-absent không cùng nghĩa với upsert có update

Với một event duy nhất, ta muốn **ghi đúng một lần** và giữ nguyên payload lần đầu:

~~~text
createIfAbsent(eventId, payload)
  - chưa có eventId -> INSERT
  - đã có và payloadHash bằng -> ALREADY_APPLIED
  - đã có nhưng payloadHash khác -> ID_REUSE_CONFLICT
~~~

Không dùng kiểu upsert “ghi đè toàn bộ bằng payload mới nhất” nếu semantics cần **immutability của event**; khi retry mang payload cũ sau khi aggregate đã chuyển trạng thái, một `$set` mù có thể làm dữ liệu lùi phiên bản.

### 4.2. Atomicity giữa dedupe marker và business write

Sai:

~~~text
WRITE operationId to Redis SET NX -> success
CRASH before write MongoDB Order

Retry:
  Redis says operation already processed
  => silently skip Order (lost write)
~~~

Nếu dedupe marker nằm ở Redis còn business write ở MongoDB, **hai bước không tự cùng transaction**. Có thể xuất hiện marker “đã làm” nhưng write chưa xảy ra, hoặc business write đã xảy ra nhưng marker chưa ghi. Cần giữ **decision record + mutation trong cùng atomicity boundary**, hoặc dùng giao thức trạng thái `PENDING/APPLIED` có recovery/reconciliation và chỉ xác nhận khi side effect thực sự đã hoàn tất.

### 4.3. Dedupe phải tồn tại đủ lâu

Nếu Redis `SET NX EX 300` giữ key 5 phút, một event redelivery sau 10 phút lại có thể được xử lý lần hai. TTL phải được chọn dựa trên **max redelivery window, recovery SLA, retention và business risk**, không chỉ vì muốn tiết kiệm RAM. Với tiền/Order không thể đảo ngược, marker/ledger bền theo retention policy thích hợp thường quan trọng hơn một cache TTL ngắn.

## 5. Retry subset: thuật toán ở mức kiến trúc

Không nên retry một lô 1.000 items theo công thức “batch lỗi ⇒ gửi lại 1.000”. Hãy giữ một sổ:

~~~text
BatchJob: import-2026-11-29-01

OperationId     State                Attempts   NextAction
event-001       CONFIRMED_APPLIED    1          none
event-002       PERMANENT_REJECTED   1          DLQ
event-003       RETRYABLE_FAILED     2          retry same ID
event-004       INDETERMINATE        1          reconcile
event-005       NOT_SENT             0          send first time
~~~

### 5.1. Quy trình trước và sau từng lần gửi

~~~text
Load durable pending items
       |
       v
Validate identity and canonical payload
       |
       v
Partition / limit batch size and in-flight
       |
       v
Submit idempotent commands
       |
       v
Collect per-item evidence
       |
       +-- applied/already applied -> checkpoint DONE
       +-- permanent rejected     -> DLQ + terminal state
       +-- transient safe retry   -> retry queue with nextAt
       +-- unknown outcome        -> RECONCILE queue
       +-- not submitted          -> NOT_SENT queue
       |
       v
Recover across worker restart, resume pending subset
~~~

Nếu việc ghi checkpoint thất bại **sau khi nguồn đã commit**, item vẫn có thể xuất hiện là pending sau restart. Vì vậy thiết kế cần **chấp nhận redelivery một cách an toàn tại nguồn**, không dựa hoàn toàn vào việc ghi progress marker đúng lúc.

### 5.2. Không được tính subset bằng array index không ổn định

Một số bulk API trả lỗi theo **index trong danh sách write models của lần gọi cụ thể**. Khi lô bị reorder/split và retry, `index=7` có thể là một operation khác. Trước mỗi attempt cần lưu mapping:

~~~text
attempt-01:
   index 0 -> event-A
   index 1 -> event-C
   index 2 -> event-B

attempt-02 (retry C/B):
   index 0 -> event-C
   index 1 -> event-B
~~~

Chỉ dùng index để **ánh xạ response của lần gọi ấy** về stable `operationId`. Không lưu “failedIndex=1” qua nhiều attempts rồi dùng nó để đánh dấu event khác.

## 6. Retry budget: giới hạn số lần, thời gian và tải

Một worker xử lý `RETRYABLE_FAILED` cần **giới hạn được kiểm chứng**:

- `maxAttempts`: bao gồm lần gửi đầu tiên. Ví dụ `maxAttempts=4` là **1 lần đầu + tối đa 3 retries**, không phải 4 retries.
- `deadline`: thời điểm hết ngân sách của **batch hoặc item**; còn deadline thì mới gửi attempt mới.
- `retryablePredicate`: chỉ lỗi có thể thử lại theo driver, business semantics và idempotency guarantee.
- `maxInFlight`, `batchSize`, `pageSize`: chặn worker gửi hàng triệu lệnh một lúc.
- `backoff` + **jitter**: tránh mọi workers cùng retry vào một thời điểm.
- **Poison/DLQ policy**: sau giới hạn phải báo lỗi vận hành hoặc giữ item ở trạng thái cần giải quyết; không bỏ mất dữ liệu.

### 6.1. Backoff hàm mũ và full jitter

Ví dụ với `base=100ms` và `cap=2s`:

\[
d_k = \min(\text{cap},\ \text{base}\cdot 2^{k-1}),
\qquad
\text{wait}_k\sim U(0,d_k)
\]

Trong đó `k` là số thứ tự **lần retry**, bắt đầu từ 1. `U(0,d_k)` cho một độ trễ ngẫu nhiên trong khoảng. Jitter giảm nguy cơ thundering herd khi cùng một sự cố ảnh hưởng nhiều workers.

| Retry thứ | Giới hạn trên của chờ | Ví dụ chờ với full jitter |
| ---: | ---: | ---: |
| 1 | 100 ms | 47 ms |
| 2 | 200 ms | 133 ms |
| 3 | 400 ms | 298 ms |
| 4 | 800 ms | 402 ms |
| 5 | 1.600 ms | 1.114 ms |
| 6+ | 2.000 ms | Từ 0 đến 2.000 ms |

Các con số chờ là **ví dụ ngẫu nhiên**, không phải SLA. Nếu server trả `Retry-After` hoặc quota có hợp đồng riêng, cần tôn trọng giới hạn đó trong tổng deadline và cân nhắc backoff policy.

### 6.2. Java tính backoff an toàn

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

final class Backoff {
    private Backoff() {}

    static Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber >= 1");
        }
        long baseMillis = 100L;
        long capMillis = 2_000L;
        // Giới hạn shift để tránh overflow khi retryNumber lớn.
        int exponent = Math.min(retryNumber - 1, 20);
        long ceiling = Math.min(
            capMillis, baseMillis * (1L << exponent));
        long delay = ThreadLocalRandom.current()
            .nextLong(ceiling + 1L);
        return Duration.ofMillis(delay);
    }
}
~~~

Hàm trên chỉ tính delay, **không tự sleep trong event loop**. Với batch worker imperative, dùng scheduler/queue có `nextAttemptAt` bền để recovery sau restart; với Reactor dùng delay operator/scheduler phù hợp và không tạo buffering không giới hạn.

### 6.3. Retry theo item hay theo chunk?

Nếu mỗi chunk 100 items, gửi 10 chunks, một chunk báo lỗi:

~~~text
batch 1000
  chunk A: 100 confirmed
  chunk B: 90 confirmed, 5 permanent, 5 unknown
  chunk C: timeout after send, 100 unknown
  ...

Do not infer:
  chunk C timeout => 100 definitely failed.
~~~

Trong một retry-safe storage protocol, có thể **replay cả chunk C với cùng operation IDs** vì nguồn chống trùng bền; nhưng vẫn phải **đối soát và giảm tải** khi source đang lỗi. Với một operation không idempotent, không được replay chunk mơ hồ theo quy tắc “có vẻ transient”.

### 6.4. Tầng nào chịu trách nhiệm retry?

Một request có thể đi qua HTTP gateway → application service → database driver. Nếu mỗi tầng retry 3 lần, một item có thể tạo tới \(3^3=27\) attempts. Cần quy định **retry owner**, hiểu driver automatic retries và giới hạn chung, tránh nhân tải khi hệ thống đang suy giảm. Các attempts được driver thực hiện ngầm cũng cần tính trong vận hành và phân tích ambiguous outcomes nếu driver expose.

## 7. Durable progress ledger: phục hồi sau worker crash

Sổ trạng thái nên cho phép truy vấn theo `(tenantId, batchId, operationId, targetStore)` và lưu:

~~~json
{
  "tenantId": "shop-a",
  "batchId": "import-2026-11-29-01",
  "operationId": "event-000123",
  "targetStore": "mongodb-order-events",
  "payloadHash": "sha256:AAA",
  "state": "RETRYABLE_FAILED",
  "attempts": 2,
  "nextAttemptAt": "2026-11-29T10:00:12Z",
  "lastErrorCode": "TRANSIENT_NETWORK",
  "leaseOwner": "worker-3",
  "leaseEpoch": 7
}
~~~

`nextAttemptAt`/`leaseOwner` là dữ liệu điều phối, **không** phải bằng chứng source đã ghi. Tình trạng `CONFIRMED_APPLIED` chỉ nên được đặt khi có ACK đúng contract hoặc reconcile đủ chắc chắn.

### 7.1. Lease không phải lock bất tử

Hai workers có thể tranh item:

~~~text
Worker A claims item, leaseEpoch=7.
A pauses for 30s.
Lease expires; worker B claims epoch=8.
B writes item.
A wakes and also writes item.
~~~

Nếu chỉ dùng lease, A và B **có thể cùng gửi write**. Vì vậy nguồn đích vẫn cần **idempotency key/unique constraint/CAS**, và progress ledger nên dùng **fencing token/leaseEpoch** để ngăn A ghi checkpoint đè B. Lease chỉ giảm duplicate work trong bình thường, không thay nguồn chống trùng.

### 7.2. State transitions của ledger

~~~text
PENDING
   |
   +--> CLAIMED (lease epoch)
             |
             +--> CONFIRMED_APPLIED
             +--> ALREADY_APPLIED
             +--> PERMANENT_REJECTED
             +--> RETRYABLE_FAILED -- nextAt --> CLAIMED
             +--> INDETERMINATE -- reconcile --> ...

Expired CLAIMED -- reclaim with higher epoch --> CLAIMED
~~~

Cần guard transitions, ví dụ không cho stale worker chuyển một `CONFIRMED_APPLIED` về `RETRYABLE_FAILED`. Đừng dùng một enum không có checks rồi cho mọi worker ghi status tuỳ ý.

### 7.3. Progress ledger và source ledger không nhất thiết là một

Một **work queue ledger** điều phối retry; một **source-of-truth decision/operation ledger** chống lặp tại nơi business write commit. Nếu hai thành phần không cùng transaction, có thời điểm chúng **mâu thuẫn tạm thời**. Hãy thiết kế recovery để đọc lại source và sửa progress, không tin rằng update progress thành công là chứng minh side effect đã commit.

### 7.4. Giao thức khởi động lại

Khi worker restart:

1. Load items `RETRYABLE_FAILED` có `nextAttemptAt <= now` và lease expired.
2. Claim atomically theo lease epoch; đừng dùng `SELECT` rồi `UPDATE` không guard ở hai requests.
3. Với `INDETERMINATE`, **đọc đối soát** hoặc dùng một replay được chứng minh idempotent.
4. Không tự chọn items đã `PERMANENT_REJECTED` hay `CONFIRMED_APPLIED` để retry.
5. Giới hạn batch size và deadline, chuyển problem items sang DLQ/review sau budget.
6. Ghi metrics/chứng cứ theo target store, không mất progress khi process bị kill.

## 8. Java: mô hình dữ liệu để xử lý phần thất bại

Đây là các type minh họa cho một coordinator, không phụ thuộc MongoDB/Redis/Cassandra/Neo4j:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;

enum ItemState {
    NOT_SENT,
    CONFIRMED_APPLIED,
    ALREADY_APPLIED,
    PERMANENT_REJECTED,
    RETRYABLE_FAILED,
    INDETERMINATE
}

record ItemOutcome(
    String operationId,
    ItemState state,
    String reasonCode
) {}

record WorkItem(
    BatchItem item,
    ItemState currentState,
    int attempts,
    Instant deadline,
    long leaseEpoch
) {}

interface BatchSink {
    // Contract: trả một outcome cho mỗi operationId được gửi
    // nếu có thể xác nhận. Driver exceptions phải được phân
    // loại thành UNKNOWN, không tự thành FAILED.
    Map<String, ItemOutcome> apply(List<WorkItem> work);

    // Tra source ledger / exact business key bằng read consistency
    // đủ mạnh cho loại quyết định đang đối soát.
    ItemOutcome reconcile(WorkItem work);
}

interface WorkLedger {
    // claimReady trả những item ở NOT_SENT, RETRYABLE_FAILED
    // hoặc INDETERMINATE đến lịch đối soát; dùng atomic lease.
    // Nếu worker cũ crash giữa send và ACK, work phải quay
    // về INDETERMINATE thay vì chắc chắn chưa gửi.
    List<WorkItem> claimReady(
        String workerId, int maxItems, Instant now);

    // Ghi bền rằng worker có thể sắp gửi request và tăng
    // attempts. Nếu lease epoch đã cũ thì trả false.
    boolean beginAttemptIfLeaseOwner(
        String workerId, long leaseEpoch, String operationId);

    void finishIfLeaseOwner(
        String workerId, long leaseEpoch,
        ItemOutcome outcome);

    void scheduleRetryIfLeaseOwner(
        String workerId, long leaseEpoch,
        ItemOutcome outcome, Instant nextAt);

    void scheduleReconciliationIfLeaseOwner(
        String workerId, long leaseEpoch,
        ItemOutcome outcome, Instant nextAt);

    void requireReviewIfLeaseOwner(
        String workerId, long leaseEpoch,
        String operationId, String reasonCode);
}
~~~

Một `BatchSink.apply(...)` nên **luôn ánh xạ bằng operation ID**; nếu driver báo lỗi chung và không biết per-item outcome, trả `INDETERMINATE` cho những item có khả năng đã gửi. Nếu `apply` trả thiếu kết quả, coordinator không được tự coi phần thiếu là success; cần đưa vào unknown/reconcile.

### 8.1. Coordinator một vòng xử lý có giới hạn

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

final class BatchRetryCoordinator {
    private static final int MAX_ATTEMPTS = 4;
    private static final int MAX_CHUNK = 100;

    private final WorkLedger ledger;
    private final BatchSink sink;
    private final Clock clock;

    BatchRetryCoordinator(
            WorkLedger ledger, BatchSink sink, Clock clock) {
        this.ledger = ledger;
        this.sink = sink;
        this.clock = clock;
    }

    void runOneSlice(String workerId) {
        List<WorkItem> claimed = ledger.claimReady(
            workerId, MAX_CHUNK, clock.instant());

        List<WorkItem> toSend = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        Set<String> duplicateIds = new HashSet<>();

        // Kiểm tra trùng trong toàn slice TRƯỚC khi gửi
        // bất kỳ item nào để tránh ghi một ID rồi mới
        // phát hiện lần xuất hiện thứ hai.
        for (WorkItem work : claimed) {
            String id = work.item().operationId();
            if (!seen.add(id)) duplicateIds.add(id);
        }

        for (WorkItem work : claimed) {
            String id = work.item().operationId();
            if (duplicateIds.contains(id)) {
                // Cùng operationId trong một slice -> input/ledger
                // không hợp lệ; tránh gửi hai lần.
                ledger.requireReviewIfLeaseOwner(
                    workerId, work.leaseEpoch(), id,
                    "DUPLICATE_ID_IN_SLICE");
                continue;
            }

            if (work.currentState() == ItemState.INDETERMINATE) {
                if (!clock.instant().isBefore(work.deadline())) {
                    recordExhausted(workerId, work);
                } else {
                    // Không đưa unknown vào tập toSend.
                    ItemOutcome resolved;
                    try {
                        resolved = sink.reconcile(work);
                    } catch (RuntimeException evidenceUnavailable) {
                        // Reconciliation outage không chứng minh
                        // write trước đã thất bại.
                        resolved = new ItemOutcome(
                            id, ItemState.INDETERMINATE,
                            "RECONCILIATION_UNAVAILABLE");
                    }
                    persistOutcome(workerId, work, resolved);
                }
                continue;
            }

            if (work.currentState() != ItemState.NOT_SENT
                    && work.currentState() !=
                       ItemState.RETRYABLE_FAILED) {
                continue;
            }

            if (work.attempts() >= MAX_ATTEMPTS
                    || !clock.instant().isBefore(work.deadline())) {
                recordExhausted(workerId, work);
                continue;
            }

            // Durable marker trước send: crash từ thời điểm
            // này trở đi có thể yêu cầu reconcile.
            if (ledger.beginAttemptIfLeaseOwner(
                    workerId, work.leaseEpoch(), id)) {
                toSend.add(work);
            }
        }

        if (toSend.isEmpty()) return;
        Map<String, ItemOutcome> reported;
        try {
            reported = sink.apply(toSend);
        } catch (RuntimeException uncertainFailure) {
            // Log + alert exception ở implementation thật.
            // Nếu bất kỳ write nào có thể đã gửi, không
            // được suy tất cả items chắc chắn failed.
            reported = Map.of();
        }
        if (reported == null) reported = Map.of();

        for (WorkItem work : toSend) {
            String id = work.item().operationId();
            ItemOutcome outcome = reported.get(id);
            if (outcome == null) {
                outcome = new ItemOutcome(
                    id, ItemState.INDETERMINATE,
                    "NO_PER_ITEM_ACK");
            }
            persistOutcome(workerId, work, outcome);
        }
    }

    private void persistOutcome(
            String workerId, WorkItem work,
            ItemOutcome outcome) {
        switch (outcome.state()) {
            case CONFIRMED_APPLIED, ALREADY_APPLIED,
                 PERMANENT_REJECTED ->
                ledger.finishIfLeaseOwner(
                    workerId, work.leaseEpoch(), outcome);
            case INDETERMINATE ->
                ledger.scheduleReconciliationIfLeaseOwner(
                    workerId, work.leaseEpoch(), outcome,
                    clock.instant().plus(
                        Backoff.fullJitter(work.attempts() + 1)));
            case RETRYABLE_FAILED, NOT_SENT -> {
                int retryNumber = work.attempts() + 1;
                Instant nextAt = clock.instant()
                    .plus(Backoff.fullJitter(retryNumber));
                ledger.scheduleRetryIfLeaseOwner(
                    workerId, work.leaseEpoch(), outcome, nextAt);
            }
        }
    }

    private void recordExhausted(
            String workerId, WorkItem work) {
        ledger.requireReviewIfLeaseOwner(
            workerId, work.leaseEpoch(),
            work.item().operationId(),
            "ATTEMPTS_OR_DEADLINE_EXHAUSTED");
    }
}
~~~

**Giới hạn của khung minh họa:** các interfaces `WorkLedger`/`BatchSink` phải được triển khai thật, cùng transaction/lease/CAS phù hợp. `claimReady` phải phục hồi một attempt bị mất checkpoint thành `INDETERMINATE`, không tự coi là `NOT_SENT`; `sink.reconcile` chỉ được trả `RETRYABLE_FAILED` hoặc `NOT_SENT` nếu đã có bằng chứng an toàn để gửi lại (hoặc target có idempotency guarantee đúng). Các callbacks ghi ledger phải có fencing và durability, còn lỗi nguồn phải được log/cảnh báo, không bị bỏ qua. Bản này mô tả luồng xử lý **đúng hướng** nhưng chưa là production worker tự chạy vì chưa có adapter DB, durable lease implementation, metrics và deadline enforcement ở từng network call.

### 8.2. Phiên bản đầy đủ hơn cần route unknown riêng

Một quy tắc quan trọng:

~~~java
// Pseudocode của production scheduler:
switch (work.currentState()) {
    case INDETERMINATE:
        reconcileOnly(work);       // read decision by stable op ID
        break;
    case NOT_SENT:
    case RETRYABLE_FAILED:
        if (withinBudget(work)) sendIdempotent(work);
        else moveToReviewQueue(work);
        break;
    case CONFIRMED_APPLIED:
    case ALREADY_APPLIED:
    case PERMANENT_REJECTED:
        break;                    // terminal, không gửi lại
}
~~~

Không cho `reconcileOnly(...)` tự kết luận failure chỉ vì một replica hoặc projection chưa thấy marker. Chọn nguồn đọc và consistency phù hợp để tránh kết luận sai ngay sau leader failover.

### 8.3. Không chặn cả lô bởi một poison item

Một item sai schema (ví dụ `currency="???"`) không nên khiến 999 items hợp lệ được gửi lặp lại. Với unordered/best-effort processing, tách lỗi vĩnh viễn sang DLQ và xử lý phần còn lại. Ngược lại, nếu các items thuộc **một transaction nghiệp vụ phải cùng commit** (ví dụ chuyển tiền giữa hai tài khoản), không được áp logic “partial success là chấp nhận” chỉ vì driver hỗ trợ batch.

## 9. MongoDB bulk writes: ordered/unordered và per-operation errors

MongoDB Java synchronous driver cung cấp `MongoCollection.bulkWrite` với một danh sách `WriteModel`; hai cách thực thi:

- `ordered(true)`: dừng khi gặp lỗi đầu tiên theo thứ tự logic, các operations sau có thể **chưa được thực thi**. Một request phân mảnh qua server batches vẫn phải hiểu semantics của driver/version.
- `ordered(false)`: server/driver có thể thực thi các operations không theo thứ tự; lỗi ở một item không tự dừng mọi item khác. **Không dựa vào thứ tự trả về để suy tên item đã áp dụng.**

**Bulk API không có nghĩa một MongoDB transaction cho tất cả documents.** Trừ khi gọi trong transaction phù hợp, từng write có thể đã được áp dụng khi các write khác thất bại.

### 9.1. Dùng stable key và unique index trước khi bulk retry

Collection `order_events` có uniqueness:

~~~javascript
db.order_events.createIndex(
  { tenantId: 1, eventId: 1 },
  { unique: true, name: "uq_tenant_event" }
);
~~~

Khóa giúp từ chối hai event documents có cùng tuple, kể cả requests đến từ hai JVM/worker khác nhau. Trước khi tạo index trên dữ liệu legacy, phải kiểm tra duplicate hiện tại và quy trình migration; không mặc định index sẽ tạo được nếu dữ liệu đang trùng.

### 9.2. Upsert theo event key bằng `$setOnInsert`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;
import java.util.ArrayList;
import java.util.List;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.setOnInsert;

List<BatchItem> items = loadValidatedBatch();
List<WriteModel<Document>> models = new ArrayList<>();

for (BatchItem item : items) {
    Document source = new Document()
        .append("tenantId", item.tenantId())
        .append("eventId", item.operationId())
        .append("aggregateId", item.aggregateId())
        .append("schemaVersion", item.schemaVersion())
        .append("payloadHash", item.canonicalPayloadHash())
        .append("payload", new Document(item.payload()));

    models.add(new UpdateOneModel<>(
        and(
            eq("tenantId", item.tenantId()),
            eq("eventId", item.operationId())
        ),
        combine(
            setOnInsert("tenantId", source.get("tenantId")),
            setOnInsert("eventId", source.get("eventId")),
            setOnInsert("aggregateId", source.get("aggregateId")),
            setOnInsert("schemaVersion", source.get("schemaVersion")),
            setOnInsert("payloadHash", source.get("payloadHash")),
            setOnInsert("payload", source.get("payload"))
        ),
        new UpdateOptions().upsert(true)
    ));
}

// MongoCollection<Document> events được DI và cấu hình
// writeConcern phù hợp (ví dụ MAJORITY) ở application.
events.bulkWrite(
    models, new BulkWriteOptions().ordered(false));
~~~

`$setOnInsert` chỉ gán field khi document **thực sự được tạo**. Nếu event đã tồn tại, thao tác không thay payload cũ; đây là đặc tính quan trọng khi retry. Tuy nhiên **matched existing không tự chứng minh payload giống nhau**: sau bulk cần readback/đối soát `payloadHash` để phân biệt replay hợp lệ với cùng `eventId` nhưng payload khác.

### 9.3. Nếu concurrency tạo duplicate-key race

Hai workers có thể đều không thấy event rồi cùng upsert:

~~~text
Worker A: upsert (tenant, eventId) -> inserts
Worker B: upsert same key        -> may match existing
                               or may receive duplicate-key
                               race/error depending on query/options
~~~

Unique index là **hàng rào dữ liệu**, nhưng client vẫn phải phân loại duplicate-key error: đọc exact key đã commit, so hash và business fields. Nếu khớp, có thể đánh dấu `ALREADY_APPLIED`; nếu khác, `ID_REUSE_CONFLICT`. **Không bắt mọi duplicate-key error rồi mặc định là success**, vì có thể duplicate trên một index khác hoặc payload sai.

### 9.4. Bulk không được dùng để ghi đè version cũ

Không dùng cho immutable events:

~~~java
// Sai nếu retry event v5 sau khi v6 đã được cập nhật:
new UpdateOneModel<>(
    eq("orderId", orderId),
    new Document("$set", incomingOrder),
    new UpdateOptions().upsert(true));
~~~

Nếu đây là projection mutable, dùng `sourceVersion` monotonic và conditional update guard, hoặc cơ chế external versioning phù hợp. Nếu đây là event log immutable, chỉ insert-if-absent theo `(tenantId,eventId)`. Hai loại storage semantics khác nhau và không nên chung một method `upsertAnything`.

### 9.5. Đọc lỗi MongoDB BulkWriteException đúng phạm vi

MongoDB Java Driver có thể trả `MongoBulkWriteException` với các **write errors**, **write concern error** và số liệu phần đã được xử lý. Ví dụ lấy failed indexes:

~~~java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> errorByIndex = new HashMap<>();

try {
    events.bulkWrite(models,
        new BulkWriteOptions().ordered(false));
    // ACK có thể xác nhận bulk theo write concern đã cấu hình.
    // Với upsert idempotent, reconcile payloadHash nếu cần
    // phân biệt new insert và already-applied.
} catch (MongoBulkWriteException ex) {
    for (BulkWriteError error : ex.getWriteErrors()) {
        int indexInThisAttempt = error.getIndex();
        errorByIndex.put(
            indexInThisAttempt, "MONGO_" + error.getCode());
    }

    if (ex.getWriteConcernError() != null) {
        // Write concern chưa được thỏa/không rõ theo
        // hợp đồng đã chọn: không đánh dấu các item
        // không có write error thành CONFIRMED_APPLIED.
        markForReconciliation(items);
    } else {
        // Unordered bulk có thể áp dụng các writes khác.
        // Dùng errorByIndex để phân loại lỗi per item,
        // và exact read để xác nhận operation/payload.
        reconcileReportedPartialResult(items, errorByIndex);
    }
}
~~~

`markForReconciliation` và `reconcileReportedPartialResult` là **pseudocode adapter hooks** cần triển khai theo source-read/consistency và domain; chúng không phải MongoDB driver APIs. Đoạn mã minh họa **cách lấy bằng chứng** chứ không phải hoàn chỉnh chức năng. Nếu driver ném một lỗi kết nối chung ngoài `MongoBulkWriteException` sau khi gửi batch, một tập items có thể đã được áp dụng: **đặt unknown/reconcile** thay vì “failed toàn bộ”.

### 9.6. Ba lỗi hay gặp khi đọc result/counters

1. **Dựa vào tổng số:** `modifiedCount=0` không chứng minh upsert không thành công. Một document đã tồn tại và không cần sửa vẫn có thể là idempotent success.
2. **Lấy số errors để suy success:** với ordered bulk, các operations sau lỗi có thể **chưa gửi**; với write concern error, không thể tự coi những operations không có write error là confirmed.
3. **Lấy index từ lần trước:** `error.getIndex()` thuộc attempt hiện tại; phải có ánh xạ `index → operationId` đúng danh sách `models` đã gửi trong attempt đó.

### 9.7. Đối soát theo exact key

~~~java
Document persisted = events.find(and(
    eq("tenantId", item.tenantId()),
    eq("eventId", item.operationId())
)).first();

if (persisted == null) {
    // Chưa quan sát thấy tại đường read được dùng;
    // không vội kết luận server chưa ghi nếu vừa mất ACK.
} else if (item.canonicalPayloadHash().equals(
        persisted.getString("payloadHash"))) {
    // ALREADY_APPLIED / CONFIRMED_APPLIED theo
    // độ tin cậy của source read.
} else {
    // ID_REUSE_CONFLICT: cùng ID nhưng khác dữ liệu.
}
~~~

Nếu dùng MongoDB replica set và đọc ngay sau một write mơ hồ, cần hiểu **read concern/write concern, primary/secondary, causal session** và failover. Một read từ secondary bị trễ trả null **không đủ chứng minh write không tồn tại**. Điều tra source phải có consistency/freshness phù hợp để xác nhận outcome.

### 9.8. Retryable writes và multi-document transactions của MongoDB

MongoDB driver/server hỗ trợ **retryable writes** cho những thao tác hợp lệ dưới điều kiện version/topology/session/feature; không giả định mọi bulk operation đều được driver tự retry đúng mọi trường hợp. Xem tài liệu API/version của driver và log. Retry ở tầng ứng dụng **chồng** với retry tự động có thể tạo nhiều attempts hơn dự kiến.

Một `bulkWrite` ở ngoài transaction có thể thành công từng phần. Nếu thật sự yêu cầu cả chunk cùng commit hoặc rollback, có thể cân nhắc MongoDB multi-document transaction **khi topology và nghiệp vụ phù hợp**, nhưng transaction có chi phí, hạn chế thời gian/kích thước/cạnh tranh và không làm Redis/Cassandra/Neo4j tự tham gia. Sau commit timeout, vẫn cần quản lý **unknown commit result** và operation IDs.

### 9.9. Đừng gom một batch quá lớn

Driver có thể tự chia write models theo giới hạn server như số operations và message size; điều này **không đồng nghĩa một atomic transaction**. Nên chunk theo số lượng, kích thước BSON, latency budget, write concern và concurrency. Với items kích thước rất khác nhau, chia theo `count=100` nhưng tổng payload quá lớn vẫn có thể làm lỗi; cần kiểm tra cả bytes.

## 10. Redis pipeline: tiết kiệm round trips, không bảo đảm atomic batch

Redis `pipeline` cho phép gửi nhiều commands mà không đợi round trip từng lệnh. Mục đích chủ yếu là **hiệu quả truyền lệnh**, không phải transaction:

~~~text
Java client sends:
   SET cache:A valueA
   SET cache:B valueB
   INCR counter:C
   SET cache:D valueD

connection lost before all replies arrive

Server may have executed:
   A, B, C
and not D, or more.
~~~

Không coi việc flush pipeline như `COMMIT` cho toàn bộ commands. Redis có `MULTI/EXEC` và Lua scripts cho những nhóm thao tác được hỗ trợ với semantics khác, nhưng **chúng cũng không tạo transaction xuyên Redis và các kho khác**.

### 10.1. Ví dụ Lettuce async pipelining

~~~java
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.ArrayList;
import java.util.List;

// Dedicated connection for this pipeline.
StatefulRedisConnection<String, String> connection =
    redisClient.connect();

try {
    connection.setAutoFlushCommands(false);
    List<RedisFuture<String>> replies = new ArrayList<>();

    for (BatchItem item : items) {
        String key = item.tenantId() + ":event:"
                   + item.operationId();
        replies.add(connection.async().set(key,
            item.canonicalPayloadHash()));
    }
    connection.flushCommands();

    // Trong thực tế: chờ các futures với deadline tổng,
    // xử lý từng reply/error. Không get() trên event loop.
    // Mất reply sau flush -> outcome có thể UNKNOWN.
} finally {
    // Không cho một shared connection khác có commands
    // xen vào khi autoFlush đang tắt.
    connection.close();
}
~~~

Đây là ví dụ **cách phát nhiều commands**, không phải lệnh ghi event chống trùng: `SET` không có `NX` và có thể ghi đè cùng key. Dùng một connection **riêng cho pipeline** khi điều khiển `autoFlush`; không tắt auto-flush trên connection đang được request khác chia sẻ vì có thể làm các request kia bị treo. Với connection bị hỏng, future errors/cancellation không khẳng định server chưa thực thi.

### 10.2. Redis `SET NX`: chống ghi đè một key, nhưng có giới hạn

~~~text
SET shop-a:event:event-001 payloadHash NX

OK    -> key trước đó chưa tồn tại tại primary đang xử lý
nil   -> key đã tồn tại, cần GET để kiểm tra payload
~~~

`SET NX` có thể là một dedupe gate cho dữ liệu **chỉ nằm trong Redis**, nhưng:

- Key có TTL/hết hạn → retry muộn có thể coi là thao tác mới.
- Redis failover/durability config có thể làm marker mới chưa được giữ lại theo failure model.
- Nếu business write ở MongoDB và marker `SET NX` ở Redis, hai hệ không có một atomic transaction.
- Nếu muốn kèm thay đổi **counter + marker** trong một đơn vị atomic ở Redis, một `SET NX` đơn lẻ không đủ; cần Lua/transaction/thiết kế riêng.

### 10.3. Lua atomic cho dedupe + increment tại một Redis primary

Ví dụ nghiệp vụ **chỉ trong Redis**: một operation tăng counter đúng một lần. Script đọc marker trong một hash rồi tăng counter nếu chưa áp dụng:

~~~lua
-- KEYS[1]: operation-hash key (scope cùng entity/tenant)
-- KEYS[2]: counter key
-- ARGV[1]: operationId
-- ARGV[2]: payloadHash
-- ARGV[3]: delta (integer được validation bởi Java)

local old = redis.call('HGET', KEYS[1], ARGV[1])
if old then
    if old == ARGV[2] then
        return 'ALREADY_APPLIED'
    end
    return 'ID_REUSE_CONFLICT'
end

local delta = tonumber(ARGV[3])
if not delta or delta <= 0 or delta % 1 ~= 0 then
    return 'INVALID_DELTA'
end

-- Chỉ những thay đổi cần commit atomically trong Redis.
redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
redis.call('INCRBY', KEYS[2], delta)
return 'APPLIED'
~~~

Trong một instance/shard Redis, Lua script được thực thi nguyên tử đối với các commands khác khi script chạy và không yield theo mô hình Redis, nhưng **không có rollback transaction kiểu SQL nếu script đã thực thi một số writes rồi gặp runtime error ở bước sau**. Vì vậy validate input trước các mutations, bảo đảm kiểu key/counter hợp lệ và kiểm thử lỗi. Ví dụ `INCRBY` có thể lỗi nếu counter key chứa chuỗi không phải số; nếu `HSET` đã chạy trước, marker sẽ ở lại dù counter chưa tăng — **đây là rủi ro cần khắc phục**.

### 10.4. Kiểm tra trước mọi mutation để tránh partial script

Phiên bản an toàn hơn phải xác minh counter hiện có và tránh integer overflow (theo giới hạn 64-bit của Redis):

~~~lua
local opHash = KEYS[1]
local countKey = KEYS[2]
local opId = ARGV[1]
local digest = ARGV[2]
local delta = tonumber(ARGV[3])

local old = redis.call('HGET', opHash, opId)
if old then
    if old == digest then return 'ALREADY_APPLIED' end
    return 'ID_REUSE_CONFLICT'
end

if not delta or delta ~= math.floor(delta) or delta <= 0 then
    return 'INVALID_DELTA'
end

local currentText = redis.call('GET', countKey)
local current = tonumber(currentText or '0')
if not current or current ~= math.floor(current) then
    return 'INVALID_COUNTER'
end

-- Với counter có giá trị lớn sát giới hạn integer,
-- cần validation phía Java và giới hạn kinh doanh rõ.
-- Lua number có giới hạn độ chính xác cho số nguyên lớn:
-- script minh họa KHÔNG dùng cho kiểm kê tiền/số dư lớn.
if current + delta > 1000000000 then
    return 'LIMIT_EXCEEDED'
end

redis.call('HSET', opHash, opId, digest)
redis.call('INCRBY', countKey, delta)
return 'APPLIED'
~~~

**Không dùng script này như một mô hình thanh toán thực tế**: còn cần giới hạn của từng key type, durability/recovery, concurrency topology, memory của hash marker, retention và quyền truy cập. Nếu key bất thường bị thay đổi type giữa các requests trong cùng shard, Lua serialization giúp giảm race trong script nhưng vẫn cần quản trị schema Redis keys.

### 10.5. Redis Cluster: multi-key script phải cùng hash slot

Trong Redis Cluster, các keys của một multi-key Lua script cần cùng hash slot. Ví dụ gắn hash tag chung:

~~~text
shop-a:{order-O-101}:op-ledger
shop-a:{order-O-101}:counter
~~~

Phần nằm trong `{...}` quyết định slot (theo Redis Cluster hashing). Đảm bảo scope đúng tenant/entity, tránh tất cả orders vào **một** hot slot, và không để client cung cấp hash tag tùy ý gây trộn tenants. Cùng slot **không** làm writes tới MongoDB hay Cassandra atomic với Redis.

### 10.6. Redis Streams và redelivery

Với Redis Streams:

~~~text
XADD events * operationId event-001 payloadHash AAA
~~~

Gửi lại `XADD ... *` tạo **một entry ID mới** ngay cả khi `operationId` giữ nguyên, nếu không có một dedupe guard được thiết kế. Consumer group có pending entries và `XACK` theo stream entry ID; việc xử lý xong ở destination rồi crash trước `XACK` dẫn tới redelivery. Do đó consumer phải có **idempotency ở destination** (ví dụ unique event ID ở MongoDB/Neo4j) và checkpoint/ack sau khi biết outcome; `XACK` không tự commit destination writes.

### 10.7. Pipeline failover: ACK không đồng nghĩa business durability

Một reply `OK` hoặc Lua `APPLIED` là bằng chứng operation được xử lý theo Redis server/connection ở thời điểm ấy, nhưng khả năng bền sau failover phụ thuộc Redis persistence, replication và yêu cầu durability. Không suy từ `OK` rằng dữ liệu đã được commit cùng kho khác hoặc tồn tại sau mọi thảm họa; ghi rõ RPO, recovery strategy và việc Redis là cache hay authority.

## 11. Cassandra batch: hiệu quả mạng không đồng nghĩa transaction tùy ý

Trong Cassandra, `BEGIN BATCH ... APPLY BATCH` phục vụ ghi một nhóm mutations với các lựa chọn logged/unlogged/counter batch và semantics riêng. **Không suy rằng Cassandra batch là transaction SQL có isolation, rollback và uniqueness xuyên mọi partition.**

### 11.1. Cassandra logged vs unlogged batches

| Kiểu batch | Vai trò | Hiểu sai cần tránh |
| --- | --- | --- |
| **Logged batch** (mặc định đối với multi-partition non-counter) | Batchlog hỗ trợ eventual application của các mutations của batch qua coordinator failure | Không đảm bảo readers quan sát tất cả thay đổi **cùng lúc**; không phải transaction cô lập |
| **Unlogged batch** | Hữu ích với nhiều writes thuộc cùng partition/access pattern phù hợp | Không thêm atomic guarantee xuyên nhiều partitions; không dùng để thay bulk ingest tự do |
| **Counter batch** | Nhóm counter mutations theo quy tắc counter | Retry counter không idempotent; không trộn counter và non-counter mutations tùy tiện |
| **LWT/conditional operations** | Dùng Paxos/serial consistency khi cần điều kiện `IF` | Không tự biến batch thường thành CAS global qua nhiều partition |

Batch quá lớn và trải nhiều partitions có thể gây coordinator pressure, batchlog overhead và timeout. Để nạp nhiều records **không liên quan**, thường nên dùng các prepared asynchronous writes với **concurrency có giới hạn** thay vì ghép tất cả vào một logged batch để “tăng tốc”.

### 11.2. Bản ghi immutable theo khóa chính có thể replay

Định nghĩa bảng lưu event theo order:

~~~sql
CREATE TABLE commerce.order_events_by_order (
    tenant_id text,
    order_id text,
    event_id text,
    event_type text,
    payload_hash text,
    payload_json text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id), event_id)
);
~~~

Ở đây partition key là `(tenant_id, order_id)`, clustering key `event_id`. Một event phải giữ **cùng primary key** qua retry. Nếu mỗi attempt sinh `event_id = now()` hoặc timeuuid mới, mỗi retry sẽ tạo một row khác. Với event history cần sắp xếp thời gian, thiết kế clustering/time bucket và query access pattern riêng; không đổi sang `timeuuid` sinh mới ở mỗi retry.

Lưu ý: Cassandra `INSERT` vào cùng primary key về cơ bản là **upsert**. Nó có thể ghi đè columns theo timestamp/tombstone rules, không phải phép `insert-if-absent` bắt buộc. Nếu payload của cùng event ID khác nhau, một retry không được “sửa lại” lịch sử; cần **LWT/ownership hoặc validation đủ mạnh**.

### 11.3. Conditional insert bằng `IF NOT EXISTS`

~~~sql
INSERT INTO commerce.order_events_by_order (
    tenant_id, order_id, event_id,
    event_type, payload_hash, payload_json, created_at
) VALUES (?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

Nếu `[applied]=true`, Cassandra đã chấp nhận conditional insert theo consistency/serial policy của operation. Nếu `[applied]=false`, row đã tồn tại; **phải so payload hash và fields quan trọng** trước khi coi là dedupe success.

Ví dụ Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

PreparedStatement insertIfAbsent = session.prepare("""
    INSERT INTO commerce.order_events_by_order (
      tenant_id, order_id, event_id, event_type,
      payload_hash, payload_json, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?) IF NOT EXISTS
    """);

BoundStatement bound = insertIfAbsent.bind(
    item.tenantId(), item.aggregateId(),
    item.operationId(), "OrderCreated",
    item.canonicalPayloadHash(),
    canonicalJson(item.payload()), Instant.now());

Row result = session.execute(bound).one();
if (result == null) {
    throw new IllegalStateException("No LWT outcome returned");
}

boolean applied = result.getBoolean("[applied]");
if (applied) {
    // Conditional insert thành công theo contract.
} else {
    // Exact read by full primary key (or inspect returned data
    // if available by driver/schema); compare payloadHash.
    reconcileExistingRow(item);
}
~~~

`session` là `CqlSession` được quản lý trong application; `canonicalJson`/`reconcileExistingRow` là helper nghiệp vụ cần triển khai. `Instant.now()` trong ví dụ tạo giá trị thời gian theo attempt; nếu cần **bitwise-stable payload/dedup**, tạo timestamp/JSON canonical **trước lần gửi đầu**, lưu bền cùng item và dùng lại khi replay. Nếu existing row đã được insert với thời điểm khác, chỉ so `hash` của **ngữ nghĩa payload** chứ không nhất thiết so attempt timestamp.

### 11.4. LWT [applied]=false không phải lỗi

Một số kết quả:

~~~text
Attempt 1:
  IF NOT EXISTS -> [applied]=true

Attempt 2, same event ID:
  IF NOT EXISTS -> [applied]=false
  existing.payloadHash == expected
  => ALREADY_APPLIED

Attempt 3, same ID but altered amount:
  IF NOT EXISTS -> [applied]=false
  existing.payloadHash != expected
  => ID_REUSE_CONFLICT
~~~

Không coi `[applied]=false` là một lỗi transient cần retry mãi. Nếu dữ liệu bất biến được ghi khác payload, đây thường là **permanent rejection** cần điều tra.

### 11.5. Điều kiện đọc sau LWT

Consistency level và serial consistency ảnh hưởng cách Cassandra thực thi conditional writes và quan sát dữ liệu. Sau network timeout, một nguồn đọc không phù hợp hoặc cluster chưa hội tụ có thể chưa thấy row dù write đã applied. Cần lựa chọn **serial/regular consistency theo yêu cầu của LWT và reads**, cấu hình driver rõ ràng, giới hạn retry và kiểm thử mất coordinator. Đừng dùng Cassandra `ONE` read từ replica bất kỳ để khẳng định một LWT timed out “không commit”.

### 11.6. Driver idempotence flag phải phản ánh semantics

Java Driver 4.x có khái niệm `idempotent statement` để quyết định retry/speculative execution của những operation được phép. Không đánh dấu tất cả CQL writes là idempotent chỉ để tận dụng retry:

- Rewriting cùng stable key và deterministic values có thể phù hợp với idempotency sau khi xét timestamp/TTL.
- `UPDATE counter = counter + 1` và Cassandra counter mutations **không** idempotent.
- Một LWT với `IF NOT EXISTS` là conditional; retries có thể trả `[applied]=false` do attempt trước thành công và cần reconcile.
- Client timestamps, TTL reset và các side effects được tạo trong trigger/consumer có thể làm replay không còn tương đương.

Đặc biệt, CQL dùng `USING TTL` trên write có thể làm hạn sử dụng bị kéo dài khi retry ở thời điểm mới nếu không cố định chính sách/time semantics. Đừng cho sự kiện “đã xử lý” bị quên quá sớm rồi áp lại.

### 11.7. Cassandra batch không sửa bài toán ghi nhiều kho

~~~text
BEGIN LOGGED BATCH
  INSERT INTO Cassandra table A ...
  INSERT INTO Cassandra table B ...
APPLY BATCH;

MongoDB Order source: still outside this batch.
Neo4j relationship: still outside this batch.
Redis cache: still outside this batch.
~~~

Một batchlog của Cassandra không là một outbox transaction cho MongoDB, cũng không tự thực hiện compensation. Nếu Cassandra là history projection, nên có nguồn sự kiện có thẩm quyền và consumer idempotent theo stable event ID.

## 12. Neo4j: dùng `UNWIND` và `MERGE` để nhập theo lô

Neo4j có thể xử lý nhiều input items với một câu Cypher `UNWIND`. Với một transaction bình thường, các câu ghi thuộc transaction đó **commit hoặc rollback cùng nhau**, nhưng không có nghĩa một bulk request luôn cho **kết quả từng phần tử** nếu lỗi trong một transaction khiến cả chunk rollback.

### 12.1. Unique constraint cho operation identity

~~~cypher
CREATE CONSTRAINT imported_event_identity IF NOT EXISTS
FOR (e:ImportedEvent)
REQUIRE (e.tenantId, e.eventId) IS UNIQUE;
~~~

Nếu một event ở namespace của tenant khác có cùng `eventId`, composite key vẫn phân biệt được. Constraint trên node không tự bảo vệ mọi relationship cardinality hoặc tenant authorization; đây là bảo vệ **event identity**.

### 12.2. Nhập node bằng UNWIND + MERGE

~~~cypher
UNWIND $items AS item
MERGE (e:ImportedEvent {
  tenantId: item.tenantId,
  eventId: item.eventId
})
ON CREATE SET
  e.orderId = item.orderId,
  e.eventType = item.eventType,
  e.payloadHash = item.payloadHash,
  e.importedAt = datetime()
RETURN
  e.tenantId AS tenantId,
  e.eventId AS eventId,
  e.payloadHash AS storedHash,
  item.payloadHash AS incomingHash;
~~~

`MERGE` dùng tuple business identity ổn định; `ON CREATE SET` chỉ lưu immutable payload trong lần tạo. Khi replay, nếu node đã tồn tại, **phải so `storedHash` với `incomingHash`** trước khi coi operation thành công. Nếu mismatch trong batch phải ném exception trong cùng transaction để rollback cả những changes trước đó của transaction, hoặc tách lỗi đầu vào trước transaction tùy yêu cầu atomicity.

### 12.3. Java Neo4j Driver: verify tất cả rows trước commit

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.List;
import java.util.Map;

void ingestEventNodes(
        Driver driver,
        List<Map<String, Object>> normalizedItems) {
    String cypher = """
        UNWIND $items AS item
        MERGE (e:ImportedEvent {
          tenantId: item.tenantId, eventId: item.eventId
        })
        ON CREATE SET
          e.orderId = item.orderId,
          e.eventType = item.eventType,
          e.payloadHash = item.payloadHash,
          e.importedAt = datetime()
        RETURN e.eventId AS eventId,
               e.payloadHash AS storedHash,
               item.payloadHash AS incomingHash
        """;

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        session.executeWrite(tx -> {
            var result = tx.run(cypher,
                Map.of("items", normalizedItems));
            List<Record> rows = result.list();

            // Nếu query không trả đủ rows, reject transaction.
            // Input đã loại operationId trùng trong chính chunk.
            if (rows.size() != normalizedItems.size()) {
                throw new IllegalStateException("ITEM_COUNT_MISMATCH");
            }
            for (Record row : rows) {
                if (!row.get("storedHash").asString()
                    .equals(row.get("incomingHash").asString())) {
                    throw new IllegalStateException(
                        "OPERATION_ID_REUSE_CONFLICT");
                }
            }
            return null; // callback kết thúc để driver commit.
        });
    }
}
~~~

**Điều kiện:** input được validate, không có duplicate operation IDs/missing hash; node identity có unique constraint; chunk đủ nhỏ; callback không gửi side effects ra ngoài; và các writer khác tuân thủ identity protocol. `executeWrite` có thể retry callback khi driver phân loại lỗi transient thích hợp; nếu callback bị retry, nó chạy lại `MERGE` với cùng IDs và payload hashes. Nếu một writer cố ý tạo node cùng ID với hash khác, cần **phát hiện conflict** như code minh họa.

### 12.4. Relationship creation cần invariant riêng

Sau khi nhập event nodes, application có thể nối Order với event:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (e:ImportedEvent {
  tenantId: $tenantId, eventId: $eventId
})
MERGE (o)-[r:HAS_EVENT]->(e)
RETURN type(r) AS relationshipType;
~~~

`MERGE` giúp reuse pattern trong trường hợp thông thường, nhưng một invariant như “Order có tối đa một CURRENT_ASSIGNMENT” **không được chứng minh chỉ nhờ MERGE cạnh khác endpoint**. Khi nhiều workers tạo/đổi relationship đồng thời, cần version/lock protocol và unique constraints tương ứng; không tạo endpoint mới khi Order missing bằng cách `MERGE` cả mẫu mà business không cho phép.

### 12.5. Transaction cho chunk vs `CALL ... IN TRANSACTIONS`

Nếu một chunk 100 events được ghi trong **một** managed transaction, lỗi trước commit có thể rollback toàn chunk. Điều đó khác với:

~~~cypher
UNWIND $items AS item
CALL (item) {
  MERGE (e:ImportedEvent {
    tenantId: item.tenantId, eventId: item.eventId
  })
  ON CREATE SET e.payloadHash = item.payloadHash
} IN TRANSACTIONS OF 50 ROWS;
~~~

Đoạn `CALL (item) { ... } IN TRANSACTIONS` thể hiện hình thức subquery transaction batching ở các phiên bản Cypher có hỗ trợ cú pháp này. Nó có thể **commit từng subtransaction**; một lỗi ở chunk sau không rollback những chunks trước đã commit. Không gọi kiểu query này bên trong một explicit managed transaction khi version/server không cho phép; cần dùng **implicit transaction execution** và đọc đúng tài liệu version/`ON ERROR` behavior. Mỗi chunk vẫn cần idempotency/reconciliation, không được cho rằng một lỗi trả về là rollback tất cả input.

### 12.6. Không dựa vào `single()` của một query nhiều rows

Một `UNWIND` trên N items có thể trả N rows. Nếu Java gọi `result.single()` thì nó không phải là cách xác nhận cả batch. Dùng `list()` trên **chunk nhỏ**, hoặc iterate/stream có giới hạn, kiểm tra row count và mỗi `eventId`/hash. Không `collectList()` hàng triệu graph records trong JVM.

### 12.7. Commit mơ hồ sau Neo4j transaction

Nếu server commit thành công nhưng ACK về Java bị mất, `executeWrite` có thể kết thúc bằng error; read exact event IDs cùng hash từ graph theo đường đọc phù hợp trước khi quyết định replay. Một retry dùng cùng event IDs có thể được bảo vệ bằng unique node constraints/`MERGE`, nhưng **không** đảm bảo side effect ngoài transaction như gửi email hoặc ghi MongoDB được chống lặp.

## 13. Một event đến bốn kho: không có atomic commit xuyên các storage

Giả sử MongoDB là nguồn có thẩm quyền của Order và việc cập nhật Redis, Cassandra, Neo4j chỉ nhằm phục vụ đọc nhanh. Cách làm đơn giản nhưng không an toàn:

~~~java
mongoOrders.apply(event);
redisCache.update(event);
cassandraHistory.insert(event);
neo4jGraph.linkOrder(event);
markBatchItemDone(event.operationId());
~~~

Nếu Redis lỗi, MongoDB có thể đã commit. Nếu Neo4j timeout sau commit, không thể biết có nên gọi lại hay không khi các câu lệnh có side effect. Nếu JVM crash trước `markBatchItemDone`, scheduler có thể gửi lại cả bốn lời gọi.

### 13.1. Tách quyết định và projections

~~~text
Authoritative MongoDB transaction
    |- Apply/confirm Order command by operationId
    |- Write outbox event (same transaction)
    |
    v
  durable decision + outbox
    |
    v
  outbox publisher (at-least-once delivery)
    |
    +--> Redis projector (idempotent)
    +--> Cassandra projector (idempotent)
    +--> Neo4j projector (idempotent)
    |
    v
 per-target durable progress + reconciliation
~~~

Ví dụ chỉ đúng nếu MongoDB thật sự hỗ trợ một transaction phù hợp với schema/topology và mã nguồn thực hiện **Order mutation + outbox record trong cùng transaction**. Nếu event source là Cassandra/Neo4j thay vì MongoDB, áp dụng nguyên tắc tương tự theo atomicity boundary của nguồn đó. Outbox là một pattern, không phải hàm tự động làm mọi writes có exactly-once semantics.

### 13.2. Mỗi target có state riêng

~~~text
operationId=event-001
  authoritativeOrder: APPLIED(version=17)
  redisCache:          APPLIED
  cassandraHistory:    INDETERMINATE
  neo4jGraph:          RETRYABLE_FAILED
~~~

**Không** gắn event toàn hệ là `FAILED` chỉ vì Neo4j lỗi; quyết định Order vẫn đã thành công. Nhưng cũng không trả `ALL_PROJECTIONS_READY` khi Cassandra chưa rõ. API và job status có thể phân biệt `DECISION_APPLIED` với `PROJECTIONS_PENDING`.

### 13.3. At-least-once delivery + idempotent consumer

Một projector có thể:

1. Nhận event `(tenantId, operationId, payloadHash)` từ outbox/stream.
2. Kiểm tra source version/order key và target projection.
3. Ghi target bằng operation replay-safe (stable key/conditional update/`MERGE`).
4. Ghi checkpoint/ACK **sau khi đủ bằng chứng target đã áp dụng**.
5. Nếu crash trước ACK, event sẽ được gửi lại và target **nhận ra đã áp dụng**.

Đây không phải đảm bảo “exactly once delivery”. Dữ liệu mạng/broker có thể được giao **nhiều lần**, nhưng thiết kế cố gắng giữ **business effect đúng một lần** trong phạm vi được định nghĩa. Không tuyên bố exactly-once end-to-end nếu còn side effects ngoài transaction chưa được bảo vệ.

### 13.4. “Đánh dấu đã xử lý rồi ghi” nguy hiểm

~~~text
Consumer marks event DONE in work ledger
     |
     v
Crash before Neo4j MERGE
     |
     v
Next worker sees DONE => skips forever
~~~

Ghi target trước rồi checkpoint sau có thể dẫn tới **duplicate attempts**, nhưng với target idempotent đúng, ít nguy hiểm hơn việc checkpoint trước rồi mất write. Tuy nhiên nếu target write không replay-safe, cả hai thứ tự đều nguy hiểm; cần redesign operation/ledger đúng atomicity boundary.

### 13.5. Projection không tự quyết định Order đã tồn tại hay chưa

Neo4j thiếu `(Customer)-[:PLACED]->(Order)` ngay sau MongoDB commit có thể do consumer lag. Redis thiếu cache key có thể do eviction. Cassandra chưa có history row có thể do pending event. Không retry tạo **Order mới** ở MongoDB chỉ vì một projection chưa có bản ghi; phải đọc đúng source theo business key/version.

## 14. Chọn phạm vi atomicity theo yêu cầu nghiệp vụ

Một lô có thể có hai kiểu:

**Kiểu A — độc lập theo item:** 1.000 sự kiện của nhiều Orders, mỗi event có operation ID riêng. Việc item A thành công không bắt buộc item B thành công. Có thể retry subset, DLQ item sai và tiếp tục.

**Kiểu B — ràng buộc toàn nhóm:** hai legs của một chuyển tiền, hoặc một Order mutation gồm nhiều thay đổi phải **cùng commit**. Không thể chấp nhận “leg A thành công, leg B thất bại” chỉ vì driver trả per-item results; phải dùng transaction boundary thích hợp, hoặc thiết kế saga/compensation có trạng thái nghiệp vụ riêng.

| Cấp | Đơn vị atomicity | Có thể retry subset độc lập? |
| --- | --- | --- |
| API HTTP upload | Một request chứa nhiều items | Chỉ khi hợp đồng upload cho phép |
| Job/chunk | Tập items để vận chuyển | Phụ thuộc target API/transaction |
| MongoDB individual write | Một document operation | Có thể với stable key |
| MongoDB multi-doc transaction | Các writes trong transaction | Không giả định partial commits trong transaction |
| Redis Lua script | Một script trong một slot/node được hỗ trợ | Không có SQL rollback; phải xét script errors/durability |
| Cassandra logged batch | Mutations của batch theo semantics batchlog | Không có isolation/rollback SQL; phải xét coordinator/timeouts |
| Neo4j managed transaction | Các graph writes trong transaction | Có thể rollback cả chunk trước commit |
| Cross-store workflow | Không có global atomicity mặc định | Cần outbox/saga/idempotent projections |

### 14.1. Đừng “chia nhỏ” một transaction không thể chia

Nếu 100 items biểu diễn **một quyết định thống nhất**, việc tự tách thành mười chunks rồi retry một chunk có thể vi phạm invariant. Ngược lại, gom 1000 items độc lập vào một transaction lớn khiến một poison item làm mọi item rollback, tăng lock contention và khó xử lý. Thiết kế **đơn vị nghiệp vụ** trước rồi mới quyết định chunking.

### 14.2. Batch size là một tham số vận hành

Chọn chunk size dựa trên:

- Driver/server limits về count/bytes, payload size và connection pool.
- p95/p99 latency, timeout budgets, lock wait và retry cost.
- Mức độ cùng partition/aggregate, khả năng tranh chấp.
- Memory của request/response/Java objects.
- Độ lớn của checkpoint và chi phí reconcile.
- SLO của các services dùng chung cluster.

Nếu chunk 1000 items thường timeout còn chunk 100 ổn, có thể giảm chunk. Nhưng **tăng batch size không sửa một operation không idempotent**; phải có stable keys/ledger trước.

### 14.3. Phân nhóm theo aggregate để tránh race

Nếu nhiều events cùng Order yêu cầu xử lý đúng thứ tự, batch worker có thể partition theo `(tenantId, orderId)`, giữ một processing lane theo aggregate và check version. Hai events khác Orders có thể chạy song song; hai events cùng Order cần thứ tự/compare-and-set. Partitioning giảm tranh chấp nhưng không thay uniqueness khi workers restart hoặc lease expire.

## 15. Đối soát `INDETERMINATE`: không đoán theo sự im lặng

Khi client biết đã gửi write nhưng không nhận kết quả rõ, **đừng tự phân loại thành FAILED**. Quy trình đối soát phụ thuộc nguồn:

| Store | Exact evidence có thể đọc | Lưu ý |
| --- | --- | --- |
| MongoDB | Document theo `(tenantId,eventId)`, `payloadHash`/version | Chọn read/write concern và session/failover semantics; secondary lag có thể cho false miss |
| Redis | Operation marker/hash và target state ở cùng atomic script | TTL/eviction/failover/persistence có thể làm mất marker; không dùng cache marker làm nguồn bền ngoài contract |
| Cassandra | Row theo đầy đủ primary key, `payload_hash`, LWT result | Consistency/serial policy ảnh hưởng read sau timeout, counter không replay-safe |
| Neo4j | Node `ImportedEvent` unique, `payloadHash`, hoặc decision node/relationship version | Cluster/bookmarks, transaction commit ambiguity, graph projection lag |

### 15.1. Reconciliation nhận diện ba kết quả

~~~text
lookup(operationId, tenantId)
           |
           +-- found + same payload -> ALREADY_APPLIED
           |
           +-- found + different    -> PERMANENT_CONFLICT
           |
           +-- missing/uncertain    -> INDETERMINATE
                    |
                    +-- nếu target replay-safe: thử lại có budget
                    +-- nếu chưa đủ an toàn: chờ/đọc lại/manual review
~~~

Một lần lookup missing từ **nguồn không đủ consistency** chỉ chứng minh “chưa quan sát thấy ở đường đọc đó”, không chứng minh “không tồn tại”. Với nguồn có khả năng chứng minh request đã bị từ chối trước khi gửi hoặc rollback chắc chắn, có thể chuyển thành safe retry; nhưng bằng chứng phải được ghi nhận theo driver/transaction outcome.

### 15.2. Dedupe receipt có thể không phản ánh state hiện tại

Một event `set status=READY` đã áp dụng ở version 5, sau đó event mới đưa status=SHIPPED version 6. Retry event cũ có thể được nhận diện `ALREADY_APPLIED(v5)`, **nhưng current Order state là v6**. Không được dùng receipt v5 để ghi lại READY. Biên bản operation trả lời “đã áp dụng lệnh này” chứ không phải “đây là trạng thái hiện tại”.

### 15.3. Unknown kéo dài cần một trạng thái vận hành riêng

Không giữ item ở trạng thái `RETRYABLE_FAILED` mãi khi mỗi retry là mutation nguy hiểm. Sau một khoảng/attempts:

~~~text
INDETERMINATE
    -> RECONCILING
    -> RECONCILED_APPLIED
    -> CONFLICT
    -> REQUIRES_MANUAL_REVIEW
~~~

Một item `REQUIRES_MANUAL_REVIEW` vẫn phải có owner, SLA, operationId, evidence và đường tiếp tục; không bị xóa khỏi queue chỉ vì đã “quá hạn retry”.

## 16. Thiết kế HTTP API và trạng thái công việc

API nhận batch thường phù hợp với mô hình **asynchronous job** nếu xử lý nhiều kho/đụng SLO:

~~~http
POST /v1/imports
Idempotency-Key: batch-2026-11-29-01
Content-Type: application/json

{
  "items": [
    {
      "operationId": "event-001",
      "aggregateId": "O-101",
      "payloadHash": "sha256:AAA"
    },
    {
      "operationId": "event-002",
      "aggregateId": "O-102",
      "payloadHash": "sha256:BBB"
    }
  ]
}
~~~

Một `202 Accepted` chỉ có nghĩa server **đã nhận công việc theo hợp đồng**; nó không phải bằng chứng mọi item đã commit ở tất cả stores.

~~~json
{
  "batchId": "batch-2026-11-29-01",
  "state": "PARTIAL_NEEDS_RECONCILIATION",
  "totals": {
    "accepted": 2,
    "confirmedApplied": 1,
    "alreadyApplied": 0,
    "permanentRejected": 0,
    "retryableFailed": 0,
    "indeterminate": 1
  },
  "items": [
    {
      "operationId": "event-001",
      "state": "CONFIRMED_APPLIED"
    },
    {
      "operationId": "event-002",
      "state": "INDETERMINATE",
      "nextAction": "RECONCILE"
    }
  ]
}
~~~

### 16.1. Cùng Batch ID, payload khác không phải retry

Nếu client gửi lại `Idempotency-Key: batch-2026-11-29-01` nhưng nội dung list, operation IDs hoặc payloads đã thay đổi theo cách ảnh hưởng nghĩa nghiệp vụ, server phải trả **ID_REUSE_CONFLICT** thay vì merge một batch khác vào trạng thái cũ. Có thể dùng **batch-level canonical hash**, ngoài item-level hashes.

### 16.2. Không làm lộ thông tin tenant khác qua batch status

Status endpoint phải kiểm tra tenant/actor authorization trước khi đọc receipts. Không chỉ dựa trên Batch ID đoán được. Per-item errors có thể chứa keys, dữ liệu nhạy cảm hoặc message từ driver; trả **error code đã chuẩn hóa**, hạn chế/raw details trong logs có phân quyền, không trả nguyên connection strings/SQL/CQL/cypher hoặc stack traces ra client.

### 16.3. Chính sách trả mã lỗi

| Tình huống | Mã/response gợi ý |
| --- | --- |
| Batch accepted và đang xử lý | `202 Accepted` + status URL |
| Upload có schema sai toàn bộ | `400/422` theo API contract |
| Batch ID reused với payload khác | `409 Conflict` hoặc domain error tương đương |
| Một item vĩnh viễn bị từ chối | Item-level `PERMANENT_REJECTED`, không che các item thành công |
| Backend tạm thời unavailable | `503` hoặc trạng thái job pending retry |
| Commit của một item chưa xác định | Item-level `INDETERMINATE`, không khẳng định success/failure |
| Retry sau khi hoàn tất | Trả receipt cũ, không tạo job mới |

Trong batch job, **status per item** quan trọng hơn việc lựa chọn duy nhất một HTTP status đại diện cho mọi kết quả.

## 17. DLQ và lỗi vĩnh viễn: bảo toàn dữ liệu lỗi để sửa

Một item lỗi:

~~~text
tenantId=shop-a
operationId=event-015
errorCode=UNSUPPORTED_SCHEMA_VERSION
errorField=schemaVersion
sourceMessageId=stream-19002-0
attempts=1
~~~

Lỗi schema version không thể được giải quyết bằng retry 100 lần cùng payload. Tách vào **DLQ/review queue** có payload gốc được bảo vệ, reason code, phiên bản schema, lineage và thời điểm. Không ghi thẳng toàn bộ PII/secrets vào DLQ thiếu bảo mật.

### 17.1. Khi nào redrive được phép?

- Input corrected với **ý định nghiệp vụ mới**: xác định operation ID mới hay correlation tới ID cũ theo domain policy, không “đổi nội dung dưới cùng ID” rồi tự coi là retry.
- Lỗi transient đã khắc phục: redrive cùng stable operation ID và idempotent target.
- Unknown chưa reconcile: redrive chỉ khi nguồn có replay-safe semantics hoặc đã có bằng chứng chưa áp dụng.
- Duplicate detected với hash khác: cần review nguồn và data integrity, không ép overwrite một receipt cũ.

### 17.2. Không làm mất thứ tự events khi skip poison item

Nếu một Order phải xử lý `CREATED(v1)` → `PAID(v2)` → `SHIPPED(v3)`, item v2 lỗi vĩnh viễn mà worker vẫn áp v3 có thể phá state machine. Với ordered aggregate streams, cần **tạm dừng lane theo aggregate**, DLQ với owner và quyết định sửa/bỏ qua có kiểm soát; trong khi đó các Orders độc lập vẫn có thể tiếp tục.

### 17.3. TTL/retention của ledger

Nếu operation receipts chỉ được giữ 7 ngày nhưng producer có thể redeliver sau 30 ngày, không có bảo đảm chống trùng ở ngày 20. Cần xác định **dedupe window** và retention dựa trên tuổi tối đa của nguồn message, retry/recovery SLA, audit/legal requirements và nguy cơ side effects. Những receipts đã hết hạn mà workflow vẫn có thể replay cần được xử lý bằng nguồn identity/uniqueness lâu bền hoặc policy từ chối replay cũ.

## 18. Quan sát và cảnh báo: retry success không đủ

Một batch worker có thể đạt “99.9% eventual success” nhưng vẫn gây duplicate rows/charge vì mỗi item được áp dụng nhiều lần trước khi có receipt. Metrics cần tách **tính đúng đắn** và **hiệu năng**.

| Metric đề xuất | Ý nghĩa |
| --- | --- |
| `batch_items_received_total` | Số operations được tiếp nhận (đã chuẩn hóa) |
| `batch_items_confirmed_applied_total` | Số item có ACK/confirmed source evidence |
| `batch_items_already_applied_total` | Dedupe hits được xác minh hash |
| `batch_items_permanent_rejected_total` | Lỗi validation/business không retry |
| `batch_items_retryable_failed_total` | Lỗi transient có thể retry |
| `batch_items_indeterminate_total` | Commit chưa rõ |
| `batch_retry_attempts_total` | Số attempts, tách target/error class |
| `batch_retry_budget_exhausted_total` | Hết attempts/deadline cần review |
| `batch_id_reuse_conflict_total` | Cùng op ID nhưng payload khác |
| `batch_duplicate_detected_total` | Tìm thấy duplicate effect/rows cần xử lý |
| `batch_reconciliation_latency_ms` | Thời gian từ unknown đến kết luận |
| `batch_oldest_pending_age_seconds` | Độ tuổi item chưa xử lý lâu nhất |
| `batch_progress_lease_conflicts_total` | Có stale workers/lease fencing races |
| `batch_dlq_depth` | Số items lỗi cần xử lý thủ công |
| `batch_source_version_lag` | Độ trễ source → projection |
| `batch_db_pool_wait_ms` | Tải chờ pool, chunk/concurrency vượt capacity |

Các tên metrics là **đề xuất của application**, không nhất thiết là tên exporter sẵn của driver. Không đưa `operationId`, `orderId`, `userId` làm labels có cardinality vô hạn. Dùng trace/log có phân quyền để tra cứu chi tiết theo stable IDs.

### 18.1. Batch latency không chỉ là thời gian gửi lệnh

Đo riêng:

~~~text
ingest -> validation
       -> queue wait
       -> first DB attempt
       -> transient retry delay
       -> reconciliation
       -> all targets ready
~~~

Một `bulkWrite` có thời gian 150ms nhưng reconciliation mất 20 phút không thể được báo là “lô hoàn tất trong 150ms”. Với dữ liệu cần xử lý theo SLA, cần metrics **end-to-end time-to-fully-applied** và time-to-authoritative-decision.

### 18.2. Cảnh báo theo business risk

Ngưỡng báo động quan trọng:

- `INDETERMINATE` tăng kéo dài hoặc quá reconciliation deadline.
- Duplicate-effect vượt 0 đối với Order/payment/unique commands.
- DLQ có items già không có owner.
- Event/projection lag vượt freshness contract.
- Bulk write concern errors tăng sau topology change.
- Rate of transient retries tăng đột biến gây overload backend.
- Cross-tenant/ID reuse conflict cần review bảo mật/dữ liệu.

Tỷ lệ “retry succeeded” cao **không đủ** chứng minh hệ ổn nếu số unknown/duplicate hoặc latency p99 vẫn tăng.

## 19. Kiểm thử per-item outcomes và retry đúng subset

Một unit test có thể kiểm tra lựa chọn subset bằng **operation ID**, không phụ thuộc thứ tự input. Đây là logic tối thiểu trước khi nối MongoDB/Cassandra/Redis/Neo4j:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

record ItemReceipt(String operationId, ItemState state) {}

final class RetrySelection {
    static Set<String> itemsSafeToSend(
            List<ItemReceipt> receipts) {
        return receipts.stream()
            .filter(r ->
                r.state() == ItemState.NOT_SENT ||
                r.state() == ItemState.RETRYABLE_FAILED)
            .map(ItemReceipt::operationId)
            .collect(Collectors.toSet());
    }

    static Set<String> itemsToReconcile(
            List<ItemReceipt> receipts) {
        return receipts.stream()
            .filter(r -> r.state() == ItemState.INDETERMINATE)
            .map(ItemReceipt::operationId)
            .collect(Collectors.toSet());
    }
}
~~~

Với JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.util.List;
import java.util.Set;

class RetrySelectionTest {
    @Test
    void sendsOnlyKnownRetryableAndNotSent() {
        List<ItemReceipt> receipts = List.of(
            new ItemReceipt("event-1",
                ItemState.CONFIRMED_APPLIED),
            new ItemReceipt("event-2",
                ItemState.PERMANENT_REJECTED),
            new ItemReceipt("event-3",
                ItemState.RETRYABLE_FAILED),
            new ItemReceipt("event-4",
                ItemState.INDETERMINATE),
            new ItemReceipt("event-5",
                ItemState.NOT_SENT)
        );

        assertEquals(
            Set.of("event-3", "event-5"),
            RetrySelection.itemsSafeToSend(receipts));
        assertEquals(
            Set.of("event-4"),
            RetrySelection.itemsToReconcile(receipts));
    }
}
~~~

Test này kiểm tra **phân loại trạng thái**, không chứng minh idempotency ở database. Production cần thêm `attempts`, deadline, lease/fencing, stable payloads và đối soát cho unknown. Nhưng nếu ngay từ đây test fail (ví dụ đưa `event-4` vào retry), worker chắc chắn đang **vi phạm quy tắc unknown**.

### 19.1. Test ánh xạ MongoDB bulk indexes

Giả lập một attempt:

~~~text
input to bulkWrite(ordered=false):
  index 0 = op-A
  index 1 = op-C
  index 2 = op-B
  index 3 = op-D

bulk write errors:
  index 2 = duplicate key
  index 3 = validation error
~~~

Yêu cầu:

1. Map `index 2` về `op-B` và `index 3` về `op-D`.
2. Với duplicate key B, exact read `(tenantId,op-B)` và compare payloadHash.
3. D có lỗi schema vĩnh viễn → DLQ.
4. A/C chỉ được đánh dấu confirmed theo evidence/ack/write concern thực; nếu commit ambiguity, để unknown.
5. Retry subset với stable IDs; không dùng chỉ số của attempt tiếp theo để xác nhận một item cũ.

Nếu chuyển `ordered=true`, lỗi ở index 2 có thể khiến index 3 **không được gửi**, không được gán validation error cho D nếu driver không thực sự chạy D. Kịch bản này kiểm tra chính xác sự khác biệt ordered/unordered.

### 19.2. Test duplicate payload mismatch

~~~text
Attempt 1:
  op-A, hash=AAA -> APPLIED

Attempt 2:
  op-A, hash=AAA -> ALREADY_APPLIED

Attempt 3:
  op-A, hash=BBB -> PERMANENT_CONFLICT
~~~

Tất cả target stores cần có cách phân biệt replay hợp lệ với ID reuse sai. Nếu implementation chỉ kiểm tra “ID tồn tại” rồi trả `SUCCESS` cho hash BBB, test phải fail. Với operation có status transition, còn cần version/expected-state để tránh replay update cũ đè update mới.

## 20. Concurrency tests: hai workers gửi cùng một event

Một lỗi chỉ xảy ra khi **hai workers cùng chạy**:

~~~text
Worker A                   Worker B
--------                   --------
claim event-X             claim event-X
check not exists          check not exists
insert event-X            insert event-X
commit                    commit
~~~

Đoạn “check then insert” rời rạc có race. Một source-level unique constraint/conditional insert/atomic script là hàng rào cuối; work lease chỉ giảm sự xuất hiện của race.

### 20.1. Kịch bản đồng thời phải thử

| Kịch bản | Hậu điều kiện cần chứng minh |
| --- | --- |
| Hai workers cùng upsert Mongo event ID | Đúng một document theo unique tuple; payloadHash không bị đổi |
| Hai workers cùng gọi Cassandra `IF NOT EXISTS` | Một `[applied]=true` (khi quan sát đầy đủ), phần còn lại reconcile thành already applied |
| Hai workers cùng chạy Redis Lua dedupe | Counter chỉ tăng một lần theo operation ID, marker/hash đúng |
| Hai workers cùng `MERGE` Neo4j event node | Một event node theo constraint; không duplicate side effects/relations |
| Worker A lease hết hạn, B đã claim | Stale A không ghi đè progress của B, target vẫn idempotent |
| Cùng operation ID nhưng payload khác | Một outcome hợp lệ, conflict được ghi, không overwrite |
| Retry sau khi aggregate đã đổi version | Replay cũ không làm source state lùi version |
| Hai events cùng Order nhưng thứ tự ngược | Version/state machine từ chối áp thứ tự không hợp lệ |

### 20.2. JUnit stress skeleton với CountDownLatch

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

class SameOperationConcurrencyTest {
    private EventSink sink;    // DI từ integration test harness.
    private EventSource source; // Query source theo exact key.

    @Test
    void concurrentSameOperationDoesNotDuplicate() throws Exception {
        String tenant = "shop-a";
        String opId = "event-race-001";
        CountDownLatch start = new CountDownLatch(1);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            var first = pool.submit(() -> {
                start.await();
                return sink.writeIfAbsent(tenant, opId, "sha256:AAA");
            });
            var second = pool.submit(() -> {
                start.await();
                return sink.writeIfAbsent(tenant, opId, "sha256:AAA");
            });
            start.countDown();

            first.get(10, TimeUnit.SECONDS);
            second.get(10, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow();
        }

        assertEquals(1, source.countByExactKey(tenant, opId));
        assertEquals("sha256:AAA",
            source.readPayloadHash(tenant, opId));
    }
}
~~~

`EventSink` và `EventSource` là interfaces của **test harness cần triển khai** với backend thật; code không chạy độc lập nếu thiếu fixtures/DI. Ví dụ sử dụng `shutdownNow()` trong `finally` để tương thích Java 17, không dựa vào `ExecutorService.close()` của JDK mới. Trong implementation test đúng, giữ result/outcome của hai futures và xác minh một success/một already-applied hoặc conflict/race behavior theo backend; nếu có transient error, reconcile.

**CountDownLatch không đảm bảo hai writes xảy ra đồng thời tại điểm commit**; nên lặp nhiều lần, dùng synchronization/fault injection ở điểm đã chọn và tạo tenant/ID fixture mới cho mỗi run. Hai requests có thể lần lượt tới DB dù được start gần nhau.

### 20.3. Chứng minh không có duplicate side effect, không chỉ duplicate row

Nếu thao tác `OrderCreated` đồng thời cũng gửi email, kiểm tra “MongoDB có đúng một event document” **không đủ**. Hai workers có thể cùng gửi email rồi một worker bị unique constraint từ chối insert. Cần kiểm tra event **outbox/notification ledger** và downstream dedup, cũng như quyết định **khi nào email được phép gửi**.

### 20.4. Negative test: bỏ unique index

Trong một database lab được cách ly, thử tắt/bỏ unique constraint và chạy hai workers cùng `check-then-insert`. Có thể quan sát duplicate records hoặc race. Mục tiêu không phải luôn ép tạo duplicate một cách xác định, mà là chứng minh **application-level check không phải bảo vệ đủ mạnh**. Khôi phục constraint và test không vi phạm sau đó.

## 21. Fault injection: các điểm hỏng phải được tạo đúng lúc

Một test “server không phản hồi trước khi nhận request” không chứng minh gì về **mất ACK sau commit**. Cần phân loại các thời điểm:

~~~text
T0: claim item
T1: build request
T2: send attempt over network
T3: server executes item
T4: server commits / applies write
T5: server sends ACK
T6: client receives ACK
T7: persist progress checkpoint
T8: acknowledge broker message
~~~

### 21.1. Ma trận lỗi theo thời điểm

| Điểm lỗi | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Trước T2 | Worker crash trước khi gửi | Item là NOT_SENT, restart gửi được |
| T2–T3 | Network drop khi đang gửi | Có thể unknown nếu không có chứng cứ request chưa tới server |
| T3–T4 | Server reject/transaction rollback | Lỗi per-item, không có side effect khi rollback được xác nhận |
| T4–T6 | **ACK bị mất sau commit** | Đánh dấu INDETERMINATE, source reconcile theo stable ID |
| T6–T7 | Client nhận ACK rồi crash trước checkpoint | Replay sau restart không tạo duplicate |
| T7–T8 | Ledger DONE nhưng broker chưa ACK | Redelivery phải skip/dedupe an toàn |
| Giữa các targets | Mongo thành công, Cassandra lỗi | Per-target state riêng, không rollback giả Mongo |
| Khi lease timeout | Worker cũ vẫn đang chạy | Fencing ở progress, idempotency ở target |
| Khi refresh/reindex | Projection bị trễ | Không dùng projection miss làm business source NotFound |
| Khi failover | Replica/leader mới chưa thấy write | Không lấy một stale read làm bằng chứng write chưa áp dụng |

### 21.2. Mô phỏng lỗi ngay sau source commit

~~~text
1. Create event with operationId=event-X.
2. Let authoritative DB commit the event.
3. Intentionally drop ACK/connection before worker saves progress.
4. Restart worker; ledger still shows PENDING/INDETERMINATE.
5. Worker reads source by exact key/event ID.
6. Matching payload => ALREADY_APPLIED.
7. Assert no second document/edge/counter increment/notification.
~~~

Nếu test chỉ restart worker ở T1 trước khi gửi, nó chưa kiểm tra failure mode khó nhất. Với MongoDB/Cassandra/Neo4j, cần hiểu cách inject network faults ở client/server mà không phá dữ liệu test; với Redis test cần xét persistence/failover riêng.

### 21.3. Test server chậm và retry storm

Giữ 1000 items trong queue, làm database p99 tăng, cho 10 workers cùng retry. Đo:

- Số attempts trên một item và tổng DB QPS.
- `nextAttemptAt`/jitter có phân tán hay hội tụ.
- Latency của các request khác dùng cùng cluster.
- Hàng chờ connection pool, memory và CPU.
- Khi hết deadline, items có ở DLQ/review thay vì âm thầm mất.

Không chỉ assert toàn bộ items cuối cùng thành công nếu trong quá trình thử đã tạo duplicate hoặc làm cluster quá tải vượt SLA.

### 21.4. Test partial ack và truncation response

Khi transport/driver chỉ trả phần response hoặc connection bị đóng giữa batch, **không được tự tạo completion receipts cho các items chưa có bằng chứng**. Thiết kế adapter sao cho:

~~~text
returned index 0 -> confirmed
returned index 1 -> permanent error
no response for index 2..99 -> UNKNOWN/NOT_SENT by evidence
~~~

Không coi “absence from errors” là success khi có write concern error hoặc source chưa xác nhận đủ.

### 21.5. Test recovery sau một tuần

Không chỉ retry sau 100ms. Giả lập một item redelivery sau 7 ngày/30 ngày tùy retention contract; kiểm tra marker/unique key vẫn còn để chống lặp. Nếu policy chỉ bảo đảm dedupe trong một cửa sổ ngắn, API phải **công bố và thực thi cửa sổ ấy**, từ chối replay quá hạn hoặc dùng nguồn dữ liệu bền hơn để kiểm tra.

## 22. Bài tập thực hành: import 10.000 events, khôi phục chính xác

Xây một chương trình Java nhận **10.000 sự kiện OrderCreated/OrderPaid** của nhiều tenants. Mỗi event mang `operationId`, `orderId`, `schemaVersion`, canonical payload và `payloadHash`. Mục tiêu cuối:

~~~text
10,000 input items
   |
   +-- exact number of unique valid source events
   +-- no duplicate business effects
   +-- invalid payloads visible in DLQ
   +-- all unknown outcomes reconciled or reviewed
   +-- independent projections converge
~~~

### 22.1. Giai đoạn A — chuẩn bị và phân loại

1. Xác định **business key** và **operation ID**. Giải thích vì sao chỉ dùng `batchId + index` không bền qua reorder/retry.
2. Viết canonical serializer cho payload, hash các field ảnh hưởng ý nghĩa nghiệp vụ, phân biệt replay cùng hash và ID reuse khác hash.
3. Thiết kế progress ledger gồm `PENDING, CLAIMED, RETRYABLE_FAILED, INDETERMINATE, DONE, PERMANENT_REJECTED` cùng `attempts, deadline, leaseEpoch`.
4. Tạo fixture có 200 events sai schema, 100 events cùng operation ID được gửi lại, 20 events trùng ID nhưng payload khác, và nhiều events cùng Order.
5. Chia lô theo bytes/count và theo aggregate; bảo đảm không có duplicate op ID **trong cùng chunk gửi**.
6. Viết hàm Java thuần chọn retry subset, route unknown vào reconciliation queue và DLQ item sai.

**Tiêu chí:** số lượng trạng thái cộng lại bằng tổng số **unique operations hợp lệ theo định nghĩa đầu vào**; duplicate submissions được ghi nhận nhưng không làm tăng số decisions. Đừng dùng `events.size()` làm số quyết định nghiệp vụ nếu input đã chứa redeliveries.

### 22.2. Giai đoạn B — MongoDB

1. Tạo unique index trên `(tenantId,eventId)`.
2. Viết `bulkWrite` với `UpdateOneModel + $setOnInsert + upsert(true)`, chunk có giới hạn.
3. So sánh `ordered(true)` và `ordered(false)` khi một operation sai validation.
4. Bắt `MongoBulkWriteException`, map error index về `operationId` của attempt.
5. Khi duplicate key, exact read và so hash, không blanket success.
6. Mô phỏng response loss sau một phần được commit; kiểm tra replay cùng ID không có document thứ hai.
7. Thử một event cũ xuất hiện sau event mới; chứng minh upsert immutable event không ghi đè Order hiện tại.

**Tiêu chí:** mỗi `(tenantId,eventId)` có tối đa một immutable event; ID reuse khác payload bị từ chối, source state không lùi version.

### 22.3. Giai đoạn C — Redis

1. Viết một pipeline GET/SET cache đơn giản bằng Lettuce; quan sát per-command futures và error.
2. Mất connection sau `flushCommands`; không coi toàn bộ commands chưa được gửi.
3. Dùng `SET NX` để làm dedupe cho một key test và giải thích TTL/durability limitations.
4. Viết một Lua script **prevalidate** keys/value/delta, kiểm tra operation marker rồi cập nhật counter; thử hai workers cùng ID.
5. Với Redis Cluster, đảm bảo multi-key script cùng hash slot, tránh tạo hot hash slot toàn tenant.
6. Cho Redis Streams redeliver message trước/ sau `XACK`; consumer không tạo duplicate ở MongoDB.
7. Mô phỏng restart sau TTL, đánh giá liệu marker còn đủ dedupe window đã công bố không.

**Tiêu chí:** Redis cache có thể được rebuild; business event không bị mất vì Redis marker ghi trước MongoDB source write. Nếu Redis là source của một invariant riêng, cần mô tả persistence/failover guarantee cụ thể.

### 22.4. Giai đoạn D — Cassandra

1. Thiết kế bảng `order_events_by_order` theo partition key và stable event ID.
2. Ghi cùng event hai lần bằng CQL `INSERT` thông thường, quan sát upsert semantics.
3. Thử `IF NOT EXISTS`, phân biệt `[applied]=false` với lỗi network.
4. Kiểm tra payload hash của row hiện có; nhận diện ID reuse khác hash.
5. So sánh logged/unlogged batches trên same/different partitions theo constraints thực; không dùng nhiều partitions để “benchmark SQL transaction”.
6. Đưa coordinator timeout và retry; dùng consistency/read policy phù hợp để reconcile.
7. Thử counter increment bị retry: chứng minh nó không có idempotency mặc định và thiết kế cách thay thế.

**Tiêu chí:** các projections/history rows không duplicate theo key được chọn, không nhầm logged batch với SQL rollback/serializable transaction.

### 22.5. Giai đoạn E — Neo4j

1. Tạo composite unique constraint cho `ImportedEvent(tenantId,eventId)`.
2. Nhập một chunk bằng `UNWIND + MERGE + ON CREATE SET`.
3. Validate row count và storedHash, throw để rollback transaction khi có mismatch.
4. Kết nối event node với Order theo tenant và business key; không tự tạo Order khi thiếu node gốc.
5. Mô phỏng hai workers cùng event ID; kiểm tra chỉ có một event node.
6. Thử một chunk trong một managed transaction và nhiều chunks trong `CALL ... IN TRANSACTIONS` (khi version hỗ trợ), giải thích khác nhau về partial commits.
7. Cố ý tạo duplicate relationship trong fixture hỏng để chứng minh unique node không tự bảo vệ mọi edge cardinality.

**Tiêu chí:** graph không có duplicate imported event nodes; relationships tuân thủ domain invariant và transaction outcomes được đối soát sau lost ACK.

### 22.6. Giai đoạn F — end-to-end recovery

Đặt MongoDB làm source-of-truth. Khi OrderEvent đã được commit, outbox phát tới Redis, Cassandra, Neo4j. Tạo những tình huống:

~~~text
case 1: Mongo committed, app crashed before outbox publish
case 2: Redis projector applied, worker crashed before ACK
case 3: Cassandra coordinator timeout after LWT may have applied
case 4: Neo4j managed transaction committed but ACK lost
case 5: two workers reclaimed same leased job
case 6: one event rejected permanently for invalid schema
case 7: payload changed under same operationId
case 8: same Order receives events out of version order
~~~

Với từng case, nộp:

- Sequence diagram/timeline về request, database, broker, progress ledger.
- State trước, ngay sau lỗi và sau reconcile.
- Tổng số **unique effects**, tổng attempted writes và retries.
- Evidence chứng minh item nào đã apply và item nào còn unknown.
- Cách ngăn stale worker checkpoint đè state mới.
- Nhận xét về failure modes **chưa được kiểm chứng**.

### 22.7. Tiêu chí chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Identity ổn định | Operation ID/payloadHash không đổi qua retries |
| Uniqueness tại nguồn | Có constraint/CAS/script đúng phạm vi, không chỉ Set trong JVM |
| Per-item classification | Không biến batch exception thành all-failed |
| Unknown handling | Có reconcile/indeterminate, không retry non-idempotent mù |
| Durable progress | Worker restart vẫn phục hồi đúng, lease fenced |
| Backend semantics | Phân biệt Mongo bulk, Redis pipeline/Lua, Cassandra batch/LWT, Neo4j transaction |
| Bounded retry | Giới hạn attempts/deadline/concurrency, có jitter |
| DLQ | Poison item không bị xóa, có owner và redrive rule |
| Cross-store workflow | Authority/outbox/projection lag rõ, không tuyên bố distributed atomicity |
| Security | Tenant scope và quyền trên batch receipts/operations |
| Test evidence | Có concurrent writers + lost ACK + post-commit restart + hash mismatch |
| Observability | Có duplicate count, unknown age, retry amplification và projection lag |

## 23. Những phương án tưởng hợp lý nhưng sai

### 23.1. “BulkWriteException là do cả batch lỗi”

Sai vì unordered writes có thể đã xử lý nhiều items khác; ordered writes có thể dừng sớm; write concern và network errors có thể làm kết quả chưa rõ. **Sửa:** giữ per-attempt mapping, phân loại lỗi theo indices, đối soát unknown.

### 23.2. “Cứ insert lại, unique index sẽ lo”

Unique index bảo vệ trùng key, nhưng:

- Nếu client sinh **ID mới** cho mỗi retry, unique không giúp.
- Nếu cùng key nhưng payload khác, cần phát hiện **ID reuse conflict**.
- Index ở MongoDB không chống trùng một **payment/email** ở hệ khác.
- Với một mutation `$inc`, unique document ID không ngăn cộng nhiều lần.

**Sửa:** stable operation ID + canonical hash + nguồn atomic idempotency + domain-specific conditional write.

### 23.3. “Ghi progress DONE trước để tránh retry”

Nếu worker crash sau DONE nhưng trước source write, data bị mất. **Sửa:** source commit/decision evidence trước; checkpoint sau, và chấp nhận redelivery an toàn bằng idempotency. Nếu không có cùng transaction, recovery phải reconcile.

### 23.4. “Một lần GET không thấy nghĩa write chưa commit”

Một read stale replica, cache miss hoặc projection lag có thể cho false miss. **Sửa:** query đúng source/identity với consistency/freshness contract; khi chưa đủ bằng chứng giữ unknown.

### 23.5. “Pipeline/Lua/Batch giống nhau vì đều tên bulk”

Không đúng: Redis pipelining tối ưu round trips; Lua có atomic command execution trong phạm vi Redis nhưng không có SQL rollback khi script lỗi sau mutations; Cassandra logged batch có batchlog/eventual application mà không có isolation SQL; Neo4j transaction commit/rollback trong một graph DB; MongoDB bulk ngoài transaction có partial writes. **Sửa:** thiết kế từng target theo semantics thật.

### 23.6. “Retry thành công nghĩa không có duplicate”

Một worker có thể gửi trùng emails trước khi DB báo AlreadyApplied. Cần **xác minh business effect**, outbox/consumer dedup và test số tác động ở downstream. Retry-success rate là chỉ số vận hành, **không phải bằng chứng uniqueness**.

### 23.7. “maxAttempts=3, nên mỗi tầng retry ba lần”

Nếu gateway/service/driver cùng retry, số actual attempts có thể lớn hơn nhiều. **Sửa:** xác định retry owner, nhận biết driver-level retries, ngân sách tổng và chống retry storm.

### 23.8. “Sau quá số lần thì xóa item”

Hết attempts chỉ cho biết cần chuyển sang DLQ/manual review hoặc một policy khác, **không** cho phép mất dữ liệu. Với unknown write quan trọng, phải giữ operation ID/source evidence cho reconciliation dài hạn.

### 23.9. “Retry một phần tức là luôn được phép chia nhóm”

Những items có invariant tất-cả-hoặc-không (ví dụ hai legs thanh toán) không thể tự tách làm độc lập. **Sửa:** xác định business atomicity boundary hoặc saga trước khi chia chunks.

### 23.10. “Sau khi đã ghi là có thể lập tức phát sự kiện đã hoàn tất”

Khi nhiều kho là projections, `MongoDB applied` không có nghĩa `Redis/Cassandra/Neo4j ready`. **Sửa:** trả decision status riêng với projection status; hoàn tất khi mỗi đích có evidence đúng SLA của nó.

## 24. Checklist kiểm tra trước khi vận hành production

- [ ] Mỗi item có **stable `operationId` + tenant scope + canonical payload hash**.
- [ ] Có uniqueness/conditional write/deduplication tại **đúng nguồn dữ liệu quyết định**.
- [ ] Các commands không idempotent (`INCR`, counters, payment) không bị retry mù.
- [ ] Adapter phân biệt **confirmed/retryable/permanent/indeterminate/not sent**.
- [ ] Error index của bulk response chỉ dùng với **mapping của attempt hiện tại**.
- [ ] Có bounded attempts, deadline, jitter, limits cho batch size/bytes/in-flight.
- [ ] Có durable progress ledger, lease/fencing và restart recovery.
- [ ] Có đường reconciliation cho lost ACK/unknown commit, không dựa vào stale replica.
- [ ] Có DLQ và chính sách redrive theo operation ID/schema/version.
- [ ] Outbox/projection consumers xử lý redelivery theo **per-target idempotency**.
- [ ] Trạng thái Order/source-of-truth tách khỏi Redis/Cassandra/Neo4j projections.
- [ ] Tenant/ACL được bảo vệ cả ở write path, logs và batch status endpoint.
- [ ] Tests bao gồm concurrent same-ID writers, hash mismatch và fault sau commit.
- [ ] Metrics ghi nhận unknown age, duplicate effects, source lag, retries, lease conflicts.
- [ ] Backup/retention của receipts đủ dài so với redelivery/operation replay window.
- [ ] SLO cho authoritative decision và all-projections-ready được công bố riêng.

## 25. Tổng kết và tài liệu tham khảo

**Retry đúng phần chưa thành công** không đơn thuần là lọc một danh sách theo `error.getIndex()`. Muốn không tạo duplicate, phải thiết kế từ lúc một ý định nghiệp vụ được gán ID đến khi source quyết định commit và mọi worker/projection có thể reconcile:

1. **Đặt danh tính ổn định:** `(tenantId, operationId)` và canonical payload hash; không sinh ID mới khi retry.
2. **Thiết lập hàng rào tại source:** unique constraint, conditional write, atomic script hoặc transaction/lock phù hợp. Một memory Set hoặc status trong queue không đủ.
3. **Phân loại per-item:** confirmed, already applied, permanent reject, retryable failure, unknown và not sent; không suy all-failed từ bulk exception.
4. **Retry có giới hạn:** chỉ subset đủ điều kiện, cùng operation IDs, bounded attempts/deadline/concurrency và jitter; không lặp side effects không idempotent.
5. **Đối soát unknown:** commit có thể thành công dù client mất ACK; đọc exact operation/payload ở source đủ consistency trước khi kết luận.
6. **Phục hồi bền:** durable progress, fencing, DLQ, outbox và per-target receipts; lỗi giữa source write và progress ACK là tình huống bình thường cần được test.
7. **Đo đúng:** duplicate-effect count và unknown/reconciliation latency quan trọng như throughput/batch latency.

### Tham khảo chính thức để đối chiếu driver và phiên bản

- [MongoDB Java Driver — Bulk Write Operations](https://www.mongodb.com/docs/drivers/java/sync/current/crud/bulk/): `bulkWrite`, ordered/unordered, write models và errors.
- [MongoDB Manual — Retryable Writes](https://www.mongodb.com/docs/manual/core/retryable-writes/): điều kiện automatic retries và limitation.
- [MongoDB Manual — Unique Indexes](https://www.mongodb.com/docs/manual/core/index-unique/): uniqueness và dữ liệu trùng.
- [MongoDB Manual — Transactions](https://www.mongodb.com/docs/manual/core/transactions/): atomicity/commit và error handling.
- [Redis Documentation — Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/): tối ưu round trips, không phải atomic transaction.
- [Redis Documentation — Lua Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/): atomic execution và hạn chế script.
- [Redis Documentation — Streams](https://redis.io/docs/latest/develop/data-types/streams/): message IDs, consumer groups, pending và ACK.
- [Apache Cassandra — BATCH CQL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): batch semantics, isolation và consistency.
- [Apache Cassandra Java Driver 4.x — Idempotence](https://apache.github.io/cassandra-java-driver/4.19.0/manual/core/idempotence/): retry/speculative execution theo statement.
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/): match-or-create và hạn chế.
- [Neo4j Cypher Manual — UNWIND](https://neo4j.com/docs/cypher-manual/current/clauses/unwind/): batch rows.
- [Neo4j Java Driver Manual — Transactions](https://neo4j.com/docs/java-manual/current/transactions/): managed transactions, retries và commit.

**Thông điệp cuối:** *Không thể loại bỏ mọi lần gửi lặp trong hệ phân tán; điều có thể thiết kế là một ý định nghiệp vụ mang ID bền, được áp dụng đúng một lần trong phạm vi bảo đảm đã định nghĩa, và có bằng chứng để xác định điều gì thực sự xảy ra khi batch thất bại một phần.*
