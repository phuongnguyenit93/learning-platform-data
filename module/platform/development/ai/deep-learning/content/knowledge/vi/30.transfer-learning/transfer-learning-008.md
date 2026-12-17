# Domain adaptation và khác biệt giữa thay đổi đặc trưng với thay đổi nhãn

Một mô hình có thể đạt kết quả tốt trên dữ liệu huấn luyện nhưng suy giảm rõ rệt khi được triển khai ở bệnh viện, nhà máy, thiết bị, vùng địa lý hoặc nhóm người dùng khác. Nguyên nhân thường không chỉ là dữ liệu mới “khác một chút”: phân phối đầu vào, tỷ lệ lớp hoặc mối quan hệ giữa đặc trưng và nhãn có thể đã thay đổi.

**Domain adaptation** nghiên cứu cách điều chỉnh mô hình đã học từ một miền nguồn (source domain) để hoạt động tốt trên miền đích (target domain). Một quyết định quan trọng là xác định điều gì đã thay đổi. Nếu phân phối đặc trưng thay đổi nhưng quy tắc gán nhãn giữ nguyên, ta thường nói đến *covariate shift*. Nếu tỷ lệ các lớp thay đổi nhưng phân phối đặc trưng trong từng lớp giữ nguyên, đó là *label shift*. Nếu quan hệ giữa đặc trưng và nhãn thay đổi, đó là *concept shift* hoặc *conditional shift*.

Ba trường hợp này cần giả định và phương pháp xử lý khác nhau. Căn chỉnh hai miền cho giống nhau về feature distribution không tự động sửa được label shift; ngược lại, reweight theo class prior không giải quyết được khi quy tắc nhãn đã đổi. Một hệ thống thích nghi đáng tin cậy cần chẩn đoán đúng, chọn thuật toán phù hợp, kiểm tra negative transfer và đánh giá trên dữ liệu đích độc lập.

Bài học thuộc chương **Học chuyển giao** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Trước khi căn chỉnh miền, hãy xác định phân phối nào thay đổi và giả định nào còn hợp lý. Marginal feature alignment là một công cụ, không phải bằng chứng rằng mô hình đã học đúng ranh giới phân lớp ở miền đích.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa source domain, target domain và domain adaptation.
2. Phân biệt domain adaptation, transfer learning và domain generalization.
3. Diễn giải joint distribution \(P(X,Y)\), feature marginal \(P(X)\), class prior \(P(Y)\) và conditional \(P(Y\mid X)\).
4. Phân biệt covariate shift, label shift, concept shift và class-conditional shift.
5. Giải thích vì sao feature shift và label shift không phải cùng một hiện tượng.
6. Nhận diện giới hạn của việc chẩn đoán shift khi chỉ có target features không nhãn.
7. Ước lượng importance weights cho covariate shift và label shift.
8. Dùng MMD, CORAL và domain-adversarial training để học biểu diễn.
9. Hiểu domain classifier, gradient reversal và conditional alignment.
10. Áp dụng fine-tuning, pseudo-labeling, entropy minimization và consistency training.
11. Nhận diện class imbalance, support mismatch và negative transfer.
12. Đánh giá adaptation bằng target metrics, calibration, per-class performance và robustness.
13. Xây dựng ví dụ PyTorch cho CORAL và DANN.
14. Thiết kế thí nghiệm domain adaptation tránh leakage và chọn checkpoint đúng protocol.

## 2. Source domain và target domain

Một domain có thể được mô tả bởi phân phối dữ liệu và cơ chế tạo nhãn. Ta ký hiệu:

\[
\mathcal D_s=(P_s(X),P_s(Y\mid X)),\qquad
\mathcal D_t=(P_t(X),P_t(Y\mid X)).
\]

- **Source domain:** miền có dữ liệu huấn luyện, thường có nhãn.
- **Target domain:** miền mà mô hình cần hoạt động; nhãn có thể ít, đến muộn hoặc không có trong giai đoạn adaptation.
- **Source dataset:** các cặp \((x_s,y_s)\) lấy từ source distribution.
- **Target adaptation data:** dữ liệu target được phép sử dụng theo protocol, có thể không nhãn hoặc có một phần nhãn.
- **Target test set:** dữ liệu đích giữ độc lập để đánh giá cuối.

Ví dụ:

- Ảnh sản phẩm chụp bằng camera A là source; camera B với ánh sáng khác là target.
- Dữ liệu âm thanh thu trong phòng yên tĩnh là source; microphone ngoài nhà máy là target.
- Hồ sơ cảm biến của một dây chuyền là source; dây chuyền mới là target.
- Văn bản từ một nền tảng là source; văn bản từ nền tảng khác có cách viết và chủ đề khác là target.

Domain không nhất thiết là một địa điểm. Nó có thể đại diện cho thiết bị, thời gian, nhóm dân số, quy trình thu thập, ngôn ngữ, môi trường hoặc phiên bản phần mềm.

## 3. Những phân phối cần phân biệt

Với đầu vào X và nhãn Y, có bốn đối tượng thường được nhắc tới:

| Đại lượng | Ý nghĩa | Câu hỏi |
|---|---|---|
| \(P(X)\) | Marginal feature distribution | Đầu vào nhìn chung có thay đổi không? |
| \(P(Y)\) | Class prior/label distribution | Tỷ lệ lớp có thay đổi không? |
| \(P(X\mid Y)\) | Class-conditional feature distribution | Đặc trưng của từng lớp có thay đổi không? |
| \(P(Y\mid X)\) | Labeling rule/conditional | Cùng một đặc trưng có còn dẫn tới cùng xác suất nhãn không? |

Joint distribution thỏa:

\[
P(X,Y)=P(Y\mid X)P(X)=P(X\mid Y)P(Y).
\]

Các loại shift là những giả định khác nhau về thành phần nào được giữ nguyên và thành phần nào thay đổi. Trong thực tế, nhiều thành phần có thể cùng thay đổi; tên gọi shift thường mô tả một giả định xấp xỉ hữu ích, không nhất thiết là phân loại tuyệt đối.

## 4. Covariate shift: thay đổi phân phối đặc trưng

### 4.1. Định nghĩa

Covariate shift giả định:

\[
P_s(X)\ne P_t(X),
\qquad
P_s(Y\mid X)=P_t(Y\mid X).
\]

Phân phối đầu vào thay đổi, nhưng quy tắc gán nhãn theo X giữ nguyên. Một ví dụ là ảnh target sáng hơn hoặc có background khác, trong khi đặc trưng quyết định nhãn vẫn có ý nghĩa như trước.

### 4.2. Hệ quả

Mô hình được huấn luyện bằng source empirical risk:

\[
R_s(f)=\mathbb E_{P_s(X,Y)}[\ell(f(X),Y)].
\]

Nhưng mục tiêu triển khai là target risk:

\[
R_t(f)=\mathbb E_{P_t(X,Y)}[\ell(f(X),Y)].
\]

Ngay cả khi \(P(Y\mid X)\) giữ nguyên, tối ưu trung bình trên source có thể không tối ưu trên target vì vùng X xuất hiện với tần suất khác nhau.

### 4.3. Importance weighting

Nếu target density có support nằm trong source support và hai miền có conditional giống nhau:

\[
R_t(f)
=
\mathbb E_{P_s(X,Y)}
\left[
\frac{p_t(X)}{p_s(X)}\ell(f(X),Y)
\right].
\]

Đặt:

\[
w(x)=\frac{p_t(x)}{p_s(x)}.
\]

Huấn luyện source samples với trọng số w(x) giúp nhấn mạnh các vùng đặc trưng xuất hiện nhiều hơn ở target. Cách này không tạo thêm thông tin ở vùng target chưa từng được source bao phủ.

### 4.4. Support overlap

Nếu \(p_s(x)=0\) tại vùng target có xác suất dương, density ratio không xác định và importance weighting không thể khôi phục rủi ro tại vùng đó chỉ từ source samples. Đây là support mismatch. Cần thêm nhãn target, thu thập source/target data phù hợp hoặc thay đổi phạm vi triển khai.

### 4.5. Ví dụ

Một classifier phân loại sản phẩm theo hình dạng. Camera target có ánh sáng ấm hơn nên histogram màu thay đổi, nhưng hình dạng và quan hệ hình dạng-nhãn không đổi. Đây có thể gần với covariate shift nếu thay đổi màu không làm đổi nhãn có điều kiện theo toàn bộ X.

## 5. Label shift: thay đổi tỷ lệ lớp

### 5.1. Định nghĩa

Label shift (prior probability shift) giả định:

\[
P_s(Y)\ne P_t(Y),
\qquad
P_s(X\mid Y)=P_t(X\mid Y).
\]

Tỷ lệ lớp thay đổi, còn phân phối đặc trưng trong mỗi lớp giữ nguyên. Ví dụ, ở source chỉ 5% giao dịch là gian lận, còn trong một đợt target bất thường tỷ lệ tăng lên 20%; đặc trưng có điều kiện theo từng lớp được giả định ổn định.

### 5.2. Điều chỉnh posterior

Theo Bayes:

\[
P_t(Y=y\mid X=x)
\propto
P_s(Y=y\mid X=x)
\frac{P_t(Y=y)}{P_s(Y=y)}.
\]

Hệ số:

\[
w_y=\frac{P_t(Y=y)}{P_s(Y=y)}
\]

là class-prior ratio. Nếu source classifier cho posterior tương đối tốt và label-shift assumption đúng, có thể hiệu chỉnh dự đoán bằng class prior target.

### 5.3. Ví dụ

Một mô hình nhận dạng lỗi máy được huấn luyện trong giai đoạn vận hành ổn định. Sau bảo trì, tỷ lệ lỗi giảm mạnh nhưng đặc trưng âm thanh trong từng trạng thái normal/fault được giả định không đổi. Đây có thể là label shift. Nếu microphone mới làm phổ âm thanh của từng class thay đổi, label shift đơn thuần không còn đủ.

### 5.4. Điều kiện quan trọng

Label shift không nói rằng \(P(X)\) giữ nguyên. Vì:

\[
P(X)=\sum_yP(X\mid Y=y)P(Y=y),
\]

thay class prior thường làm marginal feature distribution thay đổi theo. Do đó, thấy \(P_s(X)\ne P_t(X)\) không đủ để kết luận covariate shift; sự khác biệt có thể chỉ do class proportions đổi.

## 6. Concept shift và class-conditional shift

### 6.1. Concept/conditional shift

Concept shift thường chỉ:

\[
P_s(Y\mid X)\ne P_t(Y\mid X).
\]

Mối quan hệ giữa feature và label đã thay đổi. Ví dụ, tiêu chuẩn kiểm định sản phẩm đổi; một mức đo trước đây được coi là đạt nay bị xếp thành lỗi. Hoặc hành vi người dùng và ý nghĩa từ ngữ thay đổi theo thời gian.

Trong trường hợp này, importance weighting theo \(P_t(X)/P_s(X)\) không đủ vì conditional labeling rule đã đổi.

### 6.2. Class-conditional shift

Một cách dùng thuật ngữ khác là:

\[
P_s(X\mid Y)\ne P_t(X\mid Y).
\]

Đặc trưng trong cùng class thay đổi, ví dụ camera mới làm mọi ảnh sản phẩm có texture khác. Đây là một dạng distribution shift quan trọng trong domain adaptation. Nếu class prior giữ nguyên thì marginal feature shift có thể đến chủ yếu từ thay đổi class-conditional.

### 6.3. Label noise và annotation policy shift

Nhãn có thể thay đổi do người gán nhãn, hướng dẫn, thiết bị đo hoặc định nghĩa class. Nếu cùng x nhưng label được gán khác, đây là conditional/annotation shift. Trước khi huấn luyện adaptation, cần xác minh ontology và label policy có nhất quán giữa miền hay không.

### 6.4. Không thể sửa concept shift chỉ bằng alignment

Nếu target labeling rule đã đổi, ép source và target features trùng nhau có thể khiến mô hình giữ lại ranh giới phân lớp cũ. Cần target labels, weak supervision, domain-specific head, cập nhật ontology hoặc xác định lại nhiệm vụ.

## 7. So sánh các loại shift

| Loại shift | Thành phần giả định giữ nguyên | Thành phần thay đổi | Phương pháp thường cân nhắc |
|---|---|---|---|
| Covariate shift | \(P(Y\mid X)\) | \(P(X)\) | Importance weighting, representation adaptation |
| Label shift | \(P(X\mid Y)\) | \(P(Y)\) | Prior estimation, posterior correction |
| Concept shift | Không giả định conditional ổn định | \(P(Y\mid X)\) | Target labels, online/continual learning, relabeling |
| Class-conditional shift | Có thể giữ \(P(Y)\) | \(P(X\mid Y)\) | Conditional alignment, fine-tuning, feature adaptation |
| Joint/mixed shift | Không có một thành phần duy nhất cố định | Nhiều phân phối | Chẩn đoán kết hợp, target supervision |

Tên gọi có thể khác nhau giữa các tài liệu. Khi báo cáo, hãy viết rõ phân phối nào được giả định invariant thay vì chỉ dùng nhãn “feature shift”.

## 8. Vì sao feature shift không đồng nghĩa label shift?

Feature shift là cách nói rộng về việc phân phối đầu vào hoặc biểu diễn thay đổi:

\[
P_s(X)\ne P_t(X)
\quad\text{hoặc}\quad
P_s(\phi(X))\ne P_t(\phi(X)).
\]

Label shift là giả định cụ thể về thay đổi class prior và tính ổn định của class-conditional features:

\[
P_s(Y)\ne P_t(Y),\quad P_s(X\mid Y)=P_t(X\mid Y).
\]

Do đó:

- Label shift thường kéo theo thay đổi marginal \(P(X)\);
- Feature shift có thể xảy ra khi label prior không đổi;
- Feature shift cũng có thể xảy ra do label shift;
- Feature marginal alignment không cho biết conditional label rule có còn đúng hay không.

### 8.1. Ví dụ số đơn giản

Giả sử hai class có phân phối feature Gaussian:

\[
P(X\mid Y=0)=\mathcal N(-1,1),\qquad
P(X\mid Y=1)=\mathcal N(1,1).
\]

Source có \(P_s(Y=1)=0.2\), target có \(P_t(Y=1)=0.7\). Hai class-conditional distributions không đổi nhưng marginal feature mixture thay đổi mạnh. Đây là label shift, đồng thời quan sát marginal X cũng thấy feature distribution shift.

### 8.2. Ví dụ thay đổi camera

Giả sử tỷ lệ class giữ nguyên nhưng camera target thay đổi màu sắc và texture của mỗi class:

\[
P_s(X\mid Y)\ne P_t(X\mid Y),\qquad
P_s(Y)=P_t(Y).
\]

Đây là class-conditional feature shift, không phải label shift.

### 8.3. Ví dụ đổi chính sách nhãn

Giả sử feature distribution không thay đổi nhiều nhưng tiêu chí gán nhãn được cập nhật. Khi đó \(P(Y\mid X)\) thay đổi. Căn chỉnh feature marginals không giải quyết được việc định nghĩa nhãn đã đổi.

## 9. Domain adaptation, transfer learning và domain generalization

### 9.1. Transfer learning

Transfer learning là khái niệm rộng: tận dụng kiến thức từ một nhiệm vụ/miền đã học để giải quyết nhiệm vụ mới. Fine-tuning pretrained model là ví dụ phổ biến. Không phải mọi transfer learning đều là domain adaptation.

### 9.2. Domain adaptation

Domain adaptation tập trung vào source-target domain shift cho cùng hoặc gần cùng nhiệm vụ. Target data có thể có nhãn đầy đủ, một phần nhãn hoặc không nhãn.

### 9.3. Domain generalization

Domain generalization huấn luyện trên một hoặc nhiều source domains và mong mô hình hoạt động trên domain chưa quan sát, không dùng target adaptation data trong huấn luyện. Đây là bài toán khác với unsupervised domain adaptation.

### 9.4. Các setting phổ biến

- **Supervised DA:** có một lượng nhãn target.
- **Semi-supervised DA:** target có cả dữ liệu nhãn và không nhãn.
- **Unsupervised DA (UDA):** target adaptation data không nhãn, source có nhãn.
- **Source-free DA:** chỉ còn source model/checkpoint, không còn source training data.
- **Test-time adaptation:** cập nhật một phần model khi target samples đến lúc inference, thường không có nhãn.

Protocol phải ghi rõ target labels có được dùng ở giai đoạn nào. Dùng nhãn target để chọn checkpoint rồi gọi là UDA sẽ làm sai mô tả thực nghiệm.

## 10. Chẩn đoán domain shift

### 10.1. So sánh feature distributions

Có thể so sánh histogram, moments, embeddings, PCA projections hoặc density estimates giữa source và target. Những kiểm tra này phát hiện khác biệt marginal nhưng không tự xác định loại shift.

### 10.2. Domain classifier

Huấn luyện classifier dự đoán sample đến từ source hay target. Nếu classifier phân biệt tốt, hai miền khác nhau trong feature space mà classifier thấy. Nếu accuracy gần 50%, có thể hai miền gần nhau trong representation đó, nhưng cũng có thể domain classifier yếu.

Domain classifier không cho biết shift có ảnh hưởng tới nhãn hay không.

### 10.3. Label prior diagnostics

Nếu có nhãn target cho một calibration subset đáng tin cậy, so sánh class proportions trực tiếp. Nếu target hoàn toàn không nhãn, có thể ước lượng class prior dưới label-shift assumptions, nhưng phải kiểm tra độ nhạy và độ bất định.

### 10.4. Conditional diagnostics

Để kiểm tra \(P(Y\mid X)\) hoặc \(P(X\mid Y)\), cần nhãn target đại diện hoặc giả định bổ sung. Chỉ có target X không nhãn thường không đủ để phân biệt label shift, covariate shift và concept shift một cách chắc chắn.

### 10.5. Calibration và error slices

So sánh confidence, reliability diagrams, class-wise recall, confusion matrices và lỗi theo nhóm thiết bị/thời gian/địa điểm khi có nhãn target. Accuracy tổng có thể che việc một class hiếm bị suy giảm nghiêm trọng.

## 11. Covariate shift: ước lượng density ratio

### 11.1. Importance weighting từ domain classifier

Một cách ước lượng \(p_t(x)/p_s(x)\) là gộp source và target samples, huấn luyện domain classifier:

\[
d(x)=P(\text{target}\mid x).
\]

Nếu source/target được lấy với prior cân bằng trong bộ dữ liệu domain classifier:

\[
\frac{p_t(x)}{p_s(x)}
=
\frac{d(x)}{1-d(x)}.
\]

Nếu số lượng sample source và target khác nhau, cần điều chỉnh theo domain sampling priors:

\[
\frac{p_t(x)}{p_s(x)}
=
\frac{d(x)}{1-d(x)}
\frac{\pi_s}{\pi_t},
\]

với \(\pi_s,\pi_t\) là tỷ lệ source/target trong tập huấn luyện domain classifier.

### 11.2. Trọng số trong empirical risk

\[
\hat R_t(f)=
\frac{\sum_i w(x_i)\ell(f(x_i),y_i)}
{\sum_iw(x_i)}.
\]

Self-normalized weighting thường ổn định hơn về scale, nhưng không loại bỏ variance lớn của weights.

### 11.3. Weight clipping

Nếu weights rất lớn, một số samples có thể chi phối gradient. Có thể clip:

\[
\tilde w(x)=\min(w(x),w_{\max})
\]

hoặc chuẩn hóa weights. Clipping giảm variance nhưng tạo bias; cần báo ngưỡng và ablation.

### 11.4. Effective sample size

Một chẩn đoán hữu ích:

\[
ESS=\frac{(\sum_iw_i)^2}{\sum_iw_i^2}.
\]

ESS nhỏ so với số source samples cho thấy trọng số tập trung vào rất ít mẫu, khiến target risk estimate không ổn định. Cần kiểm tra overlap và cân nhắc thu thập thêm dữ liệu.

### 11.5. Giới hạn

Importance weighting dựa trên covariate-shift assumption và support overlap. Nếu target có vùng mới hoặc label rule đổi, weighting có thể không giúp và thậm chí khuếch đại sai lệch.

## 12. PyTorch — weighted classification loss

~~~python
import torch
import torch.nn.functional as F

def weighted_source_loss(
    logits,
    labels,
    sample_weights,
    max_weight=20.0,
):
    per_sample = F.cross_entropy(
        logits,
        labels,
        reduction="none",
    )

    weights = sample_weights.detach().clamp(
        min=0.0,
        max=max_weight,
    )
    weights = weights / weights.mean().clamp_min(1e-8)

    return (weights * per_sample).mean()
~~~

sample_weights phải được ước lượng từ một density-ratio model không dùng target test labels. Hàm này chỉ minh họa cách đưa weights vào loss; chất lượng adaptation còn phụ thuộc giả định shift, support overlap và calibration của density-ratio estimator.

## 13. Label shift: ước lượng class prior target

### 13.1. Prior ratio

Nếu \(P(X\mid Y)\) ổn định, class prior target có thể được ước lượng từ target unlabeled samples bằng cách dùng source classifier posterior và điều chỉnh prior.

Với class y:

\[
w_y=\frac{\pi_t(y)}{\pi_s(y)}.
\]

Sau đó hiệu chỉnh posterior:

\[
\hat p_t(y\mid x)
=
\frac{w_y\hat p_s(y\mid x)}
{\sum_jw_j\hat p_s(j\mid x)}.
\]

### 13.2. EM estimate trực giác

Bắt đầu với \(\pi_t^{(0)}=\pi_s\). Với mỗi target sample, tính posterior đã reweight theo prior hiện tại; sau đó lấy trung bình các posterior để cập nhật class prior. Lặp đến khi thay đổi nhỏ.

~~~python
import torch

@torch.no_grad()
def estimate_target_priors_em(
    source_posterior_on_target,
    source_priors,
    iterations=100,
    eps=1e-8,
):
    """
    source_posterior_on_target: (N_target, C), source-model probabilities.
    source_priors: (C,), class priors estimated from labeled source train.
    """
    probs = source_posterior_on_target.clamp_min(eps)
    pi_s = source_priors.clamp_min(eps)
    pi_s = pi_s / pi_s.sum()
    pi_t = pi_s / pi_s.sum()

    for _ in range(iterations):
        ratios = pi_t / pi_s
        adjusted = probs * ratios.unsqueeze(0)
        adjusted = adjusted / adjusted.sum(dim=1, keepdim=True).clamp_min(eps)

        new_pi_t = adjusted.mean(dim=0)
        new_pi_t = new_pi_t / new_pi_t.sum().clamp_min(eps)

        if torch.max(torch.abs(new_pi_t - pi_t)) < 1e-7:
            pi_t = new_pi_t
            break
        pi_t = new_pi_t

    return pi_t
~~~

Sau khi ước lượng prior, hiệu chỉnh posterior cho một batch target:

~~~python
def adjust_posteriors_for_label_shift(
    source_probabilities,
    source_priors,
    target_priors,
    eps=1e-8,
):
    source_priors = source_priors.clamp_min(eps)
    target_priors = target_priors.clamp_min(eps)
    ratios = target_priors / source_priors
    adjusted = source_probabilities * ratios.unsqueeze(0)
    return adjusted / adjusted.sum(dim=1, keepdim=True).clamp_min(eps)
~~~

Các prior cần cùng thứ tự class và được chuẩn hóa tổng bằng 1. Hàm này chỉ áp dụng prior correction; nó không sửa được sai lệch class-conditional hoặc concept shift.

Estimator giả định source posterior đủ tốt, class priors source khác 0 và label-shift assumption hợp lý. Nếu classifier rất miscalibrated, target classes khó phân biệt hoặc class-conditional features thay đổi, prior estimate có thể sai. Nên dùng validation/calibration và báo uncertainty thay vì xem estimate là ground truth.

### 13.3. Confusion-matrix estimator

Một phương pháp khác dùng confusion matrix của source classifier trên source validation có nhãn để liên hệ predicted class proportions với true target class proportions. Ma trận gần singular hoặc classifier yếu làm bài toán không ổn định; cần regularization và kiểm tra condition number.

## 14. Representation alignment

Mục tiêu của representation alignment là học encoder \(\phi(X)\) sao cho source và target representations gần nhau theo một tiêu chí. Điều này hữu ích khi feature distribution thay đổi, nhưng cần cẩn thận: alignment quá mức có thể trộn các class khác nhau.

### 14.1. Marginal alignment

Ta có thể giảm khoảng cách:

\[
D(P_s(\phi(X)),P_t(\phi(X))).
\]

MMD, CORAL và domain-adversarial learning là các ví dụ. Chúng thường dùng target unlabeled data.

### 14.2. Conditional alignment

Nếu class-conditional distributions thay đổi, căn chỉnh có điều kiện:

\[
D(P_s(\phi(X)\mid Y),P_t(\phi(X)\mid Y)).
\]

Nhưng target labels thường không có trong UDA. Có thể dùng pseudo-labels hoặc soft predictions, song lỗi pseudo-label có thể tạo vòng phản hồi.

### 14.3. Class separation phải được bảo toàn

Một representation tốt cần vừa domain-invariant trong phần nuisance variation, vừa giữ thông tin phân biệt class. Nếu chỉ tối ưu domain classifier không phân biệt được source/target, encoder có thể làm mất cả tín hiệu nhãn.

### 14.4. Invariant representation không phải luôn tồn tại

Nếu feature quyết định nhãn ở source khác feature quyết định nhãn ở target, một representation vừa bất biến vừa đủ thông tin cho cả hai miền có thể không tồn tại dưới kiến trúc/giả định hiện tại. Khi đó cần target supervision hoặc domain-specific heads.

## 15. MMD: Maximum Mean Discrepancy

MMD đo khác biệt giữa hai distributions qua kernel mean embeddings:

\[
MMD^2(P,Q)=
\mathbb E_{x,x'\sim P}k(x,x')
+\mathbb E_{y,y'\sim Q}k(y,y')
-2\mathbb E_{x\sim P,y\sim Q}k(x,y).
\]

Với RBF kernel:

\[
k(a,b)=\exp\left(-\frac{\|a-b\|_2^2}{2\sigma^2}\right).
\]

MMD có thể thêm vào supervised source loss để kéo source/target feature distributions gần nhau. Kernel bandwidth và feature scaling ảnh hưởng lớn tới kết quả.

~~~python
import torch

def rbf_kernel(x, y, bandwidth=1.0):
    distances = torch.cdist(x, y).pow(2)
    return torch.exp(-distances / (2.0 * bandwidth ** 2))


def mmd_rbf(source_features, target_features, bandwidth=1.0):
    k_ss = rbf_kernel(source_features, source_features, bandwidth)
    k_tt = rbf_kernel(target_features, target_features, bandwidth)
    k_st = rbf_kernel(source_features, target_features, bandwidth)

    return k_ss.mean() + k_tt.mean() - 2.0 * k_st.mean()
~~~

Hàm trên dùng biased mini-batch estimate đơn giản; các phần tử đường chéo cũng được tính. Với batch nhỏ, estimate có thể nhiễu. Có thể dùng multi-kernel MMD hoặc unbiased estimator, đồng thời tune bandwidth trên validation.

## 16. CORAL: căn chỉnh covariance

CORAL (Correlation Alignment) giảm khác biệt covariance giữa source và target feature representations. Với feature matrices \(F_s,F_t\), center từng batch rồi tính covariance:

\[
C_s=\frac{(F_s-\bar F_s)^\top(F_s-\bar F_s)}{n_s-1},
\qquad
C_t=\frac{(F_t-\bar F_t)^\top(F_t-\bar F_t)}{n_t-1}.
\]

Loss phổ biến:

\[
\mathcal L_{\mathrm{CORAL}}
=
\frac{1}{4d^2}\|C_s-C_t\|_F^2.
\]

CORAL căn chỉnh second-order statistics; nó không bảo đảm phân phối đầy đủ hoặc class-conditional distributions giống nhau.

~~~python
def coral_loss(source_features, target_features):
    source = source_features - source_features.mean(dim=0, keepdim=True)
    target = target_features - target_features.mean(dim=0, keepdim=True)

    ns, dim = source.shape
    nt = target.size(0)

    cov_s = source.T @ source / max(ns - 1, 1)
    cov_t = target.T @ target / max(nt - 1, 1)

    return (cov_s - cov_t).pow(2).sum() / (4.0 * dim * dim)
~~~

Thường tối ưu:

\[
\mathcal L=
\mathcal L_{\mathrm{CE}}^{source}
+\lambda_{\mathrm{CORAL}}\mathcal L_{\mathrm{CORAL}}.
\]

Tăng lambda quá mạnh có thể làm mất class separation. Kiểm tra class-wise performance và target validation khi có nhãn hợp lệ.

## 17. DANN: Domain-Adversarial Neural Network

### 17.1. Ý tưởng

DANN gồm feature extractor \(G_f\), label classifier \(G_y\) và domain classifier \(G_d\). Label classifier học phân loại source labels. Domain classifier cố đoán feature đến từ source hay target. Feature extractor được tối ưu để làm domain classifier khó phân biệt, đồng thời vẫn giữ thông tin nhãn.

### 17.2. Gradient reversal layer

Gradient reversal layer (GRL) có forward identity:

\[
GRL(h)=h,
\]

nhưng backward nhân gradient với \(-\lambda\). Nhờ đó domain classifier học phân biệt domain, còn feature extractor học biểu diễn làm giảm khả năng phân biệt domain.

### 17.3. Objective

Một cách viết:

\[
\min_{G_f,G_y}\max_{G_d}
\mathcal L_y^{source}
-\lambda_d\mathcal L_d^{source,target}.
\]

Tương đương về trực giác: label head giảm classification loss; domain head giảm domain classification loss; feature extractor nhận gradient đối nghịch từ domain head.

### 17.4. Khi nào DANN hữu ích?

DANN có thể hữu ích khi khác biệt miền chủ yếu là nuisance features không liên quan nhãn. Nhưng nếu domain và class tương quan mạnh, ép domain invariance có thể xóa thông tin class. DANN cũng có thể thất bại nếu domain classifier quá yếu hoặc quá mạnh.

## 18. PyTorch — Gradient Reversal và DANN

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class GradientReversal(torch.autograd.Function):
    @staticmethod
    def forward(ctx, features, coefficient):
        ctx.coefficient = coefficient
        return features.view_as(features)

    @staticmethod
    def backward(ctx, grad_output):
        return -ctx.coefficient * grad_output, None


def reverse_gradient(features, coefficient):
    return GradientReversal.apply(features, coefficient)


class DANN(nn.Module):
    def __init__(self, input_dim, feature_dim, num_classes):
        super().__init__()
        self.feature = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.ReLU(),
            nn.Linear(256, feature_dim),
            nn.ReLU(),
        )
        self.class_head = nn.Linear(feature_dim, num_classes)
        self.domain_head = nn.Sequential(
            nn.Linear(feature_dim, 128),
            nn.ReLU(),
            nn.Linear(128, 2),
        )

    def forward(self, x, grl_coefficient=1.0):
        features = self.feature(x)
        class_logits = self.class_head(features)
        reversed_features = reverse_gradient(
            features, grl_coefficient
        )
        domain_logits = self.domain_head(reversed_features)
        return class_logits, domain_logits
~~~

Một training step với source labels và target unlabeled batch:

~~~python
def dann_train_step(
    model,
    source_x,
    source_y,
    target_x,
    optimizer,
    grl_coefficient=1.0,
    domain_weight=1.0,
):
    model.train()
    source_n = source_x.size(0)
    target_n = target_x.size(0)

    all_x = torch.cat([source_x, target_x], dim=0)
    domain_labels = torch.cat([
        torch.zeros(source_n, dtype=torch.long, device=all_x.device),
        torch.ones(target_n, dtype=torch.long, device=all_x.device),
    ])

    class_logits, domain_logits = model(
        all_x, grl_coefficient=grl_coefficient
    )
    source_class_logits = class_logits[:source_n]

    class_loss = F.cross_entropy(source_class_logits, source_y)
    domain_loss = F.cross_entropy(domain_logits, domain_labels)

    loss = class_loss + domain_weight * domain_loss

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

    return {
        "loss": loss.detach(),
        "class_loss": class_loss.detach(),
        "domain_loss": domain_loss.detach(),
    }
~~~

GRL coefficient điều chỉnh cường độ gradient đối nghịch lên feature extractor. Domain head vẫn nhận gradient giảm domain loss bình thường. Trong thực nghiệm, thường schedule GRL từ nhỏ lên lớn thay vì đặt mạnh ngay từ đầu. Nếu batch source/target lệch kích thước, domain loss có thể bị chi phối bởi miền có nhiều samples; cân bằng batch hoặc dùng trọng số phù hợp.

## 19. Conditional domain alignment

Marginal alignment có thể ghép nhầm class: source class A có thể bị căn chỉnh với target class B nếu hai miền có vùng feature overlap. Conditional alignment cố sử dụng dự đoán class hoặc joint representation của feature và class.

Một cách khái quát:

\[
D(P_s(\phi(X),Y),P_t(\phi(X),\hat Y_t)).
\]

Với target unlabeled, \(\hat Y_t\) thường là pseudo-label hoặc soft probability. Nếu pseudo-label sai, alignment có thể khuếch đại lỗi. Cần threshold, uncertainty, class-balanced sampling và kiểm tra per-class coverage.

Một số phương pháp dùng multilinear conditioning giữa feature và classifier predictions để domain discriminator xét cả feature lẫn class structure. Điều này giảm một phần rủi ro marginal alignment mù, nhưng phụ thuộc chất lượng target predictions.

## 20. Self-training và pseudo-labeling

### 20.1. Quy trình

1. Huấn luyện source model;
2. Dự đoán target unlabeled samples;
3. Chọn pseudo-label đủ tin cậy;
4. Huấn luyện lại bằng source labels và target pseudo-labels;
5. Cập nhật pseudo-labels theo checkpoint mới.

### 20.2. Confidence threshold

Chọn sample nếu:

\[
\max_y p_\theta(y\mid x_t)>\tau.
\]

Threshold cao giảm pseudo-label noise nhưng có thể bỏ sót class khó/hiếm. Threshold thấp tăng coverage nhưng đưa nhiều nhãn sai vào training.

### 20.3. Class imbalance

Nếu chỉ chọn confidence cao, model có thể ưu tiên class dễ và bỏ qua class hiếm. Theo dõi số pseudo-label theo class, precision proxy trên calibration subset và coverage. Có thể dùng class-wise thresholds hoặc distribution alignment, nhưng cần tránh ép prior sai.

### 20.4. Confirmation bias

Model tạo pseudo-label sai rồi học lại chính dự đoán đó, khiến confidence tăng mà accuracy không tăng. Có thể giảm bằng teacher-student EMA, strong/weak augmentation consistency, uncertainty filtering và một tập nhãn target nhỏ để audit.

### 20.5. Không nhầm confidence với correctness

Softmax confidence cao không bảo đảm xác suất đúng, đặc biệt dưới distribution shift. Calibrate trên dữ liệu phù hợp và xem confidence theo từng domain/class.

## 21. Entropy minimization và consistency training

### 21.1. Entropy minimization

Với target prediction \(p_\theta(y\mid x)\):

\[
H(p)=-\sum_y p(y\mid x)\log p(y\mid x).
\]

Minimize entropy khuyến khích dự đoán target sắc nét. Tuy nhiên, nếu model sai, entropy minimization có thể làm nó tự tin hơn vào nhãn sai. Không dùng riêng lẻ khi không có kiểm tra class balance/uncertainty.

### 21.2. Consistency regularization

Tạo hai augmentation của cùng target sample và khuyến khích predictions gần nhau:

\[
\mathcal L_{\mathrm{cons}}
=
D(p_\theta(y\mid a_1(x)),
p_\theta(y\mid a_2(x))).
\]

Augmentation phải bảo toàn nhãn. Với ảnh, crop/flip có thể phù hợp tùy class; với chuỗi thời gian, time warp hoặc jitter có thể làm đổi ý nghĩa sự kiện nên phải kiểm tra.

### 21.3. Teacher-student EMA

Teacher weights là EMA của student. Teacher tạo soft pseudo-label ổn định hơn qua các bước. Cần xác định teacher update, warm-up và confidence threshold trong protocol.

## 22. Fine-tuning và domain-specific adaptation

Không phải lúc nào cũng cần domain adversarial learning. Các chiến lược đơn giản thường là baseline cần có:

- **Linear probing:** đóng băng backbone, chỉ huấn luyện head;
- **Partial fine-tuning:** mở một số tầng cuối;
- **Full fine-tuning:** cập nhật toàn bộ model;
- **Domain-specific BatchNorm:** giữ normalization statistics riêng cho từng domain;
- **Adapter/LoRA:** thêm tham số nhỏ để thích nghi;
- **Feature normalization:** chuẩn hóa thống kê source/target khi giả định phù hợp.

So sánh các baseline này giúp xác định adaptation phức tạp có thật sự cần thiết hay không. Với target labels ít, regularization và early stopping đặc biệt quan trọng.

## 23. Negative transfer và khi nào nên dừng adaptation

**Negative transfer** xảy ra khi dùng source knowledge làm kết quả target tệ hơn baseline không chuyển giao hoặc target-only baseline.

Nguyên nhân có thể gồm:

- Source và target khác nhiệm vụ/ontology;
- Label shift nhưng áp covariate weighting;
- Concept shift nhưng ép invariant features;
- Support overlap kém;
- Pseudo-label noise tích lũy;
- Alignment ghép sai class;
- Target batch không đại diện;
- Hyperparameters chọn theo target test.

Cần luôn có baseline source-only và baseline fine-tune đơn giản. Nếu adaptation không cải thiện target validation, hoặc làm một số class/nhóm quan trọng suy giảm, không nên giữ nó chỉ vì domain discrepancy giảm.

## 24. Calibration, threshold và quyết định theo domain

### 24.1. Calibration

Một classifier calibrated có nghĩa là trong nhóm dự đoán confidence q, tỷ lệ đúng xấp xỉ q. Distribution shift có thể phá calibration dù accuracy chỉ giảm ít.

Đo reliability diagram, Expected Calibration Error (ECE), Brier score, negative log-likelihood và class-wise calibration. ECE phụ thuộc binning; báo số bins và protocol.

### 24.2. Threshold theo target prior

Trong bài toán binary classification, thay class prior có thể làm threshold tối ưu thay đổi. Nếu false positive/false negative costs khác nhau, threshold cần dựa trên posterior đã hiệu chỉnh và chi phí quyết định.

### 24.3. Domain-specific thresholds

Nếu domain có chi phí hoặc base rates khác nhau, threshold riêng có thể hợp lý nhưng phải kiểm tra fairness, consistency và policy. Không chọn threshold theo target test labels.

### 24.4. Abstention và human review

Khi target sample nằm ngoài support hoặc uncertainty cao, hệ thống có thể từ chối dự đoán, chuyển human review hoặc yêu cầu dữ liệu bổ sung. Đây là một chiến lược vận hành quan trọng khi adaptation chưa đáng tin cậy.

## 25. PyTorch — đo domain discrepancy và theo dõi shift

Một domain classifier đơn giản có thể cung cấp tín hiệu marginal shift trong feature space. Ví dụ này không dùng nhãn task:

~~~python
class DomainProbe(nn.Module):
    def __init__(self, feature_dim):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(feature_dim, 128),
            nn.ReLU(),
            nn.Linear(128, 2),
        )

    def forward(self, features):
        return self.net(features)


def train_domain_probe(source_features, target_features, probe, optimizer):
    source_n = source_features.size(0)
    target_n = target_features.size(0)

    features = torch.cat(
        [source_features.detach(), target_features.detach()],
        dim=0,
    )
    labels = torch.cat([
        torch.zeros(source_n, dtype=torch.long, device=features.device),
        torch.ones(target_n, dtype=torch.long, device=features.device),
    ])

    logits = probe(features)
    loss = F.cross_entropy(logits, labels)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

    accuracy = (logits.argmax(dim=1) == labels).float().mean()
    return loss.detach(), accuracy.detach()
~~~

Nếu probe đạt accuracy cao trên validation domain split, feature distributions có khác biệt mà probe khai thác được. Nếu accuracy gần 50%, chưa thể kết luận không có shift; probe có thể yếu hoặc feature representation không chứa tín hiệu domain.

## 26. Protocol đánh giá domain adaptation

### 26.1. Split đúng vai trò

- Source train: dùng nhãn để huấn luyện task model;
- Target adaptation train: dùng không nhãn hoặc nhãn theo setting đã công bố;
- Target validation: chỉ dùng nếu protocol cho phép; không dùng target test để chọn model;
- Target test: chỉ đánh giá cuối;
- Domain probe validation: tách độc lập khi dùng để đo domain separability.

Nếu dữ liệu theo người, thiết bị, phiên, nhà máy hoặc thời gian, split theo nhóm/nguồn để tránh cùng một entity lọt vào nhiều split.

### 26.2. Baselines cần báo

1. Source-only;
2. Target-only nếu có đủ nhãn và được phép;
3. Fine-tuning trên target labels nếu setting có giám sát;
4. Importance weighting hoặc prior correction theo giả định;
5. MMD/CORAL/DANN;
6. Self-training/pseudo-labeling;
7. Oracle upper bound nếu có nhãn target và chỉ dùng để phân tích, không phải kết quả triển khai.

### 26.3. Metrics

Báo ít nhất accuracy hoặc task-specific primary metric, macro-F1 và per-class recall, confusion matrix, calibration (ECE/Brier/NLL), target domain performance theo subgroup, source performance để phát hiện catastrophic forgetting, domain discrepancy như diagnostic phụ và negative transfer so với source-only.

Không dùng domain classifier accuracy làm metric chất lượng task.

### 26.4. Nhiều seed và uncertainty

Domain adaptation có thể nhạy với pseudo-label initialization, batch composition và target sample selection. Báo mean/std qua nhiều seeds nếu có thể; bootstrap confidence intervals hữu ích khi target test nhỏ.

### 26.5. Chọn checkpoint

Dùng target validation labels nếu setting cho phép. Trong UDA không có target validation labels, phải nêu rõ tiêu chí không giám sát được dùng (ví dụ validation source metric, stability, proxy risk hoặc fixed training schedule) và thảo luận giới hạn. Không âm thầm chọn checkpoint bằng target test performance.

## 27. Các lỗi thường gặp

1. **Gọi mọi marginal feature change là covariate shift:** chưa kiểm tra conditional stability.
2. **Nhầm label shift với feature shift:** label shift là thay class prior dưới class-conditional invariance.
3. **Dùng importance weighting khi concept đã đổi:** giả định \(P(Y\mid X)\) không còn đúng.
4. **Căn chỉnh marginal features quá mạnh:** có thể trộn class distributions.
5. **Dùng domain accuracy 50% làm bằng chứng adaptation thành công:** domain classifier có thể underfit.
6. **Dùng pseudo-label confidence làm ground truth:** model có thể tự tin nhưng sai.
7. **Bỏ qua class-wise metrics:** class hiếm có thể mất coverage.
8. **Không kiểm tra support overlap:** target có thể chứa vùng source chưa thấy.
9. **Không hiệu chỉnh weights:** một vài source samples chi phối loss.
10. **Ước lượng target priors từ classifier kém calibrated:** label-shift correction sai.
11. **Dùng target test để chọn threshold/checkpoint:** leakage.
12. **Không có source-only baseline:** không phát hiện negative transfer.
13. **Không kiểm tra ontology/label policy:** nhãn có thể không tương đương giữa miền.
14. **Dùng augmentation làm đổi nhãn:** consistency training củng cố nhãn sai.
15. **Bỏ qua source performance:** adaptation có thể gây catastrophic forgetting.
16. **Chỉ báo accuracy tổng:** không thấy lỗi theo nhóm hoặc class.
17. **Xem domain invariance là mục tiêu cuối:** task-relevant information phải được giữ.
18. **Không phân biệt UDA và semi-supervised DA:** mô tả setting sai làm kết quả khó tái lập.

## 28. Ví dụ tổng hợp: chọn phương pháp theo giả định

| Quan sát | Giả thuyết cần kiểm tra | Hướng thử đầu tiên |
|---|---|---|
| Camera đổi màu, class semantics ổn định | Covariate/class-conditional feature shift | Fine-tune, CORAL/MMD, augmentation |
| Tỷ lệ class thay đổi, class features ổn định | Label shift | Estimate target priors, posterior correction |
| Quy tắc gán nhãn mới | Concept shift | Target labels, relabeling, domain-specific head |
| Một số class target thiếu source support | Support mismatch | Thu thập target labels/data; không chỉ reweight |
| Chỉ target không nhãn và class predictions yếu | Shift type chưa xác định | Domain diagnostics, conservative adaptation |
| Pseudo-label chỉ có class phổ biến | Confirmation bias/class imbalance | Class-wise thresholds, teacher, audit labels |

Bảng này là điểm bắt đầu cho thí nghiệm, không phải quy tắc suy luận tự động. Một quan sát có thể có nhiều nguyên nhân đồng thời.

## 29. Bài tập thực hành

### Bài 1 — Phân loại shift

Cho mỗi tình huống, chọn covariate shift, label shift, concept shift hoặc class-conditional shift và nêu giả định:

1. Camera đổi ánh sáng nhưng định nghĩa nhãn và class prior không đổi.
2. Tỷ lệ giao dịch gian lận tăng, phân phối feature trong mỗi class được giả định ổn định.
3. Chính sách mới đổi ngưỡng phân loại sản phẩm đạt/không đạt.
4. Mỗi class có texture khác do cảm biến mới, nhưng class prior giữ nguyên.

### Bài 2 — Label shift và marginal features

Source có hai class với \(P_s(Y=1)=0.2\); target có \(P_t(Y=1)=0.6\). Giả sử \(P(X\mid Y)\) không đổi.

1. Loại shift là gì?
2. \(P(X)\) có nhất thiết giữ nguyên không?
3. Vì sao domain classifier có thể phân biệt source và target dù class-conditional features ổn định?

### Bài 3 — Importance weighting

Cho density ratio của ba source samples là \(w=[0.5,1,2]\), loss tương ứng là \(\ell=[2,1,3]\).

1. Tính weighted mean loss tự chuẩn hóa.
2. Nếu một sample có weight 1000, điều gì có thể xảy ra?
3. Nêu hai cách giảm variance và trade-off.

### Bài 4 — Domain classifier

Domain classifier trên validation source/target đạt accuracy 90%.

1. Điều này cho biết điều gì về feature distributions?
2. Điều gì chưa thể kết luận về task accuracy?
3. Nếu accuracy là 50%, nêu hai giải thích khác nhau.

### Bài 5 — DANN và gradient reversal

1. Viết vai trò của feature extractor, label head và domain head.
2. Vì sao GRL forward identity nhưng backward đổi dấu gradient?
3. Nếu domain loss giảm và domain accuracy tăng, feature extractor có đang thành công không? Giải thích theo góc nhìn toàn bộ game.

### Bài 6 — Label prior estimation

Source priors là [0.8,0.2], target priors được ước lượng là [0.5,0.5].

1. Tính prior ratio cho hai class.
2. Dùng ratio để điều chỉnh posterior source như thế nào?
3. Nêu hai giả định cần đúng.

### Bài 7 — Negative transfer

Một DANN giảm domain classifier accuracy từ 90% xuống 52%, nhưng target macro-F1 giảm so với source-only.

1. Vì sao đây không phải adaptation thành công?
2. Nêu ba nguyên nhân có thể.
3. Đề xuất hai thí nghiệm tiếp theo.

### Bài 8 — Thiết kế protocol

Thiết kế thí nghiệm so sánh source-only, CORAL, DANN và self-training cho ảnh từ hai camera. Nêu split, target label access, baselines, metrics, seeds, checkpoint selection và cách kiểm tra class-wise negative transfer.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**
1. Gần với covariate/class-conditional feature shift nếu conditional labeling rule giữ nguyên.
2. Label shift.
3. Concept/conditional shift vì tiêu chuẩn nhãn thay đổi.
4. Class-conditional feature shift, không phải label shift nếu prior giữ nguyên.

**Bài 2.** Label shift. \(P(X)\) thường thay đổi vì marginal là mixture của \(P(X\mid Y)\) theo class priors. Domain classifier có thể học khác biệt marginal do tỷ trọng các class thay đổi, dù từng class-conditional distribution ổn định.

**Bài 3.** Weighted mean:
\[
\frac{0.5(2)+1(1)+2(3)}{0.5+1+2}
=\frac{8}{3.5}\approx2.286.
\]
Weight 1000 có thể khiến một sample chi phối gradient và variance cao. Có thể clipping hoặc self-normalization; clipping giảm variance nhưng tạo bias, self-normalization đổi scale nhưng không khắc phục support mismatch.

**Bài 4.** Probe có khả năng phân biệt source/target trong representation mà nó nhận. Điều đó không cho biết task classifier target accuracy hay label rule. Accuracy 50% có thể là feature domains gần nhau hoặc probe underfit/feature input không có tín hiệu domain.

**Bài 5.** Feature extractor tạo representation; label head dự đoán task label; domain head dự đoán source/target. GRL truyền forward như identity nhưng đảo dấu gradient domain loss tới feature extractor để nó làm khó domain head. Domain head accuracy tăng nghĩa là domain head đang học tốt; feature extractor chưa thành công nếu game chưa hội tụ hoặc classification/target metrics suy giảm. Khi feature extractor thích nghi, domain accuracy có xu hướng giảm trong khi label performance được giữ.

**Bài 6.** Ratios là [0.5/0.8,0.5/0.2]=[0.625,2.5]. Nhân source posterior từng class với ratio rồi chuẩn hóa tổng bằng 1. Cần \(P(X\mid Y)\) ổn định, source classifier posterior đủ tốt/calibrated và class support có mặt ở source.

**Bài 7.** Domain discrepancy giảm không đồng nghĩa task information được bảo toàn; macro-F1 target giảm là negative transfer. Có thể marginal alignment trộn classes, concept/class-conditional shift tồn tại, DANN quá mạnh hoặc target batches lệch class. Thử giảm/schedule GRL, conditional alignment có pseudo-label audit, CORAL/fine-tuning baseline hoặc thêm target labels calibration.

**Bài 8.** Chia theo nguồn ảnh/phiên camera trước crop; source train có nhãn, target adaptation không nhãn cho UDA; target validation chỉ dùng nếu protocol cho phép, test target giữ kín. So sánh source-only, CORAL, DANN, self-training cùng backbone/budget và nhiều seeds. Báo accuracy, macro-F1, per-class recall, confusion matrix, ECE/Brier, source retention và domain discrepancy như diagnostic. Chọn checkpoint bằng validation rule được định trước; báo class-wise degradation để phát hiện negative transfer, không tune trên test. Kiểm tra crop/source duplicates giữa split.

</details>

## 30. Checklist triển khai domain adaptation

**Chẩn đoán shift**

- [ ] Định nghĩa source/target domain và label ontology.
- [ ] Ghi rõ giả định về \(P(X)\), \(P(Y)\), \(P(X\mid Y)\) và \(P(Y\mid X)\).
- [ ] Không suy ra shift type chỉ từ marginal feature discrepancy.
- [ ] Kiểm tra support overlap và class-wise coverage.
- [ ] Dùng nhãn target calibration nếu protocol cho phép.
- [ ] Phân biệt target adaptation data, validation và test.

**Chọn phương pháp**

- [ ] Covariate weighting chỉ dùng khi conditional stability hợp lý.
- [ ] Label-prior correction chỉ dùng khi class-conditional stability hợp lý.
- [ ] MMD/CORAL/DANN có kiểm tra class separation.
- [ ] Pseudo-label có threshold, class-wise audit và uncertainty checks.
- [ ] Có source-only/fine-tuning baseline.
- [ ] Kiểm tra negative transfer trước khi giữ adaptation.

**Đánh giá**

- [ ] Báo target primary metric, macro-F1 và per-class recall.
- [ ] Kiểm tra calibration, confusion matrix và subgroup performance.
- [ ] Theo dõi source retention/catastrophic forgetting.
- [ ] Domain classifier chỉ dùng như diagnostic.
- [ ] Báo weight distribution/ESS nếu importance weighting.
- [ ] Báo prior estimates và giả định nếu label shift correction.

**Tái lập và chống leakage**

- [ ] Split theo entity/time/device trước augmentation/crop.
- [ ] Không dùng target test labels để chọn model/threshold.
- [ ] Ghi target label access và adaptation protocol.
- [ ] Lưu seeds, checkpoint, weights, thresholds và config.
- [ ] Báo mean/std hoặc confidence intervals qua nhiều runs.
- [ ] Kiểm tra ontology và annotation policy giữa hai miền.

Domain adaptation không chỉ là làm cho hai tập feature giống nhau. Covariate shift thay đổi marginal input trong khi giữ conditional label rule; label shift thay class prior trong khi giữ class-conditional feature distributions; concept shift thay chính mối quan hệ giữa input và nhãn. Chẩn đoán đúng các giả định này quyết định nên dùng importance weighting, prior correction, representation alignment, self-training hay target supervision. Một adaptation thành công phải cải thiện target task performance và giữ được thông tin phân lớp, chứ không chỉ làm domain classifier khó phân biệt hai miền trong **AI_DEEP_LEARNING**.

