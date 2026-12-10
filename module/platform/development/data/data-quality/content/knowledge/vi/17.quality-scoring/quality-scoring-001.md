# Xây dựng bảng điểm theo chiều chất lượng và nhu cầu sử dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **bảng điểm chất lượng dữ liệu (data quality scorecard)** khác với một điểm số tổng hợp duy nhất như thế nào.
2. Thiết kế các chỉ số có **numerator, denominator, grain, cohort, thời điểm chốt, nguồn bằng chứng, trạng thái PASS/FAIL/UNKNOWN** cho sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của module **DATA_QUALITY**.
3. Chọn **Critical Data Elements (CDE)**, tập dữ liệu và quy tắc khác nhau theo **mục đích sử dụng**; phân biệt quy tắc chặn (hard gate) với mục tiêu tham chiếu và trọng số.
4. Tính điểm theo chiều, điểm tổng hợp có trọng số và **độ bao phủ bằng chứng**, không biến dữ liệu chưa đánh giá thành điểm 100%.
5. Giải thích vì sao score 90/100 vẫn có thể **không đủ điều kiện công bố**, đặc biệt khi tồn tại lỗi khóa, đối soát tài chính hoặc thiếu bản ghi kỳ vọng.
6. Thực hành **PostgreSQL** tạo raw, manifest, kiểm tra định dạng, tính từng chiều, áp trọng số theo hai use case và đánh giá điều kiện chặn.
7. Hiện thực các phép tính chính bằng **Java 17**, giữ mã định danh dưới dạng chuỗi, tiền VND nguyên chính xác và trả về trạng thái không thể chấm nếu thiếu bằng chứng.
8. Xây bảng điểm theo nguồn, sản phẩm dữ liệu, thời gian, nhóm đối tượng; theo dõi xu hướng, SLO, error budget, nguyên nhân và kế hoạch cải thiện.
9. Kiểm thử những lỗi thường gặp: **đếm nhầm mẫu số, trùng delivery, survivorship bias, số liệu UNKNOWN, điểm trung bình che lỗi nghiêm trọng, so sánh hai phiên bản quy tắc khác nhau**.

## 1. Vì sao cần bảng điểm chất lượng dữ liệu?

Một pipeline có thể vượt qua kiểm tra schema, nhưng dữ liệu vẫn có vấn đề nghiêm trọng:

- Có 10 đơn hàng theo manifest nguồn, chỉ 9 đơn xuất hiện.
- Một đơn được gửi hai lần, có nguy cơ tính doanh thu hai lần.
- Một giá trị tiền sai định dạng.
- Số tiền khớp chứng từ nhưng trạng thái nghiệp vụ mâu thuẫn.
- Một đơn đến quá hạn theo hợp đồng.
- Một số tiền đúng định dạng nhưng **khác số tiền được hệ thống có thẩm quyền xác minh**.

Đếm tổng số lỗi không đủ để quyết định một báo cáo có sử dụng được hay không. Nếu 1.000 bản ghi có một lỗi mã thuế pháp lý trọng yếu, tỷ lệ “99,9% đạt” vẫn có thể **không đủ an toàn** cho công bố tài chính. Ngược lại, một field tùy chọn hiển thị thiếu có thể ít ảnh hưởng đến báo cáo tổng hợp lưu lượng.

**Scorecard** kết hợp các chỉ số **riêng theo chiều, đối tượng, thời điểm và mục đích dùng**, giúp trả lời:

1. Dữ liệu đã được kiểm tra **ở phạm vi nào**?
2. Từng chiều đang đạt bao nhiêu, **tính trên mẫu số nào**?
3. Có bao nhiêu bản ghi/quy tắc **không thể đánh giá**?
4. Chiều nào là **điều kiện bắt buộc** đối với consumer này?
5. Điểm tổng hợp có đủ tin cậy để **cho phép dùng, dùng có cảnh báo hay chặn**?
6. Lỗi nào cần hành động, ai chịu trách nhiệm và khi nào phải khắc phục?

> **Điểm số là bản tóm tắt có điều kiện, không phải chứng nhận dữ liệu đúng.** Không nên sử dụng một con số xanh để che các ngoại lệ trọng yếu, thiếu bằng chứng hoặc dữ liệu nguồn chưa đến.

### 1.1. Scorecard không đồng nghĩa leaderboard

Một bảng xếp hạng đơn giản có thể hiện `Dataset A = 92`, `Dataset B = 89` nhưng không cho biết:

- A được kiểm tra sáu chiều; B chỉ có hai chiều.
- A nhận dữ liệu từ manifest đầy đủ; B chỉ đo trên những hàng đã tới.
- A dùng ngưỡng mới; B dùng rule version cũ.
- A có ít bản ghi nhưng score cao; B có hàng triệu bản ghi.
- A thuộc dữ liệu pháp lý; B là dashboard thử nghiệm.
- A có lỗi chưa được chủ nguồn xác minh; B đã được đối soát toàn bộ.

Chỉ so điểm khi **định nghĩa, tập đủ điều kiện, kỳ, phiên bản, coverage và use case tương thích**. Nếu không, đây là hai điểm mô tả những mục tiêu khác nhau.

## 2. Các lớp quyết định trong một bảng điểm đáng tin

Một bảng điểm nên có tối thiểu bốn lớp:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Rule results** | Quy tắc nào PASS, FAIL, UNKNOWN trên đối tượng nào? | `amount_parse_valid` FAIL ở delivery D05 |
| **Dimension indicators** | Tỷ lệ theo từng chiều và mẫu số là gì? | Completeness = 9/10 expected orders |
| **Use-case policy** | Mục tiêu, trọng số và hard gate ra sao? | Settlement phải không có duplicate key |
| **Publication decision** | Có được sử dụng không, với hạn chế nào? | `BLOCKED` cho báo cáo đối soát; `PASS_WITH_WARNINGS` cho sandbox |

Không được coi bốn lớp là một trường duy nhất `score=87.88`. Có thể lưu điểm để theo dõi xu hướng, nhưng **quyết định sử dụng** còn phụ thuộc điều kiện chặn, coverage và ngữ cảnh.

~~~mermaid
flowchart LR
    A["Raw + manifest + authoritative sources"] --> B["Profiling & rule evaluations"]
    B --> C["PASS / FAIL / UNKNOWN & provenance"]
    C --> D["Chỉ số theo 6 chiều"]
    D --> E["Use-case policy: CDE / trọng số / SLO"]
    E --> F{"Hard gates và evidence coverage"}
    F -->|Đạt| G["Publish / publish có cảnh báo"]
    F -->|Không đạt| H["BLOCK / HOLD / REVIEW"]
    G --> I["Dashboard + trend + audit"]
    H --> I
~~~

### 2.1. Tách score ở cấp hàng và cấp tập dữ liệu

Một bản ghi có thể có 4/5 rule PASS, nhưng **4/5** không nói trực tiếp tỷ lệ đầy đủ của toàn dataset. Chất lượng có nhiều grain:

- **Cell/field:** `customer_id` có giá trị được xác minh?
- **Row/delivery:** `amount_raw` có đúng định dạng?
- **Business entity:** đơn O03 có đúng **một** phiên bản được chấp nhận?
- **Expected ID/window:** đơn O10 đã đến chưa?
- **Dataset/snapshot:** tỷ lệ và phân bố các rule theo kỳ.
- **Consumer/use case:** tập dữ liệu có đáp ứng nhu cầu đối soát hoặc khám phá không?

Một phép tính `COUNT(*) FILTER (WHERE passed) / COUNT(*)` trên **deliveries** không nhất thiết trả lời câu hỏi trên **expected business orders**. Scorecard phải công bố grain của từng metric.

## 3. Sáu chiều chất lượng và cách đo

### 3.1. Đầy đủ — completeness

**Câu hỏi:** tất cả đơn hàng hoặc trường **đáng lẽ phải có** đã được nhận/cung cấp chưa?

Với manifest ID kỳ vọng:

\[
C=\frac{\#\{\text{expected ID được nhận ít nhất một lần}\}}
{\#\{\text{expected ID}\}}.
\]

Khác với tỷ lệ non-NULL của một field:

\[
C_{\mathrm{field}}=
\frac{\#\{\text{record đủ điều kiện có giá trị required}\}}
{\#\{\text{record đủ điều kiện phải có field}\}}.
\]

Hai metric này khác nhau. Một đơn không được giao **không xuất hiện thành hàng có NULL**; cần source manifest, nguồn snapshot hoặc danh sách khóa kỳ vọng.

**Rủi ro:** chỉ đếm trên những đơn đã nhận rồi báo completeness=100%, bỏ qua O10 mất hoàn toàn.

### 3.2. Hợp lệ — validity

**Câu hỏi:** dữ liệu đúng kiểu, ngữ pháp, miền, format, enum và quy tắc bắt buộc không?

Một metric trên deliveries:

\[
V=\frac{\#\{\text{delivery có payload hợp lệ}\}}
{\#\{\text{delivery được kiểm tra}\}}.
\]

Ví dụ `amount_raw="oops"` không thể chuyển thành số tiền VND nguyên theo contract. Nhưng `amount_raw="999000"` hợp lệ về định dạng **không chứng minh số tiền chính xác**.

Mỗi phép check phải khai báo: nguồn, phiên bản schema, điều kiện áp dụng, cú pháp numeric, đơn vị, timezone và cách phân loại thiếu.

### 3.3. Chính xác — accuracy

**Câu hỏi:** giá trị có phù hợp bằng chứng độc lập từ **source of truth** không?

\[
A=
\frac{\#\{\text{bản ghi đối chiếu khớp}\}}
{\#\{\text{bản ghi thực sự có thể đối chiếu}\}}.
\]

Accuracy **không thể biết** chỉ từ schema hoặc so sánh với trung bình. Cần chứng từ/hệ thống có thẩm quyền, version, thời điểm hiệu lực và identity mapping đúng. Nếu chưa có nguồn đối chiếu, metric phải **UNKNOWN/NOT_EVALUATED**, không tự 100%.

**Rủi ro:** accuracy=100% khi chỉ 1/1 bản ghi được kiểm chứng, còn 999 bản ghi không có bằng chứng. Phải công bố thêm **comparison coverage**.

### 3.4. Nhất quán — consistency

**Câu hỏi:** các trường/bảng/hệ thống có tuân theo quan hệ nghiệp vụ thống nhất không?

Ví dụ:

- `status=SETTLED` phải có amount dương.
- `status=CANCELLED` thì amount được báo trong trường `settled_amount` phải bằng 0, theo hợp đồng của ví dụ.
- `net_amount=gross_amount-discount_amount` nếu không có thành phần thuế/phí khác.
- `currency` của các dòng item khớp order header khi hợp đồng yêu cầu.

\[
K=\frac{\#\{\text{đối tượng đủ điều kiện thỏa quan hệ}\}}
{\#\{\text{đối tượng đủ điều kiện có thể đánh giá}\}}.
\]

Nếu `amount_raw` không parse được, rule amount-vs-status có thể là **UNKNOWN**, khác với FAIL. **Không chuyển parse failed thành consistency PASS**.

### 3.5. Duy nhất — uniqueness

**Câu hỏi:** có nhiều delivery cho cùng một business key không?

Có nhiều mẫu số hợp lệ nhưng **không thay thế cho nhau**:

\[
U_{\mathrm{keys}}=
\frac{\#\{\text{business keys có đúng 1 delivery}\}}
{\#\{\text{business keys quan sát được}\}}.
\]

\[
U_{\mathrm{deliveries}}=
\frac{\#\{\text{delivery thuộc nhóm key duy nhất}\}}
{\#\{\text{deliveries}\}}.
\]

Ví dụ 9 business keys được quan sát; một key có hai delivery, tám key còn lại có một delivery → `U_keys=8/9` nhưng `U_deliveries=8/10`. Phải chọn và đặt tên metric rõ.

Không tự `SELECT DISTINCT` để che retry hoặc payload xung đột. Cần phân loại **identical replay** vs **conflicting duplicate** và điều kiện publish idempotent.

### 3.6. Kịp thời — timeliness

**Câu hỏi:** đối tượng kỳ vọng có **được cung cấp trước deadline** không?

Với manifest chốt và mỗi ID có deadline:

\[
T=\frac{\#\{\text{expected ID đến đúng hạn}\}}
{\#\{\text{expected ID đến hạn trong cohort}\}}.
\]

Một ID **chưa đến** sau deadline phải được tính **không đúng hạn**, không bị loại khỏi mẫu số. Một ID đã đến nhưng sai định dạng vẫn có thể **đúng hạn về delivery**; đó là hai chiều riêng. Nếu SLO yêu cầu **usable & on-time**, cần một metric giao riêng tính cả hợp lệ và đúng hạn.

**Cảnh báo:** dữ liệu future chưa đủ tuổi không được tính trễ; phải xác định `deadline_at`, `evaluation_cutoff` và trạng thái `PENDING`.

### 3.7. Referential integrity và anomaly là chỉ số hỗ trợ

Ngoài sáu chiều cốt lõi, một sản phẩm dữ liệu thường đo:

- Tỷ lệ khóa ngoại có parent hợp lệ.
- Tỷ lệ nhận biết được nguồn và lineage.
- Tỷ lệ bản ghi sửa được sau quarantine.
- Số anomaly cảnh báo, drift phân phối, tuổi ngoại lệ.
- Freshness và cuối đường pipeline.
- Tỷ lệ schema contract breaking changes.

Không gộp tùy tiện mọi metric thành một dimension chỉ để đạt điểm. Có thể gắn **referential integrity** vào consistency/validity theo chính sách, hoặc tạo **operational health panel** riêng, nhưng phải ghi rõ phân loại để tránh đếm hai lần.

## 4. Chọn tập dùng và CDE theo nhu cầu sử dụng

### 4.1. Một nguồn dữ liệu, nhiều nhu cầu khác nhau

Giả sử cùng một tập đơn hàng phục vụ:

| Nhu cầu | Quyết định dùng dữ liệu | CDE/ưu tiên |
|---|---|---|
| **FINANCE_SETTLEMENT** | Chốt số tiền phải đối soát và công bố | Order ID, số tiền, trạng thái, uniqueness, bằng chứng đối chiếu |
| **EXPLORATORY_MONITORING** | Xem thử chất lượng và xu hướng dòng dữ liệu trong môi trường phân tích nội bộ | Coverage, tỷ lệ đến đúng hạn, lỗi format, nhãn cảnh báo |
| **CUSTOMER_SUPPORT** | Tra cứu trạng thái cụ thể cho khách hàng | Correct identity, status, freshness, quyền truy cập |
| **RISK_OR_COMPLIANCE** | Ra quyết định có hệ quả pháp lý | Hard gates, lineage, chứng từ, trạng thái phê duyệt |

Đặc biệt, **EXPLORATORY_MONITORING không phải đầu ra có thẩm quyền để quyết toán hoặc tự động tác động đến khách hàng**. Một kết quả phù hợp để phân tích lỗi có thể hoàn toàn không đủ tiêu chuẩn cho FINANCE_SETTLEMENT.

### 4.2. Không chỉ đổi trọng số; phải xem lại quy tắc

Trong thực tế, hai use case có thể cần **tập field và tập expected IDs khác nhau**. Ví dụ marketing channel có thể yêu cầu `channel_code`, còn financial settlement bắt buộc `settled_amount` và khóa tham chiếu.

Quy trình:

1. Liệt kê quyết định hoặc tác vụ của consumer.
2. Xác định tập dữ liệu, grain, nguồn và kỳ.
3. Đánh dấu CDE có tác động lớn khi sai.
4. Định nghĩa rule, evidence source và mẫu số cho từng CDE.
5. Thiết lập **hard gate**, minimum coverage, ngưỡng và SLA.
6. Chỉ sau đó mới chọn trọng số có giải thích.
7. Lưu policy version và người phê duyệt.
8. Kiểm thử kịch bản ngưỡng và failure modes.

Ví dụ dưới dùng **cùng sáu metric** để dễ thấy ảnh hưởng trọng số; khi triển khai, điều chỉnh cả **rule scope và eligibility** theo use case.

### 4.3. Không nhầm mức quan trọng và trọng số

Một field bắt buộc có thể có **trọng số nhỏ** trong công thức trung bình nhưng vẫn là **hard gate**: thiếu một ID khách hàng trọng yếu có thể chặn công bố. Trọng số phản ánh độ quan trọng khi xếp hạng cải thiện, không thay quyền chặn.

## 5. Thiết kế một metric đúng trước khi nghĩ đến điểm tổng

### 5.1. Metric contract tối thiểu

~~~yaml
metric_id: DQ-COMPLETENESS-ORDER-001
metric_version: v1
dimension: COMPLETENESS
population: expected_orders_due_by_cutoff
grain: business_order_id
source_system: ORDER_PORTAL
period: 2026-12-09
numerator: expected_order_ids_with_at_least_one_delivery
denominator: all_expected_order_ids_matured_by_cutoff
unknown_policy: no_manifest_means_UNSCORABLE
source_of_truth: versioned_order_manifest
cutoff: 2026-12-09T11:00:00Z
target: 99.5_percent
owner: Data Product Owner
~~~

Với mọi metric, cần khai báo đủ:

- **Tên/định nghĩa:** đang đo điều gì, thuộc chiều nào.
- **Population:** tập kỳ vọng hoặc tập đủ điều kiện.
- **Grain:** field, raw delivery, logical key, quan hệ hay cửa sổ.
- **Numerator/denominator:** đếm cụ thể PASS/eligible.
- **Evaluation timing:** batch/version/cutoff và quy tắc finality.
- **Evidence:** dữ liệu nào đủ để khẳng định PASS/FAIL.
- **UNKNOWN/NOT_APPLICABLE:** điều kiện không thể đánh giá và cách báo.
- **Rule/version/owner:** ai chịu trách nhiệm thay đổi và điều tra.
- **Threshold/gate/alert:** tác động tới publish.
- **Lineage:** raw IDs, nguồn đối chiếu, SQL/model version.

### 5.2. Logic ba trạng thái cho rule

Không chỉ lưu một boolean `is_valid`:

| Trạng thái | Ý nghĩa | Cách tính |
|---|---|---|
| **PASS** | Đã đánh giá và đạt | Vào numerator và denominator |
| **FAIL** | Đã đánh giá và không đạt | Vào denominator, không vào numerator |
| **UNKNOWN** | Chưa đủ chứng cứ hoặc quy tắc chưa đánh giá được | Phân nhóm riêng, không tự PASS |
| **NOT_APPLICABLE** | Quy tắc thật sự không áp dụng theo contract | Loại khỏi mẫu số **có lý do** |
| **PENDING** | Chưa đủ tuổi/đang chờ nguồn và có deadline | Báo riêng, không coi final |
| **ERROR_EVALUATING** | Bản thân rule/pipeline thất bại | Không coi dữ liệu đã đạt |

Tỷ lệ:

\[
r_d=\frac{\text{PASS}_d}{\text{PASS}_d+\text{FAIL}_d}
\]

chỉ mô tả **tập đã đánh giá**. Nên công bố thêm:

\[
\operatorname{EvidenceCoverage}_d=
\frac{\text{PASS}_d+\text{FAIL}_d}
{\text{expected applicable objects}_d}
\]

khi có universe expected. Không so sánh `r=100%` giữa cohort coverage 10% và cohort coverage 100% như thể cùng tin cậy.

**Khi denominator=0**, metric là **NO_EVALUABLE_DATA**; không quy ước 0% hay 100% nếu không có chính sách rõ. Không dùng `COALESCE(PASS/NULLIF(total,0),1)` để biến thiếu dữ liệu thành hoàn hảo.

### 5.3. Denominator có thể khác giữa các chiều

| Dimension | Ví dụ mẫu số hợp lý | Grain |
|---|---|---|
| Completeness | Manifest expected IDs | Logical order |
| Validity | Deliveries đã nhận và kiểm tra | Raw delivery |
| Accuracy | Unambiguous records có authoritative amount | Comparable logical order |
| Consistency | Payloads hợp lệ đủ để áp rule chéo | Evaluated delivery |
| Uniqueness | Distinct observed business keys | Logical key |
| Timeliness | Expected IDs đã đến deadline | Logical order |

Điểm theo chiều **không phải cùng một tỷ lệ trên cùng một tập 10 hàng**. Đây là điều bình thường nếu hợp đồng minh bạch; nguy hiểm là cộng các numerator/denominator thô của sáu chiều rồi tuyên bố “x% hàng đúng”.

## 6. Cách tổng hợp điểm theo dimension và use case

### 6.1. Điểm theo chiều

Với dimension \(d\):

\[
S_d=100\times\frac{N_{pass,d}}{N_{evaluated,d}},
\]

khi \(N_{evaluated,d}>0\). Nếu thiếu evidence, `S_d` là **UNKNOWN**, không phải 100.

Nếu dimension gồm nhiều rule, phải quyết định trước:

- **All-rules-pass:** một đối tượng đạt dimension khi tất cả rule bắt buộc đạt.
- **Rule-average:** trung bình nhiều rule nhưng có thể che lỗi nghiêm trọng.
- **CDE-weighted:** chỉ dùng khi có chính sách phân bổ trọng số và chống đếm hai lần.
- **Gate-first:** rule critical fail thì chặn bất kể trung bình.

Không nên trộn số lần vi phạm rule với số bản ghi: một bản ghi có năm lỗi sẽ tạo năm rule failures nhưng vẫn chỉ là **một record** ở grain record.

### 6.2. Điểm tổng có trọng số

Với use case \(u\), sáu dimension có trọng số \(w_{u,d}\ge0\), tổng bằng 1:

\[
S_u=\sum_{d\in D}w_{u,d}\times S_d,
\qquad \sum_{d\in D}w_{u,d}=1.
\]

Công thức chỉ tính khi:

1. Có đủ sáu dimension mà policy yêu cầu.
2. Không có dimension bắt buộc ở trạng thái **UNKNOWN**.
3. Tổng trọng số được xác minh bằng 1.
4. Các metric đến từ cùng snapshot/version/cutoff đã nêu.
5. Có khả năng đối chiếu dữ liệu gốc và mức evidence coverage tối thiểu.

**Không được** để hàm `SUM` bỏ qua một dimension NULL rồi tự chuẩn hóa thành điểm đẹp mà không thông báo. Nếu cho phép bỏ một dimension không áp dụng, cần policy đặc biệt và version rõ.

### 6.3. Điểm và trạng thái quyết định tách biệt

Một decision engine có thể trả:

~~~text
use_case = FINANCE_SETTLEMENT
weighted_score = 87.88
hard_gate_status = FAIL
decision = BLOCKED
reason = accuracy_mismatch, duplicate_key, manifest_gap

use_case = EXPLORATORY_MONITORING
weighted_score = 85.35
hard_gate_status = PASS_FOR_NON_AUTHORITATIVE_USE
decision = PASS_WITH_WARNINGS
warning = incomplete, duplicate, inaccurate_amount
~~~

**Chỉ số đạt threshold chưa phải chứng nhận**. Một số policy bắt buộc owner review và evidence coverage bất kể score.

### 6.4. Chấm điểm không phải phép cộng dữ liệu không tương thích

Không cộng P95 latency (ms) với 90% completeness rồi chia hai. Chỉ số định lượng phải được chuyển sang **thang điểm/utility rõ ràng** và gắn hướng tốt/xấu trước khi tổng hợp. Trong bài, sáu dimension đều là **tỷ lệ PASS dạng 0–100** để tránh lỗi đơn vị.

## 7. Bộ dữ liệu thực hành: 10 đơn kỳ vọng, 10 deliveries

Giả sử sản phẩm dữ liệu `ORDER_PORTAL` phát các thông điệp tổng kết trạng thái đơn vào ngày **09/12/2026**. Nguồn có manifest final gồm **10 business order IDs**; mỗi đơn phải được giao trước **10:15 UTC**.

Dữ liệu là giả lập học thuật. Mục tiêu là thấy một bản ghi có thể đúng một dimension nhưng sai dimension khác.

### 7.1. Manifest và nguồn đối chiếu

| Order ID | Số tiền tham chiếu (VND) | Deadline UTC |
|---|---:|---|
| O01 | 100.000 | 10:15 |
| O02 | 250.000 | 10:15 |
| O03 | 300.000 | 10:15 |
| O04 | 400.000 | 10:15 |
| O05 | 100.000 | 10:15 |
| O06 | 600.000 | 10:15 |
| O07 | 700.000 | 10:15 |
| O08 | 800.000 | 10:15 |
| O09 | 900.000 | 10:15 |
| O10 | 1.000.000 | 10:15 |

Các giá trị tham chiếu giả định đã được hệ thống authoritative xác nhận. **Đối chiếu số tiền** không chứng minh **trạng thái đơn** đúng; đó là hai rule riêng.

### 7.2. Deliveries nhận được

| Delivery | Order ID | amount_raw | status | delivered_at UTC | Ghi chú |
|---|---|---|---|---|---|
| D01 | O01 | `100000` | SETTLED | 10:01 | Hợp lệ |
| D02 | O02 | `250000` | SETTLED | 10:02 | Hợp lệ |
| D03 | O03 | `300000` | SETTLED | 10:03 | Lần gửi đầu |
| D04 | O03 | `300000` | SETTLED | 10:04 | **Delivery trùng** |
| D05 | O04 | `oops` | SETTLED | 10:05 | **Sai định dạng tiền** |
| D06 | O05 | `100000` | CANCELLED | 10:06 | **Mâu thuẫn status–amount** |
| D07 | O06 | `999000` | SETTLED | 10:07 | **Khác số tiền tham chiếu** |
| D08 | O07 | `700000` | SETTLED | 10:08 | Hợp lệ |
| D09 | O08 | `800000` | SETTLED | 10:09 | Hợp lệ |
| D10 | O09 | `900000` | SETTLED | 10:21 | **Đến muộn** |
| — | O10 | Không có delivery | — | — | **Thiếu business order** |

Như vậy có:

- **10 expected business IDs** (O01–O10).
- **10 physical deliveries** (D01–D10).
- **9 distinct IDs** thực sự nhận được (O01–O09).
- **1 missing ID** (O10).
- **1 duplicated logical key** (O03 có hai deliveries).
- **1 invalid format** (D05).
- **1 inconsistent status** (D06).
- **1 accuracy mismatch** trên tập đối chiếu hợp lệ (O06).
- **1 late ID** (O09) và **1 overdue missing ID** (O10).

Deadline dùng chung 10:15; thời điểm chấm điểm là **11:00 UTC** cùng ngày, nghĩa là tất cả 10 đơn đã đủ tuổi để tính timeliness. Trong production phải ghi source manifest ID, timezone, policy version và quy tắc allowed lateness.

### 7.3. Tại sao không gộp mọi vấn đề làm một tổng lỗi?

- O03 gửi trùng **nhưng hai payload đều đúng format**.
- O04 có thông điệp đến đúng hạn nhưng **amount sai định dạng**.
- O05 có số tiền khớp tham chiếu nhưng **status CANCELLED + settled_amount dương** mâu thuẫn theo contract.
- O06 có status/format hợp lệ nhưng **số tiền không khớp reference**.
- O09 đúng định dạng, khớp số tiền, nhưng **đến muộn**.
- O10 không có payload, nên không thể chấm format/status của một hàng vốn không tồn tại.

Nếu nói “có sáu lỗi trên mười hàng, score 40%”, đó là phép tính **không có grain, không có policy và có nguy cơ đếm chồng**.

## 8. Tính tay sáu chiều: đúng numerator và denominator

### 8.1. Completeness — 9/10

Có O01–O09, thiếu O10:

\[
C=\frac{9}{10}\times100=\mathbf{90\%}.
\]

Một delivery trùng O03 không làm tăng completeness: đã có O03 rồi, nhận O03 lần nữa không biến 9 ID thành 10 ID.

### 8.2. Validity — 9/10 trên physical deliveries

Có 10 deliveries, D05 có `amount_raw="oops"` sai format. Tất cả status trong enum hợp lệ:

\[
V=\frac{9}{10}\times100=\mathbf{90\%}.
\]

Hai deliveries của O03 đều được đếm vì **grain validity ở ví dụ là physical delivery**, không phải distinct key. Đây là một lựa chọn cố ý và phải hiển thị; nếu muốn validity ở cấp logical order, cần xác định xử lý duplicate trước.

### 8.3. Accuracy — 6/7 trên unambiguous comparable IDs

Để đối chiếu số tiền, chỉ dùng business IDs:

1. Có **đúng một** physical delivery cho ID đó.
2. Amount parse hợp lệ.
3. Có reference đã xác minh.

O03 bị loại khỏi **tập đối chiếu số tiền đơn nhất** vì delivery trùng; O04 bị loại vì format không hợp lệ; O10 không có dữ liệu. Còn bảy đơn: **O01, O02, O05, O06, O07, O08, O09**.

Sáu đơn khớp amount reference, riêng O06 khác:

\[
A=\frac{6}{7}\times100\approx\mathbf{85{,}71\%}.
\]

**Evidence coverage cho accuracy** trên 10 expected IDs là:

\[
Coverage_A=\frac{7}{10}\times100=\mathbf{70\%}.
\]

Không được viết “accuracy 85,71% trên tất cả đơn” mà không nói chỉ 7/10 có thể đối chiếu theo chính sách. Một metric `accuracy_pass_rate` và một metric `accuracy_evidence_coverage` giải đáp **hai câu hỏi khác nhau**.

### 8.4. Consistency — 8/9 trên deliveries có format hợp lệ

Hợp đồng minh họa của thuộc tính `settled_amount_vnd`:

- `SETTLED`: amount **lớn hơn 0**.
- `CANCELLED`: amount **bằng 0**.

D05 không parse được amount → rule cross-field là **UNKNOWN**, không phải PASS/FAIL. Có 9 deliveries với format hợp lệ. D06 status CANCELLED nhưng amount dương → FAIL; tám delivery khác PASS:

\[
K=\frac{8}{9}\times100\approx\mathbf{88{,}89\%}.
\]

O03 được đánh giá hai lần ở **delivery-grain consistency**, do đó cần ghi rõ hiện tượng duplicate; một bản scorecard logical-order có thể chọn mẫu số khác.

### 8.5. Uniqueness — 8/9 observed keys

Trong 9 business keys quan sát được, O03 có hai deliveries; 8 keys còn lại có đúng một:

\[
U=\frac{8}{9}\times100\approx\mathbf{88{,}89\%}.
\]

Nếu đo “physical deliveries thuộc key có một delivery”, sẽ là **8/10 = 80%**. Hai con số có **định nghĩa khác nhau**, không chọn con số cao hơn cho đẹp.

### 8.6. Timeliness — 8/10 expected IDs

Tại cutoff 11:00:

- O01–O08: có ít nhất một delivery đúng hạn.
- O09: first delivery lúc 10:21, sau deadline 10:15.
- O10: không có delivery dù đã quá deadline.

\[
T=\frac{8}{10}\times100=\mathbf{80\%}.
\]

Ở đây chỉ đo **first delivery arrival**, chưa yêu cầu payload đã được xác minh. Nếu nhu cầu là **công bố dữ liệu sử dụng được đúng hạn**, phải xây thêm một rule giao của **validity, accuracy, uniqueness và timeliness**, thay vì gọi 80% là usable-on-time.

### 8.7. Tập hợp bảng điểm theo dimension

| Chiều | PASS / evaluated | Điểm | Cần đọc cùng |
|---|---:|---:|---|
| COMPLETENESS | 9 / 10 expected IDs | **90,00** | Missing ID O10 |
| VALIDITY | 9 / 10 deliveries | **90,00** | D05 format fail |
| ACCURACY | 6 / 7 comparable IDs | **85,71** | Coverage 7/10; O06 mismatch |
| CONSISTENCY | 8 / 9 evaluable deliveries | **88,89** | D05 UNKNOWN; D06 fail |
| UNIQUENESS | 8 / 9 observed keys | **88,89** | O03 duplicated |
| TIMELINESS | 8 / 10 due expected IDs | **80,00** | O09 late, O10 overdue missing |

**Cảnh báo:** bảng này gồm nhiều grain và mẫu số, không phải một câu “86,9% bản ghi chính xác”. Mục đích của tổng hợp là **ưu tiên và quyết định theo policy**, không thay thế bằng chứng chi tiết.

## 9. Hai nhu cầu sử dụng và cách chọn trọng số

### 9.1. Trọng số minh họa

| Chiều | FINANCE_SETTLEMENT | EXPLORATORY_MONITORING |
|---|---:|---:|
| COMPLETENESS | 20% | 20% |
| VALIDITY | 15% | 10% |
| ACCURACY | 30% | 10% |
| CONSISTENCY | 15% | 10% |
| UNIQUENESS | 15% | 10% |
| TIMELINESS | 5% | 40% |
| **Tổng** | **100%** | **100%** |

Financial settlement chú trọng amount accuracy/uniqueness và completeness; môi trường quan sát nội bộ ưu tiên độ kịp thời phát hiện lỗi để đội kỹ thuật xử lý nhanh. **Trọng số là lựa chọn ví dụ, không phải chuẩn ngành.**

### 9.2. Tính điểm có trọng số

Finance:

\[
\begin{aligned}
S_F={}&0{,}20(90)+0{,}15(90)+0{,}30(85{,}7143)\\
&+0{,}15(88{,}8889)+0{,}15(88{,}8889)+0{,}05(80)\\
\approx{}&\mathbf{87{,}88}/100.
\end{aligned}
\]

Exploratory:

\[
\begin{aligned}
S_E={}&0{,}20(90)+0{,}10(90)+0{,}10(85{,}7143)\\
&+0{,}10(88{,}8889)+0{,}10(88{,}8889)+0{,}40(80)\\
\approx{}&\mathbf{85{,}35}/100.
\end{aligned}
\]

**Không xếp Finance “tốt hơn” Exploratory vì 87,88 lớn hơn 85,35**: hai số được tính bằng trọng số khác nhau cho hai mục đích. Chúng không phải một thang đo dùng để so người/đội; cùng dữ liệu gốc có thể có điểm tổng khác mà không có dữ liệu nào được sửa.

### 9.3. Hard gates: điểm tổng không quyết định tất cả

Chính sách ví dụ:

**FINANCE_SETTLEMENT**

- Weighted score ≥ **95**.
- Completeness ≥ **99%**.
- Accuracy ≥ **99%** và evidence coverage ≥ **95%**.
- Uniqueness = **100%** theo observed business keys.
- Timeliness ≥ **99%**.
- Không có unresolved critical amount mismatch/duplicate.

Dữ liệu ví dụ **BLOCKED** do các điều kiện bắt buộc không đạt, dù có thể tính score **87,88**.

**EXPLORATORY_MONITORING** trong môi trường **chỉ quan sát và phân tích nội bộ**, không quyết toán hay ra quyết định đối với cá nhân:

- Weighted score ≥ **85**.
- Completeness ≥ **85%**.
- Validity ≥ **85%**.
- Timeliness ≥ **75%**.
- Hiển thị toàn bộ missing/duplicate/accuracy exceptions, không sửa số tiền từ score, không đưa ra dữ liệu authoritative.

Dữ liệu ví dụ đủ điều kiện **PASS_WITH_WARNINGS** cho mục đích **hẹp** này vì score **85,35** và các ngưỡng chính đều đạt. Điều đó **không** cho phép sử dụng để quyết toán hoặc làm nguồn chính xác về số tiền.

### 9.4. Một chiều UNKNOWN thì làm sao?

Nếu accuracy không có nguồn tham chiếu, thay vì để score tự chuyển thành:

~~~text
FINANCE score = weighted average of 5 remaining dimensions
~~~

phải trả:

~~~text
ACCURACY = UNKNOWN_NO_AUTHORITATIVE_REFERENCE
FINANCE weighted_score = NULL / UNSCORABLE
FINANCE decision = HOLD
reason = MISSING_REQUIRED_EVIDENCE
~~~

Một policy có thể **cho phép** loại dimension `NOT_APPLICABLE` và tái phân bổ trọng số, nhưng phải phê duyệt, lưu version và **không dùng nguyên kết quả để so với score tính đủ sáu chiều**.

## 10. PostgreSQL: tạo manifest và các deliveries

Toàn bộ ví dụ dưới dùng PostgreSQL trong **một phiên kết nối**, với bảng tạm. Những tên bảng là dữ liệu thực hành, không phải bảng production đã được chuẩn hóa.

### 10.1. Manifest kỳ vọng, số tiền tham chiếu và deadline

~~~sql
CREATE TEMP TABLE dq_score_manifest (
    order_id TEXT PRIMARY KEY,
    amount_reference_vnd NUMERIC(18,0) NOT NULL,
    deadline_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_score_manifest VALUES
 ('O01',100000,'2026-12-09 10:15:00+00'),
 ('O02',250000,'2026-12-09 10:15:00+00'),
 ('O03',300000,'2026-12-09 10:15:00+00'),
 ('O04',400000,'2026-12-09 10:15:00+00'),
 ('O05',100000,'2026-12-09 10:15:00+00'),
 ('O06',600000,'2026-12-09 10:15:00+00'),
 ('O07',700000,'2026-12-09 10:15:00+00'),
 ('O08',800000,'2026-12-09 10:15:00+00'),
 ('O09',900000,'2026-12-09 10:15:00+00'),
 ('O10',1000000,'2026-12-09 10:15:00+00');
~~~

Số tiền tham chiếu thuộc một hệ thống có thẩm quyền **trong giả định bài học**. Trong production cần proof/version, as-of validity, jurisdiction/currency và source ownership. Không tự tạo reference bằng cách sao chép amount cần kiểm tra, vì đó không phải đối soát độc lập.

### 10.2. Bảng physical deliveries

~~~sql
CREATE TEMP TABLE dq_score_deliveries (
    delivery_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    amount_raw TEXT,
    order_status_raw TEXT,
    delivered_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_score_deliveries VALUES
 ('D01','O01','100000','SETTLED',
  '2026-12-09 10:01:00+00'),
 ('D02','O02','250000','SETTLED',
  '2026-12-09 10:02:00+00'),
 ('D03','O03','300000','SETTLED',
  '2026-12-09 10:03:00+00'),
 ('D04','O03','300000','SETTLED',
  '2026-12-09 10:04:00+00'),
 ('D05','O04','oops','SETTLED',
  '2026-12-09 10:05:00+00'),
 ('D06','O05','100000','CANCELLED',
  '2026-12-09 10:06:00+00'),
 ('D07','O06','999000','SETTLED',
  '2026-12-09 10:07:00+00'),
 ('D08','O07','700000','SETTLED',
  '2026-12-09 10:08:00+00'),
 ('D09','O08','800000','SETTLED',
  '2026-12-09 10:09:00+00'),
 ('D10','O09','900000','SETTLED',
  '2026-12-09 10:21:00+00');
~~~

**Điểm thiết kế:** raw giữ **cả D03 và D04**. `delivery_id` là khóa vật lý; `order_id` là khóa nghiệp vụ. Không áp `UNIQUE(order_id)` lên raw rồi làm rơi thông điệp trùng mà chưa lưu chứng cứ.

### 10.3. Kiểm tra dữ liệu thừa ngoài manifest

~~~sql
SELECT
    d.delivery_id,
    d.order_id
FROM dq_score_deliveries AS d
LEFT JOIN dq_score_manifest AS m
  ON m.order_id = d.order_id
WHERE m.order_id IS NULL;
~~~

Với bộ mẫu, kết quả **0 hàng**. Trong production, unmatched source IDs phải vào bảng ngoại lệ và xem referential integrity, không tự loại vì không nằm trong manifest hiện tại nếu nguồn có late window/correction hợp pháp.

## 11. PostgreSQL: validation, consistency và uniqueness

### 11.1. Parse tiền an toàn trước khi chấm

Hợp đồng của bài: `amount_raw` là **số nguyên VND không âm, 1–12 chữ số ASCII**, không có dấu phân cách nghìn; status là `SETTLED` hoặc `CANCELLED`.

~~~sql
CREATE TEMP VIEW dq_score_validated AS
WITH surface AS (
    SELECT
        delivery_id,
        order_id,
        delivered_at,
        NULLIF(BTRIM(amount_raw), '') AS amount_text,
        UPPER(NULLIF(BTRIM(order_status_raw), ''))
            AS order_status
    FROM dq_score_deliveries
),
checked AS (
    SELECT
        s.*,
        COALESCE(
            amount_text ~ '^[0-9]{1,12}$', FALSE
        ) AS amount_shape_ok
    FROM surface AS s
),
typed AS (
    SELECT
        c.*,
        CASE
          WHEN amount_shape_ok
            THEN amount_text::numeric(18,0)
        END AS amount_vnd
    FROM checked AS c
)
SELECT
    t.delivery_id,
    t.order_id,
    t.delivered_at,
    t.amount_text,
    t.order_status,
    t.amount_vnd,
    CASE
      WHEN t.amount_text IS NULL
        THEN 'MISSING_AMOUNT'
      WHEN NOT t.amount_shape_ok
        THEN 'INVALID_AMOUNT_FORMAT'
      WHEN t.order_status IS NULL
        THEN 'MISSING_STATUS'
      WHEN t.order_status NOT IN (
        'SETTLED','CANCELLED'
      ) THEN 'INVALID_STATUS'
      ELSE 'VALID'
    END AS validity_status,
    CASE
      WHEN t.amount_shape_ok
       AND t.order_status IN ('SETTLED','CANCELLED')
        THEN (
          (t.order_status = 'SETTLED'
              AND t.amount_vnd > 0)
          OR
          (t.order_status = 'CANCELLED'
              AND t.amount_vnd = 0)
        )
      ELSE NULL
    END AS consistency_pass
FROM typed AS t;
~~~

Điều quan trọng:

- D05 giữ nguyên raw text `oops`, gắn `INVALID_AMOUNT_FORMAT`; không cast toàn bộ raw.
- D06 amount hợp lệ nên rule consistency đánh giá được và **FALSE**.
- D05 không có amount để đối chiếu status → `consistency_pass=NULL`, **không** được coi là PASS.
- D07 amount `999000` là số nguyên hợp lệ nhưng **chưa biết chính xác** cho đến khi đối soát với reference.
- Không đưa tiền âm hoặc sai contract vào điểm chỉ để tăng denominator.

### 11.2. Logical-grain manifest rollup

~~~sql
CREATE TEMP VIEW dq_score_manifest_rollup AS
SELECT
    m.order_id,
    m.amount_reference_vnd,
    m.deadline_at,
    COUNT(d.delivery_id) AS delivery_count,
    MIN(d.delivered_at) AS first_delivered_at
FROM dq_score_manifest AS m
LEFT JOIN dq_score_deliveries AS d
  ON d.order_id = m.order_id
GROUP BY
    m.order_id,
    m.amount_reference_vnd,
    m.deadline_at;
~~~

View trả **10 hàng**: O03 có `delivery_count=2`, O10 có 0, các đơn còn lại có 1. `MIN(delivered_at)` chọn **lần giao sớm nhất** cho timeliness theo hợp đồng bài, không phải bản tốt nhất đã được kiểm chứng.

### 11.3. Xem các khóa bị gửi trùng

~~~sql
SELECT order_id, delivery_count
FROM dq_score_manifest_rollup
WHERE delivery_count > 1
ORDER BY order_id;
~~~

Kỳ vọng O03, count=2. Trong dữ liệu thực, cần so payload hash, source sequence, transaction ID và hiệu lực để phân biệt **identical replay** với **conflicting duplicate**. Hai bản giống nhau không nên tính doanh thu hai lần, dù có thể được xử lý như replay hợp lệ ở một tầng riêng.

### 11.4. Phân loại đúng hạn theo expected ID

~~~sql
SELECT
    order_id,
    delivery_count,
    first_delivered_at,
    deadline_at,
    CASE
      WHEN delivery_count = 0 THEN 'MISSING_OVERDUE'
      WHEN first_delivered_at <= deadline_at THEN 'ON_TIME'
      ELSE 'LATE'
    END AS delivery_status
FROM dq_score_manifest_rollup
ORDER BY order_id;
~~~

Kỳ vọng 8 `ON_TIME`, 1 `LATE` (O09), 1 `MISSING_OVERDUE` (O10). Phép đánh giá này giả định đã chốt cutoff 11:00, sau deadline. Với một manifest còn cửa sổ tương lai, phải lọc những ID **đã đủ tuổi** hoặc tách trạng thái `PENDING_NOT_DUE`.

## 12. PostgreSQL: tính sáu dimension không lẫn mẫu số

### 12.1. Tạo view metric evidence

~~~sql
CREATE TEMP VIEW dq_score_dimension_metrics AS
WITH comparable AS (
    SELECT
        v.order_id,
        v.amount_vnd,
        r.amount_reference_vnd
    FROM dq_score_validated AS v
    JOIN dq_score_manifest_rollup AS r
      ON r.order_id = v.order_id
    WHERE r.delivery_count = 1
      AND v.validity_status = 'VALID'
),
counts AS (
    SELECT
        'COMPLETENESS'::text AS dimension,
        COUNT(*) FILTER (
          WHERE delivery_count > 0
        )::numeric AS passed,
        COUNT(*)::numeric AS evaluated
    FROM dq_score_manifest_rollup

    UNION ALL
    SELECT
        'VALIDITY',
        COUNT(*) FILTER (
          WHERE validity_status = 'VALID'
        )::numeric,
        COUNT(*)::numeric
    FROM dq_score_validated

    UNION ALL
    SELECT
        'ACCURACY',
        COUNT(*) FILTER (
          WHERE amount_vnd = amount_reference_vnd
        )::numeric,
        COUNT(*)::numeric
    FROM comparable

    UNION ALL
    SELECT
        'CONSISTENCY',
        COUNT(*) FILTER (
          WHERE consistency_pass IS TRUE
        )::numeric,
        COUNT(*) FILTER (
          WHERE consistency_pass IS NOT NULL
        )::numeric
    FROM dq_score_validated

    UNION ALL
    SELECT
        'UNIQUENESS',
        COUNT(*) FILTER (
          WHERE delivery_count = 1
        )::numeric,
        COUNT(*) FILTER (
          WHERE delivery_count > 0
        )::numeric
    FROM dq_score_manifest_rollup

    UNION ALL
    SELECT
        'TIMELINESS',
        COUNT(*) FILTER (
          WHERE first_delivered_at <= deadline_at
        )::numeric,
        COUNT(*)::numeric
    FROM dq_score_manifest_rollup
)
SELECT
    dimension,
    passed,
    evaluated,
    CASE
      WHEN evaluated = 0 THEN NULL
      ELSE ROUND(100 * passed / evaluated, 4)
    END AS score_pct
FROM counts;
~~~

**Giới hạn cố ý của ví dụ:** manifest đã được xác minh và toàn bộ 10 IDs đều đến hạn. Nếu một kỳ không có expected manifest, không được tính completeness/timeliness từ tập rỗng rồi gán 100. Nếu raw chứa unexpected order ID, cần policy riêng cho referential integrity và đánh giá đúng population.

### 12.2. Xem các tỷ lệ

~~~sql
SELECT dimension, passed, evaluated, score_pct
FROM dq_score_dimension_metrics
ORDER BY dimension;
~~~

Kết quả:

~~~text
ACCURACY      6 / 7   = 85.7143
COMPLETENESS  9 / 10  = 90.0000
CONSISTENCY   8 / 9   = 88.8889
TIMELINESS    8 / 10  = 80.0000
UNIQUENESS    8 / 9   = 88.8889
VALIDITY      9 / 10  = 90.0000
~~~

**Không tính** `SUM(passed)/SUM(evaluated)` làm điểm tổng 6 chiều: đó là một phép gộp tùy tiện giữa grain expected IDs, physical deliveries và comparable logical IDs; nó làm các dimension có mẫu số lớn chiếm trọng số không được data owner phê duyệt.

### 12.3. Evidence coverage của accuracy

~~~sql
SELECT
    m.evaluated AS comparable_orders,
    (
      SELECT COUNT(*) FROM dq_score_manifest
    ) AS expected_orders,
    ROUND(
      100 * m.evaluated /
      NULLIF((
        SELECT COUNT(*) FROM dq_score_manifest
      ),0), 2
    ) AS accuracy_evidence_coverage_pct
FROM dq_score_dimension_metrics AS m
WHERE m.dimension = 'ACCURACY';
~~~

Kết quả: comparable **7**, expected **10**, coverage **70%**.

Metric này phải đứng cạnh `accuracy_pass_rate=85,71%`; nó không nhân thêm mặc định vào điểm accuracy trừ khi policy đã thiết kế rõ cách kết hợp.

### 12.4. Lưu reason và bản ghi để sửa lỗi

~~~sql
SELECT
    delivery_id,
    order_id,
    amount_text,
    amount_vnd,
    validity_status,
    consistency_pass
FROM dq_score_validated
WHERE validity_status <> 'VALID'
   OR consistency_pass IS FALSE
ORDER BY delivery_id;
~~~

Trả D05 và D06. Nhưng O06 amount mismatch và O03 duplicate **không hiện ở truy vấn này** — cần giữ **bảng kết quả từng rule** hoặc exception log ở nhiều grain để không bỏ sót accuracy và uniqueness.

### 12.5. Điều tra sai lệch amount trên tập so sánh

~~~sql
SELECT
    v.order_id,
    v.delivery_id,
    v.amount_vnd AS observed_amount_vnd,
    m.amount_reference_vnd,
    v.amount_vnd - m.amount_reference_vnd
      AS difference_vnd
FROM dq_score_validated AS v
JOIN dq_score_manifest_rollup AS m
  ON m.order_id = v.order_id
WHERE m.delivery_count = 1
  AND v.validity_status = 'VALID'
  AND v.amount_vnd IS DISTINCT FROM
      m.amount_reference_vnd
ORDER BY v.order_id;
~~~

Kỳ vọng O06: observed **999000**, reference **600000**, difference **+399000 VND**. Khác biệt này không được tự sửa thành reference nếu chưa có quy trình correction và audit; phải xác minh nguồn authoritative, thời điểm hiệu lực và version trước.

## 13. PostgreSQL: trọng số, điểm tổng và hard gates

### 13.1. Lưu trọng số theo use case

~~~sql
CREATE TEMP TABLE dq_score_weights (
    use_case TEXT NOT NULL,
    dimension TEXT NOT NULL,
    weight NUMERIC(8,5) NOT NULL CHECK (
        weight >= 0 AND weight <= 1
    ),
    PRIMARY KEY (use_case, dimension)
);

INSERT INTO dq_score_weights VALUES
 ('FINANCE_SETTLEMENT','COMPLETENESS',0.20),
 ('FINANCE_SETTLEMENT','VALIDITY',0.15),
 ('FINANCE_SETTLEMENT','ACCURACY',0.30),
 ('FINANCE_SETTLEMENT','CONSISTENCY',0.15),
 ('FINANCE_SETTLEMENT','UNIQUENESS',0.15),
 ('FINANCE_SETTLEMENT','TIMELINESS',0.05),

 ('EXPLORATORY_MONITORING','COMPLETENESS',0.20),
 ('EXPLORATORY_MONITORING','VALIDITY',0.10),
 ('EXPLORATORY_MONITORING','ACCURACY',0.10),
 ('EXPLORATORY_MONITORING','CONSISTENCY',0.10),
 ('EXPLORATORY_MONITORING','UNIQUENESS',0.10),
 ('EXPLORATORY_MONITORING','TIMELINESS',0.40);
~~~

Trong production cần thêm `effective_from`, `effective_to`, `policy_version`, approved_by, severity/guardrail và ràng buộc **không chồng thời gian hiệu lực** của các phiên bản. Bảng ví dụ là snapshot đã duyệt, không có version lịch sử.

### 13.2. Tính điểm nhưng không nuốt dimension NULL

~~~sql
CREATE TEMP VIEW dq_score_use_case_results AS
WITH weighted AS (
    SELECT
        w.use_case,
        COUNT(*) AS supplied_dimensions,
        COUNT(*) FILTER (
          WHERE m.dimension IS NULL
             OR m.score_pct IS NULL
        ) AS unknown_dimensions,
        SUM(w.weight) AS weight_sum,
        SUM(w.weight * m.score_pct) AS weighted_sum
    FROM dq_score_weights AS w
    LEFT JOIN dq_score_dimension_metrics AS m
      ON m.dimension = w.dimension
    GROUP BY w.use_case
)
SELECT
    use_case,
    supplied_dimensions,
    unknown_dimensions,
    weight_sum,
    CASE
      WHEN supplied_dimensions <> 6
        OR unknown_dimensions > 0
        OR ABS(weight_sum - 1.0) > 0.00001
        THEN NULL
      ELSE ROUND(weighted_sum, 2)
    END AS weighted_score_pct,
    CASE
      WHEN supplied_dimensions <> 6
        OR unknown_dimensions > 0
        OR ABS(weight_sum - 1.0) > 0.00001
        THEN 'UNSCORABLE'
      ELSE 'SCORED'
    END AS score_status
FROM weighted;
~~~

Đặc điểm:

- Trọng số phải cộng bằng **1**, đủ đúng sáu chiều.
- Nếu một dimension thiếu hoặc denominator=0 dẫn `score_pct=NULL`, điểm tổng trả **NULL/UNSCORABLE**.
- Không `COALESCE(m.score_pct, 100)`.
- Không tự loại dimension NULL rồi **renormalize** những trọng số còn lại.
- Các metric vẫn nên có snapshot/cutoff cùng policy version trước khi join ở production; SQL học tập đơn giản hóa phần metadata này.

### 13.3. Xem điểm

~~~sql
SELECT
    use_case,
    weight_sum,
    score_status,
    weighted_score_pct
FROM dq_score_use_case_results
ORDER BY use_case;
~~~

Kết quả dự kiến:

~~~text
EXPLORATORY_MONITORING  1.00000  SCORED  85.35
FINANCE_SETTLEMENT      1.00000  SCORED  87.88
~~~

### 13.4. Quyết định theo hard gates độc lập với điểm

~~~sql
WITH pivot AS (
    SELECT
        MAX(score_pct) FILTER (
          WHERE dimension = 'COMPLETENESS'
        ) AS completeness,
        MAX(score_pct) FILTER (
          WHERE dimension = 'VALIDITY'
        ) AS validity,
        MAX(score_pct) FILTER (
          WHERE dimension = 'ACCURACY'
        ) AS accuracy,
        MAX(score_pct) FILTER (
          WHERE dimension = 'UNIQUENESS'
        ) AS uniqueness,
        MAX(score_pct) FILTER (
          WHERE dimension = 'TIMELINESS'
        ) AS timeliness,
        MAX(evaluated) FILTER (
          WHERE dimension = 'ACCURACY'
        ) AS accuracy_compared
    FROM dq_score_dimension_metrics
),
coverage AS (
    SELECT
        ROUND(
          100.0 * p.accuracy_compared
          / NULLIF(
              (SELECT COUNT(*) FROM dq_score_manifest),0
            ),
          2
        ) AS accuracy_coverage_pct
    FROM pivot AS p
)
SELECT
    r.use_case,
    r.weighted_score_pct,
    CASE
      WHEN r.score_status <> 'SCORED'
        OR r.weighted_score_pct IS NULL
        THEN 'UNSCORABLE'

      WHEN r.use_case = 'FINANCE_SETTLEMENT'
        AND r.weighted_score_pct >= 95
        AND p.completeness >= 99
        AND p.accuracy >= 99
        AND c.accuracy_coverage_pct >= 95
        AND p.uniqueness = 100
        AND p.timeliness >= 99
        THEN 'APPROVED'

      WHEN r.use_case = 'FINANCE_SETTLEMENT'
        THEN 'BLOCKED'

      WHEN r.use_case = 'EXPLORATORY_MONITORING'
        AND r.weighted_score_pct >= 85
        AND p.completeness >= 85
        AND p.validity >= 85
        AND p.timeliness >= 75
        THEN 'PASS_WITH_WARNINGS'

      ELSE 'REVIEW'
    END AS use_case_decision
FROM dq_score_use_case_results AS r
CROSS JOIN pivot AS p
CROSS JOIN coverage AS c
ORDER BY r.use_case;
~~~

Kết quả:

~~~text
EXPLORATORY_MONITORING | 85.35 | PASS_WITH_WARNINGS
FINANCE_SETTLEMENT     | 87.88 | BLOCKED
~~~

**Chú ý:** điều kiện FINANCE trong SQL là **minh họa ngưỡng**; production cần thêm gate zero critical mismatch, no conflicting duplicates, exception age, owner approval, privacy/entitlement và danh sách CDE cụ thể. Đặc biệt một tỷ lệ uniqueness 100% không bảo đảm không có lỗi danh tính khác.

### 13.5. Không có manifest thì thế nào?

Nếu bảng expected IDs chưa được nhận:

- Không thể xác minh record-level completeness hoặc timeliness.
- Không được mặc định `COUNT(raw)>0` là đủ.
- Hãy đưa dimension tương ứng vào `UNKNOWN_NO_EXPECTED_UNIVERSE`.
- Nếu dimension đó bắt buộc, `weighted_score_pct=NULL` và decision `HOLD/UNSCORABLE`.

Một câu lệnh aggregate trên bảng rỗng có thể trả 0; **giá trị 0 của phép đếm không tự chứng minh expected universe thực sự bằng 0**. Cần kiểm soát status của manifest nguồn trước khi chấm.

## 14. Java 17: bộ chấm điểm có trạng thái và trọng số

Ví dụ Java 17 dùng cùng manifest 10 IDs và 10 deliveries. Tiền là **long số nguyên VND** vì giới hạn 12 chữ số của contract an toàn trong miền `long`; ID luôn là **String** để không làm mất số 0 đầu. Với tiền đa currency, phần thập phân hoặc phạm vi lớn cần dùng `BigDecimal`/kiểu chính xác và currency metadata.

### 14.1. Mã Java 17 hoàn chỉnh

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class QualityScorecardExample {
    private static final Pattern AMOUNT =
        Pattern.compile("[0-9]{1,12}");

    private static final List<String> DIMENSIONS = List.of(
        "COMPLETENESS", "VALIDITY", "ACCURACY",
        "CONSISTENCY", "UNIQUENESS", "TIMELINESS"
    );

    record Expected(
        String orderId,
        long referenceAmountVnd,
        Instant deadline
    ) {}

    record Delivery(
        String deliveryId,
        String orderId,
        String rawAmount,
        String rawStatus,
        Instant arrivedAt
    ) {}

    record Validated(
        Delivery delivery,
        Long amountVnd,
        String status,
        String validity,
        Boolean consistencyPass
    ) {}

    record Metric(
        String dimension,
        long passed,
        long evaluated
    ) {
        Double pct() {
            return evaluated == 0
                ? null : 100.0 * passed / evaluated;
        }
    }

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T" + hhmm + ":00Z");
    }

    static Expected expected(String id, long vnd) {
        return new Expected(id, vnd, at("10:15"));
    }

    static Delivery delivery(
        String id, String order, String amount,
        String status, String hhmm
    ) {
        return new Delivery(
            id, order, amount, status, at(hhmm)
        );
    }

    // Mirrors PostgreSQL BTRIM for ASCII spaces in this contract.
    static String trimOuterSpaces(String raw) {
        if (raw == null) return null;
        int a = 0;
        int b = raw.length();
        while (a < b && raw.charAt(a) == ' ') a++;
        while (b > a && raw.charAt(b - 1) == ' ') b--;
        return a == b ? null : raw.substring(a, b);
    }

    static Validated validate(Delivery delivery) {
        String amountText =
            trimOuterSpaces(delivery.rawAmount());
        String status =
            trimOuterSpaces(delivery.rawStatus());
        if (status != null) {
            status = status.toUpperCase(Locale.ROOT);
        }

        if (amountText == null) {
            return new Validated(
                delivery, null, status,
                "MISSING_AMOUNT", null
            );
        }
        if (!AMOUNT.matcher(amountText).matches()) {
            return new Validated(
                delivery, null, status,
                "INVALID_AMOUNT_FORMAT", null
            );
        }
        if (status == null) {
            return new Validated(
                delivery, null, null,
                "MISSING_STATUS", null
            );
        }
        if (!status.equals("SETTLED")
            && !status.equals("CANCELLED")) {
            return new Validated(
                delivery, null, status,
                "INVALID_STATUS", null
            );
        }

        long amount = Long.parseLong(amountText);
        boolean consistent =
            (status.equals("SETTLED") && amount > 0)
            || (status.equals("CANCELLED") && amount == 0);

        return new Validated(
            delivery, amount, status,
            "VALID", consistent
        );
    }

    static Map<String, Metric> evaluate(
        List<Expected> expected,
        List<Delivery> received
    ) {
        Map<String, Expected> manifest = new HashMap<>();
        for (Expected item : expected) {
            if (item.orderId() == null
                || manifest.putIfAbsent(
                    item.orderId(), item) != null) {
                throw new IllegalArgumentException(
                    "Duplicate/missing expected order ID");
            }
        }

        Set<String> deliveryIds = new HashSet<>();
        Map<String, List<Validated>> byOrder =
            new HashMap<>();
        List<Validated> rows = new ArrayList<>();

        long validPhysical = 0;
        long consistentCompared = 0;
        long consistentPassed = 0;

        for (Delivery input : received) {
            if (input.deliveryId() == null
                || !deliveryIds.add(input.deliveryId())) {
                throw new IllegalArgumentException(
                    "Duplicate/missing physical delivery ID");
            }
            if (!manifest.containsKey(input.orderId())) {
                throw new IllegalArgumentException(
                    "Unmapped order ID: " + input.orderId());
            }

            Validated v = validate(input);
            rows.add(v);
            byOrder.computeIfAbsent(
                input.orderId(), key -> new ArrayList<>()
            ).add(v);

            if (v.validity().equals("VALID")) {
                validPhysical++;
            }
            if (v.consistencyPass() != null) {
                consistentCompared++;
                if (v.consistencyPass()) {
                    consistentPassed++;
                }
            }
        }

        long found = 0;
        long uniqueKeys = 0;
        long timely = 0;
        long accuracyCompared = 0;
        long accuracyPassed = 0;

        for (Expected item : expected) {
            List<Validated> matches = byOrder.getOrDefault(
                item.orderId(), List.of()
            );
            if (matches.isEmpty()) continue;
            found++;

            Instant firstArrival = matches.stream()
                .map(row -> row.delivery().arrivedAt())
                .min(Instant::compareTo)
                .orElseThrow();
            if (!firstArrival.isAfter(item.deadline())) {
                timely++;
            }

            if (matches.size() == 1) {
                uniqueKeys++;
                Validated only = matches.get(0);
                if (only.validity().equals("VALID")) {
                    accuracyCompared++;
                    if (only.amountVnd()
                        == item.referenceAmountVnd()) {
                        accuracyPassed++;
                    }
                }
            }
        }

        Map<String, Metric> metrics = new LinkedHashMap<>();
        metrics.put("COMPLETENESS", new Metric(
            "COMPLETENESS", found, manifest.size()));
        metrics.put("VALIDITY", new Metric(
            "VALIDITY", validPhysical, rows.size()));
        metrics.put("ACCURACY", new Metric(
            "ACCURACY", accuracyPassed, accuracyCompared));
        metrics.put("CONSISTENCY", new Metric(
            "CONSISTENCY",
            consistentPassed, consistentCompared));
        metrics.put("UNIQUENESS", new Metric(
            "UNIQUENESS", uniqueKeys, found));
        metrics.put("TIMELINESS", new Metric(
            "TIMELINESS", timely, manifest.size()));
        return metrics;
    }

    static Double weightedScore(
        Map<String, Metric> metrics,
        Map<String, Double> weights
    ) {
        if (!weights.keySet().equals(
            new HashSet<>(DIMENSIONS))) {
            return null;
        }

        double totalWeights = 0;
        double score = 0;
        for (String dimension : DIMENSIONS) {
            Metric m = metrics.get(dimension);
            Double w = weights.get(dimension);
            if (m == null || m.pct() == null
                || w == null || !Double.isFinite(w)
                || w < 0 || w > 1) {
                return null;
            }
            totalWeights += w;
            score += w * m.pct();
        }
        if (Math.abs(totalWeights - 1.0) > 1e-9) {
            return null;
        }
        return score;
    }

    static Map<String, Double> weights(
        double c, double v, double a,
        double k, double u, double t
    ) {
        Map<String, Double> result = new LinkedHashMap<>();
        result.put("COMPLETENESS", c);
        result.put("VALIDITY", v);
        result.put("ACCURACY", a);
        result.put("CONSISTENCY", k);
        result.put("UNIQUENESS", u);
        result.put("TIMELINESS", t);
        return result;
    }

    static String decide(
        String useCase, Double score,
        Map<String, Metric> metrics,
        double accuracyCoveragePct
    ) {
        if (score == null) return "UNSCORABLE";
        double c = metrics.get("COMPLETENESS").pct();
        double v = metrics.get("VALIDITY").pct();
        double a = metrics.get("ACCURACY").pct();
        double u = metrics.get("UNIQUENESS").pct();
        double t = metrics.get("TIMELINESS").pct();

        if (useCase.equals("FINANCE_SETTLEMENT")) {
            boolean gates = score >= 95.0
                && c >= 99.0
                && a >= 99.0
                && accuracyCoveragePct >= 95.0
                && u == 100.0
                && t >= 99.0;
            return gates ? "APPROVED" : "BLOCKED";
        }
        if (useCase.equals("EXPLORATORY_MONITORING")) {
            boolean gates = score >= 85.0
                && c >= 85.0
                && v >= 85.0
                && t >= 75.0;
            return gates
                ? "PASS_WITH_WARNINGS" : "REVIEW";
        }
        return "UNKNOWN_USE_CASE";
    }

    public static void main(String[] args) {
        List<Expected> expected = List.of(
            expected("O01",100000),
            expected("O02",250000),
            expected("O03",300000),
            expected("O04",400000),
            expected("O05",100000),
            expected("O06",600000),
            expected("O07",700000),
            expected("O08",800000),
            expected("O09",900000),
            expected("O10",1000000)
        );

        List<Delivery> raw = List.of(
            delivery("D01","O01","100000",
                "SETTLED","10:01"),
            delivery("D02","O02","250000",
                "SETTLED","10:02"),
            delivery("D03","O03","300000",
                "SETTLED","10:03"),
            delivery("D04","O03","300000",
                "SETTLED","10:04"),
            delivery("D05","O04","oops",
                "SETTLED","10:05"),
            delivery("D06","O05","100000",
                "CANCELLED","10:06"),
            delivery("D07","O06","999000",
                "SETTLED","10:07"),
            delivery("D08","O07","700000",
                "SETTLED","10:08"),
            delivery("D09","O08","800000",
                "SETTLED","10:09"),
            delivery("D10","O09","900000",
                "SETTLED","10:21")
        );

        Map<String, Metric> metrics = evaluate(expected, raw);
        for (String dimension : DIMENSIONS) {
            Metric m = metrics.get(dimension);
            System.out.printf(
                Locale.ROOT,
                "%s %d/%d => %.4f%%%n",
                dimension, m.passed(), m.evaluated(),
                m.pct()
            );
        }

        Map<String, Double> finance = weights(
            .20,.15,.30,.15,.15,.05
        );
        Map<String, Double> exploratory = weights(
            .20,.10,.10,.10,.10,.40
        );

        double coverage = 100.0
            * metrics.get("ACCURACY").evaluated()
            / expected.size();

        for (var policy : Map.of(
            "FINANCE_SETTLEMENT", finance,
            "EXPLORATORY_MONITORING", exploratory
        ).entrySet()) {
            Double score = weightedScore(
                metrics, policy.getValue());
            String decision = decide(
                policy.getKey(), score, metrics, coverage
            );
            System.out.printf(
                Locale.ROOT,
                "%s score=%s decision=%s"
                  + " accuracy_coverage=%.2f%%%n",
                policy.getKey(),
                score == null ? "UNSCORABLE"
                    : String.format(
                        Locale.ROOT, "%.2f", score),
                decision, coverage
            );
        }
    }
}
~~~

### 14.2. Kết quả kỳ vọng

~~~text
COMPLETENESS 9/10 => 90.0000%
VALIDITY 9/10 => 90.0000%
ACCURACY 6/7 => 85.7143%
CONSISTENCY 8/9 => 88.8889%
UNIQUENESS 8/9 => 88.8889%
TIMELINESS 8/10 => 80.0000%

EXPLORATORY_MONITORING score=85.35
  decision=PASS_WITH_WARNINGS accuracy_coverage=70.00%
FINANCE_SETTLEMENT score=87.88
  decision=BLOCKED accuracy_coverage=70.00%
~~~

Thứ tự hai dòng use case khi duyệt `Map.of` không được bảo đảm. Kết quả tỷ lệ và decision phải khớp SQL.

### 14.3. Vì sao cách viết này giữ được ý nghĩa?

- **Long VND** được dùng cho so sánh bằng tuyệt đối theo hợp đồng số nguyên; không so sánh số tiền bằng `double`.
- **String ID** giữ nguyên mã business key; không ép integer hay sinh khóa giả cho missing ID.
- `raw` và `validated` là hai lớp khác nhau, cho phép truy vết D05.
- Completeness/timeliness được đánh giá từ **manifest**, nên O10 không biến mất.
- Uniqueness đếm theo **logical key**, không âm thầm loại D04.
- Accuracy chỉ so trên **single-delivery valid keys**, không dùng value từ nhóm duplicate.
- Consistency chưa đủ dữ liệu trả **null/UNKNOWN**, không tự PASS.
- Điểm tổng trả **null** khi thiếu dimension/trọng số sai hoặc denominator bằng 0.
- Hard gates nằm **ngoài công thức weightedScore**.

### 14.4. Giới hạn cần bổ sung trong production

- Ví dụ Java chỉ chạy một snapshot RAM, chưa có CDC, backfill, transaction concurrency, immutable source manifest hoặc correction version.
- Bảng tham chiếu được giả định authoritative; hệ thống thật cần kiểm tra độ phủ, thời gian hiệu lực và quyền nguồn.
- Hard gate trong Java là ví dụ ngưỡng học thuật; chưa chứa tất cả CDE và lý do exception.
- Chưa có tác động khác biệt theo source/tenant/phân khúc, chưa có phân bổ trách nhiệm.
- Không có security/privacy/entitlement audit.
- Chưa xác nhận consumer có quyền dùng loại dữ liệu này; permission là **gate độc lập với quality score**.
- Nếu nghiệp vụ có currency/amount thập phân, cần decimal, rounding policy, conversion và reconciliation riêng.
- Dữ liệu nhiều triệu hàng nên tính metric trong database/engine, Java dùng kết quả đủ tin và phiên bản contract.

## 15. Thiết kế bảng điểm để người dùng hiểu và hành động

Một dashboard có thể trình bày:

### 15.1. Header theo đúng use case

~~~text
Data product: ORDER_PORTAL / SETTLEMENT_EVENTS
Purpose: FINANCE_SETTLEMENT
Snapshot: 2026-12-09 (FINAL, cutoff=11:00 UTC)
Metric contract: v1
Policy: finance-v1
Expected orders: 10
Delivered physical messages: 10
Distinct received orders: 9

Weighted score: 87.88 / 100
Decision: BLOCKED
Main blockers:
  - 1 expected order missing
  - 1 order with duplicate deliveries
  - 1 amount reference mismatch
  - accuracy evidence coverage only 70%
  - late expected order
~~~

**Không chỉ hiện score 87,88 và màu trung tính/tốt**; phải có quyết định, điều kiện chặn và khả năng drill-down theo chiều, reason code, nguồn và bản ghi.

### 15.2. Bảng chi tiết có denominator và coverage

| Dimension | Đạt/đã đánh giá | Điểm | Chính sách dùng | Điều tra |
|---|---:|---:|---|---|
| Completeness | 9/10 | 90,00 | Finance ≥99 | O10 missing |
| Validity | 9/10 | 90,00 | Format/domain | D05 invalid |
| Accuracy | 6/7 | 85,71 | Finance ≥99 + coverage ≥95 | O06 mismatch; 7/10 evidence |
| Consistency | 8/9 | 88,89 | Rule amount-status | D06 fail |
| Uniqueness | 8/9 | 88,89 | Finance =100 | O03 duplicate |
| Timeliness | 8/10 | 80,00 | Finance ≥99 | O09 late, O10 overdue |

Nếu báo cáo theo thời gian, hiển thị **khoảng xu hướng** và số mẫu mỗi kỳ; một tỷ lệ từ 2/2 được chấm không nên trình bày tự tin ngang một tỷ lệ từ 20 triệu/20 triệu.

### 15.3. Tách score, data coverage và confidence

Ba lớp thông tin:

1. **Performance:** trên phần đủ điều kiện đã đánh giá, bao nhiêu rule PASS?
2. **Coverage:** có bao nhiêu expected rows/fields/relations đã được kiểm chứng?
3. **Confidence/evidence:** chứng cứ có độc lập, mới và đáng tin không? Mẫu nhỏ, nguồn thiếu, policy thay đổi?

Coverage là con số tính được; **confidence không nhất thiết là phần trăm có thể tính từ coverage**. Không tự tạo “confidence=70%” chỉ vì accuracy evidence coverage=70% nếu không có mô hình định lượng được xác minh.

### 15.4. Cảnh báo điểm tổng tăng nhưng chất lượng trọng yếu giảm

Một team sửa các lỗi format tùy chọn khiến validity tăng từ 90 lên 99, nhưng một lượng tiền trọng yếu khác với sổ cái tăng. Weighted score có thể tăng, nhưng hard gate accuracy vẫn **BLOCK**.

Dashboard nên nêu:

- `critical_failures_count` và tình trạng chưa xử lý.
- `policy_gates_failed`.
- `score_delta_by_dimension` và weighted contribution.
- Evidence coverage và phiên bản rule.
- Số ID/khách hàng/đơn bị ảnh hưởng thực tế.
- Hạn giải quyết ngoại lệ và owner.

Không thể thay điều kiện chặn bằng một phép trung bình trọng số.

## 16. SLI/SLO, error budget và cách đặt ngưỡng

### 16.1. SLI là phép đo, SLO là mục tiêu

- **SLI (Service Level Indicator):** ví dụ 9/10 expected orders được giao, 8/10 đúng hạn.
- **SLO (Service Level Objective):** ví dụ ≥99,5% expected orders đúng hạn trên tháng đủ tuổi.
- **Error budget:** phần được phép không đạt theo mục tiêu và population.

Nếu SLO timely coverage là \(99{,}5\%\) trên 100.000 expected IDs chốt, phần không đạt tối đa theo tỷ lệ là:

\[
B=(1-0{,}995)\times100000=\mathbf{500\ IDs}.
\]

Đây là **budget theo tỷ lệ mục tiêu**, không phải quyền bỏ qua một lỗi trọng yếu. Các hard gates về số tiền, pháp lý hoặc quyền truy cập có thể là **zero tolerance** bất kể budget còn.

### 16.2. Không lấy SLO từ bộ dữ liệu học thuật làm chuẩn

Ví dụ 10 expected IDs có một missing và một late → on-time chỉ **8/10=80%**, có biến động cao khi chỉ thêm một ID. Không nên lấy sample một ngày n=10 để hiệu chỉnh SLO production.

Khi đặt mục tiêu:

1. Xem lịch sử nhiều kỳ, event-time windows và cohort maturity.
2. Tách source outage, late events, schema drift, replay và confirmed wrong values.
3. Đánh giá tác động tới consumer, regulatory/financial constraints.
4. Chọn mục tiêu có owner và thời gian đánh giá rõ.
5. Backtest false positives và chi phí chặn nhầm.
6. Có escalation khi hard gate fail.
7. Lưu phiên bản chính sách và khả năng hồi phục.

### 16.3. Chỉ số cảnh báo nên gồm cả UNKNOWN

| Metric | Vì sao cần |
|---|---|
| `dq_score_by_dimension` | Không che chiều yếu bởi tổng |
| `dq_weighted_score_by_use_case` | Phù hợp quyết định consumer |
| `dq_hard_gate_fail_count` | Số điều kiện chặn |
| `dq_unknown_metric_count` | Rule/metric không thể đánh giá |
| `dq_evidence_coverage_pct` | Tỷ lệ có chứng cứ |
| `dq_expected_manifest_coverage` | Không bỏ mất record chưa đến |
| `dq_duplicate_keys_count` | Sai unique business grain |
| `dq_accuracy_mismatch_count` | Chênh chứng từ/source of truth |
| `dq_late_expected_ids` | Sai timeliness/late delivery |
| `dq_quarantine_age_p95` | Tuổi bản ghi cần sửa |
| `dq_policy_version_changes` | Thay đổi cách tính điểm |
| `dq_snapshot_restatement_count` | Mức độ correction lịch sử |

Không để metric name chứa ID khách hàng/ID đơn ở label toàn hệ thống, làm cardinality rất cao và tạo rủi ro dữ liệu. Drill-down chi tiết trong kho audit có phân quyền.

## 17. Thiết kế đánh giá có thể tái lập qua thời gian

### 17.1. Bảng điểm phải được chốt theo snapshot và version

Một bản kết quả nên gắn:

~~~text
data_product
source_system / tenant / domain
business_date
source_manifest_snapshot_id
data_snapshot_id
expected_population_definition
rule_set_version
metric_definition_version
use_case_policy_version
reference_snapshot_id
evaluation_cutoff
evaluated_at
published_at
evidence_coverage
dimension_scores
hard_gate_results
use_case_decision
correction_version
owner
~~~

Với cùng raw, expected universe, reference và toàn bộ phiên bản giống nhau, chạy lại phải cho **cùng numerator, denominator, score và decision**.

### 17.2. Late arrival và correction

Ví dụ O10 đến sau khi scorecard đã final 11:00. Có hai câu hỏi:

- **As-was-known at 11:00:** lúc chốt, có 9/10 đơn và O10 thiếu.
- **Restated after delivery:** nay đủ 10 ID, completeness của snapshot hiệu chỉnh có thể tăng, nhưng O10 đã quá hạn nên **timeliness không tự trở thành PASS**.

Không ghi đè bản scorecard cũ mà không lưu lịch sử. Khi sửa amount O06 theo chứng từ và giải quyết duplicate O03, phải:

1. Giữ raw và bản quyết định cũ.
2. Ghi correction event, nguồn và thời gian hiệu lực.
3. Recompute đúng các dimension bị ảnh hưởng.
4. Lưu version mới, chi tiết delta và tác động downstream.
5. Không dùng chính scorecard đã “xanh hơn” làm bằng chứng rằng nguồn ban đầu không có lỗi.

### 17.3. So score giữa hai kỳ phải cùng policy

Nếu tháng 11 Finance dùng weight accuracy 30%, tháng 12 đổi thành 50% thì chênh score có thể do **chính sách**, không phải chất lượng dữ liệu. Cần:

- Report score theo **policy version dùng lúc đó**.
- Nếu muốn trend đồng nhất, **re-score lịch sử** bằng cùng policy mới, có nhãn restated.
- Nêu phần thay đổi vì data và phần thay đổi vì rule/weight.
- Không trộn raw score từ chính sách khác thành một đường xu hướng liên tục không chú thích.

### 17.4. Kết quả scorecard và quyền sử dụng dữ liệu

Bảng điểm cao không cho phép vượt qua phân quyền, consent, retention hay quy định công bố. **Data quality** và **data governance/privacy** là các gate riêng. Một dataset có số đo đúng và đầy đủ vẫn có thể không được phép xử lý cho một mục đích khác.

## 18. Nguyên nhân điểm gây hiểu nhầm và biện pháp phòng ngừa

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Đếm trên rows nhận thay vì expected | O10 biến mất; completeness giả cao | Manifest và source reconciliation |
| Đếm physical delivery là logical order | O03 trùng làm tăng coverage | Đếm DISTINCT expected IDs, giữ duplicate metric |
| `COUNT(column)` làm denominator | Tự loại NULL khỏi mẫu số | Định nghĩa population, `COUNT(*)` khi phù hợp |
| Không phân biệt UNKNOWN và PASS | Missing evidence thành dữ liệu “đạt” | Trạng thái ba giá trị và evidence coverage |
| Đối chiếu amount với chính nguồn cần kiểm tra | Accuracy=100% giả | Reference independent/authoritative |
| Bỏ invalid khỏi accuracy mà không báo coverage | Accuracy đẹp trên vài bản so được | Evaluated count + expected coverage |
| Chấm financial bằng tỷ lệ format hợp lệ | Định dạng đúng nhưng tiền vẫn sai | Accuracy/reconciliation riêng |
| `SELECT DISTINCT` để xử lý duplicate | Che replay/xung đột | Uniqueness và idempotency có audit |
| Trung bình sáu tỷ lệ không trọng số | Ngầm chọn trọng số 1/6 không có owner | Policy và weights được phê duyệt |
| Weighted score làm mất hard gate | Lỗi trọng yếu bị trung bình che | Gate-first decision |
| Trọng số không cộng 1 | Score sai thang | Validate weight sum |
| Weight của metric NULL được tự chuyển | Score không còn có cùng nghĩa | UNSCORABLE/versioned applicability |
| Chỉ so tổng score giữa use cases | Hai mục đích có weights khác | So trong cùng policy hoặc giải thích khác |
| Chỉ công bố 87.88 | Người dùng tưởng được phép quyết toán | Hiển thị BLOCKED và reason |
| Số mẫu nhỏ nhưng dashboard xanh | Kết luận quá tự tin | Count, coverage, confidence notes |
| Thay ngưỡng khi incident chưa xử lý | Che lỗi thay vì khắc phục | Change approval và historical backtest |
| Lẫn timeliness delivery với usable-on-time | Bản đến kịp nhưng sai vẫn “đạt” | Giao nhiều chiều theo mục tiêu |
| Dữ liệu chưa đủ tuổi bị tính late | False alarm | Watermark/cutoff/finality |
| Late corrections sửa score cũ không lưu vết | Mất lịch sử quyết định | As-was-known và restated versions |
| Không phân tầng source/tenant | Một nguồn lỗi bị trung bình che | Drill-down theo segmentation |
| Gộp rule failures thành record failures | Một record có nhiều lỗi bị đếm chồng | Grain rõ và metric riêng |
| Gọi điểm cao là chứng nhận pháp lý | Sai phạm vi sử dụng | Gate quyền, pháp lý, governance riêng |

## 19. Runbook khi bảng điểm xuống thấp hoặc bất ngờ tăng

1. **Xác định use case và quyết định:** dữ liệu phục vụ việc gì, có hard gate nào fail? Không phản ứng chỉ với số tổng.
2. **Kiểm tra version:** source schema, metric definition, rule set, weights, policy version và snapshot/cutoff có thay đổi?
3. **Kiểm tra manifest:** số expected IDs và windows có đầy đủ, đã đủ tuổi, nguồn nào chưa đến?
4. **Phân nhóm nguyên nhân:** missing, invalid, accuracy mismatch, conflict, duplicate, late hay rule evaluation error.
5. **Kiểm tra denominator:** số raw deliveries, distinct keys, expected IDs, comparable records và UNKNOWN có hợp lý?
6. **Đối chiếu chứng cứ:** source of truth, chứng từ, event IDs, reference version, matching aliases và actual business events.
7. **Ưu tiên theo CDE/impact:** số tiền, khách hàng, pháp lý, quyền truy cập hoặc chỉ label hiển thị?
8. **Quyết định publish:** BLOCK/HOLD, publish có cảnh báo hay tạm sử dụng cho phân tích không có thẩm quyền theo policy.
9. **Sửa upstream hoặc rule có phê duyệt:** không tự fill số tiền, xóa outlier, `DISTINCT` hay bỏ rule chỉ để tăng score.
10. **Replay có idempotency:** không tạo duplicate mới, lưu correction event và affected IDs.
11. **Đối soát lại:** theo sáu chiều, cùng manifest và nguồn, kiểm chứng historical snapshots, downstream KPI.
12. **Lưu audit và đánh giá lại alert quality:** owner, incident ID, nguyên nhân, lần sửa, số đối tượng bị ảnh hưởng và thời gian khôi phục.

### 19.1. Mẫu exception record

~~~text
rule_id: DQ-ACCURACY-AMOUNT-001
rule_version: v1
data_product: ORDER_PORTAL
business_date: 2026-12-09
use_case: FINANCE_SETTLEMENT
order_id: O06
delivery_id: D07
observed_amount_vnd: 999000
authoritative_amount_vnd: 600000
difference_vnd: 399000
rule_state: FAIL
dimension: ACCURACY
criticality: HIGH
publication_decision: BLOCKED
source_manifest_snapshot: demo-2026-12-09
evaluation_cutoff: 2026-12-09T11:00:00Z
investigation_owner: Settlement Data Owner
remediation: AWAIT_SOURCE_RECONCILIATION
~~~

Trong production, thông tin chi tiết về người/đơn hàng phải được lưu ở hệ thống có kiểm soát truy cập, không đưa ID riêng tư vào metric label công khai.

### 19.2. Gắn hành động với từng dimension

| Dimension | Hành động điều tra thường gặp |
|---|---|
| Completeness | Kiểm tra manifest, missing partitions, retries, upstream outage, source cutoff |
| Validity | Sửa parser/schema contract, không tự ép kiểu dữ liệu sai |
| Accuracy | Đối soát nguồn có thẩm quyền, xem version/chứng từ và sửa có audit |
| Consistency | Xem quy tắc chéo, mapping trạng thái và grain |
| Uniqueness | Phân biệt replay và conflict, idempotent upsert, dedup key |
| Timeliness | Đo độ trễ stage, queue, watermark, backfill và overdue |
| UNKNOWN evidence | Khôi phục reference/manifest, kiểm tra quyền nguồn và freshness |

## 20. Bài tập thực hành có lời giải

### Bài tập A — Đầy đủ và uniqueness khác nhau

Nguồn kỳ vọng 10 IDs. Có 10 deliveries nhưng O03 xuất hiện hai lần, O10 không xuất hiện.

**Câu hỏi:** completeness, số distinct IDs và uniqueness trên observed logical keys?

**Đáp án:** Có **9 distinct IDs**, completeness = **9/10=90%**. Trong 9 observed keys có 8 keys xuất hiện đúng một lần, nên uniqueness = **8/9≈88,89%**. Đếm deliveries=10 không làm completeness 100%.

### Bài tập B — Chính xác có cần bằng chứng không?

Trong 10 expected IDs, chỉ 7 IDs có đúng một payload hợp lệ và reference đáng tin. Sáu số tiền khớp, một khác.

**Câu hỏi:** accuracy pass rate và evidence coverage?

**Đáp án:** Accuracy = **6/7≈85,71%**; evidence coverage trên expected = **7/10=70%**. Không được diễn giải accuracy như một metric đã kiểm chứng cả 10 đơn.

### Bài tập C — Consistency UNKNOWN không là FAIL

Một delivery có `amount_raw="oops"` và `status=SETTLED`. Một delivery khác có amount 100000, status CANCELLED.

**Câu hỏi:** rule quan hệ status–amount của hai deliveries có kết quả gì?

**Đáp án:** Delivery đầu **UNKNOWN** đối với cross-field rule vì amount không parse được; đồng thời **FAIL validity**. Delivery thứ hai **FAIL consistency** vì amount dương không phù hợp status CANCELLED theo hợp đồng minh họa. Không tự gán UNKNOWN thành PASS.

### Bài tập D — Chấm điểm có trọng số Finance

Dùng sáu điểm: C=90, V=90, A=85,7143, K=88,8889, U=88,8889, T=80. Trọng số Finance: 20%, 15%, 30%, 15%, 15%, 5%.

**Lời giải:** \(S_F≈\mathbf{87,88}/100\). Nhưng **decision=BLOCKED** vì không đạt mục tiêu tổng 95, accuracy/uniqueness/completeness, cùng coverage accuracy chỉ 70%. Không dùng score để cấp phép settlement.

### Bài tập E — Chấm điểm cho Exploratory

Trọng số: 20%,10%,10%,10%,10%,40% theo C,V,A,K,U,T.

**Lời giải:** \(S_E≈\mathbf{85,35}/100\). Với ngưỡng minh họa score≥85, completeness≥85, validity≥85, timeliness≥75, kết quả **PASS_WITH_WARNINGS** cho **giám sát nội bộ không mang tính authoritative**, không được dùng chốt tiền hoặc tự sửa đơn.

### Bài tập F — UNKNOWN accuracy

Một pipeline mất quyền đọc hệ thống reference nên accuracy không được đánh giá; năm dimension khác vẫn đạt 99%.

**Câu hỏi:** có thể tính điểm tổng bằng cách bỏ accuracy và chuẩn hóa các trọng số còn lại không?

**Đáp án:** **Không được tự làm.** Accuracy bắt buộc theo policy Finance nên `UNSCORABLE/HOLD`. Nếu policy khác cho phép bỏ dimension thực sự NOT_APPLICABLE, phải có version và không so score đó trực tiếp với score đầy đủ sáu chiều.

### Bài tập G — Metric có denominator=0

Không có manifest final trong kỳ mới. Truy vấn trả `COUNT(*)=0`.

**Câu hỏi:** completeness là 100%, 0% hay UNKNOWN?

**Đáp án:** **UNKNOWN_NO_EXPECTED_UNIVERSE** cho bài toán này. Không có universe expected đáng tin nên không chứng minh có 0 ID cần nhận. Cần kiểm tra manifest source/heartbeat/cutoff trước khi tính.

### Bài tập H — Đến đúng hạn không đồng nghĩa dùng được

O04 đến 10:05 (trước deadline 10:15), nhưng `amount_raw="oops"`.

**Câu hỏi:** timeliness và validity của O04 có thể đồng thời khác nhau không?

**Đáp án:** Có. O04 **đúng hạn theo delivery**, nhưng **FAIL validity**. Nếu SLO là “usable orders published on time”, phải đánh giá tổ hợp validity/accuracy/uniqueness/timeliness, không chỉ first arrival.

### Bài tập I — Trọng số đổi, dữ liệu không đổi

Ngày 01/12 Finance tăng weight accuracy từ 30% lên 50%, giảm các weight khác nhưng dữ liệu và rule không thay.

**Câu hỏi:** score trước/sau có thể khác không, và phải báo trend thế nào?

**Đáp án:** Có thể khác **chỉ vì policy**. Lưu policy version. Nếu muốn so chất lượng dữ liệu theo thời gian, chạy lại lịch sử bằng một bộ weight/rule thống nhất và gắn nhãn restated; không nối hai score khác định nghĩa thành cùng một đường trend không chú thích.

### Bài tập J — Error budget có cho phép sai tiền không?

SLO timely delivery 99,5% trên 100.000 IDs, budget theo tỷ lệ là bao nhiêu? Có được dùng phần budget còn để chấp nhận một bản ghi quyết toán sai tiền trọng yếu không?

**Đáp án:** Budget theo tỷ lệ là **500 IDs** không đạt SLO timeliness. **Không**: hard gate accuracy/financial controls là độc lập và có thể yêu cầu không có lỗi trọng yếu chưa đối soát.

### Bài tập K — Score tăng do denominator thu hẹp

Sau một lỗi parser, 20% payload không thể đánh giá. Score validity trên 80% còn lại tăng từ 90 lên 99, nhưng coverage giảm.

**Câu hỏi:** có thể tuyên bố chất lượng tăng không?

**Đáp án:** **Chưa đủ cơ sở.** Phải xem validity pass trên tập có thể đánh giá, evidence/coverage trên expected, số `ERROR_EVALUATING` và các source segments biến mất. Score tăng có thể do **survivorship bias** khi hàng khó bị loại.

### Bài tập L — Chọn số liệu hỗ trợ root cause

Trong kỳ mới, completeness 90% nhưng timeliness 80%, phát hiện O09 late và O10 missing.

**Câu hỏi:** metric và dấu vết nào giúp phân biệt hai nguyên nhân?

**Đáp án:** Manifest expected IDs, first delivery timestamp theo ID, deadline, cutoff, state `LATE` và `MISSING_OVERDUE`, độ trễ từng stage, source logs và source batch watermark. Chỉ một score tổng không cho biết phải sửa queue hay bổ sung bản ghi bị mất.

## 21. Golden tests và checklist trước khi vận hành

### 21.1. Golden tests

| Kiểm thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Expected vs received | 10 expected, 9 IDs nhận | Completeness=9/10 |
| Duplicate physical | O03 có hai deliveries | Uniqueness 8/9; completeness không tăng |
| Invalid amount | D05 "oops" | Validity FAIL; consistency UNKNOWN |
| Contradictory status | D06 CANCELLED amount=100000 | Consistency FAIL |
| Authoritative mismatch | O06 999000 vs ref 600000 | Accuracy FAIL, delta 399000 |
| Missing evidence | O03 duplicate, O04 invalid, O10 missing | Accuracy comparable 7/10 |
| Timely delivery | O01–O08 on time | Timeliness 8/10 |
| Late ID | O09 first at 10:21 | Không đạt deadline 10:15 |
| Missing due | O10 không đến | Timeliness fail sau cutoff |
| Zero denominator | Metric không có population | UNKNOWN, không score=100 |
| Incomplete dimension set | Thiếu accuracy metric | Score tổng UNSCORABLE |
| Incorrect weights | Sum 0,95 hoặc 1,05 | UNSCORABLE |
| Hard gate | Weighted 87,88 nhưng duplicate | Finance BLOCKED |
| Different use-case policy | Finance vs Exploratory | 87,88 vs 85,35; quyết định khác |
| Currency exactness | Amount VND nguyên | Không dùng double so amount |
| Reference mapping | Source order ID không có manifest | Báo unmatched/reference issue |
| Re-run same snapshot | Same raw/manifest/versions | Cùng numerator/denominator/decision |
| Late arrival | O10 đến sau 11:00 | Restatement có audit |
| Rule version changes | Weight/rule khác | Không so trend trực tiếp |
| Partial evaluation | Parser/reference outage | UNKNOWN/ERROR_EVALUATING riêng |

### 21.2. Checklist

- [ ] Đã xác định **data product, consumer/use case và quyết định được hỗ trợ**.
- [ ] Có danh sách **CDE, độ nghiêm trọng, owner và nguồn bằng chứng**.
- [ ] Mọi rule có **grain, population, numerator, denominator, cutoff, status, version**.
- [ ] Có expected manifest hoặc nguồn kỳ vọng để không bỏ mất bản ghi chưa tới.
- [ ] Tách **physical deliveries, distinct logical IDs, comparable IDs** và expected IDs.
- [ ] Dữ liệu NULL/invalid/unknown được báo rõ, không mặc định PASS.
- [ ] Accuracy sử dụng **authoritative reference độc lập**, có coverage.
- [ ] Consistency kiểm tra quan hệ nghiệp vụ, không thay validity/accuracy.
- [ ] Uniqueness có chính sách replay/conflict, không dùng DISTINCT che lỗi.
- [ ] Timeliness theo **deadline và cohort maturity**, không chỉ trên những ID đã đến.
- [ ] Đã định nghĩa các trường hợp **NOT_APPLICABLE, PENDING, ERROR_EVALUATING**.
- [ ] Dimension scores là tỷ lệ 0–100 có **số mẫu** và trạng thái.
- [ ] Use-case weights **không âm, cộng 1**, có owner/approval/version.
- [ ] Không gộp dimension NULL rồi tự renormalize khi chưa có policy.
- [ ] Hard gates và permission/governance gates **độc lập** với weighted score.
- [ ] Dashboard hiển thị **score, gate result, reason, evidence coverage và owner**.
- [ ] Có xu hướng theo source, tenant, period, segment và cùng policy version.
- [ ] Khi policy đổi, có khả năng **restated historical scoring**.
- [ ] Có SLI/SLO và error budget tách biệt với critical zero-tolerance rules.
- [ ] Có incident runbook, quarantine/correction, audit và replay idempotent.
- [ ] SQL và Java đã có golden tests cho mọi mẫu số, trạng thái và ngưỡng.
- [ ] Báo cáo không tuyên bố “chất lượng đạt” chỉ vì điểm tổng cao.
- [ ] Xem xét đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## Ghi nhớ

- **Scorecard tốt đo từng chiều, gắn đúng mẫu số và bằng chứng.** Cùng bộ đơn hàng có completeness 9/10, validity 9/10, accuracy 6/7, consistency 8/9, uniqueness 8/9 và timeliness 8/10.
- **Điểm tổng là kết quả của policy theo use case.** Ví dụ Finance ≈87,88, Exploratory ≈85,35 trên cùng dữ liệu; không so hai điểm như một bảng xếp hạng chung.
- **Hard gate quan trọng hơn điểm trung bình** với CDE có tác động lớn. Một score cao không xóa được duplicate key, mismatch tài chính, missing expected order hoặc vi phạm quyền dữ liệu.
- **UNKNOWN không là PASS.** Coverage, manifest, source of truth và denominator=0 phải được báo riêng; dữ liệu chưa kiểm chứng không tự đạt 100%.
- PostgreSQL và Java 17 có thể tính score, nhưng vận hành DATA_QUALITY cần **policy/version, lineage, SLO, monitoring, correction, audit, quyền sử dụng và kiểm soát đủ sáu chiều chất lượng**.
