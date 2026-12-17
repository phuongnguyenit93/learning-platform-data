# So sánh có ghép cặp trên cùng tập đánh giá

Khi cần so sánh hai mô hình học máy, một cách công bằng là cho cả hai dự đoán trên **cùng những mẫu đánh giá**. Mỗi mẫu tạo thành một cặp kết quả: mô hình A dự đoán gì và mô hình B dự đoán gì trên cùng một đầu vào, với cùng nhãn tham chiếu. Thiết kế này gọi là **paired comparison** (so sánh có ghép cặp).

So sánh ghép cặp giữ lại thông tin mô hình nào tốt hơn trên từng mẫu. Với phân loại, ta có thể dùng McNemar test để kiểm tra sự khác biệt về tỷ lệ lỗi trên các cặp dự đoán. Với loss hoặc metric có thể tính theo từng mẫu, paired bootstrap và paired permutation test giúp ước lượng chênh lệch hiệu năng cùng độ bất định.

Bài học thuộc chương **Kiểm định và chia tập** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. So sánh có ghép cặp giúp đánh giá khác biệt giữa các mô hình trên cùng điều kiện, tránh bỏ qua sự tương quan do chúng được thử trên cùng mẫu.

Sau bài học, bạn có thể:

- Giải thích thiết kế so sánh có ghép cặp và vì sao cần cùng mẫu đánh giá.
- Phân biệt bảng đồng thuận/bất đồng của hai bộ dự đoán.
- Tính và diễn giải McNemar test cho phân loại.
- Dùng paired bootstrap để ước lượng khoảng tin cậy của chênh lệch metric.
- Dùng paired permutation test cho chênh lệch loss theo từng mẫu.
- Chọn kiểm định phù hợp với loại metric và giả định dữ liệu.
- Phân biệt ý nghĩa thống kê với ý nghĩa thực tiễn.
- Kiểm soát nhiều phép so sánh và tránh dùng test để chọn mô hình lặp đi lặp lại.
- Nhận biết các trường hợp dữ liệu nhóm, thời gian hoặc nhiều lần chạy cần thiết kế ghép cặp khác.
- Viết quy trình Python để so sánh hai mô hình trên cùng tập đánh giá.

## 1. Vì sao cần so sánh có ghép cặp?

Giả sử mô hình A và mô hình B đều được đánh giá trên 200 yêu cầu hỗ trợ có nhãn. Mỗi mô hình tạo một dự đoán cho từng yêu cầu. Kết quả của hai mô hình trên một yêu cầu có liên quan với nhau vì:

- Cả hai cùng nhận một đầu vào.
- Cả hai được so với cùng một nhãn thật.
- Một mẫu có thể dễ đối với cả hai hoặc khó đối với cả hai.

Nếu chỉ so sánh hai accuracy tổng thể, ta biết số mẫu đúng của mỗi mô hình nhưng không biết chúng đúng/sai trên cùng những mẫu nào.

Ví dụ, hai mô hình đều đúng 90% có thể:

- Cùng đúng và cùng sai gần như trên mọi mẫu.
- Hoặc đúng trên hai nhóm mẫu khác nhau, tức có nhiều trường hợp một mô hình sửa được lỗi của mô hình kia.

Hai tình huống có cùng accuracy nhưng mang thông tin khác nhau về khác biệt giữa các mô hình.

### 1.1. Cặp quan sát

Với mỗi mẫu i, ta ghi nhận:

$$
(Y_i,\hat Y_{A,i},\hat Y_{B,i}).
$$

Trong đó \(Y_i\) là nhãn tham chiếu; \(\hat Y_{A,i}\) và \(\hat Y_{B,i}\) là dự đoán của hai mô hình. Điều quan trọng là chỉ số i phải trỏ đến cùng một mẫu ở cả hai mô hình.

Với loss theo từng mẫu, ta có:

$$
d_i=L_{A,i}-L_{B,i}.
$$

Nếu loss thấp hơn là tốt hơn:

- \(d_i>0\): mô hình B có loss thấp hơn trên mẫu i.
- \(d_i<0\): mô hình A có loss thấp hơn trên mẫu i.
- \(d_i=0\): hai mô hình có loss bằng nhau trên mẫu i.

Chênh lệch trung bình:

$$
\bar d=\frac1n\sum_{i=1}^{n}d_i.
$$

Đây là đại lượng trực tiếp cần ước lượng và kiểm định. Dấu của d phải được định nghĩa rõ; không được đổi thứ tự mô hình giữa các phần phân tích.

## 2. Thiết kế đánh giá ghép cặp đúng

Một phép so sánh đáng tin cậy cần tuân thủ các điều kiện:

1. Cùng tập mẫu đánh giá và cùng thứ tự định danh mẫu.
2. Cùng nhãn tham chiếu, cùng cách xử lý dữ liệu và cùng quy tắc tính metric.
3. Cả hai mô hình được huấn luyện mà không dùng nhãn của tập đánh giá.
4. Siêu tham số, ngưỡng phân loại và quy trình tiền xử lý được chọn trước khi mở kết quả test cuối.
5. Lưu dự đoán hoặc loss theo từng mẫu, không chỉ lưu metric tổng hợp.

### 2.1. Tập đánh giá độc lập

Nếu dùng tập test cuối cùng, không được tiếp tục điều chỉnh mô hình dựa trên kết quả kiểm định của test. Nếu kiểm định cho thấy A tốt hơn B rồi nhóm quay lại sửa A nhiều lần, tập test đã tham gia lựa chọn mô hình và không còn là đánh giá cuối độc lập.

Trong quá trình phát triển, có thể dùng validation hoặc nested cross-validation để chọn cấu hình. Sau khi khóa quy trình, dùng test một lần cho báo cáo cuối.

### 2.2. Ghép cặp theo định danh, không chỉ theo vị trí

Trước khi tính kiểm định, cần bảo đảm dự đoán A và B khớp cùng sample ID. Nếu một mô hình thiếu dự đoán cho một số mẫu, phải xử lý theo quy tắc định trước: chỉ giữ giao các ID hợp lệ và báo số mẫu bị loại, hoặc sửa pipeline để cả hai mô hình dự đoán đủ cùng tập.

Không được ghép hai mảng theo vị trí nếu thứ tự mẫu đã thay đổi độc lập.

### 2.3. Cùng dữ liệu chưa có nghĩa là mọi yếu tố đều giống nhau

So sánh ghép cặp kiểm soát độ khó của từng mẫu đánh giá. Nó không tự kiểm soát khác biệt do:

- Khác ngân sách huấn luyện hoặc dữ liệu train.
- Khác quy trình tiền xử lý.
- Khác số lần tuning.
- Khác seed huấn luyện.
- Khác cách chọn ngưỡng hoặc hậu xử lý.

Những yếu tố này cần được thiết kế và ghi nhận riêng để kết luận đúng phạm vi.

## 3. Bảng đồng thuận và bất đồng cho phân loại

Với phân loại nhị phân hoặc đa lớp, trước tiên chuyển mỗi dự đoán thành biến đúng/sai so với nhãn thật. Ta có bảng 2×2:

Với bài toán đa lớp, cách chuyển đúng/sai này kiểm định khác biệt về accuracy tổng thể. Nó không tự cho biết mô hình nào tốt hơn trên từng lớp; nếu cần kết luận theo lớp, phải định nghĩa phép so sánh riêng và lưu ý hiệu chỉnh nhiều phép thử.

| | Mô hình B đúng | Mô hình B sai |
| --- | ---: | ---: |
| **Mô hình A đúng** | \(n_{11}\): cả hai đúng | \(b\): A đúng, B sai |
| **Mô hình A sai** | \(c\): A sai, B đúng | \(n_{00}\): cả hai sai |

Hai ô đường chéo biểu thị số mẫu hai mô hình cùng kết quả đúng hoặc cùng sai. Hai ô ngoài đường chéo biểu thị các trường hợp bất đồng.

Accuracy của A:

$$
\operatorname{Acc}_A=\frac{n_{11}+b}{n}.
$$

Accuracy của B:

$$
\operatorname{Acc}_B=\frac{n_{11}+c}{n}.
$$

Chênh lệch accuracy:

$$
\operatorname{Acc}_A-\operatorname{Acc}_B
=\frac{b-c}{n}.
$$

Vì vậy, khác biệt accuracy chỉ phụ thuộc hai ô bất đồng b và c. Các mẫu cả hai cùng đúng hoặc cùng sai không tạo ra chênh lệch accuracy giữa hai mô hình.

## 4. McNemar test

McNemar test là kiểm định dành cho hai kết quả nhị phân có ghép cặp. Trong so sánh bộ phân loại, mỗi mẫu được chuyển thành đúng/sai của A và đúng/sai của B.

Giả thuyết không:

$$
H_0:\Pr(A\text{ đúng},B\text{ sai})
=\Pr(A\text{ sai},B\text{ đúng}).
$$

Tương đương, dưới giả thuyết không, hai hướng bất đồng có xác suất như nhau. Giả thuyết đối hai phía là hai xác suất này khác nhau.

### 4.1. Thống kê McNemar

Khi số trường hợp bất đồng đủ lớn, thống kê xấp xỉ chi-square một bậc tự do:

$$
\chi^2=\frac{(b-c)^2}{b+c}.
$$

Một hiệu chỉnh liên tục thường dùng:

$$
\chi^2_{cc}
=\frac{(|b-c|-1)^2}{b+c}.
$$

Với mẫu bất đồng nhỏ, xấp xỉ chi-square có thể không chính xác. Khi đó nên dùng McNemar exact test, dựa trên phân phối nhị thức với \(b+c\) trường hợp bất đồng và xác suất 0,5 dưới \(H_0\).

### 4.2. Ví dụ tính tay

Hai mô hình A và B được đánh giá trên cùng 200 yêu cầu. Bảng kết quả:

| | B đúng | B sai | Tổng |
| --- | ---: | ---: | ---: |
| **A đúng** | 160 | 24 | 184 |
| **A sai** | 10 | 6 | 16 |
| **Tổng** | 170 | 30 | 200 |

Accuracy:

$$
\operatorname{Acc}_A=\frac{184}{200}=0,92,
\qquad
\operatorname{Acc}_B=\frac{170}{200}=0,85.
$$

A cao hơn B 7 điểm phần trăm. Các trường hợp bất đồng là \(b=24\) và \(c=10\).

Thống kê có hiệu chỉnh liên tục:

$$
\chi^2_{cc}
=\frac{(|24-10|-1)^2}{24+10}
=\frac{169}{34}
\approx4,97.
$$

Với một bậc tự do, p-value xấp xỉ 0,026. Ở mức ý nghĩa 0,05, ta bác bỏ giả thuyết không theo kiểm định xấp xỉ có hiệu chỉnh. Dữ liệu cung cấp bằng chứng rằng tỷ lệ bất đồng theo hai hướng không cân bằng.

Kết luận cần nêu cả chênh lệch 7 điểm phần trăm và kiểm định. P-value không cho biết mức cải thiện có đủ quan trọng với nghiệp vụ hay không.

### 4.3. Khi nào dùng exact test?

Nếu \(b+c\) nhỏ, dùng exact binomial/McNemar test thay cho xấp xỉ chi-square. Trực giác là trong các trường hợp bất đồng, số lần A thắng có phân phối nhị thức với xác suất 0,5 dưới \(H_0\).

Không dùng tổng số mẫu n làm cỡ mẫu cho kiểm định này; thông tin về khác biệt nằm ở số trường hợp bất đồng \(b+c\).

Với ví dụ \(b=24,c=10\), exact two-sided binomial test cho p xấp xỉ 0,0243; giá trị này gần với kết quả xấp xỉ có hiệu chỉnh liên tục 0,026.

## 5. Paired bootstrap cho chênh lệch metric

McNemar phù hợp với so sánh đúng/sai của hai bộ phân loại. Với metric khác hoặc khi muốn khoảng tin cậy cho chênh lệch, có thể dùng paired bootstrap.

Quy trình:

1. Có n mẫu đánh giá và kết quả của cả A, B trên từng mẫu.
2. Lấy ngẫu nhiên n chỉ số mẫu có hoàn lại.
3. Dùng cùng bộ chỉ số lấy mẫu cho A và B.
4. Tính metric A, metric B và chênh lệch ở mẫu bootstrap.
5. Lặp nhiều lần để tạo phân phối bootstrap của chênh lệch.
6. Lấy các phân vị để tạo khoảng tin cậy.

Điểm cốt yếu là phải lấy mẫu theo **cặp**. Nếu bootstrap riêng hai mô hình, cấu trúc tương quan theo mẫu bị phá vỡ và độ bất định của chênh lệch có thể bị ước lượng sai.

### 5.1. Khoảng tin cậy của chênh lệch accuracy

Định nghĩa:

$$
\Delta=\operatorname{Acc}_A-\operatorname{Acc}_B.
$$

Nếu khoảng tin cậy 95% của \(\Delta\) không chứa 0, đây là bằng chứng về khác biệt ở mức tương ứng với phương pháp khoảng tin cậy đã dùng. Nếu khoảng tin cậy chứa 0, dữ liệu chưa cung cấp bằng chứng đủ rõ về hướng chênh lệch; không có nghĩa hai mô hình chắc chắn tương đương.

### 5.2. Code paired bootstrap

Giả sử y_test, pred_a và pred_b đã được tạo trước trên cùng tập mẫu, cùng thứ tự sample ID. Hàm dưới đây chỉ thực hiện resampling và tính chênh lệch accuracy.

~~~python
import numpy as np


def paired_bootstrap_accuracy(
    y_true,
    pred_a,
    pred_b,
    n_boot=10000,
    seed=42,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Ba mảng phải có cùng số mẫu")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá không được rỗng")
    if n_boot <= 0:
        raise ValueError("n_boot phải là số nguyên dương")

    correct_a = (pred_a == y_true).astype(float)
    correct_b = (pred_b == y_true).astype(float)
    paired_diff = correct_a - correct_b

    observed_diff = paired_diff.mean()
    rng = np.random.default_rng(seed)
    n = len(y_true)
    boot_diffs = np.empty(n_boot)

    for b in range(n_boot):
        # Cùng chỉ số được áp dụng cho kết quả của cả hai mô hình.
        idx = rng.integers(0, n, size=n)
        boot_diffs[b] = paired_diff[idx].mean()

    ci_low, ci_high = np.quantile(
        boot_diffs,
        [0.025, 0.975],
    )
    return observed_diff, (ci_low, ci_high)


delta, ci = paired_bootstrap_accuracy(
    y_test,
    pred_a,
    pred_b,
)
print("Accuracy difference A - B:", delta)
print("Paired bootstrap 95% CI:", ci)
~~~

Với định nghĩa A trừ B, delta dương có lợi cho A. Khoảng tin cậy được tính trực tiếp trên chênh lệch theo cặp, không phải lấy khoảng tin cậy accuracy của A trừ khoảng tin cậy accuracy của B.

### 5.3. Bootstrap cho metric khác

Nếu metric có thể tính trên một tập mẫu bất kỳ, mỗi lần bootstrap cần tính metric của A và B trên cùng chỉ số, sau đó lấy hiệu:

$$
\Delta^{*(r)}
=M_A^{*(r)}-M_B^{*(r)}.
$$

Ví dụ có thể dùng macro-F1, AUC hoặc mean loss. Với metric như AUC hoặc macro-F1, không nên lấy hiệu các đóng góp từng mẫu nếu metric không phân rã thành tổng theo từng mẫu; hãy tính lại toàn bộ metric trên mỗi mẫu bootstrap.

Percentile interval là cách đơn giản để minh họa. Với phân phối lệch hoặc mẫu nhỏ, có thể cân nhắc BCa interval và kiểm tra độ ổn định theo số lần bootstrap.

## 6. Paired permutation test cho loss

Khi mỗi mẫu có một loss riêng cho A và B, định nghĩa:

$$
d_i=L_{A,i}-L_{B,i}.
$$

Ta kiểm tra liệu chênh lệch trung bình quan sát được có lớn bất thường so với phân phối dưới giả thuyết không.

Một paired permutation test có thể hoán đổi nhãn A/B trong từng cặp. Với chênh lệch, phép hoán đổi tương đương đổi dấu \(d_i\) ngẫu nhiên:

$$
d_i^*=s_i d_i,\qquad s_i\in\{-1,+1\}.
$$

Thống kê kiểm định có thể là trị tuyệt đối của chênh lệch trung bình:

$$
T_{obs}=|\bar d|.
$$

Ở mỗi lần hoán vị, tính \(T^*=|\operatorname{mean}(d_i^*)|\). P-value hai phía là tỷ lệ hoán vị có thống kê ít nhất lớn bằng quan sát. Khi lấy mẫu hoán vị Monte Carlo, dùng hiệu chỉnh cộng 1 ở cả tử và mẫu để tránh p-value bằng 0.

### 6.1. Ví dụ code paired permutation

loss_a và loss_b là hai vector loss theo từng mẫu, được tính từ cùng đầu vào và nhãn tham chiếu, theo cùng một thứ tự.

~~~python
import numpy as np


def paired_permutation_test(
    loss_a,
    loss_b,
    n_perm=10000,
    seed=42,
):
    loss_a = np.asarray(loss_a, dtype=float)
    loss_b = np.asarray(loss_b, dtype=float)

    if loss_a.shape != loss_b.shape:
        raise ValueError("Hai mảng loss phải cùng shape")
    if loss_a.ndim != 1 or len(loss_a) == 0:
        raise ValueError("Loss phải là hai mảng một chiều không rỗng")
    if n_perm <= 0:
        raise ValueError("n_perm phải là số nguyên dương")

    diff = loss_a - loss_b
    observed = abs(diff.mean())
    rng = np.random.default_rng(seed)
    count = 0

    for _ in range(n_perm):
        signs = rng.choice([-1.0, 1.0], size=len(diff))
        permuted_stat = abs((signs * diff).mean())
        if permuted_stat >= observed:
            count += 1

    p_value = (count + 1) / (n_perm + 1)
    return diff.mean(), p_value


mean_loss_diff, p_value = paired_permutation_test(
    loss_a,
    loss_b,
)
print("Mean loss difference A - B:", mean_loss_diff)
print("Paired permutation p-value:", p_value)
~~~

Nếu loss thấp hơn là tốt hơn, mean_loss_diff dương nghĩa là B có loss thấp hơn trung bình. Kiểm định này cần các cặp quan sát độc lập giữa các đơn vị lấy mẫu và giả định có thể hoán đổi A/B trong mỗi cặp dưới giả thuyết không. Nếu dữ liệu có nhóm, phải hoán đổi ở cấp nhóm phù hợp thay vì tùy tiện ở cấp hàng.

## 7. Chọn kiểm định theo loại kết quả

| Dữ liệu so sánh | Câu hỏi | Phương pháp thường dùng |
| --- | --- | --- |
| Đúng/sai của hai classifier trên cùng mẫu | Hai tỷ lệ lỗi có khác nhau không? | McNemar test |
| Metric tổng hợp như accuracy, F1, AUC | Chênh lệch metric và độ bất định là bao nhiêu? | Paired bootstrap |
| Loss theo từng mẫu | Chênh lệch loss có khác 0 không? | Paired permutation, paired t-test hoặc Wilcoxon signed-rank tùy giả định |
| Nhiều mô hình trên nhiều bộ dữ liệu độc lập | Mô hình nào có hiệu năng trung bình tốt hơn qua bộ dữ liệu? | Kiểm định ghép cặp theo dataset và hiệu chỉnh nhiều phép thử |

### 7.1. Paired t-test

Với mỗi mẫu độc lập i, tính chênh lệch \(d_i\). Paired t-test kiểm tra:

$$
H_0:\mathbb E[d_i]=0.
$$

Thống kê:

$$
t=\frac{\bar d}{s_d/\sqrt n},
$$

trong đó \(s_d\) là độ lệch chuẩn mẫu của các chênh lệch. Kiểm định này dựa trên giả định các chênh lệch giữa các đơn vị lấy mẫu độc lập; phân phối của chênh lệch nên gần chuẩn hoặc cỡ mẫu đủ lớn để xấp xỉ phù hợp.

Không dùng independent/unpaired t-test cho hai vector loss trên cùng mẫu vì cách đó bỏ qua cấu trúc ghép cặp.

### 7.2. Wilcoxon signed-rank

Wilcoxon signed-rank là lựa chọn phi tham số cho dữ liệu ghép cặp khi không muốn dựa vào giả định chuẩn của paired t-test. Phương pháp xếp hạng độ lớn tuyệt đối của chênh lệch và dùng dấu của chúng.

Kiểm định này có giả định riêng, thường cần phân phối chênh lệch có tính đối xứng để diễn giải như kiểm định vị trí. Nếu giả định không phù hợp, có thể cân nhắc sign test hoặc paired permutation phù hợp với thiết kế.

### 7.3. Không phải metric nào cũng có loss theo từng mẫu

Accuracy có thể phân rã thành biến đúng/sai theo mẫu. Log-loss, Brier score và nhiều loss khác cũng có thể tính từng mẫu. Nhưng AUC, macro-F1 và một số metric tổng hợp không phải trung bình đơn giản của đóng góp từng mẫu. Với các metric này, bootstrap phải tính lại metric trên toàn bộ mẫu bootstrap.

## 8. Ý nghĩa thống kê và ý nghĩa thực tiễn

Một p-value nhỏ không có nghĩa cải thiện lớn hoặc hữu ích. Khi n rất lớn, chênh lệch nhỏ cũng có thể có ý nghĩa thống kê. Khi n nhỏ, một cải thiện có ý nghĩa thực tiễn vẫn có thể có khoảng tin cậy rộng.

Báo cáo nên có:

- Metric của từng mô hình.
- Chênh lệch tuyệt đối, ví dụ +2,4 điểm phần trăm accuracy.
- Khoảng tin cậy của chênh lệch.
- Kiểm định và p-value nếu phù hợp.
- Ngưỡng cải thiện tối thiểu có ý nghĩa với nghiệp vụ.
- Số mẫu đánh giá và số cặp bất đồng nếu dùng McNemar.

Ví dụ, cải thiện recall của lớp nguy hiểm từ 0,80 lên 0,83 có thể đáng giá nếu giảm đáng kể số trường hợp bị bỏ sót, dù mức tăng accuracy tổng thể nhỏ. Ngược lại, tăng accuracy 0,1 điểm phần trăm có thể không đáng để tăng gấp đôi chi phí suy luận.

### 8.1. Khoảng tin cậy của chênh lệch

Ưu tiên báo khoảng tin cậy trực tiếp của \(\Delta=M_A-M_B\). Không suy ra khác biệt bằng cách xem hai khoảng tin cậy riêng của A và B có chồng lấp hay không; quy tắc chồng lấp đó không tương đương kiểm định chênh lệch ghép cặp.

### 8.2. Không diễn giải p-value như xác suất mô hình đúng

P-value là xác suất, giả sử giả thuyết không và các giả định kiểm định đúng, quan sát được thống kê ít nhất cực đoan như kết quả hiện tại. Nó không phải xác suất A tốt hơn B, cũng không đo xác suất kết quả sẽ lặp lại trong mọi môi trường.

## 9. Nhiều phép so sánh và chọn mô hình

Nếu so sánh nhiều mô hình hoặc nhiều metric, số cơ hội thu được p-value nhỏ do ngẫu nhiên tăng lên. Cần xác định trước phép so sánh chính và xử lý multiple testing.

Một lựa chọn phổ biến là Holm correction:

1. Sắp xếp các p-value từ nhỏ đến lớn.
2. So sánh lần lượt với mức alpha chia cho số phép thử còn lại.
3. Dừng khi không còn bác bỏ được giả thuyết không theo quy tắc Holm.

Nếu mục tiêu là khám phá nhiều mô hình, có thể dùng false discovery rate như Benjamini–Hochberg, nhưng phải nói rõ đây là phân tích khám phá. Không được chỉ báo p-value nhỏ nhất trong hàng chục phép thử mà bỏ qua các phép còn lại.

## 10. Dữ liệu phụ thuộc, nhóm và nhiều lần chạy

So sánh ghép cặp trên cùng mẫu không tự động bảo đảm các mẫu độc lập với nhau. Giả định độc lập giữa đơn vị lấy mẫu vẫn quan trọng đối với bootstrap và nhiều kiểm định.

### 10.1. Nhiều bản ghi cùng một đối tượng

Nếu mỗi khách hàng, bệnh nhân hoặc thiết bị có nhiều dòng dữ liệu, các dòng trong cùng nhóm có thể tương quan. Bootstrap từng dòng sẽ đánh giá thấp độ bất định vì xem các dòng như độc lập.

Hãy resample theo group ID: lấy mẫu khách hàng/bệnh nhân/thiết bị, rồi giữ tất cả bản ghi của nhóm được chọn. Đơn vị lấy mẫu phải phản ánh đơn vị mà ta muốn khái quát hóa.

### 10.2. Dữ liệu thời gian

Nếu các mẫu gần nhau theo thời gian có tương quan, hoán vị hoặc bootstrap ngẫu nhiên từng hàng có thể phá vỡ cấu trúc. Có thể cần block bootstrap hoặc thiết kế đánh giá theo các khoảng thời gian độc lập, tùy quá trình sinh dữ liệu.

### 10.3. Nhiều seed huấn luyện

Hai mô hình có thể biến thiên theo seed, thứ tự batch hoặc khởi tạo. Nếu muốn kết luận về toàn bộ quy trình huấn luyện chứ không chỉ hai checkpoint cụ thể, cần lặp nhiều seed cho cả A và B theo thiết kế ghép cặp hợp lý. Khi đó phải phân biệt biến thiên giữa seed và biến thiên giữa mẫu đánh giá.

### 10.4. So sánh trên các fold cross-validation

Các fold trong k-fold cross-validation không độc lập hoàn toàn vì tập train của chúng chồng lấp. Không nên coi k chênh lệch score theo fold là k quan sát độc lập rồi áp dụng paired t-test thông thường mà không xem xét phụ thuộc.

Nếu dùng cross-validation để so sánh thuật toán, hãy chọn thủ tục kiểm định được thiết kế cho kết quả resampling phụ thuộc, hoặc dùng nested/repeated CV và báo giới hạn của ước lượng. Tập test độc lập vẫn là lựa chọn rõ ràng để xác nhận cuối cùng nếu có đủ dữ liệu.

## 11. Cài đặt McNemar test bằng Python

Ví dụ sau tạo bảng đúng/sai từ hai vector dự đoán, sau đó chạy kiểm định McNemar có hiệu chỉnh liên tục và exact binomial test trên các cặp bất đồng.
Các dự đoán y_test, pred_a và pred_b phải thuộc cùng tập đánh giá và đã được căn chỉnh theo sample ID. Cài đặt cần SciPy và statsmodels.

~~~python
import numpy as np
from scipy.stats import binomtest
from statsmodels.stats.contingency_tables import mcnemar


def compare_classifiers_mcnemar(y_true, pred_a, pred_b):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Ba mảng phải có cùng số mẫu")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá không được rỗng")

    a_correct = pred_a == y_true
    b_correct = pred_b == y_true

    both_correct = np.sum(a_correct & b_correct)
    a_only_correct = np.sum(a_correct & ~b_correct)
    b_only_correct = np.sum(~a_correct & b_correct)
    both_wrong = np.sum(~a_correct & ~b_correct)

    table = np.array([
        [both_correct, a_only_correct],
        [b_only_correct, both_wrong],
    ])

    b = int(a_only_correct)
    c = int(b_only_correct)
    discordant = b + c

    if discordant == 0:
        asymptotic_stat = 0.0
        asymptotic_p = 1.0
        exact_p = 1.0
    else:
        asymptotic = mcnemar(
            table,
            exact=False,
            correction=True,
        )
        asymptotic_stat = asymptotic.statistic
        asymptotic_p = asymptotic.pvalue
        exact_p = binomtest(
            min(b, c),
            n=discordant,
            p=0.5,
            alternative="two-sided",
        ).pvalue

    return {
        "table": table,
        "accuracy_a": a_correct.mean(),
        "accuracy_b": b_correct.mean(),
        "accuracy_difference_a_minus_b": (
            a_correct.mean() - b_correct.mean()
        ),
        "discordant_a_only": b,
        "discordant_b_only": c,
        "mcnemar_chi2_corrected": asymptotic_stat,
        "mcnemar_p_corrected": asymptotic_p,
        "mcnemar_exact_p": exact_p,
    }


result = compare_classifiers_mcnemar(
    y_test,
    pred_a,
    pred_b,
)
for key, value in result.items():
    print(key, value)
~~~

Trong bảng trả về, ô trên bên phải là số mẫu A đúng/B sai; ô dưới bên trái là số mẫu A sai/B đúng. Exact test hữu ích khi tổng hai ô này nhỏ. Nếu cả hai mô hình luôn cùng đúng hoặc cùng sai, không có cặp bất đồng và không có bằng chứng về khác biệt accuracy từ tập mẫu đó.

## 12. Cách diễn giải kết quả và viết báo cáo

Một báo cáo so sánh ghép cặp nên trả lời lần lượt:

1. Hai mô hình được đánh giá trên bao nhiêu mẫu và cách chọn mẫu là gì?
2. Metric chính được định nghĩa thế nào, chiều tốt hơn là gì?
3. Chênh lệch quan sát được là bao nhiêu và theo hướng nào?
4. Phương pháp kiểm định/khoảng tin cậy nào được dùng, cùng giả định chính?
5. Kết quả có ý nghĩa thống kê không?
6. Mức cải thiện có ý nghĩa thực tiễn không?
7. Có giới hạn nào do nhóm, thời gian, seed hoặc lựa chọn mô hình?

### 12.1. Mẫu báo cáo McNemar

Ví dụ với bảng ở phần 4:

> Trên cùng 200 mẫu đánh giá, mô hình A đạt accuracy 92%, mô hình B đạt 85%, chênh lệch A − B là 7 điểm phần trăm. Có 24 mẫu chỉ A dự đoán đúng và 10 mẫu chỉ B dự đoán đúng. McNemar với hiệu chỉnh liên tục cho \(\chi^2(1)=4,97\), \(p\approx0,026\). Kết quả cung cấp bằng chứng về khác biệt accuracy ở mức ý nghĩa 0,05; mức cải thiện có đáng triển khai hay không cần đánh giá thêm theo chi phí và yêu cầu nghiệp vụ.

### 12.2. Mẫu báo cáo bootstrap

> Trên cùng tập đánh giá, chênh lệch macro-F1 A − B là +0,024. Paired bootstrap với 10.000 lần lấy mẫu cho khoảng tin cậy 95% là [0,008; 0,039]. Kết quả gợi ý A có macro-F1 cao hơn; việc lựa chọn mô hình còn xét chi phí suy luận, độ ổn định theo nhóm và mức cải thiện tối thiểu cần đạt.

Các con số trong mẫu báo cáo bootstrap chỉ minh họa cách trình bày, không phải kết quả thực nghiệm của một bộ dữ liệu cụ thể.

### 12.3. Không diễn giải p-value như xác suất mô hình đúng

P-value là xác suất, giả sử giả thuyết không và các giả định kiểm định đúng, quan sát được thống kê ít nhất cực đoan như kết quả hiện tại. Nó không phải xác suất A tốt hơn B, cũng không đo xác suất kết quả sẽ lặp lại trong mọi môi trường.

## 13. Nhiều phép so sánh và chọn mô hình

Nếu so sánh nhiều mô hình hoặc nhiều metric, số cơ hội thu được p-value nhỏ do ngẫu nhiên tăng lên. Cần xác định trước phép so sánh chính và xử lý multiple testing.

Một lựa chọn phổ biến là Holm correction:

1. Sắp xếp các p-value từ nhỏ đến lớn.
2. So sánh lần lượt với mức alpha chia cho số phép thử còn lại.
3. Dừng khi không còn bác bỏ được giả thuyết không theo quy tắc Holm.

Nếu mục tiêu là khám phá nhiều mô hình, có thể dùng false discovery rate như Benjamini–Hochberg, nhưng phải nói rõ đây là phân tích khám phá. Không được chỉ báo p-value nhỏ nhất trong hàng chục phép thử mà bỏ qua các phép còn lại.

## 14. Dữ liệu phụ thuộc, nhóm và nhiều lần chạy

So sánh ghép cặp trên cùng mẫu không tự động bảo đảm các mẫu độc lập với nhau. Giả định độc lập giữa đơn vị lấy mẫu vẫn quan trọng đối với bootstrap và nhiều kiểm định.

### 14.1. Nhiều bản ghi cùng một đối tượng

Nếu mỗi khách hàng, bệnh nhân hoặc thiết bị có nhiều dòng dữ liệu, các dòng trong cùng nhóm có thể tương quan. Bootstrap từng dòng sẽ đánh giá thấp độ bất định vì xem các dòng như độc lập.

Hãy resample theo group ID: lấy mẫu khách hàng/bệnh nhân/thiết bị, rồi giữ tất cả bản ghi của nhóm được chọn. Đơn vị lấy mẫu phải phản ánh đơn vị mà ta muốn khái quát hóa.

### 14.2. Dữ liệu thời gian

Nếu các mẫu gần nhau theo thời gian có tương quan, hoán vị hoặc bootstrap ngẫu nhiên từng hàng có thể phá vỡ cấu trúc. Có thể cần block bootstrap hoặc thiết kế đánh giá theo các khoảng thời gian độc lập, tùy quá trình sinh dữ liệu.

### 14.3. Nhiều seed huấn luyện

Hai mô hình có thể biến thiên theo seed, thứ tự batch hoặc khởi tạo. Nếu muốn kết luận về toàn bộ quy trình huấn luyện chứ không chỉ hai checkpoint cụ thể, cần lặp nhiều seed cho cả A và B theo thiết kế ghép cặp hợp lý. Khi đó phải phân biệt biến thiên giữa seed và biến thiên giữa mẫu đánh giá.

### 14.4. So sánh trên các fold cross-validation

Các fold trong k-fold cross-validation không độc lập hoàn toàn vì tập train của chúng chồng lấp. Không nên coi k chênh lệch score theo fold là k quan sát độc lập rồi áp dụng paired t-test thông thường mà không xem xét phụ thuộc.

Nếu dùng cross-validation để so sánh thuật toán, hãy chọn thủ tục kiểm định được thiết kế cho kết quả resampling phụ thuộc, hoặc dùng nested/repeated CV và báo giới hạn của ước lượng. Tập test độc lập vẫn là lựa chọn rõ ràng để xác nhận cuối cùng nếu có đủ dữ liệu.

## 15. Quy trình so sánh hai mô hình trên cùng tập đánh giá

1. **Xác định câu hỏi:** metric chính, hướng tốt hơn và mức cải thiện có ý nghĩa thực tế.
2. **Khóa tập đánh giá:** xác định sample ID và nhãn tham chiếu; giữ test cuối khỏi quá trình tuning.
3. **Tạo dự đoán ghép cặp:** lưu y thật, dự đoán A, dự đoán B hoặc loss từng mẫu.
4. **Kiểm tra căn chỉnh:** xác nhận hai mô hình có kết quả trên cùng mẫu và cùng thứ tự ID.
5. **Tính hiệu ứng:** metric từng mô hình và chênh lệch tuyệt đối.
6. **Chọn phương pháp:** McNemar cho đúng/sai; paired bootstrap cho metric tổng hợp; paired permutation hoặc kiểm định phù hợp cho loss theo mẫu.
7. **Kiểm tra giả định:** độc lập giữa đơn vị lấy mẫu, nhóm, thời gian và số cặp bất đồng.
8. **Tính khoảng tin cậy/p-value:** dùng số lần bootstrap/permutation đủ lớn và ghi seed.
9. **Hiệu chỉnh nhiều phép thử:** nếu có nhiều mô hình hoặc metric, xác định phép chính và áp dụng correction phù hợp.
10. **Diễn giải:** báo effect size, uncertainty, p-value và ngưỡng ý nghĩa nghiệp vụ.
11. **Ra quyết định:** cân nhắc chất lượng, chi phí, độ trễ, công bằng và rủi ro triển khai.

### 15.1. Checklist trước khi kết luận

- Hai mô hình có được đánh giá trên cùng sample ID?
- Thứ tự dự đoán có được căn chỉnh với nhãn thật?
- Test có được giữ kín trong quá trình chọn mô hình?
- Metric có phù hợp mục tiêu và cùng chiều diễn giải?
- Đã lưu kết quả theo từng mẫu?
- Phương pháp kiểm định có đúng loại dữ liệu ghép cặp?
- McNemar có dùng đúng hai ô bất đồng?
- Bootstrap/permutation có giữ nguyên cặp?
- Có phụ thuộc theo nhóm hoặc thời gian cần resample theo block/group?
- Có báo chênh lệch, khoảng tin cậy, p-value và ý nghĩa thực tiễn?
- Có hiệu chỉnh nếu thực hiện nhiều phép so sánh?

## 16. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Thiết kế ghép cặp.** Vì sao nên đánh giá hai mô hình trên cùng mẫu thay vì dùng hai tập test khác nhau?

**Bài 2 — Bảng bất đồng.** Trong 100 mẫu, có 70 mẫu cả hai mô hình đúng, 12 mẫu A đúng/B sai, 8 mẫu A sai/B đúng và 10 mẫu cả hai sai. Tính accuracy của A, B và chênh lệch A − B.

**Bài 3 — McNemar.** Với b = 12 và c = 8, tính thống kê McNemar có hiệu chỉnh liên tục.

**Bài 4 — Exact test.** Vì sao nên cân nhắc exact McNemar khi b + c nhỏ?

**Bài 5 — Paired bootstrap.** Khi lấy mẫu bootstrap, vì sao phải dùng cùng chỉ số cho kết quả của A và B?

**Bài 6 — Paired permutation.** Với loss thấp hơn là tốt hơn và định nghĩa d = loss_A − loss_B, dấu d dương có nghĩa gì?

**Bài 7 — Metric tổng hợp.** Vì sao khi bootstrap AUC hoặc macro-F1 phải tính lại metric trên từng mẫu bootstrap thay vì lấy trung bình hiệu số đóng góp từng hàng?

**Bài 8 — Dữ liệu nhóm.** Một khách hàng có nhiều bản ghi. Vì sao bootstrap theo từng dòng có thể đánh giá thấp độ bất định? Nên lấy mẫu ở cấp nào?

**Bài 9 — Ý nghĩa kết quả.** P-value = 0,001 có đủ để kết luận mô hình A nên được triển khai không? Cần báo thêm những thông tin gì?

### Tự đối chiếu đáp án

1. Cùng mẫu giúp kiểm soát độ khó từng trường hợp và giữ lại thông tin hai mô hình bất đồng ở đâu; hai tập khác nhau gây thêm biến thiên do khác mẫu đánh giá.
2. Accuracy A = (70 + 12)/100 = 0,82. Accuracy B = (70 + 8)/100 = 0,78. Chênh lệch A − B = 0,04, tức 4 điểm phần trăm.
3. \(\chi^2_{cc}=(|12-8|-1)^2/(12+8)=9/20=0,45\).
4. Khi số cặp bất đồng nhỏ, xấp xỉ chi-square có thể kém chính xác; exact test dùng phân phối nhị thức có điều kiện trên tổng số cặp bất đồng.
5. Cùng chỉ số giữ cấu trúc cặp của từng mẫu. Lấy mẫu riêng phá vỡ tương quan giữa kết quả hai mô hình và làm sai độ bất định của chênh lệch.
6. Loss_A lớn hơn loss_B trên mẫu đó, tức B tốt hơn theo loss ở mẫu đó.
7. AUC và macro-F1 phụ thuộc toàn bộ tập dự đoán/nhãn và không phải trung bình đơn giản của đóng góp độc lập từng hàng. Mỗi bootstrap phải tính lại metric đầy đủ cho cả A và B trên cùng mẫu resample.
8. Các dòng của cùng khách hàng tương quan nên không phải đơn vị độc lập. Hãy bootstrap theo customer ID, giữ tất cả dòng của khách hàng được lấy.
9. Không. Cần xem chênh lệch metric, khoảng tin cậy, mức cải thiện tối thiểu có ý nghĩa, chi phí/độ trễ, độ ổn định theo nhóm và thiết kế đánh giá. P-value không đo lợi ích triển khai.

## Ghi nhớ

So sánh có ghép cặp đánh giá hai mô hình trên cùng mẫu và giữ lại thông tin bất đồng theo từng trường hợp. Với phân loại đúng/sai, McNemar test dựa trên hai ô bất đồng b và c. Với metric tổng hợp, paired bootstrap ước lượng khoảng tin cậy của chênh lệch bằng cách resample cùng chỉ số cho cả hai mô hình. Với loss theo mẫu, paired permutation có thể kiểm tra chênh lệch bằng cách hoán đổi trong từng cặp. Cần báo effect size, khoảng tin cậy, p-value và ý nghĩa thực tiễn; đồng thời xử lý đúng dữ liệu nhóm/thời gian, nhiều phép thử và giữ test độc lập khỏi quá trình lựa chọn mô hình.
