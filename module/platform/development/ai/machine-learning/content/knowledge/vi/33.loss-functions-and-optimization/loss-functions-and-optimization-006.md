# Coordinate descent cho mô hình có cấu trúc phù hợp

Khi huấn luyện mô hình học máy, ta thường cần tối thiểu hóa một hàm mục tiêu theo nhiều tham số. Gradient descent cập nhật nhiều tham số cùng lúc theo hướng gradient. **Coordinate descent** (tối ưu theo tọa độ) chọn từng tham số hoặc từng nhóm tham số, giữ các tham số còn lại cố định rồi tối ưu riêng phần đang chọn.

Phương pháp này đặc biệt hữu ích khi hàm mục tiêu có cấu trúc cho phép giải bài toán con theo từng tọa độ hiệu quả. Ví dụ điển hình là hồi quy Lasso: với các hệ số khác được giữ cố định, hệ số đang xét có nghiệm cập nhật dạng soft-thresholding. Nhờ đó, ta có thể huấn luyện mô hình thưa mà không cần tính gradient và cập nhật toàn bộ vector tham số ở mỗi bước.

Bài học thuộc chương **Hàm mục tiêu và tối ưu** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Coordinate descent là một lựa chọn tối ưu hóa cần cân nhắc khi hàm mục tiêu có thể tách hoặc cập nhật hiệu quả theo từng tọa độ.

Sau bài học, bạn có thể:

- Giải thích cách coordinate descent tối ưu từng tọa độ của vector tham số.
- Viết quy tắc cập nhật tổng quát và cho hàm bậc hai.
- Hiểu vì sao Lasso có nghiệm cập nhật từng hệ số bằng soft-thresholding.
- Tính tay một vòng cập nhật coordinate descent.
- Mở rộng công thức sang Elastic Net.
- Phân biệt cập nhật cyclic, random và greedy coordinate selection.
- Cài đặt coordinate descent cho Lasso bằng NumPy với residual update.
- Nhận biết ảnh hưởng của chuẩn hóa đặc trưng, tương quan giữa biến và regularization.
- So sánh coordinate descent với gradient descent và proximal gradient.
- Đánh giá hội tụ, giới hạn và độ phù hợp của thuật toán với bài toán thực tế.

## 1. Bài toán tối ưu nhiều tham số

Giả sử mô hình có vector tham số:

$$
\boldsymbol\beta=(\beta_1,\beta_2,\ldots,\beta_p).
$$

Ta muốn tìm:

$$
\boldsymbol\beta^*
=\arg\min_{\boldsymbol\beta} f(\boldsymbol\beta),
$$

trong đó f có thể gồm loss trên dữ liệu và regularization:

$$
f(\boldsymbol\beta)
=L(\boldsymbol\beta)+\lambda\Omega(\boldsymbol\beta).
$$

Ví dụ:

- Linear regression: tối thiểu hóa squared error.
- Lasso: squared error cộng L1 penalty.
- Elastic Net: squared error cộng cả L1 và L2 penalty.
- Một số bài toán SVM: tối ưu hàm đối ngẫu với các biến bị ràng buộc.
- Matrix factorization: lần lượt tối ưu từng hàng hoặc từng nhóm nhân tử.

Không phải hàm mục tiêu nào cũng có nghiệm đóng cho từng tham số. Coordinate descent có lợi thế khi mỗi bài toán con một chiều đơn giản, rẻ hoặc có thể giải chính xác.

## 2. Nguyên lý coordinate descent

Ở vòng lặp k, thuật toán chọn một tọa độ j và tối ưu f theo \(\beta_j\), trong khi các tọa độ khác được giữ cố định.

Với cách cập nhật tuần tự (cyclic), tọa độ được cập nhật theo thứ tự 1, 2, ..., p:

$$
\beta_j^{(k+1)}
=\arg\min_z
f(\beta_1^{(k+1)},\ldots,
\beta_{j-1}^{(k+1)},z,
\beta_{j+1}^{(k)},\ldots,\beta_p^{(k)}).
$$

Khi đã cập nhật hết p tọa độ, ta hoàn thành một sweep (một lượt quét).

Quy trình tổng quát:

1. Khởi tạo vector tham số.
2. Chọn một tọa độ j.
3. Giữ các tọa độ khác cố định và giải bài toán con theo \(\beta_j\).
4. Ghi giá trị mới vào vector tham số.
5. Chọn tọa độ tiếp theo và lặp.
6. Dừng khi mức thay đổi đủ nhỏ, objective ổn định hoặc đạt giới hạn vòng lặp.

### 2.1. Tối ưu từng tọa độ khác với cập nhật toàn bộ gradient

Gradient descent thường cập nhật:

$$
\boldsymbol\beta^{(k+1)}
=\boldsymbol\beta^{(k)}
-\eta\nabla f(\boldsymbol\beta^{(k)}).
$$

Nhiều tọa độ thay đổi trong cùng một bước. Coordinate descent chỉ thay đổi tọa độ đang được chọn:

$$
\beta_j\leftarrow
\arg\min_z f(\beta_1,\ldots,z,\ldots,\beta_p).
$$

Đây là phép tối ưu một chiều có điều kiện. Nếu bài toán con có nghiệm đóng, bước cập nhật có thể rất hiệu quả. Nếu không, ta có thể dùng một bước Newton, line search hoặc một solver một chiều.

### 2.2. Coordinate descent và block coordinate descent

Coordinate descent theo nghĩa hẹp cập nhật một tham số tại một thời điểm. Block coordinate descent chia tham số thành các nhóm và tối ưu một nhóm trong khi giữ các nhóm khác cố định.

Ví dụ trong matrix factorization, có thể lần lượt tối ưu ma trận nhân tử U rồi V. Khi mỗi block lớn hơn một tọa độ, bài toán con có thể khai thác cấu trúc ma trận để giải hiệu quả.

## 3. Ví dụ với hàm bậc hai

Xét hàm lồi:

$$
f(\boldsymbol\beta)
=\frac12\boldsymbol\beta^\top H\boldsymbol\beta
-\boldsymbol b^\top\boldsymbol\beta,
$$

trong đó H là ma trận đối xứng nửa xác định dương. Khi cố định mọi tọa độ trừ \(\beta_j\), phần phụ thuộc vào \(\beta_j\) là:

$$
f(\beta_j)
=\frac12H_{jj}\beta_j^2
+\beta_j\left(
\sum_{k\ne j}H_{jk}\beta_k-b_j
\right)+C.
$$

Nếu \(H_{jj}>0\), lấy đạo hàm theo \(\beta_j\) và đặt bằng 0:

$$
H_{jj}\beta_j+
\sum_{k\ne j}H_{jk}\beta_k-b_j=0.
$$

Suy ra nghiệm cập nhật:

$$
\boxed{
\beta_j=
\frac{b_j-\sum_{k\ne j}H_{jk}\beta_k}{H_{jj}}
}
$$

Sau mỗi tọa độ, dùng giá trị mới ngay cho các bước tiếp theo. Đây là một dạng cập nhật Gauss–Seidel trên hệ phương trình tối ưu.

Nếu \(H_{jj}=0\), không thể dùng công thức chia trên; cần xét riêng bài toán con và cấu trúc của H. Với ma trận Hessian suy biến, nghiệm có thể không duy nhất.

## 4. Coordinate descent cho Lasso

Lasso là ví dụ kinh điển vì L1 regularization tạo nghiệm cập nhật từng hệ số bằng phép soft-thresholding.

Với ma trận đặc trưng \(X\in\mathbb R^{n\times p}\), vector mục tiêu y và hệ số \(\lambda\ge0\), hàm mục tiêu:

$$
\boxed{
J(\boldsymbol\beta)=
\frac{1}{2n}\|y-X\boldsymbol\beta\|_2^2
+\lambda\|\boldsymbol\beta\|_1
}
$$

Trong đó:

- \(n\): số mẫu.
- \(p\): số đặc trưng.
- \(\beta_j\): hệ số của đặc trưng j.
- \(\lambda\): cường độ L1 regularization.

L1 penalty có thể đưa một số hệ số về đúng 0, tạo mô hình thưa (sparse model). Điều này hữu ích khi có nhiều đặc trưng và ta muốn chọn một tập nhỏ hơn để dự đoán.

### 4.1. Giữ các hệ số khác cố định

Khi cập nhật hệ số j, định nghĩa residual loại trừ đóng góp của cột j:

$$
r_j=y-\sum_{k\ne j}x_k\beta_k.
$$

Khi đó bài toán con theo hệ số \(b=\beta_j\):

$$
\min_b
\frac{1}{2n}\|r_j-x_jb\|_2^2
+\lambda|b|.
$$

Đặt:

$$
z_j=\frac{x_j^\top x_j}{n},
\qquad
\rho_j=\frac{x_j^\top r_j}{n}.
$$

Bỏ các hạng không phụ thuộc b, bài toán con tương đương:

$$
\min_b
\frac12z_jb^2-\rho_jb+\lambda|b|.
$$

### 4.2. Soft-thresholding

Định nghĩa toán tử soft-thresholding:

$$
\boxed{
S(\rho,\lambda)
=\operatorname{sign}(\rho)
\max(|\rho|-\lambda,0)
}
$$

Nghiệm của bài toán con Lasso là:

$$
\boxed{
\beta_j\leftarrow
\frac{S(\rho_j,\lambda)}{z_j}
}
$$

khi \(z_j>0\).

Ý nghĩa:

- Nếu \(|\rho_j|\le\lambda\), hệ số mới bằng 0.
- Nếu \(\rho_j>\lambda\), hệ số mới dương và bằng \((\rho_j-\lambda)/z_j\).
- Nếu \(\rho_j<-\lambda\), hệ số mới âm và bằng \((\rho_j+\lambda)/z_j\).

L1 penalty kéo các hệ số nhỏ về đúng 0. Đây là lý do coordinate descent rất phù hợp với Lasso: mỗi bước có nghiệm cập nhật đơn giản.

### 4.3. Intercept

Thông thường intercept không bị phạt L1. Ta có thể:

- Trừ trung bình từng cột của X và trung bình của y trước khi tối ưu, rồi khôi phục intercept sau.
- Hoặc cập nhật intercept riêng bằng trung bình residual.

Không nên phạt intercept như các hệ số đặc trưng nếu mô hình được định nghĩa theo cách thông thường.

## 5. Ví dụ tính tay một sweep Lasso

Giả sử hai cột đặc trưng đã được center, chuẩn hóa và trực giao:

$$
\frac{x_1^\top x_1}{n}
=\frac{x_2^\top x_2}{n}=1,
\qquad
\frac{x_1^\top x_2}{n}=0.
$$

Giả sử tương quan với y:

$$
\frac{x_1^\top y}{n}=2,0,
\qquad
\frac{x_2^\top y}{n}=0,6.
$$

Chọn \(\lambda=0,5\), khởi tạo \(\beta_1=\beta_2=0\).

### 5.1. Cập nhật hệ số thứ nhất

Vì \(\beta_2=0\):

$$
\rho_1=\frac{x_1^\top y}{n}=2,0,
\qquad z_1=1.
$$

Do đó:

$$
\beta_1=
\frac{S(2,0;0,5)}{1}
=2,0-0,5=1,5.
$$

### 5.2. Cập nhật hệ số thứ hai

Hai cột trực giao nên cập nhật \(\beta_1\) không làm thay đổi tương quan còn lại:

$$
\rho_2=\frac{x_2^\top y}{n}=0,6,
\qquad z_2=1.
$$

Suy ra:

$$
\beta_2=S(0,6;0,5)=0,1.
$$

Sau một sweep:

| Hệ số | Tương quan \(\rho_j\) | Soft-threshold | Hệ số mới |
| --- | ---: | ---: | ---: |
| \(\beta_1\) | 2,0 | 1,5 | 1,5 |
| \(\beta_2\) | 0,6 | 0,1 | 0,1 |

Nếu tương quan thứ hai chỉ là 0,4 thì \(|\rho_2|\le0,5\), nên \(\beta_2\) sẽ bằng 0. Ví dụ này cho thấy L1 penalty loại bỏ những hệ số có tín hiệu chưa đủ lớn so với ngưỡng lambda.

## 6. Elastic Net: kết hợp L1 và L2

Elastic Net kết hợp khả năng tạo sparsity của L1 và khả năng co nhỏ hệ số của L2:

$$
J(\boldsymbol\beta)=
\frac{1}{2n}\|y-X\boldsymbol\beta\|_2^2
+\lambda_1\|\boldsymbol\beta\|_1
+\frac{\lambda_2}{2}\|\boldsymbol\beta\|_2^2.
$$

Với tọa độ j, bài toán con trở thành:

$$
\min_b
\frac12z_jb^2-\rho_jb
+\lambda_1|b|
+\frac{\lambda_2}{2}b^2.
$$

Nghiệm cập nhật:

$$
\boxed{
\beta_j\leftarrow
\frac{S(\rho_j,\lambda_1)}{z_j+\lambda_2}
}
$$

L1 tạo hệ số bằng 0; L2 làm mẫu số lớn hơn và co nhỏ các hệ số còn lại. Elastic Net thường hữu ích khi các đặc trưng tương quan mạnh, vì L2 có thể giúp phân phối trọng số ổn định hơn so với Lasso thuần.

## 7. Chọn tọa độ nào để cập nhật?

Không bắt buộc phải cập nhật theo thứ tự cố định. Có một số chiến lược phổ biến:

### 7.1. Cyclic coordinate descent

Đi lần lượt qua các tọa độ theo một thứ tự cố định. Cách này dễ triển khai, dễ tái lập và thường hiệu quả với bài toán Lasso.

### 7.2. Random coordinate descent

Chọn ngẫu nhiên một tọa độ ở mỗi bước. Cách này có thể hữu ích trong phân tích hội tụ ngẫu nhiên hoặc khi thứ tự cố định tạo ra hành vi không thuận lợi.

### 7.3. Greedy hoặc Gauss–Southwell selection

Chọn tọa độ có mức cải thiện dự kiến lớn nhất, chẳng hạn dựa trên độ lớn gradient từng tọa độ hoặc mức giảm objective. Cách này có thể giảm số bước nhưng tốn chi phí tính điểm cho các tọa độ.

### 7.4. Cập nhật theo block

Khi một nhóm tham số có liên hệ chặt chẽ, cập nhật cả block có thể hiệu quả hơn cập nhật từng phần tử. Tuy nhiên, bài toán con theo block phải đủ rẻ để giải.

## 8. Residual update giúp tăng tốc

Nếu mỗi lần cập nhật một hệ số ta tính lại toàn bộ \(r_j\) từ X và beta, chi phí có thể lớn. Thay vào đó, duy trì residual hiện tại:

$$
r=y-X\boldsymbol\beta.
$$

Khi cập nhật hệ số j từ giá trị cũ \(\beta_j^{old}\) sang \(\beta_j^{new}\):

1. Cộng lại phần đóng góp cũ: \(r\leftarrow r+x_j\beta_j^{old}\).
2. Tính \(\rho_j=x_j^\top r/n\).
3. Tính hệ số mới bằng soft-thresholding.
4. Trừ phần đóng góp mới: \(r\leftarrow r-x_j\beta_j^{new}\).

Nhờ đó residual luôn phản ánh các hệ số hiện tại. Với dữ liệu thưa, chỉ cần xử lý các phần tử khác 0 trong cột j.

Một sweep trên dữ liệu dense thường có chi phí tỷ lệ với số phần tử của X, tức \(O(np)\), nếu residual được cập nhật hiệu quả. Việc tính lại residual từ đầu cho từng tọa độ có thể tốn gần \(O(np^2)\).

## 9. Cài đặt coordinate descent cho Lasso bằng NumPy

Ví dụ sau dùng squared error và L1 penalty. Hàm tự center và scale đặc trưng dựa trên dữ liệu train, giữ intercept không bị phạt, rồi cập nhật residual theo từng tọa độ.

Lưu ý: lambda trong code áp dụng cho hệ số của đặc trưng đã chuẩn hóa. Vì vậy cần dùng cùng quy trình scale khi diễn giải và so sánh các mô hình.

### 9.1. Hàm soft-thresholding và huấn luyện

~~~python
import numpy as np


def soft_threshold(value, threshold):
    return np.sign(value) * max(
        abs(value) - threshold,
        0.0,
    )


def coordinate_descent_lasso(
    X,
    y,
    lam=0.1,
    max_iter=1000,
    tol=1e-6,
):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float).reshape(-1)

    n, p = X.shape
    if len(y) != n:
        raise ValueError("X và y phải có cùng số mẫu")
    if lam < 0:
        raise ValueError("lam phải không âm")

    # Center và scale chỉ dựa trên tập train.
    x_mean = X.mean(axis=0)
    x_scale = X.std(axis=0)
    x_scale[x_scale == 0] = 1.0
    Xs = (X - x_mean) / x_scale

    y_mean = y.mean()
    yc = y - y_mean

    beta = np.zeros(p)
    residual = yc.copy()
    col_norm = np.sum(Xs * Xs, axis=0) / n
    history = []

    for iteration in range(max_iter):
        max_change = 0.0

        for j in range(p):
            old_beta = beta[j]

            # Bỏ đóng góp cũ của tọa độ j khỏi residual.
            residual += Xs[:, j] * old_beta

            z_j = col_norm[j]
            if z_j > 0:
                rho_j = Xs[:, j] @ residual / n
                new_beta = soft_threshold(rho_j, lam) / z_j
            else:
                # Cột hằng sau khi center không mang thông tin.
                new_beta = 0.0

            beta[j] = new_beta

            # Cập nhật residual với hệ số mới.
            residual -= Xs[:, j] * new_beta
            max_change = max(
                max_change,
                abs(new_beta - old_beta),
            )

        objective = (
            residual @ residual / (2 * n)
            + lam * np.abs(beta).sum()
        )
        history.append(objective)

        if max_change < tol:
            break

    # Đổi hệ số về thang đo ban đầu.
    coef = beta / x_scale
    intercept = y_mean - x_mean @ coef

    return intercept, coef, history
~~~

### 9.2. Huấn luyện và dự đoán

~~~python
# X_train có shape (n_samples, n_features)
# y_train có shape (n_samples,)
intercept, coef, history = coordinate_descent_lasso(
    X_train,
    y_train,
    lam=0.05,
    max_iter=2000,
    tol=1e-7,
)

y_pred = intercept + X_test @ coef

print("Intercept:", intercept)
print("Coefficients:", coef)
print("Final objective:", history[-1])
print("Number of sweeps:", len(history))
~~~

Trong ví dụ này, X_test chỉ được dùng để dự đoán sau khi đã fit. Không tính mean hoặc scale từ test. Nếu cần chọn lambda, hãy dùng validation hoặc cross-validation và fit lại bộ tiền xử lý bên trong từng fold để tránh data leakage.

### 9.3. Đọc kết quả

- Hệ số bằng 0 cho biết đặc trưng không được mô hình giữ lại ở mức lambda đang chọn.
- Lambda lớn thường tạo mô hình thưa hơn nhưng có thể làm tăng bias.
- Lambda nhỏ giữ nhiều đặc trưng hơn và có thể giảm bias nhưng tăng nguy cơ overfitting.
- Objective trong history nên giảm hoặc không tăng đáng kể với cập nhật chính xác cho bài toán lồi này; dao động bất thường gợi ý lỗi cập nhật hoặc tính toán.

Code trên minh họa thuật toán cơ bản. Với dữ liệu lớn, nên cân nhắc solver tối ưu hóa sparse, regularization path, warm start và kiểm tra hội tụ bằng tiêu chí phù hợp.

## 10. Khi nào coordinate descent phù hợp?

Coordinate descent đặc biệt phù hợp khi:

- Số tham số có thể chia thành các tọa độ hoặc block rõ ràng.
- Bài toán con theo một tọa độ có nghiệm đóng hoặc giải nhanh.
- Hàm mục tiêu có cấu trúc lồi hoặc có điều kiện hội tụ đã biết.
- Dữ liệu thưa, hoặc cập nhật một tọa độ chỉ cần truy cập một phần nhỏ dữ liệu.
- Regularization như L1 tạo nghiệm thưa và có thể xử lý bằng proximal/soft-thresholding.

Một số ứng dụng:

- Lasso và Elastic Net.
- Logistic regression có regularization trong các solver dùng coordinate-wise optimization hoặc proximal coordinate descent.
- Linear SVM ở dạng đối ngẫu, nơi các biến đối ngẫu có ràng buộc đơn giản.
- Matrix factorization và một số bài toán tối ưu luân phiên theo block.

Không nên chọn coordinate descent chỉ vì số tham số nhiều. Nếu mỗi bài toán con khó giải, các tọa độ phụ thuộc mạnh hoặc cập nhật từng phần không đem lại lợi thế, gradient-based method có thể phù hợp hơn.

## 11. So sánh với gradient descent và proximal gradient

| Tiêu chí | Coordinate descent | Gradient descent | Proximal gradient |
| --- | --- | --- | --- |
| Đơn vị cập nhật | Một tọa độ hoặc block | Toàn bộ vector | Toàn bộ vector qua gradient và proximal operator |
| Bài toán con | Tối ưu theo tọa độ | Bước theo gradient | Bước gradient cho phần trơn, proximal cho phần không trơn |
| L1 penalty | Có thể giải bằng soft-thresholding theo tọa độ | Gradient thường không xử lý trực tiếp điểm gãy | Soft-thresholding toàn vector |
| Lợi thế | Khai thác cấu trúc theo biến, dữ liệu thưa | Đơn giản, vector hóa tốt | Phù hợp objective gồm phần trơn và regularizer không trơn |
| Hạn chế | Tọa độ tương quan có thể làm hội tụ chậm | Cần chọn learning rate | Cần chọn step size và proximal operator |

Với Lasso, proximal gradient dùng:

$$
\boldsymbol\beta^{(k+1)}
=S_{\eta\lambda}\left(
\boldsymbol\beta^{(k)}
-\eta\nabla L(\boldsymbol\beta^{(k)})
\right),
$$

trong đó S được áp dụng theo từng phần tử. Coordinate descent cũng dùng soft-thresholding, nhưng giải bài toán con theo từng hệ số trong khi các hệ số còn lại đã được cập nhật.

## 12. Chuẩn hóa đặc trưng và tương quan giữa biến

### 12.1. Vì sao cần scale?

Nếu một cột đặc trưng có norm lớn hơn nhiều cột khác, giá trị \(z_j=x_j^\top x_j/n\) và thang hệ số sẽ khác đáng kể. L1 penalty tác động lên hệ số, nên các biến có thang đo khác nhau có thể chịu mức regularization không đồng đều về mặt tác động dự đoán.

Chuẩn hóa đặc trưng thường giúp lambda có ý nghĩa đồng đều hơn giữa các biến. Tuy nhiên, nếu thang đo mang ý nghĩa nghiệp vụ, cần cân nhắc cách scale và diễn giải hệ số.

### 12.2. Đặc trưng tương quan mạnh

Khi hai cột X gần như trùng thông tin, cập nhật một hệ số có thể làm residual và tương quan của hệ số kia thay đổi mạnh. Thuật toán vẫn có thể hội tụ trong bài toán lồi phù hợp, nhưng tiến trình có thể chậm và hệ số được chọn có thể nhạy với dữ liệu.

Elastic Net thường ổn định hơn Lasso thuần trong nhóm đặc trưng tương quan vì có thêm L2 penalty. Có thể kiểm tra ma trận tương quan, condition number và độ ổn định của tập đặc trưng qua các fold.

### 12.3. Cột hằng và dữ liệu thiếu

Cột có phương sai bằng 0 không cung cấp thông tin phân biệt mẫu sau khi center. Cần bỏ cột hoặc xử lý rõ ràng để tránh chia cho \(z_j=0\). Dữ liệu thiếu phải được xử lý trong pipeline tiền xử lý trước khi tính tương quan và cập nhật.

## 13. Hội tụ và giới hạn

### 13.1. Bài toán lồi

Với Lasso squared-error, objective là lồi nhưng không khả vi tại các hệ số bằng 0. Coordinate descent có thể tối ưu từng bài toán con bằng nghiệm soft-thresholding. Dưới các điều kiện chuẩn về objective và cách cập nhật, thuật toán hội tụ tới nghiệm tối ưu; nghiệm hệ số có thể không duy nhất nếu ma trận đặc trưng suy biến hoặc có cột phụ thuộc tuyến tính.

Không nên đồng nhất “objective không đổi trong vài vòng” với bằng chứng tuyệt đối rằng mọi hệ số đã hội tụ. Cần chọn tolerance, theo dõi objective và nếu cần kiểm tra điều kiện tối ưu/KKT.

### 13.2. Bài toán không lồi

Với objective không lồi, tối ưu từng tọa độ có thể dừng ở một điểm dừng theo tọa độ hoặc nghiệm cục bộ. Kết quả có thể phụ thuộc khởi tạo và thứ tự cập nhật. Không có bảo đảm chung rằng nghiệm tìm được là tối ưu toàn cục.

### 13.3. Tọa độ phụ thuộc mạnh

Nếu các tọa độ tương tác mạnh, cập nhật từng biến có thể tiến chậm theo một rãnh hẹp của objective. Block coordinate descent, preconditioning hoặc gradient-based methods có thể hiệu quả hơn.

### 13.4. Chi phí đánh giá tọa độ

Nếu mỗi bước phải quét toàn bộ dữ liệu để tính bài toán con, lợi thế của coordinate descent có thể biến mất. Residual caching, sparse representation và cập nhật theo block giúp giảm chi phí.

### 13.5. Chọn lambda và đánh giá tổng quát hóa

Lambda quyết định mức sparsity và bias-variance tradeoff. Không chọn lambda theo tập test. Dùng validation/cross-validation, sau đó báo hiệu năng trên test một lần với pipeline đã khóa. Nếu dữ liệu có nhóm hoặc thời gian, chia fold theo đúng cấu trúc đó.

## 14. Quy trình áp dụng coordinate descent

1. **Xác định objective:** tách loss, regularization và các ràng buộc.
2. **Kiểm tra cấu trúc:** xem có thể giải nhanh bài toán con theo từng tọa độ hoặc block không.
3. **Chuẩn bị dữ liệu:** xử lý thiếu, center/scale và giữ pipeline tiền xử lý trong train fold.
4. **Chọn thứ tự cập nhật:** cyclic, random hoặc greedy; ghi rõ cách chọn.
5. **Thiết kế cập nhật:** suy ra nghiệm một chiều hoặc chọn solver cho bài toán con.
6. **Duy trì trạng thái phụ:** residual, gradient từng tọa độ hoặc thống kê cần thiết để tránh tính lại.
7. **Đặt tiêu chí dừng:** tolerance, thay đổi objective, số sweep tối đa hoặc điều kiện tối ưu.
8. **Chọn siêu tham số:** lambda và các tham số khác trên validation.
9. **Đánh giá:** so sánh với baseline và gradient/proximal solver trên cùng split.
10. **Phân tích:** kiểm tra hệ số bằng 0, độ ổn định qua fold, tốc độ hội tụ và lỗi dự đoán.

### 14.1. Checklist trước khi kết luận

- Objective và regularization đã được viết rõ?
- Bài toán con theo tọa độ có nghiệm chính xác hoặc solver đáng tin cậy?
- Intercept có bị phạt nhầm không?
- Các đặc trưng đã được scale phù hợp?
- Cột hằng hoặc cột thiếu dữ liệu đã được xử lý?
- Residual có được cập nhật đúng dấu khi thay hệ số?
- Tiêu chí dừng có được kiểm tra cùng objective?
- Lambda được chọn trên validation, không phải test?
- Đã kiểm tra ảnh hưởng của các đặc trưng tương quan?
- Có so sánh thời gian và chất lượng với solver khác?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Nguyên lý.** Coordinate descent khác gradient descent ở đơn vị cập nhật tham số như thế nào?

**Bài 2 — Hàm bậc hai.** Với \(H_{jj}=2\), \(b_j=5\) và \(\sum_{k\ne j}H_{jk}\beta_k=1\), tính giá trị mới của \(\beta_j\).

**Bài 3 — Soft-thresholding.** Tính \(S(2,0;0,5)\), \(S(0,4;0,5)\) và \(S(-1,2;0,5)\).

**Bài 4 — Lasso.** Cho \(z_j=2\), \(\rho_j=1,5\), \(\lambda=0,5\). Tính hệ số mới.

**Bài 5 — Một sweep.** Trong ví dụ hai đặc trưng trực giao, với lambda = 0,5 và các tương quan lần lượt 2,0 và 0,6, tính \(\beta_1,\beta_2\) sau một sweep.

**Bài 6 — Elastic Net.** Với \(z_j=1\), \(\rho_j=2\), \(\lambda_1=0,5\), \(\lambda_2=0,5\), tính hệ số cập nhật.

**Bài 7 — Residual.** Khi hệ số \(\beta_j\) đổi từ giá trị cũ sang giá trị mới, vì sao phải cộng đóng góp cũ rồi trừ đóng góp mới khỏi residual?

**Bài 8 — Chuẩn hóa.** Vì sao cần cân nhắc scale đặc trưng trước khi dùng L1 regularization?

**Bài 9 — Giới hạn.** Nêu một tình huống coordinate descent có thể hội tụ chậm hoặc không có bảo đảm tìm nghiệm toàn cục.

### Tự đối chiếu đáp án

1. Gradient descent thường cập nhật nhiều hoặc toàn bộ tham số theo gradient; coordinate descent tối ưu một tọa độ hoặc một block trong khi giữ các phần còn lại cố định.
2. \(\beta_j=(5-1)/2=2\).
3. \(S(2,0;0,5)=1,5\); \(S(0,4;0,5)=0\); \(S(-1,2;0,5)=-0,7\).
4. \(S(1,5;0,5)=1,0\), nên \(\beta_j=1,0/2=0,5\).
5. Vì hai cột trực giao và \(z_1=z_2=1\), \(\beta_1=1,5\), \(\beta_2=0,1\).
6. \(S(2;0,5)=1,5\); mẫu số \(z_j+\lambda_2=1,5\), nên hệ số mới bằng 1.
7. Residual được định nghĩa là \(y-X\beta\). Cộng \(x_j\beta_j^{old}\) loại đóng góp cũ ra khỏi residual; trừ \(x_j\beta_j^{new}\) đưa đóng góp mới vào. Nếu sai dấu, residual không còn khớp với vector hệ số hiện tại.
8. L1 phạt trực tiếp độ lớn hệ số. Nếu các cột có thang đo rất khác nhau, cùng một lambda có thể tác động không đồng đều lên mức thay đổi dự đoán của từng biến.
9. Các tọa độ tương quan mạnh có thể làm cập nhật zig-zag và chậm; với objective không lồi, thuật toán có thể dừng ở nghiệm cục bộ hoặc điểm dừng theo tọa độ thay vì nghiệm toàn cục.

## Ghi nhớ

Coordinate descent tối ưu objective bằng cách lần lượt giải bài toán con theo từng tọa độ hoặc block, giữ các tham số còn lại cố định. Với Lasso, mỗi hệ số có cập nhật đóng bằng soft-thresholding; residual update giúp giảm chi phí của một sweep. Elastic Net thêm L2 penalty vào mẫu số cập nhật. Phương pháp phù hợp khi objective có cấu trúc theo tọa độ, dữ liệu thưa hoặc bài toán con rẻ. Cần scale đặc trưng, xử lý intercept và cột hằng đúng cách, theo dõi hội tụ và chọn lambda trên validation. Với tọa độ tương quan mạnh hoặc objective không lồi, tốc độ và nghiệm cuối có thể phụ thuộc thứ tự cập nhật và khởi tạo.
