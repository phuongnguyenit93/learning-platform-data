# Theo dõi độ mới, số lượng, phân bố và tỷ lệ lỗi

Một dashboard hiển thị `last_event_time=10:09:40` lúc **10:15 UTC**, nên báo “dữ liệu còn mới”. Tuy nhiên, phân vùng `P1` chỉ nhận đến `10:07:20`, nguồn mới có **980/1.000 sự kiện kỳ vọng**, và **30/980 bản ghi** không đạt quy tắc chất lượng. Hệ thống có thể có một chỉ số “độ mới toàn nguồn” xanh trong khi một phân vùng mất dữ liệu và tỷ lệ lỗi tăng cao. Ngược lại, một thay đổi phân bố lớn có thể xuất phát từ chương trình khuyến mại thật, không nhất thiết là pipeline hỏng.

Bài **“Theo dõi độ mới, số lượng, phân bố và tỷ lệ lỗi”** thuộc chương **Giám sát chất lượng**, mô-đun **DATA_QUALITY**. Theo định hướng của mô-đun, ta đo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm định dạng. Người học thực hành profiling, metric/rule contracts, phát hiện bất thường, quyết định xử lý bản ghi lỗi, giám sát pipeline và kiểm soát bằng **PostgreSQL/Java**.

Bài xây dựng **một hệ thống quan sát chất lượng dữ liệu**: xác định population và mẫu số, đo từng lớp ingest→decision→publication, so với lịch nguồn và baseline có thể so sánh, phân loại `PASS/WARN/BLOCK/UNKNOWN` rồi tạo cảnh báo có owner và khả năng drill-down. Các ngưỡng, nguồn và số liệu trong ví dụ đều **giả định để học**, không phải chuẩn SLA áp dụng chung.

> **Nguyên tắc:** “Không có cảnh báo” không có nghĩa là “dữ liệu tốt”. Mỗi biểu đồ cần biết **nguồn nào phải xuất hiện, dữ liệu đến thời điểm nào, metric tính trên tập nào, đã chốt chưa và lỗi đo nào đang tồn tại**. **Độ mới, số lượng, phân bố và tỷ lệ lỗi phải được xem cùng nhau**, nhưng không được lấy một trung bình tổng để che hard failure của từng phân vùng hoặc consumer.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **event freshness, arrival freshness, processing delay, publication lag, watermark progress** và **source completeness**.
2. Thiết lập volume metric từ **expected unique events/partitions** và nhận biết khi `COUNT(*)` bị tăng do retries hoặc bị giảm do lỗi pipeline.
3. Tính **tỷ lệ lỗi trên đúng mẫu số**, tách missing/invalid/reference-error, quarantined, duplicate delivery và unknown.
4. Theo dõi phân bố theo category, bucket số, NULL, unseen/missing categories và cohort có thể so sánh.
5. Tính và diễn giải một thống kê biến động đơn giản như **Population Stability Index (PSI)**, kèm điều kiện áp dụng và giới hạn.
6. Xây **metric contract** với source snapshot, window, as-of, scope, numerator/denominator, baseline, policy version và measurement status.
7. Dùng PostgreSQL 15+ tạo fixture, đo freshness/volume/error/distribution, đối soát raw→decision và dựng quality gate.
8. Dùng Java 17+ tính một báo cáo monitoring với số học ổn định và các hard gates minh bạch.
9. Thiết kế dashboard, cảnh báo có phân cấp, cooldown/hysteresis, owner, evidence và quy trình ứng cứu.
10. Giải các bài tập định lượng và phân biệt **monitoring PASS** với **consumer READY**.

## 2. Bốn nhóm metric không thể thay thế lẫn nhau

| Nhóm | Trả lời | Ví dụ phép đo | Điểm mù nếu xem riêng |
|---|---|---|---|
| **Độ mới** | Dữ liệu mới nhất quan sát được cách thời điểm đánh giá bao xa? | `as_of−MAX(event_at)` theo partition | Một event mới che phần lớn nguồn bị thiếu |
| **Số lượng** | Có nhận đủ số event/khóa/partition kỳ vọng không? | `observed_unique/expected_unique` | Đủ count nhưng sai event IDs hoặc duplicated replacements |
| **Phân bố** | Hình dạng dữ liệu thay đổi thế nào? | Tỷ trọng theo vùng, histogram, PSI | Drift có thể hợp lệ; cùng phân bố vẫn chứa dữ liệu sai |
| **Tỷ lệ lỗi** | Có bao nhiêu bản ghi không đạt rule? | `quarantined_unique/assessed_unique` | Chỉ đo phần được xử lý có thể bỏ sót dữ liệu chưa tới |

Giám sát chất lượng còn cần **latency của phép đo, tình trạng job, pipeline backlog, source partition inventory, consumer versions**. Bốn nhóm ở tiêu đề là **lõi của dashboard**, không đủ để chứng minh mọi chiều DQ hoặc quyết định phát hành.

### 2.1. Bốn phép đo, bốn câu hỏi nghiệp vụ

- `Freshness 320s`: event time lớn nhất của toàn bộ raw cách `as_of` 320 giây.
- `Volume coverage 98%`: raw unique chỉ bằng 980/1.000 expected.
- `Region PSI≈0.044`: phân bố vùng accepted thay đổi từ 70/30 sang 60/40.
- `Observed error rate≈3.06%`: 30/980 unique raw đã được đánh giá bị quarantine.

Có thể **freshness của toàn nguồn PASS** và **distribution PSI dưới ngưỡng** trong khi **volume và error hard gates FAIL**. Không nên viết một `average_score=...` rồi quyết định READY bằng cách cân bằng các lỗi.

## 3. Fixture xuyên suốt: một cửa sổ với hai phân vùng

Nguồn `ORDER_API`, tenant `T1`, cửa sổ sự kiện `W0=[2026-12-10T10:00:00Z,10:10:00Z)`, đánh giá ở `as_of=2026-12-10T10:15:00Z`. Manifest đã đóng và xác minh ghi **500 unique events ở mỗi partition P0 và P1**, tổng **1.000**.

| Thuộc tính | P0 | P1 | Toàn nguồn |
|---|---:|---:|---:|
| Expected unique theo manifest | 500 | 500 | 1.000 |
| Raw unique thực nhận | 500 | 480 | 980 |
| Coverage | 100% | 96% | 98% |
| Latest raw `event_at` | 10:09:40 | 10:07:20 | 10:09:40 |
| Event freshness lúc 10:15 | 320 giây | 460 giây | 320 giây |
| Accepted | 500 | 450 | 950 |
| Quarantined | 0 | 30 | 30 |

Một số thông tin khác của fixture:

- Có **1.005 delivery attempts**, trong đó **25 lần giao lại cùng event ID/hash**; sau dedup còn **980 unique**.
- **950 ACCEPTED**, **30 QUARANTINED**, **0 PENDING/UNKNOWN decision** trong số 980 đã nhận.
- Trong 30 bản ghi lỗi: **10 INVALID_AMOUNT**, **12 MISSING_MERCHANT**, **8 REF_MERCHANT_UNKNOWN**.
- Phân bố `region_code` trên **950 accepted**: `NORTH=570`, `SOUTH=380`.
- Baseline có quyền sử dụng, cùng nghĩa/cohort, gồm **10.000 accepted events**: `NORTH=7.000`, `SOUTH=3.000`.
- Dùng ngưỡng ví dụ **freshness tối đa 360s mỗi partition**, **receipt coverage tối thiểu 99%** và **observed error rate tối đa 1%**.
- Distribution PSI ngưỡng cảnh báo thử nghiệm là **0,1**, **không phải tiêu chuẩn phổ quát**.

### 3.1. Kết luận mong đợi, trước khi viết SQL

```text
Raw manifest:                1000 expected
Raw unique:                   980 observed
Delivery attempts:           1005
Identical extra attempts:      25
Decision population:          980
Accepted:                      950
Quarantined:                    30
Decision coverage:         980/980 = 100%

Global latest event:       10:09:40 → age 320s, PASS
P0 latest event:           10:09:40 → age 320s, PASS
P1 latest event:           10:07:20 → age 460s, BLOCK freshness

Source coverage:           980/1000 = 98%, BLOCK
Observed error rate:        30/980 ≈ 3.0612%, BLOCK
Accepted region:           570/950=60% NORTH,
                           380/950=40% SOUTH
Region PSI:                ≈ 0.04418, no PSI alert at 0.1

Overall critical data gate: BLOCK
```

**Lưu ý:** `decision coverage=100%` trên 980 events đã nhận **không biến** 20 events còn thiếu thành dữ liệu đã được đánh giá. Tỷ lệ lỗi 3,06% chỉ mô tả **980 đã quan sát**, không phải tỷ lệ lỗi của cả 1.000 expected.

## 4. Hợp đồng metric: một con số không đủ

Một metric sử dụng được cần ít nhất:

```yaml
metric_id: dq.source_event_freshness
metric_version: v2
source_system: ORDER_API
tenant_id: T1
dataset_id: order_events
event_time_field: event_at
event_time_timezone: UTC
window_start: 2026-12-10T10:00:00Z
window_end: 2026-12-10T10:10:00Z
as_of: 2026-12-10T10:15:00Z
source_snapshot_id: source-W0-v1
manifest_id: manifest-W0-v1
partition_id: P1
grain: tenant+source+event_id
population: deduplicated_raw_unique
metric_unit: seconds
aggregation: as_of_minus_max_event_at
rule_version: dq-order-v4
reference_version: merchant-ref-v1
policy_version: mon-policy-v1
threshold_max: 360
measurement_status: MEASURED
owner: orders-data-owner
evidence_ref: restricted://monitor/W0/P1
```

**Metadata ở đây là mô hình ví dụ**, không bắt buộc dùng đúng cú pháp YAML. Đặc biệt phải có **population, as-of và scope**: một tỷ lệ trên các event đã nhận không được đem so với tỷ lệ trên events đã accepted rồi coi là cùng metric.

### 4.1. Tử số, mẫu số và trạng thái đo

Ví dụ về lỗi metric contract:

```text
error_rate = 30 / ?
```

Có ít nhất ba mẫu số khác nhau:

- **30/980**: quarantined / raw unique **đã đánh giá**.
- **30/950**: quarantined / accepted — *không phải* observed error rate, vì 950 không chứa các record lỗi.
- **30/1000**: quarantined / manifest expected — bao gồm 20 event **chưa quan sát** vào mẫu số, dễ khiến lỗi trông thấp hơn.

Cần nêu rõ `30/980` và đồng thời hiển thị `20 missing from source`. Nếu quality assessment chỉ xử lý 970/980, đừng gán 10 event chưa đánh giá là PASS; trả `PENDING/UNKNOWN` và ghi coverage của evaluation.

## 5. Độ mới: dùng đồng hồ nào?

Với thời điểm đánh giá `t` và timestamp lớn nhất của event đã kiểm thuộc population `P`:

\[
freshness_{\text{event}}(P,t)
=t-\max_{e\in P}(event\_at(e)).
\]

Nếu `t=10:15:00` và event time mới nhất là `10:09:40`:

\[
freshness_{\text{event}}=5\text{ phút }20\text{ giây}
=320\text{ giây}.
\]

Nhưng nhiều đồng hồ cần được giám sát riêng:

| Tên | Công thức/định nghĩa | Tình huống dùng |
|---|---|---|
| **Event freshness** | `as_of−max(event_at)` | Mức độ mới của sự kiện kinh doanh |
| **Arrival freshness** | `as_of−max(received_at)` | Có còn nhận message mới không? |
| **Arrival lag** | `received_at−event_at` từng event | Nguồn truyền trễ bao nhiêu |
| **Processing delay** | `processed_at−received_at` | Backlog xử lý nội bộ |
| **Publication freshness** | `as_of−last_published_business_event_at` | Consumer hiện thấy dữ liệu mới tới đâu |
| **Publication latency** | `published_at−event_at` hoặc finalized time | Đáp ứng SLA công bố |
| **Watermark lag** | `as_of−effective_watermark` nếu có ý nghĩa cùng đồng hồ | Tiến độ stream so với real time |
| **Heartbeat age** | `as_of−last_heartbeat_at` | Phát hiện nguồn/operator im lặng |

**Không tự thay thế các phép đo này cho nhau.** Một system có heartbeat mới mỗi giây nhưng không gửi event kinh doanh nào vẫn có thể thiếu dữ liệu; một stream ingest nhanh nhưng projection lỗi có **arrival freshness PASS, publication freshness FAIL**.

### 5.1. Tính theo từng phân vùng thay vì chỉ MAX toàn nguồn

| Scope | Latest raw event | Age at 10:15 | Threshold 360s |
|---|---|---:|---|
| Global | 10:09:40 | 320s | PASS |
| P0 | 10:09:40 | 320s | PASS |
| P1 | 10:07:20 | 460s | **BLOCK** |

Một record P0 mới nhất đã **che sự chậm của P1** khi chỉ tính global `MAX`. Trong dashboard, tối thiểu cần **per-partition freshness**, số partition bị quá hạn và **max age** trên các partitions cần hoạt động.

### 5.2. Nguồn theo lịch không phải nguồn streaming

Với nguồn gửi snapshot mỗi 6 giờ, `as_of−max(event_at)` có thể tăng tự nhiên đến vài giờ. Một ngưỡng 360s sẽ báo sai. Contract cần:

- lịch nguồn (giờ/ngày làm việc, timezone, holiday, expected arrival window);
- deadline phát hành và thời gian chờ cho late events;
- partition/tenant bắt buộc và chính sách idle;
- mức độ quan trọng của consumer;
- cách nhận biết ngày **không có giao dịch hợp lệ**.

**Không có data mới** có thể là bình thường nếu manifest đã xác minh `expected=0`; nhưng **không có data và thiếu manifest** là `UNKNOWN_SOURCE_ACTIVITY`, không phải `PASS_EMPTY`.

### 5.3. Đồng hồ sai và timestamp tương lai

Nếu `max(event_at)>as_of`, freshness âm; không được `GREATEST(0,freshness)` rồi gọi là “siêu mới”. Cần `CLOCK_SKEW_OR_FUTURE_EVENT` và bằng chứng clock sync, timezone, schema/semantic time. Ngưỡng skew cũng phải có policy version.

Nếu `event_at` không được kiểm và một event bị gán năm 2099, global max có thể khiến dashboard luôn “xanh”. Nên kiểm **timestamp validity, maximum future skew, minimum plausible event time** trước khi đo.

### 5.4. Raw freshness khác accepted freshness

Trong fixture, bản ghi accepted mới nhất của P1 có thể **cũ hơn** raw P1 vì những event muộn nhất của partition bị quarantine. Do đó nên hiển thị **cả raw event freshness và accepted/publication freshness**. Nếu raw tiếp tục nhận nhưng accepted không tăng, có thể là **rule/reference incident** chứ không phải nguồn ngừng gửi.

Không dùng raw freshness làm bằng chứng consumer đã nhận bản cập nhật.

## 6. Số lượng: phải xác minh “expected” trước khi chia

Một tỷ lệ độ đầy đủ nguồn:

\[
receipt\_coverage
=\frac{observed\_unique\_source\_events}
       {verified\_expected\_unique\_events}.
\]

Fixture:

\[
\frac{980}{1000}=98\%.
\]

P0 `500/500=100%`; P1 `480/500=96%`. **Không lấy 1.005 delivery attempts / 1.000 expected =100,5%**; retry là delivery vật lý, không phải business events mới.

### 6.1. Bốn loại số lượng khác nhau

1. **Delivery attempts:** bao gồm retries/duplicates.
2. **Raw unique identities:** đã xác minh event ID/hash và namespace.
3. **Accepted unique events:** qua các gates nghiệp vụ.
4. **Published unique fact keys:** consumer có quyền sử dụng theo version.

Cần đối soát:

```text
manifest expected = 1000
        │
        ├── observed raw unique = 980
        │     ├── ACCEPTED = 950
        │     └── QUARANTINED = 30
        │
        └── missing from source = 20 (P1)
                 ↓
        accepted → published fact keys (phải so riêng)
```

`950/980` là acceptance share, **không phải receipt coverage**; `950/1000` có thể dùng cho một **end-to-end usable coverage** khi nguồn/consumer contract cho phép, nhưng phải đặt tên khác.

### 6.2. Count bằng không không có một nghĩa

| Trường hợp | Cách kết luận |
|---|---|
| Manifest đóng/xác minh, expected=0, raw=0 | `EMPTY_VALID` nếu lịch nguồn cho phép |
| Manifest expected>0, raw=0 | `BLOCK_SOURCE_MISSING` |
| Manifest thiếu hoặc chưa đóng, raw=0 | `UNKNOWN_MANIFEST` |
| Raw=500, accepted=0, all quarantined | Có receipt nhưng **quality incident** |
| Metric job không chạy, không có row kết quả | `UNKNOWN_MEASUREMENT_MISSING` |
| Partition không được khám phá | Không thể coi nó là zero expected | `UNKNOWN_PARTITION_INVENTORY` |

Khi mẫu số bằng 0, một tỷ lệ thông thường không xác định. Dùng **trạng thái riêng + chứng cứ**, không tự tính `0/0=100%`.

### 6.3. Nguồn không có manifest

Có thể theo dõi **volume anomaly** bằng baseline theo giờ/ngày/partition nhưng đó là **ước lượng kỳ vọng**, không phải bằng chứng nguồn đã giao đủ 100%. Một decrease 20% so với lịch sử có thể do holiday/business seasonality; cần giữ trạng thái `EXPECTED_ESTIMATED` và mức độ chắc chắn.

## 7. Tỷ lệ lỗi: chỉ số nào và trên tập nào?

Fixture có 980 raw unique events đã được đánh giá:

| Decision | Reason | Số event |
|---|---|---:|
| ACCEPTED | — | 950 |
| QUARANTINED | INVALID_AMOUNT | 10 |
| QUARANTINED | MISSING_MERCHANT | 12 |
| QUARANTINED | REF_MERCHANT_UNKNOWN | 8 |
| PENDING/UNKNOWN | — | 0 |
| **Tổng** | | **980** |

Tỷ lệ lỗi quan sát:

\[
error\_rate
=\frac{10+12+8}{980}
=\frac{30}{980}\approx3.0612\%.
\]

Nếu ngưỡng `≤1%`, **BLOCK**. Mặc dù 950 được accepted, một lỗi tham chiếu nhỏ ở nguồn quyết toán có thể là hard failure kể cả tỷ lệ thấp; **threshold không thay thế critical-rule gates**.

### 7.1. Đếm unique events hay violations?

Một event có thể vi phạm cả amount và merchant, nên:

- `error_affected_events`: số **unique events** có ít nhất một lỗi, không cộng trùng.
- `violation_occurrences`: tổng số lần rule vi phạm.
- `reason_affected_events`: distinct events theo từng reason.
- `critical_event_count`: distinct events vi phạm ít nhất một hard rule.

Nếu một event có ba violations, nó vẫn là **một event lỗi** trong tử số event error rate. Không lấy `SUM(violation_occurrences)/raw_unique` rồi gọi là “tỷ lệ bản ghi lỗi”, vì kết quả thậm chí có thể vượt 100%.

### 7.2. Phải có trạng thái đo khi còn PENDING

Giả sử mới đánh giá 970/980 events, phát hiện 30 lỗi:

- Observed assessed-error rate: `30/970≈3.09%`.
- Evaluation coverage: `970/980≈98.98%`.
- Có **10 unknown decisions**, chưa được tính vào acceptance/error final.

**Không lấy 30/980 làm final error rate** khi 10 events chưa được đánh giá. Nếu consumer cần đủ quyết định, trạng thái **UNKNOWN/NOT_READY** bất kể tỷ lệ quan sát có vẻ tốt.

### 7.3. Tách lỗi theo nguyên nhân và severity

- **Syntax/type/validity:** missing required, sai enum, số âm không hợp lệ.
- **Reference/consistency:** merchant không tồn tại, currency code chưa hiệu lực.
- **Accuracy:** amount lệch sổ cái hoặc mẫu xác minh.
- **Uniqueness:** cùng business event bị ghi lặp.
- **Timeliness:** late beyond policy, consumer publication quá hạn.
- **Access/privacy:** dữ liệu sai tenant hoặc quyền sử dụng.

Một **lỗi PII/cross-tenant** có thể yêu cầu BLOCK dù tổng event error rate thấp hơn 1%. Mỗi reason cần `owner, severity, version, field path, evidence` và policy riêng.

## 8. Phân bố: đếm đủ nhóm và giữ đúng population

Phân bố là **tỷ trọng các giá trị hoặc khoảng giá trị** trong một population đã định nghĩa. Trong fixture, chỉ xét **950 accepted events** có `region_code` hợp lệ:

| Vùng | Baseline accepted (n=10.000) | Current accepted (n=950) |
|---|---:|---:|
| NORTH | 7.000 = 70% | 570 = 60% |
| SOUTH | 3.000 = 30% | 380 = 40% |
| **Tổng** | **10.000** | **950** |

Cần phân biệt:

- **Distribution shift**: tỷ trọng 70/30 → 60/40.
- **Volume change**: tổng 10.000 baseline vs 950 current có thể do **kích thước hai kỳ không tương đương**; PSI dùng tỷ trọng, không dùng số lượng tuyệt đối.
- **New category**: giá trị vùng mới chỉ ở current (ví dụ `CENTRAL`).
- **Missing category**: NULL, empty, unknown label, unseen reference category.
- **Mapping drift**: nguồn đổi cách chuẩn hóa code từ `N` thành `NORTH` khiến histogram có “nhóm mới” giả.

Không bỏ `NULL/UNKNOWN` ra khỏi denominator mà không báo; nếu metric định nghĩa chỉ accepted có region hợp lệ, phải **đo tỷ lệ excluded** và không kết luận population gốc có phân bố tương tự.

### 8.1. Phân bố numeric phải chia bucket ổn định

Với amount, các bin có thể là:

```text
[-∞,0)       negative amounts
[0,1)        zero minor units
[1,100000)
[100000,1000000)
[1000000,+∞)
NULL/INVALID
```

Các bin cần cùng ranh giới và đơn vị **ở baseline và current**. Nếu một bên dùng VND minor units và bên kia USD major units, histogram **không thể so**. Khi có refunds hợp lệ, âm không mặc định invalid; cần business contract.

**Không dùng min/max của mỗi kỳ để chia quantile bins riêng rồi so các tỷ trọng 20%/20%/…**: cách đó khiến cả hai trông giống nhau do buckets tự thay đổi. Hãy pin bin edges theo baseline/policy.

### 8.2. Phân tích theo cohort

So cùng:

- tenant, source, product line/merchant;
- event-time window, cùng giờ trong ngày/thứ trong tuần;
- schema/semantic version;
- currency/unit/reference version;
- validity/accepted policy;
- partitions, producer release/canary cohort.

Nếu source v3 bổ sung một vùng mới, baseline v2 có thể **không còn tương thích**; trước khi bật drift alert cần xác nhận mapping/semantic migration, không gọi mọi thay đổi schema là dữ liệu sai.

## 9. Population Stability Index (PSI) trong ví dụ

Với baseline proportions `p_i` và current proportions `q_i` trên cùng tập buckets:

\[
PSI=\sum_i(q_i-p_i)\ln\left(\frac{q_i}{p_i}\right).
\]

Hai bucket của fixture:

\[
p=(0.70,0.30),\qquad q=(0.60,0.40).
\]

\[
PSI
=(0.60-0.70)\ln(0.60/0.70)
+(0.40-0.30)\ln(0.40/0.30)
\approx0.04418.
\]

PSI bằng 0 khi hai phân bố quan sát giống hệt theo buckets (trong phép tính không suy biến). PSI không chỉ ra **nguyên nhân**, không phải xác suất lỗi, và **không tự chứng minh chất lượng tốt**. Một thay đổi từ 70% xuống 60% là **10 điểm phần trăm**; dù PSI 0,044 dưới threshold minh họa 0,1, owner có thể cần điều tra nếu tác động nghiệp vụ lớn.

### 9.1. Những điều kiện phải kiểm trước PSI

1. **Cùng category/bucket definitions**, chưa đổi mapping/units.
2. **Cùng population semantics** (ví dụ accepted dưới rule tương thích).
3. **Đủ sample**, tránh đánh giá drift trên vài chục bản ghi hiếm.
4. **Baseline đã phê duyệt**, không chứa incident chưa xử lý.
5. **Mọi categories có mặt** trong cả hai tập; zero bins cần policy.
6. **No silent filtering:** theo dõi những event bị loại khỏi distribution.
7. **As-of/finality** đúng thời điểm; không so kỳ tạm với kỳ đã final nếu không cho phép.
8. **Cohort comparability**: seasonal/calendar/producer versions.

### 9.2. Vấn đề xác suất bằng 0

Nếu `p_i=0` và `q_i>0`, `ln(q_i/p_i)` không xác định; nếu `q_i=0` và `p_i>0` tương tự. Có hai hướng:

- **Ghi NEW_CATEGORY / VANISHED_CATEGORY** và trả `PSI_NOT_MEASURABLE`, kích hoạt kiểm taxonomy riêng.
- Dùng smoothing có version (ví dụ pseudo-count 0,5 mỗi bin), **áp đều cả hai**; ghi số bins, cỡ mẫu, phương pháp và không âm thầm đổi ngưỡng.

Không chỉ `COALESCE(PSI,0)` để biến dữ liệu chưa tính được thành PASS. Nếu số categories quá lớn hoặc sample quá ít, dùng thêm **total variation distance, Jensen–Shannon divergence, quantiles và baseline confidence** tùy bài toán; không có một “drift score” đại diện được mọi kiểu sai.

## 10. Baseline: lịch sử nào mới có thể so?

Một baseline cần có **identity và lý do chọn**:

```text
baseline_id = order-region-weekday-v1
source      = ORDER_API
tenant      = T1
population  = accepted unique order events
time_scope  = matched business weekday/hour cohort
rule_version / semantic_version = compatible
approved_by = data-product-owner
valid_from  = 2026-12-01
valid_to    = until next review
sample_size = 10000
categories  = NORTH,SOUTH
quality     = no unresolved blocking incident
```

**Không chọn ngày hôm qua theo thói quen** nếu hôm qua là ngày lễ, source bị sự cố, thay release hoặc calendar biến động. Với dữ liệu theo chu kỳ:

- So cùng **giờ trong ngày** và **ngày trong tuần**.
- Tách **holiday/campaign/payday** khi chúng đổi hành vi thật.
- Ghi **confidence/sample size** và mức độ biến thiên lịch sử.
- Theo dõi baseline drift theo thời gian và review có chủ sở hữu.
- Không cho baseline tự cập nhật qua dữ liệu đang lỗi (**baseline contamination**).

### 10.1. Alert theo tỷ lệ khác với alert theo count

Ở volume lớn, error rate thấp có thể tạo **nhiều bản ghi lỗi tuyệt đối**. Ngược lại, volume quá ít có thể làm tỷ lệ dao động mạnh. Một alert tốt có thể kết hợp:

```text
error_rate > 1%
AND assessed_unique >= 200
OR critical_error_event_count > 0
OR data_missing_from_manifest > 0 at required deadline
```

Đây chỉ là minh họa. Đối với hard failures về quyền hoặc số tiền, **không yêu cầu đủ 200 records** mới cảnh báo. Dùng mẫu số/tối thiểu mẫu theo metric, không “bỏ qua lỗi” khi volume thấp.

## 11. Trạng thái metric quan trọng như giá trị metric

Nếu phép đo chưa chạy hoặc nguồn chưa đủ, **không có số** không đồng nghĩa **số 0**.

| Status | Ý nghĩa | Ứng dụng |
|---|---|---|
| **MEASURED_FINAL** | Đủ evidence cho window/cohort đã chốt | Có thể áp policy threshold |
| **MEASURED_PROVISIONAL** | Window/partition còn cập nhật | Hiển thị tạm, không tự final |
| **NOT_MEASURABLE** | Không có mẫu số/bucket/clock hợp lệ | Không gán rate 0 |
| **UNKNOWN_MANIFEST** | Không xác minh được expected source | Completeness không được gọi PASS |
| **UNKNOWN_DEPENDENCY** | Lookup/reference/monitoring store lỗi | Không thay bằng “không có lỗi” |
| **MISSING_MEASUREMENT** | Không có observation đúng hạn | Heartbeat/monitor incident |
| **NOT_APPLICABLE** | Metric không áp dụng theo contract có version | Không đưa vào mẫu số pass rate |
| **INVALID_OBSERVATION** | Negative count, future-skew, mismatched versions | BLOCK/UNKNOWN tùy severity |
| **EMPTY_VALID** | Có proof expected=0 và raw=0 | Không tính `0/0` thành tỷ lệ |
| **FAILED_POLICY** | Có số đo đáng tin, vượt ngưỡng | WARN/BLOCK theo policy |

**Phép đo `error_rate=0` với `raw_unique=0` và manifest chưa xác minh là sai phương pháp.** Phải báo `UNKNOWN/MISSING` thay vì tạo màu xanh trên dashboard.

### 11.1. Phân biệt monitor failure và data failure

- **Data failure:** pipeline đã được đo đúng và có 30 quarantines.
- **Monitor failure:** job đo metric không chạy, query timeout hoặc data profiler thiếu quyền.
- **Both:** nguồn đang lỗi đồng thời monitor cũng lỗi; không được mất một trong hai reason.

SLO của hệ giám sát nên đo **metric coverage, metric latency, correctness của collector và quy trình backfill metric**; không chỉ đo dữ liệu.

## 12. PostgreSQL 15+: mô hình dữ liệu theo dõi

Các ví dụ sau chạy trên **PostgreSQL 15+ trong schema/database thử nghiệm cô lập**. Không chạy các lệnh seed lên production. Mục tiêu là minh họa **giám sát có mẫu số/phiên bản**; production cần bổ sung RBAC, retention, partitions, lineage, raw hashes thực và nguyên tắc xử lý đồng thời.

### 12.1. Source manifest theo partition

```sql
CREATE TABLE dq_mon_manifest (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    PRIMARY KEY (run_id, partition_id),
    CHECK (window_end > window_start),
    CHECK (expected_unique >= 0)
);
```

**Bảng manifest là evidence cần được nguồn xác nhận**, không phải SQL `COUNT(*)` từ raw tự điền vào `expected_unique`. Nếu source chưa có manifest, cần trạng thái `EXPECTED_ESTIMATED` cùng baseline hoặc `UNKNOWN_MANIFEST`, không tự coi observed chính là expected.

### 12.2. Raw unique, delivery attempts và decisions

```sql
CREATE TABLE dq_mon_raw (
    run_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    region_code TEXT,
    merchant_id TEXT,
    amount_minor NUMERIC(24,0),
    currency_code TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (run_id, event_id)
);

CREATE TABLE dq_mon_delivery (
    run_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, attempt_id),
    FOREIGN KEY (run_id,event_id)
      REFERENCES dq_mon_raw(run_id,event_id)
);

CREATE TABLE dq_mon_decision (
    run_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    reason_code TEXT,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    assessed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id,event_id),
    FOREIGN KEY (run_id,event_id)
      REFERENCES dq_mon_raw(run_id,event_id),
    CHECK (disposition IN ('ACCEPTED','QUARANTINED')),
    CHECK (
      (disposition='ACCEPTED' AND reason_code IS NULL)
      OR
      (disposition='QUARANTINED' AND reason_code IS NOT NULL)
    )
);
```

Bảng `dq_mon_raw` đại diện cho **raw events đã deduplicate đúng identity**. Trước khi nhập nó, source adapter phải kiểm **cùng ID/same hash là retry**, **cùng ID/different payload là conflict**, và không để một lần delivery mới ghi đè raw identity cũ. Fixture giả định đã làm điều này, bảng `dq_mon_delivery` giữ attempt history phục vụ metric retry.

### 12.3. Baseline và metric observations có version

```sql
CREATE TABLE dq_mon_baseline_dist (
    baseline_id TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    category TEXT NOT NULL,
    sample_count BIGINT NOT NULL,
    PRIMARY KEY (baseline_id,metric_name,category),
    CHECK (sample_count >= 0)
);

CREATE TABLE dq_mon_observation (
    run_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    metric_version TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    as_of TIMESTAMPTZ NOT NULL,
    numerator NUMERIC(24,6),
    denominator NUMERIC(24,6),
    observed_value NUMERIC(24,10),
    value_unit TEXT NOT NULL,
    measurement_status TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    baseline_id TEXT,
    evidence_ref TEXT NOT NULL,
    PRIMARY KEY (
        run_id,metric_id,metric_version,
        scope_key,window_start,as_of
    ),
    CHECK (
        measurement_status IN (
            'MEASURED_FINAL','MEASURED_PROVISIONAL',
            'NOT_MEASURABLE','UNKNOWN_MANIFEST',
            'UNKNOWN_DEPENDENCY','MISSING_MEASUREMENT',
            'NOT_APPLICABLE','INVALID_OBSERVATION',
            'EMPTY_VALID','FAILED_POLICY'
        )
    ),
    CHECK (window_end > window_start)
);
```

Bảng observation này chỉ là **mô hình tối thiểu**, chưa bao gồm duyệt policy/owner, source partition inventory, status transition history hoặc alert incidents. Không được lưu một rate với denominator 0 và vẫn gắn `MEASURED_FINAL`. Measurement phải có **transactional or versioned snapshots**, tránh collector chạy giữa lúc source manifest thay đổi.

## 13. PostgreSQL: tạo fixture theo quy tắc rõ ràng

### 13.1. Manifest cho hai phân vùng

```sql
INSERT INTO dq_mon_manifest (
    run_id,tenant_id,source_system,source_snapshot_id,
    partition_id,window_start,window_end,
    expected_unique,manifest_closed,manifest_verified
)
VALUES
(
    'monitor-W0-r1','T1','ORDER_API','source-W0-v1',
    'P0','2026-12-10T10:00:00Z','2026-12-10T10:10:00Z',
    500,TRUE,TRUE
),
(
    'monitor-W0-r1','T1','ORDER_API','source-W0-v1',
    'P1','2026-12-10T10:00:00Z','2026-12-10T10:10:00Z',
    500,TRUE,TRUE
);
```

### 13.2. Tạo 980 unique events, fixed event time

Thay vì liệt kê 980 dòng thủ công, dùng `generate_series`. Trong P0, event cuối có `event_at=10:09:40`; trong P1, event cuối `10:07:20`. Các timestamp được tạo bằng số giây nguyên, không dùng `NOW()` nên test tái lập.

```sql
WITH numbered AS (
    SELECT GENERATE_SERIES(1,980) AS i
),
with_event_time AS (
    SELECT
        i,
        CASE
          WHEN i <= 500 THEN 'P0'
          ELSE 'P1'
        END AS partition_id,
        TIMESTAMPTZ '2026-12-10T10:00:00Z'
        + (
            CASE
              WHEN i <= 500
                THEN FLOOR(((i-1)::NUMERIC*580)/499)
              ELSE
                FLOOR(((i-501)::NUMERIC*440)/479)
            END
          ) * INTERVAL '1 second' AS event_at
    FROM numbered
)
INSERT INTO dq_mon_raw (
    run_id,event_id,partition_id,event_at,
    received_at,region_code,merchant_id,
    amount_minor,currency_code,payload_fingerprint
)
SELECT
    'monitor-W0-r1',
    'E' || LPAD(i::TEXT,4,'0'),
    partition_id,
    event_at,
    event_at + INTERVAL '20 seconds',
    CASE WHEN i <= 570 THEN 'NORTH'
         ELSE 'SOUTH' END,
    CASE
      WHEN i BETWEEN 961 AND 972 THEN NULL
      WHEN i BETWEEN 973 AND 980 THEN 'M999'
      ELSE 'M01'
    END,
    CASE WHEN i BETWEEN 951 AND 960 THEN -100
         ELSE 10000 END,
    'VND',
    'fixture-h-' || i::TEXT
FROM with_event_time;
```

**Phép tính thời gian:**

- P0: với `i=500`, `FLOOR(499×580/499)=580s` → `10:09:40`.
- P1: với `i=980`, `FLOOR(479×440/479)=440s` → `10:07:20`.
- Event đều trong `[10:00,10:10)`.
- `amount_minor=-100` là **dữ liệu invalid cố ý** ở E0951–E0960; raw store phải giữ chứng cứ lỗi, không tự loại trong lúc đo raw volume.

### 13.3. Thêm 980 lần giao đầu và 25 retries giống payload

```sql
INSERT INTO dq_mon_delivery (
    run_id,attempt_id,event_id,partition_id,
    payload_fingerprint,received_at
)
SELECT
    run_id,'D-' || event_id,
    event_id,partition_id,payload_fingerprint,received_at
FROM dq_mon_raw
WHERE run_id='monitor-W0-r1';

INSERT INTO dq_mon_delivery (
    run_id,attempt_id,event_id,partition_id,
    payload_fingerprint,received_at
)
SELECT
    run_id,'R-' || event_id,
    event_id,partition_id,payload_fingerprint,
    received_at + INTERVAL '4 minutes'
FROM dq_mon_raw
WHERE run_id='monitor-W0-r1'
  AND SUBSTRING(event_id FROM 2)::INT BETWEEN 1 AND 25;
```

Expected `980+25=1005 attempts`. Retry timestamp muộn hơn **không** làm event time mới hơn và không làm tăng `raw_unique`. Trong sản xuất, attempts có thể chứa payload conflicts; không dùng `DISTINCT ON` tùy tiện để che chúng.

### 13.4. Ghi decisions vào fixture và baseline

```sql
INSERT INTO dq_mon_decision (
    run_id,event_id,disposition,reason_code,
    rule_version,reference_version,assessed_at
)
SELECT
    run_id,event_id,
    CASE
      WHEN SUBSTRING(event_id FROM 2)::INT <= 950
        THEN 'ACCEPTED'
      ELSE 'QUARANTINED'
    END,
    CASE
      WHEN SUBSTRING(event_id FROM 2)::INT BETWEEN 951 AND 960
        THEN 'INVALID_AMOUNT'
      WHEN SUBSTRING(event_id FROM 2)::INT BETWEEN 961 AND 972
        THEN 'MISSING_MERCHANT'
      WHEN SUBSTRING(event_id FROM 2)::INT BETWEEN 973 AND 980
        THEN 'REF_MERCHANT_UNKNOWN'
      ELSE NULL
    END,
    'dq-order-v4','merchant-ref-v1',
    '2026-12-10T10:14:30Z'::TIMESTAMPTZ
FROM dq_mon_raw
WHERE run_id='monitor-W0-r1';

INSERT INTO dq_mon_baseline_dist
VALUES
('base-orders-weekday-v1','accepted_region','NORTH',7000),
('base-orders-weekday-v1','accepted_region','SOUTH',3000);
```

Ở đây seed decisions **để minh họa monitor queries**; chúng là **fixture mô phỏng**, không phải cách chạy integration test của quality evaluator. Nếu đang kiểm thử một pipeline thật, phải để **pipeline tự tạo actual decisions**, còn expected oracle nằm trong test fixture độc lập.

## 14. SQL: kiểm volume bằng manifest thay vì deliveries

### 14.1. Đếm từng partition, không bỏ partition không có event

```sql
WITH observed AS (
    SELECT
        run_id,partition_id,
        COUNT(*) AS raw_unique,
        MAX(event_at) AS latest_event_at,
        MAX(received_at) AS latest_received_at
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
    GROUP BY run_id,partition_id
)
SELECT
    m.partition_id,
    m.expected_unique,
    COALESCE(o.raw_unique,0) AS raw_unique,
    m.manifest_closed,m.manifest_verified,
    CASE
      WHEN NOT m.manifest_closed
        OR NOT m.manifest_verified
          THEN 'UNKNOWN_MANIFEST'
      WHEN m.expected_unique=0 AND
           COALESCE(o.raw_unique,0)=0
          THEN 'EMPTY_VALID'
      WHEN m.expected_unique=0
          THEN 'BLOCK_UNEXPECTED_EVENTS'
      WHEN COALESCE(o.raw_unique,0)::NUMERIC
           / NULLIF(m.expected_unique,0) < 0.99
          THEN 'BLOCK_VOLUME'
      ELSE 'PASS_VOLUME'
    END AS volume_gate,
    CASE WHEN m.expected_unique>0
      THEN ROUND(
        COALESCE(o.raw_unique,0)::NUMERIC
        / m.expected_unique,4
      )
      ELSE NULL END AS receipt_coverage
FROM dq_mon_manifest AS m
LEFT JOIN observed AS o
  ON o.run_id=m.run_id
 AND o.partition_id=m.partition_id
WHERE m.run_id='monitor-W0-r1'
ORDER BY m.partition_id;
```

Expected:

```text
P0  expected 500 observed 500 coverage 1.0000 PASS_VOLUME
P1  expected 500 observed 480 coverage 0.9600 BLOCK_VOLUME
```

**Bẫy:** Nếu partition P2 đáng lẽ phải có nhưng **không tồn tại trong manifest**, phép `LEFT JOIN` vẫn không thấy nó. Cần có **source partition inventory/owner-approved expected partition set**, rồi đối soát `inventory↔manifest↔raw`. Manifest được đánh dấu verified trong fixture là giả định bài học.

### 14.2. Coverage toàn nguồn

```sql
WITH raw_counts AS (
    SELECT run_id,partition_id,COUNT(*) AS n
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
    GROUP BY run_id,partition_id
)
SELECT
    SUM(m.expected_unique) AS expected_unique,
    SUM(COALESCE(r.n,0)) AS observed_unique,
    ROUND(
      SUM(COALESCE(r.n,0))::NUMERIC
        / NULLIF(SUM(m.expected_unique),0),4
    ) AS source_receipt_coverage
FROM dq_mon_manifest AS m
LEFT JOIN raw_counts AS r
  ON r.run_id=m.run_id
 AND r.partition_id=m.partition_id
WHERE m.run_id='monitor-W0-r1'
  AND m.manifest_closed
  AND m.manifest_verified;
```

Trả `expected=1000`, `observed=980`, `coverage=0.9800`. **Query này chỉ hợp lệ sau khi xác nhận mọi partitions bắt buộc đều có manifest đã verified.** Mệnh đề WHERE lọc manifest chưa verified sẽ **làm co mẫu số**, vì thế không được chạy nó làm gate độc lập nếu nguồn có manifest thiếu/chưa chốt. Một gate production phải so **số rows verified = số rows expected** và chặn `UNKNOWN_MANIFEST` trước.

## 15. SQL: freshness và kiểm đồng hồ trên từng partition

### 15.1. Event freshness lúc as-of cố định

```sql
WITH params AS (
    SELECT TIMESTAMPTZ
      '2026-12-10T10:15:00Z' AS as_of,
      360::NUMERIC AS max_age_seconds
),
latest AS (
    SELECT
        run_id,partition_id,
        MAX(event_at) AS latest_event_at,
        MAX(received_at) AS latest_received_at
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
    GROUP BY run_id,partition_id
)
SELECT
    m.partition_id,
    l.latest_event_at,
    l.latest_received_at,
    ROUND(EXTRACT(
      EPOCH FROM (p.as_of-l.latest_event_at)
    )) AS event_age_seconds,
    ROUND(EXTRACT(
      EPOCH FROM (p.as_of-l.latest_received_at)
    )) AS arrival_age_seconds,
    CASE
      WHEN NOT m.manifest_verified
        OR NOT m.manifest_closed
          THEN 'UNKNOWN_MANIFEST'
      WHEN l.latest_event_at IS NULL
          THEN 'NOT_MEASURABLE_NO_EVENTS'
      WHEN l.latest_event_at > p.as_of
          + INTERVAL '30 seconds'
          THEN 'BLOCK_CLOCK_SKEW'
      WHEN l.latest_event_at > p.as_of
          THEN 'INVALID_NEGATIVE_AGE'
      WHEN EXTRACT(
        EPOCH FROM (p.as_of-l.latest_event_at)
      ) > p.max_age_seconds
          THEN 'BLOCK_STALE_PARTITION'
      ELSE 'PASS_FRESHNESS'
    END AS freshness_gate
FROM dq_mon_manifest AS m
CROSS JOIN params AS p
LEFT JOIN latest AS l
  ON l.run_id=m.run_id
 AND l.partition_id=m.partition_id
WHERE m.run_id='monitor-W0-r1'
ORDER BY m.partition_id;
```

Expected: P0 `event_age=320s PASS`, P1 `event_age=460s BLOCK`. Arrival ages tương ứng **300s** và **440s**, vì fixture giả định nhận 20 giây sau event. Đây là hai phép đo khác nhau; đừng ghi `arrival_age=event_age`.

**Lưu ý:** Một sự kiện có event time tương lai nhưng nằm trong mức “cho phép skew” vẫn tạo age âm; ví dụ này trả `INVALID_NEGATIVE_AGE` để yêu cầu cách xử lý rõ. Production có thể chọn WARN theo policy nhưng không tự biến thành 0.

### 15.2. Vì sao `MAX` toàn nguồn che vấn đề?

```sql
SELECT
    MAX(event_at) AS global_latest_event,
    EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
        - MAX(event_at)
    )) AS global_freshness_seconds
FROM dq_mon_raw
WHERE run_id='monitor-W0-r1';
```

Trả `global_freshness_seconds=320`, **PASS** nếu chỉ so 360s. **Nhưng P1 quá hạn 460s.** Báo cả `max_partition_age`, `stale_partition_count` và `critical_partition_list`; không lấy một global max để quyết định consumer READY.

### 15.3. Kiểm sự kiện sai phạm vi hoặc tương lai

```sql
SELECT
    r.event_id,r.partition_id,r.event_at,r.received_at,
    m.window_start,m.window_end
FROM dq_mon_raw AS r
JOIN dq_mon_manifest AS m
  ON m.run_id=r.run_id
 AND m.partition_id=r.partition_id
WHERE r.run_id='monitor-W0-r1'
  AND (
    r.event_at < m.window_start
    OR r.event_at >= m.window_end
    OR r.event_at >
       TIMESTAMPTZ '2026-12-10T10:15:00Z'
       + INTERVAL '30 seconds'
  );
```

Fixture kỳ vọng **0 hàng**. Nếu có event ngoài window hoặc quá xa tương lai, phải gắn **invalid time/source scope reason**, không để nó làm đẹp freshness. Kiểm này chưa chứng minh watermark/source-lateness policy — cần metric progress riêng.

## 16. SQL: retries, raw→decisions và tỷ lệ lỗi

### 16.1. Đếm retries giống và conflicting fingerprints

```sql
WITH per_event AS (
    SELECT
      run_id,event_id,
      COUNT(*) AS attempts,
      COUNT(DISTINCT payload_fingerprint) AS hash_variants
    FROM dq_mon_delivery
    WHERE run_id='monitor-W0-r1'
    GROUP BY run_id,event_id
)
SELECT
    SUM(attempts) AS delivery_attempts,
    COUNT(*) AS unique_event_ids,
    SUM(attempts-1) AS extra_attempts,
    COUNT(*) FILTER (
      WHERE hash_variants>1
    ) AS conflicting_event_ids,
    ROUND(
      SUM(attempts-1)::NUMERIC
       / NULLIF(SUM(attempts),0),4
    ) AS duplicate_attempt_share
FROM per_event;
```

Expected `1005 attempts, 980 unique, 25 retries, 0 conflicts`, `25/1005≈0.02488=2.488%`. Điều này **không phải tỷ lệ business duplicates**. Source delivery log có cùng ID/hash nhưng metadata typed bất nhất phải được kiểm raw identity contract, không chỉ nhìn một nhãn hash test.

### 16.2. Đối soát đủ decisions theo raw keys

```sql
WITH raw AS (
    SELECT run_id,event_id
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
),
decisions AS (
    SELECT run_id,event_id,disposition,reason_code
    FROM dq_mon_decision
    WHERE run_id='monitor-W0-r1'
),
paired AS (
    SELECT
        COALESCE(r.event_id,d.event_id) AS event_id,
        CASE
          WHEN r.event_id IS NULL
            THEN 'DECISION_WITHOUT_RAW'
          WHEN d.event_id IS NULL
            THEN 'RAW_WITHOUT_DECISION'
          WHEN d.disposition='QUARANTINED'
            THEN 'QUARANTINED'
          WHEN d.disposition='ACCEPTED'
            THEN 'ACCEPTED'
          ELSE 'UNKNOWN_DECISION'
        END AS quality_state
    FROM raw r FULL OUTER JOIN decisions d
      ON d.run_id=r.run_id AND d.event_id=r.event_id
)
SELECT quality_state,COUNT(*) AS unique_events
FROM paired
GROUP BY quality_state
ORDER BY quality_state;
```

Expected `ACCEPTED=950`, `QUARANTINED=30`, không có missing/extra/unknown. **Không chỉ so tổng rows**: một raw E0960 mất decision và một decision extra E9999 có thể triệt tiêu về count.

### 16.3. Tỷ lệ lỗi và lý do

```sql
WITH observed AS (
    SELECT
        COUNT(*) AS raw_unique
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
),
decisions AS (
    SELECT
        COUNT(*) AS assessed_unique,
        COUNT(*) FILTER (
          WHERE disposition='ACCEPTED'
        ) AS accepted_unique,
        COUNT(*) FILTER (
          WHERE disposition='QUARANTINED'
        ) AS quarantined_unique
    FROM dq_mon_decision
    WHERE run_id='monitor-W0-r1'
)
SELECT
    o.raw_unique,d.assessed_unique,
    d.accepted_unique,d.quarantined_unique,
    ROUND(
      d.quarantined_unique::NUMERIC
      / NULLIF(d.assessed_unique,0),6
    ) AS observed_error_rate,
    ROUND(
      d.assessed_unique::NUMERIC
      / NULLIF(o.raw_unique,0),6
    ) AS decision_coverage,
    CASE
      WHEN d.assessed_unique<>o.raw_unique
        THEN 'UNKNOWN_INCOMPLETE_EVALUATION'
      WHEN d.assessed_unique=0
        THEN 'NOT_MEASURABLE_EMPTY'
      WHEN d.quarantined_unique::NUMERIC
           / d.assessed_unique > 0.01
        THEN 'BLOCK_ERROR_RATE'
      ELSE 'PASS_ERROR_RATE'
    END AS error_gate
FROM observed o CROSS JOIN decisions d;
```

Kết quả `30/980≈0.030612` (3,0612%), `decision coverage=1`, `BLOCK_ERROR_RATE`.

**Cảnh báo:** `COUNT(*)` trong decisions chỉ đủ khi bảng có uniqueness constraint và không có extra keys; **phải kết hợp phép kiểm FULL OUTER JOIN ở mục 16.2** để loại trường hợp count bằng nhưng population khác. Tỷ lệ trên events đã quan sát vẫn không nói gì về 20 expected events chưa tới.

### 16.4. Drill-down reason/partition mà không lộ dữ liệu

```sql
SELECT
    r.partition_id,
    d.reason_code,
    COUNT(*) AS error_unique_events
FROM dq_mon_decision d
JOIN dq_mon_raw r
  ON r.run_id=d.run_id AND r.event_id=d.event_id
WHERE d.run_id='monitor-W0-r1'
  AND d.disposition='QUARANTINED'
GROUP BY r.partition_id,d.reason_code
ORDER BY r.partition_id,d.reason_code;
```

Expected tất cả 30 errors ở **P1**:

```text
P1 INVALID_AMOUNT       10
P1 MISSING_MERCHANT     12
P1 REF_MERCHANT_UNKNOWN  8
```

Dashboard có thể hiển thị counts/reasons và **restricted event-key drill-down**, nhưng không nên in PII, raw payload hoặc token vào logs/alert body.

## 17. SQL: phân bố accepted và PSI theo baseline

### 17.1. Đếm accepted theo vùng

```sql
SELECT
    r.region_code,
    COUNT(*) AS accepted_unique
FROM dq_mon_raw r
JOIN dq_mon_decision d
  ON d.run_id=r.run_id AND d.event_id=r.event_id
WHERE r.run_id='monitor-W0-r1'
  AND d.disposition='ACCEPTED'
GROUP BY r.region_code
ORDER BY r.region_code;
```

Kỳ vọng `NORTH=570, SOUTH=380`. Region code là một field giả định **đã chuẩn hóa**; nếu real source có `north/NORTH/N`, phải kiểm data mapping theo semantic version trước khi kết luận drift.

### 17.2. PSI với cặp category có xác suất dương

```sql
WITH baseline AS (
    SELECT
      category,
      sample_count::NUMERIC AS n
    FROM dq_mon_baseline_dist
    WHERE baseline_id='base-orders-weekday-v1'
      AND metric_name='accepted_region'
),
current_dist AS (
    SELECT
      r.region_code AS category,
      COUNT(*)::NUMERIC AS n
    FROM dq_mon_raw r
    JOIN dq_mon_decision d
      ON d.run_id=r.run_id AND d.event_id=r.event_id
    WHERE r.run_id='monitor-W0-r1'
      AND d.disposition='ACCEPTED'
    GROUP BY r.region_code
),
bins AS (
    SELECT
      COALESCE(b.category,c.category) AS category,
      COALESCE(b.n,0) AS baseline_count,
      COALESCE(c.n,0) AS current_count
    FROM baseline b FULL OUTER JOIN current_dist c
      ON c.category=b.category
),
proportions AS (
    SELECT
      category,
      baseline_count / NULLIF(
        SUM(baseline_count) OVER (),0
      ) AS p,
      current_count / NULLIF(
        SUM(current_count) OVER (),0
      ) AS q
    FROM bins
)
SELECT
    category,p AS baseline_share,
    q AS current_share,
    CASE
      WHEN p>0 AND q>0
        THEN (q-p)*LN(q/p)
      ELSE NULL
    END AS psi_component
FROM proportions
ORDER BY category;
```

Kết quả:

| Category | `p` | `q` | `PSI component` |
|---|---:|---:|---:|
| NORTH | 0,70 | 0,60 | ≈ 0,015415 |
| SOUTH | 0,30 | 0,40 | ≈ 0,028768 |
| **Tổng PSI** | | | **≈ 0,044183** |

Để lấy tổng, **chỉ SUM khi mọi components đo được**, sample đủ và categories hợp lệ. Nếu có `NULL` do zero bin, thiếu baseline hoặc tổng mẫu 0, trả `NOT_MEASURABLE_ZERO_BIN`; đừng dùng `SUM` bỏ qua NULL rồi công bố tổng PSI thiếu category.

### 17.3. Trường hợp category mới

Nếu current xuất hiện `CENTRAL` nhưng baseline không có, full outer join sinh `p=0,q>0`. Đây là **NEW_CATEGORY**, phải xem data taxonomy/reference và policy. Nếu approval cho phép category mới, cần đổi baseline/version hoặc smoothing nhất quán; không xóa CENTRAL để phép đo trở thành PASS.

### 17.4. PSI thấp vẫn phải xem biến động theo nhóm

Trong fixture, NORTH giảm **10 điểm phần trăm**, SOUTH tăng **10 điểm phần trăm**, trong khi PSI 0,044 vẫn dưới ngưỡng ví dụ 0,1. Một merchant lớn chuyển vùng hoặc mapping bị lỗi có thể tác động quan trọng. Nên báo:

- Absolute share change (percentage points).
- Counts hiện tại và baseline sample sizes.
- PSI nếu đo được.
- New/vanished categories.
- Nhóm/partition/source có thay đổi đột biến.
- Kết quả key-level/source reference checks.

**PSI chỉ là một tín hiệu**, không phải quyết định tự động cho mọi consumer.

## 18. SQL: tóm tắt gate mà không lấy trung bình

Có thể tính riêng các bằng chứng cốt lõi rồi ghép trong policy engine. Truy vấn dưới minh họa **ba hard gates** ở fixture: source coverage, partition freshness và error rate. Nó **giả định manifest đã xác minh** và FULL OUTER key consistency đã PASS; production cần kiểm hai điều đó trước.

```sql
WITH coverage AS (
    SELECT
      SUM(m.expected_unique)::NUMERIC AS expected_n,
      SUM(COALESCE(r.n,0))::NUMERIC AS observed_n
    FROM dq_mon_manifest m
    LEFT JOIN (
      SELECT run_id,partition_id,COUNT(*) AS n
      FROM dq_mon_raw
      WHERE run_id='monitor-W0-r1'
      GROUP BY run_id,partition_id
    ) r
      ON r.run_id=m.run_id
     AND r.partition_id=m.partition_id
    WHERE m.run_id='monitor-W0-r1'
),
ages AS (
    SELECT
      m.partition_id,
      EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
        - MAX(r.event_at)
      )) AS age_seconds
    FROM dq_mon_manifest m
    LEFT JOIN dq_mon_raw r
      ON r.run_id=m.run_id
     AND r.partition_id=m.partition_id
    WHERE m.run_id='monitor-W0-r1'
    GROUP BY m.partition_id
),
errors AS (
    SELECT
      COUNT(*)::NUMERIC AS n,
      COUNT(*) FILTER (
        WHERE disposition='QUARANTINED'
      )::NUMERIC AS bad_n
    FROM dq_mon_decision
    WHERE run_id='monitor-W0-r1'
)
SELECT
    ROUND(
      c.observed_n/NULLIF(c.expected_n,0),4
    ) AS receipt_coverage,
    (SELECT MAX(age_seconds) FROM ages)
      AS worst_partition_freshness_seconds,
    ROUND(
      e.bad_n/NULLIF(e.n,0),6
    ) AS observed_error_rate,
    CASE
      WHEN c.expected_n IS NULL
        OR c.expected_n=0
        OR e.n=0
        OR (SELECT COUNT(*) FROM ages
            WHERE age_seconds IS NULL)>0
        THEN 'UNKNOWN'
      WHEN c.observed_n/c.expected_n < 0.99
        OR (SELECT MAX(age_seconds) FROM ages)>360
        OR e.bad_n/e.n>0.01
        THEN 'BLOCK'
      ELSE 'PASS_CRITICAL_METRICS'
    END AS metric_gate
FROM coverage c CROSS JOIN errors e;
```

Kỳ vọng: `receipt_coverage=0.98`, `worst_partition_age=460`, `observed_error_rate≈0.030612`, `metric_gate=BLOCK`.

**Không dùng truy vấn này như toàn bộ production release gate.** Nó chưa bảo đảm manifest/partition inventory thực sự final, source schema, identity hashes, reference health, consumer publication/authorization hoặc absence of extra decision keys. Các preflight điều kiện đó là **hard gates song song**. Nếu thiếu measurement thay vì zero, phải trả UNKNOWN/BLOCK theo policy.

## 19. Java 17+: một bộ tổng hợp monitoring có trạng thái

Đoạn Java dưới chạy trên **dữ liệu metric đã xác minh** do collector cung cấp. Nó không truy cập PostgreSQL, không tự xác minh source manifest hoặc thực hiện publication. Mục đích là minh họa **tính toán đúng mẫu số**, **PSI theo bins** và **không bù hard failures bằng drift score đẹp**.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class DataQualityMonitoringGate {
    private static final MathContext MC = MathContext.DECIMAL64;

    record PartitionEvidence(
        String partitionId,
        long expectedUnique,
        long observedUnique,
        Instant latestEventAt,
        boolean manifestClosed,
        boolean manifestVerified
    ) {}

    record Decisions(
        long accepted,
        long quarantined,
        long pending,
        long observedRawUnique
    ) {}

    record CategoryBin(
        String category,
        long baselineCount,
        long currentCount
    ) {}

    record Finding(
        String code,
        String scope,
        String detail
    ) {}

    record Result(
        String status,
        BigDecimal receiptCoverage,
        BigDecimal observedErrorRate,
        Double distributionPsi,
        long worstPartitionAgeSeconds,
        List<Finding> findings
    ) {}

    private static BigDecimal ratio(long n,long d) {
        if (n < 0 || d <= 0)
            throw new IllegalArgumentException(
                "Invalid numerator/denominator"
            );
        return BigDecimal.valueOf(n)
                .divide(BigDecimal.valueOf(d), MC);
    }

    private static double psi(List<CategoryBin> bins) {
        long baseTotal=0, currentTotal=0;
        for (CategoryBin b : bins) {
            if (b.baselineCount()<0 || b.currentCount()<0)
                throw new IllegalArgumentException(
                    "Negative distribution counts"
                );
            baseTotal=Math.addExact(baseTotal,b.baselineCount());
            currentTotal=Math.addExact(
                currentTotal,b.currentCount()
            );
        }
        if (baseTotal==0 || currentTotal==0)
            throw new IllegalArgumentException(
                "Empty distribution sample"
            );

        double sum=0.0;
        for (CategoryBin b : bins) {
            if (b.baselineCount()==0
                    || b.currentCount()==0)
                throw new IllegalArgumentException(
                    "Zero bin requires explicit policy"
                );
            double p=(double)b.baselineCount()/baseTotal;
            double q=(double)b.currentCount()/currentTotal;
            sum += (q-p)*Math.log(q/p);
        }
        return sum;
    }

    public static Result assess(
            Instant asOf,
            List<PartitionEvidence> partitions,
            Decisions decisions,
            List<CategoryBin> distribution
    ) {
        List<Finding> findings=new ArrayList<>();
        boolean critical=false;
        boolean unknown=false;
        long expected=0, observed=0;
        long worstAge=Long.MIN_VALUE;

        if (partitions.isEmpty()) {
            return new Result(
                "UNKNOWN",null,null,null,-1L,
                List.of(new Finding(
                    "MISSING_PARTITION_INVENTORY","SOURCE",
                    "Expected partition set not provided"
                ))
            );
        }

        for (PartitionEvidence p : partitions) {
            if (p.expectedUnique()<0 || p.observedUnique()<0) {
                unknown=true;
                findings.add(new Finding(
                    "INVALID_VOLUME_OBSERVATION",
                    p.partitionId(),"Negative count"
                ));
                continue;
            }
            expected=Math.addExact(expected,p.expectedUnique());
            observed=Math.addExact(observed,p.observedUnique());

            if (!p.manifestClosed() || !p.manifestVerified()) {
                unknown=true;
                findings.add(new Finding(
                    "UNKNOWN_MANIFEST",p.partitionId(),
                    "Source manifest not verified"
                ));
            }

            if (p.latestEventAt()==null) {
                unknown=true;
                findings.add(new Finding(
                    "NO_FRESHNESS_MEASUREMENT",
                    p.partitionId(),"No latest event time"
                ));
                continue;
            }
            long age=Duration.between(
                p.latestEventAt(),asOf
            ).getSeconds();

            if (age < 0) {
                critical=true;
                findings.add(new Finding(
                    "INVALID_FUTURE_EVENT_TIME",
                    p.partitionId(),"Negative event age"
                ));
            } else {
                worstAge=Math.max(worstAge,age);
                if (age > 360) {
                    critical=true;
                    findings.add(new Finding(
                        "STALE_PARTITION",p.partitionId(),
                        "Event age seconds="+age
                    ));
                }
            }

            if (p.expectedUnique()>0
                    && ratio(p.observedUnique(),
                             p.expectedUnique())
                    .compareTo(new BigDecimal("0.99"))<0) {
                critical=true;
                findings.add(new Finding(
                    "PARTITION_VOLUME_DEFICIT",
                    p.partitionId(),"Observed below 99%"
                ));
            }
        }

        BigDecimal coverage=null;
        if (expected>0) {
            coverage=ratio(observed,expected);
            if (coverage.compareTo(
                    new BigDecimal("0.99"))<0) {
                critical=true;
                findings.add(new Finding(
                    "SOURCE_VOLUME_DEFICIT","SOURCE",
                    "Observed below 99% overall"
                ));
            }
        } else {
            unknown=true;
            findings.add(new Finding(
                "NO_EXPECTED_SOURCE_POPULATION","SOURCE",
                "Zero/unknown denominator needs policy"
            ));
        }

        BigDecimal errors=null;
        long classified;
        try {
            classified=Math.addExact(
                Math.addExact(
                    decisions.accepted(),decisions.quarantined()
                ),decisions.pending()
            );
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                "Overflow in decision counts",ex
            );
        }
        if (classified!=decisions.observedRawUnique()
                || decisions.observedRawUnique()!=observed
                || decisions.pending()>0
                || decisions.accepted()<0
                || decisions.quarantined()<0
                || decisions.pending()<0) {
            unknown=true;
            findings.add(new Finding(
                "DECISION_COVERAGE_UNKNOWN","SOURCE",
                "Raw and terminal decision counts differ"
            ));
        } else if (classified>0) {
            errors=ratio(decisions.quarantined(),classified);
            if (errors.compareTo(
                    new BigDecimal("0.01"))>0) {
                critical=true;
                findings.add(new Finding(
                    "ERROR_RATE_EXCEEDED","SOURCE",
                    "More than 1% quarantined"
                ));
            }
        } else {
            unknown=true;
        }

        Double drift=null;
        try {
            drift=psi(distribution);
            if (drift>0.10) {
                findings.add(new Finding(
                    "DISTRIBUTION_DRIFT_WARN","REGION",
                    "PSI exceeds example warning policy"
                ));
            }
        } catch (IllegalArgumentException ex) {
            unknown=true;
            findings.add(new Finding(
                "PSI_NOT_MEASURABLE","REGION",
                "Baseline/bins require review"
            ));
        }

        // Critical failure dominates unknown; retain all reasons.
        String status=critical ? "BLOCK"
            : unknown ? "UNKNOWN" : "PASS";
        return new Result(
            status,coverage,errors,drift,
            worstAge==Long.MIN_VALUE ? -1L : worstAge,
            List.copyOf(findings)
        );
    }

    public static void main(String[] args) {
        Instant asOf=Instant.parse(
            "2026-12-10T10:15:00Z"
        );
        List<PartitionEvidence> partitions=List.of(
            new PartitionEvidence(
                "P0",500,500,
                Instant.parse("2026-12-10T10:09:40Z"),
                true,true
            ),
            new PartitionEvidence(
                "P1",500,480,
                Instant.parse("2026-12-10T10:07:20Z"),
                true,true
            )
        );
        Decisions decisions=new Decisions(950,30,0,980);
        List<CategoryBin> region=List.of(
            new CategoryBin("NORTH",7000,570),
            new CategoryBin("SOUTH",3000,380)
        );

        Result result=assess(
            asOf,partitions,decisions,region
        );

        System.out.println(result.status());
        // BLOCK
        System.out.println(result.receiptCoverage());
        // 0.98
        System.out.println(result.observedErrorRate());
        // approximately 0.0306122449
        System.out.println(result.worstPartitionAgeSeconds());
        // 460
        System.out.println(result.distributionPsi());
        // approximately 0.04418
        for (Finding finding : result.findings())
            System.out.println(finding);

        if (!"BLOCK".equals(result.status()))
            throw new AssertionError(
                "Fixture must block overall readiness"
            );
        if (result.worstPartitionAgeSeconds()!=460)
            throw new AssertionError(
                "Worst partition age mismatch"
            );
        if (result.receiptCoverage().compareTo(
                new BigDecimal("0.98"))!=0)
            throw new AssertionError(
                "Source coverage mismatch"
            );
        if (result.observedErrorRate().compareTo(
                new BigDecimal("0.01"))<=0)
            throw new AssertionError(
                "Error threshold must be exceeded"
            );
        if (Math.abs(
                result.distributionPsi()-0.04418)>0.001)
            throw new AssertionError(
                "Distribution drift calculation mismatch"
            );
    }
}
```

### 19.1. Điểm mạnh và giới hạn của Java minh họa

- `BigDecimal` dùng cho **các tỷ lệ**, còn PSI dùng `double` vì có logarithm; khi báo PSI cần precision và phương pháp smoothing rõ. **Không dùng double cho số tiền**.
- Input `observedUnique`, `expectedUnique`, `decision counts` là **evidence do hệ thống khác cung cấp**, không chứng minh tính đúng bằng chính code này. Production cần key-level reconciliation, manifest verification và chống conflict.
- Mã coi mọi partition được truyền vào là tập inventory đầy đủ; production phải đối soát **expected partitions** từ nguồn có thẩm quyền.
- Trường hợp expected=0 được báo UNKNOWN trong ví dụ; có thể thành `EMPTY_VALID` nếu có bằng chứng source expected=0 và lịch/cadence hợp lệ.
- `worstAge` theo seconds nguyên, không tự round để biến một event quá hạn 360,5s thành 360s trong gate có độ chính xác nhỏ hơn giây. Production nên dùng Duration precise hoặc timestamps trực tiếp.
- Không có persistence, cache, alert dedup, auth, RBAC hay incident workflow; chúng nằm ngoài logic tính toán thuần.
- Nếu vừa có hard failures vừa có evidence thiếu, status cuối BLOCK nhưng vẫn giữ reason UNKNOWN; không dùng một trạng thái tổng để xóa evidence chưa có.
- PSI zero bins ném lỗi vì chưa có smoothing policy, **không tự gán PSI=0**.
- Version/threshold trong code là ví dụ; production cần **policy registry**, owner và effective dates, không hard-code không kiểm soát.

## 20. Dashboard: nhìn từ tổng quan xuống bằng chứng

Một dashboard hữu ích có **ba lớp** thay vì một con số duy nhất.

### 20.1. Lớp tổng quan cho consumer

Hiển thị:

```text
Dataset: order_events
Source: ORDER_API, Tenant: T1
Window: 10:00-10:10 UTC
As-of: 10:15 UTC
Policy: mon-policy-v1
Manifest: VERIFIED, CLOSED
Overall gate: BLOCK

Source receipt: 980 / 1000 = 98%         BLOCK
Critical freshness: P1 460s > 360s     BLOCK
Observed errors: 30 / 980 = 3.06%       BLOCK
Accepted region PSI: 0.04418           no PSI alert
Decision coverage: 980 / 980 = 100%     PASS
```

Nên hiển thị **đúng scope, mẫu số, status, as-of và nguồn chứng cứ** ngay trên card/tooltip. Không dùng màu xanh thay toàn bộ phần giải thích.

### 20.2. Lớp phân vùng và cohort

Một bảng drill-down:

| Partition | Expected | Raw unique | Latest event | Freshness | Errors | Owner |
|---|---:|---:|---|---:|---:|---|
| P0 | 500 | 500 | 10:09:40 | 320s | 0 | Source P0 owner |
| P1 | 500 | 480 | 10:07:20 | 460s | 30 | Source P1 owner |

Phần phân bố nên hỗ trợ mở **region/source/producer version** và hiển thị baseline vs current cùng sample size. Nếu chỉ xem global 98%, dashboard che việc **P1 thiếu 4% và chứa mọi bản ghi lỗi**.

### 20.3. Lớp chứng cứ điều tra

Một lần click đến:

- manifest/source partition inventory reference;
- danh sách **missing source keys** nếu manifest chứa keys, hoặc expected count gap nếu chưa có key inventory;
- raw-to-decision key diff và quarantine reasons;
- event-time/received-time/processed-time histograms;
- reference/semantic rule versions;
- baseline cohort ID, count bins, sample sizes;
- run IDs, rule/policy changes, owner/incident ticket.

**Không tự phát minh danh sách 20 missing event IDs từ hai con số 500 và 480.** Chỉ khẳng định thiếu **20 event theo expected count**, trừ khi source manifest có **expected key list/hash evidence**.

## 21. Alerting: biến tín hiệu thành hành động đúng

Một cảnh báo cần có:

```text
alert_id = dq-order-W0-P1-volume-freshness
dataset,tenant,source,partition,window,as_of
metric_ids and versions
observed values, thresholds, numerator,denominator
source_manifest_status and evidence references
policy_version, severity, affected consumers
first_seen,last_seen,incident_id,owner
suggested checks, acknowledgment/deadline
```

### 21.1. Phân cấp severity có điều kiện

| Mức | Ví dụ | Action |
|---|---|---|
| **Critical / BLOCK** | Fact sai tiền, cross-tenant data, P1 thiếu nguồn ở deadline, critical freshness, 30 errors vượt hard limit | Chặn publication nhạy cảm; page owner/on-call |
| **Warning** | PSI vượt policy nhưng còn đủ sample và không có business critical error | Điều tra cohort/baseline; tăng quan sát |
| **Info** | Retried deliveries tăng nhưng không nhân business effects | Theo dõi broker/backpressure |
| **UNKNOWN / monitoring outage** | Không có manifest hoặc metric collector im lặng | Cảnh báo khả năng quan sát bị mất, không cho auto PASS |
| **Recovery** | Gate đã trở lại PASS sau snapshot/approval đủ bằng chứng | Xác nhận sustained recovery, update incident |

**Không coi mọi spike là lỗi hệ thống.** Ví dụ `campaign=true` có thể thay phân bố region; xác minh nghiệp vụ rồi điều chỉnh policy/version nếu được phê duyệt, không tự tắt cảnh báo.

### 21.2. Tránh alert storm nhưng không làm mất hard failures

Một số kỹ thuật:

- **Dedup key** theo `metric+scope+window+policy+reason` để gom retries.
- **Cooldown** cho cảnh báo dao động, không áp cho lần đầu xảy ra privacy/hard-fail.
- **Hysteresis**: threshold mở/cửa đóng khác nhau để tránh flapping.
- **Sustained violations**: yêu cầu N lần liên tiếp với metric nhiễu; **không trì hoãn critical**.
- **Owner routing** theo partition/source/domain; escalation khi không ACK.
- **Maintenance window** có approval, expiry và consumer disclosure.
- **Recovery evidence**: manifest/metric mới và key-level checks đạt, không chỉ có một sample “xanh”.

Nếu nguồn ngừng gửi, **giảm số alerts** không có nghĩa đã phục hồi. Cần heartbeat của monitor và expected windows để phát hiện **missing observations**.

## 22. Monitor phải giám sát chính bản thân nó

Nếu expected là 12 metric windows/ngày nhưng collector chỉ chạy 8 lần, tỷ lệ PASS trên 8 có thể là 100% trong khi **4 windows hoàn toàn không được đo**.

\[
measurement\_coverage
=\frac{observed\_scheduled\_measurements}
       {expected\_scheduled\_measurements}.
\]

Cần:

- expected measurement schedule theo source/calendar;
- collector heartbeat và last-successful-run;
- metric write latency, retry/failure counts;
- late corrections/backfills và revision semantics;
- query/schema/version failures;
- missing result detection trước khi tính pass rate;
- bản ghi `UNKNOWN/MISSING_MEASUREMENT` cho windows chưa chạy.

**Không lấy `COUNT(failed_metrics)=0` làm PASS khi `COUNT(observed_metrics)=0`.** Đây là lỗi giám sát kinh điển, có thể khiến dashboard xanh đúng lúc hệ thống mất khả năng quan sát.

### 22.1. Metric version và replay

Nếu thay cách tính error rate từ `quarantined/raw_unique` sang `violation_occurrences/raw_unique`, đó là **metric khác nghĩa**. Phải tăng metric version, không đặt lên cùng một đường đồ thị mà thiếu chú thích. Nếu sửa dữ liệu lịch sử:

1. Pin source snapshot/raw evidence.
2. Chạy metric recompute với policy/version cố định.
3. So old/new observations, giữ provenance.
4. Ghi `supersedes`/revision, không overwrite audit cũ.
5. Đánh giá lại các alerts và notify consumer nếu historical dashboard thay đổi.

Giám sát cũng cần **idempotency**; không nhân event count khi collector/replay chạy lại cùng run.

## 23. Quy trình xử lý khi nguồn có dấu hiệu bất thường

Với fixture W0, một runbook hợp lý:

1. **Xác thực scope:** dataset, tenant, source, time window, partitions, as-of, source snapshot.
2. **Kiểm measurement health:** collector có chạy đủ chưa, metric rows đầy đủ không, policy/version đúng không?
3. **Kiểm manifest và inventory:** P0/P1 có trong expected set, manifest closed/verified chưa?
4. **Đo receipt:** P0 500/500, P1 480/500; khoanh gap 20 về P1.
5. **So freshness theo partition:** P1 460s vượt 360s, global 320s có thể che lỗi.
6. **Kiểm retries/conflicts:** 1005 deliveries/980 unique/25 benign retries, không nhầm tăng volume.
7. **Đối soát decisions:** raw 980, accepted 950, quarantined 30, không có unclassified.
8. **Phân nhóm lỗi:** 10 amount, 12 missing merchant, 8 unknown reference; ưu tiên owner đúng.
9. **Đánh giá phân bố:** NORTH 60%, SOUTH 40%, PSI 0.044; kiểm mapping/seasonality/campaign.
10. **Ước lượng tác động:** source keys chưa tới, accepted facts/publication, tenant/merchant/currency và consumer nhạy cảm.
11. **Chặn đúng consumer:** Finance không dùng bản thiếu nguồn/sai rule; Ops có thể dùng preview theo policy.
12. **Thu thập root cause:** partition offset/heartbeat, source manifest, reference health, schema/producer release và event-time lag.
13. **Sửa có kiểm soát:** khôi phục source/repair ref/backfill/quarantine replay; không tạo missing event IDs giả.
14. **Recompute và đối soát:** new source snapshot/metric revision, accepted→fact keys/amount, deadline và approvals.
15. **Đóng incident:** sustained recovery, owner ACK, regression test và cải thiện baseline/alert.

### 23.1. Nguyên nhân có thể tương quan nhưng không đồng nhất

P1 thiếu 20 events và có 30 quarantine. Có thể cùng do một producer deployment hoặc hoàn toàn độc lập. **Không được khẳng định “20 events thiếu là 20 lỗi amount”** chỉ từ aggregate counts. Tập missing source keys chưa được nhìn thấy; không biết content, type hay error status của chúng.

### 23.2. Không “sửa” dashboard bằng cách che lỗi

- Không lấy P0 bù P1 trong SLA per-partition.
- Không lấy delivery attempts làm source count.
- Không thêm unknown raw events vào denominator để giảm error rate giả.
- Không xóa quarantine events khỏi source volume denominator.
- Không dùng current `MAX(event_at)` từ event tương lai không hợp lệ.
- Không thay baseline bằng kỳ đang lỗi để PSI trở nên thấp.
- Không chuyển `NULL/MISSING_MEASUREMENT` thành 0 hay 100%.
- Không tăng ngưỡng chỉ để xóa alert mà thiếu approval/risk analysis.

## 24. Triển khai kiểm thử cho hệ thống giám sát

Một monitor tốt cũng cần bộ test của chính nó:

| ID | Fixture lỗi/điều kiện | Kết quả mong đợi |
|---|---|---|
| M01 | P0 mới, P1 cũ | Global freshness PASS, per-partition P1 BLOCK |
| M02 | Manifest expected 1.000, observed 980 | Receipt coverage 98%, BLOCK |
| M03 | 25 retries cùng ID/hash | Attempts 1005, unique 980 |
| M04 | Một event ID xuất hiện hai hashes | Conflict được cảnh báo, không dedup che lỗi |
| M05 | Collector không ghi observation | MISSING_MEASUREMENT, không PASS |
| M06 | Manifest chưa đóng | UNKNOWN_MANIFEST |
| M07 | Expected=0/raw=0 có chứng cứ | EMPTY_VALID, không `0/0` |
| M08 | Event time năm 2099 | INVALID_CLOCK, không freshness âm thành PASS |
| M09 | P1 30 lỗi, P0 0 lỗi | Global 3.06%, partition drill-down đúng |
| M10 | 30 violations trên 10 events | Error-affected events=10, occurrences=30 |
| M11 | 10 decisions missing nhưng 970 assessed | Unknown coverage, không final error rate |
| M12 | Accepted region 70/30 → 60/40 | PSI≈0.04418, report share changes |
| M13 | New region CENTRAL | NEW_CATEGORY/PSI_NOT_MEASURABLE hoặc smoothing có version |
| M14 | Baseline/current khác currency/unit | NOT_COMPARABLE |
| M15 | Rule change làm quarantine rate đổi | Metric/rule versions phải hiện |
| M16 | Accepted count khớp nhưng fact key khác | FULL OUTER fact check FAIL |
| M17 | Monitoring DB timeout | UNKNOWN_DEPENDENCY; không pass |
| M18 | Threshold warn dao động | Hysteresis đúng, hard gate không trì hoãn |
| M19 | Source window empty hợp lệ | Không báo mất dữ liệu nếu manifest expected=0 verified |
| M20 | Partition mới chưa có trong manifest | UNKNOWN_PARTITION_INVENTORY |
| M21 | Same metric recomputed twice | Không nhân denominator/alert incident |
| M22 | Source holiday được phê duyệt | Baseline/cadence version tương thích |
| M23 | Clock skew nhỏ trong policy | Status theo approved skew policy, có evidence |
| M24 | Business amount wrong nhưng error rate thấp | Hard accuracy gate vẫn BLOCK |
| M25 | Consumer deadline trễ dù metric data PASS | Timeliness/release gate riêng |

Một test nên ghi **input contract, source snapshot, expected numerator/denominator, output status, reason codes, evidence và owner**; không chỉ kiểm “query không báo lỗi”.

### 24.1. Cách chia kiểm thử

- **Unit:** tính thời gian, ratios, PSI, missing/NULL/empty/boundary.
- **Integration:** đọc manifest/partition inventory, raw→decisions, PostgreSQL transaction/version snapshots.
- **Contract:** source producer schema/cadence/metric version/reference mappings.
- **End-to-end:** metric collector→alert→on-call→consumer gate, đúng quyền.
- **Replay:** cùng snapshot/policy tạo cùng observation, version mới không phá audit cũ.
- **Canary:** theo dõi source cohorts/producer builds khi triển khai monitor hoặc rule mới.

Không test bằng dữ liệu production nhạy cảm nếu không có quyền. Fixture có thể tạo tổng hợp nhưng phải giữ **mức đa dạng và lỗi thực tế** để phát hiện đúng class.

## 25. Bài thực hành có đáp án

### 25.1. Bài tập A — Tính freshness đúng scope

Lúc 10:15, latest event P0 là 10:09:40, P1 là 10:07:20. Ngưỡng 360 giây.

**Yêu cầu:** Tính global, P0, P1 freshness và trạng thái.

**Đáp án A:** Global/P0 `5m20s=320s PASS`; P1 `7m40s=460s BLOCK`. **Overall BLOCK**, vì cần cả hai partitions đạt; global max che P1.

### 25.2. Bài tập B — Đếm đúng population

Source expected unique 1.000, raw unique 980, delivery attempts 1.005 gồm 25 identical retries.

**Yêu cầu:** Receipt coverage, duplicate delivery share, raw missing theo expected count.

**Đáp án B:** `980/1000=98%`; `25/1005≈2.488%`; **thiếu 20 unique events theo manifest**. Không suy event IDs cụ thể nếu manifest không có expected key list.

### 25.3. Bài tập C — Tỷ lệ lỗi với mẫu số đúng

Raw 980 unique, 950 accepted, 30 quarantined, 0 pending.

**Yêu cầu:** Error rate, acceptance share và decision coverage.

**Đáp án C:** `error=30/980≈3.0612%`; `acceptance=950/980≈96.9388%`; `decision coverage=(950+30)/980=100%`. Source coverage vẫn **98%**, không được gọi toàn bộ nguồn đã được đánh giá.

### 25.4. Bài tập D — Một record có nhiều violations

Trong 100 raw events, 10 events lỗi, mỗi event tạo 3 reason occurrences.

**Yêu cầu:** Event error rate và violation occurrences?

**Đáp án D:** Event error rate **10/100=10%**; violation occurrences=**30**. Không gọi `30/100=30%` là “tỷ lệ record lỗi”; đó là violations per 100 records.

### 25.5. Bài tập E — Tính PSI từng phần

Baseline `p=(0.70,0.30)`, current `q=(0.60,0.40)`.

**Yêu cầu:** Tính PSI và giải thích.

**Đáp án E:**

\[
(0.6-0.7)\ln(0.6/0.7)\approx0.015415
\]

\[
(0.4-0.3)\ln(0.4/0.3)\approx0.028768
\]

\[
PSI\approx0.044183.
\]

Nó **dưới ngưỡng giả định 0,1**, nhưng NORTH giảm 10 điểm phần trăm; vẫn có thể đáng điều tra theo use case. PSI không chứng minh accuracy hay volume completeness.

### 25.6. Bài tập F — Category mới

Baseline chỉ có NORTH/SOUTH. Current xuất hiện CENTRAL với 20 accepted events, nhưng chưa có trong taxonomy baseline.

**Yêu cầu:** Có được bỏ CENTRAL khỏi cả counts và PSI để report “không drift” không?

**Đáp án F:** **Không.** Phải ghi **NEW_CATEGORY**, kiểm canonical mapping và reference/semantic version. Nếu tính PSI, cần quy định smoothing/version và sample size; khi không có, trả `PSI_NOT_MEASURABLE`. Không âm thầm loại 20 events khỏi denominator.

### 25.7. Bài tập G — Source không có dữ liệu

Một ngày expected=0, raw=0, manifest đã đóng và xác minh. Ngày khác raw=0 nhưng manifest thiếu.

**Yêu cầu:** Status?

**Đáp án G:** Ngày đầu có thể là **EMPTY_VALID** (khi lịch nghiệp vụ cho phép). Ngày sau là **UNKNOWN_MANIFEST**, không phải “100% đầy đủ”. `0/0` không phải coverage rate số học.

### 25.8. Bài tập H — Freshness âm

`as_of=10:15` nhưng một event nguồn có `event_at=10:45` và đồng hồ system không đổi.

**Yêu cầu:** Giá trị freshness theo công thức và quyết định?

**Đáp án H:** `10:15−10:45=−30 phút`. Gắn **FUTURE_EVENT/CLOCK_SKEW** theo policy, không clamp thành 0s rồi PASS. Kiểm timezone, clock sync, schema timestamp và event truth.

### 25.9. Bài tập I — Tỷ lệ lỗi khi còn PENDING

Có 980 raw unique nhưng chỉ 970 đã được đánh giá, trong đó 30 quarantined. Mười events còn PENDING.

**Yêu cầu:** Observed assessed-error rate và decision coverage? Có được final PASS?

**Đáp án I:** `30/970≈3.0928%`; coverage `970/980≈98.98%`. Đây là **observed rate trên 970 assessed**, **10 unknown**. Không cho final PASS hay tính `30/980` rồi làm giảm tỷ lệ.

### 25.10. Bài tập J — Source thiếu và lỗi xảy ra cùng lúc

P1 expected 500, observed 480, trong đó 30 quarantined.

**Yêu cầu:** Có thể nói 20 missing đều là invalid amount không? Tính error rate P1 trên observed.

**Đáp án J:** **Không.** Không biết bản ghi chưa tới chứa gì. P1 observed error rate `30/480=6.25%`, receipt coverage `480/500=96%`. Đây là **hai bằng chứng độc lập**, cần điều tra riêng.

### 25.11. Bài tập K — Lựa chọn ngưỡng/alert

Nguồn tạo 10.000 events/ngày, 1 lỗi privacy được xác nhận, error rate tổng 0,01%; policy thông thường chỉ WARN khi vượt 1%.

**Yêu cầu:** Có nên PASS release?

**Đáp án K:** **Không tự PASS**. Privacy/cross-tenant exposure là **critical hard gate** dù tỷ lệ nhỏ. Phải block affected use case, cô lập evidence, thông báo owner/security và xử lý theo quy trình; metric threshold tổng không thay được severity.

### 25.12. Bài tập L — Monitor không chạy

Lịch kỳ vọng đo 12 windows/ngày; collector chỉ ghi 8 và cả 8 đều PASS.

**Yêu cầu:** Measurement coverage và có thể báo 100% quality PASS không?

**Đáp án L:** Measurement coverage `8/12≈66.67%`. Không được nói “100% windows đạt” nếu 4 windows **MISSING_MEASUREMENT**. Cần monitoring incident, thu thập lại evidence và không gán chúng bằng 0 lỗi.

### 25.13. Bài tập M — Mẫu số thay đổi do rules

Rule v1 chấp nhận NULL merchant theo policy cũ; rule v2 yêu cầu merchant non-null. Quarantine rate tăng sau rollout.

**Yêu cầu:** Có thể gộp các số liệu thành một đường error rate duy nhất mà không ghi version?

**Đáp án M:** **Không**. Đổi rule khiến population accepted/quarantine và metric meaning thay đổi. Cần rule/metric versions, effective periods, comparative cohort hoặc recompute historical data có ghi version trước khi kết luận chất lượng nguồn giảm.

### 25.14. Bài tập N — Readiness theo consumer

W0 có global freshness PASS nhưng P1 stale, source receipt 98% và observed error 3,06%; distribution PSI 0,044. Finance cần đủ dữ liệu, không chấp nhận critical errors; Ops dashboard được phép preview có disclosure.

**Đáp án N:** Finance **BLOCK/NOT_READY**. Ops chỉ **có thể READY_WITH_LIMITATIONS** nếu policy cho phép source gap/error ở projection đang dùng, có owner/expiry, giải thích 20 source events thiếu và 30 quarantines, không dùng projection cho settlement hay hiển thị data sai. PSI đẹp và global freshness PASS **không trung hòa hard gates**.

## 26. Những lỗi triển khai phổ biến

| Sai lầm | Điều bị che | Cách đúng |
|---|---|---|
| Chỉ xem `MAX(event_at)` toàn nguồn | Partition P1 stale | Freshness từng partition và worst age |
| Dùng `MAX(received_at)` thay event freshness | Retry/heartbeat làm nguồn trông mới | Tách arrival vs event time |
| Dùng event time tương lai không kiểm | Age âm/“siêu mới” giả | Clock-skew validity gate |
| Lấy delivery attempts làm volume | Retry tăng source count | Dedup authoritative identity |
| Gán expected=observed | Completeness tự PASS | Manifest/partition inventory độc lập |
| Cho `0/0=100%` | Missing source/metric | EMPTY_VALID có evidence hoặc UNKNOWN |
| Dùng `accepted/raw` làm receipt coverage | Nhầm quality với nguồn | Đo source→raw→decisions→fact |
| Bỏ PENDING khỏi mọi báo cáo | Lỗi quan sát chưa đo | Decision coverage và UNKNOWN |
| Cộng violations như số events | Error rate sai mẫu số | COUNT DISTINCT affected event IDs |
| Chỉ nhìn error rate toàn nguồn | Cohort/partition hotspot | Per-partition, reason, source |
| Thay missing metrics bằng 0 | Dashboard xanh lúc collector chết | MISSING_MEASUREMENT alert |
| Dùng baseline ngày hôm qua bất kể mùa | False drift alerts | Approved comparable cohort |
| Baseline tự cập nhật vào kỳ lỗi | Drift bị nuốt vào baseline | Freeze/review baseline version |
| Bucket numeric thay đổi giữa hai kỳ | PSI giả thấp | Fixed edges và units |
| Xóa unseen/null categories | Mất drift/taxonomy evidence | NEW_CATEGORY/NULL share |
| `COALESCE(PSI,0)` khi zero bin | PSI chưa tính được trông PASS | Explicit not-measurable/smoothing |
| Xem PSI như accuracy metric | Parity/drift không nói đúng sai | Source truth và rule checks |
| Average hard gates thành score cao | Bỏ sai lệch critical | Consumer-specific hard gates |
| Quên source/reference/metric versions | Không tái hiện quyết định | Pinned metric contract |
| Alert theo mỗi retry | Alert storm | Dedup key/cooldown có policy |
| Cooldown cả lỗi privacy | Trì hoãn critical response | Priority/escalation tách biệt |
| Không theo dõi expected windows | Job im lặng không báo | Monitor the monitor |
| Chỉ sửa dashboard khi có lỗi nguồn | Dữ liệu vẫn sai | Root-cause + replay/restate/audit |
| Sửa trực tiếp historical observations | Mất khả năng giải thích | Versioned recomputation |
| Công bố khi source còn thiếu | Consumer nhận kết quả không đầy đủ | Readiness theo mục đích |
| Ghi raw payload/PII vào cảnh báo | Rò thông tin trong monitoring | Evidence ref và quyền truy cập |

## 27. Ghi nhớ

**Theo dõi độ mới, số lượng, phân bố và tỷ lệ lỗi** là quá trình đánh giá **nhiều bằng chứng có scope và mẫu số rõ ràng**, không phải bốn con số tách rời trên dashboard. Phải phân biệt **event freshness và arrival/publication freshness**, đo **per-partition thay vì chỉ global max**, tính **observed unique so với manifest verified** thay vì count attempts, tính **error-affected unique trên tập được đánh giá** thay vì violations, và so **phân bố với baseline cùng nghĩa**, có xử lý category mới/zero bins. Với fixture W0, **global freshness 320s PASS** nhưng **P1 460s BLOCK**, **volume 980/1.000=98% BLOCK**, **error 30/980≈3,06% BLOCK**, dù PSI≈0,044 dưới ngưỡng minh họa. Mọi metric cần `source snapshot, as-of, population, policy/baseline versions, measurement status, owner, evidence` và metric-collection health. **Chỉ đưa dữ liệu tới consumer khi hard gates của mục đích sử dụng đạt, quyết định được giải thích và việc sửa/replay có thể kiểm toán**.
