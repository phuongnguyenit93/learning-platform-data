# Đánh giá sản phẩm theo yêu cầu nghiệp vụ và kế hoạch cải tiến

> **Chương:** Thực hành tổng hợp  
> **Module:** DATA_QUALITY  
> **Bối cảnh:** Đánh giá chất lượng dữ liệu theo độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời thay vì chỉ kiểm tra định dạng.  
> **Mục tiêu thực hành:** Đóng vai nhóm Data Product, Data Steward, Finance, vận hành và kỹ sư SQL/Java để **đánh giá một sản phẩm dữ liệu theo hợp đồng nghiệp vụ**, không chỉ đọc tỷ lệ PASS; thu thập nguồn chứng cứ, tách lỗi dữ liệu khỏi lỗi đo, đưa ra quyết định phát hành, ưu tiên các nguyên nhân gốc và lập kế hoạch cải tiến có người chịu trách nhiệm, tiêu chí kiểm nhận, ngưỡng dừng/khôi phục và giám sát sau sửa.

Đây là **bài thực hành tổng hợp tự chứa** với dữ liệu và ngưỡng **giả định để học**. Các con số không mô tả hệ thống thật; những nguồn `verified` trong fixture có nghĩa là *được giả định đã có bằng chứng đủ theo hợp đồng học tập*, không phải lời xác nhận một chứng từ hoặc danh tính bên ngoài. Lệnh SQL và Java minh họa có thể dùng trong **môi trường thực hành tách biệt** sau khi người học xem xét; bài viết không thực thi lệnh hoặc xuất báo cáo sản xuất.

## 1. Tình huống: Data Product “Đối soát đơn hàng – thanh toán”

### 1.1. Quyết định nghiệp vụ cần sản phẩm hỗ trợ

Một sàn thương mại điện tử xây sản phẩm `ORDER_PAYMENT_DAILY` cho Finance và đội quản lý vận hành. Mỗi ngày, sản phẩm ghép đơn hàng với ý định thanh toán (payment intent), chứng từ đã chốt từ bộ xử lý thanh toán, trạng thái khách hàng và thời điểm đơn đến pipeline. Sản phẩm được dùng để:

1. Đối soát doanh thu của các đơn `PAID` và lập báo cáo tài chính nội bộ.
2. Phát hiện đơn thiếu thông tin, trạng thái sai, số tiền không phù hợp hợp đồng hoặc không khớp payment ledger.
3. Phát hiện cùng một payment intent được trình bày như **nhiều giao dịch bán hàng** khi bằng chứng nghiệp vụ xác nhận chỉ có một transaction.
4. Kiểm tra trạng thái đơn hàng với trạng thái thanh toán và customer reference theo đúng **snapshot/as-of**.
5. Theo dõi thời gian nhận dữ liệu, completeness của batch và freshness của báo cáo.
6. Phân biệt **sản phẩm có thể phát hành** với **bảng dữ liệu tạm đủ để điều tra**.

Một truy vấn `SELECT SUM(amount_vnd) WHERE status='PAID'` có thể chạy hoàn toàn đúng cú pháp nhưng cho số không đáng tin nếu còn thiếu đơn nguồn, có double-count payment intent, bản ghi PAID số âm, ledger chưa chốt hoặc có đơn PAID với payment bị hủy.

### 1.2. Người sử dụng và tác động sai

| Bên sử dụng | Dùng dữ liệu để làm gì | Hậu quả khi dữ liệu sai |
| --- | --- | --- |
| Finance Controller | Chốt báo cáo doanh thu và đối soát khoản thanh toán. | Ghi thiếu/thừa doanh thu, điều chỉnh sổ, audit failure. |
| Revenue Operations | Theo dõi hiệu suất đơn hàng. | Ưu tiên sai kênh/sản phẩm, phản hồi khách hàng chậm. |
| Data Product Owner | Cam kết chất lượng và phát hành bảng dữ liệu. | Release sai hoặc không có khả năng giải thích. |
| Customer Support | Giải quyết khiếu nại đơn hàng/thanh toán. | Trả lời sai trạng thái, lặp bồi hoàn. |
| DQ Platform/SRE | Kiểm hoạt động của rule/scan/stream. | DQ monitor chết khiến báo cáo “0 FAIL” giả. |
| Source/Payment Owner | Sửa lỗi tại nguồn và cập nhật reference. | Sửa nhầm source, tạo bản ghi bù hoặc trùng effect. |

**Mức kiểm soát ở đây cao hơn dashboard tham khảo:** số liệu có thể ảnh hưởng nghiệp vụ tài chính. Bộ business requirements của fixture yêu cầu gate phát hành chặt; một tỷ lệ đạt 98% nhưng còn một sai số tiền confirmed vẫn có thể **không** đạt yêu cầu.

### 1.3. Ranh giới sản phẩm và trách nhiệm

```mermaid
flowchart TD
    M["Producer expected-key manifest"] --> R["Raw order delivery ledger"]
    R --> C["Canonical orders by stable source revision"]
    L["Pinned payment ledger snapshot"] --> E["Expected rule instances"]
    U["Pinned customer registry snapshot"] --> E
    C --> E
    V["Rule catalog + source/reference versions"] --> E
    E --> W["SQL/Java evaluation executor"]
    W --> T["Trusted results + attempts + evidence"]
    E --> G["Expected-vs-actual reconciliation"]
    T --> G
    M --> G
    G --> P{"Business acceptance gates"}
    P -->|FAIL/U/missing| H["HOLD publication + incident actions"]
    P -->|All required gates met| O["Versioned approved product generation"]
    O --> D["Finance mart and consumer applied receipts"]
    H --> F["Source fix / ref readiness / replay"]
    F --> C
    D --> Q["Post-release monitoring and re-evaluation"]
```

Quyền sở hữu khác nhau: producer chịu trách nhiệm expected source keys; payment service chịu trách nhiệm payment truth; customer registry chịu trách nhiệm customer reference; DQ engine chịu trách nhiệm chạy phép đo và lưu receipt; product owner cùng Finance/risk chịu trách nhiệm ngưỡng phát hành; consumers xác nhận đã áp đúng generation. Không để một nhóm tự thay thế bằng chứng của nhóm khác.

### 1.4. Bốn câu hỏi cần trả lời trong bài

1. **Đúng nghĩa vụ nghiệp vụ chưa?** Mỗi business requirement có metric, target, grain và thời hạn chấp nhận nào?
2. **Đo đáng tin chưa?** Expected source/expected checks có đầy đủ; P/F/U/N/A/measurement gaps có được tách và đối soát không?
3. **Có thể phát hành không?** Nếu không, vi phạm gate nào; có hướng phát hành hạn chế được phê duyệt hay phải HOLD?
4. **Ưu tiên sửa gì và chứng minh hiệu quả bằng cách nào?** Owner, root cause, remediation, criteria, deadlines, cost/impact, re-evaluation, consumer proof và chống tái phát.

## 2. Đọc yêu cầu nghiệp vụ trước khi viết rule

### 2.1. Business requirements là contract của sản phẩm

Các yêu cầu sau là **giả định đã được Finance, Data Product Owner và Risk Owner duyệt cho bài lab**. Không coi ngưỡng giả định này là quy định chung cho mọi hệ thống tài chính.

| ID | Yêu cầu nghiệp vụ | Metric hoặc bằng chứng | Target và cách xử lý |
| --- | --- | --- | --- |
| BR-01 | Không mất đơn thuộc manifest ngày. | Unique canonical arrived / verified expected source keys và set difference. | **100%** tại cutoff để phát hành bản đối soát cuối. |
| BR-02 | Tất cả phép kiểm bắt buộc phải có trusted result. | Trusted matching evaluations / expected evaluable checks, versions/receipt proof. | **100%**; MISSING/STALE/technical error phải HOLD/retry. |
| BR-03 | Đơn phải có customer ID và status thuộc domain. | Customer required, status domain results. | **0 HARD FAIL**; N/A không áp cho trường bắt buộc. |
| BR-04 | Đơn PAID phải có amount VND > 0. | Conditional amount rule trên verified PAID. | **0 HARD FAIL**, U applicability giữ HOLD. |
| BR-05 | Số tiền PAID phải khớp payment truth. | Amount so với pinned sealed payment ledger, cùng currency/scale/transaction. | **0 confirmed mismatch**, **0 unresolved U** tại publication. |
| BR-06 | PAID cần được chứng minh là CAPTURED. | Status consistency với payment state từ authority as-of. | **0 confirmed inconsistency**, **0 unresolved U**. |
| BR-07 | Mỗi payment intent đại diện tối đa một order bán hàng trong scope đã phê duyệt. | Verified duplicate group, distinct business/payment keys. | **0 confirmed duplicate bán hàng**; replay delivery không tính duplicate nghiệp vụ. |
| BR-08 | Customer reference hợp lệ ở knowledge-as-of. | As-of customer lookup với registry complete/ready proof. | **0 confirmed orphan**, **0 unresolved U**. |
| BR-09 | Order đến pipeline trong 15 phút sau event time. | First trusted arrival − event timestamp. | Applicable pass share **≥98%** và clock-U phải được điều tra/duyệt. |
| BR-10 | Consumer dùng đúng bản dữ liệu đã phát hành. | Required consumer applied-generation receipts và reconciliation. | **100% required consumers**, không chỉ DB write success. |
| BR-11 | Báo cáo giải thích được và có ownership. | Issue/rule/source/ledger versions, owner, evidence, waivers. | Mỗi HARD defect có incident/owner và remediation. |

**Thứ tự quyết định:** BR-01 đến BR-08 cùng BR-10 là **release gates**, không được thay bằng một DQ score trung bình. BR-09 là mục tiêu SLO có thể kèm cảnh báo/approved exception tùy product policy, nhưng việc trễ nguồn không cho quyền bỏ qua các gate khác. BR-11 là yêu cầu quản trị để có thể giải trình.

### 2.2. Phiên bản yêu cầu và cách diễn giải

```yaml
data_product_contract:
  product_id: "ORDER_PAYMENT_DAILY"
  version: "contract-v1"
  tenant: "T1"
  source_system: "ORDER_API"
  batch_id: "B20261210"
  currency: "VND"
  source_manifest_id: "MANIFEST-20"
  source_cutoff: "2026-12-10T10:00:00+07:00"
  source_snapshot_id: "ORDERS-S1"
  payment_snapshot_id: "PAYMENT-R1"
  customer_snapshot_id: "CUSTOMER-R1"
  ruleset_version: "dq-rules-v1"
  policy_version: "product-policy-v1"
  expected_logical_order_keys: 20
  required_consumers:
    - "FINANCE_MART"
    - "REVENUE_DASHBOARD"
  publication_mode: "HOLD_UNTIL_GATES_PASS"
  assumption: "synthetic verified manifests and reference snapshots"
```

Trong hệ thật, `manifest_id` và `snapshot_id` cần đi kèm signed/checkpointed provenance và độ đầy đủ đúng as-of. Tên phiên bản trong YAML là **dữ liệu giả định của fixture**, không tự chứng minh external service đã chốt.

### 2.3. Cần phân biệt business validity và technical parsing

JSON có thể parse thành công, các trường số có đúng kiểu, nhưng amount PAID âm hoặc không khớp ledger vẫn không đạt **validity/accuracy**. Customer ID có chuỗi nhưng không tồn tại ở reference là **referential** issue; một order giao lại hai lần không tự thành duplicate business transaction. Source vắng hai events không thể phát hiện chỉ bằng `WHERE customer_id IS NULL` trên rows đã nhận.

### 2.4. Đơn vị đo và mẫu số của từng yêu cầu

| Kiểm | Grain | Mẫu số phù hợp |
| --- | --- | --- |
| Source coverage | Verified expected logical order ID. | 20 source keys, kể cả chưa đến. |
| Rule coverage | Expected evaluation key của 18 canonical arrivals × 8 rules. | 144 expected rule instances. |
| Customer completeness | 18 canonical orders. | 18, không dùng 19 raw deliveries. |
| Amount validity | 14 PAID chắc chắn; known non-PAID N/A. | 14 confirmed applicable PAID rows. |
| Amount accuracy | PAID orders có payment truth đủ evidence. | P+F=13 trong fixture; U và N/A báo riêng. |
| Payment consistency | PAID orders có state đầy đủ evidence. | P+F=13 trong fixture; U báo riêng. |
| Uniqueness | Verified payment intent/order business scope. | 14 PAID, gồm một confirmed later duplicate. |
| Customer referential | Orders có verified reference-readiness. | P+F=16, hai U khác nhau. |
| Timeliness | Canonical orders với usable event/first-arrival timestamps. | P+F=17, một clock U. |
| Consumer adoption | Required consumer × product generation. | Hai consumers, nhưng chưa được phát hành generation mới. |

**Không có một mẫu số chung 144 cho mọi tỷ lệ chất lượng.** `P/F/U/N/A` của rules điều kiện có applicability khác nhau. Khi denominator `P+F=0`, tỷ lệ đạt không ước lượng được, không mặc định 100%.

### 2.5. Lưu trạng thái “chưa đủ bằng chứng” và “không áp dụng”

Một status ngoài domain ⇒ status rule FAIL, còn rule chỉ áp cho PAID có thể trả `INSUFFICIENT_DATA` vì chưa biết nó là PAID hay non-PAID. `NOT_APPLICABLE` chỉ đúng khi có proof confirmed non-PAID. Nếu payment snapshot chưa sealed, amount accuracy có thể U; nếu worker timeout trước khi trả decision, đó là **technical failure/MISSING_RESULT**, không phải U của dữ liệu.

## 3. Hồ sơ dữ liệu mẫu và giả định về nguồn sự thật

### 3.1. Ba lớp bản ghi không được trộn

| Lớp | Số lượng | Ý nghĩa |
| --- | ---: | --- |
| Producer manifest | **20** expected source keys `O01..O20`. | Nghĩa vụ nguồn theo cutoff, bao gồm O19/O20 chưa đến. |
| Raw transport | **19** deliveries. | Giao ít nhất một lần; O04 được giao lại một lần. |
| Canonical logical orders | **18** orders `O01..O18`. | Một source-authoritative revision mỗi logical order ID. |
| Truly missing logical orders | **2** (`O19,O20`). | Source gap, không phải record-level FALSE/FAIL giả. |
| Suspected/verified duplicate business payment | **1 later record** (O17 vs O08). | Hai logical order IDs khác nhau nhưng cùng payment intent đã được kiểm chứng trùng giao dịch. |

`Raw delivery replay` và `business duplicate` là hai việc khác nhau: O04 giao hai lần **cùng order ID/revision/payload**; O08 và O17 có **hai order IDs** nhưng cùng payment intent, hợp đồng trong fixture xác nhận ý định thanh toán chỉ thuộc một order bán hàng và O17 là bản trùng sau.

### 3.2. Các trường chính

```text
Order:
 tenant_id, source_system, batch_id,
 order_id, source_revision,
 customer_id, order_status,
 amount_vnd, payment_intent_id,
 event_at, first_ingested_at,
 producer_partition, source_sequence

Payment truth:
 payment_intent_id, captured_amount_vnd,
 payment_state, snapshot_id, snapshot_readiness

Customer truth:
 customer_id, existed_asof, snapshot_id, readiness

Expected:
 manifest_id, expected_order_id, producer_epoch,
 cutoff, signed/verified source evidence
```

Với số tiền, dùng `NUMERIC(18,0)` trên PostgreSQL/`BigDecimal` trên Java cho VND trong fixture; production phải quyết định precision, refunds, tax, rate, FX, partial capture, multi-currency và transaction truth đúng business contract.

### 3.3. 18 đơn hàng canonical

| ID | Status | Customer | Amount VND | Payment intent | Lag đến nguồn | Tình huống |
| --- | --- | --- | ---: | --- | ---: | --- |
| O01 | PAID | C01 | 100 | PI01 | 2 phút | Đúng tất cả checks. |
| O02 | PAID | C02 | 200 | PI02 | 3 phút | Đúng tất cả checks. |
| O03 | PAID | `" "` | 150 | PI03 | 4 phút | Customer required FAIL; reference không đủ tiền đề. |
| O04 | PAID | C04 | 80 | PI04 | 1 phút | Có **một replay delivery**, không business duplicate. |
| O05 | PAID | C05 | **−20** | PI05 | 6 phút | PAID amount validity FAIL dù ledger số tiền có thể bằng −20. |
| O06 | PENDING | C06 | 60 | PI06 | 2 phút | Conditional PAID checks không áp dụng. |
| O07 | PAID | C07 | 90 | PI07 | 4 phút | Registry đã chốt không có C07 ⇒ referential FAIL. |
| O08 | PAID | C08 | 110 | **PI08** | 3 phút | Business order gốc cho payment intent PI08. |
| O09 | PAID | C09 | **130** | PI09 | 2 phút | Payment ledger ghi **120** ⇒ accuracy FAIL. |
| O10 | PAID | C10 | 140 | PI10 | **25 phút** | Timeliness FAIL. |
| O11 | PAID | C11 | 75 | PI11 | 3 phút | Payment truth state `VOIDED` ⇒ consistency FAIL. |
| O12 | PAID | C12 | 95 | PI12 | **−2 phút** | Clock integrity U; không mặc định on-time PASS. |
| O13 | REFUNDED | C13 | −40 | PI13 | 6 phút | PAID-only checks verified N/A. |
| O14 | PAID | C14 | 105 | PI14 | 3 phút | Customer reference **chưa sealed** ⇒ referential U. |
| O15 | CANCELLED | C15 | 0 | PI15 | 5 phút | PAID-only checks verified N/A. |
| O16 | PAID | C16 | 115 | PI16 | **18 phút** | Payment ledger chưa chốt ⇒ accuracy/state U; timeliness FAIL. |
| O17 | PAID | C08 | 110 | **PI08** | 1 phút | Verified later business duplicate ⇒ uniqueness FAIL. |
| O18 | **UNKNOWN_CODE** | C18 | 125 | PI18 | 5 phút | Status domain FAIL; conditional PAID rules U. |
| O19,O20 | **Không có raw record** | — | — | — | — | Source missing theo manifest. |

Trong fixture, `PI03` tồn tại và có payment state CAPTURED, nhưng customer blank là lỗi bắt buộc; `PI05` ghi amount −20 và CAPTURED, cho thấy **accuracy về đối chiếu nguồn** và **validity về dấu tiền** là hai phép kiểm độc lập. `PI11` có amount 75 khớp nhưng state VOIDED, cho thấy amount agreement **không chứng minh payment-consistency**.

### 3.4. Hợp đồng của nguồn reference

- **Payment snapshot `PAYMENT-R1`:** sealed/verified cho các payment intents thông thường; `PI09` amount 120, `PI11` state VOIDED, `PI16` chưa có kết quả amount/state authoritative tại cutoff (theo contract trả `U`). O08/O17 cùng `PI08` được xác nhận bằng business transaction authority chỉ nên tạo **một** sale, không phải hai transactions hợp lệ.
- **Customer snapshot `CUSTOMER-R1`:** C01..C18 (trừ C07) được xác nhận tồn tại as-of, nhưng **riêng C14** cần shard reference chưa sealed nên trả U thay vì FAIL. Customer blank O03 không thể lookup meaningful ⇒ U dependent rule.
- **Producer manifest `MANIFEST-20`:** expected source IDs O01..O20 được xem là verified; O19/O20 chưa có canonical event. Không giả lỗi NULL fields cho hai nguồn chưa đến.
- **Nguồn first arrival:** `event_at` và `first_ingested_at` là evidence sau canonicalization; O04 replay không làm thay first trusted arrival.
- **Business uniqueness:** nhóm `PI08={O08,O17}` là **confirmed duplicate sale** theo rule của fixture; trong thực tế, một payment intent có thể gắn partial captures/legitimate retries, nên phải chứng minh semantics trước khi FAIL.

### 3.5. Tổng tiền hiện thấy chưa đủ điều kiện phát hành

```text
SUM(amount_vnd) across 18 canonical orders: 1,625 VND
SUM(amount_vnd) across 19 raw deliveries:   1,705 VND
    O04 transport replay contributes +80

SUM(amount_vnd) for 14 PAID canonical:       1,480 VND
if merely excluding confirmed O17 duplicate:
    1,480 - 110 = 1,370 VND (still NOT approved)
```

Cả `1.480` lẫn `1.370 VND` **không phải doanh thu được chứng nhận**: O05 âm, O09 lệch ledger, O11 state VOIDED, O16 chưa có payment truth, O19/O20 thiếu nguồn. Việc trừ O17 chỉ giải quyết một lỗi uniqueness, không xử lý các release gates còn lại. Không công bố một “clean revenue” bằng cách lọc mọi bản ghi FAIL rồi quên expected source keys.

### 3.6. Partition theo ID chỉ dành cho checks độc lập

Với `partition_id = numeric_order_id mod 4`:

| Shard | Expected | Canonical arrived | Raw deliveries | Missing |
| --- | ---: | ---: | ---: | --- |
| p0 | 5 | 4 | 5 | O20 |
| p1 | 5 | 5 | 5 | — |
| p2 | 5 | 5 | 5 | — |
| p3 | 5 | 4 | 4 | O19 |
| **Tổng** | **20** | **18** | **19** | **2** |

O04 replay ở p0 làm raw=5 trong khi canonical=4, che mất O20 nếu chỉ so **raw count với expected count**. Một required source inventory phải so **set của logical keys**. Với rule cần sequence/producer-state, không chia tùy ý theo order ID nếu làm mất source ordering; dùng keyed sequence hoặc boundary state có proof.

## 4. Rule catalog cho đủ sáu chiều chất lượng

### 4.1. Tám rules trên 18 canonical orders

Mỗi arrived canonical order được lập **8 expected evaluation keys**. Sự có mặt của một rule không đồng nghĩa rule luôn áp dụng: rule trả P/F/U/N/A theo business applicability.

| Rule ID @version | Chiều | Quy tắc | Mức nghiêm trọng |
| --- | --- | --- | --- |
| `CUSTOMER_REQUIRED@1` | **Đầy đủ** | Customer ID không NULL/blank theo normalization contract. | HARD |
| `STATUS_DOMAIN@1` | **Hợp lệ** | Status thuộc PAID/PENDING/REFUNDED/CANCELLED. | HARD |
| `PAID_AMOUNT_POSITIVE@1` | **Hợp lệ** | Chỉ PAID confirmed có amount VND > 0; non-PAID N/A; status unknown U. | HARD |
| `PAYMENT_AMOUNT_MATCH@1` | **Chính xác** | PAID confirmed so amount với sealed authoritative payment ledger. | HARD |
| `PAYMENT_STATE_ALIGNED@1` | **Nhất quán** | PAID confirmed phải tương ứng payment state CAPTURED. | HARD |
| `PAYMENT_INTENT_UNIQUE@1` | **Duy nhất** | Một payment intent chỉ một sale trong verified scope; O17 duplicate O08. | HARD |
| `ARRIVAL_WITHIN_15M@1` | **Kịp thời** | First arrival lag 0..15 phút; lag âm U_CLOCK. | SOFT + investigation |
| `CUSTOMER_EXISTS_ASOF@1` | **Nhất quán/tham chiếu** | Customer ID đã biết phải có authoritative as-of registry match. | HARD |

Sáu chiều nằm trên nhiều controls: completeness không chỉ customer required mà còn source key completeness; uniqueness không chỉ raw dedup mà còn business payment intent; timeliness không chỉ event lag mà còn data product publication deadline; accuracy không thể suy từ domain hoặc dấu amount. Trong một hệ hoàn chỉnh cần catalog metric per-dimension, owner và independent truth; fixture minh họa subset kiểm có evidence.

### 4.2. Quy tắc điều kiện và các trường hợp U/N/A

| Tình huống | STATUS_DOMAIN | PAID_AMOUNT | PAYMENT_AMOUNT_MATCH | PAYMENT_STATE_ALIGNED | PAYMENT_INTENT_UNIQUE |
| --- | --- | --- | --- | --- | --- |
| PAID, ledger sẵn | P | P hoặc F | P hoặc F | P hoặc F | P hoặc F |
| PENDING/REFUNDED/CANCELLED | P | N/A | N/A | N/A | N/A |
| UNKNOWN_CODE | F | U | U | U | U |
| PAID, payment snapshot chưa sealed | P | P hoặc F | U | U | P hoặc F nếu business intent index đã verified |

`U` có nghĩa **rule chạy thành công nhưng thiếu bằng chứng về dữ liệu**. `MISSING_RESULT` có nghĩa **không có trusted evaluation result**, ví dụ worker timeout hoặc result stale. Với status UNKNOWN_CODE, không được tự gọi PAID-only rules N/A vì chưa xác minh exclusion.

### 4.3. Kết quả cho từng rule (oracle giả định đầy đủ worker receipts)

| Rule | PASS | FAIL | U | N/A | Tổng expected |
| --- | ---: | ---: | ---: | ---: | ---: |
| CUSTOMER_REQUIRED | 17 | 1 | 0 | 0 | 18 |
| STATUS_DOMAIN | 17 | 1 | 0 | 0 | 18 |
| PAID_AMOUNT_POSITIVE | 13 | 1 | 1 | 3 | 18 |
| PAYMENT_AMOUNT_MATCH | 12 | 1 | 2 | 3 | 18 |
| PAYMENT_STATE_ALIGNED | 12 | 1 | 2 | 3 | 18 |
| PAYMENT_INTENT_UNIQUE | 13 | 1 | 1 | 3 | 18 |
| ARRIVAL_WITHIN_15M | 15 | 2 | 1 | 0 | 18 |
| CUSTOMER_EXISTS_ASOF | 15 | 1 | 2 | 0 | 18 |
| **Tổng** | **114** | **9** | **9** | **12** | **144** |

\[
114 + 9 + 9 + 12 = 144 = 18 \times 8.
\]

**Đây là oracle về business outcomes khi tám rule instances của mỗi arrived record được đánh giá thành công.** Nếu executor chưa chạy, trusted result count=0 và MISSING_RESULT=144; không sao chép oracle này vào “actual results”. Muốn phát hành cần actual ledger matching toàn bộ expected source/rule/reference versions.

### 4.4. Ma trận vi phạm theo logical order

| Order | FAIL | U đáng chú ý | Phân loại |
| --- | --- | --- | --- |
| O03 | CUSTOMER_REQUIRED | CUSTOMER_EXISTS_ASOF | HARD invalid source. |
| O05 | PAID_AMOUNT_POSITIVE | — | HARD validity. |
| O07 | CUSTOMER_EXISTS_ASOF | — | HARD referential. |
| O09 | PAYMENT_AMOUNT_MATCH | — | HARD accuracy. |
| O10 | ARRIVAL_WITHIN_15M | — | SOFT late. |
| O11 | PAYMENT_STATE_ALIGNED | — | HARD consistency. |
| O12 | — | ARRIVAL_WITHIN_15M | Clock-U, soft investigation. |
| O14 | — | CUSTOMER_EXISTS_ASOF | HARD dependency U, HOLD. |
| O16 | ARRIVAL_WITHIN_15M | PAYMENT_AMOUNT_MATCH, PAYMENT_STATE_ALIGNED | HARD dependency U + SOFT late, HOLD. |
| O17 | PAYMENT_INTENT_UNIQUE | — | HARD business uniqueness. |
| O18 | STATUS_DOMAIN | PAID_AMOUNT, AMOUNT_MATCH, STATE_ALIGNED, INTENT_UNIQUE | HARD status fail + dependent U. |

Có **9 unique orders với ít nhất một FAIL**: O03, O05, O07, O09, O10, O11, O16, O17, O18; đúng **9 FAIL rule instances** trong fixture này là trùng số *ngẫu nhiên*, không phải một đẳng thức tổng quát. Nếu một record FAIL hai rules, FAIL instances vượt số unique bad records. Đừng xây dashboard dựa vào việc hai số tình cờ bằng nhau.

### 4.5. Ví dụ các mẫu số và kết luận riêng

\[
\mathrm{SourceCoverage}=\frac{18}{20}=90\%.
\]

\[
\mathrm{EvaluatorCoverage}=\frac{144}{144}=100\%\quad
\text{nếu đủ trusted receipts}.
\]

\[
\mathrm{CustomerRequiredPass}=\frac{17}{18}
\approx94{,}44\%.
\]

\[
\mathrm{PaidAmountValidPass}=\frac{13}{13+1}
\approx92{,}86\%.
\]

\[
\mathrm{AmountAccuracyPass}=\frac{12}{12+1}
\approx92{,}31\%.
\]

\[
\mathrm{TimelinessPass}=\frac{15}{15+2}
\approx88{,}24\%.
\]

Evaluator coverage 100% **không** biến source coverage=90% thành PASS. Accuracy pass≈92,31% trên 13 PAID có evidence đầy đủ; các U/N/A và source missing vẫn phải báo riêng. Tỷ lệ timeliness không có nghĩa 88,24% giao dịch đã được thanh toán thành công.

### 4.6. Nhãn QA cần bao gồm cả trường hợp chưa đủ đo

Một bộ kết quả có thể có:

```text
DATA_OUTCOME: PASS | FAIL | INSUFFICIENT_DATA | NOT_APPLICABLE
EXECUTION_STATE: SUCCEEDED | RETRYABLE_FAILURE | PERMANENT_FAILURE
COLLECTION_STATE: MATCHING_TRUSTED | MISSING_RESULT |
                  STALE_RESULT | DUPLICATE_CONFLICT
PRODUCT_DECISION: ACCEPT | ACCEPT_WITH_ALERT | QUARANTINE |
                  HOLD | REJECT_PUBLICATION | APPROVED_RELEASE
```

Không gộp tất cả vào một boolean `isValid`. `SUCCEEDED + FAIL` nghĩa rule chạy đúng và phát hiện dữ liệu vi phạm; timeout không sinh ra data FAIL, và `NOT_APPLICABLE` có applicability proof khác hoàn toàn `MISSING_RESULT`.

## 5. Phán quyết sản phẩm dựa trên business acceptance gates

### 5.1. Điểm số trung bình không thay thế điều kiện phát hành

Một nhóm có thể đề xuất điểm:

\[
\mathrm{NaiveScore}=\frac{114}{144}=79{,}17\%.
\]

Điểm này **không phải tỷ lệ dữ liệu đạt chất lượng**, bởi mẫu số chứa 12 N/A và 9 U, sáu dimensions có mức rủi ro khác nhau và hai source keys còn mất. Cách tính `114/(114+9)=92{,}68%` cũng chỉ là tỉ lệ PASS trên **tất cả các rule instances được quyết định P/F**, không thể thay business rule-specific gates. Một FAIL accuracy về giá tiền không được bù bằng hàng chục PASS status/domain.

### 5.2. Bảng đánh giá yêu cầu → chứng cứ → verdict

| Requirement | Evidence từ fixture | Target | Verdict |
| --- | --- | --- | --- |
| BR-01 Source completeness | 18/20=90%, O19/O20 missing. | 100% | **Không đạt** |
| BR-02 Measurement completeness | 144/144=100% **nếu giả định 144 receipts đã persist**. | 100% | Đạt trong **oracle đầy đủ**; chưa được nhận là actual nếu ledger rỗng. |
| BR-03 Required/domain | O03 thiếu customer, O18 status invalid. | 0 HARD FAIL | **Không đạt** |
| BR-04 PAID amount validity | O05 amount −20. | 0 HARD FAIL | **Không đạt** |
| BR-05 Payment amount accuracy | O09 130 vs sealed ledger 120; O16 U. | 0 F, 0 unresolved U | **Không đạt** |
| BR-06 Payment-state consistency | O11 PAID/VOIDED; O16 U. | 0 F, 0 unresolved U | **Không đạt** |
| BR-07 Business uniqueness | O17 duplicates confirmed PI08 sale. | 0 duplicate sale | **Không đạt** |
| BR-08 Customer reference | O07 confirmed orphan, O03/O14 U. | 0 F, 0 unresolved U | **Không đạt** |
| BR-09 Arrival timeliness | 15 P/2 F/1 U; applicable 88,24%. | ≥98%, clock U investigated | **Không đạt** |
| BR-10 Required consumers | Chưa có approved product generation để consumers apply. | Applied generation proof | **Chưa đạt/chưa đến bước phát hành** |
| BR-11 Ownership/evidence | Các case chưa được xử lý trong fixture. | Từng issue có owner, evidence | **Cần thiết lập** |

**Kết luận:** `PRODUCT_DECISION=REJECT_PUBLICATION` cho data product cuối ngày theo `contract-v1`. Nhóm vẫn có thể tạo **một bảng cách ly phục vụ điều tra** với watermark/snapshot, gắn `NOT_APPROVED_FOR_FINANCIAL_REPORTING`, ACL và không tự đẩy cho downstream finance. Không gọi bộ lọc “chỉ lấy rows PASS” là một bản phát hành hợp lệ.

### 5.3. Quy tắc policy cho từng row và toàn sản phẩm

Trong fixture:

- HARD FAIL từ required/domain/amount/accuracy/state/uniqueness/reference ⇒ `QUARANTINE` row, đồng thời giữ bằng chứng của các rule khác.
- Không có HARD FAIL nhưng HARD U chưa đủ payment/customer proof ⇒ `HOLD_FOR_EVIDENCE`.
- Chỉ SOFT arrival FAIL/U_CLOCK và không có HARD issue ⇒ `ACCEPT_WITH_ALERT` theo giả định policy của bài, nhưng cần điều tra clock U.
- Không có defect/unknown trong tám rules ⇒ `ACCEPT` cho **row-level staging decision**.
- Product-level source coverage dưới 100%, HARD unresolved issues hoặc missing expected trusted checks ⇒ **REJECT_PUBLICATION**, kể cả row-level ACCEPT.

### 5.4. Đếm kết quả policy đúng thứ tự ưu tiên

| Row action | Logical orders | Số lượng |
| --- | --- | ---: |
| QUARANTINE | O03, O05, O07, O09, O11, O17, O18 | **7** |
| HOLD_FOR_EVIDENCE | O14, O16 | **2** |
| ACCEPT_WITH_ALERT | O10, O12 | **2** |
| ACCEPT | O01, O02, O04, O06, O08, O13, O15 | **7** |
| **Tổng canonical arrivals** | O01..O18 | **18** |

O16 vừa có lateness FAIL vừa có accuracy/state U nên **HOLD**, không đưa vào ACCEPT_WITH_ALERT chỉ vì timeliness là SOFT. O18 status FAIL kèm bốn conditional U nên **QUARANTINE**, nhưng vẫn lưu U để biết những checks chưa có applicability truth. O03 customer FAIL và reference U vẫn quarantine. **Một row action không xóa các rule observations khác.**

### 5.5. Vì sao không thể chốt doanh thu bằng lọc lỗi

Lấy 14 PAID với tổng 1.480 VND:

- Loại O17 (duplicate) còn 1.370 VND nhưng O05 âm, O09 khác ledger, O11 VOIDED, O16 chưa chốt.
- Loại tiếp O05/O09/O11/O16 sẽ làm báo cáo **mất các business events chưa được xử lý**, và vẫn còn hai source keys O19/O20. Tổng như thế có thể xem là **subpopulation đang kiểm tra**, không phải tổng doanh thu kỳ.
- Thay amount O09=120, O05=20 hoặc giả payment state O11 CAPTURED khi chưa có approved source correction là **data fabrication**.
- Việc xóa mọi row có U có thể tạo source completeness defect mới và financial reconciliation gap.

Muốn approved revenue, phải có verified source manifest complete, authoritative payment truth và corrections đúng revision, rule receipts/reconciliation, policy approvals và downstream applied-generation proof.

### 5.6. Có được phát hành một phần không?

Chỉ khi hợp đồng sản phẩm **cho phép rõ** và Finance/risk ký duyệt:

```text
partial publication proposal:
  eligible_scope: verified unaffected partitions only
  excluded_scope: O03,O05,O07,O09,O11,O14,O16,O17,O18
  unresolved_source: O19,O20
  required disclosure: incomplete coverage and unknown amounts
  metric_version: partial-v1
  forbidden_use: final financial settlement
  expiry: explicit
  business_approver: required
  consumer_apply_scope: controlled
```

Với `contract-v1` hiện tại, **không có blanket waiver** cho chốt tài chính; do đó phán quyết mặc định vẫn REJECT_PUBLICATION. Nếu người học đề xuất phát hành một phần, cần chỉ ra người duyệt, consumer được phép, phạm vi, residual risk, ngày hết hạn, điều kiện rollback và không diễn giải tổng partial thành tổng đầy đủ.

### 5.7. Phân biệt “đạt mục tiêu tỷ lệ” và “đã có đủ bằng chứng”

BR-09 98% timeliness cần tính trên source event time/first trusted arrival, không trên worker completion. O12 lag âm phải giữ U clock; không coi `-2≤15` nên PASS. Khi một rule không có trusted result, nó không được đưa vào P/F/U/N/A mà phải tạo `MISSING_RESULT`. Nếu expected=144, 143 receipts matching +1 stale receipt, đúng kết luận là **coverage=143/144**, bất kể count thực tế 144 rows.

### 5.8. Điều kiện chấp nhận mới sau sửa

Một rerun `contract-v1` chỉ đủ điều kiện phát hành khi:

1. O19/O20 có authoritative source records hoặc verified approved manifest correction chứng minh không thực sự expected; tuyệt đối không tự giảm denominator.
2. Các HARD FAIL được source owner sửa/giải thích bằng approved business exception và không còn unresolved conflict.
3. O14/O16 dependent references được sealed/verified; O18 status được xử lý để xác định conditional applicability.
4. Expected rule catalog/instances của **canonical source generation mới** được dựng lại đầy đủ và trusted receipts matches toàn bộ.
5. Timeliness 98% gate đạt hoặc exception có version/scope/approver theo policy.
6. Required consumers nhận và áp đúng final approved generation, Finance chấp nhận reconciliation và source truth.

Đây là **tiêu chí nghiệm thu**, không phải lời hứa các lỗi chắc chắn sửa xong trong một thời hạn ngắn.

## 6. Ưu tiên vấn đề theo rủi ro nghiệp vụ và khả năng xử lý

### 6.1. Severity khác frequency

Một lỗi amount mismatch chỉ gặp một lần có thể ảnh hưởng Finance nghiêm trọng hơn mười cảnh báo trễ 1–2 phút. Đánh giá ít nhất:

| Trục đánh giá | Câu hỏi |
| --- | --- |
| Impact | Có làm sai tiền, quyền lợi khách hàng, compliance hoặc decision quan trọng không? |
| Reach | Có bao nhiêu source keys, payment intents, customers, consumers affected? |
| Confidence | Lỗi đã confirmed bởi independent truth hay chỉ là suspect/U? |
| Reproducibility | Có source revision, rule version, reference snapshot và evidence để tái hiện? |
| Urgency | Trước cutoff Finance, SLA nhận dữ liệu hoặc đối soát downstream? |
| Recurrence | Có dấu hiệu root cause tiếp tục sinh lỗi ở các batch khác? |
| Fix cost/risk | Sửa source hay làm replay có nguy cơ nhân effects hoặc sai version không? |

Không dùng một điểm weighted average để **hợp thức hóa** việc phát hành khi hard gates fail. Điểm ưu tiên hỗ trợ **sắp việc**, không thay quyết định release.

### 6.2. Issue register minh họa

| Issue ID | Phát hiện | Phân loại/impact | Owner đề xuất | Ưu tiên |
| --- | --- | --- | --- | --- |
| INC-01 | O19,O20 không có source data. | Source completeness; totals không đủ. | Order producer/SRE | **P0** |
| INC-02 | O09 amount 130 vs payment 120. | Confirmed accuracy tiền. | Payment/Order source + Finance | **P0** |
| INC-03 | O11 PAID nhưng VOIDED. | Confirmed consistency, risk ghi doanh thu sai. | Payment service + Finance | **P0** |
| INC-04 | O08/O17 cùng PI08 và duplicate confirmed. | Uniqueness, risk double-count sale. | Order producer + Ledger owner | **P0** |
| INC-05 | O05 PAID amount −20. | Validity/contract bug. | Order producer | **P1** |
| INC-06 | O03 customer blank. | Required-field completeness. | Order API owner | **P1** |
| INC-07 | O07 customer C07 không có trong verified registry. | Referential integrity. | Customer registry + Order owner | **P1** |
| INC-08 | O18 UNKNOWN_CODE. | Domain evolution/schema contract. | Order API + Product owner | **P1** |
| INC-09 | O14 customer reference chưa sealed. | Dependent rule U; chưa có truth. | Customer CDC/reference owner | **P1** |
| INC-10 | O16 payment reference chưa sealed, lại đến muộn. | Accuracy/state U + timeliness FAIL. | Payment CDC + Ingestion SRE | **P1** |
| INC-11 | O10 late25 phút, O12 clock -2 phút. | Timeliness/clock monitoring. | Ingestion SRE + Producer time owner | **P2** |

Một incident có thể gom nhiều rows nếu chung root cause, hoặc tách nếu effects khác nhau. Issue IDs trên chỉ là **gợi ý triage**, không phải suy được 11 root causes độc lập từ 9 FAIL instances. Muốn xác nhận root cause cần điều tra producer logs, payment CDC, reference readiness, deployment changes, clock/offset, dedup và downstream lineage.

### 6.3. P0/P1/P2 là lịch phản ứng, không phải “đã biết giải pháp”

- **P0:** Chặn phát hành sai tiền/thiếu nguồn; mở incident, khoanh vùng, bảo toàn evidence, xác nhận authority, tính phạm vi downstream và kế hoạch corrective generation.
- **P1:** Khôi phục contract/registry/readiness, re-evaluate dependent rules; xử lý các lỗi làm gate fail hoặc kéo dài HOLD.
- **P2:** Điều tra clock/lag, cải thiện quan sát, tự động hóa phản hồi và giảm tái phát. Nếu clock defect liên quan legal/tax timestamp, risk owner có thể nâng P0/P1.

Không giả rằng việc tăng severity của một issue làm thay đổi P/F/U/N/A: **severity là business policy**, outcome là kết quả rule có evidence.

### 6.4. Xác nhận nguyên nhân gốc thay vì “sửa tay”

| Triệu chứng | Giả thuyết cần kiểm | Evidence muốn thu |
| --- | --- | --- |
| O19/O20 missing | Producer gap, lost event, cutoff sai, manifest stale, partition blocked. | Source sequence/checkpoint, verified expected manifest, broker offsets, replay ledger. |
| O09 mismatch | Source amount transform, price unit, rounding/FX, payment correction as-of. | Signed payment ledger amount, source payload revision, currency/rate versions. |
| O11 VOIDED | Status sync race, reversed capture, delayed CDC, state transition violation. | Payment event sequence, valid-time and latest sealed state at cutoff. |
| O17 duplicate | Duplicate order creation, one payment intent reused, legitimate split vs bug. | Payment intent contract, order creation lineage, authoritative transaction IDs. |
| O14/O16 U | Reference snapshot incomplete, partition unsealed, dependency timeout. | Readiness/checkpoint, missing region/partition, execution attempts. |
| O12 clock U | Event clock drift, timezone parsing, producer timestamp skew. | NTP/producer clocks, source timestamp provenance, ingestion times. |

Không viết nguồn mới chỉ bằng cách cập nhật final mart; đích của remediation là sửa đúng **authority** và replay/reconcile toàn bộ dependent data products.

### 6.5. Kỹ thuật đơn giản để xếp thứ tự trong cùng một priority

Có thể dùng bảng:

```text
impact severity     : S1/S2/S3/S4
evidence confidence : CONFIRMED / INSUFFICIENT / SUSPECTED
affected source set : verified logical keys
deadline             : cutoff/customer commitment
fix feasibility      : reversible / unknown / high risk
recurrence           : repeated root cause / one-off
business gate        : HARD / SOFT
```

Trong nhóm P0, ưu tiên containment gây **least further damage**; không dùng `confidence=INSUFFICIENT` làm lý do bỏ issue, mà chuyển sang lấy reference/measurement evidence. Các chi phí/rủi ro chưa định giá phải báo rõ thay vì gán 0.

## 7. Kế hoạch cải tiến 0–90 ngày, có owner và criteria

### 7.1. Đầu ra mong đợi của một kế hoạch có thể thực thi

Mỗi workstream có:

```text
workstream_id
business requirement IDs
current defect / baseline value
source of truth and evidence gap
impact/risk/severity
action and owner (source vs DQ vs consumer)
target outcome and acceptance metric
expected source/rule/consumer population
dependencies and timeline (business approved)
rollback/waiver/escalation
verification method and reviewer
cost / effort range / uncertainty
post-release monitoring and recurrence criterion
```

Một câu “cải thiện chất lượng lên 99%” **không phải kế hoạch** nếu không xác định 99% của mẫu số nào, tiêu chí hard gate ra sao, ai sửa, khi nào chốt source/ref truth và ai xác nhận consumer.

### 7.2. Giai đoạn 0 — Containment ngay trong lượt đánh giá

| Hành động | Responsible | Bằng chứng hoàn thành |
| --- | --- | --- |
| Đặt product `HOLD/REJECT_PUBLICATION`; chặn Finance FINAL generation. | Data Product Owner + Finance owner | Release gate record/version và consumer deny-list/ACL. |
| Freeze source/ledger/reference snapshots và truy vết raw attempts. | DQ/SRE + source owners | Manifest checksum, source revision, 19 raw/18 canonical count. |
| Ghi issue register, owner, severity, SLA và affected scope. | Data Steward | 11 issue groups minh họa có owner và evidence request. |
| Bảo toàn authoritative payment facts O09/O11/O17, tránh patch tay approved total. | Payment owner + Finance | Ledger/payment snapshots, source event history. |
| Gắn nhãn `NOT_APPROVED_FOR_FINANCIAL_REPORTING` trên staging reports. | Product owner | Consumer access controls và notification receipt. |

**Tiêu chí thoát containment:** downstream không vô tình dùng số 1.480/1.370 như verified revenue; các upstream evidence không mất vì retry, và danh sách root-cause owners được chỉ định.

### 7.3. Giai đoạn 1 — 1 đến 7 ngày làm việc: khôi phục chứng cứ và nguồn

| Workstream | Phạm vi | Responsible / Accountable | Điều kiện nhận |
| --- | --- | --- | --- |
| WS-SOURCE | O19/O20; source manifest/offset, replay nếu authoritative. | Order Producer / Product Owner | Verified expected−arrived=0 hoặc approved manifest revision, không giảm denominator tùy tiện. |
| WS-PAYMENT | O09/O11/O17; payment truth và status/capture lineage. | Payment Owner / Finance | Mỗi issue có approved correction/exception và exact payment reconciliation. |
| WS-CONTRACT | O03/O05/O18; required fields, domain, positive PAID amount. | Order API / Source Owner | 0 HARD FAIL trong affected cohort và regression tests for unknown/malformed values. |
| WS-REFERENCE | O07/O14/O16; customer/payment snapshots/readiness. | Registry/CDC / DQ Steward | Reference sealed hoặc explicit U escalation; không giả orphan. |
| WS-TIME | O10/O12/O16; event/arrival clock evidence. | Ingestion SRE / Producer | Source clock diagnosis, first arrival proof, bounded late warning. |

**Không** coi “deploy xong code” là thành công. Đầu ra cần source correction hoặc evidence đáng tin, re-evaluation và accepted consumer repair plan.

### 7.4. Giai đoạn 2 — Ngày 8–30: tự động hóa nguồn và đo lường

| Mã | Cải tiến | Chỉ số nghiệm thu |
| --- | --- | --- |
| WS-GATE | Source schema/business contracts trong producer CI và ingestion. | Không tạo new blank/customer/status illegal/PAID nonpositive rows trong certified regression set; source missing alerts hoạt động. |
| WS-RULES | Versioned 8-rule catalog, documented applicability, SQL/Java conformance. | Golden fixture P114/F9/U9/N12, 144 expected, zero silent missing results. |
| WS-LEDGER | Durable expected/attempt/trusted result ledgers và idempotent retries. | 1 authoritative result/check/generation; stale/conflict detection; forced timeout test. |
| WS-REF | Reference snapshot readiness/fencing/as-of and payment state sequence. | U chỉ khi truly incomplete; no false confirmed mismatch/orphan on unsealed ref. |
| WS-UNI | Payment intent business dedup and replay/correction protocol. | O04 transport replay not business duplicate; O17 confirmed duplicate surfaced once; no double-count. |
| WS-MON | DQ/source/consumer independent expected-run monitors, cost/incident lineage. | Source/measure health alerts trigger even if evaluator returns zero rows. |

Kế hoạch này không hứa trên thực tế mọi lỗi sẽ biến mất đúng ngày 30; đó là **mốc xây controls và kiểm bằng test fixtures**. SLA production cần phù hợp capacity, dependencies và owner approval.

### 7.5. Giai đoạn 3 — Ngày 31–60: phát hành có bằng chứng và đối soát downstream

1. Rebuild authoritative canonical snapshot `ORDERS-S2` hoặc generation mới khi source corrections được duyệt.
2. Recreate expected checks từ canonical arrived **sau** source backfill, không tái dùng mẫu số 144 nếu đã có O19/O20.
3. Rerun đầy đủ mandatory rules với pinned payment/customer snapshots và catalog version.
4. Review confirmed FAIL/U/MISSING/STALE theo product policy; mọi exception phải có owner, approval, scope, expiry.
5. Finance sign-off amount/payment ledger reconciliation và loại bỏ confirmed business duplicate bằng authorized correction, không chỉ filter.
6. Seal approved product metric generation và ghi decision/outbox atomically.
7. FINANCE_MART và REVENUE_DASHBOARD apply cùng required generation, chứng minh count/amount/source keys khớp.
8. Reconcile old/new versions và compensations; giữ historical FAIL/timeliness breach nếu backfill tới muộn.

### 7.6. Giai đoạn 4 — Ngày 61–90: đo hiệu quả sửa và chống tái phát

- Theo dõi source completeness và evaluator coverage theo từng batch/partition; ngưỡng theo contract và giờ chốt.
- Theo dõi false positives/negatives bằng independent audit có sampling design, không đo recall chỉ từ known FAIL.
- Theo dõi root-cause reopen/recurrence trên cohort có đủ observation horizon; phân biệt deployed vs source-verified vs consumer-applied vs durably resolved.
- Đo time to detect, time to source correction, time to consumer apply và backlog age, kể cả cases chưa đóng.
- Theo dõi chi phí phòng ngừa/kiểm tra/lỗi nội bộ/lỗi bên ngoài; phân biệt observed delta với causal contribution.
- Review rule coverage, source/reference contract, duplicate handling và release exceptions trong buổi governance định kỳ.
- Tạo regression tests mới từ incidents đã xác nhận và đưa vào producer/SQL/Java release gates.

### 7.7. Ma trận RACI rút gọn

| Công việc | Source Owner | Payment/Registry Owner | DQ Platform | Data Product Owner | Finance/Risk | Consumer Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Khôi phục missing O19/O20 | **R** | C | C | **A** | I | I |
| Xác nhận amount/state truth | C | **R** | C | C | **A** | I |
| Tạo rule receipts + coverage | C | C | **R** | **A** | I | I |
| Quyết định final publication | C | C | C | **R** | **A** | I |
| Consumer applied generation | I | I | C | **A** | C | **R** |
| Duyệt waiver/risk | C | C | C | **R** | **A** | C |

`R=Responsible, A=Accountable, C=Consulted, I=Informed`. Cần một Accountable có quyền phê duyệt cho từng quyết định trong tổ chức thật; bảng trên chỉ là mô hình học. Với các lĩnh vực có nhiều nhóm phê duyệt, tổ chức cần quy trình sign-off riêng, không tự coi ma trận ví dụ là ủy quyền.

### 7.8. Thẻ công việc mẫu có exit criteria định lượng

```yaml
work_item:
  id: "WS-PAYMENT-09"
  requirement: "BR-05"
  business_issue: "O09 amount 130 vs payment ledger 120"
  current_state: "CONFIRMED_HARD_FAIL"
  data_grain: "T1/ORDER_API/B20261210/O09"
  source_snapshot: "ORDERS-S1"
  reference_snapshot: "PAYMENT-R1"
  priority: "P0"
  responsible: "payment-and-order-source-owner"
  accountable: "finance-product-owner"
  requested_action: "investigate authority, approve source correction"
  prohibited_shortcut: "silently overwrite amount with guessed value"
  acceptance:
    - "approved source revision and authoritative ledger evidence"
    - "rule PAYMENT_AMOUNT_MATCH returns trusted PASS on corrected generation"
    - "all dependent DQ rules re-evaluated on same pinned context"
    - "FINANCE_MART and REVENUE_DASHBOARD applied approved generation"
  rollback: "hold financial publication if evidence/version conflict"
  evidence: "synthetic-fixture; real approvals required"
```

### 7.9. Prioritization không phải dự đoán tiết kiệm chắc chắn

Nếu team muốn mô hình hóa chi phí sửa, hãy dùng approved cost events/owner hours, external impact và risk severity; không tự gán 100.000 VND cho mỗi FAIL rồi gọi đó là actual loss. Việc tối ưu appraisal CPU và manual review chỉ được chấp nhận sau khi mandatory measurement/risk guardrails đạt. Bài học này **không đưa ra ROI tiền cụ thể** vì fixture chưa có finance cost truth, exposure distributions và causal comparison.

## 8. PostgreSQL: dựng fixture và kiểm soát ba grains nguồn

Các câu lệnh sau dành cho **schema thực hành mới** `dq_capstone` trong PostgreSQL; không tự chạy trên data warehouse đang phục vụ sản phẩm. Người học cần có quyền tạo schema trong sandbox riêng. Sau khi INSERT, các query ở chương tiếp theo cho oracle minh họa; query SQL không tự thay thế worker receipts đã persisted.

### 8.1. Producer manifest độc lập với các orders đã nhận

```sql
CREATE SCHEMA IF NOT EXISTS dq_capstone;

CREATE TABLE dq_capstone.source_manifests (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    expected_count integer NOT NULL CHECK (expected_count>=0),
    cutoff_at timestamptz NOT NULL,
    sealed boolean NOT NULL,
    verified boolean NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,manifest_id
    )
);

CREATE TABLE dq_capstone.expected_order_keys (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        manifest_id,order_id
    ),
    FOREIGN KEY (
        tenant_id,source_system,batch_id,manifest_id
    ) REFERENCES dq_capstone.source_manifests (
        tenant_id,source_system,batch_id,manifest_id
    )
);

INSERT INTO dq_capstone.source_manifests (
    tenant_id,source_system,batch_id,manifest_id,
    expected_count,cutoff_at,sealed,verified,evidence_ref
)
VALUES (
    'T1','ORDER_API','B20261210','MANIFEST-20',
    20,'2026-12-10 10:00:00+07',
    true,true,'synthetic-producer-manifest'
);

INSERT INTO dq_capstone.expected_order_keys (
    tenant_id,source_system,batch_id,
    manifest_id,order_id
)
SELECT
    'T1','ORDER_API','B20261210',
    'MANIFEST-20',
    'O'||LPAD(n::text,2,'0')
FROM generate_series(1,20) AS sample(n);
```

Trong lab, `sealed=true` và `verified=true` là dữ liệu **giả định** để tính; production cần producer checkpoint/signature, expected partitions/keyspace, cutoff và owner proof. Nếu manifest thực tế chưa verified, không được lấy `20` như sự thật authoritative chỉ vì SQL có 20 hàng.

### 8.2. Raw deliveries giữ event ID tách biệt delivery ID

```sql
CREATE TABLE dq_capstone.raw_order_deliveries (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    delivery_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL CHECK (source_revision>0),
    customer_id text,
    order_status text,
    amount_vnd numeric(18,0) NOT NULL,
    payment_intent_id text,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    payload_fingerprint text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,delivery_id
    )
);

CREATE INDEX raw_order_business_key_idx
ON dq_capstone.raw_order_deliveries (
    tenant_id,source_system,batch_id,
    order_id,source_revision,received_at
);
```

`delivery_id` nhận dạng một lần broker/ingestion giao. `order_id` với tenant/source/batch là business logical event key của fixture. `source_revision` cho phép corrections; **same order ID, same revision, different payload** phải báo conflict, không chọn bản đến sau theo `received_at`.

### 8.3. Insert 18 logical orders

```sql
WITH fixture (
    n,customer_id,order_status,
    amount_vnd,payment_intent_id,lag_min
) AS (
    VALUES
    (1,'C01'::text,'PAID'::text,100::numeric,'PI01'::text,2),
    (2,'C02','PAID',200,'PI02',3),
    (3,' ','PAID',150,'PI03',4),
    (4,'C04','PAID',80,'PI04',1),
    (5,'C05','PAID',-20,'PI05',6),
    (6,'C06','PENDING',60,'PI06',2),
    (7,'C07','PAID',90,'PI07',4),
    (8,'C08','PAID',110,'PI08',3),
    (9,'C09','PAID',130,'PI09',2),
    (10,'C10','PAID',140,'PI10',25),
    (11,'C11','PAID',75,'PI11',3),
    (12,'C12','PAID',95,'PI12',-2),
    (13,'C13','REFUNDED',-40,'PI13',6),
    (14,'C14','PAID',105,'PI14',3),
    (15,'C15','CANCELLED',0,'PI15',5),
    (16,'C16','PAID',115,'PI16',18),
    (17,'C08','PAID',110,'PI08',1),
    (18,'C18','UNKNOWN_CODE',125,'PI18',5)
)
INSERT INTO dq_capstone.raw_order_deliveries (
    tenant_id,source_system,batch_id,
    delivery_id,order_id,source_revision,
    customer_id,order_status,amount_vnd,
    payment_intent_id,event_at,received_at,
    payload_fingerprint
)
SELECT
    'T1','ORDER_API','B20261210',
    'D-O'||LPAD(n::text,2,'0'),
    'O'||LPAD(n::text,2,'0'),
    1,
    customer_id,order_status,amount_vnd,payment_intent_id,
    '2026-12-10 08:00:00+07'::timestamptz
      + n*INTERVAL '1 minute',
    '2026-12-10 08:00:00+07'::timestamptz
      + (n+lag_min)*INTERVAL '1 minute',
    'synthetic-order-payload-O'||LPAD(n::text,2,'0')
FROM fixture;
```

### 8.4. Raw retry O04 (không tạo sale mới)

```sql
INSERT INTO dq_capstone.raw_order_deliveries (
    tenant_id,source_system,batch_id,
    delivery_id,order_id,source_revision,
    customer_id,order_status,amount_vnd,
    payment_intent_id,event_at,received_at,
    payload_fingerprint
)
SELECT
    tenant_id,source_system,batch_id,
    'REPLAY-O04',order_id,source_revision,
    customer_id,order_status,amount_vnd,
    payment_intent_id,event_at,
    received_at+INTERVAL '1 minute',
    payload_fingerprint
FROM dq_capstone.raw_order_deliveries
WHERE tenant_id='T1'
  AND source_system='ORDER_API'
  AND batch_id='B20261210'
  AND order_id='O04'
  AND delivery_id='D-O04';
```

Kỳ vọng **19 raw deliveries** (18 initial +1 replay). Không sinh thêm expected source key cho O04; replay là cùng authoritative revision/payload. Cần giữ raw attempt evidence phục vụ idempotency và RCA ngay cả khi canonical chỉ giữ một order O04.

### 8.5. Nguồn payment truth độc lập

```sql
CREATE TABLE dq_capstone.payment_truth (
    snapshot_id text NOT NULL,
    payment_intent_id text NOT NULL,
    lookup_readiness text NOT NULL CHECK (
        lookup_readiness IN ('READY','NOT_READY')
    ),
    ledger_amount_vnd numeric(18,0),
    payment_state text,
    evidence_ref text NOT NULL,
    PRIMARY KEY (snapshot_id,payment_intent_id),
    CHECK (
        lookup_readiness='NOT_READY'
        OR (
            ledger_amount_vnd IS NOT NULL
            AND payment_state IS NOT NULL
        )
    )
);

INSERT INTO dq_capstone.payment_truth (
    snapshot_id,payment_intent_id,lookup_readiness,
    ledger_amount_vnd,payment_state,evidence_ref
)
VALUES
('PAYMENT-R1','PI01','READY',100,'CAPTURED','syn-pay-01'),
('PAYMENT-R1','PI02','READY',200,'CAPTURED','syn-pay-02'),
('PAYMENT-R1','PI03','READY',150,'CAPTURED','syn-pay-03'),
('PAYMENT-R1','PI04','READY',80,'CAPTURED','syn-pay-04'),
('PAYMENT-R1','PI05','READY',-20,'CAPTURED','syn-pay-05'),
('PAYMENT-R1','PI06','READY',60,'PENDING','syn-pay-06'),
('PAYMENT-R1','PI07','READY',90,'CAPTURED','syn-pay-07'),
('PAYMENT-R1','PI08','READY',110,'CAPTURED','syn-pay-08'),
('PAYMENT-R1','PI09','READY',120,'CAPTURED','syn-pay-09'),
('PAYMENT-R1','PI10','READY',140,'CAPTURED','syn-pay-10'),
('PAYMENT-R1','PI11','READY',75,'VOIDED','syn-pay-11'),
('PAYMENT-R1','PI12','READY',95,'CAPTURED','syn-pay-12'),
('PAYMENT-R1','PI13','READY',-40,'REFUNDED','syn-pay-13'),
('PAYMENT-R1','PI14','READY',105,'CAPTURED','syn-pay-14'),
('PAYMENT-R1','PI15','READY',0,'CANCELLED','syn-pay-15'),
('PAYMENT-R1','PI16','NOT_READY',NULL,NULL,'syn-pay-cdc-gap-16'),
('PAYMENT-R1','PI18','READY',125,'CAPTURED','syn-pay-18');
```

`PI17` không tồn tại như payment intent riêng vì O17 dùng **PI08**. `PI16` có lookup chưa đủ readiness nên accuracy/state checks trả **U** chứ không confirmed FAIL. Các số tiền là data truth synthetic; trên production phải lấy từ authority seal/ledger và valid-time, không suy từ bảng raw order.

### 8.6. Lookup outcome từ customer reference

```sql
CREATE TABLE dq_capstone.customer_lookup_resolution (
    snapshot_id text NOT NULL,
    customer_id text NOT NULL,
    lookup_state text NOT NULL CHECK (
        lookup_state IN (
            'PRESENT','ABSENT_CONFIRMED','NOT_READY'
        )
    ),
    evidence_ref text NOT NULL,
    PRIMARY KEY (snapshot_id,customer_id)
);

INSERT INTO dq_capstone.customer_lookup_resolution (
    snapshot_id,customer_id,lookup_state,evidence_ref
)
SELECT
    'CUSTOMER-R1',
    'C'||LPAD(n::text,2,'0'),
    CASE
      WHEN n=7 THEN 'ABSENT_CONFIRMED'
      WHEN n=14 THEN 'NOT_READY'
      ELSE 'PRESENT'
    END,
    'synthetic-customer-lookup-'
      ||LPAD(n::text,2,'0')
FROM generate_series(1,18) AS x(n)
WHERE n<>3;
```

Đây là **lookup resolution ledger** với trạng thái chứng minh sự có mặt/vắng mặt/readiness, không phải bảng master customer. `C07 ABSENT_CONFIRMED` có proof snapshot sẵn; `C14 NOT_READY` không được suy thành orphan; O03 customer blank không có khóa lookup ⇒ dependent check U.

### 8.7. View canonical của fixture, chỉ cho source revision 1

```sql
CREATE VIEW dq_capstone.canonical_orders AS
WITH ranked AS (
    SELECT
        r.*,
        MIN(received_at) OVER (
            PARTITION BY
                tenant_id,source_system,batch_id,
                order_id,source_revision
        ) AS first_ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY
                tenant_id,source_system,batch_id,
                order_id,source_revision
            ORDER BY received_at,delivery_id
        ) AS rn
    FROM dq_capstone.raw_order_deliveries AS r
    WHERE source_revision=1
)
SELECT
    tenant_id,source_system,batch_id,
    order_id,source_revision,
    customer_id,order_status,
    amount_vnd,payment_intent_id,
    event_at,first_ingested_at,
    payload_fingerprint
FROM ranked
WHERE rn=1;
```

**Giới hạn:** chỉ sử dụng được cho fixture **cùng revision 1, cùng fingerprint có tính nhất quán đã được xác minh**. Trong production, phải kiểm same-revision conflicting payload, approved source correction revision2/3, authoritative selection và source snapshot isolation trước khi tính view trusted.

### 8.8. Truy vấn phát hiện same-revision payload conflict

```sql
SELECT
    tenant_id,source_system,batch_id,
    order_id,source_revision,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT payload_fingerprint)
      AS distinct_payload_fingerprints
FROM dq_capstone.raw_order_deliveries
GROUP BY
    tenant_id,source_system,batch_id,
    order_id,source_revision
HAVING COUNT(DISTINCT payload_fingerprint)>1;
```

Kỳ vọng **0 rows** cho fixture. Một fingerprint có thể thiếu integrity/collision/equality guarantees; production cần stable canonical payload digest/source attestation. Nếu một revision có hai payload khác nhau, **quarantine source conflict**, không chọn bản “đến sau”. Raw replay O04 có cùng payload fingerprint, được canonicalize là một order.

### 8.9. Đối chiếu mẫu số và số tiền raw/canonical

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_capstone.expected_order_keys
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210'
       AND manifest_id='MANIFEST-20') AS expected_source,
    (SELECT COUNT(*)
     FROM dq_capstone.raw_order_deliveries
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210') AS raw_deliveries,
    (SELECT COUNT(*)
     FROM dq_capstone.canonical_orders
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210') AS canonical_arrived,
    (SELECT SUM(amount_vnd)
     FROM dq_capstone.raw_order_deliveries
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210') AS raw_amount_vnd,
    (SELECT SUM(amount_vnd)
     FROM dq_capstone.canonical_orders
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210') AS canonical_amount_vnd,
    (SELECT SUM(amount_vnd)
     FROM dq_capstone.canonical_orders
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210'
       AND order_status='PAID') AS paid_observed_vnd;
```

Kỳ vọng `20 expected,19 raw,18 canonical,1.705 raw,1.625 canonical,1.480 PAID observed VND`. Số `1.480` **không được gọi verified revenue** khi các hard business requirements chưa đạt.

### 8.10. Source anti-join theo cả hai hướng

```sql
WITH expected AS (
    SELECT
        tenant_id,source_system,batch_id,order_id
    FROM dq_capstone.expected_order_keys
    WHERE tenant_id='T1'
      AND source_system='ORDER_API'
      AND batch_id='B20261210'
      AND manifest_id='MANIFEST-20'
),
actual AS (
    SELECT tenant_id,source_system,batch_id,order_id
    FROM dq_capstone.canonical_orders
    WHERE tenant_id='T1'
      AND source_system='ORDER_API'
      AND batch_id='B20261210'
),
missing AS (
    SELECT e.order_id
    FROM expected e
    LEFT JOIN actual a USING (
        tenant_id,source_system,batch_id,order_id
    )
    WHERE a.order_id IS NULL
),
unexpected AS (
    SELECT a.order_id
    FROM actual a
    LEFT JOIN expected e USING (
        tenant_id,source_system,batch_id,order_id
    )
    WHERE e.order_id IS NULL
)
SELECT
    (SELECT COUNT(*) FROM missing) AS missing_count,
    (SELECT STRING_AGG(order_id,',' ORDER BY order_id)
       FROM missing) AS missing_ids,
    (SELECT COUNT(*) FROM unexpected) AS unexpected_count;
```

Kỳ vọng `missing=2,missing_ids='O19,O20',unexpected=0`. Nếu expected count và actual count bằng nhau nhưng một key thiếu/một key lạ, totals có thể bù nhau. **Set reconciliation** bắt được lỗi mà count-only không phát hiện.

### 8.11. Phân hoạch và skew dễ che source thiếu

```sql
WITH expected AS (
    SELECT
        MOD(SUBSTR(order_id,2)::integer,4)
          AS shard_id,
        COUNT(*) AS expected_count
    FROM dq_capstone.expected_order_keys
    GROUP BY 1
),
canonical AS (
    SELECT
        MOD(SUBSTR(order_id,2)::integer,4)
          AS shard_id,
        COUNT(*) AS canonical_count
    FROM dq_capstone.canonical_orders
    GROUP BY 1
),
raw AS (
    SELECT
        MOD(SUBSTR(order_id,2)::integer,4)
          AS shard_id,
        COUNT(*) AS raw_count
    FROM dq_capstone.raw_order_deliveries
    GROUP BY 1
)
SELECT
    e.shard_id,e.expected_count,
    COALESCE(c.canonical_count,0) AS canonical_count,
    COALESCE(r.raw_count,0) AS raw_count,
    e.expected_count-COALESCE(c.canonical_count,0)
      AS missing_count
FROM expected e
LEFT JOIN canonical c USING(shard_id)
LEFT JOIN raw r USING(shard_id)
ORDER BY e.shard_id;
```

Kỳ vọng p0 `5/4/5/missing1`, p1 `5/5/5/0`, p2 `5/5/5/0`, p3 `5/4/4/missing1`. Có thể p0 `raw=expected=5` nhưng **vẫn mất O20** vì O04 retry. Đây là bài kiểm completeness nguồn, không phải một lỗi threading.

## 9. PostgreSQL: tính các rule outcomes để lập business oracle

### 9.1. Tại sao phải tách oracle khỏi trusted execution result?

Query SQL bên dưới tạo **business oracle** cho fixture. Nó tính các điều kiện đã được định nghĩa và kiểm con số kỳ vọng. Nó **không chứng minh** hệ Java/DQ executor đã thực sự chạy đầy đủ, không chứng minh output đã persisted, và không thay bằng chứng rằng snapshot hoặc ledger thật đã sealed. Trong production, tỷ lệ `evaluator_coverage` phải lấy từ **expected rule inventory so với trusted receipts đã ghi**, không lấy từ các hàng mà SQL query có thể tự tính lại.

### 9.2. View kết hợp source với payment/customer reference đúng snapshot

```sql
CREATE VIEW dq_capstone.oracle_results AS
WITH enriched AS (
    SELECT
        o.*,
        p.lookup_readiness AS payment_readiness,
        p.ledger_amount_vnd,
        p.payment_state,
        c.lookup_state AS customer_lookup_state,
        ROW_NUMBER() OVER (
            PARTITION BY
                o.tenant_id,o.source_system,o.batch_id,
                o.payment_intent_id
            ORDER BY o.event_at,o.order_id
        ) AS payment_intent_order
    FROM dq_capstone.canonical_orders AS o
    LEFT JOIN dq_capstone.payment_truth AS p
      ON p.snapshot_id='PAYMENT-R1'
     AND p.payment_intent_id=o.payment_intent_id
    LEFT JOIN dq_capstone.customer_lookup_resolution AS c
      ON c.snapshot_id='CUSTOMER-R1'
     AND c.customer_id=o.customer_id
    WHERE o.tenant_id='T1'
      AND o.source_system='ORDER_API'
      AND o.batch_id='B20261210'
)
SELECT
    e.order_id,
    e.source_revision,
    v.rule_id,
    v.outcome
FROM enriched AS e
CROSS JOIN LATERAL (
    VALUES
    (
      'CUSTOMER_REQUIRED',
      CASE
        WHEN e.customer_id IS NULL
          OR BTRIM(e.customer_id)=''
          THEN 'FAIL'
        ELSE 'PASS'
      END
    ),
    (
      'STATUS_DOMAIN',
      CASE
        WHEN e.order_status IS NOT NULL
         AND e.order_status IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
         )
          THEN 'PASS'
        ELSE 'FAIL'
      END
    ),
    (
      'PAID_AMOUNT_POSITIVE',
      CASE
        WHEN e.order_status IS NULL
          OR e.order_status NOT IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
          )
          THEN 'INSUFFICIENT_DATA'
        WHEN e.order_status<>'PAID'
          THEN 'NOT_APPLICABLE'
        WHEN e.amount_vnd>0
          THEN 'PASS'
        ELSE 'FAIL'
      END
    ),
    (
      'PAYMENT_AMOUNT_MATCH',
      CASE
        WHEN e.order_status IS NULL
          OR e.order_status NOT IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
          )
          THEN 'INSUFFICIENT_DATA'
        WHEN e.order_status<>'PAID'
          THEN 'NOT_APPLICABLE'
        WHEN e.payment_readiness IS DISTINCT FROM 'READY'
          OR e.ledger_amount_vnd IS NULL
          THEN 'INSUFFICIENT_DATA'
        WHEN e.amount_vnd=e.ledger_amount_vnd
          THEN 'PASS'
        ELSE 'FAIL'
      END
    ),
    (
      'PAYMENT_STATE_ALIGNED',
      CASE
        WHEN e.order_status IS NULL
          OR e.order_status NOT IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
          )
          THEN 'INSUFFICIENT_DATA'
        WHEN e.order_status<>'PAID'
          THEN 'NOT_APPLICABLE'
        WHEN e.payment_readiness IS DISTINCT FROM 'READY'
          OR e.payment_state IS NULL
          THEN 'INSUFFICIENT_DATA'
        WHEN e.payment_state='CAPTURED'
          THEN 'PASS'
        ELSE 'FAIL'
      END
    ),
    (
      'PAYMENT_INTENT_UNIQUE',
      CASE
        WHEN e.order_status IS NULL
          OR e.order_status NOT IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
          )
          THEN 'INSUFFICIENT_DATA'
        WHEN e.order_status<>'PAID'
          THEN 'NOT_APPLICABLE'
        WHEN e.payment_intent_id IS NULL
          THEN 'INSUFFICIENT_DATA'
        WHEN e.payment_intent_order>1
          THEN 'FAIL'
        ELSE 'PASS'
      END
    ),
    (
      'ARRIVAL_WITHIN_15M',
      CASE
        WHEN e.first_ingested_at<e.event_at
          THEN 'INSUFFICIENT_DATA'
        WHEN e.first_ingested_at
          >e.event_at+INTERVAL '15 minutes'
          THEN 'FAIL'
        ELSE 'PASS'
      END
    ),
    (
      'CUSTOMER_EXISTS_ASOF',
      CASE
        WHEN e.customer_id IS NULL
          OR BTRIM(e.customer_id)=''
          THEN 'INSUFFICIENT_DATA'
        WHEN e.customer_lookup_state='PRESENT'
          THEN 'PASS'
        WHEN e.customer_lookup_state='ABSENT_CONFIRMED'
          THEN 'FAIL'
        ELSE 'INSUFFICIENT_DATA'
      END
    )
) AS v(rule_id,outcome);
```

**Giả định phạm vi uniqueness:** Business contract của bài xác nhận `ONE_SALE_PER_PAYMENT_INTENT` cho source/batch và đánh O17 là bản sau của PI08. `ROW_NUMBER` tự nó **không** chứng minh hai orders là giao dịch trùng hợp pháp; trong thực tế cần phân biệt split shipment, legitimate partial capture, retry event và order revision trước khi kết luận FAIL. Với source có nhiều producer epochs/partitions, partition uniqueness scope có thể rộng hơn batch; phải dùng authoritative business identity và expected scope.

### 9.3. Tổng hợp outcome từng rule

```sql
SELECT
    rule_id,
    COUNT(*) AS expected_fixture_instances,
    COUNT(*) FILTER (
        WHERE outcome='PASS'
    ) AS p,
    COUNT(*) FILTER (
        WHERE outcome='FAIL'
    ) AS f,
    COUNT(*) FILTER (
        WHERE outcome='INSUFFICIENT_DATA'
    ) AS u,
    COUNT(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    ) AS na
FROM dq_capstone.oracle_results
GROUP BY rule_id
ORDER BY rule_id;
```

Kết quả kỳ vọng:

```text
RULE                       P    F    U   N/A  TOTAL
ARRIVAL_WITHIN_15M         15    2    1    0    18
CUSTOMER_EXISTS_ASOF       15    1    2    0    18
CUSTOMER_REQUIRED          17    1    0    0    18
PAID_AMOUNT_POSITIVE       13    1    1    3    18
PAYMENT_AMOUNT_MATCH       12    1    2    3    18
PAYMENT_INTENT_UNIQUE      13    1    1    3    18
PAYMENT_STATE_ALIGNED      12    1    2    3    18
STATUS_DOMAIN              17    1    0    0    18

TOTAL                     114    9    9   12   144
```

### 9.4. Tính số business records FAIL duy nhất

```sql
SELECT
    COUNT(*) AS distinct_logical_orders_with_fail,
    STRING_AGG(
        order_id,',' ORDER BY order_id
    ) AS confirmed_fail_order_ids
FROM (
    SELECT DISTINCT order_id
    FROM dq_capstone.oracle_results
    WHERE outcome='FAIL'
) AS failed;
```

Kỳ vọng **9 orders:** O03,O05,O07,O09,O10,O11,O16,O17,O18. Đây là `distinct business order IDs có ít nhất một rule FAIL`, **không phải số issue/root cause**, và cũng không phải số khách hàng bị tác động hoặc số bồi hoàn đã trả.

### 9.5. Primary row actions theo policy

```sql
WITH per_order AS (
    SELECT
      order_id,
      BOOL_OR(
        rule_id<>'ARRIVAL_WITHIN_15M'
        AND outcome='FAIL'
      ) AS hard_fail,
      BOOL_OR(
        rule_id<>'ARRIVAL_WITHIN_15M'
        AND outcome='INSUFFICIENT_DATA'
      ) AS hard_u,
      BOOL_OR(
        rule_id='ARRIVAL_WITHIN_15M'
        AND outcome IN ('FAIL','INSUFFICIENT_DATA')
      ) AS soft_issue
    FROM dq_capstone.oracle_results
    GROUP BY order_id
),
actions AS (
    SELECT
      order_id,
      CASE
        WHEN hard_fail THEN 'QUARANTINE'
        WHEN hard_u THEN 'HOLD_FOR_EVIDENCE'
        WHEN soft_issue THEN 'ACCEPT_WITH_ALERT'
        ELSE 'ACCEPT'
      END AS row_action
    FROM per_order
)
SELECT
    row_action,
    COUNT(*) AS order_count,
    STRING_AGG(order_id,',' ORDER BY order_id)
      AS order_ids
FROM actions
GROUP BY row_action
ORDER BY row_action;
```

Kỳ vọng `QUARANTINE=7`, `HOLD_FOR_EVIDENCE=2`, `ACCEPT_WITH_ALERT=2`, `ACCEPT=7`. Tổng 18. Query này xử lý **oracle** và không kiểm executor missing/STALE; với actual results, policy phải bắt **expected-vs-trusted reconciliation trước** khi ra action ACCEPT. Không quyết định ACCEPT từ tập results partial.

### 9.6. Drill-down các rule không đủ bằng chứng

```sql
SELECT
    order_id,rule_id,outcome
FROM dq_capstone.oracle_results
WHERE outcome IN (
    'FAIL','INSUFFICIENT_DATA'
)
ORDER BY order_id,rule_id;
```

Kỳ vọng **9 FAIL rows và 9 U rows**, không gộp chúng thành 18 confirmed data defects. Ví dụ O14 chỉ có CUSTOMER_EXISTS U, còn O18 một status FAIL + bốn dependent U. U thường cần reference readiness/source correction hoặc phân loại scope chứ không tự tạo bản ghi quarantined “sai thực tế”.

### 9.7. Applicable share theo rule, loại bỏ N/A/U đúng cách

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE outcome='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE outcome='FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE outcome='INSUFFICIENT_DATA'
    ) AS unknown_count,
    COUNT(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    ) AS not_applicable_count,
    ROUND(
      COUNT(*) FILTER (
        WHERE outcome='PASS'
      )::numeric
      /NULLIF(
        COUNT(*) FILTER (
          WHERE outcome IN ('PASS','FAIL')
        ),0
      )*100,
      2
    ) AS applicable_pass_pct
FROM dq_capstone.oracle_results
GROUP BY rule_id
ORDER BY rule_id;
```

Kỳ vọng `CUSTOMER_REQUIRED=94,44%`, `PAID_AMOUNT_POSITIVE=92,86%`, `PAYMENT_AMOUNT_MATCH=92,31%`, `ARRIVAL_WITHIN_15M=88,24%`. Khi P+F=0, `NULLIF` cho NULL thay vì 100%. Với production receipts, thêm expected/actual version checks, data evidence và guard against missing trusted results.

### 9.8. Kiểm business duplicate PI08 là hai order IDs, không raw retry

```sql
SELECT
    payment_intent_id,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    STRING_AGG(order_id,',' ORDER BY order_id)
      AS order_ids
FROM dq_capstone.canonical_orders
WHERE order_status='PAID'
GROUP BY payment_intent_id
HAVING COUNT(DISTINCT order_id)>1
ORDER BY payment_intent_id;
```

Kỳ vọng `PI08,2,'O08,O17'`. Đây là **candidate group** từ data; trong fixture ta có additional confirmed business authority. Không tự kết luận từ `COUNT(DISTINCT)>1` khi hợp đồng cho phép shared payment intents; cần kiểm legitimacy, later order designation và source lineage trước khi fail unique.

### 9.9. Accuracy khác validity và payment consistency

```sql
SELECT
    o.order_id,o.order_status,
    o.amount_vnd AS order_amount_vnd,
    p.ledger_amount_vnd,
    p.payment_state,
    p.lookup_readiness
FROM dq_capstone.canonical_orders AS o
LEFT JOIN dq_capstone.payment_truth AS p
  ON p.snapshot_id='PAYMENT-R1'
 AND p.payment_intent_id=o.payment_intent_id
WHERE o.order_id IN ('O05','O09','O11','O16')
ORDER BY o.order_id;
```

Kỳ vọng:

- O05 order −20 = ledger −20, state CAPTURED ⇒ **accuracy PASS** nhưng **validity FAIL**.
- O09 order 130 ≠ ledger 120 ⇒ **accuracy FAIL**, dù amount >0 và state CAPTURED.
- O11 order 75 = ledger 75, state VOIDED ⇒ **consistency FAIL**.
- O16 order 115, ledger not ready ⇒ **accuracy/state U**, không tự gọi mismatch FAIL.

**Không đủ nguồn độc lập thì không có kiểm accuracy đáng tin.** Regex, ranges và amount sign không thay authoritative payment ledger.

## 10. Durable measurement ledger: quyền đếm dữ liệu chỉ từ trusted receipts

### 10.1. Tạo run và rule catalog có version

```sql
CREATE TABLE dq_capstone.dq_runs (
    run_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    payment_snapshot_id text NOT NULL,
    customer_snapshot_id text NOT NULL,
    ruleset_version text NOT NULL,
    policy_version text NOT NULL,
    generation bigint NOT NULL CHECK(generation>0),
    expected_source_count integer NOT NULL,
    expected_check_count integer NOT NULL,
    run_state text NOT NULL CHECK (
        run_state IN (
            'PLANNED','RUNNING','RECONCILING',
            'HELD','SEALED','FAILED'
        )
    )
);

CREATE TABLE dq_capstone.rule_catalog (
    ruleset_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    severity text NOT NULL CHECK (
        severity IN ('HARD','SOFT')
    ),
    mandatory boolean NOT NULL,
    dimension text NOT NULL,
    PRIMARY KEY (ruleset_version,rule_id,rule_version)
);

INSERT INTO dq_capstone.rule_catalog (
    ruleset_version,rule_id,rule_version,
    severity,mandatory,dimension
)
VALUES
('dq-rules-v1','CUSTOMER_REQUIRED','1',
 'HARD',true,'COMPLETENESS'),
('dq-rules-v1','STATUS_DOMAIN','1',
 'HARD',true,'VALIDITY'),
('dq-rules-v1','PAID_AMOUNT_POSITIVE','1',
 'HARD',true,'VALIDITY'),
('dq-rules-v1','PAYMENT_AMOUNT_MATCH','1',
 'HARD',true,'ACCURACY'),
('dq-rules-v1','PAYMENT_STATE_ALIGNED','1',
 'HARD',true,'CONSISTENCY'),
('dq-rules-v1','PAYMENT_INTENT_UNIQUE','1',
 'HARD',true,'UNIQUENESS'),
('dq-rules-v1','ARRIVAL_WITHIN_15M','1',
 'SOFT',true,'TIMELINESS'),
('dq-rules-v1','CUSTOMER_EXISTS_ASOF','1',
 'HARD',true,'REFERENTIAL_CONSISTENCY');

INSERT INTO dq_capstone.dq_runs (
    run_id,source_snapshot_id,
    payment_snapshot_id,customer_snapshot_id,
    ruleset_version,policy_version,generation,
    expected_source_count,expected_check_count,
    run_state
)
VALUES (
    'CAPSTONE-R1',
    'ORDERS-S1','PAYMENT-R1','CUSTOMER-R1',
    'dq-rules-v1','product-policy-v1',1,
    20,144,'PLANNED'
);
```

Trong production, state transition/manifest version và rule catalog cần immutable approvals. Tự thêm một dòng `run_state='SEALED'` không cung cấp evidence; gate phải được chốt trong transaction có kỳ vọng và phiên bản đúng.

### 10.2. Lập 144 expected checks trước khi chạy workers

```sql
CREATE TABLE dq_capstone.expected_checks (
    run_id text NOT NULL REFERENCES dq_capstone.dq_runs,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    payment_snapshot_id text NOT NULL,
    customer_snapshot_id text NOT NULL,
    ruleset_version text NOT NULL,
    PRIMARY KEY (run_id,order_id,rule_id)
);

INSERT INTO dq_capstone.expected_checks (
    run_id,order_id,source_revision,
    rule_id,rule_version,
    source_snapshot_id,payment_snapshot_id,
    customer_snapshot_id,ruleset_version
)
SELECT
    'CAPSTONE-R1',
    o.order_id,o.source_revision,
    r.rule_id,r.rule_version,
    'ORDERS-S1','PAYMENT-R1','CUSTOMER-R1',
    'dq-rules-v1'
FROM dq_capstone.canonical_orders AS o
CROSS JOIN dq_capstone.rule_catalog AS r
WHERE o.tenant_id='T1'
  AND o.source_system='ORDER_API'
  AND o.batch_id='B20261210'
  AND r.ruleset_version='dq-rules-v1'
  AND r.mandatory;

SELECT COUNT(*) AS expected_rule_instances
FROM dq_capstone.expected_checks
WHERE run_id='CAPSTONE-R1';
```

Kỳ vọng 144. O19/O20 thiếu raw source nên **không tạo 16 row-level data FAIL giả**. Nếu business muốn inventory cả 20×8 potential checks, trạng thái của O19/O20 là `BLOCKED_BY_SOURCE_MISSING` với source-level gating; không gán FAIL chỉ vì row source chưa tồn tại.

### 10.3. Attempt log khác authoritative data result

```sql
CREATE TABLE dq_capstone.execution_attempts (
    attempt_id text PRIMARY KEY,
    run_id text NOT NULL,
    order_id text NOT NULL,
    rule_id text NOT NULL,
    worker_id text NOT NULL,
    lease_token bigint NOT NULL,
    execution_state text NOT NULL CHECK (
        execution_state IN (
            'RUNNING','SUCCEEDED',
            'RETRYABLE_FAILURE','PERMANENT_FAILURE'
        )
    ),
    error_code text,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    FOREIGN KEY(run_id,order_id,rule_id)
      REFERENCES dq_capstone.expected_checks (
        run_id,order_id,rule_id
      )
);

CREATE TABLE dq_capstone.trusted_results (
    run_id text NOT NULL,
    order_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    source_revision bigint NOT NULL,
    source_snapshot_id text NOT NULL,
    payment_snapshot_id text NOT NULL,
    customer_snapshot_id text NOT NULL,
    ruleset_version text NOT NULL,
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    committed_attempt_id text NOT NULL
      REFERENCES dq_capstone.execution_attempts(attempt_id),
    decision_fingerprint text NOT NULL,
    committed_at timestamptz NOT NULL,
    PRIMARY KEY (run_id,order_id,rule_id),
    FOREIGN KEY(run_id,order_id,rule_id)
      REFERENCES dq_capstone.expected_checks (
        run_id,order_id,rule_id
      )
);
```

Mỗi retry tạo **attempt ID mới** nhưng cùng logical check key. Primary key của `trusted_results` ngăn hai authoritative rows/cùng check; để hoàn chỉnh production phải bổ sung fencing transaction, kiểm attempt thuộc **đúng check/generation**, source-version CAS, evidence signature, conflict detection và immutable audit. `ON CONFLICT DO NOTHING` **không** được che hai fingerprints khác nhau.

### 10.4. Khi chưa có trusted receipts thì coverage là 0/144, không phải 100%

```sql
SELECT
    COUNT(*) AS expected_checks,
    COUNT(t.order_id) AS persisted_receipts,
    COUNT(*) FILTER(
      WHERE t.order_id IS NULL
    ) AS missing_results
FROM dq_capstone.expected_checks AS e
LEFT JOIN dq_capstone.trusted_results AS t
  ON t.run_id=e.run_id
 AND t.order_id=e.order_id
 AND t.rule_id=e.rule_id
WHERE e.run_id='CAPSTONE-R1';
```

Ngay sau khi tạo tables/expected checks nhưng trước khi workers chạy, kết quả **expected=144, persisted=0, missing=144**. `dq_capstone.oracle_results` vẫn tính được P114/F9/U9/N12 vì nó là logic SQL **mô phỏng**; không được nhầm điều đó với authoritative `trusted_results` đã thực thi.

### 10.5. Matching trusted result cần so mọi phiên bản

```sql
WITH state AS (
    SELECT
      e.run_id,e.order_id,e.rule_id,
      t.outcome,
      CASE
        WHEN t.order_id IS NULL
          THEN 'MISSING_RESULT'
        WHEN t.rule_version<>e.rule_version
          OR t.source_revision<>e.source_revision
          OR t.source_snapshot_id<>e.source_snapshot_id
          OR t.payment_snapshot_id<>e.payment_snapshot_id
          OR t.customer_snapshot_id<>e.customer_snapshot_id
          OR t.ruleset_version<>e.ruleset_version
          THEN 'STALE_RESULT'
        ELSE 'MATCHING_TRUSTED'
      END AS receipt_state
    FROM dq_capstone.expected_checks AS e
    LEFT JOIN dq_capstone.trusted_results AS t
      ON t.run_id=e.run_id
     AND t.order_id=e.order_id
     AND t.rule_id=e.rule_id
    WHERE e.run_id='CAPSTONE-R1'
)
SELECT receipt_state,COUNT(*) AS checks
FROM state
GROUP BY receipt_state
ORDER BY receipt_state;
```

Chỉ tính P/F/U/N/A từ `MATCHING_TRUSTED` đã được xác minh executor `SUCCEEDED` và evidence/attempt provenance; query đơn giản hóa một số constraints, không thay transaction/fencing logic của hệ thật. Nếu 143 checks matching và một stale, coverage=`143/144≈99,31%`, phải giữ run incomplete bất kể bảng receipts có 144 rows.

### 10.6. Inject một lỗi kỹ thuật để hiểu tính bất định

Giả sử O01 `CUSTOMER_REQUIRED` vốn PASS nhưng worker timeout trước khi persist:

```text
expected rule instances         144
trusted matching decisions      143
retryable technical failures      1
missing trusted keys              1

trusted outcomes available:
  P=113, F=9, U=9, N/A=12

DO NOT:
  invent FAIL for O01
  invent PASS to fill coverage
  drop one expected check from denominator
  publish full product because remaining 143 checks finished
```

Khi retry thành công và đúng source/rule version, 144 matching results có thể ghi P114/F9/U9/N12; **business requirements vẫn không đạt** do source gap/hard defects. Completion của executor và chất lượng business là hai câu hỏi khác nhau.

### 10.7. Race và source correction

Nếu payment owner sửa O09 source amount từ 130 thành 120 ở source revision 2, **không cập nhật trực tiếp dòng trusted result cũ bằng last-write-wins**. Cần:

1. Verifiable approved source revision2 và payment authority.
2. New pinned source snapshot/generation, expected check inventory mới.
3. Rule re-evaluation/correctness proof, accounting for all dependent aggregates.
4. Retraction/compensation của contribution cũ theo consumer/business contract.
5. Consumer applied-generation proof, old FAIL/audit retained.

Sau khi chỉ sửa O09, tổng canonical source amount có thể đổi `1.625→1.615 VND` (delta −10), PAID observed sum `1.480→1.470 VND`, payment accuracy F1→0 **nếu không có lỗi khác phát sinh**. Tuy nhiên source O19/O20 vẫn thiếu và các hard violations khác vẫn còn, **không thể publish** chỉ nhờ sửa một source record.

### 10.8. Publication barrier phải kiểm cả input, measurement và policy

```text
INPUT_GATE:
  verified manifest expected key set
  canonical arrived same key set
  no same-revision payload conflicts
  pinned source/reference snapshots

MEASUREMENT_GATE:
  expected rule keys == matching trusted keys
  zero missing/stale/conflicting mandatory results
  rule/result evidence and versions authentic

BUSINESS_GATE:
  zero unresolved HARD FAIL/U
  timeliness SLO or approved exception
  approved financial amount and uniqueness reconciliation

CONSUMER_GATE:
  approved generation and atomic outbox
  all required consumers applied/reconciled generation
```

`Consumer gate` hoàn thành sau phát hành/triển khai tới consumers; trước đó không thể dùng consumer-readiness giả để cấp quyền công bố. Các stages cần version/provenance để review incident và thực hiện rollback nếu một downstream không áp cập nhật.

## 11. Java 17: tự đánh giá sản phẩm theo catalog, policy và evidence

### 11.1. Mục tiêu của chương trình thực hành

Lớp `OrderProductAssessmentDemo` chỉ dùng Java 17 standard library. Nó dựng đúng fixture 20 expected/18 canonical/19 raw, đánh giá tám pure rules mỗi arrived record, kiểm source expected set, tính P/F/U/N/A, áp row policy, kiểm independent refs và so cùng kết quả khi thay số workers. Nó cũng mô phỏng **một check không hoàn tất vì lỗi kỹ thuật** để không nhầm thiếu kết quả với data FAIL.

**Giới hạn chủ động:** Source manifests, payment/customer truth và duplicate business authority là các bảng dữ liệu **giả định** của lab. Chương trình không kết nối payment service, Finance, broker hoặc data warehouse thật, không cung cấp ký số hay consumer applied proof. Thread pool của demo được giới hạn ở 18 tasks nhưng **không** thay thế distributed lease/fencing/outbox; khi chuyển production cần durable ledgers ở chương 10 và kiểm thử fault injection end-to-end.

### 11.2. Chương trình Java 17 — records, fixture và source truth

Lưu **tất cả** nội dung của khối Java duy nhất dưới đây vào file `OrderProductAssessmentDemo.java` trong lab và dùng JDK 17 để compile/run. Không thêm mã phía trước `public final class` và không tách các record top-level. Java sử dụng `BigDecimal` để biểu diễn tổng VND và không dùng `double` cho tiền.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class OrderProductAssessmentDemo {

    enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    enum Rule {
        CUSTOMER_REQUIRED,
        STATUS_DOMAIN,
        PAID_AMOUNT_POSITIVE,
        PAYMENT_AMOUNT_MATCH,
        PAYMENT_STATE_ALIGNED,
        PAYMENT_INTENT_UNIQUE,
        ARRIVAL_WITHIN_15M,
        CUSTOMER_EXISTS_ASOF
    }

    enum ExecutionState {
        SUCCEEDED, RETRYABLE_FAILURE
    }

    enum Action {
        ACCEPT, ACCEPT_WITH_ALERT,
        QUARANTINE, HOLD_FOR_EVIDENCE, RETRY_EVALUATION
    }

    enum CustomerLookup {
        PRESENT, ABSENT_CONFIRMED, NOT_READY
    }

    record Order(
        int number, String customerId, String status,
        long amountVnd, String paymentIntent,
        int firstArrivalLagMinutes
    ) {
        Order {
            if (number<1 || number>20) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_ORDER_NUMBER"
                );
            }
            Objects.requireNonNull(paymentIntent);
        }
        String orderId() {
            return String.format(
                Locale.ROOT,"O%02d",number
            );
        }
        String logicalKey() {
            return "T1|ORDER_API|B20261210|"+orderId();
        }
        long sourceRevision() { return 1L; }
    }

    record Delivery(
        String deliveryId,Order order
    ) {
        Delivery {
            Objects.requireNonNull(deliveryId);
            Objects.requireNonNull(order);
        }
    }

    record PaymentTruth(
        Long amountVnd,String paymentState,
        boolean ready
    ) {}

    record CheckKey(
        String orderId,Rule rule
    ) {}

    record Decision(
        Outcome outcome,String reasonCode
    ) {
        Decision {
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(reasonCode);
        }
    }

    record Receipt(
        CheckKey key,
        ExecutionState execution,
        Decision decision,
        String errorCode
    ) {
        Receipt {
            Objects.requireNonNull(key);
            Objects.requireNonNull(execution);
            if (execution==ExecutionState.SUCCEEDED
                && decision==null) {
                throw new IllegalArgumentException(
                    "SUCCESS_WITHOUT_DECISION"
                );
            }
            if (execution!=ExecutionState.SUCCEEDED
                && decision!=null) {
                throw new IllegalArgumentException(
                    "ERROR_WITH_DATA_OUTCOME"
                );
            }
        }
    }

    static final Set<String> VALID_STATUSES=
        Set.of(
            "PAID","PENDING","REFUNDED","CANCELLED"
        );

    static Order o(
        int number,String customer,String status,
        long amount,String intent,int lag
    ) {
        return new Order(
            number,customer,status,amount,intent,lag
        );
    }

    static List<Delivery> rawOrders() {
        List<Order> orders=List.of(
            o(1,"C01","PAID",100,"PI01",2),
            o(2,"C02","PAID",200,"PI02",3),
            o(3," ","PAID",150,"PI03",4),
            o(4,"C04","PAID",80,"PI04",1),
            o(5,"C05","PAID",-20,"PI05",6),
            o(6,"C06","PENDING",60,"PI06",2),
            o(7,"C07","PAID",90,"PI07",4),
            o(8,"C08","PAID",110,"PI08",3),
            o(9,"C09","PAID",130,"PI09",2),
            o(10,"C10","PAID",140,"PI10",25),
            o(11,"C11","PAID",75,"PI11",3),
            o(12,"C12","PAID",95,"PI12",-2),
            o(13,"C13","REFUNDED",-40,"PI13",6),
            o(14,"C14","PAID",105,"PI14",3),
            o(15,"C15","CANCELLED",0,"PI15",5),
            o(16,"C16","PAID",115,"PI16",18),
            o(17,"C08","PAID",110,"PI08",1),
            o(18,"C18","UNKNOWN_CODE",125,"PI18",5)
        );

        List<Delivery> deliveries=new ArrayList<>();
        for (Order e: orders) {
            deliveries.add(
                new Delivery("D-"+e.orderId(),e)
            );
        }
        deliveries.add(
            new Delivery("REPLAY-O04",orders.get(3))
        );
        return List.copyOf(deliveries);
    }

    static Set<String> expectedSourceKeys() {
        Set<String> expected=new HashSet<>();
        for (int n=1;n<=20;n++) {
            expected.add(String.format(
                Locale.ROOT,
                "T1|ORDER_API|B20261210|O%02d",n
            ));
        }
        return Set.copyOf(expected);
    }

    static List<Order> canonicalize(
        List<Delivery> raw
    ) {
        Map<String,Order> byBusinessKey=
            new LinkedHashMap<>();
        Set<String> deliveryIds=new HashSet<>();

        for (Delivery d : raw) {
            if (!deliveryIds.add(d.deliveryId())) {
                throw new IllegalStateException(
                    "DUPLICATE_DELIVERY_ID"
                );
            }
            Order previous=byBusinessKey.putIfAbsent(
                d.order().logicalKey(),d.order()
            );
            if (previous!=null
                && !previous.equals(d.order())) {
                throw new IllegalStateException(
                    "SAME_KEY_SOURCE_PAYLOAD_CONFLICT"
                );
            }
        }

        List<Order> result=new ArrayList<>(
            byBusinessKey.values()
        );
        result.sort(Comparator.comparingInt(
            Order::number
        ));
        return List.copyOf(result);
    }

    static Map<String,PaymentTruth> paymentTruth() {
        Map<String,PaymentTruth> truth=new HashMap<>();
        truth.put("PI01",new PaymentTruth(100L,"CAPTURED",true));
        truth.put("PI02",new PaymentTruth(200L,"CAPTURED",true));
        truth.put("PI03",new PaymentTruth(150L,"CAPTURED",true));
        truth.put("PI04",new PaymentTruth(80L,"CAPTURED",true));
        truth.put("PI05",new PaymentTruth(-20L,"CAPTURED",true));
        truth.put("PI06",new PaymentTruth(60L,"PENDING",true));
        truth.put("PI07",new PaymentTruth(90L,"CAPTURED",true));
        truth.put("PI08",new PaymentTruth(110L,"CAPTURED",true));
        truth.put("PI09",new PaymentTruth(120L,"CAPTURED",true));
        truth.put("PI10",new PaymentTruth(140L,"CAPTURED",true));
        truth.put("PI11",new PaymentTruth(75L,"VOIDED",true));
        truth.put("PI12",new PaymentTruth(95L,"CAPTURED",true));
        truth.put("PI13",new PaymentTruth(-40L,"REFUNDED",true));
        truth.put("PI14",new PaymentTruth(105L,"CAPTURED",true));
        truth.put("PI15",new PaymentTruth(0L,"CANCELLED",true));
        truth.put("PI16",new PaymentTruth(null,null,false));
        truth.put("PI18",new PaymentTruth(125L,"CAPTURED",true));
        return Map.copyOf(truth);
    }

    static Map<String,CustomerLookup> customers() {
        Map<String,CustomerLookup> states=new HashMap<>();
        for (int n=1;n<=18;n++) {
            if (n==3) continue;
            String id=String.format(
                Locale.ROOT,"C%02d",n
            );
            states.put(id,
                n==7 ? CustomerLookup.ABSENT_CONFIRMED
                : n==14 ? CustomerLookup.NOT_READY
                : CustomerLookup.PRESENT
            );
        }
        return Map.copyOf(states);
    }

    static boolean blankAsciiSpaces(String s) {
        if (s==null) return true;
        for (int i=0;i<s.length();i++) {
            if (s.charAt(i)!=' ') return false;
        }
        return true;
    }

    static boolean knownStatus(String status) {
        return status!=null
            && VALID_STATUSES.contains(status);
    }

    static Decision d(
        Outcome outcome,String reason
    ) {
        return new Decision(outcome,reason);
    }

    static Map<String,Integer> intentOrderIndex(
        List<Order> canonical
    ) {
        List<Order> sorted=new ArrayList<>(canonical);
        sorted.sort(Comparator.comparingInt(
            Order::number
        ));
        Map<String,Integer> seen=new HashMap<>();
        Map<String,Integer> ordinals=new HashMap<>();

        for (Order order:sorted) {
            int nth=seen.merge(
                order.paymentIntent(),1,Integer::sum
            );
            ordinals.put(order.orderId(),nth);
        }
        return Map.copyOf(ordinals);
    }

    static Decision evaluate(
        Rule rule,Order o,
        Map<String,PaymentTruth> payments,
        Map<String,CustomerLookup> customerReference,
        Map<String,Integer> intentOrdinal
    ) {
        boolean known=knownStatus(o.status());
        PaymentTruth payment=payments.get(
            o.paymentIntent()
        );
        return switch (rule) {

            case CUSTOMER_REQUIRED -> {
                boolean missing=blankAsciiSpaces(
                    o.customerId()
                );
                yield missing
                    ? d(Outcome.FAIL,"CUSTOMER_BLANK")
                    : d(Outcome.PASS,"CUSTOMER_PRESENT");
            }

            case STATUS_DOMAIN -> known
                ? d(Outcome.PASS,"STATUS_ALLOWED")
                : d(Outcome.FAIL,"STATUS_OUTSIDE_DOMAIN");

            case PAID_AMOUNT_POSITIVE -> {
                if (!known) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "UNKNOWN_PAID_APPLICABILITY"
                    );
                }
                if (!"PAID".equals(o.status())) {
                    yield d(
                        Outcome.NOT_APPLICABLE,
                        "VERIFIED_NON_PAID"
                    );
                }
                yield o.amountVnd()>0
                    ? d(Outcome.PASS,"PAID_AMOUNT_POSITIVE")
                    : d(Outcome.FAIL,"PAID_AMOUNT_NOT_POSITIVE");
            }

            case PAYMENT_AMOUNT_MATCH -> {
                if (!known) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "UNKNOWN_PAID_APPLICABILITY"
                    );
                }
                if (!"PAID".equals(o.status())) {
                    yield d(
                        Outcome.NOT_APPLICABLE,
                        "VERIFIED_NON_PAID"
                    );
                }
                if (payment==null || !payment.ready()
                    || payment.amountVnd()==null) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "PAYMENT_REFERENCE_NOT_READY"
                    );
                }
                yield payment.amountVnd()==o.amountVnd()
                    ? d(Outcome.PASS,"LEDGER_AMOUNT_MATCH")
                    : d(Outcome.FAIL,"LEDGER_AMOUNT_MISMATCH");
            }

            case PAYMENT_STATE_ALIGNED -> {
                if (!known) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "UNKNOWN_PAID_APPLICABILITY"
                    );
                }
                if (!"PAID".equals(o.status())) {
                    yield d(
                        Outcome.NOT_APPLICABLE,
                        "VERIFIED_NON_PAID"
                    );
                }
                if (payment==null || !payment.ready()
                    || payment.paymentState()==null) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "PAYMENT_STATE_REFERENCE_NOT_READY"
                    );
                }
                yield "CAPTURED".equals(
                    payment.paymentState()
                )
                    ? d(Outcome.PASS,"PAYMENT_CAPTURED")
                    : d(Outcome.FAIL,"PAID_NOT_CAPTURED");
            }

            case PAYMENT_INTENT_UNIQUE -> {
                if (!known) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "UNKNOWN_PAID_APPLICABILITY"
                    );
                }
                if (!"PAID".equals(o.status())) {
                    yield d(
                        Outcome.NOT_APPLICABLE,
                        "VERIFIED_NON_PAID"
                    );
                }
                Integer index=intentOrdinal.get(
                    o.orderId()
                );
                if (index==null) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "MISSING_INTENT_GROUP_PROOF"
                    );
                }
                yield index>1
                    ? d(Outcome.FAIL,"CONFIRMED_INTENT_DUPLICATE")
                    : d(Outcome.PASS,"FIRST_VERIFIED_INTENT_SALE");
            }

            case ARRIVAL_WITHIN_15M -> {
                int minutes=o.firstArrivalLagMinutes();
                if (minutes<0) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "CLOCK_INTEGRITY_UNKNOWN"
                    );
                }
                yield minutes<=15
                    ? d(Outcome.PASS,"ARRIVED_ON_TIME")
                    : d(Outcome.FAIL,"LATE_ABOVE_15M");
            }

            case CUSTOMER_EXISTS_ASOF -> {
                if (blankAsciiSpaces(o.customerId())) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "CUSTOMER_KEY_MISSING"
                    );
                }
                CustomerLookup lookup=
                    customerReference.get(o.customerId());
                if (lookup==null
                    || lookup==CustomerLookup.NOT_READY) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "CUSTOMER_REFERENCE_NOT_READY"
                    );
                }
                yield lookup==CustomerLookup.PRESENT
                    ? d(Outcome.PASS,"CUSTOMER_CONFIRMED")
                    : d(Outcome.FAIL,"CONFIRMED_ORPHAN");
            }
        };
    }

    static List<Receipt> evaluateOneOrder(
        Order order,
        Map<String,PaymentTruth> payments,
        Map<String,CustomerLookup> customers,
        Map<String,Integer> ordinal,
        boolean injectTechnicalFailure
    ) {
        List<Receipt> result=new ArrayList<>();
        for (Rule rule:Rule.values()) {
            CheckKey key=new CheckKey(
                order.orderId(),rule
            );
            if (injectTechnicalFailure
                && "O01".equals(order.orderId())
                && rule==Rule.CUSTOMER_REQUIRED) {
                // A technical attempt failed BEFORE
                // producing any trustworthy outcome.
                result.add(new Receipt(
                    key,
                    ExecutionState.RETRYABLE_FAILURE,
                    null,"SYNTHETIC_EXECUTOR_TIMEOUT"
                ));
            } else {
                result.add(new Receipt(
                    key,ExecutionState.SUCCEEDED,
                    evaluate(
                        rule,order,payments,
                        customers,ordinal
                    ),null
                ));
            }
        }
        return List.copyOf(result);
    }

    static List<Receipt> evaluateInParallel(
        List<Order> canonical,int workers,
        boolean injectTechnicalFailure
    ) throws InterruptedException,ExecutionException {
        if (workers<1 || workers>8) {
            throw new IllegalArgumentException(
                "WORKER_COUNT_OUTSIDE_DEMO_BOUND"
            );
        }
        Map<String,PaymentTruth> payments=paymentTruth();
        Map<String,CustomerLookup> customerRef=customers();
        Map<String,Integer> ordinal=
            intentOrderIndex(canonical);

        ThreadPoolExecutor executor=
            new ThreadPoolExecutor(
                workers,workers,
                0L,TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                new ThreadPoolExecutor.AbortPolicy()
            );
        try {
            List<Future<List<Receipt>>> futures=
                new ArrayList<>();
            for (Order order:canonical) {
                Callable<List<Receipt>> task=() ->
                    evaluateOneOrder(
                        order,payments,customerRef,
                        ordinal,injectTechnicalFailure
                    );
                futures.add(executor.submit(task));
            }
            List<Receipt> results=new ArrayList<>();
            // Collect in stable submission order.
            for (Future<List<Receipt>> f:futures) {
                results.addAll(f.get());
            }
            return List.copyOf(results);
        } finally {
            executor.shutdownNow();
        }
    }

    static Action rowAction(
        Order order,
        Map<CheckKey,Decision> trusted
    ) {
        boolean hardFail=false;
        boolean hardUnknown=false;
        boolean softIssue=false;

        for (Rule rule:Rule.values()) {
            Decision d=trusted.get(
                new CheckKey(order.orderId(),rule)
            );
            if (d==null) {
                return Action.RETRY_EVALUATION;
            }
            if (rule==Rule.ARRIVAL_WITHIN_15M) {
                if (d.outcome()==Outcome.FAIL
                    || d.outcome()
                       ==Outcome.INSUFFICIENT_DATA) {
                    softIssue=true;
                }
            } else {
                if (d.outcome()==Outcome.FAIL) {
                    hardFail=true;
                } else if (
                    d.outcome()==Outcome.INSUFFICIENT_DATA
                ) {
                    hardUnknown=true;
                }
            }
        }

        if (hardFail) return Action.QUARANTINE;
        if (hardUnknown) return Action.HOLD_FOR_EVIDENCE;
        if (softIssue) return Action.ACCEPT_WITH_ALERT;
        return Action.ACCEPT;
    }

    record Report(
        int rawDeliveries,
        int canonicalArrivals,
        int expectedSource,
        int expectedChecks,
        int technicalFailures,
        BigDecimal rawAmountVnd,
        BigDecimal canonicalAmountVnd,
        BigDecimal paidObservedVnd,
        Set<String> sourceMissing,
        Set<CheckKey> missingTrustedChecks,
        Set<String> badLogicalOrders,
        Map<CheckKey,Decision> trusted,
        Map<Outcome,Integer> outcomeCounts,
        Map<Action,Integer> rowActions,
        boolean canPublish
    ) {
        Report {
            sourceMissing=Set.copyOf(sourceMissing);
            missingTrustedChecks=
                Set.copyOf(missingTrustedChecks);
            badLogicalOrders=Set.copyOf(badLogicalOrders);
            trusted=Map.copyOf(trusted);
            outcomeCounts=Map.copyOf(outcomeCounts);
            rowActions=Map.copyOf(rowActions);
        }
    }

    static Report run(
        int workers,boolean injectTechnicalFailure
    ) throws Exception {
        List<Delivery> raw=rawOrders();
        List<Order> canonical=canonicalize(raw);
        Set<String> sourceExpected=expectedSourceKeys();
        Set<String> actualSourceKeys=new HashSet<>();
        BigDecimal rawAmount=BigDecimal.ZERO;
        BigDecimal canonicalAmount=BigDecimal.ZERO;
        BigDecimal paidObserved=BigDecimal.ZERO;

        for (Delivery d:raw) {
            rawAmount=rawAmount.add(
                BigDecimal.valueOf(d.order().amountVnd())
            );
        }
        for (Order o:canonical) {
            if (!actualSourceKeys.add(o.logicalKey())) {
                throw new IllegalStateException(
                    "DUPLICATE_CANONICAL_LOGICAL_KEY"
                );
            }
            canonicalAmount=canonicalAmount.add(
                BigDecimal.valueOf(o.amountVnd())
            );
            if ("PAID".equals(o.status())) {
                paidObserved=paidObserved.add(
                    BigDecimal.valueOf(o.amountVnd())
                );
            }
        }
        if (!sourceExpected.containsAll(
                actualSourceKeys)) {
            throw new IllegalStateException(
                "UNEXPECTED_SOURCE_ORDER_KEY"
            );
        }
        Set<String> sourceMissing=
            new HashSet<>(sourceExpected);
        sourceMissing.removeAll(actualSourceKeys);

        Set<CheckKey> expectedChecks=new HashSet<>();
        for (Order o:canonical) {
            for (Rule rule:Rule.values()) {
                if (!expectedChecks.add(
                        new CheckKey(
                            o.orderId(),rule
                        ))) {
                    throw new IllegalStateException(
                        "DUPLICATE_EXPECTED_RULE_CHECK"
                    );
                }
            }
        }
        List<Receipt> receipts=evaluateInParallel(
            canonical,workers,injectTechnicalFailure
        );

        Map<CheckKey,Receipt> allAttempts=
            new HashMap<>();
        for (Receipt r:receipts) {
            if (!expectedChecks.contains(r.key())) {
                throw new IllegalStateException(
                    "UNEXPECTED_RULE_RECEIPT"
                );
            }
            Receipt old=allAttempts.putIfAbsent(
                r.key(),r
            );
            if (old!=null) {
                throw new IllegalStateException(
                    "DUPLICATE_OR_CONFLICTING_RECEIPT"
                );
            }
        }

        Map<CheckKey,Decision> trusted=new HashMap<>();
        Set<String> badOrders=new HashSet<>();
        Map<Outcome,Integer> outcomes=
            new EnumMap<>(Outcome.class);
        for (Outcome o:Outcome.values()) {
            outcomes.put(o,0);
        }
        int technicalFailures=0;

        for (Receipt r:allAttempts.values()) {
            if (r.execution()
                !=ExecutionState.SUCCEEDED) {
                technicalFailures++;
                // No trusted data outcome for this check.
                continue;
            }
            Decision decision=r.decision();
            trusted.put(r.key(),decision);
            outcomes.merge(
                decision.outcome(),1,Integer::sum
            );
            if (decision.outcome()==Outcome.FAIL) {
                badOrders.add(r.key().orderId());
            }
        }

        Set<CheckKey> missingTrusted=
            new HashSet<>(expectedChecks);
        missingTrusted.removeAll(trusted.keySet());

        Map<Action,Integer> actions=
            new EnumMap<>(Action.class);
        for (Order o:canonical) {
            Action action=rowAction(o,trusted);
            actions.merge(action,1,Integer::sum);
        }

        int hardProblemRows=
            actions.getOrDefault(
                Action.QUARANTINE,0
            ) + actions.getOrDefault(
                Action.HOLD_FOR_EVIDENCE,0
            ) + actions.getOrDefault(
                Action.RETRY_EVALUATION,0
            );

        int timePass=0,timeFail=0,timeUnknown=0;
        for (Order o:canonical) {
            Decision time=trusted.get(new CheckKey(
                o.orderId(),Rule.ARRIVAL_WITHIN_15M
            ));
            if (time==null) continue;
            switch (time.outcome()) {
                case PASS -> timePass++;
                case FAIL -> timeFail++;
                case INSUFFICIENT_DATA -> timeUnknown++;
                case NOT_APPLICABLE -> {
                    throw new IllegalStateException(
                        "TIMELINESS_MUST_BE_CHECKED"
                    );
                }
            }
        }

        boolean timeSloAchieved=
            timePass+timeFail>0
            && 100L*timePass
                >=98L*(timePass+timeFail)
            && timeUnknown==0;

        boolean businessGatesAllowRelease=
            sourceMissing.isEmpty()
            && missingTrusted.isEmpty()
            && technicalFailures==0
            && hardProblemRows==0
            && timeSloAchieved;

        return new Report(
            raw.size(),canonical.size(),
            sourceExpected.size(),
            expectedChecks.size(),
            technicalFailures,
            rawAmount,canonicalAmount,paidObserved,
            sourceMissing,missingTrusted,
            badOrders,trusted,outcomes,actions,
            businessGatesAllowRelease
        );
    }

    static void check(boolean condition,String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static int count(Report report,Outcome outcome) {
        return report.outcomeCounts()
            .getOrDefault(outcome,0);
    }

    static int actions(Report report,Action action) {
        return report.rowActions()
            .getOrDefault(action,0);
    }

    static void checkVnd(
        BigDecimal actual,long expected,String label
    ) {
        check(actual.compareTo(
            BigDecimal.valueOf(expected)
        )==0,label);
    }

    static void assertOracle(Report r) {
        check(r.expectedSource()==20,
            "source expected must be 20");
        check(r.canonicalArrivals()==18,
            "canonical orders must be 18");
        check(r.rawDeliveries()==19,
            "raw attempts must be 19");
        check(r.sourceMissing().size()==2,
            "two expected orders missing");
        check(r.sourceMissing().contains(
            "T1|ORDER_API|B20261210|O19"),
            "O19 source missing"
        );
        check(r.sourceMissing().contains(
            "T1|ORDER_API|B20261210|O20"),
            "O20 source missing"
        );
        check(r.expectedChecks()==144,
            "144 expected mandatory checks");
        check(r.trusted().size()==144,
            "144 trusted decisions");
        check(r.missingTrustedChecks().isEmpty(),
            "zero missing trusted receipts");
        check(r.technicalFailures()==0,
            "zero technical failures");

        check(count(r,Outcome.PASS)==114,"P=114");
        check(count(r,Outcome.FAIL)==9,"F=9");
        check(count(
            r,Outcome.INSUFFICIENT_DATA
        )==9,"U=9");
        check(count(
            r,Outcome.NOT_APPLICABLE
        )==12,"N/A=12");
        check(r.badLogicalOrders().size()==9,
            "nine distinct orders with FAIL");

        checkVnd(r.rawAmountVnd(),1705,
            "raw amount 1705");
        checkVnd(r.canonicalAmountVnd(),1625,
            "canonical amount 1625");
        checkVnd(r.paidObservedVnd(),1480,
            "observed PAID amount 1480");

        check(actions(
            r,Action.QUARANTINE
        )==7,"seven quarantine");
        check(actions(
            r,Action.HOLD_FOR_EVIDENCE
        )==2,"two hold");
        check(actions(
            r,Action.ACCEPT_WITH_ALERT
        )==2,"two soft alerts");
        check(actions(
            r,Action.ACCEPT
        )==7,"seven row-level accepts");
        check(actions(
            r,Action.RETRY_EVALUATION
        )==0,"zero technical retries");
        check(!r.canPublish(),
            "failed business gates => no publication");
    }

    public static void main(String[] args)
        throws Exception {
        Report oneWorker=run(1,false);
        Report fourWorkers=run(4,false);
        assertOracle(oneWorker);
        assertOracle(fourWorkers);
        check(oneWorker.equals(fourWorkers),
            "logical report must not depend on workers");

        // Loss of one PASS due to technical failure:
        // expected inventory stays 144.
        Report injected=run(4,true);
        check(injected.expectedChecks()==144,
            "fault cannot reduce expected checks");
        check(injected.trusted().size()==143,
            "one trusted check missing");
        check(injected.missingTrustedChecks().size()==1,
            "one missing matching result");
        check(injected.technicalFailures()==1,
            "one technical failure");
        check(count(injected,Outcome.PASS)==113,
            "missing check was originally PASS");
        check(count(injected,Outcome.FAIL)==9,
            "data FAIL must not grow");
        check(count(
            injected,Outcome.INSUFFICIENT_DATA
        )==9,"data U unchanged");
        check(count(
            injected,Outcome.NOT_APPLICABLE
        )==12,"N/A unchanged");
        check(actions(
            injected,Action.RETRY_EVALUATION
        )==1,"O01 must retry");
        check(actions(
            injected,Action.ACCEPT
        )==6,"O01 was one accepted row");
        check(actions(
            injected,Action.QUARANTINE
        )==7,"hard failures unchanged");
        check(actions(
            injected,Action.HOLD_FOR_EVIDENCE
        )==2,"dependent holds unchanged");
        check(actions(
            injected,Action.ACCEPT_WITH_ALERT
        )==2,"late/clock alerts unchanged");
        check(!injected.canPublish(),
            "missing rule check blocks publication");

        System.out.println(
            "source 20 expected, 18 canonical, "
            +"19 raw, missing O19/O20"
        );
        System.out.println(
            "rules 144/144, P114 F9 U9 NA12, "
            +"nine distinct bad orders"
        );
        System.out.println(
            "raw 1705, canonical 1625, "
            +"observed PAID 1480 VND"
        );
        System.out.println(
            "actions: Q7 HOLD2 ALERT2 ACCEPT7"
        );
        System.out.println(
            "one-worker/four-worker reports equal"
        );
        System.out.println(
            "fault: expected144/trusted143/missing1, "
            +"P113 F9 U9 NA12"
        );
        System.out.println(
            "PRODUCT_DECISION=REJECT_PUBLICATION"
        );
    }
}
```

### 11.3. Output kỳ vọng từ assertions, không phải log đã thực thi

```text
source 20 expected, 18 canonical, 19 raw, missing O19/O20
rules 144/144, P114 F9 U9 NA12, nine distinct bad orders
raw 1705, canonical 1625, observed PAID 1480 VND
actions: Q7 HOLD2 ALERT2 ACCEPT7
one-worker/four-worker reports equal
fault: expected144/trusted143/missing1, P113 F9 U9 NA12
PRODUCT_DECISION=REJECT_PUBLICATION
```

Trong môi trường lab có JDK 17:

```text
javac OrderProductAssessmentDemo.java
java OrderProductAssessmentDemo
```

Đây là **kết quả dự kiến nếu các assertions và chương trình chạy thành công**; không tuyên bố đã chạy hoặc benchmark mã trong lúc tạo bài học. Một app production cần xử lý raw first-arrival timestamps, physical JDBC snapshots, leases/fencing, storage receipts, signed reference truth, streaming cutoffs và consumer apply; Java demo đã đơn giản hóa lag thành số phút trên canonical record và chỉ xác thực semantic fixture.

### 11.4. Các bất biến mà bài thực hành Java buộc kiểm

1. **Source population:** expected 20 độc lập raw 19/canonical 18, còn O19/O20 thiếu.
2. **Transport retry:** O04 được giao hai lần, nhưng sau canonical vẫn 18 orders.
3. **Business uniqueness:** O17 là **order ID khác** O08 nhưng cùng PI08, không bị canonical transport dedup; rule uniqueness FAIL.
4. **Reference truth:** O09 mismatch, O11 VOIDED, O16 ref not ready, O07 orphan, O14 customer ref not ready.
5. **Outcome types:** P114/F9/U9/N/A12, 144 expected checks; mandatory technical failure giảm trusted xuống143 chứ không tạo data FAIL.
6. **Policy precedence:** HARD FAIL > HARD U > SOFT issue > ACCEPT; O16 HOLD dù timeliness FAIL.
7. **Worker invariance:** pure rules và task-local receipts cho cùng logical report khi chạy một hoặc bốn workers.
8. **Money arithmetic:** raw 1.705, canonical 1.625, PAID observed 1.480 VND bằng `BigDecimal`; cả ba không phải approved financial revenue.
9. **Publication gate:** false dù all 144 checks completed trong baseline, vì source incomplete và hard business defects.
10. **Evidence limitation:** không có Finance consumer applied proof, nên không được diễn giải Java boolean này là đã phát hành thành công.

### 11.5. Những giới hạn quan trọng khi dùng Java vào sản xuất

| Bài lab | Production cần bổ sung |
| --- | --- |
| Typed `record` immutable, raw replay same object. | Signed payload digests, revision2 corrections và conflict event ledger. |
| First lag là trường số phút cố định. | Original `event_at`/`first_received_at`, timezone, producer clock, late-event windows. |
| Payment/customer truths trong memory maps. | Snapshot readiness, bitemporal as-of, CDC offsets, reference completeness. |
| `ROW_NUMBER`/intent ordinal theo fixture. | Verified transaction business identity, partial capture/split-order rules. |
| Bounded task pool ở một JVM. | Distributed queues, leases, fencing, task submission/receipt persistence. |
| Report các decisions trong memory. | Expected/source/run ledger, authoritative trusted receipts và version keys. |
| Một số quy tắc không áp cho non-PAID. | Versioned applicability contracts, schema changes, N/A reason proof. |
| One VND integer unit. | Currency/FX/tax, money rounding, refunds/chargebacks, authoritative settlements. |
| No consumer writer. | Atomic decision/outbox, inbox dedup, applied-generation reconciliation. |
| Deterministic fixture oracle. | Labeled audit, FP/FN, load/chaos tests, privacy/security, incident SLA. |

Nếu worker báo `SUCCEEDED` nhưng rule trả FAIL, đó là **phép đo thành công và dữ liệu sai**. Nếu worker timeout trước khi tạo decision, đó là **lỗi thực thi**, phải retry/halt measurement completeness chứ không mặc định data FAIL. Hai trường hợp khác nhau cả về remediation owner lẫn KPI.

## 12. Thiết kế kiểm thử nghiệm thu và bằng chứng sau sửa

### 12.1. Một test plan tốt có ba tầng

1. **Rule-level:** từng rule có cases PASS/FAIL/U/N/A, boundary/timezone/currency/reference and applicability.
2. **Pipeline-level:** source/raw/canonical keys, expected rule-checks, versioned receipts, retries, source corrections, parallelism và submission failures.
3. **Product-level:** các ngưỡng business, financial reconciliations, protected publication policy, downstream applied version và hậu kiểm vận hành.

Không dùng một unit test `assert amount>0` để tuyên bố sản phẩm chốt tài chính đạt BR-01..BR-11.

### 12.2. Test suite theo sáu chiều

| Test ID | Dimension | Input/hành động | Expected evidence |
| --- | --- | --- | --- |
| TC-C01 | Completeness | O03 customer chỉ space. | CUSTOMER_REQUIRED FAIL; reference dependent U. |
| TC-C02 | Completeness | Manifest chứa O19/O20, nguồn không có. | Missing source set chính xác O19/O20, product HOLD. |
| TC-C03 | Completeness | Không có manifest nhưng có 18 rows. | SOURCE_EXPECTATION_UNVERIFIED, không tự 100% source coverage. |
| TC-V01 | Validity | O05 PAID amount −20. | PAID_AMOUNT_POSITIVE FAIL. |
| TC-V02 | Validity | O18 UNKNOWN_CODE. | STATUS_DOMAIN FAIL; bốn PAID-only checks U. |
| TC-V03 | Validity | O13 REFUNDED −40. | PAID-only checks verified N/A, không FAIL amount PAID. |
| TC-A01 | Accuracy | O09 order130/payment120 sealed. | PAYMENT_AMOUNT_MATCH FAIL. |
| TC-A02 | Accuracy | O16 payment lookup chưa ready. | Trusted U, không confirmed mismatch. |
| TC-S01 | Consistency | O11 PAID/VOIDED. | PAYMENT_STATE_ALIGNED FAIL dù amounts match. |
| TC-S02 | Referential | O07 customer absent confirmed. | CUSTOMER_EXISTS_ASOF FAIL. |
| TC-S03 | Referential | O14 customer snapshot chưa sealed. | CUSTOMER_EXISTS_ASOF U, không orphan FAIL. |
| TC-U01 | Uniqueness | Thêm replay O04 cùng key/revision/payload. | Raw+1, canonical unchanged, business FAIL unchanged. |
| TC-U02 | Uniqueness | O17 cùng PI08, khác order ID, sale duplicate confirmed. | PAYMENT_INTENT_UNIQUE FAIL O17, O08 PASS. |
| TC-T01 | Timeliness | O10 first lag=25 phút. | ARRIVAL_WITHIN_15M FAIL. |
| TC-T02 | Timeliness | O12 lag=−2 phút. | Clock integrity U, không PASS vì số âm nhỏ hơn15. |
| TC-T03 | Timeliness | Exactly 15 phút. | PASS nếu contract gồm biên 15 phút. |

### 12.3. Kiểm tính tương đương SQL/Java

Chạy hai implementations trên **cùng pinned fixture/snapshot/catalog versions**:

```text
for every (order_id, rule_id):
    sql_outcome == java_outcome
    sql_applicability == java_applicability

global:
    20 source expected / 18 canonical / 19 raw
    144 expected checks
    P114 F9 U9 N/A12
    9 distinct orders with FAIL
    7 QUARANTINE / 2 HOLD / 2 ALERT / 7 ACCEPT
    1625 canonical amount / 1480 PAID observed
```

Trong fixture, Java dùng `blankAsciiSpaces` và SQL `BTRIM` mặc định xóa ASCII spaces. Với tabs/Unicode whitespace, **hai phép có thể khác**; trước production phải ban hành normalization contract/version và kiểm negative fixtures, không tự kết luận hai runtime tương đương cho mọi Unicode.

### 12.4. Không cần số lượng FAIL ổn định nếu rule được nâng cấp

Giả sử rule `STATUS_DOMAIN@2` bổ sung trạng thái `AUTHORIZED` theo approved business changes. Để đánh giá cải tiến:

- Giữ `rules-v1` và `rules-v2` có version, effective date và tập các rows affected.
- Dùng shadow evaluation/canary trên cùng pinned source snapshot.
- Nếu outcome đổi từ FAIL→PASS, xác minh business validity thực sự đổi **có chủ đích**, không gọi đó là sửa source.
- Không chép ratio trước/sau cùng biểu đồ mà giấu thay đổi rule definition.
- Finance/risk phê duyệt impact của thay đổi quy tắc nếu nó sửa release gate.

### 12.5. Test missing rule instance khi worker timeout

Inject `O01/CUSTOMER_REQUIRED` technical failure:

```text
expected checks: 144
actual matching trusted: 143
execution failure: 1
missing trusted: 1
observed quality outcomes:
  P113 F9 U9 N/A12
O01 action: RETRY_EVALUATION
product publication: REJECT
```

Một dashboard có 143 actual receipts, tất cả đều `SUCCEEDED`, vẫn thiếu 1 expected check. Không được tính coverage=`143/143=100%`. Để hoàn thành phải retry O01 trên **đúng source/rule/reference snapshot**, hoặc HOLD/escalate nếu deadline/budget hết.

### 12.6. Test stale result và conflicting result

| Tình huống | Kết quả bắt buộc |
| --- | --- |
| Result thuộc `dq-rules-v0` trong run expected v1. | STALE_RESULT, không cộng P/F/U/N/A. |
| Result dùng payment snapshot R2 trong run pin R1. | VERSION_MISMATCH, new generation/re-evaluation. |
| Hai workers cùng evaluation key, cùng fingerprint. | Idempotent duplicate attempt, một trusted result, giữ attempt audit. |
| Hai workers cùng key, outcomes/fingerprints khác. | DUPLICATE_CONFLICT, không last-writer-wins. |
| Worker A lease token cũ commit sau B. | Fencing rejects A; không thay authoritative result. |
| Worker commit rồi mất ACK. | Retry đọc committed result, không nhân quarantine/outbox effect. |
| Full run expected, một partition không submit task. | Independent manifest/run inventory phát missing partition, không PASS. |

### 12.7. Test nguồn correction và downstream retraction

Trong một bài kiểm nâng cao, source owner approved O09 revision2 amount=120. Sau correction:

```text
before current source snapshot:
  O09 amount 130
  PAYMENT_AMOUNT_MATCH = FAIL
  canonical sum 1625; observed PAID sum 1480

after authoritative source revision2:
  O09 amount 120
  PAYMENT_AMOUNT_MATCH = PASS
  canonical sum 1615; observed PAID sum 1470

not automatically fixed:
  O19,O20 missing
  O11 VOIDED, O17 duplicate, O05 amount negative
  O14/O16 source or reference U
  timeliness and other business gates
```

Assert that correction **không** làm tăng canonical order count từ 18 lên 19. Data mart có thể cần update/retract old contribution bằng approved generation, và consumers phải có applied-generation/compensating effects. Audit giữ historical O09 FAIL, không “sửa xóa” bằng ghi đè không có lineage.

### 12.8. Test completeness sau backfill nguồn

Nếu O19/O20 đến muộn và được source verified, số canonical arrivals lên 20. Với tám mandatory rules cho mỗi arrived record, **expected checks generation mới là 160**, không còn 144.

- Không được báo coverage=144/144=100% rồi phát hành generation mới chứa 20 orders mà chưa đánh giá 16 checks mới.
- Đừng tự gán O19/O20 outcomes PASS; cần records, reference readiness, valid payment statuses và timestamps.
- Backfill sau cutoff có thể làm source current coverage đạt 20/20 nhưng **historical timeliness breach** của kỳ cũ vẫn phải lưu.
- Không nới cutoff âm thầm để có vẻ đúng SLA; dùng current vs as-of snapshot metrics riêng.

### 12.9. Testing consumer reconciliation

```text
approved_product_generation = G2
required_consumers = {FINANCE_MART, REVENUE_DASHBOARD}

consumer receipts:
  FINANCE_MART        applied_generation=G2
  REVENUE_DASHBOARD   applied_generation=G1

consumer_applied_coverage = 1/2, not 2/2
product_delivery_complete = false
```

Không dùng `MAX(applied_generation)` để báo consumer set hoàn thành. Cần kiểm **mọi required consumer**, số logical keys, monetary effects, deletion/correction/retraction và stale snapshots. Một release “đã commit trong DQ” chưa phải data product đã đến nơi sử dụng.

### 12.10. Test hiệu năng không được làm yếu kỳ vọng

Benchmark khi tăng workers/shards phải giữ **same source snapshots, expected keys, rule versions và complete business truth**. Các chỉ số:

```text
raw deliveries/s
canonical events/s
trusted matching rule evaluations/s
missing and stale check count
P/F/U/N/A distributions by rule and source
CPU / heap / GC / p95, p99 latency
reference QPS, warehouse I/O, queue backlog
consumer applied-generation latency
```

Không gọi phương án chạy 200k checks/s là “nhanh hơn” nếu nó chỉ đánh giá 70% mandatory rules trong khi phương án cũ chạy 100%; **đúng chất lượng và bao phủ trước, hiệu năng sau**.

### 12.11. Một ma trận nghiệm thu cuối cùng

| Acceptance criterion | Evidence | Result hiện tại | Pass condition sau cải tiến |
| --- | --- | --- | --- |
| AC-01 Expected source complete | Verified expected vs canonical key set | 18/20 FAIL | Missing=0, unexpected=0 hoặc approved manifest correction. |
| AC-02 No source version conflicts | Raw revision/fingerprint/authority | Fixture không conflict | Same key/revision conflicts=0. |
| AC-03 Mandatory measurement complete | Expected checks vs matching trusted results | Oracle 144; actual ledger chưa có | New generation expected=trusted, stale/missing=0. |
| AC-04 Hard validity/reference/accuracy passed | Rule receipts + sealed refs | Multiple hard FAIL/U | Zero unresolved hard FAIL/U hoặc narrowly approved exception. |
| AC-05 No duplicate business payment | Intent authority, original and later orders | O17 FAIL | Zero confirmed duplicate sale in approved view, correct retractions. |
| AC-06 Timeliness meets contract | Event time and first arrival | 88,24%, one clock U | ≥98% applicable and all clock exceptions resolved/approved. |
| AC-07 Financial reconciliation | Approved payment/Finance ledger | Not approved | Exact count/amount/balance agreement per scope. |
| AC-08 Consumer generation adoption | Required consumer receipts | No final generation | All required consumers apply and reconcile approved version. |
| AC-09 Post-release recurrence | Source/consumer monitoring | Not observed | Observation window met, no unapproved recurrence of root cause. |

Những acceptance criteria này giúp biến “đã có cải tiến” thành **bài kiểm có thể làm lại**. Không dùng số chỉ tiêu đẹp trên slides để thay nghiệm thu của cơ quan chịu trách nhiệm.

## 13. Thiết kế bảng điểm sản phẩm có ý nghĩa nghiệp vụ

### 13.1. Bốn lớp scorecard nên trình bày cùng nhau

| Lớp | Chỉ số | Kết quả fixture | Interpretation |
| --- | --- | --- | --- |
| Source integrity | Expected 20 / arrived 18 / missing 2 / raw19 | **90%** coverage | Source incomplete, release blocker. |
| Measurement integrity | Expected 144 / trusted matching ? | **Oracle** 144/144; persisted chưa chứng minh | Không tự coi oracle là evidence executor. |
| Data quality | P114/F9/U9/N/A12 với rule breakdown | Multiple hard FAIL/U | Không đủ business acceptance. |
| Product effect | Row Q7/H2/Alert2/Accept7; consumer G2 pending | **REJECT_PUBLICATION** | Không có approved revenue/consumer apply. |

`Quality score` có thể bổ sung để theo dõi xu thế, nhưng **không** được che gates. Một hệ đánh weighted score 95% vẫn có thể không thể chốt tài chính nếu một amount sai nguồn sự thật hoặc một payment bị đếm hai lần.

### 13.2. Điều gì làm thay đổi score hợp lệ?

Ba kiểu cải thiện khác nhau:

- **Source fix:** same business rule version nhưng source data đúng hơn; đáng tin nếu authoritative correction được xác nhận.
- **Measurement fix:** DQ check coverage/ref readiness cao hơn; số FAIL có thể tăng do phát hiện tốt hơn, không đồng nghĩa nguồn xấu đi.
- **Rule-contract change:** applicability/threshold/domain thay đổi theo business approval; cần rebaseline và versioning, không gọi đó là sửa dữ liệu.

Luôn ghi cả source/ref/rule/policy versions bên cạnh số. Nếu chỉ thay số expected từ 20 xuống 18, source coverage trở thành 100% nhưng **không cải thiện dữ liệu**, trừ khi manifest change được producer/business authority xác nhận hai IDs vốn không expected.

### 13.3. Độ tin cậy phép đo và false positives/false negatives

Với một sampled labeled audit:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

Phải có independent ground truth/label policy, sample design và scope. Nếu chỉ review các records đã FAIL, không ước lượng được false negatives trong nhóm PASS. `U` hoặc `MISSING_RESULT` không được tự coi TP/FP/FN; khi thiếu ground truth phải báo NOT_ESTIMABLE và thêm audit coverage plan.

Trong fixture có 9 confirmed FAIL rule instances, nhưng **không thể suy precision/recall tổng thể** vì chưa có một labeled audit độc lập cho toàn population, có thể còn false negatives trên checks PASS. Business accuracy thật cần payment authority và/hoặc independent invoice truth; status validity PASS không tự chứng minh con số doanh thu đúng.

### 13.4. Chỉ số lỗi theo cả source và business impact

| Metric | Ý nghĩa | Nguy cơ đếm sai |
| --- | --- | --- |
| `failed_rule_instances` | 9 outcome FAIL trên 144 checks trong oracle. | Tưởng là 9 customers. |
| `distinct_bad_orders` | 9 source orders có ≥1 FAIL. | Bỏ source missing O19/O20. |
| `hard_fail_orders` | 7 orders cần QUARANTINE theo policy. | Lẫn O10/O16 late-only/unknown. |
| `hard_unknown_only_orders` | O14/O16 cần HOLD. | Gán U thành PASS hoặc FAIL giả. |
| `confirmed_business_duplicate` | O17 là later duplicate PI08. | Đếm replay O04 như business duplicate. |
| `missing_source_orders` | O19/O20 chưa đến. | Không có row nên coi 0. |
| `payment_truth_discrepancy` | O09 10 VND khác ledger. | Tính thiếu source/ref readiness. |
| `financial_loss_vnd` | **NOT_ESTABLISHED**. | Dùng arithmetic discrepancy làm actual paid loss. |

Chênh 10 VND của O09 là **observed amount discrepancy** trên một record, không tự bằng refund, revenue loss hoặc impact đã trả. Muốn định lượng kinh tế cần invoices, transaction postings, fees, refunds, severity và Finance approval.

### 13.5. Visual status cho stakeholder, không màu xanh giả

```yaml
product_assessment:
  product_id: "ORDER_PAYMENT_DAILY"
  contract: "contract-v1"
  source:
    expected: 20
    arrived: 18
    missing: ["O19","O20"]
    coverage_pct: 90
    status: "FAILED_BUSINESS_GATE"
  measurement:
    oracle_rule_instances: 144
    oracle_outcomes:
      PASS: 114
      FAIL: 9
      INSUFFICIENT_DATA: 9
      NOT_APPLICABLE: 12
    persisted_trusted_receipts: "NOT_OBSERVED_IN_FIXTURE"
    state: "NOT_VERIFIED_FOR_RELEASE"
  business:
    confirmed_hard_fail_orders: 7
    hard_unknown_only_orders: 2
    soft_alert_only_orders: 2
    acceptable_rows_in_staging: 7
    observed_paid_total_vnd: 1480
    approved_revenue_vnd: null
  decision:
    publication: "REJECT_PUBLICATION"
    finance_signoff: "PENDING"
    consumers_applied: "NOT_APPLICABLE_BEFORE_APPROVED_RELEASE"
  evidence_status: "SYNTHETIC_LEARNING_FIXTURE"
```

`oracle_rule_instances=144` và `persisted_trusted_receipts NOT_OBSERVED` là hai trường **cố ý khác nhau**, tránh dashboard nhầm SQL chạy được với executor đã được chứng thực.

## 14. Monitoring pipeline, SLA và vòng phản hồi

### 14.1. Independent heartbeat phải thấy cả những gì không đến

```mermaid
flowchart LR
    X["Expected producer day/partition windows"] --> A["Source gap monitor"]
    X --> B["Run/check inventory monitor"]
    A --> I["Source owner incident"]
    B --> C["Expected rule receipts versus trusted"]
    C -->|missing/stale| D["Executor/SRE incident"]
    C -->|trusted FAIL/U| E["Data source/ref owner incident"]
    E --> F["Approved correction/recheck"]
    F --> G["Versioned product gate"]
    G --> H["Required consumer applied-generation monitor"]
    H --> J["Durability / recurrence and cost analysis"]
```

Nếu DQ workers chết, `count(FAIL)=0` có thể xảy ra vì **không còn ai đo**, không vì dữ liệu tốt. Independent expected-run monitor từ scheduler/manifest phải phát `EXPECTED_RUN_NOT_OBSERVED`, ngay cả khi evaluator không phát heartbeat. Tương tự, cost/finance source thiếu không được tự nhận EF=0.

### 14.2. Chỉ số giám sát bắt buộc

```text
source_expected_keys / canonical_arrived_keys
source_missing_keys / unexpected_keys
raw_delivery_attempts / transport_replays
canonical_source_version_conflicts

expected_rule_instances
trusted_matching_results
P / F / U / N/A / MISSING / STALE / CONFLICT
evaluator_execution_errors and retry age
rule version / source snapshot / reference readiness

confirmed hard issues, soft exceptions, waivers
quarantine backlog and time to source correction
product generation and publication decision
consumer applied-generation coverage
financial reconciliation delta and evidence age
root-cause recurrence and cost of failure
```

Giữ metric labels theo source/rule/owner tier/bounded error code, không chứa customer IDs, raw payment intents hoặc invoice references làm labels cardinality cao. Per-event evidence đặt trong restricted audit store có ACL và retention.

### 14.3. Ba loại SLO khác nhau

| SLO | Mẫu số/trạng thái | Không được nhầm |
| --- | --- | --- |
| Producer completeness | Verified expected key/window by cutoff. | Arrived/raw count và event freshness. |
| DQ evaluation completeness | Expected rule checks có matching trusted receipt đúng deadline. | Số futures được submit hoặc trạng thái worker SUCCEEDED không có receipt. |
| Product/consumer availability | Approved generation đúng contract được required consumers áp trước business deadline. | Source fix deployed hoặc DQ job completed. |

Một ngày có source coverage tốt nhưng payment truth chưa sealed có thể có `HOLD`; một ngày rules P/F đầy đủ nhưng consumer chưa cập nhật không thể nói delivery SLO đạt.

### 14.4. Alert theo loại sự cố có owner

| Alert | Sự kiện | Owner trước tiên |
| --- | --- | --- |
| SOURCE_KEYS_MISSING | O19/O20 không đến cutoff. | Order producer/ingestion SRE. |
| PAYMENT_LEDGER_MISMATCH | O09 verified difference. | Payment/source + Finance. |
| PAYMENT_STATE_CONFLICT | O11 PAID/VOIDED. | Payment service/source owner. |
| BUSINESS_DUPLICATE_INTENT | O17 duplicate PI08. | Order domain owner + Finance. |
| REFERENCE_NOT_READY | O14/O16 U. | Registry/payment CDC owner. |
| CHECK_RESULT_MISSING | Worker O01 technical timeout. | DQ platform/SRE. |
| TIMELINESS_CLOCK_U | O12 negative lag. | Clock/ingestion owner. |
| CONSUMER_VERSION_STALE | Required consumer còn G1 sau approved G2. | Consumer/data product owner. |
| DQ_MONITOR_SILENT | Expected run chưa hiện. | Independent scheduler/SRE. |

Không route một API timeout tới customer source owner như “confirmed customer orphan” khi chưa có reference evidence.

### 14.5. Theo dõi sửa chữa bằng funnel

```text
DETECTED
  -> TRIAGED
    -> SOURCE_FIX_DEPLOYED
      -> SOURCE_CORRECTNESS_VERIFIED
        -> REQUIRED_CONSUMERS_APPLIED
          -> OBSERVING_FOR_RECURRENCE
            -> DURABLY_RESOLVED

possible branches:
  TECHNICAL_RETRY_PENDING
  WAITING_FOR_REFERENCE_TRUTH
  QUARANTINED_FOR_CONFLICT
  REOPENED_ROOT_CAUSE
  WAIVED_BY_APPROVED_POLICY
```

Đo tuổi issues ở mỗi stage, time-to-source-verify, time-to-consumer-apply, recurrence trong horizon đủ quan sát. Ticket trạng thái DONE không là bằng chứng `DURABLY_RESOLVED` nếu consumer còn stale hoặc monitor recurrence chưa chạy đủ.

### 14.6. Giám sát hậu kiểm sau triển khai

Sau một bản cải tiến source/Java rules, đo liên tục:

1. Các lỗi **mới** theo verified source exposure, không chỉ những lỗi cũ đã backfill.
2. FP/FN trên independent labeled sample, kể cả records đã PASS.
3. Source/measurement completeness theo từng partition để phát missing ngoài pipeline.
4. Tỷ lệ U do reference readiness và độ trễ CDC.
5. Confirmed duplicate business intents vs transport retries và legitimate multi-capture.
6. Financial truth reconciliation và change approval.
7. Consumer applied generation, retractions và idempotency.
8. Cost per durable repair, prevention/appraisal/IF/EF với accounting policy versions.

Chỉ gọi một giai đoạn “ổn định” khi scope/horizon, manifest/monitoring readiness và owner phê duyệt được ghi rõ; nếu nguồn thiếu bằng chứng, báo `PROVISIONAL`.

## 15. Đo hiệu quả cải tiến, chi phí và giá trị nghiệp vụ

### 15.1. Năm trục đánh giá sau can thiệp

| Trục | Baseline trong fixture | Kỳ vọng cần đo sau sửa | Evidence |
| --- | --- | --- | --- |
| Completeness | 18/20=90%. | 100% expected source at cutoff; không mất keys. | Producer manifest + canonical anti-join. |
| Measurement trust | Oracle144, actual chưa có; inject143/144. | 100% matching trusted mandatory checks của generation mới. | Expected checks/attempts/results ledgers. |
| Six-dimensional defects | F9/U9 trong fixture. | Zero unresolved HARD F/U theo business gate; SOFT timeliness ≥98%. | Rule breakdown, signed reference and sampling audit. |
| Consumer correctness | No approved generation. | Required consumers cùng approved generation, amount/retractions khớp. | Applied-generation and reconciliation receipts. |
| Repair sustainability | Chưa có root cause histories. | Source fix, rule verification, consumer application và không tái phát trong agreed horizon. | Incident/lineage/cohort monitoring. |

**Không** đặt target “F9→0 ngay sau khi xóa 9 rows”, vì xóa lỗi có thể làm completeness suy giảm. Target phải dựa trên source correction và **đúng population**. Nếu O19/O20 được backfill, mẫu số rule instances tăng 144→160, nên so theo metrics/scope chuẩn hóa.

### 15.2. Biết chỉ số nào được phép tính ngay

Với dữ liệu đã cho, ta tính **chắc chắn dưới giả định fixture**:

- Source missing 2, coverage90%.
- Oracle 144 rule decisions: P114/F9/U9/N/A12.
- Business paid sum quan sát 1.480 VND, **không** là published revenue.
- Duplicate transport O04, confirmed business duplicate O17.
- Timeliness 15/(15+2)=88,24% với một U_CLOCK.
- Row actions Q7/H2/Alert2/Accept7.

Những điều **chưa thể suy**:

- Actual money lost, compensation paid hoặc legal exposure.
- True defect prevalence/recall/precision của toàn data product nếu thiếu independent labeled audit.
- Thời gian/cost thực tế sửa các nguồn, vì chưa có timesheet/cloud invoice.
- Business benefit có thể quy nguyên nhân cho một bản sửa, nếu không có counterfactual.
- Hiệu quả durable 30/60/90 ngày vì chưa có observation window và recurrence results.

### 15.3. Cost of Quality nên đo mà không cộng trùng

Một kế hoạch kinh tế dùng các nhóm:

| Loại | Ví dụ trong tình huống | Cách chứng minh |
| --- | --- | --- |
| Prevention | Sửa producer contract, CI checks, developer training. | Approved project task/invoice và không double-count recurring investment. |
| Appraisal | Chạy SQL/Java rules, reference lookups, independent audit, monitoring. | Billable workload/cost center, price book và verification coverage. |
| Internal failure | Triage, quarantine, source replay, backfill, revalidation. | Incident/job ID, approved labor/cloud amounts và consumer scope. |
| External failure | Refund, report correction, support SLA, downstream incident. | Finance/customer evidence, tránh suy từ rule FAIL counts. |

\[
\mathrm{COQ}=P+A+IF+EF.
\]

Đây là mô hình **phân loại**, không phải phép tự động định giá 1.480 VND observed paid sum thành loss. Một invoice có thể liên quan O09/O11/O17 và nhiều rule FAILs; ghi chi phí bằng unique cost event ID, allocate shares tổng 100% hoặc UNALLOCATED, không nhân invoice lên số affected records.

### 15.4. Lập giả thuyết cải tiến có thể bác bỏ

Ví dụ:

> “Khi bổ sung source contract về `payment_intent_id` và approved uniqueness ledger, số confirmed duplicate business sales trên 10.000 verified expected orders giảm, **không** làm tăng false-positive quarantine ở legitimate partial captures; tất cả affected consumers nhận retraction đúng generation.”

Để kiểm:

1. Chọn baseline/pre-period và cutoff, nguồn, unique sale semantics và rule version.
2. Có independent labeled set cho confirmed duplicates và legitimate splits.
3. Chạy candidate shadow trên cùng source snapshots.
4. Đo FP/FN, cost remediation, duplicate escape rate, consumer applied correctness.
5. Rollout/canary theo risk gate và monitor recurrence, source completeness.
6. Nếu có thể, dùng control/DiD hoặc interrupted time series với pre-trends/seasonality; không gọi observed change là causal savings khi chưa chứng minh.

### 15.5. Một quyết định tiết kiệm không được bỏ chất lượng

Giả sử bỏ `PAYMENT_AMOUNT_MATCH` để tiết kiệm chi phí reference lookup. Hệ có thể tăng throughput và giảm U nếu chỉ **không tính checks đó**, nhưng sẽ bỏ qua O09 mismatch và O16 readiness issue, khiến Finance risk tăng. Nếu BR-05 bắt buộc, không có quyền bỏ rule chỉ vì CPU giảm; tối ưu nên là cache theo pinned snapshot, batch lookup, index, bounded concurrency, hoặc cải thiện reference CDC **mà vẫn giữ expected rule inventory và false-negative guard**.

### 15.6. Mức ưu tiên dựa trên impact × uncertainty × sửa được

Có thể ghi:

```text
issue_scope             amount discrepancies / source gaps / clock
observed impact         confirmed vs unconfirmed
business severity       HARD gate / SOFT SLO / regulatory
probability of recurrence (estimated)
worst credible consequence
estimated prevention + remediation costs
dependency / time to evidence
data-owner approval and rollback
```

Tuyệt đối không đánh `unpriced risk=0 VND`. Một lỗi high severity hiếm có thể được xử lý trước hàng trăm lỗi format gây chi phí nhỏ; “ROI dự báo tốt” không cho quyền bỏ qua mandatory compliance.

### 15.7. So sánh trước/sau phải cùng business semantics

Nếu sau correction:

```text
before (current fixture):
  expected source 20
  arrived 18
  expected checks 144
  source coverage 90%

after O19/O20 backfill:
  expected source 20
  arrived 20
  expected checks 160
  source coverage 100%
```

**Đó chưa phải kết luận all quality PASSED.** 16 rule checks mới cần được chạy, O09/O11/O17 vẫn cần sửa, timeliness/clock phải review và consumer proof chưa có. Metric improvements phải báo cùng rule/catalog versions, run generation, source reference as-of và denominator.

### 15.8. Theo dõi bền vững thay vì số ticket DONE

Một repair case có thể trải qua:

```text
SOURCE_FIX_DEPLOYED
    -> SOURCE_VERIFIED
        -> REQUIRED_CONSUMERS_APPLIED
            -> OBSERVED_30D_NO_RECURRENCE
                -> DURABLY_RESOLVED
```

Một case chưa đủ 30 ngày sau consumer apply là **right-censored/OBSERVING**, không được tính “không tái phát”. Nếu user-facing data đã sửa ở source nhưng consumer còn bản cũ, closure chưa đạt. Với khoản chi phí, dùng cost per **durably resolved case** có scope/horizon và approval, không dùng số bản commit làm successful repairs.

### 15.9. Kế hoạch ngân sách rủi ro thay vì một ước lượng tiền tưởng tượng

| Workstream | Nguồn chi phí cần thu | Dữ liệu thiếu | Cách đưa vào business case |
| --- | --- | --- | --- |
| WS-SOURCE | SRE hours, message replay, source compute. | Job invoices/time sheets. | Estimated range, not realized until verified. |
| WS-PAYMENT | Payment/Finance analysis, ledger correction, audit. | Settlement actuals/chargebacks. | Impact by verified transaction ID. |
| WS-RULES | Engineering/compute/reference QPS. | Price book/cost center. | Marginal appraisal cost subject to coverage. |
| WS-REF | CDC capacity, snapshot production, delayed SLA. | Reference load/runtime stats. | Model readiness gains and reduced U. |
| WS-UNI | Dedup coding and consumer compensations. | Legitimate split labels/actual duplicate exposure. | FP/FN and net impact scenarios. |
| WS-MON | Monitoring infrastructure/incident response. | Existing alert coverage/cost. | Prevention of blind spots, not only raw FAIL count. |

Không cộng đồng thời **khoản mất doanh thu dự báo** và **khoản bồi hoàn thực trả** nếu cả hai đã mô tả cùng một tác động; phân biệt realized, allocated, expected scenarios và unpriced risks.

## 16. Vận hành phát hành: từ HOLD tới approved generation

### 16.1. Trạng thái nên là state machine có phiên bản

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> EVALUATING: freeze expected populations
    EVALUATING --> RECONCILING: workers persisted evidence
    RECONCILING --> HELD: missing source / hard FAIL / U / stale
    HELD --> EVALUATING: approved source/ref correction generation
    RECONCILING --> APPROVED: all gates met + signoffs
    APPROVED --> PUBLISHING: atomic decision + outbox
    PUBLISHING --> CONSUMER_APPLIED: required consumer receipts
    CONSUMER_APPLIED --> OBSERVING: monitor stability
    OBSERVING --> CLOSED: no recurrence + horizon met
    OBSERVING --> HELD: confirmed regression
```

Đây là mô hình **logic**; không có nghĩa mọi process runtime giống nhau. Các state transitions cần durable audit, source/reference/policy versions, owner và fencing/idempotency. Bản `APPROVED` chưa tự chứng minh consumers đã áp; trạng thái `CONSUMER_APPLIED` cần independent receipts.

### 16.2. Một runbook từng bước trong ngày chốt

1. **Collect:** lấy verified producer expected manifest cho cutoff, kiểm source partitions/O19/O20, cố định raw delivery evidence và source versions.
2. **Canonicalize:** chặn same-revision payload conflict, dedup O04 transport replay, xác minh business uniqueness O08/O17 ở authority.
3. **Freeze references:** kiểm payment/customer snapshot readiness/valid-time trước khi chạy dependent rules.
4. **Plan:** lập expected rule inventory từ canonical source snapshot × mandatory catalog; không lấy actual successful worker counts làm expected.
5. **Execute:** SQL/Java rules typed P/F/U/N/A, attempts riêng technical statuses, bounded retry và source/ref context pin.
6. **Reconcile:** expected−trusted check sets, version/evidence conflicts; measurement incomplete ⇒ HOLD, không gán data FAIL.
7. **Assess:** business gates BR-01..BR-11, record actions và batch publication scope; đã có hard gaps ⇒ REJECT.
8. **Remediate:** source owner fix, payment/customer reference readiness, re-evaluate đúng generation, release approvals.
9. **Publish:** atomically ghi decision/outbox cho approved generation, đúng business consumer scope.
10. **Verify:** required consumers applied generation, exact order/payment/retraction reconciliation; alerts và 30/60/90-day recurrence.

### 16.3. Mẫu decision record

```yaml
publication_decision:
  decision_id: "SYN-DEC-B20261210-001"
  product_id: "ORDER_PAYMENT_DAILY"
  contract_version: "contract-v1"
  source_snapshot: "ORDERS-S1"
  payment_snapshot: "PAYMENT-R1"
  customer_snapshot: "CUSTOMER-R1"
  ruleset_version: "dq-rules-v1"
  policy_version: "product-policy-v1"
  source_expected: 20
  source_arrived: 18
  missing_source_keys: ["O19","O20"]
  quality_oracle:
    P: 114
    F: 9
    U: 9
    NA: 12
  trusted_execution_evidence: "NOT_PERSISTED_BY_THIS_EXAMPLE"
  failed_requirements: [
    "BR-01","BR-03","BR-04","BR-05",
    "BR-06","BR-07","BR-08","BR-09"
  ]
  decision: "REJECT_PUBLICATION"
  approved_revenue_vnd: null
  finance_approval: "NOT_GRANTED"
  exception_scope: null
  owner: "synthetic-product-owner"
  evidence_type: "synthetic-training-fixture"
```

`null` approved revenue là **chưa đủ điều kiện xác nhận**, không phải con số 0 VND. Báo cáo không nên hiện “zero revenue” vì dữ liệu chưa đáng tin; điều đó có thể gây quyết định nghiêm trọng tương tự phát doanh thu sai.

### 16.4. Durable publication/consumer ledger (lược đồ tham khảo)

```sql
CREATE TABLE dq_capstone.product_generations (
    product_id text NOT NULL,
    generation_id text NOT NULL,
    contract_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    ruleset_version text NOT NULL,
    policy_version text NOT NULL,
    generation_state text NOT NULL CHECK (
        generation_state IN (
            'HELD','APPROVED','PUBLISHING',
            'PUBLISHED','REVOKED'
        )
    ),
    evidence_ref text NOT NULL,
    PRIMARY KEY(product_id,generation_id)
);

CREATE TABLE dq_capstone.consumer_apply_receipts (
    product_id text NOT NULL,
    generation_id text NOT NULL,
    consumer_id text NOT NULL,
    applied_at timestamptz NOT NULL,
    consumer_checkpoint text NOT NULL,
    reconciliation_evidence_ref text NOT NULL,
    PRIMARY KEY (
        product_id,generation_id,consumer_id
    ),
    FOREIGN KEY(product_id,generation_id)
      REFERENCES dq_capstone.product_generations (
        product_id,generation_id
      )
);
```

Lược đồ chưa mô tả toàn bộ ownership, expected consumer IDs, source/target transaction integrity, outbox/inbox, signing và ISO/SLA controls. **Không INSERT một generation APPROVED vào fixture còn FAIL**; SQL DDL chỉ minh họa yêu cầu có nơi lưu audit/generation receipts khi sản phẩm được duyệt thật.

### 16.5. Điều kiện rollback và reopen

Một approved generation phải được **revoke/compensate** nếu:

- Manifest correction cho thấy còn source keys missing hoặc unexpected.
- New independent payment truth bác bỏ amount/state đã xác nhận.
- Một source revision/same-key payload conflict bị phát hiện sau phát hành.
- Required consumer áp sai generation hoặc effect lặp.
- Rule version incompatibility/normalization issue tạo false quality approval.
- Business/risk owner rút exception hoặc phát hiện policy approval sai.

Khi rollback, giữ old/new snapshots và reconcile consumer effects; không xóa lịch sử đã phát hành hoặc sửa `event_at` để “chữa” late SLA.

### 16.6. Khi partial release được chấp thuận đúng thẩm quyền

Nếu một sản phẩm khác (không phải `contract-v1` final finance) cho phép partial:

```text
partial_run:
  unique product_generation_id
  eligible_source partitions / logical order keys
  excluded_missing or quarantined keys
  denominator explicitly bound to eligible scope
  source and rule versions pinned
  label "PARTIAL / NOT FINAL SETTLEMENT"
  impacted consumers approved and isolated
  exact remaining gap and expiry
  owner + risk approval + rollback trigger
```

Không đem sum của partial scope trình bày như `SUM over complete source manifest`. Nếu không thể enforce consumer isolation, **không phát hành partial** dù có waiver trên ticket.

### 16.7. Consumer reconciliation không chỉ so row count

Một mart có cùng 18 rows nhưng amount O09 vẫn 130 trong khi source correction thành 120; count bằng nhau không chứng minh consistency. Ngoài expected key set, phải so:

- Approved generation/source revision.
- Payment intent business uniqueness và keys excluded/compensated.
- Amount/currency/state truth by key, aggregates and reconciliation deltas.
- Timeliness and source manifest cutoff semantics.
- Audit of applied retraction/compensation and idempotency.
- Every required consumer independently, không chỉ consumer nhanh nhất.

### 16.8. Chi phí vận hành và những việc chưa nên làm

Khi gặp hard accuracy/financial mismatch, ưu tiên **containment và bảo toàn tiền/sự thật**, không chạy lại vô hạn để “đạt KPI”. Reprocessing/retry phải idempotent, bounded và có cost owner. Đừng cho AI/heuristic tự phát sinh số tiền missing O19/O20, hoặc tự tạo customer C07 để biến referential FAIL thành PASS.

## 17. Anti-pattern trong đánh giá sản phẩm và kế hoạch cải tiến

### 17.1. Nhầm “hình thức đúng” với “nghiệp vụ đạt”

| Anti-pattern | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| JSON parse thành công → product PASS. | O05/O09/O11 vẫn sai về dấu tiền, ledger, state. | Kiểm sáu chiều và independent truth. |
| Chỉ áp regex/NOT NULL. | Không phát hiện missing source keys hoặc payment duplicate. | Source manifest/ledger/reference/uniqueness rules. |
| `SUM(PAID)` coi là doanh thu đã chốt. | 1.480 VND chứa nhiều lỗi và thiếu hai source keys. | Release gates + Finance reconciliation. |
| Sửa O09 bằng `UPDATE amount=120` ngay trên mart. | Không có approved source revision, upstream còn sai. | Source owner correction, new generation, downstream retraction. |
| Xóa mọi rows FAIL rồi tăng tỷ lệ PASS. | Mất source completeness và business amounts. | Quarantine riêng, repair source, expected key reconciliation. |
| Dùng một `average quality score` để bù accuracy FAIL. | Hard payment mismatch bị các PASS rẻ tiền che. | Hard gates tách khỏi weighted score. |

### 17.2. Đếm sai source, rule và uniqueness

| Anti-pattern | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| 19 raw deliveries = 19 expected orders. | O04 replay che nguồn missing. | Expected=20, canonical=18, raw=19. |
| Two deliveries O04 = confirmed duplicate sale. | False positive uniqueness. | Stable source logical key/revision, dedup transport. |
| O08/O17 cùng PI08 = một order do dùng PI làm canonical key. | Mất bằng chứng source tạo hai orders, che business duplicate. | Canonical theo order ID; unique business check theo intent. |
| `COUNT(*)` total bằng nhau ⇒ source complete. | Missing key/unexpected key có thể bù nhau. | Two-way set anti-join. |
| Auto giảm expected manifest từ20→18. | Source coverage thành100% giả. | Producer-approved manifest correction hoặc backfill. |
| Backfill O19/O20 nhưng expected checks vẫn144. | Bỏ 16 mandatory checks mới. | New generation expected20×8=160. |
| Source revision2 cộng như order mới. | Amount/counts bị nhân bản. | Current authoritative revision plus retraction. |
| Giả rằng uniqueness group chỉ cần cùng text PI08. | Legitimate split/partial capture có thể bị đánh sai. | Verified transaction semantics and labeled truth. |

### 17.3. Đánh tráo U/N/A/MISSING/FAIL

| Anti-pattern | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| O18 UNKNOWN_CODE ⇒ PAID-only N/A. | Không xác minh được applicability. | Status FAIL, conditional U. |
| O16 payment ref chưa sealed ⇒ amount mismatch FAIL. | False financial defect, quarantine sai. | U/REFERENCE_NOT_READY và recheck. |
| Payment API timeout ⇒ orphan/payment FAIL. | Lỗi kỹ thuật bị gọi data defect. | Executor retryable failure/no data outcome. |
| O12 lag âm ⇒ PASS vì số âm ≤15. | Clock integrity defect bị che. | Timeliness U_CLOCK, source clock RCA. |
| O03 customer blank nhưng customer existence FAIL. | Không thể chứng minh orphan từ empty key. | Customer required FAIL, dependent lookup U. |
| 144 SQL oracle rows ⇒ evaluator coverage 100%. | Không có trusted worker receipts nhưng dashboard xanh. | Expected-vs-persisted result reconciliation. |
| 143 actual, 1 stale ⇒ coverage144/144. | Stale version che missing matching result. | Match source/rule/ref/generation fingerprint. |
| `P/(P+F+U+N/A)` gọi là pass share. | U/N/A làm méo applicability. | P/(P+F) kèm coverage/U/N/A. |

### 17.4. Sửa chữa sai trọng tâm

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Deploy một rule mới rồi đóng hết incidents. | Rule mới không sửa source facts. | Source correction, re-evaluation, consumer apply. |
| Source O09 sửa nhưng Finance mart vẫn revision1. | Consumer tiếp tục dùng sai amount. | Applied-generation proof và compensation/retraction. |
| Ticket DONE = sửa bền vững. | Chưa có recurrence horizon/monitoring. | Durable closure state machine. |
| Viết workaround che PI08 duplicate tại consumer. | Root cause vẫn phát nhiều orders. | Producer fix, verified unique intent authority. |
| Tắt PAID_AMOUNT rule để giảm số FAIL. | Measurement scope thu hẹp, risk tăng. | Source contract hoặc tối ưu execution, không bỏ hard rule. |
| Ghi mỗi rule FAIL thành một incident chi phí riêng. | Double-count khi nhiều rules cùng một record/root cause. | Stable issue/root-cause/cost-event grain. |
| “Fix all within 24 hours” không owner/capacity. | Cam kết không có tính khả thi/bằng chứng. | Milestones/phụ thuộc/owner/acceptance criteria. |

### 17.5. Performance và concurrency không cứu được dữ liệu sai

- `ConcurrentHashMap.put(latest)` không chọn source revision authoritative nếu worker completion order khác producer sequence.
- `LongAdder` đếm 19 deliveries rất chính xác nhưng source expected là20 và canonical chỉ18.
- `parallelStream` không giữ order cho stateful rules theo producer sequence nếu không keyed partition/boundary state.
- `double` cộng tổng VND có thể phụ thuộc reduction order, trong khi `BigDecimal`/`NUMERIC` có contract chính xác hơn.
- `CompletableFuture.allOf(submitted)` không biết những source windows/checks chưa được submit.
- `ON CONFLICT DO NOTHING` có thể che contradictory result fingerprints nếu không đọc/so version.
- Retry worker sau mất ACK không được nhân quarantine/payment effects; cần stable check/effect keys và durable outbox/inbox.
- Giảm latency bằng bỏ hard reference check có thể làm doanh thu sai; quality gates phải đặt trước throughput goals.

### 17.6. Kế hoạch cải tiến chỉ đẹp trên slides

| Câu nói chung chung | Phải thay bằng |
| --- | --- |
| “Nâng chất lượng lên 99%.” | Rule/source metric cụ thể, grain/denominator/version/cutoff, business target. |
| “Sửa tất cả dữ liệu sai.” | Issue register và root cause owner, affected keys, authoritative correction protocol. |
| “Triển khai rule” | Unit/SQL/Java conformance, rollout, expected receipts, FP/FN và source impact verification. |
| “Đảm bảo không trùng.” | Tách transport replay, business intent duplicate và legitimate multi-capture contract. |
| “Chạy lại batch là xong.” | Idempotent replay, new generation, expected-check inventory, consumer proof. |
| “Đã kiểm đủ” | Actual matching trusted receipts, không dùng SQL oracle làm actual. |
| “Mở lại nếu cần” | Recurrence monitor/horizon/owner, rollback trigger và ledger audit. |
| “Tiết kiệm 30% chi phí DQ.” | Verified cost ledger, stable scope/price, guardrails và counterfactual evaluation. |

### 17.7. Phản ví dụ: cải thiện số liệu bằng cách bớt nguồn

Ban đầu expected20/arrived18, source coverage90%. Nếu chỉ dùng `COUNT(arrived)` làm expected, dashboard báo18/18=100%, nhưng O19/O20 vẫn missing. Một production issue không biến mất nhờ đổi denominator; nguồn từ manifest cần độc lập với dữ liệu đã tới.

### 17.8. Phản ví dụ: hai lỗi có severity khác nhau

O10 trễ 25 phút có thể gây cảnh báo SLO; O09 sai amount so với sealed ledger có thể ảnh hưởng chốt tài chính. Dù mỗi lỗi chỉ có một FAIL, **không thể bình quân hai FAIL và phát hành** nếu yêu cầu nghiệp vụ BR-05 là hard. Cần risk-aware precedence và approval.

### 17.9. Phản ví dụ: kết quả kiểm không có nguồn sự thật

Nếu nguồn customer snapshot chưa sealed, lookup C14 không trả true/false đáng tin. Quy tắc trả U nếu đã quan sát được trạng thái chưa ready. Nếu checker chưa chạy do timeout thì expected result missing. Việc tự tạo một Customer C14 trong reference để PASS là sửa giả, không có authority.

### 17.10. Phản ví dụ: run nhanh hơn vì bỏ rule đắt

Trước: 18×8=144 checks, 143 trusted sau một timeout. Sau “tối ưu”: bỏ `PAYMENT_AMOUNT_MATCH` và `PAYMENT_STATE_ALIGNED`, chỉ 18×6=108 checks, tất cả thành công. Báo 108/108=100% là **không so sánh cùng mandatory business scope**. BR-05/BR-06 bị bỏ, cần ghi catalog change không được duyệt và FAIL acceptance, dù latency giảm.

## 18. Hồ sơ bàn giao mẫu cho buổi đánh giá sản phẩm

### 18.1. Bộ tài liệu tối thiểu phải giao

1. Business requirements/acceptance contract có version, owner, expected population, risk/severity.
2. Source inventory và verified manifest, canonical/source revision snapshot.
3. SQL profiling và business oracle với các phép anti-join, join-cardinality/uniqueness evidence.
4. Rule catalog 8 rule IDs, versions, applicability, rationale/threshold và reference dependencies.
5. Actual expected/attempt/trusted result ledger reconciliation và technical gaps.
6. Six-dimensional scorecard, issue register, release decision với giải thích từng gate.
7. Root-cause hypotheses, source/reference evidence requests và owner assignment.
8. 0–90-day improvement workstreams, cost/effort assumptions và acceptance tests.
9. Re-evaluation/consumer apply/retraction runbook và rollback/waiver procedure.
10. Post-release monitoring, recurrence/cohort design và business/Finance signoff.

### 18.2. Executive summary — một trang không được giấu điểm yếu

```text
DATA PRODUCT: ORDER_PAYMENT_DAILY
CONTRACT: contract-v1, cutoff B20261210
DECISION: REJECT_PUBLICATION
REASON:
  - 20 source keys expected, 18 arrived, O19/O20 missing
  - 7 rows have HARD FAIL, 2 rows have HARD U without FAIL
  - payment amount mismatch O09, payment VOIDED O11
  - confirmed business duplicate O17/PI08
  - timeliness P15/F2/U1 < business target
  - execution receipts not proved by the SQL oracle
EXPOSURE:
  - observed PAID amount 1480 VND, NOT approved revenue
  - Finance final reporting prohibited on current generation
OWNERS:
  - Order producer, Payment, Customer CDC, DQ platform,
    Finance/Risk, Product and Consumer
NEXT:
  - contain / verify authoritative source and reference
  - correct source, re-evaluate new generation
  - reconcile two required consumers
  - monitor recurrence and measure improvement
```

Đây là **bản tóm tắt synthetic**, không phải một incident report thực. Trường `execution receipts not proved` rất quan trọng: việc query fixture ra P/F/U/N/A không chứng minh một hệ pipeline đang chạy đã hoàn thành 144 expected checks.

### 18.3. Gợi ý cấu trúc dashboard

| Vùng | Hiển thị | Cảnh báo cần thấy |
| --- | --- | --- |
| Release status | Product generation/contract/decision, approval và last updated. | HOLD/REJECT hoặc stale report. |
| Source coverage | Expected20/arrived18/missing2, anti-join keys. | Partition missing, manifest invalid. |
| Measurement coverage | Expected144/actual matching, P/F/U/N/A/M/STALE. | Worker chưa chạy, result versions sai. |
| Data quality by rule | P/F/U/N/A, applicable denominators và severity. | Hard F/U, timeliness below SLO. |
| Business amount | Observed vs approved financial amount, payment ledger reconciliation. | Amount mismatch, duplicate transaction. |
| Issue/repair | Root cause, owner, stage, deadline, consumer lag. | Long unresolved, reopened cases. |
| Post-release | Consumer applied generations, accuracy sampling, recurrence. | Stale data product and drift. |
| Cost/risk | Prevention/appraisal/IF/EF, realized vs modeled impact. | High severity unpriced risk, budget/quality tradeoffs. |

### 18.4. Hai dấu hiệu không được che trong báo cáo

- **Không đủ dữ liệu nguồn:** source expected20/arrived18 ≠ source pass; nếu hai rows vắng, việc kiểm tất cả 18 rows thành công cũng không đủ.
- **Không đủ kết quả phép đo:** nếu worker chưa ghi matching receipts, `0 FAIL` hoặc một SQL query tính ra 114 PASS **không** thay thực tế evaluator chưa hoàn thành.

### 18.5. Phiên họp go/no-go đề xuất

```text
Participants:
  Finance Controller, Data Product Owner,
  Order Source Owner, Payment/Customer Reference Owners,
  DQ Platform/SRE, Required Consumer Owners, Risk.

Required inputs:
  - contract version and cutoff
  - verified source/expected-check inventories
  - matched trusted receipt quality report
  - independent payment and registry evidence
  - hard issue remediation/approved waivers
  - source/consumer generation reconciliation
  - operational rollback/alert plan

Decision record:
  APPROVE | HOLD | REJECT | PARTIAL_EXCEPTION
  with actor, scope, expiry, evidence and policy version.
```

Một quyết định `APPROVE` không hợp lệ chỉ vì một thành viên thấy dashboard xanh. Người có thẩm quyền cần thấy đúng signed/verified evidence, risk residual và constraints BR-01..BR-11. Khi còn P0 source missing/financial hard FAIL như fixture, recommendation là REJECT/HOLD.

### 18.6. Mẫu kế hoạch cải tiến có thể kiểm thử

| Deliverable | Kết quả phải xuất trình | Người ký kiểm nhận |
| --- | --- | --- |
| Source completeness | Manifest20 → canonical20, missing set empty hoặc approved exception. | Producer owner + Product owner. |
| Payment truth | O09/O11 corrections, matching ledger/accounting evidence. | Payment owner + Finance. |
| Business uniqueness | O08/O17 intent history, correction/retraction. | Domain owner + Finance. |
| Reference readiness | O07/O14/O16 authoritative lookup resolution, timestamps. | Reference owners + DQ Steward. |
| SQL/Java conformance | Same source/rule/ref generation, identical outcome map. | DQ platform/test lead. |
| Mandatory evaluator coverage | New expected-check inventory fully trusted, missing/stale=0. | DQ platform/SRE. |
| Publication readiness | Hard gates, timeliness SLO/exception, final Finance signoff. | Data Product Owner + Finance/Risk. |
| Consumer delivery | FINANCE_MART + REVENUE_DASHBOARD same applied generation. | Consumer owners. |
| Operational durability | Signed incident closure/horizon and recurrence monitor. | Product/Operations owner. |

**Không được tự điền target thực tế bằng con số của oracle cũ.** Khi source O19/O20 đến, expected instances và các outcomes thay đổi. Bài luyện yêu cầu **tạo lại đúng căn cứ**, không giữ nguyên số cũ vì thuận tiện.

## 19. Bài thực hành tổng hợp có đáp án

### Bài 1 — Chọn mẫu số nguồn đúng

Manifest xác nhận 20 order IDs O01..O20; đến cutoff chỉ O01..O18 có canonical rows. Raw broker có 19 deliveries vì O04 retry.

**Đáp án:** expected=20, canonical arrived=18, missing=2 (O19/O20), raw=19. Source coverage `18/20=90%`. Không báo `19/20=95%` vì raw replay O04 không phải business event; không dùng `18/18=100%` vì lấy expected từ arrived.

### Bài 2 — Tự đối soát bốn shards

Chia `numeric(order_id) mod 4`. O04 là replay và O19/O20 không đến.

**Đáp án:** p0 expected5/canonical4/raw5/missingO20; p1 5/5/5/missing0; p2 5/5/5/missing0; p3 5/4/4/missingO19. Tổng 20/18/19/missing2. Raw p0 bằng expected5 vẫn **không** chứng minh p0 đủ nguồn vì một delivery lặp bù O20 thiếu.

### Bài 3 — Tính ba tổng tiền quan sát

Canonical orders có total amount 1.625 VND, O04 amount80 được giao lại, có 14 PAID amount total1.480.

**Đáp án:** raw transport sum=`1.625+80=1.705 VND`. Canonical all-status sum=1.625, observed PAID sum=1.480. Chúng là các tổng **khác grains**; 1.480 không phải approved revenue vì còn hard source/payment defects.

### Bài 4 — Trừ confirmed duplicate có làm report đạt chuẩn?

O08 và O17 cùng PI08, O17 được confirmed later duplicate, mỗi order amount110.

**Đáp án:** nếu **chỉ** loại đóng góp O17 thì observed PAID giảm `1.480−110=1.370 VND`, nhưng vẫn không được publish: O19/O20 missing, O05 amount âm, O09 ledger mismatch, O11 VOIDED, O16 ref U và các hard issues khác. Việc xử lý duplicate phải theo authorized source correction/consumer retraction chứ không tự xóa một source row.

### Bài 5 — Cộng các kết quả tám rules

Cho số P/F/U/N/A theo catalog ở mục 4.3.

**Đáp án:** `P114,F9,U9,N/A12`, tổng `114+9+9+12=144` đúng `18×8`. Điều kiện để gọi đây là **actual evaluated results** là 144 expected checks có matching trusted receipts/version/evidence; nếu chỉ SQL oracle, chưa được tuyên bố measurement coverage thực.

### Bài 6 — Giải thích 9 trường hợp U

Hãy đếm các nguyên nhân U theo order và rule.

**Đáp án:** O03 customer-exists U1; O12 timeliness clock U1; O14 customer-exists U1; O16 payment amount/state U2; O18 có bốn PAID-conditional rules U4. Tổng `1+1+1+2+4=9`. Không gộp U với N/A, PASS, execution errors hoặc source missing O19/O20.

### Bài 7 — Số FAIL rule instances và distinct bad records

Fixture có FAIL tại O03,O05,O07,O09,O10,O11,O16,O17,O18; mỗi order trong fixture này có đúng một FAIL.

**Đáp án:** `9 FAIL rule instances` và `9 distinct bad logical orders`. Đây là sự bằng nhau **tình cờ**; một record có hai FAIL sẽ làm số rule failures lớn hơn số distinct bad records. Đồng thời hai missing source keys **không** nằm trong chín arrived records có FAIL.

### Bài 8 — Phân biệt HARD và SOFT

O10 có một timeliness FAIL; O09 có một payment amount mismatch FAIL. Cả hai cùng xuất hiện một lần.

**Đáp án:** O09 là HARD financial accuracy breach ⇒ QUARANTINE; O10 có SOFT late-only ⇒ ACCEPT_WITH_ALERT trong fixture policy. Cả batch vẫn REJECT_PUBLICATION vì missing source và các hard issues. Số lần FAIL không thay business severity.

### Bài 9 — Tính action counts theo precedence

HARD FAIL > HARD U > SOFT F/U > ACCEPT. Mọi tám rule/check trên arrived records đều có trusted outcomes như oracle.

**Đáp án:** QUARANTINE 7 (O03/O05/O07/O09/O11/O17/O18), HOLD 2 (O14/O16), ACCEPT_WITH_ALERT 2 (O10/O12), ACCEPT 7 (O01/O02/O04/O06/O08/O13/O15); tổng18. O16 không được gán ALERT vì có HARD U payment references.

### Bài 10 — Tính pass share đúng cho conditional rule

PAID_AMOUNT_POSITIVE có P13/F1/U1/N/A3. PAYMENT_AMOUNT_MATCH có P12/F1/U2/N/A3.

**Đáp án:** Amount-validity share `13/(13+1)=92,86%`. Amount-accuracy share `12/(12+1)=92,31%`. Không dùng `13/18` hay `12/18` và gọi đó là conditional pass share; unknown và verified non-applicable là các nhóm khác cần báo riêng.

### Bài 11 — Timeliness và clock-U

ARRIVAL_WITHIN_15M có P15/F2/U1; SLO yêu cầu ≥98% trên cases có P/F, clock-U phải điều tra.

**Đáp án:** `15/(15+2)=88,24%`, không đạt 98%. U thuộc O12 lag −2 phút; không đổi thành PASS vì `−2≤15`. Timeliness KPI cần first trusted arrival/timezone provenance, phân biệt source lag với worker completion.

### Bài 12 — Phân biệt validity, accuracy, consistency

O05 PAID amount−20, payment ledger cũng −20 CAPTURED. O09 PAID130, ledger120 CAPTURED. O11 PAID75, ledger75 nhưng VOIDED.

**Đáp án:** O05 validity FAIL nhưng payment amount match PASS; O09 amount validity PASS nhưng accuracy FAIL; O11 accuracy PASS nhưng payment state consistency FAIL. Một rule PASS ở chiều này không chứng minh các chiều khác PASS.

### Bài 13 — Xác nhận referential integrity khi source incomplete

O07 customer C07 có lookup `ABSENT_CONFIRMED`; O14 C14 `NOT_READY`; O03 customer chỉ spaces.

**Đáp án:** O07 `CUSTOMER_EXISTS_ASOF=FAIL` vì authoritative registry đã chốt negative result; O14 U/REFERENCE_NOT_READY, không confirmed orphan; O03 CUSTOMER_REQUIRED FAIL và reference U vì thiếu khóa lookup. Không dùng việc API lookup trả null từ snapshot chưa sealed để suy confirmed orphan.

### Bài 14 — SQL oracle và worker result ledger

`oracle_results` có 144 rows, còn `trusted_results` chưa có row nào. Hỏi measurement coverage và báo cáo nào được phép dùng?

**Đáp án:** expected=144, trusted matching=0, MISSING_RESULT=144 ⇒ actual evaluator coverage **0%**, nếu run đã được planned và chưa chạy. Oracle có thể dùng làm **test expected outcomes**, không làm authoritative run evidence. Product REJECT_PUBLICATION vì source/hard issues, và execution completeness còn chưa chứng minh.

### Bài 15 — Inject một technical failure vào O01

O01/CUSTOMER_REQUIRED vốn là PASS nhưng worker timeout trước khi persist. Các checks khác SUCCEEDED.

**Đáp án:** expected144, trusted143, missing1, technical failure1, trusted outcomes P113/F9/U9/N/A12. O01 đổi ACCEPT→RETRY_EVALUATION, còn các business FAIL không đổi. Không tự tạo customer FAIL mới hoặc xóa expected check.

### Bài 16 — Backfill hai source keys

Sau verified backfill O19/O20, canonical orders từ18→20, tám mandatory checks mỗi arrived record.

**Đáp án:** new generation expected checks=`20×8=160`, không còn 144. Source coverage có thể đạt20/20, nhưng bắt buộc chạy/đối soát 16 checks mới, kiểm source time/ledger references, giữ historical SLA và các hard issues cũ. Không tự nói “product ready” chỉ dựa source coverage.

### Bài 17 — Approved correction O09

Source owner được phép sửa O09 amount130→120 ở revision2, các giá trị khác chưa thay đổi.

**Đáp án:** O09 PAYMENT_AMOUNT_MATCH có thể FAIL→PASS sau re-evaluation đúng generation. Current canonical sum `1.625→1.615 VND`, observed PAID sum `1.480→1.470 VND`; logical order count vẫn18. Cần old contribution retraction/consumer apply, không cộng revision2 thành order thứ 19. Batch vẫn REJECT do các gates còn fail.

### Bài 18 — Consumer applied-version chưa đủ

Đã có approved generation G2 sau mọi corrections. FINANCE_MART apply G2, REVENUE_DASHBOARD còn G1. Cả hai là required consumers.

**Đáp án:** consumer applied coverage đúng version=1/2=50%, delivery chưa complete. Không dùng `MAX(G1,G2)=G2` để kết luận đã áp G2 cho cả hai. Dùng expected consumer set, per-consumer applied generation và reconciliation receipts, chưa đóng incident durable.

### Bài 19 — Kế hoạch cải tiến “99% PASS” có đủ không?

Team đề xuất “Đổi rule để PASS tăng đến99%, hoàn thành trong tuần” mà không nêu nguồn, mẫu số, owner hoặc consumer impact.

**Đáp án:** không đủ. Cần per-BR target, source/measurement/financial gates, current root cause, pinned versions, remediation owner, timeline/dependencies, approved source corrections, expected/actual check reconciliation, FP/FN và acceptance/consumer proof. Tăng tỷ lệ PASS bằng cách tắt hard rule hay giảm manifest denominator là **vi phạm mục tiêu**, không phải cải tiến.

### Bài 20 — Thiết kế biên bản đánh giá và roadmap cho sản phẩm

Hãy trình bày một kết luận go/no-go và ba giai đoạn cải tiến cho dữ liệu O01..O20.

**Đáp án mẫu:**

1. **No-go:** REJECT_PUBLICATION theo contract-v1 do 18/20 source keys, financial HARD defects O09/O11/O17, required/domain/ref FAILs, unresolved reference U và timeliness thấp. Observed PAID 1.480 VND không là approved revenue.
2. **0–7 ngày:** contain final Finance output; owner xác minh source missing O19/O20 và payment/customer snapshots; sửa những nguồn có authority; lưu raw attempts và issue evidence; ưu tiên P0 financial/source.
3. **8–30 ngày:** producer contracts/SQL+Java conformance, stable rule catalog, expected-check inventory, retry/idempotency, authoritative source/revision corrections; kiểm bảo vệ clock/reference readiness.
4. **31–60 ngày:** rerun approved generation, expected checks mới nếu source backfill, zero unresolved hard F/U/missing, Finance signoff; consumer applied/retraction reconciliation.
5. **61–90 ngày:** audit FP/FN, monitor source/rule/consumer SLAs, recurrence/root-cause fixes, cost-of-quality và improvement effects.
6. **Acceptance:** no unapproved hard defects, source/key/measurement complete, timely or approved scoped exception, revenue truth reconciled, required consumers apply đúng generation, audit/cutoff/owner versions đầy đủ.
7. **Không suy đoán:** exact net savings/correct revenue chưa đủ evidence; không tự giả giá trị O19/O20 hoặc edit ledger O09/O11 khi source owner chưa approve.

**Câu trả lời tốt** không chỉ nêu công cụ SQL/Java mà còn bảo vệ quyền quyết định nghiệp vụ, cách đối soát nguồn kỳ vọng, độ tin cậy phép đo và quá trình sửa/đưa đúng generation tới người sử dụng.

## 20. Checklist hoàn thành dự án và nguyên tắc tổng kết

### 20.1. Business requirements và phạm vi nguồn

- [ ] Data product ID, contract version, risk owner và người sử dụng cuối được xác định.
- [ ] Mỗi BR-01..BR-11 có target, grain, nguồn chứng cứ và người duyệt.
- [ ] Có mục đích dùng dữ liệu (Finance settlement, dashboard, support), không chỉ tên bảng.
- [ ] Đã ghi required/prohibited use, cutoff, scope, timezone và currency.
- [ ] Dữ liệu theo raw delivery khác canonical logical order và payment intent business event.
- [ ] Producer expected source manifest độc lập với arrivals và có provenance/owner.
- [ ] Expected source keyspace O01..O20 được kiểm cả missing/unexpected.
- [ ] Hai khóa O19/O20 missing không bị biến thành row-level FAIL giả.
- [ ] Raw replay O04 không bị đếm thành business order mới.
- [ ] Confirmed business duplicate O17/PI08 không bị lẫn với transport replay.
- [ ] Logical key bao gồm tenant/source/batch/order ID và source revision policy.
- [ ] Cùng key/revision khác payload được phát hiện và chuyển conflict review.
- [ ] Sửa nguồn có authoritative revision/approval; không tự overwrite final mart.
- [ ] Khi backfill nguồn, kiểm cả current state và historical timeliness cutoff.
- [ ] Không bỏ nguồn bị lỗi khỏi denominator để tạo coverage 100% giả.

### 20.2. Rule catalog và sáu chiều dữ liệu

- [ ] Rule ID/version/owner, dimension, applicability, severity và reason code rõ.
- [ ] Required customer và status domain có controls độc lập.
- [ ] PAID amount positive chỉ áp cho verified PAID, non-PAID N/A có proof.
- [ ] UNKNOWN_CODE không biến thành N/A cho PAID-only rules.
- [ ] Amount accuracy lấy từ sealed authoritative payment truth, không từ sign/format.
- [ ] PAID/VOIDED inconsistency được phát hiện dù amount bằng ledger.
- [ ] Source/customer reference có readiness và as-of snapshot, không false orphan.
- [ ] Uniqueness theo verified business payment intent, không chỉ raw duplicate count.
- [ ] Thời gian first arrival tách source event-time và worker finish time.
- [ ] Lag âm được kiểm clock integrity U, không tự PASS.
- [ ] P/F/U/N/A là typed data outcomes; mỗi rule có reason/evidence.
- [ ] MISSING_RESULT/STALE_RESULT/EXECUTION_FAILURE giữ ở technical/collection layer.
- [ ] Một HARD FAIL không bị nhiều SOFT PASS bù để phát hành.
- [ ] Một HARD U không bị mặc định PASS chỉ vì nguồn chưa sealed.
- [ ] Quy tắc SQL và Java dùng cùng normalization contract/unit/currency/versions.
- [ ] Số expected rule instances của generation1 đúng 18×8=144.
- [ ] Phân bố business oracle P114/F9/U9/N/A12 được kiểm trên fixture.
- [ ] Distinct bad logical orders=9 là số độc lập với FAIL instance count.
- [ ] PASS share điều kiện dùng P/(P+F), báo U/N/A/measurement coverage riêng.
- [ ] Nếu P+F=0, dùng NOT_ESTIMABLE thay vì 100%.

### 20.3. Executor, evidence ledger và publication barrier

- [ ] Expected source/run/partition inventory lập trước worker submission.
- [ ] Expected rule-instance catalog không phụ thuộc actual successful results.
- [ ] Rule execution SUCCEEDED không được đồng nhất với data PASS.
- [ ] Retryable timeout không được tự gán data FAIL.
- [ ] Attempt ID khác stable evaluation key, không nhân outcomes khi retry.
- [ ] Trusted result phải khớp source revision/rule/ref snapshots/generation.
- [ ] Missing, stale, conflicting results được phát hiện trước metric seal.
- [ ] Cùng key khác evidence/fingerprint tạo conflict, không last-writer-wins.
- [ ] Worker lease/fencing token ngăn stale commit sau failover.
- [ ] Canonical/expected inputs immutable trong cùng run generation.
- [ ] Published result ledger có audit, ACL/retention và source lineage.
- [ ] Có independent heartbeat phát hiện expected run không chạy.
- [ ] DQ worker chết không được biến `count(FAIL)=0` thành báo xanh.
- [ ] Full set equality được kiểm, không chỉ expectedCount=actualCount.
- [ ] Source completeness 18/20=90% không bị che bởi measurement144/144 oracle.
- [ ] Business hard gates/Finance signoff trước final publication.
- [ ] Row ACCEPT staging khác batch APPROVED_RELEASE.
- [ ] Approved exception/waiver có scope, approver, expiry, residual risk và trace.
- [ ] Quarantine/HOLD không tự xóa source records hoặc history.
- [ ] Consumer outbox/inbox/effect keys có idempotency và generation.
- [ ] Consumer applied-generation proof kiểm **mọi** required consumers.
- [ ] Có rollback/reopen/compensation path cho mismatched consumer versions.

### 20.4. SQL/Java và kiểm thử với golden fixture

- [ ] PostgreSQL có tables producer manifests/expected keys/raw deliveries riêng.
- [ ] Các bảng reference truth tách nguồn authoritative khỏi order payload.
- [ ] SQL dedup source order ID/revision không xóa raw attempts forensic.
- [ ] SQL anti-join phát hiện O19/O20, unexpected=0.
- [ ] SQL partition view cho p0/p1/p2/p3 khớp 5/4/5/4 arrivals.
- [ ] SQL 18 canonical orders/19 raw attempts/20 expected được test.
- [ ] SQL amount raw1.705/canonical1.625/PAID observed1.480 VND được test.
- [ ] SQL business uniqueness PI08 gồm O08/O17, khác replay O04.
- [ ] SQL rule oracle trả 144 instances và đúng outcome counts per rule.
- [ ] SQL policy query trả Q7/H2/Alert2/Accept7.
- [ ] SQL expected checks tạo trước run worker; trusted table rỗng ⇒ 144 missing.
- [ ] SQL versioned receipts chỉ count MATCHING_TRUSTED.
- [ ] Java 17 fixture và pure rules không có network/source writes trong rule.
- [ ] Java đánh giá cùng rules khi chạy 1 và 4 workers có semantic report bằng nhau.
- [ ] Java totals dùng BigDecimal hoặc approved decimal units, không dùng double tiền.
- [ ] Java injected O01 timeout cho trusted143, missing1, không tạo data FAIL mới.
- [ ] SQL/Java normalization kiểm NULL, blank, Unicode, status unknown và boundaries.
- [ ] Source revision2 O09 thay amount130→120 tạo delta−10 đúng generation.
- [ ] Backfill O19/O20 làm expected rules mới160, không dùng denominator144 cũ.
- [ ] Test O12 negative lag, O16 unsealed payment và O14 reference not ready.
- [ ] Test source partition không đến dù worker futures đã hoàn thành.
- [ ] Test worker crash after committed receipt/outbox, ACK loss và duplicate re-delivery.
- [ ] Test partial release scope/ACL/generation nếu được business/risk owner cho phép.
- [ ] Test consumers không cùng generation gây product delivery incomplete.
- [ ] Test FP/FN bằng independent truth set, không chỉ records đã bị flag.

### 20.5. Roadmap, ownership và acceptance

- [ ] Issue register có unique ID, affected business keys, severity, owner và evidence.
- [ ] Root cause được phân biệt với symptom/rule FAIL; không đếm tickets như causal drivers.
- [ ] P0 gồm source missing, financial amount/state và confirmed duplicate sales.
- [ ] P1 xử lý required/domain/reference readiness và source contract defects.
- [ ] P2 timeliness/clock được điều tra theo SLA, nâng severity nếu business impact tăng.
- [ ] Containment ngăn Finance final report dùng observed sum chưa approved.
- [ ] WS-SOURCE có source keyspace acceptance, không tự sửa manifest denominator.
- [ ] WS-PAYMENT có authoritative amount/state correction và Finance signoff.
- [ ] WS-REFERENCE có readiness/as-of proof và recheck triggers.
- [ ] WS-UNI có false-positive controls cho legitimate split/partial capture.
- [ ] WS-RULES có SQL-Java conformance và rule/version regression suite.
- [ ] WS-MON có source/check/consumer independent expected monitors.
- [ ] Mỗi workstream có R/A/C/I, timeline, dependencies và rollback conditions.
- [ ] Kế hoạch không tuyên bố actual cost savings khi chưa có Finance/cost ledger truth.
- [ ] Mọi sửa đổi được re-evaluate trên authoritative new generation.
- [ ] Source correction không làm tăng logical events hay nhân payment effects.
- [ ] Required consumers apply approved generation và reconciliation evidence.
- [ ] Hard gates trở về PASS không đồng nghĩa các timeliness/SLO còn lại tự PASS.
- [ ] Điều kiện phát hành có signoff product/Finance/risk đúng thẩm quyền.
- [ ] Post-release recurrence đo với observation horizon đủ, chưa mature không durable.
- [ ] Incident closure cần source + measurement + consumer + recurrence proof.

### 20.6. Monitoring, kinh tế và cải tiến bền vững

- [ ] Source coverage và evaluator coverage có hai mẫu số độc lập.
- [ ] P/F/U/N/A/M/STALE/CONFLICT theo từng rule/source/severity và thời gian.
- [ ] Report source reference U age, expected recheck deadline và owner.
- [ ] Alert DQ monitor silence khi expected runs không có actual metrics.
- [ ] Theo dõi payment/registry CDC readiness, reference snapshot mismatch.
- [ ] Theo dõi duplicate business intent và raw replay counts tách biệt.
- [ ] Theo dõi input timeliness và product publish/consumer apply deadlines khác nhau.
- [ ] Theo dõi amount/ledger discrepancy và unpriced financial risk riêng.
- [ ] Chi phí prevention/appraisal/internal/external failure được phân loại và không đếm trùng.
- [ ] Realized cost khác allocated/scenario/unpriced; không suy từ FAIL count.
- [ ] Marginal cost/benefit được cân cùng FP/FN/risk và minimum measurement gates.
- [ ] Khi canary nhanh hơn nhưng bỏ expected checks, không duyệt hiệu năng “cải thiện”.
- [ ] Báo source/measurement rule versions, cost/accounting definitions và report cutoff.
- [ ] Rule contract change phải có rebaseline, không gọi nâng PASS do bỏ scope là source fix.
- [ ] Báo observed effects khác causal attributed gains, có counterfactual khi phù hợp.
- [ ] Giữ historical SLA breaches và old metric generations khi backfill/correction.
- [ ] Evidence có quyền truy cập theo vai trò, ẩn PII/payment intent khỏi metric labels.
- [ ] Dashboard có status cho unobserved/not-estimable, không tô xanh từ data thiếu.
- [ ] Báo cáo go/no-go có expected/actual evidence, issue owner và explicit decision.
- [ ] Lessons learned/confirmed incidents được chuyển thành regression tests cho kỳ sau.

### 20.7. Bảy nguyên tắc cốt lõi

1. **Yêu cầu nghiệp vụ quyết định dữ liệu có dùng được hay không.** Một JSON hợp lệ hoặc một tỷ lệ PASS cao không được vượt qua hard gate về amount, customer, payment state, duplicate sale và nguồn thiếu.
2. **Luôn biết kỳ vọng độc lập trước khi tính tỷ lệ.** 20 expected source keys khác 18 canonical arrivals và 19 raw deliveries; sau khi backfill hai keys, expected checks tăng từ144 lên160.
3. **Đo lường có độ tin cậy riêng.** P114/F9/U9/N/A12 là business oracle giả định; actual run phải chứng minh matching trusted results, version/evidence, missing/STALE/attempts trước khi báo coverage.
4. **Sáu chiều không thay thế nhau.** O05 validity FAIL dù amount khớp ledger; O09 accuracy FAIL dù amount positive; O11 consistency FAIL dù amount match; O17 uniqueness FAIL khác transport replay O04.
5. **Quyết định đúng phạm vi và thứ tự ưu tiên.** Bảy rows quarantine, hai rows HOLD, hai alerts và bảy ACCEPT ở staging không biến batch source-incomplete thành approved financial product.
6. **Cải tiến là một vòng chứng cứ.** Source owner fix, DQ re-evaluate, Finance/risk signoff, consumers apply, audit retractions và recurrence đủ thời gian; ticket DONE hoặc code deploy chưa là sửa bền vững.
7. Với **DATA_QUALITY**, mục tiêu cuối là **đánh giá sản phẩm theo đúng yêu cầu nghiệp vụ và cải tiến có thể kiểm chứng**: hoàn chỉnh source/measurement, xử lý lỗi chính xác, nhất quán, duy nhất và kịp thời, giữ integrity của financial truth và dùng dữ liệu đáng tin để ra quyết định. **Không phát hành một sản phẩm chỉ vì phép kiểm chạy xong; chỉ phát hành khi các business gates và bằng chứng downstream thật sự đạt.**
