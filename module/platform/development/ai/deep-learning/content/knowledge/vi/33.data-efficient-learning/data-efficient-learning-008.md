# Sử dụng dữ liệu tổng hợp và kiểm tra tác động đến phân phối đích

> **Chương:** Học ít dữ liệu  
> **Mô-đun:** AI_DEEP_LEARNING

Dữ liệu tổng hợp (synthetic data) là dữ liệu được tạo bằng mô phỏng, quy tắc, augmentation hoặc mô hình sinh thay vì thu thập trực tiếp từng quan sát từ môi trường thật. Khi dữ liệu có nhãn khan hiếm, đắt đỏ hoặc khó tiếp cận, synthetic data có thể bổ sung ví dụ huấn luyện, tăng độ phủ của tình huống hiếm và giúp kiểm tra các trường hợp khó.

Tuy nhiên, thêm nhiều dữ liệu không tự động làm mô hình tốt hơn. Dữ liệu tổng hợp chỉ hữu ích khi nó giữ được những quan hệ quan trọng của bài toán và giúp mô hình hoạt động tốt hơn trên **phân phối đích (target distribution)** — phân phối dữ liệu thật mà hệ thống sẽ gặp khi triển khai. Nếu dữ liệu sinh ra quá dễ, thiếu trường hợp hiếm, sai tương quan giữa các biến hoặc có class prior khác thực tế, mô hình có thể học sai quy luật dù training loss giảm.

Bài học này trình bày cách tạo synthetic data, phân biệt fidelity (độ trung thực) với utility (giá trị sử dụng), kiểm tra coverage, privacy và distribution shift, sau đó thiết kế thí nghiệm để xác định synthetic data có thực sự cải thiện hiệu năng trên dữ liệu đích hay không. Ví dụ thực hành dùng Gaussian Mixture Model theo từng lớp cho dữ liệu dạng bảng; nguyên tắc đánh giá cũng áp dụng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích synthetic data và các trường hợp phù hợp để sử dụng.
2. Phân biệt mô phỏng theo quy tắc, augmentation và dữ liệu do generative model tạo ra.
3. Phân biệt phân phối nguồn, phân phối tổng hợp, phân phối huấn luyện kết hợp và phân phối đích.
4. Phân tích tác động của synthetic data lên class prior, feature distribution và quan hệ giữa các biến.
5. Đánh giá fidelity, coverage, utility và privacy bằng các phép đo phù hợp.
6. Nhận biết mode collapse, memorization, label noise và synthetic artifacts.
7. Tạo dữ liệu tổng hợp có điều kiện bằng Gaussian Mixture Model.
8. Thiết kế thí nghiệm real-only so với real-plus-synthetic mà không rò rỉ test set.
9. Đánh giá riêng hiệu năng tổng thể, nhóm hiếm, calibration và robustness.
10. Quyết định tỷ lệ trộn, điều kiện sử dụng và tiêu chí dừng khi synthetic data không giúp ích.

## 1. Dữ liệu tổng hợp là gì?

### 1.1. Định nghĩa

Synthetic data là các mẫu được tạo ra từ một quy trình có chủ đích để mô phỏng một phần hoặc toàn bộ đặc tính của dữ liệu thật. Một mẫu tổng hợp có thể chứa:
- Input/features giống cấu trúc dữ liệu thật.
- Label hoặc target được sinh theo quy tắc, simulator hay conditional generator.
- Metadata như nguồn sinh, phiên bản generator, seed và điều kiện tạo.
- Confidence/quality flags để đánh dấu các mẫu cần kiểm tra.

Ví dụ:
- Mô phỏng ảnh camera dưới nhiều điều kiện ánh sáng.
- Sinh âm thanh với các mức noise/reverberation đã kiểm soát.
- Tạo bản ghi cảm biến từ simulator của hệ thống vật lý.
- Sinh câu hỏi hoặc đoạn văn bản theo schema và ontology đã định nghĩa.
- Sinh graph có cấu trúc, node attributes và quan hệ theo ràng buộc.
- Tạo các tình huống lỗi hiếm trong digital twin của nhà máy.

Synthetic data khác với việc nhân bản ngẫu nhiên các hàng dữ liệu thật. Một generator cần có quy tắc hoặc mô hình xác định cách tạo mẫu mới, và cần được đánh giá xem các mẫu đó có phản ánh các quan hệ của target domain hay không.

### 1.2. Các nguồn tạo dữ liệu tổng hợp

| Phương pháp | Cách hoạt động | Ví dụ | Rủi ro chính |
| --- | --- | --- | --- |
| Rule-based generation | Tạo mẫu theo quy tắc và ràng buộc định trước | Sinh giao dịch hợp lệ theo schema | Quy tắc không bao phủ biến thiên thực tế |
| Simulation/physics-based | Mô phỏng hệ thống, cảm biến hoặc môi trường | Robot, giao thông, khí động học | Sim-to-real gap |
| Data augmentation | Biến đổi mẫu thật để tạo view/mẫu mới | Crop, noise, time masking | Biến đổi làm đổi nhãn hoặc mất tín hiệu |
| Statistical models | Ước lượng phân phối rồi lấy mẫu | Gaussian mixture, copula | Không mô hình hóa được quan hệ phức tạp |
| Generative models | Học phân phối dữ liệu rồi sinh mẫu | VAE, GAN, diffusion, autoregressive model | Mode collapse, artifacts, memorization |
| LLM-assisted generation | Sinh văn bản/cấu trúc có điều kiện | Câu hỏi, hội thoại, tình huống | Hallucination, trùng lặp, thiên lệch mô hình |

Không có phương pháp nào mặc định tốt nhất. Simulator phù hợp khi có mô hình cơ chế đáng tin cậy; augmentation phù hợp khi biến đổi bảo toàn nhãn; generative models hữu ích khi cần mô hình hóa cấu trúc phức tạp nhưng đòi hỏi dữ liệu và kiểm tra kỹ.

### 1.3. Synthetic data không đồng nghĩa với dữ liệu không nhãn

Dữ liệu tổng hợp có thể có nhãn được sinh cùng mẫu, nhưng độ đúng của nhãn phụ thuộc vào generator:
- Simulator có thể xuất target vật lý chính xác theo trạng thái mô phỏng.
- Rule-based generator có thể tạo label nhất quán với quy tắc.
- Generative model có thể tạo văn bản hoặc ảnh nhưng không tự bảo đảm nhãn đi kèm chính xác.
- Augmentation thường kế thừa nhãn từ mẫu gốc, nhưng chỉ khi phép biến đổi bảo toàn target.

Cần lưu provenance (nguồn gốc) để biết mẫu nào là real, mẫu nào synthetic, generator nào đã tạo và label được xác định theo cách nào.

## 2. Phân phối nguồn, tổng hợp và đích

### 2.1. Bốn phân phối cần phân biệt

Ký hiệu:
- $P_{\mathrm{real}}$: phân phối dữ liệu thật đã thu thập.
- $P_{\mathrm{syn}}$: phân phối dữ liệu tổng hợp.
- $P_{\mathrm{train}}$: phân phối kết hợp dùng để huấn luyện.
- $P_{\mathrm{target}}$: phân phối thật mà mô hình sẽ gặp khi triển khai.

Nếu trộn real và synthetic theo tỷ lệ $\lambda$:

$$
P_{\mathrm{train}}
=
(1-\lambda)P_{\mathrm{real}}
+
\lambda P_{\mathrm{syn}},
\qquad 0\leq\lambda\leq1.
$$

$\lambda$ là tỷ lệ khối lượng dữ liệu tổng hợp trong phân phối huấn luyện, không nhất thiết bằng tỷ lệ số hàng nếu có sampling weights hoặc batch sampler riêng.

Mục tiêu cuối là giảm rủi ro trên $P_{\mathrm{target}}$, ví dụ:

$$
R_{\mathrm{target}}(f)
=
\mathbb E_{(x,y)\sim P_{\mathrm{target}}}
\left[
\ell(f(x),y)
\right].
$$

Training loss trên $P_{\mathrm{train}}$ chỉ là đại lượng tối ưu trong quá trình học. Nó không trực tiếp cho biết $R_{\mathrm{target}}$ có giảm hay không.

### 2.2. Tác động đến class prior

Giả sử target có tỷ lệ lớp lỗi chỉ 1%, nhưng synthetic generator tạo 50% mẫu lỗi để cân bằng dữ liệu. Điều này có thể giúp mô hình nhìn thấy nhiều trường hợp hiếm hơn, nhưng cũng thay đổi class prior:

$$
P_{\mathrm{syn}}(y)\ne P_{\mathrm{target}}(y).
$$

Nếu mô hình được huấn luyện trên prior cân bằng rồi triển khai ở prior rất lệch, xác suất dự đoán có thể bị calibration sai. Có thể cần:
- Đánh giá trên validation phản ánh prevalence triển khai.
- Điều chỉnh class weights hoặc sampling strategy.
- Hiệu chỉnh xác suất/decision threshold trên validation phù hợp.
- Báo precision, recall, PR-AUC và calibration theo prevalence thực.

Không nên kết luận synthetic data tốt chỉ vì recall lớp hiếm tăng trên một validation set đã được cân bằng nhân tạo.

### 2.3. Tác động đến feature distribution và quan hệ biến

Synthetic data có thể làm thay đổi:
- Mean, variance và quantiles của từng feature.
- Tương quan giữa các feature.
- Quan hệ có điều kiện $P(x\mid y)$.
- Tương tác phi tuyến giữa biến.
- Cấu trúc thời gian, không gian hoặc topology.
- Tỷ lệ missingness và noise.
- Mức độ phụ thuộc giữa các quan sát cùng nguồn.

Một generator có thể khớp histogram từng cột nhưng làm sai correlation matrix. Ví dụ, nhiệt độ và tải máy thường tăng cùng nhau trong một chế độ vận hành; sinh độc lập hai biến có thể tạo ra những cặp không hợp lý.

Vì vậy, đánh giá phân phối đa biến quan trọng hơn việc chỉ so từng feature riêng lẻ.

### 2.4. Covariate shift, label shift và concept shift

| Loại thay đổi | Điều thay đổi | Ví dụ |
| --- | --- | --- |
| Covariate shift | $P(x)$ thay đổi, $P(y\mid x)$ được giả định ổn định | Camera triển khai có ánh sáng khác |
| Label shift | $P(y)$ thay đổi, $P(x\mid y)$ được giả định ổn định | Tỷ lệ lỗi nhà máy tăng theo mùa |
| Concept shift | $P(y\mid x)$ thay đổi | Quy trình mới khiến cùng tín hiệu có ý nghĩa khác |
| Sim-to-real gap | Quan hệ mô phỏng và thực tế không khớp | Vật liệu/ma sát trong simulator khác robot thật |

Synthetic data có thể giúp mô hình bao phủ covariate variations nếu generator tạo đúng các biến thiên cần thiết. Nhưng nó không tự sửa concept shift hoặc simulator sai cơ chế.

## 3. Khi nào nên dùng synthetic data?

### 3.1. Trường hợp phù hợp

Synthetic data đáng thử khi:
- Nhãn thật đắt hoặc cần chuyên gia gán.
- Một số lớp/sự kiện hiếm khó thu thập.
- Cần kiểm tra các tình huống nguy hiểm nhưng khó tái tạo thật.
- Có simulator hoặc quy tắc domain đáng tin cậy.
- Cần tăng độ đa dạng có kiểm soát.
- Cần chia sẻ dữ liệu mà không thể phân phối trực tiếp dữ liệu thật, với điều kiện đã đánh giá rủi ro privacy.

### 3.2. Trường hợp cần thận trọng

- Generator được huấn luyện trên tập nhỏ và dễ memorization.
- Target domain chưa được mô tả rõ.
- Synthetic labels do cùng một mô hình tạo ra và chưa được kiểm chứng.
- Tác vụ phụ thuộc các chi tiết tinh tế mà generator thường làm sai.
- Dữ liệu thật có nhiều nhóm hoặc chế độ vận hành chưa xuất hiện trong generator.
- Không có real holdout độc lập để đánh giá utility.

Nếu không có dữ liệu đích thật để kiểm tra, ta chỉ có thể đánh giá tính nhất quán nội bộ hoặc fidelity so với tập nguồn quan sát được; chưa thể khẳng định hiệu quả trên target distribution.

### 3.3. Synthetic data là phần bổ sung có điều kiện

Một chiến lược an toàn thường bắt đầu bằng real-only baseline, sau đó tăng dần lượng synthetic data và kiểm tra trên cùng real validation. Không cần đặt mục tiêu synthetic phải chiếm phần lớn dữ liệu. Nếu một tỷ lệ nhỏ giúp cải thiện nhóm hiếm mà không làm giảm nhóm phổ biến, tỷ lệ đó có thể hữu ích hơn việc trộn thật nhiều mẫu sinh.

## 4. Đánh giá chất lượng dữ liệu tổng hợp

Không có một metric duy nhất cho chất lượng synthetic data. Cần phân biệt ít nhất bốn chiều: fidelity, coverage/diversity, utility và privacy.

### 4.1. Fidelity — độ trung thực

Fidelity đo mức độ mẫu tổng hợp giống dữ liệu thật theo những đặc tính quan trọng:
- Range, mean, variance và quantiles.
- Marginal distributions.
- Correlation và conditional distributions.
- Cấu trúc không gian/thời gian/đồ thị.
- Tính hợp lệ theo quy tắc domain.
- Độ tự nhiên cảm nhận đối với ảnh, audio hoặc văn bản.

Ví dụ với dữ liệu bảng:
- So histogram hoặc ECDF của từng feature.
- So correlation matrix.
- Dùng KS statistic cho biến liên tục.
- Dùng chi-square hoặc total variation cho biến phân loại.
- Kiểm tra constraint violations.

Các phép đo từng cột không phát hiện hết sai lệch tương tác. Cần kiểm tra conditional distributions và các ràng buộc domain.

### 4.2. Coverage và diversity — độ bao phủ và đa dạng

Generator có thể tạo mẫu rất giống dữ liệu thật nhưng chỉ quanh một số mode phổ biến. Đây là vấn đề mode collapse hoặc coverage thấp.

Kiểm tra:
- Số mode/class/domain được bao phủ.
- Phân phối cluster và tỷ lệ mẫu trong từng nhóm.
- Khoảng cách nearest-neighbor giữa synthetic và real.
- Độ đa dạng feature/embedding.
- Tần suất tình huống hiếm.
- Độ bao phủ tổ hợp nhiều điều kiện.

Fidelity cao nhưng coverage thấp có thể khiến model chỉ học các trường hợp phổ biến. Diversity cao nhưng nhiều mẫu vô nghĩa cũng không có ích.

### 4.3. Utility — giá trị sử dụng

Utility hỏi: dữ liệu tổng hợp có giúp cải thiện tác vụ downstream trên dữ liệu thật không?

Một protocol phổ biến:
1. Huấn luyện baseline trên real train.
2. Huấn luyện model khác trên real train cộng synthetic train.
3. Chọn hyperparameters bằng cùng real validation.
4. Đánh giá trên real test chưa dùng để tạo synthetic data hoặc chọn cấu hình.
5. So sánh theo metric chính, nhóm hiếm và calibration.

Có thể dùng:
- Train on Synthetic, Test on Real (TSTR): huấn luyện trên synthetic, kiểm tra trên real.
- Train on Real, Test on Synthetic (TRTS): kiểm tra mức tương thích theo chiều ngược.
- Train on Real + Synthetic, Test on Real: đánh giá augmentation utility.
- Train on Real, Test on Real: baseline cần thiết.

TSTR thấp có thể chỉ ra synthetic data chưa giữ đủ thông tin dự đoán. TSTR cao không chứng minh privacy hoặc mọi nhóm đều được bao phủ. TRTS cũng không thay thế đánh giá target holdout.

### 4.4. Privacy — quyền riêng tư

Một generator học từ dữ liệu nhạy cảm có thể ghi nhớ hoặc tái tạo các bản ghi huấn luyện. Synthetic data không mặc nhiên là anonymous hay an toàn để chia sẻ.

Cần đánh giá:
- Exact duplicate và near-duplicate.
- Khoảng cách nearest-neighbor tới training records.
- Membership inference risk.
- Attribute inference hoặc disclosure risk.
- Tái tạo thông tin nhận dạng qua tổ hợp feature.
- Differential privacy nếu yêu cầu bảo đảm chính thức.

Không nên chỉ xóa tên và ID rồi tuyên bố dữ liệu synthetic đã ẩn danh. Với dữ liệu cá nhân/y tế/tài chính, cần quy trình privacy review phù hợp và giới hạn truy cập dữ liệu nguồn.

### 4.5. Bốn chiều cần đọc cùng nhau

| Fidelity | Coverage | Utility | Diễn giải |
| --- | --- | --- | --- |
| Cao | Cao | Cao | Tín hiệu tốt, vẫn cần kiểm tra privacy và nhóm đích |
| Cao | Thấp | Thấp/không ổn định | Sinh giống mẫu phổ biến nhưng bỏ sót mode |
| Thấp | Cao | Thấp | Đa dạng nhưng lệch hoặc không hợp lệ |
| Trung bình | Trung bình | Cao | Có thể hữu ích cho task dù không tái tạo hoàn hảo mọi thống kê |
| Cao | Cao | Thấp | Phân phối nhìn giống nhưng không bổ sung tín hiệu dự đoán |
| Cao | Cao | Cao nhưng privacy kém | Không nên chia sẻ trước khi xử lý rủi ro privacy |

Một generator không cần tái tạo mọi chi tiết của dữ liệu thật để có utility, nhưng không được làm sai các quan hệ quan trọng với target.

## 5. Phương pháp tạo synthetic data theo modality

### 5.1. Dữ liệu bảng

Các lựa chọn:
- Rule-based sampling theo schema và business constraints.
- Gaussian mixture theo lớp hoặc nhóm.
- Copula để mô hình hóa quan hệ phụ thuộc giữa biến.
- VAE/GAN/diffusion dành cho tabular data.
- LLM tạo bản ghi dạng text/JSON, sau đó validate theo schema.

Cần kiểm tra kiểu dữ liệu, miền hợp lệ, foreign-key relationships, missingness, rare categories và correlation.

### 5.2. Ảnh

Có thể dùng:
- Rendering từ 3D assets hoặc simulator.
- Diffusion/GAN có điều kiện.
- Domain randomization: ánh sáng, góc nhìn, texture, background.
- Augmentation có kiểm soát.

Rủi ro:
- Texture/lighting artifacts tạo shortcut.
- Generator làm sai chữ, vật thể nhỏ hoặc cấu trúc hình học.
- Synthetic background tương quan giả với class.
- Ảnh đẹp nhưng không đại diện camera triển khai.

Đánh giá bằng task performance trên ảnh thật, subgroup metrics và kiểm tra near-duplicate/memorization; FID chỉ là một chỉ số phân phối feature, không chứng minh utility đầy đủ.

### 5.3. Âm thanh

Synthetic audio có thể được tạo từ:
- Text-to-speech.
- Room/acoustic simulation.
- Noise/reverberation mixing.
- Codec/channel simulation.
- Generative audio models.

Cần kiểm tra transcript, speaker identity, event timing, sampling rate, loudness và acoustic artifacts. Nếu target là nhận dạng người nói, TTS hoặc voice conversion có thể không giữ đúng identity distribution.

### 5.4. Văn bản

Có thể dùng template, rule-based generation hoặc language models để tạo:
- Paraphrases.
- Rare intents.
- Error reports.
- Domain-specific scenarios.
- Question-answer pairs.

Cần xác minh factual correctness, label consistency, semantic diversity, duplicate và style artifacts. Nếu mọi synthetic samples đều mang một văn phong của generator, classifier có thể học nhận diện văn phong thay vì ý nghĩa.

### 5.5. Chuỗi thời gian

Nguồn tạo:
- Physical/system simulator.
- State-space models.
- Autoregressive models.
- Time-series GAN/diffusion.
- Scenario injection cho events hiếm.

Cần bảo toàn:
- Temporal order và causality.
- Autocorrelation/seasonality.
- Cross-channel dependencies.
- Event duration và transition probabilities.
- Units, sampling intervals và missingness patterns.

Không dùng future information để tạo features/labels cho forecast origin quá khứ. Đánh giá theo temporal holdout, không random split các cửa sổ chồng lấn.

### 5.6. Đồ thị

Synthetic graphs có thể được tạo theo:
- Random graph families.
- Block models hoặc community models.
- Domain constraints cho molecules/knowledge graphs.
- Graph generative models.

Cần kiểm tra degree distribution, component structure, motifs, node/edge attributes, label homophily/heterophily và graph validity. Một graph có cùng degree distribution nhưng topology/semantic relations khác vẫn có thể không phù hợp target task.

## 6. Ví dụ thực hành: sinh dữ liệu bảng theo từng lớp bằng Gaussian Mixture

Ví dụ này minh họa bài toán classification với feature liên tục. Generator được fit riêng trên real training data của từng lớp, sau đó tạo synthetic samples để bổ sung. Đây là baseline thống kê đơn giản, không phải generator phù hợp cho mọi dataset.

### 6.1. Quy tắc thí nghiệm

Giả sử:
- $X_{\mathrm{train}},y_{\mathrm{train}}$: dữ liệu thật của tập train.
- $X_{\mathrm{val}},y_{\mathrm{val}}$: dữ liệu thật, dùng chọn tỷ lệ synthetic và hyperparameters.
- $X_{\mathrm{test}},y_{\mathrm{test}}$: dữ liệu thật, khóa đến bước đánh giá cuối.
- Các split được tạo theo source/entity/time phù hợp, trước khi fit scaler hoặc generator.

Không fit generator trên validation/test. Không dùng test labels để chọn số components, tỷ lệ synthetic hay class sampling.

### 6.2. Fit class-conditional generators

Với mỗi lớp $c$, ước lượng:

$$
P_{\mathrm{syn}}(x\mid y=c)
\approx
\operatorname{GMM}_c(x).
$$

GMM mô hình hóa phân phối như hỗn hợp Gaussian:

$$
p(x\mid y=c)
=
\sum_{j=1}^{K_c}
\pi_{cj}
\mathcal N(x;\mu_{cj},\Sigma_{cj}).
$$

Mỗi thành phần có trọng số $\pi_{cj}$, mean $\mu_{cj}$ và covariance $\Sigma_{cj}$. Dùng covariance dạng diagonal trong ví dụ để giảm số tham số và ổn định hơn khi dữ liệu ít.

```python
import numpy as np
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler


def fit_class_conditional_gmms(
    X_train,
    y_train,
    requested_components=3,
    random_state=42,
):
    X_train = np.asarray(X_train, dtype=np.float64)
    y_train = np.asarray(y_train)

    if X_train.ndim != 2 or len(X_train) != len(y_train):
        raise ValueError("X_train phải là ma trận khớp số nhãn")
    if not np.isfinite(X_train).all():
        raise ValueError("Ví dụ GMM yêu cầu X_train đã xử lý missing/Inf")

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_train)

    generators = {}
    for class_id in np.unique(y_train):
        X_class = X_scaled[y_train == class_id]

        if len(X_class) < 2:
            raise ValueError(
                f"Lớp {class_id} có quá ít mẫu để fit GMM"
            )

        n_components = min(
            requested_components,
            max(1, len(X_class) // 20),
            len(X_class),
        )

        generator = GaussianMixture(
            n_components=n_components,
            covariance_type="diag",
            reg_covar=1e-4,
            n_init=3,
            random_state=random_state,
        )
        generator.fit(X_class)
        generators[class_id] = generator

    return scaler, generators
```

Scaler chỉ được fit trên real training set. GMM cũng chỉ nhìn thấy real training examples. Việc chọn số components nên dựa trên validation thực hoặc prior domain knowledge; ví dụ trên dùng heuristic đơn giản để tránh đặt quá nhiều components khi lớp có ít mẫu.

### 6.3. Sinh mẫu theo class counts

```python
def sample_class_conditional(
    generators,
    n_per_class,
    random_state=123,
):
    rng = np.random.default_rng(random_state)
    X_parts = []
    y_parts = []

    for class_id, n_samples in n_per_class.items():
        if class_id not in generators:
            raise ValueError(f"Không có generator cho class {class_id}")
        if n_samples < 0:
            raise ValueError("Số synthetic samples không được âm")
        if n_samples == 0:
            continue

        # Dùng seed riêng theo lớp để tái lập.
        seed = int(rng.integers(0, 2**31 - 1))
        generator = generators[class_id]
        # GaussianMixture.sample dùng random_state đã lưu trên estimator.
        generator.random_state = seed
        X_class, _ = generator.sample(n_samples)
        X_parts.append(X_class)
        y_parts.append(
            np.full(n_samples, class_id, dtype=np.asarray(class_id).dtype)
        )

    if not X_parts:
        raise ValueError("Không yêu cầu sinh synthetic samples nào")

    return np.vstack(X_parts), np.concatenate(y_parts)
```

Số mẫu theo lớp được truyền tường minh để kiểm soát class prior tổng hợp. Nếu sinh cân bằng lớp, đó là một lựa chọn sampling có chủ đích, không phải ước lượng prevalence tự nhiên của target.

### 6.4. Tạo tập real-plus-synthetic

```python
def combine_real_and_synthetic(
    X_real_scaled,
    y_real,
    X_synthetic_scaled,
    y_synthetic,
):
    X_real_scaled = np.asarray(X_real_scaled)
    X_synthetic_scaled = np.asarray(X_synthetic_scaled)
    y_real = np.asarray(y_real)
    y_synthetic = np.asarray(y_synthetic)

    if X_real_scaled.ndim != 2 or X_synthetic_scaled.ndim != 2:
        raise ValueError("Feature arrays phải là ma trận 2 chiều")
    if X_real_scaled.shape[1] != X_synthetic_scaled.shape[1]:
        raise ValueError("Real và synthetic feature dimensions không khớp")
    if len(X_real_scaled) != len(y_real):
        raise ValueError("Real features/labels không khớp")
    if len(X_synthetic_scaled) != len(y_synthetic):
        raise ValueError("Synthetic features/labels không khớp")

    X_augmented = np.vstack([X_real_scaled, X_synthetic_scaled])
    y_augmented = np.concatenate([y_real, y_synthetic])

    return X_augmented, y_augmented
```

Cần lưu một cột provenance hoặc danh sách sample IDs để phân biệt real và synthetic sau khi ghép. Không để generator tạo sample IDs trùng với ID thật.

### 6.5. So sánh real-only với real-plus-synthetic

Ví dụ dưới đây dùng cùng một classifier và cùng real validation set. Tỷ lệ synthetic chỉ được chọn dựa trên validation; test được giữ lại cho báo cáo cuối.

```python
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (
    balanced_accuracy_score,
    f1_score,
    log_loss,
)


def fit_and_evaluate_on_validation(
    X_train,
    y_train,
    X_val,
    y_val,
    random_state=42,
):
    model = HistGradientBoostingClassifier(
        max_iter=150,
        learning_rate=0.08,
        random_state=random_state,
    )
    model.fit(X_train, y_train)

    predictions = model.predict(X_val)
    probabilities = model.predict_proba(X_val)

    return {
        "model": model,
        "macro_f1": f1_score(
            y_val,
            predictions,
            average="macro",
        ),
        "balanced_accuracy": balanced_accuracy_score(
            y_val,
            predictions,
        ),
        "log_loss": log_loss(
            y_val,
            probabilities,
            labels=model.classes_,
        ),
    }
```

Thực hiện hai nhánh:
- Real-only: train classifier trên $X_{\mathrm{train}},y_{\mathrm{train}}$.
- Augmented: train classifier trên real train cộng synthetic train.
- Chọn tỷ lệ synthetic và hyperparameters bằng validation thật.
- Sau khi khóa cấu hình, fit lại theo protocol đã định và đánh giá test thật một lần.

Không dùng synthetic validation thay cho real validation nếu mục tiêu là target distribution thực tế.

### 6.6. Đọc kết quả

Giả sử kết quả minh họa:

| Model | Macro-F1 trên real validation | Balanced accuracy | Log loss |
| --- | ---: | ---: | ---: |
| Real-only | 0.74 | 0.76 | 0.51 |
| Real + synthetic 25% | 0.78 | 0.80 | 0.46 |
| Real + synthetic 100% | 0.72 | 0.75 | 0.63 |

Có thể diễn giải:
- Tỷ lệ synthetic vừa phải cải thiện các metric trên validation thật.
- Thêm quá nhiều synthetic làm chất lượng giảm, có thể do generator bias hoặc thay đổi phân phối huấn luyện.
- Cần kiểm tra nhóm hiếm, calibration, nhiều seeds và test holdout trước khi kết luận.

Các con số trên chỉ là ví dụ minh họa cách đọc kết quả, không phải benchmark hay kết quả chạy thực tế.

## 7. Đo khoảng cách giữa synthetic và target distribution

### 7.1. So sánh thống kê biên

Với từng feature:
- Mean và standard deviation.
- Median và quantiles.
- Histogram/ECDF.
- Tỷ lệ missing.
- Tỷ lệ category hiếm.
- Min/max và constraint violations.

Đây là bước kiểm tra nhanh. Hai dataset có mean và variance giống nhau vẫn có thể khác nhiều về joint distribution.

### 7.2. So sánh quan hệ đa biến

Kiểm tra:
- Correlation/covariance matrix.
- Conditional distributions theo class/domain.
- Feature interactions.
- Tail dependence và rare combinations.
- Temporal autocorrelation/cross-correlation.
- Graph degree, motifs và community structure.

Có thể dùng Maximum Mean Discrepancy (MMD), energy distance hoặc classifier two-sample test để phát hiện khác biệt phân phối. Kết quả phụ thuộc kernel, feature representation, sample size và power của phép kiểm định; p-value nhỏ không cho biết sai lệch có quan trọng với task hay không.

### 7.3. Class-conditional comparison

So sánh $P_{\mathrm{syn}}(x\mid y)$ với $P_{\mathrm{real}}(x\mid y)$ theo từng lớp thay vì chỉ so toàn bộ dữ liệu. Một generator có thể khớp phân phối tổng thể do lớp phổ biến chi phối nhưng sinh sai lớp hiếm.

Cần báo:
- Số real và synthetic samples mỗi class.
- Feature statistics theo class.
- Coverage của các subgroup.
- Metric downstream theo class.
- Confidence interval nếu sample nhỏ.

### 7.4. Target distribution có thể thay đổi theo thời gian

Nếu deployment distribution thay đổi theo mùa, thiết bị hoặc hành vi người dùng:
- Giữ validation/test theo thời gian.
- Theo dõi feature drift và label prevalence.
- Đánh giá synthetic data theo từng period/domain.
- Không trộn dữ liệu tương lai vào generator dùng để mô phỏng quá khứ.
- Cập nhật generator chỉ theo dữ liệu đã có tại thời điểm tương ứng.

Synthetic data được tạo từ một snapshot cũ có thể nhanh chóng mất tính đại diện khi target distribution drift.

## 8. Chọn tỷ lệ synthetic và chiến lược trộn

### 8.1. Tỷ lệ synthetic

Với $N_r$ mẫu thật và $N_s$ mẫu tổng hợp:

$$
\lambda
=
\frac{N_s}{N_r+N_s}.
$$

Có thể thử các mức như 0, 0.1, 0.25, 0.5 và 0.75, nhưng phạm vi phù hợp tùy chất lượng generator và task. Luôn có baseline $\lambda=0$ (real-only).

### 8.2. Sampling theo lớp hoặc theo nhóm

Có thể oversample:
- Class hiếm.
- Điều kiện môi trường ít gặp.
- Subgroup có hiệu năng kém.
- Failure modes quan trọng.

Nhưng cần tránh tạo quá nhiều biến thể gần giống nhau của một mode. Theo dõi effective sample diversity, không chỉ tổng số hàng.

### 8.3. Sample weighting

Không nhất thiết mỗi synthetic sample có trọng số bằng real sample. Có thể dùng:
- Trọng số thấp hơn cho synthetic samples có confidence thấp.
- Trọng số theo quality bucket.
- Trọng số theo domain/condition coverage.
- Importance weights nếu có ước lượng density ratio đáng tin cậy.

Importance weighting thường có dạng:

$$
w(x)=\frac{p_{\mathrm{target}}(x)}
{p_{\mathrm{train}}(x)}.
$$

Ước lượng density ratio trong không gian nhiều chiều có thể rất nhiễu. Cần clipping/regularization và validation; trọng số quá lớn làm variance tăng và một số mẫu chi phối training. Không dùng test labels hoặc test feature distribution theo cách vi phạm protocol để fit trọng số.

### 8.4. Curriculum và mixing schedule

Có thể thay đổi tỷ lệ synthetic trong quá trình huấn luyện:
- Warm-up bằng real data.
- Thêm synthetic khi backbone đã học các đặc trưng cơ bản.
- Giảm synthetic ở giai đoạn cuối nếu nó làm lệch target.
- Trộn theo class/domain thay vì một tỷ lệ toàn cục.

Đây là các giả thuyết cần kiểm tra. Một lịch trộn phức tạp không tự tốt hơn tỷ lệ cố định; so sánh trên validation thật và giữ cùng compute budget.

## 9. Lỗi thường gặp khi sử dụng synthetic data

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Training loss giảm nhưng real validation giảm | Synthetic distribution lệch target | Giảm tỷ lệ, kiểm tra conditional distributions |
| Class hiếm tăng recall nhưng precision giảm mạnh | Synthetic prior khác target prevalence | Kiểm tra PR curve, threshold và calibration |
| Mẫu sinh rất giống nhau | Mode collapse hoặc sampling diversity thấp | Kiểm tra clusters/nearest neighbors, tăng coverage |
| Synthetic samples nhìn hợp lý nhưng task metric không tăng | Fidelity cảm quan không đồng nghĩa utility | TSTR và real-plus-synthetic ablation |
| Synthetic data quá dễ phân biệt với real | Generator artifacts | Classifier two-sample test và audit shortcut |
| Nhóm hiếm vẫn kém | Generator không bao phủ subgroup | Sinh có điều kiện và kiểm tra subgroup real |
| Test score cao bất thường | Test leakage qua generator/tuning/duplicates | Audit provenance, split theo source và khóa test |
| Model ghi nhớ dữ liệu cá nhân | Generator memorization | Duplicate/membership audit, privacy mechanism |
| Performance thay đổi theo seed | Generator hoặc downstream model bất ổn | Nhiều seeds, báo mean/std và CI |
| Synthetic time series dự báo quá tốt | Future leakage hoặc temporal order sai | Temporal split, causal audit và rolling-origin test |
| Synthetic graph có metric cấu trúc đúng nhưng task kém | Topology/semantics không tương thích | Kiểm tra task-specific graph properties |
| Thêm synthetic làm calibration xấu | Class prior hoặc score distribution thay đổi | Hiệu chỉnh trên real validation phản ánh target |

## 10. Thiết kế thí nghiệm kiểm tra tác động đến target

### 10.1. Protocol tối thiểu

1. Xác định target population, thời gian và unit of generalization.
2. Tạo real train/validation/test split theo source/entity/time.
3. Chỉ fit generator trên vùng dữ liệu được phép, thường là real train.
4. Tạo synthetic train và lưu provenance.
5. Kiểm tra schema, constraints, duplicates, fidelity và coverage.
6. Huấn luyện real-only baseline.
7. Huấn luyện real-plus-synthetic ở nhiều tỷ lệ.
8. Chọn generator settings và mixing ratio bằng real validation.
9. Khóa pipeline, đánh giá trên real test độc lập.
10. Báo quality, utility, privacy, group metrics và chi phí.

### 10.2. Các nhánh so sánh

| Nhánh | Dữ liệu train | Mục đích |
| --- | --- | --- |
| A — Real-only | Chỉ real train | Baseline |
| B — Synthetic-only | Chỉ synthetic train | Đo TSTR |
| C — Real + synthetic thấp | Real train + ít synthetic | Kiểm tra augmentation nhẹ |
| D — Real + synthetic cao | Real train + nhiều synthetic | Kiểm tra ảnh hưởng tỷ lệ |
| E — Real + augmentation | Real train + biến đổi trực tiếp | So synthetic generation với augmentation |
| F — Real + synthetic có điều kiện | Bổ sung subgroup/class mục tiêu | Kiểm tra coverage hiếm |

Giữ cùng test set, preprocessing, downstream model capacity và quy tắc tuning. Nếu compute budget khác nhau, báo số bước optimizer và tổng số mẫu được xử lý.

### 10.3. Metric cần báo

- **Predictive utility:** metric phù hợp task (macro-F1, PR-AUC, MAE/RMSE, mAP...).
- **Calibration:** Brier score, ECE hoặc reliability curves khi xác suất có ý nghĩa.
- **Coverage:** class/subgroup/mode coverage.
- **Fidelity:** thống kê biên, quan hệ đa biến và domain constraints.
- **Robustness:** hiệu năng dưới điều kiện hiếm hoặc shift.
- **Privacy:** duplicate, nearest-neighbor và membership risk.
- **Operational cost:** thời gian tạo, lưu trữ, training time và latency.

Không gộp các chiều này thành một điểm tổng hợp tùy ý nếu chưa định nghĩa utility function và trade-off.

### 10.4. Độ bất định và so sánh công bằng

Chạy nhiều seeds hoặc repeated splits khi dữ liệu nhỏ. Nếu mẫu có quan hệ theo cùng người, thiết bị, recording hoặc thời gian, bootstrap theo source groups thay vì coi từng hàng là độc lập.

So sánh paired differences trên cùng real test samples. Báo mean/std hoặc confidence interval. Không chọn seed tốt nhất bằng test score và không dùng test set để chọn generator checkpoint.

## 11. Checklist sử dụng dữ liệu tổng hợp

### Generator và provenance
- [ ] Ghi rõ phương pháp, phiên bản và seed generator.
- [ ] Fit generator chỉ trên dữ liệu được phép.
- [ ] Lưu source IDs, synthetic IDs và generation conditions.
- [ ] Xác định label được sinh bằng quy tắc nào.
- [ ] Kiểm tra schema và domain constraints.

### Distribution quality
- [ ] So sánh marginal và joint distributions.
- [ ] Kiểm tra class-conditional distributions.
- [ ] Đánh giá coverage và diversity.
- [ ] Kiểm tra rare modes và subgroup coverage.
- [ ] Audit exact/near duplicates và artifacts.

### Target utility
- [ ] Có real-only baseline.
- [ ] Validation/test phản ánh target population.
- [ ] Thử nhiều synthetic ratios.
- [ ] Báo metric theo class và subgroup.
- [ ] Kiểm tra calibration và robustness.
- [ ] Giữ test set ngoài generator fitting và model selection.

### Privacy và vận hành
- [ ] Đánh giá memorization và disclosure risk.
- [ ] Có privacy review khi dữ liệu nhạy cảm.
- [ ] Báo compute/storage cost.
- [ ] Có tiêu chí dừng nếu synthetic data không cải thiện target utility.
- [ ] Theo dõi target drift sau triển khai.

## 12. Bài tập tự kiểm tra

### Bài 1 — Phân biệt các phân phối

Một mô hình được train trên 10.000 bản ghi thật và 20.000 bản ghi tổng hợp. Hãy xác định $P_{\mathrm{real}}$, $P_{\mathrm{syn}}$, $P_{\mathrm{train}}$ và $P_{\mathrm{target}}$. Tỷ lệ synthetic $\lambda$ bằng bao nhiêu nếu mỗi hàng có trọng số bằng nhau?

### Bài 2 — Class prior

Target có 2% mẫu lỗi, nhưng generator tạo dữ liệu cân bằng 50% lỗi và 50% bình thường. Nêu hai lợi ích có thể có và hai rủi ro khi huấn luyện với tập trộn này.

### Bài 3 — Fidelity và utility

Synthetic images có FID thấp so với real images nhưng model train trên chúng không cải thiện real test accuracy. Nêu ba giả thuyết và cách kiểm tra.

### Bài 4 — GMM theo lớp

Một lớp có 45 mẫu train. Bạn yêu cầu GMM có 10 components với covariance full. Vì sao có thể không ổn định? Nêu cách đơn giản hóa và dữ liệu nào được phép dùng để chọn số components.

### Bài 5 — Leakage

Generator được fit trên toàn bộ dữ liệu trước khi chia train/validation/test. Vì sao validation/test score có thể lạc quan? Hãy mô tả thứ tự pipeline đúng.

### Bài 6 — Coverage và mode collapse

Generator tạo 100.000 mẫu nhưng 90% thuộc một mode phổ biến. Vì sao số lượng mẫu lớn không chứng minh coverage tốt? Đề xuất hai phép kiểm tra.

### Bài 7 — Sim-to-real

Robot hoạt động tốt trong simulator nhưng kém trên robot thật. Nêu các nguồn sim-to-real gap và hai cách cải thiện dữ liệu mô phỏng hoặc protocol đánh giá.

### Bài 8 — Quyết định tỷ lệ synthetic

Real-only validation macro-F1 là 0.76; real + 25% synthetic đạt 0.79; real + 100% synthetic đạt 0.73. Bạn sẽ chọn cấu hình nào để tiếp tục kiểm tra? Cần những xác nhận nào trước khi triển khai?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** $P_{\mathrm{real}}$ là phân phối của 10.000 hàng thật; $P_{\mathrm{syn}}$ là phân phối generator; $P_{\mathrm{train}}$ là hỗn hợp dùng huấn luyện; $P_{\mathrm{target}}$ là phân phối thật khi triển khai. $\lambda=20.000/(10.000+20.000)=2/3\approx0.667$.

**Bài 2:** Lợi ích: tăng số ví dụ lỗi và có thể cải thiện recall lớp hiếm; hỗ trợ học boundary tốt hơn. Rủi ro: prior huấn luyện lệch target, calibration/precision sai; generator có thể không bao phủ lỗi thực hoặc tạo artifacts.

**Bài 3:** FID chỉ so feature distributions theo extractor nhất định; generator có thể bỏ sót rare modes, sai label hoặc không giữ đặc trưng dự đoán. Kiểm tra class-conditional fidelity, coverage, label correctness, TSTR và real-plus-synthetic utility trên validation.

**Bài 4:** 45 mẫu quá ít để ước lượng nhiều thành phần với covariance full đáng tin cậy; covariance dễ suy biến/overfit. Giảm components, dùng diagonal covariance và regularization. Chọn cấu hình trên real validation, không dùng test.

**Bài 5:** Generator đã thấy thông tin của validation/test, nên synthetic train có thể chứa đặc trưng hoặc bản ghi gần trùng với test. Split real data theo source trước, fit generator trên real train, tạo synthetic train, chọn trên validation và đánh giá test cuối.

**Bài 6:** Nhiều mẫu có thể chỉ là các biến thể gần giống nhau của cùng mode. Kiểm tra cluster/mode proportions, nearest-neighbor diversity, feature covariance và subgroup coverage.

**Bài 7:** Khác biệt vật lý, vật liệu, ma sát, cảm biến, ánh sáng, noise, dynamics và controller. Có thể dùng domain randomization/calibration tốt hơn và đánh giá trên real holdout theo điều kiện triển khai.

**Bài 8:** Chọn tỷ lệ 25% làm ứng viên tiếp tục vì validation tốt hơn baseline, nhưng chưa triển khai ngay. Cần kiểm tra nhiều seeds/CI, subgroup metrics, calibration, privacy/memorization, test holdout độc lập và chi phí tạo dữ liệu.

</details>

## 13. Tài liệu tham khảo

- [The Synthetic Data Vault (SDV)](https://docs.sdv.dev/sdv): công cụ và tài liệu về synthetic tabular data, đánh giá và constraints.
- [Synthesizing Tabular Data using Generative Adversarial Networks (CTGAN)](https://arxiv.org/abs/1907.00503): mô hình GAN có điều kiện cho dữ liệu bảng.
- [Modeling Tabular data using Conditional GAN (CTAB-GAN)](https://arxiv.org/abs/2102.08369): sinh dữ liệu bảng với các đặc tính mixed-type.
- [Modeling Tabular data using Conditional GAN (CTAB-GAN+)](https://arxiv.org/abs/2204.00401): mở rộng tạo dữ liệu bảng và đánh giá utility.
- [On the Challenges of Using Synthetic Data for Machine Learning](https://arxiv.org/abs/2011.07018): thảo luận các thách thức và giới hạn của synthetic data.
- [NIST — Synthetic Data](https://www.nist.gov/itl/iad/mig/synthetic-data): tài nguyên về synthetic data và các vấn đề đánh giá.
- [AISTATS — Detecting Model Overfitting to Training Data via Membership Inference](https://arxiv.org/abs/1709.01604): nền tảng về membership inference và rủi ro privacy.

Công cụ đánh giá chỉ đo được các khía cạnh được định nghĩa trong protocol. Domain constraints, target population, privacy requirements và mức rủi ro chấp nhận được cần được xác định theo ứng dụng.

## Tổng kết

Dữ liệu tổng hợp có thể tăng độ phủ, tạo thêm ví dụ hiếm và giảm chi phí thu thập nhãn, nhưng hiệu quả phụ thuộc vào mức độ phù hợp với phân phối đích. Cần phân biệt fidelity, coverage, utility và privacy; kiểm tra cả phân phối biên lẫn quan hệ đa biến, class prior, rare modes và provenance.

Hãy fit generator trên dữ liệu được phép, giữ real validation/test độc lập, so sánh real-only với nhiều tỷ lệ real-plus-synthetic và chọn cấu hình bằng validation phản ánh deployment. Chỉ kết luận synthetic data hữu ích khi nó cải thiện metric trên real target holdout mà không tạo suy giảm không chấp nhận được về subgroup performance, calibration, robustness hoặc privacy.

