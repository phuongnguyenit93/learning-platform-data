# Xác định khi nào kết quả được phép nhìn thấy

Một pipeline bán hàng đọc 10 triệu giao dịch, chuẩn hóa mã danh mục, lọc record lỗi, join bảng tham chiếu, tính doanh thu theo ngày rồi ghi kết quả vào database. Sau khi xử lý 90% dữ liệu, bảng tổng hợp đã có hàng nghìn dòng hợp lệ. **Có nên để dashboard đọc bảng ấy ngay không?** Nếu dashboard đọc lúc worker đang ghi nửa chừng, người dùng có thể nhìn thấy báo cáo thiếu tiền. Nếu một batch ghi thành công nhưng validation cuối thất bại, dữ liệu đã lưu có nên được xem là báo cáo chính thức? Trong streaming, tổng cửa sổ lúc 10:05 đã phát, nhưng đến 10:06 có thêm sự kiện đến muộn: lúc nào tổng đó mới là “cuối cùng”?

Để trả lời, cần phân biệt **xử lý xong**, **ghi bền vững**, **commit**, **đủ điều kiện nghiệp vụ**, **công bố**, **được phép đọc** và **kết quả cuối**. Những mốc này có thể khác nhau. Một dữ liệu đã nằm trên đĩa chưa chắc được phép hiển thị; ngược lại, một báo cáo được hiển thị sớm có thể hợp lệ nếu được gắn nhãn **tạm thời** và downstream biết nó có thể thay đổi.

Bài thuộc chương **Công bố đầu ra** của module **DATA_PROCESSING**. Chúng ta sẽ thiết kế hợp đồng về thời điểm nhìn thấy kết quả của pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API; đồng thời áp dụng cho batch, streaming, phân tán, keyed state, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **internal progress**, **durable write**, **transaction commit**, **publication** và **consumer visibility**.
2. Xác định những điều kiện cần trước khi một kết quả được nhìn thấy: đủ dữ liệu, kiểm chứng hợp đồng, đúng phiên bản, commit bền vững và chính sách chất lượng.
3. Thiết kế các trạng thái `STAGING`, `PROVISIONAL`, `FINAL`, `REVISED` hoặc một mô hình phiên bản tương đương, với quyền đọc rõ ràng.
4. Dùng **staging + atomic publication pointer/manifest** để người đọc không thấy tập dữ liệu đang được ghi dở.
5. Phân biệt **atomic visibility** với **exactly-once effect**, isolation level, idempotency và độ chính xác nghiệp vụ.
6. Công bố kết quả streaming theo event time, watermark, allowed lateness và các lần upsert/retraction.
7. Thiết kế khóa kết quả, revision, thời điểm hiệu lực, thời điểm công bố và hợp đồng consumer để tránh cộng lặp các snapshot.
8. Viết Java 17 minh họa snapshot bất biến và chuyển phiên bản hiển thị theo điều kiện công bố.
9. Kiểm thử lỗi trước/sau commit, reader đồng thời, data correction, nhiều partition và các ngưỡng công bố.

## 2. Công bố là một ranh giới riêng trong vòng đời dữ liệu

Hãy xét một bản tổng hợp doanh thu của ngày D:

```text
READ    -> NORMALIZE -> FILTER -> JOIN -> AGGREGATE
             -> STAGE OUTPUT
             -> VALIDATE / RECONCILE
             -> COMMIT PUBLICATION
             -> CONSUMERS READ
```

Ở mỗi mốc, ta có thể nói một điều khác nhau:

| Mốc | Điều đúng ở mốc ấy | Điều **chưa** được suy ra |
|---|---|---|
| Đã đọc event | Worker đã nhận payload | Event đã được xử lý hoặc commit |
| Đã tính trong RAM | Tổng nội bộ đã cập nhật | State sống sót qua crash |
| Đã ghi staging | Output tồn tại trong vùng tạm | Người dùng được phép thấy |
| Đã commit một transaction | Một nhóm thao tác bền vững trong phạm vi transaction | Toàn bộ ngày/partition đã đầy đủ |
| Quality gate PASS | Kết quả đáp ứng các kiểm tra đã định | Publication pointer đã chuyển |
| Đã publish | Một phiên bản được chỉ định là phiên bản nhìn thấy | Dữ liệu vĩnh viễn không cần correction |
| Consumer đã đọc | Consumer nhìn thấy phiên bản theo giao thức của nó | Mọi consumer đều đã xử lý hoặc ACK |

**Quy tắc cốt lõi:** trạng thái xử lý nội bộ không được tự động trở thành trạng thái hiển thị công khai. Publication là một **quyết định có hợp đồng và bằng chứng**, không chỉ là thời điểm vòng lặp xử lý kết thúc.

### 2.1. Bốn trục thời gian

Một sự kiện hoặc snapshot có thể mang:

- **Event time:** thời điểm sự kiện xảy ra trong nghiệp vụ.
- **Processing time:** thời điểm operator thực thi.
- **Commit time:** thời điểm state/output được commit bền vững trong hệ có giao dịch.
- **Publication time:** thời điểm phiên bản được phát hành cho đối tượng đọc.

Ví dụ: giao dịch xảy ra 09:59, được xử lý 10:04, sink commit 10:04:02, còn báo cáo ngày được publish 10:15 sau khi đối soát. Không được dùng `processingTime=10:04` để suy rằng báo cáo chắc chắn đã công bố hay dùng `publicationTime` thay thế `eventTime` khi chia cửa sổ.

### 2.2. Sẵn có về vật lý khác được phép nhìn thấy

Một file nằm trong object store hoặc một row nằm trong bảng không có nghĩa nó phải được dashboard lấy vào báo cáo. Hệ thống có thể dùng:

1. Quyền truy cập chỉ cho worker vào **staging**.
2. Một bảng **publication index/pointer** cho biết snapshot nào đang active.
3. Query của consumer chỉ đi qua **published view**.
4. Metadata của snapshot có `status`, `revision`, `quality` và `sourceScope`.

Để bảo đảm, **mọi consumer thuộc hợp đồng** phải đọc theo publication pointer hoặc giao thức snapshot tương đương. Nếu người dùng vẫn truy cập trực tiếp staging table, ranh giới công bố chỉ là quy ước chứ không phải bảo đảm kỹ thuật.

## 3. Hợp đồng “khi nào được nhìn thấy” phải định nghĩa những gì?

Một output contract tối thiểu:

| Thuộc tính | Ví dụ | Câu hỏi phải trả lời |
|---|---|---|
| `datasetId` | `daily-sales` | Công bố tập dữ liệu nào? |
| `logicalScope` | `2026-11-29` | Ngày, cửa sổ hoặc partition nào? |
| `sourceSnapshot` | `batch-snapshot-042` | Nguồn đã chốt ở phiên bản nào? |
| `logicVersion` | `sales-v3` | Quy tắc normalize/join/aggregate nào? |
| `referenceVersion` | `products-v8` | Join/FX theo phiên bản tham chiếu nào? |
| `expectedUnits` | 20 partition | Phạm vi đầy đủ được xác định ra sao? |
| `completedUnits` | 20 | Unit nào đã commit? |
| `errorPolicy` | QUARANTINE tối đa 0 theo hợp đồng này | Có cho phép thiếu dữ liệu không? |
| `validation` | sum/count/schema/uniqueness PASS | Điều kiện kiểm chứng nào bắt buộc? |
| `visibility` | `PROVISIONAL` hoặc `FINAL` | Người đọc được diễn giải kết quả như thế nào? |
| `revision` | 3 | Phiên bản mới thay cho phiên bản nào? |
| `publicationId` | `pub-20261129-r3` | Idempotency và audit khi publish |
| `effectiveAt` và `publishedAt` | Thời gian nghiệp vụ và thời điểm phát hành | Sự khác nhau giữa hiệu lực và thông báo |
| `readerContract` | Query active snapshot; không đọc staging | Ai thấy gì và với isolation nào? |

**Không suy “đã xử lý hết” từ số worker hoàn thành nếu không xác định tập unit bắt buộc.** Một job có 19/20 partition thành công không thể được đánh dấu FULL chỉ vì mọi worker đang chạy đã ngừng.

### Ba câu hỏi quyết định

1. **Đúng phạm vi chưa?** Các source partition, event và reference snapshot cần thiết đã được xử lý đúng chính sách chưa?
2. **Đúng kết quả chưa?** Validation, dedup, join cardinality, currency/unit, checksum, quality budget và reconciliation có đạt không?
3. **Đã công bố an toàn chưa?** Sink đã commit bền vững, phiên bản đã đổi nguyên tử, consumer không thấy dữ liệu ghi nửa chừng và có đường phục hồi nếu publish thất bại chưa?

Chỉ khi cả ba đều được chứng minh ở mức cần thiết, ta mới có thể gọi output là **FINAL được công bố**. Nếu nghiệp vụ cho phép nhìn thấy sớm, phải có **hợp đồng PROVISIONAL riêng**.

## 4. Các trạng thái vòng đời và quyền hiển thị

Một mô hình thực dụng:

| Trạng thái | Mục đích | Ai được xem? | Có được sửa không? |
|---|---|---|---|
| `BUILDING` | Operator đang tạo kết quả | Worker/chủ job | Có |
| `STAGING` | Output đã ghi vào vùng tạm, đang kiểm chứng | Validator/owner | Có thể thay hoặc huỷ |
| `VALIDATED` | Đã qua bộ kiểm tra, chờ quyết định publish | Publisher | Không nên sửa dữ liệu đã ký kiểm chứng |
| `PROVISIONAL` | Đã phát hành **tạm** với phạm vi/độ đầy đủ rõ | Consumer cho phép dữ liệu tạm | Có thể bị thay bằng revision mới |
| `FINAL` | Đã phát hành theo ngưỡng hoàn tất của hợp đồng | Consumer báo cáo chính thức | Sửa qua **revision/correction mới**, không âm thầm mutate |
| `REVOKED` / `SUPERSEDED` | Phiên bản không còn là lựa chọn active | Audit/replay theo quyền | Giữ provenance, không dùng làm current |
| `FAILED` / `BLOCKED` | Không đủ điều kiện công bố | Owner/điều tra | Không được hiển thị là kết quả thành công |

Không bắt buộc mọi hệ dùng đúng các tên trên. Nhưng phải có **tính phân biệt** giữa dữ liệu đang xây, dữ liệu đủ điều kiện công bố, dữ liệu tạm, dữ liệu cuối và dữ liệu cũ đã bị thay thế.

### 4.1. FINAL không nhất thiết là không bao giờ đổi

`FINAL` thường có nghĩa: *tại thời điểm công bố, phiên bản này đáp ứng ngưỡng hoàn tất đã định*; nó không nhất thiết cam kết không bao giờ có bản điều chỉnh pháp lý hoặc giao dịch bổ sung.

Nếu phát hiện correction lịch sử:

```text
FINAL revision=2 -> correction được phê duyệt
                  -> STAGING revision=3
                  -> kiểm chứng revision=3
                  -> FINAL revision=3 được publish
                  -> revision=2 trở thành SUPERSEDED
```

Consumer cần định nghĩa rõ đang xem **current revised final** hay **as-published at a previous time**. Đừng âm thầm ghi đè các row cũ nếu cần tái lập báo cáo đã xuất.

### 4.2. PROVISIONAL cần có giới hạn công khai

Một kết quả tạm nên công bố:

```text
status            = PROVISIONAL
scope             = sales/2026-11-29
revision          = 1
completedUnits    = 18
expectedUnits     = 20
quarantinedEvents = 3
publishedAt       = ...
isFinal           = false
```

Người đọc biết nó chỉ phản ánh phần dữ liệu đã nhận, **không được thay số liệu chính thức** nếu báo cáo tài chính yêu cầu đầy đủ 20 unit và không cho thiếu giao dịch. Không được đặt nhãn FINAL chỉ vì UI muốn hiển thị một con số thay cho ô trống.

## 5. Những điều kiện để xuất bản kết quả batch

Batch hữu hạn thường có một phạm vi xác định: danh sách file, các ngày, source snapshot, hoặc tập partition/offset.

Giả sử báo cáo ngày D cần 20 file từ 4 nguồn:

```text
EXPECTED INPUT:
  source A: 8 files
  source B: 6 files
  source C: 4 files
  source D: 2 files
TOTAL: 20 required work units
```

Các điều kiện gate:

1. **Input scope đã chốt:** tên, version, fingerprint và tập file/partition đầu vào bất biến cho lần chạy.
2. **Tất cả unit bắt buộc đã commit:** không tính những task chỉ bắt đầu hoặc chạy xong RAM.
3. **Không có unit bị STOP/FAILED chưa khôi phục** trong phạm vi FINAL.
4. **Schema và reference version nhất quán:** một worker không tự join mapping cũ khi worker khác dùng mapping mới.
5. **Output có đủ khóa kết quả:** ngày, category, currency, logicVersion; không cộng USD với VND.
6. **Đối soát thành công:** count, sum, uniqueness, join cardinality, checksum và quy tắc chất lượng.
7. **Quarantine/skip nằm đúng hợp đồng:** record không hợp lệ không được âm thầm biến mất.
8. **Output đã ghi bền vững:** tất cả staging object/row thực sự sẵn sàng, không chỉ Future thành công ở client.
9. **Publish nguyên tử theo giao thức:** một thao tác chuyển active snapshot, không cho consumer thấy 9/10 file mới.
10. **Truy cập và retention phù hợp:** không công bố dữ liệu nhạy cảm cho consumer không có quyền.

Nếu một điều kiện sai, chính sách có thể là **BLOCK publication**, tiếp tục xử lý bổ sung hoặc công bố **PROVISIONAL** theo hợp đồng riêng; không nên tự bỏ gate để chạy cho “kịp SLA”.

### Khi một source chưa về kịp

Giả sử 19/20 file đã xử lý, file cuối đang đến muộn:

- Nếu dashboard **cho phép tạm**, có thể publish PROVISIONAL với `completed=19/20` và cảnh báo.
- Nếu bảng tổng phục vụ **quyết toán chính thức**, phải giữ bản FINAL trước đó hoặc không công bố cho ngày D.
- Nếu nguồn chậm do sự cố, việc hệ thống xử lý không có exception **không** biến dữ liệu thiếu thành dữ liệu đầy đủ.

## 6. Staging và một publication pointer: cách ngăn nhìn thấy nửa dữ liệu

Mô hình phổ biến:

```mermaid
flowchart LR
    A[Input snapshot] --> B[Workers: normalize / join / aggregate]
    B --> C[Staging data cho run R]
    C --> D[Validate + reconcile R]
    D -->|PASS| E[Atomic publish pointer]
    D -->|FAIL| F[BLOCK / sửa và chạy lại]
    E --> G[Published view / API]
    G --> H[Dashboard, downstream]
    I[Old immutable snapshot] -.-> E
```

Thay vì ghi trực tiếp vào các row mà consumer đang đọc, mỗi lần chạy tạo một **snapshot bất biến**:

```text
staging/daily-sales/2026-11-29/run-41/
  part-000.parquet
  part-001.parquet
  ...
  manifest.json

staging/daily-sales/2026-11-29/run-42/
  part-000.parquet
  part-001.parquet
  ...
  manifest.json
```

`manifest` có thể chứa danh sách file, size, checksum, schemaVersion, sourceSnapshot, logicVersion và số record. Chỉ sau khi tất cả thành phần được xác minh, một **publication pointer** (hoặc table snapshot metadata) chuyển từ `run-41` sang `run-42`.

### 6.1. Vì sao không công bố bằng cách ghi đè trực tiếp?

Nếu 10 file dữ liệu được ghi đè từng file:

```text
10:00 Consumer thấy file mới #1, #2 + file cũ #3..#10
10:01 Worker ghi xong #3, #4
10:02 Worker crash
```

Consumer đã đọc một **tập dữ liệu hỗn hợp nhiều phiên bản**, có thể không có bản tổng đúng nào từng tồn tại. Một snapshot bất biến và pointer cập nhật nguyên tử giải quyết vấn đề này **nếu consumer đọc theo pointer và snapshot đã tham chiếu có đủ file**.

### 6.2. Object storage không mặc nhiên cung cấp atomic rename nhiều file

Không dựa vào giả định rằng đổi tên một **thư mục** trên mọi object store là nguyên tử. Nhiều object storage dùng namespace theo key; rename có thể được triển khai bằng copy/delete, **không** phải transaction nhiều object.

Để có snapshot visibility:

1. Ghi file vào key riêng cho run, không ghi đè snapshot active.
2. Đợi upload thành công và kiểm tra manifest/checksum theo giao thức.
3. Ghi manifest cuối hoặc commit marker bền vững.
4. Cập nhật pointer/snapshot catalog bằng thao tác **compare-and-swap/transaction** mà storage hoặc catalog thực sự hỗ trợ.
5. Consumer chỉ theo pointer tới **committed manifest**.
6. Dọn staging cũ bằng retention/GC sau khi chắc chắn không còn reader/recovery cần.

Nếu hệ thống dùng định dạng bảng có transaction log và snapshot commit (ví dụ một table format hỗ trợ snapshot), phải theo đúng giao thức của định dạng và connector. Việc tự tạo file `_SUCCESS` đơn lẻ không bảo đảm tính nguyên tử của mọi thao tác nếu consumer không tuân quy tắc và không có commit protocol rõ.

## 7. SQL: pointer công bố trong cùng database transactional

Ví dụ PostgreSQL cho báo cáo tổng hợp theo ngày, currency, category. Mỗi `run_id` có một tập dữ liệu riêng. Consumer không đọc thẳng bảng staging mà phải lọc theo `published_outputs`.

### 7.1. Schema minh họa

```sql
CREATE TABLE output_runs (
    run_id           TEXT PRIMARY KEY,
    dataset_id       TEXT NOT NULL,
    business_day     DATE NOT NULL,
    revision         BIGINT NOT NULL CHECK (revision > 0),
    run_status       TEXT NOT NULL CHECK (
        run_status IN ('STAGING','VALIDATED','BLOCKED')
    ),
    expected_units   BIGINT NOT NULL CHECK (expected_units > 0),
    completed_units  BIGINT NOT NULL CHECK (completed_units >= 0),
    open_quarantine  BIGINT NOT NULL CHECK (open_quarantine >= 0),
    quality_passed   BOOLEAN NOT NULL,
    reconciled       BOOLEAN NOT NULL,
    logic_version    TEXT NOT NULL,
    source_snapshot  TEXT NOT NULL,
    UNIQUE (dataset_id, business_day, revision)
);

CREATE TABLE output_rows (
    run_id         TEXT NOT NULL REFERENCES output_runs(run_id),
    currency       TEXT NOT NULL,
    category       TEXT NOT NULL,
    event_count    BIGINT NOT NULL CHECK (event_count >= 0),
    total_cents    BIGINT NOT NULL,
    PRIMARY KEY (run_id, currency, category)
);

CREATE TABLE published_outputs (
    dataset_id      TEXT NOT NULL,
    business_day    DATE NOT NULL,
    active_run_id   TEXT NOT NULL REFERENCES output_runs(run_id),
    revision        BIGINT NOT NULL CHECK (revision > 0),
    visibility      TEXT NOT NULL CHECK (
        visibility IN ('PROVISIONAL','FINAL')
    ),
    published_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (dataset_id, business_day)
);
```

**Bất biến bắt buộc ở tầng dịch vụ/DB:** `active_run_id` phải có cùng `dataset_id`, `business_day` và `revision` với row `output_runs`, và trỏ tới run đã validate với đúng điều kiện của `visibility`. Foreign key theo `run_id` đơn lẻ **chưa tự kiểm tra** ba thuộc tính liên kết này; triển khai production có thể tăng cường bằng composite foreign key, constraint/trigger và stored procedure publish có kiểm soát.

### 7.2. Luồng publish có kiểm tra và transaction

```text
BEGIN TRANSACTION
  (1) Lock hoặc dùng optimistic concurrency cho publication key.
  (2) Lock run metadata; kiểm tra đúng dataset/day/revision.
  (3) Kiểm tra run_status=VALIDATED; output rows immutable.
  (4) Với FINAL: completed_units=expected_units,
      quality_passed=true, reconciled=true,
      open_quarantine thỏa error policy.
  (5) Kiểm tra revision mới > revision đang active,
      hoặc retry đúng cùng run_id với cùng revision.
  (6) UPSERT published_outputs trỏ tới run mới.
COMMIT
```

**Không sửa hoặc thêm row cho run đã được publish.** Nếu producer có thể tiếp tục sửa `output_rows` của run ấy, publication pointer không ngăn reader thấy một snapshot biến đổi. Có thể thực thi bằng quyền DB, stored procedure, write-once run ID hoặc giao thức trạng thái enforce ở tầng dữ liệu.

Một ví dụ upsert pointer **sau khi toàn bộ gate đã được xác minh trong transaction**:

```sql
INSERT INTO published_outputs (
    dataset_id, business_day, active_run_id, revision, visibility
)
VALUES (
    'daily-sales', DATE '2026-11-29',
    'sales-20261129-run-42', 42, 'FINAL'
)
ON CONFLICT (dataset_id, business_day)
DO UPDATE SET
    active_run_id = EXCLUDED.active_run_id,
    revision      = EXCLUDED.revision,
    visibility    = EXCLUDED.visibility,
    published_at  = now()
WHERE published_outputs.revision < EXCLUDED.revision;
```

Đây là **đoạn cập nhật pointer**, **không phải** toàn bộ phương thức publish an toàn nếu đứng riêng. Phải kiểm tra metadata/quality gate và xử lý trường hợp `0 rows affected`: có thể là retry cùng revision, revision cũ bị từ chối hoặc dữ liệu đã đổi. Transaction cần khóa/điều kiện đủ để không có hai publisher cùng dùng kết quả gate đã lỗi thời.

### 7.3. Reader chỉ thấy active snapshot

Một query đơn:

```sql
SELECT
    p.dataset_id,
    p.business_day,
    p.revision,
    p.visibility,
    r.currency,
    r.category,
    r.event_count,
    r.total_cents
FROM published_outputs AS p
JOIN output_rows AS r
  ON r.run_id = p.active_run_id
WHERE p.dataset_id = 'daily-sales'
  AND p.business_day = DATE '2026-11-29';
```

Với PostgreSQL, một câu lệnh `SELECT` ở isolation `READ COMMITTED` thấy snapshot nhất quán của **câu lệnh đó**: không đọc row của một transaction đang chưa commit. Nếu consumer thực hiện **nhiều câu lệnh** cần cùng một revision, nên thực hiện trong transaction có mức isolation như `REPEATABLE READ` hoặc đọc `active_run_id` một lần rồi pin snapshot bất biến cho tất cả lần đọc liên quan. Một số hệ database có cách xử lý MVCC/isolation khác, nên phải kiểm chứng theo DB cụ thể.

**READ COMMITTED không đồng nghĩa dữ liệu đã đầy đủ nghiệp vụ**: nó chỉ mô tả visibility của transaction. Một run có 10/20 unit vẫn có thể commit row; publication gate mới quyết định nó có được gọi là FINAL không.

### 7.4. Retention và reader còn đang sử dụng snapshot cũ

Khi pointer chuyển từ run-41 sang run-42, một reader có thể đã pin run-41 và còn đang đọc. Nếu xóa run-41 ngay, reader có thể lỗi hoặc đọc thiếu tùy storage. Cần **snapshot retention/lease/GC policy**: giữ phiên bản cũ ít nhất tới khi không còn reader hợp lệ hoặc hết giới hạn đọc/khôi phục đã công bố.

## 8. Atomic visibility không đồng nghĩa exactly-once

Giả sử worker xử lý lại E-204 và cộng 1.200 cent hai lần vào staging; sau đó publish toàn snapshot bằng một transaction pointer hoàn hảo. Consumer **không thấy kết quả dở**, nhưng tổng vẫn sai vì duplicate event. Ngược lại, dedup đúng mọi input chưa ngăn consumer đọc một bảng tổng khi mới ghi được 70% output.

| Thuộc tính | Bảo vệ điều gì? | Không tự bảo vệ điều gì? |
|---|---|---|
| **Atomic publication** | Reader chuyển giữa các snapshot, không thấy nửa lần công bố | Nội dung snapshot có đúng nghiệp vụ không |
| **Exactly-once effect** | Mỗi event hợp lệ chỉ tạo một effect trong phạm vi đã định | Snapshot đã đủ toàn bộ nguồn chưa |
| **Transaction isolation** | Reader/worker nhìn thấy state theo quy tắc giao dịch | Validation, currency, join fanout |
| **Idempotency publish** | Retry lệnh publish không sinh revision/hiệu lực bất ngờ | Dữ liệu staging đã đủ đúng chưa |
| **Quality gate** | Chỉ phiên bản vượt kiểm chứng được công bố | Reader có tuân publication pointer không |
| **Authorization** | Chỉ chủ thể có quyền được xem output | Kết quả đã được commit hoặc được kiểm chứng chưa |

Một kiến trúc đáng tin cậy cần **kết hợp** các yếu tố theo phạm vi, không chọn một nhãn “exactly-once” thay cho thiết kế visibility.

## 9. Streaming: kết quả sớm, đúng hạn và cuối cùng

Trong streaming, cửa sổ được cập nhật liên tục. Hãy đặt hợp đồng minh họa:

```text
Window W0 = [10:00, 10:05) UTC
Watermark phát ON_TIME khi >= 10:05
Allowed lateness của cửa sổ = 2 phút sau end
FINAL khi watermark >= 10:07
```

Giả sử:

```text
10:04:20  EARLY       count=1, total=100
10:05:00  ON_TIME     count=2, total=300
10:06:00  UPSERT      count=3, total=350
10:07:00  FINAL       count=3, total=350
```

Đây là **bốn lần công bố phiên bản của cùng khóa cửa sổ**, không phải bốn khoản doanh thu cần cộng. Có thể chọn không phát EARLY, hoặc chỉ phát FINAL, tùy SLA và hợp đồng consumer.

### 9.1. Phân biệt EARLY/ON_TIME/FINAL

| Loại phát | Thời điểm theo mô hình | Được hiển thị với ý nghĩa gì? |
|---|---|---|
| **EARLY** | Trigger xử lý trước `windowEnd` | Ước tính/tạm; thiếu event chưa đến |
| **ON_TIME** | Watermark đạt mốc end theo hợp đồng | Đã đạt mốc event-time; vẫn có thể nhận late |
| **LATE UPDATE** | Event hợp lệ đến sau ON_TIME nhưng trước FINAL | Bản sửa kết quả tạm, cần upsert/retraction |
| **FINAL** | Đạt ngưỡng đóng cửa sổ đã định | Phiên bản cuối theo chính sách chấp nhận hiện tại |
| **REVISION sau FINAL** | Correction/backfill lịch sử được phê duyệt | Phiên bản final mới, không âm thầm ghi đè |

Không đồng nhất `ON_TIME` với “đã nhận được mọi event thật sự đã xảy ra”. Watermark là cơ chế ước lượng/khẳng định tiến độ event time theo nguồn và cấu hình, không phải bằng chứng tuyệt đối rằng mọi thiết bị trên thế giới đã gửi dữ liệu.

### 9.2. Ranh giới allowed lateness

Với mô hình minh họa `FINAL khi watermark >= end + 2 phút`:

| Watermark | Quyền công bố/cập nhật của W0 |
|---|---|
| `10:04:59.999` | EARLY có thể phát theo trigger; chưa ON_TIME |
| `10:05:00.000` | Đạt mốc ON_TIME |
| `10:06:59.999` | Có thể cập nhật do late event còn được chấp nhận |
| `10:07:00.000` | FINAL, dọn state W0 theo hợp đồng |
| `10:07:00.001` | Event W0 mới thuộc đường TOO_LATE/correction riêng |

Đây là **định nghĩa của bài**, không mặc định cho mọi framework. Một số hệ dùng timer trigger, inclusive/exclusive bound khác nhau hoặc không lưu lại một cập nhật FINAL riêng. Luôn viết test theo hợp đồng engine/connector đang triển khai.

### 9.3. Nhiều partition và watermark

Một source partition có watermark 10:20, partition khác mới đạt 10:03. Nếu kết quả cần tổng từ cả hai và engine dùng tiến độ nhỏ nhất liên quan, không thể chốt W0 chỉ dựa trên partition nhanh.

Một partition idle có thể được loại khỏi cơ chế chặn watermark **theo quy tắc engine**, nhưng nếu đánh dấu idle sai, late data có thể bị loại sớm. Khi state chưa đầy đủ, “nâng watermark cho nhanh ra báo cáo” là phá hợp đồng thời gian, không phải tối ưu publication.

### 9.4. Cửa sổ trống có nên hiển thị số 0?

Không có record trong một cửa sổ có thể dẫn tới:

- Không phát row cho cửa sổ ấy.
- Phát row `count=0,total=0` nếu hợp đồng yêu cầu mọi bucket thời gian.
- Giữ trạng thái `NO_DATA` / `SOURCE_MISSING` khi thực ra nguồn chưa hoàn chỉnh.

**Số 0 và thiếu dữ liệu không tương đương.** Chỉ sinh zero bucket khi biết phạm vi nguồn đã đầy đủ theo hợp đồng, không suy số 0 từ việc chưa có message ở một partition bị đứt kết nối.

## 10. Khóa output, revision và hành vi của consumer

Một bản tổng hợp nên có danh tính ổn định:

```text
publicationKey =
  (datasetId, logicVersion, groupKey, windowStart, windowEnd)

revision = 1, 2, 3...
visibility = PROVISIONAL / FINAL
```

Với báo cáo ngày thay vì cửa sổ giờ, có thể thay `(windowStart,windowEnd)` bằng `businessDay` và timezone nghiệp vụ. Thêm `currency` vào `groupKey` nếu có tiền nhiều đơn vị.

### 10.1. Append, upsert và retraction

| Cách xuất | Ý nghĩa | Consumer phải làm gì? |
|---|---|---|
| **Append-only facts** | Mỗi dòng là một fact độc lập | Có thể cộng theo fact ID sau dedup |
| **Upsert full value** | Dòng mới thay **giá trị đầy đủ** của cùng output key | Giữ revision mới nhất, **không cộng các revision** |
| **Delta/changelog** | Dòng là thay đổi +/− của giá trị | Apply mỗi delta đúng một lần theo sequence/transaction |
| **Retract + insert** | Thu hồi bản cũ rồi ghi bản thay thế | Phải nhận cả cặp tác động theo commit protocol |
| **Snapshot publication** | Pointer trỏ tới một tập row bất biến | Đọc toàn snapshot cho một revision đã pin |

**Không trộn các semantics.** Nếu sink gửi `ON_TIME total=300` rồi `UPSERT total=350`, consumer append rồi SUM sẽ báo `650` thay vì `350`. Nếu sink gửi `DELTA +50`, consumer lại overwrite thành 50 thì cũng sai.

### 10.2. Revision đến không theo thứ tự

Do retry/mạng, có thể nhận `revision=5` trước `revision=4`. Với full-value upsert:

```text
Accept(candidate) khi:
  candidate.revision > stored.revision

Equal revision:
  chỉ xem là retry nếu cùng identity và cùng nội dung;
  nếu khác thì báo conflict.

Lower revision:
  bỏ qua/từ chối theo hợp đồng, không overwrite giá trị mới.
```

Số revision phải thuộc **một chuỗi có owner/đồng bộ rõ**. Nếu nhiều producer tự sinh `revision=5` cho hai nội dung khác nhau, chỉ so số revision không đủ; cần compare-and-swap/fencing và kiểm tra identity, hash hoặc commit token.

### 10.3. Consumer không được lặng lẽ đổi phạm vi

Nếu user yêu cầu **FINAL only**, consumer không được hiển thị PROVISIONAL chỉ vì FINAL chưa có. Nếu hệ cho phép một dashboard “Live”, phải gắn nhãn tạm, phạm vi nguồn và thời điểm cập nhật. Trạng thái UI cũng phải phản ánh khi dữ liệu đã quá cũ hoặc bị thu hồi.

## 11. Công bố qua broker và API

### 11.1. Topic đầu ra không tự đảm bảo mọi consumer thấy cùng thời điểm

Một hệ có thể ghi nhiều output message cho một snapshot. Consumer của một topic có thể nhận **một phần các message** trước khi nhận đủ và xử lý tiếp. Muốn atomic visibility, có thể cần:

- Giao dịch broker/transactional batch phù hợp với consumer isolation;
- Hoặc một **manifest/commit marker** trỏ tới tập record đã sẵn sàng;
- Hoặc output key với revision và consumer biết chờ trạng thái FINAL;
- Hoặc sink/table snapshot để consumer truy vấn nhất quán.

Kafka transactions có thể cung cấp atomic visibility của các record giao dịch và offsets trong phạm vi Kafka khi dùng đúng API, transaction và `read_committed`. Điều đó **không tự làm một lời gọi HTTP, một file object store hoặc database ngoài Kafka** cùng commit nguyên tử.

### 11.2. API trả về phiên bản nào?

Một REST API đọc báo cáo có thể đưa metadata:

```json
{
  "datasetId": "daily-sales",
  "businessDay": "2026-11-29",
  "revision": 3,
  "visibility": "FINAL",
  "sourceScope": "snapshot-042",
  "complete": true,
  "publishedAt": "2026-11-29T10:15:00Z",
  "results": [
    {"currency": "USD", "category": "PHONE", "totalCents": 1400}
  ]
}
```

Đây là payload minh họa, không phải dữ liệu tài chính thực. API cần xác định cache policy/ETag và hành vi khi revision đổi. Cache cũ có thể khiến hai người nhìn hai revision khác nhau; đó là **độ trễ lan truyền/caching** riêng, không nhất thiết là lỗi transaction của publisher.

### 11.3. Khi có nhiều sink

Nếu cùng một kết quả cần đến database và gửi webhook:

```text
DB COMMIT thành công
Webhook timeout
```

Không thể nói “cả hai nơi cùng được công bố nguyên tử” nếu không có transaction/commit protocol giữa chúng. Có thể:

- Công bố trước trong database và tạo **outbox event** trong cùng transaction;
- Relay outbox tới webhook/broker với idempotency key;
- Consumer xử lý duplicate; trạng thái gửi webhook được theo dõi riêng;
- Hoặc dùng coordinator/transaction nếu các hệ hỗ trợ giao thức thích hợp.

**Publication trong DB** và **notification tới subscriber** là hai ranh giới khác nhau. Một webhook đã gửi không có nghĩa mọi consumer đã nhận/ACK; cũng không thể rollback email đã gửi chỉ vì DB đổi pointer.

## 12. Java 17: publish snapshot bất biến theo quality gate

Ví dụ sau xây dựng pipeline nhỏ trong RAM:

1. Java Stream API tổng hợp các sự kiện thành `Map<GroupKey,Stats>`.
2. Một `Candidate` mô tả run đang chờ công bố: phiên bản, số unit, chất lượng, đã ghi bền vững **theo giả định của mô hình**.
3. `Publisher` kiểm tra hợp đồng rồi cập nhật **một `AtomicReference<Snapshot>`**.
4. Reader chỉ lấy snapshot đã publish, không đọc dữ liệu candidate đang xây.
5. Retry cùng revision và nội dung là idempotent; revision cũ không được ghi đè; FINAL mới phải là revision mới nếu có correction.

**Đây là ví dụ in-memory về visibility và versioning, không phải durable publication giữa nhiều JVM.** Khi triển khai, thay `AtomicReference` bằng database transaction/table snapshot/manifest protocol có tính nguyên tử và khả năng khôi phục tương ứng.

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.Collectors;

public class VersionedPublicationDemo {
    record Sale(String currency, String category, long cents) {}
    record GroupKey(String currency, String category) {}

    record Stats(long count, long totalCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(totalCents, other.totalCents()));
        }
    }

    enum Visibility { PROVISIONAL, FINAL }

    record Candidate(
            String runId,
            long revision,
            Visibility visibility,
            int expectedUnits,
            int completedUnits,
            int openQuarantine,
            int allowedOpenQuarantine,
            boolean schemaCompatible,
            boolean qualityPassed,
            boolean reconciled,
            boolean durableOutputReady,
            Map<GroupKey, Stats> results
    ) {
        Candidate {
            results = Map.copyOf(Objects.requireNonNull(results));
        }
    }

    record Snapshot(
            String runId,
            long revision,
            Visibility visibility,
            int completedUnits,
            int expectedUnits,
            Map<GroupKey, Stats> results
    ) {
        Snapshot {
            results = Map.copyOf(results);
        }
    }

    static Map<GroupKey, Stats> aggregate(List<Sale> sales) {
        // Collector tạo partial result và merge, tránh
        // việc shared HashMap bị sửa từ nhiều worker.
        return sales.stream().collect(Collectors.groupingBy(
                s -> new GroupKey(s.currency(), s.category()),
                Collectors.reducing(
                        new Stats(0L, 0L),
                        s -> new Stats(1L, s.cents()),
                        Stats::plus
                )
        ));
    }

    static final class Publisher {
        private final AtomicReference<Snapshot> active =
                new AtomicReference<>();

        Snapshot visible() {
            // Reader nhận trọn một immutable snapshot
            // trong phạm vi một JVM.
            return active.get();
        }

        private static void validate(Candidate candidate) {
            Objects.requireNonNull(candidate, "candidate");
            Objects.requireNonNull(
                    candidate.visibility(), "visibility");
            if (candidate.runId() == null
                    || candidate.runId().isBlank()
                    || candidate.revision() <= 0
                    || candidate.expectedUnits() <= 0
                    || candidate.completedUnits() < 0
                    || candidate.completedUnits()
                        > candidate.expectedUnits()
                    || candidate.openQuarantine() < 0
                    || candidate.allowedOpenQuarantine() < 0) {
                throw new IllegalArgumentException(
                        "Metadata publication không hợp lệ");
            }
            if (!candidate.durableOutputReady()
                    || !candidate.schemaCompatible()
                    || !candidate.qualityPassed()
                    || candidate.openQuarantine()
                        > candidate.allowedOpenQuarantine()) {
                throw new IllegalStateException(
                        "Staging chưa sẵn sàng hoặc quality gate FAIL");
            }
            if (candidate.visibility() == Visibility.FINAL
                    && (candidate.completedUnits()
                            != candidate.expectedUnits()
                        || !candidate.reconciled())) {
                throw new IllegalStateException(
                        "FINAL yêu cầu đầy đủ và đối soát PASS");
            }
            for (var entry : candidate.results().entrySet()) {
                GroupKey key = Objects.requireNonNull(entry.getKey());
                Stats stats = Objects.requireNonNull(entry.getValue());
                if (key.currency() == null
                        || key.currency().isBlank()
                        || key.category() == null
                        || key.category().isBlank()
                        || stats.count() < 0) {
                    throw new IllegalArgumentException(
                            "Group/Stats không hợp lệ");
                }
            }
        }

        Snapshot publish(Candidate candidate) {
            validate(candidate);
            Snapshot proposal = new Snapshot(
                    candidate.runId(),
                    candidate.revision(),
                    candidate.visibility(),
                    candidate.completedUnits(),
                    candidate.expectedUnits(),
                    candidate.results());

            while (true) {
                Snapshot old = active.get();
                if (old != null) {
                    if (proposal.revision() < old.revision()) {
                        throw new IllegalStateException(
                                "Không cho revision cũ overwrite");
                    }
                    if (proposal.revision() == old.revision()) {
                        if (proposal.equals(old)) {
                            return old; // Retry đúng cùng effect.
                        }
                        throw new IllegalStateException(
                                "Revision trùng nhưng nội dung khác");
                    }
                    if (old.visibility() == Visibility.FINAL
                            && proposal.visibility()
                                != Visibility.FINAL) {
                        throw new IllegalStateException(
                                "Correction sau FINAL phải là FINAL mới");
                    }
                }

                if (active.compareAndSet(old, proposal)) {
                    return proposal;
                }
                // Publisher khác vừa publish; kiểm tra revision lại.
            }
        }
    }

    static Candidate candidate(
            String run,
            long revision,
            Visibility visibility,
            int expected,
            int completed,
            boolean reconciled,
            Map<GroupKey, Stats> results
    ) {
        return new Candidate(
                run, revision, visibility, expected, completed,
                0, 0,          // Không cho quarantine còn mở.
                true, true,    // Schema và quality đã PASS.
                reconciled,
                true,          // Giả lập staging đã durable.
                results);
    }

    static void show(String label, Snapshot snapshot) {
        System.out.println(label + " revision="
                + snapshot.revision()
                + " visibility=" + snapshot.visibility()
                + " units=" + snapshot.completedUnits()
                + "/" + snapshot.expectedUnits());
    }

    public static void main(String[] args) {
        Publisher publisher = new Publisher();
        GroupKey phone = new GroupKey("USD", "PHONE");
        GroupKey laptop = new GroupKey("USD", "LAPTOP");

        Map<GroupKey, Stats> partial = aggregate(List.of(
                new Sale("USD", "PHONE", 100)
        ));

        Snapshot v1 = publisher.publish(candidate(
                "sales-r1", 1L, Visibility.PROVISIONAL,
                2, 1, false, partial));
        show("published", v1);

        // Run chưa đủ unit không được đẩy thành FINAL.
        try {
            publisher.publish(candidate(
                    "invalid-final", 2L, Visibility.FINAL,
                    2, 1, false, partial));
            throw new AssertionError("Phải chặn FINAL thiếu unit");
        } catch (IllegalStateException expected) {
            System.out.println("blocked incomplete FINAL");
        }
        show("still-visible", publisher.visible());

        Map<GroupKey, Stats> complete = aggregate(List.of(
                new Sale("USD", "PHONE", 1200),
                new Sale("USD", "LAPTOP", 2500)
        ));
        Snapshot v2 = publisher.publish(candidate(
                "sales-r2", 2L, Visibility.FINAL,
                2, 2, true, complete));
        show("published", v2);

        // Cùng candidate là retry idempotent.
        if (publisher.publish(candidate(
                "sales-r2", 2L, Visibility.FINAL,
                2, 2, true, complete)) != v2) {
            throw new AssertionError("Retry phải giữ snapshot");
        }

        // Correction đã kiểm chứng -> FINAL revision mới.
        Map<GroupKey, Stats> corrected = aggregate(List.of(
                new Sale("USD", "PHONE", 1100),
                new Sale("USD", "LAPTOP", 2500)
        ));
        Snapshot v3 = publisher.publish(candidate(
                "sales-r3", 3L, Visibility.FINAL,
                2, 2, true, corrected));
        show("published", v3);
        System.out.println("current-phone-cents="
                + publisher.visible().results().get(phone).totalCents());
        System.out.println("current-laptop-cents="
                + publisher.visible().results().get(laptop).totalCents());
        System.out.println("old-v2-phone-cents="
                + v2.results().get(phone).totalCents());
    }
}
```

Kết quả kỳ vọng:

```text
published revision=1 visibility=PROVISIONAL units=1/2
blocked incomplete FINAL
still-visible revision=1 visibility=PROVISIONAL units=1/2
published revision=2 visibility=FINAL units=2/2
published revision=3 visibility=FINAL units=2/2
current-phone-cents=1100
current-laptop-cents=2500
old-v2-phone-cents=1200
```

Trong ví dụ, kết quả revision 2 vẫn được lưu trong biến `v2` và không bị thay đổi khi revision 3 xuất hiện. Reader mới nhận revision 3 qua `AtomicReference`, còn reader đã lấy `v2` tiếp tục thấy dữ liệu bất biến của v2. Các phép biến đổi đầu vào dùng Stream API; publisher **không** sửa map mà các worker đã đưa vào candidate.

### 12.1. Điều gì được bảo đảm bởi code?

- Một lần `active.get()` trả về **một snapshot reference**, không phải hai map ở hai revision.
- `Map.copyOf` và record bất biến giúp chặn sửa map qua API đã công bố, với điều kiện key/value cũng bất biến như các record demo.
- `compareAndSet` ngăn hai publisher trong **cùng JVM** ghi đè mù; revision cũ bị từ chối sau khi revision mới thắng.
- FINAL không được publish nếu thiếu unit hoặc chưa reconciled.
- Retry chính xác cùng candidate không tạo một revision mới.
- PROVISIONAL có thể được publish khi chưa đủ unit **vì hợp đồng của ví dụ cho phép dữ liệu tạm**; không được đánh tráo thành FINAL.

### 12.2. Những điều code **không** bảo đảm

1. `AtomicReference` chỉ tồn tại trong RAM của **một JVM**; crash làm mất pointer nếu không có durable store. Nó không tự điều phối nhiều máy.
2. `durableOutputReady=true` chỉ là cờ mô phỏng. Production phải có **bằng chứng commit/staging manifest thực**, không tin một boolean từ worker tự khai.
3. Demo không có reader authorization, retention, API cache, schema version, reference snapshot hoặc fencing theo lease/generation.
4. `qualityPassed` và `reconciled` là cờ giả lập, chưa chạy kiểm chứng. Cần tách validator có quyền, đầu ra kiểm chứng và audit.
5. `revision` phải được cấp độc quyền theo khóa output; demo không có database sequence/transaction/fencing xuyên instance.
6. Không có dedup thực, checkpoint, sink ngoài, Kafka transaction, late event hay retraction. Chúng cần thiết kế riêng nếu nguồn có retry hoặc output streaming.
7. `Map.copyOf` không mã hóa/clone sâu mọi object; cấu trúc demo dùng các record bất biến nên thích hợp. Nếu value là một mutable list/map, phải đóng băng sâu hoặc serialize ra snapshot.
8. Bản correction minh họa `1200 → 1100` là **thay giá trị tổng đã kiểm chứng**, không tự thể hiện record reversal hoặc ledger. Trong nghiệp vụ thật, cần đối soát nguồn và reason của correction.
9. Nếu các snapshot rất lớn, giữ nhiều `Map` trong RAM làm tăng bộ nhớ; production dùng immutable storage và retention/GC phù hợp.
10. Mọi yếu tố “an toàn” phụ thuộc **consumer đọc qua publisher**, không được bypass sang state build đang sửa.

## 13. Publication gate và quality gate là hai lớp khác nhau

Một record có thể xử lý đúng nhưng snapshot vẫn chưa đủ để publish. Ngược lại, có đủ số file không chứng minh thuật toán join/aggregate đúng.

### 13.1. Kiểm chứng chất lượng dữ liệu

| Kiểm chứng | Ví dụ | Khi FAIL |
|---|---|---|
| Schema | Tất cả record theo schema hỗ trợ | STOP hoặc quarantine theo policy |
| Unique identity | Mỗi event hợp lệ đóng góp đúng một lần | Chặn FINAL, sửa dedup |
| Join cardinality | `productId` duy nhất nếu hợp đồng quy định | Chặn công bố tổng có fanout sai |
| Currency/units | Không cộng USD với VND | Chặn hoặc tách nhóm/rate conversion |
| Sum/count reconciliation | Tổng theo category bằng tổng nguồn hợp lệ | Điều tra chênh lệch |
| Source completeness | Đủ unit/partition/offset prefix | Giữ provisional/blocked |
| Reference version | Cùng mapping/tỷ giá tham chiếu | Rebuild theo snapshot nhất quán |
| Quarantine budget | Số record và giá trị ảnh hưởng trong ngưỡng | Chặn FINAL hoặc công bố incomplete được phê duyệt |
| Late data policy | Watermark/allowed lateness đúng | Không final sớm |
| Commit proof | Mọi output part đã ghi bền vững | Chưa đổi pointer |

Chọn cách kiểm chứng theo nghiệp vụ. Với báo cáo bắt buộc đủ giao dịch, `openQuarantine > 0` có thể khiến **FINAL bị cấm**. Với dashboard telemetry cho phép sampling, một tỷ lệ thiếu đã được phê duyệt có thể vẫn chấp nhận; nhưng **phải công bố mức độ đầy đủ và sai số**, không đặt tên trạng thái đánh lừa.

### 13.2. Kiểm chứng kỹ thuật publication

- Candidate snapshot không bị sửa sau khi validated.
- File/row trỏ tới từ manifest đều đã commit.
- Revision và `sourceSnapshot` tương ứng đúng candidate đã kiểm chứng.
- Pointer update là atomic trong phạm vi hỗ trợ của storage/catalog.
- Reader mới có thể mở toàn snapshot theo revision.
- Reader cũ không bị xóa dữ liệu đang dùng.
- Retry publish cùng run ID không làm phát sinh một active snapshot bất ngờ.

**Hai lớp đều cần PASS:** dữ liệu đúng nhưng publish nửa vời vẫn nguy hiểm; publish nguyên tử nhưng dữ liệu sai cũng nguy hiểm.

## 14. Publication cho output có điều chỉnh/correction

Một hệ có thể phải phát bản sửa của một ngày đã FINAL do hoàn tiền, sửa tỷ giá hoặc CDC backfill.

Quy trình mẫu:

```text
published FINAL revision=5
    -> nhận correction có eventId/revision hợp lệ
    -> dựng candidate revision=6 từ nguồn sự thật
    -> đối soát cả phần thay đổi và tổng cuối
    -> ghi staging revision=6
    -> publish pointer revision=6
    -> revision=5 vẫn có thể truy xuất as-of theo retention
```

Không đơn giản lấy bản FINAL cũ và cộng correction nếu không biết nó là:

- Event mới cần cộng thêm;
- Một sự kiện thay thế giá trị cũ, cần **trừ cũ cộng mới**;
- Một record bị xóa, cần **retraction**;
- Một thay đổi reference mapping, có thể chuyển nhóm category;
- Một phiên bản lại của source snapshot, cần recompute.

### 14.1. Khi nào hiển thị correction?

Nếu correction đã commit vào staging nhưng validation chưa đạt, dashboard tiếp tục xem revision 5. Khi revision 6 qua gate, pointer mới chuyển sang 6. Nếu hệ muốn hiển thị **pending correction**, hãy tách một trạng thái/tên riêng thay vì sửa số FINAL không có dấu vết.

### 14.2. Bảo toàn provenance

Mỗi bản công bố nên có:

```text
publicationId
runId
revision
sourceSnapshot/version
logicVersion/referenceVersion
qualityReport/checksum
publishedAt
supersedesPublicationId
correctionReason / approver (nếu cần)
```

Không bắt buộc đưa mọi metadata vào UI chính; nhưng cần giữ đủ để truy vấn lịch sử, đối soát và giải thích số liệu tại từng thời điểm.

## 15. Công bố trong hệ phân tán

Một hệ có 20 reducer có thể lần lượt hoàn tất output:

```text
Reducer 0 .. 18: COMMITTED
Reducer 19: FAILED
```

Nếu publish dựa trên `18 worker đã hoàn thành` hoặc `thấy file đầu ra xuất hiện`, consumer có thể thấy bảng thiếu một partition.

### 15.1. Manifest theo partition/attempt

Một run cần một **expected partition set**:

```text
Expected = {P0, P1, ..., P19}
Committed = {P0, P1, ..., P18}

ReadyForFinal = (Committed == Expected)
             AND qualityPassed
             AND reconciliationPassed
             AND durableOutputsVerified
```

Một partition có thể được retry và sinh nhiều attempt. Chỉ **một attempt được commit** theo protocol, không gộp cả output của attempt cũ và attempt mới. Manifest cần biết partition ID, attempt token, checksum/row count và version phù hợp.

### 15.2. Worker cũ quay lại sau rescale

Nếu worker A giữ lease thế hệ 7, worker B thế hệ 8 đã hoàn tất snapshot mới, A không được publish lại snapshot cũ sau khi B commit. Cần **fencing token**, transaction compare-and-swap hoặc generation check ở nơi lưu publication pointer; một file `done` từ A không đủ bằng chứng.

### 15.3. Backpressure không phải lý do công bố sớm

Khi sink chậm, việc đánh dấu một run `FINAL` trước khi mọi part ghi xong để “giải phóng RAM” là sai. Thay vào đó:

- Giới hạn queue và in-flight bytes, áp backpressure lên mapper/reducer;
- Giới hạn concurrency write/commit theo năng lực sink;
- Spill hoặc ghi staging bền vững theo quota;
- Giữ source replay positions, không ack sớm;
- Công bố khi đạt gate, không khi hàng đợi quá dài.

Một pipeline streaming có watermark đứng vì partition chậm cũng không được tự đánh dấu FINAL để giảm state mà không tuân late-data policy.

## 16. Consumer isolation, cache và sự nhất quán

Ngay cả khi publisher hoạt động đúng, **trải nghiệm người đọc** còn phụ thuộc cách consumer lấy dữ liệu.

| Tình huống | Nguy cơ | Biện pháp |
|---|---|---|
| Query trực tiếp staging | Thấy row dở/chưa kiểm chứng | Chỉ cấp quyền vào published view |
| Một trang gọi 5 API độc lập | Mỗi API nhận revision khác nhau | Pin revision/snapshot token cho toàn trang |
| Đọc pointer rồi đọc dữ liệu ở hai transaction | Pointer có thể đổi giữa hai lần | Dùng snapshot immutable đã pin hoặc transaction isolation phù hợp |
| Cache theo URL không kèm revision | Trả kết quả cũ sau publication | ETag/revision-aware cache & invalidation |
| Báo cáo chỉ nhận FINAL | Đọc nhầm PROVISIONAL | Filter theo visibility contract |
| CDC gửi các row thay đổi theo nhiều transaction | Consumer nhìn thấy update từng phần | Dùng transaction marker/atomic snapshot publication |
| Reader kéo dài khi GC xóa snapshot cũ | Missing files/rows | Retention/reader lease/GC phù hợp |
| Consumer offline rồi nhận notification muộn | Nhận revision cũ | Kiểm tra current revision trước khi apply |

### 16.1. “Cùng thời điểm nhìn thấy” có nghĩa gì?

Trong hệ phân tán, rất khó hứa mọi client/cache trên thế giới **ngay tức khắc** nhìn thấy cùng revision. Hợp đồng thường nên mô tả:

- **Atomic snapshot:** mỗi lần đọc hợp lệ thấy một phiên bản nhất quán.
- **Read-your-publish** (nếu cần): publisher hoặc owner đọc được revision vừa commit.
- **Freshness SLA:** các cache/consumer nhìn thấy revision mới trong một giới hạn được đo.
- **As-of query:** consumer có thể yêu cầu snapshot cụ thể.

Đó là các thuộc tính khác nhau. Một publication pointer atomic ở database không tự bảo đảm cache frontend được invalidated ngay; một cache chậm cập nhật không nhất thiết là dữ liệu đọc bị rách giữa các revision.

## 17. Những lỗi và điểm crash cần kiểm tra

### 17.1. Ma trận fault injection

| Điểm lỗi | Kỳ vọng đúng |
|---|---|
| Worker crash khi mới ghi một phần staging | Active pointer **không đổi** |
| Một part upload thành công, part khác thất bại | Candidate không đạt gate FINAL |
| Validator FAIL sau khi output đã ghi | Không publish run lỗi |
| Crash sau VALIDATED nhưng trước cập nhật pointer | Reader vẫn thấy snapshot trước |
| Pointer update transaction rollback | Reader vẫn thấy snapshot trước |
| Pointer commit thành công nhưng client mất ACK | Retry kiểm tra run/revision, không publish ngược |
| Hai publisher đồng thời đẩy hai revision | Chỉ một chuỗi tăng revision hợp lệ; có CAS/fencing |
| Worker cũ cố publish sau lease hết | Reject theo generation/attempt |
| Reader đang pin snapshot cũ khi pointer đổi | Reader có thể hoàn tất trên snapshot cũ |
| Garbage collector xóa snapshot đang đọc | **Test phải phát hiện và ngăn** |
| Quarantine vượt budget trước FINAL | Chặn FINAL theo hợp đồng |
| Một source partition chưa hoàn thành | Không công bố snapshot là FULL/FINAL |
| Watermark chưa đạt ngưỡng FINAL | Không phát FINAL cửa sổ |
| Late update/revision tới không theo thứ tự | Không ghi đè phiên bản mới bằng phiên bản cũ |
| Sink API timeout sau khi nhận publication | Phục hồi theo idempotency key, không gọi effect mù |
| Outbox relay gửi trùng notification | Consumer dedup/kiểm tra revision |
| Output thiếu currency/key | Quality gate fail hoặc xử lý theo policy |
| Join fanout sai dù record count có vẻ hợp lệ | Đối soát theo key/cặp join để chặn |

### 17.2. Test tính chất cho publication

**Bất biến A — Không có trạng thái nửa công bố**

```text
Mọi lần đọc public:
  snapshot == S_old
      OR
  snapshot == S_new

Không được là hỗn hợp tùy ý của S_old và S_new.
```

**Bất biến B — Revision đơn điệu**

```text
currentRevision không giảm.
retry cùng revision + nội dung -> idempotent.
cùng revision + nội dung khác -> conflict.
```

**Bất biến C — Gate trước FINAL**

```text
FINAL => allRequiredUnitsCommitted
      AND schema/referenceCompatible
      AND qualityGatePassed
      AND reconciliationPassed
      AND durableOutputReady
      AND publicationCommitSucceeded
```

**Bất biến D — Có thể đối soát**

```text
published output theo key/currency/window
  == baseline từ tập source hợp lệ,
     sau dedup, join, correction và late policy.
```

Khi có dữ liệu PROVISIONAL, baseline phải dùng **phạm vi source đã công bố là hoàn tất tạm**, không so snapshot tạm với toàn bộ input cuối cùng như thể hai phạm vi bằng nhau.

## 18. Kiểm thử đường đọc đồng thời

Một test đơn luồng thường không phát hiện consumer nhìn thấy trạng thái dở. Hãy thiết kế:

1. Reader A mở revision 7 và bắt đầu đọc các trang kết quả.
2. Publisher chuẩn bị revision 8 trong staging, cố tình dừng giữa lúc ghi.
3. Reader B truy vấn current snapshot khi revision 8 chưa publish: vẫn phải thấy revision 7.
4. Publisher xác minh xong, commit pointer sang revision 8.
5. Reader C bắt đầu đọc: phải thấy revision 8 đầy đủ.
6. Reader A tiếp tục với snapshot đã pin: vẫn thấy revision 7 theo retention/isolation.
7. Dùng fault injection/kill publisher ở mỗi điểm; không được có trường hợp đọc hỗn hợp 7 và 8 trong **một phiên đọc được hợp đồng bảo vệ**.

Nếu hệ trả pagination token, token nên gắn với revision/snapshot, không để trang 1 của revision 7 và trang 2 của revision 8 được ghép thành một báo cáo mà không có cảnh báo.

### 18.1. Kiểm thử thông báo công bố

Một notification “revision 8 available” có thể đến trước khi cache refresh hoặc sau khi revision 9 đã lên. Consumer nên coi notification là **tín hiệu đi kiểm tra publication catalog**, không mặc định payload thông báo là nguồn sự thật mới nhất.

## 19. Đo lường publication và chất lượng hiển thị

| Metric | Trả lời điều gì? |
|---|---|
| `runs_staging` / `runs_validated` | Bao nhiêu run đang chờ/đã qua gate? |
| `publication_success` / `publication_failed` | Publish commit có thành công? |
| `publication_blocked_by_reason` | Vì thiếu unit, quality, schema hay reference? |
| `source_scope_completeness` | Bao nhiêu input bắt buộc đã commit? |
| `open_quarantine_count` | Có dữ liệu chưa được tính vào output? |
| `reconciliation_diff` | Tổng/count theo khóa còn lệch baseline? |
| `publication_revision` | Phiên bản active hiện tại là gì? |
| `publication_lag` | Từ source ready/event end tới thời điểm publish |
| `provisional_to_final_duration` | Một cửa sổ ở trạng thái tạm bao lâu? |
| `watermark_lag` / `open_windows` | Streaming có thể final đúng hạn không? |
| `staging_bytes` / `snapshot_retention_bytes` | Chi phí storage khi giữ version |
| `manifest_checksum_failures` | File output có đúng manifest không? |
| `reader_snapshot_conflicts` | Reader có gặp dữ liệu thiếu/khác revision? |
| `cache_staleness` | Client nhìn thấy bản cũ bao lâu? |
| `publish_retry_idempotent` | Retry có giữ nguyên active revision? |
| `correction_revision_count` | Có bao nhiêu revision sau FINAL? |

Đo thời gian riêng:

```text
sourceReadyAt
processingFinishedAt
stagingDurableAt
validationPassedAt
publicationCommittedAt
consumerObservedAt
```

Nếu biết những mốc này, ta phân biệt được **trễ xử lý**, **trễ chất lượng/đối soát**, **trễ commit publication** và **trễ cache/consumer**. Không mặc định mọi trường hợp “dashboard hiển thị muộn” đều do CPU xử lý chậm.

## 20. Những sai lầm thường gặp

1. **Đồng nhất “ghi ra file/bảng” với “được phép công bố”.** Output có thể còn thiếu unit hoặc chưa qua validation.
2. **Ghi đè dần tập file active.** Reader có thể thấy snapshot hỗn hợp hai revision.
3. **Giả định rename directory trên mọi object store là atomic.** Có thể là copy/delete.
4. **Dựa vào `_SUCCESS` mà reader vẫn scan trực tiếp mọi file.** Marker không có tác dụng nếu không được tuân theo.
5. **Coi READ COMMITTED là bảo đảm dữ liệu đầy đủ nghiệp vụ.** Transaction commit và completeness là hai điều khác nhau.
6. **Chỉ kiểm tra số worker đã dừng.** Một partition bắt buộc có thể chưa bao giờ được xử lý.
7. **Bỏ qua schema/reference version.** Hai reducer có thể dùng mapping khác nhau.
8. **Bỏ qua quarantine budget rồi ghi FINAL.** Báo cáo có thể thiếu giao dịch quan trọng.
9. **Gọi ON_TIME của streaming là FINAL.** Late event vẫn được chấp nhận theo watermark policy.
10. **Đẩy watermark để publish nhanh hơn.** Có thể phân loại sai event hợp lệ thành TOO_LATE.
11. **Append các bản EARLY/ON_TIME/UPSERT/FINAL rồi cộng.** Đếm lại các revision của cùng cửa sổ.
12. **Không có revision/CAS.** Worker cũ có thể overwrite snapshot mới.
13. **Giữ snapshot bất biến nhưng cho worker tiếp tục ghi vào các row của run đã publish.** Vô hiệu hóa ý nghĩa pointer.
14. **Xóa snapshot cũ quá sớm.** Reader đang pin phiên bản cũ có thể lỗi.
15. **Dùng một publicationId mới cho retry cùng effect mà không tra transaction trước.** Dẫn đến thông báo hoặc bản phát hành trùng.
16. **Cho rằng exactly-once tự mang lại atomic visibility.** Mỗi event chỉ cộng một lần nhưng output có thể publish nửa chừng.
17. **Cho rằng atomic visibility đảm bảo tổng đúng.** Snapshot có thể chứa duplicate/fanout/currency sai.
18. **Không gắn PROVISIONAL rõ ràng.** Consumer dùng dữ liệu thiếu như số liệu quyết toán.
19. **Không pin revision cho nhiều API/pagination.** Một trang ghép row từ hai lần publish.
20. **Coi notification tới broker là mọi consumer đã thấy bản mới.** Cache/isolation/ACK có SLA riêng.
21. **Không lưu provenance khi correction.** Không thể giải thích số liệu đã công bố trước đó.
22. **Chỉ test publish thành công, không test crash giữa staging và commit.** Bỏ khe hở khiến reader thấy dữ liệu dở.

## 21. Bài tập vận dụng

**Bài 1 — Ranh giới công bố.** Một batch đã ghi 19/20 file đầu ra, 19 file qua validation. Dashboard có được hiển thị đây là FINAL không? Nếu PROVISIONAL được cho phép, metadata nào phải có?

**Bài 2 — Bốn mốc thời gian.** Một event xảy ra 09:59, xử lý 10:04, commit 10:04:02, publish 10:15. Phân biệt event time, processing time, commit time, publication time; mốc nào được dùng chia cửa sổ?

**Bài 3 — Snapshot hỗn hợp.** Worker ghi đè tuần tự 10 file của báo cáo hiện hành. Khi crash sau file #4, reader nhìn thấy gì? Thiết kế staging và publication pointer thay thế.

**Bài 4 — Object store.** Vì sao không được giả định đổi tên một thư mục trên object store là atomic? Liệt kê những điều kiện cần trước khi manifest của snapshot được coi là committed.

**Bài 5 — SQL.** Với schema `output_runs/output_rows/published_outputs`, viết query chỉ lấy báo cáo đang active. Tại sao consumer không nên đọc `output_rows` mà không join publication pointer?

**Bài 6 — Isolation.** Một dashboard dùng hai query: query thứ nhất lấy tổng theo category, query thứ hai lấy count. Pointer đổi revision giữa hai query. Đề xuất cách pin snapshot/transaction để hai giá trị tương ứng cùng revision.

**Bài 7 — Chất lượng.** Một run đủ 20/20 unit nhưng vẫn có hai record doanh thu chưa parse được. Khi nào được publish FINAL, khi nào phải BLOCK hoặc chỉ PROVISIONAL? Hợp đồng nào quyết định?

**Bài 8 — Schema.** Hai worker xử lý cùng ngày nhưng một dùng `products-v7`, một dùng `products-v8`. Vì sao tổng có thể sai dù hai worker đều “SUCCESS”? Đề xuất version gate.

**Bài 9 — Java.** Chạy ví dụ `VersionedPublicationDemo`. Thử publish revision 2 FINAL khi mới hoàn thành 1/2 unit và xác nhận snapshot revision 1 vẫn hiển thị.

**Bài 10 — Java concurrent.** Viết test có hai thread publish revision 3 và revision 4 vào cùng `Publisher`. Sau khi hoàn tất, state hợp lệ là gì? Vì sao không thể để revision 3 ghi đè 4?

**Bài 11 — Retry publish.** Sau khi pointer commit revision 8, client mất ACK. Client thử lại cùng revision và nội dung. Thiết kế kết quả idempotent và cách phân biệt retry với conflict nội dung khác.

**Bài 12 — Streaming.** Window `[10:00,10:05)` ON_TIME tại watermark 10:05, allowed lateness 2 phút. Event W0 đến lúc watermark 10:06:30 có được cập nhật tổng không? Lúc nào theo hợp đồng mới FINAL?

**Bài 13 — Ranh giới cuối.** Kiểm tra watermark đúng 10:06:59.999 và 10:07:00 đối với W0 mục 12. Vì sao test cần xác định `>=` hay `>`?

**Bài 14 — Nhiều revision.** Dashboard nhận EARLY=100, ON_TIME=300, UPSERT=350, FINAL=350 cho cùng window. Nếu dùng full-value upsert, phải lưu bao nhiêu ở cuối? Vì sao cộng thành 1.100 là sai?

**Bài 15 — Consumer không theo thứ tự.** Revision 5 đến trước revision 4. Thiết kế compare-and-set/revision gate ở sink để bản cũ không ghi đè mới.

**Bài 16 — Correction.** Một ngày đã FINAL revision 7 nhưng có refund vào hôm sau. Mô tả quy trình tạo revision 8, đối soát và cho phép truy vấn lịch sử revision 7.

**Bài 17 — Multi-sink.** Database công bố snapshot thành công nhưng webhook gửi sự kiện publish bị timeout. Có được nói cả hai đã atomic commit không? Đề xuất outbox và idempotent consumer.

**Bài 18 — Failure injection.** Gây crash trước/giữa/sau ghi staging và trước/sau commit pointer. Ở mỗi điểm, version nào được phép hiện với reader?

**Bài 19 — Partition.** Một job có 20 reducer, reducer cuối chết sau khi tạo file nhưng trước manifest commit. Cần lưu attempt ID, checksum và commit marker gì để tránh nhận nhầm output từ retry?

**Bài 20 — Backpressure.** Sink bị nghẽn, queue tăng nhanh. Vì sao không được đổi trạng thái STAGING thành FINAL để giải phóng RAM? Thiết kế điều tiết số byte in flight.

**Bài 21 — Cache.** Publication pointer đã lên revision 9 nhưng CDN vẫn trả revision 8. Điều này khác thế nào với việc một reader thấy nửa revision 8/nửa revision 9? Đề xuất ETag/TTL và freshness SLO.

**Bài 22 — Zero vs missing.** Một cửa sổ không nhận record từ partition B đang offline. Có được hiển thị doanh thu 0 không? Cần bằng chứng nào để phân biệt “không có giao dịch” và “chưa nhận dữ liệu”?

**Bài 23 — Security.** Bảng staging chứa thông tin nhạy cảm, nhưng published view chỉ có tổng theo danh mục. Thiết kế quyền truy cập để consumer không bypass publication gate.

**Bài 24 — Kiểm chứng end-to-end.** Viết kế hoạch thử nghiệm gồm baseline tuần tự, shuffle phân tán, watermark/late event, quarantine, retry, correction, reader concurrent và audit; nêu bất biến theo currency/group/window/revision.

### Gợi ý bài 14

Với full-value upsert, các mốc:

```text
revision 1 EARLY    total=100
revision 2 ON_TIME  total=300
revision 3 UPSERT   total=350
revision 4 FINAL    total=350

Latest full value = 350
Không cộng các revision thành 1100.
```

### Gợi ý bài 18

```text
Old active snapshot = revision 5
New candidate       = revision 6

Crash trước khi pointer COMMIT:
  -> Revision 5 vẫn active.

Commit pointer thành công:
  -> Reader mới được thấy revision 6 đầy đủ.

Reader đã pin revision 5:
  -> Vẫn đọc được revision 5 theo retention/isolation.
```

## 22. Ghi nhớ

**Kết quả chỉ được phép nhìn thấy khi đã thỏa hợp đồng công bố, không phải ngay khi worker tính xong hoặc sink ghi một phần.** Hợp đồng phải xác định phạm vi input, phiên bản logic/reference, completeness, chất lượng, đối soát, trạng thái PROVISIONAL/FINAL, cách commit bền vững và giao thức đọc nhất quán.

Trong **DATA_PROCESSING**, hãy **stage rồi validate** trước khi chuyển **publication pointer/snapshot** theo thao tác nguyên tử. Với batch, FINAL đòi hỏi những unit bắt buộc đã commit và quality gate đạt. Với streaming, ON_TIME có thể còn nhận late event; các bản EARLY/UPSERT/FINAL là **phiên bản của cùng kết quả**, không phải nhiều fact để cộng. Với phân tán, cần kiểm soát attempt, revision, fencing, manifest, backpressure và retention. Với consumer, cần pin snapshot và tuân đúng loại output (append, upsert, delta hay retraction). Cuối cùng, hãy kiểm thử crash/replay và reader đồng thời: **mỗi lần đọc hợp lệ phải thấy một phiên bản đủ điều kiện và nhất quán, không bao giờ thấy dữ liệu đang công bố dở hoặc báo cáo thiếu được ngụy trang là FINAL**.
