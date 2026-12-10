# Rà soát quy tắc ít giá trị và bổ sung khoảng trống kiểm soát

## Mục tiêu học tập

Trong chương **Vận hành và cải tiến** của dịch vụ **DATA_QUALITY**, một danh mục kiểm tra chất lượng không thể chỉ tăng số lượng quy tắc qua từng quý. Nhiều quy tắc có thể phát hiện cùng một bản ghi lỗi, tiêu tốn tài nguyên mà không tăng khả năng phát hiện. Ngược lại, một quy tắc ít hoặc không phát cảnh báo vẫn có thể là chốt chặn rất quan trọng, còn những lỗi nghiệp vụ có tác động lớn lại chưa được kiểm soát. Bài học hướng dẫn **rà soát giá trị kiểm soát, xác minh phạm vi trùng lặp và thiết kế bổ sung các khoảng trống** theo evidence, owner và cơ chế triển khai an toàn.

Học xong, người học có thể:

1. Phân biệt **tần suất cảnh báo**, **giá trị phát hiện tăng thêm**, **mức độ trọng yếu**, **chất lượng bằng chứng**, **chi phí vận hành** và **khả năng được thay thế** của một quy tắc.
2. Không kết luận quy tắc có **0 hits** là vô dụng khi nó ngăn sự kiện hiếm nhưng nghiêm trọng, hoặc nhờ upstream gate dữ liệu đã sạch.
3. Đo độ trùng lặp theo **business event/revision**, kiểm chứng cùng population, run version và period, không suy một lần trùng thành tương đương toàn cục.
4. Tính **distinct flagged IDs, incremental unique findings**, overlap, union coverage, audited true/false positives và phần chưa được review.
5. Phát hiện khoảng trống kiểm soát bằng business lineage, gap matrix theo sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
6. Dùng dữ liệu mô phỏng **48 events, 8 rules (6 hiện hành và 2 đề xuất), 30 nhãn review độc lập** để tính bằng PostgreSQL.
7. Dùng Java 17 để đối chiếu cùng source events/rules/review labels, có assertions per-rule và per-event.
8. Phân biệt lỗi reference chưa FINAL, quy tắc thiếu applicability, reviewer chưa có kết luận và trường hợp confirmed false positive.
9. Tính chi phí ước lượng theo cùng đơn vị, nhưng không lấy chi phí thấp/đắt làm tiêu chuẩn duy nhất cho quyết định bật hoặc bỏ kiểm soát.
10. Soạn **deprecation/suppression plan** có compensating control, risk approval, shadow comparison, rollback và audit.
11. Ưu tiên control gaps theo business impact, blast radius, source finality, coverage, owner và mức độ false block.
12. Xây decision record, review cadence, dashboard và runbook cải tiến liên tục có thể tái lập.

## 1. Vấn đề vận hành: nhiều quy tắc không đồng nghĩa chất lượng hơn

Một danh mục rule lớn thường có các dấu hiệu:

- Hàng chục rules cùng bắt một lỗi decimal format trên cùng một cột.
- Rule gửi cảnh báo thường xuyên nhưng luôn được bỏ qua vì đã biết ngoại lệ nghiệp vụ.
- Rule chưa bao giờ phát hiện vi phạm và không ai biết nó còn được chạy hay không.
- Rule chạm nhiều records nhưng không làm thay đổi quyết định vận hành vì một rule khác đã chặn trước.
- Pipeline chậm do gọi reference service cho hàng triệu bản ghi mà không đo được số lỗi phát hiện thêm.
- Tất cả metrics đều là `PASS/FAIL`, không biết record nào chưa được đánh giá do source chưa FINAL.
- Có thể phát hiện `currency='USD'` hợp lệ, nhưng **không kiểm currency của source có khớp ledger**.
- Có thể kiểm `customer_id IS NOT NULL`, nhưng **không biết customer thực sự tồn tại trong reference authoritative**.

Hai sai lầm đối xứng cần tránh:

1. **Giữ mãi mọi rule:** gây trùng lặp, chi phí, nhiễu alert, tăng lỗi evaluator và thiếu người chịu trách nhiệm.
2. **Xóa rule chỉ vì ít hits:** có thể làm mất kiểm soát bắt buộc, đặc biệt khi dữ liệu sạch chính nhờ upstream enforcement.

Rà soát đúng nghĩa là hỏi: **Quy tắc này bảo vệ điều gì, đo trên population nào, có phát hiện thêm lỗi được xác nhận không, có control khác tương đương không, và nếu bỏ nó thì rủi ro nào không còn được phát hiện?**

### 1.1. Kết quả cuối của một vòng rà soát

Không phải một bảng chỉ có hai lựa chọn "giữ/xóa". Một quyết định có thể là:

| Disposition | Ý nghĩa |
|---|---|
| **KEEP_CRITICAL** | Ít hits nhưng bảo vệ rủi ro nghiêm trọng/bắt buộc |
| **KEEP_WITH_IMPROVEMENT** | Hữu ích nhưng cần sửa scope, false positives, lag, threshold |
| **MERGE_CANDIDATE** | Có dấu hiệu trùng và tiềm năng gộp; cần thử tương đương |
| **DEPRECATE_CANDIDATE** | Có bằng chứng low marginal value và compensating control |
| **GAP_CANDIDATE** | Chưa có coverage ở business invariant quan trọng |
| **SHADOW_VALIDATE** | Chạy mô phỏng rule mới hoặc thay thế, không chặn |
| **HOLD_REFERENCE_REMEDIATION** | Không thể xác minh do reference/finality lỗi |
| **REQUIRE_BUSINESS_APPROVAL** | Quyết định phụ thuộc risk owner, không suy từ SQL |
| **NOT_ASSESSED** | Thiếu ground truth, source manifest hoặc evidence |

Những disposition này mang tính thiết kế. Không phải mọi rule phải lập tức được đưa về một trạng thái cuối cùng.

## 2. Định nghĩa giá trị của một quy tắc

### 2.1. Các lớp giá trị không được trộn

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Detection | Nó gắn cờ bản ghi nào? | R02 phát hiện 4 input sai decimal |
| Incremental detection | Nó gắn thêm bản ghi nào ngoài danh mục hiện có? | R03 cùng 4 IDs với R02, thêm 0 trên fixture |
| Confirmed accuracy | Reviewer độc lập xác nhận lỗi thật hay cảnh báo nhầm? | R08 có 2 BAD, 1 GOOD trong nhóm đã review |
| Exposure/criticality | Nếu lọt lỗi, business bị ảnh hưởng ra sao? | Không có order ID có thể phá audit |
| Prevention value | 0 incidents có thể do upstream chặn trước không? | R01 không có hit sau schema NOT NULL |
| Operational cost | Tài nguyên, latency, alert fatigue, hỗ trợ thủ công | Reference JOIN tốn hơn parse nội bộ |
| Explainability | Có rule version, reason và source snapshot không? | Reviewer cần evidence để xác minh |
| Robustness | Có chịu source drift, late reference, replay không? | Referential check UNKNOWN khi catalog PENDING |
| Maintainability | Có owner, tests, migration và rollback không? | Rule không chủ dễ thất bại trong incident |

**Số hit không trực tiếp bằng số lỗi thật.** Một rule có 100 hits nhưng 80 chưa được review chưa thể được xem là "100 lỗi được xác nhận".

### 2.2. Giá trị biên khi thêm hoặc bớt rule

Gọi \(F_r\) là tập **logical event IDs** mà rule r gắn VIOLATION trong cùng nguồn/cutoff, và \(S\) là tập rules đang xét. Tập findings đã được bắt:

\[
U(S)=\bigcup_{r\in S}F_r.
\]

**Giá trị biên khi thêm r**:

\[
\mathrm{additive\_findings}(r\mid S)=|F_r\setminus U(S)|.
\]

**Rủi ro nếu bỏ r khỏi tập hiện hành S** (leave-one-out):

\[
\mathrm{lost\_unique\_findings}(r\mid S)
=\bigl|F_r\setminus U(S\setminus\{r\})\bigr|.
\]

Hai phép đo **khác nhau**; thêm rules theo một thứ tự cố định cho phép tính marginal theo thứ tự, còn khi xem xét loại một rule cần so **với toàn bộ rules còn lại**. Không kết luận tương đương chỉ vì hai rules có cùng output trên một tuần dữ liệu.

### 2.3. Overlap, Jaccard và giới hạn kết luận

Với hai rules A và B:

\[
\mathrm{Jaccard}(A,B)=\frac{|F_A\cap F_B|}{|F_A\cup F_B|}.
\]

- Nếu cả A và B không phát hiện gì, mẫu số=0. Báo **NOT_APPLICABLE**, không gán Jaccard=1 hoặc0 tùy tiện.
- Nếu overlap=100% trên tập có 48 events, **chỉ chứng minh sample-equivalence**, không chứng minh hai predicates tương đương về mọi đầu vào.
- Hai rules có thể trùng detection nhưng khác **severity, ownership, message, grain, timeliness hoặc action**, nên gộp cần test các thuộc tính đó.
- Tập validation phải gồm cả source chưa thấy trong fixture, input biên, schema mới, reference outage, backfill và replay.

### 2.4. Giá trị rủi ro không được tính bằng phép đếm trần

Một hàng order mất khóa có thể làm mất audit hoặc mất khả năng đối soát downstream, nghiêm trọng hơn rất nhiều sự kiện format không ảnh hưởng consumer. Một score có thể tham khảo:

\[
\mathrm{expected\_loss}
\approx P(\mathrm{missed\ incident})
\times \mathrm{business\ impact}.
\]

Nhưng xác suất và tác động phải có **evidence từ incident/owner**, không bịa từ số hit của fixture. Khi thiếu ground truth, ghi UNKNOWN và ưu tiên điều tra thay vì quy đổi thành 0 giá trị.

## 3. Danh mục rule và hồ sơ bắt buộc

### 3.1. Mỗi rule cần metadata tối thiểu

| Field | Vai trò |
|---|---|
| `rule_id, version` | Định danh control và predicate version |
| `dataset, source_system, grain` | Population được áp dụng |
| `dimension, business_invariant` | Bảo vệ chiều chất lượng và nhu cầu sử dụng |
| `input_fields, reference_dependencies` | Lineage và nguồn authoritative |
| `applicability, missing/unknown handling` | Mẫu số và failure modes |
| `severity, data_criticality` | Đánh giá blast radius |
| `evaluator_owner, business_owner, steward` | Ai sửa code/contract/nguồn |
| `status, enforcement_mode` | ACTIVE/SHADOW/RETIRED, hành động thật |
| `cost_unit, latency_slo` | So hiệu năng cùng thang đo |
| `violation/coverage/exception metrics` | Bằng chứng giá trị |
| `tests, last_reviewed_at, approved_by` | Regression và audit |
| `compensating_controls, rollback_ref` | An toàn khi gộp hoặc bỏ |

Không dựa vào tên `check_amount` để suy semantic predicate. Hai rules tên khác có thể kiểm cùng chuỗi nhưng một rule ở producer trước normalize, rule kia sau normalize; nếu bỏ một sẽ mất bằng chứng ở checkpoint khác.

### 3.2. Bảng quy tắc mô phỏng

| ID | Trạng thái | Kiểm soát | Chiều | Đơn vị chi phí giả định / 1.000 events |
|---|---|---|---|---:|
| R01 | ACTIVE | Có `order_id` | Completeness | 2 |
| R02 | ACTIVE | `amount_text` decimal lexical + scale2 | Validity | 12 |
| R03 | ACTIVE | Parse amount và exact scale guard | Validity | 18 |
| R04 | ACTIVE | Amount hợp lệ không âm | Validity | 5 |
| R05 | ACTIVE | `currency` nằm trong USD/EUR của product | Consistency/validity | 4 |
| R06 | ACTIVE | Có `customer_id` | Completeness | 6 |
| R07 | CANDIDATE | Currency khớp ledger tại snapshot FINAL | Consistency/accuracy | 40 |
| R08 | CANDIDATE | Customer tồn tại trong reference tại snapshot FINAL | Referential consistency | 55 |

**Các cost units là số giả lập để luyện so sánh, không phải benchmark thực tế.** Tổng baseline=2+12+18+5+4+6=**47 units/1.000 events**; nếu cộng hai candidates thì **142 units/1.000 events**. R03 chiếm18 units, nhưng không được hủy chỉ vì nó tốn kém khi chưa chứng minh rule R02 thay thế đầy đủ trong mọi nguồn và mọi kỳ.

### 3.3. Nhóm dữ liệu phải được phân biệt

- **Source/manifest population:** toàn bộ logical events theo batch/source/revision, không chỉ hàng qua parser.
- **Rule applicability:** chẳng hạn R08 không so được customer FK nếu customer_id NULL; lỗi thiếu khóa do R06 phụ trách.
- **Rule evaluation status:** PASS, VIOLATION, UNKNOWN_NOT_FINAL, NOT_APPLICABLE, ERROR_EVALUATING.
- **Independent reviewed truth:** BAD/GOOD chỉ khi có evidence và reviewer có thẩm quyền; UNREVIEWED không phải GOOD.
- **Applied action:** publish/hold/block theo gate và rollout version; không có trong fixture review này.
- **Financial/business outcome:** tổn thất hoặc rủi ro, cần đo riêng nếu chưa có trong nguồn.

## 4. Hợp đồng dữ liệu giả lập và nguồn đối chứng

### 4.1. Grain và bảng nguồn

Bài dùng **48 sự kiện E001–E048**, mỗi sự kiện có một `order_id` kỹ thuật và một giả định logical revision duy nhất. Mỗi nguồn có16 sự kiện:
- B01 / WEB: E001–E016.
- B02 / POS: E017–E032.
- B03 / PARTNER: E033–E048.

Năm trường đáng chú ý:
- `amount_text` là raw decimal **chưa bị tự động round/trim**.
- `currency` là mã của event source, `ledger_currency` là mã trong nguồn đối chứng đã được đồng bộ theo event/snapshot.
- `customer_id` có thể NULL; `customer_in_ref` là giả lập kết quả lookup trong catalog (không phải authoritative nếu producer tự cấp).
- `reference_state` FINAL hoặc PENDING quyết định R07/R08 có đủ điều kiện so hay không.
- `review_label` **không nằm trong bảng nguồn**: reviewer độc lập cung cấp bảng riêng, nhằm tránh lấy output rule làm ground truth cho chính rule đó.

Fixture không chứa PII hay thông tin thanh toán thật. Các source/ledger fields trong production cần được join bằng business key, as-of time, snapshot version và kiểm finality; bài dùng flags giản lược chỉ để tập trung vào review vòng đời rules.

### 4.2. Các thay đổi có chủ đích

| Nhóm | IDs | Kết quả mong đợi |
|---|---|---|
| Decimal lexical/scale lỗi | E004, E020, E036, E047 | R02/R03 cùng 4 hits |
| Amount âm | E006, E022, E038, E046 | R04 có 4 hits |
| Currency không được product hỗ trợ | E008, E024, E040, E044 | R05 có 4 hits |
| Customer ID NULL | E014, E030, E042 | R06 có 3 hits |
| Currency source khác ledger | E009, E025, E041, E048 | R07 có 3 hits + E048 UNKNOWN |
| Customer không tìm được trong reference | E011, E027, E039, E045 | R08 có 4 hits |
| Reference chưa FINAL | E012, E028, E043, E048 | R07/R08 UNKNOWN (trừ R08 có thể không applicable nếu ID null; fixture không như vậy) |
| Order ID NULL | **Không có** | R01 có 0 hits; vẫn là control trọng yếu |

Trong reviewed truth, E039 được xác nhận **GOOD** dù R08 gắn `VIOLATION`: nguồn tham chiếu bị tuyên bố FINAL nhưng thiếu customer hợp lệ theo đánh giá độc lập. Đây là **confirmed false positive/nguồn reference có vấn đề**, không cho phép tự chuyển R08 sang chặn.

### 4.3. Bảng tóm tắt toàn bộ 48 events

Ký tự `␠` trong bảng thể hiện **một dấu cách đầu raw amount** của E047 (SQL và Java giữ dấu cách thật). Cột T/F thể hiện giả lập kết quả customer lookup. Nhãn GOOD/BAD/UNREVIEWED ở đây được đưa từ bảng reviewer **để người học có thể đối chiếu**, không được coi là cột mà evaluator có quyền truy cập.

| ID | Batch | Source | Amount raw | Currency/Ledger | Customer | In ref | Ref state | Review |
|---|---|---|---|---|---|---|---|---|
| E001 | B01 | WEB | `101.00` | USD/USD | C001 | T | FINAL | GOOD |
| E002 | B01 | WEB | `102.00` | USD/USD | C002 | T | FINAL | GOOD |
| E003 | B01 | WEB | `103.00` | USD/USD | C003 | T | FINAL | GOOD |
| E004 | B01 | WEB | `oops` | USD/USD | C004 | T | FINAL | BAD |
| E005 | B01 | WEB | `105.00` | USD/USD | C005 | T | FINAL | GOOD |
| E006 | B01 | WEB | `-9.00` | USD/USD | C006 | T | FINAL | BAD |
| E007 | B01 | WEB | `107.00` | USD/USD | C007 | T | FINAL | GOOD |
| E008 | B01 | WEB | `108.00` | XYZ/XYZ | C008 | T | FINAL | BAD |
| E009 | B01 | WEB | `109.00` | USD/EUR | C009 | T | FINAL | BAD |
| E010 | B01 | WEB | `110.00` | USD/USD | C010 | T | FINAL | GOOD |
| E011 | B01 | WEB | `111.00` | USD/USD | C011 | F | FINAL | BAD |
| E012 | B01 | WEB | `112.00` | USD/USD | C012 | T | PENDING | UNREVIEWED |
| E013 | B01 | WEB | `113.00` | USD/USD | C013 | T | FINAL | UNREVIEWED |
| E014 | B01 | WEB | `114.00` | USD/USD | `NULL` | T | FINAL | UNREVIEWED |
| E015 | B01 | WEB | `115.00` | USD/USD | C015 | T | FINAL | UNREVIEWED |
| E016 | B01 | WEB | `116.00` | USD/USD | C016 | T | FINAL | UNREVIEWED |
| E017 | B02 | POS | `117.00` | USD/USD | C017 | T | FINAL | GOOD |
| E018 | B02 | POS | `118.00` | USD/USD | C018 | T | FINAL | GOOD |
| E019 | B02 | POS | `119.00` | USD/USD | C019 | T | FINAL | GOOD |
| E020 | B02 | POS | `12,34` | USD/USD | C020 | T | FINAL | BAD |
| E021 | B02 | POS | `121.00` | USD/USD | C021 | T | FINAL | GOOD |
| E022 | B02 | POS | `-4.00` | USD/USD | C022 | T | FINAL | BAD |
| E023 | B02 | POS | `123.00` | USD/USD | C023 | T | FINAL | GOOD |
| E024 | B02 | POS | `124.00` | GBP/GBP | C024 | T | FINAL | BAD |
| E025 | B02 | POS | `125.00` | USD/EUR | C025 | T | FINAL | BAD |
| E026 | B02 | POS | `126.00` | USD/USD | C026 | T | FINAL | GOOD |
| E027 | B02 | POS | `127.00` | USD/USD | C027 | F | FINAL | BAD |
| E028 | B02 | POS | `128.00` | USD/USD | C028 | T | PENDING | UNREVIEWED |
| E029 | B02 | POS | `129.00` | USD/USD | C029 | T | FINAL | UNREVIEWED |
| E030 | B02 | POS | `130.00` | USD/USD | `NULL` | T | FINAL | UNREVIEWED |
| E031 | B02 | POS | `131.00` | USD/USD | C031 | T | FINAL | UNREVIEWED |
| E032 | B02 | POS | `132.00` | USD/USD | C032 | T | FINAL | UNREVIEWED |
| E033 | B03 | PARTNER | `133.00` | USD/USD | C033 | T | FINAL | GOOD |
| E034 | B03 | PARTNER | `134.00` | USD/USD | C034 | T | FINAL | GOOD |
| E035 | B03 | PARTNER | `135.00` | USD/USD | C035 | T | FINAL | GOOD |
| E036 | B03 | PARTNER | `12.345` | USD/USD | C036 | T | FINAL | BAD |
| E037 | B03 | PARTNER | `137.00` | USD/USD | C037 | T | FINAL | GOOD |
| E038 | B03 | PARTNER | `-6.00` | USD/USD | C038 | T | FINAL | BAD |
| E039 | B03 | PARTNER | `139.00` | USD/USD | C039 | F | FINAL | GOOD |
| E040 | B03 | PARTNER | `140.00` | JPY/JPY | C040 | T | FINAL | BAD |
| E041 | B03 | PARTNER | `141.00` | USD/EUR | C041 | T | FINAL | UNREVIEWED |
| E042 | B03 | PARTNER | `142.00` | USD/USD | `NULL` | T | FINAL | UNREVIEWED |
| E043 | B03 | PARTNER | `143.00` | USD/USD | C043 | T | PENDING | UNREVIEWED |
| E044 | B03 | PARTNER | `144.00` | XYZ/XYZ | C044 | T | FINAL | UNREVIEWED |
| E045 | B03 | PARTNER | `145.00` | USD/USD | C045 | F | FINAL | UNREVIEWED |
| E046 | B03 | PARTNER | `-7.00` | USD/USD | C046 | T | FINAL | UNREVIEWED |
| E047 | B03 | PARTNER | `␠10.00` | USD/USD | C047 | T | FINAL | UNREVIEWED |
| E048 | B03 | PARTNER | `148.00` | USD/EUR | C048 | T | PENDING | UNREVIEWED |

### 4.4. Reviewer coverage có thiên lệch

Trong 48 events:
- **30** được review: **13 BAD**, **17 GOOD**.
- **18** chưa được review.
- WEB có11 reviewed/16; POS có11/16; PARTNER có8/16.
- Tất cả 4 records PENDING trong fixture đều UNREVIEWED.
- Cả ba missing customer IDs đều UNREVIEWED, vì thế không có evidence để coi R06 là "vô dụng".
- E039 là một reviewed GOOD nhưng bị candidate R08 báo lỗi — phải điều tra catalog trước khi bật rule.

Bộ review cố ý **không đại diện hoàn hảo** cho toàn bộ population. Không dùng 13/30 làm tỷ lệ lỗi thật của tất cả48 events nếu sampling design chưa được công bố/kiểm.

## 5. Công thức cho việc đánh giá danh mục

### 5.1. Dùng logical IDs thay vì số lần physical delivery

Một mạng có retry/backfill có thể gửi cùng sự kiện nhiều lần. Khi tính value của rule, cần normalize theo:
- Source system/tenant namespace.
- Business entity hoặc event ID.
- Logical revision/correction.
- Snapshot/cutoff và rule version.

Không cộng hai physical deliveries giống nhau thành hai incremental catches. Nếu hai revisions mang business facts khác nhau, phải ghi chúng như hai phiên bản có quyền đối chiếu theo **hợp đồng temporal**.

### 5.2. Bốn phép đếm chính

Với tập 48 logical IDs:
1. `rule_hit_count` = số distinct IDs có status VIOLATION của rule.
2. `baseline_union` = unique IDs có ít nhất một ACTIVE rule vi phạm.
3. `candidate_incremental` = candidate hits nằm **ngoài baseline union**.
4. `leave_one_out_loss` = hits của rule đang ACTIVE không được ACTIVE rules còn lại bắt.

Đừng dùng `SUM(rule_hit_count)` làm số events có lỗi; một event có thể vi phạm nhiều rules. Ở fixture:
- R02 hit4; R03 hit **đúng cùng bốn IDs**, nên tổng8 rule-hits nhưng chỉ4 distinct events.
- Baseline 6 ACTIVE rules có tổng **19 rule-hits**, nhưng chỉ **15 distinct events**.
- R07 phát3 IDs mới, R08 phát4 IDs mới, nên union mở rộng lên **22 distinct events**.

### 5.3. Độ đúng dựa trên review độc lập

Với một rule r:
- `reviewed_true_positive` = VIOLATION trong rule r và reviewer=BAD.
- `reviewed_false_positive` = VIOLATION và reviewer=GOOD.
- `unreviewed_hits` = VIOLATION và không có nhãn độc lập.
- `reviewed_precision` = TP/(TP+FP) **chỉ trên findings đã review**; khi denominator0 trả NOT_ASSESSED.
- `recall_on_reviewed` = BAD IDs được union phát hiện / mọi BAD IDs đã review (ở cùng population). Chỉ có ý nghĩa cho **reviewed population**, không suy recall toàn hệ thống nếu label bias.

Với baseline: 15 unique flags có **9 reviewed BAD, 0 reviewed GOOD, 6 UNREVIEWED**. Khi thêm R07/R08: 22 unique flags có **13 reviewed BAD, 1 reviewed GOOD, 8 UNREVIEWED**. Có **4 BAD mới phát hiện được** theo review, nhưng đồng thời lộ ra **1 cảnh báo sai** và 2 findings mới chưa được review. Đây là tín hiệu để ưu tiên sửa gap và hoàn tất truth validation, không phải quyền tự bật enforcement.

### 5.4. Nếu một rule không có reviewed BAD

R06 có3 missing-customer findings nhưng **cả ba đều UNREVIEWED**. Chỉ số reviewed precision là **NOT_ASSESSED**, **không phải 0%**, và cũng không thể kết luận nó phát3 lỗi thật. Cần review riêng nhóm missing key và ảnh hưởng business trước khi cân nhắc sửa/ngừng.

Tương tự R01 có0 hits vì source fixture luôn có order_id. Cần kiểm upstream schema NOT NULL, logs nhập liệu bị từ chối trước DQ, disaster recovery, source schema drift, boundary tests và coverage alerts để biết giá trị phòng ngừa của control.

## 6. Kết quả vàng: danh mục hiện tại và hai khoảng trống

### 6.1. Các tập ID phát hiện

| Rule | Hits | ID vi phạm | Nhận định ban đầu |
|---|---:|---|---|
| R01 | 0 | — | Zero-hit critical control; **chưa bỏ** |
| R02 | 4 | E004, E020, E036, E047 | Bắt lỗi amount format/scale |
| R03 | 4 | E004, E020, E036, E047 | Trùng 100% R02 **trong fixture** |
| R04 | 4 | E006, E022, E038, E046 | Bắt amount âm |
| R05 | 4 | E008, E024, E040, E044 | Bắt currency ngoài policy |
| R06 | 3 | E014, E030, E042 | Cần reviewer, toàn bộ unreviewed |
| R07 | 3 | E009, E025, E041 | Bổ sung currency consistency |
| R08 | 4 | E011, E027, E039, E045 | Bổ sung referential check, có một false positive |

### 6.2. Golden totals

| Metric | Giá trị |
|---|---:|
| Tổng logical events | **48** |
| Reviewed GOOD / BAD / UNREVIEWED | **17 / 13 / 18** |
| R01..R06 ACTIVE rule-hit occurrences | **19** |
| Baseline distinct flagged events | **15** |
| R02 ∩ R03 | **4** |
| R03 novel hits after R02 | **0** |
| R07 incremental to baseline | **3** |
| R08 incremental to baseline+R07 | **4** |
| Expanded distinct flagged events | **22** |
| Expanded flagged reviewed BAD | **13** |
| Expanded flagged reviewed GOOD | **1** |
| Expanded flagged UNREVIEWED | **8** |
| Unflagged reviewed BAD | **0** |
| Proposed full-rule cost index | **142 units/1.000 events** |
| Baseline active-rule cost index | **47 units/1.000 events** |
| Confirmed false-positive event | **E039 (R08)** |

Không kết luận "recall 100%" trên toàn population từ 0 unflagged reviewed BAD; chỉ **reviewed subset** có 13 BAD và đều được expanded union gắn cờ, còn 18 events chưa được review.

## 7. PostgreSQL 14+: source fixture và reviewer labels

### 7.1. Tạo bảng nguồn riêng, không trộn truth labels vào evaluator input

Code dùng `TEMP TABLE` trong một phiên PostgreSQL 14+ và không thay đổi bảng thật. Có thể lưu dưới dạng session học tập và chạy theo thứ tự. Hợp đồng source giả lập `customer_in_ref` là output lookup; production phải JOIN một catalog authoritative theo khóa, temporal as-of và finality.

~~~sql
CREATE TEMP TABLE dq_review_events (
    event_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    order_id TEXT,
    amount_text TEXT,
    currency TEXT NOT NULL,
    ledger_currency TEXT NOT NULL,
    customer_id TEXT,
    customer_in_ref BOOLEAN NOT NULL,
    reference_state TEXT NOT NULL
       CHECK (reference_state IN ('FINAL','PENDING'))
);

INSERT INTO dq_review_events(
    event_id,batch_id,source_system,order_id,amount_text,
    currency,ledger_currency,customer_id,customer_in_ref,
    reference_state
) VALUES
  ('E001', 'B01', 'WEB', 'O001', '101.00', 'USD', 'USD', 'C001', TRUE, 'FINAL'),
  ('E002', 'B01', 'WEB', 'O002', '102.00', 'USD', 'USD', 'C002', TRUE, 'FINAL'),
  ('E003', 'B01', 'WEB', 'O003', '103.00', 'USD', 'USD', 'C003', TRUE, 'FINAL'),
  ('E004', 'B01', 'WEB', 'O004', 'oops', 'USD', 'USD', 'C004', TRUE, 'FINAL'),
  ('E005', 'B01', 'WEB', 'O005', '105.00', 'USD', 'USD', 'C005', TRUE, 'FINAL'),
  ('E006', 'B01', 'WEB', 'O006', '-9.00', 'USD', 'USD', 'C006', TRUE, 'FINAL'),
  ('E007', 'B01', 'WEB', 'O007', '107.00', 'USD', 'USD', 'C007', TRUE, 'FINAL'),
  ('E008', 'B01', 'WEB', 'O008', '108.00', 'XYZ', 'XYZ', 'C008', TRUE, 'FINAL'),
  ('E009', 'B01', 'WEB', 'O009', '109.00', 'USD', 'EUR', 'C009', TRUE, 'FINAL'),
  ('E010', 'B01', 'WEB', 'O010', '110.00', 'USD', 'USD', 'C010', TRUE, 'FINAL'),
  ('E011', 'B01', 'WEB', 'O011', '111.00', 'USD', 'USD', 'C011', FALSE, 'FINAL'),
  ('E012', 'B01', 'WEB', 'O012', '112.00', 'USD', 'USD', 'C012', TRUE, 'PENDING'),
  ('E013', 'B01', 'WEB', 'O013', '113.00', 'USD', 'USD', 'C013', TRUE, 'FINAL'),
  ('E014', 'B01', 'WEB', 'O014', '114.00', 'USD', 'USD', NULL, TRUE, 'FINAL'),
  ('E015', 'B01', 'WEB', 'O015', '115.00', 'USD', 'USD', 'C015', TRUE, 'FINAL'),
  ('E016', 'B01', 'WEB', 'O016', '116.00', 'USD', 'USD', 'C016', TRUE, 'FINAL'),
  ('E017', 'B02', 'POS', 'O017', '117.00', 'USD', 'USD', 'C017', TRUE, 'FINAL'),
  ('E018', 'B02', 'POS', 'O018', '118.00', 'USD', 'USD', 'C018', TRUE, 'FINAL'),
  ('E019', 'B02', 'POS', 'O019', '119.00', 'USD', 'USD', 'C019', TRUE, 'FINAL'),
  ('E020', 'B02', 'POS', 'O020', '12,34', 'USD', 'USD', 'C020', TRUE, 'FINAL'),
  ('E021', 'B02', 'POS', 'O021', '121.00', 'USD', 'USD', 'C021', TRUE, 'FINAL'),
  ('E022', 'B02', 'POS', 'O022', '-4.00', 'USD', 'USD', 'C022', TRUE, 'FINAL'),
  ('E023', 'B02', 'POS', 'O023', '123.00', 'USD', 'USD', 'C023', TRUE, 'FINAL'),
  ('E024', 'B02', 'POS', 'O024', '124.00', 'GBP', 'GBP', 'C024', TRUE, 'FINAL'),
  ('E025', 'B02', 'POS', 'O025', '125.00', 'USD', 'EUR', 'C025', TRUE, 'FINAL'),
  ('E026', 'B02', 'POS', 'O026', '126.00', 'USD', 'USD', 'C026', TRUE, 'FINAL'),
  ('E027', 'B02', 'POS', 'O027', '127.00', 'USD', 'USD', 'C027', FALSE, 'FINAL'),
  ('E028', 'B02', 'POS', 'O028', '128.00', 'USD', 'USD', 'C028', TRUE, 'PENDING'),
  ('E029', 'B02', 'POS', 'O029', '129.00', 'USD', 'USD', 'C029', TRUE, 'FINAL'),
  ('E030', 'B02', 'POS', 'O030', '130.00', 'USD', 'USD', NULL, TRUE, 'FINAL'),
  ('E031', 'B02', 'POS', 'O031', '131.00', 'USD', 'USD', 'C031', TRUE, 'FINAL'),
  ('E032', 'B02', 'POS', 'O032', '132.00', 'USD', 'USD', 'C032', TRUE, 'FINAL'),
  ('E033', 'B03', 'PARTNER', 'O033', '133.00', 'USD', 'USD', 'C033', TRUE, 'FINAL'),
  ('E034', 'B03', 'PARTNER', 'O034', '134.00', 'USD', 'USD', 'C034', TRUE, 'FINAL'),
  ('E035', 'B03', 'PARTNER', 'O035', '135.00', 'USD', 'USD', 'C035', TRUE, 'FINAL'),
  ('E036', 'B03', 'PARTNER', 'O036', '12.345', 'USD', 'USD', 'C036', TRUE, 'FINAL'),
  ('E037', 'B03', 'PARTNER', 'O037', '137.00', 'USD', 'USD', 'C037', TRUE, 'FINAL'),
  ('E038', 'B03', 'PARTNER', 'O038', '-6.00', 'USD', 'USD', 'C038', TRUE, 'FINAL'),
  ('E039', 'B03', 'PARTNER', 'O039', '139.00', 'USD', 'USD', 'C039', FALSE, 'FINAL'),
  ('E040', 'B03', 'PARTNER', 'O040', '140.00', 'JPY', 'JPY', 'C040', TRUE, 'FINAL'),
  ('E041', 'B03', 'PARTNER', 'O041', '141.00', 'USD', 'EUR', 'C041', TRUE, 'FINAL'),
  ('E042', 'B03', 'PARTNER', 'O042', '142.00', 'USD', 'USD', NULL, TRUE, 'FINAL'),
  ('E043', 'B03', 'PARTNER', 'O043', '143.00', 'USD', 'USD', 'C043', TRUE, 'PENDING'),
  ('E044', 'B03', 'PARTNER', 'O044', '144.00', 'XYZ', 'XYZ', 'C044', TRUE, 'FINAL'),
  ('E045', 'B03', 'PARTNER', 'O045', '145.00', 'USD', 'USD', 'C045', FALSE, 'FINAL'),
  ('E046', 'B03', 'PARTNER', 'O046', '-7.00', 'USD', 'USD', 'C046', TRUE, 'FINAL'),
  ('E047', 'B03', 'PARTNER', 'O047', ' 10.00', 'USD', 'USD', 'C047', TRUE, 'FINAL'),
  ('E048', 'B03', 'PARTNER', 'O048', '148.00', 'USD', 'EUR', 'C048', TRUE, 'PENDING');
~~~

### 7.2. Reviewer truth trong một bảng độc lập

~~~sql
CREATE TEMP TABLE dq_independent_review (
    event_id TEXT PRIMARY KEY
        REFERENCES dq_review_events(event_id),
    truth_label TEXT NOT NULL
       CHECK (truth_label IN ('BAD','GOOD')),
    review_snapshot TEXT NOT NULL
);

INSERT INTO dq_independent_review(
    event_id,truth_label,review_snapshot
) VALUES
  ('E001', 'GOOD', 'independent-review-v1'),
  ('E002', 'GOOD', 'independent-review-v1'),
  ('E003', 'GOOD', 'independent-review-v1'),
  ('E004', 'BAD', 'independent-review-v1'),
  ('E005', 'GOOD', 'independent-review-v1'),
  ('E006', 'BAD', 'independent-review-v1'),
  ('E007', 'GOOD', 'independent-review-v1'),
  ('E008', 'BAD', 'independent-review-v1'),
  ('E009', 'BAD', 'independent-review-v1'),
  ('E010', 'GOOD', 'independent-review-v1'),
  ('E011', 'BAD', 'independent-review-v1'),
  ('E017', 'GOOD', 'independent-review-v1'),
  ('E018', 'GOOD', 'independent-review-v1'),
  ('E019', 'GOOD', 'independent-review-v1'),
  ('E020', 'BAD', 'independent-review-v1'),
  ('E021', 'GOOD', 'independent-review-v1'),
  ('E022', 'BAD', 'independent-review-v1'),
  ('E023', 'GOOD', 'independent-review-v1'),
  ('E024', 'BAD', 'independent-review-v1'),
  ('E025', 'BAD', 'independent-review-v1'),
  ('E026', 'GOOD', 'independent-review-v1'),
  ('E027', 'BAD', 'independent-review-v1'),
  ('E033', 'GOOD', 'independent-review-v1'),
  ('E034', 'GOOD', 'independent-review-v1'),
  ('E035', 'GOOD', 'independent-review-v1'),
  ('E036', 'BAD', 'independent-review-v1'),
  ('E037', 'GOOD', 'independent-review-v1'),
  ('E038', 'BAD', 'independent-review-v1'),
  ('E039', 'GOOD', 'independent-review-v1'),
  ('E040', 'BAD', 'independent-review-v1');
~~~

Có **30 nhãn**, không có row nào cho 18 UNREVIEWED. Khi LEFT JOIN nhãn, `NULL label` có nghĩa **không được review**, không có nghĩa GOOD.

Trong thực tế cần reviewer identity/role, source reference, reviewed_at, independence checks, label confidence, disputed state, audit và permission; fixture dùng nhãn đã có thẩm quyền để dạy phép tính.

### 7.3. Danh mục các rule và chi phí minh họa

~~~sql
CREATE TEMP TABLE dq_review_rule_catalog (
    rule_id TEXT PRIMARY KEY,
    lifecycle TEXT NOT NULL CHECK (
       lifecycle IN ('ACTIVE','CANDIDATE')),
    dimension TEXT NOT NULL,
    cost_units_per_1000 INTEGER NOT NULL
       CHECK (cost_units_per_1000>=0),
    policy_version TEXT NOT NULL
);

INSERT INTO dq_review_rule_catalog
 (rule_id,lifecycle,dimension,cost_units_per_1000,policy_version)
VALUES
 ('R01','ACTIVE','completeness',2,'dq-rule-review-v1'),
 ('R02','ACTIVE','validity',12,'dq-rule-review-v1'),
 ('R03','ACTIVE','validity',18,'dq-rule-review-v1'),
 ('R04','ACTIVE','validity',5,'dq-rule-review-v1'),
 ('R05','ACTIVE','consistency',4,'dq-rule-review-v1'),
 ('R06','ACTIVE','completeness',6,'dq-rule-review-v1'),
 ('R07','CANDIDATE','consistency',40,'dq-rule-review-v1'),
 ('R08','CANDIDATE','referential_consistency',55,'dq-rule-review-v1');
~~~

Chi phí chỉ là **synthetic indexed units/1.000 events**, không ghi là milli giây đo được. Nếu muốn đánh giá performance thật, cần cùng hardware/config, representative data distributions và benchmark có timestamp/source metrics.

## 8. PostgreSQL: đánh giá 8 rules trên toàn bộ population

### 8.1. Parse decimal bằng NUMERIC và không làm tròn đầu vào lỗi

~~~sql
CREATE TEMP VIEW dq_review_parsed AS
SELECT
    e.*,
    (
      e.amount_text IS NOT NULL
      AND char_length(e.amount_text)<=48
      AND e.amount_text ~
          '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
    ) AS amount_lex_ok,
    CASE
      WHEN e.amount_text IS NOT NULL
       AND char_length(e.amount_text)<=48
       AND e.amount_text ~
          '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
      THEN e.amount_text::NUMERIC
      ELSE NULL::NUMERIC
    END AS amount_num
FROM dq_review_events AS e;
~~~

Không dùng `CAST(amount_text AS NUMERIC(20,2))` ở bước validation: một giá trị như `12.345` có thể bị làm tròn thành12.35 trước khi rule kịp báo lỗi scale. `12,34`, `oops` và chuỗi có whitespace cũng phải được giữ nguyên để giải thích lý do không parse được.

### 8.2. Một outcome cho mỗi rule và mỗi event

~~~sql
CREATE TEMP VIEW dq_review_rule_evaluation AS
SELECT
    p.event_id,
    p.batch_id,
    p.source_system,
    r.rule_id,
    r.lifecycle,
    r.dimension,
    r.policy_version,
    r.cost_units_per_1000,
    CASE
      WHEN r.rule_id='R01'
       THEN CASE WHEN p.order_id IS NULL
            THEN 'VIOLATION' ELSE 'PASS' END

      WHEN r.rule_id IN ('R02','R03')
       THEN CASE
         WHEN NOT COALESCE(p.amount_lex_ok,FALSE)
           OR p.amount_num IS DISTINCT FROM
                   TRUNC(p.amount_num,2)
           THEN 'VIOLATION'
         ELSE 'PASS' END

      WHEN r.rule_id='R04'
       THEN CASE
         WHEN NOT COALESCE(p.amount_lex_ok,FALSE)
           OR p.amount_num IS DISTINCT FROM
                   TRUNC(p.amount_num,2)
           THEN 'NOT_APPLICABLE'
         WHEN p.amount_num<0 THEN 'VIOLATION'
         ELSE 'PASS' END

      WHEN r.rule_id='R05'
       THEN CASE WHEN p.currency NOT IN ('USD','EUR')
            THEN 'VIOLATION' ELSE 'PASS' END

      WHEN r.rule_id='R06'
       THEN CASE WHEN p.customer_id IS NULL
            THEN 'VIOLATION' ELSE 'PASS' END

      WHEN r.rule_id='R07'
       THEN CASE
         WHEN p.reference_state<>'FINAL'
           THEN 'UNKNOWN_NOT_FINAL'
         WHEN p.currency IS DISTINCT FROM p.ledger_currency
           THEN 'VIOLATION'
         ELSE 'PASS' END

      WHEN r.rule_id='R08'
       THEN CASE
         WHEN p.customer_id IS NULL
           THEN 'NOT_APPLICABLE_MISSING_KEY'
         WHEN p.reference_state<>'FINAL'
           THEN 'UNKNOWN_NOT_FINAL'
         WHEN NOT p.customer_in_ref
           THEN 'VIOLATION'
         ELSE 'PASS' END
      ELSE 'ERROR_UNKNOWN_RULE'
    END AS evaluation_status
FROM dq_review_parsed AS p
CROSS JOIN dq_review_rule_catalog AS r;
~~~

**Không có DELETE/UPDATE/BLOCK trong evaluator.** Mục đích là đo kiểm soát, không thay trạng thái source hoặc tự áp một quy tắc candidate lên production. Mỗi `event_id × rule_id` có đúng một status. Fixture: **48 × 8 = 384 outcomes**.

Trong hệ thống thật, các reference cột/flag phải lấy từ snapshot catalog/ledger có manifest, identity và temporal join có kiểm cardinality. Một producer tự khai `customer_in_ref=true` không có giá trị chứng minh integrity; fixture chỉ giả lập kết quả lookup để tập trung vào thuật toán rà soát.

### 8.3. Rule-hit sets

~~~sql
CREATE TEMP VIEW dq_review_hits AS
SELECT DISTINCT
    rule_id,event_id,source_system,batch_id
FROM dq_review_rule_evaluation
WHERE evaluation_status='VIOLATION';

SELECT
    r.rule_id,
    r.lifecycle,
    COUNT(*) FILTER (
        WHERE e.evaluation_status='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE e.evaluation_status='VIOLATION'
    ) AS violations,
    COUNT(*) FILTER (
        WHERE e.evaluation_status='UNKNOWN_NOT_FINAL'
    ) AS unknown_reference,
    COUNT(*) FILTER (
        WHERE e.evaluation_status LIKE 'NOT_APPLICABLE%'
    ) AS not_applicable
FROM dq_review_rule_catalog AS r
JOIN dq_review_rule_evaluation AS e
  ON e.rule_id=r.rule_id
GROUP BY r.rule_id,r.lifecycle
ORDER BY r.rule_id;
~~~

Kỳ vọng:

| Rule | PASS | VIOLATION | UNKNOWN | NOT_APPLICABLE | Total |
|---|---:|---:|---:|---:|---:|
| R01 | 48 | 0 | 0 | 0 | 48 |
| R02 | 44 | 4 | 0 | 0 | 48 |
| R03 | 44 | 4 | 0 | 0 | 48 |
| R04 | 40 | 4 | 0 | 4 | 48 |
| R05 | 44 | 4 | 0 | 0 | 48 |
| R06 | 45 | 3 | 0 | 0 | 48 |
| R07 | 41 | 3 | 4 | 0 | 48 |
| R08 | 37 | 4 | 4 | 3 | 48 |
| **Tổng** | **343** | **26** | **8** | **7** | **384** |

**Rule-hit count 26** là tổng hàng VIOLATION trên 8 rules, còn **unique flagged events là22**. Một số event vi phạm nhiều rules, đặc biệt R02/R03; không dùng 26 làm số bản ghi lỗi duy nhất.

### 8.4. Kiểm các outcome chưa thể so sánh

R07/R08 có **4 UNKNOWN** mỗi rule do E012/E028/E043/E048 reference_state=PENDING. R08 có **3 NOT_APPLICABLE_MISSING_KEY** ở E014/E030/E042; lỗi thiếu khóa đã được R06 ghi nhận.

- UNKNOWN không là PASS.
- NOT_APPLICABLE không tự là PASS.
- Nếu evaluator tự lỗi timeout/OOM, phải có **ERROR_EVALUATING** và giảm evaluation coverage, không âm thầm bỏ dòng.
- Không ghi R08 “4 lỗi trong 41 records” mà quên lý do 7 records chưa so được; report nên ghi **4/41 applicable+FINAL**, cùng **3/48 missing-key** và **4/48 pending** ở phía khác.
- R07 có **3/44 FINAL** mismatch; không khẳng định 3/48 nếu mẫu số đang là FINAL-comparable mà không ghi rõ.

## 9. PostgreSQL: đo trùng lặp và phát hiện tăng thêm

### 9.1. Baseline union và expanded union

~~~sql
CREATE TEMP VIEW dq_review_population_flags AS
SELECT
    e.event_id,
    e.batch_id,
    e.source_system,
    EXISTS (
      SELECT 1 FROM dq_review_hits AS h
      JOIN dq_review_rule_catalog AS r
        ON r.rule_id=h.rule_id
      WHERE h.event_id=e.event_id
        AND r.lifecycle='ACTIVE'
    ) AS baseline_flagged,
    EXISTS (
      SELECT 1 FROM dq_review_hits AS h
      WHERE h.event_id=e.event_id
    ) AS expanded_flagged
FROM dq_review_events AS e;

SELECT
    COUNT(*) AS total_events,
    COUNT(*) FILTER (WHERE baseline_flagged)
      AS baseline_unique,
    COUNT(*) FILTER (WHERE expanded_flagged)
      AS expanded_unique,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND NOT baseline_flagged
    ) AS incremental_unique,
    COUNT(*) FILTER (
      WHERE NOT expanded_flagged
    ) AS unflagged
FROM dq_review_population_flags;
~~~

Kỳ vọng: **48 total, 15 baseline, 22 expanded, 7 incremental, 26 unflagged**.

### 9.2. Trùng R02/R03 trên cùng event IDs

~~~sql
WITH x AS (
 SELECT
    e.event_id,
    EXISTS (
      SELECT 1 FROM dq_review_hits AS h
      WHERE h.event_id=e.event_id AND h.rule_id='R02'
    ) AS r02,
    EXISTS (
      SELECT 1 FROM dq_review_hits AS h
      WHERE h.event_id=e.event_id AND h.rule_id='R03'
    ) AS r03
 FROM dq_review_events AS e
)
SELECT
    COUNT(*) FILTER (WHERE r02) AS r02_hits,
    COUNT(*) FILTER (WHERE r03) AS r03_hits,
    COUNT(*) FILTER (WHERE r02 AND r03) AS intersection,
    COUNT(*) FILTER (WHERE r02 OR r03) AS union_hits,
    (
      COUNT(*) FILTER (WHERE r02 AND r03)::NUMERIC
      / NULLIF(
          COUNT(*) FILTER (WHERE r02 OR r03),0
        )
    ) AS jaccard_or_null
FROM x;
~~~

Kỳ vọng `r02_hits=4, r03_hits=4, intersection=4, union_hits=4, jaccard=1` **trong fixture**. Không suy ra hai implementations có thể thay thế ở mọi runtime vì R03 có thể parse/round theo một thư viện khác ở production, hoặc một rule có data lineage/alert ownership riêng.

### 9.3. Incremental theo thứ tự rule ID

~~~sql
SELECT
    r.rule_id,
    r.lifecycle,
    r.cost_units_per_1000,
    COUNT(DISTINCT h.event_id) AS rule_hits,
    COUNT(DISTINCT h.event_id) FILTER (
      WHERE NOT EXISTS (
        SELECT 1 FROM dq_review_hits AS earlier
        WHERE earlier.event_id=h.event_id
          AND earlier.rule_id<r.rule_id
      )
    ) AS novel_hits_given_prior_rules
FROM dq_review_rule_catalog AS r
LEFT JOIN dq_review_hits AS h
  ON h.rule_id=r.rule_id
GROUP BY r.rule_id,r.lifecycle,r.cost_units_per_1000
ORDER BY r.rule_id;
~~~

Kỳ vọng `novel_hits_given_prior_rules` theo R01..R08 là:
**0, 4, 0, 4, 4, 3, 3, 4**. Tổng theo thứ tự=22. Đây là **thứ tự minh họa cố định**, không là Shapley value; đổi thứ tự sẽ phân bổ giá trị giữa R02 và R03 khác đi.

### 9.4. Leave-one-out của từng rule ACTIVE

~~~sql
SELECT
    r.rule_id,
    COUNT(DISTINCT h.event_id) FILTER (
      WHERE NOT EXISTS (
        SELECT 1
        FROM dq_review_hits AS other_hit
        JOIN dq_review_rule_catalog AS other_rule
          ON other_rule.rule_id=other_hit.rule_id
        WHERE other_hit.event_id=h.event_id
          AND other_rule.lifecycle='ACTIVE'
          AND other_hit.rule_id<>r.rule_id
      )
    ) AS unique_lost_if_retired_alone
FROM dq_review_rule_catalog AS r
LEFT JOIN dq_review_hits AS h
  ON h.rule_id=r.rule_id
WHERE r.lifecycle='ACTIVE'
GROUP BY r.rule_id
ORDER BY r.rule_id;
~~~

Kỳ vọng:
- R01=0;
- R02=0;
- R03=0;
- R04=4;
- R05=4;
- R06=3.

**Cực kỳ quan trọng:** R02 và R03 đều có leave-one-out=0, **không có nghĩa được phép bỏ cả hai**. Nếu bỏ R03 trước, R02 trở thành control duy nhất cho bốn records. Chỉ đề xuất một thay đổi có controlled comparison, risk approval và rollback tại một thời điểm.

### 9.5. Dùng logic quy tắc thay cho đếm trùng input mẫu

Sự tương đương trên dữ liệu mẫu có ít nhất ba mức:
1. **Sample overlap:** hai rules bắt đúng cùng IDs tại cutoff trong fixture.
2. **Predicate equivalence:** chứng minh logic giống nhau trên toàn miền input đã ký hợp đồng; kiểm NULL, Unicode, decimal scale, Locale, overflow, source-specific mappings.
3. **Control equivalence:** ngoài predicate còn cùng coverage window, nguồn authoritative, severity/action, independence, monitoring, audit và failure behavior.

Chỉ khi mức 2 và 3 được kiểm/duyệt mới cân nhắc deprecate. Nhiều tổ chức vẫn giữ một **kiểm soát dự phòng độc lập** dù overlap100% vì khả năng phát hiện lỗi của chính evaluator.

## 10. PostgreSQL: gắn nhãn review độc lập và phân tích độ tin cậy

### 10.1. Không thay UNREVIEWED bằng GOOD

~~~sql
CREATE TEMP VIEW dq_review_truth_joined AS
SELECT
    f.event_id,f.batch_id,f.source_system,
    f.baseline_flagged,f.expanded_flagged,
    COALESCE(rv.truth_label,'UNREVIEWED')
      AS truth_label
FROM dq_review_population_flags AS f
LEFT JOIN dq_independent_review AS rv
  ON rv.event_id=f.event_id;
~~~

Kết quả: 48 records, 30 reviewed (13 BAD+17 GOOD), 18 UNREVIEWED.

### 10.2. Tỷ lệ phát hiện trong population đã review

~~~sql
SELECT
    COUNT(*) AS input_events,
    COUNT(*) FILTER (WHERE truth_label='BAD')
      AS reviewed_bad,
    COUNT(*) FILTER (WHERE truth_label='GOOD')
      AS reviewed_good,
    COUNT(*) FILTER (WHERE truth_label='UNREVIEWED')
      AS unreviewed,
    COUNT(*) FILTER (
      WHERE baseline_flagged AND truth_label='BAD'
    ) AS baseline_reviewed_tp,
    COUNT(*) FILTER (
      WHERE baseline_flagged AND truth_label='GOOD'
    ) AS baseline_reviewed_fp,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND truth_label='BAD'
    ) AS expanded_reviewed_tp,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND truth_label='GOOD'
    ) AS expanded_reviewed_fp,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND truth_label='UNREVIEWED'
    ) AS expanded_unreviewed_flags
FROM dq_review_truth_joined;
~~~

Kỳ vọng:
- Reviewed labels: **13 BAD,17 GOOD,18 UNREVIEWED**.
- Baseline reviewed: **9 TP,0 FP**, và 6 unreviewed flags.
- Expanded reviewed: **13 TP,1 FP**, và 8 unreviewed flags.
- **Reviewed-only recall** baseline=9/13≈69,23%; expanded=13/13=100%.
- **Reviewed-only precision** baseline=9/9=100%; expanded=13/14≈92,86%.

Những tỷ lệ này **không đại diện cho toàn bộ dữ liệu**: reviewed sample cố ý thiên lệch theo batch/source/exception. Report cả raw reviewed population, selection method, confidence limits (nếu tính được) và cases chưa xử lý. **Không** suy “candidate R08 có false-positive rate=25%” từ 1 GOOD trên 4 hits, bởi có1 hit UNREVIEWED; đúng theo reviewed subset là1/3≈33,33%, còn population-level rate chưa biết.

### 10.3. Bảng theo source để thấy khoảng trống review

~~~sql
SELECT
    source_system,
    COUNT(*) AS source_events,
    COUNT(*) FILTER (
      WHERE truth_label IN ('BAD','GOOD')
    ) AS reviewed,
    COUNT(*) FILTER (
      WHERE truth_label='BAD'
    ) AS reviewed_bad,
    COUNT(*) FILTER (WHERE baseline_flagged)
      AS baseline_flagged,
    COUNT(*) FILTER (WHERE expanded_flagged)
      AS expanded_flagged,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND truth_label='GOOD'
    ) AS reviewed_false_positives
FROM dq_review_truth_joined
GROUP BY source_system
ORDER BY source_system;
~~~

Kỳ vọng:

| Source | Events | Reviewed | Reviewed BAD | Baseline flags | Expanded flags | Reviewed FP |
|---|---:|---:|---:|---:|---:|---:|
| WEB | 16 | 11 | 5 | 4 | 6 | 0 |
| POS | 16 | 11 | 5 | 4 | 6 | 0 |
| PARTNER | 16 | 8 | 3 | 7 | 10 | 1 |

PARTNER có **ít reviewed coverage hơn**, nhưng nhiều findings hơn; không suy vội nó là nguồn “kém chất lượng nhất” nếu chưa xem customer mix, late reference, risk weighting và label sampling.

### 10.4. Rule-level reviewed TP/FP và UNKNOWN

~~~sql
SELECT
    e.rule_id,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='VIOLATION'
    ) AS hits,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='VIOLATION'
        AND rv.truth_label='BAD'
    ) AS reviewed_true_positives,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='VIOLATION'
        AND rv.truth_label='GOOD'
    ) AS reviewed_false_positives,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='VIOLATION'
        AND rv.event_id IS NULL
    ) AS unreviewed_hits,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='UNKNOWN_NOT_FINAL'
    ) AS unknown_finality
FROM dq_review_rule_evaluation AS e
LEFT JOIN dq_independent_review AS rv
  ON rv.event_id=e.event_id
GROUP BY e.rule_id
ORDER BY e.rule_id;
~~~

| Rule | Hits | Reviewed BAD | Reviewed GOOD | Unreviewed hits | Unknown finality |
|---|---:|---:|---:|---:|---:|
| R01 | 0 | 0 | 0 | 0 | 0 |
| R02 | 4 | 3 | 0 | 1 | 0 |
| R03 | 4 | 3 | 0 | 1 | 0 |
| R04 | 4 | 3 | 0 | 1 | 0 |
| R05 | 4 | 3 | 0 | 1 | 0 |
| R06 | 3 | 0 | 0 | 3 | 0 |
| R07 | 3 | 2 | 0 | 1 | 4 |
| R08 | 4 | 2 | **1** | 1 | 4 |

Với R06, reviewed denominator=0, nên `reviewed_precision=NULL/NOT_ASSESSED`. Đừng hiển thị "precision 0%" hoặc "100%" khi không có reviewed hits.

### 10.5. Điều tra E039 thay vì hạ ngưỡng bừa bãi

E039 có:
- `customer_id=C039` không NULL;
- `customer_in_ref=false` ở snapshot đầu vào được ghi FINAL;
- R08 kết luận **VIOLATION**;
- reviewer độc lập xác nhận **GOOD** (customer có tồn tại trong master authoritative).

Khả năng root cause: catalog replica chưa đủ, merge chưa đồng bộ, cross-namespace mapping sai hoặc snapshot được đánh FINAL sai. Cần kiểm manifest/completeness, source lineage, PK/tenant, watermark và temporal as-of; không tự điền `customer_in_ref=true` vào fixture hay sửa nhãn BAD để làm golden tests xanh.

**Quyết định hợp lý:** R08 giữ ở **SHADOW_CANDIDATE / HOLD_REFERENCE_REMEDIATION** cho đến khi xác minh/khắc phục nguồn catalog và chạy lại test trên snapshot có chứng cứ. Một quy tắc referential integrity đúng về SQL vẫn có thể gây chặn nhầm khi reference sai.

## 11. Chi phí và mức ưu tiên: không tự động hóa một con số duy nhất

### 11.1. Chi phí được chuẩn hóa theo cùng thang

Trong fixture, 6 ACTIVE rules có tổng **47 indexed compute units/1.000 events**. Nếu chạy thêm R07+R08 có tổng142. Sau khi *giả định* chứng minh R03 có thể thay bằng R02 trong mọi nguồn và được duyệt, chi phí baseline có thể giảm từ47 xuống29; nếu đưa thêm R07 vào SHADOW, tổng indexed cost69.

**Nhưng:** 47,29,69,142 là các con số tổng hợp từ cấu hình **synthetic**, không phải latency p99, không phản ánh network failures, cold cache, memory/GC, cardinality hoặc business cost. Trong production phải benchmark trên cùng input, cùng infrastructure/period/volume, phân biệt cost compute vs review vs downstream remediation.

### 11.2. Ma trận review từng rule

| Rule | Số hits | Novel theo thứ tự | Reviewed BAD | Reviewed GOOD | Không review | Nhận định |
|---|---:|---:|---:|---:|---:|---|
| R01 | 0 | 0 | 0 | 0 | 0 | Giữ critical sentinel, thử negative upstream |
| R02 | 4 | 4 | 3 | 0 | 1 | Giữ parse guard với owner |
| R03 | 4 | **0** | 3 | 0 | 1 | Xét merge sau proof/dual-run |
| R04 | 4 | 4 | 3 | 0 | 1 | Có incremental value |
| R05 | 4 | 4 | 3 | 0 | 1 | Có incremental value |
| R06 | 3 | 3 | 0 | 0 | 3 | **Thiếu evidence review**, không tắt |
| R07 | 3 | 3 | 2 | 0 | 1 | Ưu tiên bổ sung ở SHADOW, xử lý PENDING |
| R08 | 4 | 4 | 2 | **1** | 1 | Gap có thật nhưng reference phải sửa |

Không có một mục "DROP_NOW" được phép suy từ bảng này. Một công ty có thể chọn chi trả thêm để giữ control độc lập, hoặc bớt một rule kém độc lập khi có proof of equivalence/risk approval; quyết định phụ thuộc độ trọng yếu và các điều kiện thất bại liên quan.

### 11.3. Ví dụ score hỗ trợ thảo luận, không thay quyết định

Có thể gợi ý mô hình:

\[
\mathrm{priority\ evidence} =
(\mathrm{verified\ incremental\ risk},\
\mathrm{false\ block\ risk},\
\mathrm{unassessed\ population},\
\mathrm{cost},\
\mathrm{criticality}).
\]

Không chuyển tất cả về **một điểm số giả** khi không có trọng số có căn cứ. Nếu lập bảng chấm điểm, version hóa weights, giải thích tác động nhạy cảm, đặt hard governance gates và lưu phản biện của reviewer. Đặc biệt, *một confirmed false block ở critical data* có thể là veto dù estimated incremental catch cao.

## 12. Java 17: kiểm tra độc lập trên cùng source và reviewer truth

### 12.1. Nguyên tắc

Class dưới đây tái tạo **đúng 48 hàng source và 30 nhãn review** từ PostgreSQL. Nó kiểm **8 dispositions cho từng event**, giữ review labels tách khỏi evaluator, tính union/incremental/leave-one-out và negative tests. Mã chỉ thực hiện tính toán trong bộ nhớ: **không** gửi lệnh block/publish, không ghi vào production. Dữ liệu `customerInRef` là lookup flag giả lập; không dùng field từ event producer để xác minh referential integrity thật.

### 12.2. Java 17 đầy đủ

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class QualityRulePortfolioReview {
    private static final Pattern DECIMAL=Pattern.compile(
        "^[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?$");

    record Event(
        String id,String batch,String source,String orderId,
        String amountText,String currency,String ledgerCurrency,
        String customerId,boolean customerInRef,String finality
    ) {}

    record Rule(String id,String lifecycle,int costUnits) {}

    static List<Rule> rules() {
        return List.of(
            new Rule("R01","ACTIVE",2),
            new Rule("R02","ACTIVE",12),
            new Rule("R03","ACTIVE",18),
            new Rule("R04","ACTIVE",5),
            new Rule("R05","ACTIVE",4),
            new Rule("R06","ACTIVE",6),
            new Rule("R07","CANDIDATE",40),
            new Rule("R08","CANDIDATE",55)
        );
    }

    static List<Event> source() {
        return List.of(
            new Event("E001", "B01", "WEB", "O001", "101.00", "USD", "USD", "C001", true, "FINAL"),
            new Event("E002", "B01", "WEB", "O002", "102.00", "USD", "USD", "C002", true, "FINAL"),
            new Event("E003", "B01", "WEB", "O003", "103.00", "USD", "USD", "C003", true, "FINAL"),
            new Event("E004", "B01", "WEB", "O004", "oops", "USD", "USD", "C004", true, "FINAL"),
            new Event("E005", "B01", "WEB", "O005", "105.00", "USD", "USD", "C005", true, "FINAL"),
            new Event("E006", "B01", "WEB", "O006", "-9.00", "USD", "USD", "C006", true, "FINAL"),
            new Event("E007", "B01", "WEB", "O007", "107.00", "USD", "USD", "C007", true, "FINAL"),
            new Event("E008", "B01", "WEB", "O008", "108.00", "XYZ", "XYZ", "C008", true, "FINAL"),
            new Event("E009", "B01", "WEB", "O009", "109.00", "USD", "EUR", "C009", true, "FINAL"),
            new Event("E010", "B01", "WEB", "O010", "110.00", "USD", "USD", "C010", true, "FINAL"),
            new Event("E011", "B01", "WEB", "O011", "111.00", "USD", "USD", "C011", false, "FINAL"),
            new Event("E012", "B01", "WEB", "O012", "112.00", "USD", "USD", "C012", true, "PENDING"),
            new Event("E013", "B01", "WEB", "O013", "113.00", "USD", "USD", "C013", true, "FINAL"),
            new Event("E014", "B01", "WEB", "O014", "114.00", "USD", "USD", null, true, "FINAL"),
            new Event("E015", "B01", "WEB", "O015", "115.00", "USD", "USD", "C015", true, "FINAL"),
            new Event("E016", "B01", "WEB", "O016", "116.00", "USD", "USD", "C016", true, "FINAL"),
            new Event("E017", "B02", "POS", "O017", "117.00", "USD", "USD", "C017", true, "FINAL"),
            new Event("E018", "B02", "POS", "O018", "118.00", "USD", "USD", "C018", true, "FINAL"),
            new Event("E019", "B02", "POS", "O019", "119.00", "USD", "USD", "C019", true, "FINAL"),
            new Event("E020", "B02", "POS", "O020", "12,34", "USD", "USD", "C020", true, "FINAL"),
            new Event("E021", "B02", "POS", "O021", "121.00", "USD", "USD", "C021", true, "FINAL"),
            new Event("E022", "B02", "POS", "O022", "-4.00", "USD", "USD", "C022", true, "FINAL"),
            new Event("E023", "B02", "POS", "O023", "123.00", "USD", "USD", "C023", true, "FINAL"),
            new Event("E024", "B02", "POS", "O024", "124.00", "GBP", "GBP", "C024", true, "FINAL"),
            new Event("E025", "B02", "POS", "O025", "125.00", "USD", "EUR", "C025", true, "FINAL"),
            new Event("E026", "B02", "POS", "O026", "126.00", "USD", "USD", "C026", true, "FINAL"),
            new Event("E027", "B02", "POS", "O027", "127.00", "USD", "USD", "C027", false, "FINAL"),
            new Event("E028", "B02", "POS", "O028", "128.00", "USD", "USD", "C028", true, "PENDING"),
            new Event("E029", "B02", "POS", "O029", "129.00", "USD", "USD", "C029", true, "FINAL"),
            new Event("E030", "B02", "POS", "O030", "130.00", "USD", "USD", null, true, "FINAL"),
            new Event("E031", "B02", "POS", "O031", "131.00", "USD", "USD", "C031", true, "FINAL"),
            new Event("E032", "B02", "POS", "O032", "132.00", "USD", "USD", "C032", true, "FINAL"),
            new Event("E033", "B03", "PARTNER", "O033", "133.00", "USD", "USD", "C033", true, "FINAL"),
            new Event("E034", "B03", "PARTNER", "O034", "134.00", "USD", "USD", "C034", true, "FINAL"),
            new Event("E035", "B03", "PARTNER", "O035", "135.00", "USD", "USD", "C035", true, "FINAL"),
            new Event("E036", "B03", "PARTNER", "O036", "12.345", "USD", "USD", "C036", true, "FINAL"),
            new Event("E037", "B03", "PARTNER", "O037", "137.00", "USD", "USD", "C037", true, "FINAL"),
            new Event("E038", "B03", "PARTNER", "O038", "-6.00", "USD", "USD", "C038", true, "FINAL"),
            new Event("E039", "B03", "PARTNER", "O039", "139.00", "USD", "USD", "C039", false, "FINAL"),
            new Event("E040", "B03", "PARTNER", "O040", "140.00", "JPY", "JPY", "C040", true, "FINAL"),
            new Event("E041", "B03", "PARTNER", "O041", "141.00", "USD", "EUR", "C041", true, "FINAL"),
            new Event("E042", "B03", "PARTNER", "O042", "142.00", "USD", "USD", null, true, "FINAL"),
            new Event("E043", "B03", "PARTNER", "O043", "143.00", "USD", "USD", "C043", true, "PENDING"),
            new Event("E044", "B03", "PARTNER", "O044", "144.00", "XYZ", "XYZ", "C044", true, "FINAL"),
            new Event("E045", "B03", "PARTNER", "O045", "145.00", "USD", "USD", "C045", false, "FINAL"),
            new Event("E046", "B03", "PARTNER", "O046", "-7.00", "USD", "USD", "C046", true, "FINAL"),
            new Event("E047", "B03", "PARTNER", "O047", " 10.00", "USD", "USD", "C047", true, "FINAL"),
            new Event("E048", "B03", "PARTNER", "O048", "148.00", "USD", "EUR", "C048", true, "PENDING")
        );
    }

    static Map<String,String> reviewerTruth() {
        Map<String,String> m=new LinkedHashMap<>();
        m.put("E001","GOOD");
        m.put("E002","GOOD");
        m.put("E003","GOOD");
        m.put("E004","BAD");
        m.put("E005","GOOD");
        m.put("E006","BAD");
        m.put("E007","GOOD");
        m.put("E008","BAD");
        m.put("E009","BAD");
        m.put("E010","GOOD");
        m.put("E011","BAD");
        m.put("E017","GOOD");
        m.put("E018","GOOD");
        m.put("E019","GOOD");
        m.put("E020","BAD");
        m.put("E021","GOOD");
        m.put("E022","BAD");
        m.put("E023","GOOD");
        m.put("E024","BAD");
        m.put("E025","BAD");
        m.put("E026","GOOD");
        m.put("E027","BAD");
        m.put("E033","GOOD");
        m.put("E034","GOOD");
        m.put("E035","GOOD");
        m.put("E036","BAD");
        m.put("E037","GOOD");
        m.put("E038","BAD");
        m.put("E039","GOOD");
        m.put("E040","BAD");
        return Map.copyOf(m);
    }

    static Map<String,String> goldenByEvent() {
        // R01|R02|R03|R04|R05|R06|R07|R08
        Map<String,String> m=new LinkedHashMap<>();
        m.put("E001","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E002","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E003","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E004","PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS");
        m.put("E005","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E006","PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS");
        m.put("E007","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E008","PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS");
        m.put("E009","PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS");
        m.put("E010","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E011","PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION");
        m.put("E012","PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL");
        m.put("E013","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E014","PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY");
        m.put("E015","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E016","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E017","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E018","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E019","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E020","PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS");
        m.put("E021","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E022","PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS");
        m.put("E023","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E024","PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS");
        m.put("E025","PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS");
        m.put("E026","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E027","PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION");
        m.put("E028","PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL");
        m.put("E029","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E030","PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY");
        m.put("E031","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E032","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E033","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E034","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E035","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E036","PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS");
        m.put("E037","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E038","PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS");
        m.put("E039","PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION");
        m.put("E040","PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS");
        m.put("E041","PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS");
        m.put("E042","PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY");
        m.put("E043","PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL");
        m.put("E044","PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS");
        m.put("E045","PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION");
        m.put("E046","PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS");
        m.put("E047","PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS");
        m.put("E048","PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL");
        return Map.copyOf(m);
    }

    static void require(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static BigDecimal decimalOrNull(String value) {
        if (value==null || value.length()>48
            || !DECIMAL.matcher(value).matches()) return null;
        try {
            return new BigDecimal(value)
                .setScale(2,RoundingMode.UNNECESSARY);
        } catch (NumberFormatException
                 | ArithmeticException invalid) {
            return null;
        }
    }

    static String evaluate(Event e,String rule) {
        BigDecimal n=decimalOrNull(e.amountText());
        return switch (rule) {
            case "R01" -> e.orderId()==null
                ?"VIOLATION":"PASS";
            case "R02","R03" -> n==null
                ?"VIOLATION":"PASS";
            case "R04" -> n==null
                ?"NOT_APPLICABLE"
                :n.signum()<0?"VIOLATION":"PASS";
            case "R05" -> ("USD".equals(e.currency())
                || "EUR".equals(e.currency()))
                ?"PASS":"VIOLATION";
            case "R06" -> e.customerId()==null
                ?"VIOLATION":"PASS";
            case "R07" ->
                !"FINAL".equals(e.finality())
                    ?"UNKNOWN_NOT_FINAL"
                    :Objects.equals(
                      e.currency(),e.ledgerCurrency())
                        ?"PASS":"VIOLATION";
            case "R08" ->
                e.customerId()==null
                    ?"NOT_APPLICABLE_MISSING_KEY"
                    :!"FINAL".equals(e.finality())
                        ?"UNKNOWN_NOT_FINAL"
                        :e.customerInRef()
                            ?"PASS":"VIOLATION";
            default -> throw new IllegalArgumentException(
                "Unknown rule "+rule);
        };
    }

    static String signature(Event e,List<Rule> catalog) {
        List<String> outcomes=new ArrayList<>();
        for (Rule r:catalog) {
            outcomes.add(evaluate(e,r.id()));
        }
        return String.join("|",outcomes);
    }

    static Set<String> hits(List<Event> events,String rule) {
        Set<String> result=new LinkedHashSet<>();
        for (Event e:events) {
            if ("VIOLATION".equals(evaluate(e,rule))) {
                result.add(e.id());
            }
        }
        return result;
    }

    static int labeledCount(
        Set<String> ids,Map<String,String> truth,String label
    ) {
        int found=0;
        for (String id:ids) {
            if (label.equals(truth.getOrDefault(
                    id,"UNREVIEWED"))) found++;
        }
        return found;
    }

    static void negativeTests(List<Event> data) {
        Event e=data.get(0);

        Event missingOrder=new Event("X01","T","WEB",null,
            "10.00","USD","USD","C01",true,"FINAL");
        require("VIOLATION".equals(
            evaluate(missingOrder,"R01")),
            "R01 zero hits is not proof of no value");

        Event invalidScale=new Event("X02","T","WEB","O02",
            "12.345","USD","USD","C02",true,"FINAL");
        require("VIOLATION".equals(
            evaluate(invalidScale,"R02"))
            && "VIOLATION".equals(
                evaluate(invalidScale,"R03"))
            && "NOT_APPLICABLE".equals(
                evaluate(invalidScale,"R04")),
            "Reject invalid scale without rounding");

        Event normalized=new Event("X03","T","WEB","O03",
            "2.000","USD","USD","C03",true,"FINAL");
        require("PASS".equals(
            evaluate(normalized,"R02")),
            "Trailing zero can be normalized exactly");

        Event pendingMismatch=new Event("X04","T","WEB",
            "O04","10.00","USD","EUR","C04",true,"PENDING");
        require("UNKNOWN_NOT_FINAL".equals(
            evaluate(pendingMismatch,"R07"))
            && "UNKNOWN_NOT_FINAL".equals(
                evaluate(pendingMismatch,"R08")),
            "Pending reference is not verified violation");

        Event missingCustomerPending=new Event("X05","T",
            "WEB","O05","10.00","USD","USD",
            null,true,"PENDING");
        require("VIOLATION".equals(
            evaluate(missingCustomerPending,"R06"))
            && "NOT_APPLICABLE_MISSING_KEY".equals(
                evaluate(missingCustomerPending,"R08")),
            "Null FK and reference PENDING have distinct scope");

        Event unsupportedMatching=new Event("X06","T",
            "WEB","O06","10.00","XYZ","XYZ",
            "C06",true,"FINAL");
        require("VIOLATION".equals(
            evaluate(unsupportedMatching,"R05"))
            && "PASS".equals(
                evaluate(unsupportedMatching,"R07")),
            "Allowed-currency differs from source-ledger match");

        Event unrecognizedCustomer=new Event("X07","T",
            "WEB","O07","10.00","USD","USD",
            "C07",false,"FINAL");
        require("VIOLATION".equals(
            evaluate(unrecognizedCustomer,"R08")),
            "Reference link check at final snapshot");

        require("GOOD".equals(reviewerTruth().get("E039"))
            && "VIOLATION".equals(
                evaluate(data.get(38),"R08")),
            "E039 is confirmed false positive requiring review");
    }

    static void golden() {
        List<Event> events=source();
        List<Rule> catalog=rules();
        Map<String,String> truth=reviewerTruth();
        Map<String,String> expected=goldenByEvent();

        require(events.size()==48 && catalog.size()==8
            && truth.size()==30 && expected.size()==48,
            "Source, catalog, review, golden cardinality");

        Set<String> seen=new HashSet<>();
        for (Event e:events) {
            require(seen.add(e.id()),"Duplicate event ID "+e.id());
            require(expected.get(e.id()).equals(
                signature(e,catalog)),
                "Golden per-event signature "+e.id());
        }

        Map<String,Set<String>> hitSets=new LinkedHashMap<>();
        int[] expectedHits={0,4,4,4,4,3,3,4};
        int[] expectedNovel={0,4,0,4,4,3,3,4};
        Set<String> cumulative=new LinkedHashSet<>();
        int allHits=0,baselineHits=0,costAll=0,costActive=0;
        for (int i=0;i<catalog.size();i++) {
            Rule rule=catalog.get(i);
            Set<String> hit=hits(events,rule.id());
            hitSets.put(rule.id(),hit);
            require(hit.size()==expectedHits[i],
                "Rule hits "+rule.id());
            Set<String> novel=new HashSet<>(hit);
            novel.removeAll(cumulative);
            require(novel.size()==expectedNovel[i],
                "Ordered marginal hits "+rule.id());
            cumulative.addAll(hit);
            allHits+=hit.size();
            costAll+=rule.costUnits();
            if ("ACTIVE".equals(rule.lifecycle())) {
                baselineHits+=hit.size();
                costActive+=rule.costUnits();
            }
        }
        require(allHits==26 && baselineHits==19
            && costAll==142 && costActive==47,
            "Rule-hit counts and synthetic cost index");
        require(cumulative.size()==22,"Expanded union");

        Set<String> baseline=new HashSet<>();
        for (int i=0;i<6;i++) {
            baseline.addAll(hitSets.get(catalog.get(i).id()));
        }
        require(baseline.size()==15,"Active distinct union");
        require(hitSets.get("R02").equals(hitSets.get("R03")),
            "R02/R03 match on fixture only");

        int[] leaveOneOut={0,0,0,4,4,3};
        for (int i=0;i<6;i++) {
            Set<String> other=new HashSet<>();
            for (int j=0;j<6;j++) {
                if (i!=j) other.addAll(
                    hitSets.get(catalog.get(j).id()));
            }
            Set<String> lost=new HashSet<>(
                hitSets.get(catalog.get(i).id()));
            lost.removeAll(other);
            require(lost.size()==leaveOneOut[i],
                "Leave-one-out of "+catalog.get(i).id());
        }

        Set<String> removingBoth=new HashSet<>();
        for (int i=0;i<6;i++) {
            if (i!=1 && i!=2) removingBoth.addAll(
                hitSets.get(catalog.get(i).id()));
        }
        require(baseline.size()-removingBoth.size()==4,
            "Retiring both R02 and R03 loses four events");

        int good=0,bad=0;
        for (String label:truth.values()) {
            if ("GOOD".equals(label)) good++;
            else if ("BAD".equals(label)) bad++;
            else throw new IllegalStateException("Bad review label");
        }
        require(good==17 && bad==13,"Reviewed labels");
        require(labeledCount(baseline,truth,"BAD")==9
            && labeledCount(baseline,truth,"GOOD")==0
            && labeledCount(baseline,truth,"UNREVIEWED")==6,
            "Baseline reviewed attribution");
        require(labeledCount(cumulative,truth,"BAD")==13
            && labeledCount(cumulative,truth,"GOOD")==1
            && labeledCount(cumulative,truth,"UNREVIEWED")==8,
            "Expanded reviewed attribution");

        require(labeledCount(hitSets.get("R06"),truth,
            "UNREVIEWED")==3,
            "R06 has no reviewed findings, NOT_ASSESSED");
        require(labeledCount(hitSets.get("R07"),truth,"BAD")==2,
            "R07 reviewed incremental BAD");
        require(labeledCount(hitSets.get("R08"),truth,"BAD")==2
            && labeledCount(hitSets.get("R08"),truth,"GOOD")==1,
            "R08 has confirmed false positive");
        require("UNKNOWN_NOT_FINAL".equals(
            evaluate(events.get(47),"R07")),
            "E048 cannot be marked a verified mismatch");

        Map<String,Integer> sourceCounts=new HashMap<>();
        Map<String,Integer> baseSource=new HashMap<>();
        Map<String,Integer> expandedSource=new HashMap<>();
        for (Event e:events) {
            sourceCounts.merge(e.source(),1,Integer::sum);
            if (baseline.contains(e.id())) {
                baseSource.merge(e.source(),1,Integer::sum);
            }
            if (cumulative.contains(e.id())) {
                expandedSource.merge(e.source(),1,Integer::sum);
            }
        }
        require(sourceCounts.get("WEB")==16
            && sourceCounts.get("POS")==16
            && sourceCounts.get("PARTNER")==16,
            "Source cohort size");
        require(baseSource.get("WEB")==4
            && baseSource.get("POS")==4
            && baseSource.get("PARTNER")==7,
            "Baseline flags by source");
        require(expandedSource.get("WEB")==6
            && expandedSource.get("POS")==6
            && expandedSource.get("PARTNER")==10,
            "Expanded flags by source");

        List<Event> reverse=new ArrayList<>(events);
        Collections.reverse(reverse);
        for (Event e:reverse) {
            require(expected.get(e.id()).equals(
                signature(e,catalog)),
                "Order dependent result "+e.id());
        }
        negativeTests(events);

        System.out.println(
            "events=48 reviewed_bad=13 reviewed_good=17 "
            +"unreviewed=18");
        System.out.println(
            "active_rule_hits=19 baseline_unique=15 "
            +"all_rule_hits=26 expanded_unique=22");
        System.out.println(
            "new_unique=7 reviewed_tp_added=4 "
            +"expanded_reviewed_fp=1");
        System.out.println(
            "R02_R03_overlap=4 R03_ordered_novel=0 "
            +"R06_unreviewed_hits=3");
        System.out.println(
            "synthetic_cost_base=47 synthetic_cost_all=142");
        System.out.println("Golden assertions PASS");
    }

    public static void main(String[] args) {
        golden();
    }
}
~~~

### 12.3. Đầu ra kỳ vọng

~~~text
events=48 reviewed_bad=13 reviewed_good=17 unreviewed=18
active_rule_hits=19 baseline_unique=15 all_rule_hits=26 expanded_unique=22
new_unique=7 reviewed_tp_added=4 expanded_reviewed_fp=1
R02_R03_overlap=4 R03_ordered_novel=0 R06_unreviewed_hits=3
synthetic_cost_base=47 synthetic_cost_all=142
Golden assertions PASS
~~~

Đây là **output mong đợi từ fixture**, chưa phải log compiler. Có thể lưu class thành `QualityRulePortfolioReview.java` và chạy bằng Java 17. Golden test chỉ xác nhận implementation trên **cùng dữ liệu và contract**, không xác nhận nguồn truth thực tế, hiệu năng production hoặc quyền tự bỏ rule.

### 12.4. Những ranh giới không được quên

- Source fixture là 48 logical events, không chứa retry/revision conflict hoặc customer PII.
- `customerInRef` chỉ là lookup flag để mô phỏng, không được tin nếu source event tự cung cấp.
- Reviewer truth được lưu riêng nhưng vẫn là nhãn giả lập; production cần review independence, scope và audit.
- Rule R02/R03 trùng trong Java demo không chứng minh equivalence ở deployment khác.
- Cost indexed units/1.000 events là giả định, không phải p95/p99 latency thật.
- Mọi rule chỉ trả finding; không có lệnh chặn production từ mã này.
- Bằng chứng E039 cho thấy một catalog được gắn FINAL vẫn có thể không complete.

## 13. Zero-hit rules: bảo vệ hiếm nhưng trọng yếu

### 13.1. R01 không có hits chưa chứng minh vô dụng

R01 yêu cầu `order_id` khác NULL; cả48 events trong fixture đều có ID. Có thể đó là do upstream NOT NULL, producer từ chối bản ghi sai trước khi đến evaluator, sampling chưa bao phủ sự cố hiếm, hoặc rule bị pre-filter khiến không thấy bản ghi lỗi. Trong cả bốn trường hợp, `hit_count=0` **không** chứng minh có thể tắt rule.

Một control trọng yếu cần kiểm:
- Source manifest và số events đã được evaluator xử lý.
- Những bản ghi upstream bị reject, không chỉ curated table.
- Negative sentinel test về NULL và missing/invalid order ID.
- Source drift/replay/backfill, lỗi evaluator/timeout và trạng thái UNKNOWN.
- Business impact, yêu cầu compliance/audit, compensating controls.
- Owner, last incident và quyết định risk acceptance có chữ ký.

~~~sql
-- Negative sentinel: chỉ kiểm logic, không thêm hàng sai vào production.
SELECT
  CASE WHEN NULL::TEXT IS NULL
       THEN 'VIOLATION' ELSE 'PASS' END
    AS missing_order_id_should_be_violation;
~~~

Kỳ vọng `VIOLATION`; không được gọi 0 hits là 100% quality nếu source manifest hoặc evaluator coverage chưa được xác minh.

### 13.2. Khi nào tần suất thấp vẫn giá trị cao?

Batch checksum, uniqueness across replay và so đối chiếu tiền tổng có thể rất ít báo lỗi nhưng ngăn sự cố có blast radius lớn. Risk review phải nhìn **mức thiệt hại nếu missed**, khả năng phát hiện sớm và tính độc lập với upstream; không chỉ số lần rule gửi email.

## 14. R02/R03: ứng viên gộp, không phải hai rule được phép xóa

### 14.1. Các phép tính phải được hiểu trong cùng tập

- R02 và R03 cùng bắt **E004,E020,E036,E047**.
- Intersection=4, union=4, Jaccard=1 **trên fixture**.
- Ordered marginal R02=4 và R03=0 nếu R02 đứng trước.
- Leave-one-out R02=0 khi R03 còn active; leave-one-out R03=0 khi R02 còn active.
- Bỏ **cả hai** khỏi baseline gây mất **4 unique findings**.

Hai rules cùng có `leave_one_out=0` không có nghĩa được bỏ cả hai cùng lúc. Sau khi bỏ R03, R02 trở thành tầng kiểm soát duy nhất cho nhóm lỗi này.

### 14.2. Tương đương trong mẫu khác tương đương control

| Loại bằng chứng | Cần chứng minh |
|---|---|
| **Sample-equivalence** | Cùng IDs, statuses, source snapshot và window |
| **Predicate-equivalence** | Cùng semantics với NULL, Unicode, decimal scale, Locale, overflow, source versions |
| **Control-equivalence** | Cùng grain, source coverage, severity, timeliness, action, audit, failure mode và owner |

Nếu R02 ở producer trước normalization, R03 ở warehouse sau normalization, chúng có thể phát hiện các sự cố ở những điểm kiểm soát khác nhau. Trùng sample không tự động chứng minh R03 mất giá trị **defense-in-depth**.

### 14.3. Quy trình gộp có thể kiểm toán

1. Gắn R03 là **MERGE_CANDIDATE**, không RETIRED.
2. Kiểm predicates/source lineage và các version/config đang thật sự chạy.
3. Thêm negative tests: NULL, space, sign, trailing zeros, nonzero extra digits, exponent, non-ASCII, late events, replay.
4. So dual-run trong SHADOW trên cùng population, cutoff và reference.
5. Đánh giá false negatives, source-specific differences và evaluator coverage.
6. Benchmark latency/cost/CPU trên representative workload.
7. Ghi risk owner approval và compensating control.
8. Giảm hành động của **một** rule theo version, giữ rollback target.
9. Quan sát drift và kiểm downstream source count.
10. Retire chính thức chỉ sau verified release và audit.

Chỉ số chi phí giả định có thể giảm **47→29 indexed units/1.000 events** nếu R03 được thay thế, tương đương18/47≈38,30% trên **mô hình giả lập**, không phải CPU hoặc p99 thực tế.

## 15. Tìm khoảng trống kiểm soát từ business lineage

### 15.1. Sáu chiều chất lượng và những gì đang thiếu

| Chiều | Kiểm soát hiện có | Khoảng trống |
|---|---|---|
| Completeness | R01 order ID, R06 customer ID | Batch/source manifest missing partitions |
| Validity | R02/R03 decimal, R04 nonnegative | Applicability theo transaction type; upper bounds |
| Accuracy | Chỉ kiểm amount parse | Amount ledger reconciliation ở cùng grain |
| Consistency | R05 currency trong USD/EUR | R07 source currency so với ledger |
| Uniqueness | Source IDs unique trong fixture | Duplicate logical orders/revisions across retries |
| Timeliness | Có PENDING state | Arrival lag, finality lag, late source corrections |
| Referential consistency | R06 nonnull customer | R08 customer tồn tại trong authoritative master |

Không có metric cho một dimension thì ghi **NOT_ASSESSED**, không tự suy PASS.

~~~mermaid
flowchart LR
  A["Raw source events"] --> B["Existing validity + completeness"]
  B --> C["Curated facts"]
  L["Finalized ledger"] --> D["Cross-system currency / amount"]
  M["Customer master SCD2"] --> E["Referential integrity"]
  C --> D
  C --> E
  W["Manifest + watermark"] --> F["Source completeness / timeliness"]
  D --> G["Consumer data product"]
  E --> G
  F --> G
~~~

Từ mỗi luồng, hỏi: thiếu input/partition có ai phát hiện, reference có được finalise, join có đúng một match, source valid nhưng ledger inconsistent có bị phát hiện, duplicate retry có làm tăng tổng không?

### 15.2. Những gap chưa thể bật rule ngay

| Gap ID | Invariant | Trạng thái |
|---|---|---|
| CUR-01 | Source currency bằng authoritative ledger | R07 SHADOW_CANDIDATE |
| FK-01 | Nonnull customer có reference đúng as-of | R08 HOLD_REFERENCE_REMEDIATION |
| UNI-01 | Một logical order/revision, không double replay | REQUIRE_BUSINESS_KEY |
| SLA-01 | Event/partition tới đúng hạn | REQUIRE_TIMESTAMPS |
| AMT-01 | Amount aggregate khớp authoritative ledger | REQUIRE_REFERENCE |
| SRC-01 | Mọi source partitions accounted | REQUIRE_MANIFEST |

Không có source evidence hoặc denominator phù hợp thì backlog gap là **hợp đồng cần làm**, chưa phải một rule đã triển khai.

## 16. R07: currency được phép khác currency khớp ledger

### 16.1. R05 và R07 có hai mục đích

- E009: USD ở source, EUR ở ledger → R05 PASS, R07 VIOLATION.
- E025: USD/EUR → R05 PASS, R07 VIOLATION.
- E041: USD/EUR → R07 VIOLATION, nhưng UNREVIEWED.
- E048: USD/EUR, reference PENDING → **UNKNOWN_NOT_FINAL**, không tự FAIL.
- E008: XYZ/XYZ → R05 VIOLATION, R07 PASS vì text khớp dù không nằm trong allowed product currencies.

Vì vậy R07 bổ sung **3 unique findings**: 2 được review BAD, 1 chưa review. Cần ledger FINAL theo đúng event/revision, tenant/source và as-of time. Một mã tiền tệ hợp lệ trong isolation **không** chứng minh nhất quán giữa hai hệ thống.

### 16.2. Scope R07 cho production

Cần thiết kế đủ: business identity, ledger snapshot/cutoff, finality manifest, one-to-one reference cardinality, currency normalization, NULL/missing/no-reference/ambiguous statuses, correction version, source-level coverage, alert severity và fail-closed behavior. Bắt đầu **SHADOW** cho đến khi có reviewed precision/coverage, SLO và owner approval.

E048 không phải confirmed missed violation vì reference chưa FINAL. Khi ledger FINAL, tạo **assessment revision mới**; không sửa lịch sử rằng rule từng xác nhận bốn vi phạm ở cutoff cũ.

## 17. R08: có customer ID không bảo đảm tồn tại trong master

### 17.1. R06 và R08 không thay thế nhau

R06 bắt ba NULL customer IDs (E014,E030,E042). R08 không áp dụng với NULL key, nhưng tìm được:
- E011: reviewed BAD.
- E027: reviewed BAD.
- E039: reviewed GOOD, **confirmed false positive**.
- E045: UNREVIEWED.

R08 có2 reviewed true positives,1 reviewed false positive,1 unreviewed. Với ba reviewed hits, reviewed-only false-positive rate=1/3≈33,33%, **không** kết luận population FP rate hay gọi 1/4 là observed reviewed rate.

### 17.2. Root cause của E039 là blocker promotion

Reviewer độc lập xác nhận C039 có trong master có thẩm quyền, nhưng lookup flag false trên snapshot được khai FINAL. Khả năng:
- Reference replica chưa complete dù manifest nói FINAL.
- Tenant namespace/key normalization sai.
- SCD2 time-bound version thiếu hoặc overlap.
- Customer merge/restoration chưa đồng bộ.
- Timeout/lookup error bị map thành NOT_FOUND.

Không sửa nhãn GOOD thành BAD chỉ để golden tests xanh và không tự chọn một reference version ngẫu nhiên. Mở incident, xác minh reference authority, sửa catalog/manifest/temporal join, review lại E039 và E045 rồi mới chạy SHADOW R08.

### 17.3. SQL mẫu production có kiểm thời gian và cardinality

~~~sql
-- MINH HỌA: không chạy trên TEMP fixture của bài.
SELECT
  o.order_id,
  CASE
    WHEN o.customer_id IS NULL THEN 'MISSING_CUSTOMER'
    WHEN NOT m.is_final THEN 'REFERENCE_PENDING'
    WHEN COUNT(d.customer_version_id)=0 THEN 'NO_REFERENCE_FINAL'
    WHEN COUNT(d.customer_version_id)=1 THEN 'MATCHED_UNIQUE'
    ELSE 'AMBIGUOUS_REFERENCE'
  END AS status
FROM order_events AS o
CROSS JOIN one_approved_reference_manifest AS m
LEFT JOIN customer_scd2 AS d
  ON d.tenant_id=o.tenant_id
 AND d.customer_id=o.customer_id
 AND o.event_time>=d.valid_from
 AND (d.valid_to IS NULL OR o.event_time<d.valid_to)
 AND d.snapshot_id=m.snapshot_id
GROUP BY o.order_id,o.customer_id,m.is_final;
~~~

Giả định `one_approved_reference_manifest` là **một row đúng version**. Nếu nhiều manifests, phải chọn authoritative snapshot trước CROSS JOIN để không nhân hàng. Trong mô hình đa tenant, GROUP BY cũng phải giữ `tenant_id` và identity scope đúng. Đây là snippet thiết kế, không cùng schema với `dq_review_events`.

**Quyết định:** R08 giữ **HOLD_REFERENCE_REMEDIATION**, chưa có quyền chặn. Chỉ sau khắc phục reference và independent adjudication mới xem xét SHADOW/canary.

## 18. Khoảng trống ngoài hai ứng viên

Để tránh tối ưu danh mục chỉ theo các cột fixture đang có, đưa vào backlog:
- **Uniqueness** theo order/revision qua Kafka replay/backfill.
- **Timeliness** event/ingest/finalisation lag và grace windows.
- **Completeness theo nguồn** manifests, offsets, partitions, missed populations.
- **Aggregate accuracy** sums theo tiền tệ, payment/invoice grain.
- **Applicability/validity** negative amount có thể hợp lệ cho refunds, nên R04 cần transaction status trong hệ thống thật.
- **Reference quality** catalog gắn FINAL vẫn có thể sai như E039.

Mỗi gap cần business owner, source-of-truth, eligibility, snapshot/cutoff, risk severity, measurement denominator và default behavior cho UNKNOWN/ERROR trước khi trở thành rule có thể hành động.

## 19. Vòng cải tiến có kiểm soát và chế độ quan sát

### 19.1. Một chu kỳ chuẩn

~~~mermaid
flowchart TD
  A["Inventory controls and owners"] --> B["Freeze source and reference snapshots"]
  B --> C["Profile coverage and evaluate rules"]
  C --> D["Compute overlap, union, marginal and leave-one-out"]
  D --> E["Independent review of flagged and passed events"]
  E --> F{"Enough evidence?"}
  F -->|No| G["Fill review/reference/manifest gaps"]
  G --> C
  F -->|Yes| H{"Disposition?"}
  H -->|Critical keep| I["Negative sentinel and monitoring"]
  H -->|Merge candidate| J["Dual-run / equivalence / owner approval"]
  H -->|New gap| K["Contract / SHADOW / adjudication"]
  J --> L["Canary with rollback + SLO"]
  K --> L
  I --> M["Periodic review + incidents"]
  L --> M
  M --> A
~~~

Các thay đổi phải dùng **immutable source snapshots, rule version, reference version và review-label version**. So sánh R02 từ nguồn B01 với R03 từ B03 trong khi schema thay đổi không là phép đo overlap công bằng.

### 19.2. Chế độ cho từng rule sau rà soát

| Rule | Quyết định tạm thời | Điều kiện bắt buộc |
|---|---|---|
| R01 | **KEEP_CRITICAL** | Kiểm source coverage và negative sentinel |
| R02 | **KEEP** | Bảo toàn input lexical/scale validation |
| R03 | **MERGE_CANDIDATE** | Dual-run proof và rollback, không retire ngay |
| R04 | **KEEP_WITH_REVIEW** | Xác nhận tính hợp lệ của refund/negative amount |
| R05 | **KEEP** | Policy currency by product/version |
| R06 | **KEEP_AND_ADJUDICATE** | Review ba NULL customer events, applicability |
| R07 | **SHADOW_VALIDATE** | Ledger FINAL, nhãn GOOD/BAD, SLO |
| R08 | **HOLD_REFERENCE_REMEDIATION** | Điều tra E039 và source reference truth |

Đây là kết luận trên **fixture giả lập**, không phải trạng thái triển khai thật của một tổ chức.

### 19.3. Không trao quyền chặn cho evaluator

Evaluator chỉ tính status và evidence; action router dùng legacy controls, approvals và rollout config version để quyết định hành động. Trong SHADOW:
- Tất cả candidate findings vẫn được ghi với provenance.
- Rule mới **không** thêm block/hold cho dữ liệu baseline-eligible.
- Gate hiện hành vẫn áp dụng như trước.
- Không dùng counterfactual `would_block` làm lệnh DELETE/reject/publish.
- Khi reference/monitor lỗi, ghi UNKNOWN/ERROR và coverage gap; không làm đẹp dashboard bằng 0 violations.

CANARY/ENFORCE chỉ được phê duyệt sau các hard gates về source completeness, independent adjudication, latency SLO, rollback drill, on-call authority và consumer risk.

### 19.4. Khi nào dừng rollout?

Dừng hoặc giảm scope khi:
- Có confirmed false block trên critical business record.
- Reviewer/reference labels đang tranh chấp hoặc source manifest không FINAL.
- Actual exposure vượt phạm vi canary approved.
- Evaluator error coverage, p99 latency, source lag hoặc backlog vượt SLO.
- Rule/code/config/source version không khớp.
- Waiver/exception bị dùng sai thẩm quyền.
- Evidence sink không ghi lại được các quyết định cần audit.
- Không có on-call hoặc đường release held data idempotent.

Rollback **chỉ tắt hành động của rule mới**, không tắt legacy gates; những bản ghi đã bị chặn cần review và phục hồi có phép, không tự publish tất cả.

## 20. Dashboard: phân biệt populations, findings và kết luận được review

### 20.1. SLI phải có mẫu số

| Metric | Numerator / denominator | Ghi chú |
|---|---|---|
| Source coverage | Seen logical IDs / manifest expected IDs | Không có manifest → UNKNOWN |
| Evaluator coverage | Outcome rows / expected applicable event×rule pairs | 48×8=384 trong fixture |
| Rule hit rate | VIOLATION / comparable rule evaluations | Tách UNKNOWN/NOT_APPLICABLE |
| Baseline unique rate | 15 / 48 | Không là tỷ lệ lỗi được xác nhận |
| Expanded unique rate | 22 / 48 | Có 1 reviewed FP và 8 unreviewed |
| Incremental candidate rate | 7 / 48 | Không coi 7 đều là lỗi thật |
| Reviewer coverage | 30 / 48 | Nhãn có selection bias |
| Reviewed-only baseline recall | 9 / 13 | Chỉ trên reviewed BAD |
| Reviewed-only expanded recall | 13 / 13 | Không suy ra population recall |
| Reviewed-only baseline precision | 9 / 9 | Không có reviewed FP trong baseline |
| Reviewed-only expanded precision | 13 / 14 | Một reviewed GOOD bị flag |
| Reference unknown rate | 8 UNKNOWN / 384 rule evaluations | Cùng 4 source events nhưng 2 rules |
| Cost index | Synthetic units per 1.000 events | Không là measured runtime |
| Alert actionability | Verified actioned alerts / all alerts | Cần reviewer/action records |
| Data recovery SLO | Held records resolved within SLA / eligible held | Chỉ sau gating thực |

**8 UNKNOWN outcomes không phải8 distinct source events**: R07 và R08 cùng UNKNOWN cho bốn IDs. Tương tự, 26 rule hits không phải26 records lỗi.

### 20.2. SQL lấy tỷ lệ đã review không chia cho 0

~~~sql
WITH stats AS (
 SELECT
  COUNT(*) FILTER (
    WHERE expanded_flagged AND truth_label='BAD'
  ) AS tp,
  COUNT(*) FILTER (
    WHERE expanded_flagged AND truth_label='GOOD'
  ) AS fp,
  COUNT(*) FILTER (
    WHERE truth_label='BAD'
  ) AS reviewed_bad
 FROM dq_review_truth_joined
)
SELECT
  tp,fp,reviewed_bad,
  tp::NUMERIC/NULLIF(tp+fp,0)
    AS reviewed_precision_or_null,
  tp::NUMERIC/NULLIF(reviewed_bad,0)
    AS reviewed_recall_or_null
FROM stats;
~~~

Kỳ vọng `tp=13, fp=1, reviewed_bad=13, precision=13/14, recall=13/13`. Đừng làm tròn tỷ lệ trước khi so policy threshold; nếu dùng cho display thì ghi rõ precision/report rounding.

### 20.3. Không dùng reviewer truth trong evaluator

Labels được tạo sau và độc lập với rule outcome. Nếu chọn labels bằng cách "rule flag=true ⇒ BAD" thì precision sẽ luôn100% theo định nghĩa tự tham chiếu. Reviewer phải có:
- Tài liệu business contract/source truth độc lập.
- Snapshot/cutoff, business ID/revision, role/approved reviewer.
- Trạng thái BAD/GOOD/INCONCLUSIVE/NOT_REVIEWED tách bạch.
- Quy trình giải quyết tranh chấp và correction/restatement.
- Sampling design đủ source/cohort và low-frequency cases.
- Redaction/RBAC cho dữ liệu nhạy cảm.

### 20.4. Việc 30 labels có thể bị thiên lệch

WEB được review11/16, POS11/16, PARTNER8/16. Trong PARTNER, E039 được review GOOD nhưng nhiều findings E041/E044/E045/E046/E047 chưa được review. Muốn suy tỷ lệ FP/TP thật, cần phân tầng theo source/batch/tier/risk và xem selection mechanism, không chỉ cộng 30 cases rồi gọi đại diện.

## 21. Vận hành hiệu năng, cảnh báo và độ bền bằng chứng

### 21.1. So cost chỉ sau khi cùng scope

Giả sử benchmark thật sau này:
1. Giữ cùng 48-source-style contract nhưng scale lên volume đại diện.
2. Measure p50/p95/p99, CPU, memory, GC, DB reference lookup and spill.
3. Chạy same source manifest/cutoff, same rule/policy snapshot.
4. Phân biệt warm-cache/cold-cache, source skew và reference latency.
5. Ghi số eligible, evaluated, violation, unknown, dropped diagnostic samples.
6. Tính cost per **reviewed incremental true positive** chỉ khi nguồn reviewer đủ đại diện; nếu denominator0, trả NOT_ASSESSED.
7. Đánh giá human-review time, false-block remediation và downstream lost data.
8. Giữ SLO/backpressure thresholds và fail behavior rõ.

Không đưa indexed units giả định thành kết quả benchmark.

### 21.2. Shadow observer không được làm tắc pipeline

~~~text
Immutable source / replay log
  +--> Existing business gate --> Current publisher
  |
  +--> Isolated candidate rule evaluator
         +--> Durable essential outcomes + counters
         +--> Bounded redacted diagnostic sample queue
                      +--> Sink healthy: store samples
                      +--> Sink slow: retry/drop OPTIONAL samples only
~~~

Nếu essential evidence ledger fail, đánh giá phải có status ERROR_EVALUATING/coverage gap theo contract. Có thể mất sample chẩn đoán khi quota đầy, nhưng **không được** giảm số findings hoặc xóa audit cần thiết để giữ hệ thống xanh. Nếu observer gây tắc đường baseline trong SHADOW, đó là sự cố vận hành phải xử lý.

### 21.3. Lưu đúng các trường để tái lập

| Field | Vai trò |
|---|---|
| `evaluation_run_id, source_snapshot, manifest` | Population đúng và đầy đủ |
| `event_id, logical_revision, source_system` | Business identity, idempotency |
| `rule_id, rule_version, compiled_hash` | Tái lập predicate |
| `reference_snapshot, cutoff, finality` | Authority/as-of của lookup |
| `candidate_status, reason, eligibility` | Quyết định của evaluator |
| `review_label, reviewer_id, review_snapshot` | Truth và nguồn độc lập |
| `rule_set_version, marginal_context` | Rule order/union để tính novel hits |
| `cost_model_version, benchmark_id` | Tách synthetic và real measurements |
| `decision_disposition, approved_by, effective_at` | Audit của keep/merge/deprecate |
| `rollback_target, incident_id, consumer_impact` | An toàn khi thay đổi |
| `evaluated_at, checkpoint_tx, sink_ack` | Durability và độ kịp thời |

Metrics label nên là dataset/source/rule/version/status/severity/window, **không** dùng event ID, customer ID, raw monetary value, record pointer hay PII làm labels; drilldown qua secure evidence ledger.

## 22. Runbook điều tra và quyết định cải tiến

### 22.1. Mười lăm bước rà soát

1. Ghi rule inventory, scope, owner và risk tier.
2. Cố định source manifest/cutoff, business event grain/revision và rule versions.
3. Kiểm input/evaluator coverage; nếu thiếu, không tính zero-hit value.
4. Tách PASS, VIOLATION, UNKNOWN, NOT_APPLICABLE, ERROR_EVALUATING.
5. Đếm distinct flagged IDs từng rule và union baseline.
6. Đo overlap pairs trên cùng population và same rule set.
7. Tính ordered marginal và **leave-one-out** cho phương án retire.
8. Kiểm predicate equivalence, source/grain/timeout/failure domains.
9. Phân tích theo source/tenant/amount band/business status.
10. Lấy reviewer truth độc lập cho flagged **và passed** sample.
11. Phân TP/FP/UNREVIEWED, kiểm reference finality và disputed truth.
12. Xác định missing controls theo business lineage và six dimensions.
13. Đo representative compute/latency và incident/on-call/review cost.
14. Ghi owner-approved disposition với compensating control, rollout plan, SLO và rollback.
15. Đối soát downstream sau thay đổi, giữ audit và ngày review tiếp theo.

### 22.2. Các tình huống phải escalations

- R08 gắn E039 là customer missing dù master-authoritative review nói hợp lệ.
- R01 zero hits nhưng upstream source vừa bỏ NOT NULL constraint.
- R03 bị ngừng trước khi R02 được chứng minh production equivalent.
- Reviewer chỉ kiểm các findings và không có sample passed records.
- R07 xác nhận mismatch bằng ledger PENDING/cutoff khác.
- Một source có nhiều physical retries làm rule-hits tăng bất thường.
- Dashboard báo 0 violations khi evaluator không ghi outcomes.
- Rule-new chặn production trước khi được bật chế độ phù hợp.
- Risk owner chưa ký nhưng config đã chuyển ENFORCE.

### 22.3. Owner của mỗi loại vấn đề

| Vấn đề | Owner | Nhóm hỗ trợ |
|---|---|---|
| Rule duplicated/logic drift | Data engineering | Steward + SRE |
| Critical zero-hit sentinel | Data product owner | Producer/schema owner |
| Missing reviewer labels | Quality governance | Independent reviewers |
| Currency ledger mismatch | Finance/source ledger owner | BI + engineering |
| Customer reference E039 | Customer master owner | Steward + identity team |
| Backpressure/evaluator outage | Platform/SRE | DQ developer |
| Incorrect retirement decision | Change approver/risk owner | Audit |
| Missing manifest/timeliness | Source pipeline owner | SRE + consumer |
| False block/release | Business owner/on-call | Steward + downstream teams |

### 22.4. Điều kiện đóng review change

- Có bản ghi change request/version, phê duyệt và lịch sử chênh lệch.
- Source/label/reference snapshots khớp và coverage đủ.
- Quyết định không suy UNKNOWN/UNREVIEWED thành GOOD.
- Candidate implementation được so với baseline và có rollback.
- Source/consumer owner đã chấp nhận mức risk residual.
- Evidence ledger không thiếu status hoặc checksum.
- Những incident high-severity như E039 có owner và trạng thái giải quyết.
- Diagnostic metrics/source population được reconcile sau change.
- Không có dữ liệu bị chặn/held vô hạn khi rule được rollback.
- Có review cadence cho lần kiểm soát tiếp theo.

## 23. Biên bản quyết định mẫu cho một vòng rà soát

~~~yaml
review_id: synthetic-dq-portfolio-2026-12
policy_version: dq-rule-review-v1
source_population: 48_logical_events
source_snapshots: [B01_WEB, B02_POS, B03_PARTNER]
reviewed_truth:
  GOOD: 17
  BAD: 13
  UNREVIEWED: 18
active_rules: [R01, R02, R03, R04, R05, R06]
candidate_rules: [R07, R08]
measures:
  active_rule_hits: 19
  baseline_unique: 15
  all_rule_hits: 26
  expanded_unique: 22
  new_unique: 7
  reviewed_bad_incremental: 4
  reviewed_good_incremental: 1
  unreviewed_incremental: 2
  synthetic_cost_active_per_1000: 47
  synthetic_cost_all_per_1000: 142
decisions:
  R01: KEEP_CRITICAL
  R02: KEEP
  R03: MERGE_CANDIDATE_DUAL_RUN
  R04: KEEP_WITH_APPLICABILITY_REVIEW
  R05: KEEP
  R06: KEEP_AND_ADJUDICATE
  R07: SHADOW_VALIDATE
  R08: HOLD_REFERENCE_REMEDIATION_E039
deployment_approved: false
required_approvals:
  - business_owner
  - data_steward
  - platform_sre
comment: Synthetic teaching record; no production action is authorized.
~~~

YAML này nằm trong **nội dung bài học**, không phải metadata worker. Nó biểu diễn một proposal chưa được phê duyệt. Một vòng review không bật/tắt rule nào nhưng tìm được bốn verified BAD bổ sung, một confirmed FP và ba missing-key findings chưa review **vẫn là kết quả vận hành có giá trị**.

## 24. Anti-patterns đặc thù của rà soát chất lượng

| Anti-pattern | Vì sao sai | Phương án |
|---|---|---|
| Có 0 hits → DROP | Có thể là control trọng yếu hoặc không chạy | Coverage + sentinel + risk review |
| Hai rules Jaccard=1 → DROP cả hai | Mất 4 IDs R02/R03 | One-at-a-time, leave-one-out |
| Cộng all rule hits thành affected events | Đếm trùng R02/R03 | Distinct business IDs |
| Chỉ xem ordered marginal | Phụ thuộc thứ tự và ignores independent controls | Leave-one-out + risk |
| Gắn UNREVIEWED là GOOD | Thổi phồng precision | NULL/NOT_ASSESSED |
| 0 reviewed TP của R06 → low value | Cả ba hits chưa review | Target adjudication |
| R07 ledger PENDING → FAIL currency | Reference chưa authority | UNKNOWN_NOT_FINAL |
| Reference cờ FINAL → luôn đúng | E039 có confirmed FP | Reference quality checks |
| R06 nonnull → customer exists | Nonnull khác referential integrity | R08 với complete reference |
| R05 allowed USD → ledger USD | Validity khác cross-system consistency | R07 |
| Đo precision từ flagged-only labels | Không đo false negatives | Review PASS sample |
| Lấy synthetic cost làm CPU ms | Model không đo runtime | Representative benchmark |
| Chặn ngay candidate vì incremental hits>0 | False block và thiếu approvals | SHADOW + canary gates |
| SQL WHERE filters invalid/NULL rows | Mẫu số bị mất | One disposition per input |
| Dùng event ID làm metric label | High-cardinality/PII risk | Bounded labels |
| Same source ID physical replay → double hit | Đếm đôi | Revision/idempotency |
| Tắt evaluator lỗi và báo zero violations | False PASS | ERROR_EVALUATING + coverage |
| Chọn một SCD2 version tùy tiện | Có thể sai authority | 0/1/>1 cardinality statuses |
| Lấy reviewed-only recall làm population recall | Selection bias | Declare sampling scope |
| Khi rollback tự publish mọi held data | Có true violations chưa xử lý | Authorized replay/release |
| Tự chỉnh nhãn E039 từ GOOD thành BAD | Che reference defect | RCA/master fix |
| Update historical decisions không version | Mất tính tái lập | Immutable as-was-known |
| Chỉ lưu vài sample lỗi | Đếm ít hơn thực tế | Essential counters/ledger |
| Bỏ rule không thông báo consumer | Hidden downstream completeness risk | Change ownership & notification |

## 25. Bài tập thực hành A–AD có lời giải

### Bài tập A — Bao nhiêu logical events?

B01/WEB, B02/POS và B03/PARTNER, mỗi nguồn16 sự kiện.

**Lời giải:** \(16+16+16=\mathbf{48}\) logical events. Nếu Kafka replay gửi cùng một logical event nhiều lần, không tự tăng denominator nếu hợp đồng grain là event ID + revision.

### Bài tập B — Có bao nhiêu rule-evaluation outcomes?

48 events được kiểm bằng8 rules (6 ACTIVE,2 CANDIDATE).

**Lời giải:** \(48\times8=\mathbf{384}\). Nhưng nếu một evaluator có ERROR/MISSING outcome, không được coi đã kiểm đủ384 chỉ vì hàng còn lại đều PASS.

### Bài tập C — R01 không báo lỗi thì có nên bỏ không?

Trong 48 events, R01 kiểm order ID khác NULL và có0 VIOLATION.

**Lời giải:** **Không tự bỏ.** Nó có thể là critical sentinel và dữ liệu sạch do upstream constraint. Cần kiểm manifest, rejected-source records, negative tests và business risk trước khi cân nhắc.

### Bài tập D — Số hit của R02

R02 phát hiện E004,E020,E036,E047.

**Lời giải:** **4 distinct hits**, trong đó E004/E020/E036 reviewed BAD và E047 chưa review. Không gọi cả bốn là confirmed bad.

### Bài tập E — R03 có đúng là không có giá trị?

R03 bắt đúng bốn IDs R02.

**Lời giải:** **Ordered incremental=0 trong fixture**, nhưng không chứng minh toàn cục vô dụng. Có thể R03 độc lập upstream/downstream, có failure semantics khác; cần equivalence proof/dual-run và owner approval.

### Bài tập F — Jaccard của R02/R03

Có intersection4, union4.

**Lời giải:** Jaccard \(4/4=\mathbf{1}\) trên sample. Không đồng nghĩa hai controls có thể thay thế ở mọi source/time/version.

### Bài tập G — Bỏ riêng R02 mất gì?

R03 vẫn active và bắt cùng bốn records.

**Lời giải:** Leave-one-out lost unique hits của R02 là **0**. Nhưng chỉ đúng khi R03 vẫn hoạt động với cùng scope.

### Bài tập H — Bỏ riêng R03 mất gì?

R02 vẫn active, R03 cùng hit set.

**Lời giải:** Leave-one-out lost unique hits của R03 là **0**. Đây là lý do R03 trở thành MERGE_CANDIDATE, không phải lệnh DROP_NOW.

### Bài tập I — Bỏ cả R02 và R03?

Các rule còn lại không phát hiện E004,E020,E036,E047.

**Lời giải:** Mất **4 unique findings**. Nếu dùng hai leave-one-out=0 rồi xóa đồng thời, phép quản trị sai vì các giá trị biên phụ thuộc danh mục sau thay đổi.

### Bài tập J — Tổng rule-hit của baseline

R01..R06 có counts0,4,4,4,4,3.

**Lời giải:** Tổng **19 rule-hit occurrences**, nhưng chỉ **15 distinct flagged events**. Bốn hit trùng là R02/R03.

### Bài tập K — Unique baseline theo source

WEB có4; POS có4; PARTNER có7.

**Lời giải:** **15** distinct flagged events. Không suy PARTNER có nhiều lỗi thật nhất nếu review bias và source mix khác.

### Bài tập L — R04 và dữ liệu sai scale

E036 amount_text=12.345; R02/R03 báo invalid scale.

**Lời giải:** R04 trả **NOT_APPLICABLE** vì amount không thể normalize chính xác về2 decimals. Không coi nó đồng thời là một negative amount hợp lệ; validity precedence giữ nghĩa.

### Bài tập M — R05 có tìm được mismatch USD/EUR?

E009 currency USD, ledger EUR.

**Lời giải:** R05 kiểm source currency thuộc USD/EUR nên **PASS**. R07 kiểm cross-system match nên **VIOLATION**; hai controls bảo vệ invariants khác nhau.

### Bài tập N — Currency source và ledger cùng bị cấm

E008 source XYZ, ledger XYZ.

**Lời giải:** R05 **VIOLATION** vì XYZ ngoài allowed product currencies, R07 **PASS** vì cùng text tại FINAL. Pass một dimension không đồng nghĩa dữ liệu tổng thể hợp lệ.

### Bài tập O — Missing customer khác missing FK

E014 customer_id=NULL; E011 customer_id=C011 nhưng customer_in_ref=false.

**Lời giải:** E014: R06 VIOLATION, R08 NOT_APPLICABLE_MISSING_KEY. E011: R06 PASS, R08 VIOLATION. Phải giữ cả completeness và referential integrity.

### Bài tập P — Vì sao R06 chưa thể gọi vô dụng?

R06 có3 hits nhưng reviewer BAD/GOOD count đều0.

**Lời giải:** **3 UNREVIEWED**, reviewed precision là **NOT_ASSESSED**, không phải0%. Cần mở thêm review cho missing-customer cohort.

### Bài tập Q — Số review labels

Có 13 BAD,17 GOOD và18 UNREVIEWED.

**Lời giải:** Reviewed total=**30**, source total=48; review coverage=**30/48=62,5%**. Việc phần lớn BAD được phát hiện có thể do selection bias, không đại diện population.

### Bài tập R — Giá trị bổ sung R07

R07 phát E009,E025,E041; baseline chưa bắt.

**Lời giải:** **3 novel findings**; 2 reviewed BAD (E009,E025),1 UNREVIEWED (E041). Không gắn tất cả3 là confirmed true positives.

### Bài tập S — E048 source/ledger khác nhau nhưng PENDING

E048 currency USD, ledger EUR, reference_state=PENDING.

**Lời giải:** R07 **UNKNOWN_NOT_FINAL**. Không đếm E048 là confirmed VIOLATION tại cutoff hiện tại; cần authoritative snapshot và versioned re-evaluation.

### Bài tập T — Giá trị bổ sung R08

R08 phát E011,E027,E039,E045; các IDs này không nằm trong baseline+R07.

**Lời giải:** **4 novel findings**: 2 BAD,1 GOOD (E039 false positive),1 UNREVIEWED. Vì có confirmed FP nên chưa đủ điều kiện ENFORCE.

### Bài tập U — Tỷ lệ false positive của R08

Có 4 hits, trong đó 3 được review (2 BAD,1 GOOD).

**Lời giải:** **Reviewed-only FP rate=1/3≈33,33%**, không phải1/4=25% và không là population FP rate. Một hit chưa được review không được tự coi GOOD hoặc BAD.

### Bài tập V — Baseline reviewed precision

Baseline flagged có9 reviewed BAD,0 reviewed GOOD và6 UNREVIEWED.

**Lời giải:** Reviewed precision \(9/(9+0)=\mathbf{100\%}\) **trong 9 reviewed flags**. Không suy precision toàn population là100%.

### Bài tập W — Expanded reviewed precision

Expanded flagged có13 BAD,1 GOOD đã review,8 UNREVIEWED.

**Lời giải:** Reviewed precision \(13/(13+1)=\mathbf{92,86\%}\). Sự giảm so với baseline không tự khẳng định controls xấu hơn; expanded union tìm thêm BAD và đồng thời một reference FP.

### Bài tập X — Reviewed recall

Reviewed BAD tổng13; baseline bắt9, expanded bắt13.

**Lời giải:** Baseline reviewed recall=**9/13≈69,23%**, expanded reviewed recall=**13/13=100%**. Không kết luận population recall 100% vì18 events chưa review.

### Bài tập Y — Total expanded union

Baseline15; R07 thêm3; R08 thêm4.

**Lời giải:** **22 distinct flagged events**. Expanded rule hits=26 vì R02 và R03 trùng bốn events; không đánh đồng rule-hit occurrences với impacted records.

### Bài tập Z — Expanded unflagged events

Có48 source events và22 distinct flagged.

**Lời giải:** **26 events** không bị bất kỳ rule nào gắn VIOLATION. Một số trong đó có UNKNOWN/NOT_APPLICABLE, vì vậy "unflagged" **không** tự là global data quality PASS.

### Bài tập AA — Chỉ số chi phí mô phỏng

R01..R06 indexed costs2,12,18,5,4,6; R07=40, R08=55.

**Lời giải:** Baseline **47**, full proposed **142 units/1.000 events**. Nếu thực sự chứng minh R03 có thể thay, baseline=29. Đây không phải p99 latency đo được, cần benchmark.

### Bài tập AB — Vì sao E039 phải được điều tra?

E039 customer nonnull, lookup false, reference_state FINAL; reviewer GOOD.

**Lời giải:** R08 confirmed false positive có thể do reference catalog incomplete hoặc sai namespace/as-of. Không sửa reviewer GOOD thành BAD; yêu cầu reference RCA và giữ rule ở HOLD_REFERENCE_REMEDIATION.

### Bài tập AC — Không có nguồn timeliness có được chấm PASS?

Fixture có reference_state nhưng thiếu đầy đủ event/ingest/processing/finalized timestamps và SLA.

**Lời giải:** Không. Timeliness phần lớn là **NOT_ASSESSED**, cần thêm source metadata, finality manifest và latency SLO; không lấy input validity làm bằng chứng kịp thời.

### Bài tập AD — Quyết định sau review là gì?

Có R03 trùng sample, R06 chưa review, R07 thêm BAD, R08 có confirmed FP, R01 zero hits.

**Lời giải:** **Giữ R01/R02/R04/R05**, đề xuất **dual-run/merge candidate R03**, **review thêm R06**, chạy **R07 SHADOW**, giữ **R08 HOLD_REFERENCE_REMEDIATION**. Không retire/enforce ngay; cần source/reference truth, owner approvals, SLO và rollback.

## 26. Golden tests G01–G50: theo từng sự kiện và toàn danh mục

### 26.1. Ma trận 48 vector đầu vào

Mã ký hiệu của cột **R01..R08**: `P=PASS`, `V=VIOLATION`, `U=UNKNOWN_NOT_FINAL`, `N=NOT_APPLICABLE/NOT_APPLICABLE_MISSING_KEY`. Chuỗi dài **8 ký tự**, theo thứ tự từ R01 đến R08; nhãn truth độc lập ở cột khác.

| Gold ID | Event / source | Baseline flag? | Expanded flag? | Reviewed truth | R01..R08 |
|---|---|---|---|---|---|
| G01 | E001 / WEB | N | N | GOOD | `PPPPPPPP` |
| G02 | E002 / WEB | N | N | GOOD | `PPPPPPPP` |
| G03 | E003 / WEB | N | N | GOOD | `PPPPPPPP` |
| G04 | E004 / WEB | Y | Y | BAD | `PVVNPPPP` |
| G05 | E005 / WEB | N | N | GOOD | `PPPPPPPP` |
| G06 | E006 / WEB | Y | Y | BAD | `PPPVPPPP` |
| G07 | E007 / WEB | N | N | GOOD | `PPPPPPPP` |
| G08 | E008 / WEB | Y | Y | BAD | `PPPPVPPP` |
| G09 | E009 / WEB | N | Y | BAD | `PPPPPPVP` |
| G10 | E010 / WEB | N | N | GOOD | `PPPPPPPP` |
| G11 | E011 / WEB | N | Y | BAD | `PPPPPPPV` |
| G12 | E012 / WEB | N | N | UNREVIEWED | `PPPPPPUU` |
| G13 | E013 / WEB | N | N | UNREVIEWED | `PPPPPPPP` |
| G14 | E014 / WEB | Y | Y | UNREVIEWED | `PPPPPVPN` |
| G15 | E015 / WEB | N | N | UNREVIEWED | `PPPPPPPP` |
| G16 | E016 / WEB | N | N | UNREVIEWED | `PPPPPPPP` |
| G17 | E017 / POS | N | N | GOOD | `PPPPPPPP` |
| G18 | E018 / POS | N | N | GOOD | `PPPPPPPP` |
| G19 | E019 / POS | N | N | GOOD | `PPPPPPPP` |
| G20 | E020 / POS | Y | Y | BAD | `PVVNPPPP` |
| G21 | E021 / POS | N | N | GOOD | `PPPPPPPP` |
| G22 | E022 / POS | Y | Y | BAD | `PPPVPPPP` |
| G23 | E023 / POS | N | N | GOOD | `PPPPPPPP` |
| G24 | E024 / POS | Y | Y | BAD | `PPPPVPPP` |
| G25 | E025 / POS | N | Y | BAD | `PPPPPPVP` |
| G26 | E026 / POS | N | N | GOOD | `PPPPPPPP` |
| G27 | E027 / POS | N | Y | BAD | `PPPPPPPV` |
| G28 | E028 / POS | N | N | UNREVIEWED | `PPPPPPUU` |
| G29 | E029 / POS | N | N | UNREVIEWED | `PPPPPPPP` |
| G30 | E030 / POS | Y | Y | UNREVIEWED | `PPPPPVPN` |
| G31 | E031 / POS | N | N | UNREVIEWED | `PPPPPPPP` |
| G32 | E032 / POS | N | N | UNREVIEWED | `PPPPPPPP` |
| G33 | E033 / PARTNER | N | N | GOOD | `PPPPPPPP` |
| G34 | E034 / PARTNER | N | N | GOOD | `PPPPPPPP` |
| G35 | E035 / PARTNER | N | N | GOOD | `PPPPPPPP` |
| G36 | E036 / PARTNER | Y | Y | BAD | `PVVNPPPP` |
| G37 | E037 / PARTNER | N | N | GOOD | `PPPPPPPP` |
| G38 | E038 / PARTNER | Y | Y | BAD | `PPPVPPPP` |
| G39 | E039 / PARTNER | N | Y | GOOD | `PPPPPPPV` |
| G40 | E040 / PARTNER | Y | Y | BAD | `PPPPVPPP` |
| G41 | E041 / PARTNER | N | Y | UNREVIEWED | `PPPPPPVP` |
| G42 | E042 / PARTNER | Y | Y | UNREVIEWED | `PPPPPVPN` |
| G43 | E043 / PARTNER | N | N | UNREVIEWED | `PPPPPPUU` |
| G44 | E044 / PARTNER | Y | Y | UNREVIEWED | `PPPPVPPP` |
| G45 | E045 / PARTNER | N | Y | UNREVIEWED | `PPPPPPPV` |
| G46 | E046 / PARTNER | Y | Y | UNREVIEWED | `PPPVPPPP` |
| G47 | E047 / PARTNER | Y | Y | UNREVIEWED | `PVVNPPPP` |
| G48 | E048 / PARTNER | N | N | UNREVIEWED | `PPPPPPUU` |
| **G49** | Tổng 48 source events, 8 rules | **15 distinct** | **22 distinct** | **13 BAD / 17 GOOD / 18 UNREVIEWED** | **343 PASS / 26 VIOLATION / 8 UNKNOWN / 7 NOT_APPLICABLE** |
| **G50** | Phê duyệt thay đổi | Không tự DROP zero-hit R01 | Không tự ENFORCE candidate | **E039=GOOD nhưng R08 VIOLATION** | **R03 merge candidate; R07 SHADOW; R08 HOLD** |

Ma trận trên được dựng từ SQL fixture và rule contract. Trong bài thực hành, người học phải so kết quả SQL/Java với **golden độc lập**, không thay expected theo evaluator khi một assertion đỏ.

### 26.2. SQL so đủ 8 statuses cho từng event, kỳ vọng 0 rows

~~~sql
WITH expected(event_id,expected_signature) AS (
 VALUES
    ('E001', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E002', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E003', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E004', 'PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS'),
    ('E005', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E006', 'PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS'),
    ('E007', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E008', 'PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS'),
    ('E009', 'PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS'),
    ('E010', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E011', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION'),
    ('E012', 'PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL'),
    ('E013', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E014', 'PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY'),
    ('E015', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E016', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E017', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E018', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E019', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E020', 'PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS'),
    ('E021', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E022', 'PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS'),
    ('E023', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E024', 'PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS'),
    ('E025', 'PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS'),
    ('E026', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E027', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION'),
    ('E028', 'PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL'),
    ('E029', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E030', 'PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY'),
    ('E031', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E032', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E033', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E034', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E035', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E036', 'PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS'),
    ('E037', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E038', 'PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS'),
    ('E039', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION'),
    ('E040', 'PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS'),
    ('E041', 'PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS'),
    ('E042', 'PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY'),
    ('E043', 'PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL'),
    ('E044', 'PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS'),
    ('E045', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION'),
    ('E046', 'PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS'),
    ('E047', 'PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS'),
    ('E048', 'PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL')
), actual AS (
 SELECT
   event_id,
   STRING_AGG(evaluation_status,'|' ORDER BY rule_id)
     AS actual_signature
 FROM dq_review_rule_evaluation
 GROUP BY event_id
)
SELECT
  COALESCE(e.event_id,a.event_id) AS event_id,
  e.expected_signature,
  a.actual_signature
FROM expected AS e
FULL OUTER JOIN actual AS a
  ON a.event_id=e.event_id
WHERE e.expected_signature IS DISTINCT
      FROM a.actual_signature
ORDER BY event_id;
~~~

Kỳ vọng **0 rows**; FULL OUTER JOIN phát hiện cả expected event thiếu và source event ngoài tập golden, không chỉ kiểm bản ghi trùng key.

### 26.3. Golden G49: kiểm số rows, phân loại, union và reviewer

~~~sql
WITH summary AS (
 SELECT
   COUNT(*) AS outcomes,
   COUNT(*) FILTER (
     WHERE evaluation_status='PASS'
   ) AS passes,
   COUNT(*) FILTER (
     WHERE evaluation_status='VIOLATION'
   ) AS violations,
   COUNT(*) FILTER (
     WHERE evaluation_status='UNKNOWN_NOT_FINAL'
   ) AS unknowns,
   COUNT(*) FILTER (
     WHERE evaluation_status LIKE 'NOT_APPLICABLE%'
   ) AS not_applicable
 FROM dq_review_rule_evaluation
), flags AS (
 SELECT
   COUNT(*) AS events,
   COUNT(*) FILTER (WHERE baseline_flagged)
     AS baseline_unique,
   COUNT(*) FILTER (WHERE expanded_flagged)
     AS expanded_unique
 FROM dq_review_population_flags
), truth AS (
 SELECT
   COUNT(*) FILTER (WHERE truth_label='BAD')
     AS bad,
   COUNT(*) FILTER (WHERE truth_label='GOOD')
     AS good,
   COUNT(*) FILTER (WHERE truth_label='UNREVIEWED')
     AS unreviewed
 FROM dq_review_truth_joined
)
SELECT
  s.outcomes,s.passes,s.violations,
  s.unknowns,s.not_applicable,
  f.events,f.baseline_unique,f.expanded_unique,
  t.bad,t.good,t.unreviewed,
  (s.outcomes=384 AND s.passes=343
   AND s.violations=26 AND s.unknowns=8
   AND s.not_applicable=7
   AND f.events=48 AND f.baseline_unique=15
   AND f.expanded_unique=22
   AND t.bad=13 AND t.good=17 AND t.unreviewed=18
  ) AS golden_g49_pass
FROM summary AS s CROSS JOIN flags AS f CROSS JOIN truth AS t;
~~~

Kỳ vọng `golden_g49_pass=TRUE`. Đây là assertion về **tính nhất quán của fixture và implementation**, không là bằng chứng một rule có thể bị deprecate hoặc chuyển sang chặn dữ liệu thật.

### 26.4. G50: điều kiện quản trị là assertion riêng

Với nguồn đang có:
- R01 zero hits nhưng chưa chứng minh có compensating control → không tự tắt.
- R03 hoàn toàn trùng R02 trong fixture nhưng chưa có production equivalence proof → chỉ MERGE_CANDIDATE.
- R06 có3 unreviewed hits → cần nhãn, không được tính reviewer precision=0%.
- R07 có2 reviewed BAD incremental và1 unreviewed; reference PENDING4 → SHADOW_VALIDATE.
- R08 có **confirmed FP E039** → HOLD_REFERENCE_REMEDIATION; không bật block.
- Các chiều uniqueness, timeliness, aggregate accuracy và source completeness chưa có đủ evidence → ghi gap chưa đo.

Golden G50 không được giảm thành `SELECT 1=1`. Nó đòi owner, source/reference authority, review decision và runbook trước bất kỳ action router change nào.

### 26.5. Thử thêm các negative vectors

| Scenario | Expected |
|---|---|
| Order ID NULL trong raw source | R01 VIOLATION |
| E036 amount 12.345 | R02/R03 VIOLATION; R04 NOT_APPLICABLE |
| Amount 2.000 có trailing zeros | R02/R03 PASS theo exact normalization |
| Amount âm -0.01 | R04 VIOLATION |
| Customer ID NULL và reference PENDING | R06 VIOLATION; R08 NOT_APPLICABLE_MISSING_KEY |
| Customer ID nonnull, FINAL nhưng không tìm thấy | R08 VIOLATION |
| Currency XYZ/XYZ với FINAL | R05 VIOLATION; R07 PASS |
| Currency USD/EUR với PENDING | R07 UNKNOWN_NOT_FINAL |
| Same event replay identical | One logical outcome per rule/version |
| Same business ID, changed revision | Versioned evaluation, không tùy tiện overwrite |
| Reference lookup timeout | ERROR_EVALUATING, không NO_REFERENCE_FINAL |
| Reviewer labels missing | UNREVIEWED, không GOOD |
| No reviewers for R06 | Reviewed precision NOT_ASSESSED, không 0 |
| R02/R03 both disabled | Baseline mất4 findings |
| R08 E039 with reviewer GOOD | Confirmed FP, production gate STOP |
| New rule active before approvals | Unauthorized action; must reject |
| Additional source outside manifest | Coverage mismatch; review scope |
| Same source but different rule versions | Not directly comparable; freeze versions |
| Shadow evaluator writer crash | Monitoring gap, baseline must not be blocked |
| Hard rollback | Legacy rules remain active; held data reviewed |

## 27. Checklist nghiệm thu rà soát và bổ sung kiểm soát

- [ ] Source population, logical identity/revision và manifest/cutoff đã được cố định.
- [ ] Cả sáu chiều DATA_QUALITY đều có mapping control/gap rõ.
- [ ] Mọi rule có ID/version, business invariant, scope, owner và risk tier.
- [ ] Không có rule vô chủ được chuyển sang ENFORCE.
- [ ] Lifecycle ACTIVE/CANDIDATE/SHADOW/RETIRED tách action routing.
- [ ] Source/event/reference snapshots cùng thời gian và authority.
- [ ] Outcome per event×rule có đủ PASS/VIOLATION/UNKNOWN/NA/ERROR.
- [ ] Không lọc lỗi NULL/PENDING ra khỏi mẫu số expected source IDs.
- [ ] Physical retries không làm tăng unique flagged IDs.
- [ ] Dữ liệu sai lexical/scale không bị ROUND/TRIM tự động để tạo PASS.
- [ ] Rule-hit counts khác distinct flagged event counts.
- [ ] Union baseline=15 trên fixture; rule-hit occurrences baseline=19.
- [ ] Overlap R02/R03 đúng4 IDs và Jaccard1 trong fixture.
- [ ] Ordered incremental R01..R08 đúng0,4,0,4,4,3,3,4.
- [ ] Leave-one-out ACTIVE đúng0,0,0,4,4,3.
- [ ] Không bỏ cả R02/R03 khi mỗi one-at-a-time lost=0.
- [ ] Critical zero-hit R01 có negative sentinel, coverage và risk evidence.
- [ ] R06 ba missing-customer hits đều UNREVIEWED được nêu rõ.
- [ ] Reviewer labels độc lập nằm ngoài evaluator inputs.
- [ ] Reviewer truth 13 BAD,17 GOOD,18 UNREVIEWED.
- [ ] Reviewed-only ratios có denominator và selection scope.
- [ ] False positives và truth disputes được giữ evidence, không tự sửa nhãn.
- [ ] R07 bảo vệ mismatch ngoài phạm vi R05, không tự gọi PENDING là FAIL.
- [ ] R08 có confirmed FP E039, chưa được quyền block.
- [ ] Customer reference lookup có manifest FINAL, as-of, tenant và 0/1/>1 semantics.
- [ ] Source/ledger currency so với cùng business ID/revision và unit.
- [ ] Các gaps uniqueness, timeliness, source completeness và aggregate accuracy được đánh NOT_ASSESSED khi thiếu input.
- [ ] Tất cả "cost units" được ghi giả lập, không là benchmark latency.
- [ ] Benchmark thực ghi p95/p99/CPU/GC/DB lookup và các failure modes.
- [ ] Không dùng raw PII/customer ID/event ID làm metric labels.
- [ ] Sample reviewer có phân tầng source/cohort và có cả candidate PASS.
- [ ] Monitoring có source/evaluation coverage, queue depth, error ledger write failures.
- [ ] SHADOW không làm thay đổi action của legacy gates.
- [ ] Canary actual exposure được đo, không suy từ hash bucket target.
- [ ] Config, rule, source, reference và review truth đều được version hóa.
- [ ] Mọi đề xuất deprecation có compensating control/rollback.
- [ ] Production approval có business owner, steward và platform owner.
- [ ] Rollback không tự publish các bản bị chặn nhầm khi chưa review.
- [ ] SQL và Java dùng cùng 48 events, cùng 30 reviewer labels, cùng8 statuses.
- [ ] Golden G01–G50 và 30 bài tập A–AD có cùng phép tính.
- [ ] Content QA STEP 6 và runtime SQL/Java test thuộc vòng riêng; không tuyên bố đã chạy chỉ từ tài liệu.
- [ ] Quyết định đã được lưu với run ID, snapshots, owner, signed-off state và next review date.

## 28. Tổng kết

1. **Rà soát rule không đồng nghĩa giảm số rule bằng mọi giá.** Giá trị đến từ việc ngăn rủi ro thật, độ bao phủ đáng tin, khả năng giải thích, chi phí hợp lý và ownership.
2. **Zero hits không chứng minh vô dụng.** R01 có0 hits trên fixture nhưng vẫn có thể là critical sentinel; cần source coverage, upstream negative tests và risk review.
3. **Tần suất cảnh báo khác số sự kiện lỗi duy nhất.** Sáu ACTIVE rules phát19 rule-hit occurrences trên15 distinct events, vì R02/R03 bắt cùng bốn IDs.
4. **Một rule có giá trị biên phụ thuộc tập controls.** R02/R03 đều lost=0 khi bỏ riêng, nhưng bỏ cả hai làm mất4 events; phải thay đổi từng bước có version và rollback.
5. **Ground truth phải độc lập và không đầy đủ là trạng thái có nghĩa.** Trong48 events, chỉ30 được review (13 BAD,17 GOOD),18 chưa review. Tỷ lệ reviewed không được suy ngay cho full population.
6. **Expanded union tìm thêm nhưng cũng tăng rủi ro cảnh báo sai.** R07/R08 thêm7 distinct findings: 4 reviewed BAD,1 reviewed GOOD E039,2 unreviewed. Phải xử lý false positive và chưa đánh giá trước enforcement.
7. **Kiểm giá trị đơn không thay kiểm quan hệ.** R05 allowed currency không phát hiện source USD/ledger EUR; R06 nonnull customer không chứng minh tồn tại trong master.
8. **Reference finality và accuracy là phần của control.** E048 PENDING không thành confirmed VIOLATION; E039 cho thấy catalog được ghi FINAL vẫn có thể chưa complete.
9. **SQL/Java dùng để đo, governance dùng để quyết định.** Bộ fixture cho384 outcomes và đủ 50 golden tests, nhưng không thay business approval, reference incident remediation và production SLO.
10. **Cải tiến DATA_QUALITY cần xem đủ sáu chiều:** đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời. Một danh mục hữu ích biết **giữ gì, gộp gì, bổ sung gì và những gì hiện chưa thể kết luận**.











