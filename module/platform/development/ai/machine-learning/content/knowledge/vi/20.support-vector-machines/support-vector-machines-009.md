# Giới hạn huấn luyện kernel SVM khi số lượng mẫu tăng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao kernel SVM có thể tốn thời gian và bộ nhớ khi số mẫu huấn luyện tăng, kể cả khi số chiều đặc trưng không đổi.
2. Mô tả vai trò của ma trận kernel \(n\times n\), quá trình tối ưu bài toán dual và các yếu tố ảnh hưởng đến thời gian hội tụ.
3. Phân biệt chi phí huấn luyện với chi phí dự đoán; giải thích vì sao số support vector lớn làm mô hình chậm và nặng hơn khi phục vụ.
4. Ước lượng sơ bộ bộ nhớ của ma trận kernel và nhận diện khi nào cách tiếp cận kernel đầy đủ không còn phù hợp.
5. Chọn giữa SVC dùng kernel, LinearSVC, SGDClassifier và các phương pháp xấp xỉ kernel như Nyström hoặc Random Fourier Features.
6. Thiết kế thử nghiệm theo quy mô dữ liệu, đo thời gian/bộ nhớ, kiểm tra số support vector và đánh giá chất lượng trên cùng cách chia dữ liệu.
7. Đặt tiền xử lý, chọn kernel và tuning trong pipeline/cross-validation để tránh data leakage và chi phí tìm kiếm siêu tham số không cần thiết.

Bài thuộc chương **Máy vector hỗ trợ** của module **AI_MACHINE_LEARNING**. Kernel SVM có thể mô hình hóa ranh giới phi tuyến bằng cách tính độ tương đồng giữa các mẫu trong một không gian đặc trưng ngầm. Cách làm này mạnh với dữ liệu vừa và có cấu trúc phù hợp, nhưng chi phí tăng nhanh khi số mẫu lớn. Hiểu giới hạn về thời gian, bộ nhớ, số support vector và chi phí phục vụ giúp ta chọn đúng biến thể SVM hoặc phương pháp xấp xỉ.

## 1. Ôn lại kernel SVM

Với bài toán phân loại nhị phân, SVM tuyến tính tìm siêu phẳng:

\[
f(x)=w^\top x+b.
\]

Soft-margin SVM cân bằng độ rộng biên và lỗi phân loại:

\[
\min_{w,b,\xi}\quad
\frac{1}{2}\lVert w\rVert^2+C\sum_{i=1}^{n}\xi_i
\]

với:

\[
y_i(w^\top x_i+b)\ge 1-\xi_i,\qquad \xi_i\ge0.
\]

Kernel SVM thay tích vô hướng \(x_i^\top x_j\) bằng kernel:

\[
K(x_i,x_j)=\langle\phi(x_i),\phi(x_j)\rangle.
\]

Ta không cần tạo tường minh vector \(\phi(x)\) trong không gian có thể rất lớn; thay vào đó tính độ tương đồng trực tiếp qua \(K\).

Một kernel phổ biến là RBF:

\[
\boxed{K(x_i,x_j)=
\exp\left(-\gamma\lVert x_i-x_j\rVert^2\right).}
\]

Hàm quyết định của kernel SVM có dạng:

\[
f(x)=\sum_{i\in SV}\alpha_i y_iK(x_i,x)+b,
\]

trong đó \(SV\) là tập support vector, \(\alpha_i\) là hệ số dual và \(y_i\in\{-1,+1\}\).

Kernel cho phép tạo ranh giới phi tuyến mà không cần tự thiết kế mọi tương tác đặc trưng. Đổi lại, thuật toán phải xét quan hệ giữa nhiều cặp mẫu huấn luyện.

## 2. Vì sao số mẫu làm chi phí tăng nhanh?

Gọi \(n\) là số mẫu và \(d\) là số đặc trưng. Ma trận Gram/kernel có dạng:

\[
\mathbf K=
\begin{bmatrix}
K(x_1,x_1)&\cdots&K(x_1,x_n)\\
\vdots&\ddots&\vdots\\
K(x_n,x_1)&\cdots&K(x_n,x_n)
\end{bmatrix}
\in\mathbb R^{n\times n}.
\]

Mỗi phần tử biểu diễn độ tương đồng của một cặp mẫu. Có \(n^2\) phần tử, hoặc \(n(n-1)/2\) cặp khác nhau nếu tận dụng tính đối xứng.

### Bộ nhớ tăng theo bình phương số mẫu

Nếu lưu ma trận kernel đầy đủ bằng số thực 64-bit, mỗi phần tử chiếm 8 byte:

\[
M\approx 8n^2\text{ byte}.
\]

| Số mẫu \(n\) | Số phần tử \(n^2\) | Bộ nhớ ma trận đầy đủ (xấp xỉ) |
|---:|---:|---:|
| 1.000 | 1 triệu | 8 MB |
| 10.000 | 100 triệu | 0,8 GB |
| 25.000 | 625 triệu | 5 GB |
| 50.000 | 2,5 tỷ | 20 GB |
| 100.000 | 10 tỷ | 80 GB |

Đây chỉ là bộ nhớ của **một ma trận dense**. Chưa tính dữ liệu đầu vào, nhãn, chỉ số, cache, bản sao tạm thời, cấu trúc tối ưu, mô hình và bộ nhớ của tiến trình khác. Các con số dùng đơn vị thập phân để dễ ước lượng; GB và GiB có thể khác nhau khi đo trên hệ thống.

Một điểm quan trọng: không phải mọi triển khai SVC đều giữ toàn bộ ma trận kernel \(n\times n\) trong RAM cùng lúc. LIBSVM sử dụng cơ chế cache các hàng kernel; tham số `cache_size` của scikit-learn điều khiển dung lượng cache theo MB. Tuy vậy, số cặp cần đánh giá và khối lượng tính toán vẫn tăng mạnh theo \(n\), và cache nhỏ có thể khiến các giá trị phải tính lại nhiều lần.

### Thời gian tính kernel

Nếu mỗi lần tính kernel cần duyệt \(d\) đặc trưng, việc tạo hoặc truy cập các giá trị kernel cho mọi cặp có chi phí sơ bộ:

\[
O(n^2d).
\]

Đây là chi phí tính tương đồng cặp ở quy mô đầy đủ, không phải công thức thời gian chính xác cho mọi solver. Thời gian huấn luyện còn phụ thuộc:

- Số vòng lặp và cách solver phân rã bài toán.
- Cấu trúc dữ liệu, mật độ/độ thưa của ma trận đặc trưng.
- Kernel, giá trị \(C\), \(\gamma\), mức chồng lấn giữa hai lớp.
- Số support vector và độ khó của bài toán.
- Cache, phần cứng và cách triển khai.

Trong thực tế, thời gian của kernel SVM thường được mô tả là ít nhất tăng bậc hai theo số mẫu trong nhiều tình huống và có thể tệ hơn đáng kể khi tối ưu khó. Không nên coi một công thức \(O(n^3)\) cố định là thời gian của mọi lần fit; tốc độ thực tế cần được đo trên dữ liệu đại diện.

## 3. Ví dụ tăng gấp đôi số mẫu

Nếu số mẫu tăng từ \(n\) lên \(2n\):

- Số phần tử ma trận kernel tăng từ \(n^2\) lên \(4n^2\): gấp **4 lần**.
- Số cặp mẫu cần xét cũng tăng xấp xỉ 4 lần.
- Nếu mỗi lần tính kernel có chi phí không đổi theo \(n\), khối lượng tính kernel cặp cũng tăng xấp xỉ 4 lần.
- Thời gian solver có thể tăng ít hơn hoặc nhiều hơn tùy dữ liệu và hội tụ; không thể suy ra chính xác chỉ từ số mẫu.

| \(n\) | \(n^2\) tương đối | Bộ nhớ dense tương đối |
|---:|---:|---:|
| 5.000 | 1 | 1 |
| 10.000 | 4 | 4 |
| 20.000 | 16 | 16 |
| 40.000 | 64 | 64 |

Vì vậy, một mô hình kernel SVM fit tốt trên 5.000 mẫu chưa chắc có thể mở rộng lên 40.000 mẫu với cùng cấu hình phần cứng. Số mẫu tăng 8 lần có thể làm lượng lưu trữ ma trận kernel tăng 64 lần.

## 4. Bài toán dual và vai trò của support vector

Trong kernel SVM, nghiệm có thể biểu diễn qua các hệ số \(\alpha_i\). Chỉ những mẫu có \(\alpha_i>0\) mới đóng góp vào hàm quyết định; chúng là support vector.

Điều này giúp biểu diễn mô hình gọn hơn so với lưu mọi mẫu **nếu số support vector nhỏ**. Nhưng với dữ liệu phức tạp, nhiễu hoặc hai lớp chồng lấn nhiều, số support vector có thể chiếm tỷ lệ lớn, thậm chí gần số mẫu huấn luyện.

### Số support vector ảnh hưởng dự đoán

Với một điểm mới \(x\):

\[
f(x)=\sum_{i=1}^{n_{SV}}\alpha_i y_iK(x_i,x)+b.
\]

Để dự đoán một mẫu, mô hình phải tính kernel giữa mẫu mới với các support vector. Nếu có \(n_{SV}\) support vector, chi phí suy luận kernel thường tăng theo \(n_{SV}\) và chi phí tính một kernel.

Với RBF kernel trên vector d chiều, một dự đoán có chi phí gần \(O(n_{SV}d)\) cho phần tính khoảng cách, ngoài overhead. Khi phục vụ hàng triệu yêu cầu, số support vector lớn có thể gây:

- Latency cao hơn.
- Bộ nhớ mô hình lớn hơn vì phải lưu support vector.
- Chi phí CPU tăng theo lưu lượng.
- Khó đáp ứng giới hạn tài nguyên trong thiết bị biên hoặc API thời gian thực.

### Điều gì làm số support vector tăng?

- Dữ liệu có nhiều điểm nằm gần biên quyết định.
- Hai lớp chồng lấn mạnh hoặc có nhiều nhiễu.
- Kernel và \(\gamma\) tạo ranh giới phức tạp.
- Tham số \(C\) và cấu trúc dữ liệu dẫn đến nghiệm cần nhiều điểm hỗ trợ.
- Có nhiều nhóm nhỏ hoặc nhiều trường hợp biên.

Không có quy tắc rằng tăng \(C\) hoặc tăng \(\gamma\) luôn làm số support vector tăng/giảm theo một chiều cố định trên mọi bộ dữ liệu. Hãy đo `n_support_` sau khi fit và theo dõi cùng chất lượng dự đoán.

## 5. Kernel SVM trong phân loại đa lớp

SVC của scikit-learn sử dụng chiến lược **one-vs-one (OvO)** để huấn luyện bộ phân loại nhị phân cho từng cặp lớp. Với \(K\) lớp, số bộ phân loại cặp là:

\[
\boxed{\frac{K(K-1)}{2}.}
\]

Ví dụ:

| Số lớp \(K\) | Số bộ phân loại OvO |
|---:|---:|
| 2 | 1 |
| 3 | 3 |
| 5 | 10 |
| 10 | 45 |
| 20 | 190 |

Mỗi bộ phân loại được huấn luyện trên các mẫu thuộc hai lớp tương ứng. Khi số lớp tăng, số bài toán con cũng tăng, làm chi phí huấn luyện và lưu trữ mô hình tăng thêm.

Tham số `decision_function_shape="ovr"` trong SVC chỉ thay đổi hình dạng điểm số trả về cho người dùng; thuật toán huấn luyện bên trong vẫn dựa trên OvO. Nếu số lớp rất lớn, cần cân nhắc cấu trúc phân loại khác hoặc mô hình tuyến tính có hỗ trợ đa lớp hiệu quả hơn.

## 6. Các yếu tố khác ảnh hưởng đến thời gian kernel SVM

### Kernel và siêu tham số

- **Linear kernel:** \(K(x,z)=x^\top z\). Khi mục tiêu tuyến tính, thường không cần kernel phi tuyến.
- **RBF:** \(K(x,z)=\exp(-\gamma\lVert x-z\rVert^2)\). Linh hoạt nhưng cần chọn \(\gamma\).
- **Polynomial:** có thể tạo tương tác bậc cao, tính kernel và tối ưu có thể khó hơn.
- **Sigmoid:** ít phổ biến hơn trong nhiều ứng dụng hiện đại; cần kiểm tra điều kiện và chất lượng thực nghiệm.

`C` điều khiển mức phạt vi phạm margin; `gamma` điều khiển phạm vi ảnh hưởng của RBF. Các giá trị này tác động đến hình dạng biên, số support vector và độ khó tối ưu. Không nên chọn chúng chỉ bằng một grid lớn trên toàn bộ dữ liệu.

### Scale đặc trưng

Kernel dựa trên tích vô hướng hoặc khoảng cách nên đặc trưng có thang đo lớn có thể chi phối kết quả. Với RBF, nếu một đặc trưng đo bằng nghìn đơn vị còn đặc trưng khác nằm trong [0,1], khoảng cách Euclidean có thể chủ yếu phản ánh đặc trưng thứ nhất.

Thường cần chuẩn hóa/scale đặc trưng trong pipeline. Scaler phải được fit trên train của từng fold, không fit trước trên toàn bộ dữ liệu.

### Mật độ và số chiều đặc trưng

- Dữ liệu dense với \(d\) lớn làm mỗi lần tính kernel tốn kém.
- Dữ liệu sparse như TF-IDF có thể có hàng trăm nghìn chiều nhưng rất ít giá trị khác 0; cách tính sparse-aware có thể tận dụng cấu trúc này.
- Với văn bản, LinearSVC thường là baseline mạnh và tiết kiệm hơn RBF SVC.
- Số chiều cao không đồng nghĩa tự động phải dùng kernel; cần đánh giá tín hiệu tuyến tính trước.

### Tuning và cross-validation

Nếu fit \(M\) cấu hình trên \(F\) fold, số lần huấn luyện có thể gần \(M\times F\), chưa kể refit. Với kernel SVM, grid search lớn dễ trở thành phần chi phí chính.

Nên:

1. Dùng một baseline tuyến tính trước.
2. Chọn một số ít kernel/giá trị tham số có cơ sở.
3. Dùng randomized search hoặc coarse-to-fine search.
4. Dùng tập con đại diện để sàng lọc cấu hình nếu cần.
5. Chỉ chạy tuning đầy đủ trên tập train và đánh giá test cuối một lần.

## 7. Khi nào kernel SVM không còn là lựa chọn phù hợp?

Không có ngưỡng số mẫu phổ quát. Kernel SVM có thể phù hợp với hàng chục nghìn mẫu trên một máy đủ tài nguyên, nhưng có thể không phù hợp ngay ở quy mô thấp hơn nếu dữ liệu dày, nhiều chiều, nhiều lớp hoặc số support vector rất lớn.

Các dấu hiệu nên xem xét giải pháp khác:

- Fit không hoàn tất trong thời gian cho phép.
- Cache/memory pressure làm hệ thống swap hoặc thiếu RAM.
- Mỗi lần tuning mất quá lâu.
- Số support vector gần bằng số mẫu và latency dự đoán cao.
- Cần cập nhật mô hình liên tục bằng dữ liệu mới.
- Bài toán có hàng triệu mẫu hoặc nhiều lớp.
- Một mô hình tuyến tính cho kết quả gần tương đương nhưng rẻ hơn đáng kể.

### Câu hỏi lựa chọn

| Điều kiện | Hướng nên thử |
|---|---|
| Dữ liệu nhỏ/vừa, biên phi tuyến rõ | RBF SVC |
| Số mẫu lớn, quan hệ gần tuyến tính | LinearSVC hoặc SGDClassifier |
| Muốn phi tuyến nhưng không thể dùng kernel đầy đủ | Nyström hoặc Random Fourier Features + linear model |
| Cần cập nhật từng batch/online | SGDClassifier hoặc phương pháp incremental phù hợp |
| Nhiều lớp | LinearSVC/SGD hoặc chiến lược phân loại phân cấp |
| Cần latency rất thấp | Linear model, mô hình chưng cất hoặc xấp xỉ kernel với số thành phần giới hạn |

## 8. Hướng 1: dùng SVM tuyến tính

Nếu dữ liệu gần phân tách tuyến tính trong không gian đặc trưng ban đầu, dùng linear SVM tránh phải xây ma trận kernel đầy đủ.

### LinearSVC

`LinearSVC` trong scikit-learn dùng thư viện LIBLINEAR, tối ưu bài toán tuyến tính. Nó hỗ trợ regularization L1/L2 và nhiều lựa chọn solver. Với dữ liệu lớn, sparse hoặc nhiều chiều, nó thường phù hợp hơn `SVC(kernel="rbf")`.

### SGDClassifier với hinge loss

`SGDClassifier(loss="hinge")` tối ưu xấp xỉ SVM tuyến tính bằng stochastic gradient descent. Ưu điểm:

- Có thể huấn luyện theo mini-batch hoặc `partial_fit`.
- Phù hợp dữ liệu rất lớn hoặc luồng dữ liệu.
- Dễ điều chỉnh chi phí và tốc độ qua số epoch, learning rate và regularization.

Đổi lại, cần chọn learning rate, số vòng lặp và kiểm tra hội tụ; kết quả phụ thuộc thứ tự dữ liệu và seed. SGD không phải kernel SVM đầy đủ.

### So sánh khái quát

| Tiêu chí | SVC RBF | LinearSVC | SGDClassifier hinge |
|---|---|---|---|
| Biên quyết định | Phi tuyến nhờ kernel | Tuyến tính | Tuyến tính |
| Chi phí theo số mẫu | Thường tăng nhanh, kernel pairwise | Thường mở rộng tốt hơn | Phù hợp dữ liệu rất lớn |
| Sparse text | Có thể chạy nhưng tốn hơn | Thường phù hợp | Thường phù hợp |
| Incremental learning | Không có `partial_fit` chuẩn | Không hỗ trợ incremental theo API thông thường | Có `partial_fit` |
| Cần tuning | C, gamma, kernel | C, penalty/dual | alpha, learning rate, epochs |
| Số support vector | Có thể lớn | Không cần lưu support vector theo cách kernel | Không dùng biểu diễn kernel support vector |

LinearSVC và SGDClassifier không tạo biên phi tuyến như RBF SVC, nhưng thường là lựa chọn đầu tiên để kiểm tra xem độ phi tuyến có thực sự cần thiết hay không.

## 9. Hướng 2: xấp xỉ kernel bằng Nyström

Nyström xấp xỉ kernel matrix lớn bằng cách chọn \(m\) mẫu đại diện, với \(m\ll n\).

Gọi \(S\) là tập \(m\) mẫu:

\[
W=K(S,S)\in\mathbb R^{m\times m},
\qquad C=K(X,S)\in\mathbb R^{n\times m}.
\]

Một xấp xỉ thường dùng:

\[
\boxed{K(X,X)\approx C W^\dagger C^\top,}
\]

trong đó \(W^\dagger\) là giả nghịch đảo (hoặc phiên bản regularized phù hợp).

Thay vì lưu/tối ưu trên ma trận \(n\times n\), ta tạo biểu diễn đặc trưng xấp xỉ có \(m\) chiều rồi huấn luyện mô hình tuyến tính.

### Chi phí trực giác

- Tính \(C\) cần khoảng \(O(nmd)\) nếu một kernel tốn \(O(d)\).
- Xử lý ma trận \(W\) kích thước \(m\times m\) có thể tốn khoảng \(O(m^3)\) cho phân rã dense.
- Lưu biểu diễn \(n\times m\) tốn khoảng \(O(nm)\) phần tử.

Khi \(m\) nhỏ hơn nhiều so với \(n\), đây có thể là giảm đáng kể so với \(O(n^2)\) phần tử của kernel đầy đủ. Tuy nhiên, chất lượng xấp xỉ phụ thuộc mẫu landmark, số thành phần và cấu trúc dữ liệu.

### Đánh đổi

- \(m\) nhỏ: nhanh và ít bộ nhớ hơn nhưng có thể mất cấu trúc quan trọng.
- \(m\) lớn: xấp xỉ tốt hơn trong nhiều trường hợp nhưng chi phí và bộ nhớ tăng.
- Cách chọn landmark ảnh hưởng chất lượng; cần fit transformer chỉ trên train.

## 10. Hướng 3: Random Fourier Features

Với một số kernel shift-invariant như RBF, Random Fourier Features (RFF) tạo một ánh xạ ngẫu nhiên \(z(x)\) sao cho:

\[
K(x,x')\approx z(x)^\top z(x').
\]

Với RBF kernel, ta có thể tạo các phép chiếu ngẫu nhiên và hàm cosine để xây dựng vector đặc trưng hữu hạn. Sau đó dùng linear classifier trên vector đó.

Ưu điểm:

- Không cần tính mọi cặp mẫu.
- Có thể tạo số đặc trưng xấp xỉ \(m\) do người dùng chọn.
- Phù hợp khi muốn mô phỏng kernel RBF với mô hình tuyến tính phía sau.

Đánh đổi:

- Kết quả phụ thuộc seed và số thành phần \(m\).
- \(m\) nhỏ có thể làm mất cấu trúc quan trọng.
- Ma trận đặc trưng \(n\times m\) vẫn cần bộ nhớ; nếu \(n,m\) đều lớn, cần batch hoặc cấu trúc sparse/triển khai phù hợp.
- RFF là xấp xỉ, không đồng nhất với RBF SVC đầy đủ.

## 11. Ví dụ Python: so sánh RBF SVC và LinearSVC

Ví dụ dùng scikit-learn. Dữ liệu `X_train`, `X_test`, `y_train`, `y_test` phải được chia trước theo cách phù hợp với bài toán. Code đo thời gian fit, thời gian dự đoán và số support vector.

~~~python
import time
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC, LinearSVC
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
)

# RBF SVC: cache_size tính theo MB, không phải giới hạn tổng RAM của tiến trình.
rbf_model = make_pipeline(
    StandardScaler(),
    SVC(
        kernel="rbf",
        C=1.0,
        gamma="scale",
        cache_size=512,
    ),
)

start = time.perf_counter()
rbf_model.fit(X_train, y_train)
rbf_fit_seconds = time.perf_counter() - start

start = time.perf_counter()
rbf_pred = rbf_model.predict(X_test)
rbf_predict_seconds = time.perf_counter() - start

# Lấy SVC nằm trong Pipeline để đọc số support vector.
rbf_svc = rbf_model[-1]

# LinearSVC: mô hình tuyến tính, thường mở rộng tốt hơn khi n lớn.
linear_model = make_pipeline(
    StandardScaler(),
    LinearSVC(C=1.0, max_iter=5000, random_state=42),
)

start = time.perf_counter()
linear_model.fit(X_train, y_train)
linear_fit_seconds = time.perf_counter() - start

start = time.perf_counter()
linear_pred = linear_model.predict(X_test)
linear_predict_seconds = time.perf_counter() - start

print({
    "model": "RBF SVC",
    "fit_seconds": rbf_fit_seconds,
    "predict_seconds": rbf_predict_seconds,
    "support_vectors": int(rbf_svc.n_support_.sum()),
    "accuracy": accuracy_score(y_test, rbf_pred),
    "macro_f1": f1_score(y_test, rbf_pred, average="macro"),
})

print({
    "model": "LinearSVC",
    "fit_seconds": linear_fit_seconds,
    "predict_seconds": linear_predict_seconds,
    "accuracy": accuracy_score(y_test, linear_pred),
    "macro_f1": f1_score(y_test, linear_pred, average="macro"),
})

print("RBF report")
print(classification_report(y_test, rbf_pred))
print("Linear report")
print(classification_report(y_test, linear_pred))
~~~

### Cách diễn giải

- Chạy trên cùng split, cùng metric và cùng phần cứng để so sánh công bằng.
- Thời gian fit phụ thuộc cache, solver, số support vector, kernel và siêu tham số.
- `n_support_` trả số support vector theo từng lớp; tổng của nó là kích thước tập support vector trong mô hình.
- Pipeline đặt scaler bên trong để scaler chỉ fit trên train. Khi dùng CV, cả scaler và classifier sẽ được fit lại theo từng fold.
- Ví dụ không đo chính xác peak RAM; nếu bộ nhớ là ràng buộc, cần theo dõi tiến trình bằng công cụ giám sát hệ điều hành hoặc benchmark riêng.

## 12. Ví dụ Python: Nyström và Random Fourier Features

Ví dụ tạo xấp xỉ RBF kernel bằng hai transformer rồi huấn luyện LinearSVC:

~~~python
import time
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.kernel_approximation import Nystroem, RBFSampler
from sklearn.svm import LinearSVC
from sklearn.metrics import f1_score

# Số thành phần m là tham số cần thử nghiệm, không phải giá trị tối ưu chung.
nystroem_model = make_pipeline(
    StandardScaler(),
    Nystroem(
        kernel="rbf",
        gamma=0.1,
        n_components=500,
        random_state=42,
    ),
    LinearSVC(C=1.0, max_iter=5000, random_state=42),
)

rff_model = make_pipeline(
    StandardScaler(),
    RBFSampler(
        gamma=0.1,
        n_components=1000,
        random_state=42,
    ),
    LinearSVC(C=1.0, max_iter=5000, random_state=42),
)

for name, model in [
    ("Nystroem + LinearSVC", nystroem_model),
    ("RFF + LinearSVC", rff_model),
]:
    start = time.perf_counter()
    model.fit(X_train, y_train)
    fit_seconds = time.perf_counter() - start

    start = time.perf_counter()
    prediction = model.predict(X_test)
    predict_seconds = time.perf_counter() - start

    print({
        "model": name,
        "fit_seconds": fit_seconds,
        "predict_seconds": predict_seconds,
        "macro_f1": f1_score(
            y_test, prediction, average="macro"
        ),
    })
~~~

Hai transformer được fit trong pipeline. Khi chạy GridSearchCV, mỗi fold sẽ chọn/fit landmark hoặc phép chiếu ngẫu nhiên từ phần train của fold. Cần tuning `n_components`, `gamma` và `C` trên validation; không chọn số thành phần dựa vào test cuối.

Nyström có thể cần lưu/giải ma trận kernel giữa landmark với landmark; RFF thường có bước tạo phép chiếu ngẫu nhiên và cosine. Cả hai đều tạo đặc trưng xấp xỉ có kích thước hữu hạn, vì vậy bộ nhớ biểu diễn thường tăng theo \(n\times m\).

## 13. Chọn số thành phần xấp xỉ

Giả sử có \(n=100.000\) mẫu và chọn \(m=500\):

- Kernel đầy đủ có \(10^{10}\) phần tử.
- Biểu diễn xấp xỉ có \(5\times10^7\) phần tử.
- Nếu lưu dense float64, \(n\times m\) tương đương khoảng 400 MB, chưa tính bản sao và dữ liệu trung gian.

Với \(m=2.000\), biểu diễn dense float64 tương đương khoảng 1,6 GB. Vì vậy, xấp xỉ không miễn phí; cần chọn \(m\) dựa trên cả độ chính xác và ngân sách bộ nhớ.

Một thí nghiệm có thể so:

| Cấu hình | Thành phần \(m\) | Câu hỏi |
|---|---:|---|
| Nyström nhỏ | 100 | Tốc độ/bộ nhớ tối thiểu có đạt chất lượng chấp nhận được? |
| Nyström vừa | 500 | Chất lượng tăng bao nhiêu so với chi phí? |
| Nyström lớn | 1.000 | Lợi ích tăng thêm có đáng chi phí không? |
| RFF vừa | 1.000 | Độ ổn định theo seed thế nào? |
| RFF lớn | 2.000 | Tăng thành phần có cải thiện validation đủ lớn không? |

Các số trên chỉ là điểm khởi đầu minh họa. Không nên so sánh trực tiếp hai transformer chỉ bằng cùng \(m\) mà không đo thời gian, chất lượng và độ ổn định theo seed.

## 14. Tối ưu vận hành khi vẫn dùng kernel SVM

Nếu kernel SVM đầy đủ vẫn phù hợp với quy mô hiện tại, có thể giảm chi phí:

### Dùng cache hợp lý

`SVC(cache_size=...)` đặt dung lượng cache kernel tính theo MB. Cache lớn hơn có thể giảm việc tính lại kernel nhưng chiếm thêm RAM. Cần thử vài mức trong giới hạn tài nguyên; tăng cache không làm độ phức tạp lý thuyết biến mất.

### Giảm số lần fit

- Sàng lọc đặc trưng và lỗi dữ liệu trước.
- Dùng một tập con đại diện để chọn vùng tham số sơ bộ.
- Dùng randomized search thay vì grid quá rộng.
- Tận dụng cùng split và lưu kết quả thí nghiệm.
- Tránh nested CV quá lớn nếu chi phí không phù hợp; thiết kế đánh giá theo ngân sách rõ ràng.

### Chọn dữ liệu đại diện

Có thể lấy mẫu phân tầng để khảo sát ban đầu, nhưng phải giữ các nhóm quan trọng và tỷ lệ lớp phù hợp với mục tiêu. Với dữ liệu theo người dùng hoặc thời gian, lấy mẫu ngẫu nhiên từng dòng có thể làm mất cấu trúc; cần chia theo group/time.

### Giảm đặc trưng có căn cứ

Loại đặc trưng không hữu ích, trùng lặp hoặc có lỗi có thể giảm chi phí tính kernel. Tuy nhiên, giảm chiều không làm số cặp \(n^2\) biến mất; nó chủ yếu giảm chi phí mỗi lần tính kernel và có thể cải thiện chất lượng nếu loại nhiễu.

### Kiểm tra dữ liệu trùng

Các bản ghi trùng hoàn toàn có thể làm tăng số mẫu và ảnh hưởng tối ưu. Chỉ loại trùng khi xác minh chúng là bản sao của cùng một quan sát; hai mẫu có cùng đặc trưng nhưng nhãn khác nhau có thể phản ánh nhiễu nhãn hoặc hai trường hợp hợp lệ cần điều tra.

## 15. Kernel precomputed và giới hạn của nó

SVC có thể nhận kernel được tính trước:

~~~python
from sklearn.metrics.pairwise import rbf_kernel
from sklearn.svm import SVC

# Chỉ dùng khi kích thước ma trận kernel phù hợp với RAM.
K_train = rbf_kernel(X_train, X_train, gamma=0.1)
K_test = rbf_kernel(X_test, X_train, gamma=0.1)

model = SVC(kernel="precomputed", C=1.0)
model.fit(K_train, y_train)
prediction = model.predict(K_test)
~~~

Với `kernel="precomputed"`:

- Ma trận train có kích thước \(n_{train}\times n_{train}\).
- Ma trận test có kích thước \(n_{test}\times n_{train}\).
- Thứ tự cột ở test phải tương ứng đúng thứ tự mẫu train.
- Không được tính kernel giữa test với test để đưa vào `predict`.

Precompute hữu ích khi nhiều mô hình dùng chung kernel trên tập vừa phải, hoặc kernel đặc thù được tính ngoài. Nó không giải quyết vấn đề quy mô; ma trận đầy đủ vẫn có chi phí bộ nhớ bậc hai.

## 16. Đánh giá mô hình khi số mẫu tăng

Không chỉ đo một lần fit trên toàn bộ dữ liệu. Hãy tạo các mốc quy mô:

\[
n_1<n_2<n_3<\cdots<n_k.
\]

Ở mỗi mốc, đo:

- Thời gian tiền xử lý.
- Thời gian fit.
- Peak memory hoặc mức dùng RAM.
- Số support vector và tỷ lệ \(n_{SV}/n\).
- Thời gian dự đoán trên một batch cố định.
- Macro-F1/PR-AUC hoặc metric phù hợp.
- Kết quả theo seed hoặc fold.

### Bảng benchmark mẫu

| Mẫu train | Model | Fit time | Peak RAM | Support vectors | Macro-F1 | Predict latency |
|---:|---|---:|---:|---:|---:|---:|
| 2.000 | RBF SVC | Đo | Đo | Đo | Đo | Đo |
| 5.000 | RBF SVC | Đo | Đo | Đo | Đo | Đo |
| 10.000 | RBF SVC | Đo | Đo | Đo | Đo | Đo |
| 20.000 | LinearSVC | Đo | Đo | — | Đo | Đo |
| 20.000 | Nyström + LinearSVC | Đo | Đo | — | Đo | Đo |
| 20.000 | RFF + LinearSVC | Đo | Đo | — | Đo | Đo |

So sánh nên sử dụng cùng train/test split hoặc cùng các fold, cùng bước chuẩn hóa và cùng metric. Nếu mô hình được tune khác nhau, ghi rõ ngân sách tuning; không so mô hình được tune kỹ với baseline chưa được tune rồi kết luận về thuật toán.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Kernel SVM luôn lưu toàn bộ ma trận \(n\times n\) trong RAM.” | Nhiều solver dùng cache; nhưng số cặp kernel và chi phí tính toán vẫn tăng mạnh theo \(n\). |
| “Tăng gấp đôi số mẫu chỉ làm fit chậm gấp đôi.” | Số cặp trong ma trận kernel tăng xấp xỉ bốn lần. |
| “Kernel SVM luôn có độ phức tạp đúng \(O(n^3)\).” | Thời gian phụ thuộc solver, dữ liệu và hội tụ; thường tăng nhanh và có thể tệ hơn bậc hai, nhưng không có một số mũ cố định cho mọi trường hợp. |
| “Số support vector luôn nhỏ.” | Với dữ liệu chồng lấn/nhiễu, số support vector có thể chiếm tỷ lệ lớn. |
| “Số support vector chỉ ảnh hưởng training.” | Hàm quyết định cần tính kernel với support vector, nên inference cũng bị ảnh hưởng. |
| “SVC `decision_function_shape="ovr"` huấn luyện one-vs-rest.” | SVC vẫn huấn luyện one-vs-one; tham số chủ yếu đổi cách trình bày điểm số. |
| “LinearSVC giống hệt SVC(kernel="linear").” | Cùng hướng tuyến tính nhưng solver, regularization, đa lớp và API khác nhau. |
| “Nyström/RFF tạo lại kernel chính xác.” | Chúng xấp xỉ kernel bằng số thành phần hữu hạn; cần đánh giá sai số và hiệu năng. |
| “Tăng `cache_size` sẽ giải quyết mọi giới hạn.” | Cache giảm tính lại kernel trong giới hạn RAM; không loại bỏ số cặp và chi phí tối ưu. |
| “Scale dữ liệu là tùy chọn với RBF.” | Khoảng cách bị chi phối bởi thang đo; scaling thường rất quan trọng. |
| “Có thể fit scaler trên toàn bộ dữ liệu trước CV.” | Scaler và transformer phải fit trong từng fold train để tránh leakage. |
| “Precomputed kernel giúp mô hình mở rộng tốt hơn.” | Nó có thể tái sử dụng kernel nhưng ma trận vẫn có kích thước bậc hai. |

## 18. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Ước lượng bộ nhớ

Một tập huấn luyện có 30.000 mẫu. Nếu lưu ma trận kernel dense float64:

1. Có bao nhiêu phần tử?
2. Bộ nhớ xấp xỉ bao nhiêu GB theo đơn vị thập phân?
3. Con số này đã bao gồm dữ liệu gốc, cache và bản sao tạm chưa?

### Bài 2 — Tăng quy mô

Số mẫu tăng từ 8.000 lên 24.000:

1. Tỷ lệ tăng số mẫu là bao nhiêu?
2. Số phần tử \(n^2\) tăng bao nhiêu lần?
3. Có thể khẳng định thời gian fit tăng đúng tỷ lệ đó không? Vì sao?

### Bài 3 — Support vector

Mô hình A được fit trên 20.000 mẫu và có 2.000 support vector. Mô hình B cũng có 20.000 mẫu nhưng có 17.000 support vector. Mô hình nào có khả năng dự đoán tốn kernel evaluations hơn? Nêu giới hạn khi suy luận từ con số này.

### Bài 4 — Chọn giải pháp

Một bộ dữ liệu văn bản có 300.000 tài liệu và vector TF-IDF rất sparse. Hãy đề xuất baseline và giải thích vì sao RBF SVC có thể không phải lựa chọn đầu tiên.

### Bài 5 — Xấp xỉ kernel

Với \(n=100.000\), chọn Nyström \(m=400\). So sánh số phần tử của biểu diễn \(n\times m\) với ma trận kernel đầy đủ \(n\times n\). Nêu ít nhất hai đánh đổi khi chọn \(m\).

### Bài 6 — Thiết kế benchmark

Bạn cần chọn giữa RBF SVC, LinearSVC và RFF + LinearSVC cho hệ thống dự đoán thời gian thực. Hãy nêu các đại lượng cần đo ngoài macro-F1 và cách giữ phép so sánh công bằng.

### Gợi ý tự đối chiếu

1. \(30.000^2=900.000.000\) phần tử. Nhân 8 byte là 7,2 tỷ byte, xấp xỉ **7,2 GB** (khoảng 6,7 GiB). Chưa bao gồm dữ liệu gốc, cache, bản sao và cấu trúc tối ưu.
2. Số mẫu tăng 3 lần; \(n^2\) tăng \(3^2=9\) lần. Không thể khẳng định fit time tăng đúng 9 lần vì solver, cache, support vector, dữ liệu và hội tụ ảnh hưởng thời gian.
3. B có nhiều support vector hơn nên thường cần nhiều kernel evaluations hơn cho mỗi dự đoán. Tuy nhiên, chi phí còn phụ thuộc số chiều, độ thưa, kernel, phần cứng và batch implementation.
4. Dùng LinearSVC hoặc SGDClassifier với pipeline TF-IDF làm baseline. Văn bản sparse, nhiều chiều thường phù hợp mô hình tuyến tính; RBF SVC phải xét nhiều cặp mẫu và có thể tốn thời gian/bộ nhớ lớn.
5. \(n\times m=40\) triệu phần tử; \(n^2=10\) tỷ phần tử, ít hơn 250 lần về số phần tử. \(m\) nhỏ giảm chi phí nhưng xấp xỉ thô hơn; \(m\) lớn có thể tăng chất lượng nhưng tăng bộ nhớ và thời gian.
6. Đo fit time, peak RAM, predict latency p50/p95, throughput, model size, support vector count (với RBF), macro-F1/PR-AUC và độ ổn định. Dùng cùng split, tiền xử lý trong pipeline, ngân sách tuning và phần cứng; test cuối chỉ đánh giá sau khi khóa lựa chọn.

## 19. Checklist trước khi chọn kernel SVM

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Quy mô | Có bao nhiêu mẫu train và dự kiến tăng đến bao nhiêu? |
| Bộ nhớ | Ước lượng \(8n^2\) byte có vượt ngân sách nếu dùng ma trận dense không? |
| Kernel | RBF/Polynomial có cải thiện rõ so với linear không? |
| Scaling | Scaler có fit trong pipeline và phù hợp dữ liệu sparse/dense không? |
| Solver/cache | Cache size và thời gian fit có nằm trong giới hạn không? |
| Support vectors | Tỷ lệ \(n_{SV}/n\) và latency dự đoán là bao nhiêu? |
| Đa lớp | Chi phí OvO có tăng đáng kể theo số lớp không? |
| Approximation | Nyström/RFF với \(m\) nào đạt trade-off phù hợp? |
| Baseline | LinearSVC/SGDClassifier đã được thử chưa? |
| Tuning | Search space và số fold có phù hợp ngân sách không? |
| Leakage | Scaler, transformer và feature selection có fit trong train/fold không? |
| Triển khai | Có đo model size, throughput, p95 latency và chi phí cập nhật không? |
| Tái lập | Có lưu seed, split, phiên bản, kernel và siêu tham số không? |

**Ghi nhớ:** Giới hạn chính của kernel SVM khi số mẫu tăng đến từ việc phải xử lý quan hệ giữa nhiều cặp mẫu: ma trận kernel có \(n^2\) phần tử, thời gian tính kernel tăng nhanh và số support vector có thể làm dự đoán tốn kém. Khi quy mô vượt khả năng của kernel đầy đủ, hãy kiểm tra baseline tuyến tính trước; nếu cần biên phi tuyến, cân nhắc Nyström hoặc Random Fourier Features với số thành phần có kiểm soát. Quyết định cuối cùng phải dựa trên benchmark đồng nhất về chất lượng, thời gian, bộ nhớ và latency triển khai.
