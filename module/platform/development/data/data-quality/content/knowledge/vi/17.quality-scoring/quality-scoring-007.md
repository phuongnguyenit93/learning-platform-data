# So sánh điểm giữa các kỳ khi tập quy tắc thay đổi

## Mục tiêu bài học

Trong module **DATA_QUALITY**, tổ chức thường tổng hợp các phép kiểm tra dữ liệu thành một **điểm chất lượng** để giám sát bảng, nguồn và pipeline theo ngày, tuần hoặc đợt phát hành. Điểm giúp theo dõi xu hướng, nhưng có một rủi ro lớn: **điểm của hai kỳ có thể không so sánh trực tiếp được nếu tập quy tắc, trọng số, ngưỡng, phạm vi áp dụng hoặc cách xử lý dữ liệu thiếu đã thay đổi**.

Ví dụ, ngày 09/12 một bộ quy tắc chấm **90/100**, sang ngày 10/12 chuyển sang quy tắc mới và điểm còn **82,5/100**. Không thể lập tức nói chất lượng dữ liệu “giảm 7,5 điểm” theo nghĩa dữ liệu đã xấu tương ứng. Một phần chênh lệch có thể do **thêm kiểm tra tính duy nhất**, **siết ngưỡng kịp thời** hoặc **phân bổ lại trọng số**. Muốn hiểu thay đổi, phải kiểm soát cả **dữ liệu được chấm** lẫn **hệ thống đo lường**.

Bài thuộc chương **Chấm điểm chất lượng**, chủ đề **“So sánh điểm giữa các kỳ khi tập quy tắc thay đổi”**. Người học sẽ thực hành một phương pháp **chấm lại cùng snapshot theo phiên bản quy tắc cố định** (*fixed-policy replay / bridge comparison*), xây metric đúng grain và thiết kế quality gate không để điểm tổng che những lỗi nghiêm trọng.

Sau bài, người học có thể:

1. Nhận diện các điều kiện để hai điểm chất lượng **có thể so sánh**: cùng population, grain, eligibility, rule semantics, denominator và thời điểm quan sát.
2. Phân biệt **điểm chính thức theo phiên bản có hiệu lực** với **điểm chấm lại để so sánh**, không ghi đè lịch sử.
3. Tính chênh lệch **điểm quan sát**, **tác động đổi quy tắc trên kỳ gốc** và **biến động giữa các kỳ theo quy tắc cố định**.
4. Phân biệt đổi **trọng số**, thêm/bỏ rule, siết ngưỡng, đổi định nghĩa lỗi và thay đổi cách xử lý `NOT_APPLICABLE`, `UNKNOWN`.
5. Dùng **PostgreSQL** và **Java 17+** tạo báo cáo có thể tái lập về điểm số, rule failures, quality gate và tác động chính sách.
6. Thiết kế giám sát, phê duyệt chính sách, replay, kiểm toán và truyền đạt kết quả không gây hiểu nhầm cho consumer.

## 1. Điểm chất lượng là một phép đo có phiên bản

Một hệ thống **data quality scoring** chuyển kết quả các phép kiểm tra thành chỉ số có thang đo quy định. Ví dụ bốn rule chấm từ 0 đến 100:

| Quy tắc | Việc kiểm tra | Trọng số v1 |
| --- | --- | ---: |
| **COMPLETENESS** | Mã khách bắt buộc có mặt. | 40 |
| **VALIDITY** | Giá trị tiền có miền hợp lệ. | 30 |
| **REFERENCE** | Mã sản phẩm đã được kiểm tra tham chiếu. | 20 |
| **TIMELINESS** | Sự kiện tới trong 30 phút từ event time. | 10 |
| **Tổng** | | **100** |

Với mỗi record \(i\), ký hiệu \(x_{ir}\in\{0,1\}\) là kết quả **PASS/FAIL** của rule \(r\), và \(w_r\) là trọng số:

\[
S_i^{(v)}=\sum_{r\in R_v}w_r^{(v)}x_{ir}^{(v)},
\quad\sum_{r\in R_v}w_r^{(v)}=100.
\]

Điểm tổng cho kỳ \(t\) có \(N_t\) record đủ điều kiện được chấm:

\[
Q_{t,v}=\frac{\sum_{i\in E_t}S_i^{(v)}}{|E_t|}.
\]

Ở đây:

- \(t\): kỳ dữ liệu nghiệp vụ, ví dụ ngày 09/12.
- \(v\): phiên bản bộ quy tắc/trọng số/ngưỡng.
- \(E_t\): tập bản ghi đủ điều kiện **trong snapshot đã chốt**.
- \(S_i^{(v)}\): điểm record theo rule set \(v\).
- \(Q_{t,v}\): điểm trung bình của tập theo cùng chính sách \(v\).

**Điểm này là công thức quy ước, không phải xác suất dữ liệu chính xác**. Ví dụ \(Q=90\) không nghĩa là 90% giá trị đúng ngoài đời hoặc 90% bản ghi đạt quality gate. Muốn nói 90% bản ghi PASS, phải đo riêng **tỷ lệ bản ghi PASS** trên đúng mẫu số.

### 1.1. Những thành phần cần có phiên bản

| Thành phần | Ví dụ | Ảnh hưởng lên phép so sánh |
| --- | --- | --- |
| `rule_set_version` | `v1`, `v2` | Bộ rule nào được chạy. |
| `rule_id / rule_logic_version` | `TIMELINESS@2` | Hàm kiểm tra có thay đổi không? |
| `weight_points` | 40 → 25 | Thay đổi đóng góp dù cùng tỷ lệ PASS. |
| `threshold / comparator` | 30 → 15 phút | Cùng record có thể đổi PASS thành FAIL. |
| `applicability / eligibility` | Chỉ đơn `PAID` hay mọi đơn | Mẫu số so sánh có thể đổi. |
| `severity / criticality` | WARN → BLOCK | Gate đổi ngay cả khi score không đổi. |
| `null / unknown policy` | NULL = FAIL hay HOLD | Điểm và số lượng chấm được đổi. |
| `reference_snapshot` | Danh mục khóa/địa chỉ version | Cùng raw record có thể ra kết quả mới. |
| `source_snapshot / as_of` | Tập event đã nhận trước mốc cố định | Tránh dùng sự kiện đến trong tương lai. |
| `scoring_aggregation` | Trung bình theo row hay theo nguồn | Tỷ trọng nhóm và ý nghĩa chỉ số đổi. |
| `effective_from/to` | Khoảng có hiệu lực nghiệp vụ | Biết kết quả nào là **chính thức**. |

**Chỉ lưu `score=82.5` mà không có rule set, input snapshot, denominator và source lineage là chưa đủ để giải thích hoặc kiểm toán.**

### 1.2. Điểm tổng có thể che lỗi critical

Một bản ghi đạt **80 điểm** vẫn có thể bị **BLOCK** nếu 20 điểm bị mất do **REFERENCE** là rule không được phép vi phạm; một bản ghi 90 điểm chỉ trượt **TIMELINESS** có thể là **WARN**.

Do đó nên tách:

1. **Score:** chỉ báo theo trọng số.
2. **Rule findings:** lý do và bằng chứng PASS/FAIL/UNKNOWN.
3. **Gate:** quyết định `PASS/WARN/HOLD/BLOCK` theo nghĩa vụ consumer.
4. **Readiness:** sản phẩm có đầy đủ nguồn, đạt deadline và đã publish chưa?

**Không dùng `score >= 80` làm điều kiện đủ để công bố** nếu còn bất kỳ hard rule bắt buộc chưa đạt.

## 2. Khi nào hai điểm giữa các kỳ so sánh được?

Một phép so sánh có ý nghĩa cần trả lời tối thiểu:

- Cùng loại sản phẩm dữ liệu và **ngữ cảnh consumer** hay không?
- Kỳ trước/sau có cùng **grain** — event, bản ghi nghiệp vụ, snapshot khách hàng — hay không?
- Tập được chấm có bao gồm toàn bộ nguồn/tenant/channel bắt buộc không?
- Cùng định nghĩa **đủ điều kiện**, status, timezone và business date?
- Có đầy đủ manifest và **đủ bằng chứng** rằng snapshot của cả hai kỳ đã chốt?
- Rule logic, trọng số và điều kiện PASS/FAIL/NOT_APPLICABLE giống nhau?
- Nguồn tham chiếu và normalization có cùng phiên bản hoặc được đánh giá lại minh bạch?
- Điểm được tính từ cùng công thức aggregate và cách xử lý unknown?

Nếu **một trong các điều kiện quan trọng chưa rõ**, phép trừ hai điểm chỉ là **chênh lệch số**, chưa phải bằng chứng chất lượng thay đổi.

### 2.1. Các kiểu thay đổi cần phân loại

| Thay đổi | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Thêm rule** | v2 bổ sung uniqueness | Điểm mới có thang đánh giá chặt hơn. |
| **Bỏ rule** | Bỏ kiểm tra tồn tại product key | Điểm tăng giả vì không còn phát hiện lỗi. |
| **Đổi trọng số** | Completeness 40 → 25 | Cùng một lỗi mất ít điểm hơn. |
| **Đổi threshold** | Timeliness ≤30 → ≤15 phút | Cùng event đổi PASS/FAIL. |
| **Đổi comparator** | `>` thay bằng `>=` | Record đúng ranh giới bị phân loại khác. |
| **Đổi eligibility** | Từ `PAID` sang mọi trạng thái | Mẫu số và cấu trúc người được chấm đổi. |
| **Đổi cách định nghĩa NULL** | `UNKNOWN` trước PASS, nay HOLD | Chỉ số phản ánh cả thay đổi đo lường. |
| **Đổi join reference** | Từ mapping hiện tại sang temporal as-of | Kết quả tham chiếu hồi tố thay đổi. |
| **Đổi source coverage** | Thêm feed PARTNER vào sản phẩm | Cơ cấu nhóm và khả năng lỗi thay đổi. |
| **Đổi cách aggregate** | Mean per record thành mean per feed | Hai score không còn cùng ý nghĩa. |

Một **rule set version** nên bao gồm cả ngữ nghĩa đo lường và chính sách gate. Đổi một dòng mô tả nhưng không đổi logic có thể là bản chỉnh tài liệu; thay đổi ý nghĩa kết quả phải có **version, phê duyệt, impact analysis** và kiểm thử.

## 3. Ba cách so sánh thường gặp

### 3.1. So điểm chính thức của từng kỳ: tiện nhưng dễ sai

Giả sử:

- Ngày 09/12 dùng `v1`: **90,00**.
- Ngày 10/12 dùng `v2`: **82,50**.

Chênh lệch hiển thị:

\[
Q_{10,v2}-Q_{09,v1}=82,50-90,00=-7,50\ \text{điểm}.
\]

Con số **−7,50 điểm chất lượng** là đúng về số học, **nhưng trộn hai thay đổi**:

1. Dữ liệu hoặc cách thu thập qua hai kỳ khác nhau.
2. Chính sách đo lường thay đổi từ v1 sang v2.

**Không được kết luận toàn bộ −7,50 là suy giảm chất lượng dữ liệu** nếu chưa có phép đo so sánh cố định.

### 3.2. Chấm lại kỳ gốc bằng quy tắc mới (*fixed-policy bridge*)

Giữ nguyên input của ngày 09/12 nhưng chấm thêm **v2** trên snapshot đó:

- `Q_{09,v1}=90,00`: điểm **chính thức** ngày 09.
- `Q_{09,v2}=85,50`: **shadow replay** ngày 09 theo v2.
- `Q_{10,v2}=82,50`: điểm **chính thức** ngày 10.

Khi đó:

\[
\underbrace{Q_{10,v2}-Q_{09,v1}}_{-7,50}
=
\underbrace{Q_{09,v2}-Q_{09,v1}}_{\text{đổi quy tắc trên kỳ gốc}: -4,50}
+
\underbrace{Q_{10,v2}-Q_{09,v2}}_{\text{khác biệt giữa kỳ dưới v2}: -3,00}.
\]

Kết luận được phép:

- **−4,50 điểm**: chính dữ liệu/snapshot ngày 09 bị chấm thấp hơn khi chuyển từ v1 sang v2.
- **−3,00 điểm**: chênh lệch **giữa hai tập dữ liệu được chấm cùng v2**.
- **−7,50 điểm**: chênh lệch điểm chính thức khác phiên bản, **không** nên dùng riêng để mô tả data-quality trend.

**Quan trọng:** \(−3,00\) là **thay đổi đo được theo cùng rule set**, không tự chứng minh nhân quả rằng quy trình nghiệp vụ xấu đi. Population mix, source coverage, cohort, thay đổi reference và late arrivals vẫn có thể ảnh hưởng.

### 3.3. Có một “đường đi” khác; phân rã không mặc nhiên độc nhất

Nếu replay **ngày 10 theo v1**:

- `Q_{09,v1}=90,00`.
- `Q_{10,v1}=90,00` (replay).
- `Q_{10,v2}=82,50`.

Ta có:

\[
Q_{10,v2}-Q_{09,v1}
=
(Q_{10,v1}-Q_{09,v1})
+
(Q_{10,v2}-Q_{10,v1})
=0,00+(-7,50).
\]

Cả hai cách phân rã đều đúng **đại số**, nhưng gán phần thay đổi vào “policy effect” và “period effect” khác nhau vì **quy tắc và dữ liệu có tương tác**.

Hãy công bố rõ **bridge convention** đã chọn. Nếu cần phân tích công bằng hơn, có thể trình bày **cả hai đường**, trung bình hóa thành phần theo một quy ước được phê duyệt, hoặc dùng phân rã thống kê phù hợp. **Đừng coi một con số gắn nhãn “tác động chính sách” là kết quả nhân quả tuyệt đối.**

~~~mermaid
flowchart TD
    A["09/12 với v1 — OFFICIAL: 90,00"] -->|"Đổi quy tắc trên kỳ 09: −4,50"| B["09/12 với v2 — SHADOW: 85,50"]
    B -->|"Hai kỳ cùng v2: −3,00"| C["10/12 với v2 — OFFICIAL: 82,50"]
    A -->|"Hai kỳ cùng v1: 0,00"| D["10/12 với v1 — SHADOW: 90,00"]
    D -->|"Đổi quy tắc trên kỳ 10: −7,50"| C
~~~

## 4. Chọn chế độ so sánh theo mục đích

| Câu hỏi | Cách đo phù hợp | Điều kiện |
| --- | --- | --- |
| “Điểm chính thức của từng ngày là bao nhiêu?” | `Q_{t,official_version}` | Gắn version và cảnh báo break in series. |
| “Dữ liệu thay đổi ra sao nếu giữ v2 cố định?” | `Q_{t,v2}` cho mọi kỳ | Re-evaluate trên snapshot lịch sử hợp lệ. |
| “Chính sách mới phạt nặng hơn ở kỳ cũ bao nhiêu?” | `Q_{old,v2}-Q_{old,v1}` | Cùng raw/snapshot, đủ features để chấm v2. |
| “Tác động của thay đổi chính sách trên kỳ mới?” | `Q_{new,v2}-Q_{new,v1}` | Chạy shadow v1 trên kỳ mới. |
| “Điểm cao có nghĩa bao nhiêu record an toàn?” | `record_gate_pass_pct`, hard violations | Không suy từ score mean. |
| “Điểm thay vì chấm sai do mất nguồn?” | Manifest coverage, expected counts, HOLD | Không chấm 0 hoặc PASS cho nguồn không tới. |
| “Một rule mới tốt hơn hay chỉ phát hiện nhiều lỗi hơn?” | Per-rule fail rate, review/false alarms, downstream evidence | Validation độc lập, rule version. |

**Một chuỗi biểu đồ duy nhất** nên hiển thị rõ ngày chuyển policy; tốt hơn, trình bày **official score** và **comparable replay series** thành hai đường riêng, không nối liền các mốc khác policy như thể thang đo không đổi.

## 5. Chấm điểm không được che trạng thái UNKNOWN và NOT_APPLICABLE

### 5.1. Bốn trạng thái rule nên lưu riêng

| Trạng thái | Ý nghĩa | Cách xử lý minh họa |
| --- | --- | --- |
| **PASS** | Có đủ bằng chứng, đáp ứng logic rule. | Nhận trọng số nếu scoring binary. |
| **FAIL** | Có đủ bằng chứng, vi phạm rule. | Nhận 0 điểm của rule; gắn severity. |
| **UNKNOWN** | Không đủ dữ liệu hoặc reference để kết luận. | **HOLD**, score toàn record có thể để NULL. |
| **NOT_APPLICABLE** | Theo contract, rule không áp dụng cho record. | Tách mẫu số/eligibility; không tự coi FAIL. |

Ví dụ, kiểm tra `refund_amount >= 0` có thể không áp dụng cho đơn chưa phát sinh refund. Nếu v1 loại N/A khỏi mẫu số nhưng v2 coi N/A = FAIL, score có thể giảm mạnh **chỉ vì đổi cách xử lý N/A**.

Hai sai lầm cần tránh:

- **UNKNOWN → PASS:** che nguồn reference thiếu hoặc trường input chưa nhận.
- **UNKNOWN → FAIL:** biến thiếu bằng chứng thành lỗi đã xác minh, khiến số điểm giảm theo lượng dữ liệu đến chậm.

Trong fixture SQL dưới đây, mọi trường để đánh giá rule đều có đủ bằng chứng; riêng `customer_key=NULL` là **bằng chứng khách thiếu**, nên **COMPLETENESS=FAIL**, không phải UNKNOWN. `product_fk_verified=false` là kết quả kiểm tra tham chiếu không đạt, không phải chưa kiểm tra.

### 5.2. Khi rule có điều kiện áp dụng

Một công thức thường gặp cho record chỉ có các rule applicable:

\[
S_i=100\cdot
\frac{\sum_{r\in A_i}w_rx_{ir}}
     {\sum_{r\in A_i}w_r},
\]

với \(A_i\) là tập rule **applicable và đã có kết quả**, nếu tổng trọng số dương.

Công thức này có thể hữu ích nhưng cũng **thay đổi mẫu số điểm theo record**. Nếu v2 thêm rule chỉ áp dụng cho đơn trả trước, rồi một cohort có nhiều đơn trả trước hơn, score tổng bị ảnh hưởng bởi **cơ cấu applicability**, ngay cả khi pass rate trong từng nhóm không đổi.

Yêu cầu vận hành:

1. Phân biệt **NOT_APPLICABLE** với UNKNOWN.
2. Báo cáo `applicable_rule_count`, `applicable_weight`, `unknown_weight` và `scorable_record_count`.
3. Quy định rõ cách renormalize, threshold và ý nghĩa score ở từng nhóm.
4. Không đưa record UNKNOWN vào mẫu số `AVG(score)` một cách im lặng nếu tập unknown thay đổi mạnh.
5. Có gate `HOLD` cho dữ liệu bắt buộc chưa đánh giá được.
6. Cân nhắc báo riêng score theo **cùng bộ rule giao nhau** khi việc so sánh bắt buộc.

Trong bài thực hành, tất cả record đều được chấm theo **trọn bộ rule của mỗi version** nên tổng weight mỗi version đều là **100**. Nhờ vậy phép phân tích chênh lệch không bị nhiễu bởi N/A.

### 5.3. Có thể sử dụng “common-core score” nhưng phải ghi rõ phạm vi

Một phương án khác: chỉ giữ các rule tồn tại và có **cùng semantics** ở cả v1/v2, rồi chấm cùng trọng số tham chiếu. Điều này có thể giúp so xu hướng cũ–mới khi không đủ dữ liệu để replay rule mới.

Nhưng nếu `TIMELINESS` đã đổi ngưỡng từ 30 xuống 15 phút, nó **không phải cùng semantics** dù giữ cùng `rule_id`. Cần nhận diện **rule logic version** và quyết định có đưa vào common-core hay không.

Common-core score chỉ đo **phần chất lượng chung**, **không đại diện toàn bộ bộ tiêu chí mới**. Không được quảng bá một điểm common-core là “điểm v2” khi v2 có thêm uniqueness.

## 6. Thực hành PostgreSQL: hai kỳ, hai bộ quy tắc

Dữ liệu và chính sách hoàn toàn **giả định**; các con số sau không phải SLA của doanh nghiệp thực. Sử dụng **PostgreSQL trong cùng một session**, chạy theo thứ tự.

Bối cảnh:

- Hai kỳ: **09/12/2026** và **10/12/2026**, ngày nghiệp vụ theo múi giờ `Asia/Ho_Chi_Minh`.
- Mỗi kỳ có **10 event IDs duy nhất** theo manifest đã chốt.
- Cùng `tenant=A`, `source=WEB`, `currency=VND`, cùng grain **một sự kiện đơn hàng**.
- Có một cặp event trong mỗi ngày chia sẻ **cùng `order_key`**: rule uniqueness v2 sẽ tính **cả hai event là FAIL**.
- Phiên bản `v1` có hiệu lực trước 10/12; `v2` từ 10/12 00:00 giờ Việt Nam.
- Chấm điểm theo **event_at**, không dựa vào thời gian replay; mỗi phiên bản có trọng số tổng 100.
- Quyết định `BLOCK` riêng khi các rule **COMPLETENESS, VALIDITY, REFERENCE** fail; v2 bổ sung **UNIQUENESS** là hard rule; TIMELINESS chỉ phát `WARN`.
- Tất cả event và manifest đã được nhận trước **snapshot quan sát 11/12/2026 09:00 giờ Việt Nam**.

### 6.1. Tạo bảng dữ liệu gốc có bằng chứng kiểm tra

~~~sql
CREATE TEMP TABLE dq_events (
    period_date date NOT NULL,
    event_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    order_key text NOT NULL,
    customer_key text,
    amount_vnd numeric(18,0),
    product_fk_verified boolean,
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    PRIMARY KEY (period_date, event_id),
    CHECK (ingested_at >= event_at)
);

WITH seeds (
    period_date, event_id, order_key, customer_key,
    amount_vnd, product_fk_verified, lag_minutes
) AS (
    VALUES
        (DATE '2026-12-09','E09-001','ORD09-001','C101', 100000,true,  5),
        (DATE '2026-12-09','E09-002','ORD09-002','C102', 200000,true, 12),
        (DATE '2026-12-09','E09-003','ORD09-003','C103', 300000,true, 20),
        (DATE '2026-12-09','E09-004','ORD09-004','C104', 400000,true, 27),
        (DATE '2026-12-09','E09-005','ORD09-005','C105', 500000,true, 34),
        (DATE '2026-12-09','E09-006','ORD09-006',NULL,   600000,true, 12),
        (DATE '2026-12-09','E09-007','ORD09-007','C107',      0,true,  5),
        (DATE '2026-12-09','E09-008','ORD09-008','C108', 800000,false,14),
        (DATE '2026-12-09','E09-009','ORD09-009','C109', 900000,true, 10),
        (DATE '2026-12-09','E09-010','ORD09-009','C110',1000000,true, 10),

        (DATE '2026-12-10','E10-001','ORD10-001','C201', 100000,true,  8),
        (DATE '2026-12-10','E10-002','ORD10-002','C202', 200000,true, 12),
        (DATE '2026-12-10','E10-003','ORD10-003','C203', 300000,true, 17),
        (DATE '2026-12-10','E10-004','ORD10-004','C204', 400000,true, 26),
        (DATE '2026-12-10','E10-005','ORD10-005','C205', 500000,true, 39),
        (DATE '2026-12-10','E10-006','ORD10-006','C206', 600000,true, 10),
        (DATE '2026-12-10','E10-007','ORD10-007',NULL,   700000,true, 18),
        (DATE '2026-12-10','E10-008','ORD10-008','C208',      0,true, 25),
        (DATE '2026-12-10','E10-009','ORD10-009','C209', 900000,false,10),
        (DATE '2026-12-10','E10-010','ORD10-009','C210',1000000,true, 11)
)
INSERT INTO dq_events (
    period_date, event_id, tenant_id, source_system,
    order_key, customer_key, amount_vnd, product_fk_verified,
    event_at, ingested_at
)
SELECT
    s.period_date, s.event_id, 'A', 'WEB',
    s.order_key, s.customer_key, s.amount_vnd, s.product_fk_verified,
    (s.period_date::timestamp + INTERVAL '8 hours')
        AT TIME ZONE 'Asia/Ho_Chi_Minh',
    (
        (s.period_date::timestamp + INTERVAL '8 hours')
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) + s.lag_minutes * INTERVAL '1 minute'
FROM seeds s;
~~~

**Giả định quan trọng:** `product_fk_verified` là kết quả đối soát tham chiếu đã có bằng chứng từ một bước upstream độc lập: `true` nghĩa là đã chứng thực khóa tồn tại, `false` nghĩa là kiểm tra không đạt. Trong sản xuất, trạng thái “chưa kiểm tra/registry unavailable” nên là **UNKNOWN/HOLD**, không tự biến thành `false`.

Bảng raw giữ cả `customer_key=NULL` và `amount_vnd=0` để cho rule đánh giá; **không loại hai loại bản ghi này trước khi tính mẫu số**.

### 6.2. Chốt manifest và snapshot đầu vào

~~~sql
CREATE TEMP TABLE dq_source_manifests (
    period_date date PRIMARY KEY,
    expected_unique_events integer NOT NULL
        CHECK (expected_unique_events >= 0),
    finalized_at timestamptz NOT NULL,
    manifest_version text NOT NULL
);

INSERT INTO dq_source_manifests VALUES
    (DATE '2026-12-09',10,
     TIMESTAMPTZ '2026-12-10 07:00+07','manifest-v1'),
    (DATE '2026-12-10',10,
     TIMESTAMPTZ '2026-12-11 07:00+07','manifest-v1');

-- Snapshot as-of đã chốt: không tính dữ liệu đến sau mốc này.
SELECT
    e.period_date,
    COUNT(*) AS raw_event_rows,
    COUNT(DISTINCT e.event_id) AS distinct_event_ids,
    m.expected_unique_events,
    m.manifest_version,
    CASE
        WHEN m.finalized_at
             > TIMESTAMPTZ '2026-12-11 09:00+07'
            THEN 'MANIFEST_NOT_VISIBLE_AS_OF'
        WHEN COUNT(DISTINCT e.event_id) = m.expected_unique_events
         AND COUNT(*) = COUNT(DISTINCT e.event_id)
            THEN 'COMPLETE_FOR_FIXTURE'
        ELSE 'COUNT_NOT_RECONCILED'
    END AS snapshot_state
FROM dq_events e
JOIN dq_source_manifests m
  ON m.period_date = e.period_date
WHERE e.ingested_at
      <= TIMESTAMPTZ '2026-12-11 09:00+07'
GROUP BY
    e.period_date, m.expected_unique_events,
    m.manifest_version, m.finalized_at
ORDER BY e.period_date;
~~~

Kết quả **hai kỳ đều 10 raw event rows / 10 distinct event IDs / expected=10**, trạng thái `COMPLETE_FOR_FIXTURE`.

Ở production, **phải bắt đầu từ danh sách partition/manifest bắt buộc**, sau đó LEFT JOIN số đã nhận để không làm biến mất một kỳ có **0 event**. Truy vấn ngắn trên fixture ở đây có đủ cả hai kỳ và primary key bảo đảm event ID duy nhất; nó **không thay thế** kiểm tra source-finalization, row count/retraction, tính toàn vẹn manifest và sự kiện đến muộn của hệ thống thật.

### 6.3. Phiên bản policy và rule weights có kiểm soát

~~~sql
CREATE TEMP TABLE dq_rule_sets (
    rule_set_version text PRIMARY KEY,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    approved_at timestamptz NOT NULL,
    change_ref text NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO dq_rule_sets VALUES
    ('v1','2026-12-01 00:00+07','2026-12-10 00:00+07',
     '2026-11-30 15:00+07','DQ-POLICY-101'),
    ('v2','2026-12-10 00:00+07',NULL,
     '2026-12-09 17:00+07','DQ-POLICY-102');

CREATE TEMP TABLE dq_rule_weights (
    rule_set_version text NOT NULL
        REFERENCES dq_rule_sets(rule_set_version),
    rule_id text NOT NULL CHECK (
        rule_id IN (
            'COMPLETENESS','VALIDITY','REFERENCE',
            'TIMELINESS','UNIQUENESS'
        )
    ),
    weight_points numeric(8,2) NOT NULL
        CHECK (weight_points > 0),
    max_lag_minutes integer,
    is_blocking boolean NOT NULL,
    PRIMARY KEY (rule_set_version, rule_id),
    CHECK (
        (rule_id = 'TIMELINESS'
         AND max_lag_minutes IS NOT NULL
         AND max_lag_minutes >= 0)
        OR
        (rule_id <> 'TIMELINESS' AND max_lag_minutes IS NULL)
    )
);

INSERT INTO dq_rule_weights VALUES
    ('v1','COMPLETENESS',40,NULL,true),
    ('v1','VALIDITY',    30,NULL,true),
    ('v1','REFERENCE',   20,NULL,true),
    ('v1','TIMELINESS',  10,  30,false),

    ('v2','COMPLETENESS',25,NULL,true),
    ('v2','VALIDITY',    25,NULL,true),
    ('v2','REFERENCE',   20,NULL,true),
    ('v2','TIMELINESS',  15,  15,false),
    ('v2','UNIQUENESS',  15,NULL,true);

-- Cấu hình bắt buộc tổng trọng số đúng 100.
SELECT
    rule_set_version,
    COUNT(*) AS enabled_rules,
    SUM(weight_points) AS total_weight,
    CASE
        WHEN SUM(weight_points) = 100
            THEN 'CONFIG_PASS'
        ELSE 'CONFIG_BLOCK'
    END AS config_state
FROM dq_rule_weights
GROUP BY rule_set_version
ORDER BY rule_set_version;
~~~

Kết quả: `v1 = 4 rule / 100 điểm` và `v2 = 5 rule / 100 điểm`.

**Không chỉ kiểm tra tổng 100:** production còn phải xác thực danh sách rule bắt buộc, version code/rule logic, tham số ngưỡng, hiệu lực, scope, quyền phê duyệt, chồng lấn policy và độ đầy đủ reference. Một cấu hình thiếu rule nhưng phân bổ lại trọng số cho đủ 100 **không phải** cấu hình hợp lệ.

### 6.4. Tạo feature có thể dùng chung khi replay

~~~sql
CREATE TEMP VIEW dq_event_features AS
SELECT
    e.*,
    COUNT(*) OVER (
        PARTITION BY e.period_date, e.tenant_id, e.order_key
    ) AS order_key_instances,
    EXTRACT(
        EPOCH FROM (e.ingested_at - e.event_at)
    ) / 60.0 AS latency_minutes
FROM dq_events e;

SELECT
    period_date,
    COUNT(*) AS event_count,
    COUNT(*) FILTER (WHERE order_key_instances > 1)
        AS events_with_duplicate_order_key,
    COUNT(*) FILTER (
        WHERE customer_key IS NULL
           OR BTRIM(customer_key) = ''
    ) AS incomplete_customer_events,
    COUNT(*) FILTER (WHERE amount_vnd <= 0)
        AS invalid_amount_events,
    COUNT(*) FILTER (WHERE product_fk_verified IS FALSE)
        AS invalid_product_reference_events
FROM dq_event_features
GROUP BY period_date
ORDER BY period_date;
~~~

Mỗi ngày có **10 events**, **2 events chia sẻ order_key**, **1 thiếu customer_key**, **1 amount không hợp lệ** và **1 product FK không đạt**. Rule uniqueness chấm theo **business key của một ngày và tenant**, không theo event ID; hai event khác ID nhưng trùng order key là hai **ứng viên vi phạm** trong fixture.

Trong production, phải xác định **grain và trạng thái** trước khi gọi trùng: một đơn có thể có nhiều CDC events hợp lệ. Bài giả định mỗi event là một order hiện hành duy nhất trong cùng snapshot; nếu không, cần chọn phiên bản event hiện hành theo contract trước khi áp uniqueness.

### 6.5. Đánh giá mọi event theo cả v1 và v2

Các nhánh `CASE` dưới đây là **triển khai có kiểm soát của năm rule ID đã biết**, không thực thi mã SQL động lấy từ bảng cấu hình. Đó là lựa chọn an toàn và dễ kiểm thử hơn việc lưu raw SQL trong metadata rồi nối chuỗi để chạy.

~~~sql
CREATE TEMP VIEW dq_rule_outcomes AS
SELECT
    f.period_date,
    f.event_id,
    f.tenant_id,
    f.source_system,
    f.event_at,
    w.rule_set_version,
    w.rule_id,
    w.weight_points,
    w.is_blocking,
    w.max_lag_minutes,
    CASE w.rule_id
        WHEN 'COMPLETENESS' THEN
            NULLIF(BTRIM(f.customer_key), '') IS NOT NULL
        WHEN 'VALIDITY' THEN
            f.amount_vnd > 0
        WHEN 'REFERENCE' THEN
            f.product_fk_verified
        WHEN 'TIMELINESS' THEN
            f.latency_minutes >= 0
            AND f.latency_minutes <= w.max_lag_minutes
        WHEN 'UNIQUENESS' THEN
            f.order_key_instances = 1
        ELSE NULL
    END AS rule_pass
FROM dq_event_features f
CROSS JOIN dq_rule_weights w;
~~~

Mỗi event được chấm:

- **v1:** 4 rules, timeliness `<= 30 phút`, **không có uniqueness**.
- **v2:** 5 rules, timeliness `<= 15 phút`, có **uniqueness**.

Không lấy việc rule v2 không tồn tại ở v1 làm **v1 FAIL uniqueness**. Đó là **khác biệt chính sách**, không phải lỗi đã biết tại thời điểm v1.

### 6.6. Tổng hợp điểm record và gate độc lập

~~~sql
CREATE TEMP VIEW dq_scored_events AS
WITH grouped AS (
    SELECT
        period_date,
        event_id,
        rule_set_version,
        COUNT(*) AS evaluated_rule_count,
        SUM(weight_points) AS configured_weight,
        SUM(
            CASE WHEN rule_pass IS TRUE
                THEN weight_points ELSE 0::numeric END
        ) AS candidate_score,
        COUNT(*) FILTER (
            WHERE rule_pass IS NULL
        ) AS unknown_rules,
        COUNT(*) FILTER (
            WHERE rule_pass IS FALSE AND is_blocking
        ) AS blocking_failed_rules,
        COUNT(*) FILTER (
            WHERE rule_pass IS FALSE AND NOT is_blocking
        ) AS warning_failed_rules
    FROM dq_rule_outcomes
    GROUP BY period_date, event_id, rule_set_version
)
SELECT
    g.*,
    CASE
        WHEN g.unknown_rules > 0
          OR g.configured_weight <> 100
            THEN NULL
        ELSE g.candidate_score
    END AS score_points,
    CASE
        WHEN g.unknown_rules > 0
          OR g.configured_weight <> 100
            THEN 'HOLD'
        WHEN g.blocking_failed_rules > 0
            THEN 'BLOCK'
        WHEN g.warning_failed_rules > 0
            THEN 'WARN'
        ELSE 'PASS'
    END AS record_gate,
    CASE
        WHEN f.event_at >= rs.valid_from
         AND (
             rs.valid_to IS NULL
             OR f.event_at < rs.valid_to
         )
            THEN 'OFFICIAL'
        ELSE 'SHADOW_REPLAY'
    END AS evaluation_mode
FROM grouped g
JOIN dq_event_features f
  ON f.period_date = g.period_date
 AND f.event_id = g.event_id
JOIN dq_rule_sets rs
  ON rs.rule_set_version = g.rule_set_version;
~~~

**Thiết kế chống sai lệch:**

- `UNKNOWN` không tự biến thành 0/FAIL hay 100/PASS; record **HOLD**, score để **NULL**.
- Một rule critical FAIL khiến gate **BLOCK** dù điểm còn cao.
- Với cấu hình v1/v2, mỗi event có `configured_weight=100`; không có N/A trong fixture.
- `OFFICIAL` được xác định theo **event_at và khoảng hiệu lực policy**. `SHADOW_REPLAY` là phép tính hồi cứu **không thay kết quả chính thức**.
- Nếu code/feature logic v2 chưa được triển khai ở ngày cũ, replay phải dùng **đủ input lịch sử đáng tin** và ghi `SHADOW_UNAVAILABLE` nếu không đủ, không tạo điểm ước đoán.

### 6.7. Chạy bảng điểm theo kỳ × phiên bản

~~~sql
SELECT
    period_date,
    rule_set_version,
    evaluation_mode,
    COUNT(*) AS event_count,
    ROUND(AVG(score_points), 2) AS average_score,
    COUNT(*) FILTER (WHERE score_points IS NULL)
        AS unscorable_events,
    COUNT(*) FILTER (WHERE record_gate = 'PASS')
        AS pass_events,
    COUNT(*) FILTER (WHERE record_gate = 'WARN')
        AS warn_events,
    COUNT(*) FILTER (WHERE record_gate = 'BLOCK')
        AS block_events,
    COUNT(*) FILTER (WHERE record_gate = 'HOLD')
        AS hold_events
FROM dq_scored_events
GROUP BY period_date, rule_set_version, evaluation_mode
ORDER BY period_date, rule_set_version;
~~~

Kết quả tham chiếu:

| Ngày | Policy | Chế độ | Events | Score TB | PASS | WARN | BLOCK | HOLD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **09/12** | **v1** | OFFICIAL | 10 | **90,00** | 6 | 1 | 3 | 0 |
| **09/12** | **v2** | SHADOW_REPLAY | 10 | **85,50** | 2 | 3 | 5 | 0 |
| **10/12** | **v1** | SHADOW_REPLAY | 10 | **90,00** | 6 | 1 | 3 | 0 |
| **10/12** | **v2** | OFFICIAL | 10 | **82,50** | 3 | 3 | 4 | 0 |

Lưu ý:

- Điểm trung bình v2 **giảm từ 85,50 xuống 82,50**, nhưng số record `PASS` lại **tăng từ 2 lên 3** và `BLOCK` giảm từ 5 xuống 4. Score và gate đo **hai thuộc tính khác nhau**.
- v1 cho cùng average 90 ở cả hai kỳ, nhưng **không có nghĩa** hai tập dữ liệu hoàn toàn giống nhau.
- Dữ liệu có hai event trùng order key mỗi ngày; v2 sẽ BLOCK cả hai, không tự xóa một event rồi chỉ chấm event còn lại.
- Trong hai kỳ có record hard failures, một sản phẩm yêu cầu **0 critical violation** vẫn phải BLOCK/partial publish có phê duyệt, dù average score cao.

### 6.8. Tại sao v2 chấm kỳ 09 thấp hơn v1?

Tính tỷ lệ fail và đóng góp điểm theo rule:

~~~sql
SELECT
    period_date,
    rule_set_version,
    rule_id,
    weight_points,
    COUNT(*) AS eligible_events,
    COUNT(*) FILTER (WHERE rule_pass IS TRUE) AS passed,
    COUNT(*) FILTER (WHERE rule_pass IS FALSE) AS failed,
    COUNT(*) FILTER (WHERE rule_pass IS NULL) AS unknown,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE rule_pass IS FALSE)
              / NULLIF(COUNT(*),0), 2
    ) AS fail_rate_pct,
    ROUND(
        SUM(
            CASE WHEN rule_pass IS TRUE
                THEN weight_points ELSE 0::numeric END
        ) / NULLIF(COUNT(*),0), 2
    ) AS contribution_to_average_score
FROM dq_rule_outcomes
GROUP BY
    period_date, rule_set_version, rule_id, weight_points
ORDER BY period_date, rule_set_version, rule_id;
~~~

Ở ngày **09/12**:

| Rule | v1: số FAIL / đóng góp TB | v2: số FAIL / đóng góp TB |
| --- | --- | --- |
| COMPLETENESS | 1 fail; **36,00** | 1 fail; **22,50** |
| VALIDITY | 1 fail; **27,00** | 1 fail; **22,50** |
| REFERENCE | 1 fail; **18,00** | 1 fail; **18,00** |
| TIMELINESS | 1 fail (ngưỡng 30 phút); **9,00** | 3 fail (ngưỡng 15 phút); **10,50** |
| UNIQUENESS | **Không có trong v1** | 2 fail; **12,00** |
| **Tổng** | **90,00** | **85,50** |

Cùng một nhóm 10 events, điểm bị ảnh hưởng bởi:

- Trọng số COMPLETENESS giảm 40 → 25, VALIDITY giảm 30 → 25.
- TIMELINESS tăng trọng số 10 → 15 **đồng thời** đổi ngưỡng 30 → 15 phút.
- Bổ sung UNIQUENESS với trọng số 15.
- REFERENCE giữ trọng số 20.

**Không diễn giải “TIMELINESS tốt lên vì đóng góp tăng 9 → 10,5”**: số event trượt thực tế đã tăng từ **1 lên 3**, nhưng rule mới được phân bổ **nhiều điểm hơn**. Đóng góp điểm là **trọng số × tỷ lệ PASS**, không tự đo chất lượng nội tại khi trọng số đổi.

Ở ngày 10/12, dưới **cùng v2**:

- COMPLETENESS: 1 fail cả hai kỳ.
- VALIDITY: 1 fail cả hai kỳ.
- REFERENCE: 1 fail cả hai kỳ.
- UNIQUENESS: 2 fail cả hai kỳ.
- **TIMELINESS: 3 fail → 5 fail**.

Vì chỉ khác hai kết quả timeliness trong nhóm 10 events, đóng góp trung bình của TIMELINESS giảm từ **10,50 xuống 7,50**, đúng bằng **−3,00 điểm** của comparable score. Đó là **phân tích nguyên nhân trong fixture**, không đủ để kết luận hệ thống thực có cùng nguyên nhân khi volume/seasonality/scope khác.

### 6.9. Tính bảng bridge thay vì trừ điểm chính thức trực tiếp

~~~sql
WITH averages AS (
    SELECT
        period_date,
        rule_set_version,
        AVG(score_points) AS mean_score
    FROM dq_scored_events
    GROUP BY period_date, rule_set_version
),
matrix AS (
    SELECT
        MAX(mean_score) FILTER (
            WHERE period_date = DATE '2026-12-09'
              AND rule_set_version = 'v1'
        ) AS old_period_v1,
        MAX(mean_score) FILTER (
            WHERE period_date = DATE '2026-12-09'
              AND rule_set_version = 'v2'
        ) AS old_period_v2,
        MAX(mean_score) FILTER (
            WHERE period_date = DATE '2026-12-10'
              AND rule_set_version = 'v1'
        ) AS new_period_v1,
        MAX(mean_score) FILTER (
            WHERE period_date = DATE '2026-12-10'
              AND rule_set_version = 'v2'
        ) AS new_period_v2
    FROM averages
)
SELECT
    ROUND(old_period_v1,2) AS old_official,
    ROUND(new_period_v2,2) AS new_official,
    ROUND(new_period_v2-old_period_v1,2)
        AS naive_official_change,
    ROUND(old_period_v2-old_period_v1,2)
        AS policy_effect_on_old_period,
    ROUND(new_period_v2-old_period_v2,2)
        AS period_change_under_fixed_v2,
    ROUND(new_period_v1-old_period_v1,2)
        AS period_change_under_fixed_v1,
    ROUND(new_period_v2-new_period_v1,2)
        AS policy_effect_on_new_period
FROM matrix;
~~~

Kết quả:

| Metric | Giá trị |
| --- | ---: |
| `old_official` | **90,00** |
| `new_official` | **82,50** |
| `naive_official_change` | **−7,50** |
| `policy_effect_on_old_period` | **−4,50** |
| `period_change_under_fixed_v2` | **−3,00** |
| `period_change_under_fixed_v1` | **0,00** |
| `policy_effect_on_new_period` | **−7,50** |

Kiểm tra tổng: **−4,50 + (−3,00) = −7,50**. Nhưng đường còn lại cũng đúng: **0,00 + (−7,50) = −7,50**. Cần ghi **bridge convention** trong báo cáo, không mô tả các thành phần như ước lượng nhân quả đã được chứng minh.

### 6.10. Record-level diff: xem cặp nào đổi vì rule

~~~sql
SELECT
    a.period_date,
    a.event_id,
    a.score_points AS v1_score,
    b.score_points AS v2_score,
    b.score_points - a.score_points AS delta_score,
    a.record_gate AS v1_gate,
    b.record_gate AS v2_gate
FROM dq_scored_events a
JOIN dq_scored_events b
  ON b.period_date = a.period_date
 AND b.event_id = a.event_id
WHERE a.rule_set_version = 'v1'
  AND b.rule_set_version = 'v2'
ORDER BY a.period_date, a.event_id;
~~~

Các điểm cần nhận xét:

- `E09-003` / `E09-004` có latency 20/27 phút: **v1 PASS timeliness**, **v2 FAIL**.
- `E09-005` latency 34 phút: fail timeliness ở **cả hai** version.
- `E09-009` / `E09-010` cùng order key: uniqueness **chỉ được chấm ở v2**, cả hai bị **BLOCK**.
- `E10-007` thiếu customer key: `COMPLETENESS=FAIL` và **BLOCK** ở cả hai.
- `E10-009` không đạt product reference **đồng thời** trùng order key: v2 có **hai hard failures** trên cùng record; chỉ đếm **một record BLOCK**.

Record-level diff rất hữu ích khi thay policy: không chỉ biết điểm trung bình thay đổi, mà còn biết **những event cụ thể nào bị đổi gate hoặc mất thêm điểm**. Cần bảo vệ PII và chỉ hiển thị record references theo quyền truy cập phù hợp.

## 7. Những gì fixed-policy replay có thể và không thể chứng minh

### 7.1. Ưu điểm

- Chấm **cùng kỳ dữ liệu** theo hai rule versions để đo thay đổi do cách đánh giá.
- So **hai kỳ** dưới một policy version cố định, giảm nhiễu từ rule changes.
- Phát hiện kỳ gốc từng “PASS” nhưng bị rule mới xác định lỗi chưa được kiểm tra.
- Đưa được bảng **per-rule fail rate**, **score contribution**, **gate changes** và **business impact**.
- Giúp phê duyệt ngưỡng và chuyển đổi dashboard có lịch sử.

### 7.2. Điều kiện để replay đáng tin

Replay chỉ nên chạy khi:

1. **Input snapshot bất biến** hoặc có content hash/revision, business date và as-of.
2. Có đủ **trường nguồn thô** để rule v2 áp dụng cho kỳ cũ. Nếu không có order key lịch sử, không thể chấm uniqueness v2 một cách đáng tin.
3. Reference data có **bản snapshot đúng thời điểm**; không tra danh mục hiện tại rồi gán kết quả hồi tố mà không ghi rõ.
4. Quy tắc normalization và field semantics của source cũ có thể tái lập.
5. Không có mất nguồn/manifest, event ID duplicate mâu thuẫn hoặc phiên bản CDC không được xử lý.
6. Các nhóm nguồn/tenant/kênh so sánh đủ giống hoặc được phân tích theo cohort.
7. Code scoring cùng release, có test và checksum của config, không dùng một bản không rõ provenance.
8. Output replay được gắn `SHADOW_REPLAY` và **không thay đổi official history**.

Nếu kỳ cũ không có dữ liệu cần thiết cho rule mới, **không được gán rule mới PASS** để tạo bridge. Hãy báo **NOT_REPLAYABLE / MISSING_HISTORICAL_EVIDENCE**, giữ chuỗi chính thức không tương đương và dùng common-core hoặc thu hẹp phạm vi so sánh với caveat.

### 7.3. Tránh **hindsight leakage**

Ví dụ một product key năm trước không tồn tại tại thời điểm event nhưng đã được thêm vào registry hôm nay. Nếu replay lấy registry hiện tại, `REFERENCE` có thể đổi FAIL thành PASS, khiến lịch sử trông tốt hơn dù **người dùng năm trước chưa có bằng chứng đó**.

Cần hai khái niệm:

- **Business effective time:** phiên bản tham chiếu đúng thời điểm nghiệp vụ.
- **Knowledge/ingestion as-of:** bằng chứng mà hệ thống có thể biết tại checkpoint.

Nếu mục tiêu là “chất lượng dữ liệu khi đã công bố năm trước”, không được dùng dữ liệu đến sau thời điểm công bố. Nếu mục tiêu là **backtesting hồi cứu với bằng chứng mới**, có thể dùng dữ liệu mới **nhưng phải ghi rõ khác mục đích**, không so lẫn với điểm chính thức cũ.

### 7.4. Population drift vẫn tồn tại dù policy cố định

Giữ v2 cố định giúp so cùng thước đo, nhưng hai kỳ có thể có:

- Số dòng khác nhau do thiếu feed hoặc mở thêm nguồn.
- Khách hàng mới/đơn bán sỉ nhiều hơn, có profile khác.
- Thay đổi mùa vụ, khuyến mại hoặc giờ hoạt động.
- Trạng thái đơn/loại sự kiện khác khiến rule applicability khác.
- Producer đổi schema hoặc country/currency.
- Tỷ lệ CDC retry và dữ liệu đến muộn khác nhau.

Vì vậy, bên cạnh score, phải theo dõi **population mix, manifest coverage, applicable denominator, raw vs canonical counts, reference version và timeliness**. Có thể so thêm điểm theo **cohort cố định**, sau đó tổng hợp theo một tập trọng số nhóm được phê duyệt.

## 8. Aggregation: đừng để quy mô nhóm hoặc trọng số bị đếm hai lần

### 8.1. Hai cách tổng hợp ra kết quả khác nhau

Giả sử:

| Feed | Record | Score TB |
| --- | ---: | ---: |
| WEB | 9.000 | 95 |
| STORE | 1.000 | 70 |

**Mean theo record**:

\[
Q_{\mathrm{record}}=
\frac{9.000\times95+1.000\times70}{10.000}
=92,50.
\]

**Mean theo feed (hai feed trọng số bằng nhau)**:

\[
Q_{\mathrm{feed}}=(95+70)/2=82,50.
\]

Cả hai có thể hữu ích, nhưng trả lời **câu hỏi khác nhau**. Đổi aggregation giữa hai kỳ có thể làm “điểm chung” thay đổi **10 điểm** dù không có record nào đổi chất lượng.

Cần lưu `aggregation_grain` và trọng số nhóm. Đối với cùng policy, dùng **tổng điểm / tổng record đủ điều kiện**, không lấy trung bình các tỷ lệ nhóm có cỡ mẫu chênh lệch trừ khi hợp đồng cố ý dùng feed-level weighting.

### 8.2. Chênh điểm do composition effect

Nếu WEB 95 điểm và STORE 70 điểm **giữ nguyên** nhưng tỷ trọng WEB giảm từ 90% xuống 50%, điểm theo record sẽ giảm từ **92,50 xuống 82,50** mà không có biến động điểm trong từng feed.

Điều này không phải lỗi công thức; nó nói **population mix đã đổi**. Muốn đánh giá “chất lượng nội tại trong các cohort” có thể dùng mix-adjusted score:

\[
Q^{\mathrm{fixed\ mix}}_t
=\sum_g \pi_g^{\mathrm{reference}}Q_{g,t}.
\]

Ở đây \(\pi_g^{\mathrm{reference}}\) là tỷ trọng nguồn tham chiếu được giữ cố định, \(\sum_g\pi_g=1\).

Không nên tự chọn tỷ trọng làm đẹp xu hướng. Ghi rõ lý do chọn baseline mix, khi nào cập nhật, và báo **cả số thực quan sát lẫn số adjusted**.

### 8.3. Đừng lấy trung bình của trung bình không có mẫu số

Nếu dữ liệu có ba ngày, mỗi ngày số record khác nhau, `AVG(daily_score)` cho **mỗi ngày trọng số bằng nhau**, còn `SUM(score_points)/SUM(record_count)` cho **mỗi record trọng số bằng nhau**. Hai cách chỉ trùng khi mỗi ngày có cùng số record hoặc giá trị score đặc biệt.

Các dashboard cần phân biệt:

- **Per-period average score:** một giá trị mỗi kỳ.
- **Multi-period record-weighted average:** gộp theo record từ nhiều kỳ.
- **Per-source fixed-mix average:** gộp theo trọng số nguồn đã được phê duyệt.

Mọi chỉ số phải ghi đúng denominator và không cộng số phần trăm/điểm đã average mà không có trọng số tương ứng.

## 9. Kiểm tra thay đổi quy tắc trước khi phát hành

Một chính sách điểm mới nên qua **preflight thay đổi**:

| Mục cần kiểm tra | Câu hỏi và điều kiện |
| --- | --- |
| **Rule inventory** | Thêm/bỏ/đổi rules nào, logic version nào? |
| **Weights** | Mọi version có tổng đúng 100 theo phạm vi scoring? |
| **Thresholds** | Mốc, đơn vị, comparator, timezone và lịch nghiệp vụ rõ không? |
| **Criticality** | Rule nào BLOCK, HOLD, WARN? Có silent downgrade? |
| **Eligibility** | Các trạng thái N/A/UNKNOWN và mẫu số ra sao? |
| **Reference** | Registry/catalog snapshot có thể replay không? |
| **Effective interval** | Có overlap/gap theo tenant/consumer không? |
| **Approval** | Chủ dữ liệu, consumer và DQ owner có phê duyệt không? |
| **Historical replay coverage** | Bao nhiêu kỳ/record có đủ evidence để chấm lại? |
| **Impact report** | Score, pass rate, hard failures, số bản ghi đổi gate? |
| **Shadow evaluation** | Có chạy cả policy cũ/mới trên cùng snapshot trước rollout? |
| **Rollback** | Có thể tắt v2 và khôi phục v1/bridge dashboard có version không? |

Nếu release v2 có nhiều record chuyển từ PASS sang BLOCK, phải hiểu **đây là lỗi mới được phát hiện hay sai cấu hình rule**, trước khi áp lên production. Không tự đổi “BLOCK” thành “WARN” chỉ để đạt SLO.

### 9.1. Một luồng thay đổi có thể kiểm toán

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi rules / weights / thresholds"] --> B["Phê duyệt phiên bản và scope"]
    B --> C["Config validation + eligibility / null policy"]
    C --> D["Chốt snapshots, reference & manifests"]
    D --> E["Dual scoring v1/v2 cùng input"]
    E --> F["Bridge, rule findings, changed gates"]
    F --> G{"Policy quality gate"}
    G -->|PASS| H["Công bố v2 theo effective time"]
    G -->|REVIEW| I["Điều chỉnh có phê duyệt / thử lại"]
    G -->|BLOCK| J["Giữ v1, sửa cấu hình"]
    H --> K["Official metrics & comparable replay series"]
    K --> L["Monitor, audit, rollback"]
    I --> C
    J --> C
~~~

**Shadow replay là phép đo phục vụ đánh giá**, không phải backfill âm thầm overwrite `official_score` của các ngày trước.

## 10. Java 17+: chấm điểm có version, UNKNOWN và hard veto

Đoạn Java sau dùng thư viện chuẩn, kiểu `BigDecimal` cho trọng số và `Duration` cho timeliness. Nó minh họa:

- Đúng 2 rule sets: **v1** (4 rules) và **v2** (5 rules).
- Khóa rule ID cố định; cấu hình chỉ chứa **trọng số, tham số và severity**.
- Điểm **NULL** khi có `UNKNOWN` hoặc cấu hình sai, thay vì biến thiếu bằng chứng thành FAIL.
- `BLOCK` nếu rule critical FAIL, độc lập với score.
- Không dùng điểm score để thực thi sửa PK/FK hoặc publish sản phẩm tự động.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class VersionedQualityScorer {
    enum Rule { COMPLETENESS, VALIDITY, REFERENCE, TIMELINESS, UNIQUENESS }
    enum Verdict { PASS, FAIL, UNKNOWN }
    enum Gate { PASS, WARN, HOLD, BLOCK }

    record RuleConfig(
        Rule rule,
        BigDecimal weight,
        Integer maxLagMinutes,
        boolean blocking
    ) {}

    record RuleSet(
        String version,
        Instant validFrom,
        Instant validTo,
        List<RuleConfig> rules
    ) {}

    record Event(
        String eventId,
        String customerKey,
        BigDecimal amountVnd,
        Boolean productFkVerified,
        Long orderKeyMultiplicity,
        Instant eventAt,
        Instant ingestedAt
    ) {}

    record Finding(
        Rule rule,
        Verdict verdict,
        BigDecimal weight,
        boolean blocking
    ) {}

    record ScoreResult(
        BigDecimal score,
        Gate gate,
        List<Finding> findings,
        String reason
    ) {}

    static RuleSet v1() {
        return new RuleSet(
            "v1",
            Instant.parse("2026-11-30T17:00:00Z"),
            Instant.parse("2026-12-09T17:00:00Z"),
            List.of(
                new RuleConfig(Rule.COMPLETENESS, new BigDecimal("40"), null, true),
                new RuleConfig(Rule.VALIDITY, new BigDecimal("30"), null, true),
                new RuleConfig(Rule.REFERENCE, new BigDecimal("20"), null, true),
                new RuleConfig(Rule.TIMELINESS, new BigDecimal("10"), 30, false)
            )
        );
    }

    static RuleSet v2() {
        return new RuleSet(
            "v2",
            Instant.parse("2026-12-09T17:00:00Z"),
            null,
            List.of(
                new RuleConfig(Rule.COMPLETENESS, new BigDecimal("25"), null, true),
                new RuleConfig(Rule.VALIDITY, new BigDecimal("25"), null, true),
                new RuleConfig(Rule.REFERENCE, new BigDecimal("20"), null, true),
                new RuleConfig(Rule.TIMELINESS, new BigDecimal("15"), 15, false),
                new RuleConfig(Rule.UNIQUENESS, new BigDecimal("15"), null, true)
            )
        );
    }

    static Verdict check(RuleConfig c, Event e) {
        return switch (c.rule()) {
            case COMPLETENESS ->
                e.customerKey() != null
                && !e.customerKey().isBlank()
                    ? Verdict.PASS : Verdict.FAIL;

            case VALIDITY ->
                e.amountVnd() == null
                    ? Verdict.UNKNOWN
                    : (e.amountVnd().signum() > 0
                        ? Verdict.PASS : Verdict.FAIL);

            case REFERENCE ->
                e.productFkVerified() == null
                    ? Verdict.UNKNOWN
                    : (e.productFkVerified()
                        ? Verdict.PASS : Verdict.FAIL);

            case TIMELINESS -> {
                if (e.eventAt() == null || e.ingestedAt() == null
                        || c.maxLagMinutes() == null) {
                    yield Verdict.UNKNOWN;
                }
                Duration d = Duration.between(e.eventAt(), e.ingestedAt());
                yield !d.isNegative()
                    && d.compareTo(Duration.ofMinutes(c.maxLagMinutes())) <= 0
                        ? Verdict.PASS : Verdict.FAIL;
            }

            case UNIQUENESS ->
                e.orderKeyMultiplicity() == null
                    ? Verdict.UNKNOWN
                    : (e.orderKeyMultiplicity() == 1
                        ? Verdict.PASS : Verdict.FAIL);
        };
    }

    static boolean validConfig(RuleSet set) {
        if (set == null || set.rules() == null || set.rules().isEmpty()
                || set.validFrom() == null) return false;
        BigDecimal total = BigDecimal.ZERO;
        Set<Rule> seen = new HashSet<>();
        for (RuleConfig c : set.rules()) {
            if (c == null || c.rule() == null || c.weight() == null
                    || c.weight().signum() <= 0
                    || !seen.add(c.rule())
                    || (c.rule() == Rule.TIMELINESS
                        && (c.maxLagMinutes() == null
                            || c.maxLagMinutes() < 0))
                    || (c.rule() != Rule.TIMELINESS
                        && c.maxLagMinutes() != null)) return false;
            total = total.add(c.weight());
        }
        return total.compareTo(new BigDecimal("100")) == 0;
    }

    static ScoreResult evaluate(RuleSet policy, Event event) {
        if (!validConfig(policy) || event == null
                || event.eventId() == null || event.eventId().isBlank()) {
            return new ScoreResult(
                null, Gate.HOLD, List.of(), "INVALID_POLICY_OR_EVENT"
            );
        }

        BigDecimal points = BigDecimal.ZERO;
        boolean unknown = false;
        boolean hardFailure = false;
        boolean warning = false;
        List<Finding> findings = new ArrayList<>();

        for (RuleConfig c : policy.rules()) {
            Verdict result = check(c, event);
            findings.add(new Finding(
                c.rule(), result, c.weight(), c.blocking()
            ));
            if (result == Verdict.UNKNOWN) unknown = true;
            if (result == Verdict.FAIL) {
                if (c.blocking()) hardFailure = true;
                else warning = true;
            }
            if (result == Verdict.PASS) {
                points = points.add(c.weight());
            }
        }

        if (unknown) {
            return new ScoreResult(
                null, Gate.HOLD, List.copyOf(findings),
                "REQUIRED_RULE_EVIDENCE_UNKNOWN"
            );
        }
        Gate gate = hardFailure ? Gate.BLOCK
                  : warning ? Gate.WARN : Gate.PASS;
        return new ScoreResult(
            points, gate, List.copyOf(findings),
            "RULE_EVALUATION_COMPLETE"
        );
    }

    static boolean isOfficial(RuleSet p, Instant eventAt) {
        return eventAt != null
            && !eventAt.isBefore(p.validFrom())
            && (p.validTo() == null || eventAt.isBefore(p.validTo()));
    }

    public static void main(String[] args) {
        Instant oldDay = Instant.parse("2026-12-09T01:00:00Z");
        Instant newDay = Instant.parse("2026-12-10T01:00:00Z");

        Event e09_003 = new Event(
            "E09-003", "C103", new BigDecimal("300000"),
            true, 1L, oldDay, oldDay.plusSeconds(20 * 60)
        );
        Event e10_009 = new Event(
            "E10-009", "C209", new BigDecimal("900000"),
            false, 2L, newDay, newDay.plusSeconds(10 * 60)
        );

        System.out.println(evaluate(v1(), e09_003));
        // score=100; gate=PASS; official policy on old event.
        System.out.println(evaluate(v2(), e09_003));
        // score=85; gate=WARN; SHADOW_REPLAY for old event.
        System.out.println(evaluate(v2(), e10_009));
        // score=65; gate=BLOCK (REFERENCE and UNIQUENESS).
        System.out.println(isOfficial(v1(), oldDay)); // true
        System.out.println(isOfficial(v2(), oldDay)); // false
        System.out.println(isOfficial(v2(), newDay)); // true
    }
}
~~~

### 10.1. Lưu ý quan trọng của Java mẫu

- `orderKeyMultiplicity` là **đầu ra profiling theo đúng grain và snapshot**, không tự tính từ một event riêng. Nếu nguồn event ID khác nhau nhưng có CDC version hợp lệ, rule cần đổi logic.
- Với `amountVnd=null`, Java trả **UNKNOWN** vì không đủ giá trị để kiểm tra VALIDITY; một rule COMPLETENESS riêng có thể đánh dấu thiếu amount thành FAIL nếu contract bắt buộc.
- Demo định nghĩa `COMPLETENESS` chỉ kiểm tra `customerKey`; production cần đủ bộ field bắt buộc.
- `isOfficial` dùng **eventAt** và policy hiệu lực. Việc xét rule có đủ bằng chứng tại **as_of** và có được phê duyệt trước release không cần được kiểm soát **ở tầng orchestration**.
- `validConfig` là kiểm tra tối thiểu; chưa bảo đảm rule inventory bắt buộc, signature, entitlement hay chồng lấn phiên bản.
- Điểm không được gọi là phần trăm xác suất dữ liệu đúng; **HOLD/BLOCK/WARN** phải được truyền xuống consumer cùng score và rule reasons.

### 10.2. Kiểm thử cần có khi đổi policy

Ít nhất:

1. Một record có timeliness **đúng 15 phút**: v2 phải PASS.
2. Một record timeliness **15 phút 1 giây**: v2 phải FAIL nếu threshold dùng độ chính xác giây.
3. Một record timeliness **đúng 30 phút**: v1 phải PASS.
4. Hai records cùng `order_key`: v2 fail uniqueness trên **cả hai**.
5. `customerKey` toàn khoảng trắng: COMPLETENESS fail.
6. `productFkVerified=null`: REFERENCE UNKNOWN → HOLD, không tự PASS.
7. Rule config tổng trọng số **khác 100**: HOLD cấu hình.
8. Rule ID trùng trong policy: HOLD cấu hình.
9. Reference thay đổi sau kỳ: phải kiểm tra snapshot as-of.
10. Replay cùng snapshot/rule version hai lần: score và gate **idempotent**.
11. Với policy v2 trên event ngày 09, kết quả được gắn **SHADOW_REPLAY**.
12. Với sự kiện đến sau as-of, không được xuất hiện trong điểm snapshot lịch sử.

Trong triển khai thật, dùng **cùng một bộ fixture** để kiểm tra đồng nhất output PostgreSQL và Java sau thay đổi logic hoặc thư viện.

## 11. Chất lượng phép đo và chất lượng dữ liệu là hai tầng khác nhau

Một policy score có thể sai dù SQL vẫn chạy thành công:

- Thiếu một rule nhưng trọng số các rule khác vẫn được sửa để tổng 100.
- Rule validity đổi `>0` thành `>=0` mà không tăng rule version.
- Reference join nhân dòng khiến mỗi record được chấm hai lần.
- Dedupe xóa các event lỗi khiến mean score tăng.
- Một policy dùng timezone UTC, policy khác dùng local date.
- Score chỉ tính trên accepted records, còn quarantine bị loại khỏi mẫu số.
- Một nguồn chưa gửi manifest bị bỏ qua khỏi dashboard nên điểm tổng tăng.
- Điểm replay được ghi đè lên official historical score làm mất audit.

Cần **quality gate cho hệ thống đo** trước khi tin vào kết quả chấm:

| Kiểm tra meta-quality | Hành động |
| --- | --- |
| Rule inventory thiếu/duplicate, weights không hợp lệ | **BLOCK** scoring publish. |
| Không biết policy version hoặc snapshot | **HOLD** so sánh và xuất bảng chưa xác minh. |
| Lệch source counts/manifest | **HOLD/BLOCK** sản phẩm phụ thuộc. |
| Unknown references/rule evaluation | **HOLD** record và report coverage; không tự chấm 0. |
| Official và shadow bị trộn | **BLOCK** báo cáo trend. |
| Critical rule có failures | **BLOCK hoặc partial publish được duyệt**, dù mean cao. |
| Rule mới chỉ hỗ trợ một phần historical data | Công bố **replay coverage**; không gán missing là PASS. |
| Bridge chịu ảnh hưởng cohort mix | Phân nhóm/fixed-mix và giới hạn kết luận. |

## 12. Thiết kế báo cáo so sánh đúng cấu trúc

Một bảng đo nên dùng **composite key**:

`(business_period, source_snapshot_id, as_of, rule_set_version, scoring_run_id, evaluation_mode, grain, cohort_id)`.

Các trường nên lưu:

| Field | Ví dụ | Vì sao phải có |
| --- | --- | --- |
| `business_period` | 2026-12-09 | Kỳ dữ liệu đang được chấm. |
| `source_snapshot_id` | `orders-20261209-final-v1` | Tập input bất biến. |
| `as_of` | 2026-12-11 09:00+07 | Biết những gì tại mốc quan sát. |
| `rule_set_version` | `v1/v2` | Bộ quy tắc. |
| `evaluation_mode` | `OFFICIAL/SHADOW_REPLAY` | Không trộn kết quả lịch sử và hồi cứu. |
| `rule_logic_hash` | Artifact version/hash | Tái lập implementation. |
| `reference_snapshot_ids` | Catalog/registry versions | Ngăn lookahead, thay reference âm thầm. |
| `event_count / eligible_count` | 10 / 10 | Mẫu số. |
| `scorable_count / unknown_count` | 10 / 0 | Độ phủ bằng chứng. |
| `mean_score` | 85,50 | Số đo chính. |
| `pass/warn/hold/block_count` | 2/3/0/5 | Gate và tác động nghiệp vụ. |
| `per_rule_pass_fail` | TIMELINESS 7/3 | Giải thích chênh lệch. |
| `policy_change_ref` | `DQ-POLICY-102` | Phê duyệt và lý do. |
| `bridge_method_version` | `OLD_PERIOD_REPLAYED_UNDER_NEW` | Cách phân rã ảnh hưởng. |

**Không dùng cùng primary key cho official và replay** nếu hệ thống chỉ lưu một điểm cho mỗi business_date. Điều đó có thể khiến lần backfill shadow overwrite số đã công bố, tạo báo cáo quá khứ không giải thích được.

### 12.1. Một báo cáo kết quả có ngữ cảnh

~~~text
DATA_QUALITY / SCORE_COMPARABILITY
dataset=ORDERS
cohort=A/WEB/VND
comparison_periods=2026-12-09,2026-12-10
input_snapshot_state=COMPLETE_FOR_FIXTURE
old_official_policy=v1
new_official_policy=v2
old_official_score=90.00
new_official_score=82.50
naive_official_change_points=-7.50
old_period_replayed_under_v2=85.50
policy_change_on_old_period_points=-4.50
period_change_under_fixed_v2_points=-3.00
new_period_replayed_under_v1=90.00
period_change_under_fixed_v1_points=0.00
bridge_method=OLD_PERIOD_REPLAYED_UNDER_NEW
scorable_coverage_pct=100.00
critical_failures_present=true
publish_gate=BLOCK_OR_APPROVED_PARTIAL_PUBLISH
interpretation=OFFICIAL_SERIES_NOT_DIRECTLY_COMPARABLE
~~~

Chỉ số trong hộp ví dụ là **số liệu giả định được tính từ fixture**, không phải kết quả vận hành của doanh nghiệp thật.

## 13. Giám sát khi policy được nâng cấp

### 13.1. Các metric cần theo dõi song song

| Metric | Grain/ý nghĩa |
| --- | --- |
| `official_score` | Business period × official policy; nguồn công bố lịch sử. |
| `fixed_policy_score` | Business period × reference rule set; so xu hướng cùng thước đo. |
| `policy_bridge_delta` | Cùng snapshot, điểm mới − điểm cũ. |
| `period_delta_fixed_policy` | Kỳ mới − kỳ cũ dưới cùng policy. |
| `rule_failure_rate` | FAIL / evaluable của từng rule và cohort. |
| `rule_unknown_rate` | UNKNOWN / applicable của từng rule. |
| `applicability_rate` | Applicable / eligible của từng rule. |
| `scorable_coverage` | Scorable records / eligible records. |
| `critical_failure_count` | Số record duy nhất fail ít nhất một hard rule. |
| `gate_changed_count` | Số record đổi PASS/WARN/BLOCK/HOLD giữa policy. |
| `source_manifest_coverage` | Distinct received / independent manifest expected. |
| `shadow_replay_coverage` | Record cũ có đủ evidence để chạy policy mới. |
| `aggregation_mix_change` | Tỷ trọng record theo source/tenant/channel. |
| `score_distribution` | Histogram/quantiles, không chỉ mean. |
| `alert/incident_age` | Tuổi cảnh báo do policy mới phát hiện. |
| `reference_policy_drift` | Version/hash reference và policy không đồng bộ. |

Điểm từ 90 sang 82,5 là một tín hiệu tổng hợp; người trực cần thấy **rule nào đổi**, **bao nhiêu record mới BLOCK**, **bao nhiêu chưa đánh giá được** và **có nguồn nào biến mất khỏi mẫu số**.

### 13.2. Các cảnh báo thiết thực

- **POLICY_VERSION_CHANGED:** mở chú thích “break in series” trong dashboard.
- **SHADOW_REPLAY_UNAVAILABLE:** kỳ cũ thiếu trường để chấm rule v2.
- **SCORE_DELTA_UNEXPLAINED:** official delta lớn nhưng bridge không được tính hoặc không kiểm toán được.
- **CRITICAL_FAIL_NEW:** v2 phát hiện hard failures mới, cần review impact.
- **UNKNOWN_SPIKE:** evidence/reference thiếu tăng, score có nguy cơ bias khi chỉ AVG tập scorable.
- **SCOPE_CHANGED:** tập nguồn, tenant, trạng thái eligibility hoặc grain thay đổi.
- **MANIFEST_GAP:** không có bằng chứng số dòng kỳ vọng.
- **GATE_SCORE_DIVERGENCE:** mean tăng nhưng số hard-failed records cũng tăng.
- **REFERENCE_VERSION_MISMATCH:** score replay dùng reference không đúng thời điểm.
- **SHADOW_OFFICIAL_OVERWRITE_ATTEMPT:** chống thay đổi lịch sử không có version.

Alert cần gắn owner, độ ưu tiên và điều kiện dừng/escalate; tránh tự động mở quá nhiều incident cho cùng một thay đổi policy.

## 14. Điều tra khi điểm đột ngột giảm sau phiên bản mới

Một quy trình điều tra có thể lặp lại:

1. **Tạm ngưng diễn giải trend:** đánh dấu policy change và tập kỳ bị ảnh hưởng, không tự tuyên bố dữ liệu xấu đi.
2. **Kiểm tra bản phát hành:** rule inventory, trọng số, ngưỡng, comparator, severity, eligibility và effective date.
3. **Xác minh nguồn:** manifest, raw/distinct/accepted/quarantine, event IDs, snapshot/version và consumer deadline.
4. **Xác minh reference:** danh mục/mapping có version, hiệu lực, evidence và quyền truy cập.
5. **Chạy dual-score:** chấm **cùng kỳ input** theo v1/v2, không sửa raw.
6. **Tính bridge:** official delta, policy delta trên kỳ gốc, period delta dưới cùng policy; ghi phương pháp.
7. **Phân tích rule-level:** pass/fail/unknown, thay đổi threshold, contribution theo trọng số.
8. **Phân tích record-level:** những record đổi gate, hard rule mới, multiple violations trên cùng record.
9. **Kiểm tra composition:** source/tenant/channel, business status, seasonality, new data types.
10. **Đối chiếu bằng chứng nghiệp vụ:** lỗi thật, thay đổi chính sách có chủ đích, ngoại lệ được duyệt hay rule cấu hình sai?
11. **Phê duyệt sửa:** điều chỉnh rule/threshold hoặc khắc phục producer qua quy trình owner; không “nâng điểm” để đạt KPI.
12. **Replay và hậu kiểm:** scoring idempotent, audit, report version, downstream reconciliation, quyền rollback.
13. **Công bố kết luận chính xác:** số nào là official, số nào là replay, độ phủ và giới hạn so sánh.
14. **Giám sát sau rollout:** đảm bảo score/gate không lệch bất thường, bản ghi lỗi không bị mất khỏi mẫu số.

Nếu có **v2 phát hiện uniqueness fail trên nhiều đơn**, việc sửa cần xem xét **event grain và CDC semantics** trước khi tự xóa dữ liệu trùng. Nếu lỗi thực sự, xử lý theo identity/order keys có provenance; không làm giảm `event_count` chỉ để tăng điểm.

## 15. Bài tập thực hành

Chạy các bảng `dq_events`, `dq_source_manifests`, `dq_rule_sets`, `dq_rule_weights` và view `dq_event_features`, `dq_rule_outcomes`, `dq_scored_events` trong cùng session:

1. **Khái niệm:** vì sao so `Q_{09,v1}` trực tiếp với `Q_{10,v2}` dễ sai? Nêu ít nhất năm điều kiện comparability.
2. **Config:** xác minh v1 có bốn rule, v2 có năm rule, cả hai tổng trọng số bằng 100.
3. **Manifest:** xác nhận hai kỳ đều 10 event ID duy nhất. Nếu manifest chỉ có cho kỳ mới, có được coi điểm kỳ cũ đáng so không?
4. **Timeliness:** so kết quả của `E09-003`, `E09-004` và `E09-005` giữa v1/v2.
5. **Uniqueness:** vì sao `E09-009` và `E09-010` đều fail uniqueness v2 dù event IDs khác nhau?
6. **Score record:** tính `E09-006` dưới v1 và v2. Vì sao điểm còn 60 hoặc 75 mà gate vẫn BLOCK?
7. **Unknown:** nếu `product_fk_verified=NULL` thay vì false, rule REFERENCE là gì? Vì sao không chấm 0 ngay?
8. **Tổng hợp v1:** chạy truy vấn aggregate và chứng minh `Q_{09,v1}=90`, `Q_{10,v1}=90`.
9. **Tổng hợp v2:** chứng minh `Q_{09,v2}=85,5`, `Q_{10,v2}=82,5`.
10. **Bridge:** tính `−7,50 = −4,50 + (−3,00)`, giải thích ý nghĩa và giới hạn từng thành phần.
11. **Bridge thay thế:** tính `0,00 + (−7,50)`. Vì sao hai phân rã đều đúng mà khác nhau?
12. **Theo rule:** tính số TIMELINESS fail của v2 ở hai kỳ, chứng minh 3 → 5.
13. **Contribution:** tính v2/TIMELINESS đóng góp TB `10,50 → 7,50`. Vì sao không được so trực tiếp contribution khi trọng số thay?
14. **Gate:** theo v2, ngày 09 có bao nhiêu PASS/WARN/BLOCK? Ngày 10 có bao nhiêu? Vì sao score giảm nhưng số PASS tăng?
15. **Các lỗi cùng record:** `E10-009` fail cả REFERENCE và UNIQUENESS; tại sao count hard findings có thể nhiều hơn count BLOCK records?
16. **Eligibility:** giả sử UNIQUENESS chỉ áp dụng cho đơn `PAID`; thêm `PENDING` làm thay đổi mẫu số và N/A thế nào?
17. **Versioning:** viết schema lưu cả OFFICIAL và SHADOW_REPLAY không overwrite kết quả lịch sử.
18. **Missing historical feature:** nếu order_key của kỳ cũ chưa được lưu, nên báo trạng thái replay nào? Vì sao không tự PASS uniqueness?
19. **As-of:** nếu registry product FK được sửa ngày 11/12, việc dùng kết quả sửa đó để chấm chính thức ngày 09/12 có hợp lệ không?
20. **Composition effect:** với 9.000 WEB score 95 và 1.000 STORE score 70, tính mean per-record và per-feed; giải thích khác nhau.
21. **Quality gate:** thiết kế chính sách yêu cầu average >=85 nhưng **0 hard violations**. Fixture ngày 09 v1 có đạt publish không?
22. **Java:** chạy `VersionedQualityScorer`; thêm test timeliness đúng 15/30 phút, reference UNKNOWN, customer key blank và weight tổng !=100.
23. **Thay quy tắc:** nếu v2 thêm rule nhưng chỉ có thể replay 60% record kỳ cũ, cần báo metric/caveat gì trước khi so sánh?
24. **Giám sát:** đề xuất dashboard gồm official, fixed-policy, critical failures, rule-level pass rates, unknown coverage và source manifest.
25. **Case thực tế:** sau khi bật v2, score giảm 12 điểm nhưng tỷ lệ lỗi business không đổi. Hãy liệt kê ít nhất 6 giả thuyết và cách kiểm chứng.

### Đáp án kiểm tra nhanh

- **v1:** COMPLETENESS 40, VALIDITY 30, REFERENCE 20, TIMELINESS 10 với `max_lag=30`.
- **v2:** COMPLETENESS 25, VALIDITY 25, REFERENCE 20, TIMELINESS 15 với `max_lag=15`, UNIQUENESS 15.
- **09/12:** điểm **v1=90,00 (official)**, **v2=85,50 (shadow)**; **10/12:** **v1=90,00 (shadow)**, **v2=82,50 (official)**.
- **Official naïve delta:** `82,50 − 90,00 = −7,50 điểm`. Bridge theo kỳ gốc: **−4,50 policy effect + (−3,00 period difference dưới v2)**.
- Đường bridge thay thế: **0,00 period difference dưới v1 + (−7,50 policy effect trên kỳ mới)**; không coi một phân rã là kết luận nhân quả duy nhất.
- **Rule TIMELINESS v2:** ngày 09 fail **3/10**, ngày 10 fail **5/10**; đóng góp TB giảm **10,50 → 7,50**, đúng **−3,00**.
- **Gate ngày 09:** v1 **6 PASS / 1 WARN / 3 BLOCK**, v2 **2 PASS / 3 WARN / 5 BLOCK**.
- **Gate ngày 10:** v1 **6 PASS / 1 WARN / 3 BLOCK**, v2 **3 PASS / 3 WARN / 4 BLOCK**.
- `E09-003` latency 20 phút: v1 PASS timeliness, v2 FAIL; `E09-009` và `E09-010` cùng business order key: v2 uniqueness FAIL cả hai.
- **Unknown evidence → HOLD, không PASS/FAIL giả; điểm trung bình không thay thế quality gate và nguồn/manifest completeness.**
- Mọi replay phải lưu **input snapshot, reference, rule logic/version, as-of và evaluation_mode**; không ghi đè official score.

## Ghi nhớ

**Khi tập quy tắc chấm điểm thay đổi, hai điểm chính thức ở hai kỳ không còn tự động là hai phép đo trên cùng thước đo.** Hãy giữ riêng **điểm official** và **điểm chấm lại theo rule set cố định**, báo rõ **policy version, rule/weight/threshold, sample scope, denominator, as-of và replay coverage**. Dùng **bridge comparison** để giải thích chênh lệch nhưng không suy luận nhân quả quá mức; xem cả **per-rule findings, unknown evidence, critical gates và phân bố điểm**, không chỉ trung bình. Một hệ thống DATA_QUALITY đáng tin phải chấm được dữ liệu, **đồng thời kiểm soát được sự thay đổi của chính cách chấm**.
