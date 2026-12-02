# Xử lý trạng thái dở dang giữa nhiều công đoạn

Trong một pipeline DATA_PROCESSING, một bản ghi có thể đi qua nhiều công đoạn: **đọc → kiểm tra → chuẩn hóa → lọc → biến đổi → ghép dữ liệu → tổng hợp → ghi kết quả → xác nhận tiến độ**. Khi chạy bình thường, chuỗi thao tác này có vẻ liên tục. Nhưng nếu worker chết, database timeout, broker giao lại thông điệp, hoặc hai worker cùng xử lý một khóa, pipeline có thể dừng ở một trạng thái **dở dang**: công đoạn A đã có kết quả nhưng B chưa thực hiện, sink đã commit nhưng checkpoint chưa lưu, hoặc một phép join đã giữ dữ liệu phía trái mà chưa gặp phía phải.

Không thể giải quyết mọi trường hợp bằng cách “chạy lại từ đầu” nếu chạy lại tạo thêm tác động không lũy đẳng; cũng không được “bỏ qua phần đã chạy” khi chưa có bằng chứng rằng phần đó đã ghi bền. Bài trong chương **Lỗi và khôi phục** này hướng dẫn định nghĩa **trạng thái trung gian, quyền sở hữu và giao thức tiếp tục/hoàn tác/bù trừ** để pipeline batch, streaming và phân tán vẫn tính đúng kết quả khi có lỗi.

Phạm vi của module **DATA_PROCESSING** gồm thiết kế xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, dùng Java Collections/Stream API cũng như các mô hình batch, streaming, phân tán, state, cửa sổ, backpressure và kiểm chứng. Vì vậy, ví dụ tập trung vào **tính đúng đắn của dữ liệu và khả năng phục hồi**, không chỉ một mẫu `try/catch` Java.

> **Bất biến quan trọng:** tại mỗi ranh giới công đoạn, phải biết phần việc **đã được xác nhận bền**, phần **đang xử lý**, phần **chưa biết kết quả commit**, và phần **chưa bắt đầu**. Chỉ nâng tiến độ nguồn khi kết quả tương ứng hoặc nhánh lỗi bắt buộc đã được giải quyết an toàn. Khi không thể commit nhiều hệ nguyên tử, dùng replay lũy đẳng, điều phối trạng thái bền và/hoặc bù trừ có kiểm soát.

## 1. Thế nào là trạng thái dở dang?

Một tác vụ chưa hoàn tất không nhất thiết là lỗi; đó có thể là trạng thái bình thường khi chờ API, chờ dữ liệu join, chờ watermark hoặc chờ sink ACK. **Dở dang trở thành rủi ro** khi chương trình không xác định được phải làm gì nếu luồng xử lý bị gián đoạn ở đúng thời điểm ấy.

| Tình huống | Trạng thái đang có | Rủi ro khi phục hồi sai |
|---|---|---|
| Bản ghi đã validate nhưng chưa normalize | Input đã đọc, chưa có canonical record | Đánh dấu processed quá sớm làm mất record |
| Normalize đã ghi staging nhưng join chưa chạy | Có kết quả trung gian, thiếu enriched output | Chạy lại tạo staging trùng, hoặc dùng snapshot tham chiếu khác |
| Một phía stream join đang chờ | Pending left/right state chưa hoàn tất | Xóa state quá sớm làm mất match; giữ vô hạn làm hết RAM |
| Tổng theo nhóm đã tăng count nhưng chưa tăng sum | Accumulator có thể mất nhất quán | KPI sai dù không ném exception |
| Một chunk có 8/10 file part đã upload | Output vật lý mới tồn tại một phần | Reader thấy bản báo cáo thiếu |
| Sink đã commit, client timeout | **UNKNOWN_COMMIT** ở caller | Retry không có idempotency tạo tác động gấp đôi |
| Database đã commit, broker chưa nhận event | Một đích đã xong, đích khác chưa | Trạng thái giữa nhiều hệ lệch nhau |
| Broker ACK rồi outbox chưa mark delivered | Message có thể được gửi lại | Consumer không dedup sẽ áp lại |
| Checkpoint đã tiến, sink chưa commit | Nguồn tin rằng record đã xong | Bỏ qua output, mất dữ liệu |
| Worker cũ tiếp tục ghi sau rebalance | Hai owner cùng nghĩ có quyền ghi | Bản cũ ghi đè kết quả mới |

**Cùng một trạng thái "chưa hoàn tất" nhưng hành động khác nhau.** Với lỗi validate chắc chắn sai, có thể chuyển quarantine rồi chốt nhánh lỗi; với timeout sink không rõ kết quả, phải tra commit marker hoặc retry bằng khóa ổn định; với đang chờ đối tác join, phải giữ pending state theo hạn event-time; với giao dịch multi-system đã có một phần tác động, có thể cần tiếp tục phần còn lại hoặc thực hiện compensating action.

## 2. Ba lớp trạng thái cần theo dõi riêng

Một pipeline có ít nhất ba loại tiến độ:

1. **Tiến độ nguồn**: offset/partition, file cursor, snapshot ID, chunk range hoặc watermark. Nó cho biết phần dữ liệu đã được đọc hoặc có thể replay từ đâu.
2. **Tiến độ xử lý**: công đoạn nào đã tạo đầu ra trung gian, logic version gì, đã ghép với reference snapshot nào, còn đợi hoặc retry gì.
3. **Tiến độ hiệu lực bên ngoài**: sink nào đã commit, receipt/transaction ID nào có thể đối chiếu, outbox message nào đã được chuyển giao.

Không được tự suy từ loại này sang loại kia. Ví dụ:

```text
inputOffset=420       // đã đọc hoặc lưu ở reader
stage=ENRICHED        // đã tính xong enrichment trong RAM
sinkWrite=IN_FLIGHT   // request đã gửi
sinkCommit=UNKNOWN    // timeout không rõ remote đã commit hay chưa
checkpoint=offset 400 // chỉ phần tới 400 đã được xác nhận an toàn
```

Các mốc trên **không mâu thuẫn**: chúng thể hiện tiến độ ở các ranh giới khác nhau. Lỗi xảy ra nếu dashboard chỉ có một biến `lastProcessedOffset=420` rồi hiểu đó là “420 đã an toàn trong mọi đích”.

### "Đã xử lý" phải có định nghĩa

Tách:

| Mốc | Ý nghĩa | Có được nâng checkpoint nguồn chưa? |
|---|---|---|
| `READ` | Đọc event vào RAM | Chưa |
| `VALIDATED` | Kiểm schema/hợp đồng | Chưa, trừ khi nhánh reject được xác nhận bền |
| `TRANSFORMED` | Tạo giá trị canonical | Chưa nếu kết quả chỉ ở RAM |
| `STAGED_DURABLY` | Có intermediate output bền và có thể tái sử dụng | Phụ thuộc nghĩa vụ các stage sau |
| `SINK_REQUESTED` | Đã gửi lệnh ghi | Chưa |
| `SINK_ACKNOWLEDGED` | Đích xác nhận theo contract cụ thể | Có thể, nếu mọi hiệu lực bắt buộc đã được giải quyết |
| `CHECKPOINT_COMMITTED` | Tiến độ nguồn được lưu bền | Đã chốt theo giao thức tương ứng |

**Stage thành công != toàn workflow thành công.** Mỗi công đoạn chỉ được nâng trạng thái trong phạm vi trách nhiệm của nó.

## 3. State machine cho phần việc và cho từng hiệu lực

Một mô hình đơn giản cho *work item*:

```text
NEW
 |
 v
CLAIMED (owner + lease/epoch)
 |
 v
RUNNING / STAGED
 |                  \
 |                   \-- permanent data error --> QUARANTINED
 v
SINK_REQUESTED
 |           \
 |            \-- timeout/unknown --> RECONCILE_REQUIRED
 v
SINK_COMMITTED
 |
 v
PROGRESS_COMMITTED --> DONE

Lỗi tạm thời trước COMMIT -> RETRYABLE, giữ stable work key
RECONCILE_REQUIRED -> kiểm commit marker -> COMMITTED hoặc RETRYABLE
```

Đây là **một mô hình ứng dụng**, không phải enum duy nhất bắt buộc mọi framework. Workflow nhiều sink có thể cần **một bản ghi trạng thái cho mỗi tác động**:

```text
workId = run-91/chunk-07
stage NORMALIZE:   COMMITTED (artifact A, schema v3)
stage ENRICH:      COMMITTED (artifact B, catalog v12)
stage AGGREGATE:   COMMITTED (artifact C, window policy v2)
sink POSTGRES:     COMMITTED (receipt r881)
sink WAREHOUSE:    UNKNOWN   (request w244)
sink BROKER:       PENDING   (outbox message m541)
sourceProgress:    offset 200 (chưa được nâng lên 250)
```

Không ép tất cả trạng thái về `boolean completed`. Cũng không đánh đồng `FAILED_RETRYABLE`, `FAILED_PERMANENT` và `UNKNOWN_COMMIT`: retry giống nhau cho cả ba có thể tạo vòng lặp vô hạn hoặc nhân tác động.

### Nguyên tắc chuyển trạng thái đơn điệu

Với một **attempt/generation**, các mốc có hiệu lực thường tiến theo thứ tự đã định; một worker không được ghi trạng thái cũ đè trạng thái mới. Có thể dùng `stateVersion`/CAS hoặc owner epoch. Một lần retry được nhận diện bằng **attemptId mới** nhưng vẫn giữ **business work ID**; tránh mở lại cùng effect đã COMMITTED thành `NEW` chỉ vì ứng dụng restart.

### Một công đoạn trả lỗi không nhất thiết rollback công đoạn trước

Nếu normalize đã xuất artifact bất biến A, enrichment thất bại, có thể **giữ A và chạy lại enrichment**. Nếu A chỉ là buffer RAM, sau restart phải đọc lại từ nguồn và normalize lại. Nếu một công đoạn đã gây side effect ở hệ ngoài, phải dùng **transaction, idempotency hoặc compensation**, không dựa vào stack unwind để “tự trả mọi thứ về cũ”.

## 4. Ví dụ xuyên công đoạn: làm giàu và tổng hợp đơn hàng

Giả sử pipeline xử lý đơn hàng:

```text
Broker Orders
   |
   v
[1 Validate] -- invalid --> Quarantine (durable)
   |
   v
[2 Normalize] amount -> amountCents, eventTime -> Instant
   |
   v
[3 Enrich] productId -> category theo catalogSnapshotId
   |
   v
[4 Aggregate] group=(tenant,category,window)
   |
   v
[5 Sink] UPSERT window result với outputVersion
   |
   v
[6 Progress] commit source offset / checkpoint
```

Một bản ghi `O17` thuộc `tenant=T1`, `category=BOOK`, `amount=1.500 cent`. Thông điệp được đọc tại offset 71 của partition 3. Sau khi tính toán, worker gửi UPSERT kết quả cửa sổ v8 tới database. Database commit thành công, nhưng kết nối bị cắt trước ACK. Consumer chỉ biết `UNKNOWN_COMMIT` và chưa checkpoint offset 71.

**Phục hồi sai:**

```text
restart từ offset 71
  -> tính lại O17
  -> UPDATE total=total+1500 không có operation key
  -> số tiền tăng lần hai
```

**Phục hồi đúng theo một thiết kế có idempotent sink:**

```text
restart từ offset 71
  -> giữ eventId/version + catalogSnapshotId
  -> dựng lại contribution O17 hoặc phục hồi từ checkpoint
  -> tra receipt của resultKey/outputVersion
  -> retry cùng stable key nếu chưa xác định
  -> database giữ một version kết quả có hiệu lực
  -> chỉ tiến offset khi sink commit/nhánh lỗi được xác nhận
```

**Điều kiện bắt buộc:** nếu việc “dựng lại contribution” là thao tác tăng delta vào state, phải dedup event identity **trước khi áp delta**, hoặc transaction trên inbox marker + aggregate. Chỉ UPSERT bảng tổng cuối không bảo đảm phép tính ra tổng v8 đã tránh nhân đôi trong state.

## 5. Thiết kế bất biến cho tiến độ và kết quả

Một hệ thống có thể phục hồi cần bất biến có thể kiểm chứng:

| Bất biến | Phát biểu cụ thể | Lỗi được ngăn |
|---|---|---|
| **Không bỏ qua input** | Chưa nâng nguồn qua work có hiệu lực bắt buộc còn pending | Data loss |
| **Không áp cùng effect hai lần** | Cùng operation key/payload có tối đa một tác động có hiệu lực | Duplicate sink effect |
| **Không ghi lùi phiên bản** | Owner/revision/output version cũ không thay thế mới | Stale overwrite |
| **Không công bố partial result** | Reader chỉ thấy snapshot/chunk/result đã được commit theo contract | Báo cáo thiếu |
| **Không coi timeout là rollback** | Unknown outcome phải tra/reconcile hoặc retry idempotent | Nhân side effect |
| **Nhánh lỗi được giải quyết bền** | Invalid record có quyết định reject và evidence theo contract | Mất dấu lỗi và sai checkpoint |
| **Cùng run, cùng snapshot** | Retry dùng cùng source snapshot, transform version và reference version khi yêu cầu tái lập | Output thay đổi không chủ đích |
| **Ownership duy nhất tại ranh giới ghi** | Epoch/fencing hoặc transaction đảm bảo stale worker không ghi | Split-brain |
| **Khôi phục được từ dữ liệu bền** | Stage/cursor/commit receipts đủ để dựng lại sau crash | Pending mãi không thể xác định |

### Phân biệt dữ liệu và bằng chứng xử lý

Một bản ghi progress `stage=TRANSFORMED` nhưng **không có artifact** và không có cách tái tạo từ snapshot thật sự chưa đủ để bỏ qua transform khi restart. Một receipt `HTTP 202 Accepted` cũng không đồng nghĩa dữ liệu đã commit trong hệ đích; phải dựa trên **semantics thật** của API.

### Mỗi trạng thái phải có quy tắc tiếp tục

Trước khi đưa trạng thái `PENDING`, `RUNNING` hay `UNKNOWN` vào thiết kế, hỏi: “Nếu tiến trình chết ngay lúc này, worker mới sẽ dựa vào **bằng chứng bền nào** để tiến tiếp?” Nếu câu trả lời chỉ là “biến trong RAM của worker cũ”, trạng thái chưa được thiết kế đủ.

## 6. Các điểm cắt lỗi cần xét lần lượt

| Ranh giới lỗi | Điều có thể đã bền | Cách khôi phục an toàn |
|---|---|---|
| Trước đọc nguồn | Không | Đọc từ vị trí đã checkpoint |
| Đã đọc nhưng chưa validate | Không chắc | Replay input; không ack sớm |
| Đã validate, reject chưa lưu | Chưa có quarantine receipt | Gửi/lưu reject bền trước khi chốt nhánh |
| Sau normalize trong RAM | Không | Chạy normalize lại từ snapshot/event ID |
| Staging artifact ghi một phần | Có bytes nhưng thiếu manifest/checksum | Không đọc partial như output hoàn chỉnh; ghi lại/cleanup |
| Enrich đã ghi artifact v3 | Artifact có thể tái sử dụng | Kiểm snapshot/schema/version rồi chạy tiếp |
| Đã tăng state window, chưa checkpoint | Phụ thuộc state backend | Restore consistent state rồi replay idempotent |
| Sink gửi rồi timeout | Có thể đã commit | UNKNOWN_COMMIT; tra receipt hoặc retry bằng khóa ổn định |
| Sink commit, progress chưa commit | Output đã bền | Replay không nhân effect; sau đó nâng progress |
| Một sink thành công, sink kia lỗi | Partial multi-sink effect | Outbox/inbox, tiếp tục workflow hoặc compensation |
| Progress write timeout | Không rõ checkpoint đã lên chưa | Đọc tiến độ bền, CAS/reconcile trước khi tiếp tục |
| Checkpoint bền, worker chết | Đã đạt boundary theo protocol | Khôi phục state/offset và tiếp tục sau checkpoint |

Không nên chỉ test “ném exception ở đầu và cuối” mà bỏ qua **cửa sổ ngay trước/sau commit**. Đó là nơi caller và backend có thể nhìn thấy hai trạng thái khác nhau.

## 7. Hai chiến lược cơ bản: hoàn tác nguyên tử hoặc tiếp tục lũy đẳng

### Chiến lược A: một giao dịch chứa trọn consistency boundary

Nếu **các hiệu lực bắt buộc đều nằm trong cùng database hỗ trợ transaction**, có thể ghi business output, inbox/dedup marker và checkpoint/cursor trong **một transaction**:

```text
BEGIN
  validate preconditions/source snapshot
  insert inbox/operation marker
  apply side effects trong DB
  write output records
  update progress với expectedOffset/epoch (CAS)
COMMIT
```

Nếu transaction rollback, cả marker, output và progress **không được công bố là committed**. Nếu commit thành công, chúng cùng bền theo backend contract. Cần unique key, isolation, failure handling và kiểm affected rows đúng; transaction không làm phép tính sai, lỗi join fan-out hoặc ghi nhầm tenant trở nên đúng.

Ví dụ PostgreSQL:

```sql
CREATE TABLE batch_progress (
    run_id TEXT PRIMARY KEY,
    source_snapshot TEXT NOT NULL,
    transform_version TEXT NOT NULL,
    next_offset BIGINT NOT NULL,
    owner_epoch BIGINT NOT NULL,
    CHECK (next_offset >= 0)
);

CREATE TABLE result_rows (
    run_id TEXT NOT NULL,
    result_key TEXT NOT NULL,
    output_version BIGINT NOT NULL,
    payload_hash TEXT NOT NULL,
    total_cents BIGINT NOT NULL,
    PRIMARY KEY (run_id, result_key)
);
```

Ghi output và nâng cursor trong **cùng transaction**, với bước nâng cursor chỉ thành công nếu đúng owner/offset cũ:

```sql
UPDATE batch_progress
SET next_offset = :to_offset
WHERE run_id = :run_id
  AND next_offset = :from_offset
  AND owner_epoch = :expected_epoch
  AND source_snapshot = :expected_snapshot
  AND transform_version = :expected_transform_version;
```

**Bắt buộc kiểm số hàng được cập nhật = 1 trước khi COMMIT.** Nếu bằng 0, task đang dùng progress/epoch không còn hợp lệ: rollback hoặc reconcile, không commit những output do owner cũ tính.

### Chiến lược B: nhiều hệ, không thể rollback chung

Nếu pipeline vừa ghi DB vừa gửi message broker hoặc gọi HTTP đối tác, thường **không có transaction chung**. Thiết kế phải lưu **intent và tiến độ bền** để tiếp tục phần chưa xong, còn những hiệu lực đã xảy ra phải được nhận diện bằng operation ID:

```text
DB transaction:
  save business state
  save outbox(intent to publish message M)
  COMMIT

Outbox publisher:
  publish M với stable messageId
  nhận ACK theo broker contract
  mark delivered

Downstream:
  nhận M có thể nhiều lần
  inbox marker + business effect trong một transaction
```

**Không gọi đây là một transaction xuyên DB và broker.** DB transaction đảm bảo state và outbox intent cùng tồn tại; publisher và consumer cung cấp at-least-once delivery với idempotent effect. Khoảng giữa các hệ có thể **tạm lệch**, nhưng cần có cơ chế retry/reconcile để cuối cùng hội tụ theo hợp đồng.

### Khi nào cần compensation?

Nếu hiệu lực A đã commit và hiệu lực B không thể tiếp tục, có thể phải thực hiện **compensating action** (hành động nghiệp vụ mới để bù trừ). Ví dụ đã giữ chỗ hàng nhưng thanh toán thất bại: gửi thao tác **release reservation** có ID riêng, retry lũy đẳng và audit. Compensation **không phải rollback vật lý** của transaction A; có thể thất bại, bị retry, hoặc không thể đảo ngược hoàn toàn (email đã gửi, hàng đã giao).

## 8. Bền vững của stage output: artifact, version và receipt

Để tiếp tục từ giữa pipeline, công đoạn có thể ghi **intermediate artifact**:

```text
workKey=run-2026-11-29/chunk-0007
sourceSnapshot=snapshot-S1
normalizeOutput=staging/S1/chunk-0007/normalized-v3
enrichOutput=staging/S1/chunk-0007/enriched-catalog-v12
manifest=COMMITTED, checksum=...
```

Khi restart, worker có thể:

1. Đọc manifest và kiểm **work key, transform version, schema, source snapshot, reference snapshot, checksum**.
2. Nếu artifact đúng và đã COMMITTED, dùng tiếp thay vì chạy lại stage trước.
3. Nếu thiếu hoặc đang STAGING, chạy lại stage theo **stable key**, không coi file tồn tại một phần là thành công.
4. Nếu cùng work key nhưng nội dung khác, gắn **CONFLICT** hoặc mở một version/run mới theo chính sách; không overwrite tùy tiện để che lỗi.

**Chi phí:** lưu intermediate output tốn I/O, storage và cleanup. Không cần lưu bền giữa mọi hàm thuần `map/filter`; có thể tính lại rẻ từ input snapshot. Nên đặt **recovery boundary** ở nơi dữ liệu lớn, computation đắt, side effect quan trọng hoặc không thể tái tạo nếu thiếu provenance.

### Một file đã ghi chưa chắc đã được công bố

Với batch nhiều part, sử dụng **staging + manifest/commit marker**, reader chỉ đọc những part từ manifest hoàn tất. `flush()` hoặc file có tên đúng không tự đảm bảo toàn bộ dữ liệu đã commit bền; object store và filesystem có semantics khác nhau. Nếu crash khi mới upload 7/10 part, không được công bố chunk là complete.

## 9. Lưu trạng thái công việc bằng khóa bền, version và quyền sở hữu

Một **work key** nên ổn định qua retry và đủ để xác định **đúng một đơn vị xử lý**:

```text
WorkKey:
  runId = job-2026-11-29
  sourceSnapshot = S1
  sourcePartition = P3
  fromOffset = 100
  toOffsetExclusive = 200
  transformVersion = v4
```

Nếu thay chunk size hoặc một event được nạp lại từ run khác, `WorkKey` có thể thay đổi. Vì vậy **work idempotency** khác **event/business idempotency**. Đối với tiền, hóa đơn, external action, còn cần `(tenant,operationType,eventId)` hoặc khóa nghiệp vụ ổn định qua các run.

### Bảng điều phối tham khảo

```sql
-- Mẫu PostgreSQL mang tính thiết kế, không phải DDL portable.
CREATE TABLE pipeline_work (
    work_id              TEXT PRIMARY KEY,
    source_snapshot      TEXT NOT NULL,
    transform_version    TEXT NOT NULL,
    state                TEXT NOT NULL,
    state_version        BIGINT NOT NULL DEFAULT 0,
    owner_epoch          BIGINT NOT NULL DEFAULT 0,
    owner_id             TEXT,
    lease_until          TIMESTAMPTZ,
    staging_uri          TEXT,
    staging_checksum     TEXT,
    sink_commit_ref      TEXT,
    retry_count          INTEGER NOT NULL DEFAULT 0,
    last_error_class     TEXT,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (state IN (
        'NEW', 'RUNNING', 'STAGED', 'SINK_UNKNOWN',
        'SINK_COMMITTED', 'DONE', 'QUARANTINED'
    )),
    CHECK (retry_count >= 0)
);
```

Các trường này không thay thế logic nghiệp vụ. Mỗi trạng thái cần một **quy tắc bằng chứng**:

| State | Bằng chứng cần có | Hành động khi worker mới nhận lại |
|---|---|---|
| `NEW` | Work key, input snapshot vẫn đọc được | Claim và bắt đầu |
| `RUNNING` | Lease/owner epoch | Nếu lease hết, claim epoch mới; không tin state RAM |
| `STAGED` | Artifact **đã commit** + checksum/version | Validate, tiếp tục sink |
| `SINK_UNKNOWN` | Stable sink operation key và request metadata | Query sink receipt/retry idempotent |
| `SINK_COMMITTED` | Receipt/transaction marker bền | Xác nhận các nghĩa vụ còn lại, rồi chốt progress |
| `DONE` | Progress/manifest đã commit | Không áp effect lần nữa |
| `QUARANTINED` | Reject decision/reason bền theo policy | Không retry lỗi vĩnh viễn |

Đừng coi `state='SINK_COMMITTED'` do một worker tự ghi là đủ nếu **sink receipt** không được lưu hoặc đối chiếu. Khi trạng thái ghi ở database X còn sink ở database Y, việc hai lệnh thành công không nguyên tử; sau crash, có thể phải **khôi phục bằng sự thật ở sink Y**, không dựa riêng vào flag ở X.

### CAS cho trạng thái

Ví dụ chuyển `RUNNING → STAGED` có version guard:

```sql
UPDATE pipeline_work
SET state = 'STAGED',
    state_version = state_version + 1,
    staging_uri = :committed_uri,
    staging_checksum = :checksum,
    updated_at = now()
WHERE work_id = :work_id
  AND state = 'RUNNING'
  AND state_version = :expected_state_version
  AND owner_epoch = :expected_owner_epoch;
```

Phải kiểm **affected rows = 1**. Nếu bằng 0, owner đã mất quyền, state đã tiến hoặc work đã được người khác giải quyết; không cố sửa bằng một `UPDATE` không điều kiện. **Thứ tự đúng:** staging artifact đã được publish bền theo protocol rồi mới đánh dấu `STAGED`; nếu đánh dấu trước và crash, người nhận lại sẽ gặp marker trỏ vào artifact thiếu.

### Lease và fencing không giống nhau

Lease có thể hết khi worker A bị pause GC; coordinator cấp epoch mới cho B. A thức dậy và có thể vẫn tiếp tục gửi output. Chỉ kiểm `lease_until` ở A **không ngăn** request cũ đã bay tới sink. Nếu cần chống stale write nghiêm ngặt, sink/state store phải kiểm **ownerEpoch/fencing token** khi commit hoặc dùng output version/idempotency đủ mạnh với tình huống ấy.

## 10. Java 17: mô phỏng phục hồi sau commit mà chưa checkpoint

Ví dụ này **có thể đặt trong một file `PartialPipelineRecoveryDemo.java` và chạy với Java 17**. Nó minh họa ba kho logic:

- `StageStore` lưu kết quả tính toán trung gian theo `WorkKey`.
- `ResultSink` giữ một hiệu lực output cho mỗi `WorkKey`, trả lại receipt cũ nếu replay cùng nội dung.
- `ProgressStore` lưu việc work đã được chốt tiến độ.

Chúng dùng `HashMap` trong RAM để đơn giản hóa kiểm thử; **không phải durable stores thật**. Bài giả lập restart bằng cách tạo **worker mới dùng cùng đối tượng kho**. Trong hệ production, các kho phải được thay bằng database/object store/checkpoint backend có tính bền và giao thức atomic/conditional write đã cam kết.

### 10.1. Mô hình dữ liệu bất biến và lưu stage

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class PartialPipelineRecoveryDemo {
    record WorkKey(String runId, String chunkId) {}
    record Payment(String eventId, long amountCents) {}

    record Batch(
        WorkKey key,
        String sourceSnapshot,
        String transformVersion,
        List<Payment> payments
    ) {
        Batch {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(sourceSnapshot, "snapshot");
            Objects.requireNonNull(transformVersion, "transform");
            payments = List.copyOf(payments);
        }
    }

    record Prepared(
        WorkKey key,
        String sourceSnapshot,
        String transformVersion,
        List<Payment> canonicalEvents,
        long count,
        long totalCents
    ) {
        Prepared {
            canonicalEvents = List.copyOf(canonicalEvents);
        }
    }

    record Receipt(WorkKey key, String commitReference) {}

    static Prepared prepare(Batch batch) {
        List<Payment> canonical = new ArrayList<>(batch.payments());
        // Validate trước khi sort để eventId null không làm comparator lỗi.
        for (Payment p : canonical) {
            if (p == null || p.eventId() == null
                    || p.eventId().isBlank() || p.amountCents() <= 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
        canonical.sort(Comparator.comparing(Payment::eventId));

        Set<String> eventIds = new HashSet<>();
        long count = 0L;
        long total = 0L;
        for (Payment p : canonical) {
            if (!eventIds.add(p.eventId())) {
                throw new IllegalStateException(
                    "Duplicate business event within this batch"
                );
            }
            count = Math.addExact(count, 1L);
            total = Math.addExact(total, p.amountCents());
        }
        return new Prepared(
            batch.key(), batch.sourceSnapshot(),
            batch.transformVersion(), canonical, count, total
        );
    }

    static final class StageStore {
        private final Map<WorkKey, Prepared> staged = new HashMap<>();

        synchronized Prepared stage(Prepared value) {
            Prepared old = staged.putIfAbsent(value.key(), value);
            if (old != null && !old.equals(value)) {
                throw new IllegalStateException(
                    "STAGING_CONFLICT: same key, different content"
                );
            }
            return old == null ? value : old;
        }

        synchronized int size() {
            return staged.size();
        }
    }

    static final class ResultSink {
        private final Map<WorkKey, Prepared> committed = new HashMap<>();
        private final Map<WorkKey, Receipt> receipts = new HashMap<>();

        synchronized Receipt commit(Prepared value) {
            Prepared old = committed.get(value.key());
            if (old != null) {
                if (!old.equals(value)) {
                    throw new IllegalStateException(
                        "SINK_CONFLICT: key was committed differently"
                    );
                }
                return receipts.get(value.key()); // Replay -> stable receipt
            }
            Receipt receipt = new Receipt(
                value.key(),
                "commit/" + value.key().runId()
                    + "/" + value.key().chunkId()
            );
            committed.put(value.key(), value);
            receipts.put(value.key(), receipt);
            return receipt;
        }

        synchronized Prepared result(WorkKey key) {
            return committed.get(key);
        }

        synchronized int committedCount() {
            return committed.size();
        }
    }

    static final class ProgressStore {
        private final Map<WorkKey, Receipt> acknowledged =
            new HashMap<>();

        synchronized void markDone(WorkKey key, Receipt receipt) {
            if (!key.equals(receipt.key())) {
                throw new IllegalArgumentException("Receipt key mismatch");
            }
            Receipt old = acknowledged.putIfAbsent(key, receipt);
            if (old != null && !old.equals(receipt)) {
                throw new IllegalStateException(
                    "PROGRESS_CONFLICT"
                );
            }
        }

        synchronized boolean isDone(WorkKey key) {
            return acknowledged.containsKey(key);
        }

        synchronized int doneCount() {
            return acknowledged.size();
        }
    }

    enum Fault { NONE, AFTER_STAGE, AFTER_SINK_COMMIT }

    static final class SimulatedCrash extends RuntimeException {
        SimulatedCrash(String stage) {
            super("Simulated crash " + stage);
        }
    }

    static final class Worker {
        private final StageStore stages;
        private final ResultSink sink;
        private final ProgressStore progress;

        Worker(StageStore stages, ResultSink sink,
               ProgressStore progress) {
            this.stages = stages;
            this.sink = sink;
            this.progress = progress;
        }

        void execute(Batch batch, Fault fault) {
            // Ví dụ có một owner cho WorkKey trong từng lần chạy.
            // Trạng thái progress không được coi là output receipt tự thân.
            // Kiểm canonical content KỂ CẢ khi work đã DONE:
            // cùng key khác payload/version là conflict, không được bỏ qua.
            Prepared value = stages.stage(prepare(batch));
            if (progress.isDone(batch.key())) {
                return;
            }

            if (fault == Fault.AFTER_STAGE) {
                throw new SimulatedCrash("AFTER_STAGE");
            }

            Receipt receipt = sink.commit(value);
            if (fault == Fault.AFTER_SINK_COMMIT) {
                // Mô phỏng server đã commit nhưng caller mất ACK.
                throw new SimulatedCrash("AFTER_SINK_COMMIT");
            }

            progress.markDone(batch.key(), receipt);
        }
    }

    public static void main(String[] args) {
        WorkKey key = new WorkKey("run-91", "chunk-07");
        Batch batch = new Batch(
            key, "source-S1", "transform-v4",
            List.of(new Payment("e1", 1000L),
                    new Payment("e2", 2000L))
        );

        StageStore stages = new StageStore();
        ResultSink sink = new ResultSink();
        ProgressStore progress = new ProgressStore();

        Worker first = new Worker(stages, sink, progress);
        try {
            first.execute(batch, Fault.AFTER_SINK_COMMIT);
            throw new AssertionError("Expected injected crash");
        } catch (SimulatedCrash expected) {
            // Sink đã commit nhưng progress vẫn chưa có marker.
        }
        if (sink.committedCount() != 1 || progress.doneCount() != 0) {
            throw new AssertionError("Bad failure injection");
        }

        // Worker mới tái sử dụng cùng các kho logic đã lưu.
        Worker recovered = new Worker(stages, sink, progress);
        recovered.execute(batch, Fault.NONE);
        recovered.execute(batch, Fault.NONE); // Replay cả sau DONE.

        Prepared result = sink.result(key);
        if (!progress.isDone(key)
                || stages.size() != 1
                || sink.committedCount() != 1
                || progress.doneCount() != 1
                || result.count() != 2L
                || result.totalCents() != 3000L) {
            throw new AssertionError("Recovery duplicated or lost data");
        }

        // Cùng WorkKey nhưng nội dung thay đổi là conflict, cả sau DONE.
        Batch conflicting = new Batch(
            key, "source-S1", "transform-v4",
            List.of(new Payment("e1", 1000L),
                    new Payment("e2", 2500L))
        );
        try {
            recovered.execute(conflicting, Fault.NONE);
            throw new AssertionError("Expected STAGING_CONFLICT");
        } catch (IllegalStateException expected) {
            // Không thay thế output của work đã chốt.
        }
        System.out.println("Recovered exactly one committed chunk.");
    }
}
```

### 10.2. Giải thích kết quả và giới hạn

Trong lần thứ nhất:

```text
StageStore:   chunk-07 -> Prepared(2 events, 3000 cents)
ResultSink:   chunk-07 -> COMMITTED
ProgressStore: chưa DONE (crash sau sink)
```

Worker mới đọc lại cùng batch, tạo `Prepared` tương đương. `StageStore.stage` phát hiện cùng nội dung; `ResultSink.commit` trả **receipt cũ**, không tăng số chunk đã commit. Sau đó `ProgressStore.markDone` được gọi; chạy tiếp một lần nữa thấy DONE và không làm thay đổi tác động.

Điều ví dụ **chứng minh ở mức thuật toán**: với các kho không mất state giữa lần gọi và cùng work key/payload, **lặp lại cùng công việc không tạo thêm output**. Điều ví dụ **không chứng minh**:

1. Durability qua process crash, mất điện hoặc network partition: cả ba kho thực ra ở RAM.
2. Atomicity giữa các hệ: `sink.commit` và `progress.markDone` vẫn là hai thao tác tách rời. Đúng đắn phụ thuộc replay/idempotency.
3. Exactly-once cho **business event qua nhiều chunk/run**: sink key theo `WorkKey`, nên một event được đưa vào hai chunk khác nhau có thể được tính hai lần. Production cần event-level idempotency nếu nghiệp vụ yêu cầu.
4. Giao thức trả receipt qua mạng: mô hình `synchronized` đơn JVM không giải quyết HTTP timeout thật hoặc worker cũ ghi sau rebalance.
5. Side effect như gửi email hoặc trừ tiền: `ResultSink` lưu snapshot, không thực hiện những thao tác không thể rollback.
6. Dữ liệu thay đổi: `Batch` lưu snapshot ID/transform version nhưng không có reference version, CDC revision hoặc event-time window; mở rộng khóa/provenance theo bài toán thật.
7. Validation ngữ nghĩa: demo dùng `eventId` trong batch để từ chối trùng; nếu duplicate input hợp lệ được thiết kế để dedup, cần chính sách phân loại thay vì fail.
8. Bảo vệ progress khi cạnh tranh owner: `markDone` có kiểm trùng receipt nhưng không kiểm owner epoch; production phải có fencing/CAS hoặc scheduler đảm bảo một owner.

**Điểm then chốt:** không đưa `progress.markDone` trước `sink.commit`, vì khi crash sau progress nhưng trước sink, bản ghi sẽ bị bỏ qua. Nếu sink thực thi một phép cộng không lũy đẳng, phải thêm dedup marker/business operation key trong transaction; chỉ khóa `chunk-07` chưa đủ cho mọi kiểu side effect.

## 11. Quản lý cùng một công việc qua nhiều worker

Trong cluster, một work item có thể bị retry, rebalance hoặc được scheduler cấp lại vì lease hết. Không được chỉ dựa vào một biến trong bộ nhớ `currentOwner="A"`.

```text
T=0:   worker A claim work W, epoch=7
T=20:  A pause lâu, lease hết
T=30:  coordinator cấp W cho B, epoch=8
T=35:  B đã xử lý và ghi output v4
T=40:  A thức dậy, cố ghi output v3
```

Nếu không có **fencing ở nơi ghi có hiệu lực**, A có thể ghi đè B dù A không còn quyền làm việc. Hợp đồng nên có:

- **Unique work ID** và trạng thái bền.
- **Owner epoch/generation** tăng khi claim lại.
- **Lease** hoặc heartbeat để phát hiện owner không tiến.
- **CAS/conditional transition** của state khi owner vẫn đúng epoch.
- **Sink fencing/version guard** khi stale worker có thể gửi tác động sau khi mất lease.
- **Artifact commit key/checksum** để hai attempt cùng tạo staging không bị coi hai kết quả độc lập.
- **Checkpoint/offset** nhất quán với ownership và output receipts.

### Cấp lại công việc không giống retry cùng một request

Retry **cùng operation** phải giữ stable idempotency key. Claim lại work có thể có `attemptId`/`ownerEpoch` mới, nhưng **business work ID không đổi**. Nếu đổi luôn business operation ID mỗi khi chuyển worker, idempotent sink sẽ coi đó là tác động mới và có thể nhân kết quả.

### Một transaction không tự chứng minh trạng thái trên remote

Coordinator có thể CAS thành công `ownerEpoch=8` trong database điều phối, nhưng request của A đã được gửi đến dịch vụ bên ngoài **không biết epoch**. Nếu dịch vụ ấy không hỗ trợ conditional version/fencing hoặc idempotency, coordinator không thể chỉ bằng CAS ở DB nội bộ ngăn side effect cũ. Cần thiết kế theo giới hạn của đích: provider idempotency, query result, serial owner gateway hoặc compensation/reconciliation với bảo đảm được công bố chính xác.

## 12. Hợp đồng giao tiếp giữa các stage

Mỗi stage nên nhận một **envelope bất biến** có đủ provenance, thay vì nhận `Map<String,Object>` mutable không rõ ai sửa:

```java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;

record StageEnvelope<T>(
    String workId,
    String eventId,
    String sourceSnapshot,
    String transformVersion,
    String referenceVersion,
    long ownerEpoch,
    Instant eventTime,
    T payload,
    Map<String, String> attributes
) {
    StageEnvelope {
        Objects.requireNonNull(workId, "workId");
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(sourceSnapshot, "snapshot");
        Objects.requireNonNull(transformVersion, "transform");
        Objects.requireNonNull(eventTime, "eventTime");
        Objects.requireNonNull(payload, "payload");
        attributes = Map.copyOf(attributes);
    }
}
```

**Lưu ý về bất biến:** `Map.copyOf` chỉ làm map không thể thêm/sửa entry, không copy sâu các object mutable; kiểu `T` cũng có thể mutable. Với Java record và generics, phải bảo đảm payload đã được chuẩn hóa thành kiểu immutable hoặc sao chép an toàn trước khi gửi qua queue/thread/network.

Một giao thức stage có thể trả:

```text
StageReceipt {
  workId
  stageName
  operationId
  sourceSnapshot
  transformVersion
  referenceVersion
  outputKey
  outputVersion
  commitReference
  checksum
  status = COMMITTED | REJECTED | UNKNOWN
}
```

Không lấy `COMMITTED` chỉ từ việc handler trả về một `CompletableFuture` đã hoàn tất **trong RAM**. Receipt phải có ý nghĩa và được xác nhận tại backend phù hợp. Với một công đoạn thuần, một receipt “artifact committed” có thể là manifest; với DB là transaction marker; với broker là producer ACK theo delivery contract; với HTTP API phải biết `202 Accepted` là chỉ nhận hàng đợi hay đã thực hiện hiệu lực.

## 13. Nhiều đích ghi: theo dõi từng effect thay vì một cờ completed

Giả sử đơn hàng cần:

1. Ghi bản ghi đơn vào PostgreSQL.
2. Đặt giữ chỗ tồn kho qua dịch vụ khác.
3. Phát `OrderConfirmed` sang broker.
4. Làm giàu/sinh báo cáo cửa sổ doanh thu ở warehouse.

Không có bảo đảm tất cả tham gia cùng một transaction. Một trạng thái duy nhất `order.done=true` có thể che giấu việc warehouse chưa nhận hoặc tồn kho đang ở trạng thái không rõ. Thiết kế nên có **effect ledger** cho từng nghĩa vụ:

| Effect key | Hệ đích | Trạng thái | Evidence | Việc tiếp theo |
|---|---|---|---|---|
| `O7/DB-ORDER/v3` | PostgreSQL | COMMITTED | DB transaction 921 | Không ghi thêm |
| `O7/RESERVE/v3` | Inventory API | UNKNOWN | request key reserve-O7-v3 | Query status hoặc retry idempotent |
| `O7/PUBLISH/v3` | Broker | PENDING | outbox message m883 | Publisher retry |
| `O7/WAREHOUSE/v3` | Warehouse | NOT_STARTED | snapshot key W7 | Chờ dependency theo contract |

Một quy tắc điều phối:

```text
for effect in requiredEffects:
  if COMMITTED:
      verify receipt/version; skip applying again
  if NOT_STARTED or RETRYABLE:
      dispatch with stable effect key
  if UNKNOWN:
      query remote status / retry idempotent
  if PERMANENT_FAILURE:
      reject, compensate, or manual reconciliation

workflow DONE only when every required effect
has the documented safe terminal state
```

**Những effect độc lập có thể chạy song song** khi không vi phạm thứ tự và bất biến; những effect phụ thuộc nhau cần barrier. Ví dụ không phát `OrderConfirmed` trước khi inventory reservation thành công nếu nghiệp vụ yêu cầu. Ngược lại, một analytics projection không bắt buộc chặn quy trình xác nhận đơn hàng có thể được vận hành với **eventual consistency**, nhưng cần công bố SLA/độ trễ.

### Mỗi effect key cần đủ định danh

Một event có thể tạo nhiều side effect hợp lệ. Nếu dùng cùng khóa `O7` cho cả `RESERVE` và `NOTIFY`, hệ dedup có thể bỏ nhầm công đoạn thứ hai. Dùng `(namespace,entityId,operationType,entityRevision)` hoặc một ID do business contract cấp.

Khi cùng một effect retry, **không đổi key chỉ vì attempt mới**. Nếu payload cùng key khác đi, phải báo conflict hoặc chuyển thành một operation revision hợp lệ khác, không tùy tiện ghi đè receipt.

## 14. Outbox và inbox để nối những giao dịch không chung cơ sở

Nếu một database đã ghi kết quả và cần phát message broker, **transactional outbox** giúp lưu ý định phát **trong cùng transaction với dữ liệu gốc**:

```text
BEGIN DATABASE TRANSACTION
  insert/update business state
  insert outbox(messageId, payload, aggregateVersion)
COMMIT

Publisher:
  load undelivered outbox records
  publish messageId to broker
  broker ACK
  mark outbox delivered in database
```

Nếu crash **sau broker ACK nhưng trước mark-delivered**, publisher có thể phát lại cùng message. Điều đó bình thường với **at-least-once publication**. Consumer cần **inbox/dedup marker** và effect **trong cùng transaction**:

```text
BEGIN CONSUMER DATABASE TRANSACTION
  insert inbox(consumerId,messageId) unique
  if marker inserted:
      apply projection / aggregate delta
  else:
      verify canonical payload; no-op replay
COMMIT
ACK broker / commit offset after DB commit
```

Quy trình này không biến DB và broker thành một transaction chung. Nó đạt hiệu lực phù hợp trong **phạm vi downstream DB** khi các điều kiện về replay, marker retention, payload conflict và progress được đáp ứng.

### DDL gợi ý

```sql
CREATE TABLE outbox_messages (
    message_id TEXT PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    aggregate_revision BIGINT NOT NULL,
    payload_json JSONB NOT NULL,
    delivered_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    canonical_hash TEXT NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, message_id)
);
```

**Một consumer nhận cùng message hai lần** phải chỉ áp delta lần đầu. Nhưng **hai consumer khác nhau** có thể đều cần xử lý message đó; vì thế namespace `consumer_name` nằm trong inbox key. Nếu cùng message ID đến với payload khác, cần phát hiện conflict và điều tra nguồn, không bỏ qua như một replay hợp lệ.

### Cần deadline và quản lý trạng thái UNKNOWN

Publisher bị timeout không biết broker đã lưu M hay chưa. Nó **không được sinh message ID mới** khi retry. Nếu broker cung cấp transaction/producer idempotency, sử dụng trong đúng phạm vi hỗ trợ; nếu không, chấp nhận khả năng giao lặp và giữ consumer idempotent. Outbox không tự khẳng định người nhận đã xử lý nghiệp vụ; `delivered_at` chỉ là ACK mà publisher đã được nhận theo contract broker.

## 15. Saga: bù trừ khi không thể rollback các công đoạn đã commit

Với workflow dài và nhiều hệ, dùng **Saga** để ghi trạng thái của từng bước và các hành động bù trừ:

```text
S1 Reserve inventory (RESERVED)
  |
  v
S2 Authorize payment (AUTHORIZED)
  |
  v
S3 Confirm order (FAILED_PERMANENT)
  |
  v
C2 Void/reverse authorization (COMPENSATE_PAYMENT)
  |
  v
C1 Release inventory (COMPENSATE_RESERVATION)
  |
  v
COMPENSATED (đã ghi nhận và đối soát mọi compensation)
```

### Không gọi compensation là rollback

- Reservation đã commit có thể tạo trạng thái quan sát được bởi hệ khác; release sau đó là **một thao tác mới**.
- Payment void/refund có thể phát sinh phí, có timeout hoặc có deadline riêng.
- Email đã gửi hoặc hàng đã giao **không thể “unsend”** chỉ bằng một transaction.
- Compensation cũng có thể được replay; cần **stable compensation operation ID**, marker/receipt và xử lý `UNKNOWN_COMPENSATION`.
- Một bước compensation có thể fail tạm thời hoặc vĩnh viễn; workflow cần **compensation ledger** và cảnh báo/manual recovery, không chỉ `catch { compensate(); }`.

### Khi nào hoàn tất workflow?

Một workflow có thể có các terminal outcomes khác nhau:

| Outcome | Ý nghĩa |
|---|---|
| `SUCCEEDED` | Các effect bắt buộc đã hoàn tất theo contract |
| `REJECTED` | Input không hợp lệ và nhánh reject/quarantine đã lưu bền |
| `COMPENSATED` | Những effect đã commit được bù trừ theo policy; audit vẫn còn |
| `PARTIALLY_COMPENSATED` | Có nghĩa vụ bù trừ chưa hoàn tất; **không** coi thành công |
| `NEEDS_MANUAL_REVIEW` | Không thể xác minh/đảo hiệu lực tự động |

Không ép `COMPENSATED` thành “chưa từng có gì xảy ra”; báo cáo/audit có thể phải giữ cả sự kiện gốc và hành động bù trừ. Với các phép tổng hợp tài chính, compensation thường là **sự kiện delta mới** có liên kết tới operation gốc, không âm thầm xóa log lịch sử.

## 16. Batch chạy song song: frontier liên tục đã xác nhận

Trong batch hoặc xử lý incremental theo chunk, các task có thể **kết thúc không theo thứ tự**:

```text
Chunk [0,100)    COMMITTED
Chunk [100,200)  RUNNING
Chunk [200,300)  COMMITTED
Chunk [300,400)  COMMITTED

Đã xác nhận rời rạc: 0-100, 200-300, 300-400.
Contiguous confirmed frontier = 100, KHÔNG PHẢI 400.
```

Nếu chỉ lưu `maxCompletedOffset=400`, crash rồi resume từ 400 sẽ **bỏ qua [100,200)**. Hai lựa chọn:

1. Lưu **set/range hoàn tất** bền, replay các chunk thiếu theo exact range; hoặc
2. Chỉ nâng **frontier liên tục** khi mọi chunk từ ranh giới cũ đến mốc mới đã commit, nhưng vẫn giữ thông tin các chunk hoàn tất phía sau để khi gap được lấp có thể nâng tiếp.

### Java 17: tính frontier từ các chunk đã commit

```java
import java.util.HashMap;
import java.util.Map;

record Chunk(long from, long to) {
    Chunk {
        if (from < 0 || to <= from) {
            throw new IllegalArgumentException("Invalid chunk range");
        }
    }
}

final class ConfirmedFrontier {
    private long nextOffset;
    private final Map<Long, Long> confirmedRanges = new HashMap<>();

    ConfirmedFrontier(long startOffset) {
        if (startOffset < 0) {
            throw new IllegalArgumentException("Negative start");
        }
        nextOffset = startOffset;
    }

    synchronized long confirm(Chunk chunk) {
        if (chunk.to() <= nextOffset) {
            // Range đã thuộc frontier, retry không làm lùi.
            return nextOffset;
        }
        if (chunk.from() < nextOffset) {
            throw new IllegalArgumentException("Overlapping range");
        }
        Long old = confirmedRanges.putIfAbsent(
            chunk.from(), chunk.to()
        );
        if (old != null && old.longValue() != chunk.to()) {
            throw new IllegalStateException("Conflicting range boundary");
        }
        // Chỉ nối từ ranh giới hiện tại, không lấy max rời rạc.
        while (true) {
            Long end = confirmedRanges.remove(nextOffset);
            if (end == null) {
                break;
            }
            nextOffset = end;
        }
        return nextOffset;
    }

    synchronized long frontier() {
        return nextOffset;
    }
}
```

Test:

```java
ConfirmedFrontier f = new ConfirmedFrontier(0L);
if (f.confirm(new Chunk(200, 300)) != 0L
        || f.confirm(new Chunk(300, 400)) != 0L
        || f.confirm(new Chunk(0, 100)) != 100L
        || f.confirm(new Chunk(100, 200)) != 400L
        || f.confirm(new Chunk(200, 300)) != 400L) {
    throw new AssertionError("Skipped an unconfirmed chunk");
}
```

**Giới hạn demo:** `HashMap` chỉ ở RAM, chỉ quản lý các khoảng không chồng lấn đã biết và không xác minh sink receipt. Production cần lưu **confirmed ranges và frontier** bền, transaction/CAS khi nhiều worker xác nhận, kiểm input snapshot và chunk definition; và **chỉ gọi `confirm` sau khi output cùng nhánh lỗi bắt buộc đã được commit**. Nếu chunk thay đổi kích thước/chồng lấn hoặc có hàng không thuộc khoảng, cần giao thức snapshot/range ownership rõ hơn.

### Version output theo chunk

Một sink ghi partial aggregates có thể lưu `(runId,chunkId,groupKey)` với khóa ổn định. Retry cùng chunk phải **replace/no-op** theo version/content, không append rồi merge như hai chunk độc lập. Khi group theo `customerId`, nhiều chunk có thể đóng góp vào cùng customer; bước cuối phải merge **mỗi chunk đúng một lần**, có xử lý overflow, distinct và đồng bộ snapshot.

## 17. Streaming: keyed state, watermark, timer và checkpoint

Trong streaming, “dở dang” không chỉ là request I/O; một operator còn có **state cần tồn tại qua nhiều event**:

| State | Ví dụ | Tại sao chưa thể hoàn tất ngay? |
|---|---|---|
| **Dedup set** | Đã thấy `eventId=e1` | Cần chặn replay trong retention horizon |
| **Window accumulator** | Tổng cửa sổ `[10:00,10:05)` | Cần chờ watermark/allowed lateness |
| **Join pending** | Payment đã đến, Order chưa | Có thể match với event phía khác đến trễ |
| **Session state** | Hai phiên hoạt động tách nhau | Event muộn có thể nối/merge các session |
| **CDC revision state** | Đã thấy entity revision 5 | Cần chống ghi lùi và xử lý gap/DELETE |
| **Output changelog version** | INITIAL v1, UPDATE v2 | Retry/replay không được cộng cả hai bản tổng |

### Restore phải phục hồi một tập state nhất quán

Nếu checkpoint chứa `source offset` nhưng thiếu accumulator hoặc dedup marker tương ứng, replay/skip có thể làm mất hoặc nhân dữ liệu. Một checkpoint khả dụng thường cần phối hợp:

- Source offsets/positions từng partition.
- Keyed/window state, seen IDs, entity revision/tombstone.
- Event-time watermark/timers và pending join/session.
- Changelog emission sequence/output versions.
- Sink transaction/idempotency context theo protocol.

Tùy engine, checkpoint có thể là snapshot phối hợp qua operator; không khẳng định mọi framework tự bao gồm external HTTP/DB sink. Cần xác định **phạm vi exactly-once** theo source–state–sink đã thực sự tham gia.

### Window đã phát INITIAL nhưng chưa FINAL

```text
window [10:00,10:05), lateness=2 min
watermark=10:05 -> INITIAL total=5000
eventTime=10:03 đến trễ, còn hạn -> UPDATE total=8000
watermark=10:07 -> FINAL total=8000
```

Đây là **ba phiên bản của cùng một window result**, không phải ba khoản doanh thu cần cộng. Nếu crash sau UPDATE v2 mà trước checkpoint, engine có thể phát lại v2; sink cần UPSERT theo `(groupKey,windowStart,windowEnd,outputVersion)` hoặc changelog/retraction nhất quán, không append mọi bản total rồi `SUM` chúng.

Nếu event đến sau khi window đã đóng, cần nhánh **TOO_LATE/reconciliation/backfill** theo contract. **Không** tái tạo một accumulator trống có cùng key rồi ghi tổng mới khiến báo cáo bị chia thành hai cửa sổ logic.

### Stream–stream join và pending lâu dài

Nếu Order 10:02 tới sau Payment 10:03 về **processing time**, không vì Order đến muộn mà mặc nhiên bỏ match. Operator phải giữ pending state hai phía đến khi watermark và điều kiện interval join đủ để kết luận. Với outer join, một bản unmatched phát quá sớm có thể phải được retract/update khi match xuất hiện. **Thời hạn dọn state phải dựa trên event-time policy**, không chỉ timer wall clock ngẫu nhiên.

### Thứ tự revision không phải watermark

CDC full after-image revision 7 rồi revision 6 đến sau: không được ghi lùi. Với delta/patch, có thể phải buffer revision thiếu hoặc phục hồi snapshot; watermark event-time không chứng minh chuỗi revision đã đủ. Tương tự, cùng eventId được gửi lại không phải hai cập nhật hợp lệ. **Dedup, version guard và lateness** là ba quy tắc khác nhau.

## 18. Partial aggregate và thay đổi nhóm: bù trừ có tính nhất quán

Với dữ liệu append-only, một event mới có thể đóng góp vào `COUNT`/`SUM` một lần. Nhưng nếu nguồn có `UPSERT` hoặc `DELETE`, kết quả có thể cần **rút đóng góp cũ** rồi thêm đóng góp mới. Đây là một nguồn trạng thái dở dang dễ bị bỏ quên khi group/aggregate được tách thành nhiều stage.

Ví dụ một đơn hàng O9 thay từ nhóm BOOK sang MEDIA:

```text
Trước:
  O9 revision=4, category=BOOK, amount=1000 cent
  sum[BOOK] chứa +1000 từ O9

Sau:
  O9 revision=5, category=MEDIA, amount=1500 cent

Transition đúng:
  sum[BOOK]  -= 1000
  sum[MEDIA] += 1500
  entityState[O9] = revision 5 + new after-image
```

Nếu worker **trừ BOOK rồi crash trước khi cộng MEDIA**, báo cáo thiếu 1.500 cent. Nếu **cộng MEDIA rồi crash trước khi trừ BOOK**, báo cáo tạm bị nhân đôi. Nếu giữ `entityState revision=5` nhưng aggregate chỉ hoàn tất một phía, replay có thể **bỏ qua v5** vì thấy revision đã áp, khiến phần dở dang trở thành vĩnh viễn.

### Hai mô hình an toàn hơn

**Mô hình A — một transaction/state boundary:**

```text
BEGIN TRANSACTION / atomic keyed state transition
  verify entity revision=4
  subtract old contribution
  add new contribution
  set entity revision=5
  write output changelog/outbox intent
COMMIT
```

**Mô hình B — changelog hiệu lực với idempotent consumer:** phát các effect có danh tính:

```text
Effect (O9,revision=5,REMOVE_OLD) -> BOOK -1000
Effect (O9,revision=5,ADD_NEW)    -> MEDIA +1500
```

Mỗi effect phải được lưu và áp lũy đẳng theo khóa, còn workflow chỉ chốt revision khi **cả hai** có receipt; consumer/report cần biết nếu trạng thái đang **TRANSITIONING** và có thể quan sát trung gian. Nếu nghiệp vụ yêu cầu người đọc **không bao giờ** nhìn thấy lệch giữa BOOK/MEDIA, phải dùng một atomic visibility boundary/snapshot publication; ledger bù trừ không tự cung cấp snapshot nguyên tử xuyên hai nơi.

### Pre-aggregate rồi join có thể che trạng thái lỗi

Một công đoạn local pre-aggregation hoàn thành không có nghĩa join với reference đã hoàn thành. Nếu cùng group key được join sang hai dòng dimension do duplicate reference, output có thể bị nhân dù checkpoint hợp lệ. Vì vậy recovery chỉ giữ **trạng thái đúng như đã tính**, không sửa lỗi thuật toán hoặc data contract. Test phục hồi phải đối soát **cardinality, source identity và snapshot version** chứ không chỉ `status=DONE`.

## 19. Phân loại lỗi: retry, reject, reconcile hay bù trừ

Một chính sách lỗi tốt bắt đầu từ **ngữ nghĩa**, không từ tên exception Java:

| Nhóm lỗi | Ví dụ | Xử lý thường hợp lý |
|---|---|---|
| **Input sai vĩnh viễn** | Schema không hợp lệ, tenant thiếu, amount ngoài miền | Quarantine có receipt; không retry vô hạn |
| **Dữ liệu conflict** | Cùng eventId khác payload, dimension key trùng trái contract | Phát conflict, điều tra hoặc fail chunk |
| **Lỗi tạm thời trước side effect** | Network chưa mở request, DB overload trả rõ không nhận | Bounded retry/backoff, giữ source position |
| **Commit outcome không rõ** | Mất kết nối trong lúc COMMIT hoặc HTTP timeout | `UNKNOWN` → query marker/retry idempotent |
| **Thiếu dependency tạm thời** | Reference chưa tới, pending stream join còn hạn | Giữ pending state có TTL/quota, watermark/timeout |
| **Thiếu dependency quá hạn** | Quá deadline match hoặc SLA | Side output, unmatched/correction theo contract |
| **Lỗi tài nguyên** | Queue đầy, disk hết chỗ, state bytes vượt quota | Backpressure/spill/fail an toàn, không ACK mất dữ liệu |
| **Ownership conflict** | Stale epoch, CAS thất bại | Ngừng worker cũ, reload state, không ghi cưỡng ép |
| **Hỏng trạng thái** | Checksum mismatch, checkpoint corrupt | Dừng, restore bản hợp lệ/rebuild từ nguồn, audit |
| **Business compensation** | Đã giữ inventory, payment cuối cùng thất bại | Saga compensation có ID/receipt riêng |

### Không retry mọi `Exception` giống nhau

Ví dụ:

```java
try {
    sink.commit(result);
} catch (Exception error) {
    // SAI nếu không phân loại:
    // 1. Timeout sau commit có thể thành duplicate khi retry mù.
    // 2. Schema conflict là lỗi vĩnh viễn, retry vô hạn không giúp gì.
    // 3. InterruptedException cần xử lý dừng/khôi phục quyền replay.
    retryWithNewOperationId(result); // KHÔNG LÀM!
}
```

Đây là **mã minh họa lỗi thiết kế**, không phải ví dụ để sao chép. Việc tạo operation ID mới cho retry cùng một tác động có thể làm idempotent sink coi đó là hiệu lực mới.

Một API xử lý lỗi nên trả một trạng thái có ngữ nghĩa, ví dụ:

```text
SUCCESS_COMMITTED(receipt)
RETRYABLE_NO_EFFECT(reason)
UNKNOWN_COMMIT(operationKey,remoteRequestRef)
PERMANENT_REJECT(reason)
CONFLICT(existingVersion,attemptedVersion)
COMPENSATION_REQUIRED(effectLedger)
```

Nếu backend không thể phân biệt `RETRYABLE_NO_EFFECT` với `UNKNOWN_COMMIT`, hãy **mặc định bảo thủ** theo đúng contract của backend thay vì tự đoán.

### Dead-letter queue không phải chỗ xóa dữ liệu

Khi một message lỗi vĩnh viễn được chuyển vào DLQ/quarantine, bước lưu **DLQ record bền** phải được xác nhận trước khi ACK nguồn nếu chính sách yêu cầu bảo toàn lỗi. Nên lưu:

- Source position, event ID/tenant ở phạm vi cho phép.
- Loại lỗi/validation code, transform/schema version.
- Payload gốc hoặc tham chiếu được mã hóa/phân quyền phù hợp.
- Retry count và nguyên nhân chuyển DLQ.
- Correlation ID để đối soát.

Không đẩy dữ liệu nhạy cảm vào log công khai hoặc dùng từng event ID làm metric label. DLQ không phải “xong nghiệp vụ” nếu còn quy trình sửa dữ liệu và nạp lại; cần cơ chế **reprocess có dedup/version** rõ ràng.

## 20. Backpressure, quota và trạng thái đang chờ

Không thể cho phép trạng thái dở dang tồn tại không giới hạn trong RAM:

| Tài nguyên | Hạn mức cần cân nhắc | Khi quá tải |
|---|---|---|
| `queuedWorkCount`, `queuedBytes` | Số item/bytes đang đợi | Pause nguồn, admission reject an toàn |
| `inFlightSinkWrites` | Số request chưa có outcome | Giới hạn concurrency và retry |
| `unknownCommitCount` | Tác động không rõ commit | Reconcile, hạn chế gửi mới, cảnh báo |
| `pendingJoinPerKey` | Số bản chờ match | Watermark/TTL/spill theo contract |
| `windowStateBytes` | Số state/bytes cửa sổ còn hạn | Dọn sau close, checkpoint; không xóa sớm |
| `outboxBacklogAge` | Message chưa publish/ACK | Tăng throughput an toàn, ưu tiên xử lý backlog |
| `stagingDiskBytes` | Intermediate artifacts/chunk attempts | Cleanup sau manifest, quota và spill |
| `retryAttempts` / `retryAge` | Retry storm | Budget/backoff/jitter, chuyển manual khi cần |
| `leasesInTransition` | Work có owner không rõ | Coordinator/fencing, không cùng lúc ghi từ hai chủ |

### Một semaphore chỉ bảo vệ đúng resource được gắn

`Semaphore(8)` đặt quanh `writeAsync()` rồi thả ngay khi API trả future **không giới hạn 8 remote writes chưa xong**. Phải giữ permit tới completion theo giao thức. Nhưng nếu client future timeout trong khi remote vẫn chạy, permit release lúc timeout có thể khiến **remote in-flight thực tế vượt 8**. Với yêu cầu hard cap, cần khả năng hủy có xác nhận hoặc theo dõi unknown remote operations và idempotency/lease đúng.

### Nguồn phải nhận tín hiệu điều tiết

```text
Source (replayable) -> bounded work queue -> stages
          ^                                |
          |                                v
          +------ PAUSE / reduce demand <- sink full
```

Khi downstream đầy, không ghi progress/ACK cho event chưa được tiếp nhận bền hoặc giải quyết. Trong batch hữu hạn, có thể giới hạn **outstanding chunks** bằng completion service/queue bounded; trong streaming, dùng cơ chế pause partition/demand/backpressure của runtime, không tạo vô hạn `CompletableFuture`.

### Retention phải bao phủ khả năng replay

Xóa dedup marker, tombstone hoặc output receipt trước khi hết thời gian producer/broker có thể retry sẽ làm replay thành event mới. Retention nên tính cả log retention, outage dài, backfill, replay từ snapshot cũ và SLA xử lý tranh chấp. Nếu cần purge, hãy thiết kế **cutoff/snapshot-based archival** hoặc nơi lưu bằng chứng khác, không tuyên bố lũy đẳng vô hạn khi marker chỉ giữ vài phút.

## 21. Giám sát và đối soát trạng thái dở dang

Một dashboard chỉ đếm `processedRows` dễ che giấu phần đang lỗi. Nên đo theo stage, source, partition, owner và sink (không dùng từng eventId/PII làm metric label có cardinality rất lớn):

| Metric | Cách hiểu |
|---|---|
| `work_new_count` / `work_running_count` | Công việc chưa claim / đang xử lý |
| `work_staged_count` | Đã có artifact nhưng chưa có sink commit |
| `sink_unknown_count` / `unknown_oldest_age` | Phần hiệu lực chưa xác định kết quả |
| `sink_committed_count` | Số tác động có receipt bền theo grain |
| `progress_committed_count` | Số chunk/offset đã chốt an toàn |
| `replay_attempts` / `idempotency_hits` | Retry có được chặn tác động lặp không |
| `payload_conflicts` / `state_version_conflicts` | Sai key/payload hoặc CAS thất bại |
| `stale_owner_fenced_writes` | Worker cũ bị từ chối ở ranh giới ghi |
| `outbox_pending_count` / `outbox_age_p95` | Tốc độ hội tụ DB → broker |
| `compensation_pending_count` | Saga chưa bù trừ đủ |
| `dlq_durable_count` / `reject_ack_lag` | Nhánh lỗi đã được giải quyết bền |
| `checkpoint_lag` / `restore_duration` | Khả năng phục hồi |
| `unmatched_join_age` / `late_events` | Pending join/window và dữ liệu quá hạn |
| `queue_bytes` / `backpressure_time` | Nghẽn tài nguyên gây tồn đọng |
| `reconciliation_mismatches` | Sai lệch so với bản tính lại theo cùng snapshot |

### Kiểm các bất biến về số lượng

Với một tập **delivery attempts** đã được phân loại thành các nhánh rời nhau theo cùng cutoff:

\[
\text{attempts}=
\text{accepted}+\text{rejectedBeforeAdmission}
\]

Phương trình này nói về **admission**, không nói đã commit. Đối với một snapshot các work đã nhận, có thể phân rã thành `QUEUED/RUNNING/STAGED/SINK_UNKNOWN/SINK_COMMITTED/DONE` nếu mỗi work **được đếm một lần ở đúng một state**, đồng thời cần xử lý riêng những workflow có nhiều sink mà các trạng thái hiệu lực chồng lấn.

**Một work DONE có thể có nhiều delivery attempt**, và một lần join có thể tạo nhiều output. Không ép `inputRows = outputRows` nếu có filter/group/join N:M. Đối soát phải theo **business event identity, output grain và version**, không chỉ số message.

### Bản tính lại làm nguồn sự thật kiểm định

Với một snapshot đã chốt và hợp đồng normalize/filter/join/aggregate xác định, có thể dựng **batch reference** rồi đối chiếu:

1. Unique source events đã được chấp nhận.
2. Rejected records được lưu bền theo policy.
3. Reference snapshot ID, transform version, window/cutoff.
4. Số match, số output, total cents và overflow/conflict.
5. Phiên bản kết quả đang có hiệu lực, không cộng INITIAL/UPDATE/FINAL như ba giao dịch.
6. Những work còn `UNKNOWN`, outbox chưa phát, compensation chưa xong.

Chỉ so kết quả ở **cùng thời điểm logic và cùng snapshot**. Streaming có allowed lateness và late-event policy có thể khác batch tính lại mọi dữ liệu lịch sử; khi đó mismatch cần được giải thích bằng policy/correction path, không tự kết luận một bên sai mà chưa đồng nhất cutoff.

## 22. Ma trận kiểm thử: tiêm lỗi tại từng ranh giới

Kiểm thử lỗi nên **tách phép tính, staging, sink commit, tiến độ và phục hồi**, có điểm dừng xác định bằng latch/fault injection. `Thread.sleep` ngẫu nhiên không chứng minh được các cửa sổ lỗi đã được bao phủ.

| Ca | Điều kiện / fault injection | Kỳ vọng |
|---|---|---|
| Lỗi trước validate | Crash ngay sau read | Replay; không mất input |
| Lỗi validate vĩnh viễn | Event thiếu tenant hoặc amount sai | Quarantine bền rồi mới chốt nhánh lỗi |
| Crash sau normalize RAM | Chưa staging/commit | Tính lại từ input; không coi đã xong |
| Stage artifact ghi dở | Upload 7/10 part, thiếu manifest | Reader không thấy bản hoàn chỉnh |
| Stage artifact đã commit | Crash trước enrichment | Restore/sử dụng đúng artifact version hoặc tính lại an toàn |
| Hai attempt cùng work key | Cùng nội dung, khác attempt ID | Một staged artifact/effect có hiệu lực |
| Cùng work key khác payload | Source snapshot/version không đồng nhất | Conflict, không ghi đè ngầm |
| Sink commit trước ACK | Cắt kết nối sau remote commit | `UNKNOWN_COMMIT` → retry/query cùng operation key; không nhân effect |
| Sink commit trước checkpoint | Crash đúng sau commit | Replay an toàn; progress tiếp tục |
| Checkpoint trước sink | Cố tình thiết kế sai rồi crash | Kiểm chứng rủi ro mất output; bác bỏ thiết kế |
| Progress write timeout | DB có thể đã nâng offset | Readback/CAS; không skip/ghi lùi |
| Transaction DB lỗi giữa marker và effect | Inject exception trước COMMIT | Rollback cả marker/effect |
| Partial multi-sink | DB commit, broker lỗi | Outbox giữ intent; không báo toàn workflow DONE |
| Outbox crash sau broker ACK | Chưa mark delivered | Có thể gửi lại M; consumer inbox không double-apply |
| Inbox crash sau DB commit | Chưa ACK broker | Redelivery không nhân projection |
| Saga thất bại giữa đường | Inventory giữ, payment fail | Compensation được enqueue và theo dõi tới terminal |
| Compensation timeout | Remote release có thể đã commit | Retry cùng compensation ID, không release hai lần |
| Parallel chunks out of order | Chunk 0,2,3 xong; chunk 1 chậm | Frontier chỉ qua chunk 0 |
| Parallel chunks gap được lấp | Chunk 1 commit sau đó | Frontier nhảy qua 1,2,3 đã được xác nhận |
| Join pending mất worker | Một phía đã nhận, phía kia chưa | Restore pending state từ checkpoint; không bỏ match |
| Window INITIAL trước crash | Event muộn tạo UPDATE sau restore | Kết quả v2 thay v1, không append tổng bị nhân |
| Late sau cleanup | Event tới sau deadline event-time | Side output/reconcile, không tạo lại accumulator từ 0 |
| CDC v7 trước v6 | Stale version đến sau | Không ghi lùi entity; tombstone còn hiệu lực |
| Move group partially applied | Trừ BOOK, chưa cộng MEDIA | Transaction/replay/bù trừ khôi phục đủ |
| Queue đầy | Downstream chậm, producer nhanh | Backpressure, không ACK record chưa an toàn |
| Quota state / disk đầy | Pending join/window hoặc staging tăng | Fail an toàn, không xóa state còn trách nhiệm |
| Worker cũ sau rescale | Epoch 7 ghi sau epoch 8 | Stale write bị fence |
| Data corruption | Staging checksum mismatch | Không tái sử dụng artifact; rebuild/quarantine |
| Replay sau marker TTL | Retention quá ngắn | Phát hiện lỗ hổng idempotency, cần policy dài hơn |
| Restart toàn job | Source offset cũ và sink output đã commit | Đối soát kết quả cuối không mất/nhân |

### Kiểm thử cụ thể dựa trên Java 17 ở mục 10

Trong `main` của `PartialPipelineRecoveryDemo`, có thể thêm tình huống crash **sau staging**:

```java
WorkKey secondKey = new WorkKey("run-91", "chunk-08");
Batch secondBatch = new Batch(
    secondKey, "source-S1", "transform-v4",
    List.of(new Payment("e3", 500L))
);
try {
    recovered.execute(secondBatch, Fault.AFTER_STAGE);
    throw new AssertionError("Expected stage crash");
} catch (SimulatedCrash expected) {
    // Artifact đã được stage nhưng sink chưa commit.
}

if (stages.size() != 2
        || sink.committedCount() != 1
        || progress.doneCount() != 1) {
    throw new AssertionError("Crash stage mutated later phases");
}

recovered.execute(secondBatch, Fault.NONE);
if (sink.committedCount() != 2
        || progress.doneCount() != 2
        || sink.result(secondKey).totalCents() != 500L) {
    throw new AssertionError("Retry did not finish staging");
}
```

Với **cùng work key nhưng payload khác**, test phải nhận `STAGING_CONFLICT` hoặc `SINK_CONFLICT` theo thứ tự kiểm. Nếu logic chỉ nhìn `DONE` và bỏ qua mọi request có cùng key mà không xác minh canonical content/version, một caller lỗi có thể che giấu xung đột. Trong hệ thật, kiểm conflict thường nằm ở sink/marker bền, không dựa vào caller tự nhớ payload.

### Fault injection phải quan sát backend thật

Java demo không kiểm được:

- Mất điện gây mất dữ liệu trên disk khi chưa fsync/commit.
- Database transaction commit nhưng TCP connection bị cắt trước ACK.
- Một lệnh HTTP đã chạy ở remote sau khi client timeout.
- Worker cũ đang giữ request in-flight khi lease hết.
- Kafka/broker rebalance hoặc fencing producer.
- Checkpoint timer/watermark thật sau restore.
- Object storage publish manifest với nhiều part.

Muốn xác nhận mức bảo đảm production, cần **test integration có backend thật**, inject lỗi network/process ở các ranh giới, đọc lại commit marker và so trạng thái source–sink sau khi phục hồi. Không tự gắn nhãn “exactly-once end-to-end” từ một mô phỏng RAM.

## 23. Quy trình điều tra khi phát hiện work kẹt dở dang

Khi dashboard thấy một work quá hạn ở `RUNNING`, `STAGED` hoặc `SINK_UNKNOWN`, quy trình điều tra nên dựa trên **bằng chứng bền**, không sửa trực tiếp status để làm dashboard xanh:

1. **Định danh work:** lấy `workId`, source snapshot/partition/offset, schema/transform/reference version và owner epoch.
2. **Xác nhận quyền sở hữu:** owner hiện tại là ai? Lease có hết không? Có stale worker/request đang chạy cần fence không?
3. **Kiểm artifact:** staging URI, manifest, checksum và liệu artifact có thể tái lập từ source snapshot không.
4. **Kiểm sink:** stable operation key, receipt/transaction marker và trạng thái commit thật tại backend.
5. **Kiểm phụ thuộc:** outbox/inbox, join pending, late-event/window timer hoặc compensation chưa xong.
6. **Phân loại lỗi:** retryable chắc chắn chưa tạo effect, unknown commit, conflict vĩnh viễn, dữ liệu hỏng hay sai policy.
7. **Chọn hành động:** retry cùng key/version, tiếp tục từ stage đã commit, bù trừ, rebuild theo snapshot hoặc chuyển manual review.
8. **Xác minh cuối:** so committed output, progress và số liệu đối soát; chỉ đánh dấu DONE khi tất cả nghĩa vụ bắt buộc đã kết thúc an toàn.

### Không sửa tiến độ thủ công mà không hiểu hậu quả

Ví dụ operator muốn “chữa” work kẹt bằng cách đẩy offset từ 100 lên 200. Nếu sink vẫn chưa commit phần `[100,200)`, thao tác này có thể làm mất kết quả mà không còn đường tự phục hồi. Khi cần thao tác thủ công khẩn cấp, nên tạo **bản ghi quyết định có audit**, giữ snapshot/offset cũ để replay, và có quy trình đối soát trước và sau. Trường hợp unknown remote commit phải được xử lý bằng idempotency/reconciliation chứ không chỉ đổi trường `state='DONE'`.

## 24. Checklist thiết kế trước khi đưa pipeline vào vận hành

1. **Work và business operation key** đã tách đúng chưa? Một event được replay qua run/chunk khác có còn được bảo vệ không?
2. **Công đoạn nào có side effect?** Công đoạn nào có thể tính lại thuần từ input snapshot; công đoạn nào bắt buộc cần receipt bền?
3. **Mỗi state dở dang** có mô tả evidence và quy tắc resume, retry, reject hay compensation không?
4. **Source position** có bị chốt trước khi output/nhánh lỗi bắt buộc được xác nhận an toàn không?
5. **UNKNOWN_COMMIT** được xử lý bằng stable key và query/conditional retry, không giả định timeout là rollback chứ?
6. **Một transaction** có bao trùm đúng consistency boundary không? Có tự suy rộng transaction DB sang broker/HTTP không?
7. **Multi-sink effect ledger** có theo dõi từng effect, các dependency và terminal outcome riêng không?
8. **Outbox/inbox** có marker unique, canonical payload/version, retention và replay lũy đẳng không?
9. **Compensation** có operation ID, receipt, retry/reconcile và audit riêng không? Có chấp nhận hiệu lực không thể đảo hoàn toàn không?
10. **Stage artifact** có immutable version/manifest/checksum và chỉ đọc khi committed không?
11. **Progress song song** có lưu confirmed ranges hoặc chỉ nâng contiguous frontier, không lấy max offset bừa không?
12. **Stateful streaming** có restore keyed/window/join/seen state, watermark/timers và emission versions đồng bộ với source progress không?
13. **Late event/CDC** có update/retraction, version guard, tombstone và correction path sau finalize không?
14. **Group chuyển khóa** có atomic old-contribution removal + new-contribution addition hoặc effect ledger có idempotency không?
15. **Fencing** có ngăn stale worker tại sink/state store, kể cả request đã gửi trước khi lease hết không?
16. **Backpressure** có giới hạn task, bytes, in-flight sink, pending join, retry/unknown outcomes mà không drop âm thầm không?
17. **Quarantine/DLQ** có receipt bền trước khi ACK nguồn, và quy trình reprocess đúng identity/version không?
18. **Retention** của marker, tombstone, receipt và snapshots có đáp ứng replay/backfill horizon thực tế không?
19. **Metrics/đối soát** có phân biệt attempts, staged, committed, checkpointed, compensated và unknown ở cùng cutoff không?
20. **Fault injection** đã có các điểm cắt sau stage, trước/sau sink commit, trước/sau checkpoint, cross-sink, rescale và network timeout chưa?
21. **Phạm vi cam kết** at-least-once/idempotent effect/exactly-once đã được viết chính xác cho từng source–state–sink không?

**Kết luận:** xử lý trạng thái dở dang giữa nhiều công đoạn là bài toán **quyền sở hữu, bằng chứng commit và điều phối phục hồi**. Một công đoạn tính xong trong RAM chưa đồng nghĩa kết quả bền; một HTTP timeout không đồng nghĩa giao dịch đã rollback; một chunk có kết quả ở vài partition chưa đủ để nâng checkpoint toàn batch. Hãy chia rõ **stage state, effect state và source progress**, chọn transaction cho những hiệu lực thật sự có thể commit chung, còn các ranh giới nhiều hệ phải dùng stable operation key, idempotent sink, outbox/inbox, reconciliation và compensation khi cần. Khi kết hợp các cơ chế ấy với **checkpoint nhất quán, frontier liên tục, fencing, watermark/state retention, backpressure và fault-injection tests**, pipeline DATA_PROCESSING có thể tiếp tục sau sự cố **mà không âm thầm bỏ qua dữ liệu, nhân tác động hoặc công bố kết quả dở dang như đã hoàn tất**.
