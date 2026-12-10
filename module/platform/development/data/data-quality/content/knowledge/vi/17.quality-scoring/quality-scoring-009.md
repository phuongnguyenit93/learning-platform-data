# Phân tích độ nhạy của điểm với ngưỡng và trọng số

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **điểm chất lượng theo chiều**, **điểm tổng hợp có trọng số**, **ngưỡng đạt**, **ngưỡng cảnh báo** và **điều kiện chặn (hard gate)**.
2. Phân tích **độ nhạy theo trọng số** bằng công thức chính xác khi chuyển trọng số giữa hai chiều, thay vì đổi trọng số tùy ý để làm điểm đẹp hơn.
3. Phân tích **độ nhạy theo ngưỡng**, đo khoảng cách đến ngưỡng (*margin*) và nhận ra quyết định có thể thay đổi đột ngột dù dữ liệu không đổi.
4. Hiểu ảnh hưởng của **tử số, mẫu số, dữ liệu thiếu, nhóm chỉ có ít mẫu, nguồn đối chiếu, coverage** và rule version lên sự ổn định của điểm.
5. Thực hiện **what-if analysis** một biến tại một thời điểm, ma trận trọng số–ngưỡng và kịch bản thay đổi đồng thời, đồng thời phân biệt thay đổi **chính sách** với thay đổi **dữ liệu thực**.
6. Sử dụng **PostgreSQL** để tạo bộ dữ liệu, tính sáu chiều chất lượng, giả lập nhiều trọng số/ngưỡng và áp hard gate trên **điểm chưa làm tròn**.
7. Viết **Java 17** kiểm chứng sáu metric, tổng trọng số, ngưỡng, trạng thái không thể chấm và các trường hợp sát biên với `BigDecimal`.
8. Thiết kế chỉ số **độ bền vững của quyết định**, golden tests, dashboard, SLO và quy trình phê duyệt thay đổi policy.
9. Không để điểm số che rủi ro thuộc sáu chiều của module **DATA_QUALITY**: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.

## 1. Vì sao phân tích độ nhạy của điểm là một kỹ năng quan trọng?

Trong module **DATA_QUALITY**, người học không chỉ kiểm tra format mà còn đo và giám sát các chiều **completeness, validity, accuracy, consistency, uniqueness, timeliness**, phát hiện ngoại lệ, đối soát nguồn và khắc phục pipeline.

Một bảng điểm có thể tính đúng về toán học nhưng vẫn **dẫn đến quyết định không ổn định**:

- Thay trọng số timeliness từ 40% sang 30% có thể khiến cùng dữ liệu vượt ngưỡng.
- Thay ngưỡng đạt từ 85,00 thành 85,35 có thể biến trạng thái PASS thành REVIEW dù không thay một bản ghi nào.
- Accuracy có 6/7 bản ghi khớp; chỉ một bản ghi đổi trạng thái có thể làm metric nhảy **14,29 điểm phần trăm**.
- Một metric được hiển thị **85,35** nhưng điểm thật chỉ **85,349206…**, nên so sánh với ngưỡng 85,35 phải trả **FAIL**, không phải PASS.
- Một hệ thống thiếu nguồn đối chiếu lại gán accuracy=100% khiến điểm tăng giả.
- Một weighted score đạt 96/100 nhưng vẫn có **một mã pháp lý sai**; hard gate có thể yêu cầu chặn ngay.

**Phân tích độ nhạy (sensitivity analysis)** trả lời: “Nếu thay đổi những giả định được phép thay đổi, điểm và quyết định sẽ khác bao nhiêu? Điều gì khiến kết quả dễ bị đảo chiều?”

> Một scorecard tốt cần trả lời **điểm bao nhiêu**, **vì sao**, **dựa trên những bản ghi nào**, **đạt cho use case nào**, và **độ bền của kết luận trước các giả định ra sao**.

### 1.1. Hai mục tiêu phải tách biệt

1. **Đo sự nhạy của chính sách:** giữ nguyên dữ liệu và các dimension scores, thay **trọng số/ngưỡng/gate** theo các phương án được duyệt.
2. **Đo sự nhạy của dữ liệu:** giữ nguyên chính sách, thay **kết quả rule/độ bao phủ/số bản ghi** theo một kịch bản cải thiện hoặc thiếu dữ liệu hợp lệ.

Không diễn giải thay đổi score do **policy** thành cải thiện chất lượng dữ liệu. Không sửa policy chỉ để xóa một cảnh báo.

### 1.2. Phân tích độ nhạy không phải tự động tối ưu điểm

Mục tiêu sai:

~~~text
Thử đủ loại weight + threshold
→ chọn bộ cho nhiều dataset đạt nhất
→ gọi đó là cải tiến chất lượng.
~~~

Mục tiêu đúng:

~~~text
Cố định các ràng buộc rủi ro, hard gates và bằng chứng
→ thiết kế một tập kịch bản được giải thích
→ tính thay đổi điểm/quyết định có thể tái lập
→ thảo luận trade-off với data owner và consumer
→ phê duyệt policy có version
→ sau đó mới sử dụng chính thức.
~~~

Nếu “tối ưu” điểm bằng cách giảm trọng số accuracy của dữ liệu quyết toán xuống 0, hệ thống có thể báo đẹp hơn nhưng rủi ro nghiệp vụ **không biến mất**.

## 2. Từ điển các đại lượng cần phân biệt

| Thuật ngữ | Ý nghĩa | Cần lưu gì? |
|---|---|---|
| **Dimension score** `s_d` | Tỷ lệ PASS trong tập đủ điều kiện của chiều d, tính theo thang 0–100 | Numerator, denominator, coverage, rule version |
| **Weight** `w_d` | Phần đóng góp của chiều d vào điểm tổng theo một use case | Không âm, tổng bằng 1, policy version |
| **Weighted score** `S` | Tổng có trọng số của các dimension scores | Giá trị **chưa làm tròn** và display value |
| **Score threshold** `τ_S` | Mức điểm tổng tối thiểu để đáp ứng một điều kiện | Giá trị, toán tử `>=` hay `>` |
| **Dimension floor** `τ_d` | Mức tối thiểu riêng cho chiều | Có thể là gate hoặc cảnh báo |
| **Evidence coverage** | Phần population có đủ chứng cứ để đánh giá | Mẫu số expected và số có thể đánh giá |
| **Hard gate** | Điều kiện bắt buộc; thất bại thì chặn dù weighted score cao | Rule ID, severity, owner, reason |
| **Margin** | Điểm chưa làm tròn trừ ngưỡng | Giá trị có dấu và đơn vị điểm |
| **Policy scenario** | Bộ weights/ngưỡng/gates được mô phỏng | Scenario ID, nguồn phê duyệt |
| **Decision flip** | Quyết định khác so với chính sách tham chiếu | Scenario nào, thay đổi gì, nguyên nhân |
| **Robustness** | Mức ổn định của kết luận trong phạm vi giả định hợp lệ | Phạm vi biến đổi, số kịch bản, trạng thái |
| **Unscorable** | Không thể chấm vì thiếu bằng chứng/mẫu số/rule | Không tự gán 0 hoặc 100 |

### 2.1. Ba phép so sánh không tương đương

- `score >= threshold`: một ngưỡng trên **điểm tổng hợp**.
- `accuracy >= accuracy_floor`: một ngưỡng riêng cho **một chiều**.
- `critical_mismatch_count = 0`: một **hard gate về lỗi trọng yếu**, không phụ thuộc tỷ lệ trung bình.

Với hệ thống chốt số tiền, cả ba có thể cần đạt **đồng thời**. Một phép `OR` sai chỗ có thể cấp phép công bố vì điểm tổng cao mặc dù vẫn tồn tại lỗi nghiêm trọng.

## 3. Biểu diễn toán học của scorecard

Giả sử tập chiều:

\[
D=\{C,V,A,K,U,T\},
\]

với C = Completeness, V = Validity, A = Accuracy, K = Consistency, U = Uniqueness và T = Timeliness. Chúng dùng đơn vị **điểm phần trăm trong thang 0–100**.

Với mỗi chiều d:

\[
s_d=100\frac{p_d}{n_d},\qquad n_d>0,
\]

trong đó `p_d` là số đánh giá PASS và `n_d` là số đối tượng **đã đánh giá được theo contract**. Phải lưu trạng thái **UNKNOWN** nếu `n_d=0` hoặc thiếu expected universe bắt buộc.

Với use case u:

\[
S_u(\mathbf w,\mathbf s)=\sum_{d\in D}w_{u,d}s_d,
\]

và:

\[
w_{u,d}\ge0,\qquad \sum_{d\in D}w_{u,d}=1.
\]

### 3.1. Điểm tổng là hàm tuyến tính khi giữ dữ liệu cố định

Nếu không có dimension UNKNOWN và dữ liệu cố định, weighted score tuyến tính theo trọng số. Ví dụ chuyển một lượng trọng số `δ` từ chiều j sang chiều i:

\[
w_i'=w_i+\delta,\qquad
w_j'=w_j-\delta.
\]

Giữ các chiều khác không đổi và `0≤δ≤w_j`:

\[
\boxed{\Delta S=\delta(s_i-s_j)}.
\]

Đây là công thức trung tâm của **phân tích độ nhạy theo trọng số**. Không thể tăng một trọng số mà không giảm trọng số khác nếu tổng phải bằng 1. Vì vậy nói “đạo hàm S theo w_i bằng s_i” mà quên ràng buộc tổng là 1 có thể dẫn tới cách giải thích sai.

### 3.2. Điểm theo chiều đổi thì sao?

Giữ nguyên trọng số và chỉ dimension k thay đổi `Δs_k`:

\[
\boxed{\Delta S=w_k\Delta s_k}.
\]

Nếu accuracy tăng 5 điểm phần trăm và trọng số accuracy 30%, điểm tổng tăng **1,5 điểm** — *chỉ khi các dimension khác thực sự không đổi*.

Trong dữ liệu thực, sửa một hàng có thể đồng thời thay **validity, accuracy, consistency, uniqueness, timeliness** và các mẫu số, nên công thức một chiều chỉ là **phân tích cục bộ/giả lập**, không thay việc chạy lại từ raw.

### 3.3. Quyết định là hàm không liên tục

Một policy có thể định nghĩa:

\[
\operatorname{Decision}=
\begin{cases}
\mathrm{UNSCORABLE}, &\text{thiếu chứng cứ bắt buộc},\\
\mathrm{HOLD},&\text{không đạt hard gate về bằng chứng},\\
\mathrm{PASS\_WITH\_WARNINGS},&
S\ge\tau_S\land C\ge\tau_C\land V\ge\tau_V
\land T\ge\tau_T,\\
\mathrm{REVIEW},&\text{còn lại}.
\end{cases}
\]

Một biến động điểm rất nhỏ sát `τ_S` có thể làm quyết định **đảo chiều hoàn toàn**, dù điểm số là hàm liên tục. Đó là lý do cần theo dõi **margin**, không chỉ số lượng PASS.

## 4. Đầu vào thực hành: 10 đơn kỳ vọng, 10 bản giao

Để so trọng số và ngưỡng có ý nghĩa, ta dùng **một bộ dữ liệu bất biến** trong các kịch bản chính sách. Phạm vi là một nguồn đơn hàng mẫu, ngày **09/12/2026**, đơn vị tiền **VND nguyên**, deadline **10:15 UTC**, evaluation cutoff **11:00 UTC**.

### 4.1. Manifest nguồn và tham chiếu

| Order ID | Amount đã đối chiếu (VND) | Deadline |
|---|---:|---|
| O01 | 100.000 | 10:15 UTC |
| O02 | 250.000 | 10:15 UTC |
| O03 | 300.000 | 10:15 UTC |
| O04 | 400.000 | 10:15 UTC |
| O05 | 100.000 | 10:15 UTC |
| O06 | 600.000 | 10:15 UTC |
| O07 | 700.000 | 10:15 UTC |
| O08 | 800.000 | 10:15 UTC |
| O09 | 900.000 | 10:15 UTC |
| O10 | 1.000.000 | 10:15 UTC |

Trong bài, nguồn tham chiếu đã được giả định có thẩm quyền. Thực tế phải bảo đảm tính độc lập, version và hiệu lực thời gian; không sao chép chính dữ liệu cần kiểm tra thành reference.

### 4.2. Physical deliveries đã nhận

| Delivery | Order ID | amount_raw | status | Giờ nhận UTC | Ghi nhận |
|---|---|---|---|---|---|
| D01 | O01 | `100000` | SETTLED | 10:01 | Đúng |
| D02 | O02 | `250000` | SETTLED | 10:02 | Đúng |
| D03 | O03 | `300000` | SETTLED | 10:03 | Bản giao đầu |
| D04 | O03 | `300000` | SETTLED | 10:04 | **Giao trùng** |
| D05 | O04 | `oops` | SETTLED | 10:05 | **Sai định dạng tiền** |
| D06 | O05 | `100000` | CANCELLED | 10:06 | **Mâu thuẫn status–amount** |
| D07 | O06 | `999000` | SETTLED | 10:07 | **Sai amount so với reference** |
| D08 | O07 | `700000` | SETTLED | 10:08 | Đúng |
| D09 | O08 | `800000` | SETTLED | 10:09 | Đúng |
| D10 | O09 | `900000` | SETTLED | 10:21 | **Đến muộn** |
| — | O10 | Không có hàng | — | — | **Thiếu ID kỳ vọng** |

Có **10 expected business IDs**, **10 physical deliveries** nhưng chỉ **9 distinct received business IDs**. Một khóa O03 bị giao trùng, O10 hoàn toàn không đến. O09 có bản đầu tiên sau hạn; O10 cũng đã quá hạn tại cutoff.

**Đây là dữ liệu giả lập để học kỹ thuật sensitivity analysis**, không phải dữ liệu của một hệ thống thực.

### 4.3. Grain và tập có thể đánh giá theo chiều

| Chiều | Population chính | Quy ước trong bài |
|---|---|---|
| Completeness | 10 expected order IDs | Một ID có ≥1 delivery được tính là đã nhận |
| Validity | 10 physical deliveries | Amount và status đúng contract |
| Accuracy | IDs có đúng 1 delivery, amount parse hợp lệ, có reference | Không chọn tùy tiện một bản từ nhóm duplicate |
| Consistency | Deliveries có thể kiểm tra quan hệ amount–status | Amount không parse được → UNKNOWN |
| Uniqueness | 9 observed business keys | Đúng 1 physical delivery cho key là PASS |
| Timeliness | 10 expected IDs đã đến hạn | First delivery ≤ deadline; mất ID là overdue |

Đây là **sáu metric có mẫu số khác nhau**, không phải “sáu phép tính PASS trên cùng 10 hàng”. Do đó không cộng tất cả PASS rồi chia tất cả evaluated để tự đặt một overall score.

## 5. Sáu chỉ số cơ sở và độ bao phủ bằng chứng

### 5.1. Completeness: 9/10 = 90%

Có O01–O09; O10 không tới. D04 là giao thêm O03 nên không tăng số business IDs nhận được:

\[
C=100\times9/10=\mathbf{90}.
\]

### 5.2. Validity: 9/10 = 90%

D05 chứa `amount_raw="oops"`, không phải số nguyên VND theo contract:

\[
V=100\times9/10=\mathbf{90}.
\]

Các bản D03 và D04 đều đúng format, dù bị trùng business key.

### 5.3. Accuracy: 6/7 ≈ 85,7143%

Chỉ đối chiếu trên bảy IDs có **một delivery và amount hợp lệ**: O01, O02, O05, O06, O07, O08, O09. Bản O06 sai tiền so với source of truth; sáu bản còn lại khớp:

\[
A=100\times6/7\approx\mathbf{85{,}7143}.
\]

**Accuracy evidence coverage** ở grain expected IDs:

\[
E_A=100\times7/10=\mathbf{70\%}.
\]

Hai số khác nhau: `A` nói về mức đúng **trong tập đã so được**; `E_A` nói về tỷ lệ **expected IDs có bằng chứng so sánh đủ điều kiện**.

### 5.4. Consistency: 8/9 ≈ 88,8889%

Contract minh họa:

- SETTLED → `settled_amount_vnd > 0`.
- CANCELLED → `settled_amount_vnd = 0`.

D05 amount không parse được, nên consistency **UNKNOWN**. Có 9 deliveries đủ điều kiện; D06 CANCELLED với amount dương là FAIL, tám còn lại PASS:

\[
K=100\times8/9\approx\mathbf{88{,}8889}.
\]

### 5.5. Uniqueness: 8/9 ≈ 88,8889%

Trong 9 logical keys quan sát được, O03 có hai deliveries. Tám keys còn lại xuất hiện đúng một lần:

\[
U=100\times8/9\approx\mathbf{88{,}8889}.
\]

Nếu chọn mẫu số physical delivery, số liệu sẽ là 8/10=80%. **Không trộn metric khác grain** khi so các kịch bản.

### 5.6. Timeliness: 8/10 = 80%

O01–O08 có first delivery đúng hạn. O09 đến muộn, O10 thiếu quá hạn:

\[
T=100\times8/10=\mathbf{80}.
\]

Đây là **delivery timeliness**, không phải “bản có thể quyết toán đúng hạn”. D05 đến đúng giờ dù format sai.

### 5.7. Snapshot cơ sở

| Dimension | PASS / evaluated | Điểm 0–100 | Bằng chứng/ghi chú |
|---|---:|---:|---|
| C – Completeness | 9/10 | 90,0000 | Manifest đủ 10 ID |
| V – Validity | 9/10 | 90,0000 | D05 invalid format |
| A – Accuracy | 6/7 | 85,7143 | Evidence coverage 7/10 |
| K – Consistency | 8/9 | 88,8889 | D05 UNKNOWN; D06 FAIL |
| U – Uniqueness | 8/9 | 88,8889 | O03 duplicated key |
| T – Timeliness | 8/10 | 80,0000 | O09 late, O10 missing |

Những số liệu này là **đầu vào bất biến** cho phần sensitivity theo trọng số/ngưỡng. Khi chuyển sang **sensitivity theo dữ liệu**, phải tính lại tất cả metric bị ảnh hưởng từ raw, không âm thầm giữ mẫu số cũ.

## 6. Hai chính sách trọng số và quyết định tham chiếu

### 6.1. Trọng số Finance và giám sát nội bộ

| Dimension | FINANCE_SETTLEMENT | EXPLORATORY_MONITORING |
|---|---:|---:|
| C | 20% | 20% |
| V | 15% | 10% |
| A | 30% | 10% |
| K | 15% | 10% |
| U | 15% | 10% |
| T | 5% | 40% |
| **Tổng** | **100%** | **100%** |

FINANCE_SETTLEMENT là use case **quyết toán có yêu cầu kiểm soát chặt**. EXPLORATORY_MONITORING chỉ dùng **quan sát và điều tra kỹ thuật nội bộ**, không được biến thành dữ liệu có thẩm quyền để chốt tiền hoặc quyết định về khách hàng.

### 6.2. Điểm tổng cơ sở

Finance:

\[
S_F=
0{,}20(90)+0{,}15(90)+0{,}30(85{,}7142857)
+0{,}15(88{,}8888889)+0{,}15(88{,}8888889)
+0{,}05(80)
\approx\mathbf{87{,}880952}.
\]

Exploratory:

\[
S_E=
0{,}20(90)+0{,}10(90)+0{,}10(85{,}7142857)
+0{,}10(88{,}8888889)+0{,}10(88{,}8888889)
+0{,}40(80)
\approx\mathbf{85{,}349206}.
\]

Bảng điểm hiển thị tương ứng **87,88** và **85,35**, nhưng các phép kiểm tra policy phải dùng **số chưa làm tròn**.

### 6.3. Hard gates minh họa

**FINANCE_SETTLEMENT** phải đạt đồng thời:

- Score ≥95.
- Completeness ≥99%.
- Accuracy ≥99%.
- Accuracy evidence coverage ≥95%.
- Uniqueness =100%.
- Timeliness ≥99%.
- Không có unmatched critical amount, duplicate conflict hoặc lỗi quyền sử dụng dữ liệu chưa phân xử.

Kết quả hiện tại: **BLOCKED** với nhiều lý do. Điểm 87,88 không thể ghi đè hard gate.

**EXPLORATORY_MONITORING** cho giám sát nội bộ không authoritative:

- Score ≥85.
- Completeness ≥85%.
- Validity ≥85%.
- Timeliness ≥75%.
- Phải hiện tất cả ngoại lệ và **không** dùng trực tiếp score để tự sửa hoặc công bố số tiền.

Kết quả cơ sở: **PASS_WITH_WARNINGS**; margin theo score chỉ khoảng **+0,349206 điểm**. Đây là một tình huống **sát ngưỡng**, cần phân tích độ nhạy.

**Mọi ngưỡng là ví dụ để học**, không phải đề xuất chính sách chung. Dữ liệu pháp lý, tài chính và quyền truy cập có thể yêu cầu gate nghiêm ngặt hơn.

## 7. Độ nhạy theo trọng số: công thức chuyển dịch có ràng buộc

### 7.1. Quy tắc chuyển 10 điểm phần trăm trọng số

Với hai chiều i và j:

\[
\Delta S=\delta(s_i-s_j),\qquad \delta=0{,}10.
\]

Lưu ý **10 điểm phần trăm trọng số** khác với “tăng trọng số 10% tương đối”. Nếu trọng số A ban đầu 10%, tăng **10 điểm phần trăm** sẽ thành 20%, còn tăng **10% tương đối** chỉ thành 11%. Phải ghi rõ đơn vị thay đổi.

### 7.2. Kịch bản E1 — chuyển 10 điểm trọng số từ T sang A

Exploratory ban đầu có `w_T=0,40`, `w_A=0,10`. Sau khi chuyển:

~~~text
w_T: 0.40 -> 0.30
w_A: 0.10 -> 0.20
Các trọng số khác không đổi.
~~~

Thay đổi score:

\[
\Delta S=0{,}10(85{,}7142857-80)
\approx +0{,}571429.
\]

Điểm mới:

\[
S_{E1}\approx85{,}349206+0{,}571429
=\mathbf{85{,}920635}.
\]

Nhưng **accuracy evidence coverage vẫn chỉ 70%**, duplicate và missing không biến mất. Số tăng đơn thuần do gán tầm quan trọng cao hơn cho chiều A hiện đang có điểm lớn hơn T.

### 7.3. Kịch bản E2 — chuyển 10 điểm trọng số từ C sang T

~~~text
w_C: 0.20 -> 0.10
w_T: 0.40 -> 0.50
Các trọng số khác không đổi.
~~~

\[
\Delta S=0{,}10(80-90)=-1{,}0,
\]

nên:

\[
S_{E2}=\mathbf{84{,}349206}.
\]

Với ngưỡng ≥85, kịch bản E2 **không đạt**, trong khi dữ liệu gốc và sáu dimension scores hoàn toàn không đổi.

### 7.4. Bảng độ nhạy theo trọng số

| Kịch bản | Thay đổi trọng số | Score chưa làm tròn (xấp xỉ) | Chênh so với E0 | Quyết định với score≥85 và các floor cơ sở |
|---|---|---:|---:|---|
| E0 – BASE | Không đổi | 85,349206 | 0 | PASS_WITH_WARNINGS |
| E1 – T_TO_A_10PP | T −10pp, A +10pp | 85,920635 | +0,571429 | PASS_WITH_WARNINGS |
| E2 – C_TO_T_10PP | C −10pp, T +10pp | 84,349206 | −1,000000 | **REVIEW** |

Không có kịch bản nào làm dữ liệu chính xác hơn. Những phép chuyển được sử dụng như **stress test**, không phải bộ trọng số được phép vận hành ngay.

### 7.5. Ma trận ảnh hưởng của chuyển trọng số

Với `δ=0,10`, chuyển từ nguồn trọng số j sang chiều đích i:

| Chuyển 10pp | Công thức | Chênh điểm |
|---|---|---:|
| T → C | 0,1 × (90−80) | +1,000000 |
| T → A | 0,1 × (85,7143−80) | +0,571429 |
| K → A | 0,1 × (85,7143−88,8889) | −0,317460 |
| C → T | 0,1 × (80−90) | −1,000000 |
| A → T | 0,1 × (80−85,7143) | −0,571429 |

Chuyển trọng số chỉ **hợp lệ** nếu chiều nguồn còn đủ weight (ví dụ Finance T chỉ có 5% nên **không thể chuyển 10pp từ T**). Ngoài giới hạn không âm, còn cần ràng buộc quyền/criticality trong policy. Không tự dùng mọi chuyển dịch toán học như một đề xuất quản trị.

## 8. Độ nhạy theo ngưỡng: điểm không đổi, trạng thái có thể đổi

### 8.1. Margin đo khoảng cách tới ranh giới

Đặt:

\[
M=S-\tau_S.
\]

- `M>0`: điểm lớn hơn ngưỡng.
- `M=0`: vừa đạt nếu toán tử là `>=`, nhưng không đạt nếu toán tử `>`.
- `M<0`: không đạt ngưỡng.

Với E0:

| Ngưỡng score | Score E0 chưa làm tròn | Margin | Kết quả score gate |
|---:|---:|---:|---|
| 84,50 | 85,349206… | +0,849206… | PASS |
| 85,00 | 85,349206… | +0,349206… | PASS |
| 85,25 | 85,349206… | +0,099206… | PASS |
| **85,35** | **85,349206…** | **−0,00079365…** | **FAIL** |
| 85,50 | 85,349206… | −0,150794… | FAIL |
| 86,00 | 85,349206… | −0,650794… | FAIL |

### 8.2. Bẫy làm tròn trước khi so sánh

Sai:

~~~text
raw_score = 85.349206349...
display_score = ROUND(raw_score, 2) = 85.35
display_score >= 85.35  -> TRUE (sai quyết định)
~~~

Đúng:

~~~text
raw_score = 85.349206349...
raw_score >= 85.35      -> FALSE
display_score = 85.35   -> chỉ dùng để HIỂN THỊ
~~~

Đây là khác biệt rất nhỏ về số nhưng có thể tạo quyết định khác. Khi ở sát ngưỡng, cần dùng **số chưa làm tròn với độ chính xác được quy định**; tránh dùng một tỷ lệ từ dashboard đã định dạng cho giao diện làm đầu vào gate.

**Không cần tính “vô hạn số thập phân”**: số hữu tỷ `6/7`, `8/9` và trọng số decimal có thể được lưu bằng `NUMERIC`/`BigDecimal` đủ precision để quyết định đúng. Quan trọng là **không cắt xuống 2 chữ số trước so sánh**.

### 8.3. Strict và inclusive khác nhau

- `score >= 85.00`: bằng 85,00 thì đạt.
- `score > 85.00`: bằng 85,00 thì không đạt.

Các điều kiện nên được **đặc tả bằng toán tử**, không chỉ ghi “threshold 85”. Với rule `duplicate_count=0`, toán tử phải được kiểm thử rõ ràng.

### 8.4. Floor theo chiều có thể đảo kết luận độc lập với score

E0 có Timeliness = **80%**:

- `T≥75%`: đạt floor.
- `T≥80%`: vẫn đạt vì bằng ngưỡng.
- `T≥80,01%`: không đạt.
- `T≥85%`: không đạt.

Nâng floor timeliness từ 75 lên 85 biến E0 thành **REVIEW**, dù weighted score 85,349206… không thay.

Tương tự, Completeness = 90%:

- `C≥90%`: đạt.
- `C≥90,01%`: không đạt.

Ở mẫu chỉ có 10 expected IDs, bước nhảy tỷ lệ với **một đơn** là **10 điểm phần trăm**, nên sự chính xác đến hai chữ số thập phân của ngưỡng không đồng nghĩa quyết định đáng tin ở độ phân giải đó.

## 9. Hard gate và evidence: tại sao không được “đánh đổi”?

### 9.1. Bốn loại kiểm soát khác nhau

| Kiểu | Ví dụ | Vai trò |
|---|---|---|
| **Weighted threshold** | Score ≥85 | Bộ lọc chất lượng tổng hợp |
| **Dimension floor** | Timeliness ≥75 | Không cho chiều yếu bị che |
| **Evidence gate** | Accuracy comparable ≥80% expected | Ngăn điểm cao do chỉ chấm phần dễ |
| **Critical rule gate** | Không có unverified money mismatch | Chặn rủi ro nghiệp vụ không thể đánh đổi |

Một use case có thể có cả bốn. Không nên “đưa accuracy gate vào weight” rồi bỏ gate; một lỗi tiền pháp lý có thể gây hậu quả lớn dù sample nhỏ.

### 9.2. Tăng ngưỡng coverage cũng tạo thay đổi quyết định

E0 có `AccuracyEvidenceCoverage=70%`, trong khi điểm accuracy đạt 85,7143/100 trên bảy IDs.

- Policy giám sát nội bộ **chỉ cảnh báo về coverage**: E0 có thể `PASS_WITH_WARNINGS`.
- Nếu yêu cầu `accuracy_coverage≥80%`: kết quả **HOLD_EVIDENCE**, dù trọng số và score không đổi.
- Finance yêu cầu coverage ≥95%: không đủ điều kiện quyết toán.

Khi tăng coverage requirement, phải xem mục đích sử dụng và khả năng reference; đừng giảm mẫu số expected xuống 7 chỉ để coverage thành 100%.

### 9.3. Hard gate không liên tục và có thể có rủi ro bất đối xứng

Giả sử có 1 đơn sai tiền trong 10 đơn:

- Trong dashboard thử nghiệm, đó là một cảnh báo cần điều tra.
- Trong công bố đối soát tài chính, đó có thể là một **critical block** cho toàn kỳ.

Điều kiện `critical_amount_mismatch_count=0` không thể được “bù” bằng 99,99% bản ghi khác đạt. Phân tích độ nhạy phải giữ gate trong **mọi kịch bản có ý nghĩa nghiệp vụ**, không chỉ chạy công thức weighted score.

### 9.4. Bảng kết quả phải hiển thị nguyên nhân

~~~text
scenario_id: EXPLORATORY_SCORE_THRESHOLD_85_35
weighted_score_raw: 85.349206349...
weighted_score_display: 85.35
score_gate: FAIL
completeness_floor: PASS
validity_floor: PASS
timeliness_floor: PASS
evidence_coverage: 70% (warning)
final_decision: REVIEW
reason_code: WEIGHTED_SCORE_BELOW_RAW_THRESHOLD
~~~

Điểm hiển thị 85,35 và ngưỡng 85,35 **không mâu thuẫn** với quyết định REVIEW; quy tắc hoạt động trên điểm chưa làm tròn.

## 10. Thiết kế bộ kịch bản độ nhạy có thể kiểm toán

### 10.1. One-at-a-time (OAT)

Giữ mọi điều kiện cố định, thay một nút:

1. Thay **chỉ score threshold**: 84,50 → 85,00 → 85,35 → 85,50.
2. Giữ threshold 85, chỉ chuyển **10pp trọng số T→A**.
3. Giữ weight/threshold 85, chỉ tăng **floor timeliness** lên 85%.
4. Giữ weight/threshold, chỉ yêu cầu **evidence coverage ≥80%**.

OAT giúp xác định **điều kiện nào làm đảo quyết định**. Tuy nhiên, nó bỏ qua tương tác nếu nhiều giả định đồng thời thay đổi.

### 10.2. Ma trận (grid) trọng số × ngưỡng

Dùng ba weight scenarios E0/E1/E2 và năm threshold scenarios:

| Threshold scenario | Score floor | Timeliness floor | Accuracy coverage floor |
|---|---:|---:|---:|
| BASE | 85,00 | 75% | 0% (chỉ báo cảnh báo) |
| SCORE_85_35 | 85,35 | 75% | 0% |
| SCORE_85_50 | 85,50 | 75% | 0% |
| TIMELINESS_85 | 85,00 | 85% | 0% |
| COVERAGE_80 | 85,00 | 75% | 80% |

Mỗi scenario vẫn yêu cầu Completeness≥85% và Validity≥85%. Đây là **15 phép đánh giá** trên **cùng dữ liệu**.

| Weight | BASE | SCORE_85_35 | SCORE_85_50 | TIMELINESS_85 | COVERAGE_80 |
|---|---|---|---|---|---|
| E0: 85,3492 | PASS_WITH_WARNINGS | **REVIEW** | **REVIEW** | **REVIEW** | **HOLD_EVIDENCE** |
| E1: 85,9206 | PASS_WITH_WARNINGS | PASS_WITH_WARNINGS | PASS_WITH_WARNINGS | **REVIEW** | **HOLD_EVIDENCE** |
| E2: 84,3492 | **REVIEW** | **REVIEW** | **REVIEW** | **REVIEW** | **HOLD_EVIDENCE** |

Điểm tổng chỉ thay đổi theo **weight scenarios**; quyết định có thể đổi theo cả weight lẫn ngưỡng/gate. Khi policy về evidence tăng, các tổ hợp đều HOLD do coverage 70%.

### 10.3. Phân tích chung nhiều giả định

Đôi khi cần một kịch bản:

~~~text
Weight: T 40% -> 30%, A 10% -> 20%
Threshold: 85.00 -> 85.50
Evidence floor: giữ nguyên
Timeliness floor: giữ nguyên
Data snapshot: giữ nguyên
~~~

Kết quả E1 score≈85,9206 vẫn đạt score threshold 85,50. Nếu đồng thời nâng floor timeliness lên 85 thì **REVIEW**, do T=80.

Phân tích thay đổi đồng thời nên có **scenario ID, người đề xuất, lý do và version**. Không diễn giải kết quả kết hợp thành “tác động riêng của threshold” khi weight cũng đã đổi.

### 10.4. Tạo các kịch bản *adversarial* có giới hạn

Để kiểm tra policy chống gaming, có thể thử:

- Dồn trọng số về chiều đang cao nhất **trong giới hạn được phép**.
- Nới ngưỡng score nhưng giữ tất cả critical gates.
- Tăng ngưỡng evidence và loại metric UNKNOWN khỏi tập được công bố.
- Chuyển rule PASS/FAIL của một CDE trọng yếu.
- Giảm sample size nhưng giữ nguyên tỷ lệ PASS.
- Áp policy mới cho snapshot lịch sử với nhãn **RESTATED**.

Những stress tests cần **ràng buộc rủi ro** và không được biến thành việc tự động tìm trọng số cho tỷ lệ PASS cao nhất.

## 11. Độ nhạy khi bản ghi và mẫu số thay đổi

### 11.1. Một đối tượng đổi từ FAIL sang PASS

Với metric `p/n`, giữ nguyên n và chuyển đúng một FAIL thành PASS:

\[
\Delta s=\frac{100}{n}\text{ điểm phần trăm}.
\]

Ví dụ Accuracy có 6/7:

- Hiện tại: 85,7143.
- Nếu O06 được **xác minh và sửa đúng amount** mà tập đối chiếu vẫn 7 IDs: 7/7 = 100.
- Accuracy tăng **14,2857 điểm**.
- Với Finance weight A=30%, score tăng cục bộ **≈4,2857 điểm**.
- Với Exploratory weight A=10%, score tăng cục bộ **≈1,4286 điểm**.

Nếu giữ nguyên mọi dimension khác, Finance score thành ≈**92,1667** và Exploratory score thành ≈**86,7778**. Finance **vẫn không đạt** nhiều hard gates khác.

Đây là kịch bản **giữ mẫu số cố định**; không phải phép tự sửa khi nguồn reference chưa xác minh.

### 11.2. Mẫu số thay đổi mà không có chất lượng mới

Nếu một người loại O10 khỏi expected manifest và tuyên bố chỉ cần 9 đơn:

- Completeness thành **9/9=100%** dù không nhận thêm bất kỳ bản ghi nào.
- Timeliness có thể đổi denominator từ 10 sang 9: **8/9≈88,89%** dù O09 vẫn muộn.
- Điểm tổng tăng, nhưng nguyên nhân là **population contract thay đổi**, không phải nguồn đã gửi đầy đủ hơn.

Chỉ được thay expected universe nếu có **source correction được chứng minh, version và audit**. Nếu trước đó O10 thật sự là expected, giảm mẫu số chỉ để đạt score là thao tác che lỗi.

### 11.3. Một cải tiến có thể tác động tới nhiều dimension

Nếu xử lý duplicate O03 bằng dedup có căn cứ:

- Số physical delivery ở lớp công bố có thể giảm; nhưng **raw không xóa**.
- Uniqueness theo logical keys có thể cải thiện từ 8/9 → 9/9.
- Accuracy O03 có thể trở thành một record đủ điều kiện so sánh.
- Validity và consistency nếu tính trên **published deliveries** có mẫu số mới.
- Timeliness first-delivery có thể giữ nguyên.
- Đối soát KPI sau dedup có thể phát hiện ảnh hưởng doanh thu.

Vì vậy không được cộng riêng “+11,11 điểm uniqueness” vào score cũ rồi mặc định mọi thứ khác như trước. Cần **recompute toàn bộ scorecard từ snapshot đầu ra có version và population contract nhất quán**.

### 11.4. Trạng thái UNKNOWN và evidence coverage

Một metric báo 100% vì 1/1 PASS nhưng có 99 bản chưa được đánh giá. Nếu thay 99 bản UNKNOWN thành có evidence:

- Điểm có thể giảm mạnh dù dữ liệu không xấu đi; hệ thống chỉ **biết nhiều hơn**.
- Coverage tăng từ 1% lên 100%.
- Số lượng FAIL được phát hiện không thể diễn giải là lỗi vừa xuất hiện đúng lúc chấm.

Phải theo dõi cả **rate và coverage**, phân biệt *newly detected* với *newly introduced*.

### 11.5. Mẫu nhỏ và sự bất định

Với Accuracy n=7, chỉ một quan sát khác có thể đổi score **14,29 điểm phần trăm**. Một chữ số thập phân dài như 85,7143 **không có nghĩa độ chính xác dự báo của chất lượng là 0,0001%**.

Khi cần suy luận cho population lớn từ mẫu, dùng khoảng tin cậy/uncertainty phù hợp (ví dụ Wilson cho tỷ lệ nhị thức trong điều kiện thích hợp), phân tầng mẫu và kiểm tra bias. Nếu dữ liệu là **toàn bộ expected universe**, tập n nhỏ vẫn làm decision theo ngưỡng “nhảy từng nấc”, nhưng không nhất thiết cần suy luận thống kê về population khác.

## 12. Mức độ ổn định của quyết định: vượt quá một điểm số

### 12.1. Stability margin

Với E0 và score threshold 85:

\[
M_{score}=85{,}349206\ldots-85
\approx+0{,}349206.
\]

Margin dương nhưng **rất nhỏ**. Chỉ cần thay đổi weight hoặc policy threshold trong một phạm vi hẹp đã có thể đảo quyết định. Nên đánh dấu **NEAR_THRESHOLD** theo guardrail hợp lý của sản phẩm dữ liệu, không mặc định label PASS là bền vững.

### 12.2. Decision flip rate trên tập kịch bản

Nếu chọn một danh sách kịch bản **được định nghĩa trước** và có cùng nguồn dữ liệu, có thể đo:

\[
\operatorname{FlipRate}=
\frac{\#\{\text{kịch bản có decision khác baseline}\}}
{\#\{\text{kịch bản đủ điều kiện trong tập thử}\}}.
\]

Với grid 3×5, baseline E0/BASE là `PASS_WITH_WARNINGS`. Trong ma trận:

- PASS_WITH_WARNINGS: **4** ô.
- REVIEW: **8** ô.
- HOLD_EVIDENCE: **3** ô.
- Khác baseline: **11/15 ≈73,33%**.

**Đây không phải xác suất quyết định sai 73,33%.** Tập kịch bản được chọn có chủ đích, không được rút từ một phân phối ngẫu nhiên có hiệu chỉnh. Nếu thêm nhiều scenario rất khắt khe, flip rate sẽ tăng mà dữ liệu không đổi.

### 12.3. Phân biệt flip nguyên nhân nào

Nên phân nhóm:

- **WEIGHT_SENSITIVITY:** weight thay đổi.
- **SCORE_THRESHOLD_SENSITIVITY:** floor score thay đổi.
- **DIMENSION_GATE_SENSITIVITY:** floor C/V/T thay đổi.
- **EVIDENCE_GATE_SENSITIVITY:** coverage yêu cầu thay đổi.
- **DATA_SENSITIVITY:** numerator/denominator, source evidence thay đổi.
- **CONTRACT_SENSITIVITY:** metric definition/population hoặc version thay đổi.

Đừng báo chung “11/15 flips” rồi kết luận tất cả do trọng số. Một số flip xảy ra vì tăng hard gate, **không thể khắc phục bằng tối ưu weighted score**.

### 12.4. Điểm và decision phải được báo đồng thời

Một kết quả sensitivity report tối thiểu:

~~~text
snapshot_id
source_manifest_id
rule_set_version
metric_definition_version
use_case
baseline_policy_version
weight_scenario_id
threshold_scenario_id
dimension_scores_and_denominators
evidence_coverage
weighted_score_raw
weighted_score_display
score_margin_raw
dimension_floor_margins
hard_gate_failures
decision
decision_changed_vs_baseline
reason_codes
~~~

Sử dụng **snapshot và rule cố định** cho policy what-if; tạo run/snapshot mới cho sensitivity do dữ liệu thay đổi. Không trộn cả hai mà vẫn gọi là so một biến.

## 13. PostgreSQL: dựng dữ liệu gốc và manifest để chạy sensitivity

Toàn bộ SQL dưới dùng **PostgreSQL** với `TEMP TABLE` trong cùng một session. Ví dụ đặt tên riêng `dq_sens_*` để tránh phụ thuộc bảng khác. Nó **không sửa raw theo kịch bản**; bước sensitivity chỉ thay weights và policy thresholds sau khi đã tính metric.

### 13.1. Expected universe và số tiền tham chiếu

~~~sql
CREATE TEMP TABLE dq_sens_expected (
    order_id TEXT PRIMARY KEY,
    reference_amount_vnd NUMERIC(18,0) NOT NULL,
    deadline_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_sens_expected
  (order_id, reference_amount_vnd, deadline_at)
VALUES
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

Trong production, `dq_sens_expected` phải bắt nguồn từ manifest/snapshot có nguồn, status FINAL và version rõ ràng. Nếu expected universe không có, không thể khẳng định Completeness hay Timeliness; **zero rows trong bảng không tự chứng minh expected=0**.

### 13.2. Raw deliveries

~~~sql
CREATE TEMP TABLE dq_sens_deliveries (
    delivery_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    amount_raw TEXT,
    order_status_raw TEXT,
    delivered_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_sens_deliveries VALUES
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

`delivery_id` là khóa vật lý, `order_id` là khóa nghiệp vụ. Giữ cả D03 và D04 để **phát hiện duplication**; không dùng `SELECT DISTINCT` để ngầm sửa lỗi.

### 13.3. Kiểm tra grain và row conservation

~~~sql
SELECT
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT order_id) AS received_business_ids,
    (
      SELECT COUNT(*) FROM dq_sens_expected
    ) AS expected_business_ids
FROM dq_sens_deliveries;

SELECT order_id, COUNT(*) AS copies
FROM dq_sens_deliveries
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kết quả: physical=**10**, distinct received=**9**, expected=**10**; query duplicate trả **O03, copies=2**.

Kiểm tra ngoài manifest:

~~~sql
SELECT d.delivery_id, d.order_id
FROM dq_sens_deliveries AS d
LEFT JOIN dq_sens_expected AS e
  ON e.order_id = d.order_id
WHERE e.order_id IS NULL;
~~~

Trên ví dụ không có hàng ngoài manifest. Nếu production có hàng ngoài manifest, cần phân loại theo source cutoff/late correction và referential integrity, không bỏ qua chúng để metric đẹp hơn.

## 14. PostgreSQL: tính sáu chiều trên một snapshot cố định

### 14.1. Parse amount an toàn và kiểm tra consistency

Hợp đồng amount của bài chấp nhận **1–12 chữ số ASCII**, số nguyên VND không âm; status chỉ thuộc SETTLED hoặc CANCELLED.

~~~sql
CREATE TEMP VIEW dq_sens_validated AS
WITH prepared AS (
    SELECT
        delivery_id,
        order_id,
        delivered_at,
        NULLIF(BTRIM(amount_raw), '') AS amount_text,
        UPPER(NULLIF(BTRIM(order_status_raw), ''))
            AS status_text
    FROM dq_sens_deliveries
),
typed AS (
    SELECT
        p.*,
        COALESCE(
            amount_text ~ '^[0-9]{1,12}$',
            FALSE
        ) AS amount_shape_ok
    FROM prepared AS p
),
parsed AS (
    SELECT
        t.*,
        CASE WHEN amount_shape_ok
          THEN amount_text::numeric(18,0)
        END AS amount_vnd
    FROM typed AS t
)
SELECT
    delivery_id, order_id, delivered_at,
    amount_text, amount_vnd, status_text,
    CASE
      WHEN amount_text IS NULL
        THEN 'MISSING_AMOUNT'
      WHEN NOT amount_shape_ok
        THEN 'INVALID_AMOUNT_FORMAT'
      WHEN status_text IS NULL
        THEN 'MISSING_STATUS'
      WHEN status_text NOT IN ('SETTLED','CANCELLED')
        THEN 'INVALID_STATUS'
      ELSE 'VALID'
    END AS validity_status,
    CASE
      WHEN amount_shape_ok
       AND status_text IN ('SETTLED','CANCELLED')
        THEN (
          (status_text='SETTLED' AND amount_vnd>0)
          OR
          (status_text='CANCELLED' AND amount_vnd=0)
        )
      ELSE NULL
    END AS consistency_pass
FROM parsed;
~~~

Ở đây amount `"oops"` được giữ dưới dạng raw; không cast rồi lỗi toàn batch. Với D05, `consistency_pass` là NULL nghĩa là **không đánh giá được**, không phải PASS. Với D06, `consistency_pass=FALSE`.

### 14.2. Một hàng cho mỗi expected business key

~~~sql
CREATE TEMP VIEW dq_sens_rollup AS
SELECT
    e.order_id,
    e.reference_amount_vnd,
    e.deadline_at,
    COUNT(d.delivery_id) AS delivery_count,
    MIN(d.delivered_at) AS first_arrival
FROM dq_sens_expected AS e
LEFT JOIN dq_sens_deliveries AS d
  ON d.order_id=e.order_id
GROUP BY
    e.order_id,
    e.reference_amount_vnd,
    e.deadline_at;
~~~

View phải có đúng **10 hàng**, kể cả O10 với `delivery_count=0`. Kiểm tra:

~~~sql
SELECT
    COUNT(*) AS expected_rows,
    COUNT(*) FILTER (
      WHERE delivery_count>0
    ) AS received_ids,
    COUNT(*) FILTER (
      WHERE delivery_count=1
    ) AS single_delivery_ids,
    COUNT(*) FILTER (
      WHERE delivery_count>1
    ) AS duplicate_id_groups
FROM dq_sens_rollup;
~~~

Kết quả: expected_rows=10, received_ids=9, single_delivery_ids=8, duplicate_id_groups=1.

### 14.3. View dimension metrics **không làm tròn khi tính**

~~~sql
CREATE TEMP VIEW dq_sens_metrics AS
WITH comparable AS (
    SELECT
        r.order_id,
        v.amount_vnd,
        r.reference_amount_vnd
    FROM dq_sens_rollup AS r
    JOIN dq_sens_validated AS v
      ON v.order_id=r.order_id
    WHERE r.delivery_count=1
      AND v.validity_status='VALID'
),
counts AS (
    SELECT 'COMPLETENESS'::text AS dimension,
           COUNT(*) FILTER (
             WHERE delivery_count>0
           )::numeric AS passed,
           COUNT(*)::numeric AS evaluated
    FROM dq_sens_rollup

    UNION ALL
    SELECT 'VALIDITY',
           COUNT(*) FILTER (
             WHERE validity_status='VALID'
           )::numeric,
           COUNT(*)::numeric
    FROM dq_sens_validated

    UNION ALL
    SELECT 'ACCURACY',
           COUNT(*) FILTER (
             WHERE amount_vnd=reference_amount_vnd
           )::numeric,
           COUNT(*)::numeric
    FROM comparable

    UNION ALL
    SELECT 'CONSISTENCY',
           COUNT(*) FILTER (
             WHERE consistency_pass IS TRUE
           )::numeric,
           COUNT(*) FILTER (
             WHERE consistency_pass IS NOT NULL
           )::numeric
    FROM dq_sens_validated

    UNION ALL
    SELECT 'UNIQUENESS',
           COUNT(*) FILTER (
             WHERE delivery_count=1
           )::numeric,
           COUNT(*) FILTER (
             WHERE delivery_count>0
           )::numeric
    FROM dq_sens_rollup

    UNION ALL
    SELECT 'TIMELINESS',
           COUNT(*) FILTER (
             WHERE first_arrival<=deadline_at
           )::numeric,
           COUNT(*)::numeric
    FROM dq_sens_rollup
)
SELECT
    dimension, passed, evaluated,
    CASE
      WHEN evaluated=0 THEN NULL
      ELSE 100::numeric*passed/evaluated
    END AS score_pct_raw
FROM counts;
~~~

**Lý do không làm tròn:** Accuracy 6/7 và Consistency/Uniqueness 8/9 là số thập phân lặp. View giữ đủ precision numeric cho việc nhân trọng số và so ngưỡng. Chỉ `ROUND` trong câu `SELECT` để trình bày.

~~~sql
SELECT
    dimension,
    passed,
    evaluated,
    ROUND(score_pct_raw,4) AS score_pct_display
FROM dq_sens_metrics
ORDER BY dimension;
~~~

Dự kiến:

~~~text
ACCURACY      6 / 7   85.7143
COMPLETENESS  9 / 10  90.0000
CONSISTENCY   8 / 9   88.8889
TIMELINESS    8 / 10  80.0000
UNIQUENESS    8 / 9   88.8889
VALIDITY      9 / 10  90.0000
~~~

### 14.4. Coverage phải được tính và lưu riêng

~~~sql
SELECT
    m.evaluated AS accuracy_compared_ids,
    e.expected_n,
    CASE WHEN e.expected_n=0 THEN NULL
      ELSE 100::numeric*m.evaluated/e.expected_n
    END AS accuracy_evidence_coverage_pct
FROM dq_sens_metrics AS m
CROSS JOIN (
    SELECT COUNT(*)::numeric AS expected_n
    FROM dq_sens_expected
) AS e
WHERE m.dimension='ACCURACY';
~~~

Kết quả: comparable=**7**, expected=**10**, coverage=**70%**. Nếu không có source of truth hoặc chưa có manifest final, cần trạng thái UNAVAILABLE/UNKNOWN riêng, không để SQL tính `0/0` rồi gán coverage 100.

## 15. PostgreSQL: khai báo trọng số kịch bản, không đụng raw

### 15.1. Tạo bảng weight scenarios

Đưa sáu dimension vào miền cho phép, ràng buộc `0≤weight≤1` và khóa theo kịch bản:

~~~sql
CREATE TEMP TABLE dq_sens_weights (
    use_case TEXT NOT NULL,
    weight_case TEXT NOT NULL,
    dimension TEXT NOT NULL CHECK (
      dimension IN (
        'COMPLETENESS','VALIDITY','ACCURACY',
        'CONSISTENCY','UNIQUENESS','TIMELINESS'
      )
    ),
    weight NUMERIC(8,5) NOT NULL CHECK (
      weight>=0 AND weight<=1
    ),
    PRIMARY KEY (use_case,weight_case,dimension)
);

-- Giám sát nội bộ, E0 (BASE).
INSERT INTO dq_sens_weights VALUES
 ('EXPLORATORY_MONITORING','E0_BASE','COMPLETENESS',0.20),
 ('EXPLORATORY_MONITORING','E0_BASE','VALIDITY',0.10),
 ('EXPLORATORY_MONITORING','E0_BASE','ACCURACY',0.10),
 ('EXPLORATORY_MONITORING','E0_BASE','CONSISTENCY',0.10),
 ('EXPLORATORY_MONITORING','E0_BASE','UNIQUENESS',0.10),
 ('EXPLORATORY_MONITORING','E0_BASE','TIMELINESS',0.40);

-- E1: chuyển 10 điểm phần trăm từ T sang A.
INSERT INTO dq_sens_weights VALUES
 ('EXPLORATORY_MONITORING','E1_T_TO_A','COMPLETENESS',0.20),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','VALIDITY',0.10),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','ACCURACY',0.20),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','CONSISTENCY',0.10),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','UNIQUENESS',0.10),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','TIMELINESS',0.30);

-- E2: chuyển 10 điểm phần trăm từ C sang T.
INSERT INTO dq_sens_weights VALUES
 ('EXPLORATORY_MONITORING','E2_C_TO_T','COMPLETENESS',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','VALIDITY',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','ACCURACY',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','CONSISTENCY',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','UNIQUENESS',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','TIMELINESS',0.50);

-- Finance: cùng dữ liệu, chính sách khác.
INSERT INTO dq_sens_weights VALUES
 ('FINANCE_SETTLEMENT','F_BASE','COMPLETENESS',0.20),
 ('FINANCE_SETTLEMENT','F_BASE','VALIDITY',0.15),
 ('FINANCE_SETTLEMENT','F_BASE','ACCURACY',0.30),
 ('FINANCE_SETTLEMENT','F_BASE','CONSISTENCY',0.15),
 ('FINANCE_SETTLEMENT','F_BASE','UNIQUENESS',0.15),
 ('FINANCE_SETTLEMENT','F_BASE','TIMELINESS',0.05);
~~~

Bộ kịch bản được xác định trước, không được chạy optimization tùy ý rồi chọn weight giúp vượt threshold nhiều nhất mà không có lý do nghiệp vụ.

### 15.2. Tính điểm và xác minh đầy đủ sáu chiều

~~~sql
CREATE TEMP VIEW dq_sens_weighted AS
WITH aggregated AS (
    SELECT
        w.use_case,
        w.weight_case,
        COUNT(*) AS provided_dimensions,
        COUNT(m.dimension) AS matched_dimensions,
        COUNT(*) FILTER (
          WHERE m.score_pct_raw IS NULL
        ) AS unknown_dimensions,
        SUM(w.weight) AS weight_sum,
        SUM(w.weight*m.score_pct_raw) AS weighted_raw
    FROM dq_sens_weights AS w
    LEFT JOIN dq_sens_metrics AS m
      ON m.dimension=w.dimension
    GROUP BY w.use_case,w.weight_case
)
SELECT
    use_case, weight_case,
    provided_dimensions, matched_dimensions,
    unknown_dimensions, weight_sum,
    CASE
      WHEN provided_dimensions<>6
        OR matched_dimensions<>6
        OR unknown_dimensions>0
        OR weight_sum<>1.0
        THEN NULL
      ELSE weighted_raw
    END AS weighted_score_raw,
    CASE
      WHEN provided_dimensions<>6
        OR matched_dimensions<>6
        OR unknown_dimensions>0
        OR weight_sum<>1.0
        THEN 'UNSCORABLE'
      ELSE 'SCORED'
    END AS score_status
FROM aggregated;
~~~

Không dùng `COALESCE(score_pct_raw,100)`; một dimension thiếu hay không thể đánh giá phải làm kịch bản **UNSCORABLE** nếu policy yêu cầu đủ sáu dimension. Kiểm tra trọng số **sau** khi nhóm theo kịch bản, không chỉ kiểm tra từng hàng.

### 15.3. Xem điểm mà không đưa số đã làm tròn vào gate

~~~sql
SELECT
    use_case, weight_case,
    weight_sum,
    score_status,
    ROUND(weighted_score_raw,6) AS score_6dp,
    ROUND(weighted_score_raw,2) AS score_display
FROM dq_sens_weighted
ORDER BY use_case,weight_case;
~~~

Kết quả:

~~~text
EXPLORATORY_MONITORING E0_BASE     85.349206 -> 85.35
EXPLORATORY_MONITORING E1_T_TO_A   85.920635 -> 85.92
EXPLORATORY_MONITORING E2_C_TO_T   84.349206 -> 84.35
FINANCE_SETTLEMENT     F_BASE      87.880952 -> 87.88
~~~

Hai cột display **chỉ để xem**. Những truy vấn quyết định bên dưới dùng `weighted_score_raw`.

### 15.4. Kiểm tra trực tiếp bẫy 85,35

~~~sql
SELECT
    weight_case,
    ROUND(weighted_score_raw,2) AS display_score,
    weighted_score_raw >= 85.35::numeric
        AS correct_raw_gate,
    ROUND(weighted_score_raw,2) >= 85.35::numeric
        AS unsafe_display_gate
FROM dq_sens_weighted
WHERE use_case='EXPLORATORY_MONITORING'
  AND weight_case='E0_BASE';
~~~

Kỳ vọng:

~~~text
E0_BASE | display_score=85.35
correct_raw_gate=FALSE
unsafe_display_gate=TRUE
~~~

Đây là **regression test quan trọng**: một thay đổi tưởng chừng nhỏ ở UI/formatting có thể làm quyết định khác đi.

## 16. PostgreSQL: ma trận ngưỡng × trọng số và hard gate

### 16.1. Khai báo threshold scenarios

~~~sql
CREATE TEMP TABLE dq_sens_thresholds (
    threshold_case TEXT PRIMARY KEY,
    min_weighted_score NUMERIC(10,4) NOT NULL,
    min_completeness NUMERIC(10,4) NOT NULL,
    min_validity NUMERIC(10,4) NOT NULL,
    min_timeliness NUMERIC(10,4) NOT NULL,
    min_accuracy_coverage NUMERIC(10,4) NOT NULL,
    CHECK (min_weighted_score BETWEEN 0 AND 100),
    CHECK (min_completeness BETWEEN 0 AND 100),
    CHECK (min_validity BETWEEN 0 AND 100),
    CHECK (min_timeliness BETWEEN 0 AND 100),
    CHECK (min_accuracy_coverage BETWEEN 0 AND 100)
);

INSERT INTO dq_sens_thresholds VALUES
 ('BASE',85.00,85,85,75,0),
 ('SCORE_85_35',85.35,85,85,75,0),
 ('SCORE_85_50',85.50,85,85,75,0),
 ('TIMELINESS_85',85.00,85,85,85,0),
 ('COVERAGE_80',85.00,85,85,75,80);
~~~

Bốn threshold cột có tên rõ, không dùng `threshold_1`, `threshold_2`; điều kiện **>=** là một phần định nghĩa. Chính sách minh họa cho một môi trường giám sát **không authoritative**.

### 16.2. Tính tất cả 15 tổ hợp

~~~sql
CREATE TEMP VIEW dq_sens_grid AS
WITH dimension_pivot AS (
    SELECT
      MAX(score_pct_raw) FILTER (
        WHERE dimension='COMPLETENESS'
      ) AS completeness,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='VALIDITY'
      ) AS validity,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='TIMELINESS'
      ) AS timeliness,
      MAX(evaluated) FILTER (
        WHERE dimension='ACCURACY'
      ) AS accuracy_compared
    FROM dq_sens_metrics
),
evidence AS (
    SELECT
        p.*,
        100::numeric*p.accuracy_compared
          / NULLIF(e.expected_n,0)
          AS accuracy_coverage
    FROM dimension_pivot AS p
    CROSS JOIN (
      SELECT COUNT(*)::numeric AS expected_n
      FROM dq_sens_expected
    ) AS e
)
SELECT
    w.use_case,
    w.weight_case,
    t.threshold_case,
    w.weighted_score_raw,
    t.min_weighted_score,
    w.weighted_score_raw-t.min_weighted_score
      AS score_margin_raw,
    p.completeness, p.validity,
    p.timeliness, p.accuracy_coverage,
    CASE
      WHEN w.score_status<>'SCORED'
        OR w.weighted_score_raw IS NULL
        OR p.completeness IS NULL
        OR p.validity IS NULL
        OR p.timeliness IS NULL
        OR p.accuracy_coverage IS NULL
        THEN 'UNSCORABLE'
      WHEN p.accuracy_coverage
           < t.min_accuracy_coverage
        THEN 'HOLD_EVIDENCE'
      WHEN w.weighted_score_raw
            >= t.min_weighted_score
       AND p.completeness>=t.min_completeness
       AND p.validity>=t.min_validity
       AND p.timeliness>=t.min_timeliness
        THEN 'PASS_WITH_WARNINGS'
      ELSE 'REVIEW'
    END AS decision
FROM dq_sens_weighted AS w
CROSS JOIN dq_sens_thresholds AS t
CROSS JOIN evidence AS p
WHERE w.use_case='EXPLORATORY_MONITORING';
~~~

### 16.3. Xem các kết quả

~~~sql
SELECT
    weight_case, threshold_case,
    ROUND(weighted_score_raw,2) AS score_display,
    ROUND(score_margin_raw,6) AS margin_6dp,
    decision
FROM dq_sens_grid
ORDER BY weight_case,threshold_case;
~~~

Các kết quả then chốt:

~~~text
E0_BASE / BASE            85.35  PASS_WITH_WARNINGS
E0_BASE / SCORE_85_35     85.35  REVIEW
E0_BASE / SCORE_85_50     85.35  REVIEW
E0_BASE / TIMELINESS_85   85.35  REVIEW
E0_BASE / COVERAGE_80     85.35  HOLD_EVIDENCE

E1_T_TO_A / BASE          85.92  PASS_WITH_WARNINGS
E1_T_TO_A / SCORE_85_35   85.92  PASS_WITH_WARNINGS
E1_T_TO_A / SCORE_85_50   85.92  PASS_WITH_WARNINGS
E1_T_TO_A / TIMELINESS_85 85.92  REVIEW
E1_T_TO_A / COVERAGE_80   85.92  HOLD_EVIDENCE

E2_C_TO_T / BASE          84.35  REVIEW
E2_C_TO_T / SCORE_85_35   84.35  REVIEW
E2_C_TO_T / SCORE_85_50   84.35  REVIEW
E2_C_TO_T / TIMELINESS_85 84.35  REVIEW
E2_C_TO_T / COVERAGE_80   84.35  HOLD_EVIDENCE
~~~

Điểm E0 hiển thị **85,35** cho cả BASE và SCORE_85_35, nhưng quyết định đúng khác nhau vì so **raw score**.

### 16.4. Đếm số lần đổi quyết định trên grid

~~~sql
WITH baseline AS (
    SELECT decision AS baseline_decision
    FROM dq_sens_grid
    WHERE weight_case='E0_BASE'
      AND threshold_case='BASE'
)
SELECT
    COUNT(*) AS scenarios,
    COUNT(*) FILTER (
      WHERE g.decision='PASS_WITH_WARNINGS'
    ) AS passed,
    COUNT(*) FILTER (
      WHERE g.decision='REVIEW'
    ) AS reviewed,
    COUNT(*) FILTER (
      WHERE g.decision='HOLD_EVIDENCE'
    ) AS evidence_hold,
    COUNT(*) FILTER (
      WHERE g.decision<>b.baseline_decision
    ) AS changed_vs_baseline
FROM dq_sens_grid AS g
CROSS JOIN baseline AS b;
~~~

Kỳ vọng: `scenarios=15`, `passed=4`, `reviewed=8`, `evidence_hold=3`, `changed_vs_baseline=11`.

**Không gọi 11/15 là xác suất lỗi.** Đây là tỷ lệ flip trên một **bộ stress tests do con người chọn**.

### 16.5. Finance: hard gates khắt khe vẫn BLOCKED

~~~sql
WITH p AS (
    SELECT
      MAX(score_pct_raw) FILTER (
        WHERE dimension='COMPLETENESS'
      ) AS completeness,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='ACCURACY'
      ) AS accuracy,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='UNIQUENESS'
      ) AS uniqueness,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='TIMELINESS'
      ) AS timeliness,
      MAX(evaluated) FILTER (
        WHERE dimension='ACCURACY'
      ) AS comparable
    FROM dq_sens_metrics
)
SELECT
    w.weight_case,
    ROUND(w.weighted_score_raw,2) AS score_display,
    CASE
      WHEN w.score_status<>'SCORED'
        OR p.comparable IS NULL
        THEN 'UNSCORABLE'
      WHEN w.weighted_score_raw>=95
       AND p.completeness>=99
       AND p.accuracy>=99
       AND p.uniqueness=100
       AND p.timeliness>=99
       AND 100::numeric*p.comparable /
           NULLIF(
             (SELECT COUNT(*) FROM dq_sens_expected),
             0
           ) >= 95
        THEN 'APPROVED'
      ELSE 'BLOCKED'
    END AS decision
FROM dq_sens_weighted AS w
CROSS JOIN p
WHERE w.use_case='FINANCE_SETTLEMENT'
  AND w.weight_case='F_BASE';
~~~

Kết quả: **87,88 / BLOCKED**. SQL học thuật này chỉ mô phỏng numeric gates; production còn cần **zero-unresolved-critical-error**, permission, sign-off và các quy tắc ngoại lệ riêng.

## 17. PostgreSQL: what-if do dữ liệu thay đổi và phản ví dụ

### 17.1. Mô phỏng **một FAIL thành PASS** khi giữ denominator

Nếu O06 được xác minh/sửa đúng amount và **mọi metric khác không đổi**, Accuracy từ `6/7` thành `7/7`. Dùng tính toán **không sửa raw**:

~~~sql
SELECT
    w.use_case,
    w.weight_case,
    ROUND(w.weighted_score_raw,4)
      AS original_score,
    ROUND(
      w.weighted_score_raw
        + a.weight*(100-ac.score_pct_raw),
      4
    ) AS hypothetical_score
FROM dq_sens_weighted AS w
JOIN dq_sens_weights AS a
  ON a.use_case=w.use_case
 AND a.weight_case=w.weight_case
 AND a.dimension='ACCURACY'
CROSS JOIN dq_sens_metrics AS ac
WHERE ac.dimension='ACCURACY'
  AND (
    (w.use_case='FINANCE_SETTLEMENT'
     AND w.weight_case='F_BASE')
    OR
    (w.use_case='EXPLORATORY_MONITORING'
     AND w.weight_case='E0_BASE')
  )
ORDER BY w.use_case;
~~~

Dự kiến:

~~~text
EXPLORATORY_MONITORING E0_BASE
    85.3492 -> 86.7778

FINANCE_SETTLEMENT F_BASE
    87.8810 -> 92.1667
~~~

**Đây chỉ là cận thay đổi cục bộ có điều kiện**, không phải dự đoán tất cả dimension sau khi chạy correction. Finance vẫn có các gate chưa đạt (completeness, uniqueness, timeliness, accuracy coverage…).

### 17.2. Mô phỏng “cải thiện” nhờ giảm expected denominator là nguy hiểm

Nếu xóa O10 khỏi expected manifest, completeness trở thành 9/9 và timeliness thành 8/9. Một bảng điểm có thể tăng mà **không có delivery mới**.

Kịch bản này là **population-change**, không phải `FIXED_POLICY_DATA_CORRECTION`. Phải báo riêng:

~~~text
scenario_type: CONTRACT_POPULATION_CHANGE
changed_field: expected_order_universe
previous_expected_count: 10
new_expected_count: 9
approval: REQUIRED
historical_comparability: BROKEN_WITHOUT_RESTATEMENT
~~~

Đừng tự đưa kịch bản này vào cùng bảng “phần trăm cải thiện sau sửa lỗi” khi chưa có xác minh từ source owner.

### 17.3. Invariants khi replay what-if

- **Data-only:** giữ weights/gates/rule version cố định; thay snapshot có correction và chạy **lại cả sáu dimension**.
- **Policy-only:** giữ data/manifest/reference/cutoff và dimension metrics cố định; chỉ thay weight/threshold.
- **Both changed:** gắn nhãn kịch bản tổng hợp; không phân bổ nguyên nhân mà không có thí nghiệm kiểm soát.
- **Invalid/UNKNOWN evidence:** không tạo điểm giả để mô phỏng “pass”.
- **Critical error:** vẫn HOLD/BLOCK nếu gate quy định, kể cả weighted score tăng.

## 18. Java 17: tính score và kiểm thử ngưỡng sát biên

Ví dụ Java 17 sử dụng **sáu cặp PASS/evaluated đã được kiểm chứng** từ SQL, không lặp việc parse 10 deliveries. Cách chia trách nhiệm này giúp kiểm thử lớp **policy sensitivity** riêng, tránh nhầm nó với kiểm thử dữ liệu thô.

Dùng `BigDecimal` cho trọng số và ngưỡng để giữ độ chính xác thập phân khi xử lý `85,349206…` so với `85,35`. Giá trị tỷ lệ 6/7, 8/9 được tính với `MathContext.DECIMAL128`; chỉ làm tròn khi xuất báo cáo.

### 18.1. Chương trình hoàn chỉnh

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class QualityScoreSensitivity {
    private static final MathContext MC =
        MathContext.DECIMAL128;
    private static final BigDecimal ONE =
        BigDecimal.ONE;
    private static final BigDecimal HUNDRED =
        new BigDecimal("100");

    enum Dimension {
        COMPLETENESS, VALIDITY, ACCURACY,
        CONSISTENCY, UNIQUENESS, TIMELINESS
    }

    record Metric(long passed, long evaluated) {
        Metric {
            if (passed < 0 || evaluated < 0
                || passed > evaluated) {
                throw new IllegalArgumentException(
                    "Invalid PASS/evaluated counts");
            }
        }

        BigDecimal score() {
            if (evaluated == 0) return null;
            return HUNDRED.multiply(
                BigDecimal.valueOf(passed)
            ).divide(BigDecimal.valueOf(evaluated), MC);
        }
    }

    record WeightScenario(
        String useCase,
        String name,
        Map<Dimension, BigDecimal> weights
    ) {}

    record ThresholdScenario(
        String name,
        BigDecimal scoreFloor,
        BigDecimal completenessFloor,
        BigDecimal validityFloor,
        BigDecimal timelinessFloor,
        BigDecimal accuracyCoverageFloor
    ) {}

    private static BigDecimal bd(String decimal) {
        return new BigDecimal(decimal);
    }

    static EnumMap<Dimension, Metric> sampleMetrics() {
        EnumMap<Dimension, Metric> m =
            new EnumMap<>(Dimension.class);
        m.put(Dimension.COMPLETENESS,
            new Metric(9,10));
        m.put(Dimension.VALIDITY,
            new Metric(9,10));
        m.put(Dimension.ACCURACY,
            new Metric(6,7));
        m.put(Dimension.CONSISTENCY,
            new Metric(8,9));
        m.put(Dimension.UNIQUENESS,
            new Metric(8,9));
        m.put(Dimension.TIMELINESS,
            new Metric(8,10));
        return m;
    }

    static WeightScenario weightCase(
        String useCase,
        String name,
        String c, String v, String a,
        String k, String u, String t
    ) {
        EnumMap<Dimension, BigDecimal> w =
            new EnumMap<>(Dimension.class);
        w.put(Dimension.COMPLETENESS, bd(c));
        w.put(Dimension.VALIDITY, bd(v));
        w.put(Dimension.ACCURACY, bd(a));
        w.put(Dimension.CONSISTENCY, bd(k));
        w.put(Dimension.UNIQUENESS, bd(u));
        w.put(Dimension.TIMELINESS, bd(t));
        return new WeightScenario(useCase, name, w);
    }

    static ThresholdScenario threshold(
        String name,
        String score, String c, String v,
        String t, String coverage
    ) {
        return new ThresholdScenario(
            name, bd(score), bd(c), bd(v),
            bd(t), bd(coverage)
        );
    }

    static BigDecimal calculate(
        Map<Dimension, Metric> metrics,
        Map<Dimension, BigDecimal> weights
    ) {
        if (!metrics.keySet().equals(
                EnumSet.allOf(Dimension.class))
            || !weights.keySet().equals(
                EnumSet.allOf(Dimension.class))) {
            return null;
        }

        BigDecimal weightSum = BigDecimal.ZERO;
        BigDecimal result = BigDecimal.ZERO;
        for (Dimension d : Dimension.values()) {
            BigDecimal weight = weights.get(d);
            Metric metric = metrics.get(d);
            if (weight == null || metric == null
                || weight.signum() < 0
                || weight.compareTo(ONE) > 0) {
                return null;
            }
            BigDecimal value = metric.score();
            if (value == null) {
                return null;
            }
            weightSum = weightSum.add(weight);
            result = result.add(
                weight.multiply(value, MC), MC
            );
        }

        if (weightSum.compareTo(ONE) != 0) {
            return null;
        }
        return result;
    }

    static String decision(
        BigDecimal rawScore,
        Map<Dimension, Metric> metrics,
        BigDecimal evidenceCoverage,
        ThresholdScenario t
    ) {
        if (rawScore == null
            || evidenceCoverage == null
            || metrics.size() != Dimension.values().length) {
            return "UNSCORABLE";
        }

        Metric cMetric = metrics.get(Dimension.COMPLETENESS);
        Metric vMetric = metrics.get(Dimension.VALIDITY);
        Metric tMetric = metrics.get(Dimension.TIMELINESS);
        if (cMetric == null || vMetric == null
            || tMetric == null) {
            return "UNSCORABLE";
        }

        BigDecimal c = cMetric.score();
        BigDecimal v = vMetric.score();
        BigDecimal time = tMetric.score();
        if (c == null || v == null || time == null) {
            return "UNSCORABLE";
        }

        // Evidence gate is evaluated independently.
        if (evidenceCoverage.compareTo(
                t.accuracyCoverageFloor()) < 0) {
            return "HOLD_EVIDENCE";
        }

        boolean pass =
            rawScore.compareTo(t.scoreFloor()) >= 0
            && c.compareTo(t.completenessFloor()) >= 0
            && v.compareTo(t.validityFloor()) >= 0
            && time.compareTo(t.timelinessFloor()) >= 0;
        return pass ? "PASS_WITH_WARNINGS" : "REVIEW";
    }

    static String display(BigDecimal rawScore) {
        if (rawScore == null) return "UNSCORABLE";
        return rawScore.setScale(
            2, RoundingMode.HALF_UP
        ).toPlainString();
    }

    public static void main(String[] args) {
        Map<Dimension, Metric> metrics = sampleMetrics();

        List<WeightScenario> exploratory = List.of(
            weightCase(
                "EXPLORATORY_MONITORING", "E0_BASE",
                ".20",".10",".10",".10",".10",".40"
            ),
            weightCase(
                "EXPLORATORY_MONITORING", "E1_T_TO_A",
                ".20",".10",".20",".10",".10",".30"
            ),
            weightCase(
                "EXPLORATORY_MONITORING", "E2_C_TO_T",
                ".10",".10",".10",".10",".10",".50"
            )
        );

        WeightScenario finance = weightCase(
            "FINANCE_SETTLEMENT", "F_BASE",
            ".20",".15",".30",".15",".15",".05"
        );

        List<ThresholdScenario> thresholds = List.of(
            threshold("BASE", "85","85","85","75","0"),
            threshold("SCORE_85_35",
                "85.35","85","85","75","0"),
            threshold("SCORE_85_50",
                "85.50","85","85","75","0"),
            threshold("TIMELINESS_85",
                "85","85","85","85","0"),
            threshold("COVERAGE_80",
                "85","85","85","75","80")
        );

        // Seven of ten expected orders have comparable evidence.
        BigDecimal coverage = bd("70");

        BigDecimal baseline = calculate(
            metrics, exploratory.get(0).weights());
        System.out.printf(
            Locale.ROOT,
            "baseline_raw=%s baseline_display=%s%n",
            baseline.toPlainString(),
            display(baseline)
        );
        System.out.println(
            "raw_gate_85_35="
            + (baseline.compareTo(bd("85.35")) >= 0)
        );
        System.out.println(
            "UNSAFE_display_gate_85_35="
            + (bd(display(baseline))
                .compareTo(bd("85.35")) >= 0)
        );

        int total = 0;
        int pass = 0;
        int review = 0;
        int hold = 0;
        for (WeightScenario w : exploratory) {
            BigDecimal score = calculate(
                metrics, w.weights()
            );
            for (ThresholdScenario t : thresholds) {
                String result = decision(
                    score, metrics, coverage, t
                );
                total++;
                switch (result) {
                    case "PASS_WITH_WARNINGS" -> pass++;
                    case "REVIEW" -> review++;
                    case "HOLD_EVIDENCE" -> hold++;
                    default -> throw new IllegalStateException(
                        "Unexpected: " + result);
                }

                BigDecimal margin = score.subtract(
                    t.scoreFloor(), MC
                );
                System.out.printf(
                    Locale.ROOT,
                    "%s / %s score=%s margin=%s => %s%n",
                    w.name(), t.name(), display(score),
                    margin.toPlainString(), result
                );
            }
        }

        System.out.printf(
            Locale.ROOT,
            "grid total=%d pass=%d review=%d hold=%d%n",
            total, pass, review, hold
        );

        BigDecimal financeScore = calculate(
            metrics, finance.weights()
        );
        System.out.println(
            "finance_score=" + display(financeScore)
            + " finance_decision=BLOCKED"
        );

        // Only for an isolated fixed-denominator what-if:
        BigDecimal previousAccuracy =
            metrics.get(Dimension.ACCURACY).score();
        BigDecimal afterAccuracy = HUNDRED;
        BigDecimal deltaAccuracy =
            afterAccuracy.subtract(previousAccuracy, MC);

        for (WeightScenario policy : List.of(
                exploratory.get(0), finance)) {
            BigDecimal old = calculate(
                metrics, policy.weights());
            BigDecimal added = policy.weights()
                .get(Dimension.ACCURACY)
                .multiply(deltaAccuracy, MC);
            BigDecimal hypothetical = old.add(added, MC);
            System.out.printf(
                Locale.ROOT,
                "%s hypothetical_accuracy_fix=%s%n",
                policy.useCase(),
                display(hypothetical)
            );
        }
    }
}
~~~

### 18.2. Kết quả chính

~~~text
baseline_raw=85.349206349206349...
baseline_display=85.35
raw_gate_85_35=false
UNSAFE_display_gate_85_35=true

E0_BASE / BASE ... => PASS_WITH_WARNINGS
E0_BASE / SCORE_85_35 ... => REVIEW
E1_T_TO_A / SCORE_85_50 ... => PASS_WITH_WARNINGS
E2_C_TO_T / BASE ... => REVIEW
E0_BASE / COVERAGE_80 ... => HOLD_EVIDENCE
...

grid total=15 pass=4 review=8 hold=3
finance_score=87.88 finance_decision=BLOCKED
EXPLORATORY_MONITORING hypothetical_accuracy_fix=86.78
FINANCE_SETTLEMENT hypothetical_accuracy_fix=92.17
~~~

Giá trị `baseline_raw` có thể được in với nhiều chữ số do `DECIMAL128`; khác biệt vài chữ số cuối không làm đổi kết luận. Chương trình **in quyết định Finance bằng nhãn minh họa cố định** vì Finance hard gates đã được kiểm tra bằng SQL phần 16.5; nếu tích hợp vào ứng dụng thực, phải hiện thực toàn bộ gate Finance thay vì dựa vào nhãn được in sẵn.

### 18.3. Vì sao `BigDecimal` phù hợp?

Điểm Accuracy 6/7 có biểu diễn thập phân vô hạn tuần hoàn. Khi nhân trọng số và so ngưỡng 85,35, chúng ta cần phép toán decimal có **precision cố định và đủ lớn**, không sử dụng giá trị đã làm tròn để render UI.

`BigDecimal.compareTo` quyết định đúng theo giá trị đang lưu. Nhưng nó không tự đảm bảo **định nghĩa numerator/denominator** đúng; nếu metric input bị tính sai hoặc missing evidence bị gán PASS, phép toán decimal vẫn cho câu trả lời toán học chính xác trên dữ liệu sai.

### 18.4. Những điểm cần kiểm soát khi đưa code vào production

- Java nhận **sáu metric aggregates đã đối soát**; nó chưa kiểm chứng raw delivery và manifest.
- Chưa có policy registry/approval/effective time, identity/authorization, source/reference version và ghi audit.
- Các ngưỡng demo không được sao chép sang use case có yêu cầu pháp lý/tài chính.
- Chưa triển khai sampling uncertainty, interval/coverage riêng theo segment hoặc test drift policy.
- `MathContext.DECIMAL128` là mức precision minh họa; production nên quy định scale/rounding và regression tests sát biên.
- Điểm tổng không được dùng thay các critical hard gates.
- Giữ kịch bản sensitivity riêng với bản policy được **duyệt cho production**; không dùng kết quả E1/E2 tự thay bảng trọng số chính thức.

## 19. Thời gian, version và khả năng so sánh lịch sử

### 19.1. Một score luôn gắn với một phiên bản phương pháp

Để hai kết quả có thể so, cần ít nhất:

~~~text
data_product
business_period
source_manifest_snapshot_id
data_snapshot_id
reference_snapshot_id
evaluation_cutoff
metric_definition_version
rule_set_version
weight_policy_version
threshold_policy_version
use_case
score_raw
score_display
dimension_scores_and_denominators
coverage
hard_gate_results
final_decision
simulation_scenario_id (if what-if)
~~~

Cùng snapshot và cùng toàn bộ policy version, đánh giá lại phải cho **cùng kết quả**. Mất các version làm báo cáo drift của điểm trở nên khó diễn giải.

### 19.2. Policy thay đổi khác dữ liệu thay đổi

Giả sử tháng trước score=85,35 theo policy A; tháng sau score=85,92 theo policy B. Không thể kết luận chất lượng tăng 0,57 điểm nếu cả dữ liệu và trọng số đã thay đổi.

Nên trình bày **hai góc nhìn**:

- **As-published:** score theo chính sách thực sự có hiệu lực tại thời điểm công bố.
- **Restated-on-common-policy:** chạy lại các snapshot lịch sử bằng **một chính sách thống nhất có version**, có nhãn “restated”.

Nếu nguồn bằng chứng đã được sửa đến muộn, còn cần **as-was-known data snapshot** và snapshot đã hiệu chỉnh. Đừng ghi đè lịch sử để làm trend trơn hơn.

### 19.3. Cẩn trọng với hồi tố

Một bản ghi O10 có thể đến sau cutoff 11:00:

- Trạng thái lúc 11:00: Completeness 9/10, Timeliness 8/10.
- Trạng thái sau late arrival: Completeness có thể trở thành 10/10 nếu policy cho phép restatement; Timeliness vẫn không được biến thành đúng hạn.

Không tính lại score lịch sử mà bỏ qua loại correction, hệ quả deadline và lý do cập nhật. **Đến đủ** và **đến đúng hạn** là hai đặc tính khác nhau.

### 19.4. Không được lựa chọn thời gian chỉ để tối ưu score

Nếu kéo evaluation cutoff từ 11:00 sang 12:00, sẽ có thêm late arrivals và có thể tăng completeness, nhưng có thể không cải thiện timely delivery. Cutoff phải theo **SLO được duyệt**, không được đổi từng kỳ tùy khi nào điểm đẹp nhất.

## 20. Dashboard, báo cáo sensitivity và guardrails

### 20.1. Thành phần dashboard khuyến nghị

| Thành phần | Nội dung | Vì sao cần |
|---|---|---|
| Snapshot header | Data product, source, period, cutoffs, FINAL/PENDING | Cố định phạm vi đánh giá |
| Six dimension rows | PASS/evaluated, score, coverage, trend | Không che chiều yếu |
| Weighted score | Raw + display, use case/weight version | Phân biệt đánh giá và hiển thị |
| Score margin | `S-τ_S` chưa làm tròn | Biết đang sát ngưỡng |
| Gate results | PASS/FAIL/UNKNOWN + reason | Không đổi gate bằng average |
| Scenario matrix | Weight case × threshold case | Thấy flip và tương tác |
| Decision flip list | Những trường hợp đổi từ baseline | Ưu tiên điều tra policy |
| Evidence panel | Manifest, comparable IDs, rule failures | Không cho UNKNOWN thành PASS |
| Worst-case bounded | Kịch bản trọng số hợp lệ gây điểm thấp nhất | Đánh giá robustness, không tối ưu để bypass |
| Exception queue | Owner, severity, age, source records | Chuyển phân tích thành hành động |

### 20.2. SLI và SLO cho **chính bảng điểm**

Ngoài các chiều DATA_QUALITY, hệ thống chấm điểm cũng cần chất lượng vận hành:

- **Coverage of score computation:** tỷ lệ dataset-window có đủ sáu dimension metrics và source evidence.
- **Policy version completeness:** tỷ lệ score có đầy đủ rule/weight/threshold version.
- **Deterministic replay rate:** tỷ lệ chạy lại cùng snapshot/version cho cùng kết quả.
- **Boundary test coverage:** số/ngưỡng sát biên đã có golden test.
- **Hard-gate bypass count:** số lần một pipeline publish dù gate FAIL (mục tiêu có thể là 0).
- **Unscorable count and age:** số cohort chưa thể chấm vì thiếu manifest/reference.
- **Scenario approval audit rate:** tỷ lệ thay đổi weight/threshold có owner phê duyệt.
- **Time-to-triage p95:** độ trễ điều tra ngoại lệ policy/data.
- **Correction propagation lag:** thời gian từ correction có chứng cứ đến dashboard/consumer.

Các mục tiêu định lượng phải tùy rủi ro, nguồn, volume và thỏa thuận dịch vụ; không mặc định “score thấp hơn 90 luôn lỗi”.

### 20.3. Không dùng nhãn màu thay thông tin

Nếu dashboard hiển thị “85,35 — đạt” nhưng thực tế ngưỡng 85,35 fail, phải sửa **logic sử dụng raw score** và hiện rõ margin. Một nhãn màu đơn lẻ không đủ giải thích kết quả.

Đối với dữ liệu quyết toán, có thể hiển thị **BLOCKED: unresolved critical amount mismatch**, ngay cả khi weighted score tốt. Không đặt một hộp tóm tắt “điểm tổng đẹp” khiến người xem bỏ qua gate.

### 20.4. Độ bền policy theo cohort

Một policy có thể đạt trên tổng nhưng thất bại ở một nguồn chiếm ít volume:

- Toàn dataset score=95.
- Một tenant với 200 đơn có accuracy=70.
- Weighted average tổng không làm lỗi tenant mất đi.

Nên làm sensitivity theo **source, tenant, country, day/shift, CDE, pipeline version** và gate riêng cho phân đoạn trọng yếu. Không tạo metric label với ID nhạy cảm hoặc cardinality cực cao; lưu chi tiết trong bảng exceptions có phân quyền.

## 21. Governance: thay đổi policy có kiểm soát

### 21.1. Quy trình phê duyệt trọng số/ngưỡng

1. **Xác định quyết định nghiệp vụ**: use case dùng score để cảnh báo, trì hoãn công bố hay chặn giao dịch?
2. **Xác định CDE**: field nào bắt buộc có evidence, field nào có tác động pháp lý/tài chính?
3. **Kiểm tra dữ liệu lịch sử**: score, coverage, incidents đã xác minh và false alerts.
4. **Đề xuất thay đổi**: trọng số/ngưỡng/gate cụ thể, trước và sau, không sửa lén metric definition.
5. **Định nghĩa scenario set**: có các ca biên và bất lợi, không chỉ các ca dự kiến đạt.
6. **Chạy sensitivity**: ảnh hưởng đến điểm, decision flips, từng cohort và critical exceptions.
7. **Kiểm tra hậu quả**: có dataset sai trọng yếu được PASS sau đổi policy không?
8. **Phê duyệt**: data owner, risk/compliance (nếu cần), consumer owner và kỹ thuật.
9. **Đóng version**: effective time, rollback, audit và kết quả backtest.
10. **Triển khai canary/shadow**: song song chính sách cũ/mới trước khi đổi gate thật.
11. **Theo dõi sau phát hành**: alerts, publish holds, false positives và bad-data incidents.
12. **Khôi phục**: rollback policy nếu phát hiện bypass hoặc regression.

### 21.2. Score phải được kiểm soát như một mô hình quyết định

Một công thức đơn giản vẫn là **hệ thống quyết định có thể gây hậu quả**. Nó cần:

- Input contract và quyền dùng dữ liệu.
- Phiên bản và giải thích kết quả.
- Người chịu trách nhiệm từng gate.
- Quy tắc khi không có evidence.
- Phê duyệt thay đổi và lịch sử.
- Chỉ số đo drift của scorecard.
- Khả năng tái lập quyết định đã công bố.
- Đánh giá tác động theo nhóm nguồn/dữ liệu trọng yếu.

Điểm score không được vượt qua permission/consent/governance. Một dataset có tỷ lệ chất lượng 100% vẫn có thể **không được phép sử dụng** cho mục đích nhất định.

### 21.3. Tối ưu trọng số không thay sửa lỗi upstream

Nếu Finance BLOCKED vì O06 mismatch, O03 duplicate và O10 missing, các biện pháp phù hợp là:

- Đối soát amount O06 từ nguồn có thẩm quyền, sửa có audit.
- Xử lý replay/dedup O03 theo đúng grain, giữ raw.
- Điều tra O10 mất hoặc đến muộn và khắc phục ingestion.
- Kiểm tra D05 parser và D06 status semantics.
- Tính lại sáu chiều và hard gates trên snapshot corrected.

Không giảm weight accuracy hay tăng score threshold có chọn lọc để bỏ qua các vấn đề này.

## 22. Các bẫy về sensitivity và cách phòng tránh

| Sai lầm | Hậu quả | Phương án đúng |
|---|---|---|
| Đổi weight nhưng không giữ tổng=1 | Score mất thang 0–100 | Validate simplex và weight bounds |
| Tăng weight i mà không giảm weight khác | Tưởng là perturb hợp lệ | Chuyển trọng số có ràng buộc |
| Nhầm 10pp với 10% tương đối | Tính tác động khác hẳn | Ghi đơn vị và giá trị trước/sau |
| So điểm đã `ROUND(...,2)` với threshold | Đảo kết quả ở 85,35 | So score raw, round khi hiển thị |
| Không nêu `>=` hay `>` | Ca bằng ngưỡng bị hiểu sai | Rule contract có toán tử |
| Tăng threshold để thấy nhiều FAIL rồi coi dữ liệu xấu đi | Nhầm policy với data change | So trên cùng data, nêu scenario |
| Giảm threshold để cho nhiều PASS | Che incident có thật | Owner approval và hard gates |
| Gán `UNKNOWN=100` | Điểm tăng giả khi mất evidence | UNSCORABLE và coverage |
| Gán `UNKNOWN=0` không có rule | Phạt sai hoặc trộn lỗi pipeline | Trạng thái riêng và SLO evidence |
| Tính accuracy trên vài bản dễ đối chiếu | Survivorship bias | Pass rate đi kèm comparable/expected |
| Bỏ O10 khỏi expected để tăng completeness | Mẫu số bị thao túng | Manifest version và proof |
| Sửa duplicate rồi chỉ cập nhật uniqueness | Bỏ thay đổi những metric khác | Recompute từ corrected snapshot |
| Lấy điểm use case khác để so trực tiếp | Weights khác nghĩa | So trong cùng policy, hoặc restated |
| Bỏ hard gate vì weighted score đã cao | Bypass critical issue | Gate độc lập với average |
| Trộn threshold và weight effects | Không biết lý do flip | OAT và joint scenario IDs |
| Gọi flip rate trên grid là xác suất sai | Không có sampling model | Ghi kịch bản là stress test |
| Sample n=7 nhưng trình bày bốn chữ số như độ tin cậy | Độ phân giải và uncertainty bị hiểu sai | Count, intervals khi phù hợp |
| Chạy retrospective với reference tương lai rồi gọi realtime | Leakage | Cutoff và as-was-known |
| Không version hóa mapping/rule | Trend không tái lập | Chính sách, metric, data snapshot |
| Không phân tầng nguồn/tenant | Nhóm nhỏ bị che | Segment gates và cohort monitoring |
| Đánh giá chỉ trên accepted records | Invalid/duplicate biến mất khỏi mẫu số | Raw + manifest + exception views |
| Dùng điểm 85,35 làm chứng từ chính xác | Sai phạm vi score | Evidence, rule output và audit |
| Tự biến score threshold thành legal permission | Sai governance | Permission gate riêng |

## 23. Bài tập thực hành có lời giải

### Bài tập A — Tính lại điểm cơ sở

Sáu dimension scores là C=90, V=90, A=600/7, K=800/9, U=800/9, T=80. Trọng số Exploratory theo thứ tự là 0,20; 0,10; 0,10; 0,10; 0,10; 0,40.

**Câu hỏi:** tính weighted score **trước khi làm tròn** và score hiển thị hai chữ số.

**Lời giải:** 

\[
S=0{,}2(90)+0{,}1(90)+0{,}1(600/7)
+0{,}1(800/9)+0{,}1(800/9)+0{,}4(80)
\approx\mathbf{85{,}349206349}.
\]

Hiển thị hai chữ số là **85,35**. Các phép so policy phải dùng giá trị **85,349206…**.

### Bài tập B — Chuyển trọng số có ràng buộc

Từ Exploratory E0, chuyển 10 điểm phần trăm trọng số T sang A.

**Yêu cầu:** tính `ΔS` và score mới; kiểm tra weight sum.

**Lời giải:** Trọng số T 0,40→0,30, A 0,10→0,20, tổng vẫn 1. Score thay \(\Delta S=0,1(85,7142857-80)\approx+0,571429\). Điểm mới **≈85,920635**. Không có bản ghi nào được sửa.

### Bài tập C — Chuyển trọng số làm mất PASS

Chuyển 10 điểm phần trăm từ C sang T, giữ ngưỡng score≥85.

**Lời giải:** \(\Delta S=0,1(80-90)=-1\). Score mới **≈84,349206**, vì vậy **REVIEW** theo threshold; các floor C/V/T cơ sở vẫn đạt. Đây là thay đổi policy, không phải chứng cứ chất lượng kém đi.

### Bài tập D — Bẫy làm tròn tại 85,35

Điểm raw E0 là 85,349206…, hiển thị 85,35. Ngưỡng được nâng thành **85,35**, toán tử `>=`.

**Lời giải:** Điểm raw **nhỏ hơn 85,35** nên **FAIL/REVIEW**. So trên số hiển thị đã làm tròn sẽ đưa ra **PASS sai**. Golden test phải dùng raw numeric/BigDecimal.

### Bài tập E — Gate timeliness độc lập

E1 có weighted score≈85,920635, nhưng T=80%. Một policy đặt score≥85,50 và timeliness floor≥85%.

**Lời giải:** Score gate **PASS**, timeliness floor **FAIL**, decision tổng vẫn **REVIEW**. Không thể tăng weight Accuracy để bù việc T không đạt floor.

### Bài tập F — Coverage cản việc công bố

E1 vẫn có AccuracyEvidenceCoverage=7/10=70%. Một policy yêu cầu coverage≥80%.

**Lời giải:** **HOLD_EVIDENCE** dù score≈85,92 và các floor khác đạt. Cần bổ sung evidence/manifest/đối soát đúng nguồn; không giảm expected denominator.

### Bài tập G — Ảnh hưởng khi sửa một FAIL accuracy

Accuracy từ 6/7 thành 7/7, giữ mọi dimension khác cố định. Trọng số A của Finance 0,30, Exploratory 0,10.

**Lời giải:** Accuracy tăng **14,285714 điểm**. Finance score tăng **4,285714** thành khoảng **92,166667**; Exploratory score tăng **1,428571** thành khoảng **86,777778**. Đây chỉ là tính cục bộ; sau sửa dữ liệu thật cần recompute toàn bộ metric và hard gates.

### Bài tập H — Thay mẫu số nhưng không nhận thêm bản ghi

Có 9/10 expected IDs. Một kỹ sư tự bỏ O10 khỏi manifest vì “không có dữ liệu về nó”.

**Lời giải:** Completeness giả thành **9/9=100%**, nhưng đó là thay population contract, không phải cải thiện dữ liệu. Phải có chứng cứ từ owner nếu điều chỉnh manifest; báo riêng policy/data version, không ghi thành correction âm thầm.

### Bài tập I — Đếm flip trong ma trận

Tạo ba weight scenarios và năm threshold scenarios như mục 10; E0/BASE là PASS_WITH_WARNINGS.

**Lời giải:** Có **15** tổ hợp, **4 PASS_WITH_WARNINGS**, **8 REVIEW**, **3 HOLD_EVIDENCE**. Khác baseline là **11/15≈73,33%**. Không diễn giải đây là xác suất quyết định sai; danh sách scenario được lựa chọn chủ động.

### Bài tập J — Metric không có denominator

Không có reference đủ điều kiện nên Accuracy có evaluated=0. Các chiều khác vẫn đủ điểm.

**Lời giải:** `Accuracy=UNKNOWN/NO_EVALUABLE_DATA`, weighted score **UNSCORABLE** nếu policy yêu cầu Accuracy. Không tự điền 100, không bỏ trọng số Accuracy rồi tái chuẩn hóa mà thiếu policy version và phê duyệt.

### Bài tập K — Bảng điểm cao nhưng Finance BLOCKED

Một nhóm sửa các lỗi format, làm Validity tăng lên 100%; nhưng O06 vẫn sai amount và O03 vẫn duplicate.

**Lời giải:** Weighted score có thể tăng, nhưng **Finance vẫn BLOCKED** do hard gates về amount/uniqueness và các floor khác. Đừng công bố “đã đạt” dựa trên trung bình; cần khắc phục lỗi CDE.

### Bài tập L — So xu hướng với hai policy version

Tháng 11 score=85,35 theo weights A; tháng 12 score=85,92 theo weights B, dữ liệu khác nhau.

**Lời giải:** Không thể quy 0,57 điểm thành thay đổi chất lượng dữ liệu. Cần so lịch sử dưới cùng policy bằng **restated scoring** và hiển thị riêng kết quả as-published.

### Bài tập M — Tỷ lệ accuracy nhạy với n nhỏ

Một cohort có Accuracy 1/1=100%, cohort khác 600/700≈85,71%; nhưng 99 expected IDs ở cohort đầu chưa được đánh giá.

**Lời giải:** Không được nói cohort đầu “đáng tin hơn” nhờ 100%. Coverage cohort đầu rất thấp; cần expected population, mẫu đủ, evidence quality và uncertainty. Một PASS duy nhất có thể khiến score thay **100 điểm phần trăm** nếu đổi thành FAIL.

### Bài tập N — Chuyển trọng số không hợp lệ

Finance có `w_T=0,05`. Một kịch bản yêu cầu chuyển 10pp từ T sang Accuracy.

**Lời giải:** `w_T'=−0,05`, vi phạm `w≥0` nên **INVALID_WEIGHT_SCENARIO**. Không được tính score hay dùng làm policy thực. Cần kiểm tra bounds **trước** mô phỏng.

### Bài tập O — Scorecard đẹp lên khi mất dữ liệu

Một ingestion bug làm 20% bản ghi khó đối chiếu biến mất khỏi tập Accuracy; tỷ lệ PASS trên phần còn lại tăng từ 85% lên 95%.

**Lời giải:** Chưa chứng minh accuracy được cải thiện. Kiểm tra comparable/expected coverage, missing/invalid source, population contract và dữ liệu đến muộn. Có thể score tăng do **survivorship/selection bias**. Nếu evidence bắt buộc thiếu, decision phải HOLD hoặc UNSCORABLE theo policy.

## 24. Golden tests và checklist trước production

### 24.1. Golden test vectors

| Test | Điều kiện | Kết quả kỳ vọng |
|---|---|---|
| Correct base metrics | C9/10 V9/10 A6/7 K8/9 U8/9 T8/10 | Sáu điểm ở mục 5 |
| Exploratory weighted | Weights E0 | 85,349206… |
| Finance weighted | Weights F0 | 87,880952… |
| E1 transfer T→A | δ=0,10 | 85,920635… |
| E2 transfer C→T | δ=0,10 | 84,349206… |
| E0 score threshold85 | `>=85` | PASS_WITH_WARNINGS |
| E0 score threshold85.35 | `>=85.35` trên raw | REVIEW |
| Display-rounding trap | display=85.35 | Không dùng làm gate |
| E1 score threshold85.5 | `>=85.5` | PASS_WITH_WARNINGS |
| Timeliness floor85 | T=80 | REVIEW |
| Evidence coverage floor80 | E_A=70 | HOLD_EVIDENCE |
| Base accuracy coverage | 7 comparable/10 expected | 70% |
| Fixed-denominator accuracy fix | 6/7→7/7 | Finance +4,285714; Explore +1,428571 |
| Weight sum invalid | Tổng 0,99 hoặc 1,01 | UNSCORABLE |
| Weight negative | Một trọng số <0 | INVALID_SCENARIO |
| Missing dimension | Không có Accuracy metric | UNSCORABLE |
| Zero evaluated | Accuracy 0/0 | UNKNOWN, no weighted score |
| Current decision matrix | 3 weight ×5 threshold | PASS4 REVIEW8 HOLD3 |
| Missing expected O10 | 10 expected, 9 received | Completeness9/10, timely8/10 |
| Duplicate O03 | Hai physical deliveries | Uniqueness8/9 |
| Invalid amount D05 | `oops` | Validity FAIL, Consistency UNKNOWN |
| Inconsistent D06 | CANCELLED amount>0 | Consistency FAIL |
| Accuracy mismatch O06 | 999000 vs 600000 | Accuracy FAIL |
| Late D10 | 10:21 sau 10:15 | Timeliness FAIL |
| Same snapshot/version rerun | Tất cả inputs cố định | Same metrics/scores/decisions |
| Policy version changed | Only threshold or weights differ | Classify as POLICY_CHANGE |
| Data changed | One correction | Recompute all affected metric denominators |
| Finance critical gate | Weighted score improves but duplicate exists | BLOCKED |

### 24.2. Checklist điều hành

- [ ] Định nghĩa rõ **use case, decision, business risk và CDE** trước khi chọn weights.
- [ ] Mỗi metric có **numerator, denominator, grain, evidence source, cutoff, status và rule version**.
- [ ] Có expected manifest độc lập, đánh giá được missing IDs và cửa sổ chưa đến.
- [ ] Phân biệt raw deliveries, logical keys, comparable IDs và expected IDs.
- [ ] Tách validity, accuracy, consistency, uniqueness, completeness, timeliness; không gộp tùy tiện.
- [ ] Theo dõi **evidence coverage** riêng, không để tỷ lệ PASS đẹp che phần chưa chấm.
- [ ] Không xem UNKNOWN/NOT_APPLICABLE/PENDING/ERROR_EVALUATING là PASS.
- [ ] Trong policy yêu cầu đủ sáu chiều, thiếu một dimension → **UNSCORABLE**.
- [ ] Weights không âm, có tổng bằng 1 và ràng buộc trọng yếu theo policy.
- [ ] Chuyển trọng số có giải thích **điểm phần trăm vs phần trăm tương đối**.
- [ ] Ngưỡng có đơn vị, toán tử `>=`/`>`, vùng cảnh báo và owner.
- [ ] So ngưỡng bằng **raw score chưa làm tròn**; round chỉ cho UI.
- [ ] Hard gate về lỗi nghiêm trọng, coverage và quyền dùng dữ liệu **độc lập weighted score**.
- [ ] Scenario design có baseline, one-at-a-time, grid và stress tests trong phạm vi được duyệt.
- [ ] Mỗi scenario ghi rõ **data-only, policy-only hay mixed**.
- [ ] Không đọc thay nguồn tham chiếu hoặc thu nhỏ mẫu số chỉ để vượt ngưỡng.
- [ ] Kết quả sensitivity gồm **score margin, flip reasons, sample sizes và version**.
- [ ] Không gọi flip rate của grid là xác suất lỗi.
- [ ] Với mẫu nhỏ, ghi nhận độ phân giải 100/n và uncertainty khi cần.
- [ ] Trọng số/threshold mới phải có approval, effective time, canary và rollback.
- [ ] Trend lịch sử ghi **as-published** và nếu so chung policy thì **restated**.
- [ ] Có tests sát ngưỡng, bằng ngưỡng, denominator=0, negative weights và hard gates.
- [ ] Khi correction thật, chạy lại **đủ các dimension liên quan và downstream reconciliation**.
- [ ] Dashboard hiển thị score, decision, reason, coverage, owner, critical incidents.
- [ ] Theo dõi bền vững quyết định nhưng không dùng độ nhạy để biện hộ cho bypass.
- [ ] Kiểm soát đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**.

## Ghi nhớ

- **Sensitivity theo trọng số**: khi chuyển lượng trọng số `δ` từ j sang i, giữ scores cố định, \(\Delta S=\delta(s_i-s_j)\). Tổng trọng số phải giữ bằng 1 và không trọng số nào được âm.
- **Sensitivity theo ngưỡng**: điểm tổng có thể không đổi nhưng decision đảo chiều. E0 có **85,349206…**, hiển thị **85,35** nhưng **không đạt ngưỡng raw 85,35**.
- **Hard gates và evidence coverage không được “mua” bằng trọng số.** Accuracy 85,71% trên 7/10 expected IDs không có nghĩa toàn bộ 10 đơn đã được đối chiếu; Finance vẫn **BLOCKED**.
- **Sensitivity theo dữ liệu** khác sensitivity theo policy. Sửa một nguồn, duplicate hoặc manifest có thể làm **nhiều tử số/mẫu số thay đổi đồng thời**; phải recompute từ dữ liệu có version.
- Một bảng điểm DATA_QUALITY đáng tin cần **chỉ số sáu chiều, mẫu số/coverage đúng, score raw, ngưỡng/gate rõ, kịch bản đã duyệt, lịch sử, SQL/Java golden tests, cảnh báo và audit**.

