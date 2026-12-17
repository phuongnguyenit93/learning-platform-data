# Distillation theo logits, đặc trưng và mục tiêu tác vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích knowledge distillation và vai trò teacher–student trong nén mô hình.
2. Phân biệt distillation theo logits, đặc trưng trung gian và mục tiêu tác vụ.
3. Tính soft targets bằng temperature và xây dựng KL-divergence loss đúng chiều.
4. Kết hợp distillation loss với supervised task loss và điều chỉnh các hệ số.
5. Thiết kế feature matching khi teacher và student khác số tầng, số kênh hoặc kích thước không gian.
6. Chọn tín hiệu distillation cho classification, detection, segmentation, regression và sequence modeling.
7. Xử lý token masks, padding, class mapping và các trường hợp teacher/student không đồng nhất.
8. Triển khai PyTorch cho logits KD, feature KD và task-aware KD.
9. Đánh giá student theo quality, latency, throughput, memory và chi phí triển khai.

Bài thuộc chương **Nén mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Knowledge distillation (KD) chuyển một phần kiến thức từ mô hình teacher sang student nhỏ hơn hoặc rẻ hơn. Thay vì chỉ học từ nhãn cứng, student có thể học phân phối dự đoán, biểu diễn trung gian và cấu trúc đầu ra mà teacher tạo ra. Distillation là một cách nén mô hình; hiệu quả thực tế phải được kiểm tra trên workload triển khai.

> **Ý chính:** Logits KD truyền thông tin về phân phối giữa các lớp; feature KD truyền cấu trúc biểu diễn ở các tầng; task-aware KD truyền tín hiệu phù hợp với cấu trúc và loss của tác vụ. Ba loại tín hiệu có thể kết hợp, nhưng mỗi tín hiệu cần được căn chỉnh đúng và có hệ số loss hợp lý. Teacher thường được đóng băng; student vẫn cần được đánh giá trên dữ liệu độc lập bằng cả chất lượng và chi phí inference.

## 1. Knowledge distillation là gì?

Giả sử teacher \(f_T\) và student \(f_S\) nhận cùng input \(x\):

\[
z_T=f_T(x),\qquad z_S=f_S(x).
\]

Teacher thường lớn hơn, có capacity cao hơn hoặc được huấn luyện trước. Student có thể ít layers, ít channels, hidden dimension nhỏ hơn hoặc dùng kiến trúc phù hợp triển khai hơn.

Mục tiêu là tối ưu student bằng nhiều nguồn supervision:

\[
\mathcal L_{\mathrm{total}}=
\lambda_{\mathrm{task}}\mathcal L_{\mathrm{task}}+
\lambda_{\mathrm{logit}}\mathcal L_{\mathrm{logit}}+
\lambda_{\mathrm{feat}}\mathcal L_{\mathrm{feat}}+
\lambda_{\mathrm{aux}}\mathcal L_{\mathrm{aux}}.
\]

Các hệ số \(\lambda\) cân bằng những mục tiêu có scale và ý nghĩa khác nhau. Không phải bài toán nào cũng cần tất cả thành phần.

### 1.1. Teacher và student

- **Teacher:** cung cấp logits, hidden representations hoặc task outputs làm tín hiệu hướng dẫn.
- **Student:** mô hình cần nén; nhận gradient từ các loss được thiết kế.
- **Training data:** có thể là dữ liệu gán nhãn, dữ liệu không nhãn hoặc dữ liệu bổ sung phù hợp với mục tiêu.
- **Distillation objective:** quy định student bắt chước teacher ở mức nào và đồng thời tối ưu task thật ra sao.

Teacher thường được đặt ở eval mode và chạy trong no_grad hoặc inference_mode. Không cập nhật teacher weights trong quá trình distillation thông thường. Nếu teacher là EMA teacher hoặc online teacher cùng thay đổi, đó là protocol khác và cần mô tả rõ.

### 1.2. Offline và online distillation

**Offline distillation:** teacher đã được huấn luyện và đóng băng trước khi train student. Đây là thiết lập phổ biến, dễ tái lập.

**Online distillation:** teacher/student hoặc nhiều student học đồng thời, có thể trao đổi dự đoán trong quá trình training. Cần kiểm soát việc teacher thay đổi theo thời gian và xác định gradient flow giữa các nhánh.

**Self-distillation:** một mô hình hoặc các phiên bản/tầng của cùng kiến trúc đóng vai trò teacher và student. Student có thể học từ checkpoint trước, EMA weights hoặc tầng sâu hơn.

## 2. Distillation theo logits

Với classification có \(C\) classes, teacher và student tạo logits:

\[
z_T,z_S\in\mathbb R^C.
\]

Softmax với temperature \(T>0\):

\[
p_T^{(T)}(i)=
\frac{\exp(z_{T,i}/T)}
{\sum_{j=1}^{C}\exp(z_{T,j}/T)},
\]

\[
p_S^{(T)}(i)=
\frac{\exp(z_{S,i}/T)}
{\sum_{j=1}^{C}\exp(z_{S,j}/T)}.
\]

Khi \(T=1\), đây là softmax thông thường. Khi T lớn hơn, phân phối mềm hơn, làm lộ ra tương quan giữa các lớp ngoài lớp có xác suất lớn nhất.

### 2.1. Vì sao soft targets hữu ích?

Giả sử một ảnh chó có teacher probabilities:

| Lớp | Xác suất teacher |
|---|---:|
| Chó | 0,72 |
| Sói | 0,18 |
| Cáo | 0,07 |
| Xe | 0,03 |

Hard label chỉ cho biết lớp đúng là chó. Soft targets còn cho biết teacher xem chó gần sói hơn cáo và xe. Student có thể học cấu trúc tương đối đó, nếu teacher đủ đáng tin cậy và quan hệ này phù hợp với tác vụ.

Soft targets không tự động là chân lý. Nếu teacher sai hoặc quá tự tin, student có thể học lại lỗi của teacher.

### 2.2. KL-divergence loss

Distillation loss thường dùng:

\[
\boxed{
\mathcal L_{\mathrm{KD}}=
T^2D_{\mathrm{KL}}
\left(p_T^{(T)}\parallel p_S^{(T)}\right).
}
\]

Với batch size B, reduction batchmean:

\[
D_{\mathrm{KL}}(p_T\parallel p_S)=
\frac{1}{B}\sum_{b=1}^{B}
\sum_{i=1}^{C}
p_{T,b,i}\log
\frac{p_{T,b,i}}{p_{S,b,i}}.
\]

Trong PyTorch, F.kl_div nhận log-probabilities của student làm input và probabilities của teacher làm target. Đảo hai đối số sẽ thay đổi chiều KL và mục tiêu tối ưu.

### 2.3. Vì sao nhân \(T^2\)?

Khi temperature tăng, gradient của softmax theo logits thường giảm độ lớn theo scale liên quan đến \(1/T\). Nhân loss với \(T^2\) giúp bù scale gradient để distillation signal không bị yếu đi quá mức khi dùng temperature cao. Đây là quy ước phổ biến; vẫn cần tune T và hệ số KD theo bài toán.

### 2.4. Kết hợp hard-label loss

Với nhãn cứng \(y\), supervised loss thường là cross entropy:

\[
\mathcal L_{\mathrm{CE}}=
-\log p_S(y\mid x).
\]

Loss kết hợp:

\[
\boxed{
\mathcal L=
\alpha T^2D_{\mathrm{KL}}(p_T^{(T)}\parallel p_S^{(T)})
+(1-\alpha)\mathcal L_{\mathrm{CE}}.
}
\]

Trong đó \(0\le\alpha\le1\). Alpha lớn nhấn mạnh teacher; alpha nhỏ nhấn mạnh nhãn thật. Nếu teacher không ổn định hoặc dữ liệu nhãn đáng tin cậy, giảm alpha có thể hợp lý. Không có một alpha hay temperature tốt cho mọi dataset.

## 3. PyTorch: logits distillation cho classification

Ví dụ giả định teacher và student trả về logits có cùng class order và shape [B, C]. Teacher đã huấn luyện, student đang train. Hàm loss dưới đây kiểm tra shape và temperature, chạy teacher không gradient và trả các thành phần loss để logging.

~~~python
import torch
import torch.nn.functional as F


def logits_distillation_loss(
    student_logits,
    teacher_logits,
    labels,
    temperature=4.0,
    alpha=0.5,
):
    if temperature <= 0:
        raise ValueError("temperature phải lớn hơn 0")
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha phải thuộc [0, 1]")
    if student_logits.shape != teacher_logits.shape:
        raise ValueError("teacher/student logits phải cùng shape và class order")
    if student_logits.device != teacher_logits.device:
        raise ValueError("teacher/student logits phải cùng device")
    labels = labels.to(student_logits.device)

    log_p_student = F.log_softmax(
        student_logits / temperature, dim=-1
    )
    p_teacher = F.softmax(
        teacher_logits.detach() / temperature, dim=-1
    )
    kd_loss = F.kl_div(
        log_p_student,
        p_teacher,
        reduction="batchmean",
    ) * (temperature ** 2)
    task_loss = F.cross_entropy(student_logits, labels)
    total_loss = alpha * kd_loss + (1.0 - alpha) * task_loss
    return total_loss, {
        "kd_loss": kd_loss.detach(),
        "task_loss": task_loss.detach(),
    }


def distillation_step(
    teacher,
    student,
    inputs,
    labels,
    optimizer,
    temperature=4.0,
    alpha=0.5,
):
    teacher.eval()
    student.train()
    optimizer.zero_grad(set_to_none=True)

    with torch.no_grad():
        teacher_logits = teacher(inputs)
    student_logits = student(inputs)
    loss, parts = logits_distillation_loss(
        student_logits,
        teacher_logits,
        labels,
        temperature=temperature,
        alpha=alpha,
    )
    loss.backward()
    optimizer.step()
    return float(loss.detach()), parts
~~~

Trong code, teacher logits được detach để bảo đảm gradient chỉ cập nhật student. Với teacher lớn, có thể chạy teacher trên device riêng hoặc cache logits nếu dataset cố định và chi phí storage hợp lý. Khi cache, phải gắn logits với sample IDs và version/checkpoint của teacher.

## 4. Chọn temperature và alpha

Temperature điều khiển độ mềm của phân phối:

- T quá thấp: teacher gần như one-hot, distillation gần hard-label imitation.
- T vừa phải: giữ thêm thông tin về lớp cạnh tranh.
- T quá cao: phân phối quá phẳng, tín hiệu phân biệt có thể yếu.

Alpha điều khiển mức tin cậy tương đối vào teacher:

- Alpha thấp: supervised labels chi phối.
- Alpha cao: student bám teacher nhiều hơn.
- Alpha bằng 0: không còn logits KD.
- Alpha bằng 1: không dùng hard-label loss trong công thức kết hợp.

Nên chọn T và alpha bằng validation, đồng thời theo dõi cả task loss và KD loss. Hai loss có scale khác nhau; nếu một loss lớn hơn nhiều, hệ số danh nghĩa 0,5 không có nghĩa đóng góp gradient cân bằng.

### 4.1. Lịch temperature hoặc alpha

Có thể cố định T/alpha trong toàn bộ training hoặc thay đổi theo epoch:

- Bắt đầu với KD weight thấp rồi tăng khi student đã học được task cơ bản.
- Giảm KD weight ở giai đoạn cuối để ưu tiên labels.
- Dùng temperature khác nhau cho từng nhóm classes nếu có lý do và protocol rõ.

Đây là lựa chọn thực nghiệm, không phải quy tắc bắt buộc. So sánh schedules trên validation và giữ test set cho đánh giá cuối.

## 5. Distillation theo đặc trưng (feature distillation)

Teacher có thể tạo hidden representations ở các tầng:

\[
h_T^{(l)}=f_T^{(l)}(x),\qquad
h_S^{(k)}=f_S^{(k)}(x).
\]

Feature KD yêu cầu student giữ một số quan hệ hoặc thông tin trong biểu diễn của teacher. Ví dụ loss L2:

\[
\mathcal L_{\mathrm{feat}}=
\frac{1}{N}\|g_\phi(h_S)-h_T\|_2^2,
\]

trong đó \(g_\phi\) là projection/adapter ánh xạ feature student sang không gian teacher.

### 5.1. Khi nào matching trực tiếp phù hợp?

Matching trực tiếp có thể phù hợp nếu:

- Teacher và student có cùng feature dimension.
- Spatial resolution/token positions tương thích.
- Hai tầng được chọn có chức năng gần nhau.
- Cách pooling và normalization giống nhau.

Nếu dimensions khác nhau, dùng linear projection, 1×1 convolution hoặc MLP adapter. Nếu spatial sizes khác, có thể resize/align nhưng phải cân nhắc mất thông tin. Nếu tokenizations khác nhau, cần alignment theo token, span hoặc pooled representation.

### 5.2. Chọn tầng để distill

Không nên mặc định ghép layer số 3 của teacher với layer số 3 của student. Kiến trúc khác nhau có độ sâu và semantics khác nhau. Có thể ghép:

- Early features với local patterns.
- Intermediate features với part/object/context representations.
- Late features với semantic/task-specific representations.

Chọn layer pairs dựa trên kiến trúc, probe hoặc validation performance. Quá nhiều feature losses có thể làm student bị ép bắt chước chi tiết không cần thiết và giảm khả năng học representation riêng phù hợp với capacity nhỏ hơn.

### 5.3. Các dạng feature loss

| Loss | Cách so sánh | Lưu ý |
|---|---|---|
| MSE/L2 | Giá trị feature sau alignment | Nhạy với scale |
| Smooth L1 | Sai khác feature với penalty ít nhạy outlier hơn | Chọn beta |
| Cosine loss | Hướng vector feature | Thường normalize trước |
| Attention transfer | Spatial/channel attention maps | Giữ cấu trúc quan trọng thay vì giá trị thô |
| Relation loss | Khoảng cách/angles giữa samples | Truyền hình học batch-level |
| Gram/style loss | Quan hệ giữa channels/features | Có thể tốn memory |

Feature matching không nhất thiết phải tái tạo chính xác mọi activation. Student có thể dùng biểu diễn khác nhưng vẫn giải quyết task tốt. Vì vậy, feature loss nên là auxiliary signal, không phải mục tiêu duy nhất nếu mục tiêu cuối là task performance.

## 6. PyTorch: feature distillation với projection

Ví dụ dưới đây giả định teacher trả feature map [B, C_T, H_T, W_T], student trả [B, C_S, H_S, W_S]. Projection 1×1 conv ánh xạ student channels sang teacher channels; interpolate đưa spatial size về cùng kích thước. Adapter parameters phải được thêm vào optimizer.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class FeatureProjector(nn.Module):
    def __init__(self, student_channels, teacher_channels):
        super().__init__()
        self.proj = nn.Conv2d(
            student_channels, teacher_channels, kernel_size=1
        )

    def forward(self, student_feature, target_size):
        projected = self.proj(student_feature)
        if projected.shape[-2:] != target_size:
            projected = F.interpolate(
                projected,
                size=target_size,
                mode="bilinear",
                align_corners=False,
            )
        return projected


def feature_distillation_loss(
    student_feature,
    teacher_feature,
    projector,
):
    aligned = projector(
        student_feature, teacher_feature.shape[-2:]
    )
    if aligned.shape != teacher_feature.shape:
        raise ValueError("feature shapes vẫn không khớp sau projection")
    if aligned.device != teacher_feature.device:
        raise ValueError("teacher/student features phải cùng device")
    return F.mse_loss(aligned, teacher_feature.detach())
~~~

Khởi tạo optimizer với cả student và projector:

~~~python
student = StudentModel()
teacher = TeacherModel()
projector = FeatureProjector(
    student_channels=student_feature_channels,
    teacher_channels=teacher_feature_channels,
)

optimizer = torch.optim.AdamW(
    list(student.parameters()) + list(projector.parameters()),
    lr=learning_rate,
)

teacher.eval()
with torch.no_grad():
    teacher_feature = teacher.forward_features(images)
student_feature = student.forward_features(images)
feat_loss = feature_distillation_loss(
    student_feature, teacher_feature, projector
)
~~~

Tên forward_features là interface minh họa; thay bằng API trích xuất feature thực tế của model. Với Transformer, feature có thể là [B, tokens, D]; cần xác định có bỏ CLS token, padding tokens hoặc special tokens hay không. Không resize/interpolate token axis như ảnh nếu không có alignment semantics.

## 7. Attention transfer và relation distillation

### 7.1. Attention transfer

Thay vì bắt chước toàn bộ feature map, attention transfer có thể so sánh bản đồ mức độ quan trọng theo spatial positions. Một cách đơn giản là tổng hợp bình phương activation theo channel:

\[
A(F)_{b,h,w}=
\sum_c |F_{b,c,h,w}|^p,
\]

sau đó normalize và tối ưu khoảng cách giữa attention maps teacher/student. Cách này truyền vùng mà mạng chú ý nhiều hơn, không yêu cầu feature channels giống nhau. Vẫn cần align spatial resolution.

### 7.2. Relation-based distillation

Có thể truyền quan hệ giữa các samples thay vì matching từng vector:

- Pairwise distances: hai samples gần/xa nhau như thế nào.
- Pairwise similarities: góc hoặc cosine similarities.
- Triplet relations: anchor gần positive hơn negative.
- Relational angles: hình học của triples trong embedding space.

Ví dụ, nếu teacher tạo similarity matrix \(S_T\) và student tạo \(S_S\), có thể dùng:

\[
\mathcal L_{\mathrm{rel}}=
\|S_T-S_S\|_F^2.
\]

Relation KD hữu ích khi feature dimensions khác nhau hoặc student không cần giữ đúng coordinate system của teacher. Chi phí pairwise matrix tăng theo batch size bình phương, nên cần kiểm soát batch size hoặc sampling pairs.

## 8. Distillation theo mục tiêu tác vụ (task-aware distillation)

Logits KD và feature KD là các lựa chọn tổng quát. Task-aware KD thiết kế teacher signal dựa trên cấu trúc output và tiêu chí đánh giá của task.

### 8.1. Classification

Thường dùng:

- Soft logits KD trên class distribution.
- Hard-label cross entropy.
- Feature matching ở backbone hoặc classifier representation.
- Calibration/uncertainty signals nếu cần.

Nếu teacher và student có class sets khác nhau, phải ánh xạ classes hoặc xác định subset chung. Không thể tính KL trực tiếp trên logits có thứ tự class khác nhau.

### 8.2. Object detection

Detection outputs có boxes, objectness, class scores và nhiều candidate locations/anchors/queries. Task-aware KD có thể gồm:

- Feature pyramid/backbone distillation.
- Classification logits ở matched anchors/queries.
- Box regression distillation sau khi matching detections.
- Objectness/foreground-background knowledge.
- Attention hoặc localization maps.

Matching teacher/student predictions cần xử lý khác biệt anchor design, query count, NMS và assignment. So sánh box coordinates theo index thô khi hai detector có matching khác nhau có thể tạo loss vô nghĩa. Dùng assignment/matching phù hợp và mask các proposals không tương ứng.

### 8.3. Semantic segmentation

Teacher tạo logits theo pixel hoặc feature maps:

\[
Z_T,Z_S\in\mathbb R^{B\times C\times H\times W}.
\]

Có thể distill per-pixel class distributions, boundary/edge maps, intermediate features hoặc region-level context. Cần align resolution và ignore mask. Pixel padding/void labels không được đóng góp loss.

### 8.4. Regression và forecasting

Với output liên tục, logits KL không phù hợp trực tiếp. Có thể dùng:

- MSE/Huber giữa teacher và student predictions.
- Distributional KD nếu teacher output mean/variance hoặc quantiles.
- Multi-horizon loss cho forecasting.
- Residual/uncertainty matching khi calibration quan trọng.

Teacher prediction có thể làm target phụ, còn ground-truth loss vẫn cần giữ để tránh student học sai lệch hệ thống của teacher.

### 8.5. Sequence modeling và language models

Với token-level logits, distill phân phối teacher/student ở từng vị trí token. Cần:

- Cùng tokenizer/vocabulary và token ID mapping, hoặc có alignment rõ.
- Mask padding và positions không thuộc loss.
- Dùng causal mask nhất quán cho autoregressive tasks.
- Định nghĩa rõ vị trí logits dự đoán token kế tiếp.
- Cân nhắc sequence length và context windows.

Nếu teacher/student dùng tokenizer khác nhau, KL trực tiếp trên vocabulary dimension không hợp lệ. Có thể distill ở mức hidden states với token/span alignment, vocabulary projection chung hoặc sequence-level targets.

## 9. PyTorch: token-level KD có padding mask

Ví dụ giả định logits có shape [B, L, V], labels có shape [B, L], hai model dùng cùng vocabulary và cùng vị trí dự đoán. valid_mask đánh dấu token positions được tính loss; có thể tạo từ attention mask kết hợp ignore-label mask.

~~~python
import torch
import torch.nn.functional as F


def masked_token_kd_loss(
    student_logits,
    teacher_logits,
    valid_mask,
    temperature=2.0,
):
    if temperature <= 0:
        raise ValueError("temperature phải lớn hơn 0")
    if student_logits.shape != teacher_logits.shape:
        raise ValueError("teacher/student token logits phải cùng shape")
    if valid_mask.shape != student_logits.shape[:2]:
        raise ValueError("valid_mask phải có shape [B, L]")
    if student_logits.device != teacher_logits.device:
        raise ValueError("teacher/student token logits phải cùng device")

    log_p_student = F.log_softmax(
        student_logits / temperature, dim=-1
    )
    p_teacher = F.softmax(
        teacher_logits.detach() / temperature, dim=-1
    )
    per_token_kl = F.kl_div(
        log_p_student,
        p_teacher,
        reduction="none",
    ).sum(dim=-1)
    mask = valid_mask.to(
        device=per_token_kl.device, dtype=per_token_kl.dtype
    )
    denominator = mask.sum().clamp_min(1.0)
    return (per_token_kl * mask).sum() / denominator * temperature**2
~~~

Trong causal language modeling, nếu logits tại vị trí t dự đoán token t+1, phải shift labels/mask nhất quán trước khi gọi hàm. Không dùng attention mask chưa shift nếu nó đánh dấu vị trí đầu vào thay vì target positions. Nếu batch có sequence hoàn toàn padding, denominator clamp giúp tránh chia cho zero nhưng loss bằng zero; nên logging số valid tokens để phát hiện batch bất thường.

## 10. Task-aware loss và multi-objective training

Một student có thể được huấn luyện với nhiều tín hiệu:

\[
\mathcal L=
\lambda_{\mathrm{hard}}\mathcal L_{\mathrm{hard}}+
\lambda_{\mathrm{KD}}\mathcal L_{\mathrm{KD}}+
\lambda_{\mathrm{feature}}\mathcal L_{\mathrm{feature}}+
\lambda_{\mathrm{task}}\mathcal L_{\mathrm{task-specific}}.
\]

Ví dụ:

- Classification: CE + KL logits + feature loss.
- Detection: detection loss + matched classification/box KD + FPN feature KD.
- Segmentation: pixel CE/Dice + soft pixel KD + boundary loss.
- Forecasting: ground-truth horizon loss + teacher distribution loss + representation loss.
- Speech: CTC/sequence loss + token posterior KD + encoder feature KD.

### 10.1. Cân bằng loss

Theo dõi từng loss riêng, gradient norms và validation metrics. Một loss có trị số nhỏ vẫn có thể tạo gradient lớn; scale loss không phản ánh trực tiếp ảnh hưởng lên parameters.

Các lựa chọn:

- Tune fixed weights trên validation.
- Warm-up hoặc decay KD weights.
- Normalize feature losses theo số elements/valid tokens.
- Dùng gradient norm monitoring để phát hiện objective áp đảo.
- Ablation từng loss để đo đóng góp thực.

Không tăng số loss chỉ vì có thể trích xuất thêm signals. Mỗi objective cần giả thuyết và metric kiểm chứng.

## 11. Teacher không hoàn hảo và dữ liệu distillation

Student có thể học lại lỗi, bias hoặc calibration kém từ teacher. Cần:

- Đánh giá teacher trước khi distill.
- Giữ hard-label/task supervision nếu labels đáng tin cậy.
- Mask hoặc giảm trọng số teacher predictions có confidence thấp nếu có cơ sở.
- Kiểm tra subgroup/domain metrics để phát hiện lỗi được truyền sang student.
- Dùng unlabeled data chỉ khi phân phối phù hợp mục tiêu triển khai.

### 11.1. Confidence filtering

Có thể dùng confidence threshold để chỉ distill examples teacher đủ tự tin. Tuy nhiên, confidence cao không đồng nghĩa dự đoán đúng; filtering có thể bỏ các nhóm khó hoặc underrepresented. Đánh giá coverage, accuracy và subgroup distribution sau filtering.

### 11.2. Teacher ensemble

Ensemble có thể tạo soft targets ổn định hơn nhưng tăng chi phí tạo targets. Nếu logits từ nhiều teachers được average, cần xác định average logits hay average probabilities; hai phép toán không tương đương. Nên calibrate hoặc kiểm tra scale của teachers trước khi kết hợp.

## 12. Distillation trong các setting khác nhau

| Setting | Teacher signal | Student objective | Điểm cần căn chỉnh |
|---|---|---|---|
| Image classification | Class logits, CNN/ViT features | CE + KL + feature loss | Class order, crop/augmentation |
| Detection | Class/box/objectness, FPN | Detection loss + matched KD | Anchors/queries, boxes, NMS |
| Segmentation | Per-pixel logits, boundaries | CE/Dice + pixel KD | Resolution, ignore mask |
| Speech | Frame/token posteriors, encoder states | CTC/seq loss + KD | Time alignment, blank/padding |
| Language model | Next-token distributions, hidden states | LM loss + token KD | Vocabulary, causal shift, masks |
| Time series | Forecast distributions, latent states | Forecast loss + distribution KD | Horizon, timestamp, missingness |
| Graph learning | Node/graph logits, embeddings | Task loss + relation/feature KD | Node mapping, graph sampling |

Trong graph distillation, teacher và student có thể chạy trên cùng graph nhưng dùng neighborhood sampling khác nhau. Cần align node IDs hoặc graph-level pooling; nếu node sets không tương ứng, feature matching trực tiếp không có nghĩa.

## 13. Đánh giá hiệu quả distillation

Distillation chỉ có giá trị nếu student đạt trade-off tốt hơn so với model gốc hoặc baseline nén khác.

### 13.1. Quality metrics

- Accuracy/F1/AUROC cho classification.
- mAP cho detection.
- mIoU/Dice cho segmentation.
- WER/CER hoặc task metrics cho speech.
- Perplexity/task accuracy cho language models.
- MAE/RMSE/quantile loss cho forecasting.
- Calibration và subgroup metrics nếu cần.

Báo cả absolute performance và quality gap so với teacher:

\[
\Delta Q=Q_{\mathrm{student}}-Q_{\mathrm{teacher}}
\]

với quy ước metric càng cao càng tốt. Với loss/error metric càng thấp càng tốt, đảo chiều định nghĩa hoặc báo trực tiếp từng giá trị để tránh nhầm dấu.

### 13.2. Efficiency metrics

- Parameter count và model file size.
- Peak inference memory.
- Latency p50/p95/p99 trên hardware mục tiêu.
- Throughput theo batch/concurrency.
- Energy hoặc cost per request/token nếu đo được.
- Cold-start/load time nếu ảnh hưởng deployment.

Số parameters ít hơn không đảm bảo latency thấp hơn. Kernel support, memory access, operator fusion và hardware acceleration quyết định tốc độ thực tế.

### 13.3. Baselines và ablation

So sánh student:

1. Train từ đầu với cùng kiến trúc.
2. Train chỉ bằng task labels.
3. Logits-only KD.
4. Feature-only KD.
5. Task-aware KD.
6. Kết hợp các tín hiệu.

Giữ data, training budget, augmentation và evaluation protocol nhất quán. Nếu teacher được pretrain trên data bổ sung, ghi rõ để không so sánh thiếu công bằng.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng softmax T=1 rồi gọi là dark knowledge KD | Phân phối có thể quá sắc | Thử temperature trên validation |
| Quên nhân T² | Gradient KD thay đổi scale theo T | Dùng quy ước T² và kiểm tra gradient |
| Đảo input/target của KL | Tối ưu sai chiều divergence | Input là student log-prob, target là teacher prob |
| Teacher vẫn nhận gradient | Tốn memory và thay đổi teacher | eval + no_grad/inference_mode |
| Class order không khớp | So sánh sai logits | Ánh xạ class IDs trước KD |
| Feature shape mismatch | Loss không hợp lệ hoặc resize tùy tiện | Projection và spatial/token alignment |
| Distill mọi layer | Student bị quá ràng buộc | Chọn layer pairs có mục tiêu |
| Bỏ hard labels | Student kế thừa teacher errors | Giữ task supervision khi phù hợp |
| Không mask padding | Loss bị pha loãng hoặc sai | Mask valid target positions |
| Teacher/student tokenizer khác | Vocabulary KL không tương thích | Alignment hoặc shared projection |
| Chỉ báo accuracy | Bỏ qua lợi ích nén | Đo latency, memory, throughput, cost |
| Chọn hệ số trên test | Kết quả bị overfit | Tune trên validation, test cuối |

## 15. Bài tập tự kiểm tra

### Bài 1 — Soft targets

Teacher logits cho ba lớp là [4, 2, 0].

1. Mô tả phân phối thay đổi khi temperature tăng từ 1 lên 4.
2. Vì sao soft targets có thể truyền thêm thông tin so với one-hot label?
3. Trường hợp nào soft targets có thể gây hại?

### Bài 2 — KL direction

Student tạo log probabilities và teacher tạo probabilities.

1. Đối số nào truyền vào F.kl_div trước?
2. Vì sao không đảo teacher/student?
3. Vai trò của batchmean và \(T^2\) là gì?

### Bài 3 — Loss combination

Một experiment dùng alpha = 0,7, KD loss = 0,4 và CE loss = 0,2.

1. Tính tổng loss theo công thức \(\alpha L_{KD}+(1-\alpha)L_{CE}\).
2. Thành phần nào đang có trọng số lớn hơn?
3. Vì sao vẫn cần theo dõi gradient norms?

### Bài 4 — Feature projection

Teacher feature có shape [B, 256, 14, 14], student feature có shape [B, 96, 28, 28].

1. Vì sao không thể MSE trực tiếp?
2. Một 1×1 convolution projection cần output channels bao nhiêu?
3. Cần xử lý spatial dimensions như thế nào?

### Bài 5 — Task-aware detection

Teacher và student detector dùng số anchors khác nhau.

1. Vì sao không nên so logits theo tensor index trực tiếp?
2. Cần matching signal nào trước khi distill box regression?
3. Những loss phụ nào có thể dùng?

### Bài 6 — Token KD

Một batch có 4 sequences dài thực tế lần lượt 5, 7, 3 và 6 tokens, được padding đến length 8.

1. Có bao nhiêu positions hợp lệ nếu mỗi token target được tính một lần?
2. Vì sao phải mask padding?
3. Trong causal LM, cần chú ý gì về shift giữa logits và labels?

### Bài 7 — Teacher bias

Teacher có accuracy cao tổng thể nhưng kém trên một subgroup nhỏ.

1. Student có thể học lại bias nào?
2. Nêu hai cách kiểm soát.
3. Vì sao confidence filtering có thể làm subgroup problem nặng hơn?

### Bài 8 — Thiết kế distillation experiment

Bạn cần nén một image classifier teacher thành student có ít hơn 25% parameters:

1. Chọn logits, feature và task losses nào?
2. Thiết kế baseline/ablation.
3. Chọn validation metrics và deployment metrics.
4. Nêu cách quyết định student đạt trade-off tốt.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Temperature cao làm softmax phẳng hơn, giữ xác suất tương đối của lớp phụ. Điều này biểu diễn similarity giữa classes. Nó có thể gây hại nếu teacher sai, quá kém calibration hoặc phân phối bị làm phẳng quá mức.

**Bài 2.** Input là student log-probabilities; target là teacher probabilities. KL(P_teacher || P_student) tối ưu student gần teacher distribution. batchmean chia tổng KL theo batch size; T² bù scale gradient khi thay temperature.

**Bài 3.** \(0,7\times0,4+0,3\times0,2=0,34\). KD được ưu tiên theo hệ số. Gradient norms cần thiết vì scale loss không cho biết trực tiếp độ lớn gradient lên parameters.

**Bài 4.** Channels và spatial sizes khác nhau. Projection output 256 channels; interpolate hoặc adapter spatial đưa 28×28 về 14×14 (hoặc chọn resolution chung khác). Cần cân nhắc mất thông tin và align semantics.

**Bài 5.** Anchor index không tương ứng cùng object/location. Cần matching theo IoU/assignment hoặc query correspondence trước khi so box coordinates. Có thể distill class logits, objectness, matched box regression và feature pyramid.

**Bài 6.** Tổng valid positions \(5+7+3+6=21\), giả sử tất cả token positions là target. Padding không chứa target và làm sai normalization/loss. Causal LM cần shift logits và labels nhất quán để logits tại t dự đoán token t+1.

**Bài 7.** Student có thể kế thừa false negatives hoặc calibration/bias trên subgroup. Giữ supervised labels, reweight/group-aware sampling, subgroup evaluation hoặc teacher correction. Confidence filtering có thể loại bỏ nhiều ví dụ khó của subgroup.

**Bài 8.** Dùng CE + temperature-scaled KL; thêm feature loss ở một vài layer pairs có alignment rõ. Baselines: student from scratch, labels-only, logits-only, feature-only và combined. Đo task quality, subgroup/calibration, parameters, memory, p50/p95/p99 latency và throughput trên hardware mục tiêu. Chọn cấu hình đáp ứng quality threshold và cải thiện cost/latency thực tế.

</details>

## 16. Checklist trước khi kết luận distillation thành công

- [ ] Teacher checkpoint, preprocessing và evaluation quality được cố định.
- [ ] Student capacity và mục tiêu triển khai được mô tả.
- [ ] Teacher được freeze và không nhận gradient ngoài protocol đã định.
- [ ] Logits class order/vocabulary mapping tương thích.
- [ ] Temperature, alpha và reduction được ghi rõ.
- [ ] KL direction đúng: student log-prob input, teacher probability target.
- [ ] Feature layers có alignment; adapter/projection được train cùng student.
- [ ] Spatial/token dimensions và valid masks được xử lý đúng.
- [ ] Task-specific matching được dùng cho detection/segmentation/sequence khi cần.
- [ ] Hard-label/task loss được cân nhắc để hạn chế teacher error propagation.
- [ ] Có ablation logits-only, feature-only, task-aware và combined nếu phù hợp.
- [ ] Hyperparameters được chọn trên validation, không trên test.
- [ ] Báo task quality, subgroup metrics và calibration khi phù hợp.
- [ ] Đo parameters, memory, latency, throughput và cost trên hardware mục tiêu.

**Kết luận:** Distillation có thể truyền kiến thức ở ba mức bổ trợ: logits, đặc trưng trung gian và mục tiêu tác vụ. Logits KD dùng soft targets và KL với temperature; feature KD cần layer/shape alignment; task-aware KD phải phản ánh cấu trúc output như boxes, pixels, tokens hoặc forecasts. Một student tốt cần cân bằng các tín hiệu này với nhãn thật, sau đó chứng minh lợi ích bằng quality và efficiency metrics trên workload triển khai.
