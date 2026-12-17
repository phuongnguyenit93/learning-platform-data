# Chiến lược đa lớp cho mô hình SVM

## 1. Vì sao SVM cần chiến lược đa lớp?

**Support Vector Machine (SVM)** thường được giới thiệu qua bài toán phân loại nhị phân. Với hai lớp, SVM tìm một siêu phẳng phân tách dữ liệu và cố gắng tối đa hóa biên (*margin*) giữa hai nhóm. Những điểm nằm gần biên có vai trò quan trọng; chúng được gọi là **support vectors**.

Trong thực tế, nhãn thường có nhiều hơn hai giá trị. Ví dụ, hệ thống phân loại email có thể cần nhận diện thư thuộc một trong bốn nhóm: quảng cáo, công việc, cá nhân hoặc thông báo. Bài toán lúc này là **phân loại đa lớp** (*multiclass classification*), với \(K\geq 3\) lớp.

Một bộ phân loại nhị phân chỉ trả lời câu hỏi “mẫu thuộc lớp A hay lớp B?”. Để dùng SVM cho \(K\) lớp, ta cần kết hợp nhiều bộ phân loại nhị phân hoặc dùng một hàm mục tiêu được xây dựng trực tiếp cho nhiều lớp.

Ba hướng thường gặp là:

1. **One-vs-Rest (OvR)**, còn gọi là One-vs-All: huấn luyện một bộ phân loại cho mỗi lớp, lớp đó đối đầu với tất cả lớp còn lại.
2. **One-vs-One (OvO):** huấn luyện một bộ phân loại cho từng cặp lớp, sau đó tổng hợp kết quả bằng bỏ phiếu.
3. **SVM đa lớp trực tiếp:** tối ưu các bộ tham số của nhiều lớp trong cùng một bài toán, ví dụ dạng Crammer-Singer.

Bài học tập trung vào cách các chiến lược này hoạt động, cách chọn chiến lược, cách đọc kết quả dự đoán và cách đánh giá mô hình trong một quy trình thực nghiệm đáng tin cậy.

Sau bài học, bạn có thể:

- Giải thích vì sao SVM nhị phân cần cơ chế mở rộng khi có nhiều lớp.
- Xây dựng được ý tưởng OvR và OvO, đếm số bộ phân loại cần huấn luyện.
- Phân biệt số bộ phân loại được huấn luyện với hình dạng đầu ra decision function.
- Hiểu cách tổng hợp điểm số, phiếu bầu và xử lý trường hợp hòa.
- So sánh ưu, nhược điểm của OvR, OvO và SVM đa lớp trực tiếp.
- Lựa chọn metric phù hợp khi dữ liệu có nhiều lớp hoặc mất cân bằng.
- Xây dựng pipeline scikit-learn để so sánh các chiến lược trên cùng một phép chia dữ liệu.

## 2. Nhắc lại bộ phân loại SVM nhị phân

### 2.1. Siêu phẳng quyết định

Với dữ liệu có \(d\) đặc trưng, một SVM tuyến tính tạo hàm quyết định:

\[
f(x)=w^\top x+b,
\]

trong đó:

- \(x\in\mathbb{R}^d\) là vector đặc trưng.
- \(w\) là vector trọng số xác định hướng của siêu phẳng.
- \(b\) là hệ số chặn.
- \(f(x)=0\) là siêu phẳng quyết định.

Với quy ước nhãn \(y\in\{-1,+1\}\), mô hình dự đoán:

\[
\hat y=
\begin{cases}
+1,& f(x)\geq 0,\\
-1,& f(x)<0.
\end{cases}
\]

Khoảng cách hình học từ điểm \(x\) đến siêu phẳng là:

\[
\frac{|w^\top x+b|}{\|w\|}.
\]

SVM tìm một siêu phẳng có biên lớn, đồng thời cho phép một số mẫu vi phạm biên khi dùng soft margin. Tham số \(C\) điều chỉnh mức đánh đổi giữa biên rộng và lỗi huấn luyện.

### 2.2. Soft margin

Một dạng bài toán tối ưu quen thuộc là:

\[
\min_{w,b,\xi}
\frac{1}{2}\|w\|^2+C\sum_{i=1}^{n}\xi_i
\]

với các ràng buộc:

\[
y_i(w^\top x_i+b)\geq 1-\xi_i,
\qquad \xi_i\geq 0.
\]

- \(C\) lớn phạt mạnh các vi phạm, thường cố gắng phân loại đúng dữ liệu huấn luyện hơn.
- \(C\) nhỏ cho phép nhiều vi phạm hơn để ưu tiên biên rộng và khả năng khái quát hóa.

Không có một giá trị \(C\) tốt cho mọi tập dữ liệu; cần chọn bằng validation hoặc cross-validation.

### 2.3. Kernel

Khi ranh giới giữa hai lớp không tuyến tính trong không gian đặc trưng ban đầu, SVM có thể sử dụng kernel để tính tích vô hướng trong một không gian đặc trưng khác mà không cần tạo tường minh vector trong không gian đó.

Một số kernel thường dùng:

- Linear: \(K(x,z)=x^\top z\).
- Polynomial: \(K(x,z)=(\gamma x^\top z+r)^q\).
- RBF: \(K(x,z)=\exp(-\gamma\|x-z\|^2)\).

**Kernel và chiến lược đa lớp là hai quyết định khác nhau.** Kernel xác định cách từng bộ phân loại SVM mô tả ranh giới; OvR hoặc OvO xác định cách kết hợp các bộ phân loại để xử lý nhiều lớp. Có thể dùng SVM tuyến tính hoặc kernel RBF trong một chiến lược đa lớp phù hợp.

## 3. One-vs-Rest (OvR)

### 3.1. Ý tưởng

Giả sử bài toán có \(K\) lớp:

\[
\mathcal{Y}=\{1,2,\ldots,K\}.
\]

OvR huấn luyện đúng \(K\) bộ phân loại nhị phân. Mỗi bộ phân loại xem một lớp là dương và gộp tất cả lớp còn lại thành âm.

Với bộ phân loại thứ \(k\):

- Nhãn dương: các mẫu thuộc lớp \(k\).
- Nhãn âm: tất cả mẫu thuộc các lớp khác.

Hàm quyết định của bộ phân loại thứ \(k\) là:

\[
f_k(x)=w_k^\top\phi(x)+b_k.
\]

Trong đó \(\phi(x)\) có thể là biểu diễn đặc trưng tuyến tính hoặc biểu diễn ngầm định qua kernel.

Khi dự đoán một mẫu mới, tính điểm từ tất cả \(K\) bộ phân loại rồi chọn lớp có điểm lớn nhất:

\[
\boxed{
\hat y=\arg\max_{k\in\{1,\ldots,K\}}f_k(x)
}
\]

Điểm \(f_k(x)\) dương thường cho thấy bộ phân loại thứ \(k\) nghiêng về lớp \(k\); điểm âm nghiêng về nhóm còn lại. Khi có nhiều bộ phân loại cùng đưa ra điểm, ta cần chọn lớp có điểm lớn nhất.

### 3.2. Ví dụ với bốn lớp

Một hệ thống phân loại tài liệu có bốn nhãn:

- Lớp 1: quảng cáo.
- Lớp 2: công việc.
- Lớp 3: cá nhân.
- Lớp 4: thông báo.

OvR tạo bốn bài toán:

| Bộ phân loại | Nhãn dương | Nhãn âm |
| --- | --- | --- |
| \(f_1\) | Quảng cáo | Công việc, cá nhân, thông báo |
| \(f_2\) | Công việc | Quảng cáo, cá nhân, thông báo |
| \(f_3\) | Cá nhân | Quảng cáo, công việc, thông báo |
| \(f_4\) | Thông báo | Quảng cáo, công việc, cá nhân |

Một email mới có các điểm:

| Bộ phân loại | Điểm quyết định |
| --- | ---: |
| \(f_1\) | -0,7 |
| \(f_2\) | 1,4 |
| \(f_3\) | 0,3 |
| \(f_4\) | -0,2 |

Điểm lớn nhất là 1,4, vì vậy mô hình chọn lớp công việc.

### 3.3. Số lượng bộ phân loại

OvR cần:

\[
\boxed{N_{\mathrm{OvR}}=K}
\]

bộ phân loại nhị phân.

| Số lớp \(K\) | Số bộ phân loại OvR |
| ---: | ---: |
| 3 | 3 |
| 4 | 4 |
| 5 | 5 |
| 10 | 10 |
| 20 | 20 |

Số mô hình tăng tuyến tính theo số lớp. Đây là điểm thuận lợi khi số lớp lớn.

### 3.4. Ưu điểm

- **Cấu trúc đơn giản:** chỉ cần huấn luyện một bộ phân loại cho mỗi lớp.
- **Số mô hình ít:** tăng tuyến tính theo \(K\).
- **Dễ mở rộng:** thêm một lớp mới thường tương ứng thêm một bộ phân loại mới, dù dữ liệu và quy trình đánh giá vẫn cần được cập nhật.
- **Dễ diễn giải:** mỗi mô hình trả lời câu hỏi một lớp cụ thể có khác với tất cả lớp còn lại hay không.
- **Có thể song song hóa:** các bài toán nhị phân độc lập có thể được huấn luyện song song nếu tài nguyên cho phép.

### 3.5. Hạn chế

**Mất cân bằng trong từng bài toán nhị phân.** Nếu một lớp chiếm tỷ lệ nhỏ, bộ phân loại của lớp đó sẽ có ít mẫu dương và rất nhiều mẫu âm. Một mô hình có thể đạt accuracy cao bằng cách thiên về lớp âm nhưng bỏ sót nhiều mẫu dương.

**Điểm số giữa các bộ phân loại có thể không cùng thang đo.** Mỗi bộ phân loại được huấn luyện độc lập. Một giá trị decision score của \(f_1\) không nhất thiết có cùng ý nghĩa hoặc cùng độ hiệu chỉnh với giá trị bằng số đó của \(f_2\). Quy tắc lấy điểm lớn nhất là cách kết hợp phổ biến, nhưng không bảo đảm các điểm đã được chuẩn hóa hoặc hiệu chỉnh xác suất.

**Có thể không có bộ phân loại nào tự tin nhận lớp dương.** Tất cả điểm có thể âm. OvR vẫn chọn lớp có điểm cao nhất, nhưng dự đoán đó cần được hiểu là lựa chọn tương đối tốt nhất trong các lớp, không phải bằng chứng chắc chắn mẫu thuộc lớp đó.

**Có thể có nhiều bộ phân loại cùng cho điểm dương.** Đây không phải lỗi. Quy tắc argmax vẫn chọn điểm cao nhất, nhưng các điểm gần nhau có thể báo hiệu mẫu nằm gần ranh giới giữa các lớp.

### 3.6. Khi nào nên cân nhắc OvR?

OvR thường là lựa chọn phù hợp khi:

- Số lớp tương đối lớn.
- Muốn số lượng mô hình thấp.
- Cần một baseline dễ triển khai.
- Các bộ phân loại nhị phân có thể được huấn luyện độc lập.
- Có thể xử lý mất cân bằng lớp bằng class weight, lấy mẫu trong training hoặc thiết kế metric phù hợp.

## 4. One-vs-One (OvO)

### 4.1. Ý tưởng

OvO tạo một bộ phân loại cho mỗi cặp lớp. Mỗi mô hình chỉ sử dụng dữ liệu của hai lớp đang xét và học cách phân biệt chúng.

Với \(K\) lớp, số cặp khác nhau là:

\[
\binom{K}{2}=\frac{K(K-1)}{2}.
\]

Vì vậy:

\[
\boxed{
N_{\mathrm{OvO}}=\frac{K(K-1)}{2}
}
\]

### 4.2. Ví dụ với bốn lớp

Với bốn lớp quảng cáo, công việc, cá nhân và thông báo, OvO tạo sáu bộ phân loại:

| Bộ phân loại | Hai lớp được so sánh |
| --- | --- |
| \(f_{1,2}\) | Quảng cáo và công việc |
| \(f_{1,3}\) | Quảng cáo và cá nhân |
| \(f_{1,4}\) | Quảng cáo và thông báo |
| \(f_{2,3}\) | Công việc và cá nhân |
| \(f_{2,4}\) | Công việc và thông báo |
| \(f_{3,4}\) | Cá nhân và thông báo |

Mỗi mô hình bỏ qua các mẫu thuộc hai lớp còn lại. Ví dụ, \(f_{1,2}\) chỉ được huấn luyện bằng các email thuộc lớp quảng cáo hoặc công việc.

### 4.3. Bỏ phiếu để chọn lớp

Khi dự đoán một mẫu mới, mỗi bộ phân loại cặp đưa ra một phiếu cho một trong hai lớp. Lớp có tổng số phiếu cao nhất được chọn:

\[
V_k(x)=
\sum_{j\neq k}
\mathbb{1}
\left[
\text{bộ phân loại giữa }k\text{ và }j
\text{ bỏ phiếu cho }k
\right].
\]

Sau đó:

\[
\boxed{
\hat y=\arg\max_k V_k(x)
}
\]

Trong đó \(\mathbb{1}[\cdot]\) bằng 1 nếu điều kiện đúng và bằng 0 nếu điều kiện sai.

### 4.4. Ví dụ bỏ phiếu

Giả sử sáu bộ phân loại đưa ra kết quả:

| Bộ phân loại | Kết quả |
| --- | --- |
| Quảng cáo – công việc | Công việc |
| Quảng cáo – cá nhân | Quảng cáo |
| Quảng cáo – thông báo | Thông báo |
| Công việc – cá nhân | Công việc |
| Công việc – thông báo | Công việc |
| Cá nhân – thông báo | Cá nhân |

Tổng phiếu:

| Lớp | Số phiếu |
| --- | ---: |
| Quảng cáo | 1 |
| Công việc | 3 |
| Cá nhân | 1 |
| Thông báo | 1 |

Lớp công việc có ba phiếu, nhiều nhất, nên được dự đoán.

### 4.5. Trường hợp hòa phiếu

Với một số cấu hình, hai hoặc nhiều lớp có thể nhận cùng số phiếu cao nhất. Chẳng hạn, ba lớp A, B và C có thể tạo thành vòng kết quả:

- Bộ phân loại A–B chọn A.
- Bộ phân loại B–C chọn B.
- Bộ phân loại A–C chọn C.

Mỗi lớp nhận một phiếu. Đây là tình huống có thể xảy ra khi các bộ phân loại cặp không tạo ra thứ tự nhất quán trên toàn bộ các lớp.

Cách xử lý phụ thuộc thư viện và cấu hình:

- Dùng tổng hợp điểm quyết định bên cạnh số phiếu.
- Dùng quy tắc phá hòa ổn định đã được xác định trước.
- Dùng xác suất cặp đã hiệu chỉnh nếu quy trình có hỗ trợ và xác suất đáng tin cậy.
- Ghi nhận tỷ lệ mẫu hòa để đánh giá độ ổn định của hệ thống.

Không nên tự giả định thư viện luôn xử lý hòa theo một quy tắc giống nhau. Cần kiểm tra tài liệu và hành vi của phiên bản đang sử dụng.

### 4.6. Số lượng bộ phân loại

| Số lớp \(K\) | Số bộ phân loại OvO |
| ---: | ---: |
| 3 | 3 |
| 4 | 6 |
| 5 | 10 |
| 10 | 45 |
| 20 | 190 |
| 50 | 1.225 |

Số mô hình tăng theo bình phương của số lớp. Khi số lớp lớn, số lượng bộ phân loại cặp có thể tăng nhanh.

### 4.7. Ưu điểm

- **Mỗi bài toán tập trung vào hai lớp:** mô hình không phải gộp tất cả lớp khác thành một nhóm âm.
- **Tập huấn luyện mỗi mô hình nhỏ hơn:** chỉ lấy mẫu thuộc cặp lớp đang xét.
- **Có thể phân biệt tốt các cặp lớp khó:** từng bộ phân loại chuyên giải quyết một ranh giới cụ thể.
- **Thường phù hợp với SVM kernel:** các bộ phân loại cặp có thể hoạt động hiệu quả trên tập con dữ liệu, dù tổng số mô hình tăng.

### 4.8. Hạn chế

- **Nhiều mô hình:** số bộ phân loại tăng theo \(K(K-1)/2\).
- **Chi phí dự đoán:** cần chạy nhiều bộ phân loại cặp cho mỗi mẫu.
- **Hòa phiếu:** kết quả bỏ phiếu có thể không xác định duy nhất một lớp.
- **Kết quả cặp có thể mâu thuẫn:** một lớp thắng A, A thắng B, nhưng B lại thắng lớp đó trong các cặp khác.
- **Quản lý mô hình phức tạp hơn:** phải lưu, cập nhật và theo dõi nhiều bộ phân loại.

### 4.9. Khi nào nên cân nhắc OvO?

OvO đáng xem xét khi:

- Số lớp ở mức vừa phải.
- Từng cặp lớp có ranh giới cần được học riêng.
- Các lớp khác nhau có thể được phân biệt tốt trong từng bài toán cặp.
- Chi phí lưu trữ và dự đoán của nhiều bộ phân loại có thể chấp nhận được.
- Thư viện SVM đang dùng triển khai OvO hiệu quả.

## 5. SVM đa lớp trực tiếp

### 5.1. Ý tưởng

OvR và OvO xây dựng nhiều bài toán nhị phân rồi kết hợp kết quả. Một hướng khác là định nghĩa hàm mục tiêu đa lớp để học các bộ tham số cho tất cả lớp cùng lúc.

Một ví dụ tiêu biểu là **Crammer-Singer multiclass SVM**. Với mỗi lớp \(k\), mô hình học một vector trọng số \(w_k\) và hệ số chặn \(b_k\):

\[
s_k(x)=w_k^\top\phi(x)+b_k.
\]

Dự đoán chọn lớp có điểm lớn nhất:

\[
\hat y=\arg\max_k s_k(x).
\]

### 5.2. Hàm mất mát đa lớp

Với mẫu \(i\) có nhãn thật \(y_i\), mô hình cần điểm của lớp đúng cao hơn điểm của từng lớp sai ít nhất một khoảng biên. Một dạng tối ưu thường gặp là:

\[
\min_{W,\xi}
\frac{1}{2}\sum_{k=1}^{K}\|w_k\|^2
+C\sum_{i=1}^{n}\xi_i
\]

với:

\[
w_{y_i}^{\top}\phi(x_i)+b_{y_i}
\geq
w_k^{\top}\phi(x_i)+b_k+1-\xi_i,
\quad \forall k\neq y_i,
\]

\[
\xi_i\geq 0.
\]

Ở đây:

- \(W\) đại diện cho tập tham số của tất cả lớp.
- \(\xi_i\) là biến slack cho mẫu \(i\).
- \(C\) điều chỉnh mức phạt đối với vi phạm biên.

Một cách viết tương đương của phần hinge loss đa lớp là:

\[
\ell_i=
\max\left(
0,\,
1+\max_{k\neq y_i}s_k(x_i)-s_{y_i}(x_i)
\right).
\]

Loss bằng 0 khi điểm lớp đúng cao hơn điểm lớp sai lớn nhất ít nhất một đơn vị biên.

### 5.3. Điểm khác biệt với OvR và OvO

SVM đa lớp trực tiếp tối ưu quan hệ giữa lớp đúng và các lớp sai trong cùng một mục tiêu. Các bộ tham số được học trong một cấu trúc chung, thay vì huấn luyện các bài toán nhị phân độc lập rồi ghép phiếu.

Hướng này có thể biểu diễn trực tiếp yêu cầu “lớp đúng phải thắng tất cả lớp còn lại”. Tuy nhiên, cách tối ưu và chi phí tính toán phụ thuộc triển khai. Không nên mặc định rằng mô hình đa lớp trực tiếp luôn chính xác hơn hoặc nhanh hơn OvR/OvO.

### 5.4. Khi nào nên cân nhắc?

- Bài toán cần một mục tiêu đa lớp thống nhất.
- Muốn so sánh một cách huấn luyện trực tiếp với các chiến lược phân rã nhị phân.
- Thư viện và solver hỗ trợ đúng biến thể cần dùng.
- Có đủ dữ liệu và tài nguyên để đánh giá, điều chỉnh siêu tham số.

## 6. So sánh OvR, OvO và SVM đa lớp trực tiếp

| Tiêu chí | OvR | OvO | Đa lớp trực tiếp |
| --- | --- | --- | --- |
| Ý tưởng | Một lớp đối đầu phần còn lại | So sánh từng cặp lớp | Học nhiều lớp trong một mục tiêu |
| Số bộ phân loại | \(K\) | \(K(K-1)/2\) | Tùy cách triển khai |
| Dữ liệu mỗi bộ phân loại | Toàn bộ dữ liệu | Chỉ hai lớp của cặp | Toàn bộ dữ liệu đa lớp |
| Cách kết hợp | Chọn điểm cao nhất | Bỏ phiếu hoặc tổng hợp điểm | Chọn điểm lớp cao nhất |
| Điểm mạnh | Ít mô hình, đơn giản | Tập trung từng cặp | Tối ưu quan hệ đa lớp chung |
| Hạn chế chính | Mất cân bằng dương/âm, điểm số khác thang | Nhiều mô hình, hòa phiếu | Phụ thuộc solver và biến thể |
| Thường cân nhắc | Nhiều lớp, baseline gọn | Số lớp vừa phải, SVM kernel | Cần mục tiêu đa lớp trực tiếp |

### 6.1. Ví dụ so sánh số mô hình

Với \(K=4\):

\[
N_{\mathrm{OvR}}=4,
\qquad
N_{\mathrm{OvO}}=\frac{4(4-1)}{2}=6.
\]

Với \(K=10\):

\[
N_{\mathrm{OvR}}=10,
\qquad
N_{\mathrm{OvO}}=\frac{10(10-1)}{2}=45.
\]

OvO cần nhiều bộ phân loại hơn, nhưng mỗi bộ phân loại chỉ dùng hai lớp. Vì thế, chỉ đếm số mô hình chưa đủ để kết luận chiến lược nào tốn thời gian hơn. Thời gian huấn luyện còn phụ thuộc số mẫu trong từng bài toán con, kernel, số support vectors, solver, cấu hình phần cứng và dữ liệu.

### 6.2. Chi phí dự đoán

- OvR cần tính điểm từ \(K\) bộ phân loại.
- OvO cần tính kết quả từ \(K(K-1)/2\) bộ phân loại cặp rồi tổng hợp.
- SVM đa lớp trực tiếp thường tính \(K\) điểm lớp từ một mô hình chung, nhưng chi phí cụ thể phụ thuộc kiến trúc và biểu diễn.

Với SVM kernel, chi phí dự đoán còn phụ thuộc số support vectors của từng bộ phân loại. Vì vậy, số bộ phân loại là một chỉ báo cấu trúc, không phải phép đo đầy đủ cho độ trễ.

## 7. Điểm quyết định, phiếu bầu và xác suất

### 7.1. Decision function không phải xác suất

Giá trị decision function của SVM là điểm số cho biết mẫu nằm về phía nào của ranh giới và ở mức tương đối nào theo hàm quyết định. Giá trị này không tự động là xác suất.

Ví dụ, điểm 2,0 không có nghĩa mô hình chắc chắn 200%, cũng không có nghĩa xác suất lớp đó là 0,8. Không thể diễn giải trực tiếp margin như xác suất nếu chưa có bước hiệu chỉnh phù hợp.

### 7.2. OvR tổng hợp điểm

Với OvR, mỗi lớp có một điểm \(f_k(x)\). Quy tắc phổ biến là lấy:

\[
\hat y=\arg\max_k f_k(x).
\]

Do các bộ phân loại được học độc lập, phân phối và thang điểm của chúng có thể khác nhau. Khi các điểm gần nhau, cần xem thêm confusion matrix, mẫu lỗi và calibration nếu quyết định nghiệp vụ phụ thuộc vào độ tin cậy.

### 7.3. OvO tổng hợp phiếu

OvO thường tổng hợp số phiếu từ các bộ phân loại cặp. Một số triển khai còn sử dụng điểm quyết định để phá hòa hoặc tạo một dạng điểm tổng hợp.

Kết quả **predict** là nhãn cuối cùng của chiến lược. Không nên tự viết lại phép bỏ phiếu dựa trên **decision_function** nếu chưa hiểu quy ước dấu, thứ tự lớp và cách thư viện mã hóa từng cặp.

### 7.4. Khi nào cần xác suất?

Xác suất hữu ích khi cần:

- Hiển thị mức tin cậy cho người dùng.
- Chọn hành động theo chi phí sai lầm.
- Xếp hạng và phân bổ nguồn lực.
- Kết hợp dự đoán với các nguồn thông tin khác.

Có thể hiệu chỉnh điểm SVM bằng các phương pháp như sigmoid/Platt scaling hoặc isotonic calibration. Việc hiệu chỉnh phải dùng dữ liệu validation/calibration riêng hoặc cross-validation được thiết kế đúng. Không dùng test để fit bộ hiệu chỉnh.

Với SVM, xác suất đa lớp còn phụ thuộc cách kết hợp các xác suất nhị phân hoặc cách hiệu chỉnh của thư viện. Cần kiểm tra xác suất có được chuẩn hóa theo lớp, có calibration tốt hay không và có nhất quán với nhãn dự đoán hay không.

### 7.5. Lưu ý riêng về scikit-learn SVC

**sklearn.svm.SVC** sử dụng chiến lược OvO bên trong khi huấn luyện phân loại đa lớp. Tham số **decision_function_shape** điều khiển hình dạng điểm số trả về:

- **decision_function_shape="ovo"** trả về điểm theo các cặp lớp.
- **decision_function_shape="ovr"** chuyển điểm cặp thành dạng điểm theo lớp để thuận tiện sử dụng.

**Đặt decision_function_shape="ovr" không có nghĩa SVC đã chuyển sang huấn luyện One-vs-Rest.** Chiến lược huấn luyện bên trong vẫn là OvO.

Nếu bật **probability=True**, SVC thực hiện thêm bước ước lượng xác suất, làm tăng thời gian huấn luyện. Xác suất sau hiệu chỉnh có thể không khớp hoàn toàn với nhãn từ **predict**, vì hai đầu ra được tạo theo các cơ chế khác nhau. Cần đánh giá calibration thay vì mặc định tin rằng xác suất luôn chính xác.

## 8. Dữ liệu mất cân bằng trong phân loại đa lớp

### 8.1. Mất cân bằng lớp

Giả sử tập dữ liệu có:

| Lớp | Số mẫu |
| --- | ---: |
| A | 5.000 |
| B | 2.000 |
| C | 500 |
| D | 100 |

Mô hình có thể dự đoán tốt lớp A nhưng bỏ sót phần lớn mẫu lớp D. Accuracy tổng thể vẫn có thể cao vì lớp A chiếm phần lớn dữ liệu.

Mất cân bằng ảnh hưởng đến chiến lược đa lớp theo các cách khác nhau:

- **OvR:** bộ phân loại của lớp hiếm có rất ít mẫu dương so với nhóm âm lớn.
- **OvO:** một số cặp chứa lớp hiếm có tập huấn luyện nhỏ hơn nhiều so với các cặp khác.
- **Đa lớp trực tiếp:** hàm loss tổng thể có thể bị chi phối bởi các lớp có nhiều mẫu nếu không cân nhắc trọng số phù hợp.

### 8.2. Class weight

Một cách xử lý là tăng trọng số cho lớp hiếm trong hàm mục tiêu. Trong scikit-learn, **class_weight="balanced"** có thể tự điều chỉnh trọng số dựa trên tần suất lớp của tập fit đối với các estimator hỗ trợ tham số này.

Với OvR hoặc OvO, cần hiểu trọng số được tính trong từng bài toán con như thế nào. Đừng giả định một cấu hình trọng số ở bộ bao ngoài luôn tạo ra đúng chính sách chi phí mong muốn cho mọi cặp lớp.

### 8.3. Resampling

Có thể dùng:

- **Random oversampling:** lấy thêm mẫu từ lớp hiếm.
- **Random undersampling:** giảm mẫu của lớp phổ biến.
- **SMOTE:** tạo mẫu tổng hợp từ các mẫu thuộc lớp thiểu số trong không gian đặc trưng.

Resampling chỉ được thực hiện trong training fold. Không resample validation hoặc test, vì các tập này cần phản ánh phân phối mà mô hình sẽ gặp khi đánh giá.

Với dữ liệu văn bản hoặc dữ liệu có đặc trưng rời rạc, cần kiểm tra kỹ tính hợp lý của mẫu tổng hợp. SMOTE trên một không gian đặc trưng không phù hợp có thể tạo ra điểm dữ liệu không mang ý nghĩa thực tế.

### 8.4. Chọn metric theo mục tiêu

Nên kết hợp nhiều góc nhìn:

- **Accuracy:** tỷ lệ dự đoán đúng toàn bộ.
- **Precision từng lớp:** trong số mẫu được dự đoán thuộc lớp đó, có bao nhiêu mẫu đúng.
- **Recall từng lớp:** trong số mẫu thực sự thuộc lớp đó, mô hình tìm được bao nhiêu.
- **F1 từng lớp:** cân bằng precision và recall.
- **Macro-F1:** tính F1 từng lớp rồi lấy trung bình đều, không phụ thuộc số mẫu mỗi lớp.
- **Weighted-F1:** trung bình F1 có trọng số theo số mẫu từng lớp.
- **Balanced accuracy:** trung bình recall của các lớp.
- **Confusion matrix:** cho thấy những cặp lớp thường bị nhầm lẫn.

Macro-F1 và balanced accuracy thường hữu ích khi cần coi trọng lớp hiếm. Weighted-F1 phản ánh tốt hơn hiệu năng trung bình theo quy mô dữ liệu, nhưng có thể che giấu hiệu năng kém ở lớp nhỏ.

## 9. Tiền xử lý và chia dữ liệu

### 9.1. Chuẩn hóa đặc trưng

SVM nhạy với thang đo đặc trưng, đặc biệt khi dùng kernel dựa trên khoảng cách như RBF. Nếu một đặc trưng có giá trị hàng nghìn và đặc trưng khác chỉ nằm trong khoảng 0 đến 1, đặc trưng có thang lớn có thể chi phối khoảng cách.

Standardization thường dùng:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}.
\]

Trong đó \(\mu_j\) và \(\sigma_j\) phải được ước lượng trên tập huấn luyện.

### 9.2. Tránh data leakage

Quy trình đúng:

1. Chia train và test trước.
2. Chỉ fit scaler, imputer, encoder và sampler trên training data.
3. Huấn luyện mô hình trong pipeline.
4. Dùng validation hoặc cross-validation để chọn kernel, \(C\), \(\gamma\) và chiến lược.
5. Giữ test cho đánh giá cuối cùng.

Nếu chuẩn hóa toàn bộ dữ liệu trước khi chia, thống kê từ test đã đi vào quá trình tiền xử lý. Kết quả đánh giá có thể lạc quan hơn thực tế.

### 9.3. Chọn kiểu chia phù hợp

- Dữ liệu độc lập, phân phối lớp ổn định: có thể dùng stratified split.
- Nhiều mẫu thuộc cùng người dùng, khách hàng hoặc thiết bị: cân nhắc group split để tránh cùng một nhóm xuất hiện ở cả train và test.
- Dữ liệu theo thời gian: dùng temporal split, huấn luyện trên quá khứ và đánh giá trên tương lai.

Chia ngẫu nhiên không phải lúc nào cũng phản ánh đúng tình huống triển khai.

## 10. Ví dụ Python với scikit-learn

Ví dụ dưới đây tạo dữ liệu có bốn lớp, trong đó tỷ lệ lớp không bằng nhau. Ta so sánh ba cấu hình:

1. SVC kernel RBF, dùng OvO bên trong.
2. OneVsRestClassifier bọc LinearSVC.
3. OneVsOneClassifier bọc LinearSVC.

Cả ba cấu hình dùng cùng một phép chia train/test và cùng bước chuẩn hóa trong pipeline.

~~~python
from sklearn.datasets import make_classification
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import train_test_split
from sklearn.multiclass import OneVsOneClassifier, OneVsRestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC, SVC

# Tạo dữ liệu minh họa gồm bốn lớp.
X, y = make_classification(
    n_samples=3000,
    n_features=12,
    n_informative=8,
    n_redundant=2,
    n_classes=4,
    n_clusters_per_class=1,
    weights=[0.50, 0.25, 0.15, 0.10],
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

models = {
    "SVC RBF (OvO internally)": make_pipeline(
        StandardScaler(),
        SVC(
            C=1.0,
            kernel="rbf",
            gamma="scale",
            decision_function_shape="ovr",
        ),
    ),
    "One-vs-Rest + LinearSVC": make_pipeline(
        StandardScaler(),
        OneVsRestClassifier(
            LinearSVC(C=1.0, max_iter=5000)
        ),
    ),
    "One-vs-One + LinearSVC": make_pipeline(
        StandardScaler(),
        OneVsOneClassifier(
            LinearSVC(C=1.0, max_iter=5000)
        ),
    ),
}

for name, model in models.items():
    model.fit(X_train, y_train)
    prediction = model.predict(X_test)

    print("\nModel:", name)
    print("Accuracy:", accuracy_score(y_test, prediction))
    print("Macro-F1:", f1_score(y_test, prediction, average="macro"))
    print("Weighted-F1:", f1_score(y_test, prediction, average="weighted"))
    print(
        classification_report(
            y_test,
            prediction,
            labels=[0, 1, 2, 3],
            zero_division=0,
        )
    )
    print(
        "Confusion matrix:\n",
        confusion_matrix(y_test, prediction, labels=[0, 1, 2, 3]),
    )
~~~

### 10.1. Đọc kết quả

- **Accuracy** cho biết tỷ lệ dự đoán đúng chung.
- **Macro-F1** cho biết mức cân bằng F1 giữa các lớp.
- **Weighted-F1** phản ánh F1 có xét quy mô từng lớp.
- **Classification report** giúp tìm lớp có precision hoặc recall thấp.
- **Confusion matrix** cho biết mô hình thường nhầm lớp nào với lớp nào.

Không nên chọn mô hình chỉ vì accuracy cao nhất. Nếu lớp hiếm quan trọng, hãy xem recall và F1 của lớp đó, đồng thời kiểm tra chi phí sai lầm.

### 10.2. Lưu ý khi diễn giải ví dụ

- **SVC** dùng OvO bên trong; **decision_function_shape="ovr"** chỉ thay đổi cách trình bày decision scores.
- Hai mô hình **LinearSVC** được bọc tường minh bằng OvR và OvO để thể hiện hai chiến lược.
- Các cấu hình có thể khác nhau cả ở kernel và cách tối ưu, vì vậy đây là ví dụ minh họa quy trình, không phải phép so sánh cô lập duy nhất yếu tố chiến lược.
- Muốn so sánh công bằng hơn, cần kiểm soát loại kernel, tiền xử lý, tập dữ liệu, cách chia và quy trình chọn siêu tham số.
- Dữ liệu mô phỏng không chứng minh hiệu quả trên dữ liệu thực tế.

### 10.3. Tối ưu siêu tham số

Các tham số thường cần thử:

| Tham số | Ý nghĩa |
| --- | --- |
| **C** | Mức phạt lỗi trong soft margin |
| **kernel** | Dạng ranh giới, ví dụ linear hoặc RBF |
| **gamma** | Phạm vi ảnh hưởng của một mẫu với kernel RBF |
| **class_weight** | Trọng số các lớp trong quá trình fit |
| Chiến lược đa lớp | OvR, OvO hoặc biến thể đa lớp trực tiếp |

Có thể dùng **GridSearchCV** với pipeline và **StratifiedKFold** để tìm cấu hình tốt. Nếu dữ liệu có nhóm hoặc thời gian, cần dùng splitter tương ứng thay vì mặc định chia ngẫu nhiên.

Không tối ưu tham số dựa trên test. Nếu thử nhiều chiến lược, kernel và threshold, tất cả lựa chọn phải được thực hiện trong validation hoặc cross-validation; test chỉ dùng một lần cho đánh giá cuối.

## 11. Quy trình lựa chọn chiến lược trong dự án

### Bước 1 — Xác định số lớp và mục tiêu

Đếm số lớp \(K\), kiểm tra ý nghĩa của từng nhãn và xác định lỗi nào nghiêm trọng hơn. Ví dụ, trong phát hiện giao dịch gian lận, bỏ sót lớp gian lận có thể tốn kém hơn cảnh báo nhầm.

### Bước 2 — Kiểm tra phân phối lớp

Thống kê số mẫu và tỷ lệ từng lớp. Kiểm tra xem có lớp cực hiếm hoặc lớp có rất ít dữ liệu hay không. Những lớp này cần được chú ý trong chia dữ liệu, huấn luyện và đánh giá.

### Bước 3 — Xây baseline

Bắt đầu với một cấu hình dễ kiểm soát:

- SVM tuyến tính hoặc RBF phù hợp với quy mô dữ liệu.
- Chuẩn hóa trong pipeline.
- Một chiến lược OvR hoặc OvO rõ ràng.
- Macro-F1, recall từng lớp và confusion matrix.

### Bước 4 — So sánh OvR và OvO

Giữ cùng phép chia và tiền xử lý. Ghi nhận:

- Số mô hình được tạo.
- Thời gian huấn luyện.
- Thời gian dự đoán.
- Bộ nhớ và kích thước mô hình.
- Accuracy, macro-F1, weighted-F1.
- Recall từng lớp và các cặp nhầm lẫn chính.

### Bước 5 — Xem xét SVM đa lớp trực tiếp

Nếu thư viện hỗ trợ biến thể phù hợp, huấn luyện thêm mô hình đa lớp trực tiếp. So sánh bằng cùng quy trình validation để xác định liệu mục tiêu đa lớp chung có mang lại lợi ích thực tế hay không.

### Bước 6 — Xử lý mất cân bằng

Thử class weight hoặc resampling trong training fold. Sau mỗi thay đổi, kiểm tra recall, precision, macro-F1 và chi phí sai lầm của từng lớp. Không chỉ nhìn accuracy.

### Bước 7 — Chọn mô hình và xác nhận

Chọn pipeline dựa trên validation/cross-validation. Sau khi chốt chiến lược và siêu tham số, đánh giá trên test chưa được sử dụng trong quá trình lựa chọn.

### Bước 8 — Theo dõi sau triển khai

Theo dõi tỷ lệ lớp, phân phối đặc trưng, confusion matrix khi có nhãn thật, độ trễ dự đoán và chất lượng theo từng nhóm. Khi dữ liệu thay đổi, hiệu năng đa lớp có thể giảm dù mô hình ban đầu hoạt động tốt.

## 12. Các lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Nghĩ SVM nhị phân tự xử lý mọi số lớp | Bộ phân loại cơ bản chỉ phân biệt hai phía | Chọn chiến lược OvR, OvO hoặc mục tiêu đa lớp trực tiếp |
| Nhầm decision_function_shape="ovr" với huấn luyện OvR của SVC | Đây là định dạng điểm số đầu ra; SVC vẫn huấn luyện OvO | Phân biệt chiến lược huấn luyện với hình dạng đầu ra |
| Chỉ đếm số mô hình để kết luận tốc độ | Mỗi mô hình có tập dữ liệu và số support vectors khác nhau | Đo cả thời gian fit, predict và bộ nhớ |
| Coi decision score là xác suất | Margin không tự được hiệu chỉnh | Dùng calibration nếu cần xác suất và kiểm tra calibration |
| Chỉ xem accuracy | Lớp lớn có thể che giấu recall thấp ở lớp hiếm | Xem macro-F1, recall từng lớp và confusion matrix |
| Bỏ qua hòa phiếu trong OvO | Các kết quả cặp có thể tạo vòng hoặc hòa | Kiểm tra cách thư viện phá hòa và tỷ lệ trường hợp hòa |
| Resample trước khi chia train/test | Mẫu tổng hợp hoặc bản sao có thể rò rỉ sang test | Resample bên trong training fold |
| Chuẩn hóa trên toàn bộ dữ liệu | Thống kê test đi vào preprocessing | Đặt scaler trong Pipeline |
| Dùng cùng một cách chia cho dữ liệu có nhóm/thời gian | Có thể khiến train và test không độc lập | Dùng group split hoặc temporal split phù hợp |
| Kết luận chiến lược tốt hơn từ một lần chia | Kết quả có thể phụ thuộc phép chia ngẫu nhiên | Dùng cross-validation và báo cáo độ biến thiên |

## 13. Bài tập tự luyện

### Bài 1 — Đếm số bộ phân loại

Một bài toán có 6 lớp.

1. OvR cần bao nhiêu bộ phân loại?
2. OvO cần bao nhiêu bộ phân loại?
3. Khi số lớp tăng từ 6 lên 12, số mô hình của mỗi chiến lược thay đổi ra sao?

### Bài 2 — Chọn lớp theo OvR

Một mô hình OvR trả về điểm:

| Lớp | Điểm |
| --- | ---: |
| A | 0,25 |
| B | -0,10 |
| C | 1,15 |
| D | 0,70 |

1. Mô hình chọn lớp nào?
2. Có thể kết luận xác suất lớp C bằng 1,15 hay không?
3. Nếu tất cả điểm đều âm, quy tắc argmax có còn chọn được lớp không?

### Bài 3 — Tổng hợp phiếu OvO

Với bốn lớp A, B, C, D, sáu bộ phân loại cho kết quả:

- A–B: A thắng.
- A–C: C thắng.
- A–D: A thắng.
- B–C: C thắng.
- B–D: D thắng.
- C–D: C thắng.

1. Tính số phiếu mỗi lớp.
2. Lớp nào được dự đoán?
3. Có xảy ra hòa phiếu không?

### Bài 4 — Phân tích mất cân bằng

Một tập test có 1.000 mẫu:

- Lớp A: 800 mẫu.
- Lớp B: 150 mẫu.
- Lớp C: 40 mẫu.
- Lớp D: 10 mẫu.

Một mô hình dự đoán đúng 790 mẫu A, 100 mẫu B, 10 mẫu C và 0 mẫu D.

1. Vì sao accuracy có thể chưa phản ánh đủ chất lượng mô hình?
2. Lớp D có recall bằng bao nhiêu?
3. Nêu ba metric hoặc công cụ nên xem thêm.
4. Đề xuất một cách xử lý trong training.

### Bài 5 — Hiểu SVC trong scikit-learn

Một đồng nghiệp dùng:

~~~python
SVC(decision_function_shape="ovr")
~~~

và nói rằng mô hình đã được huấn luyện theo One-vs-Rest.

1. Nhận định đó đúng hay sai?
2. SVC đa lớp sử dụng chiến lược huấn luyện nào?
3. **decision_function_shape** thay đổi điều gì?

### Đáp án tự đối chiếu

**Bài 1:**

\[
N_{\mathrm{OvR}}=6.
\]

\[
N_{\mathrm{OvO}}=\frac{6(6-1)}{2}=15.
\]

Với 12 lớp, OvR cần 12 bộ phân loại; OvO cần \(12\times11/2=66\). OvR tăng tuyến tính, OvO tăng theo bình phương số lớp.

**Bài 2:** Lớp C được chọn vì điểm 1,15 lớn nhất. Không thể xem 1,15 là xác suất vì decision score của SVM không bị giới hạn trong khoảng 0 đến 1. Nếu tất cả điểm âm, argmax vẫn chọn lớp có điểm lớn nhất; cần thận trọng khi diễn giải độ tin cậy của lựa chọn đó.

**Bài 3:** A nhận hai phiếu (thắng B và D); B không nhận phiếu; C nhận ba phiếu (thắng A, B và D); D nhận một phiếu (thắng B). C có ba phiếu, nhiều nhất; không hòa.

**Bài 4:** Accuracy có thể bị chi phối bởi lớp A và che giấu việc mô hình không phát hiện lớp D. Recall lớp D bằng \(0/10=0\). Có thể xem macro-F1, balanced accuracy, recall từng lớp và confusion matrix. Trong training có thể thử class weight hoặc resampling chỉ trong training fold, sau đó đánh giá trên validation/test giữ nguyên phân phối.

**Bài 5:** Nhận định sai. **SVC** huấn luyện đa lớp theo OvO. **decision_function_shape="ovr"** chuyển hình dạng điểm quyết định sang dạng theo lớp; nó không đổi chiến lược huấn luyện bên trong thành OvR.

## 14. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Multiclass classification** | Phân loại mẫu vào một trong \(K\geq3\) lớp. |
| **SVM nhị phân** | Học ranh giới giữa hai lớp bằng siêu phẳng và biên. |
| **One-vs-Rest (OvR)** | Một bộ phân loại cho mỗi lớp đối đầu với tất cả lớp còn lại. |
| **One-vs-One (OvO)** | Một bộ phân loại cho từng cặp lớp, kết hợp bằng bỏ phiếu hoặc điểm. |
| **Crammer-Singer** | Một dạng mục tiêu SVM đa lớp được tối ưu chung. |
| **Decision function** | Điểm quyết định hoặc margin, không mặc định là xác suất. |
| **Voting** | Tổng hợp phiếu của các bộ phân loại cặp trong OvO. |
| **Decision score** | Điểm được dùng để xếp hạng hoặc chọn lớp theo quy tắc của mô hình. |
| **Calibration** | Hiệu chỉnh điểm dự đoán thành xác suất có ý nghĩa. |
| **Macro-F1** | Trung bình F1 đều giữa các lớp. |
| **Balanced accuracy** | Trung bình recall của các lớp. |
| **Pipeline** | Đóng gói preprocessing và mô hình để tránh data leakage. |

**Kết luận:** SVM nhị phân có thể mở rộng sang phân loại nhiều lớp bằng cách phân rã thành các bài toán nhị phân hoặc dùng mục tiêu đa lớp trực tiếp. OvR cần \(K\) bộ phân loại và thường gọn khi số lớp lớn; OvO cần \(K(K-1)/2\) bộ phân loại, tập trung vào từng cặp lớp và tổng hợp kết quả bằng bỏ phiếu; Crammer-Singer học quan hệ giữa các lớp trong một mục tiêu chung. Lựa chọn phù hợp phải dựa trên số lớp, phân phối dữ liệu, chi phí huấn luyện và dự đoán, chất lượng từng lớp và quy trình đánh giá. Hãy chuẩn hóa trong pipeline, xử lý mất cân bằng chỉ trên training data, phân biệt decision score với xác suất và giữ test độc lập cho đánh giá cuối cùng.
