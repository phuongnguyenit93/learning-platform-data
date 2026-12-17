# Kết nối Bayesian decision analysis với tổn thất và giá trị kỳ vọng

Trong **Data Analytics**, việc tính được một hậu nghiệm (*posterior*) không tự trả lời câu hỏi **“Có nên triển khai tính năng mới không?”**. Một phương án có thể có **xác suất tạo lợi ích lớn hơn 50%** nhưng vẫn có **giá trị kỳ vọng âm** nếu tổn thất trong kịch bản xấu quá lớn. Ngược lại, một phương án có xác suất thất bại đáng kể nhưng giá trị kỳ vọng dương có thể được lựa chọn nếu tổ chức chấp nhận rủi ro. **Bayesian decision analysis** nối ba thứ thường bị trình bày riêng lẻ: **bất định của trạng thái thực tế**, **hệ quả của từng hành động** và **hàm lợi ích/tổn thất cho quyết định**.

Ví dụ, sau một thí nghiệm, tỷ lệ chuyển đổi của tính năng mới có hậu nghiệm trung bình khoảng **13,33%**, so với mức đối chứng tham chiếu **10%**. Nếu mỗi chuyển đổi thêm đem lại **50.000 VND**, chi phí triển khai **1.000 VND/người** và dự kiến áp dụng cho **10.000 người**, lợi ích ròng kỳ vọng khoảng **+6,67 triệu VND**. Nhưng điểm hòa vốn lại ở **tỷ lệ chuyển đổi 12%**, và hậu nghiệm vẫn cho xác suất không nhỏ rằng tỷ lệ thực nằm dưới mức này. Quyết định cần nhìn **cả giá trị kỳ vọng lẫn rủi ro và chi phí học thêm thông tin**.

Bài thuộc chương **Suy luận Bayes nâng cao** này hướng dẫn biến phân phối hậu nghiệm thành **quy tắc quyết định tối ưu theo một hàm tổn thất được định nghĩa trước**, tính **expected value of perfect information (EVPI)** và **expected value of sample information (EVSI)**, kiểm tra độ nhạy của tiên nghiệm, và diễn giải cho người ra quyết định. Các ví dụ tự chứa bằng **Python, NumPy, pandas và SciPy**; chúng phục vụ học tập, không phải một lời khuyên triển khai sản phẩm có thật.

> **Giả định chung:** tất cả số người dùng, xác suất, mức biên lợi nhuận, chi phí và chất lượng tín hiệu đều **giả định**. Ví dụ Beta–Binomial và ví dụ hai trạng thái dùng để tính EVSI là **hai tình huống riêng biệt**, không cộng chung kết quả. Mọi đơn vị tiền trong phép tính giá trị kỳ vọng được ghi rõ là **VND** hoặc **triệu VND**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tham số chưa biết \(\theta\)**, **hậu nghiệm \(p(\theta\mid D)\)**, **hành động \(a\)** và **hàm tổn thất \(L(a,\theta)\)**.
2. Tính **tổn thất hậu nghiệm kỳ vọng** và chọn hành động có tổn thất kỳ vọng thấp nhất; phân biệt với việc chỉ chọn hành động có **xác suất thắng** lớn nhất.
3. Dùng cập nhật **Beta–Binomial** cho tỷ lệ chuyển đổi và chuyển phân phối hậu nghiệm thành phân phối **lợi ích ròng**.
4. Phân biệt **credible interval của tham số/tác động** với **posterior predictive distribution của kết quả khi triển khai**.
5. Tính **regret**, **EVPI** và **EVSI**, xác định **giá trị tối đa đáng trả để có thêm thông tin**.
6. Kiểm tra độ nhạy đối với **prior**, cơ cấu chi phí/lợi ích, chất lượng tín hiệu và sự phụ thuộc của dữ liệu.
7. Trình bày một khuyến nghị dạng **hành động → cơ sở kỳ vọng → rủi ro → giá trị học thêm → giả định**, không biến kết quả mô hình thành sự chắc chắn.

## 2. Từ hậu nghiệm sang một bài toán quyết định

Trong suy luận Bayes, sau khi quan sát dữ liệu \(D\), bất định về tham số hoặc trạng thái \(\theta\) được biểu diễn bằng:

\[
p(\theta\mid D)
\propto p(D\mid\theta)\,p(\theta).
\]

Để ra quyết định, cần bổ sung:

- **Tập hành động \(\mathcal A\):** ví dụ `giữ hiện trạng`, `triển khai`, hoặc `thu thập thêm dữ liệu rồi quyết định`.
- **Trạng thái chưa biết \(\theta\):** tỷ lệ chuyển đổi thật, nhu cầu tương lai, hiệu quả chi phí hoặc trạng thái thị trường.
- **Hàm lợi ích \(U(a,\theta)\):** số tiền ròng hoặc thước đo giá trị tổ chức nhận nếu chọn hành động \(a\) khi trạng thái thật là \(\theta\).
- **Hàm tổn thất \(L(a,\theta)\):** chi phí hoặc thiệt hại cần tối thiểu hóa. Có thể lấy \(L=-U\) nếu tối ưu theo giá trị tiền và chấp nhận tổn thất âm khi có lãi.
- **Quy tắc đánh giá rủi ro:** trung lập với rủi ro, hàm utility phi tuyến, hoặc ràng buộc xác suất lỗ.

Hành động Bayes tối ưu theo **tổn thất hậu nghiệm kỳ vọng** là:

\[
\boxed{
a^\ast
=\arg\min_{a\in\mathcal A}
\mathbb E_{\theta\mid D}[L(a,\theta)]
}.
\]

Tương đương, nếu \(L=-U\):

\[
\boxed{
a^\ast
=\arg\max_{a\in\mathcal A}
\mathbb E_{\theta\mid D}[U(a,\theta)]
}.
\]

**Điểm mấu chốt:** không chọn hành động chỉ bằng \(E[\theta\mid D]\) nếu lợi ích **phi tuyến** theo \(\theta\). Khi \(U(a,\theta)\) tuyến tính theo \(\theta\), kỳ vọng hậu nghiệm có thể đủ để so hành động trung lập rủi ro. Với ngưỡng, giới hạn ngân sách, phạt tổn thất lớn hoặc các phương án phức tạp, phải lấy kỳ vọng của **toàn bộ hàm lợi ích**, không thay tham số ngẫu nhiên bằng trung bình một cách máy móc.

### 2.1. Xác suất “tốt hơn” khác giá trị kỳ vọng

Hai câu hỏi không đồng nghĩa:

\[
P(U(\text{triển khai},\theta)>U(\text{giữ},\theta)\mid D)
\]

và:

\[
\mathbb E[U(\text{triển khai},\theta)
-U(\text{giữ},\theta)\mid D].
\]

Biểu thức đầu đo **xác suất phương án triển khai tốt hơn**; biểu thức sau đo **độ lớn lợi ích trung bình có xét cả trường hợp tốt và xấu**. Nếu chi phí thiệt hại lớn hoặc có khả năng thiệt hại đuôi dài, hai chỉ báo có thể dẫn đến lựa chọn khác nhau.

## 3. Tình huống chính: hậu nghiệm tỷ lệ chuyển đổi của một tính năng

Giả sử nhóm sản phẩm dự kiến triển khai một thay đổi cho **10.000 người dùng đủ điều kiện** trong một kỳ tương lai. Trước đó nhóm đã kiểm tra trên **100 người dùng độc lập**, với **14 người chuyển đổi**, 86 người không chuyển đổi.

Trong mô hình minh họa:

1. Mỗi người dùng chỉ có **một kết quả nhị phân** chuyển đổi hoặc không trong cửa sổ đã chốt.
2. Cùng một xác suất \(p\) được áp dụng cho mỗi người dùng đủ điều kiện; trong kiểm tra có điều kiện theo \(p\), các quan sát Bernoulli độc lập.
3. Quy trình ghi nhận và đối tượng thử nghiệm phù hợp với nhóm dự kiến triển khai; không có mất dữ liệu hoặc lệch chọn mẫu chưa xử lý.
4. Tỷ lệ chuyển đổi khi giữ hiện trạng **\(p_0=10\%\)** được coi là **hằng số đã biết** để tập trung vào bất định của tính năng mới. Đây là giả định mạnh; phần 15 sẽ giải thích cách xử lý khi \(p_0\) cũng chưa biết.

Để có phân phối tiên nghiệm (*prior*) cho \(p\), giả sử:

\[
p\sim\operatorname{Beta}(\alpha_0=2,\beta_0=18).
\]

Trung bình prior:

\[
E[p]=\frac{2}{2+18}=\boxed{10\%}.
\]

Prior này thể hiện một niềm tin ban đầu có độ tập trung nhất định quanh 10%, **không phải 20 quan sát thực trong thử nghiệm**. Thông số \(\alpha+\beta=20\) đôi khi được gọi là mức tập trung hoặc có cách diễn giải liên quan đến cỡ mẫu tiên nghiệm hiệu dụng trong mô hình Beta–Binomial, nhưng cách diễn giải phụ thuộc quy ước và **không thay thế việc tài liệu hóa căn cứ chọn prior**.

### 3.1. Cập nhật Beta–Binomial

Với dữ liệu \(x=14\) chuyển đổi trong \(n=100\) người, likelihood:

\[
x\mid p\sim\operatorname{Binomial}(100,p).
\]

Nhờ tính liên hợp:

\[
p\mid D
\sim\operatorname{Beta}(\alpha_0+x,\beta_0+n-x)
=\boxed{\operatorname{Beta}(16,104)}.
\]

Trung bình hậu nghiệm:

\[
E[p\mid D]
=\frac{16}{16+104}
=\frac{16}{120}
=\boxed{13{,}33\%}.
\]

Tỷ lệ quan sát thô của thử nghiệm là **14/100 = 14%**, còn **13,33%** là trung bình hậu nghiệm sau khi kết hợp likelihood với prior 10%. Hai số không phải lỗi tính toán; một số bị điều chỉnh về prior vì mẫu nhỏ và mức độ tập trung tiên nghiệm.

### 3.2. Hậu nghiệm không phải một kết quả chắc chắn

Phân phối Beta(16,104) vẫn trải một khoảng xác suất trên các giá trị của \(p\). Ta có thể hỏi:

- \(P(p>0{,}10\mid D)\): xác suất hậu nghiệm tính năng có tỷ lệ chuyển đổi cao hơn hiện trạng.
- \(P(p>0{,}12\mid D)\): xác suất hậu nghiệm tỷ lệ đủ vượt **ngưỡng hòa vốn** sẽ xây dựng ở phần 4.
- Khoảng **credible 95%** cho \(p\), tính bằng các phân vị 2,5% và 97,5% của Beta(16,104).

Một **credible interval** diễn đạt xác suất dưới mô hình hậu nghiệm và prior đã nêu; không đồng nghĩa với **frequentist confidence interval** có diễn giải độ bao phủ dài hạn. Cả hai vẫn phụ thuộc chất lượng dữ liệu và giả định, không phải cơ chế bảo đảm tính đại diện.

## 4. Chuyển xác suất chuyển đổi thành lợi ích ròng

Giả định kinh tế của **tình huống chính**:

| Đại lượng | Ký hiệu | Giá trị giả định |
| --- | --- | ---: |
| Người dùng được triển khai | \(N\) | **10.000 người** |
| Tỷ lệ hiện trạng đã biết theo giả định | \(p_0\) | **10%** |
| Đóng góp biên mỗi chuyển đổi tăng thêm | \(m\) | **50.000 VND** |
| Chi phí triển khai trên mỗi người dùng | \(c\) | **1.000 VND/người** |
| Tỷ lệ mới chưa biết | \(p\) | Hậu nghiệm **Beta(16,104)** |

Nếu giữ hiện trạng, **đặt lợi ích gia tăng bằng 0** làm mốc so sánh. Nếu triển khai, lợi ích ròng **kỳ vọng có điều kiện theo \(p\)** là:

\[
G(p)
=Nm(p-p_0)-Nc.
\]

Thay số:

\[
G(p)
=10.000\times50.000(p-0{,}10)
-10.000\times1.000.
\]

Rút gọn:

\[
\boxed{
G(p)=500.000.000\,(p-0{,}12)\ \text{VND}.
}
\]

**Ngưỡng hòa vốn** thỏa \(G(p)=0\):

\[
p_{\mathrm{BE}}
=p_0+\frac{c}{m}
=0{,}10+\frac{1.000}{50.000}
=\boxed{12\%}.
\]

Giải thích: chỉ vượt 10% chưa chắc có lãi, vì chi phí triển khai tiêu tốn khoản tương đương **2 điểm phần trăm chuyển đổi** trong mô hình này.

### 4.1. Hậu nghiệm kỳ vọng của lợi ích ròng

Vì \(G(p)\) **tuyến tính** theo \(p\):

\[
\mathbb E[G(p)\mid D]
=Nm\left(E[p\mid D]-p_{\mathrm{BE}}\right).
\]

Thay trung bình hậu nghiệm:

\[
=500.000.000
\left(\frac{16}{120}-0{,}12\right)
\approx\boxed{+6.666.667\ \text{VND}}.
\]

Tức **khoảng +6,67 triệu VND** lợi ích ròng kỳ vọng trên 10.000 người dùng, **nếu các giả định về tỷ lệ hiện trạng, chi phí, biên lợi nhuận và khả năng tổng quát hóa đều phù hợp**.

Kiểm tra từ số chuyển đổi kỳ vọng:

\[
10.000\times\left(\frac{16}{120}-0{,}10\right)
\approx333{,}33\text{ chuyển đổi tăng thêm kỳ vọng}.
\]

\[
333{,}33\times50.000-10.000.000
\approx\boxed{+6{,}67\text{ triệu VND}}.
\]

Số **333,33** là **kỳ vọng**, không phải số đếm nguyên sẽ xuất hiện chính xác trong một lần triển khai.

### 4.2. Quyết định nếu trung lập rủi ro

Với hai hành động `giữ` và `triển khai`, lấy lợi ích gia tăng:

| Hành động | Giá trị hậu nghiệm kỳ vọng so với giữ | Quy tắc |
| --- | ---: | --- |
| **Giữ hiện trạng** | **0 VND** | Mốc tham chiếu |
| **Triển khai** | **+6,67 triệu VND** | Chọn nếu giá trị kỳ vọng vượt 0 và không có ràng buộc khác |

Theo **hàm lợi ích bằng tiền tuyến tính và không có ràng buộc rủi ro**, hành động Bayes tối ưu là **triển khai**. Điều này **không đồng nghĩa** “triển khai chắc chắn có lãi”: trong các giá trị hậu nghiệm có \(p<12\%\), lợi ích ròng theo mô hình là **âm**.

Nếu doanh nghiệp yêu cầu **xác suất lỗ dưới một mức tối đa**, cần tính và kiểm tra ràng buộc đó riêng. Không nên âm thầm giả định mọi tổ chức đều trung lập rủi ro.

## 5. Viết bài toán dưới dạng tổn thất và regret

### 5.1. Tổn thất bằng âm lợi ích

Đặt \(L(a,p)=-U(a,p)\) với lợi ích gia tăng \(U(\mathrm{giữ},p)=0\), \(U(\mathrm{triển\ khai},p)=G(p)\). Khi đó:

\[
L(\mathrm{giữ},p)=0,
\qquad
L(\mathrm{triển\ khai},p)=-G(p).
\]

Tổn thất có thể **âm** khi hành động sinh lãi; điều này hợp lệ nếu ta dùng **âm lợi ích** làm tiêu chí tối thiểu hóa. Với posterior ở phần 3:

\[
E[L(\mathrm{giữ},p)\mid D]=0,
\]

\[
E[L(\mathrm{triển\ khai},p)\mid D]
\approx-6{,}67\text{ triệu VND}.
\]

Giá trị nhỏ hơn là **−6,67 triệu**, nên quy tắc \(\arg\min E[L]\) cũng chọn **triển khai**.

### 5.2. Regret: thiệt hại so với quyết định tốt nhất nếu biết trạng thái thật

Nếu chỉ có hai hành động, **regret** (*chi phí cơ hội so với hành động tốt nhất cho từng trạng thái*) có thể định nghĩa:

\[
R(a,p)=\max_{a'} U(a',p)-U(a,p).
\]

Với `giữ` và `triển khai`, ta có:

\[
\boxed{
R(\mathrm{giữ},p)=\max(0,G(p)),
}
\]

\[
\boxed{
R(\mathrm{triển\ khai},p)=\max(0,-G(p)).
}
\]

Regret không âm: nếu triển khai trong trạng thái lỗ, ta hối tiếc bằng **mức lỗ có thể tránh**; nếu giữ trong trạng thái lãi, ta hối tiếc bằng **lợi ích đã bỏ lỡ**.

Với hai hành động trong ví dụ này:

\[
E[R(\mathrm{triển\ khai},p)\mid D]
-E[R(\mathrm{giữ},p)\mid D]
=-\mathbb E[G(p)\mid D].
\]

Vì vậy **tối thiểu regret hậu nghiệm kỳ vọng** và **tối đa lợi ích hậu nghiệm kỳ vọng** cho cùng lựa chọn khi tập hành động và điểm tham chiếu được định nghĩa nhất quán. Nhưng **mức regret** rất hữu ích khi hỏi một thông tin mới đáng giá bao nhiêu.

### 5.3. Xác suất có lãi không tự quyết định hành động

Trong mô hình này:

\[
P(G(p)>0\mid D)
=P(p>0{,}12\mid D).
\]

Đây là một con số về **tần suất các trạng thái có lợi trong hậu nghiệm**, còn:

\[
E[G(p)\mid D]
\]

đã **cân cả độ lớn lãi và lỗ**. Hai lựa chọn sẽ trùng nhau khi các giả định đặc biệt làm phân phối kết quả cân bằng theo kích thước, nhưng **không phải quy tắc chung**. Một phương án có 70% khả năng lãi 1 triệu và 30% khả năng lỗ 10 triệu có:

\[
E[G]=0{,}7(1)+0{,}3(-10)
=\boxed{-2{,}3\text{ triệu VND}},
\]

nên **không chọn** theo giá trị kỳ vọng trung lập rủi ro, dù xác suất lãi là **70%**.

## 6. Credible interval khác posterior predictive distribution

Hậu nghiệm \(p\mid D\) mô tả **bất định về tỷ lệ chuyển đổi chưa biết**. Nếu sau đó triển khai cho \(N=10.000\) người dùng mới, số chuyển đổi thực tế \(Y_{\mathrm{future}}\) còn dao động **ngay cả khi biết chính xác \(p\)**:

\[
Y_{\mathrm{future}}\mid p,D
\sim\operatorname{Binomial}(N,p).
\]

Kết hợp bất định tham số với dao động tương lai:

\[
P(Y_{\mathrm{future}}\mid D)
=\int P(Y_{\mathrm{future}}\mid p)
p(p\mid D)\,dp.
\]

Với posterior Beta(16,104), phân phối dự đoán là **Beta–Binomial**:

\[
\boxed{
Y_{\mathrm{future}}\mid D
\sim\operatorname{BetaBinomial}(10.000,16,104).
}
\]

Kỳ vọng:

\[
E[Y_{\mathrm{future}}\mid D]
=N\frac{16}{120}
\approx\boxed{1.333{,}33}.
\]

Phương sai dự đoán có dạng:

\[
\operatorname{Var}(Y_{\mathrm{future}}\mid D)
=N\mu(1-\mu)\frac{N+\alpha+\beta}{\alpha+\beta+1},
\qquad
\mu=\frac{\alpha}{\alpha+\beta}.
\]

Hệ số \((N+\alpha+\beta)/(\alpha+\beta+1)\) phản ánh bất định chung của \(p\) trên cả nhóm triển khai; **không được mô phỏng mỗi người với một \(p_i\) mới rút độc lập từ posterior** nếu mô hình giả định họ cùng chia sẻ một tỷ lệ \(p\).

### 6.1. Chọn khoảng đúng câu hỏi

| Câu hỏi | Khoảng cần xem | Không nên diễn giải thành |
| --- | --- | --- |
| “Tỷ lệ thật \(p\) có thể ở vùng nào theo posterior?” | **Credible interval** của \(p\) | Số người sẽ chuyển đổi chắc chắn trong kỳ tới |
| “Tỷ lệ tạo lãi theo tham số là bao nhiêu?” | \(P(p>12\%\mid D)\) | Xác suất lợi nhuận thực tế kỳ sau chắc chắn dương |
| “Trong 10.000 người tới, số chuyển đổi có thể dao động ra sao?” | **Posterior predictive interval** của \(Y_{\mathrm{future}}\) | Khoảng của tham số \(p\) |
| “Lợi ích ròng sẽ dao động ra sao?” | Phân phối predictive của **giá trị ròng thực tế**, có đủ mô hình baseline/chi phí | Chỉ biến đổi trung bình hậu nghiệm là đủ |

Trong ví dụ, \(p_0=10\%\) được giữ cố định và 1.000 chuyển đổi là **kỳ vọng của phương án hiện trạng** trên 10.000 người, không phải số đếm thực tế chắc chắn. Nếu muốn dự báo **chênh lệch số chuyển đổi thực tế giữa hai nhóm tương lai**, phải mô hình hóa dao động của **cả hai nhóm**, kể cả hiện trạng.

## 7. Độ nhạy của prior và hàm giá trị

Khi số người trong thử nghiệm không nhiều, lựa chọn prior có thể ảnh hưởng rõ đến quyết định. Giữ **đúng dữ liệu 14/100** và cùng mô hình chi phí ở phần 4, thử ba prior có trung bình ban đầu khác nhau hoặc độ tập trung khác nhau:

| Prior của \(p\) | Mean prior | Posterior sau 14/100 | Mean posterior | Lợi ích ròng kỳ vọng / 10.000 người |
| --- | ---: | --- | ---: | ---: |
| **Beta(1,1)** | 50% | Beta(15,87) | **14,71%** | **+13,53 triệu VND** |
| **Beta(2,18)** — tình huống chính | 10% | Beta(16,104) | **13,33%** | **+6,67 triệu VND** |
| **Beta(20,180)** — prior mạnh gần 10% | 10% | Beta(34,266) | **11,33%** | **−3,33 triệu VND** |

Ba kết quả cho thấy **cùng likelihood nhưng posterior và quyết định có thể khác**. Prior Beta(1,1) là đồng đều trên tỷ lệ 0–1, **không phải “không mang thông tin trong mọi nghĩa”**; trong bối cảnh tỷ lệ nền dự kiến khoảng 10%, nó có mean prior 50% nên thay đổi khá nhiều niềm tin ban đầu. Beta(20,180) có độ tập trung lớn hơn và giữ posterior gần 10% hơn.

Tuy nhiên, **prior sensitivity không cho phép chọn prior sau khi nhìn kết quả chỉ để có quyết định mong muốn**. Phải xác định căn cứ prior, dữ liệu lịch sử, độ tương đồng của quần thể và kiểm tra predictive phù hợp. Nếu nhiều prior hợp lý dẫn tới hành động khác nhau, nên báo **độ nhạy quyết định** thay vì che sự không chắc chắn.

### 7.1. Độ nhạy kinh tế cũng quan trọng

Ngưỡng hòa vốn:

\[
p_{\mathrm{BE}}=p_0+\frac{c}{m}
\]

thay đổi khi biên lợi nhuận \(m\), chi phí trên người dùng \(c\), hoặc tỷ lệ hiện trạng \(p_0\) thay đổi. Chẳng hạn vẫn \(p_0=10\%\), \(m=50.000\) VND nhưng chi phí triển khai tăng từ **1.000** lên **2.000 VND/người**, ngưỡng hòa vốn trở thành:

\[
10\%+\frac{2.000}{50.000}
=\boxed{14\%}.
\]

Hậu nghiệm trung bình **13,33%** của tình huống chính khi đó **dưới ngưỡng**, nên lợi ích ròng kỳ vọng trở thành **âm**. Việc cập nhật chi phí không thay đổi posterior của \(p\), nhưng có thể **đảo quyết định tối ưu**.

## 8. Giá trị của thông tin hoàn hảo — EVPI

Sau khi đã có posterior, ta có thể hỏi: **“Nếu có một nguồn thần kỳ tiết lộ chính xác trạng thái thật trước khi quyết định, giá trị kỳ vọng tối đa của thông tin đó là bao nhiêu?”**

Đặt \(V(a,\theta)\) là lợi ích khi chọn \(a\) ở trạng thái \(\theta\). Với thông tin hiện có \(D\):

\[
V_{\mathrm{now}}
=\max_a E[V(a,\theta)\mid D].
\]

Nếu biết \(\theta\) trước khi hành động, ta chọn hành động tốt nhất **cho từng trạng thái**:

\[
V_{\mathrm{perfect}}
=E_{\theta\mid D}[\max_a V(a,\theta)].
\]

Định nghĩa:

\[
\boxed{
\mathrm{EVPI}
=V_{\mathrm{perfect}}-V_{\mathrm{now}}
\ge0.
}
\]

**Thứ tự max và kỳ vọng là quan trọng:** \(\mathbb E[\max_a V]\) thường **lớn hơn hoặc bằng** \(\max_a\mathbb E[V]\). EVPI đo **giá trị gia tăng kỳ vọng của khả năng chọn đúng hành động theo từng trạng thái**, không phải giá trị hậu nghiệm tốt nhất trừ trung bình posterior.

### 8.1. EVPI trong ví dụ Beta–Binomial

Với `giữ` được 0 và `triển khai` nhận \(G(p)\):

\[
V_{\mathrm{perfect}}
=E[\max(0,G(p))\mid D].
\]

\[
\mathrm{EVPI}
=E[\max(0,G(p))\mid D]
-\max(0,E[G(p)\mid D]).
\]

Vì quy tắc hiện tại chọn **triển khai**, EVPI ở đây cũng bằng **regret kỳ vọng của việc triển khai** nếu sau này biết chính xác \(p\):

\[
\boxed{
\mathrm{EVPI}
=E[\max(0,-G(p))\mid D].
}
\]

Các tích phân có thể tính bằng phân phối Beta hoặc mô phỏng posterior; mã ở phần 13 sẽ thực hiện trực tiếp bằng **hàm CDF**. EVPI là **trần trên về giá trị kỳ vọng đáng chi cho thông tin hoàn hảo** theo cùng tập hành động và mô hình đã định. Thực tế không có nguồn dữ liệu nào biết hoàn hảo trạng thái tương lai; một phép thử thêm thường cung cấp thông tin **không hoàn hảo**, nên giá trị của nó không thể tùy tiện coi bằng EVPI.

### 8.2. EVPI là thước đo cơ hội học thêm, không phải chi phí sai lầm duy nhất

EVPI có thể cao nếu:

- Hậu nghiệm còn trải rộng qua **các vùng quyết định khác nhau**.
- Thiệt hại khi chọn sai **rất lớn**.
- Có nhiều hành động tạo giá trị khác nhau theo trạng thái.

EVPI có thể gần 0 nếu gần như mọi giá trị hậu nghiệm đều dẫn đến **cùng một hành động tốt nhất**. Nhưng EVPI nhỏ không chứng minh mô hình đúng; nó chỉ nói trong **mô hình và tập hành động đang xét**, việc biết thêm trạng thái có ít khả năng đổi quyết định có giá trị.

## 9. Ví dụ riêng về EVPI: hai trạng thái kinh doanh

Để tính EVPI và EVSI **bằng tay**, xét một tình huống giả định **độc lập** với hậu nghiệm Beta ở trên. Doanh nghiệp chưa biết thị trường tương lai thuộc một trong hai trạng thái:

- **H — nhu cầu cao**, xác suất hiện tại **60%**.
- **L — nhu cầu thấp**, xác suất hiện tại **40%**.

Có hai hành động: `giữ hiện trạng` hoặc `triển khai`. **Mọi giá trị trong bảng dưới là triệu VND lợi ích ròng so với giữ hiện trạng**:

| Hành động | Trạng thái H (60%) | Trạng thái L (40%) |
| --- | ---: | ---: |
| **Giữ** | 0 | 0 |
| **Triển khai** | **+12** | **−8** |

Không biết trạng thái trước quyết định, lợi ích kỳ vọng:

\[
E[V(\mathrm{giữ})]=0.
\]

\[
E[V(\mathrm{triển\ khai})]
=0{,}60(12)+0{,}40(-8)
=7{,}2-3{,}2
=\boxed{+4{,}0\text{ triệu VND}}.
\]

**Quyết định khi chưa có thông tin mới:** triển khai, vì +4 triệu lớn hơn 0.

Nếu biết hoàn hảo trạng thái trước hành động:

- Khi **H**, triển khai nhận **+12**.
- Khi **L**, giữ nhận **0**, tránh lỗ −8.

Giá trị hoàn hảo:

\[
V_{\mathrm{perfect}}
=0{,}60(12)+0{,}40(0)
=\boxed{7{,}2\text{ triệu VND}}.
\]

Do đó:

\[
\boxed{\mathrm{EVPI}=7{,}2-4{,}0=3{,}2\text{ triệu VND}}.
\]

**Ý nghĩa:** với các xác suất, lợi ích và hai hành động này, không nên trả quá **3,2 triệu VND** chỉ để học **hoàn hảo** trạng thái trước khi hành động, nếu tiêu chí duy nhất là giá trị tiền kỳ vọng và không có lợi ích khác.

### 9.1. Kiểm tra EVPI bằng regret

Nếu không có thông tin, ta chọn `triển khai`. Trong **H** đó là quyết định tốt nhất, regret bằng 0. Trong **L**, tốt nhất là giữ 0 nhưng đã triển khai bị −8, nên regret bằng 8:

\[
E[R(\mathrm{triển\ khai})]
=0{,}60(0)+0{,}40(8)
=\boxed{3{,}2\text{ triệu VND}}.
\]

Nó bằng EVPI vì thông tin hoàn hảo loại bỏ toàn bộ regret của việc chọn hành động khi trạng thái chưa được biết, **trong ví dụ chỉ có hai trạng thái và hai hành động này**.

## 10. Giá trị của thông tin mẫu — EVSI

Không có “nguồn thần kỳ”, nhưng có thể thực hiện một **nghiên cứu thí điểm** trả về tín hiệu \(S\in\{+,-\}\) về trạng thái nhu cầu. Tín hiệu này **không hoàn hảo**.

Giả sử chất lượng tín hiệu được mô tả:

| Trạng thái thật | \(P(S=+\mid\theta)\) | \(P(S=-\mid\theta)\) |
| --- | ---: | ---: |
| **H — nhu cầu cao** | **0,80** | 0,20 |
| **L — nhu cầu thấp** | **0,25** | **0,75** |

Các xác suất này là **đầu vào giả định về thiết kế thí điểm**, không phải số đo từ thí nghiệm Beta ở phần 3. Mỗi hàng cộng thành 1.

### 10.1. Tính xác suất nhận từng tín hiệu

Theo quy tắc xác suất toàn phần:

\[
P(S=+)
=P(H)P(+\mid H)+P(L)P(+\mid L)
\]

\[
=0{,}60(0{,}80)+0{,}40(0{,}25)
=0{,}48+0{,}10
=\boxed{0{,}58}.
\]

\[
P(S=-)=1-0{,}58=\boxed{0{,}42}.
\]

### 10.2. Cập nhật posterior theo tín hiệu

Khi tín hiệu **dương**:

\[
P(H\mid +)
=\frac{P(+\mid H)P(H)}{P(+)}
=\frac{0{,}48}{0{,}58}
=\boxed{\frac{24}{29}\approx82{,}76\%}.
\]

\[
P(L\mid +)=1-\frac{24}{29}
=\boxed{\frac5{29}\approx17{,}24\%}.
\]

Khi tín hiệu **âm**:

\[
P(H\mid -)
=\frac{0{,}60(0{,}20)}{0{,}42}
=\frac{0{,}12}{0{,}42}
=\boxed{\frac27\approx28{,}57\%}.
\]

\[
P(L\mid -)=\boxed{\frac57\approx71{,}43\%}.
\]

### 10.3. Hành động tối ưu sau từng tín hiệu

Lợi ích kỳ vọng **nếu triển khai sau tín hiệu dương**:

\[
E[V(\mathrm{triển\ khai})\mid+]
=\frac{24}{29}(12)+\frac5{29}(-8)
=\frac{248}{29}
\approx\boxed{+8{,}55\text{ triệu VND}}.
\]

Vì >0, **triển khai** khi tín hiệu dương.

Nếu tín hiệu âm:

\[
E[V(\mathrm{triển\ khai})\mid-]
=\frac27(12)+\frac57(-8)
=\frac{-16}{7}
\approx\boxed{-2{,}29\text{ triệu VND}}.
\]

Vì <0, **giữ** khi tín hiệu âm.

Quy tắc sau thí điểm:

| Tín hiệu | Xác suất xuất hiện | Posterior \(P(H\mid S)\) | Giá trị kỳ vọng nếu triển khai | Hành động tối ưu |
| --- | ---: | ---: | ---: | --- |
| **Dương (+)** | 58% | 82,76% | **+8,55 triệu** | **Triển khai** |
| **Âm (−)** | 42% | 28,57% | **−2,29 triệu** | **Giữ** |

### 10.4. Tính EVSI trước khi trả chi phí thí điểm

Giá trị kỳ vọng khi có tín hiệu rồi chọn hành động tối ưu:

\[
V_{\mathrm{sample}}
=\sum_sP(S=s)
\max_aE[V(a,\theta)\mid S=s].
\]

\[
=0{,}58(8{,}5517)+0{,}42(0)
=\boxed{4{,}96\text{ triệu VND}}.
\]

Lúc chưa có thí điểm, hành động tốt nhất có giá trị kỳ vọng **4,00 triệu**. Vậy:

\[
\boxed{
\mathrm{EVSI}=4{,}96-4{,}00
=0{,}96\text{ triệu VND}.
}
\]

Nếu thí điểm tốn **0,70 triệu VND** và **không có chi phí cơ hội, ảnh hưởng vận hành hoặc lợi ích khác**, giá trị ròng của việc mua thông tin:

\[
\boxed{
\mathrm{Net\ EVSI}=0{,}96-0{,}70
=+0{,}26\text{ triệu VND}.
}
\]

**Kết luận theo giá trị kỳ vọng:** trong mô hình giả định, làm thí điểm rồi hành động theo tín hiệu có **giá trị kỳ vọng cao hơn 0,26 triệu VND** so với triển khai ngay mà không thí điểm.

### 10.5. Kiểm tra nhất quán với EVPI

\[
\boxed{
0\le\mathrm{EVSI}=0{,}96
\le\mathrm{EVPI}=3{,}20
\text{ triệu VND}.
}
\]

Một tín hiệu không hoàn hảo không thể có giá trị kỳ vọng cao hơn **thông tin hoàn hảo** trong cùng mô hình và tập hành động, trước chi phí thông tin.

Ta cũng có thể kiểm tra qua regret:

- **Không thử:** xác suất trạng thái thấp 40% nhân mất 8 triệu khi triển khai → regret kỳ vọng **3,20 triệu**.
- **Có tín hiệu:** triển khai sai khi L nhưng báo dương: \(0{,}40(0{,}25)8=0{,}80\) triệu; giữ sai khi H nhưng báo âm: \(0{,}60(0{,}20)12=1{,}44\) triệu.
- Tổng regret sau tín hiệu **0,80+1,44=2,24 triệu**; mức giảm regret **3,20−2,24=0,96 triệu**, đúng bằng EVSI.

**Cảnh báo:** nếu tính EVSI **sau khi đã nhìn kết quả của chính thí điểm** mà không tích phân qua mọi kết quả có thể xảy ra trước đó, ta dễ đánh giá quá cao giá trị học thêm. EVSI là **giá trị tiền nghiệm đối với dữ liệu sẽ thu**, còn quyết định hành động sau tín hiệu dùng **posterior theo tín hiệu thực nhận**.

## 11. Từ EVSI đến thiết kế nghiên cứu

Giá trị của thông tin phụ thuộc **mẫu mới có thể thay đổi quyết định như thế nào**, không chỉ phụ thuộc khả năng tạo ra một báo cáo có CI hẹp hơn.

Các bước thiết kế:

1. **Chốt tập hành động:** giữ, thử ở quy mô nhỏ, triển khai rộng, hoặc các phiên bản khác.
2. **Chốt hàm lợi ích/tổn thất:** biên lợi nhuận, chi phí cố định và biến đổi, thiệt hại lỗi sản phẩm, rủi ro khách hàng.
3. **Xây mô hình tiền nghiệm cho dữ liệu mới:** \(p(\widetilde D\mid D)\), sử dụng posterior hiện có và likelihood của nghiên cứu dự kiến.
4. **Tính quyết định theo mọi kết quả khả dĩ:** với mỗi \(\widetilde D\), cập nhật \(p(\theta\mid D,\widetilde D)\) rồi chọn hành động tối ưu.
5. **Lấy kỳ vọng trước khi nhận dữ liệu:** trung bình giá trị tối ưu trên phân phối \(\widetilde D\mid D\).
6. **Trừ chi phí nghiên cứu và chi phí cơ hội của việc trì hoãn** để có Net EVSI.
7. **So với phương án không nghiên cứu:** chỉ chọn nghiên cứu nếu phù hợp rủi ro, ngân sách và quy tắc quản trị.

Nếu thí điểm tốn **1,20 triệu VND** thay vì 0,70 triệu trong ví dụ hai trạng thái, **Net EVSI = −0,24 triệu VND**. Theo tiêu chí trung lập rủi ro và các giả định không đổi, nghiên cứu lúc đó **không đáng làm chỉ vì giá trị thông tin**, dù dữ liệu nghiên cứu vẫn có thể có giá trị ở mục tiêu khác chưa mô hình hóa.

### 11.1. Cỡ mẫu tối ưu không phải cỡ mẫu lớn nhất

Một nghiên cứu lớn hơn có thể cho tín hiệu chính xác hơn, làm **EVSI tăng**, nhưng chi phí tăng và triển khai bị trì hoãn. Đôi khi **một thí điểm nhỏ nhưng đủ làm đổi quyết định** có giá trị ròng lớn hơn thử nghiệm thật lớn. Nên tối ưu:

\[
n^\ast
=\arg\max_n\left(
\mathrm{EVSI}(n)-C_{\mathrm{study}}(n)
-C_{\mathrm{delay}}(n)
\right),
\]

với lưu ý các hàm chi phí và độ chính xác theo \(n\) phải được xây dựng trên giả định/nguồn dữ liệu có căn cứ.

**Không lấy EVPI làm “lợi ích chắc chắn” khi tăng mẫu.** EVPI chỉ là **trần kỳ vọng** cho thông tin hoàn hảo. Thí điểm thật có dữ liệu nhiễu, giới hạn thời gian, thiên lệch và không phản ánh đầy đủ môi trường triển khai.

## 12. Quản lý rủi ro: expected value chưa phải toàn bộ hàm mục tiêu

Nếu doanh nghiệp có giới hạn ngân sách hoặc rủi ro danh tiếng, tối đa hóa **tiền kỳ vọng** chưa chắc đủ. Một vài cách viết rõ khẩu vị rủi ro:

| Cách tiếp cận | Biểu thức minh họa | Điều cần làm rõ |
| --- | --- | --- |
| **Trung lập rủi ro** | \(\max_a E[U(a,\theta)\mid D]\) | Hệ quả chỉ đo bằng giá trị tiền kỳ vọng. |
| **Ràng buộc xác suất lỗ** | Chỉ chọn triển khai nếu \(P(G<0\mid D)\le q_{\max}\). | Ngưỡng \(q_{\max}\) phải được phê duyệt trước. |
| **Phạt tổn thất phía âm** | \(L_{\mathrm{deploy}}(p)=-G(p)+\lambda\max(0,-G(p))\). | \(\lambda\ge0\) phản ánh mức phạt thêm; còn giữ có loss 0. |
| **Hàm utility phi tuyến** | \(\max_aE[u(W+G_a)\mid D]\). | Mức tài sản \(W\) và độ cong của \(u\) thể hiện khẩu vị rủi ro. |
| **Quản lý đuôi rủi ro** | Xem phân vị lỗ hoặc CVaR theo mô hình. | Định nghĩa tổn thất và mức đuôi rõ ràng. |

Nếu chọn **ràng buộc xác suất lỗ**, ta cần tính **CDF hậu nghiệm tại ngưỡng hòa vốn**, không chỉ nhìn posterior mean. Nếu chọn **hàm utility phi tuyến**, nhìn \(G(E[p])\) không đủ: phải tính \(E[u(W+G(p))\mid D]\).

Trong ví dụ với hàm phạt phía âm:

\[
E[L_{\mathrm{deploy}}\mid D]
=-E[G\mid D]
+\lambda E[\max(0,-G)\mid D].
\]

Hệ số \(\lambda\) làm phương án có rủi ro lỗ lớn trở nên kém hấp dẫn hơn. Tuy nhiên, **không gọi việc chọn \(\lambda\) sau khi thấy posterior là “phân tích khách quan”**. Trước khi suy luận cần thảo luận mức tổn thất nào thật sự không chấp nhận được và ai chịu trách nhiệm về chính sách rủi ro.

### 12.1. Nhiều KPI và hậu quả khó quy tiền

Một thay đổi làm tăng chuyển đổi nhưng tăng hoàn tiền, khiếu nại hoặc gian lận có thể có giá trị ròng âm. Có thể:

- Xây hàm giá trị gồm **doanh thu, chi phí vận hành, hoàn tiền và retention**.
- Đặt **guardrail** bắt buộc cho độ tin cậy hệ thống và quyền riêng tư.
- Trình bày các KPI quan trọng riêng, thay vì gộp mọi thứ thành một số tiền có giả định khó kiểm chứng.

Trong **Bayesian decision analysis**, việc có công thức không thay thế trách nhiệm **xác định đúng lợi ích, thiệt hại và giới hạn quyết định**.

## 13. Python: posterior Beta, ngưỡng hòa vốn và rủi ro

Đoạn mã sau dùng **tình huống chính ở phần 3–4**, không dùng bảng hai trạng thái ở phần 9. Cần **NumPy, pandas và SciPy**. Tất cả số tiền là **VND**.

### 13.1. Tạo posterior và chuyển sang lợi ích ròng

~~~python
import numpy as np
import pandas as pd
from scipy.stats import beta

alpha0, beta0 = 2.0, 18.0
n, successes = 100, 14
assert 0 <= successes <= n

alpha = alpha0 + successes
beta_param = beta0 + n - successes
assert (alpha, beta_param) == (16.0, 104.0)

p_posterior_mean = alpha / (alpha + beta_param)

N = 10_000
baseline_p = 0.10   # Giả định BIẾT CHẮC trong ví dụ này.
margin_vnd = 50_000
cost_per_user_vnd = 1_000

K = N * margin_vnd
p_break_even = baseline_p + cost_per_user_vnd / margin_vnd
expected_net_vnd = K * (p_posterior_mean - p_break_even)

assert np.isclose(p_posterior_mean, 16 / 120)
assert np.isclose(p_break_even, 0.12)
assert np.isclose(expected_net_vnd, 20_000_000 / 3)

# Credible interval của tỷ lệ p và lợi ích kỳ vọng có điều kiện G(p).
credible_p = beta.ppf([0.025, 0.975], alpha, beta_param)
credible_G = K * (credible_p - p_break_even)

prob_profitable = beta.sf(p_break_even, alpha, beta_param)
prob_negative = beta.cdf(p_break_even, alpha, beta_param)

assert np.isclose(prob_profitable + prob_negative, 1)
assert credible_G[0] <= expected_net_vnd <= credible_G[1]

decision = "deploy" if expected_net_vnd > 0 else "keep"
print("Posterior mean p:", round(p_posterior_mean, 4))
print("Break-even p:", p_break_even)
print("Posterior P(G > 0):", round(prob_profitable, 4))
print("95% credible interval p:", credible_p)
print("95% credible interval G(p), VND:", credible_G)
print("Expected net, VND:", round(expected_net_vnd))
print("Risk-neutral decision:", decision)
~~~

**Phải gọi đúng tên khoảng:** `credible_G` là khoảng hậu nghiệm cho **lợi ích kỳ vọng có điều kiện theo \(p\)**. Nó **không phải** khoảng dự đoán 95% cho số tiền ròng thực tế sau triển khai, vì chưa cộng dao động nhị thức của 10.000 người tương lai.

### 13.2. Tính expected regret và EVPI bằng tích phân Beta

Vì \(G(p)=K(p-t)\), đặt \(t=p_{\mathrm{BE}}\). Công thức kỳ vọng phần dương:

\[
E[(p-t)_+\mid D]
=E[p\,1_{\{p>t\}}\mid D]-tP(p>t\mid D).
\]

Với \(p\sim\mathrm{Beta}(\alpha,\beta)\):

\[
E[p\,1_{\{p>t\}}\mid D]
=\frac{\alpha}{\alpha+\beta}
P(Z>t),\quad
Z\sim\mathrm{Beta}(\alpha+1,\beta).
\]

Nhờ đó có thể tính chính xác theo mô hình bằng **CDF/survival function** mà không phải mô phỏng rất nhiều lần:

~~~python
# Chạy sau khối 13.1: alpha, beta_param, K, p_break_even đã có.
t = p_break_even
posterior_mean = alpha / (alpha + beta_param)

tail_prob = beta.sf(t, alpha, beta_param)
tail_first_moment = (
    posterior_mean * beta.sf(t, alpha + 1, beta_param)
)

expected_positive_gain = K * (
    tail_first_moment - t * tail_prob
)

lower_prob = beta.cdf(t, alpha, beta_param)
lower_first_moment = (
    posterior_mean * beta.cdf(t, alpha + 1, beta_param)
)
expected_downside = K * (
    t * lower_prob - lower_first_moment
)

# E[max(G,0)] - E[max(-G,0)] = E[G].
assert expected_positive_gain >= -0.01
assert expected_downside >= -0.01
assert np.isclose(
    expected_positive_gain - expected_downside,
    expected_net_vnd,
    atol=1.0,
)

value_without_info = max(0.0, expected_net_vnd)
value_with_perfect_info = expected_positive_gain
evpi_vnd = value_with_perfect_info - value_without_info
assert evpi_vnd >= -0.01

print("Expected upside, VND:", round(expected_positive_gain))
print("Expected downside, VND:", round(expected_downside))
print("EVPI, VND:", round(evpi_vnd))

# Với posterior hiện tại, quyết định là deploy:
assert np.isclose(evpi_vnd, expected_downside, atol=1.0)
~~~

Hai giá trị `expected_positive_gain` và `expected_downside` là **kỳ vọng phần lợi và phần lỗ** theo posterior, không phải lãi/lỗ chắc chắn của kỳ tới. `EVPI` tính ở đây chỉ có ý nghĩa khi **thông tin hoàn hảo được biết trước quyết định triển khai** và các giả định về \(G(p)\) đúng.

### 13.3. Posterior predictive cho số chuyển đổi tương lai

~~~python
rng = np.random.default_rng(2026)
B = 30_000

# Mỗi lần mô phỏng: rút một p từ posterior,
# rồi rút tổng số chuyển đổi của 10.000 người cùng dùng p đó.
p_draws = rng.beta(alpha, beta_param, size=B)
future_conversions = rng.binomial(N, p_draws)

mu_post = alpha / (alpha + beta_param)
predictive_mean = N * mu_post
predictive_var = (
    N * mu_post * (1 - mu_post)
    * (N + alpha + beta_param)
    / (alpha + beta_param + 1)
)

assert np.isclose(predictive_mean, N * 16 / 120)
assert predictive_var > N * mu_post * (1 - mu_post)

# So với SỐ CHUYỂN ĐỔI KỲ VỌNG của baseline giả định,
# chưa mô phỏng riêng dao động của nhóm baseline.
net_future_vnd = (
    (future_conversions - N * baseline_p) * margin_vnd
    - N * cost_per_user_vnd
)

print("Predictive mean count:", round(predictive_mean, 2))
print("Predictive SD count:", round(np.sqrt(predictive_var), 2))
print(
    "Predictive 95% quantiles count:",
    np.quantile(future_conversions, [0.025, 0.975]),
)
print(
    "Predictive 95% net quantiles vs expected baseline, VND:",
    np.quantile(net_future_vnd, [0.025, 0.975]),
)
~~~

Kết quả mô phỏng dao động theo seed và số vòng. Nếu muốn mô tả **hai chính sách cùng được triển khai trên hai nhóm tương lai**, phải mô hình hóa kết quả ngẫu nhiên của **cả hai nhóm** với quy mô, tương quan và các điều kiện phù hợp; không ngầm gọi mức baseline kỳ vọng là kết quả đã đo.

## 14. Python: EVPI và EVSI trong ví dụ hai trạng thái

Đây là **tình huống độc lập** của phần 9–10. Đơn vị mọi giá trị kinh tế bên dưới là **triệu VND**, khác với đoạn mã phần 13 dùng **VND**.

~~~python
import numpy as np

# Hai trạng thái H (cao) và L (thấp).
prior_high, prior_low = 0.60, 0.40
gain_deploy_high, gain_deploy_low = 12.0, -8.0

value_keep = 0.0
expected_deploy = (
    prior_high * gain_deploy_high
    + prior_low * gain_deploy_low
)
value_now = max(value_keep, expected_deploy)

value_perfect = (
    prior_high * max(value_keep, gain_deploy_high)
    + prior_low * max(value_keep, gain_deploy_low)
)
evpi = value_perfect - value_now

assert np.isclose(expected_deploy, 4.0)
assert np.isclose(value_perfect, 7.2)
assert np.isclose(evpi, 3.2)

# Chất lượng tín hiệu giả định.
p_plus_if_high = 0.80
p_plus_if_low = 0.25

p_plus = (
    prior_high * p_plus_if_high
    + prior_low * p_plus_if_low
)
p_minus = 1 - p_plus

p_high_given_plus = prior_high * p_plus_if_high / p_plus
p_high_given_minus = (
    prior_high * (1 - p_plus_if_high) / p_minus
)

def expected_deploy_if_high_prob(q_high):
    return (
        q_high * gain_deploy_high
        + (1 - q_high) * gain_deploy_low
    )

ev_deploy_plus = expected_deploy_if_high_prob(
    p_high_given_plus
)
ev_deploy_minus = expected_deploy_if_high_prob(
    p_high_given_minus
)

value_with_sample_info = (
    p_plus * max(value_keep, ev_deploy_plus)
    + p_minus * max(value_keep, ev_deploy_minus)
)
evsi = value_with_sample_info - value_now
study_cost = 0.70
net_evsi = evsi - study_cost

assert np.isclose(p_plus, 0.58)
assert np.isclose(p_minus, 0.42)
assert np.isclose(p_high_given_plus, 24 / 29)
assert np.isclose(p_high_given_minus, 2 / 7)
assert np.isclose(ev_deploy_plus, 248 / 29)
assert np.isclose(ev_deploy_minus, -16 / 7)
assert np.isclose(value_with_sample_info, 4.96)
assert np.isclose(evsi, 0.96)
assert np.isclose(net_evsi, 0.26)
assert 0 <= evsi <= evpi

print("Expected gain without info (million VND):", value_now)
print("EVPI (million VND):", evpi)
print("EVSI before cost (million VND):", evsi)
print("Net EVSI after cost (million VND):", net_evsi)
print("After plus: deploy; after minus: keep")
~~~

**Không nhập EVSI = 0,96 triệu** vào mô hình Beta của phần 13: hai ví dụ dùng **trạng thái, xác suất, hàm lợi ích và đơn vị quy mô khác nhau**. Mục đích của tình huống hai trạng thái là giúp người học **kiểm tra EVSI bằng phép Bayes trên cây quyết định hữu hạn**.

## 15. Nếu tỷ lệ đối chứng cũng chưa biết: mô hình hóa hai hậu nghiệm

Trong A/B testing thực tế, \(p_0\) của đối chứng hiếm khi “biết chắc”. Một phần mở rộng là đặt:

\[
p_C\sim\mathrm{Beta}(\alpha_C,\beta_C),
\qquad
p_T\sim\mathrm{Beta}(\alpha_T,\beta_T).
\]

Với dữ liệu nhị thức độc lập ở hai nhóm và prior được định nghĩa, cập nhật mỗi tỷ lệ bằng số chuyển đổi và không chuyển đổi của **chính nhóm đó**. Tác động:

\[
\Delta=p_T-p_C.
\]

Nếu triển khai có chi phí \(c\) trên người và đóng góp biên \(m\) trên chuyển đổi, quyết định dựa trên:

\[
E[G\mid D]
=Nm(E[p_T\mid D]-E[p_C\mid D])-Nc.
\]

Khi muốn xác suất có lợi, không chỉ nhìn hai credible interval riêng lẻ; cần:

\[
P\left(p_T-p_C>\frac cm\mid D\right).
\]

Một cách minh họa là **rút mẫu từ hậu nghiệm chung** rồi tính chênh lệch cho từng lần rút:

~~~python
import numpy as np

# VÍ DỤ ĐỘC LẬP: A/B hai nhóm 1.000 người, prior Beta(1,1).
# Control: 100 chuyển đổi; treatment: 130 chuyển đổi.
rng = np.random.default_rng(2028)
B = 50_000

p_control = rng.beta(101, 901, size=B)
p_treat = rng.beta(131, 871, size=B)
diff_draws = p_treat - p_control

# Cùng ngưỡng chi phí/biên theo tỷ lệ là 0.02,
# nhưng đây là mô hình hậu nghiệm KHÁC phần 3.
threshold_diff = 1_000 / 50_000
prob_net_benefit = np.mean(diff_draws > threshold_diff)
posterior_expected_diff = (
    131 / (131 + 871) - 101 / (101 + 901)
)

assert np.isclose(threshold_diff, 0.02)
assert 0 <= prob_net_benefit <= 1
print("Posterior expected T-C:", posterior_expected_diff)
print("95% credible interval T-C:",
      np.quantile(diff_draws, [0.025, 0.975]))
print("Posterior P(diff > cost/margin):", prob_net_benefit)
~~~

Mã này giả định hậu nghiệm \(p_C,p_T\) **độc lập có điều kiện trên dữ liệu** dưới cách mô hình hóa riêng của hai nhóm. Nếu thiết kế có **ghép cặp, cụm, hiệu ứng theo thời gian, phân tầng, phụ thuộc người dùng**, hoặc prior tương quan, cần mô hình hậu nghiệm chung phù hợp; không tùy tiện lấy hai Beta độc lập rồi gọi kết quả là tác động nhân quả.

### 15.1. Không đồng nhất xác suất posterior với bảo đảm rollout

Ngay cả khi \(P(p_T-p_C>c/m\mid D)\) cao, giá trị thực tế còn phụ thuộc:

- Người dùng rollout có giống tập thử nghiệm về hành vi hay không.
- Việc triển khai diện rộng có tạo **thay đổi hiệu ứng** do kênh, tải hệ thống hay yếu tố xã hội không.
- Margin và chi phí có ổn định hay thay đổi theo mức chuyển đổi không.
- Còn chỉ số guardrail hoặc hậu quả dài hạn nào chưa đưa vào loss không.

Bayes cập nhật niềm tin **theo dữ liệu và mô hình**, không tự bảo đảm giả định **tổng quát hóa tác động từ thử nghiệm ra sản xuất**.

## 16. Cạm bẫy khi dùng Bayesian decision analysis trong doanh nghiệp

1. **Chọn hành động có xác suất thắng cao nhất mà không xét tiền lãi/lỗ.** Xác suất thuận lợi 70% vẫn có thể đi cùng giá trị kỳ vọng âm.
2. **Nhìn posterior mean nhưng bỏ qua hàm loss.** Với payoff phi tuyến hoặc phạt rủi ro, \(U(E[\theta])\) không nhất thiết bằng \(E[U(\theta)]\).
3. **Đổi prior để hợp thức hóa kết luận.** Một prior mạnh có thể đảo quyết định; phải tài liệu hóa, kiểm tra và báo sensitivity.
4. **Coi tỷ lệ đối chứng 10% là chắc chắn trong mọi sản phẩm.** Nếu đối chứng chưa biết, cần mô hình hóa bất định của nó.
5. **Gọi credible interval là khoảng dự đoán doanh thu thực tế.** Khoảng tham số chưa bao gồm toàn bộ dao động các chuyển đổi tương lai.
6. **Nhầm EVPI với EVSI.** Thông tin mẫu có nhiễu, còn thông tin hoàn hảo là giới hạn lý thuyết.
7. **Tính EVSI sau khi xem kết quả nghiên cứu bằng cách chọn kịch bản đẹp nhất.** EVSI phải lấy kỳ vọng **trước** trên tất cả tín hiệu có thể có.
8. **Quên chi phí của học thêm.** EVSI dương trước chi phí không có nghĩa thí điểm đáng triển khai.
9. **Bỏ chi phí trì hoãn ra mắt, tải vận hành hoặc tổn thất khách hàng.** Quyết định tối ưu theo hàm giá trị bị thiếu có thể không tối ưu cho tổ chức.
10. **Coi các quan sát lặp từ cùng người là độc lập.** Likelihood quá tự tin dẫn đến posterior hẹp giả.
11. **Nhầm posterior xác suất có lợi với p-value hay mức chắc chắn nhân quả.** Hai hệ suy luận có ngữ nghĩa khác nhau, và ngẫu nhiên hóa/đo lường vẫn quan trọng.
12. **Chỉ báo hiệu quả kỳ vọng mà không nói rủi ro phía âm.** Người quyết định cần thấy khả năng lỗ, quy mô lỗ và khả năng chịu đựng.

## 17. Mẫu quy trình ra quyết định và báo cáo

Một quy trình thực hành có thể dùng:

| Bước | Đầu ra cần có | Kiểm tra |
| --- | --- | --- |
| **1. Định nghĩa quyết định** | Các hành động thực sự có thể chọn và thời điểm phải chọn. | Có phương án giữ nguyên, trì hoãn, triển khai nhỏ không? |
| **2. Định nghĩa quần thể/KPI** | Người dùng, conversion, giá trị đơn, thời gian và chính sách dữ liệu. | Cùng mẫu số, không trùng, không mất bản ghi hoặc kỳ chưa chốt. |
| **3. Đặt prior và likelihood** | Nguồn prior, giả định trao đổi được, cơ chế quan sát. | Có quá tin dữ liệu cũ hoặc bỏ drift không? |
| **4. Xây posterior** | Phân phối tham số, credible interval, predictive checks. | Posterior có phù hợp thực tế và dữ liệu ngoài mẫu không? |
| **5. Xây loss/payoff** | Chi phí, margin, guardrail, chính sách rủi ro. | Mọi con số cùng đơn vị và phạm vi không? |
| **6. Chọn hành động** | \(E[U\mid D]\), xác suất lỗ, hành động tối ưu. | Không lấy xác suất thắng thay kỳ vọng tiền. |
| **7. Giá trị thông tin** | EVPI, EVSI, chi phí học thêm, chi phí trì hoãn. | EVSI không vượt EVPI trong cùng mô hình. |
| **8. Sensitivity** | Thay prior, margin, chi phí, độ chính xác tín hiệu. | Quyết định có ổn định với giả định hợp lý không? |
| **9. Trình bày kết luận** | Hành động đề xuất, mức kỳ vọng, rủi ro, điều kiện áp dụng. | Phân biệt minh họa, bằng chứng và giả định. |

### 17.1. Mẫu trình bày tình huống chính

> Với dữ liệu giả định **14/100 người dùng chuyển đổi** và prior **Beta(2,18)**, hậu nghiệm của tỷ lệ chuyển đổi tính năng mới là **Beta(16,104)**, có mean **13,33%**. Khi giả định tỷ lệ hiện trạng **10% đã biết**, biên lợi nhuận **50.000 VND/conversion**, chi phí **1.000 VND/người** và rollout cho **10.000 người**, điểm hòa vốn là **12%** và giá trị ròng kỳ vọng của triển khai khoảng **+6,67 triệu VND**. Dưới tiêu chí **trung lập rủi ro**, mô hình chọn **triển khai**; tuy nhiên, hậu nghiệm vẫn bao gồm các trạng thái \(p<12\%\) gây lỗ. Cần kiểm tra độ nhạy prior và giả định kinh tế, dự báo biến động rollout và giá trị học thêm trước khi ra quyết định thật.

### 17.2. Mẫu trình bày tình huống EVSI

> Trong mô hình hai trạng thái giả định, triển khai ngay có giá trị kỳ vọng **+4 triệu VND**. Nếu biết hoàn hảo trạng thái trước quyết định, giá trị kỳ vọng tăng lên **+7,2 triệu**, nên **EVPI = 3,2 triệu**. Một thí điểm phát tín hiệu dương/âm với chất lượng giả định đã nêu cho **EVSI = 0,96 triệu trước chi phí**. Với chi phí thí điểm **0,70 triệu**, giá trị thông tin ròng **+0,26 triệu**, nên **làm thí điểm rồi hành động theo tín hiệu** nhỉnh hơn triển khai ngay theo tiêu chí tiền kỳ vọng, nếu không phát sinh các chi phí hoặc rủi ro khác.

Hai đoạn mẫu **không được ghép con số** thành một quyết định duy nhất, vì đây là **hai mô hình độc lập**.

## 18. Bài tập vận dụng

**Bài 1–8** sử dụng **tình huống Beta–Binomial ở phần 3–7**. **Bài 9–14** sử dụng **tình huống hai trạng thái ở phần 9–10**. Không cộng số liệu hai tình huống.

1. Prior là Beta(2,18). Sau 100 quan sát có 14 chuyển đổi, viết phân phối posterior và tính mean posterior. Vì sao mean posterior khác tỷ lệ quan sát 14%?
2. Với \(N=10.000\), \(m=50.000\) VND và \(c=1.000\) VND/người, tỷ lệ đối chứng \(p_0=10\%\), tính **ngưỡng hòa vốn** và viết hàm \(G(p)\).
3. Tính lợi ích ròng **hậu nghiệm kỳ vọng** khi triển khai. Nếu giữ hiện trạng có lợi ích gia tăng 0, quyết định trung lập rủi ro là gì?
4. Diễn giải \(P(p>12\%\mid D)\). Vì sao chỉ số đó không đủ để chọn hành động nếu lợi ích/lỗ của hai phía rất không cân đối?
5. Viết công thức **regret** của hành động triển khai và giữ hiện trạng theo \(G(p)\). Đối với hai hành động này, vì sao tối thiểu regret hậu nghiệm kỳ vọng cho cùng quyết định với tối đa lợi ích ròng kỳ vọng?
6. Nêu sự khác nhau giữa credible interval của \(p\) và posterior predictive interval của **số chuyển đổi trên 10.000 người**. Nếu tỷ lệ đối chứng cũng bất định, cần mở rộng mô hình thế nào?
7. Nếu prior đổi thành Beta(20,180) nhưng dữ liệu vẫn là 14/100, posterior mean và lợi ích ròng kỳ vọng thay đổi ra sao? Bài học về độ nhạy prior là gì?
8. Nếu chi phí triển khai tăng lên **2.000 VND/người** nhưng các dữ liệu khác không đổi, ngưỡng hòa vốn thành bao nhiêu và lựa chọn trung lập rủi ro thay đổi thế nào?
9. Ở mô hình hai trạng thái, tính lợi ích kỳ vọng của triển khai ngay và của giữ hiện trạng; chọn hành động nào?
10. Tính \(V_{\mathrm{perfect}}\) và **EVPI** khi biết chắc H hoặc L trước khi chọn hành động.
11. Với \(P(+\mid H)=0,80\), \(P(+\mid L)=0,25\), tính \(P(+)\), \(P(H\mid+)\) và \(P(H\mid-)\).
12. Xác định hành động tối ưu sau tín hiệu dương và âm, tính \(V_{\mathrm{sample}}\) và **EVSI** trước chi phí.
13. Thí điểm tốn **0,70 triệu VND**. Tính **Net EVSI** và giải thích vì sao vẫn phải xét chi phí trì hoãn, sai lệch tín hiệu và rủi ro vận hành.
14. Dùng **regret** kiểm tra lại EVSI: trong hai trạng thái, những tổ hợp trạng thái–tín hiệu nào gây ra quyết định sai, và regret kỳ vọng sau tín hiệu bằng bao nhiêu?
15. Viết một đoạn kết luận ngắn cho lãnh đạo gồm **mô hình/hành động, expected value, rủi ro, VOI và giả định**. Tránh dùng câu “posterior cao nên chắc chắn thắng”.

### Tự đối chiếu

1. Posterior **Beta(16,104)**, mean \(16/120=\mathbf{13,33\%}\). Prior mean 10% kéo kết quả khỏi tỷ lệ thô 14%; đây là kết quả cập nhật Bayes theo prior đã chọn.
2. \(p_{\mathrm{BE}}=0,10+1.000/50.000=\mathbf{0,12}\). \(G(p)=10.000\cdot50.000(p-0,10)-10.000\cdot1.000=\mathbf{500.000.000(p-0,12)}\) VND.
3. \(E[G\mid D]=500.000.000(16/120-0,12)\approx\mathbf{+6.666.667\ VND}\). Trung lập rủi ro với hai hành động này chọn **triển khai**, không phải vì chắc chắn có lãi.
4. Là **xác suất hậu nghiệm của tỷ lệ \(p\) nằm trên điểm hòa vốn**, dưới prior/likelihood đã định. Không đo **độ lớn lãi/lỗ**, nên không tự thay thế \(E[G]\) hay hàm loss.
5. \(R(\mathrm{triển\ khai},p)=\max(0,-G(p))\); \(R(\mathrm{giữ},p)=\max(0,G(p))\). Chênh regret theo trạng thái bằng \(-G(p)\), nên tối thiểu kỳ vọng regret trùng với tối đa kỳ vọng lợi ích ở cùng tập hành động.
6. Credible interval của \(p\) là khoảng bất định **tham số**, còn predictive interval của số chuyển đổi tích hợp cả bất định \(p\) và **dao động nhị thức** của 10.000 người. Nếu \(p_0\) chưa biết, mô hình hóa **hậu nghiệm cả \(p_T,p_C\)** và phân phối chênh lệch.
7. Beta(20,180) thành posterior **Beta(34,266)**, mean \(34/300=\mathbf{11,33\%}\), dưới ngưỡng 12%; lợi ích kỳ vọng \(\approx\mathbf{-3,33\ triệu\ VND}\), nên giữ hiện trạng theo tiêu chí trung lập rủi ro. Cần báo độ nhạy thay vì chọn prior theo kết quả mong muốn.
8. Ngưỡng mới \(10\%+2.000/50.000=\mathbf{14\%}\); hậu nghiệm mean 13,33% thấp hơn 14%, nên lợi ích kỳ vọng âm, chuyển sang **giữ** khi trung lập rủi ro và giữ nguyên các giả định khác.
9. Triển khai \(0,6(12)+0,4(-8)=\mathbf{+4}\) triệu; giữ **0**; chọn **triển khai** khi chưa có tín hiệu.
10. Khi H chọn triển khai +12, khi L chọn giữ 0. \(V_{\mathrm{perfect}}=0,6(12)+0,4(0)=\mathbf{7,2}\) triệu, **EVPI = 7,2−4 = 3,2 triệu VND**.
11. \(P(+)=0,6(0,8)+0,4(0,25)=\mathbf{0,58}\). \(P(H\mid+)=0,48/0,58=\mathbf{24/29≈82,76\%}\). \(P(H\mid-)=0,12/0,42=\mathbf{2/7≈28,57\%}\).
12. Sau **+**: triển khai vì kỳ vọng **+8,55 triệu**. Sau **−**: giữ vì kỳ vọng triển khai **−2,29 triệu**. \(V_{\mathrm{sample}}=0,58(8,5517)+0,42(0)=\mathbf{4,96}\) triệu; **EVSI = 4,96−4 = 0,96 triệu**.
13. **Net EVSI = 0,96−0,70 = +0,26 triệu VND**. Đây là lợi ích ròng kỳ vọng **chỉ trong mô hình**; thời gian thử, tác động lên khách hoặc sai lệch tín hiệu có thể đổi kết quả.
14. Sai khi **L nhưng tín hiệu +**: regret \(0,4\cdot0,25\cdot8=\mathbf{0,8}\) triệu; sai khi **H nhưng tín hiệu −**: regret \(0,6\cdot0,2\cdot12=\mathbf{1,44}\) triệu. Tổng **2,24 triệu**, giảm từ **3,20 triệu** xuống 2,24, tức **giảm 0,96 triệu = EVSI**.
15. Ví dụ: “Trong mô hình hậu nghiệm Beta–Binomial giả định, triển khai cho 10.000 người có giá trị ròng kỳ vọng **+6,67 triệu VND** theo mức chi phí và biên lợi nhuận đã nêu, nhưng vẫn có rủi ro lỗ khi \(p<12\%\). Quyết định trung lập rủi ro ưu tiên triển khai, còn quyết định có ràng buộc rủi ro phải kiểm tra thêm posterior downside. Thông tin mới chỉ đáng mua nếu **EVSI sau chi phí và trì hoãn** dương; cần kiểm tra prior, khả năng đại diện của nhóm thử nghiệm, tác động phụ và dữ liệu đối chứng. Không lấy số EVSI của ví dụ hai trạng thái để thay cho EVSI trong mô hình Beta.”

## Ghi nhớ

**Bayesian decision analysis là cầu nối từ xác suất hậu nghiệm sang hành động có hậu quả kinh tế.** Hãy xác định **hành động, trạng thái, quần thể và hàm loss** trước khi chọn; tính **expected utility/loss** thay vì chỉ nhìn \(P(\text{có lợi})\); mô tả **downside risk và posterior predictive** riêng với credible interval. **EVPI** là giá trị tối đa của thông tin hoàn hảo trong mô hình, còn **EVSI** là giá trị của tín hiệu thực tế tính **trước khi biết kết quả**, và chỉ nên mua khi lợi ích ròng sau chi phí thích hợp. Chọn prior có căn cứ, kiểm tra độ nhạy, tránh cộng các tình huống độc lập, và nói rõ điều gì là **giả định**, điều gì là **ước lượng**, điều gì là **quyết định theo tiêu chí đã chọn**. Như vậy, suy luận Bayes mới hỗ trợ được khuyến nghị kinh doanh có căn cứ thay vì chỉ tạo một xác suất đẹp mắt.
