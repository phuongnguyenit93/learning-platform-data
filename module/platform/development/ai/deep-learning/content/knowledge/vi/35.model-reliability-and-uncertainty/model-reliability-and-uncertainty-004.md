# Temperature scaling trên validation và đánh giá sau hiệu chỉnh

> **Học phần:** **AI_DEEP_LEARNING** — chương **Độ tin cậy mô hình**. Một mô hình phân loại có thể dự đoán đúng nhưng quá tự tin, hoặc dự đoán sai với xác suất rất cao. Temperature scaling là phương pháp hiệu chỉnh hậu nghiệm đơn giản: giữ nguyên logits của mô hình đã huấn luyện và học một nhiệt độ dương trên tập validation để điều chỉnh độ sắc của phân phối xác suất. Bài học trình bày cách ước lượng nhiệt độ bằng negative log-likelihood (NLL), cách đánh giá calibration trước và sau hiệu chỉnh trên dữ liệu độc lập, cách đọc reliability diagram cùng ECE/Brier score, và các giới hạn khi phân phối triển khai thay đổi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt predictive accuracy với calibration của xác suất.
2. Giải thích logits, softmax và vai trò của temperature.
3. Viết công thức temperature scaling cho phân loại đa lớp và nhị phân.
4. Giải thích vì sao temperature dương không làm thay đổi thứ tự lớp trong một mẫu.
5. Ước lượng temperature bằng cách tối thiểu hóa NLL trên validation.
6. Giữ cố định trọng số mô hình trong quá trình hiệu chỉnh hậu nghiệm.
7. Thiết kế split train, validation/calibration và test để tránh leakage.
8. Tính NLL, Brier score, ECE và classwise calibration metrics.
9. Đọc reliability diagram và phân biệt overconfidence với underconfidence.
10. So sánh metric trước và sau hiệu chỉnh mà không nhầm calibration với discrimination.
11. Cài đặt temperature scaling bằng PyTorch.
12. Xử lý class imbalance, multi-label outputs và dữ liệu validation ít.
13. Nhận biết giới hạn của một temperature toàn cục khi có subgroup hoặc distribution shift.
14. Lưu temperature cùng model version và tái lập quy trình inference.

## 2. Calibration của xác suất dự đoán

### 2.1. Accuracy và calibration trả lời hai câu hỏi khác nhau

Accuracy đo tỷ lệ dự đoán đúng sau khi chuyển xác suất thành nhãn. Calibration xem xác suất dự đoán có phù hợp với tần suất đúng thực tế hay không.

Ví dụ, xét 100 dự đoán mà mô hình gán confidence khoảng 0,8:
- nếu khoảng 80 dự đoán đúng, confidence gần calibrated;
- nếu chỉ 55 dự đoán đúng, mô hình overconfident;
- nếu 95 dự đoán đúng, mô hình underconfident.

Calibration là thuộc tính của xác suất, không chỉ của nhãn dự đoán cuối cùng.

### 2.2. Định nghĩa calibration

Một mô hình phân loại được gọi là calibrated theo confidence nếu:

\[
P(\hat Y=Y\mid \hat P=p)=p,
\]

trong đó:
- \(\hat Y\): lớp được dự đoán;
- Y: nhãn thật;
- \(\hat P\): confidence của lớp được dự đoán.

Đây là định nghĩa calibration theo confidence, thường được ước lượng bằng cách gom các dự đoán vào bins. Nó không đồng nghĩa với calibration đầy đủ theo từng lớp hoặc mọi điều kiện đầu vào.

Một dạng classwise calibration xem:

\[
P(Y=c\mid \hat P_c=p)=p
\]

cho từng lớp c. Một mô hình có thể calibrated theo confidence tổng thể nhưng vẫn miscalibrated ở một số lớp hoặc nhóm dữ liệu.

### 2.3. Overconfidence và underconfidence

- **Overconfidence:** xác suất dự đoán cao hơn tần suất đúng quan sát được.
- **Underconfidence:** xác suất dự đoán thấp hơn tần suất đúng.
- **Well-calibrated:** xác suất dự đoán gần với tần suất đúng trong các nhóm xác suất tương ứng.

Ví dụ:

| Confidence trung bình | Accuracy quan sát | Diễn giải |
| ---: | ---: | --- |
| 0,90 | 0,65 | Overconfident |
| 0,70 | 0,70 | Gần calibrated |
| 0,55 | 0,80 | Underconfident |

Các con số trên chỉ minh họa cho một nhóm dự đoán. Cần nhiều mẫu và uncertainty interval để kết luận.

### 2.4. Vì sao calibration quan trọng?

Xác suất thường được dùng cho quyết định downstream:
- tự động chấp nhận hay chuyển cho con người;
- ưu tiên kiểm tra các trường hợp rủi ro;
- chọn ngưỡng cảnh báo;
- kết hợp nhiều mô hình;
- lập kế hoạch tài nguyên;
- truyền uncertainty cho hệ thống tiếp theo.

Nếu confidence 0,95 chỉ tương ứng accuracy 0,70, chính sách dựa vào ngưỡng 0,95 có thể chấp nhận quá nhiều dự đoán sai.

Calibration tốt không tự làm mô hình chính xác hơn. Nó giúp xác suất phản ánh độ tin cậy thực nghiệm tốt hơn trên phân phối được đánh giá.

## 3. Logits và temperature scaling

### 3.1. Logits trước softmax

Với K lớp, mô hình trả logits:

\[
z(x)=[z_1(x),z_2(x),\ldots,z_K(x)].
\]

Logits là điểm số chưa chuẩn hóa. Xác suất softmax:

\[
p_k(x)=
\frac{\exp(z_k(x))}
{\sum_{j=1}^{K}\exp(z_j(x))}.
\]

Softmax chuyển logits thành phân phối có tổng bằng 1. Chênh lệch giữa logits quyết định độ tập trung của phân phối.

### 3.2. Temperature scaling

Temperature scaling chia toàn bộ logits cho một scalar nhiệt độ T dương:

\[
p_k^{(T)}(x)=
\frac{\exp(z_k(x)/T)}
{\sum_{j=1}^{K}\exp(z_j(x)/T)},
\qquad T>0.
\]

T được học trên validation, trong khi trọng số của mô hình phân loại được giữ cố định.

- \(T>1\): logits được làm nhỏ tương đối, phân phối thường mềm hơn và confidence giảm.
- \(0<T<1\): logits được phóng đại tương đối, phân phối sắc hơn và confidence thường tăng.
- \(T=1\): không thay đổi dự đoán xác suất.

Nhiệt độ là một tham số hiệu chỉnh duy nhất cho toàn bộ logits trong cấu hình scalar temperature scaling.

### 3.3. Ví dụ trực giác

Giả sử logits của một mẫu là:

\[
z=[4,2,0].
\]

Khi T=1, softmax tập trung nhiều vào lớp đầu. Khi T=2:

\[
z/T=[2,1,0],
\]

phân phối bớt sắc hơn. Khi T=0,5:

\[
z/T=[8,4,0],
\]

phân phối tập trung mạnh hơn vào lớp đầu.

Temperature scaling thay đổi độ lớn tương đối của chênh lệch logits trước softmax, không thay đổi thứ tự logits nếu T dương.

### 3.4. Vì sao nhãn dự đoán không đổi?

Vì T>0:

\[
\arg\max_k z_k/T=\arg\max_k z_k.
\]

Do đó, trong phân loại đa lớp với một scalar T:
- top-1 class không đổi;
- thứ tự các lớp trong cùng một mẫu không đổi;
- top-k class set không đổi nếu không có tie thay đổi do số học.

Temperature scaling thay đổi xác suất và confidence, nhưng không thay đổi decision boundary argmax. Vì vậy, accuracy top-1 thường giữ nguyên.

### 3.5. Temperature không sửa mọi vấn đề của mô hình

Temperature scaling không:
- sửa nhãn dự đoán sai;
- tăng khả năng phân biệt lớp;
- khắc phục data leakage;
- học quan hệ calibration riêng cho từng lớp;
- bảo đảm calibrated trên domain mới;
- phát hiện mọi mẫu OOD;
- thay thế uncertainty estimation khi cần epistemic uncertainty.

Nếu mô hình có ranking kém hoặc representation yếu, một scalar T không giải quyết được nguyên nhân đó.

## 4. Ước lượng temperature trên validation

### 4.1. Giữ mô hình cố định

Quy trình chuẩn:

1. Huấn luyện mô hình trên train set.
2. Chọn checkpoint theo validation protocol.
3. Chạy checkpoint đã cố định trên validation để lưu logits.
4. Tối ưu temperature bằng logits và nhãn validation.
5. Đóng băng temperature.
6. Đánh giá mô hình trước và sau hiệu chỉnh trên test độc lập.

Trong bước 4, chỉ tối ưu T. Không cập nhật backbone, classifier head hoặc bất kỳ trọng số mô hình nào.

### 4.2. Tối ưu negative log-likelihood

Với N mẫu validation có nhãn \(y_i\), NLL sau hiệu chỉnh:

\[
\mathcal L_{\mathrm{NLL}}(T)=
-\frac{1}{N}
\sum_{i=1}^{N}
\log p_{i,y_i}^{(T)}.
\]

Chọn:

\[
T^*=\arg\min_{T>0}\mathcal L_{\mathrm{NLL}}(T).
\]

NLL là proper scoring rule: trong kỳ vọng, dự đoán xác suất đúng với phân phối thật sẽ tối ưu expected log loss. Nó xét toàn bộ phân phối xác suất, không chỉ confidence của lớp dự đoán.

### 4.3. Vì sao tối ưu NLL thay vì ECE?

ECE thường được tính bằng cách gom confidence thành bins rồi lấy sai lệch giữa accuracy và confidence. Hàm này phụ thuộc binning và không trơn theo T tại các ranh giới bin.

NLL:
- có dạng mục tiêu rõ ràng;
- khả vi theo T;
- sử dụng xác suất của nhãn đúng;
- thường ổn định hơn để tối ưu scalar temperature.

ECE vẫn hữu ích để báo cáo, nhưng không nhất thiết là mục tiêu tối ưu tốt nhất cho một tham số calibration.

### 4.4. Tối ưu trong miền T dương

Không tối ưu trực tiếp một T có thể trở thành số âm. Dùng tham số hóa:

\[
T=\exp(\tau),
\]

với \(\tau\in\mathbb R\). T luôn dương.

Có thể tối ưu \(\tau\) bằng LBFGS hoặc một optimizer scalar. Với một tham số, LBFGS thường thuận tiện. Nên lưu T cuối cùng, NLL trước/sau trên validation và trạng thái hội tụ.

### 4.5. Dữ liệu validation cần đại diện

Temperature được ước lượng tốt nhất khi validation:
- phản ánh phân phối dự kiến khi triển khai;
- có đủ mẫu và support cho các lớp quan trọng;
- không bị trùng hoặc rò rỉ với train/test;
- được gán nhãn theo cùng guideline;
- có preprocessing và class order giống inference.

Nếu validation chỉ chứa các mẫu dễ, temperature có thể không phù hợp với các trường hợp khó. Nếu validation có prevalence khác production, calibration tổng thể có thể lệch theo production.

### 4.6. Validation dùng cho model selection và calibration

Nếu cùng một validation set được dùng để:
- chọn checkpoint;
- thử nhiều kiến trúc;
- tune nhiều hyperparameters;
- chọn preprocessing;
- fit temperature;

thì temperature có thể bị optimistic do validation đã tham gia nhiều quyết định.

Khi đủ dữ liệu, nên tách:
- train set;
- model-selection validation;
- calibration validation;
- final test.

Nếu dữ liệu hạn chế, có thể dùng cross-validation hoặc out-of-fold logits để tạo tập calibration hiệu quả hơn. Cần ghi rõ protocol và tránh dùng test labels để fit temperature.

## 5. Quy trình đánh giá trước và sau hiệu chỉnh

### 5.1. Sơ đồ dữ liệu

~~~text
                 Labeled dataset
                       |
                 Split by protocol
                       |
          +------------+-------------+
          |            |             |
        Train     Validation       Test
          |            |             |
      Fit model    Select/freeze   Hold out
          |          checkpoint       |
          v            |              |
      Model weights    v              |
          |        Save validation    |
          |          logits            |
          |            |               |
          |        Fit T on labels     |
          |            |               |
          +------ Model + T -----------+
                       |
               Test logits / T
                       |
            Compare before vs after
             NLL, Brier, ECE, plots
~~~

Test labels chỉ được dùng để đánh giá cuối cùng, không được dùng để chọn T.

### 5.2. Metric cần báo cáo

Nên báo đồng thời:

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| Calibration | ECE | Sai lệch confidence-accuracy theo bins |
| Calibration | Classwise ECE | Sai lệch theo từng lớp |
| Proper scoring | NLL | Chất lượng toàn phân phối xác suất |
| Proper scoring | Brier score | Sai số bình phương giữa xác suất và nhãn |
| Discrimination | Accuracy | Tỷ lệ dự đoán đúng |
| Discrimination | AUROC | Khả năng xếp hạng positive/negative |
| Operational | Coverage-risk | Chất lượng khi chỉ nhận mẫu confidence cao |

Không nên chỉ báo ECE. Hai mô hình có ECE gần nhau vẫn có thể có NLL và Brier khác đáng kể.

### 5.3. Bảng trước/sau hiệu chỉnh

Một bảng báo cáo nên có:

| Metric | Validation trước | Validation sau | Test trước | Test sau |
| --- | ---: | ---: | ---: | ---: |
| NLL | ... | ... | ... | ... |
| Brier score | ... | ... | ... | ... |
| ECE | ... | ... | ... | ... |
| Accuracy | ... | ... | ... | ... |
| Macro-F1 | ... | ... | ... | ... |

NLL và calibration metrics trên validation sau fit T có thể lạc quan vì T được tối ưu trên chính validation. Kết quả test độc lập mới là ước lượng quan trọng hơn về hiệu quả tổng quát hóa của calibration.

### 5.4. Calibration không đồng nghĩa discrimination

Discrimination xem mô hình có phân biệt đúng thứ tự các mẫu/lớp hay không. Calibration xem xác suất có khớp tần suất đúng hay không.

Với scalar temperature scaling cho multiclass:
- argmax trong mỗi mẫu không đổi;
- accuracy không đổi;
- ranking lớp trong một mẫu không đổi;
- NLL, Brier và ECE có thể thay đổi.

Các metric dựa trên score giữa nhiều mẫu, ví dụ một số dạng AUROC khi dùng xác suất softmax theo lớp, không nên mặc định bất biến với temperature vì mẫu số softmax phụ thuộc từng mẫu. Hãy tính lại metric thay vì suy đoán.

## 6. Reliability diagram

### 6.1. Cách xây dựng

Với mỗi mẫu i:
- confidence \(c_i=\max_k p_{ik}\);
- correctness \(a_i=\mathbb 1[\arg\max_k p_{ik}=y_i]\).

Chia confidence thành M bins. Với bin m:

\[
acc(B_m)=\frac{1}{|B_m|}
\sum_{i\in B_m}a_i,
\]

\[
conf(B_m)=\frac{1}{|B_m|}
\sum_{i\in B_m}c_i.
\]

Reliability diagram vẽ:
- trục x: confidence trung bình trong bin;
- trục y: accuracy thực nghiệm trong bin;
- đường chéo y=x: calibration lý tưởng.

### 6.2. Đọc biểu đồ

- Điểm dưới đường chéo: confidence lớn hơn accuracy, tức overconfidence.
- Điểm trên đường chéo: confidence nhỏ hơn accuracy, tức underconfidence.
- Điểm gần đường chéo: calibration tương đối tốt ở vùng confidence đó.

Không nên đọc một bin có rất ít mẫu như bằng chứng chắc chắn. Cần hiển thị count hoặc error bars theo bin.

### 6.3. ECE

Expected Calibration Error theo confidence bins:

\[
ECE=
\sum_{m=1}^{M}
\frac{|B_m|}{N}
\left|acc(B_m)-conf(B_m)\right|.
\]

ECE thấp hơn thường được xem là tốt hơn theo cách chia bins đã chọn. Tuy nhiên, ECE:
- phụ thuộc số lượng và cách chia bins;
- có thể che lỗi cục bộ;
- không phải proper scoring rule;
- có thể bị bias khi bins ít mẫu;
- không phản ánh calibration theo lớp đầy đủ.

Báo số bins, binning strategy và sample counts.

### 6.4. MCE

Maximum Calibration Error:

\[
MCE=\max_m|acc(B_m)-conf(B_m)|.
\]

MCE phản ánh sai lệch lớn nhất trong một bin. Nó nhạy với bin ít mẫu và outliers, nên cần diễn giải cùng counts và confidence intervals.

### 6.5. Adaptive/equal-mass bins

Equal-width bins chia [0,1] thành khoảng bằng nhau. Equal-mass bins cố gắng có số mẫu tương đương trong mỗi bin.

Equal-mass có thể giảm vấn đề bin rỗng ở vùng confidence ít dữ liệu, nhưng ranh giới bin phụ thuộc mẫu đánh giá. Khi so sánh mô hình, phải dùng cùng binning policy và công bố nó.

## 7. Brier score và NLL

### 7.1. Multiclass Brier score

Với K lớp và one-hot label \(y_{ik}\):

\[
Brier=
\frac{1}{N}\sum_{i=1}^{N}
\sum_{k=1}^{K}(p_{ik}-y_{ik})^2.
\]

Brier score thấp hơn tốt hơn. Nó xét toàn bộ vector xác suất và phạt dự đoán xác suất sai. Một số tài liệu dùng convention chia thêm K; khi báo cáo phải nêu công thức để so sánh đúng.

### 7.2. Negative log-likelihood

\[
NLL=-\frac{1}{N}\sum_i\log p_{i,y_i}.
\]

NLL phạt rất mạnh các dự đoán gán xác suất cực thấp cho nhãn đúng. Vì vậy, một số dự đoán sai nhưng cực kỳ tự tin có thể làm NLL tăng đáng kể.

### 7.3. Vì sao dùng nhiều metric?

- ECE tóm tắt chênh lệch confidence-accuracy theo bins.
- Brier xét sai số bình phương trên toàn phân phối.
- NLL phạt xác suất rất thấp cho nhãn đúng.
- Accuracy đo nhãn top-1.

Một temperature có thể cải thiện NLL nhưng ECE thay đổi ít hoặc ngược lại. Cần xem reliability diagram và các metric bổ sung để hiểu kết quả.

## 8. Temperature scaling cho các dạng bài toán

### 8.1. Multiclass classification

Dùng một scalar T cho vector logits [N,K]:

\[
p_i^{(T)}=\operatorname{softmax}(z_i/T).
\]

Đây là trường hợp chuẩn và đơn giản nhất. Một T duy nhất làm thay đổi độ sắc của mọi mẫu theo cùng quy tắc.

### 8.2. Binary classification

Nếu model trả một logit z cho lớp positive:

\[
p^{(T)}=\sigma(z/T),
\]

trong đó \(\sigma\) là sigmoid.

Nếu model trả hai logits cho hai lớp, có thể dùng softmax với scalar T như multiclass. Cần nhất quán với cách model được huấn luyện và cách tính loss.

### 8.3. Multi-label classification

Với K nhãn độc lập:

\[
p_k^{(T)}=\sigma(z_k/T).
\]

Có thể dùng một T chung hoặc T riêng từng class. T chung ít tham số và giảm nguy cơ overfit; per-class temperatures linh hoạt hơn nhưng cần nhiều validation labels cho mỗi class.

Multi-label không dùng softmax vì các nhãn không loại trừ lẫn nhau. Tối ưu NLL tương ứng thường dùng binary cross-entropy trên từng label với masking cho nhãn chưa biết.

### 8.4. Dense prediction và segmentation

Logits segmentation thường có shape [N,K,H,W]. Có thể áp dụng scalar T cho mọi pixel:

\[
p_{n,k,h,w}^{(T)}
=\operatorname{softmax}_k(z_{n,k,h,w}/T).
\]

Tuy nhiên, pixel trong cùng ảnh có tương quan mạnh. Không coi hàng triệu pixel là hàng triệu quan sát độc lập khi tính uncertainty hoặc confidence intervals. Có thể báo calibration theo ảnh, vùng hoặc class, tùy mục tiêu.

### 8.5. Detection

Object detection có nhiều loại score:
- class probabilities;
- objectness;
- localization confidence;
- IoU quality.

Một scalar T trên class logits không tự hiệu chỉnh objectness hoặc localization quality. Cần xác định score nào được dùng để ra quyết định và đánh giá calibration cho score đó.

### 8.6. Sequence prediction

Với token-level classification hoặc speech recognition, có thể áp dụng temperature trên logits mỗi timestep/token. Nhưng token trong cùng sequence phụ thuộc nhau; nên báo metric theo sequence/domain và tránh giả định IID khi tính khoảng tin cậy.

## 9. Python: fit temperature bằng PyTorch

### 9.1. Module temperature scaler

Ví dụ sau dành cho multiclass logits có shape [N,K]. Mô hình gốc không được cập nhật; chỉ tham số log-temperature được tối ưu.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class TemperatureScaler(nn.Module):
    def __init__(self, initial_temperature=1.0):
        super().__init__()
        if initial_temperature <= 0:
            raise ValueError("initial_temperature must be positive")

        self.log_temperature = nn.Parameter(
            torch.tensor(float(initial_temperature)).log()
        )

    @property
    def temperature(self):
        return self.log_temperature.exp()

    def forward(self, logits):
        return logits / self.temperature
~~~

### 9.2. Fit trên validation logits

~~~python
def fit_temperature(
    validation_logits,
    validation_labels,
    max_iter=100,
):
    # Use float32 for stable scalar optimization, even if inference used AMP.
    logits = validation_logits.detach().to(dtype=torch.float32)
    labels = validation_labels.detach().to(
        device=logits.device,
        dtype=torch.long,
    )

    if logits.ndim != 2:
        raise ValueError("Expected logits with shape [N, K]")
    if labels.ndim != 1 or labels.shape[0] != logits.shape[0]:
        raise ValueError("Expected labels with shape [N]")
    if logits.shape[0] == 0:
        raise ValueError("Validation set must not be empty")
    if not torch.isfinite(logits).all():
        raise ValueError("Validation logits contain non-finite values")
    if labels.min() < 0 or labels.max() >= logits.shape[1]:
        raise ValueError("Labels are outside the class index range")

    scaler = TemperatureScaler().to(
        device=logits.device,
        dtype=logits.dtype,
    )

    optimizer = torch.optim.LBFGS(
        [scaler.log_temperature],
        lr=0.1,
        max_iter=max_iter,
        line_search_fn="strong_wolfe",
    )

    nll_before = F.cross_entropy(logits, labels).item()

    def closure():
        optimizer.zero_grad()
        scaled_logits = scaler(logits)
        loss = F.cross_entropy(scaled_logits, labels)
        loss.backward()
        return loss

    optimizer.step(closure)

    with torch.no_grad():
        temperature = scaler.temperature.clamp(
            min=1e-3,
            max=1e3,
        )
        scaler.log_temperature.copy_(temperature.log())
        nll_after = F.cross_entropy(
            scaler(logits),
            labels,
        ).item()

    return {
        "temperature": float(scaler.temperature.item()),
        "nll_before": nll_before,
        "nll_after": nll_after,
        "scaler": scaler,
    }
~~~

Hàm nhận logits đã được tính sẵn từ checkpoint cố định. Không truyền logits từ test set. Việc detach ngăn gradient lan ngược về mô hình gốc; optimizer chỉ nhận tham số log_temperature.

### 9.3. Thu thập validation logits

~~~python
@torch.no_grad()
def collect_logits(model, data_loader, device):
    model.eval()

    all_logits = []
    all_labels = []

    for inputs, labels in data_loader:
        inputs = inputs.to(device)
        labels = labels.to(device)

        logits = model(inputs)
        all_logits.append(logits.detach())
        all_labels.append(labels.detach())

    return (
        torch.cat(all_logits, dim=0),
        torch.cat(all_labels, dim=0),
    )


# validation_logits, validation_labels = collect_logits(
#     model, validation_loader, device
# )
#
# calibration = fit_temperature(
#     validation_logits,
#     validation_labels,
# )
#
# temperature = calibration["temperature"]
~~~

Nếu model trả dictionary hoặc tuple, cần lấy đúng logits của task cần hiệu chỉnh. DataLoader phải dùng cùng preprocessing và class mapping như inference. Không áp dụng softmax trước khi lưu logits; temperature scaling cần logits chưa chuẩn hóa.

### 9.4. Inference sau hiệu chỉnh

~~~python
@torch.no_grad()
def predict_calibrated(model, inputs, temperature):
    model.eval()
    logits = model(inputs)
    calibrated_logits = logits / float(temperature)
    probabilities = torch.softmax(calibrated_logits, dim=-1)
    return probabilities
~~~

Trong production, có thể lưu temperature trong model artifact/config. Nếu model checkpoint hoặc class order thay đổi, phải kiểm tra lại calibration. Không dùng T đã fit cho một checkpoint khác mà không xác nhận.

## 10. Python: đánh giá calibration

### 10.1. ECE và reliability bins

~~~python
import torch
import torch.nn.functional as F


@torch.no_grad()
def multiclass_calibration_metrics(
    logits,
    labels,
    n_bins=15,
):
    if logits.ndim != 2:
        raise ValueError("Expected logits with shape [N, K]")
    if labels.ndim != 1 or labels.shape[0] != logits.shape[0]:
        raise ValueError("Expected labels with shape [N]")
    if n_bins < 1:
        raise ValueError("n_bins must be at least 1")

    if logits.shape[0] == 0:
        raise ValueError("Evaluation set must not be empty")
    logits = logits.float()
    labels = labels.to(device=logits.device, dtype=torch.long)
    if labels.min() < 0 or labels.max() >= logits.shape[1]:
        raise ValueError("Labels are outside the class index range")
    probabilities = torch.softmax(logits, dim=-1)

    confidence, predictions = probabilities.max(dim=-1)
    correct = predictions.eq(labels).float()

    nll = F.cross_entropy(logits, labels).item()

    one_hot = F.one_hot(
        labels,
        num_classes=logits.shape[1],
    ).to(probabilities.dtype)

    brier = (
        (probabilities - one_hot).pow(2).sum(dim=-1).mean().item()
    )

    bin_edges = torch.linspace(
        0.0,
        1.0,
        n_bins + 1,
        device=logits.device,
        dtype=confidence.dtype,
    )

    ece = torch.zeros((), device=logits.device)
    mce = torch.zeros((), device=logits.device)
    bin_rows = []

    for bin_index in range(n_bins):
        lower = bin_edges[bin_index]
        upper = bin_edges[bin_index + 1]

        if bin_index == n_bins - 1:
            in_bin = (confidence >= lower) & (confidence <= upper)
        else:
            in_bin = (confidence >= lower) & (confidence < upper)

        count = int(in_bin.sum().item())
        if count == 0:
            continue

        bin_accuracy = correct[in_bin].mean()
        bin_confidence = confidence[in_bin].mean()
        gap = (bin_accuracy - bin_confidence).abs()

        ece += in_bin.float().mean() * gap
        mce = torch.maximum(mce, gap)

        bin_rows.append({
            "bin": bin_index,
            "count": count,
            "mean_confidence": float(bin_confidence.item()),
            "accuracy": float(bin_accuracy.item()),
            "gap": float(gap.item()),
        })

    return {
        "nll": float(nll),
        "brier": float(brier),
        "ece": float(ece.item()),
        "mce": float(mce.item()),
        "accuracy": float(correct.mean().item()),
        "bins": bin_rows,
    }
~~~

Hàm dùng equal-width bins trên confidence của lớp top-1. Các bins rỗng được bỏ qua; ECE được weighted theo tỷ lệ mẫu. Đây là một định nghĩa ECE phổ biến, không phải định nghĩa duy nhất. Khi so sánh nghiên cứu, hãy giữ nguyên binning policy.

### 10.2. So sánh trước và sau temperature scaling

~~~python
def compare_before_after(
    test_logits,
    test_labels,
    temperature,
    n_bins=15,
):
    before = multiclass_calibration_metrics(
        test_logits,
        test_labels,
        n_bins=n_bins,
    )

    after = multiclass_calibration_metrics(
        test_logits / float(temperature),
        test_labels,
        n_bins=n_bins,
    )

    return {
        "temperature": float(temperature),
        "before": before,
        "after": after,
    }


# Fit T only on validation:
# calibration = fit_temperature(validation_logits, validation_labels)
#
# Evaluate once on held-out test:
# report = compare_before_after(
#     test_logits,
#     test_labels,
#     calibration["temperature"],
# )
~~~

Không dùng test metrics sau hiệu chỉnh để điều chỉnh lại T. Nếu thấy test calibration kém, hãy báo kết quả và xem xét một protocol mới với dữ liệu calibration mới; không lặp đi lặp lại việc tune trên cùng test.

### 10.3. Vẽ reliability diagram

~~~python
import matplotlib.pyplot as plt


def plot_reliability_diagram(metrics, title="Reliability diagram"):
    bins = metrics["bins"]
    confidences = [row["mean_confidence"] for row in bins]
    accuracies = [row["accuracy"] for row in bins]
    counts = [row["count"] for row in bins]

    plt.figure(figsize=(6, 6))
    plt.plot([0, 1], [0, 1], linestyle="--", label="Perfect calibration")
    plt.plot(confidences, accuracies, marker="o", label="Model")
    plt.xlabel("Mean confidence")
    plt.ylabel("Empirical accuracy")
    plt.title(title)
    plt.xlim(0, 1)
    plt.ylim(0, 1)
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.show()

    return counts
~~~

Nên vẽ trước và sau trên cùng axes với cùng binning policy. Có thể hiển thị số mẫu trong từng bin dưới biểu đồ hoặc dùng marker size theo count. Với test nhỏ, nên bổ sung bootstrap confidence intervals theo đơn vị dữ liệu độc lập.

## 11. Kiểm tra tính hợp lệ của kết quả

### 11.1. Temperature tối ưu lớn hơn 1

Nếu T>1, mô hình thường quá tự tin trên validation và cần làm mềm xác suất. Đây là tình huống phổ biến với một số mạng neural được huấn luyện bằng cross-entropy, nhưng không phải quy luật bắt buộc.

### 11.2. Temperature tối ưu nhỏ hơn 1

Nếu T<1, xác suất cần sắc hơn để NLL validation thấp hơn. Có thể mô hình đang underconfident, hoặc validation distribution khác với training. Cần kiểm tra dữ liệu và protocol trước khi diễn giải.

### 11.3. Temperature gần 1

Nếu T gần 1:
- mô hình có thể đã calibrated tương đối tốt theo NLL;
- validation có thể quá nhỏ hoặc ít thông tin;
- calibration error theo một số lớp có thể triệt tiêu trong metric tổng;
- NLL có thể không nhạy với sai lệch mà downstream threshold quan tâm.

Xem reliability diagram và classwise metrics, không kết luận chỉ từ T.

### 11.4. NLL giảm nhưng ECE tăng

Điều này có thể xảy ra vì:
- ECE phụ thuộc bins;
- NLL tối ưu toàn phân phối, ECE chỉ đo confidence của top-1;
- một vài bins có sample counts nhỏ;
- temperature cải thiện dự đoán xác suất đúng nhưng làm thay đổi group calibration.

Không chọn metric có kết quả đẹp nhất rồi bỏ qua các metric khác. Hãy báo đầy đủ và giải thích trade-off.

### 11.5. Accuracy không đổi nhưng NLL cải thiện

Đây là kết quả thường gặp và phù hợp với bản chất temperature scaling: top-1 predictions giữ nguyên nhưng xác suất có thể hợp lý hơn. Đây là cải thiện calibration, không phải cải thiện khả năng phân loại top-1.

### 11.6. NLL validation sau fit luôn không tăng?

Về mặt tối ưu lý tưởng, nếu T=1 nằm trong miền tìm kiếm và tối ưu toàn cục đúng, nghiệm tốt nhất không tệ hơn T=1 trên cùng validation NLL. Nhưng optimizer thực tế có thể không hội tụ hoặc gặp vấn đề số học. Cần log:
- T ban đầu/cuối;
- NLL trước/sau;
- số iteration;
- finite checks;
- cảnh báo hội tụ.

Trên test, NLL sau calibration có thể tăng do generalization gap hoặc distribution shift. Không ép kết quả test phải tốt hơn.

## 12. Calibration theo lớp và nhóm

### 12.1. Global temperature có giới hạn

Một scalar T tối ưu cho toàn bộ validation có thể cải thiện calibration tổng thể nhưng bỏ sót:
- một class quá tự tin;
- class khác underconfident;
- subgroup theo domain;
- nhóm thiết bị;
- điều kiện ánh sáng;
- ngôn ngữ hoặc speaker;
- rare classes.

Báo classwise ECE, per-class reliability và metric theo subgroup khi dữ liệu đủ.

### 12.2. Per-class temperature

Có thể học \(T_k\) riêng cho mỗi lớp hoặc một vector scale. Cách này linh hoạt hơn nhưng tăng số tham số và nguy cơ overfit, nhất là khi class hiếm có ít validation examples.

Per-class scaling không còn là scalar temperature scaling chuẩn. Nếu dùng, hãy mô tả rõ phương pháp và so với scalar baseline.

### 12.3. Class imbalance

Nếu validation prevalence không giống production, global NLL và ECE có thể phản ánh phân phối validation. Cần:
- giữ prevalence đại diện nếu mục tiêu là deployment calibration;
- báo calibration theo class;
- dùng sample weights chỉ khi có cơ sở để tái trọng số về deployment distribution;
- tránh tạo balanced validation một cách tùy tiện rồi coi đó là production calibration.

Nếu dùng weighted NLL để fit T, ghi rõ weights và target population mà chúng đại diện.

### 12.4. Subgroup calibration

Có thể chia validation/test theo:
- camera/device;
- vùng địa lý;
- ngôn ngữ;
- độ sáng;
- độ dài input;
- nhóm người dùng;
- domain.

Không chia quá nhiều subgroup với số mẫu quá nhỏ. Báo count và uncertainty, hoặc gộp theo taxonomy có ý nghĩa được xác định trước.

## 13. Binary và multi-label temperature scaling

### 13.1. Binary với một logit

Với logit z và nhãn y thuộc {0,1}:

\[
p^{(T)}=\sigma(z/T).
\]

Tối ưu binary cross-entropy trên validation:

\[
T^*=\arg\min_{T>0}
-\frac{1}{N}\sum_i
\left[
y_i\log p_i^{(T)}
+(1-y_i)\log(1-p_i^{(T)})
\right].
\]

Ngưỡng 0,5 vẫn giữ nguyên dấu của z khi T dương. Tuy nhiên, các threshold vận hành khác 0,5 sẽ có tập mẫu được chọn khác vì xác suất đã đổi.

### 13.2. Multi-label

Với K labels độc lập, áp dụng sigmoid cho từng logit:

\[
p_{ik}^{(T)}=\sigma(z_{ik}/T).
\]

Có thể fit T bằng BCE trên tất cả các label đã biết. Nếu một số label bị missing, phải mask các vị trí đó trong loss; không thay missing label bằng 0.

### 13.3. Per-label temperature

Nếu mỗi nhãn có độ calibration rất khác nhau, có thể học \(T_k\). Nhưng số validation positives/negatives mỗi class phải đủ. Cần regularize hoặc shrink về một T chung khi dữ liệu ít.

## 14. Distribution shift và giới hạn khi triển khai

### 14.1. Calibration là phụ thuộc phân phối

Temperature được fit trên validation distribution. Khi triển khai, calibration có thể suy giảm nếu:
- camera thay đổi;
- sensor drift;
- người dùng khác;
- ngôn ngữ khác;
- class prevalence thay đổi;
- input quality giảm;
- mô hình được fine-tune hoặc thay preprocessing.

Do đó, calibration không phải thuộc tính bất biến của checkpoint trong mọi môi trường.

### 14.2. Covariate shift và label shift

- **Covariate shift:** phân phối input thay đổi.
- **Label shift:** phân phối class prior thay đổi.
- **Concept drift:** quan hệ giữa input và label thay đổi.

Một scalar T không tự giải quyết các loại shift này. Cần theo dõi calibration và performance trên dữ liệu production được gán nhãn theo quy trình hợp lệ.

### 14.3. OOD inputs

Temperature scaling không phải OOD detector. Một input ngoài phân phối có thể vẫn nhận confidence cao sau scaling. Nếu yêu cầu phát hiện OOD, cần đánh giá riêng:
- OOD detection metrics;
- coverage của unknown/abstain;
- false acceptance;
- robustness theo domain;
- kết hợp uncertainty methods phù hợp.

### 14.4. Recalibration theo thời gian

Nếu distribution thay đổi, có thể lên lịch đánh giá calibration định kỳ:
1. lấy sample production theo protocol;
2. gán nhãn audit;
3. tính NLL/ECE/Brier và subgroup metrics;
4. kiểm tra drift;
5. nếu đủ dữ liệu, fit temperature trên calibration window mới;
6. đánh giá trên window độc lập;
7. version hóa model và calibration artifact.

Không fit lại temperature trên dữ liệu test benchmark rồi tiếp tục báo cùng test như một đánh giá độc lập.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Fit T trên test labels | Test leakage, kết quả lạc quan | Fit trên validation/calibration set |
| Fine-tune model cùng lúc với T | Không còn là post-hoc scalar scaling thuần túy | Đóng băng model weights |
| Fit trên probabilities đã softmax | Mất thông tin logits và công thức sai | Dùng raw logits |
| Cho phép T âm | Đảo thứ tự logits | Parameterize T=exp(tau) |
| Dùng một T cho checkpoint khác | Calibration artifact không còn tương ứng | Gắn T với checkpoint/version |
| Chỉ báo ECE | Bỏ qua proper scoring và calibration chi tiết | Báo NLL, Brier, ECE và diagram |
| Không ghi số bins | ECE không tái lập | Ghi binning và bin count |
| Validation quá nhỏ | T không ổn định, overfit | Tăng calibration data hoặc cross-validation |
| Validation không đại diện production | Calibration lệch khi triển khai | Xây validation theo target population |
| Dùng balanced validation không giải thích | Calibration tổng thể không phản ánh prevalence | Báo classwise và weighting policy |
| Gộp multi-label vào softmax | Mô hình hóa sai quan hệ nhãn | Dùng sigmoid/BCE |
| Xem accuracy phải tăng sau scaling | Hiểu sai mục tiêu phương pháp | Kiểm tra calibration metrics |
| ECE tăng nhẹ bị coi là thất bại tuyệt đối | Bỏ qua binning uncertainty và NLL | Xem nhiều metric và confidence intervals |
| Xem T>1 là quy luật | Diễn giải sai validation | Báo T thực nghiệm và kiểm tra dữ liệu |
| Dùng calibration như OOD detection | Chấp nhận input ngoài phân phối | Đánh giá OOD riêng |
| Không recalibrate sau fine-tuning | Temperature cũ có thể không phù hợp | Fit lại trên calibration split mới |
| Dùng test nhiều lần để chọn phương pháp | Test trở thành validation | Giữ test cho báo cáo cuối |

## 16. Quy trình thực nghiệm đề xuất

1. **Khóa checkpoint:** chọn model bằng train/validation protocol và lưu version.
2. **Xác định task:** multiclass, binary, multi-label, segmentation hay detection score.
3. **Tạo calibration split:** tách riêng hoặc dùng validation theo protocol được công bố.
4. **Thu thập raw logits:** không softmax trước khi lưu.
5. **Kiểm tra dữ liệu:** class mapping, missing labels, duplicate và finite logits.
6. **Đo baseline:** NLL, Brier, ECE, accuracy và reliability diagram.
7. **Fit T:** tối thiểu hóa NLL trên validation/calibration set, chỉ cập nhật log-temperature.
8. **Lưu artifact:** T, checkpoint ID, class order, preprocessing và calibration data version.
9. **Đóng băng T:** không điều chỉnh sau khi xem test.
10. **Đánh giá test:** so sánh before/after bằng cùng test examples.
11. **Phân tích nhóm:** classwise, subgroup, rare class và confidence range.
12. **Kiểm tra shift:** đánh giá trên domain/period mới nếu có.
13. **Báo cáo:** metric, binning, uncertainty, limitations và inference procedure.

### 16.1. Mẫu báo cáo calibration

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Model/checkpoint | ... |
| Task type | Multiclass/binary/multi-label/... |
| Calibration method | Scalar temperature scaling |
| Calibration split | ... |
| Calibration sample count | ... |
| Class distribution | ... |
| Raw logits source | ... |
| Optimization objective | Validation NLL |
| Optimizer/iterations | ... |
| Learned temperature | ... |
| Validation NLL before/after | ... |
| Test NLL before/after | ... |
| Test Brier before/after | ... |
| Test ECE before/after | ... |
| ECE binning | Equal-width/equal-mass, number of bins |
| Accuracy before/after | ... |
| Classwise/subgroup metrics | ... |
| Model/calibration version | ... |
| Known limitations | ... |

## 17. Bài tập và tự đối chiếu

### 17.1. Đề bài

1. Phân biệt accuracy và calibration.
2. Một nhóm có confidence trung bình 0,9 nhưng accuracy 0,65. Mô hình overconfident hay underconfident?
3. Viết công thức softmax temperature scaling.
4. Vì sao T phải dương?
5. Với logits [4,2,0], khi chia cho T=2 thì phân phối thay đổi theo hướng nào?
6. Temperature scaling có làm thay đổi argmax class không? Chứng minh ngắn gọn.
7. Vì sao fit T bằng NLL trên validation thay vì test?
8. Vì sao cần dùng raw logits thay vì probabilities đã softmax?
9. ECE được tính như thế nào và phụ thuộc vào điều gì?
10. Một mô hình có NLL giảm nhưng ECE tăng. Có thể kết luận gì?
11. Vì sao accuracy thường không đổi sau scalar temperature scaling đa lớp?
12. Nêu hai lý do validation có thể không đại diện cho production.
13. Với multi-label classification, nên dùng softmax hay sigmoid sau temperature scaling?
14. Một mô hình được fine-tune lại sau khi fit T. Có nên giữ T cũ không?
15. Temperature scaling có phát hiện OOD không?
16. Vì sao cần báo calibration theo class/subgroup?
17. Nếu T tối ưu gần 1, có thể kết luận mô hình đã calibrated hoàn toàn không?
18. Hãy đề xuất một protocol trước/sau calibration không rò rỉ test.

### 17.2. Tự đối chiếu

1. Accuracy đo tỷ lệ nhãn dự đoán đúng; calibration đo xác suất dự đoán có khớp tần suất đúng thực nghiệm hay không.
2. Overconfident vì confidence cao hơn accuracy quan sát đáng kể.
3. \(p_k^{(T)}=\exp(z_k/T)/\sum_j\exp(z_j/T)\), với T>0.
4. T dương bảo toàn thứ tự logits; T âm có thể đảo thứ tự và không còn là phép làm mềm/sắc phân phối theo định nghĩa chuẩn.
5. Logits trở thành [2,1,0], chênh lệch nhỏ hơn nên softmax thường bớt tập trung, confidence giảm.
6. Không. Vì chia mọi logit cho cùng T>0 nên phần tử lớn nhất vẫn lớn nhất: \(\arg\max z_k/T=\arg\max z_k\).
7. Test phải độc lập để ước lượng generalization của calibration. Fit trên test khiến test labels tham gia model selection.
8. Softmax đã chuẩn hóa và làm mất scale logits; temperature scaling được định nghĩa trên logits trước softmax.
9. ECE là tổng trọng số theo số mẫu của độ lệch tuyệt đối giữa accuracy và confidence trong từng bin. Nó phụ thuộc số bins, ranh giới và sample counts.
10. Chưa đủ để kết luận. NLL đánh giá toàn phân phối, ECE phụ thuộc binning và top-confidence grouping. Cần xem reliability diagram, Brier, classwise metrics và uncertainty.
11. Scalar T dương không đổi argmax của từng mẫu; do đó dự đoán top-1 giữ nguyên.
12. Validation có thể khác prevalence/domain/thiết bị/ngôn ngữ của production; hoặc quá nhỏ và thiếu nhóm hiếm.
13. Dùng sigmoid cho từng label độc lập, cùng BCE và masking nhãn chưa biết; softmax giả định các class loại trừ nhau.
14. Không nên mặc định giữ. Fine-tuning làm logits thay đổi; cần fit lại T trên calibration split phù hợp với checkpoint mới.
15. Không. Temperature scaling điều chỉnh xác suất trên phân phối calibration, không phải OOD detector.
16. Global metric có thể che lớp hoặc subgroup over/underconfident. Báo classwise/subgroup giúp phát hiện chênh lệch có ý nghĩa.
17. Không. T gần 1 chỉ cho biết scalar tối ưu theo validation NLL gần identity; calibration theo lớp hoặc subgroup vẫn có thể kém.
18. Train model trên train; chọn checkpoint bằng validation; fit T trên calibration split riêng hoặc validation đã được quy định; đóng băng model và T; báo before/after trên test độc lập một lần; không dùng test để điều chỉnh lại.

## 18. Checklist temperature scaling

- [ ] Đã xác định task type và score cần hiệu chỉnh.
- [ ] Đã cố định checkpoint trước khi fit temperature.
- [ ] Đã tách calibration/validation khỏi final test.
- [ ] Đã kiểm tra split theo group/time khi dữ liệu phụ thuộc.
- [ ] Đã thu thập raw logits trước softmax.
- [ ] Đã kiểm tra finite logits, label range và class order.
- [ ] Đã dùng tham số hóa T dương.
- [ ] Đã tối ưu validation NLL và chỉ cập nhật temperature.
- [ ] Đã lưu T cùng checkpoint/model version.
- [ ] Đã giữ test labels ngoài quá trình fit và chọn T.
- [ ] Đã báo NLL, Brier, ECE và reliability diagram.
- [ ] Đã công bố số bins và binning strategy.
- [ ] Đã báo accuracy/discrimination riêng với calibration.
- [ ] Đã kiểm tra classwise và subgroup calibration khi đủ dữ liệu.
- [ ] Đã xử lý đúng sigmoid/BCE cho binary và multi-label.
- [ ] Đã đánh giá uncertainty và sample counts của validation.
- [ ] Đã kiểm tra distribution shift và giới hạn OOD.
- [ ] Đã recalibrate khi checkpoint hoặc preprocessing thay đổi.
- [ ] Đã lưu calibration data version, optimizer và inference procedure.

**Kết luận:** Temperature scaling điều chỉnh độ sắc của phân phối xác suất bằng cách chia raw logits cho một nhiệt độ dương. Nhiệt độ được fit bằng cách tối thiểu hóa NLL trên validation/calibration set trong khi giữ nguyên mô hình; test độc lập chỉ dùng để đánh giá trước và sau hiệu chỉnh. Reliability diagram, ECE, Brier score và NLL cung cấp các góc nhìn bổ sung, còn accuracy thường không đổi vì argmax được bảo toàn. Một scalar temperature là baseline hậu nghiệm gọn nhẹ, nhưng không giải quyết miscalibration riêng từng lớp, subgroup shift hay OOD. Kết quả chỉ đáng tin khi split, class mapping, preprocessing, binning và model version được kiểm soát và lưu lại.
