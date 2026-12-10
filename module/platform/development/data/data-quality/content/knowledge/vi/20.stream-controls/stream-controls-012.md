# Đối soát giữa kết quả luồng và kết quả xử lý theo lô

Một hệ thống bán hàng tính doanh thu gần thời gian thực bằng **streaming**, đồng thời chạy một công việc **batch** cuối kỳ để lập báo cáo chính thức. Cả hai kết quả đều ghi **8 giao dịch** cho cửa sổ **10:00–10:05 UTC**. Có thể tuyên bố chúng nhất quán không? **Chưa.** Luồng có thể bỏ sót một giao dịch đến quá muộn, đưa nhầm một giao dịch của cửa sổ tiếp theo vào kỳ hiện tại, và tính sai giá trị của một giao dịch khác. **Số dòng bằng nhau không chứng minh tập khóa hoặc tiền khớp.** Ngay cả hai tổng tiền bằng nhau cũng có thể che hai lỗi trái dấu.

Bài **“Đối soát giữa kết quả luồng và kết quả xử lý theo lô”** thuộc chương **Kiểm soát luồng** của mô-đun **DATA_QUALITY**. Trong mô-đun này, chất lượng dữ liệu được kiểm tra theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ theo định dạng. Người học áp dụng data profiling, định nghĩa quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và thực hành bằng **PostgreSQL/Java**.

Chủ đề tập trung vào **reconciliation/parity** giữa hai cách xử lý cùng dữ liệu: **luồng** ưu tiên cập nhật sớm, có watermark, grace period và revision; **theo lô** có thể tái tính tập sự kiện đã chốt theo manifest. Điều kiện tiên quyết là hai kết quả phải **có thể so sánh về nguồn, thời gian, grain, định nghĩa nghiệp vụ và phiên bản**. Một kết quả batch **không tự động là “sự thật tuyệt đối”**, cũng như streaming chạy liên tục không tự bảo đảm đúng.

> **Nguyên tắc:** **So đúng một tập dữ liệu, cùng một nghĩa, tại một mốc so sánh đã định nghĩa; đối soát từ tập khóa và giá trị trước khi nhìn tổng.** Khi lệch, phân biệt **chênh do độ trễ/finality hợp lệ** với **lỗi dữ liệu/logic đã xác nhận**, giữ bằng chứng để phát hành bản sửa có phiên bản.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mục đích của đối soát **stream-vs-batch**, phân biệt **parity**, **accuracy** và **readiness**.
2. Thiết kế **reconciliation contract** với dataset, nguồn, tenant, event-time window, as-of, source snapshot, grain, rule/semantic/reference versions và đơn vị đo.
3. Phân biệt **streaming provisional/final revision**, batch snapshot và điều kiện **mature-enough-to-compare**.
4. Đối soát **receipt/manifest**, **tập khóa**, **giá trị theo khóa**, **nhóm/currency** và **đầu ra cho consumer**.
5. Nhận diện sai lệch do **late/too-late events, event-time/processing-time windows, duplicate delivery, CDC reorder, joins, missing partitions, rounding và semantic drift**.
6. Xử lý tình huống **hai count bằng nhau nhưng có missing key, extra key và value mismatch**.
7. Dùng PostgreSQL để lưu hai publication snapshots, kiểm compatibility, so `FULL OUTER JOIN` theo key, tìm out-of-window records và tạo báo cáo chênh lệch.
8. Dùng Java 17+ để kiểm tra metadata, chống duplicate keys và tổng hợp chênh lệch có reason codes.
9. Thiết kế cổng **PASS / WARN / NOT_COMPARABLE / BLOCK / UNKNOWN**, owner, SLA, restatement và rollback.
10. Giải bài tập định lượng, truy vết nguyên nhân và xây runbook vận hành.

## 2. Stream và batch thường khác nhau ở đâu?

| Khía cạnh | Streaming | Batch |
|---|---|---|
| Thời điểm tính | Liên tục hoặc micro-batch | Theo lịch, snapshot hoặc cửa sổ đã chọn |
| Cửa sổ | Event time, watermark, allowed lateness, session/sliding windows | Lọc event-time theo window/cutoff được cố định |
| Kết quả trung gian | Có thể **PROVISIONAL**, phát nhiều revision | Thường một snapshot của lần tính, nhưng vẫn có backfill/re-run |
| Sự kiện tới muộn | Nhận trong grace, side output, hoặc restate sau final | Có thể bao gồm khi chạy sau khi nguồn đã đủ |
| Duplicate/retry | Broker thường giao ít nhất một lần; sink phải idempotent | File/partition rerun vẫn có thể ghi trùng |
| Thứ tự state | Cần source version/CDC ordering, không chỉ arrival order | Thường có thể sắp lại theo sequence khi rebuild |
| Điểm mạnh | Phát hiện sớm, phản ứng nhanh | Tính lại có kiểm soát trên dữ liệu đã chốt |
| Rủi ro | Thiếu late events, revision bị cộng dồn, watermark/TTL | Snapshot sai, chọn nhầm partition, chậm SLA, chung lỗi với stream |

**Không đánh đồng công việc batch với “ground truth”.** Nếu batch dùng cùng parser sai hoặc cùng bảng nguồn đã thiếu sự kiện, hai kết quả có thể bằng nhau **vì cùng sai**. Để khẳng định độ chính xác, cần **source manifest, nguồn tham chiếu độc lập hoặc invariant nghiệp vụ** ngoài phép so parity.

### 2.1. Ba câu hỏi khác nhau

- **Parity:** streaming và batch có trả **cùng kết quả** cho cùng contract không?
- **Correctness:** kết quả có phản ánh đúng sự kiện, quy tắc và dữ liệu có thẩm quyền không?
- **Fitness for use:** consumer này có được phép dùng revision này, ngay lúc này, với rủi ro còn lại không?

Ví dụ **parity PASS** nhưng cả hai tính nhầm gross thành net thì **accuracy FAIL**. Ngược lại, **parity chưa đạt** vì stream mới phát bản sơ bộ, còn batch cuối kỳ đã đủ nguồn thì có thể là **EXPECTED_TEMPORARY_GAP**, chưa phải lỗi pipeline; Finance vẫn có thể phải chờ bản cuối.

## 3. Phạm vi so sánh: “cùng dữ liệu” phải được định nghĩa

Một reconciliation contract tối thiểu:

```text
comparison_id            = cmp-orders-W0-001
dataset_id               = order_event_contribution
consumer_use_case        = FINANCE_SETTLEMENT
tenant_id                = T1
source_system            = ORDER_API
grain                    = (tenant_id,source_system,event_id)
source_snapshot_id       = raw-2026-12-10T10:15Z-v1
source_manifest_id       = manifest-W0-v1
window_start             = 2026-12-10T10:00:00Z
window_end               = 2026-12-10T10:05:00Z
window_policy            = [start,end) by event_at UTC
stream_publication_id    = stream-W0-r1
batch_publication_id     = batch-W0-r1
stream_finality          = FINAL_UNDER_GRACE_POLICY
batch_finality           = REPLAY_COMPLETED
stream_rule_version      = order-v3
batch_rule_version       = order-v3
semantic_version         = net-order-amount-v1
reference_version        = currency-map-v2
amount_unit              = integer minor units by currency
comparison_as_of         = 2026-12-10T10:15:00Z
owner                    = orders-data-owner
```

**Quan trọng:** Cả hai publication có thể được tạo ở **thời điểm khác nhau**, nhưng việc so sánh phải biết rõ **source snapshot mà mỗi kết quả thực sự bao phủ**. Nếu stream r1 dừng cập nhật khi watermark vượt deadline, còn raw snapshot về sau có thêm late event, cần ghi **chênh lệch có thể giải thích được theo policy**; không gán nhãn “hai source snapshots giống nhau” chỉ vì lúc đánh giá hiện tại chúng cùng nhìn vào một bảng raw.

### 3.1. Những điều phải thống nhất trước khi tính diff

| Điều kiện | Câu hỏi |
|---|---|
| **Nguồn/tenant** | Hai kết quả có cùng source namespace, tenant, quy tắc bảo mật không? |
| **Event-time window** | Có cùng `[start,end)`, timezone và origin của window không? |
| **Grain** | Một event, một order state, một order line hay một giao dịch thanh toán? |
| **Danh tính bản ghi** | Khóa event có namespace và xử lý retries/CDC thống nhất không? |
| **Cutoff/source snapshot** | Hai bên dựa trên những source events nào; đã nhận đủ chưa? |
| **Rule/reference** | Quy tắc validity, mapping, rounding, currency và event status có cùng ý nghĩa không? |
| **Lateness policy** | Stream có cho phép late firing, final/restatement không? Batch có bao gồm too-late events không? |
| **Output model** | Snapshot replacement, changelog, delta hay aggregate? |
| **Publication revision** | Đang so **revision cụ thể**, không trộn revision cũ/mới chứ? |
| **Consumer** | Đây là so để cảnh báo nội bộ hay quyết toán có hard SLA? |

Nếu không xác minh được một điều kiện bắt buộc, nên trả **NOT_COMPARABLE/UNKNOWN**, không tính tỷ lệ match “đẹp” từ hai tập khác nghĩa.

## 4. Cửa sổ thời gian và trạng thái cuối của kết quả

Cho cửa sổ tumbling theo **event time**:

\[
W_0=[10{:}00{:}00,\ 10{:}05{:}00)
\]

Thời điểm đúng `10:05:00` thuộc **W1**, không thuộc **W0**. Giả sử stream dùng **grace 2 phút** tính theo watermark:

- Khi watermark chưa qua `10:05`, có thể tạo/chỉnh kết quả đang mở.
- Khi `10:05≤watermark<10:07`, stream có thể chấp nhận late corrections theo policy.
- Khi watermark `≥10:07`, **W0 được xem là final dưới grace policy này**. Một event W0 đến sau có thể vào durable side output và cần restatement.
- Batch chạy lúc `10:15` có thể nhìn thấy toàn bộ source events đã đến, bao gồm một event W0 stream từng từ chối.

Đây là **mô hình dạy học**, không phải mặc định của mọi engine: semantics của watermark, trigger, late firing, cleanup state và sink revision phải đối chiếu với framework cụ thể.

### 4.1. Final theo policy không đồng nghĩa đầy đủ theo nguồn

Một window đã final vì watermark vượt hạn không có nghĩa **100% expected source events đã đến**. Với manifest nguồn kỳ vọng 8 sự kiện mà output chỉ có 7 sự kiện đúng kỳ, **finality vẫn có thể hợp lệ về điều hành**, nhưng **completeness chưa đạt**.

Phân biệt:

- `STREAM_FINAL`: không tự cập nhật theo grace policy hiện tại nữa.
- `SOURCE_COMPLETE`: manifest/checkpoint nguồn xác nhận đủ expected keys.
- `BATCH_FINAL`: batch đã chạy xong trên một source snapshot cố định.
- `BUSINESS_READY`: đủ điều kiện cho consumer theo policy, có quyền và không vi phạm hard gate.

Chỉ đặt `READY` khi **các điều kiện bắt buộc của consumer** đều đạt, không từ một cờ final đơn lẻ.

### 4.2. Revision và phép so đúng phiên bản

```text
stream W0 revision 1  → PROVISIONAL
stream W0 revision 2  → FINAL_UNDER_GRACE_POLICY
batch  W0 snapshot 1  → SOURCE_REPLAY_COMPLETE
comparison(W0, stream-r2, batch-s1, policy-v1)
```

Nếu stream phát `count=7` rồi `count=8`, sink không được cộng thành 15. Phải **upsert/replacement** theo `(window,revision)`, hoặc áp **delta/retraction** theo contract. Reconciliation phải đọc **một publication version ổn định**, không quét nhiều revision và lấy `SUM` vô điều kiện.

## 5. Ví dụ xuyên suốt: hai bên cùng 8 dòng nhưng không tương đương

Tập raw bất biến tại **as-of 10:15 UTC** chứa 9 event, trong đó **8 event thuộc W0**, **E09 thuộc W1**. Các event đều có tenant `T1`, source `ORDER_API`, currency `VND` và grain một đóng góp trên mỗi event ID.

| Event | `event_at` (UTC) | `amount_minor` theo nguồn được xác minh | Cửa sổ đúng |
|---|---|---:|---|
| E01 | 10:00:15 | 100.000 | W0 |
| E02 | 10:00:40 | 200.000 | W0 |
| E03 | 10:01:20 | 50.000 | W0 |
| E04 | 10:02:00 | 0 | W0 |
| E05 | 10:02:35 | 75.000 | W0 |
| E06 | 10:03:10 | 125.000 | W0 |
| E07 | 10:04:20 | 30.000 | W0 |
| **E08** | **10:04:45** | **20.000** | **W0; tới sau final** |
| **E09** | **10:05:10** | **60.000** | **W1; không thuộc W0** |

Các số tiền là **minor units giả định của cùng VND**, đơn E04 có `0` hợp lệ theo quy tắc khuyến mại đã được duyệt. Không suy rằng **mọi** số tiền 0 đều hợp lệ trong hệ thống thật.

### 5.1. Hai publication cần so

**Batch W0** được tái tính từ raw snapshot `raw-1015` theo event time `[10:00,10:05)`:

```text
batch-W0-r1:
  E01 100000  E02 200000  E03 50000  E04 0
  E05  75000  E06 125000  E07 30000  E08 20000
  count = 8
  sum   = 600000 VND
```

**Stream W0** được final trước khi E08 đến, lại có lỗi gán cửa sổ của E09 và lỗi biến đổi E05:

```text
stream-W0-r1:
  E01 100000  E02 200000  E03 50000  E04 0
  E05  70000  E06 125000  E07 30000  E09 60000
  count = 8
  sum   = 635000 VND
```

**Hai count đều 8 nhưng tập khóa khác nhau.** E08 là event của W0 tới **too late** và được giữ ở side output; E09 là event W1 nhưng bị stream gán nhầm vào W0; E05 được stream tính sai **−5.000**. Không trộn ba nguyên nhân thành một lỗi “số dòng không bằng nhau”.

### 5.2. Tính chênh lệch thành từng thành phần

| Phân loại | Khóa | Batch | Stream | Tác động |
|---|---|---:|---:|---:|
| **MISSING_IN_STREAM** | E08 | 20.000 | Không có | Stream thiếu 20.000 |
| **EXTRA_IN_STREAM** | E09 | Không thuộc W0 | 60.000 | Stream thừa 60.000 |
| **VALUE_MISMATCH** | E05 | 75.000 | 70.000 | Stream thấp hơn 5.000 |
| **MATCH** | E01,E02,E03,E04,E06,E07 | Giống nhau | Giống nhau | 6 khóa khớp |

Tổng chênh:

\[
635{,}000-600{,}000
=(-20{,}000)+60{,}000-5{,}000
=35{,}000
\]

Với **hợp tập khóa = 9**, có **6 MATCH, 1 MISSING, 1 EXTRA và 1 VALUE_MISMATCH**. Có đúng **7 khóa giao** giữa hai publication, và **1/7 khóa giao bị sai giá trị**. Nêu mẫu số khi công bố tỷ lệ: `1/7` trên khóa chung khác `1/8` trên khóa batch.

**Không lấy 35.000 VND làm bằng chứng đã tìm đủ lỗi.** Nếu một sai lệch +10.000 và một sai lệch −10.000 triệt tiêu, tổng sẽ bằng nhau dù hai bản ghi sai. Phép đối soát theo khóa mới phát hiện rõ.

### 5.3. Vì sao chênh này không nên được sửa bằng một thao tác duy nhất?

- **E08:** chính sách grace không nhận vì quá muộn; cần đánh giá **late side output**, quyền restatement và deadline.
- **E09:** lỗi **phân chia window** hoặc lộ dữ liệu ngoài scope; phải sửa event-time filtering/partition key, không chuyển nó thành “đã nhận trễ”.
- **E05:** lỗi **business value/transform**; cần kiểm công thức, source truth, mapping và version, không sửa tổng bằng một dòng bù tùy ý.

**Nếu Finance cần đúng cả tám giao dịch với tiền đúng, kết quả streaming r1 là `NOT_READY`**. Một consumer Ops chỉ xem số liệu tạm có thể được xét với hạn chế khi lỗi chỉ là một late event được phê duyệt; **không được tự coi E09 ngoài kỳ và E05 sai tiền là sai lệch nhỏ có thể bù**.

## 6. Bảy lớp đối soát từ nguồn tới consumer

Một quy trình đáng tin đi qua nhiều lớp, không bắt đầu bằng `COUNT(*)` của hai bảng đích.

### 6.1. Lớp 0 — Tương thích metadata và quyền

Kiểm:

- `dataset_id`, tenant, source namespace;
- cửa sổ, timezone, grain, event type;
- semantic/rule/reference versions;
- source snapshot và cutoff/finality;
- schema/consumer adapter, currency, unit;
- publication ID, revision, approval và quyền truy cập.

Sai khác chưa được giải thích → **NOT_COMPARABLE** hoặc **BLOCK_CONTRACT** theo rủi ro. Không so hai sums có **đơn vị, currency hoặc population khác nhau**.

### 6.2. Lớp 1 — Nguồn đã đến đủ chưa?

Đối soát:

\[
\text{receipt coverage}
=\frac{|\text{raw unique keys in W}|}
       {|\text{manifest expected unique keys in W}|}
\]

Manifest W0 kỳ vọng **8**, raw cuối kỳ có **8**, vậy source coverage là **100% tại as-of 10:15**. Nhưng stream publication r1 vẫn chỉ có **7 khóa đúng W0**; việc nguồn cuối cùng đủ không tự làm r1 cập nhật.

Cần lưu **manifest/source watermark** và điều kiện `expected=0` có chứng cứ riêng. Nếu không có expected count, trả **UNKNOWN_SOURCE_COVERAGE**, không tự gán `raw/raw=100%`.

### 6.3. Lớp 2 — Raw→stream decisions có mất event không?

Mỗi raw event đúng scope nên có một xử lý giải thích được:

```text
RAW W0
  ├── ACCEPTED_IN_WINDOW
  ├── ACCEPTED_LATE_WITHIN_GRACE
  ├── TOO_LATE_SIDE_OUTPUT
  ├── INVALID/QUARANTINE
  └── UNKNOWN_DECISION (không được âm thầm xem là PASS)
```

Với E08, **có raw và side-output reason**, không phải source missing. Một event thiếu khỏi final có thể là **quyết định loại quá hạn có audit**; báo cáo vẫn cần nói nó đã không đi vào publication và ảnh hưởng consumer thế nào.

### 6.4. Lớp 3 — Tập khóa batch↔stream

Với hai tập `B` và `S`:

\[
B\setminus S=\{\text{E08}\},\qquad
S\setminus B=\{\text{E09}\}
\]

\[
B\cap S=\{\text{E01,...,E07}\}
\]

Đừng lấy riêng `|B|=|S|` để kết luận. **FULL OUTER JOIN trên grain đúng** hoặc hai phép `EXCEPT` hai chiều phát hiện missing và extra keys.

### 6.5. Lớp 4 — Value/semantic reconciliation theo key

Với `k∈B∩S`, so:

- amount **và currency** theo đơn vị giống nhau;
- event timestamp, event type, order ID và version;
- enum/canonical mapping/reference hiệu lực theo event time;
- NULL và rounding;
- derived values theo cùng business rule.

Không coi `0`, `NULL` và field không tồn tại là một. Không tự ép `gross_amount` thành `net_amount`. Nếu hai bên dùng **cùng một transform lỗi**, parity có thể PASS nhưng accuracy vẫn FAIL.

### 6.6. Lớp 5 — Aggregate reconciliation theo nhóm

Chỉ sau khi key/semantics rõ, tính:

```text
count_distinct_event_id
sum(amount_minor) by currency
sum(amount_minor) by tenant/merchant/day
count by status/source partition
refund/cancel-adjusted totals theo policy
min/max/percentiles (không thay thế key checks)
```

Cần so **cùng grain và cùng tập khóa**. Nếu output batch là **order state** và output stream là **CDC events**, không được yêu cầu count bằng nhau; phải chuẩn hóa về một **canonical state/event contribution** hoặc dùng lineage để so theo business key và version.

### 6.7. Lớp 6 — Tính kịp thời và readiness

Có thể có dữ liệu tương đương về giá trị nhưng **stream xuất bản sau deadline** hoặc **batch chưa được phép dùng cho consumer**. Readiness còn phải xét:

- deadline tuyệt đối, freshness, p95 latency;
- snapshot finality và dữ liệu đến muộn;
- permission/purpose/tenant;
- policy, approvals và giới hạn công bố;
- consumer đã nhận bản revision mới hay chưa.

Một `RECONCILIATION_PASS` là **một bằng chứng**, không phải giấy phép phát hành cho mọi use case.

## 7. Dữ liệu luồng là changelog hay snapshot?

Đây là nguồn sai lệch phổ biến khi đối soát.

| Đầu ra | Đơn vị bản ghi | Cách so với batch |
|---|---|---|
| **Raw event log** | Một event ID | So unique events/source manifest |
| **Per-event contribution** | Một đóng góp của event trong window | So key + contribution value |
| **Window aggregate snapshot** | Một giá trị cuối mỗi window/group | So aggregate cùng window/group; cần provenance cho root cause |
| **Changelog/delta** | Thay đổi `+Δ`, `−Δ` hoặc retraction | Fold toàn bộ changelog đúng revision trước khi so |
| **Current entity state** | Một entity tại source version mới nhất | Rebuild batch state theo version/CDC thứ tự nguồn |
| **SCD/history** | Nhiều version hợp lệ của entity | So theo `(entity_id,effective interval/version)` |

### 7.1. Revision là replacement hay delta?

Giả sử stream phát:

```text
revision1: count=7
revision2: count=8
```

Nếu đây là **replacement snapshots**, kết quả mới là **8**, không phải `7+8=15`. Nếu broker phát **delta=+1**, consumer cộng `+1` vào 7 thành 8. Các bản phải có `window_id, revision, change_type, idempotency_key`, không thể đoán semantics từ tên topic.

### 7.2. Cần lineage khi chỉ còn aggregate

Nếu bảng stream chỉ lưu `(window,count,sum)`, bạn có thể phát hiện tổng khác batch nhưng **không biết E08, E09 hay E05**. Cần một trong các loại bằng chứng:

- bảng `event_contribution` có key và publication version;
- input key manifest/hash và mapping ra window;
- event-level side output, audit và reconstruction từ immutable raw;
- deterministic replay trên snapshot và rule versions đã pin.

**Không dựng ra “per-key mismatch=0” từ một bảng aggregate không chứa keys.** Trạng thái lúc đó là **NOT_MEASURED/UNKNOWN_KEY_PARITY**, không phải PASS.

## 8. Chuẩn hóa trước khi so: những chuyển đổi được phép

Một canonical comparison phải được **version hóa** và bảo đảm không làm mất bằng chứng.

| Thuộc tính | Nguyên tắc |
|---|---|
| **Thời gian** | So instant UTC với timezone/precision rõ, chia window bằng `event_at` theo contract |
| **Currency** | So riêng từng currency, không cộng VND+USD; nếu quy đổi, cần rate/as-of/version được duyệt |
| **Tiền** | Dùng số nguyên minor units hoặc `NUMERIC` chính xác, nêu rounding; không dùng floating-point để quyết toán |
| **Chuỗi mã** | Chỉ trim/case-fold nếu semantic contract cho phép; giữ raw code và mapping version |
| **NULL** | Phân biệt missing, explicit NULL, zero và NOT_APPLICABLE |
| **Keys** | Namespace tenant/source; không gộp hai source event IDs trùng chữ |
| **CDC** | Áp version/sequence theo entity, không xử lý theo arrival order |
| **Duplicates** | Retry cùng event ID/hash là no-op; cùng ID khác payload phải báo conflict |
| **Late events** | Kiểm grace/watermark theo thời điểm đã lưu; xử lý side output và restatement có version |
| **Reference data** | Dùng hiệu lực theo event/business time khi contract yêu cầu, không dùng mapping mới nhất vô điều kiện |

Một phép `CAST` hay `COALESCE` có thể khiến bảng “khớp” nhưng dữ liệu **sai nghĩa**. Hợp đồng chuẩn hóa phải trả lời tại sao phép biến đổi đó hợp lệ.

## 9. Đối soát CDC: vì sao một event không luôn bằng một row?

Giả sử đơn `O42` có ba sự kiện:

```text
U10: source_version=10, status=CREATED
U12: source_version=12, status=PAID
U11: source_version=11, status=CONFIRMED
```

Thứ tự đến là `U10→U12→U11`. Nếu stream ghi state theo **arrival order**, cuối cùng nó có thể là `CONFIRMED`, trong khi batch rebuild theo **source version** cho `PAID`.

Phải so:

\[
\mathrm{state}_{stream}(O42,\,source\_version=12)
\stackrel{?}{=}
\mathrm{state}_{batch}(O42,\,source\_version=12)
\]

Không so count `3 raw CDC events` với `1 current order row`. Cần:

1. Sự kiện có identity và source version/LSN ổn định.
2. Xác minh source version không bị trùng xung đột.
3. Fold CDC vào state bằng quy tắc có version và hiệu lực.
4. Chốt cùng **source high-water mark**.
5. So state cuối theo entity và source version.
6. Giữ raw history và reason cho stale updates.

Một cập nhật CDC tới muộn **có thể cần tác động tới current entity state** nhưng **không tự sửa window aggregate đã final**. Hai outputs phải có chính sách khôi phục riêng.

## 10. Xác định khi nào hai kết quả đủ chín để đối soát

Không phải mỗi lần stream emit một kết quả tạm là thời điểm thích hợp để bật cảnh báo production.

```text
STREAM
  raw ingestion → watermark advances
      → provisional r1 → update r2 → final-under-grace
                                           │
BATCH                                      │
  source manifest closes                  │
      → immutable snapshot → replay → final batch
                                           │
                            comparison checkpoint
                                           │
                           compare + classify reasons
```

Một **comparison readiness gate** cần kiểm:

- Manifest nguồn đủ và có identity đáng tin.
- Stream final watermark/policy và revision đúng.
- Batch hoàn tất trên snapshot đã pin.
- Các source events mà mỗi bên được phép nhìn thấy được **chỉ định rõ**; không âm thầm so trước/sau late events.
- Rule/reference/schema/semantic versions tương thích.
- Không có pending CDC/replay làm projection bị thay đổi giữa lúc so.
- Cùng consumer scope và quyền sử dụng.

### 10.1. Hai chế độ đối soát hữu ích

**Chế độ A — Same-cutoff parity.** Cố định **cùng source high-water mark/event set** cho hai engine và chạy shadow/replay. Mục tiêu là kiểm **logic parity** không bị ảnh hưởng bởi dữ liệu đến sau cutoff.

**Chế độ B — Final-business completeness.** Batch tái tính trên source snapshot cuối kỳ đã đủ; so với stream publication đã final trước đó. Lúc này **late events beyond grace** có thể tạo **expected gap**. Phải gắn reason, đo impact và quyết định restatement; không gọi là logic bug chỉ vì một event tới sau final.

Bài ví dụ sử dụng **chế độ B** để có E08 tới quá muộn, nhưng vẫn có **hai lỗi logic thực**: E09 sai window và E05 sai value. Sau khắc phục có thể dùng chế độ A trên raw đã pin để xác nhận hai engine xử lý giống nhau.

### 10.2. Không nên đặt một timeout thay cho finality

Dữ liệu sau 10 phút wall-clock không mặc định “đủ” nếu một partition đang ngừng gửi. Cần **source watermark, partition health, late cutoff, manifest và business deadline**; timeout có thể là cơ chế cảnh báo/rollback nhưng không thay được evidence.

## 11. PostgreSQL: mô hình raw và hai publication độc lập

Các ví dụ dùng **PostgreSQL 15+**. Để thấy rõ lỗi, dữ liệu có **một source event → một contribution**. Trong sản xuất, nếu fact là aggregate/order state, hãy thay grain và phép đối soát theo contract thực tế.

### 11.1. Raw events đã deduplicate và kiểm payload identity

```sql
CREATE TABLE dq_recon_raw_event (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    amount_minor NUMERIC(24,0) NOT NULL,
    currency_code TEXT NOT NULL,
    raw_payload_hash TEXT NOT NULL,
    PRIMARY KEY (
        source_snapshot_id, tenant_id,
        source_system, event_id
    ),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(currency_code) <> '')
);
```

Bảng này đại diện cho **raw snapshot đã deduplicate an toàn**, không lưu mọi delivery attempts. Trước khi tạo, tầng ingestion phải kiểm **cùng event ID/hash** là retry hợp lệ; **cùng ID nhưng hash khác** cần quarantine/điều tra, không `ON CONFLICT DO NOTHING` rồi bỏ qua xung đột.

### 11.2. Metadata của publication

```sql
CREATE TABLE dq_recon_publication (
    publication_id TEXT PRIMARY KEY,
    processing_mode TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    event_grain TEXT NOT NULL,
    semantic_version TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    revision BIGINT NOT NULL,
    is_final BOOLEAN NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    evidence_ref TEXT NOT NULL,
    CHECK (processing_mode IN ('STREAM','BATCH')),
    CHECK (window_end > window_start),
    CHECK (revision > 0),
    CHECK (BTRIM(evidence_ref) <> '')
);

CREATE TABLE dq_recon_contribution (
    publication_id TEXT NOT NULL
        REFERENCES dq_recon_publication(publication_id),
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    amount_minor NUMERIC(24,0) NOT NULL,
    currency_code TEXT NOT NULL,
    PRIMARY KEY (
        publication_id,tenant_id,source_system,event_id
    ),
    CHECK (BTRIM(currency_code) <> '')
);
```

Một contribution được nhận diện bởi **publication ID + source event identity**. Publication ID chỉ đến **một revision bất biến**. Production cần **append-only audit, quyền truy cập, hash, thời gian finality và source offset bounds**, đồng thời bảo đảm không tự thay thế nội dung publication cũ bằng `UPDATE`.

**Không coi `is_final=true` là nguồn đầy đủ.** Cần nguồn manifest/checkpoint riêng, nhất là khi stream final vì grace expired.

### 11.3. Manifest cửa sổ W0

```sql
CREATE TABLE dq_recon_window_manifest (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    is_verified BOOLEAN NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
        source_snapshot_id,tenant_id,
        source_system,window_start
    ),
    CHECK (window_end > window_start),
    CHECK (expected_unique_events >= 0)
);

INSERT INTO dq_recon_window_manifest
VALUES (
    'raw-1015','T1','ORDER_API',
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:05:00Z',
    8, TRUE, TRUE, 'source-manifest-W0'
);
```

Ở một nghiệp vụ có **expected=0** hợp lệ, `0/0` không tạo coverage rate; cần policy `EMPTY_VALID` có evidence, không tự gán 100%.

## 12. PostgreSQL: tạo dữ liệu mẫu và hai publication

### 12.1. Raw snapshot có 9 events

```sql
INSERT INTO dq_recon_raw_event (
    source_snapshot_id,tenant_id,source_system,
    event_id,event_at,amount_minor,
    currency_code,raw_payload_hash
)
VALUES
('raw-1015','T1','ORDER_API','E01',
 '2026-12-10T10:00:15Z',100000,'VND','h01'),
('raw-1015','T1','ORDER_API','E02',
 '2026-12-10T10:00:40Z',200000,'VND','h02'),
('raw-1015','T1','ORDER_API','E03',
 '2026-12-10T10:01:20Z', 50000,'VND','h03'),
('raw-1015','T1','ORDER_API','E04',
 '2026-12-10T10:02:00Z',     0,'VND','h04'),
('raw-1015','T1','ORDER_API','E05',
 '2026-12-10T10:02:35Z', 75000,'VND','h05'),
('raw-1015','T1','ORDER_API','E06',
 '2026-12-10T10:03:10Z',125000,'VND','h06'),
('raw-1015','T1','ORDER_API','E07',
 '2026-12-10T10:04:20Z', 30000,'VND','h07'),
('raw-1015','T1','ORDER_API','E08',
 '2026-12-10T10:04:45Z', 20000,'VND','h08'),
('raw-1015','T1','ORDER_API','E09',
 '2026-12-10T10:05:10Z', 60000,'VND','h09');
```

Các hash `h01...` là **nhãn giả lập**, không phải checksum/sha256 thực. Không dùng chúng làm bằng chứng an toàn trong production.

### 12.2. Metadata hai output phiên bản cố định

```sql
INSERT INTO dq_recon_publication (
    publication_id,processing_mode,dataset_id,
    source_snapshot_id,tenant_id,source_system,
    window_start,window_end,event_grain,
    semantic_version,rule_version,reference_version,
    revision,is_final,published_at,evidence_ref
)
VALUES
(
    'batch-W0-r1','BATCH','order_event_contribution',
    'raw-1015','T1','ORDER_API',
    '2026-12-10T10:00:00Z','2026-12-10T10:05:00Z',
    'tenant+source+event_id',
    'net-amount-v1','order-v3','currency-map-v2',
    1,TRUE,'2026-12-10T10:15:30Z','batch-replay-evidence'
),
(
    'stream-W0-r1','STREAM','order_event_contribution',
    'raw-1015','T1','ORDER_API',
    '2026-12-10T10:00:00Z','2026-12-10T10:05:00Z',
    'tenant+source+event_id',
    'net-amount-v1','order-v3','currency-map-v2',
    1,TRUE,'2026-12-10T10:07:30Z','stream-final-evidence'
);
```

**Cảnh báo về snapshot ID trong ví dụ:** `raw-1015` là **snapshot phục vụ đánh giá vào 10:15**; batch thực sự tính từ snapshot này, còn stream r1 được final trước đó và **không nhận E08**. Metadata production không nên giả vờ stream đã xử lý toàn bộ `raw-1015`. Cần **source offset bounds, source progress snapshot và late-side-output inventory** của stream r1 để thể hiện rõ **tập input được stream sử dụng**, thay vì chỉ một trường `source_snapshot_id` chung. Bài cố ý giữ metadata source evaluation snapshot như nhau để đơn giản hóa các truy vấn; cổng kiểm tra thực tế phải xác nhận **khác biệt nguồn được diễn giải theo watermark/grace policy**, không coi r1 và batch r1 là same-cutoff parity.

### 12.3. Hai tập contribution: lỗi được cài có chủ đích

```sql
-- Batch dựng từ immutable raw theo event-time window.
INSERT INTO dq_recon_contribution (
    publication_id,tenant_id,source_system,
    event_id,event_at,amount_minor,currency_code
)
SELECT
    'batch-W0-r1',
    tenant_id,source_system,event_id,
    event_at,amount_minor,currency_code
FROM dq_recon_raw_event
WHERE source_snapshot_id = 'raw-1015'
  AND tenant_id = 'T1'
  AND source_system = 'ORDER_API'
  AND event_at >= '2026-12-10T10:00:00Z'
  AND event_at <  '2026-12-10T10:05:00Z';

-- CHỈ LÀ DỮ LIỆU KIỂM THỬ CÓ LỖI.
-- Stream bỏ E08 (too late), gán nhầm E09 vào W0,
-- và áp sai amount của E05.
INSERT INTO dq_recon_contribution (
    publication_id,tenant_id,source_system,
    event_id,event_at,amount_minor,currency_code
)
SELECT
    'stream-W0-r1',
    tenant_id,source_system,event_id,
    event_at,
    CASE WHEN event_id = 'E05'
         THEN amount_minor - 5000
         ELSE amount_minor END,
    currency_code
FROM dq_recon_raw_event
WHERE source_snapshot_id = 'raw-1015'
  AND tenant_id = 'T1'
  AND source_system = 'ORDER_API'
  AND event_id IN (
      'E01','E02','E03','E04','E05','E06','E07','E09'
  );
```

Đoạn `CASE` sai amount và filter sai cửa sổ là **cách dựng fixture có lỗi để học kiểm tra**, không phải code pipeline được khuyến nghị. Batch lấy raw qua một logic đơn giản không đủ để xác minh accuracy độc lập; muốn có truth về giá trị phải đối soát ledger/source-of-truth.

## 13. SQL: preflight khả năng so sánh

**Trước khi `FULL OUTER JOIN`**, so metadata của hai publication. `$1` là ID stream, `$2` là ID batch. Truy vấn trả một hàng khi cả hai publication tồn tại.

```sql
WITH s AS (
    SELECT * FROM dq_recon_publication
    WHERE publication_id = $1
),
b AS (
    SELECT * FROM dq_recon_publication
    WHERE publication_id = $2
)
SELECT
    s.publication_id AS stream_publication,
    b.publication_id AS batch_publication,
    s.revision AS stream_revision,
    b.revision AS batch_revision,
    s.is_final AS stream_is_final,
    b.is_final AS batch_is_final,
    (
        s.processing_mode = 'STREAM'
        AND b.processing_mode = 'BATCH'
        AND s.dataset_id = b.dataset_id
        AND s.tenant_id = b.tenant_id
        AND s.source_system = b.source_system
        AND s.window_start = b.window_start
        AND s.window_end = b.window_end
        AND s.event_grain = b.event_grain
        AND s.semantic_version = b.semantic_version
        AND s.rule_version = b.rule_version
        AND s.reference_version = b.reference_version
    ) AS core_contract_compatible,
    (
        s.source_snapshot_id = b.source_snapshot_id
    ) AS same_evaluation_raw_snapshot,
    CASE
        WHEN NOT s.is_final OR NOT b.is_final
            THEN 'WAIT_FOR_FINALITY'
        WHEN s.processing_mode <> 'STREAM'
          OR b.processing_mode <> 'BATCH'
          OR s.dataset_id <> b.dataset_id
          OR s.tenant_id <> b.tenant_id
          OR s.source_system <> b.source_system
          OR s.window_start <> b.window_start
          OR s.window_end <> b.window_end
          OR s.event_grain <> b.event_grain
          OR s.semantic_version <> b.semantic_version
          OR s.rule_version <> b.rule_version
          OR s.reference_version <> b.reference_version
            THEN 'NOT_COMPARABLE_CONTRACT'
        WHEN s.source_snapshot_id <> b.source_snapshot_id
            THEN 'NOT_COMPARABLE_INPUT_SCOPE'
        ELSE 'CORE_PRECHECK_PASS'
    END AS comparison_precheck
FROM s CROSS JOIN b;
```

Kỳ vọng ví dụ: `core_contract_compatible=true`, `same_evaluation_raw_snapshot=true`, `comparison_precheck=CORE_PRECHECK_PASS`. Nhưng **đó mới là metadata cốt lõi**. Trong production cần kiểm thêm **stream-consumed offsets và side outputs vs full raw snapshot**, source manifest, watermarks, policy version, source permissions và effective cutoff. Khi `precheck=CORE_PRECHECK_PASS` mà E08 ở late-side-output, phải ghi **INPUT_LATE_GAP** thay vì giả rằng hai engine đã tiêu thụ cùng sự kiện.

Nếu query trả **0 hàng**, thiếu publication ID → **UNKNOWN_PUBLICATION**, không phải PASS. Nếu nhiều phiên bản đang tồn tại, phải chọn **chính xác ID đã chốt**, không lấy revision ngẫu nhiên từ `ORDER BY published_at DESC LIMIT 1`.

## 14. SQL: đối soát tập khóa và giá trị theo từng event

Truy vấn sau là phép kiểm tra trọng tâm. Tham số `$1='stream-W0-r1'`, `$2='batch-W0-r1'`.

```sql
WITH stream_rows AS (
    SELECT
        tenant_id,source_system,event_id,event_at,
        amount_minor,currency_code
    FROM dq_recon_contribution
    WHERE publication_id = $1
),
batch_rows AS (
    SELECT
        tenant_id,source_system,event_id,event_at,
        amount_minor,currency_code
    FROM dq_recon_contribution
    WHERE publication_id = $2
),
compared AS (
    SELECT
        COALESCE(s.tenant_id,b.tenant_id) AS tenant_id,
        COALESCE(s.source_system,b.source_system)
            AS source_system,
        COALESCE(s.event_id,b.event_id) AS event_id,
        s.amount_minor AS stream_amount_minor,
        b.amount_minor AS batch_amount_minor,
        s.currency_code AS stream_currency,
        b.currency_code AS batch_currency,
        s.event_at AS stream_event_at,
        b.event_at AS batch_event_at,
        CASE
            WHEN s.event_id IS NULL THEN 'MISSING_IN_STREAM'
            WHEN b.event_id IS NULL THEN 'EXTRA_IN_STREAM'
            WHEN s.event_at IS DISTINCT FROM b.event_at
              OR s.currency_code IS DISTINCT FROM b.currency_code
              OR s.amount_minor IS DISTINCT FROM b.amount_minor
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS diff_reason
    FROM stream_rows AS s
    FULL OUTER JOIN batch_rows AS b
      ON b.tenant_id = s.tenant_id
     AND b.source_system = s.source_system
     AND b.event_id = s.event_id
)
SELECT *
FROM compared
WHERE diff_reason <> 'MATCH'
ORDER BY diff_reason,event_id;
```

Kết quả kỳ vọng:

| `event_id` | `diff_reason` | `stream_amount_minor` | `batch_amount_minor` |
|---|---|---:|---:|
| E09 | EXTRA_IN_STREAM | 60.000 | NULL |
| E08 | MISSING_IN_STREAM | NULL | 20.000 |
| E05 | VALUE_MISMATCH | 70.000 | 75.000 |

**Vì sao dùng `IS DISTINCT FROM`?** Phép so này xử lý được `NULL` có chủ ý; `NULL = NULL` trong SQL ba giá trị không trả TRUE. Tuy nhiên, **cả hai cùng NULL** chưa chứng minh đúng: nếu amount là bắt buộc, hãy có **validity gate** để không cho phép NULL ngay từ đầu.

### 14.1. Đừng làm mất namespace khi join

`event_id='E08'` ở hai tenants có thể là hai sự kiện khác. Khóa so là **`(tenant_id,source_system,event_id)`**, không chỉ `event_id`. Với CDC nhiều event/entity, grain còn phải có `event_version/operation_id` khi source contract yêu cầu.

### 14.2. Vì sao full outer join đáng dùng hơn so tổng?

- Bên stream thiếu khóa → `MISSING_IN_STREAM`.
- Bên stream có khóa ngoài batch → `EXTRA_IN_STREAM`.
- Khóa chung nhưng event time/amount/currency khác → `VALUE_MISMATCH`.
- Khóa chung và các trường được đo bằng nhau → `MATCH`.

Nếu chỉ dùng `LEFT JOIN` từ batch sang stream, **không phát hiện extra stream keys**. Nếu chỉ so COUNT, cả hai bằng 8 sẽ che mất E08/E09.

## 15. SQL: báo cáo chênh lệch có mẫu số và tiền

Tái sử dụng CTE `compared` ở mục 14, hoặc materialize vào một bảng staging bất biến có `comparison_id`. Bảng staging có dữ liệu của đúng **hai publication IDs** mới giúp báo cáo tái lập.

```sql
WITH stream_rows AS (
    SELECT tenant_id,source_system,event_id,event_at,
           amount_minor,currency_code
    FROM dq_recon_contribution
    WHERE publication_id = $1
),
batch_rows AS (
    SELECT tenant_id,source_system,event_id,event_at,
           amount_minor,currency_code
    FROM dq_recon_contribution
    WHERE publication_id = $2
),
diff AS (
    SELECT
        s.event_id AS stream_key,
        b.event_id AS batch_key,
        s.amount_minor AS stream_amount,
        b.amount_minor AS batch_amount,
        CASE
            WHEN s.event_id IS NULL THEN 'MISSING_IN_STREAM'
            WHEN b.event_id IS NULL THEN 'EXTRA_IN_STREAM'
            WHEN s.event_at IS DISTINCT FROM b.event_at
              OR s.currency_code IS DISTINCT FROM b.currency_code
              OR s.amount_minor IS DISTINCT FROM b.amount_minor
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS reason
    FROM stream_rows AS s
    FULL OUTER JOIN batch_rows AS b
      ON b.tenant_id=s.tenant_id
     AND b.source_system=s.source_system
     AND b.event_id=s.event_id
)
SELECT
    (SELECT COUNT(*) FROM stream_rows) AS stream_rows,
    (SELECT COUNT(*) FROM batch_rows) AS batch_rows,
    COUNT(*) AS union_unique_keys,
    COUNT(*) FILTER (WHERE reason='MATCH') AS matched_keys,
    COUNT(*) FILTER (
        WHERE reason='MISSING_IN_STREAM'
    ) AS missing_in_stream,
    COUNT(*) FILTER (
        WHERE reason='EXTRA_IN_STREAM'
    ) AS extra_in_stream,
    COUNT(*) FILTER (
        WHERE reason='VALUE_MISMATCH'
    ) AS value_mismatch_keys,
    (SELECT SUM(amount_minor) FROM stream_rows)
        AS stream_amount_minor,
    (SELECT SUM(amount_minor) FROM batch_rows)
        AS batch_amount_minor
FROM diff;
```

Kết quả mẫu:

```text
stream_rows           = 8
batch_rows            = 8
union_unique_keys     = 9
matched_keys          = 6
missing_in_stream     = 1
extra_in_stream       = 1
value_mismatch_keys   = 1
stream_amount_minor   = 635000
batch_amount_minor    = 600000
```

Do đó `COUNT(*)` hai bên bằng nhau là **chỉ số gây hiểu lầm**; **`union_unique_keys=9`** cho thấy có một khóa chỉ ở mỗi bên. Hãy ghi `comparison_id, stream_publication_id, batch_publication_id, manifest_ref, policy_version, as_of` kèm report.

### 15.1. Chỉ số chênh lệch nên có mẫu số và không chồng nghĩa

\[
\text{key-symmetric-diff count}
=|S\setminus B|+|B\setminus S|=2
\]

\[
\text{value mismatch share on common keys}
=\frac{1}{7}\approx14.29\%
\]

\[
\text{source-completeness of W0 stream}
=\frac{\text{valid W0 keys present in stream}}{8}
=\frac{7}{8}=87.5\%
\]

Chỉ số cuối **không tính E09** vì nó thuộc W1 dù stream gán nhầm vào W0. Đừng thay `7/8` bằng `8/8` dựa trên số dòng hiện hữu.

### 15.2. Tránh số tiền chênh có dấu triệt tiêu nhau

`stream_amount−batch_amount=+35.000` trong ví dụ. Nhưng **absolute amount difference** theo cặp khóa cần được báo riêng:

- Khóa chung E05 có `|70.000−75.000|=5.000`.
- Khóa E08 thiếu 20.000.
- Khóa E09 thừa 60.000.

Tổng ảnh hưởng theo cách cộng **độ lệch tuyệt đối** ở ví dụ là **85.000**, khác delta ròng **+35.000**. Cả hai đều hữu ích nhưng mang nghĩa khác; không dùng absolute sum làm “thiệt hại tài chính” khi chưa biết ngữ nghĩa của event, refunds và luật bồi hoàn.

## 16. SQL: bắt lỗi gán cửa sổ và kiểm source expected

### 16.1. Phát hiện event không thuộc window của publication

```sql
SELECT
    p.publication_id,
    c.event_id,
    c.event_at,
    p.window_start,
    p.window_end
FROM dq_recon_contribution AS c
JOIN dq_recon_publication AS p
  ON p.publication_id=c.publication_id
WHERE p.publication_id='stream-W0-r1'
  AND (
      c.event_at < p.window_start
      OR c.event_at >= p.window_end
  )
ORDER BY c.event_id;
```

Trả về **E09**, vì `event_at=10:05:10` thuộc W1. Đây là **KNOWN_HARD_FAILURE** cho correctness của window; không phải khác biệt do late event bình thường.

### 16.2. Đối soát manifest→raw→publication theo event time

```sql
WITH m AS (
    SELECT *
    FROM dq_recon_window_manifest
    WHERE source_snapshot_id='raw-1015'
      AND tenant_id='T1'
      AND source_system='ORDER_API'
      AND window_start='2026-12-10T10:00:00Z'
),
raw_in_w AS (
    SELECT r.*
    FROM dq_recon_raw_event AS r
    JOIN m
      ON r.source_snapshot_id=m.source_snapshot_id
     AND r.tenant_id=m.tenant_id
     AND r.source_system=m.source_system
    WHERE r.event_at>=m.window_start
      AND r.event_at<m.window_end
),
stream_w AS (
    SELECT c.*
    FROM dq_recon_contribution AS c
    WHERE c.publication_id='stream-W0-r1'
)
SELECT
    m.expected_unique_events,
    m.is_closed,
    m.is_verified,
    (SELECT COUNT(*) FROM raw_in_w) AS raw_unique_in_w,
    (SELECT COUNT(*) FROM stream_w) AS stream_total_rows,
    (
        SELECT COUNT(*)
        FROM raw_in_w AS r
        LEFT JOIN stream_w AS s
          ON s.tenant_id=r.tenant_id
         AND s.source_system=r.source_system
         AND s.event_id=r.event_id
        WHERE s.event_id IS NULL
    ) AS raw_w_missing_in_stream,
    (
        SELECT COUNT(*)
        FROM stream_w AS s
        LEFT JOIN raw_in_w AS r
          ON r.tenant_id=s.tenant_id
         AND r.source_system=s.source_system
         AND r.event_id=s.event_id
        WHERE r.event_id IS NULL
    ) AS stream_outside_raw_window
FROM m;
```

Kết quả: `expected=8`, `raw_unique_in_w=8`, `stream_total_rows=8`, `raw_w_missing_in_stream=1`, `stream_outside_raw_window=1`. Hai số cuối phát hiện **E08 thiếu và E09 sai scope**, dù hai count vẫn bằng nhau.

Nếu manifest không tồn tại hoặc chưa được xác minh, query trả 0 hàng hoặc cờ false: **UNKNOWN_SOURCE_COVERAGE**, không được tự suy tập raw đủ nguồn.

### 16.3. Kiểm tra amount theo currency

Trong ví dụ tất cả amount thuộc **VND**. Khi có nhiều currency, không cộng bừa:

```sql
SELECT
    publication_id,
    currency_code,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS total_amount_minor
FROM dq_recon_contribution
WHERE publication_id IN ('stream-W0-r1','batch-W0-r1')
GROUP BY publication_id,currency_code
ORDER BY currency_code,publication_id;
```

Nếu cần đối chiếu USD/VND bằng quy đổi, phải có **FX rate version, hiệu lực thời gian, rounding policy và business approval**, đồng thời nên giữ kiểm tra số tiền gốc **theo currency trước**.

## 17. Late side output và phép đối soát có giải thích

E08 có `event_at=10:04:45`, tới sau khi watermark vượt `10:07`, nên không nằm trong stream r1. Hệ thống cần lưu record minh bạch:

```text
late_event_id          = E08
window_id              = W0
event_at               = 10:04:45Z
received_at            = 10:07:15Z
watermark_at_decision  = 10:07:05Z
window_end             = 10:05:00Z
grace                  = 2 minutes
decision               = TOO_LATE_SIDE_OUTPUT
accepted_into_r1       = false
raw_payload_hash       = h08
source_snapshot_id     = raw-1015
owner                  = orders-stream-owner
next_action            = RESTATEMENT_REVIEW
```

Không thể tuyên bố `late_gap=E08` chỉ bằng cách thấy E08 không có trong stream; cần **dữ liệu side-output/audit và watermark policy**. Nếu thiếu evidence, nguyên nhân là **UNKNOWN_MISSING_STREAM_KEY**, không phỏng đoán rằng nó “chắc là đến muộn”.

### 17.1. Phân biệt ba phép đối soát

1. **Source-to-raw:** manifest 8, raw W0 8 → đã nhận đủ tại as-of 10:15.
2. **Raw-to-stream-decision:** raw W0 8 = accepted đúng W0 7 + too-late 1 → phân loại đủ nếu audit chứng thực.
3. **Accepted-to-published:** accepted W0 7 phải khớp published W0 7. Nhưng stream r1 lại xuất **8** vì E09 bị đưa nhầm → **publication correctness fail**, dù source late handling của E08 có giải thích.

**Đây là ba loại lỗi khác nhau.** Một **accepted-to-published PASS** không đủ chứng minh source complete; một **raw-to-decision PASS** không chứng minh published không có event ngoài scope.

### 17.2. Không dùng E08 để che E05 và E09

Nếu owner chấp nhận loại E08 vì quá hạn, cần vẫn **BLOCK** lỗi amount E05 và gán cửa sổ E09. Khi có nhiều reason codes, lưu tất cả:

```text
GAP_TOO_LATE_WITH_EVIDENCE: E08
OUT_OF_WINDOW_PUBLISHED: E09
AMOUNT_MISMATCH: E05
source_receipt_coverage: 100% (at raw-1015)
stream_window_correct_key_coverage: 87.5%
publication_status: NOT_READY
```

## 18. Reconciliation gate: PASS, WARN, BLOCK, UNKNOWN, NOT_COMPARABLE

| Kết quả | Điều kiện | Quyết định |
|---|---|---|
| **PASS** | Contract/source scope tương thích, dữ liệu đủ theo policy, keys/values/finality đúng | Có thể dùng như một evidence cho readiness |
| **WARN / EXPECTED_TEMPORARY_GAP** | Stream provisional hoặc missing late trong giới hạn được phép, có evidence và chưa quá deadline | Ghi giới hạn; chưa gọi final parity PASS |
| **BLOCK** | Sai window, duplicate output, currency/value mismatch, ghi state CDC cũ, sai quyền hoặc vượt hard SLA | Không publish chính thức cho consumer bị ảnh hưởng |
| **UNKNOWN** | Thiếu manifest, nguồn truth, watermark audit, status finality, key lineage hoặc kiểm tra chưa chạy | Không tự suy PASS; thu thập evidence |
| **NOT_COMPARABLE** | Khác source/window/grain/semantic versions chưa có adapter đã duyệt | Không tính tỷ lệ parity; chuẩn hóa contract hoặc chọn cặp publication khác |
| **READY_WITH_LIMITATIONS** | Chỉ những sai lệch được consumer policy cho phép, có approval, disclosure, owner, expiry và restricted use | Publication bị giới hạn rõ phạm vi |

Trong thực tế **có thể vừa có hard failure vừa thiếu evidence**: ví dụ E09 đã xác nhận ngoài kỳ, còn một partition chưa có manifest. Status cuối **BLOCK**, đồng thời giữ cả reason `UNKNOWN_SOURCE_PARTITION`. Không để một status tổng xóa mất thông tin cần điều tra.

### 18.1. Cổng theo consumer

| Ràng buộc | Finance settlement | Ops trend preview |
|---|---|---|
| Window/event key correctness | Hard gate | Hard gate trừ khi policy quy định projection riêng |
| Amount theo key đúng currency | Hard gate | Có thể không áp dụng nếu Ops **không hề dùng/export amount**, phải kiểm projection |
| Missing late events | Thường phải restate/đủ nguồn trước quyết toán | Có thể cho tạm có disclosure/expiry |
| Publication revision final | Bắt buộc | Có thể dùng provisional được gắn nhãn |
| Source manifest | Bắt buộc | Phải có mức evidence tối thiểu theo policy |
| Data permission/tenant | Hard gate | Hard gate |
| Consumer deadline | Hard gate theo nghiệp vụ | Theo SLA được duyệt |

**Không nên tăng ngưỡng chênh lệch số tiền để che một lỗi ghi tiền theo khóa.** Với dữ liệu quyết toán, một giao dịch sai có thể cần chặn dù tỷ lệ mismatch trên hàng triệu dòng rất thấp.

## 19. Java 17+: so sánh metadata, khóa và giá trị

Ví dụ Java này nhận **hai publication đã pin version**. Nó không kết nối nguồn dữ liệu, chỉ minh họa đối soát ở mức per-event và tổng hợp reason. Dùng `BigDecimal` cho minor units; mỗi currency có tổng riêng. Các bản ghi thiếu/duplicate key hoặc metadata khác nghĩa không được âm thầm bỏ qua.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class StreamBatchReconciliation {
    record Key(String tenant, String source, String eventId) {}

    record Contribution(
        Key key,
        Instant eventAt,
        String currency,
        BigDecimal amountMinor
    ) {}

    record Contract(
        String dataset,
        String sourceSnapshot,
        String tenant,
        String source,
        Instant windowStart,
        Instant windowEnd,
        String grain,
        String semanticVersion,
        String ruleVersion,
        String referenceVersion,
        boolean isFinal
    ) {}

    record Publication(
        String publicationId,
        Contract contract,
        List<Contribution> rows
    ) {}

    record Finding(String reason, Key key, String detail) {}

    record Result(
        String status,
        int streamRowCount,
        int batchRowCount,
        Map<String, BigDecimal> streamTotals,
        Map<String, BigDecimal> batchTotals,
        List<Finding> findings
    ) {}

    private static Map<String, BigDecimal> totals(
            List<Contribution> rows) {
        Map<String, BigDecimal> sums = new LinkedHashMap<>();
        for (Contribution row : rows) {
            if (row.currency() != null
                    && row.amountMinor() != null) {
                sums.merge(
                    row.currency(), row.amountMinor(),
                    BigDecimal::add
                );
            }
        }
        return Map.copyOf(sums);
    }

    private static boolean comparable(Contract s, Contract b) {
        return s.isFinal()
            && b.isFinal()
            && Objects.equals(s.dataset(), b.dataset())
            && Objects.equals(s.sourceSnapshot(),
                              b.sourceSnapshot())
            && Objects.equals(s.tenant(), b.tenant())
            && Objects.equals(s.source(), b.source())
            && Objects.equals(s.windowStart(), b.windowStart())
            && Objects.equals(s.windowEnd(), b.windowEnd())
            && Objects.equals(s.grain(), b.grain())
            && Objects.equals(s.semanticVersion(),
                              b.semanticVersion())
            && Objects.equals(s.ruleVersion(), b.ruleVersion())
            && Objects.equals(s.referenceVersion(),
                              b.referenceVersion());
    }

    public static Result compare(
            Publication stream, Publication batch) {
        Objects.requireNonNull(stream);
        Objects.requireNonNull(batch);
        Objects.requireNonNull(stream.contract());
        Objects.requireNonNull(batch.contract());
        Objects.requireNonNull(stream.rows());
        Objects.requireNonNull(batch.rows());

        List<Finding> issues = new ArrayList<>();
        if (!comparable(stream.contract(), batch.contract())) {
            issues.add(new Finding(
                "NOT_COMPARABLE_CONTRACT", null,
                "Different contract/snapshot or nonfinal output"
            ));
            return new Result(
                "NOT_COMPARABLE", -1, -1,
                Map.of(), Map.of(), List.copyOf(issues)
            );
        }

        Map<Key, Contribution> s = new LinkedHashMap<>();
        Map<Key, Contribution> b = new LinkedHashMap<>();
        boolean duplicateKey = false;

        for (Contribution row : stream.rows()) {
            if (row == null || row.key() == null) {
                issues.add(new Finding(
                    "INVALID_STREAM_ROW", null, "Missing key"
                ));
                duplicateKey = true;
                continue;
            }
            if (s.putIfAbsent(row.key(), row) != null) {
                duplicateKey = true;
                issues.add(new Finding(
                    "DUPLICATE_STREAM_KEY", row.key(),
                    "Same key twice within publication"
                ));
            }
        }
        for (Contribution row : batch.rows()) {
            if (row == null || row.key() == null) {
                issues.add(new Finding(
                    "INVALID_BATCH_ROW", null, "Missing key"
                ));
                duplicateKey = true;
                continue;
            }
            if (b.putIfAbsent(row.key(), row) != null) {
                duplicateKey = true;
                issues.add(new Finding(
                    "DUPLICATE_BATCH_KEY", row.key(),
                    "Same key twice within publication"
                ));
            }
        }

        // Không dùng Map silently overwrite duplicate keys.
        if (duplicateKey) {
            return new Result(
                "BLOCK_DUPLICATE_OR_INVALID_KEY",
                stream.rows().size(), batch.rows().size(),
                totals(stream.rows()), totals(batch.rows()),
                List.copyOf(issues)
            );
        }

        Contract c = stream.contract();
        Set<Key> union = new LinkedHashSet<>(s.keySet());
        union.addAll(b.keySet());

        for (Key key : union) {
            Contribution left = s.get(key);
            Contribution right = b.get(key);

            if (!Objects.equals(key.tenant(), c.tenant())
                    || !Objects.equals(key.source(), c.source())) {
                issues.add(new Finding(
                    "OUT_OF_SCOPE_KEY", key,
                    "Tenant/source not in contract"
                ));
            }

            if (left == null) {
                issues.add(new Finding(
                    "MISSING_IN_STREAM", key,
                    "Batch has key; stream has no key"
                ));
                continue;
            }
            if (right == null) {
                issues.add(new Finding(
                    "EXTRA_IN_STREAM", key,
                    "Stream key is absent from batch"
                ));
            }

            // Check both outputs against event-time window.
            for (Contribution row : new Contribution[]{left,right}) {
                if (row == null) continue;
                if (row.eventAt() == null
                        || row.currency() == null
                        || row.amountMinor() == null
                        || row.amountMinor().stripTrailingZeros()
                            .scale() > 0) {
                    issues.add(new Finding(
                        "INVALID_CONTRIBUTION", key,
                        "Missing time/currency/amount or noninteger minor unit"
                    ));
                    continue;
                }
                if (row.eventAt().isBefore(c.windowStart())
                        || !row.eventAt().isBefore(c.windowEnd())) {
                    issues.add(new Finding(
                        "OUT_OF_WINDOW", key,
                        row.eventAt().toString()
                    ));
                }
            }

            if (right == null) continue;

            boolean different =
                !Objects.equals(left.eventAt(), right.eventAt())
                || !Objects.equals(
                    left.currency(), right.currency())
                || left.amountMinor() == null
                || right.amountMinor() == null
                || left.amountMinor().compareTo(
                    right.amountMinor()) != 0;

            if (different) {
                issues.add(new Finding(
                    "VALUE_MISMATCH", key,
                    "Event time, currency or amount differs"
                ));
            }
        }

        return new Result(
            issues.isEmpty() ? "PASS" : "BLOCK",
            stream.rows().size(), batch.rows().size(),
            totals(stream.rows()), totals(batch.rows()),
            List.copyOf(issues)
        );
    }

    static Contribution row(
            String eventId, String eventAt, String amount) {
        return new Contribution(
            new Key("T1", "ORDER_API", eventId),
            Instant.parse("2026-12-10T" + eventAt + "Z"),
            "VND", new BigDecimal(amount)
        );
    }

    public static void main(String[] args) {
        Contract contract = new Contract(
            "order_event_contribution",
            "raw-1015", "T1", "ORDER_API",
            Instant.parse("2026-12-10T10:00:00Z"),
            Instant.parse("2026-12-10T10:05:00Z"),
            "tenant+source+event_id",
            "net-amount-v1", "order-v3", "currency-map-v2",
            true
        );

        Publication batch = new Publication(
            "batch-W0-r1", contract, List.of(
                row("E01","10:00:15","100000"),
                row("E02","10:00:40","200000"),
                row("E03","10:01:20","50000"),
                row("E04","10:02:00","0"),
                row("E05","10:02:35","75000"),
                row("E06","10:03:10","125000"),
                row("E07","10:04:20","30000"),
                row("E08","10:04:45","20000")
            )
        );

        Publication stream = new Publication(
            "stream-W0-r1", contract, List.of(
                row("E01","10:00:15","100000"),
                row("E02","10:00:40","200000"),
                row("E03","10:01:20","50000"),
                row("E04","10:02:00","0"),
                row("E05","10:02:35","70000"),
                row("E06","10:03:10","125000"),
                row("E07","10:04:20","30000"),
                row("E09","10:05:10","60000")
            )
        );

        Result result = compare(stream,batch);
        System.out.println(result.status());
        // BLOCK
        System.out.println(result.streamRowCount()
            + " / " + result.batchRowCount());
        // 8 / 8
        System.out.println(result.streamTotals());
        // {VND=635000}
        System.out.println(result.batchTotals());
        // {VND=600000}
        for (Finding f : result.findings()) {
            System.out.println(f.reason() + " " + f.key());
        }
        // VALUE_MISMATCH E05
        // EXTRA_IN_STREAM E09
        // OUT_OF_WINDOW E09
        // MISSING_IN_STREAM E08
    }
}
```

### 19.1. Lưu ý về code Java

- Code là **pure in-memory illustration**. Publication còn cần metadata input scope/offset và late-side-output để so **same-cutoff parity**; equality của `sourceSnapshot` trong demo chưa tự chứng minh streaming đã tiêu thụ E08.
- `compare` trả **BLOCK** nếu metadata tương thích nhưng có diff. Với thực tế có expected late-gap, policy engine nên phân nhóm **EXPECTED_LATE_GAP** và **UNEXPLAINED_MISMATCH**, chứ không gộp mọi missing key thành cùng severity.
- Code kiểm `NUMERIC` integer minor units; với currency khác nhau phải **so riêng**, không lấy `streamTotals["VND"]+streamTotals["USD"]`.
- Để tránh duplicate keys, `putIfAbsent` báo lỗi; nó không tự xóa dấu vết retry. Production cần raw delivery log + hash/identity version.
- `isFinal=true` không chứng minh source completeness. Khi stream chưa final hoặc metadata khác, trả `NOT_COMPARABLE` thay vì giả parity score.
- Không dùng Java `double` để so tiền; `BigDecimal.compareTo` so giá trị số, còn precision/scale policy vẫn cần xác minh.
- Code không phát hành publication, không sửa fact và không cấp approval; executor phải kiểm quyền, consumer deadline, transaction, idempotency, audit.

## 20. Khắc phục: sửa window, sửa value, restate late event

Với ví dụ, có ba hành động riêng:

1. **E09:** sửa lỗi stream windowing để event time `10:05:10` được đưa vào **W1**, không phải W0. Kiểm regression các biên `[start,end)`.
2. **E05:** xác minh source value 75.000, sửa transform/rule/reference (nếu có) để stream contribution là **75.000**. So amount theo key với source truth.
3. **E08:** raw thuộc W0 nhưng tới quá muộn sau final; quyết định **restate W0** nếu consumer yêu cầu đầy đủ hoặc policy cho phép sửa final. Giữ late audit và approval.

Khi được duyệt, chạy một **replay/deterministic recompute từ immutable raw** theo rule versions chuẩn. **Không copy batch output thẳng sang stream để lấy parity PASS**: làm vậy sẽ tự tạo equality mà không chứng minh logic stream đã được sửa.

### 20.1. Phiên bản sau khắc phục

```text
stream-W0-r2:
  included E01,E02,E03,E04,E05,E06,E07,E08
  excluded E09 (belongs to W1)
  E05 amount_minor = 75000
  count=8
  sum=600000 VND

batch-W0-r1:
  included E01,E02,E03,E04,E05,E06,E07,E08
  count=8
  sum=600000 VND

per-key difference:
  missing=0, extra=0, value_mismatch=0
```

Lúc này **parity có thể PASS**, sau khi kiểm input scope, version, amount accuracy và publication lineage. **Finance readiness** còn cần xem deadline: nếu bản restatement phát hành sau hạn quyết toán thì phải xử lý SLA/approval riêng, dù dữ liệu đã đúng.

### 20.2. Đừng ghi đè publication r1

Cần lưu:

```text
publication_id      = stream-W0-r2
supersedes          = stream-W0-r1
reason_codes        = LATE_E08, WINDOW_MISROUTE_E09,
                      VALUE_CORRECTION_E05
source_snapshot     = raw-1015
rule_version        = order-v3-fixed-build
approved_by         = finance-data-owner
published_at        = ...
reconciliation_ref  = cmp-W0-r2
consumer_notify_ref = ...
```

Không cập nhật âm thầm r1 rồi để audit cho thấy nó “luôn đúng”. Bản r1 từng được consumer sử dụng có thể cần **đánh dấu không còn hiện hành**, thông báo, tính lại báo cáo downstream và đối soát chênh đã công bố.

### 20.3. Cần phòng ngừa phát bản sửa trùng

- Publication unique key: `(dataset,window,group,revision)` và payload hash.
- Revision monotonic; retry cùng revision/hash → idempotent no-op.
- Retry cùng revision nhưng payload khác → **REVISION_CONFLICT**.
- Commit projection và outbox cùng transaction nếu kiến trúc cho phép.
- Consumer phải hiểu replacement/delta/retraction và ACK đúng version.
- Restatement sau final cần approval/incident link; không chỉ đổi watermark để “lấy lại” event.

## 21. Cảnh báo và dashboard đối soát liên tục

Không nên chỉ hiển thị “số lô khớp”.

| Metric | Định nghĩa | Tác dụng |
|---|---|---|
| `expected_comparisons` | Số window/group/consumer cần đối soát theo lịch | Mẫu số để phát hiện **chưa chạy** |
| `comparison_coverage` | Số cặp publication đủ điều kiện so / expected | Không che UNKNOWN |
| `not_comparable_count` | Metadata/source cutoff/grain khác nhau | Sửa contract |
| `key_symmetric_diff` | Missing + extra event keys | Chênh population |
| `value_mismatch_keys` | Key chung khác field quan trọng | Sai transform/semantic |
| `out_of_window_event_count` | Output có event time ngoài window | Sai windowing |
| `signed_amount_delta_by_currency` | Stream sum − Batch sum theo currency | Chênh tổng |
| `absolute_amount_delta_by_key` | Tổng độ lệch tuyệt đối theo key, cùng currency | Phát hiện sai lệch triệt tiêu |
| `expected_late_gap_count` | Missing keys có side-output/watermark evidence | Chênh do late policy |
| `unexplained_gap_count` | Missing keys không có lý do được chứng minh | Ưu tiên điều tra |
| `duplicate_output_keys` | Trùng key trong publication | Lỗi exactly-once effect |
| `revision_churn` | Số revision/window và lần bị supersede | Ổn định số liệu consumer |
| `source_manifest_coverage` | Raw unique/manifest expected | Đủ nguồn |
| `reconciliation_lag` | Thời gian từ window final đến khi so xong | SLA đối soát |
| `restate_backlog_age` | Tuổi các sai lệch chưa khắc phục | Rủi ro tồn đọng |
| `consumer_stale_version_count` | Consumer còn dùng publication bị supersede | Rủi ro downstream |

**Cần phân vùng theo tenant, source, window, consumer, policy, rule version và currency.** Một lỗi sai tiền nhỏ ở settlement có thể là hard gate; một chênh lệch đếm nhỏ trong dashboard tạm có thể được phép với disclosure và expiry. Không tối ưu metric “parity percentage” bằng cách loại khỏi mẫu số các window chưa so được.

### 21.1. Ngưỡng cảnh báo và baseline

- **Hard gate:** wrong window, duplicate output, unauthorized data, sai tiền/key có hậu quả cao, CDC state bị ghi đè stale.
- **Unknown gate:** thiếu manifest, watermark, source offsets, schema/semantic evidence.
- **Warning:** stream provisional chưa đủ grace hoặc chênh do late policy đã ghi nhận và consumer chấp nhận.
- **Trend:** tỷ lệ reconciliation failures theo source/partition, late-side-output backlog, revision churn, latency.

Ngưỡng cần được phê duyệt **trước khi thấy kết quả**, có version và owner; đừng nới ngưỡng chỉ để tăng số lần PASS.

## 22. Runbook xử lý chênh stream-vs-batch

1. **Tiếp nhận:** có `comparison_id, stream/batch publication IDs`, status và reason codes.
2. **Đóng băng bằng chứng:** raw snapshot, source manifest, broker offsets, watermark/late-output history, schema/semantic versions.
3. **Xác minh cùng contract:** event time window, tenant, grain, currency, rule/reference và source cutoff; nếu khác, trả `NOT_COMPARABLE`.
4. **Tách nguyên nhân:** missing, extra, value, out-of-window, duplicate, CDC stale, clock skew và source incomplete.
5. **Kiểm source correctness:** dùng manifest hoặc ledger có thẩm quyền để biết bên nào đúng; **không mặc định batch đúng**.
6. **Ước lượng blast radius:** event IDs, amount/currency, merchant/tenant, consumer và kỳ đã công bố.
7. **Chặn consumer rủi ro cao:** Finance/settlement hoặc quyền truy cập khi có hard failure.
8. **Lập kế hoạch sửa:** parser/transform/window/replay/late restatement, owner và approval.
9. **Dry run trên raw pinned:** tính lại stream/batch independently, kiểm diff theo key/amount, không thay dữ liệu hiện hành trước khi kiểm.
10. **Phát phiên bản mới:** revision/idempotency/outbox, `supersedes` và audit; không xóa bản cũ.
11. **Kiểm tra lại từ nguồn tới consumer:** manifest→raw→decisions→publication, source keys và currency, deadline/ACK.
12. **Đóng sự cố:** regression tests, bổ sung cảnh báo, owner xác nhận và theo dõi không tái phát.

### 22.1. Khi nào phải dừng ngay?

- Same event ID có payload conflict không giải quyết.
- Một consumer Finance đang dùng sai tiền theo key.
- Có event W1 bị đưa vào publication W0.
- Stream current state lùi source version do reorder.
- Source snapshot/manifest không xác minh hoặc bị thay đổi giữa check và commit.
- Có một revision conflict nhưng sink vẫn tiếp tục cộng delta.
- Quyền tenant/PII không đúng.
- Không xác định được publication nào đã được consumer dùng.

Không chạy `UPDATE` thẳng fact để làm cho số liệu “bằng batch” mà thiếu root-cause evidence và rollback.

## 23. Bài thực hành có đáp án

### 23.1. Bài tập A — Hai count bằng nhau nhưng keys khác

Batch W0 có `{E01,E02,E03,E04,E05,E06,E07,E08}`. Stream W0 có `{E01,E02,E03,E04,E05,E06,E07,E09}`.

**Yêu cầu:** Tính count hai bên, intersection, missing, extra và union. Có được PASS parity chỉ bằng count?

**Đáp án A:**

```text
|Batch| = 8
|Stream| = 8
Intersection = {E01,...,E07} → 7
Batch \ Stream = {E08}      → 1 missing
Stream \ Batch = {E09}      → 1 extra
Union = 9
```

**Không.** Cả hai có count 8 nhưng **symmetric key diff=2**. Phải kiểm E08 late-side-output, E09 window membership và values của khóa chung.

### 23.2. Bài tập B — Tính chênh tiền có giải thích

Batch có tổng **600.000**, stream **635.000**. E08 thiếu ở stream với **20.000**, E09 thừa **60.000**, E05 stream thấp hơn batch **5.000**.

**Yêu cầu:** Chứng minh chênh tổng và tính tổng độ lệch tuyệt đối theo các nguyên nhân.

**Đáp án B:**

\[
\Delta_{\mathrm{signed}}=-20{,}000+60{,}000-5{,}000
=35{,}000
\]

\[
\Delta_{\mathrm{absolute}}=20{,}000+60{,}000+5{,}000
=85{,}000
\]

**35.000** phản ánh chênh ròng; **85.000** phản ánh tổng độ lệch tuyệt đối của các contributions trong bài. Không gọi một trong hai là tổn thất tài chính thực nếu chưa có nghiệp vụ settlement/refund/compensation.

### 23.3. Bài tập C — Cùng tổng nhưng sai theo key

Batch: `A=900.000`, `B=100.000`; stream: `A=100.000`, `B=900.000`, cùng currency và event window.

**Yêu cầu:** Sum có tìm ra lỗi không? Bao nhiêu value mismatches?

**Đáp án C:** Tổng cả hai bằng **1.000.000**, `row_count=2` và tập keys giống nhau, nhưng **2 value mismatches**. Phải so amount theo key/currency, không chỉ sum. Nếu settlement dùng dữ liệu này, hard gate **BLOCK**.

### 23.4. Bài tập D — Chênh do nguồn tới muộn

Window W0 chốt theo stream grace lúc watermark `10:07`. Event E08 xảy ra `10:04:45`, nhận `10:07:15`, watermark trước quyết định `10:07:05`. Batch chạy 10:15 lấy đủ E08.

**Yêu cầu:** E08 thuộc window nào? Có được tự thêm E08 vào bản stream đã final không? Cần evidence gì để coi đây là expected late gap?

**Đáp án D:** E08 thuộc **W0** vì `event_at<10:05`. Nó quá hạn dưới **watermark≥10:07** theo policy ví dụ. Không âm thầm sửa final r1; giữ **raw, watermark-at-decision, grace/policy version, late side output, source event identity**, xin approval nếu cần restatement, xuất r2 và notify consumer. Không có evidence thì nguyên nhân là **UNKNOWN**, không được tự gán late.

### 23.5. Bài tập E — Sai kỳ do ingestion time

E09 xảy ra lúc `10:05:10Z`, nhận lúc `10:05:11Z`; stream W0 được định nghĩa `[10:00,10:05)` nhưng output vẫn chứa E09.

**Yêu cầu:** Đây có phải E09 “đến quá muộn” không? Phải kiểm gì?

**Đáp án E:** **Không.** E09 thuộc **W1** theo event time, không thuộc W0. Đây là **OUT_OF_WINDOW_PUBLISHED**, có thể do window key, join/filter, timezone/precision hoặc partitioning sai. Phải kiểm định nghĩa cửa sổ, khóa group, event time vs processing time và regression boundaries; **BLOCK** W0 cho use case cần đúng kỳ.

### 23.6. Bài tập F — Khác grain: CDC events và order state

Nguồn có **3 events** cho đơn O42: CREATED v10, PAID v12 và CONFIRMED v11 đến không đúng thứ tự. Batch output có **1 row current order**.

**Yêu cầu:** Có được yêu cầu `stream_event_count=batch_order_row_count`? Current version cuối phải là bao nhiêu nếu v12 mới nhất?

**Đáp án F:** Không; hai dataset **khác grain**. Cần fold stream CDC theo **source version**, batch rebuild current state theo cùng cutoff; so **một current order O42 ở v12**, không so `3=1`. Không để v11 đến sau ghi đè v12. Nếu cùng version có payload khác, phải xử lý version conflict.

### 23.7. Bài tập G — Revision bị cộng hai lần

Stream emit `revision1,count=7` và `revision2,count=8`, trong khi batch final count=8. Consumer SUM hai messages và hiển thị 15.

**Yêu cầu:** Sai ở đâu? Cách sửa?

**Đáp án G:** Consumer coi **replacement snapshot** là delta, làm tăng count giả. Dùng **upsert theo window/group với revision tăng đơn điệu** để giữ bản 8, hoặc dùng delta/retraction đúng contract. Retry revision phải idempotent; cùng revision khác hash → **REVISION_CONFLICT**.

### 23.8. Bài tập H — Không có manifest thì có so được completeness?

Stream và batch đều có `100.000 unique keys`, count và tổng tiền khớp; nguồn chưa cung cấp expected manifest và cả hai đọc cùng một raw storage có thể thiếu partition.

**Yêu cầu:** Kết luận parity và completeness thế nào?

**Đáp án H:** Có thể có **parity PASS trên tập input đã quan sát** nếu key/value checks thật sự đạt và contract cùng scope. Nhưng **source completeness là UNKNOWN**, vì cả hai có thể cùng bỏ sót dữ liệu. Không suy `100000/100000=100%` từ observed/observed; kiểm heartbeat/expected partition/manifest hoặc nguồn có thẩm quyền trước khi cho consumer nhạy cảm dùng.

### 23.9. Bài tập I — Khác semantic contract

Stream tính `amount_minor=gross`, batch tính `amount_minor=net`. Cả hai đều có 5.000 keys của cùng kỳ; tổng khác 10%.

**Yêu cầu:** Có nên báo logic parity FAIL hay NOT_COMPARABLE trước? Muốn so cần làm gì?

**Đáp án I:** **NOT_COMPARABLE_CONTRACT** trước vì cùng tên field nhưng khác nghĩa. Cần semantic version và adapter chính xác để đưa cả hai về **cùng net hoặc cùng gross**, có dữ liệu tax/discount/refund, effective dates và approval. Sau đó mới đối soát theo key; không đoán rằng chia 1,1 luôn đúng.

### 23.10. Bài tập J — Quyết định theo consumer

Sau khi sửa E09 sai kỳ và E05 sai amount, stream vẫn thiếu E08 vì quá hạn. Finance cần 100% source keys trước quyết toán; Ops chỉ đếm trend, được phép công bố số liệu tạm có owner/expiry.

**Yêu cầu:** Quyết định cho hai consumer?

**Đáp án J:** Finance **NOT_READY** cho đến khi restatement/source completeness và các hard gates đạt. Ops **có thể READY_WITH_LIMITATIONS** nếu policy cho phép missing late event, không có lỗi khác, có **banner 1 event thiếu, scope/as-of, owner, expiry, refresh plan** và không dùng dữ liệu tạm cho settlement. Nếu Ops vẫn dùng wrong-window event hoặc amount sai ở metric cần thiết, phải BLOCK thay vì miễn trừ.

### 23.11. Bài tập K — Đề xuất kế hoạch kiểm thử hồi quy

Đội ngũ sửa stream windowing và muốn bảo đảm không tái diễn lỗi.

**Yêu cầu:** Đề xuất ít nhất mười test cases cho stream-batch reconciliation.

**Đáp án K tham khảo:**

1. Event đúng `window_end` thuộc window kế tiếp.
2. Late event **trong grace** cập nhật revision đúng.
3. Too-late event nằm trong durable side output với watermark audit.
4. Batch/stream cùng count nhưng **một missing và một extra key** vẫn FAIL.
5. Amount sai một khóa nhưng sum tổng bằng vì lỗi khác bù trừ vẫn FAIL.
6. Cùng event ID/hash retry không nhân publication.
7. Cùng event ID khác hash → BLOCK_IDENTITY_CONFLICT.
8. CDC v12 đến trước v11 không bị stale overwrite.
9. Một consumer nhận cả replacement revisions nhưng không cộng dồn hai totals.
10. Manifest/source partition thiếu → UNKNOWN_COVERAGE.
11. Khác semantic/grain/currency → NOT_COMPARABLE, không tính parity giả.
12. Source event tới sau final chỉ vào restatement có approval.
13. Hai publication có source cutoff/offset bounds khác nhau → ghi rõ input-gap, không gọi same-cutoff parity.
14. Source snapshot thay đổi giữa check và commit → chặn TOCTOU bằng transaction/version.
15. Một publication có event W1 trong W0 → BLOCK_OUT_OF_WINDOW.
16. Consumer nhận version mới và bản cũ được supersede/audit đúng.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Chỉ so `COUNT(*)` | Missing và extra key triệt tiêu | FULL OUTER JOIN / EXCEPT hai chiều |
| Chỉ so `SUM(amount)` | Sai số tăng giảm triệt tiêu | So value theo key/currency |
| Coi batch luôn đúng | Cả hai có thể cùng sai hoặc batch dùng sai snapshot | Source manifest/truth độc lập |
| So stream provisional với batch final rồi báo bug | False alarm vì chưa đủ late events | Comparison maturity/finality |
| Coi stream final nghĩa là source complete | Event too late vẫn có thể thiếu | Manifest và side-output reconciliation |
| Dùng ingestion time chia event-time window | Giao dịch rơi vào kỳ khác | Window theo event time đúng hợp đồng |
| Fold mọi stream revisions bằng SUM | Kết quả bị nhân | Replacement/upsert hoặc delta/retraction |
| So CDC event count với current entity count | Sai grain | Normalize về source state/lineage |
| Dùng offset khác partitions làm version entity | Stale state overwrite | Source version/CDC sequence |
| So tiền nhiều currency bằng SUM chung | Tổng vô nghĩa | Group by currency/units |
| `NULL→0` để metric khớp | Che missing evidence | UNKNOWN và validity gate |
| Dùng cùng raw data làm bằng chứng accuracy | Parity PASS nhưng cùng sai | Independent truth |
| Chỉ kiểm accepted↔published | Che late side output/missing source | Manifest→raw→decisions→output |
| Lấy published latest tùy tiện | Trộn revisions | Pin publication IDs và versions |
| Replay bằng cách copy batch output | Parity giả, không sửa logic stream | Independent rebuild + test |
| Ghi đè final snapshot cũ | Mất audit/consumer history | Supersede/restate với approval |
| Không đo comparison coverage | Số lần FAIL giảm khi job không chạy | Expected comparisons/UNKNOWN denominator |
| Bỏ lỗi sai window vì “ít dòng” | Sai kỳ và rủi ro tiền | Hard business gate |
| Không xét consumer deadline | Parity PASS nhưng công bố quá muộn | Readiness SLA riêng |
| Không kiểm quyền/tenant | So đúng dữ liệu nhưng sử dụng trái phép | Access/purpose gate |

## 25. Ghi nhớ

**Đối soát giữa kết quả luồng và kết quả xử lý theo lô** không phải phép trừ hai tổng cuối kỳ. Trước tiên phải **đóng băng hai publication versions**, xác định **source snapshot/offset bounds, event-time window, grain, semantic/rule/reference versions và finality**; sau đó kiểm **manifest→raw**, phân loại **accepted/late side output/quarantine**, so **tập khóa hai chiều**, so **giá trị theo cùng key/currency** và cuối cùng mới so aggregate, deadline và quyền consumer. Với ví dụ **8-vs-8**, stream vẫn sai vì **thiếu E08, thừa E09 và sai amount E05**; chênh tổng +35.000 chỉ là kết quả của ba lỗi có nguyên nhân khác nhau. Phân biệt **expected late gap** với **wrong-window/value bugs**, không tự coi batch là ground truth, không để revision bị cộng lặp hoặc stale CDC ghi đè state mới. Chỉ công bố khi có **bằng chứng đủ, hard gates đạt, phiên bản đã đối soát, owner/phê duyệt phù hợp và khả năng replay/restatement có audit**.
