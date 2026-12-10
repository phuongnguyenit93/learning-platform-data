# Khôi phục trạng thái và kiểm tra sau khi khởi động lại

## 1. Vì sao pipeline chạy lại chưa có nghĩa đã khôi phục đúng?

Một pipeline **DATA_QUALITY** đọc sự kiện bán hàng liên tục, chấm quy tắc chất lượng, gộp kết quả theo cửa sổ thời gian rồi gửi dữ liệu đã đủ điều kiện sang downstream. Lúc 10:08, một worker gặp sự cố và khởi động lại. Giao diện báo `RUNNING`, broker tiếp tục giao message. Nhưng sau vài phút, tổng doanh thu hợp lệ trên dashboard **tăng bất thường**, mặc dù nguồn không hề sinh thêm giao dịch.

Nguyên nhân có thể là:

- Worker **khôi phục con trỏ đọc** nhưng **không khôi phục trạng thái cửa sổ**, làm mất các sự kiện đã xử lý.
- Worker khôi phục trạng thái nhưng **quên những event ID đã chấm**; message giao lại trở thành giao dịch mới.
- Checkpoint cũ khiến các sự kiện được đọc lại; **sink không idempotent** nên ghi thêm lần nữa.
- Window aggregate và watermark/timer **không cùng phiên bản checkpoint**; cửa sổ đóng quá sớm hoặc không bao giờ đóng.
- Version mới của chương trình đọc state theo **schema cũ không tương thích**, dẫn đến bỏ qua hoặc diễn giải sai giá trị.
- Consumer ACK offset trước khi lưu đủ kết quả: crash khiến một phần dữ liệu **biến mất vĩnh viễn** khỏi luồng xử lý.
- Pipeline phục hồi chạy được nhưng **quality gate sau restart chưa được thực hiện**: thiếu source partition, missing expected events, stale reference hoặc unpublished outbox vẫn chưa giải quyết.

**Phục hồi thành công** không được định nghĩa là process lên lại hay kết nối broker thành công. Phải chứng minh **trạng thái logic, đầu vào, đầu ra và bằng chứng chất lượng** nhất quán tại một mốc có thể tái hiện.

Trong chương **Kiểm soát luồng**, bài này giải thích cách xây chu trình **checkpoint → crash → restore → replay → reconcile → release**, kết hợp các chiều chất lượng dữ liệu **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** thay vì chỉ kiểm tra định dạng.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **restart**, **recovery**, **reprocessing**, **replay**, **backfill** và **correction**.
2. Xác định những thành phần phải lưu đồng bộ trong checkpoint: **source positions, keyed state, deduplication, event-time timers, watermarks, rule versions và sink/output transaction state**.
3. Hiểu sự khác biệt giữa **at-least-once delivery**, **exactly-once state updates** và **exactly-once logical effect ở downstream**.
4. Thiết kế startup preflight, fencing, kiểm tra checkpoint checksum/compatibility, fallback, replay idempotency và các điều kiện **BLOCK/ALLOW**.
5. Tính toán một trường hợp phục hồi trên **12 physical receipts, 10 logical events, một checkpoint và hai cửa sổ** bằng **PostgreSQL và Java 17**.
6. Xây metric, evidence, runbook, thử tình huống crash và giải thích rủi ro khi quá trình phục hồi chỉ thành công một phần.

## 2. Thuật ngữ và ranh giới bảo đảm

### 2.1. Sáu từ thường bị nhầm lẫn

| Thuật ngữ | Ý nghĩa | Điều KHÔNG được tự suy |
|---|---|---|
| **Restart** | Tiến trình khởi chạy lại. | Không chứng minh state đã được khôi phục đúng. |
| **Restore** | Nạp một snapshot/checkpoint/savepoint đã chọn vào operator state. | Chưa chứng minh sink bên ngoài khớp snapshot. |
| **Recovery** | Restore, tiếp tục nguồn, xử lý/replay, đồng bộ output và xác minh invariant. | Không chỉ là load file checkpoint. |
| **Replay** | Đọc lại một đoạn nguồn/historical messages theo offset, version, cutoff. | Có thể gây side effect lặp nếu thiếu idempotency. |
| **Backfill** | Tái xử lý khoảng dữ liệu bị thiếu hoặc cần sửa trong lịch sử. | Không mặc nhiên là restart tại cursor mới nhất. |
| **Correction/retraction** | Phát bản điều chỉnh hợp lệ với version và semantics của consumer. | Không xóa quyết định hay dữ liệu lịch sử trước đó. |

**Checkpoint** thường là trạng thái được engine chụp theo giao thức chịu lỗi; **savepoint** thường được chủ động tạo phục vụ upgrade/migration. Đây là phân biệt khái niệm, chi tiết triển khai phụ thuộc hệ thống. **Snapshot database** hoặc **broker offset commit** đứng riêng lẻ không tự là một checkpoint đầy đủ.

### 2.2. Một checkpoint hợp lệ cần chứa những gì?

| Thành phần | Nội dung cần bảo toàn | Nếu thất lạc |
|---|---|---|
| **Source cursor** | Offset/sequence của **từng input partition**, source epoch/transaction boundary. | Mất hoặc xử lý lại không đúng phạm vi. |
| **Keyed operator state** | Counts, sums, aggregates, pending evaluations, event ID/version. | Window số đếm/tổng bị khởi tạo lại sai. |
| **Deduplication state** | Idempotency keys hoặc ledger đã được ghi bền vững. | Transport retry tạo event/bản ghi trùng. |
| **Event-time state** | Watermark, timer, window start/end, allowed lateness. | Cửa sổ đóng sai hoặc phát output trùng. |
| **Rule/config versions** | Schema/rule/policy/amount semantics tại checkpoint. | Cùng bytes cho ra outcome khác nhau mà không được ghi nhận. |
| **Reference cutoffs** | Catalog/ledger snapshot, source manifest ID và knowledge cutoff. | Replay “nhìn trước tương lai”, làm mất khả năng reproduce. |
| **Sink/output transaction state** | Pending transactions, outbox IDs, last committed revisions. | Nguồn đã tiến nhưng output thất lạc hoặc bị phát lại. |
| **Integrity metadata** | Checkpoint ID, parent/epoch, schema version, storage generation, digest, creation time. | Chọn nhầm/đọc hỏng checkpoint mà không phát hiện. |

Không nhất thiết mọi thứ nằm trong **một tệp**. Bất biến quan trọng là các thành phần trên có **ngữ nghĩa snapshot nhất quán**, với manifest và transactional boundary phù hợp. Một số hệ thống giữ dedupe ở database bền vững, số khác ở keyed state; ở cả hai cách cần chứng minh khả năng phục hồi đồng nhất với source/sink.

### 2.3. Tại sao chỉ commit offset là chưa đủ?

Giả sử:

```text
Đã đọc:   offsets 100..108
Đã lưu:   state chỉ tới offset 104
Đã commit source cursor: next_offset=109  (SAI)
Crash
Restart:  đọc từ offset 109
```

Offsets 105–108 đã bị “nhảy qua” vì checkpoint state không chứa kết quả của chúng. Consumer có thể tiếp tục chạy nhưng **mất các kết quả của bốn offsets đó**; nếu một số event tình cờ xuất hiện lại ở offsets sau thì có thể khôi phục được một phần, nhưng không phải cơ chế đảm bảo tính đầy đủ. **Mẫu số thực nhận thấp** mà `COUNT(FAIL)=0` có thể làm dashboard trông tốt hơn.

Một checkpoint đúng phải ghép **state được bảo vệ** với **con trỏ đọc tương ứng**. Đối với luồng nhiều input partitions, đây là **một vector offsets/positions**, không phải một offset duy nhất. Khi source partition thay đổi hoặc rescale, cần mapping và ownership epoch đã được thiết kế.

### 2.4. Ba mức bảo đảm cần gọi đúng tên

| Mức bảo đảm | Phạm vi | Ví dụ giới hạn |
|---|---|---|
| **At-least-once delivery** | Message có thể được giao lại sau crash. | Broker redelivery tạo 2 receipts cho một event. |
| **Exactly-once state semantics** | Với engine/protocol hỗ trợ, kết quả state được tính như mỗi source event được áp dụng một lần, kể cả khi replay. | Không tự bảo đảm một API bên ngoài cũng chỉ thực hiện một lần. |
| **Exactly-once logical effect** | Dedupe/transaction hoặc idempotent downstream khiến mỗi nghiệp vụ được phản ánh một lần. | Đòi hỏi contract trên cả nguồn, state, output và sink; không được hứa chỉ từ tên tính năng checkpoint. |

Một operator có thể có **state exactly-once** nhưng một HTTP sink đã charge tiền **hai lần** sau timeout, nếu request dùng idempotency key mới mỗi lần. Ngược lại, downstream có thể idempotent và không tạo thêm nghiệp vụ dù broker phát lại message. Luôn công bố **phạm vi** của lời hứa chịu lỗi.

### 2.5. Crash consistency và application consistency

Checkpoint có thể **hợp lệ về bytes/checksum** nhưng **sai ngữ nghĩa** vì rule version thay đổi, source manifest không còn đúng, sink revision bị lùi hoặc event identity policy khác. Vì vậy sau restore cần:

- **Kiểm tra tính toàn vẹn kỹ thuật:** checksum/digest, schema, file generation, checkpoint status, source positions.
- **Kiểm tra tính đúng nghiệp vụ:** expected population, dedupe/identity, PASS/FAIL rule results, total/checksum theo cutoff, cửa sổ và downstream effects.

Một kết quả `CHECKPOINT_READ_OK` không được đổi tên thành `DATA_QUALITY_CERTIFIED`.

## 3. Kiến trúc chịu lỗi của một pipeline kiểm soát luồng

### 3.1. Sơ đồ dữ liệu và kiểm soát

```mermaid
flowchart TD
    A["Broker/CDC source + partition offsets"] --> B["Durable ingress/inbox"]
    B --> C["Event identity + version + dedupe"]
    C --> D["Event-level DATA_QUALITY rules"]
    D --> E["Keyed window state + timers + watermark"]
    E --> F["Quality gate + window revision"]
    F --> G["Transactional outbox / checkpoint-aware sink"]
    G --> H["Idempotent downstream consumers"]
    B --> I["Checkpoint coordinator"]
    C --> I
    E --> I
    G --> I
    I --> J["Checkpoint manifest + source positions + state digest"]
    J --> K["Restore controller"]
    K --> L["Verify integrity, ownership, versions & epochs"]
    L --> M{"Startup gate"}
    M -->|"PASS"| N["Restore + replay from checkpoint offsets"]
    M -->|"BLOCK"| O["HOLD/incident + approved fallback"]
    N --> C
    N --> P["Post-restart reconciliation + source/manifest coverage"]
    P --> Q{"Recovery verified?"}
    Q -->|"YES"| R["Release consumer/publication"]
    Q -->|"NO"| O
```

**Hai ranh giới:** data plane chở payload và cập nhật state; control plane chốt checkpoint, ownership epoch, policy version, gate/evidence và recovery outcome. Khi control plane bị lỗi, không được để data plane tiếp tục xác nhận dữ liệu “đã được chứng nhận” bằng một checkpoint không kiểm tra.

### 3.2. Checkpoint atomic cần tránh “nửa mới, nửa cũ”

Xét ba phiên bản:

```text
C0: source next_offset=100, operator state rỗng
C1: source next_offset=105, state gồm e01..e05
C2: source next_offset=110, state gồm e01..e10
```

Đây là **biến thể minh họa về checkpoint đang ghi**, không phải khẳng định C2 đã được tạo trong timeline crash ở mục 4. Nếu C2 đang ghi nhưng process crash **trước khi coordinator commit C2**, hệ thống phải chọn **C1** là checkpoint cuối đã hoàn tất và replay từ offset 105. Không được lấy cursor từ C2 (`110`) kết hợp với state C1 (`5 events`).

Việc “commit” C2 phải có manifest đủ mọi state handles và source positions đã hoàn tất theo barrier/transaction protocol của hệ thống; các file tạm của C2 không được quảng bá thành checkpoint hợp lệ chỉ vì đã tồn tại trên object storage.

### 3.3. Crash xảy ra ở đâu thì điều gì có thể lặp hoặc mất?

| Vị trí crash | Nếu chỉ có xử lý ngây thơ | Bảo vệ cần có |
|---|---|---|
| Trước khi nhận source message | Worker tiếp tục đọc từ cursor. | Recovery owner/lease kiểm soát. |
| Sau khi nhận, trước khi lưu receipt | Broker redelivery có thể xảy ra. | At-least-once + durable inbox. |
| Sau khi ghi event state, trước checkpoint hoàn tất | Replay áp event lần nữa nếu state chưa được chốt. | Restore state và cursor **cùng checkpoint**, idempotency. |
| Trong lúc checkpoint đang upload | Nhầm partial checkpoint thành completed. | Atomic manifest/commit marker và checksum. |
| Sau khi output external side effect thành công, trước state/output commit | Retry gọi lại sink và tạo effect trùng. | Stable operation key, sink idempotency, reconciliation. |
| Sau DB outbox commit, trước broker ACK | Broker redelivery, outbox cũ vẫn còn. | Inbox dedupe, outbox idempotent publisher/consumer. |
| Sau checkpoint hoàn tất, trước output publish | State đã tiến nhưng sink chưa nhận kết quả. | Transactional/outbox pending output và recovery poller. |
| Sau owner failover, worker cũ vẫn chạy | Hai worker đồng thời phát cùng window revision. | Lease epoch/fencing; sink từ chối stale writer. |

**Không có một dòng lệnh “restart” tự giải quyết đủ tất cả hàng của bảng**. Cần protocol, khóa, state/version và phép kiểm hậu phục hồi rõ ràng.

### 3.4. Fencing: worker cũ không được ghi sau khi chủ mới tiếp quản

Giả sử worker A giữ epoch `41`, khi failover worker B được epoch `42`. Trong hệ thống có thể bảo vệ bằng:

```text
Writer A: (job=POS, epoch=41) -> bị từ chối ghi state/output mới
Writer B: (job=POS, epoch=42) -> được ghi nếu lease hợp lệ
```

Fencing token phải được kiểm tra **ngay tại nơi ghi tác động**: DB compare-and-swap, sink API hỗ trợ epoch hoặc transactional ownership. Việc A thấy “lease hết” trong bộ nhớ không đủ bảo đảm A sẽ không hoàn thành một HTTP request cũ. Với external API không hỗ trợ fencing, vẫn cần **stable business idempotency** và đối soát hậu quả.

### 3.5. State TTL: bộ nhớ dedupe cần tồn tại lâu đến mức nào?

Một event `e02` có thể xuất hiện lại do:

- Broker redelivery sau crash.
- Rebalance consumer partition.
- Producer retry lâu.
- Manual redrive từ DLQ.
- Historical backfill sau nhiều ngày.

Nếu dedupe state TTL chỉ 30 giây mà replay sau 5 phút, e02 có thể bị coi là sự kiện mới. Vì vậy TTL cần dựa trên **source retention, replay horizon, allowed lateness, khả năng redrive và nghĩa business identity**. Không cần giữ mọi event mãi trong RAM: có thể chuyển sang durable idempotency ledger, compacted state, state backend TTL, tombstone hoặc batch-specific archive với retention được duyệt. **Dedupe TTL hết hạn** phải là rủi ro được ghi nhận/kiểm soát, không phải một “optimization” vô hình.

## 4. Golden dataset: một checkpoint và hai cửa sổ 5 phút

Chúng ta dùng một bài toán **đơn giản hóa một Kafka partition**, với offset liên tiếp **100–111**. Hệ thống thật có thể có nhiều partition, offset gaps/transactions/compaction; **không tự áp giả định offset liên tiếp cho production**.

### 4.1. Hợp đồng dữ liệu

| Thuộc tính | Giá trị minh họa |
|---|---|
| `source_system` / `tenant_id` | `POS` / `training` |
| `business_date` / time zone | 09/12/2026, UTC |
| Source event ID/version | `e01–e10`, `v1` |
| Processing grain | Một logical `SALE` event theo ID/version đã xác minh |
| Rule | `SALE_AMOUNT_VALIDITY v1`: amount không null và `>=0` |
| Windows | W0 `[10:00,10:05)`, W1 `[10:05,10:10)` theo event time |
| Expected manifest | W0: e01–e05, W1: e06–e10, đã được nguồn xác nhận |
| Source cursor | `next_offset` = offset của **record kế tiếp** cần đọc |
| Checkpoint C1 | Sau offset 104, `next_offset=105` |
| Crash | Sau khi worker xử lý offset 108 nhưng **chưa checkpoint tiếp** |
| Restart | Restore C1 rồi replay từ offset 105 |

Không lẫn **offset kế tiếp 105** với “đã xử lý offset 105”. C1 đã bao phủ offsets `100,101,102,103,104`; thứ cần đọc đầu tiên sau restore là **105**.

### 4.2. Bảng 12 physical receipts

| Offset | Event ID | Event time UTC | Amount VND | Ghi chú |
|---:|---|---|---:|---|
| 100 | e01 | 10:00:15 | 100 | W0, PASS |
| 101 | e02 | 10:01:05 | 200 | W0, PASS |
| 102 | e03 | 10:02:00 | 50 | W0, PASS |
| 103 | e04 | 10:03:30 | **−20** | W0, FAIL `NEGATIVE_SALE_AMOUNT` |
| 104 | e05 | 10:04:40 | 150 | W0, PASS |
| 105 | e06 | 10:05:10 | 80 | W1, PASS |
| 106 | e07 | 10:06:10 | 120 | W1, PASS |
| 107 | e08 | 10:07:00 | **NULL** | W1, FAIL `MISSING_AMOUNT` |
| 108 | e09 | 10:08:00 | 90 | W1, PASS |
| 109 | e10 | 10:09:40 | 110 | W1, PASS |
| 110 | e02 | 10:01:05 | 200 | **Verified redelivery** của e02 (v1, cùng payload) |
| 111 | e09 | 10:08:00 | 90 | **Verified redelivery** của e09 (v1, cùng payload) |

Trong ví dụ, các redeliveries **đã được xác minh** cùng event ID/version, event time, amount và payload signature, không chỉ trùng chuỗi event ID. `e02` được checkpoint C1 lưu lại, còn `e09` là sự kiện mới **sau C1** được replay từ offset108 và lại xuất hiện tại 111. Hai tình huống cùng kiểm tra việc dedupe sau restart.

### 4.3. Trạng thái checkpoint C1

Tại checkpoint đã commit **C1**:

```text
checkpoint_id: C1
checkpoint_epoch: 41
source: POS / training / partition-0
next_offset: 105
included_offsets: 100..104
state_schema_version: v1
rule_version: SALE_AMOUNT_VALIDITY/v1
selected_events: e01,e02,e03,e04,e05
W0:
  logical_events=5
  PASS=4
  FAIL=1 (e04)
  PASS_amount_sum=500
W1:
  logical_events=0
dedupe_keys: e01/v1..e05/v1
watermark_at_checkpoint: illustrative 10:04:30 UTC
checkpoint_status: COMMITTED
```

**Nguyên tắc:** checkpoint phải lưu đủ window state/timers/watermark và source cursor cùng snapshot. Đoạn trên chỉ là **bản tóm tắt đọc được**, không phải manifest binary/serializer thực; production còn cần integrity digest, state handles, source generations và sink transaction references.

### 4.4. Những gì xảy ra sau C1 nhưng trước crash

Worker xử lý các offsets **105–108**, tức e06–e09. State trong RAM lúc đó:

```text
W1 (chưa checkpoint):
  logical_events=4  (e06,e07,e08,e09)
  PASS=3            (e06,e07,e09)
  FAIL=1            (e08 missing amount)
  PASS_amount_sum=80+120+90=290
next_offset_in_memory=109
```

Giả sử dashboard bên ngoài đã nhìn thấy một **provisional output W1/pass_sum=290** theo cách ghi **không atomically coupled** với checkpoint. Worker crash trước khi C2 hoàn tất. Sau restart, **không được nhận `next_offset_in_memory=109`** là cursor phục hồi vì nó chưa nằm trong checkpoint đã commit.

### 4.5. Replay từ C1 đến hết offset 111

Từ `next_offset=105`, recovery đọc:

```text
105 e06  -> NEW
106 e07  -> NEW
107 e08  -> NEW, validity FAIL
108 e09  -> NEW
109 e10  -> NEW
110 e02  -> DUPLICATE already saved in C1
111 e09  -> DUPLICATE already replayed at offset 108
```

Kết quả sau khi replay và dedupe đúng:

| Metric | W0 | W1 | Tổng |
|---|---:|---:|---:|
| Expected logical events | 5 | 5 | **10** |
| Recovered logical events | 5 | 5 | **10** |
| PASS rule amount | 4 | 4 | **8** |
| FAIL rule amount | 1 | 1 | **2** |
| Missing expected events | 0 | 0 | **0** |
| PASS amount sum | **500** | **400** | **900** |
| Verified duplicate receipts ở cả log | 1 | 1 | **2** |

Hai lỗi vẫn còn: **e04 âm** và **e08 NULL**. Crash/restart không tự sửa lỗi dữ liệu. Lúc đầu W1 trong RAM mới có PASS amount 290; sau phục hồi đầy đủ W1 đúng là **400**, nhờ e10 amount110 và không cộng e09 hay e02 hai lần.

### 4.6. Ba tổng khác nhau và ý nghĩa

```text
Physical log receipts: 12
Logical event IDs:     10
Verified redeliveries:  2
PASS amount sum:       900
All unique numeric SUM (cả e04 âm): 880
Raw receipt numeric SUM (kể cả redeliveries): 1170
```

Tổng pass amount:

\[
W0=100+200+50+150=500,\qquad
W1=80+120+90+110=400.
\]

Với `e04=-20` và e08 NULL:

\[
\text{Unique numeric sum}=900-20=880.
\]

Hai redeliveries cộng thừa `200+90=290` nếu tính raw receipts:

\[
\text{Raw numeric sum}=880+290=1170.
\]

`SUM(amount)` của SQL bỏ qua NULL theo semantics SQL. **Không vì thế mà tuyên bố e08 có amount bằng 0**; e08 phải được giữ trong count và chấm `FAIL_MISSING_AMOUNT`. `PASS_amount_sum=900` là một số đo **chỉ trên events hợp lệ về amount**, chưa phải tổng doanh thu đã kiểm toán với ledger.

### 4.7. “Phantom” output sau crash

Nếu dashboard append dòng W1 provisional `290` trước crash và lại append W1 recovered `400` mà không có version/upsert/retraction:

\[
290+400=\boxed{690}
\]

Đây là **tổng hai phiên bản của cùng cửa sổ**, không phải doanh thu W1. Nếu sink nhận **event-level writes** e06–e09 trước crash rồi nhận lại e06–e10 sau recovery, nó cũng có thể cộng trùng **290**, tạo cùng số sai **690**. Hai cơ chế khác nhau nhưng cùng chỉ ra nhu cầu **stable idempotency keys, committed window revisions và sink contract**.

Đúng là **W1=400**, W0=500 và tổng PASS amount hai cửa sổ **900**. Nếu consumer áp **latest window revision** hoặc retract/delta semantics đúng, nó sẽ không cộng cả hai bản.

## 5. Quy trình phục hồi có thể kiểm toán: từ checkpoint đến release

### 5.1. Trình tự an toàn sau khi worker khởi động lại

```mermaid
flowchart TD
    A["Restart process"] --> B["Acquire ownership lease + fencing epoch"]
    B --> C["Discover last committed checkpoint manifest"]
    C --> D{"Integrity, source positions, state schema hợp lệ?"}
    D -->|"Không"| E["HOLD: incident / approved fallback"]
    D -->|"Có"| F["Restore cursor, keyed/dedupe/window/timer/watermark state"]
    F --> G["Recover pending sink/outbox transactions"]
    G --> H["Resume source from checkpoint offset vector"]
    H --> I["Replay; suppress verified duplicates; quarantine conflicts"]
    I --> J["Recompute/verify rule outputs + expected coverage"]
    J --> K{"Post-restore invariants & gates?"}
    K -->|"FAIL/UNKNOWN"| E
    K -->|"PASS"| L["Commit new checkpoint + output revision"]
    L --> M["Release consumers / clear degraded status"]
    E --> N["Owner triage, repair, versioned backfill"]
    N --> C
```

Quy trình trên là **mô hình logic**, không phải tuyên bố một engine luôn thực hiện tuần tự từng thao tác giống sơ đồ. Một số engine đồng bộ sink bằng two-phase commit/checkpoint barriers; số khác cần transactional outbox/inbox và quá trình recovery riêng. **Không khôi phục external effects mù** bằng cách gọi lại mọi request cũ nếu chưa đối soát idempotency.

### 5.2. Startup preflight chi tiết

| Kiểm tra | Điều kiện PASS | Nếu không đạt |
|---|---|---|
| **Checkpoint committed** | Manifest trạng thái `COMPLETED/COMMITTED`, không phải tệp đang upload. | Bỏ partial checkpoint, tìm checkpoint trước đã commit. |
| **Checksum/digest** | Mọi state handles, manifest và generation ID khớp. | BLOCK, cách ly bản hỏng; không tự sửa byte. |
| **State schema compatibility** | Serializer/state names/key-group mapping có migration đã được chứng minh. | BLOCK hoặc approved savepoint migration. |
| **Rule version compatibility** | Rule/schema/tolerance phù hợp snapshot, change có version/re-evaluation plan. | Không âm thầm đọc state v1 bằng semantics v2. |
| **Source positions** | Offset/sequence còn đọc được theo retention, source epoch/partition đúng. | BLOCK; xin nguồn archive/backfill hợp lệ, không tự nhảy latest. |
| **Ownership/fencing** | Worker có epoch mới, worker cũ không thể commit sink/state. | Chặn dual writers và điều tra lease. |
| **Dedupe coverage** | Dedupe state hoặc durable ledger bao phủ replay/late/redrive horizon. | Không release nếu có nguy cơ logical duplication chưa kiểm soát. |
| **Watermark/timers** | Restore được event-time progress, timer triggers và window lifecycle. | Không tự finalize mọi window ngay tại `now()`. |
| **Outbox/pending sink transactions** | Có status/transaction IDs để resume hoặc abort an toàn. | HOLD publication; đối soát sink. |
| **Manifest/reference snapshots** | Expected IDs/count và ledger/catalog reference có đúng `as_of`. | `NOT_EVALUATED`/HOLD các rule phụ thuộc; không dùng reference mới không kiểm soát. |

**Checksum không thay thế authentication.** Với dữ liệu và tác động quan trọng, checkpoint cần chính sách provenance, signature/HMAC hoặc cơ chế tin cậy của storage/KMS và quyền truy cập thích hợp; digest tự tính từ nguồn không đáng tin chỉ giúp bắt lỗi kỹ thuật, không xác thực nguồn.

### 5.3. Chọn checkpoint nào khi bản mới bị hỏng?

Ví dụ:

```text
C0  committed, next_offset=100
C1  committed, next_offset=105
C2  incomplete, next_offset candidate=110
```

Chọn **C1** theo committed checkpoint registry; **không** chọn C2 chỉ vì timestamp mới hơn. Nếu C1 corrupt nhưng C0 hợp lệ:

- Có thể fallback về C0 **chỉ khi** các source offsets 100.. vẫn đọc lại được, dedupe/output contract an toàn và policy/owner phê duyệt.
- Phải đối soát những external effects đã tồn tại từ C1 hoặc sau C1; rollback operator state không tự rollback sink.
- Nếu source retention đã xóa offset 100..104, **không có cơ sở** để fallback replay đầy đủ từ C0 qua broker; cần archive/backfill/reconstruction có kiểm toán.
- Nếu cả checkpoints đều không thể đọc và không có snapshot/manifest nguồn có thẩm quyền, không được tự start từ newest offset rồi gọi recovery thành công. Trả `BLOCK_NO_RECOVERABLE_STATE`.

**Không khôi phục trạng thái mới từ source cursor cũ một cách mù**: có thể gây duplicate effects; cũng không khôi phục cursor mới từ state cũ: gây mất dữ liệu. State-cursor pair phải nhất quán và sink phải có protocol khôi phục riêng.

### 5.4. Khôi phục watermark và event-time timers

Một operator stream có thể có:

- **Event-time watermark:** mức tiến độ đã biết theo source partition/operator.
- **Window state:** counts/sums/outcome và dedupe references.
- **Timers:** thời điểm cần finalize/clean up window; có thể gồm event-time và processing-time timers.
- **Allowed lateness:** khoảng chấp nhận event trễ và quy trình late-side-output.

Nếu chỉ restore counts/sums mà **không restore timer/watermark semantics**, một window có thể bị publish nhiều lần hoặc không bao giờ được đóng. Nếu khởi tạo watermark bằng wall-clock `now()`, các event cũ cần replay có thể bị coi là quá hạn và mất quyền đóng góp.

**Phân biệt:** watermark dùng để điều phối chốt cửa sổ, không chứng minh source đã cung cấp mọi expected event. Window finalizable theo event time vẫn có thể **FAIL completeness** nếu manifest ghi missing ID.

### 5.5. Khi restore trên phiên bản chương trình mới

Một thay đổi sau deploy có thể:

- Đổi keyed-state serializer, field type hoặc key-group partitioning.
- Đổi rule `amount>=0` sang `amount>0`.
- Đổi window 5 phút thành 10 phút.
- Đổi source identity từ `event_id` sang composite `(tenant,event_id,version)`.
- Đổi TTL dedupe và source retention.

Các thay đổi này **không phải chỉ là restart cùng semantics**. Cần versioned state migration, savepoint/backfill, compatibility checks và test định lượng (trong giai đoạn QA chuyên môn) trước khi công bố. Không ép bytes cũ vào serializer mới và hy vọng kết quả đúng.

Với thay đổi window size, state cũ W0/W1 có thể không map một-một sang window mới: cần **reaggregation từ event-level data** hoặc một migration có đủ dữ liệu/contract, không chỉ nhân/chia totals tùy tiện.

### 5.6. Recovery của external sink và outbox

Một kỹ thuật thông dụng là **outbox transactional**:

1. Sau khi tính kết quả, ghi current logical state và một outbox event trong cùng DB transaction khi kiến trúc cho phép.
2. Commit transaction rồi ACK source theo protocol của nguồn.
3. Publisher lấy outbox record chưa phát, gửi sang broker/API với stable `operation_id`.
4. Consumer/sink kiểm tra `operation_id`/window revision để áp effect đúng một lần logic.
5. Nếu crash sau publish nhưng trước khi đánh `published_at`, publisher có thể gửi lại; consumer idempotency bảo vệ.

Khi engine checkpoint state không nằm trong cùng database transaction với sink, cần **checkpoint-aware sink protocol**, two-phase commit hoặc giải pháp idempotent/reconciliation khác. **Không giả định hai storage độc lập tự commit atomically**.

### 5.7. Hai loại idempotency key khác nhau

**Event effect key** có thể là:

```text
(source_system, tenant_id, event_id,
 source_event_version, business_operation)
```

**Window publication key** có thể là:

```text
(source_system, tenant_id, window_start,
 window_end, rule_set_version, publication_revision)
```

Một event được phát lại không được tăng event count. Một window revision được gửi lại không được tăng tổng amount. Nhưng **revision 2** của window có thể hợp lệ thay thế revision 1, nên đừng cấm mọi publication mới chỉ vì `window_start` trùng nhau; giữ **stable window identity + monotonic revision** và chính sách upsert/retract.

### 5.8. Tránh “double recovery” khi hai workers lên cùng lúc

Với lease epoch `41→42`:

- Owner mới claim lease và increment epoch transactionally.
- Worker cũ không được commit source positions, outbox publish hoặc mutate key-state nếu epoch thấp.
- Sink phải kiểm tra epoch/fencing hoặc dùng business idempotency.
- Checkpoint manifest cần ghi writer epoch/source partition assignment để phát hiện ghost writer.
- Monitoring cần alert khi hai active writers cùng source partition hoặc khi revision bị giảm.

Trong một số Kafka/stream engine, partition ownership và transaction fencing được cung cấp bởi hệ thống; trong các API tùy chỉnh cần tự thiết kế. **Không tự tạo một epoch ở log mà chưa có nơi nào kiểm tra nó**.

## 6. Kiểm tra chất lượng dữ liệu ngay sau restore

Khôi phục kỹ thuật xong mới là **đầu vào của bước kiểm tra**. Sau replay, cần so sánh expected population, logical state và output/sink theo đúng cutoff.

### 6.1. Bộ bất biến (invariants) phục hồi

| Invariant | Kỳ vọng trong golden dataset | Điều kiện |
|---|---|---|
| **CHECKPOINT_CURSOR** | C1 `next_offset=105`. | Checkpoint đã commit, không lấy RAM cursor109. |
| **CHECKPOINT_LOGICAL_STATE** | 5 events e01–e05; W0 PASS4 FAIL1 sum500. | State digest, serializer và rule v1 hợp lệ. |
| **REPLAY_PHYSICAL_COUNT** | 7 receipts offsets105–111. | Đọc đủ source log theo retention và cutoff. |
| **REPLAY_NEW_LOGICAL_COUNT** | 5 events e06–e10. | Verified dedupe e02/e09. |
| **REPLAY_DEDUPED_COUNT** | 2 receipts, e02 và e09. | Cùng identity/version/payload, không conflict. |
| **RECOVERED_LOGICAL_COUNT** | 10 events. | C1 state + replay không mất/nhân. |
| **EXPECTED_SET_MATCH** | 10/10 expected IDs; missing0, unexpected0. | Manifest ID list độc lập, đã đóng đúng cutoff. |
| **RULE_RESULTS** | PASS8, FAIL2. | e04 negative, e08 null; không tự repair. |
| **PASS_CONTROL_TOTAL** | W0 500, W1 400, tổng900. | VND, valid PASS amount metric và rule v1. |
| **SOURCE_CURSOR_POST_REPLAY** | `next_offset=112` **sau checkpoint mới commit**. | Không nhảy qua offsets chưa được bảo vệ. |
| **SINK_LOGICAL_OUTPUT** | W1 current sum400, không phải 690. | Revision-aware idempotent/upsert sink. |

**Điểm quan trọng:** 10/10 source presence và complete replay **không đồng nghĩa 10/10 events đạt rule**. Hai FAIL phải được giữ trong error/quarantine flow, không được “sửa” bằng cách trừ khỏi expected manifest.

### 6.2. Công thức giúp phát hiện double count

Với `S_C` là tập logical events trong checkpoint và `R` là các replay receipts:

\[
S_{\mathrm{recovered}}
=S_C\ \cup\ \mathrm{Canonicalize}(R).
\]

Trong ví dụ:

\[
|S_C|=5,\quad |R|=7,\quad
|S_{\mathrm{recovered}}|=10.
\]

Không lấy `5+7=12` để kết luận 12 events, vì replay chứa **hai receipts đã có business identity**. Với mục tiêu *set of IDs*:

\[
|\mathrm{Unique}(S_C\cup R)|
=|S_C|+|R|-2=10
\]

**chỉ do** hai receipts lặp đã được xác minh. Nếu có cùng ID/version nhưng payload khác, phải **phân loại conflict**; không được tự coi phép trừ 2 hợp lệ khi chưa có bằng chứng.

### 6.3. Bản ghi chưa được chấm và lỗi phụ thuộc

Giả sử sau restore ledger/reference service chưa sẵn sàng, dù source đã replay đủ 10 events. Có thể có:

```text
received_logical_events = 10
SALE_AMOUNT_VALIDITY: 8 PASS, 2 FAIL
LEDGER_CONSISTENCY: 6 PASS, 0 FAIL, 4 NOT_EVALUATED
```

Không được suy ledger pass rate `6/6=100%` là certification cho cả 10 events. Cần công bố **ledger coverage=6/10=60%**, phần 4 pending và gate riêng. Nếu source manifest chưa đến, `received=10` cũng không chứng minh expected completeness100% chỉ bằng cách chọn 10 làm mẫu số.

### 6.4. “Không lỗi” có thể là lỗi lớn nhất

Nếu checkpoint sau restart chỉ chứa e01–e05, worker khởi động rồi không replay offsets105–111:

```text
processed_errors_in_new_run = 0
expected_manifest_count = 10
recovered_logical_events = 5
source_presence = 5/10 = 50%
W1 expected=5, observed=0
```

Dashboard chỉ `COUNT(FAIL)=0` sau restart sẽ rất nguy hiểm. Cần time grid/source manifest, offset lag, source heartbeat, replay backlog và reconciliation completeness. Một window rỗng mà expected có dữ liệu là **rủi ro mất nguồn**, không phải bằng chứng chất lượng tốt.

### 6.5. Ba chiều đo quan trọng

| Chiều | Công thức / đo lường | Câu hỏi |
|---|---|---|
| **Data coverage** | `matched_expected_ids / expected_ids`. | Có nhận và xử lý đủ sự kiện phải đến? |
| **Evaluation coverage** | `evaluated_rule_events / applicable_events`. | Những event đã nhận có được chấm rule? |
| **Output coverage** | `committed_logical_effects / approved_effects_expected`. | Sink đã nhận đủ output hợp lệ theo policy? |

Đối với một checkpoint sau recovery, cả ba có thể **khác nhau**. Ví dụ raw đủ10, rule evaluated10, nhưng sink mới commit W0 và chưa commit W1: data/evaluation coverage có thể100%, **output coverage chưa đầy đủ**.

### 6.6. Recovery gate hai tầng

**Gate A — Technical recovery** yêu cầu:

- Checkpoint committed/integrity/version/cursor PASS.
- Ownership/fencing PASS.
- Replay progress và post-replay checkpoint PASS.
- No unexplained identity conflict/offset loss.
- Pending sink effects có trạng thái/owner xác định.

**Gate B — Data quality release** yêu cầu:

- Expected/source presence và rule applicability đủ căn cứ.
- PASS/FAIL/NOT_EVALUATED rõ; critical FAIL được xử lý theo consumer.
- Window state/count/sum đúng version, không double publish.
- Timeliness, source watermark/late-event policy và manifest cutoff hợp lệ.
- Evidence/audit và correction/backfill đầy đủ.

Trong golden dataset, **Gate A có thể PASS** sau khi phục hồi đủ 10 events; **Gate B vẫn có thể HOLD** vì e04/e08 FAIL amount theo quality rule. Không nhập hai kết luận thành một cột `healthy=true`.

## 7. PostgreSQL 14+: tái hiện checkpoint C1 và replay offsets105–111

Để thực hành **không cần broker/cluster thật**, sử dụng PostgreSQL 14+ và CTE tự chứa. Đoạn SQL mô phỏng:

- Source log gồm 12 physical records offsets100–111.
- Checkpoint C1 đã commit sau offset104, lưu event-level rows e01–e05.
- Replay source log **từ offset105**.
- Hợp hai tập, phát hiện verified duplicate hoặc same-key conflict.
- Chọn canonical event chỉ khi các bản có **cùng payload/version**.
- Đối chiếu manifest e01–e10 theo hai event-time windows.
- Tính recovered counts, rule outcomes, PASS sums, duplicate surplus và recovery gate.

**Giả định trọng yếu:** checkpoint demo lưu được event-level canonical rows để người học dễ kiểm chứng. Một engine thực có thể chỉ lưu **aggregated window state** và dedupe keys; khi ấy phải reconstruct từ state handles cùng giao thức của engine, không tự giả rằng có sẵn toàn bộ raw events ở checkpoint.

### 7.1. Truy vấn độc lập

```sql
WITH
source_log(
    log_offset, event_id, event_time, amount,
    source_version, payload_sig
) AS (
    VALUES
        (100::bigint, 'e01'::text,
         TIMESTAMPTZ '2026-12-09 10:00:15+00',
         100::numeric, 'v1'::text, 'sig01'::text),
        (101,'e02','2026-12-09 10:01:05+00',200,'v1','sig02'),
        (102,'e03','2026-12-09 10:02:00+00',50,'v1','sig03'),
        (103,'e04','2026-12-09 10:03:30+00',-20,'v1','sig04'),
        (104,'e05','2026-12-09 10:04:40+00',150,'v1','sig05'),
        (105,'e06','2026-12-09 10:05:10+00',80,'v1','sig06'),
        (106,'e07','2026-12-09 10:06:10+00',120,'v1','sig07'),
        (107,'e08','2026-12-09 10:07:00+00',
         NULL::numeric,'v1','sig08'),
        (108,'e09','2026-12-09 10:08:00+00',90,'v1','sig09'),
        (109,'e10','2026-12-09 10:09:40+00',110,'v1','sig10'),
        (110,'e02','2026-12-09 10:01:05+00',200,'v1','sig02'),
        (111,'e09','2026-12-09 10:08:00+00',90,'v1','sig09')
),
checkpoint_header(
    checkpoint_id, next_offset, checkpoint_epoch
) AS (
    VALUES ('C1'::text,105::bigint,41::bigint)
),
checkpoint_events(
    event_id, event_time, amount, source_version, payload_sig
) AS (
    VALUES
        ('e01'::text,
         TIMESTAMPTZ '2026-12-09 10:00:15+00',
         100::numeric,'v1'::text,'sig01'::text),
        ('e02','2026-12-09 10:01:05+00',200,'v1','sig02'),
        ('e03','2026-12-09 10:02:00+00',50,'v1','sig03'),
        ('e04','2026-12-09 10:03:30+00',-20,'v1','sig04'),
        ('e05','2026-12-09 10:04:40+00',150,'v1','sig05')
),
expected(event_id, window_start) AS (
    VALUES
        ('e01'::text,TIMESTAMPTZ '2026-12-09 10:00:00+00'),
        ('e02','2026-12-09 10:00:00+00'),
        ('e03','2026-12-09 10:00:00+00'),
        ('e04','2026-12-09 10:00:00+00'),
        ('e05','2026-12-09 10:00:00+00'),
        ('e06','2026-12-09 10:05:00+00'),
        ('e07','2026-12-09 10:05:00+00'),
        ('e08','2026-12-09 10:05:00+00'),
        ('e09','2026-12-09 10:05:00+00'),
        ('e10','2026-12-09 10:05:00+00')
),
replay_receipts AS (
    SELECT s.*
    FROM source_log AS s
    CROSS JOIN checkpoint_header AS h
    WHERE s.log_offset >= h.next_offset
),
candidate_state AS (
    SELECT
        c.event_id,c.event_time,c.amount,
        c.source_version,c.payload_sig,
        'CHECKPOINT'::text AS source_kind,
        NULL::bigint AS log_offset
    FROM checkpoint_events AS c
    UNION ALL
    SELECT
        r.event_id,r.event_time,r.amount,
        r.source_version,r.payload_sig,
        'REPLAY'::text,r.log_offset
    FROM replay_receipts AS r
),
event_profile AS (
    SELECT
        event_id,
        COUNT(*) AS candidate_receipts,
        COUNT(DISTINCT (
            event_time,amount,source_version,payload_sig
        )) AS payload_variants
    FROM candidate_state
    GROUP BY event_id
),
ranked AS (
    SELECT
        c.*,
        ROW_NUMBER() OVER (
            PARTITION BY c.event_id
            ORDER BY
                CASE WHEN c.source_kind='CHECKPOINT'
                     THEN 0 ELSE 1 END,
                c.log_offset NULLS FIRST
        ) AS chosen_rank
    FROM candidate_state AS c
),
canonical AS (
    -- MIN/ROW_NUMBER chỉ chọn representative kỹ thuật sau preflight.
    SELECT
        r.event_id,r.event_time,r.amount,
        date_bin(
            INTERVAL '5 minutes',r.event_time,
            TIMESTAMPTZ '2026-12-09 10:00:00+00'
        ) AS window_start,
        CASE
            WHEN r.amount IS NULL THEN 'FAIL_MISSING_AMOUNT'
            WHEN r.amount < 0 THEN 'FAIL_NEGATIVE_SALE_AMOUNT'
            ELSE 'PASS'
        END AS outcome
    FROM ranked AS r
    JOIN event_profile AS p
      ON p.event_id = r.event_id
    WHERE r.chosen_rank=1
      AND p.payload_variants=1
),
reconciliation AS (
    SELECT
        e.window_start,
        COUNT(*) AS expected_n,
        COUNT(c.event_id) AS matched_n,
        COUNT(*) FILTER (
            WHERE c.event_id IS NULL
        ) AS missing_n,
        COUNT(*) FILTER (
            WHERE c.outcome = 'PASS'
        ) AS pass_n,
        COUNT(*) FILTER (
            WHERE c.outcome IN (
                'FAIL_MISSING_AMOUNT',
                'FAIL_NEGATIVE_SALE_AMOUNT'
            )
        ) AS fail_n,
        COALESCE(SUM(c.amount) FILTER (
            WHERE c.outcome='PASS'
        ),0::numeric) AS valid_pass_amount_sum
    FROM expected AS e
    LEFT JOIN canonical AS c
      ON c.event_id=e.event_id
     AND c.window_start=e.window_start
    GROUP BY e.window_start
),
unexpected AS (
    SELECT
        c.window_start,
        COUNT(*) AS unexpected_n
    FROM canonical AS c
    LEFT JOIN expected AS e
      ON e.event_id=c.event_id
     AND e.window_start=c.window_start
    WHERE e.event_id IS NULL
    GROUP BY c.window_start
),
recovery_stats AS (
    SELECT
        (SELECT COUNT(*) FROM source_log) AS raw_receipts_n,
        (SELECT COUNT(*) FROM checkpoint_events)
            AS checkpoint_saved_event_n,
        (SELECT COUNT(*) FROM replay_receipts) AS replay_receipts_n,
        (SELECT COUNT(*) FROM canonical) AS recovered_logical_n,
        COUNT(*) FILTER (
            WHERE p.payload_variants>1
        ) AS conflicting_event_ids,
        COALESCE(SUM(p.candidate_receipts-1) FILTER (
            WHERE p.payload_variants=1
        ),0) AS verified_redelivery_surplus
    FROM event_profile AS p
)
SELECT
    CASE
        WHEN r.window_start =
             TIMESTAMPTZ '2026-12-09 10:00:00+00'
        THEN 'W0' ELSE 'W1'
    END AS window_id,
    r.expected_n,r.matched_n,r.missing_n,
    COALESCE(u.unexpected_n,0) AS unexpected_n,
    r.pass_n,r.fail_n,r.valid_pass_amount_sum,
    s.raw_receipts_n,s.checkpoint_saved_event_n,
    s.replay_receipts_n,s.recovered_logical_n,
    s.verified_redelivery_surplus,s.conflicting_event_ids,
    ROUND(
        100.0*r.matched_n/NULLIF(r.expected_n,0),2
    ) AS presence_pct,
    ROUND(
        100.0*r.pass_n/NULLIF(r.pass_n+r.fail_n,0),2
    ) AS pass_among_evaluated_pct,
    CASE
        WHEN s.conflicting_event_ids>0
            THEN 'BLOCK_IDENTITY_CONFLICT'
        WHEN r.missing_n>0 OR COALESCE(u.unexpected_n,0)>0
            THEN 'HOLD_PRESENCE'
        WHEN r.fail_n>0
            THEN 'RECOVERED_DQ_HOLD'
        ELSE 'RECOVERY_CANDIDATE'
    END AS diagnostic_gate
FROM reconciliation AS r
LEFT JOIN unexpected AS u
  ON u.window_start=r.window_start
CROSS JOIN recovery_stats AS s
ORDER BY r.window_start;
```

### 7.2. Kết quả đúng

| Window | Expected | Matched | Missing | Unexpected | PASS | FAIL | PASS amount | Presence | PASS among evaluated |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| W0 | **5** | **5** | 0 | 0 | **4** | **1** | **500** | 100% | 80% |
| W1 | **5** | **5** | 0 | 0 | **4** | **1** | **400** | 100% | 80% |

`recovery_stats` được **lặp trên hai dòng window**, là metadata toàn bộ recovery: `raw_receipts_n=12`, `checkpoint_saved_event_n=5`, `replay_receipts_n=7`, `recovered_logical_n=10`, `verified_redelivery_surplus=2`, `conflicting_event_ids=0`. **Không SUM hai dòng stats** vì điều đó sẽ nhân đôi counts.

`diagnostic_gate='RECOVERED_DQ_HOLD'` ở cả hai cửa sổ vì các rule amount của e04/e08 vẫn FAIL. Đây là trạng thái **data quality**, không phải kết luận checkpoint kỹ thuật sai. Để kết luận technical recovery PASS còn cần **checkpoint integrity, source positions, fencing, sink revision và durable checkpoint mới** bên ngoài query.

### 7.3. Vì sao tập nguồn đầu vào cần được cắt đúng?

`candidate_state` chỉ lấy:

```text
checkpoint e01..e05 (5 rows)
replay offsets 105..111 (7 receipts)
```

Nó **không** lấy lại offsets100–104 từ source log cùng lúc với checkpoint state, trừ trường hợp source broker chủ động redelivery e02 tại 110. Nếu lấy toàn bộ 12 raw receipts rồi `UNION ALL` thêm năm checkpoint events, số candidate records trở thành 17 và khó phân biệt **double input do lỗi truy vấn** với transport retry thực. Với hệ thống thật, dùng source cursor vector được commit và selected checkpoint snapshot.

**Cần cả manifest và kiểm tra nguồn:** CTE `expected` có ID list được giả định độc lập. Nếu chỉ có các expected IDs do chính `canonical` sinh ra, phép so set chắc chắn trông đủ dù W1 mất trọn vẹn.

### 7.4. Truy vấn không chứng nhận integrity checkpoint một mình

Đoạn CTE có thể tái tính kết quả trong dataset mẫu, nhưng không kiểm tra thực tế:

- Digest và authentication của checkpoint C1.
- State serializer/key-group/timer/watermark tương thích.
- Source partition ownership/epoch khi failover.
- Output sink có ghi **W1=290** trước crash hay chưa, đã dùng operation key nào.
- Source retention và lịch sử messages trước checkpoint nếu cần audit.

Vì vậy nó là **reconciliation test**, không phải thuật toán restore một Flink/Kafka state backend. Trong production, checkpoint coordinator và sink transaction protocol phải bảo đảm các điều kiện này trước khi gate cho phép consumers nhận bản mới.

### 7.5. Kiểm tra prefix C1 khi source archive còn giữ

Nếu archive đáng tin vẫn có offsets100–104, có thể so metadata snapshot C1 với raw prefix. Đây là **bằng chứng bổ sung**, không thay thế checkpoint digest. Giả định các bảng production đã materialize:

```sql
-- Một event-level checkpoint archive + source event history
-- được lưu với các trường cùng đơn vị, version và cutoff.
WITH prefix AS (
    SELECT
        event_id,event_time,amount,source_version,payload_sig
    FROM dq_source_log_archive
    WHERE source_system=:source_system
      AND tenant_id=:tenant_id
      AND source_partition=:source_partition
      AND log_offset>=100 AND log_offset<105
),
saved AS (
    SELECT
        event_id,event_time,amount,source_version,payload_sig
    FROM dq_checkpoint_event_archive
    WHERE checkpoint_id=:checkpoint_id
)
SELECT
    COALESCE(p.event_id,s.event_id) AS event_id,
    CASE
        WHEN p.event_id IS NULL THEN 'SAVED_ONLY'
        WHEN s.event_id IS NULL THEN 'SOURCE_ONLY'
        WHEN p.event_time IS DISTINCT FROM s.event_time
          OR p.amount IS DISTINCT FROM s.amount
          OR p.source_version IS DISTINCT FROM s.source_version
          OR p.payload_sig IS DISTINCT FROM s.payload_sig
            THEN 'CONTENT_MISMATCH'
        ELSE 'MATCH'
    END AS comparison
FROM prefix AS p
FULL OUTER JOIN saved AS s
  ON p.event_id=s.event_id;
```

**Preflight bắt buộc** là một event ID/version duy nhất trong mỗi snapshot và đúng source/tenant/time. Nếu prefix chứa nhiều CDC versions hoặc duplicate receipts, phải chọn **canonical source state** theo hợp đồng trước khi JOIN; không để fanout tạo kết quả giả. Đây chỉ là truy vấn **minh họa trên những bảng được giả định tồn tại**, không đọc/mở các bảng khác trong nhiệm vụ viết tài liệu.

### 7.6. Bẫy với NULL và phép SUM

`e08` có `amount=NULL`:

```sql
SELECT
    COUNT(*) AS events,
    COUNT(amount) AS non_null_amounts,
    SUM(amount) AS numeric_sum
FROM (VALUES
    (80::numeric), (120::numeric), (NULL::numeric),
    (90::numeric), (110::numeric)
) AS w1(amount);
```

Kết quả là `events=5`, `non_null_amounts=4`, `numeric_sum=400`. Trong trường hợp W1, numeric sum tình cờ bằng PASS amount sum vì các amount còn lại hợp lệ. Nhưng **không được suy e08 PASS hoặc có amount0**. Nếu có negative amount, raw numeric sum có thể khác PASS amount sum; phải tách metric và rule outcome.

## 8. Java 17: phục hồi state, dedupe và kiểm tra bất biến

Ví dụ Java không dùng framework stream hay phụ thuộc ngoài JDK. Nó thực hiện mô phỏng **restore từ checkpoint có event-level state**, replay từ `next_offset`, phát hiện same-ID conflict, tạo aggregate hai windows và so expected manifest.

**Giới hạn mô hình:** tất cả events thuộc một source, tenant, source version `v1` và một input partition; key `event_id` chỉ đủ trong phạm vi này. Phần code **không** khởi động Kafka/Flink, không gọi broker API, không ghi sink và không kiểm tra integrity digest thực; nó minh họa các quy tắc domain cần áp khi xây chương trình thật.

### 8.1. Bộ khôi phục độc lập

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class StreamStateRecovery {
    private static final Instant ORIGIN =
        Instant.parse("2026-12-09T10:00:00Z");
    private static final long WINDOW_SECONDS = 300L;

    public record Event(
        String eventId, Instant eventTime, BigDecimal amount,
        String sourceVersion, String payloadSignature
    ) {}

    public record Receipt(long offset, Event event) {}

    public record Checkpoint(
        String checkpointId, long nextOffset,
        String stateSchemaVersion, String ruleVersion,
        Instant watermarkAtCheckpoint,
        List<Event> savedEvents,
        int expectedSavedEventCount,
        BigDecimal expectedSavedPassAmount
    ) {}

    public record ManifestItem(String eventId, Instant windowStart) {}

    public record WindowResult(
        Instant windowStart,
        long expectedN, long observedN, long matchedN,
        long missingN, long unexpectedN,
        long passedN, long failedN,
        BigDecimal validPassAmount,
        String dqGate
    ) {}

    public record RecoveryReport(
        String checkpointId,
        long restoredNextOffset,
        long proposedNextOffset,
        int restoredLogicalEvents,
        int replayedPhysicalReceipts,
        int verifiedDuplicateReceipts,
        int recoveredLogicalEvents,
        List<WindowResult> windows
    ) {}

    private static final class WindowAccumulator {
        long expectedN;
        long observedN;
        long matchedN;
        long unexpectedN;
        long passN;
        long failN;
        BigDecimal passAmount = BigDecimal.ZERO;
    }

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    public static Instant windowStart(Instant eventTime) {
        Objects.requireNonNull(eventTime);
        long secondsFromOrigin =
            eventTime.getEpochSecond() - ORIGIN.getEpochSecond();
        long bucket =
            Math.floorDiv(secondsFromOrigin, WINDOW_SECONDS);
        return ORIGIN.plusSeconds(bucket * WINDOW_SECONDS);
    }

    private static void validateEvent(Event e) {
        Objects.requireNonNull(e);
        if (!present(e.eventId()) || e.eventTime() == null
                || !present(e.sourceVersion())
                || !present(e.payloadSignature())) {
            throw new IllegalArgumentException(
                "INVALID_EVENT_ENVELOPE");
        }
        // amount=NULL là một sự kiện cần rule outcome FAIL,
        // không phải lý do tự bỏ event trước khi tính counts.
    }

    private static boolean sameLogicalPayload(
        Event first, Event second
    ) {
        boolean sameAmount =
            first.amount() == null
                ? second.amount() == null
                : second.amount() != null
                    && first.amount().compareTo(second.amount()) == 0;
        return first.eventId().equals(second.eventId())
            && first.eventTime().equals(second.eventTime())
            && first.sourceVersion().equals(second.sourceVersion())
            && first.payloadSignature().equals(
                second.payloadSignature())
            && sameAmount;
    }

    private static boolean amountPasses(Event e) {
        return e.amount() != null
            && e.amount().signum() >= 0;
    }

    private static BigDecimal passAmount(
        Iterable<Event> events
    ) {
        BigDecimal total = BigDecimal.ZERO;
        for (Event e : events) {
            if (amountPasses(e)) {
                total = total.add(e.amount());
            }
        }
        return total;
    }

    private static Map<String, Event> restore(
        Checkpoint checkpoint
    ) {
        Objects.requireNonNull(checkpoint);
        if (!present(checkpoint.checkpointId())
                || checkpoint.nextOffset() < 0
                || !"state-v1".equals(
                    checkpoint.stateSchemaVersion())
                || !"amount-v1".equals(checkpoint.ruleVersion())
                || checkpoint.watermarkAtCheckpoint() == null
                || checkpoint.savedEvents() == null
                || checkpoint.expectedSavedEventCount() < 0
                || checkpoint.expectedSavedPassAmount() == null) {
            throw new IllegalArgumentException(
                "CHECKPOINT_VERSION_OR_HEADER_INVALID");
        }

        Map<String, Event> restored = new HashMap<>();
        for (Event event : checkpoint.savedEvents()) {
            validateEvent(event);
            if (restored.putIfAbsent(
                    event.eventId(), event) != null) {
                throw new IllegalStateException(
                    "DUPLICATE_CHECKPOINT_EVENT_ID");
            }
        }
        if (restored.size() !=
                checkpoint.expectedSavedEventCount()
                || passAmount(restored.values()).compareTo(
                    checkpoint.expectedSavedPassAmount()) != 0) {
            throw new IllegalStateException(
                "CHECKPOINT_STATE_CONTROL_MISMATCH");
        }
        // Count + SUM là kiểm tra học tập, không thay thế
        // authenticated checkpoint manifest/checksum.
        return restored;
    }

    public static RecoveryReport recover(
        Checkpoint checkpoint,
        List<Receipt> sourceLog,
        List<ManifestItem> expected
    ) {
        Objects.requireNonNull(sourceLog);
        Objects.requireNonNull(expected);
        Map<String, Event> state = restore(checkpoint);
        int restoredN = state.size();

        if (expected.isEmpty()) {
            throw new IllegalArgumentException(
                "EXPECTED_MANIFEST_EMPTY");
        }
        Map<String, Instant> expectedById = new HashMap<>();
        for (ManifestItem item : expected) {
            Objects.requireNonNull(item);
            if (!present(item.eventId())
                    || item.windowStart() == null
                    || !item.windowStart().equals(
                        windowStart(item.windowStart()))
                    || expectedById.putIfAbsent(
                        item.eventId(), item.windowStart()) != null) {
                throw new IllegalArgumentException(
                    "INVALID_EXPECTED_MANIFEST");
            }
        }

        List<Receipt> replay = new ArrayList<>();
        Set<Long> seenOffsets = new HashSet<>();
        for (Receipt receipt : sourceLog) {
            Objects.requireNonNull(receipt);
            validateEvent(receipt.event());
            if (receipt.offset() < 0
                    || !seenOffsets.add(receipt.offset())) {
                throw new IllegalArgumentException(
                    "INVALID_DUPLICATE_SOURCE_OFFSET");
            }
            if (receipt.offset() >= checkpoint.nextOffset()) {
                replay.add(receipt);
            }
        }
        replay.sort(Comparator.comparingLong(Receipt::offset));

        // Bài học dùng log append-only một partition, offsets liên tiếp.
        // Kafka thực có thể có gap do transaction/compaction, nên
        // không sử dụng phép kiểm liên tiếp này như universal rule.
        long nextOffsetCandidate = checkpoint.nextOffset();
        int verifiedDuplicates = 0;
        for (Receipt receipt : replay) {
            if (receipt.offset() < nextOffsetCandidate) {
                throw new IllegalStateException(
                    "REPLAY_OFFSET_ORDER_CONFLICT");
            }
            Event event = receipt.event();
            Event existing = state.get(event.eventId());
            if (existing != null) {
                if (!sameLogicalPayload(existing, event)) {
                    throw new IllegalStateException(
                        "NOT_EVALUATED_IDENTITY_CONFLICT: "
                        + event.eventId());
                }
                verifiedDuplicates++;
            } else {
                state.put(event.eventId(), event);
            }
            nextOffsetCandidate = receipt.offset() + 1;
        }

        TreeMap<Instant, WindowAccumulator> buckets =
            new TreeMap<>();
        for (Instant start : expectedById.values()) {
            buckets.computeIfAbsent(
                start, ignored -> new WindowAccumulator())
                .expectedN++;
        }

        for (Event event : state.values()) {
            Instant start = windowStart(event.eventTime());
            WindowAccumulator bucket = buckets.computeIfAbsent(
                start, ignored -> new WindowAccumulator());
            bucket.observedN++;
            if (start.equals(
                    expectedById.get(event.eventId()))) {
                bucket.matchedN++;
            } else {
                bucket.unexpectedN++;
            }
            if (amountPasses(event)) {
                bucket.passN++;
                bucket.passAmount = bucket.passAmount.add(
                    event.amount());
            } else {
                bucket.failN++;
            }
        }

        List<WindowResult> results = new ArrayList<>();
        for (var row : buckets.entrySet()) {
            WindowAccumulator b = row.getValue();
            long missing = b.expectedN - b.matchedN;
            String gate = (missing > 0 || b.unexpectedN > 0
                    || b.failN > 0)
                ? "RECOVERED_DQ_HOLD"
                : "RECOVERY_CANDIDATE";
            results.add(new WindowResult(
                row.getKey(),b.expectedN,b.observedN,
                b.matchedN,missing,b.unexpectedN,
                b.passN,b.failN,b.passAmount,gate));
        }
        return new RecoveryReport(
            checkpoint.checkpointId(),
            checkpoint.nextOffset(),
            nextOffsetCandidate,
            restoredN,replay.size(),verifiedDuplicates,
            state.size(),List.copyOf(results));
    }
}
```

### 8.2. Chương trình chạy bộ ví dụ C1

Lưu class `StreamStateRecovery` ở file cùng tên trong môi trường Java 17, và class demo sau ở file `StreamStateRecoveryDemo.java` (không cần package/dependencies).

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

class StreamStateRecoveryDemo {
    private static StreamStateRecovery.Event event(
        String id,String clock,String amountOrNull
    ) {
        return new StreamStateRecovery.Event(
            id,
            Instant.parse("2026-12-09T" + clock + "Z"),
            amountOrNull == null
                ? null : new BigDecimal(amountOrNull),
            "v1",
            "sig" + id.substring(1)
        );
    }

    private static StreamStateRecovery.Receipt receipt(
        long offset,String id,String clock,String amountOrNull
    ) {
        return new StreamStateRecovery.Receipt(
            offset,event(id,clock,amountOrNull));
    }

    public static void main(String[] args) {
        var log = List.of(
            receipt(100,"e01","10:00:15","100"),
            receipt(101,"e02","10:01:05","200"),
            receipt(102,"e03","10:02:00","50"),
            receipt(103,"e04","10:03:30","-20"),
            receipt(104,"e05","10:04:40","150"),
            receipt(105,"e06","10:05:10","80"),
            receipt(106,"e07","10:06:10","120"),
            receipt(107,"e08","10:07:00",null),
            receipt(108,"e09","10:08:00","90"),
            receipt(109,"e10","10:09:40","110"),
            receipt(110,"e02","10:01:05","200"),
            receipt(111,"e09","10:08:00","90")
        );

        var checkpoint = new StreamStateRecovery.Checkpoint(
            "C1",
            105L,
            "state-v1",
            "amount-v1",
            Instant.parse("2026-12-09T10:04:30Z"),
            log.subList(0,5).stream()
                .map(StreamStateRecovery.Receipt::event)
                .toList(),
            5,
            new BigDecimal("500")
        );

        List<StreamStateRecovery.ManifestItem> manifest =
            new ArrayList<>();
        Instant w0 = Instant.parse(
            "2026-12-09T10:00:00Z");
        Instant w1 = Instant.parse(
            "2026-12-09T10:05:00Z");
        for (int n=1;n<=10;n++) {
            manifest.add(new StreamStateRecovery.ManifestItem(
                String.format("e%02d",n),
                n<=5 ? w0 : w1
            ));
        }

        var result = StreamStateRecovery.recover(
            checkpoint,log,manifest);
        System.out.println(result);
        // restoredNextOffset=105
        // proposedNextOffset=112
        // restoredLogicalEvents=5
        // replayedPhysicalReceipts=7
        // verifiedDuplicateReceipts=2
        // recoveredLogicalEvents=10

        result.windows().forEach(System.out::println);
        // W0 expected5 observed5 matched5 missing0 unexpected0
        //    PASS4 FAIL1 validPassAmount=500 RECOVERED_DQ_HOLD
        // W1 expected5 observed5 matched5 missing0 unexpected0
        //    PASS4 FAIL1 validPassAmount=400 RECOVERED_DQ_HOLD
    }
}
```

### 8.3. Tính đúng và giới hạn quan trọng của Java demo

1. Hàm `restore` kiểm tra header rule/state versions, key uniqueness và count/pass-sum **nhưng không xác thực chữ ký/checksum checkpoint**. Production phải bổ sung storage manifest đã commit và integrity verification trước khi deserialize.
2. Hàm `recover` **không chọn worker owner/lease** hoặc tương tác broker transaction; có thể chạy lại để kiểm chứng logic, không chứng minh protocol của hệ thống thật.
3. `nextOffsetCandidate=112` là con trỏ **được đề xuất**, **không được commit** cho đến khi snapshot state/output tương ứng đã bền vững. Trong code không có chức năng commit.
4. `sourceLog` được truyền vào gồm cả offsets100–104 nhưng bộ khôi phục **chỉ replay offsets>=105**. Prefix dùng xây checkpoint giả lập trong demo. Production không đòi mọi source giữ toàn bộ prefix nếu checkpoint đủ tin cậy.
5. Code từ chối same-ID/version payload conflict; không tự chọn payload mới nhất theo offset.
6. Amount NULL được giữ như một logical event và làm FAIL required amount. Không biến e08 thành missing source chỉ vì SUM bỏ NULL.
7. `windowStart` dựa trên UTC/epoch; event-time window/rule version phải đúng với checkpoint. Với session/hopping/zone-based calendar windows phải dùng toán membership khác.
8. Code từ chối manifest rỗng thay vì báo 100% quality. Trong production nếu expected count hợp pháp bằng 0, cần **expected-empty marker được xác nhận** và policy riêng.
9. Với `source_event_version=v2` được duyệt, không được dùng nguyên map khóa `event_id` để ghi đè state v1; cần revision/correction semantics riêng.
10. `record Event` và `BigDecimal` chỉ minh họa source scope một tenant/currency. Muốn đa nguồn, đưa composite key và currency/event type vào data contract và validation.

### 8.4. Test cases quan trọng để người học tự thực hiện

| Thay đổi | Kết quả mong đợi |
|---|---|
| Đảo thứ tự input log rows. | Cùng recovered counts/sums vì replay sort theo offset. |
| Bỏ receipt offset110 e02. | Replay6 receipts, duplicate1, recovered10, totals không đổi. |
| Bỏ offset111 e09. | Replay6 receipts, duplicate1, recovered10, totals không đổi. |
| Bỏ offset109 e10. | Recovered9, W1 matched4/5, missing1, pass sum290. |
| Sửa amount của receipt110 e02 từ200→201 với cùng ID/version. | **BLOCK identity conflict**, không chọn một payload ngẫu nhiên. |
| Đổi C1 cursor thành109 nhưng vẫn giữ state e01–e05. | W1 thiếu e06/e07/e08; e09 có thể xuất hiện lại ở offset111 nhưng không bù được các event mất. |
| Thay `stateSchemaVersion=state-v2` khi chưa migrate. | `CHECKPOINT_VERSION_OR_HEADER_INVALID`. |
| Xóa e03 khỏi C1 state nhưng giữ `expectedSavedEventCount=5`. | `CHECKPOINT_STATE_CONTROL_MISMATCH`. |
| Ghi phiên bản sink W1 290 rồi append 400. | Dashboard sai 690; idempotent upsert/retract sửa thành400. |
| Đổi source partition ID/epoch mà không mapping. | Startup preflight BLOCK; không tin một cursor trần. |

**Cảnh báo về test cursor=109:** e06–e09 vẫn có thể xuất hiện trong một hệ thống khác qua durable inbox/reference store, nhưng **bộ ví dụ chỉ có checkpoint state C1 và replay source**, nên mất chúng là kết quả đúng của kịch bản cursor không nhất quán. Đây là lý do không được ghép state C1 với cursor RAM109.

## 9. PostgreSQL: bảo vệ sink khỏi duplicate publication sau crash

Trong phần này, PostgreSQL là **một lựa chọn kiến trúc minh họa**. Nhiều stream engines có transactional sink hoặc changelog/retraction riêng; không cần ép mọi hệ thống vào database. Điều cần giữ là:

1. **Stable identity** cho logical window và mỗi publication revision.
2. **Không append lại cùng revision** thành một dòng doanh thu mới.
3. **Revision mới thay thế/correct bản cũ** hoặc có retraction/delta semantics.
4. **Fencing** không cho writer cũ commit output sau khi worker mới tiếp quản.
5. Output/offset/worker state có điểm giao dịch hoặc reconciliation đủ để crash không gây mất/nhân effect.

### 9.1. Hai bảng: lịch sử version và current projection

```sql
CREATE TABLE dq_window_publication_history (
    source_system      text NOT NULL,
    tenant_id          text NOT NULL,
    window_start       timestamptz NOT NULL,
    rule_set_version   text NOT NULL,
    revision           bigint NOT NULL,
    writer_epoch       bigint NOT NULL,
    input_snapshot_ref text NOT NULL,
    payload_digest     text NOT NULL,
    observed_n         bigint NOT NULL,
    pass_n             bigint NOT NULL,
    fail_n             bigint NOT NULL,
    valid_pass_amount  numeric NOT NULL,
    dq_status          text NOT NULL,
    created_at         timestamptz NOT NULL,
    PRIMARY KEY (
        source_system, tenant_id,
        window_start, rule_set_version, revision
    )
);

CREATE TABLE dq_window_publication_current (
    source_system      text NOT NULL,
    tenant_id          text NOT NULL,
    window_start       timestamptz NOT NULL,
    rule_set_version   text NOT NULL,
    revision           bigint NOT NULL,
    writer_epoch       bigint NOT NULL,
    payload_digest     text NOT NULL,
    observed_n         bigint NOT NULL,
    pass_n             bigint NOT NULL,
    fail_n             bigint NOT NULL,
    valid_pass_amount  numeric NOT NULL,
    dq_status          text NOT NULL,
    PRIMARY KEY (
        source_system, tenant_id,
        window_start, rule_set_version
    )
);

CREATE TABLE dq_stream_writer_ownership (
    source_system    text NOT NULL,
    tenant_id        text NOT NULL,
    source_partition text NOT NULL,
    active_epoch     bigint NOT NULL,
    lease_expires_at timestamptz NOT NULL,
    PRIMARY KEY (
        source_system,tenant_id,source_partition
    )
);
```

Một output version có khóa unique **bao gồm revision**; `current` có khóa **không gồm revision** vì giữ projection mới nhất. Cột `valid_pass_amount` là số đo của **cả phiên bản cửa sổ**, không phải “delta cần cộng vào số cũ”. Bảng history giữ evidence phục vụ audit, current phục vụ consumer. Raw failure/quarantine data nằm ở store được phân quyền riêng.

### 9.2. Ghi revision mới với kiểm tra ownership

Mô hình transaction (các tham số `:...` phải được bind bởi ứng dụng/driver):

```sql
BEGIN;

-- Khóa ownership khi kiểm tra writer epoch.
SELECT active_epoch,lease_expires_at
FROM dq_stream_writer_ownership
WHERE source_system=:source_system
  AND tenant_id=:tenant_id
  AND source_partition=:source_partition
FOR UPDATE;

-- Ứng dụng BẮT BUỘC xác minh đúng một hàng:
-- active_epoch=:writer_epoch AND lease_expires_at>now().
-- Nếu không đạt: ROLLBACK, không chạy các lệnh ghi bên dưới.

INSERT INTO dq_window_publication_history (
    source_system,tenant_id,window_start,rule_set_version,
    revision,writer_epoch,input_snapshot_ref,payload_digest,
    observed_n,pass_n,fail_n,valid_pass_amount,
    dq_status,created_at
) VALUES (
    :source_system,:tenant_id,:window_start,:rule_set_version,
    :revision,:writer_epoch,:input_snapshot_ref,:payload_digest,
    :observed_n,:pass_n,:fail_n,:valid_pass_amount,
    :dq_status,now()
);

INSERT INTO dq_window_publication_current (
    source_system,tenant_id,window_start,rule_set_version,
    revision,writer_epoch,payload_digest,
    observed_n,pass_n,fail_n,valid_pass_amount,dq_status
) VALUES (
    :source_system,:tenant_id,:window_start,:rule_set_version,
    :revision,:writer_epoch,:payload_digest,
    :observed_n,:pass_n,:fail_n,:valid_pass_amount,:dq_status
)
ON CONFLICT (
    source_system,tenant_id,window_start,rule_set_version
)
DO UPDATE SET
    revision=EXCLUDED.revision,
    writer_epoch=EXCLUDED.writer_epoch,
    payload_digest=EXCLUDED.payload_digest,
    observed_n=EXCLUDED.observed_n,
    pass_n=EXCLUDED.pass_n,
    fail_n=EXCLUDED.fail_n,
    valid_pass_amount=EXCLUDED.valid_pass_amount,
    dq_status=EXCLUDED.dq_status
WHERE dq_window_publication_current.revision
      < EXCLUDED.revision
  AND dq_window_publication_current.writer_epoch
      <= EXCLUDED.writer_epoch;

COMMIT;
```

**Giới hạn và quy tắc bắt buộc:**

- Đây là **mẫu transaction**, không phải một script hoàn chỉnh tự fail khi ownership query trả sai; **ứng dụng phải kiểm tra row/epoch và ROLLBACK trước INSERT**. Ở hệ thống thật nên đặt logic trong stored procedure/server-side service để không thể bỏ qua fencing check.
- Replay cùng `(window,revision)` sẽ gặp unique conflict ở history; application phải kiểm tra **payload_digest và publication metadata cũ**. Nếu trùng chính xác, trả kết quả idempotent **already applied**; nếu khác, **BLOCK_SAME_REVISION_CONFLICT**. Không dùng `ON CONFLICT DO NOTHING` mù để che mâu thuẫn.
- Nếu update current không ghi hàng vì revision cũ/epoch stale, ứng dụng phải xem đó là **stale write hoặc duplicate** và xác minh; không tự nhận publish thành công.
- Trong một checkpoint-aware engine, việc ghi DB ở trên phải được phối hợp với **source offset/engine state** bằng protocol được hỗ trợ. Transaction DB đơn lẻ **không thể atomically commit offset ở broker khác**.
- `window_start` và `rule_set_version` không đủ phân biệt các window types nếu hệ thống có hopping/session hoặc window size thay đổi; production bổ sung `window_end,window_spec_version,source_partition_scope` theo contract.

### 9.3. ACK, outbox và publication transaction

Nếu source và destination nằm ở hai hệ thống không chia sẻ transaction, một phương án thường dùng là:

```text
Durable source inbox / checkpoint
        |
        v
DB transaction: accepted state + outbox publication
        |
        v
Commit
        |
        v
ACK source theo protocol hỗ trợ
        |
        v
Outbox publisher: at-least-once delivery
        |
        v
Sink inbox: stable operation ID + payload digest
        |
        v
Apply if new; reject mismatched replay
```

**Không bỏ qua thế khó của external side effects:** một sink có thể thực hiện thành công nhưng response lost. Khi outbox gửi lại, sink cần nhận ra **cùng business operation** để không tạo effect thứ hai. Cần lưu `outbox_id,operation_id,window_revision,payload_digest,published_at,delivery_attempts`; với quyền giao dịch, inbox marker và sink effect phải được ghi **trong cùng transaction ở phía sink**.

### 9.4. Phát lại phiên bản W1 có nghĩa gì?

Giả sử:

```text
Before crash:
  (W1, revision=1, amount=290, status=PROVISIONAL)

After restart:
  (W1, revision=2, amount=400, status=RECOVERED_DQ_HOLD)
```

Một current projection chọn revision 2 ⇒ **W1=400**. Nếu store **append-only**, consumer phải chọn latest revision theo key hoặc áp cặp **retract(revision1)+insert(revision2)**, không tính `290+400`.

**Cẩn trọng:** Nếu e06–e09 được viết ra sink như **event-level effects** với operation keys, việc phát lại e06–e09 phải idempotent, còn e10 là effect mới. Nếu báo cáo window được tính từ event-level store đã dedupe, không cần append cùng aggregate một lần nữa.

### 9.5. Một truy vấn kiểm tra current vs history

Sau recovery, kiểm tra projection hiện tại có trỏ đúng phiên bản history và nội dung trùng:

```sql
SELECT
    c.source_system,c.tenant_id,c.window_start,
    c.rule_set_version,c.revision,
    c.valid_pass_amount AS current_amount,
    h.valid_pass_amount AS history_amount,
    CASE
        WHEN h.revision IS NULL THEN 'MISSING_HISTORY_REVISION'
        WHEN c.payload_digest IS DISTINCT FROM h.payload_digest
          OR c.observed_n IS DISTINCT FROM h.observed_n
          OR c.pass_n IS DISTINCT FROM h.pass_n
          OR c.fail_n IS DISTINCT FROM h.fail_n
          OR c.valid_pass_amount IS DISTINCT FROM h.valid_pass_amount
            THEN 'CURRENT_HISTORY_MISMATCH'
        ELSE 'MATCH'
    END AS projection_check
FROM dq_window_publication_current AS c
LEFT JOIN dq_window_publication_history AS h
  ON h.source_system=c.source_system
 AND h.tenant_id=c.tenant_id
 AND h.window_start=c.window_start
 AND h.rule_set_version=c.rule_set_version
 AND h.revision=c.revision;
```

Query trên kiểm tra **internal consistency** của hai bảng nhưng chưa xác nhận source/control total độc lập. Đồng thời phải so với expected manifest, event-level outcomes và consumer delivery/ack ledger; nếu source bị thiếu cả partition, current/history vẫn có thể khớp nhau và cùng thiếu dữ liệu.

## 10. Bộ kiểm tra sau khi khởi động lại theo ba lớp

### 10.1. Lớp A — Checkpoint và nguồn

Kiểm tra:

```text
checkpoint_id/epoch/schema_version/commit_marker
checksum_valid / manifest_signature_valid
source_partition_assignment / ownership_epoch
restored_source_offset_vector
source_first_available_offsets / retention_age
restored_watermarks / timers / window state sizes
state_schema_compatibility / reference_snapshot_ids
replay_start_offset / replay_end_offset
checkpoint_after_replay_id / committed_next_offsets
```

**Phải có mốc đầu–cuối** để biết đã replay đủ phần cần thiết, chứ không chỉ “read task completed”. Với source nhiều partitions, so vector per partition; một input partition bị bỏ sót không bị phát hiện nếu chỉ xem tổng row count trên source còn lại.

### 10.2. Lớp B — Logical event quality và population

Kiểm tra:

```text
expected_manifest_id/version, source as_of
expected logical events, restored logical events
matched expected keys, missing keys, unexpected keys
physical receipts, replay receipts, verified redeliveries
same-ID/version conflicts, null/invalid event keys
rule PASS, FAIL, NOT_EVALUATED, NOT_APPLICABLE
rule evaluation coverage, source presence
window counts, valid amount sums, currency
late-after-final events, watermark/arrival SLA
```

Trong ví dụ, W0 và W1 có 5 expected mỗi window, đủ matched5, nhưng **mỗi window vẫn có một FAIL**. Tương đương:

\[
\mathrm{ExpectedPresence}=10/10=100\%.
\]

\[
\mathrm{PassAmongEvaluated}=8/(8+2)=80\%.
\]

**Không viết “data quality100%” vì source presence100%**. Độ đầy đủ và độ hợp lệ đang trả lời hai câu hỏi khác nhau.

### 10.3. Lớp C — Sink, consumer và end-to-end

Kiểm tra:

```text
output_key + publication_revision
last_committed_window_revisions
outbox_pending/committed/published counts
sink_inbox_duplicate_suppression counts
writer_epoch / stale_write_rejections
accepted_effect_count / rejected/quarantined count
current vs history projection checks
downstream consumer ack + watermarks
total amounts by window/currency/source
backfill/retraction/correction tickets
```

**Không đánh recovery PASS ở end-to-end** khi source/state đã đúng nhưng `outbox_pending>0` quá SLA hoặc consumer vẫn giữ W1 amount 690. Ngược lại, một sink có số tiền đúng do **hai sai lệch bù nhau** cũng cần đối soát event IDs, outcome và keys, không chỉ nhìn SUM.

### 10.4. Một bảng so sánh trước/sau

| Check | C1 đã commit | Trước crash (RAM/provisional) | Sau restore/replay, nếu đúng |
|---|---:|---:|---:|
| Durable source next offset | 105 | **105** (RAM cursor109 không commit) | 112 **chỉ sau checkpoint mới** |
| W0 logical events | 5 | 5 | **5** |
| W0 PASS/FAIL | 4/1 | 4/1 | **4/1** |
| W0 PASS amount | 500 | 500 | **500** |
| W1 logical events | 0 | 4 (chưa checkpoint) | **5** |
| W1 PASS/FAIL | 0/0 | 3/1 | **4/1** |
| W1 PASS amount | 0 | 290 | **400** |
| Source duplicate suppression | checkpoint state e01–e05 | chưa xử lý redelivery110/111 | **2** |
| Expected manifest coverage | 5/10 tại C1 | 9/10 trong RAM | **10/10** |
| Sink current W1 | chưa có W1 | có thể provisional 290 | **400**, revision-aware |

Đây là **ba loại snapshot khác nhau**: C1 bền vững; RAM trước crash có thể mất; restored state mới phải được checkpoint lại. Không dùng `RAM cursor109` để lập một durable historical truth. Nếu hệ thống log mọi provisional publication, phải đánh nhãn **PROVISIONAL/UNCOMMITTED** và có cách invalidate/retract sau crash.

## 11. Những tình huống phục hồi khó và cách ra quyết định

### 11.1. Checkpoint hợp lệ nhưng nguồn đã hết retention

Ví dụ checkpoint C1 yêu cầu đọc từ offset105, nhưng broker đã xóa mọi offset trước110:

```text
C1 next_offset = 105
broker earliest readable offset = 110
recovery gap = 105..109
```

Lúc này **không được tự bắt đầu ở offset110** rồi công bố recover thành công. Năm logical events e06–e10 có thể bị thiếu hoặc một phần đã được lưu ở một store khác nhưng cần được **chứng minh**. Các hướng xử lý hợp lệ:

1. Tìm raw durable inbox/archive/source snapshot lưu đủ offsets105–109.
2. Khôi phục từ một committed snapshot khác **có đủ state và positions** tương thích.
3. Thực hiện **source-approved backfill** hoặc resnapshot, kiểm tra duplicates/CDC version và đối soát manifest.
4. Nếu không phục hồi được đầy đủ, báo `RECOVERY_BLOCKED_SOURCE_GAP`, nêu phạm vi event/time bị ảnh hưởng và consumer impact.

Broker retention, source high watermark và checkpoint age phải được giám sát **trước** khi crash xảy ra. Checkpoint một tuần tuổi trong broker retention ba ngày là dấu hiệu rủi ro recovery mất dữ liệu, ngay cả khi pipeline hiện đang RUNNING.

### 11.2. Checkpoint mới chưa commit nhưng có object file

Một snapshot C2 có các file state đã upload một phần nhưng **chưa có commit marker/manifest**. Không được chọn C2 vì file có modified time mới nhất. Chọn C1 nếu hợp lệ; phải kiểm tra source còn cho replay từ cursor C1. Các state handles không được reference bởi manifest committed có thể được garbage collect sau retention policy, không được xem chúng là một fallback được chứng nhận.

### 11.3. Checkpoint bytes hợp lệ nhưng sai schema hoặc semantics

Ví dụ rule amount v1 chấp nhận amount0, trong khi v2 đòi amount dương. Một checkpoint v1 có outcome PASS của event amount0. Nếu sau deploy operator mới đọc v1 state mà không reevaluate, kết quả lịch sử có thể **mang nhãn v2 nhưng thực tế tính theo v1**.

Chọn một trong hai hướng rõ:

- **Reproduce:** khởi chạy đúng v1 và đối soát kết quả đã công bố, rồi nâng cấp có kiểm soát.
- **Re-evaluate:** phê duyệt rule v2, chạy lại từ raw/reference snapshot với version mới, công bố **run/revision mới**.

Không tự “đổi nhãn version” trên output cũ. Các migration state serializer cũng cần kiểm soát type, key serializer, timer state và tương thích rescaling/partition assignments.

### 11.4. CDC resnapshot và delete/tombstone

Một nguồn CDC có thể phục hồi bằng:

- **Resume log from recorded source positions** nếu offsets, snapshots và transaction boundaries còn hợp lệ.
- **Resnapshot current table** với high-watermark handshake và CDC catch-up protocol để không thiếu/kép changes.
- **Backfill historical change events** nếu mục tiêu là kiểm toán log, không chỉ current snapshot.

**Không so trực tiếp** số CDC change events với số current business rows. Một order có INSERT, UPDATE, DELETE có thể tạo ba change events nhưng không còn row trong current state. Chọn rõ `change-event grain` hay `current-state grain`. Nếu tombstone mất trong replay, source state có thể giữ các order đã bị xóa, làm `COUNT` và sums tăng giả.

### 11.5. Rescaling từ 2 workers lên 4 workers

State theo key có thể được phân phối lại từ workers cũ sang workers mới. Cần:

1. Restore từ checkpoint có **key group/state serializer metadata** đủ.
2. Bảo đảm mỗi key có đúng một owner active tại epoch mới.
3. Fencing các task đã ngừng nhưng còn chạy thread/network call.
4. Khôi phục timer/watermark state; không chỉ chia đôi counts theo số workers.
5. So control totals/key counts **toàn tập** và theo partition trước–sau rescale.
6. Kiểm tra outbox/sink revisions không bị commit song song từ hai owners.

**Chia aggregate SUM thành bốn phần bằng nhau** không tái tạo được keyed state nếu phân bố key không đồng đều hoặc rule có state phức tạp. Rescale phải được engine/state backend hoặc migration có bằng chứng thực hiện theo key semantics.

### 11.6. Một source partition bị gắn nhầm là idle

Operator có thể cho watermark global tiến nhờ đánh dấu partition B idle. Nếu B trở lại với các event time cũ, window trước đó có thể đã final. Đây là vấn đề **timeliness/source liveness**, không tự chứng minh amount data sai.

Giữ:

- `watermark_per_source_partition` và `idle_since`.
- Source sequence/offset liveness, expected manifest/watermark của producer.
- `late_after_final`, owner, correction/retraction policy.
- Before/after window revisions và consumer acknowledgments.

Nếu có expected events bị mất trong lúc B idle, **source completeness FAIL** phải xuất hiện dù technical watermark vẫn tiến thành công.

### 11.7. Sự kiện trùng ID nhưng khác source version

`e02/v1` amount200 có thể nhận `e02/v2` amount210 như một **source-approved correction**. Nó không phải verified redelivery của v1. Theo policy:

- Nếu current-state semantics: revision v2 có thể **thay thế** v1 và tăng W0 PASS amount **+10** (nếu vẫn thuộc W0 và mọi rule PASS).
- Nếu change-event semantics: v2 là **một change event** riêng, được xử lý theo operation/version và downstream correction.
- Nếu v2 không có source approval/sequence: **identity conflict/review**, không tự lấy amount mới nhất vì ingested_at lớn.

Một state table chỉ key theo `event_id` và luôn `put(event)` sẽ che lịch sử. Dedupe và CDC revision resolution là hai phần riêng, cần version, provenance, event time và rule semantics.

### 11.8. Failover kép và network partition

Worker A mất kết nối coordinator, coordinator cấp epoch mới cho B. A vẫn có thể hoàn thành HTTP request cũ. **Lease trên coordinator** không thể hủy một request đã rời process; muốn an toàn cần:

- Downstream kiểm tra fencing epoch hoặc operation idempotency.
- Giao dịch trạng thái/source positions reject stale epoch.
- Alert khi detect multiple active writers, revision regression hoặc inconsistent output.
- Nếu đã gây double effect không thể thu hồi tự động, cần **business compensation/reconciliation** do owner phê duyệt.

Đừng mô tả “exactly once” nếu external sink không có bất kỳ phương án chống trùng nào.

## 12. Observability và SLO cho recovery

### 12.1. Sáu nhóm signal không được thay bằng một nút xanh

| Nhóm | Metric nên có | Ý nghĩa |
|---|---|---|
| **Checkpoint health** | Last committed checkpoint age, duration, success/failure count, state size, digest errors. | Có snapshot phục hồi được gần đây không? |
| **Restore health** | Last restore checkpoint ID, restore duration, schema compatibility errors, worker epochs. | Task có nạp đúng và được sở hữu đúng không? |
| **Replay progress** | Per-partition next offset vs source high watermark, replay backlog, duplicate suppression. | Có còn backlog hay gap? |
| **Window/time semantics** | Restored watermark/timer count, watermark lag, late-after-final, revision count. | Cửa sổ hoạt động đúng sau restart không? |
| **Rule/source DQ** | Expected presence, evaluation coverage, FAIL/NOT_EVALUATED, critical reason codes. | Data đã đủ, đúng và có kết luận? |
| **Sink/consumer** | Outbox pending, last committed revision, delivery retry, stale epoch reject, current-history mismatch. | Output có mất/nhân hoặc chưa được consumer nhận? |

Đặt `RECOVERY_STAGE` rõ, ví dụ `RESTORING`, `REPLAYING`, `RECONCILING`, `CHECKPOINTING`, `RELEASED` hoặc `BLOCKED`. Một process có liveness nhưng đang `RECONCILING` chưa nên được tính là business-ready theo quy định của consumer.

### 12.2. Định nghĩa metric bằng grain và mẫu số

| Metric | Công thức | Lưu ý |
|---|---|---|
| `replay_physical_receipts` | Số transport/log records đã đọc trong đoạn replay. | Có thể chứa redelivery; không gọi logical events. |
| `replay_new_logical_events` | Số event/version mới sau dedupe và conflict resolution. | Chỉ tính khi identity đã xác minh. |
| `verified_replay_duplicates` | Receipt lặp cùng key/version/payload đã xác minh. | Đừng gộp payload conflict. |
| `source_presence_pct` | Matched expected logical IDs / expected IDs. | Cần manifest độc lập; nếu không có là N/A. |
| `rule_coverage_pct` | PASS+FAIL / applicable evaluated population cần kiểm tra. | Phải kể NOT_EVALUATED/missing finals vào denominator applicability đúng. |
| `pass_among_evaluated_pct` | PASS / (PASS+FAIL). | Không đại diện toàn source nếu coverage thấp. |
| `sink_effect_coverage_pct` | Committed unique logical effects / approved effects expected. | Không dùng số physical publish attempts. |
| `checkpoint_recovery_lag` | Source high watermark offset/time − committed state position. | Đo per partition; tránh cộng offsets giữa partitions. |
| `restore_time` | Thời gian từ bắt đầu restore đến nạp state xong. | Khác `time_to_business_ready`. |
| `time_to_business_ready` | Thời gian từ detection/failover đến checkpoint+reconcile+publish gate pass. | Có thể lâu hơn restore nhiều lần do backfill/sink. |
| `checkpoint_age` | Current time − checkpoint creation/commit time. | Không chứng minh nguồn hiện đủ dữ liệu. |
| `late_after_restore` | Logical events quá hạn do restart/replay theo policy. | Tách với broker redelivery và processing-time delay. |

Nếu denominator bằng 0 hoặc expected manifest không tồn tại, ghi **N/A/NOT_EVALUATED** với reason. Không tự `100%` vì **0 failed events** trong một cửa sổ rỗng hoặc chưa chạy rule.

### 12.3. Ví dụ mục tiêu SLO minh họa

Các ngưỡng sau **chỉ là minh họa**; cần phê duyệt theo độ rủi ro, throughput và consumer:

| SLO/alert | Ví dụ ngưỡng | Phản ứng |
|---|---|---|
| `CHECKPOINT_TOO_OLD` | Last committed checkpoint quá 15 phút. | Kiểm tra coordinator/storage/source retention. |
| `RESTORE_FAILED` | Không restore được từ checkpoint committed. | BLOCK và owner incident. |
| `SOURCE_POSITION_UNAVAILABLE` | Earliest readable offset lớn hơn checkpoint next offset. | BLOCK, tìm raw archive/backfill. |
| `REPLAY_STALLED` | Backlog không giảm trong khoảng giám sát. | Kiểm tra consumer lag, worker, source lease. |
| `DUPLICATE_SUPPRESSION_SPIKE` | Tỷ lệ verified redelivery tăng bất thường. | ACK failures, retries và rebalances. |
| `IDENTITY_CONFLICT` | Same ID/version có payload khác. | Quarantine/block affected scope, không dedupe mù. |
| `SINK_REVISION_REGRESSION` | Current revision giảm hoặc duplicate op bất nhất. | Block publication, kiểm tra fencing/idempotency. |
| `WINDOW_PRESENCE_GAP` | Matched expected IDs thấp hơn hợp đồng sau SLA. | Source completeness incident. |
| `CRITICAL_RULE_FAILURE` | Ít nhất một critical FAIL chưa xử lý. | HOLD affected dataset/partition theo policy. |
| `WATERMARK_REGRESSION` | Sau restore timestamp/window progression không hợp lý. | Kiểm tra timer/state migration/idle partition. |
| `RECOVERY_EVIDENCE_MISSING` | Không có checkpoint manifest/source snapshot/ref. | Không đánh technical recovery certified. |

**Cân bằng alert:** một replay có nhiều receipt nhưng không có missing/duplicate effects có thể là hoạt động bình thường. Ngược lại, consumer báo `RUNNING` và checkpoint duration tốt nhưng source mất partition là thất bại data completeness. Phải kết hợp signals **theo source/tenant/window/rule/revision** để tránh vừa báo động giả, vừa bỏ sót lỗi.

### 12.4. Dashboard ví dụ cho golden dataset

| Thuộc tính | Giá trị sau recovery | Trạng thái |
|---|---|---|
| Restored checkpoint | C1, cursor105, epoch41 | Theo checkpoint committed. |
| New writer epoch | 42 | Cần kiểm tra fencing. |
| Replay source receipts | 7 | Tính từ offsets105–111. |
| Verified duplicate receipts | 2 | e02, e09; không cộng logic. |
| Recovered unique events | 10 | Match manifest 10. |
| Rule evaluated | 10 | PASS8, FAIL2. |
| W0/W1 PASS amounts | 500 / 400 | Correct sums. |
| Current sink W1 amount | 400 | Sau upsert/correction. |
| Window DQ status | HOLD | e04/e08 còn FAIL. |
| Post-replay durable checkpoint | **Chưa chứng minh** trong Java/SQL mẫu | Cần engine commit và readback thực tế. |

**Không được hiển thị Gate A=PASS chỉ vì code demo ra đúng các số**. Cần bằng chứng checkpoint mới đã commit, source positions, sink, ownership epoch và các versions theo contract. Bảng là **target state** phục vụ đối chiếu, không phải xác nhận một cluster thật đã được kiểm thử.

## 13. Runbook xử lý sự cố và quản trị dữ liệu sau restart

### 13.1. Khi thấy checkpoint không thể restore

1. **Chặn phát hành** output mới nếu chưa có bằng chứng trạng thái nhất quán; không xóa checkpoint lỗi.
2. Xem registry checkpoint committed, epoch, manifest version, storage generation, checksum và state handles.
3. Phân loại lỗi: object missing/corrupt, serializer incompatible, permission/ACL, expired storage, source offset unavailable, watermark/timer mismatch.
4. Xác minh **C1 hoặc checkpoint cũ hơn** có đủ source history để replay và sink idempotency hay không.
5. Nếu cần fallback/backfill, owner phê duyệt phạm vi, version, cutoff và downstream compensation.
6. Run recovery trong degraded state, lưu evidence trước/sau, không tự bật green gate khi task chỉ vừa chạy lại.

**Tuyệt đối không** sửa bytes checkpoint bằng cách bỏ qua một field serializer bắt buộc chỉ để chương trình nạp được. Nếu migration hợp lệ, cần versioned migration và chứng cứ state/control totals tương đương.

### 13.2. Khi recovered count thấp hơn manifest

Giả sử Golden dataset khôi phục được **9/10**, thiếu e10:

```text
technical_operator_status: RUNNING
checkpoint_restored: C1
expected_events: 10
recovered_events: 9
missing_expected: e10
source_presence: 90%
W1 PASS_amount: 290 (thay vì 400)
DQ: HOLD / RECOVERY_NOT_COMPLETE
```

Quy trình:

1. Kiểm tra source partition assignment, checkpoint next offset và source high-watermark offsets.
2. Kiểm tra broker retention, gaps, filter/parse/quarantine, worker log và source sequence.
3. Phân biệt **message chưa đến** với **đã nhận nhưng rule evaluator chưa ghi final result**.
4. Tìm e10 qua durable inbox/raw archive/source snapshot.
5. Reprocess đúng event/version, không tạo một fake e10 amount110 mà không có source evidence.
6. Recompute state/window, kiểm tra expected set, commit new checkpoint và sink revision có kiểm soát.

Nếu expected manifest **không có ID list**, chỉ có expected count, không được tuyên bố chắc event thiếu là e10; cần nói rõ `COUNT_MISMATCH/INSUFFICIENT_ID_EVIDENCE`.

### 13.3. Khi recovered count đúng nhưng sink sum vẫn sai

Giả sử operator báo W1=400, nhưng sink là690. Điều tra:

- Có **provisional W1=290** trước crash không?
- Sink dùng **append** hay **upsert/retraction**?
- Có stable `window_identity + revision` không?
- Có unique sink operation ID, payload digest và inbox ledger không?
- Publisher có gửi lại outbox sau crash; consumer có kiểm tra replay không?
- Có stale writer epoch41 phát lại sau khi epoch42 được cấp không?
- Có cùng event e09 bị ghi hai lần dù state dedupe đúng không?

**Không khắc phục bằng cách trừ 290 thủ công** trong production nếu không có bằng chứng nào tạo khoản đó: phải xác định record IDs/revisions thực sự bị nhân, phát correction/retract hợp lệ và giữ audit. Với tài chính, mọi thao tác bù trừ cần chứng từ và quyền phê duyệt.

### 13.4. Khi retry/redelivery tăng sau restart

Đếm theo hai grain:

```text
physical receipts processed after restore: 7
new logical events after C1:             5
verified redeliveries suppressed:        2
```

Nếu broker có thêm 100 receipts của e02, **đó là retry storm**, không phải 100 events mới. Tìm nguyên nhân ACK/circuit breaker/network/rebalance; giới hạn retry, backpressure và giữ dedupe. Nếu source ID/version/payload mâu thuẫn, không đưa nó vào số verified redelivery; phải có **identity conflict case**.

### 13.5. Khi watermark hoặc timers có biểu hiện bất thường

1. Xác định watermark-at-checkpoint và watermark đầu tiên sau restore.
2. So event-time progression với per-partition source watermarks, idle status và source heartbeat.
3. Xem timers đã được restore/migrate và có bị trigger trùng không.
4. Kiểm tra grace/allowed lateness, window size, timezone và rule version.
5. So những window bị **FINALIZED/RETRACTED/CORRECTED** theo revision.
6. Nếu event cũ đến sau final do một input partition khởi động chậm, lưu late side-output/correction; đừng tự discard không có audit.

Trong hệ thống có state TTL cho old windows, một late event vượt retention có thể không còn aggregate state để sửa. Cần archive/recompute path hoặc chính sách reject công khai, **không dựng state mới thiếu lịch sử rồi gọi corrected version đầy đủ**.

### 13.6. Khi có rủi ro dữ liệu nhạy cảm trong checkpoint

Checkpoint có thể chứa **raw event fields, idempotency keys, customer IDs hoặc record-level evidence**. Nó là một kho dữ liệu, không chỉ là file kỹ thuật. Áp:

- Encryption at rest/in transit, KMS/key rotation theo policy.
- Access control theo environment, source/tenant và service role; không gắn raw checkpoint link vào dashboard public.
- Audit access và quyền replay; đọc checkpoint cũ không được bỏ qua current data protection controls.
- Retention/backups/legal hold và deletion workflow khi có yêu cầu áp dụng.
- Không để stack traces/logs chứa raw PII từ serializer error hoặc quarantine.
- Bảo vệ object path/checkpoint manifest khỏi tampering, symlink/traversal và nhầm workspace.

Khi chia sẻ runbook/evidence, dùng **opaque evidence references**, counts, rule IDs và checksums có quyền phù hợp; không copy raw financial/customer payload sang ticket không bảo mật.

### 13.7. Mẫu ghi nhận một recovery incident

```text
incident_id: recovery-POS-2026-12-09
source: POS / training / partition-0
old_owner_epoch: 41
new_owner_epoch: 42
crash_detected_at: RECORDED_BY_INCIDENT_SYSTEM
last_committed_checkpoint: C1
checkpoint_next_offset: 105
checkpoint_state_schema: state-v1
rule_version: amount-v1
source_readable_range: 100..111 (golden dataset)
replay_range: 105..111
replay_physical_receipts: 7
new_logical_events: 5
verified_duplicate_receipts: 2
recovered_logical_events: 10
manifest_expected_events: 10
source_presence: 100%
rule_PASS: 8
rule_FAIL: 2
W0_PASS_amount: 500
W1_PASS_amount: 400
sink_current_W1: 400 (REQUIRES_ACTUAL_VERIFICATION)
new_checkpoint_id: NOT_YET_COMMITTED_IN_EXAMPLE
technical_gate: PENDING_TECHNICAL_EVIDENCE
business_quality_gate: HOLD_AMOUNT_FAILURES
evidence_refs: SECURE_REFERENCES_NOT_INCLUDED
owner / reviewer / remediation_ticket / downstream_impact
```

**Không điền giả** `technical_gate=PASS` hoặc `new_checkpoint_id=C3` nếu không có checkpoint mới thật. Mẫu này cố ý để placeholder mô tả **trường sẽ được hệ thống thực ghi**; nó không phải một tệp configuration thực hành để chạy và các placeholder này phải được thay bởi hệ thống vận hành khi xảy ra incident thật.

### 13.8. Điều kiện đóng incident recovery

Một incident chỉ nên đóng khi:

1. Chứng minh checkpoint được dùng **committed, integrity-valid, schema/rule-compatible**.
2. Source offsets và owner epoch được lưu bền vững, không có gap không giải thích.
3. Replay/dedupe được đối chiếu với expected population và source/reference snapshots.
4. Các critical issues được quarantine/HOLD hoặc có waiver có thẩm quyền, không tự PASS.
5. State/window revisions, outbox và sink/consumer effects **khớp logic**, không duplicate.
6. Có **checkpoint mới đã commit** sau replay và xác minh readback ở nơi có thẩm quyền.
7. Downstream/backfill/correction impacts đã được xử lý hoặc giao owner/SLA rõ.
8. Giữ audit trước–sau, rule/recovery policy versions, timeline và bằng chứng.

Nếu thiếu một trong các bằng chứng trọng yếu, giữ `RECOVERY_PARTIALLY_VERIFIED` hoặc `BLOCKED` theo policy, không chỉ đóng vì process lại chạy.

## 14. Bài thực hành: khôi phục có thể chứng minh đúng

Các bài tập dùng golden dataset ở mục 4: một nguồn, một tenant, một input partition, source offsets `100–111`, C1 committed `next_offset=105`, 5 saved events, 7 replay receipts, 2 verified duplicate receipts và 10 expected event IDs. Nếu không có chỉ dẫn khác, mọi thay đổi là **kịch bản độc lập**, không tích lũy từ bài trước.

### Bài 1 — Phân biệt các khái niệm

1. Giải thích sự khác nhau giữa restart process, restore checkpoint và recovery end-to-end.
2. Vì sao checkpoint chứa offset nhưng không chứa keyed state có thể làm mất dữ liệu?
3. Vì sao checkpoint chứa state nhưng không có source cursor nhất quán có thể làm tăng duplicate?
4. Khi nào replay là thao tác phục hồi bình thường? Khi nào replay là một yêu cầu correction/backfill mới?
5. “Exactly-once state semantics” có bảo đảm HTTP payment API không gọi hai lần không?
6. Cùng `event_id` nhưng version v2/amount khác v1 có luôn là transport duplicate không?
7. Chỉ đọc được file checkpoint có đủ để gắn nhãn DATA_QUALITY PASS không?
8. Khi nào nên dùng savepoint/migration thay vì blind restore checkpoint cũ?

### Bài 2 — Tính lại golden dataset

1. Nêu rõ checkpoint C1 đã bao phủ những offsets nào và `next_offset` nghĩa là gì.
2. Trước crash, operator đã xử lý những sự kiện nào sau checkpoint và tạo W1 aggregate bao nhiêu?
3. Sau restart từ C1, hãy liệt kê **7 receipts phải replay** và phân loại NEW/DUPLICATE.
4. Tính số physical receipts toàn log, số recovered logical events và số verified redelivery surplus.
5. Tính PASS/FAIL và `validPassAmountSum` của W0/W1.
6. Tính source presence theo manifest 10 expected IDs, và PASS among evaluated.
7. Tính unique numeric SUM khi gồm e04 âm, nhưng e08 null; so với PASS amount SUM.
8. Tính raw numeric SUM nếu cộng cả hai redeliveries.
9. Vì sao biết raw receipts count=12 không đủ để kết luận 12 business events?
10. Nếu checkpoint/replay chưa tạo checkpoint mới, có được durable commit `next_offset=112` ngay không?

### Bài 3 — Thử các con trỏ phục hồi sai

1. Nếu C1 state chỉ có e01–e05 nhưng dùng cursor RAM `next_offset=109`, trong model bài này sẽ thiếu những events nào?
2. Khi đọc từ offset109 trở đi, có thể nhận được lại event e02/e09 qua redelivery; vì sao điều đó **không chứng minh** các event e06–e08 đã được khôi phục?
3. Nếu source earliest readable offset là110 nhưng C1 yêu cầu105, controller nên làm gì?
4. Một checkpoint C2 có state e01–e10 nhưng file đang upload, không có committed manifest. Có được chọn C2 không?
5. Nếu C1 corrupt nhưng C0 committed cursor100 còn hợp lệ, cần xác minh điều kiện gì trước khi fallback?
6. Nếu không có raw archive/source snapshot và broker đã xóa đoạn cần replay, có thể gọi recovery success không?
7. Với nhiều partitions, vì sao không thể thay offset vector bằng một tổng offset duy nhất?

### Bài 4 — Output đã ghi nhưng checkpoint chưa commit

1. W1 provisional `290` đã được sink append; sau restart W1 recovered `400`. Nếu cộng cả hai, output sai bao nhiêu?
2. Nếu event-level sink đã nhận e06–e09 rồi nhận lại e06–e10, tác động double count ở amount PASS là bao nhiêu?
3. Đề xuất stable **event effect key** và stable **window publication key**.
4. Khi cùng revision được phát lại với cùng digest, sink nên làm gì?
5. Khi cùng revision được phát lại nhưng khác digest, sink nên làm gì?
6. Khi revision 2 đến sau revision1, sink dùng append table thì consumer phải làm gì?
7. Vì sao DB outbox commit thành công không bảo đảm broker consumer đã nhận đúng một lần?
8. Worker A epoch41 vẫn cố publish sau khi B epoch42 nhận ownership. Cần bảo vệ gì?

### Bài 5 — Trạng thái, watermark và version

1. Một checkpoint chỉ lưu counts/sums nhưng không lưu dedupe keys/timers có rủi ro gì?
2. Nếu restart tự đặt watermark=`now()`, event time cũ khi replay có thể bị xử lý sai thế nào?
3. Một Kafka source partition idle trong lúc failover, cần bằng chứng gì để biết nó thực sự không có expected events?
4. Khi rescale từ 2 lên 4 workers, có được chia mỗi SUM đều cho 2 và coi state migrated không?
5. Nếu source correction `e02/v2 amount210` thay v1 amount200, W0 total PASS có thể đổi bao nhiêu theo current-state semantics?
6. Nếu business rule đổi từ `amount>=0` sang `amount>0`, có thể chỉ đổi nhãn rule trên checkpoint cũ không?
7. Nếu dedupe TTL hết trước khi redrive xảy ra, rủi ro gì và những phương án kiểm soát nào?
8. Nếu source schema phiên bản mới không tương thích serializer cũ, phương án nào an toàn?

### Bài 6 — PostgreSQL CTE và kiểm tra dữ liệu

1. Chạy câu SQL tự chứa mục 7.1 trong PostgreSQL 14+, xác minh hai dòng W0/W1.
2. Nếu bỏ offset110 (redelivery e02), `replay_receipts_n` và `verified_redelivery_surplus` đổi thế nào?
3. Nếu bỏ offset111 (redelivery e09), expected presence và PASS SUM có thay đổi không?
4. Đổi amount offset110 từ 200 thành201, cùng e02/v1; preflight phải báo gì? Có được chọn representative `ROW_NUMBER=1` không?
5. Xóa offset109 e10 khỏi source log nhưng không xóa e10 trong manifest. Window nào thiếu và bao nhiêu?
6. Nếu bỏ e04 khỏi checkpoint events nhưng checkpoint header vẫn ghi saved state 5, vì sao cần check checkpoint integrity riêng ngay cả khi SQL có thể tạo một kết quả?
7. Nếu `e08 amount=NULL`, tại sao `COUNT(amount)` khác `COUNT(*)`?
8. Nếu lấy `expected` từ kết quả `canonical` thay vì manifest, có thể mất loại cảnh báo nào?
9. Khi cùng event ID xuất hiện ở hai tenant, JOIN và GROUP BY phải được mở rộng ra sao?

### Bài 7 — Java 17 khôi phục và đối soát

1. Chạy `StreamStateRecoveryDemo` và kiểm tra các fields của `RecoveryReport`.
2. Đảo ngược thứ tự `sourceLog`. Vì sao bộ phân tích vẫn cho kết quả như cũ?
3. Bỏ source offset109 e10, tính W1 expected, observed, missing và PASS amount.
4. Sửa receipt e02 tại offset110 thành amount201. Java phản ứng ra sao?
5. Sửa `Checkpoint.stateSchemaVersion` từ `state-v1` thành `state-v2` nhưng không migrate. Java xử lý thế nào?
6. Bỏ e03 khỏi `Checkpoint.savedEvents`, giữ control count5 và PASS total500. Cái nào phát hiện sai?
7. Có được xem `proposedNextOffset=112` từ Java là một committed broker offset không?
8. Java demo không kiểm tra checksum/lease/sink. Cần những thành phần gì trước khi dùng để release thật?

### Bài 8 — Quality gates và giám sát

1. Trong golden dataset sau phục hồi đúng, Gate A technical và Gate B business quality có bắt buộc cùng PASS không?
2. Tính source presence và PASS among evaluated khi 10/10 events có final amount result.
3. Nếu rule ledger mới chỉ đánh giá 6/10 events, có thể công bố ledger PASS rate `6/6=100%` như certification không?
4. Nếu một worker chạy lại nhưng W1 observed=0, trong khi manifest expected5, tại sao `FAIL_COUNT=0` có thể gây hiểu lầm?
5. Liệt kê ít nhất ba metric để phát hiện lỗi source retention/checkpoint quá cũ.
6. Liệt kê ít nhất ba metric để phát hiện sink ghi trùng hoặc revision regression.
7. Đề xuất chính sách HOLD/ALLOW cho trường hợp checkpoint đã phục hồi, expected đủ10 nhưng e04/e08 vẫn FAIL.
8. Khi `expected_n=0`, có được lấy `PASS/(PASS+FAIL)` bằng 100% không?

### Bài 9 — Incident runbook và bằng chứng

1. Viết trình tự từ phát hiện crash đến phát hành lại kết quả, tối thiểu tám bước.
2. Một source offset gap 105–109 không thể đọc. Những loại nguồn nào có thể dùng để phục hồi?
3. Một source partition có heartbeat nhưng không gửi expected events. Heartbeat có thay thế manifest không?
4. Một checkpoint có correct count và SUM nhưng payload bytes bị sửa. Có thể phát hiện bằng gì?
5. Một sink có current W1=690 nhưng state W1=400. Trước khi sửa, phải giữ những bằng chứng nào?
6. Đề xuất ít nhất 12 fields cho một incident record có thể kiểm toán.
7. Vì sao raw checkpoint/evidence phải có ACL và retention tương đương dữ liệu nghiệp vụ?
8. Điều kiện nào cho phép đóng incident sau khi restart đã chạy ổn?

### Bài 10 — Thiết kế khôi phục trên luồng nhiều partitions

Giả sử một source có hai partitions: `P0` từ checkpoint `next_offset=105` và `P1` từ checkpoint `next_offset=250`; worker A và B cùng chạy lại sau deployment. Một window cần events từ cả hai partitions, trong đó P1 có một source ID missing.

1. Thiết kế checkpoint header/manifest chứa **per-partition offsets**, owner epoch và keyed state version.
2. Khi P0 đã replay đủ nhưng P1 chưa tới watermark, có được finalize/certify window tổng không?
3. Nếu P1 được đánh dấu idle chỉ vì tạm không có message, source completeness phải kiểm tra gì?
4. Nếu worker A cũ và B mới cùng publish window revision 3, sink phải có ràng buộc nào?
5. Khi P1 hết retention trước offset250, cần chặn điều gì?
6. Thiết kế dashboard hiển thị per-partition liveness, expected events, replay lag và output revisions.
7. Nếu program đổi từ 5-minute tumbling sang 10-minute tumbling windows trong lúc restore, có thể dùng trực tiếp old window state không?
8. Nêu chính sách audit và cách phát hành correction/backfill sau khi P1 được phục hồi.

## 15. Đáp án và hướng dẫn giải

### 15.1. Bài 1 — Khôi phục không phải chỉ là restart

**Restart** chỉ tạo tiến trình hoạt động. **Restore** nạp committed state. **Recovery end-to-end** còn phải replay đúng source positions, bảo vệ idempotency, kiểm tra expected data, giữ rule outcomes, đồng bộ sink và xác minh checkpoint mới. Offset mà không có keyed state khiến source cursor đi quá data chưa được bảo vệ. Keyed state mà không có cursor đúng có thể đọc lại và ghi effects trùng; hai phần cần cùng snapshot/protocol.

**Replay** là việc đọc lại dữ liệu cũ từ cursor/checkpoint để khôi phục hoặc chạy soát. Nếu user yêu cầu sửa khoảng lịch sử theo rule/source correction mới, đó là **re-evaluation/backfill có version và authorization**, không chỉ restart. Exactly-once state trong operator không tự bảo vệ external HTTP request; phải có sink idempotency/fencing hoặc quy trình compensation phù hợp.

`e02/v2` có thể là correction hợp lệ; không tự xem là duplicate của `e02/v1`. Đọc thành công một checkpoint file chỉ chứng minh khả năng deserialize một phần, chưa chứng minh bytes không bị sửa, manifest đúng, source offsets replay được hay sink không có duplicate. Khi nâng state schema/logic/window membership phải dùng migration/savepoint hoặc backfill có version, không blind restore.

### 15.2. Bài 2 — Số liệu golden

C1 có `next_offset=105`, nghĩa là offsets100–104 đã được bảo vệ trong C1. Sau C1 nhưng trước crash, RAM nhận e06/e07/e08/e09 ở offsets105–108:

```text
RAM W1: 4 logical events
        3 PASS, 1 FAIL
        PASS amount=80+120+90=290
        next_offset_in_RAM=109 (NOT committed)
```

Replay từ C1:

| Offset | Event | Kết quả |
|---:|---|---|
| 105 | e06 | NEW, W1 PASS80 |
| 106 | e07 | NEW, W1 PASS120 |
| 107 | e08 | NEW, W1 FAIL missing amount |
| 108 | e09 | NEW, W1 PASS90 |
| 109 | e10 | NEW, W1 PASS110 |
| 110 | e02 | DUPLICATE của state C1 |
| 111 | e09 | DUPLICATE đã replay offset108 |

`physical receipts=12`, `logical events=10`, `verified redelivery surplus=2`, `new logical from replay=5`. W0 PASS4 FAIL1 sum500; W1 PASS4 FAIL1 sum400.

\[
\mathrm{Presence}=\frac{10}{10}=100\%,
\qquad
\mathrm{PassAmongEvaluated}
=\frac{8}{8+2}=80\%.
\]

`Unique numeric SUM=900−20=880` vì e04 âm20, còn e08 NULL không tham gia SUM; `raw numeric SUM=880+200+90=1170` vì có r110/r111. Chỉ 10 event IDs nghiệp vụ mặc dù có 12 receipts, vì hai receipts là cùng logical identities đã xác minh. `next_offset=112` chỉ được commit **sau khi state/output tương ứng được checkpoint bền vững**; Java không tự commit.

### 15.3. Bài 3 — Con trỏ sai và nguồn không còn dữ liệu

Nếu C1 e01–e05 nhưng restore nhầm cursor109, source từ109 trở đi có:

```text
offset109 e10 -> NEW
offset110 e02 -> DUPLICATE of checkpoint
offset111 e09 -> NEW (vì e09 không nằm trong C1)
```

Kết quả model có W0 đủ5, W1 chỉ có **e09/e10** ⇒ W1 **2/5**, thiếu **e06,e07,e08**, W1 PASS amount **90+110=200**. Sự kiện e09 **tình cờ** được cứu bởi receipt111 nhưng không thể lấy nó làm bằng chứng đã replay đủ offsets105–108. Một hệ thống khác có thể thiếu cả e09 nếu không có receipt111; độ đúng không được phụ thuộc may rủi của redelivery.

Nếu source earliest offset=110 trong khi checkpoint cần105, phải **BLOCK**, kiểm tra raw archive, checkpoint khác đủ state/positions hoặc approved source backfill. Không tự đổi cursor thành110 và công bố success. C2 đang upload, chưa commit, không được chọn làm checkpoint hợp lệ. Fallback về C0 chỉ khi C0 committed/integrity-valid, source retention/archive có thể replay từ100, sink idempotency an toàn và owner phê duyệt.

Khi source gaps không còn cách tái tạo theo nguồn có thẩm quyền, kết luận phải là `RECOVERY_BLOCKED_SOURCE_GAP`. Trên nhiều source partitions, mỗi partition có offset/epoch riêng, tổng offset không chứng minh partition nào có gap hoặc bị skip; dùng **offset vector và checkpoint barrier semantics**.

### 15.4. Bài 4 — Sink không được cộng hai phiên bản

Nếu sink append W1 provisional290 và recovered400, nó hiển thị **690**, thừa **290** so với W1 đúng400. Nếu event-level sink đã nhận e06/e07/e09 trước crash và nhận lại chúng sau replay, cùng có nguy cơ cộng dư **80+120+90=290**.

Stable key minh họa:

```text
event effect:
  (source,tenant,event_id,source_version,business_operation)

window publication:
  (source,tenant,window_start,window_end,
   rule_set_version,publication_revision)
```

Trùng cùng publication revision **và cùng digest** ⇒ idempotent ACK/no-op hoặc trả `already applied`. Trùng revision mà **digest khác** ⇒ `BLOCK_SAME_REVISION_CONFLICT` và điều tra, không `DO NOTHING` mù. Revision2 hợp lệ ⇒ upsert current hoặc retract revision1 rồi emit revision2; consumer append-only phải lọc theo revision khi tổng hợp.

DB outbox đã commit nhưng publisher có thể crash trước ACK downstream, nên delivery có thể lặp. Sink cần inbox/operation key và apply effect atomically. Epoch41 của A cần bị từ chối ở nơi ghi khi B có epoch42; fencing coordinator một mình chưa hủy HTTP request đã gửi. Với sink không hỗ trợ idempotency cần reconciliation/compensation theo nghiệp vụ.

### 15.5. Bài 5 — State, watermark và upgrade

Checkpoint thiếu dedupe keys làm verified redeliveries trở thành events mới. Thiếu timers/watermarks có thể trigger lại cửa sổ, giữ cửa sổ mở mãi hoặc đóng sai. Tự đặt watermark=`now()` sau restart sẽ khiến old event times bị coi late-after-final, có nguy cơ rơi vào side output/được drop theo cấu hình, làm giảm source completeness.

Idle partition không đồng nghĩa source đã hoàn tất: cần heartbeat, expected manifests/sequence, source watermarks và SLA. Rescale keyed state phải theo key-group/serializer/partition ownership; không chia cơ học mỗi SUM cho số workers mới.

Với source-approved e02/v2 amount210 thay v1 amount200 trong current-state contract, W0 PASS total có thể từ **500→510**. Đây là **correction**, không tăng unique order count. Rule đổi `amount>=0` thành `amount>0` có thể đổi outcome các event amount0, vì thế phải version rule/re-evaluate; không đổi nhãn output cũ.

Dedupe TTL hết trước khi replay khiến bản ghi cũ có thể bị xử lý lại: cần TTL phù hợp recovery horizon, durable dedupe ledger/tombstones hoặc scoped reprocessing có anti-join; serializer/schema không tương thích cần **approved migration/savepoint/backfill**, không tự bỏ field khi deserialize.

### 15.6. Bài 6 — SQL

Truy vấn `WITH source_log(...)` trả W0/W1:

| Window | Expected | Matched | PASS | FAIL | PASS amount |
|---|---:|---:|---:|---:|---:|
| W0 | 5 | 5 | 4 | 1 | 500 |
| W1 | 5 | 5 | 4 | 1 | 400 |

Metadata toàn run: `checkpoint_saved_event_n=5`, `replay_receipts_n=7`, `recovered_logical_n=10`, `verified_redelivery_surplus=2`, `conflicting_event_ids=0`.

Bỏ offset110 hoặc111 riêng lẻ: replay physical receipts **7→6**, verified redeliveries **2→1**; logical counts/sums vẫn giữ vì event e02 có trong C1, e09 có ở offset108. Đổi amount offset110 thành201 ⇒ `payload_variants(e02)=2`, conflict count **1**, e02 không được chọn vào canonical, W0 thiếu expected e02 trong output CTE minh họa; **priority gate phải BLOCK_IDENTITY_CONFLICT**. Không lấy `ROW_NUMBER=1` để chọn bản “đúng”.

Bỏ offset109 e10, W1 có **4/5** expected, PASS3 FAIL1, PASS sum **290**, missing e10 và window HOLD. Bỏ e04 khỏi checkpoint nhưng checkpoint manifest vẫn khai **5 saved events** ⇒ phải fail integrity/state count check; SQL demo chỉ có header tối giản, nên **preflight checkpoint thật phải kiểm thêm**. `COUNT(*)` đếm cả e08, `COUNT(amount)` không đếm amount NULL; tổng vẫn có thể trông khớp, nhưng required amount rule FAIL.

Nếu tạo `expected` từ `canonical`, mọi source event bị mất khỏi cả hai phía và xuất hiện **coverage100% giả**. Production phải dùng manifest/snapshot độc lập. Với nhiều tenant cùng event ID, JOIN/partition keys phải chứa `source_system,tenant_id,event_id,source_event_version` và đúng rule/window scope.

### 15.7. Bài 7 — Java

`StreamStateRecoveryDemo` trả:

```text
checkpointId=C1
restoredNextOffset=105
proposedNextOffset=112
restoredLogicalEvents=5
replayedPhysicalReceipts=7
verifiedDuplicateReceipts=2
recoveredLogicalEvents=10

W0: expected5 observed5 matched5 missing0 unexpected0
    PASS4 FAIL1 validPassAmount500 RECOVERED_DQ_HOLD
W1: expected5 observed5 matched5 missing0 unexpected0
    PASS4 FAIL1 validPassAmount400 RECOVERED_DQ_HOLD
```

Đảo thứ tự `sourceLog` không đổi kết quả vì code sort receipts theo offset trước khi replay. Bỏ offset109 e10 ⇒ W1 expected5 observed4 matched4 missing1, PASS amount290. Sửa amount offset110 e02 thành201 ⇒ `NOT_EVALUATED_IDENTITY_CONFLICT`; không tự chọn đại diện.

`state-v2` khi code chỉ chấp nhận `state-v1` ⇒ `CHECKPOINT_VERSION_OR_HEADER_INVALID`. Bỏ e03 khỏi saved events trong khi `expectedSavedEventCount=5` ⇒ `CHECKPOINT_STATE_CONTROL_MISMATCH`, kể cả khi PASS SUM vẫn500 vì e03 amount50 vốn PASS nên **nếu xóa e03 thì PASS SUM sẽ còn450**, tức cả count và sum đều giúp phát hiện trong tình huống cụ thể này.

`proposedNextOffset=112` chỉ là tính toán của demo; không đại diện broker commit. Production cần checkpoint manifest, checksum/signature, state backend, fencing, source retention/offset vector, watermark/timers, sink idempotency và post-restart quality evidence.

### 15.8. Bài 8 — Hai gates

Sau replay đúng, **technical recovery** có thể đạt với bằng chứng checkpoint/state/source/sink phù hợp; **business quality** vẫn HOLD vì e04 âm và e08 NULL. Trong ví dụ:

\[
\mathrm{Presence}=10/10=100\%,\qquad
\mathrm{PassRate}=8/10=80\%.
\]

Nếu ledger rule có 6 PASS/10 applicable và 4 NOT_EVALUATED, pass among evaluated=100% nhưng **evaluation coverage=60%**, không chứng nhận consistency toàn window. Nếu W1 observed=0 và manifest expected5, expected presence W1=0/5=0% dù worker báo 0 FAIL.

Checkpoint age, last committed checkpoint ID/duration và source earliest readable offsets là những chỉ báo rủi ro retention. Current-history mismatch, sink duplicate op count, outbox retries và revision regression/stale-epoch rejections là các chỉ báo sai output.

Một policy tài chính nghiêm ngặt có thể **HOLD entire window** khi amount critical FAIL; một consumer cho phép partial release có thể publish những events PASS với provenance và nhãn scope, nhưng **không** xóa e04/e08 hoặc tuyên bố toàn window certified. Nếu denominator không có applicable event, `PASS/(PASS+FAIL)` là **N/A**, không tự 100%.

### 15.9. Bài 9 — Incident và bằng chứng

Trình tự tối thiểu:

1. Detect crash, ngăn worker cũ phát tác động mới.
2. Claim ownership epoch/fencing.
3. Chọn last committed checkpoint, verify checksum/manifest/schema/rule versions.
4. Xác minh source offsets còn đọc được và source manifest/cutoff.
5. Restore keyed/dedupe/window/timer/watermark state.
6. Reconcile pending sink/outbox effects.
7. Replay source từ checkpoint cursor vector, quarantine conflicts.
8. So expected IDs, rule outcomes, window counts/sums và evidence.
9. Commit checkpoint mới và xác minh output revision/current sink.
10. Release theo Gate A/B, lưu runbook/owner/audit.

Nguồn phục hồi offset gap có thể gồm **raw durable inbox, CDC archive, object-storage source snapshots, một checkpoint khác đủ state/cursor hoặc producer-approved backfill**. Heartbeat chứng minh có tín hiệu từ nguồn, không chứng minh đủ expected events. Count/SUM bằng nhau không chứng minh payload không bị sửa vì hai lỗi bù nhau; cần authenticated digest/signature, byte/reference integrity và rule checks.

Trước khi sửa sink690 thành400, lưu window key/revisions, operation IDs, provisional and corrected payloads/digests, outbox attempts, consumer ACKs, worker epochs, source snapshots, ledger evidence và affected downstream outputs. Không xóa bản ghi sai trước khi có audit.

Incident record cần chứa `incident_id,source,tenant,partitions,crash_time,checkpoint_id,checkpoint_epoch,checkpoint_cursor,state_schema_version,source_retention,restore_time,replay_offsets,duplicate_count,expected_n,recovered_n,rule_PASS,rule_FAIL,sink_revision,evidence_refs,owner,reviewer,remediation_ticket,new_checkpoint_id,gate_decision`. Checkpoint/evidence lưu raw/PII phải có encryption, ACL, retention và audit như một kho dữ liệu nghiệp vụ. Incident chỉ đóng khi checkpoint/source/state/sink/gate đã được **xác minh**, backfill/consumer impacts có owner và lịch sử trước–sau còn nguyên.

### 15.10. Bài 10 — Nhiều partitions và rescaling

Một checkpoint nhiều input partitions cần vector vị trí, không phải scalar:

```text
checkpoint_id: CX
source: POS
tenant: training
source_positions:
  P0: next_offset=105
  P1: next_offset=250
writer_epoch: 42
keyed_state_schema: state-v1
rule_version: amount-v1
watermark_per_partition: persisted
timers/key_group_assignment: persisted
outbox_transaction_refs: persisted
checksum_and_commit_manifest: verified
```

P0 replay xong **không đủ** nếu P1 thiếu expected events hoặc chưa qua watermark phù hợp. Nếu P1 idle, phải kiểm tra source heartbeat/manifest/sequence và allowed lateness; không dùng idle flag để chứng nhận population đủ. Cạnh tranh A/B cùng publish revision3 cần **fencing epoch** ở sink, unique publication operation ID và same-revision payload conflict check.

Nếu P1 mất offsets từ250 do retention, **chặn recovery/release** và tìm archive/backfill. Dashboard phải thể hiện per-partition positions, lag, source watermarks, expected/observed ID counts, duplicate/conflict, owner epoch, pending outbox, sink latest revision và Gate A/B. Đổi window từ 5 lên10 phút cần migration/reaggregation có source/rule version; không tự dùng trực tiếp state cửa sổ cũ.

Khi P1 được backfill, tạo **new checkpoint/recovery run và window revision**, có provenance/approval, trước–sau counts/sums, retraction/upsert theo consumer contract và audit link tới original publication. Không ghi đè dữ liệu lịch sử để ẩn giai đoạn thiếu nguồn.

## 16. Checklist khôi phục trạng thái và kiểm tra sau khi khởi động lại

### 16.1. Trước khi bật lại xử lý

1. **Xác định phạm vi:** source, tenant, topic/partitions, run, event-time windows và consumers.
2. **Có owner epoch/fencing:** writer cũ không thể tiếp tục commit kết quả sau failover.
3. **Chọn checkpoint committed:** không chọn partial checkpoint theo timestamp file.
4. **Kiểm tra integrity:** manifest digest/signature, storage generation, state handles và quyền truy cập.
5. **Kiểm tra version:** serializer/state schema, rule/policy, source identity, checkpoint engine compatibility.
6. **Khôi phục đồng nhất:** source offset vector, keyed state, dedupe, watermark, timers và pending transactions.
7. **Kiểm tra retention:** source còn replay được từ cursor của checkpoint hoặc có archive/backfill được phê duyệt.
8. **Không tự dùng cursor RAM:** chỉ tin vị trí được bảo vệ trong committed checkpoint.

### 16.2. Khi replay dữ liệu

9. **Đọc đúng from offsets:** mỗi input partition theo vector của checkpoint, không nhảy qua gaps không được giải thích.
10. **Dedupe trước aggregate:** broker receipt không tự là một logical event mới.
11. **Phát hiện identity conflict:** cùng event ID/version nhưng payload khác phải cách ly, không chọn `MIN/MAX`.
12. **Có correction semantics:** source-approved v2 khác transport retry v1.
13. **Giữ FAIL/NOT_EVALUATED:** replay không tự biến lỗi amount/reference thành PASS.
14. **Ghi replay evidence:** offsets, event counts, duplicate suppressions, conflict refs, latency và owner.
15. **Bảo vệ source không đủ:** expected population từ manifest/sequence/heartbeat có thẩm quyền, không sinh từ observed.
16. **Giữ event-time semantics:** window membership/timers/watermark đã restore, không gán lại theo thời gian xử lý.

### 16.3. Trước khi commit checkpoint mới

17. **Đối soát state:** recovered logical events, missing/extra IDs, PASS/FAIL và các totals theo currency/window.
18. **Đối soát kỹ thuật:** state checksum/versions và cursor vector của snapshot mới tương thích.
19. **Đối soát output:** outbox, sink inbox, current/history revisions và downstream ACKs.
20. **Không append bản revision mới như doanh thu tăng thêm:** dùng upsert/retraction/delta semantics đúng contract.
21. **Chặn stale writer:** epoch được kiểm tra tại chính transaction/sink.
22. **Chỉ tiến source cursor khi có durable state/output:** proposed cursor không phải committed cursor.
23. **Giữ source/reference cutoffs:** replay theo một `known-at-time` đã định, không nhìn dữ liệu “tương lai” ngoài policy.
24. **Dùng checkpoint manifest mới có commit marker:** không tự báo DONE từ task return code.

### 16.4. Trước khi công bố dữ liệu đã phục hồi

25. **Technical gate riêng:** checkpoint, offsets, ownership, replay và sink state verified.
26. **DQ gate riêng:** completeness, validity, accuracy/consistency, uniqueness, timeliness và critical failures.
27. **Source presence khác evaluation coverage:** nhận đủ events không đồng nghĩa đã chấm đủ rules.
28. **Không có dữ liệu không nghĩa là không có lỗi:** time grid và missing expected partitions phải được kiểm tra.
29. **Nêu trạng thái provisional/HOLD:** không chuyển thành CERTIFIED chỉ vì Kafka task RUNNING.
30. **Phân quyền evidence/checkpoints:** mã hóa, retention, ACL, tenant isolation và audit.
31. **Quarantine/review/backfill có owner:** không để lỗi/dữ liệu muộn tự biến mất khỏi dashboard.
32. **Lưu lịch sử phiên bản:** prior checkpoint, original outputs, corrections, consumer impacts và reviewer.
33. **Giám sát liên tục:** checkpoint age, restore/replay duration, source retention margin, sink revision, watermark lag và SLA.
34. **Đóng incident theo bằng chứng:** checkpoint mới đã commit, result/source/output đối soát, critical issues xử lý hoặc có quyết định rõ.

### 16.5. Bốn câu hỏi nhanh để tự xác minh

**Câu hỏi 1.** C1 có `next_offset=105`. Worker crash sau khi xử lý đến offset108 nhưng chưa checkpoint. Khi restart từ C1 nên đọc từ đâu?

**Đáp án:** từ **offset105**, không từ RAM cursor109.

**Câu hỏi 2.** Có 12 receipts, nhưng sau dedupe đúng chỉ còn 10 logical events. Có phải pipeline làm mất hai giao dịch?

**Đáp án:** không; hai receipts là verified transport redeliveries e02 và e09. Chỉ được kết luận như vậy sau khi xác minh ID/version/payload và expected set.

**Câu hỏi 3.** Sink có W1 provisional amount290 và recovered amount400. Có được cộng thành690?

**Đáp án:** không; hai số là **hai phiên bản/đường ghi lặp của cùng nghiệp vụ/cửa sổ**. Current W1 đúng **400** theo revision/idempotency contract.

**Câu hỏi 4.** Sau recovery có đủ 10/10 expected events. Có được báo dữ liệu chất lượng 100%?

**Đáp án:** không; amount rule mới đạt **8 PASS/10 evaluated=80%**, còn e04/e08 FAIL. **Độ đầy đủ của nguồn 100%** không thay thế **độ hợp lệ 80%** và các dimension khác chưa được kiểm chứng.

**Ghi nhớ:** **Khởi động lại chỉ là một sự kiện kỹ thuật; khôi phục đáng tin cậy là một phép chứng minh.** Phải khôi phục **checkpoint state và source cursor như một snapshot nhất quán**, replay không nhân logical events, giữ watermark/timers và source version, bảo vệ sink bằng idempotency/fencing, đối chiếu **expected population và rule outcomes**, rồi mới commit checkpoint/output mới và quyết định phát hành. Trong bài mẫu, phục hồi đúng tạo **10 logical events, 2 duplicate receipts được loại, W0=500 và W1=400**, nhưng vẫn có **2 FAIL amount** cần xử lý. Khi thiết kế kiểm soát này bằng **SQL, Java 17, manifest, checkpoint evidence và quality gates**, hệ thống **DATA_QUALITY** có thể phục hồi sau sự cố mà không âm thầm làm mất dữ liệu, ghi trùng giao dịch hay che giấu chất lượng thực tế.
