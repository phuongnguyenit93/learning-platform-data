# Nguyên lý histogram boosting và các thư viện XGBoost, LightGBM, CatBoost

## Mục tiêu học tập

Gradient boosting xây dựng mô hình tổ hợp bằng cách lần lượt thêm các cây nhỏ để sửa những sai lệch mà mô hình hiện tại còn mắc phải. Khi dữ liệu lớn, việc liên tục xét rất nhiều ngưỡng trên giá trị số có thể tốn thời gian và bộ nhớ. **Histogram-based gradient boosting** giảm phần lớn chi phí tìm ngưỡng bằng cách lượng tử hóa đặc trưng thành các khoảng rời rạc (bins), rồi cộng gộp thông tin gradient trong từng bin để tìm phép chia.

Sau bài học, bạn có thể:

1. Giải thích cách gradient boosting cộng dồn cây và dùng gradient/Hessian để cải thiện hàm mất mát.
2. Mô tả quy trình lượng tử hóa đặc trưng số và xây dựng histogram tại mỗi nút.
3. Hiểu cách tổng gradient, Hessian và prefix sum được dùng để tính gain của một ngưỡng.
4. Giải thích lợi ích của histogram subtraction và các đánh đổi khi chọn số lượng bins.
5. Phân biệt định hướng thiết kế của XGBoost, LightGBM và CatBoost.
6. Nhận biết các lựa chọn quan trọng như độ sâu, số lá, learning rate, regularization, sampling và early stopping.
7. Chọn cách xử lý biến phân loại và giá trị thiếu phù hợp với từng thư viện.
8. Xây dựng thí nghiệm so sánh công bằng và đánh giá mô hình trên dữ liệu chưa thấy.

Bài thuộc chương **Mô hình tổ hợp** trong module **AI_MACHINE_LEARNING**. Mục tiêu của chương là hiểu cách kết hợp nhiều mô hình học máy để cải thiện dự đoán. Histogram boosting là một hướng triển khai gradient boosting hiệu quả cho dữ liệu dạng bảng; XGBoost, LightGBM và CatBoost là ba thư viện phổ biến nhưng có những lựa chọn thuật toán và cách xử lý dữ liệu khác nhau.

## 1. Gradient boosting: xây mô hình theo từng bước

Giả sử ta cần dự đoán biến mục tiêu y từ vector đặc trưng x. Gradient boosting xây dựng mô hình cộng dồn:

\[
\boxed{
F_M(x)=F_0(x)+\sum_{m=1}^{M}\eta f_m(x)
}
\]

Trong đó:

- F_0 là dự đoán khởi tạo, ví dụ trung bình target trong hồi quy squared error.
- f_m là cây mới được thêm ở vòng m.
- η là learning rate (shrinkage), thường nhỏ hơn 1 để mỗi cây chỉ đóng góp một phần cập nhật.
- M là số vòng boosting, thường tương ứng số cây được thêm.

Ở mỗi vòng, thuật toán tìm một cây mới để giảm hàm mất mát tổng thể. Cây sau không độc lập với cây trước: nó được huấn luyện dựa trên sai lệch còn lại của mô hình hiện tại.

### 1.1. Gradient và Hessian

Gọi L(y_i, F(x_i)) là loss của mẫu i tại dự đoán hiện tại. Gradient bậc nhất:

\[
g_i=\frac{\partial L(y_i,F(x_i))}{\partial F(x_i)}
\]

cho biết loss thay đổi theo hướng nào khi thay đổi dự đoán. Hessian bậc hai:

\[
h_i=\frac{\partial^2 L(y_i,F(x_i))}{\partial F(x_i)^2}
\]

cho biết độ cong cục bộ của loss.

Một số thuật toán dùng cả gradient và Hessian để xấp xỉ loss quanh dự đoán hiện tại bằng khai triển Taylor bậc hai. Thông tin này giúp tính giá trị lá và gain của phép chia mà không cần thử trực tiếp mọi giá trị dự đoán có thể.

Với squared error có dạng L = 1/2 (y − F)^2:

\[
g_i=F(x_i)-y_i,\qquad h_i=1.
\]

Gradient khi đó là dự đoán trừ giá trị thật. Nếu dự đoán thấp hơn thực tế, gradient âm và cập nhật ở lá có xu hướng tăng dự đoán.

### 1.2. Vì sao dùng cây?

Cây quyết định có thể mô tả quan hệ phi tuyến và tương tác giữa các biến mà không cần người thiết kế trước mọi phép biến đổi. Mỗi cây tạo các vùng trong không gian đặc trưng; các mẫu trong cùng một lá nhận một giá trị cập nhật chung.

Một cây đơn thường có phương sai cao hoặc khó biểu diễn quan hệ phức tạp nếu bị giới hạn độ sâu. Boosting cộng nhiều cây nhỏ, mỗi cây điều chỉnh một phần sai số của mô hình hiện tại. Nếu số cây quá lớn hoặc cây quá phức tạp, mô hình vẫn có thể overfit; learning rate, độ sâu, regularization và early stopping giúp kiểm soát điều đó.

## 2. Vì sao cần histogram?

Với một đặc trưng số có hàng nghìn giá trị phân biệt, cây có thể phải xét nhiều ranh giới giữa các giá trị đã sắp xếp. Khi số hàng và số đặc trưng lớn, việc quét các giá trị chính xác ở mỗi nút tốn tài nguyên.

Histogram-based boosting thay thế việc xét mọi ngưỡng thực bằng một tập ngưỡng ứng viên nhỏ hơn:

1. Xác định ranh giới bins cho mỗi đặc trưng số trên dữ liệu huấn luyện.
2. Ánh xạ mỗi giá trị vào một bin.
3. Trong mỗi nút, cộng gradient và Hessian của các mẫu thuộc từng bin.
4. Duyệt các ranh giới giữa bins bằng tổng tích lũy để tính gain.
5. Chọn phép chia tốt nhất rồi tiếp tục phát triển cây.

Thay vì lưu và quét mọi giá trị liên tục ở mọi nút, thuật toán làm việc trên các thống kê đã được gộp theo bin.

### 2.1. Lượng tử hóa (quantization) và binning

Giả sử đặc trưng income có các giá trị:

\[
5,\ 7,\ 8,\ 12,\ 14,\ 18,\ 21,\ 30
\]

Ta có thể chia trục giá trị thành một số bins, ví dụ:

| Bin | Khoảng giá trị minh họa | Giá trị được ánh xạ |
| --- | --- | --- |
| B1 | income <= 8 | 5, 7, 8 |
| B2 | 8 < income <= 14 | 12, 14 |
| B3 | 14 < income <= 21 | 18, 21 |
| B4 | income > 21 | 30 |

Đây chỉ là ví dụ minh họa; ranh giới thực tế có thể được chọn bằng quantile sketch hoặc phương pháp xây dựng bins riêng của thư viện. Mục tiêu là giữ đủ thông tin để tìm phép chia tốt trong khi giảm số ngưỡng cần xét.

Sau binning, giá trị của một mẫu được biểu diễn bằng chỉ số bin. Một split có thể được diễn đạt là:

\[
\text{income thuộc B1 hoặc B2}
\quad\text{so với}\quad
\text{income thuộc B3 hoặc B4}.
\]

Khi dự đoán dữ liệu mới, cùng ranh giới bins đã học từ dữ liệu fit được dùng để ánh xạ giá trị vào bin tương ứng.

### 2.2. Số lượng bins và độ chính xác

Số bins tối đa là một siêu tham số quan trọng, thường có tên như max_bin hoặc tên tương đương tùy thư viện.

- **Ít bins:** histogram nhỏ hơn, ít ngưỡng cần xét, tiết kiệm bộ nhớ và có thể nhanh hơn. Đổi lại, các giá trị khác nhau bị gộp nhiều hơn nên mô hình có thể bỏ lỡ ranh giới hữu ích.
- **Nhiều bins:** biểu diễn chi tiết hơn và có thêm ngưỡng ứng viên. Đổi lại, chi phí bộ nhớ/tính toán tăng và có thể tạo điều kiện cho cây học các khác biệt nhỏ, nhiễu.

Không có một số bins tối ưu cho mọi dữ liệu. Cần đánh giá cùng độ sâu, số lá, learning rate và kích thước dữ liệu bằng validation.

### 2.3. Histogram của gradient và Hessian

Ở một nút, với từng đặc trưng và từng bin, thuật toán lưu:

\[
G_b=\sum_{i\in b}g_i,\qquad
H_b=\sum_{i\in b}h_i.
\]

G_b là tổng gradient, H_b là tổng Hessian của các mẫu trong bin b. Khi xét ranh giới sau bin k, tổng ở nhánh trái:

\[
G_L=\sum_{b\le k}G_b,\qquad
H_L=\sum_{b\le k}H_b.
\]

Tổng ở nhánh phải được lấy bằng tổng của nút trừ tổng bên trái:

\[
G_R=G-G_L,\qquad H_R=H-H_L.
\]

Vì tổng được tích lũy từ trái sang phải, mỗi ranh giới bin có thể được đánh giá nhanh mà không phải duyệt lại từng mẫu cho mỗi ứng viên.

## 3. Tính gain của một phép chia

Trong dạng xấp xỉ bậc hai thường dùng cho cây boosting, giá trị lá tối ưu có dạng:

\[
\boxed{w^*=-\frac{G}{H+\lambda}}
\]

trong trường hợp chỉ có regularization L2. G là tổng gradient, H là tổng Hessian trong lá và λ là hệ số regularization L2.

Gain của một phép chia nhị phân, trong phiên bản rút gọn không có regularization L1, có thể viết:

\[
\boxed{
\operatorname{Gain}
=\frac12\left[
\frac{G_L^2}{H_L+\lambda}
+\frac{G_R^2}{H_R+\lambda}
-\frac{G^2}{H+\lambda}
\right]-\gamma.
}
\]

Trong đó:

- G_L, H_L là tổng gradient/Hessian của nhánh trái.
- G_R, H_R là tổng gradient/Hessian của nhánh phải.
- G = G_L + G_R và H = H_L + H_R.
- λ phạt giá trị lá quá lớn.
- γ là mức gain tối thiểu/chi phí độ phức tạp cho việc tạo thêm phép chia trong cách viết thường dùng của XGBoost.

Đây là công thức khái quát để hiểu nguyên lý; các thư viện có thể có biến thể, thêm L1, trọng số, ràng buộc lá hoặc điều kiện tối thiểu khác. Một phép chia chỉ được chấp nhận khi gain đủ tốt và thỏa các điều kiện cấu trúc.

### 3.1. Ví dụ histogram nhỏ

Xét hồi quy squared error với bốn mẫu đã sắp theo đặc trưng x:

| Mẫu | x | y thật | Dự đoán hiện tại F | Gradient g = F − y | Hessian h |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 1 | 2 | 5 | 3 | 1 |
| B | 2 | 4 | 5 | 1 | 1 |
| C | 3 | 6 | 5 | -1 | 1 |
| D | 4 | 8 | 5 | -3 | 1 |

Giả sử mỗi giá trị x nằm trong một bin riêng và xét phép chia sau bin thứ hai:

- Nhánh trái gồm A, B: G_L = 3 + 1 = 4; H_L = 2.
- Nhánh phải gồm C, D: G_R = -1 − 3 = -4; H_R = 2.
- Nút cha: G = 0; H = 4.

Với λ = 0 và γ = 0 để minh họa phép tính:

\[
\begin{aligned}
\operatorname{Gain}
&=\frac12\left[
\frac{4^2}{2}+\frac{(-4)^2}{2}-\frac{0^2}{4}
\right]\\
&=\frac12(8+8)=\boxed{8}.
\end{aligned}
\]

Nếu λ lớn hơn 0, mẫu số ở các thành phần lá tăng lên và gain thường giảm. Nếu γ lớn hơn 0, thuật toán đòi hỏi phép chia phải cải thiện đủ nhiều mới được chấp nhận.

Ví dụ cho thấy histogram không chỉ đếm số mẫu. Nó tổng hợp gradient và Hessian để ước lượng mức giảm loss sau khi tạo hai lá.

### 3.2. Histogram subtraction

Khi đã có histogram của nút cha và histogram của một nút con, histogram của nút con còn lại có thể tính bằng phép trừ:

\[
\boxed{\operatorname{Hist}(R)=\operatorname{Hist}(Parent)-\operatorname{Hist}(L).}
\]

Với mỗi bin, ta trừ tổng gradient và Hessian tương ứng. Kỹ thuật này gọi là **histogram subtraction**. Thay vì xây dựng lại histogram cho cả hai nút con từ đầu, thuật toán chỉ cần xây một histogram con rồi suy ra histogram còn lại.

Kỹ thuật này có thể giảm đáng kể công việc khi phát triển cây, đặc biệt với dữ liệu lớn. Chi tiết chọn nút con nào để xây trực tiếp phụ thuộc implementation.

## 4. Ưu điểm và giới hạn của histogram boosting

### 4.1. Ưu điểm

- **Giảm số ngưỡng ứng viên:** tìm split trên bins thay vì mọi giá trị liên tục.
- **Tiết kiệm bộ nhớ:** có thể lưu chỉ số bin và các thống kê histogram thay vì cấu trúc sắp xếp đầy đủ ở mọi bước.
- **Tính toán hiệu quả:** cộng dồn gradient/Hessian và histogram subtraction giúp giảm chi phí tìm split.
- **Hợp với dữ liệu dạng bảng:** hỗ trợ quan hệ phi tuyến, tương tác đặc trưng và dữ liệu có nhiều kiểu phân phối.
- **Có thể mở rộng:** các thư viện hiện đại bổ sung song song hóa, xử lý sparse, sampling và tối ưu bộ nhớ.

### 4.2. Giới hạn

- Binning là xấp xỉ: một ngưỡng tốt nằm bên trong bin có thể không được xét.
- Số bins, cách lượng tử hóa và xử lý missing có thể ảnh hưởng kết quả.
- Boosting vẫn có thể overfit nếu cây quá phức tạp, quá nhiều vòng hoặc regularization yếu.
- Mô hình tổ hợp nhiều cây khó diễn giải toàn cục như một cây đơn.
- Với dữ liệu rất nhỏ, lợi ích tốc độ của histogram có thể không đáng kể; một mô hình đơn giản hơn có thể dễ kiểm tra hơn.

Histogram boosting không tự động giải quyết chất lượng dữ liệu, leakage, mất cân bằng lớp hay drift. Những vấn đề đó vẫn cần xử lý trong quy trình học máy.

## 5. XGBoost: regularization và hệ sinh thái linh hoạt

**XGBoost (Extreme Gradient Boosting)** là thư viện gradient boosting dựa trên cây, tập trung vào regularization, tối ưu hóa tính toán và khả năng mở rộng.

### 5.1. Chế độ histogram

Trong XGBoost, có thể chọn:

- **exact** ở những phiên bản/cấu hình hỗ trợ: xét ngưỡng theo giá trị chính xác, chi phí cao hơn trên dữ liệu lớn.
- **approx:** dùng phương pháp xấp xỉ để đề xuất ngưỡng.
- **hist:** xây histogram trên các bins và tìm split từ histogram.

Với dữ liệu bảng lớn, hist thường là điểm bắt đầu hợp lý. XGBoost sử dụng cơ chế quantile sketch/biên phân vị để xây các ngưỡng ứng viên, và có các tối ưu như cache-aware access, sparsity-aware split finding tùy cấu hình.

Không nên coi hist và approx là cùng một thuật toán. Chúng đều giảm chi phí so với xét chính xác theo cách khác nhau; lựa chọn cụ thể phụ thuộc phiên bản, loại dữ liệu và yêu cầu độ chính xác.

### 5.2. Các tham số thường gặp

| Tham số | Ý nghĩa |
| --- | --- |
| n_estimators | Số vòng boosting/cây tối đa |
| learning_rate | Tỷ lệ thu nhỏ đóng góp của mỗi cây |
| max_depth | Giới hạn độ sâu cây |
| min_child_weight | Ngưỡng tổng Hessian tối thiểu để tạo child |
| gamma | Mức gain tối thiểu để chấp nhận split |
| reg_lambda | Regularization L2 cho trọng số lá |
| reg_alpha | Regularization L1 cho trọng số lá |
| subsample | Tỷ lệ mẫu dùng trong mỗi vòng |
| colsample_bytree | Tỷ lệ đặc trưng được lấy mẫu cho mỗi cây |
| max_bin | Số bins tối đa dùng trong phương pháp histogram |

min_child_weight không đơn giản là số hàng tối thiểu trong lá; nó là ngưỡng tổng Hessian. Với squared error, Hessian mỗi mẫu bằng 1 nên có liên hệ gần với số mẫu, nhưng với loss khác, cách diễn giải khác đi.

### 5.3. Biến phân loại và missing values

XGBoost có hỗ trợ categorical feature trực tiếp trong các phiên bản hiện đại khi dùng cấu hình phù hợp, chẳng hạn dữ liệu pandas có dtype category, enable_categorical=True và tree method hỗ trợ như hist. Cách xử lý categorical và các tham số như max_cat_to_onehot có thể thay đổi theo phiên bản. Nếu môi trường chưa hỗ trợ hoặc cần tính tương thích rộng, one-hot encoding trong pipeline là phương án phổ biến.

Với missing numeric values, XGBoost có thể học hướng mặc định (default direction) cho giá trị thiếu khi xét split. Điều này không thay thế việc hiểu cơ chế missing trong dữ liệu; missing có thể mang ý nghĩa nghiệp vụ và cần được theo dõi.

### 5.4. Ví dụ XGBoost cho phân loại nhị phân

Đoạn mã giả định X_train, X_valid là các ma trận số đã được chuẩn bị nhất quán và y_train, y_valid là nhãn 0/1:

```python
from xgboost import XGBClassifier

xgb_model = XGBClassifier(
    n_estimators=700,
    learning_rate=0.05,
    max_depth=6,
    min_child_weight=2,
    subsample=0.8,
    colsample_bytree=0.8,
    reg_lambda=1.0,
    tree_method="hist",
    eval_metric="logloss",
    random_state=42,
)

xgb_model.fit(
    X_train,
    y_train,
    eval_set=[(X_valid, y_valid)],
    verbose=False,
)

valid_probability = xgb_model.predict_proba(X_valid)[:, 1]
```

Ví dụ chưa bật early stopping để giữ API đơn giản giữa các phiên bản. Khi dùng early stopping, kiểm tra API của phiên bản XGBoost đang cài; một số phiên bản nhận tham số ở constructor, phiên bản khác có khác biệt trong cách truyền vào fit. Validation set phải được tách riêng khỏi test.

## 6. LightGBM: histogram và tăng trưởng leaf-wise

**LightGBM** được thiết kế để huấn luyện gradient boosting hiệu quả trên dữ liệu lớn. Thư viện sử dụng histogram-based split finding và có chiến lược tăng trưởng cây đặc trưng.

### 6.1. Leaf-wise growth

Một khác biệt quan trọng là LightGBM thường phát triển cây theo kiểu **leaf-wise (best-first)**: ở mỗi bước, nó chọn lá hiện có có mức gain tốt nhất để tiếp tục chia.

So với kiểu level-wise phát triển đồng đều theo từng tầng:

- Leaf-wise có thể giảm loss nhanh hơn với cùng số lá vì luôn ưu tiên lá có gain lớn nhất.
- Cây có thể trở nên sâu và mất cân bằng: một nhánh dài, nhánh khác ngắn.
- Trên dữ liệu nhỏ hoặc nhiễu, leaf-wise dễ overfit nếu không giới hạn số lá/độ sâu và số mẫu trong lá.

Vì vậy, các tham số như num_leaves, max_depth, min_data_in_leaf và regularization rất quan trọng.

### 6.2. Các kỹ thuật và tham số thường gặp

| Tham số | Ý nghĩa |
| --- | --- |
| num_leaves | Số lá tối đa của một cây; kiểm soát độ phức tạp quan trọng |
| max_depth | Giới hạn độ sâu; -1 thường biểu thị không giới hạn trong API |
| min_child_samples / min_data_in_leaf | Số mẫu tối thiểu trong lá |
| max_bin | Số bins tối đa cho đặc trưng số |
| learning_rate | Tốc độ cập nhật qua mỗi cây |
| n_estimators | Số cây/vòng boosting tối đa |
| feature_fraction | Tỷ lệ đặc trưng lấy mẫu cho mỗi cây |
| bagging_fraction | Tỷ lệ mẫu dùng trong bagging khi được bật cùng tần suất phù hợp |
| lambda_l1, lambda_l2 | Regularization L1 và L2 |
| min_gain_to_split | Gain tối thiểu để thực hiện split |

num_leaves có quan hệ với max_depth: cây nhị phân có độ sâu tối đa d không thể có quá 2^d lá. Trong thực hành, nên chọn số lá phù hợp độ sâu và kích thước mẫu thay vì tăng num_leaves tùy ý.

LightGBM còn có các tối ưu cho dữ liệu nhiều chiều/thưa và kỹ thuật như Exclusive Feature Bundling (EFB) để gộp các đặc trưng thưa ít khi cùng khác 0 trong điều kiện phù hợp. Những kỹ thuật này giúp giảm chi phí, nhưng không có nghĩa mọi bộ dữ liệu đều được tăng tốc như nhau.

### 6.3. Biến phân loại và missing values

LightGBM hỗ trợ categorical features trực tiếp nếu được khai báo phù hợp. Với DataFrame pandas, cột category có thể được nhận diện theo cấu hình mặc định của API sklearn; cũng có thể truyền thông tin categorical feature rõ ràng. Thư viện có cách tìm phân hoạch danh mục riêng, không đơn giản coi mã danh mục là một đại lượng liên tục.

Hãy bảo đảm các mức category nhất quán giữa train và validation/test; danh mục mới cần được ánh xạ hoặc xử lý theo quy tắc đã định. LightGBM cũng hỗ trợ missing values với hướng xử lý mặc định riêng trong quá trình split. Cần kiểm tra phiên bản và cấu hình khi muốn kiểm soát missing tường minh.

### 6.4. Ví dụ LightGBM với early stopping

Đoạn mã minh họa cho phân loại nhị phân:

```python
from lightgbm import LGBMClassifier, early_stopping, log_evaluation

lgbm_model = LGBMClassifier(
    n_estimators=1000,
    learning_rate=0.04,
    num_leaves=31,
    max_depth=-1,
    min_child_samples=30,
    subsample=0.8,
    subsample_freq=1,
    colsample_bytree=0.8,
    reg_lambda=1.0,
    random_state=42,
)

lgbm_model.fit(
    X_train,
    y_train,
    eval_set=[(X_valid, y_valid)],
    eval_metric="binary_logloss",
    callbacks=[
        early_stopping(stopping_rounds=50, verbose=False),
        log_evaluation(period=0),
    ],
)

valid_probability = lgbm_model.predict_proba(X_valid)[:, 1]
```

Trong ví dụ, subsample_freq=1 bật bagging theo chu kỳ mỗi vòng. Nếu subsample_freq=0, cấu hình subsample có thể không kích hoạt bagging như mong muốn; hãy xác minh API và thiết lập lấy mẫu của phiên bản đang dùng.

## 7. CatBoost: categorical features và ordered boosting

**CatBoost** là thư viện gradient boosting được thiết kế đặc biệt để xử lý biến phân loại và giảm một số dạng target leakage/prediction shift trong boosting.

CatBoost cũng lượng tử hóa (quantize) đặc trưng số thành các ranh giới rời rạc. Tuy nhiên, không nên mô tả CatBoost như chỉ là một bản sao của cơ chế histogram XGBoost/LightGBM: điểm khác biệt nổi bật của CatBoost nằm ở cách xử lý categorical, ordered target statistics, ordered boosting và cấu trúc cây.

### 7.1. Ordered target statistics

Một cách mã hóa danh mục thường gặp là thay mỗi category bằng thống kê target, chẳng hạn tỷ lệ lớp dương của danh mục đó. Nếu tính trực tiếp tỷ lệ này trên toàn bộ dữ liệu train, nhãn của chính mẫu đang được mã hóa có thể góp phần vào giá trị đặc trưng của nó, tạo nguy cơ target leakage và overfitting.

CatBoost sử dụng các permutation và **ordered target statistics** để tính thống kê danh mục theo cách chỉ dùng thông tin từ những mẫu đứng trước trong thứ tự permutation cho mẫu đang xét (kèm prior/smoothing). Điều này giảm việc một mẫu tự sử dụng nhãn của chính nó trong encoding.

Ví dụ ý tưởng:

- Với category App, không tính target mean của mọi bản ghi App rồi gán ngược lại cho từng dòng.
- Thay vào đó, tạo thứ tự mẫu; khi tính đặc trưng cho một dòng, chỉ dùng các quan sát trước nó trong permutation và một prior để ổn định khi số quan sát ít.
- Quá trình này được thực hiện qua nhiều permutation theo thuật toán.

Đây là cách xử lý nội bộ của CatBoost; người dùng thường chỉ cần khai báo cột categorical thay vì tự target-encode thủ công.

### 7.2. Ordered boosting

Gradient boosting truyền thống có thể gặp prediction shift khi gradient của một mẫu được tính từ mô hình đã được huấn luyện trên chính mẫu đó. CatBoost đề xuất **ordered boosting**, sử dụng permutation và mô hình chỉ học từ một prefix của dữ liệu để tạo dự đoán/gradient cho phần tiếp theo.

Ý tưởng này giảm một dạng lệch do target leakage nội bộ trong boosting, đặc biệt hữu ích với categorical features. Nó không loại bỏ mọi nguy cơ leakage của toàn bộ pipeline: chia dữ liệu sai, dùng thông tin tương lai hoặc preprocessing trước split vẫn có thể làm kết quả đánh giá sai.

CatBoost có các chế độ boosting như Plain và Ordered. Chế độ được dùng phụ thuộc cấu hình, loại tác vụ, thiết bị và quy mô dữ liệu; không nên mặc định mọi lần huấn luyện CatBoost đều chạy Ordered boosting. Khi cần tái lập hoặc so sánh, hãy ghi rõ tham số boosting_type và phiên bản thư viện.

### 7.3. Symmetric trees

CatBoost thường dùng **symmetric/oblivious trees** theo mặc định: ở mỗi độ sâu, cùng một điều kiện split được áp dụng cho tất cả các nút ở tầng đó. Cấu trúc này tạo cây cân đối theo độ sâu và có thể giúp dự đoán nhanh, dễ tối ưu.

Một số cấu hình CatBoost cho phép các growth policy khác. Vì vậy, khi so sánh tốc độ, độ chính xác hoặc cấu trúc cây, cần ghi rõ grow_policy và các tham số liên quan.

### 7.4. Các tham số thường gặp

| Tham số | Ý nghĩa |
| --- | --- |
| iterations | Số vòng boosting tối đa |
| learning_rate | Tốc độ cập nhật |
| depth | Độ sâu cây |
| l2_leaf_reg | Regularization L2 cho lá |
| loss_function | Hàm mất mát tối ưu |
| eval_metric | Metric theo dõi trên validation |
| random_seed | Seed để hỗ trợ tái lập |
| cat_features | Các cột categorical được khai báo khi fit |
| nan_mode | Cách xử lý missing ở đặc trưng số: Min, Max hoặc Forbidden |

CatBoost thường có thể nhận trực tiếp cột categorical trong DataFrame. Không nên one-hot mọi cột categorical trước khi đưa vào CatBoost nếu mục tiêu là sử dụng cơ chế categorical nội bộ; điều đó có thể làm mất lợi thế của ordered statistics và tăng số chiều không cần thiết. Với đặc trưng số, nan_mode điều khiển cách xử lý giá trị thiếu; cần chọn chế độ phù hợp và xác minh hành vi trên phiên bản đang dùng.

Với cột categorical có missing, cần xử lý theo quy tắc được hỗ trợ: thường thay missing bằng một token riêng, ổn định và không trùng category hợp lệ. Không truyền giá trị NaN dạng float vào categorical string mà không kiểm tra cách thư viện xử lý.

### 7.5. Ví dụ CatBoost

Đoạn mã giả định X_train và X_valid là DataFrame, cat_cols chứa tên cột categorical, target nhị phân:

```python
from catboost import CatBoostClassifier

catboost_model = CatBoostClassifier(
    iterations=1000,
    depth=6,
    learning_rate=0.04,
    loss_function="Logloss",
    eval_metric="AUC",
    l2_leaf_reg=3.0,
    random_seed=42,
    verbose=False,
)

catboost_model.fit(
    X_train,
    y_train,
    cat_features=cat_cols,
    eval_set=(X_valid, y_valid),
    early_stopping_rounds=50,
    verbose=False,
)

valid_probability = catboost_model.predict_proba(X_valid)[:, 1]
```

Nếu cột categorical có missing, hãy chuẩn hóa chúng trước khi gọi fit bằng một sentinel string được chọn để không trùng với category thật. Cùng quy tắc đó phải được áp dụng cho validation, test và dữ liệu triển khai.

## 8. So sánh XGBoost, LightGBM và CatBoost

Ba thư viện đều hỗ trợ gradient boosting trên cây và có thể xử lý dữ liệu dạng bảng rất tốt. Khác biệt nằm ở thuật toán xây cây, cách tối ưu histogram/quantization, cách xử lý categorical và các lựa chọn mặc định.

| Tiêu chí | XGBoost | LightGBM | CatBoost |
| --- | --- | --- | --- |
| Cơ chế cây | Có exact, approx và hist; hist là lựa chọn phổ biến cho dữ liệu lớn | Histogram-based | Quantization cho số; ordered boosting và categorical processing riêng |
| Growth policy thường gặp | Depth-wise mặc định trong cấu hình phổ biến; có tùy chọn khác | Leaf-wise/best-first | Symmetric trees mặc định |
| Categorical | Có hỗ trợ native trong phiên bản/cấu hình phù hợp; one-hot vẫn phổ biến | Hỗ trợ categorical native | Xử lý categorical nội bộ là điểm mạnh |
| Missing numeric | Học default direction trong split | Có xử lý missing riêng | Có chế độ nan_mode |
| Tham số kiểm soát cây | max_depth, min_child_weight, gamma | num_leaves, max_depth, min_data_in_leaf | depth, l2_leaf_reg, grow_policy |
| Đặc điểm cần chú ý | Hệ sinh thái rộng, nhiều regularization | Hiệu quả với dữ liệu lớn; leaf-wise cần kiểm soát overfit | Hữu ích khi có nhiều categorical; ordered methods tăng chi phí |
| Điểm cần kiểm tra | Phiên bản và hỗ trợ categorical | Cấu hình bagging, số lá, category dtype | Cách khai báo cat_features, missing và grow_policy |

Không thể kết luận một thư viện luôn nhanh nhất hoặc chính xác nhất. Kết quả phụ thuộc kích thước dữ liệu, tỷ lệ categorical, missing, số chiều, phần cứng, cấu hình và phiên bản. Hãy benchmark trên cùng split và cùng ngân sách tìm kiếm.

### 8.1. Chọn thư viện theo dữ liệu

- **Nhiều biến số, dữ liệu vừa/lớn:** XGBoost hist hoặc LightGBM là các baseline đáng thử.
- **Nhiều biến categorical và muốn giảm công sức encoding thủ công:** CatBoost là ứng viên tự nhiên; LightGBM cũng hỗ trợ categorical trực tiếp.
- **Cần hệ sinh thái rộng, kiểm soát regularization và nhiều tùy chọn:** XGBoost là lựa chọn phổ biến.
- **Dữ liệu lớn, cần huấn luyện nhanh và có thể kiểm soát leaf-wise:** LightGBM đáng thử.
- **Dữ liệu có category phức tạp, lớp/nhóm ít mẫu:** CatBoost có thể hữu ích, nhưng vẫn phải kiểm tra chất lượng target statistics và đánh giá theo nhóm.

Nếu dữ liệu nhỏ, nhiều missing hoặc target nhiễu, không có lý do để mặc định chọn boosting phức tạp. Hãy giữ baseline như Logistic Regression, Random Forest hoặc một cây nông để biết mô hình tổ hợp có thực sự tạo thêm giá trị.

## 9. Các tham số chung và cách điều chỉnh

### 9.1. Learning rate và số cây

Learning rate nhỏ làm mỗi cây đóng góp ít hơn; thường cần nhiều cây hơn. Learning rate lớn có thể học nhanh nhưng dễ dao động hoặc overfit. Hai tham số này cần được điều chỉnh cùng nhau.

### 9.2. Độ phức tạp của cây

- XGBoost: max_depth, min_child_weight, gamma.
- LightGBM: num_leaves, max_depth, min_data_in_leaf.
- CatBoost: depth, l2_leaf_reg, grow_policy.

Cây sâu hoặc nhiều lá có thể học tương tác phức tạp hơn nhưng cũng dễ học nhiễu. Bắt đầu từ cây tương đối nông và tăng độ phức tạp khi validation cho thấy lợi ích ổn định.

### 9.3. Sampling và regularization

Subsample hàng và cột giúp giảm tương quan giữa cây, giảm chi phí và đôi khi giảm overfitting. L1/L2 regularization hạn chế giá trị lá hoặc độ phức tạp của mô hình. Không nên giảm sampling quá mạnh nếu dữ liệu ít hoặc lớp hiếm có rất ít mẫu.

### 9.4. Early stopping

Early stopping theo dõi metric trên validation và dừng khi metric không cải thiện sau một số vòng. Điều này giúp tránh huấn luyện quá nhiều cây.

Quy tắc quan trọng:

- Validation phải tách khỏi train và đại diện cho mục tiêu triển khai.
- Không dùng test để chọn vòng boosting tốt nhất.
- Nếu có cross-validation, early stopping phải dùng validation fold bên trong từng lần fit; không dùng một tập test chung để điều chỉnh mọi fold.
- Ghi lại best iteration và cấu hình để tái lập.

## 10. Quy trình đánh giá công bằng

Khi so sánh ba thư viện, cần thống nhất:

1. **Dữ liệu:** cùng phiên bản dữ liệu, cùng định nghĩa target, cùng cách xử lý bản ghi trùng/lỗi.
2. **Split:** cùng train/validation/test hoặc cùng fold; chia theo nhóm/thời gian nếu cấu trúc dữ liệu yêu cầu.
3. **Preprocessing:** ghi rõ imputation, encoding và cách xử lý category/missing cho từng thư viện.
4. **Tuning budget:** số cấu hình hoặc thời gian tìm kiếm tương đương; không dành hàng trăm lượt cho một thư viện và chỉ một lượt cho thư viện khác.
5. **Metric:** chọn theo mục tiêu, không chỉ accuracy.
6. **Early stopping:** dùng validation trong train, giữ test cuối độc lập.
7. **Tài nguyên:** đo thời gian train, latency dự đoán, peak memory và kích thước mô hình.
8. **Độ ổn định:** chạy nhiều seed hoặc cross-validation khi có thể; báo trung bình và độ phân tán.

### 10.1. Metric cho classification

- Accuracy: tỷ lệ dự đoán đúng, dễ hiểu nhưng có thể gây hiểu lầm khi lớp mất cân bằng.
- Precision/Recall/F1: phù hợp khi chi phí false positive và false negative khác nhau.
- Macro-F1: mỗi lớp có trọng số ngang nhau, hữu ích khi quan tâm lớp hiếm.
- ROC-AUC: khả năng xếp hạng tổng thể.
- PR-AUC: thường hữu ích khi lớp dương hiếm.
- Log loss/Brier score: đánh giá chất lượng xác suất nếu hệ thống dùng xác suất.

### 10.2. Metric cho regression

- MAE: sai số tuyệt đối trung bình, ít bị ngoại lệ chi phối hơn RMSE.
- RMSE: phạt sai số lớn mạnh hơn.
- R²: tỷ lệ biến thiên được mô hình giải thích theo định nghĩa trên tập đánh giá; có thể âm trên test.
- Kiểm tra residual theo phân khúc và vùng target để nhận ra mô hình sai có hệ thống.

## 11. Rủi ro leakage, imbalance và drift

### 11.1. Data leakage

Histogram boundaries, category statistics, imputation, encoding, feature selection và target-derived features đều phải được fit trong train/fold train. Không tạo các thống kê từ toàn bộ dữ liệu trước khi chia.

Với CatBoost, ordered target statistics giảm một dạng leakage nội bộ khi xử lý category; nó không bảo vệ khỏi việc người dùng đã tính đặc trưng bằng nhãn test hoặc đưa dữ liệu tương lai vào train.

### 11.2. Mất cân bằng lớp

Có thể cân nhắc class weights, sampling hoặc điều chỉnh ngưỡng dự đoán. Nếu oversample/undersample, chỉ thực hiện trong train hoặc bên trong fold. Calibration và đánh giá xác suất cần dữ liệu có prevalence phù hợp với quần thể triển khai.

### 11.3. Drift

Histogram bins và category statistics được học từ phân phối train. Khi dữ liệu mới thay đổi mạnh, giá trị có thể dồn vào một số bins hoặc xuất hiện nhiều category mới. Theo dõi phân phối đặc trưng, missing rate, tỷ lệ unknown category, metric và calibration theo thời gian.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ histogram là chia đều khoảng giá trị | Bins có thể được tạo theo quantile/sketch hoặc thuật toán riêng | Kiểm tra cách thư viện tạo bins |
| Dùng quá ít bins | Mất các ranh giới dự đoán hữu ích | So sánh max_bin trên validation |
| Tăng max_bin không giới hạn | Tốn bộ nhớ và thời gian | Điều chỉnh cùng kích thước dữ liệu và chất lượng |
| Cho rằng gain chỉ phụ thuộc số mẫu | Bỏ qua gradient, Hessian và regularization | Hiểu G/H và công thức gain |
| Dùng LightGBM leaf-wise mà không giới hạn lá | Cây sâu, dễ overfit | Điều chỉnh num_leaves, max_depth, min_data_in_leaf |
| One-hot mọi category trước CatBoost | Tăng chiều và bỏ lợi thế categorical nội bộ | Khai báo cat_features đúng cách |
| Dùng ordinal code như đại lượng liên tục cho category nominal | Tạo thứ tự giả | Dùng native categorical hoặc encoding phù hợp |
| Fit preprocessing trên toàn bộ dữ liệu | Leakage từ validation/test | Đặt preprocessing trong pipeline theo fold |
| Dùng test cho early stopping | Test bị dùng để chọn mô hình | Dành validation riêng |
| Chỉ so sánh accuracy | Bỏ sót lớp hiếm và chất lượng xác suất | Chọn metric phù hợp với mục tiêu |
| Chỉ đo thời gian fit | Bỏ qua latency, bộ nhớ và chi phí triển khai | Benchmark cả train, predict, memory |
| Coi ba thư viện có cùng tham số | Ánh xạ siêu tham số sai và so sánh thiếu công bằng | Hiểu ý nghĩa riêng của từng thư viện |

## 13. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tạo histogram

Một đặc trưng số có các giá trị:

\[
2,\ 4,\ 5,\ 9,\ 11,\ 15,\ 18,\ 20.
\]

Giả sử ta chọn ba bins:

- B1: giá trị <= 5.
- B2: 5 < giá trị <= 15.
- B3: giá trị > 15.

1. Gán từng giá trị vào bin.
2. Nêu một lợi ích và một đánh đổi khi dùng ba bins thay vì xét mọi ranh giới giữa các giá trị.
3. Nếu tăng số bins, điều gì có thể thay đổi?

### Bài 2 — Tính gain từ histogram

Tại một nút, một phép chia tạo:

- Nhánh trái: G_L = 4, H_L = 2.
- Nhánh phải: G_R = -4, H_R = 2.
- Nút cha: G = 0, H = 4.

Với λ = 0, γ = 0:

1. Tính gain theo công thức rút gọn.
2. Nếu λ tăng, gain thay đổi theo xu hướng nào?
3. Vai trò của γ là gì?

### Bài 3 — So sánh growth policy

1. Mô tả leaf-wise growth của LightGBM.
2. Vì sao leaf-wise có thể overfit trên dữ liệu nhỏ?
3. Nêu hai tham số giúp kiểm soát số lá hoặc kích thước lá.
4. CatBoost symmetric tree mặc định khác leaf-wise ở điểm nào?

### Bài 4 — Chọn thư viện theo dữ liệu

Một bộ dữ liệu có 200.000 dòng, gồm biến số và nhiều biến categorical như khu vực, kênh bán, nhóm sản phẩm.

1. Chọn ít nhất hai thư viện để thử.
2. Giải thích lợi ích của CatBoost hoặc LightGBM khi có categorical.
3. Nếu dùng XGBoost, nêu hai hướng xử lý categorical.
4. Nêu một rủi ro khi có nhiều danh mục hiếm.

### Bài 5 — Thiết kế đánh giá

Bạn so sánh XGBoost hist, LightGBM và CatBoost cho bài toán phát hiện gian lận, lớp dương chiếm 2%.

Đề xuất cách chia dữ liệu, metric chính, cách xử lý imbalance, early stopping và các chi phí vận hành cần đo. Giải thích vì sao accuracy không đủ.

### Bài 6 — Nhận diện leakage

Một nhóm tính target mean của từng merchant trên toàn bộ dữ liệu, sau đó chia train/test và huấn luyện CatBoost. Nhóm cũng dùng test làm eval_set để chọn best iteration.

1. Chỉ ra hai nguồn leakage hoặc đánh giá sai.
2. Ordered target statistics của CatBoost có sửa được hai vấn đề đó không?
3. Viết lại quy trình đúng ở mức các bước.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** B1={2,4,5}; B2={9,11,15}; B3={18,20}. Ba bins giảm số ngưỡng và thống kê cần quét; đổi lại có thể gộp các giá trị khác nhau và bỏ lỡ ranh giới hữu ích. Tăng bins làm biểu diễn chi tiết hơn nhưng thường tăng chi phí và có thể tăng độ nhạy với nhiễu.

**Bài 2.** Gain = 1/2[4²/2 + (-4)²/2 − 0²/4] = 8. Khi λ tăng, các mẫu số tăng nên gain thường giảm. γ là ngưỡng/chi phí split; gain sau trừ γ phải đủ lớn để chấp nhận phép chia.

**Bài 3.** Leaf-wise luôn chọn lá hiện có có gain tốt nhất để chia tiếp. Một nhánh có thể phát triển sâu khi chứa tín hiệu hoặc nhiễu đặc thù, gây overfit. Có thể giới hạn num_leaves, max_depth và tăng min_data_in_leaf. Symmetric tree áp dụng cùng điều kiện split ở mọi nút cùng độ sâu, tạo cấu trúc cân đối theo tầng.

**Bài 4.** Có thể thử LightGBM và CatBoost; XGBoost hist cũng là baseline. CatBoost dùng ordered target statistics/ordered boosting và nhận categorical features; LightGBM có xử lý categorical native. XGBoost có thể dùng native categorical ở phiên bản/cấu hình phù hợp hoặc one-hot encoding trong pipeline. Danh mục hiếm dễ tạo thống kê không ổn định và nhánh overfit; cần gộp/chính sách category hiếm dựa trên train và nghiệp vụ.

**Bài 5.** Chia theo thời gian nếu gian lận có tính thời gian, hoặc theo thực thể nếu bản ghi cùng tài khoản liên quan; giữ test cuối độc lập. Dùng PR-AUC/recall/precision hoặc chi phí kỳ vọng làm metric chính, báo thêm ROC-AUC và confusion matrix. Cân nhắc class weights hoặc sampling chỉ trong train. Early stopping dùng validation tách riêng trong train. Đo latency, throughput, memory, model size và chi phí cập nhật. Accuracy có thể rất cao nếu luôn dự đoán lớp âm vì lớp dương chỉ chiếm 2%.

**Bài 6.** (1) Target mean tính trên toàn bộ dữ liệu đã dùng nhãn test; dùng test làm eval_set để chọn best iteration khiến test không còn độc lập. (2) Ordered target statistics giảm một dạng leakage nội bộ trong encoding categorical, không sửa target mean do người dùng tự tính trên toàn bộ dữ liệu và không làm test trở lại độc lập. (3) Chia train/validation/test trước; bỏ target mean tính toàn cục hoặc tạo encoding out-of-fold chỉ trong train; khai báo categorical trực tiếp cho CatBoost; dùng validation để early stopping; chốt mô hình rồi đánh giá test một lần.

</details>

## Tổng kết

- Gradient boosting cộng dồn cây; mỗi vòng dùng gradient và đôi khi Hessian để tìm cập nhật làm giảm loss.
- Histogram boosting lượng tử hóa đặc trưng thành bins, cộng gradient/Hessian theo bin và quét prefix sums để tìm split. Histogram subtraction giúp suy ra thống kê của một nút con từ nút cha và nút con còn lại.
- Ít bins tiết kiệm tài nguyên nhưng giảm độ chi tiết; nhiều bins tăng lựa chọn ngưỡng nhưng tốn chi phí. Cần chọn bằng validation.
- **XGBoost** nổi bật với nhiều lựa chọn tree method và regularization; hist là chế độ histogram phổ biến.
- **LightGBM** dùng histogram và leaf-wise growth, hiệu quả với dữ liệu lớn nhưng cần kiểm soát num_leaves, độ sâu và kích thước lá.
- **CatBoost** lượng tử hóa đặc trưng số, xử lý categorical bằng ordered target statistics và dùng ordered boosting; symmetric trees là mặc định phổ biến.
- Không có thư viện luôn thắng. So sánh trên cùng split, metric, ngân sách tuning và đo cả chất lượng dự đoán lẫn chi phí vận hành.
- Ordered methods hoặc native categorical không loại bỏ leakage do chia dữ liệu sai, dùng test để chọn mô hình hoặc đưa thông tin tương lai vào preprocessing.

Histogram boosting giúp gradient boosting xử lý dữ liệu bảng lớn hiệu quả hơn bằng cách thay việc quét mọi giá trị liên tục bằng thống kê trên bins. Hiểu nguyên lý chung và khác biệt của từng thư viện sẽ giúp chọn đúng công cụ, điều chỉnh tham số có căn cứ và đánh giá mô hình đáng tin cậy hơn.
