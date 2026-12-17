# Bias, variance và lý do kết hợp nhiều mô hình

## Mục tiêu học tập

Trong chương **Mô hình tổ hợp** của module **AI_MACHINE_LEARNING**, một mô hình đơn có thể dự đoán chưa tốt vì học thiếu cấu trúc của dữ liệu, quá nhạy với mẫu huấn luyện hoặc bị giới hạn bởi giả định của thuật toán. Ensemble learning (học tổ hợp) kết hợp nhiều mô hình để tận dụng điểm mạnh của từng mô hình và giảm một phần sai số dự đoán.

Sau bài học, bạn có thể:

1. Phân biệt **bias (độ chệch)**, **variance (phương sai)** và **irreducible noise (nhiễu không thể loại bỏ)** trong bài toán dự đoán.
2. Giải thích bias-variance trade-off và nhận diện dấu hiệu underfitting, overfitting.
3. Hiểu vì sao trung bình nhiều dự đoán có thể giảm variance, đặc biệt khi lỗi của các mô hình không tương quan hoàn toàn.
4. Phân biệt bagging, random forest, boosting, voting và stacking.
5. Giải thích vai trò của tính đa dạng giữa các mô hình và vì sao kết hợp nhiều mô hình giống hệt nhau chưa chắc cải thiện kết quả.
6. Chọn cách kết hợp theo mục tiêu, dữ liệu, chi phí tính toán và yêu cầu giải thích.
7. Thiết kế thí nghiệm ensemble công bằng bằng validation, cross-validation và out-of-bag evaluation.
8. Xây dựng và đánh giá các mô hình tổ hợp bằng scikit-learn, tránh data leakage.

**Ý tưởng cốt lõi:** Kết hợp nhiều mô hình có ích khi mỗi mô hình học được tín hiệu có giá trị và các lỗi của chúng không trùng lặp hoàn toàn. Trung bình có thể làm dự đoán ổn định hơn; các chiến lược tuần tự hoặc học cách phối hợp có thể tận dụng những điểm yếu khác nhau của mô hình đơn.

## 1. Vì sao một mô hình đơn có thể dự đoán sai?

Giả sử cần dự đoán giá nhà từ diện tích, vị trí, tuổi công trình và số phòng. Ta có một tập huấn luyện hữu hạn, trong khi dữ liệu tương lai có thể chứa nhiễu, biến động và các trường hợp chưa từng xuất hiện.

Một mô hình có thể sai theo nhiều cách:

- Mô hình quá đơn giản, không thể biểu diễn quan hệ thật trong dữ liệu.
- Mô hình quá linh hoạt, học cả nhiễu và đặc điểm ngẫu nhiên của mẫu train.
- Một số quan sát bị đo sai hoặc gán nhãn sai.
- Các đặc trưng chưa mô tả đủ thông tin cần thiết.
- Phân phối dữ liệu khi triển khai thay đổi so với lúc huấn luyện.

Bias và variance giúp phân tích hai nguồn sai số quan trọng liên quan đến độ phức tạp của mô hình. Chúng không bao quát mọi vấn đề như leakage, drift hoặc nhãn sai, nhưng là khung tư duy hữu ích để hiểu vì sao ensemble có thể cải thiện dự đoán.

## 2. Bias: sai lệch có tính hệ thống

### 2.1. Định nghĩa trực giác

**Bias (độ chệch)** mô tả mức dự đoán trung bình của một quy trình học lệch khỏi hàm mục tiêu thật.

Giả sử tại một điểm đầu vào $x$, ta có thể huấn luyện mô hình trên nhiều tập dữ liệu khác nhau được lấy từ cùng một quy trình. Mỗi tập tạo ra một mô hình hơi khác nhau. Trung bình dự đoán của các mô hình đó là:

\[
\mathbb E_{\mathcal D}[\hat f_{\mathcal D}(x)].
\]

Bias tại $x$ có thể biểu diễn:

\[
Bias(x)=\mathbb E_{\mathcal D}[\hat f_{\mathcal D}(x)]-f(x),
\]

trong đó $f(x)$ là giá trị mục tiêu trung bình thật tại $x$ và $\mathcal D$ biểu diễn tập huấn luyện ngẫu nhiên.

Nếu dự đoán trung bình luôn thấp hơn mục tiêu thật khoảng 10 đơn vị, mô hình có bias âm khoảng -10 tại vùng đó.

### 2.2. Underfitting thường gắn với bias cao

Underfitting xảy ra khi mô hình quá đơn giản để nắm bắt cấu trúc quan trọng của dữ liệu.

Ví dụ, quan hệ giá nhà theo diện tích có thể cong hoặc có ngưỡng, nhưng ta chỉ fit một đường thẳng đơn giản. Mô hình có thể bỏ lỡ hiệu ứng vị trí, quan hệ phi tuyến theo diện tích, tương tác giữa vị trí và diện tích hoặc khác biệt giữa căn hộ và nhà riêng.

Dấu hiệu thường gặp:

- Lỗi train cao.
- Lỗi validation/test cũng cao.
- Thêm dữ liệu tương tự không giúp nhiều nếu mô hình vẫn quá hạn chế.
- Residual có mẫu hình có hệ thống.

Cách xử lý có thể gồm tăng độ linh hoạt, thêm đặc trưng có ý nghĩa, giảm regularization hoặc chọn họ mô hình phù hợp hơn. Tăng độ phức tạp không phải lúc nào cũng tốt; cần xác nhận trên validation.

## 3. Variance: độ nhạy với tập huấn luyện

### 3.1. Định nghĩa trực giác

**Variance (phương sai)** mô tả mức dự đoán của mô hình thay đổi khi tập huấn luyện thay đổi.

Tại một điểm $x$:

\[
Var(x)=
\mathbb E_{\mathcal D}
\left[
\left(
\hat f_{\mathcal D}(x)
-\mathbb E_{\mathcal D}[\hat f_{\mathcal D}(x)]
\right)^2
\right].
\]

Nếu chỉ thay một phần dữ liệu train mà dự đoán tại $x$ thay đổi rất nhiều, mô hình có variance cao.

### 3.2. Overfitting thường gắn với variance cao

Một cây quyết định không giới hạn độ sâu có thể tạo các nhánh rất cụ thể để phân loại gần như hoàn hảo dữ liệu train. Một thay đổi nhỏ trong mẫu huấn luyện có thể làm thay đổi nhiều nhánh và tạo ra dự đoán khác.

Dấu hiệu thường gặp:

- Lỗi train rất thấp.
- Lỗi validation/test cao hơn đáng kể.
- Hiệu năng dao động giữa các fold hoặc các lần chia dữ liệu.
- Mô hình nhạy với một số quan sát, outlier hoặc nhãn nhiễu.

Cách xử lý có thể gồm regularization, giới hạn độ sâu, thu thập thêm dữ liệu, chọn đặc trưng, dùng cross-validation hoặc kết hợp nhiều mô hình có lỗi ít tương quan.

## 4. Irreducible noise: nhiễu không thể loại bỏ

Không phải mọi sai số đều đến từ mô hình. Ngay cả khi biết đúng hàm mục tiêu trung bình, kết quả quan sát vẫn có thể biến động do yếu tố ngẫu nhiên không có trong đặc trưng.

Ví dụ, hai căn nhà có cùng các đặc trưng được ghi nhận vẫn có thể có giá giao dịch khác nhau do thương lượng, thời điểm, tình trạng nội thất chưa quan sát hoặc yếu tố ngẫu nhiên.

Trong mô hình hồi quy:

\[
Y=f(X)+\varepsilon,
\]

với:

\[
\mathbb E[\varepsilon\mid X]=0,
\qquad
Var(\varepsilon\mid X)=\sigma^2(X).
\]

Nhiễu này không thể được loại bỏ chỉ bằng cách chọn mô hình phức tạp hơn. Muốn giảm phần sai số này cần thêm thông tin hữu ích, đo lường tốt hơn hoặc thay đổi mục tiêu dự đoán nếu phù hợp.

## 5. Phân rã bias-variance trong hồi quy

### 5.1. Công thức dưới squared error

Với một điểm $x$ cố định, giả sử dữ liệu được tạo theo:

\[
Y=f(x)+\varepsilon,
\qquad
\mathbb E[\varepsilon\mid x]=0,
\qquad
Var(\varepsilon\mid x)=\sigma^2.
\]

Nếu đánh giá dự đoán bằng squared error, kỳ vọng lỗi trên các tập train và quan sát mới có thể phân rã:

\[
\mathbb E_{\mathcal D,Y}
\left[
(Y-\hat f_{\mathcal D}(x))^2
\right]
=
Bias(x)^2+Var(x)+\sigma^2.
\]

Ba thành phần:

- **Bias²:** sai lệch có hệ thống của dự đoán trung bình.
- **Variance:** độ dao động giữa các mô hình học từ các tập train khác nhau.
- **Noise:** biến động vốn có của kết quả tại cùng đầu vào.

Công thức này áp dụng cho squared error trong bối cảnh giả định nêu trên. Với loss khác hoặc phân loại 0-1, không nên dùng nguyên xi công thức này như một đẳng thức tổng quát.

### 5.2. Ví dụ số

Giả sử tại một mức đầu vào:

- Mục tiêu trung bình thật: 100.
- Dự đoán trung bình của quy trình học: 108.
- Variance của dự đoán: 25.
- Noise variance: 16.

Khi đó:

\[
Bias=108-100=8,
\qquad Bias^2=64.
\]

Sai số bình phương kỳ vọng:

\[
64+25+16=105.
\]

Nếu ensemble làm variance giảm từ 25 xuống 9 nhưng bias và noise gần như giữ nguyên, lỗi kỳ vọng giảm còn:

\[
64+9+16=89.
\]

Đây là minh họa toán học: kết hợp mô hình có thể giảm thành phần variance, nhưng không nhất thiết sửa bias hoặc noise.

### 5.3. Đồ thị trực giác theo độ phức tạp

~~~text
Sai số
  ^
  | \                         Variance
  |  \                       /
  |   \                     /
  |    \____             __/
  |         \___________/       Tổng lỗi
  |       __/
  |   ___/                       Bias^2
  |__/
  +------------------------------------> Độ phức tạp mô hình

       Quá đơn giản          Quá linh hoạt
       bias cao              variance cao
~~~

Sơ đồ minh họa xu hướng thường gặp, không phải đường cong cố định cho mọi dataset. Noise không đổi theo độ phức tạp trong mô hình lý tưởng trên; tổng lỗi có thể có vùng tối ưu ở giữa.

## 6. Bias-variance trade-off

### 6.1. Vì sao phải cân bằng?

Khi tăng độ phức tạp mô hình, bias thường giảm vì mô hình biểu diễn được nhiều cấu trúc hơn, trong khi variance thường tăng vì mô hình nhạy hơn với chi tiết của tập train.

Khi tăng regularization hoặc đơn giản hóa mô hình, xu hướng thường đảo lại. Mục tiêu không phải làm bias bằng 0 hay variance bằng 0, mà là giảm lỗi tổng quát hóa trên dữ liệu tương lai.

### 6.2. Ví dụ các mô hình

| Mô hình | Cấu hình | Xu hướng có thể gặp |
| --- | --- | --- |
| Hồi quy tuyến tính đơn giản | Ít đặc trưng, dạng tuyến tính | Bias cao nếu quan hệ thật phi tuyến |
| Cây quyết định sâu | Nhiều nhánh, lá nhỏ | Bias thấp nhưng variance cao |
| Cây giới hạn độ sâu | Ít nhánh hơn | Bias tăng, variance có thể giảm |
| Random forest | Trung bình nhiều cây đa dạng | Thường giảm variance của cây đơn |
| Gradient boosting | Cây yếu học tuần tự | Có thể giảm bias; cần regularization để tránh overfit |

Đây là xu hướng, không phải đảm bảo. Dữ liệu, số mẫu, nhãn, đặc trưng và siêu tham số quyết định kết quả thực tế.

### 6.3. Learning curve giúp chẩn đoán

Learning curve vẽ lỗi train và validation theo số lượng mẫu huấn luyện:

- Cả hai lỗi đều cao và gần nhau: có thể bias cao.
- Lỗi train thấp, validation cao và cách xa: có thể variance cao.
- Validation còn giảm khi tăng dữ liệu: thu thập thêm dữ liệu có thể hữu ích.
- Cả hai đã ổn định nhưng vẫn cao: có thể cần đặc trưng hoặc mô hình phù hợp hơn.

Không kết luận chỉ từ một đường cong; cần xem độ bất định qua nhiều fold hoặc nhiều lần chia.

## 7. Vì sao kết hợp nhiều mô hình có thể hiệu quả?

### 7.1. Ý tưởng trung bình hóa

Giả sử ta có $M$ mô hình dự đoán cùng một đại lượng:

\[
\hat f_1(x),\hat f_2(x),\ldots,\hat f_M(x).
\]

Ensemble trung bình:

\[
\hat f_{\mathrm{ens}}(x)
=\frac1M\sum_{m=1}^{M}\hat f_m(x).
\]

Nếu các mô hình đều có tín hiệu hữu ích nhưng mắc những sai số khác nhau, việc trung bình có thể làm sai số riêng lẻ bù trừ nhau.

Ví dụ ba mô hình dự đoán giá lần lượt 4,8; 5,2; 5,0 tỷ đồng. Trung bình là 5,0 tỷ. Nếu một mô hình lệch cao và một mô hình lệch thấp, trung bình có thể ổn định hơn một dự đoán đơn lẻ.

### 7.2. Vì sao lỗi ít tương quan quan trọng?

Giả sử mỗi mô hình có phương sai dự đoán bằng $\sigma^2$ và mọi cặp mô hình có tương quan dự đoán $\rho$. Khi lấy trung bình $M$ mô hình, phương sai của trung bình là:

\[
Var(\bar f)
=
\sigma^2
\left[
\rho+\frac{1-\rho}{M}
\right].
\]

Ý nghĩa:

- Nếu $\rho=0$ (không tương quan), variance trung bình là $\sigma^2/M$.
- Nếu $\rho=1$ (tương quan hoàn toàn), variance vẫn là $\sigma^2$; trung bình không giảm variance.
- Nếu $0<\rho<1$, variance giảm khi tăng số mô hình nhưng có giới hạn do phần tương quan chung.

Do đó, tăng số lượng mô hình không tự động giúp. Nếu mọi mô hình giống nhau, học trên cùng dữ liệu và tạo gần như cùng lỗi, ensemble có thể không cải thiện đáng kể.

### 7.3. Ví dụ số về tương quan

Giả sử từng mô hình có variance dự đoán $\sigma^2=100$, ensemble gồm $M=10$ mô hình.

- Nếu $\rho=0$: variance trung bình là $100/10=10$.
- Nếu $\rho=0{,}5$: variance là $100[0{,}5+0{,}5/10]=55$.
- Nếu $\rho=1$: variance là 100.

Cùng số lượng 10 mô hình nhưng mức giảm variance khác nhau rõ rệt. Tính đa dạng có ích khi làm giảm tương quan giữa lỗi mà không làm từng mô hình quá yếu.

### 7.4. Bias của trung bình

Nếu tất cả mô hình có cùng bias $b$, trung bình của chúng vẫn có bias $b$. Trung bình hóa không tự loại bỏ một sai lệch chung.

Vì vậy, ensemble bagging thường đặc biệt hữu ích với mô hình có variance cao như cây sâu. Muốn giảm bias, có thể cần mô hình linh hoạt hơn, feature tốt hơn hoặc chiến lược học tuần tự như boosting.

## 8. Diversity: tạo các mô hình khác nhau có ích

### 8.1. Diversity là gì?

Diversity (tính đa dạng) mô tả mức các mô hình đưa ra dự đoán hoặc mắc lỗi khác nhau. Một ensemble tốt thường cần:

- Mỗi mô hình có năng lực dự đoán tốt hơn mức ngẫu nhiên.
- Các mô hình không mắc cùng một lỗi trên mọi quan sát.
- Sự khác biệt giữa mô hình có liên quan đến thông tin bổ sung, không chỉ là nhiễu vô ích.

### 8.2. Cách tạo diversity

Có thể tạo các mô hình khác nhau bằng huấn luyện trên bootstrap samples khác nhau, chọn tập con đặc trưng khác nhau, dùng thuật toán khác nhau (logistic regression, cây, SVM), thay đổi hyperparameter có chủ đích, dùng các biểu diễn đặc trưng khác nhau hoặc dùng các góc nhìn/nguồn dữ liệu bổ sung.

Không nên cố tạo diversity bằng cách làm mô hình kém đi một cách tùy tiện. Mô hình thành viên cần vẫn có chất lượng dự đoán chấp nhận được.

### 8.3. Đo sự đa dạng

Có thể so sánh:

- Tương quan giữa dự đoán số của các mô hình.
- Tỷ lệ quan sát mà hai mô hình mắc lỗi khác nhau.
- Tương quan giữa residual trong hồi quy.
- Disagreement rate trong phân loại.
- Hiệu năng từng mô hình và hiệu năng ensemble.

Không có một chỉ số diversity duy nhất luôn dự báo được ensemble tốt. Diversity cần được xem cùng chất lượng từng thành viên và hiệu năng kết hợp trên validation.

## 9. Bagging: giảm variance bằng huấn luyện song song

### 9.1. Bootstrap aggregation

Bagging (bootstrap aggregating) tạo nhiều tập huấn luyện bằng cách lấy mẫu có hoàn lại từ train. Mỗi tập bootstrap dùng để huấn luyện một mô hình cơ sở.

Quy trình:

1. Từ tập train có $n$ quan sát, lấy mẫu có hoàn lại $n$ lần để tạo một bootstrap sample.
2. Huấn luyện một base learner trên bootstrap sample đó.
3. Lặp lại để tạo $M$ mô hình.
4. Kết hợp dự đoán bằng trung bình (hồi quy) hoặc bỏ phiếu (phân loại).

Vì mỗi bootstrap sample khác nhau, các mô hình có thể khác nhau. Với base learner variance cao, trung bình hóa thường làm dự đoán ổn định hơn.

### 9.2. Vì sao bagging phù hợp với cây?

Cây quyết định sâu có thể thay đổi mạnh khi dữ liệu train thay đổi. Bootstrap tạo ra nhiều cây khác nhau; trung bình hoặc bỏ phiếu giúp giảm ảnh hưởng của các dao động riêng từng cây.

Bagging thường huấn luyện các mô hình song song, chủ yếu giảm variance, có thể giữ bias tương tự base learner hoặc thay đổi nhẹ, và tăng chi phí bộ nhớ/dự đoán do lưu nhiều mô hình.

Bagging không bảo đảm cải thiện nếu base learner vốn ổn định hoặc các mô hình bootstrap tương quan quá cao.

### 9.3. Out-of-bag (OOB)

Mỗi bootstrap sample có thể bỏ sót một phần quan sát train. Với một cây cụ thể, các quan sát không được chọn trong bootstrap sample đó gọi là out-of-bag đối với cây ấy.

Dự đoán OOB của một quan sát được tổng hợp từ những mô hình mà quan sát đó không tham gia huấn luyện. Đây là cách ước lượng hiệu năng nội bộ mà không cần một validation split riêng.

OOB hữu ích với bagging và random forest, nhưng không thay thế test cuối độc lập; không phù hợp nếu cấu trúc dữ liệu nhóm/thời gian bị phá vỡ bởi bootstrap ngẫu nhiên; chỉ có ý nghĩa khi mỗi quan sát nhận đủ dự đoán OOB; và cần chọn metric OOB phù hợp với mục tiêu.

## 10. Random forest: bagging cây kết hợp chọn feature ngẫu nhiên

### 10.1. Cơ chế

Random forest mở rộng bagging bằng cách thêm ngẫu nhiên ở bước chọn feature cho mỗi phép chia của cây. Nhờ vậy, các cây ít giống nhau hơn, đặc biệt khi có một số feature rất mạnh khiến mọi cây bagging thường chọn cùng các phép chia.

Quy trình khái quát:

1. Lấy bootstrap sample cho mỗi cây.
2. Tại mỗi nút, chỉ xét một tập con đặc trưng được chọn ngẫu nhiên.
3. Chọn phép chia tốt nhất trong tập con đó.
4. Phát triển cây theo quy tắc dừng.
5. Tổng hợp dự đoán của các cây.

### 10.2. Vì sao chọn feature ngẫu nhiên giúp?

Nếu mọi cây đều dùng cùng một feature mạnh để chia ở nút gốc, các cây có thể tương quan cao. Chọn ngẫu nhiên một tập con feature tạo cơ hội cho các cây học cấu trúc khác nhau.

Điều này có thể giảm tương quan giữa cây và cải thiện mức giảm variance khi tổng hợp. Tuy nhiên, chọn quá ít feature có thể làm từng cây yếu đi; cần điều chỉnh số feature xét tại mỗi split bằng validation.

### 10.3. Tham số thường gặp

- `n_estimators`: số cây.
- `max_depth`: độ sâu tối đa.
- `min_samples_split`: số mẫu tối thiểu để chia nút.
- `min_samples_leaf`: số mẫu tối thiểu ở lá.
- `max_features`: số đặc trưng xét ở mỗi split.
- `bootstrap`: có lấy mẫu bootstrap hay không.
- `class_weight`: trọng số lớp trong một số bài toán phân loại.

Tăng số cây thường làm dự đoán ổn định hơn tới một mức, nhưng làm tăng bộ nhớ và thời gian dự đoán. Độ sâu và kích thước lá điều khiển độ phức tạp từng cây.

## 11. Boosting: học tuần tự để sửa lỗi

### 11.1. Ý tưởng chung

Boosting tạo mô hình theo từng giai đoạn. Mỗi mô hình mới tập trung cải thiện những phần mà tổ hợp hiện tại dự đoán chưa tốt.

Khác bagging, các mô hình boosting không độc lập hoàn toàn: mô hình sau được xây dựng dựa trên kết quả hoặc gradient lỗi của mô hình trước.

Boosting có thể giảm bias bằng cách cộng dồn nhiều learner yếu. Nếu không regularize, nó cũng có thể overfit và variance tăng.

### 11.2. AdaBoost

AdaBoost khởi đầu với trọng số tương đương cho các quan sát. Sau mỗi learner:

- Tăng trọng số tương đối của các quan sát bị phân loại sai.
- Giảm trọng số tương đối của các quan sát phân loại đúng.
- Huấn luyện learner tiếp theo tập trung hơn vào những quan sát khó.
- Kết hợp learner bằng trọng số dựa trên hiệu năng của từng learner.

Trong AdaBoost phân loại nhị phân cổ điển, learner có lỗi huấn luyện thấp hơn mức ngẫu nhiên mới có thể được gán trọng số dương hữu ích. Một số biến thể hỗ trợ đa lớp và loss khác.

### 11.3. Gradient boosting

Gradient boosting xây dựng mô hình cộng:

\[
F_M(x)=F_0(x)+\sum_{m=1}^{M}\eta h_m(x),
\]

trong đó $h_m$ là learner ở bước $m$ và $\eta$ là learning rate (shrinkage).

Ở mỗi bước, learner mới được fit để xấp xỉ hướng giảm của hàm mất mát, thường là negative gradient tại dự đoán hiện tại. Với squared error, điều này tương ứng với việc fit phần dư theo cách quen thuộc.

Gradient boosting không chỉ «tăng trọng số mọi điểm sai» như AdaBoost; nó tối ưu theo gradient của loss đã chọn.

### 11.4. Tham số điều khiển boosting

- `n_estimators`: số bước/learner.
- `learning_rate`: mức đóng góp của mỗi learner.
- `max_depth` hoặc độ phức tạp của base learner: mức linh hoạt mỗi bước.
- `subsample`: tỷ lệ mẫu dùng ở mỗi bước trong stochastic gradient boosting.
- Regularization và early stopping: hạn chế học quá sát train.

Learning rate nhỏ thường cần nhiều cây hơn. Cây sâu có thể học tương tác phức tạp nhưng dễ overfit hơn. Cần chọn các tham số phối hợp bằng validation.

### 11.5. Bagging và boosting khác nhau

| Tiêu chí | Bagging | Boosting |
| --- | --- | --- |
| Cách huấn luyện | Nhiều mô hình độc lập trên bootstrap samples | Mô hình tuần tự phụ thuộc mô hình trước |
| Mục tiêu thường gặp | Giảm variance | Giảm bias và cải thiện loss; cần kiểm soát variance |
| Kết hợp | Trung bình hoặc bỏ phiếu | Cộng mô hình với trọng số/shrinkage |
| Song song | Dễ song song hóa giữa learner | Phụ thuộc tuần tự nên khó song song hóa toàn bộ |
| Nhạy nhiễu | Trung bình hóa có thể làm ổn định | Có thể nhạy với nhãn sai/outlier tùy loss |
| Ví dụ | Bagging, Random Forest | AdaBoost, Gradient Boosting |

## 12. Voting và stacking: kết hợp các thuật toán khác nhau

### 12.1. Voting

Voting kết hợp dự đoán của nhiều mô hình, thường là các thuật toán khác nhau.

**Hard voting:** mỗi mô hình bỏ một phiếu cho lớp dự đoán; lớp nhiều phiếu nhất thắng.

**Soft voting:** lấy trung bình xác suất lớp của các mô hình rồi chọn lớp có xác suất trung bình lớn nhất:

\[
\hat P(Y=k\mid x)
=\frac1M\sum_{m=1}^{M}
\hat P_m(Y=k\mid x).
\]

Soft voting có thể hữu ích khi xác suất của các mô hình có chất lượng và calibration tương đối phù hợp. Nếu một mô hình quá tự tin nhưng calibration kém, nó có thể làm lệch trung bình.

Các mô hình cần cùng tập lớp và cùng thứ tự lớp khi kết hợp xác suất. Có thể cân nhắc trọng số cho từng mô hình, nhưng trọng số phải được chọn bằng validation, không dựa trên test cuối.

### 12.2. Stacking

Stacking (stacked generalization) học một mô hình tầng hai, gọi là meta-learner, để kết hợp dự đoán của các mô hình tầng một.

Quy trình đúng cần tránh leakage:

1. Chia train thành các fold.
2. Với mỗi base learner, tạo dự đoán out-of-fold: mỗi hàng được dự đoán bởi mô hình chưa được huấn luyện trên hàng đó.
3. Ghép các dự đoán OOF thành đặc trưng đầu vào cho meta-learner.
4. Huấn luyện meta-learner trên các đặc trưng OOF và nhãn train.
5. Fit lại base learners trên toàn bộ train.
6. Khi dự đoán dữ liệu mới, lấy dự đoán từ base learners đã fit toàn bộ train rồi đưa vào meta-learner.

Nếu tạo dự đoán tầng một trên chính dữ liệu mà base learner đã fit, meta-learner sẽ nhìn thấy kết quả quá lạc quan và dễ overfit.

### 12.3. Khi nào voting hoặc stacking hữu ích?

Các thuật toán khác nhau có thể học các cấu trúc khác nhau: mô hình tuyến tính có thể ổn định trong vùng quan hệ gần tuyến tính; mô hình cây có thể học tương tác và ngưỡng; SVM có thể tạo ranh giới margin khác với logistic regression; meta-learner có thể học khi nào nên tin mỗi mô hình hơn, nếu có đủ dữ liệu và quy trình OOF đúng.

Stacking thêm một tầng độ phức tạp; với dataset nhỏ, meta-learner có thể không đủ dữ liệu để học cách phối hợp ổn định. Khi đó, voting đơn giản có thể là lựa chọn dễ kiểm soát hơn.

## 13. So sánh các chiến lược ensemble

| Chiến lược | Thành viên | Cách kết hợp | Mục tiêu thường gặp | Rủi ro chính |
| --- | --- | --- | --- | --- |
| Bagging | Cùng họ mô hình | Trung bình/bỏ phiếu | Giảm variance | Các mô hình quá tương quan |
| Random forest | Cây với bootstrap và feature randomness | Trung bình/bỏ phiếu | Giảm variance và tương quan cây | Chi phí bộ nhớ, khó giải thích |
| AdaBoost | Learner tuần tự, trọng số mẫu thay đổi | Tổng có trọng số | Tập trung vào lỗi khó | Nhạy với nhãn nhiễu |
| Gradient boosting | Learner tuần tự theo gradient loss | Mô hình cộng | Giảm bias, tối ưu loss | Overfit nếu quá phức tạp |
| Voting | Các estimator khác nhau | Bỏ phiếu hoặc trung bình xác suất | Tận dụng điểm mạnh bổ sung | Calibration/scale xác suất không tương thích |
| Stacking | Các base learner và meta-learner | Học cách kết hợp | Tận dụng mẫu lỗi bổ sung | Leakage và overfit tầng hai |

Không có chiến lược nào tự động tốt hơn. Cần chọn theo chất lượng từng learner, tương quan lỗi, kích thước dữ liệu, chi phí và mục tiêu.

## 14. Chẩn đoán bias và variance trong thực nghiệm

### 14.1. So sánh train và validation

| Kết quả quan sát | Diễn giải có thể | Hướng thử nghiệm |
| --- | --- | --- |
| Train error cao, validation error cao | Bias cao hoặc feature thiếu | Tăng khả năng biểu diễn, thêm feature phù hợp |
| Train error thấp, validation error cao | Variance/overfit hoặc leakage/split mismatch | Regularize, thêm dữ liệu, đơn giản hóa |
| Cả hai error thấp và gần nhau | Khả năng khái quát hóa tốt trong split hiện tại | Kiểm tra thêm theo nhóm/thời gian |
| Validation dao động mạnh giữa fold | Mẫu ít, lớp hiếm hoặc model không ổn định | CV phù hợp, thêm dữ liệu, giảm độ phức tạp |
| Ensemble tốt hơn model đơn ổn định qua nhiều split | Kết hợp có thể giảm lỗi bổ sung | Xác nhận test và chi phí triển khai |

Chênh lệch train-validation không chỉ do variance. Leakage, phân phối train/test khác nhau, cách chia sai hoặc lỗi đo metric cũng có thể tạo khoảng cách.

### 14.2. Dùng nhiều lần chia hoặc cross-validation

Để đánh giá độ ổn định, có thể dùng K-fold cross-validation khi quan sát độc lập; Stratified K-fold cho phân loại khi cần giữ tỷ lệ lớp; Group K-fold khi có nhóm; Time series split khi dự đoán tương lai; hoặc Repeated CV/nhiều seed để xem độ dao động nếu dữ liệu cho phép.

Báo cáo trung bình và độ phân tán metric, không chỉ giá trị tốt nhất.

### 14.3. So sánh lỗi của từng thành viên

Với từng mô hình, lưu dự đoán trên cùng validation rows. Sau đó xem mô hình nào sai ở những quan sát nào, tương quan residual trong hồi quy, tỷ lệ disagreement trong phân loại, ensemble sửa được bao nhiêu lỗi và tạo thêm bao nhiêu lỗi, và lợi ích có tập trung ở một nhóm cụ thể không.

Nếu hai mô hình cùng sai trên một tập quan sát, kết hợp chúng có thể không đem lại nhiều giá trị.

## 15. Ví dụ Python: bagging và random forest cho hồi quy

Ví dụ dùng dữ liệu tổng hợp để so sánh một cây quyết định với random forest. Random forest là một dạng ensemble cây dựa trên bagging và chọn feature ngẫu nhiên.

~~~python
from sklearn.datasets import make_regression
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeRegressor

X, y = make_regression(
    n_samples=800,
    n_features=12,
    n_informative=8,
    noise=25,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
)

single_tree = DecisionTreeRegressor(
    random_state=42,
)
forest = RandomForestRegressor(
    n_estimators=300,
    max_features=0.7,
    min_samples_leaf=2,
    oob_score=True,
    random_state=42,
    n_jobs=-1,
)

single_tree.fit(X_train, y_train)
forest.fit(X_train, y_train)

for name, model in [
    ("single_tree", single_tree),
    ("random_forest", forest),
]:
    prediction = model.predict(X_test)
    print(name)
    print("MAE:", mean_absolute_error(y_test, prediction))
    print("RMSE:", mean_squared_error(y_test, prediction) ** 0.5)
    print("R2:", r2_score(y_test, prediction))

print("Forest OOB R2:", forest.oob_score_)
~~~

Cây đơn có thể học rất sát train và thay đổi nhiều khi dữ liệu thay đổi. Random forest trung bình nhiều cây được huấn luyện trên bootstrap samples và tập con feature, thường làm dự đoán ổn định hơn. OOB R² là ước lượng nội bộ; vẫn cần test độc lập.

## 16. Ví dụ Python: voting và stacking cho phân loại

Ví dụ dưới đây kết hợp logistic regression và random forest trên cùng tập Iris. Logistic regression có scaling trong pipeline; random forest không cần StandardScaler.

### 16.1. Soft voting

~~~python
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, log_loss
from sklearn.model_selection import train_test_split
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

logistic = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)

forest = RandomForestClassifier(
    n_estimators=300,
    min_samples_leaf=2,
    random_state=42,
)

voting = VotingClassifier(
    estimators=[
        ("logistic", logistic),
        ("forest", forest),
    ],
    voting="soft",
)

voting.fit(X_train, y_train)

prediction = voting.predict(X_test)
probability = voting.predict_proba(X_test)

print("Accuracy:", accuracy_score(y_test, prediction))
print("Macro F1:", f1_score(
    y_test, prediction, average="macro"
))
print("Log loss:", log_loss(
    y_test, probability, labels=voting.classes_
))
~~~

Soft voting lấy trung bình xác suất từ các estimator. Trước khi dùng trong quyết định nhạy với rủi ro, cần kiểm tra calibration của từng mô hình và của ensemble. Cùng một lớp phải có cùng thứ tự trong các vector xác suất; VotingClassifier quản lý thứ tự lớp khi fit chung.

### 16.2. Stacking với dự đoán out-of-fold

~~~python
from sklearn.ensemble import StackingClassifier
from sklearn.model_selection import StratifiedKFold

stacking = StackingClassifier(
    estimators=[
        ("logistic", logistic),
        ("forest", forest),
    ],
    final_estimator=LogisticRegression(max_iter=2000),
    stack_method="predict_proba",
    cv=StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    ),
)

stacking.fit(X_train, y_train)
stack_prediction = stacking.predict(X_test)
stack_probability = stacking.predict_proba(X_test)

print("Stacking accuracy:", accuracy_score(
    y_test, stack_prediction
))
print("Stacking macro F1:", f1_score(
    y_test, stack_prediction, average="macro"
))
print("Stacking log loss:", log_loss(
    y_test, stack_probability, labels=stacking.classes_
))
~~~

StackingClassifier tạo dự đoán out-of-fold cho meta-learner trong quá trình fit. Với dữ liệu nhóm hoặc thời gian, cần cung cấp chiến lược CV phù hợp; splitter ngẫu nhiên không thích hợp cho mọi bài toán. Dataset nhỏ có thể không đủ dữ liệu để meta-learner học ổn định.

## 17. Ví dụ: kiểm tra lỗi có bổ sung không?

Sau khi fit các mô hình trên cùng train, có thể so sánh dự đoán của từng mô hình trên cùng validation/test:

~~~python
import pandas as pd

comparison = pd.DataFrame({
    "true_label": y_test,
    "logistic_pred": voting.named_estimators_["logistic"].predict(X_test),
    "forest_pred": voting.named_estimators_["forest"].predict(X_test),
    "voting_pred": voting.predict(X_test),
})

comparison["logistic_correct"] = (
    comparison["logistic_pred"] == comparison["true_label"]
)
comparison["forest_correct"] = (
    comparison["forest_pred"] == comparison["true_label"]
)
comparison["voting_correct"] = (
    comparison["voting_pred"] == comparison["true_label"]
)

print(comparison.head(10))
print(
    comparison[
        ["logistic_correct", "forest_correct", "voting_correct"]
    ].mean()
)
~~~

Bảng giúp xác định ensemble cải thiện ở quan sát nào. Nếu ensemble sửa lỗi của một mô hình nhưng đồng thời tạo lỗi mới ở mô hình kia, cần xem tổng thể, metric theo lớp và chi phí lỗi. Không kết luận chỉ từ vài hàng đầu.

## 18. Khi nào ensemble không cải thiện?

Kết hợp mô hình có thể không giúp hoặc còn làm kết quả kém đi nếu tất cả mô hình mắc cùng loại lỗi; thành viên quá yếu hoặc học trên dữ liệu có nhãn sai; dự đoán của thành viên quá tương quan; voting trung bình xác suất không calibrated hoặc khác thang đo; stacking học quá sát dự đoán tầng một trên dữ liệu nhỏ; boosting tiếp tục học nhiễu và outlier; tăng số mô hình làm latency/bộ nhớ vượt giới hạn; hoặc phân phối dữ liệu triển khai khác xa dữ liệu train.

Ensemble là một lựa chọn kiến trúc, không phải bước mặc định phải thêm vào mọi pipeline. Nếu một mô hình đơn đã đạt mục tiêu, dễ bảo trì và đáp ứng latency, thêm ensemble có thể không đáng với chi phí.

## 19. Quy trình xây dựng ensemble có kiểm soát

1. **Tạo baseline:** bắt đầu bằng mô hình đơn đơn giản, có metric và split rõ ràng.
2. **Chẩn đoán:** xem train/validation error, learning curve và lỗi theo nhóm.
3. **Chọn base learners:** ưu tiên mô hình có chất lượng và kiểu lỗi bổ sung.
4. **Tạo diversity có lý do:** bootstrap, feature subsets, thuật toán hoặc biểu diễn khác nhau.
5. **Chọn cách kết hợp:** bagging cho variance, boosting cho cải thiện tuần tự, voting/stacking cho mô hình bổ sung.
6. **Tránh leakage:** preprocessing trong pipeline; stacking dùng OOF predictions; chọn hyperparameter trên validation.
7. **Đánh giá công bằng:** cùng split, cùng metric, cùng nhãn và cùng điều kiện phần cứng.
8. **Kiểm tra chi phí:** latency, throughput, memory, thời gian cập nhật và khả năng giải thích.
9. **Đánh giá cuối:** đóng băng pipeline rồi dùng test độc lập.
10. **Theo dõi sau triển khai:** drift, chất lượng theo nhóm, calibration và tỷ lệ lỗi.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ ensemble luôn tốt hơn model đơn | Thêm độ phức tạp nhưng không tăng chất lượng | So sánh trên validation/test và tính chi phí |
| Chỉ tăng số mô hình mà không tạo diversity | Các lỗi tương quan cao, variance giảm ít | Thay đổi bootstrap, feature, thuật toán hoặc biểu diễn |
| Kết hợp các learner quá yếu | Ensemble vẫn thiếu tín hiệu dự đoán | Kiểm tra chất lượng từng base learner |
| Dùng bagging cho mô hình vốn ổn định mà kỳ vọng cải thiện lớn | Lợi ích variance nhỏ | Đo variance thực nghiệm và thử chiến lược khác |
| Boosting quá nhiều bước hoặc learner quá sâu | Overfit, nhạy nhiễu | Điều chỉnh learning rate, depth, subsample và early stopping |
| Soft voting với xác suất không tương thích | Một mô hình quá tự tin chi phối | Kiểm tra/calibrate xác suất và chọn trọng số bằng validation |
| Stacking dùng dự đoán train trực tiếp | Leakage, meta-learner quá lạc quan | Tạo out-of-fold predictions |
| Dùng test để chọn trọng số ensemble | Test mất tính độc lập | Chọn trên validation/CV |
| Dùng OOB như test cuối | Đánh giá không mô phỏng đầy đủ triển khai | Giữ test độc lập, chia theo nhóm/thời gian nếu cần |
| Bỏ qua latency và bộ nhớ | Ensemble không đáp ứng môi trường chạy | Đo chi phí trên phần cứng và batch đại diện |
| Dùng random bootstrap cho dữ liệu thời gian | Phá cấu trúc phụ thuộc | Dùng chiến lược resampling phù hợp hoặc mô hình khác |

## 21. Bài tập tự kiểm tra

### Bài 1. Phân biệt bias và variance

Một mô hình có lỗi train cao và lỗi validation cũng cao, hai lỗi gần nhau.

**Câu hỏi:** Đây có thể là dấu hiệu của vấn đề nào?

**Tự đối chiếu:** Có thể là bias cao/underfitting hoặc feature chưa đủ thông tin. Cần kiểm tra dạng mô hình, residual và feature trước khi tăng độ phức tạp.

### Bài 2. Nhận diện variance cao

Một cây không giới hạn độ sâu đạt lỗi train gần 0 nhưng lỗi validation cao.

**Câu hỏi:** Hiện tượng này thường gắn với thành phần nào?

**Tự đối chiếu:** Variance cao/overfitting. Cây học rất sát mẫu train và nhạy với thay đổi dữ liệu.

### Bài 3. Tính bias và lỗi kỳ vọng

Mục tiêu trung bình thật là 50, dự đoán trung bình của quy trình học là 56, variance bằng 9 và noise variance bằng 4.

**Câu hỏi:** Bias, bias² và tổng squared error kỳ vọng là bao nhiêu?

**Tự đối chiếu:**

\[
Bias=56-50=6,\qquad Bias^2=36.
\]

\[
E(error^2)=36+9+4=49.
\]

### Bài 4. Trung bình hóa độc lập

Mỗi mô hình có variance 64 và các dự đoán độc lập. Ensemble lấy trung bình 4 mô hình.

**Câu hỏi:** Variance của trung bình là bao nhiêu?

**Tự đối chiếu:** Với các mô hình độc lập, variance trung bình bằng $64/4=16$.

### Bài 5. Tác động của tương quan

Có 5 mô hình, mỗi mô hình variance 100 và tương quan cặp $\rho=0{,}6$.

**Câu hỏi:** Variance của trung bình theo công thức equicorrelation là bao nhiêu?

**Tự đối chiếu:**

\[
100\left[0{,}6+\frac{1-0{,}6}{5}\right]
=100(0{,}68)=68.
\]

Dù có 5 mô hình, tương quan cao khiến mức giảm variance không lớn.

### Bài 6. Bagging hay boosting?

Một cây quyết định sâu có variance cao và kết quả thay đổi nhiều theo split.

**Câu hỏi:** Chiến lược nào đáng thử trước để ổn định dự đoán?

**Tự đối chiếu:** Bagging hoặc random forest vì trung bình nhiều cây trên các mẫu bootstrap/feature subsets thường giảm variance.

### Bài 7. Boosting hoạt động thế nào?

Mô hình boosting mới được fit sau khi xem lỗi hoặc gradient của mô hình trước.

**Câu hỏi:** Vì sao gọi là học tuần tự?

**Tự đối chiếu:** Bước sau phụ thuộc dự đoán hiện tại và tập trung cải thiện loss còn lại. Các learner không được huấn luyện hoàn toàn độc lập như bagging.

### Bài 8. Soft voting

Hai mô hình dự đoán xác suất lớp A lần lượt 0,8 và 0,4. Soft voting đồng trọng số.

**Câu hỏi:** Xác suất trung bình cho lớp A là bao nhiêu?

**Tự đối chiếu:** $(0,8+0,4)/2=0,6$. Cần nhớ đây là trung bình xác suất dự đoán; chất lượng calibration vẫn cần được kiểm tra.

### Bài 9. Stacking và leakage

Nhóm dùng dự đoán trên chính train của base learner để huấn luyện meta-learner.

**Câu hỏi:** Rủi ro chính là gì?

**Tự đối chiếu:** Dự đoán tầng một quá lạc quan vì base learner đã thấy nhãn train. Meta-learner học trên tín hiệu không đại diện dữ liệu mới. Dùng out-of-fold predictions.

### Bài 10. Diversity

Hai mô hình đạt accuracy tương đương, nhưng thường mắc lỗi trên cùng một quan sát.

**Câu hỏi:** Kết hợp chúng có chắc cải thiện không?

**Tự đối chiếu:** Không. Lỗi tương quan cao khiến ensemble ít có khả năng bù trừ. Cần xem mô hình có thông tin bổ sung hay không.

### Bài 11. Ensemble và chi phí triển khai

Một random forest 1.000 cây tăng macro F1 rất ít so với 200 cây nhưng latency và memory tăng mạnh.

**Câu hỏi:** Có nên giữ 1.000 cây?

**Tự đối chiếu:** Không mặc định. Chọn số cây theo trade-off chất lượng, latency, memory và độ ổn định; nếu 200 cây đáp ứng yêu cầu thì cấu hình nhỏ hơn có thể phù hợp hơn.

## 22. Checklist trước khi triển khai mô hình tổ hợp

- [ ] Xác định lỗi hiện tại chủ yếu đến từ bias, variance, noise hay vấn đề dữ liệu.
- [ ] Có baseline đơn và metric đánh giá rõ ràng.
- [ ] Mỗi base learner có hiệu năng hữu ích và kiểu lỗi được kiểm tra.
- [ ] Đo tương quan lỗi/disagreement, không chỉ đếm số mô hình.
- [ ] Chọn bagging, boosting, voting hoặc stacking theo mục tiêu.
- [ ] Điều chỉnh số learner, độ sâu, learning rate, sampling và trọng số trên validation.
- [ ] Dùng OOB đúng phạm vi; vẫn giữ test cuối độc lập.
- [ ] Stacking dùng out-of-fold predictions cho meta-learner.
- [ ] Imputer, scaler, encoder và feature selection fit trong từng fold train.
- [ ] Chia theo thời gian/nhóm nếu dữ liệu có cấu trúc phụ thuộc.
- [ ] Đánh giá metric tổng thể và theo lớp/nhóm/giai đoạn.
- [ ] Kiểm tra calibration nếu ensemble trả xác suất để ra quyết định.
- [ ] Đo latency, throughput, memory và chi phí cập nhật.
- [ ] So sánh lợi ích ensemble với độ phức tạp vận hành.
- [ ] Lưu cấu hình, seed, phiên bản dữ liệu, base learners và quy tắc kết hợp.

## Ghi nhớ

Bias mô tả sai lệch có tính hệ thống của dự đoán trung bình; variance mô tả mức dự đoán thay đổi khi tập huấn luyện thay đổi; irreducible noise là phần biến động không thể loại bỏ chỉ bằng cách đổi mô hình. Với squared error trong bối cảnh phù hợp, kỳ vọng lỗi gồm bias², variance và noise.

Ensemble có thể giảm variance bằng cách trung bình các mô hình có lỗi ít tương quan. Bagging và random forest tạo nhiều learner song song; boosting học tuần tự để cải thiện loss; voting lấy phiếu hoặc trung bình xác suất; stacking học một mô hình tầng hai từ dự đoán out-of-fold. Kết hợp nhiều mô hình chỉ hữu ích khi từng thành viên có tín hiệu và đóng góp thông tin bổ sung. Hãy kiểm tra chất lượng, diversity, leakage, calibration và chi phí triển khai trên cùng giao thức đánh giá trước khi chọn ensemble.

