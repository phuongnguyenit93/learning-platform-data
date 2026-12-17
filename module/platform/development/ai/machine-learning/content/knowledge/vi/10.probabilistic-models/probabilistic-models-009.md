# So sánh cách tiếp cận Bayesian với ước lượng tham số điểm

Trong học máy (Machine Learning — ML), nhiều thuật toán phải ước lượng **tham số** của một mô hình xác suất từ dữ liệu. Ví dụ, nền tảng học tập muốn ước lượng xác suất học viên hoàn tất một dạng bài tập; hệ thống phát hiện thư rác muốn ước lượng xác suất xuất hiện một từ trong mỗi lớp; hoặc mô hình hồi quy muốn ước lượng các hệ số dự đoán kết quả.

Có hai cách nhìn quan trọng. **Ước lượng tham số điểm (point estimation)** chọn một giá trị cụ thể cho tham số, ví dụ xác suất hoàn tất bằng `0,8`. **Cách tiếp cận Bayesian** biểu diễn sự chưa chắc chắn về tham số bằng một **phân phối xác suất**, sau đó cập nhật phân phối ấy khi quan sát dữ liệu. Bayesian vẫn có thể cho ra **một con số tóm tắt** như trung bình hậu nghiệm hoặc MAP, nhưng phân phối hậu nghiệm chứa nhiều thông tin hơn một giá trị duy nhất.

Trong chương **Mô hình xác suất** của module AI và ML, bài học này giải thích cách lựa chọn mô hình, ước lượng tham số và đánh giá sự không chắc chắn. Đây là nền tảng cho chu trình biến bài toán thực tế thành bài toán suy luận hoặc học máy, chuẩn bị dữ liệu, so sánh mô hình cổ điển, phân tích sai số và khả năng khái quát hóa.

Sau bài học, người học có thể:

1. Phân biệt **likelihood**, **prior**, **posterior** và **posterior predictive**.
2. Tính và so sánh **maximum likelihood estimation (MLE)**, **maximum a posteriori (MAP)** và **posterior mean** trong một ví dụ cụ thể.
3. Giải thích vì sao các phương pháp cho kết quả khác nhau khi dữ liệu ít và thường gần nhau hơn khi dữ liệu có nhiều thông tin.
4. Phân biệt **credible interval** với **confidence interval**, tránh diễn giải xác suất không đúng.
5. Hiểu vai trò của phân phối hậu nghiệm trong dự đoán, ra quyết định, kiểm tra độ nhạy và phân tích sai số.
6. Chạy một ví dụ Python đơn giản và đánh giá những giả định làm kết quả có hoặc không có giá trị thực tế.

## 1. Tham số, dữ liệu và bài toán ước lượng

Giả sử mỗi lần học viên làm một bài tập có hai kết quả: **hoàn tất** (1) hoặc **chưa hoàn tất** (0). Một mô hình ban đầu có thể dùng phân phối Bernoulli:

\[
y_i\mid\theta\sim\operatorname{Bernoulli}(\theta),
\qquad
P(y_i=1\mid\theta)=\theta,
\quad 0\le\theta\le1.
\]

Ở đây \(\theta\) là **tham số chưa biết**, còn \(D=\{y_1,\ldots,y_n\}\) là dữ liệu quan sát. Nếu giả định các quan sát độc lập có điều kiện theo \(\theta\), likelihood là:

\[
L(\theta;D)
=P(D\mid\theta)
=\prod_{i=1}^{n}\theta^{y_i}(1-\theta)^{1-y_i}.
\]

Đặt \(s=\sum_i y_i\) là số lần hoàn tất và \(f=n-s\) là số lần chưa hoàn tất:

\[
L(\theta;D)=\theta^s(1-\theta)^f.
\]

Điều này **không nói** dữ liệu học viên trong thực tế chắc chắn độc lập hay có cùng xác suất: đó là một **giả định mô hình** cần kiểm chứng. Nhiều lượt của cùng học viên, độ khó bài khác nhau, thay đổi theo thời gian hoặc hỗ trợ của giáo viên đều có thể làm giả định Bernoulli đơn giản không phù hợp.

### Likelihood không phải posterior

| Đối tượng | Ký hiệu | Cách hiểu |
| --- | --- | --- |
| **Dữ liệu** | \(D\) | Những gì đã quan sát và ghi nhận |
| **Tham số** | \(\theta\) | Đại lượng mô hình chưa biết |
| **Likelihood** | \(P(D\mid\theta)\) | Với một giá trị tham số cho trước, dữ liệu quan sát có mức phù hợp ra sao? |
| **Prior** | \(p(\theta)\) | Giả định về các giá trị tham số trước khi dùng bộ dữ liệu hiện tại |
| **Posterior** | \(p(\theta\mid D)\) | Phân phối tham số sau khi kết hợp prior và dữ liệu |
| **Posterior predictive** | \(p(y_*\mid D)\) | Phân phối kết quả mới khi đã tính đến sự chưa chắc chắn của tham số |

Một lỗi phổ biến là coi \(P(D\mid\theta)\) và \(P(\theta\mid D)\) như nhau. Chúng là **hai xác suất có điều kiện theo hai chiều khác nhau**; posterior phải dùng công thức Bayes và prior.

## 2. Ước lượng tham số điểm: MLE và những giới hạn

**Ước lượng điểm** xuất ra một giá trị \(\hat\theta\) thay vì toàn bộ phân phối trên tham số. Một phương pháp kinh điển là **maximum likelihood estimation (MLE)**:

\[
\boxed{\hat\theta_{\mathrm{MLE}}
=\underset{\theta}{\arg\max}\;P(D\mid\theta).}
\]

Với mô hình Bernoulli, log-likelihood là:

\[
\ell(\theta)=s\log\theta+f\log(1-\theta).
\]

Khi \(0<s<n\), cho đạo hàm bằng 0:

\[
\frac{d\ell}{d\theta}
=\frac{s}{\theta}-\frac{f}{1-\theta}=0
\quad\Longrightarrow\quad
\hat\theta_{\mathrm{MLE}}=\frac{s}{n}.
\]

Công thức \(\hat\theta=s/n\) cũng đúng ở hai trường hợp biên \(s=0\) và \(s=n\), khi MLE lần lượt nằm ở biên 0 và 1.

Ví dụ có **8 lần hoàn tất trên 10 lần làm bài**:

\[
\hat\theta_{\mathrm{MLE}}=\frac{8}{10}=0{,}8.
\]

Đây là **ước lượng xác suất hoàn tất dưới mô hình Bernoulli**, không phải bảo đảm rằng xác suất thật chính xác bằng 0,8. Nếu sử dụng một giá trị duy nhất và bỏ qua độ bất định, hệ thống có thể trở nên quá tự tin, đặc biệt khi dữ liệu ít.

### MLE có gì hữu ích?

- Thường dễ diễn giải, có nhiều thuật toán tối ưu hiệu quả và dùng được cho mô hình có rất nhiều tham số.
- Khi dữ liệu đủ thông tin và các điều kiện thống kê thích hợp, MLE có nhiều tính chất tiệm cận tốt.
- Đóng vai trò **baseline** hợp lý để so sánh với những phương pháp phức tạp hơn.
- Có thể đi kèm **khoảng tin cậy theo tần suất**, kiểm định, bootstrap hoặc xấp xỉ độ bất định; ước lượng điểm **không đồng nghĩa** với việc hoàn toàn không có phương pháp đánh giá sai số.

### MLE chưa trả lời điều gì?

- Nếu chỉ có 2 lần quan sát và cả hai đều thành công, MLE là 1; nhưng điều đó **không chứng minh xác suất thực bằng 100%**.
- Giá trị MLE đơn lẻ không cho biết trực tiếp phạm vi các tham số còn hợp lý.
- Điểm ước lượng có thể dao động mạnh khi dữ liệu ít, mất cân bằng hoặc không đại diện.
- MLE phụ thuộc cấu trúc likelihood; nếu giả định dữ liệu sai, ước lượng có thể thiếu ý nghĩa hoặc sai lệch.

## 3. Bayesian: cập nhật phân phối bằng chứng cứ

**Bayesian inference** xem mức độ chưa biết của tham số \(\theta\) được mô tả bằng phân phối xác suất. Định lý Bayes:

\[
\boxed{
p(\theta\mid D)
=\frac{P(D\mid\theta)p(\theta)}{P(D)}
}
\]

với:

\[
P(D)=\int P(D\mid\theta)p(\theta)\,d\theta
\]

cho trường hợp tham số liên tục và mẫu số xác định, dương. Khi chỉ cần phân phối chưa chuẩn hóa:

\[
p(\theta\mid D)\propto P(D\mid\theta)\,p(\theta).
\]

| Thành phần | Vai trò |
| --- | --- |
| **Prior \(p(\theta)\)** | Phân phối tham số trước bộ dữ liệu hiện tại; mã hóa giả định hoặc tri thức đã có |
| **Likelihood \(P(D\mid\theta)\)** | Mức độ dữ liệu ủng hộ từng giá trị tham số theo mô hình |
| **Evidence \(P(D)\)** | Hệ số chuẩn hóa để posterior có tổng xác suất bằng 1; cũng có vai trò trong so sánh mô hình Bayesian khi được dùng đúng |
| **Posterior \(p(\theta\mid D)\)** | Phân phối cập nhật sau quan sát dữ liệu |

Không nên nói “prior là thành kiến nên Bayesian không khách quan”, cũng không nên nói “chỉ cần prior tốt là mô hình chắc chắn đúng”. Prior là **một giả định có thể kiểm tra và giải thích**. Kết quả Bayesian phải được hiểu **có điều kiện theo dữ liệu, prior và cấu trúc likelihood đã chọn**.

### Kết quả Bayesian không nhất thiết phải là một phân phối được lưu nguyên vẹn

Từ posterior, ta có thể tính:

- **Posterior mean:** \(\hat\theta_{\mathrm{mean}}=E[\theta\mid D]\).
- **Posterior median:** trung vị của \(p(\theta\mid D)\).
- **MAP (maximum a posteriori):** \(\hat\theta_{\mathrm{MAP}}=\arg\max_\theta p(\theta\mid D)\), nếu cực đại được xác định phù hợp.
- **Credible interval:** một khoảng chứa một tỷ lệ xác suất posterior đã chọn.
- **Posterior predictive:** xác suất của một quan sát tương lai sau khi tích phân theo posterior.

Như vậy, “**Bayesian**” và “**trả ra một giá trị điểm**” **không phải hai lựa chọn loại trừ nhau**: MAP và posterior mean là **những ước lượng điểm dựa trên posterior**. Khác biệt chính nằm ở **cách sử dụng thông tin prior và độ bất định**, không chỉ là kiểu dữ liệu đầu ra của thuật toán.

## 4. Ví dụ tính tay: Beta–Bernoulli với 8 thành công trên 10 lần

Vẫn xét 10 lần làm bài, có \(s=8\) lần hoàn tất và \(f=2\) lần không hoàn tất. Để làm rõ cách cập nhật Bayesian, giả sử prior:

\[
\theta\sim\operatorname{Beta}(\alpha,\beta),
\qquad
\alpha=2,\quad\beta=2.
\]

Mật độ Beta có dạng:

\[
p(\theta)
=\frac{\theta^{\alpha-1}(1-\theta)^{\beta-1}}
{B(\alpha,\beta)},
\qquad 0<\theta<1.
\]

Beta(2,2) đối xứng quanh 0,5 và không tập trung ở biên 0 hoặc 1. Đây là **prior minh họa**, không phải khẳng định xác suất hoàn tất của mọi học viên nên gần 50%.

Vì likelihood Bernoulli có dạng \(\theta^s(1-\theta)^f\), posterior là:

\[
p(\theta\mid D)
\propto\theta^{\alpha+s-1}(1-\theta)^{\beta+f-1}.
\]

Do đó:

\[
\boxed{
\theta\mid D\sim\operatorname{Beta}(\alpha+s,\,\beta+f)
=\operatorname{Beta}(10,4).
}
\]

Đây là một cặp **prior–likelihood liên hợp (conjugate)**: posterior vẫn thuộc họ phân phối Beta. Nhờ vậy có thể tính nhiều kết quả trực tiếp, không cần phương pháp mô phỏng phức tạp.

### 4.1. MLE, MAP và trung bình hậu nghiệm

| Phương pháp | Công thức cho ví dụ | Kết quả |
| --- | --- | ---: |
| **MLE** | \(s/n=8/10\) | **0,8000** |
| **MAP** | \((\alpha+s-1)/(\alpha+\beta+n-2)=9/12\) | **0,7500** |
| **Posterior mean** | \((\alpha+s)/(\alpha+\beta+n)=10/14\) | **0,7143** |
| **Prior mean** | \(\alpha/(\alpha+\beta)=2/4\) | **0,5000** |

Với \(\operatorname{Beta}(a,b)\) có \(a>1\) và \(b>1\), **mode** ở trong khoảng (0,1) và bằng:

\[
\hat\theta_{\mathrm{MAP}}=\frac{a-1}{a+b-2}.
\]

Nếu \(a\le1\) hoặc \(b\le1\), công thức này **không được dùng máy móc**: posterior mode có thể nằm ở biên, không duy nhất hoặc không có cực đại hữu hạn ở phần trong.

Vì posterior trong ví dụ là Beta(10,4), MAP là 0,75, còn mean là khoảng 0,7143. **Đây là ba phép tóm tắt khác nhau từ cùng một mô hình và dữ liệu**, không phải ba phép đo của ba thực tế khác nhau.

### 4.2. Vì sao kết quả Bayesian nghiêng về prior?

Trung bình posterior có thể viết:

\[
E[\theta\mid D]
=\frac{\alpha+s}{\alpha+\beta+n}
=\frac{n}{n+\alpha+\beta}\frac{s}{n}
+\frac{\alpha+\beta}{n+\alpha+\beta}
\frac{\alpha}{\alpha+\beta}.
\]

Với ví dụ, trọng số dữ liệu là \(10/14\), trọng số prior là \(4/14\). Suy ra:

\[
E[\theta\mid D]
=\frac{10}{14}(0{,}8)+\frac{4}{14}(0{,}5)
=\frac{10}{14}\approx0{,}7143.
\]

Hiện tượng này thường gọi là **shrinkage**: ước lượng được kéo về một giá trị tham chiếu bởi prior, đặc biệt khi số quan sát ít. Có thể xem \(\alpha,\beta\) như lượng thông tin giả định tương đương trong cách diễn giải của mô hình Beta–Bernoulli, nhưng **không được xem prior là những lần làm bài thật đã được quan sát**.

### 4.3. Vì sao cùng MLE nhưng mức bất định khác nhau?

Với prior Beta(2,2), hai bộ dữ liệu minh họa:

| Số thành công / số lần | MLE | Posterior | Posterior mean |
| --- | ---: | --- | ---: |
| 0 / 2 | 0 | Beta(2,4) | \(2/6\approx0{,}3333\) |
| 0 / 100 | 0 | Beta(2,102) | \(2/104\approx0{,}0192\) |
| 8 / 10 | 0,8 | Beta(10,4) | \(10/14\approx0{,}7143\) |

MLE của cả hai hàng đầu đều bằng 0, nhưng **không thể coi hai quan sát 0/2 và 0/100 là bằng chứng có sức nặng như nhau**. Posterior của hàng 0/100 tập trung gần 0 nhiều hơn, phản ánh dữ liệu đã cung cấp nhiều thông tin hơn trong cùng một mô hình.

Một cách diễn giải đúng là: dữ liệu ít thường khiến **prior ảnh hưởng đáng kể**; khi số lượng quan sát tăng và giả định phù hợp, ảnh hưởng tương đối của một prior cố định thường giảm.

## 5. Posterior predictive: không chỉ dự đoán bằng cách thế một tham số

Nếu chỉ dùng MLE để dự đoán lần làm bài kế tiếp, ta có:

\[
P(y_*=1\mid\hat\theta_{\mathrm{MLE}})=0{,}8.
\]

Với Bayesian, ta tích phân theo **mọi giá trị tham số có thể** dưới posterior:

\[
\boxed{
p(y_*\mid D)=\int p(y_*\mid\theta)\,p(\theta\mid D)\,d\theta.
}
\]

Trong mô hình Bernoulli:

\[
P(y_*=1\mid D)=E[\theta\mid D]=\frac{10}{14}\approx0{,}7143.
\]

**Quan trọng:** ở ví dụ **một phép thử Bernoulli**, dự đoán Bayesian bằng cách tích phân đúng bằng kết quả *plug-in* tại **posterior mean**. Không nên tuyên bố mọi dự đoán Bayesian khác dự đoán từ một ước lượng điểm trong mọi trường hợp.

### Dự đoán nhiều quan sát cho thấy khác biệt rõ hơn

Giả sử dự đoán **3 lần làm bài mới** có cùng \(\theta\) chưa biết, độc lập **có điều kiện theo \(\theta\)**. Xác suất cả ba đều thành công theo posterior predictive:

\[
P(y_{*1}=y_{*2}=y_{*3}=1\mid D)
=E[\theta^3\mid D]
=\frac{10\cdot11\cdot12}{14\cdot15\cdot16}
\approx0{,}3929.
\]

Nếu **chỉ** thế một tham số bằng posterior mean, ta được:

\[
\big(E[\theta\mid D]\big)^3
=\left(\frac{10}{14}\right)^3
\approx0{,}3644.
\]

Hai kết quả khác nhau vì **trung bình của \(\theta^3\)** không bằng **lũy thừa bậc ba của trung bình \(\theta\)**. Trong dự đoán nhiều lần, các kết quả có thể phụ thuộc nhau **sau khi tích phân tham số**, dù chúng độc lập có điều kiện theo \(\theta\). Số lượng thành công trong nhiều lần khi đó có **phân phối Beta–Binomial**.

Đây là ví dụ cụ thể cho lợi ích của việc **giữ lại phân phối hậu nghiệm**, thay vì nén tất cả sự chưa chắc chắn thành một con số quá sớm.

## 6. Khoảng credible và khoảng confidence: không diễn giải giống nhau

Một **95% Bayesian credible interval** cho tham số là khoảng \([L,U]\) có:

\[
P(L\le\theta\le U\mid D)=0{,}95.
\]

Với hậu nghiệm Beta(10,4), có thể chọn khoảng **equal-tailed**:

\[
L=F^{-1}_{\operatorname{Beta}(10,4)}(0{,}025),
\qquad
U=F^{-1}_{\operatorname{Beta}(10,4)}(0{,}975).
\]

Diễn giải: **theo mô hình, prior và dữ liệu đã quan sát**, posterior gán 95% xác suất cho việc \(\theta\) nằm trong khoảng đó. Một khoảng credible 95% không khẳng định mô hình xác suất chắc chắn mô tả đúng thế giới.

Trong cách tiếp cận tần suất, **95% confidence interval** là sản phẩm của một thủ tục lấy mẫu có **độ phủ dài hạn 95%** dưới các giả định của thủ tục: nếu lặp thí nghiệm nhiều lần và dựng khoảng theo cùng quy tắc, khoảng 95% các khoảng sẽ bao phủ tham số cố định thật. Sau khi đã tính một khoảng cụ thể, diễn giải tần suất chuẩn **không** phát biểu “tham số cố định có xác suất 95% nằm trong khoảng này”.

| Tiêu chí | Bayesian credible interval | Frequentist confidence interval |
| --- | --- | --- |
| Đối tượng ngẫu nhiên trong diễn giải | Tham số có posterior, có điều kiện theo dữ liệu | Thủ tục sinh khoảng qua các mẫu dữ liệu lặp lại |
| Ý nghĩa mức 95% | 95% khối lượng posterior nằm trong khoảng | Thủ tục có độ phủ 95% về dài hạn theo giả định |
| Có cần prior? | Có, theo mô hình Bayesian | Không nhất thiết |
| Phụ thuộc mô hình và giả định? | Có | Có |
| Có tự bảo đảm dự đoán tương lai nằm trong khoảng? | Không; đó là **khoảng cho tham số** | Không; đó cũng không phải **prediction interval** |

**Đừng nhầm khoảng tham số với khoảng dự đoán:** khoảng dự đoán cho **một quan sát mới** còn tính đến ngẫu nhiên của quá trình sinh dữ liệu, không chỉ sự chưa chắc chắn về \(\theta\). Với biến Bernoulli, kết quả quan sát mới vẫn chỉ là 0 hoặc 1; khoảng cho xác suất \(\theta\) không phải khoảng cho một nhãn 0/1.

## 7. Hai nguồn bất định và hệ quả khi ra quyết định

Trong dự đoán, nên tách:

- **Aleatoric uncertainty:** sự biến thiên ngẫu nhiên của dữ liệu ngay cả khi biết đúng tham số, ví dụ hai học viên có cùng xác suất hoàn tất vẫn có thể cho kết quả khác nhau.
- **Epistemic uncertainty:** sự chưa chắc chắn do thiếu hiểu biết về tham số hoặc mô hình, thường có thể giảm khi dữ liệu phù hợp tăng.

Với một biến dự đoán số \(Y_*\), định luật tổng phương sai:

\[
\operatorname{Var}(Y_*\mid D)
=E_{\theta\mid D}[\operatorname{Var}(Y_*\mid\theta)]
+\operatorname{Var}_{\theta\mid D}\big(E[Y_*\mid\theta]\big).
\]

Vế thứ nhất phản ánh biến thiên dữ liệu dưới tham số cho trước; vế thứ hai phản ánh sự khác biệt của các trung bình dự đoán khi tham số chưa xác định. Phân tách này phụ thuộc vào **mô hình được chọn**, nên không nên mặc định mọi dạng bất định thực tế đều đã được mô hình Bayesian giải thích.

### Ra quyết định bằng tổn thất kỳ vọng

Giả sử mô hình dự đoán xác suất một học viên sẽ cần hỗ trợ bổ sung là \(q\). Hai hành động là **gửi một lời nhắc hỗ trợ** hoặc **không gửi**. Để minh họa, quy đổi:

- Gửi nhắc khi không cần hỗ trợ gây chi phí **1 đơn vị** (*false positive*).
- Không gửi nhắc khi thực sự cần hỗ trợ gây chi phí **4 đơn vị** (*false negative*).
- Bỏ qua các chi phí và lợi ích khác trong ví dụ này.

Tổn thất kỳ vọng:

\[
R(\text{gửi})=1(1-q),\qquad
R(\text{không gửi})=4q.
\]

Gửi nhắc khi:

\[
1-q<4q\quad\Longleftrightarrow\quad q>0{,}2.
\]

Ở đây \(q\) nên là **xác suất dự đoán phù hợp cho trường hợp đang xét**, có thể là posterior predictive trong một mô hình Bayesian. Ngưỡng **0,2** chỉ đúng với **chi phí giả định** ở trên, không phải ngưỡng chung cho giáo dục hay mọi hệ thống. Khi quyết định có hậu quả đáng kể, phải bổ sung các điều kiện về công bằng, quyền riêng tư, hiệu chuẩn dự đoán và quyền kiểm tra của con người.

Bayesian giúp **truyền sự chưa chắc chắn** từ tham số qua dự đoán vào quyết định; nhưng việc chọn hành động đúng vẫn cần **hàm tổn thất, dữ liệu và giới hạn nghiệp vụ** được định nghĩa rõ.

## 8. MAP là ước lượng điểm có dùng prior

**MAP** là một ví dụ cho thấy ranh giới “Bayesian” và “ước lượng điểm” không tuyệt đối:

\[
\hat\theta_{\mathrm{MAP}}
=\underset{\theta}{\arg\max}\ p(\theta\mid D)
=\underset{\theta}{\arg\max}\Big(P(D\mid\theta)p(\theta)\Big).
\]

Lấy log, vì log tăng đơn điệu:

\[
\hat\theta_{\mathrm{MAP}}
=\underset{\theta}{\arg\max}
\left[\log P(D\mid\theta)+\log p(\theta)\right].
\]

Trong khi MLE chỉ tối đa hóa **log-likelihood**, MAP cộng thêm **log-prior**. Vì vậy, prior có thể hạn chế những giá trị tham số quá cực đoan khi dữ liệu ít.

### 8.1. Liên hệ giữa MAP và regularization

Giả sử một mô hình hồi quy dùng vector trọng số \(w\), và đặt prior Gaussian:

\[
w_j\sim\mathcal N(0,\tau^2)
\quad\text{độc lập với các hệ số đang xét}.
\]

Khi đó:

\[
\log p(w)=
-\frac{1}{2\tau^2}\|w\|_2^2+\text{hằng số}.
\]

Do đó, MAP tối ưu:

\[
\hat w_{\mathrm{MAP}}
=\underset{w}{\arg\min}
\left[
-\log P(D\mid w)+\frac{1}{2\tau^2}\|w\|_2^2
\right].
\]

Đây là hình thức **regularization \(L_2\)**: prior Gaussian tương ứng với một thành phần phạt bình phương độ lớn tham số. Với mô hình và quy ước chia tỷ lệ hàm mất mát cụ thể, hệ số phạt thực tế có thể có dạng khác; không nên gán một giá trị regularization từ \(\tau\) mà không xét cách thư viện định nghĩa loss.

Liên hệ này hữu ích trong ML cổ điển: regularized logistic regression hay ridge regression có thể được diễn giải bằng MAP dưới các giả định phân phối phù hợp. Tuy nhiên:

- **Giá trị MAP vẫn chỉ là một điểm**, không tự mang toàn bộ độ bất định của posterior.
- Cách chọn prior, đặc trưng được chuẩn hóa và tham số nào bị phạt (ví dụ intercept) ảnh hưởng đến nghiệm.
- **Posterior mode có thể phụ thuộc phép tham số hóa**; không nên xem MAP là mô tả duy nhất, bất biến của toàn bộ phân phối.
- Các cách regularization cũng có thể được biện minh theo tối ưu hóa/tần suất; sử dụng \(L_2\) không tự biến mọi quy trình học máy thành **phân tích Bayesian đầy đủ**.

### 8.2. Lúc nào MLE và MAP trùng nhau?

Nếu prior là **hằng số trên miền tham số liên quan đến cực đại likelihood**, thì MAP và MLE có thể trùng nhau, khi các cực đại và điều kiện biên được xác định rõ. Nhưng nói “MAP luôn bằng MLE nếu dữ liệu đủ nhiều” là quá mạnh: hai phương pháp thường **tiệm cận** trong những điều kiện chính quy với một prior cố định, chứ không bắt buộc bằng nhau ở một bộ dữ liệu hữu hạn.

## 9. Chọn prior và phân tích độ nhạy

Prior có thể đến từ tri thức chuyên môn, dữ liệu độc lập trước đó, cấu trúc bài toán hoặc mong muốn regularization. Một prior được chọn tùy tiện rồi dùng để khẳng định kết quả “khách quan” là cách làm thiếu minh bạch.

Vẫn với 8 lần thành công trên 10 lần, xét ba prior đều có trung bình \(0,5\):

| Prior | Tính chất minh họa | Posterior | Posterior mean |
| --- | --- | --- | ---: |
| Beta(1,1) | Đều trên \([0,1]\) | Beta(9,3) | \(9/12=0{,}7500\) |
| Beta(2,2) | Tập trung vừa phải quanh 0,5 | Beta(10,4) | \(10/14\approx0{,}7143\) |
| Beta(20,20) | Tập trung mạnh quanh 0,5 | Beta(28,22) | \(28/50=0{,}5600\) |

Cùng một dữ liệu, posterior mean chênh lệch đáng kể. **Đây không phải lỗi của công thức Bayes** mà là hệ quả của giả định prior khác nhau. Với prior mạnh và dữ liệu ít, prior có thể chi phối kết quả; vì vậy cần giải thích lý do chọn prior và báo cáo **phân tích độ nhạy (sensitivity analysis)**.

Để chọn và đánh giá prior một cách có trách nhiệm:

1. **Đặt prior theo ngữ cảnh.** Tỷ lệ hoàn tất của một bài trắc nghiệm dễ có thể khác tỷ lệ hoàn tất của một dự án dài.
2. **Kiểm tra dự đoán từ prior (prior predictive).** Prior có cho phép những mức tỷ lệ và kết quả quan sát hợp lý trước khi cập nhật không?
3. **Thử nhiều prior hợp lý.** Kết luận hoặc quyết định có đổi khi prior đổi trong phạm vi có thể biện minh không?
4. **Tránh dùng dữ liệu hai lần mà không mô hình hóa đúng.** Nếu chính dữ liệu đang kiểm thử đã được dùng để “định hình prior”, các kết luận về mức độ bất định có thể lạc quan.
5. **Dùng mô hình phân cấp khi có nhiều nhóm.** Với nhiều lớp, khóa học hoặc dạng bài tập, có thể học một phân phối chung và cho từng nhóm mức shrinkage phù hợp, thay vì áp cùng một prior cứng tùy tiện.

Bayesian **không bảo đảm** chống quá khớp chỉ vì có prior. Prior quá mạnh có thể tạo bias lớn; likelihood sai hoặc dữ liệu không đại diện vẫn làm posterior dự đoán kém.

## 10. Khi mô hình phức tạp: không phải lúc nào cũng có công thức đóng

Ví dụ Beta–Bernoulli giải được bằng công thức do có tính **liên hợp**. Với mô hình hồi quy nhiều biến, latent variable, cấu trúc phân cấp hoặc mô hình xác suất phi tuyến, tích phân tính posterior và posterior predictive thường rất khó thực hiện chính xác.

| Cách tính | Ý tưởng | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Công thức đóng (conjugate)** | Suy ra posterior bằng đại số | Nhanh, dễ kiểm chứng, thuận tiện dạy học | Chỉ có với một số tổ hợp prior–likelihood |
| **Lấy mẫu MCMC** | Sinh các mẫu gần đúng từ posterior | Có thể biểu diễn hình dạng posterior phức tạp | Tốn thời gian; cần kiểm tra hội tụ, trộn mẫu và kích thước mẫu hiệu quả |
| **Hamiltonian Monte Carlo / NUTS** | Dùng thông tin gradient để lấy mẫu hiệu quả hơn trong nhiều mô hình liên tục | Phù hợp với nhiều mô hình Bayesian hiện đại | Vẫn có chi phí tính toán, yêu cầu mô hình khả vi phù hợp và chẩn đoán |
| **Variational Inference (VI)** | Tối ưu một phân phối xấp xỉ posterior | Có thể mở rộng tốt và nhanh hơn trong nhiều tình huống | Xấp xỉ có thể bỏ sót đuôi hoặc đánh giá thấp độ bất định |
| **Laplace approximation** | Xấp xỉ posterior quanh một mode bằng phân phối Gaussian | Thuận tiện nếu hình dạng gần Gaussian quanh mode | Kém chính xác với posterior lệch, đa đỉnh, biên hoặc đuôi phức tạp |
| **MLE / MAP** | Tìm một nghiệm tối ưu | Dễ tích hợp với nhiều pipeline ML | Không giữ đầy đủ phân phối tham số nếu không bổ sung xấp xỉ độ bất định |

Trong phương pháp lấy mẫu, **có nhiều mẫu không có nghĩa các mẫu đáng tin**. Cần kiểm tra chẩn đoán hội tụ, phân phối hậu nghiệm, sai khác giữa chuỗi và các trường hợp mô hình không khớp dữ liệu. Với VI, cần đánh giá độ nhạy đối với họ phân phối xấp xỉ và tiêu chí kiểm tra hậu nghiệm.

Không nên áp đặt rằng Bayesian luôn tốt hơn hoặc MLE luôn nhanh hơn trong mọi mô hình. Khả năng thực thi phụ thuộc cấu trúc xác suất, kích thước dữ liệu, số tham số, phương pháp tính và yêu cầu ra quyết định.

## 11. Thực hành Python: so sánh MLE, MAP và posterior

Ví dụ sau dùng thư viện `scipy` để tính các phân vị của phân phối Beta. Thực hiện trong một môi trường Python phù hợp:

```bash
python -m pip install scipy
```

Sau đó chạy đoạn mã dưới đây. Mỗi bộ dữ liệu được tính **độc lập**, cùng prior Beta(2,2); không cộng số lần của những nhóm minh họa không liên quan.

```python
from scipy.stats import beta as beta_dist


def summarize(successes, trials, prior_a=2.0, prior_b=2.0):
    if not (0 <= successes <= trials and trials >= 0):
        raise ValueError("Require 0 <= successes <= trials")
    if prior_a <= 0 or prior_b <= 0:
        raise ValueError("Beta prior parameters must be positive")

    a = prior_a + successes
    b = prior_b + trials - successes

    # MLE khong xac dinh neu khong co quan sat.
    mle = successes / trials if trials > 0 else None

    # Mode noi bo cua Beta(a,b) khi a>1 va b>1.
    map_estimate = (a - 1) / (a + b - 2) if a > 1 and b > 1 else None

    posterior_mean = a / (a + b)
    interval = beta_dist.ppf([0.025, 0.975], a, b)

    # Xac suat ca ba phep thu moi cung thanh cong.
    predictive_three = (
        (a * (a + 1) * (a + 2))
        / ((a + b) * (a + b + 1) * (a + b + 2))
    )
    return {
        "posterior": (a, b),
        "mle": mle,
        "map": map_estimate,
        "mean": posterior_mean,
        "ci95": tuple(interval),
        "next_success": posterior_mean,
        "three_successes": predictive_three,
    }


for successes, trials in [(8, 10), (0, 2), (0, 100)]:
    result = summarize(successes, trials)
    print(f"\nDu lieu: {successes}/{trials}")
    print("Posterior Beta:", result["posterior"])
    print("MLE:", result["mle"])
    print("MAP:", result["map"])
    print("Posterior mean:", round(result["mean"], 4))
    print("95% credible interval:", tuple(
        round(x, 4) for x in result["ci95"]
    ))
    print("P(next success | D):", round(result["next_success"], 4))
    print("P(3 next successes | D):", round(result["three_successes"], 4))

example = summarize(8, 10)
print("\nP(theta > 0.7 | D):",
      round(beta_dist.sf(0.7, *example["posterior"]), 4))
```

Những giá trị quan trọng để tự đối chiếu:

| Bộ dữ liệu | Posterior | MLE | MAP | Mean |
| --- | --- | ---: | ---: | ---: |
| 8/10 | Beta(10,4) | 0,8 | 0,75 | 0,7143 |
| 0/2 | Beta(2,4) | 0 | 0,25 | 0,3333 |
| 0/100 | Beta(2,102) | 0 | \(1/102\approx0{,}0098\) | 0,0192 |

Ở hàng 0/100, MAP bằng \((2-1)/(2+102-2)=1/102\). Cần lưu ý **MAP và posterior mean không đồng nhất**, ngay cả khi cả hai được tính từ cùng một posterior.

Các khoảng `ci95` được tính bởi phân vị 2,5% và 97,5% của Beta posterior. Đoạn mã **không phải** công cụ chẩn đoán chất lượng mô hình thực tế: kết quả chỉ có ý nghĩa nếu giả định Bernoulli dùng chung \(\theta\), prior và cách lấy mẫu phù hợp.

### Kiểm tra một nhận định có điều kiện

Trong cùng mô hình, thử thay `prior_a`, `prior_b` từ `(2,2)` sang `(1,1)` và `(20,20)`. Quan sát posterior mean của nhóm 8/10 thay đổi như bảng ở mục 9. Nếu một quyết định nghiệp vụ đổi hoàn toàn chỉ do thay prior trong phạm vi hợp lý, cần công bố **độ nhạy và giới hạn dữ liệu**, không chỉ báo cáo một con số.

## 12. So sánh hệ thống hai cách tiếp cận

| Góc nhìn | Ước lượng điểm kiểu MLE | Bayesian với posterior đầy đủ |
| --- | --- | --- |
| **Đầu ra cốt lõi** | Một giá trị tham số \(\hat\theta\) | Phân phối trên tham số \(p(\theta\mid D)\) |
| **Vai trò của prior** | Không yêu cầu prior trong định nghĩa MLE | Cần prior, công bố và kiểm tra giả định |
| **Khi ít dữ liệu** | Có thể không ổn định hoặc rơi vào giá trị biên | Có thể thu hẹp cực đoan bằng prior, nhưng rất nhạy với prior mạnh |
| **Độ bất định** | Không có trong con số điểm; cần CI/bootstrap hoặc phương pháp khác | Có thể tính từ posterior, nếu mô hình và xấp xỉ đáng tin |
| **Dự đoán** | Thế \(\hat\theta\) vào công thức dự đoán | Tích phân dự đoán trên posterior |
| **Chi phí tính toán** | Thường có nhiều công cụ tối ưu hiệu quả | Có thể nhẹ với conjugacy nhưng nặng khi phải MCMC/VI |
| **Diễn giải khoảng** | Confidence interval dùng độ phủ dài hạn | Credible interval dùng xác suất hậu nghiệm có điều kiện |
| **Khi mô hình sai** | Có thể đưa ra ước lượng hoặc CI không đáng tin | Posterior cũng có thể tự tin sai vì prior/likelihood sai |
| **Tối ưu hành động** | Dùng tham số điểm và hàm tổn thất hoặc bổ sung phân tích bất định | Có thể tích hợp posterior predictive vào expected loss |

**Không nên đồng nhất “ước lượng điểm” với “trường phái frequentist”.** MLE là phương pháp điểm thường gặp trong frequentist inference; MAP và posterior mean là **ước lượng điểm mang tính Bayesian**. Tương tự, frequentist có phương pháp ước lượng khoảng và đo độ bất định; Bayesian có thể dùng MAP mà không triển khai hậu nghiệm đầy đủ trong vận hành.

### Nên chọn cách nào?

- Nếu cần một baseline đơn giản, dữ liệu lớn, yêu cầu tài nguyên hạn chế và sai số dự đoán đã được kiểm soát bằng đánh giá ngoài mẫu, **MLE hoặc các phương pháp điểm thường là điểm bắt đầu phù hợp**.
- Nếu dữ liệu ít, nhiều nhóm có cỡ mẫu nhỏ, cần diễn giải giả định trước quan sát hoặc quyết định phụ thuộc mạnh vào mức độ bất định, **Bayesian có thể mang lại lợi ích rõ ràng**, với điều kiện prior và mô hình được kiểm tra.
- Nếu dùng MAP để regularization, cần nói rõ **đó là điểm ước lượng**; muốn khoảng bất định vẫn phải bổ sung mô hình/xấp xỉ tương ứng.
- Nếu cần dự đoán trong môi trường thay đổi, cả hai hướng đều cần kiểm thử dữ liệu mới, giám sát chất lượng và cập nhật mô hình.

Lựa chọn hợp lý không phải “mô hình nào có công thức sang trọng hơn” mà là mô hình nào **thỏa các yêu cầu về chất lượng dự đoán, rủi ro, tính giải thích, dữ liệu và tài nguyên** của bài toán.

## 13. Đánh giá khả năng khái quát hóa trong dự án ML

Một posterior hẹp hoặc một MLE có giá trị đẹp **không đủ** để kết luận mô hình có khả năng khái quát hóa. Cần kiểm chứng trên dữ liệu mà hệ thống chưa dùng để tạo tham số hoặc chọn cấu hình.

### 13.1. Chia dữ liệu và tránh rò rỉ

Khi dự đoán nguy cơ không hoàn tất bài học:

1. Dùng những đặc trưng **đã có tại thời điểm cần dự đoán**, không dùng điểm số hay kết quả chỉ xuất hiện sau đó.
2. Chia dữ liệu theo **thời gian**, **học viên** hoặc **khóa học** phù hợp với cách triển khai; tránh để nhiều bản ghi rất giống nhau của một học viên làm đánh giá quá lạc quan.
3. Với Bayesian, phải kiểm soát việc dùng tập kiểm thử để chỉnh prior, cấu trúc mô hình hay ngưỡng quyết định. Với MLE, cũng không dùng tập kiểm thử để chọn đặc trưng/siêu tham số rồi vẫn coi là đánh giá độc lập.
4. Giữ tập đánh giá độc lập hoặc quy trình validation có kế hoạch rõ, nhất là khi cần so sánh nhiều mô hình cổ điển.

### 13.2. Đánh giá theo đầu ra và quyết định

| Mục tiêu | Chỉ số/cách kiểm tra hữu ích |
| --- | --- |
| Dự đoán xác suất | **Log loss**, **Brier score**, biểu đồ hiệu chuẩn |
| Dự đoán nhãn | Precision/recall, F1, ma trận nhầm lẫn, với ngưỡng quyết định được xác định rõ |
| Hồi quy giá trị | MAE, RMSE và phân tích sai số theo phân nhóm |
| Dự đoán có khoảng | Độ phủ thực nghiệm và độ rộng khoảng; kiểm tra calibration và sự thay đổi theo nhóm |
| Phân phối dự đoán đầy đủ | Proper scoring rules, posterior predictive checks và đối chiếu quan sát thực |
| Quyết định nghiệp vụ | Chi phí sai lầm, hiệu quả can thiệp, khả năng đảo ngược và tác động theo nhóm |

**Posterior predictive checks:** mô phỏng dữ liệu mới từ mô hình đã khớp rồi so sánh các đặc trưng quan trọng với dữ liệu quan sát. Nếu dữ liệu mô phỏng thiếu nhiều biến động hoặc không thể tạo các kiểu sai lệch có thật, đó là dấu hiệu mô hình chưa mô tả tốt quá trình sinh dữ liệu.

**Kiểm tra độ nhạy và drift:** posterior có thể rất tập trung nhưng lại tập trung quanh tham số **không còn đúng** khi tỷ lệ hoàn tất thay đổi theo tuần, chương trình học hoặc nhóm học viên. Khi dữ liệu dịch chuyển, cần đánh giá và cập nhật cả cấu trúc mô hình, không chỉ tính lại một ước lượng.

### 13.3. Học viên khác nhau chưa chắc có cùng \(\theta\)

Mô hình Beta–Bernoulli một tham số mặc định các quan sát là **có cùng xác suất thành công** sau khi điều kiện hóa theo \(\theta\). Trong môi trường thực tế, khả năng hoàn tất thường phụ thuộc:

- Mức khó của bài và kỹ năng trước đó.
- Thời gian, phương pháp giảng dạy và thay đổi chương trình.
- Nhóm học viên, điều kiện tiếp cận và mức độ tương tác.
- Số lần luyện tập và những lần nhận hỗ trợ.

Khi những khác biệt này có ý nghĩa, thay vì lấy một tỷ lệ chung, có thể dùng **hồi quy logistic**, **mô hình phân cấp**, **mô hình thời gian** hoặc cách mô hình hóa dữ liệu phù hợp. Chỉ số “thành công/không thành công” còn phải được định nghĩa nhất quán; nếu định nghĩa đầu ra sai, dù là MLE hay Bayesian đều đang giải sai bài toán.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều chỉnh đúng |
| --- | --- |
| “Bayesian luôn đưa ra phân phối, còn ước lượng điểm không bao giờ dùng Bayesian.” | MAP, posterior mean và posterior median đều là **ước lượng điểm** từ posterior. |
| “MLE = xác suất thật.” | MLE là giá trị làm likelihood lớn nhất dưới mô hình và dữ liệu, **không phải sự thật được chứng minh**. |
| “MAP luôn tốt hơn MLE vì có prior.” | Prior có thể giúp hoặc làm lệch; cần đánh giá ngoài mẫu và kiểm tra độ nhạy. |
| “Posterior 95% có nghĩa mô hình đúng 95%.” | Credible interval chỉ có diễn giải **theo mô hình và prior đã giả định**. |
| “95% confidence interval có nghĩa 95% khả năng tham số cố định nằm trong khoảng cụ thể.” | Diễn giải tần suất chuẩn dựa trên **độ phủ của thủ tục qua những mẫu lặp lại**. |
| “Posterior mean, MAP và MLE phải bằng nhau.” | Chúng tối ưu hoặc tóm tắt các đại lượng khác nhau; ví dụ 8/10 cho 0,7143; 0,75; 0,8. |
| “Prior Beta(2,2) là bốn lượt học viên thật.” | Prior là **giả định phân phối**, không phải dữ liệu thực tế mới quan sát. |
| “Một prior mạnh luôn giúp khi dữ liệu ít.” | Nếu prior sai, nó có thể đẩy posterior xa thực tế; phải phân tích độ nhạy. |
| “MCMC nhiều mẫu thì chắc chắn đúng.” | Cần kiểm tra chẩn đoán hội tụ, chất lượng xấp xỉ và sự phù hợp của mô hình. |
| “Posterior predictive bằng cách thế posterior mean vào mọi hàm.” | Đúng trong một số trường hợp, nhưng **không đúng tổng quát** khi hàm phi tuyến. |
| “Khoảng tham số bao phủ cả quan sát tương lai.” | **Parameter interval** và **prediction interval** là hai đối tượng khác nhau. |
| “Mô hình Bayesian không bị data leakage hoặc distribution shift.” | Cả hai vấn đề đều có thể làm dự đoán và diễn giải hậu nghiệm sai. |

## 15. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — So sánh ba ước lượng

Một dạng bài có **3 lần hoàn tất trên 5 lần thử**, giả định Bernoulli cùng tham số và prior Beta(2,2). Hãy:

1. Tìm posterior.
2. Tính MLE, MAP và posterior mean.
3. Tính xác suất **hai lần thử tiếp theo đều thành công** theo posterior predictive.
4. Giải thích vì sao xác suất ở câu 3 có thể khác \((E[\theta\mid D])^2\).

### Bài tập 2 — Phân biệt dữ liệu ít và dữ liệu nhiều

Hai nhóm minh họa có:

- Nhóm A: **2/2** lần thành công.
- Nhóm B: **100/100** lần thành công.

Cùng giả định Beta(2,2) và Bernoulli độc lập có điều kiện. Hãy tìm MLE, posterior và posterior mean của từng nhóm. Giải thích vì sao không nên nói “hai nhóm chắc chắn đạt 100%” mặc dù cả hai có MLE bằng 1.

### Bài tập 3 — Khi prior thay đổi

Với dữ liệu **8/10**, hãy so sánh posterior mean khi dùng Beta(1,1) và Beta(20,20). Prior nào ảnh hưởng mạnh hơn? Một kết luận nghiệp vụ có thể không ổn định như thế nào khi dữ liệu ít?

### Bài tập 4 — Thiết kế đánh giá cho mô hình thật

Một nền tảng muốn dự báo xác suất học viên không hoàn thành khóa học trong tháng tới bằng mô hình logistic. Nhóm có hai phương án: **ước lượng điểm MLE có regularization** và **hồi quy Bayesian có prior trên hệ số**. Hãy nêu:

1. Cách chia train/validation/test để giảm rò rỉ dữ liệu.
2. Hai chỉ số dự đoán xác suất.
3. Cách kiểm tra độ bất định hoặc độ tin cậy của dự đoán với từng phương án.
4. Những dữ liệu hoặc giả định nào có thể làm kết quả không khái quát được.

### Gợi ý tự đối chiếu

**Bài 1:** Với \(s=3,n=5,\alpha=\beta=2\), posterior là Beta(5,4). MLE \(=3/5=0{,}6\); MAP \(=(5-1)/(5+4-2)=4/7\approx0{,}5714\); posterior mean \(=5/9\approx0{,}5556\). Xác suất hai lần tiếp theo đều thành công:

\[
E[\theta^2\mid D]
=\frac{5\cdot6}{9\cdot10}
=\frac13\approx0{,}3333.
\]

Trong khi \((E[\theta\mid D])^2=(5/9)^2=25/81\approx0{,}3086\). Khác biệt đến từ việc tích phân trên phân phối hậu nghiệm.

**Bài 2:** Cả hai có MLE \(=1\). Nhóm A có Beta(4,2), mean \(=4/6\approx0{,}6667\); nhóm B có Beta(102,2), mean \(=102/104\approx0{,}9808\). Posterior của nhóm B tập trung sát 1 hơn do có nhiều quan sát hơn, nhưng vẫn không chứng minh xác suất thật **bằng chính xác 1**.

**Bài 3:** Beta(1,1) cập nhật thành Beta(9,3), mean \(=9/12=0{,}75\); Beta(20,20) thành Beta(28,22), mean \(=28/50=0{,}56\). Prior Beta(20,20) tập trung mạnh quanh 0,5 nên **ảnh hưởng lớn hơn** trong ví dụ này. Nếu quyết định có ngưỡng dựa trên xác suất, hai giả định có thể dẫn đến lựa chọn khác nhau.

**Bài 4:** Có thể chia theo thời điểm và theo học viên để giảm trùng dữ liệu, tuyệt đối không dùng đặc trưng từ sau mốc dự đoán. Chỉ số phù hợp gồm **log loss** và **Brier score**. Phương án điểm có thể dùng bootstrap hoặc khoảng tin cậy phù hợp và kiểm tra hiệu chuẩn; phương án Bayesian có thể xem posterior hệ số, posterior predictive và credible interval, đồng thời kiểm tra prior, độ hội tụ/xấp xỉ và calibration. Cần phân tích sự thay đổi của khóa học, độ khó, nhóm học viên, rủi ro thiên lệch lấy mẫu và phân phối theo thời gian.

## 16. Ghi nhớ

Để chọn đúng cách ước lượng và ra quyết định, hãy ghi nhớ sáu câu hỏi:

1. **Tham số và mô hình sinh dữ liệu là gì?** Có giả định độc lập, phân phối hoặc cấu trúc nào cần kiểm chứng?
2. **Đang cần một con số hay cần cả độ bất định?** MLE cho một điểm; Bayesian có posterior, nhưng cũng có thể tóm tắt bằng MAP hoặc mean.
3. **Prior có cơ sở không?** Có thể giải thích và thử độ nhạy với những prior hợp lý khác không?
4. **Đang dự đoán điều gì?** Một tham số, một quan sát mới hay nhiều quan sát mới? Khi nào phải tích phân theo posterior?
5. **Cần ra quyết định theo mất mát nào?** Xác suất dự đoán chỉ là đầu vào cho quyết định, không thay thế hàm chi phí hoặc ràng buộc nghiệp vụ.
6. **Kết quả có khái quát hóa không?** Có kiểm tra dữ liệu mới, hiệu chuẩn, phân tích sai số và thay đổi theo thời gian không?

**Ước lượng điểm** nén thông tin về tham số thành một giá trị phục vụ tính toán và dự đoán. **Bayesian** kết hợp prior với likelihood để tạo **phân phối hậu nghiệm**, từ đó có thể đưa ra ước lượng điểm, khoảng bất định và dự đoán tính đến tham số chưa biết. Không phương pháp nào tự thay thế việc mô hình hóa đúng, đánh giá độc lập và kiểm tra hệ quả quyết định trong hệ thống AI thực tế.
