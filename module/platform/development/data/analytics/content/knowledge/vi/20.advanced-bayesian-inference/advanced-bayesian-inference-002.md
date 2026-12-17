# Chọn prior và kiểm tra mức độ nhạy của kết quả

## 1. Vì sao chọn prior là một quyết định phân tích cần công bố?

Trong **DATA_ANALYTICS**, các nhóm sản phẩm thường phải đưa ra quyết định từ những tập dữ liệu chưa lớn: một kênh đặt thuê mới chỉ có vài chục checkout, một nhóm khách hiếm, hoặc một thử nghiệm được triển khai ở phạm vi nhỏ. **Suy luận Bayes** cho phép kết hợp mô hình dữ liệu với thông tin đã biết trước khi quan sát lô dữ liệu hiện tại. Thông tin ấy được biểu diễn bằng **prior – phân bố tiên nghiệm**.

Prior có thể rất hữu ích: nó giúp biểu diễn hiểu biết từ những giai đoạn trước, hạn chế ước lượng cực đoan ở nhóm ít mẫu và đưa độ bất định vào quyết định. Nhưng **prior không phải một nút điều chỉnh vô hại**. Một prior quá chắc chắn, lấy từ phân khúc không tương đương hoặc được chọn sau khi nhìn thấy kết quả có thể dẫn đến posterior (hậu nghiệm) và khuyến nghị kinh doanh khác hẳn.

Ví dụ: trong 20 checkout đủ điều kiện, có 8 checkout được xác nhận, tỷ lệ quan sát **8/20 = 40%**. Với prior khá yếu, ước lượng hậu nghiệm gần 40%. Với prior rất mạnh cho rằng tỷ lệ chỉ khoảng 20%, ước lượng hậu nghiệm có thể kéo về khoảng **23%**. Cùng dữ liệu, hai kết luận về việc nên phân bổ năng lực phục vụ có thể trái ngược.

Bài này tập trung vào hai kỹ năng gắn liền nhau:

1. **Chọn prior có lý do:** xác định nguồn tri thức, phạm vi áp dụng, độ mạnh và khả năng mâu thuẫn với dữ liệu hiện tại.
2. **Kiểm tra độ nhạy:** chủ động thay đổi những prior hợp lý, giữ nguyên likelihood và dữ liệu, rồi xem **posterior, khoảng bất định, xác suất vượt ngưỡng và quyết định** có đổi đáng kể hay không.

Mục tiêu là chuyển câu hỏi kinh doanh thành **kế hoạch phân tích có thể kiểm toán**, dùng Python hoặc R để đối soát, và chỉ đưa khuyến nghị phù hợp với chất lượng dữ liệu cũng như độ ổn định của kết quả. Mọi số liệu trong bài đều **giả định để học tập**, không phải số liệu thực tế của một doanh nghiệp.

Sau bài học, bạn có thể:

- Giải thích prior, likelihood, posterior, posterior predictive và tác động của dữ liệu mới.
- Thiết lập các prior Beta có tâm và độ mạnh khác nhau cho tỷ lệ nhị phân.
- Dùng **prior predictive check** và phát hiện **prior–data conflict** trước khi tin kết luận.
- Lập bảng **sensitivity analysis** theo tâm prior, effective sample size, cỡ mẫu và mô hình.
- So sánh quyết định theo posterior, không chỉ so posterior mean hoặc một khoảng tin cậy.
- Biết khi nào dùng prior phân cấp, mixture prior, prior robust, và khi nào phải kiểm tra giả định likelihood.

## 2. Công thức Bayes và vai trò của từng thành phần

Với tham số chưa biết \(\theta\) và dữ liệu quan sát \(D\):

\[
p(\theta\mid D)
=\frac{p(D\mid\theta)p(\theta)}
{\displaystyle\int p(D\mid t)p(t)\,dt}.
\]

Trong đó:

| Thành phần | Tên gọi | Ý nghĩa |
| --- | --- | --- |
| \(p(\theta)\) | **Prior** | Mức độ tin tưởng về giá trị tham số **trước** dữ liệu đang phân tích |
| \(p(D\mid\theta)\) | **Likelihood** | Mô hình sinh dữ liệu với một giá trị tham số giả định |
| \(p(\theta\mid D)\) | **Posterior** | Phân bố về tham số sau khi kết hợp prior với likelihood |
| \(p(D)\) | **Marginal likelihood / evidence** | Hệ số chuẩn hóa và thành phần so sánh mô hình khi có điều kiện phù hợp |
| \(p(\widetilde D\mid D)\) | **Posterior predictive** | Phân bố dự báo dữ liệu mới, tích hợp độ bất định của tham số |

Một prior hợp lý không thể cứu một **likelihood sai**; ví dụ dữ liệu có nhiều checkout cùng khách nhưng mô hình giả định các Bernoulli độc lập, hoặc nhãn thành công chưa đủ thời gian quan sát. Ngược lại, dữ liệu lớn có thể giảm ảnh hưởng của prior trong mô hình xác định tốt, nhưng **không tự khắc phục sai lệch chọn mẫu hay cách gán nhãn**.

### Hai loại câu hỏi khác nhau

- **Suy luận tham số:** “Sau 8 thành công trên 20 lượt, phân bố của tỷ lệ thành công \(p\) là gì?”
- **Dự báo:** “Nếu có thêm 100 lượt tương tự, phân bố của **số lượt thành công** là gì?”

Posterior của \(p\) và posterior predictive của số thành công trong 100 lượt là **hai phân bố khác nhau**. Không nên lấy một khoảng credible interval của \(p\) rồi gọi đó là khoảng dự báo số booking mới.

## 3. Hợp đồng dữ liệu cho ví dụ tỷ lệ xác nhận checkout

Một nhóm phân tích muốn ước lượng tỷ lệ checkout được xác nhận trong vòng **24 giờ** cho một phân khúc mới. Thông tin cần được chốt:

| Thành phần | Quy ước |
| --- | --- |
| Đơn vị quan sát | **Một checkout_id duy nhất**, không phải payment attempt hay event |
| Outcome | confirmed_24h = 1 nếu có xác nhận booking hợp lệ trong 24 giờ sau checkout start |
| Mẫu số | Checkout thật, đủ điều kiện và đã **đủ 24 giờ quan sát**, với nguồn xác nhận COMPLETE |
| Dữ liệu nhỏ (D20) | **8 confirmed / 20 checkout = 40%** |
| Dữ liệu lớn (D200) | **80 confirmed / 200 checkout = 40%**, dùng làm **tình huống cỡ mẫu khác** |
| Giả định likelihood để dạy | Mỗi checkout là một Bernoulli độc lập, cùng xác suất \(p\) trong phân khúc |
| Mục tiêu suy luận | Một tỷ lệ \(p\) của quần thể/luồng checkout được định nghĩa giống dữ liệu mẫu |
| Prior | Đặt trước khi dùng dữ liệu D20 hoặc D200 để đánh giá độ nhạy |

**D20 và D200 là hai tình huống minh họa thay thế**, cùng tỷ lệ quan sát nhưng cỡ mẫu khác nhau; **không cộng dồn** 8/20 với 80/200. Nếu D20 thực sự là 20 dòng đầu trong D200, khi cập nhật tuần tự chỉ thêm **180 quan sát mới**, không dùng cả 200 một lần nữa sau khi đã đưa 20 dòng vào posterior.

### Bước xác minh trước mô hình

- Các checkout chưa đủ thời gian quan sát **không được gán no** vì “chưa thấy booking”.
- Không được nhân dòng do ghép checkout với nhiều lần thử thanh toán; mẫu số là **distinct checkout**.
- Nếu nhiều checkout của cùng khách, cùng địa bàn hoặc cùng ngày có tương quan, mô hình Bernoulli độc lập là một xấp xỉ cần kiểm tra hoặc thay bằng mô hình có cấu trúc phù hợp.
- Nếu phân khúc mới khác rõ với dữ liệu lịch sử, prior lịch sử có thể **không trao đổi được (non-exchangeable)**; cần đặt phương án ít thông tin hơn.
- Nếu doanh nghiệp muốn ước lượng **tác động của một can thiệp**, tỷ lệ xác nhận quan sát không tự là hiệu ứng can thiệp; thiết kế thử nghiệm/nghiên cứu nhân quả là bài toán riêng.

## 4. Beta–Binomial: ví dụ liên hợp để nhìn rõ prior ảnh hưởng thế nào

Với \(x\) checkout confirmed trong \(n\) checkout đủ điều kiện, một mô hình đơn giản là:

\[
X\mid p\sim\operatorname{Binomial}(n,p),\qquad 0<p<1.
\]

Chọn prior:

\[
p\sim\operatorname{Beta}(\alpha_0,\beta_0),
\qquad \alpha_0>0,\ \beta_0>0.
\]

Hàm mật độ Beta tỷ lệ với \(p^{\alpha_0-1}(1-p)^{\beta_0-1}\). Theo tính liên hợp:

\[
\boxed{
p\mid x,n\sim
\operatorname{Beta}(\alpha_0+x,\ \beta_0+n-x).
}
\]

Các đại lượng hữu ích:

\[
E[p]=\frac{\alpha_0}{\alpha_0+\beta_0},
\qquad
\operatorname{Var}(p)=
\frac{\alpha_0\beta_0}
{(\alpha_0+\beta_0)^2(\alpha_0+\beta_0+1)}.
\]

\[
E[p\mid x,n]=
\frac{\alpha_0+x}{\alpha_0+\beta_0+n}.
\]

Trong mô hình Beta–Binomial, ta thường dùng:

\[
m_0=\alpha_0+\beta_0
\]

như một **thước đo độ mạnh prior theo pseudo-count/effective prior sample size**, vì:

\[
\boxed{
E[p\mid x,n]
=\frac{m_0}{m_0+n}\,\mu_0
+\frac{n}{m_0+n}\,\widehat p_{\rm data},
}
\]

với \(\mu_0=\alpha_0/m_0\) và \(\widehat p_{\rm data}=x/n\).

Đây là biểu thức trung bình có trọng số **chính xác cho posterior mean trong mô hình này**. Nhưng \(m_0\) không phải số lượt lịch sử thực sự đã quan sát trong mọi trường hợp; cách gọi **effective sample size của prior** ngoài Beta–Binomial phụ thuộc mô hình, tham số và định nghĩa.

### Ý nghĩa thực tế

Với D20 có \(n=20,\widehat p_{\rm data}=0,40\):

- Nếu \(m_0=2\), dữ liệu có trọng số \(20/(20+2)\approx90,91\%\) trong posterior mean.
- Nếu \(m_0=100\), dữ liệu chỉ chiếm \(20/(100+20)=16,67\%\); phần còn lại đến từ prior.
- Nếu tâm prior và tỷ lệ quan sát giống nhau, thay \(m_0\) có thể không thay **posterior mean**, nhưng vẫn làm thay **posterior variance** và các xác suất ra quyết định.

Vì vậy, kiểm tra độ nhạy phải xem **cả tâm lẫn độ mạnh**, không chỉ xem trung bình.

## 5. Chọn một bộ prior hợp lý để đối chiếu

Ta chọn năm prior có câu chuyện minh họa khác nhau. Chúng **không được khẳng định là prior tốt nhất cho mọi doanh nghiệp**:

| Tên minh họa | Phân bố | Tâm \(E[p]\) | \(m_0\) | Cách hiểu và giới hạn |
| --- | --- | ---: | ---: | --- |
| **Uniform baseline** | Beta(1, 1) | **50%** | 2 | Mật độ đều theo thang \(p\); không trung lập dưới mọi phép đổi tham số |
| **Jeffreys baseline** | Beta(0,5; 0,5) | **50%** | 1 | Prior Jeffreys cho tham số xác suất Bernoulli; ưu tiên vùng biên trên mật độ theo \(p\) |
| **Skeptical yếu** | Beta(2, 8) | **20%** | 10 | Kỳ vọng thận trọng từ nguồn tương đối yếu |
| **Skeptical mạnh** | Beta(20, 80) | **20%** | 100 | Khẳng định prior tập trung quanh 20%; cần chứng cứ lịch sử rất phù hợp |
| **Supportive** | Beta(8, 12) | **40%** | 20 | Prior thuận với tỷ lệ quan sát; **chỉ hợp lệ nếu đã xác lập độc lập trước khi nhìn dữ liệu mới** |

Tên skeptical/supportive ở đây mô tả **mối quan hệ giữa tâm prior và dữ liệu ví dụ 40%**, không phải đánh giá đạo đức hay khẳng định prior “thiên vị” theo nghĩa thông thường. Prior supportive 40% **không được chọn sau khi thấy D20 = 40%** rồi trình bày như nguồn tri thức độc lập.

### Chọn prior từ đâu?

Một prior có thể dựa trên:

1. **Dữ liệu lịch sử phù hợp:** cùng định nghĩa conversion, cửa sổ 24 giờ, nhóm khách, thị trường và nguồn tracking; cần xét drift.
2. **Nghiên cứu/benchmark độc lập:** phải kiểm tra quần thể và cách đo có thực sự tương đồng.
3. **Tri thức chuyên gia:** yêu cầu phát biểu thành xác suất/phân vị cụ thể và ghi cách elicitation.
4. **Prior yếu để đối chiếu:** hữu ích làm baseline, nhưng không đồng nghĩa “hoàn toàn không có giả định”.
5. **Prior phân cấp hoặc robust mixture:** hợp lý khi nhiều phân khúc liên quan nhưng không chắc trao đổi được.

Nếu prior lấy từ lịch sử **20 lượt thành công trên 100 checkout**, không nên tự kết luận nó chính xác là Beta(20,80) bất kể prior gốc. Chẳng hạn prior gốc Beta(1,1) và 20/100 lịch sử cho posterior Beta(21,81). Beta(20,80) ở bài này chỉ là một **prior được đặc tả riêng với tâm 20% và độ mạnh 100**, không phải bản sao mặc định của 100 lượt lịch sử.

## 6. Tính tay posterior với 20 checkout

Trong D20, \(x=8,\ n-x=12\). Với mỗi prior:

| Prior | Posterior sau D20 | Posterior mean | Tỷ lệ quan sát |
| --- | --- | ---: | ---: |
| Uniform Beta(1,1) | **Beta(9,13)** | **9/22 = 40,91%** | 40% |
| Jeffreys Beta(0,5;0,5) | **Beta(8,5;12,5)** | **8,5/21 = 40,48%** | 40% |
| Skeptical yếu Beta(2,8) | **Beta(10,20)** | **10/30 = 33,33%** | 40% |
| Skeptical mạnh Beta(20,80) | **Beta(28,92)** | **28/120 = 23,33%** | 40% |
| Supportive Beta(8,12) | **Beta(16,24)** | **16/40 = 40,00%** | 40% |

**Đối soát một dòng:** với prior Beta(2,8), sau 8 confirmed và 12 non-confirmed:

\[
\alpha_{\rm post}=2+8=10,\qquad
\beta_{\rm post}=8+12=20,
\]

\[
E[p\mid D20]=\frac{10}{30}=\mathbf{33,33\%}.
\]

Kết luận đáng chú ý: cùng 8/20, posterior mean trải từ **23,33% đến 40,91%** trong bộ prior đang so. Điều đó cho thấy **D20 chưa đủ mạnh để áp đảo tất cả prior được cân nhắc**, đặc biệt prior mạnh có tâm 20%.

**Không diễn giải 23,33% là “dữ liệu nói tỷ lệ thật chỉ 23,33%”.** Nó là trung bình của một posterior **có điều kiện trên prior rất mạnh**. Báo cáo phải nhắc lại prior đó và nguồn biện hộ cho độ mạnh của nó.

## 7. Cùng tỷ lệ quan sát 40%, nếu có 200 checkout thì sao?

Tình huống D200 thay thế gồm **80 confirmed / 200 checkout**. Không cộng với D20; đây là đối chiếu quy mô mẫu ở cùng tỷ lệ quan sát.

| Prior | Posterior sau D200 | Posterior mean |
| --- | --- | ---: |
| Uniform Beta(1,1) | **Beta(81,121)** | **81/202 = 40,10%** |
| Jeffreys Beta(0,5;0,5) | **Beta(80,5;120,5)** | **80,5/201 = 40,05%** |
| Skeptical yếu Beta(2,8) | **Beta(82,128)** | **82/210 = 39,05%** |
| Skeptical mạnh Beta(20,80) | **Beta(100,200)** | **100/300 = 33,33%** |
| Supportive Beta(8,12) | **Beta(88,132)** | **88/220 = 40,00%** |

Với 200 quan sát cùng tỷ lệ 40%, độ nhạy so với prior yếu giảm đáng kể. Nhưng prior mạnh \(m_0=100\) vẫn còn sức kéo lớn vì nó tương đương **một phần ba tổng \(m_0+n=300\)** trong công thức posterior mean. Với các mẫu lớn hơn nữa và cùng mô hình xác định tốt, tỷ trọng prior trong mean tiếp tục giảm.

**Dữ liệu nhiều không có nghĩa prior hết quan trọng trong mọi mô hình.** Khi dữ liệu thưa theo phân khúc, likelihood xác định tham số yếu, prior áp lên tương quan/phương sai, hay có nhiều tham số phân cấp, prior vẫn có thể ảnh hưởng đáng kể dù tổng số dòng lớn.

## 8. Lựa chọn prior: tâm, độ rộng và khả năng giải thích

Không đủ để nói “prior trung lập” hay “prior thận trọng”. Một bản đặc tả cần có **hai chiều**:

- **Tâm**: tỷ lệ được xem là hợp lý trước dữ liệu, chẳng hạn 20%, 30% hay 40%.
- **Độ phân tán/độ mạnh**: khoảng giá trị nào có xác suất đáng kể, và prior tự tin đến mức nào?

Ví dụ Beta(2,8) và Beta(20,80) cùng tâm **20%**, nhưng độ rộng khác nhau:

\[
\operatorname{SD}(p)=
\sqrt{\frac{\mu_0(1-\mu_0)}{m_0+1}}.
\]

Với \(\mu_0=0,2\):

\[
SD_{\mathrm{Beta}(2,8)}
=\sqrt{0,16/11}\approx\mathbf{12,06\ \text{đpt}},
\]

\[
SD_{\mathrm{Beta}(20,80)}
=\sqrt{0,16/101}\approx\mathbf{3,98\ \text{đpt}}.
\]

Beta(20,80) đặt khối lượng xác suất chặt hơn quanh 20%; nếu dữ liệu mới là 40%, phải hỏi **quần thể có đổi không**, tracking có khác không, prior có quá tự tin không, và liệu nên dùng prior robust hay không.

### Elicitation bằng các câu hỏi dễ hiểu hơn \(\alpha,\beta\)

Khi làm việc với chuyên gia, nên hỏi:

1. Trước dữ liệu mới, tỷ lệ nào là **trung tâm** hợp lý?
2. Có hợp lý không nếu tỷ lệ chỉ 10%, hoặc cao tới 45%?
3. Bạn tự tin đến đâu? Điều gì có thể khiến quá khứ không còn phù hợp?
4. Thông tin ấy đến từ dữ liệu độc lập, kinh nghiệm, mục tiêu KPI hay kỳ vọng chiến lược?
5. Có khoảng phân vị trước như P10/P90 cần mô hình hóa thay vì chỉ một con số?

Từ các ràng buộc trên, có thể chọn \(\alpha,\beta\) để khớp các phân vị **qbeta/beta.ppf**, và dùng biểu đồ prior để hỏi lại chuyên gia liệu hình dạng có đúng ý định không. **Không dùng mức KPI mục tiêu** làm prior khẳng định tình trạng hiện tại chỉ vì doanh nghiệp muốn đạt mục tiêu đó.

## 9. Prior predictive check: prior thật sự dự đoán dữ liệu nào?

Thay vì chỉ nhìn mật độ prior của \(p\), hãy hỏi: **Nếu prior đúng là mức hiểu biết trước dữ liệu, nó dự đoán bao nhiêu checkout confirmed trong một nhóm 20 lượt?**

Với \(p\sim\operatorname{Beta}(a,b)\) và \(X\mid p\sim\operatorname{Binomial}(n,p)\), phân phối **prior predictive** là Beta–Binomial:

\[
P(X=k)
=\binom{n}{k}
\frac{B(a+k,b+n-k)}{B(a,b)},\quad k=0,\ldots,n,
\]

trong đó \(B\) là hàm Beta.

Với \(n=20\), prior Beta(20,80) có **giá trị kỳ vọng**:

\[
E[X]=20\times E[p]=20\times0,2=\mathbf4.
\]

D20 thực tế có **8 confirmed**. Đây là dấu hiệu cần kiểm tra độ phù hợp giữa prior và dữ liệu, **không tự động chứng minh prior sai**, vì phân phối predictive có độ rộng. Có thể xem:

- \(P(X\ge8\mid n=20,\text{prior})\) theo từng prior.
- Các phân vị 2,5%/97,5% của số confirmed dự báo trước dữ liệu.
- Biểu đồ prior predictive cùng vạch tại số quan sát \(x=8\).
- Đối chiếu thêm với lịch sử cùng cơ chế đo, mùa vụ và cấu trúc khách.

**Không gọi tail probability của prior predictive một cách máy móc là p-value frequentist**, cũng không dùng dữ liệu vừa xem để chỉnh prior rồi tuyên bố prior đã được xác định độc lập. Mục tiêu của kiểm tra là phát hiện **prior–data conflict** và xem giả định nguồn prior có cần điều tra.

### Một cảnh báo quan trọng

Prior predictive không chỉ phụ thuộc prior; nó còn phụ thuộc **likelihood**. Nếu các checkout cùng khách có tương quan, mô hình Binomial độc lập có thể dự đoán phân phối số confirmed **quá hẹp**, làm dữ liệu trông “xung đột prior” dù vấn đề chính nằm ở mô hình sinh dữ liệu.

## 10. Thiết kế kiểm tra độ nhạy trước khi nhìn kết luận

Một kế hoạch sensitivity analysis nên được ghi **trước khi dùng các kết quả để chọn quyết định**:

| Trục kiểm tra | Phương án minh họa | Giữ cố định điều gì? |
| --- | --- | --- |
| **Tâm prior** | 20%, 30%, 40%, 50% | Dữ liệu, định nghĩa outcome và likelihood |
| **Độ mạnh** | \(m_0=2,10,20,100\) | Tâm prior khi muốn tách riêng tác động độ mạnh |
| **Dạng prior** | Beta, mixture Beta, logit-normal | Giả thuyết kinh doanh và mô hình quan sát khi có thể |
| **Cỡ mẫu** | 8/20 so 80/200 | Tỷ lệ quan sát 40%; **hai tình huống riêng** |
| **Quy tắc thiếu dữ liệu** | Complete cases, độ nhạy với outcome chưa quan sát | Nguồn, định nghĩa cohort, giới hạn có lý do |
| **Likelihood** | Binomial độc lập so beta-binomial/phân cấp nếu có dị biệt | Đơn vị quan sát và mục tiêu |
| **Tham số quyết định** | \(E[p\mid D]\), \(P(p>p^*\mid D)\), expected utility | Chi phí/lợi ích và điểm cắt kinh doanh |

Đừng kiểm tra hàng trăm prior tùy ý rồi **chỉ báo một prior** có kết luận mong muốn. Cần nêu **bộ prior có lý do**, nguồn và phạm vi, cho người đọc thấy toàn bộ dải kết quả.

### Ma trận đơn giản để tách tâm và độ mạnh

Nếu đặt \(\alpha_0=m_0\mu_0,\ \beta_0=m_0(1-\mu_0)\), thì:

\[
E[p\mid D20]=
\frac{m_0\mu_0+8}{m_0+20}.
\]

Ví dụ ở tâm 20%:

| Độ mạnh \(m_0\) | \(\alpha_0,\beta_0\) | Posterior mean sau 8/20 |
| --- | --- | ---: |
| 2 | 0,4; 1,6 | **8,4/22 = 38,18%** |
| 10 | 2; 8 | **10/30 = 33,33%** |
| 20 | 4; 16 | **12/40 = 30,00%** |
| 100 | 20; 80 | **28/120 = 23,33%** |

Ở cùng tâm 20%, tăng độ mạnh làm posterior mean lệch nhiều hơn khỏi tỷ lệ dữ liệu 40%. Nếu prior tâm 40% trùng dữ liệu, posterior mean luôn là 40% cho mọi \(m_0\) trong ma trận này, **nhưng độ rộng posterior vẫn khác**.

## 11. Credible interval và xác suất vượt một ngưỡng

Một **equal-tailed credible interval 95%** cho \(p\) trong mô hình Beta hậu nghiệm có dạng:

\[
\left[
Q_{0,025}\{\operatorname{Beta}(\alpha_{\rm post},\beta_{\rm post})\},
\ Q_{0,975}\{\operatorname{Beta}(\alpha_{\rm post},\beta_{\rm post})\}
\right].
\]

Trong Python dùng **scipy.stats.beta.ppf**, trong R dùng **qbeta**. Ở đây không tự gán cận khoảng bằng số giả chưa tính; code ở phần thực hành sẽ xuất chính xác theo prior và dữ liệu chọn.

**Cách diễn giải Bayes:** có điều kiện trên prior, likelihood, dữ liệu và mô hình đã đặt, **posterior probability** tham số nằm trong khoảng được xác định là 95%. Điều đó khác với diễn giải tần suất của confidence interval. Tuy nhiên, credible interval **không bảo đảm** độ phủ tần suất 95% trong mọi cơ chế lấy mẫu hay khi mô hình sai.

Một câu hỏi thường hữu ích hơn cho doanh nghiệp:

\[
P(p>0,34\mid D).
\]

Với hậu nghiệm Beta(a,b):

\[
P(p>p^*\mid D)=1-F_{\mathrm{Beta}(a,b)}(p^*).
\]

Hãy kiểm tra xác suất này với **mọi prior hợp lý**. Nếu cùng dữ liệu mà một prior cho xác suất rất cao còn prior khác cho xác suất rất thấp, quyết định chưa vững theo giả định prior.

**Không đánh đồng posterior mean > ngưỡng với posterior probability > 95%.** Mean là kỳ vọng; xác suất vượt ngưỡng còn phụ thuộc toàn bộ phân bố posterior.

## 12. Độ nhạy của quyết định: expected utility, không chỉ độ nhạy của mean

Giả sử một ví dụ **quyết định đơn giản hóa**: doanh nghiệp cân nhắc **giữ sẵn một đơn vị công suất** cho mỗi checkout tương lai thuộc phân khúc đang đo. Chi phí giữ công suất là **17 đơn vị tiền**, còn lợi ích gộp nếu checkout được xác nhận và sử dụng công suất là **50 đơn vị tiền**. Trong mô hình giả định, lượt được xác nhận xảy ra với xác suất \(p\), không có chi phí/phần thưởng khác và hành động **không làm thay đổi** xác suất confirmed.

Expected net value khi chọn giữ công suất:

\[
E[U(\text{giữ})\mid D]
=50\,E[p\mid D]-17.
\]

Nếu không giữ có giá trị quy ước 0, theo **mục tiêu tối đa hóa kỳ vọng tiền thuần**, ta chọn giữ khi:

\[
E[p\mid D]>\frac{17}{50}=\boxed{0,34}.
\]

### Quyết định với bộ D20

| Prior | Posterior mean | So ngưỡng 34% | Quyết định theo expected utility giả định |
| --- | ---: | --- | --- |
| Uniform | **40,91%** | Cao hơn | **Giữ** |
| Jeffreys | **40,48%** | Cao hơn | **Giữ** |
| Skeptical yếu | **33,33%** | Thấp hơn | **Không giữ** |
| Skeptical mạnh | **23,33%** | Thấp hơn | **Không giữ** |
| Supportive | **40,00%** | Cao hơn | **Giữ** |

**Kết luận của sensitivity analysis:** với 20 checkout, quyết định **đảo chiều theo prior**. Đây là tín hiệu cần xem lại chứng cứ của prior mạnh, thu thập dữ liệu mới hoặc đánh giá chi phí sai quyết định, không phải tín hiệu nên giấu các prior khiến quyết định không thuận.

Với D200 cùng tỷ lệ 40%, prior skeptical mạnh vẫn có mean **33,33%**, thấp hơn ngưỡng; các prior còn lại có mean trên 34%. Sự nhạy cảm còn tồn tại vì prior mạnh có pseudo-count tới 100.

### Có thể cần quy tắc quyết định khác

Nếu chi phí bỏ lỡ cơ hội và chi phí mất công suất bất cân xứng, doanh nghiệp có thể chọn **posterior expected loss** của nhiều hành động, thêm giới hạn năng lực, hoặc yêu cầu \(P(p>0,34\mid D)\) vượt một mức phê duyệt. Cần xác định **trước** hàm lợi ích và ngưỡng rủi ro, sau đó so sánh kết quả qua các prior.

**Lưu ý nhân quả:** công thức trên chỉ dùng xác suất xảy ra kết quả trong một **môi trường giả định không đổi khi hành động**. Nó **không** chứng minh việc giữ công suất hay liên hệ người dùng làm tăng conversion. Nếu hành động làm thay đổi xác suất xác nhận, cần mô hình **kết quả tiềm năng/tác động của hành động** và dữ liệu phù hợp.

## 13. Posterior predictive: dự báo lượt mới và kiểm tra mô hình

Nếu sau D20 muốn dự báo số checkout confirmed trong **m=100 lượt mới cùng điều kiện**:

\[
\widetilde X\mid D
\sim\operatorname{BetaBinomial}
(100,\alpha_{\rm post},\beta_{\rm post}).
\]

Kỳ vọng:

\[
E[\widetilde X\mid D]
=100\,E[p\mid D].
\]

Phương sai:

\[
\operatorname{Var}(\widetilde X\mid D)
=m\mu(1-\mu)
\frac{m+s}{s+1},
\]

trong đó \(\mu=\alpha_{\rm post}/s\) và \(s=\alpha_{\rm post}+\beta_{\rm post}\). Công thức này đã bao gồm cả **biến động lượt mới có điều kiện trên p** lẫn **độ bất định của p**. Nếu chỉ dùng Binomial với \(p=\mu\) cố định, khoảng dự báo có thể quá hẹp.

### Posterior predictive check

Một kiểm tra khác là mô phỏng hoặc tính phân bố của thống kê \(T(\widetilde D)\) dưới posterior predictive, rồi so với \(T(D)\) từ dữ liệu hiện tại:

- Số confirmed trên từng khoảng thời gian hoặc trên các cụm người dùng.
- Biến động tỷ lệ giữa các cửa hàng/địa bàn.
- Tỷ lệ checkout có nhiều lần thử trước confirmed.
- Số giá trị cực đoan hoặc nhóm gần 0%/100%.

Nếu mô hình Binomial độc lập dự báo biến động giữa cụm quá ít so với thực tế, cần xem lại **overdispersion, dị biệt phân khúc, phụ thuộc theo khách hoặc thay đổi theo thời gian**. Đổi prior không chắc giải quyết được một likelihood bị chỉ định sai.

Posterior predictive check **không chứng minh mô hình đúng tuyệt đối** khi kết quả phù hợp. Nó là công cụ chẩn đoán bổ sung, không thay thế kiểm tra chất lượng tracking và kiểm định tính phù hợp của nguồn dữ liệu.

## 14. Prior–data conflict: khi dữ liệu lệch khỏi lịch sử

Trong D20, tỷ lệ quan sát 40%, còn prior skeptical mạnh có tâm 20% và SD chỉ khoảng 3,98 đpt. Sự lệch này có thể đến từ ít nhất bốn nguyên nhân khác nhau:

1. **Biến động ngẫu nhiên:** 20 checkout có thể cho tỷ lệ quan sát khác tỷ lệ cơ sở dù mô hình đúng.
2. **Drift thật:** chiến dịch, tính năng, mùa vụ hoặc chất lượng traffic đã thay đổi.
3. **Không trao đổi được:** prior dựa trên Web/khách cũ nhưng dữ liệu mới ở App/khách mới.
4. **Lỗi đo lường:** tỷ lệ lịch sử và hiện tại có khác cửa sổ 24 giờ, cách xác định confirmed hoặc mức độ đầy đủ nguồn.

Quy trình xử lý:

- **Ghi lại prior gốc** cùng nguồn và mốc thời gian, không xóa dấu vết.
- Tính prior predictive và so thống kê quan sát với phân bố dự báo **trước dữ liệu**.
- Kiểm tra lỗi pipeline, định nghĩa chỉ số, đổi schema và cơ cấu khách.
- Báo song song kết quả theo prior gốc, prior yếu, prior robust/hierarchical có cơ sở.
- Nếu thay prior dựa vào thông tin mới, ghi đây là **phân tích cập nhật/hậu nghiệm của kế hoạch**, không mạo nhận như prior ban đầu đã đăng ký.

Một tail probability nhỏ từ prior predictive có thể thúc đẩy điều tra, nhưng **không phân biệt ngay** được drift, lỗi nguồn hay may rủi. Phân tích càng mang tính quyết định, càng cần bằng chứng bên ngoài.

## 15. Robust mixture prior khi không chắc nguồn lịch sử còn phù hợp

Thay vì chọn cứng giữa prior mạnh và prior yếu, có thể dùng một **mixture prior** được định nghĩa trước:

\[
p(p)=q\,\operatorname{Beta}(20,80)
+(1-q)\,\operatorname{Beta}(1,1),
\qquad 0<q<1.
\]

Ví dụ \(q=0,8\): prior đặt 80% trọng số lên thành phần lịch sử mạnh tâm 20%, 20% lên thành phần rộng. Đây là **một giả định cần biện hộ**, không tự động là “80% xác suất lịch sử đúng” theo nghĩa kiểm định nguyên nhân.

Sau khi thấy \(x\) confirmed trong \(n\) lượt, posterior là hỗn hợp hai posterior Beta thành phần:

\[
\operatorname{Beta}(20+x,80+n-x)
\quad\text{và}\quad
\operatorname{Beta}(1+x,1+n-x).
\]

Trọng số hậu nghiệm của thành phần \(k\) tỷ lệ với:

\[
q_k^{\rm post}
\propto q_k\,\frac{B(a_k+x,b_k+n-x)}{B(a_k,b_k)}.
\]

Hệ số tổ hợp \(\binom{n}{x}\) **triệt tiêu khi chuẩn hóa trọng số** vì giống nhau giữa các thành phần. Nếu dữ liệu không phù hợp prior mạnh nhưng phù hợp thành phần rộng hơn, mixture có thể **tự giảm trọng số hậu nghiệm của thành phần mạnh**.

### Robust không có nghĩa miễn nhiễm

- Kết quả vẫn nhạy với **q**, lựa chọn Beta mạnh/yếu và likelihood.
- Mixture có thể giúp khi prior lịch sử quá tự tin, nhưng không sửa lỗi cohort hoặc nhãn sai.
- Nếu mixture được tạo **sau khi nhìn kết quả D20** để đạt kết luận mong muốn, cần trình bày rõ là sensitivity analysis, không phải prior đã chỉ định độc lập.
- Khi số nhóm lớn hoặc prior phân cấp, hỗn hợp có thể được áp lên các tham số khác nhau; phải kiểm tra ý nghĩa nghiệp vụ của mỗi thành phần.

## 16. Phân cấp và partial pooling: prior cho nhiều nhóm có liên quan

Một nền tảng có thể có nhiều phân khúc: thị trường, kênh, mức giá hoặc cohort. Nhóm có 5 checkout và nhóm có 5.000 checkout không nên được đánh giá độ chắc chắn như nhau.

Mô hình **hierarchical Beta–Binomial** có thể viết:

\[
X_g\mid p_g\sim\operatorname{Binomial}(n_g,p_g),
\]

\[
p_g\mid\alpha,\beta\sim\operatorname{Beta}(\alpha,\beta),
\]

\[
(\alpha,\beta)\sim p(\alpha,\beta)
\quad\text{(hyperprior trên các tham số hợp lệ).}
\]

Các nhóm liên quan có thể **chia sẻ thông tin (partial pooling)** thông qua phân bố chung. Nhóm ít dữ liệu thường bị shrink về cấu trúc chung nhiều hơn; nhóm nhiều dữ liệu tự quyết định posterior của mình nhiều hơn.

**Nhưng cần điều kiện trao đổi được.** Nếu tỷ lệ của một thị trường bị chi phối bởi chính sách riêng, gom nó với thị trường khác mà không thêm biến giải thích có thể làm kết luận sai. Trong thực hành, có thể dùng hồi quy logistic phân cấp với covariate, hiệu ứng thời gian và nhóm khi cấu trúc dữ liệu đòi hỏi.

### Empirical Bayes và rủi ro dùng dữ liệu hai lần

**Empirical Bayes (EB)** ước lượng hyperparameter từ dữ liệu rồi dùng kết quả như prior plug-in cho các nhóm. Đây là một phương pháp thực tế, nhưng nếu dùng đúng dữ liệu của nhóm hiện tại để chọn prior rồi **lại coi prior đó hoàn toàn độc lập với dữ liệu khi báo độ bất định**, kết luận có thể quá tự tin.

Trong mô hình phân cấp Bayes đầy đủ, bất định của hyperparameter được truyền vào posterior. Với EB, cần ghi rõ phương pháp plug-in, phân tích độ nhạy và cân nhắc phân tách dữ liệu/cross-fitting theo mục tiêu. **Không cộng số lượt lịch sử hai lần** dưới hai tên “prior” và “likelihood”.

## 17. Chọn prior cho A/B test: so xác suất của hiệu ứng, không chỉ hai mean

Ví dụ **riêng, không cộng vào D20/D200**: một thử nghiệm được ngẫu nhiên hóa ở cấp người với **20 người ở nhánh A (8 thành công)** và **20 người ở nhánh B (10 thành công)**, mỗi người một outcome nhị phân đủ quan sát. Ta muốn suy luận:

\[
\Delta=p_B-p_A,\quad
P(\Delta>0\mid D),\quad
P(\Delta>\delta_{\rm business}\mid D).
\]

Nếu dùng các prior Beta độc lập **giống nhau cho hai nhánh**, posterior mean theo vài lựa chọn là:

| Prior mỗi nhánh | Mean A sau 8/20 | Mean B sau 10/20 | Mean \(\Delta\) |
| --- | ---: | ---: | ---: |
| Beta(1,1) | 9/22 = **40,91%** | 11/22 = **50,00%** | **+9,09 đpt** |
| Beta(2,8) | 10/30 = **33,33%** | 12/30 = **40,00%** | **+6,67 đpt** |
| Beta(20,80) | 28/120 = **23,33%** | 30/120 = **25,00%** | **+1,67 đpt** |

Đây là **chênh lệch posterior mean**, không phải \(P(\Delta>0)\). Muốn tính xác suất B tốt hơn A, phải dùng **hai phân bố posterior**, chẳng hạn rút mẫu Monte Carlo của \(p_A,p_B\) rồi tính tỷ lệ số lần \(p_B>p_A\). Bộ số chỉ có 20 người/nhánh nên độ bất định có thể lớn.

### Prior chung cho hai nhánh có giải quyết mọi vấn đề?

Không. Hai prior độc lập giống nhau là một cấu hình dễ hiểu nhưng không biểu diễn đầy đủ khả năng A/B dùng chung một baseline hay sự không chắc chắn của mức hiệu ứng. Với A/B test lớn hơn hoặc nhiều biến, có thể đặt **prior trực tiếp lên log-odds baseline và hiệu ứng điều trị**:

\[
\operatorname{logit}(p_A)=\alpha,\qquad
\operatorname{logit}(p_B)=\alpha+\tau.
\]

Khi ấy:

- Prior cho \(\alpha\) phản ánh kiến thức về baseline.
- Prior cho \(\tau\) phản ánh kỳ vọng về **hiệu ứng** (chẳng hạn quanh 0 với độ rộng được biện hộ).
- Sensitivity analysis phải kiểm tra độ rộng của **prior hiệu ứng**, không chỉ prior xác suất tuyệt đối.

Nếu phân bổ người dùng không ngẫu nhiên hoặc dữ liệu có giao thoa/vi phạm SUTVA, posterior chênh lệch không thể tự thành ước lượng nhân quả. **Bayes không thay thế thiết kế thử nghiệm.**

## 18. Khi prior không liên hợp: phân phối logit-normal, prior regularization và MCMC

Beta–Binomial hữu ích vì có công thức đóng. Các bài toán thực có thể dùng **logistic regression**, mô hình thời gian, hiệu ứng ngẫu nhiên hoặc nhiều mức phân cấp:

\[
y_i\sim\operatorname{Bernoulli}(\operatorname{logit}^{-1}(X_i\beta)),
\qquad \beta_j\sim\mathcal N(0,\sigma_j^2).
\]

Ở đây prior trên hệ số **log-odds** có nghĩa khác prior trên xác suất \(p\). Một prior \(\mathcal N(0,1)\) cho log-odds không cho xác suất có phân bố đều; mỗi hệ số cũng cần đặt trên **thang của predictor** và ý nghĩa thay đổi một đơn vị.

Khi dùng mô hình MCMC (ví dụ Stan/PyMC/brms), việc kiểm tra độ nhạy prior phải đi kèm **chẩn đoán tính toán**:

- **R-hat** gần 1 theo tiêu chuẩn phần mềm và **effective sample size của chuỗi MCMC** đủ cho các quantity cần báo.
- Không có hoặc đã xử lý thỏa đáng **divergent transitions**, cảnh báo treedepth/energy và vấn đề nhận dạng.
- Các chuỗi đạt trộn hợp lý; so trace plot, posterior predictive và mô hình thay thế.
- Kết quả sensitivity không bị nhầm với **Monte Carlo noise** do chạy MCMC chưa hội tụ.

**Phân biệt hai loại ESS:** effective sample size **của prior** trong Beta–Binomial và effective sample size **của MCMC** là hai khái niệm khác hoàn toàn. Một cái mô tả độ mạnh prior, cái kia mô tả hiệu quả tính toán của các mẫu tương quan trong chuỗi.

### Prior cho biến thiếu và các tham số khó xác định

Trong mô hình nhiều biến, prior của **độ lệch chuẩn hiệu ứng nhóm**, **tương quan** và **hệ số hồi quy khi phân tách hoàn hảo (separation)** có thể ảnh hưởng mạnh đến kết quả. Chỉ làm sensitivity trên prior của intercept rồi kết luận mô hình ổn định là chưa đủ. Nên chọn trục độ nhạy theo **những tham số quyết định câu hỏi kinh doanh và được dữ liệu xác định yếu**.

## 19. Python tự chứa: bảng prior, posterior, credible interval và quyết định

Khối mã dưới đây dùng **NumPy, pandas và SciPy**; mọi dữ liệu được khai báo tại chỗ. Mã là ví dụ để người học thực hành, **chưa được chạy trong quá trình biên soạn bài**.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import beta

priors = pd.DataFrame({
    "prior": [
        "uniform", "jeffreys", "skeptic_weak",
        "skeptic_strong", "supportive"
    ],
    "alpha": [1.0, 0.5, 2.0, 20.0, 8.0],
    "beta": [1.0, 0.5, 8.0, 80.0, 12.0],
})
assert priors[["alpha", "beta"]].gt(0).all().all()

priors["prior_mean"] = (
    priors["alpha"] / (priors["alpha"] + priors["beta"])
)
priors["prior_strength"] = priors["alpha"] + priors["beta"]

def posterior_table(x, n, threshold=0.34):
    if not (0 <= x <= n):
        raise ValueError("Yêu cầu 0 <= x <= n")
    out = priors.copy()
    out["post_alpha"] = out["alpha"] + x
    out["post_beta"] = out["beta"] + (n - x)
    out["post_mean"] = (
        out["post_alpha"] / (out["post_alpha"] + out["post_beta"])
    )
    out["ci_low"] = beta.ppf(
        0.025, out["post_alpha"], out["post_beta"]
    )
    out["ci_high"] = beta.ppf(
        0.975, out["post_alpha"], out["post_beta"]
    )
    out["prob_above_threshold"] = beta.sf(
        threshold, out["post_alpha"], out["post_beta"]
    )
    # Mô hình kinh doanh cực đơn giản: lợi ích 50 nếu success,
    # chi phí 17 luôn phát sinh khi chọn giữ công suất.
    out["expected_net_value"] = 50 * out["post_mean"] - 17
    out["reserve_capacity"] = out["expected_net_value"] > 0
    return out

d20 = posterior_table(x=8, n=20)
d200 = posterior_table(x=80, n=200)

assert np.isclose(
    d20.loc[d20["prior"].eq("uniform"), "post_mean"].iloc[0],
    9 / 22
)
assert np.isclose(
    d20.loc[d20["prior"].eq("skeptic_strong"), "post_mean"].iloc[0],
    28 / 120
)
assert np.isclose(
    d200.loc[d200["prior"].eq("skeptic_strong"), "post_mean"].iloc[0],
    100 / 300
)
assert d20["ci_low"].lt(d20["ci_high"]).all()
assert d20["prob_above_threshold"].between(0, 1).all()

print("D20: 8/20")
print(d20.round(4).to_string(index=False))
print("D200: 80/200, tình huống thay thế")
print(d200.round(4).to_string(index=False))
~~~

**Cách đọc bảng:** post_mean là trung bình hậu nghiệm; ci_low/ci_high là equal-tailed credible interval 95%; prob_above_threshold là \(P(p>0,34\mid D)\); reserve_capacity là hành động theo **expected net value giản lược**. **Không coi reserve_capacity là đề xuất triển khai thực tế** khi chưa kiểm chứng mô hình lợi ích, chi phí và ảnh hưởng của hành động.

### Vẽ prior và posterior cùng một thang xác suất

~~~python
import matplotlib.pyplot as plt
from scipy.stats import beta

grid = np.linspace(0.001, 0.999, 500)
choose = ["uniform", "skeptic_weak", "skeptic_strong"]

fig, axes = plt.subplots(1, 2, figsize=(12, 4))
for name in choose:
    p = priors.loc[priors["prior"].eq(name)].iloc[0]
    q = d20.loc[d20["prior"].eq(name)].iloc[0]
    axes[0].plot(
        grid, beta.pdf(grid, p["alpha"], p["beta"]),
        label=name
    )
    axes[1].plot(
        grid, beta.pdf(grid, q["post_alpha"], q["post_beta"]),
        label=name
    )

axes[0].set_title("Prior trước D20")
axes[1].set_title("Posterior sau 8/20")
for ax in axes:
    ax.axvline(0.4, linestyle="--", linewidth=1, label="8/20")
    ax.set_xlabel("Xác suất confirmed p")
    ax.set_ylabel("Mật độ")
    ax.set_xlim(0, 1)
    ax.legend()
fig.tight_layout()
plt.show()
~~~

Đường thẳng 0,40 trong hình **không phải giá trị posterior thật**; nó là tỷ lệ dữ liệu quan sát để đối chiếu. Mật độ prior/posterior có thể cao hơn 1 tại một điểm; điều đó **không sai**, vì diện tích dưới đường mật độ mới bằng 1.

## 20. Python: ma trận độ nhạy, prior predictive và robust mixture

### Thay tâm prior và độ mạnh độc lập

~~~python
import numpy as np
import pandas as pd
from scipy.stats import beta, betabinom

centers = [0.2, 0.3, 0.4, 0.5]
strengths = [2, 10, 20, 100]
x, n = 8, 20
records = []

for mu in centers:
    for m in strengths:
        a = mu * m
        b = (1 - mu) * m
        post_a = a + x
        post_b = b + n - x
        records.append({
            "prior_center": mu,
            "prior_strength": m,
            "post_mean": post_a / (post_a + post_b),
            "post_gt_034": beta.sf(0.34, post_a, post_b),
        })

sensitivity = pd.DataFrame(records)
matrix = sensitivity.pivot(
    index="prior_center", columns="prior_strength",
    values="post_mean"
)
assert np.isclose(matrix.loc[0.2, 10], 10 / 30)
assert np.isclose(matrix.loc[0.2, 100], 28 / 120)
assert np.isclose(matrix.loc[0.4, 20], 0.4)
print(matrix.round(3))
~~~

### Prior predictive: số confirmed trước dữ liệu

~~~python
from scipy.stats import betabinom

n = 20
for name, a, b in [
    ("uniform", 1.0, 1.0),
    ("skeptic_weak", 2.0, 8.0),
    ("skeptic_strong", 20.0, 80.0),
]:
    p_at_least_8 = betabinom.sf(7, n, a, b)
    predictive_interval = betabinom.ppf(
        [0.025, 0.975], n, a, b
    )
    print(name, {
        "prior_expected_successes": n * a / (a + b),
        "prior_P_X_ge_8": p_at_least_8,
        "prior_predictive_95pct_interval": predictive_interval,
    })
~~~

Những xác suất trong bảng được tính **trước khi cập nhật posterior** theo từng prior giả định. Dùng chúng làm chẩn đoán xem dữ liệu 8/20 có quá bất ngờ dưới prior hay không, **không làm chứng cứ nhân quả hoặc p-value kiểm định chuẩn**.

### Robust mixture: cập nhật cả các trọng số thành phần

~~~python
import numpy as np
from scipy.special import betaln, logsumexp
from scipy.stats import beta

x, n = 8, 20
mixture_weight = np.array([0.8, 0.2])
alpha = np.array([20.0, 1.0])
beta_shape = np.array([80.0, 1.0])

# Bỏ hệ số tổ hợp chung vì triệt tiêu khi chuẩn hóa.
log_marginal_components = (
    betaln(alpha + x, beta_shape + n - x)
    - betaln(alpha, beta_shape)
)
log_unnormalized = (
    np.log(mixture_weight) + log_marginal_components
)
posterior_component_weight = np.exp(
    log_unnormalized - logsumexp(log_unnormalized)
)

component_means = (
    (alpha + x) / (alpha + beta_shape + n)
)
mixture_posterior_mean = np.sum(
    posterior_component_weight * component_means
)
mixture_prob_above_034 = np.sum(
    posterior_component_weight
    * beta.sf(0.34, alpha + x, beta_shape + n - x)
)

assert np.isclose(posterior_component_weight.sum(), 1)
assert np.all(posterior_component_weight >= 0)
assert 0 <= mixture_posterior_mean <= 1
assert 0 <= mixture_prob_above_034 <= 1

print("Trọng số thành phần sau dữ liệu:", posterior_component_weight)
print("Posterior mean hỗn hợp:", mixture_posterior_mean)
print("P(p>0.34 | D20, mixture):", mixture_prob_above_034)
~~~

**Điểm đối soát:** posterior của mixture **không** đơn giản bằng 0,8 lần posterior của Beta(20,80) cộng 0,2 lần posterior của Beta(1,1) với trọng số **giữ nguyên**. Dữ liệu làm thay đổi trọng số **thành phần posterior** theo marginal likelihood.

## 21. Python: xác suất nhánh B tốt hơn A trong bài toán hai nhóm

Ví dụ này **riêng với D20/D200**: nhánh A có 8/20, B có 10/20, người dùng được phân bổ độc lập trong một thiết kế thử nghiệm đúng giả định.

~~~python
import numpy as np
from scipy.stats import beta

rng = np.random.default_rng(2026)
n_draws = 200_000
cases = [
    ("uniform", 1.0, 1.0),
    ("skeptic_weak", 2.0, 8.0),
    ("skeptic_strong", 20.0, 80.0),
]

results = []
for name, a, b in cases:
    p_a = rng.beta(a + 8, b + 12, size=n_draws)
    p_b = rng.beta(a + 10, b + 10, size=n_draws)
    delta = p_b - p_a
    results.append({
        "prior": name,
        "posterior_mean_delta": delta.mean(),
        "prob_B_gt_A": np.mean(delta > 0),
        "prob_B_advantage_over_05pp": np.mean(delta > 0.05),
        "ci_lower": np.quantile(delta, 0.025),
        "ci_upper": np.quantile(delta, 0.975),
    })

for row in results:
    print(row)
~~~

Đây là **Monte Carlo từ các Beta posterior có công thức đóng**, không phải MCMC. Kết quả ước lượng xác suất và phân vị có sai số Monte Carlo nhỏ; thay seed/số lượt rút có thể đổi chút ít chữ số. **Không so các kết quả bằng chính xác từng chữ số** với một lần chạy khác.

Nếu bài toán thực có **prior chung liên kết hai nhánh**, phân phối hiệu ứng được tính từ posterior **chung** chứ không rút hai Beta độc lập như code minh họa. Và nếu ngẫu nhiên hóa theo **cụm** hoặc một khách có nhiều dòng, phải mô hình hóa đúng đơn vị ngẫu nhiên hóa.

## 22. R base tự chứa: cùng posterior và prior predictive

R có đủ hàm **dbeta, pbeta, qbeta, lbeta và lchoose** cho ví dụ liên hợp, không cần tự cài thư viện bên ngoài:

~~~r
priors <- data.frame(
  prior = c(
    "uniform", "jeffreys", "skeptic_weak",
    "skeptic_strong", "supportive"
  ),
  a = c(1, 0.5, 2, 20, 8),
  b = c(1, 0.5, 8, 80, 12)
)

x <- 8
n <- 20
threshold <- 0.34

priors$post_a <- priors$a + x
priors$post_b <- priors$b + (n - x)
priors$post_mean <- (
  priors$post_a / (priors$post_a + priors$post_b)
)
priors$ci_low <- qbeta(
  0.025, priors$post_a, priors$post_b
)
priors$ci_high <- qbeta(
  0.975, priors$post_a, priors$post_b
)
priors$post_gt_threshold <- pbeta(
  threshold, priors$post_a, priors$post_b,
  lower.tail = FALSE
)

stopifnot(
  isTRUE(all.equal(priors$post_mean[1], 9 / 22)),
  isTRUE(all.equal(priors$post_mean[3], 10 / 30)),
  isTRUE(all.equal(priors$post_mean[4], 28 / 120)),
  all(priors$ci_low < priors$ci_high)
)
print(priors)

# Prior predictive của Beta(20,80) trên 20 lượt:
k <- 0:n
a0 <- 20
b0 <- 80
prior_predictive_prob <- exp(
  lchoose(n, k)
  + lbeta(a0 + k, b0 + n - k)
  - lbeta(a0, b0)
)
stopifnot(
  abs(sum(prior_predictive_prob) - 1) < 1e-10
)

p_at_least_8 <- sum(
  prior_predictive_prob[k >= 8]
)
print(p_at_least_8)

# Mã D200 là TÌNH HUỐNG THAY THẾ, không cộng D20.
priors$post_mean_d200 <- (
  (priors$a + 80) / (priors$a + priors$b + 200)
)
stopifnot(
  isTRUE(all.equal(priors$post_mean_d200[4], 100 / 300))
)
print(priors[, c("prior", "post_mean_d200")])
~~~

**Lưu ý khi so R/Python:** kiểm tra cùng \(\alpha,\beta\), cùng x/n, cùng định nghĩa equal-tailed interval và cùng số chữ số làm tròn. Kết quả Monte Carlo có thể dao động nhẹ nhưng các phép tính Beta–Binomial có công thức đóng phải nhất quán khi cùng tham số.

## 23. Một quy trình phân tích prior có thể kiểm toán

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và quyết định cần hỗ trợ"] --> B["Định nghĩa outcome, grain, cohort, as_of và chất lượng nguồn"]
    B --> C["Chọn likelihood và xác minh giả định dữ liệu"]
    C --> D["Thu thập tri thức lịch sử/độc lập và elicitation"]
    D --> E["Đăng ký prior baseline, prior thay thế và độ mạnh"]
    E --> F["Prior predictive check trước dữ liệu đang xét"]
    F --> G["Cập nhật posterior theo cùng likelihood"]
    G --> H["Kiểm tra posterior predictive và chẩn đoán mô hình"]
    H --> I["Sensitivity: tâm prior, độ mạnh, mixture, likelihood"]
    I --> J{"Kết luận hoặc hành động có ổn định?"}
    J -->|"Có"| K["Báo posterior, độ bất định, giả định và expected utility"]
    J -->|"Không"| L["Nêu ngưỡng đảo chiều, điều tra conflict, thu dữ liệu mới"]
    L --> K
    K --> M["Lưu data snapshot, prior specification, code và hạn chế"]
~~~

### Tài liệu hóa tối thiểu

Một báo cáo nên lưu:

- **Lý do chọn prior** và nguồn lịch sử/đánh giá chuyên gia, ngày phiên bản và nhóm áp dụng.
- **Tâm, độ rộng, phân vị và độ mạnh prior**; không chỉ ghi tên “weakly informative”.
- **Likelihood**, đơn vị phân tích, dữ liệu missing, số thành công/thất bại, as_of và phiên bản metric.
- **Prior predictive** và những dấu hiệu prior–data conflict, cùng cách điều tra.
- **Posterior**: mean/median hoặc ước lượng liên quan, credible interval, xác suất vượt ngưỡng, posterior predictive.
- **Bảng sensitivity** cho tất cả prior có lý do, không chỉ lựa chọn thuận lợi.
- **Quy tắc quyết định**: hàm chi phí/lợi ích, ngưỡng, giới hạn năng lực và cách xử lý rủi ro.
- **Kiểm tra tính toán và mô hình**: khi có MCMC phải ghi chẩn đoán hội tụ, ESS tính toán và cảnh báo.
- **Giới hạn suy luận**: nguồn khác quần thể, drift, chọn mẫu, phụ thuộc/cụm, tracking, không có suy luận nhân quả mặc định.

## 24. Những lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Gọi Beta(1,1) hoàn toàn “không thông tin” | Quên prior phụ thuộc thang tham số | Ghi rõ phân bố và so Jeffreys/prior khác |
| Chọn prior supportive sau khi thấy tỷ lệ 40% | Prior bị “thiết kế theo đáp án” | Elicit độc lập trước dữ liệu; nếu đổi sau thì đánh dấu khám phá |
| Dùng chính dữ liệu D20 để chọn prior rồi cập nhật D20 lần nữa | **Double counting** | Phân tách nguồn hoặc mô hình phân cấp đúng |
| Coi prior strength \(m_0=100\) là 100 đơn lịch sử thật | Gán nguồn chứng cứ không tồn tại | Nêu \(m_0\) chỉ là tham số/pseudo-count của prior |
| So duy nhất posterior mean | Bỏ qua độ rộng, xác suất ngưỡng, hành động | So credible interval, tail probability và expected utility |
| Thấy prior mạnh và dữ liệu mâu thuẫn rồi tự xóa prior | Che mất conflict | Prior predictive, kiểm tra nguồn, robust sensitivity có dấu vết |
| Giữ trọng số mixture sau khi cập nhật | Tính sai mixture posterior | Cập nhật trọng số thành phần theo marginal likelihood |
| Dùng Kish ESS, MCMC ESS và prior ESS như một số | Nhầm ba khái niệm khác nhau | Đặt tên và định nghĩa riêng |
| Dùng posterior interval làm prediction interval | Đánh giá thấp bất định của số lượt tương lai | Dùng posterior predictive Beta–Binomial |
| Dùng Beta–Binomial cho nhiều checkout cùng khách mà không xét phụ thuộc | Posterior có thể quá hẹp | Phân tích cụm, hierarchical/overdispersion |
| Lấy prior từ lịch sử đo 7 ngày cho outcome 24 giờ | Prior không cùng metric | Chuẩn hóa cohort, cửa sổ thời gian, tracking |
| Chọn prior mạnh từ phân khúc không trao đổi được | Shrink về kết quả của quần thể khác | Kiểm tra exchangeability, phân cấp hoặc prior robust |
| Thấy \(P(p>p^*)\) cao rồi gọi là tác động của can thiệp | Nhầm propensity và causal effect | Dùng thử nghiệm/thiết kế nhân quả nếu cần |
| Gọi kết quả MCMC chưa hội tụ là độ nhạy prior | Nhiễu tính toán lẫn với bất định mô hình | Chẩn đoán R-hat, ESS, divergences, MCSE |
| Chỉ công bố prior cho kết quả mong muốn | Thiên lệch báo cáo | Bảng sensitivity toàn diện, ngưỡng đảo chiều |
| Dùng Bayes factor mà không nêu prior của mỗi giả thuyết | Evidence cực nhạy prior tham số | Công bố prior, model space và robustness |

### Bayes factor có cần kiểm tra prior không?

**Có, đặc biệt quan trọng.** Bayes factor so **marginal likelihood** giữa các mô hình:

\[
BF_{10}=\frac{p(D\mid M_1)}{p(D\mid M_0)}.
\]

Marginal likelihood lấy tích phân likelihood theo prior của tham số trong mỗi mô hình, nên kết quả có thể **rất nhạy với độ rộng prior**. Một prior quá khuếch tán ở mô hình phức tạp có thể làm thay đổi evidence mạnh dù posterior các hệ số quan tâm trông giống nhau.

Không chọn prior dựa trên Bayes factor sau khi xem kết quả để đạt nhãn “bằng chứng mạnh”. Khi so mô hình, cần định nghĩa prior model probability nếu muốn hậu nghiệm xác suất mô hình, kiểm tra sensitivity của Bayes factor và xác định câu hỏi thực sự là **dự báo, ước lượng tham số hay chọn mô hình**.

## 25. Bài tập thực hành độc lập

### Đề bài

Một phân khúc mới có **20 checkout độc lập**, đủ thời gian theo dõi, trong đó **6 checkout confirmed trong 24 giờ**. Đây là **bộ dữ liệu giả định riêng**, không cộng với D20 hay D200 trước đó. Cơ chế mô hình hóa:

\[
X\mid p\sim\operatorname{Binomial}(20,p).
\]

Trước khi xem dữ liệu mới, nhóm cân nhắc bốn prior:

| Phương án | Prior | Ghi chú |
| --- | --- | --- |
| A | Beta(1,1) | Uniform baseline |
| B | Beta(2,8) | Skeptical yếu, tâm 20% |
| C | Beta(20,80) | Skeptical mạnh, tâm 20% |
| D | Beta(8,12) | Supportive, tâm 40% |

Giả sử bài toán quyết định đơn giản: chi phí giữ một đơn vị công suất = **15**, giá trị thu được khi checkout confirmed = **50**, không có thành phần khác, và hành động không làm thay đổi \(p\).

**Yêu cầu:**

1. Tính tỷ lệ confirmed quan sát và **tâm/độ mạnh** của từng prior.
2. Cập nhật bốn posterior Beta và tính **posterior mean**.
3. Với ngưỡng expected utility \(p^*=15/50\), phương án nào cho quyết định giữ công suất theo **posterior mean**?
4. Nếu bổ sung một tình huống khác có **60 confirmed/200 checkout**, cùng 30% quan sát, tính posterior mean theo A và C. So sánh độ nhạy prior; **không cộng** hai bộ dữ liệu.
5. Đề xuất cách tính \(P(p>0,30\mid D)\) và equal-tailed credible interval 95%, không cần tra bảng bằng tay.
6. Nếu thấy kết quả phân tích nhạy mạnh với prior C, nên báo và điều tra những gì trước khi đưa khuyến nghị?

### Tự đối chiếu

**Câu 1.** Tỷ lệ quan sát **6/20 = 30%**. Tâm và độ mạnh lần lượt:

- A: \(0,5; m_0=2\).
- B: \(0,2; m_0=10\).
- C: \(0,2; m_0=100\).
- D: \(0,4; m_0=20\).

**Câu 2.** Vì có 6 confirmed và 14 non-confirmed:

| Prior | Posterior | Posterior mean |
| --- | --- | ---: |
| A: Beta(1,1) | **Beta(7,15)** | **7/22 = 31,82%** |
| B: Beta(2,8) | **Beta(8,22)** | **8/30 = 26,67%** |
| C: Beta(20,80) | **Beta(26,94)** | **26/120 = 21,67%** |
| D: Beta(8,12) | **Beta(14,26)** | **14/40 = 35,00%** |

**Câu 3.** Ngưỡng expected utility = \(15/50=\mathbf{30\%}\). Theo **quy tắc kỳ vọng tuyến tính của đề**: A và D có posterior mean >30% nên **giữ**; B và C <30% nên **không giữ**. Đây là kết quả phụ thuộc prior và giả định kinh tế của đề, không tự thay thế quyết định thật.

**Câu 4.** Với dữ liệu **khác** 60/200 = 30%:

\[
E[p\mid D200,A]=\frac{61}{202}\approx\mathbf{30,20\%},
\]

\[
E[p\mid D200,C]=\frac{80}{300}\approx\mathbf{26,67\%}.
\]

Khi cỡ mẫu lớn hơn với cùng tỷ lệ dữ liệu, prior mạnh vẫn ảnh hưởng nhưng ít hơn so với bộ 20 lượt.

**Câu 5.** Với từng posterior Beta(a,b), dùng **1 − CDF Beta(0,30; a,b)** hoặc **scipy.stats.beta.sf(0.30, a, b)** / **pbeta(0.30, a, b, lower.tail=FALSE)**. Credible interval lấy **qbeta(0,025; a,b)** và **qbeta(0,975; a,b)** hoặc SciPy beta.ppf với 0.025, 0.975. Báo cả mô hình và prior đi kèm xác suất/khoảng.

**Câu 6.** Ghi bảng bốn prior và quyết định đảo chiều, xem bằng chứng prior C từ lịch sử có cùng metric/khung/điều kiện không; thực hiện prior predictive, kiểm tra data quality/censoring/selection bias; cân nhắc thu thêm dữ liệu, mô hình robust hoặc phân cấp và phân tích độ nhạy của chi phí. Không thay prior hậu nghiệm để có quyết định mong muốn mà không công bố.

## 26. Checklist trước khi bàn giao phân tích prior sensitivity

- [ ] Đã xác định câu hỏi kinh doanh, tham số quan tâm và **quyết định cần hỗ trợ**.
- [ ] Đơn vị quan sát, khóa, cửa sổ outcome, cohort trưởng thành và nguồn COMPLETE được kiểm tra.
- [ ] Likelihood thể hiện đúng dữ liệu nhị phân, phụ thuộc/cụm hoặc overdispersion khi có.
- [ ] Prior có nguồn gốc, ngày, quần thể tham chiếu và mục tiêu rõ ràng.
- [ ] Đã khai báo **tâm, độ rộng/phân vị, tham số và độ mạnh** của prior.
- [ ] Không dùng chính dữ liệu hiện tại hai lần để tạo prior và likelihood.
- [ ] Đã có **prior predictive check** và ghi dấu hiệu prior–data conflict.
- [ ] Bộ sensitivity có ít nhất một prior yếu và các prior có cơ sở thay thế.
- [ ] Kiểm tra riêng ảnh hưởng của **tâm prior và độ mạnh**, không gộp lẫn.
- [ ] Báo posterior mean/median, credible interval và các xác suất ngưỡng liên quan.
- [ ] Nếu dùng quyết định kinh doanh, hàm utility/loss, ngưỡng và giả định tác động hành động đã rõ.
- [ ] Đã kiểm tra **posterior predictive**, không dùng credible interval của p thay khoảng dự báo số lượt.
- [ ] Nếu dùng mixture, cập nhật trọng số thành phần theo evidence và kiểm tra độ nhạy của mixture weight.
- [ ] Nếu dùng phân cấp/Empirical Bayes, ghi rõ exchangeability và độ bất định hyperparameter.
- [ ] Với MCMC, R-hat, ESS tính toán, divergence và MCSE được kiểm tra riêng.
- [ ] Nếu so Bayes factor, prior tham số và model space được báo, có sensitivity.
- [ ] Có bảng kết quả đủ mọi prior, nêu rõ **những prior làm đảo chiều hành động**.
- [ ] Có phân biệt suy luận về tỷ lệ quan sát với tác động nhân quả của can thiệp.
- [ ] Có lưu data snapshot, code, seed, phiên bản mô hình, assumptions và phương pháp chấm quyết định.

**Ghi nhớ:** Prior không phải thứ nên chọn để kết quả “đẹp”, cũng không phải thứ tự động biến mất khi có dữ liệu. Chọn prior là **cam kết minh bạch về tri thức trước nghiên cứu**; kiểm tra độ nhạy là cách đánh giá mức độ kết luận **phụ thuộc vào cam kết ấy**. Khi posterior, dự báo và quyết định vẫn hợp lý qua các prior được biện hộ, phân tích có cơ sở vững hơn. Khi kết luận đảo chiều, cần công bố sự bất ổn, điều tra dữ liệu và nguồn prior, rồi đưa khuyến nghị tương xứng với bằng chứng.
