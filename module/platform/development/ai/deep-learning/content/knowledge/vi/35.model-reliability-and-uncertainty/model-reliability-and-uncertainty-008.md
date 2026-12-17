# Đánh giá độ phủ, sai số và chi phí từ chối dự đoán

Mô hình phân loại thường được đánh giá bằng accuracy, precision, recall hoặc F1 trên toàn bộ tập dữ liệu. Trong hệ thống có rủi ro, không phải dự đoán nào cũng nên được tự động chấp nhận. Khi mô hình thiếu tự tin, đầu vào bất thường hoặc hậu quả của lỗi lớn, hệ thống có thể **từ chối dự đoán (abstain/reject)** và chuyển trường hợp sang người kiểm tra, mô hình chuyên biệt hoặc quy trình xử lý khác.

Khi có quyền từ chối, cần đánh giá đồng thời ba đại lượng: **coverage** (tỷ lệ trường hợp được chấp nhận), **selective risk** (mức sai số trên phần được chấp nhận) và **reject cost** (chi phí phát sinh khi từ chối). Nếu chỉ báo accuracy trên phần được chấp nhận, hệ thống có thể đạt accuracy rất cao bằng cách từ chối gần hết trường hợp khó. Nếu chỉ tối đa coverage, hệ thống có thể chấp nhận cả dự đoán không đáng tin. Quyết định phù hợp phải cân bằng chất lượng, khả năng phục vụ và chi phí của từng loại lỗi.

Bài học trình bày selective prediction, reject option, risk–coverage curve, calibration và cách chọn threshold theo chi phí. Các ví dụ và mã PyTorch minh họa cách tính coverage/selective risk, xây đường cong risk–coverage, ước lượng chi phí kỳ vọng và chọn threshold trên validation set. Bài cũng xem xét human review, dữ liệu ngoài phân phối, subgroup và distribution shift.

Bài học thuộc chương **Độ tin cậy mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Trong bài này, trọng tâm là quyết định khi nào tự động dự đoán và khi nào nên từ chối để kiểm tra thêm.

Sau bài học, người học có thể:

1. Giải thích selective prediction, reject option, coverage và selective risk.
2. Phân biệt accuracy toàn tập với accuracy trên tập được chấp nhận.
3. Xây dựng risk–coverage curve và tính AURC.
4. Chọn confidence/uncertainty score phù hợp với policy từ chối.
5. Hiểu vai trò của calibration khi threshold có ý nghĩa xác suất.
6. Tính reject cost và expected decision cost với cost matrix.
7. Chọn threshold trên validation theo risk target, coverage target hoặc expected cost.
8. Đánh giá theo class, subgroup, domain và distribution shift.
9. Triển khai selective evaluation bằng PyTorch và thiết kế monitoring production.

## 1. Bài toán dự đoán có quyền từ chối

Predictor thông thường ánh xạ đầu vào sang nhãn:
\[
f_\theta:\mathcal X\rightarrow\mathcal Y.
\]

Selective predictor có thêm selection function:
\[
g_\psi:\mathcal X\rightarrow\{0,1\},
\]
trong đó \(g_\psi(x)=1\) nghĩa là chấp nhận dự đoán, còn \(g_\psi(x)=0\) nghĩa là từ chối.

Hệ thống trả về:
\[
h(x)=
\begin{cases}
f_\theta(x),&g_\psi(x)=1,\\
\bot,&g_\psi(x)=0,
\end{cases}
\]
với \(\bot\) biểu thị reject/abstain.

Selection function có thể dùng confidence, uncertainty, OOD score, rule nghiệp vụ hoặc kết hợp các tín hiệu. Predictor và selection function có thể được học chung hoặc thiết kế riêng.

### 1.1. Vì sao cần quyền từ chối?

- Phân loại ảnh lỗi công nghiệp: ảnh mờ hoặc che khuất cần chuyển chuyên gia.
- Hỗ trợ đọc ảnh y khoa: trường hợp ngoài phạm vi huấn luyện cần bác sĩ xem xét.
- Kiểm duyệt nội dung: trường hợp mơ hồ cần human review.
- Nhận dạng giọng nói: đoạn âm thanh nhiễu có thể yêu cầu ghi âm lại.
- Dự báo chuỗi thời gian: sensor lỗi hoặc drift có thể khiến dự báo tự động không đáng tin.

Reject không tự sửa dự đoán sai. Nó chuyển trường hợp sang một nhánh xử lý khác; chất lượng và chi phí của nhánh đó cũng phải được đo.

## 2. Coverage

Coverage là tỷ lệ dữ liệu mà hệ thống chấp nhận:
\[
C(g)=\mathbb E_X[g(X)].
\]

Trên tập đánh giá có \(N\) samples:
\[
\widehat C=\frac1N\sum_{i=1}^{N}g(x_i).
\]

Nếu chấp nhận 850 trên 1.000 requests thì coverage là 85%; reject rate là:
\[
R_{\mathrm{reject}}=1-C=0.15.
\]

Coverage cho biết mức độ hệ thống tự động phục vụ được dữ liệu đầu vào. Coverage cao không tự động có nghĩa mô hình tốt; cần xem sai số trên phần được chấp nhận.

### 2.1. Coverage theo threshold

Giả sử selection score \(s(x)\) càng cao càng đáng tin:
\[
g_\tau(x)=\mathbb 1[s(x)\ge\tau].
\]

Khi tăng \(\tau\), coverage thường giảm vì ít samples vượt qua ngưỡng. Nếu score xếp hạng lỗi tốt, selective risk thường cũng giảm. Đây là xu hướng cần kiểm chứng; không phải confidence score nào cũng xếp hạng lỗi tốt.

### 2.2. Coverage theo class

Một hệ thống có thể đạt coverage 90% toàn tập nhưng chỉ chấp nhận 55% samples của một class hiếm. Vì vậy, cần báo coverage theo class, subgroup, domain và điều kiện input quality khi có ý nghĩa.

## 3. Selective risk

Selective risk là expected loss có điều kiện trên các samples được chấp nhận:
\[
R_{\mathrm{sel}}(g)=
\frac{\mathbb E[\ell(f(X),Y)g(X)]}
{\mathbb E[g(X)]},
\]
với coverage khác 0.

Trên tập test:
\[
\widehat R_{\mathrm{sel}}=
\frac{\sum_{i=1}^{N}g(x_i)\ell(f(x_i),y_i)}
{\sum_{i=1}^{N}g(x_i)}.
\]

Với zero-one loss:
\[
\ell(\hat y,y)=\mathbb 1[\hat y\ne y],
\]
selective risk là tỷ lệ lỗi trong phần được chấp nhận. Selective accuracy:
\[
A_{\mathrm{sel}}=1-R_{\mathrm{sel}}.
\]

### 3.1. Ví dụ

Một hệ thống có 1.000 requests, chấp nhận 800 và trong đó có 24 dự đoán sai:

- Coverage: \(800/1000=80\%\).
- Selective risk: \(24/800=3\%\).
- Selective accuracy: \(97\%\).
- Reject rate: \(20\%\).

Nếu chỉ báo selective accuracy 97% mà không báo coverage 80%, người đọc không biết hệ thống đã từ chối một phần năm requests.

### 3.2. Risk phải gắn với loss

Zero-one error không phản ánh mức độ nghiêm trọng như nhau giữa các lỗi. Nhầm một lỗi bề mặt nhỏ với lỗi kết cấu nghiêm trọng có thể có hậu quả rất khác. Khi đó nên tính selective risk bằng task-specific loss hoặc cost matrix, đồng thời báo confusion matrix và từng loại lỗi.

## 4. Coverage–risk trade-off

Selective prediction tìm cách giảm risk bằng cách chỉ chấp nhận dự đoán có score đáng tin. Nhưng giảm coverage có thể làm tăng reject workload và chi phí review.

| Threshold | Coverage | Selective risk |
|---:|---:|---:|
| 0.40 | 98% | 9.0% |
| 0.55 | 90% | 5.8% |
| 0.70 | 78% | 3.1% |
| 0.85 | 52% | 1.4% |

Các số chỉ minh họa. Threshold 0.85 có selective risk thấp nhất nhưng gần một nửa requests bị từ chối. Nếu nhóm review không đủ công suất, operating point đó không khả thi.

## 5. Risk–coverage curve

Risk–coverage curve biểu diễn selective risk theo coverage khi thay đổi threshold:
\[
\tau\mapsto(C(\tau),R_{\mathrm{sel}}(\tau)).
\]

Selection score tốt thường tạo đường cong có risk thấp khi coverage giảm: mô hình loại bỏ samples dễ sai trước. Nếu risk không giảm khi tăng threshold, confidence score có thể không xếp hạng lỗi hữu ích hoặc tập đánh giá quá nhỏ/nhiễu.

### 5.1. Cách dựng đường cong

1. Tính prediction và selection score cho mỗi sample.
2. Sắp xếp samples theo score giảm dần.
3. Với từng prefix, xem như chấp nhận prefix đó.
4. Tính coverage và cumulative risk.
5. Vẽ risk theo coverage hoặc threshold.

Cách sắp xếp theo score tạo nhiều operating points mà không cần chọn trước lưới threshold tùy ý. Khi nhiều samples có cùng score, nên giữ ties cùng nhau hoặc nêu rõ tie-breaking.

### 5.2. AURC

Area Under the Risk–Coverage Curve (AURC) tóm tắt risk trên nhiều mức coverage. Với risk trên trục y và coverage trên trục x, AURC thấp hơn thường tốt hơn.

Một dạng xấp xỉ:
\[
\operatorname{AURC}\approx\sum_{k=1}^{N}R_k\Delta C_k,
\]
trong đó \(R_k\) là risk tại coverage point thứ \(k\), \(\Delta C_k\) là bước tăng coverage. Cần nêu rõ cách tính diện tích, điểm đầu/cuối và tie handling vì implementation có thể dùng quy ước rời rạc khác nhau.

AURC giúp so sánh toàn bộ trade-off nhưng không thay thế operating-point metrics. Hai model có AURC tương tự vẫn có thể khác nhau ở coverage ứng dụng yêu cầu, chẳng hạn 90%.

## 6. Selection score: confidence và uncertainty

Với classifier có xác suất lớp \(p_\theta(y\mid x)\), một score đơn giản là maximum class probability:
\[
s_{\max}(x)=\max_k p_\theta(y=k\mid x).
\]

Margin giữa hai lớp cao nhất:
\[
s_{\mathrm{margin}}(x)=p_{(1)}(x)-p_{(2)}(x),
\]
trong đó \(p_{(1)}\), \(p_{(2)}\) là xác suất lớn nhất và lớn thứ hai.

Entropy:
\[
H(p(x))=-\sum_kp_k(x)\log p_k(x)
\]
là uncertainty score; entropy cao thường thể hiện phân phối dự đoán dàn trải. Nếu dùng entropy để chọn, chấp nhận khi entropy thấp hơn threshold.

Không có score nào luôn tốt nhất. Max probability dễ tính nhưng có thể quá tự tin; margin phản ánh độ cách biệt giữa hai lớp đầu; entropy phản ánh độ phân tán trên toàn bộ classes. Cần so sánh risk–coverage curves trên validation.

## 7. Confidence không đồng nghĩa với xác suất đúng

Classifier có thể xuất softmax 0.99 nhưng vẫn sai, đặc biệt với dữ liệu ngoài phân phối hoặc mô hình chưa calibration. Softmax là phân phối tương đối trên các lớp mà model đang xét; không tự động là xác suất đã calibration của sự kiện dự đoán đúng.

Mô hình calibration tốt có tính chất gần đúng:
\[
P(\hat Y=Y\mid\hat p_{\max}=q)\approx q.
\]

Trong nhóm dự đoán có confidence khoảng 0.8, tỷ lệ đúng thực tế nên gần 80% nếu calibration tốt và đủ samples. Calibration là thuộc tính trên một phân phối đánh giá cụ thể; khi distribution shift, calibration có thể suy giảm.

## 8. Calibration và Expected Calibration Error

Expected Calibration Error (ECE) chia predictions thành bins theo confidence:
\[
\operatorname{ECE}=
\sum_{b=1}^{B}\frac{|S_b|}{N}
\left|\operatorname{acc}(S_b)-\operatorname{conf}(S_b)\right|.
\]

\(S_b\) là tập predictions thuộc bin \(b\), acc là accuracy trong bin và conf là confidence trung bình. ECE thấp hơn thường cho thấy calibration tốt hơn theo cách chia bins đã chọn.

ECE phụ thuộc số bins, cách chia equal-width/equal-mass và sample count. Nên báo thêm reliability diagram, Brier score hoặc negative log-likelihood; không dùng ECE đơn lẻ để khẳng định model đáng tin trong mọi điều kiện.

### 8.1. Temperature scaling

Một cách calibration hậu xử lý:
\[
p_k^{(T)}(x)=
\frac{\exp(z_k/T)}{\sum_j\exp(z_j/T)},
\]
trong đó \(z_k\) là logit và \(T>0\) được fit trên validation set bằng cách tối thiểu hóa negative log-likelihood.

Temperature scaling thường giữ nguyên thứ tự logits/classes nên không đổi predicted class. Tuy vậy, nó thay đổi confidence values và có thể thay đổi threshold-based coverage. Fit \(T\) trên validation, không dùng test labels.

### 8.2. Calibration có điều kiện

Calibration tổng thể có thể che giấu miscalibration theo class hoặc subgroup. Model có thể overconfident trên một nhóm và underconfident trên nhóm khác. Khi ứng dụng có hậu quả khác nhau giữa groups, kiểm tra calibration theo class/domain/subgroup và bảo đảm mỗi bin có đủ mẫu.

## 9. Aleatoric và epistemic uncertainty

Hai nguồn bất định thường được phân biệt:

- **Aleatoric uncertainty:** bất định vốn có trong quan sát hoặc nhãn, ví dụ ảnh quá mờ, âm thanh lẫn tạp âm hoặc nhiều nhãn hợp lý.
- **Epistemic uncertainty:** bất định do mô hình chưa biết đủ, ví dụ vùng dữ liệu ít xuất hiện trong training hoặc domain mới.

Aleatoric uncertainty thường khó loại bỏ chỉ bằng thêm dữ liệu cùng chất lượng; cần cải thiện sensing, annotation hoặc chấp nhận ambiguity. Epistemic uncertainty có thể giảm khi thu thập thêm dữ liệu đại diện hoặc cải thiện model.

Confidence score đơn giản có thể không tách được hai loại uncertainty. Trong hệ thống reject, điều quan trọng là score phải dự báo được khả năng lỗi hoặc rủi ro tại operating point.

## 10. Ensemble và Monte Carlo dropout

Ensemble gồm nhiều models được huấn luyện với initialization/data subsets khác nhau. Sự phân tán giữa predictions có thể cung cấp tín hiệu epistemic uncertainty.

Với \(M\) models:
\[
\bar p(y\mid x)=\frac1M\sum_{m=1}^{M}p_m(y\mid x).
\]

Một chỉ số disagreement là variance của class probabilities giữa members. Có thể dùng predictive entropy của \(\bar p\) và expected member entropy để phân tích mutual information:
\[
I(Y,\Theta\mid x)=H(\bar p)-\frac1M\sum_{m=1}^{M}H(p_m).
\]

Ensemble thường tăng compute, storage và inference latency. Nếu dùng ensemble để tạo uncertainty score, vẫn cần đánh giá risk–coverage và chi phí tăng thêm.

Monte Carlo dropout giữ dropout active khi inference và lấy nhiều stochastic forward passes. Mean/variance predictions có thể làm uncertainty proxy. Số lần forward pass làm latency tăng; dropout behavior phải phù hợp với kiến trúc và training setup.

## 11. OOD detection và reject

Out-of-distribution (OOD) inputs khác phân phối training theo cách có thể làm model kém tin cậy. Ví dụ classifier train trên ảnh sản phẩm trong studio nhưng nhận ảnh chụp ngoài trời, ảnh lỗi camera hoặc loại sản phẩm chưa từng thấy.

Có thể kết hợp:
- Confidence/margin/entropy.
- Ensemble disagreement.
- Feature-space distance.
- Density/energy-based scores.
- Input quality checks và domain metadata.

OOD score không bảo đảm phát hiện mọi trường hợp ngoài phân phối. Input OOD vẫn có thể tạo softmax confidence cao. Cần đánh giá trên nhiều loại shift và báo cả false reject trên dữ liệu in-distribution.

## 12. Reject option và chi phí từ chối

Từ chối dự đoán có thể phát sinh:
- Chi phí human review.
- Độ trễ chờ kết quả.
- Chi phí chuyển tuyến đến chuyên gia.
- Chi phí yêu cầu người dùng gửi lại dữ liệu.
- Mất cơ hội phục vụ hoặc giao dịch.
- Rủi ro reviewer cũng có thể sai.
- Chi phí lưu trữ, audit và escalation.

Reject không phải miễn phí. Cần mô hình hóa chi phí của nhánh reject và chi phí của dự đoán sai được chấp nhận.

### 12.1. Expected cost đơn giản

Giả sử \(C_e\) là chi phí của dự đoán sai được chấp nhận, \(C_r\) là chi phí từ chối/review mỗi request và dự đoán đúng có chi phí lỗi bằng 0.

Expected cost trên mỗi request:
\[
\mathbb E[C]=P(\mathrm{accept,wrong})C_e+
P(\mathrm{reject})C_r.
\]

Dùng coverage \(C\) và selective risk \(R_{\mathrm{sel}}\):
\[
\mathbb E[C]=CR_{\mathrm{sel}}C_e+(1-C)C_r.
\]

Công thức giả định cost sai và cost reject cố định, không tính chi phí dự đoán đúng hoặc downstream reviewer errors. Với ứng dụng thực tế, cần mở rộng cost model theo loại quyết định.

### 12.2. Ví dụ

Giả sử coverage = 0.90, selective risk = 0.04, wrong accepted cost = 100 đơn vị và reject/review cost = 3 đơn vị.

\[
0.90(0.04)(100)+(1-0.90)(3)=3.9.
\]

Nếu tăng threshold làm coverage còn 0.75 và selective risk giảm còn 0.02:
\[
0.75(0.02)(100)+(1-0.75)(3)=2.25.
\]

Operating point thứ hai có coverage thấp hơn nhưng expected cost thấp hơn theo giả định. Nếu reject workload không thể xử lý hoặc review cost lớn hơn, kết luận có thể thay đổi.

## 13. Cost matrix cho phân loại nhiều lớp

Chi phí phụ thuộc cặp nhãn thật và hành động dự đoán. Gọi \(C(a,y)\) là chi phí khi chọn action \(a\) trong khi nhãn thật là \(y\). Với posterior probabilities \(p(y\mid x)\), expected cost:
\[
L(a\mid x)=\sum_y C(a,y)p(y\mid x).
\]

Reject là một action riêng với cost \(C_{\mathrm{reject}}(x)\). Chọn action có expected cost nhỏ nhất:
\[
a^*(x)=\arg\min_{a\in\mathcal Y\cup\{\bot\}}L(a\mid x).
\]

Cách này tổng quát hơn threshold trên max softmax vì mỗi loại lỗi có thể có hậu quả khác nhau. Bỏ sót lỗi nguy hiểm có thể đắt hơn đánh dấu nhầm một sản phẩm tốt.

### 13.1. Threshold từ chi phí với zero-one loss

Nếu mọi lỗi phân loại có cost \(C_e\), dự đoán đúng có cost 0 và reject có cost \(C_r\), thì chọn lớp có posterior lớn nhất \(p_{\max}\) có expected error cost:
\[
L_{\mathrm{accept}}=C_e(1-p_{\max}).
\]

Reject có cost \(L_{\mathrm{reject}}=C_r\). Chấp nhận khi:
\[
C_e(1-p_{\max})\le C_r
\Longleftrightarrow
p_{\max}\ge1-\frac{C_r}{C_e}.
\]

Ngưỡng này có ý nghĩa xác suất khi posterior được calibration phù hợp với deployment distribution và chi phí được mô hình hóa đúng. Nếu \(C_r\ge C_e\), reject không có lợi theo mô hình cost đơn giản này; trong ứng dụng thực tế vẫn cần xem các chi phí khác.

### 13.2. Chi phí review có sai số

Nếu reviewer có xác suất sai \(e_h(x)\) và mỗi sai sót sau review có cost \(C_h\), expected review cost có thể mô hình hóa:
\[
C_r(x)=C_{\mathrm{review}}+e_h(x)C_h+C_{\mathrm{delay}}(x).
\]

Nếu reviewer có thể escalation tiếp, thêm cost của bước đó. Không giả định human review luôn đúng hoặc miễn phí.

## 14. Chọn threshold theo mục tiêu vận hành

**Risk-constrained:** tối đa coverage với selective risk không vượt giới hạn:
\[
\max_\tau C(\tau)
\quad\text{s.t.}\quad
R_{\mathrm{sel}}(\tau)\le r_{\max}.
\]

**Coverage-constrained:** tối thiểu selective risk khi phải phục vụ ít nhất một tỷ lệ:
\[
\min_\tau R_{\mathrm{sel}}(\tau)
\quad\text{s.t.}\quad
C(\tau)\ge c_{\min}.
\]

**Cost-sensitive:** chọn threshold làm nhỏ nhất expected cost:
\[
\tau^*=\arg\min_\tau\widehat{\mathbb E[C]}(\tau).
\]

Cần chọn mục tiêu trước khi xem test results. Threshold được fit trên validation set và chỉ đánh giá cuối cùng trên test set độc lập.

## 15. Chọn threshold theo capacity của human review

Nếu đội review chỉ xử lý được \(K\) requests mỗi ngày và có \(N\) requests/ngày, reject rate không thể vượt:
\[
1-C\le\frac{K}{N}.
\]

Tương đương:
\[
C\ge1-\frac{K}{N}.
\]

Đây là coverage constraint từ capacity. Capacity thực tế có thể thay đổi theo độ phức tạp của cases; một case khó mất nhiều phút hơn case đơn giản. Khi đó cần tính review workload bằng expected handling time, không chỉ đếm requests.

## 16. Tối ưu threshold trên validation

1. Huấn luyện model trên train.
2. Fit calibration trên validation calibration split nếu cần.
3. Tính scores, predictions và labels trên validation decision split.
4. Quét threshold hoặc duyệt các score breakpoints.
5. Tính coverage, selective risk, expected cost và review volume.
6. Chọn threshold theo objective/constraints đã xác định.
7. Khóa threshold và đánh giá một lần trên test.
8. Theo dõi lại sau deployment vì distribution có thể đổi.

Nếu validation nhỏ, threshold tối ưu có thể không ổn định. Dùng bootstrap/confidence intervals hoặc chọn threshold có safety margin thay vì bám sát một điểm ước lượng.

## 17. PyTorch: selective prediction metrics

Đoạn mã giả định classifier trả logits shape [N, K], labels là class indices và confidence score càng cao càng đáng tin:

~~~python
import torch
import torch.nn.functional as F

@torch.no_grad()
def selective_metrics(logits, targets, threshold):
    probs = F.softmax(logits, dim=-1)
    confidence, predictions = probs.max(dim=-1)
    accepted = confidence >= threshold

    coverage = accepted.float().mean().item()
    accepted_count = int(accepted.sum().item())
    rejected_count = int((~accepted).sum().item())

    if accepted_count == 0:
        selective_risk = None
        selective_accuracy = None
    else:
        errors = predictions[accepted].ne(targets[accepted])
        selective_risk = errors.float().mean().item()
        selective_accuracy = 1.0 - selective_risk

    return {
        "coverage": coverage,
        "reject_rate": 1.0 - coverage,
        "accepted_count": accepted_count,
        "rejected_count": rejected_count,
        "selective_risk": selective_risk,
        "selective_accuracy": selective_accuracy,
    }
~~~

Hàm trả None cho selective risk/accuracy nếu không có sample nào được chấp nhận. Không gán risk bằng 0 trong trường hợp này vì không có dự đoán nào được kiểm chứng.

## 18. PyTorch: risk–coverage curve

~~~python
@torch.no_grad()
def risk_coverage_curve(logits, targets):
    probs = F.softmax(logits, dim=-1)
    confidence, predictions = probs.max(dim=-1)
    errors = predictions.ne(targets).float()

    order = torch.argsort(confidence, descending=True)
    sorted_errors = errors[order]
    n = targets.numel()

    cumulative_errors = torch.cumsum(sorted_errors, dim=0)
    counts = torch.arange(
        1, n + 1, device=targets.device, dtype=confidence.dtype
    )
    coverage = counts / n
    risk = cumulative_errors / counts

    return coverage, risk
~~~

Code tạo một operating point sau khi chấp nhận từng prefix theo confidence giảm dần. Nếu tied confidence scores, prefix có thể tách samples cùng score; để phản ánh policy threshold thực tế, nên gom ties thành một điểm hoặc tính curve theo unique thresholds.

### 18.1. Tính AURC dạng rời rạc

~~~python
def aurc_from_curve(coverage, risk):
    if coverage.numel() == 0:
        raise ValueError("Curve rong")
    if coverage.numel() == 1:
        return risk[0].item() * coverage[0].item()

    delta = torch.diff(
        torch.cat([coverage.new_zeros(1), coverage])
    )
    return torch.sum(risk * delta).item()
~~~

Đây là xấp xỉ theo các prefix points. Khi so sánh giữa codebases, dùng cùng quy ước tích phân, tie handling và điểm coverage đầu tiên. AURC không nên so trực tiếp nếu một implementation thêm điểm coverage 0 hoặc dùng interpolation khác.

## 19. PyTorch: chọn threshold theo expected cost

~~~python
@torch.no_grad()
def choose_threshold(
    logits, targets, thresholds,
    error_cost, reject_cost
):
    best = None

    for threshold in thresholds:
        metrics = selective_metrics(
            logits, targets, float(threshold)
        )
        risk = metrics["selective_risk"]

        if risk is None:
            expected_cost = reject_cost
        else:
            expected_cost = (
                metrics["coverage"] * risk * error_cost
                + metrics["reject_rate"] * reject_cost
            )

        candidate = {
            "threshold": float(threshold),
            "expected_cost": float(expected_cost),
            **metrics,
        }
        if best is None or expected_cost < best["expected_cost"]:
            best = candidate

    return best
~~~

Hàm giả định wrong accepted prediction có cùng cost, reject có cùng cost và correct accepted prediction có cost 0. Với cost matrix nhiều lớp hoặc review outcome khác nhau, hãy tính expected cost theo từng sample/action thay vì dùng công thức scalar.

## 20. Calibration split và threshold split

Khi fit temperature và threshold trên cùng một validation set nhỏ, hai bước có thể overfit cùng noise. Có thể:
- Dùng calibration split để fit temperature.
- Dùng decision/threshold split để chọn reject threshold.
- Dùng test set cuối để đánh giá độc lập.

Nếu dữ liệu ít, dùng cross-validation hoặc out-of-fold predictions để giảm lãng phí dữ liệu, nhưng vẫn giữ nguyên nguyên tắc không chọn threshold trên test.

## 21. Selective risk với nhiều loại lỗi

Zero-one risk có thể không đủ. Với cost matrix \(C(\hat y,y)\), selective cost trên accepted set:
\[
R_{\mathrm{sel}}^C=
\frac{\sum_i g(x_i)C(\hat y_i,y_i)}
{\sum_i g(x_i)}.
\]

Expected system cost còn cộng reject cost:
\[
\widehat{\mathbb E[C]}=
\frac1N\left[
\sum_i g(x_i)C(\hat y_i,y_i)
+\sum_i(1-g(x_i))C_{\mathrm{reject}}(x_i)
\right].
\]

Nếu human review tạo ra nhãn cuối, cost model có thể tính cả xác suất reviewer đúng/sai và thời gian xử lý. Khi so sánh policy, dùng cùng cost assumptions và sensitivity analysis.

## 22. Coverage và risk theo class

Một hệ thống có thể chấp nhận nhiều mẫu của class phổ biến nhưng reject phần lớn class hiếm. Báo:
- Coverage theo class.
- Selective recall/precision theo class.
- Confusion matrix trên accepted samples.
- Reject rate theo class thật và predicted class.
- Expected cost theo class.

Class thật chỉ biết sau annotation; khi chạy production, routing policy chỉ được dùng features có sẵn tại thời điểm quyết định, không được dùng ground-truth label để chọn reject.

## 23. Coverage và risk theo subgroup

Chọn subgroup theo đặc tính có liên quan và được phép sử dụng: thiết bị, môi trường thu thập, ngôn ngữ, nguồn dữ liệu, điều kiện ánh sáng hoặc nhóm vận hành. Báo coverage/risk theo từng nhóm, cùng sample counts và uncertainty intervals.

Một policy có thể giảm overall risk bằng cách reject nhiều hơn ở subgroup có dữ liệu khó. Nếu không báo coverage theo nhóm, hệ thống có thể tạo ra mức phục vụ không công bằng hoặc loại bỏ một nhóm khỏi automation.

Không tối ưu coverage parity một cách máy móc nếu cost of errors khác nhau; cần nêu mục tiêu fairness, rủi ro và quy tắc nghiệp vụ cụ thể.

## 24. Distribution shift và drift

Coverage/risk đo trên validation chỉ có ý nghĩa nếu deployment distribution đủ gần với dữ liệu đánh giá. Khi camera, thiết bị, ngôn ngữ, user behavior hoặc class prevalence thay đổi:
- Confidence distribution có thể đổi.
- Calibration có thể suy giảm.
- OOD rate có thể tăng.
- Threshold cũ có thể reject quá nhiều hoặc chấp nhận quá nhiều lỗi.

Monitoring cần theo dõi score distribution, coverage, reject reasons, review outcomes và delayed labels. Khi có nhãn thật, tính lại selective risk; không dùng confidence distribution thay cho error labels.

## 25. Reject reason và routing policy

Không phải mọi trường hợp reject đều cần cùng một hành động. Có thể phân loại nguyên nhân:
- Low confidence: chuyển human review.
- OOD/unsupported domain: yêu cầu dữ liệu khác hoặc chuyển model chuyên biệt.
- Input quality thấp: yêu cầu chụp/ghi âm lại.
- Modality missing: dùng fallback model đã được kiểm định.
- High-risk class: yêu cầu hai bước xác nhận.

Lưu reason codes giúp tính cost, workload và failure modes theo nhánh. Không ghi reason nhạy cảm vượt quá mục đích vận hành và chính sách dữ liệu.

## 26. Human-in-the-loop: đo chất lượng toàn hệ thống

Khi reject chuyển cho người, cần đo:
- Human review accuracy và disagreement.
- Review latency p50/p95.
- Average handling time.
- Queue backlog và SLA.
- Escalation rate.
- Chi phí mỗi case.
- Tỷ lệ reviewer cần thêm thông tin.

Chất lượng cuối cùng là kết quả của cả nhánh tự động và nhánh review. Không báo model selective accuracy như thể đó là accuracy toàn hệ thống.
## 27. Selective prediction trong regression

Với regression, confidence có thể được xây dựng từ prediction interval hoặc uncertainty estimate. Ví dụ model dự đoán mean \(\mu(x)\) và standard deviation \(\sigma(x)\). Có thể reject nếu uncertainty quá cao:
\[
g_\tau(x)=\mathbb 1[\sigma(x)\le\tau].
\]

Selective risk có thể dùng MAE/RMSE trên accepted samples:
\[
R_{\mathrm{sel}}^{\mathrm{MAE}}=
\frac{\sum_i g(x_i)|\hat y_i-y_i|}
{\sum_i g(x_i)}.
\]

Nếu model dự đoán interval \([L(x),U(x)]\), có thể dùng interval width làm uncertainty proxy; interval rộng thường biểu thị prediction kém chính xác hơn nhưng cần kiểm tra empirical coverage của interval. Prediction interval calibration và selective coverage là hai khái niệm khác nhau.

## 28. Selective prediction cho detection và segmentation

Với object detection, có thể reject toàn ảnh, từng detection hoặc cả request. Cần xác định đơn vị coverage:
- Tỷ lệ ảnh được chấp nhận.
- Tỷ lệ detection được chấp nhận.
- Tỷ lệ request có ít nhất một detection bị reject.

Với segmentation, có thể abstain ở mức pixel/region hoặc toàn ảnh. Báo coverage theo pixel và risk trên accepted pixels; đồng thời báo tỷ lệ ảnh cần human review. Không trộn coverage theo ảnh với risk theo pixel trong cùng một con số mà không nêu định nghĩa.

## 29. Reliability diagrams và confidence bins

Để kiểm tra confidence, chia predictions theo bins và so sánh:
- Mean confidence.
- Empirical accuracy.
- Sample count.
- Selective error trong từng bin.

Nếu bin confidence cao vẫn có error rate cao, threshold dựa trên max probability có thể chấp nhận nhầm. Với class imbalance, cần xem per-class reliability và không chỉ aggregate bins.

## 30. Confidence intervals cho risk và coverage

Coverage là tỷ lệ nhị thức trên samples; selective risk cũng là tỷ lệ lỗi trên accepted samples với zero-one loss. Cần báo confidence intervals, đặc biệt khi coverage thấp khiến accepted sample count nhỏ.

Ví dụ coverage 10% trên test set 100 samples chỉ có 10 accepted predictions; selective accuracy 100% trên 10 samples không đủ chứng minh lỗi thực tế bằng 0. Dùng Wilson interval, exact binomial interval hoặc bootstrap phù hợp với sampling design.

Khi so sánh hai models trên cùng examples, paired bootstrap cho risk–coverage metrics có thể tận dụng tính paired và phản ánh biến thiên theo sample. Nếu có clusters theo user/product/session, bootstrap theo cluster thay vì giả định mọi rows độc lập.

## 31. Ví dụ tổng hợp: hệ thống kiểm tra lỗi

Giả sử có 10.000 ảnh sản phẩm. Một classifier có confidence score và được đánh giá trên test set độc lập. Bảng sau minh họa ba operating points:

| Policy | Coverage | Accepted errors | Selective risk | Rejects |
|---|---:|---:|---:|---:|
| P1 | 95% | 475 / 9.500 | 5.0% | 500 |
| P2 | 85% | 255 / 8.500 | 3.0% | 1.500 |
| P3 | 70% | 105 / 7.000 | 1.5% | 3.000 |

Giả sử wrong accepted cost là 80 đơn vị và reject/review cost là 4 đơn vị:
- P1: \(0.95(0.05)(80)+0.05(4)=4.0\) đơn vị/request.
- P2: \(0.85(0.03)(80)+0.15(4)=2.64\) đơn vị/request.
- P3: \(0.70(0.015)(80)+0.30(4)=2.04\) đơn vị/request.

P3 có expected cost thấp nhất trong ba policy theo giả định này, nhưng cần review 3.000 ảnh. Nếu nhóm review chỉ có capacity 1.800 ảnh trong cùng kỳ, P3 không khả thi; P2 hoặc một routing/cascade policy có thể phù hợp hơn.

### 31.1. Capacity constraint

Nếu review capacity tối đa là 1.800/10.000 requests, reject rate phải không vượt 18%, tức coverage tối thiểu 82%. P3 có coverage 70% nên vi phạm constraint. P2 có coverage 85% nên đáp ứng constraint này.

### 31.2. Không tối ưu trên test

Bảng trên là ví dụ giải thích. Trong thí nghiệm thật, threshold phải được chọn trên validation; test chỉ dùng để ước lượng hiệu năng cuối. Nếu chọn P2 sau khi nhìn test table, test set đã bị dùng cho model selection và kết quả cuối có thể lạc quan.

## 32. So sánh hai selection scores

Giả sử model cung cấp maximum softmax probability và ensemble disagreement. Để so sánh:
1. Tính hai scores trên cùng validation/test examples.
2. Định nghĩa chiều score nhất quán (cao hơn đáng tin hơn).
3. Vẽ risk–coverage curves.
4. So AURC và risk tại các coverage targets nghiệp vụ.
5. So expected cost sau khi chọn threshold trên validation.
6. So latency và memory overhead của việc tạo score.

Một score có AURC thấp hơn có thể vẫn không phù hợp nếu ở coverage mục tiêu 95% risk cao hơn hoặc chi phí inference vượt SLA.

## 33. Monitoring sau triển khai

Dashboard reliability nên theo dõi:
- Request count và coverage.
- Reject rate theo reason.
- Selective risk khi labels đã về.
- Coverage/risk theo class và subgroup.
- Confidence/uncertainty distributions.
- OOD/input-quality indicators.
- Human review queue, latency và cost.
- Threshold version, model version và calibration version.

Thiết lập cảnh báo cho coverage tụt bất thường, reject queue quá tải, review disagreement tăng hoặc selective risk vượt giới hạn. Khi labels đến trễ, phân biệt metric real-time proxy với metric quality đã xác nhận bằng ground truth.

## 34. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ báo selective accuracy | Che giấu tỷ lệ bị reject | Báo coverage và reject rate cùng risk |
| Chỉ tối ưu coverage | Chấp nhận quá nhiều dự đoán sai | Đặt risk/cost constraints |
| Chỉ tối ưu selective risk | Có thể reject gần hết dữ liệu | Đặt coverage floor/capacity |
| Dùng softmax như xác suất đúng | Threshold thiếu tin cậy | Calibration và reliability checks |
| Chọn threshold trên test | Test leakage/model selection bias | Chọn trên validation |
| Dùng một cost cho mọi lỗi | Bỏ qua mức độ nghiêm trọng | Cost matrix theo decision/outcome |
| Giả định human review miễn phí và đúng tuyệt đối | Ước lượng cost thấp | Đo review error, latency và handling time |
| Dùng một mask/score không phù hợp task | Coverage/risk không đúng đơn vị | Định nghĩa sample/request/pixel rõ ràng |
| Bỏ qua class/subgroup coverage | Nhóm hiếm bị reject quá nhiều | Báo per-class/per-group metrics |
| Không kiểm tra distribution shift | Threshold cũ suy giảm | Monitoring và revalidation |
| AURC khác quy ước | So sánh sai giữa implementations | Chuẩn hóa integration/tie convention |
| Không báo accepted sample count | Risk estimate thiếu bối cảnh | Báo counts và confidence intervals |
## 35. Quy trình thiết kế reject policy

1. **Xác định đơn vị quyết định:** sample, request, ảnh, detection, pixel hay phiên.
2. **Định nghĩa loss/cost:** lỗi nào nguy hiểm, reject dẫn đến review hay yêu cầu input mới.
3. **Chọn selection score:** confidence, margin, entropy, ensemble disagreement hoặc OOD score.
4. **Kiểm tra calibration/ranking:** score có dự báo lỗi và xếp hạng samples đáng tin không.
5. **Xây baseline:** model không reject và các selective policies đơn giản.
6. **Tạo risk–coverage curve:** so sánh toàn bộ trade-off và AURC.
7. **Chọn objective:** risk-constrained, coverage-constrained hoặc expected-cost minimization.
8. **Chọn threshold trên validation:** có capacity constraint và confidence intervals.
9. **Đánh giá test:** khóa model, calibrator, score và threshold trước khi mở test.
10. **Kiểm tra subgroup/OOD:** coverage, risk, calibration và reject reasons.
11. **Đo nhánh review:** quality, latency, queue capacity và cost.
12. **Pilot/monitor:** theo dõi coverage, selective risk, expected cost và drift.
13. **Revalidate:** cập nhật threshold/calibrator khi distribution hoặc cost assumptions thay đổi.

## 36. Bài tập thực hành

### Bài A — Coverage và selective risk

Một classifier nhận 2.000 requests, chấp nhận 1.600. Trong số accepted, có 48 dự đoán sai.

1. Tính coverage và reject rate.
2. Tính selective risk và selective accuracy.
3. Vì sao không thể chỉ báo selective accuracy?

### Bài B — Risk–coverage trade-off

Ba policy có:

| Policy | Coverage | Selective risk |
|---|---:|---:|
| A | 0.95 | 0.08 |
| B | 0.85 | 0.04 |
| C | 0.60 | 0.015 |

1. Policy nào có selective risk thấp nhất?
2. Policy nào phục vụ được nhiều requests nhất?
3. Nếu yêu cầu coverage tối thiểu 80%, policy nào có thể được chọn?

### Bài C — Expected reject cost

Một policy có coverage 0.8, selective risk 0.025, wrong accepted cost 200 đơn vị và reject cost 5 đơn vị.

1. Tính expected cost trên mỗi request theo mô hình đơn giản.
2. Nếu reject cost tăng lên 20 đơn vị, expected cost thay đổi thế nào?
3. Vì sao cần tính capacity của reviewer?

### Bài D — Threshold từ cost

Với zero-one loss, wrong accepted cost là 100 và reject cost là 15. Posterior probabilities đã calibration.

1. Tính threshold của maximum posterior để chấp nhận.
2. Một sample có max posterior 0.80 nên accept hay reject?
3. Nếu reject cost tăng lên 40, threshold mới là bao nhiêu?

### Bài E — Calibration

Trong một confidence bin có 200 predictions, mean confidence là 0.9 nhưng empirical accuracy là 0.78.

1. Bin này overconfident hay underconfident?
2. Độ lệch tuyệt đối của bin trong ECE là bao nhiêu?
3. Vì sao cần xem sample count và các bins khác?

### Bài F — Human review cost

Một hệ thống phân loại ảnh có hai đường: tự động accept hoặc chuyển human review. Review có accuracy 96%, cost 8 đơn vị/case; lỗi tự động có cost 120 đơn vị.

1. Vì sao không thể coi reject cost chỉ là 8?
2. Nêu cách đưa reviewer error vào expected cost.
3. Nêu thêm hai chi phí vận hành cần đo.

### Bài G — Subgroup coverage

Model đạt coverage 90% toàn tập. Group A có coverage 96%, group B có coverage 62%.

1. Vì sao aggregate coverage có thể gây hiểu nhầm?
2. Cần báo những metric nào theo group?
3. Nêu hai cách kiểm tra nguyên nhân chênh lệch.

### Bài H — Chọn policy theo constraint

Ba policy có:

| Policy | Coverage | Selective risk | Expected cost |
|---|---:|---:|---:|
| A | 0.95 | 0.06 | 5.90 |
| B | 0.85 | 0.03 | 3.15 |
| C | 0.70 | 0.015 | 2.64 |

Yêu cầu coverage ít nhất 80% và expected cost thấp nhất.

1. Policy nào khả thi?
2. Policy nào được chọn?
3. Nếu coverage floor giảm còn 65%, quyết định thay đổi thế nào?

## 37. Tự đối chiếu

**Bài A:** Coverage \(=1600/2000=0.8=80\%\); reject rate \(=20\%\). Selective risk \(=48/1600=0.03=3\%\); selective accuracy \(=97\%\). Chỉ báo 97% che giấu việc 20% requests đã bị reject.

**Bài B:** C có selective risk thấp nhất (1.5%); A có coverage cao nhất (95%). Nếu coverage tối thiểu 80%, A và B khả thi; C không khả thi. Nếu mục tiêu là risk thấp nhất trong nhóm khả thi thì chọn B.

**Bài C:** Expected cost \(=0.8(0.025)(200)+0.2(5)=4+1=5\) đơn vị/request. Khi reject cost là 20, expected cost \(=4+0.2(20)=8\). Reviewer capacity quyết định policy có thể xử lý lượng reject thực tế hay không; queue backlog làm tăng latency và chi phí.

**Bài D:** Threshold \(=1-C_r/C_e=1-15/100=0.85\). Max posterior 0.80 thấp hơn 0.85 nên reject. Khi reject cost là 40, threshold \(=1-40/100=0.60\).

**Bài E:** Model overconfident vì confidence 90% cao hơn accuracy 78%. Absolute gap là 0.12. ECE cộng weighted gaps của mọi bins; sample count quyết định trọng số và uncertainty của estimate, các bins khác có thể có sai lệch theo chiều ngược lại.

**Bài F:** Review có thể sai 4% và còn có latency/handling cost. Có thể tính \(C_r=8+0.04C_h+C_{\mathrm{delay}}\), trong đó \(C_h\) là cost của reviewer error. Đo thêm review time, queue backlog, escalation hoặc rework cost.

**Bài G:** Aggregate 90% có thể bị Group A chiếm số lượng lớn, che giấu Group B chỉ được tự động phục vụ 62%. Báo coverage, selective risk, class metrics, calibration, reject reasons và sample counts theo group. Kiểm tra input quality/missingness, domain shift, score calibration và label distribution.

**Bài H:** A và B thỏa coverage floor 80%; C không thỏa. Trong nhóm khả thi, B có expected cost 3.15 thấp hơn A 5.90 nên chọn B. Nếu coverage floor là 65%, C trở nên khả thi và có expected cost thấp nhất 2.64, nên chọn C nếu không có constraint capacity khác.

## 38. Ghi nhớ

- Selective prediction cho phép hệ thống chấp nhận hoặc từ chối từng dự đoán.
- Coverage là tỷ lệ được chấp nhận; selective risk là loss có điều kiện trên accepted set.
- Selective accuracy phải luôn được đọc cùng coverage, reject rate và accepted sample count.
- Risk–coverage curve và AURC đánh giá trade-off trên nhiều operating points.
- Confidence score cần được kiểm tra khả năng xếp hạng lỗi; softmax không mặc nhiên là xác suất đúng đã calibration.
- Calibration giúp threshold có ý nghĩa xác suất hơn trên phân phối đánh giá phù hợp.
- Expected cost phải tính cả lỗi được chấp nhận, reject/review, reviewer errors và delay.
- Threshold có thể chọn theo risk constraint, coverage/capacity constraint hoặc expected-cost minimization.
- Đánh giá cần theo class, subgroup, OOD conditions và distribution shift.
- Human review là một nhánh của hệ thống và cần đo accuracy, latency, capacity và cost.
- Chọn threshold trên validation, khóa policy trước test và monitoring lại sau deployment.

Một reject policy đáng tin cậy không chỉ làm giảm sai số trên phần dữ liệu được chấp nhận. Nó phải giữ coverage đủ dùng, kiểm soát chi phí từ chối, đáp ứng năng lực review và duy trì chất lượng giữa các nhóm dữ liệu. Risk–coverage curve cho thấy trade-off, còn expected-cost analysis biến trade-off đó thành quyết định vận hành có thể kiểm chứng.




