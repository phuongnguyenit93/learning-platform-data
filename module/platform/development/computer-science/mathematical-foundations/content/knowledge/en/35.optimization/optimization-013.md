# Điều chuẩn và đánh đổi giữa độ khớp với độ ổn định

Một mô hình có thể khớp dữ liệu rất sát nhưng thay đổi mạnh chỉ vì dữ liệu bị nhiễu một lượng nhỏ. Điều này thường xảy ra khi có ít thông tin, nhiều nghiệm gần tương đương hoặc các hướng của bài toán có độ nhạy cao.

**Điều chuẩn** bổ sung một tiêu chí hoặc một ràng buộc để ưu tiên những nghiệm có cấu trúc mong muốn, chẳng hạn hệ số nhỏ, nghiệm trơn hoặc ít thành phần khác không. Đổi lại, nghiệm có thể không khớp dữ liệu sát như trước.

Bài học này xây dựng đánh đổi đó bằng các mô hình tối ưu cụ thể. Ta sẽ thấy điều chuẩn có thể giảm độ nhạy, nhưng không tự bảo đảm kết quả gần đại lượng đúng hơn trong mọi trường hợp.

## 1. Độ khớp tốt chưa đủ để xác định một nghiệm đáng tin cậy

Xét mô hình tuyến tính:

\[
A\mathbf x\approx\mathbf b,
\]

với \(A\in\mathbb R^{m\times n}\), dữ liệu \(\mathbf b\in\mathbb R^m\) và tham số cần tìm \(\mathbf x\in\mathbb R^n\).

Một tiêu chí khớp dữ liệu là:

\[
F(\mathbf x)=\frac12\|A\mathbf x-\mathbf b\|_2^2.
\]

Giảm \(F\) tạo nghiệm có đầu ra mô hình gần dữ liệu quan sát. Nhưng nếu \(A\) có một hướng \(\mathbf v\ne\mathbf0\) với \(A\mathbf v\) rất nhỏ, thay đổi lớn của tham số theo hướng đó có thể chỉ thay đổi dữ liệu dự đoán rất ít.

Nếu \(A\mathbf v=\mathbf0\), ta có:

\[
A(\mathbf x+t\mathbf v)=A\mathbf x
\]

với mọi \(t\). Dữ liệu không phân biệt được những tham số này. Nếu \(A\mathbf v\) chỉ gần bằng \(0\), nhiễu nhỏ trong dữ liệu có thể khiến nghiệm dịch chuyển đáng kể theo hướng \(\mathbf v\).

Vì vậy, cần phân biệt:

- Khớp tốt các dữ liệu đang có.
- Xác định chính xác tham số hoặc đối tượng cần khôi phục.
- Ít thay đổi khi đầu vào bị nhiễu nhỏ.

Ba mục tiêu có liên hệ nhưng không đồng nhất.

## 2. Mô hình điều chuẩn cơ bản

Một dạng tổng quát là:

\[
\boxed{\min_{\mathbf x}\quad
F(\mathbf x)+\lambda R(\mathbf x),}
\qquad\lambda\ge0.
\]

Trong đó:

- \(F\) đo mức không khớp dữ liệu hoặc chi phí chính của bài toán.
- \(R\) là hàm điều chuẩn, thể hiện cấu trúc muốn ưu tiên.
- \(\lambda\) quyết định mức đánh đổi giữa hai tiêu chí.

Ví dụ:

\[
F(\mathbf x)=\frac12\|A\mathbf x-\mathbf b\|_2^2,
\qquad
R(\mathbf x)=\frac12\|\mathbf x\|_2^2.
\]

Khi \(\lambda=0\), bài toán chỉ tối ưu độ khớp. Khi \(\lambda>0\), nghiệm có độ lớn quá cao phải trả thêm chi phí.

Điều chuẩn không phải một thao tác làm tròn kết quả cuối cùng. Nó thay đổi chính bài toán tối ưu và có thể thay đổi nghiệm ngay cả trong số học chính xác.

## 3. Ridge: phạt bình phương độ lớn tham số

Xét:

\[
J_\lambda(\mathbf x)
=\frac12\|A\mathbf x-\mathbf b\|_2^2
+\frac\lambda2\|\mathbf x\|_2^2.
\]

Gradient là:

\[
\nabla J_\lambda(\mathbf x)
=A^T(A\mathbf x-\mathbf b)+\lambda\mathbf x.
\]

Điểm cực tiểu thỏa:

\[
\boxed{(A^TA+\lambda I)\mathbf x_\lambda=A^T\mathbf b.}
\]

Với \(\lambda>0\), với mọi \(\mathbf v\ne\mathbf0\):

\[
\mathbf v^T(A^TA+\lambda I)\mathbf v
=\|A\mathbf v\|_2^2+\lambda\|\mathbf v\|_2^2>0.
\]

Do đó, ma trận Hessian xác định dương, hàm mục tiêu lồi nghiêm ngặt và bài toán có nghiệm cực tiểu duy nhất.

Có thể viết về mặt toán học:

\[
\mathbf x_\lambda
=(A^TA+\lambda I)^{-1}A^T\mathbf b.
\]

Công thức nghịch đảo giúp phân tích. Khi cài đặt, thường giải hệ hoặc dùng phân rã phù hợp thay vì tạo ma trận nghịch đảo tường minh. Tính đúng của công thức và chất lượng của cách giải số là hai vấn đề cần xét riêng.

Nếu \(\lambda=0\), tính duy nhất phụ thuộc vào hạng của \(A\). Không thể giữ nguyên bảo đảm xác định dương chỉ vì đã viết được phương trình chuẩn.

## 4. Ví dụ một chiều: ổn định hơn có thể khớp kém hơn

Xét bài toán:

\[
\varepsilon x\approx b,
\qquad \varepsilon>0.
\]

Không điều chuẩn, nghiệm là:

\[
x_0=\frac b\varepsilon.
\]

Nếu dữ liệu đổi thêm \(\delta b\), nghiệm đổi:

\[
\delta x_0=\frac{\delta b}{\varepsilon}.
\]

Khi \(\varepsilon\) nhỏ, nhiễu bị khuếch đại mạnh.

Thêm điều chuẩn:

\[
\min_x\quad
\frac12(\varepsilon x-b)^2+\frac\lambda2x^2.
\]

Lấy đạo hàm cho:

\[
\boxed{x_\lambda=\frac{\varepsilon b}{\varepsilon^2+\lambda}.}
\]

Độ thay đổi theo dữ liệu là:

\[
\delta x_\lambda
=\frac{\varepsilon}{\varepsilon^2+\lambda}\delta b.
\]

Với \(\lambda>0\), hệ số khuếch đại nhỏ hơn \(1/\varepsilon\). Tuy nhiên, nếu dữ liệu không nhiễu và \(b=\varepsilon x^*\), ta có:

\[
x_\lambda
=\frac{\varepsilon^2}{\varepsilon^2+\lambda}x^*.
\]

Nghiệm bị kéo về \(0\). Sai lệch do điều chuẩn là:

\[
x_\lambda-x^*
=-\frac{\lambda}{\varepsilon^2+\lambda}x^*.
\]

Điều chuẩn giảm độ nhạy nhưng tạo sai lệch đối với nghiệm mục tiêu.

### Minh họa bằng số

Cho \(\varepsilon=0,01\), nghiệm thật \(x^*=2\), dữ liệu không nhiễu \(b=0,02\). Giả sử dữ liệu quan sát thành \(0,021\).

| \(\lambda\) | Nghiệm với dữ liệu không nhiễu | Nghiệm với dữ liệu quan sát | Độ đổi do nhiễu |
|---:|---:|---:|---:|
| \(0\) | \(2\) | \(2,1\) | \(0,1\) |
| \(10^{-6}\) | Khoảng \(1,980198\) | Khoảng \(2,079208\) | Khoảng \(0,099010\) |
| \(10^{-4}\) | \(1\) | \(1,05\) | \(0,05\) |

Hệ số lớn hơn làm nghiệm ít đổi hơn khi nhiễu xuất hiện. Nhưng với \(\lambda=10^{-4}\), kết quả \(1,05\) lại xa nghiệm thật \(2\) hơn kết quả không điều chuẩn \(2,1\).

Ví dụ này ngăn một kết luận quá mạnh: **giảm độ nhạy không đồng nghĩa luôn giảm sai số tổng đối với nghiệm thật**. Lựa chọn mức điều chuẩn cần xét cả phần sai lệch được tạo thêm.

## 5. Điều chuẩn tác động khác nhau theo từng hướng

Nếu viết phân rã giá trị kỳ dị của \(A\), mỗi giá trị kỳ dị \(\sigma_i\) mô tả mức khuếch đại của một hướng tham số sang dữ liệu.

Trong một hướng có \(\sigma_i>0\):

- Nghịch đảo không điều chuẩn dùng hệ số \(1/\sigma_i\).
- Ridge dùng hệ số \(\sigma_i/(\sigma_i^2+\lambda)\).

Khi \(\sigma_i\) rất nhỏ, hệ số \(1/\sigma_i\) rất lớn. Hệ số ridge hạn chế sự khuếch đại đó. Với \(\lambda>0\):

\[
\frac{\sigma_i}{\sigma_i^2+\lambda}
\le\frac1{2\sqrt\lambda},
\]

vì \((\sigma_i-\sqrt\lambda)^2\ge0\).

Những hướng có dữ liệu yếu được làm giảm ảnh hưởng mạnh hơn. Đây là một cách hiểu điều chuẩn như một bộ lọc thông tin nhạy.

Nếu một hướng hoàn toàn nằm trong không gian không của \(A\), dữ liệu không có thông tin về thành phần đó. Điều chuẩn chọn một đại diện theo ưu tiên của mình; nó không chứng minh thành phần thật của đối tượng bằng giá trị đã chọn.

## 6. Đánh đổi có một tính chất đơn điệu

Đặt:

\[
\mathbf x_1\in\arg\min_{\mathbf x}
\{F(\mathbf x)+\lambda_1R(\mathbf x)\},
\]

\[
\mathbf x_2\in\arg\min_{\mathbf x}
\{F(\mathbf x)+\lambda_2R(\mathbf x)\},
\qquad0\le\lambda_1<\lambda_2.
\]

Giả sử các nghiệm cực tiểu toàn cục này tồn tại. Theo tính tối ưu:

\[
F(\mathbf x_1)+\lambda_1R(\mathbf x_1)
\le F(\mathbf x_2)+\lambda_1R(\mathbf x_2),
\]

\[
F(\mathbf x_2)+\lambda_2R(\mathbf x_2)
\le F(\mathbf x_1)+\lambda_2R(\mathbf x_1).
\]

Cộng hai bất đẳng thức và rút gọn:

\[
(\lambda_2-\lambda_1)
\bigl(R(\mathbf x_2)-R(\mathbf x_1)\bigr)\le0.
\]

Vì vậy:

\[
R(\mathbf x_2)\le R(\mathbf x_1).
\]

Thay lại bất đẳng thức đầu cho:

\[
F(\mathbf x_1)\le F(\mathbf x_2).
\]

Như vậy, khi tăng mức điều chuẩn, giá trị phạt tại nghiệm tối ưu không tăng, còn mức không khớp dữ liệu không giảm. Hai quan hệ có thể là bằng nhau, không nhất thiết thay đổi nghiêm ngặt.

Đây là quan hệ giữa **độ khớp** và **tiêu chí phạt**. Nó chưa chứng minh sai số trên dữ liệu mới hoặc sai số với nghiệm thật đơn điệu theo \(\lambda\).

## 7. Góc nhìn bằng ràng buộc

Một cách đặt bài toán khác là:

\[
\min_{\mathbf x}\ F(\mathbf x)
\quad\text{với điều kiện }R(\mathbf x)\le\tau.
\]

Ở đây, thay vì trả chi phí cho độ phức tạp, ta đặt một ngân sách trực tiếp cho nó.

Nếu \(\mathbf x_\lambda\) tối ưu bài toán có phạt và chọn \(\tau=R(\mathbf x_\lambda)\), thì \(\mathbf x_\lambda\) cũng tối ưu độ khớp trong miền \(R(\mathbf x)\le\tau\). Nếu có một điểm trong miền này khớp tốt hơn, tổng \(F+\lambda R\) tại điểm đó cũng nhỏ hơn, trái tính tối ưu.

Chiều chuyển ngược từ một bài toán ràng buộc sang một hệ số phạt cần các điều kiện thích hợp nếu muốn có bảo đảm tổng quát. Không nên mặc nhiên xem mỗi mức \(\tau\) luôn tương ứng duy nhất với một \(\lambda\).

Trong mô hình ridge, tập \(\|\mathbf x\|_2\le c\) là một quả cầu. Giới hạn độ lớn tham số giúp loại các nghiệm có hệ số quá lớn dù chúng chỉ cải thiện rất ít độ khớp.

## 8. Chọn hàm điều chuẩn theo cấu trúc cần ưu tiên

### Phạt bình phương chuẩn hai

\[
R(\mathbf x)=\frac12\|\mathbf x\|_2^2.
\]

Nó ưu tiên nghiệm có độ lớn nhỏ và có dạng trơn, thuận tiện cho nhiều bài toán lồi. Ridge thường làm giảm hệ số liên tục, nhưng không chủ ý đặt nhiều hệ số bằng đúng \(0\).

### Phạt chuẩn một

\[
R(\mathbf x)=\|\mathbf x\|_1=\sum_i|x_i|.
\]

Chuẩn một có thể tạo nghiệm thưa, tức nhiều thành phần bằng \(0\). Một ví dụ một chiều là:

\[
\min_x\quad\frac12(x-b)^2+\lambda|x|.
\]

Nghiệm là:

\[
x_\lambda=
\begin{cases}
b-\lambda,&b>\lambda,\\
0,&|b|\le\lambda,\\
b+\lambda,&b<-\lambda.
\end{cases}
\]

Các giá trị nhỏ về độ lớn bị đưa về \(0\), còn các giá trị lớn bị kéo về phía \(0\). Hàm trị tuyệt đối không khả vi tại \(0\), nên không thể giải toàn bộ bài toán chỉ bằng việc đặt đạo hàm thông thường bằng \(0\) mà bỏ qua điểm này.

### Phạt độ không trơn

Nếu \(\mathbf x\) là các giá trị trên một dãy vị trí, có thể phạt chênh lệch lân cận:

\[
R(\mathbf x)=\frac12\sum_{i=1}^{n-1}(x_{i+1}-x_i)^2.
\]

Mô hình ưu tiên các nghiệm ít thay đổi đột ngột. Nhưng nếu đối tượng thật có biên hoặc bước nhảy, phạt quá mạnh có thể làm mờ những cấu trúc cần giữ.

Điều chuẩn là một ưu tiên có nội dung. “Hệ số nhỏ”, “nghiệm thưa” và “nghiệm trơn” không phải cùng một giả thiết về đối tượng.

## 9. Điều chuẩn quanh một giá trị tham chiếu

Một dạng tổng quát hơn là:

\[
\min_{\mathbf x}\quad
\frac12\|A\mathbf x-\mathbf b\|_2^2
+\frac\lambda2\|L(\mathbf x-\mathbf x_0)\|_2^2.
\]

Trong đó:

- \(\mathbf x_0\) là trạng thái hoặc tham số tham chiếu.
- \(L\) xác định loại sai lệch bị phạt.

Nếu \(L=I\), nghiệm bị kéo về \(\mathbf x_0\). Nếu \(L\) lấy sai phân giữa các thành phần, mô hình phạt độ gồ ghề thay vì trực tiếp phạt toàn bộ độ lớn.

Với \(\lambda>0\), tính duy nhất trong mô hình bình phương này đòi hỏi:

\[
\ker(A)\cap\ker(L)=\{\mathbf0\}.
\]

Thật vậy, Hessian là \(A^TA+\lambda L^TL\), và:

\[
\mathbf v^T(A^TA+\lambda L^TL)\mathbf v
=\|A\mathbf v\|_2^2+\lambda\|L\mathbf v\|_2^2.
\]

Biểu thức chỉ dương với mọi \(\mathbf v\ne\mathbf0\) nếu không có một hướng khác không đồng thời bị cả hai phần bỏ qua.

Vì vậy, “thêm một số hạng điều chuẩn” chưa tự bảo đảm nghiệm duy nhất. Cần xem chính xác nó phạt những hướng nào.

## 10. Thang đo ảnh hưởng ý nghĩa của mức phạt

Giả sử mô hình có một đặc trưng \(z\) với hệ số \(c\). Nếu đổi cách ghi thành \(z'=100z\), cùng một dự đoán cần hệ số \(c'=c/100\).

Phần dự đoán giữ nguyên:

\[
cz=c'z'.
\]

Nhưng phạt bình phương thay từ \(c^2\) thành \(c^2/10000\). Cùng một mức \(\lambda\) không còn thể hiện cùng một ưu tiên về tác động của đặc trưng.

Đó là lý do phải xác định đơn vị, thang biến và chính sách chuẩn hóa trước khi diễn giải độ lớn hệ số. Khi có nhiều loại đặc trưng, có thể cần trọng số phạt khác nhau hoặc một phép chuẩn hóa được lựa chọn theo bài toán.

### Quy ước tổng và trung bình

Hai hàm mất mát:

\[
F_{\mathrm{sum}}=\frac12\sum_{i=1}^{m}r_i^2,
\qquad
F_{\mathrm{mean}}=\frac1{2m}\sum_{i=1}^{m}r_i^2
\]

khác nhau một hệ số \(m\). Nếu đổi từ tổng sang trung bình mà vẫn giữ nguyên số hạng \(\lambda R\), mức điều chuẩn tương đối đã thay đổi.

Để giữ nguyên nghiệm của mục tiêu ban đầu sau khi chia toàn bộ mục tiêu cho \(m\), hệ số trước \(R\) cũng phải chia cho \(m\). Vì vậy, không nên so sánh trực tiếp giá trị \(\lambda\) giữa hai công thức mà chưa kiểm tra quy ước của chúng.

## 11. Sai lệch và biến thiên: diễn giải có điều kiện

Nếu dữ liệu có nhiễu ngẫu nhiên, nghiệm ước lượng cũng là một đại lượng ngẫu nhiên. Với nghiệm thật cố định \(\mathbf x^*\) và các kỳ vọng hữu hạn phù hợp:

\[
\mathbb E\|\widehat{\mathbf x}-\mathbf x^*\|_2^2
=
\|\mathbb E\widehat{\mathbf x}-\mathbf x^*\|_2^2
+
\mathbb E\|\widehat{\mathbf x}-\mathbb E\widehat{\mathbf x}\|_2^2.
\]

Hai phần là:

- Bình phương sai lệch của giá trị trung bình so với nghiệm thật.
- Mức biến thiên của nghiệm quanh giá trị trung bình.

Điều chuẩn thường được dùng để giảm biến thiên do nhiễu, đổi lại tạo thêm sai lệch. Nhưng muốn khẳng định sai số kỳ vọng giảm cần có giả thiết về dữ liệu, nhiễu và đối tượng thật.

Ví dụ một chiều ở trên đã cho thấy một mức phạt quá mạnh có thể tạo sai lệch lớn hơn lợi ích giảm nhiễu. Không nên dùng khẩu hiệu “điều chuẩn chống khớp quá mức” thay cho việc xác định tiêu chí đánh giá và mức phạt.

Nếu mục tiêu thực sự là dự đoán \(A\mathbf x\), sai số tham số và sai số dự đoán còn có thể khác nhau. Một hướng tham số khó xác định có thể ảnh hưởng rất ít tới dự đoán trong miền dữ liệu hiện tại, nhưng quan trọng khi dự đoán ngoài miền đó.

## 12. Chọn hệ số điều chuẩn bằng bằng chứng phù hợp

Không có một giá trị \(\lambda\) luôn tốt cho mọi dữ liệu và thang đo. Một quy trình có thể gồm:

1. Chọn một tập mức phạt theo nhiều thang độ lớn.
2. Giải bài toán ở mỗi mức với tiêu chí dừng phù hợp.
3. Ghi riêng độ không khớp dữ liệu, giá trị phạt và chỉ số đánh giá mục tiêu.
4. Đối chiếu độ nhạy khi dữ liệu hoặc tham số thay đổi trong phạm vi hợp lý.
5. Chọn mức dựa trên thông tin độc lập với việc chỉ giảm sai số khớp dữ liệu đang dùng.

### Khi có dữ liệu đánh giá

Có thể đánh giá trên dữ liệu không dùng để khớp. Cách chia dữ liệu phải phù hợp cấu trúc bài toán, chẳng hạn giữ đúng thứ tự hoặc nhóm khi các quan sát phụ thuộc nhau. Nếu dùng chính dữ liệu đánh giá nhiều lần để chọn mô hình, vai trò độc lập của nó cần được xem xét.

### Khi biết mức nhiễu

Một hướng là chọn mức phạt để độ không khớp phù hợp với lượng nhiễu đã biết theo một mô hình. Mức không khớp gần bằng \(0\) có thể cho thấy mô hình đang cố giải thích cả nhiễu, nhưng diễn giải này phụ thuộc tính đúng của mô hình nhiễu và sai số mô hình.

### Khi khảo sát đường đánh đổi

Có thể vẽ độ không khớp theo giá trị phạt hoặc độ lớn nghiệm. Một vùng thay đổi nhanh giúp nhận diện các lựa chọn cần xem xét. Hình dạng đồ thị là công cụ khảo sát, chưa tự chứng minh mức được chọn tối ưu cho mục tiêu thực tế.

Nên ghi rõ tiêu chí lựa chọn để người đọc phân biệt “tối ưu mục tiêu có điều chuẩn” với “tốt nhất cho nhiệm vụ cuối cùng”.

## 13. Điều chuẩn khác tham số bước của thuật toán

Trong cập nhật gradient:

\[
\mathbf x_{k+1}
=\mathbf x_k-\alpha\nabla J_\lambda(\mathbf x_k),
\]

hai tham số có vai trò khác nhau:

- \(\lambda\) thay đổi hàm mục tiêu và nghiệm tối ưu cần tìm.
- \(\alpha\) điều khiển cách thuật toán tiến tới nghiệm của mục tiêu đó.

Tăng \(\lambda\) có thể làm hệ bình phương thuận lợi hơn về điều kiện số. Nếu các trị riêng nhỏ nhất và lớn nhất của \(A^TA\) là \(\mu_{\min}\) và \(\mu_{\max}\), với \(\lambda>0\), số điều kiện theo chuẩn hai của Hessian là:

\[
\frac{\mu_{\max}+\lambda}{\mu_{\min}+\lambda}.
\]

Tuy nhiên, đây là việc giải **một bài toán đã thay đổi**. Không nên tăng phạt chỉ để bộ giải chạy dễ hơn rồi coi nghiệm mới là nghiệm chính xác của bài toán ban đầu.

Ngược lại, giảm bước cập nhật không tự bổ sung cùng một loại ưu tiên như ridge. Một thuật toán hội tụ ổn định về mặt số và một mô hình ít nhạy với dữ liệu là hai vấn đề cần đánh giá riêng.

## 14. Kiểm tra một kết quả có điều chuẩn

Trước khi sử dụng kết quả, cần đối chiếu:

- **Mục tiêu đúng:** hàm mất mát, hàm phạt và hệ số có khớp công thức đã công bố không?
- **Thang đo đúng:** đơn vị, chuẩn hóa và quy ước tổng hoặc trung bình đã được giữ nhất quán chưa?
- **Giải đủ chính xác:** bộ giải đã đáp ứng tiêu chí của bài toán có điều chuẩn hay chỉ dừng vì hết ngân sách?
- **Độ khớp:** dữ liệu nào còn sai lệch và mức sai lệch có phù hợp mục tiêu không?
- **Độ nhạy:** nhiễu đầu vào nhỏ làm nghiệm thay đổi ra sao?
- **Sai lệch mô hình:** loại nghiệm được ưu tiên có thể loại bỏ cấu trúc thật nào?
- **Đánh giá độc lập:** có bằng chứng ngoài giá trị mục tiêu trên dữ liệu khớp không?

Một chỉ số duy nhất như \(J_\lambda\) không cho phép so sánh trực tiếp các mức \(\lambda\) như thể chúng tối ưu cùng một hàm mục tiêu. Hãy báo riêng \(F\), \(R\) và tiêu chí nhiệm vụ.

## 15. Bài tập thực hành

### Bài 1 — Giải bài toán ridge một chiều

Giải:

\[
\min_x\quad\frac12(2x-6)^2+\frac\lambda2x^2,
\qquad\lambda\ge0.
\]

**Gợi ý kết quả.** Đạo hàm cho \((4+\lambda)x=12\), nên \(x_\lambda=12/(4+\lambda)\). Với \(\lambda=0\), nghiệm bằng \(3\); khi tăng \(\lambda\), nghiệm bị kéo về \(0\).

### Bài 2 — Phân biệt hai loại cải thiện

Một mức điều chuẩn làm nghiệm thay đổi ít hơn trước nhiễu nhưng làm sai số so với nghiệm thật tăng. Điều đó có mâu thuẫn không?

**Gợi ý.** Không. Độ nhạy đã giảm, nhưng sai lệch do ưu tiên điều chuẩn có thể lớn hơn lợi ích giảm nhiễu.

### Bài 3 — Chuẩn một

Với bài toán \(\frac12(x-b)^2+\lambda|x|\), tìm nghiệm khi \(b=0,3\), \(\lambda=0,5\), rồi khi \(b=2\), \(\lambda=0,5\).

**Gợi ý kết quả.** Lần lượt bằng \(0\) và \(1,5\). Trường hợp đầu minh họa việc tạo hệ số bằng đúng \(0\).

### Bài 4 — Điều chuẩn không nhìn mọi hướng

Cho \(A\) là ma trận không và \(L\) chỉ lấy các sai phân \(x_{i+1}-x_i\). Vì sao \(\lambda>0\) chưa bảo đảm nghiệm duy nhất?

**Gợi ý.** Mọi vectơ hằng đều nằm trong \(\ker(L)\), đồng thời nằm trong \(\ker(A)\). Có nhiều nghiệm cho cùng giá trị phạt bằng \(0\).

### Bài 5 — Đổi quy ước mất mát

Mục tiêu ban đầu là \(F_{\mathrm{sum}}+0,1R\) với \(100\) quan sát. Nếu đổi mất mát thành \(F_{\mathrm{sum}}/100\), cần hệ số phạt nào để giữ cùng tập nghiệm?

**Gợi ý kết quả.** Chia toàn bộ mục tiêu cho \(100\), được hệ số \(0,001\) trước \(R\).

### Bài 6 — Đơn điệu theo mức phạt

Nếu tăng \(\lambda\) nhưng nghiệm mới có giá trị \(R\) lớn hơn hẳn, trong khi cả hai nghiệm được tuyên bố là cực tiểu toàn cục của cùng các hàm \(F,R\), điều gì cần kiểm tra?

**Gợi ý.** Kiểm tra cách tính mục tiêu, quy ước hệ số, độ chính xác giải và việc có thực sự tìm cực tiểu toàn cục không. Quan hệ tối ưu đã chứng minh yêu cầu \(R\) không tăng trong điều kiện đó.

## 16. Quy trình lập luận về đánh đổi

Một bản trình bày đầy đủ có thể đi theo trình tự:

1. Xác định đại lượng cần khớp và mục tiêu cuối cùng của bài toán.
2. Chỉ ra vì sao dữ liệu hoặc mô hình hiện tại tạo nghiệm nhạy, không duy nhất hoặc quá phức tạp.
3. Chọn hàm điều chuẩn và giải thích cấu trúc được ưu tiên.
4. Viết đầy đủ mục tiêu, miền và thang đo.
5. Phân tích sự tồn tại, tính duy nhất và độ nhạy khi có thể.
6. Đánh giá đồng thời lợi ích giảm biến thiên và sai lệch được thêm vào.
7. Chọn mức phạt bằng tiêu chí phù hợp, rồi báo riêng độ khớp và mức phạt.

Điều chuẩn đưa một ưu tiên toán học vào cách chọn nghiệm. Nó hữu ích khi ưu tiên đó phù hợp đối tượng và được cân bằng với dữ liệu. Kết luận đáng tin cậy cần nói rõ nghiệm đã khớp tốt đến đâu, ổn định theo nghĩa nào và những cấu trúc nào có thể bị làm giảm hoặc mất đi vì mức phạt đã chọn.