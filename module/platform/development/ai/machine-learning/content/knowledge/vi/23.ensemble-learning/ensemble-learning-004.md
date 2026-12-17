# Extra Trees và tăng mức ngẫu nhiên khi tạo phép chia

Trong mô-đun **AI_MACHINE_LEARNING**, mô hình học máy cổ điển cần được huấn luyện, so sánh và đánh giá trên dữ liệu chưa thấy để xác định khả năng khái quát. Cây quyết định có ưu điểm là mô tả được quan hệ phi tuyến và tương tác giữa đặc trưng, nhưng một cây đơn lẻ thường nhạy với thay đổi nhỏ trong dữ liệu huấn luyện. **Extra Trees (Extremely Randomized Trees)** là phương pháp tổ hợp nhiều cây quyết định và chủ động đưa thêm ngẫu nhiên vào quá trình tạo phép chia tại mỗi nút.

Khác biệt quan trọng của Extra Trees so với Random Forest là cách chọn ngưỡng chia. Random Forest thường tìm ngưỡng tốt nhất trong các ngưỡng khả thi của một tập con đặc trưng được chọn ngẫu nhiên. Extra Trees lấy ngưỡng chia ngẫu nhiên cho các đặc trưng ứng viên, sau đó chọn phép chia tốt nhất trong số những phép chia ngẫu nhiên đó. Cơ chế này làm các cây khác nhau nhiều hơn, thường giảm tương quan giữa cây và giảm phương sai của tổ hợp, nhưng cũng có thể làm tăng bias của từng cây.

Bài thuộc chương **Mô hình tổ hợp**, tập trung vào Extra Trees và tăng mức ngẫu nhiên khi tạo phép chia. Nội dung trình bày cơ chế xây dựng cây, so sánh với Random Forest, vai trò các siêu tham số, đánh đổi bias–variance, đánh giá feature importance và thực hành bằng scikit-learn.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một cây quyết định đơn lẻ dễ biến động theo mẫu huấn luyện.
2. Mô tả cách Extra Trees chọn đặc trưng và ngưỡng chia ngẫu nhiên tại mỗi nút.
3. Phân biệt Extra Trees với Random Forest và Bagging.
4. Giải thích cách bỏ phiếu hoặc lấy trung bình dự đoán của nhiều cây.
5. Phân tích ảnh hưởng của số cây, số đặc trưng ứng viên, độ sâu và kích thước lá.
6. Hiểu vai trò của bootstrap, OOB và random state trong huấn luyện Extra Trees.
7. Chọn siêu tham số bằng validation hoặc cross-validation phù hợp.
8. Đánh giá mô hình phân loại và hồi quy bằng metric tương ứng.
9. Diễn giải feature importance và nhận diện giới hạn của nó.
10. Thiết kế pipeline có thể tái lập, tránh leakage và theo dõi độ ổn định qua nhiều seed.

## 2. Vì sao cần tổ hợp nhiều cây?

Cây quyết định chia không gian đặc trưng thành các vùng bằng các điều kiện dạng:

\[
x_j\le t
\]

hoặc:

\[
x_j>t,
\]

trong đó \(x_j\) là một đặc trưng và \(t\) là ngưỡng chia. Mỗi vùng cuối cùng tương ứng với một lá, nơi mô hình đưa ra dự đoán.

Cây có thể biểu diễn tương tác và ranh giới phi tuyến mà không cần chuẩn hóa dữ liệu theo cách thường dùng cho mô hình tuyến tính. Tuy nhiên, thay đổi một số mẫu hoặc một ngưỡng có thể khiến cấu trúc cây thay đổi đáng kể.

### 2.1. Phương sai của cây đơn

Giả sử hai tập huấn luyện gần giống nhau nhưng khác một vài quan sát. Cây được huấn luyện trên hai tập đó có thể chọn đặc trưng khác nhau ở nút gốc, dẫn tới toàn bộ các nhánh phía dưới khác nhau.

Đây là dấu hiệu mô hình có phương sai cao: dự đoán thay đổi nhiều theo mẫu huấn luyện. Một cây rất sâu có thể khớp dữ liệu train tốt nhưng dễ học cả nhiễu.

### 2.2. Ý tưởng của ensemble

Thay vì chỉ dùng một cây, ta huấn luyện nhiều cây và kết hợp dự đoán:

- Phân loại: bỏ phiếu theo lớp hoặc trung bình xác suất lớp;
- Hồi quy: lấy trung bình dự đoán số của các cây.

Nếu lỗi của các cây không hoàn toàn giống nhau, phép kết hợp có thể làm dự đoán ổn định hơn. Tuy nhiên, chỉ tăng số cây không tự động loại bỏ bias hoặc sửa dữ liệu bị rò rỉ.

### 2.3. Hai yếu tố giúp ensemble hiệu quả

Chất lượng tổ hợp phụ thuộc vào:

- **Độ chính xác của từng cây:** cây cần học được tín hiệu hữu ích;
- **Mức đa dạng giữa các cây:** các cây không nên mắc cùng một loại lỗi trên cùng mẫu.

Nếu mọi cây giống hệt nhau, trung bình chúng không đem lại nhiều lợi ích. Nếu các cây quá ngẫu nhiên và yếu, tổ hợp có thể bị bias cao. Extra Trees tìm cách cân bằng hai yếu tố này.

## 3. Cơ chế tạo một cây Extra Trees

Extra Trees xây dựng một tập hợp cây quyết định được ngẫu nhiên hóa mạnh. Tại mỗi nút, thuật toán thực hiện khái quát theo các bước sau:

1. Xác định các đặc trưng có thể dùng để chia tại nút hiện tại.
2. Lấy một tập con đặc trưng ứng viên theo cấu hình như `max_features`.
3. Với mỗi đặc trưng ứng viên, sinh một hoặc nhiều ngưỡng chia ngẫu nhiên trong phạm vi giá trị quan sát tại nút.
4. Tính mức cải thiện tiêu chí chia cho từng phép chia ngẫu nhiên hợp lệ.
5. Chọn phép chia tốt nhất trong các ứng viên đã sinh.
6. Chia dữ liệu thành nút con và tiếp tục đệ quy cho đến khi đạt điều kiện dừng.

Điểm mấu chốt là ngưỡng không nhất thiết được tối ưu trên mọi giá trị có thể của đặc trưng. Nó được lấy ngẫu nhiên trước, rồi thuật toán chọn ứng viên tốt nhất trong tập ngẫu nhiên đó.

### 3.1. Sinh ngưỡng ngẫu nhiên

Với một đặc trưng liên tục \(x_j\), giả sử các giá trị tại nút nằm trong khoảng:

\[
[\min(x_j),\max(x_j)].
\]

Một ngưỡng ứng viên có thể được lấy theo phân phối đều:

\[
t_j\sim U(\min(x_j),\max(x_j)).
\]

Sau đó phép chia tạo hai nhóm:

\[
L=\{i:x_{ij}\le t_j\},
\qquad
R=\{i:x_{ij}>t_j\}.
\]

Một phép chia không hợp lệ nếu không thỏa điều kiện số mẫu tối thiểu ở các nút con hoặc không tạo ra cải thiện hợp lệ theo tiêu chí được chọn.

Cách lấy ngưỡng cụ thể là chi tiết triển khai của estimator. Mô tả trên thể hiện ý tưởng Extra Trees cho đặc trưng số liên tục.

### 3.2. Chọn phép chia tốt nhất trong tập ngẫu nhiên

Giả sử có một tập các phép chia ứng viên \(\mathcal{S}\). Thuật toán chọn:

\[
s^*=\arg\max_{s\in\mathcal{S}}\Delta I(s),
\]

trong đó \(\Delta I(s)\) là mức giảm impurity hoặc mức cải thiện tiêu chí chia của phép chia \(s\).

Vì tập ứng viên được tạo ngẫu nhiên, phép chia được chọn là tốt nhất trong tập ngẫu nhiên đó, không nhất thiết là phép chia tối ưu toàn cục nếu đã thử mọi ngưỡng.

### 3.3. Đo mức cải thiện phép chia

Với tiêu chí impurity \(I\), mức giảm impurity có thể viết:

\[
\Delta I=
I(P)
-\frac{n_L}{n_P}I(L)
-\frac{n_R}{n_P}I(R),
\]

trong đó \(P\) là nút cha, \(L,R\) là hai nút con và \(n_P,n_L,n_R\) là số mẫu tương ứng.

Với phân loại, các tiêu chí thường gặp:

**Gini impurity:**

\[
G=1-\sum_{k=1}^{K}p_k^2.
\]

**Entropy:**

\[
H=-\sum_{k=1}^{K}p_k\log p_k.
\]

Với hồi quy, tiêu chí có thể dựa trên phương sai hoặc sai số bình phương trong các nút. Một số estimator hỗ trợ thêm tiêu chí khác như absolute error hoặc Poisson deviance, tùy loại bài toán và phiên bản thư viện.

### 3.4. Khi không tìm được phép chia hợp lệ

Nếu không có phép chia thỏa các điều kiện, nút trở thành lá. Các điều kiện dừng thường liên quan đến:

- Số mẫu tối thiểu để tiếp tục chia;
- Số mẫu tối thiểu trong mỗi lá;
- Độ sâu tối đa;
- Mức cải thiện impurity tối thiểu;
- Số lượng đặc trưng có thể thử.

Các điều kiện này kiểm soát độ phức tạp của từng cây và ảnh hưởng trực tiếp tới bias–variance của toàn ensemble.

## 4. Extra Trees khác Random Forest như thế nào?

Cả Extra Trees và Random Forest đều là ensemble của cây quyết định, đều dùng ngẫu nhiên để tạo sự đa dạng giữa các cây và thường kết hợp nhiều cây để giảm phương sai. Khác biệt chủ yếu nằm ở cách tìm ngưỡng chia và cách lấy mẫu huấn luyện mặc định.

| Đặc điểm | Random Forest | Extra Trees |
|---|---|---|
| Chọn đặc trưng tại nút | Thường lấy ngẫu nhiên một tập con | Thường lấy ngẫu nhiên một tập con |
| Chọn ngưỡng chia | Tìm ngưỡng tốt nhất trong các ngưỡng ứng viên | Sinh ngưỡng ngẫu nhiên rồi chọn tốt nhất trong các ngưỡng ngẫu nhiên |
| Bootstrap mặc định trong scikit-learn | Có | Không |
| Mức ngẫu nhiên tại phép chia | Chủ yếu ở tập đặc trưng | Ở tập đặc trưng và ngưỡng chia |
| Độ tương quan giữa cây | Thường được giảm nhờ bootstrap và feature subsampling | Có thể giảm thêm nhờ random threshold |
| Chi phí tìm ngưỡng | Có thể cần đánh giá nhiều ngưỡng | Thường thấp hơn vì chỉ đánh giá tập ngưỡng ngẫu nhiên |
| Đánh đổi thường gặp | Cây có thể fit từng phần dữ liệu chặt hơn | Tăng ngẫu nhiên có thể giảm variance nhưng tăng bias |

Các dòng về bootstrap là mặc định phổ biến của hai estimator trong scikit-learn; tham số có thể được cấu hình khác đi. Extra Trees vẫn có thể bật bootstrap, còn Random Forest cũng có thể tắt bootstrap.

### 4.1. Random Forest tìm ngưỡng như thế nào?

Tại một nút, Random Forest thường:

1. Chọn tập con đặc trưng;
2. Xét các ngưỡng khả thi trên các đặc trưng đó;
3. Chọn ngưỡng cho mức giảm impurity tốt nhất.

Việc chọn tập con đặc trưng làm các cây khác nhau, nhưng mỗi cây vẫn tìm phép chia tương đối tối ưu trong các đặc trưng đã chọn.

### 4.2. Extra Trees thêm ngẫu nhiên ở đâu?

Extra Trees giữ ý tưởng chọn tập con đặc trưng, đồng thời sinh ngưỡng ngẫu nhiên. Nhờ vậy, hai cây có thể chọn các ranh giới khác nhau ngay cả khi được huấn luyện trên cùng dữ liệu.

Tăng ngẫu nhiên không bảo đảm Extra Trees luôn tốt hơn Random Forest. Hiệu quả phụ thuộc số mẫu, số đặc trưng, nhiễu, cấu trúc dữ liệu và siêu tham số.

### 4.3. So sánh với Bagging

Bagging tạo nhiều tập bootstrap từ dữ liệu huấn luyện, fit một mô hình trên từng tập và kết hợp dự đoán. Bagging có thể dùng cây quyết định hoặc estimator khác.

Extra Trees là một phương pháp ngẫu nhiên hóa cây theo cách chia nút. Khi bật bootstrap, nó đồng thời có thêm thành phần lấy mẫu kiểu bagging; khi bootstrap tắt, sự đa dạng chủ yếu đến từ đặc trưng và ngưỡng chia.

## 5. Kết hợp dự đoán của nhiều cây

Sau khi xây dựng \(T\) cây, Extra Trees kết hợp đầu ra của từng cây.

### 5.1. Phân loại

Gọi \(h_t(\mathbf{x})\) là lớp dự đoán của cây thứ \(t\). Bỏ phiếu đa số có dạng:

\[
\hat y=\operatorname{mode}
\{h_1(\mathbf{x}),\ldots,h_T(\mathbf{x})\}.
\]

Trong scikit-learn, bộ phân loại ensemble thường tổng hợp xác suất lớp từ các cây rồi chọn lớp có xác suất trung bình lớn nhất:

\[
\hat P(Y=k\mid\mathbf{x})
=\frac1T\sum_{t=1}^{T}
\hat P_t(Y=k\mid\mathbf{x}).
\]

Xác suất của từng cây thường được tính từ tỷ lệ lớp trong lá tương ứng. Vì vậy, xác suất ensemble là trung bình của các ước lượng từ cây, không tự động được calibration hoàn hảo.

### 5.2. Hồi quy

Với cây hồi quy, dự đoán ensemble là trung bình:

\[
\hat f(\mathbf{x})
=\frac1T\sum_{t=1}^{T}\hat f_t(\mathbf{x}).
\]

Mỗi cây thường dự đoán giá trị trung bình hoặc một thống kê phù hợp của các mẫu trong lá. Trung bình nhiều cây làm dự đoán ít phụ thuộc vào một cấu trúc cây đơn lẻ.

### 5.3. Vì sao trung bình giúp giảm phương sai?

Nếu mỗi cây có phương sai \(\sigma^2\), và tương quan giữa hai cây bất kỳ xấp xỉ \(\rho\), phương sai của trung bình \(T\) cây trong một mô hình đơn giản là:

\[
\operatorname{Var}(\bar f)
=
\sigma^2\left(\rho+\frac{1-\rho}{T}\right).
\]

Khi số cây tăng, thành phần phụ thuộc \(1/T\) giảm, nhưng phần tương quan \(\rho\sigma^2\) vẫn còn. Do đó, giảm tương quan giữa cây có thể quan trọng không kém tăng số cây.

Công thức này là mô hình minh họa với giả định phương sai và tương quan đồng nhất; ensemble thực tế có thể phức tạp hơn.

## 6. Vai trò của các siêu tham số

Extra Trees có nhiều siêu tham số điều khiển mức ngẫu nhiên, độ phức tạp của cây và cách kết hợp.

### 6.1. n_estimators

Số cây trong ensemble.

- Tăng số cây thường làm kết quả ổn định hơn;
- Chi phí huấn luyện, bộ nhớ và dự đoán tăng;
- Sau một mức nhất định, lợi ích bổ sung thường giảm;
- Tăng số cây không nhất thiết làm overfitting tăng theo cách giống tăng độ sâu một cây, nhưng cũng không sửa bias hoặc leakage.

Nên theo dõi metric validation và thời gian dự đoán khi tăng số cây.

### 6.2. max_features

Số lượng hoặc tỷ lệ đặc trưng được xét tại mỗi nút.

Có thể cấu hình bằng:

- Số nguyên: số đặc trưng cụ thể;
- Số thực: tỷ lệ phần trăm đặc trưng;
- `"sqrt"` hoặc `"log2"`: quy tắc dựa trên căn bậc hai hoặc logarit;
- `None` hoặc giá trị tương ứng dùng toàn bộ đặc trưng, tùy estimator.

Giảm số đặc trưng ứng viên làm cây đa dạng hơn nhưng có thể khiến mỗi phép chia yếu hơn. Tăng số đặc trưng có thể cải thiện khả năng chọn tín hiệu tại nút nhưng làm các cây tương quan hơn.

### 6.3. max_depth

Độ sâu tối đa của mỗi cây.

- Cây sâu có thể học tương tác và vùng quyết định phức tạp;
- Cây quá sâu có thể tạo lá rất nhỏ và học nhiễu;
- Giới hạn độ sâu làm giảm độ phức tạp nhưng có thể tăng bias.

Đặt `max_depth=None` cho phép cây phát triển đến khi điều kiện dừng khác được thỏa. Điều này không có nghĩa mọi cây đều phải có độ sâu giống nhau.

### 6.4. min_samples_split và min_samples_leaf

- `min_samples_split` quy định số mẫu tối thiểu tại một nút để được xem xét chia;
- `min_samples_leaf` quy định số mẫu tối thiểu ở mỗi lá.

Tăng `min_samples_leaf` thường làm dự đoán mượt và ổn định hơn, nhất là hồi quy. Nhưng nếu đặt quá cao, các vùng nhỏ có tín hiệu thật có thể bị gộp lại.

### 6.5. max_leaf_nodes và min_impurity_decrease

- `max_leaf_nodes` giới hạn số lá;
- `min_impurity_decrease` yêu cầu phép chia phải cải thiện tiêu chí ít nhất một mức nhất định.

Hai tham số này cung cấp cách kiểm soát độ phức tạp bổ sung bên cạnh độ sâu và kích thước lá.

### 6.6. bootstrap và max_samples

Trong scikit-learn, ExtraTreesClassifier và ExtraTreesRegressor thường mặc định `bootstrap=False`. Khi đó, mỗi cây được huấn luyện từ toàn bộ tập mẫu train, còn tính đa dạng đến từ quá trình chia ngẫu nhiên.

Nếu bật `bootstrap=True`, mỗi cây dùng một mẫu bootstrap. `max_samples` điều khiển số mẫu được lấy cho mỗi cây khi bootstrap bật. Đây là một nguồn ngẫu nhiên bổ sung, không phải điều kiện bắt buộc của Extra Trees.

### 6.7. criterion và class_weight

`criterion` chọn tiêu chí đánh giá phép chia. Với phân loại, có thể gặp Gini, entropy hoặc log loss tùy estimator/phiên bản. Với hồi quy, có thể dùng squared error hoặc tiêu chí khác được hỗ trợ.

`class_weight` điều chỉnh trọng số các lớp trong bài toán phân loại. Có thể dùng khi lớp mất cân bằng, nhưng cần kiểm tra trade-off precision/recall và không coi class weight là cách thay thế cho đánh giá theo chi phí.

### 6.8. random_state và n_jobs

- `random_state` giúp tái lập quá trình sinh ngẫu nhiên;
- `n_jobs` điều khiển mức song song khi huấn luyện hoặc dự đoán.

Để so sánh cấu hình công bằng, cần cố định cách chia dữ liệu và lưu seed. Nên thử thêm nhiều seed khi đánh giá độ ổn định thay vì dựa vào một seed duy nhất.

## 7. Đánh đổi bias–variance khi tăng ngẫu nhiên

Extra Trees tạo các phép chia ngẫu nhiên hơn, làm cây khác nhau hơn. Điều này có thể giảm tương quan và phương sai của ensemble, nhưng từng phép chia ngẫu nhiên có thể kém tối ưu hơn phép chia tìm kiếm kỹ lưỡng.

### 7.1. Khi tăng ngẫu nhiên

Nếu giảm `max_features` hoặc tăng mức ngẫu nhiên của ngưỡng:

- Các cây có thể khác nhau nhiều hơn;
- Tương quan lỗi giữa các cây có thể giảm;
- Ensemble có thể bớt nhạy với một số mẫu;
- Bias của từng cây hoặc của ensemble có thể tăng nếu phép chia yếu đi.

### 7.2. Khi ngẫu nhiên quá ít

Nếu các cây gần giống nhau, trung bình nhiều cây có thể không giảm phương sai đáng kể. Ensemble khi đó có thể không tận dụng hết lợi ích của đa dạng.

### 7.3. Khi ngẫu nhiên quá nhiều

Nếu mỗi nút chỉ xét rất ít đặc trưng hoặc ngưỡng quá ngẫu nhiên, cây có thể bỏ lỡ phép chia mang tín hiệu rõ. Ensemble có thể ổn định nhưng dự đoán chưa đủ chính xác do bias cao.

### 7.4. Cách tìm mức ngẫu nhiên phù hợp

Không có công thức chung để chọn `max_features`. Nên thử một lưới có kiểm soát, ví dụ:

\[
\text{max\_features}\in
\{\sqrt p,\ 0.5p,\ p\},
\]

kết hợp với `min_samples_leaf` và số cây. So sánh metric validation, độ lệch giữa các fold, thời gian, bộ nhớ và độ ổn định theo seed.

## 8. Phân loại và hồi quy với Extra Trees

Extra Trees có hai estimator chính trong scikit-learn: `ExtraTreesClassifier` và `ExtraTreesRegressor`.

### 8.1. ExtraTreesClassifier

Dùng khi nhãn là lớp rời rạc, chẳng hạn:

- Phân loại yêu cầu hỗ trợ theo nhóm;
- Dự đoán khách hàng có rời bỏ hay không;
- Phân loại trạng thái lỗi;
- Nhận diện giao dịch cần kiểm tra.

Đầu ra có thể gồm nhãn dự đoán và xác suất lớp trung bình từ các cây.

### 8.2. ExtraTreesRegressor

Dùng khi mục tiêu là giá trị số, chẳng hạn:

- Dự đoán nhu cầu;
- Ước lượng thời gian xử lý;
- Dự báo giá trị đơn hàng;
- Ước lượng mức tiêu thụ.

Đầu ra là trung bình dự đoán của các cây.

### 8.3. Hạn chế ngoại suy của cây hồi quy

Cây hồi quy chia không gian thành các vùng lá và thường dự đoán một thống kê của mẫu train trong lá. Extra Trees lấy trung bình nhiều cây nhưng vẫn kế thừa đặc điểm này: dự đoán thường không tiếp tục xu hướng tuyến tính ra ngoài miền dữ liệu train.

Nếu cần ngoại suy theo xu hướng, có thể so sánh với hồi quy tuyến tính, mô hình có thành phần xu hướng hoặc mô hình chuyên biệt. Không nên đánh giá khả năng ngoại suy chỉ bằng random split từ cùng miền dữ liệu.

## 9. Tiền xử lý và thiết kế đặc trưng

Cây quyết định thường không cần chuẩn hóa số như SVM hoặc Logistic Regression. Phép biến đổi tuyến tính đơn điệu trên một đặc trưng thường không làm thay đổi thứ tự các điểm và do đó ít ảnh hưởng tới các ngưỡng chia theo thứ tự.

Tuy nhiên, tiền xử lý vẫn cần thiết cho missing values, danh mục, văn bản và chất lượng dữ liệu.

### 9.1. Giá trị thiếu

Khả năng xử lý missing trực tiếp phụ thuộc estimator và phiên bản scikit-learn. Để pipeline có tính tương thích và hành vi rõ ràng, có thể dùng imputation:

- Numeric: median hoặc chiến lược phù hợp;
- Categorical: giá trị phổ biến hoặc nhãn riêng cho missing;
- Có thể thêm missing indicator nếu việc thiếu mang tín hiệu.

Imputer phải được fit trên train hoặc train fold. Không tính thống kê imputation trên toàn bộ dữ liệu trước khi chia.

### 9.2. Biến danh mục

Có thể dùng `OneHotEncoder` để mã hóa danh mục. Với số lượng danh mục lớn, one-hot có thể tạo ma trận nhiều chiều; cần kiểm tra bộ nhớ và hiệu quả.

Ordinal encoding gán số nguyên theo thứ tự có thể tạo quan hệ thứ tự giả nếu danh mục vốn không có thứ bậc. Chỉ dùng khi thứ tự đó có ý nghĩa hoặc được kiểm chứng.

### 9.3. Đặc trưng số

Không cần StandardScaler trong nhiều pipeline Extra Trees. Tuy vậy, cần kiểm tra:

- Đơn vị và kiểu dữ liệu;
- Giá trị bất hợp lý;
- Mã hóa số đang đại diện cho danh mục hay đại lượng;
- Biến có rò rỉ nhãn hoặc được tạo sau thời điểm dự đoán;
- Đặc trưng trùng lặp hoặc gần như hằng.

### 9.4. Văn bản

Extra Trees không trực tiếp hiểu câu chữ. Văn bản cần được biến đổi thành đặc trưng số như TF-IDF hoặc các đặc trưng tổng hợp. Ma trận TF-IDF thường rất thưa và có số chiều lớn; mô hình tuyến tính thường là baseline mạnh và tiết kiệm hơn để so sánh. Nếu dùng Extra Trees, cần kiểm tra bộ nhớ, thời gian và khả năng tổng quát.

## 10. Feature importance và giải thích mô hình

Extra Trees có thể cung cấp feature importance dựa trên mức giảm impurity tích lũy qua các cây. Đây thường được gọi là Mean Decrease in Impurity (MDI).

### 10.1. Impurity-based importance

Một đặc trưng được đánh giá cao nếu nó thường xuất hiện trong các phép chia giúp giảm impurity nhiều, có xét trọng số số mẫu đi qua nút. Giá trị được tổng hợp qua các cây và chuẩn hóa theo cách triển khai.

Ưu điểm:

- Tính nhanh sau khi huấn luyện;
- Có sẵn trong thuộc tính `feature_importances_`;
- Hữu ích để sàng lọc tín hiệu ban đầu.

Giới hạn:

- Có thể thiên lệch về đặc trưng liên tục hoặc đặc trưng có nhiều giá trị phân biệt;
- Các đặc trưng tương quan có thể chia sẻ hoặc thay thế tầm quan trọng;
- Giá trị importance không thể hiện chiều tác động;
- Không chứng minh quan hệ nhân quả.

### 10.2. Permutation importance

Permutation importance đo mức suy giảm metric khi xáo trộn một đặc trưng trên tập đánh giá:

\[
I_j=
S(\text{mô hình},X,y)
-
S(\text{mô hình},\pi_j(X),y),
\]

trong đó \(\pi_j(X)\) là dữ liệu sau khi xáo trộn cột \(j\), còn \(S\) là metric mà giá trị lớn hơn biểu thị kết quả tốt hơn.

Nên tính trên validation hoặc tập holdout dành cho phân tích sau khi đã khóa mô hình. Nếu dùng test để lựa chọn lại đặc trưng hoặc cấu hình, test không còn là đánh giá cuối độc lập.

### 10.3. Hạn chế với đặc trưng tương quan

Nếu hai đặc trưng tương quan mạnh, khi xáo trộn một cột, cột còn lại có thể vẫn chứa thông tin tương tự. Permutation importance riêng lẻ vì thế có thể đánh giá thấp vai trò của từng cột.

Có thể xem importance theo nhóm đặc trưng, thử loại cả nhóm trong validation hoặc dùng phương pháp giải thích phù hợp. Không diễn giải thứ hạng importance như danh sách nguyên nhân tác động.

## 11. Đánh giá và chọn siêu tham số

Chất lượng Extra Trees cần được đánh giá trên dữ liệu chưa dùng để fit. Cách chia phải phản ánh kịch bản triển khai.

### 11.1. Metric cho phân loại

Tùy mục tiêu, có thể dùng:

- Accuracy khi lớp và chi phí lỗi tương đối cân bằng;
- Balanced accuracy khi tỷ lệ lớp khác nhau;
- Precision, recall và F1 theo từng lớp;
- Macro F1 khi cần coi trọng lớp hiếm;
- ROC-AUC hoặc average precision cho đánh giá xếp hạng;
- Log loss và Brier score nếu quan tâm xác suất.

Không chọn metric chỉ vì thuận tiện. Ví dụ, phát hiện lỗi hiếm thường cần xem recall, precision và số cảnh báo trên mỗi đơn vị thời gian.

### 11.2. Metric cho hồi quy

- MAE: sai số tuyệt đối trung bình, dễ diễn giải theo đơn vị mục tiêu;
- RMSE: phạt mạnh sai số lớn;
- \(R^2\): so sánh với baseline dự đoán trung bình;
- Metric theo phân đoạn: xem vùng giá trị hoặc nhóm nghiệp vụ cụ thể.

Có thể báo cáo thêm độ ổn định của metric qua các fold và sai số ở vùng quan trọng.

### 11.3. Cross-validation phù hợp

- StratifiedKFold: phân loại với mẫu độc lập và cần giữ tỷ lệ lớp;
- GroupKFold hoặc StratifiedGroupKFold: khi có nhiều dòng trên cùng khách hàng, thiết bị hoặc thực thể;
- TimeSeriesSplit hoặc chia theo thời gian: khi dự đoán tương lai;
- Nested CV: khi cần đánh giá toàn bộ quy trình chọn nhiều siêu tham số và dữ liệu không có test holdout đủ lớn.

Các bước imputation, encoding, chọn đặc trưng và mọi thao tác học thống kê phải nằm trong pipeline của từng fold.

### 11.4. Lưới siêu tham số ban đầu

Một lưới thử nghiệm có thể gồm:

| Tham số | Giá trị ứng viên minh họa | Tác động cần quan sát |
|---|---|---|
| n_estimators | 200, 500, 800 | Độ ổn định và chi phí |
| max_features | sqrt, 0.5, 1.0 | Mức ngẫu nhiên và tương quan cây |
| max_depth | None, 10, 20, 40 | Độ phức tạp |
| min_samples_leaf | 1, 2, 5, 10 | Mức mượt của lá |
| min_samples_split | 2, 5, 10 | Điều kiện tiếp tục chia |
| bootstrap | False, True | Nguồn ngẫu nhiên từ lấy mẫu |
| class_weight | None, balanced | Trade-off giữa các lớp |

Đây là lưới khởi đầu, không phải cấu hình tối ưu mặc định. Nên giảm phạm vi sau khi có kết quả sơ bộ và cân nhắc ngân sách tính toán.

## 12. Bootstrap và Out-of-Bag (OOB)

Khi `bootstrap=True`, mỗi cây được huấn luyện trên một mẫu bootstrap lấy có hoàn lại từ tập train. Một số mẫu train không xuất hiện trong bootstrap của một cây cụ thể; chúng được gọi là out-of-bag đối với cây đó.

### 12.1. OOB score

Với các cây mà một mẫu bị bỏ ngoài bootstrap, ta có thể kết hợp dự đoán của chúng để ước lượng chất lượng trên mẫu đó. Trong scikit-learn, `oob_score=True` có thể bật ước lượng OOB khi bootstrap được bật và estimator hỗ trợ.

OOB hữu ích như một tín hiệu đánh giá nội bộ mà không cần tạo validation riêng cho từng cây. Tuy nhiên, nó không thay thế hoàn toàn test độc lập, đặc biệt khi cần đánh giá theo thời gian, nhóm hoặc phân phối triển khai khác.

### 12.2. Extra Trees mặc định không bootstrap

Extra Trees trong scikit-learn thường dùng toàn bộ tập train cho mỗi cây khi `bootstrap=False`. Khi đó không có tập OOB theo cơ chế bootstrap. Muốn dùng OOB, cần bật bootstrap và cấu hình phù hợp.

### 12.3. OOB không giải quyết mọi leakage

Nếu dữ liệu có bản sao, cùng khách hàng hoặc thông tin tương lai bị trộn giữa các mẫu, OOB vẫn có thể lạc quan. OOB chỉ loại một số mẫu khỏi một cây cụ thể; nó không tự hiểu cấu trúc nhóm hoặc thời gian của dữ liệu.

## 13. Ví dụ Python: ExtraTreesClassifier và GridSearchCV

Ví dụ dưới đây tạo dữ liệu phân loại giả định có lớp thiểu số. Ta dùng imputer và ExtraTreesClassifier trong pipeline, sau đó chọn một số siêu tham số bằng StratifiedKFold. Cây không cần StandardScaler trong ví dụ này.

```python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    balanced_accuracy_score,
    average_precision_score,
)

X, y = make_classification(
    n_samples=2400,
    n_features=24,
    n_informative=9,
    n_redundant=5,
    n_clusters_per_class=2,
    weights=[0.82, 0.18],
    class_sep=0.9,
    flip_y=0.02,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=7,
)

pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("model", ExtraTreesClassifier(
        n_estimators=400,
        random_state=42,
        n_jobs=1,
    )),
])

parameter_grid = {
    "model__max_features": ["sqrt", 0.5, 1.0],
    "model__max_depth": [None, 15, 30],
    "model__min_samples_leaf": [1, 2, 5],
    "model__class_weight": [None, "balanced"],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=11,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=parameter_grid,
    scoring="average_precision",
    cv=cv,
    n_jobs=-1,
    refit=True,
)

search.fit(X_train, y_train)

best_model = search.best_estimator_
best_model.set_params(model__n_jobs=-1)
prediction = best_model.predict(X_test)
probability = best_model.predict_proba(X_test)[:, 1]

print("Best parameters:", search.best_params_)
print("Best CV average precision:", search.best_score_)
print("Test average precision:", average_precision_score(y_test, probability))
print("Test balanced accuracy:", balanced_accuracy_score(y_test, prediction))
print(confusion_matrix(y_test, prediction))
print(classification_report(y_test, prediction))
```

Giải thích:

- Dữ liệu được chia train/test trước khi fit pipeline;
- Imputer chỉ học median từ phần train hoặc train fold;
- `max_features` điều khiển số đặc trưng ứng viên tại mỗi nút;
- `min_samples_leaf` và `max_depth` điều khiển độ phức tạp của cây;
- `class_weight` được thử để đánh giá ảnh hưởng lên lớp thiểu số;
- Average precision được dùng làm metric lựa chọn trong ví dụ mất cân bằng;
- Test chỉ được dùng sau khi cấu hình đã được chọn.

Ví dụ dùng dữ liệu số độc lập để minh họa. Với dữ liệu theo khách hàng, thời gian hoặc chi nhánh, hãy thay split và CV bằng group-aware hoặc time-aware strategy.

### 13.1. Đọc feature importance

Sau khi fit, có thể lấy importance từ ExtraTreesClassifier bên trong pipeline:

```python
fitted_model = best_model.named_steps["model"]

for name, importance in enumerate(fitted_model.feature_importances_):
    print(name, importance)
```

Các giá trị trên là impurity-based importance. Với dữ liệu có tên cột, nên giữ danh sách tên đặc trưng sau preprocessing để ánh xạ chính xác. Nếu dùng OneHotEncoder, một trường gốc có thể tạo nhiều cột; cần tổng hợp theo nhóm nếu muốn diễn giải ở cấp trường.

### 13.2. Permutation importance trên tập holdout

```python
from sklearn.inspection import permutation_importance

importance = permutation_importance(
    best_model,
    X_test,
    y_test,
    scoring="average_precision",
    n_repeats=10,
    random_state=17,
    n_jobs=-1,
)

order = importance.importances_mean.argsort()[::-1]

for index in order[:10]:
    print(
        index,
        importance.importances_mean[index],
        importance.importances_std[index],
    )
```

Đoạn này dùng holdout để mô tả mức phụ thuộc của mô hình đã khóa vào từng cột. Không nên tiếp tục điều chỉnh mô hình theo test sau khi xem kết quả; nếu cần lựa chọn đặc trưng, thực hiện trên validation hoặc trong CV.

## 14. Ví dụ Python: ExtraTreesRegressor

Extra Trees cũng có thể dùng cho hồi quy. Ví dụ sau tạo dữ liệu số giả định, huấn luyện ExtraTreesRegressor và đánh giá bằng MAE, RMSE, \(R^2\).

```python
from sklearn.datasets import make_friedman1
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

X, y = make_friedman1(
    n_samples=1800,
    n_features=12,
    noise=1.5,
    random_state=21,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=9,
)

regressor = ExtraTreesRegressor(
    n_estimators=500,
    max_features=0.8,
    min_samples_leaf=2,
    random_state=42,
    n_jobs=-1,
)

regressor.fit(X_train, y_train)
prediction = regressor.predict(X_test)

rmse = mean_squared_error(y_test, prediction) ** 0.5

print("MAE:", mean_absolute_error(y_test, prediction))
print("RMSE:", rmse)
print("R2:", r2_score(y_test, prediction))
```

Trong ví dụ này, không cần StandardScaler. Tuy nhiên, nếu pipeline có các bước tiền xử lý khác, chúng vẫn cần được fit đúng phạm vi train. Khi dùng dữ liệu có thời gian, không nên dùng random split nếu mục tiêu là dự báo các thời điểm tương lai.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ Extra Trees chỉ là Random Forest với tên khác | Bỏ qua ngẫu nhiên ở ngưỡng chia | So sánh cách sinh threshold và bootstrap |
| Cho rằng mọi ngưỡng đều được tối ưu toàn cục | Hiểu sai cơ chế tìm split | Nhớ rằng Extra Trees chọn tốt nhất trong tập ngưỡng ngẫu nhiên |
| Tăng n_estimators vô hạn | Tăng chi phí nhưng lợi ích giảm dần | Theo dõi metric và thời gian |
| Giảm max_features quá mạnh | Cây có thể bỏ lỡ tín hiệu quan trọng | Tune cùng validation |
| Để cây quá sâu và lá quá nhỏ | Dễ học nhiễu, dự đoán kém ổn định | Tune max_depth và min_samples_leaf |
| Cho rằng bootstrap luôn bật | Hiểu sai dữ liệu mỗi cây nhận | Kiểm tra bootstrap và max_samples |
| Dùng OOB khi bootstrap=False | Không có mẫu OOB theo cơ chế bootstrap | Bật bootstrap nếu muốn OOB |
| Dùng impurity importance như quan hệ nhân quả | Diễn giải sai vai trò đặc trưng | Dùng permutation/nhóm đặc trưng và kiểm tra giả thuyết |
| Dùng random split cho dữ liệu nhóm hoặc thời gian | Đánh giá quá lạc quan | Group-aware hoặc time-aware split |
| Cho rằng cây cần chuẩn hóa như SVM | Thêm bước không cần thiết và có thể gây nhiễu pipeline | Chỉ scale khi có lý do |
| Dùng tree regression để ngoại suy xu hướng | Dự đoán ngoài miền thường bị giới hạn | Đánh giá extrapolation và so sánh mô hình xu hướng |
| Chỉ báo cáo accuracy với lớp hiếm | Che giấu recall thấp | Dùng macro F1, recall, PR-AUC và chi phí |

## 16. Bài tập tự luyện

### Bài 1 – Cơ chế ngẫu nhiên hóa

Một nút của Extra Trees có 4 đặc trưng ứng viên. Thuật toán sinh một ngưỡng ngẫu nhiên cho mỗi đặc trưng rồi tính impurity gain.

1. Extra Trees chọn phép chia cuối cùng theo nguyên tắc nào?
2. Vì sao ngưỡng được chọn không nhất thiết là ngưỡng tốt nhất nếu thử mọi giá trị?
3. Điều gì xảy ra với mức đa dạng nếu tăng số đặc trưng ứng viên?
4. Vì sao một phép chia ngẫu nhiên có thể vẫn hữu ích cho ensemble?

### Bài 2 – So sánh Extra Trees và Random Forest

Một dự án có dữ liệu nhiễu vừa phải, nhiều đặc trưng số và cần mô hình huấn luyện nhanh.

1. Nêu hai khác biệt cơ chế giữa Random Forest và Extra Trees.
2. Vì sao Extra Trees có thể huấn luyện nhanh hơn trong một số tình huống?
3. Vì sao không thể kết luận Extra Trees luôn chính xác hơn?
4. Đề xuất cách so sánh công bằng hai mô hình.

### Bài 3 – Chọn siêu tham số

Kết quả CV macro F1:

| Cấu hình | max_features | min_samples_leaf | CV macro F1 |
|---|---:|---:|---:|
| A | sqrt | 1 | 0,82 |
| B | 0,5 | 2 | 0,85 |
| C | 1,0 | 1 | 0,81 |
| D | 0,5 | 10 | 0,79 |

1. Cấu hình nào có CV macro F1 cao nhất?
2. Vì sao cấu hình C có thể kém hơn B dù xét nhiều đặc trưng hơn?
3. Cấu hình D có dấu hiệu gì về độ phức tạp cây?
4. Nếu B và A có chênh lệch nhỏ trong sai số chuẩn CV, cần cân nhắc điều gì?

### Bài 4 – Bootstrap và OOB

Một ExtraTreesClassifier được khởi tạo với bootstrap=False và oob_score=True.

1. Vì sao cấu hình này không phù hợp để tính OOB?
2. Cần thay đổi tham số nào?
3. OOB có thay thế được test theo thời gian không?
4. Nêu một tình huống OOB có thể đánh giá quá lạc quan.

### Bài 5 – Feature importance và triển khai

Một mô hình Extra Trees dự đoán khách hàng rời bỏ. Importance cho thấy mã chi nhánh đứng đầu, nhưng khi triển khai ở chi nhánh mới, hiệu quả giảm mạnh.

1. Vì sao mã chi nhánh có thể là shortcut?
2. Vì sao impurity importance không chứng minh chi nhánh gây ra rời bỏ?
3. Thiết kế phép đánh giá để đo khả năng chuyển giao sang chi nhánh mới.
4. Nên theo dõi những chỉ số drift và metric nào?
5. Đề xuất cách kiểm tra giá trị thực của nhóm đặc trưng chi nhánh.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Chọn phép chia có impurity gain tốt nhất trong tập phép chia ngẫu nhiên đã sinh. Nó không nhất thiết là tối ưu toàn cục vì không duyệt mọi ngưỡng khả thi. Tăng số đặc trưng ứng viên có thể giảm ngẫu nhiên do nhiều lựa chọn hơn và làm các cây tương đồng hơn. Phép chia ngẫu nhiên có ích vì nó tạo cấu trúc khác nhau giữa cây, giúp giảm tương quan lỗi khi kết hợp.

**Bài 2.** Random Forest thường chọn tập con đặc trưng rồi tối ưu ngưỡng trong tập ứng viên; Extra Trees còn sinh ngưỡng ngẫu nhiên rồi chọn ngưỡng tốt nhất trong số đó. Extra Trees có thể nhanh hơn vì không cần tìm kiếm chi tiết trên mọi ngưỡng. Tăng ngẫu nhiên có thể giảm variance nhưng tăng bias. So sánh trên cùng split/CV, metric, ngân sách tài nguyên và seed; báo cáo cả thời gian huấn luyện/dự đoán.

**Bài 3.** B có CV macro F1 cao nhất là 0,85. C có thể tạo các cây tương quan hơn hoặc quá khớp các phép chia cục bộ; số đặc trưng nhiều hơn không đảm bảo tổng quát tốt hơn. D có lá lớn hơn và cây thường đơn giản hơn, có thể underfit. Nếu chênh lệch nằm trong bất định, cân nhắc độ ổn định, chi phí và độ phức tạp trước khi chọn.

**Bài 4.** OOB dựa trên mẫu không được chọn vào bootstrap của cây, nên bootstrap=False không tạo tập OOB theo cơ chế đó. Bật bootstrap=True để sử dụng OOB nếu estimator hỗ trợ. OOB không thay thế test theo thời gian vì mẫu OOB vẫn đến từ cùng phân phối train. Dữ liệu có bản sao hoặc nhiều dòng cùng khách hàng có thể khiến OOB quá lạc quan.

**Bài 5.** Mã chi nhánh có thể mã hóa quy trình, phân khúc hoặc tỷ lệ nhãn riêng của các chi nhánh trong train. Importance chỉ đo đóng góp dự đoán theo tiêu chí mô hình, không chứng minh nhân quả. Giữ một số chi nhánh hoàn toàn ngoài train làm test hoặc dùng group split theo chi nhánh. Theo dõi phân phối đặc trưng, unknown category, missing, tỷ lệ nhãn và metric theo chi nhánh. So sánh mô hình có/không có nhóm đặc trưng chi nhánh trên validation group-aware, kiểm tra hiệu quả ở chi nhánh mới và khả năng ổn định theo thời gian.

</details>

## 17. Mẫu đặc tả thí nghiệm Extra Trees

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Phân loại hay hồi quy, nhãn/mục tiêu và thời điểm dự đoán |
| Đơn vị dữ liệu | Mẫu, khách hàng, thiết bị, giao dịch hoặc thời điểm |
| Đặc trưng | Tên, ý nghĩa, kiểu dữ liệu và thời điểm khả dụng |
| Tiền xử lý | Missing, encoding, text features và phạm vi fit |
| Estimator | ExtraTreesClassifier hoặc ExtraTreesRegressor |
| Số cây | n_estimators và lý do chọn |
| Ngẫu nhiên hóa | max_features, bootstrap, random_state |
| Độ phức tạp | max_depth, min_samples_split, min_samples_leaf, max_leaf_nodes |
| Tiêu chí chia | criterion và min_impurity_decrease |
| Mất cân bằng | class_weight, sample_weight và cách đánh giá |
| Validation | Stratified, group-aware hoặc time-aware CV |
| Metric | Macro F1/PR-AUC hoặc MAE/RMSE/R2 cùng metric theo nhóm |
| Importance | Impurity-based, permutation và phân tích tương quan |
| OOB | Có bật bootstrap/OOB hay không và giới hạn |
| Tài nguyên | Thời gian fit, dự đoán, bộ nhớ và kích thước mô hình |
| Độ ổn định | Nhiều seed, độ lệch metric và độ ổn định theo nhóm |
| Phiên bản | Dataset, preprocessing, thư viện, seed và cấu hình |

**Nguyên tắc cốt lõi:** Extra Trees tạo nhiều cây bằng cách ngẫu nhiên hóa cả tập đặc trưng ứng viên và ngưỡng chia tại mỗi nút, rồi chọn phép chia tốt nhất trong tập ngẫu nhiên đó. Sự đa dạng có thể giảm tương quan giữa cây và phương sai của ensemble, nhưng mức ngẫu nhiên quá cao có thể làm tăng bias. Hãy so sánh với Random Forest trên cùng quy trình đánh giá, tune số đặc trưng và kích thước lá bằng validation/CV, kiểm tra feature importance cẩn thận và đánh giá trên đúng nhóm hoặc thời gian mà hệ thống sẽ gặp khi triển khai.
