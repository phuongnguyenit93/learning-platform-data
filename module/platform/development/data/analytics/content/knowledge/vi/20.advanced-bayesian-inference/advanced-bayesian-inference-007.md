# Posterior predictive check để kiểm tra độ phù hợp mô hình

Một mô hình Bayes dự đoán tỷ lệ xác nhận yêu cầu thuê là **50%**. Tỷ lệ quan sát trong dữ liệu cũng **50%**. Vậy mô hình đã phù hợp chưa? Chưa chắc. Giả sử trong 20 ngày, mỗi ngày có 10 yêu cầu: **10 ngày không có yêu cầu nào được xác nhận và 10 ngày còn lại xác nhận cả 10 yêu cầu**. Trung bình tổng thể đúng 50%, nhưng mô hình coi mọi yêu cầu có xác suất thành công gần 50% như nhau sẽ hầu như không sinh ra chuỗi ngày toàn 0 hoặc toàn 10 như vậy.

**Posterior predictive check (PPC)** là phương pháp kiểm tra mô hình Bayes bằng cách đặt câu hỏi: *Nếu mô hình cùng phân phối hậu nghiệm tham số của nó mô tả dữ liệu đủ tốt, những bộ dữ liệu mới do mô hình sinh ra sẽ trông như thế nào? Chúng có tái tạo được những đặc điểm quan trọng của dữ liệu thực không?*

Đây là bài thuộc chương **Suy luận Bayes nâng cao** của module **DATA_ANALYTICS**, nơi nhà phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, đánh giá thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. PPC giúp phát hiện mô hình bỏ sót biến thiên, cấu trúc nhóm, đuôi phân phối, tỷ lệ giá trị 0, tính mùa vụ hoặc những đặc điểm ảnh hưởng trực tiếp đến quyết định kinh doanh. **PPC là một chẩn đoán mô hình, không phải giấy chứng nhận mô hình đúng và cũng không tự chứng minh quan hệ nhân quả.**

Sau bài học, người học có thể:

- Phân biệt **prior predictive**, **posterior predictive**, **ước lượng fitted**, **kiểm định độ phù hợp**, **dự báo ngoài mẫu** và **kiểm tra chất lượng dữ liệu**.
- Diễn giải công thức \(p(\tilde y\mid y)\) và tạo các bản sao dữ liệu \(\tilde y\) từ các mẫu tham số hậu nghiệm.
- Chọn **thống kê kiểm tra** \(T(y)\) gắn với câu hỏi kinh doanh và cấu trúc dữ liệu: trung bình, phương sai, cực trị, tỷ lệ 0, sai khác theo phân khúc hoặc theo thời gian.
- Tính tay một ví dụ **Beta–Binomial** và nhận ra mô hình có thể khớp tỷ lệ gộp nhưng thất bại nặng ở phân bố ngày.
- Thực hiện PPC bằng **Python và R** với ví dụ tự chứa, số hạt giống ngẫu nhiên và kiểm tra số học.
- Đọc đúng **posterior predictive p-value**, tránh xem đó là p-value frequentist thông thường hoặc xác suất mô hình đúng.
- Thiết kế PPC theo **đơn vị quan sát, số cơ hội, nhóm, thời gian, missingness và cấu trúc phụ thuộc**.
- Dùng kết quả PPC để xác định những giả định cần sửa và những bài kiểm tra dự báo/kiểm định tiếp theo, không tự động chọn mô hình phức tạp nhất.

## 1. PPC trả lời câu hỏi gì và không trả lời câu hỏi gì?

Giả sử một mô hình Bayes dự báo số yêu cầu thuê thành công trong ngày. PPC không chỉ so **dự báo trung bình** với trung bình thực, mà còn hỏi liệu mô hình tái tạo được những **đặc trưng liên quan đến vận hành** hay không.

| Câu hỏi | PPC có thể hỗ trợ? | Giới hạn |
| --- | --- | --- |
| Mô hình tái tạo được **trung bình** số xác nhận mỗi ngày? | Có, so trung bình quan sát và mô phỏng | Khớp trung bình không bảo đảm khớp cấu trúc |
| Mô hình có tạo đủ ngày **không có chuyển đổi**? | Có, kiểm tra tần suất số 0 | Cần định nghĩa ngày đủ cơ hội quan sát |
| Mô hình dự đoán đúng **biến thiên giữa ngày/nhà cung cấp**? | Có, kiểm tra phương sai, IQR và hiệu ứng nhóm | Phải sinh dữ liệu theo cùng cấu trúc |
| Mô hình khớp cả **đuôi dài hoặc giá trị cực đoan**? | Có, kiểm tra quantile, maximum, tỷ lệ vượt ngưỡng | Một vài cực trị hiếm có bất định lớn |
| Mô hình dự đoán tốt cho **khách hàng tương lai**? | PPC trong mẫu chỉ gợi ý | Cần kiểm tra ngoài mẫu, chia kỳ hoặc LOO phù hợp |
| Mô hình ước lượng tham số **ổn định**? | Không đủ | Kiểm tra hội tụ và hiệu quả lấy mẫu posterior |
| Mô hình có tác động **nhân quả**? | Không | Cần thiết kế và giả định suy luận nhân quả riêng |
| Nguồn có ghi nhận đủ các yêu cầu **thất bại**? | Không thể biết chỉ từ log đã chọn | Cần đối soát nguồn và data QA |

**Phân biệt quan trọng:** PPC phát hiện sự không phù hợp **giữa mô hình và dữ liệu quan sát đã đưa vào**. Nếu dữ liệu đầu vào bị thiên lệch chọn mẫu, mô hình có thể vượt PPC rất đẹp mà vẫn mô tả sai quần thể kinh doanh thực sự cần biết.

## 2. Chuỗi suy luận Bayes từ prior đến dữ liệu mô phỏng

Một mô hình Bayes có các thành phần:

1. **Prior:** \(p(\theta)\), thông tin/giả định về tham số trước khi dùng dữ liệu hiện tại.
2. **Likelihood:** \(p(y\mid\theta,M)\), cơ chế tạo dữ liệu được giả định trong mô hình \(M\).
3. **Posterior:** \(p(\theta\mid y,M)\), phân phối tham số sau khi cập nhật từ dữ liệu quan sát.
4. **Posterior predictive:** \(p(\tilde y\mid y,M)\), phân phối dữ liệu **mới được mô hình giả lập** có tích hợp bất định tham số.

Theo quy tắc Bayes:

\[
p(\theta\mid y,M)
\propto p(y\mid\theta,M)p(\theta\mid M).
\]

Phân phối dự báo hậu nghiệm:

\[
\boxed{
p(\tilde y\mid y,M)
=\int p(\tilde y\mid\theta,M)\,
p(\theta\mid y,M)\,d\theta.
}
\]

Ký hiệu \(\tilde y\) thường được dùng cho **dữ liệu tái tạo** (*replicated data*). Tích phân cho thấy không chỉ thay tham số bằng một ước lượng điểm, mà cần xét **nhiều giá trị tham số khả dĩ theo posterior** và sự ngẫu nhiên của outcome.

### 2.1. Quy trình mô phỏng PPC

~~~text
Dữ liệu quan sát y và thiết kế X, n, nhóm, thời gian
                     |
                     v
      Fit mô hình -> p(theta | y, M)
                     |
          Lấy theta^(s) từ posterior
                     |
          Sinh y_rep^(s) ~ p(. | theta^(s), M)
                     |
      Tính T(y_rep^(s)) và T(y) tương ứng
                     |
       Vẽ phân bố T_rep, đánh dấu T_obs
                     |
       Diễn giải lệch ở đâu -> điều tra mô hình/nguồn
~~~

Trong mỗi lượt mô phỏng \(s\):

\[
\theta^{(s)}\sim p(\theta\mid y,M),\qquad
\tilde y^{(s)}\sim p(\tilde y\mid\theta^{(s)},M).
\]

Sau đó so một hoặc nhiều thống kê:

\[
T_{\mathrm{obs}}=T(y),\quad
T_{\mathrm{rep}}^{(s)}=T(\tilde y^{(s)}).
\]

**Phải giữ lại phần ngẫu nhiên của outcome.** Nếu chỉ tính \(E[Y\mid\theta^{(s)}]\), đó là mô phỏng của **trung bình có điều kiện**, không phải mô phỏng dữ liệu có nhiễu quan sát đầy đủ.

### 2.2. Prior predictive và posterior predictive không giống nhau

**Prior predictive check** mô phỏng:

\[
p(\tilde y\mid M)
=\int p(\tilde y\mid\theta,M)p(\theta\mid M)\,d\theta.
\]

Nó giúp xem trước khi fit liệu prior + likelihood cho ra những tập dữ liệu quá phi lý về nghiệp vụ không: ví dụ doanh thu tăng đến hàng nghìn tỷ, tỷ lệ 0/1 không hợp lý, hoặc thời gian phản hồi âm.

**Posterior predictive check** dùng posterior sau khi quan sát dữ liệu. Nó hỏi mô hình **sau khi đã học từ dữ liệu** có thể tái tạo những mẫu hình quan trọng nào.

Không dùng posterior predictive để biện hộ rằng prior ban đầu hợp lý; hai câu hỏi phải được kiểm tra riêng.

## 3. Thiết kế dữ liệu được giữ cố định trong PPC như thế nào?

Khi kiểm tra mô hình cho dữ liệu có thiết kế quan sát, điều quan trọng là **mô phỏng một bộ dữ liệu mới theo cùng các điều kiện quan sát hợp lệ**:

- Nếu mỗi ngày có \(n_g\) yêu cầu, mô phỏng số thành công trong đúng \(n_g\) cơ hội ấy, không thay tùy ý số yêu cầu nếu mô hình chỉ dự báo xác suất thành công **có điều kiện trên n**.
- Nếu một số ngày có 10 yêu cầu còn ngày khác 1.000, giữ đúng vector \(n_g\) khi PPC chỉ xét mô hình thành công có điều kiện trên lượng cơ hội. Nếu mô hình dự báo cả số yêu cầu, phải sinh thêm số cơ hội theo cấu trúc của mô hình.
- Nếu có kênh, vùng, loại khách, ngày trong tuần hoặc biến nền \(X\) được xem là cố định, tái tạo outcome **theo các giá trị X của thiết kế đó**.
- Nếu có hiệu ứng theo user_id hay branch_id, xác định đang mô phỏng **cùng nhóm đã thấy** hay **nhóm mới**, vì hai mục tiêu có phân phối predictive khác nhau.
- Nếu dữ liệu bị kiểm duyệt (censoring), rút mẫu theo khung thời gian, được làm tròn hoặc chỉ quan sát sau một quy tắc lọc, cần mô phỏng hoặc áp dụng **cùng cơ chế quan sát** cho bản sao theo câu hỏi PPC.
- Nếu thiếu log/trùng/đếm sai do pipeline, PPC **không sửa dữ liệu nguồn**. Cần kiểm toán hoặc mô hình hóa cơ chế missingness khi có cơ sở, không dùng mô phỏng để hợp thức hóa nguồn sai.

**Định nghĩa \(T\) và dữ liệu cần tái tạo phải thống nhất.** Ví dụ muốn kiểm tra “tỷ lệ ngày có 0 xác nhận”, đơn vị là **ngày** và số yêu cầu ngày đó phải được biết; không tính số 0 ở một bảng tổng hợp chỉ chứa những ngày có sự kiện thành công.

## 4. Ví dụ Beta–Binomial: tổng tỷ lệ khớp nhưng mô hình sai cấu trúc

Ta xét một mô hình Bayes cho số yêu cầu được xác nhận đúng hạn trong một ngày.

### 4.1. Dữ liệu giả định

Có **20 ngày**, mỗi ngày đúng **10 yêu cầu hợp lệ**. Trong dữ liệu minh họa, 10 ngày đầu có **0 yêu cầu được xác nhận**, 10 ngày sau có **10 yêu cầu được xác nhận**:

| Khoảng ngày | Số ngày | Số yêu cầu mỗi ngày | Số thành công mỗi ngày | Tổng thành công |
| --- | ---: | ---: | ---: | ---: |
| Ngày 1–10 | 10 | 10 | 0 | 0 |
| Ngày 11–20 | 10 | 10 | 10 | 100 |
| **Toàn bộ** | **20** | — | — | **100/200** |

Tổng có **200 yêu cầu**, **100 thành công**, **100 không thành công**. Tỷ lệ quan sát:

\[
\hat p_{\mathrm{all}}=\frac{100}{200}=\boxed{0{,}50}.
\]

Số thành công trung bình mỗi ngày: \(100/20=\boxed{5}\).

Nhưng biến thiên giữa ngày rất lớn: 10 ngày toàn 0, 10 ngày toàn 10. Phương sai **mẫu** của 20 số đếm ngày là:

\[
s_y^2=
\frac{10(0-5)^2+10(10-5)^2}{20-1}
=\frac{500}{19}
\approx\boxed{26{,}3158}.
\]

Tỷ lệ ngày có **kết quả cực đoan** (0/10 hoặc 10/10) là **20/20 = 100%**.

**Đây là dữ liệu giả định để bộc lộ lỗi mô hình**, không phải dữ liệu hoạt động thật. Việc 10 ngày đầu khác hoàn toàn 10 ngày sau cũng gợi ý **thay đổi chế độ theo thời gian**, chứ không chỉ overdispersion.

### 4.2. Mô hình đơn giản được đưa ra kiểm tra

Giả sử với mọi ngày \(g=1,\ldots,20\):

\[
y_g\mid p \ \overset{\mathrm{ind}}{\sim}\
\operatorname{Binomial}(n_g=10,p).
\]

Tức có **một xác suất p chung cho mọi yêu cầu trong mọi ngày**, và các quan sát độc lập có điều kiện trên p, theo mô hình.

Chọn prior đơn giản:

\[
p\sim\operatorname{Beta}(1,1).
\]

Mô hình này không có tham số riêng theo ngày, không có hiệu ứng thời gian và không mô tả việc 10 ngày đầu/10 ngày cuối khác nhau.

### 4.3. Posterior có vẻ rất gọn

Theo tính liên hợp Beta–Binomial, với \(S=100\) thành công và \(F=100\) thất bại:

\[
p\mid y\sim
\operatorname{Beta}(1+S,1+F)
=\boxed{\operatorname{Beta}(101,101)}.
\]

Trung bình posterior:

\[
E[p\mid y]=\frac{101}{101+101}=\boxed{0{,}5}.
\]

Posterior tập trung khá gần 0,5, nên nếu chỉ xem **tỷ lệ gộp** hoặc trung bình tham số, mô hình trông hợp dữ liệu.

**Nhưng** likelihood trên sử dụng 200 quan sát như kết quả có cùng p và độc lập có điều kiện trên p. Việc thu gọn thông tin thành 100 thành công/100 thất bại là **phù hợp về đại số trong mô hình đã giả định**, nhưng đã bỏ qua **mẫu hình ngày** mà nhà vận hành quan tâm. PPC sẽ cho thấy điều đó.

## 5. Dữ liệu tái tạo dưới mô hình Beta–Binomial trông thế nào?

Một bản sao PPC của **toàn bộ 20 ngày** phải được sinh như sau:

1. Rút **một** \(p^{(s)}\sim\operatorname{Beta}(101,101)\).
2. Với giá trị p này, sinh **20 số đếm ngày**:
   \[
   \tilde y_g^{(s)}
   \mid p^{(s)}
   \sim\operatorname{Binomial}(10,p^{(s)}),
   \quad g=1,\ldots,20.
   \]
3. Ghi lại thống kê: trung bình 20 ngày, phương sai, số ngày cực đoan, chênh lệch giữa nửa đầu và nửa sau.
4. Lặp lại nhiều lượt để có phân phối predictive của mỗi thống kê.

**Một p được dùng chung cho 20 ngày trong cùng bản sao**, vì mô hình giả định xác suất toàn cục. Không rút **20 p khác nhau độc lập từ posterior** trong cùng bản sao nếu mô hình chỉ có **một p chung**: làm vậy sẽ tạo cấu trúc phụ thuộc giả, không đúng posterior predictive joint distribution của mô hình.

### 5.1. Tính tay một mốc tham chiếu

Nếu p được cố định đúng bằng 0,5:

\[
P(Y_g=0\mid p=0{,}5)=(0{,}5)^{10}
=\frac{1}{1024},
\]

\[
P(Y_g=10\mid p=0{,}5)=(0{,}5)^{10}
=\frac{1}{1024}.
\]

Vậy:

\[
P(Y_g\in\{0,10\}\mid p=0{,}5)
=\frac{2}{1024}
=\boxed{0{,}001953125}.
\]

Với 20 ngày, số ngày cực đoan **kỳ vọng** khi p=0,5 là:

\[
20\times0{,}001953125
=\boxed{0{,}0390625\text{ ngày}}.
\]

Dữ liệu thực hành có **20 ngày cực đoan**. Chênh lệch rất lớn. Khi tích hợp bất định posterior của p quanh 0,5, xác suất ngày cực đoan có tăng nhẹ so với cố định p=0,5, nhưng mô hình vẫn khó tạo ra **cả 20 ngày đều cực đoan**.

### 5.2. Vì sao chỉ so trung bình không đủ?

Dưới mô hình, số thành công trung bình trên 10 yêu cầu trong ngày gần \(10E[p\mid y]=5\). Quan sát cũng bằng 5. Một PPC chỉ nhìn **trung bình theo ngày** có thể không phát hiện vấn đề.

Nhưng dưới Binomial(10,0,5), phương sai số thành công **một ngày có p cố định** là:

\[
\operatorname{Var}(Y_g\mid p=0{,}5)
=np(1-p)=10(0{,}5)(0{,}5)=\boxed{2{,}5}.
\]

Phương sai giữa ngày quan sát là **26,3158**, hơn 10 lần mức tham chiếu có p cố định. Đó là **overdispersion và/hoặc thay đổi theo thời gian** so với mô hình p chung. Để kết luận mô hình fail ở đâu, ta cần kiểm tra PPC của **phân phối giữa ngày**, không chỉ KPI gộp.


## 6. Chọn thống kê kiểm tra \(T\) theo câu hỏi kinh doanh

PPC không chỉ là vẽ một histogram và xem “có giống không”. Nhà phân tích cần xác định **đặc trưng nào của dữ liệu có thể khiến một quyết định sai**.

Với chuỗi 20 ngày ở phần 4, chọn ít nhất bốn thống kê:

| Thống kê | Định nghĩa | Giá trị quan sát | Hỏi điều gì? |
| --- | --- | ---: | --- |
| \(T_1\) — Trung bình ngày | \(\frac1{20}\sum_g y_g\) | **5** | Mô hình có khớp tổng mức chuyển đổi? |
| \(T_2\) — Phương sai giữa ngày | \(\frac1{19}\sum_g(y_g-\bar y)^2\) | **26,3158** | Mô hình có tái tạo được mức biến động ngày? |
| \(T_3\) — Số ngày cực đoan | \(\sum_g \mathbf 1(y_g=0\text{ hoặc }10)\) | **20** | Mô hình có tạo ra đủ ngày tắt/ngập chuyển đổi? |
| \(T_4\) — Chênh nửa sau–nửa đầu | \(\bar y_{11:20}-\bar y_{1:10}\) | **10** | Mô hình có tái tạo được thay đổi theo thời gian? |

**\(T_1\) có thể “PASS” nhưng \(T_2,T_3,T_4\) đều “FAIL”**. Mức độ phù hợp của mô hình luôn gắn với **những khía cạnh được kiểm tra**, không có một nút tổng quát chứng minh mọi khía cạnh đều đúng.

### 6.1. Chọn thống kê trước khi xem quá nhiều đồ thị

Có thể chọn các \(T\) theo rủi ro nghiệp vụ:

- Quyết định cần **năng lực vận hành**: so **ngày đạt tải đỉnh**, **độ dao động**, **số ngày không có giao dịch**.
- Quyết định cần **đảm bảo chất lượng dịch vụ**: so số trường hợp xử lý quá 24 giờ, phân vị 90/95, độ dài đuôi.
- Quyết định cần **công bằng giữa phân khúc**: kiểm tra trung bình, tỷ lệ 0, chênh lệch và độ phân tán trong từng nhóm đủ dữ liệu.
- Quyết định **dự báo doanh thu**: so tổng doanh thu, số đơn lớn, giá trị lớn nhất và mức biến thiên giữa người/chi nhánh.
- Quyết định dựa trên **chuỗi thời gian**: so thay đổi qua tuần, số chuỗi tăng/giảm liên tục, tự tương quan và mùa vụ.

Sau khi phát hiện một mẫu hình lạ, hoàn toàn có thể bổ sung \(T\) để **khám phá**. Nhưng nên ghi rằng thống kê ấy được chọn **sau khi nhìn dữ liệu**, tránh trình bày như một kiểm định khẳng định đã định trước.

### 6.2. Thống kê \(T(y)\) và discrepancy \(D(y,\theta)\)

Có hai cách phổ biến:

- **Test statistic** \(T(y)\) phụ thuộc vào dữ liệu; ví dụ phương sai giữa ngày hoặc số ngày 0/10.
- **Discrepancy** \(D(y,\theta)\) có thể phụ thuộc cả dữ liệu **và tham số**; ví dụ tổng phần dư chuẩn hóa theo xác suất \(p\):
  \[
  D(y,p)=\sum_g
  \frac{(y_g-10p)^2}{10p(1-p)}.
  \]

Nếu sử dụng \(D(y,\theta)\), trong mỗi draw posterior phải so **\(D(y,\theta^{(s)})\) và \(D(\tilde y^{(s)},\theta^{(s)})\) dùng cùng một \(\theta^{(s)}\)**. Không so quan sát ở một tham số hậu nghiệm cố định với bản sao ở các tham số khác mà không nói rõ định nghĩa.

Trong ví dụ học tập, ta ưu tiên các \(T(y)\) đơn giản để người học có thể kiểm tra bằng số học, không cần giả định thêm về cách ước lượng phần dư chuẩn hóa.

## 7. Posterior predictive p-value: đọc đúng và tránh hiểu quá mức

Một thống kê PPC dạng một phía có thể định nghĩa:

\[
\boxed{
p_B=P[T(\tilde y)\ge T(y)\mid y,M].
}
\]

Với \(S\) lượt mô phỏng hậu nghiệm độc lập hoặc được xử lý phù hợp, xấp xỉ Monte Carlo:

\[
\widehat p_B=
\frac{1}{S}\sum_{s=1}^S
\mathbf 1\{T(\tilde y^{(s)})\ge T(y)\}.
\]

Đây là **posterior predictive tail area** — tỷ lệ các bộ dữ liệu tái tạo có thống kê **ít nhất lớn bằng** thống kê quan sát trong chiều đã chọn.

Nếu \(T=T_3\) là **số ngày cực đoan**, dữ liệu quan sát có \(T_{\mathrm{obs}}=20\). Mô hình Beta–Binomial p chung gần như luôn sinh \(T_{\mathrm{rep}}\) rất nhỏ. Khi đó \(\widehat p_B\) thường bằng **0 trong số lượt mô phỏng hữu hạn**. Điều đó có nghĩa **không lượt nào đã sinh ra được tình huống cực đoan đến mức quan sát**, **không có nghĩa xác suất lý thuyết chính xác bằng 0**.

### 7.1. Những điều p-value PPC không có nghĩa

- **Không** phải xác suất mô hình M đúng.
- **Không** phải xác suất giả thuyết không đúng.
- **Không** mặc nhiên là p-value frequentist được hiệu chuẩn đồng đều trên \([0,1]\) dưới mô hình gốc.
- **Không** bảo đảm khả năng dự báo ngoài mẫu.
- **Không** phải tiêu chí duy nhất để chọn giữa các mô hình.
- **Không** biến chênh lệch mô tả thành tác động nhân quả.

PPC dùng **dữ liệu hai lần**: vừa để hình thành posterior, vừa để so với các bản sao mô phỏng. Vì vậy, posterior predictive p-values có tính chất hiệu chuẩn khác p-value frequentist truyền thống; chúng thường có xu hướng tập trung quanh 0,5 trong nhiều thiết lập, nhưng không có một quy tắc tuyệt đối áp dụng mọi loại discrepancy.

### 7.2. Một phía, hai phía và giới hạn so sánh

Nếu \(T\) lớn nghĩa là “biến thiên quá nhiều”, có thể dùng \(P(T_{\mathrm{rep}}\ge T_{\mathrm{obs}})\). Nếu \(T\) **quá nhỏ** cũng là lỗi, cần xem **cả hai đuôi** hoặc đối chiếu trực tiếp các phân vị mô phỏng.

Không tự động nhân đôi một tail area rồi dùng ngưỡng 0,05 như một kiểm định tần suất đã hiệu chuẩn. Muốn một phép đánh giá có tỷ lệ báo động giả được kiểm soát, cần **thiết kế và hiệu chuẩn riêng**, ví dụ mô phỏng lặp cả bước fit theo mô hình phù hợp.

PPC có ích nhất khi kết hợp **biểu đồ, thống kê định lượng và hiểu biết về quy trình tạo dữ liệu**. Một p_B gần 0,5 cho một thống kê **chỉ nói mô hình tái tạo được khía cạnh ấy theo cách kiểm tra đã chọn**, không chứng minh mô hình phù hợp mọi khía cạnh.

### 7.3. Sai số Monte Carlo

Với \(S=10.000\) lượt sinh, nếu không có bản sao nào vượt \(T_{\mathrm{obs}}\), ước lượng tỷ lệ đuôi bằng **0/10.000**, nhưng độ phân giải mô phỏng có hạn. Có thể báo:

> “Không có lượt mô phỏng nào trong 10.000 lượt đạt số ngày cực đoan bằng hoặc lớn hơn dữ liệu quan sát.”

Khi cần định lượng tail area rất nhỏ, có thể tăng số lượt hoặc dùng phương pháp chuyên biệt phù hợp. **Không** trình bày “p_B = 0 chính xác” chỉ từ kết quả mô phỏng.

## 8. Python: PPC Beta–Binomial đầy đủ và tái lập được

Mã sau dùng **Python 3, NumPy, pandas và matplotlib**; dữ liệu tự tạo, không kết nối nguồn bên ngoài. Nó:

1. Tạo đúng vector 20 ngày quan sát.
2. Xây posterior Beta(101,101) từ prior Beta(1,1).
3. Sinh 10.000 bản sao, **mỗi bản sao có 20 ngày và một p chung**.
4. Tính các thống kê quan sát và mô phỏng.
5. Vẽ phân bố predictive cùng giá trị quan sát, kèm kiểm tra số học.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Dữ liệu giả định: 10 ngày toàn 0, sau đó 10 ngày toàn 10.
rng = np.random.default_rng(2027)
y = np.array([0] * 10 + [10] * 10, dtype=int)
n = np.full(20, 10, dtype=int)

assert len(y) == 20
assert np.all((0 <= y) & (y <= n))
assert n.sum() == 200
assert y.sum() == 100

# Prior và posterior của mô hình p chung cho mọi ngày.
alpha0, beta0 = 1.0, 1.0
alpha_post = alpha0 + int(y.sum())
beta_post = beta0 + int((n - y).sum())

assert alpha_post == 101
assert beta_post == 101

# Mỗi hàng của y_rep là một bộ dữ liệu gồm đúng 20 ngày.
S = 10_000
p_draws = rng.beta(alpha_post, beta_post, size=S)
y_rep = rng.binomial(
    n=n[None, :],
    p=p_draws[:, None],
    size=(S, len(y)),
)

assert y_rep.shape == (S, 20)
assert np.all((y_rep >= 0) & (y_rep <= n[None, :]))

def summarize_daily_counts(a):
    """a: array có shape (n_rep, 20) hoặc (1, 20)."""
    return {
        "daily_mean": a.mean(axis=1),
        "daily_variance": a.var(axis=1, ddof=1),
        "extreme_days": (
            ((a == 0) | (a == 10)).sum(axis=1)
        ),
        "late_minus_early": (
            a[:, 10:].mean(axis=1)
            - a[:, :10].mean(axis=1)
        ),
    }

t_obs = summarize_daily_counts(y[None, :])
t_rep = summarize_daily_counts(y_rep)

print(
    "Posterior Beta:",
    alpha_post, beta_post
)
print(
    "Observed daily mean:",
    float(t_obs["daily_mean"][0])
)
print(
    "Observed daily sample variance:",
    float(t_obs["daily_variance"][0])
)
print(
    "Observed number of extreme days:",
    int(t_obs["extreme_days"][0])
)

rows = []
for name, rep_values in t_rep.items():
    observed = float(t_obs[name][0])
    rows.append({
        "check": name,
        "observed": observed,
        "rep_q025": float(np.quantile(rep_values, 0.025)),
        "rep_median": float(np.median(rep_values)),
        "rep_q975": float(np.quantile(rep_values, 0.975)),
        "upper_tail_mc": float(
            np.mean(rep_values >= observed)
        ),
    })

summary = pd.DataFrame(rows)
print(summary.to_string(index=False))

# Các đặc tính bắt buộc của dữ liệu giả định.
assert t_obs["daily_mean"][0] == 5.0
assert np.isclose(
    t_obs["daily_variance"][0], 500 / 19
)
assert t_obs["extreme_days"][0] == 20
assert t_obs["late_minus_early"][0] == 10

# Vẽ riêng kiểm tra phương sai và số ngày cực đoan.
for name, x_label in [
    ("daily_variance", "Phương sai số thành công theo ngày"),
    ("extreme_days", "Số ngày có 0 hoặc 10 thành công"),
]:
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(t_rep[name], bins=40)
    ax.axvline(
        t_obs[name][0],
        linestyle="--",
        linewidth=2,
        label="Quan sát",
    )
    ax.set_xlabel(x_label)
    ax.set_ylabel("Số lượt mô phỏng")
    ax.set_title("Posterior predictive check: " + name)
    ax.legend()
    plt.tight_layout()
    plt.show()
~~~

### 8.1. Đọc đầu ra kỳ vọng mà không bịa số mô phỏng

Một số **chắc chắn theo dữ liệu**:

- Posterior \(p\mid y=\operatorname{Beta}(101,101)\).
- Trung bình ngày quan sát **5**.
- Phương sai mẫu giữa ngày quan sát \(500/19\approx\)**26,3158**.
- Có **20 ngày cực đoan**.
- Trung bình mười ngày cuối trừ mười ngày đầu = **10**.
- Có **10.000 bản sao**, mỗi bản sao dài **20 ngày**.

Các phân vị của \(T_{\mathrm{rep}}\) và các \(\widehat p_B\) trong bảng **phụ thuộc lần rút mẫu**. Với seed 2027, có thể tái lập trong cùng môi trường thư viện, nhưng bài không khẳng định đã chạy mã hoặc biết chính xác output Monte Carlo từ trước.

Thông thường trung bình theo ngày sẽ nằm gần quan sát 5, còn phương sai giữa ngày, số ngày cực đoan và chênh nửa sau–nửa đầu trong dữ liệu quan sát sẽ nằm rất xa phân bố predictive mô hình. Nhận xét này xuất phát từ cấu trúc số liệu và mô hình, không phải từ một phép chạy cụ thể đã thực hiện.

### 8.2. Vì sao cần một p chung trên mỗi bản sao?

Mô hình:

\[
y_1,\ldots,y_{20}\mid p \overset{\mathrm{ind}}{\sim}
\operatorname{Binomial}(10,p)
\]

có **cùng một p** cho 20 ngày. Vì thế, trong code:

- Mỗi **hàng** `y_rep[s, :]` dùng một posterior draw `p_draws[s]`.
- `p_draws[:, None]` broadcast p theo 20 cột ngày.
- Nếu rút một p độc lập **cho từng ngày** từ posterior, ta sẽ vô tình mô phỏng **mô hình có p thay đổi tùy ngày**, không phải mô hình đang kiểm tra.

Đây là lỗi PPC khá phổ biến: **sinh bản sao theo cấu trúc tham số sai**, rồi kết luận mô hình phù hợp hay không phù hợp từ dữ liệu không thật sự được sinh bởi mô hình.

## 9. R: PPC tương tự, không cần thư viện Bayes chuyên dụng

Vì mô hình minh họa có posterior liên hợp, có thể dùng **base R** để rút Beta và sinh các số đếm Binomial mà không cần Stan/JAGS/PyMC. Bộ số giả định giống Python, nhưng **kết quả mô phỏng cụ thể sẽ không giống từng lượt** chỉ vì cùng seed.

~~~r
set.seed(2027)

y <- c(rep(0L, 10), rep(10L, 10))
n <- rep(10L, 20)

stopifnot(
  length(y) == 20L,
  sum(y) == 100L,
  sum(n) == 200L,
  all(y >= 0L),
  all(y <= n)
)

alpha_post <- 1 + sum(y)
beta_post <- 1 + sum(n - y)

stopifnot(
  alpha_post == 101L,
  beta_post == 101L
)

S <- 10000L
p_draws <- rbeta(
  S,
  shape1 = alpha_post,
  shape2 = beta_post
)

# Mỗi CỘT là một bản sao 20 ngày, dùng một p chung.
# rep(p_draws, each=20) gắn cùng p cho 20 ngày liên tiếp.
y_rep <- matrix(
  rbinom(
    n = S * 20L,
    size = 10L,
    prob = rep(p_draws, each = 20L)
  ),
  nrow = 20L,
  ncol = S
)
stopifnot(
  nrow(y_rep) == 20L,
  ncol(y_rep) == S
)

t_obs <- c(
  daily_mean = mean(y),
  daily_variance = var(y),
  extreme_days = sum(y == 0 | y == 10),
  late_minus_early = mean(y[11:20]) - mean(y[1:10])
)

t_rep <- data.frame(
  daily_mean = colMeans(y_rep),
  daily_variance = apply(y_rep, 2L, var),
  extreme_days = colSums(y_rep == 0 | y_rep == 10),
  late_minus_early = (
    colMeans(y_rep[11:20, , drop = FALSE]) -
    colMeans(y_rep[1:10, , drop = FALSE])
  )
)

stopifnot(
  unname(t_obs["daily_mean"]) == 5,
  isTRUE(all.equal(
    unname(t_obs["daily_variance"]), 500 / 19
  )),
  unname(t_obs["extreme_days"]) == 20,
  unname(t_obs["late_minus_early"]) == 10
)

for (name in names(t_rep)) {
  values <- t_rep[[name]]
  cat("\n", name, "\n")
  print(c(
    observed = unname(t_obs[name]),
    rep_median = median(values),
    upper_tail_mc = mean(values >= t_obs[name])
  ))
  print(quantile(values, probs = c(0.025, 0.975)))
}

hist(
  t_rep$daily_variance,
  breaks = 40,
  main = "PPC: phương sai giữa ngày",
  xlab = "Phương sai mẫu của 20 số đếm"
)
abline(v = t_obs["daily_variance"], lty = 2, lwd = 2)

hist(
  t_rep$extreme_days,
  breaks = seq(-0.5, 20.5, 1),
  main = "PPC: số ngày cực đoan",
  xlab = "Ngày có 0 hoặc 10 thành công"
)
abline(v = t_obs["extreme_days"], lty = 2, lwd = 2)
~~~

Trong R, `var(y)` dùng mẫu số \(n-1\), đúng với phương sai mẫu 26,3158 ở phần 4. Trong NumPy tương đương cần chỉ định `ddof=1`. Nếu một bên dùng phương sai tổng thể, bên kia dùng phương sai mẫu, số không giống nhau vì **định nghĩa thống kê**, không phải hai mô hình khác.

Khi chuyển sang một mô hình Bayes fit bằng MCMC, thay phần sinh `p_draws` theo phân phối Beta liên hợp bằng các **posterior draws đã được kiểm tra hội tụ**. Nguyên tắc sinh dữ liệu tái tạo và so \(T_{\mathrm{obs}}\) với \(T_{\mathrm{rep}}\) vẫn giữ nguyên.


## 10. PPC theo phân khúc: tỷ lệ gộp khớp vẫn có thể sai từng nhóm

Trong DATA_ANALYTICS, mô hình có thể dự đoán đúng tỷ lệ xác nhận toàn bộ nhưng lệch ở khách mới, khách quay lại, khu vực hoặc thiết bị.

Ví dụ **độc lập** với dữ liệu 20 ngày:

| Phân khúc | Số yêu cầu | Xác nhận | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Khách mới | 100 | 20 | **20%** |
| Khách quay lại | 100 | 80 | **80%** |
| **Gộp** | **200** | **100** | **50%** |

Một mô hình với xác suất thành công chung p≈0,5 khớp **tổng 100/200**, nhưng không tái tạo được khác biệt lớn giữa hai phân khúc. Chọn:

\[
T_{\mathrm{segment}}(y)=
\frac{y_{\mathrm{return}}}{100}
-
\frac{y_{\mathrm{new}}}{100}.
\]

Giá trị quan sát \(T_{\mathrm{segment}}=0{,}8-0{,}2=\boxed{0{,}6}\), tức **60 điểm phần trăm**. Bản sao từ mô hình p chung thường cho chênh lệch nhỏ hơn nhiều.

Nếu PPC báo lệch, có thể cân nhắc đưa phân khúc, tương tác hoặc mô hình phân cấp vào likelihood, **nhưng kiểm tra nguồn trước**: nhãn “quay lại” có hiệu lực tại thời điểm yêu cầu không, hai nhóm có cùng cửa sổ kết quả không, tracking có thiếu theo thiết bị không, một người có nhiều yêu cầu phụ thuộc không?

**PPC giúp phát hiện mô hình thiếu khả năng tái tạo khác biệt nhóm; nó không xác định phân khúc là nguyên nhân gây ra chuyển đổi.**

### 10.1. Khi nhóm có ít quan sát

Với một nhóm chỉ 5 yêu cầu, tỷ lệ 100% dễ xuất hiện hơn với nhóm 5.000 yêu cầu, ngay cả khi cùng cơ chế tạo dữ liệu. Vì vậy bản sao PPC phải giữ **mẫu số n của từng nhóm** và thể hiện số lượng, không chỉ vẽ tỷ lệ nhóm.

Nếu có hàng trăm nhóm ít dữ liệu, **partial pooling** trong mô hình phân cấp có thể là lựa chọn cần đánh giá. PPC vẫn phải kiểm tra phần phân tán giữa nhóm, khả năng dự báo nhóm mới và những nhóm lớn nhất, thay vì chỉ xem trung bình chung.

## 11. PPC theo thời gian: cần giữ đúng thứ tự

Dữ liệu phần 4 có **10 ngày đầu toàn 0** và **10 ngày sau toàn 10**. Ngoài overdispersion, nó còn gợi ý **thay đổi chế độ**.

Một thống kê thời gian:

\[
T_{\mathrm{time}}=
\bar y_{\mathrm{days\ 11:20}}
-
\bar y_{\mathrm{days\ 1:10}}
=\boxed{10}.
\]

Khi sinh bản sao, phải giữ **thứ tự ngày và số yêu cầu từng ngày**. Nếu chỉ gộp toàn kỳ thành 100/200, ta đã đánh mất điều cần kiểm tra.

| Đặc trưng quan sát | Thống kê PPC | Câu hỏi mô hình |
| --- | --- | --- |
| Dao động theo tuần | Phương sai trung bình tuần | Có bỏ sót mùa vụ hoặc chu kỳ? |
| Ngày không xác nhận | Tỷ lệ ngày 0, có điều kiện trên n | Có thiếu zero inflation? |
| Chuỗi ngày xấu liên tục | Độ dài run | Có bỏ sót phụ thuộc nối tiếp/sự cố? |
| Mức cao nhất | Maximum hoặc phân vị 95 | Có thiếu những ngày tải cao? |
| Thời điểm đổi mức | Chênh trung bình hai giai đoạn cố định | Có regime shift hay drift? |
| Tự tương quan | ACF các residual/tỷ lệ đã chuẩn hóa | Mô hình có tái tạo phụ thuộc theo thời gian? |

Nếu lượng yêu cầu thay đổi theo ngày, **ngày 0/2** và **ngày 0/1.000** mang bằng chứng rất khác nhau. Với mô hình Binomial conditional on exposure, cần sinh \(\tilde y_g\) theo đúng \(n_g\). Nếu muốn mô hình hóa cả lượng yêu cầu, phải xây và kiểm tra thêm một mô hình cho \(n_g\), không giả vờ rằng exposure cố định là một dự báo về lượng cơ hội.

### 11.1. Cẩn thận với điểm cắt được chọn sau khi xem dữ liệu

Nếu tự chia dữ liệu thành hai nửa **vì** đã nhìn thấy chênh lệch, mô hình hai chế độ sẽ dễ khớp dữ liệu trong mẫu hơn. Cần đánh dấu đó là **phát hiện khám phá**, xác minh bằng bằng chứng vận hành độc lập hoặc kiểm tra trên giai đoạn giữ lại. Không tự giải thích chênh lệch như tác động nhân quả của một thay đổi sản phẩm.

## 12. PPC cho mô hình phân cấp: nhóm cũ và nhóm mới

Với nhiều người dùng hoặc nhà cung cấp, một mô hình Bayes phân cấp có thể là:

\[
Y_{ig}\mid p_g\sim\operatorname{Bernoulli}(p_g),
\]

\[
\operatorname{logit}(p_g)=\alpha+b_g,\qquad
b_g\sim N(0,\tau^2).
\]

Mô hình này có **siêu tham số** \(\alpha,\tau\) và hiệu ứng riêng \(b_g\) của nhóm. Có ít nhất hai cách tái tạo dữ liệu với hai mục đích khác nhau.

### 12.1. Conditional PPC — nhóm đã thấy

Trong mỗi posterior draw, dùng \(b_g^{(s)}\) của **các nhóm đã có dữ liệu** để sinh outcome mới cho đúng nhóm g và số cơ hội tương ứng. Kiểm tra phần dư, phân bố trong nhóm, ngày cực đoan và số lần nhóm đạt ngưỡng.

Cách này đánh giá mô hình có tái tạo được các đặc điểm **của nhóm đã thấy** hay không. Nhưng một mô hình nhiều tham số nhóm có thể khớp trong mẫu tốt nhờ đã quan sát nhiều dữ liệu của các nhóm ấy.

### 12.2. New-group PPC — nhóm chưa thấy

Để dự báo một chi nhánh hoặc nhóm người dùng mới, trong mỗi posterior draw \((\alpha^{(s)},\tau^{(s)})\):

1. Rút một hiệu ứng mới \(b_{\mathrm{new}}^{(s)}\sim N(0,(\tau^{(s)})^2)\).
2. Tính \(p_{\mathrm{new}}^{(s)}=\operatorname{logit}^{-1}(\alpha^{(s)}+b_{\mathrm{new}}^{(s)})\).
3. Sinh outcome của nhóm mới theo exposure/thiết kế cần dự báo.
4. Khi có dữ liệu giữ lại, kiểm tra mức khớp **trên các nhóm chưa dùng để fit**.

Dùng hiệu ứng \(b_g\) của **nhóm đã quan sát** để dự báo **nhóm mới** mà không có lý do sẽ đánh giá sai độ bất định giữa nhóm.

### 12.3. Phụ thuộc nhiều chiều

Một yêu cầu có thể thuộc cả **user_id** và **listing_id**. Kiểm tra kết quả theo user mà không kiểm tra theo listing có thể bỏ sót một cơ chế tạo tương quan. PPC có thể so biến thiên **giữa người**, **giữa tài sản**, giữa khu vực và qua thời gian.

Nếu mô hình có random effects, cần phân biệt điều kiện **trên hiệu ứng nhóm đã học** với tích hợp qua **phân phối hiệu ứng nhóm**. Hai bản sao không phải là cùng một phép kiểm tra.

## 13. Chọn PPC theo kiểu kết quả và rủi ro kinh doanh

| Outcome và mô hình | Những thống kê PPC đáng xem | Lỗi cấu trúc có thể phát hiện |
| --- | --- | --- |
| **Bernoulli/Binomial**: chuyển đổi | Tỷ lệ theo phân khúc, số nhóm 0%/100%, variance | Heterogeneity, zero-one inflation |
| **Poisson / Negative Binomial**: số đơn | Mean, variance, số 0, max, số ngày vượt tải | Overdispersion, đuôi dài |
| **Normal regression**: thời gian liên tục | Residual theo fitted, quantiles, RMSE, spread | Phi tuyến, heteroskedasticity |
| **Gamma/Lognormal**: giá trị dương | Median, p90, p99, tỷ lệ vượt ngưỡng | Sai đuôi phải, sai phân bố giá trị lớn |
| **Ordinal**: điểm 1–5 | Số đánh giá từng mức, mức 1/5 theo nhóm | Trần/sàn và khác biệt nhóm |
| **Survival**: thời gian đến xác nhận | Tỷ lệ censor, đường sống sót, số hoàn tất đúng hạn | Sai hazard và censoring |
| **Time series** | ACF, run lengths, xu hướng, đỉnh, mùa vụ | Tự tương quan, regime shifts |
| **Multilevel** | Phân bố tỷ lệ nhóm, maximum nhóm, phân tán giữa/Trong nhóm | Partial pooling hoặc cấu trúc cụm không phù hợp |

### 13.1. Chỉ kiểm tra mean và variance là chưa đủ

Hai phân phối có thể có cùng mean/variance mà khác đuôi, tính bất đối xứng hoặc độ lớn giá trị cực đoan. Nếu doanh nghiệp quyết định **mức nhân sự dự phòng cho ngày cao điểm**, cần xem tail behavior; nếu quyết định **tỷ lệ thành công tối thiểu của nhóm yếu**, cần xem lower tail theo phân khúc.

Với dữ liệu rời rạc, các công cụ residual và hình QQ kiểu Normal có thể không có diễn giải giống dữ liệu liên tục. Nên ưu tiên **bản sao dữ liệu từ đúng likelihood** và thống kê có đơn vị nghiệp vụ rõ ràng.

## 14. Khoảng dự báo posterior khác khoảng tham số

Một mô hình Bayes có thể cung cấp:

- **Credible interval của tham số \(p\)**: độ bất định về **xác suất thành công**, không phải số thành công quan sát trong ngày mới.
- **Posterior interval của mean có điều kiện**: độ bất định của **giá trị kỳ vọng** theo tham số.
- **Posterior predictive interval của \(\tilde Y\)**: độ biến thiên của **kết quả mới**, kết hợp bất định tham số và ngẫu nhiên outcome.

Theo luật phương sai toàn phần:

\[
\operatorname{Var}(\tilde Y\mid y)
=
E_{\theta\mid y}\!\left[
\operatorname{Var}(\tilde Y\mid\theta)
\right]
+
\operatorname{Var}_{\theta\mid y}\!\left[
E(\tilde Y\mid\theta)
\right].
\]

Thành phần đầu mô tả **biến thiên outcome khi tham số cố định**, thành phần sau mô tả **bất định hậu nghiệm của tham số**. Một PPC chỉ dùng \(E[\tilde Y\mid\theta]\) để tạo “bản sao” sẽ thiếu biến thiên outcome.

### 14.1. Pointwise predictive intervals và coverage

Có thể vẽ \([q_{0.025,g},q_{0.975,g}]\) từ các bản sao cho **từng ngày g**, cùng điểm quan sát thực. Nếu nhiều ngày nằm ngoài các dải, đặc biệt tập trung ở một phân khúc hoặc giai đoạn, đó có thể là dấu hiệu model misspecification.

Nhưng:

- Dải **95% cho từng điểm** không phải dải **95% đồng thời** cho tất cả điểm.
- Với outcome nguyên 0–10, xác suất nằm trong dải phân vị có thể không đúng 95% do tính rời rạc.
- Khi dùng chính y để fit posterior, **coverage trong mẫu** không phải chứng nhận calibrated out-of-sample forecasts.
- Đường fitted posterior mean thường hẹp hơn phân phối outcome mới; không dùng nó làm predictive interval.

## 15. Khi fit bằng MCMC: kiểm tra posterior draws trước

Ví dụ Beta–Binomial có posterior liên hợp nên có thể rút trực tiếp. Trong mô hình Bayes phức tạp, posterior draws thường được tạo bằng **MCMC** hoặc phương pháp suy luận gần đúng. Nếu thuật toán chưa khám phá đúng posterior, PPC có thể phản ánh **lỗi suy luận tính toán**.

| Diagnostic | Cần kiểm tra |
| --- | --- |
| **Trace và nhiều chains** | Có chain bị kẹt, drift hoặc trộn kém? |
| **R-hat** | Mức phù hợp giữa các chain với diagnostic đã chọn? |
| **ESS** | Số lượng thông tin Monte Carlo hiệu dụng có đủ cho đại lượng quan tâm? |
| **Divergences HMC/NUTS** | Có vùng posterior khó khám phá khiến mẫu bị bias? |
| **Hình học tham số** | Có không nhận diện, tương quan cực mạnh hoặc label switching? |
| **Prior sensitivity** | Kết quả PPC có đổi mạnh dưới prior hợp lý khác không? |
| **Sinh y_rep** | Có đúng nhóm, exposure, censoring, offset và link function? |
| **Monte Carlo precision** | Số bản sao đủ để ước lượng phân vị hoặc tail area cần báo? |

Với biến có chuyển đổi log hoặc hierarchy phức tạp, phương pháp lấy mẫu posterior có thể phải điều chỉnh tham số hóa và chẩn đoán sâu hơn. **PPC nhìn có vẻ tốt không khắc phục được R-hat bất thường hay HMC divergences**.

Nếu 10.000 bản sao không có thống kê nào vượt mức quan sát, không được báo xác suất chính xác bằng 0. Cần ghi số lượt mô phỏng, khả năng lỗi Monte Carlo và giới hạn độ phân giải.

## 16. PPC trong mẫu khác đánh giá dự báo ngoài mẫu

PPC sử dụng posterior đã **học từ dữ liệu y**, nên rất hữu ích để phát hiện mô hình thiếu cấu trúc **trên dữ liệu đã thấy**. Nhưng một mô hình nhiều tham số có thể tái tạo dữ liệu hiện tại tốt và dự báo khách mới hay kỳ mới kém.

Các phép kiểm tra bổ sung tùy bài toán:

- **Time holdout:** Fit các kỳ trước và kiểm tra phân phối predictive ở kỳ sau, tránh leakage.
- **LOO hoặc K-fold:** Giữ lại từng đơn vị hoặc một phần dữ liệu theo thiết kế và kiểm tra khả năng dự báo.
- **Leave-one-group-out:** Giữ lại toàn bộ người dùng, chi nhánh hoặc tài sản khi mục tiêu là dự báo **nhóm mới**.
- **Proper scoring rules:** Dùng predictive log score hoặc thước đo phù hợp, ngoài các đồ thị calibration và PPC.
- **Prior predictive check:** Kiểm tra prior + likelihood trước khi cập nhật posterior.
- **Simulation-based calibration (SBC):** Kiểm tra quy trình suy luận trên dữ liệu mô phỏng theo mô hình, **không thay thế** kiểm tra mô hình có khớp dữ liệu thực không.

**Lưu ý đơn vị:** LOO một event trong khi giữ các event khác của cùng user trong tập fit đánh giá **event mới ở user đã biết**, không phải **user mới**. Chia train/test sai cấp có thể tạo kết quả dự báo lạc quan không phù hợp mục tiêu triển khai.

| Phương pháp | Câu hỏi chính |
| --- | --- |
| PPC | Mô hình có tái tạo đặc điểm dữ liệu cần quan tâm? |
| Prior predictive | Trước khi xem y, prior + likelihood có sinh dữ liệu nghiệp vụ hợp lý? |
| Holdout / LOO / K-fold | Dự báo đơn vị không dùng để fit tốt thế nào? |
| SBC | Thuật toán suy luận Bayesian có được hiệu chuẩn khi mô hình sinh dữ liệu đúng? |
| Data QA | Đơn vị, missingness, tracking, khóa và thời gian có đúng thực tế? |

PPC và kiểm tra ngoài mẫu **bổ sung**, không thay thế nhau. Một mô hình có log score khá tốt vẫn có thể bỏ sót **ngày tải cực cao**, đặc trưng quan trọng nếu mục tiêu là lên lịch vận hành.


## 17. Prior predictive và prior sensitivity: kiểm tra cả trước lẫn sau khi fit

Ở ví dụ phần 4, prior là \(p\sim\operatorname{Beta}(1,1)\). Với một ngày có 10 yêu cầu, phân phối prior predictive của số thành công \(K\) là **Beta–Binomial**:

\[
P(K=k)
=
\binom{10}{k}
\frac{B(k+1,\,10-k+1)}{B(1,1)}
=\frac{1}{11},
\quad k=0,1,\ldots,10.
\]

Vì vậy, **trước khi xem dữ liệu**, mô hình cho số thành công của **một ngày** phân bố đều trên 0,1,...,10; xác suất ngày 0 hoặc 10 là:

\[
P(K\in\{0,10\})=\frac{2}{11}
\approx\boxed{18{,}18\%}.
\]

Sau khi cập nhật dữ liệu 100 thành công/200 yêu cầu thành \(\operatorname{Beta}(101,101)\), posterior của p hẹp quanh 0,5 và **ngày 0/10 trở nên hiếm** dưới mô hình sinh mới.

Sự khác biệt giúp người học hiểu: **prior predictive** chủ yếu kiểm tra giả định ban đầu có cho giá trị hợp lý về miền và thang đo không; **posterior predictive** kiểm tra việc mô hình sau cập nhật có thể tái tạo những mẫu hình quan trọng của y không.

**Lưu ý:** Các ngày trong một bản sao của mô hình p chung **không độc lập sau khi tích hợp p**, bởi chúng chia sẻ cùng tham số. Xác suất prior predictive “một ngày cực đoan” bằng 2/11 **không có nghĩa** xác suất đồng thời có **10 ngày toàn 0 và 10 ngày toàn 10** cao; cần mô phỏng **cả chuỗi ngày với một p chung** theo cấu trúc joint distribution.

### 17.1. Nếu thay prior, PPC có thay không?

Có thể thử những prior phản ánh kiến thức nghiệp vụ hợp lý, ví dụ:

- \(\operatorname{Beta}(1,1)\): tương đối rộng, mật độ đều theo p.
- \(\operatorname{Beta}(2,2)\): ưu tiên vừa phải các p gần 0,5.
- \(\operatorname{Beta}(20,20)\): tập trung mạnh hơn gần 0,5.

Nhưng không nên tự chọn prior chỉ để **đẩy posterior predictive p-value tới 0,5**. Trong ví dụ 200 yêu cầu và mô hình p chung, thay prior hợp lý vẫn không tạo được biến thiên theo ngày như [0,...,0,10,...,10] vì likelihood **không có cơ chế thay đổi ngày**. Vấn đề chính không đơn thuần là prior quá chặt.

Khi prior có ảnh hưởng đáng kể, báo sự thay đổi của **ước lượng, phân phối predictive và kết luận nghiệp vụ** dưới một tập prior có cơ sở. Với prior quá mạnh mâu thuẫn dữ liệu, cần xem **prior–data conflict**, không chỉ chuyển sang prior rộng tùy tiện.

## 18. Khi PPC thất bại: điều tra nguyên nhân rồi mới sửa mô hình

Một PPC có T quan sát nằm rất xa phân phối mô phỏng không lập tức cho biết cần thay likelihood nào. Có thể là **model misspecification**, **lỗi đo nguồn**, **giả định thiết kế không phù hợp**, **lỗi sinh bản sao**, hoặc **posterior sampling chưa đáng tin**.

Quy trình sửa theo bằng chứng:

### 18.1. Bước A — Xác minh đặc trưng quan sát

Với 20 ngày toàn 0 hoặc 10:

- 10 ngày 0 có thực sự tồn tại trong bảng request tạo mới không, hay là các ngày **không được ghi nhận**?
- Có phải mỗi ngày thực sự có đúng **10 yêu cầu hợp lệ**?
- “Xác nhận” có lấy từ **trạng thái nghiệp vụ** hay chỉ từ một event có thể mất?
- Có chiến dịch hoặc sự cố trong 10 ngày đầu không?
- Chốt cohort có loại các yêu cầu chưa đủ 24 giờ hay không?
- Dữ liệu có bị tổng hợp sai theo múi giờ hoặc JOIN nhiều dòng không?

**Không dùng mô hình phức tạp để bù cho lỗi data lineage.**

### 18.2. Bước B — So giả định likelihood với cấu trúc thực

Mô hình p chung đưa ra giả định **không có biến thiên thực giữa ngày sau khi biết p**. Đây là giả định không phù hợp nếu có những mức xác suất khác nhau đáng kể theo ngày, trạng thái hệ thống, ngày trong tuần hoặc loại người dùng.

Các khả năng cải thiện tùy cơ chế:

| Mẫu hình lỗi PPC | Phương án cần xem | Cảnh báo |
| --- | --- | --- |
| Phương sai giữa ngày quá lớn | Beta–Binomial theo ngày hoặc hierarchical logistic với random effects | Phải có đủ số ngày/cụm |
| Nhiều ngày 0 hơn dự đoán | Hurdle/zero-inflated hoặc biến hệ thống tắt dịch vụ | Phân biệt không có cơ hội với có cơ hội nhưng 0 thành công |
| Tỷ lệ đổi theo tuần | Time trend, seasonality, change-point, latent states | Điểm đổi chọn sau khi xem dữ liệu cần kiểm chứng |
| Khác biệt theo khách mới/quay lại | Biến phân khúc, interaction, partial pooling | Tránh leakage nhãn sau outcome |
| Đuôi cực lớn của doanh thu | Likelihood đuôi nặng hoặc mixture khi có cơ sở | Không xóa outlier hợp lệ chỉ để khớp |
| Dữ liệu có user/listing lặp | Cấu trúc nhóm hoặc multilevel/multiway | Số dòng lớn không thay số cụm |
| Sai ngay trung bình tổng | Kiểm tra offset, link, covariate và nguồn | Không chỉ thêm variance rồi giữ mean sai |

### 18.3. Bước C — Fit lại và kiểm tra trên nhiều khía cạnh

Sau khi đề xuất mô hình mới:

1. Nêu **cơ chế nghiệp vụ** giải thích vì sao thêm thành phần mới.
2. Kiểm tra prior predictive của mô hình mới; tránh cho phép giá trị phi lý.
3. Fit, chẩn đoán posterior và MCMC.
4. Thực hiện lại các PPC cũ và bổ sung kiểm tra rủi ro mới.
5. Đối chiếu **dự báo ngoài mẫu**, đặc biệt theo kỳ/nhóm mới.
6. Báo model complexity, độ bất định và hạn chế thay vì chỉ chọn mô hình cho PPC “đẹp” nhất.

### 18.4. Nếu mô hình mới vẫn không giải thích được hết?

Có thể mô hình chỉ đủ dùng cho **một estimand hẹp**. Ví dụ dự báo tỷ lệ gộp trung bình có thể hữu ích cho báo cáo cấp cao nhưng **không phù hợp** để phân bổ nhân sự theo ngày do không tái tạo peak load.

Một kết luận có căn cứ có thể là:

> “Mô hình phù hợp để tóm tắt tỷ lệ gộp trong cohort đang xét, nhưng **chưa được chấp nhận cho bài toán dự báo tải ngày** vì không tái tạo biến thiên và ngày cực đoan.”

Cần xác định phạm vi sử dụng thay vì gắn một nhãn “mô hình đúng/sai” cho mọi mục đích.

## 19. Sai lầm thường gặp khi triển khai PPC

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| So posterior mean với mean quan sát rồi kết luận phù hợp | Che overdispersion và tails | Sinh dữ liệu đầy đủ, kiểm tra nhiều T |
| Sinh dữ liệu từ **prior** rồi gọi posterior predictive | Kiểm tra sai phân phối | Dùng posterior draws |
| Trong mỗi bản sao rút p khác nhau cho từng ngày của mô hình p chung | Đổi mô hình ngầm | Một p mỗi bộ 20 ngày |
| Dùng số lượng cơ hội \(n_g\) sai giữa bản sao và thực | PPC không so cùng thiết kế | Giữ exposure hoặc mô hình hóa exposure |
| Kiểm tra tỷ lệ gộp mà không xem nhóm | Che khác biệt thiết bị/khách | PPC theo phân khúc, kèm n |
| Bỏ thứ tự ngày | Che autocorrelation và regime shift | Sinh/đọc bản sao giữ cấu trúc thời gian |
| Xem p_B≈0,5 là “mô hình đúng 50%” | Sai diễn giải | Chỉ nói phù hợp với T đã chọn |
| Xem p_B=0/10.000 là xác suất lý thuyết bằng 0 | Quên lỗi Monte Carlo | Ghi số lượt và độ phân giải |
| Dùng p_B như p-value frequentist đã hiệu chuẩn | Sai mức false alarm | Không đánh đồng hai hệ kiểm định |
| Tùy chọn thống kê T sau khi thấy lỗi rồi dùng ngưỡng cố định | Dễ báo động chọn lọc | Ghi rõ exploratory; kiểm tra thêm trên dữ liệu độc lập |
| Dùng conditional PPC để khẳng định dự báo nhóm mới | Đánh giá lạc quan | New-group PPC và group holdout |
| Dùng fitted mean thay y_rep có observation noise | Predictive quá hẹp | Mô phỏng outcome theo likelihood |
| Không kiểm tra R-hat/ESS/divergences | Dữ liệu PPC có thể sai do posterior samples | Kiểm tra suy luận tính toán trước |
| Mô hình tracking thiếu nhưng PPC “PASS” | Hợp thức hóa dữ liệu lệch | Data QA và đối soát độc lập |
| Cứ thấy PPC lệch là thêm 20 tham số nhóm | Overfit, không tổng quát hóa | Động cơ cơ chế, partial pooling, holdout |
| Chỉ quan tâm mô hình có score tốt trên test | Có thể thiếu đuôi/nhóm rủi ro cao | Kết hợp predictive scores với domain-specific PPC |

PPC là **một vòng phê bình mô hình**. Những lỗi phát hiện được cần có **thứ tự ưu tiên theo rủi ro kinh doanh**, không phải cố sửa mọi sai khác nhỏ của mọi histogram.

## 20. Quy trình PPC thực hành cho một dự án DATA_ANALYTICS

### Bước 1 — Ghi câu hỏi và quyết định

Ví dụ “Dự báo số yêu cầu thuê được xác nhận **trong từng ngày** để sắp xếp ca vận hành”. Điều này khác dự báo **tổng số thành công cả tháng**. Chọn estimand và các chi phí sai dự báo tương ứng.

### Bước 2 — Xác nhận dữ liệu đầu vào

Đếm đúng request_id, ngày, timezone, eligible/complete cohort, outcome, exposure, phân khúc và nhóm phụ thuộc. Báo các nhóm bị thiếu hoặc dữ liệu đến muộn.

### Bước 3 — Ghi rõ mô hình sinh

Nêu prior, likelihood, link function, covariate, cấu trúc nhóm và các đơn vị được giả định độc lập **có điều kiện**. Cùng ghi rõ yếu tố nào được giữ cố định trong bản sao.

### Bước 4 — Prior predictive

Sinh dữ liệu trước khi fit để xem giá trị số yêu cầu, tỷ lệ 0, đỉnh và thang đo có vô lý so với hiểu biết nghiệp vụ không. Sửa prior có căn cứ khi cần.

### Bước 5 — Fit và chẩn đoán posterior

Kiểm tra hội tụ/mẫu, warning và hình học tham số. Với ví dụ liên hợp có thể tính hậu nghiệm trực tiếp; với MCMC phải kiểm tra trace, R-hat, ESS và divergences.

### Bước 6 — Chọn T và mức ưu tiên

Ít nhất một T cho trung tâm, một cho độ phân tán, một cho tail/extreme và một cho phân khúc hoặc thời gian nếu đó là rủi ro quyết định. Ghi thống kê nào đã định trước, thống kê nào thêm sau khi xem dữ liệu.

### Bước 7 — Sinh dữ liệu đúng cấu trúc

Với mỗi posterior draw, sinh một bản sao đúng số đơn vị/ngày/nhóm và exposure, theo cấu trúc joint distribution của mô hình. Không thay bằng fitted means.

### Bước 8 — Trực quan hóa và đo tail area

Vẽ phân phối \(T_{\mathrm{rep}}\), giá trị \(T_{\mathrm{obs}}\), phân vị mô phỏng và số lượt mô phỏng. Nếu dùng \(p_B\), ghi chiều kiểm tra và không diễn giải như xác suất mô hình đúng.

### Bước 9 — Điều tra sai khác theo cơ chế

Kiểm tra nguồn, nhóm thiếu, thời gian, variance, zero inflation, mô hình phụ thuộc, outlier và chất lượng posterior. Chọn cách sửa dựa trên bằng chứng chứ không chỉ p-value.

### Bước 10 — Kiểm tra ngoài mẫu và bàn giao

Nếu mô hình dùng để dự báo, giữ lại kỳ/nhóm phù hợp và so predictive scores, calibration, tail risk. Báo những tình huống **được phép** và **chưa được phép** dùng mô hình.

## 21. Bài tập ứng dụng: tổng tỷ lệ đúng nhưng quá nhiều ngày cực đoan

*Tình huống độc lập với dữ liệu 20 ngày. Mọi số liệu là giả định cho học tập; không cộng các tình huống với nhau.*

Một mô hình cho số yêu cầu thành công mỗi ngày được xây từ **4 ngày**, mỗi ngày có **4 yêu cầu hợp lệ**:

| Ngày | Số yêu cầu \(n_g\) | Số thành công \(y_g\) |
| --- | ---: | ---: |
| 1 | 4 | 0 |
| 2 | 4 | 0 |
| 3 | 4 | 4 |
| 4 | 4 | 4 |

Dùng likelihood \(y_g\mid p\overset{\mathrm{ind}}{\sim}\operatorname{Binomial}(4,p)\) và prior \(p\sim\operatorname{Beta}(2,2)\).

### Câu hỏi

1. Tính tổng số cơ hội, số thành công, tỷ lệ chung và trung bình thành công mỗi ngày.
2. Tính posterior \(p\mid y\) và kỳ vọng posterior của p.
3. Tính phương sai **mẫu** của số thành công theo ngày.
4. Đặt \(T(y)=\) số ngày có 0 hoặc 4 thành công. Giá trị \(T_{\mathrm{obs}}\) là bao nhiêu?
5. Nếu cố định p=0,5, xác suất một ngày cực đoan là bao nhiêu và số ngày cực đoan kỳ vọng trong 4 ngày là bao nhiêu?
6. Tính **xác suất một ngày cực đoan theo posterior predictive** (tích hợp p), rồi tính kỳ vọng số ngày cực đoan trong một bản sao 4 ngày.
7. Mô tả quy trình sinh một bản sao posterior predictive đúng, nhấn mạnh số posterior draws của p trong **một bản sao**.
8. Tại sao dùng \(T=\) tỷ lệ chung có thể bỏ sót vấn đề?
9. Nếu kiểm tra 5.000 bản sao mà không lượt nào đạt \(T\ge4\), cách diễn giải nào đúng?
10. Đề xuất hai khả năng giải thích thực tế và một bước kiểm chứng ngoài mẫu trước khi thêm cấu trúc phức tạp.

### Tự đối chiếu

**1. Tổng và trung bình.** N = \(4\times4=\boxed{16}\) yêu cầu; thành công \(0+0+4+4=\boxed{8}\); tỷ lệ \(8/16=\boxed{50\%}\); trung bình ngày \(8/4=\boxed{2}\).

**2. Posterior.** Prior Beta(2,2) cộng 8 thành công và 8 thất bại:

\[
p\mid y\sim\boxed{\operatorname{Beta}(10,10)},
\qquad
E[p\mid y]=10/20=\boxed{0{,}5}.
\]

**3. Phương sai ngày.** Trung bình 2, các độ lệch \(-2,-2,2,2\), tổng bình phương \(4+4+4+4=16\):

\[
s_y^2=16/(4-1)=\boxed{16/3\approx5{,}3333}.
\]

**4. Ngày cực đoan.** Cả bốn ngày đều có 0 hoặc 4 thành công, nên \(T_{\mathrm{obs}}=\boxed{4}\).

**5. Với p cố định 0,5.**

\[
P(Y_g\in\{0,4\}\mid p=0{,}5)
=(0{,}5)^4+(0{,}5)^4
=\frac{2}{16}=\boxed{0{,}125}.
\]

Kỳ vọng số ngày cực đoan trong 4 ngày là \(4\times0{,}125=\boxed{0{,}5}\).

**6. Với posterior predictive.** Vì \(p\mid y\sim\operatorname{Beta}(10,10)\):

\[
P(\tilde Y_g\in\{0,4\}\mid y)
=
E[p^4+(1-p)^4\mid y].
\]

Do posterior đối xứng, hai thành phần bằng nhau:

\[
E[p^4\mid y]
=
\frac{10\cdot11\cdot12\cdot13}
{20\cdot21\cdot22\cdot23}
=\frac{17160}{212520}.
\]

Vậy:

\[
P(\tilde Y_g\in\{0,4\}\mid y)
=\frac{34320}{212520}
\approx\boxed{0{,}1615}.
\]

Kỳ vọng số ngày cực đoan theo posterior predictive:

\[
E[T(\tilde y)\mid y]
=4\times0{,}1615
\approx\boxed{0{,}646}.
\]

**Không** nhân các xác suất biên ngày như thể các ngày độc lập sau khi tích hợp p nếu muốn tính xác suất **đồng thời** cả bốn ngày cực đoan; các ngày chia sẻ cùng một p trong mỗi bản sao.

**7. Sinh bản sao.** Rút **một** \(p^{(s)}\sim\operatorname{Beta}(10,10)\), dùng p ấy sinh bốn số \(y_1^{(s)},\dots,y_4^{(s)}\sim\operatorname{Binomial}(4,p^{(s)})\); tính \(T^{(s)}\). Lặp lại nhiều lần. Không rút p riêng cho từng ngày trong một bản sao.

**8. Tỷ lệ chung.** Mô hình có posterior mean p=0,5 khớp tỷ lệ 8/16, nhưng dữ liệu có biến thiên **theo ngày** rất lớn; cần \(T\) về phương sai và số ngày cực đoan.

**9. Không lượt nào vượt.** Ghi: “Trong 5.000 bản sao mô phỏng, không có lượt nào đạt 4 ngày cực đoan; thống kê quan sát nằm rất xa dữ liệu thường được sinh ra theo mô hình.” **Không** suy ra xác suất lý thuyết bằng 0 hoặc xác suất mô hình sai là 100%.

**10. Bước tiếp theo.** Có thể tồn tại cơ chế ngày hoạt động/ngày ngừng hoạt động hoặc khác biệt mạnh theo loại yêu cầu. Kiểm tra nguồn tạo request và hệ thống xác nhận từng ngày, sau đó xem hiệu ứng ngày hoặc mô hình quá phân tán có phù hợp; đánh giá dự báo ở **những ngày giữ lại** khi có đủ dữ liệu, không chọn mô hình phức tạp chỉ vì 4 ngày đã thấy.

## 22. Viết kết luận PPC cho người ra quyết định

Một câu gây hiểu lầm:

> “Mô hình dự báo tỷ lệ 50%, số liệu thực cũng 50%, nên mô hình được xác nhận phù hợp để dự báo nhu cầu vận hành.”

Với ví dụ 20 ngày, cách viết có căn cứ hơn:

> “Trong dữ liệu giả định gồm 20 ngày, mỗi ngày 10 yêu cầu, tỷ lệ xác nhận toàn kỳ là **100/200 = 50%** và mô hình Beta–Binomial với xác suất p chung có posterior \(\operatorname{Beta}(101,101)\), trung bình 50%. Tuy nhiên, dữ liệu có **20 ngày toàn 0 hoặc toàn 10 xác nhận**, với phương sai mẫu số thành công theo ngày khoảng **26,32**. Dưới cơ chế Binomial(10,p) với p gần 0,5, các ngày cực đoan rất hiếm; vì vậy mô hình **không tái tạo được biến thiên và cấu trúc thời gian quan trọng** cho bài toán xếp ca. Cần đối soát xem có mất log/sự cố và đánh giá mô hình có hiệu ứng ngày hoặc chế độ trước khi dùng để dự báo tải theo ngày.”

Báo cáo nên tách:

| Phần | Nội dung cần có |
| --- | --- |
| **Mục tiêu mô hình** | Dự báo KPI gộp, theo nhóm hay theo ngày? |
| **Dữ liệu và grain** | N yêu cầu, G ngày/người/cụm, exposure, cohort và mốc chốt |
| **Mô hình** | Prior, likelihood, cấu trúc phụ thuộc và thông số dự báo |
| **Fit và suy luận** | Posterior draws, hội tụ/ESS nếu cần, warnings |
| **PPC** | T được chọn, giá trị quan sát, phân phối predictive, số bản sao |
| **Sai khác quan trọng** | Mean, variance, zero/extreme, time drift, subgroup |
| **Data QA** | Missing, trùng, nguồn trạng thái, độ trễ, quyền truy cập |
| **Giới hạn** | PPC trong mẫu, chưa khẳng định nhân quả hay forecast calibration |
| **Bước kế tiếp** | Kiểm toán nguồn, thay mô hình, prior sensitivity, holdout |
| **Phạm vi sử dụng** | Mô hình chấp nhận cho quyết định nào, chưa dùng cho quyết định nào |

Một mô hình có thể **tạm phù hợp để báo tỷ lệ gộp** nhưng **chưa phù hợp để lập lịch theo ngày**. Không nên dán một nhãn “PASS” chung cho mọi tình huống sử dụng.

## 23. Checklist Posterior Predictive Check trước khi công bố

- [ ] Câu hỏi kinh doanh, estimand và quyết định được xác định.
- [ ] Dữ liệu có grain, đơn vị, số cơ hội (exposure), cohort, timezone và mốc chốt rõ.
- [ ] Missing, trùng, tracking sai và độ trưởng thành của outcome được kiểm tra.
- [ ] Likelihood và prior phản ánh đúng đại lượng cần mô hình hóa.
- [ ] Có **prior predictive check** để phát hiện giá trị vô lý trước khi fit.
- [ ] Posterior được tính/lấy mẫu đáng tin, kiểm tra hội tụ và warnings khi cần.
- [ ] Posterior predictive tích hợp **bất định tham số và ngẫu nhiên outcome**.
- [ ] Mỗi bản sao tuân thủ **cấu trúc nhóm, exposure, thời gian và phụ thuộc** của mô hình.
- [ ] Không dùng fitted mean thay cho dữ liệu tái tạo.
- [ ] Không rút tham số riêng cho các quan sát nếu mô hình chỉ có tham số chung.
- [ ] Thống kê PPC được chọn theo **mục tiêu nghiệp vụ**, không chỉ vì dễ vẽ.
- [ ] Có kiểm tra mean/tổng mức và ít nhất một đặc trưng ngoài trung bình.
- [ ] Khi có rủi ro, đã xem variance, zero, extreme, quantile và tail.
- [ ] Với phân khúc, so theo từng nhóm và ghi cỡ mẫu/cơ hội.
- [ ] Với dữ liệu thời gian, giữ đúng thứ tự và xem drift/autocorrelation.
- [ ] Với mô hình phân cấp, phân biệt **conditional PPC nhóm đã thấy** với **predictive cho nhóm mới**.
- [ ] Nếu dùng discrepancy phụ thuộc tham số, dùng cùng posterior draw khi so quan sát và mô phỏng.
- [ ] Phân phối T_rep và giá trị T_obs được trình bày rõ; có số lượt mô phỏng.
- [ ] Posterior predictive p-value không bị diễn giải như xác suất mô hình đúng.
- [ ] Không gọi 0/S lượt mô phỏng là xác suất lý thuyết bằng 0.
- [ ] Các thống kê được thêm sau khi xem dữ liệu được đánh dấu **exploratory**.
- [ ] Không coi PPC tốt trong mẫu là chứng nhận dự báo ngoài mẫu.
- [ ] Nếu mô hình để dự báo, có thiết kế holdout/LOO/K-fold đúng cấp đơn vị.
- [ ] Khi PPC lệch, ưu tiên kiểm tra **nguồn, thiết kế và posterior diagnostics** trước khi tăng phức tạp mô hình.
- [ ] Có cân nhắc prior sensitivity và thay thế có cơ sở nghiệp vụ.
- [ ] Kết luận nêu **khía cạnh phù hợp, khía cạnh chưa phù hợp và hành động tiếp theo**.
- [ ] Chỉ dùng dữ liệu/các bản sao tổng hợp trong phạm vi quyền được phép; không xuất định danh cá nhân không cần thiết.

**Ghi nhớ:** Posterior predictive check không hỏi “mô hình có dự báo đúng một trung bình không?” mà hỏi **“mô hình Bayes sau khi cập nhật có thể sinh ra dữ liệu giống thực ở những đặc trưng quyết định đối với kinh doanh không?”**. Khớp tổng thể chưa đủ: hãy kiểm tra biến thiên, phân khúc, đuôi phân phối, cấu trúc thời gian và phụ thuộc; sau đó kết hợp data QA, diagnostics và kiểm tra ngoài mẫu trước khi đưa ra khuyến nghị.
