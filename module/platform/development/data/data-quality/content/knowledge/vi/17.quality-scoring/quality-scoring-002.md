# Chuẩn hóa chỉ số trước khi tổng hợp điểm

Một bộ dữ liệu có **độ đầy đủ 97%**, **100 bản ghi trùng**, **độ trễ p95 là 13 phút** và **98% giá trị chính xác trong mẫu được xác minh**. Có thể cộng bốn con số rồi chia trung bình để ra một **điểm chất lượng dữ liệu** không? Không: các con số có **đơn vị khác nhau**, **mẫu số khác nhau**, **chiều tốt/xấu khác nhau** và **mức độ tin cậy khác nhau**.

Ngay cả khi quy đổi tất cả về 0–100, một điểm trung bình cao vẫn có thể che một lỗi nghiêm trọng: dữ liệu thanh toán có chất lượng rất tốt ở năm chiều nhưng **không có bất kỳ đối soát khóa giao dịch nào**. Vì vậy, công việc trước khi tổng hợp không chỉ là đổi phần trăm; đó là xây dựng **hợp đồng đo lường, hàm chuẩn hóa có ý nghĩa nghiệp vụ, chính sách xử lý chỉ số thiếu và cổng kiểm soát các quy tắc bắt buộc**.

Bài học nằm trong chương **Chấm điểm chất lượng**, thuộc mô-đun **DATA_QUALITY**. Theo phạm vi mô-đun, dữ liệu được đánh giá qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành data profiling, xây dựng quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng bằng **SQL/PostgreSQL và Java**. Trọng tâm bài là **chuẩn hóa chỉ số một cách tái lập được trước khi tính điểm tổng hợp**.

> **Nguyên tắc:** Chỉ số có cùng thang `[0,1]` chưa chắc đã **so sánh được**. Chúng còn phải có cùng phạm vi dữ liệu, cửa sổ quan sát, hợp đồng mẫu số, chiều ý nghĩa, trạng thái đo và phiên bản quy tắc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị thô**, **metric có đơn vị**, **điểm chuẩn hóa**, **điểm chiều chất lượng** và **điểm tổng hợp**.
2. Thiết kế metric contract gồm **mức hạt, tử số/mẫu số, thời điểm chốt, ngưỡng, chiều tốt/xấu, độ tin cậy, trọng số và phiên bản**.
3. Chuyển **good rate**, **bad rate** và **đại lượng càng nhỏ càng tốt** về `[0,1]` mà không đánh mất ý nghĩa.
4. Hiểu vì sao không được cộng trực tiếp **phần trăm, số dòng lỗi, phút và tỷ lệ mẫu xác minh**.
5. Phân biệt trạng thái **đo được**, **không áp dụng**, **không có dữ liệu**, **chưa chốt**, **không đủ chứng cứ** và **vi phạm**.
6. Tính điểm có trọng số và thực thi **hard quality gates** độc lập với điểm trung bình.
7. Dùng SQL PostgreSQL để lưu hợp đồng, chuẩn hóa metric, kiểm tra coverage và tính kết quả tổng hợp một cách phòng thủ.
8. Dùng Java 17+ và `BigDecimal` để triển khai cùng các công thức, xử lý giá trị không hợp lệ và kiểm tra trọng số.
9. Phát hiện lỗi mẫu số, sai hướng metric, lệch phạm vi, thiếu bằng chứng, double counting và metric drift.
10. Làm bài tập có lời giải, bao gồm trường hợp **điểm tổng hợp cao nhưng vẫn phải BLOCK**.

## 2. Năm tầng của hệ thống chấm điểm

Một pipeline chấm điểm nên tách thành năm tầng:

```text
Raw / curated data + manifests + source evidence
                     │
                     ▼
              1. Data profiling
   số bản ghi, NULL, khóa trùng, lỗi quy tắc,
   timestamp, phân bố, sample được xác minh
                     │
                     ▼
           2. Metric calculation
  numerator, denominator, units, scope, as_of
                     │
                     ▼
        3. Metric validation + normalization
  status + score in [0,1] + raw metric + reason
                     │
                     ▼
       4. Dimension scores + weighted aggregate
  completeness / validity / accuracy / consistency /
  uniqueness / timeliness
                     │
                     ├────► 5a. Hard rules / SLA gate
                     │            │
                     └────────────┴────► release decision
                                 PASS / REVIEW / BLOCK /
                                 NOT_MEASURABLE
```

Các thuật ngữ:

| Lớp | Ví dụ | Có nên trộn với lớp khác? |
|---|---|---|
| **Raw count** | 100 dòng trùng trong 10.000 dòng | Không cộng với 97% hay 13 phút. |
| **Raw metric** | Duplicate-excess rate = 1% | Có đơn vị/chiều ý nghĩa và mẫu số xác định. |
| **Normalized metric score** | Uniqueness score = 0,99 | Thang tốt `0` đến `1`, theo **hàm công bố**. |
| **Dimension score** | Uniqueness = 0,99 | Có thể kết hợp nhiều metric **trong cùng chiều** theo quy tắc riêng. |
| **Overall score** | 96,45/100 | Chỉ dùng trong phạm vi policy; không thay thế trạng thái gate. |

**0 nghĩa “chất lượng thấp nhất theo hàm chuẩn hóa đã duyệt”; 1 nghĩa “tốt nhất theo hàm đó”.** Nó không tự biểu thị **xác suất dữ liệu đúng**. Một điểm 0,98 không có nghĩa mọi quyết định dựa vào dữ liệu này đúng với xác suất 98%.

## 3. Sáu chiều chất lượng có thước đo khác nhau

Bảng sau đưa ra ví dụ đo; mỗi chiều có thể cần **nhiều rule**, không chỉ một metric.

| Chiều | Metric thô minh họa | Định hướng | Chú ý về mẫu số |
|---|---|---|---|
| **Đầy đủ** (*completeness*) | `present_required_fields / expected_required_fields` | Cao tốt | Mẫu số phải bao gồm tập trường/bản ghi **được kỳ vọng**. |
| **Hợp lệ** (*validity*) | `valid_values / values_checked` | Cao tốt | `values_checked` cần cùng schema/rule và phạm vi. |
| **Chính xác** (*accuracy*) | `verified_correct / verified_sample_size` | Cao tốt | Mẫu được kiểm chứng; cần phương pháp lấy mẫu đại diện. |
| **Nhất quán** (*consistency*) | `inconsistent_pairs / eligible_compared_pairs` | Thấp tốt | Chỉ gồm những cặp có hai phía đủ điều kiện so sánh. |
| **Duy nhất** (*uniqueness*) | `duplicate_excess_rows / eligible_rows` | Thấp tốt | Khóa nghiệp vụ + mức hạt phải được định nghĩa trước. |
| **Kịp thời** (*timeliness*) | `p95_publication_latency_ms` | Thấp tốt | Thời điểm bắt đầu/kết thúc, cutoff và đơn vị phải thống nhất. |

**Không suy rằng một metric duy nhất đại diện đầy đủ cho cả chiều.** Ví dụ `valid_values/values_checked` cao không bảo đảm quy tắc quan hệ giữa bảng đạt; `p95 latency` tốt có thể vẫn bỏ sót một kỳ phát hành quan trọng. Hệ thống thực tế cần gắn từng metric với **consumer, rule và tác động**.

### 3.1. Phân biệt phần trăm và tỷ lệ

- `97%` có thể lưu `0.97` trên thang `0–1` hoặc `97` trên thang `0–100`.
- `duplicate_rate = 0.01` là **1% dòng dư**, không phải 0,01%.
- `13 phút` là thời gian, không thể so trực tiếp với `0.97`.
- `95th percentile = 13 phút` không có cùng định nghĩa với **13% bản ghi trễ**.
- `missing_rows = 100` không nói lên mức nghiêm trọng khi chưa biết dữ liệu kỳ vọng là 200 hay 20 triệu dòng.

Hợp đồng phải có `raw_unit`, `normalized_unit`, `direction` và các công thức chính xác để không sai theo hệ số 100, 1.000 hoặc 60.000.

## 4. Hợp đồng metric: chuẩn hóa bắt đầu trước công thức

Ví dụ mô tả một metric bằng các trường:

```text
metric_id: completeness.required_fields
dimension: COMPLETENESS
scope_id: tenant=T1;dataset=order_fact;consumer=finance
grain: (tenant_id, order_id, field_name)
source_snapshot_id: snap-2026-12-10-v1
metric_window: [2026-12-09T00:00:00Z, 2026-12-10T00:00:00Z)
as_of: 2026-12-10T09:00:00Z
raw_measure: 9700 present / 10000 expected
raw_unit: fraction
direction: HIGHER_IS_BETTER
normalization_kind: GOOD_RATE
score_range: [0,1]
weight: 0.25
evidence: manifest + mandatory-field rule result
rule_version: dq-rule-v7
policy_version: score-policy-v1
is_final: true
```

Một hợp đồng tốt phải trả lời ít nhất các câu hỏi sau:

1. **Đơn vị quan sát:** một bản ghi, một giá trị trường, một cặp khóa, một lần kiểm tra, một kỳ phát hành hay một mẫu đối chiếu?
2. **Phạm vi:** nguồn nào, tenant nào, dataset nào, consumer nào, run mode nào?
3. **Thời điểm:** dữ liệu đo trong cửa sổ nào; `as_of` nào; đã đóng kỳ chưa?
4. **Tử số/mẫu số:** chính xác đếm tập nào; các rule có loại bản ghi nào ra khỏi mẫu số?
5. **Đơn vị và chiều:** phần trăm, fraction, count, ms, phút; lớn hay nhỏ mới tốt?
6. **Hàm chuẩn hóa:** các ngưỡng `target/fail`, cách cắt ngưỡng, trường hợp bằng 0, độ chính xác thập phân?
7. **Trạng thái đo:** kết quả có chứng cứ, final và có thể tái lập không?
8. **Trọng số:** quyền quyết định và lý do gán trọng số, tổng trọng số và ngưỡng pass?
9. **Hard gates:** những lỗi nào buộc chặn cho dù điểm cao?
10. **Phiên bản:** thay đổi rule, nguồn, threshold, policy hoặc công thức sẽ ảnh hưởng kết quả lịch sử như thế nào?

### 4.1. Cùng một tên metric có thể không cùng ý nghĩa

Hai nguồn đều báo `completeness=98%` nhưng:

- Nguồn A tính `non_null_cells / total_cells`, kể cả trường tùy chọn.
- Nguồn B tính `present_mandatory_fields / expected_mandatory_fields`.
- Nguồn C tính `received_rows / expected_rows`.

Không thể gộp ba số này mà vẫn gọi là **cùng một độ đầy đủ**. Phải có mã `metric_definition_version` và cách nhóm **theo cùng tập mẫu số** hoặc giữ thành các metric riêng.

### 4.2. Một thời điểm chốt chung là yêu cầu cốt lõi

Nếu chiều completeness tính lúc 09:00 nhưng timeliness và uniqueness tính lúc 11:00 sau khi pipeline đã backfill, điểm tổng hợp trộn **nhiều trạng thái dữ liệu khác nhau**. Nên có:

```text
run_id
scope_id
policy_version
as_of
source_snapshot_id
metric_definition_versions
finalization/manifest evidence
```

Mỗi lần tính điểm ghi metadata này; không chỉ lưu số 96,45. Với dữ liệu sửa đè, `as_of` không đủ: cần **snapshot bất biến, changelog hoặc time travel** để tái lập metric gốc.

## 5. Chuẩn hóa tỷ lệ tốt: HIGHER_IS_BETTER

Với tử số `a` là số đơn vị **đạt yêu cầu**, mẫu số `n` là số đơn vị đủ điều kiện kiểm tra:

\[
r_{\text{good}}=\frac{a}{n},\qquad 0\le a\le n,\quad n>0
\]

Chuẩn hóa trực tiếp:

\[
s_{\text{good}}=r_{\text{good}}
\]

Ví dụ `9.700/10.000=0,97` nên `score=0,97`, tương đương 97 điểm trên thang 100.

**Những điều kiện phải kiểm tra trước phép chia:**

- `n>0` và cả hai số đếm có chứng cứ.
- `a≥0`, `a≤n`; nếu `a>n` là dữ liệu **không hợp lệ**, không dùng `LEAST(a/n,1)` để giấu lỗi.
- Tử số là **tập con** của mẫu số theo định nghĩa.
- Không có đếm trùng hoặc thiếu nguồn làm mẫu số sai.
- Snapshot đã chốt, rule version hợp lệ.
- Trường hợp `n=0` là **NO_ELIGIBLE_ROWS/NOT_APPLICABLE**, không phải score 1 hoặc 0 mặc định.

Hệ thống có thể thiết kế riêng **target-based score** thay vì thang tuyến tính `s=r`, ví dụ 99% mới được tính 1. Tuy nhiên, khi đó cần công bố hàm và ý nghĩa: 0,99 không còn trực tiếp là 99% dữ liệu đạt. **Không đổi công thức âm thầm giữa hai kỳ.**

## 6. Chuẩn hóa tỷ lệ lỗi: LOWER_IS_BETTER

Với `b` là số đơn vị **vi phạm** và `n` là số đơn vị đủ điều kiện:

\[
r_{\text{bad}}=\frac{b}{n},\qquad 0\le b\le n,\quad n>0
\]

Muốn tất cả điểm dùng quy ước “1 là tốt”, chuyển thành:

\[
s_{\text{bad}}=1-r_{\text{bad}}
\]

Ví dụ:

```text
duplicate_excess_rows = 50
eligible_rows         = 10.000

duplicate_excess_rate = 50/10.000 = 0,005 = 0,5%
uniqueness_score      = 1 - 0,005 = 0,995 = 99,5/100
```

Đừng quên **định nghĩa dòng dư**: nếu một khóa có 4 dòng thì số dòng dư `=4−1=3`, không phải 4. Nếu dự kiến một dòng mỗi khóa, công thức trên có thể đo số bản ghi vật lý dư trên toàn bộ dòng đủ điều kiện. Nhưng nếu nghiệp vụ cho phép nhiều dòng lịch sử cho cùng khóa, việc đếm như vậy có thể đánh dấu sai.

### 6.1. Vì sao không áp `1−r` cho mọi metric càng nhỏ càng tốt?

`p95 latency = 13 phút` **không phải tỷ lệ**. `1−13` tạo giá trị âm và vô nghĩa. `count_duplicate=100` cũng không thể biến thành `1−100` nếu chưa biết mẫu số.

Trước khi chọn công thức, hãy phân loại metric thành:

- `GOOD_RATE`: tỷ lệ đạt, s = a/n.
- `BAD_RATE`: tỷ lệ lỗi, s = 1−b/n.
- `DURATION_LOWER`: thời lượng càng nhỏ càng tốt, cần **target và fail boundary**.
- `OTHER_DOMAIN_SPECIFIC`: hàm đã được chủ nghiệp vụ phê duyệt, có kiểm thử riêng.
- `NON_AGGREGATABLE`: không được đưa vào điểm tổng hợp nếu chưa có chuẩn hóa hợp lệ.

## 7. Chuẩn hóa thời lượng hoặc đại lượng có ngưỡng

Giả sử metric là **p95 độ trễ từ lúc nguồn công bố đến khi dữ liệu sẵn sàng cho consumer**, tính bằng **mili-giây**:

- `target=10 phút=600.000 ms`: đạt ngưỡng mong muốn.
- `fail=40 phút=2.400.000 ms`: từ mức này trở lên cho score 0.
- `x`: latency p95 quan sát được, không âm.

Một hàm **piecewise** minh họa:

\[
s_{\text{latency}}(x)=
\begin{cases}
1,&0\le x\le T\\
\dfrac{F-x}{F-T},&T<x<F\\
0,&x\ge F
\end{cases}
\]

Trong đó `T=600.000 ms` và `F=2.400.000 ms`, với `F>T`.

Nếu `x=13 phút=780.000 ms`:

\[
s_{\text{latency}}=\frac{2{,}400{,}000-780{,}000}
{2{,}400{,}000-600{,}000}
=\frac{1{,}620{,}000}{1{,}800{,}000}=0.90
\]

Như vậy **13 phút được chuẩn hóa thành 0,90**, nhưng **13 phút vẫn vi phạm target 10 phút**. Nếu mục đích sử dụng coi `p95≤10 phút` là hard SLA, status phải là **BLOCK** dù thành phần timeliness có score 0,90.

**Đừng nhầm công thức minh họa với hàm chuẩn ngành.** Việc đặt `F` gấp bốn lần `T` là ví dụ; mỗi metric cần target, fail boundary và chi phí nghiệp vụ phù hợp. Với latency nhiều nguồn, phải nhất quán cách tính timestamp và đơn vị; không lấy `MAX(latency)` thay `p95` hoặc lấy trung bình của `p95` các batch rồi gọi là `p95` toàn kỳ.

### 7.1. Những metric càng nhỏ càng tốt nhưng không phải thời lượng

Ví dụ:

- Số lần thiếu kỳ phát hành.
- Chi phí lỗi so khớp.
- Số vi phạm khóa tham chiếu.
- Chênh lệch tiền đối soát.

Đừng áp hàm trên nếu chúng có **ngưỡng bất liên tục hoặc ý nghĩa pháp lý**. Một thiếu giao dịch thanh toán có thể phải **BLOCK tức thì**, không thể “đổi thành score 0,99 vì tổng số sự kiện lớn”.

### 7.2. Không chọn min–max tùy dữ liệu của batch đang chấm

Một phép chuẩn hóa quen thuộc:

\[
s=\frac{x-\min(x)}{\max(x)-\min(x)}
\]

có thể hợp lý cho trực quan hóa một tập nhưng **nguy hiểm cho chấm điểm chất lượng** nếu min và max được lấy **trong chính batch hiện tại**:

- Điểm của một dataset có thể đổi dù chất lượng của chính nó không đổi, chỉ vì dataset khác đổi.
- Khi tất cả giá trị giống nhau, mẫu số bằng 0.
- Dataset tệ nhất vẫn có thể được gán 0 hoặc 1 tùy chiều, **không phụ thuộc SLA thực tế**.
- Không so được hai thời kỳ dùng các min/max khác nhau.

Nếu dùng min–max, phải có **tham chiếu cố định, version hóa, chiều định hướng và quy tắc xử lý ngoài miền**, hoặc tốt hơn dùng **ngưỡng nghiệp vụ đã duyệt**.

## 8. Chuẩn hóa phải kiểm tra trạng thái đo

| Trạng thái | Ý nghĩa | Có được đưa vào tổng không? |
|---|---|---|
| `OK` | Raw metric hợp lệ, snapshot final, có bằng chứng và hàm phù hợp | Có, theo policy. |
| `MISSING_METRIC` | Không có kết quả metric bắt buộc | **Không**; điểm tổng `NOT_MEASURABLE`. |
| `NO_ELIGIBLE_ROWS` | Mẫu số 0 với metric dạng tỷ lệ | **Không** nếu hợp đồng yêu cầu đo; có thể là `NOT_APPLICABLE` theo scope đã duyệt. |
| `NOT_FINAL` | Dữ liệu chưa chốt, có thể thiếu/đến muộn | **Không** cho quyết định chính thức. |
| `UNVERIFIED_EVIDENCE` | Chưa xác minh nguồn, đối soát, mẫu được chọn hoặc timestamp | **Không**. |
| `INVALID_RAW_METRIC` | Âm, tử > mẫu số, sai đơn vị hoặc khác schema | **Không**; xử lý lỗi đo. |
| `INCOMPATIBLE_SCOPE` | Metric khác kỳ/tenant/snapshot/policy | **Không**; không cộng trộn. |
| `NOT_APPLICABLE` | Rule thực sự không áp dụng theo contract | Chỉ theo **policy trọng số riêng** đã phê duyệt. |
| `HARD_RULE_FAILED` | Metric hợp lệ về đo lường nhưng vi phạm quy tắc bắt buộc | Có thể hiển thị score, **nhưng quyết định BLOCK**. |

**Không dùng một giá trị 0 để đồng thời biểu thị ba việc khác nhau:** “chất lượng thật bằng 0”, “không đo được” và “không áp dụng”. Chúng có hậu quả hoàn toàn khác.

### 8.1. Rủi ro khi bỏ metric thiếu rồi chuẩn hóa lại trọng số

Ví dụ ba chiều có trọng số `0,5; 0,3; 0,2`. Nếu chiều có trọng số `0,5` bị thiếu và hệ thống tính:

\[
\frac{0.3s_2+0.2s_3}{0.3+0.2}
\]

kết quả có thể trông **rất đẹp**, trong khi đúng chiều quan trọng nhất **chưa hề được đo**. Đây là cách "làm đẹp điểm do thiếu dữ liệu" nếu không được kiểm soát.

**Chính sách mặc định trong bài:** với các metric bắt buộc, thiếu kết quả → **`NOT_MEASURABLE`, không công bố overall score chính thức**. Nếu một chiều được xác nhận `NOT_APPLICABLE`, hãy dùng **policy version khác** hoặc bộ trọng số đã được phê duyệt cho scope đó; không âm thầm chia lại theo những metric còn lại.

### 8.2. Không tự đưa metric lỗi về 0 rồi xem là đo được

Đưa metric không có chứng cứ về 0 có thể hữu ích cho **tình huống worst-case scenario**, nhưng phải gắn nhãn `CONSERVATIVE_BOUND` hoặc `SCENARIO`, **không phải điểm chất lượng đã đo**. Tương tự, thay `NULL` bằng 1 giả định “không thấy lỗi nghĩa là đạt” là sai nghiêm trọng.

## 9. Tổng hợp có trọng số: đúng công thức, đúng ý nghĩa

Với `k` điểm chuẩn hóa hợp lệ `s_i∈[0,1]` và trọng số không âm `w_i`:

\[
S=\sum_{i=1}^{k}w_i s_i,\qquad
w_i\ge0,\qquad \sum_{i=1}^{k}w_i=1
\]

Điểm hiển thị theo thang 100 là:

\[
\operatorname{QualityScore}_{100}=100S
\]

Ví dụ giả định **mỗi chiều được đại diện bằng đúng một metric** và có các giá trị:

| Chiều | Metric thô | Hàm chuẩn hóa | Score `s_i` | Trọng số `w_i` | Đóng góp `w_i s_i` |
|---|---|---|---:|---:|---:|
| Completeness | 9.700/10.000 trường bắt buộc hiện diện | `GOOD_RATE` | 0,970 | 0,25 | 0,24250 |
| Validity | 9.600/10.000 giá trị đạt rule | `GOOD_RATE` | 0,960 | 0,20 | 0,19200 |
| Accuracy | 196/200 giá trị trong mẫu xác minh được đối chiếu đúng | `GOOD_RATE` | 0,980 | 0,15 | 0,14700 |
| Consistency | 100/10.000 cặp đối chiếu không khớp | `BAD_RATE` | 0,990 | 0,15 | 0,14850 |
| Uniqueness | 50/10.000 dòng dư do trùng khóa | `BAD_RATE` | 0,995 | 0,10 | 0,09950 |
| Timeliness | p95 = 13 phút; target 10, fail 40 phút | `DURATION_LOWER` | 0,900 | 0,15 | 0,13500 |
| **Tổng** | | | | **1,00** | **0,96450** |

Kết quả:

\[
S=0.9645,\qquad\operatorname{QualityScore}_{100}=96.45
\]

**Lưu ý quan trọng:** số `0,9645` là **chỉ số tổng hợp theo policy** chứ không có nghĩa 96,45% bản ghi đúng, hoặc xác suất dữ liệu đúng là 96,45%.

### 9.1. Điểm 96,45 vẫn có thể bị BLOCK

Trong cùng ví dụ, giả sử consumer tài chính yêu cầu:

```text
Critical timeliness rule:
  p95_publication_latency_ms <= 600000  (10 phút)
```

Quan sát `780000 ms` = 13 phút → **vi phạm SLA bắt buộc**. Quyết định:

```text
weighted_quality_score = 96.45/100
metric_status          = all six measured
critical_sla_status    = FAIL
release_decision       = BLOCK
```

Đừng dùng điểm trung bình để **bù** lỗi chậm của dữ liệu cần cho một quyết định có hạn chót. Cần hiển thị **score và decision** như **hai thông tin riêng**.

### 9.2. Trọng số không phải mẫu số thống kê

Trọng số 0,25 của completeness cho biết **mức ưu tiên trong policy**, không có nghĩa completeness đo trên 25% tổng bản ghi. Mỗi metric đã có mẫu số riêng. Nếu trọng số được quyết định dựa trên rủi ro consumer, nên lưu người duyệt và kết quả phân tích độ nhạy.

**Sai lầm thường gặp:** đặt trọng số lớn cho một metric dễ đạt vì nó có nhiều dữ liệu, rồi coi đó là bằng chứng chất lượng tổng tốt. Trọng số phải liên hệ với **rủi ro và mục đích sử dụng**, không với sự tiện lợi của việc đo.

## 10. Gộp theo hàng/batch trước hay sau khi tính tỷ lệ?

### 10.1. Tỷ lệ toàn kỳ phải dùng tổng tử số và mẫu số

Hai batch có dữ liệu validity:

| Batch | Đạt | Được kiểm tra | Validity |
|---|---:|---:|---:|
| A | 990 | 1.000 | 99% |
| B | 80 | 100 | 80% |

Nếu lấy trung bình đơn giản hai tỷ lệ:

\[
(99\%+80\%)/2=89.5\%
\]

Kết quả đúng **trên tất cả dòng được kiểm tra** nếu mỗi dòng có cùng trọng số:

\[
r_{\mathrm{pooled}}=\frac{990+80}{1000+100}
=\frac{1070}{1100}\approx97.2727\%
\]

Hai phép đo trả lời câu hỏi khác nhau:

- **89,5%:** một **batch điển hình**, khi mỗi batch có trọng số bằng nhau.
- **97,27%:** một **giá trị/dòng được kiểm tra điển hình**, khi các dòng có trọng số bằng nhau.

Nếu mục tiêu là chất lượng trên toàn bộ dòng, dùng **tổng tử số / tổng mẫu số**, không trung bình các % batch. Với các chiều tính theo merchant/tenant, cần nêu rõ muốn mỗi **đối tượng** hay mỗi **bản ghi** có cùng trọng số.

### 10.2. Không trung bình các percentile

Không thể tính `p95` toàn kỳ bằng trung bình của `p95` từng ngày hoặc từng nguồn. Cần:

- Dữ liệu latency gốc hoặc cấu trúc phân bố cho phép tổng hợp quantile chính xác/xấp xỉ với sai số đã biết.
- Quy tắc về cửa sổ thời gian, missing timestamps, late events và mỗi event được tính đúng một lần.
- Phân biệt percentile trên **tất cả events** với percentile trung bình theo từng **kỳ phát hành**.

Một hệ thống báo cáo chỉ có p95 ngày thường không thể dựng chính xác p95 cả tháng bằng `AVG(daily_p95)`. Nếu chỉ có số tóm tắt, hãy ghi **AGGREGATION_UNSUPPORTED** hoặc yêu cầu raw/distribution sketch phù hợp.

### 10.3. Một hàng có thể vi phạm nhiều rule

Nếu một dòng vừa thiếu trường bắt buộc vừa sai định dạng, cộng `missing_rows+invalid_rows` có thể **đếm lỗi trùng một dòng**. Muốn đo tỷ lệ **bản ghi có ít nhất một lỗi**, cần dùng `COUNT(DISTINCT business_key)` hoặc đánh dấu union ở mức grain.

Tổng score từ nhiều rule cần khai báo chúng là các **chỉ số riêng có thể cùng vi phạm**, không được tuyên bố tổng số lỗi hay “tỷ lệ bản ghi đúng” bằng phép cộng tùy ý.

## 11. Độ tin cậy của accuracy và metric mẫu

Độ chính xác thực tế thường cần **nguồn sự thật có thẩm quyền** hoặc mẫu được con người xác minh. Trong ví dụ, accuracy `196/200=98%` dựa trên **200 trường hợp được chọn và phân xử**.

Nhưng:

- Nếu chỉ lấy mẫu từ các bản ghi **dễ đối chiếu**, 98% có thể **thiên lệch** so với toàn bộ dữ liệu.
- Nếu mẫu không ngẫu nhiên, không thể mặc định khoảng tin cậy binomial áp dụng cho cả population.
- Nếu 200 dòng thuộc một merchant hoặc một ngày, quan sát không độc lập như 200 dòng phân tán.
- Nếu người xác minh không đồng ý hoặc source truth không tin cậy, cần metric **adjudication confidence** riêng.
- Nếu mẫu có thể đổi sau QA, phải lưu `sample_id`, `sampling_method`, `source_version`, `gold_label_version` và `reviewer/decision`.

Một phép ước lượng thô để hình dung độ bất định với **mẫu độc lập ngẫu nhiên** là:

\[
SE(\hat p)\approx\sqrt{\frac{\hat p(1-\hat p)}{n}}
\]

Với `p=0,98` và `n=200`, `SE≈0,0099`, tức khoảng **0,99 điểm phần trăm**. Công thức xấp xỉ này không thay thế **khoảng tin cậy Wilson/thiết kế mẫu phù hợp** (nhất là gần 0 hoặc 1). Không tuyên bố `98%` chính xác tuyệt đối hay có cùng độ tin cậy với một tỷ lệ kiểm tra toàn bộ 10.000 dòng.

### 11.1. Hai metric có score giống nhau chưa chắc ngang mức chắc chắn

`100/100=1,00` và `1.000.000/1.000.000=1,00` cho cùng normalized score nhưng khác lượng bằng chứng. Nếu mẫu 100 được chọn có thiên lệch, khác biệt còn lớn hơn.

Nên báo song song:

```text
normalized_score
numerator / denominator
population_size / coverage
sample_method / sample_size
confidence_status / uncertainty interval (nếu có)
evidence_status / source_version
```

**Không đưa “uncertainty=0” chỉ vì hệ thống chưa tính được khoảng tin cậy.** Thiếu ước lượng không phải sự chắc chắn tuyệt đối.

## 12. PostgreSQL: định nghĩa policy và raw metric có phiên bản

Ví dụ SQL dùng **PostgreSQL 15+**. Một metric trong bài là một trong ba kiểu `GOOD_RATE`, `BAD_RATE` hoặc `DURATION_LOWER`. Mỗi chiều có **đúng một metric** ở policy minh họa; production có thể có nhiều metric trong một chiều, khi đó phải thêm **trọng số trong chiều** và quy tắc tổng hợp cấp hai.

### 12.1. Bảng cấu hình metric

```sql
CREATE TABLE dq_score_metric_contract (
    scope_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    dimension TEXT NOT NULL,
    measure_kind TEXT NOT NULL,
    weight NUMERIC(8,6) NOT NULL,
    target_ms NUMERIC(18,3),
    fail_ms NUMERIC(18,3),
    min_required_score NUMERIC(8,6) NOT NULL DEFAULT 0,
    is_critical BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (scope_id, policy_version, metric_id),
    CHECK (dimension IN (
        'COMPLETENESS', 'VALIDITY', 'ACCURACY',
        'CONSISTENCY', 'UNIQUENESS', 'TIMELINESS'
    )),
    CHECK (measure_kind IN (
        'GOOD_RATE', 'BAD_RATE', 'DURATION_LOWER'
    )),
    CHECK (weight > 0 AND weight <= 1),
    CHECK (min_required_score BETWEEN 0 AND 1),
    CHECK (
        (measure_kind = 'DURATION_LOWER'
         AND target_ms IS NOT NULL
         AND fail_ms IS NOT NULL
         AND target_ms >= 0
         AND fail_ms > target_ms)
        OR
        (measure_kind <> 'DURATION_LOWER'
         AND target_ms IS NULL
         AND fail_ms IS NULL)
    )
);
```

**Cần kiểm tra ở cấp policy:** tổng trọng số bằng 1; có đầy đủ các metric bắt buộc; mỗi metric có đúng một chiều; hàm chuẩn hóa và ngưỡng có owner/approval; version không bị sửa đè sau khi công bố. `CHECK` trong bảng chỉ kiểm tra từng dòng, **chưa chứng minh tổng trọng số**.

### 12.2. Bảng kết quả metric thô

```sql
CREATE TABLE dq_score_metric_observation (
    run_id TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    measured_as_of TIMESTAMPTZ NOT NULL,
    numerator BIGINT,
    denominator BIGINT,
    measured_ms NUMERIC(18,3),
    is_final BOOLEAN NOT NULL,
    evidence_verified BOOLEAN NOT NULL,
    evidence_ref TEXT,
    PRIMARY KEY (run_id, scope_id, policy_version, metric_id),
    FOREIGN KEY (scope_id, policy_version, metric_id)
        REFERENCES dq_score_metric_contract (
            scope_id, policy_version, metric_id
        )
);
```

Cột `numerator` ở `GOOD_RATE` là số đơn vị **đạt**, còn ở `BAD_RATE` là số đơn vị **vi phạm**. `denominator` là số đơn vị đủ điều kiện của metric tương ứng. Với `DURATION_LOWER`, chỉ dùng `measured_ms` và cần để `numerator/denominator=NULL`.

**Không bắt buộc `numerator/denominator NOT NULL` trong DDL** vì hệ thống phải lưu được trạng thái **chưa đo được** để báo lý do; nhưng khi tính điểm, các giá trị thiếu phải bị **chặn**. Trong production nên tách raw metric kiểu duration/rate thành subtype, bổ sung `metric_definition_version`, `source_manifest_id`, `sample_method` và trạng thái finalization có bằng chứng.

Nếu không có observation, hệ thống phải thấy `MISSING_METRIC` qua phép `LEFT JOIN` từ contract. **Đừng chọn mỗi observation rồi tính AVG(score)** vì các metric vắng mặt sẽ bị bỏ qua một cách vô hình.

## 13. SQL: chuẩn hóa từng metric có kiểm tra dữ liệu

`$1=run_id`, `$2=scope_id` và `$3=policy_version`.

```sql
WITH joined AS (
    SELECT
        c.scope_id,
        c.policy_version,
        c.metric_id,
        c.dimension,
        c.measure_kind,
        c.weight,
        c.target_ms,
        c.fail_ms,
        c.min_required_score,
        c.is_critical,
        o.run_id,
        o.source_snapshot_id,
        o.measured_as_of,
        o.numerator,
        o.denominator,
        o.measured_ms,
        o.is_final,
        o.evidence_verified
    FROM dq_score_metric_contract AS c
    LEFT JOIN dq_score_metric_observation AS o
      ON o.scope_id = c.scope_id
     AND o.policy_version = c.policy_version
     AND o.metric_id = c.metric_id
     AND o.run_id = $1
    WHERE c.scope_id = $2
      AND c.policy_version = $3
),
validated AS (
    SELECT
        *,
        CASE
            WHEN run_id IS NULL
                THEN 'MISSING_METRIC'
            WHEN is_final IS FALSE
                THEN 'NOT_FINAL'
            WHEN evidence_verified IS FALSE
                THEN 'UNVERIFIED_EVIDENCE'
            WHEN measure_kind IN ('GOOD_RATE', 'BAD_RATE')
             AND (
                numerator IS NULL
                OR denominator IS NULL
                OR numerator < 0
                OR denominator <= 0
                OR numerator > denominator
                OR measured_ms IS NOT NULL
             )
                THEN 'INVALID_RAW_METRIC'
            WHEN measure_kind = 'DURATION_LOWER'
             AND (
                measured_ms IS NULL
                OR measured_ms < 0
                OR numerator IS NOT NULL
                OR denominator IS NOT NULL
             )
                THEN 'INVALID_RAW_METRIC'
            ELSE 'OK'
        END AS metric_status
    FROM joined
),
normalized AS (
    SELECT
        *,
        CASE
            WHEN metric_status <> 'OK' THEN NULL
            WHEN measure_kind = 'GOOD_RATE'
                THEN numerator::NUMERIC / denominator
            WHEN measure_kind = 'BAD_RATE'
                THEN 1 - numerator::NUMERIC / denominator
            WHEN measure_kind = 'DURATION_LOWER'
             AND measured_ms <= target_ms THEN 1::NUMERIC
            WHEN measure_kind = 'DURATION_LOWER'
             AND measured_ms >= fail_ms THEN 0::NUMERIC
            WHEN measure_kind = 'DURATION_LOWER'
                THEN (fail_ms - measured_ms)
                     / (fail_ms - target_ms)
            ELSE NULL
        END AS normalized_score
    FROM validated
)
SELECT
    metric_id,
    dimension,
    measure_kind,
    numerator,
    denominator,
    measured_ms,
    metric_status,
    ROUND(normalized_score, 6) AS normalized_score,
    weight,
    CASE
        WHEN metric_status <> 'OK' THEN NULL
        WHEN is_critical
         AND normalized_score < min_required_score
            THEN 'HARD_GATE_FAIL'
        ELSE 'NO_HARD_GATE_FAILURE'
    END AS metric_gate_status
FROM normalized
ORDER BY dimension, metric_id;
```

### 13.1. Tại sao dùng `CASE` và kiểu `NUMERIC`?

- `numerator::NUMERIC / denominator` tránh phép chia nguyên làm mất phần thập phân.
- `CASE` kiểm tra mẫu số, tỷ lệ âm hoặc lớn hơn 1 **trước khi tính score**.
- Duration được phân loại trước: nếu thiếu giá trị hoặc âm, không cho đi qua hàm ngưỡng.
- `metric_status` giữ được nguyên nhân, không dùng `COALESCE(score, 1)` hoặc `COALESCE(score, 0)`.
- `ROUND(...,6)` ở `SELECT` chỉ để **hiển thị**; giá trị chuẩn hóa nội bộ chưa bị làm tròn trước khi tổng hợp.

**Trường hợp dữ liệu chưa đáng tin:** một observation có `is_final=TRUE` và `evidence_verified=TRUE` không chứng minh tự động rằng mọi timestamp hoặc mẫu số đều đúng. Hai flag này chỉ có giá trị khi được tạo từ **bằng chứng manifest/reconciliation, rule và audit** có thật. Cần kiểm tra ngoài query các source snapshots cùng phạm vi và metric definitions đúng version.

### 13.2. Thứ tự kiểm tra ảnh hưởng reason code

Query ưu tiên `NOT_FINAL` hơn `INVALID_RAW_METRIC`. Nếu muốn ghi **tất cả** vi phạm của một metric thay vì reason đầu tiên, cần bảng nhiều `reason_code` hoặc các cờ độc lập. Không cộng mỗi reason thành số metric lỗi khác nhau nếu một metric có nhiều vấn đề.

Các rule `accuracy` dùng mẫu kiểm chứng phải có `sampling_method` và `gold_reference_version`, không coi `evidence_verified=TRUE` do một người tự đánh dấu là bằng chứng khoa học đủ cho mọi phạm vi.

## 14. SQL: tính điểm tổng hợp nhưng không giấu metric thiếu

Để làm rõ thứ tự, đoạn sau là một **truy vấn khép kín** kết hợp validation, normalization và aggregation. Nó dùng cùng bảng và cùng ba tham số như mục 13.

```sql
WITH joined AS (
    SELECT c.*, o.run_id, o.source_snapshot_id,
           o.measured_as_of, o.numerator,
           o.denominator, o.measured_ms,
           o.is_final, o.evidence_verified
    FROM dq_score_metric_contract AS c
    LEFT JOIN dq_score_metric_observation AS o
      ON c.scope_id = o.scope_id
     AND c.policy_version = o.policy_version
     AND c.metric_id = o.metric_id
     AND o.run_id = $1
    WHERE c.scope_id = $2
      AND c.policy_version = $3
),
validated AS (
    SELECT *,
        CASE
            WHEN run_id IS NULL THEN 'MISSING_METRIC'
            WHEN is_final IS FALSE THEN 'NOT_FINAL'
            WHEN evidence_verified IS FALSE
                THEN 'UNVERIFIED_EVIDENCE'
            WHEN measure_kind IN ('GOOD_RATE', 'BAD_RATE')
             AND (
                numerator IS NULL OR denominator IS NULL
                OR denominator <= 0 OR numerator < 0
                OR numerator > denominator
                OR measured_ms IS NOT NULL
             ) THEN 'INVALID_RAW_METRIC'
            WHEN measure_kind = 'DURATION_LOWER'
             AND (
                measured_ms IS NULL OR measured_ms < 0
                OR numerator IS NOT NULL
                OR denominator IS NOT NULL
             ) THEN 'INVALID_RAW_METRIC'
            ELSE 'OK'
        END AS metric_status
    FROM joined
),
normalized AS (
    SELECT *,
        CASE
            WHEN metric_status <> 'OK' THEN NULL
            WHEN measure_kind = 'GOOD_RATE'
                THEN numerator::NUMERIC / denominator
            WHEN measure_kind = 'BAD_RATE'
                THEN 1 - numerator::NUMERIC / denominator
            WHEN measure_kind = 'DURATION_LOWER'
             AND measured_ms <= target_ms THEN 1::NUMERIC
            WHEN measure_kind = 'DURATION_LOWER'
             AND measured_ms >= fail_ms THEN 0::NUMERIC
            ELSE (fail_ms - measured_ms)
                 / (fail_ms - target_ms)
        END AS score
    FROM validated
),
summary AS (
    SELECT
        COUNT(*) AS contract_metrics,
        COUNT(DISTINCT dimension) AS contract_dimensions,
        SUM(weight) AS total_weight,
        COUNT(*) FILTER (
            WHERE metric_status = 'OK'
        ) AS measured_metrics,
        COUNT(DISTINCT source_snapshot_id) FILTER (
            WHERE metric_status = 'OK'
        ) AS source_snapshots,
        COUNT(DISTINCT measured_as_of) FILTER (
            WHERE metric_status = 'OK'
        ) AS as_of_count,
        SUM(weight * score) AS weighted_score,
        COALESCE(BOOL_OR(
            is_critical AND (
                metric_status <> 'OK'
                OR score < min_required_score
            )
        ), FALSE) AS critical_failed
    FROM normalized
)
SELECT
    contract_metrics,
    measured_metrics,
    total_weight,
    CASE
        WHEN contract_metrics = 6
         AND contract_dimensions = 6
         AND measured_metrics = contract_metrics
         AND ABS(total_weight - 1) <= 0.000001
         AND source_snapshots = 1
         AND as_of_count = 1
        THEN ROUND(100 * weighted_score, 2)
        ELSE NULL
    END AS quality_score_100,
    CASE
        WHEN contract_metrics <> 6
          OR contract_dimensions <> 6
            THEN 'POLICY_INCOMPLETE'
        WHEN ABS(total_weight - 1) > 0.000001
          OR total_weight IS NULL
            THEN 'INVALID_WEIGHTS'
        WHEN measured_metrics <> contract_metrics
            THEN 'NOT_MEASURABLE'
        WHEN source_snapshots <> 1 OR as_of_count <> 1
            THEN 'INCOMPATIBLE_SCOPE'
        WHEN critical_failed
            THEN 'BLOCK'
        WHEN weighted_score < 0.95
            THEN 'REVIEW'
        ELSE 'PASS'
    END AS release_decision
FROM summary;
```

**Giải thích:**

- Bài minh họa chỉ có **6 metric, đúng một metric cho mỗi chiều**, nên kiểm tra `contract_metrics=6` và `contract_dimensions=6`. Production có nhiều metric/chiều phải thay bằng **policy coverage/required-metric rules có version**, không cố giữ số 6.
- `LEFT JOIN` bắt được metric vắng mặt; khi một metric không có dữ liệu đủ tin cậy, `measured_metrics < contract_metrics`, kết quả **không phát hành điểm chính thức**.
- `total_weight=1` là quy tắc bất biến; không tự chia lại theo các metric còn tồn tại.
- Mọi metric phải dùng cùng `source_snapshot_id` và `measured_as_of` trong ví dụ. Với nhiều nguồn đầu vào hợp lệ hoặc các chiều đo ở cửa sổ khác nhau nhưng có quan hệ được quản lý, cần một **run manifest** định nghĩa cụ thể mối quan hệ đó thay vì ép tất cả cùng một ID.
- `quality_score_100` có thể hiển thị **ngay cả khi `release_decision='BLOCK'`** do hard rule, nếu tất cả metric vẫn đo được. Điều này giúp giải thích “điểm cao nhưng không được phát hành”.
- Ngưỡng `0,95` trong ví dụ là **ngưỡng review tổng hợp minh họa**. Nó không được thay thế những hard rules nghiệp vụ.
- Để đánh giá lịch sử, bảng kết quả/metadata phải lưu `run_id`, contract/version, raw numerators/denominators, snapshot và evidence. **Không cập nhật đè** một run cũ khi thay policy.

### 14.1. Một thiếu sót còn lại cần tránh trong production

Kiểm tra `source_snapshots=1` dựa trên observation **không tự chứng minh** snapshot chứa đủ dòng nguồn hoặc tất cả các metric dùng đúng cohort theo nghĩa nghiệp vụ. Cần kiểm tra manifest, watermark, nguồn tham chiếu, grain và tên rule trước khi gọi SQL này. Với dữ liệu accuracy từ một mẫu riêng, `source_snapshot_id` có thể chỉ vào snapshot dữ liệu chính còn `sample_id` được lưu riêng; phải kiểm tra quan hệ chứng cứ tương ứng.

## 15. Java 17+: chuẩn hóa và tổng hợp bằng BigDecimal

Ví dụ bên dưới giữ các raw counts dưới dạng `long` và dùng `BigDecimal` khi chia/tính điểm, để tránh sai số không cần thiết trong công thức có trọng số. Nó mô hình hóa một policy **đúng sáu metric**, mỗi metric có trạng thái final/evidence.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class QualityScoreNormalizer {
    enum Kind { GOOD_RATE, BAD_RATE, DURATION_LOWER }

    record MetricContract(
        String id, String dimension, Kind kind,
        BigDecimal weight, BigDecimal targetMs,
        BigDecimal failMs, BigDecimal minRequiredScore,
        boolean critical
    ) {}

    record Observation(
        Long numerator, Long denominator,
        BigDecimal measuredMs,
        boolean isFinal, boolean evidenceVerified
    ) {}

    record Component(
        String metricId, String status, BigDecimal score
    ) {}

    record Overall(
        String decision, BigDecimal score100,
        List<Component> components
    ) {}

    static BigDecimal dec(String value) {
        return new BigDecimal(value);
    }

    static void validateContract(MetricContract c) {
        if (c == null || c.id() == null || c.id().isBlank()
                || c.dimension() == null || c.dimension().isBlank()
                || c.kind() == null || c.weight() == null
                || c.minRequiredScore() == null
                || c.weight().compareTo(BigDecimal.ZERO) <= 0
                || c.weight().compareTo(BigDecimal.ONE) > 0
                || c.minRequiredScore().compareTo(BigDecimal.ZERO) < 0
                || c.minRequiredScore().compareTo(BigDecimal.ONE) > 0)
            throw new IllegalArgumentException(
                "Invalid metric contract"
            );

        if (c.kind() == Kind.DURATION_LOWER) {
            if (c.targetMs() == null || c.failMs() == null
                    || c.targetMs().signum() < 0
                    || c.failMs().compareTo(c.targetMs()) <= 0)
                throw new IllegalArgumentException(
                    "Invalid duration thresholds"
                );
        } else if (c.targetMs() != null || c.failMs() != null) {
            throw new IllegalArgumentException(
                "Rate metric cannot use duration boundaries"
            );
        }
    }

    static Component normalize(
            MetricContract c, Observation x) {
        validateContract(c);

        if (x == null)
            return new Component(c.id(), "MISSING_METRIC", null);
        if (!x.isFinal())
            return new Component(c.id(), "NOT_FINAL", null);
        if (!x.evidenceVerified())
            return new Component(
                c.id(), "UNVERIFIED_EVIDENCE", null
            );

        BigDecimal score;
        if (c.kind() == Kind.GOOD_RATE
                || c.kind() == Kind.BAD_RATE) {
            if (x.numerator() == null || x.denominator() == null
                    || x.denominator() <= 0
                    || x.numerator() < 0
                    || x.numerator() > x.denominator()
                    || x.measuredMs() != null)
                return new Component(
                    c.id(), "INVALID_RAW_METRIC", null
                );

            BigDecimal rate = BigDecimal.valueOf(x.numerator())
                .divide(BigDecimal.valueOf(x.denominator()),
                        12, RoundingMode.HALF_UP);
            score = c.kind() == Kind.GOOD_RATE
                ? rate : BigDecimal.ONE.subtract(rate);
        } else {
            if (x.measuredMs() == null
                    || x.measuredMs().signum() < 0
                    || x.numerator() != null
                    || x.denominator() != null)
                return new Component(
                    c.id(), "INVALID_RAW_METRIC", null
                );

            BigDecimal ms = x.measuredMs();
            if (ms.compareTo(c.targetMs()) <= 0) {
                score = BigDecimal.ONE;
            } else if (ms.compareTo(c.failMs()) >= 0) {
                score = BigDecimal.ZERO;
            } else {
                score = c.failMs().subtract(ms)
                    .divide(
                        c.failMs().subtract(c.targetMs()),
                        12, RoundingMode.HALF_UP
                    );
            }
        }

        if (score.compareTo(BigDecimal.ZERO) < 0
                || score.compareTo(BigDecimal.ONE) > 0)
            return new Component(
                c.id(), "INVALID_NORMALIZED_SCORE", null
            );

        return new Component(c.id(), "OK", score);
    }

    static Overall aggregate(
            List<MetricContract> contracts,
            Map<String, Observation> observations) {
        if (contracts == null || observations == null)
            throw new IllegalArgumentException("Missing inputs");

        Map<String, Boolean> seen = new HashMap<>();
        BigDecimal weights = BigDecimal.ZERO;
        BigDecimal weighted = BigDecimal.ZERO;
        boolean missing = false;
        boolean hardGateFail = false;
        List<Component> components =
            new java.util.ArrayList<>();

        for (MetricContract c : contracts) {
            validateContract(c);
            if (seen.putIfAbsent(c.id(), true) != null)
                throw new IllegalArgumentException(
                    "Duplicate metric id"
                );
            weights = weights.add(c.weight());

            Component result = normalize(
                c, observations.get(c.id())
            );
            components.add(result);

            if (!result.status().equals("OK")) {
                missing = true;
                continue;
            }
            weighted = weighted.add(
                c.weight().multiply(result.score())
            );
            if (c.critical()
                    && result.score().compareTo(
                        c.minRequiredScore()) < 0) {
                hardGateFail = true;
            }
        }

        // Demo: đúng một metric cho mỗi chiều chất lượng.
        if (contracts.size() != 6
                || weights.compareTo(BigDecimal.ONE) != 0)
            return new Overall(
                "INVALID_POLICY", null, components
            );

        if (missing)
            return new Overall(
                "NOT_MEASURABLE", null, components
            );

        BigDecimal score100 = weighted.multiply(
            BigDecimal.valueOf(100)
        ).setScale(2, RoundingMode.HALF_UP);

        String decision = hardGateFail
            ? "BLOCK"
            : weighted.compareTo(dec("0.95")) < 0
              ? "REVIEW" : "PASS";

        return new Overall(
            decision, score100, components
        );
    }

    public static void main(String[] args) {
        List<MetricContract> policy = List.of(
            new MetricContract(
                "completeness", "COMPLETENESS", Kind.GOOD_RATE,
                dec("0.25"), null, null, dec("0.95"), true
            ),
            new MetricContract(
                "validity", "VALIDITY", Kind.GOOD_RATE,
                dec("0.20"), null, null, dec("0"), false
            ),
            new MetricContract(
                "accuracy", "ACCURACY", Kind.GOOD_RATE,
                dec("0.15"), null, null, dec("0"), false
            ),
            new MetricContract(
                "consistency", "CONSISTENCY", Kind.BAD_RATE,
                dec("0.15"), null, null, dec("0"), false
            ),
            new MetricContract(
                "uniqueness", "UNIQUENESS", Kind.BAD_RATE,
                dec("0.10"), null, null, dec("0"), false
            ),
            new MetricContract(
                "timeliness", "TIMELINESS",
                Kind.DURATION_LOWER,
                dec("0.15"), dec("600000"), dec("2400000"),
                dec("1.00"), true
            )
        );

        Map<String, Observation> x = Map.of(
            "completeness",
            new Observation(9700L, 10000L, null, true, true),
            "validity",
            new Observation(9600L, 10000L, null, true, true),
            "accuracy",
            new Observation(196L, 200L, null, true, true),
            "consistency",
            new Observation(100L, 10000L, null, true, true),
            "uniqueness",
            new Observation(50L, 10000L, null, true, true),
            "timeliness",
            new Observation(
                null, null, dec("780000"), true, true
            )
        );

        Overall result = aggregate(policy, x);
        System.out.println(result.score100()); // 96.45
        System.out.println(result.decision());  // BLOCK
        for (Component component : result.components()) {
            System.out.println(
                component.metricId() + " = "
                + component.status() + " / "
                + component.score()
            );
        }
    }
}
```

### 15.1. Điểm tương đồng và khác biệt với SQL

- Cả Java và SQL đều xử lý **`GOOD_RATE`, `BAD_RATE` và `DURATION_LOWER`** theo cùng công thức.
- Cả hai đều xem metric thiếu/chưa chốt/chưa xác minh là **không đo được**, không tự bù bằng điểm 0/1.
- Trọng số `0,25+0,20+0,15+0,15+0,10+0,15=1`; điểm là **96,45**.
- Timeliness `0,90<1,00` với `critical=true` → **BLOCK**, dù điểm lớn hơn ngưỡng overall 95.
- Java so `BigDecimal.compareTo` nên `1.0` và `1.00` có cùng giá trị; `equals` lại có thể phân biệt scale.
- Cả hai ví dụ chỉ kiểm tra **một metric cho mỗi chiều**. Trong sản xuất phải kiểm tra danh sách dimension, metric coverage, compatibility của `scope/as_of/snapshot` và các rule nâng cao.

**Giới hạn code:** Java minh họa không kết nối database, không tự xác minh manifest, không tạo mẫu accuracy, không xây percentile latency và không đo độ bất định. Nó nhận raw observations **đã được đo đúng** từ các pipeline đáng tin. Một chương trình có thể chạy và trả `96,45` vẫn không tạo ra kết quả đáng tin nếu input metric contract sai.

## 16. Thiết kế nhiều metric trong một chiều

Ví dụ **độ đầy đủ** có thể gồm:

- `required_field_completeness`.
- `required_row_coverage`.
- `reference_field_presence`.

Có hai cấu trúc thường gặp.

### 16.1. Gộp metric trong chiều, rồi gộp các chiều

\[
S_d=\sum_{j=1}^{m_d}v_{dj}s_{dj},
\qquad\sum_jv_{dj}=1
\]

\[
S_{\mathrm{overall}}=\sum_dw_dS_d,
\qquad\sum_dw_d=1
\]

Trong đó:

- `v_dj` là trọng số **metric bên trong chiều d**.
- `w_d` là trọng số **giữa các chiều**.

Cấu trúc này giúp giữ ý nghĩa **“Completess được ưu tiên 25%”** ngay cả khi thêm một metric mới cho Completeness. Nếu dùng một bảng flat và mỗi metric tự có trọng số cấp toàn hệ, việc thêm ba metric cho completeness mà không điều chỉnh đúng có thể làm chiều này được ưu tiên ngoài dự tính.

### 16.2. Tránh đếm đôi cùng bằng chứng

Nếu `required_field_completeness` và `non_null_rate` đều đo cùng một tập trường, gộp cả hai với trọng số lớn có thể **đếm cùng lỗi hai lần**. Không nhất thiết cấm metric tương quan, nhưng cần:

1. So mục tiêu và mức hạt của từng metric.
2. Nhận diện **bằng chứng trùng** giữa các rule.
3. Quyết định giữ/loại hoặc điều chỉnh trọng số theo rủi ro.
4. Kiểm tra độ nhạy của overall score khi một chiều xấu.
5. Đối chiếu với mục tiêu downstream chứ không tối ưu score trên chính score.

Một điểm số nên dễ giải thích được **“vì sao tăng/giảm”**, không chỉ là output của một công thức có hàng chục trọng số khó truy vết.

## 17. Monitoring, baseline và quyết định phát hành

### 17.1. Theo dõi cả số gốc, score và các trạng thái

Dashboard tối thiểu cần:

| Trường | Vì sao cần? |
|---|---|
| `run_id, scope_id, dataset, policy_version` | Tái lập và lọc đúng kết quả |
| `raw_value, unit, numerator, denominator` | Chứng minh nguyên nhân thay đổi score |
| `normalized_score, direction, normalizer_version` | Kiểm soát hàm chuẩn hóa |
| `weight, dimension_score, overall_score` | Giải thích đóng góp |
| `metric_status, evidence_status` | Không che metric thiếu |
| `hard_gate_status, release_decision` | Điểm cao không bù vi phạm |
| `as_of, source_snapshot_id, manifest_id` | Chống trộn các thời điểm |
| `sample_count, sampling_method, confidence_status` | Không nhầm mẫu nhỏ với đo toàn tập |
| `reviewer, override_reason, incident_id` | Kiểm toán ngoại lệ |
| `baseline_score_distribution, drift_indicator` | Phát hiện thay đổi sau deploy |

Khi tổng score giảm, cần giải thích **từ metric nào** và **do giá trị thô, mẫu số, trọng số hay normalizer**. Một policy đổi làm điểm giảm không tự chứng minh dữ liệu xuống cấp.

### 17.2. Không để thay đổi score che thay đổi dữ liệu

Ví dụ số dòng NULL tăng từ 10 lên 100, nhưng denominator lại giảm từ 10.000 xuống 1.000 vì thiếu partition. Tỷ lệ NULL có thể tăng nhiều, nhưng **số lượng bản ghi nguồn mất mới là rủi ro gốc**.

Một giám sát tốt dùng đồng thời:

- Volume / manifest coverage / missing source partitions.
- Tử số, mẫu số và score từng metric.
- Normalized score theo policy version.
- Hard-rule violation counts và mức ảnh hưởng nghiệp vụ.
- Baseline, distribution shift, anomaly count.
- Dữ liệu trễ, backfill, retry/quarantine và kết quả đối soát sau phục hồi.

**Không chỉ tối ưu trung bình.** Một vài bản ghi ảnh hưởng giao dịch lớn có thể quan trọng hơn hàng nghìn lỗi nhẹ. Với lỗi có severity khác nhau, thêm metric **exposure-weighted impact** hoặc hard gate thay vì chỉ sửa trọng số một cách chủ quan.

## 18. Quy trình đổi policy và xử lý sự cố

### 18.1. Thay ngưỡng hoặc trọng số

Khi cần đổi `policy_v1` thành `policy_v2`:

1. **Đóng băng tập dữ liệu kiểm chứng** cùng `as_of` và nguồn chứng cứ.
2. Chạy hai policy trên **cùng raw metric observations**, không tạo hai tập mẫu khác nhau.
3. So số đo, score từng chiều, overall score và **release decisions**.
4. Đếm chuyển trạng thái `PASS→BLOCK`, `BLOCK→PASS`, `PASS→REVIEW` và `NOT_MEASURABLE→...`.
5. Kiểm tra những metric nào vừa đổi hàm/đơn vị/denominator; **không gộp thay đổi nhiều nguyên nhân** mà không giải thích.
6. Làm **sensitivity analysis** theo trọng số và kiểm tra những failure mode nghiêm trọng vẫn bị hard gate chặn.
7. Được chủ dữ liệu và consumer phê duyệt; lưu `approval_id` và thời gian có hiệu lực.
8. Triển khai shadow/canary, giám sát sau deploy và giữ khả năng rollback.
9. Giữ **lịch sử score của v1**; không sửa đè để báo cáo cũ trông như đã chạy v2.
10. Nếu phải restate báo cáo, ghi rõ bản gốc/bản thay thế, nguyên nhân và người phê duyệt.

### 18.2. Runbook khi điểm bất thường

1. Xác định `dataset/scope/run/policy` và metric/chiều đóng góp lớn nhất vào thay đổi.
2. Kiểm tra **source manifest, watermark và trạng thái final**.
3. So raw counts, numerator/denominator, danh sách vi phạm và tính duy nhất của grain.
4. Xác minh đơn vị, hàm chuẩn hóa, chiều HIGHER/LOWER, ngưỡng và source version.
5. Kiểm tra độ bao phủ mẫu, quy tắc accuracy hoặc dữ liệu reference có đến muộn không.
6. So với baseline cùng season/cohort, xác định thay đổi nghiệp vụ thật hay sự cố pipeline.
7. Nếu lỗi data, cách ly hoặc chặn consumer theo hard gate, sửa nguồn/transform và replay idempotent.
8. Đối soát raw → accepted/quarantine → published; không làm mất bản ghi và không nhân tiền.
9. Tạo run mới, lưu kết quả mới lẫn incident trước đó; không tự xóa bằng chứng vi phạm đã xảy ra.
10. Bổ sung regression test để ngăn công thức hoặc phiên bản policy tái gây lỗi.

## 19. Các lỗi chuẩn hóa thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Cộng 97%, 100 dòng lỗi và 13 phút | Không có đơn vị chung, điểm vô nghĩa | Xác định metric kind và hàm chuẩn hóa riêng |
| Đảo chiều metric sai | Tỷ lệ lỗi tăng lại làm điểm tăng | `BAD_RATE: 1−bad/eligible` |
| `1−duration` khi duration tính bằng phút | Điểm âm, sai nghĩa | Hàm `target/fail` theo đơn vị thống nhất |
| `NULL→1` vì “không thấy lỗi” | Che metric chưa đo | `MISSING_METRIC/NOT_MEASURABLE` |
| `NULL→0` rồi gọi là đo được | Đánh đồng thiếu dữ liệu với chất lượng 0 | Gắn status riêng; scenario bound nếu cần |
| Mẫu số 0 trả score 100 | Dataset rỗng được đánh giá hoàn hảo | `NO_ELIGIBLE_ROWS` và coverage gate |
| Tử số lớn hơn mẫu số được `LEAST(...,1)` | Che lỗi đếm hoặc join | `INVALID_RAW_METRIC` |
| Trung bình các % của batch khác kích thước | Kết quả sai cho chất lượng theo dòng | `SUM(numerator)/SUM(denominator)` |
| Trung bình các p95 hằng ngày | Không phải p95 toàn kỳ | Raw latencies hoặc quantile sketch phù hợp |
| Trọng số của các metric thiếu tự được chia lại | Điểm tốt giả vì thiếu chiều khó đo | Policy coverage bắt buộc |
| Tổng score cao nên bỏ qua hard failure | Phát hành dữ liệu nguy hiểm | Score và release decision độc lập |
| Lấy min/max từ cùng batch để định nghĩa thang | Không so được giữa kỳ | Ngưỡng/baseline cố định có version |
| Rounding mỗi score trước khi tổng | Sai lệch ở ranh giới gate | Giữ độ chính xác; làm tròn khi hiển thị |
| Trộn scope hoặc thời điểm | Điểm không đại diện một trạng thái dữ liệu | `run_id/as_of/source_snapshot` nhất quán |
| Điểm accuracy trên mẫu thuận tiện được coi là toàn tập | Thiên lệch và quá tự tin | Sample design, gold source, uncertainty |
| Trọng số nhiều metric giống nhau bị đếm đôi | Một lỗi ảnh hưởng nhiều lần | Hierarchical weighting và review tương quan |
| Policy mới ghi đè score lịch sử | Không thể tái lập hoặc audit | Version, shadow run, restatement |

## 20. Bài thực hành có đáp án

### 20.1. Bài tập A — Chuẩn hóa sáu metric và tính điểm tổng

Giả sử cùng một snapshot đã chốt và metric contract hợp lệ:

| Metric | Quan sát | Trọng số |
|---|---|---:|
| Completeness, good rate | `9700/10000` | 0,25 |
| Validity, good rate | `9600/10000` | 0,20 |
| Accuracy, good rate | `196/200` | 0,15 |
| Consistency, bad rate | `100/10000` | 0,15 |
| Uniqueness, bad rate | `50/10000` | 0,10 |
| Timeliness, duration lower | `13 phút`, target 10, fail 40 | 0,15 |

**Câu hỏi:**

1. Tính normalized score của từng metric.
2. Tính điểm tổng hợp trên thang 0–100.
3. Nếu timeliness có hard rule `p95≤10 phút`, được `PASS` không?
4. Có được gọi điểm tổng là “tỷ lệ bản ghi đúng” không?

**Đáp án A:**

```text
Completeness = 9700/10000 = 0.970
Validity     = 9600/10000 = 0.960
Accuracy     = 196/200    = 0.980
Consistency  = 1-100/10000= 0.990
Uniqueness   = 1-50/10000 = 0.995
Timeliness   = (40-13)/(40-10) = 0.900

Weighted sum =
  0.25×0.970 + 0.20×0.960 + 0.15×0.980
+ 0.15×0.990 + 0.10×0.995 + 0.15×0.900
= 0.96450

QualityScore = 96.45/100
Hard timeliness rule = FAIL
Release decision = BLOCK
```

Điểm tổng hợp **không phải** tỷ lệ bản ghi đúng. Nó chỉ là điểm theo **hàm chuẩn hóa và trọng số** đã định nghĩa. Vi phạm SLA bắt buộc vẫn dẫn tới `BLOCK`.

### 20.2. Bài tập B — Mẫu số khác nhau

Có hai batch:

```text
Batch A: 990 valid / 1000 checked = 99%
Batch B:  80 valid /  100 checked = 80%
```

**Yêu cầu:** Tính trung bình phần trăm batch và validity rate trên toàn bộ dòng. Nếu consumer hỏi “một dòng bất kỳ từ hai batch có bao nhiêu khả năng đạt rule trong tập đo”, dùng chỉ số nào?

**Đáp án B:**

- Trung bình hai batch: `(99%+80%)/2=89,5%`.
- Rate toàn bộ dòng: `(990+80)/(1000+100)=1070/1100≈97,2727%`.
- Nếu mỗi dòng có trọng số bằng nhau và hai batch là tập đầy đủ, dùng **97,27%**. Không nói 89,5% là sai trong mọi mục đích: nó trả lời câu hỏi **“batch trung bình”** chứ không phải **“dòng trung bình”**.

### 20.3. Bài tập C — Metric thiếu có nên chia lại trọng số?

Một policy có ba metric và trọng số `(0,5;0,3;0,2)`. Metric có trọng số `0,5` chưa được đo. Hai metric còn lại lần lượt có score `0,98` và `1,00`.

**Câu hỏi:**

1. Nếu tự chuẩn hóa lại trọng số còn lại, điểm là bao nhiêu?
2. Đó có phải điểm chất lượng chính thức hợp lệ theo policy bắt buộc đo cả ba không?
3. Nếu thiếu metric là do không có đối tượng đủ điều kiện thật sự, xử lý thế nào?

**Đáp án C:**

```text
Naive reweight:
  (0.3×0.98 + 0.2×1.00)/(0.3+0.2)
= (0.294 + 0.2)/0.5
= 0.988 = 98.8/100
```

Nhưng **98,8 không phải điểm chính thức** khi metric 0,5 là bắt buộc: phải trả **`NOT_MEASURABLE`** và nêu nguyên nhân. Nếu metric thật sự `NOT_APPLICABLE`, chủ nghiệp vụ cần **policy/weight profile có version áp cho phạm vi này**, không tự bỏ nó khỏi mẫu số ở thời điểm chấm.

### 20.4. Bài tập D — Đổi đơn vị thời gian

Metric timeliness có target **600.000 ms** và fail boundary **2.400.000 ms**. Một hệ thống gửi `x=900000` và metadata nói đơn vị là **mili-giây**.

**Câu hỏi:**

1. Đổi `x` ra phút.
2. Tính score piecewise.
3. Nếu một worker tưởng `900000` là **giây**, chuyện gì xảy ra?
4. Nếu `x=-10`, có nên cắt thành 0 rồi cho score 1 không?

**Đáp án D:**

1. `900.000 ms = 900 giây = 15 phút`.
2. `s=(2400000-900000)/(2400000-600000)=1500000/1800000=0,833333...`.
3. Nếu hiểu nhầm đơn vị, score và quyết định SLA **sai nghiêm trọng**. Cần kiểm tra `raw_unit`/schema trước khi chuẩn hóa.
4. **Không.** Duration âm là `INVALID_RAW_METRIC` hoặc lỗi timestamp/clock; không được âm thầm clamp thành 0.

### 20.5. Bài tập E — Accuracy từ mẫu nhỏ

Một dataset có 1.000.000 bản ghi. Người kiểm thử chọn **100 dòng dễ đối chiếu**, thấy **100 dòng đúng**.

**Yêu cầu:**

1. Normalized score của **mẫu này** là bao nhiêu?
2. Có được kết luận 100% bản ghi trong tập lớn chính xác không?
3. Cần bổ sung những metadata và bước kiểm tra nào trước khi cho score này vào overall score?

**Đáp án E:**

1. `100/100=1,00` trên **mẫu đã chọn**.
2. **Không.** Mẫu thuận tiện dễ gây selection bias, 100 quan sát không tự chứng minh cả triệu dòng đúng.
3. Cần `sampling_method`, `sample_id`, nguồn đối chiếu/gold truth, phân bố của mẫu theo nhóm dữ liệu, reviewer/adjudication, confidence/uncertainty theo thiết kế mẫu, `run_id/as_of/rule_version` và tiêu chí cỡ mẫu tối thiểu. Nếu chưa đủ tin cậy, trạng thái **`UNVERIFIED_EVIDENCE` hoặc `INSUFFICIENT_SAMPLE`**, không tự lấy 1 làm score của toàn tập.

### 20.6. Bài tập F — Khi thêm metric thứ hai trong cùng chiều

Giả sử completeness đang có trọng số 0,25 trong overall score. Nhóm đề xuất thêm `row_coverage` bên cạnh `required_field_presence`.

**Câu hỏi:**

1. Có nên giữ 0,25 cho **cả hai metric** rồi cộng trực tiếp tất cả chiều khác như cũ không?
2. Nếu trọng số completeness vẫn là 0,25, có thể chia trong chiều thế nào?
3. Khi bổ sung metric đo cùng lỗi NULL ở cùng grain, nên kiểm tra gì?

**Đáp án F:**

1. **Không.** Khi đó completeness chiếm tới **0,50** nếu không cân lại, làm sai ưu tiên theo policy.
2. Ví dụ đặt `v_field=0,6` và `v_row=0,4` **trong chiều**, còn trọng số ngoài chiều `w_completeness=0,25`. Khi đó đóng góp completeness = `0,25×(0,6×s_field+0,4×s_row)`.
3. Kiểm tra mức hạt, số dòng/trường thực sự được đo, trùng evidence, tương quan lỗi và tác động của double counting; bổ sung policy version và chạy so sánh lịch sử trước triển khai.

## 21. Ghi nhớ

**Chuẩn hóa chỉ số trước khi tổng hợp điểm** là quá trình **xác nhận hợp đồng đo → kiểm tra tính đầy đủ và bằng chứng → xác định chiều tốt/xấu và đơn vị → áp hàm chuẩn hóa về [0,1] → xác minh trạng thái và trọng số → tính điểm tổng → áp hard gates độc lập**. Tỷ lệ tốt dùng `a/n`, tỷ lệ lỗi dùng `1−b/n`; thời lượng như latency cần **target/fail boundary** có phiên bản, không thể lấy `1−số phút`. Khi thiếu mẫu số, thiếu chứng cứ, chưa chốt snapshot hoặc khác phạm vi, phải báo **không đo được**, không bù 0/1 để làm đẹp điểm. Giữ **raw values, numerator/denominator, as_of, source snapshot, score, weights, policy version và trạng thái gate** để điểm số có thể diễn giải, so sánh, điều tra và kiểm toán. Một điểm tổng cao chỉ có ý nghĩa khi **mọi chiều quan trọng đã được đo đúng và không có vi phạm hard rule bị che khuất**.
