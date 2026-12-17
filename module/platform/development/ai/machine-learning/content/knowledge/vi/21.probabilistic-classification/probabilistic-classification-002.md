# Naive Bayes và giả định độc lập có điều kiện giữa đặc trưng

Hãy tưởng tượng bạn xây dựng bộ lọc email rác. Một email chứa các từ “khuyến mãi”, “miễn phí”, “nhận ngay” và có người gửi lạ. Những tín hiệu này thường xuất hiện cùng nhau. Làm thế nào để ước lượng xác suất email là spam từ các dấu hiệu đó?

Naive Bayes dùng định lý Bayes để tính xác suất lớp dựa trên các đặc trưng quan sát được. Điểm “naive” nằm ở giả định rằng **các đặc trưng độc lập có điều kiện khi đã biết lớp**. Nhờ giả định này, mô hình có thể phân rã xác suất chung thành tích các xác suất đơn giản hơn, nên dễ huấn luyện và hoạt động tốt trong nhiều bài toán, đặc biệt là phân loại văn bản.

Giả định này thường không đúng hoàn toàn. Các từ có thể xuất hiện cùng nhau, tuổi có thể tương quan với thu nhập, và nhiều phép đo có thể mô tả cùng một hiện tượng. Tuy vậy, Naive Bayes vẫn có thể phân loại tốt trong một số dữ liệu thực tế. Điều quan trọng là hiểu mô hình đang giả định điều gì, chọn đúng biến thể xác suất và kiểm tra kết quả thay vì xem giả định là sự thật.

Bài học thuộc chương **Phân loại xác suất** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Naive Bayes là một mô hình xác suất cổ điển giúp kết nối dữ liệu, giả định thống kê và quyết định phân loại.

Sau bài học, bạn có thể:

- Áp dụng định lý Bayes để tính posterior của một lớp.
- Phân biệt độc lập, độc lập có điều kiện và tương quan giữa đặc trưng.
- Giải thích vì sao Naive Bayes nhân các likelihood theo từng đặc trưng.
- Phân biệt Gaussian, Multinomial, Bernoulli và Categorical Naive Bayes.
- Hiểu prior, likelihood, posterior và smoothing.
- Tính xác suất bằng tay với một ví dụ văn bản nhỏ.
- Dùng log-probability để tránh underflow.
- Xây dựng pipeline scikit-learn phù hợp với kiểu dữ liệu và đánh giá trên dữ liệu chưa thấy.
- Nhận biết ảnh hưởng của đặc trưng tương quan đến xác suất dự đoán và độ tin cậy.

## 1. Định lý Bayes: từ dữ liệu đến xác suất lớp

Giả sử cần dự đoán nhãn lớp Y từ vector đặc trưng X. Với một lớp cụ thể c, định lý Bayes cho:

$$
P(Y=c\mid X=x)
=\frac{P(X=x\mid Y=c)P(Y=c)}{P(X=x)}.
$$

Ba thành phần chính:

- **Prior** P(Y=c): xác suất lớp c trước khi quan sát đặc trưng.
- **Likelihood** P(X=x|Y=c): xác suất quan sát được x nếu lớp thật là c.
- **Posterior** P(Y=c|X=x): xác suất lớp c sau khi đã quan sát x.

Mẫu số:

$$
P(X=x)=\sum_{k=1}^{K}P(X=x\mid Y=k)P(Y=k)
$$

là xác suất biên của dữ liệu, được tính bằng cách cộng qua tất cả K lớp.

Khi chỉ cần chọn lớp có posterior lớn nhất, mẫu số giống nhau cho mọi lớp nên có thể bỏ qua:

$$
\hat y_{\mathrm{MAP}}
=\arg\max_c P(Y=c)P(X=x\mid Y=c).
$$

Đây là quy tắc **maximum a posteriori (MAP)**: chọn lớp có xác suất hậu nghiệm lớn nhất.

### 1.1. Prior có ý nghĩa gì?

Prior phản ánh tỷ lệ lớp trước khi xem đặc trưng. Nếu trong dữ liệu train có 900 email bình thường và 100 email spam, prior thực nghiệm là:

$$
P(Y=\text{spam})=0,1,\qquad
P(Y=\text{normal})=0,9.
$$

Khi chưa có bằng chứng từ nội dung email, mô hình nghiêng về lớp bình thường vì lớp này phổ biến hơn.

Prior không phải likelihood. Một từ xuất hiện nhiều trong email spam sẽ làm likelihood của lớp spam tăng; tỷ lệ spam trong dữ liệu làm prior thay đổi.

### 1.2. Posterior khác likelihood

P(X=x|Y=c) trả lời: nếu biết lớp là c, dữ liệu x có khả năng xuất hiện đến mức nào?

P(Y=c|X=x) trả lời: sau khi thấy dữ liệu x, xác suất lớp là c bao nhiêu?

Hai đại lượng có điều kiện ngược nhau. Không thể đổi vị trí điều kiện nếu không dùng định lý Bayes và prior.

## 2. Giả định độc lập có điều kiện là gì?

Giả sử vector đầu vào có p đặc trưng:

$$
X=(X_1,X_2,\ldots,X_p).
$$

Naive Bayes giả định các đặc trưng độc lập với nhau **sau khi đã biết lớp Y**:

$$
P(X_1,\ldots,X_p\mid Y=c)
=\prod_{j=1}^{p}P(X_j\mid Y=c).
$$

Thay vào định lý Bayes:

$$
P(Y=c\mid X=x)
\propto P(Y=c)\prod_{j=1}^{p}P(X_j=x_j\mid Y=c).
$$

Do đó:

$$
\boxed{
\hat y_{\mathrm{NB}}
=\arg\max_c
P(Y=c)\prod_{j=1}^{p}P(X_j=x_j\mid Y=c)
}
$$

Đây là công thức phân loại Naive Bayes.

### 2.1. “Có điều kiện” là phần quan trọng

Độc lập có điều kiện không có nghĩa các đặc trưng độc lập trong toàn bộ dữ liệu.

Ví dụ, từ “khuyến mãi” và “miễn phí” có thể xuất hiện cùng nhau nhiều hơn trong email spam. Trên toàn bộ tập email, hai từ có tương quan. Tuy nhiên, Naive Bayes giả định rằng khi đã biết email là spam (hoặc bình thường), sự xuất hiện của hai từ có thể được mô hình hóa độc lập.

Trong ký hiệu:

$$
P(X_1,X_2\mid Y=c)
=P(X_1\mid Y=c)P(X_2\mid Y=c).
$$

Đây là giả định về phân phối **bên trong từng lớp**, không phải trên phân phối trộn tất cả lớp.

### 2.2. Ví dụ về độc lập có điều kiện

Giả sử lớp email đã được xác định là spam. Mô hình ước lượng:

- P(free|spam)=0,7.
- P(offer|spam)=0,6.

Theo giả định độc lập có điều kiện:

$$
P(\text{free và offer}\mid spam)
=0,7\times0,6=0,42.
$$

Nếu hai từ thực tế thường được dùng cùng nhau trong cùng một mẫu quảng cáo, xác suất đồng xuất hiện có thể cao hơn hoặc thấp hơn 0,42. Khi đó giả định của mô hình bị vi phạm.

### 2.3. Vì sao gọi là “naive”?

Trong dữ liệu thực, đặc trưng thường phụ thuộc lẫn nhau:

- Hai từ đồng nghĩa hoặc thường xuất hiện trong cùng cụm từ.
- Diện tích nhà và số phòng ngủ có tương quan.
- Nhiệt độ và độ ẩm có quan hệ theo thời tiết.
- Nhiều cột được tạo từ cùng một biến gốc.

Naive Bayes bỏ qua các phụ thuộc này để mô hình hóa likelihood đơn giản hơn. Đổi lại, số tham số cần ước lượng giảm đáng kể và mô hình có thể học ổn định ngay cả khi số chiều lớn.

## 3. Tính posterior và chọn lớp

Giả sử bài toán có hai lớp spam và normal. Một email có hai đặc trưng nhị phân:

- X1=1 nếu có từ “free”.
- X2=1 nếu có từ “offer”.

Mô hình đã học:

| Xác suất | Spam | Normal |
| --- | ---: | ---: |
| Prior | 0,4 | 0,6 |
| P(X1=1|Y) | 0,7 | 0,1 |
| P(X2=1|Y) | 0,6 | 0,2 |

Email có cả hai từ, tức X1=X2=1. Theo Naive Bayes:

$$
Score(spam)=0,4\times0,7\times0,6=0,168,
$$

$$
Score(normal)=0,6\times0,1\times0,2=0,012.
$$

Chuẩn hóa hai score:

$$
P(spam\mid x)
=\frac{0,168}{0,168+0,012}
=0,9333.
$$

$$
P(normal\mid x)=0,0667.
$$

Mô hình chọn spam theo MAP. Hai score ban đầu chưa phải posterior vì chưa chia cho tổng xác suất biên; sau khi chuẩn hóa chúng mới cộng lại thành 1.

### 3.1. Vai trò của prior

Nếu prior spam giảm từ 0,4 xuống 0,01 trong khi likelihood giữ nguyên, score spam cũng giảm tương ứng. Điều này cho thấy một email có nội dung giống spam vẫn có thể có posterior thấp hơn nếu spam cực kỳ hiếm trong quần thể.

Prior nên phản ánh phân phối lớp phù hợp với bối cảnh dự đoán. Nếu dữ liệu train được cân bằng nhân tạo bằng oversampling/undersampling, prior mặc định học từ dữ liệu đó có thể không khớp prevalence triển khai.

### 3.2. MAP không đồng nghĩa với mọi quyết định nghiệp vụ

MAP chọn lớp có posterior cao nhất, tương đương tối ưu lỗi 0–1 khi mọi loại dự đoán sai có cùng chi phí. Nếu false positive và false negative có chi phí khác nhau, cần dùng cost matrix hoặc threshold phù hợp thay vì mặc định chọn lớp có posterior lớn nhất.

## 4. Từ tích xác suất sang log-probability

Khi có hàng trăm hoặc hàng nghìn đặc trưng, tích nhiều xác suất nhỏ có thể bị máy tính làm tròn thành 0 (numerical underflow).

Thay vì tính trực tiếp:

$$
P(Y=c)\prod_{j=1}^{p}P(X_j=x_j\mid Y=c),
$$

ta lấy logarithm:

$$
\log P(Y=c)
+\sum_{j=1}^{p}\log P(X_j=x_j\mid Y=c).
$$

Vì logarithm là hàm tăng đơn điệu trên số dương, lớp có tích xác suất lớn nhất cũng là lớp có log-score lớn nhất:

$$
\boxed{
\hat y=\arg\max_c
\left[
\log P(Y=c)+
\sum_j\log P(X_j=x_j\mid Y=c)
\right]
}
$$

Ví dụ:

$$
0,001\times0,002\times0,005=10^{-8}.
$$

Trong log-space:

$$
\log(0,001)+\log(0,002)+\log(0,005)
=\log(10^{-8}).
$$

Ta cộng các log-probability thay vì nhân nhiều số rất nhỏ. Các thư viện Naive Bayes thường thực hiện phép tính theo cách này.

## 5. Smoothing: xử lý xác suất bằng 0

Một vấn đề khác xuất hiện khi một đặc trưng chưa từng thấy trong một lớp ở dữ liệu train.

Ví dụ, nếu từ “voucher” không xuất hiện trong email spam train:

$$
P(\text{voucher}\mid spam)=0.
$$

Khi nhân likelihood, chỉ một xác suất bằng 0 có thể làm toàn bộ score của lớp spam bằng 0, dù các đặc trưng khác ủng hộ spam mạnh.

### 5.1. Laplace smoothing

Với dữ liệu đếm rời rạc, cộng thêm một hằng số α vào mỗi số đếm:

$$
P(X_j=v\mid Y=c)
=\frac{N_{c,j,v}+\alpha}
{N_{c,j}+\alpha K_j},
$$

trong đó:

- N(c,j,v) là số lần quan sát giá trị v của đặc trưng j trong lớp c.
- N(c,j) là tổng số quan sát hợp lệ của đặc trưng j trong lớp c.
- K_j là số giá trị có thể có của đặc trưng j.
- α>0 là hệ số smoothing.

Khi α=1, đây là Laplace smoothing. Khi α dương nhưng khác 1, thường gọi chung là Lidstone smoothing.

### 5.2. Ví dụ smoothing

Một lớp có tổng cộng 8 token trong toàn bộ văn bản, trong đó token “voucher” xuất hiện 0 lần. Nếu xét từ vựng có 4 token và dùng α=1:

$$
P(\text{voucher}\mid c)
=\frac{0+1}{8+4}=\frac{1}{12}.
$$

Xác suất không còn bằng 0. Smoothing phân bổ một lượng xác suất cho những giá trị chưa quan sát được.

### 5.3. Chọn alpha

- α=0: không smoothing; có nguy cơ xác suất bằng 0.
- α=1: Laplace smoothing, đơn giản nhưng đôi khi quá mạnh.
- 0<α<1: smoothing nhẹ hơn.
- α lớn: phân phối được kéo mạnh hơn về gần đều.

Không có một α tối ưu cho mọi dữ liệu. Nên thử một dải giá trị trên validation/cross-validation và giữ test độc lập.

## 6. Các biến thể Naive Bayes

Naive Bayes là một họ mô hình. Cần chọn likelihood phù hợp với kiểu dữ liệu của từng đặc trưng.

| Biến thể | Kiểu đặc trưng phù hợp | Ý tưởng likelihood |
| --- | --- | --- |
| GaussianNB | Đặc trưng số liên tục | Phân phối Gaussian riêng theo lớp và đặc trưng |
| MultinomialNB | Số đếm/tần suất không âm | Phân phối multinomial trên các sự kiện |
| BernoulliNB | Đặc trưng nhị phân | Xác suất có/không xuất hiện |
| CategoricalNB | Đặc trưng danh mục rời rạc | Phân phối xác suất theo từng giá trị danh mục |
| ComplementNB | Thường dùng cho văn bản mất cân bằng | Ước lượng từ phần bù của từng lớp |

Không nên chọn biến thể chỉ dựa vào tên bài toán. Hãy xem dữ liệu đầu vào thực sự biểu diễn điều gì.

## 7. Gaussian Naive Bayes

GaussianNB phù hợp khi mỗi đặc trưng là số liên tục và likelihood theo lớp có thể xấp xỉ phân phối chuẩn.

Với đặc trưng j và lớp c:

$$
X_j\mid Y=c\sim
\mathcal N(\mu_{c,j},\sigma^2_{c,j}).
$$

Mật độ xác suất:

$$
P(x_j\mid c)=
\frac{1}{\sqrt{2\pi\sigma^2_{c,j}}}
\exp\left(
-\frac{(x_j-\mu_{c,j})^2}{2\sigma^2_{c,j}}
\right).
$$

Theo giả định độc lập có điều kiện:

$$
P(x\mid c)=\prod_{j=1}^{p}P(x_j\mid c).
$$

Mỗi lớp có trung bình và phương sai riêng cho từng đặc trưng.

### 7.1. Ví dụ

Giả sử cần phân loại hoa thành hai lớp dựa trên chiều dài cánh hoa và chiều rộng cánh hoa. GaussianNB ước lượng mean và variance của từng chiều trong từng lớp, rồi nhân mật độ Gaussian với prior lớp để tính posterior.

Nếu chiều dài và chiều rộng cánh hoa tương quan mạnh trong từng lớp, giả định độc lập có điều kiện có thể không đúng. Tuy nhiên, mô hình vẫn có thể hữu ích nếu mục tiêu là baseline nhanh hoặc dữ liệu đủ phân tách.

### 7.2. Ưu điểm và giới hạn

Ưu điểm:

- Xử lý trực tiếp đặc trưng số liên tục.
- Huấn luyện nhanh, số tham số nhỏ.
- Có thể hoạt động tốt với dữ liệu ít mẫu.

Giới hạn:

- Mỗi likelihood đơn biến giả định Gaussian.
- Phương sai rất nhỏ có thể gây số học không ổn định; thư viện dùng cơ chế variance smoothing.
- Đặc trưng tương quan có thể làm posterior quá tự tin.
- Phân phối nhiều đỉnh hoặc lệch mạnh có thể không phù hợp Gaussian.

## 8. Multinomial Naive Bayes

MultinomialNB thường dùng cho dữ liệu văn bản dạng bag-of-words, trong đó mỗi cột biểu diễn số lần một từ hoặc token xuất hiện trong tài liệu.

Gọi N(c,j) là tổng số lần token j xuất hiện trong tất cả tài liệu của lớp c. Với vocabulary có V token và smoothing α:

$$
P(w_j\mid c)=
\frac{N(c,j)+\alpha}
{\sum_{k=1}^{V}N(c,k)+\alpha V}.
$$

Mô hình xem các lần xuất hiện token là những lần rút độc lập theo phân phối từ của lớp; vector đếm có likelihood Multinomial. Với vector đếm x=(x1,...,xV):

$$
P(x\mid c)\propto
\prod_{j=1}^{V}P(w_j\mid c)^{x_j}.
$$

Hệ số multinomial chỉ phụ thuộc vector đếm và độ dài tài liệu, không phụ thuộc lớp c nên có thể bỏ khi so sánh lớp.

### 8.1. Ví dụ tính bằng tay

Giả sử từ vựng gồm ba token `free`, `meeting`, `offer`. Trong tập train:

| Token count | Spam | Normal |
| --- | ---: | ---: |
| free | 6 | 1 |
| meeting | 1 | 5 |
| offer | 3 | 1 |
| Tổng token | 10 | 7 |

Giả sử số tài liệu của hai lớp bằng nhau nên prior đều bằng 0,5. Dùng α=1 và V=3:

$$
P(free\mid spam)=\frac{6+1}{10+3}=\frac{7}{13},
$$

$$
P(offer\mid spam)=\frac{3+1}{10+3}=\frac{4}{13}.
$$

Với lớp normal:

$$
P(free\mid normal)=\frac{1+1}{7+3}=\frac{2}{10},
$$

$$
P(offer\mid normal)=\frac{1+1}{7+3}=\frac{2}{10}.
$$

Email mới có một token free và một token offer. Bỏ qua hệ số multinomial chung cho hai lớp:

$$
Score(spam)=0,5\times\frac{7}{13}\times\frac{4}{13}
\approx0,08284,
$$

$$
Score(normal)=0,5\times\frac{2}{10}\times\frac{2}{10}
=0,02.
$$

Posterior spam sau chuẩn hóa:

$$
P(spam\mid x)
=\frac{0,08284}{0,08284+0,02}
\approx0,8055.
$$

Mô hình chọn spam. Đây là phép tính minh họa cho giả định bag-of-words và độc lập; nó không mô hình hóa thứ tự từ hoặc ngữ cảnh câu.

### 8.2. Count và TF-IDF

CountVectorizer tạo số đếm token, phù hợp trực tiếp với cách diễn giải MultinomialNB. TF-IDF tạo trọng số không âm thay vì số lần xuất hiện nguyên; MultinomialNB thường vẫn dùng được như một biểu diễn có trọng số, nhưng diễn giải generative như số lần rút token không còn chính xác theo nghĩa ban đầu.

Nếu dùng TF-IDF, hãy xem đây là lựa chọn thực nghiệm và so sánh với count features bằng validation.

## 9. Bernoulli Naive Bayes

BernoulliNB phù hợp khi mỗi đặc trưng chỉ cho biết sự kiện có xuất hiện hay không:

- 1: từ xuất hiện trong tài liệu.
- 0: từ không xuất hiện trong tài liệu.

Với đặc trưng j và lớp c, gọi theta(c,j)=P(X_j=1|Y=c). Khi đó:

$$
P(x\mid c)=
\prod_{j=1}^{p}
\theta_{c,j}^{x_j}
(1-\theta_{c,j})^{1-x_j}.
$$

Với smoothing α và N_c tài liệu trong lớp c:

$$
\theta_{c,j}=
\frac{N^{(1)}_{c,j}+\alpha}{N_c+2\alpha},
$$

trong đó N(1)(c,j) là số tài liệu lớp c có đặc trưng j xuất hiện.

### 9.1. Vì sao Bernoulli khác Multinomial?

MultinomialNB quan tâm số lần token xuất hiện. BernoulliNB quan tâm token có xuất hiện hay không và mô hình hóa cả sự vắng mặt.

Ví dụ:

- Email A có từ free xuất hiện 1 lần.
- Email B có từ free xuất hiện 12 lần.

Sau khi chuyển thành nhị phân, cả hai đều có X_free=1 trong BernoulliNB. MultinomialNB vẫn phân biệt số lần xuất hiện.

Sự vắng mặt cũng có thể mang thông tin. Nếu một từ thường xuất hiện trong lớp spam nhưng không xuất hiện trong email mới, BernoulliNB ghi nhận xác suất của sự kiện vắng mặt.

## 10. Categorical Naive Bayes

CategoricalNB dành cho dữ liệu mà mỗi cột là một biến danh mục rời rạc, ví dụ:

- Màu sắc: đỏ, xanh, vàng.
- Loại hợp đồng: ngắn hạn, dài hạn.
- Kênh giao dịch: cửa hàng, web, ứng dụng.

Với đặc trưng j có K_j giá trị, xác suất:

$$
P(X_j=v\mid Y=c)=
\frac{N_{c,j,v}+\alpha}
{N_{c,j}+\alpha K_j}.
$$

Mỗi cột có thể có số mức khác nhau. Mã hóa số nguyên chỉ là cách biểu diễn các mức cho thuật toán; CategoricalNB không xem khoảng cách giữa mã 0, 1 và 2 như một khoảng cách số học.

Trong scikit-learn, CategoricalNB nhận mỗi cột dưới dạng mã số nguyên không âm, với các mã đại diện cho các mức danh mục. Không chuẩn hóa các mã này như biến liên tục.

### 10.1. Xử lý giá trị chưa thấy

Một mức danh mục chưa xuất hiện trong train không có likelihood được học từ dữ liệu. Cần định nghĩa schema, xử lý unknown category và kiểm tra hành vi khi inference. Smoothing có thể cấp xác suất cho các mức đã nằm trong không gian giá trị khai báo, nhưng không tự tạo ra một danh mục mới không được mô hình biết.

Ví dụ, nếu toàn bộ cột đầu vào đều là danh mục, có thể mã hóa mỗi cột thành mã nguyên rồi đưa vào CategoricalNB:

```python
import numpy as np
from sklearn.naive_bayes import CategoricalNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder

categorical_model = Pipeline([
    ("encode", OrdinalEncoder(dtype=np.int64)),
    ("classifier", CategoricalNB(alpha=1.0)),
])

categorical_model.fit(X_train_categories, y_train)
```

OrdinalEncoder ở đây chỉ gán mã cho các mức trong từng cột. Nếu dữ liệu mới có mức chưa thấy, cần định nghĩa một mức unknown trong schema và ánh xạ nó thành mã hợp lệ trước khi dự đoán; không đưa mã âm vào CategoricalNB.

## 11. So sánh các biến thể và chọn mô hình

| Đặc điểm dữ liệu | Biến thể nên thử đầu tiên | Lưu ý |
| --- | --- | --- |
| Số đo liên tục | GaussianNB | Kiểm tra hình dạng phân phối theo lớp |
| Số đếm token | MultinomialNB | Đầu vào không âm |
| Có/không xuất hiện | BernoulliNB | Sự vắng mặt cũng được mô hình hóa |
| Danh mục rời rạc | CategoricalNB | Khai báo số mức cho từng cột |
| Văn bản mất cân bằng | ComplementNB | So sánh thực nghiệm với MultinomialNB |

Với dữ liệu hỗn hợp có cả số liên tục, số đếm và danh mục, không nên ép mọi cột vào một biến thể NB duy nhất nếu likelihood không phù hợp. Có thể xây dựng mô hình lai có likelihood riêng theo từng nhóm đặc trưng, hoặc dùng một thuật toán khác hỗ trợ dữ liệu hỗn hợp.

## 12. Đặc trưng tương quan làm ảnh hưởng Naive Bayes ra sao?

Khi hai đặc trưng tương quan có điều kiện trong một lớp, Naive Bayes nhân likelihood của cả hai như thể chúng cung cấp hai mảnh bằng chứng độc lập. Mô hình có thể **đếm lặp cùng một tín hiệu**.

Ví dụ, các từ “mua ngay” và “đặt hàng” có thể thường cùng xuất hiện trong spam. Nếu cả hai xuất hiện, mô hình nhân hai likelihood cao và có thể đẩy posterior lên quá mạnh.

### 12.1. Tác động thường gặp

- Posterior có thể quá tự tin (quá gần 0 hoặc 1).
- Xác suất dự đoán có thể calibration kém.
- Thêm nhiều bản sao hoặc biến gần trùng có thể làm thay đổi score mạnh.
- Một số bài toán vẫn giữ được độ chính xác phân loại tốt dù giả định bị vi phạm.

Giả định độc lập có điều kiện không phải điều kiện bắt buộc để thuật toán chạy. Nó là giả định của mô hình xác suất; khi sai, likelihood chung được xấp xỉ sai nhưng thứ tự posterior đôi khi vẫn hữu ích cho phân loại.

### 12.2. Ví dụ đếm lặp bằng chứng

Giả sử hai đặc trưng A và B gần như là bản sao. Trong lớp spam:

$$
P(A=1\mid spam)=0,8,\qquad
P(B=1\mid spam)=0,8.
$$

Trong lớp normal:

$$
P(A=1\mid normal)=0,2,\qquad
P(B=1\mid normal)=0,2.
$$

Khi A=B=1, Naive Bayes nhân likelihood:

$$
P(A=1,B=1\mid spam)\approx0,8^2=0,64,
$$

$$
P(A=1,B=1\mid normal)\approx0,2^2=0,04.
$$

Likelihood ratio là 16. Nhưng nếu B chỉ là bản sao của A, bằng chứng quan sát thực tế có thể chỉ tương đương một tín hiệu, với likelihood ratio gần 4. Naive Bayes đã khuếch đại bằng chứng vì giả định độc lập không đúng.

### 12.3. Có nên loại mọi đặc trưng tương quan?

Không. Tương quan cao không tự động khiến một biến vô dụng:

- Hai biến có thể tương quan nhưng mỗi biến vẫn bổ sung thông tin ở một số vùng.
- Một số phụ thuộc có thể không ảnh hưởng đáng kể đến quyết định cuối.
- Loại biến có thể làm mất tín hiệu hoặc giảm hiệu năng.

Có thể thử loại bớt biến trùng lặp, gộp nhóm đặc trưng, chọn biến theo validation hoặc so sánh mô hình khác. Quyết định phải dựa trên hiệu năng ngoài mẫu và mục tiêu xác suất/phân loại.

## 13. Ưu điểm, giới hạn và cách đánh giá

### 13.1. Ưu điểm

- Huấn luyện và dự đoán nhanh.
- Ít tham số hơn nhiều mô hình phức tạp.
- Hoạt động tốt với số chiều lớn, đặc biệt trong phân loại văn bản.
- Hỗ trợ nhiều kiểu likelihood qua các biến thể.
- Có thể xử lý dữ liệu ít mẫu và tạo baseline mạnh.

### 13.2. Giới hạn

- Giả định độc lập có điều kiện thường không đúng hoàn toàn.
- Chất lượng xác suất có thể kém dù nhãn dự đoán tốt.
- GaussianNB phụ thuộc giả định Gaussian đơn biến.
- MultinomialNB cần đặc trưng không âm và phù hợp kiểu đếm/tần suất.
- Cách mã hóa, smoothing và prior ảnh hưởng kết quả.
- Mô hình cơ bản không tự học tương tác phức tạp giữa đặc trưng.

### 13.3. Đánh giá nên gồm những gì?

Với phân loại:

- Confusion matrix.
- Precision, recall, F1 theo từng lớp.
- Accuracy nếu phân phối lớp không khiến chỉ số gây hiểu nhầm.
- ROC AUC hoặc PR AUC khi phù hợp.

Nếu cần dùng posterior như xác suất:

- Calibration curve/reliability diagram.
- Brier score.
- Log loss.
- Kiểm tra calibration theo thời gian và nhóm dữ liệu.

Nếu mục tiêu có chi phí FP/FN khác nhau, chọn threshold theo cost matrix trên validation. Không mặc định threshold 0,5 là tối ưu.

## 14. Thực hành scikit-learn với văn bản

Ví dụ sau xây dựng MultinomialNB cho phân loại email. Giả sử đã có:

- `texts`: danh sách nội dung email.
- `labels`: nhãn 0 = normal, 1 = spam.

### 14.1. Chia dữ liệu và tạo pipeline

```python
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

X_train, X_test, y_train, y_test = train_test_split(
    texts,
    labels,
    test_size=0.2,
    stratify=labels,
    random_state=42,
)

model = Pipeline([
    ("vectorizer", CountVectorizer(
        lowercase=True,
        ngram_range=(1, 1),
        min_df=2,
    )),
    ("classifier", MultinomialNB(alpha=1.0)),
])

model.fit(X_train, y_train)
```

CountVectorizer học vocabulary từ train trong pipeline. Test chỉ được transform bằng vocabulary đã học, tránh để từ vựng của test tham gia xây dựng đặc trưng.

### 14.2. Tìm alpha bằng cross-validation

```python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=model,
    param_grid={
        "vectorizer__ngram_range": [(1, 1), (1, 2)],
        "classifier__alpha": [0.01, 0.1, 0.5, 1.0, 2.0],
    },
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)
print("Best parameters:", search.best_params_)
print("Best CV F1:", search.best_score_)
```

Vocabulary, n-gram và tham số smoothing đều được học/chọn trong CV. Không dùng test để chọn alpha rồi báo F1 trên chính test như đánh giá độc lập.

### 14.3. Đánh giá trên test

```python
from sklearn.metrics import classification_report, confusion_matrix

best_model = search.best_estimator_
test_prediction = best_model.predict(X_test)
test_probability = best_model.predict_proba(X_test)

print(confusion_matrix(y_test, test_prediction))
print(classification_report(y_test, test_prediction))
```

`predict_proba` trả xác suất theo thứ tự lớp trong `best_model.classes_`. Khi cần lấy xác suất spam, hãy tìm đúng vị trí của nhãn 1 thay vì mặc định cột thứ hai trong mọi bài toán đa lớp.

### 14.4. So sánh MultinomialNB và BernoulliNB

Nếu muốn mô hình hóa sự có/không xuất hiện của từ, dùng BernoulliNB và vectorizer nhị phân:

```python
from sklearn.naive_bayes import BernoulliNB

bernoulli_model = Pipeline([
    ("vectorizer", CountVectorizer(
        lowercase=True,
        binary=True,
        min_df=2,
    )),
    ("classifier", BernoulliNB(alpha=1.0)),
])

bernoulli_model.fit(X_train, y_train)
```

Hai mô hình cần được so sánh bằng cùng cách chia dữ liệu và metric. MultinomialNB quan tâm số lần token xuất hiện; BernoulliNB quan tâm token có xuất hiện hay không và cả thông tin vắng mặt.

### 14.5. GaussianNB với dữ liệu số

Với dữ liệu số liên tục, có thể thử:

```python
from sklearn.impute import SimpleImputer
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline

gaussian_model = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("classifier", GaussianNB()),
])

gaussian_model.fit(X_train_numeric, y_train)
```

GaussianNB ước lượng mean/variance riêng theo lớp và đặc trưng. StandardScaler thường không bắt buộc để mô hình này hoạt động; biến đổi affine từng cột không làm thay đổi thứ tự likelihood giữa các lớp nếu tham số được ước lượng nhất quán. Hãy ưu tiên kiểm tra phân phối và cách xử lý ngoại lệ hơn là scale theo thói quen.

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Bayes rule.** Một lớp có prior 0,3; likelihood của quan sát x trong lớp đó là 0,8. Lớp còn lại có prior 0,7 và likelihood là 0,2. Tính posterior của lớp thứ nhất.

**Bài 2 — Độc lập có điều kiện.** Trong lớp spam, P(A=1|spam)=0,6 và P(B=1|spam)=0,5. Theo giả định Naive Bayes, P(A=1,B=1|spam) bằng bao nhiêu?

**Bài 3 — Conditional khác unconditional.** Vì sao hai từ có thể tương quan trên toàn bộ tập email nhưng vẫn được Naive Bayes giả định độc lập có điều kiện theo lớp?

**Bài 4 — MAP.** Prior spam=0,1, likelihood của email theo spam=0,8; prior normal=0,9, likelihood theo normal=0,05. Lớp nào có MAP score lớn hơn? Chuẩn hóa posterior spam.

**Bài 5 — Multinomial smoothing.** Một lớp có tổng 20 token, từ vựng có 4 từ. Token A xuất hiện 3 lần. Với alpha=1, tính P(A|class).

**Bài 6 — Multinomial hay Bernoulli?** Hai email có cùng một từ xuất hiện lần lượt 1 lần và 10 lần. Mô hình nào phân biệt số lần xuất hiện? Mô hình nào chỉ ghi nhận có/không?

**Bài 7 — GaussianNB.** Nêu hai tham số mà GaussianNB cần ước lượng cho mỗi đặc trưng trong mỗi lớp. Nếu hai đặc trưng tương quan mạnh trong một lớp, giả định nào bị ảnh hưởng?

**Bài 8 — Đếm lặp bằng chứng.** Hai đặc trưng gần như bản sao có thể khiến Naive Bayes quá tự tin như thế nào? Nêu một cách kiểm tra hoặc xử lý.

**Bài 9 — Chọn biến thể.** Ghép từng kiểu dữ liệu với biến thể phù hợp: (a) chiều cao và cân nặng; (b) số lần mỗi từ xuất hiện; (c) từ có/không xuất hiện; (d) màu sắc và loại hợp đồng.

### Tự đối chiếu đáp án

1. Posterior = \(0,3\times0,8/(0,3\times0,8+0,7\times0,2)=0,24/0,38\approx0,6316\).
2. Theo độc lập có điều kiện: \(0,6\times0,5=0,3\).
3. Phân phối trộn nhiều lớp có thể tạo tương quan giữa các từ. Naive Bayes chỉ giả định độc lập khi đã cố định lớp, tức trong từng phân phối có điều kiện.
4. Spam score = 0,1×0,8=0,08. Normal score = 0,9×0,05=0,045. Posterior spam = 0,08/(0,08+0,045) = **0,64**; chọn spam.
5. \(P(A|class)=(3+1)/(20+4)=4/24\approx0,1667\).
6. MultinomialNB phân biệt số lần xuất hiện; BernoulliNB chuyển thành có/không nên cả hai email đều có giá trị 1 cho từ đó.
7. Mean \(\mu_{c,j}\) và variance \(\sigma^2_{c,j}\). Hai đặc trưng tương quan trong lớp vi phạm giả định độc lập có điều kiện.
8. Mô hình nhân likelihood của hai biến như hai bằng chứng riêng dù chúng gần trùng nhau, làm likelihood ratio bị khuếch đại. Có thể kiểm tra tương quan theo lớp, loại/gộp biến dư thừa hoặc so sánh calibration trên validation.
9. (a) GaussianNB; (b) MultinomialNB; (c) BernoulliNB; (d) CategoricalNB.

## Ghi nhớ

Naive Bayes dùng định lý Bayes để kết hợp prior và likelihood, rồi chọn lớp có posterior lớn nhất. Giả định cốt lõi là các đặc trưng độc lập **có điều kiện theo lớp**, nhờ đó likelihood chung được phân rã thành tích các likelihood đơn biến. GaussianNB phù hợp dữ liệu liên tục gần Gaussian; MultinomialNB phù hợp số đếm; BernoulliNB phù hợp có/không; CategoricalNB phù hợp danh mục rời rạc. Smoothing xử lý số đếm bằng 0, log-probability tránh underflow. Đặc trưng tương quan có thể khiến mô hình đếm lặp bằng chứng và posterior quá tự tin, vì vậy cần đánh giá cả chất lượng phân loại lẫn calibration trên dữ liệu chưa thấy.
