# Chọn ANOVA theo thiết kế nhóm và kiểm tra điều kiện áp dụng

Một nhóm vận hành muốn biết ba quy trình xử lý yêu cầu thuê **A, B và C** có thời gian xử lý trung bình khác nhau không. Nhà phân tích mở bảng dữ liệu và chọn “one-way ANOVA” vì có ba nhóm. Tuy nhiên, nếu mỗi yêu cầu được cùng một nhân viên xử lý theo cả ba quy trình, các kết quả **không độc lập**; nếu thử nghiệm diễn ra ở nhiều chi nhánh và quy trình được phân bổ theo **chi nhánh**, số dòng yêu cầu cũng không phải số đơn vị ngẫu nhiên hóa. Chọn sai phiên bản ANOVA có thể làm sai sai số, p-value và khuyến nghị kinh doanh dù phần mềm vẫn trả một bảng kết quả đẹp.

Bài học thuộc chương **Kiểm định nâng cao** của module **DATA_ANALYTICS**, nơi người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, đánh giá thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Ở đây, trọng tâm là **chọn ANOVA theo cấu trúc nhóm và đơn vị quan sát**, kiểm tra điều kiện phù hợp, đọc đúng kiểm định tổng thể, rồi mới quyết định so sánh cặp hoặc phương pháp thay thế.

**ANOVA — Analysis of Variance** có tên là “phân tích phương sai”, nhưng trong những mô hình ANOVA thông dụng, mục tiêu chủ yếu là **kiểm định các trung bình nhóm**, dựa vào tỷ số giữa biến thiên được giải thích bởi cấu trúc nhóm và biến thiên còn lại. Nó không phải công cụ tổng quát để chứng minh tác động nhân quả, cũng không thay thế kiểm tra dữ liệu và thiết kế thử nghiệm.

## Kết quả học tập

Sau bài học, người học có thể:

1. Nhận diện **one-way between-subjects**, **factorial/two-way**, **repeated-measures**, **mixed-design** và các tình huống có cấu trúc **nested/clustered**, đồng thời biết khi nào cần ANCOVA hoặc mô hình khác.
2. Phân biệt **biến đáp ứng**, **yếu tố (factor)**, **mức (level)**, **đơn vị độc lập**, **đơn vị ngẫu nhiên hóa** và **lần đo lặp**.
3. Tính tay bảng ANOVA một yếu tố: tổng bình phương, bậc tự do, trung bình bình phương, thống kê F và kích thước hiệu ứng.
4. Kiểm tra **độc lập**, **phân phối phần dư**, **đồng nhất phương sai**, **sphericity** khi có đo lặp và các điểm ảnh hưởng mạnh.
5. Biết khi nào dùng **Welch ANOVA**, kiểm định trên thứ hạng, phân tích theo cụm, hoặc mô hình hồi quy/mixed-effects phù hợp.
6. Diễn giải **kiểm định tổng thể**, **tương tác**, **so sánh hậu kiểm**, khoảng tin cậy, hiệu ứng và điều chỉnh nhiều so sánh.
7. Viết và kiểm tra mã R minh họa tự chứa, nhận biết cách triển khai tương tự bằng Python.
8. Chuyển kết quả thành kết luận thận trọng: nêu rõ **khác biệt trung bình được quan sát**, mức bất định, phạm vi suy luận và bước xác minh tiếp theo.

## 1. ANOVA trả lời câu hỏi gì?

Giả sử \(Y\) là **thời gian xử lý một yêu cầu thuê (phút)**, và factor \(G\) có ba mức A, B, C. Ta muốn biết các **trung bình quần thể** có bằng nhau không.

Giả thuyết không của ANOVA một yếu tố:

\[
H_0:\quad \mu_A=\mu_B=\mu_C.
\]

Giả thuyết đối:

\[
H_1:\quad \text{ít nhất một trung bình nhóm khác các trung bình còn lại}.
\]

“Bác bỏ \(H_0\)” **không** nói được ngay nhóm nào khác nhóm nào, khác bao nhiêu, hoặc sự khác biệt do quy trình gây ra. Đó là lý do cần xem **ước lượng và so sánh tiếp theo** theo một kế hoạch phù hợp.

Cũng cần phân biệt ba mục tiêu:

| Mục tiêu kinh doanh | Phương pháp có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Ba nhóm có **thời gian xử lý trung bình** khác nhau? | ANOVA hoặc biến thể phù hợp thiết kế | Y định lượng; các điều kiện cần kiểm tra |
| Ba nhóm có **tỷ lệ xác nhận** khác nhau? | Mô hình/kiểm định cho outcome nhị phân, ví dụ logistic hoặc kiểm định tỷ lệ phù hợp | Không mặc định dùng ANOVA chuẩn cho 0/1 |
| Ba nhóm có **phân phối thời gian** hoặc **trung vị** khác nhau? | Biểu đồ phân phối; phương pháp phi tham số, robust/quantile tùy estimand | Không gọi mọi kiểm định hạng là kiểm định trung vị |

Nếu Y là số yêu cầu, số click, số lỗi đếm hoặc tiền giao dịch lệch mạnh và có nhiều số 0, cần xem phân phối và bản chất Y trước khi chọn ANOVA cổ điển.

## 2. Bản đồ quyết định: thiết kế nào ứng với phương pháp nào?

Trước khi bấm chạy phần mềm, trả lời: **ai được đo, đo bao nhiêu lần và nhóm được tạo bằng cách nào?**

| Thiết kế | Cấu trúc quan sát | Câu hỏi điển hình | Phương pháp khởi đầu |
| --- | --- | --- | --- |
| **Một yếu tố, nhóm độc lập** | Mỗi đơn vị độc lập nằm ở đúng một mức A/B/C | Ba quy trình khác trung bình? | One-way ANOVA; nếu phương sai khác, xem Welch |
| **Nhiều yếu tố crossed** | Mỗi đơn vị thuộc một tổ hợp, ví dụ kênh × khu vực | Có hiệu ứng kênh, khu vực, **tương tác**? | Factorial/two-way ANOVA hoặc mô hình tuyến tính |
| **Đo lặp cùng đơn vị** | Cùng người được đo ở nhiều thời điểm/điều kiện | Điểm trước, sau 1 tuần, sau 2 tuần có đổi? | Repeated-measures ANOVA hoặc mixed model |
| **Mixed-design** | Nhóm A/B khác người, **thời gian** lặp trong người | Đường thay đổi theo thời gian có khác giữa A/B? | Mixed ANOVA hoặc linear mixed-effects |
| **Cụm/nested** | Nhiều yêu cầu trong cùng người, nhân viên, chi nhánh, tài sản | Khác biệt quy trình khi chi nhánh là đơn vị ngẫu nhiên hóa? | Mô hình phân cấp, phương sai theo cụm hoặc phân tích cấp cụm |
| **Có biến nền liên tục** | Các nhóm kèm một covariate trước can thiệp | So sánh Y theo nhóm sau khi điều chỉnh baseline? | ANCOVA/linear model phù hợp |
| **Outcome nhị phân/đếm** | Y = 0/1 hoặc số sự kiện | Chuyển đổi hay số đơn thay đổi? | GLM/GLMM hoặc phương pháp phù hợp phân phối |
| **Phi tuyến, outlier mạnh, mục tiêu trung vị** | Y rất lệch hoặc quần thể khác nhau | Thay đổi trung vị/phân vị? | Mô hình robust/quantile hoặc kiểm định phù hợp |

**“Có ba nhóm” chưa đủ để chọn one-way ANOVA.** Cấu trúc **độc lập hay lặp**, số yếu tố, đơn vị randomization, mục tiêu và phân phối mới là các yếu tố quyết định.

### 2.1. Bốn câu hỏi phải khóa trước khi tính

1. **Outcome Y là gì?** Trung bình số phút hay tỷ lệ đúng hạn? Đơn vị và cửa sổ quan sát nào?
2. **Một dòng dữ liệu đại diện cho gì?** Yêu cầu, người dùng, nhân viên, chi nhánh, hay một lần đo?
3. **Các kết quả có độc lập không?** Một người có nhiều yêu cầu, một tài sản có nhiều người thuê, hay cùng người được đo lặp?
4. **Group G được tạo ra sao?** Ngẫu nhiên hóa đúng cấp, tự lựa chọn, hay phân nhóm quan sát theo đặc điểm có sẵn?

Một mô hình ANOVA mô tả liên hệ giữa nhóm và Y; **muốn diễn giải nhân quả cần thiết kế có khả năng nhận diện tác động** và kiểm soát các vấn đề như confounding, selection, interference và mất dữ liệu.

## 3. Khái niệm mô hình ANOVA một yếu tố

Với nhóm \(j=1,\ldots,k\), quan sát thứ \(i\) trong nhóm là \(Y_{ij}\), mô hình ANOVA đơn giản thường viết:

\[
Y_{ij}=\mu+\alpha_j+\varepsilon_{ij}.
\]

Trong đó:

- \(\mu\): mức trung bình tham chiếu chung theo ràng buộc tham số hóa.
- \(\alpha_j\): khác biệt gắn với mức j của factor.
- \(\varepsilon_{ij}\): sai số/phần dư của đơn vị sau khi xét nhóm.

Cách tham số hóa \(\mu,\alpha_j\) có thể thay đổi theo coding; nhưng câu hỏi về **trung bình nhóm** và giá trị fitted vẫn như nhau khi mô hình có cùng không gian dự báo.

Trong mô hình Gaussian ANOVA cổ điển cho kiểm định F chính xác ở mẫu hữu hạn, giả định thường là:

\[
\varepsilon_{ij}\overset{\text{độc lập}}{\sim}N(0,\sigma^2).
\]

Tức phần dư được giả định độc lập, phân phối chuẩn, cùng phương sai sau khi xét cấu trúc nhóm. Các điều kiện này cần được cân nhắc theo **thiết kế thu thập dữ liệu**, không chỉ qua một p-value kiểm tra phần dư.

### 3.1. Logic của F

ANOVA chia tổng biến thiên:

\[
SS_T=SS_{\text{between}}+SS_{\text{within}}.
\]

- **Between:** Độ phân tán của các **trung bình nhóm** quanh trung bình chung, có trọng số theo số quan sát của nhóm.
- **Within/residual:** Độ phân tán của các quan sát **quanh trung bình nhóm tương ứng**.

Nếu nhóm có trung bình khác nhau rõ so với dao động trong nhóm, tỷ số:

\[
F=\frac{MS_{\text{between}}}{MS_{\text{within}}}
\]

có thể lớn. Với giả thuyết không và điều kiện mô hình đúng, F theo phân phối F với các bậc tự do tương ứng. **F lớn tự nó chưa nói nguyên nhân hoặc độ lớn tác động kinh doanh**.

## 4. Ví dụ số xuyên suốt: ba quy trình xử lý A, B, C

Đây là **dữ liệu giả định độc lập giữa các yêu cầu**, chỉ phục vụ học tập. Mỗi yêu cầu thuộc một quy trình, có một thời gian xử lý (phút), và tạm giả định các yêu cầu không lặp cùng khách/nhân viên/tài sản gây ra tương quan.

| Yêu cầu | Quy trình A | Quy trình B | Quy trình C |
| --- | ---: | ---: | ---: |
| 1 | 8 | 10 | 12 |
| 2 | 9 | 11 | 13 |
| 3 | 10 | 12 | 14 |
| 4 | 11 | 13 | 15 |
| 5 | 12 | 14 | 16 |

Tổng cộng **15 yêu cầu**, mỗi nhóm **5**. Trung bình:

\[
\bar y_A=10,\qquad
\bar y_B=12,\qquad
\bar y_C=14,\qquad
\bar y_{\text{all}}=12.
\]

Phân tích mô tả đã thấy A có thời gian trung bình thấp nhất. Nhưng muốn kiểm định một giả thuyết về trung bình của quần thể mà các yêu cầu minh họa đại diện, cần xem biến thiên, cỡ mẫu và các giả định.

### 4.1. Sum of squares between

Công thức:

\[
SS_B=\sum_{j=1}^{k}n_j(\bar y_j-\bar y)^2.
\]

Với dữ liệu ví dụ:

\[
SS_B=5(10-12)^2+5(12-12)^2+5(14-12)^2
=20+0+20=\boxed{40}.
\]

### 4.2. Sum of squares within

Trong mỗi nhóm, năm số lệch khỏi trung bình tương ứng là \(-2,-1,0,+1,+2\). Tổng bình phương lệch trong một nhóm:

\[
(-2)^2+(-1)^2+0^2+1^2+2^2=10.
\]

Do ba nhóm có cấu trúc như nhau:

\[
SS_W=10+10+10=\boxed{30}.
\]

Tổng:

\[
SS_T=SS_B+SS_W=\boxed{70}.
\]

### 4.3. Bậc tự do, mean squares và F

Có \(k=3\) nhóm, \(N=15\) quan sát:

\[
df_B=k-1=2,\qquad df_W=N-k=12.
\]

\[
MS_B=\frac{40}{2}=20,\qquad
MS_W=\frac{30}{12}=2{,}5.
\]

\[
F=\frac{20}{2{,}5}=\boxed{8}.
\]

Bảng ANOVA:

| Nguồn biến thiên | SS | df | MS | F |
| --- | ---: | ---: | ---: | ---: |
| Giữa quy trình | **40** | **2** | **20** | **8** |
| Trong nhóm / phần dư | **30** | **12** | **2,5** | — |
| Tổng | **70** | **14** | — | — |

Trong mô hình F(2,12), p-value đuôi phải:

\[
p=P(F_{2,12}\ge 8)
=\left(\frac{12}{12+2\cdot8}\right)^6
=\left(\frac37\right)^6
\approx\boxed{0{,}0062}.
\]

Ở mức ý nghĩa ví dụ \(\alpha=0,05\), ta **bác bỏ giả thuyết tất cả trung bình bằng nhau** nếu điều kiện kiểm định phù hợp. Chưa kết luận **mọi cặp** quy trình đều khác nhau; phải xem so sánh theo cặp có điều chỉnh và khoảng ước lượng.

**Tỷ lệ lỗi suy luận cần tránh:** p≈0,0062 không có nghĩa “xác suất giả thuyết không đúng là 99,38%”. Nó là xác suất có được thống kê F **ít nhất cực đoan như quan sát** trong mô hình \(H_0\) và các giả định phù hợp.

## 5. Kích thước hiệu ứng: khác biệt có đủ quan trọng về kinh doanh?

Một p-value nhỏ không cho biết mức chênh lệch **phút xử lý** có đủ để thay đổi quy trình. Hãy báo:

- **Trung bình từng nhóm** (A=10, B=12, C=14 phút).
- **Chênh lệch theo cặp** với khoảng tin cậy phù hợp.
- **Cỡ mẫu và độ phân tán** trong từng nhóm.
- **Kích thước hiệu ứng tổng thể** kèm giới hạn.

Với ANOVA một yếu tố, một thước đo mô tả thường gặp là **eta squared**:

\[
\eta^2=\frac{SS_B}{SS_T}
=\frac{40}{70}
=\boxed{0{,}5714}.
\]

Trong mẫu minh họa, khoảng **57,14% tổng biến thiên của Y** được gắn với sự khác biệt giữa các nhóm trong cách phân rã ANOVA. **Không được diễn giải là “quy trình gây ra 57,14% thời gian xử lý”**; eta squared là tỷ lệ tổng bình phương trong dữ liệu dưới mô hình.

Một ước lượng điều chỉnh thiên lệch mẫu thường dùng là **omega squared**:

\[
\omega^2=
\frac{SS_B-(k-1)MS_W}{SS_T+MS_W}
=
\frac{40-2(2{,}5)}{70+2{,}5}
=\frac{35}{72{,}5}
\approx\boxed{0{,}4828}.
\]

Omega squared là một ước lượng với quy ước và giả định, có thể âm trong một mẫu nhất định trước khi làm tròn/cắt về 0 tùy quy ước báo cáo. **Không tự coi một ngưỡng eta/omega chung là “nhỏ/vừa/lớn” cho mọi nghiệp vụ**.

Nếu mục tiêu là giảm thời gian xử lý, chênh lệch giữa C và A là **4 phút**. Để quyết định triển khai còn cần biết chi phí vận hành, phân phối thời gian đuôi dài, độ tin cậy theo ca/khu vực và liệu nhóm có được phân ngẫu nhiên hoặc có yếu tố gây nhiễu không.

## 6. Điều kiện tiên quyết: trước khi chọn kiểm định, kiểm tra dữ liệu

**Điều kiện “ANOVA hợp lệ” không thể được chứng minh chỉ bằng một p-value Shapiro hoặc Levene.** Trước hết phải xác minh nguồn, đơn vị, thiết kế và cách chọn nhóm.

| Kiểm tra | Câu hỏi cần trả lời | Vì sao quan trọng |
| --- | --- | --- |
| **Đúng estimand** | Cần trung bình theo yêu cầu hay theo khách? | Hai mẫu số khác nhau |
| **Y có tính định lượng phù hợp** | Phút xử lý, chi phí, điểm số hay 0/1? | Phân phối và mô hình tùy kiểu Y |
| **Group và số mức rõ ràng** | Một hay nhiều yếu tố? Mức của mỗi yếu tố? | Chọn mô hình và giả thuyết chính xác |
| **Đơn vị độc lập** | Có yêu cầu lặp theo cùng user/nhân viên/chi nhánh? | Sai SE nếu pseudoreplication |
| **Thời điểm phân nhóm** | Nhãn được biết trước kết quả hay sau? | Tránh leakage/selection |
| **Chốt cohort** | Có đủ thời gian xử lý/đo outcome ở cả nhóm? | Nhóm mới dễ bị đo thiếu |
| **Dữ liệu thiếu** | Missing outcome có khác giữa A/B/C? | Complete-case có thể lệch |
| **Khóa duy nhất** | JOIN có nhân một yêu cầu thành nhiều dòng? | N và SS sai |
| **Ngoại lệ** | Thời gian 10.000 phút là lỗi hay sự cố thật? | Có thể chi phối trung bình/phần dư |
| **Phân bổ và số nhóm** | Mẫu cân bằng hay nhóm rất nhỏ? | Phương sai, hậu kiểm, thiết kế |
| **Nguồn/timestamp** | Event time và ingestion time nhất quán? | Cohort và kết quả có thể sai |

Tính chất quan trọng nhất thường là **độc lập giữa các đơn vị phân tích, có điều kiện trên mô hình và thiết kế**. Nếu các yêu cầu trong một chi nhánh chia sẻ tác động quản lý, mô hình one-way ANOVA coi mọi yêu cầu độc lập có thể báo p-value quá nhỏ. Nếu cùng người thử cả ba điều kiện, phải dùng thiết kế đo lặp hoặc phương pháp tương ứng, không chọn one-way giữa các nhóm.


## 7. Kiểm tra độc lập: điều kiện đến từ thiết kế, không từ đồ thị

Có ba ví dụ dễ nhầm về “15 dòng”:

1. **15 yêu cầu độc lập**, mỗi yêu cầu chỉ nằm trong một quy trình, không chia sẻ cụm quan trọng theo giả định: mô hình one-way độc lập có thể là điểm xuất phát.
2. **5 nhân viên**, mỗi nhân viên thực hiện cả A, B và C: cũng có 15 dòng, nhưng là **5 đơn vị đo lặp**; các kết quả cùng nhân viên phụ thuộc.
3. **3 chi nhánh**, mỗi chi nhánh áp một quy trình cho 5 yêu cầu: có 15 dòng nhưng chỉ **một chi nhánh ở mỗi quy trình**. Treatment bị lẫn hoàn toàn với khác biệt chi nhánh, nên không thể dùng 5 yêu cầu như 5 lần phân bổ quy trình độc lập để kết luận tác động.

Kiểm tra độc lập cần hỏi:

- **Đơn vị ngẫu nhiên hóa** là yêu cầu, nhân viên, tài sản hay chi nhánh?
- Có một mã **user_id, staff_id, listing_id, branch_id** xuất hiện nhiều lần không?
- Các quan sát có chung ca làm, chương trình ưu đãi, mốc thời gian hay nhà cung cấp?
- Cùng đơn vị có được đo lại dưới nhiều điều kiện không?
- Nhóm có bị phân bổ theo khu vực/thời gian thay vì ngẫu nhiên hóa theo đơn vị mục tiêu không?

**Không tồn tại một biểu đồ QQ hay p-value Shapiro chứng minh dữ liệu độc lập.** Chúng không thay thế sơ đồ lấy mẫu, phân bổ nhóm và data lineage.

### 7.1. Pseudoreplication và số mẫu thực

Nếu quy trình được randomize ở cấp **chi nhánh**, số chi nhánh độc lập, không phải số yêu cầu phát sinh, thường quyết định thông tin về độ bất định do phân bổ quy trình. Tăng 50.000 yêu cầu từ đúng hai chi nhánh không biến nghiên cứu thành thử nghiệm có 50.000 chi nhánh độc lập.

Khi có đủ cụm, có thể chọn phân tích trên **trung bình cấp cụm**, mô hình mixed-effects, suy luận điều chỉnh cụm hoặc phương pháp theo thiết kế randomization. **Có rất ít cụm** thì các xấp xỉ lớn mẫu và kiểm định thường không đáng tin; cần giải pháp thiết kế hoặc phân tích phù hợp với số cụm ít.

### 7.2. Đo lặp không phải lỗi dữ liệu

Nhiều lần đo cùng người có thể hữu ích, bởi ta có thể so sánh cùng người trước/sau và loại phần biến thiên ổn định giữa người. Điều sai là **dùng phương pháp independent-groups cho dữ liệu repeated-measures**, không phải việc có nhiều dòng trên cùng người.

## 8. Kiểm tra đồng nhất phương sai: khi nào chọn Welch ANOVA?

ANOVA F cổ điển cho các nhóm độc lập thường giả định phương sai phần dư **bằng nhau** giữa các nhóm:

\[
\operatorname{Var}(\varepsilon_{ij}\mid G=j)=\sigma^2.
\]

Nếu nhóm A có phương sai rất nhỏ nhưng C có phương sai lớn, đặc biệt khi **cỡ nhóm cũng không cân bằng**, kiểm định F cổ điển có thể có mức sai lầm loại I khác mức danh nghĩa.

### 8.1. Kiểm tra bằng mô tả và trực quan

Với một biến Y định lượng, nên xem **theo từng nhóm**:

- Số đơn vị đủ điều kiện \(n_j\).
- Trung bình, trung vị, độ lệch chuẩn, IQR.
- Biểu đồ hộp và các điểm thô để thấy lệch, trần/sàn, cụm hay outlier.
- Biểu đồ **phần dư theo giá trị fitted** hoặc theo nhóm.
- Phương sai nhóm có lớn hơn nhóm khác nhiều không và cỡ nhóm có không cân bằng?

Các kiểm định như **Levene** (dùng độ lệch quanh trung vị thường bền hơn biến thể quanh trung bình) hoặc **Fligner–Killeen** có thể cung cấp thêm bằng chứng, nhưng:

- Với mẫu nhỏ, **p lớn không chứng minh phương sai bằng nhau**.
- Với mẫu rất lớn, chênh lệch nhỏ có thể cho p nhỏ dù ảnh hưởng thực tế không đáng kể.
- **Bartlett** nhạy với vi phạm chuẩn, không nên dùng riêng để kết luận nhóm có phương sai khác trong dữ liệu lệch mạnh.
- Quyết định Welch không cần dựa vào một “cổng p-value” cứng trước khi xem dữ liệu và thiết kế.

### 8.2. Welch one-way ANOVA

**Welch ANOVA** là phương án quen thuộc cho **một yếu tố, các nhóm độc lập, outcome liên tục**, khi các nhóm có phương sai không bằng nhau. Nó dùng trọng số và điều chỉnh bậc tự do để giảm phụ thuộc vào giả định equal variances, nhưng **vẫn cần xem độc lập, ngoại lệ, cỡ nhóm và phân phối**.

| Điều kiện | One-way F cổ điển | Welch one-way |
| --- | --- | --- |
| Nhóm độc lập | **Bắt buộc trong thiết kế này** | **Bắt buộc trong thiết kế này** |
| Phương sai nhóm | Giả định bằng nhau trong kiểm định F cổ điển | Cho phép phương sai khác nhau |
| Cỡ nhóm khác nhau | Có thể dùng, nhưng nhạy hơn khi heteroskedastic | Thường hữu ích |
| Dữ liệu đo lặp | **Không phù hợp** | **Không phù hợp** |
| Nhóm nhỏ, outlier cực đoan | Cần thận trọng | Vẫn cần thận trọng |
| Hậu kiểm | Tukey HSD khi điều kiện phù hợp | Games–Howell hoặc phương pháp phù hợp unequal variances |

Không vì thấy phương sai khác nhau mà **bỏ bớt các điểm lớn hợp lệ** để ép nhóm “đồng nhất”. Nếu các nhóm có hình dạng rất khác hoặc đuôi quá nặng, có thể cần biến đổi phù hợp estimand, phương pháp robust, bootstrap theo đúng thiết kế hoặc mô hình phân phối khác.

### 8.3. Nhớ rằng Welch chỉ sửa một loại điều kiện

Welch **không sửa**:

- Một người có nhiều dòng nhưng bị coi độc lập.
- Dữ liệu missing outcomes khác theo nhóm.
- Nhãn quy trình bị xác định sau khi biết kết quả.
- Tác động nhiễu của nhân viên hoặc độ khó yêu cầu.
- Các outcome có dạng nhị phân, thời gian đến sự kiện bị kiểm duyệt hoặc biến đếm cần mô hình khác.

Chọn Welch là **điều chỉnh suy luận cho phương sai nhóm**, không phải bảo đảm thiết kế nghiên cứu đã hợp lệ.

## 9. Kiểm tra phân phối phần dư và ảnh hưởng của ngoại lệ

ANOVA không yêu cầu **biến Y gộp toàn bộ các nhóm** có phân phối chuẩn. Khi trung bình các nhóm khác nhau, phân phối Y gộp có thể gồm nhiều đỉnh. Trong mô hình Gaussian cổ điển, điều kiện chuẩn áp dụng cho **phần dư có điều kiện trên nhóm/mô hình**.

### 9.1. Các bước chẩn đoán

1. Ước lượng mô hình phù hợp thiết kế.
2. Vẽ **residual versus fitted** để tìm xu hướng, hình phễu hoặc nhóm lỗi.
3. Vẽ **QQ plot phần dư**; tìm độ lệch lớn ở đuôi.
4. Xem **số quan sát và độ phân tán theo nhóm**.
5. Tìm **điểm có ảnh hưởng lớn**; truy nguyên nguồn và kiểm tra sai dữ liệu.
6. Đánh giá độ nhạy: kết quả có đảo chiều khi bỏ một outlier thực sự hợp lệ không?
7. Không dùng kiểm định chuẩn như một nút “đúng/sai” tuyệt đối.

**Shapiro–Wilk** có thể hỗ trợ đánh giá phần dư khi điều kiện áp dụng phù hợp, nhưng p>0,05 **không chứng minh chuẩn**, đặc biệt ở mẫu nhỏ; p<0,05 không tự khiến một ANOVA trên mẫu rất lớn thành vô dụng. Cần xem **mức độ và loại sai khác**, tính cân bằng nhóm và mục tiêu.

### 9.2. Khi outcome lệch mạnh

Thời gian xử lý thường có đuôi phải dài, còn **doanh thu** có thể chứa 0, hoàn tiền hoặc khoản rất lớn. Các lựa chọn tùy câu hỏi:

- **Biến đổi log** với dữ liệu dương, nếu mục tiêu có thể diễn giải trên thang log và xử lý giá trị 0 hợp lệ.
- **GLM** với phân phối/link thích hợp nếu mô hình hóa trung bình có điều kiện trên thang khác.
- **Robust ANOVA / trimmed means / bootstrap** nếu quan tâm trung bình bền vững hoặc có outlier mạnh, kèm giả định và cách xử lý cụ thể.
- **Quantile regression** nếu cần median hoặc phân vị.
- **Kruskal–Wallis** nếu muốn kiểm tra khác biệt thứ hạng/phân phối giữa nhóm độc lập, không gọi tự động là kiểm định trung vị nếu hình dạng phân phối khác.

Tránh biến đổi Y chỉ vì một thao tác khiến p-value nhỏ hơn; phải gắn cách biến đổi với **đại lượng kinh doanh cần hiểu**.

## 10. Factorial/two-way ANOVA: hai yếu tố và tương tác

Giả sử cần phân tích **quy trình** và **khu vực**, với nhóm tổ hợp A/B × Bắc/Nam. Khi mọi tổ hợp có quan sát và dữ liệu độc lập, có thể dùng mô hình factorial:

\[
Y=\mu+\alpha_{\text{quy trình}}
+\beta_{\text{khu vực}}
+(\alpha\beta)_{\text{tương tác}}
+\varepsilon.
\]

Ba ý cần đọc:

1. **Hiệu ứng chính của quy trình**: chênh lệch theo quy trình được định nghĩa khi xét/biên trung bình qua khu vực, tùy cách coding/trọng số và giả thuyết.
2. **Hiệu ứng chính khu vực**: chênh lệch theo khu vực, với cùng lưu ý.
3. **Tương tác**: chênh lệch giữa A và B **có thay đổi theo khu vực không?**

### 10.1. Ví dụ số rõ tương tác

Dữ liệu độc lập giả định, **mỗi ô 3 yêu cầu**, thời gian xử lý (phút):

| Quy trình | Bắc | Nam |
| --- | --- | --- |
| A | 10, 11, 12 → TB **11** | 15, 16, 17 → TB **16** |
| B | 12, 13, 14 → TB **13** | 21, 22, 23 → TB **22** |

Chênh trung bình B − A:

- **Bắc:** \(13-11=+2\) phút.
- **Nam:** \(22-16=+6\) phút.

Chênh lệch giữa hai chênh lệch (difference-in-differences mô tả):

\[
(22-16)-(13-11)=\boxed{4\text{ phút}}.
\]

Đó là **tín hiệu tương tác**: khác biệt B/A **không giữ nguyên** giữa Bắc/Nam. Không được kết luận đơn giản “B chậm hơn A đúng 4 phút ở mọi nơi” bằng một main effect gộp.

### 10.2. Vì sao tương tác quan trọng cho quyết định?

Nếu nhóm vận hành hỏi **“Quy trình B có chậm hơn A ở mỗi khu vực không?”**, kết quả phù hợp thường là **simple effects / estimated marginal means / contrasts** theo từng khu vực, kèm điều chỉnh nhiều phép so sánh nếu cần. Đọc hai main effects mà bỏ qua tương tác có thể che khác biệt quan trọng.

Một biểu đồ tương tác có trục x là khu vực, đường A và B là hai quy trình. **Hai đường không song song** trong ví dụ vì khoảng cách giữa chúng từ 2 phút tăng lên 6 phút. Biểu đồ không tự tạo bằng chứng thống kê; vẫn cần sai số và giả định mô hình.

### 10.3. Tương tác không tự chứng minh cơ chế nhân quả

Nếu quy trình B chỉ xuất hiện ở một số chi nhánh hoặc xử lý yêu cầu khó hơn, quan hệ B × khu vực còn có thể phản ánh khác biệt **cơ cấu yêu cầu, nhân sự và chọn quy trình**. Factorial ANOVA giúp mô tả/kiểm tra tương tác theo mô hình, không tự giải quyết confounding. Trong thử nghiệm factorial randomize hợp lệ, điều kiện suy luận nhân quả có thể mạnh hơn, nhưng vẫn phải kiểm tra assignment, interference và outcome.

## 11. Nhóm không cân bằng: Type I, II, III sum of squares

Khi các tổ hợp có số quan sát khác nhau, hoặc thiết kế không trực giao, những bảng ANOVA có nhãn **Type I, Type II, Type III sums of squares** có thể trả kết quả khác nhau.

- **Type I (sequential SS):** Phân bổ biến thiên theo **thứ tự term đi vào mô hình**; thay thứ tự biến có thể thay SS và p-value của từng term trong dữ liệu không cân bằng.
- **Type II:** Xét từng hiệu ứng chính sau khi điều chỉnh các hiệu ứng chính khác, theo quy tắc tương ứng; cách đọc phụ thuộc vào việc có tương tác và giả thuyết quan tâm.
- **Type III:** Kiểm định từng term sau khi điều chỉnh các term khác trong mô hình; cách mã hóa contrast, giả thuyết và khả năng ước lượng trở nên đặc biệt quan trọng.

**Không có loại SS đúng cho mọi thiết kế.** Trước hết phải viết rõ estimand và contrast cần kiểm tra, xem model matrix/rank của thiết kế, có ô tổ hợp nào trống không và mức nào có dữ liệu.

Nếu có **tương tác đáng quan tâm**, việc đọc main effect “trung bình” mà không nói **trung bình theo trọng số nào** có thể gây hiểu lầm. Khi có ô trống hoàn toàn, một số hiệu ứng/tương tác **không thể ước lượng riêng biệt** dù công cụ vẫn đưa ra vài hệ số của mô hình rút gọn.

Trong báo cáo DATA_ANALYTICS, thay vì chỉ ghi “Type III p=0,02”, nên nêu:

- Cụ thể so sánh **trung bình nào với trung bình nào**.
- Mô hình có các tương tác và covariate nào.
- Dùng trọng số theo cơ cấu dữ liệu hay cơ cấu quần thể tham chiếu nào.
- Contrast coding và cách xử lý ô trống/cỡ nhóm.
- Kết quả ước lượng, CI và kích thước nhóm.

## 12. Repeated-measures ANOVA: cùng một đối tượng được đo nhiều lần

Giả sử tám nhân viên được đo **thời gian xử lý một tác vụ tiêu chuẩn** ở ba giai đoạn: trước đào tạo, sau 1 tuần, sau 2 tuần. Mỗi nhân viên có ba kết quả, nên các quan sát **trong nhân viên** thường tương quan.

Không dùng one-way ANOVA độc lập trên 24 dòng; 24 dòng đến từ **8 người**, không phải 24 nhân viên.

### 12.1. Mô hình ý tưởng

Có thể viết đơn giản:

\[
Y_{it}=\mu+\alpha_t+b_i+\varepsilon_{it},
\]

với \(i\) là người và \(t\) là thời điểm. Thành phần \(b_i\) thể hiện khác biệt ổn định giữa người. Công thức này chỉ minh họa một mô hình thành phần cá nhân; repeated-measures ANOVA cổ điển còn có **giả định cụ thể về cấu trúc covariance**, không chỉ việc “trừ đi từng người”.

### 12.2. Sphericity là gì?

Với một yếu tố **within-subject có từ ba mức trở lên**, ANOVA đo lặp đơn biến cổ điển thường cần **sphericity**: phương sai của các hiệu số giữa **mọi cặp mức** là bằng nhau.

Với ba thời điểm \(t_1,t_2,t_3\), điều kiện là:

\[
\operatorname{Var}(Y_{t_1}-Y_{t_2})
=
\operatorname{Var}(Y_{t_1}-Y_{t_3})
=
\operatorname{Var}(Y_{t_2}-Y_{t_3}).
\]

**Sphericity không chỉ là phương sai riêng ở từng thời điểm bằng nhau.** Nó là điều kiện về **phương sai các chênh lệch cặp**. Với **chỉ hai mức within-subject**, sphericity được thỏa về mặt hình thức vì chỉ có một hiệu số.

### 12.3. Kiểm tra và cách xử lý

- Vẽ từng **đường cá nhân qua các thời điểm** để thấy biến thiên và xu hướng khác nhau giữa người.
- Kiểm tra outlier theo cặp/thời điểm, đơn vị đo, thứ tự can thiệp, missingness.
- **Mauchly's test** có thể hỗ trợ phát hiện vi phạm sphericity, nhưng ở mẫu nhỏ thiếu power và không nên được dùng như bảo đảm.
- Nếu cần repeated-measures F dưới vi phạm sphericity, các hiệu chỉnh bậc tự do như **Greenhouse–Geisser** hoặc **Huynh–Feldt** có thể được dùng khi phù hợp.
- Nếu dữ liệu thiếu thời điểm, lịch đo không đều, covariance phức tạp, nhiều yếu tố giữa người hoặc lặp nhiều tầng, nên cân nhắc **linear mixed-effects** hoặc mô hình có cấu trúc tương quan phù hợp, với đánh giá giả định riêng.
- Nếu outcome không liên tục, cân nhắc GLMM/GEE hoặc phương pháp phù hợp outcome và đại lượng đích.

**Không chỉ chạy ANOVA đo lặp rồi bỏ qua sphericity** khi có ba mức trở lên. Đồng thời không gán phương pháp mixed-effects là “luôn tự động tốt hơn” nếu cấu trúc mô hình và dữ liệu không đủ hỗ trợ.

### 12.4. Khi nào dùng Friedman?

**Friedman test** là phương án xếp hạng theo **khối đối tượng** khi cùng đơn vị được đo dưới k điều kiện có dữ liệu đầy đủ theo thiết kế phù hợp. Nó kiểm tra một giả thuyết về **phân phối thứ hạng/hiệu ứng điều kiện theo khối**, **không tự động kiểm định bằng nhau của các trung bình số học**.

Nếu câu hỏi là thay đổi **trung bình phút xử lý**, thay repeated-measures ANOVA bằng Friedman sẽ **đổi estimand** và không tự giải quyết vấn đề mất dữ liệu hoặc thiên lệch theo thời gian.


## 13. Mixed ANOVA, ANCOVA và nhóm lồng nhau: đừng nhầm cấu trúc

### 13.1. Mixed-design ANOVA: giữa người × trong người

Ví dụ người dùng được ngẫu nhiên phân vào **giao diện A hoặc B** (between-subject factor), rồi điểm hài lòng của **cùng người dùng** được đo ở tuần 0, tuần 1 và tuần 2 (within-subject factor). Câu hỏi chính có thể là:

> “Mức **thay đổi theo thời gian** có khác giữa A và B không?”

Đó là **tương tác group × time** trong thiết kế mixed, không chỉ là khác biệt điểm trung bình A/B ở tuần 2.

Để phân tích đáng tin:

- Mỗi user_id chỉ thuộc **một** nhóm A hoặc B.
- Thời điểm đo và cách hỏi điểm giống nhau giữa hai nhóm.
- Đơn vị người dùng là cấp độc lập giữa người; số lần đo trong người phụ thuộc.
- Kiểm tra **người mất theo dõi**, lý do thiếu điểm theo thời gian và mức chênh lệch giữa nhóm.
- Nếu dùng ANOVA đo lặp, xem các giả định về phần dư và **sphericity** cho within-subject factor nhiều mức.
- Cân nhắc **mixed-effects** nếu thời điểm không đều, mất dữ liệu hoặc covariance phức tạp; mô hình vẫn cần giả định missingness phù hợp.

Một kết quả group × time có ý nghĩa nói **hình dạng thay đổi theo thời gian khác nhau trong mô hình**. Nó không đủ để khẳng định cải tiến gây ra thay đổi nếu nhóm không được phân bổ hợp lệ hoặc có sự kiện bên ngoài không đồng đều.

### 13.2. ANCOVA: điều chỉnh biến nền trước can thiệp

Giả sử muốn so sánh thời gian xử lý cuối kỳ giữa các nhóm A/B/C nhưng đã biết **mức thời gian xử lý trước can thiệp của từng đơn vị**. Một mô hình ANCOVA có thể là:

\[
Y_{\mathrm{cuối}}=
\beta_0+\alpha_G+
\beta_1Y_{\mathrm{baseline}}+\varepsilon.
\]

Nếu phù hợp thiết kế, điều chỉnh baseline có thể tăng độ chính xác hoặc xử lý một số chênh lệch nền quan sát được. Nhưng:

- Baseline phải thực sự có **trước treatment**.
- Cần xem quan hệ baseline–outcome có phù hợp dạng mô hình không, có **tương tác baseline × group** hay không.
- Điều chỉnh một **biến trung gian sau treatment** có thể đổi câu hỏi và tạo sai lệch.
- Nếu nhóm được tự chọn, ANCOVA với vài covariate không bảo đảm loại hết confounding chưa đo.
- Hệ số group là chênh lệch **có điều kiện trên covariate** theo mô hình, không nhất thiết bằng chênh lệch không điều chỉnh.

Một mô hình có covariate liên tục và factor nhóm là **linear model có hiệu ứng nhóm**; không nên chọn ANCOVA chỉ vì output của phần mềm có chữ ANOVA.

### 13.3. Nhóm lồng nhau/nested và randomization theo cụm

Ví dụ **chi nhánh** được phân quy trình A/B/C, rồi trong mỗi chi nhánh có nhiều yêu cầu. Yêu cầu được lồng trong chi nhánh. Nếu quy trình phân tại cấp chi nhánh, các yêu cầu trong cùng chi nhánh không phải các lần ngẫu nhiên hóa độc lập.

Với đủ chi nhánh và thiết kế phù hợp, có thể dùng mô hình phân cấp như:

\[
Y_{ig}=\mu+\alpha_{\mathrm{group}(g)}+b_g+\varepsilon_{ig},
\]

trong đó \(b_g\) đại diện khác biệt giữa chi nhánh g. Hoặc phân tích một ước lượng ở cấp chi nhánh và so sánh theo thiết kế.

**Nếu chỉ có một chi nhánh được gán mỗi quy trình, không thể tách hiệu ứng quy trình khỏi khác biệt vốn có giữa các chi nhánh một cách đáng tin**, cho dù mỗi chi nhánh có hàng nghìn yêu cầu. Khi đó giải pháp chính là **thiết kế và thu thêm cụm**, không phải thêm các dòng yêu cầu.

### 13.4. Crossed và nested không giống nhau

- **Crossed:** Mỗi mức quy trình có thể xuất hiện trong nhiều khu vực, và mỗi khu vực có thể chứa nhiều quy trình; có thể ước lượng tương tác khi đủ dữ liệu.
- **Nested:** Một nhân viên chỉ thuộc một chi nhánh; nhân viên lồng trong chi nhánh.
- **Cross-classified:** Một yêu cầu thuộc một user_id và một listing_id, hai chiều không hoàn toàn lồng nhau; có thể có phụ thuộc theo cả khách và tài sản.

Một bảng nhóm duy nhất không phản ánh hết những quan hệ này. **Sơ đồ cấu trúc dữ liệu** là bước nên làm trước khi chọn mô hình.

## 14. Mã R tự chứa: one-way ANOVA và đối chiếu tính tay

Ví dụ dưới đây sử dụng **base R**, không cần dữ liệu bên ngoài. Người học có thể chạy trong một phiên R sạch. Các số kỳ vọng đã tính bằng tay tại phần 4.

~~~r
# Bộ dữ liệu giả định: 15 yêu cầu độc lập
example <- data.frame(
  group = factor(
    rep(c("A", "B", "C"), each = 5),
    levels = c("A", "B", "C")
  ),
  minutes = c(
    8, 9, 10, 11, 12,
    10, 11, 12, 13, 14,
    12, 13, 14, 15, 16
  )
)

# Kiểm tra quy mô và phân bố nhóm
stopifnot(
  nrow(example) == 15L,
  !anyNA(example$group),
  !anyNA(example$minutes),
  all(table(example$group) == 5L)
)

group_means <- tapply(
  example$minutes, example$group, mean
)
group_sds <- tapply(
  example$minutes, example$group, sd
)

print(group_means) # A=10, B=12, C=14
print(group_sds)   # Độ lệch chuẩn từng nhóm

fit <- aov(minutes ~ group, data = example)
anova_table <- summary(fit)[[1]]
print(anova_table)

# Rút trực tiếp SS, df, F từ bảng ANOVA
ss_between <- anova_table["group", "Sum Sq"]
ss_within <- anova_table["Residuals", "Sum Sq"]
df_between <- anova_table["group", "Df"]
df_within <- anova_table["Residuals", "Df"]
ms_within <- anova_table["Residuals", "Mean Sq"]
f_value <- anova_table["group", "F value"]
p_value <- pf(
  f_value,
  df1 = df_between,
  df2 = df_within,
  lower.tail = FALSE
)

eta_squared <- ss_between / (ss_between + ss_within)
omega_squared <- (
  ss_between - df_between * ms_within
) / (ss_between + ss_within + ms_within)

print(list(
  ss_between = ss_between,
  ss_within = ss_within,
  df_between = df_between,
  df_within = df_within,
  f_value = f_value,
  p_value = p_value,
  eta_squared = eta_squared,
  omega_squared = omega_squared
))

# Kiểm tra số học trên dữ liệu giả định
stopifnot(
  isTRUE(all.equal(unname(group_means), c(10, 12, 14))),
  isTRUE(all.equal(unname(ss_between), 40)),
  isTRUE(all.equal(unname(ss_within), 30)),
  isTRUE(all.equal(unname(f_value), 8)),
  abs(p_value - (3 / 7)^6) < 1e-10,
  abs(eta_squared - 40 / 70) < 1e-10,
  abs(omega_squared - 35 / 72.5) < 1e-10
)
~~~

**Đầu ra mong đợi theo công thức:**

| Mục | Kết quả |
| --- | ---: |
| Means A, B, C | 10, 12, 14 phút |
| Between SS | 40 |
| Residual SS | 30 |
| df | 2 và 12 |
| F | 8 |
| p-value F(2,12) | ≈ 0,0062 |
| Eta squared | ≈ 0,5714 |
| Omega squared | ≈ 0,4828 |

Các kết quả trên là **giá trị tính được theo bộ dữ liệu và công thức**, không phải khẳng định đã chạy lệnh ở môi trường người học. **Không có bằng chứng ngẫu nhiên hóa thực tế** từ bảng giả định; kết luận nhân quả không được tự suy ra từ p-value.

### 14.1. R: chẩn đoán phần dư, ngoại lệ và phương sai

~~~r
# Chạy sau khi đã tạo example và fit ở trên.
par(mfrow = c(1, 2))

plot(
  fitted(fit), residuals(fit),
  xlab = "Fitted (trung bình nhóm)",
  ylab = "Phần dư",
  main = "Phần dư theo fitted"
)
abline(h = 0, lty = 2)

qqnorm(
  residuals(fit),
  main = "QQ plot phần dư"
)
qqline(residuals(fit))

par(mfrow = c(1, 1))

# Xem biểu đồ hộp và số quan sát thô theo nhóm.
boxplot(
  minutes ~ group,
  data = example,
  xlab = "Quy trình",
  ylab = "Thời gian (phút)",
  main = "Phân phối thời gian theo quy trình"
)
stripchart(
  minutes ~ group,
  data = example,
  method = "jitter",
  vertical = TRUE,
  add = TRUE,
  pch = 16
)

# Kiểm tra hỗ trợ: không biến thành cổng pass/fail.
print(shapiro.test(residuals(fit)))
print(fligner.test(minutes ~ group, data = example))
~~~

Trong dữ liệu này, mỗi nhóm có cùng phân bố **độ lệch khỏi trung bình** \(-2,-1,0,1,2\), nên **phương sai mẫu mỗi nhóm bằng 2,5**. Nhưng **chỉ có 5 quan sát mỗi nhóm**, nên không nên nói “đã chứng minh phần dư chuẩn và mọi điều kiện đúng” dựa vào một kiểm định có p lớn.

Nếu biểu đồ có hình phễu, đuôi dài hoặc một vài điểm vượt trội, cần truy nguyên nguồn và cân nhắc phương pháp phù hợp, không xóa điểm chỉ để được “PASS”.

### 14.2. Sau F: hậu kiểm Tukey

Nếu kế hoạch là **so sánh tất cả cặp trung bình** A–B, A–C và B–C, và điều kiện mô hình equal-variance phù hợp, có thể dùng:

~~~r
pairwise_result <- TukeyHSD(
  fit,
  which = "group",
  conf.level = 0.95
)
print(pairwise_result)
~~~

Tukey HSD cung cấp chênh lệch cặp, **khoảng tin cậy đồng thời** và p-value đã điều chỉnh cho một họ so sánh cặp trong mô hình phù hợp. Trong ví dụ, chênh lệch **C − A = +4 phút** lớn nhất; việc cặp nào vượt ngưỡng có ý nghĩa cần đọc trực tiếp đầu ra hậu kiểm, **không giả định mọi cặp đều khác chỉ vì ANOVA tổng thể có p nhỏ**.

Nếu chỉ quan tâm so sánh **B và C với A (đối chứng)**, phương pháp kiểu **Dunnett** hoặc các contrast có kế hoạch có thể hiệu quả hơn việc mặc định kiểm định mọi cặp. Việc lựa chọn nên được định trước theo quyết định kinh doanh.

## 15. R: Welch ANOVA và các lựa chọn khi giả định không phù hợp

Trong R, Welch one-way có thể thực hiện bằng hàm chuẩn:

~~~r
# Dữ liệu minh họa phương sai khác nhau
heterogeneous <- data.frame(
  group = factor(
    rep(c("A", "B", "C"), each = 6),
    levels = c("A", "B", "C")
  ),
  minutes = c(
    9, 10, 10, 11, 9, 11,          # Nhóm A: rất ít phân tán
    5, 8, 11, 14, 17, 20,         # Nhóm B: trải rộng hơn
    1, 2, 10, 15, 25, 35          # Nhóm C: lệch/đuôi dài
  )
)

print(
  aggregate(
    minutes ~ group,
    data = heterogeneous,
    FUN = function(x) c(
      n = length(x),
      mean = mean(x),
      sd = sd(x),
      median = median(x)
    )
  )
)

# Welch: không áp đặt phương sai bằng nhau.
welch <- oneway.test(
  minutes ~ group,
  data = heterogeneous,
  var.equal = FALSE
)
print(welch)

# Chỉ để nhìn chênh lệch với kiểm định F cổ điển;
# không dùng phép so p để chọn cái "có ý nghĩa".
classical <- aov(minutes ~ group, data = heterogeneous)
print(summary(classical))

# Một kiểm tra độ phân tán bổ sung, không phải phán quyết.
print(fligner.test(minutes ~ group, data = heterogeneous))
~~~

Vì nhóm C rất lệch, **Welch không tự loại hết rủi ro do phân phối và các điểm cực đoan**. Khi dữ liệu có outlier hợp lệ mạnh, nên kiểm tra các phương pháp robust hoặc mô hình phân phối khác theo estimand.

### 15.1. So sánh cặp sau Welch

Nếu vẫn cần so sánh **trung bình** giữa tất cả cặp và phương sai nhóm khác nhau:

- **Games–Howell** là một cách hậu kiểm quen thuộc với phương sai khác và cỡ nhóm có thể không bằng nhau, khi điều kiện phương pháp phù hợp.
- Có thể thực hiện **các Welch t-test theo cặp** với điều chỉnh Holm hoặc một phương pháp kiểm soát multiplicity phù hợp, nhưng cần phân biệt chúng với **Games–Howell** vì cách dựng khoảng đồng thời và giả định khác nhau.
- Nếu chỉ cần so sánh với đối chứng, có thể chọn phương pháp tương ứng với các contrast đó thay vì mọi cặp.

Ví dụ R dùng các t-test không gộp phương sai, điều chỉnh Holm:

~~~r
print(
  pairwise.t.test(
    x = heterogeneous$minutes,
    g = heterogeneous$group,
    p.adjust.method = "holm",
    pool.sd = FALSE
  )
)
~~~

Đây **không phải Games–Howell** và không tự cấp khoảng tin cậy đồng thời cho tất cả chênh lệch. Kết quả phù hợp hay không phụ thuộc cỡ mẫu, thiết kế và cách định nghĩa họ kiểm định.

### 15.2. Kruskal–Wallis có phải thay thế tự động?

Với các nhóm độc lập, **Kruskal–Wallis** dùng **thứ hạng** của outcome:

~~~r
print(
  kruskal.test(
    minutes ~ group,
    data = heterogeneous
  )
)
~~~

Nó thường được dùng khi dữ liệu lệch hoặc thứ bậc, nhưng giả thuyết về **phân phối thứ hạng** không đồng nhất với kiểm định “các trung bình bằng nhau”. Chỉ khi những điều kiện về hình dạng/phân phối phù hợp mới có thể diễn giải chênh lệch như thay đổi vị trí/median.

**Không dùng Kruskal–Wallis cho đo lặp cùng người.** Một lựa chọn xếp hạng theo khối khi cùng đối tượng trải qua k điều kiện là Friedman, với các điều kiện và ý nghĩa suy luận riêng.

## 16. R: factorial ANOVA và đọc tương tác trước main effects

Tạo dữ liệu từ phần 10, có 2 quy trình × 2 khu vực, mỗi tổ hợp đúng 3 yêu cầu:

~~~r
factorial_data <- data.frame(
  process = factor(
    rep(c("A", "B", "A", "B"), each = 3)
  ),
  region = factor(
    rep(c("Bắc", "Bắc", "Nam", "Nam"), each = 3)
  ),
  minutes = c(
    10, 11, 12, # A - Bắc
    12, 13, 14, # B - Bắc
    15, 16, 17, # A - Nam
    21, 22, 23  # B - Nam
  )
)

# Đảm bảo mỗi tổ hợp đều có 3 quan sát.
print(with(factorial_data, table(process, region)))
stopifnot(
  all(
    with(factorial_data, table(process, region))
    == 3L
  )
)

cell_means <- with(
  factorial_data,
  tapply(minutes, list(process, region), mean)
)
print(cell_means)
# A Bắc 11, B Bắc 13; A Nam 16, B Nam 22.

interaction_difference <- (
  cell_means["B", "Nam"] - cell_means["A", "Nam"]
) - (
  cell_means["B", "Bắc"] - cell_means["A", "Bắc"]
)
stopifnot(
  abs(interaction_difference - 4) < 1e-12
)

fit_factorial <- aov(
  minutes ~ process * region,
  data = factorial_data
)
print(summary(fit_factorial))

interaction.plot(
  x.factor = factorial_data$region,
  trace.factor = factorial_data$process,
  response = factorial_data$minutes,
  xlab = "Khu vực",
  ylab = "Thời gian trung bình (phút)",
  trace.label = "Quy trình"
)
~~~

Trong **thiết kế cân bằng** này, cách diễn giải main effects và interaction rõ hơn so với dữ liệu có ô lệch cỡ. **Đừng chuyển cách đọc kết quả từ bảng cân bằng sang bảng thực có ô trống hoặc nhóm rất khác nhau mà không xem lại giả thuyết và trọng số.**

Ở mô hình đầy đủ, từng trung bình của bốn ô được ước lượng. Với n=3 mỗi ô và độ lệch trong ô \(-1,0,+1\), tổng residual SS = 8 và df residual = \(12-4=8\), nên \(MS_E=1\). Tương tác khác biệt của hai chênh lệch là **4 phút**, minh họa quy trình B khác A nhiều hơn ở Nam.

### 16.1. Simple effects và contrast

Khi tương tác đáng chú ý, có thể ước lượng chênh B−A **riêng cho Bắc và Nam** và báo khoảng tin cậy phù hợp. Trong R có thể dùng dự báo/contrast từ mô hình hoặc một package estimated marginal means được tổ chức chấp thuận, kiểm tra kỹ phiên bản và trọng số.

Không phân tích bốn tổ hợp bằng một loạt kiểm định độc lập không kiểm soát rồi tuyên bố “tương tác” chỉ vì một khu vực có p<0,05 còn khu vực kia p>0,05. **Khác biệt giữa hai p-value không phải kiểm định của khác biệt giữa hai hiệu ứng.** Tương tác phải được kiểm tra **trực tiếp**.

## 17. R: dữ liệu đo lặp và mixed-design theo người dùng

Tình huống minh họa: **8 người**, mỗi người có điểm theo ba thời điểm. Bốn người thuộc A, bốn người thuộc B. Dữ liệu **hoàn chỉnh, cân bằng**, chỉ minh họa cách mã hóa thiết kế.

~~~r
ids <- sprintf("U%02d", 1:8)
phases <- c("baseline", "week1", "week2")

long <- data.frame(
  user_id = factor(rep(ids, each = 3)),
  group = factor(
    rep(c(rep("A", 4), rep("B", 4)), each = 3)
  ),
  phase = factor(
    rep(phases, times = 8),
    levels = phases
  ),
  score = c(
    16, 15, 14,   # A U01
    15, 14, 14,   # A U02
    17, 16, 15,   # A U03
    14, 14, 13,   # A U04
    16, 13, 10,   # B U05
    15, 12, 10,   # B U06
    17, 14, 11,   # B U07
    14, 12, 9     # B U08
  )
)

# Mỗi user có ba timepoints, và một group cố định.
stopifnot(
  nrow(long) == 24L,
  all(table(long$user_id, long$phase) == 1L),
  all(
    tapply(
      as.character(long$group),
      long$user_id,
      function(x) length(unique(x))
    ) == 1L
  )
)

# Bảng trung bình theo group × phase
print(
  with(
    long,
    tapply(score, list(group, phase), mean)
  )
)

# Mixed ANOVA với error strata cho người dùng/đo lặp.
fit_mixed <- aov(
  score ~ group * phase + Error(user_id / phase),
  data = long
)
print(summary(fit_mixed))
~~~

Đây là **ví dụ kỹ thuật trên mẫu hoàn chỉnh**, không phải bằng chứng rằng thiết kế thỏa sphericity hoặc có hiệu ứng can thiệp. Nếu phase có ba mức, cần kiểm tra và cân nhắc **Greenhouse–Geisser/Huynh–Feldt** hoặc phương pháp repeated/mixed phù hợp khi sphericity không đáp ứng. Hàm **aov() với Error()** không tự động xử lý mọi vấn đề mất dữ liệu, covariance không chuẩn hay điều chỉnh sphericity theo mong muốn.

### 17.1. Một ví dụ Friedman khi chỉ muốn so sánh thứ hạng theo người

Với đúng dữ liệu hoàn chỉnh có **một phép đo mỗi người mỗi phase**, có thể dựng ma trận cho kiểm định Friedman:

~~~r
wide <- reshape(
  long[, c("user_id", "phase", "score")],
  idvar = "user_id",
  timevar = "phase",
  direction = "wide"
)

wide <- wide[order(wide$user_id), ]
scores <- as.matrix(
  wide[, paste0("score.", phases)]
)

print(friedman.test(scores))
~~~

**Cảnh báo:** Ví dụ Friedman này **gộp cả hai nhóm A/B**, nên kiểm tra xếp hạng theo thời điểm **không** trả lời câu hỏi tương tác group × phase. Không lấy kết quả Friedman như một cách “thay thế toàn bộ mixed ANOVA” nếu câu hỏi chính là đường thay đổi A khác B thế nào.

Với dữ liệu thực có mất theo dõi, thời điểm lệch, nhiều số 0, hoặc người có số lần đo khác nhau, nên chọn mô hình với cấu trúc phụ thuộc và missingness được nêu rõ, kiểm chứng bằng data QA và sensitivity analysis.


## 18. Python: one-way ANOVA, chẩn đoán và hậu kiểm cơ bản

Đối với dữ liệu **nhóm độc lập có phương sai gần phù hợp**, Python có thể dùng **SciPy** để tính kiểm định F cổ điển và **statsmodels** để trình bày bảng ANOVA hoặc Tukey. Ví dụ này tự chứa nhưng cần cài các gói tương ứng và kiểm tra phiên bản trong môi trường triển khai.

~~~python
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.stats.anova import anova_lm
from statsmodels.stats.multicomp import pairwise_tukeyhsd

d = pd.DataFrame({
    "group": ["A"] * 5 + ["B"] * 5 + ["C"] * 5,
    "minutes": [
        8, 9, 10, 11, 12,
        10, 11, 12, 13, 14,
        12, 13, 14, 15, 16
    ],
})

# Kiểm tra số nhóm, biến kết quả và số quan sát.
assert d["group"].nunique() == 3
assert d["minutes"].notna().all()

description = d.groupby("group")["minutes"].agg(
    ["size", "mean", "std", "median"]
)
print(description)

samples = [
    d.loc[d["group"].eq(g), "minutes"].to_numpy()
    for g in ["A", "B", "C"]
]

f_stat, p_value = stats.f_oneway(*samples)
print("One-way F:", f_stat)
print("p-value:", p_value)

# Bảng từ hồi quy tuyến tính tương ứng ANOVA.
lm = ols("minutes ~ C(group)", data=d).fit()
print(anova_lm(lm, typ=2))

# Hỗ trợ kiểm tra phương sai giữa các nhóm.
print(
    stats.levene(*samples, center="median")
)

# Tukey khi mô hình equal variance và các giả định phù hợp.
print(
    pairwise_tukeyhsd(
        endog=d["minutes"],
        groups=d["group"],
        alpha=0.05
    )
)

assert np.isclose(f_stat, 8.0)
assert np.isclose(p_value, (3 / 7) ** 6)
~~~

**Điểm cần phân biệt:** Hàm **scipy.stats.f_oneway** trong ví dụ trên được dùng theo cách chuẩn để thực hiện **one-way ANOVA cổ điển**. Không mặc định rằng mọi phiên bản SciPy đều có chung cách gọi một biến thể Welch; khi cần Welch, hãy dùng API/phiên bản đã được xác minh hoặc R **oneway.test(..., var.equal=FALSE)** như phần 15.

**statsmodels** và **SciPy** có nhiều hàm cho ANOVA, mô hình tuyến tính và so sánh hậu kiểm nhưng **hàm chung tên không bảo đảm cùng giả định, SS hoặc cách xử lý missing**. Nếu làm báo cáo nhiều lần, ghi phiên bản thư viện, công thức mô hình, cách lọc dòng và dạng so sánh.

### 18.1. Nếu dùng Python cho factorial

Với một DataFrame có cột process, region và minutes, một mô hình đầy đủ:

~~~python
from statsmodels.formula.api import ols
from statsmodels.stats.anova import anova_lm

# factorial_data: DataFrame đã kiểm tra grain,
# có process, region, minutes và đủ ô kết hợp.
model = ols(
    "minutes ~ C(process) * C(region)",
    data=factorial_data
).fit()

print(anova_lm(model, typ=2))
~~~

Dòng trên là **mẫu API**; biến factorial_data cần được tạo từ dữ liệu tương ứng (ví dụ phần 16 nếu chuyển từ R sang pandas). Việc chọn **typ=2** trong ví dụ **không là khuyến nghị phổ quát cho mô hình không cân bằng có tương tác**. Trước khi sử dụng, cần định nghĩa hypothesis, kiểm tra ô trống, contrast coding và loại SS phù hợp.

### 18.2. Khi nào code trả p-value mà không nên dùng?

Một hàm có thể trả p-value dù:

- Những dòng bị JOIN nhân bản.
- Các request cùng user/chi nhánh phụ thuộc.
- Một nhóm có n cực nhỏ.
- Có thiếu dữ liệu không ngẫu nhiên giữa nhóm.
- Nhóm được phân sau khi kết quả xảy ra.
- Outcome không phù hợp ANOVA Gaussian.
- Dữ liệu được theo dõi liên tục và nhiều lần dừng ở p<0,05.

Do vậy, **mã chạy thành công là kiểm tra kỹ thuật**, không thay thế **đúng thiết kế, đúng quần thể và đúng giả định**.

## 19. ANOVA tổng thể, hậu kiểm, contrast và nhiều phép so sánh

Sau khi xem một bảng ANOVA, cần xác định **họ giả thuyết** đang cần kiểm tra.

Với ba nhóm A, B, C, nếu muốn kiểm tra **mọi cặp**, có ba chênh lệch:

\[
\mu_A-\mu_B,\quad
\mu_A-\mu_C,\quad
\mu_B-\mu_C.
\]

Với **10 nhóm**, số cặp tăng thành \(10(10-1)/2=45\). Nếu kiểm định từng cặp độc lập ở ngưỡng 0,05 mà không quản lý family-wise error hoặc false discovery phù hợp, khả năng có kết quả dương tính giả trong nhiều kiểm định tăng lên.

### 19.1. Chọn hậu kiểm theo mục tiêu và giả định

| Nhu cầu | Phương pháp có thể phù hợp | Cần nhớ |
| --- | --- | --- |
| Tất cả cặp, nhóm độc lập, equal variance | **Tukey HSD** / Tukey–Kramer khi điều kiện tương ứng | Khoảng và p điều chỉnh trong họ cặp |
| Mọi cặp, phương sai khác, nhóm độc lập | **Games–Howell** | Không dùng Tukey cổ điển như chắc chắn hợp lệ |
| Các mức so với một đối chứng | **Dunnett** hoặc contrasts có kế hoạch | Không cần kiểm định mọi cặp |
| Một số contrasts được xác định trước | Ước lượng contrasts với phương pháp và multiplicity thích hợp | Ghi rõ trước hay sau EDA |
| Nhiều t-test được định nghĩa và cần kiểm soát FWER | **Holm** trên p-values tương ứng | Mục đích và giả định từng kiểm định vẫn phải hợp lệ |
| Thăm dò nhiều giả thuyết và chấp nhận mục tiêu FDR | Thủ tục **Benjamini–Hochberg** trong điều kiện áp dụng | FDR khác family-wise error |
| So sánh phân phối hạng sau Kruskal–Wallis | Phương pháp hậu kiểm thứ hạng phù hợp | Không tự chuyển thành chênh trung bình |

**Omnibus F có p nhỏ không buộc mọi cặp phải có p nhỏ**, và **không nhất thiết phải đợi omnibus F nhỏ hơn 0,05 rồi mới được kiểm tra một contrast đã lập kế hoạch trước** nếu quy trình kiểm định được định nghĩa hợp lệ. Tránh thay đổi họ so sánh sau khi xem p-values mà vẫn trình bày như kế hoạch ban đầu.

### 19.2. Đọc chênh lệch ước lượng chứ không chỉ p-value

Thay vì “A khác C có ý nghĩa”, nên viết:

> “Trong mẫu này, thời gian xử lý trung bình của C **cao hơn A 4 phút**, với khoảng tin cậy cho chênh lệch được ước lượng theo mô hình và phương pháp điều chỉnh nhiều so sánh đã chọn.”

Nếu khoảng chưa được tính hoặc kiểm tra, **không bịa số cận dưới/cận trên**. Nêu rõ khoảng tin cậy là **theo cặp chưa điều chỉnh** hay **đồng thời có điều chỉnh**. Hai kiểu khoảng này không cùng ý nghĩa khi trình bày nhiều nhóm.

### 19.3. Khác biệt giữa “một nhóm có p<0,05” và “tương tác”

Khi phân tích hai phân khúc Bắc và Nam, thấy quy trình B khác A có ý nghĩa ở Nam nhưng không có ý nghĩa ở Bắc **không đủ** để kết luận hai hiệu ứng khác nhau. Câu hỏi tương tác là:

\[
(\mu_{B,\mathrm{Nam}}-\mu_{A,\mathrm{Nam}})
-
(\mu_{B,\mathrm{Bắc}}-\mu_{A,\mathrm{Bắc}})
=0\ ?
\]

Cần kiểm định/ước lượng **trực tiếp hiệu của hai chênh lệch**, không suy từ việc một p-value nằm dưới và một p-value nằm trên 0,05.

## 20. Thiết kế mẫu, thiếu dữ liệu và power khi so nhiều nhóm

ANOVA nâng cao còn là bài toán **thiết kế thu thập dữ liệu**, không chỉ phân tích sau khi có bảng.

### 20.1. Mẫu cân bằng và không cân bằng

Nếu có 30 yêu cầu thuộc A, 30 thuộc B, chỉ 3 thuộc C, trung bình và phương sai nhóm C có thể rất không ổn định. Nếu phương sai khác nhau cùng lúc, F cổ điển có thể nhạy với cấu trúc cỡ nhóm.

Trong thiết kế nghiên cứu, một phân bổ gần cân bằng thường hữu ích cho độ chính xác của nhiều contrast khi chi phí và phương sai tương đương. Nhưng không có quy tắc “luôn bắt buộc bằng nhau”; trong thử nghiệm thực tế có thể có chi phí khác nhau, biến động nhóm khác, ưu tiên đối chứng hoặc vấn đề đạo đức/kinh doanh.

**Báo n từng nhóm/cell**, không chỉ tổng N.

### 20.2. Cỡ mẫu không thể tính chỉ từ số nhóm

Để lập kế hoạch power cho ANOVA, cần tối thiểu:

- Hiệu ứng/mức chênh lệch tối thiểu có ý nghĩa kinh doanh.
- Độ phân tán dự kiến trong nhóm hoặc mô hình outcome.
- Mức ý nghĩa \(\alpha\) và power mục tiêu.
- Số nhóm, các contrast quan trọng và cách kiểm soát multiplicity.
- Cơ cấu phân bổ và số đơn vị **độc lập**.
- Nếu lặp/cụm: ICC, cấu trúc covariance, số cụm và thời điểm đo.
- Mức dữ liệu thiếu và khả năng không đáp ứng điều kiện.

**N lớn gồm nhiều dòng lặp không thay thế G cụm độc lập**. Ví dụ một quy trình chạy ở đúng một chi nhánh không tạo đủ bằng chứng tách quy trình khỏi chi nhánh, dù n yêu cầu trong chi nhánh rất lớn.

### 20.3. Missingness và complete-case bias

Nếu chỉ các yêu cầu có “thời gian hoàn tất” được đưa vào ANOVA, những yêu cầu chưa hoàn tất hoặc thất bại bị loại. Khi ấy, trung bình thời gian trong người đã hoàn tất **không đại diện** cho hiệu suất của tất cả yêu cầu.

Ví dụ quy trình C mất nhiều yêu cầu chưa được giải quyết hơn A, thì so sánh trung bình trên **những yêu cầu đã hoàn tất** có thể cho C trông “nhanh” vì các ca khó của C bị loại.

Cần chốt câu hỏi:

- Estimand có phải **thời gian giữa các yêu cầu hoàn tất**?
- Hay **thời gian đến khi hoàn tất** cho tất cả yêu cầu, có kiểm duyệt/không hoàn tất?
- Nếu có kiểm duyệt thời gian, có cần **survival analysis** hoặc mô hình thời gian đến sự kiện thay vì ANOVA trên ca hoàn tất?
- Có nguồn để kiểm tra tỷ lệ loại bỏ theo nhóm?

**Không dùng một biến Y bị chọn theo outcome rồi tuyên bố phản ánh hiệu suất của toàn bộ quần thể.**

### 20.4. Không tùy tiện dừng khi thấy p nhỏ

Nếu quan sát dữ liệu mỗi giờ và cứ khi nào p<0,05 thì dừng, **mức sai lầm loại I** của kế hoạch có thể khác mức danh nghĩa. Cần có kế hoạch dừng, thời lượng và phương pháp sequential/group-sequential hoặc điều chỉnh thích hợp. ANOVA không tự giải quyết vấn đề “peeking” từ dữ liệu trực tiếp.

## 21. Quy trình ra quyết định kiểm định theo thiết kế nhóm

Một nhóm có thể dùng quy trình sau để tránh tình trạng “chọn ANOVA trước, tìm lý do sau”.

### Bước 1 — Chốt quyết định và estimand

Viết một câu: “So sánh **trung bình số phút xử lý** của yêu cầu đủ điều kiện ở A/B/C trong kỳ X” hay “so sánh **tỷ lệ yêu cầu xác nhận**”? Nếu là tỷ lệ nhị phân, cân nhắc phương pháp khác ANOVA chuẩn.

### Bước 2 — Phác sơ đồ thiết kế

Đánh dấu:

- Nhóm độc lập hay cùng người đo lặp?
- Một yếu tố hay nhiều yếu tố crossed?
- Có covariate trước điều trị?
- Đơn vị randomization là gì?
- Có người dùng/chi nhánh/tài sản lặp hoặc nested/multiway clustering không?

### Bước 3 — Xác minh nguồn, grain và độ đầy đủ

Đếm đúng đơn vị, kiểm tra trùng, test/bot, tỷ lệ outcome thiếu, cửa sổ quan sát, status hoàn tất và độ trễ nạp. Nếu sai estimand hoặc thiếu dữ liệu có hệ thống, **sửa nguồn trước khi tính p-value**.

### Bước 4 — Thống kê mô tả trước

Xuất n, mean, median, SD, phân vị theo nhóm/cell; xem boxplot, điểm thô, biểu đồ tương tác, quỹ đạo cá nhân nếu lặp.

### Bước 5 — Chọn mô hình phù hợp

One-way độc lập; Welch khi heteroskedastic phù hợp; factorial cho nhiều yếu tố và tương tác; repeated/mixed cho cùng người; ANCOVA khi có covariate trước can thiệp; clustered/mixed-effects cho dữ liệu phụ thuộc theo cụm. Nếu outcome nhị phân/đếm/censored, chọn họ mô hình phù hợp.

### Bước 6 — Chẩn đoán điều kiện

Xem độc lập từ **thiết kế**, phần dư/QQ plot, phương sai nhóm, ngoại lệ, cỡ nhóm, sphericity khi có đo lặp, missingness, ô trống và tính ước lượng được. Không dùng một p-value chẩn đoán làm giấy phép “mọi điều kiện đúng”.

### Bước 7 — Kiểm định giả thuyết đã nêu

Đọc F và df của **đúng term hoặc contrast** quan tâm. Nếu có tương tác, ưu tiên hiểu ý nghĩa tương tác trước khi giải thích main effects gộp.

### Bước 8 — Ước lượng chênh lệch, bất định, effect size

Báo trung bình nhóm, chênh lệch, CI thích hợp, eta/omega hoặc các effect size phù hợp, và số đơn vị/cụm; chọn hậu kiểm hoặc contrast theo mục tiêu.

### Bước 9 — Phân tích độ nhạy

Kiểm tra độ bền của kết luận khi đổi giả định hợp lý: Welch vs F cổ điển nếu phương sai khác; robust nếu outlier; so sánh có/không điểm xác nhận lỗi; xử lý missingness; điều chỉnh cấu trúc lặp/cụm. **Không chọn riêng kết quả cho p nhỏ nhất**.

### Bước 10 — Viết khuyến nghị với giới hạn

Nêu điều quan sát được, mức bất định, điều không thể kết luận và bước xác minh cần thiết. Nếu không có randomization hoặc cấu trúc cụm không đủ, không gán cho quy trình một hiệu ứng nhân quả chắc chắn.

## 22. Bài tập tự đối chiếu: chọn ANOVA, tính F và phản biện thiết kế

*Các tình huống dưới đây đều giả định và độc lập; không cộng dồn dữ liệu giữa các câu.*

### Phần A — Tính ANOVA một yếu tố bằng tay

Ba nhóm quy trình X/Y/Z, mỗi nhóm có **3 yêu cầu độc lập**, thời gian xử lý phút:

| Lần quan sát | X | Y | Z |
| --- | ---: | ---: | ---: |
| 1 | 4 | 6 | 8 |
| 2 | 5 | 7 | 9 |
| 3 | 6 | 8 | 10 |

Giả sử trong bài tập, dữ liệu không thiếu và được coi là có các điều kiện cần để dùng kiểm định F cổ điển.

1. Tính trung bình từng nhóm và trung bình chung.
2. Tính between SS, within SS và total SS.
3. Tính df giữa nhóm, df phần dư, MS và F.
4. Xác định p-value đuôi phải cho F(2,6), viết kết luận ở \(\alpha=0,05\) **theo đúng giới hạn giả định**.
5. Tính eta squared và omega squared; giải thích vì sao chúng không chứng minh tác động nhân quả.
6. Có thể kết luận cả ba cặp X–Y, X–Z, Y–Z đều khác có ý nghĩa từ F tổng thể không?
7. Nếu ba cột thực chất là **ba lần đo trên cùng 3 nhân viên**, cách chọn ANOVA có thay đổi không?

### Phần B — Chọn phương pháp cho bảy tình huống

| Tình huống | Thiết kế |
| --- | --- |
| **B1** | Ba quy trình, đơn vị yêu cầu độc lập, Y liên tục; số nhóm cân bằng, phương sai tương tự |
| **B2** | Ba quy trình, đơn vị độc lập; nhóm có phương sai rất khác và n không cân bằng |
| **B3** | Cùng 24 nhân viên được đo ở trước, tuần 1 và tuần 2 |
| **B4** | Người dùng được randomize A/B, điểm đo ba lần ở mỗi người |
| **B5** | Hai factor kênh (A/B) và vùng (Bắc/Nam), đủ dữ liệu mọi ô; quan tâm tương tác |
| **B6** | Mỗi quy trình áp dụng cho đúng một chi nhánh; mỗi chi nhánh có 800 yêu cầu |
| **B7** | Ba nhóm cần so sánh tỷ lệ chuyển đổi 0/1, không phải trung bình phút |

Hãy chọn cách phân tích ban đầu phù hợp hơn và nêu **một rủi ro thiết kế** cho mỗi tình huống.

### Phần C — Diễn giải kết quả hai yếu tố

Trong một dữ liệu khác, quy trình B − A có chênh trung bình **+2 phút tại Bắc** và **+6 phút tại Nam**. Tính hiệu giữa hai chênh lệch và giải thích câu “B chậm hơn A giống nhau ở mọi vùng” có phù hợp không.

### Lời giải để tự đối chiếu

**A1 — Trung bình.** X = **5**, Y = **7**, Z = **9**, chung = **7**.

**A2 — Tổng bình phương.**

\[
SS_B=3(5-7)^2+3(7-7)^2+3(9-7)^2
=12+0+12=\boxed{24}.
\]

Mỗi nhóm có độ lệch \(-1,0,+1\), bình phương cộng bằng 2, nên:

\[
SS_W=2+2+2=\boxed{6},\qquad
SS_T=\boxed{30}.
\]

**A3 — Bậc tự do và F.**

\[
df_B=3-1=2,\quad df_W=9-3=6,
\]

\[
MS_B=24/2=12,\quad MS_W=6/6=1,
\quad F=\boxed{12}.
\]

**A4 — p-value và kết luận.** Với F(2,6):

\[
p=P(F_{2,6}\ge12)
=\left(\frac{6}{6+2\cdot12}\right)^3
=(0{,}2)^3=\boxed{0{,}008}.
\]

Nếu điều kiện mô hình phù hợp, bác bỏ \(H_0\) tất cả trung bình bằng nhau ở \(\alpha=0,05\). Không diễn giải đây là xác suất có 99,2% một quy trình gây ra thời gian cao hơn.

**A5 — Effect size.**

\[
\eta^2=SS_B/SS_T=24/30=\boxed{0{,}8}.
\]

\[
\omega^2=
\frac{24-2(1)}{30+1}
=\frac{22}{31}
\approx\boxed{0{,}7097}.
\]

Hai số mô tả mức phân rã/ước lượng effect theo mô hình, không tự chứng minh quan hệ nhân quả.

**A6 — So sánh cặp.** **Không.** F tổng thể chỉ cho biết ít nhất một trung bình khác. Muốn biết cặp nào, tính contrasts/hậu kiểm có điều chỉnh phù hợp; đồng thời xem chênh lệch và CI.

**A7 — Cùng người đo lặp.** **Có thay đổi.** Nếu là 3 lần đo trên đúng 3 nhân viên, dữ liệu là **repeated-measures**, không phải nhóm độc lập. Cần phương pháp theo cặp/khối, kiểm tra sphericity khi k=3 hoặc chọn mô hình tương ứng. Với **chỉ 3 người**, bằng chứng suy luận rất hạn chế, bất kể có 9 dòng.

**B1.** One-way ANOVA cổ điển có thể phù hợp nếu độc lập và phần dư/thiết kế đáp ứng. Rủi ro: nhóm có khác độ khó yêu cầu hoặc thiếu outcome hay không?

**B2.** Xem **Welch one-way ANOVA**, với chẩn đoán ngoại lệ và phân phối; hậu kiểm unequal variance nếu cần. Rủi ro: nhóm n rất nhỏ và phương sai lớn có thể làm kết quả thiếu ổn định.

**B3.** **Repeated-measures ANOVA** hoặc mixed-effects. Rủi ro: dữ liệu thiếu theo thời gian, sphericity, thay đổi ngoài can thiệp.

**B4.** **Mixed-design ANOVA** hoặc mô hình repeated/mixed tương ứng, quan tâm group × time. Rủi ro: một user được đo ba lần nhưng bị tính như ba user độc lập.

**B5.** **Factorial/two-way ANOVA** với tương tác, sau đó simple effects/contrasts phù hợp. Rủi ro: nếu kênh không được randomize, confounding theo khu vực/cơ cấu khách.

**B6.** **Không thể tách đáng tin hiệu ứng quy trình khỏi hiệu ứng chi nhánh** chỉ với một chi nhánh mỗi quy trình. Cần thiết kế và nhiều chi nhánh được phân bổ, hoặc phát biểu chỉ mô tả; 800 yêu cầu/chi nhánh không thay thế số cụm.

**B7.** Y nhị phân, nên xem **GLM nhị thức/logistic** hoặc kiểm định tỷ lệ/thiết kế phù hợp; không mặc định dùng ANOVA Gaussian cổ điển. Rủi ro: dữ liệu chuyển đổi thiếu khác nhóm, hoặc nhiều yêu cầu trên cùng người.

**C — Tương tác.**

\[
(6\text{ phút})-(2\text{ phút})=\boxed{4\text{ phút}}.
\]

Chênh lệch quy trình B–A lớn hơn **4 phút tại Nam so với Bắc** trong mô tả, nên phát biểu “giống nhau ở mọi vùng” **không phù hợp với các trung bình quan sát**. Tuy nhiên, cần kiểm định/ước lượng tương tác, CI và xem thiết kế trước khi kết luận chênh lệch này đại diện cho quần thể hoặc do quy trình gây ra.

## 23. Checklist ANOVA trước khi gửi kết luận

- [ ] Câu hỏi kinh doanh xác định rõ biến kết quả và trung bình/estimand cần so sánh.
- [ ] Nhóm/factor, mức, đơn vị đo và thời gian đã được định nghĩa.
- [ ] Đã vẽ sơ đồ: **độc lập, đo lặp, crossed, nested hay mixed**.
- [ ] Biết đơn vị randomization và số đơn vị/cụm thực sự độc lập.
- [ ] Kiểm tra một dòng trên grain đúng, khóa duy nhất và JOIN không nhân dữ liệu.
- [ ] Biết số quan sát theo **từng nhóm và từng ô tổ hợp**.
- [ ] Đã kiểm tra dữ liệu test, missingness, hoàn tất và cửa sổ quan sát.
- [ ] Outcome có bản chất phù hợp mô hình Gaussian ANOVA hoặc đã chọn phương pháp khác.
- [ ] Có bảng mô tả n, mean, median, SD, min/max và/hoặc phân vị theo nhóm.
- [ ] Có biểu đồ dữ liệu thô/boxplot và biểu đồ tương tác khi thích hợp.
- [ ] Điều kiện **độc lập** được xem từ thiết kế, không chỉ kiểm định thống kê.
- [ ] Phần dư được kiểm tra bằng biểu đồ và đánh giá ngoại lệ có ảnh hưởng.
- [ ] Phương sai nhóm được xem xét; dùng Welch khi phù hợp, không ép chọn F cổ điển.
- [ ] Với đo lặp từ ba mức trở lên, đã xem **sphericity** và lựa chọn hiệu chỉnh/mô hình phù hợp.
- [ ] Với cụm/nested, không coi event lặp là các đơn vị độc lập.
- [ ] Nếu thiết kế không cân bằng, đã xác định SS, contrasts và cơ cấu tham chiếu.
- [ ] Nếu có tương tác, không kết luận chỉ dựa trên main effects gộp.
- [ ] Omnibus F được đọc đúng: **ít nhất một trung bình khác**, không phải mọi cặp.
- [ ] Hậu kiểm/contrasts phù hợp mục tiêu và kiểm soát **nhiều phép so sánh**.
- [ ] Kết quả gồm trung bình, chênh lệch, CI, F, df, p-value và kích thước hiệu ứng khi phù hợp.
- [ ] Không đọc p-value là xác suất H0 đúng/sai hoặc xác suất quy trình chắc chắn hiệu quả.
- [ ] Có phân tích độ nhạy nếu ngoại lệ, heteroskedasticity, missingness hay cluster là rủi ro.
- [ ] Không suy nhân quả từ thiết kế quan sát chỉ vì có ANOVA.
- [ ] Bản báo cáo có dữ liệu nguồn/snapshot, mốc chốt, phiên bản mã và giới hạn suy luận.
- [ ] Khuyến nghị gắn với mức chênh lệch có ý nghĩa kinh doanh, chi phí, rủi ro và bước kiểm chứng tiếp theo.

**Ghi nhớ:** **Chọn ANOVA từ thiết kế nhóm, không từ số lượng cột trong bảng.** ANOVA cổ điển phù hợp với những điều kiện cụ thể; Welch xử lý phương sai khác ở nhóm độc lập; factorial giúp xem tương tác; repeated/mixed giúp xử lý phép đo trong cùng đối tượng; và dữ liệu theo cụm có thể cần mô hình/phương sai khác. Dù dùng R hay Python, luôn kiểm tra đơn vị độc lập, chất lượng dữ liệu, phần dư, phương sai và câu hỏi kinh doanh trước khi diễn giải F, p-value hay đưa ra quyết định triển khai.
