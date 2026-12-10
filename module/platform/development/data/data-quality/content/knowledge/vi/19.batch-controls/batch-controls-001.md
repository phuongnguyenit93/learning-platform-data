# Đặt điểm kiểm tra tại tiếp nhận, vùng tạm và đầu ra dữ liệu

Một pipeline nạp **10.000 sự kiện đơn hàng** từ nguồn vào bảng phân tích. Job kết thúc thành công và bảng đích có **9.950 dòng**. Vậy chất lượng lô dữ liệu đã đạt chưa? Không thể kết luận từ trạng thái job hoặc riêng số dòng đầu ra. Có thể **20 sự kiện chưa đến từ nguồn**, **30 sự kiện đã đến nhưng bị cách ly vì lỗi**, hoặc có sự cố ghi bảng đích. Ba trường hợp cần **điểm kiểm tra (*checkpoint*) khác nhau**, bằng chứng khác nhau và cách khắc phục khác nhau.

Bài **“Đặt điểm kiểm tra tại tiếp nhận, vùng tạm và đầu ra dữ liệu”** thuộc chương **Kiểm soát theo lô**, mô-đun **DATA_QUALITY**. Mô-đun giúp đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành data profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng bằng **SQL/Java**. Bài này thiết kế kiểm tra theo ba ranh giới chính: **tiếp nhận → vùng tạm/kiểm tra → đầu ra công bố**.

> **Nguyên tắc:** Một checkpoint chỉ xác nhận **điều kiện của ranh giới đó**. `raw → staging` khớp không chứng minh `source → raw` đầy đủ; `accepted → published` khớp không chứng minh các bản ghi bị quarantine là hợp lệ; số lượng hai bảng bằng nhau không chứng minh **cùng tập khóa và cùng giá trị**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **checkpoint tiếp nhận**, **checkpoint vùng tạm** và **checkpoint đầu ra** theo nhiệm vụ, phạm vi và thời điểm.
2. Xác định **grain, khóa sự kiện, manifest, cửa sổ thời gian, watermark và bằng chứng kỳ đã chốt** trước khi kiểm tra.
3. Đo **expected/observed coverage**, retries, duplicate attempts, conflicting payload và tính duy nhất của event.
4. Phân loại **ACCEPTED/QUARANTINED**, kiểm soát lỗi validity, completeness, uniqueness, tham chiếu và đếm đủ kết quả đánh giá.
5. Đối soát **tập khóa, số dòng và giá trị** giữa accepted và published mà không làm mất hoặc nhân đôi giao dịch.
6. Thiết kế trạng thái **PASS/WARN/BLOCK/UNKNOWN** và **READY_WITH_LIMITATIONS** theo rủi ro consumer.
7. Dùng SQL PostgreSQL để xây bảng kiểm soát và tính metric cho ba checkpoint.
8. Dùng Java 17+ để tổng hợp kết quả kiểm tra, không tự đổi giá trị thiếu thành PASS.
9. Thiết kế **gating, trạng thái lô, idempotency, audit, replay và restatement** an toàn.
10. Tính toán và giải thích các tình huống kiểm tra lô bằng bài tập có đáp án.

## 2. Vì sao phải đặt checkpoint ở nhiều ranh giới?

Một kiến trúc minh họa:

```text
                 SOURCE SYSTEM
            expected batch manifest
                       │
                       ▼
         ┌─────────────────────────┐
         │ CP1 — TIẾP NHẬN         │
         │ event IDs, coverage,     │
         │ duplicate deliveries,   │
         │ schema, watermark        │
         └────────────┬────────────┘
                      │
                      ▼
             RAW — BẤT BIẾN
                      │
                      ▼
         ┌─────────────────────────┐
         │ CP2 — VÙNG TẠM          │
         │ parsing, rules, keys,    │
         │ reference, accepted vs   │
         │ quarantine, coverage     │
         └────────────┬────────────┘
                      │
                ┌─────┴────────┐
                ▼              ▼
             ACCEPTED       QUARANTINE
                │              │
                ▼              └─► repair/replay có version
         ┌─────────────────────────┐
         │ CP3 — ĐẦU RA            │
         │ accepted↔published keys │
         │ count/amount, freshness,│
         │ consumer readiness      │
         └────────────┬────────────┘
                      │
                      ▼
           PUBLISHED SNAPSHOT
          dashboard / finance / ML
```

| Checkpoint | Chứng minh điều gì? | Không tự chứng minh điều gì? |
|---|---|---|
| **CP1 — Tiếp nhận** | Sự kiện từ source có được nhận, định danh và ghi bền đúng hợp đồng? | Dữ liệu có đúng nghiệp vụ hoặc được xuất bản không |
| **CP2 — Vùng tạm** | Mọi raw event có được đánh giá, phân loại và giữ reason đầy đủ? | Raw đã bao phủ toàn bộ nguồn hoặc fact đầu ra đã khớp không |
| **CP3 — Đầu ra** | Published có cùng tập accepted cần công bố, đúng giá trị và deadline? | Nguồn đầy đủ, phần quarantine đã được khắc phục hoặc consumer nào cũng được dùng |

Phải **ghi nhận độc lập kết quả mỗi checkpoint**, sau đó tổng hợp thành **quyết định phát hành**. Không chuyển một `PASS` ở CP3 thành `PASS` của toàn pipeline.

## 3. Hợp đồng lô: không có mẫu số thì không có độ đầy đủ

Một batch contract cần tối thiểu:

```text
batch_id                 = orders-web-2026-12-09-v1
dataset_id               = order_fact
tenant_id                = T1
source_system            = WEB
event_grain              = (tenant, source, event_id)
business_grain           = (tenant, order_id)  [ví dụ 1 event/order]
window                   = [2026-12-09T00:00Z, 2026-12-10T00:00Z)
manifest_expected_events = 10000 (unique event IDs)
manifest_version         = manifest-v1
source_watermark         = end_of_window + allowed_lateness
schema_version           = order-event-v4
rules_version            = order-rules-v7
reference_version        = mappings-v3
as_of                    = 2026-12-10T08:00Z
source_snapshot_id       = raw-snapshot-D-v1
consumer_policy_version  = varies by consumer
```

### 3.1. Chọn đúng mức hạt

**Event-level grain** trong ví dụ là một dòng cho mỗi `(batch_id,event_id)` sau khi đã áp namespace nguồn. `delivery_id` là định danh **lần giao thông điệp**, có thể khác khi broker retry cùng event.

Một `order_id` trong thực tế có thể phát sinh `CREATE`, `UPDATE`, `CANCEL`. Nếu vậy, **nhiều event cho một order là hợp lệ**, nhưng bảng `order_fact` thường chỉ có **một trạng thái hiện hành** trên order. Khi đó:

- Không yêu cầu `COUNT(raw_events)=COUNT(order_fact)`.
- Phải có hợp đồng event→order với thứ tự CDC, version và cancellation.
- Đối soát bằng **tập event đã áp dụng, bảng lineage, kết quả trạng thái và tổng tiền có cùng ngữ nghĩa**.

Các SQL ví dụ sau cố ý dùng **mỗi event tương ứng một dòng fact** để thấy rõ ba checkpoint. Không bê điều kiện 1:1 vào hệ thống có aggregation hoặc CDC nhiều sự kiện.

### 3.2. Chốt kỳ không có nghĩa nhận đủ

`manifest_closed=TRUE` có nghĩa nguồn đã xác nhận phạm vi kỳ và số expected theo hợp đồng. Nếu nguồn báo 10.000 event mà raw chỉ có 9.980 event unique, vẫn **thiếu 20**. Ngược lại, một window đang mở có 9.980 event không thể khẳng định **sẽ** thiếu đúng 20 nếu manifest expected chưa chốt đáng tin.

Cần phân biệt:

- **Event time:** sự kiện xảy ra trong kỳ nghiệp vụ nào.
- **Ingestion time:** sự kiện tới hệ thống lúc nào.
- **Window end/cutoff:** ranh giới xác định tập sự kiện.
- **Watermark:** mức tiến độ của nguồn và mức late data được chấp nhận.
- **Finalization:** chứng cứ đã chốt (manifest, checkpoint nguồn, đối soát).
- **Evaluation `as_of`:** thời điểm cụ thể mà số liệu kiểm tra được tính.

**Đừng dùng số đếm raw làm cả tử số lẫn mẫu số** để tự nhận coverage 100%.

## 4. Ví dụ xuyên suốt: 10.000 expected, 9.950 published

Nguồn WEB gửi dữ liệu cho batch D với các số kiểm chứng:

| Chỉ số | Giá trị | Diễn giải |
|---|---:|---|
| `expected_unique_events` | 10.000 | Được nguồn xác nhận theo manifest |
| `received_delivery_attempts` | 10.020 | Tổng số lần giao, gồm retry |
| `received_unique_events` | 9.980 | Sự kiện raw duy nhất theo event key |
| `retry_delivery_attempts` | 40 | `10020−9980` lần giao trùng đã nhận diện |
| `conflicting_event_payloads` | 0 | Không có cùng event ID với hash payload khác |
| `stage_accepted_events` | 9.950 | Đã qua quy tắc, có output hợp lệ |
| `stage_quarantined_events` | 30 | Có raw và reason code, chưa được công bố |
| `published_fact_events` | 9.950 | Đã ghi fact một lần theo event key |
| `accepted_without_fact` | 0 | Không mất accepted event ở publication |
| `fact_without_accepted` | 0 | Không có fact ngoài tập accepted |
| `value_mismatch_keys` | 0 | Amount/currency của cùng key khớp |
| `p95_publication_latency` | 8 phút | Thời lượng đã đo trên tập event phù hợp |

Các phép tính:

\[
\text{Receipt coverage}=\frac{9980}{10000}=99.8\%
\]

\[
\text{Stage decision coverage}=\frac{9950+30}{9980}=100\%
\]

\[
\text{Accepted share of raw}=\frac{9950}{9980}\approx99.6994\%
\]

\[
\text{Quarantine share of raw}=\frac{30}{9980}\approx0.3006\%
\]

\[
\text{Published share of expected}=\frac{9950}{10000}=99.5\%
\]

Như vậy có **20 event chưa tới raw** và **30 event đã tới nhưng bị quarantine**. Nếu hợp đồng 1:1 và tất cả accepted được publish, tổng chênh giữa expected và published là **50**:

```text
10000 expected
  - 20 missing at receipt
  - 30 quarantined after validation
= 9950 published
```

**Không gọi 50 dòng này là “50 lỗi cùng loại”.** Hai mươi dòng thiếu có thể do source/ingestion; ba mươi dòng quarantine có **raw và reason cụ thể**. Retry 40 lần cũng không phải 40 event trùng nghiệp vụ, vì đã được deduplicate theo event ID và payload. Nếu có hai delivery cùng event ID nhưng **payload khác nhau**, đó là xung đột cần chặn, không phải retry an toàn.

### 4.1. Phân biệt checkpoint PASS và readiness

Với các số trên:

- CP1 phát hiện **source coverage 99,8%**, có thể `WARN` hoặc `BLOCK` tùy consumer và nguồn.
- CP2 có thể `PASS_PARTITION`: mọi 9.980 raw event được quyết định đúng một lần; vẫn có **30 quarantine** phải được quản lý.
- CP3 có thể `PASS_RECONCILIATION`: mọi 9.950 accepted event hiện diện ở fact với giá trị đúng; nhưng **không khẳng định** 10.000 event nguồn đã có đủ.
- Chính sách **Finance** yêu cầu 100% source coverage, 0 quarantine, p95≤5 phút → **NOT_READY**.
- Chính sách **Ops dashboard** cho phép tối thiểu 99,5% raw/published coverage, quarantine tối đa 0,5%, p95≤15 phút, chỉ lỗi không nghiêm trọng, có disclosure/owner/expiry → có thể **READY_WITH_LIMITATIONS**.

Hai consumer có **quyền sử dụng khác nhau**, không phải hai định nghĩa “dữ liệu đúng/sai” tùy ý.

## 5. Checkpoint 1 — Tiếp nhận: nguồn có đến đủ và duy nhất không?

CP1 chạy khi nhận file, message batch, micro-batch hoặc partition. Kiểm tra theo thứ tự:

1. **Nhận diện đúng batch**: batch ID, tenant, source, cửa sổ và schema version.
2. **Manifest có thẩm quyền**: số event duy nhất kỳ vọng, checksum hoặc expected key list, nguồn, ngày chốt và chữ ký/approval.
3. **Độ toàn vẹn file/message**: checksum, encoding, compression, kích thước, parse và record framing.
4. **Idempotent deliveries**: nhiều lần giao cùng event ID và cùng payload không sinh raw event thứ hai.
5. **Conflicting payloads**: cùng event ID nhưng hash khác → block hoặc điều tra, không `DISTINCT ON` tùy tiện.
6. **Timestamp/watermark**: đúng kỳ, không nhầm timezone, late arrival và finalization.
7. **Phạm vi và phân quyền**: source/tenant có được nhận và lưu loại dữ liệu này không?
8. **Raw immutability**: lưu input nguyên gốc, metadata nhận và lineage để replay.
9. **Tính đầy đủ nguồn**: observed unique vs expected, missing partitions/keys và sự kiện `expected=0` hợp lệ có chứng cứ riêng.

### 5.1. Mẫu số của receipt coverage

\[
R_{\mathrm{receipt}}
=\frac{\text{observed unique source keys}}
       {\text{manifest expected unique source keys}}
\]

Chỉ tính khi `expected>0` và đã chứng thực hợp đồng. Nếu `observed>expected`, không cho tỷ lệ >100% rồi kết luận “quá đầy đủ”: đây là **OVER_DELIVERY / SCOPE_MISMATCH** cần điều tra.

Nếu không có manifest, trạng thái là **UNKNOWN_EXPECTED**, không phải `observed/observed=100%`.

### 5.2. Trường hợp kỳ không có sự kiện

Batch không có giao dịch có thể **hợp lệ** nếu nguồn xác nhận **expected=0**, watermark chốt và chính sách cho phép kỳ rỗng. Khi đó tỷ lệ `0/0` không xác định; trả `EMPTY_VALID` hoặc `NOT_APPLICABLE` có evidence, thay vì mặc định coverage=100% hoặc thất bại.

Nếu dataset **đáng lẽ phải có heartbeat** nhưng không thấy bất kỳ event nào, sự im lặng cần được kiểm tra bằng **expected slots/heartbeat contract**, không dùng “không có dữ liệu” làm bằng chứng “mọi thứ đều đạt”.

### 5.3. Retry trùng và trùng nghiệp vụ khác nhau

```text
Delivery-001: event E17, hash H1
Delivery-002: event E17, hash H1  ← retry idempotent
Delivery-003: event E17, hash H2  ← payload conflict

Event E18: order O5 (UPDATE)
Event E19: order O5 (CANCEL)     ← có thể là hai event hợp lệ
```

Không lấy `COUNT(DISTINCT order_id)` làm số event khi CDC cho phép nhiều sự kiện mỗi order. **Nguồn trùng event ID với payload khác** cần kiểm tra sequence/version hoặc lỗi collision; không tự chọn “bản mới nhất” nếu hợp đồng chưa cho phép.

## 6. Checkpoint 2 — Vùng tạm: mọi raw event đã được xử lý có giải thích?

Ở checkpoint vùng tạm, mục tiêu là **đánh giá từng raw event**, không làm mất dữ liệu bị từ chối.

### 6.1. Các nhóm quy tắc

| Chiều DQ | Rule minh họa ở staging | Kết quả khi vi phạm |
|---|---|---|
| Completeness | `order_id`, `event_at`, currency, amount bắt buộc | QUARANTINE hoặc yêu cầu nguồn sửa |
| Validity | `amount_minor≥0` với loại đơn phù hợp; mã giao hàng thuộc danh mục | QUARANTINE, reason có version |
| Accuracy | Đối chiếu order/amount với nguồn có thẩm quyền hoặc mẫu xác minh | REVIEW/QUARANTINE tùy mức tin cậy |
| Consistency | Currency/amount/status khớp các bảng tham chiếu cùng thời điểm | BLOCK/QUARANTINE khi mâu thuẫn |
| Uniqueness | Một quyết định cho mỗi event key; business key đúng grain | Không sinh dòng trùng |
| Timeliness | Stage xử lý trước deadline, không dùng reference chưa có hiệu lực | WARN/BLOCK theo SLA |

### 6.2. Tách ACCEPTED và QUARANTINED

Mỗi raw event trong snapshot đã chốt có đúng **một** current decision:

\[
|\text{RAW}|=|\text{ACCEPTED}|+|\text{QUARANTINED}|
\]

Đẳng thức chỉ đủ mạnh khi kiểm tra **cả tập khóa**, vì count bằng nhau vẫn có thể có raw key bị mất và một key ngoài raw bị đưa vào bảng decision. Phải đo:

- `raw_without_stage` = số raw event không có decision.
- `stage_without_raw` = decision không có input raw.
- `multiple_decisions_per_event` = event có nhiều trạng thái hiện hành (phải bằng 0).
- `rule_version_mismatch` và `reference_version_mismatch`.
- `quarantine_missing_reason` hoặc thiếu owner/expiry.
- `accepted_invalid_key`, `duplicate_business_keys` theo grain fact.

### 6.3. Quarantine là dữ liệu cần quản lý, không phải dữ liệu bị xóa

Mỗi bản ghi cách ly cần:

```text
batch_id, tenant_id, source_system, event_id
source_snapshot_id, raw_payload_hash
rule_version, reference_version
decision=QUARANTINED
reason_codes (có thể nhiều)
observed_values, evidence_ref
quarantine_created_at, owner, severity
repair_plan_id, retry_count, next_action_at
```

Không loại bản ghi lỗi khỏi tất cả báo cáo rồi gọi `accepted_quality=100%` là đủ. Tỷ lệ accepted chỉ nói về **tập đã được nhận**, không nói **bản ghi nguồn còn thiếu**. Tỷ lệ quarantine cần theo **reason, severity, source và tuổi tồn đọng**.

### 6.4. Rule và reference phải có hiệu lực đúng thời điểm

Nếu danh mục mã `PICK_UP` được bổ sung từ ngày 10/12, không tự áp cho event ngày 01/12 chỉ vì batch xử lý vào ngày 11/12. Dùng **event time hoặc business-effective time** theo hợp đồng, lưu rule/reference version và hiệu lực. Khi thay đổi rule, replay có version và thử lại bản ghi có nguyên nhân liên quan; không tự ghi đè trạng thái cũ.

Một **reference JOIN** trả hai hàng cho một event có thể nhân số accepted. Trước quyết định nên đếm số mapping hợp lệ:

- `0`: chưa có mapping → `UNKNOWN_REFERENCE`.
- `1`: có thể đánh giá.
- `>1`: `AMBIGUOUS_REFERENCE`, chặn hoặc quarantine.
  
Không dùng `LIMIT 1` để che dữ liệu tham chiếu chồng lấn.

## 7. Checkpoint 3 — Đầu ra: published có đúng những gì được phép công bố?

Output checkpoint xảy ra **trước hoặc trong giao dịch công bố** và cần kiểm tra lại sau khi đã commit.

### 7.1. Ba lớp đối soát

1. **Key set reconciliation**: event IDs từ accepted cần publish phải xuất hiện trong fact, và fact không có event chưa accepted.
2. **Value reconciliation**: amount, currency, tenant, order_id, event version và các trường business quan trọng phải khớp **theo cùng khóa**.
3. **Aggregate reconciliation**: tổng amount, số order, doanh thu, phân vùng và các group totals phải hợp đồng cho phép so sánh.

Đếm hoặc tổng tiền bằng nhau **không đủ**. Ví dụ accepted có hai đơn `A=1.000.000`, `B=100.000`; fact có `A=100.000`, `B=1.000.000`. Tổng vẫn **1.100.000**, nhưng cả hai đơn bị ghi sai. Phải kiểm tra giá trị theo **event/business key**.

### 7.2. Độ mới, trễ và consumer readiness

- `publication_latency`: thời gian từ mốc nguồn có ý nghĩa đến lúc consumer đọc được.
- `batch_deadline`: hạn phát hành tuyệt đối, ví dụ trước 09:00.
- `data_age`: dữ liệu mới nhất cũ bao lâu tại thời điểm consumer dùng.
- `source_coverage`: đã đến đủ nguồn chưa, độc lập với việc fact khớp accepted.
- `quarantine_impact`: bao nhiêu dòng/tiền/đối tượng chưa thể publish.

Một `p95 latency` tốt **không chứng minh** mọi batch đạt deadline; nếu một đợt công bố quyết toán đến trễ, cần hard deadline riêng. Không lấy trung bình `p95` của nhiều batch rồi gọi là p95 toàn pipeline.

### 7.3. Snapshot và quyền phát hành

Ngay cả khi facts được đối soát đúng, xuất bản cần:

- Schema/API contract đúng version consumer.
- Quyền truy cập và giới hạn tenant/purpose được phê duyệt.
- Publication snapshot/version có thể tái lập, không ghi đè dữ liệu cũ không audit.
- Upsert theo khóa đúng grain, outbox/transaction để tránh phát hai lần dưới retry.
- Chỉ đánh dấu **PUBLISHED** khi transaction hoàn tất và evidence tồn tại.
- Consumer nhận metadata `READY`/`PROVISIONAL` cùng limitation hoặc expiry nếu có.

Nếu fact là kết quả **tổng hợp nhiều event**, không áp key-set equality event↔fact; phải có ledger/lineage và quy tắc aggregate có thể đối soát.

## 8. Ba checkpoint phải nối được bằng cùng một run và snapshot

Một danh tính đánh giá nên có:

```text
batch_id, dataset_id
tenant_id, source_system, business_window
source_snapshot_id, manifest_id
as_of, evaluation_run_id
schema_version, rule_version, reference_version
consumer_use_case, policy_version
checkpoint_name, checkpoint_status
reason_codes, evidence_refs
assessed_at, decision_valid_until
```

Với mỗi batch, không lấy CP1 của snapshot v1, CP2 của v2 và CP3 của v3 rồi kết luận cả chuỗi đạt. Nếu một checkpoint chạy sau backfill, cần **đánh giá lại các checkpoint phụ thuộc** với snapshot mới hoặc chứng minh tính tương thích theo contract.

### 8.1. Đồ thị phụ thuộc kiểm tra

```text
Source manifest finalized
       │
       ▼
CP1 identity + dedup + receipt counts
       │
       ▼
Frozen raw unique snapshot
       │
       ▼
CP2 rule/ref validation + accepted/quarantine
       │
       ▼
Frozen accepted input
       │
       ▼
CP3 fact key/value reconciliation + publication gate
       │
       ▼
Consumer-use-case readiness
```

**Pipeline job state** (`SUCCESS`, `FAILED`) khác **data quality state** (`PASS`, `WARN`, `BLOCK`, `UNKNOWN`). Job có thể thành công nhưng dữ liệu thiếu, hoặc job retry đã được phục hồi mà checkpoint cũ cần được supersede.

## 9. PASS, WARN, BLOCK và UNKNOWN: trạng thái theo bằng chứng

| Status | Khi nào? | Tác động |
|---|---|---|
| **PASS** | Đủ bằng chứng, mọi hard gate của checkpoint đạt | Cho phép checkpoint tiếp theo |
| **WARN** | Có khác biệt được policy chấp nhận, chưa ảnh hưởng gate cứng | Tiếp tục có điều kiện, gắn evidence và theo dõi |
| **BLOCK** | Đã xác minh vi phạm bắt buộc: xung đột event, mất key, sai tiền, sai quyền | Dừng publication/khắc phục theo runbook |
| **UNKNOWN** | Thiếu manifest, số đo, snapshot finalization, hash hoặc kiểm tra chưa chạy | Không tự coi PASS; thu thập bằng chứng |

### 9.1. Một gate có thể vừa có hard failure vừa missing evidence

Ví dụ:

```text
duplicate_business_key_excess = 3  (KNOWN FAILURE)
manifest_verified             = NULL (UNKNOWN)
```

Cần lưu **cả hai lý do**. Quyết định cuối **BLOCK** vì vi phạm đã biết, nhưng dashboard vẫn hiển thị vấn đề thiếu manifest để tránh điều tra thiếu. Ngược lại, nếu không có lỗi đã biết mà CP1 chưa có manifest, trạng thái **UNKNOWN**, không phải PASS hoặc BLOCK do “0 dòng lỗi”.

### 9.2. Thứ tự ưu tiên và giới hạn tự động

Một thứ tự an toàn:

```text
KNOWN HARD FAILURE       → BLOCK / NOT_READY
NO HARD FAILURE + UNKNOWN→ UNKNOWN / NOT_MEASURABLE
PASS MINIMUM + LIMITATION→ WARN / READY_WITH_LIMITATIONS
ALL REQUIRED GATES PASS  → PASS / READY
```

**Không chuyển WARN của một checkpoint sang READY cho mọi consumer.** Finance có thể buộc source coverage 100%, trong khi Ops được phép dùng số liệu sơ bộ với coverage 99,5% và disclosure rõ.

## 10. Ngưỡng phải gắn consumer và mức tác động

Chính sách minh họa cho batch ở mục 4:

| Điều kiện | Finance settlement | Operations dashboard |
|---|---|---|
| Receipt coverage | 100% | ≥99,5% |
| Published/expected coverage | 100% | ≥99,5% |
| Quarantine share/raw | 0% | ≤0,5% nếu chỉ lỗi không nghiêm trọng |
| Duplicate delivery attempts | Cho phép nếu cùng event+payload, dedup đúng | Tương tự |
| Conflicting event payload | **0**, hard BLOCK | **0**, hard BLOCK |
| Accepted↔fact key/value mismatch | **0**, hard BLOCK | **0**, hard BLOCK |
| Business key/permission critical violation | **0**, hard BLOCK | **0**, hard BLOCK |
| p95 publication latency | ≤5 phút | ≤15 phút |
| Cho phép số liệu một phần | Không | Có **owner, banner, expiry, repair plan** |

Với dữ liệu ví dụ: Finance **NOT_READY** vì thiếu nguồn, quarantine và trễ 8 phút so với ngưỡng 5; Ops **có thể READY_WITH_LIMITATIONS** vì chênh lệch được policy cho phép, **chỉ khi 30 quarantine không chứa lỗi bắt buộc phải chặn** và các điều kiện công bố tạm đã được thực hiện.

**Ngưỡng 99,5%, 0,5% và 5/15 phút chỉ là số dạy học.** Trong sản xuất phải xét nghĩa vụ pháp lý, rủi ro tiền, nhóm khách hàng/tenant, tác động của từng dòng và deadline thực tế. Không tối ưu điểm trung bình bằng cách nới policy sau khi thấy kết quả.

## 11. PostgreSQL: mô hình dữ liệu kiểm tra ba checkpoint

Các ví dụ dùng **PostgreSQL 15+**. Để minh họa kỹ thuật, giả định **một raw event đã chuẩn hóa tương ứng một dòng accepted hoặc quarantine; một accepted event tương ứng một dòng fact**. Khi dữ liệu có CDC nhiều event/order, cần thiết kế grain và reconciliation khác.

### 11.1. Manifest và các lần giao

```sql
CREATE TABLE dq_batch_manifest (
    batch_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    source_watermark TIMESTAMPTZ,
    schema_version TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    manifest_ref TEXT NOT NULL,
    CHECK (expected_unique_events >= 0),
    CHECK (window_end > window_start),
    CHECK (BTRIM(manifest_ref) <> '')
);

CREATE TABLE dq_ingest_delivery (
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    delivery_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    raw_payload JSONB NOT NULL,
    PRIMARY KEY (batch_id, delivery_id),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(payload_hash) <> '')
);
```

Ở tầng giao, **`delivery_id` duy nhất** theo batch nhưng có thể có nhiều delivery cho `event_id`. Để tính tập raw event duy nhất, phải **chắc chắn cùng event ID có cùng payload** hoặc có cơ chế source version đã phê duyệt. Nếu có xung đột hash, **không lấy ngẫu nhiên một lần giao**.

### 11.2. Quyết định vùng tạm

```sql
CREATE TABLE dq_stage_decision (
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    order_id TEXT,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    decision_status TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    amount_minor NUMERIC(24,0),
    currency_code TEXT,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id, event_id),
    CHECK (decision_status IN ('ACCEPTED','QUARANTINED')),
    CHECK (
        decision_status <> 'ACCEPTED'
        OR (
            order_id IS NOT NULL
            AND amount_minor IS NOT NULL
            AND currency_code IS NOT NULL
            AND reason_code = 'OK'
        )
    )
);
```

Với decision `QUARANTINED`, raw payload và đầy đủ reason có thể nằm trong bảng audit/violation riêng. Một `reason_code` chính chỉ giúp ví dụ ngắn; production cần nhiều reason, severity, owner, policy version và trạng thái khắc phục. `PRIMARY KEY (batch_id,event_id)` ngăn một event có hai quyết định **hiện hành** trong batch, nhưng cần **append-only attempt history** để giữ các kết quả từ lần kiểm tra cũ khi replay.

### 11.3. Đầu ra công bố

```sql
CREATE TABLE dq_published_order_fact (
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    amount_minor NUMERIC(24,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_version TEXT NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,event_id)
);
```

**Cần bổ sung khi sản xuất:** khóa global event/order đúng namespace giữa nhiều batch, version lịch sử công bố, access controls, lineage source→fact và audit. PK theo batch không tự ngăn **cùng event** xuất hiện lại trong một batch khác; điều đó thuộc quy tắc idempotency toàn pipeline.

### 11.4. Policy theo consumer

```sql
CREATE TABLE dq_batch_consumer_policy (
    dataset_id TEXT NOT NULL,
    use_case TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    min_receipt_coverage NUMERIC(8,6) NOT NULL,
    min_published_coverage NUMERIC(8,6) NOT NULL,
    max_quarantine_share NUMERIC(8,6) NOT NULL,
    max_p95_latency_ms BIGINT NOT NULL,
    allow_provisional BOOLEAN NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (dataset_id,use_case,policy_version),
    CHECK (min_receipt_coverage > 0
           AND min_receipt_coverage <= 1),
    CHECK (min_published_coverage > 0
           AND min_published_coverage <= 1),
    CHECK (max_quarantine_share BETWEEN 0 AND 1),
    CHECK (max_p95_latency_ms >= 0)
);

INSERT INTO dq_batch_consumer_policy (
    dataset_id, use_case, policy_version,
    min_receipt_coverage, min_published_coverage,
    max_quarantine_share, max_p95_latency_ms,
    allow_provisional, approved_by, approved_at
)
VALUES
('order_fact','FINANCE_SETTLEMENT','finance-v1',
 1.000000,1.000000,0.000000,300000,FALSE,
 'finance-owner','2026-12-01T00:00:00Z'),
('order_fact','OPS_DASHBOARD','ops-v1',
 0.995000,0.995000,0.005000,900000,TRUE,
 'ops-owner','2026-12-01T00:00:00Z');
```

Policy cần có **scope/tenant, effective period, owner/approval, hard rules và phiên bản bất biến**. Không sửa đè policy v1 sau khi quyết định đã được công bố; khi đổi ngưỡng, tạo v2 và shadow compare trên cùng snapshot.

## 12. SQL checkpoint 1: đếm retry, unique events và conflict

`$1` là `batch_id`. Truy vấn giữ một hàng trên mỗi event và phân biệt **delivery lặp** với **payload mâu thuẫn**.

```sql
WITH per_event AS (
    SELECT
        batch_id,
        event_id,
        COUNT(*)::BIGINT AS deliveries,
        COUNT(DISTINCT payload_hash)::BIGINT
            AS payload_variants
    FROM dq_ingest_delivery
    WHERE batch_id = $1
    GROUP BY batch_id, event_id
),
counts AS (
    SELECT
        COALESCE(SUM(deliveries),0)::BIGINT
            AS delivery_attempts,
        COUNT(*)::BIGINT AS unique_events,
        COALESCE(SUM(deliveries - 1),0)::BIGINT
            AS duplicate_delivery_attempts,
        COUNT(*) FILTER (WHERE payload_variants > 1)
            AS conflicting_event_keys
    FROM per_event
)
SELECT
    m.batch_id,
    m.expected_unique_events,
    c.delivery_attempts,
    c.unique_events,
    c.duplicate_delivery_attempts,
    c.conflicting_event_keys,
    m.manifest_closed,
    m.manifest_verified,
    CASE
        WHEN m.expected_unique_events > 0
        THEN ROUND(
            c.unique_events::NUMERIC
            / m.expected_unique_events, 6
        )
        ELSE NULL
    END AS receipt_coverage,
    CASE
        WHEN m.manifest_closed IS FALSE
          OR m.manifest_verified IS FALSE
            THEN 'UNKNOWN_NOT_FINAL'
        WHEN c.conflicting_event_keys > 0
            THEN 'BLOCK_PAYLOAD_CONFLICT'
        WHEN c.unique_events > m.expected_unique_events
            THEN 'BLOCK_OVER_DELIVERY'
        WHEN m.expected_unique_events = 0
            THEN 'EMPTY_NEEDS_POLICY'
        WHEN c.unique_events < m.expected_unique_events
            THEN 'GAP_NEEDS_CONSUMER_POLICY'
        ELSE 'PASS_RECEIPT'
    END AS receipt_precheck
FROM dq_batch_manifest AS m
CROSS JOIN counts AS c
WHERE m.batch_id = $1;
```

Với ví dụ:

```text
expected_unique_events        = 10000
delivery_attempts             = 10020
unique_events                 = 9980
duplicate_delivery_attempts   = 40
conflicting_event_keys        = 0
receipt_coverage              = 0.998000
receipt_precheck              = GAP_NEEDS_CONSUMER_POLICY
```

**Quan trọng:**

- `duplicate_delivery_attempts=40` là số lần giao lặp theo event ID; có thể bình thường trong hệ thống at-least-once **nếu payload không đổi và dedup chính xác**.
- `conflicting_event_keys>0` phải được điều tra: một event ID có nhiều payload khác nhau không còn là retry an toàn.
- `COUNT(*)` trên delivery table **không phải số event nguồn duy nhất**.
- `manifest_closed=true` và `manifest_verified=true` là cổng điều kiện, nhưng phải được thiết lập từ bằng chứng nguồn thực.
- Nếu không có dòng manifest, query không trả hàng; workflow phải xem đây là `UNKNOWN_MANIFEST`, không phải PASS.
- Khi `expected=0`, tách xử lý **empty-valid** có chứng cứ; không chia cho 0.

### 12.1. Unique raw snapshot phải được chốt trước staging

Để lấy một đại diện cho mỗi event ID **sau khi đã xác nhận không có conflicting payload**, có thể dùng:

```sql
SELECT DISTINCT ON (batch_id, event_id)
    batch_id, event_id, payload_hash, raw_payload, received_at
FROM dq_ingest_delivery
WHERE batch_id = $1
ORDER BY batch_id, event_id, received_at, delivery_id;
```

Không dùng truy vấn này **thay preflight**: `DISTINCT ON` vẫn chọn một dòng ngay cả khi hai payload khác nhau, khiến lỗi bị che. Trong production, tạo raw snapshot bất biến, ghi hash/snapshot ID, dùng khóa event và version đúng để các checkpoint sau không đọc một tập đang thay đổi.

## 13. SQL checkpoint 2: kiểm tra phân vùng accepted/quarantine

Từ tập `raw_keys` duy nhất và bảng decision, xác định **raw event thiếu quyết định** và **decision không có raw**. Không chỉ so hai count.

```sql
WITH raw_keys AS (
    SELECT DISTINCT batch_id, event_id
    FROM dq_ingest_delivery
    WHERE batch_id = $1
),
stage AS (
    SELECT *
    FROM dq_stage_decision
    WHERE batch_id = $1
),
summary AS (
    SELECT
        (SELECT COUNT(*) FROM raw_keys)
            AS raw_unique,
        (SELECT COUNT(*) FROM stage)
            AS stage_decisions,
        (SELECT COUNT(*) FROM stage
         WHERE decision_status = 'ACCEPTED')
            AS accepted_count,
        (SELECT COUNT(*) FROM stage
         WHERE decision_status = 'QUARANTINED')
            AS quarantined_count,
        (SELECT COUNT(*)
         FROM raw_keys r
         LEFT JOIN stage s
           ON s.batch_id = r.batch_id
          AND s.event_id = r.event_id
         WHERE s.event_id IS NULL)
            AS raw_without_decision,
        (SELECT COUNT(*)
         FROM stage s
         LEFT JOIN raw_keys r
           ON r.batch_id = s.batch_id
          AND r.event_id = s.event_id
         WHERE r.event_id IS NULL)
            AS decision_without_raw,
        (SELECT COUNT(*) FROM stage
         WHERE decision_status = 'QUARANTINED'
           AND (reason_code IS NULL
             OR BTRIM(reason_code) = ''))
            AS quarantined_without_reason
)
SELECT
    *,
    CASE
        WHEN raw_without_decision > 0
          OR decision_without_raw > 0
          OR stage_decisions <> raw_unique
          OR quarantined_without_reason > 0
            THEN 'BLOCK_STAGE_RECONCILIATION'
        ELSE 'PASS_STAGE_PARTITION'
    END AS stage_precheck
FROM summary;
```

**Kết quả mong đợi trong ví dụ:** `raw_unique=9980`, `stage_decisions=9980`, `accepted_count=9950`, `quarantined_count=30`, cả hai key-set differences bằng 0.

Nhưng query này **chưa đủ để phát hành** nếu stage dùng rule/reference chưa được phê duyệt, amount/currency không đúng, business key trùng hoặc source input có payload conflict. Các kiểm tra đó phải bổ sung vào gate theo **rule registry và hợp đồng nghiệp vụ**, không dùng `PASS_STAGE_PARTITION` để che lỗi khác.

### 13.1. Tính tỷ lệ quarantined mà không bẫy mẫu số

```sql
SELECT
    COUNT(*) FILTER (
        WHERE decision_status = 'QUARANTINED'
    ) AS quarantined_rows,
    COUNT(*) AS evaluated_raw_events,
    ROUND(
        COUNT(*) FILTER (
            WHERE decision_status = 'QUARANTINED'
        )::NUMERIC
        / NULLIF(COUNT(*),0), 6
    ) AS quarantined_share
FROM dq_stage_decision
WHERE batch_id = $1;
```

Tỷ lệ `30/9980≈0.003006` = **0,3006%**. Nếu `evaluated_raw_events=0`, tỷ lệ là `NULL`, không tự 0%. Nếu stage còn thiếu decisions, phép chia cho `COUNT(stage)` chưa đại diện toàn bộ raw: phải **chặn so sánh** cho tới khi stage coverage đủ.

### 13.2. Kiểm tra business key khác event key

Với giả định **mỗi order chỉ có một event được chấp nhận** trong batch:

```sql
SELECT
    order_id,
    COUNT(*) AS accepted_rows
FROM dq_stage_decision
WHERE batch_id = $1
  AND decision_status = 'ACCEPTED'
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Mọi hàng trả về là **candidate duplicate business key** theo grain giả định, cần xác minh. Nếu nguồn cho phép nhiều events/order, query có thể trả nhiều dòng hợp lệ: phải thay grain hoặc chỉ kiểm tra bản latest state/version phù hợp. Không coi duplicate delivery attempts là duplicate business key.

## 14. SQL checkpoint 3: đối soát tập khóa và giá trị

Một bảng fact có đúng 9.950 dòng vẫn có thể sai vì có khóa bị tráo hoặc tiền bị nhân. Query dưới đây phát hiện cả **thiếu, thừa và không khớp giá trị theo key**.

```sql
WITH accepted AS (
    SELECT
        batch_id, event_id, order_id,
        amount_minor, currency_code
    FROM dq_stage_decision
    WHERE batch_id = $1
      AND decision_status = 'ACCEPTED'
),
fact AS (
    SELECT
        batch_id, event_id, order_id,
        amount_minor, currency_code
    FROM dq_published_order_fact
    WHERE batch_id = $1
),
diff AS (
    SELECT
        a.event_id AS accepted_event_id,
        f.event_id AS fact_event_id,
        CASE
            WHEN a.event_id IS NULL
                THEN 'FACT_WITHOUT_ACCEPTED'
            WHEN f.event_id IS NULL
                THEN 'ACCEPTED_NOT_PUBLISHED'
            WHEN a.order_id IS DISTINCT FROM f.order_id
              OR a.amount_minor IS DISTINCT FROM f.amount_minor
              OR a.currency_code IS DISTINCT FROM f.currency_code
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS comparison_status
    FROM accepted a
    FULL OUTER JOIN fact f
      ON f.batch_id = a.batch_id
     AND f.event_id = a.event_id
)
SELECT
    (SELECT COUNT(*) FROM accepted) AS accepted_events,
    (SELECT COUNT(*) FROM fact) AS published_events,
    COUNT(*) FILTER (
        WHERE comparison_status = 'ACCEPTED_NOT_PUBLISHED'
    ) AS accepted_without_fact,
    COUNT(*) FILTER (
        WHERE comparison_status = 'FACT_WITHOUT_ACCEPTED'
    ) AS fact_without_accepted,
    COUNT(*) FILTER (
        WHERE comparison_status = 'VALUE_MISMATCH'
    ) AS value_mismatch_keys,
    (SELECT SUM(amount_minor)
     FROM accepted) AS accepted_amount_minor,
    (SELECT SUM(amount_minor)
     FROM fact) AS published_amount_minor
FROM diff;
```

Với ví dụ, cả ba số **key/value differences bằng 0**, accepted count và fact count đều 9.950, accepted amount = published amount **trên cùng tập khóa và currency hợp lệ**.

**Giới hạn cần ghi:**

- `SUM(amount_minor)` có kiểu `NUMERIC` nhờ schema, tránh overflow của cộng `BIGINT`. Nếu thực tế lưu tiền ở nhiều currency, phải đối soát **theo currency**, không cộng USD và VND.
- Giá trị bằng nhau giữa accepted và fact không chứng minh **cả hai đều đúng so với nguồn có thẩm quyền**; cần thêm accuracy/reference reconciliation.
- Nếu một accepted event không cần tạo một dòng fact do contract aggregation, phải thay `FULL OUTER JOIN` event-to-event bằng lineage/aggregate-specific checks.
- Thời gian publication và quyền phát hành là **gate riêng**, không được suy từ kết quả tập khóa khớp.

### 14.1. Không nhầm tổng tiền bằng nhau với giá trị theo khóa đúng

```text
ACCEPTED:
  O1 = 1000000
  O2 =  100000

PUBLISHED:
  O1 =  100000
  O2 = 1000000

SUM cả hai = 1100000, nhưng 2/2 order sai amount.
```

Vì vậy, **count reconciliation và sum reconciliation chỉ là kiểm tra tổng hợp**. Cần **key-wise amount/currency/payload reconciliation** để biết bản ghi nào sai và tránh sai số triệt tiêu nhau.

## 15. SQL: lưu metric đã kiểm chứng để ra quyết định consumer

Để tránh cộng các kết quả đo rời rạc từ nhiều snapshot, tạo **một bản ghi đo cho một evaluation**. Các metric phải được tính/kiểm chứng bởi CP1–CP3 theo cùng source snapshot, rule, reference và publication version; không tin các số do một job tự gán.

```sql
CREATE TABLE dq_batch_gate_measure (
    evaluation_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    source_snapshot_id TEXT NOT NULL,
    assessed_at TIMESTAMPTZ NOT NULL,
    delivery_attempts BIGINT,
    raw_unique_events BIGINT,
    conflicting_event_keys BIGINT,
    raw_without_decision BIGINT,
    decision_without_raw BIGINT,
    accepted_events BIGINT,
    quarantined_events BIGINT,
    critical_quarantine_events BIGINT,
    duplicate_business_key_excess BIGINT,
    published_events BIGINT,
    accepted_without_fact BIGINT,
    fact_without_accepted BIGINT,
    value_mismatch_keys BIGINT,
    accepted_amount_minor NUMERIC(24,0),
    published_amount_minor NUMERIC(24,0),
    p95_publication_latency_ms BIGINT,
    receipt_final BOOLEAN,
    stage_verified BOOLEAN,
    publication_committed BOOLEAN,
    evidence_verified BOOLEAN,
    schema_compatible BOOLEAN,
    access_approved BOOLEAN,
    evidence_ref TEXT,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    publication_version TEXT NOT NULL
);
```

Trường `NULL` được cho phép để **phát hiện metric chưa đo**, không phải để `COALESCE(NULL,0)` và tự tuyên bố không có lỗi. Khi thực tế đã sẵn sàng lưu một metric, production nên có `CHECK (value>=0)`, policy keys, scope FK, owner và bằng chứng đo tương ứng; script này tập trung vào ý nghĩa gate.

### 15.1. Tính readiness trên một evaluation, không dùng điểm chung

Giả sử `$1` là `evaluation_id`, policy đã được duyệt cho đúng dataset/consumer. Ví dụ sau kiểm tra **hard failures đã biết trước**, rồi mới phân loại unknown và provisional.

```sql
WITH m AS (
    SELECT
        g.*,
        b.dataset_id,
        b.expected_unique_events,
        b.manifest_closed,
        b.manifest_verified
    FROM dq_batch_gate_measure AS g
    JOIN dq_batch_manifest AS b
      ON b.batch_id = g.batch_id
    WHERE g.evaluation_id = $1
),
scoped AS (
    SELECT
        m.*,
        p.use_case,
        p.policy_version,
        p.min_receipt_coverage,
        p.min_published_coverage,
        p.max_quarantine_share,
        p.max_p95_latency_ms,
        p.allow_provisional,
        CASE
            WHEN expected_unique_events > 0
             AND raw_unique_events IS NOT NULL
            THEN raw_unique_events::NUMERIC
                 / expected_unique_events
            ELSE NULL
        END AS receipt_coverage,
        CASE
            WHEN expected_unique_events > 0
             AND published_events IS NOT NULL
            THEN published_events::NUMERIC
                 / expected_unique_events
            ELSE NULL
        END AS published_coverage,
        CASE
            WHEN raw_unique_events > 0
             AND quarantined_events IS NOT NULL
            THEN quarantined_events::NUMERIC
                 / raw_unique_events
            ELSE NULL
        END AS quarantine_share
    FROM m
    JOIN dq_batch_consumer_policy p
      ON p.dataset_id = m.dataset_id
),
flags AS (
    SELECT
        s.*,
        (
            access_approved IS FALSE
            OR schema_compatible IS FALSE
            OR conflicting_event_keys > 0
            OR raw_unique_events > expected_unique_events
            OR raw_without_decision > 0
            OR decision_without_raw > 0
            OR accepted_events + quarantined_events
                <> raw_unique_events
            OR duplicate_business_key_excess > 0
            OR critical_quarantine_events > 0
            OR accepted_without_fact > 0
            OR fact_without_accepted > 0
            OR value_mismatch_keys > 0
            OR published_events <> accepted_events
            OR accepted_amount_minor
                <> published_amount_minor
            OR receipt_coverage < min_receipt_coverage
            OR published_coverage < min_published_coverage
            OR quarantine_share > max_quarantine_share
            OR p95_publication_latency_ms
                > max_p95_latency_ms
        ) IS TRUE AS known_failure,
        (
            manifest_closed IS DISTINCT FROM TRUE
            OR manifest_verified IS DISTINCT FROM TRUE
            OR receipt_final IS DISTINCT FROM TRUE
            OR stage_verified IS DISTINCT FROM TRUE
            OR publication_committed IS DISTINCT FROM TRUE
            OR evidence_verified IS DISTINCT FROM TRUE
            OR schema_compatible IS NULL
            OR access_approved IS NULL
            OR evidence_ref IS NULL
            OR BTRIM(evidence_ref) = ''
            OR expected_unique_events <= 0
            OR delivery_attempts IS NULL
            OR raw_unique_events IS NULL
            OR conflicting_event_keys IS NULL
            OR raw_without_decision IS NULL
            OR decision_without_raw IS NULL
            OR accepted_events IS NULL
            OR quarantined_events IS NULL
            OR critical_quarantine_events IS NULL
            OR duplicate_business_key_excess IS NULL
            OR published_events IS NULL
            OR accepted_without_fact IS NULL
            OR fact_without_accepted IS NULL
            OR value_mismatch_keys IS NULL
            OR accepted_amount_minor IS NULL
            OR published_amount_minor IS NULL
            OR p95_publication_latency_ms IS NULL
        ) IS TRUE AS missing_evidence
    FROM scoped AS s
),
classified AS (
    SELECT
        *,
        CASE
            WHEN known_failure THEN 'NOT_READY'
            WHEN missing_evidence THEN 'UNKNOWN'
            WHEN (
                raw_unique_events < expected_unique_events
                OR quarantined_events > 0
            ) AND allow_provisional
                THEN 'READY_WITH_LIMITATIONS'
            WHEN (
                raw_unique_events < expected_unique_events
                OR quarantined_events > 0
            ) THEN 'NOT_READY'
            ELSE 'READY'
        END AS readiness_status
    FROM flags
)
SELECT
    batch_id, source_snapshot_id,
    use_case, policy_version,
    ROUND(receipt_coverage,6) AS receipt_coverage,
    ROUND(published_coverage,6) AS published_coverage,
    ROUND(quarantine_share,6) AS quarantine_share,
    known_failure, missing_evidence,
    readiness_status,
    CASE
        WHEN readiness_status = 'READY_WITH_LIMITATIONS'
        THEN expected_unique_events - raw_unique_events
        ELSE 0
    END AS disclosed_missing_at_receipt,
    CASE
        WHEN readiness_status = 'READY_WITH_LIMITATIONS'
        THEN quarantined_events
        ELSE 0
    END AS disclosed_quarantine_count
FROM classified
ORDER BY use_case, policy_version;
```

**Diễn giải các cổng:**

- **Known failure** gồm xung đột payload, accepted/fact sai tập khóa/giá trị, không có quyền, vi phạm ngưỡng consumer.
- **Missing evidence** gồm manifest, trạng thái đã chốt, metric hoặc bằng chứng còn thiếu.
- `(...) IS TRUE` tránh sai lầm do so sánh với `NULL` trong logic ba giá trị SQL; missing metric được ghi riêng.
- `READY_WITH_LIMITATIONS` chỉ xuất hiện khi **policy cho phép**, các ngưỡng tối thiểu đã đạt và có chênh source/quarantine cần công bố.
- Kết quả vẫn là **đề xuất đánh giá**, executor phải kiểm tra approval, disclosure, limitation owner, expiry, policy hiệu lực và transaction trước khi publish.

**Cần bổ sung ở sản xuất:** chống metric âm/overflow, selected policy effective date, đúng một policy version/consumer, kiểm tra tất cả rows cùng snapshot/rule/ref, exact current vs expected key reconciliation, hard deadline, bảo mật theo purpose và audit. Bảng metric phải được **tính từ truy vấn kiểm chứng**, không từ dữ liệu đã được người vận hành chỉnh cho qua ngưỡng.

### 15.2. Ngưỡng toàn nguồn không thay kiểm tra phân đoạn

`receipt_coverage=99.8%` có thể che toàn bộ 20 event của một merchant trọng yếu hoặc một source partition bị thiếu. Khi rủi ro có tính tập trung, kiểm tra thêm:

- `expected/received` theo tenant/region/merchant/partition.
- Key list của các event missing khi nguồn có thể cung cấp.
- Tập giao dịch nhạy cảm và total amount theo nguồn đã chốt.
- Chênh lệch input/output theo currency và business date.
- Late events theo source, đủ chu kỳ và deadline.

Đừng chỉ nới overall threshold để làm đẹp số lượng batch `READY`.

## 16. Trạng thái lô và atomic publication

Checkpoint không chỉ sinh số liệu, mà còn phải **điều khiển luồng công bố**.

```text
BATCH_CREATED
   → INGESTING
   → RECEIPT_CHECKED
   → STAGING_CHECKED
   → OUTPUT_PREPARED
   → OUTPUT_RECONCILED
   → PUBLISH_APPROVED
   → PUBLISHED
   → CONSUMER_ACKNOWLEDGED
   → COMPLETED

Đường phụ:
   BLOCKED / WAITING_FOR_SOURCE / QUARANTINED_PARTIAL
   REPLAYING / RESTATING / ROLLED_BACK / SUPERSEDED
```

### 16.1. Kiểm tra trước commit và sau commit

**Trước commit:**

1. Pin source snapshot, accepted set và policy version.
2. Tính output trong **staging table/temporary partition**.
3. Đối soát keys, values, counts, currency và deadline.
4. Đánh giá hard gates và quyền phát hành.
5. Chỉ khi đủ điều kiện mới commit hoặc swap partition/outbox atomically.

**Sau commit:**

1. Xác nhận đúng `publication_version`, hash/checkpoint và số fact thực.
2. Đối soát tiêu thụ/consumer acknowledgment.
3. Ghi kết quả checkpoint với `run_id, policy_version, evidence_ref`.
4. Nếu consumer dùng snapshot khác so với bản đã kiểm, **không dùng checkpoint cũ**; phải kiểm tra lại.
5. Khi hậu kiểm thất bại, đóng băng/rollback hoặc publish bản sửa có version; không xóa dấu vết cũ.

### 16.2. Tránh TOCTOU: kiểm xong nhưng dữ liệu đã đổi

**Time-of-check to time-of-use** là lỗi khi snapshot được kiểm tra tại 08:00 nhưng trước lúc commit 08:05, job khác backfill hoặc sửa accepted set. Lúc này kết quả CP3 **không còn phản ánh dữ liệu sẽ phát hành**.

Biện pháp:

- Sử dụng transaction/snapshot isolation, manifest input bất biến, partition swap có khóa.
- Gắn decision với `input_snapshot_id` và `output_candidate_hash`.
- Kiểm tra generation/version ngay trước commit.
- Chặn writer cạnh tranh cùng phạm vi hoặc dùng optimistic compare-and-swap.
- Dùng outbox/transactional commit để tránh trạng thái “DB đã ghi nhưng message không gửi”, hoặc ngược lại.

**“Exactly once”** theo hiệu ứng đầu ra không có chỉ nhờ broker giao thông điệp một lần. Cần idempotency key, unique constraints và atomicity phù hợp.

## 17. Java 17+: một evaluator tổng hợp ba checkpoint

Đoạn Java minh họa **hợp đồng đã đo được** từ ingestion/staging/output, không truy cập DB và không tự đọc file. Dùng `BigDecimal` tính tỷ lệ và `BigInteger` tránh overflow khi cộng số lượng. Khi metric chưa được đo, trả `UNKNOWN` thay vì tự gán 0 lỗi.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class BatchCheckpointGate {
    enum State {
        READY, READY_WITH_LIMITATIONS, NOT_READY, UNKNOWN
    }

    record Policy(
        String useCase,
        BigDecimal minReceiptCoverage,
        BigDecimal minPublishedCoverage,
        BigDecimal maxQuarantineShare,
        long maxLatencyMs,
        boolean allowProvisional
    ) {
        public Policy {
            Objects.requireNonNull(useCase);
            Objects.requireNonNull(minReceiptCoverage);
            Objects.requireNonNull(minPublishedCoverage);
            Objects.requireNonNull(maxQuarantineShare);
            if (useCase.isBlank()
                    || minReceiptCoverage.signum() <= 0
                    || minReceiptCoverage.compareTo(BigDecimal.ONE) > 0
                    || minPublishedCoverage.signum() <= 0
                    || minPublishedCoverage.compareTo(BigDecimal.ONE) > 0
                    || maxQuarantineShare.signum() < 0
                    || maxQuarantineShare.compareTo(
                        BigDecimal.ONE) > 0
                    || maxLatencyMs < 0)
                throw new IllegalArgumentException(
                    "Invalid consumer policy"
                );
        }
    }

    record Evidence(
        Boolean manifestClosed,
        Boolean manifestVerified,
        Boolean receiptFinal,
        Boolean stageVerified,
        Boolean publicationCommitted,
        Boolean evidenceVerified,
        Boolean schemaCompatible,
        Boolean accessApproved,
        String evidenceRef
    ) {}

    record Counts(
        Long expected,
        Long deliveryAttempts,
        Long rawUnique,
        Long conflictingPayloadIds,
        Long rawWithoutDecision,
        Long decisionWithoutRaw,
        Long accepted,
        Long quarantined,
        Long criticalQuarantine,
        Long duplicateBusinessKeyExcess,
        Long published,
        Long acceptedWithoutFact,
        Long factWithoutAccepted,
        Long valueMismatchKeys,
        BigInteger acceptedAmountMinor,
        BigInteger publishedAmountMinor,
        Long p95LatencyMs
    ) {}

    record Result(
        State state,
        BigDecimal receiptCoverage,
        BigDecimal publishedCoverage,
        BigDecimal quarantineShare,
        List<String> failures,
        List<String> unknowns,
        List<String> limitations
    ) {}

    static void missing(
            String name, Object value, List<String> unknowns) {
        if (value == null)
            unknowns.add(name + "_UNKNOWN");
    }

    static void nonNegative(
            String name, Long value, List<String> failures) {
        if (value != null && value < 0)
            failures.add(name + "_NEGATIVE");
    }

    static BigDecimal share(long n, long d) {
        return BigDecimal.valueOf(n)
            .divide(BigDecimal.valueOf(d),
                    12, RoundingMode.HALF_UP);
    }

    static Result evaluate(Policy policy, Evidence e, Counts c) {
        Objects.requireNonNull(policy);
        Objects.requireNonNull(e);
        Objects.requireNonNull(c);

        List<String> failures = new ArrayList<>();
        List<String> unknowns = new ArrayList<>();
        List<String> limitations = new ArrayList<>();

        missing("EXPECTED", c.expected(), unknowns);
        missing("DELIVERIES", c.deliveryAttempts(), unknowns);
        missing("RAW_UNIQUE", c.rawUnique(), unknowns);
        missing("PAYLOAD_CONFLICT", c.conflictingPayloadIds(),
                unknowns);
        missing("RAW_WITHOUT_STAGE", c.rawWithoutDecision(), unknowns);
        missing("STAGE_WITHOUT_RAW", c.decisionWithoutRaw(), unknowns);
        missing("ACCEPTED", c.accepted(), unknowns);
        missing("QUARANTINED", c.quarantined(), unknowns);
        missing("CRITICAL_QUARANTINE",
                c.criticalQuarantine(), unknowns);
        missing("BUSINESS_DUPLICATES",
                c.duplicateBusinessKeyExcess(), unknowns);
        missing("PUBLISHED", c.published(), unknowns);
        missing("ACCEPTED_NOT_PUBLISHED",
                c.acceptedWithoutFact(), unknowns);
        missing("FACT_WITHOUT_ACCEPTED",
                c.factWithoutAccepted(), unknowns);
        missing("VALUE_MISMATCH", c.valueMismatchKeys(), unknowns);
        missing("ACCEPTED_AMOUNT", c.acceptedAmountMinor(), unknowns);
        missing("FACT_AMOUNT", c.publishedAmountMinor(), unknowns);
        missing("LATENCY", c.p95LatencyMs(), unknowns);

        if (!Boolean.TRUE.equals(e.manifestClosed()))
            unknowns.add("MANIFEST_NOT_CLOSED");
        if (!Boolean.TRUE.equals(e.manifestVerified()))
            unknowns.add("MANIFEST_NOT_VERIFIED");
        if (!Boolean.TRUE.equals(e.receiptFinal()))
            unknowns.add("RECEIPT_NOT_FINAL");
        if (!Boolean.TRUE.equals(e.stageVerified()))
            unknowns.add("STAGE_NOT_VERIFIED");
        if (!Boolean.TRUE.equals(e.publicationCommitted()))
            unknowns.add("PUBLICATION_NOT_COMMITTED");
        if (!Boolean.TRUE.equals(e.evidenceVerified()))
            unknowns.add("EVIDENCE_NOT_VERIFIED");
        missing("SCHEMA", e.schemaCompatible(), unknowns);
        missing("ACCESS", e.accessApproved(), unknowns);
        if (e.evidenceRef() == null || e.evidenceRef().isBlank())
            unknowns.add("EVIDENCE_REF_MISSING");

        if (Boolean.FALSE.equals(e.schemaCompatible()))
            failures.add("SCHEMA_INCOMPATIBLE");
        if (Boolean.FALSE.equals(e.accessApproved()))
            failures.add("ACCESS_DENIED");

        nonNegative("EXPECTED", c.expected(), failures);
        nonNegative("DELIVERIES", c.deliveryAttempts(), failures);
        nonNegative("RAW_UNIQUE", c.rawUnique(), failures);
        nonNegative("PAYLOAD_CONFLICT",
                c.conflictingPayloadIds(), failures);
        nonNegative("RAW_WITHOUT_STAGE",
                c.rawWithoutDecision(), failures);
        nonNegative("STAGE_WITHOUT_RAW",
                c.decisionWithoutRaw(), failures);
        nonNegative("ACCEPTED", c.accepted(), failures);
        nonNegative("QUARANTINED", c.quarantined(), failures);
        nonNegative("CRITICAL_QUARANTINE",
                c.criticalQuarantine(), failures);
        nonNegative("BUSINESS_DUPLICATES",
                c.duplicateBusinessKeyExcess(), failures);
        nonNegative("PUBLISHED", c.published(), failures);
        nonNegative("ACCEPTED_NOT_PUBLISHED",
                c.acceptedWithoutFact(), failures);
        nonNegative("FACT_WITHOUT_ACCEPTED",
                c.factWithoutAccepted(), failures);
        nonNegative("VALUE_MISMATCH",
                c.valueMismatchKeys(), failures);
        nonNegative("LATENCY", c.p95LatencyMs(), failures);

        BigDecimal receiptCoverage = null;
        BigDecimal publishedCoverage = null;
        BigDecimal quarantineShare = null;

        if (c.expected() != null && c.expected() == 0)
            unknowns.add("ZERO_EXPECTED_NEEDS_EMPTY_POLICY");
        if (c.expected() != null && c.expected() > 0) {
            if (c.rawUnique() != null && c.rawUnique() >= 0) {
                receiptCoverage =
                    share(c.rawUnique(), c.expected());
                if (receiptCoverage.compareTo(BigDecimal.ONE) > 0)
                    failures.add("OVER_DELIVERY");
                if (receiptCoverage.compareTo(
                        policy.minReceiptCoverage()) < 0)
                    failures.add("RECEIPT_BELOW_POLICY");
            }
            if (c.published() != null && c.published() >= 0) {
                publishedCoverage =
                    share(c.published(), c.expected());
                if (publishedCoverage.compareTo(
                        policy.minPublishedCoverage()) < 0)
                    failures.add("PUBLISHED_BELOW_POLICY");
            }
        }
        if (c.rawUnique() != null && c.rawUnique() > 0
                && c.quarantined() != null
                && c.quarantined() >= 0) {
            quarantineShare =
                share(c.quarantined(), c.rawUnique());
            if (quarantineShare.compareTo(
                    policy.maxQuarantineShare()) > 0)
                failures.add("QUARANTINE_ABOVE_POLICY");
        } else if (c.rawUnique() != null && c.rawUnique() == 0) {
            unknowns.add("EMPTY_RAW_NEEDS_POLICY");
        }

        if (c.deliveryAttempts() != null
                && c.rawUnique() != null
                && c.deliveryAttempts() < c.rawUnique())
            failures.add("DELIVERIES_BELOW_UNIQUE");
        if (c.conflictingPayloadIds() != null
                && c.conflictingPayloadIds() > 0)
            failures.add("CONFLICTING_EVENT_PAYLOAD");
        if (c.rawWithoutDecision() != null
                && c.rawWithoutDecision() > 0)
            failures.add("RAW_WITHOUT_STAGE");
        if (c.decisionWithoutRaw() != null
                && c.decisionWithoutRaw() > 0)
            failures.add("STAGE_WITHOUT_RAW");
        if (c.accepted() != null && c.quarantined() != null
                && c.rawUnique() != null) {
            BigInteger stageTotal = BigInteger.valueOf(c.accepted())
                .add(BigInteger.valueOf(c.quarantined()));
            if (!stageTotal.equals(
                    BigInteger.valueOf(c.rawUnique())))
                failures.add("STAGE_PARTITION_MISMATCH");
        }
        if (c.criticalQuarantine() != null
                && c.criticalQuarantine() > 0)
            failures.add("CRITICAL_QUARANTINE");
        if (c.duplicateBusinessKeyExcess() != null
                && c.duplicateBusinessKeyExcess() > 0)
            failures.add("DUPLICATE_BUSINESS_KEY");
        if (c.acceptedWithoutFact() != null
                && c.acceptedWithoutFact() > 0)
            failures.add("ACCEPTED_WITHOUT_FACT");
        if (c.factWithoutAccepted() != null
                && c.factWithoutAccepted() > 0)
            failures.add("FACT_WITHOUT_ACCEPTED");
        if (c.valueMismatchKeys() != null
                && c.valueMismatchKeys() > 0)
            failures.add("VALUE_MISMATCH");
        if (c.published() != null && c.accepted() != null
                && !c.published().equals(c.accepted()))
            failures.add("ACCEPTED_PUBLISHED_COUNT_MISMATCH");
        if (c.acceptedAmountMinor() != null
                && c.publishedAmountMinor() != null
                && !c.acceptedAmountMinor()
                    .equals(c.publishedAmountMinor()))
            failures.add("AMOUNT_RECONCILIATION_MISMATCH");
        if (c.p95LatencyMs() != null
                && c.p95LatencyMs() > policy.maxLatencyMs())
            failures.add("LATENCY_EXCEEDED");

        boolean partialSource = receiptCoverage != null
            && receiptCoverage.compareTo(BigDecimal.ONE) < 0;
        boolean quarantined = c.quarantined() != null
            && c.quarantined() > 0;
        if (partialSource || quarantined) {
            if (policy.allowProvisional()) {
                if (partialSource)
                    limitations.add("SOURCE_GAP_REQUIRES_DISCLOSURE");
                if (quarantined)
                    limitations.add("QUARANTINE_REQUIRES_DISCLOSURE");
            } else {
                failures.add("INCOMPLETE_BATCH_NOT_PERMITTED");
            }
        }

        State state;
        if (!failures.isEmpty())
            state = State.NOT_READY;
        else if (!unknowns.isEmpty())
            state = State.UNKNOWN;
        else if (!limitations.isEmpty())
            state = State.READY_WITH_LIMITATIONS;
        else
            state = State.READY;

        return new Result(
            state, receiptCoverage, publishedCoverage,
            quarantineShare, List.copyOf(failures),
            List.copyOf(unknowns), List.copyOf(limitations)
        );
    }

    public static void main(String[] args) {
        Evidence evidence = new Evidence(
            true, true, true, true, true, true,
            true, true, "source-manifest-and-gate-evidence"
        );
        Counts counts = new Counts(
            10000L, 10020L, 9980L, 0L,
            0L, 0L, 9950L, 30L, 0L, 0L,
            9950L, 0L, 0L, 0L,
            new BigInteger("1240000000"),
            new BigInteger("1240000000"),
            480000L
        );
        Policy finance = new Policy(
            "FINANCE_SETTLEMENT",
            new BigDecimal("1.000000"),
            new BigDecimal("1.000000"),
            BigDecimal.ZERO,
            300000L, false
        );
        Policy ops = new Policy(
            "OPS_DASHBOARD",
            new BigDecimal("0.995000"),
            new BigDecimal("0.995000"),
            new BigDecimal("0.005000"),
            900000L, true
        );

        Result financeResult = evaluate(finance, evidence, counts);
        Result opsResult = evaluate(ops, evidence, counts);

        System.out.println(financeResult.state());
        // NOT_READY
        System.out.println(opsResult.state());
        // READY_WITH_LIMITATIONS
        System.out.println(opsResult.receiptCoverage());
        // 0.998000000000
        System.out.println(opsResult.publishedCoverage());
        // 0.995000000000
        System.out.println(opsResult.quarantineShare());
        // Xấp xỉ 0.003006012024
        System.out.println(opsResult.limitations());
        // SOURCE_GAP_REQUIRES_DISCLOSURE,
        // QUARANTINE_REQUIRES_DISCLOSURE
    }
}
```

### 17.1. Giới hạn của Java evaluator

- Code **nhận metric đã tính**, không tự xác minh rằng 9.980 event IDs là duy nhất theo source hay 9.950 accepted keys tương ứng chính xác với fact. Các metric `...Without...` phải đến từ **SQL đối soát tập khóa thực sự**.
- `Boolean.TRUE` của manifest/evidence/access chỉ có ý nghĩa nếu đến từ dịch vụ kiểm tra có thẩm quyền; một worker không được tự gán TRUE để qua gate.
- `BigDecimal` dùng để so ngưỡng; các tỷ lệ được làm tròn 12 chữ số sau dấu phẩy phục vụ gate. Với ngưỡng cực sát, nên so chính xác bằng **cross-multiplication với BigInteger** hoặc kiểm tra sai số theo chính sách.
- Không phải engine quyết định pháp lý: cần policy có version và hard gates riêng cho dữ liệu nhạy cảm, privacy, deadline tuyệt đối, business amount và minimum accuracy sample.
- `READY_WITH_LIMITATIONS` là **đề xuất**. Executor phải kiểm tra banner, owner, expiry và được phép dùng provisional trước khi mở consumer.
- Có thể bổ sung `NOT_APPLICABLE/EMPTY_VALID` cho batch expected=0 có manifest đủ; ví dụ này cố ý trả UNKNOWN để tránh tự cho phép kỳ rỗng không được xác minh.
- Không cập nhật database hoặc publish; việc ghi phải có **transaction, idempotency và audit**.

## 18. Thiết kế vận hành: checkpoint nhỏ nhưng có evidence

### 18.1. Bảng kết quả và audit

Mỗi checkpoint nên lưu:

```text
evaluation_id, batch_id, checkpoint_name
source_snapshot_id, input_partition_hash
as_of, started_at, completed_at
policy_version, schema_version
rule_version, reference_version
manifest_ref, expected_keys_ref
raw_count, accepted_count, quarantine_count, fact_count
key_diff_count, value_mismatch_count, duplicate_conflict_count
metric_status, gate_status, reason_codes
evidence_ref, owner, approved_by
publication_version, supersedes_evaluation_id
```

Các **reason codes** nên có cấu trúc, ví dụ `RECEIPT_MISSING_SOURCE`, `STAGE_UNDECIDED_EVENT`, `OUTPUT_KEY_MISMATCH`, `LATENCY_EXCEEDED`. Không chỉ lưu một trường `quality_score=99.5`: nó không nói checkpoint nào lỗi và làm sao phục hồi.

### 18.2. Metric dashboard

| Metric | Mẫu số/định nghĩa | Mục đích |
|---|---|---|
| `batch_expected_count` | Số batch theo lịch/source manifest | Phát hiện batch chưa tới |
| `manifest_coverage` | Batch có manifest đáng tin / batch expected | Bằng chứng completeness |
| `receipt_coverage` | Unique received / expected unique | Thiếu raw |
| `retry_attempts` | Delivery attempts − unique event IDs | At-least-once behavior |
| `conflicting_event_keys` | Event IDs có nhiều payload hash | Rủi ro raw identity |
| `stage_decision_coverage` | Keys có decision / raw unique keys | Phát hiện event bị bỏ |
| `quarantine_share` | Quarantine / raw unique | Tải sửa lỗi và rủi ro |
| `critical_quarantine_count` | Lỗi severity bắt buộc chặn | Không cho phép bù trung bình |
| `accepted_without_fact` | Key accepted thiếu ở fact | Mất dữ liệu đầu ra |
| `fact_without_accepted` | Fact không có accepted lineage | Xuất bản sai |
| `value_mismatch_keys` | Key có amount/currency/business mismatch | Accuracy/consistency |
| `p95_publication_latency` | p95 trên event có timestamp đủ | Kịp thời |
| `deadline_breach_count` | Batch quá hạn consumer | SLA |
| `provisional_expired_count` | Publication tạm quá `valid_until` | Tránh dùng số liệu cũ |
| `replay_restate_count` | Lần phải phát hành bản sửa | Ổn định pipeline |

Đếm **số batch**, **số delivery attempts**, **số event keys**, **số business keys** và **số fact rows** riêng; không cộng các mẫu số khác grain vào một metric mơ hồ.

### 18.3. Khi có một lỗi, phải khoanh đúng ranh giới

- CP1 fail: kiểm nguồn, manifest, missing partitions, broker delivery, raw identity và lateness.
- CP2 fail: kiểm rule/reference version, parser/schema, null, quarantine, decision key/dedup.
- CP3 fail: kiểm JOIN, upsert, CDC ordering, fact key, currency/amount, commit/outbox, deadline.
- Consumer fail: kiểm quyền, publication metadata, scope, readiness policy, expiry và consumer acknowledgment.

**Không dùng replay toàn pipeline như phản xạ đầu tiên** khi chỉ một phần nhỏ bị lỗi: cần xác định blast radius, chốt input, dry-run và chỉ sửa theo phạm vi có evidence.

## 19. Bài thực hành có đáp án

### 19.1. Bài tập A — Điểm kiểm tra nào phát hiện lỗi nào?

Một batch có:

```text
expected_unique_events = 10000
delivery_attempts      = 10020
raw_unique             = 9980
accepted               = 9950
quarantined            = 30
published              = 9950
payload_conflicts      = 0
accepted_without_fact  = 0
fact_without_accepted  = 0
value_mismatch_keys    = 0
```

**Yêu cầu:**

1. Tính số event thiếu ở CP1.
2. Tính số delivery attempts bị lặp.
3. Tính tỷ lệ coverage ở CP1, decision coverage ở CP2 và published coverage so với expected.
4. Tỷ lệ quarantine trên raw là bao nhiêu?
5. Có được gọi cả lô 100% đầy đủ không?

**Đáp án A:**

1. `10000−9980=20` event chưa thấy ở receipt.
2. `10020−9980=40` delivery attempts lặp; chỉ là retry an toàn nếu payload hash/identity khớp.
3. CP1 `9980/10000=99,8%`. CP2 `(9950+30)/9980=100%`. Published/expected `9950/10000=99,5%`.
4. `30/9980≈0,3006%`.
5. **Không.** CP2 phân loại đủ raw và CP3 công bố đúng accepted vẫn không bù được 20 source missing và 30 quarantine.

### 19.2. Bài tập B — Count bằng nhưng tập khóa sai

Staging accepted có keys `{A,B,C,D}`. Fact có keys `{A,B,C,E}`, số dòng đều bằng 4; tổng tiền cũng vô tình bằng nhau.

**Yêu cầu:** Hai phép kiểm tra nào sẽ phát hiện vấn đề? Có được PASS output checkpoint không?

**Đáp án B:** `accepted_without_fact={D}` nên count=1; `fact_without_accepted={E}` nên count=1. Phải **BLOCK_OUTPUT_KEY_MISMATCH**. Tổng tiền/row count bằng nhau không thể chứng minh có cùng tập dữ liệu. Sau đó đối chiếu amount/currency và lý do E xuất hiện trong fact.

### 19.3. Bài tập C — Retry bình thường hay payload conflict?

Ba delivery:

```text
d1: event_id=E7, payload_hash=H1
d2: event_id=E7, payload_hash=H1
d3: event_id=E7, payload_hash=H2
```

**Câu hỏi:**

1. Có bao nhiêu delivery attempts, unique event keys và duplicate attempts?
2. Có bao nhiêu conflicting event keys?
3. Có được dùng `DISTINCT ON(event_id)` rồi cho CP1 PASS không?
4. Trước khi replay cần kiểm tra gì?

**Đáp án C:** Có **3 delivery attempts**, **1 unique event key**, **2 duplicate delivery attempts**, nhưng **1 conflicting event key**. **Không** được chọn một payload tùy ý. Cần kiểm source event version/sequence, raw contract, hash và nguyên nhân hai payload; phê duyệt cách xử lý, giữ đầy đủ delivery log, chỉ xây raw snapshot sau khi giải quyết.

### 19.4. Bài tập D — Checkpoint khác nhau, consumer khác nhau

Với lô ở bài A, p95 publication latency là **8 phút**. Finance yêu cầu 100% receipt/published coverage, 0 quarantine, p95≤5 phút. Ops cho phép receipt/published coverage ≥99,5%, quarantine≤0,5% nếu không có lỗi critical, p95≤15 phút, có disclosure/owner/expiry.

**Yêu cầu:** Kết luận readiness của hai consumer và nêu lý do.

**Đáp án D:**

- **Finance:** **NOT_READY** vì receipt 99,8% <100%, published 99,5% <100%, quarantine >0 và p95 8>5 phút.
- **Ops:** có thể **READY_WITH_LIMITATIONS** nếu manifest/snapshot/CP2–CP3/security đều xác minh, không có critical quarantine và có **banner tạm, 20 missing raw +30 quarantine, owner, thời hạn và kế hoạch bù dữ liệu**.
- Nếu `access_approved=FALSE` hoặc có một event PII bị lộ, **cả hai phải BLOCK** theo hard rule bất chấp phần trăm coverage.

### 19.5. Bài tập E — Một khóa thanh toán sai nhưng tổng không lệch

Accepted:

```text
Order O1 amount_minor = 1000000
Order O2 amount_minor =  100000
```

Fact:

```text
Order O1 amount_minor =  100000
Order O2 amount_minor = 1000000
```

**Yêu cầu:** Tính tổng mỗi bên, số key mismatch, và vì sao output phải BLOCK.

**Đáp án E:** Cả hai bên tổng **1.100.000 minor units**, count đều 2, nhưng có **2 key-value mismatches**. Nếu là settlement, phải **BLOCK** vì tiền ghi sai từng order. Chỉ so SUM không phát hiện hai lỗi triệt tiêu nhau.

### 19.6. Bài tập F — Batch chưa chốt và metric chưa đo

Một pipeline có `manifest_closed=FALSE`, `expected_unique_events=NULL` vì manifest chưa đến, `raw_unique=300`, stage đã ghi 300 decisions.

**Yêu cầu:**

1. Có được tính receipt coverage = 300/300 = 100% không?
2. CP2 coverage 100% có nghĩa cả batch ready không?
3. Trạng thái kết luận là gì trước khi nhận manifest?
4. Điều gì cần làm khi nguồn cuối cùng xác nhận expected=350?

**Đáp án F:**

1. **Không.** Tử số là raw unique nhưng mẫu số **expected chưa biết**; không dùng raw làm mẫu số tự tham chiếu.
2. **Không.** CP2 chỉ biết mọi raw đã được đánh giá; nguồn còn có thể gửi thêm event.
3. `UNKNOWN/WAITING_FOR_MANIFEST`, không phát hành chính thức.
4. Chốt manifest và source watermark, tính lại receipt `300/350≈85,7143%`, tìm 50 missing event keys/partitions, rồi chạy tiếp kiểm tra các checkpoint phụ thuộc khi dữ liệu bổ sung.

### 19.7. Bài tập G — Backfill sau khi đã công bố sơ bộ

Ops công bố bản provisional với `9950/10000` fact. Sau đó nguồn gửi đúng **20 event thiếu** và nhóm sửa được **30 quarantine**, mọi sự kiện được accepted, không trùng khóa; fact cuối cùng có 10.000 event đúng.

**Yêu cầu:** Có nên sửa đè kết quả CP1/CP2/CP3 cũ thành PASS? Cần những bước nào để kết thúc?

**Đáp án G:** **Không sửa đè lịch sử.** Tạo source snapshot và evaluation/publication version mới, replay idempotent 20 source events cùng 30 event đã quarantine theo rule/reference đã duyệt, lưu reason và attempt history, đối soát expected→raw→stage→fact, key/value/currency, freshness/deadline; thông báo consumer, đánh dấu bản provisional `SUPERSEDED` và lưu audit. Số dòng đủ **không tự chứng minh** tính chính xác nếu chưa qua các cổng khác.

### 19.8. Bài tập H — Đề xuất bộ test hồi quy

Một đội pipeline muốn nâng cấp parser và JOIN reference, đồng thời tối ưu hiệu năng của batch. Hãy thiết kế ít nhất tám regression cases cho ba checkpoint.

**Đáp án H tham khảo:**

1. Manifest missing hoặc chưa chốt → `UNKNOWN`, không tự PASS.
2. Expected=0 có chứng cứ → `EMPTY_VALID` theo policy, không chia 0.
3. Giao trùng cùng event ID/hash → dedup, không tăng raw unique.
4. Cùng event ID khác hash → `BLOCK_CONFLICT`.
5. Raw event không có staging decision → `BLOCK_STAGE_RECONCILIATION`.
6. Reference mapping có hai hàng hợp lệ → `AMBIGUOUS_REFERENCE`, không nhân accepted.
7. Stage quarantine 30 bản ghi có reason, không bị mất khỏi reconciliation.
8. Accepted key thiếu ở fact dù count tổng khớp → `BLOCK_OUTPUT`.
9. Hai amount sai bù trừ nhưng tổng bằng → key-wise value mismatch.
10. Retry publication cùng batch/key không tạo fact trùng.
11. Một consumer thiếu quyền → hard BLOCK dù coverage 100%.
12. Backfill xảy ra giữa lúc check và commit → generation/hash guard chặn snapshot thay đổi.
13. Quá hạn provisional → không còn READY_WITH_LIMITATIONS vĩnh viễn.
14. P95 tốt nhưng deadline tuyệt đối trễ → hard SLA theo contract.

## 20. Checklist triển khai và runbook theo ranh giới

### 20.1. Trước khi chạy lô

- Chốt **dataset, tenant, source, grain, business window và schema**.
- Xác nhận nguồn manifest/expected keys, watermark và cách xử lý batch expected=0.
- Công bố rule/reference versions và lịch hiệu lực.
- Tạo `batch_id`, `source_snapshot_id`, `evaluation_id` và idempotency scope.
- Thiết lập owner, hard gates, warning thresholds, consumer policy và hạn dùng provisional.
- Bảo đảm có raw quarantine/audit, khóa đúng grain và cơ chế không ghi đè lịch sử.

### 20.2. Khi chạy và chốt từng checkpoint

1. **CP1**: xác nhận manifest, ingestion completeness, duplicate delivery attempts vs payload conflicts, freeze unique raw snapshot.
2. **CP2**: chấm validation/reference từng event, lưu accepted/quarantine với reason; đối soát raw keys và uniqueness.
3. **CP3**: build output candidate, so keys/values/currency, xác minh deadline/permission, commit có version, hậu kiểm publication.
4. **Readiness**: kết hợp evidence/hard gates và giới hạn consumer; không dùng một điểm tổng làm quyền phát hành.
5. **Audit**: lưu input hashes, rule/policy versions, checkpoint statuses, owner và các reason codes.

### 20.3. Khi một checkpoint không đạt

- **CP1 missing**: kiểm source manifest, connector, partition, watermark, late events, retry; không giả tạo expected=observed.
- **CP1 conflict**: chặn dedup tùy tiện, điều tra same event ID khác payload và thứ tự version.
- **CP2 invalid/quarantine**: xác minh nguyên nhân, sửa quy tắc/reference **có phê duyệt**, replay đúng affected keys và lưu attempt history.
- **CP2 missing decision**: kiểm lỗi parser/transaction, chạy lại idempotent và đối soát event keys.
- **CP3 missing/extra fact**: kiểm JOIN, upsert, CDC ordering, outbox/checkpoint; tránh công bố bản chưa đạt.
- **CP3 value mismatch**: kiểm phép đổi tiền, currency/rounding, business key, source-of-truth; không chỉ nhìn SUM.
- **Consumer expired provisional**: gỡ hoặc đánh dấu dữ liệu không còn dùng được, thực hiện restatement và thông báo.
- **Post-commit incident**: giữ publication cũ, đóng băng bằng chứng, phát bản sửa có version và xác nhận consumer cập nhật.

**Không chạy lại toàn lô vô điều kiện.** Xác định phạm vi, chốt source snapshot và làm dry-run khi thay rule/reference hoặc output; replay idempotent, có rollback, theo dõi tác động đến consumer và kiểm tra lại các checkpoint bị ảnh hưởng.

## 21. Ghi nhớ

**Đặt điểm kiểm tra tại tiếp nhận, vùng tạm và đầu ra dữ liệu** nghĩa là biến pipeline thành chuỗi **các ranh giới có chứng cứ**. CP1 đo **những gì nguồn kỳ vọng so với những gì thực nhận** và phân biệt retry với conflict; CP2 xác nhận **mọi raw event được phân loại thành accepted/quarantine với reason, đúng khóa và rule/reference version**; CP3 đối soát **accepted với published theo tập khóa, giá trị, tiền và deadline**. Luôn giữ **manifest, source snapshot, as_of, checkpoint status, reason codes, evidence, policy version và publication version** để phân biệt lỗi do thiếu nguồn, lỗi xử lý vùng tạm và lỗi công bố. Một checkpoint PASS không thay kết luận toàn pipeline; một điểm tổng cao không bù được mất giao dịch, sai tiền hoặc sai quyền. Dữ liệu chỉ nên được sử dụng khi **đúng mục đích, đủ bằng chứng, trong giới hạn rủi ro đã phê duyệt và có khả năng kiểm toán, replay và phục hồi**.
