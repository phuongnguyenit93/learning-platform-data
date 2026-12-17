# Active learning và chọn mẫu cần gán nhãn

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Học ít dữ liệu  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cách chọn dữ liệu chưa gán nhãn để gửi chuyên gia hoặc oracle, qua đó đạt chất lượng downstream tốt với ngân sách nhãn hạn chế.

Trong nhiều dự án, dữ liệu đầu vào có thể thu thập rất nhanh nhưng nhãn lại đắt. Một ảnh y tế cần bác sĩ đọc, một đoạn âm thanh cần người phiên âm, một tài liệu cần chuyên gia phân loại, hay một chuỗi cảm biến cần người vận hành xác nhận sự kiện. Nếu gán nhãn ngẫu nhiên toàn bộ dữ liệu, nhiều mẫu có thể lặp lại thông tin đã biết hoặc không giúp mô hình cải thiện đáng kể.

**Active learning** cho phép mô hình chủ động đề xuất những mẫu đáng gán nhãn nhất. Thay vì chọn mẫu ngẫu nhiên, hệ thống dùng mô hình hiện tại để ước lượng mức độ không chắc chắn, bất đồng giữa nhiều mô hình, độ đa dạng hoặc giá trị thông tin của từng mẫu. Các mẫu được chọn gửi tới oracle (người gán nhãn, chuyên gia hoặc quy trình xác minh), sau đó được thêm vào tập huấn luyện để cập nhật mô hình.

Active learning là một vòng lặp: bắt đầu từ một tập nhãn nhỏ, huấn luyện mô hình, chấm điểm pool chưa nhãn, chọn batch, thu nhãn và huấn luyện lại. Một chiến lược tốt cần cân bằng giữa **uncertainty** (mẫu nào mô hình chưa biết chắc) và **diversity/representativeness** (mẫu nào bổ sung thông tin mới). Chỉ chọn các mẫu khó nhất có thể khiến hệ thống tập trung vào outlier, nhiễu hoặc nhiều mẫu gần trùng nhau.

Bài học trình bày các thiết lập pool-based và stream-based, những acquisition strategies phổ biến, cách kết hợp uncertainty với diversity, ví dụ PyTorch cho entropy/margin/MC dropout và k-center greedy, cùng protocol đánh giá label efficiency và chi phí gán nhãn.

Sau bài này, người học có thể:

1. Giải thích active learning và vòng lặp chọn mẫu cần gán nhãn.
2. Phân biệt pool-based, stream-based và membership-query settings.
3. Tính uncertainty bằng least confidence, margin và entropy.
4. Giải thích query-by-committee, expected model change và Bayesian active learning.
5. Chọn batch đa dạng bằng embedding distance và k-center greedy.
6. Kết hợp uncertainty, diversity, representativeness và annotation cost.
7. Triển khai acquisition functions cơ bản bằng PyTorch.
8. Thiết kế thí nghiệm so sánh với random sampling dưới cùng ngân sách.
9. Đánh giá label efficiency, annotation cost, robustness và rủi ro leakage.

## 1. Active learning là gì?

### 1.1. Bài toán học với nhãn đắt

Giả sử ta có:

- Tập đã gán nhãn \(L=\{(x_i,y_i)\}\).
- Pool chưa gán nhãn \(U=\{x_j\}\).
- Một oracle có thể cung cấp nhãn \(y\) cho mẫu được yêu cầu.
- Mô hình hiện tại \(f_\theta\), được huấn luyện trên \(L\).

Mục tiêu là chọn một batch \(Q\subseteq U\) sao cho sau khi nhận nhãn của Q và cập nhật mô hình, chất lượng dự đoán tăng nhiều nhất trong giới hạn ngân sách.

\[
Q^*=\arg\max_{Q\subseteq U,\ |Q|\leq B}
\operatorname{Value}(Q\mid L),
\]

trong đó \(B\) là batch budget. Value có thể được đo trực tiếp bằng mức tăng validation score, nhưng cách tính chính xác thường rất tốn kém vì cần thử nhiều tập nhãn giả định. Các acquisition functions là những heuristic hoặc ước lượng giúp chọn mẫu hiệu quả hơn.

### 1.2. Vòng lặp active learning

~~~mermaid
flowchart TD
    A["Tập nhãn ban đầu L"] --> B["Huấn luyện mô hình"]
    B --> C["Chấm điểm pool chưa nhãn U"]
    C --> D["Acquisition: chọn batch Q"]
    D --> E["Oracle gán nhãn Q"]
    E --> F["Thêm Q vào L, loại Q khỏi U"]
    F --> G{"Đạt ngân sách hoặc tiêu chí dừng?"}
    G -- "Chưa" --> B
    G -- "Rồi" --> H["Đánh giá trên test cố định"]
~~~

Ở mỗi vòng:

1. Huấn luyện hoặc cập nhật mô hình từ tập nhãn hiện có.
2. Chạy inference trên pool chưa nhãn.
3. Tính acquisition score cho từng ứng viên.
4. Chọn batch theo chiến lược đã định.
5. Gửi batch cho oracle và kiểm tra chất lượng nhãn.
6. Thêm mẫu đã gán nhãn vào tập train; không truy vấn lại mẫu đó.
7. Đánh giá trên validation và quyết định có tiếp tục hay dừng.

### 1.3. Oracle là gì?

Oracle là nguồn cung cấp nhãn được xem là ground truth cho protocol. Trong ứng dụng thật, oracle có thể là:

- Chuyên gia y tế hoặc kỹ thuật.
- Người phiên âm hoặc biên tập viên.
- Nhân viên kiểm duyệt.
- Hệ thống cảm biến đáng tin cậy.
- Quy trình gán nhãn nhiều người và adjudication khi có bất đồng.

Oracle không nhất thiết hoàn hảo. Nếu nhãn có noise, bất đồng hoặc chi phí khác nhau theo mẫu, acquisition strategy cần tính đến các yếu tố đó.

### 1.4. Active learning khác semi-supervised learning

Active learning chọn mẫu nào sẽ được gán nhãn tiếp theo. Semi-supervised learning tận dụng dữ liệu chưa nhãn trong quá trình học, chẳng hạn pseudo-labeling hoặc consistency regularization. Hai cách có thể kết hợp: active learning chọn một phần pool để gán nhãn, còn semi-supervised learning dùng phần pool còn lại chưa nhãn.

## 2. Các thiết lập active learning

### 2.1. Pool-based active learning

Toàn bộ hoặc một tập ứng viên lớn đã có sẵn nhưng chưa được gán nhãn. Mô hình chấm điểm các mẫu trong pool và chọn top candidates. Đây là setting phổ biến nhất trong các ví dụ của bài.

Ưu điểm:

- Có thể so sánh toàn bộ ứng viên trước khi truy vấn.
- Dễ kết hợp uncertainty và diversity.
- Có thể chọn batch theo ngân sách cố định.

Hạn chế:

- Cần chạy inference trên pool.
- Pool có thể lớn đến mức không thể giữ toàn bộ embedding trong RAM/GPU.
- Phân phối pool có thể không đại diện cho dữ liệu tương lai.

### 2.2. Stream-based active learning

Dữ liệu đến lần lượt theo thời gian. Với mỗi mẫu mới, hệ thống quyết định ngay có yêu cầu nhãn hay không:

\[
\operatorname{query}(x_t)\in\{0,1\}.
\]

Quyết định có thể dựa trên uncertainty, novelty, drift hoặc ngân sách còn lại. Stream-based phù hợp khi dữ liệu xuất hiện liên tục và không thể chờ gom thành pool lớn.

### 2.3. Membership-query synthesis

Trong thiết lập này, thuật toán có thể yêu cầu oracle gán nhãn một input do thuật toán tạo ra, không nhất thiết là một mẫu đã quan sát. Cách này hữu ích trong một số bài toán lý thuyết hoặc miền có thể sinh input hợp lệ, nhưng khó áp dụng khi input phải là ảnh, âm thanh hoặc bản ghi thực tế có ý nghĩa.

### 2.4. So sánh

| Thiết lập | Ứng viên | Quyết định | Tình huống |
|---|---|---|---|
| Pool-based | Pool chưa nhãn có sẵn | Chọn batch | Gán nhãn một kho ảnh/tài liệu |
| Stream-based | Mẫu đến tuần tự | Query hoặc bỏ qua | Giám sát sensor/luồng sự kiện |
| Membership-query synthesis | Input có thể được tạo | Yêu cầu nhãn cho input tổng hợp | Miền có thể mô phỏng input |

## 3. Uncertainty sampling

Uncertainty sampling chọn các mẫu mà mô hình hiện tại dự đoán chưa chắc chắn. Với classifier \(C\) lớp, mô hình trả phân phối:

\[
p_\theta(y=c\mid x),\quad c=1,\ldots,C.
\]

Một mẫu có xác suất phân bố đều giữa nhiều lớp thường được xem là khó quyết định hơn mẫu có một lớp chiếm ưu thế.

### 3.1. Least confidence

Gọi xác suất lớp lớn nhất là:

\[
p_{\max}(x)=\max_c p_\theta(y=c\mid x).
\]

Uncertainty score:

\[
u_{\mathrm{LC}}(x)=1-p_{\max}(x).
\]

Score càng lớn, mô hình càng ít tự tin. Ưu điểm là dễ tính; hạn chế là chỉ xét lớp có xác suất lớn nhất và phụ thuộc calibration.

### 3.2. Margin sampling

Sắp hai xác suất lớn nhất:

\[
p_{(1)}(x)\geq p_{(2)}(x).
\]

Margin:

\[
m(x)=p_{(1)}(x)-p_{(2)}(x).
\]

Có thể dùng uncertainty score:

\[
u_{\mathrm{margin}}(x)=1-m(x).
\]

Margin nhỏ nghĩa là hai lớp đứng đầu khó phân biệt. Cách này tập trung vào vùng decision boundary giữa các lớp có xác suất cao nhất.

### 3.3. Entropy sampling

Entropy của phân phối dự đoán:

\[
H(Y\mid x)=
-\sum_{c=1}^{C}
p_\theta(c\mid x)\log p_\theta(c\mid x).
\]

Entropy cao biểu thị bất định lớn trên toàn bộ phân phối lớp. So với least confidence, entropy xét cả xác suất của các lớp ngoài top 2.

### 3.4. Ví dụ tính entropy

Giả sử classifier có ba lớp:

\[
p_A=[0.90,0.05,0.05],
\qquad
p_B=[0.40,0.35,0.25].
\]

Mẫu A có max probability 0,90 và entropy thấp. Mẫu B có phân phối trải rộng hơn, max probability 0,40 và entropy cao hơn. Uncertainty sampling sẽ ưu tiên B.

### 3.5. Hạn chế của uncertainty

Uncertainty cao không luôn đồng nghĩa mẫu hữu ích:

- Mẫu có thể nằm ngoài phân phối (out-of-distribution).
- Input có thể bị hỏng hoặc không thể gán nhãn.
- Mẫu có thể chứa nhiễu hoặc ambiguity vốn không thể giải quyết.
- Nhiều mẫu uncertainty cao có thể gần như trùng nhau.
- Mô hình chưa calibration có thể tự tin sai hoặc bất định quá mức.

Do đó, uncertainty thường cần kết hợp với kiểm tra dữ liệu, diversity hoặc representativeness.

## 4. PyTorch: tính uncertainty từ logits

### 4.1. Hàm tính các score

~~~python
import torch
import torch.nn.functional as F

def uncertainty_scores(logits):
    probabilities = F.softmax(logits, dim=1)

    least_confidence = 1.0 - probabilities.max(dim=1).values

    top2 = probabilities.topk(k=2, dim=1).values
    margin_uncertainty = 1.0 - (top2[:, 0] - top2[:, 1])

    entropy = -(
        probabilities
        * probabilities.clamp_min(1e-12).log()
    ).sum(dim=1)

    return {
        "least_confidence": least_confidence,
        "margin": margin_uncertainty,
        "entropy": entropy,
    }
~~~

Hàm giả định bài toán single-label classification có ít nhất hai lớp. Với binary classification dùng một logit, cần chuyển thành hai xác suất hoặc định nghĩa uncertainty phù hợp.

### 4.2. Chọn top-k ứng viên

~~~python
def select_topk(pool_ids, scores, budget):
    if len(pool_ids) != scores.numel():
        raise ValueError("pool_ids and scores must have same length")
    budget = min(int(budget), len(pool_ids))
    selected_positions = torch.topk(
        scores, k=budget, largest=True
    ).indices
    return [pool_ids[i] for i in selected_positions.cpu().tolist()]
~~~

Ở đây score lớn hơn nghĩa là ưu tiên truy vấn cao hơn. pool_ids phải là định danh ổn định của mẫu, không chỉ là vị trí tạm thời trong một DataLoader có thể thay đổi thứ tự.

### 4.3. Chấm điểm cả pool theo batch

~~~python
@torch.no_grad()
def score_pool_entropy(model, loader, device):
    model.eval()
    all_ids = []
    all_scores = []

    for sample_ids, inputs in loader:
        inputs = inputs.to(device)
        logits = model(inputs)
        probabilities = F.softmax(logits, dim=1)
        entropy = -(
            probabilities
            * probabilities.clamp_min(1e-12).log()
        ).sum(dim=1)

        if torch.is_tensor(sample_ids):
            all_ids.extend(sample_ids.cpu().tolist())
        else:
            all_ids.extend(sample_ids)
        all_scores.append(entropy.cpu())

    if not all_scores:
        return [], torch.empty(0)

    return all_ids, torch.cat(all_scores)
~~~

Trong ứng dụng thật, DataLoader chỉ đọc các mẫu thuộc pool chưa được gán nhãn. Sau khi oracle trả nhãn, các sample IDs được chọn phải được loại khỏi pool hoặc đánh dấu đã truy vấn để tránh chọn lại.

## 5. Query-by-committee

### 5.1. Ý tưởng

Query-by-committee (QBC) dùng nhiều mô hình hoặc nhiều thành viên committee dự đoán cùng một mẫu. Nếu các thành viên bất đồng mạnh, mẫu đó có thể nằm ở vùng mà dữ liệu hiện tại chưa xác định rõ decision boundary.

Gọi committee gồm \(M\) mô hình:

\[
\{p_{\theta_1}(y\mid x),\ldots,
p_{\theta_M}(y\mid x)\}.
\]

### 5.2. Vote entropy

Nếu \(v_c\) là tỷ lệ thành viên bỏ phiếu cho lớp \(c\), vote entropy:

\[
H_{\mathrm{vote}}(x)=
-\sum_c v_c\log v_c.
\]

Vote entropy cao nghĩa là committee chia phiếu giữa nhiều lớp.

### 5.3. Disagreement và Jensen-Shannon divergence

Một lựa chọn là đo độ phân tán giữa các phân phối dự đoán:

\[
\operatorname{JS}(P_1,\ldots,P_M)
=H\left(\frac1M\sum_{m=1}^{M}P_m\right)
-\frac1M\sum_{m=1}^{M}H(P_m).
\]

JS divergence cao cho thấy các thành viên không đồng thuận. Khác với entropy của một model, JS tập trung vào bất đồng giữa mô hình thay vì chỉ uncertainty nội tại của từng model.

### 5.4. Tạo committee

Committee có thể được tạo từ:

- Các mô hình với random initialization khác nhau.
- Các bootstrap samples khác nhau.
- Các kiến trúc khác nhau.
- Snapshot của cùng một quá trình huấn luyện.
- Ensemble có checkpoint được huấn luyện độc lập.

Các thành viên cần có label mapping và output semantics tương thích. Nếu mọi thành viên mắc cùng một lỗi hệ thống, disagreement thấp không bảo đảm dự đoán đúng.

### 5.5. Chi phí và giới hạn

QBC cần nhiều lần inference và có thể cần nhiều model weights trong bộ nhớ. Đổi lại, disagreement có thể cung cấp tín hiệu uncertainty tốt hơn một mô hình đơn. Cần tính chi phí committee khi so sánh với chiến lược khác.

## 6. Bayesian active learning và BALD

### 6.1. Aleatoric và epistemic uncertainty

- **Aleatoric uncertainty:** bất định vốn có trong dữ liệu, ví dụ ảnh mờ hoặc hai lớp có ranh giới khó phân biệt.
- **Epistemic uncertainty:** bất định do mô hình chưa đủ kiến thức hoặc dữ liệu để xác định tham số.

Active learning thường muốn ưu tiên epistemic uncertainty vì nhãn mới có thể giúp giảm thiếu hiểu biết của mô hình. Nhãn không thể loại bỏ hoàn toàn aleatoric uncertainty.

### 6.2. BALD

Bayesian Active Learning by Disagreement (BALD) chọn mẫu tối đa hóa mutual information giữa nhãn dự đoán và tham số mô hình:

\[
\operatorname{BALD}(x)=
H\left[
\mathbb E_{\theta}
p_\theta(y\mid x)
\right]
-
\mathbb E_{\theta}
H[p_\theta(y\mid x)].
\]

Số hạng đầu là entropy của phân phối dự đoán trung bình; số hạng sau là entropy trung bình của từng posterior sample. BALD cao khi các mô hình hậu nghiệm bất đồng, thay vì tất cả cùng bất định giống nhau.

### 6.3. Monte Carlo dropout

Một xấp xỉ thực dụng là bật dropout trong inference và chạy nhiều lần:

\[
p^{(s)}(y\mid x),\quad s=1,\ldots,S.
\]

Sau đó tính:

\[
\widehat{\operatorname{BALD}}(x)=
H\left(\frac1S\sum_s p^{(s)}\right)
-\frac1S\sum_s H(p^{(s)}).
\]

Đây là xấp xỉ Bayesian, không phải posterior chính xác cho mọi kiến trúc.

### 6.4. PyTorch: MC dropout và BALD

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

@torch.no_grad()
def bald_scores(model, inputs, passes=20):
    dropout_modules = [
        module for module in model.modules()
        if isinstance(
            module,
            (
                nn.Dropout,
                nn.Dropout2d,
                nn.Dropout3d,
                nn.AlphaDropout,
                nn.FeatureAlphaDropout,
            ),
        )
    ]
    module_states = [
        (module, module.training) for module in model.modules()
    ]
    model.eval()

    for module in dropout_modules:
        module.train()

    probability_samples = []
    for _ in range(passes):
        logits = model(inputs)
        probability_samples.append(
            F.softmax(logits, dim=1)
        )

    for module, was_training in module_states:
        module.training = was_training

    samples = torch.stack(probability_samples, dim=0)
    mean_probability = samples.mean(dim=0)

    predictive_entropy = -(
        mean_probability
        * mean_probability.clamp_min(1e-12).log()
    ).sum(dim=1)

    sample_entropy = -(
        samples
        * samples.clamp_min(1e-12).log()
    ).sum(dim=2)
    expected_entropy = sample_entropy.mean(dim=0)

    return predictive_entropy - expected_entropy
~~~

Model được đặt ở eval mode để BatchNorm không cập nhật running statistics; chỉ các dropout modules được bật trong các lượt lấy mẫu. Nếu kiến trúc dùng stochastic layers khác, cần điều chỉnh policy. Số passes lớn làm tăng chi phí inference.

## 7. Diversity và representativeness

### 7.1. Vì sao cần diversity?

Nếu chọn top 100 mẫu entropy cao nhất, chúng có thể đều là các ảnh chụp cùng một vật thể hoặc các câu gần trùng nhau. Oracle sẽ tốn công gán nhãn nhiều mẫu nhưng mô hình nhận được ít thông tin mới.

Diversity selection tìm một batch phủ nhiều vùng trong input space hoặc embedding space.

### 7.2. Embedding space

Encoder ánh xạ input:

\[
z=f_\theta(x)\in\mathbb R^d.
\]

Khoảng cách giữa embedding có thể dùng cosine distance hoặc Euclidean distance. Cosine distance thường phù hợp khi hướng vector quan trọng hơn độ lớn; Euclidean distance có thể nhạy với scale.

### 7.3. Core-set và k-center greedy

Giả sử \(S\) là tập đã chọn hoặc tập đại diện đã gán nhãn. k-center greedy lần lượt chọn điểm xa nhất so với tập đã có:

\[
x^*=\arg\max_{x\in U}
\min_{s\in S}d(f(x),f(s)).
\]

Sau mỗi lần chọn, cập nhật khoảng cách tối thiểu tới tập S. Mục tiêu là giảm bán kính lớn nhất để các vùng embedding được phủ tốt hơn.

### 7.4. PyTorch: k-center greedy

~~~python
import torch
import torch.nn.functional as F

def kcenter_greedy(
    candidate_embeddings,
    labeled_embeddings,
    budget,
):
    candidates = F.normalize(
        candidate_embeddings.float(), dim=1
    )
    budget = min(int(budget), candidates.shape[0])

    if budget <= 0:
        return torch.empty(
            0, dtype=torch.long,
            device=candidates.device,
        )

    if labeled_embeddings is not None and len(labeled_embeddings) > 0:
        labeled = F.normalize(
            labeled_embeddings.float(), dim=1
        )
        distances = torch.cdist(
            candidates, labeled
        ).min(dim=1).values
    else:
        center = candidates.mean(dim=0, keepdim=True)
        distances = torch.cdist(candidates, center).squeeze(1)

    selected = []
    available = torch.ones(
        candidates.shape[0],
        dtype=torch.bool,
        device=candidates.device,
    )

    for _ in range(budget):
        scores = distances.masked_fill(~available, -1)
        index = scores.argmax()
        selected.append(index)
        available[index] = False

        new_distance = torch.cdist(
            candidates,
            candidates[index:index + 1],
        ).squeeze(1)
        distances = torch.minimum(distances, new_distance)

    return torch.stack(selected)
~~~

Đây là bản greedy đơn giản, có chi phí khoảng tỷ lệ với số ứng viên nhân số điểm được chọn. Với pool lớn, có thể cần tính theo block, dùng approximate nearest neighbors hoặc giảm chiều embedding. Khi chưa có labeled embeddings, code bắt đầu từ điểm xa tâm embedding; đây chỉ là cách khởi tạo heuristic.

### 7.5. Giới hạn diversity thuần túy

Diversity không đảm bảo mẫu có ích cho task. Nó có thể ưu tiên outlier hoặc vùng không liên quan đến phân phối triển khai. Vì vậy, cần lọc chất lượng dữ liệu hoặc kết hợp với uncertainty/representativeness.

## 8. Kết hợp uncertainty và diversity

### 8.1. Hai tín hiệu bổ sung

Uncertainty hỏi: mô hình chưa chắc điều gì? Diversity hỏi: mẫu này có bổ sung vùng thông tin mới không?

Một chiến lược hai giai đoạn:

1. Lấy top \(K\) ứng viên theo uncertainty, với \(K>B\).
2. Dùng k-center hoặc clustering chọn \(B\) mẫu đa dạng trong nhóm ứng viên.

Cách này giới hạn search vào các mẫu mô hình quan tâm, đồng thời giảm trùng lặp trong batch.

### 8.2. Score kết hợp

Có thể chuẩn hóa uncertainty và diversity rồi kết hợp:

\[
s(x)=\lambda_u\tilde u(x)
+\lambda_d\tilde d(x)
+\lambda_r\tilde r(x),
\]

trong đó \(\tilde u,\tilde d,\tilde r\) là các score đã chuẩn hóa, lần lượt biểu diễn uncertainty, diversity và representativeness.

Trọng số cần chọn bằng validation hoặc quy tắc được định trước. Không cộng trực tiếp entropy với khoảng cách Euclidean có scale tùy ý.

### 8.3. Representativeness

Một mẫu đại diện cho nhiều điểm trong pool có thể có giá trị cao hơn một outlier đơn lẻ. Một số cách ước lượng:

- Mật độ k-nearest neighbors.
- Clustering và chọn exemplar gần centroid.
- Facility location: chọn tập con phủ được nhiều điểm có similarity cao.
- Density-weighted uncertainty: uncertainty nhân với trọng số density.

Một score density-weighted đơn giản:

\[
s(x)=u(x)\cdot \rho(x),
\]

với \(\rho(x)\) là ước lượng mật độ. Cần xác định cách tính density và tránh để các cụm rất lớn lấn át lớp hiếm.

### 8.4. Batch selection và redundancy

Chọn độc lập top-k score có thể tạo batch dư thừa vì score từng điểm không tính đến các điểm đã chọn trong cùng batch. Các phương pháp batch-aware cập nhật score sau mỗi lần chọn hoặc dùng clustering/submodular selection.

## 9. Expected model change và gradient embeddings

### 9.1. Expected model change

Một mẫu có giá trị nếu nhãn của nó dự kiến tạo ra cập nhật tham số đáng kể:

\[
\operatorname{EMC}(x)
=\mathbb E_{y\sim p_\theta(y\mid x)}
\left[
\|\nabla_\theta\mathcal L(f_\theta(x),y)\|
\right].
\]

Ta chưa biết nhãn thật, nên kỳ vọng được tính theo phân phối dự đoán hiện tại. Score cao gợi ý mẫu có thể làm thay đổi mô hình nhiều.

### 9.2. Gradient embeddings

Với classifier tuyến tính cuối cùng \(W\) và feature \(z=f_\theta(x)\), gradient của cross-entropy theo W có dạng:

\[
g_W(x,y)=
(p_\theta(\cdot\mid x)-e_y)z^\top.
\]

Vì nhãn chưa biết, có thể dùng nhãn dự đoán hoặc xây dựng embedding gradient theo các lớp có xác suất. Các phương pháp như BADGE kết hợp thông tin uncertainty và diversity trong không gian gradient embedding.

### 9.3. BADGE

BADGE (Batch Active learning by Diverse Gradient Embeddings) tạo gradient embeddings cho các mẫu chưa nhãn, sau đó dùng clustering/ k-means++ initialization để chọn batch đa dạng. Ý tưởng là chọn các mẫu vừa có dự đoán không chắc vừa tạo ra hướng cập nhật khác nhau.

Gradient embedding có thể rất lớn nếu số lớp hoặc feature dimension lớn. Cần xem xét giảm chiều, sampling và chi phí tính toán.

## 10. Expected error reduction và value of information

### 10.1. Expected error reduction

Lý tưởng nhất, ta chọn mẫu có nhãn kỳ vọng làm giảm validation/test error nhiều nhất:

\[
\operatorname{EER}(x)=
\mathcal E(L)-
\mathbb E_{y\sim p_\theta(y\mid x)}
\left[
\mathcal E(L\cup\{(x,y)\})
\right].
\]

Trong đó \(\mathcal E\) là expected predictive error sau khi huấn luyện lại. Tính chính xác rất tốn kém vì cần giả định nhãn, cập nhật mô hình và đánh giá nhiều lần.

### 10.2. Value of information

Value of information xem nhãn của mẫu như một thông tin có thể thay đổi quyết định. Một mẫu đáng truy vấn nếu nhãn của nó dự kiến cải thiện chất lượng, giảm rủi ro hoặc thay đổi hành động của hệ thống.

Trong ứng dụng có chi phí lỗi khác nhau, không nhất thiết chọn mẫu entropy cao nhất. Ví dụ, một mẫu không chắc chắn ở vùng quyết định quan trọng có thể đáng ưu tiên hơn một mẫu không chắc chắn nhưng ít ảnh hưởng tới quyết định.

### 10.3. Heuristic thực tế

Vì EER chính xác thường đắt, có thể dùng:

- Uncertainty score làm proxy.
- Gradient norm hoặc gradient embedding.
- Influence approximation.
- Diversity/coverage.
- Risk-weighted score theo hậu quả của lỗi.

Luôn kiểm tra proxy có thực sự tương quan với cải thiện validation trong miền ứng dụng hay không.

## 11. Cost-sensitive active learning

### 11.1. Chi phí nhãn khác nhau

Không phải mẫu nào cũng tốn cùng thời gian:

- Một ảnh dễ có thể cần vài giây; ảnh khó cần chuyên gia lâu hơn.
- Audio ngắn rẻ hơn audio dài.
- Một tài liệu pháp lý có thể tốn nhiều thời gian hơn văn bản ngắn.
- Một graph sample có thể cần truy vấn nhiều nguồn.
- Một mẫu cần hai người xác nhận có chi phí cao hơn mẫu thông thường.

Nếu ngân sách được tính theo tiền hoặc giờ chuyên gia, chọn theo số lượng mẫu đơn thuần có thể không tối ưu.

### 11.2. Score theo chi phí

Một heuristic:

\[
s_{\mathrm{cost}}(x)=\frac{u(x)}{c(x)},
\]

trong đó \(u(x)\) là giá trị acquisition và \(c(x)\) là chi phí dự kiến gán nhãn. Score lớn ưu tiên thông tin trên mỗi đơn vị chi phí.

Đây là tỷ lệ đơn giản; với batch và chi phí có tương tác, cần tối ưu tổng utility dưới constraint:

\[
\max_{Q}\operatorname{Value}(Q)
\quad\text{subject to}\quad
\sum_{x\in Q}c(x)\leq C.
\]

### 11.3. Chất lượng oracle

Nếu mẫu khó thường gây bất đồng giữa annotators, có thể cần:

- Hai hoặc nhiều annotators.
- Adjudication của chuyên gia.
- Hướng dẫn gán nhãn và ví dụ chuẩn.
- Nhãn soft hoặc uncertainty-aware.
- Loại mẫu không thể phân giải theo chính sách.

Không nên xem mọi nhãn oracle là chính xác tuyệt đối nếu quy trình thực tế có bất đồng.

### 11.4. Annotation latency

Trong thực tế, nhãn có thể trả về trễ. Hệ thống cần quản lý trạng thái:

- Chưa được chọn.
- Đã gửi yêu cầu.
- Đang chờ.
- Đã trả nhãn.
- Cần adjudication.
- Bị từ chối hoặc không thể gán nhãn.

Không đưa mẫu đang chờ nhãn vào pool để truy vấn lại. Nếu tiếp tục chọn batch mới trước khi batch cũ hoàn tất, cần tính đến các yêu cầu pending để tránh vượt ngân sách.

## 12. Active learning cho các loại tác vụ

### 12.1. Classification

Entropy, margin, least confidence và QBC dễ áp dụng khi mô hình trả phân phối lớp. Với class imbalance, uncertainty sampling có thể chọn quá nhiều mẫu thuộc lớp phổ biến hoặc vùng decision boundary phổ biến. Cần theo dõi số lượng nhãn theo lớp và có thể áp dụng quota có kiểm soát.

### 12.2. Multi-label classification

Mỗi mẫu có nhiều nhãn độc lập hoặc phụ thuộc nhau. Có thể tính binary entropy theo từng label:

\[
H_i(x)=
-p_i\log p_i-(1-p_i)\log(1-p_i).
\]

Sau đó tổng hợp bằng mean, max hoặc trọng số theo mức quan trọng của nhãn. Cần xác định rõ mẫu được xem là uncertainty cao khi nhiều nhãn bất định hay chỉ một nhãn quan trọng bất định.

### 12.3. Regression

Không có categorical entropy trực tiếp. Có thể dùng:

- Predictive variance từ ensemble hoặc Bayesian model.
- Khoảng dự đoán rộng.
- Variance của MC dropout.
- Residual uncertainty từ mô hình heteroscedastic.
- Distance/novelty trong feature space.

Nếu predictive uncertainty lớn vì input ngoài phân phối, cần kết hợp OOD detection và kiểm tra chất lượng mẫu.

### 12.4. Ảnh: object detection và segmentation

Một ảnh có nhiều object hoặc pixel. Có thể tổng hợp uncertainty từ:

- Entropy class probabilities của proposals.
- Uncertainty của bounding box.
- Số lượng detections không chắc.
- Pixel entropy hoặc boundary uncertainty.
- Disagreement giữa nhiều detector/segmenter.

Đơn vị gán nhãn thường là cả ảnh hoặc vùng ảnh. Score cần tương thích với chi phí annotator phải gán toàn ảnh hay chỉ một vùng.

### 12.5. Văn bản và NLP

Acquisition có thể dựa trên:

- Entropy của nhãn phân loại.
- Token-level uncertainty cho sequence labeling.
- Disagreement của nhiều taggers.
- Độ dài và chi phí annotation.
- Diversity của embedding câu/tài liệu.

Với sequence labeling, tổng entropy token có thể ưu tiên câu dài. Nên chuẩn hóa theo độ dài hoặc định nghĩa utility theo đơn vị gán nhãn.

### 12.6. Âm thanh

Có thể chọn clip theo uncertainty của transcript/class, disagreement giữa ASR models, hoặc novelty của audio embedding. Cần tính chi phí theo thời lượng, chất lượng âm thanh và độ khó phiên âm. Các clip quá nhiễu có thể cần được loại hoặc gắn nhãn quality riêng.

### 12.7. Chuỗi thời gian

Chọn cửa sổ có predictive uncertainty cao, điểm change-point đáng nghi hoặc embedding mới lạ. Cần giữ thứ tự thời gian và không lấy các cửa sổ chồng lấn quá nhiều trong cùng batch. Nếu mục tiêu là phát hiện sự kiện hiếm, quota theo thời gian/thiết bị có thể hữu ích.

### 12.8. Đồ thị

Đơn vị truy vấn có thể là node, edge hoặc graph. Score có thể dùng entropy node classifier, uncertainty link prediction, disagreement của graph models hoặc novelty của neighborhood embedding. Chọn nhiều node lân cận có thể dư thừa vì chúng chia sẻ neighborhood; diversity cần xét cấu trúc graph.

## 13. Protocol đánh giá active learning

### 13.1. Khóa test trước khi truy vấn

Tách train pool, validation và test trước khi bắt đầu active learning. Test labels không được dùng để:

- Tính acquisition score.
- Chọn batch.
- Chọn hyperparameters hoặc checkpoint.
- Quyết định dừng.
- Chọn seed hoặc chiến lược acquisition.

Validation có thể dùng để chọn cấu hình theo protocol đã định. Nếu validation labels cũng đắt và là một phần của ngân sách, cần mô tả riêng.

### 13.2. Tập nhãn khởi tạo

Bắt đầu với một seed set nhỏ nhưng có coverage hợp lý. Có thể:

- Lấy ngẫu nhiên stratified nếu nhãn khởi tạo có sẵn trong benchmark.
- Lấy một số mẫu mỗi lớp nếu protocol cho phép biết class coverage.
- Dùng seed set cố định cho mọi acquisition strategies.

Trong ứng dụng thật, nếu chưa biết nhãn lớp thì không thể stratify seed set theo ground truth. Khi báo benchmark, cần nói rõ seed set được tạo như thế nào.

### 13.3. Ngân sách truy vấn

Định nghĩa:

- Số nhãn ban đầu.
- Batch size mỗi vòng.
- Tổng số nhãn tối đa.
- Số vòng acquisition.
- Annotation cost hoặc thời gian tối đa.
- Chính sách cho mẫu bị từ chối/không thể gán nhãn.

Giữ ngân sách giống nhau giữa random baseline và active strategies.

### 13.4. Baselines

Ít nhất nên so sánh:

1. Random sampling.
2. Least confidence.
3. Margin hoặc entropy sampling.
4. Diversity-only.
5. Hybrid uncertainty + diversity.

Nếu có thể, thêm QBC hoặc BALD. Random sampling là baseline bắt buộc hữu ích để xác định active strategy có thực sự tiết kiệm nhãn hay không.

### 13.5. Retraining policy

Sau mỗi vòng có thể:

- Fine-tune từ checkpoint vòng trước.
- Khởi tạo lại từ cùng pretrained checkpoint.
- Train lại từ đầu trên toàn bộ labeled set.

Các lựa chọn tạo ra kết quả khác nhau. Cần giữ cùng policy giữa acquisition strategies và báo compute tương ứng. Không trộn kết quả của các retraining policies khác nhau trong một đường cong.

### 13.6. Label efficiency curve

Vẽ metric trên validation/test theo số nhãn đã dùng hoặc tổng annotation cost:

\[
(n_0,S_0),(n_1,S_1),\ldots,(n_R,S_R).
\]

Nếu chi phí mẫu không đồng nhất, trục x nên là tổng chi phí hoặc thời gian chuyên gia, không chỉ số lượng nhãn.

### 13.7. Area under the learning curve

Có thể tính diện tích dưới đường cong theo ngân sách nhãn:

\[
\operatorname{AULC}=
\frac{1}{n_R-n_0}
\int_{n_0}^{n_R}S(n)\,dn.
\]

Với điểm rời rạc, dùng trapezoidal rule:

\[
\operatorname{AULC}\approx
\frac{1}{n_R-n_0}
\sum_{r=0}^{R-1}
\frac{S_r+S_{r+1}}{2}(n_{r+1}-n_r).
\]

Nếu trục x là annotation cost, thay \(n\) bằng cost. Dùng cùng miền ngân sách khi so sánh. AULC tóm tắt toàn đường cong nhưng không thay thế việc báo từng điểm.

### 13.8. Quality at fixed budget

Một chỉ số trực quan là score đạt được tại ngân sách cố định, ví dụ Macro F1 sau 500 nhãn hoặc sau 40 giờ chuyên gia. Cũng có thể báo số nhãn cần để đạt ngưỡng score mục tiêu. Nếu không đạt ngưỡng trong budget, ghi rõ không đạt thay vì ngoại suy.

### 13.9. Lặp nhiều seed

Kết quả phụ thuộc seed set, thứ tự chọn mẫu, model initialization và annotator variability. Lặp nhiều seed, dùng cùng seed sets giữa strategies và báo mean/std hoặc confidence interval. Khi có thể, so sánh paired differences trên cùng initial seeds.

## 14. PyTorch: một vòng pool-based active learning tối giản

### 14.1. Trạng thái pool và labeled set

Quản lý sample IDs ổn định. Sau khi chọn batch, chuyển IDs sang trạng thái pending; chỉ chuyển vào labeled set khi oracle trả nhãn. Không chọn lại pending IDs.

~~~python
class PoolState:
    def __init__(self, sample_ids):
        self.unlabeled = set(sample_ids)
        self.pending = set()
        self.labeled = set()

    def request_labels(self, selected_ids):
        selected = set(selected_ids)
        if not selected.issubset(self.unlabeled):
            raise ValueError("selected IDs must be in unlabeled pool")
        self.unlabeled.difference_update(selected)
        self.pending.update(selected)

    def receive_labels(self, returned_ids):
        returned = set(returned_ids)
        if not returned.issubset(self.pending):
            raise ValueError("received IDs must be pending")
        self.pending.difference_update(returned)
        self.labeled.update(returned)
~~~

Nếu một mẫu bị oracle từ chối hoặc không thể gán nhãn, cần có trạng thái riêng và policy xử lý. Không đưa mẫu đó trở lại pool vô hạn lần nếu lý do từ chối không thay đổi.

### 14.2. Một vòng acquisition

~~~python
def acquisition_round(
    model,
    pool_loader,
    pool_state,
    budget,
    device,
):
    pool_ids, scores = score_pool_entropy(
        model, pool_loader, device
    )
    eligible = [
        index for index, sample_id in enumerate(pool_ids)
        if sample_id in pool_state.unlabeled
    ]
    if not eligible:
        return []

    eligible_scores = scores[eligible]
    eligible_ids = [pool_ids[index] for index in eligible]
    selected_ids = select_topk(
        eligible_ids, eligible_scores, budget
    )
    pool_state.request_labels(selected_ids)
    return selected_ids
~~~

Đây là ví dụ minh họa cho pool-based entropy sampling. Pool loader cần trả về sample IDs và input tensors. Trong pipeline production, cần lưu query batch, model version, acquisition score, timestamp và trạng thái oracle để audit.

## 15. Chọn batch có ràng buộc

### 15.1. Class quota

Nếu hệ thống có dự đoán lớp hoặc metadata nhóm, có thể giới hạn số mẫu mỗi nhóm trong batch. Tuy nhiên, dùng predicted class làm quota có thể khuếch đại bias của model. Cần kiểm tra bằng validation và không coi predicted class là ground truth.

### 15.2. Group and source diversity

Có thể đặt quota theo:

- Thiết bị hoặc địa điểm.
- Speaker hoặc recording session.
- Thời gian.
- Loại tài liệu.
- Graph component hoặc community.

Mục tiêu là tránh batch bị thống trị bởi một nguồn dữ liệu. Với dữ liệu có group privacy hoặc split constraints, không được chọn chéo nhóm ngoài protocol.

### 15.3. Near-duplicate removal

Trước acquisition, có thể loại duplicate/near-duplicate bằng hash, perceptual hash hoặc embedding similarity. Cần bảo đảm không xóa các mẫu hiếm chỉ vì chúng gần nhau về hình thức nhưng mang nhãn khác.

### 15.4. Batch diversity có thể phụ thuộc thứ tự

Greedy k-center chọn lần lượt và cập nhật khoảng cách sau mỗi lần. Kết quả có thể phụ thuộc cách khởi tạo. Lặp nhiều khởi tạo hoặc dùng clustering nếu cần ổn định hơn.

## 16. Những rủi ro và sai lệch thường gặp

### 16.1. Chọn toàn outlier

Uncertainty và diversity đều có thể ưu tiên OOD/outlier. Cần có bước quality filtering hoặc density weighting, và một policy riêng cho mẫu ngoài phạm vi.

### 16.2. Model miscalibration

Entropy, margin và least confidence phụ thuộc xác suất dự đoán. Nếu model quá tự tin, uncertainty ranking có thể sai. Có thể calibration trên validation bằng temperature scaling, nhưng không fit calibration trên test.

### 16.3. Class imbalance

Acquisition có thể tập trung vào lớp phổ biến vì pool chứa nhiều mẫu thuộc lớp đó. Theo dõi phân bố nhãn sau mỗi vòng và cân nhắc quota hoặc cost-sensitive sampling.

### 16.4. Annotation noise và ambiguity

Mẫu khó có thể khó vì nhãn mơ hồ chứ không phải thiếu dữ liệu. Dùng annotator agreement, adjudication và label quality tracking. Một số mẫu nên được đánh dấu ambiguous thay vì ép thành nhãn chắc chắn.

### 16.5. Confirmation bias

Nếu chỉ chọn các mẫu theo uncertainty của model hiện tại, mô hình có thể bỏ qua vùng mà nó tự tin sai. Random exploration, diversity, subgroup quotas và audit mẫu không được chọn giúp giảm rủi ro.

### 16.6. Acquisition overfitting

Nếu dùng validation score lặp đi lặp lại để chọn chiến lược, validation cũng có thể bị overfit. Giữ test độc lập, giới hạn số lần thử và báo protocol tuning.

### 16.7. Data leakage

Không dùng test labels hoặc test-derived statistics để chọn acquisition. Preprocessing, feature normalization và calibration phải fit trên dữ liệu được phép. Nếu unlabeled test inputs được đưa vào pool, đó là transductive setting và cần công bố.

### 16.8. Cost bị bỏ sót

Tính cả:

- Thời gian chuyên gia gán nhãn.
- Thời gian review/adjudication.
- Thời gian chuẩn bị dữ liệu và làm sạch.
- Chi phí inference để chấm pool.
- Chi phí retraining sau mỗi vòng.
- Chi phí lưu trữ và quản trị nhãn.

Một strategy tiết kiệm số nhãn nhưng cần nhiều compute hoặc thời gian chuyên gia hơn chưa chắc tiết kiệm tổng chi phí.

## 17. Cách chọn chiến lược theo bối cảnh

| Bối cảnh | Chiến lược khởi đầu | Lý do cần kiểm tra |
|---|---|---|
| Classification, pool vừa | Entropy hoặc margin | Dễ triển khai, cần kiểm tra calibration |
| Pool lớn, batch dễ trùng | Uncertainty + k-center | Cân bằng khó và đa dạng |
| Committee có sẵn | QBC/JS disagreement | Khai thác bất đồng mô hình |
| Dropout model phù hợp | BALD với MC dropout | Ước lượng epistemic uncertainty |
| Nhãn có chi phí khác nhau | Cost-sensitive acquisition | Tối ưu thông tin trên chi phí |
| Dữ liệu theo luồng | Stream threshold/query policy | Không thể chấm toàn pool |
| Dữ liệu có nhóm/nguồn | Group-aware batch selection | Tránh batch tập trung một nguồn |
| Outlier nhiều | Density-weighted uncertainty + quality filter | Tránh lãng phí nhãn cho OOD |
| Regression | Ensemble variance/interval width | Không có entropy lớp trực tiếp |
| Detection/segmentation | Region/pixel uncertainty + image-level cost | Đơn vị gán nhãn phức tạp |

Đây là các baseline để bắt đầu thử nghiệm, không phải quy tắc bảo đảm chiến lược nào sẽ tốt nhất.

## 18. Ví dụ thiết kế thí nghiệm

Giả sử một nhóm có pool 50.000 ảnh sản phẩm chưa nhãn, tập seed ban đầu 500 ảnh đã gán nhãn, validation 2.000 ảnh và test 3.000 ảnh. Oracle có thể gán tối đa 2.000 ảnh bổ sung. Mục tiêu là tối ưu Macro F1 giữa 12 lớp sản phẩm.

### 18.1. Các chiến lược

1. Random sampling.
2. Entropy sampling.
3. Margin sampling.
4. k-center diversity trên embedding.
5. Entropy top-candidate kết hợp k-center.

### 18.2. Ngân sách

Chia thành 4 vòng, mỗi vòng 500 ảnh. Mọi chiến lược dùng cùng seed set và cùng tổng ngân sách 2.000 nhãn mới. Nếu chi phí annotation không đồng nhất, ghi thêm thời gian thực tế của từng vòng.

### 18.3. Quy trình

1. Khóa train pool, validation và test.
2. Huấn luyện model từ seed set.
3. Chấm toàn bộ pool bằng acquisition function.
4. Chọn 500 mẫu theo strategy.
5. Gửi oracle, nhận nhãn và cập nhật labeled set.
6. Huấn luyện lại theo cùng retraining policy.
7. Đánh giá validation và ghi score theo số nhãn.
8. Lặp đến khi hết budget; chỉ đánh giá test cuối theo cấu hình đã khóa.

### 18.4. Bảng kết quả cần điền từ thực nghiệm

| Strategy | 500 nhãn mới | 1.000 nhãn mới | 1.500 nhãn mới | 2.000 nhãn mới |
|---|---:|---:|---:|---:|
| Random | Đo | Đo | Đo | Đo |
| Entropy | Đo | Đo | Đo | Đo |
| Margin | Đo | Đo | Đo | Đo |
| k-center | Đo | Đo | Đo | Đo |
| Entropy + k-center | Đo | Đo | Đo | Đo |

Đây là bảng khung, không phải kết quả. Mỗi điểm nên là mean ± std qua nhiều seed. Ghi thêm AULC, annotation hours, acquisition compute và số mẫu bị oracle từ chối.

### 18.5. Cách diễn giải

- Nếu entropy thắng random ở budget thấp, uncertainty có thể giúp chọn nhãn hiệu quả.
- Nếu entropy + k-center tốt hơn entropy thuần, diversity có thể giảm redundancy.
- Nếu k-center tốt nhưng entropy thấp, cấu trúc embedding có thể giúp coverage ngay cả khi model chưa ước lượng uncertainty tốt.
- Nếu random ngang hoặc tốt hơn, acquisition strategy có thể không phù hợp, model chưa đủ tốt để chấm pool hoặc pool đã có cấu trúc dễ học.
- Nếu score tốt nhưng annotation hours cao, cân nhắc cost-sensitive strategy.

## 19. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Least confidence

Hai mẫu có xác suất dự đoán lần lượt là \(p_A=[0.8,0.1,0.1]\) và \(p_B=[0.45,0.40,0.15]\). Tính least-confidence score và cho biết mẫu nào được ưu tiên.

### Bài 2 — Margin

Mẫu A có hai xác suất cao nhất 0,70 và 0,20; mẫu B có 0,46 và 0,44. Tính margin và margin uncertainty \(1-m\). Mẫu nào cần được truy vấn trước?

### Bài 3 — Entropy

Vì sao phân phối [0,34; 0,33; 0,33] có entropy cao hơn [0,90; 0,05; 0,05]? Điều đó nói gì về uncertainty của classifier?

### Bài 4 — Committee disagreement

Ba mô hình dự đoán cho một mẫu lần lượt là lớp A, lớp A và lớp B. Một mẫu khác được cả ba mô hình dự đoán lớp A. Mẫu nào có vote entropy cao hơn?

### Bài 5 — BALD

Một mẫu có entropy dự đoán trung bình cao nhưng entropy của từng lần MC dropout cũng cao và gần bằng nhau. BALD có lớn không? Giải thích bằng công thức.

### Bài 6 — Diversity

Top 100 mẫu entropy cao nhất đều là các crop gần trùng nhau của cùng một sản phẩm. Vì sao batch này có thể kém hiệu quả? Nêu một cách chọn batch bổ sung.

### Bài 7 — Cost-sensitive

Mẫu A có uncertainty 0,8 và chi phí gán nhãn 8 phút; mẫu B có uncertainty 0,6 và chi phí 2 phút. Theo score uncertainty/chi phí, mẫu nào được ưu tiên?

### Bài 8 — Evaluation protocol

Một nhóm chọn acquisition strategy có test F1 cao nhất sau mỗi vòng. Vì sao đây là leakage? Nên dùng split nào để theo dõi và chọn chiến lược?

### Bài 9 — Annotation budget

Một chiến lược chọn 400 mẫu nhưng 80 mẫu bị chuyên gia từ chối vì không thể phân giải. Khi so sánh với random strategy, cần báo những gì để tránh kết luận sai về hiệu quả?

### Lời giải tự đối chiếu

**Bài 1.** Với A, \(u=1-0.8=0.20\). Với B, \(u=1-0.45=0.55\). Ưu tiên B vì least-confidence score cao hơn.

**Bài 2.** A có margin \(0.70-0.20=0.50\), uncertainty \(0.50\). B có margin \(0.46-0.44=0.02\), uncertainty \(0.98\). Ưu tiên B.

**Bài 3.** Phân phối thứ nhất gần đều nên classifier không có lớp chiếm ưu thế; entropy cao. Phân phối thứ hai tập trung vào lớp đầu với xác suất 0,90 nên entropy thấp hơn.

**Bài 4.** Mẫu thứ nhất có vote phân bố 2/3 cho A và 1/3 cho B nên vote entropy dương; mẫu thứ hai có toàn bộ phiếu cho A nên vote entropy bằng 0. Mẫu thứ nhất được ưu tiên.

**Bài 5.** BALD không nhất thiết lớn. Nếu mọi lần dropout đều bất định theo cách tương tự, predictive entropy và expected entropy đều cao và hiệu của chúng có thể nhỏ. BALD ưu tiên bất đồng giữa posterior samples, không chỉ uncertainty trung bình.

**Bài 6.** Các mẫu gần trùng nhau tạo redundancy, nên nhãn mới ít bổ sung thông tin. Lấy top-K theo entropy rồi chọn batch bằng k-center greedy hoặc clustering trong embedding space.

**Bài 7.** A: \(0.8/8=0.10\) điểm uncertainty mỗi phút. B: \(0.6/2=0.30\). Ưu tiên B theo heuristic này.

**Bài 8.** Test đã được dùng để chọn chiến lược nên không còn là đánh giá độc lập. Dùng validation để theo dõi và chọn; giữ test khóa đến báo cáo cuối.

**Bài 9.** Báo số yêu cầu, số nhãn hợp lệ, tỷ lệ từ chối, thời gian chuyên gia, lý do từ chối và cách tính ngân sách. So sánh cả số nhãn hữu ích lẫn tổng chi phí, dùng cùng quy tắc adjudication cho hai strategies.

## 20. Checklist triển khai active learning

- [ ] Định nghĩa task, unit of annotation và oracle.
- [ ] Xác định pool-based, stream-based hoặc membership-query setting.
- [ ] Khóa train pool, validation và test trước khi truy vấn.
- [ ] Tạo seed set và dùng cùng seed set giữa các strategies.
- [ ] Chọn acquisition function phù hợp với output/task.
- [ ] Xác định uncertainty, diversity và representativeness score.
- [ ] Kiểm tra calibration và OOD/outlier handling.
- [ ] Chọn batch có kiểm soát redundancy và group coverage.
- [ ] Quản lý sample IDs, pending queries và nhãn đã nhận.
- [ ] Không truy vấn lại mẫu đã chọn hoặc đang chờ.
- [ ] Xác định annotation budget theo số nhãn, giờ hoặc chi phí.
- [ ] Theo dõi annotator disagreement, refusal và adjudication.
- [ ] Có random sampling baseline.
- [ ] Giữ retraining policy và tuning budget giống nhau.
- [ ] Lặp nhiều seeds và báo mean/std hoặc confidence interval.
- [ ] Vẽ label-efficiency curve theo nhãn hoặc annotation cost.
- [ ] Báo AULC và từng điểm ngân sách.
- [ ] Tính cả acquisition inference và retraining compute.
- [ ] Không dùng test labels để chọn mẫu hoặc chiến lược.
- [ ] Ghi rõ transductive exposure nếu test inputs xuất hiện trong pool.
- [ ] Phân tích class imbalance, annotation noise và subgroup coverage.
- [ ] Lưu query logs, model version, scores, IDs và oracle outcomes để tái lập.

**Ghi nhớ:** Active learning chọn mẫu chưa nhãn để gán nhãn theo ngân sách. Uncertainty sampling dùng least confidence, margin hoặc entropy; QBC và BALD khai thác bất đồng giữa các dự đoán; diversity/core-set giảm redundancy; expected model change và gradient embeddings ước lượng tác động của nhãn; cost-sensitive acquisition tính giá trị trên chi phí. Một hệ thống thực tế cần quản lý pool và trạng thái truy vấn, giữ validation/test tách biệt, so sánh với random baseline và báo learning curve theo số nhãn hoặc giờ chuyên gia. Mục tiêu không phải chọn mẫu khó nhất bằng mọi giá, mà là **mua được nhiều thông tin hữu ích nhất cho mô hình trong ngân sách gán nhãn thực tế**.
