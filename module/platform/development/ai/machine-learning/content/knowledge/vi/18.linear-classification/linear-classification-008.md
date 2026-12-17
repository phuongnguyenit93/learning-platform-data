# Perceptron và liên hệ với bộ phân loại tuyến tính

Trong mô-đun **AI_MACHINE_LEARNING**, một bài toán phân loại cần chuyển dữ liệu thực tế thành đặc trưng, học quy tắc phân biệt các lớp và đánh giá khả năng khái quát trên những mẫu chưa thấy. **Perceptron** là một trong những thuật toán phân loại tuyến tính cơ bản nhất: nó dùng một siêu phẳng để chia không gian đặc trưng thành các vùng dự đoán, rồi cập nhật trọng số khi gặp mẫu bị phân loại sai.

Perceptron giúp hiểu rõ mối liên hệ giữa đặc trưng, trọng số, bias và ranh giới quyết định. Nó cũng là nền tảng để so sánh các bộ phân loại tuyến tính như Logistic Regression và Linear SVM. Tuy nhiên, Perceptron có giới hạn rõ ràng: thuật toán hội tụ trong điều kiện dữ liệu phân tách tuyến tính, không trực tiếp tối ưu xác suất và có thể dao động khi dữ liệu chồng lấp hoặc có nhãn nhiễu.

Bài thuộc chương **Phân loại tuyến tính**, tập trung vào Perceptron và liên hệ với bộ phân loại tuyến tính. Người học sẽ đi từ hình học của siêu phẳng đến quy tắc cập nhật, định lý hội tụ, cách xử lý nhiều lớp, thực hành bằng scikit-learn và đánh giá giới hạn khi áp dụng vào dữ liệu thực tế.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Mô tả bộ phân loại tuyến tính bằng hàm điểm số và siêu phẳng quyết định.
2. Giải thích vai trò của vector trọng số, bias và dấu của điểm số.
3. Trình bày quy tắc cập nhật Perceptron cho nhãn nhị phân -1 và +1.
4. Giải thích điều kiện hội tụ trên dữ liệu phân tách tuyến tính và giới hạn khi dữ liệu không phân tách được.
5. Phân biệt Perceptron với Logistic Regression, Linear SVM và hồi quy bình phương tối thiểu.
6. Mô tả cách mở rộng Perceptron sang nhiều lớp.
7. Xây dựng pipeline huấn luyện và đánh giá Perceptron bằng scikit-learn.
8. Nhận diện ảnh hưởng của chuẩn hóa, mất cân bằng lớp, nhãn nhiễu và leakage.
9. Chọn trường hợp phù hợp để dùng Perceptron làm baseline hoặc mô hình tuyến tính đơn giản.

## 2. Bộ phân loại tuyến tính

Giả sử mỗi mẫu được biểu diễn bằng vector đặc trưng:

\[
\mathbf{x}=[x_1,x_2,\ldots,x_p]^\top\in\mathbb{R}^p.
\]

Một bộ phân loại tuyến tính nhị phân tính điểm:

\[
f(\mathbf{x})=\mathbf{w}^\top\mathbf{x}+b,
\]

trong đó:

- \(\mathbf{w}=[w_1,\ldots,w_p]^\top\) là vector trọng số;
- \(b\) là bias, còn gọi là intercept;
- \(f(\mathbf{x})\) là điểm số có dấu của mẫu.

Quy tắc dự đoán nhị phân cơ bản:

\[
\hat y=
\begin{cases}
+1,& f(\mathbf{x})\ge 0,\\
-1,& f(\mathbf{x})<0.
\end{cases}
\]

Ranh giới quyết định là tập điểm thỏa:

\[
\mathbf{w}^\top\mathbf{x}+b=0.
\]

Trong không gian hai chiều, ranh giới này là một đường thẳng; trong không gian ba chiều, nó là một mặt phẳng; trong không gian \(p\) chiều, nó là một **siêu phẳng**.

### 2.1. Ý nghĩa hình học của trọng số

Vector \(\mathbf{w}\) vuông góc với siêu phẳng quyết định. Nó xác định hướng mà điểm số tăng nhanh nhất.

- Nếu \(f(\mathbf{x})>0\), mẫu nằm về phía được dự đoán là lớp +1.
- Nếu \(f(\mathbf{x})<0\), mẫu nằm về phía được dự đoán là lớp -1.
- Nếu \(f(\mathbf{x})=0\), mẫu nằm ngay trên ranh giới.

Độ lớn của \(f(\mathbf{x})\) không tự động là xác suất. Nó phụ thuộc vào thang đo đặc trưng và độ lớn vector trọng số. Với \(\mathbf{w}\ne0\), khoảng cách hình học có dấu từ điểm \(\mathbf{x}\) tới siêu phẳng là:

\[
d(\mathbf{x},H)=
\frac{\mathbf{w}^\top\mathbf{x}+b}{\|\mathbf{w}\|_2}.
\]

Dấu cho biết phía của ranh giới; trị tuyệt đối cho biết khoảng cách vuông góc. Một điểm có điểm số lớn chưa chắc có xác suất đúng cao nếu mô hình chưa được hiệu chỉnh.

### 2.2. Vai trò của bias

Nếu \(b=0\), siêu phẳng bắt buộc đi qua gốc tọa độ. Điều này có thể hạn chế mô hình khi dữ liệu cần một ranh giới dịch chuyển.

Bias cho phép ranh giới dịch chuyển mà không phải thay đổi hướng \(\mathbf{w}\). Có thể hấp thụ bias vào vector trọng số bằng cách thêm một đặc trưng hằng:

\[
\tilde{\mathbf{x}}=
[x_1,\ldots,x_p,1]^\top,\qquad
\tilde{\mathbf{w}}=
[w_1,\ldots,w_p,b]^\top.
\]

Khi đó:

\[
f(\mathbf{x})=\tilde{\mathbf{w}}^\top\tilde{\mathbf{x}}.
\]

Cách viết này hữu ích khi suy luận về thuật toán cập nhật và định lý hội tụ.

### 2.3. Bộ phân loại tuyến tính có thể tạo ranh giới phi tuyến trong không gian gốc

“Tuyến tính” mô tả tính tuyến tính theo biểu diễn đầu vào mà mô hình nhận được. Nếu ta biến đổi dữ liệu qua ánh xạ đặc trưng \(\phi(\mathbf{x})\), mô hình có thể là:

\[
f(\mathbf{x})=\mathbf{w}^\top\phi(\mathbf{x})+b.
\]

Ví dụ, với \(\phi(x)=[x,x^2]\), ranh giới tuyến tính trong không gian đặc trưng có thể tương ứng với một ranh giới cong theo \(x\) ban đầu. Perceptron vẫn tuyến tính theo các trọng số trên không gian đã biến đổi.

Điều này không có nghĩa Perceptron tự động học ra mọi phép biến đổi phi tuyến. Người xây dựng mô hình phải chọn đặc trưng hoặc một phương pháp khác phù hợp với bài toán.

## 3. Perceptron là gì?

Perceptron là thuật toán học có giám sát dùng các mẫu được gán nhãn để tìm một ranh giới tuyến tính phân biệt hai lớp. Thuật toán có tính **mistake-driven**: khi mẫu được phân loại đúng, trọng số thường không đổi; khi mẫu bị phân loại sai hoặc nằm trên ranh giới theo quy ước cập nhật, thuật toán điều chỉnh trọng số để đẩy điểm số về phía nhãn đúng.

Với nhãn:

\[
y_i\in\{-1,+1\},
\]

điểm số của mẫu thứ \(i\) là:

\[
f(\mathbf{x}_i)=\mathbf{w}^\top\mathbf{x}_i+b.
\]

Một mẫu được phân loại đúng với biên dương nếu:

\[
y_i f(\mathbf{x}_i)>0.
\]

Nếu \(y_i f(\mathbf{x}_i)\le0\), mẫu sai hoặc nằm trên ranh giới và có thể kích hoạt cập nhật.

### 3.1. Quy tắc cập nhật

Với learning rate \(\eta>0\), khi mẫu \(i\) bị phân loại sai hoặc nằm trên ranh giới:

\[
\mathbf{w}\leftarrow
\mathbf{w}+\eta y_i\mathbf{x}_i,
\]

\[
b\leftarrow b+\eta y_i.
\]

Nếu mẫu được phân loại đúng theo điều kiện \(y_i f(\mathbf{x}_i)>0\), không cập nhật.

Có thể gộp bias vào vector mở rộng:

\[
\tilde{\mathbf{w}}\leftarrow
\tilde{\mathbf{w}}+\eta y_i\tilde{\mathbf{x}}_i.
\]

Đây là quy tắc Perceptron cổ điển cho phân loại nhị phân.

### 3.2. Vì sao cập nhật theo hướng này?

Xét một mẫu có nhãn \(y_i=+1\) nhưng điểm số âm hoặc bằng 0. Cập nhật:

\[
\mathbf{w}_{new}=\mathbf{w}_{old}+\eta\mathbf{x}_i,
\qquad
b_{new}=b_{old}+\eta.
\]

Điểm số mới tại chính mẫu đó là:

\[
f_{new}(\mathbf{x}_i)
=f_{old}(\mathbf{x}_i)
+\eta(\|\mathbf{x}_i\|_2^2+1).
\]

Thành phần được cộng là dương, nên điểm số dịch về phía lớp +1.

Nếu \(y_i=-1\), thuật toán trừ theo hướng \(\mathbf{x}_i\), làm điểm số dịch về phía âm. Cập nhật không bảo đảm mọi mẫu trước đó vẫn đúng sau mỗi bước; nó chỉ điều chỉnh theo mẫu hiện tại. Các vòng lặp tiếp theo có thể sửa những mẫu bị ảnh hưởng.

### 3.3. Ví dụ cập nhật bằng tay

Giả sử có một đặc trưng \(x\), ban đầu:

\[
w=0,\qquad b=0,\qquad \eta=1.
\]

Mẫu đầu tiên có \(x=2,y=+1\). Điểm số ban đầu là 0 nên mẫu nằm trên ranh giới và được cập nhật:

\[
w=0+1\cdot(+1)\cdot2=2,
\qquad
b=0+1\cdot(+1)=1.
\]

Mô hình mới có:

\[
f(x)=2x+1.
\]

Với mẫu \(x=2\), điểm số là 5, đúng phía lớp dương. Ví dụ này chỉ minh họa một bước; để học ranh giới phù hợp, thuật toán cần duyệt nhiều mẫu và nhiều vòng lặp.

## 4. Hàm mất mát và cách nhìn tối ưu hóa

Perceptron có thể được liên hệ với hàm mất mát:

\[
L_{\mathrm{perc}}(\mathbf{w},b)
=\sum_{i=1}^{n}
\max\left(0,-y_i(\mathbf{w}^\top\mathbf{x}_i+b)\right).
\]

Mẫu có margin dương không đóng góp vào mất mát; mẫu sai hoặc margin không dương đóng góp một lượng tỷ lệ với mức vi phạm.

Quy tắc cập nhật Perceptron có thể được xem như một bước kiểu subgradient trên hàm mất mát này khi một mẫu vi phạm. Tuy nhiên, cách trình bày thuật toán cổ điển thường nhấn mạnh cập nhật theo lỗi thay vì xem nó như một quy trình tối ưu hóa xác suất.

### 4.1. Không có mục tiêu tối đa hóa margin như SVM

Perceptron tìm một ranh giới phân tách nếu dữ liệu cho phép, nhưng không trực tiếp tối đa hóa khoảng cách nhỏ nhất từ các điểm tới ranh giới. Có thể có nhiều siêu phẳng phân loại đúng; kết quả Perceptron phụ thuộc thứ tự dữ liệu và quá trình cập nhật.

SVM được xây dựng để tối đa hóa margin có điều chuẩn. Đây là một khác biệt quan trọng khi so sánh hai mô hình.

### 4.2. Learning rate

Trong Perceptron cổ điển với learning rate dương cố định, nhân mọi cập nhật với cùng một hằng số có thể chỉ làm thay đổi tỷ lệ độ lớn vector trọng số, không nhất thiết đổi ranh giới cuối trong trường hợp lý tưởng. Nhưng learning rate vẫn có ý nghĩa trong các biến thể, khi có regularization, trung bình trọng số, cập nhật không đồng nhất hoặc điều kiện dừng theo độ lớn.

Trong scikit-learn, tham số **eta0** điều khiển bước học ban đầu của thuật toán SGD tương ứng. Không nên mặc định rằng tăng eta0 luôn làm mô hình tốt hơn.

## 5. Điều kiện hội tụ của Perceptron

Một tính chất nổi bật của Perceptron là định lý hội tụ trên dữ liệu phân tách tuyến tính.

Giả sử tồn tại một vector đơn vị \(\mathbf{u}\) và một margin \(\gamma>0\) sao cho với mọi mẫu:

\[
y_i(\mathbf{u}^\top\tilde{\mathbf{x}}_i)\ge\gamma.
\]

Đồng thời, giả sử:

\[
\|\tilde{\mathbf{x}}_i\|_2\le R
\]

với mọi mẫu. Khi đó, Perceptron cổ điển bắt đầu từ vector 0 sẽ mắc tối đa một số lỗi bị chặn bởi:

\[
M\le\left(\frac{R}{\gamma}\right)^2.
\]

Đây là dạng đơn giản của giới hạn số lần cập nhật/mistake bound. Nó cho thấy khi margin nhỏ hoặc dữ liệu có norm lớn, số lần cập nhật có thể tăng.

### 5.1. Ý nghĩa của phân tách tuyến tính

Dữ liệu phân tách tuyến tính nếu tồn tại một siêu phẳng sao cho tất cả mẫu của lớp dương nằm về một phía và tất cả mẫu lớp âm nằm về phía còn lại.

Trong thực tế, dữ liệu thường có nhiễu đo lường, nhãn sai hoặc không nhất quán, hai lớp chồng lấp, đặc trưng thiếu thông tin, hoặc ngoại lệ nằm sai phía của ranh giới.

Khi dữ liệu không phân tách tuyến tính, không có bảo đảm Perceptron sẽ hội tụ tới một nghiệm phân loại hoàn hảo. Thuật toán có thể tiếp tục cập nhật hoặc dao động giữa các ranh giới.

### 5.2. Hội tụ không đồng nghĩa với mô hình tốt

Nếu tập train phân tách được, Perceptron có thể tìm được một ranh giới phân loại đúng trên train. Điều đó không bảo đảm ranh giới có margin lớn, mô hình hoạt động tốt trên dữ liệu mới, bền vững với nhiễu, có xác suất dự đoán đáng tin hoặc có hiệu quả tương đương giữa các nhóm.

Một tập dữ liệu nhỏ có thể phân tách hoàn hảo do tình cờ, nhưng ranh giới đó vẫn có thể khái quát kém.

## 6. Điều gì xảy ra khi dữ liệu không phân tách được?

Với dữ liệu chồng lấp, một mẫu có thể bị cập nhật nhiều lần. Việc sửa một mẫu đôi khi làm một mẫu khác sai. Perceptron cổ điển không có mục tiêu tối ưu hóa toàn cục đảm bảo tìm ra ranh giới có tổng lỗi nhỏ nhất.

Một quy trình thực tế cần giới hạn huấn luyện bằng số epoch tối đa, điều kiện dừng, theo dõi metric trên validation, regularization hoặc biến thể trung bình trọng số và so sánh với mô hình khác.

Không nên chạy vô hạn cho tới khi train không còn lỗi, vì mục tiêu đó có thể không đạt được.

### 6.1. Perceptron trung bình (Averaged Perceptron)

Averaged Perceptron lấy trung bình các vector trọng số trong quá trình huấn luyện hoặc qua các bước cập nhật. Ý tưởng là giảm độ nhạy của dự đoán với trạng thái trọng số ở một thời điểm cuối.

Trung bình trọng số thường giúp kết quả ổn định hơn trong một số bài toán online/high-dimensional, nhưng không thay thế đánh giá ngoài mẫu và không bảo đảm thắng mọi cấu hình.

### 6.2. Voted Perceptron

Voted Perceptron lưu các bộ trọng số được tạo ra trong quá trình học cùng số lượng mẫu mà mỗi bộ phân loại xử lý đúng trước lần cập nhật tiếp theo. Dự đoán cuối cùng là biểu quyết có trọng số của các bộ phân loại đó.

Cách này tận dụng nhiều trạng thái ranh giới thay vì chỉ dùng vector cuối, nhưng cần lưu thêm trạng thái và chi phí dự đoán cao hơn.

### 6.3. Regularization

Một số triển khai Perceptron hiện đại hỗ trợ penalty như L2, L1 hoặc Elastic Net thông qua quy trình SGD. Regularization hạn chế độ lớn trọng số và có thể giúp giảm overfitting trong không gian nhiều chiều.

Tuy nhiên, khi thêm penalty, thuật toán triển khai không còn đúng nguyên dạng cập nhật Perceptron cổ điển thuần túy. Cần ghi rõ cấu hình và so sánh thực nghiệm.

## 7. Liên hệ với các bộ phân loại tuyến tính khác

Perceptron, Logistic Regression và Linear SVM đều có thể dùng hàm điểm tuyến tính:

\[
f(\mathbf{x})=\mathbf{w}^\top\mathbf{x}+b.
\]

Điểm khác biệt chính nằm ở mục tiêu học, hàm mất mát, cách regularization và đầu ra.

| Mô hình | Mục tiêu/hàm mất mát điển hình | Đầu ra | Điểm nổi bật |
|---|---|---|---|
| Perceptron | Cập nhật khi mẫu sai hoặc margin không dương | Nhãn hoặc decision score | Đơn giản, cập nhật theo lỗi; hội tụ khi phân tách tuyến tính |
| Logistic Regression | Log loss/cross-entropy có thể kèm regularization | Xác suất lớp | Hữu ích khi cần xác suất và tối ưu mục tiêu xác suất |
| Linear SVM | Hinge loss có regularization | Decision score | Tập trung vào margin và các mẫu gần ranh giới |
| Least-squares classifier | Bình phương sai số trên mã hóa nhãn số | Điểm số liên tục | Dễ tối ưu nhưng không tối ưu trực tiếp loss phân loại |

### 7.1. Perceptron và Logistic Regression

Cả hai có thể dùng cùng một dạng hàm điểm. Logistic Regression biến điểm số thành xác suất qua sigmoid:

\[
P(Y=1\mid\mathbf{x})
=\sigma(f(\mathbf{x}))
=\frac{1}{1+\exp(-f(\mathbf{x}))}.
\]

Logistic Regression tối ưu log loss, phạt cả các dự đoán sai và những dự đoán đúng nhưng chưa đủ tự tin theo cách liên tục. Perceptron cổ điển chỉ cập nhật khi mẫu sai hoặc nằm trên ranh giới theo quy ước.

Nếu cần xác suất để ra quyết định theo chi phí, Logistic Regression thường là baseline phù hợp hơn. Dù vậy, xác suất vẫn cần được kiểm tra calibration trên dữ liệu phù hợp.

### 7.2. Perceptron và Linear SVM

SVM tối ưu margin với regularization. Với soft-margin SVM, một số lỗi hoặc vi phạm margin được chấp nhận để tìm ranh giới có khả năng khái quát tốt hơn.

Perceptron chỉ cần đẩy mẫu về đúng phía ranh giới; nó không trực tiếp tìm ranh giới có margin lớn nhất. Nếu dữ liệu có nhiễu hoặc chồng lấp, Linear SVM thường là đối thủ đáng thử.

### 7.3. Perceptron và hồi quy bình phương tối thiểu

Hồi quy bình phương tối thiểu fit giá trị số của nhãn, ví dụ gán -1 và +1, rồi dùng dấu của dự đoán để phân loại. Cách này dễ triển khai nhưng tối ưu sai số số học của nhãn, không trực tiếp tối ưu mục tiêu phân loại hoặc margin.

Nếu mục tiêu là phân loại, nên so sánh với loss được thiết kế cho phân loại như Perceptron, logistic hoặc hinge.

## 8. Mở rộng sang phân loại nhiều lớp

Perceptron có thể được mở rộng từ hai lớp sang \(K\) lớp bằng cách học một vector trọng số cho mỗi lớp:

\[
f_k(\mathbf{x})=\mathbf{w}_k^\top\mathbf{x}+b_k,
\qquad k=1,\ldots,K.
\]

Dự đoán là lớp có điểm số lớn nhất:

\[
\hat y=\arg\max_k f_k(\mathbf{x}).
\]

### 8.1. Quy tắc cập nhật nhiều lớp

Với mẫu có nhãn thật \(y_i\), nếu lớp dự đoán \(\hat y_i\ne y_i\), cập nhật:

\[
\mathbf{w}_{y_i}\leftarrow\mathbf{w}_{y_i}+\eta\mathbf{x}_i,
\]

\[
\mathbf{w}_{\hat y_i}\leftarrow
\mathbf{w}_{\hat y_i}-\eta\mathbf{x}_i.
\]

Bias của lớp đúng tăng thêm \(\eta\), bias của lớp dự đoán sai giảm \(\eta\). Các lớp khác không đổi trong bước cập nhật này.

Quy tắc làm tăng điểm của lớp đúng và giảm điểm của lớp dự đoán nhầm trên mẫu hiện tại. Nó không bảo đảm các mẫu khác vẫn được phân loại đúng.

### 8.2. One-vs-Rest

Một cách khác để xây dựng bộ phân loại nhiều lớp là huấn luyện \(K\) bộ phân loại nhị phân:

- Bộ thứ \(k\) xem lớp \(k\) là dương;
- Tất cả lớp còn lại là âm;
- Khi dự đoán, chọn lớp có decision score cao nhất.

One-vs-Rest dễ triển khai và có thể dùng với nhiều thuật toán tuyến tính. Tuy nhiên, điểm số từ các bộ phân loại riêng có thể không cùng thang đo; việc so sánh trực tiếp cần được kiểm tra.

### 8.3. Nhãn và thứ tự lớp

Trong scikit-learn, nhãn có thể là chuỗi hoặc số nguyên. Thư viện quản lý thứ tự lớp thông qua thuộc tính **classes_**. Khi dùng **decision_function**, cần hiểu quy ước dấu và thứ tự lớp của estimator, nhất là ở bài toán nhị phân.

Không tự giả định điểm dương luôn tương ứng với một nhãn nghiệp vụ cụ thể nếu chưa kiểm tra classes_.

## 9. Chuẩn hóa và thiết kế đặc trưng

Perceptron phụ thuộc vào biểu diễn đầu vào. Một đặc trưng có thang đo lớn có thể chi phối điểm số và các bước cập nhật.

### 9.1. Chuẩn hóa đặc trưng số

Ví dụ, nếu income có giá trị hàng triệu còn age chỉ từ 18 đến 80, cập nhật theo vector đầu vào có thể bị chi phối bởi income. StandardScaler đưa các đặc trưng về thang đo gần nhau:

\[
z_j=\frac{x_j-\mu_j}{s_j}.
\]

Thống kê \(\mu_j,s_j\) phải được fit trên train và dùng lại để transform validation, test, dữ liệu vận hành. Không fit scaler trên toàn bộ dữ liệu trước khi chia.

### 9.2. Danh mục và văn bản

Đặc trưng danh mục có thể one-hot encode. Văn bản có thể được biểu diễn bằng BoW hoặc TF-IDF, tạo vector thưa có nhiều chiều. Perceptron tuyến tính có thể hoạt động trên các biểu diễn thưa này.

Với ma trận sparse, không nên chuyển sang dense một cách không cần thiết. Khi chuẩn hóa sparse, cần chọn thao tác giữ được cấu trúc thưa, chẳng hạn dùng scaler không trừ mean nếu phù hợp.

### 9.3. Tương tác và biến đổi phi tuyến

Nếu ranh giới trong không gian gốc không tuyến tính, có thể tạo đặc trưng đa thức, tương tác hoặc dùng một mô hình khác. Việc mở rộng đặc trưng có thể làm số chiều tăng mạnh, vì vậy cần giới hạn độ phức tạp và đánh giá trên validation.

Perceptron chỉ tạo ranh giới tuyến tính trong không gian đặc trưng được cung cấp. Chất lượng phụ thuộc đáng kể vào việc đặc trưng có làm cho hai lớp dễ phân biệt hay không.

## 10. Ví dụ Python với scikit-learn

Ví dụ dưới đây tạo một bộ dữ liệu nhị phân giả định, chia train/test có phân tầng, chuẩn hóa đặc trưng và huấn luyện Perceptron. Sau đó ta xem các metric phân loại và decision score.

```python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Perceptron
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
)

X, y = make_classification(
    n_samples=1200,
    n_features=12,
    n_informative=6,
    n_redundant=2,
    n_clusters_per_class=2,
    class_sep=1.2,
    weights=[0.65, 0.35],
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=7,
)

model = Pipeline([
    ("scale", StandardScaler()),
    ("perceptron", Perceptron(
        max_iter=1000,
        tol=1e-3,
        eta0=1.0,
        shuffle=True,
        random_state=42,
    )),
])

model.fit(X_train, y_train)
prediction = model.predict(X_test)
decision_score = model.decision_function(X_test)

print("Accuracy:", accuracy_score(y_test, prediction))
print("Balanced accuracy:", balanced_accuracy_score(y_test, prediction))
print(confusion_matrix(y_test, prediction))
print(classification_report(y_test, prediction))
print("First decision scores:", decision_score[:5])
```

Giải thích:

- StandardScaler được fit bên trong pipeline nên chỉ học thống kê từ phần train;
- max_iter giới hạn số epoch tối đa;
- tol tham gia điều kiện dừng của estimator;
- shuffle=True xáo trộn thứ tự mẫu giữa các epoch;
- random_state giúp tái lập kết quả khi các yếu tố ngẫu nhiên được sử dụng;
- decision_function trả điểm số có dấu, không phải xác suất.

Dữ liệu giả định được chia ngẫu nhiên vì các mẫu được tạo độc lập. Với dữ liệu thời gian, nhóm khách hàng hoặc thiết bị, cần thay cách chia bằng time-aware hoặc group-aware split.

### 10.1. Xem vector trọng số

Với pipeline trên, có thể đọc hệ số từ estimator đã fit:

```python
fitted_perceptron = model.named_steps["perceptron"]

print("Classes:", fitted_perceptron.classes_)
print("Weights:", fitted_perceptron.coef_)
print("Intercept:", fitted_perceptron.intercept_)
print("Epochs used:", fitted_perceptron.n_iter_)
```

Với bài toán nhị phân, coef_ thường có một hàng biểu diễn hướng phân tách giữa hai lớp theo quy ước của estimator. Với nhiều lớp, số hàng tương ứng các bộ trọng số lớp. Cần đối chiếu classes_ trước khi diễn giải.

## 11. Đánh giá Perceptron đúng cách

### 11.1. Không chỉ nhìn accuracy

Nếu lớp dương hiếm, accuracy có thể cao ngay cả khi mô hình bỏ sót phần lớn mẫu dương. Nên báo cáo:

- Precision và recall theo lớp;
- F1 hoặc macro F1;
- Balanced accuracy;
- Confusion matrix;
- PR-AUC khi có lớp dương hiếm và decision score phù hợp;
- Metric theo nhóm nghiệp vụ hoặc miền triển khai.

Với mô hình Perceptron nhị phân, có thể dùng decision score để tạo đường precision-recall. Điểm số không phải xác suất nhưng vẫn có thể dùng để xếp hạng mẫu theo mức độ tương đối.

### 11.2. Ngưỡng quyết định

Quy tắc cơ bản dùng ngưỡng 0 trên decision score. Nếu chi phí false positive và false negative khác nhau, có thể cân nhắc ngưỡng khác trên validation.

Không chọn threshold trên test. Nếu thay đổi threshold, cần báo cáo precision/recall, số trường hợp được gắn nhãn dương và chi phí tương ứng. Vì decision score không phải xác suất, không diễn giải ngưỡng như xác suất 0,7 hay 70%.

### 11.3. Calibration

Perceptron không trực tiếp tối ưu xác suất. Nếu ứng dụng cần ước lượng rủi ro tuyệt đối, hãy cân nhắc Logistic Regression hoặc calibration trên một tập dữ liệu độc lập/validation phù hợp. Calibration phải được fit mà không dùng test cuối.

### 11.4. Đánh giá ổn định

Do thứ tự mẫu và khởi tạo có thể ảnh hưởng trạng thái cuối, nên thử nhiều seed hoặc fold trong quá trình lựa chọn mô hình. Báo cáo trung bình và độ phân tán metric, đồng thời kiểm tra độ ổn định của hệ số hoặc ranh giới.

## 12. Những giới hạn thực tế

### 12.1. Dữ liệu chồng lấp và nhãn nhiễu

Perceptron cổ điển không có bảo đảm hội tụ nếu không tồn tại ranh giới tuyến tính phân tách toàn bộ mẫu. Với nhãn nhiễu, một số mẫu có thể liên tục kích hoạt cập nhật. Cần kiểm tra chất lượng nhãn, thử mô hình có regularization và so sánh loss khác.

### 12.2. Ngoại lệ và thang đo

Một số điểm có norm rất lớn có thể tạo bước cập nhật lớn và ảnh hưởng ranh giới. Chuẩn hóa, kiểm tra ngoại lệ và lựa chọn đặc trưng phù hợp có thể giúp giảm vấn đề. Không loại bỏ điểm cực trị chỉ vì nó làm mô hình khó hội tụ; cần xác minh đó là lỗi hay trường hợp hợp lệ.

### 12.3. Mất cân bằng lớp

Perceptron không tự động xử lý mọi dạng mất cân bằng. Nếu một lớp có nhiều mẫu hơn, quá trình cập nhật và metric tổng thể có thể ưu tiên lớp đó. Có thể thử class weight, lấy mẫu lại hoặc ngưỡng quyết định, nhưng mọi lựa chọn cần được đánh giá trên validation theo chi phí thực tế.

### 12.4. Không cung cấp xác suất

Điểm số tuyến tính chỉ cho biết phía và mức độ tương đối theo mô hình. Nếu cần xác suất để ra quyết định, cần một mô hình tối ưu xác suất hoặc một bước calibration được đánh giá riêng.

### 12.5. Quan hệ phi tuyến

Một siêu phẳng không thể tách những cấu trúc như XOR trong không gian đầu vào gốc. Có thể tạo đặc trưng tương tác/phi tuyến hoặc thử mô hình khác. Nếu mở rộng đặc trưng, cần kiểm soát số chiều và tránh overfitting.

### 12.6. Drift theo thời gian hoặc miền

Một ranh giới học từ miền nguồn có thể không còn phù hợp khi phân phối đặc trưng, tỷ lệ lớp hoặc quan hệ giữa đặc trưng và nhãn thay đổi. Cần theo dõi phân phối đầu vào, tỷ lệ lỗi khi nhãn về và metric theo nhóm/miền. Không tự động cập nhật trọng số chỉ dựa trên drift đầu vào mà không kiểm chứng.

## 13. Perceptron trong scikit-learn và các lựa chọn thay thế

sklearn.linear_model.Perceptron là một estimator tuyến tính dựa trên SGD với loss Perceptron. Nó hỗ trợ regularization, nhiều lớp và các tùy chọn điều khiển vòng lặp. Các tham số quan trọng gồm:

| Tham số | Vai trò |
|---|---|
| penalty | Loại regularization như L2, L1 hoặc Elastic Net; mặc định không áp dụng penalty |
| alpha | Cường độ regularization khi penalty được dùng |
| fit_intercept | Có học bias/intercept hay không |
| max_iter | Số epoch tối đa |
| tol | Ngưỡng dừng theo tiêu chí của estimator |
| eta0 | Bước học ban đầu |
| shuffle | Xáo trộn mẫu giữa các epoch |
| class_weight | Điều chỉnh trọng số lớp |
| early_stopping | Dùng một phần dữ liệu huấn luyện để theo dõi dừng sớm khi được bật |

Trong scikit-learn, Perceptron tương đương một cấu hình SGDClassifier với loss Perceptron và learning rate hằng theo thiết lập tương ứng. Khi cần tái lập, hãy lưu phiên bản thư viện và toàn bộ tham số, không chỉ ghi tên estimator.

### 13.1. Khi nào dùng Perceptron?

Perceptron phù hợp khi:

- Cần minh họa cơ chế học của bộ phân loại tuyến tính;
- Muốn một baseline đơn giản, huấn luyện nhanh;
- Dữ liệu có biểu diễn đặc trưng tốt và gần phân tách tuyến tính;
- Bài toán cần cập nhật theo mẫu hoặc lô nhỏ với một biến thể online phù hợp;
- Cần so sánh các loss tuyến tính trên cùng biểu diễn.

Nên cân nhắc Logistic Regression khi cần xác suất, Linear SVM khi cần margin và hiệu quả trên dữ liệu thưa, hoặc mô hình phi tuyến khi ranh giới tuyến tính không đủ.

### 13.2. Bảng chọn nhanh

| Nhu cầu | Mô hình nên thử |
|---|---|
| Học cơ chế cập nhật theo lỗi | Perceptron |
| Cần xác suất lớp | Logistic Regression |
| Cần ranh giới margin trên dữ liệu thưa | Linear SVM |
| Cần mô hình tuyến tính cập nhật theo SGD | SGDClassifier với loss phù hợp |
| Quan hệ phi tuyến rõ | Feature expansion, kernel hoặc mô hình cây |

## 14. Quy trình thực hành từ dữ liệu đến đánh giá

Một quy trình phù hợp cho bài toán phân loại tuyến tính có thể gồm:

### Bước 1 – Xác định nhãn và đơn vị dự đoán

Ghi rõ lớp dương/âm, thời điểm dự đoán, đơn vị quan sát và chi phí sai lầm. Với nhãn nhị phân, chuyển nhãn về quy ước nhất quán khi triển khai thuật toán cổ điển.

### Bước 2 – Kiểm tra dữ liệu và đặc trưng

Kiểm tra kiểu dữ liệu, missing, ngoại lệ, trùng lặp, thang đo, tính sẵn có tại thời điểm dự đoán và khả năng rò rỉ nhãn. Xem xét cách mã hóa danh mục và văn bản.

### Bước 3 – Chia dữ liệu phù hợp

Dùng stratified split khi cần giữ tỷ lệ lớp; group split khi mẫu cùng thực thể có liên hệ; time split khi mục tiêu là dự đoán tương lai. Không dùng random split một cách máy móc.

### Bước 4 – Tạo pipeline

Đặt imputer, scaler, encoder và estimator trong cùng pipeline. Mọi thống kê tiền xử lý phải fit trên train hoặc train fold.

### Bước 5 – Huấn luyện và lựa chọn

Thử Perceptron với các cấu hình hợp lý; có thể so sánh penalty, class weight và số epoch. Dùng validation/CV để chọn, không dùng test để điều chỉnh.

### Bước 6 – Đánh giá và phân tích lỗi

Báo cáo metric tổng thể, confusion matrix, precision/recall theo lớp, hiệu quả theo nhóm và độ ổn định. Xem các mẫu sai để phát hiện thiếu đặc trưng hoặc vấn đề nhãn.

### Bước 7 – So sánh baseline khác

So sánh với Logistic Regression và Linear SVM trên cùng split, cùng pipeline tiền xử lý và cùng metric. Nếu cần xác suất, đánh giá calibration riêng.

### Bước 8 – Khóa và theo dõi

Lưu phiên bản dữ liệu, đặc trưng, tham số, thư viện và seed. Khi triển khai, theo dõi drift, tỷ lệ thiếu, decision score, metric khi nhãn về và điều kiện cần đánh giá lại.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng nhãn 0/1 nhưng áp dụng trực tiếp công thức cập nhật -1/+1 | Hướng cập nhật sai hoặc không nhất quán | Chuyển nhãn theo quy ước và kiểm tra mapping |
| Bỏ bias | Ranh giới bị ép qua gốc | Fit intercept nếu bài toán cần dịch chuyển |
| Nghĩ Perceptron tối đa hóa margin | Đánh giá sai khác biệt với SVM | Phân biệt mục tiêu và loss |
| Cho rằng train phân loại đúng nghĩa là tổng quát tốt | Bỏ qua overfitting và miền mới | Đánh giá validation/test độc lập |
| Chạy vô hạn trên dữ liệu không phân tách | Không hội tụ hoặc dao động | Giới hạn epoch, theo dõi validation |
| Không scale đặc trưng | Biến thang đo lớn chi phối cập nhật | Fit scaler trong pipeline |
| Xem decision score là xác suất | Diễn giải rủi ro sai | Dùng mô hình xác suất hoặc calibration |
| Chỉ báo cáo accuracy | Che giấu lỗi ở lớp hiếm | Dùng metric theo lớp và balanced accuracy |
| Fit scaler trước khi chia dữ liệu | Leakage | Chia trước, fit pipeline trên train/fold |
| Chọn ngưỡng bằng test | Test không còn độc lập | Chọn threshold trên validation |

## 16. Bài tập tự luyện

### Bài 1 – Tính một bước cập nhật

Một Perceptron nhị phân có:

\[
\mathbf{w}=[1,-1],\quad b=0,\quad \eta=0.5.
\]

Một mẫu có:

\[
\mathbf{x}=[2,1],\quad y=-1.
\]

1. Tính điểm số \(f(\mathbf{x})\).
2. Mẫu được phân loại đúng hay sai theo quy tắc dấu?
3. Tính \(\mathbf{w}_{new}\) và \(b_{new}\).
4. Tính lại điểm số của chính mẫu đó sau cập nhật.
5. Giải thích vì sao điểm số dịch theo hướng phù hợp với nhãn.

### Bài 2 – Điều kiện hội tụ

Một tập dữ liệu có các mẫu được gán nhãn nhất quán và có thể phân tách bằng một siêu phẳng. Một tập khác có hai mẫu trùng đặc trưng nhưng nhãn trái ngược.

1. Tập nào thỏa điều kiện phân tách tuyến tính?
2. Vì sao tập thứ hai không thể được phân loại hoàn hảo bằng một bộ phân loại xác định chỉ dựa trên các đặc trưng đó?
3. Định lý hội tụ Perceptron áp dụng cho trường hợp nào?
4. Khi dữ liệu không phân tách, cần giới hạn và đánh giá huấn luyện ra sao?

### Bài 3 – So sánh ba bộ phân loại tuyến tính

Một dự án phân loại yêu cầu hỗ trợ có 20.000 đặc trưng TF-IDF, lớp khẩn cấp chỉ chiếm 4%, và đội vận hành cần xếp hạng mức độ ưu tiên.

1. Perceptron, Logistic Regression và Linear SVM đều có thể dùng biểu diễn TF-IDF không?
2. Mô hình nào phù hợp hơn nếu cần xác suất để ước lượng rủi ro?
3. Mô hình nào nên thử nếu cần ranh giới margin mạnh trên dữ liệu thưa?
4. Chọn metric và cách chia dữ liệu như thế nào để tránh accuracy gây hiểu nhầm?

### Bài 4 – Nhiều lớp

Một hệ thống phân loại ticket thành bốn nhóm: tài khoản, thanh toán, kết nối và thiết bị.

1. Viết dạng hàm điểm cho bốn lớp.
2. Quy tắc dự đoán dùng hàm nào?
3. Nếu mẫu thuộc lớp thanh toán nhưng bị dự đoán thành kết nối, vector trọng số nào tăng và vector nào giảm?
4. Nêu khác biệt giữa multiclass Perceptron trực tiếp và One-vs-Rest.

### Bài 5 – Đánh giá và xử lý dữ liệu thực tế

Một Perceptron đạt accuracy 95% trên train nhưng chỉ 78% trên validation. Lớp dương chiếm 8%; các đặc trưng số có thang đo rất khác nhau và dữ liệu được thu thập từ nhiều khách hàng.

1. Nêu các nguyên nhân có thể gây chênh lệch train-validation.
2. Đề xuất cách chia dữ liệu để đánh giá trên khách hàng mới.
3. Chọn metric phù hợp ngoài accuracy.
4. Đề xuất pipeline tiền xử lý và baseline so sánh.
5. Vì sao không nên chỉ tăng số epoch để xử lý chênh lệch này?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** \(f(x)=1\cdot2+(-1)\cdot1+0=1\). Với ngưỡng 0, mô hình dự đoán +1, trong khi nhãn là -1, nên cập nhật. \(\mathbf{w}_{new}=[1,-1]+0.5(-1)[2,1]=[0,-1.5]\), \(b_{new}=0+0.5(-1)=-0.5\). Điểm số mới là \(0\cdot2+(-1.5)\cdot1-0.5=-2\), đã chuyển sang phía lớp âm.

**Bài 2.** Tập thứ nhất phân tách được nên thỏa giả định của định lý nếu có margin dương trên tập hữu hạn. Tập thứ hai có cùng vector đặc trưng nhưng nhãn đối lập nên không thể có một ranh giới xác định phân loại đúng cả hai. Định lý hội tụ áp dụng cho dữ liệu phân tách tuyến tính. Với tập không phân tách, giới hạn epoch, theo dõi validation và so sánh mô hình/loss có regularization.

**Bài 3.** Cả ba có thể dùng TF-IDF thưa. Logistic Regression phù hợp khi cần xác suất, nhưng cần kiểm tra calibration. Linear SVM là baseline mạnh cho margin trên không gian thưa; Perceptron hữu ích làm baseline đơn giản. Dùng precision, recall, macro F1, PR-AUC và confusion matrix; chia theo khách hàng hoặc thời gian tùy mục tiêu triển khai.

**Bài 4.** Mỗi lớp có \(f_k(x)=w_k^\top x+b_k\), dự đoán lớp có điểm lớn nhất. Khi nhãn đúng là thanh toán nhưng dự đoán kết nối, tăng vector trọng số của thanh toán và giảm vector của kết nối. Multiclass Perceptron cập nhật cặp lớp đúng/sai trong một mô hình; One-vs-Rest huấn luyện các bộ phân loại nhị phân riêng và chọn score cao nhất.

**Bài 5.** Có thể do overfitting, nhãn nhiễu, mất cân bằng, thang đo không phù hợp, khách hàng trùng giữa train/validation hoặc drift. Nếu mục tiêu là khách hàng mới, dùng GroupShuffleSplit/GroupKFold theo customer ID. Báo cáo recall lớp dương, precision, F1, PR-AUC và balanced accuracy. Dùng imputer/scaler trong Pipeline, so sánh Logistic Regression và Linear SVM. Tăng epoch có thể làm mô hình khớp train hơn và không xử lý nguyên nhân như leakage, scale, nhãn nhiễu hoặc khác biệt nhóm.

</details>

## 17. Mẫu đặc tả thí nghiệm Perceptron

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Nhãn, đơn vị dự đoán, thời điểm và lớp quan trọng |
| Quy ước nhãn | Mapping nhãn và lớp dương |
| Đặc trưng | Tên, định nghĩa, nguồn, đơn vị và thời điểm khả dụng |
| Tiền xử lý | Missing, scaling, encoding và phạm vi fit |
| Mô hình | Perceptron, phiên bản thư viện và tham số |
| Điều kiện dừng | max_iter, tol, số epoch thực tế |
| Cấu hình học | eta0, shuffle, random_state, penalty, class_weight |
| Chia dữ liệu | Stratified, group-aware hoặc time-aware |
| Metric | Accuracy, balanced accuracy, precision/recall, F1, PR-AUC |
| Baseline | Logistic Regression, Linear SVM hoặc mô hình hiện tại |
| Phân tích lỗi | Confusion matrix, nhóm lỗi, nhãn nhiễu và ngoại lệ |
| Giới hạn | Khả năng phân tách tuyến tính, calibration, drift và miền hỗ trợ |
| Phiên bản | Dataset, feature pipeline, code, thư viện và ngày chạy |

**Nguyên tắc cốt lõi:** Perceptron học một ranh giới tuyến tính bằng cách điều chỉnh trọng số khi gặp mẫu sai. Thuật toán có tính đơn giản và hội tụ khi dữ liệu phân tách tuyến tính với margin dương, nhưng không tối đa hóa margin và không trực tiếp tạo xác suất. Hãy xem Perceptron như một mô hình nền tảng để hiểu bộ phân loại tuyến tính, đặt pipeline tiền xử lý đúng phạm vi train, đánh giá trên dữ liệu độc lập và so sánh với Logistic Regression hoặc Linear SVM trước khi chọn cho hệ thống thực tế.
