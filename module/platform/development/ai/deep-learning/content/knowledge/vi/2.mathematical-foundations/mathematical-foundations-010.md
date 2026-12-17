# Ước lượng, phương sai và khoảng tin cậy cho kết quả thực nghiệm

Một mạng nơ-ron đạt F1 = 0,82 trong một lần chạy chưa đủ để kết luận nó tốt hơn mạng đạt F1 = 0,81. Kết quả còn phụ thuộc vào dữ liệu được chọn, cách chia tập, khởi tạo tham số, thứ tự minibatch, tăng cường dữ liệu và sai số của phép đo trên tập kiểm thử. **Ước lượng, phương sai và khoảng tin cậy** giúp diễn đạt kết quả thực nghiệm dưới dạng một giá trị có mức bất định, thay vì một con số đơn lẻ.

Trong module **AI_DEEP_LEARNING**, các khái niệm này được dùng để so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu của mạng nơ-ron trên **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**. Một thí nghiệm tốt cần xác định rõ đang ước lượng đại lượng nào, nguồn ngẫu nhiên nào được lặp lại và những điều kiện nào được giữ cố định.

Sau bài này, người học có thể:

- Tính trung bình mẫu, phương sai mẫu, độ lệch chuẩn và sai số chuẩn từ nhiều lần chạy.
- Diễn giải đúng khoảng tin cậy 95% và những giả định làm cho khoảng đó có giá trị.
- Phân biệt bất định do **huấn luyện** và bất định do **lấy mẫu dữ liệu đánh giá**.
- Chọn khoảng tin cậy phù hợp với accuracy, F1, lỗi hồi quy, xếp hạng hoặc dự báo.
- Thiết kế phép so sánh hai mô hình theo cặp, tránh rò rỉ dữ liệu và kết luận quá mức từ kết quả nhỏ.

## 1. Thực nghiệm học sâu thực sự đang ước lượng điều gì?

Giả sử cần so sánh CNN và Vision Transformer trên bài toán phân loại ảnh. Trước khi tính toán, phải xác định **đại lượng đích** (*estimand*). Có ít nhất hai câu hỏi khác nhau:

1. **Một quy trình huấn luyện ổn định đến đâu?** Khi giữ nguyên tập dữ liệu và cấu hình, nếu đổi seed để huấn luyện nhiều lần, F1 trung bình và độ biến thiên của quy trình là bao nhiêu?
2. **Mô hình khái quát hóa ra dữ liệu mới tốt đến đâu?** Khi dùng mô hình đã huấn luyện để dự đoán trên những mẫu mới từ quần thể mục tiêu, độ chính xác hoặc mức lỗi kỳ vọng là bao nhiêu?

Hai câu hỏi có thể cho hai khoảng tin cậy rất khác nhau. Thay đổi seed trong khi giữ nguyên test set chủ yếu đo **tính ổn định trước ngẫu nhiên của quy trình huấn luyện**; lấy mẫu lại test set cho một mô hình cố định chủ yếu đo **bất định của phép đánh giá trên dữ liệu**. Muốn đánh giá đồng thời cả hai, phải thiết kế thí nghiệm bao quát cả hai nguồn, không tự động gộp chúng bằng cách nhân số seed với số mẫu test.

Ký hiệu:

- `D`: dữ liệu và cách chọn tập huấn luyện, validation, test.
- `S`: các yếu tố ngẫu nhiên của quá trình huấn luyện, ví dụ seed khởi tạo, thứ tự minibatch.
- `R(D,S)`: metric đo được, chẳng hạn macro-F1, MAE hoặc NDCG@10, khi thực hiện giao thức trên.
- `θ`: đại lượng thực sự muốn biết trong quần thể hoặc trong phân phối các lần chạy, ví dụ `θ = E[R(D,S)]` theo một giao thức đã quy định.

Giá trị quan sát được `r` là **một ước lượng** của `θ`. Định nghĩa rõ phân phối của `D` và `S` là điều kiện để phát biểu “trung bình”, “phương sai” hay “khoảng tin cậy” có nghĩa.

### Các nguồn biến thiên thường gặp

| Nguồn | Ví dụ trong học sâu | Cách khảo sát |
|---|---|---|
| Lấy mẫu dữ liệu | Tập ảnh test có ít ảnh chụp ban đêm; tập văn bản có nhiều chủ đề dễ | Đánh giá trên tập đại diện; bootstrap đúng đơn vị hoặc lặp ở tập dữ liệu mới |
| Chia dữ liệu | Các lần chia train/validation khác nhau dẫn tới kết quả khác nhau | Chia theo nhóm/thời gian nếu cần; dùng các split được lập kế hoạch |
| Khởi tạo và tối ưu | Trọng số ban đầu, dropout, thứ tự minibatch, batch sampling | Lặp nhiều seed với cùng giao thức |
| Tăng cường dữ liệu | Crop ảnh, nhiễu âm thanh, masking token ngẫu nhiên | Cố định chính sách augmentation, thay seed để đo biến thiên |
| Phép đo và gán nhãn | Người gán nhãn bất đồng; timestamp hoặc nhãn nhiễu | Đánh giá chất lượng nhãn, mức nhất quán và độ nhạy kết quả |
| Môi trường triển khai | Miền dữ liệu, thiết bị hoặc thời điểm sử dụng thay đổi | Đánh giá theo nhóm/miền hoặc giai đoạn mới |

Lưu ý: môi trường tính toán có thể có phép toán GPU không hoàn toàn xác định. Ghi seed là cần thiết cho khả năng tái lập, nhưng không luôn bảo đảm hai lần chạy giống nhau trên mọi phiên bản thư viện và phần cứng.

## 2. Ước lượng điểm, phương sai và sai số chuẩn

Giả sử chạy cùng một giao thức `n` lần độc lập và thu được `r_1,r_2,\ldots,r_n`.

### 2.1. Trung bình mẫu

Trung bình mẫu ước lượng trung bình của phân phối các kết quả:

$$
\bar r = \frac{1}{n}\sum_{i=1}^{n}r_i.
$$

Nếu mỗi lần chạy là một quan sát độc lập, cùng phân phối và có kỳ vọng hữu hạn, trung bình mẫu là ước lượng không chệch cho kỳ vọng đó. Nhưng trung bình không tự sửa được **thiên lệch hệ thống** do dữ liệu không đại diện, đánh giá sai mục tiêu, hoặc dùng thông tin từ test để lựa chọn mô hình.

### 2.2. Phương sai mẫu và độ lệch chuẩn

Phương sai mẫu với hiệu chỉnh Bessel:

$$
s^2 = \frac{1}{n-1}\sum_{i=1}^{n}(r_i-\bar r)^2,\qquad n\geq2.
$$

Độ lệch chuẩn là `s=\sqrt{s^2}`, có cùng đơn vị với metric. Ví dụ, nếu F1 ở dạng số từ 0 đến 1 thì `s=0{,}01` tương ứng khoảng một điểm phần trăm F1 về mặt thang đo.

Với các quan sát độc lập và cùng phân phối, `s^2` là ước lượng không chệch của phương sai tổng thể. Mẫu số `n-1` phản ánh việc đã dùng dữ liệu để ước lượng `\bar r`; chia `n` sẽ có thiên lệch giảm xuống trong ngữ cảnh này.

**Phương sai trả lời:** các kết quả đơn lẻ phân tán mạnh đến mức nào? **Độ lệch chuẩn trả lời:** mức phân tán đó tính theo đơn vị gốc của metric là bao nhiêu?

### 2.3. Sai số chuẩn của trung bình

Khi các `r_i` độc lập, cùng phân phối và có phương sai hữu hạn, sai số chuẩn ước lượng của trung bình là:

$$
\widehat{\operatorname{SE}}(\bar r) = \frac{s}{\sqrt n}.
$$

Độ lệch chuẩn `s` mô tả **biến thiên của từng lần chạy**; sai số chuẩn `s/\sqrt n` mô tả **độ bất định khi dùng `\bar r` để ước lượng trung bình tổng thể**. Chúng không thể dùng thay cho nhau.

Ví dụ, nếu `s=0{,}020` từ `n=25` lần chạy độc lập thì:

$$
\widehat{\operatorname{SE}}(\bar r) = \frac{0{,}020}{5}=0{,}004.
$$

Tăng số lần chạy giúp trung bình được ước lượng chính xác hơn, nhưng không có nghĩa phương sai của kết quả từ **một lần huấn luyện tương lai** tự giảm. Khi nhân số lần chạy lên bốn, sai số chuẩn lý tưởng giảm khoảng một nửa, với điều kiện các giả định giữ nguyên.

### 2.4. Thiên lệch và phương sai là hai vấn đề khác nhau

**Thiên lệch (bias)** là độ lệch có hệ thống giữa kỳ vọng của ước lượng và đại lượng đích. **Phương sai (variance)** mô tả dao động của ước lượng qua những lần lấy mẫu hoặc thực nghiệm khác nhau.

Một hệ thống có thể có phương sai rất thấp nhưng vẫn sai có hệ thống: ví dụ mô hình nhận diện tiếng nói luôn được đánh giá trên cùng những người nói đã xuất hiện trong train set. Chạy 50 seed trên split bị rò rỉ vẫn có thể cho một khoảng tin cậy rất hẹp quanh kết quả quá lạc quan.

## 3. Khoảng tin cậy: ý nghĩa và công thức

**Khoảng tin cậy** (*confidence interval*, CI) là khoảng được xây dựng bằng một quy tắc thống kê. Nếu lặp lại toàn bộ quy trình lấy mẫu theo đúng giả định, khoảng 95% tạo ra từ quy tắc đó sẽ bao chứa tham số thật trong khoảng 95% số lần lặp, xét về dài hạn.

Sau khi dữ liệu đã được quan sát, tham số thật là một giá trị cố định theo cách diễn giải tần suất (*frequentist*). Vì thế, không diễn giải rằng “có xác suất 95% tham số thật nằm trong khoảng cụ thể này” nếu không chuyển sang mô hình suy luận Bayesian với các giả định khác.

### 3.1. Khoảng tin cậy của trung bình bằng phân phối t

Với `n` quan sát độc lập, cùng phân phối, được coi là gần chuẩn (hoặc cỡ mẫu đủ để phép xấp xỉ thích hợp), một công thức phổ biến khi chưa biết phương sai tổng thể là:

$$
\mathrm{CI}_{1-\alpha}(\mu)
=
\left[
\bar r-t_{1-\alpha/2,n-1}\frac{s}{\sqrt n},
\quad
\bar r+t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}
\right].
$$

Trong đó `t_{1-\alpha/2,n-1}` là phân vị của phân phối Student t với `n-1` bậc tự do. Với CI 95%, `\alpha=0{,}05` và mỗi phía có xác suất đuôi 2,5%.

Nếu `n=5` thì `t_{0{,}975,4}\approx2{,}776`; với mẫu lớn, giá trị tới hạn tiến dần tới khoảng `1{,}96`. Khi `n` ít, phân phối kết quả lệch mạnh, bị chặn ở 0 hoặc 1, có nhiều ngoại lệ hoặc các lần chạy phụ thuộc nhau, khoảng t có thể không đạt độ bao phủ danh nghĩa. Bootstrap cũng không tự giải quyết được vấn đề thiếu thông tin khi mẫu quá nhỏ.

Không được lấy `\bar r\pm1{,}96s` rồi gọi là CI của trung bình: biểu thức đó dùng độ lệch chuẩn của từng quan sát, không phải sai số chuẩn của trung bình.

### 3.2. Phân biệt ba loại khoảng

| Loại | Đang mô tả cái gì? | Ví dụ |
|---|---|---|
| **CI cho trung bình** | Độ bất định khi ước lượng kỳ vọng của một quy trình | “Macro-F1 trung bình của giao thức qua các seed nằm trong khoảng...” |
| **Khoảng dự đoán** (*prediction interval*) | Một quan sát hoặc lần chạy mới có thể rơi vào đâu | “F1 của lần huấn luyện tiếp theo có thể dao động...” |
| **Khoảng tin cậy/bao phủ cho phân vị dự báo** | Phụ thuộc định nghĩa cụ thể: ước lượng phân vị của phân phối đầu ra hoặc bao phủ giá trị tương lai | “90% khoảng dự báo nhu cầu sẽ bao chứa lượng truy cập thực tế theo giao thức đánh giá...” |

Khoảng dự đoán cho một lần chạy mới thường rộng hơn CI cho **giá trị trung bình**, vì còn chứa biến thiên của lần chạy mới. Trong dự báo chuỗi thời gian, đừng nhầm khoảng bất định của **trung bình mô hình** với khoảng bất định của **giá trị tương lai**.

## 4. Ví dụ tính tay: so sánh hai mô hình trên cùng các seed

Giả sử A và B là hai kiến trúc phân loại văn bản, cùng tập train/validation/test và cùng quy trình chọn siêu tham số đã chốt. Mỗi hàng là một **cặp kết quả** cho cùng seed; các seed được chọn trước và coi như các lần lặp độc lập. Metric chính là **macro-F1 trên test cố định**:

| Seed | Mô hình A | Mô hình B | `d_i=B_i-A_i` |
|---:|---:|---:|---:|
| 11 | 0,80 | 0,81 | +0,01 |
| 22 | 0,81 | 0,83 | +0,02 |
| 33 | 0,79 | 0,79 | 0,00 |
| 44 | 0,82 | 0,83 | +0,01 |
| 55 | 0,80 | 0,81 | +0,01 |

Trung bình A là `0{,}804`; trung bình B là `0{,}814`. Chênh lệch **ghép cặp** trung bình:

$$
\bar d = \frac{0{,}01+0{,}02+0+0{,}01+0{,}01}{5}=0{,}010.
$$

Phương sai mẫu, độ lệch chuẩn và sai số chuẩn của **chênh lệch** lần lượt là:

$$
s_d^2=\frac{(0)^2+(0{,}01)^2+(-0{,}01)^2+(0)^2+(0)^2}{5-1}
=0{,}00005,
$$

$$
s_d\approx0{,}00707,\qquad
\widehat{\mathrm{SE}}(\bar d)=\frac{0{,}00707}{\sqrt5}\approx0{,}00316.
$$

Với `t_{0{,}975,4}\approx2{,}776`:

$$
\mathrm{CI}_{95\%}(\mu_d)
\approx
0{,}010\pm2{,}776\times0{,}00316
\approx[0{,}0012;\ 0{,}0188].
$$

Trong ví dụ, B có macro-F1 trung bình cao hơn A khoảng **1,0 điểm phần trăm**, với khoảng ước lượng từ khoảng **0,12 đến 1,88 điểm phần trăm** theo thiết kế và giả định của phép tính t. Khoảng không chứa 0 trong ví dụ giả định này, nhưng **chỉ có năm seed**, nên cần thận trọng trước độ nhạy với dạng phân phối, các seed chưa quan sát và việc dùng cùng test set. CI này chỉ phản ánh độ bất định giữa những lần huấn luyện lặp lại **có điều kiện trên split đang dùng**; nó không đo toàn bộ bất định khi thay đổi quần thể dữ liệu.

### Mã Python tính lại CI ghép cặp

```python
import numpy as np
from scipy.stats import t

# Cùng vị trí trong hai mảng là kết quả từ cùng một seed.
score_a = np.array([0.80, 0.81, 0.79, 0.82, 0.80])
score_b = np.array([0.81, 0.83, 0.79, 0.83, 0.81])

diff = score_b - score_a
n = diff.size
assert n >= 2

mean_diff = diff.mean()
sd_diff = diff.std(ddof=1)   # phương sai mẫu dùng mẫu số n-1
se_diff = sd_diff / np.sqrt(n)
t_critical = t.ppf(0.975, df=n - 1)
ci_low = mean_diff - t_critical * se_diff
ci_high = mean_diff + t_critical * se_diff

print(f"Trung bình chênh lệch: {mean_diff:.4f}")
print(f"SD = {sd_diff:.4f}; SE = {se_diff:.4f}")
print(f"CI 95%: [{ci_low:.4f}, {ci_high:.4f}]")
```

Kết quả xấp xỉ: `mean = 0.0100`; `SD = 0.0071`; `SE = 0.0032`; `CI = [0.0012, 0.0188]`.

**Vì sao nên ghép cặp?** A và B được so trong cùng điều kiện quan sát, nên phần dao động chung do split, seed hoặc hoàn cảnh chạy có thể triệt tiêu phần nào trong `d_i`. Không được ghép ngẫu nhiên kết quả A ở tập test này với B ở tập test khác rồi coi các cặp là tương đương. Nếu thiết kế thật sự không ghép cặp được, cần phương pháp so sánh hai mẫu độc lập phù hợp.

## 5. Khoảng tin cậy trên tập kiểm thử

Một mô hình đã huấn luyện có thể được coi là cố định, trong khi các mẫu test được xem như đại diện được rút từ quần thể. Khi ấy, nguồn bất định là **việc chọn ra những mẫu test nào**. Cách tính phụ thuộc loại metric.

### 5.1. Accuracy của bài toán phân loại

Với `n` dự đoán độc lập và mỗi dự đoán có đúng/sai, đặt `Z_i=1` nếu đoán đúng và `Z_i=0` nếu sai. Accuracy đo được là:

$$
\widehat p=\frac{1}{n}\sum_{i=1}^n Z_i.
$$

Theo mô hình Bernoulli độc lập, sai số chuẩn xấp xỉ là:

$$
\widehat{\mathrm{SE}}(\widehat p)
=\sqrt{\frac{\widehat p(1-\widehat p)}{n}}.
$$

Ví dụ, 180 trên 200 ảnh test được phân loại đúng thì `\widehat p=0{,}90`, sai số chuẩn xấp xỉ `0{,}0212`. Với dữ liệu nhị phân, **khoảng Wilson** thường phù hợp hơn khoảng Wald `\widehat p\pm1{,}96\,\mathrm{SE}`, nhất là khi `n` nhỏ hoặc accuracy gần 0/1. Ở ví dụ này, CI Wilson 95% xấp xỉ **[0,851; 0,934]** theo giả định mẫu độc lập và cùng phân phối.

Nếu 200 ảnh chỉ thuộc về 10 bệnh nhân, hoặc nhiều ảnh là các khung gần như giống nhau trong cùng video, **200 không phải 200 quan sát độc lập về mặt thông tin**. Khi đó phải xem xét lấy mẫu và đánh giá theo bệnh nhân/video thay vì áp dụng trực tiếp công thức nhị thức độc lập.

### 5.2. Bootstrap: dùng lại dữ liệu để ước lượng độ biến thiên

*Bootstrap phi tham số* ước lượng biến thiên của một metric bằng cách lấy mẫu lại **có hoàn lại** từ các đơn vị đánh giá quan sát được:

1. Giữ nguyên các dự đoán và nhãn của mô hình đã chốt trên test set.
2. Lấy ngẫu nhiên `n` đơn vị đánh giá từ `n` đơn vị gốc, **có hoàn lại** để tạo một bộ test bootstrap.
3. Tính lại toàn bộ metric trên bộ test bootstrap; lặp khoảng vài nghìn lần nếu chi phí cho phép.
4. Lấy các phân vị 2,5% và 97,5% của phân phối metric bootstrap để có **CI percentile 95% xấp xỉ**.

Với việc **so sánh A và B trên cùng mẫu test**, phải dùng **cùng chỉ số lấy mẫu lại** cho dự đoán của cả A lẫn B trong mỗi vòng, sau đó tính `\Delta_b=M_B^{(b)}-M_A^{(b)}`. Đó là *paired bootstrap*; việc bootstrap riêng từng mô hình rồi trừ hai khoảng không bảo toàn tương quan giữa dự đoán của chúng.

Ví dụ dưới đây minh họa paired bootstrap cho **accuracy** trên tám dự đoán; mảng rất nhỏ chỉ phục vụ hiểu thuật toán, không đủ để khẳng định hiệu quả trong ứng dụng:

```python
import numpy as np

y_true = np.array([1, 0, 1, 0, 1, 0, 1, 0])
pred_a = np.array([1, 0, 0, 0, 1, 1, 0, 0])
pred_b = np.array([1, 0, 1, 0, 1, 1, 0, 0])

rng = np.random.default_rng(2026)
n = len(y_true)
boot_diff = []

for _ in range(4000):
    idx = rng.integers(0, n, size=n)  # lấy n vị trí, có hoàn lại
    acc_a = np.mean(pred_a[idx] == y_true[idx])
    acc_b = np.mean(pred_b[idx] == y_true[idx])
    boot_diff.append(acc_b - acc_a)

observed_diff = np.mean(pred_b == y_true) - np.mean(pred_a == y_true)
low, high = np.quantile(boot_diff, [0.025, 0.975])
print(f"Chênh lệch accuracy: {observed_diff:.3f}")
print(f"CI bootstrap percentile xấp xỉ: [{low:.3f}, {high:.3f}]")
```

**Giới hạn:** bootstrap là phương pháp xấp xỉ, không bảo đảm bao phủ đúng 95% trong mọi trường hợp. Nó cần cách chọn đơn vị lấy mẫu phù hợp; metric gián đoạn, lớp hiếm, số mẫu quá nhỏ hoặc phân phối quá lệch có thể khiến CI percentile thiếu tin cậy. Có thể cần Wilson, các phương pháp bootstrap hiệu chỉnh, mô hình xác suất chuyên biệt hoặc thêm dữ liệu, tùy bài toán.

### 5.3. Chọn đơn vị lấy mẫu theo metric và cấu trúc dữ liệu

| Dữ liệu hoặc metric | Đơn vị đánh giá / lưu ý về bootstrap |
|---|---|
| Ảnh phân loại từ những nguồn độc lập | Ảnh có thể là đơn vị; nếu nhiều ảnh từ một người/bệnh nhân/video, lấy mẫu theo **cụm nguồn** |
| Âm thanh nhận dạng lời nói, WER | Có thể lấy mẫu theo câu nói hoặc **người nói** nếu nhiều câu thuộc cùng người; tính lại tổng lỗi/tổng từ tham chiếu, không luôn lấy trung bình WER từng câu |
| Văn bản phân loại, macro-F1 | Lấy mẫu những văn bản/nhóm văn bản độc lập; **tính lại confusion matrix và macro-F1** trên mỗi mẫu bootstrap, không lấy trung bình F1 “của từng ví dụ” |
| Tìm kiếm/xếp hạng, NDCG@K | Lấy mẫu lại **truy vấn (query)**, giữ nguyên danh sách ứng viên thuộc từng truy vấn và tính lại trung bình NDCG@K |
| Hồi quy, MAE/RMSE | Lấy mẫu lại từng quan sát độc lập và **tính lại metric**; RMSE là căn của MSE tổng hợp, không lấy trung bình căn sai số từng mẫu |
| Chuỗi thời gian/dự báo | Giữ phụ thuộc thời gian bằng block bootstrap, cửa sổ đánh giá hoặc backtesting theo giai đoạn; tránh trộn điểm thời gian như iid |
| Đồ thị và dữ liệu liên kết | Các nút/cạnh trong cùng đồ thị thường phụ thuộc; cân nhắc lấy mẫu theo đồ thị, thành phần hoặc cụm hợp lý; phụ thuộc xuyên cụm cần được xử lý riêng |

Trong bootstrap trên **test prediction đã cố định**, mô hình không được huấn luyện lại. Nếu mục tiêu là biến thiên do cả việc rút tập train và đào tạo lại mô hình, quy trình phải **lấy mẫu lại tập train, huấn luyện lại, và đánh giá phù hợp** trong từng lần lặp, với chi phí cao hơn. Hai câu hỏi thống kê cần được đặt rõ trước khi chọn thủ tục bootstrap.

## 6. Phân rã bất định: dữ liệu, seed và tương quan

Khi kết quả phụ thuộc cả dữ liệu `D` và ngẫu nhiên huấn luyện `S`, định luật phương sai toàn phần cho:

$$
\operatorname{Var}_{D,S}(R)
=
\mathbb{E}_{D}\!\left[\operatorname{Var}_{S}(R\mid D)\right]
+
\operatorname{Var}_{D}\!\left(\mathbb{E}_{S}[R\mid D]\right).
$$

Hai thành phần lần lượt mô tả **dao động do seed khi dữ liệu đã cố định** và **dao động của hiệu năng kỳ vọng theo những bộ dữ liệu khác nhau**. Đây là cách hiểu khái niệm, không phải lời mời tách phương sai thành hai con số nếu thực nghiệm không có thiết kế đủ để ước lượng chúng.

Trong thực hành:

- **Nhiều seed, một split:** có thể mô tả độ ổn định của thuật toán với split đó. Không tự động suy ra CI trên mọi tập dữ liệu tương lai.
- **Một mô hình, nhiều mẫu bootstrap test:** mô tả bất định do lấy mẫu đánh giá, có điều kiện trên mô hình hiện tại. Không phản ánh khởi tạo huấn luyện.
- **Nhiều split và nhiều seed:** có thể quan sát hai tầng biến thiên, nhưng cần mô hình phân cấp, bootstrap phân tầng/đa tầng hoặc thiết kế phân tích thích hợp để tính CI chung.
- **Nhiều fold cross-validation:** các fold có thể dùng test khác nhau nhưng train set chồng lấn; không mặc nhiên coi các metric fold là các quan sát iid để áp dụng công thức t thông thường.

Một lỗi phổ biến là có **5 seed và 2.000 ảnh test**, rồi tuyên bố có `5\times2.000=10.000` quan sát độc lập. Năm mô hình dự đoán trên **cùng 2.000 ảnh**, nên các dự đoán có tương quan và không tạo ra 10.000 đơn vị thông tin độc lập. Đơn vị lặp thống kê phải khớp với câu hỏi đang suy luận.

### Ví dụ về tương quan trong dữ liệu

- Với ảnh y tế, nhiều ảnh của cùng bệnh nhân hoặc lần chụp tạo tương quan theo bệnh nhân.
- Với tiếng nói, nhiều câu từ cùng một người nói có điều kiện âm học chung.
- Với văn bản, các bản sao, đoạn trích cùng tài liệu hoặc bài viết của cùng tác giả có thể gần nhau.
- Với chuỗi thời gian, các thời điểm liền kề có tự tương quan; một dự báo 24 giờ có thể tạo 24 lỗi phụ thuộc.
- Với đồ thị, các nút nối với nhau có thể chia sẻ đặc trưng và nhãn; việc xáo trộn nút không biến chúng thành quan sát độc lập.

Phép chia train/test cũng phải tôn trọng những cấu trúc này nếu mục tiêu triển khai là đánh giá trên **bệnh nhân, người nói, tài liệu, khoảng thời gian hoặc đồ thị mới**.

## 7. Quy trình báo cáo kết quả thực nghiệm đáng tin cậy

### Bước 1. Xác định trước mục tiêu so sánh

Nêu rõ: hai mô hình A và B được so sánh về **metric chính** nào, trên đơn vị đánh giá nào, theo hướng lớn hơn hay nhỏ hơn là tốt hơn, và mức cải thiện bao nhiêu mới thực sự hữu ích. Ví dụ, giảm WER 0,1 điểm phần trăm có thể không bù nổi việc tăng gấp đôi độ trễ phục vụ.

Các metric phụ nên được công bố nhưng không tự động trở thành căn cứ khẳng định cải thiện. Thử nhiều metric, nhiều seed, nhiều bộ dữ liệu rồi chỉ báo cáo kết quả đẹp nhất gây **thiên lệch chọn lọc**.

### Bước 2. Khóa giao thức dữ liệu và mô hình

Ghi phiên bản tập dữ liệu, cách tiền xử lý, nguyên tắc chia train/validation/test, chính sách augmentation, cấu hình huấn luyện, cách chọn checkpoint và seed. Việc tinh chỉnh siêu tham số hoặc chọn checkpoint phải dựa trên train/validation thích hợp. **Test set được dành cho đánh giá cuối**, tránh điều chỉnh thiết kế lặp đi lặp lại theo số liệu test.

Ví dụ: so sánh hai mô hình dự báo nhu cầu phải dùng cùng mốc phát dự báo và cùng chân trời `H`; mô hình không được dùng thông tin chỉ xuất hiện sau mốc đó. Với phân loại ảnh y tế, các ảnh của cùng bệnh nhân không nên bị chia tùy tiện qua train và test nếu muốn khái quát hóa sang bệnh nhân mới.

### Bước 3. Chọn đơn vị lặp và phép ghép cặp

Nếu khảo sát ngẫu nhiên huấn luyện, chạy nhiều seed độc lập theo danh sách định trước. Với mô hình A/B, giữ cùng split và ghép theo seed hoặc điều kiện thử nghiệm khi có cơ sở. Nếu khảo sát sai số đánh giá, so sánh **cùng mẫu test** và dùng CI cho **chênh lệch metric** bằng phương pháp phù hợp; đừng chỉ nhìn hai CI riêng rẽ có chồng nhau hay không.

Đối với metric phi tuyến như F1, ROC-AUC hoặc NDCG, nên trực tiếp ước lượng phân phối của chênh lệch thông qua phép tái tính metric trên các mẫu ghép cặp, trong điều kiện bootstrap thích hợp. Với accuracy ghép cặp trên một tập test cố định, có thể dùng kiểm định McNemar cho số trường hợp A đúng/B sai và A sai/B đúng khi giả định cần thiết thỏa mãn.

### Bước 4. Báo cáo cả hiệu quả và bất định

Báo cáo nên có ít nhất:

| Thành phần | Mẫu mô tả |
|---|---|
| Dataset và split | “Test gồm 1.200 đoạn ghi âm từ 180 người nói, giữ nguyên nhóm người nói khi chia” |
| Metric chính | “WER; càng thấp càng tốt” |
| Đơn vị lặp | “Năm lần chạy độc lập theo seed trên một split cố định” |
| Ước lượng điểm | “WER trung bình A = ..., B = ...” |
| Độ phân tán | “SD qua seed = ...” |
| Chênh lệch và CI | “B trừ A = ...; CI 95% của chênh lệch theo các cặp seed = [...]” |
| Phạm vi suy luận | “CI phản ánh biến thiên theo seed, chưa tính bất định do tập test” |
| Chi phí & điều kiện | “Số tham số, thời gian huấn luyện, độ trễ suy luận, phần cứng, phiên bản mã” |

Không dùng cụm “đạt **95% độ tin cậy**” như một nhãn chất lượng mô hình. CI 95% mô tả quy tắc suy luận thống kê, không có nghĩa mô hình đúng 95% dự đoán, càng không bảo đảm mọi lần triển khai tương lai.

### Bước 5. Phân biệt ý nghĩa thống kê và ý nghĩa thực tế

Một chênh lệch có CI 95% không chứa 0 (theo giả định phù hợp) cho bằng chứng về **chênh lệch khác 0** trong thiết kế đã khảo sát. Nhưng mức chênh lệch có thể quá nhỏ để hữu ích. Ngược lại, CI rộng chứa cả cải thiện lớn lẫn suy giảm lớn chủ yếu báo hiệu **chưa đủ độ chính xác để ra quyết định**.

Khi kiểm tra hàng chục kiến trúc, learning rate, dataset và metric, xác suất gặp kết quả đẹp do chọn lọc tăng lên. Cần tiền định nghĩa tiêu chí chính, tách dữ liệu chọn mô hình khỏi dữ liệu đánh giá, hoặc sử dụng điều chỉnh cho nhiều phép so sánh khi muốn phát biểu suy luận đồng thời. Khoảng tin cậy cho từng metric/horizon riêng lẻ cũng không tự động trở thành **khoảng tin cậy đồng thời** cho tất cả chúng.

## 8. Độ rộng khoảng tin cậy và số lần lặp

Trong các điều kiện đơn giản, độ rộng CI cho trung bình tỷ lệ với `s/\sqrt n`. Điều đó cho thấy:

1. Khi **phương sai cao**, cần nhiều lần lặp hơn để ước lượng trung bình với cùng độ chính xác.
2. Khi **số lần lặp tăng**, CI thường hẹp hơn, nhưng lợi ích giảm dần theo căn bậc hai.
3. Khi các kết quả **phụ thuộc** hoặc dữ liệu không đại diện, tăng số quan sát danh nghĩa có thể không đem lại độ chính xác như công thức iid dự đoán.

Lập kế hoạch nên xuất phát từ **mức chênh lệch tối thiểu có ý nghĩa thực tế**, độ biến thiên được ước lượng qua thí nghiệm thăm dò, độ bao phủ mong muốn và chi phí chạy. Không tồn tại con số “đủ năm seed” hay “đủ 30 seed” cho mọi bài toán. Với mô hình đắt đỏ, một số lần lặp ít vẫn có thể dùng để khảo sát ban đầu, nhưng cần ghi rõ độ bất định và giới hạn của kết luận.

Nếu phân phối metric rất lệch, có trần/sàn hoặc nhiều giá trị trùng nhau, hãy xem đồ thị các kết quả, các ngoại lệ và kiểm tra độ nhạy với từng lần chạy trước khi tin vào công thức chuẩn. Với dự báo, cần thêm đánh giá trên nhiều thời điểm xuất phát và qua nhiều chế độ mùa vụ; chỉ dùng nhiều seed trên một cửa sổ thời gian sẽ bỏ qua thay đổi theo thời gian.

## 9. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây hiểu nhầm | Cách sửa |
|---|---|---|
| Công bố lần chạy tốt nhất trong 20 seed | Chọn phần may mắn, đánh giá quá cao kỳ vọng | Báo cáo trung bình, SD, CI và giao thức chọn seed |
| Dùng `s` thay cho `s/\sqrt n` khi lập CI trung bình | Nhầm độ dao động từng lần chạy với bất định của trung bình | Xác định tham số cần ước lượng và dùng SE phù hợp |
| Dùng `1{,}96` với mẫu rất nhỏ mà không kiểm tra giả định | Có thể đánh giá thấp độ bất định | Cân nhắc t, quan sát phân phối, tăng số lần chạy |
| Bootstrap từng ảnh khi nhiều ảnh cùng bệnh nhân | Bỏ qua phụ thuộc trong cụm, CI có thể quá hẹp | Bootstrap theo bệnh nhân/cụm thích hợp |
| Coi mọi fold CV là độc lập | Train set giữa fold chồng lấn, metric có tương quan | Dùng phân tích CV phù hợp; nêu rõ đơn vị và phạm vi suy luận |
| Tính CI từng mô hình rồi suy luận chỉ từ việc hai CI chồng nhau | Không ước lượng đúng độ bất định của chênh lệch | Tính CI trực tiếp cho `B-A`, ưu tiên ghép cặp |
| Dùng test để chọn mô hình sau nhiều vòng thử | Gây thiên lệch chọn lọc và lạc quan về test | Chọn trên validation, đánh giá cuối bằng test được giữ riêng |
| Kết luận “B hơn A ở mọi tình huống” từ một split | Chưa khảo sát thay đổi dữ liệu, thời gian, miền và triển khai | Giới hạn kết luận theo split và giao thức đã đo |

## 10. Bài luyện tập tự đối chiếu

Hãy tự giải thích câu trả lời bằng khái niệm **đại lượng đích, đơn vị lặp, nguồn biến thiên, SD, SE và CI**:

1. Huấn luyện một Transformer bốn lần, thu được F1 lần lượt `0{,}78; 0{,}80; 0{,}82; 0{,}80`. Tính trung bình, phương sai mẫu, SD và SE.
2. Một nhóm huấn luyện 20 seed trên cùng 3.000 ảnh test, rồi tính `20\times3.000` là 60.000 mẫu độc lập để tạo CI accuracy. Lập luận này có đúng không?
3. Với bài toán xếp hạng có 400 truy vấn, mỗi truy vấn gồm 10 tài liệu, nên bootstrap 4.000 tài liệu riêng lẻ hay bootstrap 400 truy vấn khi đo NDCG@5? Vì sao?
4. Hai mô hình được đánh giá trên cùng 500 đoạn ghi âm của 100 người nói. Làm thế nào để thiết kế CI cho chênh lệch WER phản ánh tương quan trong dữ liệu?
5. Một CI 95% cho chênh lệch MAE (B trừ A) là `[-0{,}08;\ 0{,}01]` giây. Có thể kết luận B luôn tốt hơn A không? Nếu cải thiện có ý nghĩa triển khai từ 0,05 giây trở lên thì nên xem xét điều gì?

<details>
<summary>Gợi ý lời giải</summary>

1. `\bar r=0{,}80`. Tổng bình phương sai lệch là `0{,}0008`, nên `s^2=0{,}0008/3\approx0{,}0002667`; `s\approx0{,}01633` và `\mathrm{SE}\approx0{,}00816`. Bốn lần chạy là một mẫu rất nhỏ để suy luận chính xác về trung bình.
2. **Không.** Cùng 3.000 ảnh được dùng lại, kết quả của 20 mô hình có tương quan theo độ khó ảnh. Phải tách bất định qua seed và bất định do mẫu test hoặc dùng mô hình đa tầng với thiết kế phù hợp.
3. Nên **bootstrap theo truy vấn**, giữ nhóm tài liệu và thứ tự ứng viên thuộc cùng truy vấn, sau đó tính lại metric. NDCG@5 được định nghĩa theo danh sách cho một truy vấn.
4. Nếu muốn khái quát sang người nói mới, lấy mẫu lại **100 người nói theo cụm**, giữ mọi đoạn ghi âm của người nói được chọn; dùng cùng các cụm được chọn cho A và B, tính lại WER của mỗi mô hình rồi lấy chênh lệch. Cần kiểm tra giả định độc lập giữa các người nói và cách tổng hợp WER phù hợp.
5. **Không.** Với MAE, nhỏ hơn là tốt; chênh lệch âm có lợi cho B, nhưng CI chứa 0 và cả giá trị dương. Khoảng cũng chứa mức giảm 0,05 giây, nên chưa loại trừ được cải thiện có ý nghĩa thực tế; cần đánh giá thêm độ chính xác mong muốn và chi phí thu thập thêm dữ liệu.

</details>

**Ghi nhớ:** Một báo cáo học sâu nên nói rõ **ước lượng cái gì**, **lặp lại đơn vị nào**, **biến thiên đến từ đâu**, **CI dựa trên giả định nào** và **kết luận chỉ áp dụng trong phạm vi nào**. Báo cáo trung bình mà thiếu độ phân tán, hoặc báo CI mà không nói rõ dữ liệu và phép lặp, đều chưa đủ cơ sở để so sánh kiến trúc và phương pháp huấn luyện.
