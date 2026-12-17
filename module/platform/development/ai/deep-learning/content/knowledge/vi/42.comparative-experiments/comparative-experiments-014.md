# Tổng hợp nhiều seed và phân biệt cải thiện ổn định với biến thiên ngẫu nhiên

> **Chương:** So sánh thực nghiệm  
> **Mô-đun:** AI_DEEP_LEARNING

Một mô hình đạt điểm validation hoặc test cao hơn trong một lần chạy chưa đủ để kết luận kiến trúc hay phương pháp mới tốt hơn. Kết quả huấn luyện mạng nơ-ron thay đổi theo random initialization, thứ tự minibatch, augmentation, dropout, sampling và một số phép toán không xác định hoàn toàn. Một lần chạy thuận lợi có thể tạo ra mức cải thiện không lặp lại ở lần chạy tiếp theo.

Để đánh giá độ ổn định, cần huấn luyện mỗi cấu hình với nhiều random seeds độc lập, tổng hợp kết quả bằng mean và standard deviation, rồi phân tích chênh lệch giữa các mô hình bằng confidence interval và effect size. Đồng thời, phải phân biệt hai nguồn bất định:

- **Biến thiên giữa các lần huấn luyện:** cùng protocol nhưng thay đổi seed, cho biết kết quả phụ thuộc mức nào vào randomness của training.
- **Bất định do tập đánh giá:** test set chỉ là một mẫu từ quần thể triển khai; bootstrap trên test examples hoặc independent groups giúp ước lượng mức bất định do việc lấy mẫu này.

Hai nguồn bất định trả lời hai câu hỏi khác nhau. Chạy thêm seeds không làm test set đại diện hơn cho quần thể; tăng số test examples cũng không cho biết quá trình huấn luyện có ổn định qua các lần khởi tạo hay không.

Bài học này trình bày cách thiết kế thí nghiệm nhiều seed, tổng hợp và so sánh kết quả, diễn giải statistical significance cùng practical significance, kiểm soát multiple comparisons và xây dựng báo cáo có thể tái lập cho các mô hình ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao cùng một cấu hình có thể cho kết quả khác nhau giữa các random seeds.
2. Phân biệt training variability với test-sample uncertainty và measurement noise.
3. Thiết kế nhiều runs với cùng dataset split, protocol và ngân sách.
4. Tính mean, sample standard deviation, standard error và confidence interval.
5. Thực hiện paired comparison khi thiết kế thí nghiệm cho phép ghép cặp.
6. Phân biệt effect size, statistical significance và practical significance.
7. Dùng bootstrap phù hợp cho test examples, groups và time-series blocks.
8. Kiểm soát multiple comparisons khi thử nhiều kiến trúc hoặc metric.
9. Ước lượng số seeds cần thiết từ pilot runs và mức cải thiện tối thiểu quan tâm.
10. Tổng hợp raw runs thành bảng mean ± std và báo cáo kết luận có điều kiện.

## 1. Vì sao kết quả thay đổi giữa các lần chạy?

### 1.1. Nguồn randomness trong deep learning

Ngay cả khi dataset, kiến trúc và hyperparameters giống nhau, kết quả vẫn có thể thay đổi bởi:

- **Parameter initialization:** weights được khởi tạo ngẫu nhiên.
- **Data shuffling:** thứ tự minibatch khác nhau làm thay đổi đường đi tối ưu.
- **Data augmentation:** crop, flip, noise, masking hoặc mixup có thể khác giữa các runs.
- **Dropout và stochastic layers:** mask ngẫu nhiên thay đổi trong training.
- **Sampling:** negative sampling, neighbor sampling hoặc replay buffer có thể khác.
- **Distributed execution:** thứ tự reduction hoặc scheduling có thể tạo sai khác số học.
- **Nondeterministic kernels:** một số phép toán GPU không bảo đảm kết quả bitwise giống nhau.
- **Early stopping:** noise trên validation có thể khiến checkpoint tốt nhất được chọn ở epoch khác nhau.

Vì loss landscape phi tuyến và quá trình tối ưu phụ thuộc trajectory, một khác biệt nhỏ lúc khởi tạo có thể dẫn đến checkpoint cuối khác nhau.

### 1.2. Seed không phải là một hyperparameter để tối ưu

Random seed dùng để tạo một lần chạy có thể tái lập trong cùng môi trường. Không nên thử nhiều seeds rồi chỉ báo seed có metric cao nhất. Làm như vậy biến randomness thành một vòng chọn mô hình và tạo winner's curse: kết quả được báo có xu hướng cao hơn hiệu năng kỳ vọng.

Quy trình đúng là:
1. Định trước danh sách seeds hoặc quy tắc sinh seeds.
2. Chạy tất cả seeds theo cùng protocol.
3. Giữ lại cả runs tốt, trung bình, xấu và thất bại.
4. Tổng hợp kết quả qua các runs hợp lệ theo tiêu chí đã định trước.
5. Báo số runs thực tế và lý do nếu có run bị loại.

Nếu phải chạy bù vì lỗi hạ tầng, ghi run thất bại và quy tắc chạy lại. Không được loại một run chỉ vì metric thấp.

### 1.3. Ba loại biến thiên cần tách

| Loại | Nguồn | Cách đánh giá |
| --- | --- | --- |
| Training variability | Initialization, shuffle, augmentation, stochastic optimization | Nhiều runs với seeds độc lập |
| Test-sample uncertainty | Test set hữu hạn, có thể có group dependence | Bootstrap/permutation trên test examples hoặc groups |
| Measurement noise | Timing, tải GPU, warmup, benchmark environment | Lặp benchmark, kiểm soát runtime và phần cứng |

Ví dụ, latency thay đổi giữa các lần đo cùng checkpoint thường là measurement noise. Accuracy thay đổi giữa các checkpoints được huấn luyện bằng seeds khác nhau là training variability. Hai loại không nên gộp vào cùng một standard deviation.

### 1.4. Seed variability không phải mọi dạng generalization uncertainty

Nhiều seeds trên cùng train/test split cho biết mức độ ổn định của thuật toán trên split đó. Nó không đo đầy đủ biến thiên khi đổi bệnh viện, người dùng, thời kỳ, camera, microphone hoặc graph snapshot. Nếu deployment có nhiều domain hoặc group, cần thêm group-held-out evaluation hoặc external test set.

## 2. Thiết kế thí nghiệm nhiều seed

### 2.1. Khóa protocol trước khi chạy

Giữa các runs của một architecture, giữ cố định:
- Dataset version và split manifest.
- Preprocessing, augmentation policy.
- Model configuration và initialization method.
- Optimizer, scheduler và search-space version.
- Training budget và stopping rule.
- Validation metric và checkpoint-selection rule.
- Hardware, precision và software versions.
- Test evaluation procedure.

Seed là yếu tố được thay đổi có chủ đích. Nếu đồng thời thay đổi dataset split, optimizer, augmentation và seed, không thể quy biến thiên cho randomness của training.

### 2.2. Chọn danh sách seeds

Ví dụ:

```python
SEEDS = [11, 22, 33, 44, 55]
```

Danh sách cần được ghi vào experiment manifest trước khi chạy. Có thể chọn một dãy số cố định hoặc sinh từ một master seed, nhưng phải lưu danh sách thực tế.

Một seed cần điều khiển những nguồn randomness có liên quan:
- Python random.
- NumPy RNG.
- Framework CPU/GPU RNG.
- DataLoader worker seeds.
- Sampler và data shuffling.
- Augmentation libraries.
- Sampling utilities của model.

Ví dụ với PyTorch:

```python
import random
import numpy as np
import torch


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
```

Đoạn code đặt các RNG phổ biến. Thư viện augmentation, tokenizer, graph sampler hoặc dataloader riêng có thể cần được seed bổ sung. Nếu dùng nhiều workers, nên khởi tạo worker seed dựa trên seed chính và worker ID theo API của framework.

### 2.3. Deterministic execution

PyTorch có thể yêu cầu deterministic algorithms:

```python
import random
import numpy as np
import torch


def configure_determinism(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)
```

Chế độ deterministic có thể làm chậm, tiêu tốn bộ nhớ hoặc báo lỗi nếu một operation không có deterministic implementation. Nó cũng không bảo đảm bitwise reproducibility giữa mọi phiên bản framework, GPU architecture, driver hay môi trường phân tán.

Nếu production experiment ưu tiên throughput và dùng kernels không deterministic, vẫn có thể đánh giá nhiều seeds; chỉ cần ghi rõ cấu hình deterministic và chấp nhận rằng tái lập có thể ở mức thống kê thay vì bitwise.

### 2.4. Số seeds bao nhiêu là đủ?

Không có một con số đúng cho mọi nghiên cứu. Số runs phụ thuộc:
- Độ biến động giữa seeds.
- Mức cải thiện tối thiểu có ý nghĩa thực tế.
- Chi phí mỗi run.
- Số kiến trúc và số phép so sánh.
- Mức tin cậy và statistical power mong muốn.

Ba seeds có thể là điểm khởi đầu khi compute hạn chế, nhưng thường cho ước lượng standard deviation còn rất bất ổn. Năm seeds tốt hơn cho mô tả sơ bộ, còn các quyết định quan trọng có thể cần nhiều hơn. Hãy dùng pilot runs để ước lượng variability rồi lập kế hoạch thay vì xem một quy tắc số lượng là bảo đảm.

### 2.5. Dùng cùng seed IDs giữa các kiến trúc?

Có thể định trước cùng danh sách seed IDs cho mọi architecture để tổ chức paired experiment. Tuy nhiên, seed số 11 không làm cho các model nhận cùng chuỗi randomness: kiến trúc khác nhau tiêu thụ RNG theo thứ tự khác nhau, nên initialization/dropout masks không nhất thiết tương ứng.

Paired comparison có ý nghĩa hơn khi mỗi cặp runs được thực hiện trong các điều kiện chung có kiểm soát, ví dụ cùng data split, cùng fold, cùng data-order schedule nếu khả thi, cùng evaluation examples hoặc cùng experimental block. Nếu chỉ dùng cùng số seed mà không có cơ sở ghép cặp, nên phân tích như hai nhóm độc lập hoặc giải thích rõ giả định pairing.

## 3. Tổng hợp kết quả bằng mean và standard deviation

### 3.1. Mean

Với metric của $n$ runs:

$$
m_1,m_2,\ldots,m_n,
$$

sample mean:

$$
\bar m=\frac{1}{n}\sum_{i=1}^{n}m_i.
$$

Mean biểu diễn kết quả trung bình của cấu hình qua các lần chạy được thiết kế. Không lấy max hoặc best seed làm kết quả đại diện.

### 3.2. Sample standard deviation

Sample standard deviation:

$$
s=\sqrt{
\frac{1}{n-1}
\sum_{i=1}^{n}(m_i-\bar m)^2
}.
$$

Dùng mẫu số $n-1$ vì các runs là mẫu dùng để ước lượng variability của quá trình. Standard deviation lớn cho thấy kết quả nhạy với seed hơn trong protocol đã chạy.

### 3.3. Standard error

Standard error của mean:

$$
SE(\bar m)=\frac{s}{\sqrt n}.
$$

SE giảm khi số runs tăng. SE mô tả độ chính xác của ước lượng mean, không phải mức phân tán của từng run. Vì vậy không nên thay mean ± std bằng mean ± SE mà không nói rõ.

### 3.4. Confidence interval cho mean

Khi các run-level values độc lập và giả định phân phối mean phù hợp, khoảng tin cậy t hai phía mức $1-\alpha$:

$$
\bar m
\pm
t_{1-\alpha/2,n-1}
\frac{s}{\sqrt n}.
$$

Với ít seeds, dùng critical value của phân phối t thay vì mặc định 1.96 từ phân phối chuẩn. CI cho mean phản ánh bất định về mean qua training runs; nó không phải khoảng chứa 95% các kết quả run riêng lẻ và cũng không tự động là CI của test population metric.

### 3.5. Ví dụ tính mean, std và SE

Giả sử macro-F1 của một architecture qua năm seeds là:

| Seed | Macro-F1 |
| ---: | ---: |
| 11 | 0.82 |
| 22 | 0.84 |
| 33 | 0.83 |
| 44 | 0.81 |
| 55 | 0.85 |

Mean:

$$
\bar m=\frac{0.82+0.84+0.83+0.81+0.85}{5}=0.83.
$$

Tổng bình phương độ lệch:

$$
(-0.01)^2+(0.01)^2+0^2+(-0.02)^2+(0.02)^2
=0.0010.
$$

Sample variance:

$$
s^2=\frac{0.0010}{4}=0.00025.
$$

Standard deviation:

$$
s=\sqrt{0.00025}\approx0.0158.
$$

Standard error:

$$
SE=\frac{0.0158}{\sqrt5}\approx0.0071.
$$

Có thể báo cáo macro-F1 = 0.830 ± 0.016 (n = 5 seeds). Nếu cần CI cho mean, tiếp tục nhân SE với critical t value ở 4 degrees of freedom.

### 3.6. Không so sánh chỉ bằng overlap của error bars

Hai model có CI riêng chồng lấn không đồng nghĩa không có khác biệt. Ngược lại, CI riêng không chồng lấn cũng không thay thế việc xác định đúng phép so sánh. Khi câu hỏi là chênh lệch A−B, hãy trực tiếp tính CI cho chênh lệch theo thiết kế paired hoặc independent.

## 4. So sánh paired và independent runs

### 4.1. Paired comparison

Nếu mỗi block $i$ tạo ra một kết quả cho A và một kết quả cho B trong điều kiện ghép cặp hợp lệ, tính:

$$
d_i=m_{A,i}-m_{B,i}.
$$

Sau đó tính mean và standard deviation trên các differences:

$$
\bar d=\frac{1}{n}\sum_i d_i,
\qquad
s_d=\sqrt{\frac{\sum_i(d_i-\bar d)^2}{n-1}}.
$$

CI t cho mean difference:

$$
\bar d
\pm
t_{1-\alpha/2,n-1}\frac{s_d}{\sqrt n}.
$$

Ưu điểm là các yếu tố chung trong mỗi block có thể được loại bớt khỏi biến thiên. Ví dụ, nếu mỗi seed pair dùng cùng fold hoặc cùng data-order schedule, paired difference có thể ít nhiễu hơn hai nhóm độc lập.

### 4.2. Cẩn trọng khi ghép cặp theo seed

Cùng một số seed giữa hai architecture không đảm bảo random effects được ghép tương ứng. Nếu model A dùng 10 RNG draws để khởi tạo còn model B dùng 100 draws, các chuỗi ngẫu nhiên sau đó khác nhau. Pairing chỉ hợp lý khi có thiết kế block rõ ràng và được xác định trước.

Có thể pairing theo:
- Dataset folds hoặc group splits.
- Evaluation examples giống nhau.
- Data subsamples được định trước.
- Experimental blocks cùng hardware/time window.
- Seed IDs, nếu quy trình và giả định ghép cặp được giải thích.

Nếu không có pairing hợp lệ, dùng independent-sample comparison, thường là Welch's t-test cho hai nhóm có phương sai khác nhau, thay vì ép ghép cặp.

### 4.3. Independent comparison và Welch's t-test

Khi hai nhóm runs độc lập, chênh lệch mean là:

$$
\Delta=\bar m_A-\bar m_B.
$$

Standard error theo Welch:

$$
SE_W=\sqrt{\frac{s_A^2}{n_A}+\frac{s_B^2}{n_B}}.
$$

Degrees of freedom được ước lượng theo công thức Welch–Satterthwaite:

$$
\nu\approx
\frac{\left(s_A^2/n_A+s_B^2/n_B\right)^2}
{\frac{(s_A^2/n_A)^2}{n_A-1}+\frac{(s_B^2/n_B)^2}{n_B-1}}.
$$

CI cho difference là $\Delta\pm t_{1-\alpha/2,\nu}SE_W$. Welch's t-test không yêu cầu hai nhóm có cùng phương sai, nhưng vẫn dựa trên giả định độc lập và xấp xỉ phân phối phù hợp.

Ví dụ dùng SciPy:

```python
import numpy as np
from scipy.stats import ttest_ind


def compare_independent_runs(scores_a, scores_b):
    scores_a = np.asarray(scores_a, dtype=float)
    scores_b = np.asarray(scores_b, dtype=float)

    if len(scores_a) < 2 or len(scores_b) < 2:
        raise ValueError("Mỗi nhóm cần ít nhất hai runs")

    test = ttest_ind(scores_a, scores_b, equal_var=False)
    return {
        "n_a": len(scores_a),
        "n_b": len(scores_b),
        "mean_difference": float(scores_a.mean() - scores_b.mean()),
        "p_value": float(test.pvalue),
    }
```

Kết quả p-value cần đi cùng CI và effect size. Nếu các runs có chung fold, group hoặc block, cân nhắc mô hình phân tích có xét cấu trúc đó thay vì xem mọi quan sát là độc lập.

### 4.4. Ví dụ chênh lệch dương nhưng chưa ổn định

Giả sử paired differences về macro-F1 (A trừ B) qua năm blocks là:

| Block | Difference A − B |
| ---: | ---: |
| 1 | +0.010 |
| 2 | −0.004 |
| 3 | +0.007 |
| 4 | −0.002 |
| 5 | +0.009 |

Mean difference:

$$
\bar d=0.004.
$$

Tức A hơn trung bình 0.4 điểm phần trăm. Nhưng sample standard deviation của differences xấp xỉ 0.00652 và standard error xấp xỉ 0.00292. Với $n=5$, critical t value 95% ở 4 degrees of freedom xấp xỉ 2.776:

$$
CI_{95\%}\approx
0.004\pm2.776(0.00292)
=[-0.0041,\ 0.0121].
$$

Khoảng này chứa 0 và cả các giá trị bất lợi cho A. Kết quả gợi ý mean dương nhưng chưa đủ bằng chứng để nói A cải thiện ổn định. Điều đó không chứng minh A và B bằng nhau; số blocks ít có thể làm CI rộng và statistical power thấp.

## 5. Bất định do test set: bootstrap trên examples hoặc groups

### 5.1. Câu hỏi khác với seed variability

Giả sử đã có một checkpoint cố định. Nếu thay đổi mẫu test được lấy để tính metric, điểm số cũng có thể thay đổi. Bootstrap ước lượng mức bất định do test sample bằng cách lấy mẫu lại các evaluation units có hoàn lại.

Với hai model được đánh giá trên cùng test examples, cần dùng **paired bootstrap**:
1. Lấy một tập chỉ số test examples.
2. Dùng đúng cùng chỉ số đó cho predictions của cả A và B.
3. Tính metric A, metric B và difference.
4. Lặp nhiều lần.
5. Lấy quantiles của phân phối differences làm CI.

Không bootstrap predictions của hai model bằng hai tập chỉ số độc lập vì làm mất pairing và tăng nhiễu không cần thiết.

### 5.2. Đơn vị bootstrap phải độc lập

Không phải lúc nào một row cũng là đơn vị độc lập:
- Nhiều ảnh từ cùng bệnh nhân: resample theo bệnh nhân.
- Nhiều đoạn audio từ cùng speaker: resample theo speaker.
- Nhiều samples từ cùng user/site: resample theo group.
- Chuỗi thời gian: resample theo series hoặc contiguous blocks, không shuffle timestamps riêng lẻ.
- Đồ thị: resample theo graph hoặc unit độc lập phù hợp với task.

Nếu samples trong một group tương quan, bootstrap từng row có thể làm CI quá hẹp.

### 5.3. Ví dụ paired bootstrap cho test examples

Đoạn code sau minh họa bootstrap cho hai classifier trên các test examples độc lập. Với group data, cần thay cách lấy mẫu indices bằng group-level resampling. Metric được tính lại trên từng bootstrap sample:

```python
import numpy as np


def paired_bootstrap_metric_ci(
    y_true,
    pred_a,
    pred_b,
    metric_fn,
    n_boot=5000,
    seed=42,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Các mảng phải có cùng số phần tử")
    if len(y_true) < 2:
        raise ValueError("Cần ít nhất hai test examples")

    rng = np.random.default_rng(seed)
    n = len(y_true)
    differences = np.empty(n_boot, dtype=float)

    for boot_index in range(n_boot):
        indices = rng.integers(0, n, size=n)
        score_a = metric_fn(y_true[indices], pred_a[indices])
        score_b = metric_fn(y_true[indices], pred_b[indices])
        differences[boot_index] = score_a - score_b

    lower, upper = np.quantile(
        differences,
        [0.025, 0.975],
    )
    return {
        "observed_difference": (
            metric_fn(y_true, pred_a)
            - metric_fn(y_true, pred_b)
        ),
        "ci_95": (float(lower), float(upper)),
    }
```

Đây là percentile paired bootstrap CI cho difference của metric trên test sample. Với classification mất cân bằng, có thể cần stratified bootstrap theo class. Với dữ liệu có group dependence, phải resample group IDs. Bootstrap không sửa được test leakage hoặc test set không đại diện cho deployment population.

### 5.4. Kết hợp hai nguồn bất định

Một báo cáo đầy đủ có thể trình bày:
- Mean ± std của test metric qua training seeds.
- CI của mean difference qua seeds, nếu thiết kế so sánh phù hợp.
- Paired bootstrap CI trên test examples/groups cho checkpoint hoặc protocol đã khóa.

Khi cần ước lượng đồng thời cả training randomness và test-sample uncertainty, có thể dùng hierarchical bootstrap: resample seeds/runs ở tầng ngoài, rồi resample test units/groups trong mỗi run ở tầng trong. Cần mô tả rõ cách resampling và tránh xem hai CI riêng là một CI tổng hợp.

## 6. Statistical significance và practical significance

### 6.1. Statistical significance

Một kiểm định thống kê đánh giá dữ liệu có tương thích với giả thuyết null hay không theo các giả định của kiểm định. P-value không phải xác suất giả thuyết null đúng, cũng không phải xác suất kết quả sẽ tái lập.

Lựa chọn phép kiểm định phụ thuộc thiết kế:
- Paired t-test: differences theo cặp, phân phối differences không quá lệch và không có outliers chi phối.
- Welch's t-test: hai nhóm độc lập, cho phép phương sai khác nhau.
- Wilcoxon signed-rank: lựa chọn phi tham số cho paired differences; cần lưu ý giả định về phân phối/đối xứng của differences.
- Permutation/randomization test: phù hợp khi có cơ chế hoán vị hợp lệ theo thiết kế.
- McNemar test: so sánh hai classifiers trên cùng examples cho nhãn phân loại nhị phân dựa trên các trường hợp dự đoán bất đồng; không thay thế mọi phân tích multi-class hoặc multi-seed.

Với ít seeds, mọi kiểm định có thể có power thấp. Hãy báo số runs, effect size, CI và giả định, không chỉ một p-value.

### 6.2. Effect size

Effect size biểu diễn độ lớn của khác biệt:
- Absolute difference: $\bar m_A-\bar m_B$.
- Relative improvement: $(\bar m_A-\bar m_B)/|\bar m_B|$ khi mẫu số có ý nghĩa.
- Standardized paired effect: $\bar d/s_d$.
- Cohen's d cho hai nhóm độc lập hoặc biến thể phù hợp với paired design.

Luôn báo absolute difference cùng đơn vị metric. Relative improvement có thể gây hiểu nhầm khi baseline gần 0 hoặc metric có thang đo đặc biệt.

### 6.3. Practical significance

Một cải thiện nhỏ có thể có ý nghĩa thống kê nhưng không đáng triển khai nếu tăng gấp đôi latency hoặc chi phí. Ngược lại, cải thiện nhỏ vẫn có thể quan trọng nếu model rẻ hơn nhiều hoặc giảm lỗi ở nhóm người dùng quan trọng.

Trước thí nghiệm, xác định:
- Mức cải thiện tối thiểu đáng quan tâm (minimum practically important difference).
- Giới hạn latency/memory/cost.
- Mức suy giảm tối đa chấp nhận được.
- Subgroups cần bảo đảm chất lượng.

Kết luận phải dựa trên cả effect size, uncertainty và deployment constraints.

### 6.4. Equivalence và non-inferiority

Không tìm thấy khác biệt có ý nghĩa thống kê không chứng minh hai model tương đương. Nếu mục tiêu là chứng minh model nhỏ hơn không kém model lớn quá một ngưỡng $\delta$, cần định nghĩa non-inferiority margin trước:

$$
m_A-m_B>-\delta
$$

theo hướng metric cao là tốt. Equivalence thường yêu cầu CI của difference nằm hoàn toàn trong khoảng $[-\delta,+\delta]$. Chọn margin dựa trên yêu cầu task/deployment, không chọn sau khi xem kết quả.

## 7. Multiple comparisons và winner's curse

### 7.1. Khi thử nhiều model

Nếu so 10 architectures, 5 datasets và 4 metrics, có rất nhiều cơ hội tìm thấy một khác biệt trông có vẻ đáng kể chỉ do ngẫu nhiên. Việc thử nhiều hyperparameters cũng tạo selection bias nếu chỉ báo kết quả tốt nhất.

Cách kiểm soát:
- Định nghĩa một primary comparison và primary metric trước.
- Đặt secondary analyses rõ ràng.
- Báo đầy đủ số phép so sánh đã thực hiện.
- Dùng correction phù hợp khi kiểm định nhiều giả thuyết.
- Giữ validation cho tuning và test cho final evaluation.
- Nếu test đã được xem nhiều lần để chọn model, cần benchmark/test set độc lập cho kết luận xác nhận.

### 7.2. Holm correction

Holm step-down kiểm soát family-wise error rate:
1. Sắp p-values tăng dần $p_{(1)}\le\ldots\le p_{(k)}$.
2. So $p_{(i)}$ với $\alpha/(k-i+1)$ theo thứ tự.
3. Dừng khi một giả thuyết không bị bác bỏ; các giả thuyết sau không bị bác bỏ theo thủ tục step-down.

Holm thường ít bảo thủ hơn Bonferroni mà vẫn kiểm soát family-wise error rate. Chọn correction theo mục tiêu phân tích; exploratory screening có thể dùng FDR procedure nhưng phải ghi rõ.

### 7.3. Winner's curse khi chọn best seed hoặc best trial

Nếu thử nhiều seeds hoặc tuning trials rồi chọn score cao nhất, best score thường cao hơn hiệu năng kỳ vọng do selection. Vì vậy:
- Không chọn seed tốt nhất làm đại diện.
- Không dùng cùng validation score để vừa chọn rất nhiều cấu hình vừa tuyên bố performance cuối mà không có đánh giá độc lập.
- Chọn hyperparameters bằng validation, rồi đánh giá cấu hình đã khóa trên test.
- Nếu mục tiêu nghiên cứu là đánh giá toàn bộ tuning procedure, cần lặp lại cả procedure qua outer splits/seeds hoặc dùng nested evaluation.

## 8. Lập kế hoạch số seeds và statistical power

### 8.1. Chọn mức cải thiện tối thiểu

Gọi $\delta$ là mức paired improvement nhỏ nhất có ý nghĩa thực tế. Gọi $\sigma_d$ là standard deviation của paired differences từ pilot runs.

Một công thức xấp xỉ để lập kế hoạch số pairs cho kiểm định hai phía:

$$
n\approx
\left(
\frac{(z_{1-\alpha/2}+z_{1-\beta})\sigma_d}{\delta}
\right)^2.
$$

Trong đó:
- $\alpha$ là type-I error rate.
- $1-\beta$ là statistical power mong muốn.
- $\sigma_d$ là độ lệch chuẩn differences.
- $\delta$ là effect size tối thiểu cần phát hiện.

Công thức dựa trên xấp xỉ chuẩn và giả định paired differences độc lập, có phương sai ổn định. Với sample size nhỏ, phân phối lệch hoặc nhiều phép so sánh, nên dùng power analysis phù hợp hơn hoặc mô phỏng theo thiết kế thật.

### 8.2. Ví dụ lập kế hoạch

Giả sử pilot cho thấy:
- $\sigma_d=0.01$.
- Cải thiện tối thiểu cần phát hiện $\delta=0.005$.
- $\alpha=0.05$ hai phía.
- Power mục tiêu 80%.

Dùng $z_{0.975}\approx1.96$ và $z_{0.8}\approx0.84$:

$$
n\approx
\left(
\frac{(1.96+0.84)\times0.01}{0.005}
\right)^2
=
(5.6)^2
\approx31.4.
$$

Cần khoảng 32 paired observations theo xấp xỉ này. Đây chỉ là ví dụ lập kế hoạch; số runs thực tế phải tính theo chi phí, thiết kế paired/block và phương pháp kiểm định. Nếu 32 runs không khả thi, báo rõ mức power hạn chế thay vì diễn giải một kết quả không có ý nghĩa như bằng chứng hai model bằng nhau.

### 8.3. Không dừng tùy tiện khi p-value vừa đủ nhỏ

Nếu liên tục thêm seeds và kiểm tra p-value sau mỗi run, xác suất false positive tăng lên nếu không dùng sequential testing procedure. Hãy định trước số runs hoặc dùng phương pháp sequential có alpha-spending/always-valid inference được thiết kế phù hợp.

Nếu cần dừng vì compute budget, dùng stopping rule dựa trên budget đã công bố và báo số runs thực tế.

## 9. Lưu kết quả và xây dựng bảng nhiều seed

### 9.1. Một row đại diện cho một run

Raw run table nên chứa:
- Experiment ID và architecture.
- Seed.
- Dataset/split manifest.
- Config ID và initialization.
- Best checkpoint theo validation rule.
- Validation metric.
- Test metric.
- Training steps, samples/tokens và GPU-hours.
- Hardware/precision.
- Run status và failure reason.

Tuning trials nên được lưu riêng với final runs. Một architecture có thể có nhiều trials nhưng final comparison table chỉ nên tổng hợp các runs của cấu hình được chọn theo validation protocol đã định.

### 9.2. Ví dụ raw runs

| Architecture | Seed | Validation F1 | Test F1 | GPU-hours | Status |
| --- | ---: | ---: | ---: | ---: | --- |
| Model A | 11 | ... | ... | ... | completed |
| Model A | 22 | ... | ... | ... | completed |
| Model A | 33 | ... | ... | ... | completed |
| Model B | 11 | ... | ... | ... | completed |
| Model B | 22 | ... | ... | ... | completed |
| Model B | 33 | ... | ... | ... | completed |

Dấu ba chấm là chỗ điền số đo thật. Không tự điền giá trị minh họa rồi trình bày như kết quả thực nghiệm.

### 9.3. Bảng aggregate

| Architecture | Runs (n) | Mean F1 | Std F1 | 95% CI mean | Params | Latency p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Model A | ... | ... | ... | ... | ... | ... |
| Model B | ... | ... | ... | ... | ... | ... |

Bảng aggregate cần ghi rõ CI là CI của mean qua seeds hay CI bootstrap trên test examples. Không đặt hai loại CI vào cùng cột mà không phân biệt.

### 9.4. Báo cả mean và độ ổn định

Hai architectures có cùng mean nhưng std khác nhau có thể có ý nghĩa vận hành khác nhau. Ví dụ model có mean cao nhưng std lớn có thể thường xuyên không đạt quality threshold. Có thể báo thêm:
- Tỷ lệ runs vượt quality threshold.
- Worst/median/best run, nhưng không dùng best làm kết quả chính.
- Failure rate và số runs không hoàn thành.
- Subgroup performance và worst-group metric nếu deployment yêu cầu.

## 10. Tự động tổng hợp bằng Python

### 10.1. Kiểm tra raw run table

Đoạn code sau giả định mỗi architecture/seed có đúng một final evaluation row; tuning trials được lưu ở bảng riêng:

```python
import pandas as pd


def validate_seed_runs(results):
    required = {
        "architecture",
        "seed",
        "test_metric",
        "validation_metric",
        "run_status",
    }
    missing = required - set(results.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    final_runs = results[results["run_status"] == "completed"].copy()

    key = ["architecture", "seed"]
    if final_runs.duplicated(key).any():
        raise ValueError("Duplicate final architecture/seed rows")

    counts = final_runs.groupby("architecture")["seed"].nunique()
    if (counts < 2).any():
        raise ValueError("Each architecture needs at least two seeds")

    return final_runs
```

Trong báo cáo chính, giữ cả failed runs trong run registry để tính failure rate. Hàm trên chỉ trả các completed runs dùng cho metric aggregation; không được xóa các failed records khỏi kho thí nghiệm.

### 10.2. Tính mean, std, SE và CI

```python
import numpy as np
import pandas as pd
from scipy.stats import t


def summarize_seed_runs(results, metric="test_metric"):
    rows = []

    for architecture, group in results.groupby("architecture"):
        values = group[metric].dropna().to_numpy(dtype=float)
        n = len(values)

        if n < 2:
            raise ValueError(
                f"{architecture} has fewer than two valid runs"
            )

        mean = values.mean()
        std = values.std(ddof=1)
        se = std / np.sqrt(n)
        critical = t.ppf(0.975, df=n - 1)
        margin = critical * se

        rows.append({
            "architecture": architecture,
            "n_seeds": n,
            "mean": mean,
            "std": std,
            "se": se,
            "ci95_low": mean - margin,
            "ci95_high": mean + margin,
        })

    return pd.DataFrame(rows)
```

Đây là CI t cho mean qua seed-level runs. Cần dùng các runs độc lập theo protocol và kiểm tra missing/failed runs trước khi tính. Nếu có nhiều rows cho cùng seed do tuning trials, phải chọn final config bằng validation và tạo final run table trước.

### 10.3. Paired seed differences

```python
import numpy as np
import pandas as pd
from scipy.stats import ttest_rel


def compare_paired_seeds(
    results,
    architecture_a,
    architecture_b,
    metric="test_metric",
):
    a = results.loc[
        results["architecture"] == architecture_a,
        ["seed", metric],
    ].rename(columns={metric: "score_a"})

    b = results.loc[
        results["architecture"] == architecture_b,
        ["seed", metric],
    ].rename(columns={metric: "score_b"})

    paired = a.merge(b, on="seed", how="inner")
    if len(paired) < 2:
        raise ValueError("Not enough matched seed pairs")

    differences = (
        paired["score_a"] - paired["score_b"]
    ).to_numpy(dtype=float)

    test = ttest_rel(
        paired["score_a"],
        paired["score_b"],
    )

    return {
        "n_pairs": len(differences),
        "mean_difference": float(differences.mean()),
        "std_difference": float(differences.std(ddof=1)),
        "p_value": float(test.pvalue),
    }
```

Chỉ dùng hàm này nếu pairing đã được biện minh trong protocol. Ghép theo cùng integer seed không tự động chứng minh các random effects tương ứng. Hàm trả p-value chưa correction; nếu so nhiều architecture pairs, áp dụng multiple-comparison procedure và báo effect size/CI.

### 10.4. Tính CI cho paired difference

```python
from scipy.stats import t
import numpy as np


def paired_difference_ci(differences, confidence=0.95):
    differences = np.asarray(differences, dtype=float)
    n = len(differences)

    if n < 2:
        raise ValueError("Cần ít nhất hai paired differences")

    mean = differences.mean()
    std = differences.std(ddof=1)
    se = std / np.sqrt(n)
    alpha = 1.0 - confidence
    critical = t.ppf(1.0 - alpha / 2.0, df=n - 1)
    margin = critical * se

    return {
        "mean_difference": float(mean),
        "ci_low": float(mean - margin),
        "ci_high": float(mean + margin),
    }
```

CI này dựa trên t approximation cho paired differences. Với n nhỏ hoặc distribution lệch mạnh, cân nhắc permutation/bootstrap phù hợp và diễn giải giới hạn.

## 11. Diễn giải kết quả và viết kết luận

### 11.1. Kết quả có mean cao hơn nhưng CI rộng

Nếu A có mean cao hơn B nhưng CI difference bao gồm 0 và cả effect bất lợi, kết luận nên là “chưa đủ bằng chứng về cải thiện ổn định trong budget hiện tại”. Không kết luận A tốt hơn; cũng không kết luận A và B tương đương.

Bước tiếp theo có thể là tăng số runs theo power plan, giảm measurement noise hoặc cải thiện thiết kế paired/block.

### 11.2. Kết quả có khác biệt thống kê nhưng effect nhỏ

Nếu CI không chứa 0 nhưng effect size rất nhỏ, cần hỏi cải thiện có vượt minimum practically important difference không. Nếu không, lợi ích có thể không bù chi phí latency, memory, training hoặc complexity.

### 11.3. Mean tương đương nhưng std khác nhau

Nếu hai model có mean gần nhau nhưng A có std thấp hơn:
- A có thể ổn định hơn qua training seeds.
- Xem tỷ lệ runs vượt threshold.
- Kiểm tra worst-group hoặc failure behavior.
- Xác nhận khác biệt std không chỉ do số runs hoặc outliers.

Không nên kết luận A “robust” chỉ từ std nhỏ trên một split; robustness với distribution shift cần đánh giá riêng.

### 11.4. Mẫu câu báo cáo

**Có bằng chứng cải thiện:**

> Trên cùng protocol và 10 seeds, Model A đạt metric trung bình cao hơn Model B 0.8 điểm phần trăm. Paired 95% CI của difference là [0.3, 1.2] điểm phần trăm. Mức cải thiện vượt ngưỡng thực tế đã định trước là 0.2 điểm phần trăm; latency p95 tăng 1.1 ms. Kết quả hỗ trợ cải thiện trên benchmark này, với trade-off latency cần cân nhắc.

**Chưa đủ bằng chứng:**

> Model A có mean cao hơn Model B 0.4 điểm phần trăm qua 5 seeds, nhưng 95% CI của paired difference là [-0.4, 1.2] điểm phần trăm. Kết quả chưa xác nhận cải thiện ổn định; cần thêm runs theo power plan hoặc một thí nghiệm xác nhận.

**Không kém hơn trong margin định trước:**

> CI của difference nằm hoàn toàn phía trên ngưỡng non-inferiority -0.5 điểm phần trăm. Theo margin và protocol đã đăng ký trước, Model A đáp ứng tiêu chí non-inferiority trên benchmark này. Kết luận không mở rộng sang domain chưa được đánh giá.

Các con số trong hai mẫu đầu là ví dụ minh họa cách viết, không phải kết quả đo của một model thực.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ báo best seed | Winner's curse, đánh giá quá cao | Báo mean/std và số runs |
| Chạy một seed | Không đo được training variability | Chạy nhiều seeds hoặc nêu limitation |
| Xem std là CI | Nhầm độ phân tán với bất định của mean | Báo riêng std, SE và CI |
| Dùng CI riêng để kết luận A−B | Không trực tiếp kiểm tra difference | Tính CI của paired/independent difference |
| Pair chỉ vì cùng số seed | Pairing không có cơ sở | Thiết kế blocks và nêu giả định |
| Bootstrap từng row có group dependence | CI quá hẹp | Resample groups/blocks |
| Dùng test để chọn best seed | Test leakage và selection bias | Chọn checkpoint bằng validation |
| Bỏ runs metric thấp | Bias báo cáo | Giữ raw records và lý do loại |
| Tăng seeds đến khi p<0.05 | False positive do optional stopping | Định trước n hoặc dùng sequential method |
| So nhiều model không correction | False discovery tăng | Primary comparison và Holm/FDR |
| Chỉ báo p-value | Không thấy độ lớn/ý nghĩa thực tế | Báo effect size, CI và practical threshold |
| Không báo số runs | Không đánh giá được độ tin cậy | Ghi n cho từng architecture |
| Gộp tuning trials với seeds | Đếm sai đơn vị độc lập | Lưu trial table và final run table riêng |
| Nói “không khác biệt” khi p lớn | Nhầm thiếu bằng chứng với bằng chứng tương đương | Dùng equivalence/non-inferiority nếu cần |

## 13. Quy trình thực hiện thí nghiệm nhiều seed

### Bước 1 — Đăng ký câu hỏi và metric

Chọn primary metric, mức cải thiện tối thiểu quan tâm, primary comparison và deployment constraints trước khi chạy.

### Bước 2 — Khóa protocol

Version hóa dataset, split, preprocessing, model config, optimizer, budget, checkpoint rule, hardware và precision.

### Bước 3 — Chọn seeds và sample size

Chọn seed list, số runs dự kiến và lý do. Nếu có pilot, ước lượng standard deviation của metric hoặc paired differences để lập power plan.

### Bước 4 — Chạy độc lập

Mỗi seed có experiment ID, config ID và logs riêng. Không thay config giữa các seeds trừ khi tạo experiment version mới.

### Bước 5 — Chọn checkpoint bằng validation

Dùng cùng selection rule. Không dùng test để chọn epoch, seed hoặc threshold.

### Bước 6 — Đánh giá test theo protocol

Đánh giá các final checkpoints trên cùng test set. Lưu predictions hoặc per-example outputs khi chính sách dữ liệu cho phép.

### Bước 7 — Tổng hợp uncertainty

Tính mean/std/SE/CI qua seeds; nếu so hai model, dùng paired hoặc independent analysis đúng thiết kế. Bootstrap test examples/groups để đánh giá test-sample uncertainty khi cần.

### Bước 8 — Điều chỉnh multiple comparisons

Nếu có nhiều hypotheses, áp dụng correction và báo số phép so sánh. Tách exploratory findings khỏi confirmatory results.

### Bước 9 — Viết kết luận có điều kiện

Báo effect size, uncertainty, practical threshold, resource trade-off và giới hạn domain. Nếu chưa đủ power, nói rõ kết quả chưa kết luận được.

## 14. Checklist báo cáo nhiều seed

### Thiết kế
- [ ] Research question và primary metric định trước.
- [ ] Dataset/split/preprocessing được version hóa.
- [ ] Seed list được lưu trước khi chạy.
- [ ] Training/tuning budget giống protocol.
- [ ] Checkpoint selection chỉ dùng validation.
- [ ] Pairing/block design được giải thích.

### Tổng hợp
- [ ] Có số runs hợp lệ cho từng architecture.
- [ ] Có mean và sample std.
- [ ] Có SE/CI nếu câu hỏi cần ước lượng mean.
- [ ] Paired/independent test được chọn đúng thiết kế.
- [ ] Test-sample bootstrap dùng đúng unit/group.
- [ ] Có effect size và practical threshold.
- [ ] Multiple comparisons được xử lý.

### Reproducibility
- [ ] Lưu seed, config, checkpoint ID và software/hardware versions.
- [ ] Giữ cả failed runs và failure reasons.
- [ ] Tách tuning trials khỏi final seed runs.
- [ ] Lưu raw metrics/predictions theo policy.
- [ ] Không chọn best seed để đại diện.
- [ ] Nêu limitation về số runs và power.

## 15. Bài tập tự kiểm tra

### Bài 1 — Tính mean và std

Một model có macro-F1 qua năm seeds: 0.82, 0.84, 0.83, 0.81, 0.85. Tính mean và sample standard deviation. Nêu ý nghĩa của hai con số.

### Bài 2 — Mean cao hơn có đủ không?

Model A có mean F1 cao hơn B 0.3 điểm phần trăm nhưng CI của difference là [-0.2, 0.8] điểm phần trăm. Có thể nói A cải thiện ổn định không? Có thể nói hai model tương đương không?

### Bài 3 — Std và CI

Một báo cáo ghi F1 = 0.90 ± 0.02. Cần hỏi thêm điều gì để biết 0.02 là standard deviation, standard error hay CI? Số seeds ảnh hưởng diễn giải thế nào?

### Bài 4 — Paired design

Hai architecture dùng cùng seed IDs nhưng khác RNG consumption và initialization shape. Có thể mặc định dùng paired t-test không? Nêu điều kiện để pairing có ý nghĩa.

### Bài 5 — Test bootstrap

Có 100 recordings từ 10 speakers, mỗi speaker có 10 recordings. Nếu bootstrap từng recording độc lập, CI có thể sai theo hướng nào? Nên resample đơn vị nào?

### Bài 6 — Multiple comparisons

Bạn thử 12 architectures và chọn model có p-value nhỏ nhất so với baseline. Vì sao kết luận có thể bị false positive? Nêu một cách correction.

### Bài 7 — Lập kế hoạch số runs

Pilot cho paired differences có $\sigma_d=0.01$. Mức cải thiện tối thiểu cần phát hiện là 0.005, alpha 0.05 hai phía, power 80%. Dùng công thức xấp xỉ trong bài để tính số pairs.

### Bài 8 — Viết kết luận

A hơn B trung bình 0.6 điểm phần trăm qua 8 seeds, 95% CI difference [0.1, 1.1], nhưng p95 latency tăng 20%. Viết một kết luận có điều kiện theo quality và deployment trade-off.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Mean = 0.83. Tổng bình phương độ lệch là 0.0010; sample variance = 0.00025; sample std ≈ 0.0158. Mean mô tả mức trung tâm, std mô tả độ phân tán qua seeds.

**Bài 2:** Chưa đủ bằng chứng về cải thiện ổn định vì CI chứa 0 và effect bất lợi. Cũng chưa thể kết luận tương đương; cần equivalence margin và CI nằm trong margin đó.

**Bài 3:** Cần hỏi ký hiệu ± là gì, số seeds n, cách chọn checkpoint, metric là validation hay test và CI được tính ở cấp seed hay test examples. SD mô tả phân tán runs; SE/CI mô tả độ bất định của mean theo giả định.

**Bài 4:** Không. Cùng integer seed không đảm bảo random effects tương ứng. Pairing cần block/conditions chung được định trước như cùng fold, data schedule hoặc evaluation units; nếu không, phân tích độc lập phù hợp hơn.

**Bài 5:** Recordings cùng speaker tương quan, nên bootstrap từng recording có thể đánh giá thấp uncertainty. Resample theo speaker, giữ các recordings của speaker được chọn như một cluster.

**Bài 6:** Thử nhiều hypotheses làm tăng xác suất false positive. Có thể định trước primary comparison hoặc dùng Holm correction cho family-wise error rate.

**Bài 7:** $n\approx((1.96+0.84)\times0.01/0.005)^2=31.36$, tức khoảng 32 paired observations theo xấp xỉ chuẩn; cần xem xét thiết kế thực tế và chi phí.

**Bài 8:** A cải thiện quality trung bình 0.6 điểm phần trăm và CI dương theo benchmark. Tuy nhiên p95 latency tăng 20%, nên chỉ phù hợp nếu mức tăng quality đáng giá trong SLO. Cần báo absolute latency, CI, workload và giới hạn latency của deployment trước khi chọn.

</details>

## 16. Tài liệu tham khảo

- [Deep Learning: A Statistical Viewpoint](https://arxiv.org/abs/1806.06397): góc nhìn thống kê về huấn luyện và đánh giá deep learning.
- [Deep Reinforcement Learning that Matters](https://arxiv.org/abs/1709.06560): phân tích biến thiên giữa các lần chạy và yêu cầu báo cáo thực nghiệm có thể tái lập.
- [NeurIPS Paper Checklist](https://neurips.cc/public/guides/PaperChecklist): reproducibility, statistical significance và compute reporting.
- [PyTorch Reproducibility Notes](https://pytorch.org/docs/stable/notes/randomness.html): randomness và giới hạn deterministic execution.
- [SciPy Statistical Functions](https://docs.scipy.org/doc/scipy/reference/stats.html): t-tests, paired tests và phân phối thống kê.
- [scikit-learn Model Evaluation](https://scikit-learn.org/stable/modules/model_evaluation.html): metrics và evaluation methodology.

## Tổng kết

Nhiều random seeds giúp đo mức độ ổn định của quá trình huấn luyện; mean và standard deviation là mô tả cơ bản, còn SE và confidence interval cho biết độ bất định của mean theo giả định thống kê. Khi so sánh hai model, cần phân tích trực tiếp difference bằng paired design hợp lệ hoặc phương pháp independent phù hợp.

Bootstrap trên test examples/groups đánh giá một nguồn bất định khác với seed variability. P-value không thay thế effect size hay practical significance, và kết quả không có ý nghĩa thống kê không tự chứng minh hai model tương đương. Một kết luận đáng tin cậy cần protocol định trước, đủ runs, giữ raw records, kiểm soát multiple comparisons và trình bày rõ chất lượng, độ ổn định, chi phí cùng giới hạn của bằng chứng.

