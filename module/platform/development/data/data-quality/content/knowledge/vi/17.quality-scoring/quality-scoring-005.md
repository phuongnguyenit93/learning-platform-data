# Xử lý chỉ số thiếu, không áp dụng và chưa đủ dữ liệu

> **Chương:** Chấm điểm chất lượng  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Phân biệt **chỉ số không được tạo**, **không áp dụng có chứng cứ** và **chưa đủ dữ liệu để đánh giá**; xây chính sách mẫu số/trọng số và độ bao phủ rõ ràng, tính **cận dưới–cận trên của điểm chất lượng**, ngăn việc làm đẹp điểm bằng cách bỏ các rule khó, thực hành PostgreSQL/Java 17, thiết kế hard gates và giám sát pipeline có thể đối soát.

## 1. Bài toán: điểm cao có thể chỉ vì dữ liệu không được đánh giá

Một dashboard hiển thị điểm chất lượng của bảng `orders_daily` là **92/100**. Trên thực tế:

- Kiểm `completeness` đã chạy và đạt.
- Kiểm `validity` đã chạy, một số dòng vi phạm.
- Kiểm `accuracy` không chạy vì nguồn đối soát hóa đơn tới trễ.
- Kiểm `uniqueness` đã chạy và đạt.
- Kiểm `timeliness` không áp dụng cho một nhóm dữ liệu lịch sử đã được phê duyệt miễn SLA realtime.
- Kiểm `consistency` đáng lẽ chạy nhưng worker timeout, không sinh kết quả.

Nếu lấy trung bình **chỉ những chỉ số có kết quả**, dashboard có thể báo một điểm rất đẹp mặc dù một phần đáng kể trọng số **chưa hề được kiểm**. Nếu thay missing bằng 0, hệ thống kết luận toàn bộ dữ liệu kém chất lượng chỉ vì sự cố đo lường. Nếu thay missing bằng 100, hệ thống coi chưa được kiểm là đã đạt.

**Không cách nào trong ba cách đó tự đúng** nếu chưa có chính sách rõ về khả năng áp dụng, evidence, mẫu số và rủi ro. Một điểm tốt phải đi kèm câu trả lời: **đã kiểm những rule nào, bao nhiêu trọng số chưa quyết định, rule nào được miễn hợp lệ, và có hard-rule fail nào không?**

### 1.1. Phân biệt bốn câu nói

| Câu nói | Ý nghĩa | Điều **không** được suy |
| --- | --- | --- |
| “Chỉ số được đo và đạt” | Có kết quả theo rule, scope, version, bằng chứng. | Không chứng minh những chiều khác đạt. |
| “Chỉ số không áp dụng” | Có bằng chứng rằng rule không có nghĩa/không được yêu cầu trong phạm vi này. | Không đồng nghĩa rule chạy lỗi hoặc dữ liệu thiếu. |
| “Chưa đủ dữ liệu đánh giá” | Rule có thể áp dụng, nhưng thiếu evidence/reference/mẫu để kết luận. | Không được coi PASS, FAIL hoặc N/A. |
| “Không thấy kết quả chỉ số” | Một kết quả **đáng lẽ phải có** không được nhận/ghi trong lần chạy. | Chưa đủ bằng chứng để biết rule thực chất PASS/FAIL/U. |

Trong bài này, trạng thái thứ tư được biểu diễn riêng thành `MISSING_RESULT` ở **tầng thu thập kết quả**; khi tính điểm có thể xếp trọng số của nó vào phần **chưa biết**, nhưng không được xóa lý do nguyên thủy “job không chạy/không ghi kết quả”.

## 2. Năm kết quả cần quản trị, thay vì chỉ PASS/FAIL

### 2.1. Kết quả chất lượng ở tầng rule

| Kết quả | Khi nào dùng? | Có tham gia mẫu số score? | Đóng góp điểm biết chắc? |
| --- | --- | --- | --- |
| `PASS` | Rule đã thực hiện đủ điều kiện và bằng chứng xác nhận đạt. | **Có** | Toàn bộ trọng số (ở mô hình nhị phân). |
| `FAIL` | Bằng chứng xác nhận vi phạm rule. | **Có** | 0 trọng số (ở mô hình nhị phân). |
| `INSUFFICIENT_DATA` | Rule áp dụng nhưng thiếu đối chứng, dữ liệu, mẫu hoặc readiness để kết luận. | **Có**, ở phần chưa biết | Chưa thể xác nhận 0 hay toàn bộ. |
| `NOT_APPLICABLE` | Rule thực sự không áp dụng **theo policy đã chứng minh**. | **Không**, loại khỏi trọng số áp dụng | Không được ghi là PASS. |
| `MISSING_RESULT` | Không nhận được kết quả từ một rule **kỳ vọng phải chạy**. | **Có**, ở phần chưa biết | Chưa thể xác nhận 0 hay toàn bộ. |

`MISSING_RESULT` không nhất thiết là một giá trị trong enum DQ chính thức `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`. Nó là **trạng thái tổng hợp/điều phối** được tạo từ sự thiếu kết quả so với **expected evaluation manifest**. Cần giữ riêng trường `execution_status` để biết job chưa chạy, timeout, lỗi lưu dữ liệu hay đã chạy thành công nhưng trả U.

### 2.2. Ba ví dụ dễ bị gán nhãn sai

**Ví dụ A — Thiếu giá trị bắt buộc:** `customer_id=NULL` trên đơn đã chốt mà contract bắt buộc có khách hàng. Rule completeness đã kiểm đủ evidence → **FAIL**, không phải “metric missing”.

**Ví dụ B — Thiếu reference để đối soát:** một đơn có `customer_id`, nhưng snapshot `customers` chưa tới đủ watermark. Rule referential integrity áp dụng, song chưa thể xác minh tồn tại khóa cha → **INSUFFICIENT_DATA**, không được tự coi orphan hay N/A.

**Ví dụ C — Rule được miễn hợp lệ:** với sự kiện `HEARTBEAT` không có khái niệm `order_amount`, rule `ORDER_AMOUNT_POSITIVE` **NOT_APPLICABLE** nếu có bằng chứng `event_type=HEARTBEAT` thuộc scope đã phê duyệt. Nếu event type **NULL**, không biết có áp dụng hay không → **INSUFFICIENT_DATA**, **không tự N/A**.

### 2.3. Rule có thể PASS dù metric tổng thể chưa có điểm

Một rule validity có thể PASS trên **các bản ghi đã đến**, trong khi source có 30% event IDs chưa nạp. Nói “validity PASS trên tập nhận được” là đúng; kết luận “dataset toàn bộ đạt chất lượng” là sai. Chấm điểm phải có **scope** và kiểm **arrival coverage** độc lập.

## 3. Ba trục trạng thái không được nhập nhằng

Một lần đánh giá nên ghi các trục:

1. **Applicability:** `APPLICABLE`, `NOT_APPLICABLE_VERIFIED`, `APPLICABILITY_UNKNOWN`.
2. **Quality evaluation:** `PASS`, `FAIL`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE`.
3. **Execution/collection:** `SUCCEEDED`, `FAILED`, `TIMEOUT`, `NOT_STARTED`, `RESULT_MISSING`.

Không ép `execution_status=FAILED` thành `quality_outcome=FAIL`. Pipeline kiểm tra có thể lỗi trong khi dữ liệu nguồn vẫn đúng. Ngược lại, `execution_status=SUCCEEDED` chỉ nói rule engine chạy thành công, **không phải** dữ liệu đạt.

| Applicability | Execution | Evidence | Kết quả có thể dùng để score |
| --- | --- | --- | --- |
| Applicable | Succeeded | Đủ, rule đạt | `PASS`. |
| Applicable | Succeeded | Đủ, rule vi phạm | `FAIL`. |
| Applicable | Succeeded | Nguồn đối soát chưa sẵn sàng | `INSUFFICIENT_DATA`. |
| Not applicable đã xác minh | Succeeded | Có scope, rule version và bằng chứng miễn | `NOT_APPLICABLE`. |
| Applicable | Timeout | Không có kết quả đánh giá tin cậy | `MISSING_RESULT` + execution `TIMEOUT`. |
| Applicability unknown | Succeeded | Thiếu `event_type`/contract để biết cần rule hay không | `INSUFFICIENT_DATA`, **không** N/A. |
| Không thấy evaluation kỳ vọng | Unknown | Không có result row | `MISSING_RESULT`, điều tra orchestration. |

### 3.1. “Metric missing” có thể mang bốn nghĩa khác nhau

- **Giá trị dữ liệu thiếu:** `amount=NULL` là input của rule; có thể FAIL completeness.
- **Mẫu rỗng:** dataset có 0 record trong kỳ; có thể kỳ nghỉ hợp lệ, batch chưa tới, hay toàn bộ nguồn mất.
- **Kết quả phép đo thiếu:** rule engine không trả result; phải so với danh sách evaluation kỳ vọng.
- **Phép đo không có nghĩa:** không tính tiền đơn cho event heartbeat; có thể N/A có chứng cứ.

Chỉ dùng một cột `missing=true` sẽ mất thông tin quyết định và gây chấm điểm sai.

### 3.2. Không có dòng kết quả không có nghĩa “0 lỗi”

Ví dụ rule `UNIQUENESS` trả **0 vi phạm** có nghĩa nó chạy đúng và chứng minh không có duplicate trong scope, nếu scope/nguồn đầy đủ. Nhưng **không có bản ghi kết quả rule** hoàn toàn khác. Một query chỉ `COUNT(*)` trên các kết quả hiện hữu sẽ bỏ qua các job không chạy.

Phải sinh **expected rule instances** từ rule catalog, policy, manifest và lịch chạy trước, rồi **LEFT JOIN** vào actual results để phát hiện những đánh giá bị mất.

## 4. Định nghĩa phạm vi cho một chỉ số

Một metric/đánh giá tối thiểu phải chỉ rõ:

| Trường | Vai trò |
| --- | --- |
| `run_id`, `dataset_version` | Lần đánh giá và snapshot dữ liệu. |
| `tenant_id`, `source_system`, `partition_day`, `cohort` | Phạm vi; không lẫn nhóm đã đến với nhóm vắng. |
| `rule_id`, `rule_version` | Quy tắc/điều kiện có thể tái lập. |
| `dimension` | Completeness/validity/accuracy/consistency/uniqueness/timeliness... |
| `weight` và `policy_version` | Trọng số/định nghĩa tổng hợp được phê duyệt. |
| `expected_scope` và `applicability_policy` | Khi nào rule áp dụng, điều kiện N/A. |
| `evaluated_at`, `reference_version` | Mốc thời gian đánh giá và nguồn đối chứng. |
| `quality_outcome` và `reason_code` | Kết luận riêng với lý do. |
| `execution_status` | Engine chạy được hay bị lỗi. |
| `evidence_ref`, `owner`, `recheck_at` | Khả năng kiểm toán và xử lý trường hợp chưa biết. |

### 4.1. Rule ở grain khác nhau không được trộn vô thức

- `NOT_NULL_CUSTOMER_ID`: thường **theo dòng/field**.
- `REFERENTIAL_CUSTOMER_EXISTS`: theo cặp bản ghi–reference snapshot.
- `PARTITION_DELIVERY_SLA`: theo phân vùng/nguồn/kỳ.
- `EXPECTED_SOURCE_ARRIVAL`: theo source đã khai trong manifest, kể cả source có **0 dòng đã nhận**.
- `ENTITY_UNIQUENESS`: theo entity grain hoặc nhóm khóa.

Nếu weight của một **rule theo dòng** được cộng cho 10 triệu records trong khi rule theo partition chỉ có 1 result, score bị thống trị bởi số dòng chứ không phải policy. Chọn trước đơn vị tổng hợp: **rule instance, record, cohort, dimension, source hay dataset**; làm rõ trọng số tương ứng với đơn vị nào.

### 4.2. Kết quả N/A phải gắn bằng chứng applicability

Đối với `ORDER_AMOUNT_POSITIVE`:

```text
rule_applies_when = event_type IN ('SALE', 'ORDER_CONFIRMED')

event_type = HEARTBEAT -> NOT_APPLICABLE (nếu HEARTBEAT đã xác minh)
event_type = SALE, amount NULL -> FAIL (nếu amount bắt buộc)
event_type = NULL -> INSUFFICIENT_DATA (không đủ để xác định scope)
job chưa chạy -> MISSING_RESULT / execution_status=NOT_STARTED
```

Không được tự chuyển rule sang N/A vì dataset thiếu field, timeout, reference không tồn tại hoặc kết quả khó đạt. **N/A hợp lệ khác việc kiểm tra bất khả thi.**

## 5. Mẫu số: chấm điểm trên cái gì?

Một score thường là **tổng điểm đạt trên tổng trọng số áp dụng**. Để không làm mất uncertainty, đặt:

- `P`: tổng trọng số các rule instances **PASS**.
- `F`: tổng trọng số **FAIL**.
- `U`: tổng trọng số **INSUFFICIENT_DATA**.
- `M`: tổng trọng số **MISSING_RESULT**.
- `N`: tổng trọng số **NOT_APPLICABLE đã xác minh**.

Định nghĩa:

\[
\begin{aligned}
W_{\mathrm{configured}} &= P+F+U+M+N,\\
W_{\mathrm{applicable}} &= P+F+U+M,\\
W_{\mathrm{decided}} &= P+F,\\
W_{\mathrm{unknown}} &= U+M.
\end{aligned}
\]

**Mẫu số score của rule-set là `W_applicable`**, không phải `W_configured` nếu có những N/A hợp lệ. Trọng số U/M vẫn thuộc phạm vi áp dụng nên **không được bỏ khỏi mẫu số** chỉ vì chưa biết kết quả.

### 5.1. Độ bao phủ quyết định

\[
\mathrm{decision\_coverage}
=\frac{P+F}{P+F+U+M}
\]

Tính tỷ lệ chỉ khi mẫu số dương. Nếu `W_applicable=0` do **mọi rule đều N/A có chứng cứ**, điểm tổng hợp không phải 100%; trạng thái là **`NOT_APPLICABLE` cho score đó**. Nếu không sinh được expected rule instances, không thể suy “mọi rule N/A”; đó là **thiếu manifest/policy**.

### 5.2. Hai mẫu số thường bị nhầm

| Tên tỷ lệ | Công thức | Diễn giải |
| --- | --- | --- |
| `configured_coverage` | `(P+F+U+M+N) / expected_weight` | Tỷ lệ cấu hình rule được đối chiếu vào run; cần expected manifest đáng tin. |
| `decision_coverage` | `(P+F)/(P+F+U+M)` | Phần trọng số **áp dụng** đã có kết luận P/F. |
| `scoring_execution_coverage` | Trọng số rule jobs chạy thành công / trọng số rule jobs kỳ vọng phải chạy | Sức khỏe engine, không phải pass rate. |
| `pass_share_decided` | `P/(P+F)` | Chất lượng **trong phần đã quyết định**, có selection bias khi U/M không ngẫu nhiên. |
| `unknown_weight_share` | `(U+M)/(P+F+U+M)` | Phần trọng số chưa thể khẳng định chất lượng. |

Không lấy số dòng `PASS` chia số **rule definitions** nếu một rule chạy nhiều phân vùng; không so các tỷ lệ có mẫu số khác nhau mà không ghi grain.

### 5.3. Mẫu số cho dữ liệu nguồn thiếu hẳn

Giả sử 10 nguồn theo manifest nhưng chỉ 8 nguồn gửi dữ liệu. Nếu điểm quality được tính **chỉ trên 8 nguồn đã đến**, score có thể cao dù thiếu 20% hệ thống. Cần:

1. Sinh expected sources/partitions từ danh mục độc lập.
2. Đếm arrival/missing groups theo scope.
3. Đưa rule **source completeness/timeliness** vào policy với hard gate nếu cần.
4. Không để một nguồn vắng **biến khỏi mọi mẫu số** chỉ vì không sinh ra bản ghi.

## 6. Tính điểm bằng khoảng cận khi một phần chưa biết

### 6.1. Cận thấp nhất và cao nhất

Với các rule nhị phân PASS=1, FAIL=0, unknown có điểm tiềm năng trong `[0,1]`:

\[
\mathrm{score}_{\mathrm{lower}}
=100\frac{P}{P+F+U+M}
\]

\[
\mathrm{score}_{\mathrm{upper}}
=100\frac{P+U+M}{P+F+U+M}
\]

Hai cận là **kịch bản tất cả phần chưa biết đều FAIL** và **tất cả phần chưa biết đều PASS**; **không phải khoảng tin cậy thống kê** hay lời dự đoán xác suất. Độ rộng:

\[
\mathrm{uncertainty\_width}
=100\frac{U+M}{P+F+U+M}.
\]

Nếu coverage thấp, độ rộng tăng. Chỉ có thể thu hẹp bằng cách **đo và nhận thêm chứng cứ** hoặc xác nhận N/A theo policy, không bằng cách tự điền 0/100.

### 6.2. Điểm có điều kiện trên phần đã đo

\[
\mathrm{score}_{\mathrm{decided\_only}}
=100\frac{P}{P+F}
\]

Chỉ hiển thị khi `P+F>0` và phải ghi rõ **“điểm trên phần đã quyết định”**. Đây không phải điểm chất lượng toàn dataset nếu còn U/M. Phần chưa biết có thể chứa lỗi nghiêm trọng, hoặc có thể hoàn toàn đúng.

### 6.3. Score khi mọi rule chưa có kết luận

Ví dụ `P=F=0`, `U+M>0`:

- `decision_coverage = 0%`.
- Khoảng `score_lower=0`, `score_upper=100` chỉ thể hiện **không biết gì**, không phải điểm 0/100 thật.
- `score_decided_only` **NULL/không công bố**, vì mẫu số bằng 0.
- Trạng thái `SCORE_UNRESOLVED`, không cấp chứng nhận chất lượng.

Nếu `P=F=U=M=0` do mọi rule N/A đã xác minh, báo `NOT_APPLICABLE`. Nếu **không có expected rule manifest**, báo `POLICY_OR_EXPECTED_SCOPE_MISSING` thay vì N/A.

### 6.4. Điểm cận không thay thế hard gates

Một dataset có `score_lower=95` và một rule **bảo vệ quyền riêng tư**/khóa pháp lý **FAIL** có thể **không được phép publish** dù điểm cao. Gate nên là quyết định riêng theo các rule bắt buộc:

```text
if verified_hard_fail:
    publish_gate = BLOCK
else if mandatory_evidence_unknown:
    publish_gate = HOLD_OR_REVIEW_PER_POLICY
else if score_meets_approved_threshold
        and coverage_meets_minimum
        and required_sources_complete:
    publish_gate = ELIGIBLE
else:
    publish_gate = REVIEW_OR_REMEDIATE
```

Một mức `ELIGIBLE` chưa có nghĩa tất cả consumer đã publish thành công; cần trạng thái thực thi và downstream checkpoints riêng.

## 7. Ví dụ điểm có thiếu, N/A và chưa đủ dữ liệu

Giả sử policy có sáu chiều, trọng số cố định tổng là **1,00**:

| Rule/chiều | Trọng số | Kết quả | Lý do |
| --- | ---: | --- | --- |
| Completeness | 0,30 | `PASS` | Các trường bắt buộc/manifest đã xác minh cho scope này. |
| Validity | 0,20 | `FAIL` | Có mã ngoài danh mục đã chốt. |
| Accuracy | 0,20 | `INSUFFICIENT_DATA` | Chứng từ nguồn đối soát chưa đến. |
| Uniqueness | 0,15 | `PASS` | Khóa đúng grain và source đã chốt. |
| Timeliness | 0,10 | `NOT_APPLICABLE` | Scope là backfill lịch sử có miễn realtime SLA đã phê duyệt. |
| Consistency | 0,05 | `MISSING_RESULT` | Job timeout, không có row kết quả. |

Tổng trọng số:

```text
P = 0.30 + 0.15 = 0.45
F = 0.20
U = 0.20
M = 0.05
N = 0.10

configured_weight = 1.00
applicable_weight = P + F + U + M = 0.90
decided_weight = P + F = 0.65
unknown_weight = U + M = 0.25

score_lower = 100 * 0.45 / 0.90 = 50.00
score_upper = 100 * (0.45 + 0.25) / 0.90 = 77.78
score_decided_only = 100 * 0.45 / 0.65 ≈ 69.23
decision_coverage = 100 * 0.65 / 0.90 ≈ 72.22%
unknown_weight_share = 100 * 0.25 / 0.90 ≈ 27.78%
```

**Cách hiển thị có trách nhiệm:** **“Điểm chất lượng chưa chốt: 50,00–77,78/100; đã quyết định 72,22% trọng số áp dụng; validity FAIL; accuracy thiếu reference; consistency job timeout.”** Không công bố một `69,23/100` duy nhất như thể toàn bộ rule đã được kiểm.

### 7.1. Vì sao timeliness N/A được loại khỏi mẫu số?

Chỉ nếu policy xác nhận **quy tắc realtime delivery không áp dụng cho nhóm backfill**. Những rule khác về thời gian, ví dụ dữ liệu lịch sử phải tới theo batch deadline, **vẫn có thể áp dụng**. Không lấy exemption cho một rule làm lý do bỏ toàn bộ chiều timeliness.

### 7.2. Nếu job consistency chạy lại và PASS

`M` giảm 0,05 và `P` tăng 0,05; mẫu số áp dụng vẫn 0,90:

```text
P = 0.50; F = 0.20; U = 0.20; M = 0; N = 0.10
lower = 100 * 0.50 / 0.90 ≈ 55.56
upper = 100 * 0.70 / 0.90 ≈ 77.78
coverage = 100 * 0.70 / 0.90 ≈ 77.78%
```

**Cận dưới tăng**, cận trên không đổi (vì trước đó consistency có thể PASS). Đây là hành vi mong đợi: việc đo xong làm **giảm bất định**.

### 7.3. Nếu accuracy được xác minh FAIL

`U` giảm 0,20; `F` tăng 0,20, khi mọi rule khác giữ nguyên và consistency vẫn missing:

```text
P = 0.45; F = 0.40; U = 0; M = 0.05; N = 0.10
lower = 50.00; upper = 100 * 0.50/0.90 ≈ 55.56
```

Điểm không được giữ ở mức `77,78` chỉ vì trước đây đã tưởng phần chưa biết sẽ đạt.

## 8. Điểm theo chiều, trọng số và hard gate

### 8.1. Hai tầng tổng hợp

Một thiết kế thường có:

1. **Rule → dimension:** rule trong một chiều (ví dụ completeness) có các `rule_weight`, được tổng hợp theo scope.
2. **Dimension → dataset score:** mỗi chiều có `dimension_weight` trong policy (completeness, validity, accuracy, consistency, uniqueness, timeliness).

Không nên **nhân trọng số dimension vào từng rule rồi lại nhân lần nữa** khi tổng hợp. Chọn rõ nơi áp dụng trọng số, ghi policy version và dùng cùng cách ở SQL, Java và dashboard.

### 8.2. Hai chiến lược với N/A

**Chiến lược A — Renormalize cho rule thực sự N/A:** loại trọng số khỏi mẫu số của **cùng scope**. Phù hợp với một rule không có ý nghĩa với cohort đó, nếu policy cho phép và có evidence.

**Chiến lược B — Giữ trọng số không được chuyển:** nếu chiều bắt buộc đối với toàn dataset nhưng một số rule không áp dụng, policy có thể yêu cầu **rule thay thế** để vẫn đo đủ chiều đó. Khi đó không được tự đem trọng số N/A sang các chiều khác. Cần xác định rule thay thế/coverage trước khi công bố score.

Trong ví dụ mục 7 dùng **chiến lược A**. Production phải ghi rõ chính sách và đối chiếu lịch sử khi tỷ trọng N/A thay đổi.

### 8.3. Không để trọng số tự thay đổi theo số lượng đo được

Nếu accuracy thường mất reference nhưng được **loại khỏi mẫu số** thay vì U, điểm dashboard sẽ tăng khi hệ thống kiểm accuracy ngừng hoạt động. Đây là **selection bias/metric gaming**. Chính sách tốt phải:

- Giữ `U/M` ở trọng số áp dụng.
- Yêu cầu evidence N/A và người/nguồn xác nhận.
- Báo weighted coverage theo source, dimension và toàn dataset.
- Thiết lập ngưỡng coverage tối thiểu và hard gates cho quy tắc quan trọng.
- Giám sát tỷ lệ N/A tăng đột ngột sau thay đổi policy/deploy.

### 8.4. Score theo dimension và score theo source

Đối với một bảng có 10 partitions, mỗi partition có `completeness_score` nhưng số bản ghi kỳ vọng chênh lệch lớn. Hai cách tổng hợp không tương đương:

- **Equal-partition weighting:** mỗi partition có trọng số như nhau; phù hợp SLA theo phân vùng.
- **Expected-record weighting:** cân theo số logical records kỳ vọng; phù hợp một số mục tiêu chất lượng trên record.

Chọn theo hợp đồng và đo cả hai nếu cần. **Không dùng observed row count** làm trọng số khi chính vấn đề là mất dữ liệu: partition thiếu sẽ có trọng số 0 và biến khỏi score.

## 9. PostgreSQL: định nghĩa manifest đánh giá và kết quả

Các câu SQL tiếp theo là **mô hình học tập trên PostgreSQL**, không giả định bảng đã tồn tại. Chúng chấm điểm tại grain **một expected rule instance trên mỗi `run_id + scope_key + rule_id`**. Nếu cùng rule cần chạy nhiều lần trên các partitions, mỗi partition có `scope_key` riêng; khi đổi policy, dùng run/policy version mới.

### 9.1. Bảng scope kỳ vọng và rule instances

```sql
CREATE SCHEMA IF NOT EXISTS dq_scoring;

-- Những scope đáng lẽ phải có đánh giá: sinh từ manifest,
-- rule schedule / data contract, KHÔNG sinh từ actual results.
CREATE TABLE dq_scoring.expected_scopes (
    run_id text NOT NULL,
    scope_key text NOT NULL,
    dataset_version text NOT NULL,
    policy_version text NOT NULL,
    expected_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, scope_key)
);

-- Một rule instance kỳ vọng với trọng số đã chốt.
CREATE TABLE dq_scoring.expected_rules (
    run_id text NOT NULL,
    scope_key text NOT NULL,
    rule_id text NOT NULL,
    dimension text NOT NULL,
    rule_version text NOT NULL,
    policy_version text NOT NULL,
    weight numeric(12,6) NOT NULL CHECK (weight > 0),
    hard_gate boolean NOT NULL,
    PRIMARY KEY (run_id, scope_key, rule_id),
    FOREIGN KEY (run_id, scope_key)
        REFERENCES dq_scoring.expected_scopes(run_id, scope_key)
);
```

Một policy có thể cho sáu chiều mỗi chiều một trọng số, như mục 7. Nếu một chiều chứa nhiều rule, `weight` trong bảng cần là **trọng số cuối đã phân bổ cho từng expected instance**, không đồng thời nhập `dimension_weight` rồi nhân lại lần hai.

**Điều kiện dữ liệu phải được xác minh:** mỗi scope cần một tập expected rules đã được policy phê duyệt, trọng số không âm và tổng đúng chuẩn (ví dụ 1,00), rule IDs không bị thiếu khi xuất manifest. Primary key chỉ bảo đảm không trùng; nó **không bảo đảm danh mục expected rules đã đầy đủ** nếu catalog đầu vào sai.

### 9.2. Bảng kết quả thực tế, tách thực thi và chất lượng

```sql
CREATE TABLE dq_scoring.actual_rule_results (
    run_id text NOT NULL,
    scope_key text NOT NULL,
    rule_id text NOT NULL,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','FAILED','TIMEOUT','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    applicability_verified boolean NOT NULL DEFAULT false,
    reason_code text,
    evidence_ref text,
    evaluated_at timestamptz,
    reference_version text,
    PRIMARY KEY (run_id, scope_key, rule_id)
);
```

`quality_outcome` có thể `NULL` khi job không hoàn tất. Không cho `NOT_APPLICABLE` chỉ vì một rule chưa chạy. Để ngăn output giả, tầng ghi kết quả cần ràng buộc business validation: PASS/FAIL có evidence xác nhận; N/A có evidence applicability; U có reason và kế hoạch recheck, theo rule policy. SQL ở phần tiếp theo chuẩn hóa các kết quả không đáp ứng điều kiện thành `MISSING_RESULT` trong **tầng scoring**, vẫn giữ raw result để điều tra.

### 9.3. Kiểm expected scopes không có rule nào

```sql
SELECT
    s.run_id,
    s.scope_key,
    s.policy_version,
    s.dataset_version
FROM dq_scoring.expected_scopes AS s
WHERE s.run_id = :run_id
  AND NOT EXISTS (
      SELECT 1
      FROM dq_scoring.expected_rules AS e
      WHERE e.run_id = s.run_id
        AND e.scope_key = s.scope_key
  );
```

Khi truy vấn này trả row, đó là **lỗi cấu hình kỳ vọng hoặc một scope được policy miễn toàn bộ nhưng chưa ghi chứng cứ**. Không gán 100 điểm và cũng không tự coi `NOT_APPLICABLE`. Một dataset không xuất hiện ở cả bảng `expected_scopes` còn cần đối chiếu **manifest dataset/source bên ngoài bảng này**; không có dòng nào không phải bằng chứng không có scope cần đánh giá.

### 9.4. Kiểm trọng số policy và rule lạ

```sql
SELECT
    run_id, scope_key,
    COUNT(*) AS expected_rule_count,
    SUM(weight) AS configured_weight
FROM dq_scoring.expected_rules
WHERE run_id = :run_id
GROUP BY run_id, scope_key
HAVING ABS(SUM(weight) - 1.0::numeric) > 0.000001;
```

`1,00` ở đây là một **quy ước policy ví dụ**; có hệ thống dùng thang trọng số khác. Dấu hiệu là tổng **không đúng chuẩn mà policy tuyên bố**, không phải số 1 luôn bắt buộc.

```sql
-- Actual results không nằm trong danh sách expected phải được
-- điều tra; không tự cộng thêm vào điểm của run.
SELECT
    r.run_id, r.scope_key, r.rule_id, r.execution_status
FROM dq_scoring.actual_rule_results AS r
LEFT JOIN dq_scoring.expected_rules AS e
  ON e.run_id = r.run_id
 AND e.scope_key = r.scope_key
 AND e.rule_id = r.rule_id
WHERE r.run_id = :run_id
  AND e.rule_id IS NULL;
```

Rule phát sinh ngoài expected có thể do worker dùng policy version khác hoặc replay nhầm run. Phải xác định nguyên nhân, không tự đưa vào score gây thay đổi trọng số giữa các lần chạy.

## 10. PostgreSQL: tìm missing, N/A thiếu chứng cứ và U thật

### 10.1. Không bắt đầu từ actual results

Để thấy cả rule chưa chạy, truy vấn phải bắt đầu từ **expected_rules** rồi `LEFT JOIN` vào actual:

```sql
WITH evaluations AS (
    SELECT
        e.run_id,
        e.scope_key,
        e.rule_id,
        e.dimension,
        e.policy_version,
        e.weight,
        e.hard_gate,
        r.execution_status,
        r.quality_outcome,
        r.applicability_verified,
        r.reason_code,
        r.evidence_ref,
        r.reference_version,
        CASE
            WHEN r.rule_id IS NULL
                THEN 'MISSING_RESULT'
            WHEN r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_scoring.expected_rules AS e
    LEFT JOIN dq_scoring.actual_rule_results AS r
      ON r.run_id = e.run_id
     AND r.scope_key = e.scope_key
     AND r.rule_id = e.rule_id
    WHERE e.run_id = :run_id
)
SELECT
    run_id, scope_key, rule_id, dimension, weight,
    hard_gate, execution_status, quality_outcome,
    effective_outcome, reason_code, evidence_ref
FROM evaluations
ORDER BY scope_key, dimension, rule_id;
```

### 10.2. Tại sao kết quả “N/A nhưng không có chứng cứ” không bị loại?

Một actual row:

```text
quality_outcome         = NOT_APPLICABLE
applicability_verified  = false
evidence_ref            = NULL
execution_status        = SUCCEEDED
```

Chưa đủ bằng chứng miễn nên `effective_outcome=MISSING_RESULT` để scoring **không bỏ trọng số này khỏi mẫu số**. Tuy nhiên phải giữ `quality_outcome` gốc và nêu reason `INVALID_NA_EVIDENCE` trong vận hành để yêu cầu sửa/chứng minh. Việc “missing” ở đây là **kết quả có thể tin dùng bị thiếu**, không phải thiếu row vật lý.

### 10.3. Dữ liệu tham chiếu đến trễ không tự thành N/A

```text
Rule: CUSTOMER_EXISTS_IN_VERIFIED_REGISTRY
Reference: customers_snapshot_v12
Reference readiness: false (chưa qua watermark)
Quality outcome: INSUFFICIENT_DATA
Execution: SUCCEEDED
Action: RECHECK when reference ready
```

Rule rõ ràng **áp dụng cho đơn có customer**, chỉ chưa kiểm được vì registry chưa hoàn tất. N/A ở đây sẽ làm score đẹp giả. Một rule readiness/timeliness riêng có thể FAIL khi vượt SLA của registry.

### 10.4. Missing từ job lỗi khác U có kết quả

| Trường hợp | Result row | Quality | Execution | Effective for score |
| --- | --- | --- | --- | --- |
| Worker chưa được khởi chạy | Không | — | NOT_STARTED suy từ orchestration | `MISSING_RESULT`. |
| Worker timeout trước khi ghi | Có hoặc không | NULL hoặc stale | TIMEOUT | `MISSING_RESULT`. |
| Worker chạy được, phát hiện source chưa chốt | Có | U có reason | SUCCEEDED | `INSUFFICIENT_DATA`. |
| Worker trả N/A nhưng scope chưa xác minh | Có | N/A thiếu evidence | SUCCEEDED | `MISSING_RESULT` + metadata alert. |
| Worker chạy và rule FAIL có proof | Có | FAIL | SUCCEEDED | `FAIL`. |

**Không ghi đè U thành MISSING chỉ vì cần recheck**: U là một kết quả có giá trị, phản ánh đúng việc chưa thể xác định. Ngược lại, missing result không được báo là U do source nếu không có evidence từ run.

## 11. PostgreSQL: tính cận điểm, coverage và hard gate

Dựa trên `expected_rules` và `actual_rule_results` ở mục 9, cần tính `P/F/U/M/N` trên cùng phạm vi. Câu SQL sau lặp lại logic quy đổi kết quả để là **ví dụ có thể đọc độc lập**:

```sql
WITH normalized AS (
    SELECT
        e.run_id,
        e.scope_key,
        e.rule_id,
        e.dimension,
        e.weight,
        e.hard_gate,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_scoring.expected_rules AS e
    LEFT JOIN dq_scoring.actual_rule_results AS r
      ON r.run_id = e.run_id
     AND r.scope_key = e.scope_key
     AND r.rule_id = e.rule_id
    WHERE e.run_id = :run_id
),
weights AS (
    SELECT
        run_id,
        scope_key,
        SUM(weight) AS configured_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'PASS'
        ), 0::numeric) AS pass_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'FAIL'
        ), 0::numeric) AS fail_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'INSUFFICIENT_DATA'
        ), 0::numeric) AS insufficient_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'MISSING_RESULT'
        ), 0::numeric) AS missing_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'NOT_APPLICABLE'
        ), 0::numeric) AS na_weight,
        COUNT(*) FILTER (
            WHERE effective_outcome = 'MISSING_RESULT'
        ) AS missing_result_rules,
        COUNT(*) FILTER (
            WHERE hard_gate IS TRUE
              AND effective_outcome = 'FAIL'
        ) AS hard_fail_count,
        COUNT(*) FILTER (
            WHERE hard_gate IS TRUE
              AND effective_outcome IN (
                  'MISSING_RESULT','INSUFFICIENT_DATA'
              )
        ) AS hard_unknown_count
    FROM normalized
    GROUP BY run_id, scope_key
),
totals AS (
    SELECT
        *,
        pass_weight + fail_weight
          + insufficient_weight + missing_weight
            AS applicable_weight,
        pass_weight + fail_weight AS decided_weight,
        insufficient_weight + missing_weight AS unknown_weight
    FROM weights
)
SELECT
    run_id,
    scope_key,
    configured_weight,
    applicable_weight,
    pass_weight,
    fail_weight,
    insufficient_weight,
    missing_weight,
    na_weight,
    missing_result_rules,
    hard_fail_count,
    hard_unknown_count,
    ROUND(
        100 * pass_weight
        / NULLIF(applicable_weight, 0), 2
    ) AS score_lower,
    ROUND(
        100 * (pass_weight + unknown_weight)
        / NULLIF(applicable_weight, 0), 2
    ) AS score_upper,
    ROUND(
        100 * pass_weight
        / NULLIF(decided_weight, 0), 2
    ) AS score_decided_only,
    ROUND(
        100 * decided_weight
        / NULLIF(applicable_weight, 0), 2
    ) AS decision_coverage_percent,
    CASE
        WHEN applicable_weight = 0
            THEN 'NOT_APPLICABLE'
        WHEN unknown_weight > 0
            THEN 'SCORE_PARTIAL'
        ELSE 'SCORE_COMPLETE'
    END AS scoring_status,
    CASE
        WHEN hard_fail_count > 0
            THEN 'BLOCK'
        WHEN applicable_weight = 0
            THEN 'NOT_APPLICABLE'
        WHEN hard_unknown_count > 0
            THEN 'HOLD_REQUIRED_EVIDENCE'
        WHEN unknown_weight > 0
            THEN 'REVIEW_PARTIAL_COVERAGE'
        WHEN 100 * pass_weight
             / NULLIF(applicable_weight, 0) >= :minimum_score
            THEN 'ELIGIBLE'
        ELSE 'REMEDIATE_LOW_SCORE'
    END AS publish_gate_proposal
FROM totals
ORDER BY run_id, scope_key;
```

### 11.1. Cách đọc đúng SQL

- `NULLIF(...,0)` tránh chia cho 0. `score_lower/upper=NULL` khi không có trọng số áp dụng, **không tự là 100**.
- `MISSING_RESULT` và U **vẫn nằm trong `applicable_weight`**, chỉ N/A có chứng cứ mới rời mẫu số.
- `score_decided_only` là phụ trợ. **Không được lấy nó làm score toàn bộ dataset** khi `SCORE_PARTIAL`.
- `hard_fail_count` là tín hiệu độc lập, không bị điểm trung bình cao che mất.
- `publish_gate_proposal` là đề xuất theo policy minh họa; production cần kiểm các hard rules thực sự bắt buộc, deadline, nguồn kỳ vọng, độ bao phủ tối thiểu và quyền phê duyệt trước khi phát hành.
- `SCORE_COMPLETE` chỉ nghĩa không còn unknown trong **expected rule set**; nó **không có nghĩa đạt chất lượng**. Có thể có nhiều FAIL.
- CTE bắt đầu từ `expected_rules`. Nếu một expected scope **không có expected rule nào**, nó **không xuất hiện ở kết quả này**: phải kiểm bằng truy vấn mục 9.3 và chặn đánh giá tổng hợp.
- Câu SQL giả định bảng actual có đúng **một kết quả mỗi key**. Nếu join nhân dòng hoặc policy thiếu uniqueness, điểm có thể bị tính sai.

### 11.2. Xác minh chống làm đẹp score bằng N/A

Khi N/A tăng đột ngột:

```sql
SELECT
    run_id,
    scope_key,
    COUNT(*) FILTER (
        WHERE quality_outcome = 'NOT_APPLICABLE'
    ) AS na_declared_rows,
    COUNT(*) FILTER (
        WHERE quality_outcome = 'NOT_APPLICABLE'
          AND (
              applicability_verified IS DISTINCT FROM TRUE
              OR NULLIF(BTRIM(evidence_ref), '') IS NULL
          )
    ) AS na_without_verified_evidence
FROM dq_scoring.actual_rule_results
WHERE run_id = :run_id
GROUP BY run_id, scope_key;
```

Vẫn cần so với `expected_rules` để thấy các rule **không hề có actual row**; truy vấn chỉ dựa actual ở đây cố ý chỉ đo **chất lượng metadata N/A được gửi**, không được dùng làm coverage tổng.

## 12. Java 17: tính điểm bảo toàn trạng thái chưa biết

Đoạn Java dưới đây tính điểm cho **một scope trong một run** từ tập expected rule instances đã được tạo trước. Nó không tự truy vấn database, không tự chọn rule và không ghi ledger; caller phải lấy đúng snapshot/policy, tạo các instances với `submittedOutcome=null` khi actual result **không có**, rồi truyền vào hàm.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class QualityScoreWithUnknowns {
    private static final BigDecimal ZERO = BigDecimal.ZERO;
    private static final BigDecimal HUNDRED =
        BigDecimal.valueOf(100);

    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA,
        NOT_APPLICABLE, MISSING_RESULT
    }

    public enum Execution {
        SUCCEEDED, FAILED, TIMEOUT, NOT_STARTED
    }

    public record RuleInstance(
        String ruleId,
        String dimension,
        BigDecimal weight,
        boolean hardGate,
        Execution execution,
        Outcome submittedOutcome,
        boolean applicabilityVerified,
        String evidenceRef,
        String reasonCode
    ) {}

    public record ScoreResult(
        String scoringStatus,
        String publishGateProposal,
        BigDecimal configuredWeight,
        BigDecimal applicableWeight,
        BigDecimal passWeight,
        BigDecimal failWeight,
        BigDecimal insufficientWeight,
        BigDecimal missingWeight,
        BigDecimal naWeight,
        BigDecimal lower,
        BigDecimal upper,
        BigDecimal decidedOnly,
        BigDecimal decisionCoverage,
        int hardFailCount,
        int hardUnknownCount
    ) {}

    public static ScoreResult score(
        List<RuleInstance> expected,
        BigDecimal minimumPassingScore
    ) {
        Objects.requireNonNull(expected, "expected");
        Objects.requireNonNull(
            minimumPassingScore, "minimumPassingScore"
        );
        if (minimumPassingScore.compareTo(ZERO) < 0
                || minimumPassingScore.compareTo(HUNDRED) > 0) {
            throw new IllegalArgumentException(
                "Score threshold must be in [0,100]");
        }

        // Không có manifest không phải all N/A hoặc score 100.
        if (expected.isEmpty()) {
            return new ScoreResult(
                "MISSING_EXPECTED_RULES", "BLOCK_CONFIGURATION",
                ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO,
                null, null, null, null, 0, 0
            );
        }

        BigDecimal configured = ZERO;
        BigDecimal pass = ZERO;
        BigDecimal fail = ZERO;
        BigDecimal insufficient = ZERO;
        BigDecimal missing = ZERO;
        BigDecimal na = ZERO;
        int hardFail = 0;
        int hardUnknown = 0;
        Set<String> ruleIds = new HashSet<>();

        for (RuleInstance item : expected) {
            Objects.requireNonNull(item, "rule instance");
            if (blank(item.ruleId())
                    || blank(item.dimension())
                    || item.weight() == null
                    || item.weight().compareTo(ZERO) <= 0
                    || !ruleIds.add(item.ruleId())) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate expected rule instance");
            }
            BigDecimal weight = item.weight();
            configured = configured.add(weight);
            Outcome effective = normalize(item);

            switch (effective) {
                case PASS -> pass = pass.add(weight);
                case FAIL -> {
                    fail = fail.add(weight);
                    if (item.hardGate()) hardFail++;
                }
                case INSUFFICIENT_DATA -> {
                    insufficient = insufficient.add(weight);
                    if (item.hardGate()) hardUnknown++;
                }
                case MISSING_RESULT -> {
                    missing = missing.add(weight);
                    if (item.hardGate()) hardUnknown++;
                }
                case NOT_APPLICABLE -> na = na.add(weight);
            }
        }

        BigDecimal unknown = insufficient.add(missing);
        BigDecimal decided = pass.add(fail);
        BigDecimal applicable = decided.add(unknown);
        BigDecimal lower = percent(pass, applicable);
        BigDecimal upper = percent(
            pass.add(unknown), applicable);
        BigDecimal decidedOnly = percent(pass, decided);
        BigDecimal coverage = percent(decided, applicable);

        String scoringStatus;
        if (applicable.signum() == 0) {
            scoringStatus = "NOT_APPLICABLE";
        } else if (unknown.signum() > 0) {
            scoringStatus = "SCORE_PARTIAL";
        } else {
            scoringStatus = "SCORE_COMPLETE";
        }

        String gate;
        if (hardFail > 0) {
            gate = "BLOCK";
        } else if (applicable.signum() == 0) {
            gate = "NOT_APPLICABLE";
        } else if (hardUnknown > 0) {
            gate = "HOLD_REQUIRED_EVIDENCE";
        } else if (unknown.signum() > 0) {
            gate = "REVIEW_PARTIAL_COVERAGE";
        } else if (lower.compareTo(minimumPassingScore) >= 0) {
            gate = "ELIGIBLE";
        } else {
            gate = "REMEDIATE_LOW_SCORE";
        }

        return new ScoreResult(
            scoringStatus, gate,
            configured, applicable,
            pass, fail, insufficient, missing, na,
            lower, upper, decidedOnly, coverage,
            hardFail, hardUnknown
        );
    }

    // Normalize chỉ số đáng tin để scoring. Giữ submitted
    // và execution gốc ở ledger phục vụ điều tra.
    private static Outcome normalize(RuleInstance r) {
        if (r.execution() != Execution.SUCCEEDED
                || r.submittedOutcome() == null) {
            return Outcome.MISSING_RESULT;
        }
        return switch (r.submittedOutcome()) {
            case NOT_APPLICABLE ->
                r.applicabilityVerified()
                    && !blank(r.evidenceRef())
                    ? Outcome.NOT_APPLICABLE
                    : Outcome.MISSING_RESULT;
            case PASS, FAIL ->
                !blank(r.evidenceRef())
                    ? r.submittedOutcome()
                    : Outcome.MISSING_RESULT;
            case INSUFFICIENT_DATA ->
                !blank(r.reasonCode())
                    ? Outcome.INSUFFICIENT_DATA
                    : Outcome.MISSING_RESULT;
            case MISSING_RESULT -> Outcome.MISSING_RESULT;
        };
    }

    private static BigDecimal percent(
        BigDecimal numerator, BigDecimal denominator
    ) {
        if (denominator.signum() == 0) {
            return null;
        }
        return numerator.multiply(HUNDRED).divide(
            denominator, 2, RoundingMode.HALF_UP
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 12.1. Vì sao code chỉ nhận expected, không nhận actual list?

Thực tế, caller phải đọc **expected instances** rồi ánh xạ result theo key `run_id + scope_key + rule_id`. Dù actual result vắng, expected instance **vẫn phải nằm trong danh sách**. Nếu caller chỉ truyền các rule đã chạy, scorer không thể phát hiện thiếu và sẽ công bố điểm đẹp giả.

### 12.2. Những giới hạn cần bổ sung ở production

- Hàm chỉ kiểm trùng `ruleId` trong **một scope**; caller phải kiểm đúng dataset version, scope, rule version, nguồn và policy version trước khi truyền.
- Chưa kiểm tổng `configuredWeight` bằng tổng trọng số mà policy phê duyệt; cần thêm **manifest checksum, rule catalog reconciliation** và kiểm thay đổi weight.
- `evidenceRef` hiện chỉ kiểm **không rỗng**, không tự chứng minh chứng từ đáng tin; dịch vụ evidence phải xác minh quyền, nội dung, version và tính hiệu lực.
- `MISSING_RESULT` được giữ riêng với U; muốn điều tra lý do cụ thể cần thêm `executionStatus`, timeout reason và worker ID trong ledger.
- `ELIGIBLE` mới là một **đề xuất** trong scorer. Production còn cần kiểm completeness nguồn, SLA, hard gates và policy risk tier trước khi publish.
- Nếu quality rule tạo **giá trị liên tục từ 0 đến 1**, không thể dùng công thức PASS/FAIL nguyên xi: phải định nghĩa contribution `weight * verified_score`, khoảng cận khả dĩ cho phần chưa biết, rồi tính cùng nguyên tắc mẫu số.
- Rule có applicability không chắc chắn không được tự tính N/A. Nếu miễn theo cohort, cần chứng cứ từ catalog/contract ở đúng thời điểm.
- Với score tiền/financial ratio khác, không lạm dụng `BigDecimal` để thay thế kiểm lỗi measurement; ở đây BigDecimal dùng để tính **trọng số và chia tỷ lệ** ổn định.

### 12.3. Ca test bắt buộc

| Tình huống | Kết quả |
| --- | --- |
| 0,30 PASS, 0,20 FAIL, 0,20 U, 0,15 PASS, 0,10 N/A, 0,05 missing | Cận `50,00–77,78`; coverage `72,22%`. |
| N/A có `applicabilityVerified=false` | Chuyển thành `MISSING_RESULT` cho scoring, không loại weight. |
| Rule PASS nhưng `execution=TIMEOUT` | Không tin PASS cũ; `MISSING_RESULT`. |
| Rule FAIL có evidence và là hard gate | `publishGateProposal=BLOCK` ngay cả khi điểm số cao. |
| Tất cả rule là N/A hợp lệ | `scoringStatus=NOT_APPLICABLE`, lower/upper NULL. |
| Empty expected list | `MISSING_EXPECTED_RULES`, gate BLOCK_CONFIGURATION. |
| Tất cả rule U/M, không có P/F | Cận `0–100`, `decidedOnly=NULL`, coverage 0. |
| Trọng số âm/0 hoặc trùng rule ID | Từ chối input, không công bố score. |
| U chuyển thành PASS qua recheck | Cận dưới tăng/không giảm; upper không cần tăng. |
| U chuyển thành FAIL qua recheck | Cận trên giảm/không tăng; lower giữ nguyên. |

## 13. Rule chưa đủ dữ liệu: khi nào recheck, khi nào fail SLA?

### 13.1. Những lý do U nên được mã hóa riêng

| Reason code | Ý nghĩa | Sự kiện mở khóa đánh giá lại |
| --- | --- | --- |
| `REFERENCE_NOT_READY` | Snapshot cha/registry chưa chốt. | Reference watermark đạt và version được công bố. |
| `SOURCE_NOT_COMPLETE` | Event IDs/partition kỳ vọng chưa đủ. | Manifest đối soát source đạt. |
| `MIN_SAMPLE_NOT_MET` | Không đủ cỡ mẫu để suy kết luận theo chính sách. | Thêm kỳ hợp lệ hoặc chuyển cohort theo policy. |
| `MISSING_BUSINESS_CONTEXT` | Chưa biết event type, timezone, applicability. | Bổ sung trường/ngữ nghĩa hoặc reviewer xác nhận. |
| `CONFLICTING_EVIDENCE` | Nguồn đối chứng mâu thuẫn nhau. | Có bản phân xử/trust hierarchy được duyệt. |
| `OUTDATED_REFERENCE_VERSION` | Chưa có reference version tương thích. | Rebuild/snapshot theo policy. |
| `SCOPE_UNVERIFIED` | Không biết metric áp dụng cho tenant/cohort nào. | Xác nhận scope trong catalog. |

Một U phải có `owner`, `reason_code`, thời điểm đánh giá, reference/snapshot version và `recheck_at`. Khi đến hạn không thể suy “đã trôi thời gian nên FAIL dữ liệu”; cần **một rule freshness/timeliness hoặc operational SLA riêng** quyết định việc chờ quá hạn có vi phạm hay không.

### 13.2. Missing result cần theo dõi execution

Nếu worker timeout:

- Không ghi `quality_outcome=FAIL` chỉ vì thực thi thất bại.
- Có thể **giữ publish** theo fail-closed policy trên hệ thống rủi ro cao, nhưng hành động HOLD không đồng nghĩa data FAIL.
- Ghi execution failure, retry budget, batch ID, job attempt, reason và owners.
- Chặn việc dùng **stale result từ run cũ** như thể mới kiểm thành công.
- Khi retry hoàn tất, tạo quyết định mới có version/audit; không âm thầm sửa kết quả snapshot đã xuất bản mà không ghi lineage.

### 13.3. Kịch bản N/A có lịch sử

Một nguồn mới được miễn rule `REALTIME_5_MINUTES_SLA` trong giai đoạn backfill có approval đến ngày D. Sau ngày D, dữ liệu chuyển sang luồng realtime, rule bắt đầu áp dụng.

```text
Until effective date D:
  rule = REALTIME_5_MINUTES_SLA
  applicability = NOT_APPLICABLE_VERIFIED
  evidence_ref = approved-backfill-exemption

From D:
  same rule now APPLICABLE for live events
  missing result -> MISSING_RESULT
  watermark unavailable -> INSUFFICIENT_DATA
  verified late -> FAIL
```

Một kết quả N/A cũ không thể kéo dài vô hạn chỉ vì code cache decision. Policy phải có `effective_from/effective_to`, scope, rule version và cơ chế kiểm hết hạn exemption.

## 14. Vận hành scoring pipeline có thể kiểm toán

### 14.1. Luồng đánh giá không mất expected rules

```mermaid
flowchart TD
    A["Catalog + policy version + source manifest"] --> B["Expected scopes & rule instances"]
    B --> C["Schedule rules by scope"]
    C --> D["Rule runner + reference readiness"]
    D --> E["Actual rule results + execution metadata"]
    B --> F["LEFT JOIN expected to actual"]
    E --> F
    F --> G{"Outcome/evidence hợp lệ?"}
    G -->|Yes| H["PASS/FAIL/U/N/A verified"]
    G -->|No| I["MISSING_RESULT + metadata alert"]
    H --> J["Weighted P/F/U/M/N + lower/upper bounds"]
    I --> J
    J --> K["Hard gates + source arrival coverage"]
    K --> L["Score snapshot + evidence ledger"]
    L --> M["Dashboard score/coverage/status"]
    I --> N["Retry/recheck + owner + SLA"]
    H --> N
    N --> E
```

Một lần retry phải gắn `run_id/scope_key/rule_id/attempt_id`. Decision nào được dùng làm output scoring cần có **policy lựa chọn kết quả cuối** (ví dụ attempt thành công mới nhất theo thời điểm chốt); không tự nhân dòng khi join nhiều attempts.

### 14.2. Run hoàn thành không đồng nghĩa quality complete

Để tránh thiếu thông tin, có thể biểu diễn:

```text
collection_status  = ALL_EXPECTED_RESULTS_ACCOUNTED_FOR
execution_status   = PARTIAL_FAILURE
scoring_status     = SCORE_PARTIAL
quality_gate       = HOLD_REQUIRED_EVIDENCE
source_readiness   = SOURCE_INCOMPLETE
```

Hoặc pipeline đã chạy hoàn tất nhưng reference chưa tới:

```text
collection_status  = ALL_EXPECTED_RESULTS_ACCOUNTED_FOR
execution_status   = SUCCEEDED
scoring_status     = SCORE_PARTIAL (rule U)
quality_gate       = HOLD_REQUIRED_EVIDENCE
source_readiness   = REFERENCE_NOT_READY
```

Hai tình huống này đều chưa đủ điểm nhưng nguyên nhân và owner **khác nhau**. Một job chạy thành công trả U có thể là hành vi **đúng về mặt đo lường**, cần chờ input. Một job timeout cần đội vận hành sửa execution.

### 14.3. Snapshot bất biến và tái tính

Kết quả score phải có `score_version`, `as_of`, `policy_version`, `expected_rule_manifest_hash`, `reference_version`, `result_attempt_version` và cách xử lý N/A/U/M. Khi reference đến muộn, tính lại **score version mới** với evidence mới. Không xóa khoảng score cũ vì người dùng cần giải thích tại sao dashboard hôm qua có coverage 60% nhưng hôm nay đã lên 100%.

Nếu các consumer đã dùng score cũ cho quyết định downstream, cần lineage và cơ chế update/correction, không tự ghi đè các báo cáo đã chốt như thể score trước đó chưa từng tồn tại.

## 15. Dashboard: hiển thị điểm và độ tin cậy

### 15.1. Điểm cần có nhãn trạng thái

Một ô dashboard chỉ ghi `84/100` gây hiểu nhầm nếu 40% trọng số chưa đo. Giao diện nên hiển thị:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `score_lower–upper` | `50,00–77,78` | Khoảng được hỗ trợ từ phần biết và chưa biết. |
| `scoring_status` | `SCORE_PARTIAL` | Điểm chưa được chốt. |
| `decision_coverage` | `72,22%` | Phần trọng số áp dụng có P/F. |
| `PASS / FAIL / U / M / N` | `0,45 / 0,20 / 0,20 / 0,05 / 0,10` | Tách nguyên nhân. |
| `hard_fail_count` | `0` hay `1` | Quyết định chặn độc lập score. |
| `source_coverage` | `97%` | Phân biệt nguồn chưa đến với điểm trên dữ liệu đã có. |
| `policy_version` | `quality-score-v4` | So sánh có cùng chính sách. |
| `last_evaluated_at` | `2026-12-10T10:30+07:00` | Kịp thời của kết luận. |
| `next_recheck_at` | `2026-12-10T14:00+07:00` | Người vận hành biết bao giờ cần cập nhật. |

Không dùng màu xanh/biểu tượng “đạt” cho `SCORE_PARTIAL` chỉ vì `score_decided_only` cao. Bảng drill-down phải cho thấy rule nào U/M/N và ai chịu trách nhiệm.

### 15.2. Cảnh báo có thể hành động

| Cảnh báo | Điều kiện | Hành động |
| --- | --- | --- |
| `MISSING_RESULT_SPIKE` | Trọng số M tăng so baseline vận hành. | Điều tra job scheduler, executor, permission, write path. |
| `NA_SHARE_SPIKE` | N/A tăng theo policy/source sau deploy. | Kiểm applicability/evidence và người phê duyệt. |
| `INSUFFICIENT_DATA_OVER_SLA` | Rule U quá hạn recheck. | Kiểm reference/source readiness và SLA. |
| `LOW_DECISION_COVERAGE` | Coverage dưới threshold. | Không cấp chứng nhận/publish nếu policy yêu cầu. |
| `HARD_RULE_FAILED` | Rule mandatory FAIL được xác minh. | Block/reprocess đúng destination. |
| `POLICY_MANIFEST_GAP` | Expected scopes/rules thiếu hoặc tổng weight sai. | Block score, sửa catalog/manifest. |
| `SCORE_VERSION_DRIFT` | So điểm từ các policy/weight khác nhau. | Gắn nhãn không comparable hoặc restate có phê duyệt. |

**Không lấy giảm số cảnh báo làm mục tiêu chính** nếu nó khiến hệ thống dùng N/A nhiều hơn hoặc bỏ rule khó để cải thiện điểm.

### 15.3. Thước đo quan trọng cho chính quy trình chấm điểm

\[
\mathrm{evidence\_coverage}
=\frac{\text{trọng số PASS + FAIL có evidence tin dùng}}
{\text{tổng trọng số áp dụng}}
\]

Theo dõi thêm: `mean_recheck_latency`, `time_to_resolve_U`, `execution_success_share`, `result_collection_coverage`, `na_evidence_validity_share`, số source/partition bị thiếu, thời gian giữ score pending, score volatility khi reference được cập nhật.

Một số đo khác là **coverage có trọng số của chiều quan trọng**; tổng coverage 95% nhưng toàn bộ 5% chưa đo nằm ở rule bảo vệ dữ liệu nhạy cảm có thể vẫn không an toàn.

## 16. Những tình huống biên và bẫy tính điểm

### 16.1. Không có dữ liệu vì kỳ nghỉ hợp lệ

Một cửa hàng đóng cửa vào Chủ nhật theo lịch đã được phê duyệt, manifest độc lập kỳ vọng **0 đơn**. Rule `NO_MISSING_EXPECTED_ORDERS` có thể **PASS**: đúng kỳ vọng không có đơn thiếu. Nhưng rule `AVERAGE_ORDER_AMOUNT` có mẫu số 0, nên kết quả có thể **NOT_APPLICABLE** hoặc **INSUFFICIENT_DATA** tùy định nghĩa metric và hợp đồng; **không được tự tính mean=0** rồi coi giá trị 0 là con số kinh doanh có ý nghĩa.

Ngược lại, nếu manifest kỳ vọng 2.000 đơn nhưng thực nhận 0 sau hạn chốt, rule completeness có thể `FAIL` và các rule accuracy trên record kỳ này **không thể dùng việc không có record** làm bằng chứng PASS.

### 16.2. Không có số đo nhưng reference chưa chốt

Rule `CUSTOMER_REFERENCE_EXISTS` áp dụng cho mọi đơn có customer ID. Nếu snapshot khách hàng tới muộn, không được `NOT_APPLICABLE` vì khó thực hiện. Ghi `INSUFFICIENT_DATA` + `REFERENCE_NOT_READY`, giữ trọng số trong mẫu số, đợi watermark và recheck. Nếu quá deadline, báo rule timeliness/source SLA riêng để chủ động vận hành.

### 16.3. Scope mới chưa từng có trong lịch sử

Một nguồn/segment được ra mắt ngày D chưa có baseline. Metric `DISTRIBUTION_DRIFT_PSI` có thể `INSUFFICIENT_DATA` do chưa đủ lịch sử, hoặc N/A nếu **policy định nghĩa rõ không đo drift trước khi có một số kỳ đã được phê duyệt**. Tuy nhiên rule completeness, schema validity, uniqueness và source freshness vẫn áp dụng. Không miễn cả chương “chất lượng” chỉ vì metric PSI không tính được.

### 16.4. N/A tăng làm score có vẻ cao hơn

Kỳ trước 10 rule áp dụng, 8 PASS, 2 FAIL: score 80%. Kỳ sau có 2 rule FAIL bị chuyển thành N/A **không có evidence**, chỉ còn 8 rule PASS: dashboard ngây thơ báo 100%.

**Đúng:** N/A không được chấp nhận khi không có bằng chứng applicability; hai rule đó phải giữ trạng thái unknown/invalid metadata, được đối soát với policy. Nếu N/A thật do scope thay đổi, điểm hai kỳ cũng **không hoàn toàn comparable** vì tập rule áp dụng khác; cần báo số trọng số N/A, coverage và dùng chung benchmark nếu muốn phân tích xu hướng.

### 16.5. Rule lỗi vì scheduler nhưng vẫn có score cũ

Worker tạo score từ run `R1` lúc 10:00 rồi timeout ở run `R2` lúc 11:00. Không được copy PASS của R1 vào R2 như thể đã kiểm. Nếu chính sách cho phép **stale evidence grace period**, phải công bố nó là một fallback có thời hạn, ghi `evidence_as_of`/`staleness` và ngưỡng rủi ro; không ghi `execution_status=SUCCEEDED` giả cho R2.

### 16.6. Nhiều lần chạy trên cùng rule

Một rule đầu tiên trả U, retry sau đó trả PASS, rồi một replay trễ gửi lại U. Nếu ghi vào cùng bảng không có version/attempt protocol, trạng thái có thể quay ngược. Cần:

- `attempt_id`, `decision_version`, `reference_version`, `evaluated_at`.
- Quy tắc chọn kết quả authoritative theo phiên bản được phê duyệt.
- Idempotency key tránh ghi/đếm đôi kết quả retry.
- Chỉ update materialized projection sau khi ledger đã lưu lịch sử.
- Không tự áp `last message wins` khi event delivery không bảo đảm thứ tự.

### 16.7. Không thể trung bình các score theo mẫu số khác nhau

Hai nhóm:

```text
Source A: weight_applicable = 0.90, PASS weight = 0.90
Source B: weight_applicable = 0.10, PASS weight = 0.00

Equal-group average = (100% + 0%) / 2 = 50%
Weighted by applicable policy weight = 0.90 / (0.90+0.10) = 90%
```

Hai kết quả trả lời **hai câu hỏi khác nhau**. Muốn đo “mỗi source quan trọng như nhau”, chọn equal-source weighting có policy. Muốn đo “phần trọng số rule áp dụng đã đạt”, dùng weighted composition. Nhưng đừng dùng **observed rows** làm trọng số khi có source mất toàn bộ batch; cần nguồn kỳ vọng từ manifest.

### 16.8. Điểm từ các policy khác nhau không so trực tiếp

Kỳ W1 có các trọng số 30/20/20/15/10/5; W2 đổi trọng số accuracy từ 20% thành 40% rồi giảm các chiều khác. Score W2 có thể thấp hơn dù dữ liệu giống hệt. Cần:

- Đưa `policy_version` vào mọi score.
- So theo cùng policy hoặc chạy **restatement** trên cả hai kỳ theo một policy đã duyệt, giữ bản gốc.
- Đánh dấu điểm không comparable khi rule-set/weights/grain thay đổi.
- Công bố lý do thay đổi, ngày hiệu lực và owner, không xóa lịch sử.

### 16.9. Giới hạn của các cận điểm

Cận dưới và cận trên giả định mỗi unknown rule đóng góp **từ 0 đến đủ trọng số**. Chúng không nói unknown rules độc lập, không nói tỷ lệ thực tế của lỗi và không phải confidence interval. Nếu có ràng buộc nghiệp vụ khiến một unknown rule không thể PASS đồng thời với rule khác, cận trên đơn giản có thể là một **cận rộng** chứ không phải cấu hình khả thi chính xác. Dùng chúng để **không giấu bất định**, không dùng thay phân tích truth/correlation.

## 17. Bài thực hành có lời giải

### Bài 1 — Xếp loại bảy tình huống

Phân loại:

| Tình huống | Đáp án | Lý do |
| --- | --- | --- |
| `customer_id=NULL` ở đơn chốt, contract bắt buộc | `FAIL` completeness | Dữ liệu bắt buộc thiếu và rule đã có evidence. |
| Đơn có customer ID, snapshot `customers` chưa chốt | `INSUFFICIENT_DATA` | Rule áp dụng nhưng thiếu reference. |
| Kiểm amount cho event `HEARTBEAT` đúng scope | `NOT_APPLICABLE` | Metric không có nghĩa; cần evidence loại event. |
| Worker validity timeout trước khi ghi | `MISSING_RESULT` | Thiếu kết quả tin dùng; execution TIMEOUT. |
| Worker hoàn tất, 0 duplicate trong snapshot đã chốt | `PASS` uniqueness | Có kết luận dựa trên evidence đúng grain. |
| Event type NULL, chưa biết rule amount có áp dụng | `INSUFFICIENT_DATA` | Không có chứng cứ để miễn rule. |
| Rule báo N/A nhưng applicability flag false | Invalid N/A → unknown/MISSING | Không loại trọng số khỏi mẫu số. |

**Điểm cần nhớ:** không tự dùng N/A chỉ vì thiếu một trường hay một bảng tham chiếu.

### Bài 2 — Tính điểm sáu chiều có missing

Cho bộ trọng số và kết quả:

```text
Completeness  0.30 PASS
Validity      0.20 FAIL
Accuracy      0.20 INSUFFICIENT_DATA
Uniqueness    0.15 PASS
Timeliness    0.10 NOT_APPLICABLE verified
Consistency   0.05 MISSING_RESULT
```

**Đáp án:**

```text
P=0.45, F=0.20, U=0.20, M=0.05, N=0.10
applicable=0.90, decided=0.65, unknown=0.25
score_lower=50.00
score_upper≈77.78
score_decided_only≈69.23
decision_coverage≈72.22%
```

**Câu hỏi:** có được báo chất lượng 69,23/100 không? Chỉ có thể ghi **69,23 trên phần đã quyết định**, kèm khoảng điểm và coverage; không công bố như score chốt toàn bộ dataset.

### Bài 3 — N/A sai làm tăng điểm giả

Bốn rule cùng trọng số 0,25: A/B PASS, C FAIL, D FAIL. Một người thay C/D thành `NOT_APPLICABLE` khi không có evidence.

**Đáp án:** điểm thật khi đủ kết luận là **50/100**. Không chấp nhận hai N/A thiếu chứng cứ; ở tầng scoring, C/D trở thành phần unknown và cận điểm `50–100` với coverage `50%`, **không công bố 100/100**. Nếu C/D đã được xác minh FAIL trước đó trong cùng dữ liệu/phiên bản, không được xóa bằng chứng FAIL chỉ bằng gửi một result N/A mới; cần audit và kiểm conflict/decision version.

### Bài 4 — Mọi rule N/A so với không có manifest

**Tình huống A:** Có 5 expected rule instances, cả 5 N/A được xác minh đúng scope. **Đáp án:** score tổng hợp `NOT_APPLICABLE`, lower/upper NULL; không phải 100.

**Tình huống B:** Không có dòng nào trong expected rule manifest. **Đáp án:** `MISSING_EXPECTED_RULES` hoặc lỗi cấu hình; không biết có rule cần kiểm hay không. Không suy N/A từ sự vắng mặt của catalog.

### Bài 5 — Rule toàn U/M

Có 3 rule áp dụng với trọng số 0,50/0,30/0,20; kết quả U/M/M.

**Đáp án:** `P=F=0`, `U+M=1`, cận `0–100`, coverage `0%`, `score_decided_only=NULL`. Cần phân loại nguyên nhân theo reference readiness vs timeout, không tự cho 0 hay 100 như score cuối.

### Bài 6 — So tác động của retry

Trong ví dụ bài 2, consistency 0,05 chuyển từ MISSING sang PASS; accuracy vẫn U.

**Đáp án:** `P=0,50`, `F=0,20`, `U=0,20`, `M=0`, `N=0,10`, điểm cận `55,56–77,78`, coverage `77,78%`. Bằng chứng mới thu hẹp bất định, không làm thay đổi policy weight. Phải ghi score version mới và giữ version cũ để audit.

### Bài 7 — Hard gate vượt qua weighted score

Dataset có 19 rule PASS trọng số tổng 0,95; một rule bảo vệ dữ liệu nhạy cảm FAIL trọng số 0,05, được đánh hard gate. Điểm trung bình là 95/100.

**Đáp án:** `publish_gate=BLOCK` vì hard rule FAIL, dù score tổng cao. Việc cấp chứng nhận/publish phải dựa policy bắt buộc và quyền hạn, không chỉ trung bình trọng số.

### Bài 8 — SQL tìm những rule chưa trả kết quả

Viết một query lấy mọi expected rule của run và tìm row thiếu ở actual:

```sql
SELECT
    e.run_id, e.scope_key, e.rule_id, e.weight,
    COALESCE(r.execution_status, 'NOT_STARTED')
        AS execution_status
FROM dq_scoring.expected_rules AS e
LEFT JOIN dq_scoring.actual_rule_results AS r
  ON r.run_id = e.run_id
 AND r.scope_key = e.scope_key
 AND r.rule_id = e.rule_id
WHERE e.run_id = :run_id
  AND r.rule_id IS NULL
ORDER BY e.scope_key, e.rule_id;
```

**Giải thích:** không dùng `INNER JOIN` vì nó làm mất các job chưa trả kết quả. Câu query chỉ tìm **missing rows vật lý**, còn `execution=TIMEOUT` có row và N/A thiếu evidence cần điều kiện riêng như mục 10.1.

### Bài 9 — Chỉ số nguồn vắng và score thiếu

Manifest kỳ vọng 12 partitions, nhưng chỉ 10 có dữ liệu. Scorer trên 10 partitions ghi toàn PASS.

**Đáp án:** PASS trên 10 partitions **không đại diện 12 partitions**. Cần ghi `arrival_partition_coverage=10/12≈83,33%` và rule completeness/timeliness đối với hai partitions chưa đến; nếu quá SLA và manifest đã chốt, chúng có thể `FAIL`. Không dùng observed count làm mẫu số để nguồn vắng biến mất.

### Bài 10 — Java input bất hợp lệ

Với `QualityScoreWithUnknowns`, thử:

1. Trọng số âm/0: từ chối input.
2. Hai `ruleId` trùng trong cùng scope: từ chối để tránh đếm đôi.
3. Ngưỡng score <0 hoặc >100: từ chối.
4. Một rule N/A nhưng không có evidence: quy về `MISSING_RESULT`.
5. `execution=FAILED` nhưng `submittedOutcome=PASS`: không tin PASS cũ.
6. Expected list rỗng: `MISSING_EXPECTED_RULES`, không tự N/A.
7. Tất cả rule N/A có chứng cứ: lower/upper NULL và `NOT_APPLICABLE`.

**Bài học:** phần code có thể kiểm đầu vào của một scope, nhưng caller vẫn phải kiểm **policy/manifest/version** và nguồn tin cậy trước khi tính.

### Bài 11 — So sánh hai phiên bản policy

Tuần W1 dùng `policy-v1` với 6 rule; W2 dùng `policy-v2` thêm rule accuracy nghiêm ngặt và thay weight. Score W1=90, W2=80.

**Đáp án:** không thể tuyên bố chất lượng “giảm 10 điểm” nếu rule/weights khác nhau. Nên:

- Giữ điểm gốc và policy version.
- Tái chạy/đánh giá hai kỳ theo **cùng policy** khi dữ liệu cho phép, công bố phiên bản restatement.
- Kiểm nguồn, sample và applicability có tương thích không.
- Nếu không thể so theo cùng chính sách, đánh dấu `NOT_COMPARABLE`, giải thích thay đổi định nghĩa.

### Bài 12 — Chọn hành động khi reference chưa đến

Accuracy rule có weight 0,30, yêu cầu registry khách hàng tới trước 18:00. Tại 17:00 reference chưa chốt; tới 18:30 vẫn thiếu.

**Đáp án:** tại 17:00, accuracy có thể `INSUFFICIENT_DATA` với `REFERENCE_NOT_READY`, score partial; không N/A. Sau 18:00, rule **reference delivery SLA** có thể `FAIL` do quá hạn nếu đủ bằng chứng, trong khi accuracy vẫn U cho tới khi reference chốt. Hành động HOLD/ALERT do risk policy quy định; **không nhầm thất bại SLA với việc toàn bộ bản ghi customer sai**.

### Bài 13 — Dashboard phải nói gì?

Dataset có `score_decided_only=97` nhưng coverage theo trọng số chỉ 40%, accuracy/timeliness đều U. Owner cần quyết định cho dashboard khách hàng xem báo cáo cuối ngày.

**Đáp án gợi ý:** hiển thị score lower–upper, `SCORE_PARTIAL`, coverage 40%, danh sách rule U và hạn recheck. Không dùng 97 như một “quality certificate”. Gate phải phụ thuộc vào hard rules, SLA, nguồn đầy đủ và policy consumer; nếu cần bản đã chốt, có thể HOLD cho tới khi đủ evidence.

## 18. Checklist triển khai và tiêu chuẩn chấp nhận

Trước khi phát hành một score tổng hợp cho business consumer, cần xác nhận các mục:

- [ ] Đúng **entity/grain**, dataset snapshot, tenant/source/partition và mốc `as_of`.
- [ ] Expected rule instances lấy từ **policy + manifest độc lập**, có checksum/version.
- [ ] Không có expected scopes thiếu toàn bộ rule không giải thích được.
- [ ] Rule weights không âm, không nhân đôi tầng dimension, tổng đúng cấu hình.
- [ ] PASS/FAIL có evidence theo policy; U có reason/owner/recheck; N/A có scope/approval.
- [ ] Missing result được phát hiện bằng `LEFT JOIN`, không bị bỏ khỏi mẫu số.
- [ ] Execution failures và data quality outcomes được ghi **hai trục riêng**.
- [ ] Chỉ N/A hợp lệ được loại khỏi trọng số áp dụng; U/M vẫn giữ.
- [ ] Có `score_lower`, `score_upper`, `decision_coverage` và `scoring_status`.
- [ ] Không công bố score 100 khi toàn N/A hay không có expected manifest.
- [ ] Các hard-gate failures, unknown mandatory evidence và source completeness được xem riêng.
- [ ] Score theo dimension/source/partition có **trọng số phù hợp grain** và không dựa observed rows nếu nguồn có thể mất.
- [ ] Score giữa hai kỳ chỉ so trực tiếp khi **policy/rule/applicability/metric grain tương thích**.
- [ ] Có audit trail, version của score, policy, evidence và các lần retry.
- [ ] Dashboard có drill-down U/M/N, reason, owner, deadline, không gắn “PASS” cho điểm partial.
- [ ] Cơ chế retry/recheck, cảnh báo N/A spike, missing results, SLA và consumer reconciliation đã được định nghĩa.

**Một kiểm thử tổng hợp đáng giá:** cố tình làm một worker timeout ở chiều accuracy có trọng số lớn. Score không được tự tăng, không được tự đánh N/A, coverage phải giảm và trạng thái chuyển `SCORE_PARTIAL`. Khi worker phục hồi và có evidence PASS, cận dưới tăng; nếu evidence FAIL, cận trên giảm. Cả hai trường hợp đều phải giữ score version trước đó để đối soát.

## 19. Ghi nhớ

- **Thiếu kết quả khác với kết quả “không áp dụng”, và cả hai khác “chưa đủ dữ liệu”.** Chỉ số không được tạo từ run kỳ vọng phải là `MISSING_RESULT`, N/A cần chứng cứ applicability, U là rule có khả năng áp dụng nhưng thiếu bằng chứng kết luận.
- **Không gán U/M bằng 0 hoặc 100 và không tự loại khỏi mẫu số.** Với PASS=1/FAIL=0, giữ U/M trong trọng số áp dụng rồi tính **`score_lower`, `score_upper` và `decision_coverage`**. Chỉ loại N/A đúng policy, có evidence.
- **Không lấy điểm có điều kiện trên phần đã quyết định làm điểm chốt toàn dataset.** Nếu coverage thấp, báo `SCORE_PARTIAL` và độ bất định; nếu mọi rule N/A có chứng cứ, báo N/A, **không phải 100**; nếu manifest thiếu, báo lỗi cấu hình.
- **Hard gates, kỳ nguồn chưa đủ và thời hạn tham chiếu** phải được kiểm riêng với weighted score. Một pipeline chạy lỗi không chứng minh dữ liệu sai; một score cao cũng không miễn được hard-rule FAIL.
- Với DATA_QUALITY, dùng **data profiling, manifest, PostgreSQL, Java 17, evidence ledger, monitoring, idempotent retry và versioned policy** để công bố điểm có trách nhiệm cho các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì làm đẹp điểm bằng cách bỏ qua điều chưa biết.
