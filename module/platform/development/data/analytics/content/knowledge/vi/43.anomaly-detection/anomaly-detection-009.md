# Đánh giá hệ thống khi dữ liệu gán nhãn bất thường còn hạn chế

> **Chương:** Phát hiện bất thường  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Câu hỏi thực tế: hệ thống cảnh báo có tốt khi gần như không biết nhãn thật?

Một nền tảng kết nối khách thuê với đối tác cho thuê tài sản muốn phát hiện **đối tác–ngày** có hành vi đặt thuê, hoàn tiền hoặc hủy đơn bất thường để nhóm vận hành kiểm tra. Hai detector A và B đưa ra cảnh báo; chuyên gia chỉ có đủ thời gian kiểm tra **100 trong 1.000 đối tác–ngày**.

Một báo cáo vội vàng lấy **16 bất thường đã xác nhận trong 22 bất thường được tìm thấy ở mẫu rà soát** rồi kết luận A có **recall 72,73%**. Kết luận đó **không đứng vững**: phần lớn 100 trường hợp được kiểm tra được chọn từ các trường hợp **đã bị detector cảnh báo**, còn đa số không bị cảnh báo rất ít khi được kiểm tra. Mẫu gán nhãn không đại diện cho tổng thể.

Trong ca minh họa, nếu mẫu được lấy ngẫu nhiên **bên trong bốn tầng** dựa trên trạng thái cảnh báo A/B và biết xác suất được kiểm tra ở từng tầng, một ước lượng **có trọng số** cho thấy:

- A cảnh báo **100/1.000** quan sát, ước lượng **32 cảnh báo đúng**, **precision 32,00%**, **recall khoảng 38,10%**.
- B cảnh báo **60/1.000**, ước lượng **28 cảnh báo đúng**, **precision khoảng 46,67%**, **recall khoảng 33,33%**.
- Toàn bộ tổng thể có khoảng **84 bất thường**, **không phải** 22/100 = 22% của mẫu đã được rà soát.

Đây vẫn chỉ là **ước lượng từ mẫu có nhãn giới hạn**, với độ bất định đáng kể; đặc biệt **880 trường hợp cả A lẫn B đều không cảnh báo** chỉ có **40 trường hợp được kiểm tra**.

**Tất cả dữ kiện, số tiền, nhãn, kết quả và giả định trong bài đều được tạo để học tập, không phải dữ liệu thật của Rental App hay doanh nghiệp nào.**

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **không có nhãn** với **nhãn âm tính đã được xác minh** và phân biệt **bất thường thống kê** với **sự cố cần can thiệp**.
2. Xác định đơn vị đánh giá, thời gian, số phiên bản mô hình, `alert_at`, `reviewed_at`, `label_as_of` và chính sách gán nhãn.
3. Giải thích tại sao **precision trên mẫu cảnh báo được kiểm tra** đôi khi dùng được với điều kiện rõ, còn **recall trên mẫu được chọn lệch** thì không.
4. Đặt đúng mẫu số cho **alert rate, precision, recall, false-positive rate, specificity, PR-AUC, ROC-AUC** và phát hiện trường hợp mẫu số không được quan sát.
5. Dùng **lấy mẫu xác suất theo tầng A/B** và trọng số \(N_h/n_h\) để ước lượng số bất thường và confusion matrix toàn tổng thể.
6. Phân biệt **ước lượng điểm**, **độ bất định**, **khoảng độ nhạy theo giả định** và **bằng chứng có nhãn hoàn chỉnh**.
7. Sử dụng **precision@K, review yield, alert budget, detection latency, false alert workload** làm chỉ số vận hành khi labels còn thiếu.
8. Xem xét **positive–unlabeled learning**, nhãn gán trễ, sai nhãn, reviewer disagreement và label leakage.
9. Thiết kế **random audit trên cả vùng không được cảnh báo**, thay vì chỉ gán nhãn alerts.
10. Đánh giá rủi ro từ **ground-truth proxy, synthetic anomalies, điều kiện giả tạo** và so sánh với business-as-usual rule.
11. Tính loss mô phỏng theo **chi phí kiểm tra** và **chi phí bỏ sót**, không gọi đó là tiết kiệm đã xảy ra.
12. Tái lập số bằng Python/pandas, base R, PostgreSQL; đưa ra khuyến nghị pilot, checklist và bài tập có đáp án.

## 3. Hợp đồng đo lường của ca đánh giá

| Thành phần | Quy ước minh họa |
| --- | --- |
| **Đơn vị phân tích** | **Một `partner_id × local_service_date`** đủ điều kiện; không phải một request, một ticket hay một event log |
| **Tổng thể đánh giá** | **1.000 đối tác–ngày hợp lệ**, có đầu ra A/B đóng băng trước thời điểm rà soát |
| **Khoảng thời gian** | **01–10/11/2026**, mười ngày lịch theo `Asia/Ho_Chi_Minh` |
| **Điều kiện đủ mẫu** | Partner có đủ event ingestion, liên kết booking và chính sách vận hành trong ngày; loại test/sandbox theo quy tắc trước khi xem nhãn |
| **Detector A** | Một ứng viên phát hiện bất thường, ngưỡng cố định từ giai đoạn validation trước |
| **Detector B** | Một ứng viên khác, ngưỡng cũng cố định trước đánh giá |
| **Alert** | Flag nhị phân `flag_A`/`flag_B` của **cùng đối tác–ngày**; hai mô hình có thể cùng cảnh báo |
| **Nhãn dương `Y=1`** | Hội đồng chuyên gia xác minh có **sự cố bất thường cần xem xét theo playbook đã chốt**, trong cửa sổ kiểm tra |
| **Nhãn âm `Y=0`** | Đã rà soát đủ chứng cứ và **không thấy sự cố theo cùng quy tắc**; không bảo đảm sự kiện ngoài cửa sổ không tồn tại |
| **Chưa gán nhãn** | `Y=NULL`, **không** phải `Y=0` |
| **Review sampling** | Lấy mẫu ngẫu nhiên đơn giản không hoàn lại **trong từng tầng A/B**, không lựa chọn thủ công theo mức nghi ngờ bổ sung |
| **Gán nhãn** | Reviewer độc lập với việc detector nào gắn cờ; bất đồng được phân xử và gắn version |
| **Cost giả định** | **80.000 VND / cảnh báo được rà soát**, **600.000 VND / bất thường bị bỏ sót** trong một mô hình loss tuyến tính minh họa |
| **Phạm vi chi phí** | Đơn vị **VND/đối tác–ngày**, chỉ là cost model; không tự xem là doanh thu, GBV hay khoản bồi thường đã trả |
| **Snapshot** | Dữ liệu/chấm nhãn giả định đã mature tại **01/12/2026 00:00+07** |
| **Nguồn sự thật** | Chỉ **100 nhãn được chuyên gia rà soát**; không có quyền tự suy nhãn của 900 đối tác–ngày còn lại |

Định nghĩa nhãn được gắn với **hành động điều tra**, không coi mọi biến động bất thường là gian lận hoặc hành vi sai trái. Một đối tác tăng booking đột biến do chiến dịch được công bố có thể **bất thường thống kê nhưng không phải sự cố cần xử lý**.

**Chốt đối tượng:** một đối tác xuất hiện nhiều ngày có thể tạo nhiều `partner-day`. Các đơn vị này **có thể tương quan** theo partner; khi ước lượng uncertainty cho nhiều giai đoạn, cần cân nhắc cluster ở cấp partner chứ không mặc định độc lập mọi ngày.

## 4. Ba câu hỏi khác nhau trước khi chấm detector

1. **Detection:** trong số những sự cố có thật, hệ thống tìm được bao nhiêu? Cần biết cả **vùng không báo động** để tính recall.
2. **Triage:** trong các cảnh báo được đưa vào hàng đợi, có bao nhiêu cảnh báo thật sự hữu ích? Đây là precision/review yield theo đúng mẫu lấy.
3. **Decision:** với ngân sách review, tốc độ phát hiện và giá của bỏ sót, dùng A hay B có lợi hơn? Cần **cost assumptions, operational constraints và uncertainties**, không chỉ accuracy.

Một hệ thống có **alert rate thấp** giúp giảm workload, nhưng vẫn có thể **bỏ sót nhiều vấn đề**. Ngược lại, alert rate cao có thể tăng coverage nhưng tạo cảnh báo giả gây mệt mỏi và chậm xử lý.

### Không đồng nhất ba khái niệm

- **Statistical outlier:** điểm xa mô hình hoặc phân phối tham chiếu.
- **Business anomaly:** thay đổi khó giải thích trong quy trình cần điều tra.
- **Verified actionable incident:** kết luận gán nhãn theo tiêu chí và chứng cứ được phê duyệt.

Đánh giá một hệ thống dùng nhãn loại thứ ba **không chứng minh** hệ thống sẽ phát hiện mọi outlier thống kê hoặc mọi nguyên nhân gốc.

## 5. Toàn bộ dữ liệu về quyết định cảnh báo A/B: 1.000 đối tác–ngày

Vì **cả A và B đều chạy trên cùng 1.000 đơn vị**, mỗi đơn vị thuộc đúng một trong bốn ô:

| Tầng \(h\) | A cảnh báo? | B cảnh báo? | Tổng đơn vị \(N_h\) | Ý nghĩa |
| --- | --- | --- | ---: | --- |
| **H11** | Có | Có | **40** | Hai hệ thống cùng báo |
| **H10** | Có | Không | **60** | Chỉ A báo |
| **H01** | Không | Có | **20** | Chỉ B báo |
| **H00** | Không | Không | **880** | Không hệ thống nào báo |
| **Tổng** | | | **1.000** | Bốn tầng không trùng |

Suy ra:

\[
\mathrm{Alerts}_A=40+60=\boxed{100},
\quad
\mathrm{Alerts}_B=40+20=\boxed{60}.
\]

\[
\boxed{\mathrm{AlertRate}_A=100/1.000=10,00\%}.
\]

\[
\boxed{\mathrm{AlertRate}_B=60/1.000=6,00\%}.
\]

Hai tỷ lệ này **được biết từ đầu ra hệ thống cho toàn bộ tổng thể**, không cần nhãn `Y`. Alert rate không phải precision, prevalence hay tỷ lệ sự cố thực.

**H00 chiếm 88% tổng thể**. Nếu nhóm chỉ gán nhãn alerts và không kiểm tra H00, recall toàn hệ thống có thể bị phóng đại vì bỏ qua phần lớn cơ hội bị bỏ sót.

## 6. Thiết kế kiểm tra có nhãn giới hạn: lấy mẫu ngẫu nhiên theo bốn tầng

Nhóm chỉ có thể kiểm **100** trường hợp. Vì muốn học cả hai detector, nhóm phân bổ mẫu theo các ô A/B, rồi **lấy ngẫu nhiên trong mỗi ô** trước khi xem nhãn. Kết quả giả định:

| Tầng | \(N_h\) | Số được review \(n_h\) | Nhãn dương đã xác minh \(k_h\) | Nhãn âm đã xác minh \(n_h-k_h\) | Xác suất được chọn \(\pi_h=n_h/N_h\) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **H11** | **40** | **20** | **10** | **10** | **50,00%** |
| **H10** | **60** | **30** | **6** | **24** | **50,00%** |
| **H01** | **20** | **10** | **4** | **6** | **50,00%** |
| **H00** | **880** | **40** | **2** | **38** | **4,55%** |
| **Tổng** | **1.000** | **100** | **22** | **78** | Không có một \(\pi\) chung |

Tổng review **100**, có **22 dương đã xác minh trong mẫu**. Không suy rằng toàn bộ 1.000 đơn vị có đúng 22 bất thường; **900 đơn vị khác vẫn chưa được xác minh**.

Mỗi tầng có \(N_h\) **đã biết chính xác** nhờ hai hệ thống chấm toàn bộ 1.000 đơn vị. Trong mỗi tầng, giả định **simple random sampling without replacement** và **nhãn được xử lý nhất quán**.

### Nhãn 78 âm cũng chỉ là âm trong mẫu

**78 negative reviews** không có nghĩa tất cả `Y=NULL` còn lại đều âm. Với review chỉ dựa trên chứng cứ hạn chế, ngay cả nhãn đã xét cũng có thể sai; cần đánh giá reviewer agreement, quality và label delay thay vì coi cả 100 labels là oracle tuyệt đối.

## 7. Tại sao lấy tỷ lệ dương thô 22/100 là sai cho toàn hệ thống?

Tỷ lệ dương **trong mẫu kiểm tra**:

\[
\boxed{22/100=22,00\%}.
\]

Tỷ lệ này phản ánh chính sách **oversample cảnh báo**: H11/H10/H01 có tổng 120 quan sát, nhưng chiếm **60/100 trường hợp được review**; H00 có 880 quan sát mà chỉ được review 40.

Vì thế **22% không phải prevalence có thể suy thẳng ra 1.000 đối tác–ngày**.

Đặc biệt, tỉ lệ dương trong từng tầng:

\[
\begin{aligned}
\hat p_{11}&=10/20=50\%,\\
\hat p_{10}&=6/30=20\%,\\
\hat p_{01}&=4/10=40\%,\\
\hat p_{00}&=2/40=5\%.
\end{aligned}
\]

Khi H00 chiếm 88% tổng thể và có tỷ lệ bất thường thấp hơn các tầng cảnh báo, tỷ lệ dương thô của mẫu **bị kéo lên** do cơ cấu review.

**Đây là verification/work-up bias:** xác suất biết sự thật phụ thuộc kết quả detector, nên metric tính như thể nhãn thiếu ngẫu nhiên có thể lệch mạnh.

## 8. Trọng số xác suất chọn mẫu: nguyên tắc Horvitz–Thompson

Với simple random sample trong tầng \(h\), mỗi đơn vị được review đại diện cho khoảng:

\[
\boxed{w_h=\frac{1}{\pi_h}=\frac{N_h}{n_h}}.
\]

Trọng số:

| Tầng | \(N_h/n_h\) | Ý nghĩa |
| --- | ---: | --- |
| H11 | **2** | Mỗi reviewed unit đại diện cho 2 đơn vị trong H11 |
| H10 | **2** | Tương tự trong H10 |
| H01 | **2** | Tương tự trong H01 |
| H00 | **22** | Mỗi reviewed unit đại diện cho 22 đơn vị trong H00 |

Ước lượng tổng số bất thường theo thiết kế:

\[
\boxed{
\widehat T_Y=\sum_h N_h\hat p_h
=\sum_h \frac{N_h}{n_h}k_h.
}
\]

Thay số:

\[
\begin{aligned}
\widehat T_Y
&=40(10/20)+60(6/30)+20(4/10)+880(2/40)\\
&=20+12+8+44\\
&=\boxed{84\ \text{bất thường ước lượng trong 1.000 đơn vị}}.
\end{aligned}
\]

\[
\boxed{\widehat{\mathrm{Prevalence}}=84/1.000=8,40\%}.
\]

Đây là **ước lượng tổng và prevalence**, **không phải 84 nhãn được quan sát trực tiếp**. Trong thực tế, 22 nhãn dương là bằng chứng đã review; 62 bất thường còn lại trong con số 84 là phần được suy ra bởi trọng số mẫu.

### Điều kiện để diễn giải được

- \(N_h\) chính xác, mỗi đơn vị thuộc một tầng và có **xác suất review biết được, khác 0**.
- Mẫu lấy ngẫu nhiên trong từng tầng hoặc inclusion probability đúng được ghi nhận.
- Không có review nonresponse không điều chỉnh, không mất nhãn theo cơ chế khác không quan sát.
- Reviewer áp cùng định nghĩa và chưa bị ảnh hưởng bởi cảnh báo model trong cách kết luận.
- Label outcome mature; tất cả đơn vị đo theo cùng cửa sổ.

Nếu review được nhân viên tự chọn vì “nghi ngờ nhất” bên trong H00, tỷ lệ 2/40 **không thể giả là một mẫu ngẫu nhiên của 880 H00**. Công thức tính vẫn ra số nhưng **không có bảo đảm suy rộng**.

## 9. Ước lượng confusion matrix **toàn tổng thể** cho A

A cảnh báo H11 và H10. Ước lượng **true positives**:

\[
\widehat{\mathrm{TP}}_A
=40(10/20)+60(6/30)=20+12=\boxed{32}.
\]

Vì A có **100 alerts** đã biết:

\[
\widehat{\mathrm{FP}}_A
=100-32=\boxed{68}.
\]

Các bất thường mà A **không cảnh báo**:

\[
\widehat{\mathrm{FN}}_A
=\widehat T_Y-\widehat{\mathrm{TP}}_A
=84-32=\boxed{52}.
\]

Tổng không cảnh báo \(1.000-100=900\), nên:

\[
\widehat{\mathrm{TN}}_A
=900-52=\boxed{848}.
\]

| Confusion matrix A (ước lượng) | \(Y=1\) | \(Y=0\) | Tổng |
| --- | ---: | ---: | ---: |
| **A cảnh báo** | **TP 32** | **FP 68** | **100** |
| **A không cảnh báo** | **FN 52** | **TN 848** | **900** |
| **Tổng** | **84** | **916** | **1.000** |

Những ô TP/FP/FN/TN là **ước lượng từ reviewed sample** dưới thiết kế đã nêu; chỉ totals 100, 900, 1.000 theo flag là số biết trực tiếp.

Từ đó:

\[
\boxed{
\widehat{\mathrm{Precision}}_A=\frac{32}{100}=32,00\%.
}
\]

\[
\boxed{
\widehat{\mathrm{Recall}}_A=\frac{32}{84}\approx38,10\%.
}
\]

\[
\boxed{
\widehat{\mathrm{FPR}}_A=\frac{68}{916}\approx7,42\%.
}
\]

\[
\boxed{
\widehat{\mathrm{Specificity}}_A=\frac{848}{916}\approx92,58\%.
}
\]

**Precision** hỏi “trong alerts có bao nhiêu đúng?”, còn **recall** hỏi “trong toàn bộ bất thường có bao nhiêu được báo?”. Muốn nói recall cần ước lượng cả **FN trong nhóm không báo**, đây chính là phần thiếu nhãn khó nhất.

## 10. Confusion matrix của B trên **cùng đối tượng và cùng mẫu review**

B cảnh báo H11 và H01. Tổng alerts B **60**.

\[
\widehat{\mathrm{TP}}_B
=40(10/20)+20(4/10)=20+8=\boxed{28}.
\]

\[
\widehat{\mathrm{FP}}_B=60-28=\boxed{32}.
\]

\[
\widehat{\mathrm{FN}}_B=84-28=\boxed{56}.
\]

\[
\widehat{\mathrm{TN}}_B=(1.000-60)-56=\boxed{884}.
\]

| Confusion matrix B (ước lượng) | \(Y=1\) | \(Y=0\) | Tổng |
| --- | ---: | ---: | ---: |
| **B cảnh báo** | **TP 28** | **FP 32** | **60** |
| **B không cảnh báo** | **FN 56** | **TN 884** | **940** |
| **Tổng** | **84** | **916** | **1.000** |

\[
\boxed{\widehat{\mathrm{Precision}}_B
=28/60\approx46,67\%}.
\]

\[
\boxed{\widehat{\mathrm{Recall}}_B
=28/84\approx33,33\%}.
\]

\[
\boxed{\widehat{\mathrm{FPR}}_B
=32/916\approx3,49\%}.
\]

**Không diễn giải B phát hiện 28 sự cố thật đã xác nhận trong 60 alerts.** B có **14 dương trong 30 alerts được review**; số 28 là **ước lượng sau trọng số**. Ngữ nghĩa của cột nhãn cần được giữ nguyên trong memo và dashboard.

## 11. So sánh A/B: một hệ thống có precision cao hơn nhưng recall thấp hơn

| Chỉ số trong ca (ước lượng nếu cần nhãn) | A | B | Điểm đánh đổi |
| --- | ---: | ---: | --- |
| Tổng đơn vị chấm | **1.000** | **1.000** | Cùng scope |
| Alerts thực | **100** | **60** | B ít hơn 40 reviews nếu kiểm mọi alert |
| **Alert rate** | **10,00%** | **6,00%** | Có thể tính không cần nhãn |
| TP ước lượng | **32** | **28** | A phát hiện thêm khoảng 4 sự cố |
| FP ước lượng | **68** | **32** | A phát thêm khoảng 36 cảnh báo sai |
| FN ước lượng | **52** | **56** | B bỏ sót thêm khoảng 4 sự cố |
| **Precision ước lượng** | **32,00%** | **46,67%** | B có review yield cao hơn |
| **Recall ước lượng** | **38,10%** | **33,33%** | A bao phủ thêm một phần dương |
| FPR ước lượng | **7,42%** | **3,49%** | B ít false alerts hơn |
| Số bất thường toàn tổng thể ước lượng | **84** | **84** | Cùng nhãn mẫu/trọng số, không phải hai prevalence khác |

**Không có “detector tốt nhất” chỉ từ bảng này.** Nếu ngân sách review hạn chế, B có thể hữu ích. Nếu mất một bất thường gây tác hại rất lớn, A có thể phù hợp hơn — nhưng phải tính cost/risk, không chỉ so 4 TP tăng thêm với 36 FP tăng thêm như số chính xác.

## 12. Vì sao **recall thô trong tập đã review** gây ảo giác?

Trong 100 reviews có 22 dương. A có reviewed positive ở H11+H10:

\[
k_{A,\mathrm{reviewed}}=10+6=\boxed{16}.
\]

B có:

\[
k_{B,\mathrm{reviewed}}=10+4=\boxed{14}.
\]

Nếu bất cẩn chia theo **22 positives trong mẫu**:

\[
\mathrm{NaiveReviewRecall}_A=16/22
=\boxed{72,73\%}.
\]

\[
\mathrm{NaiveReviewRecall}_B=14/22
=\boxed{63,64\%}.
\]

Nhưng 22 dương **không đại diện** cho tổng thể, vì H00 rất ít được review. Sau trọng số:

\[
\widehat{\mathrm{Recall}}_A=32/84
=\boxed{38,10\%},
\qquad
\widehat{\mathrm{Recall}}_B=28/84
=\boxed{33,33\%}.
\]

Sai lệch ở đây **không phải lỗi phép chia** mà là **lỗi suy luận từ cách được chọn để có nhãn**.

### Tại sao precision thô tình cờ trùng precision có trọng số?

- A có **50 alerts được review**, \(16/50=32,00\%\).
- B có **30 alerts được review**, \(14/30=46,67\%\).

Trong dữ kiện này, cả **H11, H10, H01** đều lấy mẫu **50%**, nên review trong phạm vi alerts của mỗi detector là xác suất đồng đều và tỷ lệ trực tiếp **tình cờ đúng bằng** estimate theo trọng số.

**Không suy ra “precision luôn tính được từ sample review”.** Nếu triage chọn alerts top-score, bỏ qua low-score alerts hoặc reviewer chỉ xử lý cases nghiêm trọng, precision của reviewed alerts sẽ bị lệch. Cần biết và dùng inclusion probability hoặc sampling plan phù hợp với queue thực.
## 13. Phân biệt **ước lượng theo thiết kế** với việc đã biết nhãn toàn bộ

Các số **84, 32, 28, 52, 56** là estimates theo giả định lấy mẫu ngẫu nhiên trong bốn tầng, **không phải số nhãn thực đã đếm trong 1.000 quan sát**.

- Tổng \(\widehat T_Y=\sum_hN_h\hat p_h\) là **Horvitz–Thompson estimator cho population total**, có tính không chệch **theo thiết kế** khi inclusion probability, sampling và nonresponse assumptions đúng.
- Prevalence \(84/1.000\) có mẫu số đã biết, nên tính chất theo thiết kế kế thừa từ ước lượng tổng.
- TP estimator \(\widehat{\mathrm{TP}}_A=32\), \(\widehat{\mathrm{TP}}_B=28\) là tổng theo các tầng flagged.
- Precision estimator \(\widehat{\mathrm{TP}}/\mathrm{Alerts}\) có mẫu số alerts biết chính xác; nếu conditions đúng, đây là ước lượng hợp lý cho tỷ lệ dương trong toàn bộ alerts.
- **Recall estimator là tỷ số** \(\widehat{\mathrm{TP}}/\widehat T_Y\), nên **không có bảo đảm không chệch chính xác trong mẫu hữu hạn** và độ bất định phụ thuộc tương quan giữa tử và mẫu.
- Không báo **84 ± 0** hoặc “recall đúng bằng 38,10%” mà thiếu nhãn **estimated**, confidence/sensitivity và snapshot.

**Không phải cứ gắn trọng số là được quyền suy rộng.** Nếu kết quả reviewer chịu ảnh hưởng việc biết model nào cảnh báo, hoặc phần lớn review theo chủ đích chọn đối tác nổi bật, sampling design không còn đúng.

## 14. Độ bất định lớn nằm ở 40 nhãn của tầng H00

Trong H00 có 880 đối tác–ngày cả A/B đều không cảnh báo, nhưng chỉ **40** được review, và **2** trong 40 là bất thường. Điểm ước lượng:

\[
\hat p_{00}=2/40=\boxed{5\%}.
\]

Do \(N_{00}=880\):

\[
\widehat T_{00}=880(2/40)=\boxed{44\ \text{bất thường trong H00}}.
\]

Nhưng nếu một tỷ lệ nhỏ như 5% được suy từ chỉ hai nhãn dương, **sai số lấy mẫu có thể rất lớn**. Một ước lượng tỷ lệ 0–1 trên 40 quan sát có thể có khoảng bất định rộng; dùng xấp xỉ **Wilson 95% cho tỷ lệ nhị thức** (chỉ để hình dung, chưa phải design-based interval hoàn chỉnh cho hệ thống), với \(2/40\) cho:

\[
\hat p_{00}\approx5,00\%,
\quad
\mathrm{Wilson}_{95\%}\approx[1,38\%;16,50\%].
\]

Nếu **chỉ thay tỷ lệ H00 theo khoảng mô tả này**, giữ nguyên ba tầng còn lại như điểm ước lượng, số bất thường H00 có thể được quy đổi thành khoảng **12–145** trên 880 đơn vị. Điều này cho thấy **recall nhạy với false negatives ngoài queue**.

**Quan trọng:** khoảng Wilson ở trên chỉ là minh họa về **một tầng nhị thức**, không phải **CI 95% cho recall A/B**, không tính sự bất định của ba tầng kia, covariance của tỉ số, finite population correction và partner-level dependence. Không gắn nhãn “95% CI recall” cho các giá trị suy ra bằng cách giữ các tầng khác cố định.

### Với lựa chọn SRS không hoàn lại: công thức phương sai tổng

Gọi \(f_h=n_h/N_h\). Với nhãn nhị phân, phương sai mẫu trong tầng:

\[
s_h^2=\frac{n_h}{n_h-1}
\hat p_h(1-\hat p_h).
\]

Ước lượng phương sai của tổng HT dưới **simple random sampling within strata**:

\[
\boxed{
\widehat{\mathrm{Var}}(\widehat T_Y)
=\sum_h N_h^2(1-f_h)\frac{s_h^2}{n_h}.
}
\]

Áp vào ca:

| Tầng | \(N_h\) | \(n_h\) | \(\hat p_h\) | Đóng góp vào phương sai tổng (xấp xỉ) |
| --- | ---: | ---: | ---: | ---: |
| H11 | 40 | 20 | 0,50 | **10,53** |
| H10 | 60 | 30 | 0,20 | **9,93** |
| H01 | 20 | 10 | 0,40 | **5,33** |
| H00 | 880 | 40 | 0,05 | **900,31** |
| **Tổng** | | | | **926,10** |

\[
\boxed{
\mathrm{SE}(\widehat T_Y)
\approx\sqrt{926,10}
=\boxed{30,43\ \text{bất thường ước lượng}}.
}
\]

**Số liệu mô phỏng cho thấy trọng số 22 của H00 khuếch đại uncertainty**. Khoảng chuẩn đối xứng \(84\pm1,96\times30,43\) thậm chí có thể cho cận thấp không khớp các ràng buộc cấu trúc từ các tầng khác. Không nên áp dụng máy móc normal CI như kết quả cuối; cần design-based confidence interval phù hợp, resampling/replicate weights hoặc đánh giá sensitivity cho tỷ số recall.

**Ghi chú về thiết kế:** công thức trên xem 1.000 đơn vị là population cố định trong kỳ và randomization nằm ở bước lấy review sample, không tự phản ánh sự thay đổi population giữa tháng hay cluster correlation theo partner.

## 15. Sensitivity có giới hạn: điều gì xảy ra nếu H00 có tỷ lệ bất thường khác?

Giữ nguyên điểm ước lượng dương ở ba tầng có ít nhất một model báo:

\[
\widehat T_{11}+\widehat T_{10}+\widehat T_{01}
=20+12+8=\boxed{40}.
\]

Giả lập ba tình huống về H00:

| Giả định tỷ lệ bất thường H00 | Số H00 bất thường giả định | Tổng bất thường | Recall A \(=32/T\) | Recall B \(=28/T\) |
| --- | ---: | ---: | ---: | ---: |
| **0%** | **0** | **40** | **80,00%** | **70,00%** |
| **5% (điểm ước lượng)** | **44** | **84** | **38,10%** | **33,33%** |
| **10%** | **88** | **128** | **25,00%** | **21,88%** |

Dòng 0% và 10% là **kịch bản giả định**, không phải hai ước lượng mới từ dữ liệu. Dòng 5% là estimate từ sample H00 \((2/40)\), còn khoảng hợp lý thực tế cần được học từ dữ liệu, nghiệp vụ và thiết kế mẫu.

**Không gọi bảng là confidence interval**: nó chỉ cho thấy **sensitivity của recall** khi thay prevalence của tầng chưa cảnh báo. Nếu H00 có nhiều bất thường hơn ước lượng, recall hai detector sẽ thấp hơn; có thể phải tăng random audit hoặc cải thiện coverage của nguồn nhãn.

## 16. So sánh **ghép cặp** A/B thay vì coi hai mẫu độc lập

A/B chấm **cùng 1.000 đối tác–ngày** và được review theo bốn tầng chung. Các trường hợp H11 và H00 ảnh hưởng cả hai detector theo các cách liên quan. Vì vậy không nên tự tính một phép z-test giả định hai nhóm nhãn hoàn toàn độc lập.

Chênh true positives theo hai detector:

\[
\begin{aligned}
\widehat{\mathrm{TP}}_A-\widehat{\mathrm{TP}}_B
&=(\widehat T_{11}+\widehat T_{10})
-(\widehat T_{11}+\widehat T_{01})\\
&=\widehat T_{10}-\widehat T_{01}\\
&=12-8=\boxed{+4}.
\end{aligned}
\]

**Nhóm cùng cảnh báo H11 triệt tiêu trong chênh TP**. Muốn đánh giá sự khác biệt A/B về năng lực phát hiện, các tầng H10 và H01 chứa thông tin trực tiếp nhất cho **disagreement** giữa hệ thống; H00 quan trọng nhất để suy recall tuyệt đối.

Với công thức SRS trong mục 14, đóng góp phương sai của TP difference có thể ước lượng:

\[
\widehat{\mathrm{Var}}(
\widehat{\mathrm{TP}}_A-
\widehat{\mathrm{TP}}_B)
\approx9,93+5,33=\boxed{15,26}.
\]

\[
\mathrm{SE}(\widehat\Delta_{\mathrm{TP}})
\approx\sqrt{15,26}=\boxed{3,91}.
\]

Chênh điểm **+4** chỉ khoảng một sai số chuẩn theo ước lượng đơn giản này. **Không có đủ cơ sở tuyên bố A thực sự vượt B đáng kể trong khả năng phát hiện** nếu chưa lập CI/kiểm định phù hợp, xét nhãn sai, cluster và nhiều lần chọn threshold.

**Đối chiếu công bằng:** so A và B trên **cùng population, cùng cửa sổ, cùng definition of actionable anomaly, cùng review sample và cùng cost policy**. Nếu model B chỉ được đánh giá ở tháng khác, chênh prevalence/drift có thể đánh tráo hiệu quả detector.

## 17. Precision@K có thể hữu dụng khi đội review có ngân sách cố định

Giả sử chỉ có thể rà soát **K=80 cảnh báo** trong một giai đoạn. Khi detector xuất nhiều alerts hơn khả năng xử lý, cần quyết định **ưu tiên ai trước**, không chỉ threshold nhị phân.

\[
\mathrm{Precision@K}
=\frac{\text{số cảnh báo dương thật trong top K đã được xác minh}}
{K}
\]

nếu có đủ nhãn đáng tin cho **top K**. Nhưng:

- Dữ kiện bảng bốn tầng ở trên **không cung cấp score/rank cho từng đơn vị**, nên **không thể tính precision@80** từ bảng này.
- Nếu chỉ review top K có score rất cao, precision@K có thể ước lượng **yield của chính top K**, không suy được recall của 1.000 đơn vị.
- Nếu đội ưu tiên nhãn theo score, các non-top cases chưa review **không được coi là âm**.
- Cần phân biệt **alert budget K trên toàn kỳ** và **K mỗi ngày**. Trong ca không có phân phối alerts theo ngày, nên không bảo đảm một policy phù hợp từng ca trực.

Khi báo cáo precision@K nên ghi **K, score/rank definition, nguồn nhãn, coverage của top K, review sampling, time period**; nếu top K chưa được review hết, cần confidence/sensitivity tương ứng.

## 18. Những chỉ số vẫn đo được khi gần như không có nhãn

Không cần `Y` để tính từ toàn bộ output:

| Chỉ số | Cách đo | Giới hạn |
| --- | --- | --- |
| **Alert volume** | A=100, B=60 trên 1.000 partner-days | Không cho biết cảnh báo đúng |
| **Alert rate** | 10% và 6% | Không phải tỷ lệ bất thường |
| **Overlap rate** | Cùng báo 40; Jaccard \(40/(100+60-40)\) | Đo đồng thuận model, **không** độ chính xác |
| **Daily alert workload** | Alerts phát ra từng ca/ngày | Cần dữ liệu phân bố theo ngày, bảng hiện tại chưa có |
| **Latency** | `alert_at-event_at` khi event có nghĩa | Cần timestamps và metric delay, không có trong bảng |
| **Stability/drift** | Đổi alert rate, score distribution qua thời gian | Drift có thể do mùa vụ hoặc chính sách |
| **Reviewer SLA** | Tỷ lệ alerts được xem trong 24h | Phụ thuộc staffing, không phải recall |
| **Investigation time** | Phút/case, queue backlog | Chi phí có thể không hằng số |
| **Duplicate alert rate** | Nhiều alerts cho cùng một incident/root cause | Cần định danh incident để chống đếm trùng |
| **Quality flags** | Thiếu dữ liệu, late ingestion, invalid score | Đo chất lượng nguồn, không trực tiếp đo model effectiveness |

Ví dụ Jaccard overlap:

\[
\boxed{
J(A,B)=\frac{|A\cap B|}{|A\cup B|}
=\frac{40}{100+60-40}=\frac{40}{120}=33,33\%.
}
\]

Hai detector chỉ giống nhau ở khoảng **một phần ba tập hợp alerts hợp**. Nhưng hai detector có thể **cùng bỏ sót** nhiều H00 cases, nên overlap thấp hay cao không đủ kết luận mô hình nào tốt.

## 19. Từ alert metrics tới **ngân sách điều tra**

Giả sử đội có thể xử lý **80 alerts trong toàn giai đoạn**:

- A tạo **100 alerts**, vượt ngân sách **20** nếu review toàn bộ.
- B tạo **60 alerts**, nằm trong giới hạn tổng, còn khả năng review thêm **20** cases khác.
- Nếu dùng B và **lấy ngẫu nhiên 20 nonalerts để audit**, tổng workload vẫn có thể là 80, nhưng precision/review cost của audit được hạch toán riêng.
- Hệ thống hybrid có thể dùng B cho queue chính và một phần ngân sách cho random audit H00/H10; cần quy tắc sampling xác suất rõ.

**Không tự suy B chắc chắn phù hợp công suất theo từng ngày.** Chỉ biết 60 alerts trong 10 ngày: trung bình **6/ngày**, còn A **10/ngày**; có thể có ngày burst cao hơn nhiều. Đánh giá SLA cần daily peaks, backlog, staffing theo ca và distribution alert latency.

**Random audit là chi phí học về missed anomalies**, không phải tất cả audit units đều xuất hiện trong số alerts operational. Phải tách metric `reviewed_due_to_alert` và `reviewed_due_to_random_audit`.

## 20. Chi phí ra quyết định giả định: ít alerts chưa chắc rẻ nhất

Để dạy cost-sensitive evaluation, đặt:

- \(C_r=\boxed{80.000\ \mathrm{VND}}\) cho **mỗi operational alert được điều tra**.
- \(C_m=\boxed{600.000\ \mathrm{VND}}\) cho **mỗi actionable anomaly bị detector bỏ sót**, là proxy cho expected hậu quả tăng thêm.
- Khi alert đúng, giả định **can thiệp kịp thời và tránh được penalty bỏ sót**, **không tính một khoản benefit riêng**.
- Không có extra deployment cost và review cost không đổi theo độ khó case.
- Không tính random audit research expense vào quyết định vận hành A/B; nếu triển khai audit thật phải lập ngân sách riêng.

Hàm loss mô phỏng:

\[
\boxed{
L(M)=C_r\times\mathrm{Alerts}_M
+C_m\times\widehat{\mathrm{FN}}_M.
}
\]

Đối với A:

\[
\begin{aligned}
L(A)
&=80.000(100)+600.000(52)\\
&=8.000.000+31.200.000\\
&=\boxed{39.200.000\ \mathrm{VND}}.
\end{aligned}
\]

Đối với B:

\[
\begin{aligned}
L(B)
&=80.000(60)+600.000(56)\\
&=4.800.000+33.600.000\\
&=\boxed{38.400.000\ \mathrm{VND}}.
\end{aligned}
\]

Kết quả trên cùng bộ giả định:

\[
\boxed{L(A)-L(B)=+800.000\ \mathrm{VND}}.
\]

**B có modeled loss thấp hơn A 0,8 triệu VND**, nhưng sự khác biệt nhỏ so với **độ bất định của chỉ 100 nhãn**. Không nên chỉ dựa vào chênh 0,8 triệu để công bố ưu thế kinh tế đã chứng minh.

### Tránh diễn giải “đã tiết kiệm”

Những con số 39,2 và 38,4 triệu là **chi phí ước lượng theo hàm loss** và false negatives **ước lượng**. Chúng không phải invoices, tiền đã trả, thiệt hại khách đã thực sự chịu hoặc causal saving khi triển khai. Đặc biệt, một incident được phát hiện **không bảo đảm** được ngăn, và cost bỏ sót không nhất thiết như nhau cho mọi bất thường.

## 21. Sensitivity: thay giá bỏ sót thì kết quả đổi chiều

Nếu chi phí bỏ sót tăng giả định lên **1.000.000 VND / sự cố**, còn review 80.000 VND/alert:

\[
L'(A)=100(80.000)+52(1.000.000)
=\boxed{60.000.000}.
\]

\[
L'(B)=60(80.000)+56(1.000.000)
=\boxed{60.800.000}.
\]

**A lúc này có modeled loss thấp hơn B 0,8 triệu VND.**

Công thức chênh:

\[
\begin{aligned}
L(A)-L(B)
&=(100-60)C_r+(52-56)C_m\\
&=40C_r-4C_m.
\end{aligned}
\]

Nếu bằng nhau:

\[
40C_r-4C_m=0
\quad\Longleftrightarrow\quad
\boxed{C_m=10C_r}.
\]

Với \(C_r=80.000\):

\[
\boxed{C_m^*=800.000\ \mathrm{VND}}.
\]

| Chi phí bỏ sót giả định | Loss A | Loss B | Policy rẻ hơn trên điểm ước lượng |
| --- | ---: | ---: | --- |
| **600.000** | **39,20m** | **38,40m** | **B** |
| **800.000** | **49,60m** | **49,60m** | **Hòa** |
| **1.000.000** | **60,00m** | **60,80m** | **A** |

**Ngưỡng 800.000 chỉ đúng với estimated \(\Delta TP=4\), review volume A/B và linear loss của ca**, không phải ngưỡng chuẩn của phát hiện bất thường. Nếu số TP/FP ước lượng thay theo uncertainty, vị trí threshold cũng đổi.

## 22. Chênh chi phí có thể không đáng tin dưới sai số lấy mẫu

Từ mục 16, chênh true positives A−B được ước lượng **4**, với SE xấp xỉ **3,91** theo thiết kế mẫu đơn giản. Hệ số chi phí bỏ sót \(C_m=600.000\) nhân uncertainty của chênh TP:

\[
\mathrm{SE}(\Delta L)
\approx600.000(3,91)
\approx\boxed{2,35\ \text{triệu VND}}.
\]

Đây chỉ là **thành phần uncertainty do nhãn mẫu trong hàm loss** nếu \(C_r,C_m\) cố định và dùng SRS trong tầng; chưa gồm bất định về **cost per missed incident, model behavior sau rollout và reviewer error**.

So với SE minh họa **khoảng 2,35m**, chênh điểm loss **0,80m** không đủ vững để gọi B chắc chắn rẻ hơn A. Có thể giữ B như phương án workload thấp hơn để **pilot có kiểm soát**, đồng thời thu thêm nhãn ở disagreement strata và H00.

**Một bài phân tích chuyên nghiệp đưa ra cả điểm estimate lẫn uncertainty, chứ không chọn “winner” chỉ vì 38,4 nhỏ hơn 39,2.**

## 23. Dữ liệu nhãn chưa có là missing, không phải negative

Một bảng production nên lưu rõ:

`review_status, review_sampling_reason, inclusion_probability, label_value, label_source, reviewer_id, reviewed_at, label_as_of, adjudicated_at`.

Quy tắc:

- `review_status='NOT_SELECTED'`: chưa đưa vào mẫu; **label=NULL**.
- `review_status='PENDING'`: đã chọn nhưng chưa hoàn thành review; **label=NULL**.
- `review_status='FINALIZED'` và `label_value=0`: âm được xác minh trong cửa sổ.
- `review_status='FINALIZED'` và `label_value=1`: dương được xác minh.
- `review_status='UNCERTAIN'`: chưa đủ chứng cứ; **không ép về âm**.

Với positive–unlabeled setting (PU), một phần observed labels là dương, phần lớn còn lại unknown. **PU không phải supervised binary classification bình thường với unknown=0.** Có các giả định như SCAR/SAR về cơ chế được gán nhãn, nhưng cơ chế review theo alert score thường **vi phạm SCAR**, nên một PU estimator cũng có thể sai nếu không mô hình hóa selection.

**Không dùng `fillna(0)` cho nhãn**. Hành động này sẽ tạo hàng trăm false negatives giả, làm precision/recall lệch và khiến một detector nhìn như có specificity rất cao vì 900 unknown bị xem là normal.

## 24. Nhãn trễ và nhãn bị censor theo kết quả can thiệp

Một sự cố hoàn tiền chậm hoặc hủy bất thường có thể chỉ được xác minh sau nhiều ngày. Trong ca, nhãn được xét ở snapshot giả định 01/12/2026; nhưng trên môi trường thật cần biết:

- `incident_started_at` và `incident_confirmed_at`.
- `review_started_at` và `review_finalized_at`.
- `source_data_as_of` và backfill/correction.
- `review_policy_version`, `adjudication_version`.
- Nhãn sau can thiệp có thể không thể hiện sự cố **đáng lẽ xảy ra** nếu đã can thiệp kịp.

Nếu A cảnh báo và nhân viên can thiệp **ngăn sự cố trước khi xảy ra**, rồi đánh nhãn “không có incident” dựa chỉ vào outcome sau can thiệp, A có thể bị gắn âm giả. Muốn đánh giá detection vs incident prevention, cần định nghĩa **pre-intervention risk evidence** hoặc thiết kế causal evaluation tách biệt.

**Không đem một metric gán nhãn sau chính sách can thiệp rồi gọi nó là ground truth độc lập với model** nếu action thay đổi outcome.

## 25. Reviewer disagreement, nhãn âm khó và tiêu chí xác minh

Một nhãn dương cần **quy tắc bằng chứng** rõ: loại incident, mức nghiêm trọng, timestamp, điều kiện đủ, nghiệp vụ/contract và cửa sổ quan sát. Nhãn âm chỉ nên được cấp khi reviewer có **đủ tài liệu phù hợp**, không chỉ “không thấy ticket”.

Quy trình đề xuất:

1. Chọn mẫu bằng random seed và lưu `selection_probability`.
2. Blinding: reviewer không thấy `flag_A`, `flag_B`, score/rank nếu chúng có thể ảnh hưởng phán đoán.
3. Áp dụng guideline: **actionable anomaly** là sự cố nào, exclusions nào, thế nào là `UNCERTAIN`.
4. Hai reviewer độc lập cho một subset, đo **raw agreement, Cohen's kappa (có giải thích giới hạn ở class imbalance)** và phân loại bất đồng.
5. Adjudication bởi người có thẩm quyền, với audit trail.
6. Báo unresolved/pending label rate theo tầng và thời gian.
7. Kiểm nhãn theo loại sự cố, vì fraud, refunds, inventory mismatch có độ trễ khác nhau.
8. Định kỳ re-review một mẫu negative cases để phát hiện false negative trong chính quá trình review.
9. Không sửa nhãn lịch sử âm thầm; mọi restatement cần version.

**Kappa thấp** có thể do guideline mơ hồ; **kappa cao** không chứng minh nhãn đúng nếu cả hai người cùng thiếu cùng một loại bằng chứng. Nên kiểm *evidence completeness* và cách reviewer tìm được incident bên cạnh agreement.
## 26. Không có nhiều nhãn vẫn có thể đánh giá được gì?

Một bản đánh giá theo mức độ trưởng thành:

| Mức độ thông tin | Có thể báo đáng tin | Chưa thể kết luận |
| --- | --- | --- |
| **Chỉ biết scores/flags** | Alert rate, phân phối điểm, overlap, drift, workload, latency nếu có timestamps | Precision, recall, FPR thực |
| **Chỉ review top alerts** | Yield của chính top alerts đã review; precision@K nếu review đủ K | Overall recall, prevalence, FNR, AUC chuẩn trên population |
| **Có một ít negative audits nhưng không biết cách chọn** | Mô tả cases reviewed; qualitative taxonomy | Suy rộng rates với IPW một cách đáng tin |
| **Có xác suất lấy mẫu biết được trên cả alerts/nonalerts** | Design-based estimates với weights và uncertainty | Nhãn thật 100%, causal benefit |
| **Có gold-label panel độc lập, đủ độ phủ** | Comparison với CI/paired tests, calibration/ranking theo đúng sampling | Performance sau drift/đổi policy nếu không giám sát |
| **Có rollout và đo outcome/cost** | Actual effect nếu thiết kế nhận dạng hợp lệ và data quality pass | Khẳng định vĩnh viễn không cần monitor |

Một mô hình có score anomaly liên tục thường hấp dẫn để vẽ ROC/PR, nhưng **tập reviewed-biased không được lấy làm test set thông thường**. Để ước lượng ROC-AUC/PR-AUC population-level cần có score cho các đối tượng và **nhãn được quan sát đại diện/được điều chỉnh theo selection**, đủ cả positives/negatives, uncertainty và tie/weight handling. Không thể tính các AUC này từ **bốn tổng số binary flags**.

## 27. Benchmark nào đáng so khi nhãn khan hiếm?

Đừng chỉ so A với B. Cần ít nhất một benchmark có thể triển khai:

- **Rule-based baseline:** ví dụ tỷ lệ hủy bất thường vượt ngưỡng đã được Operations áp dụng; khóa version.
- **Random review:** cùng số lượng review, được lấy ngẫu nhiên để biết baseline prevalence/yield; không biến random negative vào detector failures.
- **Incumbent triage policy:** hệ thống đang quyết định ai vào queue, gồm human overrides.
- **No-alert policy:** để tính review cost bằng 0 nhưng không được xem missed cost bằng 0.
- **Simple statistical baseline:** robust z-score theo peer group, rolling median/MAD, weekday-specific threshold, nếu có dữ liệu đủ và outlier definition rõ.

Ở ca, **random review 60 partner-days** theo ước lượng prevalence toàn hệ thống 8,4% sẽ có expected TP khoảng **5,04** nếu review theo tỷ lệ ngẫu nhiên và việc review thực sự nhận diện được sự cố; B có **28 TP ước lượng** từ 60 alerts. Nhưng **5,04 là expectation theo prevalence ước lượng**, không phải kết quả random review quan sát, và không tính khác biệt mức độ nghiêm trọng/cost.

**Đặt cùng review budget**, cùng time-to-review, eligibility và evidence maturity. Nếu A được thử với 100 reviews còn B 60 reviews, precision và total TP phải được trình bày cùng volume/cost, tránh chọn model vì tối ưu metric không phù hợp hành động.

## 28. Dùng điểm số để chọn ngưỡng — nhưng phải tách tuning và evaluation

Một detector xuất score \(s_i\). Alert rule là:

\[
\mathrm{flag}_i(\theta)=\mathbb{1}\{s_i\ge\theta\}.
\]

Đổi \(\theta\) thường ảnh hưởng **alert volume**, precision/recall tradeoff. Vì nhãn hiếm:

1. Chọn target alert budget, ví dụ **80 review cases** cho giai đoạn, và latency/SLA cần đạt.
2. Dùng **validation panel có nhãn theo thiết kế** để xem candidate thresholds/score calibration.
3. Nếu có random audit ở vùng score thấp, giữ sampling probabilities để estimate missed positives.
4. Freeze threshold và sampling policy **trước final evaluation period**.
5. Trên holdout sau, đo alert rate, sample-weighted detection metrics, workload, uncertainty.
6. Không chọn threshold có precision cao nhất trên **chính final sample** rồi gọi cùng sample là test không thiên lệch.

Với A/B ở đây chỉ có **binary flags** và counts, không có score. Vì vậy không thể tính đường precision–recall, ROC curve, chọn \(\theta\) mới hay top-80 tốt nhất từ bảng hiện tại. Bất kỳ con số như “precision@80 = 50%” nếu không có score/rank và nhãn review là bịa.

## 29. Phân phối nhãn có thể thay đổi theo ngày, thị trường, nhóm đối tác

Đánh giá 1.000 partner-days là tổng hợp. Trong dữ liệu thật, cần xem:

- `market`, timezone, partner size, asset category, booking volume.
- `payment_provider` và lỗi PSP có thể gây spike không phải gian lận.
- Loại nguồn telemetry/ETL, tỷ lệ event missing.
- Lịch lễ, khuyến mãi, partner onboarding và chính sách hoàn tiền.
- Độ tuổi tài khoản/đối tác, số lượng booking đủ điều kiện.
- Severity class, nhóm có chi phí cao, latency và khả năng đảo ngược hành động.

Nếu một segment chiếm phần lớn H00 nhưng hầu như **không được random-audit**, global recall estimate có thể không phản ánh segment ấy. Sampling nên **bao phủ các nhóm risk trọng yếu** và giữ denominator.

**Không gắn nhãn “đối tác xấu” chỉ vì thống kê lệch.** Nên có human review, quyền phản hồi, audit và bước giải thích business context trước khi tác động quyền lợi/thu nhập.

## 30. Thiết kế lượt gán nhãn tiếp theo: chủ động nhưng vẫn đo lường được

Một kế hoạch có thể cùng đạt hai mục tiêu:

**Luồng 1 — vận hành triage:**

- Review alerts có score cao hoặc độ nghiêm trọng cao để xử lý nhanh.
- Hành động theo runbook, đo time-to-triage, verified cases và cost.
- Label từ luồng này **thiên theo policy**, không tự suy rộng về 1.000 cases.

**Luồng 2 — kiểm toán ngẫu nhiên:**

- Trên cùng snapshot, đặt strata **A/B decision × score band × vùng/volume** nếu đủ mẫu.
- Định mức \(n_h>0\) ở tất cả strata quan trọng, đặc biệt **nonalerts**.
- Random selection và lưu **\(\pi_i\)** của từng đơn vị.
- Review blinded, có `PENDING/UNCERTAIN`, adjudication và maturity.
- Dùng weights \(1/\pi_i\), cluster/design uncertainty để suy rộng.

Nếu ngân sách 100 reviews như bài, H00 chỉ có n=40 nhưng chiếm 880/1.000. Lượt sau nên xem xét **tăng audit ở H00** (hoặc chia H00 theo risk bands), tuy vậy tăng n00 sẽ giảm nhãn có sẵn cho các tầng alert; cần **thiết kế phân bổ trước** dựa trên mục tiêu precision hay recall, variance, chi phí từng tầng và minimum sample.

### Phân bổ mẫu theo độ biến thiên

Trong stratified sampling, một nguyên lý tối ưu variance cho total với cost mỗi review bằng nhau là **Neyman allocation**:

\[
n_h\propto N_h S_h,
\]

với \(S_h\) là độ lệch chuẩn nhãn trong tầng. Nếu cost per review khác nhau, phải điều chỉnh theo chi phí. Tuy nhiên khi nhãn rất hiếm và \(S_h\) chưa biết, cần **pilot estimates và minimum per-stratum coverage**; không tự áp công thức rồi bỏ sạch n ở nhóm chưa biết.

**Thiết kế lấy mẫu tối ưu cho recall không nhất thiết tối ưu cho precision@K**. Phải chốt mục tiêu nghiên cứu trước.

## 31. Active learning có thể tiết kiệm nhãn nhưng không tự sửa selection bias

Active learning thường hỏi chuyên gia gán nhãn cho các cases:

- Score uncertainty cao.
- Gần threshold quyết định.
- Đại diện đa dạng nhiều clusters.
- Có disagreement giữa A/B.
- Có expected information gain lớn.

Những cases này có thể rất hữu ích để **cải thiện model**. Nhưng chúng **không là probability sample đại diện** cho evaluation trừ khi selection process được thiết kế và ghi \(\pi_i\) rõ.

Gợi ý quy trình hai tập:

1. **Active training labels:** chọn để học hiệu quả; có thể cố ý oversample anomalies/uncertain cases.
2. **Audit evaluation labels:** random probability sample đã freeze, **không** dùng để sửa threshold trước khi công bố final.

Nếu dùng audit labels để train/tune, phải lấy **một audit panel mới trong future period** làm final, hoặc thiết kế nested evaluation phù hợp. Không tuyên bố “active learning làm recall tăng” nếu chỉ đo trên sample active do chính model mới chọn.

## 32. Synthetic anomaly injection: tốt cho stress test, không thay thế nhãn thực

Một nhóm có thể tạo anomaly nhân tạo để kiểm pipeline:

- Spike 5 lần trong số booking của một partner-day.
- Hoán đổi thứ tự events hoặc xóa một partition telemetry có chủ đích trong môi trường test.
- Gắn thêm duplicate refund event hoặc trường amount bất hợp lệ.
- Chèn data delay và out-of-order arrival để thử alert latency.

Synthetic injection có thể kiểm:

- Scoring pipeline có hoạt động không.
- Data-quality detection và alert routing có báo lỗi không.
- Threshold có nhạy với kiểu spike đã được tạo không.
- Hệ thống có giữ trace/audit và ngăn trùng không.

**Không suy “recall production = 95%” chỉ vì mô hình phát hiện 95/100 injected spikes**. Injection chỉ kiểm các mẫu đã được tạo theo công thức cụ thể; anomalies thực có thể nhẹ hơn, có cấu trúc khác, lệch theo mùa vụ, hoặc khó phân biệt với legitimate surge.

Trong báo cáo, tách **synthetic stress-test detection rate** khỏi **real-world verified recall estimate**.

## 33. Weak labels, proxy labels và positive–unlabeled: dùng có giới hạn

Nguồn nhãn thay thế thường gặp:

- Ticket support escalated.
- Refund disagreement.
- Chargeback hoặc dispute (phải đủ maturity).
- Đối tác bị khiếu nại lặp.
- Incident postmortem.
- Cảnh báo từ hệ thống cũ.

Các nguồn đó không đồng nhất với `Y=1`:

- Ticket có thể không được mở khi khách tự bỏ đi.
- Chargeback chỉ phản ánh một loại rủi ro và có độ trễ.
- Partner có nhiều giao dịch hơn có thể có nhiều tickets hơn vì exposure cao.
- Hệ thống cũ tạo chính các tickets được lấy làm label → **circular labeling**.

Cần lưu `label_source`, `proxy_type`, `positive_predictive_value_of_proxy` nếu đã kiểm, `lag_days`, `coverage_by_segment`. Với proxy chưa xác nhận, báo **weak-label agreement** thay vì precision/recall gold-label.

### PU setting không được “tự chữa” bằng đánh dấu unknown là 0

Một cách tiếp cận PU có thể ước lượng classifier bằng observed positives và unlabeled population với giả định về cách positives được selected. Nhưng nếu positives chỉ được phát hiện khi A/B alert và reviewer đã can thiệp, **selection depends on detector**, vi phạm các giả định PU đơn giản. Khi không xác minh selection, dùng `PU` là nhãn kỹ thuật chứ không giải quyết verification bias.

## 34. Khi hệ thống thay đổi hành vi người dùng: bài toán nhân quả khác bài toán phát hiện

Nếu alert được chuyển thành hành động như khóa listing, dừng giao, yêu cầu cọc bổ sung hoặc gọi đối tác:

- Những hành động có thể **thay đổi** số đơn, refund, complaints và sự cố tiếp theo.
- Quan sát “số sự cố sau action thấp” không chứng minh detector phát hiện đúng **anomalies sẽ xảy ra nếu không can thiệp**.
- Cần tách **detection label based on independent evidence** khỏi **intervention outcome**.
- Chỉ đạo safety/trust có thể yêu cầu can thiệp ngay, không chờ A/B; do đó causal evaluation phải tuân thủ policy an toàn.

Nếu muốn biết “triage theo B giảm thời gian phát hiện hoặc thiệt hại hay không?”, cân nhắc pilot đối chứng theo partner/market/time nếu cho phép, không làm giảm các biện pháp bắt buộc hoặc trì hoãn hỗ trợ khách.

**Không quy đổi precision 46,67% thành “46,67% cảnh báo đã cứu được tiền”**. Một cảnh báo đúng vẫn có thể đến muộn hoặc không tạo thay đổi có ích.

## 35. Monitoring production: đủ bốn nhóm signal

Một hệ thống anomaly detection cần dashboard ít nhất bốn phần:

| Nhóm | Ví dụ KPI | Trigger xử lý |
| --- | --- | --- |
| **Data health** | Missing events, latency, stale features, source watermark, zero/NULL anomalies | Pause auto actions, fallback rule/human review |
| **Scoring & distribution** | Alert rate, score quantiles, drift by region/partner, model version | Rà soát threshold, calibration, seasonality |
| **Label/review** | Review completion, label lag, positive yield, reviewer disagreement, audit sampling coverage | Mở rộng audit, chặn final estimates nếu nonresponse |
| **Business outcomes** | Confirmed incidents, time-to-action, penalties, missed severity, review hours, complaints | Chỉnh queue/budget, đánh giá safety và cost |

Nếu alert rate bất ngờ giảm từ 10% xuống 1% sau thay schema, **không tuyên bố detector tốt hơn**. Có thể do mất signals, model drift, threshold khác hoặc reporting mismatch. Cần kiểm data-health trước khi diễn giải cost.

## 36. Gates để công bố một chỉ số đánh giá với nhãn hiếm

| Gate | Câu hỏi kiểm | Kết quả khi fail |
| --- | --- | --- |
| **G0 — target** | Một row/partner-day, nhãn có definition và window? | Không công bố classification metrics |
| **G1 — coverage** | Cả A/B chấm đúng 1.000 units cùng snapshot? | Reconcile population và version |
| **G2 — stratification** | \(40+60+20+880=1.000\)? | Chặn đánh giá |
| **G3 — sampling** | \(n_h/N_h\) được xác minh; random draw, no nonresponse? | Không dùng HT/IPW như design-based |
| **G4 — label integrity** | \(\sum n_h=100,\sum k_h=22\); có reviewer guideline? | Không coi labels là gold |
| **G5 — estimator** | Trọng số \(2,2,2,22\); 84 estimated anomalies? | Sửa mẫu số/trọng số |
| **G6 — uncertainty** | Nêu SE/CI/sensitivity, đặc biệt H00? | Tránh ranking tuyệt đối |
| **G7 — cost model** | Review 80k, miss 600k là policy hợp lệ? | Chỉ nói workload, không gọi loss |
| **G8 — deployment** | Budget, daily peaks, latency, safety, rollbacks? | Không auto full rollout |
| **G9 — future monitoring** | Random audit giữ lại sau deploy? | Không biết recall drift |

Đáp ứng gate là **điều kiện kỹ thuật để công bố một estimate có chú thích**, chưa phải đảm bảo model đúng ngoài dữ liệu hoặc sẽ cải thiện kết quả kinh doanh.
## 37. Python/pandas: dựng dữ liệu review **theo tầng** để tái lập

Mã sau chỉ tạo **bảng aggregate hư cấu**, không truy cập nguồn thật. Cần Python 3, NumPy, pandas. Dùng `population_n` để chỉ số đơn vị mỗi tầng, `reviewed_n` là số đã được kiểm tra, `reviewed_positive` là nhãn dương **thực thấy trong mẫu**.

~~~python
import numpy as np
import pandas as pd

strata = pd.DataFrame([
    # stratum, flag_A, flag_B, population N, reviewed n, reviewed positive k
    ("H11", 1, 1,  40, 20, 10),
    ("H10", 1, 0,  60, 30,  6),
    ("H01", 0, 1,  20, 10,  4),
    ("H00", 0, 0, 880, 40,  2),
], columns=[
    "stratum", "flag_A", "flag_B",
    "population_n", "reviewed_n", "reviewed_positive"
])

assert strata["stratum"].is_unique
assert strata["population_n"].sum() == 1_000
assert strata["reviewed_n"].sum() == 100
assert strata["reviewed_positive"].sum() == 22
assert (strata["reviewed_n"] <= strata["population_n"]).all()
assert (strata["reviewed_positive"] <= strata["reviewed_n"]).all()
assert (strata["reviewed_positive"] >= 0).all()
assert strata["flag_A"].isin([0, 1]).all()
assert strata["flag_B"].isin([0, 1]).all()

# Assumption: SRS WITHOUT replacement and completed expert labels
# within EACH stratum. Probability of selection is n_h/N_h.
strata["inclusion_probability"] = (
    strata["reviewed_n"] / strata["population_n"]
)
strata["inverse_probability_weight"] = (
    strata["population_n"] / strata["reviewed_n"]
)
strata["review_positive_rate"] = (
    strata["reviewed_positive"] / strata["reviewed_n"]
)
strata["estimated_positive_total"] = (
    strata["population_n"] * strata["review_positive_rate"]
)
strata["estimated_negative_total"] = (
    strata["population_n"] - strata["estimated_positive_total"]
)

assert np.allclose(
    strata["inverse_probability_weight"], [2,2,2,22]
)
assert np.allclose(
    strata["estimated_positive_total"], [20,12,8,44]
)
assert np.isclose(
    strata["estimated_positive_total"].sum(), 84
)
assert np.isclose(
    strata["estimated_negative_total"].sum(), 916
)
print(strata.to_string(index=False))
~~~

**Không có** phép `fillna(0)` cho nhãn chưa review trong code. `estimated_positive_total` là phép suy rộng theo **sampling design**, không phải đếm 84 labels thật.

## 38. Python: weighted confusion matrices cho A và B

~~~python
def stratified_detector_report(frame, flag_col):
    N = float(frame["population_n"].sum())
    T = float(frame["estimated_positive_total"].sum())
    alert_mask = frame[flag_col].eq(1)

    total_alerts = float(frame.loc[
        alert_mask, "population_n"
    ].sum())
    estimated_tp = float(frame.loc[
        alert_mask, "estimated_positive_total"
    ].sum())

    estimated_fp = total_alerts - estimated_tp
    estimated_fn = T - estimated_tp
    estimated_tn = (N-total_alerts) - estimated_fn

    assert np.isclose(
        estimated_tp+estimated_fp+estimated_fn+estimated_tn, N
    )
    assert estimated_fp >= 0 and estimated_fn >= 0

    def safe_div(a,b):
        return a/b if b > 0 else np.nan

    return {
        "population": N,
        "alerts": total_alerts,
        "alert_rate": safe_div(total_alerts,N),
        "estimated_tp": estimated_tp,
        "estimated_fp": estimated_fp,
        "estimated_fn": estimated_fn,
        "estimated_tn": estimated_tn,
        "estimated_precision": safe_div(estimated_tp,total_alerts),
        "estimated_recall": safe_div(estimated_tp,T),
        "estimated_fpr": safe_div(estimated_fp,N-T),
        "estimated_specificity": safe_div(estimated_tn,N-T),
    }

A = stratified_detector_report(strata,"flag_A")
B = stratified_detector_report(strata,"flag_B")

assert A["alerts"] == 100
assert A["estimated_tp"] == 32
assert A["estimated_fp"] == 68
assert A["estimated_fn"] == 52
assert A["estimated_tn"] == 848
assert np.isclose(A["estimated_precision"], .32)
assert np.isclose(A["estimated_recall"], 32/84)
assert np.isclose(A["estimated_fpr"], 68/916)

assert B["alerts"] == 60
assert B["estimated_tp"] == 28
assert B["estimated_fp"] == 32
assert B["estimated_fn"] == 56
assert B["estimated_tn"] == 884
assert np.isclose(B["estimated_precision"], 28/60)
assert np.isclose(B["estimated_recall"], 28/84)
assert np.isclose(B["estimated_fpr"], 32/916)

naive_review_recall_A = 16/22
naive_review_recall_B = 14/22
assert np.isclose(naive_review_recall_A,.7272727272727273)
assert np.isclose(naive_review_recall_B,.6363636363636364)
assert naive_review_recall_A > A["estimated_recall"]
assert naive_review_recall_B > B["estimated_recall"]

print("Model A (weighted):",A)
print("Model B (weighted):",B)
print("Naive recall from reviewed positives (BIASED):",
      naive_review_recall_A,naive_review_recall_B)
~~~

**Precision thô của reviewed alerts tình cờ trùng ở ca này** vì tất cả alert-containing strata có inclusion probability 0,5. Không viết code giả định điều đó luôn đúng cho mọi review campaign.

## 39. Python: estimate phương sai HT, Wilson và paired difference

~~~python
# Formula for stratified simple random sample without replacement.
# Binary sample variance s^2 = (n/(n-1))*p*(1-p).
strata["sampling_fraction"] = (
    strata["reviewed_n"]/strata["population_n"]
)
p = strata["review_positive_rate"]
n = strata["reviewed_n"]
N = strata["population_n"]

assert (n > 1).all()
strata["binary_sample_variance"] = (
    (n/(n-1))*p*(1-p)
)
strata["estimated_variance_of_population_positive_total"] = (
    N**2*(1-n/N)*strata["binary_sample_variance"]/n
)

var_total = float(
    strata["estimated_variance_of_population_positive_total"].sum()
)
se_total = np.sqrt(var_total)

assert np.isclose(var_total,926.0983759132578)
assert np.isclose(se_total,30.4318644830)

# Paired model difference TP_A-TP_B:
# common H11 cancels, difference = T_H10 - T_H01.
s = strata.set_index("stratum")
difference_tp = (
    s.loc["H10","estimated_positive_total"]
    -s.loc["H01","estimated_positive_total"]
)
var_difference = (
    s.loc["H10","estimated_variance_of_population_positive_total"]
    +s.loc["H01","estimated_variance_of_population_positive_total"]
)
assert difference_tp == 4
assert np.isclose(var_difference,15.2643678161)
assert np.isclose(np.sqrt(var_difference),3.906964015)

# Wilson interval as a one-stratum SRS/binomial approximation only.
def wilson_interval(k,n,z=1.96):
    p = k/n
    den = 1+z*z/n
    center = (p+z*z/(2*n))/den
    half = z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return center-half,center+half

h00_lower,h00_upper = wilson_interval(2,40)
assert np.isclose(h00_lower,.0138203771461)
assert np.isclose(h00_upper,.1650417081793)

print("Estimated total positives:",s["estimated_positive_total"].sum())
print("SE of HT total (NOT SE of recall):",se_total)
print("Estimated TP difference A-B:",difference_tp)
print("SE difference with SRS assumptions:",np.sqrt(var_difference))
print("H00 Wilson only (NOT overall recall CI):",
      h00_lower,h00_upper)
~~~

**Chú ý uncertainty:** `wilson_interval(2,40)` không hiệu chỉnh đầy đủ finite population, dependence theo partner hay label noise; **không** đưa khoảng đó lên dashboard dưới nhãn “CI 95% của recall”. Với sample nhỏ, ratio estimate và rare labels, nên dùng survey-statistics method, replicate-weight bootstrap hoặc Bayesian sensitivity có mô hình được biện minh.

## 40. Python: sensitivity H00 và bảng chi phí A/B

~~~python
# This is a sensitivity calculation, NOT a confidence interval.
rows = []
for assumed_h00_rate in [0.00,0.05,0.10]:
    total_estimated_positive = 40 + 880*assumed_h00_rate
    rows.append({
        "h00_assumed_rate": assumed_h00_rate,
        "estimated_total_positive": total_estimated_positive,
        "A_recall_scenario": 32/total_estimated_positive,
        "B_recall_scenario": 28/total_estimated_positive,
    })
sensitivity = pd.DataFrame(rows)
assert sensitivity["estimated_total_positive"].tolist() == [
    40,84,128
]
assert np.allclose(
    sensitivity["A_recall_scenario"],
    [32/40,32/84,32/128]
)
assert np.allclose(
    sensitivity["B_recall_scenario"],
    [28/40,28/84,28/128]
)

C_REVIEW = 80_000
C_MISS_BASE = 600_000

def modeled_loss(estimated_result, miss_cost):
    return (
        C_REVIEW*estimated_result["alerts"]
        +miss_cost*estimated_result["estimated_fn"]
    )

base_A = modeled_loss(A,C_MISS_BASE)
base_B = modeled_loss(B,C_MISS_BASE)
expensive_miss_A = modeled_loss(A,1_000_000)
expensive_miss_B = modeled_loss(B,1_000_000)

assert base_A == 39_200_000
assert base_B == 38_400_000
assert expensive_miss_A == 60_000_000
assert expensive_miss_B == 60_800_000

crossover_missed_cost = 10*C_REVIEW
assert crossover_missed_cost == 800_000

print(sensitivity)
print({
    "A_base_modeled_loss_vnd":base_A,
    "B_base_modeled_loss_vnd":base_B,
    "A_miss1m_modeled_loss_vnd":expensive_miss_A,
    "B_miss1m_modeled_loss_vnd":expensive_miss_B,
    "break_even_missed_cost_vnd":crossover_missed_cost,
})
~~~

**Kết quả chi phí là model-based**, không phải chi phí xử lý incident thực tế. Nếu alert đúng nhưng không thể ngăn hậu quả, công thức `C_miss*FN` không đo giá trị phòng tránh; cần thẩm định với Operations/Finance và dữ liệu intervention.

## 41. Python: kiểm định bất biến nguồn và dựng report-ready table

~~~python
# All model assessment must share exactly one population and one review panel.
assert set(strata["stratum"]) == {"H11","H10","H01","H00"}
assert strata["population_n"].sum() == 1_000
assert strata["reviewed_n"].sum() == 100
assert strata["reviewed_positive"].sum() == 22
assert (strata["inclusion_probability"] > 0).all()
assert (strata["inclusion_probability"] <= 1).all()
assert np.isclose(
    (strata["reviewed_n"]
     *strata["inverse_probability_weight"]).sum(),
    1_000
)
assert np.isclose(
    strata["estimated_positive_total"].sum()
    +strata["estimated_negative_total"].sum(),
    1_000
)

summary = pd.DataFrame({
    "metric": [
        "population", "alerts", "alert_rate",
        "estimated_tp", "estimated_fp",
        "estimated_fn", "estimated_tn",
        "estimated_precision", "estimated_recall",
        "estimated_fpr", "modeled_loss_vnd"
    ],
    "detector_A": [
        1_000,A["alerts"],A["alert_rate"],
        A["estimated_tp"],A["estimated_fp"],
        A["estimated_fn"],A["estimated_tn"],
        A["estimated_precision"],A["estimated_recall"],
        A["estimated_fpr"],base_A
    ],
    "detector_B": [
        1_000,B["alerts"],B["alert_rate"],
        B["estimated_tp"],B["estimated_fp"],
        B["estimated_fn"],B["estimated_tn"],
        B["estimated_precision"],B["estimated_recall"],
        B["estimated_fpr"],base_B
    ]
})
print(summary.to_string(index=False))
~~~

Bảng báo cáo cần kèm `label_sampling_version`, `annotation_guideline_version`, `review_completed`, `label_as_of`, `model_versions`, và chú thích **estimated metrics, not census labels**.

## 42. R (base R): weighted metrics độc lập với Python

~~~r
s <- data.frame(
  stratum=c("H11","H10","H01","H00"),
  A=c(1,1,0,0),
  B=c(1,0,1,0),
  N=c(40,60,20,880),
  n=c(20,30,10,40),
  k=c(10,6,4,2),
  stringsAsFactors=FALSE
)
stopifnot(
  sum(s$N)==1000,
  sum(s$n)==100,
  sum(s$k)==22,
  all(s$n>0),all(s$n<=s$N),all(s$k<=s$n)
)

s$weight <- s$N/s$n
s$p <- s$k/s$n
s$estimated_positive <- s$N*s$p
stopifnot(
  isTRUE(all.equal(s$weight,c(2,2,2,22))),
  isTRUE(all.equal(s$estimated_positive,c(20,12,8,44))),
  sum(s$estimated_positive)==84
)

eval_model <- function(flag) {
  selected <- flag==1
  n_alert <- sum(s$N[selected])
  tp <- sum(s$estimated_positive[selected])
  fp <- n_alert-tp
  total_p <- sum(s$estimated_positive)
  fn <- total_p-tp
  tn <- sum(s$N)-n_alert-fn
  c(
    alerts=n_alert,tp=tp,fp=fp,fn=fn,tn=tn,
    precision=tp/n_alert,
    recall=tp/total_p,
    fpr=fp/(sum(s$N)-total_p)
  )
}
a <- eval_model(s$A)
b <- eval_model(s$B)
stopifnot(
  a["alerts"]==100,a["tp"]==32,a["fp"]==68,
  a["fn"]==52,a["tn"]==848,
  b["alerts"]==60,b["tp"]==28,b["fp"]==32,
  b["fn"]==56,b["tn"]==884,
  isTRUE(all.equal(a["recall"],32/84)),
  isTRUE(all.equal(b["recall"],28/84))
)
print(s)
print(rbind(A=a,B=b))
~~~

Trong R, `NA` của 900 trường hợp **chưa review** không xuất hiện ở `s` vì bảng này chỉ chứa **số nhãn đã review từng tầng**. Không gán `k=0` cho phần dân số còn lại; trọng số xử lý tính đại diện theo sampling design.

## 43. R: phương sai, sensitivity và modeled cost

~~~r
stopifnot(all(s$n>1))
sample_var_binary <- (
  s$n/(s$n-1)*s$p*(1-s$p)
)
var_by_stratum <- (
  s$N^2*(1-s$n/s$N)*sample_var_binary/s$n
)
names(var_by_stratum) <- s$stratum
total_var <- sum(var_by_stratum)
se_total <- sqrt(total_var)
paired_var <- sum(var_by_stratum[c("H10","H01")])
paired_se <- sqrt(paired_var)

stopifnot(
  isTRUE(all.equal(total_var,926.0983759133)),
  isTRUE(all.equal(se_total,30.4318644830)),
  isTRUE(all.equal(paired_var,15.2643678161,tolerance=1e-9))
)

scenarios_h00 <- c(0,.05,.10)
Tscenario <- 40+880*scenarios_h00
recallA <- 32/Tscenario
recallB <- 28/Tscenario

cost <- function(M,review_cost=80000,miss_cost=600000) {
  unname(M["alerts"]*review_cost+M["fn"]*miss_cost)
}
stopifnot(
  cost(a)==39200000,cost(b)==38400000,
  cost(a,miss_cost=1000000)==60000000,
  cost(b,miss_cost=1000000)==60800000,
  10*80000==800000
)
print(data.frame(h00_rate=scenarios_h00,
                 total_positive=Tscenario,
                 recallA=recallA,recallB=recallB))
print(c(
  HT_total_positive_SE=se_total,
  paired_TP_difference_SE=paired_se,
  A_modeled_cost=cost(a),
  B_modeled_cost=cost(b)
))
~~~

**Tham số `tolerance` trong `all.equal` chỉ phục vụ đối soát floating-point.** Vẫn cần CI/uncertainty chuyên biệt cho ratio estimates, chứ không lấy SE tổng số rồi gắn cho recall.
## 44. PostgreSQL: tái lập confusion matrices với **cùng một bảng tầng**

Truy vấn này **tự chạy bằng `VALUES`**, không yêu cầu bảng production. Mỗi dòng là một tầng decision A/B và kết quả review mẫu có nhãn. `::numeric` giúp tránh chia nguyên làm tròn.

~~~sql
WITH audit_strata (
    stratum, flag_a, flag_b,
    population_n, reviewed_n, reviewed_positive
) AS (
    VALUES
      ('H11',1,1, 40,20,10),
      ('H10',1,0, 60,30, 6),
      ('H01',0,1, 20,10, 4),
      ('H00',0,0,880,40, 2)
),
estimated AS (
    SELECT
      stratum, flag_a, flag_b,
      population_n, reviewed_n, reviewed_positive,
      population_n::numeric / reviewed_n
        AS inverse_probability_weight,
      population_n::numeric * reviewed_positive / reviewed_n
        AS estimated_positive_total
    FROM audit_strata
    WHERE reviewed_n > 0 AND reviewed_n <= population_n
      AND reviewed_positive BETWEEN 0 AND reviewed_n
),
expanded AS (
    SELECT
      d.model_id, d.is_alert,
      e.population_n,e.estimated_positive_total
    FROM estimated AS e
    CROSS JOIN LATERAL (
      VALUES ('A',e.flag_a),('B',e.flag_b)
    ) AS d(model_id,is_alert)
),
agg AS (
    SELECT
      model_id,
      SUM(population_n) AS population_n,
      SUM(population_n) FILTER (WHERE is_alert=1) AS alerts,
      SUM(estimated_positive_total) AS est_total_positive,
      SUM(estimated_positive_total)
          FILTER (WHERE is_alert=1) AS est_tp
    FROM expanded
    GROUP BY model_id
),
metrics AS (
    SELECT
      model_id,population_n,alerts,est_total_positive,est_tp,
      alerts - est_tp AS est_fp,
      est_total_positive - est_tp AS est_fn,
      (population_n-alerts) - (est_total_positive-est_tp)
        AS est_tn
    FROM agg
)
SELECT
  model_id,alerts,
  est_tp,est_fp,est_fn,est_tn,
  ROUND(100.0*alerts/NULLIF(population_n,0),2)
    AS alert_rate_pct,
  ROUND(100.0*est_tp/NULLIF(alerts,0),2)
    AS estimated_precision_pct,
  ROUND(100.0*est_tp/NULLIF(est_total_positive,0),2)
    AS estimated_recall_pct,
  ROUND(100.0*est_fp/
    NULLIF(population_n-est_total_positive,0),2)
    AS estimated_fpr_pct,
  80000::numeric*alerts + 600000::numeric*est_fn
    AS modeled_loss_vnd
FROM metrics
ORDER BY model_id;
~~~

Kết quả cần nhận được:

| Model | Alerts | Est. TP | Est. FP | Est. FN | Est. TN | Precision | Recall | Modeled cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | 100 | 32 | 68 | 52 | 848 | **32,00%** | **38,10%** | **39.200.000 VND** |
| **B** | 60 | 28 | 32 | 56 | 884 | **46,67%** | **33,33%** | **38.400.000 VND** |

**Điểm SQL quan trọng:** `estimated_positive_total` được tính **trước khi expand A/B**, và mỗi model cộng cùng 1.000 population units. Nếu join raw review records sang nhiều versions của detector hoặc nhiều support tickets, mẫu có thể bị nhân nhãn; phải giữ đúng `partner_id × date × model_version × sampling_campaign`.

## 45. PostgreSQL: kiểm variance của tổng HT và kiểm tương quan A/B

~~~sql
WITH sample (
    stratum, population_n, reviewed_n, positive_n
) AS (
    VALUES
      ('H11', 40::numeric,20::numeric,10::numeric),
      ('H10', 60::numeric,30::numeric, 6::numeric),
      ('H01', 20::numeric,10::numeric, 4::numeric),
      ('H00',880::numeric,40::numeric, 2::numeric)
),
rates AS (
    SELECT
      stratum,population_n,reviewed_n,
      positive_n/reviewed_n AS p,
      population_n/reviewed_n AS weight
    FROM sample
),
variances AS (
    SELECT
      stratum,
      population_n*p AS estimated_positive_total,
      POWER(population_n,2)
      *(1-reviewed_n/population_n)
      *(reviewed_n/(reviewed_n-1))*p*(1-p)
      /reviewed_n AS variance_contribution
    FROM rates
)
SELECT
    stratum,
    ROUND(estimated_positive_total,2) AS estimated_positives,
    ROUND(variance_contribution,2) AS variance_contribution,
    ROUND(
      SUM(variance_contribution) OVER (),2
    ) AS variance_total_ht,
    ROUND(
      SQRT(SUM(variance_contribution) OVER ()),2
    ) AS se_total_ht
FROM variances
ORDER BY stratum;
~~~

Đầu ra variance contributions xấp xỉ **H11=10,53; H10=9,93; H01=5,33; H00=900,31**, tổng **926,10**, \(\mathrm{SE}\approx30,43\).

**Không dùng `SE=30,43` trực tiếp làm SE cho một tỷ lệ recall**. Ratio TP/total positive đòi hỏi covariance/tỷ số estimator và cách lấy mẫu. Cũng không coi partner-days độc lập nếu một partner xuất hiện nhiều ngày và nhãn có tương quan.

## 46. Đề xuất schema và kiểm uniqueness nếu áp dụng vào pipeline

Các bảng dưới đây **chỉ là thiết kế gợi ý, không khẳng định đang tồn tại**:

| Bảng | Grain đề xuất | Trường bắt buộc |
| --- | --- | --- |
| `partner_day_population` | `partner_id × date_local × snapshot_version` | Eligibility, source completeness, region |
| `frozen_anomaly_predictions` | `partner_day_key × detector_version` | Score, flag, scored_at, feature_as_of |
| `review_sampling_plan` | `campaign_id × stratum` | \(N_h,n_h,\pi_h\), random seed, selection rule |
| `selected_review_items` | `campaign_id × partner_day_key` | Stratum, selection reason, inclusion probability |
| `review_labels` | `review_id × label_version` | Y/null, reviewer, adjudication, label_as_of |
| `verified_incident_evidence` | `incident_id` | Source, event time, maturity, severity |
| `alerts_and_actions` | `alert_id` | Detector, queue priority, notified_at, resolved_at |
| `actual_incremental_costs` | `cost_item_id` | Currency, amount, reversals, ledger match |

**QA logic phải có trước estimator:**

1. Có **1.000 unique partner-day keys** trên đúng window/snapshot.
2. Mỗi key có đúng một `flag_A`, `flag_B` thuộc \(\{0,1\}\) và model version xác định.
3. Strata tổng **40/60/20/880** không trùng nhau.
4. Review sample n=**20/30/10/40**, không có review nonresponse chưa xử lý.
5. Không một item ở hai strata, không duplicate `review_id` hoặc label final versions.
6. Tất cả labels `Y\in\{0,1\}` của 100 reviews có evidence; **900 unreviewed = NULL**.
7. `inclusion_probability` đúng theo sampling design và **khác 0** cho các strata cần suy rộng.
8. Candidate model scores đã **frozen trước khi có label**, không học lại từ 100 final reviews.
9. Timezone, alert-time, review delay và maturity nhất quán.
10. Tất cả \(N_h\) và \(k_h\) được tính trên **cùng cohort và label definition**.

Một SQL query từ schema thật thường phức tạp hơn ví dụ `VALUES`; điều quan trọng là **không nhân bản nhãn khi join** và giữ `sampling_campaign_id`, `model_version`, `data_as_of` để có thể tái lập.

## 47. Mẫu memo cho Product, Data, Operations và Trust

> **Mục tiêu:** Đánh giá hai detector cảnh báo partner-day có sự cố cần xem xét khi năng lực gán nhãn còn hạn chế.  
> **Scope:** 1.000 partner-days hợp lệ trong 01–10/11/2026 theo giờ Việt Nam, A và B chấm cùng population; 100 cases được review **ngẫu nhiên theo bốn tầng A/B**. Tất cả dữ liệu và chi phí đều **hư cấu**.  
> **Dữ kiện chắc chắn:** A tạo **100 alerts**, B tạo **60**; 40 cùng báo; 100 trường hợp review có **22 positive labels**. Không xem 900 unreviewed là normal.  
> **Ước lượng có trọng số:** Số anomalies toàn population \(\widehat T=84\); A TP32, FP68, FN52, precision **32,00%**, recall **38,10%**; B TP28, FP32, FN56, precision **46,67%**, recall **33,33%**. **Những ô confusion matrix là estimates, không phải census nhãn thật.**  
> **Bất định:** H00 có 880 cases nhưng chỉ 40 reviewed/2 positive; chỉ riêng tầng đó có weight22 và variance đóng góp lớn. Chênh estimated TP A−B **4** có SE đơn giản khoảng **3,91**; chưa đủ tin cậy để công bố model A phát hiện tốt hơn.  
> **Cost giả định:** Review 80.000 VND/alert, missed incident 600.000 VND → modeled loss A **39,2m**, B **38,4m**; chênh 0,8m nhỏ hơn uncertainty minh họa. Nếu miss penalty thành 1m, ranking đổi: A **60,0m** vs B **60,8m**. Không ghi các modeled differences là realized saving.  
> **Khuyến nghị:** B có review workload thấp hơn và point precision cao hơn nên có thể là **ứng viên triage theo budget**, nhưng cần tăng **random audit nonalerts** và đánh giá nhóm disagreement H10/H01 để giảm uncertainty. Kiểm label quality, drift, latency, cost policy, safety, và giữ một future holdout được đánh giá độc lập.  
> **Quyết định:** Chưa nên rollout tự động rộng hoặc trừng phạt đối tác chỉ từ score. Dùng review/human oversight với audit trail, ngân sách và fallback khi dữ liệu kém; lập kế hoạch đo actual outcomes và Finance costs sau pilot.

### Thông điệp cho lãnh đạo

**“Với nhãn chỉ có từ mẫu được kiểm tra lệch theo cảnh báo, precision và recall phải được ước lượng theo thiết kế lấy mẫu; không thể coi các trường hợp chưa được kiểm tra là bình thường hay gọi mức tiết kiệm mô phỏng là lợi ích thực.”**

## 48. Danh sách sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chưa review ⇒ negative | 900 cases unknown, không phải 900 TN | Giữ `label=NULL` |
| 22/100 là prevalence population | Oversample flags | HT/IPW với strata và design |
| A recall là 16/22 | Reviewed positive sample lệch | Ước lượng cả FN từ nonalerts |
| B precision=14/30 nên luôn không cần weighting | Trong ca trùng do \(\pi=0,5\) cho flags | Kiểm sampling rate theo score/stratum |
| 84 bất thường “đã tìm ra” | Chỉ 22 positives được quan sát | Ghi **estimated 84** |
| H00 review ít nhưng bỏ khỏi analysis | H00=88% population | Random audit + uncertainty |
| Dùng ROC-AUC từ 4 dòng binary flags | Không có scores/rank và nhãn đủ | Thu thập score + probability sample |
| Chọn threshold trên final test | Optimistic evaluation | Tune validation, test future |
| Chỉ review top-score rồi báo recall | Missing non-top positives | Random audit toàn score bands |
| So A/B từ hai thời kỳ khác | Population/seasonality khác | Paired same cohort snapshot |
| Gắn labels từ model cũ làm oracle | Circular labeling | Independent adjudication |
| Đồng nhất outlier với gian lận | Seasonal spike có thể hợp lệ | Business evidence + human review |
| Review flag-aware thiếu blinding | Confirmation bias | Mask scores/model flags khi có thể |
| Giữ `PENDING` là âm | Nhãn chưa mature | Version + wait/evidence audit |
| Dùng synthetic injection như real recall | Synthetic coverage hẹp | Stress test riêng và real labels |
| Dùng PU với unknown=0 | Sai PU mechanism | Explicit label selection assumptions |
| Tin 0,8m modeled cost difference chắc chắn | Uncertainty TP/cost lớn | Cost sensitivity + CI/pilot |
| Dùng review 80k cho mọi category thật | Review difficulty/critical severity khác | Cost by type/segment |
| B đạt tổng 60 alerts nên đáp ứng 8/day | Chưa có daily peaks | Monitor per-shift arrivals |
| Chỉ đo precision, không latency | Alert đúng nhưng đến muộn | Time-to-alert/time-to-action |
| Report 100% precision trên vài cases | Sample size nhỏ | CI + volume |
| A có alert rate cao nên “giỏi hơn” | Có thể tăng FP | Evaluate workload, precision, recall |
| A/B cùng miss H00 nhưng overlap đẹp | Agreement không đo missing incidents | Audit H00 |
| Đếm nhiều alerts cho một sự cố làm nhiều TP | Wrong grain | Incident dedup, severity policy |
| Chỉ tối ưu expected VND, bỏ safety | Severe harm không bù bằng tiền | Trust/safety hard constraints |
| Raw join labels×tickets×alerts | Nhân số cases/review cost | Aggregate đúng key/version |
| Không lưu inclusion probability | Không thể suy trọng số đáng tin | Versioned sampling plan |
| Dùng một sample final cho train | Data leakage/optimism | Freeze final review panel |
| Thay nhãn âm lịch sử mà không version | Không tái lập report | Label restatement log |
## 49. Bài tập thực hành: đánh giá khi nhãn bất thường còn hạn chế

**Dữ kiện duy nhất:** Dùng đúng ca 1.000 partner-days và bốn tầng đã nêu ở mục 5–6: H11 \((N=40,n=20,k=10)\), H10 \((60,30,6)\), H01 \((20,10,4)\), H00 \((880,40,2)\). Hai detector A/B chạy trên **cùng 1.000 đơn vị**. \(N\) là số units trong population, \(n\) đã review, \(k\) nhãn dương đã review. Tất cả là dữ liệu hư cấu. Với bài chi phí, dùng review **80.000 VND/alert**, miss **600.000 VND/anomaly** trừ khi nói khác. **Hãy tự giải trước khi xem mục 50.**

### A. Khái niệm, nhãn và thiết kế lấy mẫu

1. Đơn vị phân tích ở đây là gì? Có thể đếm một đối tác xuất hiện nhiều ngày như một đơn vị duy nhất không?
2. Tại sao một điểm dữ liệu không nằm trong review panel không được gán nhãn `Y=0`?
3. Phân biệt *statistical outlier* và *verified actionable anomaly* trong marketplace thuê tài sản.
4. Tính tổng population \(N\), tổng review sample \(n\) và số nhãn dương đã quan sát \(k\).
5. Có bao nhiêu units chỉ A cảnh báo, chỉ B cảnh báo, cả hai cảnh báo và không detector nào cảnh báo?
6. Tính tổng alerts và alert rate của A và B. Các chỉ số này có cần labels không?
7. Trong review sample, số nhãn dương 22/100 cho tỷ lệ bao nhiêu? Đây có tự là prevalence của population không?
8. Tại sao \(\pi\) trong H00 thấp hơn nhiều so với H11/H10/H01 gây verification bias?
9. Liệt kê ít nhất bốn điều kiện để dùng \(w_h=N_h/n_h\) suy rộng từ review sample.
10. Nếu nhân viên chọn thủ công 40 H00 có scores cao nhất thay vì random, liệu \(2/40\) còn là ước lượng không chệch cho H00 không?

### B. Trọng số, confusion matrices, precision/recall

11. Tính \(\pi_h\) và \(w_h\) của từng tầng.
12. Tính tỷ lệ nhãn dương trong mỗi tầng H11/H10/H01/H00.
13. Suy rộng số bất thường của mỗi tầng bằng \(N_h k_h/n_h\).
14. Tính tổng số bất thường population được ước lượng và prevalence.
15. Tính số bất thường **đã được xác nhận trực tiếp** và số ước lượng đã suy rộng; chúng khác nhau thế nào?
16. Tính \(\widehat{\mathrm{TP}}_A\) và \(\widehat{\mathrm{FP}}_A\).
17. Tính \(\widehat{\mathrm{FN}}_A\) và \(\widehat{\mathrm{TN}}_A\).
18. Tính precision và recall ước lượng của A.
19. Tính FPR và specificity ước lượng của A.
20. Tính TP, FP, FN, TN ước lượng của B.
21. Tính precision, recall, FPR của B.
22. Nếu lấy recall của A trong review sample bằng \(16/22\), kết quả bao nhiêu và vì sao gây hiểu sai?
23. Tương tự, raw reviewed recall của B \(14/22\) là bao nhiêu và khác weighted recall thế nào?
24. Vì sao precision thô của alerts được review lại trùng weighted precision của A/B ở **chính ca này**? Có được suy rộng quy luật ấy không?
25. Viết ba câu so A và B, nêu rõ **alert workload, precision, recall và sự chưa chắc chắn**.

### C. Độ bất định, threshold, nguồn nhãn

26. H00 chiếm bao nhiêu phần trăm population, có bao nhiêu positives observed và ước lượng bao nhiêu population positives?
27. Tính variance đóng góp của H00 theo công thức SRS trong mục 14 (hoặc đọc bảng đối chiếu), và mô tả vì sao nó chi phối uncertainty.
28. Tổng phương sai ước lượng **926,10** cho SE của total positive là bao nhiêu? SE này có tự là SE recall không?
29. Phân tích sensitivity: nếu prevalence H00 lần lượt là 0%, 5%, 10% trong khi ba tầng khác giữ nguyên, tổng positives và recall A/B là bao nhiêu?
30. Chênh TP A−B có phần đóng góp của những tầng nào? Tính chênh điểm và SE đơn giản của nó.
31. Tính Jaccard overlap của tập alerts A và B; có thể suy detector nào tốt hơn chỉ từ Jaccard không?
32. Với ngân sách review 80 alerts **trong cả kỳ**, A và B có đáp ứng không? Có thể đảm bảo budget mỗi ngày từ những tổng này không?
33. Có thể tính `precision@80` và `PR-AUC` từ chỉ bảng H11/H10/H01/H00 không? Cần thêm dữ liệu gì?
34. Một hệ thống dùng synthetic injected anomalies phát hiện 95/100 cases thử: có thể công bố real-world recall 95% không?
35. Tại sao ticket hoặc chargeback từ một hệ thống alert cũ có thể là weak label gây circular evaluation?
36. Vì sao `PU` không có nghĩa có thể `fillna(0)` cho tất cả unlabeled units?

### D. Chi phí, vận hành và ra quyết định

37. Viết công thức modeled loss \(L=C_r\cdot alerts+C_m\cdot estimated\ FN\).
38. Tính modeled loss A và B ở \(C_r=80k\), \(C_m=600k\). Chênh bao nhiêu?
39. Nếu \(C_m\) tăng thành **1m VND**, modeled loss A/B là bao nhiêu? Chính sách nào rẻ hơn trên point estimates?
40. Tìm ngưỡng \(C_m/C_r\) khiến A và B hòa cost trong ca.
41. Chênh TP khoảng **4** có SE đơn giản **3,91**. Vì sao không thể tuyên bố A chắc chắn bắt thêm 4 sự cố thật?
42. Nếu model alert rồi nhân viên can thiệp ngăn được incident, vì sao gán nhãn bằng **outcome sau can thiệp** có thể làm lệch đánh giá?
43. Đề xuất cách chia **operational alert review** và **probability-based random audit** trong rollout tiếp theo.
44. Nêu bốn data-quality gates và ít nhất ba safety/operations guardrails trước khi tự động xử lý alerts.
45. Viết memo **150–220 từ** cho Product/Operations/Trust: phương án A/B, số liệu có trọng số, uncertainty, chi phí và kế hoạch kiểm chứng; không được gọi estimated benefits là realized savings.

## 50. Tự đối chiếu 45 bài tập

1. **`partner_id × local_service_date`** đủ điều kiện. Một partner xuất hiện nhiều ngày có thể tạo nhiều partner-days; không tự gộp thành một đơn vị. Cần lưu tính tương quan qua ngày nếu phân tích uncertainty rộng hơn.
2. **Chưa review = unknown**, khác với đã review đầy đủ và không thấy incident. Gán 0 sẽ tạo âm giả, hạ prevalence/recall.
3. Outlier là điểm lệch phân phối/score; actionable anomaly là sự cố có bằng chứng cần điều tra theo policy. Nhu cầu tăng do campaign có thể là outlier nhưng không là hành vi sai.
4. Population **1.000**, reviewed **100**, positives observed **22**; negatives trong sample **78**.
5. Chỉ A **60**, chỉ B **20**, cả hai **40**, không ai **880**.
6. A **100 alerts → 10,00%**; B **60 alerts → 6,00%**. Chỉ cần flags toàn population, không cần nhãn.
7. \(22/100=\boxed{22,00\%}\), chỉ là reviewed-sample positive share; **không** là prevalence population do oversample alerts.
8. H00 \(\pi=40/880\approx4,55\%\), các tầng có alert \(\pi=50\%\), nên 100 reviews có tỷ trọng cảnh báo cao hơn population.
9. Có population/strata size chính xác; random sampling trong tầng với known \(\pi>0\); không review nonresponse có hệ thống chưa điều chỉnh; nhãn nhất quán/blinded/mature; tất cả units cùng cohort/snapshot và không duplicate.
10. **Không.** Khi chọn thủ công score cao bên trong H00, inclusion probability không đồng đều/không biết; \(\hat p_{00}=2/40\) không đại diện 880 units trừ khi mô hình selection được biện minh riêng.
11. H11: \(\pi=20/40=50\%,w=2\); H10: \(30/60=50\%,w=2\); H01: \(10/20=50\%,w=2\); H00: \(40/880\approx4,55\%,w=22\).
12. \(\hat p_{11}=10/20=50\%\), \(\hat p_{10}=6/30=20\%\), \(\hat p_{01}=4/10=40\%\), \(\hat p_{00}=2/40=5\%\).
13. H11 \(40(10/20)=\boxed{20}\); H10 \(60(6/30)=\boxed{12}\); H01 \(20(4/10)=\boxed{8}\); H00 \(880(2/40)=\boxed{44}\) **ước lượng**.
14. \(20+12+8+44=\boxed{84}\), prevalence \(84/1.000=\boxed{8,40\%}\), đều là **điểm ước lượng**.
15. Có **22 positive labels trực tiếp** từ 100 reviews; **84** là total positive **estimated** trong population 1.000 bằng weighted expansion, không phải 84 hồ sơ verified.
16. A flag H11+H10 → TP \(20+12=\boxed{32}\), FP \(100-32=\boxed{68}\).
17. FN \(84-32=\boxed{52}\); TN \(900-52=\boxed{848}\).
18. Precision \(32/100=\boxed{32,00\%}\); recall \(32/84\approx\boxed{38,10\%}\).
19. FPR \(68/916\approx\boxed{7,42\%}\); specificity \(848/916\approx\boxed{92,58\%}\).
20. B TP \(20+8=\boxed{28}\), FP \(60-28=\boxed{32}\), FN \(84-28=\boxed{56}\), TN \(940-56=\boxed{884}\).
21. Precision \(28/60\approx\boxed{46,67\%}\), recall \(28/84\approx\boxed{33,33\%}\), FPR \(32/916\approx\boxed{3,49\%}\).
22. \(16/22=\boxed{72,73\%}\) trong **review sample**; sai khi gọi population recall vì H00 review rất ít và positives bị bỏ sót không đại diện.
23. \(14/22=\boxed{63,64\%}\), trong khi weighted B recall \(28/84\approx\boxed{33,33\%}\). Tỷ lệ thô là selection-biased.
24. Ba tầng có alerts H11/H10/H01 đều được review **50%**, nên sampled-alert set đại diện cho alert population trong từng model. A \(16/50=32\%\); B \(14/30=46,67\%\). Nếu sample chỉ top scores hoặc \(\pi_h\) không đều, cần weighting và uncertainty.
25. Ví dụ: **A cảnh báo 100 units, B 60; B có estimated precision cao hơn (46,67% vs 32%), nhưng estimated recall thấp hơn (33,33% vs 38,10%). Đây là ước lượng từ 100 reviews, uncertainty lớn nên chưa có winner chắc chắn.**
26. H00 \(880/1000=\boxed{88\%}\), có **2 positives đã review/40**, được suy rộng thành **44 estimated positives**.
27. Với \(N=880,n=40,p=0,05\), variance contribution xấp xỉ **900,31** trên tổng **926,10**; weight22 khuếch đại uncertainty vì review fraction thấp.
28. \(\sqrt{926,10}\approx\boxed{30,43}\) estimated positives; đây là **SE total positive HT**, không phải SE recall ratio.
29. H00=0%: T40, A recall **80%**, B **70%**. H00=5%: T84, A **38,10%**, B **33,33%**. H00=10%: T128, A **25,00%**, B **21,88%**. Đây là **sensitivity scenarios**, không phải CI.
30. \(\mathrm{TP}_A-\mathrm{TP}_B=\widehat T_{10}-\widehat T_{01}=12-8=\boxed{4}\); \(\mathrm{SE}\approx\sqrt{9,93+5,33}=\boxed{3,91}\) theo SRS giả định.
31. \(40/(100+60-40)=40/120=\boxed{33,33\%}\); chỉ overlap, không biết correctness của các trường hợp cả hai miss.
32. A=100 **vượt budget80 là 20**, B=60 **nằm trong budget và còn 20**; không đảm bảo per-day budget vì không có phân phối alert counts hằng ngày.
33. **Không**. Cần score/ranking, nhãn review đủ top K hoặc sampling/evaluation phù hợp, và coverage trên vùng score thấp. Bốn tầng binary không có thứ tự score hay PR curve.
34. **Không.** 95% chỉ là tỷ lệ phát hiện **những kiểu anomaly do người tạo** trong stress test; không phải real-world recall của mọi kiểu sự cố.
35. Nếu hệ thống cũ gây việc mở ticket, dataset tickets thiên về cases nó báo; classifier mới gần rules cũ sẽ “đúng” theo label proxy nhưng vẫn bỏ sót sự cố không tạo ticket.
36. PU có positive và unlabeled; `unlabeled` không là negative. Cần mô hình cơ chế selection và assumptions SCAR/SAR nếu dùng estimator PU.
37. \(\boxed{L(M)=C_r\cdot\mathrm{Alerts}_M+C_m\cdot\widehat{\mathrm{FN}}_M}\) theo linear cost assumptions; không tự đo realized saving.
38. A \(100(80k)+52(600k)=\boxed{39.200.000}\); B \(60(80k)+56(600k)=\boxed{38.400.000}\). B **thấp hơn 800.000 VND** trên point estimates, nhưng uncertainty lớn.
39. A \(8m+52m=\boxed{60.000.000}\); B \(4,8m+56m=\boxed{60.800.000}\). A **thấp hơn 800.000 VND** trên point estimates.
40. \(40C_r-4C_m=0\Rightarrow C_m/C_r=\boxed{10}\); với \(C_r=80k\), break-even \(C_m=800k\).
41. TP+4 là **estimated**, SE khoảng 3,91, cộng ảnh hưởng reviewer error, partner clustering và label lag; chưa chắc chênh >0 trong population.
42. Intervention có thể **ngăn** sự cố xảy ra; dựa outcome sau action để gắn Y=0 sẽ đánh giá detector đúng như sai. Tách pre-intervention evidence và causal outcome.
43. Luồng triage ưu tiên alerts theo severity/time; **luồng probability audit** lấy ngẫu nhiên trong cả alerts và nonalerts với known \(\pi\), blinded review, versioned labels, dashboard riêng. Không trộn nhãn active learning với final test.
44. Data quality ví dụ: unique partner-day IDs, freeze A/B version, random sampling/inclusion probability, maturity & `PENDING`, reviewer agreement/evidence, source completeness. Guardrails: safety/false accusation, time-to-review/SLA, partner appeal, alert fatigue/capacity, rollback/fallback.
45. Memo đạt nếu có: population1.000, review100, observed positives22, strata \(N,n,k\), **84 estimated anomalies**; A precision32/recall38,10, B46,67/33,33, trọng số H00=22 và uncertainty; cost mô phỏng A39,2m/B38,4m ở miss600k đổi ranking nếu miss1m, không là saving thực; đề xuất audit nonalerts và pilot có review blinded, budget, safety và time-to-action.

## 51. Checklist đánh giá hệ thống có ít nhãn

~~~text
MỤC TIÊU / GRAIN / NGUỒN
[ ] Định nghĩa actionable anomaly được Product, Ops, Trust ký.
[ ] Entity = partner_id x local_service_date, không phải ticket/event.
[ ] Window 01–10/11/2026 và timezone VN, cùng snapshot.
[ ] A/B chấm cùng 1.000 partner-days, score/flag frozen trước nhãn.
[ ] Unreviewed labels giữ NULL, không fill 0.
[ ] Nhãn PENDING/UNCERTAIN được ghi riêng, đủ maturity trước final.
[ ] Reviewer có guideline, evidence, blinding/adjudication/version.

STRATA / SAMPLE / TRỌNG SỐ
[ ] H11=40, H10=60, H01=20, H00=880 => total 1.000.
[ ] Review counts 20/30/10/40 => total100.
[ ] Positive labels 10/6/4/2 => total22, not population positives.
[ ] Sampling random within strata, nonresponse đã xử lý.
[ ] Inclusion probabilities 0.5/0.5/0.5/40/880, all >0.
[ ] Weights N/n =2/2/2/22, population represented 1.000.
[ ] Estimated positives per stratum 20/12/8/44 => total84.
[ ] Estimated negatives total916, prevalence8.40%.
[ ] Không dùng 22/100=22% làm population prevalence.

METRICS / UNCERTAINTY
[ ] Alert A=100=10%, B=60=6% biết trực tiếp.
[ ] A est TP32 FP68 FN52 TN848.
[ ] B est TP28 FP32 FN56 TN884.
[ ] A precision32%, recall38.10%, FPR7.42%.
[ ] B precision46.67%, recall33.33%, FPR3.49%.
[ ] Naive reviewed recall A72.73%, B63.64% bị selection bias.
[ ] H00 2/40 labels, estimated44 positives, weight22.
[ ] HT total variance~926.10, SE~30.43, không gắn cho recall.
[ ] Estimated paired TP difference4, SE~3.91.
[ ] H00 sensitivity 0/5/10% thể hiện recall không chắc chắn.
[ ] Không gọi Wilson single-stratum interval là CI toàn hệ thống.
[ ] Chưa đủ score/rank nên không báo precision@K/PR-AUC.
[ ] Không gọi synthetic injection detection rate là real recall.

COST / TRIAGE / TRIỂN KHAI
[ ] Review cost80k VND/alert, miss cost600k VND/case là giả định.
[ ] A modeled loss39.2m, B38.4m, difference0.8m chưa chắc chắn.
[ ] Khi miss cost1m: A60.0m, B60.8m.
[ ] Cost crossover miss/review=10, tương đương miss800k.
[ ] 80-case review budget: A vượt20, B còn20 capacity toàn kỳ.
[ ] Daily peaks/latency chưa biết nên không claim day-by-day fit.
[ ] Tách triage review và random audit dành cho missed incidents.
[ ] Cost ledger thật, intervention effects và safety chưa được chứng minh.
[ ] Không cho model trừng phạt partner chỉ theo anomaly score.
[ ] Có manual review, appeals, audit trail và rollback.
[ ] Phân tích data drift, label lag và scores theo market/partner.
[ ] Tune threshold trên validation; final future audit riêng.
[ ] Report mọi số có nhãn ESTIMATED/OBSERVED/MODELED thích hợp.
[ ] Sau rollout vẫn giữ random audit ở nonalerts để theo dõi recall.
~~~

## 52. Kết luận: không có nhãn không đồng nghĩa không có bất thường

Bài toán có **1.000 đối tác–ngày**, nhưng chỉ **100 được chuyên gia rà soát**. Hai detector A/B tạo **100 và 60 cảnh báo**, trong khi **880 units không hệ thống nào cảnh báo**. Mẫu review cố ý chọn nhiều từ vùng cảnh báo, do đó **22/100 nhãn dương chỉ là 22% trong mẫu**, không phải prevalence toàn tổng thể.

Nhờ biết sampling probability trong bốn tầng và giả định review ngẫu nhiên trong tầng, số bất thường toàn tổng thể được ước lượng **84**. A có **precision 32,00%, recall 38,10%**; B **precision 46,67%, recall 33,33%**. Chênh recall và true positives chưa chắc chắn, đặc biệt do **H00 có 880 units nhưng chỉ 40 reviewed**. Một phép so **chi phí mô phỏng** cho A **39,2 triệu VND** và B **38,4 triệu VND** ở mức miss cost 600.000; khi miss cost thành 1 triệu, thứ hạng đảo. Không có bằng chứng tiết kiệm thực từ phép tính này.

**Cách đánh giá đúng khi nhãn khan hiếm** không phải ép nhãn chưa biết thành âm, dùng precision trên queue rồi suy recall, hay tạo synthetic anomalies để giả lập độ phủ. Cần **chốt nhãn nghiệp vụ, ghi cơ chế chọn review, đảm bảo xác suất review khác 0 cho nonalerts, ước lượng có trọng số kèm uncertainty, kiểm paired A/B, đo workload và cost, kiểm nhãn trễ/sai, thử nghiệm đúng thời gian và duy trì random audit sau triển khai**.

**Ghi nhớ:** *Không quan sát thấy bất thường* trong một đơn vị chưa được review **không phải bằng chứng đơn vị đó bình thường**. Một hệ thống tốt cần vừa phát hiện hữu ích, vừa có bằng chứng rằng cách đánh giá **không giấu đi phần chưa biết**, và phải an toàn khi đưa cảnh báo vào hành động nghiệp vụ.










