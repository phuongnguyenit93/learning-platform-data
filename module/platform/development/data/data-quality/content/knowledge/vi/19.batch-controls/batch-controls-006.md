# Kiểm soát nạp tăng dần và ranh giới giữa các lần nạp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa **full load**, **incremental load**, **change data capture (CDC)**, **snapshot**, **event time**, **ingestion time** và **commit-order cursor**.
2. Thiết kế đúng **ranh giới của hai lần nạp liên tiếp** bằng khoảng không chồng lấn; phân biệt cửa sổ thời gian dạng nửa mở `[start,end)` với cursor dạng `(lower,upper]`.
3. Nhận biết các nguy cơ ở biên: thiếu hàng có timestamp bằng watermark, nạp trùng hàng biên, timestamp trùng, transaction commit đến sau, clock skew, backdated updates và thay đổi dữ liệu nguồn khi đang đọc.
4. Lựa chọn **watermark đáng tin**: CDC offset/LSN có thứ tự commit, vector offset theo partition hoặc **composite keyset** phù hợp; giải thích vì sao `MAX(updated_at)` không luôn đủ.
5. Thiết kế vòng đời batch **PLANNED → RUNNING → VALIDATED → COMMITTED/HOLD/FAILED**, bảo đảm checkpoint chỉ tiến sau khi kết quả, số liệu kiểm tra và exception ledger được ghi bền vững.
6. Đối soát **source manifest, số hàng đã đọc, số áp dụng, số quarantine, bản cập nhật, bản xóa, target cuối**, và phân biệt **checkpoint ingestion** với **quyền công bố**.
7. Xử lý **retry, overlapping windows, late events, tombstones, backfill, replay, corrections, source outages** có provenance và tính idempotent.
8. Thực hành trên 12 thay đổi nguồn qua **hai batch (100,106] và (106,112]**; dùng PostgreSQL để ghi checkpoint, audit, quarantine và tạo target có trạng thái cuối.
9. Viết mô phỏng tương đương bằng **Java 17**, kiểm tra revision, không dùng floating point cho tiền VND, bảo toàn log và thử lại một batch mà không tạo side effect mới.
10. Thiết kế golden tests, SLI/SLO, dashboard và runbook để kiểm soát đủ sáu chiều **DATA_QUALITY**: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.

## 1. Vấn đề: nạp thành công chưa chứng minh nạp đủ và đúng

Một pipeline nạp tăng dần thường làm điều tưởng chừng đơn giản:

~~~sql
SELECT *
FROM source_orders
WHERE updated_at > :last_loaded_time;
~~~

Sau đó ghi các hàng vào target và cập nhật `last_loaded_time`. Nhưng cách làm này có thể:

- **Bỏ sót** một giao dịch có cùng `updated_at` với watermark nhưng chưa được đọc ở batch trước.
- **Nạp lặp** bản ghi đúng tại biên khi thay `>` thành `>=` mà không có cơ chế idempotency.
- Bỏ mất **xóa dữ liệu** nếu nguồn chỉ trả các hàng còn tồn tại.
- Không phát hiện update được ghi ngược thời gian `updated_at`.
- Mất thay đổi khi transaction nguồn bắt đầu sớm nhưng commit sau khi watermark đã vượt qua nó.
- Tính KPI sai nếu chạy lại cùng batch tạo bản ghi doanh thu mới hoặc ghi lịch sử duplicate.
- Cho checkpoint tiến dù một phần batch đã lỗi, để lần sau **không bao giờ quay lại phần bị thiếu**.
- Tuyên bố “100% thành công” vì target không lỗi SQL, trong khi nguồn còn các bản **quarantine chưa được xử lý**.

**Kiểm soát theo lô** là việc thiết kế **hợp đồng phạm vi, số liệu đối soát, tính toàn vẹn checkpoint, rule quality và quyết định công bố** chứ không chỉ viết điều kiện `WHERE`.

### 1.1. Liên hệ sáu chiều chất lượng

| Chiều DATA_QUALITY | Rủi ro ở ranh giới tăng dần | Kiểm soát quan trọng |
|---|---|---|
| **Completeness** | Mất record giữa hai watermark; bỏ deletes/late arrivals | Source manifest/offset range, row accounting, backfill |
| **Validity** | Payload mới sai schema, format, enum | Kiểm tra trước cast, quarantine có reason |
| **Accuracy** | Chọn nhầm phiên bản, overwrite amount đúng bằng stale version | Revision/authoritative reference/reconciliation |
| **Consistency** | CDC update/delete không theo thứ tự, target sai trạng thái | Order-aware apply, source/target state check |
| **Uniqueness** | Retry/overlap khiến cùng event ghi nhiều lần | Event ID, idempotency ledger, unique constraints |
| **Timeliness** | Commit lag, processing lag, HOLD quá hạn | Source-to-publish latency, watermark lag, SLA |

Một batch chỉ có `INSERT count=100` không thể chứng minh sáu chiều trên đều đạt.

### 1.2. Ranh giới có hai loại khác nhau

**Ranh giới truy xuất nguồn**: những thay đổi nào phải đọc trong batch hiện tại?

**Ranh giới công bố**: đến mốc nào dữ liệu được xem là đã xử lý đầy đủ, có đủ bằng chứng và consumer được phép sử dụng?

Hai mốc không nhất thiết trùng nhau. Ví dụ một thay đổi lỗi format đã được **đọc và ghi quarantine bền vững**, cursor ingestion có thể tiến theo hợp đồng; nhưng bảng quyết toán có thể vẫn **BLOCKED** cho đến khi ngoại lệ được giải quyết.

## 2. Từ điển: cursor, watermark, window và offset

| Khái niệm | Định nghĩa sử dụng trong bài | Lưu ý |
|---|---|---|
| **Full load** | Đọc lại toàn bộ trạng thái/tập cần thiết | Dễ hiểu nhưng tốn chi phí, có thể khó giữ snapshot nhất quán |
| **Incremental load** | Chỉ đọc các thay đổi thuộc phạm vi mới | Cần chứng cứ không mất và không trùng |
| **CDC** | Phát thay đổi INSERT/UPDATE/DELETE theo log/stream | Phải hiểu tính nhất quán và thứ tự commit |
| **Event time** | Lúc sự kiện diễn ra về nghiệp vụ | Có thể đến muộn, bị backdate |
| **Ingestion time** | Lúc pipeline nhận dữ liệu | Không đảm bảo đúng thứ tự nguồn |
| **Source commit position** | Offset/LSN hoặc mã thứ tự gắn với commit đã được nguồn công bố | Chỉ an toàn nếu thật sự có tính tăng đơn điệu theo commit visibility |
| **Low watermark** | Ranh giới dưới đã được xử lý | Chỉ tiến khi bước commit thành công |
| **High watermark** | Ranh giới trên được cố định trước khi quét | Không nên thay giữa chừng trong một batch |
| **Event-time watermark** | Mốc ước lượng event time trước đó không còn late data vượt budget | **Không đồng nhất** với CDC cursor |
| **Half-open window** | Một biên đóng, một biên mở | Dễ ghép các lần nạp không trùng |
| **Backfill** | Quét lại dữ liệu trong phạm vi quá khứ | Cần replay/idempotent + audit |
| **Tombstone/DELETE** | Sự kiện xóa logical entity | Không được bỏ qua trong incremental |
| **Checkpoint** | Trạng thái bền vững xác nhận nguồn đã được phân loại/ghi nhận đến đâu | Không phải chỉ là số `MAX(seq)` trong RAM |

### 2.1. Vì sao nên cố định upper boundary trước khi quét?

Nếu một job liên tục đọc “đến bản mới nhất hiện tại”, nguồn tiếp tục thêm dữ liệu trong lúc chạy; phạm vi batch thay đổi, khó xác định:

- Tổng số source records thực sự kỳ vọng.
- Dataset nào được dùng để đối soát.
- Một record thuộc batch nào.
- Khi retry có đọc cùng tập không.
- Điểm quality/SLI đo cho cohort nào.

Một batch nên nhận bộ metadata:

~~~text
stream = ORDERS_CDC
source_snapshot_or_manifest_id = orders-2026-12-09-v1
lower_exclusive_cursor = 100
upper_inclusive_cursor = 106
planned_source_count = 6
rule_set_version = v1
reference_snapshot_id = orders-ref-2026-12-09-v1
state = PLANNED
~~~

Sau khi snapshot và upper cố định, consumer biết đúng **khoảng thay đổi đang được tuyên bố đã xử lý**.

## 3. Chọn biểu thức biên chính xác

### 3.1. Với thời gian, thường dùng khoảng nửa mở

Ví dụ các partition theo event day UTC:

\[
W_1=[2026\text{-}12\text{-}09\ 00{:}00,\ 2026\text{-}12\text{-}10\ 00{:}00)
\]

\[
W_2=[2026\text{-}12\text{-}10\ 00{:}00,\ 2026\text{-}12\text{-}11\ 00{:}00).
\]

SQL:

~~~sql
WHERE event_at >= :start_utc
  AND event_at <  :end_utc
~~~

Một event đúng **00:00 ngày 10/12** thuộc W2, **không** thuộc W1. Không dùng `BETWEEN start AND end` vì `BETWEEN` có cả hai biên, khiến bản đúng ranh giới bị đếm hai lần ở hai kỳ liền nhau.

### 3.2. Với checkpoint “đã xử lý đến x”, dùng (lower,upper]

Nếu watermark cũ là 100, upper mới là 106:

\[
B_1=(100,106]\Rightarrow \{101,102,103,104,105,106\}.
\]

Batch kế tiếp:

\[
B_2=(106,112]\Rightarrow \{107,108,109,110,111,112\}.
\]

SQL:

~~~sql
WHERE source_commit_seq >  :lower_exclusive
  AND source_commit_seq <= :upper_inclusive
ORDER BY source_commit_seq
~~~

Nhờ cùng một quy ước:

\[
B_1\cap B_2=\varnothing,\quad
B_1\cup B_2=(100,112].
\]

**Seq 106 chỉ nằm ở B1; seq 107 chỉ nằm ở B2.** Việc ghi checkpoint sau B1 là 106, nên B2 phải bắt đầu **lớn hơn 106**, không được dùng `>=106` nếu không có ý định overlapping read và idempotent dedup.

### 3.3. Không trộn cả hai quy ước

`[start,end)` thường thuận tiện cho bucket thời gian; `(last_processed, new_high]` thuận tiện cho checkpoint đã xử lý. Cả hai đều đúng nếu **khai báo và thực hiện nhất quán**. Sai thường gặp là batch A dùng inclusive end, batch B dùng inclusive start mà không xử lý trùng.

### 3.4. Timestamp equality: dùng composite cursor hoặc offset commit

Giả sử source có:

~~~text
source_updated_at = 2026-12-09T10:00:00Z
order_id = O001
order_id = O002
order_id = O003
~~~

Batch A dừng sau O001 vì paging. Nếu checkpoint chỉ lưu `updated_at=10:00:00`, batch B dùng `updated_at > 10:00:00` sẽ **mất O002 và O003**.

Có thể dùng **composite keyset** khi nguồn thỏa giả định về thứ tự:

~~~sql
WHERE (source_updated_at, stable_row_id)
    > (:last_updated_at, :last_row_id)
ORDER BY source_updated_at, stable_row_id
LIMIT :page_size;
~~~

Checkpoint phải lưu **cả hai thành phần** và không được tiến quá một hàng chưa xử lý. Tuy nhiên composite keyset **không giải quyết** một update được commit sau nhưng có `source_updated_at` cũ hơn watermark hoặc một record mới được chèn với khóa nhỏ hơn cursor. Với CDC, ưu tiên **commit-ordered durable offset/LSN**.

### 3.5. Offset chỉ có thứ tự trong phạm vi được nguồn bảo đảm

Ví dụ Kafka offset có thứ tự **trong từng partition**, không phải global. Nếu stream có partition 0 và 1, một checkpoint `offset=300` chung là không đủ; cần vector:

~~~text
partition_0_offset=300
partition_1_offset=517
~~~

Tương tự, một database log sequence cần hiểu **transaction commit semantics, snapshot handoff và retention**. Không tự gọi một cột tự tăng được cấp **lúc transaction bắt đầu** là “commit-ordered”; transaction có số nhỏ hơn có thể commit muộn hơn.

## 4. Các kiểu dữ liệu tăng dần và loại thay đổi

### 4.1. Append-only event log

Nguồn chỉ thêm event mới, có cursor commit đủ tin cậy. Ta đọc (lower,upper], xử lý mỗi source event một lần. Đây là trường hợp trực quan nhất.

Nhưng **event time có thể cũ hơn**: một bản commit ở vị trí mới vẫn phải được đọc dù event xảy ra nhiều giờ trước.

### 4.2. Mutable current-state table

Nguồn cập nhật cùng một hàng; `updated_at` là thời gian hệ thống nguồn gán. Một truy vấn incremental theo timestamp có thể bỏ các update nếu:

- Đồng hồ producer sai hoặc skew.
- Trigger không cập nhật timestamp.
- Dữ liệu backfill đặt lại `updated_at` lịch sử.
- Transaction snapshot và cursor cập nhật không nhất quán.
- Hàng bị DELETE vật lý nên biến mất khỏi bảng.

Nếu không có CDC, có thể dùng **overlap/lookback + idempotent merge + periodic full reconciliation**, nhưng nó chỉ giảm rủi ro trong khoảng được hỗ trợ; **không chứng minh không mất** các update backdated ngoài lookback. Cần hợp đồng timestamp hoặc phương án quét lại đầy đủ.

### 4.3. CDC có UPDATE và DELETE

Một CDC stream có thể mang:

~~~text
UPSERT O003 revision=2 amount=330000
DELETE O002 revision=2
~~~

Nếu incremental chỉ lấy các hàng còn tồn tại và bỏ tombstone, target sẽ giữ O002 dù nguồn đã xóa. Vì vậy source change log, operation type và revision là một phần bắt buộc của contract.

### 4.4. Snapshot + CDC handoff

Một bootstrap thường:

1. Chốt một consistent source snapshot.
2. Lưu CDC position tương ứng với snapshot.
3. Load snapshot theo source identity.
4. Replay các CDC events **sau vị trí đã chốt** với idempotency/revision.
5. Chỉ công bố khi cả snapshot và CDC catch-up/reconciliation đạt.

Nếu snapshot và CDC cursor không có handoff đúng, sẽ có **khoảng trống (gap)** hoặc **trùng bản (overlap)**. Thà chấp nhận một vùng đọc chồng có dedup đáng tin còn hơn bỏ mất sự kiện; nhưng vẫn phải chứng minh replay không gây side effect.

## 5. Thiết kế checkpoint như một giao dịch, không phải biến toàn cục

### 5.1. Trạng thái vòng đời

~~~mermaid
flowchart TD
  A["PLANNED: (lower,upper] + manifest"] --> B["LOCK / READ CONSISTENT SNAPSHOT"]
  B --> C["STAGE + VALIDATE + APPLY / QUARANTINE"]
  C --> D{"Row accounting & invariant PASS?"}
  D -->|Không| E["FAILED / HOLD, checkpoint unchanged"]
  D -->|Có| F["COMMIT target, audit, quarantine, checkpoint"]
  F --> G{"Publication hard gates PASS?"}
  G -->|Có| H["PUBLISH permitted snapshot"]
  G -->|Không| I["HOLD publication + retain exceptions"]
  E --> J["RETRY same immutable batch ID"]
  J --> B
~~~

### 5.2. Điều kiện tiến checkpoint

Chỉ cho phép `checkpoint=upper` khi:

1. Source range đã được **chốt và truy xuất nhất quán**.
2. Số event đọc khớp manifest hoặc nguồn bằng chứng tương đương.
3. Mỗi event đã được phân loại: **applied, quarantined/hard-held, replayed** hoặc một disposition có định nghĩa.
4. Source event IDs và (stream,commit_position) không bị nhân đôi ngoài ý muốn.
5. Record hợp lệ được áp dụng đúng revision/operation; bản không hợp lệ được ghi vào **quarantine bền vững**.
6. Target mutation, event ledger, batch result và checkpoint được ghi trong **cùng transaction** hoặc giao thức tương đương đã chứng minh atomicity.
7. Mọi lỗi source visibility, state continuity, schema/gate không thể ghi nhận hoặc storage failure làm **rollback/không tiến checkpoint**.
8. Publication gate được đánh giá riêng: xử lý xong không đồng nghĩa được phép dùng toàn bộ dataset.

**Checkpoint tiến với quarantined event** chỉ hợp lệ nếu policy định nghĩa rõ có durable exception ledger và owner remediation/backfill. Không được tiến nếu lỗi khiến record mất khỏi cả target lẫn quarantine.

### 5.3. Nếu batch lỗi ở giữa thì sao?

Sai:

~~~text
Read 6 events
Apply first 3 rows
Crash at row 4
Set checkpoint=112 because MAX(seq)=112
Next run starts seq>112
=> 3 rows can be lost forever.
~~~

Đúng:

~~~text
BEGIN
  Verify stream checkpoint exactly equals planned lower boundary
  Stage all six source events for (106,112]
  Validate count, keys, revisions and source reference
  Apply valid events, persist invalid events to quarantine
  Persist event ledger and batch counts
  Atomically update checkpoint to 112
COMMIT
~~~

Nếu bất kỳ bước bắt buộc thất bại, giao dịch rollback và retry **cùng (106,112]**, không tự nhảy đến high-water mark mới.

### 5.4. Với nhiều sink/external systems

Một database transaction **không tự đảm bảo exactly-once end-to-end** nếu sau commit còn gọi API, queue, email hoặc hệ thống thanh toán. Cần transactional outbox, idempotency keys downstream, hoặc giao thức phân tán được thiết kế riêng. Cam kết thực tế thường là **at-least-once delivery + idempotent effect**, không hứa “mỗi message chỉ chạy một lần” chỉ vì có watermark.

## 6. Hợp đồng một batch tăng dần

Mẫu metadata:

~~~yaml
stream_id: ORDERS_CDC
batch_id: B2
boundary_contract: lower_exclusive_upper_inclusive
lower_cursor: 106
upper_cursor: 112
source_manifest_id: demo-orders-cdc-manifest-v1
expected_event_count: 6
source_snapshot_id: demo-2026-12-09-cdc-v1
source_cursor_semantics: commit_ordered_immutable_integer
metric_rule_version: v1
source_contract_version: v1
reference_snapshot_id: demo-expected-v1
evaluation_cutoff_utc: "2026-12-09T10:05:00Z"
allowed_dispositions:
  - APPLIED
  - QUARANTINED_WITH_DURABLE_RECORD
publication_policy: block_finance_if_any_unresolved_critical_issue
status: PLANNED
~~~

**Ranh giới nằm trong hợp đồng**, không được suy từ ngày trên tên file. Hai batch có thể chạy lại với cùng `batch_id` nhưng khác `upper_cursor` chỉ khi đó là một **new version/replanned batch** có audit; không thay phạm vi của bản đã COMMITTED.

### 6.1. Những bất biến cần giám sát

\[
N_{\mathrm{source}} =
N_{\mathrm{applied}}+
N_{\mathrm{quarantined}}+
N_{\mathrm{skipped\ replay}},
\]

với **cùng grain physical source event/delivery** và các disposition loại trừ nhau. Nếu một operation ghi nhiều target rows, không dùng target count làm số source events applied.

\[
\mathrm{next.lower}=\mathrm{previous.upper},
\]

đối với các batch liên tiếp trên **cùng stream/partition và contract**. Điều này là **continuity của cursor**, không chứng minh không có gaps bên trong source. Cần thêm source manifest, log consistency hoặc count/position evidence.

Sau batch commit:

\[
\mathrm{persistedCheckpoint}
=\mathrm{batch.upper}.
\]

Trước batch:

\[
\mathrm{persistedCheckpoint}
=\mathrm{batch.lower}
\]

(nếu batch chưa từng commit). Nếu checkpoint cao/thấp khác dự kiến, phải HOLD và điều tra, không tự “điều chỉnh cho hợp”.

### 6.2. So sánh target count với event count không đủ

Một update O003 làm **thay số tiền nhưng không tăng số hàng**, còn DELETE O002 làm **giảm số hàng**. Ví dụ B2 có 6 source events nhưng target chỉ tăng 2 orders ròng. Đây không phải mất 4 events; cần tính **state transitions**, không bắt buộc target row delta bằng source count.

## 7. Bộ dữ liệu thực hành: 12 sự kiện, hai batch

### 7.1. Các giả định có chủ ý

Nguồn demo là một **append-only committed log**; `source_commit_seq` biểu thị thứ tự commit đã hiển thị bền vững, tăng đơn điệu và không được backdate. Tập 101–112 là snapshot đã chốt; các số liền nhau **chỉ là tính chất của bộ mẫu**, không mặc định mọi CDC/log có offset liền mạch.

Mỗi event có:

- `source_event_id` unique trong nguồn.
- `source_commit_seq` monotonic theo committed visibility.
- `order_id` là **text**.
- `revision` tăng một cho mỗi lần thay đổi trên một order.
- `operation` là `UPSERT` hoặc `DELETE`.
- `amount_raw` là VND integer positive cho UPSERT; NULL cho DELETE.
- `event_at` là thời gian nghiệp vụ, có thể **cũ**.
- `source_committed_at` là timestamp theo committed log, không dùng làm cursor chính.
- Reference version được giả định xác minh trong ví dụ; riêng amount `oops` có reference 900000 nhưng raw vẫn không tự được sửa.

### 7.2. Source log 12 rows

| Commit seq | Event ID | Order | Revision | Operation | Amount raw | Event time UTC | Kỳ |
|---:|---|---|---:|---|---|---|---|
| 101 | E101 | O001 | 1 | UPSERT | 100000 | 09:01 | B1 |
| 102 | E102 | O002 | 1 | UPSERT | 200000 | 09:02 | B1 |
| 103 | E103 | O003 | 1 | UPSERT | 300000 | 09:03 | B1 |
| 104 | E104 | O004 | 1 | UPSERT | 400000 | 09:04 | B1 |
| 105 | E105 | O005 | 1 | UPSERT | 500000 | 09:05 | B1 |
| 106 | E106 | O006 | 1 | UPSERT | 600000 | 09:06 | B1 |
| 107 | E107 | O003 | 2 | UPSERT | 330000 | 09:10 | B2 |
| 108 | E108 | O007 | 1 | UPSERT | 700000 | 09:07 | B2 |
| 109 | E109 | O002 | 2 | DELETE | NULL | 09:14 | B2 |
| 110 | E110 | O008 | 1 | UPSERT | 800000 | **08:45** | B2 — event time đến muộn |
| 111 | E111 | O009 | 1 | UPSERT | `oops` | 09:18 | B2 — sai format |
| 112 | E112 | O010 | 1 | UPSERT | 1000000 | 09:19 | B2 |

`E110` xảy ra theo thời gian nghiệp vụ **08:45**, sớm hơn mọi event của B1, nhưng commit seq=110 nên thuộc **B2**. Nếu lọc theo `event_at > MAX(event_at)` của B1, E110 sẽ bị mất.

`E111` là event đã được nguồn giao ở seq111 nhưng sai format: **phải xuất hiện trong exception ledger**, không âm thầm biến mất khỏi row accounting.

### 7.3. Kế hoạch hai batch

| Batch | Interval | Event count manifest | Checkpoint sau commit |
|---|---|---:|---:|
| B1 | **(100,106]** | 6 | 106 |
| B2 | **(106,112]** | 6 | 112 |
| **Tổng** | **(100,112]** | **12** | **112** |

### 7.4. Thay đổi trạng thái target qua từng batch

B1 có 6 UPSERT rev1, đều hợp lệ:

~~~text
B1: 6 events processed
    6 APPLIED, 0 QUARANTINED
    target distinct orders = 6
    target amount sum = 2,100,000 VND
    checkpoint = 106
~~~

B2 có 6 events:

- E107: O003 rev1→rev2, amount 300000→330000, tổng tăng **30.000**.
- E108: thêm O007 amount 700000, tổng tăng **700.000**.
- E109: xóa O002 đang có amount 200000, tổng giảm **200.000**.
- E110: thêm O008 amount 800000, dù event time 08:45; tổng tăng **800.000**.
- E111: `oops`, ghi quarantine; **không** đưa O009 vào target.
- E112: thêm O010 amount 1000000; tổng tăng **1.000.000**.

Target cuối:

| Order | Revision | Amount VND | Lý do còn tồn tại |
|---|---:|---:|---|
| O001 | 1 | 100000 | B1 |
| O003 | 2 | 330000 | E107 cập nhật |
| O004 | 1 | 400000 | B1 |
| O005 | 1 | 500000 | B1 |
| O006 | 1 | 600000 | B1 |
| O007 | 1 | 700000 | E108 thêm |
| O008 | 1 | 800000 | E110 đến muộn theo event time |
| O010 | 1 | 1000000 | E112 thêm |

\[
2100000+30000+700000-200000+800000+1000000
=\mathbf{4430000\ VND}.
\]

Số orders tăng ròng **từ 6 lên 8**, mặc dù B2 có **6 events**: vì có update không đổi count, delete giảm count, invalid quarantine và những inserts khác tăng count.

### 7.5. Golden totals trên hai batch

| Check | B1 | B2 | Lũy kế |
|---|---:|---:|---:|
| Source events read | 6 | 6 | 12 |
| APPLIED | 6 | 5 | 11 |
| QUARANTINED | 0 | 1 | 1 |
| UPSERT được áp dụng | 6 | 4 | 10 |
| DELETE được áp dụng | 0 | 1 | 1 |
| Target orders cuối batch | 6 | 8 | 8 |
| Target amount VND cuối batch | 2.100.000 | 4.430.000 | 4.430.000 |
| Checkpoint cuối batch | 106 | 112 | 112 |

Tỷ lệ payload đủ điều kiện xử lý ở grain source events:

\[
\mathrm{appliedRate}=11/12\approx91{,}67\%.
\]

Đó **không phải accuracy toàn nghiệp vụ**. Một bản format invalid đã được quarantine; bảng target còn phải qua publication hard gates và các metric quality khác.

## 8. “Nạp một lần” có ít nhất ba định nghĩa

1. **Read once**: connector thực sự đọc event một lần. Trong hệ thống có retry thường **không thể đảm bảo**, cũng không cần.
2. **Apply once logically**: cùng `source_event_id`, revision và payload chỉ tạo một thay đổi trạng thái hợp lệ. Có thể đạt với idempotency ledger và transaction.
3. **External side effect once**: một settlement/Kafka publish/email chỉ thực hiện đúng một lần theo logical operation. Cần idempotent consumer và outbox/transaction design.

Bài tập nhắm tới **effectively-once logical application** trên target bằng ledger + revision. Không được suy ra “exactly once” toàn hệ thống chỉ vì retry B2 không đổi bảng target.

### 8.1. Khi replay một batch đã COMMITTED

Nếu chạy lại B2 sau khi checkpoint đã bằng 112 và batch result đã ghi COMMITTED, hệ thống phải:

- Xác nhận batch ID, ranh giới, snapshot/manifest và policy version **không bị thay đổi**.
- Trả `ALREADY_COMMITTED / NO_OP`.
- Không áp lại UPSERT, DELETE, không tạo quarantine duplicate, không tăng counters ngoài ý muốn.
- Không phát lại external side effect không có idempotency.
- Vẫn cho phép truy vấn lại report/audit đã được ghi.

Nếu chỉ phát hiện checkpoint ≥112 mà không tìm thấy batch commit record, đó có thể là **state corruption**; không nên im lặng coi như đã thành công.

## 9. Các kiểm soát trước, trong và sau batch

### 9.1. Trước batch

- Nguồn cung cấp snapshot/commit-log và upper watermark **đã ổn định** chưa?
- Checkpoint hiện tại có đúng bằng planned lower bound?
- Có **một writer** cho stream/partition hay đã khóa bằng transaction/advisory lock?
- Manifest/source count đã được cấp độc lập, có checksum/range hoặc log evidence?
- Schema/contract và reference version có sẵn?
- Dung lượng stage/quarantine còn đủ không?
- Có batch khác trùng phạm vi đang RUNNING không?
- Consumer có quyền truy cập dữ liệu và nguồn chứng cứ?
- Có quy tắc xử lý deleted events và late corrections không?

### 9.2. Trong batch

- Scan đúng `lower < seq <= upper`, order theo commit_seq.
- Validate event ID unique và source_seq unique.
- Parse kiểu tiền an toàn, không cast các chuỗi invalid.
- Kiểm tra op UPSERT/DELETE, business key và revision.
- Đối soát amount với source of truth đúng snapshot.
- Ghi mọi event vào **applied ledger hoặc durable quarantine**.
- Không tự sửa amount `oops` bằng 900000 từ reference.
- Chặn revision gap/out-of-order, không tạo state giả bằng last-write-wins.
- Không cho một event ghi target hai lần.

### 9.3. Sau batch

- `source_count = applied + quarantined (+ replay nếu contract cho phép)`.
- Checkpoint bằng upper sau transaction commit.
- Batch result/manifest match, có lineage.
- Không source event ID nào không có disposition.
- Target record count và amount reconciliation đúng theo **state transitions**.
- Lag và late arrivals được phân tích bằng cả commit time và event time.
- Publication gate được đánh giá: **ingestion committed ≠ finance approved**.
- Dashboard cập nhật dimension metrics, exceptions và owner.
- Có phương án reprocess/compensate khi correction đến sau.

## 10. Chọn ranh giới khi có late arrivals và nguồn mutable

### 10.1. Event time không phải source cursor

E110 có `event_at=08:45` nhưng commit seq110, vì vậy nó phải được xử lý trong B2. Một event-time watermark dùng để kết luận “ngày 09/12 đã đủ chín” là công cụ **quản lý finality**, không thay thế commit-order cursor.

### 10.2. Late event đi vào lịch sử

Khi E110 đến, một báo cáo theo event time 08:00–09:00 có thể cần **restatement**. Hệ thống nên lưu:

- Số liệu lúc công bố ban đầu (*as-was-known*).
- Source position khi công bố.
- Late event/correction ID và event_at.
- Số liệu sau cập nhật (*restated*).
- Consumer/downstream artifacts bị ảnh hưởng.
- Time-to-restatement và late rate.

Không âm thầm ghi đè một báo cáo đã được dùng ra quyết định mà không có version.

### 10.3. Lookback chỉ giảm rủi ro có giới hạn

Nếu không có log commit đáng tin, một lựa chọn phổ biến:

~~~sql
WHERE updated_at >= :last_success_at - INTERVAL '2 days'
  AND updated_at <  :current_cutoff
~~~

Phải kèm stable business key, source version, **idempotent merge**, audit và periodic full comparison. Điều này **không đảm bảo không mất** update có `updated_at` cũ hơn lookback 2 ngày, cũng không đảm bảo delete được nhìn thấy. Lookback duration phải xuất phát từ phân bố late updates và business SLA, không chọn ngẫu nhiên.

### 10.4. Partitioned streams

Với nhiều partitions, mỗi partition cần checkpoint đúng offset/epoch. Khi rebalance hoặc đổi partition assignment phải bảo đảm checkpoint được commit theo transaction/consumer semantics. Một batch “upper=112” chung không có nghĩa nếu partition0/partition1 có nguồn cursor riêng.

### 10.5. Source retention và khoảng trống không thể tự lành

Nếu log chỉ giữ 7 ngày nhưng pipeline dừng 10 ngày, vị trí cần đọc có thể đã bị xóa. **Không nhảy checkpoint** lên vị trí hiện tại rồi nói thành công. Cần đánh dấu `DATA_LOSS_RISK`, thực hiện snapshot/reconciliation/backfill có dấu vết và có thể chặn publication.

## 11. Phân biệt dữ liệu lỗi với lỗi hệ thống thực thi

| Tình huống | Quyết định về cursor | Quyết định về publication |
|---|---|---|
| E111 `amount_raw="oops"` | Có thể tiến nếu quarantine và audit **bền vững** theo contract | Finance có thể HOLD |
| Reference service timeout | **Không** tiến nếu không có evidence/disposition hợp lệ | HOLD/ERROR_EVALUATING |
| Source scan timeout giữa chừng | Rollback và retry **cùng range** | Không công bố batch |
| Source count không khớp manifest | Rollback/HOLD | Không công bố |
| Checkpoint ≠ planned lower | Chặn, cần điều tra | Không công bố |
| Wrong revision | Chặn hoặc durable HOLD theo policy, không overwrite mù | HOLD |
| Identical batch retry | No-op sau xác minh batch COMMITTED | Không tạo side effect mới |
| New source correction ở offset mới | Process theo cursor mới và correction contract | Restate khi có đủ evidence |
| Log retention gap | Không tự skip gap | HOLD và snapshot/backfill |
| Event time rất cũ, commit mới | Vẫn đọc theo commit offset | Có thể restate event-time cohort |

**Phân biệt critical:** Có thể cho **ingestion checkpoint** đi qua bản lỗi format đã được quarantine mà vẫn yêu cầu **publication gate** chặn dữ liệu quyết toán. Không được biến `QUARANTINED` thành `APPLIED` để cân số đếm hoặc che lỗi.

## 12. Mô hình lưu trữ kết quả batch

Một hệ thống tối thiểu cần:

| Dataset/table | Grain và key | Vai trò |
|---|---|---|
| Source CDC log | (stream, commit position), event ID | Bản gốc bất biến |
| Expected batch manifest | batch ID + source snapshot ID | Phạm vi, expected count, checksums |
| Batch plan | batch ID, lower/upper, rule version | Contract đã chốt |
| Checkpoint | stream/partition | Ranh giới đã ghi bền vững |
| Processed-event ledger | source_event_id / commit position | Idempotency và evidence |
| Quarantine | source_event_id + rule version | Giữ lỗi và owner |
| Current-state target | business order ID | Trạng thái mới nhất đã áp dụng |
| Batch result | batch ID | Source/applied/held counts, status, commit time |
| Publication registry | data product + snapshot/version | Gate và consumer contract |
| Correction ledger | source correction event/version | Recompute và restatement |

Không nên chỉ có `orders_target` và một file chứa `last_watermark.txt`. Không có ledger và batch result, rất khó xác định đã đọc/loại/bỏ sót những sự kiện nào.

## 13. PostgreSQL: dựng log nguồn và chứng cứ tham chiếu

Các câu lệnh sử dụng **PostgreSQL** và `TEMP TABLE` trong cùng một session. Chúng là **dữ liệu giả lập** có commit cursor tăng theo thứ tự đã được xác nhận; không tự tạo source cursor bằng `ROW_NUMBER()` từ dữ liệu mutable trong production.

### 13.1. Bảng immutable event log

~~~sql
CREATE TEMP TABLE dq_inc_source (
    source_commit_seq BIGINT PRIMARY KEY,
    source_event_id TEXT NOT NULL UNIQUE,
    order_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0),
    operation TEXT NOT NULL CHECK (
        operation IN ('UPSERT','DELETE')
    ),
    amount_raw TEXT,
    event_at TIMESTAMPTZ NOT NULL,
    source_committed_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_inc_source VALUES
 (101,'E101','O001',1,'UPSERT','100000',
  '2026-12-09 09:01+00','2026-12-09 10:00:01+00'),
 (102,'E102','O002',1,'UPSERT','200000',
  '2026-12-09 09:02+00','2026-12-09 10:00:02+00'),
 (103,'E103','O003',1,'UPSERT','300000',
  '2026-12-09 09:03+00','2026-12-09 10:00:03+00'),
 (104,'E104','O004',1,'UPSERT','400000',
  '2026-12-09 09:04+00','2026-12-09 10:00:04+00'),
 (105,'E105','O005',1,'UPSERT','500000',
  '2026-12-09 09:05+00','2026-12-09 10:00:05+00'),
 (106,'E106','O006',1,'UPSERT','600000',
  '2026-12-09 09:06+00','2026-12-09 10:00:06+00'),
 (107,'E107','O003',2,'UPSERT','330000',
  '2026-12-09 09:10+00','2026-12-09 10:00:07+00'),
 (108,'E108','O007',1,'UPSERT','700000',
  '2026-12-09 09:07+00','2026-12-09 10:00:08+00'),
 (109,'E109','O002',2,'DELETE',NULL,
  '2026-12-09 09:14+00','2026-12-09 10:00:09+00'),
 (110,'E110','O008',1,'UPSERT','800000',
  '2026-12-09 08:45+00','2026-12-09 10:00:10+00'),
 (111,'E111','O009',1,'UPSERT','oops',
  '2026-12-09 09:18+00','2026-12-09 10:00:11+00'),
 (112,'E112','O010',1,'UPSERT','1000000',
  '2026-12-09 09:19+00','2026-12-09 10:00:12+00');
~~~

Timestamp dùng UTC. `event_at` mô tả thời gian nghiệp vụ; `source_committed_at` là thông tin thời gian chẩn đoán, còn **cursor dùng để nạp** là `source_commit_seq`. Với nguồn thật, phải xác minh thuộc tính **commit-order/visibility** của cursor do nguồn cung cấp, không chỉ nhìn thấy cột BIGINT.

### 13.2. Snapshot reference riêng

Để minh họa accuracy, bài giả định có một snapshot reference đáng tin, version đã được chốt và có dữ liệu độc lập với raw source. Không được lấy chính amount của raw nguồn đang kiểm tra tạo làm reference rồi tuyên bố accuracy 100%.

~~~sql
CREATE TEMP TABLE dq_inc_reference (
    order_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    operation TEXT NOT NULL,
    expected_amount_vnd NUMERIC(18,0),
    PRIMARY KEY (order_id,revision),
    CHECK (operation IN ('UPSERT','DELETE')),
    CHECK (
      (operation='DELETE' AND expected_amount_vnd IS NULL)
      OR
      (operation='UPSERT'
        AND expected_amount_vnd IS NOT NULL
        AND expected_amount_vnd > 0)
    )
);

INSERT INTO dq_inc_reference VALUES
 ('O001',1,'UPSERT',100000),
 ('O002',1,'UPSERT',200000),
 ('O003',1,'UPSERT',300000),
 ('O004',1,'UPSERT',400000),
 ('O005',1,'UPSERT',500000),
 ('O006',1,'UPSERT',600000),
 ('O003',2,'UPSERT',330000),
 ('O007',1,'UPSERT',700000),
 ('O002',2,'DELETE',NULL),
 ('O008',1,'UPSERT',800000),
 ('O009',1,'UPSERT',900000),
 ('O010',1,'UPSERT',1000000);
~~~

E111 có amount raw `"oops"` dù reference cho biết O009 rev1 dự kiến 900000 VND. Phép xử lý **không tự thay raw bằng reference**; nó ghi quarantine để xác minh nguồn.

### 13.3. Chốt hai batch trước khi xử lý

~~~sql
CREATE TEMP TABLE dq_inc_batch_plan (
    batch_id TEXT PRIMARY KEY,
    lower_exclusive BIGINT NOT NULL,
    upper_inclusive BIGINT NOT NULL,
    expected_count INTEGER NOT NULL CHECK (
        expected_count >= 0
    ),
    source_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    CHECK (upper_inclusive > lower_exclusive)
);

INSERT INTO dq_inc_batch_plan VALUES
 ('B1',100,106,6,'orders-demo-v1','v1'),
 ('B2',106,112,6,'orders-demo-v1','v1');
~~~

Trong hệ thống thực, các dòng này đến từ **manifest đã được xác minh**, không tạo expected count bằng cách đếm raw rồi “đối soát” lại với chính raw đó. Việc kiểm tra `COUNT(*)=expected_count` là cần nhưng **chưa đủ** nếu cả hai bên cùng thiếu một event; source manifest nên có log position/identity/transaction boundaries/checksums và snapshot evidence.

### 13.4. Test điều kiện hai biên

~~~sql
SELECT
    p.batch_id,
    p.lower_exclusive,
    p.upper_inclusive,
    p.expected_count,
    COUNT(s.source_event_id) AS actual_source_count,
    MIN(s.source_commit_seq) AS min_commit_seq,
    MAX(s.source_commit_seq) AS max_commit_seq
FROM dq_inc_batch_plan AS p
LEFT JOIN dq_inc_source AS s
  ON s.source_commit_seq > p.lower_exclusive
 AND s.source_commit_seq <= p.upper_inclusive
GROUP BY
    p.batch_id,p.lower_exclusive,
    p.upper_inclusive,p.expected_count
ORDER BY p.lower_exclusive;
~~~

Kết quả:

~~~text
B1  100 106  6  6  101 106
B2  106 112  6  6  107 112
~~~

Nếu dùng sai `BETWEEN 106 AND 112` cho B2, SQL đếm **7** rows (có E106 ở biên) thay vì 6. Với cursor dựa trên timestamp, cần tính đến nhiều events cùng thời điểm; không suy rằng mỗi giây có đúng một thay đổi.

## 14. PostgreSQL: bảng checkpoint, audit, quarantine và target

### 14.1. Durable state của ví dụ

~~~sql
CREATE TEMP TABLE dq_inc_checkpoint (
    stream_id TEXT PRIMARY KEY,
    committed_seq BIGINT NOT NULL
);
INSERT INTO dq_inc_checkpoint VALUES ('ORDERS',100);

CREATE TEMP TABLE dq_inc_processed_event (
    source_event_id TEXT PRIMARY KEY,
    source_commit_seq BIGINT NOT NULL UNIQUE,
    batch_id TEXT NOT NULL,
    disposition TEXT NOT NULL CHECK (
        disposition IN ('APPLIED','QUARANTINED')
    ),
    reason_code TEXT
);

CREATE TEMP TABLE dq_inc_quarantine (
    source_event_id TEXT PRIMARY KEY,
    source_commit_seq BIGINT NOT NULL,
    batch_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    FOREIGN KEY (source_event_id)
      REFERENCES dq_inc_processed_event(source_event_id)
);

CREATE TEMP TABLE dq_inc_state (
    order_id TEXT PRIMARY KEY,
    revision INTEGER NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    amount_vnd NUMERIC(18,0),
    last_source_event_id TEXT NOT NULL,
    last_source_commit_seq BIGINT NOT NULL,
    CHECK (
      (is_deleted AND amount_vnd IS NULL)
      OR
      (NOT is_deleted
        AND amount_vnd IS NOT NULL
        AND amount_vnd > 0)
    )
);

CREATE TEMP TABLE dq_inc_batch_result (
    batch_id TEXT PRIMARY KEY,
    lower_exclusive BIGINT NOT NULL,
    upper_inclusive BIGINT NOT NULL,
    source_count INTEGER NOT NULL,
    applied_count INTEGER NOT NULL,
    quarantined_count INTEGER NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('COMMITTED')
    ),
    CHECK (
        source_count = applied_count + quarantined_count
    )
);
~~~

**Điểm đặc biệt:** `dq_inc_state` giữ **tombstone** của O002 sau DELETE với `is_deleted=TRUE`, `revision=2`, `amount_vnd=NULL`. Bảng công bố active sẽ lọc `NOT is_deleted`. Tại sao không xóa hẳn hàng? Vì một thay đổi hợp lệ sau đó có thể tạo revision3; nếu xóa cả revision history, chương trình dễ nhận nhầm revision3 là phiên bản đầu hoặc bỏ sót update.

`dq_inc_processed_event` và `dq_inc_quarantine` đều giữ source event ID. Một event đã được ghi quarantine vẫn nằm trong **đối soát đầy đủ**, dù không được áp vào target.

### 14.2. Production transaction không chỉ là những bảng này

Các bảng tạm thể hiện logic **một session**. Production cần transaction isolation, source visibility proof, row lock/advisory lock theo stream/partition, giao thức commit của nguồn, quyền ghi, crash recovery, retention và outbox. Không coi `TEMP TABLE` là durable storage.

## 15. PostgreSQL: xử lý và chốt hai batch nguyên tử

Đoạn `DO` sau chạy **cả hai batch** trong một câu lệnh/transaction minh họa, nhằm có thể copy-paste trong một session. Nó tạo hai dòng kết quả batch và hai checkpoint logic liên tiếp. **Trong production nên chạy mỗi batch trong transaction riêng**, với khóa checkpoint và retry policy để một batch đã commit không bị rollback bởi batch tiếp theo.

### 15.1. Quy trình thực thi

~~~sql
DO $process_batches$
DECLARE
    b RECORD;
    e RECORD;
    r RECORD;
    v_checkpoint BIGINT;
    v_source_count INTEGER;
    v_applied INTEGER;
    v_quarantined INTEGER;
    v_amount NUMERIC(18,0);
    v_reason TEXT;
    v_previous_revision INTEGER;
BEGIN
    FOR b IN
        SELECT * FROM dq_inc_batch_plan
        ORDER BY lower_exclusive
    LOOP
        -- Batch đã COMMITTED: retry là NO-OP có audit.
        IF EXISTS (
            SELECT 1
            FROM dq_inc_batch_result AS done
            WHERE done.batch_id=b.batch_id
              AND done.status='COMMITTED'
              AND done.lower_exclusive=b.lower_exclusive
              AND done.upper_inclusive=b.upper_inclusive
              AND done.source_count=b.expected_count
              AND done.source_snapshot_id=b.source_snapshot_id
              AND done.rule_version=b.rule_version
        ) THEN
            SELECT committed_seq INTO v_checkpoint
            FROM dq_inc_checkpoint
            WHERE stream_id='ORDERS';

            IF v_checkpoint < b.upper_inclusive THEN
                RAISE EXCEPTION
                    'Committed batch % ahead of checkpoint %',
                    b.batch_id,v_checkpoint;
            END IF;
            CONTINUE;
        END IF;

        SELECT committed_seq INTO v_checkpoint
        FROM dq_inc_checkpoint
        WHERE stream_id='ORDERS';

        IF NOT FOUND OR
           v_checkpoint <> b.lower_exclusive THEN
            RAISE EXCEPTION
                'Checkpoint mismatch for batch %: actual %, planned %',
                b.batch_id,v_checkpoint,b.lower_exclusive;
        END IF;

        SELECT COUNT(*) INTO v_source_count
        FROM dq_inc_source AS s
        WHERE s.source_commit_seq > b.lower_exclusive
          AND s.source_commit_seq <= b.upper_inclusive;

        IF v_source_count <> b.expected_count THEN
            RAISE EXCEPTION
                'Source count mismatch for batch %: got %, expected %',
                b.batch_id,v_source_count,b.expected_count;
        END IF;

        v_applied := 0;
        v_quarantined := 0;

        FOR e IN
            SELECT *
            FROM dq_inc_source AS s
            WHERE s.source_commit_seq > b.lower_exclusive
              AND s.source_commit_seq <= b.upper_inclusive
            ORDER BY s.source_commit_seq
        LOOP
            -- Trùng một event đã xử lý ở range khác là bất thường.
            IF EXISTS (
                SELECT 1
                FROM dq_inc_processed_event AS p
                WHERE p.source_event_id=e.source_event_id
                   OR p.source_commit_seq=e.source_commit_seq
            ) THEN
                RAISE EXCEPTION
                    'Duplicate committed source event %',
                    e.source_event_id;
            END IF;

            v_amount := NULL;
            v_reason := NULL;

            IF e.order_id !~ '^O[0-9]{3}$' THEN
                v_reason := 'INVALID_ORDER_ID';
            ELSIF e.operation='UPSERT' THEN
                IF e.amount_raw IS NULL
                   OR e.amount_raw !~ '^[0-9]{1,12}$' THEN
                    v_reason := 'INVALID_AMOUNT_FORMAT';
                ELSE
                    v_amount := e.amount_raw::numeric(18,0);
                    IF v_amount <= 0 THEN
                        v_reason := 'NON_POSITIVE_AMOUNT';
                    END IF;
                END IF;
            ELSIF e.operation='DELETE' THEN
                IF e.amount_raw IS NOT NULL THEN
                    v_reason := 'DELETE_HAS_AMOUNT';
                END IF;
            ELSE
                v_reason := 'UNKNOWN_OPERATION';
            END IF;

            -- Reference snapshot được giả định FINAL/có thể đọc.
            IF v_reason IS NULL THEN
                SELECT * INTO r
                FROM dq_inc_reference AS ref
                WHERE ref.order_id=e.order_id
                  AND ref.revision=e.revision;

                IF NOT FOUND THEN
                    v_reason := 'REFERENCE_NOT_FOUND';
                ELSIF r.operation <> e.operation THEN
                    v_reason := 'OPERATION_MISMATCH';
                ELSIF e.operation='UPSERT'
                  AND v_amount IS DISTINCT FROM
                      r.expected_amount_vnd THEN
                    v_reason := 'AMOUNT_REFERENCE_MISMATCH';
                ELSIF e.operation='DELETE'
                  AND r.expected_amount_vnd IS NOT NULL THEN
                    v_reason := 'INVALID_DELETE_REFERENCE';
                END IF;
            END IF;

            -- Version gap hoặc out-of-order là cấu trúc cần chặn.
            IF v_reason IS NULL THEN
                SELECT revision INTO v_previous_revision
                FROM dq_inc_state AS st
                WHERE st.order_id=e.order_id;

                IF NOT FOUND THEN
                    v_previous_revision := 0;
                END IF;

                IF e.revision <> v_previous_revision+1 THEN
                    RAISE EXCEPTION
                        'Revision discontinuity for order %: incoming %, previous %',
                        e.order_id,e.revision,v_previous_revision;
                END IF;
            END IF;

            IF v_reason IS NULL THEN
                -- DELETE được lưu tombstone để giữ revision,
                -- không cộng vào active target.
                INSERT INTO dq_inc_state (
                    order_id,revision,is_deleted,amount_vnd,
                    last_source_event_id,last_source_commit_seq
                ) VALUES (
                    e.order_id,
                    e.revision,
                    e.operation='DELETE',
                    v_amount,
                    e.source_event_id,
                    e.source_commit_seq
                )
                ON CONFLICT (order_id) DO UPDATE SET
                    revision=EXCLUDED.revision,
                    is_deleted=EXCLUDED.is_deleted,
                    amount_vnd=EXCLUDED.amount_vnd,
                    last_source_event_id=
                        EXCLUDED.last_source_event_id,
                    last_source_commit_seq=
                        EXCLUDED.last_source_commit_seq;

                INSERT INTO dq_inc_processed_event VALUES (
                    e.source_event_id,e.source_commit_seq,
                    b.batch_id,'APPLIED',NULL
                );
                v_applied := v_applied+1;
            ELSE
                INSERT INTO dq_inc_processed_event VALUES (
                    e.source_event_id,e.source_commit_seq,
                    b.batch_id,'QUARANTINED',v_reason
                );
                INSERT INTO dq_inc_quarantine VALUES (
                    e.source_event_id,e.source_commit_seq,
                    b.batch_id,v_reason
                );
                v_quarantined := v_quarantined+1;
            END IF;
        END LOOP;

        IF v_applied+v_quarantined <> v_source_count THEN
            RAISE EXCEPTION
                'Row conservation failure for %',b.batch_id;
        END IF;

        INSERT INTO dq_inc_batch_result VALUES (
            b.batch_id,
            b.lower_exclusive,
            b.upper_inclusive,
            v_source_count,
            v_applied,
            v_quarantined,
            b.source_snapshot_id,
            b.rule_version,
            'COMMITTED'
        );

        UPDATE dq_inc_checkpoint
        SET committed_seq=b.upper_inclusive
        WHERE stream_id='ORDERS'
          AND committed_seq=b.lower_exclusive;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Checkpoint compare-and-set failed for %',
                b.batch_id;
        END IF;
    END LOOP;
END
$process_batches$;
~~~

### 15.2. Vì sao đoạn SQL tránh một số lỗi phổ biến?

- **Biên chính xác:** `s.source_commit_seq > lower AND <= upper`.
- **Upper đã chốt:** chỉ đọc những sự kiện thuộc plan.
- **Count/manifest:** nếu count lệch, exception trước khi apply và checkpoint giữ nguyên do transaction rollback.
- **Parser:** regex kiểm tra amount trước khi `::numeric`; E111 không thể làm cả câu lệnh lỗi cast.
- **Reference:** amount đúng format vẫn cần đối soát; E111 không được auto-fill 900000.
- **Revision:** O003 revision2 chỉ áp sau revision1; O002 DELETE rev2 cũng cần bản rev1.
- **Tombstone:** giữ revision của O002 khi không còn trong active orders.
- **Event ledger:** một source event hoặc source position không được áp lặp khi tiếp tục từ checkpoint.
- **Quarantine:** E111 được ghi là QUARANTINED, không biến mất khỏi row accounting.
- **Compare-and-set checkpoint:** chỉ tiến từ đúng lower tới upper.
- **Batch result:** lưu nguồn/applied/quarantine và trạng thái COMMITTED.
- **Transaction:** target, ledger, quarantine, result và checkpoint cùng thành công hoặc cùng rollback.

**Giới hạn có chủ ý:** Ví dụ chạy tuần tự trong một session và không trình bày `SELECT ... FOR UPDATE` trên checkpoint; trong production cần transaction locking theo stream/partition. Code `DO` được chạy như một câu lệnh nên toàn bộ B1+B2 cùng một database transaction của ví dụ; nếu B2 lỗi thì B1 trong cùng `DO` cũng rollback. Nếu muốn hai commit vật lý độc lập, triển khai một transaction/worker invocation **trên một batch**, không đưa `COMMIT` vào mỗi vòng lặp này rồi giả đã bảo đảm crash safety.

### 15.3. Đừng xử lý source outage như dữ liệu invalid

Source scan timeout/manifest không đáng tin hoặc reference service unavailable **không** được biến thành một reason business `REFERENCE_NOT_FOUND` rồi tiến checkpoint. Cần phân biệt:

~~~text
SOURCE_READ_ERROR            -> abort/retry same batch
REFERENCE_SERVICE_UNAVAILABLE -> abort/hold same batch
REFERENCE_SNAPSHOT_FINAL_NO_KEY -> quarantine by policy
INVALID_AMOUNT_FORMAT       -> durable quarantine allowed
REVISION_DISCONTINUITY      -> abort/hold structural integrity
~~~

Trong ví dụ, bảng reference được giả định là snapshot **đã xác nhận đầy đủ trong phạm vi**; trong hệ thống thực cần metadata chứng minh giả định đó.

## 16. PostgreSQL: xác minh kết quả, boundary và replay

### 16.1. Kiểm tra checkpoint và trạng thái từng batch

~~~sql
SELECT * FROM dq_inc_checkpoint;

SELECT
    batch_id,
    lower_exclusive,
    upper_inclusive,
    source_count,
    applied_count,
    quarantined_count,
    source_snapshot_id,
    rule_version,
    status
FROM dq_inc_batch_result
ORDER BY lower_exclusive;
~~~

Kỳ vọng:

~~~text
ORDERS checkpoint=112

B1  100 106 source=6 applied=6 quarantined=0 COMMITTED
B2  106 112 source=6 applied=5 quarantined=1 COMMITTED
~~~

### 16.2. Tổng event ledger

~~~sql
SELECT
    COUNT(*) AS total_processed,
    COUNT(*) FILTER (
        WHERE disposition='APPLIED'
    ) AS applied,
    COUNT(*) FILTER (
        WHERE disposition='QUARANTINED'
    ) AS quarantined,
    COUNT(DISTINCT source_event_id) AS distinct_events,
    COUNT(DISTINCT source_commit_seq) AS distinct_positions
FROM dq_inc_processed_event;
~~~

Kết quả:

~~~text
total_processed  = 12
applied          = 11
quarantined      = 1
distinct_events  = 12
distinct_positions = 12
~~~

Không dùng `COUNT(target) = COUNT(source)` để kiểm tra CDC vì có UPDATE, DELETE và quarantine.

### 16.3. Xác minh quarantine bền vững

~~~sql
SELECT
    q.batch_id,
    q.source_event_id,
    q.source_commit_seq,
    q.reason_code,
    s.order_id,
    s.amount_raw
FROM dq_inc_quarantine AS q
JOIN dq_inc_source AS s
  ON s.source_event_id=q.source_event_id
ORDER BY q.source_commit_seq;
~~~

Chỉ có:

~~~text
B2 E111 111 INVALID_AMOUNT_FORMAT O009 oops
~~~

Bản này **được đọc và ghi nhận**, nhưng không có order O009 trong active target. Đó là sự khác biệt giữa **ingestion completeness** và **business data readiness**.

### 16.4. Kiểm tra state đang hoạt động và tombstone

~~~sql
SELECT
    order_id,
    revision,
    amount_vnd,
    last_source_event_id
FROM dq_inc_state
WHERE NOT is_deleted
ORDER BY order_id;

SELECT
    COUNT(*) FILTER (
      WHERE NOT is_deleted
    ) AS active_orders,
    COUNT(*) FILTER (
      WHERE is_deleted
    ) AS tombstone_orders,
    SUM(amount_vnd) FILTER (
      WHERE NOT is_deleted
    ) AS active_amount_vnd
FROM dq_inc_state;
~~~

Kết quả: **8 active orders**, **1 tombstone O002**, **4.430.000 VND**. Trong lớp state lưu cả tombstone nên tổng số hàng vật lý có thể là 9; **không** nói target đã có 9 đơn đang hoạt động.

### 16.5. Boundary proof cho seq106 và seq107

~~~sql
SELECT
    source_commit_seq,
    source_event_id,
    CASE
      WHEN source_commit_seq > 100
       AND source_commit_seq <= 106 THEN 'B1'
      WHEN source_commit_seq > 106
       AND source_commit_seq <= 112 THEN 'B2'
      ELSE 'OUTSIDE'
    END AS batch_membership
FROM dq_inc_source
WHERE source_commit_seq IN (106,107)
ORDER BY source_commit_seq;
~~~

Kỳ vọng E106 thuộc **B1**, E107 thuộc **B2**. Dùng `BETWEEN 106 AND 112` ở B2 sẽ lặp E106.

### 16.6. Đếm sự kiện cũ theo event time nhưng commit trong B2

~~~sql
SELECT
    source_event_id,
    event_at,
    source_commit_seq
FROM dq_inc_source
WHERE source_commit_seq > 106
  AND source_commit_seq <= 112
  AND event_at < '2026-12-09 09:00+00'
ORDER BY source_commit_seq;
~~~

Trả **E110** (08:45), vẫn thuộc B2. Vì vậy dùng `event_at > last_event_time` là một bộ lọc sai cho committed change log.

### 16.7. Kiểm tra trước và sau chạy lại batch

Chạy lại **đúng cùng khối `DO $process_batches$...$process_batches$;`** từ mục 15.1 trong cùng session, sau khi B1+B2 đã COMMITTED. Nó phải đi qua nhánh `CONTINUE` cho cả hai batch.

Sau lần hai:

~~~sql
SELECT COUNT(*) AS ledger_rows
FROM dq_inc_processed_event;

SELECT COUNT(*) AS quarantine_rows
FROM dq_inc_quarantine;

SELECT COUNT(*) AS result_rows
FROM dq_inc_batch_result;

SELECT committed_seq
FROM dq_inc_checkpoint
WHERE stream_id='ORDERS';
~~~

Vẫn đúng:

~~~text
ledger_rows=12
quarantine_rows=1
result_rows=2
committed_seq=112
~~~

Tập active target vẫn 8 orders, tổng 4.430.000 VND. **Không** gọi đây là bằng chứng exactly-once side effects ngoài database vì ví dụ không gọi hệ thống bên ngoài.

### 16.8. Một kiểm tra bao phủ nhiều lớp

~~~sql
SELECT
    (
      SELECT COUNT(*) FROM dq_inc_source
      WHERE source_commit_seq>100
        AND source_commit_seq<=112
    ) AS bounded_source_count,
    (
      SELECT COUNT(*) FROM dq_inc_processed_event
    ) AS disposition_count,
    (
      SELECT COUNT(*) FROM dq_inc_quarantine
    ) AS durable_quarantine_count,
    (
      SELECT SUM(source_count)
      FROM dq_inc_batch_result
    ) AS declared_processed_count;
~~~

Kỳ vọng **12 / 12 / 1 / 12**. Bốn số này cùng có ý nghĩa nhờ đã công bố grain và source range. Để khẳng định source thực sự đủ, production vẫn cần kiểm tra source/manifest độc lập, transaction visibility và retention.

## 17. Tác động khi dữ liệu lỗi xuất hiện ở ranh giới

### 17.1. E111 đã đọc nhưng chưa được dùng

E111 ở commit seq111, amount=`oops`. Batch B2 **không được bỏ E111 khỏi ledger** chỉ vì amount không parse được; làm vậy sẽ khiến `source_count=6` nhưng chỉ có 5 event có disposition.

Các lựa chọn policy:

- **Ingestion advance with durable quarantine:** ghi E111 vào exception store, result QUARANTINED, checkpoint tiến; owner phải xử lý và có đường revalidate.
- **Batch-level hold:** nếu một lỗi CDE phải chặn toàn batch, rollback hoặc ghi trạng thái HOLD mà **không** tiến consumption checkpoint, tùy kiến trúc. Tránh lặp side effects trong retry.
- **Separate publication gate:** checkpoint tiến nhưng financial snapshot chưa được approve đến khi critical exception giải quyết.

Ví dụ SQL dùng lựa chọn đầu tiên kết hợp khả năng chặn publication theo use case, **không khẳng định đây là chính sách đúng cho mọi hệ thống**.

### 17.2. Không tự sửa E111 bằng reference

Reference giả định O009 rev1 amount900000. Nhưng raw `oops` là **INVALID_AMOUNT_FORMAT**; nếu tự thay bằng 900000, chương trình đã sửa event nguồn mà không có chứng cứ producer xác nhận. Có thể yêu cầu source phát correction có source ID/version mới, hoặc approval rõ và lineage; không làm giả bản gốc.

### 17.3. Khi correction đến ở commit seq113

Giả sử nguồn phát event correction đúng quy tắc sau khi B2 đã chốt, ví dụ:

~~~text
source_commit_seq = 113
source_event_id = E113
order_id = O009
revision = 1
operation = UPSERT
amount_raw = 900000
references = approved corrected source event
~~~

Nếu rule version và source contract cho phép correction của sự kiện chưa áp dụng, nó thuộc **batch tiếp theo (112,113]**. Cần liên kết E113 với E111 bằng `corrects_event_id` hoặc evidence ID, cập nhật exception lifecycle của E111, rồi apply vào state. Không “chèn lại E111 vào giữa B2” mà không restatement/audit.

### 17.4. Phân biệt cập nhật giá trị và sửa báo cáo đã phát

Nếu target B2 được dùng để báo cáo nội bộ rồi E113 đến sau, phải xác định consumer nào cần restated snapshot. Với báo cáo tài chính, có thể phải giữ HOLD cho đến khi evidence được phê duyệt; checkpoint ingestion 112 không tự cho phép mở gate.

## 18. Không được diễn giải row count của target như completeness

Từ B1 tới B2:

- 6 source events → 6 target active.
- B2 cũng có 6 source events → target active **8**, không phải 12.
- B2 một UPDATE không tăng target count.
- B2 một DELETE giảm target count.
- B2 một invalid event đi quarantine.
- B2 ba new orders tăng target count.
- Revision/tombstone được giữ trong state nhưng không tính active.

Công thức kiểm chứng số active trong ví dụ:

\[
6\ (\text{active after B1})
+3\ (\text{new active O007,O008,O010})
-1\ (\text{deleted O002})
=8.
\]

Ở production, target count reconciliation cần:

1. Bảng state transitions cho từng event được áp.
2. Business key và revision sau mỗi event.
3. Định nghĩa tombstone/correction.
4. Các filter authoritative vs materialized snapshot.
5. Source-wide expected universe hoặc independent reconciliation.

Đếm `source_changes` và `current_active_orders` là **hai đại lượng khác grain**; không được buộc chúng phải bằng nhau.

## 19. Java 17: mô phỏng checkpoint, revision và retry an toàn

Chương trình Java 17 dùng **cùng 12 source events** và hai batch như phần PostgreSQL. Nó giữ event IDs, revision, tombstone, quarantine và checkpoint, đồng thời kiểm tra bộ kết quả vàng. Các bản sao `Map` trước khi áp batch giúp mô phỏng rollback khi validation thất bại.

**Giới hạn:** thao tác trên bộ nhớ **không** bền vững qua JVM crash và không là transaction ACID trong hệ thống thực. Production cần state store, locking, transaction, outbox và source manifest.

### 19.1. Chương trình Java 17 hoàn chỉnh

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class IncrementalBoundaryExample {
    enum Op { UPSERT, DELETE }

    record Event(
        long seq, String id, String orderId, int rev,
        Op op, String amountRaw,
        Instant eventTime, Instant commitTime
    ) {}

    record Ref(Op op, Long amount) {}

    record Batch(
        String id, long lower, long upper, int expectedCount
    ) {}

    record Row(
        int rev, boolean deleted, Long amount,
        String sourceEventId, long sourceSeq
    ) {}

    record BatchResult(
        String id, long lower, long upper,
        int sourceCount, int applied, int quarantine
    ) {}

    static Instant time(String hhmmss) {
        return Instant.parse(
            "2026-12-09T" + hhmmss + "Z"
        );
    }

    static Event e(
        long seq, String id, String order,
        int rev, Op op, String amount,
        String eventTime, String commitTime
    ) {
        return new Event(
            seq,id,order,rev,op,amount,
            time(eventTime),time(commitTime)
        );
    }

    static List<Event> source() {
        return List.of(
            e(101,"E101","O001",1,Op.UPSERT,"100000",
                "09:01:00","10:00:01"),
            e(102,"E102","O002",1,Op.UPSERT,"200000",
                "09:02:00","10:00:02"),
            e(103,"E103","O003",1,Op.UPSERT,"300000",
                "09:03:00","10:00:03"),
            e(104,"E104","O004",1,Op.UPSERT,"400000",
                "09:04:00","10:00:04"),
            e(105,"E105","O005",1,Op.UPSERT,"500000",
                "09:05:00","10:00:05"),
            e(106,"E106","O006",1,Op.UPSERT,"600000",
                "09:06:00","10:00:06"),
            e(107,"E107","O003",2,Op.UPSERT,"330000",
                "09:10:00","10:00:07"),
            e(108,"E108","O007",1,Op.UPSERT,"700000",
                "09:07:00","10:00:08"),
            e(109,"E109","O002",2,Op.DELETE,null,
                "09:14:00","10:00:09"),
            e(110,"E110","O008",1,Op.UPSERT,"800000",
                "08:45:00","10:00:10"),
            e(111,"E111","O009",1,Op.UPSERT,"oops",
                "09:18:00","10:00:11"),
            e(112,"E112","O010",1,Op.UPSERT,"1000000",
                "09:19:00","10:00:12")
        );
    }

    static Map<String,Ref> reference() {
        Map<String,Ref> r = new HashMap<>();
        r.put("O001#1",new Ref(Op.UPSERT,100000L));
        r.put("O002#1",new Ref(Op.UPSERT,200000L));
        r.put("O003#1",new Ref(Op.UPSERT,300000L));
        r.put("O004#1",new Ref(Op.UPSERT,400000L));
        r.put("O005#1",new Ref(Op.UPSERT,500000L));
        r.put("O006#1",new Ref(Op.UPSERT,600000L));
        r.put("O003#2",new Ref(Op.UPSERT,330000L));
        r.put("O007#1",new Ref(Op.UPSERT,700000L));
        r.put("O002#2",new Ref(Op.DELETE,null));
        r.put("O008#1",new Ref(Op.UPSERT,800000L));
        r.put("O009#1",new Ref(Op.UPSERT,900000L));
        r.put("O010#1",new Ref(Op.UPSERT,1000000L));
        return Map.copyOf(r);
    }

    static String reason(Event e, Map<String,Ref> refs) {
        if (e.id() == null || e.id().isBlank()) {
            return "INVALID_EVENT_ID";
        }
        if (e.orderId() == null
            || !e.orderId().matches("O[0-9]{3}")) {
            return "INVALID_ORDER_ID";
        }
        if (e.rev() < 1 || e.op() == null) {
            return "INVALID_REVISION_OR_OPERATION";
        }

        Long amount = null;
        if (e.op() == Op.UPSERT) {
            if (e.amountRaw() == null
                || !e.amountRaw().matches("[0-9]{1,12}")) {
                return "INVALID_AMOUNT_FORMAT";
            }
            amount = Long.valueOf(e.amountRaw());
            if (amount <= 0) return "NON_POSITIVE_AMOUNT";
        } else if (e.amountRaw() != null) {
            return "DELETE_HAS_AMOUNT";
        }

        Ref ref = refs.get(
            e.orderId() + "#" + e.rev());
        if (ref == null) {
            return "REFERENCE_NOT_FOUND";
        }
        if (ref.op() != e.op()) {
            return "OPERATION_MISMATCH";
        }
        if (e.op() == Op.UPSERT
            && !amount.equals(ref.amount())) {
            return "AMOUNT_REFERENCE_MISMATCH";
        }
        if (e.op() == Op.DELETE
            && ref.amount() != null) {
            return "INVALID_DELETE_REFERENCE";
        }
        return null;
    }

    static final class Engine {
        long checkpoint = 100;
        Map<String,Row> state = new LinkedHashMap<>();
        Map<String,String> processed = new LinkedHashMap<>();
        Map<String,String> quarantine = new LinkedHashMap<>();
        Map<String,BatchResult> completed =
            new LinkedHashMap<>();

        void apply(
            Batch b, List<Event> source, Map<String,Ref> refs
        ) {
            BatchResult prior = completed.get(b.id());
            if (prior != null) {
                if (prior.lower() != b.lower()
                    || prior.upper() != b.upper()
                    || prior.sourceCount() != b.expectedCount()
                    || checkpoint < b.upper()) {
                    throw new IllegalStateException(
                        "Committed batch contract conflict");
                }
                System.out.println(
                    b.id() + " ALREADY_COMMITTED NO_OP");
                return;
            }
            if (checkpoint != b.lower()) {
                throw new IllegalStateException(
                    "Checkpoint mismatch");
            }

            List<Event> range = source.stream()
                .filter(x -> x.seq() > b.lower()
                    && x.seq() <= b.upper())
                .sorted(Comparator.comparingLong(Event::seq))
                .toList();

            if (range.size() != b.expectedCount()) {
                throw new IllegalStateException(
                    "Source/manifest count mismatch");
            }

            Map<String,Row> nextState =
                new LinkedHashMap<>(state);
            Map<String,String> nextProcessed =
                new LinkedHashMap<>(processed);
            Map<String,String> nextQuarantine =
                new LinkedHashMap<>(quarantine);
            Map<String,BatchResult> nextCompleted =
                new LinkedHashMap<>(completed);
            Set<Long> seenSeq = new HashSet<>();
            Set<String> seenId = new HashSet<>();
            int applied = 0;
            int held = 0;

            for (Event ev : range) {
                if (!seenSeq.add(ev.seq())
                    || !seenId.add(ev.id())
                    || nextProcessed.containsKey(ev.id())) {
                    throw new IllegalStateException(
                        "Duplicate source event");
                }
                String problem = reason(ev,refs);
                if (problem != null) {
                    nextProcessed.put(ev.id(),"QUARANTINED");
                    nextQuarantine.put(ev.id(),problem);
                    held++;
                    continue;
                }

                Row old = nextState.get(ev.orderId());
                int priorRev = old == null ? 0 : old.rev();
                if (ev.rev() != priorRev+1) {
                    throw new IllegalStateException(
                        "Revision discontinuity: "
                        + ev.orderId());
                }
                boolean deleted = ev.op() == Op.DELETE;
                Long amount = deleted
                    ? null : Long.valueOf(ev.amountRaw());

                nextState.put(ev.orderId(),
                    new Row(
                        ev.rev(),deleted,amount,
                        ev.id(),ev.seq()));
                nextProcessed.put(ev.id(),"APPLIED");
                applied++;
            }

            if (applied+held != range.size()) {
                throw new IllegalStateException(
                    "Row conservation failure");
            }

            nextCompleted.put(b.id(),
                new BatchResult(
                    b.id(),b.lower(),b.upper(),
                    range.size(),applied,held));

            // Commit in memory only, not crash-safe ACID.
            state = nextState;
            processed = nextProcessed;
            quarantine = nextQuarantine;
            completed = nextCompleted;
            checkpoint = b.upper();

            System.out.printf(
                Locale.ROOT,
                "%s source=%d applied=%d held=%d"
                + " checkpoint=%d active=%d sum=%d%n",
                b.id(),range.size(),applied,held,
                checkpoint,activeCount(),activeAmount());
        }

        int activeCount() {
            return (int) state.values().stream()
                .filter(x -> !x.deleted()).count();
        }

        int tombstoneCount() {
            return (int) state.values().stream()
                .filter(Row::deleted).count();
        }

        long activeAmount() {
            return state.values().stream()
                .filter(x -> !x.deleted())
                .mapToLong(x -> x.amount())
                .reduce(0L,Math::addExact);
        }

        void verifyFinal() {
            if (checkpoint != 112
                || completed.size() != 2
                || processed.size() != 12
                || quarantine.size() != 1
                || !"INVALID_AMOUNT_FORMAT".equals(
                    quarantine.get("E111"))
                || activeCount() != 8
                || tombstoneCount() != 1
                || activeAmount() != 4430000L) {
                throw new IllegalStateException(
                    "Golden final state mismatch");
            }
            Row deleted = state.get("O002");
            Row revised = state.get("O003");
            if (deleted == null || !deleted.deleted()
                || deleted.rev() != 2
                || revised == null || revised.deleted()
                || revised.rev() != 2
                || revised.amount() != 330000L
                || state.containsKey("O009")) {
                throw new IllegalStateException(
                    "Invalid revision, tombstone or quarantine");
            }
        }

        String fingerprint() {
            return checkpoint + ":" + state.toString()
                + ":" + processed.toString()
                + ":" + quarantine.toString()
                + ":" + completed.toString();
        }
    }

    public static void main(String[] args) {
        List<Event> log = source();
        Map<String,Ref> refs = reference();

        Set<Long> positions = new HashSet<>();
        Set<String> ids = new HashSet<>();
        for (Event x : log) {
            if (!positions.add(x.seq())
                || !ids.add(x.id())) {
                throw new IllegalStateException(
                    "Source position/event collision");
            }
        }

        Batch b1 = new Batch("B1",100,106,6);
        Batch b2 = new Batch("B2",106,112,6);

        Engine engine = new Engine();
        engine.apply(b1,log,refs);
        engine.apply(b2,log,refs);
        engine.verifyFinal();

        String beforeRetry = engine.fingerprint();
        engine.apply(b1,log,refs);
        engine.apply(b2,log,refs);
        if (!beforeRetry.equals(engine.fingerprint())) {
            throw new IllegalStateException(
                "Retry changed committed state");
        }

        Event late = log.stream()
            .filter(x -> x.id().equals("E110"))
            .findFirst().orElseThrow();
        if (late.seq() != 110
            || !late.eventTime().isBefore(
                time("09:00:00"))) {
            throw new IllegalStateException(
                "Late event test changed");
        }

        System.out.println(
            "FINAL checkpoint=" + engine.checkpoint
            + " events=" + engine.processed.size()
            + " quarantine=" + engine.quarantine.size()
            + " active=" + engine.activeCount()
            + " tombstones=" + engine.tombstoneCount()
            + " sum=" + engine.activeAmount());
        System.out.println("Golden tests PASS");
    }
}
~~~

### 19.2. Kết quả mong đợi

~~~text
B1 source=6 applied=6 held=0 checkpoint=106
   active=6 sum=2100000

B2 source=6 applied=5 held=1 checkpoint=112
   active=8 sum=4430000

B1 ALREADY_COMMITTED NO_OP
B2 ALREADY_COMMITTED NO_OP

FINAL checkpoint=112 events=12 quarantine=1
      active=8 tombstones=1 sum=4430000
Golden tests PASS
~~~

Output của chương trình có thể nằm một dòng cho mỗi batch; cách xuống dòng trên chỉ để minh họa các trường. Không có bất kỳ record O009 nào trong active state, nhưng event E111 vẫn được ghi trong quarantine.

### 19.3. Những giới hạn phải nhớ

- Đây là mô phỏng trên **bộ nhớ một tiến trình**, không bảo vệ qua crash, process restart hoặc concurrent writers.
- `processed`/`quarantine` chỉ bền vững trong JVM hiện tại. Production cần database transaction, durable idempotency ledger và publisher outbox.
- Source cursor giả định commit-ordered, đáng tin và immutable; production phải chứng minh thuộc tính từ source/log, không suy từ kiểu BIGINT.
- Revision ở demo bắt đầu 1 và tăng liên tiếp. Với snapshot bootstrap giữa lịch sử, cần initial state/revision và CDC handoff có proof.
- Reference được giả định đã FINAL. Nếu thiếu reference service thì phải HOLD/ERROR_EVALUATING, không tự chuyển sang REFERENCE_NOT_FOUND.
- Source amount là VND nguyên dưới 12 chữ số; Java dùng `long` chính xác và `Math.addExact`. Với tiền có thập phân, đa currency hoặc phạm vi vượt long cần decimal + currency + rounding contract.
- Không có hệ thống settlement bên ngoài; retry NO_OP ở đây **không chứng minh external exactly-once delivery**.

## 20. Dashboard và SLI/SLO của nạp tăng dần

### 20.1. Vì sao không chỉ có một nhãn SUCCESS?

Một batch có thể được **ghi nhận đầy đủ vào event ledger**, nhưng vẫn chứa dữ liệu chưa được phép công bố. Báo cáo sau hai lần nạp nên hiện đồng thời:

~~~text
DATA PRODUCT: ORDERS_CDC
SOURCE SNAPSHOT: orders-demo-v1
BOUNDARY CONVENTION: (lower,upper]

B1 (100,106]  expected=6, read=6, applied=6, held=0
B2 (106,112]  expected=6, read=6, applied=5, held=1
SOURCE EVENTS ACCOUNTED = 12/12
PERSISTED CHECKPOINT = 112
ACTIVE BUSINESS ORDERS = 8
TOMBSTONES = 1
ACTIVE AMOUNT VND = 4430000
UNRESOLVED = E111 INVALID_AMOUNT_FORMAT

INGESTION = COMMITTED
FINANCE PUBLICATION = HOLD_PENDING_BUSINESS_REVIEW
~~~

Hai trạng thái cuối **không mâu thuẫn**: cursor ingestion xác nhận nguồn đã được phân loại, còn quyết định Finance phải xét hard gates và bằng chứng nghiệp vụ.

### 20.2. Metric có grain và mẫu số

| SLI | Định nghĩa | Ý nghĩa |
|---|---|---|
| `batch_success_rate` | COMMITTED / eligible planned batches | Độ ổn định chạy batch |
| `source_window_coverage` | (applied + quarantined + skipped) / expected source events | Đủ nguồn theo manifest |
| `quarantine_rate` | Quarantined / physical source events | Số bất thường đầu vào |
| `checkpoint_mismatch_count` | Batch attempts có checkpoint khác lower | Gap/overlap |
| `revision_gap_count` | Events thiếu revision nối tiếp | Consistency của target |
| `tombstone_apply_rate` | Deletes đã xử lý / eligible deletes | Không giữ state đã xóa |
| `idempotent_retry_rate` | Committed batch retries NO_OP / legitimate retries | Không tạo side effect lặp |
| `commit_to_ingest_p95` | P95 nguồn commit tới ingestion | Độ trễ pipeline |
| `event_to_publish_p95` | P95 business event tới công bố | Timeliness của consumer |
| `late_restatement_count` | Số cohorts đã sửa vì late data | Kiểm toán lịch sử |
| `quarantine_age_p95` | P95 tuổi exceptions chưa đóng | SLA khắc phục |
| `state_reconciliation_delta` | Amount/row mismatch theo key có chứng cứ | Accuracy và consistency |

**Không lấy hiệu `upper-lower` làm số records đang chờ** nếu source offset/LSN không liền nhau hoặc biểu diễn vị trí byte. Với nhiều partitions, báo SLI theo từng partition trước khi tổng hợp.

### 20.3. Mục tiêu dịch vụ minh họa

Một data product có thể đặt: 100% committed batches có manifest/ledger/checkpoint hợp lệ; 0 batch tiến checkpoint khi source count còn thiếu hoặc disposition chưa ghi bền vững; 0 bản cùng event/revision bị áp hai lần; 100% quarantined source events có owner, reason và replay path; ≥99,9% source changes được áp hoặc durable-quarantine trong 15 phút theo hợp đồng. Những mục tiêu này **không phải ngưỡng mặc định ngành**, cần phê duyệt theo mức độ trọng yếu.

### 20.4. Không đánh giá quality chỉ trên accepted subset

Nếu chỉ giữ 8 active orders và tuyên bố “8/8 hợp lệ”, hệ thống đã bỏ E111, E109 DELETE và những khác biệt theo event time ra khỏi mẫu số. Cần theo dõi **source manifest, physical events, dispositions, active/tombstone state, evidence coverage và publication gates** cùng nhau.

## 21. Runbook xử lý sự cố ranh giới

1. Xác định stream/partition, batch ID, lower/upper, source snapshot, manifest và owner.
2. Không tự xóa raw, xóa batch result hoặc sửa checkpoint trước khi chụp chứng cứ.
3. Xác minh cursor là **commit-ordered source position**, không phải counter gán lúc transaction bắt đầu.
4. So predicate biên: `>lower AND <=upper` có thống nhất với lần nạp trước không?
5. Xác minh E106 thuộc B1 và E107 thuộc B2, có bị đọc/lọc sai ở biên không?
6. Đối chiếu nguồn với manifest độc lập và source visibility/finality.
7. Kiểm tra checkpoint có cập nhật **cùng transaction** với target, ledger, quarantine không.
8. Phân loại mọi event vào APPLIED/QUARANTINED/SKIPPED có reason và evidence.
9. Kiểm tra business key, revision continuity, tombstones, updates và deletes.
10. Đọc riêng event time, source commit position, ingest time và publish time.
11. Phân biệt source/reference outage với payload invalid hoặc reference-not-found.
12. Đối soát target state theo business keys và amount, không chỉ COUNT(source)=COUNT(target).
13. Chọn retry same batch, replay có idempotency, backfill snapshot hoặc authorized correction.
14. Giữ as-was-known và restated reports nếu consumer từng sử dụng số liệu sai.
15. Revalidate sáu chiều chất lượng và permission/publication gates.
16. Đóng incident có root cause, owner, ảnh hưởng, version và regression tests.

### 21.1. Lỗi dùng event time làm cursor

E110 có event time 08:45, nhưng source commit seq110. Nếu sau B1 lấy `event_at > MAX(event_at)` (09:06), E110 sẽ **không được đọc**. Sửa bằng commit-ordered cursor và xử lý restatement của cohort event-time cũ, có audit.

### 21.2. Lỗi hai biên cùng đóng

Nếu B2 dùng `source_commit_seq>=106 AND source_commit_seq<=112`, E106 có ở cả B1 và B2. Dùng `>106` theo hợp đồng, giữ idempotency ledger để kiểm tra retries; không tự dùng `DISTINCT order_id` che legitimate revisions.

### 21.3. Lỗi xem DELETE là missing amount

E109 `operation=DELETE` có amount=NULL **đúng hợp đồng tombstone**. Nếu loại event vì amount NULL, O002 vẫn ở target với amount200000; tổng tiền active sẽ sai **+200.000 VND**. UPSERT yêu cầu amount positive, DELETE yêu cầu amount NULL.

### 21.4. Lỗi tiến checkpoint trước khi ghi quarantine

Nếu B2 đã tiến checkpoint112 nhưng crash trước khi ghi durable quarantine E111, lần nạp sau bắt đầu >112 và E111 **mất vĩnh viễn** khỏi audit. Đảm bảo atomic commit target, processed ledger, quarantine, batch result và checkpoint. External sinks phải có outbox/idempotent consumer.

## 22. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| `BETWEEN` trên hai cửa sổ thời gian liền kề | Trùng bản ở ranh giới | Dùng `[start,end)` |
| B2 dùng `>=last_seq` | Event cuối B1 bị đọc lặp | Dùng `>last_seq AND <=upper` |
| Chỉ lưu timestamp khi nhiều rows cùng timestamp | Mất các rows ở cùng thời điểm | Composite cursor có hợp đồng hoặc CDC offset |
| Gọi sequence cấp khi BEGIN là commit cursor | Transaction commit sau bị bỏ | Commit-ordered LSN/offset thật |
| Một scalar offset cho nhiều partitions | Thiếu sự kiện partition khác | Vector per-partition |
| Upper boundary thay khi đang chạy | Batch không thể tái lập | Chốt upper và snapshot |
| Expected count tính từ chính stage | Kiểm tra vòng tròn không có bằng chứng | Manifest/source evidence độc lập |
| Checkpoint tiến trước ledger/quarantine | Mất data khi crash | Transactional commit |
| Cast amount trước khi kiểm tra grammar | Invalid làm lỗi toàn batch | Guarded parse, quarantine |
| Loại mọi amount NULL | DELETE bị bỏ qua | Operation-specific validity |
| Xóa cả tombstone/revision | Không biết state trước correction | Giữ version và delete marker |
| Coi UPDATE là INSERT mới | Duplicates và tổng tiền sai | Business key/revision-aware merge |
| So COUNT(target) với COUNT(source events) | Cảnh báo mất giả | State-transition reconciliation |
| Lạm dụng `SELECT DISTINCT` | Che legitimate revisions/conflicts | Event ID và immutable ledger |
| Last-write-wins không có sequence contract | Stale value ghi đè | Revision/version gates |
| Lookback rồi tuyên bố tuyệt đối không mất | Backdated data ngoài lookback bị bỏ | CDC/full reconciliation |
| Bỏ quarantined khỏi dashboard | Score đẹp giả | Theo dõi raw/held/published |
| Reference outage bị ghi thành lỗi dữ liệu | Đánh giá sai nguồn | ERROR_EVALUATING / retry |
| Log retention hết hạn nhưng nhảy checkpoint | Data-loss vĩnh viễn | Snapshot/backfill/rebaseline |
| Retry với batch ID cũ nhưng manifest mới | Mất tính tái lập | Immutable batch contract |
| COMMITTED đồng nghĩa PUBLISHED | Critical DQ issues bị bỏ qua | Separate publication gate |
| Không kiểm soát external side effects | Retry gọi API hai lần | Transactional outbox và idempotent sink |
| Không version hóa restatement | Lịch sử quyết định biến mất | Lưu as-was-known/restated |

## 23. Bài tập thực hành có lời giải

### Bài tập A — Tìm đúng khoảng cursor

Sau B1 checkpoint=106, upper đã chốt của B2=112. Chọn điều kiện `WHERE` để B2 chỉ đọc thay đổi chưa xử lý.

**Lời giải:** `source_commit_seq >106 AND source_commit_seq<=112`. Tập là 107,108,109,110,111,112, đúng **6 source events**. Nếu dùng `>=106` sẽ lấy lại E106.

### Bài tập B — Một timestamp đúng ranh giới ngày

Hai cửa sổ UTC là ngày 09/12 và 10/12. Event có `event_at=2026-12-10T00:00:00Z` thuộc cửa sổ nào khi dùng `[start,end)`?

**Lời giải:** Thuộc **cửa sổ ngày 10/12**, không thuộc 09/12. SQL dùng `event_at>=start AND event_at<end`. Dùng BETWEEN trên hai kỳ sẽ trùng bản đúng nửa đêm.

### Bài tập C — Timestamp equality trong phân trang

Ba rows cùng `updated_at=10:00:00`. Lần đọc trước chỉ xử lý row đầu, rồi lưu watermark đúng 10:00:00.

**Lời giải:** Lần sau dùng `updated_at>10:00:00` sẽ bỏ hai rows còn lại. Cần cursor composite có thứ tự `(updated_at,stable_id)` và checkpoint cả hai phần, hoặc commit-order CDC offset. Nếu timestamp có thể bị backdate sau commit thì composite cursor đơn thuần vẫn không đủ bảo đảm.

### Bài tập D — Tính số source events theo manifest

B1 có sáu rows 101–106; B2 có sáu rows 107–112. Chúng là hai khoảng liền kề không chồng lấn.

**Lời giải:** Tổng **12 source events**. Không dùng số rows của current-state target làm denominator vì source có cả UPDATE và DELETE.

### Bài tập E — Đọc event time cũ

E110 có `event_at=08:45` và `source_commit_seq=110`. Có phải nạp E110 vào B1 vì event time sớm hơn các rows B1?

**Lời giải:** Không. Nó thuộc **B2** bởi cursor commit 110. Nếu báo cáo theo event time 08:00–09:00 đã chốt, cần quản lý restatement sau khi E110 được nhận.

### Bài tập F — Đếm những bản được áp trong B2

B2 có E107 update, E108 insert, E109 DELETE, E110 insert, E111 invalid, E112 insert.

**Lời giải:** **5 APPLIED**, **1 QUARANTINED** trên 6 source events. E109 DELETE là applied hợp lệ; E111 phải được ghi reason/durable quarantine.

### Bài tập G — State count sau UPDATE, INSERT, DELETE

B1 có sáu active orders. B2 thêm ba orders mới, xóa O002 và update O003.

**Lời giải:** Active count = \(6+3-1=\mathbf{8}\). UPDATE không làm thêm logical order; O009 invalid không được thêm vào target.

### Bài tập H — Đối soát tổng tiền

B1 active amount 2.100.000 VND. B2 sửa O003 tăng 30.000, thêm O007 700.000, xóa O002 200.000, thêm O008 800.000, thêm O010 1.000.000.

**Lời giải:** \(2\,100\,000+30\,000+700\,000-200\,000+800\,000+1\,000\,000=\mathbf{4\,430\,000}\) VND.

### Bài tập I — DELETE có amount NULL

E109 có operation DELETE, revision2, amount=NULL. Có nên xếp vào lỗi missing amount không?

**Lời giải:** **Không** theo contract của bài. Đây là tombstone hợp lệ. UPSERT mới yêu cầu amount nguyên dương. Phải giữ revision2 và loại O002 khỏi active target.

### Bài tập J — Quarantine và checkpoint

E111 invalid nhưng durable quarantine đã được ghi, row accounting khớp và tất cả metadata ghi trong cùng database transaction. Có thể checkpoint tiến tới 112 không?

**Lời giải:** **Có điều kiện**, vì contract cho phép tiến ingestion sau khi ghi disposition bền vững cho tất cả source events. Nhưng **không** đồng nghĩa Finance có thể publish dữ liệu có critical exception chưa giải quyết. Nếu E111 bị mất khỏi cả target và quarantine thì checkpoint **không được** tiến.

### Bài tập K — Revision gap

E107 có revision4, trong khi target O003 đang ở revision1. Có được áp do amount mới khớp reference?

**Lời giải:** Không. Revision2/3 đang thiếu hoặc source sequencing không đúng. Cần xác minh bằng chứng và chặn/hold batch, không dùng last-write-wins để ghi đè.

### Bài tập L — Sequence gán khi transaction bắt đầu

T1 được ID101 nhưng commit sau T2 ID102. Consumer đọc 102, commit checkpoint102 khi T1 chưa visible.

**Lời giải:** T1 ID101 có thể bị bỏ vĩnh viễn. ID auto-increment được gán trước commit không đủ là **commit-order cursor**. Cần log/LSN có commit visibility hoặc snapshot/overlap/reconciliation đáng tin.

### Bài tập M — Nhiều partitions

Kafka partition A checkpoint300, partition B checkpoint517. Có thể lưu scalar checkpoint517 cho cả stream không?

**Lời giải:** Không. Lưu vector theo partition/epoch và xử lý rebalance đúng quy tắc; offset chỉ có thứ tự trong partition. Không được so trực tiếp offset A với B như một dòng thời gian chung.

### Bài tập N — Retry batch đã commit

B2 COMMITTED, checkpoint112, processed ledger có đủ 12 events, quarantine có E111. Job nhận tín hiệu timeout và chạy lại B2.

**Lời giải:** Phải kiểm tra **cùng batch ID, source snapshot, range, count và rule version**, rồi trả NO_OP. Ledger/target/quarantine và external effects không được tăng thêm. Nếu batch ID trùng mà policy/manifest đổi thì không coi là identical retry.

### Bài tập O — Source retention gap

CDC log chỉ giữ 7 ngày, pipeline nghỉ 10 ngày; earliest available offset đã vượt checkpoint cũ.

**Lời giải:** Không nhảy cursor lên hiện tại rồi ghi SUCCESS. Đánh dấu `DATA_LOSS_RISK`, HOLD các quyết định cần completeness, dùng snapshot/bootstrap hoặc backfill/reconciliation có chứng cứ và audit.

### Bài tập P — Reference có giá trị đúng nhưng raw invalid

E111 amount=`oops` và reference O009 rev1 amount=900000.

**Lời giải:** Giữ E111 raw bất biến; phân loại `INVALID_AMOUNT_FORMAT` vào durable quarantine. Nếu source phát correction hợp pháp ở commit seq mới, xử lý trong batch mới và liên kết correction với E111. Không chép 900000 vào raw rồi gọi là producer đã gửi đúng.

### Bài tập Q — Chỉ đếm target active thay cho source completeness

Một dashboard có tám active orders sau B2 và báo đã xử lý 8/8 events đúng format.

**Lời giải:** Sai grain. Nguồn có **12 events**, gồm **11 applied +1 quarantined**; target có tám active orders và một tombstone. Không dùng `8/8` để che E111, DELETE hoặc những bản chưa được source manifest xác minh.

### Bài tập R — Chọn thời gian cho SLO

E110 có event time08:45, commit10:00:10 và được pipeline nạp ngay sau commit. Có thể event-to-publish latency cao nhưng commit-to-ingest latency thấp không?

**Lời giải:** Có. Event time phản ánh lúc nghiệp vụ diễn ra; commit time phản ánh lúc thay đổi trở nên khả dụng trên source log. Hai độ trễ khác nhau và cần hai SLO nếu consumer quan tâm cả tính kịp thời của nguồn lẫn của pipeline.

### Bài tập S — Expected count bị tính từ chính stage

Một ETL tính expected source count bằng `SELECT COUNT(*) FROM stage`, rồi so lại với `COUNT(stage)`.

**Lời giải:** Đây là phép so vòng tròn; 100% match không chứng minh source completeness. Cần manifest/source log evidence độc lập theo snapshot/range, có thể kèm transaction/identity proof.

### Bài tập T — Checkpoint trước batch không đúng

B2 có lower106 nhưng checkpoint thực tế105 do B1 chưa hoàn tất. Có nên tự đổi B2 lower thành105 để job chạy tiếp không?

**Lời giải:** Không. Phải HOLD B2 và kiểm tra B1/state continuity. Sửa plan không có source snapshot/approval có thể tạo overlap/gap. Hoàn tất hoặc tái xử lý B1 rồi mới cho B2 theo kế hoạch đúng.

## 24. Golden tests và checklist vận hành

### 24.1. Bộ kiểm thử hồi quy

| Test | Đầu vào | Kết quả kỳ vọng |
|---|---|---|
| Half-open time | Event đúng 10/12 00:00 UTC | Chỉ thuộc ngày 10/12 |
| B1 interval | (100,106] | 6 rows, seq101..106 |
| B2 interval | (106,112] | 6 rows, seq107..112 |
| Equality boundary | Seq106 | Chỉ B1 |
| First next event | Seq107 | Chỉ B2 |
| Inclusive bug | B2 `>=106` | 7 rows, phát hiện overlap |
| Same timestamp paging | Nhiều IDs cùng updated_at | Không mất khi cursor đủ tie-breaker |
| Commit late vs assigned ID | Seq nhỏ commit sau checkpoint lớn | Phải chặn phương pháp cursor sai |
| Backdated event time | E110 08:45, commit seq110 | Được nạp vào B2 |
| Expected manifest | Count B1/B2 | 6 và 6 |
| Applied count | B1/B2 | 6 và 5 |
| Quarantine count | E111 invalid | B2=1, có reason |
| Source row conservation | 12 events | 11 APPLIED + 1 QUARANTINED |
| UPDATE revision | E107 O003 rev2 | Amount330000, không tăng order count |
| DELETE tombstone | E109 O002 rev2 | Deleted flag và NULL amount |
| Late insert | E110 O008 | Active row tồn tại |
| Invalid insert | E111 O009 | Không active, giữ quarantine |
| Final checkpoint | B1 rồi B2 | 112 |
| Active target count | Sau B2 | 8 |
| Tombstone count | Sau B2 | 1 |
| Active amount sum | Sau B2 | 4.430.000 VND |
| Retry both batches | Same IDs/ranges/versions | NO_OP, không đổi counts/state |
| Checkpoint mismatch | B2 lower106 nhưng checkpoint105 | Block |
| Manifest mismatch | Expected7, actual6 | Block |
| Revision gap | O003 incoming rev4 sau rev1 | Block/HOLD, không overwrite |
| Reference unavailable | Query timeout | ERROR_EVALUATING, không nhầm missing |
| Event ID duplicate | Two source events same ID | Vi phạm hoặc replay phân loại, không double-apply |
| Out-of-order correction | New commit position | Versioned correction/restatement |
| Source retention gap | Cursor quá cũ | Snapshot/backfill/reconcile |
| Multi-partition offsets | A300, B517 | Vector positions |
| Crash after partial stage | Target/ledger incomplete | Rollback, checkpoint không tiến |
| External outbox replay | Same logical event | No duplicate external side effects |
| Publication gate | E111 unresolved | Finance HOLD dù ingest COMMITTED |
| Full rerun | Same source/manifest/rule/reference | Cùng metrics và decisions |

### 24.2. Checklist trước triển khai

- [ ] Đã chốt stream, partition, owner, consumer và mục đích sử dụng.
- [ ] Biết rõ source cursor có thứ tự commit/visibility hoặc có phương pháp bù đáng tin.
- [ ] Phân biệt event time, commit time, ingestion time và event-time watermark.
- [ ] Mọi query dùng thống nhất `[start,end)` hoặc `(lower,upper]` theo contract.
- [ ] Đã xử lý timestamp equality, pagination, tie-breaker và backdated commits.
- [ ] Upper bound được chốt trước scan, source snapshot/manifest có version.
- [ ] Kiểm tra source count, identity/position và finality từ nguồn độc lập.
- [ ] Checkpoint đang bằng lower trước khi nhận batch chưa commit.
- [ ] Có locking tránh hai writers tiến checkpoint cùng lúc.
- [ ] Có event/revision ledger và phân loại replay/conflict.
- [ ] Mọi source event có một disposition bền vững và reason khi lỗi.
- [ ] Amount/schema được validate trước cast; DELETE có rule khác UPSERT.
- [ ] Target update theo business key và revision, không đếm UPDATE như INSERT.
- [ ] Tombstone lưu revision/history nhưng không nằm trong active set.
- [ ] Reference đối chiếu độc lập, có effective time và availability status.
- [ ] Quarantine có lineage, owner, severity, SLA và correction/replay path.
- [ ] Target, audit, quarantine, batch result và checkpoint atomic hoặc có protocol tương đương.
- [ ] Retry committed batch không tạo side effect mới và xác nhận contract không đổi.
- [ ] External API/queue có idempotency/outbox, không dựa vào checkpoint để hứa exactly-once.
- [ ] Có snapshot-to-CDC handoff và kịch bản log retention gap/backfill.
- [ ] Late event được nạp theo commit cursor và restate báo cáo theo event time khi cần.
- [ ] Ingestion status và publication gate được hiển thị riêng.
- [ ] Monitor source count, applied, quarantine, active, tombstone, amount, lag, age và reason.
- [ ] SLI/SLO theo đúng grain, population, cutoff, severity và owner.
- [ ] Đã thử nghiệm boundary equality, duplicate, revision gap, source outage và retry.
- [ ] Correction được version, đối soát downstream và lưu as-was-known/restated.
- [ ] Kiểm soát đồng thời sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## Ghi nhớ

- **Không bị mất hoặc trùng ở biên là điều kiện cần, chưa đủ.** Với checkpoint=106, B2 đọc `source_commit_seq>106 AND <=112`; cần thêm manifest độc lập, source commit visibility, revision và event ledger.
- **Event time không phải CDC cursor.** E110 có event time08:45 nhưng commit seq110, nên vẫn thuộc B2; cohort theo event time có thể cần restatement.
- **Checkpoint chỉ tiến sau khi ghi nhận toàn bộ disposition.** B2 có **6 events = 5 APPLIED + 1 durable QUARANTINED**, rồi checkpoint=112; không tiến nếu mất event khỏi cả target và quarantine.
- **Current-state target khác source event log.** Sau B1 có 6 active orders; sau B2 còn **8 active**, **1 tombstone**, tổng **4.430.000 VND** vì update, delete, thêm và invalid event có tác động khác nhau.
- **Retry có idempotency; công bố có hard gate riêng.** Batch COMMITTED không đồng nghĩa Finance có quyền publish khi E111 còn invalid. Để bảo vệ dữ liệu, cần source contract, correct boundaries, snapshot/manifest, atomic checkpoint, quarantine, CDC revision/tombstone, SQL/Java tests và giám sát đủ sáu chiều DATA_QUALITY.


