# Kiểm tra độ bền trước adversarial perturbation ở mức khái niệm và thực nghiệm

Một mô hình có accuracy cao trên dữ liệu kiểm thử thông thường vẫn có thể thay đổi dự đoán khi input bị biến đổi rất nhỏ nhưng có chủ đích. Trong adversarial machine learning, người đánh giá xây dựng các perturbations nằm trong một threat model xác định để kiểm tra xem mô hình có giữ được dự đoán hoặc hành vi mong muốn hay không. Mục tiêu của kiểm tra là đo giới hạn của mô hình trong điều kiện tấn công được mô tả rõ, tìm failure modes và đánh giá liệu biện pháp huấn luyện/phòng vệ có cải thiện độ bền thực sự.

Không tồn tại một con số “robustness” độc lập với threat model. Kết quả phụ thuộc vào mục tiêu attacker, thông tin attacker có, modality, cách đo khoảng cách perturbation, ngân sách thay đổi, attack algorithm và evaluation protocol. Một báo cáo chỉ nêu “đã test adversarial examples” mà không ghi các yếu tố này không đủ để tái lập hoặc so sánh.

Bài học thuộc chương **Độ tin cậy mô hình** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này trình bày adversarial robustness từ khái niệm đến thực nghiệm: xác định threat model, xây dựng perturbations, đánh giá empirical robustness, huấn luyện tăng độ bền và báo cáo giới hạn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích adversarial perturbation và phân biệt với noise ngẫu nhiên hoặc corruption tự nhiên.
2. Xây dựng threat model gồm attacker goal, knowledge, capability và perturbation budget.
3. Phân biệt targeted/untargeted attacks, white-box/black-box và test-time evasion.
4. Diễn giải các ràng buộc $L_0$, $L_2$ và $L_\infty$ cùng đơn vị đo.
5. Hiểu cơ chế của FGSM, PGD và các biến thể đánh giá.
6. Tính clean accuracy, robust accuracy, attack success rate và robustness curves.
7. Thiết kế evaluation nhiều budgets, restarts và attack families để giảm nguy cơ đánh giá thiếu.
8. Giải thích adversarial training và trade-off giữa clean performance với robustness.
9. Phân biệt empirical robustness với certified robustness.
10. Nhận biết gradient masking, label leakage, preprocessing mismatch và các lỗi báo cáo thường gặp.

## 2. Adversarial perturbation là gì?

Cho classifier:

$$
f_\theta:\mathcal X\rightarrow\mathbb R^C,
\qquad
\hat y(x)=\arg\max_{c}f_\theta(x)_c,
$$

trong đó $f_\theta(x)$ là logits cho $C$ classes.

Với input $x$ có nhãn thật $y$, adversarial perturbation là một thay đổi $\delta$ được chọn có chủ đích để làm mô hình mắc lỗi hoặc tạo một dự đoán mục tiêu:

$$
x_{\mathrm{adv}}=x+\delta.
$$

Perturbation thường bị giới hạn trong một tập cho phép $\Delta(x)$:

$$
\delta\in\Delta(x).
$$

Trong image classification, $\Delta(x)$ có thể là một quả cầu $L_\infty$ hoặc $L_2$ quanh ảnh gốc, kết hợp ràng buộc pixel hợp lệ. Với text, perturbation có thể là thay thế từ hoặc chèn/xóa token có kiểm soát; không thể mặc định dùng pixel norm cho chuỗi token.

### 2.1. Adversarial khác noise ngẫu nhiên

Noise ngẫu nhiên thường được lấy từ một phân phối định trước, ví dụ Gaussian noise hoặc sensor noise. Adversarial perturbation được tối ưu hoặc lựa chọn dựa trên phản ứng của model, nhằm làm giảm performance theo mục tiêu attacker.

Một perturbation có thể nhỏ theo metric đã chọn nhưng vẫn gây thay đổi dự đoán. Tuy nhiên, “nhỏ” về norm không đồng nghĩa “không thể nhận biết” hoặc “không đổi semantics” trong mọi modality. Đặc biệt với text/audio/time series, cần định nghĩa ràng buộc có ý nghĩa theo miền dữ liệu.

### 2.2. Evasion attack

Evasion attack tác động vào input tại thời điểm inference. Model đã được train; attacker thay đổi sample để làm thay đổi output. Bài học này tập trung chủ yếu vào dạng test-time perturbation này.

### 2.3. Các dạng tấn công khác

- **Poisoning:** làm thay đổi dữ liệu training để tác động tới model được huấn luyện.
- **Backdoor:** cài một trigger khiến model phản ứng đặc biệt khi trigger xuất hiện.
- **Model extraction/inversion:** các mục tiêu khai thác model hoặc thông tin dữ liệu, không đồng nghĩa với input perturbation.

Các nhóm này có threat models và biện pháp đánh giá riêng; không nên gộp tất cả thành một metric adversarial robustness.

## 3. Threat model: điều kiện để kết quả có ý nghĩa

Trước khi chạy attack, cần viết threat model bằng các giả định có thể kiểm tra.

### 3.1. Attacker goal

**Untargeted attack:** làm model dự đoán sai bất kỳ class nào:

$$
\hat y(x_{\mathrm{adv}})\ne y.
$$

**Targeted attack:** làm model dự đoán một class mục tiêu $y_{\mathrm{target}}$:

$$
\hat y(x_{\mathrm{adv}})=y_{\mathrm{target}},
\qquad y_{\mathrm{target}}\ne y.
$$

Targeted success là điều kiện chặt hơn và cần ghi rõ cách chọn target class.

### 3.2. Attacker knowledge

- **White-box:** attacker biết architecture, parameters và preprocessing; có thể tính gradients.
- **Black-box:** attacker chỉ quan sát outputs hoặc scores, không trực tiếp truy cập gradients/weights.
- **Gray-box:** attacker biết một phần model hoặc có surrogate model.

White-box evaluation thường là bước quan trọng để stress-test model. Black-box transfer attacks kiểm tra khả năng perturbation được tạo trên surrogate model chuyển sang model đích.

### 3.3. Attacker capability

Ghi rõ attacker có thể:

- Thay đổi input digital trước inference hay chỉ tác động qua môi trường vật lý.
- Biết input bounds, normalization và preprocessing hay không.
- Truy cập logits, probabilities, labels hoặc chỉ nhận quyết định.
- Gửi một hay nhiều queries.
- Tạo perturbation riêng cho từng input hay phải dùng một perturbation chung.
- Tấn công một sample, một class hoặc toàn bộ deployment stream.

### 3.4. Perturbation budget

Budget mô tả mức thay đổi cho phép. Cần ghi norm, epsilon, đơn vị input, pixel/value bounds và mọi ràng buộc semantic/domain-specific. Epsilon 8 trên pixel scale $[0,255]$ khác epsilon $8/255$ trên scale $[0,1]$.

### 3.5. Evaluation target

Nêu model nào được đánh giá: checkpoint cố định, ensemble, pipeline đầy đủ hay cả preprocessing/postprocessing. Attack phải được xây dựng trên đúng function mà deployment gọi. Nếu model nhận normalized input, attack và norm cần được định nghĩa rõ trên raw input hay normalized space.

### 3.6. Threat model template

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Task/model | Model nào và output nào được đánh giá? |
| Attacker goal | Untargeted hay targeted? |
| Knowledge | White-box, gray-box hay black-box? |
| Access | Logits, probabilities, labels hay query-only? |
| Capability | Digital, physical, per-sample hay universal? |
| Constraint | Norm, epsilon, semantic/domain constraints? |
| Input domain | Range, units, preprocessing và valid values? |
| Success | Sai class, target class hay task-specific failure? |

## 4. Norms và cách hiểu perturbation budget

Với perturbation vector $\delta\in\mathbb R^d$, ba norm phổ biến là:

### 4.1. $L_0$: số chiều bị thay đổi

$$
\|\delta\|_0=
\left|\{i:\delta_i\ne0\}\right|.
$$

$L_0$ đếm số coordinates khác 0. Đây không phải norm theo nghĩa toán học nghiêm ngặt, nhưng được gọi phổ biến là $L_0$ measure. Với ảnh, nó đo số pixel/channel values bị thay đổi; với feature vectors, số features bị can thiệp.

### 4.2. $L_2$: độ lớn Euclidean

$$
\|\delta\|_2=
\sqrt{\sum_{i=1}^{d}\delta_i^2}.
$$

$L_2$ giới hạn tổng năng lượng thay đổi. Một số lượng lớn coordinates có thể thay đổi nhẹ trong khi tổng Euclidean norm vẫn bị giới hạn.

### 4.3. $L_\infty$: thay đổi lớn nhất trên một coordinate

$$
\|\delta\|_\infty=
\max_i|\delta_i|.
$$

$L_\infty$ giới hạn mức thay đổi tối đa của từng coordinate. Với ảnh chuẩn hóa về $[0,1]$, $\epsilon=8/255\approx0,0314$ cho phép mỗi channel value thay đổi tối đa khoảng 0,0314.

### 4.4. Norm không biểu diễn đầy đủ perceptual similarity

Hai perturbations có cùng $L_2$ norm có thể trông rất khác nhau; $L_\infty$ nhỏ không bảo đảm mọi thay đổi vô hình; $L_0$ nhỏ có thể thay đổi một pixel/feature rất quan trọng. Vì vậy, norm là một phần của threat model, không phải thước đo phổ quát cho “mức độ vô hại”.

### 4.5. Pixel bounds và projection

Với ảnh raw $x\in[0,1]^d$, adversarial image cần giữ trong valid range:

$$
x_{\mathrm{adv}}=
\operatorname{clip}(x+\delta,0,1).
$$

Đồng thời phải nằm trong perturbation set. Với $L_\infty$:

$$
x_{\mathrm{adv}}\in
[x-\epsilon,x+\epsilon]\cap[0,1]^d.
$$

Projection về intersection này phải được áp dụng sau mỗi bước iterative attack.

### 4.6. Đơn vị và normalization

Nếu input pipeline chuẩn hóa:

$$
x_{\mathrm{norm},c}=
\frac{x_{\mathrm{raw},c}-\mu_c}{\sigma_c},
$$

thì perturbation $\epsilon$ định nghĩa trên raw pixel scale sẽ tương ứng $\epsilon/\sigma_c$ trên normalized channel. Một con số epsilon không có ý nghĩa nếu không nói rõ không gian đo. Cách dễ kiểm soát là xây attack trên raw input hợp lệ, sau đó đưa adversarial input qua đúng preprocessing của model.

## 5. Hàm mục tiêu của attack

Với classifier và cross-entropy loss $\mathcal L(f_\theta(x),y)$, một untargeted attack thường tìm input làm loss của nhãn thật tăng:

$$
\max_{\delta\in\Delta(x)}
\mathcal L(f_\theta(x+\delta),y).
$$

Targeted attack thường tìm input làm loss theo target label giảm:

$$
\min_{\delta\in\Delta(x)}
\mathcal L(f_\theta(x+\delta),y_{\mathrm{target}}).
$$

Đây là cách mô tả phổ biến cho classification. Với detection, segmentation, speech recognition hoặc control, cần chọn objective phù hợp task, ví dụ làm sai localization, thay đổi transcript hoặc gây lỗi điều khiển. Attack objective phải khớp tiêu chí success; loss tăng không tự động đồng nghĩa attack thành công.

### 5.1. Logits, probabilities và loss

Cross-entropy thường được tính trực tiếp từ logits để ổn định số. Nếu model trả logits $z$, dùng:

$$
\mathcal L_{\mathrm{CE}}(z,y)=
-\log\operatorname{softmax}(z)_y.
$$

Không áp dụng softmax trước một loss function đã nhận logits, trừ khi API được thiết kế rõ cho probabilities.

### 5.2. Attack objective và metric evaluation khác nhau

Attack có thể tối ưu cross-entropy, margin loss hoặc objective khác; evaluation success vẫn phải đo theo model prediction/task output. Không báo attack success chỉ vì objective tối ưu đã tăng.

## 6. FGSM: Fast Gradient Sign Method

FGSM tạo một bước perturbation theo dấu gradient của loss theo input:

$$
x_{\mathrm{adv}}=
\operatorname{clip}_{\mathcal X}
\left(
x+\epsilon\operatorname{sign}
(\nabla_x\mathcal L(f_\theta(x),y))
\right).
$$

Đây là untargeted FGSM: đi theo hướng làm tăng loss của nhãn thật. $\operatorname{clip}_{\mathcal X}$ ở đây biểu thị phép chiếu về input domain hợp lệ và budget đã chọn.

### 6.1. Trực giác

Gradient $\nabla_x\mathcal L$ cho biết loss thay đổi theo từng input coordinate. Sign lấy hướng của từng coordinate; với $L_\infty$ constraint, bước sign có liên hệ với hướng tăng loss mạnh trong một bước tuyến tính hóa cục bộ.

### 6.2. Targeted FGSM

Nếu muốn hướng model về target class, giảm target loss:

$$
x_{\mathrm{adv}}=
\operatorname{clip}_{\mathcal X}
\left(
x-\epsilon\operatorname{sign}
(\nabla_x\mathcal L(f_\theta(x),y_{\mathrm{target}}))
\right).
$$

Dấu trừ là điểm dễ nhầm: untargeted tăng loss của true label; targeted giảm loss của target label.

### 6.3. Ưu điểm và hạn chế

Ưu điểm:

- Nhanh, chỉ cần một gradient computation.
- Dễ triển khai và hữu ích như baseline.
- Có thể dùng để kiểm tra nhanh pipeline gradients.

Hạn chế:

- Một bước có thể không tìm được perturbation mạnh.
- Kết quả nhạy với epsilon và loss.
- Có thể đánh giá thấp vulnerability so với iterative attacks.
- Không đại diện cho mọi threat models hoặc perturbation constraints.

FGSM phù hợp làm baseline, không nên là attack duy nhất trong báo cáo robustness.

## 7. PGD: Projected Gradient Descent

Projected Gradient Descent (PGD) lặp nhiều bước gradient nhỏ, mỗi bước chiếu adversarial candidate về feasible set:

$$
x^{(0)}=x+\delta^{(0)},
$$

$$
x^{(k+1)}=
\Pi_{\mathcal X\cap\mathcal B_p(x,\epsilon)}
\left(
x^{(k)}+
\alpha\operatorname{sign}
(\nabla_{x^{(k)}}\mathcal L(f_\theta(x^{(k)}),y))
\right)
$$

cho untargeted $L_\infty$ PGD. $\alpha$ là step size; $\Pi$ là projection; $\mathcal B_p(x,\epsilon)$ là perturbation ball theo norm đã chọn.

### 7.1. Random start

Khởi tạo $x^{(0)}$ bằng một perturbation ngẫu nhiên trong feasible set giúp tìm kiếm từ nhiều vị trí thay vì luôn bắt đầu tại ảnh gốc. Với $L_\infty$:

$$
\delta^{(0)}\sim
\operatorname{Uniform}(-\epsilon,\epsilon).
$$

Sau random start, vẫn cần clip input vào valid range và project vào budget.

### 7.2. Projection cho $L_\infty$

Một bước projection:

$$
x^{(k+1)}=
\operatorname{clip}_{[0,1]}
\left(
\operatorname{clip}_{[x-\epsilon,x+\epsilon]}
\left(x^{(k)}+\alpha\operatorname{sign}(g_k)\right)
\right).
$$

Trong đó $g_k$ là gradient loss theo input ở bước $k$. Thứ tự projection cần đảm bảo kết quả vừa hợp lệ theo pixel bounds, vừa nằm trong $L_\infty$ ball quanh ảnh gốc.

### 7.3. Step size và số steps

- Step size quá nhỏ: số steps cố định có thể chưa đủ tiến đến vùng lỗi.
- Step size quá lớn: dễ dao động hoặc bỏ qua vùng adversarial hữu ích.
- Quá ít steps: attack yếu, robust accuracy bị đánh giá cao giả tạo.
- Nhiều steps hơn: thường tăng attack strength nhưng tăng compute.

Không có một cặp $\alpha$, số steps tối ưu cho mọi model. Nên báo rõ và thử nhiều cấu hình.

### 7.4. Multiple random restarts

Chạy PGD nhiều lần với random starts khác nhau và giữ adversarial candidate gây lỗi mạnh nhất cho mỗi sample. Một restart duy nhất có thể bỏ lỡ vùng perturbation làm model sai.

### 7.5. PGD không phải bảo đảm tối ưu toàn cục

PGD là một empirical attack dựa trên gradient và projection. Việc PGD không tìm thấy adversarial example không chứng minh sample/model robust; có thể attack chưa đủ mạnh, objective không phù hợp hoặc gradient không hữu ích.

## 8. Các attack families bổ sung

Để tránh đánh giá phụ thuộc vào một thuật toán, có thể kết hợp nhiều attack families phù hợp với threat model.

### 8.1. Momentum iterative attacks

Momentum tích lũy gradient qua các bước để làm hướng cập nhật ổn định hơn và có thể cải thiện transferability. Cần ghi momentum coefficient, step size, số iterations và norm constraint.

### 8.2. Optimization-based attacks

Một số phương pháp tối ưu trực tiếp perturbation dưới mục tiêu classification margin hoặc distortion, ví dụ họ Carlini–Wagner. Chúng có thể tìm perturbations hiệu quả theo các mục tiêu khác nhau nhưng cần tune optimization parameters cẩn thận.

### 8.3. AutoAttack-style evaluation

Một attack suite kết hợp nhiều phương pháp độc lập có thể giảm nguy cơ dựa vào một attack yếu. Với image classification, AutoAttack là ví dụ của evaluation suite gồm các thành phần complementary. Khi dùng, ghi phiên bản, norm, epsilon, preprocessing và cấu hình; không giả định suite phù hợp nguyên trạng cho mọi modality/task.

### 8.4. Black-box attacks

Khi không có gradients, có thể dùng:

- Transfer attacks từ surrogate model.
- Query-based score/decision attacks.
- Evolutionary hoặc search-based methods.

Black-box evaluation phải ghi query budget, output access và surrogate training data nếu có. Một kết quả không thành công với query budget nhỏ không chứng minh black-box robustness nói chung.

### 8.5. Physical-world perturbations

Với ảnh/video thực tế, perturbation phải đi qua camera, ánh sáng, góc nhìn, khoảng cách và preprocessing. Digital attack success không tự động chuyển thành physical-world success. Cần đánh giá lại sau capture pipeline và trong các điều kiện môi trường đã xác định.

## 9. Đánh giá empirical adversarial robustness

### 9.1. Clean accuracy

Clean accuracy:

$$
\operatorname{Acc}_{\mathrm{clean}}=
\frac1N\sum_{i=1}^{N}
\mathbf1[\hat y(x_i)=y_i].
$$

Đây là performance trên input không bị attack. Nó là baseline cần báo cùng mọi robust metric.

### 9.2. Robust accuracy theo threat model

Về mặt lý tưởng, robust accuracy tại budget $\epsilon$ là:

$$
\operatorname{Acc}_{\mathrm{rob}}(\epsilon)=
\frac1N\sum_{i=1}^{N}
\mathbf1\left[
\forall\delta\in\Delta_\epsilon(x_i):
\hat y(x_i+\delta)=y_i
\right].
$$

Điều kiện “với mọi perturbation” đòi hỏi xác minh toàn bộ feasible set, thường không khả thi cho neural networks tổng quát. Trong thực nghiệm, ta dùng một attack suite hữu hạn để ước lượng empirical robust accuracy:

$$
\widehat{\operatorname{Acc}}_{\mathrm{rob}}=
\frac1N\sum_i
\mathbf1[
\text{không attack nào trong suite làm sai }x_i
].
$$

Vì attack suite chỉ khảo sát một phần feasible set, empirical robust accuracy có thể cao hơn robust accuracy thật. Nói cách khác, đây thường là một estimate lạc quan nếu attacks chưa đủ mạnh.

### 9.3. Attack success rate

Với untargeted attack, một cách báo phổ biến là tỷ lệ sample bị attack làm sai trong số samples được clean model phân loại đúng:

$$
\operatorname{ASR}_{\mathrm{untargeted}}=
\frac{
\sum_i\mathbf1[
\hat y(x_i)=y_i
\land
\hat y(x_i^{\mathrm{adv}})\ne y_i]
}{
\sum_i\mathbf1[\hat y(x_i)=y_i]
}.
$$

Phải nêu denominator. Một số báo cáo dùng toàn bộ dataset; cách đó có thể trộn clean errors với attack-induced errors.

### 9.4. Targeted attack success rate

Với target $t_i\ne y_i$:

$$
\operatorname{ASR}_{\mathrm{targeted}}=
\frac{
\sum_i\mathbf1[
\hat y(x_i)=y_i
\land
\hat y(x_i^{\mathrm{adv}})=t_i]
}{
\sum_i\mathbf1[\hat y(x_i)=y_i]
}.
$$

Nếu target labels được chọn theo quy tắc khác nhau (random target, least-likely class, fixed class), cần báo rõ.

### 9.5. Robustness curve

Đánh giá trên nhiều perturbation budgets:

$$
\epsilon\in\{\epsilon_1,\epsilon_2,\ldots,\epsilon_K\}.
$$

Vẽ robust accuracy theo epsilon để thấy mức suy giảm khi threat model mạnh dần. Với norm khác nhau, không đặt các epsilon lên cùng một trục như thể có đơn vị tương đương.

### 9.6. Worst-case over attack suite

Với mỗi sample, lấy kết quả xấu nhất trong các attacks phù hợp:

$$
\operatorname{success}_i=
\bigvee_{a\in\mathcal A}
\operatorname{success}_{i,a}.
$$

Robust accuracy theo suite là tỷ lệ clean-correct samples không bị bất kỳ attack nào trong suite làm sai. Khi thêm attack vào suite, empirical robust accuracy chỉ có thể giữ nguyên hoặc giảm, nếu success được định nghĩa nhất quán.

### 9.7. Metrics bổ sung

- Attack success rate theo class và subgroup.
- Perturbation norm thực tế (mean, median, quantiles).
- Margin/logit changes.
- Calibration/confidence trên adversarial inputs.
- Runtime, query count và compute của attack.
- Performance theo preprocessing/device/environment condition.

Một model có thể giữ accuracy nhưng confidence sai lệch mạnh; reliability evaluation nên xem cả prediction quality và confidence behavior nếu confidence được dùng trong downstream decisions.

## 10. Protocol thực nghiệm có thể tái lập

Một robustness benchmark cần mô tả cả model lẫn attacker.

### 10.1. Cố định dữ liệu và model

- Chọn checkpoint trước khi attack.
- Tách test set khỏi training/validation.
- Ghi dataset version, preprocessing và class mapping.
- Không tune defense trên test set cuối.
- Ghi random seeds và cách chọn samples.

### 10.2. Attack suite

Với image classification dưới $L_\infty$, có thể bắt đầu bằng FGSM và PGD nhiều steps/restarts, sau đó dùng một suite mạnh hơn phù hợp như AutoAttack. Với norm khác hoặc modality khác, chọn attacks tương ứng.

### 10.3. Kiểm tra attack strength

- Tăng số PGD steps và restarts để xem robust accuracy có còn giảm không.
- Thử step sizes hợp lý.
- Kiểm tra targeted và untargeted objectives khi phù hợp.
- Dùng gradient-based và gradient-free/transfer attacks theo knowledge model.
- Kiểm tra attack loss, success rate và perturbation norms.

Nếu robust accuracy tăng khi attack được làm mạnh hơn hoặc đổi objective, attack cũ có thể yếu hoặc chưa hội tụ.

### 10.4. Kiểm tra gradients

Đảm bảo input gradient không bị vô tình detach, quantize hoặc chặn bởi preprocessing. Kiểm tra finite gradients và so sánh finite-difference directional derivatives trên một subset. Nếu gradient-based attack thất bại bất thường, thử black-box/transfer attacks để điều tra gradient masking.

### 10.5. Bảng báo cáo tối thiểu

| Thành phần | Cần ghi |
| --- | --- |
| Model | Architecture, checkpoint, clean accuracy |
| Data | Dataset/version, split, số samples |
| Threat model | Goal, knowledge, capability, access |
| Constraint | Norm, epsilon, input units/range |
| Attack | Algorithm, loss, steps, step size, restarts |
| Preprocessing | Normalization, resize, quantization, transforms |
| Metrics | Robust accuracy, ASR, perturbation norms |
| Compute | Runtime, hardware, query/gradient budget |
| Reproducibility | Seed, code/config version |

## 11. PyTorch: FGSM và PGD L-infinity

Các ví dụ dưới đây dành cho classifier ảnh có input raw trong [0,1]. model phải nhận raw input và thực hiện preprocessing bên trong, hoặc được bọc thành một callable tương đương. Nếu model chỉ nhận normalized tensor, hãy đưa normalization vào wrapper và vẫn định nghĩa epsilon trên raw pixel scale.

### 11.1. FGSM untargeted

~~~python
import torch
import torch.nn.functional as F


def fgsm_linf(model, x, y, epsilon):
    was_training = model.training
    model.eval()
    try:
        x0 = x.detach()
        x_adv = x0.clone().requires_grad_(True)
        logits = model(x_adv)
        loss = F.cross_entropy(logits, y)
        grad = torch.autograd.grad(loss, x_adv)[0]

        x_adv = x0 + epsilon * grad.sign()
        x_adv = x_adv.clamp(0.0, 1.0)
        return x_adv.detach()
    finally:
        model.train(was_training)
~~~

Hàm không cập nhật model parameters; gradient chỉ được lấy theo input. Với targeted FGSM, dùng target labels và trừ bước gradient để giảm target loss.

### 11.2. PGD L-infinity

~~~python
import torch
import torch.nn.functional as F


def pgd_linf(
    model,
    x,
    y,
    epsilon,
    step_size,
    steps,
    random_start=True,
):
    was_training = model.training
    model.eval()
    try:
        x0 = x.detach()
        if random_start:
            x_adv = x0 + torch.empty_like(x0).uniform_(
                -epsilon, epsilon
            )
            x_adv = x_adv.clamp(0.0, 1.0)
        else:
            x_adv = x0.clone()

        best_adv = x0.clone()
        best_loss = torch.full(
            (x0.shape[0],), float("-inf"), device=x0.device
        )
        best_success = torch.zeros(
            x0.shape[0], dtype=torch.bool, device=x0.device
        )

        for step in range(steps + 1):
            x_adv = x_adv.detach().requires_grad_(True)
            logits = model(x_adv)
            per_sample_loss = F.cross_entropy(
                logits, y, reduction="none"
            )
            success = logits.argmax(dim=1).ne(y)

            take = (
                (success & ~best_success)
                | (
                    ~success
                    & ~best_success
                    & (per_sample_loss > best_loss)
                )
            )
            best_adv[take] = x_adv.detach()[take]
            best_loss[take] = per_sample_loss.detach()[take]
            best_success |= success

            if step == steps:
                break

            grad = torch.autograd.grad(
                per_sample_loss.sum(), x_adv
            )[0]

            x_adv = x_adv.detach() + step_size * grad.sign()
            x_adv = torch.maximum(
                torch.minimum(x_adv, x0 + epsilon),
                x0 - epsilon,
            )
            x_adv = x_adv.clamp(0.0, 1.0)

        return best_adv.detach()
    finally:
        model.train(was_training)
~~~

Đây là PGD untargeted cho $L_\infty$. Mỗi iteration tăng cross-entropy của nhãn thật, sau đó project về giao giữa input bounds và perturbation box. Để có multiple restarts, gọi hàm nhiều lần với random starts khác nhau rồi giữ các adversarial examples thành công hoặc có attack objective mạnh nhất theo từng sample.

### 11.3. Đánh giá robust accuracy và ASR

~~~python
import torch


@torch.no_grad()
def predict(model, x):
    return model(x).argmax(dim=1)


def evaluate_pgd_linf(
    model,
    loader,
    epsilon,
    step_size,
    steps,
    restarts=5,
    device="cuda",
):
    was_training = model.training
    model.eval()
    total = 0
    clean_correct = 0
    attack_success = 0

    try:
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            clean_pred = predict(model, x)
            clean_ok = clean_pred.eq(y)
            any_success = torch.zeros_like(clean_ok)

            for _ in range(restarts):
                x_adv = pgd_linf(
                    model, x, y, epsilon, step_size, steps,
                    random_start=True,
                )
                adv_pred = predict(model, x_adv)
                any_success |= adv_pred.ne(y)

            attack_success += (clean_ok & any_success).sum().item()
            clean_correct += clean_ok.sum().item()
            total += y.numel()
    finally:
        model.train(was_training)

    clean_accuracy = clean_correct / total
    robust_accuracy = (clean_correct - attack_success) / total
    asr = attack_success / max(clean_correct, 1)
    return {
        "clean_accuracy": clean_accuracy,
        "robust_accuracy": robust_accuracy,
        "attack_success_rate_on_clean_correct": asr,
    }
~~~

Hàm minh họa robust accuracy empirical dưới PGD restarts. Để đánh giá đáng tin cậy hơn, nên giữ adversarial candidate mạnh nhất theo từng sample, thêm attack families khác và kiểm tra step-size/steps. robust_accuracy ở đây tính trên toàn dataset; samples clean-misclassified không được tính là robust-correct. ASR có denominator là số clean-correct samples.

## 12. Adversarial training

Adversarial training đưa adversarial examples vào quá trình tối ưu để model học cách phân loại đúng trong một perturbation set đã định.

### 12.1. Min-max objective

Một dạng robust optimization:

$$
\min_\theta
\mathbb E_{(x,y)\sim\mathcal D}
\left[
\max_{\delta\in\Delta_\epsilon(x)}
\mathcal L(f_\theta(x+\delta),y)
\right].
$$

Inner maximization tìm perturbation làm loss tăng; outer minimization cập nhật model để giảm loss trên các adversarial examples đó.

### 12.2. Training loop khái niệm

1. Lấy minibatch $(x,y)$.
2. Khởi tạo adversarial inputs (có thể random).
3. Chạy vài bước PGD để tăng training loss dưới perturbation budget.
4. Dừng gradient qua adversarial construction.
5. Tính loss và cập nhật model parameters trên adversarial batch.
6. Lặp qua batches/epochs và đánh giá trên clean cùng robust test suites.

### 12.3. Trade-off clean accuracy và robust accuracy

Adversarial training có thể cải thiện robust accuracy trong threat model được train, nhưng có thể làm giảm clean accuracy hoặc thay đổi calibration. Đây là trade-off cần đo, không có bảo đảm mọi robust training recipe đều cải thiện tất cả metrics.

### 12.4. PGD training

PGD adversarial training dùng iterative inner maximization. Số steps, step size, random start và epsilon ảnh hưởng chất lượng adversarial training examples. Inner attack quá yếu có thể tạo model trông robust trong training nhưng dễ bị attack mạnh hơn; attack quá tốn kém làm tăng training time.

### 12.5. TRADES

TRADES tách clean classification loss và penalty cho sự khác nhau giữa predictions trên clean/adversarial inputs:

$$
\mathcal L_{\mathrm{TRADES}}=
\mathbb E[
\mathcal L_{\mathrm{CE}}(f(x),y)
+\beta D_{\mathrm{KL}}(
p_\theta(\cdot\mid x)
\|p_\theta(\cdot\mid x_{\mathrm{adv}}))
].
$$

Ở đây adversarial example thường được tìm bằng cách tăng prediction divergence trong một perturbation set. $\beta$ điều khiển trade-off giữa clean accuracy và local prediction consistency/robustness. Cần dùng đúng KL direction và implementation convention khi tái lập.

### 12.6. Data augmentation không đồng nghĩa adversarial training

Augmentation tạo biến thể theo policy định trước; adversarial training tìm perturbation dựa trên model loss/behavior. Augmentation có thể là một thành phần hỗ trợ robustness nhưng không thay thế đánh giá adversarial threat model.

## 13. Certified robustness

Empirical attacks cố tìm adversarial examples; certified methods cố chứng minh rằng trong một perturbation set xác định, prediction không thể thay đổi, hoặc đưa ra bound có thể kiểm chứng.

### 13.1. Empirical và certified

| Empirical robustness | Certified robustness |
| --- | --- |
| Dựa trên attack suite hữu hạn | Dựa trên bound/proof dưới giả định đã nêu |
| Thường scale tốt hơn cho model lớn | Có thể tốn compute hoặc cho bound bảo thủ |
| Không tìm thấy attack không chứng minh không tồn tại | Certificate chứng minh trong đúng threat model |
| Phụ thuộc attack strength | Phụ thuộc soundness của bound và giả định |

### 13.2. Randomized smoothing

Randomized smoothing tạo classifier smoothed bằng cách lấy trung bình xác suất dự đoán khi input được cộng Gaussian noise:

$$
g(x)=
\arg\max_c
\Pr_{\eta\sim\mathcal N(0,\sigma^2I)}
[f(x+\eta)=c].
$$

Với các giả định của randomized smoothing, có thể chứng nhận prediction của smoothed classifier không đổi trong một $L_2$ radius. Một dạng radius:

$$
R=
\frac{\sigma}{2}
\left[
\Phi^{-1}(\underline p_A)
-\Phi^{-1}(\overline p_B)
\right],
$$

trong đó $\underline p_A$ là lower confidence bound cho xác suất class top, $\overline p_B$ là upper confidence bound cho class runner-up, và $\Phi^{-1}$ là inverse CDF của chuẩn tắc. Certificate có ý nghĩa theo noise distribution, sampling procedure và confidence bounds đã dùng.

### 13.3. Bound propagation

Interval Bound Propagation (IBP) hoặc các verification methods khác truyền các bounds qua layers để chứng minh output margin vẫn dương trong input perturbation set. Bound có thể bảo thủ; không chứng nhận được sample không có nghĩa sample chắc chắn dễ bị attack.

### 13.4. Certificate cần được diễn giải đúng

Certificate chỉ áp dụng cho:

- Norm/perturbation set cụ thể.
- Input domain và preprocessing đã mô hình hóa.
- Model/checkpoint đã được xác minh.
- Assumptions của verification method.

Một certificate $L_2$ không tự động bảo vệ trước $L_\infty$, semantic edits hoặc physical transformations.

## 14. Gradient masking và đánh giá sai độ bền

Gradient masking/obfuscation xảy ra khi gradient mà attack dùng không phản ánh hữu ích cách model output thay đổi theo input. Điều này có thể khiến gradient-based attacks thất bại, tạo cảm giác model robust dù vulnerability vẫn tồn tại.

### 14.1. Dấu hiệu cảnh báo

- FGSM mạnh hơn PGD một cách bất thường.
- Attack thất bại với gradient nhưng transfer/query attacks lại thành công.
- Robust accuracy tăng khi attack steps tăng hoặc step size được điều chỉnh.
- Gradients bằng zero, noisy, non-finite hoặc không tương quan với finite differences.
- Randomized input transformations làm gradient không đúng nếu không dùng EOT.

Một dấu hiệu đơn lẻ chưa đủ kết luận masking; cần điều tra preprocessing và attack implementation.

### 14.2. Kiểm tra finite differences

Với hướng vector $v$ và scalar nhỏ $h$, so sánh directional derivative từ gradient với finite difference:

$$
\nabla_x\mathcal L(x)^\top v
\quad\text{và}\quad
\frac{\mathcal L(x+hv)-\mathcal L(x-hv)}{2h}.
$$

Chọn $h$ phù hợp input scale và đảm bảo $x\pm hv$ hợp lệ. Sai khác lớn có thể do non-smooth operations, precision hoặc gradient implementation; cần kiểm tra trên nhiều samples/h.

### 14.3. Expectation over Transformation (EOT)

Nếu model hoặc pipeline có stochastic transformations, attack có thể tối ưu expected loss:

$$
\max_{\delta\in\Delta}
\mathbb E_{\omega\sim\mathcal T}
[
\mathcal L(f_\theta(T_\omega(x+\delta)),y)
].
$$

Gradient được ước lượng bằng cách lấy trung bình qua nhiều transformation samples. EOT hữu ích khi inference pipeline có randomness; cần ghi số samples và transformation distribution.

### 14.4. BPDA và non-differentiable preprocessing

Nếu preprocessing có bước không khả vi như quantization hoặc rounding, Backward Pass Differentiable Approximation (BPDA) có thể dùng differentiable approximation cho backward pass trong khi forward vẫn dùng operation thật. Khi dùng BPDA, phải mô tả approximation và đánh giá bằng attack alternatives; không coi một surrogate gradient là proof.

### 14.5. Không được kết luận robustness từ attack yếu

Nếu model có accuracy 99% sau FGSM nhưng chỉ 20% sau PGD nhiều steps, kết luận phù hợp là FGSM đánh giá thấp vulnerability dưới threat model đó. Báo cáo cần trình bày attack suite và kết quả xấu nhất, không chỉ attack cho kết quả đẹp nhất.

## 15. Adversarial robustness theo modality

Norm-based perturbation thường được minh họa bằng ảnh, nhưng mỗi modality cần constraints phản ánh cấu trúc và semantics của dữ liệu.

### 15.1. Ảnh và video

- Pixel-space $L_p$ perturbations.
- Spatial transformations như translation/rotation trong bounds đã định.
- Lighting, blur, compression hoặc camera pipeline changes.
- Video temporal consistency: perturbation có thể cần nhất quán giữa frames.

Một attack trên từng frame độc lập có thể tạo flicker không thực tế; physical/video evaluation cần temporal constraints và capture conditions.

### 15.2. Âm thanh

- Waveform $L_p$ constraints.
- SNR hoặc perceptual/audio quality constraints.
- Time/frequency masking hoặc room/channel transformations.
- Robustness qua microphones, codec và background noise.

Một perturbation nhỏ theo waveform norm có thể nghe thấy; cần đo perceptual quality hoặc listener evaluation nếu threat model yêu cầu.

### 15.3. Văn bản

Perturbations có thể là typo, character edits, word substitutions, paraphrases hoặc prompt/context changes. Ràng buộc cần bảo toàn semantics, grammar hoặc intent theo task. Edit distance nhỏ không tự động có nghĩa câu vẫn giữ nguyên nhãn.

### 15.4. Chuỗi thời gian

Có thể xét noise, scaling, time shifts, missing values, sensor drift hoặc channel perturbations. Phải bảo toàn physical ranges và temporal causality. Nếu task dự báo tương lai, không dùng perturbation/evaluation pipeline làm rò rỉ future observations.

### 15.5. Đồ thị

Perturbations có thể gồm edge additions/removals, node attributes hoặc subgraph changes. Cần ràng buộc graph validity, degree/domain rules và semantics. Thay một edge có thể thay đổi nhiều message-passing neighborhoods, nên số edit nhỏ không đồng nghĩa ảnh hưởng nhỏ.

### 15.6. Bảng modality và constraint

| Modality | Perturbation examples | Constraint nên cân nhắc |
| --- | --- | --- |
| Image | Pixel noise, crop, blur, lighting | $L_p$, perceptual/physical validity |
| Video | Frame perturbation, temporal shifts | Pixel budget và temporal consistency |
| Audio | Waveform noise, channel effects | SNR, perceptual quality, channel model |
| Text | Typo, substitution, paraphrase | Semantic/label preservation |
| Time series | Noise, drift, missingness, shifts | Physical bounds, temporal structure |
| Graph | Edge/node/feature edits | Graph validity, structural constraints |

## 16. Ví dụ tính toán và diễn giải kết quả

### 16.1. Perturbation budget trên ảnh

Một ảnh có pixel values trong $[0,1]$. Chọn $L_\infty$ budget:

$$
\epsilon=\frac{8}{255}\approx0,03137.
$$

Với pixel channel value ban đầu $x_i=0,40$, adversarial value phải nằm trong:

$$
[x_i-\epsilon,x_i+\epsilon]\cap[0,1]
\approx[0,36863;0,43137].
$$

Nếu attack tạo $x_i^{\mathrm{adv}}=0,45$, perturbation tại coordinate này khoảng 0,05 và vượt budget; sample không hợp lệ với threat model đã khai báo.

### 16.2. Clean accuracy, robust accuracy và ASR

Giả sử test set có 1.000 samples. Clean model phân loại đúng 900 samples. Attack làm sai 270 trong số 900 samples clean-correct.

Khi đó:

$$
\operatorname{Acc}_{\mathrm{clean}}=
\frac{900}{1000}=90\%.
$$

$$
\operatorname{ASR}=
\frac{270}{900}=30\%.
$$

$$
\operatorname{Acc}_{\mathrm{rob}}=
\frac{900-270}{1000}=63\%.
$$

Robust accuracy 63% tính trên toàn bộ test set; ASR 30% tính trên tập clean-correct. Hai metric dùng denominator khác nhau nên không được thay thế cho nhau.

### 16.3. Robustness curve

Giả sử một model đạt các kết quả:

| $L_\infty$ epsilon | Clean accuracy | Empirical robust accuracy |
| ---: | ---: | ---: |
| 0 | 91% | 91% |
| 2/255 | 91% | 82% |
| 4/255 | 91% | 70% |
| 8/255 | 91% | 48% |

Đường cong cho thấy performance giảm khi perturbation budget tăng. Đây chỉ là kết quả minh họa; muốn so sánh model phải giữ attack suite, test set, preprocessing và evaluation settings nhất quán.

## 17. Case study: kiểm tra adversarial robustness cho bộ phân loại ảnh

Một nhóm xây dựng classifier phân loại ảnh sản phẩm thành các nhóm chất lượng. Model đạt clean accuracy cao trên test set nhưng cần biết mức độ nhạy với pixel perturbations trong digital inference pipeline.

### 17.1. Xác định threat model

- Task: image classification.
- Attacker goal: untargeted evasion, làm model dự đoán sai.
- Knowledge: white-box, biết checkpoint và preprocessing.
- Capability: thay đổi ảnh digital trước inference.
- Constraint: $L_\infty$ trên raw RGB pixels trong $[0,1]$.
- Budgets: nhiều epsilon từ 0 đến mức đã định trong ứng dụng.
- Success: prediction khác ground-truth label.

Threat model này không đại diện cho physical-world attacks hoặc semantic edits; các kịch bản đó cần benchmark riêng.

### 17.2. Baseline evaluation

1. Khóa checkpoint và test split theo product/batch để tránh near-duplicate leakage.
2. Đo clean accuracy và per-class recall.
3. Chạy FGSM làm baseline nhanh.
4. Chạy PGD với random starts, nhiều steps và restarts.
5. Đánh giá attack suite bổ sung nếu phù hợp.
6. Ghi empirical robust accuracy, ASR và perturbation norms theo từng epsilon.

### 17.3. Kiểm tra độ mạnh của attack

Tăng PGD steps và restarts; thay đổi step size trong dải hợp lý; kiểm tra loss và success rate; so sánh white-box với transfer attack. Nếu robust accuracy tiếp tục giảm khi tăng steps/restarts, attack trước đó chưa đủ mạnh.

### 17.4. Huấn luyện tăng robustness

Train adversarial baseline với PGD inner loop. Giữ một model clean baseline. So sánh:

- Clean accuracy.
- PGD robust accuracy tại từng epsilon.
- Per-class robust accuracy.
- Training time và inference time.
- Robustness trên corruption/shift tự nhiên ngoài adversarial budget.

Nếu robust accuracy tăng nhưng clean accuracy giảm đáng kể, cần đánh giá trade-off theo chi phí lỗi của ứng dụng.

### 17.5. Kết luận thực nghiệm

Chỉ kết luận model robust đối với threat model đã thử, với attack suite và budget đã công bố. Không suy rộng kết quả digital $L_\infty$ sang physical attacks, text/audio perturbations hoặc mọi distribution shifts.

## 18. Báo cáo kết quả và giới hạn

Một báo cáo tốt nên có:

1. Model architecture, checkpoint và preprocessing.
2. Dataset version, test split và số lượng samples.
3. Threat model: goal, knowledge, capability, access.
4. Perturbation norm, epsilon, units và valid input bounds.
5. Attack algorithm, loss/objective, steps, step size, restarts và random seeds.
6. Clean accuracy, empirical robust accuracy và ASR với denominators rõ.
7. Robustness curves theo budget và subgroup/class metrics.
8. Attack runtime, compute/query budget và hardware.
9. Defense/training details nếu có.
10. Các hạn chế: attacks chưa thử, modality chưa kiểm tra, physical assumptions và certificate scope.

Không chọn duy nhất kết quả attack có robust accuracy cao nhất để quảng bá model. Báo attack suite đã định trước và kết quả xấu nhất phù hợp threat model.

## 19. Các lỗi thường gặp

1. **Không nêu threat model:** kết quả không thể diễn giải hoặc tái lập.
2. **Chỉ chạy FGSM:** attack yếu có thể đánh giá robustness quá cao.
3. **Chọn epsilon không rõ đơn vị:** không biết budget nằm trên raw hay normalized input.
4. **Quên input bounds:** adversarial sample nằm ngoài domain hợp lệ.
5. **Project sai thứ tự:** sample có thể không đồng thời thỏa pixel bounds và perturbation budget.
6. **Dùng gradient trên sai preprocessing:** attack tối ưu một function khác deployment.
7. **Quên eval mode:** BatchNorm/Dropout làm thay đổi behavior trong attack.
8. **Dùng no_grad khi tạo attack:** không còn input gradients.
9. **Không detach input giữa PGD steps:** graph tăng liên tục và tốn memory.
10. **Không dùng random starts/restarts:** bỏ lỡ adversarial regions.
11. **Step size không phù hợp:** attack dao động hoặc chưa tiến đủ.
12. **Chỉ báo attack loss:** loss tăng không đồng nghĩa prediction đã sai.
13. **Nhầm ASR denominator:** trộn clean errors với attack-induced errors.
14. **Coi empirical robust accuracy là certificate:** attack suite hữu hạn không chứng minh toàn feasible set.
15. **Bỏ qua targeted/untargeted distinction:** success criteria không rõ.
16. **Không kiểm tra gradient masking:** gradient attack thất bại bị diễn giải nhầm là model robust.
17. **Không dùng EOT với stochastic pipeline:** gradient không đại diện expected objective.
18. **Tối ưu trên test set:** kết quả test bị bias do attack/defense tuning.
19. **Suy rộng digital robustness sang physical world:** bỏ qua camera, ánh sáng, codec và môi trường.
20. **Báo clean accuracy mà không báo robust accuracy:** che giấu failure under perturbation.
21. **Coi norm nhỏ đồng nghĩa semantics giữ nguyên:** đặc biệt sai với text/audio/time series.
22. **Bỏ qua class/subgroup robustness:** average metric che giấu nhóm dễ bị tấn công.

## 20. Bài tập tự luyện

### Bài A — Threat model

Một nhóm kiểm tra classifier ảnh bằng PGD $L_\infty$ ở mức $4/255$. Hãy nêu ít nhất sáu thông tin cần bổ sung để kết quả có thể tái lập và xác định phạm vi kết luận.

### Bài B — Norm và đơn vị

Ảnh raw trong $[0,255]$ được chuẩn hóa về $[0,1]$. Một attack dùng epsilon 8 trên raw scale. Tính epsilon tương đương trên scale $[0,1]$. Nếu model dùng channel standardization với $\sigma_c=0,25$, epsilon tương ứng trên normalized channel là bao nhiêu?

### Bài C — FGSM sign

Với untargeted FGSM, vì sao cộng $\epsilon\operatorname{sign}(\nabla_x L(x,y))$? Với targeted FGSM, tại sao dấu thường đổi thành trừ gradient của target loss?

### Bài D — Robust metrics

Trong 2.000 test samples, model clean phân loại đúng 1.800. Attack làm sai 450 trong số clean-correct. Tính clean accuracy, ASR trên clean-correct và robust accuracy trên toàn test set.

### Bài E — PGD evaluation

Robust accuracy giảm từ 72% xuống 61% khi tăng PGD steps và từ 61% xuống 57% khi tăng restarts. Điều này gợi ý gì về attack cấu hình ban đầu?

### Bài F — Gradient masking

FGSM thất bại gần như hoàn toàn, PGD thất bại, nhưng transfer attack từ surrogate thành công nhiều. Nêu các kiểm tra tiếp theo để đánh giá có gradient masking hay preprocessing mismatch không.

### Bài G — Empirical và certified

Một model không bị sai bởi 10.000 PGD samples trong một budget. Vì sao điều này chưa phải chứng minh robust? Một certificate randomized smoothing $L_2$ cho một radius có thể kết luận điều gì và không thể kết luận điều gì?

### Đáp án tự đối chiếu

**A.** Cần ghi model/checkpoint, dataset/split, preprocessing và input range, attacker goal, knowledge/access, PGD loss, steps, step size, restarts, random seed, epsilon units, pixel bounds, success metric và compute budget. Kết luận chỉ áp dụng cho threat model digital $L_\infty$ đã mô tả.

**B.** Epsilon raw 8 tương ứng $8/255\approx0,03137$ trên $[0,1]$. Sau channel standardization với $\sigma_c=0,25$, epsilon normalized là $0,03137/0,25\approx0,12549$.

**C.** Untargeted attack muốn tăng loss của nhãn thật nên đi theo gradient ascent. Targeted attack muốn giảm loss của target class nên đi theo gradient descent, do đó dấu trừ.

**D.** Clean accuracy $=1800/2000=90\%$. ASR $=450/1800=25\%$. Robust accuracy $=(1800-450)/2000=67,5\%$.

**E.** Attack ban đầu có thể chưa đủ mạnh hoặc chưa hội tụ; tăng steps và restarts tìm được nhiều adversarial examples hơn. Cần tiếp tục kiểm tra step size/objective và attack suite.

**F.** Kiểm tra input gradients, finite differences, model/preprocessing wrapper, stochastic transforms và eval mode; thử EOT/BPDA khi phù hợp; kiểm tra transfer/query attacks với threat model rõ; xác minh perturbation budgets và attack loss. Không kết luận chỉ từ một hiện tượng.

**G.** 10.000 samples hữu hạn không bao phủ toàn bộ feasible set nên empirical failure-to-find không phải proof. Certificate randomized smoothing có thể chứng minh smoothed classifier giữ prediction trong một $L_2$ radius với confidence/assumptions đã nêu; không bảo đảm cho $L_\infty$, semantic edits, physical attacks hoặc input ngoài giả định.

## 21. Checklist kiểm tra adversarial robustness

- [ ] Xác định model, task, checkpoint và deployment preprocessing.
- [ ] Viết threat model: goal, knowledge, capability và access.
- [ ] Chọn norm/semantic constraints phù hợp modality.
- [ ] Ghi epsilon, units, input bounds và normalization.
- [ ] Tách test set khỏi training/defense tuning.
- [ ] Báo clean accuracy và per-class baseline.
- [ ] Chạy nhiều attack families phù hợp; không chỉ một attack.
- [ ] Với PGD, ghi steps, step size, random starts và restarts.
- [ ] Kiểm tra projection giữ cả perturbation budget và valid input range.
- [ ] Kiểm tra gradients, preprocessing, EOT/BPDA khi cần.
- [ ] Báo robust accuracy, ASR và denominator chính xác.
- [ ] Vẽ robustness curves theo perturbation budget.
- [ ] Phân tích class/subgroup failures và perturbation norms.
- [ ] Nếu adversarial training, ghi inner attack và training budget.
- [ ] Đo clean/robust trade-off và robustness ngoài threat model.
- [ ] Phân biệt empirical results với certified bounds.
- [ ] Ghi compute, query budget, seeds, code/config và giới hạn.

**Kết luận:** Adversarial robustness chỉ có ý nghĩa khi gắn với threat model cụ thể. Norm và epsilon định nghĩa perturbation set; FGSM/PGD và attack suites tạo empirical stress tests; robust accuracy và attack success rate đo mức suy giảm dưới các attacks đã chạy. Adversarial training có thể cải thiện robustness trong budget được train nhưng cần đánh giá clean/robust trade-off. Certified methods đưa ra bảo đảm trong đúng giả định và perturbation set. Trong **AI_DEEP_LEARNING**, kiểm tra độ bền cần được thực hiện có thể tái lập, có attack strength checks và báo cáo rõ phạm vi mà kết quả thực nghiệm hỗ trợ.
