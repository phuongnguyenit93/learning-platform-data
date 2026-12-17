# Phân loại đa lớp bằng softmax hoặc one-vs-rest

## Mục tiêu học tập

Trong chương **Phân loại tuyến tính** của module **AI_MACHINE_LEARNING**, nhiều bài toán có nhiều hơn hai nhãn loại trừ lẫn nhau: phân loại email vào một chủ đề, nhận diện loại lỗi thiết bị, phân loại loài hoa hoặc xác định nhóm yêu cầu hỗ trợ. Hai cách xây dựng bộ phân loại tuyến tính đa lớp phổ biến là **softmax (multinomial logistic regression)** và **one-vs-rest (OvR)**.

Sau bài học, bạn có thể:

1. Biểu diễn bộ phân loại tuyến tính đa lớp bằng điểm số cho từng lớp.
2. Giải thích cách **softmax** chuyển điểm số thành phân phối xác suất trên các lớp và chọn lớp dự đoán.
3. Hiểu hàm mất mát cross-entropy và vai trò của regularization.
4. Xây dựng **one-vs-rest** bằng cách huấn luyện một bộ phân loại nhị phân cho mỗi lớp, phân biệt score, xác suất và threshold.
5. So sánh softmax và OvR về cách huấn luyện, vùng quyết định, đầu ra xác suất, khả năng mở rộng và tình huống sử dụng.
6. Xử lý mất cân bằng lớp, dữ liệu chưa từng thấy, chọn ngưỡng và hiệu chỉnh xác suất.
7. Đánh giá mô hình đa lớp bằng confusion matrix, precision, recall, F1 theo lớp, macro/weighted average và log loss.
8. Dùng scikit-learn để huấn luyện, so sánh hai phương pháp trên cùng cách chia dữ liệu và diễn giải kết quả có trách nhiệm.

**Phạm vi bài học:** mỗi quan sát thuộc đúng **một** lớp trong số $K$ lớp. Đây là phân loại đa lớp (*multiclass classification*), khác với phân loại đa nhãn (*multilabel classification*) nơi một quan sát có thể đồng thời mang nhiều nhãn.

## 1. Bài toán phân loại đa lớp

### 1.1. Từ hai lớp đến nhiều lớp

Trong phân loại nhị phân, mô hình quyết định giữa hai lớp, ví dụ email spam/không spam hoặc giao dịch gian lận/hợp lệ. Trong phân loại đa lớp, một quan sát được gán vào **một trong nhiều lớp**.

Gọi tập nhãn là:

\[
\mathcal C=\{1,2,\ldots,K\},\qquad K\ge3.
\]

Với vector đặc trưng $\mathbf x\in\mathbb R^p$, mô hình cần dự đoán:

\[
\hat y\in\mathcal C.
\]

Nhãn thật $y$ chỉ nhận một giá trị trong tập lớp. Nếu một phiếu có thể đồng thời thuộc cả «thanh toán» và «tài khoản», bài toán là đa nhãn; cách huấn luyện và đánh giá cần được xác định khác.

### 1.2. Ví dụ minh họa

Giả sử hệ thống phân loại yêu cầu hỗ trợ thành bốn lớp:

| Mã lớp | Tên lớp | Ví dụ nội dung |
| --- | --- | --- |
| 1 | Tài khoản | Không đăng nhập được, quên mật khẩu |
| 2 | Thanh toán | Thanh toán thất bại, hóa đơn |
| 3 | Giao hàng | Theo dõi đơn, giao chậm |
| 4 | Kỹ thuật | Lỗi ứng dụng, trang không tải |

Mỗi yêu cầu đã được gán một nhãn chính. Mô hình nhận vector đặc trưng được tạo từ nội dung và metadata, sau đó dự đoán một trong bốn lớp.

Một bộ phân loại tuyến tính tạo một điểm số cho mỗi lớp:

\[
s_k(\mathbf x)=\mathbf w_k^\top\mathbf x+b_k.
\]

Trong đó $\mathbf w_k$ là vector hệ số của lớp $k$, $b_k$ là intercept và $s_k(\mathbf x)$ là điểm số của quan sát $\mathbf x$ đối với lớp $k$.

Điểm số lớn hơn thể hiện mô hình nghiêng về lớp đó. Điểm số chưa phải xác suất; softmax có thể biến chúng thành xác suất, còn OvR có thể dùng score hoặc đầu ra của các bộ phân loại nhị phân.

### 1.3. Vì sao không dùng hồi quy tuyến tính thông thường?

Có thể mã hóa nhãn 1, 2, 3, 4 thành số rồi hồi quy, nhưng điều đó tạo ra thứ tự và khoảng cách giả. Lớp «thanh toán» có mã 2 không có nghĩa gần «tài khoản» mã 1 hơn «kỹ thuật» mã 4 theo một đại lượng liên tục.

Bài toán phân loại cần hàm quyết định phù hợp với nhãn rời rạc. Softmax và OvR đều xây dựng quyết định từ các hàm tuyến tính, nhưng cách phối hợp các lớp khác nhau.

## 2. Bộ phân loại tuyến tính đa lớp

### 2.1. Điểm số tuyến tính cho từng lớp

Với $K$ lớp, mô hình có $K$ hàm điểm số:

\[
s_1(\mathbf x)=\mathbf w_1^\top\mathbf x+b_1,\quad
s_2(\mathbf x)=\mathbf w_2^\top\mathbf x+b_2,\quad\ldots
\]

\[
s_K(\mathbf x)=\mathbf w_K^\top\mathbf x+b_K.
\]

Một quy tắc dự đoán tự nhiên là chọn lớp có điểm số lớn nhất:

\[
\hat y=\arg\max_{k\in\{1,\ldots,K\}}s_k(\mathbf x).
\]

Ranh giới giữa lớp $a$ và lớp $b$ là nơi hai điểm số bằng nhau:

\[
(\mathbf w_a-\mathbf w_b)^\top\mathbf x
+(b_a-b_b)=0.
\]

Đây là một siêu phẳng trong không gian đặc trưng. Vì vậy, mô hình có ranh giới quyết định tuyến tính theo các đặc trưng đầu vào. Nếu các lớp có hình dạng phức tạp, có thể cần thêm đặc trưng, biến đổi, tương tác hoặc mô hình phi tuyến.

### 2.2. Tuyến tính ở đâu?

«Tuyến tính» nói về **điểm số trước biến đổi**:

\[
s_k(\mathbf x)=\mathbf w_k^\top\mathbf x+b_k.
\]

Sau đó, softmax áp dụng hàm mũ và chuẩn hóa, nên xác suất là hàm phi tuyến của $\mathbf x$. Tuy vậy, ranh giới giữa hai lớp vẫn tuyến tính vì:

\[
P(Y=a\mid\mathbf x)=P(Y=b\mid\mathbf x)
\iff s_a(\mathbf x)=s_b(\mathbf x).
\]

Tương tự, OvR kết hợp các bộ phân loại nhị phân có điểm số tuyến tính. Việc chọn lớp cao nhất tạo các vùng quyết định từ những ranh giới đó.

## 3. Softmax: một mô hình chung cho mọi lớp

### 3.1. Công thức softmax

Softmax chuyển $K$ điểm số thành $K$ giá trị không âm có tổng bằng 1:

\[
P(Y=k\mid\mathbf x)
=\frac{\exp(s_k(\mathbf x))}
{\sum_{j=1}^{K}\exp(s_j(\mathbf x))}.
\]

Ký hiệu xác suất dự đoán cho lớp $k$ là $p_k$. Khi đó:

\[
0\le p_k\le1,\qquad \sum_{k=1}^{K}p_k=1.
\]

Ví dụ, nếu điểm số của một yêu cầu hỗ trợ là:

\[
\mathbf s=[2{,}0,\;1{,}0,\;0{,}5,\;-0{,}5],
\]

softmax chuyển chúng thành một phân phối xác suất. Lớp có score lớn nhất cũng có xác suất lớn nhất; mô hình chọn lớp đó theo quy tắc argmax.

Không cần tính hàm mũ trực tiếp với các score lớn trong triển khai số. Có thể trừ đi score lớn nhất trước khi exponentiate vì phép chuẩn hóa không thay đổi:

\[
p_k=
\frac{\exp(s_k-m)}
{\sum_j\exp(s_j-m)},
\qquad m=\max_j s_j.
\]

Đây là cách tính ổn định số thường được dùng trong các thư viện.

### 3.2. Softmax và multinomial logistic regression

Khi các điểm số tuyến tính được đưa qua softmax, ta có mô hình **multinomial logistic regression** (hồi quy logistic đa thức).

Với hai lớp, logistic regression có thể được biểu diễn bằng sigmoid của một logit. Với nhiều lớp, softmax là phần mở rộng tạo phân phối trên toàn bộ các lớp cùng lúc.

Các lớp được **học trong cùng một bài toán tối ưu**. Thay đổi tham số của một lớp ảnh hưởng đến phân phối xác suất chung, vì mẫu số softmax chứa score của tất cả lớp.

### 3.3. Ví dụ tính xác suất

Giả sử ba lớp có score:

\[
s_1=2,\qquad s_2=1,\qquad s_3=0.
\]

Khi đó:

\[
p_1=\frac{e^2}{e^2+e^1+e^0}\approx0{,}665,
\]

\[
p_2=\frac{e^1}{e^2+e^1+e^0}\approx0{,}245,
\qquad
p_3=\frac{e^0}{e^2+e^1+e^0}\approx0{,}090.
\]

Tổng xấp xỉ bằng 1. Mô hình dự đoán lớp 1 vì có xác suất lớn nhất.

Các con số này thể hiện **độ tin cậy theo mô hình**. Nếu mô hình chưa được hiệu chỉnh tốt, dự đoán 0,665 không có nghĩa rằng chính xác 66,5% trong mọi nhóm quan sát có cùng xác suất dự đoán.

### 3.4. Hàm mất mát cross-entropy

Với nhãn đúng $y_i$, cross-entropy của một quan sát là:

\[
\ell_i=-\log p_{i,y_i}.
\]

Với $n$ quan sát:

\[
L=-\frac1n\sum_{i=1}^{n}\log p_{i,y_i}.
\]

Một cách viết dùng one-hot label $\mathbf y_i$ là:

\[
\ell_i=-\sum_{k=1}^{K}y_{ik}\log p_{ik},
\]

trong đó $y_{ik}=1$ nếu quan sát $i$ thuộc lớp $k$, ngược lại bằng 0.

Cross-entropy phạt mạnh khi mô hình gán xác suất thấp cho lớp đúng. Mô hình gán 0,9 cho lớp đúng có loss nhỏ hơn mô hình gán 0,1. Accuracy chỉ kiểm tra nhãn dự đoán có đúng hay không, nên hai mô hình có cùng accuracy vẫn có thể khác nhau đáng kể về log loss.

### 3.5. Regularization

Mô hình thường thêm penalty để hạn chế hệ số quá lớn:

\[
L_{\mathrm{reg}}
=
-\frac1n\sum_{i=1}^{n}\log p_{i,y_i}
+\lambda\sum_{k=1}^{K}\|\mathbf w_k\|_2^2.
\]

Đây là dạng minh họa L2; một số thư viện dùng hệ số và quy ước chuẩn hóa loss khác nhau. Intercept thường không bị phạt theo mặc định ở nhiều triển khai.

Regularization giúp kiểm soát độ phức tạp, đặc biệt khi có nhiều đặc trưng hoặc đặc trưng tương quan. Penalty quá mạnh có thể làm mô hình underfit; quá yếu có thể khiến mô hình học quá sát dữ liệu train.

Trong scikit-learn, tham số **C** thường là nghịch đảo cường độ regularization: C nhỏ hơn tương ứng regularization mạnh hơn. Nên chọn C trên validation hoặc cross-validation phù hợp, không dựa trên test cuối.

### 3.6. Diễn giải xác suất softmax

Softmax có một phân phối xác suất chung nên thuận tiện khi cần xếp hạng các lớp, tính log loss, xác định mức không chắc chắn tương đối hoặc áp dụng quy tắc quyết định có chi phí khác nhau.

Tuy nhiên, softmax **không tự bảo đảm calibration**. Nếu dự đoán 0,8, tần suất đúng trong nhóm dự đoán 0,8 có thể khác 80%. Cần đánh giá calibration trên dữ liệu phù hợp và hiệu chỉnh khi mục tiêu nghiệp vụ yêu cầu.

## 4. One-vs-rest: một bộ phân loại nhị phân cho mỗi lớp

### 4.1. Ý tưởng

One-vs-rest (OvR), còn gọi one-vs-all, xây dựng $K$ bài toán nhị phân:

- Bộ phân loại 1: lớp 1 so với tất cả lớp còn lại.
- Bộ phân loại 2: lớp 2 so với tất cả lớp còn lại.
- ...
- Bộ phân loại K: lớp K so với tất cả lớp còn lại.

Với mỗi lớp $k$, nhãn nhị phân là:

\[
z_{ik}=
\begin{cases}
1 & \text{nếu } y_i=k,\\
0 & \text{nếu } y_i\ne k.
\end{cases}
\]

Mỗi bộ phân loại học một score:

\[
f_k(\mathbf x)=\mathbf w_k^\top\mathbf x+b_k.
\]

Khi dự đoán một nhãn duy nhất, cách kết hợp phổ biến là:

\[
\hat y=\arg\max_k f_k(\mathbf x).
\]

Mỗi bộ phân loại được huấn luyện riêng theo bài toán nhị phân của nó. Thuật toán cơ sở có thể là logistic regression, linear SVM hoặc một bộ phân loại nhị phân khác.

### 4.2. Ví dụ tạo nhãn nhị phân

Giả sử có bốn lớp tài khoản, thanh toán, giao hàng và kỹ thuật. Một yêu cầu có nhãn thật là «giao hàng».

| Bộ phân loại OvR | Nhãn cho yêu cầu này |
| --- | ---: |
| Tài khoản so với phần còn lại | 0 |
| Thanh toán so với phần còn lại | 0 |
| Giao hàng so với phần còn lại | 1 |
| Kỹ thuật so với phần còn lại | 0 |

Mỗi bộ phân loại học cách phân biệt một lớp mục tiêu với tập hợp các lớp khác. Một quan sát của lớp giao hàng sẽ là positive trong bộ giao hàng và negative trong ba bộ còn lại.

### 4.3. Kết hợp điểm số

Giả sử bốn bộ phân loại trả về score:

| Lớp | Score OvR |
| --- | ---: |
| Tài khoản | -0,4 |
| Thanh toán | 0,2 |
| Giao hàng | 1,3 |
| Kỹ thuật | 0,7 |

Theo quy tắc argmax, mô hình chọn «giao hàng» vì 1,3 là score lớn nhất.

Các score này **không mặc nhiên là xác suất đa lớp** và không nhất thiết cộng lại thành 1. Mỗi mô hình nhị phân được huấn luyện độc lập nên có thể có thang điểm khác nhau.

### 4.4. Vấn đề nhiều lớp cùng dương hoặc không lớp nào dương

Nếu dùng threshold riêng cho từng bộ phân loại, có thể xảy ra:

- **Nhiều lớp dương:** nhiều bộ phân loại có xác suất/score vượt ngưỡng.
- **Không lớp nào dương:** không bộ phân loại nào vượt ngưỡng.

Trong phân loại đa lớp bắt buộc chọn một nhãn, argmax thường giải quyết bằng cách chọn score lớn nhất, ngay cả khi tất cả score đều dưới 0 hoặc xác suất nhị phân đều thấp. Nhưng khi hệ thống cần quyền **từ chối dự đoán** hoặc chuyển người xử lý, cần thêm quy tắc confidence/threshold được thiết kế và đánh giá riêng.

Nếu bài toán thực tế cho phép nhiều nhãn cùng đúng, không nên ép argmax. Khi đó cần dùng thiết kế multi-label với ngưỡng riêng, cách đánh giá và quy trình gán nhãn tương ứng.

### 4.5. Score, xác suất và calibration của OvR

Nếu mỗi bộ phân loại là logistic regression, nó có thể trả xác suất nhị phân:

\[
q_k(\mathbf x)=P(Y=k\mid\mathbf x;\text{bộ }k\text{ so với rest}).
\]

Do các bộ được fit độc lập, nói chung:

\[
\sum_{k=1}^{K}q_k(\mathbf x)\ne1.
\]

Vì vậy, không thể mặc định đọc $q_k$ như các xác suất thuộc cùng một phân phối đa lớp. Một số thư viện có thể chuẩn hóa các xác suất OvR khi cung cấp API predict_proba; cần hiểu chính xác hành vi của estimator và kiểm tra calibration sau chuẩn hóa.

Nếu dùng linear SVM, decision_function thường trả score khoảng cách có dấu tới ranh giới, không phải xác suất. Muốn có xác suất, cần bước calibration riêng được fit trên dữ liệu phù hợp.

## 5. So sánh softmax và one-vs-rest

| Tiêu chí | Softmax / multinomial logistic | One-vs-rest |
| --- | --- | --- |
| Cách huấn luyện | Tối ưu một mô hình chung cho K lớp | Huấn luyện K mô hình nhị phân riêng |
| Mục tiêu | Cross-entropy đa lớp chung | Loss nhị phân cho từng lớp |
| Điểm số | K logits tương tác qua softmax | K score độc lập |
| Đầu ra xác suất | Một phân phối có tổng bằng 1 | Xác suất nhị phân riêng; không mặc nhiên cộng thành 1 |
| Quy tắc chọn lớp | Argmax xác suất/score | Thường argmax score; threshold nếu có chính sách riêng |
| Mất cân bằng | Có thể dùng class weights hoặc sampling | Mỗi bài toán positive-vs-rest có tỷ lệ lớp khác nhau; cần xem imbalance từng bộ |
| Tính linh hoạt | Phù hợp khi muốn mô hình xác suất đa lớp chung | Có thể dùng bất kỳ bộ phân loại nhị phân phù hợp |
| Mở rộng lớp mới | Cần huấn luyện lại mô hình đa lớp | Có thể thêm bộ phân loại mới, nhưng cần kiểm tra score và dữ liệu âm |
| Quan hệ giữa lớp | Được học đồng thời qua softmax denominator | Mỗi lớp được học độc lập so với phần còn lại |

### 5.1. Khi nào nên thử softmax?

Softmax thường là lựa chọn tự nhiên khi mỗi quan sát chỉ thuộc một lớp, muốn một mô hình chung tối ưu xác suất đa lớp, cần xác suất trên toàn bộ các lớp để tính log loss hoặc đưa vào quy tắc quyết định, và các lớp có thể được mô tả hợp lý bằng log-odds tuyến tính theo đặc trưng.

Softmax vẫn cần kiểm tra calibration, mất cân bằng và dạng ranh giới. Một phân phối có tổng bằng 1 không đồng nghĩa xác suất đã chính xác.

### 5.2. Khi nào nên thử OvR?

OvR hữu ích khi đã có một bộ phân loại nhị phân tốt và muốn mở rộng sang nhiều lớp; muốn mỗi lớp có mô hình, loss hoặc cấu hình riêng; cần dùng các bộ phân loại nhị phân không trực tiếp hỗ trợ softmax đa lớp; hoặc muốn thêm lớp bằng một bộ phân loại mới trong hệ thống có quy trình kiểm soát phù hợp.

Cần kiểm tra khả năng so sánh score giữa các bộ phân loại, tỷ lệ positive/negative và cách xử lý khi các bộ cùng dương hoặc cùng âm.

### 5.3. Không có phương pháp luôn thắng

Kết quả phụ thuộc vào số lượng và độ chồng lấn giữa các lớp, kích thước mẫu mỗi lớp, chất lượng nhãn và đặc trưng, mức mất cân bằng, bộ phân loại nhị phân dùng trong OvR, regularization, cách chia dữ liệu và mục tiêu đánh giá.

Nên so sánh trên **cùng một split**, cùng quy trình tiền xử lý và cùng cách chọn siêu tham số. Không kết luận phương pháp tốt hơn chỉ từ một ví dụ hoặc một chỉ số.

## 6. Ranh giới quyết định và hình học đa lớp

### 6.1. Softmax

Với lớp $a$ và $b$, ranh giới quyết định xảy ra khi:

\[
s_a(\mathbf x)=s_b(\mathbf x).
\]

Thay score tuyến tính vào:

\[
(\mathbf w_a-\mathbf w_b)^\top\mathbf x
+(b_a-b_b)=0.
\]

Do đó, từng cặp lớp có ranh giới là siêu phẳng. Trong không gian hai chiều, ranh giới là đường thẳng; trong không gian nhiều chiều, là siêu phẳng. Vùng của lớp $k$ là tập các điểm có score lớp $k$ lớn nhất trong tất cả các lớp.

### 6.2. One-vs-rest

Mỗi bộ phân loại OvR có một ranh giới giữa lớp $k$ và phần còn lại:

\[
f_k(\mathbf x)=0
\]

nếu score được quy ước có ngưỡng 0. Khi dùng argmax score, vùng dự đoán lớp $k$ là:

\[
\{\mathbf x:f_k(\mathbf x)\ge f_j(\mathbf x)
\text{ với mọi }j\}.
\]

Các ranh giới của OvR được học độc lập. Vì vậy, chúng có thể không tạo thành cấu trúc xác suất nhất quán như softmax; các score cũng có thể cần hiệu chỉnh nếu muốn dùng cho quyết định nhạy với xác suất.

## 7. Chuẩn bị dữ liệu và huấn luyện

### 7.1. Nhãn phải nhất quán

Mỗi quan sát cần một nhãn trong tập lớp đã định nghĩa. Kiểm tra từ điển nhãn có tên và ý nghĩa rõ; mỗi hàng có đúng một nhãn cho bài toán multiclass; nhãn không bị trùng alias như payment và billing nếu thực chất là cùng lớp; các lớp không bị gộp tùy tiện chỉ để cân bằng số lượng; nhãn chưa chắc chắn hoặc thiếu được xử lý theo quy trình riêng.

Nếu lớp hiếm bị gán sai thường xuyên, mô hình có thể học ranh giới sai dù thuật toán tối ưu đúng hàm mất mát.

### 7.2. Chia tập có phân tầng

Với dữ liệu độc lập, stratified split giúp giữ tỷ lệ các lớp gần với dữ liệu ban đầu trong train và test. Tuy nhiên, phân tầng không thay thế chia theo nhóm hoặc thời gian.

- Nếu nhiều mẫu đến từ cùng khách hàng, thiết bị hoặc tài liệu gốc, cân nhắc group split.
- Nếu dự báo tương lai, chia theo thời gian.
- Nếu có cả phụ thuộc nhóm và thời gian, thiết kế split phải phản ánh cách triển khai.

Không để bản sao hoặc biến thể gần như giống nhau của cùng một quan sát rơi vào cả train và test.

### 7.3. Chuẩn hóa đặc trưng

Các mô hình tuyến tính thường nhạy với thang đo đặc trưng, nhất là khi dùng regularization. Ví dụ, một biến đo theo nghìn có thể có trị số lớn hơn biến nhị phân 0/1 dù không quan trọng hơn.

Standardization:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}
\]

đưa đặc trưng về trung bình 0, độ lệch chuẩn 1 khi $\sigma_j>0$. Cần fit $\mu_j,\sigma_j$ trên train và dùng đúng tham số đó cho validation/test.

Với dữ liệu văn bản dạng bag-of-words hoặc TF-IDF thưa, chuẩn hóa và lựa chọn biểu diễn cần phù hợp với dữ liệu sparse; không nên chuyển ma trận lớn sang dense một cách không cần thiết.

### 7.4. Regularization và chọn siêu tham số

Có thể thử L2 để co hệ số và kiểm soát độ phức tạp; L1 khi muốn nghiệm thưa, nhưng cần chú ý độ ổn định khi đặc trưng tương quan; nhiều giá trị C trong cross-validation hoặc validation theo thời gian/nhóm; class_weight khi chi phí lỗi hoặc tần suất lớp yêu cầu xử lý mất cân bằng.

Mọi lựa chọn siêu tham số phải dựa trên validation hoặc cross-validation phù hợp, không dùng test cuối để điều chỉnh.

## 8. Mất cân bằng lớp và chi phí sai

### 8.1. Accuracy có thể gây hiểu nhầm

Giả sử dữ liệu có lớp A: 900 mẫu, lớp B: 80 mẫu, lớp C: 20 mẫu. Một mô hình luôn dự đoán A đạt accuracy 90%, nhưng recall của B và C bằng 0. Nếu lớp C là lỗi nguy hiểm, mô hình này không hữu ích dù accuracy cao.

Cần xem confusion matrix và metrics theo lớp. Macro average cho mỗi lớp trọng số như nhau; weighted average cho lớp nhiều mẫu ảnh hưởng nhiều hơn.

### 8.2. Class weighting

Có thể tăng trọng số loss cho lớp hiếm hoặc lớp có chi phí bỏ sót cao. Ví dụ trong logistic regression, class_weight="balanced" điều chỉnh trọng số theo tần suất lớp trong dữ liệu huấn luyện.

Tuy nhiên, trọng số cân bằng theo tần suất không nhất thiết phản ánh chi phí nghiệp vụ; thay đổi class weights có thể làm thay đổi calibration; cần đánh giá precision/recall và chi phí quyết định trên validation; không thay đổi nhãn thật hoặc sao chép mẫu test để làm cân bằng đánh giá.

### 8.3. Threshold và chính sách từ chối

Trong phân loại đa lớp bắt buộc chọn một nhãn, argmax là quy tắc mặc định. Nhưng hệ thống vận hành có thể cần tự động xử lý nếu xác suất cao, chuyển người kiểm tra nếu mức tin cậy thấp, ưu tiên lớp có chi phí bỏ sót cao hoặc dùng ma trận chi phí để chọn hành động thay vì chỉ argmax xác suất.

Ví dụ, nhầm một cảnh báo an toàn thành trạng thái bình thường có thể tốn kém hơn nhầm giữa hai loại lỗi thông thường. Khi đó, chọn hành động dựa trên xác suất và chi phí:

\[
a^*(\mathbf x)=
\arg\min_a
\sum_{k=1}^{K}
C(a,k)P(Y=k\mid\mathbf x),
\]

với $C(a,k)$ là chi phí chọn hành động $a$ khi lớp thật là $k$.

Đây là **quy tắc quyết định theo chi phí**, khác với việc thay đổi mô hình phân loại. Xác suất đầu vào cần đủ đáng tin và được kiểm tra calibration.

## 9. Đánh giá mô hình phân loại đa lớp

### 9.1. Confusion matrix

Confusion matrix $K\times K$ có hàng là lớp thật, cột là lớp dự đoán (cần ghi rõ quy ước này trong báo cáo). Phần tử ở hàng $i$, cột $j$ là số mẫu lớp thật $i$ bị dự đoán thành lớp $j$.

Ví dụ:

| Thực tế \ Dự đoán | Tài khoản | Thanh toán | Giao hàng |
| --- | ---: | ---: | ---: |
| Tài khoản | 42 | 5 | 3 |
| Thanh toán | 6 | 30 | 4 |
| Giao hàng | 2 | 3 | 35 |

Đường chéo là dự đoán đúng. Ngoài đường chéo cho thấy các cặp lớp bị nhầm lẫn. Trong ví dụ, 5 yêu cầu tài khoản bị dự đoán thành thanh toán; cần xem nội dung, đặc trưng và hướng dẫn gán nhãn để hiểu nguyên nhân.

### 9.2. Precision, recall và F1 theo từng lớp

Với lớp $k$ theo cách one-vs-rest:

\[
Precision_k=\frac{TP_k}{TP_k+FP_k},
\]

\[
Recall_k=\frac{TP_k}{TP_k+FN_k},
\]

\[
F1_k=
2\frac{Precision_k\cdot Recall_k}
{Precision_k+Recall_k}.
\]

- Precision trả lời: trong các mẫu được dự đoán thuộc lớp $k$, bao nhiêu mẫu đúng?
- Recall trả lời: trong các mẫu thật thuộc lớp $k$, mô hình tìm được bao nhiêu?
- F1 là trung bình điều hòa của precision và recall.

Nếu mẫu số bằng 0, metric cần quy ước xử lý rõ (ví dụ đặt 0 và cảnh báo, hoặc undefined tùy công cụ). Không diễn giải metric của lớp không có mẫu đánh giá như bằng chứng hiệu năng.

### 9.3. Macro, micro và weighted average

- **Macro:** tính metric từng lớp rồi lấy trung bình không trọng số. Hữu ích khi mọi lớp đều quan trọng, kể cả lớp hiếm.
- **Weighted:** lấy trung bình theo số mẫu thật của mỗi lớp. Phản ánh phân phối dữ liệu nhưng có thể bị lớp phổ biến chi phối.
- **Micro:** cộng TP/FP/FN trên tất cả lớp rồi tính metric. Trong phân loại đa lớp đơn nhãn với toàn bộ lớp được đánh giá, micro-F1 bằng accuracy.

Không chỉ ghi «F1 = 0,91» mà không nói là macro, micro hay weighted. Cần kèm số mẫu từng lớp và confusion matrix.

### 9.4. Log loss

Nếu mô hình trả xác suất đa lớp:

\[
LogLoss=-\frac1n\sum_{i=1}^{n}
\log p_{i,y_i}.
\]

Log loss đánh giá xác suất dành cho lớp thật. Dự đoán sai với xác suất gần 1 cho lớp sai bị phạt mạnh. Với softmax, đây là metric tự nhiên để đánh giá chất lượng phân phối dự đoán.

Với OvR, phải kiểm tra đầu ra xác suất có thực sự là phân phối đa lớp đã được chuẩn hóa và có calibration phù hợp hay không trước khi so log loss trực tiếp.

### 9.5. Calibration và top-k

Calibration đánh giá sự phù hợp giữa xác suất dự đoán và tần suất đúng quan sát được. Có thể dùng reliability diagram, Brier score theo cách mở rộng phù hợp hoặc expected calibration error với hiểu biết về cách chia bin. Calibration cần được đánh giá trên dữ liệu độc lập với dữ liệu dùng fit calibrator.

Top-k accuracy hữu ích khi hệ thống hiển thị nhiều lựa chọn cho con người: nhãn thật được tính là đúng nếu nằm trong k lớp có score/xác suất cao nhất. Tuy nhiên, top-k không thay thế recall/precision khi hệ thống chỉ được phép xuất một nhãn.

## 10. Ví dụ Python với scikit-learn

### 10.1. Huấn luyện softmax và OvR

Ví dụ dùng bộ dữ liệu Iris có ba lớp. Dữ liệu này thuận tiện để minh họa API; kết quả trên Iris không phải bằng chứng cho bài toán thực tế khác.

~~~python
from sklearn.datasets import load_iris
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    log_loss,
)
from sklearn.model_selection import train_test_split
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_iris(return_X_y=True)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

# Softmax / multinomial logistic regression.
softmax_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        solver="lbfgs",
        C=1.0,
        max_iter=2000,
    ),
)
softmax_model.fit(X_train, y_train)

softmax_pred = softmax_model.predict(X_test)
softmax_classifier = softmax_model.named_steps["logisticregression"]
softmax_proba = softmax_model.predict_proba(X_test)

print("Softmax accuracy:", accuracy_score(y_test, softmax_pred))
print("Softmax log loss:", log_loss(
    y_test,
    softmax_proba,
    labels=softmax_classifier.classes_,
))
print("Softmax confusion matrix:")
print(confusion_matrix(
    y_test,
    softmax_pred,
    labels=softmax_classifier.classes_,
))
print(classification_report(y_test, softmax_pred))

# One-vs-rest: K bo logistic regression nhi phan.
ovr_model = make_pipeline(
    StandardScaler(),
    OneVsRestClassifier(
        LogisticRegression(
            solver="lbfgs",
            C=1.0,
            max_iter=2000,
        )
    ),
)
ovr_model.fit(X_train, y_train)

ovr_pred = ovr_model.predict(X_test)
ovr_classifier = ovr_model.named_steps["onevsrestclassifier"]
ovr_scores = ovr_model.decision_function(X_test)

print("OvR accuracy:", accuracy_score(y_test, ovr_pred))
print("OvR confusion matrix:")
print(confusion_matrix(
    y_test,
    ovr_pred,
    labels=ovr_classifier.classes_,
))
print(classification_report(y_test, ovr_pred))
~~~

Trong ví dụ:

- LogisticRegression với nhiều lớp và solver hỗ trợ multinomial học mô hình softmax chung theo mặc định ở các phiên bản scikit-learn hiện hành; không cần dựa vào tham số multi_class đã bị deprecated ở các phiên bản mới.
- OneVsRestClassifier huấn luyện một estimator nhị phân cho mỗi lớp.
- Cả hai pipeline đều fit StandardScaler chỉ trên train, rồi dùng cùng phép biến đổi cho test.
- Hai mô hình dùng cùng split để so sánh công bằng hơn.
- decision_function của OvR là score, không phải xác suất.
- Kết quả thực tế có thể thay đổi theo phiên bản thư viện, dữ liệu và cấu hình; không nên ghi trước một con số accuracy cố định.

### 10.2. Xem xác suất softmax cho một mẫu

~~~python
import pandas as pd

class_names = softmax_classifier.classes_

probability_table = pd.DataFrame(
    softmax_proba,
    columns=[f"class_{name}" for name in class_names],
)

probability_table["predicted_class"] = softmax_pred
probability_table["true_class"] = y_test

print(probability_table.head())
~~~

Mỗi hàng xác suất softmax có tổng xấp xỉ bằng 1. Có thể kiểm tra bằng:

~~~python
row_sums = softmax_proba.sum(axis=1)
print(row_sums[:5])
~~~

Sai số rất nhỏ quanh 1 có thể xuất hiện do số học dấu phẩy động. Không làm tròn xác suất trước khi tính log loss.

### 10.3. Đọc score OvR

~~~python
import pandas as pd

score_table = pd.DataFrame(
    ovr_scores,
    columns=[f"score_class_{name}" for name in ovr_classifier.classes_],
)

score_table["predicted_class"] = ovr_pred
print(score_table.head())
~~~

Mỗi cột score đến từ một bộ phân loại nhị phân. Quy tắc argmax chọn cột có score cao nhất. Không diễn giải trực tiếp score 1,3 thành xác suất 130% hoặc so score giữa các mô hình được huấn luyện với cấu hình khác nhau mà chưa kiểm tra thang điểm.

### 10.4. Báo cáo macro và weighted F1

~~~python
from sklearn.metrics import f1_score, precision_score, recall_score

for name, prediction in [
    ("softmax", softmax_pred),
    ("ovr", ovr_pred),
]:
    print(name)
    print("macro precision:", precision_score(
        y_test, prediction, average="macro", zero_division=0
    ))
    print("macro recall:", recall_score(
        y_test, prediction, average="macro", zero_division=0
    ))
    print("macro F1:", f1_score(
        y_test, prediction, average="macro", zero_division=0
    ))
    print("weighted F1:", f1_score(
        y_test, prediction, average="weighted", zero_division=0
    ))
~~~

Khi dùng zero_division=0, metric của lớp không có dự đoán dương được quy về 0; báo cáo vẫn cần kiểm tra support và giải thích quy ước. Trên dữ liệu lớn, nên báo cáo cả confusion matrix và số mẫu của mỗi lớp.

### 10.5. Mở rộng sang dữ liệu thực

Với dữ liệu thực, thường cần thêm ColumnTransformer để xử lý biến số và danh mục, imputer fit trên train, one-hot encoding, xử lý văn bản bằng TF-IDF hoặc feature extraction chuyên biệt. Các bước tiền xử lý phải nằm trong pipeline để không học thống kê từ test.

Nếu dữ liệu có thời gian hoặc nhóm, thay random split trong ví dụ bằng split theo đúng kịch bản triển khai. Nếu một lớp không xuất hiện trong một fold huấn luyện, bộ phân loại của fold đó không thể học lớp ấy; cần thiết kế split và kiểm tra số mẫu lớp trước khi fit.

## 11. Những vấn đề thực tế cần kiểm tra

### 11.1. Lớp hiếm

Khi một lớp chỉ có rất ít mẫu, score và xác suất có thể không ổn định; một vài lỗi nhãn có thể thay đổi ranh giới đáng kể; stratified split có thể không khả thi nếu lớp có quá ít mẫu cho số fold dự định; macro metrics có thể biến động mạnh.

Cần thu thập thêm dữ liệu, kiểm tra nhãn, xem confusion matrix và cân nhắc chi phí lỗi. Không nhân bản dữ liệu test hoặc thay đổi nhãn để làm đẹp metric.

### 11.2. Lớp mới chưa xuất hiện trong huấn luyện

Nếu một nhãn mới xuất hiện sau khi triển khai, mô hình softmax hiện tại không có logit cho lớp đó. OvR cũng không tự nhận diện một lớp chưa được huấn luyện; các bộ hiện có vẫn sẽ chọn một lớp trong tập đã biết theo quy tắc argmax.

Cần có quy trình phát hiện dữ liệu ngoài phân phối, từ chối dự đoán hoặc chuyển người xử lý, gán nhãn và cập nhật mô hình. Không thể coi lớp mới là một lớp đã được nhận diện chỉ vì score của mọi lớp cũ thấp.

### 11.3. Calibration và chọn threshold

Nếu hệ thống cần quyết định «tự động xử lý hay chuyển người», hãy đánh giá xác suất có calibration tốt trên tập hiệu chỉnh riêng hay không; precision/recall ở từng ngưỡng; số trường hợp bị từ chối và tỷ lệ sai trong nhóm tự động xử lý; chi phí false positive/false negative theo từng lớp; hiệu năng theo thời gian và nhóm dữ liệu.

Threshold không nên chọn bằng cách xem test cuối rồi điều chỉnh. Có thể dùng validation/calibration set và đóng băng quy tắc trước đánh giá cuối.

### 11.4. Độ ổn định và giải thích

Hệ số của softmax cho biết mỗi đặc trưng đóng góp vào logit lớp theo cách mã hóa hiện tại. Trong OvR, hệ số của từng bộ phân loại mô tả lớp đó so với phần còn lại. Không nên so trực tiếp hệ số giữa các lớp nếu scale, regularization hoặc dữ liệu huấn luyện khác nhau.

Với văn bản TF-IDF, hệ số dương lớn của một từ trong bộ lớp k cho biết từ đó làm tăng logit/score lớp k theo mô hình; nhưng tương quan giữa từ, dữ liệu gán nhãn và thiên lệch thu thập vẫn ảnh hưởng diễn giải.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Mã hóa lớp thành 1, 2, 3 rồi dùng hồi quy số như thể có thứ tự | Tạo khoảng cách giả giữa nhãn | Dùng mô hình phân loại đa lớp phù hợp. |
| Nhầm score tuyến tính với xác suất | Diễn giải sai độ tin cậy | Chỉ gọi là xác suất khi estimator cung cấp đầu ra xác suất có ý nghĩa. |
| Nghĩ xác suất OvR luôn cộng bằng 1 | Dùng sai cho quyết định hoặc log loss | Kiểm tra API, chuẩn hóa/calibrate có chủ đích. |
| Dùng threshold độc lập nhưng vẫn giả định luôn có đúng một lớp | Có thể nhiều hoặc không lớp nào vượt ngưỡng | Dùng argmax cho multiclass hoặc quy tắc reject/multi-label riêng. |
| Chỉ báo accuracy khi dữ liệu mất cân bằng | Che giấu lớp hiếm bị bỏ sót | Báo cáo macro F1, recall từng lớp và confusion matrix. |
| Không scale đặc trưng khi regularization | Một số thang đo chi phối quá trình fit | Scale trong pipeline fit trên train. |
| Chọn threshold/siêu tham số trên test | Đánh giá bị lạc quan | Dùng validation hoặc cross-validation. |
| Chia ngẫu nhiên dữ liệu có nhóm/thời gian | Leakage giữa train/test | Chia theo nhóm/thời gian đúng mục tiêu. |
| Dùng class_weight mà không xem calibration | Xác suất/độ tin cậy có thể thay đổi | Đánh giá calibration và chi phí quyết định. |
| Coi softmax 0,9 là chắc chắn đúng 90% | Nhầm score xác suất với tần suất thực nghiệm | Kiểm tra calibration theo nhóm và giai đoạn. |
| Không kiểm tra lớp vắng trong fold | Một mô hình con không học được lớp đó | Kiểm tra support trước split và huấn luyện. |

## 13. Bài tập tự kiểm tra

### Bài 1. Phân biệt multiclass và multilabel

Một ảnh có thể đồng thời chứa chó và xe đạp. Một hệ thống khác phân loại một email vào đúng một trong bốn chủ đề.

**Câu hỏi:** Bài toán nào là multiclass, bài toán nào là multilabel?

**Tự đối chiếu:** Email thuộc đúng một chủ đề là multiclass. Ảnh có thể có đồng thời nhiều nhãn chó và xe đạp là multilabel.

### Bài 2. Tính softmax

Ba lớp có score $[2,1,0]$. Biết $e^2\approx7{,}389$, $e\approx2{,}718$.

**Câu hỏi:** Tính gần đúng xác suất của từng lớp và lớp được chọn.

**Tự đối chiếu:** Tổng mẫu số xấp xỉ $7{,}389+2{,}718+1=11{,}107$. Do đó xác suất gần bằng $[0{,}665,0{,}245,0{,}090]$. Mô hình chọn lớp 1.

### Bài 3. Cross-entropy

Một mẫu có lớp thật là B. Mô hình A dự đoán $P(B)=0{,}8$, mô hình B dự đoán $P(B)=0{,}2$.

**Câu hỏi:** Mô hình nào có loss nhỏ hơn?

**Tự đối chiếu:** Loss là $-\log P(\text{lớp đúng})$. Mô hình gán 0,8 cho lớp đúng có loss nhỏ hơn mô hình gán 0,2.

### Bài 4. Tạo nhãn OvR

Có bốn lớp A, B, C, D. Một quan sát thuộc lớp C.

**Câu hỏi:** Vector nhãn nhị phân của bốn bộ OvR là gì theo thứ tự A, B, C, D?

**Tự đối chiếu:** $[0,0,1,0]$.

### Bài 5. Chọn lớp bằng score

OvR trả score $[-0{,}3,0{,}4,1{,}2,0{,}7]$ cho A, B, C, D.

**Câu hỏi:** Theo argmax, lớp nào được chọn? Score 1,2 có phải xác suất 120% không?

**Tự đối chiếu:** Chọn C vì score 1,2 lớn nhất. Đây là score, không phải xác suất.

### Bài 6. Nhiều bộ OvR cùng vượt threshold

Hai bộ phân loại A-vs-rest và B-vs-rest đều trả xác suất nhị phân trên 0,5.

**Câu hỏi:** Điều này có mâu thuẫn với bài toán multiclass không?

**Tự đối chiếu:** Không nhất thiết. Các mô hình nhị phân được fit độc lập nên có thể cùng vượt threshold. Nếu bắt buộc chọn một lớp, dùng argmax score hoặc quy tắc quyết định đã xác định; nếu nhiều nhãn được phép cùng đúng thì đó là bài toán multilabel.

### Bài 7. Mất cân bằng lớp

Dữ liệu có 950 mẫu lớp A và 50 mẫu lớp B. Mô hình luôn dự đoán A.

**Câu hỏi:** Accuracy và recall lớp B là bao nhiêu?

**Tự đối chiếu:** Accuracy là 950/1000 = 95%; recall lớp B bằng 0 vì không dự đoán đúng mẫu B nào. Accuracy cao không cho thấy mô hình xử lý tốt lớp hiếm.

### Bài 8. Macro và weighted average

Một lớp có 900 mẫu và F1 cao; lớp còn lại có 10 mẫu và F1 rất thấp.

**Câu hỏi:** Metric nào làm rõ hơn hiệu năng lớp hiếm: macro hay weighted F1?

**Tự đối chiếu:** Macro F1 cho mỗi lớp trọng số như nhau nên làm rõ hiệu năng lớp hiếm hơn. Weighted F1 bị lớp 900 mẫu chi phối nhiều hơn.

### Bài 9. Ranh giới giữa hai lớp

Hai lớp có score $s_A=\mathbf w_A^\top\mathbf x+b_A$ và $s_B=\mathbf w_B^\top\mathbf x+b_B$.

**Câu hỏi:** Viết phương trình ranh giới quyết định giữa hai lớp.

**Tự đối chiếu:**

\[
(\mathbf w_A-\mathbf w_B)^\top\mathbf x+(b_A-b_B)=0.
\]

Đó là một siêu phẳng trong không gian đặc trưng.

### Bài 10. Calibration

Mô hình dự đoán xác suất 0,9 cho 100 mẫu; trong số đó chỉ có 60 mẫu đúng.

**Câu hỏi:** Nhóm dự đoán này có biểu hiện calibration tốt không?

**Tự đối chiếu:** Không. Tần suất đúng quan sát là 60%, thấp hơn đáng kể so với xác suất dự đoán 90%. Cần kiểm tra calibration trên tập phù hợp và cân nhắc hiệu chỉnh.

### Bài 11. Lớp mới

Mô hình được huấn luyện với A, B, C. Khi triển khai xuất hiện lớp D chưa có trong train.

**Câu hỏi:** Softmax hoặc OvR có tự động nhận diện D không?

**Tự đối chiếu:** Không. Mô hình chỉ có đầu ra cho các lớp đã biết. Cần cơ chế phát hiện lớp mới/ngoài phân phối, từ chối dự đoán, thu thập nhãn và huấn luyện cập nhật.

## 14. Checklist trước khi dùng bộ phân loại đa lớp

- [ ] Xác nhận mỗi quan sát thuộc đúng một lớp; nếu có nhiều nhãn đồng thời, xem lại bài toán multilabel.
- [ ] Từ điển nhãn rõ nghĩa, nhất quán và có quy trình xử lý nhãn thiếu/không chắc chắn.
- [ ] Chọn softmax hay OvR dựa trên mục tiêu và so sánh thực nghiệm.
- [ ] Phân biệt logits, decision scores và xác suất.
- [ ] Với softmax, kiểm tra xác suất không âm và tổng mỗi hàng xấp xỉ 1.
- [ ] Với OvR, kiểm tra score/probability của từng bộ và cách kết hợp lớp.
- [ ] Chuẩn hóa đặc trưng và fit preprocessing chỉ trên train.
- [ ] Chia dữ liệu theo thời gian/nhóm khi có phụ thuộc; dùng stratify khi phù hợp.
- [ ] Kiểm tra số lượng từng lớp trong train, validation, test và từng fold.
- [ ] Chọn regularization, class weights và threshold trên validation.
- [ ] Báo cáo confusion matrix, precision/recall/F1 theo lớp, macro/weighted average.
- [ ] Dùng log loss và calibration khi xác suất là đầu ra quan trọng.
- [ ] Phân tích lớp hiếm, chi phí lỗi, dữ liệu ngoài phân phối và lớp mới.
- [ ] Kiểm tra hiệu năng theo nhóm và giai đoạn; lưu phiên bản dữ liệu, mô hình và quy tắc quyết định.

## Ghi nhớ

**Softmax** học các điểm số tuyến tính trong một mô hình chung rồi chuẩn hóa thành phân phối xác suất trên $K$ lớp bằng cross-entropy. **One-vs-rest** huấn luyện $K$ bộ phân loại nhị phân, mỗi bộ phân biệt một lớp với phần còn lại; khi cần một nhãn duy nhất, thường chọn lớp có score lớn nhất.

Softmax tạo phân phối xác suất chung nhưng không tự bảo đảm calibration. OvR linh hoạt khi tái sử dụng bộ phân loại nhị phân, nhưng score/xác suất từ các mô hình độc lập cần được diễn giải thận trọng. Để chọn phương pháp phù hợp, hãy dùng cùng split và pipeline, đánh giá từng lớp, macro/weighted metrics, log loss và chi phí sai. Kết luận phải phản ánh số lớp, chất lượng nhãn, mất cân bằng và phạm vi dữ liệu thực tế.

