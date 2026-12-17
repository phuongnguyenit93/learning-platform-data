# Knowledge distillation từ mô hình teacher sang student

Knowledge distillation (chưng cất tri thức) là kỹ thuật huấn luyện một mô hình student học hành vi hoặc biểu diễn từ một mô hình teacher. Teacher thường lớn hơn, có năng lực cao hơn hoặc là ensemble; student được thiết kế nhỏ và hiệu quả hơn để triển khai với giới hạn về bộ nhớ, độ trễ, năng lượng hoặc chi phí tính toán. Thay vì chỉ học từ nhãn ground truth, student còn học từ đầu ra mềm (soft targets), logits, feature maps, attention hoặc quan hệ giữa các mẫu do teacher cung cấp.

Ý tưởng cốt lõi là đầu ra của teacher chứa thông tin phong phú hơn một nhãn one-hot. Với một ảnh chó, teacher có thể gán xác suất tương đối cao cho chó sói và cáo, thấp hơn cho xe hơi. Các xác suất phụ này thể hiện sự tương đồng mà nhãn cứng không mô tả. Student học phân phối đó có thể tiếp nhận một phần kiến thức phân biệt của teacher, ngay cả khi kiến trúc student khác teacher.

Bài học thuộc chương **Nén mô hình** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này trình bày quy trình distillation từ teacher sang student, các dạng tri thức có thể truyền, cách chọn temperature/loss và cách đánh giá lợi ích thực tế của mô hình nhỏ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mục tiêu và trực giác của teacher–student knowledge distillation.
2. Phân biệt hard labels, logits và soft targets.
3. Tính softmax temperature và KL distillation loss.
4. Giải thích vì sao loss KL thường được nhân với $T^2$.
5. Kết hợp distillation loss với supervised cross-entropy.
6. Phân biệt response-based, feature-based, attention-based và relational distillation.
7. So sánh offline, online, self-distillation và ensemble distillation.
8. Xây dựng PyTorch training loop cho teacher–student.
9. Áp dụng distillation cho ảnh, văn bản, âm thanh, chuỗi thời gian và đồ thị.
10. Đánh giá accuracy, calibration, latency, memory, throughput và energy/compute trade-offs.

## 2. Vì sao cần knowledge distillation?

Một model có accuracy tốt có thể quá lớn hoặc quá chậm cho thiết bị triển khai. Ví dụ:

- Model vision lớn chạy trên server nhưng ứng dụng cần inference trên điện thoại.
- Transformer language model đáp ứng chất lượng tốt nhưng latency hoặc memory vượt ngân sách.
- Ensemble cải thiện độ chính xác nhưng inference phải chạy nhiều models.
- Model âm thanh hoặc chuỗi thời gian phải xử lý stream liên tục với giới hạn năng lượng.

Các kỹ thuật nén khác nhau giải quyết các phần khác nhau:

- **Pruning:** loại bỏ weights, channels, heads hoặc structures ít hữu ích.
- **Quantization:** giảm số bits biểu diễn weights/activations.
- **Low-rank factorization:** xấp xỉ ma trận lớn bằng tích các ma trận nhỏ hơn.
- **Knowledge distillation:** huấn luyện một model khác học hành vi/biểu diễn từ model nguồn.

Distillation không nhất thiết làm teacher nhỏ đi. Nó tạo student riêng. Khi triển khai student, teacher có thể được loại khỏi inference path; nếu vẫn phải gọi teacher ở mỗi request thì phần lớn lợi ích latency có thể mất.

## 3. Teacher, student và dữ liệu

### 3.1. Teacher

Teacher là mô hình cung cấp tín hiệu giám sát bổ sung. Teacher có thể:

- Được huấn luyện supervised trên dataset có nhãn.
- Là model pretrained rồi fine-tune cho task.
- Là ensemble của nhiều models.
- Là model đã được distill hoặc tự cải thiện qua nhiều vòng.

Teacher thường được cố định trong offline distillation. Parameters teacher không được cập nhật trong student training; teacher forward tạo targets.

### 3.2. Student

Student là model nhận tri thức và được tối ưu. Student thường có ít parameters, ít layers, hidden dimension nhỏ hơn, ít attention heads hoặc kiến trúc phù hợp phần cứng hơn. Tuy nhiên, số parameters nhỏ không tự động bảo đảm latency thấp: operator support, memory access, batch size và runtime kernel cũng quan trọng.

Student có thể cùng kiến trúc family với teacher (ví dụ transformer nhỏ hơn) hoặc khác kiến trúc (CNN student học từ ViT teacher). Khi architecture khác nhau, response distillation dễ ghép hơn feature matching vì output spaces thường có thể căn chỉnh trực tiếp.

### 3.3. Dữ liệu distillation

Các lựa chọn phổ biến:

1. **Labeled training data:** dùng cả nhãn thật và teacher outputs.
2. **Unlabeled in-domain data:** teacher tạo soft targets cho dữ liệu chưa có nhãn.
3. **Augmented data:** tạo views/perturbations rồi yêu cầu student học phản ứng của teacher.
4. **Synthetic data:** dữ liệu được sinh bởi generator hoặc quy trình tổng hợp.
5. **Transfer data:** tập dữ liệu khác domain, cần kiểm tra teacher có còn đáng tin trên đó không.

Student chỉ học được hành vi teacher trên các inputs mà distillation data đại diện. Nếu data thiếu các tình huống hiếm hoặc deployment distribution khác training distribution, student có thể không giữ được năng lực teacher ở các trường hợp đó.

### 3.4. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A[Training / transfer data] --> B[Teacher forward]
    B --> C[Soft targets / logits / features]
    A --> D[Student forward]
    C --> E[Distillation loss]
    D --> E
    A --> F[Ground-truth labels]
    F --> G[Supervised loss]
    E --> H[Combined objective]
    G --> H
    H --> I[Update student parameters]
    I --> J[Evaluate quality and deployment cost]
~~~

## 4. Hard labels và soft targets

### 4.1. Hard labels

Với $C$ classes, nhãn one-hot của class $y$ là:

$$
q_i=\begin{cases}
1 & i=y,\\
0 & i\ne y.
\end{cases}
$$

Cross-entropy giữa student probabilities $p$ và one-hot target $q$:

$$
\mathcal L_{\mathrm{hard}}=
-\sum_{i=1}^{C}q_i\log p_i
=-\log p_y.
$$

Hard label chỉ cho biết class đúng. Nó không thể hiện mức độ teacher xem các class còn lại giống class đúng đến đâu.

### 4.2. Teacher probabilities

Teacher tạo logits $z^{(t)}$. Softmax temperature $T>0$ tạo phân phối:

$$
p_i^{(t)}(T)=
\frac{\exp(z_i^{(t)}/T)}
{\sum_j\exp(z_j^{(t)}/T)}.
$$

Student có logits $z^{(s)}$ và phân phối:

$$
p_i^{(s)}(T)=
\frac{\exp(z_i^{(s)}/T)}
{\sum_j\exp(z_j^{(s)}/T)}.
$$

### 4.3. Temperature điều khiển độ mềm

- $T=1$: softmax chuẩn.
- $T>1$: phân phối mềm hơn, xác suất trải đều hơn và các class không đứng đầu dễ quan sát hơn.
- $0<T<1$: phân phối sắc hơn, tập trung hơn vào class có logit cao.

Khi $T$ tăng rất lớn, phân phối tiến gần uniform nếu logits hữu hạn; tín hiệu phân biệt giữa classes có thể trở nên quá yếu. Temperature là hyperparameter cần tune trên validation set.

### 4.4. Ví dụ temperature

Giả sử teacher logits là $[4,2,0]$:

- Với $T=1$, softmax xấp xỉ $[0,867;0,117;0,016]$.
- Với $T=2$, softmax xấp xỉ $[0,665;0,245;0,090]$.

Ở $T=2$, class thứ hai và thứ ba có xác suất đáng kể hơn. Student nhận được thông tin về quan hệ tương đối giữa các classes.

### 4.5. Dark knowledge

Dark knowledge là cách gọi phần thông tin trong phân phối teacher ngoài class top-1. Những class có xác suất phụ tương đối cao có thể chia sẻ đặc điểm với class đúng. Student học các quan hệ này thay vì chỉ học một class index.

Không phải mọi xác suất phụ đều có ý nghĩa ngữ nghĩa; teacher có thể chưa calibrated, sai trên out-of-domain samples hoặc phân phối quá phẳng/quá sắc. Cần đánh giá teacher quality và calibration trước khi dùng soft targets như tín hiệu đáng tin.

## 5. Distillation loss bằng KL divergence

Đặt KL chưa scale theo temperature:

$$
\mathcal L_{\mathrm{KL}}(T)=
D_{\mathrm{KL}}\left(
p^{(t)}(T)\,\|\,p^{(s)}(T)
\right).
$$

Khai triển:

$$
\mathcal L_{\mathrm{KL}}(T)=
\sum_{i=1}^{C}
p_i^{(t)}(T)
\log\frac{p_i^{(t)}(T)}
{p_i^{(s)}(T)}.
$$

Teacher distribution là target; student distribution là prediction. Vì KL có hướng, không đổi thứ tự hai arguments một cách tùy ý.

### 5.1. Vì sao dùng KL thay vì MSE trên probabilities?

KL là divergence giữa hai probability distributions và đo mức thông tin bị mất khi dùng student distribution thay teacher distribution theo hướng đã chọn. MSE probabilities có thể dùng trong một số recipe nhưng tối ưu một geometry khác. Cross-entropy với teacher distribution khác KL chỉ bởi entropy của teacher, vốn không phụ thuộc student:

$$
H(p^{(t)},p^{(s)})
=
H(p^{(t)})
+D_{\mathrm{KL}}(p^{(t)}\|p^{(s)}).
$$

Do đó, với teacher cố định, minimizing cross-entropy soft targets tương đương minimizing KL theo student parameters.

### 5.2. Hệ số $T^2$

Distillation loss đã scale thường được định nghĩa:

$$
\mathcal L_{\mathrm{KD}}=
T^2\mathcal L_{\mathrm{KL}}(T).
$$

Temperature làm softmax gradients nhỏ hơn khi $T$ tăng. Nhân $T^2$ giúp điều chỉnh scale gradient để distillation loss ở các temperatures khác nhau dễ cân bằng hơn với hard-label loss. Đây là convention phổ biến, không phải định luật bắt buộc cho mọi loss hoặc mọi implementation; nếu bỏ hệ số, cần tune loss weights lại.

### 5.3. Combined objective

Student thường học cả nhãn thật và teacher:

$$
\mathcal L_{\mathrm{total}}=
\alpha\mathcal L_{\mathrm{hard}}
+(1-\alpha)\mathcal L_{\mathrm{KD}},
$$

với $0\le\alpha\le1$. Một số tài liệu dùng ký hiệu $\lambda$ cho weight KD hoặc đảo cách đặt hệ số; điều quan trọng là nêu rõ convention.

- $\alpha$ lớn: nhấn mạnh ground-truth labels.
- $\alpha$ nhỏ: nhấn mạnh teacher distribution.
- $\alpha=1$: không dùng teacher signal.
- $\alpha=0$: chỉ học teacher signal.

Nếu training data có nhãn đáng tin, giữ hard-label term thường giúp student không chỉ sao chép lỗi của teacher. Nếu data không nhãn, có thể chỉ dùng KD loss nhưng cần kiểm tra teacher confidence/domain fit.

### 5.4. Temperature cho hai loss

Hard-label cross-entropy thường dùng logits student ở $T=1$:

$$
\mathcal L_{\mathrm{hard}}=
\operatorname{CE}(z^{(s)},y).
$$

Soft-target KD dùng logits teacher và student cùng temperature $T$:

$$
\mathcal L_{\mathrm{KL}}(T)=
D_{\mathrm{KL}}(
\operatorname{softmax}(z^{(t)}/T)
\|
\operatorname{softmax}(z^{(s)}/T)).
$$

Không chia logits cho $T$ ở một phía mà quên phía còn lại.

## 6. Tính toán loss bằng PyTorch

### 6.1. Hàm distillation loss cho classification

~~~python
import torch
import torch.nn.functional as F


def distillation_loss(
    student_logits,
    teacher_logits,
    labels,
    temperature=4.0,
    alpha=0.5,
):
    if temperature <= 0:
        raise ValueError("temperature must be positive")

    hard_loss = F.cross_entropy(student_logits, labels)

    student_log_probs = F.log_softmax(
        student_logits / temperature, dim=-1
    )
    teacher_probs = F.softmax(
        teacher_logits / temperature, dim=-1
    )
    kd_loss = F.kl_div(
        student_log_probs,
        teacher_probs,
        reduction="batchmean",
    ) * (temperature ** 2)

    total_loss = alpha * hard_loss + (1.0 - alpha) * kd_loss
    return total_loss, {
        "hard_loss": hard_loss.detach(),
        "kd_loss": kd_loss.detach(),
    }
~~~

Trong PyTorch, KLDivLoss/functional.kl_div nhận log-probabilities của input ở đối số đầu và target probabilities ở đối số thứ hai theo mặc định. Vì vậy, code dùng student log-softmax trước, teacher softmax sau. Reduction batchmean chia tổng KL cho batch size; reduction mean có thể chia thêm theo số classes và tạo scale khác.

### 6.2. Không cập nhật teacher

Teacher thường được cố định:

~~~python
teacher.eval()
for parameter in teacher.parameters():
    parameter.requires_grad_(False)

with torch.no_grad():
    teacher_logits = teacher(inputs)
~~~

eval() đặt các layers như Dropout/BatchNorm ở inference behavior. no_grad() tránh lưu graph teacher và tiết kiệm memory. Nếu teacher có stochastic inference chủ đích, cần định nghĩa rõ có dùng stochastic targets hay lấy trung bình qua nhiều samples.

### 6.3. Một training step

~~~python
def train_step(
    teacher,
    student,
    optimizer,
    inputs,
    labels,
    temperature=4.0,
    alpha=0.5,
):
    teacher.eval()
    student.train()
    optimizer.zero_grad(set_to_none=True)

    with torch.no_grad():
        teacher_logits = teacher(inputs)

    student_logits = student(inputs)
    loss, metrics = distillation_loss(
        student_logits,
        teacher_logits,
        labels,
        temperature=temperature,
        alpha=alpha,
    )
    loss.backward()
    optimizer.step()
    return loss.detach(), metrics
~~~

Ví dụ giả định teacher và student nhận cùng input tensor và có cùng class ordering ở output. Nếu preprocessing khác nhau, phải đưa mỗi model qua đúng transform của nó nhưng vẫn đảm bảo hai outputs ứng với cùng semantic sample.

### 6.4. Kiểm tra shape và class mapping

Teacher logits và student logits cần có cùng số classes và cùng thứ tự class indices. Nếu teacher có class vocabulary khác student, phải định nghĩa mapping hoặc distill trên một shared label space. Không so sánh logits có shape khác nhau trực tiếp bằng KL.

### 6.5. Gradient chỉ đi qua student

Teacher targets nên detached/frozen trong offline distillation. Nếu vô tình để gradient chạy vào teacher, optimizer có thể thay đổi teacher hoặc graph giữ memory không cần thiết. Với online distillation, teacher/student có thể cùng được cập nhật, nhưng update rules cần được mô tả riêng.

## 7. Những dạng tri thức có thể distill

Response-based KD là cách đơn giản nhất, nhưng không phải cách duy nhất.

### 7.1. Logit/response distillation

Student khớp logits hoặc soft probabilities của teacher. Đây là lựa chọn dễ dùng khi teacher và student có cùng output semantics.

Loss có thể là KL trên softmax distributions, MSE logits hoặc regression loss phù hợp. KL với temperature là recipe phổ biến cho classification.

### 7.2. Feature-based distillation

Student khớp intermediate feature maps hoặc hidden representations của teacher:

$$
\mathcal L_{\mathrm{feature}}=
\frac1N\sum_{i=1}^{N}
\|g(h_i^{(s)})-h_i^{(t)}\|_2^2,
$$

trong đó $g$ là projection/alignment module để đưa student feature về shape/dimension của teacher. Projection module có thể được train cùng student hoặc dùng mapping cố định.

Feature distillation có thể truyền thông tin ở nhiều tầng, nhưng yêu cầu chọn layer pairs và alignment. Nếu representations có semantics hoặc dimensions khác nhau, MSE trực tiếp có thể gây mục tiêu không phù hợp.

### 7.3. Attention distillation

Với transformer, có thể khớp attention maps:

$$
\mathcal L_{\mathrm{attn}}=
\sum_{\ell}
\|A_{\ell}^{(s)}-A_{\phi(\ell)}^{(t)}\|_2^2,
$$

trong đó $\phi$ ánh xạ student layer sang teacher layer. Nếu số heads khác nhau, cần chiến lược gộp/chọn heads hoặc projection. Attention weights không phải lúc nào cũng là giải thích đầy đủ của model; matching attention là một training signal, không chứng minh student có reasoning giống teacher.

### 7.4. Relational distillation

Thay vì match feature từng sample, student học quan hệ giữa samples:

- Khoảng cách giữa embeddings.
- Góc giữa vector representations.
- Similarity matrix hoặc neighborhood structure.
- Quan hệ thứ tự/ranking giữa samples.

Ví dụ similarity matrix:

$$
R_{ij}^{(t)}=
\operatorname{sim}(h_i^{(t)},h_j^{(t)}),
\qquad
R_{ij}^{(s)}=
\operatorname{sim}(h_i^{(s)},h_j^{(s)}).
$$

Loss có thể là:

$$
\mathcal L_{\mathrm{rel}}=
\|R^{(s)}-R^{(t)}\|_F^2.
$$

Relational distillation hữu ích khi teacher/student embedding dimensions khác nhau nhưng cấu trúc tương đối có thể so sánh.

### 7.5. Response và feature loss kết hợp

Một objective tổng quát:

$$
\mathcal L=
\alpha\mathcal L_{\mathrm{hard}}
+\beta\mathcal L_{\mathrm{response}}
+\gamma\mathcal L_{\mathrm{feature}}
+\eta\mathcal L_{\mathrm{rel}}.
$$

Các coefficients cần tune và log riêng từng thành phần. Thêm nhiều loss không bảo đảm student tốt hơn; các signals có thể xung đột hoặc over-constrain representations.

## 8. Offline, online và self-distillation

### 8.1. Offline distillation

Offline KD dùng teacher đã train và cố định trước khi train student:

1. Train hoặc chọn teacher checkpoint.
2. Đánh giá teacher trên validation/test.
3. Đóng băng teacher.
4. Tạo teacher logits/features trên training hoặc transfer data.
5. Train student bằng hard labels và/hoặc teacher signals.
6. Đánh giá student độc lập.

Ưu điểm là pipeline đơn giản, teacher targets ổn định và dễ cache. Nhược điểm là teacher không thích nghi khi student thay đổi; lưu toàn bộ logits cho dataset lớn có thể tốn storage.

### 8.2. Online distillation

Online KD train teacher-like peers và student đồng thời hoặc cập nhật các models trong một training process. Mỗi model có thể cung cấp soft targets cho model còn lại:

$$
\mathcal L_i=
\mathcal L_{\mathrm{hard}}^{(i)}
+\lambda
D_{\mathrm{KL}}(
p^{(j)}(T)\|p^{(i)}(T)).
$$

Targets có thể thay đổi theo training step; cần detach teacher-side target hoặc thiết kế gradient flow có chủ đích. Online KD tránh cần một teacher checkpoint lớn đã train trước, nhưng training dynamics phức tạp hơn và teacher signal ban đầu có thể yếu.

### 8.3. Self-distillation

Self-distillation dùng cùng một model family hoặc các phiên bản của một model để truyền tri thức:

- Model sâu/lớn dạy model nông/nhỏ.
- Earlier checkpoint dạy later model.
- Deep layers dạy shallow layers.
- Model được huấn luyện qua nhiều generations, mỗi generation distill từ generation trước.

Self-distillation có thể cải thiện generalization ngay cả khi teacher/student có kích thước tương tự; khi đó mục tiêu không chỉ là nén model.

### 8.4. Ensemble distillation

Teacher là ensemble của $K$ models. Một cách đơn giản lấy trung bình probabilities:

$$
p^{(t)}=
\frac1K\sum_{k=1}^{K}p^{(k)}.
$$

Có thể average logits trước softmax, nhưng average logits và average probabilities không tương đương. Cần nêu rõ cách ensemble và temperature được áp dụng trước hay sau aggregation.

Ensemble targets có thể giảm variance của teacher predictions, nhưng student cần học từ distribution đã tổng hợp; không thể giữ nguyên toàn bộ ensemble behavior trong mọi trường hợp.

### 8.5. Teacher có chất lượng không đồng đều

Nếu teacher yếu ở một class/domain, student có thể kế thừa lỗi. Có thể:

- Dùng hard-label loss mạnh hơn.
- Loại hoặc giảm trọng số samples teacher không đáng tin.
- Dùng confidence-aware weighting đã được kiểm chứng trên validation.
- Dùng nhiều teachers chuyên môn khác nhau.
- Giới hạn distillation vào domain teacher hoạt động tốt.

Không nên loại mọi sample teacher confidence thấp một cách máy móc; các sample khó có thể chứa tín hiệu hữu ích, và confidence cao không bảo đảm prediction đúng.

## 9. Thiết kế student và lựa chọn teacher

### 9.1. Chọn teacher

Teacher cần có performance tốt trên target task và domain. Kiểm tra:

- Validation accuracy/quality.
- Calibration và confidence reliability.
- Performance theo classes/subgroups.
- Robustness với noise/shift liên quan deployment.
- Inference output semantics và preprocessing.

Teacher quá lớn không phải lúc nào cũng là teacher tốt nhất. Một teacher có calibration kém hoặc domain mismatch có thể truyền targets gây hại.

### 9.2. Chọn student

Chọn kiến trúc student theo deployment target:

- Parameter budget.
- Peak memory.
- Batch-1 latency và throughput.
- Supported operators/hardware.
- Power/energy constraints.
- Model update frequency và storage size.

Có thể giảm width/depth, thay attention blocks bằng convolution hoặc dùng architecture mobile-friendly. Student phải có inductive bias và capacity phù hợp với task.

### 9.3. Student quá nhỏ

Nếu capacity không đủ, student không thể tái tạo teacher function trên toàn bộ domain. Khi đó:

- Tăng student width/depth.
- Chọn feature/response losses phù hợp hơn.
- Tập trung vào domain/use cases quan trọng.
- Dùng curriculum hoặc sample weighting.
- Chấp nhận trade-off quality/cost có đo lường.

Distillation không thể tạo ra năng lực vượt quá mọi giới hạn capacity/dữ liệu một cách bảo đảm.

### 9.4. Căn chỉnh output space

Teacher và student cần có cùng target semantics. Nếu output classes khác nhau, cần label mapping. Với sequence models, căn chỉnh vocabulary/tokenization; với detection, căn chỉnh matching giữa predicted boxes/queries; với speech, căn chỉnh blank/token conventions và decoding.

### 9.5. Layer mapping cho feature KD

Nếu teacher có 24 layers và student có 6 layers, có thể chọn teacher layers tương ứng (ví dụ mỗi 4 layers) hoặc học projection/alignment. Không nhất thiết layer cùng index có cùng abstraction level. Nên thử mapping dựa trên validation và phân tích representation.

## 10. Quy trình huấn luyện distillation

Một workflow thực nghiệm có thể tổ chức thành các bước:

1. Xác định deployment budget và quality target.
2. Chọn task, dataset và held-out evaluation split.
3. Train/chọn teacher, đánh giá và đóng băng.
4. Thiết kế student theo hardware/runtime mục tiêu.
5. Chọn transfer data và preprocessing.
6. Chọn response/feature/relational signals.
7. Tune temperature, loss weights và optimizer trên validation.
8. Train student và log từng loss component.
9. Chọn checkpoint theo validation quality và deployment metrics.
10. Export/quantize/compile student nếu cần.
11. Benchmark end-to-end trên target hardware.
12. Kiểm tra calibration, robustness và distribution shifts.

### 10.1. Cache teacher outputs

Với offline KD, có thể cache logits để tránh chạy teacher mỗi epoch. Cần ghi:

- Teacher checkpoint hash/version.
- Dataset sample IDs và preprocessing version.
- Logit dtype, temperature và class order.
- Augmentation policy.
- Mapping giữa cached targets và inputs.

Nếu augmentation thay đổi mỗi epoch, cache logits trên ảnh gốc rồi dùng cho augmented input có thể tạo mismatch. Có thể chạy teacher online cho augmented views hoặc cache theo view cố định.

### 10.2. Augmentation consistency

Nếu input được augment thành $x'$ và teacher target được tính từ $x$, student học mapping giữa hai views khác nhau. Đây có thể là chủ đích consistency training, nhưng cần chắc augmentation giữ label/semantics. Nếu không, teacher target có thể không còn phù hợp.

### 10.3. Loss weight scheduling

Có thể warm up hard-label loss trước rồi tăng KD weight, hoặc điều chỉnh temperature/coefficients theo epochs. Schedules cần được ghi và tune trên validation; không thay đổi target loss giữa các experiments mà không lưu config.

### 10.4. Chọn checkpoint

Không chỉ chọn checkpoint có KD loss nhỏ nhất. KD loss thấp chỉ cho biết student bắt chước teacher distribution tốt hơn theo metric đó; checkpoint cuối cùng phải được chọn dựa trên task validation metric và deployment constraints.

## 11. Distillation theo modality và task

### 11.1. Computer vision

Teacher CNN/ViT cung cấp logits, feature maps, attention maps hoặc object-level outputs. Student có thể là MobileNet-like CNN, compact ViT hoặc hybrid architecture. Với detection/segmentation, cần matching giữa boxes, masks, queries hoặc spatial features.

### 11.2. NLP và language models

Teacher cung cấp token-level logits:

$$
\mathcal L_{\mathrm{tokenKD}}=
\frac{1}{N_{\mathrm{valid}}}
\sum_{t\in\mathrm{valid}}
T^2D_{\mathrm{KL}}(
p_t^{(teacher)}(T)\|
p_t^{(student)}(T)).
$$

Chỉ tính trên valid tokens; mask padding và các vị trí không có loss. Teacher/student cần thống nhất tokenizer hoặc có alignment giữa vocabularies. Sequence-level distillation có thể dùng teacher-generated sequences làm pseudo targets, nhưng cần lọc chất lượng và tránh chỉ học các outputs dễ.

### 11.3. Speech và audio

Distill acoustic model bằng frame-level posterior distributions, hidden states hoặc sequence-level logits. Cần căn chỉnh frame rates, subsampling, blank symbols, vocabulary và sequence lengths. Teacher transcript có thể được dùng như pseudo labels, nhưng ASR errors của teacher sẽ truyền sang student nếu không có kiểm tra.

### 11.4. Time series

Teacher forecasting model có thể truyền phân phối dự báo, quantiles, latent representations hoặc multi-horizon predictions. Student cần căn chỉnh horizons, time windows, normalization và missing-value masks. Distillation loss nên phản ánh uncertainty/forecast distribution nếu task cần prediction intervals.

### 11.5. Graph neural networks

Teacher có thể truyền node/graph logits, node embeddings, neighborhood relations hoặc edge scores. Cần giữ mapping node IDs và graph batches. Khi student dùng message-passing depth khác teacher, relational/embedding losses có thể phù hợp hơn feature-wise MSE.

### 11.6. Multi-task và multimodal models

Teacher có thể truyền nhiều output heads hoặc shared embeddings. Distillation loss cần cân bằng tasks/modalities, tránh task có nhiều tokens/nodes lấn át task nhỏ hơn. Cần mask missing modalities và căn chỉnh paired samples.

## 12. Distillation với soft targets không nhãn

Khi không có ground-truth labels, teacher có thể gán soft targets cho transfer data:

$$
\mathcal L_{\mathrm{unlabeled}}=
T^2D_{\mathrm{KL}}(
p^{(teacher)}(T)\|
p^{(student)}(T)).
$$

### 12.1. Khi nào hữu ích?

- Dataset có nhiều unlabeled samples cùng domain.
- Teacher có performance tốt và calibration phù hợp.
- Student cần bắt chước behavior trên deployment inputs.
- Labels đắt hoặc khó thu thập.

### 12.2. Rủi ro pseudo-targets

Nếu teacher sai, student có thể củng cố lỗi. Nếu transfer data lệch domain, teacher distribution không đáng tin. Có thể dùng confidence filtering/weighting, nhưng cần đo coverage và quality theo subgroup để tránh bỏ sót các trường hợp hiếm.

### 12.3. Confidence-weighted distillation

Một dạng weighted objective:

$$
\mathcal L=
\frac{\sum_i w_i\,
D_{\mathrm{KL}}(p_i^{(t)}\|p_i^{(s)})}
{\sum_i w_i+\varepsilon},
$$

trong đó $w_i$ được xác định từ teacher confidence, uncertainty hoặc một criterion đã chọn. Cần tránh chọn weights dựa vào test labels hoặc dùng confidence như proxy cho correctness mà không kiểm định.

## 13. Feature distillation bằng projection

Khi teacher và student có hidden dimensions khác nhau, một projection layer có thể căn chỉnh representations.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class FeatureDistiller(nn.Module):
    def __init__(self, student_dim, teacher_dim):
        super().__init__()
        self.projection = nn.Linear(student_dim, teacher_dim)

    def forward(self, student_features, teacher_features):
        projected = self.projection(student_features)
        projected = F.normalize(projected, dim=-1)
        target = F.normalize(teacher_features.detach(), dim=-1)
        return F.mse_loss(projected, target)
~~~

Projection parameters là một phần của training objective và không nhất thiết được đưa vào deployed student. Nếu student architecture cần projection để inference thì phải tính cả chi phí đó trong deployment benchmark.

### 13.1. Chọn layer pairs

Chọn layer pairs theo depth, receptive field hoặc chức năng representation. Có thể:

- Ghép shallow student layers với shallow teacher layers.
- Ghép theo tỷ lệ depth.
- Chọn một số teacher layers có feature quality tốt.
- Học projection riêng cho từng cặp.

Không bắt buộc distill mọi layer. Nhiều intermediate losses có thể làm tăng compute và gây xung đột với task loss.

### 13.2. Feature normalization

MSE trên raw features có thể bị chi phối bởi scale. Normalize features, dùng cosine distance hoặc match centered representations có thể ổn định hơn. Chọn metric theo mục tiêu và kiểm tra feature norms/variance trong training.

## 14. Token-level distillation có masking

Với language model, logits có shape [batch, sequence, vocabulary]. Cần tính KL cho từng token hợp lệ rồi chia cho số valid tokens:

~~~python
import torch
import torch.nn.functional as F


def token_distillation_loss(
    student_logits,
    teacher_logits,
    attention_mask,
    temperature=2.0,
):
    student_log_probs = F.log_softmax(
        student_logits / temperature, dim=-1
    )
    teacher_probs = F.softmax(
        teacher_logits / temperature, dim=-1
    )

    token_kl = F.kl_div(
        student_log_probs,
        teacher_probs,
        reduction="none",
    ).sum(dim=-1)

    mask = attention_mask.to(token_kl.dtype)
    loss = (token_kl * mask).sum() / mask.sum().clamp_min(1.0)
    return loss * (temperature ** 2)
~~~

Code giả định teacher/student logits đã được căn chỉnh cùng vocabulary và sequence positions; attention_mask đánh dấu đúng các tokens được tính loss. Với causal language models, cần thống nhất shift giữa logits và target positions. Nếu teacher/student tokenizers khác nhau, phải xây token alignment trước khi so sánh phân phối.

## 15. Đánh giá student và lợi ích nén thực tế

Distillation thành công khi student đạt trade-off tốt hơn cho deployment objective. KD loss thấp không đủ để kết luận.

### 15.1. Task quality

Tùy task, đo:

- Classification: accuracy, macro-F1, per-class recall.
- Detection: mAP và localization quality.
- Segmentation: mIoU/Dice.
- Language: perplexity, exact match, task-specific score.
- Speech: word/character error rate.
- Forecasting: MAE/RMSE, quantile loss và interval coverage.
- Graph: node/graph classification hoặc link prediction metrics.

So sánh student với teacher và student baseline được train trực tiếp bằng hard labels.

### 15.2. Model size và memory

Ghi parameter count, checkpoint size, peak inference memory và activation memory. File size phụ thuộc dtype, serialization format và metadata; parameter count không thể thay thế đo file size.

### 15.3. Latency và throughput

Benchmark trên đúng target hardware/runtime:

- Batch-1 latency và p50/p95/p99.
- Throughput ở batch sizes triển khai.
- Warm-up và synchronization policy.
- Preprocessing, postprocessing và data transfer.
- Export/compiler/runtime settings.

Model ít parameters hơn có thể chậm hơn nếu operator không được tối ưu hoặc memory access kém. Đo end-to-end thay vì chỉ forward kernel khi ứng dụng bao gồm preprocessing/postprocessing.

### 15.4. Energy và cost

Nếu mục tiêu là edge/mobile/cloud cost, đo energy per inference, power draw hoặc cost per 1.000 requests trong điều kiện workload đại diện. Không suy ra energy savings trực tiếp từ FLOPs hoặc parameter count.

### 15.5. Calibration và uncertainty

Student có thể có accuracy gần teacher nhưng confidence khác đáng kể. Đo Expected Calibration Error (ECE), Brier score hoặc negative log-likelihood khi confidence được dùng để ra quyết định. Có thể cần temperature scaling sau distillation; calibration temperature cho inference khác distillation temperature trong training.

### 15.6. Robustness và distribution shift

Kiểm tra performance trên corruptions, domain shifts, rare classes và edge cases. Student học teacher outputs trên training distribution không bảo đảm giữ robustness ngoài distribution. Nếu ứng dụng yêu cầu reliability, đánh giá selective prediction/abstention và confidence failures.

### 15.7. So sánh công bằng

Ít nhất nên có ba baseline:

1. Teacher.
2. Student train trực tiếp bằng hard labels.
3. Student train bằng distillation.

Giữ cùng student architecture, training data, optimization budget và evaluation protocol cho hai student baselines. Nếu distillation dùng thêm unlabeled data hoặc compute teacher outputs, ghi rõ additional data/compute.

### 15.8. Bảng báo cáo gợi ý

| Nhóm | Metrics |
| --- | --- |
| Quality | Task score, per-class/subgroup performance |
| Compression | Parameters, checkpoint size, dtype |
| Runtime | p50/p95 latency, throughput, warm-up |
| Memory | Peak inference memory, activation memory |
| Cost | Energy/inference hoặc cost/request nếu đo được |
| Reliability | Calibration, robustness, OOD behavior |
| Training | KD/hard loss, epochs, compute, data sources |

## 16. Ví dụ số: kết hợp hard và soft losses

Giả sử student có:

$$
\mathcal L_{\mathrm{hard}}=0,80,
\qquad
\mathcal L_{\mathrm{KD}}=0,30,
\qquad
\alpha=0,4.
$$

Combined loss:

$$
\mathcal L_{\mathrm{total}}
=0,4(0,80)+0,6(0,30)
=0,32+0,18=0,50.
$$

Nếu thay $\alpha=0,8$:

$$
\mathcal L_{\mathrm{total}}
=0,8(0,80)+0,2(0,30)
=0,70.
$$

Con số loss thấp hơn không tự động đồng nghĩa student tốt hơn; scale hai losses và validation task metric mới quyết định.

## 17. Case study: distill image classifier cho thiết bị edge

Một nhóm có teacher vision model 80 triệu parameters đạt accuracy cao trên ảnh kiểm tra chất lượng sản phẩm. Ứng dụng cần chạy trên thiết bị edge có giới hạn RAM và yêu cầu phản hồi nhanh. Nhóm thiết kế student CNN 8 triệu parameters.

### 17.1. Mục tiêu và dữ liệu

- Teacher đã train và được khóa checkpoint.
- Student có cùng class vocabulary.
- Transfer data gồm ảnh có nhãn và một tập ảnh in-domain chưa gán nhãn.
- Evaluation set tách riêng theo thời gian/lô sản phẩm để hạn chế leakage.
- Deployment benchmark chạy trên thiết bị edge mục tiêu.

### 17.2. Baselines

Train student A chỉ bằng cross-entropy trên labeled data. Train student B cùng kiến trúc, optimizer và budget nhưng thêm teacher soft targets trên labeled và unlabeled data. Teacher là reference quality, không phải deployed model.

### 17.3. Tune distillation

Sweep temperature $T$ và hard-loss weight $\alpha$ trên validation. Bắt đầu với response-based KD; nếu student thiếu spatial representations, thử feature matching ở một số intermediate blocks. Cache logits chỉ cho views cố định; nếu dùng random augmentations, tính teacher outputs trên augmented inputs hoặc xác định consistency objective rõ ràng.

### 17.4. Đánh giá

Đo accuracy/macro-F1 và per-class recall; checkpoint size; peak RAM; batch-1 p50/p95 latency; throughput; calibration; performance trên blur, lighting changes và lô sản phẩm mới. Đo cả end-to-end pipeline gồm resize/normalize và postprocessing.

### 17.5. Quyết định

Chọn student B nếu nó cải thiện quality hoặc giữ quality tốt hơn student A trong khi đáp ứng latency/memory budget. Nếu KD không cải thiện, kiểm tra teacher calibration, transfer-data coverage, temperature, loss scales và student capacity. Nếu student đạt accuracy nhưng p95 latency không đạt, cần tối ưu architecture/runtime thay vì chỉ tăng KD weight.

Case study minh họa cách thiết kế so sánh; các con số và kết quả cần được đo trên dataset/thiết bị thật trước khi đưa ra kết luận triển khai.

## 18. Các lỗi thường gặp

1. **Không đánh giá teacher trước distillation:** teacher yếu hoặc domain-mismatched truyền tín hiệu sai.
2. **Nhầm logits với probabilities:** KL cần phân phối hợp lệ; logits phải qua softmax/log-softmax phù hợp.
3. **Dùng temperature khác nhau ở teacher và student:** hai distributions không còn cùng định nghĩa.
4. **Quên hệ số $T^2$ mà không tune lại loss weights:** KD gradient scale có thể quá nhỏ.
5. **Đảo chiều KL:** dùng student làm target và teacher làm prediction ngoài ý muốn.
6. **Dùng KLDivLoss sai convention:** truyền probabilities vào input thay vì log-probabilities theo API.
7. **Dùng reduction không phù hợp:** mean và batchmean tạo scale khác nhau.
8. **Để gradient chạy vào teacher trong offline KD:** tốn memory/compute và có thể thay đổi teacher.
9. **Quên teacher.eval():** Dropout/BatchNorm tạo targets không ổn định.
10. **Sai class order:** teacher và student logits cùng shape nhưng class indices khác nghĩa.
11. **Student và teacher nhận preprocessing không tương ứng:** outputs không còn gắn với cùng semantic input.
12. **Chỉ dùng KD loss:** student có thể bắt chước lỗi teacher; hard labels thường là tín hiệu bổ sung quan trọng.
13. **Teacher quá tự tin hoặc calibration kém:** soft targets có thể quá sắc và thiếu tin cậy.
14. **Temperature quá cao:** distributions gần uniform, mất phân biệt.
15. **Temperature quá thấp:** soft targets gần one-hot, mất dark knowledge.
16. **Student capacity quá nhỏ:** không thể mô phỏng teacher trong domain rộng.
17. **Feature MSE giữa tensors chưa căn chỉnh:** dimensions, spatial sizes hoặc semantic levels khác nhau.
18. **Distill mọi layer mà không kiểm tra:** thêm losses có thể gây xung đột và tăng compute.
19. **Cache logits rồi dùng sai augmentation:** targets không tương ứng với input student thấy.
20. **Token KD không mask padding:** padding positions làm sai objective.
21. **Không căn tokenizer/vocabulary:** teacher/student token distributions không cùng output space.
22. **Chỉ báo parameter count:** không đo latency, memory và operator support trên target device.
23. **Chỉ so student với teacher:** không có student hard-label baseline để xác định KD có ích không.
24. **Chọn checkpoint theo KD loss thấp nhất:** bỏ qua task validation metrics.
25. **Dùng test set để tune temperature/alpha:** tạo leakage vào final evaluation.
26. **Bỏ qua calibration và subgroup errors:** average accuracy che giấu reliability regressions.
27. **Giả định distillation luôn giảm model size:** student architecture phải thực sự nhỏ/hiệu quả hơn.
28. **Không ghi additional teacher compute/data:** báo cáo không phản ánh đầy đủ cost của quá trình distill.

## 19. Bài tập tự luyện

### Bài A — Temperature

Teacher logits là $[3,1,0]$. Giải thích định tính sự thay đổi softmax khi temperature tăng từ 1 lên 3. Vì sao xác suất của class không đứng đầu trở nên hữu ích hơn cho KD?

### Bài B — Combined loss

Student có hard loss 0,6 và KD loss 0,2. Với $\alpha=0,7$, tính total loss theo công thức trong bài.

### Bài C — KL direction

Trong distillation, tại sao dùng $D_{\mathrm{KL}}(p^{(teacher)}\|p^{(student)})$? Đối số nào là target distribution khi dùng PyTorch kl_div với input log-probabilities?

### Bài D — Temperature scaling

Một recipe dùng $T=4$. Nếu KD loss trước nhân temperature squared là 0,025, giá trị sau nhân $T^2$ là bao nhiêu? Hệ số này có thay hard-label CE không?

### Bài E — Memory và deployment

Teacher có 120 triệu parameters, student có 12 triệu parameters. Vì sao chưa thể kết luận student nhanh hơn 10 lần? Nêu ít nhất bốn phép đo deployment cần có.

### Bài F — Unlabeled transfer data

Teacher đạt accuracy tốt trên validation in-domain nhưng transfer data chứa nhiều ảnh từ domain mới. Nêu rủi ro và cách kiểm tra trước khi dùng soft targets.

### Bài G — Token-level KD

Student và teacher có logits shape [batch, sequence, vocabulary]. Cần xử lý những vấn đề gì trước khi tính KL? Vì sao phải mask padding?

### Bài H — Chọn phương pháp

Teacher và student có hidden dimensions khác nhau nhưng cùng output classes. Nên bắt đầu bằng response-based hay feature-based KD? Khi nào projection layer hữu ích?

### Đáp án tự đối chiếu

**A.** Temperature lớn chia logits cho số lớn hơn trước softmax, làm phân phối phẳng hơn; các class phụ có xác suất đủ lớn để truyền quan hệ tương đối giữa classes thay vì gần bằng zero.

**B.** $\mathcal L=0,7(0,6)+0,3(0,2)=0,42+0,06=0,48$.

**C.** Teacher là phân phối mục tiêu, student là phân phối cần học. Với PyTorch kl_div, input là student log-probabilities và target là teacher probabilities theo convention mặc định.

**D.** $0,025\times4^2=0,4$. Hệ số $T^2$ chỉ scale KD term, không thay hard-label CE; combined objective vẫn có loss weights riêng.

**E.** Parameter count không phản ánh operator efficiency, memory bandwidth, kernel support, activation size, preprocessing, batch size hoặc runtime. Cần đo batch-1 p50/p95 latency, throughput, peak memory, model file size và energy/cost trên target hardware.

**F.** Teacher có thể sai hoặc overconfident trên domain mới; student sẽ học pseudo-target sai. Kiểm tra domain coverage, confidence/calibration, subgroup predictions, sample audit và performance trên labeled validation subset của domain mới; cân nhắc giảm trọng số hoặc loại samples theo criterion đã kiểm định.

**G.** Căn tokenizer/vocabulary, class/token ordering, sequence alignment, causal shift, dtype và temperature; mask padding/invalid positions để KL chỉ tính trên valid tokens, chia cho số valid tokens.

**H.** Bắt đầu bằng response-based KD vì output classes đã cùng semantics và không cần hidden alignment. Projection hữu ích khi muốn thêm feature KD và cần đưa student features về teacher dimension/space.

## 20. Checklist triển khai knowledge distillation

- [ ] Xác định deployment budget và task quality target.
- [ ] Đánh giá teacher trên validation data và domain mục tiêu.
- [ ] Kiểm tra teacher calibration và subgroup behavior.
- [ ] Đóng băng teacher cho offline distillation.
- [ ] Chọn student architecture theo hardware/runtime.
- [ ] Xác minh teacher/student output semantics và class mapping.
- [ ] Chọn labeled/unlabeled transfer data có coverage phù hợp.
- [ ] Định nghĩa preprocessing và augmentation consistency.
- [ ] Chọn response, feature, attention hoặc relational signals.
- [ ] Chọn temperature và ghi rõ cách áp dụng.
- [ ] Kết hợp hard-label loss và KD loss với weights rõ ràng.
- [ ] Dùng đúng KL direction, log-softmax/softmax và reduction.
- [ ] Nhân $T^2$ theo recipe đã chọn và tune loss scales.
- [ ] Dùng no_grad/eval cho frozen teacher.
- [ ] Mask padding/invalid positions trong sequence distillation.
- [ ] Log từng loss component và validation task metrics.
- [ ] So sánh teacher, student hard-label baseline và student KD.
- [ ] Đo parameters, checkpoint size, peak memory và end-to-end latency.
- [ ] Đánh giá calibration, robustness và distribution shifts.
- [ ] Ghi thêm teacher compute/data và toàn bộ training config.

**Kết luận:** Knowledge distillation huấn luyện student học từ soft targets, logits hoặc representations của teacher, thường kết hợp với hard-label supervision. Temperature làm mềm phân phối; KL divergence đo khác biệt giữa teacher và student, thường được scale bằng $T^2$ để cân bằng gradient. Response, feature, attention và relational distillation truyền các dạng tri thức khác nhau; offline, online và self-distillation có trade-offs riêng. Giá trị nén chỉ được xác nhận khi student giữ chất lượng cần thiết và cải thiện chi phí triển khai thực tế. Trong **AI_DEEP_LEARNING**, hãy đánh giá đồng thời task quality, calibration, memory, latency, throughput và robustness trên đúng deployment environment.
