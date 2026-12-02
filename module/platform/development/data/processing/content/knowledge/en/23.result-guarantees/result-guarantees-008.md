# Thiết kế nơi ghi lũy đẳng hoặc có cơ chế giao dịch phù hợp

Một pipeline có thể chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp hoàn toàn chính xác trong bộ nhớ, nhưng vẫn tạo ra báo cáo sai khi ghi kết quả. Trong thực tế, sink (nơi ghi) có thể trả timeout sau khi **đã commit**, worker có thể chết sau khi sink ghi thành công nhưng **trước khi checkpoint**, hai worker có thể cùng ghi một khóa, và sự kiện CDC có thể cập nhật hoặc xóa kết quả đã công bố. Nếu cứ retry bằng `INSERT` không có khóa ổn định, hoặc dùng `UPDATE total = total + amount` trên mỗi lượt giao, dữ liệu đích dễ bị nhân đôi. Ngược lại, nếu đánh dấu “đã xong” trước khi kết quả ghi bền, những bản ghi chưa được lưu có thể bị bỏ qua vĩnh viễn.

Trong chương **Bảo đảm kết quả** thuộc module **DATA_PROCESSING**, mục tiêu là thiết kế **idempotent sink** (nơi ghi lũy đẳng) hoặc **giao dịch (transaction) với phạm vi nguyên tử phù hợp**. Người học sẽ phân biệt at-most-once, at-least-once và exactly-once **theo phạm vi**, xác định grain và khóa idempotency, xây dựng hợp đồng commit, xử lý unknown outcome, cân nhắc database transaction, transactional outbox/inbox, message broker và object storage, rồi kiểm tra với Java 17, SQL, batch, streaming và xử lý phân tán.

> **Bất biến:** một sự kiện nghiệp vụ hợp lệ có thể được **nhận và xử lý lại nhiều lần**, nhưng mỗi tác động đã được định nghĩa là “một lần” phải có **một kết quả có hiệu lực** ở đích; đồng thời tiến độ nguồn không được vượt quá phần đã được giải quyết bền vững. Lũy đẳng theo một khóa và transaction là **hai công cụ bổ trợ**, không phải lời hứa tự động về exactly-once trên toàn hệ thống.

## 1. “Một lần” là một lần của điều gì?

Trước khi chọn sink, phải định nghĩa đơn vị và phạm vi bảo đảm.

| Đơn vị | Ví dụ | Cần chống lặp ở đâu? |
|---|---|---|
| **Delivery attempt** | Consumer nhận thông điệp `e42` lần thứ hai | Transport có thể giao lại; không mặc định mỗi lượt là event mới |
| **Business event** | Một giao dịch thanh toán có `(sourceId,eventId)` | Dedup/operation key có phạm vi namespace rõ ràng |
| **Entity revision** | Đơn `O7` được UPSERT version 5 rồi nhận lại version 4 | Conditional write/version guard |
| **Window result** | Tổng theo `(tenant,customer,windowStart,windowEnd)` | UPSERT/changelog với output version |
| **Join match** | Cặp `(purchaseId,referenceVersion/rowId)` hợp lệ | Khóa theo **cặp match** nếu join 1:N hoặc N:M |
| **Batch chunk** | Khoảng đầu vào `[100,200)` của snapshot v1 | Stable chunk ID, commit marker và checkpoint |
| **External side effect** | Gửi email, trừ tiền qua API đối tác | Idempotency do **dịch vụ thực hiện tác động** hỗ trợ hoặc giao thức bù trừ |

Ví dụ hai đơn khác nhau cùng khách, cùng tiền và cùng thời điểm là **hai event hợp lệ** nếu chúng có hai ID nghiệp vụ khác nhau. Ngược lại, một event `e42` được giao lại với `attemptId` khác không được tự động tạo thêm doanh thu. Không dùng `payload hash` hay `amountCents` đơn độc làm danh tính.

### Kết quả hiện tại khác lịch sử các lần ghi

Một sink lưu trạng thái mới nhất có thể nhận:

```text
resultKey = (T1, KH01, 10:00, 10:05)
version 1: totalCents=5000, INITIAL
version 2: totalCents=8000, UPDATE
version 3: totalCents=8000, FINAL
```

Nếu consumer đọc **bảng trạng thái**, kết quả hiện hành là **8.000 cent**, không phải `5000+8000+8000=21000` cent. Nếu cần lưu **audit log** cả ba phiên bản, phải có cột `resultVersion` và consumer áp changelog hoặc chọn phiên bản mới nhất, không cộng các snapshot như các giao dịch độc lập.

## 2. At-most-once, at-least-once và exactly-once theo phạm vi

| Mô hình | Diễn giải chính xác | Rủi ro/điều kiện |
|---|---|---|
| **At-most-once delivery/effect** | Thử xử lý tối đa một lần trong phạm vi đã định | Có thể mất khi lỗi trước ghi; “không trùng” không có nghĩa “đủ dữ liệu” |
| **At-least-once processing** | Retry/replay cho đến khi thành công theo hợp đồng | Có thể xử lý/ghi lặp nếu sink không an toàn |
| **Idempotent effect** | Lặp **cùng thao tác, cùng khóa, cùng payload** không tạo tác động bổ sung | Chỉ trong phạm vi namespace, retention và contract của sink |
| **Transactional commit** | Các thao tác trong **cùng giao dịch** cùng commit hoặc rollback theo tính chất backend cam kết | Không mặc nhiên bao trùm DB khác, HTTP API hoặc object store |
| **Exactly-once effect** | Mỗi đơn vị nghiệp vụ hợp lệ có đúng một tác động có hiệu lực trong phạm vi đã công bố | Thường cần replay + idempotency/transaction + retention + recovery |

Một broker hoặc streaming engine có thể quảng bá “exactly-once” cho **source offsets, internal state và một số sink hỗ trợ transaction**, nhưng điều đó **không mặc nhiên** áp dụng cho gửi email, gọi HTTP, ghi vào một DB ngoài giao thức hay file do code tự tạo.

### Hai điều phải đồng thời đúng

Để tránh mất dữ liệu và tránh nhân tác động trong mô hình at-least-once:

1. **Không bỏ qua dữ liệu chưa được giải quyết:** nguồn có replay và checkpoint/ack chỉ đi qua phần output hoặc nhánh lỗi bắt buộc đã được xác nhận an toàn.
2. **Replay không áp tác động lần hai:** sink thực thi một transaction cùng tiến độ, hoặc thực thi idempotent/conditional write với khóa ổn định.

Thiếu (1) có thể mất kết quả; thiếu (2) có thể nhân kết quả. **Một phép `dedup` trong RAM không chứng minh cả hai**, vì marker có thể mất sau crash.

## 3. Cửa sổ lỗi giữa output và checkpoint

Giả sử xử lý chunk `C=[100,200)` của snapshot `S1`:

```text
READ C
   |
   v
TRANSFORM C
   |
   v
COMMIT OUTPUT C --------------------+
   |                               |
   +----- CRASH ở đây -------------+--> Restart đọc lại C
   |                                    -> cần sink idempotent
   v
PERSIST CHECKPOINT nextOffset=200
   |
   v
CONTINUE [200,300)
```

Nếu **checkpoint đi trước output**, crash có thể tạo **mất kết quả**. Nếu **output đi trước checkpoint**, crash có thể tạo **replay**. Với hai hệ thống không có giao dịch chung, không thể loại bỏ hoàn toàn cửa sổ này chỉ bằng cách đổi thứ tự hai lệnh; phải làm **replay an toàn**.

| Thời điểm lỗi | Output đã commit? | Checkpoint đã nâng? | Phục hồi |
|---|---|---|---|
| Trước transform | Chưa | Chưa | Đọc/tính lại |
| Sau tính trong RAM | Chưa | Chưa | Đọc/tính lại; không coi future thành công là sink commit |
| Gửi write rồi timeout | **Không biết** | Chưa | Tra commit marker hoặc retry **cùng idempotency key** |
| Sau output commit, trước checkpoint | Có | Chưa | Replay; sink phát hiện đã áp dụng trước |
| Checkpoint write timeout | Có | **Không biết** | Đọc tiến độ bền rồi quyết định retry |
| Sau checkpoint commit | Có | Có | Tiếp tục chunk kế tiếp |
| Chỉ một phần output đã ghi | Một phần | Chưa | Rollback hoặc hoàn tất/reconcile từng item |

**Timeout không phải rollback.** Mất kết nối sau khi server xử lý request không chứng minh server chưa commit. Retry một thao tác không idempotent sau timeout có thể nhân tiền, số lượng hoặc thông báo.

## 4. Hợp đồng lũy đẳng phải có khóa, payload và thời hạn

Một API/sink lũy đẳng cần xác định:

| Thành phần | Ví dụ | Tại sao bắt buộc? |
|---|---|---|
| **Namespace** | `tenantId + service + operationType` | Hai hệ có thể dùng cùng `eventId` nhưng là tác động khác |
| **Operation key** | `(tenantId,"PAYMENT_CAPTURE",eventId)` | Cùng tác động lặp lại phải có cùng key |
| **Canonical payload** | `(accountId,amountCents,currency,eventTime,revision)` | Cùng key với payload khác là conflict, không âm thầm áp lại |
| **Result/receipt** | `operationId,commitRef,committedAt` | Retry có thể lấy lại xác nhận đã commit trước |
| **Retention** | Giữ marker theo retry/replay/backfill horizon | Xóa marker quá sớm có thể làm tác động chạy lại |
| **Concurrency semantics** | Concurrent same-key requests serialize/conditional write | Không để hai worker đều thấy “chưa có” rồi cùng áp |
| **Conflict policy** | `SAME_KEY_DIFFERENT_PAYLOAD` | Tách retry hợp lệ khỏi thay đổi nghiệp vụ có version mới |
| **Versioning** | `schemaVersion/transformVersion` | Replay và migration không vô tình đổi nội dung |

Quy tắc trạng thái thường gặp:

```text
K = (namespace, operationId)

K chưa có:
  -> xử lý thao tác và lưu outcome theo giao thức nguyên tử

K đã commit với cùng canonical payload:
  -> trả receipt cũ, KHÔNG áp side effect lần nữa

K đã commit với payload khác:
  -> CONFLICT, KHÔNG tự lấy payload mới/đầu tiên theo cảm tính

K đang IN_PROGRESS:
  -> chờ, trả retryable status hoặc reconcile
     theo lease/fencing và transaction contract
```

**Payload hash không thay thế bản gốc hay ID nghiệp vụ.** Hash chỉ là bằng chứng so nhanh dưới giả định collision phù hợp; với dữ liệu có yêu cầu đối soát mạnh, giữ các trường canonical, thuật toán hash/version và nguồn để xử lý conflict. Không so `attemptId`, `receivedAt` hay trace ID vào payload nghiệp vụ nếu chúng thay đổi trên mỗi lượt giao.

### Key theo chunk và key theo event khác nhau

`ChunkKey=(runId,sourceSnapshotId,from,to,transformVersion)` hữu ích khi **cùng chunk luôn tạo cùng output** và sink commit nguyên tử theo chunk. Nhưng nếu thay `chunkSize` hoặc chạy lại một event trong **chunk khác**, key chunk thay đổi và không chống trùng tác động nghiệp vụ của event đó. Với hệ cần “một lần cho mỗi giao dịch xuyên nhiều run”, phải có **business event/operation key** riêng, hoặc publish **một snapshot kết quả mới** thay vì append các lần chạy.

### Idempotent INSERT khác idempotent UPDATE

Ví dụ:

```sql
-- Không an toàn nếu replay cùng payment:
UPDATE account_balances
SET balance_cents = balance_cents + :amount_cents
WHERE account_id = :account_id;

-- Có thể idempotent cho một projection theo khóa:
-- cùng result_key, cùng version, cùng payload -> không đổi giá trị;
-- version cũ -> không ghi lùi;
-- cùng version nhưng payload khác -> báo conflict.
```

`UPDATE total=total+amount` **không lũy đẳng**, dù nằm trong một transaction: hai transaction retry thành công sẽ cộng hai lần nếu không có ledger/inbox hoặc idempotency marker.

## 5. Chọn grain và output key đúng với phép biến đổi

Các bước xử lý tạo ra **những loại output khác nhau**:

| Pipeline | Output grain | Khóa điển hình | Mối nguy nếu chọn khóa sai |
|---|---|---|---|
| Map 1:1 | Một hàng cho một event hợp lệ | `(sourceId,eventId)` | UUID mới mỗi retry -> duplicate row |
| Group sum | Một hàng mỗi `(tenant,group,window)` | `(tenant,group,windowStart,windowEnd)` | Append INITIAL/UPDATE/FINAL rồi cộng tổng |
| Entity latest state | Một hàng/entity | `(sourceId,entityId)` + revision guard | Revision cũ đến sau ghi lùi |
| Join N:1 | Một hàng/purchase nếu dimension unique | `(purchaseId,outputVersion/referenceVersion)` theo policy | Quên tenant hoặc snapshot reference |
| Join N:M | Một hàng/**cặp match** | `(leftEventId,rightEventId,joinRuleVersion)` | Chỉ `leftEventId` sẽ làm mất match hợp lệ |
| Dedup marker | Một hàng/operation | `(namespace,operationId)` | Dùng payload hash xóa hai event thật |
| Batch output | Một file/part per chunk hoặc row | Stable `runId,chunkId,rowKey` | Retry chunk tạo file/row trùng |

**Một khóa có thể đúng cho bảng này nhưng sai cho bảng khác.** Chẳng hạn dùng `purchaseId` làm unique key phù hợp khi Catalog là N:1, nhưng sẽ gộp nhầm các kết quả khi join N:M. Nếu một purchase thay category theo temporal reference, phải xác định một **versioned update** thay vì append một purchase mới.

### Idempotency không có nghĩa bỏ mọi sự kiện sau cùng `entityId`

Hai event `ORDER_CREATED` và `ORDER_PAID` của cùng `orderId` là **hai sự kiện độc lập**. Với CDC, `revision=7` và `revision=8` có thể là hai bản cập nhật thật. Dedup nên xét **event/change ID**; phiên bản thực thể dùng để áp **thứ tự state transition**, không làm tất cả bản sau bị coi duplicate.

## 6. Các thao tác lũy đẳng và các thao tác không lũy đẳng

| Thao tác | Lặp lại có an toàn? | Điều kiện |
|---|---|---|
| `PUT resultKey = 8000` | Thường có, nếu cùng payload/phiên bản | Không có concurrent newer version bị ghi lùi |
| `INSERT ... ON CONFLICT DO NOTHING` | Không tạo thêm row cho key trùng | **Không đủ** nếu cùng key payload khác, hoặc cần áp side effect cùng transaction |
| Conditional UPSERT version 7 | Có thể, với compare-and-set + conflict detection | Version 6 không ghi đè 7; version 7 khác payload báo conflict |
| `UPDATE count=count+1` | **Không** | Cần marker ID và atomicity với increment |
| `List.add(event)` | **Không** | Lặp lại sẽ tăng số phần tử |
| Ghi file cùng tên | Phụ thuộc cách ghi và atomic publish | Overwrite một file đã hoàn tất khác append chunk mới |
| Gửi email | Không mặc nhiên | API/provider phải có operation ID và retention hoặc chấp nhận at-least-once |
| Hoàn tiền/chuyển tiền | Không mặc nhiên | Cần transaction/ledger/provider idempotency & audit |
| Append changelog event | Có thể có duplicate message | Consumer idempotent và xử lý version đúng |

**Tránh “last write wins” theo thời điểm đến** nếu nguồn có update sai thứ tự. Một bản revision 3 đến sau revision 5 vẫn phải bị từ chối/ghi nhận stale dù thời điểm nhận mới hơn. Đồng thời, **same revision, different payload** là vấn đề conflict riêng.

## 7. Chiến lược A: Ghi bảng trạng thái bằng conditional UPSERT

Với kết quả theo `(tenant,customer,window)`, có thể thiết kế một bảng trạng thái chỉ giữ **bản mới nhất**:

```sql
-- Lược đồ minh họa kiểu PostgreSQL, không phải SQL portable.
CREATE TABLE window_results (
    tenant_id      TEXT NOT NULL,
    customer_id    TEXT NOT NULL,
    window_start   TIMESTAMPTZ NOT NULL,
    window_end     TIMESTAMPTZ NOT NULL,
    output_version BIGINT NOT NULL,
    event_count    BIGINT NOT NULL,
    total_cents    BIGINT NOT NULL,
    final_flag     BOOLEAN NOT NULL,
    payload_hash   TEXT NOT NULL,
    PRIMARY KEY (
        tenant_id, customer_id, window_start, window_end
    ),
    CHECK (window_start < window_end),
    CHECK (event_count >= 0)
);
```

Ví dụ quy tắc:

```text
ResultKey = (tenantId,customerId,windowStart,windowEnd)

Chưa có ResultKey:
  -> insert v1

Incoming v2 > stored v1:
  -> cập nhật thành v2 một cách nguyên tử

Incoming v1 == stored v1, canonical payload bằng nhau:
  -> replay, không tác động thêm

Incoming v1 == stored v1, payload khác:
  -> conflict, không ghi đè

Incoming v0 < stored v1:
  -> stale; không ghi lùi
```

### Dùng upsert có điều kiện để chặn phiên bản cũ

Trong PostgreSQL có thể:

```sql
INSERT INTO window_results (
    tenant_id, customer_id, window_start, window_end,
    output_version, event_count, total_cents,
    final_flag, payload_hash
)
VALUES (
    :tenant_id, :customer_id, :window_start, :window_end,
    :output_version, :event_count, :total_cents,
    :final_flag, :payload_hash
)
ON CONFLICT (tenant_id, customer_id, window_start, window_end)
DO UPDATE SET
    output_version = EXCLUDED.output_version,
    event_count    = EXCLUDED.event_count,
    total_cents    = EXCLUDED.total_cents,
    final_flag     = EXCLUDED.final_flag,
    payload_hash   = EXCLUDED.payload_hash
WHERE EXCLUDED.output_version > window_results.output_version;
```

Đây là **version guard** cho thao tác update, không phải toàn bộ giao thức. Khi một write không làm thay đổi hàng, caller **không biết** ngay nguyên nhân là stale, replay hay same-version conflict nếu chỉ dựa vào số hàng affected. Cần **đọc/đối soát dưới mức nhất quán phù hợp hoặc xử lý trong transaction**, phân loại trường hợp bằng version và canonical payload/hash. Không được tự coi “0 rows affected” là success của đúng nội dung.

### Tính nguyên tử và race ở cùng một result key

Giả sử hai worker cùng gửi v2 và v3. Nếu cả hai dùng một giao thức conditional write atomically trên khóa cùng backend, v2 đến sau v3 không được ghi lùi. Nhưng chuỗi `SELECT currentVersion` rồi `UPDATE` thông thường ở hai transaction tách rời có thể race. Cần dùng câu lệnh atomic/optimistic locking, phiên bản so sánh ở DB hoặc ownership single-writer phù hợp.

**Định nghĩa version:** output version phải ổn định khi retry/restore. Không lấy `System.currentTimeMillis()` làm phiên bản mới mỗi lần replay vì bản gửi lại có thể đè kết quả mới. Nếu engine có changelog sequence, phải lưu sequence/state cùng checkpoint hoặc thiết kế một result version bền tương ứng.

## 8. Chiến lược B: Transaction gộp kết quả và dedup marker trong cùng database

Đối với thao tác **không lũy đẳng tự nhiên** như tăng số dư theo giao dịch, có thể dùng một bảng **inbox/processed operations** với unique key. Điều kiện quyết định: **ghi marker và áp tác động nằm trong cùng transaction**, để không tồn tại trạng thái “đã đánh dấu xử lý nhưng chưa áp” hoặc “đã áp nhưng mất dấu xử lý” sau commit/rollback.

Ví dụ lược đồ minh họa PostgreSQL:

```sql
CREATE TABLE processed_operations (
    tenant_id       TEXT NOT NULL,
    operation_type  TEXT NOT NULL,
    operation_id    TEXT NOT NULL,
    canonical_hash  TEXT NOT NULL,
    committed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_type, operation_id)
);

CREATE TABLE account_balances (
    tenant_id      TEXT NOT NULL,
    account_id     TEXT NOT NULL,
    balance_cents  BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, account_id)
);
```

Một giao thức:

```text
BEGIN TRANSACTION

  INSERT processed_operations(K, canonicalHash)
    ON CONFLICT DO NOTHING

  Nếu INSERT vừa thành công:
      UPDATE account_balances
        SET balance_cents = balance_cents + amount
        WHERE businessKey = ...
      kiểm 1 hàng, ràng buộc overflow và các điều kiện
      COMMIT

  Nếu K đã tồn tại:
      đọc stored canonicalHash trong transaction phù hợp
      cùng hash/payload: replay -> không cộng lần nữa
      khác hash/payload: CONFLICT -> rollback/return conflict

COMMIT hoặc ROLLBACK toàn bộ thay đổi liên quan
```

Với cùng `K` đang được hai transaction chèn đồng thời, **unique constraint + conflict handling** trên database chịu trách nhiệm phân xử; không thực hiện một kiểm `SELECT exists` ngoài transaction rồi cho cả hai worker cộng tiền.

### Điểm đúng của giao dịch

- Nếu cập nhật balance thất bại, **rollback** cũng hủy marker mới: retry vẫn có thể thử lại.
- Nếu cả marker và balance commit, retry gặp marker sẽ không cộng tiền lần nữa.
- Nếu client timeout trong lúc commit, **trạng thái không rõ**; retry cùng `K` phải tra marker/receipt và không nhân tác động.
- Nếu operation đến với cùng `K` nhưng payload khác, không được tự coi đó là duplicate hợp lệ.

**Điều kiện bổ sung:** transaction chỉ bảo vệ phần trong **cùng database và phạm vi isolation/durability đã cam kết**. Nếu sau commit còn gửi email hoặc cập nhật hệ thống khác, tác động ấy **không tự được rollback cùng DB**. Dùng transactional outbox hoặc giao thức đối tác tương ứng.

### Bảo vệ overflow và các bất biến nghiệp vụ

Tổng tiền bằng `BIGINT` có thể overflow hoặc vi phạm điều kiện saldo. Một transaction không biến phép tính sai thành đúng. Hãy kiểm số âm/số dư tối thiểu/giới hạn số nguyên theo hợp đồng; với PostgreSQL, lỗi numeric overflow cần làm transaction thất bại. Nếu chuyển tiền giữa A và B, hai cập nhật và ledger cần **cùng transaction** hoặc một giao thức phân tán có đối soát; chỉ atomic per-account không giữ bất biến chuyển khoản.

## 9. Java 17: mô phỏng hiệu lực lũy đẳng và kết quả retry

Mã này là **mô hình đơn JVM, trong RAM** để kiểm logic idempotency. Nó cố tình **không gọi bản thân là durable implementation**: sau khi tiến trình chết, `Map` và số dư biến mất. Một database thực phải áp các phép cập nhật và marker trong **một transaction bền**; mã demo chỉ giúp học cách phân loại `APPLIED`, `REPLAY` và `CONFLICT` với cùng operation key.

### Mô hình khóa, payload, receipt

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

record OperationKey(String tenantId, String operationType,
                    String operationId) {}
record BalanceKey(String tenantId, String accountId) {}
record CreditCommand(OperationKey key, BalanceKey account,
                     long amountCents) {}
record CanonicalCredit(BalanceKey account, long amountCents) {}

enum OutcomeKind { APPLIED, REPLAY, CONFLICT }
record ApplyReceipt(OutcomeKind kind, OperationKey key,
                    long balanceCents) {}
```

### Một store đơn luồng có kiểm conflict

```java
final class InMemoryIdempotentCredit {
    private final Map<OperationKey, CanonicalCredit> committed =
        new HashMap<>();
    private final Map<BalanceKey, Long> balances =
        new HashMap<>();

    // synchronized chỉ giúp phối hợp những thread trong MỘT JVM.
    synchronized ApplyReceipt apply(CreditCommand command) {
        Objects.requireNonNull(command, "command");
        OperationKey key = Objects.requireNonNull(
            command.key(), "operation key"
        );
        BalanceKey account = Objects.requireNonNull(
            command.account(), "account"
        );
        if (key.tenantId() == null || key.tenantId().isBlank()
                || key.operationType() == null
                || !key.operationType().equals("CREDIT")
                || key.operationId() == null
                || key.operationId().isBlank()
                || account.tenantId() == null
                || account.tenantId().isBlank()
                || account.accountId() == null
                || account.accountId().isBlank()
                || !key.tenantId().equals(account.tenantId())
                || command.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid credit");
        }

        CanonicalCredit payload = new CanonicalCredit(
            account, command.amountCents()
        );
        CanonicalCredit previous = committed.get(key);
        if (previous != null) {
            long balance = balances.getOrDefault(account, 0L);
            return new ApplyReceipt(
                previous.equals(payload)
                    ? OutcomeKind.REPLAY : OutcomeKind.CONFLICT,
                key, balance
            );
        }

        long current = balances.getOrDefault(account, 0L);
        long next = Math.addExact(current, command.amountCents());
        // Các kiểm tra nghiệp vụ phải hoàn tất TRƯỚC khi sửa state.
        balances.put(account, next);
        committed.put(key, payload);
        return new ApplyReceipt(OutcomeKind.APPLIED, key, next);
    }

    synchronized long balanceOf(BalanceKey account) {
        return balances.getOrDefault(account, 0L);
    }

    synchronized int uniqueOperations() {
        return committed.size();
    }
}
```

Mô phỏng retry:

```java
OperationKey op = new OperationKey("T1", "CREDIT", "e-100");
BalanceKey account = new BalanceKey("T1", "KH01");
InMemoryIdempotentCredit sink = new InMemoryIdempotentCredit();

ApplyReceipt first = sink.apply(
    new CreditCommand(op, account, 1000)
);
ApplyReceipt repeated = sink.apply(
    new CreditCommand(op, account, 1000)
);
ApplyReceipt conflicting = sink.apply(
    new CreditCommand(op, account, 1500)
);

if (first.kind() != OutcomeKind.APPLIED
        || repeated.kind() != OutcomeKind.REPLAY
        || conflicting.kind() != OutcomeKind.CONFLICT
        || sink.balanceOf(account) != 1000L
        || sink.uniqueOperations() != 1) {
    throw new AssertionError("Idempotency contract violated");
}
```

**Giới hạn demo:**

- `synchronized` không cung cấp durability, distributed consensus, transaction hoặc idempotency sau restart. Khi crash ở giữa hai lần ghi `Map`, RAM không còn đáng tin.
- `REPLAY` trả về **số dư hiện tại** để quan sát, không phải biên lai cố định của lần commit đầu. Production nên trả **stable operation receipt** (hoặc commit reference) khi replay; số dư có thể thay đổi do những giao dịch khác.
- Cùng `operationId` nhưng khác payload được gắn `CONFLICT` chứ không ghi; production phải ghi metric/audit và trả lỗi phù hợp, không tự coi conflict là thành công.
- Mã chỉ minh họa `CREDIT` dương với số dư `long`; debit, multi-account, overdraft rules, currency và concurrency liên hệ nhiều khóa cần transaction/invariant riêng.
- `Math.addExact` giúp phát hiện overflow trước khi cập nhật, nhưng code không kiểm đủ business policy cho một hệ thanh toán thực.
- Marker lưu mãi trong `HashMap` sẽ tăng vô hạn; production cần retention/archival thích hợp với replay horizon và business audit.

## 10. Java 17 + JDBC: phối hợp commit marker và side effect trong transaction

Ví dụ tiếp theo trình bày **mẫu thực thi** với JDBC, trong đó **người gọi đã cung cấp** `DataSource` và lược đồ PostgreSQL ở mục 8. Để giảm ambiguity, các exception JDBC được ném lên caller; không nuốt lỗi rồi coi chunk/sự kiện thành công. Mã sau minh họa **đường operation mới**; nhánh duplicate kiểm payload cần bổ sung như phần diễn giải.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

final class JdbcCreditSink {
    private final DataSource dataSource;

    JdbcCreditSink(DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }

    boolean applyOnce(
            String tenantId, String eventId,
            String accountId, long amountCents,
            String canonicalHash) throws SQLException {
        if (tenantId == null || tenantId.isBlank()
                || eventId == null || eventId.isBlank()
                || accountId == null || accountId.isBlank()
                || canonicalHash == null || canonicalHash.isBlank()
                || amountCents <= 0) {
            throw new IllegalArgumentException("Invalid credit");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement ps = c.prepareStatement(
                    "INSERT INTO processed_operations "
                  + "(tenant_id,operation_type,operation_id,canonical_hash) "
                  + "VALUES (?, 'CREDIT', ?, ?) "
                  + "ON CONFLICT DO NOTHING")) {
                    ps.setString(1, tenantId);
                    ps.setString(2, eventId);
                    ps.setString(3, canonicalHash);
                    inserted = ps.executeUpdate();
                }

                if (inserted == 0) {
                    // Không tự coi mọi duplicate là hợp lệ:
                    String storedHash;
                    try (PreparedStatement ps = c.prepareStatement(
                        "SELECT canonical_hash FROM processed_operations "
                      + "WHERE tenant_id = ? AND operation_type = 'CREDIT' "
                      + "AND operation_id = ?")) {
                        ps.setString(1, tenantId);
                        ps.setString(2, eventId);
                        try (ResultSet rs = ps.executeQuery()) {
                            if (!rs.next()) {
                                throw new SQLException(
                                    "Marker not visible; retry safely"
                                );
                            }
                            storedHash = rs.getString(1);
                        }
                    }
                    if (!canonicalHash.equals(storedHash)) {
                        throw new SQLException(
                            "SAME_ID_DIFFERENT_PAYLOAD"
                        );
                    }
                    c.commit();
                    return false; // REPLAY: không cộng số dư.
                }

                int updated;
                try (PreparedStatement ps = c.prepareStatement(
                    "UPDATE account_balances "
                  + "SET balance_cents = balance_cents + ? "
                  + "WHERE tenant_id = ? AND account_id = ?")) {
                    ps.setLong(1, amountCents);
                    ps.setString(2, tenantId);
                    ps.setString(3, accountId);
                    updated = ps.executeUpdate();
                }
                if (updated != 1) {
                    throw new SQLException(
                        "Missing account or unexpected update count"
                    );
                }
                c.commit(); // Marker + balance cùng một transaction.
                return true; // APPLIED.
            } catch (SQLException | RuntimeException error) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

### Phạm vi bảo đảm của ví dụ JDBC

1. Câu lệnh `ON CONFLICT DO NOTHING` là cú pháp **PostgreSQL** và phụ thuộc unique constraint của bảng `processed_operations`. Database khác có cú pháp/locking/isolation khác.
2. `canonicalHash` phải được tính **từ cùng payload canonical** (tenant/account/amount/currency/schema version...) ở caller. Nếu chỉ hash `eventId`, payload conflict sẽ không được phát hiện. Với nghiệp vụ nhạy cảm, hash collision/schema canonicalization cũng cần policy rõ.
3. Marker và `UPDATE account_balances` ở **cùng connection/transaction**. Nếu update không đủ một hàng hoặc lỗi overflow, rollback hủy marker.
4. Hai transaction cạnh tranh cùng unique key sẽ được giải quyết theo cơ chế conflict/locking của PostgreSQL; cần test dưới isolation đã cấu hình, đặc biệt với timeout hoặc transaction abort.
5. `c.commit()` có thể ném lỗi khi outcome **không rõ**. Caller phải retry **cùng operation key**, tra marker/receipt nếu cần; không tạo ID mới và không giả định rollback đã chắc chắn xảy ra.
6. Mã trả boolean thay vì receipt bền là giản lược; production nên lưu/đọc `commitRef`, original canonical payload/version và có cách phản hồi stable replay.
7. Không có checkpoint nguồn trong transaction này. Nếu checkpoint ở broker ngoài DB, replay vẫn có thể xảy ra; marker giúp bảo vệ **tác động số dư**, nhưng bảo đảm nguồn→DB còn phụ thuộc offset/ack và retention.
8. Một duplicate có thể cùng hash nhưng nguồn gửi lại payload khác do collision hoặc bug canonicalization. Bài chỉ minh họa; hệ yêu cầu đối soát chặt có thể cần so các trường canonical thực.

**Phân biệt:** transaction làm nhiều thao tác trong một DB nguyên tử; idempotency marker làm thao tác **lặp lại** không tăng tác động. Cần cả hai khi hiệu lực cần giữ là tăng số dư bằng một sự kiện.

## 11. Khi kết quả và tiến độ ở cùng DB: commit nguyên tử

Một trường hợp thuận lợi là **output và checkpoint đều thuộc cùng database có transaction**. Khi đó có thể đưa chúng vào cùng một transaction để loại bỏ cửa sổ “output đã commit nhưng checkpoint chưa commit” trong phạm vi DB ấy.

```text
BEGIN TRANSACTION
  kiểm tra checkpoint (runId, nextOffset, version)
  ghi output chính và nhánh rejected bắt buộc
  kiểm số lượng/khóa/nhánh lỗi theo hợp đồng
  nâng progress từ from lên to bằng CAS/conditional update
COMMIT

COMMIT thành công:
  output + progress cùng bền trong DB

ROLLBACK:
  output + progress cùng không được công bố
```

Lược đồ minh họa:

```sql
CREATE TABLE batch_progress (
    run_id            TEXT PRIMARY KEY,
    source_snapshot   TEXT NOT NULL,
    transform_version TEXT NOT NULL,
    next_offset       BIGINT NOT NULL,
    checkpoint_epoch  BIGINT NOT NULL,
    CHECK (next_offset >= 0)
);

CREATE TABLE canonical_payments (
    run_id        TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    account_id    TEXT NOT NULL,
    amount_cents  BIGINT NOT NULL,
    PRIMARY KEY (run_id, event_id)
);
```

Trong transaction, sau khi ghi toàn bộ output tương ứng, nâng progress có điều kiện:

```sql
UPDATE batch_progress
SET next_offset = :to_offset,
    checkpoint_epoch = checkpoint_epoch + 1
WHERE run_id = :run_id
  AND next_offset = :from_offset
  AND checkpoint_epoch = :expected_epoch
  AND source_snapshot = :expected_snapshot
  AND transform_version = :expected_transform_version;
```

Phải kiểm **đúng một hàng được cập nhật** rồi mới commit. Nếu worker khác đã nâng checkpoint, task hiện tại phải rollback hoặc reconcile; không overwrite checkpoint bằng offset cũ hay nhảy qua những chunk chưa xác nhận.

### Bản ghi bị lọc và rejected cũng có trách nhiệm

Một chunk có 100 input không nhất thiết tạo 100 output. Nếu 90 hợp lệ, 8 bị reject và 2 được dedup, checkpoint chỉ có thể qua toàn chunk khi:

- 90 sự kiện đã tạo tác động hợp lệ hoặc kết quả gộp đúng theo grain.
- 8 bản lỗi được lưu vào nhánh rejected/quarantine nếu contract yêu cầu.
- Hai lượt giao lại đã được phân loại bằng identity đúng; không biến chúng thành hai tác động mới.
- Các số đếm và trạng thái không có **hàng nào chưa giải quyết**.

Nếu nhánh rejected ở **database khác**, transaction trên DB chính không thể bảo vệ nhánh ấy; cần một cơ chế phối hợp khác, ví dụ ghi rejected intent vào outbox trong DB rồi phát đến nơi nhận, hoặc chỉ nâng tiến độ khi cả hai hệ xác nhận theo protocol được thiết kế.

### Sự khác nhau giữa atomic DB commit và exactly-once toàn pipeline

Commit chung bảo đảm output + progress **ở DB đó** có hiệu lực cùng nhau. Nếu nguồn là một broker khác không nằm trong transaction, offset ở broker có thể vẫn cũ và dữ liệu được gửi lại; sink cần key/marker phù hợp hoặc logic transaction bảo vệ replay. Nếu ngoài DB còn gọi API thanh toán, DB commit không tự rollback API khi xảy ra lỗi. **Không gắn nhãn exactly-once toàn hệ thống từ một transaction cục bộ.**

## 12. Khi nhiều nơi ghi không chia sẻ transaction

Một pipeline có thể cần đồng thời:

```text
Input event
   |
   +--> DB projection
   |
   +--> Analytics warehouse
   |
   +--> Message broker topic
   |
   +--> HTTP notification
   |
   +--> Checkpoint store
```

Gọi tất cả API theo thứ tự rồi dùng một biến `success=true` ở cuối **không tạo commit nguyên tử**. Nếu DB thành công nhưng HTTP timeout hoặc warehouse chưa commit, hệ thống đang ở trạng thái **một phần đã hoàn tất**. Có ba nhóm giải pháp:

| Chiến lược | Khi phù hợp | Đánh đổi |
|---|---|---|
| **Distributed transaction / 2PC** | Các thành phần tham gia thực sự hỗ trợ cùng giao thức | Phức tạp, phụ thuộc availability, coordinator và backend; HTTP thông thường không tham gia |
| **Transactional outbox + idempotent consumers** | Ghi DB và phát event tới hệ khác sau đó | Delivery có thể lặp; consumer phải dedup, trạng thái hội tụ theo thời gian |
| **Staging + manifest hoặc saga/reconciliation** | File, warehouse, API nhiều hệ | Có thể có trạng thái trung gian; cần commit marker, retry/compensation rõ |

Không giả định mọi database, broker và object store hỗ trợ cùng loại transaction hay cùng isolation. Cơ chế **exactly-once** của một broker có thể chỉ bao gồm các message trong broker và offset được gửi vào transaction ấy; database ngoài broker vẫn là một hệ khác.

### Hai đích ghi: trường hợp một nhánh thành công

Giả sử một order đã được insert vào DB nhưng request gửi sự kiện `OrderReady` lên broker bị timeout. Nếu cứ rollback **logic Java** và insert lại order với ID mới, DB có thể chứa hai order. Cách an toàn thường là **ghi order và outbox intent cùng transaction DB**, rồi worker phát outbox cho đến khi broker xác nhận theo contract; consumer dùng stable message ID để xử lý bản gửi lại.

Nếu thao tác đã phát là **không thể đảo ngược**, như chuyển tiền qua bên thứ ba, saga compensation không đơn giản là “xóa row” ở DB. Có thể cần một **bút toán đảo** hoặc API hoàn tiền idempotent độc lập, theo audit và quy định nghiệp vụ.

## 13. Transactional outbox: commit ý định phát cùng dữ liệu gốc

Mẫu **transactional outbox** giải quyết tình huống: cập nhật dữ liệu trong DB **và** phát một thông điệp tới hệ khác, nhưng DB và broker không chia sẻ transaction.

### Giao thức

```text
Transaction DB:
  [validate + dedup inbound operation]
  [update business state / projection]
  [INSERT outbox message với stable messageId]
  COMMIT
           |
           v
Background publisher đọc outbox chưa được xác nhận
  -> gửi broker với stable messageId
  -> broker ack theo contract
  -> mark outbox delivered trong DB

Nếu crash sau broker ack trước mark-delivered:
  -> message có thể được gửi lại
  -> consumer bắt buộc idempotent
```

Trong sơ đồ, “background publisher” là **một thành phần trong hệ thống mà người học cần tự triển khai/vận hành**; bài không yêu cầu tạo job nền trong phiên làm việc này.

### Lược đồ outbox ví dụ

```sql
CREATE TABLE outbox_messages (
    message_id      TEXT PRIMARY KEY,
    aggregate_key   TEXT NOT NULL,
    event_type      TEXT NOT NULL,
    payload_json    JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at    TIMESTAMPTZ
);
```

Khi xử lý `PAYMENT_CAPTURED`, insert `business state` và `outbox_messages` **cùng transaction**. `message_id` cần ổn định theo operation/aggregate version; không sinh UUID mới mỗi lần replay của cùng tác động. Với nhiều lần thay đổi hợp lệ cùng một entity, phải có ID phân biệt từng change.

### Vì sao publisher vẫn có thể phát lặp?

```text
1. Publisher gửi message M
2. Broker đã nhận, trả ACK
3. Publisher crash TRƯỚC khi delivered_at được lưu
4. Restart -> thấy M chưa delivered -> gửi M lần hai
```

Outbox bảo vệ việc **không bỏ quên ý định phát sau DB commit**, với điều kiện outbox được lưu bền và publisher tiếp tục retry. Nó **không bảo đảm broker chỉ thấy đúng một delivery**; consumer/sink cần inbox/idempotent update.

Nếu nhiều publisher đọc cùng outbox, cần claim/lease hoặc row locking phù hợp; một lease hết hạn không mặc nhiên hủy tác vụ remote. Có thể dùng claim có version/fencing, retry theo stable key và lưu trạng thái commit đúng. Với cùng aggregate cần order, phải giữ `aggregateVersion`/sequence hoặc khóa partition phù hợp; nhiều publisher không tự bảo đảm arrival order.

### Outbox không thay thế trạng thái của cả workflow

Một outbox record được `delivered_at` đánh dấu chỉ nói rằng publisher đã nhận được **ACK theo hợp đồng broker**, không có nghĩa downstream đã tính xong warehouse hay gửi email. Nếu nghiệp vụ cần xác nhận end-to-end, phải có **ack workflow** hoặc trạng thái consumer theo messageId/operationId để theo dõi kết quả cuối.

## 14. Transactional inbox: consumer xử lý lại không nhân tác động

Phía nhận broker có thể dùng **inbox pattern**:

```text
Receive message M (at-least-once)
  |
  v
BEGIN DB TRANSACTION
  insert inbox marker (consumerName, messageId)
  nếu marker mới:
      apply business projection / state update
  nếu marker đã có:
      verify payload/version; không apply lại
COMMIT
  |
  v
Ack broker / commit source offset
```

Nếu crash sau DB commit nhưng trước broker ACK, message M được giao lại; marker đã bền giúp tránh cộng lần hai. Nếu crash trước DB commit, marker lẫn tác động bị rollback nên retry có thể áp đúng một lần. **Đây là nơi quyết định nhất quán:** marker và tác động phải nằm trong **cùng transaction**.

### Namespace inbox theo consumer

Một message có thể cần được xử lý **mỗi consumer riêng đúng một lần**. Vì vậy key có thể là `(consumerName,messageId)` thay vì `messageId` toàn cục. Nếu `BillingProjection` và `FraudAnalytics` đều cần cùng message, marker của consumer này không được ngăn consumer kia xử lý.

### Retention inbox

Xóa marker sau 1 giờ trong khi broker có thể replay dữ liệu 7 ngày sẽ tạo lỗ hổng. Retention phải căn cứ vào log retention, thời gian offline tối đa, backfill, cách purge và yêu cầu audit; nếu marker được purge, phải có **cơ chế snapshot/cutoff** khác bảo vệ những thao tác cũ. Không đưa ra TTL tùy ý chỉ để giảm RAM/DB size rồi tuyên bố chống replay vô hạn.

## 15. Message broker: transaction có giới hạn phạm vi

Ví dụ một ứng dụng đọc từ một topic, transform rồi ghi sang một topic khác. Một số broker như Kafka hỗ trợ transactional producer và phối hợp offset trong transaction, với cấu hình và hợp đồng consumer tương thích. Điều này giúp tránh việc **message output được công bố nhưng input offset không commit cùng trong broker** theo protocol cụ thể.

Tuy nhiên:

- Transaction của broker **không tự bao gồm** một `UPDATE PostgreSQL` hoặc HTTP side effect.
- Consumer cần đúng isolation/visibility để không đọc kết quả của transaction đã bị abort.
- Retry/rebalance/fencing producer epoch ảnh hưởng transaction; các trường hợp crash phải được test.
- Một event có thể tạo nhiều output khi `flatMap` hoặc join; “exactly-once effect” vẫn cần định nghĩa **grain của output**.
- Transaction marker bền trong broker không làm sửa sai **duplicate event nghiệp vụ** do producer upstream phát hai ID khác nhau cho cùng thao tác.

Khi ghi từ stream vào database, có thể dùng idempotent sink theo key/commit version hoặc inbox transaction của DB; không thể coi mỗi offset/partition ID là khóa nghiệp vụ vĩnh viễn nếu dữ liệu có thể được **backfill từ nguồn khác**.

### Không nhầm thứ tự offset với thứ tự cập nhật entity

Offset tăng **trong một partition** mô tả thứ tự lưu ở broker; không bảo đảm event-time hoặc entity revision tăng nếu producer gửi out-of-order hay nhiều nguồn cùng thay đổi entity. Sink CDC nên kiểm revision/sequence, tombstone và full after-image/delta contract; không “last arrival wins” dựa vào worker nào ghi cuối.

## 16. Object storage, file output và publish manifest

Đối với batch ghi nhiều file hoặc part trên object storage, lũy đẳng thường đạt bằng cách **tách tạo dữ liệu và công bố dữ liệu**:

```text
Input snapshot S1
  |
  +-> task 0: write staging/S1/part-000-v3
  +-> task 1: write staging/S1/part-001-v3
  +-> task 2: write staging/S1/part-002-v3
                     |
                     v
          validate count/checksum/version
                     |
                     v
      publish manifest S1 COMMITTED
                     |
                     v
      reader chỉ đọc parts từ manifest committed
```

Các tên part cần ổn định theo run/chunk/attempt hoặc có commit protocol phân giải task attempts; **không để consumer đọc mọi file trong staging** vì file của lần retry/attempt thất bại có thể còn nằm đó.

### “Ghi file thành công” là mốc nào?

Một số ngữ nghĩa khác nhau:

- Ghi vào `BufferedWriter` hoặc upload từng part **chưa phải** publish file hoàn chỉnh.
- Đóng stream hoặc gọi `flush` không luôn tương đương fsync/durability sau mất điện của local filesystem.
- Đối với object store, cần bám **API commit/conditional put, version, ETag/checksum và visibility semantics** của nền tảng.
- Rename từ file tạm sang file đích có thể atomic trong những điều kiện filesystem nhất định, **không mặc nhiên** atomic qua nhiều filesystem hoặc giống object store.
- Manifest/commit marker giúp reader thấy tập output thống nhất nếu **tất cả reader tuân thủ giao thức đó**.

Với chiến lược publish immutable version, khi retry cùng run có thể **phát hiện manifest đã commit và kiểm checksum**, rồi trả receipt cũ. Nếu cùng run key nhưng manifest chỉ tới dữ liệu khác, báo **CONFLICT**, không âm thầm overwrite một snapshot đã công bố.

### Backfill và thay thế toàn bộ bảng

Một lần backfill có thể cần xuất phiên bản kết quả mới thay vì append hàng vào snapshot cũ. Có thể publish `reportVersion=v2` rồi chuyển con trỏ active từ v1 sang v2 bằng một thao tác atomic/conditional update thích hợp ở metadata store. Nếu con trỏ active được cập nhật trước khi tất cả part v2 có thể đọc, reader thấy output thiếu. **Giữ version cũ cho rollback** theo retention và quyền truy cập.

## 17. Streaming window, CDC và join: idempotency không chỉ là insert một lần

Trong streaming, kết quả hợp lệ **có thể cần cập nhật nhiều lần**:

```text
Window [10:00,10:05):
  v1 INITIAL: 3 events, 5000 cents
  v2 UPDATE : 4 events, 8000 cents (late event)
  v3 FINAL  : 4 events, 8000 cents
```

Một sink “chỉ nhận insert đầu tiên theo window key, bỏ tất cả bản sau” **không đúng** vì nó bỏ late update. Một sink “append mọi message rồi cộng” cũng sai. Cần **versioned UPSERT**/changelog:

```text
key = (tenant, customer, windowStart, windowEnd)
if incomingVersion > currentVersion:
    replace result atomically
else if incomingVersion == currentVersion:
    if payload equal -> REPLAY
    else -> CONFLICT
else:
    STALE; không ghi lùi
```

### Update và DELETE của entity

Đối với full after-image theo `entityId` và `revision`:

| Dữ liệu đến | Xử lý |
|---|---|
| Revision mới hơn | Apply state mới, retraction contribution cũ nếu cần |
| Revision cũ hơn | STALE, không ghi lùi |
| Cùng revision, cùng change ID/payload | REPLAY |
| Cùng revision, payload khác | CONFLICT |
| DELETE revision mới | Xóa entity visible state nhưng giữ tombstone/version fence cần thiết |

**Tombstone rất quan trọng:** nếu DELETE revision 7 đã xóa một entity, một UPSERT revision 6 được giao lại sau đó không được làm entity hồi sinh. Nếu xóa sạch mọi metadata revision ngay sau DELETE, sink có thể coi UPSERT cũ là dữ liệu mới.

Với delta/patch không giao hoán, không được chỉ giữ revision cao nhất rồi bỏ mọi revision trung gian; phải có xử lý gap, replay và state transition đúng thứ tự. Với temporal/as-of join, version của bảng reference cũng phải được giữ để tái lập hoặc sửa đóng góp lịch sử.

### Bù trừ aggregate khi thay đổi group/window

Giả sử một order đang đóng góp `1000` cent cho nhóm BOOK, sau update chuyển thành `1500` cent cho MEDIA:

```text
sum[BOOK]  -= 1000
sum[MEDIA] += 1500
entityState[order] = new after-image/revision
```

Ba thao tác logic này cần **một consistency boundary** hoặc changelog có khả năng replay/reconcile. Nếu chỉ áp update MEDIA rồi crash trước khi rút BOOK, báo cáo bị nhân. Transaction chung, một keyed state transition được checkpoint nhất quán cùng output changelog hoặc cơ chế bù trừ được thiết kế là những lựa chọn hợp lệ tùy runtime.

### Join N:M và output identity

Một purchase có thể ghép với nhiều reference hợp lệ nếu join N:M. Khóa output `purchaseId` đơn lẻ sẽ gộp **các cặp match thật**; phải dùng identity theo cặp hoặc một grain khác do nghiệp vụ quy định. Ngược lại, nếu join được kỳ vọng N:1 mà dimension có duplicate key, không nên “chữa” bằng cách nhận một row ngẫu nhiên; đó là lỗi data contract phải phát hiện.

## 18. Phân tán: hai worker cùng ghi, CAS và fencing

Với một cluster, sở hữu state có thể chuyển khi rebalance hoặc rescale:

```text
epoch 7: worker A sở hữu partition P, đang ghi v5
coordinator cấp lại P
epoch 8: worker B sở hữu P, đã ghi v6

worker A hồi phục sau pause dài, muốn ghi v5
-> sink phải từ chối stale epoch/version.
```

Chỉ đặt `isLeader=false` trong RAM của A không đủ, vì A có thể tạm ngừng và không nhận cập nhật. Sink/state store cần **fencing token/owner epoch** hoặc conditional write để bảo vệ stale writer tại ranh giới commit. Với nhiều partition, có thể phải lưu epoch và offset/checkpoint theo partition; tránh lấy offset lớn nhất rồi bỏ qua một partition chưa hoàn tất.

### Hai điều kiện riêng

1. **Ownership/fencing:** chỉ owner epoch hợp lệ được tác động lên state/output trong phạm vi cần bảo vệ.
2. **Idempotency/business version:** dù cùng owner, replay và revision cũ vẫn không được nhân/ghi lùi tác động.

Một hệ có fencing nhưng không có event dedup vẫn có thể xử lý lại cùng event sau crash trong **owner epoch mới** và cộng tiền hai lần. Ngược lại, có marker dedup nhưng thiếu fencing, worker cũ có thể overwrite một bản snapshot mới của cùng `resultKey` nếu marker và output không cùng consistency boundary.

### Giới hạn phạm vi distributed transaction

Giao thức transaction nhiều node có thể yêu cầu consensus/locking; nếu network partition khiến không biết ai là chủ, một hard invariant có thể buộc hệ **tạm từ chối ghi** thay vì chấp nhận hai owner. Một distributed lock với TTL không tự chứng minh tác vụ cũ đã bị hủy ở remote. Khi cần tuyệt đối ngăn stale write, phải kiểm epoch ở nơi ghi có hiệu lực.

## 19. Backpressure, quota và retention là một phần của bảo đảm kết quả

Không thể giữ một kết quả đúng nếu retry queue, outbox, idempotency markers hoặc state chưa commit liên tục phình mà không có giới hạn. Tuy nhiên, “hết RAM thì drop” làm mất dữ liệu và phá hợp đồng đã cam kết. Cần chọn quota và hành vi khi đầy:

| Tài nguyên | Hạn mức phù hợp | Khi đạt giới hạn |
|---|---|---|
| Lệnh ghi sink in-flight | `maxInFlightRequests`, số connection | Chờ/backpressure hoặc từ chối có thể retry |
| Queue task đang chờ | Số phần tử + bytes + tuổi chờ | Pause nguồn, giữ offset/retry bền |
| Outbox chưa phát | Số message, bytes, oldest age | Tăng cảnh báo, điều tiết producer, mở rộng publisher trong phạm vi order |
| Inbox/dedup state | Số marker, bytes, retention | Archival/purge theo replay horizon có chứng minh |
| Window/keyed state | Key cardinality, window TTL, checkpoint bytes | Dọn sau thời hạn đúng; không xóa cửa sổ còn nghĩa vụ late event |
| Join pending | Per-key count/bytes, event-time deadline | Backpressure, spill, unmatched/correction path |
| Batch output staging | Dung lượng đĩa/object, chunk attempts | Fail an toàn, dọn attempts cũ sau commit marker |
| UNKNOWN_COMMIT requests | Số request chưa đối soát, tuổi | Reconcile/idempotent retry; không gửi vô hạn |

### Giới hạn đồng thời của async sink

Một `Semaphore(20)` có thể giới hạn số **request đang chờ kết quả**, nhưng chỉ nếu permit được giữ **đến khi stage thực sự hoàn tất theo giao thức**. Nếu gọi `writeAsync()` rồi thả permit ngay, số remote request có thể vượt 20 dù Java chỉ có vài thread.

Mặt khác, một future timeout phía client có thể hoàn tất trong khi server **vẫn đang chạy request**. Nếu cần hard cap remote, phải có hủy được xác nhận hoặc cơ chế remote nhận diện kết thúc/lease và quản lý trạng thái không rõ. Đừng đồng nhất “task Java đã hết hạn” với “tác động bên ngoài đã được rollback”.

### Retry có thể tạo bão tải

Giả sử sink commit được 1.000 operation/giây nhưng nhận 1.200 mới/giây cộng thêm 300 retry/giây. Backlog có thể tăng nhanh; tăng số thread để retry nhiều hơn không làm downstream đột nhiên xử lý được thêm. Nên:

- Giữ **retry budget** và retry có backoff/jitter.
- Dùng **stable operation ID**, không cấp ID mới mỗi attempt.
- Thực hiện **rate limit + concurrency limit + bounded queue** ở ranh giới downstream.
- Phân loại lỗi vĩnh viễn (invalid schema, same-ID conflict) để không retry vô ích.
- Theo dõi tuổi message chưa commit, chậm checkpoint và outbox backlog.
- Cân nhắc circuit breaker khi dependency đang suy giảm, với quy trình probe/recovery.

**Nếu sink overload, checkpoint/ack input không được đi qua những event chưa được xử lý bền**. Nếu nguồn không hỗ trợ pause và buffer bền không đủ, cần fail có kiểm soát và giữ quyền replay ở nguồn hơn là âm thầm mất dữ liệu.

## 20. Quan sát và đối soát: metric phải đo mức đã commit

| Metric | Ý nghĩa và hành động |
|---|---|
| `input_delivery_attempts` | Số lần nhận, bao gồm replay |
| `unique_business_events` | Số event nghiệp vụ duy nhất được chấp nhận theo identity |
| `sink_write_attempts` | Bao nhiêu request đã gửi xuống sink |
| `sink_committed_operations` | Bao nhiêu **operation key** đã commit có hiệu lực |
| `sink_replay_hits` | Retry được trả receipt cũ, không áp side effect lần nữa |
| `sink_payload_conflicts` | Cùng key nhưng nội dung khác; điều tra nguồn/version |
| `sink_unknown_commit_outcomes` | Số commit outcome chưa rõ vì timeout/network |
| `dedup_marker_entries` / `marker_oldest_age` | Tình trạng idempotency retention |
| `checkpoint_lag` / `source_offset_lag` | Khoảng đầu vào chưa được giải quyết an toàn |
| `outbox_pending_count` / `outbox_oldest_age` | Ý định phát chưa được ACK theo contract |
| `inbox_duplicate_count` | Message giao lại được xử lý không tạo tác động mới |
| `stale_version_writes` / `fenced_writes` | Worker/revision cũ cố ghi đè |
| `window_retractions` / `late_updates` | Output thay đổi do sự kiện muộn hoặc correction |
| `partial_chunk_commits` | Ghi chưa đủ một chunk cần reconcile |
| `sink_ack_latency_p95` / `backpressure_duration` | Hiệu năng thực tại ranh giới commit |
| `reconciliation_mismatches` | Kết quả sink khác bản tính lại từ snapshot/reference |

### Đừng lấy attempted làm committed

Một pipeline nhận 1.000 attempt, trong đó 100 là replay, 20 invalid và 880 lần đầu hợp lệ, **không mặc nhiên** có 1.000 tác động sink. Nếu 880 event được gộp thành 50 nhóm, output grain cũng không phải 880 hàng. Nên theo dõi **lượt giao, sự kiện hợp lệ duy nhất, thao tác đã commit và số kết quả có hiệu lực** như các đại lượng khác nhau.

Khi cần đối soát số liệu:

1. Chốt **cùng snapshot/cutoff** của nguồn, reference và biến đổi.
2. Định nghĩa event identity/dedup, đơn vị tiền, null và chính sách thời gian.
3. Tính **batch reference** theo đúng grain, kiểm count/sum và version.
4. So với sink theo **business/result key** và trạng thái mới nhất, không cộng mọi bản UPDATE/retry trong audit log.
5. Tách mismatch do thiếu input, duplicate effect, stale version, fan-out join, partial commit và late correction.
6. Lưu commitRef/checksum/manifest để tìm và sửa phần lệch một cách có thể chạy lại.

### Bất biến về nỗ lực và tác động

Trong một cửa sổ quan sát mà mỗi attempt được phân loại chính xác một lần:

\[
\mathrm{attempts}=
\mathrm{accepted}+\mathrm{rejected}
\]

chỉ đúng nếu các nhóm được định nghĩa rời nhau, cùng phạm vi/cutoff và không đếm lại attempt khi chuyển trạng thái. Một attempt được accepted vào queue **chưa chắc** đã tạo committed effect; nó có thể còn pending. Khi có replay, một committed effect có thể được liên kết với nhiều attempts. Không ép **`committed=attempts`** để đánh giá độ đầy đủ.

## 21. Ma trận kiểm thử: tiêm lỗi đúng tại ranh giới commit

Những bài kiểm thử chỉ chạy một lần với mạng khỏe sẽ bỏ sót lỗi nguy hiểm nhất: **kết quả thực tế đã commit nhưng client tưởng thất bại**, hoặc **tiến độ đã ghi mà output thực sự chưa bền**.

| Ca kiểm thử | Cách tạo | Kết quả bắt buộc |
|---|---|---|
| Operation lần đầu | `K1` + payload A | APPLIED đúng một lần |
| Retry cùng key/payload | Gửi `K1` + A nhiều lần | REPLAY/receipt cũ; không tăng state |
| Cùng key khác payload | `K1` + B | CONFLICT, không lấy bản mới tùy ý |
| Hai event cùng amount | `K1` và `K2` đều +1000 | Hai tác động hợp lệ, không dedup theo tiền |
| Hai worker cùng key | Gửi đồng thời `K1` qua hai thread/node | Unique constraint/transaction chỉ áp một lần |
| Overflow số tiền | Cộng vượt `long/BIGINT` | Transaction rollback, marker không báo đã áp |
| Crash trước sink | Tính xong trong RAM rồi kill | Replay; không bỏ dữ liệu |
| Timeout outcome không rõ | Server commit rồi cắt kết nối | Retry cùng key/tra marker; không cộng lại |
| Sink commit trước checkpoint | Kill sau sink ACK | Replay idempotent, không nhân output |
| Checkpoint trước sink | Mô phỏng cố tình thứ tự sai | Test chứng minh rủi ro mất kết quả; không dùng thiết kế đó |
| Partial chunk | Chỉ 73/100 output tồn tại | Không checkpoint toàn chunk; reconcile phần thiếu |
| Cùng DB transaction | Lỗi sau insert marker trước update balance | Rollback cả hai, retry áp đúng một lần |
| Same-version window output | v2 gửi lại | Không append kết quả mới hoặc ghi đè |
| Stale window output | v3 trước v2 | v2 không ghi lùi v3 |
| Same-version khác payload | v2(A) và v2(B) | CONFLICT |
| Late update | INITIAL → UPDATE → FINAL | Bảng trạng thái chỉ giữ tổng đúng bản mới nhất |
| DELETE rồi stale UPSERT | DELETE v7, nhận UPSERT v6 | Tombstone ngăn hồi sinh |
| Join N:M | Một purchase match nhiều dimension rows | Idempotency theo **cặp**, không làm mất match |
| Outbox crash sau broker ACK | Đã gửi, chưa mark-delivered | Có thể phát lại nhưng inbox không double-apply |
| Inbox crash trước DB commit | Marker và projection chưa commit | Retry xử lý bình thường |
| Inbox crash sau DB commit | Offset broker chưa commit | Redelivery không nhân projection |
| Mixed reference snapshot | Worker A dùng v1, B dùng v2 | Fail/rollback hoặc versioned output theo policy; không trộn ngầm |
| Manifest chưa publish | Part staging đã upload, marker thiếu | Consumer không đọc output chưa hoàn chỉnh |
| Hai attempt cùng chunk | Speculative execution/retry | Một phiên bản part/commit có hiệu lực |
| Worker cũ sau rebalance | Epoch 7 ghi sau epoch 8 | Fencing/conditional write chặn stale owner |
| Marker retention quá ngắn | Replay event sau khi marker bị xóa | Phát hiện lỗ hổng, cần bảo vệ bằng retention/snapshot khác |
| Backpressure | Sink chậm, queue đầy | Input chưa được ack, có retry hoặc fail an toàn |

### Kiểm thử ranh giới bằng Java 17

Các kiểu `OperationKey`, `BalanceKey`, `CreditCommand` và `InMemoryIdempotentCredit` ở mục 9 có thể được sử dụng để tạo một bài test xác định. Ví dụ:

```java
import java.util.concurrent.CompletableFuture;

InMemoryIdempotentCredit credits = new InMemoryIdempotentCredit();
OperationKey key = new OperationKey("T1", "CREDIT", "operation-77");
BalanceKey balanceKey = new BalanceKey("T1", "C77");
CreditCommand first = new CreditCommand(key, balanceKey, 500L);

// Mô phỏng caller gửi lại khi không nhận được receipt cũ.
ApplyReceipt applied = credits.apply(first);
ApplyReceipt retry = credits.apply(first);
if (applied.kind() != OutcomeKind.APPLIED
        || retry.kind() != OutcomeKind.REPLAY
        || credits.balanceOf(balanceKey) != 500L) {
    throw new AssertionError("Retry doubled the credit");
}

// Hai caller đồng thời thử áp cùng operation key.
OperationKey concurrentKey =
    new OperationKey("T1", "CREDIT", "operation-78");
CreditCommand concurrent =
    new CreditCommand(concurrentKey, balanceKey, 700L);

var a = CompletableFuture.supplyAsync(
    () -> credits.apply(concurrent)
);
var b = CompletableFuture.supplyAsync(
    () -> credits.apply(concurrent)
);
ApplyReceipt ar = a.join();
ApplyReceipt br = b.join();
if (credits.balanceOf(balanceKey) != 1200L
        || credits.uniqueOperations() != 2
        || (ar.kind() == OutcomeKind.APPLIED
            ? 1 : 0)
         + (br.kind() == OutcomeKind.APPLIED
            ? 1 : 0) != 1) {
    throw new AssertionError("Concurrent idempotency failed");
}
```

**Lưu ý:** `synchronized` chỉ chứng minh phối hợp hai task trong **một JVM đang chạy**, không thay thế unique constraint, transaction hay multi-worker fencing. Kiểm production cần dùng database thật, tạo transaction cạnh tranh, kill tiến trình ở các mốc commit, thử timeout trong lúc DB đã commit, restart với offset cũ và đối soát dữ liệu đích sau đó.

### Mô phỏng commit rồi mất ACK

Một harness kiểm thử thực tế nên có khả năng:

```text
1. Gửi operation K với stable payload P.
2. Sink thực hiện commit thật (DB transaction hoặc commit marker).
3. Test proxy cắt phản hồi để client thấy timeout.
4. Caller retry cùng K/P.
5. Sink trả receipt của commit trước, KHÔNG apply lại.
6. So business state + processed marker + audit log.
```

Nếu retry trả một receipt khác hoặc tổng tăng thêm, lũy đẳng chưa đúng. Nếu client đổi operation ID vì timeout, bài test cần báo lỗi hợp đồng caller. Cũng cần tiêm lỗi khi **commit đang dở**, vì việc client nhận timeout lúc ấy có thể mang nhiều kết quả hợp lệ tùy transaction đã commit hay rollback.

## 22. Cây quyết định chọn cơ chế ghi

| Tình huống | Lựa chọn thường phù hợp | Điều kiện và giới hạn |
|---|---|---|
| Một bảng state theo key/version | Conditional UPSERT/CAS | Có stable result key/version, phát hiện same-version conflict |
| Một thao tác tăng số dư và marker trên một DB | Transaction + unique inbox marker | Cả marker và side effect trong cùng transaction |
| Cùng DB ghi output và checkpoint | Một transaction với conditional checkpoint update | Phải chốt snapshot, kiểm affected rows và nhánh lỗi |
| DB phải phát sự kiện sang broker | Transactional outbox + idempotent consumer | Delivery có thể lặp; publisher retry và consumer inbox |
| Broker→broker có transaction hỗ trợ | Producer transaction/offset protocol của broker | Chỉ trong phạm vi broker và consumer isolation |
| Kafka/broker→DB | Inbox/idempotent DB sink + offset after safe commit | Broker offset thường ngoài DB transaction; retry có thể xảy ra |
| Ghi nhiều file/part batch | Staging + manifest publish + immutable version | Reader chỉ nhìn manifest committed; có cleanup attempts |
| HTTP API đối tác | API idempotency key và query status | Không thể tự tạo atomicity từ phía client nếu provider không hỗ trợ |
| Chuyển tiền qua hai hệ không có chung transaction | Saga/ledger/reconciliation theo contract | Compensation là nghiệp vụ mới, không phải rollback thần kỳ |
| Stream window có late updates | Versioned UPSERT hoặc changelog/retraction | Không bỏ UPDATE sau INITIAL, không cộng tất cả versions |
| Distributed keyed output | Version guard + fencing owner epoch + checkpoint | Ngăn stale owner và replay, không tự đúng nếu join grain sai |

### Nếu nơi nhận không hỗ trợ idempotency thì sao?

Không thể hứa **exactly-once effect** qua một API không cung cấp transaction, idempotency key, tra cứu kết quả, hoặc cách phân biệt thao tác đã xảy ra khi timeout. Một số lựa chọn có thể **giảm rủi ro**:

- Ghi operation intent bền trước; gửi một lần rồi reconciliation bằng trạng thái đối tác nếu có.
- Phân biệt trạng thái `PENDING`, `CONFIRMED`, `UNKNOWN` và không retry mù quáng.
- Với side effect có thể bù trừ, thiết kế compensating operation độc lập có ID và audit.
- Nếu nghiệp vụ cho phép mất hoặc trùng với xác suất/hạn mức cụ thể, công bố **at-most-once hoặc at-least-once** thay vì nói exactly-once.
- Chọn một sink/nhà cung cấp có cơ chế idempotent/transaction phù hợp nếu yêu cầu không nhân tác động là bắt buộc.

Không được **ngụy tạo lũy đẳng** bằng cách chỉ đặt `synchronized` ở client; nó không giúp khi client chết, có nhiều process, mất mạng hoặc remote đã commit.

## 23. Checklist trước khi công bố bảo đảm kết quả

1. **Đơn vị “một lần” là gì?** Lượt giao, event, operation, entity revision, window result, join match hay chunk?
2. **Khóa idempotency** đã có namespace, tenant, operation type, event/operation ID ổn định xuyên retry và backfill chưa?
3. **Canonical payload và conflict policy** có phân biệt cùng key/cùng nội dung với cùng key/khác nội dung không?
4. **Marker và hiệu lực nghiệp vụ** có nằm trong cùng transaction khi thao tác không lũy đẳng tự nhiên không?
5. **Transaction scope** đã được ghi rõ: DB, broker hay object store? Có tự suy rộng sang HTTP/multi-sink không?
6. **Output key/grain** có đúng với map 1:1, group, window, CDC và join N:M không?
7. **UPSERT version guard** có ngăn stale update và same-version conflict không? Version có ổn định qua replay/restore không?
8. **DELETE/tombstone** có giữ đủ revision fence để bản cũ không hồi sinh không?
9. **Late updates/retractions** có thay thế/điều chỉnh tổng cũ, không append thành giao dịch mới không?
10. **Checkpoint/offset** có chỉ tiến qua phần đầu vào đã được xác nhận an toàn, kể cả rejected branch bắt buộc không?
11. **Commit outcome timeout** có nhánh `UNKNOWN`, tra commit marker hoặc retry cùng key, không coi timeout là rollback không?
12. **Partial chunk write** có rollback/reconcile đúng, không tự công bố toàn chunk đã xong không?
13. **Hai sink khác hệ** có outbox/inbox, transaction chung được hỗ trợ thật hoặc saga/reconciliation không?
14. **File/object output** có staging, version, checksum, manifest publish và reader chỉ nhìn dữ liệu committed không?
15. **Phân tán** có CAS, unique constraint, owner epoch/fencing và state migration khi rebalance không?
16. **Retention** của idempotency markers, tombstone, snapshot và outbox có bao phủ replay/retry/backfill theo contract không?
17. **Tài nguyên/backpressure** có giới hạn in-flight, queue, bytes, state, pending join và retry budget mà không drop âm thầm không?
18. **Quan sát/đối soát** có phân biệt attempted, accepted, committed, replayed, conflict và unknown outcomes không?
19. **Kiểm thử lỗi** đã kill sau commit trước checkpoint, timeout không ACK, duplicate concurrent write, outbox replay, mixed version và rescale chưa?
20. **Phạm vi exactly-once** có được phát biểu chính xác và có bằng chứng từ sink/source/backend, không chỉ từ tên API/framework không?

**Kết luận:** nơi ghi đáng tin cậy không chỉ là hàm `save()` trả về thành công. Với dữ liệu DATA_PROCESSING được đọc, chuẩn hóa, lọc, join, nhóm và tổng hợp qua batch, streaming hoặc phân tán, cần xác định rõ **grain của tác động**, **khóa idempotency ổn định**, **cách phân biệt replay với conflict**, **phạm vi nguyên tử của giao dịch** và **mốc xác nhận đủ để nâng tiến độ**. Conditional UPSERT phù hợp cho bảng trạng thái theo version; transaction + dedup marker bảo vệ các phép cộng không tự lũy đẳng; transactional outbox/inbox kết nối các hệ có thể giao lại; staging/manifest bảo vệ publish file; fencing và checkpoint bảo vệ quá trình chuyển owner. Chỉ khi kiểm chứng các ranh giới ấy bằng replay, timeout, crash và đối soát, hệ thống mới có thể cam kết **một lần tác động có hiệu lực trong phạm vi đã định**, mà không âm thầm mất hoặc nhân kết quả.
