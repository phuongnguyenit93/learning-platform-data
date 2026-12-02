# Ghi tạm và công bố sau khi kiểm tra hoàn tất

Một hệ thống phân tích doanh thu xử lý 12 lượt nhận thanh toán từ hai partition nguồn. Bước chuẩn hóa và tổng hợp đã hoàn thành gần hết, nhưng dữ liệu tham chiếu của **một khách hàng** vẫn chưa sẵn sàng. Một worker khác đã ghi xong 5 trên 6 nhóm kết quả. Nếu dashboard đọc trực tiếp các bảng đang được ghi, người dùng có thể thấy **tổng tiền thiếu**, số nhóm không nhất quán, hoặc một bản báo cáo trong đó một số nhóm là phiên bản mới còn những nhóm khác vẫn thuộc phiên bản cũ.

Giải pháp trọng tâm của bài **“Ghi tạm và công bố sau khi kiểm tra hoàn tất”** là **tách quá trình tạo dữ liệu khỏi hành động làm cho dữ liệu trở thành phiên bản chính thức**:

1. **Ghi tạm (stage)** kết quả vào khu vực riêng có `runId`, `attemptId` và phạm vi nguồn cụ thể.
2. **Kiểm tra hoàn tất và đúng**: đủ partition/offset, không còn bản bắt buộc đang `PENDING`, qua validation, đối soát số lượng, tiền, khóa nhóm và phiên bản tham chiếu.
3. **Công bố (publish)** một phiên bản đã kiểm chứng bằng thao tác chuyển **con trỏ phiên bản/manifest** có điều kiện, để độc giả chỉ nhìn thấy phiên bản hoàn chỉnh.
4. **Dọn vùng tạm** theo thời hạn an toàn sau khi phiên bản không còn được tham chiếu; lỗi giữa chừng không được làm mất phiên bản đang phục vụ.

Chủ đề nằm trong chương **Công bố đầu ra** của module **DATA_PROCESSING**: thiết kế pipeline qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với **Java Collections và Stream API**; phân biệt **batch, streaming và xử lý phân tán**, đồng thời xử lý state, cửa sổ thời gian, điều tiết tải, retry, checkpoint và đối soát.

**Nguyên tắc:** `STAGED`, `VALIDATED`, `PUBLISHED` là những trạng thái khác nhau. **Ghi xong một file hoặc một batch không đồng nghĩa kết quả đã đủ và được phép xuất hiện trên dashboard.**

## 1. Vì sao ghi thẳng vào đầu ra chính thức dễ gây sai?

Giả sử báo cáo hiện hành `v1` đã hoàn chỉnh với tổng 900 VND; hệ thống đang tính `v2` với tổng kỳ vọng 1.200 VND, chia làm ba nhóm:

| Nhóm | v1 đã công bố | v2 dự kiến | Tình trạng v2 |
| --- | ---: | ---: | --- |
| T1/VIP | 300 | 500 | Đã tính |
| T1/NEW | 400 | 250 | Đang xử lý |
| T2/TRIAL | 200 | 450 | Chưa nhận đủ reference |
| **Tổng** | **900** | **1.200** | **Chưa hoàn tất** |

Nếu writer **ghi đè tại chỗ** từng nhóm và reader truy vấn giữa quá trình, nó có thể thấy:

```text
T1/VIP = 500  (v2)
T1/NEW = 400  (v1)
T2/TRIAL = 200 (v1)
TỔNG = 1100   (bản lai, không phải v1 hay v2)
```

Một số hệ lưu trữ có **transaction và snapshot isolation** có thể tránh việc này nếu toàn bộ cập nhật nằm trong đúng một transaction. Nhưng khi output trải trên nhiều file, partition, bảng, object hoặc hệ thống đích, **không được mặc định** từng lệnh `write` tự tạo một snapshot đa đối tượng nguyên tử.

### 1.1. Bốn loại “hoàn tất” khác nhau

| Mốc | Ý nghĩa | Có thể công bố không? |
| --- | --- | --- |
| **Đã tạo output** | Worker viết ra các row/file tạm | Chưa |
| **Đã ghi bền vững** | Blob/bảng staging đã được lưu và có thể đọc lại | Chưa đủ |
| **Đã kiểm chứng snapshot** | Đủ phạm vi, đúng contract, không còn blocker | Có thể đề xuất publish |
| **Đã công bố thành công** | Reader resolve được manifest/con trỏ chính thức mới | Có, theo phạm vi giao dịch thực tế |

Độ bền (*durability*), tính nguyên tử (*atomicity*) và tính đầy đủ (*completeness*) **không phải một thuộc tính**. Một file staging có thể bền mà vẫn thiếu partition; một con trỏ publish có thể atomic nhưng lại trỏ tới dữ liệu sai nếu không kiểm tra; một dashboard có thể đọc snapshot nhất quán nhưng snapshot đó dựa trên **cutoff nguồn chưa đủ**.

### 1.2. Mô hình staging → validation → publication

```mermaid
flowchart TD
    S["Source snapshot / offset vector"] --> P["Normalize, filter, join, group"]
    P --> W["Staging output v2 / attempt"]
    W --> M["Manifest + lineage + checksums"]
    M --> G{"Publication gate"}
    G -->|"Thiếu offset / pending / diff / conflict"| B["BLOCKED: giữ v1 phục vụ"]
    G -->|"PASS"| V["VALIDATED v2"]
    V --> C{"CAS / transaction publish pointer"}
    C -->|"Thành công"| L["currentVersion = v2"]
    C -->|"Stale owner/version"| R["REJECTED / kiểm tra lại"]
    L --> Q["Reader lấy snapshot v2 nhất quán"]
    B --> F["Retry / sửa reference / rebuild staging"]
    F --> W
```

**Reader không được tự quét thư mục staging và chọn file mới nhất.** Nó phải đi từ **nguồn sự thật về phiên bản đã publish** đến đúng manifest và dữ liệu được manifest đó mô tả.

## 2. Thiết kế hợp đồng công bố (publication contract)

Trước khi code, xác định rõ **đơn vị công bố**:

- Toàn bộ bảng doanh thu một ngày?
- Một nhóm `(businessDay,tenantId,segment)`?
- Một cửa sổ `[windowStart,windowEnd)` đã final?
- Một snapshot gồm nhiều partition nguồn với cùng vector offset?
- Một bộ gồm cả bảng chi tiết và bảng aggregate mà dashboard phải thấy cùng phiên bản?

Không có câu trả lời duy nhất. Nếu dashboard cần **một tổng toàn quốc khớp các nhóm**, công bố độc lập từng partition có thể tạo ảnh lai. Nếu mỗi tenant độc lập và hợp đồng cho phép độ mới khác nhau, có thể có **con trỏ publish riêng theo tenant**, nhưng các phép so liên tenant phải biết cách chốt snapshot đồng nhất.

### 2.1. Phân biệt bốn định danh

```text
sourceSnapshot   = payments-2026-11-29-cutoff-A
runId            = revenue-day-2026-11-29-rule-v3
attemptId        = attempt-002
outputVersion    = revenue-2026-11-29-v2
```

| Định danh | Ý nghĩa | Có ổn định khi retry? |
| --- | --- | --- |
| `sourceSnapshot` / vector offsets | Chính xác phạm vi dữ liệu đầu vào | **Có**, nếu retry cùng scope |
| `runId` / computation specification | Phiên tính với bộ quy tắc xác định | Thường có, cần ghi rule/config |
| `attemptId` | Một lần chạy cụ thể có thể lỗi giữa chừng | **Không**, retry là attempt khác |
| `outputVersion` | Phiên bản kết quả logic muốn công bố | **Có**, nếu tái tính cùng snapshot/rules |

**Không đặt tên output version chỉ theo thời điểm máy** nếu dữ liệu có thể được chạy lại hoặc correction. Dùng một identity theo snapshot/rule và một con trỏ publish có version, cho phép kiểm tra kết quả cùng logical version có khớp hay không.

### 2.2. Manifest nên ghi gì?

Một manifest có thể chứa:

```yaml
outputVersion: revenue-2026-11-29-v2
runId: revenue-day-2026-11-29-rule-v3
attemptId: attempt-002
sourceSnapshot: payments-cutoff-A
sourcePositions:
  p0: 106
  p1: 207
schemaVersion: payment-v2
ruleVersion: revenue-v3
referenceSnapshot: customer-segment-v9
businessZone: Asia/Ho_Chi_Minh
outputType: SNAPSHOT
status: VALIDATED
sourceDeliveries: 12
includedPaid: 9
excluded: 1
duplicate: 1
rejected: 1
pending: 0
groupCount: 6
contributionCount: 9
amountVnd: "930"
outputSha256: <digest của dữ liệu canonical>
```

Đây là **ví dụ cấu trúc manifest trong bài học**, không phải thay đổi metadata YAML của lesson và không khẳng định đã tồn tại trong repository. Những trường có giá trị khác nhau theo workload có thể mở rộng: `windowConfig`, `allowedLateness`, `partitionerVersion`, `codeVersion`, `sourceChecksum`, `sinkTransactionId` hoặc `outputFiles` kèm checksum/size.

Điều quan trọng không phải có thật nhiều metadata, mà là đủ để trả lời:

1. **Dữ liệu đến từ đâu và đã bao phủ phần nào?**
2. **Được tính theo rule và reference nào?**
3. **Kết quả đã kiểm tra các bất biến gì?**
4. **Các object/file nào thuộc cùng snapshot?**
5. **Ai đã công bố, tại version/epoch nào, và reader phải lấy gì?**

### 2.3. Con trỏ phiên bản và tính bất biến

Một mô hình tốt cho snapshot:

```text
/staging/run-42/attempt-2/...
/snapshots/revenue-v1/{manifest,part-*.parquet}
/snapshots/revenue-v2/{manifest,part-*.parquet}

published/current → revenue-v1   (trước publish)
published/current → revenue-v2   (sau publish)
```

Writer có thể tạo `revenue-v2` mà **không sửa `v1`**. Khi publish, chỉ thay **con trỏ current** bằng thao tác có điều kiện. Reader lấy `current` **một lần** và dùng cùng manifest phiên bản đó trong toàn bộ lần đọc. Không để mỗi truy vấn con tự resolve `current` một lần nếu yêu cầu snapshot nhất quán xuyên truy vấn.

Nếu giao diện đọc dữ liệu từ nhiều nguồn không chia sẻ transaction/snapshot protocol, một con trỏ riêng chỉ bảo đảm **một phần** nhất quán. Cần phối hợp snapshot token/version xuyên các truy vấn, hoặc chấp nhận nhất quán yếu hơn theo hợp đồng.

## 3. Ghi tạm: tạo kết quả mà người dùng chưa nhìn thấy

Staging có thể là:

- Bảng SQL `revenue_stage` với khóa `(runId,attemptId,GroupKey)`;
- Object prefix `s3://.../staging/run-.../attempt-.../`, hoặc blob storage tương đương;
- Một tập file tạm `*.tmp` trong cùng filesystem;
- Một tập upsert vào **table version chưa được trỏ bởi published snapshot**;
- Một changelog delta được giữ ở trạng thái `PREPARED` trước khi có commit.

Chọn nơi staging theo dữ liệu và khả năng rollback. Điều kiện tối thiểu là **reader chính thức không nhìn thấy dữ liệu staging**, và việc retry không trộn nhầm attempt đang lỗi với attempt đã được kiểm chứng.

### 3.1. Đừng viết đè vào đường dẫn của phiên bản đã publish

Không an toàn:

```text
current/revenue.csv
  -> mở và truncate
  -> ghi nửa số dòng
  -> crash
```

Reader có thể thấy file bị cắt hoặc dữ liệu nửa chừng. Tốt hơn:

```text
staging/attempt-2/revenue.csv.tmp  (ghi xong, kiểm tra)
snapshots/revenue-v2/revenue.csv   (immutable)
published/current                 (thay atomically nếu hỗ trợ)
```

Việc **rename** một file đơn lẻ có thể atomic khi filesystem và hệ điều hành hỗ trợ, nhưng **không suy ra atomicity cho một thư mục chứa nhiều file**, càng không suy ra durability sau mất điện nếu thiếu quy trình flush/fsync cần thiết. Với object store, không mặc định có atomic rename. Khi publish nhiều object, ưu tiên **manifest đã xác thực + con trỏ metadata có CAS/transaction**.

### 3.2. Kiểm soát việc ghi trùng trong staging

Nếu một partition-task ghi partial `(count=3,sum=200)`, bị timeout rồi chạy lại, có thể xuất hiện:

```text
attempt-1 / partition-p0 / group-G → partial 3 / 200
attempt-2 / partition-p0 / group-G → partial 3 / 200
```

**Không được merge cả hai partial** chỉ vì chúng có mặt trong staging. Hợp đồng nên chọn một **logical partial ID** `(sourceSnapshot,partition,offsetRange,metricVersion,groupKey)` và chỉ một **committed attempt**. Các attempt còn lại là `ABORTED` hoặc không được đưa vào manifest chính thức.

Một lần chạy lại có thể tạo checksum khác khi kết quả không được canonical hóa (ví dụ thứ tự dòng khác); việc so checksum cần chuẩn hóa **order, locale, timezone, numeric scale/format, encoding** và manifest scope trước.

### 3.3. Bảo vệ staging khỏi tăng vô hạn

Staging không đồng nghĩa giữ mọi thứ mãi mãi:

- Giới hạn số phiên bản chưa publish và số attempts;
- Hạn mức dung lượng (bytes) và số file/partitions;
- Retention cho audit, quarantine, pending và output staged;
- Cảnh báo thời gian tồn tại của stage chưa hoàn tất;
- Dọn **chỉ những object chắc chắn không còn được reader hay recovery tham chiếu**;
- Không xóa `v1` ngay khi vừa publish `v2` nếu còn reader đã pin snapshot `v1`.

Nếu thiếu không gian staging, phải **backpressure** nguồn/worker hoặc dùng spill/durable storage khác, không tự xóa kết quả đang phục vụ để lấy chỗ.

## 4. “Kiểm tra hoàn tất” phải kiểm cả phạm vi nguồn và kết quả

Một output có thể đúng phép cộng trên **những event đã xử lý**, nhưng vẫn thiếu một partition hoặc một event đang pending. Publication gate phải trả lời cả **đủ chưa** lẫn **đúng chưa**.

### 4.1. Kiểm tra bao phủ nguồn (*coverage*)

Giả sử nguồn được chốt tại vector nextOffset:

```text
p0: [0,6)  => 6 source deliveries
p1: [0,6)  => 6 source deliveries

expectedSourceDeliveries = 12
```

Không chỉ kiểm tra `maxOffset=5` của cả job. Phải xác định:

- Có đủ **mọi partition** trong scope?
- Mỗi partition có đầy đủ và không trùng **mọi offset trong khoảng**?
- Có gap 3,4 bị bỏ qua nhưng max vẫn là 5 không?
- Có record thuộc partition ngoài scope bị nhập nhầm?
- Output và manifest có cùng source snapshot, schema/rule/reference version?

Đây là bài toán nguồn hữu hạn đã chốt. Trong streaming, cutoff là **vector offset/epoch/checkpoint** hoặc điều kiện hoàn tất theo window, không nhất thiết là “hết topic”.

### 4.2. Kiểm tra phân loại mọi delivery

Với ví dụ không tạo nhiều output trên một input, mỗi delivery có một decision cuối hoặc pending:

```text
receivedDeliveries
  = included + excluded + duplicate + rejected + pending + blocked
```

Nếu còn `pending>0`, không gọi `FINAL_COMPLETE` đối với một snapshot bắt buộc đủ event. Nếu đã chuyển pending sang durable queue và công bố `PRELIMINARY` theo hợp đồng, cần **ghi rõ tính chưa đầy đủ**, mốc và cơ chế correction sau đó. Không được đổi nhãn `PENDING` thành `REJECTED` chỉ vì hết retry budget.

### 4.3. Kiểm tra count/sum và group keys

Khi mỗi sự kiện PAID duy nhất góp một lần vào đúng một nhóm:

```text
sum(group.count) = includedPaid
sum(group.sum) = sum(amount của included unique logical events)
```

Đồng thời phải đối chiếu:

- **Hợp `GroupKey`** giữa output và nguồn tham chiếu; phát hiện nhóm thiếu/thừa;
- Count và BigDecimal sum theo **từng nhóm**, không chỉ tổng toàn cục;
- Bản ghi duplicate và bị loại có **reason** và dấu vết;
- Customer/reference snapshot là **một phiên bản nhất quán**;
- Ngày nghiệp vụ tính từ **event time và timezone công bố**, không phải khi worker xử lý;
- Kiểm tra join cardinality; một fact ghép 3 dimension rows có thể làm tổng **nhân ba** dù output đã ghi đủ.

Nếu output có **sliding window chồng lấn**, `sum(group.count)` bằng số **window memberships hợp lệ**, không tự bằng số event duy nhất. Nếu có correction/retraction, phải kiểm tra **đóng góp ròng của phiên bản cuối**, không chỉ tổng số delta đã nhận.

### 4.4. Kiểm tra cấu trúc và integrity

Tùy định dạng dữ liệu:

| Kiểm tra | Phát hiện |
| --- | --- |
| File/partition count, byte length | Thiếu object hoặc file rỗng bất thường |
| Schema/column order, nullability, precision | Output đọc sai schema hoặc mất phần thập phân |
| SHA-256/CRC với canonical output | Tráo/tamper hoặc dữ liệu khác manifest |
| Unique output key `(version,GroupKey)` | Hai row cùng khóa do retry merge sai |
| Row-count, min/max, amount sum | Thiếu/thừa đóng góp |
| Source coverage manifest | Thiếu offset/partition/part |
| Rule/ref/timezone version | Trộn hai bản định nghĩa |
| Pending, retry, quarantine status | Chưa có quyết định cuối |
| Snapshot readability | Object đã ghi có đọc được bằng quyền của consumer? |

**Checksum chỉ chứng minh dữ liệu khớp nội dung đã hash**, không tự chứng minh số tiền đúng hoặc không thiếu event nguồn. Một output sai nhưng được hash nhất quán vẫn có checksum đúng.

### 4.5. Gate là điều kiện nghiệp vụ, không phải chỉ `filesExist()`

Một gate tổng quát:

```text
ready =
    allExpectedSourcePartitionsCovered
    AND noMissingOrDuplicateSourcePositions
    AND allRequiredWorkDecided
    AND pendingCount == 0
    AND noUnresolvedAmbiguousWrites
    AND schemaAndReferenceVersionsConsistent
    AND logicalEffectsDeduplicated
    AND perGroupCountSumReconciled
    AND outputObjectsDurableAndReadable
    AND manifestChecksumsValid
    AND publishOwnershipStillValid
```

Một số điều kiện phụ thuộc workload, nhưng **không được bỏ điều kiện chỉ vì chạy chậm**. Cần phân biệt `VALIDATION_FAILED` với `WAITING_FOR_REFERENCE`: một lỗi dữ liệu không sửa được bằng retry khác một phụ thuộc chưa có dữ liệu.

## 5. Công bố phiên bản bằng một hành động có điều kiện

Tạo xong `v2` không có nghĩa được tự đặt `current=v2`. Publisher cần chống hai trường hợp:

- **Hai writer cùng công bố:** writer A và B cùng đọc `current=v1`, A publish `v2`; B publish `v3` dựa trên snapshot nguồn cũ. Nếu B ghi đè mù, dashboard có thể **lùi phiên bản hoặc bỏ correction**.
- **Retry sau timeout:** A đã publish thành công nhưng không nhận được phản hồi; A gọi publish lại. Một hành động có hiệu ứng đã hoàn thành cần **được nhận diện idempotent**, không tạo lịch sử mâu thuẫn.

### 5.1. Compare-and-swap (CAS)

Trong hệ hỗ trợ phiên bản metadata hoặc transaction:

```text
current = v1
candidate = v2, manifest đã VALIDATED

CAS(current, expected=v1, next=v2)

Nếu true:
    PUBLISHED v2
Nếu false:
    STALE_EXPECTED_VERSION / CONCURRENT_PUBLISH
    đọc lại current và đánh giá có cần rebuild
```

**Không mặc định CAS tồn tại chỉ vì có API ghi một file/object.** Một số object store cung cấp conditional write theo ETag/generation; database có thể dùng transaction với compare-version; metadata service có thể hỗ trợ CAS. Cần xem API, tính nhất quán khi đọc con trỏ, và cách phối hợp với danh sách object được manifest tham chiếu.

### 5.2. Hợp đồng idempotency khi gọi publish lặp

Nếu `current.version==candidate.version` và **manifest, checksums, phạm vi nguồn, rule và các output object giống nhau**, publisher có thể trả `ALREADY_PUBLISHED`. Nếu cùng `outputVersion` nhưng checksum hoặc source scope khác, phải báo `VERSION_CONTENT_CONFLICT`, không âm thầm ghi đè.

`attemptId` được phép khác giữa hai lần thử; `outputVersion` và nội dung logic phải ổn định nếu retry **cùng computation**. Nếu bổ sung một reference snapshot khác khiến output thay đổi, cần định nghĩa rõ liệu đây là **attempt chưa từng publish** của cùng phiên bản, hay **một phiên bản output mới**; không được sửa một phiên bản **đã publish bất biến**.

### 5.3. Reader cần pin một snapshot

Thao tác an toàn về mặt logic:

```text
reader:
    snapshot = loadPublishedPointerOnce()
    manifest = loadManifest(snapshot.version)
    verify manifest.version == snapshot.version
    read all output parts declared by manifest
    render/aggregate within this pinned version
```

Nếu reader phải truy vấn nhiều service, truyền `snapshotToken/outputVersion` giữa các truy vấn hoặc yêu cầu backend thống nhất snapshot. Nếu một truy vấn đọc trước publish và truy vấn khác đọc sau publish mà không pin version, giao diện có thể hiển thị **hai phiên bản trộn** dù từng service làm đúng.

### 5.4. Trình tự công bố và tính bền vững

Một trình tự tổng quát:

```text
1. Tính và ghi các output parts vào staging.
2. Xác nhận từng part đã được lưu đủ bền và có thể đọc.
3. Kiểm tra schema, coverage, counters, checksum, source lineage.
4. Tạo manifest immutable cho outputVersion.
5. Đảm bảo toàn bộ object tham chiếu bởi manifest đã sẵn sàng.
6. CAS/transaction chuyển published/current đến manifest mới.
7. Phản hồi PUBLISHED khi nguồn sự thật về con trỏ xác nhận commit.
8. Chỉ sau đó cập nhật trạng thái thông báo/metrics và xử lý GC.
```

Không thể thay thế cả chuỗi bằng một lệnh `rename` khi output trải nhiều hệ. Nếu con trỏ publish đã thành công nhưng response bị mất, kiểm tra lại con trỏ và **manifest identity** trước khi retry; không tự tạo một phiên bản mới chỉ vì request timeout.

## 6. Dataset ví dụ: 12 delivery, 2 partition, một customer đến muộn

Ta có một tập nguồn đã chốt gồm `p0=[0,6)` và `p1=[0,6)`. Mỗi event mang `(tenantId,eventId,customerId,status,amountVnd,eventTime)`. Quy tắc chuẩn hóa:

- `status` đưa về `PAID` hoặc `CANCELLED`;
- `amountVnd` là chuỗi số nguyên **không âm**, dùng `BigDecimal` để không có sai số dấu phẩy động;
- `eventTime` phải là timestamp ISO-8601 có offset; ngày nghiệp vụ tính theo `Asia/Ho_Chi_Minh`;
- Business event key là `(tenantId,eventId)`; delivery trùng nội dung đã chuẩn hóa không cộng thêm;
- Join dimension theo `(tenantId,customerId)`, phân khúc thuộc **một snapshot tham chiếu có version**;
- Mỗi logical event `PAID` hợp lệ đóng góp **đúng một lần** vào `(businessDay,tenantId,segment)`;
- `CANCELLED` hợp lệ nhưng `EXCLUDED` khỏi chỉ số doanh thu; record sai amount `REJECTED` và có audit.

| SourceRef | Event key | Customer | Status | Amount (VND) | Diễn giải |
| --- | --- | --- | --- | ---: | --- |
| p0#0 | T1/E1 | C1 | PAID | 100 | T1/VIP, 29/11 |
| p0#1 | T1/E2 | C2 | PAID | 200 | T1/NEW, 29/11 |
| p0#2 | T1/E3 | C1 | CANCELLED | 900 | Hợp lệ, loại khỏi metric |
| p0#3 | T1/E4 | C1 | PAID | 50 | T1/VIP, 29/11 |
| p0#4 | T1/E5 | C2 | PAID | 75 | T1/NEW, **28/11** |
| **p0#5** | **T1/E6** | **C99** | **PAID** | **60** | **R1 chưa có reference C99 → PENDING** |
| p1#0 | T2/E7 | C1 | PAID | 300 | T2/TRIAL, 29/11 |
| p1#1 | T2/E8 | C1 | PAID | 80 | T2/TRIAL, 29/11 |
| p1#2 | T2/E9 | C2 | PAID | 40 | T2/NEW, **28/11** |
| p1#3 | T2/E10 | C1 | PAID | -10 | `REJECTED/INVALID_AMOUNT` |
| p1#4 | T1/E2 | C2 | ` paid ` | 200 | Duplicate `T1/E2`, cùng `Instant` |
| p1#5 | T2/E12 | C2 | PAID | 25 | T2/NEW, 29/11 |

Snapshot reference **R1** chứa `T1/C1=VIP`, `T1/C2=NEW`, `T2/C1=TRIAL`, `T2/C2=NEW` nhưng **chưa xác nhận hoàn tất** và chưa có C99. Vì thế bản `p0#5` không được gọi là `UNKNOWN_CUSTOMER` vĩnh viễn, mà là **PENDING**.

Snapshot reference **R2** đã chốt, bổ sung `T1/C99=VIP`. Stage được tính lại từ **cùng source snapshot** và R2 sẽ không còn pending.

### 6.1. Hai lần staging có kết quả khác nhau

| Metric | Stage R1 — chưa được công bố | Stage R2 — đủ điều kiện |
| --- | ---: | ---: |
| Source deliveries | 12 | 12 |
| INCLUDED PAID | 8 | 9 |
| EXCLUDED CANCELLED | 1 | 1 |
| DUPLICATE | 1 | 1 |
| REJECTED | 1 | 1 |
| PENDING | **1** | **0** |
| Số nhóm không rỗng | 6 | 6 |
| Tổng PAID đã tính | **870 VND** | **930 VND** |
| Publication gate | **BLOCKED** | **PASS** |

**Cả R1 và R2 đều có thể cho số liệu tự nhất quán trên những event đã tính**, nhưng R1 vẫn **không đủ nguồn tham chiếu** cho một event. `sum(group.count)=8` ở R1 không chứng minh đã xử lý đủ 9 logical PAID hợp lệ trong snapshot đầy đủ.

### 6.2. Kết quả cuối theo nhóm với R2

| GroupKey `(businessDay,tenant,segment)` | Count | Sum (VND) |
| --- | ---: | ---: |
| 2026-11-28 / T1 / NEW | 1 | 75 |
| 2026-11-28 / T2 / NEW | 1 | 40 |
| 2026-11-29 / T1 / NEW | 1 | 200 |
| 2026-11-29 / T1 / VIP | 3 | 210 |
| 2026-11-29 / T2 / NEW | 1 | 25 |
| 2026-11-29 / T2 / TRIAL | 2 | 380 |
| **Tổng** | **9** | **930** |

Tổng từ R2: `75+40+200+210+25+380=930` VND. R1 có nhóm T1/VIP ngày 29 bằng `150` VND; chỉ sau khi xử lý E6 60 VND, nhóm mới thành `210`. Trong cả hai stage, **hai delivery của E2 chỉ được tính một lần**.

**Điểm cần học:** nếu publish R1 vì “đã ghi đủ 6 nhóm”, dashboard sẽ thấy 870 VND và có thể coi đó là doanh thu cuối. Nếu giữ `v1` cho đến khi R2 đủ điều kiện, độc giả không bao giờ thấy bản **R1 chưa hoàn tất như bản chính thức**.

## 7. Java 17: staging, publication gate và con trỏ phiên bản nguyên tử trong RAM

Chương trình tự chứa sau mô phỏng **hai lần staging** trên cùng snapshot 12 delivery:

1. `attempt-1` dùng reference `R1` chưa hoàn chỉnh → tính được **8 PAID / 870 VND**, còn **1 PENDING**. Gate **chặn công bố**, reader vẫn nhìn thấy `v1`.
2. `attempt-2` dùng reference `R2` đã hoàn chỉnh → tính được **9 PAID / 930 VND**, không pending. Gate kiểm tra coverage, audit, group count/sum và SHA-256 trên dạng biểu diễn canonical.
3. Publisher dùng `AtomicReference.compareAndSet` làm **mô hình con trỏ công bố nguyên tử trong cùng JVM** từ `v1` sang `v2`.
4. Gọi publish cùng `v2` một lần nữa → `ALREADY_PUBLISHED`, không ghi dữ liệu lần hai.
5. Một writer có `expectedCurrentVersion=v1` cố publish `v3` sau khi `v2` đã thành current → `STALE_EXPECTED_VERSION`.
6. Reader đã lấy `v1` trước publish vẫn giữ bản `v1`; reader mới lấy `v2` nguyên vẹn, không nhìn thấy các map đang tính dở.

**Ranh giới trung thực:** đây là **mô hình trong RAM**, không phải database transaction, object-store CAS hay durable publish qua crash. Khi thực hành Java 17, mục tiêu là hiểu **hợp đồng dữ liệu và chuyển trạng thái**. Trong production, thay `AtomicReference` bằng metadata store/transaction hỗ trợ CAS và thay map staging bằng durable data parts có manifest.

### 7.1. Chương trình độc lập

Lưu thành `StagedPublicationDemo.java`:

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicReference;

public class StagedPublicationDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");
    static final String SOURCE_SNAPSHOT = "payments-cutoff-A";
    static final String RULE_VERSION = "revenue-v1";

    enum Kind {
        INCLUDED, EXCLUDED, DUPLICATE, REJECTED, PENDING
    }

    record CustomerKey(String tenant, String customer) {}
    record EventKey(String tenant, String eventId) {}
    record Raw(
        String partition, int offset, String tenant,
        String eventId, String customer, String status,
        String amountVnd, String eventTime
    ) {
        String sourceRef() {
            return partition + "#" + offset;
        }
    }
    record Event(
        EventKey key, String customer, String status,
        BigDecimal amount, Instant eventTime
    ) {}
    record GroupKey(LocalDate day, String tenant, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int dayOrder = day.compareTo(other.day);
            if (dayOrder != 0) return dayOrder;
            int tenantOrder = tenant.compareTo(other.tenant);
            return tenantOrder != 0
                ? tenantOrder : segment.compareTo(other.segment);
        }
    }
    record Stats(long count, BigDecimal sum) {
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }
    record Decision(
        String sourceRef, Kind kind, String reason,
        Event event, GroupKey group
    ) {}

    record ReferenceSnapshot(
        String version, boolean complete,
        Map<CustomerKey, String> segments
    ) {
        ReferenceSnapshot {
            segments = Map.copyOf(segments);
        }
    }
    record Manifest(
        String outputVersion,
        String sourceSnapshot, Map<String, Integer> nextOffsets,
        String referenceVersion, String ruleVersion,
        int received, long included, long excluded,
        long duplicate, long rejected, long pending,
        long contributionCount, BigDecimal amountVnd,
        String outputSha256
    ) {
        Manifest {
            nextOffsets = Map.copyOf(nextOffsets);
        }
    }
    record Stage(
        String outputVersion, String attemptId,
        List<Decision> decisions,
        Map<GroupKey, Stats> groups,
        Manifest manifest
    ) {
        Stage {
            decisions = List.copyOf(decisions);
            groups = Collections.unmodifiableMap(
                new TreeMap<>(groups));
        }
    }
    record Snapshot(
        String version, Map<GroupKey, Stats> groups,
        Manifest manifest
    ) {
        Snapshot {
            groups = Collections.unmodifiableMap(
                new TreeMap<>(groups));
        }
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }
    static final class PublicationProblem extends RuntimeException {
        PublicationProblem(String code) { super(code); }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(
            raw.customer(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID")
                && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }
        String textAmount =
            required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!textAmount.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException exception) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, id), customer,
            status, new BigDecimal(textAmount), time);
    }

    static GroupKey groupOf(Event event, String segment) {
        return new GroupKey(
            event.eventTime()
                .atZone(BUSINESS_ZONE).toLocalDate(),
            event.key().tenant(), segment);
    }

    // Scope ở ví dụ bắt đầu từ 0 trong từng partition.
    // Bản ghi nằm ngoài scope hoặc thiếu/gap đều làm staging fail.
    static List<Raw> orderedAndCovered(
            List<Raw> source, Map<String, Integer> expectedNext) {
        List<Raw> ordered = source.stream()
            .sorted(Comparator.comparing(Raw::partition)
                .thenComparingInt(Raw::offset))
            .toList();
        Map<String, Integer> next = new HashMap<>();
        for (Raw raw : ordered) {
            if (!expectedNext.containsKey(raw.partition())) {
                throw new PublicationProblem(
                    "UNEXPECTED_PARTITION");
            }
            int expected = next.getOrDefault(
                raw.partition(), 0);
            if (raw.offset() != expected) {
                throw new PublicationProblem(
                    "SOURCE_GAP_OR_DUPLICATE_POSITION");
            }
            next.put(raw.partition(), expected + 1);
        }
        if (!next.equals(expectedNext)) {
            throw new PublicationProblem(
                "INCOMPLETE_SOURCE_COVERAGE");
        }
        return ordered;
    }

    static long count(List<Decision> decisions, Kind kind) {
        return decisions.stream()
            .filter(d -> d.kind() == kind).count();
    }
    static long totalCount(Map<GroupKey, Stats> groups) {
        return groups.values().stream()
            .mapToLong(Stats::count).sum();
    }
    static BigDecimal totalSum(Map<GroupKey, Stats> groups) {
        return groups.values().stream()
            .map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    // Canonical SHA-256 cho lineage và output groups của ví dụ.
    // Không thay thế source checksum / file checksums trong production.
    static String fingerprint(
            String source, Map<String, Integer> nextOffsets,
            String refVersion, String ruleVersion,
            Map<GroupKey, Stats> groups) {
        StringBuilder canonical = new StringBuilder();
        canonical.append(source).append('|')
            .append(refVersion).append('|')
            .append(ruleVersion).append('\n');
        nextOffsets.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(e -> canonical.append(e.getKey())
                .append('=').append(e.getValue()).append('\n'));
        groups.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(e -> canonical
                .append(e.getKey().day()).append('|')
                .append(e.getKey().tenant()).append('|')
                .append(e.getKey().segment()).append('|')
                .append(e.getValue().count()).append('|')
                .append(e.getValue().sum().toPlainString())
                .append('\n'));
        try {
            byte[] bytes = MessageDigest.getInstance("SHA-256")
                .digest(canonical.toString().getBytes(
                    StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException impossibleOnJava17) {
            throw new IllegalStateException(
                "SHA256_UNAVAILABLE", impossibleOnJava17);
        }
    }

    // Stage từ đầu trên cùng snapshot; không ghi current pointer.
    static Stage buildStage(
            List<Raw> source, Map<String, Integer> expectedNext,
            ReferenceSnapshot ref, String outputVersion,
            String attemptId) {
        List<Raw> ordered =
            orderedAndCovered(source, expectedNext);
        Map<EventKey, Event> firstByEvent = new HashMap<>();
        List<Decision> decisions = new ArrayList<>();
        Map<GroupKey, Stats> groups = new TreeMap<>();

        for (Raw raw : ordered) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem problem) {
                decisions.add(new Decision(
                    raw.sourceRef(), Kind.REJECTED,
                    problem.getMessage(), null, null));
                continue;
            }

            Event first = firstByEvent.putIfAbsent(
                event.key(), event);
            if (first != null) {
                if (first.equals(event)) {
                    decisions.add(new Decision(
                        raw.sourceRef(), Kind.DUPLICATE,
                        "SAME_EVENT", null, null));
                } else {
                    decisions.add(new Decision(
                        raw.sourceRef(), Kind.REJECTED,
                        "CONFLICTING_EVENT_ID", null, null));
                }
                continue;
            }

            String segment = ref.segments().get(
                new CustomerKey(
                    event.key().tenant(), event.customer()));
            if (segment == null) {
                Kind kind = ref.complete()
                    ? Kind.REJECTED : Kind.PENDING;
                String reason = ref.complete()
                    ? "UNKNOWN_CUSTOMER_COMPLETE_REFERENCE"
                    : "REFERENCE_NOT_READY";
                decisions.add(new Decision(
                    raw.sourceRef(), kind, reason, event, null));
                continue;
            }

            if (event.status().equals("CANCELLED")) {
                decisions.add(new Decision(
                    raw.sourceRef(), Kind.EXCLUDED,
                    "CANCELLED_NOT_IN_REVENUE",
                    event, null));
                continue;
            }

            GroupKey group = groupOf(event, segment);
            groups.merge(group,
                new Stats(1, event.amount()), Stats::plus);
            decisions.add(new Decision(
                raw.sourceRef(), Kind.INCLUDED,
                "PAID_VALID_UNIQUE", event, group));
        }

        Manifest manifest = new Manifest(
            outputVersion, SOURCE_SNAPSHOT, expectedNext, ref.version(),
            RULE_VERSION, ordered.size(),
            count(decisions, Kind.INCLUDED),
            count(decisions, Kind.EXCLUDED),
            count(decisions, Kind.DUPLICATE),
            count(decisions, Kind.REJECTED),
            count(decisions, Kind.PENDING),
            totalCount(groups), totalSum(groups),
            fingerprint(SOURCE_SNAPSHOT, expectedNext,
                ref.version(), RULE_VERSION, groups)
        );
        return new Stage(
            outputVersion, attemptId, decisions,
            groups, manifest);
    }

    // Publication gate đối soát chính bản stage; trong hệ thật
    // thêm durable audit, file-readability và nguồn đối chiếu độc lập.
    static void verifyReady(
            Stage stage, Map<String, Integer> expectedNext) {
        Manifest m = stage.manifest();
        if (!m.outputVersion().equals(stage.outputVersion())
                || !m.sourceSnapshot().equals(SOURCE_SNAPSHOT)
                || !m.nextOffsets().equals(expectedNext)
                || !m.ruleVersion().equals(RULE_VERSION)) {
            throw new PublicationProblem(
                "SOURCE_OR_RULE_SCOPE_MISMATCH");
        }

        Set<String> uniquePositions = new HashSet<>();
        for (Decision d : stage.decisions()) {
            if (!uniquePositions.add(d.sourceRef())) {
                throw new PublicationProblem(
                    "DUPLICATE_SOURCE_POSITION");
            }
        }
        if (m.received() != stage.decisions().size()
                || m.received() != expectedNext.values().stream()
                    .mapToInt(Integer::intValue).sum()
                || m.received() != m.included() + m.excluded()
                    + m.duplicate() + m.rejected() + m.pending()
                || m.included() !=
                    count(stage.decisions(), Kind.INCLUDED)
                || m.excluded() !=
                    count(stage.decisions(), Kind.EXCLUDED)
                || m.duplicate() !=
                    count(stage.decisions(), Kind.DUPLICATE)
                || m.rejected() !=
                    count(stage.decisions(), Kind.REJECTED)
                || m.pending() !=
                    count(stage.decisions(), Kind.PENDING)) {
            throw new PublicationProblem(
                "DECISION_COUNTER_MISMATCH");
        }

        Map<GroupKey, Stats> rebuilt = new TreeMap<>();
        for (Decision d : stage.decisions()) {
            if (d.kind() == Kind.INCLUDED) {
                if (d.event() == null || d.group() == null) {
                    throw new PublicationProblem(
                        "MISSING_CONTRIBUTION");
                }
                rebuilt.merge(d.group(),
                    new Stats(1, d.event().amount()),
                    Stats::plus);
            }
        }
        if (!rebuilt.equals(stage.groups())
                || totalCount(rebuilt) != m.contributionCount()
                || totalSum(rebuilt).compareTo(m.amountVnd()) != 0) {
            throw new PublicationProblem(
                "GROUP_RECONCILIATION_FAILED");
        }
        String digest = fingerprint(
            m.sourceSnapshot(), m.nextOffsets(),
            m.referenceVersion(), m.ruleVersion(),
            stage.groups());
        if (!digest.equals(m.outputSha256())) {
            throw new PublicationProblem(
                "OUTPUT_CHECKSUM_MISMATCH");
        }
        if (m.pending() != 0) {
            throw new PublicationProblem(
                "PENDING_DECISIONS_" + m.pending());
        }
    }

    static final class PublishedCatalog {
        private final Map<String, Integer> requiredOffsets;
        private final AtomicReference<Snapshot> current;

        PublishedCatalog(
                Snapshot initial,
                Map<String, Integer> requiredOffsets) {
            this.current = new AtomicReference<>(initial);
            this.requiredOffsets = Map.copyOf(requiredOffsets);
        }

        Snapshot readPinned() {
            return current.get();
        }

        String publish(
                Stage stage, String expectedCurrentVersion) {
            verifyReady(stage, requiredOffsets);
            Snapshot old = current.get();

            // Retry sau khi CAS đã thành công:
            // version và logical content phải thực sự giống nhau.
            if (old.version().equals(stage.outputVersion())) {
                if (!old.groups().equals(stage.groups())
                        || !old.manifest().equals(stage.manifest())) {
                    throw new PublicationProblem(
                        "VERSION_CONTENT_CONFLICT");
                }
                return "ALREADY_PUBLISHED";
            }
            if (!old.version().equals(expectedCurrentVersion)) {
                throw new PublicationProblem(
                    "STALE_EXPECTED_VERSION");
            }

            Snapshot next = new Snapshot(
                stage.outputVersion(),
                stage.groups(), stage.manifest());
            if (!current.compareAndSet(old, next)) {
                throw new PublicationProblem(
                    "CONCURRENT_PUBLISH");
            }
            return "PUBLISHED";
        }
    }

    static Raw raw(
            String partition, int offset, String tenant,
            String eventId, String customer, String status,
            String amount, String when) {
        return new Raw(
            partition, offset, tenant,
            eventId, customer, status, amount, when);
    }

    static List<Raw> source() {
        return List.of(
            raw("p0", 0, "T1", "E1", "C1", "PAID", "100",
                "2026-11-29T10:01:00+07:00"),
            raw("p0", 1, "T1", "E2", "C2", "PAID", "200",
                "2026-11-29T10:02:00+07:00"),
            raw("p0", 2, "T1", "E3", "C1", "CANCELLED", "900",
                "2026-11-29T10:03:00+07:00"),
            raw("p0", 3, "T1", "E4", "C1", "PAID", "50",
                "2026-11-29T10:04:00+07:00"),
            raw("p0", 4, "T1", "E5", "C2", "PAID", "75",
                "2026-11-28T23:58:00+07:00"),
            raw("p0", 5, "T1", "E6", "C99", "PAID", "60",
                "2026-11-29T10:06:00+07:00"),
            raw("p1", 0, "T2", "E7", "C1", "PAID", "300",
                "2026-11-29T10:07:00+07:00"),
            raw("p1", 1, "T2", "E8", "C1", "PAID", "80",
                "2026-11-29T10:08:00+07:00"),
            raw("p1", 2, "T2", "E9", "C2", "PAID", "40",
                "2026-11-28T23:59:00+07:00"),
            raw("p1", 3, "T2", "E10", "C1", "PAID", "-10",
                "2026-11-29T10:10:00+07:00"),
            // Cùng logical T1/E2, cùng Instant dù offset khác.
            raw("p1", 4, "T1", "E2", "C2", " paid ", "200",
                "2026-11-29T03:02:00Z"),
            raw("p1", 5, "T2", "E12", "C2", "PAID", "25",
                "2026-11-29T10:12:00+07:00")
        );
    }

    static ReferenceSnapshot referenceR1() {
        return new ReferenceSnapshot("R1", false, Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T2", "C1"), "TRIAL",
            new CustomerKey("T2", "C2"), "NEW"
        ));
    }
    static ReferenceSnapshot referenceR2() {
        return new ReferenceSnapshot("R2", true, Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T1", "C99"), "VIP",
            new CustomerKey("T2", "C1"), "TRIAL",
            new CustomerKey("T2", "C2"), "NEW"
        ));
    }

    static void requireGroup(
            Snapshot snapshot, String date, String tenant,
            String segment, long expectedCount, String expectedSum) {
        GroupKey key = new GroupKey(
            LocalDate.parse(date), tenant, segment);
        Stats actual = snapshot.groups().get(key);
        if (actual == null
                || actual.count() != expectedCount
                || actual.sum().compareTo(
                    new BigDecimal(expectedSum)) != 0) {
            throw new IllegalStateException(
                "GROUP_GOLDEN_MISMATCH_" + key);
        }
    }

    public static void main(String[] args) {
        List<Raw> input = source();
        Map<String, Integer> required =
            Map.of("p0", 6, "p1", 6);

        // v1 rỗng chỉ là snapshot bootstrap của mô phỏng.
        PublishedCatalog catalog = new PublishedCatalog(
            new Snapshot("v1", Map.of(), null), required);
        Snapshot readerPinnedV1 = catalog.readPinned();
        System.out.println(
            "BEFORE version=" + readerPinnedV1.version()
            + " groups=" + readerPinnedV1.groups().size());

        Stage first = buildStage(
            input, required, referenceR1(),
            "v2", "attempt-1");
        System.out.printf(
            "STAGE_R1 received=%d included=%d excluded=%d"
            + " duplicate=%d rejected=%d pending=%d sum=%s%n",
            first.manifest().received(), first.manifest().included(),
            first.manifest().excluded(),
            first.manifest().duplicate(),
            first.manifest().rejected(),
            first.manifest().pending(),
            first.manifest().amountVnd().toPlainString());

        try {
            catalog.publish(first, "v1");
            throw new IllegalStateException(
                "PENDING_STAGE_MUST_NOT_PUBLISH");
        } catch (PublicationProblem blocked) {
            if (!blocked.getMessage().equals(
                    "PENDING_DECISIONS_1")) {
                throw blocked;
            }
            System.out.println("PUBLISH_BLOCKED reason="
                + blocked.getMessage() + " current="
                + catalog.readPinned().version());
        }

        Stage ready = buildStage(
            input, required, referenceR2(),
            "v2", "attempt-2");
        System.out.printf(
            "STAGE_R2 received=%d included=%d excluded=%d"
            + " duplicate=%d rejected=%d pending=%d sum=%s%n",
            ready.manifest().received(), ready.manifest().included(),
            ready.manifest().excluded(),
            ready.manifest().duplicate(),
            ready.manifest().rejected(),
            ready.manifest().pending(),
            ready.manifest().amountVnd().toPlainString());

        String published = catalog.publish(ready, "v1");
        Snapshot current = catalog.readPinned();
        if (!published.equals("PUBLISHED")
                || !current.version().equals("v2")
                || current.groups().size() != 6
                || totalCount(current.groups()) != 9
                || totalSum(current.groups()).compareTo(
                    new BigDecimal("930")) != 0) {
            throw new IllegalStateException(
                "PUBLICATION_INVARIANT_FAILED");
        }
        System.out.printf(
            "%s version=%s groups=%d count=%d sum=%s%n",
            published, current.version(), current.groups().size(),
            totalCount(current.groups()),
            totalSum(current.groups()).toPlainString());

        String replay = catalog.publish(ready, "v1");
        if (!replay.equals("ALREADY_PUBLISHED")) {
            throw new IllegalStateException(
                "NON_IDEMPOTENT_PUBLICATION");
        }
        System.out.println("REPLAY=" + replay);

        // Writer cũ cố công bố v3 dựa trên current=v1 đã lỗi thời.
        Manifest v2Manifest = ready.manifest();
        Manifest staleManifest = new Manifest(
            "v3", v2Manifest.sourceSnapshot(),
            v2Manifest.nextOffsets(), v2Manifest.referenceVersion(),
            v2Manifest.ruleVersion(), v2Manifest.received(),
            v2Manifest.included(), v2Manifest.excluded(),
            v2Manifest.duplicate(), v2Manifest.rejected(),
            v2Manifest.pending(), v2Manifest.contributionCount(),
            v2Manifest.amountVnd(), v2Manifest.outputSha256());
        Stage staleCandidate = new Stage(
            "v3", "old-writer", ready.decisions(),
            ready.groups(), staleManifest);
        try {
            catalog.publish(staleCandidate, "v1");
            throw new IllegalStateException(
                "STALE_WRITER_MUST_NOT_PUBLISH");
        } catch (PublicationProblem stale) {
            if (!stale.getMessage().equals(
                    "STALE_EXPECTED_VERSION")) {
                throw stale;
            }
            System.out.println("STALE_WRITER="
                + stale.getMessage());
        }

        requireGroup(current, "2026-11-28", "T1", "NEW", 1, "75");
        requireGroup(current, "2026-11-28", "T2", "NEW", 1, "40");
        requireGroup(current, "2026-11-29", "T1", "NEW", 1, "200");
        requireGroup(current, "2026-11-29", "T1", "VIP", 3, "210");
        requireGroup(current, "2026-11-29", "T2", "NEW", 1, "25");
        requireGroup(current, "2026-11-29", "T2", "TRIAL", 2, "380");

        current.groups().forEach((key, stat) ->
            System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenant(), key.segment(),
                stat.count(), stat.sum().toPlainString()));
        System.out.printf(
            "PINNED_READER_VERSION=%s CURRENT_VERSION=%s%n",
            readerPinnedV1.version(), current.version());

        boolean checksumValid = current.manifest()
            .outputSha256().equals(fingerprint(
                current.manifest().sourceSnapshot(),
                current.manifest().nextOffsets(),
                current.manifest().referenceVersion(),
                current.manifest().ruleVersion(),
                current.groups()));
        if (!checksumValid
                || !readerPinnedV1.version().equals("v1")
                || catalog.readPinned() != current) {
            throw new IllegalStateException(
                "READER_OR_CHECKSUM_INVARIANT_FAILED");
        }
        System.out.println("MANIFEST_SHA256_VALID=true");
        System.out.println("RECONCILIATION=PASS");
    }
}
```

### 7.2. Biên dịch và kết quả dự kiến

Thực hành với Java 17:

```text
javac StagedPublicationDemo.java
java StagedPublicationDemo
```

```text
BEFORE version=v1 groups=0
STAGE_R1 received=12 included=8 excluded=1 duplicate=1 rejected=1 pending=1 sum=870
PUBLISH_BLOCKED reason=PENDING_DECISIONS_1 current=v1
STAGE_R2 received=12 included=9 excluded=1 duplicate=1 rejected=1 pending=0 sum=930
PUBLISHED version=v2 groups=6 count=9 sum=930
REPLAY=ALREADY_PUBLISHED
STALE_WRITER=STALE_EXPECTED_VERSION
2026-11-28 | T1 | NEW | count=1 sum=75 VND
2026-11-28 | T2 | NEW | count=1 sum=40 VND
2026-11-29 | T1 | NEW | count=1 sum=200 VND
2026-11-29 | T1 | VIP | count=3 sum=210 VND
2026-11-29 | T2 | NEW | count=1 sum=25 VND
2026-11-29 | T2 | TRIAL | count=2 sum=380 VND
PINNED_READER_VERSION=v1 CURRENT_VERSION=v2
MANIFEST_SHA256_VALID=true
RECONCILIATION=PASS
```

### 7.3. Vì sao ví dụ có thể so sánh chính xác?

- `orderedAndCovered` kiểm các offset `[0,6)` riêng ở `p0` và `p1`. Nếu thiếu `p1#2`, không thể “vô tình” có 11 row nhưng vẫn publish với cutoff 6/6.
- `normalize` chuẩn hóa thời gian về `Instant` và trạng thái về enum string; vì thế hai biểu diễn của E2 được nhận là duplicate theo **business event key + payload đã chuẩn hóa**.
- `buildStage` tạo `Decision` cho **từng delivery** và tính `Stats` bất biến bằng `Map.merge`, không dùng `double` cho VND.
- `verifyReady` đối chiếu **quyết định, nhóm, count/sum, source scope, rule version và checksum**. Nó từ chối R1 dù mọi nhóm hiện có đều có thể cộng chính xác.
- `PublishedCatalog.publish` chỉ chuyển con trỏ sau gate; `AtomicReference.compareAndSet` cho thấy **đúng một chuyển đổi nguyên tử trong cùng JVM**.
- `Stage`, `Snapshot` và `Manifest` giữ collection copy bất biến; reader đã pin `v1` không bị thay đổi khi `v2` publish.
- `ALREADY_PUBLISHED` được trả khi cùng version và logical content; writer có expected version lỗi thời bị từ chối.

### 7.4. Điều mã chưa chứng minh

1. **Không có durable staging hoặc database:** `HashMap`, `List`, `AtomicReference` là RAM. Một crash thật làm mất tất cả trạng thái demo; `AtomicReference` không thay thế CAS bền vững.
2. **Không có transaction đa hệ:** source offsets, output và published pointer nằm trong một chương trình; trong thực tế phải phối hợp transaction/idempotency/checkpoint.
3. **Audit và rejected chưa được ghi bền:** ví dụ có một record REJECTED; publication gate production phải xác nhận quarantine/audit tương ứng đã commit.
4. **Checksum là output-derived:** fingerprint giúp phát hiện khác biệt/tamper trong bản canonical đã tạo, **không là source checksum độc lập** và không thể tự chứng minh toàn bộ dữ liệu nguồn đúng.
5. **Reference được dựng trong RAM:** R1 và R2 chỉ minh họa hai mức hoàn chỉnh. Production cần metadata/snapshot hiệu lực và khả năng xác minh bản tham chiếu đã được chốt.
6. **Không thử tranh chấp thread thật:** `compareAndSet` có ý nghĩa atomic trong JVM, nhưng demo chạy các publisher tuần tự. Cần load test/concurrency test và cơ chế fencing khi triển khai metadata store thật.
7. **Chỉ có một loại output snapshot:** chưa mô phỏng snapshot chứa nhiều bảng/tenants, sliding windows, correction/retraction hoặc phần ghi chi tiết; những hệ đó cần thêm hợp đồng publish phù hợp.
8. **Không kiểm tra quyền đọc của downstream:** một bản dữ liệu staging có thể kiểm checksum được ở worker nhưng không đọc được với credential của reader. Production cần kiểm tra khả năng truy cập, schema và visibility.

## 8. Chọn phương án publish theo loại kho dữ liệu

Chủ đề không phụ thuộc một nhà cung cấp cụ thể. Cần xét **đơn vị atomically visible** mà hệ lưu trữ thực sự hỗ trợ.

### 8.1. SQL database có transaction

Với một bảng aggregate có thể cập nhật trong **một transaction**, có thể dùng:

```sql
-- Pseudocode khái niệm: các bảng, isolation và khóa phụ thuộc DBMS.
BEGIN;

-- Giai đoạn này chạy sau khi staging đã được kiểm tra.
-- Chèn một output version bất biến.
INSERT INTO revenue_snapshot (
    output_version, business_day, tenant_id,
    segment, event_count, amount_vnd
)
SELECT :new_version, business_day, tenant_id,
       segment, event_count, amount_vnd
FROM revenue_stage
WHERE run_id = :run_id AND attempt_id = :winning_attempt;

-- Chỉ đổi con trỏ khi phiên bản hiện hành đúng như mong đợi.
UPDATE published_report
SET current_version = :new_version
WHERE report_id = :report_id
  AND current_version = :expected_version;

-- Bắt buộc kiểm row count = 1; nếu 0 thì ROLLBACK.
COMMIT;
```

**Điều kiện an toàn** là DBMS cung cấp transaction/isolation phù hợp, write vào các bảng đúng transactional boundary, uniqueness/version constraints, và application kiểm tra **số row được update**. Nếu cập nhật con trỏ trên một database nhưng dữ liệu trên object store khác, **transaction SQL không làm object store trở thành một phần của transaction**.

Nếu muốn publish atomically nhiều bảng, có thể tạo `output_version` giống nhau cho tất cả và chỉ thay metadata pointer trong giao dịch. Reader lấy phiên bản đã publish rồi truy vấn mọi bảng với cùng `output_version`. Cần dọn phiên bản cũ sau khi chắc không còn reader sử dụng.

### 8.2. Object storage hoặc data lake

Một pattern thường gặp:

```text
staging/run-17/attempt-3/part-0000.parquet
staging/run-17/attempt-3/part-0001.parquet

snapshots/report-v2/part-0000.parquet
snapshots/report-v2/part-0001.parquet
snapshots/report-v2/manifest.json

metadata/current -> report-v2
```

Publisher:

1. Ghi toàn bộ parts dưới đường dẫn **không bị reader chính thức quét**.
2. Xác minh ETag/checksum/size/schema của từng part, bảo đảm tính sẵn sàng đọc.
3. Tạo manifest trỏ tới **đúng danh sách parts đã xác thực**.
4. Đảm bảo manifest đã sẵn sàng, rồi chuyển con trỏ metadata bằng **conditional update/transaction** nếu backend hỗ trợ.
5. Reader đọc con trỏ, lấy manifest và chỉ đọc parts được manifest liệt kê.

**Không mặc định object store có atomic rename của thư mục.** Copy nhiều file rồi cập nhật một file `current.txt` không có CAS có thể bị hai writer ghi đè. Một số table formats/data lake engines đã cung cấp giao thức snapshot/commit; khi dùng chúng, tuân thủ transaction protocol thay vì tự viết cơ chế publish sơ sài bên ngoài.

### 8.3. File đơn trên filesystem

Với **một file** chứa toàn bộ báo cáo (không cần đổi nhiều file/bảng):

```text
write report.tmp
flush + sync theo yêu cầu durability
validate report.tmp
atomic move report.tmp -> report-current.csv
sync directory/metadata khi filesystem/OS yêu cầu
```

`Files.move(..., ATOMIC_MOVE, ...)` trong Java là **yêu cầu** atomic move. Nếu filesystem không hỗ trợ, API có thể ném `AtomicMoveNotSupportedException`. Việc thay file có sẵn cùng với `REPLACE_EXISTING` còn phụ thuộc provider và semantics cụ thể; không tự suy ra “đổi mọi thứ atomically”. Cũng không suy ra độ bền sau mất điện chỉ từ thành công của `move`. Với nhiều file, dùng snapshot directory + manifest/pointer versioned.

### 8.4. Event streaming và output upsert

Nếu output là **luồng cập nhật liên tục**:

```text
window G at revision 1: count=2,sum=100
window G at revision 2: count=3,sum=150
window G at revision 3: count=2,sum=130
```

Không thể coi ba bản trên là ba khoản cộng độc lập. Output contract có thể dùng:

- **Versioned upsert** theo `(windowKey,revision)`, nơi reader dùng revision mới nhất đã được công bố.
- **Retract/add delta** với một changelog transaction/idempotency logic đủ để đọc đúng.
- **Periodic immutable snapshots** (ví dụ mỗi 5 phút) và con trỏ đến snapshot cuối đã hoàn tất.
- **Final-only window output** khi watermark/allowed lateness và chính sách kết thúc cho phép.

Nếu watermark chưa chốt, kết quả có thể phải là `PRELIMINARY`. Nếu lateness/correction xảy ra sau khi đã công bố `FINAL`, phải định nghĩa **phiên bản điều chỉnh hoặc backfill**; không sửa lặng lẽ một snapshot immutable mà không tăng output version.

## 9. Bốn cửa sổ lỗi quanh publication

Một quy trình publish tốt phải suy luận được điều gì xảy ra **ngay trước và sau mỗi mốc**, không chỉ trong happy path.

### 9.1. Crash khi đang ghi staging

```text
staging attempt-1:
    part-0000 DONE
    part-0001 HALF WRITTEN
    process CRASH
published/current = v1
```

Hành vi mong muốn:

- Reader vẫn thấy `v1`;
- `attempt-1` không có manifest `VALIDATED` và không thể được publish;
- Scheduler retry với attempt mới, hoặc tiếp tục theo giao thức partial checkpoint;
- Dọn phần tạm lỗi sau khi không còn task giữ quyền truy cập.

Không được lấy `part-0000` từ attempt mới và `part-0001` từ attempt cũ mà không xác minh chúng thuộc **cùng snapshot/rule/reference scope** và cùng kế hoạch commit.

### 9.2. Crash sau ghi đủ staging, trước validation

Staging có thể hoàn chỉnh nhưng chưa có bằng chứng validation. Lần chạy tiếp theo có thể **đọc lại staging rồi kiểm tra**, hoặc rebuild từ nguồn. Nó không được tự chuyển `current` chỉ vì đủ file và timestamps trông mới.

Nếu tất cả parts đã tồn tại nhưng **một object có checksum sai**, stage vẫn fail. Nếu source manifest yêu cầu `p1[0,6)` mà stage chỉ có `p1[0,5)`, stage cũng fail dù tổng cộng ra đúng con số mong đợi trong một vài trường hợp.

### 9.3. Crash sau validation, trước CAS

```text
staging v2 = VALIDATED
published/current = v1
process CRASH
```

Điều này **không làm reader thấy output chưa hoàn chỉnh**. Lần chạy sau có thể retry publish v2 nếu con trỏ vẫn là `v1` và dữ liệu v2 vẫn còn. Nếu đã có writer khác publish `v3`, phải đọc lại current và **không ghi đè v3 bằng v2**.

### 9.4. Timeout sau CAS thành công

```text
publisher CAS v1 -> v2: SUCCESS tại metadata store
response tới publisher: LOST
publisher nhìn thấy TIMEOUT
```

Không được kết luận “v2 chưa publish” chỉ vì client timeout. Hãy đọc lại con trỏ/commit token với semantics nhất quán của metadata store:

- Nếu current đã là v2 với **đúng manifest/content**, trả `ALREADY_PUBLISHED`;
- Nếu current còn v1 và CAS thật sự chưa commit, retry theo điều kiện version;
- Nếu current là v3, quyết định rằng v2 đã được supersede hay tranh chấp, không ghi đè mù;
- Nếu không thể xác minh status vì metadata service còn lỗi, giữ `UNKNOWN_COMMIT` và điều tra, không đẩy trực tiếp hàng loạt update không idempotent.

### 9.5. Reader đã giữ phiên bản cũ trong lúc publish

Một reader đọc `current=v1` ngay trước khi publisher chuyển sang v2. Điều đúng là reader **hoàn tất trên v1** nếu snapshot v1 còn được giữ và dữ liệu immutable; reader khác có thể đọc v2. Hệ thống không bắt buộc mọi người dùng đổi phiên bản đúng cùng một nanosecond, nhưng không được cho một reader ghép **nửa v1 nửa v2** khi hợp đồng yêu cầu snapshot consistency.

## 10. Retry, exactly-once effect và dọn dữ liệu cũ

### 10.1. “Ghi tạm lại” không đồng nghĩa “cộng lại”

Ví dụ partial của một nhóm:

```text
sourceSnapshot=payments-cutoff-A
partition=p0
offsets=[0,6)
group=(2026-11-29,T1,VIP)
partial=(count=2,sum=150)
```

Nếu lần thử ghi partial timeout rồi chạy lại:

- Với staging **upsert theo logical partial key**, attempt mới có thể thay thế attempt trước theo transaction/version phù hợp.
- Với append-only staging, manifest phải chọn **một committed attempt**, không cộng cả hai.
- Nếu bản sửa correction tạo partial mới, phải **đánh phiên bản khác** hoặc phát hiệu ứng rút/cộng theo hợp đồng.

**Chỉ nhãn `PUBLISHED` không đủ tạo exactly-once end-to-end.** Source có thể phát lại, state có thể bị khôi phục từ checkpoint cũ và sink có thể đã áp một delta trước crash. Phải bảo đảm **business effect identity và source–state–sink commit** ở các ranh giới liên quan.

### 10.2. Atomic visibility và completeness có thể tách rời

Một pipeline dùng transaction tuyệt đối đúng có thể publish **một snapshot thiếu E6** nếu không kiểm pending. Ngược lại, một pipeline đối soát đầy đủ 930 VND có thể để người dùng đọc **bản lai** trong lúc ghi nhiều bảng nếu không có atomic visibility.

Do đó cần **cả hai**:

```text
validatedCompleteness AND atomicPublication
```

Nếu hệ yêu cầu khôi phục qua crash:

```text
validatedCompleteness
  AND durableStaging
  AND versionedIdempotentPublish
  AND coordinatedProgress
```

### 10.3. Garbage collection không được phá reader

Sau khi publish v2, có thể muốn xóa v1 và staging cũ. Nhưng reader đang dùng v1 có thể vẫn đang quét file v1; một retry v2 cũng có thể cần tham chiếu phần staging chưa dọn.

Quy tắc GC:

- Giữ ít nhất số phiên bản theo retention/rollback SLA;
- Ghi nhận hoặc ước lượng **reader leases/snapshot pin** trước khi xóa;
- Chỉ xóa **unreferenced objects** sau grace period và khi không có recovery cần dùng;
- Nếu v2 fail QA sau công bố và cần rollback, v1 phải còn tồn tại và metadata rollback phải có version/epoch thích hợp;
- Xóa failed attempts không làm mất audit/quarantine/manifest bắt buộc;
- Không dựa chỉ vào file mtime để kết luận object không được sử dụng.

Trên object store có lifecycle policies, cấu hình retention phải tương thích với **snapshot history, long-running reads, backfill và checkpoint**, không chỉ với tuổi của prefix staging.

## 11. Batch, streaming và xử lý phân tán: “hoàn tất” có nghĩa khác nhau

### 11.1. Batch hữu hạn

Batch có source snapshot hoặc tập file đầu vào được chốt:

```text
INPUT snapshot S
  -> chunk/partition tasks
  -> partial staging
  -> merge groups
  -> verify coverage + totals
  -> immutable manifest
  -> publish outputVersion V
```

Đối với batch, gate có thể đợi **mọi chunk** hoàn thành. Nếu một chunk thất bại không sửa được, hợp đồng phải quyết định **BLOCKED**, **REJECTED với audit**, hoặc một output `PARTIAL` được gắn nhãn khác; không biến `FAILED_CHUNK` thành “xử lý xong” chỉ vì muốn đạt deadline.

Với file lớn vượt RAM, chunk có thể được stream, external sort, spill và merge từng phần. Publication không đòi giữ toàn bộ dữ liệu trong Java `List` như ví dụ, nhưng đòi có **manifest đầy đủ của tất cả parts đã commit**.

### 11.2. Streaming liên tục

Stream không có một “lúc nguồn hết dữ liệu” duy nhất. Vì vậy **đơn vị publish** thường là:

- Một snapshot tại vector offset/checkpoint;
- Một micro-batch có phạm vi nguồn rõ;
- Một event-time window với watermark và allowed lateness;
- Một materialized view version tại mốc commit;
- Một tenant/group cụ thể với tiêu chí completeness công bố.

```text
current v10: offsets p0=500,p1=800
candidate v11: offsets p0=620,p1=920

Gate kiểm source coverage [500,620), [800,920)
và state/output lineage tương ứng.
```

Nếu một partition đang chậm và chưa đạt cutoff, không được dùng offset lớn nhất của partition khác thay thế. Nếu event time window có watermark chưa tiến đủ do partition idle hoặc backlog, **điều kiện chốt cửa sổ** chưa đạt, dù batch processor đã hoàn tất.

Khi output window được sửa do event muộn, cần versioned upsert/retraction và cơ chế công bố correction:

```text
window v1: PRELIMINARY sum=870
window v2: FINAL theo watermark sum=930
window v3: CORRECTED sau backfill sum=950
```

Các số chỉ minh họa trạng thái khác nhau. Không tự hứa một `FINAL` không bao giờ đổi nếu hợp đồng cho phép late correction; phải định nghĩa **version và cách người đọc nhận biết**.

### 11.3. Phân tán qua nhiều worker

Một job có 10 worker, mỗi worker tạo nhiều files/partitions. Publisher không thể chỉ hỏi “worker 1..10 có thoát process không?”:

- Worker hoàn tất xử lý nhưng partial **chưa commit**;
- Có hai attempts cùng partition và một attempt đã bị hủy;
- Worker báo DONE nhưng còn event **PENDING** chờ dimension;
- Một partition source bị bỏ qua do owner rebalance;
- Checkpoint/source progress chưa nhất quán với sink;
- Manifest đang trỏ đến file bị xóa hoặc quyền đọc chưa được cấp.

Cần có **coordinator/catalog** dựa trên trạng thái task attempts được commit và source coverage, không chỉ `Future.isDone()` hay exit code của worker. Sau rescale, dùng `partitionerVersion`, owner epochs/fencing và source offset vector để quyết định kết quả thuộc cùng một run.

### 11.4. Tối ưu partial aggregation nhưng vẫn phải chốt đúng

Giả sử một triệu sự kiện PAID được phân 100 partitions, mỗi partition xuất partial `(GroupKey,count,sum)`:

```text
partition p0 -> (T1/VIP,count=200,sum=10000)
partition p1 -> (T1/VIP,count=150,sum=8000)
...
merge cuối -> (T1/VIP,count=350,sum=18000) cho hai partial trên
```

Tính kết hợp của `count/sum` cho phép merge không phụ thuộc thứ tự, nếu **mỗi logical partial xuất hiện đúng một lần**. Nhưng cần biết **đã nhận đủ 100 partitions** và mọi source offset trong scope, không chỉ cộng những partial đến trước.

Với `average` giữ `(sum,count)`; với distinct đừng cộng local distinct count; với state có correction rút giá trị cũ, phải giữ đủ identity để phát delta hoặc rebuild snapshot. Giảm shuffle **không loại bỏ publication gate**.

## 12. Backpressure, retry và việc giữ stage đang bị chặn

Một stage bị chặn vì thiếu dữ liệu tham chiếu **không được biến thành lý do giữ vô hạn futures, buffers và hàng triệu records trong heap**. Khi tốc độ nguồn nhanh hơn tốc độ tạo snapshot hợp lệ, backlog phải được quản lý:

```text
sourceOfferedRate = 12.000 event/s
validatedPublishRateEquivalent = 8.000 event/s

backlogGrowth ≈ 4.000 event/s
after 60 seconds ≈ 240.000 event chưa công bố
```

Đây là **khối lượng công việc end-to-end chưa được công bố**, không nhất thiết cùng nằm trong một queue. Nếu dùng broker/durable log, backlog có thể lưu ở nguồn; nếu dùng storage staging, phải dự phòng dung lượng và thời hạn retention. Chỉ tăng `-Xmx`, thread count hoặc số staged files **không tăng năng lực sink**.

### 12.1. Phân biệt hai đường retry

| Đường retry | Ví dụ | Chính sách |
| --- | --- | --- |
| **Retry tính toán/staging** | Worker crash khi tạo part thứ 3 | Attempt mới, cùng source snapshot/rule, chỉ chọn committed partial |
| **Retry phụ thuộc dữ liệu** | Dimension C99 chưa đến | PENDING, chờ reference snapshot/version phù hợp |
| **Retry validation** | Storage trả lỗi đọc một part | Backoff theo lỗi hạ tầng; checksum fail thực thì rebuild part |
| **Retry publish CAS** | Metadata timeout sau khi v2 đã được commit | Đọc current, kiểm same manifest rồi trả ALREADY_PUBLISHED |
| **Tranh chấp phiên bản** | v3 đã publish khi writer cũ muốn v2 | Không retry ghi đè mù; đọc lại và reconcile |
| **Retry downstream notification** | Gửi email “v2 published” thất bại | Outbox/idempotency; không tự publish lại dữ liệu |

Một stage thiếu offset vì source chưa cấp tới cutoff là **WAITING_FOR_SOURCE**, không phải `checksum invalid`. Một stage có amount âm đã bị cách ly bền có thể vẫn được công bố theo chính sách `REJECTED` được ghi rõ; một stage có `PENDING` có thể bị chặn hoặc phát bản `PRELIMINARY` theo hợp đồng. **Không dùng một quy tắc “retry mọi Exception”** cho cả ba tình huống.

### 12.2. Chặn nguồn khi không còn khả năng stage

Hạn mức nên theo dõi:

- `maxStagedVersions`, `maxStagedBytes`;
- `maxConcurrentRuns`, `maxAttemptsPerPartition`;
- `maxUncommittedPartialBytes`, `maxPendingReferences`;
- `maxInFlightWriteRequests` và `maxQueuedTaskBytes`;
- `oldestUnpublishedAge` và `sourceRetentionRemaining`;
- `publishCASConflictRate`, `pendingWindowCount`.

Nếu vượt hạn mức, cần giảm poll/admission, giữ event ở broker/durable inbox hoặc từ chối có retry theo hợp đồng. **Không trả ACK “đã công bố” cho dữ liệu mới chỉ nằm trong staging**, và không đánh dấu source progress như đã phục vụ nếu còn thiếu hiệu ứng bắt buộc.

### 12.3. Stage có thể bị hủy mà không mất dữ liệu gốc

Nếu một run có lỗi quy tắc nghiêm trọng:

```text
STAGED run-A -> VALIDATION_FAILED
run-A -> ABORTED (không publish)
current vẫn v1
fix ruleVersion -> run-B từ cùng source snapshot
run-B -> VALIDATED -> PUBLISHED v2
```

Điều kiện để làm được là **nguồn vẫn còn có thể replay và source scope được chốt**, hoặc staging/raw snapshot được lưu đủ bền. Không được dọn cả nguồn gốc trước khi bản hợp lệ được công bố nếu quy định nghiệp vụ yêu cầu khả năng tái tính.

## 13. Quan sát tiến độ và tách metric “đã tính” khỏi “đã công bố”

Không nên gọi `processed_records_total` là “tổng giao dịch đã phục vụ” khi snapshot chưa publish.

| Metric | Ý nghĩa | Khi nào cần cảnh báo? |
| --- | --- | --- |
| `staging_runs_by_status` | Số run STAGED/VALIDATED/BLOCKED/ABORTED | BLOCKED tăng hoặc không được dọn |
| `staged_bytes/part_count` | Tài nguyên lưu tạm | Sắp chạm quota/disk |
| `stage_oldest_age` | Stage lâu nhất chưa xử lý xong | Pending lâu hơn SLA |
| `source_coverage_missing_offsets` | Thiếu source positions trong cutoff | Không được publish FINAL |
| `source_partition_completion_ratio` | Phần trăm partition đã được chốt đúng scope | Nhiều partition còn thiếu |
| `pending_reference_count` | Bản chờ join/reference | Có thể thiếu doanh thu |
| `rejected_durable_count` | Bản lỗi đã được cách ly bền | Audit failure làm gate sai |
| `group_count_sum_diff` | Sai khác theo từng GroupKey | Lỗi nhân partial/join/rounding |
| `manifest_checksum_failures` | Staging không khớp manifest | Corruption hoặc noncanonical format |
| `validated_to_published_lag` | Đã pass QA nhưng chưa CAS xong | Metadata service chậm/tranh chấp |
| `publish_attempts/conflicts` | Retry và CAS stale | Nhiều concurrent writers |
| `published_version` | Version hiện tại độc giả có thể thấy | Không tăng lâu dù source đã tiến |
| `published_source_cutoff` | Offset vector của snapshot chính thức | Độ trễ công bố so với nguồn |
| `reader_snapshot_age` | Reader đang giữ phiên bản cũ bao lâu | GC quá sớm hoặc UI stale |
| `orphan_staging_bytes` | Part không còn attempt/manifest tham chiếu | Dọn rác an toàn |
| `rollback_count` | Bao nhiêu lần phải quay lại version cũ | Cần điều tra contract/QA |

### 13.1. Phân biệt ba độ trễ

```text
eventTime  -> source ingestion
source ingestion -> validated stage
validated stage -> published pointer
published pointer -> reader observed
```

Một pipeline có thể xử lý rất nhanh nhưng bị chặn nhiều giờ vì reference chậm. Ngược lại, đã publish v2 nhưng client cache vẫn cho thấy v1. Đo **end-to-end freshness** và vị trí tắc nghẽn thay vì chỉ nhìn `CPU%` hoặc tốc độ parse.

### 13.2. Dashboard nên hiển thị rõ version và completeness

Đối với một bảng số liệu quan trọng, giao diện hoặc API có thể cung cấp:

```text
reportVersion = revenue-v2
sourceCutoff = {p0:6,p1:6}
referenceSnapshot = R2
ruleVersion = revenue-v1
publishedAt = timestamp đã xác nhận bởi catalog
completeness = FINAL_AT_CUTOFF
amountVnd = 930
pending = 0
```

**FINAL_AT_CUTOFF không có nghĩa “đã có mọi giao dịch trên đời”**. Nó chỉ có nghĩa kết quả hoàn tất theo **phạm vi nguồn, rule, reference và chính sách lateness/correction đã công bố**. Nếu cần backfill sau cutoff, phải phát một phiên bản mới hoặc một correction có lineage.

## 14. Ma trận tiêm lỗi để kiểm chứng publication

| Kịch bản | Kết quả mong đợi | Điều cần kiểm |
| --- | --- | --- |
| Stage mới chỉ ghi 2/3 parts | Không publish | Reader vẫn thấy v1 |
| Part checksum không khớp | Validation failed | Không đưa part lỗi vào manifest |
| Thiếu `p1#2` nhưng max offset vẫn là 5 | Coverage failed | Không đánh dấu source scope hoàn tất |
| Một event đang PENDING reference | Gate blocked | Không công bố FINAL |
| Quarantine của record lỗi chưa commit | Gate blocked/pending | Không chốt decision REJECTED như hoàn tất |
| Hai delivery trùng logical event | Chỉ một contribution | Dedup trong scope, unique effect key |
| Join dimension một–nhiều ngoài hợp đồng | Cardinality violation | Không nhân doanh thu |
| Group count đúng nhưng sum sai | Validation failed | So count và sum từng GroupKey |
| Tổng toàn cục khớp nhưng hai nhóm lệch bù nhau | Validation failed | So union GroupKey, count/sum |
| Crash giữa ghi staging | v1 tiếp tục phục vụ | Stage mới không có manifest validated |
| Crash sau validate trước CAS | Có thể retry CAS v2 | Không có output partial |
| Timeout sau CAS success | Retry trả ALREADY_PUBLISHED | Same manifest, không tạo v3 giả |
| Hai publisher cùng dựa trên v1 | Chỉ một CAS thắng | Writer thua nhận conflict/stale |
| Same outputVersion, khác checksum | VERSION_CONTENT_CONFLICT | Không ghi đè snapshot bất biến |
| Reader pin v1 ngay trước publish v2 | Reader kết thúc toàn v1 | Không mất object v1 trong lúc đọc |
| Sink staging hết dung lượng | Backpressure/retry có kiểm soát | Không mất source, không OOM |
| Publish version mới nhưng quyền đọc thiếu | Gate fail hoặc rollback theo policy | Reader có thể đọc mọi parts |
| Worker rescale trong lúc stage | Chọn winning attempts theo epoch | Không merge partial bị fence |
| Event đến muộn sau window publish | Phiên bản correction/upsert | Event time và window membership đúng |
| GC dọn staging/v1 | Không xóa phiên bản còn reader pin | Snapshot retention/lease đúng |
| Đổi ruleVersion rồi rebuild cùng source | Version output/manifest mới | Không trộn hai định nghĩa metric |

### 14.1. Kiểm tra cụ thể trên Java demo

Làm các thay đổi sau khi thực hành, mỗi lần **khôi phục mã gốc** trước khi chạy biến thể mới:

1. Bỏ `p1#2` khỏi `List<Raw>` nhưng vẫn giữ `expectedNext={"p0":6,"p1":6}`. `orderedAndCovered` phải từ chối vì gap hoặc thiếu coverage.
2. Không thêm C99 vào R2, để `complete=false`. Cả hai lần stage đều không được publish.
3. Đặt C99 vào R2 nhưng sửa segment thành `NEW`. Tổng toàn cục vẫn có thể là 930 VND, nhưng **GroupKey và checksum/manifest phải thay đổi**. Đây là một computation khác, không được sửa ngầm v2 đã publish.
4. Thêm một delivery E2 trùng logical event vào snapshot và điều chỉnh cutoff tương ứng. Nếu dedup đúng, tổng vẫn 930 VND, còn `duplicateCount` tăng.
5. Dùng `attemptId` khác nhưng cùng version/data cho một retry sau publish. Kết quả phải là `ALREADY_PUBLISHED`, không phải thêm dòng doanh thu.
6. Thử writer cũ công bố v3 với `expectedCurrentVersion=v1` sau khi v2 đã thành current. Phải bị từ chối và con trỏ không đổi.

### 14.2. Không dựa vào test happy path để tuyên bố atomic

Một thử nghiệm chỉ chứng minh “đủ 12 record và sum 930” **không cho biết** reader có thể thấy bản nửa vời khi writer crash hay không. Cần thử:

- Pause writer ở từng mốc giữa staging, validation, CAS;
- Đọc đồng thời nhiều truy vấn và kiểm cùng snapshot token;
- Tắt worker giữa CAS và nhận response;
- Thử concurrent publishers, retry/out-of-order delivery;
- Mô phỏng GC trong khi reader cũ chưa giải phóng snapshot;
- Khôi phục sau mất nguồn tham chiếu hoặc metadata store không khả dụng.

**Một snapshot immutable + CAS pointer** là mô hình tốt, nhưng guarantee thật phụ thuộc khả năng atomically và durably cập nhật pointer của hệ thống đích, cùng tính nhất quán khi đọc manifest/parts.

## 15. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Ghi trực tiếp đè file/bảng current | Reader thấy dữ liệu nửa chừng | Staging + immutable output version + atomic pointer |
| Coi stage DONE là đã publish | Dashboard thấy partial | State STAGED/VALIDATED/PUBLISHED riêng |
| Chỉ kiểm đủ file, không kiểm offset | Một source partition có thể thiếu | Manifest source coverage theo partition |
| Chỉ so sum toàn cục | Hai nhóm sai bù trừ | So union GroupKey, count/sum |
| Pending reference vẫn publish FINAL | Thiếu event hợp lệ | Block hoặc publish PRELIMINARY có hợp đồng |
| Đếm mọi REJECTED như đã hoàn tất dù audit fail | Mất dấu vết bản lỗi | Durable quarantine trước gate |
| Bỏ qua version tham chiếu | Cùng event được phân nhóm khác nhau | Pin reference snapshot/version |
| Cộng partial từ hai attempts | Double count | Logical partial ID + winning commit |
| Dùng ETag/checksum như bằng chứng nghiệp vụ | Hash của dữ liệu sai vẫn hợp lệ | Kết hợp coverage/metric/checksum |
| Đổi tên nhiều file và coi cả bộ atomic | Reader có thể thấy file cũ/mới lẫn | Manifest + pointer có giao thức |
| Dùng CAS JVM như durable CAS | Crash mất con trỏ RAM | Metadata store transaction/conditional write |
| CAS không kiểm expected version | Writer cũ đè phiên bản mới | Compare-version/fencing |
| Timeout publish liền tạo version khác | Lịch sử publish mâu thuẫn | Đọc lại current và manifest identity |
| Reader resolve `current` ở mỗi subquery | Giao diện trộn nhiều snapshot | Pin snapshot token từ đầu |
| Xóa v1 ngay sau khi v2 publish | Reader đang đọc v1 bị lỗi | Retention/snapshot lease |
| Dùng processing time thay event time khi retry | Event vào sai window | Giữ event time, allowed lateness |
| Chỉ tăng thread khi sink publish chậm | Backlog/staging càng tăng | Backpressure và đo bottleneck |
| Bỏ thông tin PRELIMINARY/FINAL/CORRECTED | Người dùng tưởng snapshot vĩnh viễn | Versioned status/correction |

## 16. Bài tập vận dụng

**Bài 1 — Vì sao phải staging?** Snapshot doanh thu hiện tại `v1` có các nhóm T1/VIP=300, T1/NEW=400, T2/TRIAL=200. Snapshot `v2` dự kiến là 500, 250 và 450. Writer vừa cập nhật T1/VIP thì reader đọc kết quả. Reader có thể thấy tổng bao nhiêu và vì sao tổng đó không thuộc snapshot hoàn chỉnh nào? Đề xuất giải pháp phù hợp.

**Bài 2 — Khác nhau giữa ghi bền và công bố.** Một file `staging/report-v2.parquet` đã được ghi bền và có SHA-256 đúng. Có thể ngay lập tức đổi con trỏ `current` sang v2 không? Cần những bằng chứng nào khác nếu báo cáo được tính từ hai partition?

**Bài 3 — Source coverage.** Manifest yêu cầu p0 offsets `[0,6)` và p1 `[0,6)`. Staging nhận đủ p0, nhưng ở p1 có các offset 0,1,3,4,5 (thiếu 2). `maxOffset` vẫn bằng 5. Có thể công bố không? Hãy nêu phương pháp phát hiện gap.

**Bài 4 — Đối soát bản còn pending.** Dựa trên Java demo, R1 có bao nhiêu INCLUDED, EXCLUDED, DUPLICATE, REJECTED, PENDING và tổng tiền? Tại sao sáu nhóm đều có mặt mà stage vẫn bị chặn?

**Bài 5 — Bổ sung reference.** Sau khi có customer T1/C99=VIP trong R2, nhóm nào thay đổi, count và sum của nhóm đó thay đổi thế nào? Tổng báo cáo tăng bao nhiêu? Vì sao phải giữ nguyên source snapshot khi so R1 và R2?

**Bài 6 — Commit pointer nguyên tử.** Hai publisher A và B cùng đọc `current=v1`; A đề xuất `v2`, B đề xuất `v3`. Nếu A CAS thành công, B phải nhận trạng thái gì khi dùng `expected=v1`? Vì sao không cho B ghi đè mù?

**Bài 7 — Timeout sau publish.** Publisher đã CAS v1→v2 thành công nhưng mất phản hồi. Khi retry, current là v2 và manifest v2 khớp candidate. Kết quả đúng là gì? Nếu cùng tên v2 nhưng checksum khác thì sao?

**Bài 8 — Reader pin snapshot.** Reader A lấy con trỏ v1 trước publish; reader B lấy v2 sau publish. Có cần buộc A đổi sang v2 ngay không? Những điều kiện nào giúp A đọc tiếp toàn v1 an toàn?

**Bài 9 — Partial retry.** Partition p0 tạo partial nhóm G `(count=3,sum=200)` trong attempt-1; request timeout, attempt-2 tạo cùng partial. Nếu merge cả hai, count/sum sai ra sao? Cần khóa và commit status nào?

**Bài 10 — SQL publication.** Một bảng snapshot mới được insert trong transaction, rồi câu lệnh `UPDATE published_report ... WHERE current_version=:expected` trả về 0 row. Transaction nên làm gì? Điều gì cần xác minh trước khi thử lại?

**Bài 11 — Object store.** Một report gồm 100 file Parquet. Vì sao rename lần lượt 100 file không đủ bảo đảm reader nhìn thấy một snapshot nguyên tử? Hãy mô tả cách dùng immutable parts, manifest và conditional update pointer.

**Bài 12 — File đơn.** Java `Files.move(source,target,ATOMIC_MOVE)` ném `AtomicMoveNotSupportedException`. Có thể âm thầm thực hiện copy rồi xóa và tuyên bố “atomic publish” không? Ngoài atomic visibility còn cần yếu tố nào để chống mất dữ liệu sau crash?

**Bài 13 — Window chồng lấn.** Sự kiện lúc 10:07 thuộc sliding windows 10 phút trượt 5 phút. Nó đến sau khi một window đã phát preliminary. Event thuộc những window nào theo event time? Làm sao công bố correction mà không cộng nhầm vào cả các window khác?

**Bài 14 — Crash injection.** Hãy lựa chọn ít nhất năm điểm crash quanh staging/validation/CAS/reader. Với mỗi điểm, mô tả phiên bản reader phải thấy và cách retry/khôi phục an toàn.

**Bài 15 — Quarantine.** Một event có `amount=-10` được parser quyết định REJECTED, nhưng ghi audit/quarantine trả 503. Có được coi event đã xử lý hoàn tất và công bố snapshot FINAL không? Điều gì phải được giữ và retry?

**Bài 16 — Backpressure.** Nguồn phát 12.000 event/s trong khi hệ chỉ có thể tạo/công bố kết quả tương đương 8.000 event/s. Sau 60 giây backlog tăng xấp xỉ bao nhiêu? Nó bắt buộc phải nằm trong một queue RAM không? Đề xuất ba giới hạn tài nguyên.

**Bài 17 — Garbage collection.** Sau khi publish v2, có một dashboard vẫn pin v1 trong 30 phút. Nếu xóa ngay toàn bộ file v1, lỗi nào có thể xảy ra? Thiết kế retention/lease thế nào?

**Bài 18 — Đổi bộ quy tắc.** Cùng source snapshot, ruleVersion v1 tính doanh thu theo PAID, ruleVersion v2 đổi công thức phí. Có nên dùng lại outputVersion v2 đã publish và ghi đè manifest không? Nên xác định version/lineage thế nào?

**Bài 19 — Phân biệt COMPLETE và FINAL.** Một job streaming xử lý đủ offsets đã chốt nhưng watermark chưa đủ để đóng cửa sổ 10:00–10:10, trong khi có khả năng event-time late data. Có thể nói “tính toán tới offset đã hoàn tất” không? Có nên gọi window là FINAL chưa? Vì sao?

**Bài 20 — Full reconciliation.** Sau khi ref R2 đầy đủ, tổng theo nhóm đúng là 930 VND, nhưng một pipeline thử nghiệm tạo hai nhóm lệch +100/-100 so với bản chuẩn. Vì sao kiểm tổng 930 vẫn PASS giả? Hãy viết bất biến kiểm từng nhóm và những metadata cần cùng cutoff.

### 16.1. Gợi ý tự đối chiếu

1. Reader có thể thấy `500+400+200=1.100` VND, không bằng v1=900 hay v2=1.200; dùng immutable snapshot và publish pointer sau validation.
2. **Chưa đủ**: còn phải xác nhận source coverage p0/p1, mọi pending, rule/reference, count/sum, uniqueness, checksum tất cả parts và khả năng đọc.
3. **Không**; phải kiểm tập offset hoặc nextOffset liên tục từng partition, không chỉ `maxOffset`.
4. R1 có `8 INCLUDED, 1 EXCLUDED, 1 DUPLICATE, 1 REJECTED, 1 PENDING`, tổng **870 VND**; thiếu C99 nên chưa đầy đủ.
5. Nhóm `2026-11-29/T1/VIP` từ `count=2,sum=150` thành `count=3,sum=210`, tăng **60 VND**; cùng scope nguồn mới so được effect của reference.
6. B phải nhận `STALE_EXPECTED_VERSION` hoặc conflict tương đương, rồi đọc lại current. Ghi đè mù có thể lùi/bỏ output được công bố trước.
7. `ALREADY_PUBLISHED` nếu cùng version và content; nếu checksum/content khác thì `VERSION_CONTENT_CONFLICT`, không ghi đè.
8. A có thể hoàn tất toàn v1; giữ file v1 immutable, reader snapshot pin/lease và metadata nhất quán đến khi A đọc xong.
9. Nếu tính hai lần thành `count=6,sum=400` thay vì `3,200`; chỉ một committed attempt trên logical partial ID được đưa vào manifest.
10. **ROLLBACK** hoặc không commit giao dịch theo protocol; đọc lại current, xác định stale/timeout/ownership trước retry.
11. Rename từng file để lại các trạng thái trung gian; dùng 100 immutable parts đã verify, một manifest liệt kê đủ, sau đó chỉ CAS pointer.
12. **Không** thể tuyên bố atomic; cần fail/giải pháp khác, và kiểm tra flush/fsync/transaction durability theo filesystem/provider.
13. Các cửa sổ `[10:00,10:10)` và `[10:05,10:15)`; dùng event-time membership và versioned correction/upsert/retraction.
14. Reader chỉ thấy snapshot đã publish cuối cùng; trước CAS là v1, sau CAS thành công là v2; timeout sau CAS cần tra lại current/manifest, reader pin v1 phải được bảo vệ.
15. **Không**; quyết định chưa được lưu bền, phải retry/quarantine hoặc giữ raw/source uncommitted; không coi lỗi storage là lỗi dữ liệu.
16. Backlog tăng khoảng **240.000 event**; có thể ở broker/durable inbox thay vì RAM; giới hạn bytes, in-flight runs, attempts và staging retention.
17. Reader A có thể lỗi file-not-found/không đủ parts; giữ version theo leases/grace period, rollback SLA và chỉ GC unreferenced data.
18. Không sửa immutable published v2; dùng computation/output version mới gắn `ruleVersion` và scope, công bố qua CAS có đối soát.
19. Có thể nói source offset snapshot hoàn tất, **không tự coi window FINAL** nếu watermark/lateness chưa đạt; hai tiêu chí riêng.
20. So **union GroupKey**, `count` và `BigDecimal sum` từng nhóm; chốt source snapshot/offset vector, reference snapshot, schema/rule, timezone/window config, output version.

## 17. Checklist trước khi bật publication pipeline

| Câu hỏi | Yêu cầu trước khi vận hành |
| --- | --- |
| **Đơn vị output** | Rõ snapshot/day/tenant/window và thứ gì phải nhất quán cùng nhau |
| **Source scope** | Source snapshot/offset vector, quy tắc coverage và không có gap |
| **Business identity** | Dedup/revision/correction theo khóa ổn định |
| **Quy tắc xử lý** | Schema, timezone, grouping, rounding và ruleVersion đã chốt |
| **Reference** | Join snapshot/version đã chốt; không coi 503 là unknown key |
| **Kết quả lỗi** | REJECTED có durable audit; PENDING không bị bỏ âm thầm |
| **Staging** | Không được reader chính thức quét; attempt/version riêng, size bounded |
| **Partial tasks** | Chỉ một committed attempt của mỗi logical partial |
| **Validation** | Per-group count/sum, scope coverage, checksum và khả năng đọc |
| **Publication** | CAS/transaction/fencing ở metadata store đúng khả năng |
| **Idempotency** | Retry publish cùng version/content không tạo phiên bản giả |
| **Reader** | Pin một snapshot/version cho toàn bộ truy vấn cần nhất quán |
| **Khôi phục** | Có cách xử lý crash trước/sau CAS, timeout không rõ commit |
| **Streaming/window** | Watermark, lateness, preliminary/final/corrected được định nghĩa |
| **Backpressure** | Giới hạn staging bytes, in-flight, attempts, pending age |
| **Retention/GC** | Không xóa version còn reader, rollback hoặc backfill cần |
| **Giám sát** | Published version, source cutoff, unpublished lag, validation errors |
| **Test** | Failure injection, concurrent publishers, replay, rebuild golden dataset |

### Ghi nhớ

- **Staging là nơi tạo và kiểm tra kết quả, publication là mốc làm cho kết quả có thể được đọc như phiên bản chính thức.** Đừng cho dashboard đọc trực tiếp những phần đang được ghi.
- **Kiểm tra hoàn tất cần cả coverage và correctness:** đủ partition/offset, không bỏ qua PENDING, rule/reference nhất quán, audit lỗi đủ bền, count/sum từng nhóm đúng, manifest/checksum khớp. Có đủ file hoặc đúng một tổng tiền là chưa đủ.
- **Công bố nguyên tử bằng versioned pointer/transaction có điều kiện** giúp reader chỉ thấy snapshot cũ hoặc mới, không thấy bản lai. CAS trong một JVM chỉ là minh họa; trong sản xuất cần metadata store và giao thức bền vững tương ứng.
- **Retry, timeout và concurrent writers** phải có identity ổn định, winning attempt, CAS/fencing và idempotency. Stage đã VALIDATED có thể retry publish; không cho writer cũ ghi đè bản mới.
- Trong **batch, streaming và hệ phân tán**, khái niệm hoàn tất phụ thuộc source cutoff, state, event-time windows và chính sách correction. Reader phải pin version; staging và snapshots cũ được dọn **chỉ sau khi không còn được tham chiếu an toàn**.
- **Bài toán kết thúc không phải “đã viết bao nhiêu row?” mà là “phiên bản nào đã được xác nhận đủ, đúng, bền và đang được độc giả sử dụng?”** Một pipeline tốt luôn phân biệt `STAGED`, `VALIDATED`, `PUBLISHED`, `PRELIMINARY` và `CORRECTED`.
