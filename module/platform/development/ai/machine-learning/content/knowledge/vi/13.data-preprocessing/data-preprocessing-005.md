# Biến đổi log, power transform và xử lý phân phối lệch

Giả sử bạn xây dựng mô hình dự đoán giá trị đơn hàng. Phần lớn đơn có giá trị vừa phải, nhưng một số ít đơn rất lớn. Histogram có một đuôi kéo dài về bên phải; trung bình cao hơn trung vị rõ rệt. Nếu dùng trực tiếp dữ liệu này trong hồi quy tuyến tính, các giá trị lớn có thể chi phối việc khớp mô hình và phần dư có thể thay đổi độ phân tán theo mức dự đoán.

**Biến đổi log** và **power transform** là những phép biến đổi có thể làm phân phối bớt lệch, nén đuôi dài và đôi khi ổn định phương sai. Nhưng chúng không phải phép “làm sạch tự động”: biến đổi thay đổi thang đo và cách diễn giải, không sửa được dữ liệu sai, không bảo đảm dữ liệu trở thành Gaussian và không phải lúc nào cũng cải thiện mô hình.

Bài học thuộc chương **Tiền xử lý dữ liệu** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Biến đổi log và power transform là các phép biến đổi đặc trưng hoặc biến mục tiêu cần được lựa chọn dựa trên **cơ chế dữ liệu, giả định mô hình và kết quả đánh giá**.

Sau bài học, bạn có thể:

- Nhận biết phân phối lệch phải, lệch trái và hiểu hệ số skewness.
- Giải thích khi nào dùng log, log1p, Box-Cox hoặc Yeo-Johnson.
- Xử lý đúng dữ liệu có số 0, giá trị âm và ngoại lệ trước khi biến đổi.
- Phân biệt biến đổi đặc trưng với biến đổi biến mục tiêu, kể cả khi đưa dự đoán về thang đo gốc.
- Đặt phép biến đổi bên trong pipeline để tránh rò rỉ dữ liệu.
- So sánh dữ liệu gốc và dữ liệu đã biến đổi bằng thống kê, biểu đồ, cross-validation và sai số trên thang đo nghiệp vụ.

## 1. Phân phối lệch là gì?

Một phân phối mô tả cách các giá trị của biến xuất hiện. Với biến số, ta thường xem histogram, mật độ, boxplot và các phân vị để hiểu hình dạng.

### 1.1. Lệch phải và lệch trái

```text
Lệch phải (positive skew):
Nhiều giá trị nhỏ/vừa, một số giá trị rất lớn kéo đuôi sang phải.

       █████████
      ██████████
    ████████████
  ██████████████
  └───────────────────────────────→
                 đuôi dài bên phải

Lệch trái (negative skew):
Nhiều giá trị lớn/vừa, một số giá trị rất nhỏ kéo đuôi sang trái.

  ←───────────────────────────────
  đuôi dài bên trái
                         █████████
                      ███████████
                    ████████████
```

- **Lệch phải (positive/right skew):** đuôi phân phối kéo dài về phía các giá trị lớn. Ví dụ thu nhập, giá trị đơn hàng hoặc thời gian chờ thường có thể lệch phải.
- **Lệch trái (negative/left skew):** đuôi kéo dài về phía các giá trị nhỏ. Ví dụ điểm thi khi đa số người đạt điểm cao nhưng một số người có điểm thấp có thể lệch trái.
- **Đối xứng:** hai phía quanh trung tâm có hình dạng gần tương tự. Đối xứng không đồng nghĩa với Gaussian; phân phối hai đỉnh vẫn có thể đối xứng.

Quy tắc kinh nghiệm với phân phối một đỉnh:

- Lệch phải thường có mean > median.
- Lệch trái thường có mean < median.
- Gần đối xứng thường có mean và median gần nhau.

Đây là dấu hiệu mô tả, không phải định lý áp dụng cho mọi dữ liệu. Nên xem cả histogram, quantile và những nhóm con có ý nghĩa.

### 1.2. Hệ số skewness

Với biến ngẫu nhiên có kỳ vọng μ và độ lệch chuẩn σ > 0, hệ số lệch tổng thể:

$$
\gamma_1 = E\left[\left(\frac{X-\mu}{\sigma}\right)^3\right].
$$

Đây là moment trung tâm bậc ba đã chuẩn hóa:

- γ₁ > 0: xu hướng lệch phải.
- γ₁ < 0: xu hướng lệch trái.
- γ₁ gần 0: độ lệch bậc ba nhỏ; không chứng minh phân phối chuẩn hay không có ngoại lệ.

Với mẫu dữ liệu, các thư viện dùng những ước lượng có hiệu chỉnh khác nhau. `pandas.Series.skew()` trả về hệ số lệch mẫu đã hiệu chỉnh theo Fisher-Pearson. Vì vậy, khi so kết quả giữa phần mềm, cần xem quy ước mẫu số và hiệu chỉnh.

Không có một ngưỡng skewness duy nhất quyết định “phải biến đổi”. Chẳng hạn `skew = 1.1` không tự động có nghĩa phải log; quyết định còn phụ thuộc mục tiêu, số lượng quan sát, phân phối có điều kiện và mô hình sẽ dùng.

### 1.3. Phân phối lệch ảnh hưởng mô hình thế nào?

Phân phối lệch có thể gây khó khăn trong một số tình huống:

- Trung bình và độ lệch chuẩn bị chi phối bởi một số giá trị rất lớn.
- Mô hình tuyến tính có thể có phần dư với phương sai thay đổi theo mức dự đoán (*heteroscedasticity*).
- Thuật toán dựa trên khoảng cách như KNN hoặc clustering có thể bị một số đặc trưng có thang đo lớn chi phối.
- Một số phương pháp thống kê dùng giả định phân phối có thể không phù hợp.
- Với biến mục tiêu lệch phải, sai số tuyệt đối trên thang đo gốc có thể bị một số trường hợp lớn chi phối.

Tuy nhiên, **không phải mọi thuật toán đều yêu cầu đặc trưng có phân phối Gaussian**. Cây quyết định và các mô hình cây thường ít nhạy hơn với phép biến đổi đơn điệu của từng đặc trưng, vì thứ tự các giá trị được giữ. Hồi quy tuyến tính, mô hình có regularization, KNN, SVM và PCA có thể nhạy hơn với thang đo hoặc hình dạng phân phối.

Đối với hồi quy tuyến tính, giả định Gaussian thường liên quan đến **phần dư có điều kiện**, không phải yêu cầu mọi cột đầu vào hoặc biến mục tiêu gộp chung phải có phân phối chuẩn.

## 2. Nguyên tắc chung khi biến đổi dữ liệu

Một phép biến đổi T(x) thay giá trị gốc bằng một biểu diễn mới:

$$
z=T(x).
$$

Trước khi áp dụng, hãy trả lời:

1. Biến có miền giá trị nào? Chỉ dương, không âm, hay có cả số âm?
2. Đuôi lệch nằm về phía nào? Có nhiều số 0 hoặc ngoại lệ rất lớn không?
3. Cơ chế tạo dữ liệu là cộng hay nhân? Ví dụ sai số tuyệt đối hay sai số tỷ lệ?
4. Biến là **đặc trưng đầu vào** hay **biến mục tiêu**?
5. Mô hình có nhạy với thang đo và giả định phân phối không?
6. Kết quả sau biến đổi có còn dễ giải thích và đưa về đơn vị nghiệp vụ không?

### 2.1. Biến đổi đơn điệu và thứ tự

`log(x)` là hàm tăng trên miền `x > 0`. Do đó nếu `x₁ < x₂`, thì `log(x₁) < log(x₂)`: thứ tự các quan sát được giữ nguyên. Nhưng **khoảng cách giữa các giá trị thay đổi**. Chênh lệch 10 và 20 trên thang gốc khác chênh lệch 100 và 110, trong khi tỷ lệ giữa các giá trị lại có ý nghĩa khác.

Với cây quyết định đơn biến, phép biến đổi tăng đơn điệu thường giữ được các cách chia theo thứ tự giá trị, dù ngưỡng số cụ thể thay đổi. Với KNN, SVM hoặc hồi quy có regularization, khoảng cách và hình dạng thang đo thay đổi nên kết quả có thể khác đáng kể.

### 2.2. Biến đổi không đồng nghĩa với chuẩn hóa

- **Transformation:** thay đổi hình dạng hoặc thang đo, ví dụ `log1p(x)`.
- **Standardization:** trừ trung bình rồi chia độ lệch chuẩn, ví dụ `(x - mean) / std`.
- **Min-max scaling:** đưa giá trị về một khoảng, thường là `[0,1]`.

Power transform có thể bao gồm cả bước chuẩn hóa sau biến đổi. Trong scikit-learn, `PowerTransformer` mặc định `standardize=True`; nếu muốn chỉ thay đổi hình dạng mà không chuẩn hóa trung bình/độ lệch chuẩn, đặt `standardize=False`.

Chuẩn hóa tuyến tính không tự loại bỏ skewness. Ngược lại, biến đổi log không tự đưa dữ liệu về cùng thang đo với những cột khác.

## 3. Biến đổi log: nén đuôi dài và chuyển quan hệ nhân thành cộng

### 3.1. Công thức và trực giác

Với `x > 0`, log tự nhiên:

$$
z=\ln(x).
$$

Ta cũng có thể dùng log cơ số 10 hoặc 2:

$$
\log_{10}(x)=\frac{\ln x}{\ln 10},
\qquad
\log_2(x)=\frac{\ln x}{\ln 2}.
$$

Khác biệt cơ số chỉ là một hệ số nhân dương, nên không thay đổi thứ tự hoặc hình dạng tương đối của phân phối theo cách căn bản. Trong phân tích dữ liệu, log tự nhiên thường được dùng.

Log **nén các giá trị lớn mạnh hơn giá trị nhỏ**. Ví dụ:

| x | ln(x) gần đúng |
| ---: | ---: |
| 1 | 0 |
| 2 | 0,693 |
| 4 | 1,386 |
| 8 | 2,079 |
| 16 | 2,773 |
| 32 | 3,466 |
| 64 | 4,159 |
| 128 | 4,852 |

Tăng gấp đôi trên thang gốc luôn cộng thêm ln(2) trên thang log. Vì vậy log phù hợp khi **tỷ lệ hoặc mức tăng tương đối** có ý nghĩa hơn chênh lệch tuyệt đối.

### 3.2. Ví dụ: cùng một dãy trước và sau log

Giả sử số tiền giao dịch (đơn vị bất kỳ) là:

```text
1, 2, 4, 8, 16, 32, 64, 128
```

Trên thang gốc:

- Mean = `255 / 8 = 31,875`.
- Median = `(8 + 16) / 2 = 12`.
- Giá trị lớn nhất 128 gấp 128 lần giá trị nhỏ nhất 1.

Sau `log2(x)`, dãy trở thành:

```text
0, 1, 2, 3, 4, 5, 6, 7
```

Mean và median đều bằng 3,5. Dãy minh họa trở nên đối xứng vì dữ liệu gốc được tạo theo cấp số nhân. **Đây là ví dụ được thiết kế để minh họa**, không phải bằng chứng rằng log sẽ làm mọi dữ liệu thực trở thành chuẩn.

### 3.3. Quan hệ nhân thành cộng

Nếu một đại lượng có dạng nhân:

$$
y=a\cdot b^x,
$$

thì lấy log:

$$
\ln y=\ln a+x\ln b.
$$

Một quan hệ mũ trở thành tuyến tính theo x trên thang log. Tương tự, nếu sai số là **nhân**:

$$
Y=f(X)\cdot\varepsilon,
$$

thì:

$$
\ln Y=\ln f(X)+\ln\varepsilon
$$

(với các đại lượng dương). Điều này giải thích vì sao log thường hữu ích cho giá trị tài chính, dân số, thời gian hoặc mức tăng trưởng có tính tỷ lệ.

### 3.4. Diễn giải hệ số hồi quy khi dùng log

Giả sử mô hình:

$$
\ln(Y)=\beta_0+\beta_1X+\varepsilon.
$$

Khi X tăng 1 đơn vị, log của Y thay đổi β₁. Nếu mô hình mô tả trung vị có điều kiện trên thang gốc hoặc sai số log có trung vị bằng 0, tỷ lệ nhân tương ứng là exp(β₁). Phần trăm thay đổi chính xác:

$$
100\,[\exp(\beta_1)-1]\%.
$$

Khi β₁ nhỏ, có thể xấp xỉ 100β₁%. Nhưng phải nói rõ mô hình dự đoán **log của Y**, và diễn giải trên thang gốc còn phụ thuộc phân phối sai số.

Nếu dùng `ln(X)` làm đặc trưng và mô hình:

$$
Y=\beta_0+\beta_1\ln(X)+\varepsilon,
$$

thì tăng X theo một tỷ lệ cố định có liên hệ với mức thay đổi cộng của Y; đây là mô hình **log-linear**. Đừng nhầm hệ số trong mô hình log-feature với hệ số trong mô hình log-target.

## 4. Số 0 và giá trị âm: chọn log có kiểm soát

`ln(0)` không xác định trong số thực; `ln(x)` cũng không xác định với `x < 0`. Vì thế phải xem miền dữ liệu trước khi gọi log.

### 4.1. log1p: log của một cộng một

Với dữ liệu không âm thường có nhiều số 0, dùng:

$$
z=\ln(1+x).
$$

Hàm này thường được triển khai là `numpy.log1p(x)`. Phép nghịch đảo là:

$$
x=\exp(z)-1
$$

và trong NumPy là `numpy.expm1(z)`.

log1p có ích cho số đếm như số lượt truy cập, số lần khiếu nại hoặc số sản phẩm bổ sung. Nó giữ 0 thành 0, nhưng **chỉ phù hợp với miền x > -1**; trong các bài toán đếm, miền thường là `x ≥ 0`.

`log1p(x)` không giống `log(x)` chỉ ở tên: tại giá trị nhỏ, phép cộng 1 làm thay đổi đáng kể quan hệ. Nếu giá trị có thể âm dưới -1, phép biến đổi không hợp lệ.

### 4.2. Cộng một hằng số trước log

Một lựa chọn khác là:

$$
z=\ln(x+c),\qquad c>-\min(x).
$$

`c` phải đủ lớn để mọi giá trị trong miền áp dụng có đối số log dương. Nhưng việc chọn `c` tùy tiện có thể:

- Làm thay đổi hình dạng và ý nghĩa của thang đo.
- Làm kết quả phụ thuộc đơn vị đo; đổi đồng sang nghìn đồng nhưng giữ nguyên c sẽ cho kết quả khác.
- Làm khó diễn giải hệ số và phép nghịch đảo.
- Gây rò rỉ nếu chọn c dựa trên giá trị nhỏ nhất của toàn bộ dữ liệu, gồm cả test.

Chỉ chọn hằng dịch khi có **lý do nghiệp vụ hoặc quy ước đo lường rõ**, ghi lại hằng số và ước lượng nó trên train nếu nó được học từ dữ liệu.

### 4.3. Dữ liệu có số âm

Nếu biến là lợi nhuận ròng, có thể âm do lỗ, log1p không xử lý được toàn bộ miền. Một phép biến đổi dạng signed log thường gặp:

$$
T(x)=\operatorname{sign}(x)\ln(1+|x|).
$$

Nó giữ dấu và nén độ lớn của hai phía. Tuy nhiên đây **không phải** Box-Cox hay Yeo-Johnson, và không tự động là lựa chọn tốt nhất. Với dữ liệu âm/dương có ý nghĩa nghiệp vụ, có thể dùng Yeo-Johnson, biến đổi theo miền được xác định, hoặc giữ nguyên nếu mô hình phù hợp.

**Không dùng abs(x) để biến dữ liệu âm thành dương một cách tùy tiện**: làm vậy sẽ xóa thông tin về hướng, ví dụ lãi và lỗ bị nhập làm một.

## 5. Box-Cox: power transform cho dữ liệu dương

Box-Cox là họ biến đổi có tham số λ (lambda), cho phép chọn mức biến đổi phù hợp với dữ liệu dương.

### 5.1. Công thức

Với `x > 0`:

$$
T_\lambda(x)=
\begin{cases}
\dfrac{x^\lambda-1}{\lambda},&\lambda\ne0,\\[6pt]
\ln x,&\lambda=0.
\end{cases}
$$

Một số trường hợp:

| Lambda | Dạng biến đổi | Tác động trực giác |
| ---: | --- | --- |
| λ = 1 | x - 1 | Cùng hình dạng với dữ liệu gốc, chỉ dịch |
| λ = 0,5 | 2(√x - 1) | Nén giá trị lớn, tương tự căn bậc hai |
| λ = 0 | ln(x) | Log tự nhiên |
| λ = -1 | 1 - 1/x | Nén mạnh các giá trị lớn |

Lambda thường được **ước lượng từ dữ liệu train** theo tiêu chí hợp lý thống kê, thường dựa trên giả định dữ liệu sau biến đổi gần Gaussian. Đây là lựa chọn dựa trên dữ liệu, không phải tham số nên chọn bằng cách nhìn test rồi điều chỉnh cho điểm tốt.

### 5.2. Điều kiện và giới hạn

- Box-Cox yêu cầu **mọi giá trị đầu vào phải dương** (`x > 0`).
- Không áp dụng trực tiếp khi có số 0 hoặc âm.
- Biến đổi có thể giảm skewness nhưng không bảo đảm Gaussian, đơn đỉnh hoặc phương sai đồng nhất.
- Kết quả và lambda có thể thay đổi giữa các mẫu; cần xem độ ổn định qua các fold hoặc giai đoạn.
- Nếu dữ liệu có giá trị sai do nhập liệu, Box-Cox không sửa được lỗi nguồn.

### 5.3. Thực hiện với SciPy hoặc scikit-learn

Với một mảng số dương:

```python
import numpy as np
from scipy.stats import boxcox

x = np.array([2.0, 4.0, 8.0, 16.0, 32.0])

# Ước lượng lambda bằng maximum likelihood.
x_boxcox, fitted_lambda = boxcox(x)

print("lambda:", fitted_lambda)
print("transformed:", x_boxcox)
```

Trong scikit-learn:

```python
from sklearn.preprocessing import PowerTransformer

boxcox_transformer = PowerTransformer(
    method="box-cox",
    standardize=True,
)

X_train_boxcox = boxcox_transformer.fit_transform(X_train_positive)
X_test_boxcox = boxcox_transformer.transform(X_test_positive)
```

`X_train_positive` và `X_test_positive` phải có cùng cấu trúc cột, không có số 0/âm và đã được xử lý missing phù hợp. Trong đoạn này, fit_transform chỉ chạy trên train; test dùng đúng lambda đã học.

## 6. Yeo-Johnson: power transform cho cả số âm và số không

Yeo-Johnson mở rộng ý tưởng power transform để có thể làm việc với dữ liệu âm, bằng không và dương.

### 6.1. Công thức

Với tham số λ:

$$
T_\lambda(x)=
\begin{cases}
\dfrac{(x+1)^\lambda-1}{\lambda},
&x\ge0,\ \lambda\ne0,\\[6pt]
\ln(x+1),
&x\ge0,\ \lambda=0,\\[6pt]
-\dfrac{(1-x)^{2-\lambda}-1}{2-\lambda},
&x<0,\ \lambda\ne2,\\[6pt]
-\ln(1-x),
&x<0,\ \lambda=2.
\end{cases}
$$

Yeo-Johnson xử lý được miền số thực, bao gồm 0 và số âm. Khi λ = 1, phép biến đổi là đồng nhất (`T(x)=x`) trên cả hai miền. Khi lambda khác 1, hình dạng phân phối có thể thay đổi.

### 6.2. Khi nào cân nhắc?

- Biến có cả giá trị âm và dương, ví dụ lợi nhuận/lỗ hoặc sai lệch đo lường.
- Có số 0, nên Box-Cox không phù hợp.
- Muốn ước lượng tham số power transform trong pipeline.

Yeo-Johnson không giải quyết mọi vấn đề. Nếu dữ liệu âm/dương phản ánh hai cơ chế khác nhau, một biến đổi đơn lẻ có thể làm mờ ý nghĩa. Hãy kiểm tra biểu đồ và phân tích theo nhóm trước khi áp dụng.

```python
from sklearn.preprocessing import PowerTransformer

yeo_johnson = PowerTransformer(
    method="yeo-johnson",
    standardize=True,
)

X_train_yj = yeo_johnson.fit_transform(X_train_numeric)
X_test_yj = yeo_johnson.transform(X_test_numeric)
```

`PowerTransformer` mặc định chuẩn hóa kết quả sau biến đổi (`standardize=True`). Nếu cần giữ thang đo power transform trước chuẩn hóa, đặt `standardize=False`. Khi so sánh mô hình, phải giữ nhất quán bước chuẩn hóa giữa các nhánh thử nghiệm.

## 7. Chọn giữa log, log1p, Box-Cox và Yeo-Johnson

| Tình huống dữ liệu | Phép biến đổi có thể thử | Điều kiện và lưu ý |
| --- | --- | --- |
| Số dương, lệch phải mạnh | log(x) hoặc Box-Cox | log cần x > 0; Box-Cox cần mọi giá trị dương |
| Số đếm không âm, nhiều số 0 | log1p(x) | Giữ 0; miền x > -1 |
| Số âm, 0 và dương | Yeo-Johnson | Kiểm tra ý nghĩa của dấu và hình dạng sau biến đổi |
| Biến dương, muốn ước lượng power linh hoạt | Box-Cox | Fit lambda trên train |
| Biến có dấu, muốn ước lượng power linh hoạt | Yeo-Johnson | Fit lambda trên train |
| Phân phối lệch trái | Xem phép phản chiếu có cơ sở, power transform hoặc giữ nguyên | Không áp dụng log trực tiếp như với lệch phải |
| Có lỗi nhập liệu/giá trị bất khả thi | Sửa từ nguồn hoặc quy tắc chất lượng dữ liệu | Biến đổi không phải cách sửa lỗi |
| Phân phối có nhiều đỉnh | Tìm nguyên nhân phân nhóm hoặc nhiều cơ chế | Một phép biến đổi đơn điệu không tách các quần thể |

### 7.1. Căn bậc hai và căn bậc ba

Không phải mọi biến đổi lũy thừa đều cần Box-Cox:

- `sqrt(x)` thường dùng cho số đếm không âm và có thể giảm lệch phải vừa phải.
- `cbrt(x)` (căn bậc ba) dùng được với cả số âm và dương.
- log1p thường nén mạnh đuôi phải hơn căn bậc hai ở miền số lớn.

Hãy chọn phép biến đổi dựa trên cơ chế dữ liệu và đánh giá thực nghiệm, không dựa vào việc công thức trông phức tạp hơn.

### 7.2. Dữ liệu lệch trái

Log và log1p thường hữu ích cho đuôi phải. Với lệch trái, có thể xem xét **phản chiếu** dữ liệu trước khi dùng một phép biến đổi dành cho đuôi phải, ví dụ `c - x` với hằng c lớn hơn giá trị lớn nhất theo miền đã xác định. Nhưng thao tác này đảo chiều thứ tự và thay đổi cách diễn giải; phải định nghĩa phép nghịch đảo và kiểm tra miền cẩn thận.

Yeo-Johnson có thể ước lượng một power transform mà không cần phản chiếu thủ công. Tuy vậy, nếu lệch trái xuất phát từ hiệu ứng trần (ví dụ điểm thi tối đa), nên xem xét cơ chế tạo dữ liệu và mô hình phù hợp thay vì chỉ cố làm histogram cân đối.

## 8. Xử lý ngoại lệ trước và sau biến đổi

### 8.1. Log nén ngoại lệ nhưng không xóa chúng

Với x > 0, log làm giảm khoảng cách tuyệt đối giữa những giá trị lớn. Ví dụ chênh lệch 100 và 200 trên thang gốc là 100, còn chênh lệch log là ln(2); chênh lệch 1000 và 1100 chỉ là ln(1.1). Vì thế các giá trị cực lớn bớt chi phối thang đo.

Tuy nhiên, **thứ tự vẫn được giữ** và giá trị cực lớn vẫn là cực lớn trên thang log. Nếu giá trị đó do lỗi nhập, cần sửa từ nguồn; nếu là giao dịch hợp lệ, xóa nó có thể làm mô hình kém tổng quát hóa với các giao dịch lớn.

### 8.2. Một quy trình kiểm tra ngoại lệ

1. Kiểm tra đơn vị, định dạng và giới hạn vật lý/nghiệp vụ.
2. So sánh với nguồn gốc hoặc bản ghi liên quan.
3. Xem ngoại lệ có tập trung ở một nhóm, thời điểm hoặc thiết bị không.
4. Phân biệt lỗi dữ liệu, sự kiện hiếm hợp lệ và một quần thể khác.
5. Thử mô hình trên dữ liệu giữ nguyên và các phương án xử lý có lý do; so sánh hiệu năng và sai số ở nhóm quan trọng.

Các phương pháp như winsorization, clipping, robust scaling hoặc biến đổi log có mục tiêu khác nhau. **Không được coi chúng là thay thế tương đương.** Nếu dùng clipping theo phân vị, ngưỡng phải được fit trên train và áp dụng cố định cho dữ liệu mới.

## 9. Biến đổi đặc trưng và biến đổi biến mục tiêu

Đây là hai trường hợp cần phân biệt vì chúng có ảnh hưởng khác nhau đến dự đoán.

### 9.1. Biến đổi đặc trưng X

Ví dụ một mô hình dự đoán thời gian giao hàng từ số lần truy cập, giá trị giỏ hàng và khoảng cách. Nếu `cart_value` lệch phải, có thể thử thay cột đó bằng `log1p(cart_value)`.

Ưu điểm có thể có:

- Giảm chênh lệch thang đo giữa các giá trị của một đặc trưng.
- Giúp quan hệ phi tuyến theo tỷ lệ gần tuyến tính hơn với mô hình tuyến tính.
- Giảm ảnh hưởng của đuôi phải đến mô hình nhạy với khoảng cách hoặc regularization.

Giới hạn:

- Không tự xử lý quan hệ phi tuyến tổng quát hoặc tương tác giữa các biến.
- Có thể làm hệ số khó diễn giải trên thang gốc.
- Không nhất thiết giúp cây quyết định hoặc mô hình cây ensemble.

### 9.2. Biến đổi biến mục tiêu y

Giả sử muốn dự đoán giá trị đơn hàng dương, lệch phải. Thay vì huấn luyện trực tiếp y, có thể huấn luyện:

$$
z=\ln(y)
$$

Mô hình dự đoán `z_hat`, rồi đổi ngược:

$$
\hat y=\exp(\hat z).
$$

Phải **đánh giá dự đoán sau khi đổi về đơn vị gốc** nếu mục tiêu nghiệp vụ là sai số tiền, phút hoặc số lượng. Metric tính trên log đo sai số theo thang log, không thể thay thế MAE/RMSE trên thang gốc nếu yêu cầu kinh doanh quan tâm đơn vị ban đầu.

### 9.3. Lưu ý khi lấy nghịch đảo log: bias do Jensen

Đây là lỗi phổ biến khi hồi quy trên log(y). Giả sử:

$$
\ln(Y)=\mu(X)+\varepsilon.
$$

Nếu chỉ lấy:

$$
\hat Y=\exp(\hat\mu(X)),
$$

thì dự đoán này **không tự động là kỳ vọng có điều kiện của Y**. Do hàm mũ là hàm lồi, nói chung:

$$
E[\exp(Z)]\ne\exp(E[Z]).
$$

Nếu sai số log có phân phối Gaussian với trung bình 0 và phương sai σ² không đổi, khi đó:

$$
E[Y\mid X]=\exp(\mu(X)+\tfrac12\sigma^2).
$$

Trong giả định này, exp(μ) tương ứng với trung vị có điều kiện, còn mean cần hệ số hiệu chỉnh exp(σ²/2). Nếu giả định log-normal không phù hợp hoặc phương sai thay đổi, cần phương pháp hiệu chỉnh khác và kiểm tra trên validation.

Một cách thực nghiệm là **Duan's smearing estimator**:

$$
\hat S=\frac{1}{n}\sum_{i=1}^n\exp(\hat\varepsilon_i),
\qquad
\widehat{E[Y\mid X]}\approx\exp(\hat\mu(X))\hat S.
$$

Các phần dư dùng để ước lượng hệ số smearing phải được lấy từ quy trình train/cross-validation phù hợp, không tận dụng nhãn test. Nếu sai số thay đổi theo X, một hệ số smearing toàn cục có thể không đủ.

## 10. Tránh rò rỉ dữ liệu khi ước lượng phép biến đổi

Box-Cox và Yeo-Johnson cần ước lượng λ từ dữ liệu. Nếu tính lambda trên toàn bộ bảng trước khi chia train/test, thông tin phân phối của test đã tham gia vào tiền xử lý.

Quy trình đúng:

1. Chia dữ liệu thành train và test theo đơn vị quan sát/thời gian phù hợp với bài toán.
2. Trên train, fit các tham số tiền xử lý: lambda, median điền thiếu, scaler, ngưỡng clipping nếu có.
3. Dùng đúng tham số đã học để transform train, validation và test.
4. Chọn phương pháp/siêu tham số qua validation hoặc cross-validation.
5. Chỉ đánh giá test cuối sau khi đã chốt pipeline.

Trong cross-validation, mỗi fold phải fit phép biến đổi **chỉ trên phần train của fold đó**. Dùng `Pipeline` của scikit-learn giúp gắn bước biến đổi vào mô hình và tránh fit trước trên toàn bộ dữ liệu.

### 10.1. Pipeline cho đặc trưng số

Ví dụ một mô hình Ridge trên ma trận đặc trưng số:

```python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PowerTransformer, StandardScaler
from sklearn.linear_model import Ridge

numeric_model = Pipeline([
    ("power", PowerTransformer(
        method="yeo-johnson",
        standardize=False,
    )),
    ("scale", StandardScaler()),
    ("regressor", Ridge(alpha=1.0)),
])

# Chỉ fit trên train.
numeric_model.fit(X_train_numeric, y_train)

# Test chỉ được transform bằng tham số đã fit.
predictions = numeric_model.predict(X_test_numeric)
```

Ở ví dụ này, `X_train_numeric` và `X_test_numeric` chỉ chứa **các cột số phù hợp và không còn giá trị thiếu**; biến phân loại và ID phải được xử lý riêng bằng `ColumnTransformer`/encoder thích hợp. Nếu còn thiếu, đặt `SimpleImputer` trước `PowerTransformer` trong cùng pipeline. Nếu đã dùng `standardize=True` trong `PowerTransformer`, thường không cần thêm `StandardScaler` trừ khi có lý do cụ thể.

### 10.2. Pipeline với log1p

Nếu đặc trưng không âm và muốn phép log cố định:

```python
import numpy as np
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.linear_model import Ridge

log_model = Pipeline([
    ("log", FunctionTransformer(
        np.log1p,
        inverse_func=np.expm1,
        feature_names_out="one-to-one",
    )),
    ("scale", StandardScaler()),
    ("regressor", Ridge(alpha=1.0)),
])

log_model.fit(X_train_nonnegative, y_train)
predictions = log_model.predict(X_test_nonnegative)
```

`FunctionTransformer` ở đây không ước lượng lambda. log1p chỉ dùng khi mọi giá trị đầu vào thuộc miền `x>-1`; tên biến `X_train_nonnegative` nhấn mạnh giả định thường gặp `x≥0`. Nếu có giá trị âm, phải chọn cách xử lý có cơ sở khác.

### 10.3. Cross-validation để chọn phương pháp

Không nên quyết định chỉ bằng histogram của toàn bộ dữ liệu. Hãy so sánh các pipeline:

```python
import numpy as np
from sklearn.model_selection import cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PowerTransformer, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge

def make_model(method):
    return Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("power", PowerTransformer(
            method=method,
            standardize=False,
        )),
        ("scale", StandardScaler()),
        ("model", Ridge(alpha=1.0)),
    ])

methods = ["yeo-johnson"]
X_values = np.asarray(X_train_numeric)
# Chỉ thêm Box-Cox nếu dữ liệu train quan sát được đều hữu hạn và dương.
if np.isfinite(X_values).all() and (X_values > 0).all():
    methods.append("box-cox")

for method in methods:
    candidate = make_model(method)
    scores = cross_validate(
        candidate,
        X_train_numeric,
        y_train,
        cv=5,
        scoring=["neg_mean_absolute_error", "r2"],
    )
    print(method, -scores["test_neg_mean_absolute_error"].mean(),
          scores["test_r2"].mean())
```

Đoạn mã minh họa cách đặt imputer và transformer trong cross-validation; với dữ liệu có giá trị bằng 0 hoặc âm, **không chạy nhánh Box-Cox**. `SimpleImputer` được fit riêng trong mỗi fold trước khi power transform. Cần đảm bảo cách chia fold phản ánh đúng bài toán (ví dụ group split hoặc time split thay vì random K-fold nếu có phụ thuộc theo khách hàng/thời gian). Chỉ số MAE trong ví dụ được tính trên đơn vị của y, vì biến đổi đang áp dụng lên X.

## 11. Thực hành với dữ liệu minh họa

Giả sử có giá trị giao dịch:

```text
1, 2, 4, 8, 16, 32, 64, 128
```

Và một biến lợi nhuận có cả số âm, số 0 và số dương:

```text
-100, -20, 0, 5, 15, 80
```

Ta có thể kiểm tra:

```python
import numpy as np
import pandas as pd
from scipy.stats import skew
from sklearn.preprocessing import PowerTransformer

amount = np.array([1, 2, 4, 8, 16, 32, 64, 128], dtype=float)
profit = np.array([-100, -20, 0, 5, 15, 80], dtype=float)

amount_log = np.log(amount)
profit_yj = PowerTransformer(
    method="yeo-johnson",
    standardize=False,
).fit_transform(profit.reshape(-1, 1)).ravel()

summary = pd.DataFrame({
    "amount_original": amount,
    "amount_log": amount_log,
})

print(summary)
print("Original mean / median:",
      amount.mean(), np.median(amount))
print("Log mean / median:",
      amount_log.mean(), np.median(amount_log))
print("Original skew:", skew(amount, bias=False))
print("Log skew:", skew(amount_log, bias=False))
print("Profit before:", profit)
print("Profit after Yeo-Johnson:", profit_yj)
```

Với `amount`, phép log giữ thứ tự và nén các giá trị lớn. Dãy log tự nhiên là một cấp số cộng, nên mean và median bằng nhau. Với `profit`, Yeo-Johnson nhận được cả số âm và số 0. **Lambda được fit trong ví dụ ngắn trên toàn bộ mảng chỉ nhằm minh họa phép biến đổi**; khi đánh giá mô hình thật, phải fit trên train rồi transform validation/test.

## 12. Đánh giá xem biến đổi có thực sự hữu ích không

Một phép biến đổi hữu ích khi cải thiện mục tiêu phân tích hoặc hiệu năng dự đoán trong điều kiện đánh giá công bằng. Hãy xem nhiều loại bằng chứng:

| Kiểm tra | Trước biến đổi | Sau biến đổi | Câu hỏi |
| --- | --- | --- | --- |
| Histogram/KDE | Đuôi, độ lệch, nhiều đỉnh | Hình dạng mới | Đuôi có bớt chi phối không? |
| Mean và median | Khoảng cách giữa trung tâm | Khoảng cách mới | Có giảm lệch mô tả không? |
| Skewness | Hệ số lệch mẫu | Hệ số sau biến đổi | Thay đổi có ổn định qua mẫu/fold không? |
| Q-Q plot | Mức lệch so với tham chiếu chuẩn | Độ thẳng sau biến đổi | Có bớt lệch đuôi không? |
| Phần dư mô hình | Hình dạng và phương sai | Hình dạng và phương sai mới | Giả định mô hình có hợp lý hơn không? |
| CV/test metric | MAE, RMSE, R², metric phù hợp | Cùng metric trên cùng folds | Khả năng dự đoán có cải thiện không? |
| Sai số theo nhóm | Nhóm nhỏ/lớn, vùng, thời gian | Sai số sau biến đổi | Có nhóm nào bị xấu đi? |
| Diễn giải | Hệ số trên thang gốc | Hệ số trên thang biến đổi | Có thể giải thích và vận hành không? |

### 12.1. Đừng chỉ tối ưu histogram

Mục tiêu của tiền xử lý là giải quyết **vấn đề của bài toán**, không phải làm histogram đẹp nhất. Ví dụ:

- Một biến đầu vào lệch phải nhưng cây quyết định đã hoạt động tốt: log có thể không tạo thêm lợi ích.
- Một biến mục tiêu có phân phối lệch, nhưng yêu cầu dự đoán sai số tiền tuyệt đối: log có thể làm thay đổi trọng số tương đối của các trường hợp và cần kiểm tra MAE trên thang gốc.
- Dữ liệu có hai quần thể khác nhau: một phép biến đổi đơn điệu không giải quyết nguyên nhân tạo hai đỉnh.

### 12.2. So sánh công bằng

Khi so mô hình gốc và mô hình đã biến đổi:

1. Dùng **cùng cách chia train/validation/test**.
2. Dùng cùng tập đặc trưng và cùng ngân sách điều chỉnh siêu tham số.
3. Fit mọi transformer trong pipeline theo từng fold.
4. Đánh giá cùng metric, trên cùng đơn vị và cùng tập kiểm tra.
5. Báo trung bình và độ biến thiên qua các fold/seed khi phù hợp.
6. Kiểm tra sai số theo nhóm và chi phí vận hành.

Nếu biến đổi mục tiêu, hãy **inverse-transform dự đoán trước khi tính metric nghiệp vụ trên thang gốc**. Đồng thời có thể báo metric trên thang log như một góc nhìn bổ sung, nhưng phải ghi rõ đơn vị.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| Dùng `log(x)` khi có số 0 | Log của 0 không hữu hạn | Dùng `log1p` nếu miền phù hợp, hoặc Yeo-Johnson |
| Dùng Box-Cox cho số âm | Vi phạm miền `x>0` | Yeo-Johnson hoặc mô hình khác |
| Cộng hằng số tùy tiện để log được | Thay đổi hình dạng và ý nghĩa | Nêu rõ cơ sở chọn offset, fit trên train nếu học từ dữ liệu |
| Nghĩ log làm dữ liệu thành chuẩn | Chỉ giảm lệch trong một số trường hợp | Kiểm tra histogram, Q-Q, phần dư và CV |
| Xóa ngoại lệ sau khi log | Log không xác định lỗi hay giá trị thật | Xác minh nguồn trước khi loại |
| Fit lambda trên toàn bộ dữ liệu | Rò rỉ thông tin test | Fit transformer trong pipeline/train fold |
| Chỉ báo R² trên log-target | Không phản ánh sai số tiền/phút trên thang gốc | Inverse-transform rồi báo metric nghiệp vụ |
| Lấy exp(pred_log) làm mean không điều chỉnh | Có thể bị bias do Jensen | Xác định cần median hay mean; cân nhắc smearing/hiệu chỉnh |
| Dùng log cho mã ID | Không có ý nghĩa về lượng | Xử lý ID như định danh |
| Biến đổi mọi cột số cùng một cách | Các cột có miền và cơ chế khác nhau | Chọn theo từng nhóm biến và kiến thức miền |
| Coi power transform là cách sửa dữ liệu sai | Nó chỉ biến đổi giá trị toán học | Sửa lỗi từ nguồn và giữ provenance |

## 14. Bài tập tự luyện

Các bài tập dưới đây độc lập; hãy tự giải trước khi xem phần đáp án.

**Bài 1 — Nhận diện skewness.** Một biến có histogram với phần lớn quan sát ở vùng thấp và một số giá trị rất lớn kéo dài sang phải. Mean là 42, median là 18. Phân phối có xu hướng lệch theo hướng nào? Vì sao không thể chỉ dựa vào mean và median để kết luận phân phối Gaussian hay không?

**Bài 2 — Log và log1p.** Với `x = [0, 1, 3, 15]`, phép `np.log(x)` có hợp lệ trên toàn bộ mảng không? Viết kết quả `np.log1p(x)` dưới dạng biểu thức và nêu phép biến đổi ngược.

**Bài 3 — Box-Cox hay Yeo-Johnson?** Một đặc trưng có các giá trị `[-5, 0, 2, 8, 20]`. Có thể dùng Box-Cox trực tiếp không? Chọn một power transform phù hợp hơn và giải thích.

**Bài 4 — Chọn offset.** Một biến có giá trị nhỏ nhất -12 và lớn nhất 30. Nếu muốn dùng `log(x+c)`, điều kiện tối thiểu cho `c` là gì? Vì sao việc lấy `c=13` cần được ghi lại và giữ nhất quán khi transform dữ liệu mới?

**Bài 5 — Đọc hệ số log-target.** Mô hình dự đoán `ln(Y)` và có hệ số `β₁ = 0,1` cho biến X. Nếu X tăng một đơn vị, tỷ lệ thay đổi chính xác theo mô hình là bao nhiêu phần trăm? Vì sao không nên luôn nói chính xác là 10%?

**Bài 6 — Leakage.** Một người fit Yeo-Johnson trên toàn bộ dữ liệu rồi mới chia train/test. Sai sót ở đâu? Pipeline và cross-validation cần được tổ chức thế nào?

**Bài 7 — Nghịch đảo log.** Mô hình có `ln(Y) = μ(X) + ε`, với ε Gaussian trung bình 0, phương sai σ² không đổi. `exp(μ(X))` đại diện cho đại lượng nào? Muốn ước lượng mean có điều kiện thì cần hiệu chỉnh ra sao?

**Bài 8 — Chọn biến đổi hay giữ nguyên?** Một đặc trưng đầu vào có skewness cao, nhưng mô hình Random Forest đạt hiệu năng tốt và ổn định. Có bắt buộc log đặc trưng đó không? Nêu cách so sánh nếu vẫn muốn thử.

### Tự đối chiếu đáp án

1. **Lệch phải**; mean lớn hơn median phù hợp với dấu hiệu đuôi phải. Nhưng hai thống kê này không mô tả đầy đủ hình dạng, nhiều đỉnh hoặc đuôi dày; cần xem histogram, quantile và các kiểm tra phân phối khác.
2. `np.log([0,1,3,15])` không cho giá trị hữu hạn ở phần tử 0 (`-inf`). `np.log1p(x)` là `[ln(1), ln(2), ln(4), ln(16)]`, tương đương `[0, ln2, ln4, ln16]`. Phép ngược là `np.expm1(z)`.
3. **Không** dùng Box-Cox trực tiếp vì có số âm và số 0. **Yeo-Johnson** phù hợp hơn về miền xác định, nhưng vẫn cần kiểm tra hình dạng, ý nghĩa của dấu và hiệu năng.
4. Cần `x+c>0` cho mọi giá trị; với min -12 thì `c>12`. Chọn `c=13` làm đối số nhỏ nhất bằng 1. Offset thay đổi kết quả và phải giữ nguyên khi áp dụng cho dữ liệu mới; nếu ước lượng từ dữ liệu thì chỉ dùng train.
5. Phần trăm chính xác là `100 × (exp(0,1)-1) ≈ 10,52%`. Con số 10% chỉ là xấp xỉ khi hệ số nhỏ.
6. Lambda đã được ước lượng bằng cả dữ liệu test, nên pipeline rò rỉ thông tin. Đặt `PowerTransformer` trong `Pipeline`; mỗi fold chỉ fit trên phần train của fold, sau đó transform validation/test bằng tham số đã học.
7. `exp(μ(X))` là **trung vị có điều kiện** trong giả định log-normal này. Mean có điều kiện là `exp(μ(X)+σ²/2)`, tương đương nhân `exp(σ²/2)`; nếu giả định không phù hợp, cần cách hiệu chỉnh và kiểm tra khác.
8. **Không bắt buộc.** Random Forest thường ít nhạy với biến đổi đơn điệu của một đặc trưng. Nếu thử, so sánh pipeline gốc và pipeline log trên cùng folds/metric, kiểm tra nhóm sai số và giữ test độc lập.

## Ghi nhớ

**Log và power transform** giúp thay đổi thang đo, nén đuôi và có thể làm quan hệ dữ liệu phù hợp hơn với một số mô hình. log cần giá trị dương; log1p hữu ích cho dữ liệu không âm có số 0; **Box-Cox** yêu cầu mọi giá trị dương; **Yeo-Johnson** hỗ trợ cả âm, 0 và dương. Biến đổi không sửa dữ liệu sai và không bảo đảm phân phối chuẩn. Hãy chọn theo miền dữ liệu, ý nghĩa nghiệp vụ và mô hình; fit tham số chỉ trên train, đánh giá bằng cùng quy trình cross-validation, và nếu biến đổi mục tiêu thì đưa dự đoán về đơn vị gốc cùng hiệu chỉnh phù hợp trước khi ra quyết định.
