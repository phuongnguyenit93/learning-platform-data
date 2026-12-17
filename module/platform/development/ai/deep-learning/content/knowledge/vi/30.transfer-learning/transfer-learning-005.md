# Discriminative learning rate và lịch fine-tuning

Khi fine-tune một mô hình pretrained trên dữ liệu mới, các tầng của mạng không bắt đầu từ cùng một trạng thái học. Những tầng gần input thường đã học các đặc trưng tổng quát từ pretraining, trong khi các tầng sâu hơn và classification head thường cần thích nghi nhiều hơn với task mới. **Discriminative learning rate** giải quyết sự khác biệt đó bằng cách đặt learning rate khác nhau cho các nhóm tầng hoặc parameter groups. **Fine-tuning schedule** quy định khi nào mở khóa các tầng và learning rate thay đổi ra sao trong suốt quá trình huấn luyện.

Một cấu hình thường gặp là dùng learning rate lớn hơn cho head mới, nhỏ hơn cho các tầng backbone gần output và nhỏ nhất cho các tầng gần input. Có thể kết hợp với gradual unfreezing, warmup và cosine decay để mô hình thích nghi từ từ, hạn chế phá vỡ biểu diễn pretrained và giảm overfitting trên tập dữ liệu nhỏ.

Không có một tỷ lệ learning rate hay lịch fine-tuning tối ưu cho mọi bài toán. Quyết định cần dựa trên kích thước dữ liệu, độ khác biệt giữa source và target domains, độ sâu mô hình, normalization, optimizer và validation metrics.

Bài học thuộc chương **Học chuyển giao** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào differential learning rates, layer-wise decay, progressive unfreezing và thiết kế lịch fine-tuning có thể kiểm chứng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao các tầng pretrained cần mức cập nhật khác nhau khi chuyển sang task mới.
2. Phân biệt discriminative learning rate, layer-wise learning-rate decay và learning-rate schedule theo thời gian.
3. Thiết kế parameter groups với learning rate riêng cho head, backbone stages và normalization parameters.
4. Tính learning rate thực tế của từng nhóm từ base learning rate và multiplier.
5. Kết hợp discriminative learning rates với gradual unfreezing.
6. Chọn warmup, cosine decay, one-cycle hoặc ReduceLROnPlateau theo training setup.
7. Xử lý BatchNorm running statistics, weight decay và optimizer state khi mở khóa tầng.
8. Chẩn đoán catastrophic forgetting, overfitting và learning-rate imbalance.
9. Triển khai fine-tuning bằng PyTorch với parameter groups và scheduler.
10. Thiết kế ablation để so sánh lịch fine-tuning bằng validation metrics, chi phí và độ ổn định.

## 2. Bối cảnh: các tầng pretrained thích nghi khác nhau

Giả sử một mạng pretrained gồm backbone $f_\theta$ và task head $g_\phi$:

$$
h=f_\theta(x),\qquad
\hat y=g_\phi(h).
$$

Backbone đã được huấn luyện trên source task/domain. Khi chuyển sang target task, head thường được thay mới hoặc khởi tạo lại để phù hợp số lớp, nhãn hoặc mục tiêu dự đoán mới.

Các tầng gần input thường biểu diễn đặc trưng có tính tổng quát hơn, chẳng hạn cạnh, texture, pattern cục bộ trong ảnh hoặc token-level/statistical patterns trong dữ liệu khác. Các tầng sâu hơn kết hợp đặc trưng thành biểu diễn phụ thuộc nhiều hơn vào source task. Mức độ tổng quát này không phải quy luật tuyệt đối; nó phụ thuộc kiến trúc, dữ liệu pretraining và domain.

### Vì sao dùng một learning rate cho mọi tầng có thể chưa phù hợp?

Nếu dùng learning rate lớn đồng đều:

- Các tầng pretrained gần input có thể thay đổi quá nhanh.
- Biểu diễn hữu ích từ pretraining có thể bị phá vỡ.
- Validation performance có thể dao động hoặc giảm sau một số epoch.

Nếu dùng learning rate nhỏ đồng đều:

- Head mới có thể học chậm.
- Các tầng sâu cần thích nghi với target domain có thể cập nhật chưa đủ.
- Mô hình có thể không đạt hiệu năng tốt trong training budget hiện có.

Discriminative learning rate cho phép điều chỉnh tốc độ cập nhật theo vai trò hoặc độ sâu của các nhóm tham số.

### Ví dụ trực quan

Một ResNet pretrained trên ImageNet được fine-tune để phân loại ảnh sản phẩm. Tầng convolution đầu có thể đã học cạnh và texture hữu ích; các residual blocks sâu có thể cần thích nghi với đặc điểm sản phẩm; classification head mới phải học ranh giới phân lớp cho nhãn sản phẩm.

Một lựa chọn ban đầu có thể là:

- Head: learning rate lớn nhất.
- Backbone stage cuối: learning rate nhỏ hơn head.
- Backbone stage giữa: learning rate nhỏ hơn stage cuối.
- Stem và stage đầu: learning rate nhỏ nhất hoặc đóng băng.

Các multiplier chỉ là điểm khởi đầu cần validation.

## 3. Discriminative learning rate là gì?

Discriminative learning rate (còn gọi là differential learning rates) gán learning rate khác nhau cho các nhóm tham số:

$$
\theta=\{\theta_1,\theta_2,\ldots,\theta_G\}.
$$

Mỗi group $g$ có learning rate $\eta_g$:

$$
\theta_g^{(t+1)}
=\theta_g^{(t)}-\eta_g\,u_g^{(t)},
$$

trong đó $u_g^{(t)}$ là update direction do optimizer tạo ra. Với SGD không momentum, $u_g$ chính là gradient; với Adam/AdamW, update direction còn phụ thuộc moment estimates và bias correction.

Một cách đặt learning rate:

$$
\eta_g=m_g\eta_{\mathrm{base}},
$$

trong đó:

- $\eta_{\mathrm{base}}$ là base learning rate.
- $m_g$ là multiplier của parameter group.
- $\eta_g$ là learning rate thực tế của group.

Ví dụ, nếu $\eta_{\mathrm{base}}=10^{-3}$:

| Parameter group | Multiplier $m_g$ | Learning rate |
| --- | ---: | ---: |
| Classification head | 1,0 | $1,0\times10^{-3}$ |
| Backbone stage cuối | 0,1 | $1,0\times10^{-4}$ |
| Backbone stage giữa | 0,05 | $5,0\times10^{-5}$ |
| Backbone stage đầu | 0,01 | $1,0\times10^{-5}$ |

Tỷ lệ trên minh họa một cấu hình, không phải quy tắc cố định. Nếu target domain rất khác source domain, backbone có thể cần thích nghi mạnh hơn; nếu dữ liệu target rất ít, cần cập nhật thận trọng hơn.

### Discriminative learning rate khác scheduler như thế nào?

- **Discriminative LR:** phân biệt learning rate giữa các nhóm tham số tại cùng một thời điểm.
- **Learning-rate schedule:** thay đổi learning rate theo epoch, step hoặc metric validation.
- **Layer-wise LR decay (LLRD):** quy tắc cụ thể đặt learning rate giảm dần theo độ sâu hoặc layer index.
- **Gradual unfreezing:** thay đổi tập tham số được phép cập nhật theo từng giai đoạn.

Các kỹ thuật này có thể kết hợp. Ví dụ, mỗi layer có base LR riêng theo LLRD, sau đó cùng được nhân với một cosine schedule theo thời gian.

## 4. Vì sao tầng gần input thường dùng learning rate nhỏ hơn?

### Giữ biểu diễn đã học

Pretraining cung cấp một điểm khởi tạo có cấu trúc. Các tầng đầu có thể chứa các đặc trưng hữu ích trên nhiều task. Learning rate nhỏ giúp hạn chế thay đổi đột ngột trong những tham số này khi target dataset nhỏ hoặc khác biệt không lớn.

### Thích nghi mạnh hơn ở tầng sâu

Các tầng gần output thường kết hợp thông tin thành biểu diễn task-specific hơn. Chúng có thể cần thay đổi nhiều hơn để phù hợp target labels, class boundaries hoặc domain features.

### Head mới cần học nhanh

Head được khởi tạo ngẫu nhiên hoặc thay đổi số output classes. Nếu dùng learning rate quá nhỏ giống backbone, head có thể hội tụ chậm. Vì vậy head thường có learning rate lớn hơn backbone.

### Không phải lúc nào tầng đầu cũng cần learning rate nhỏ nhất

Khi source và target domains khác biệt đáng kể, đặc trưng low-level có thể cũng cần thích nghi. Ví dụ:

- Ảnh tự nhiên chuyển sang ảnh y tế hoặc ảnh vệ tinh.
- Âm thanh hội thoại chuyển sang tín hiệu công nghiệp.
- Văn bản tổng quát chuyển sang corpus chuyên ngành.
- Chuỗi thời gian cảm biến chuyển sang thiết bị có sampling/noise characteristics khác.

Trong các trường hợp này, đóng băng hoặc đặt learning rate quá nhỏ cho tầng đầu có thể hạn chế adaptation. Cần so sánh frozen backbone, partial fine-tuning và full fine-tuning.

## 5. Layer-wise learning-rate decay

Layer-wise learning-rate decay (LLRD) đặt learning rate giảm dần theo khoảng cách của layer tới output. Với mạng có $L$ layer groups, một quy tắc thường dùng:

$$
\eta_l=\eta_{\mathrm{top}}\lambda^{L-l},
\qquad 0<\lambda\le1,
$$

trong đó:

- $l$ là layer index, tăng dần từ input tới output.
- $L$ là index của layer cuối.
- $\eta_{\mathrm{top}}$ là learning rate của group gần output nhất.
- $\lambda$ là layer decay factor.

Nếu $\lambda=1$, mọi layer có cùng learning rate. Nếu $\lambda<1$, layer càng xa output càng có learning rate nhỏ.

### Ví dụ tính LLRD

Giả sử backbone có 4 groups từ input tới output, với head được đặt riêng. Chọn $\eta_{\mathrm{top}}=10^{-4}$ và $\lambda=0,8$:

| Group | Số bước cách top group | Learning rate |
| --- | ---: | ---: |
| Layer gần input nhất | 3 | $10^{-4}\times0,8^3=5,12\times10^{-5}$ |
| Layer kế tiếp | 2 | $6,40\times10^{-5}$ |
| Layer gần output hơn | 1 | $8,00\times10^{-5}$ |
| Backbone top group | 0 | $1,00\times10^{-4}$ |
| Head mới (ví dụ) | — | $5,00\times10^{-4}$ |

Trong bảng, head có thể dùng multiplier riêng và không nhất thiết tuân theo cùng công thức decay của backbone.

### Chọn decay factor

- $\lambda$ gần 1: chênh lệch learning rate giữa các tầng nhỏ.
- $\lambda$ thấp hơn: phân biệt mạnh hơn giữa tầng đầu và tầng cuối.
- $\lambda=1$: trở về cùng learning rate cho các groups.

Không chọn $\lambda$ chỉ theo trực giác. Có thể thử một số giá trị trên validation, đồng thời theo dõi gradient/update magnitudes và hiệu năng từng giai đoạn.

### LLRD theo block thay vì từng layer đơn

Với CNN, có thể gom các residual blocks thành stages. Với Transformer, có thể gán LR theo encoder blocks. Việc group theo stage thường dễ cấu hình và giảm số parameter groups; group theo từng block chi tiết hơn nhưng tăng độ phức tạp quản lý optimizer/scheduler.

### LLRD cho Vision Transformer

Trong Vision Transformer, patch embedding và positional embeddings nằm gần input; transformer blocks được xếp theo chiều sâu; classification head nằm cuối. Một cách thường dùng là đặt LR nhỏ nhất cho patch embedding, tăng dần qua blocks và cao nhất cho head.

Nếu model có nhiều nhánh hoặc module đặc biệt (prompt tokens, adapters, LoRA, projection heads), cần xác định rõ module nào thuộc nhóm nào thay vì dựa máy móc vào tên layer.

## 6. Gradual unfreezing và các giai đoạn fine-tuning

Gradual unfreezing mở khóa các phần của pretrained network theo từng giai đoạn thay vì cập nhật toàn bộ backbone ngay từ đầu.

### Giai đoạn 1 — Huấn luyện head

Đóng băng backbone và chỉ huấn luyện head mới:

$$
\nabla_{\theta}\mathcal L=0,\qquad
\nabla_{\phi}\mathcal L\ne0.
$$

Mục tiêu là để classifier/regression head thích nghi với target labels trong khi giữ nguyên feature extractor. Giai đoạn này hữu ích khi target dataset nhỏ hoặc cần một baseline nhanh.

### Giai đoạn 2 — Mở khóa các tầng sâu

Sau khi head đã học được ranh giới ban đầu, mở khóa stage gần output nhất. Dùng learning rate nhỏ hơn head nhưng lớn hơn các stage còn đóng băng.

### Giai đoạn 3 — Mở khóa toàn bộ backbone

Nếu validation cho thấy cần adaptation thêm, mở khóa các stage còn lại và fine-tune end-to-end với discriminative learning rates. Tầng gần input vẫn có thể dùng LR nhỏ hoặc được giữ frozen tùy độ khác biệt domain.

### Ví dụ lịch theo stage

| Giai đoạn | Tham số được cập nhật | Mục tiêu |
| --- | --- | --- |
| A | Head | Học task-specific decision boundary |
| B | Head + backbone stage cuối | Thích nghi high-level features |
| C | Head + toàn backbone | Adaptation end-to-end |

Các giai đoạn có thể kéo dài theo epoch cố định, số update steps hoặc tiêu chí validation. Không nhất thiết phải đi tới giai đoạn C nếu head-only/partial fine-tuning đã đạt yêu cầu.

### Khi nào gradual unfreezing hữu ích?

- Dataset target nhỏ, dễ overfit nếu mở toàn bộ mạng ngay.
- Backbone pretrained có biểu diễn tốt và muốn giữ ổn định các tầng đầu.
- Fine-tuning loss dao động mạnh khi tất cả tầng cùng cập nhật.
- Muốn quan sát tầng nào thực sự cần adaptation.

### Khi nào có thể mở toàn bộ ngay?

- Target dataset đủ lớn.
- Source và target domains khác nhau đáng kể.
- Pretrained backbone cần thích nghi sâu.
- Training budget và regularization đủ để kiểm soát overfitting.

Gradual unfreezing không phải điều kiện bắt buộc để fine-tune thành công. Cần so sánh với full fine-tuning từ đầu bằng cùng protocol.

## 7. Learning-rate schedules theo thời gian

Discriminative LR xác định base learning rate của từng group. Scheduler sau đó thay đổi các mức này theo thời gian. Nếu scheduler áp dụng cùng multiplier $f(t)$ cho mọi group:

$$
\eta_g(t)=\eta_{g,0}f(t),
$$

trong đó $\eta_{g,0}$ là learning rate khởi đầu của group $g$.

### 7.1. Constant learning rate

Giữ LR không đổi trong một giai đoạn:

$$
\eta(t)=\eta_0.
$$

Đây là baseline đơn giản, hữu ích khi training ngắn hoặc cần cô lập ảnh hưởng của discriminative LR. Nhược điểm là khó cân bằng bước cập nhật đầu và cuối training.

### 7.2. Linear warmup

Warmup tăng learning rate từ giá trị nhỏ tới mức mục tiêu trong $T_w$ steps:

$$
f(t)=\min\left(1,\frac{t+1}{T_w}\right).
$$

Warmup giúp hạn chế cập nhật quá lớn ở giai đoạn đầu, đặc biệt khi head mới khởi tạo hoặc batch statistics chưa ổn định. Có thể warmup trong vài phần trăm tổng training steps; tỷ lệ cụ thể cần validation.

### 7.3. Warmup kết hợp cosine decay

Sau warmup, cosine decay giảm LR mượt về một giá trị thấp:

$$
f(t)=
\frac12\left[
1+\cos\left(
\pi\frac{t-T_w}{T-T_w}
\right)
\right]
$$

với $T_w\le t\le T$. Có thể đặt learning-rate floor $f_{\min}$:

$$
f_{\mathrm{floor}}(t)=
f_{\min}+(1-f_{\min})f(t).
$$

Warmup + cosine là một lựa chọn phổ biến cho fine-tuning có số steps xác định. Nó cho phép các parameter groups giữ tỷ lệ LR trong khi toàn bộ schedule giảm dần.

### 7.4. Step decay

Giảm LR theo các mốc epoch:

$$
\eta(t)=\eta_0\gamma^{k(t)},
$$

trong đó $k(t)$ là số lần đã qua mốc decay và $0<\gamma<1$. Step decay dễ hiểu nhưng có thể tạo thay đổi đột ngột tại mốc giảm.

### 7.5. ReduceLROnPlateau

Scheduler giảm LR khi validation metric không cải thiện trong một số epoch. Cách này phù hợp khi độ dài training khó xác định trước, nhưng validation metric có thể nhiễu; cần chọn patience, factor, threshold và min_lr hợp lý.

Khi dùng discriminative LR, scheduler thường nhân mỗi group LR với cùng factor, giữ tỷ lệ tương đối. Kiểm tra log LR từng group sau mỗi lần scheduler step.

### 7.6. One-cycle schedule

One-cycle tăng LR tới một peak rồi giảm xuống thấp hơn mức khởi đầu. Nó có thể giúp hội tụ nhanh trong training budget cố định. Tuy nhiên, peak LR phải được chọn cẩn thận khi backbone pretrained nhạy với cập nhật lớn; có thể dùng peak khác nhau theo group bằng cách đặt max_lr riêng.

### So sánh schedules

| Schedule | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- |
| Constant | Baseline ngắn, ít steps | Có thể thiếu giảm LR cuối training |
| Linear warmup | Head mới, batch lớn hoặc update đầu nhạy | Warmup quá dài làm chậm adaptation |
| Warmup + cosine | Tổng số steps đã biết | Cần xác định đúng số scheduler steps |
| Step decay | Epoch budget rõ, muốn giảm theo mốc | LR thay đổi đột ngột |
| ReduceLROnPlateau | Training length phụ thuộc validation | Validation nhiễu có thể kích hoạt giảm quá sớm |
| One-cycle | Budget cố định, muốn thử schedule nhanh | Peak LR quá lớn có thể phá biểu diễn pretrained |

## 8. Kết hợp discriminative LR với gradual unfreezing

Hai kỹ thuật bổ trợ nhau:

- Gradual unfreezing quyết định **nhóm tham số nào được cập nhật** ở từng giai đoạn.
- Discriminative LR quyết định **mỗi nhóm được cập nhật nhanh đến mức nào**.

Một lịch tổng hợp có thể như sau:

| Giai đoạn | Head | Stage cuối | Stage giữa | Stage đầu |
| --- | ---: | ---: | ---: | ---: |
| A — head warmup | $5\times10^{-4}$ | Frozen | Frozen | Frozen |
| B — partial fine-tune | $3\times10^{-4}$ | $5\times10^{-5}$ | Frozen | Frozen |
| C — full fine-tune | $1\times10^{-4}$ | $5\times10^{-5}$ | $2\times10^{-5}$ | $1\times10^{-5}$ |

Các mức trên chỉ minh họa. Khi chuyển stage, có thể giảm base LR để tránh bước cập nhật lớn sau khi mở khóa thêm nhiều tham số.

### Lịch theo giai đoạn và scheduler

Trong mỗi stage, có thể warmup ngắn cho các nhóm vừa được mở khóa, dùng cosine decay tới cuối stage, chọn checkpoint tốt nhất theo validation và chuyển sang stage kế tiếp nếu validation cho thấy còn lợi ích từ adaptation sâu hơn.

Nếu dùng scheduler chung qua các stage, cần cập nhật parameter groups đúng cách. Nếu tạo optimizer mới, moment estimates của Adam/AdamW bị reset; đây là lựa chọn có ảnh hưởng tới training dynamics và phải được ghi lại.

### Khi nào dừng unfreezing?

Không mở khóa toàn bộ mạng chỉ vì lịch dự kiến có ba giai đoạn. Có thể dừng nếu validation metric đã đạt yêu cầu, partial fine-tuning tốt ngang hoặc hơn full fine-tuning, mở khóa thêm làm validation giảm hoặc train/validation gap tăng, hoặc compute budget không còn phù hợp với lợi ích quan sát được.

## 9. Weight decay, normalization và các tham số đặc biệt

### Weight decay theo parameter group

Weight decay kiểm soát độ lớn tham số và ảnh hưởng tới khả năng tổng quát hóa. Với fine-tuning, có thể dùng weight decay cho weights nhưng loại bias và normalization parameters khỏi decay:

- Linear/conv weights: thường có weight decay.
- Bias: thường không decay.
- BatchNorm/LayerNorm scale và bias: thường không decay.
- Embedding parameters: tùy model và recipe.

Với AdamW, weight decay được tách khỏi moment-based gradient update. Nên ghi weight decay theo group nếu head và backbone cần mức regularization khác nhau; tránh tune quá nhiều biến cùng lúc.

### BatchNorm running statistics

Đóng băng parameters bằng requires_grad=False không tự động đóng băng BatchNorm running mean/variance. Khi gọi model.train(), BatchNorm vẫn cập nhật running statistics trừ khi đặt module về eval mode.

Với target dataset nhỏ, batch size thấp hoặc domain shift lớn, cần thử các lựa chọn:

1. Giữ running statistics pretrained (đặt BatchNorm modules ở eval).
2. Cập nhật running statistics trên target data.
3. Fine-tune affine parameters nhưng giữ running statistics cố định.

Mỗi lựa chọn tạo hành vi khác nhau. Nếu batch size quá nhỏ, running statistics cập nhật có thể nhiễu; nếu domain shift lớn, giữ nguyên statistics có thể không phù hợp.

### Dropout và stochastic layers

Khi fine-tuning, dropout thường được giữ ở training mode để regularize head/backbone nếu kiến trúc sử dụng. Nhưng khi validation/inference phải chuyển model sang eval mode. Nếu cần freeze một phần backbone trong khi vẫn dùng dropout ở head, cần quản lý mode theo module thay vì gọi eval() cho toàn model.

### Embeddings, adapters và LoRA

Nếu mô hình có embeddings, adapters hoặc LoRA modules:

- Có thể đặt LR cao hơn cho adapter/LoRA mới khởi tạo.
- Giữ LR nhỏ cho backbone pretrained.
- Chỉ mở khóa các module cần thiết.
- Kiểm tra optimizer có chứa đúng parameters được train hay không.

Với LoRA, learning rate multiplier không nhất thiết giống classifier head; rank, scaling, target modules và initialization đều ảnh hưởng.

## 10. Triển khai discriminative learning rate bằng PyTorch

Giả sử model có cấu trúc:

- model.backbone.conv1, bn1, layer1, layer2, layer3, layer4.
- model.classifier là head mới.

Đây là naming convention minh họa cho một ResNet wrapper. Với kiến trúc khác, cần thay prefix theo đúng module names và kiểm tra không có tham số trainable nào bị bỏ sót.

### 10.1. Tạo parameter groups

~~~python
import torch


def build_discriminative_groups(
    model,
    base_lr=1e-3,
    weight_decay=1e-2,
):
    specs = [
        ("head", ("classifier.",), 1.0),
        ("late", ("backbone.layer4.",), 0.1),
        ("middle", ("backbone.layer3.",), 0.05),
        (
            "early",
            (
                "backbone.conv1.",
                "backbone.bn1.",
                "backbone.layer1.",
                "backbone.layer2.",
            ),
            0.01,
        ),
    ]

    buckets = {}
    assigned = set()

    for name, parameter in model.named_parameters():
        if not parameter.requires_grad:
            continue

        matches = [
            (group_name, multiplier)
            for group_name, prefixes, multiplier in specs
            if name.startswith(prefixes)
        ]
        if len(matches) != 1:
            raise ValueError(
                f"Trainable parameter has {len(matches)} group matches: {name}"
            )

        group_name, multiplier = matches[0]
        no_decay = parameter.ndim == 1 or name.endswith(".bias")
        key = (group_name, no_decay, multiplier)
        buckets.setdefault(key, []).append(parameter)
        assigned.add(name)

    groups = []
    for (group_name, no_decay, multiplier), parameters in buckets.items():
        groups.append({
            "params": parameters,
            "lr": base_lr * multiplier,
            "weight_decay": 0.0 if no_decay else weight_decay,
            "group_name": group_name,
        })

    trainable_names = {
        name for name, parameter in model.named_parameters()
        if parameter.requires_grad
    }
    if assigned != trainable_names:
        missing = sorted(trainable_names - assigned)
        raise ValueError(f"Unassigned trainable parameters: {missing}")

    return groups


optimizer = torch.optim.AdamW(
    build_discriminative_groups(model),
    betas=(0.9, 0.999),
)
~~~

Hàm tạo hai groups cho mỗi stage khi cần: một group có weight decay và một group không decay. Việc tách bias/norm parameters là một recipe thường dùng; có thể thay đổi nếu pretrained model hoặc benchmark yêu cầu khác.

### 10.2. Kiểm tra learning rates trước training

~~~python
for index, group in enumerate(optimizer.param_groups):
    print(
        index,
        group.get("group_name"),
        group["lr"],
        group["weight_decay"],
        len(group["params"]),
    )
~~~

Luôn kiểm tra LR, số tensors và số phần tử mỗi group. Một lỗi prefix có thể khiến head hoặc backbone nhận sai learning rate mà training vẫn chạy bình thường.

### 10.3. Warmup + cosine multiplier

~~~python
import math
from torch.optim.lr_scheduler import LambdaLR


def make_warmup_cosine_scheduler(
    optimizer,
    total_steps,
    warmup_steps,
    min_lr_factor=0.05,
):
    def lr_multiplier(step):
        if step < warmup_steps:
            return float(step + 1) / max(1, warmup_steps)

        progress = (
            (step - warmup_steps)
            / max(1, total_steps - warmup_steps)
        )
        progress = min(max(progress, 0.0), 1.0)
        cosine = 0.5 * (1.0 + math.cos(math.pi * progress))
        return min_lr_factor + (1.0 - min_lr_factor) * cosine

    return LambdaLR(optimizer, lr_lambda=lr_multiplier)
~~~

LambdaLR nhân từng group learning rate ban đầu với cùng multiplier theo thời gian, do đó tỷ lệ discriminative LR được giữ nguyên. Gọi scheduler.step() sau optimizer.step() ở mỗi training update khi schedule được định nghĩa theo steps. Nếu schedule theo epoch, gọi một lần sau mỗi epoch và tính lại tổng steps tương ứng.

### 10.4. Training loop tối giản

~~~python
def train_one_epoch(model, loader, optimizer, scheduler, device):
    model.train()
    total_loss = 0.0
    total_examples = 0

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)

        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = torch.nn.functional.cross_entropy(logits, labels)
        loss.backward()
        optimizer.step()
        scheduler.step()

        batch_size = images.size(0)
        total_loss += loss.detach().item() * batch_size
        total_examples += batch_size

    return total_loss / max(1, total_examples)
~~~

Ví dụ giả định scheduler được cấu hình theo số batch updates và có thể được step sau mỗi optimizer update. Với gradient accumulation, scheduler thường chỉ step sau optimizer update thực tế, không phải sau từng microbatch. Với mixed precision, thứ tự optimizer/scheduler cần phù hợp với scaler và update có thực sự diễn ra.

## 11. Progressive unfreezing và optimizer state

Khi mở khóa thêm parameters sau khi optimizer đã được tạo, optimizer không tự động quản lý những parameters mới nếu chúng chưa nằm trong parameter groups.

Có hai cách thường dùng:

1. Tạo lại optimizer từ tất cả trainable parameters sau mỗi giai đoạn.
2. Thêm parameter group mới bằng add_param_group.

Tạo lại optimizer đơn giản và ít lỗi group, nhưng Adam/AdamW moment estimates của các groups cũ bị reset. Thêm group giữ state của groups cũ, nhưng scheduler có thể cần cập nhật tương ứng; không phải scheduler nào cũng xử lý tự động việc thêm group.

### Ví dụ ba giai đoạn

~~~python
def set_trainable(module, trainable):
    for parameter in module.parameters():
        parameter.requires_grad_(trainable)


# Phase A: train the new head only.
set_trainable(model.backbone, False)
set_trainable(model.classifier, True)
optimizer = torch.optim.AdamW(
    build_discriminative_groups(model, base_lr=1e-3)
)

# Train head and select the best validation checkpoint here.

# Phase B: unfreeze the final backbone stage.
set_trainable(model.backbone.layer4, True)
optimizer = torch.optim.AdamW(
    build_discriminative_groups(model, base_lr=3e-4)
)

# Continue training and validate.

# Phase C: optionally unfreeze the full backbone.
set_trainable(model.backbone, True)
optimizer = torch.optim.AdamW(
    build_discriminative_groups(model, base_lr=1e-4)
)
~~~

Đây là skeleton thể hiện cách quản lý trainable parameters. Mỗi phase cần tạo scheduler mới hoặc thiết kế lại scheduler theo số steps còn lại. Nếu muốn giữ optimizer state, hãy lưu state dict và thêm group một cách có kiểm soát; đồng thời xác minh scheduler base_lrs và LR hiện tại của mọi group.

### Freeze BatchNorm running statistics

Nếu muốn backbone BatchNorm giữ running statistics pretrained trong khi các parameters khác vẫn train:

~~~python
import torch.nn as nn


def set_backbone_batchnorm_eval(model):
    for module in model.backbone.modules():
        if isinstance(module, nn.modules.batchnorm._BatchNorm):
            module.eval()


model.train()
set_backbone_batchnorm_eval(model)
~~~

Đoạn code cần gọi lại sau mỗi lần model.train(), vì train() đặt các child modules về training mode. Đặt BatchNorm về eval chỉ ngăn cập nhật running statistics và dùng running estimates; affine parameters vẫn có thể nhận gradient nếu requires_grad=True.

## 12. Layer-wise LR decay cho Transformer

Với Transformer encoder có nhiều blocks, có thể tạo một parameter group cho từng layer:

$$
\eta_l=\eta_{\mathrm{top}}\lambda^{L-l},
$$

trong đó $l$ là layer index tăng từ embeddings tới backbone block cuối $L$, $\eta_{\mathrm{top}}$ là LR của block cuối và $0<\lambda\le1$. Task head thường được đặt trong group riêng với learning rate $\eta_{\mathrm{head}}$.

Một recipe thường gặp:

- Token/patch embeddings: LR nhỏ nhất.
- Transformer block đầu: LR nhỏ.
- Các block sâu hơn: LR tăng dần.
- Task head: LR lớn nhất.

Với language models, có thể có token embeddings, positional embeddings, encoder/decoder stacks, cross-attention, projection head và task head. Phải xác định đúng thứ tự layer và module; tên tham số của từng framework có thể khác nhau.

### Pseudocode phân nhóm theo layer index

~~~python
def layerwise_lr_groups(
    model,
    layer_parameter_map,
    head_parameter_names,
    head_lr,
    top_backbone_lr,
    decay_rate=0.9,
    weight_decay=0.01,
):
    # layer_parameter_map: {layer_id: iterable of backbone parameter names}
    max_layer = max(layer_parameter_map)
    name_to_parameter = dict(model.named_parameters())
    groups = []
    assigned = set()

    for layer_id, parameter_names in layer_parameter_map.items():
        names = list(parameter_names)
        parameters = []
        for name in names:
            if name not in name_to_parameter:
                raise KeyError(f"Unknown parameter name: {name}")
            if name in assigned:
                raise ValueError(f"Parameter assigned more than once: {name}")
            parameter = name_to_parameter[name]
            if parameter.requires_grad:
                parameters.append(parameter)
                assigned.add(name)
        if not parameters:
            continue

        multiplier = decay_rate ** (max_layer - layer_id)
        groups.append({
            "params": parameters,
            "lr": top_backbone_lr * multiplier,
            "weight_decay": weight_decay,
            "group_name": f"backbone_layer_{layer_id}",
        })

    head_parameters = []
    for name in head_parameter_names:
        if name not in name_to_parameter:
            raise KeyError(f"Unknown head parameter name: {name}")
        if name in assigned:
            raise ValueError(f"Parameter assigned more than once: {name}")
        parameter = name_to_parameter[name]
        if parameter.requires_grad:
            head_parameters.append(parameter)
            assigned.add(name)
    if head_parameters:
        groups.append({
            "params": head_parameters,
            "lr": head_lr,
            "weight_decay": weight_decay,
            "group_name": "head",
        })

    trainable_names = {
        name for name, parameter in model.named_parameters()
        if parameter.requires_grad
    }
    if assigned != trainable_names:
        missing = sorted(trainable_names - assigned)
        extra = sorted(assigned - trainable_names)
        raise ValueError(
            f"Parameter mapping mismatch; missing={missing}, extra={extra}"
        )

    return groups
~~~

Hàm nhận mapping đầy đủ cho backbone và danh sách tên parameters của head. Layer có index lớn nhất nhận top_backbone_lr; các layer thấp hơn giảm theo decay_rate. Head có learning rate riêng. Ví dụ không tách bias/normalization khỏi weight decay; nếu recipe yêu cầu no-decay parameters, hãy chia từng layer/head thành hai groups và giữ nguyên kiểm tra không trùng/không sót.

## 13. Chọn chiến lược fine-tuning theo dữ liệu và domain shift

Không phải mọi pretrained model đều cần full fine-tuning. Chiến lược phụ thuộc vào số lượng nhãn, độ khác biệt giữa source/target domains và chi phí cập nhật.

### Frozen feature extractor

Đóng băng toàn bộ backbone, trích xuất features và huấn luyện một head mới. Phù hợp khi:

- Target dataset rất nhỏ.
- Source và target domains tương đối gần nhau.
- Cần baseline nhanh, ít compute.
- Muốn giữ nguyên backbone dùng chung cho nhiều tasks.

Hạn chế là biểu diễn pretrained không thể thích nghi với các đặc điểm mới của target domain.

### Partial fine-tuning

Chỉ mở khóa một số blocks/stages gần output. Đây là lựa chọn trung gian giữa frozen backbone và full fine-tuning. Nó thường giảm số tham số cập nhật, giảm memory cho optimizer state và hạn chế thay đổi tầng đầu.

### Full fine-tuning

Mở khóa toàn bộ backbone và head. Phù hợp khi có đủ dữ liệu/regularization hoặc domain shift đáng kể. Nên dùng LR nhỏ hơn cho backbone và theo dõi validation gap để phát hiện catastrophic forgetting.

### Parameter-efficient fine-tuning

Adapters, LoRA hoặc prompt tuning chỉ thêm/cập nhật một phần nhỏ parameters. Có thể đặt learning rate riêng cho parameters mới và giữ backbone frozen. Đây là một lựa chọn khi bộ nhớ hoặc chi phí lưu nhiều task-specific checkpoints là ràng buộc.

### Bảng chọn chiến lược ban đầu

| Tình huống | Baseline nên so sánh | Rủi ro chính |
| --- | --- | --- |
| Ít nhãn, domain gần | Frozen head, partial fine-tuning | Head overfit |
| Ít nhãn, domain xa | Partial fine-tuning, adapters/LoRA, augmentation | Full fine-tuning overfit hoặc frozen features thiếu thích nghi |
| Nhiều nhãn, domain gần | Full fine-tuning với discriminative LR | Cập nhật backbone quá mạnh |
| Nhiều nhãn, domain xa | Full fine-tuning, gradual unfreezing | Catastrophic forgetting và chi phí |
| Nhiều tasks dùng chung backbone | Frozen/parameter-efficient fine-tuning | Khả năng biểu diễn bị giới hạn |

Đây là gợi ý chọn baseline, không thay thế validation trên target data.

## 14. Thiết kế thí nghiệm và đánh giá fine-tuning schedule

### Bước 1 — Xác định split theo đơn vị độc lập

Chia train/validation/test theo đối tượng độc lập phù hợp với ứng dụng: người dùng, bệnh nhân, thiết bị, sản phẩm, phiên ghi âm, thời gian hoặc nguồn dữ liệu. Nếu các bản ghi gần trùng hoặc cùng một thực thể xuất hiện ở nhiều split, metric có thể bị lạc quan.

### Bước 2 — Khóa pretrained checkpoint và preprocessing

Ghi rõ:

- Model architecture và checkpoint/version.
- Pretraining source/task nếu biết.
- Input resolution, normalization/tokenization và augmentation.
- Cách khởi tạo/thay task head.
- Label mapping và class weights nếu có.

Không dùng preprocessing khác nhau giữa các schedule trong cùng một so sánh.

### Bước 3 — Thiết lập baseline

Ít nhất nên có các baseline phù hợp:

1. Frozen backbone + train head.
2. Full fine-tuning với cùng LR cho tất cả parameters.
3. Discriminative LR.
4. Partial/gradual unfreezing.

Nếu tài nguyên cho phép, thêm LLRD hoặc parameter-efficient fine-tuning.

### Bước 4 — Tune LR theo validation

Tìm LR cho head trước, sau đó chọn backbone LR/multiplier. Có thể dùng LR range test hoặc thử log-spaced values, nhưng cần giữ validation protocol cố định.

Không nên tune đồng thời quá nhiều yếu tố như layer decay, dropout, weight decay, warmup length và unfreezing schedule nếu chưa có đủ compute; thay đổi từng nhóm yếu tố để biết nguyên nhân.

### Bước 5 — Chạy nhiều seeds

Với mỗi cấu hình, chạy nhiều random seeds nếu tài nguyên cho phép. Dùng cùng seed list giữa các cấu hình để giảm nhiễu khi so sánh. Báo mean/std hoặc confidence interval, không chỉ kết quả tốt nhất.

### Bước 6 — Theo dõi metric theo epoch

Ghi:

- Train loss và validation loss.
- Accuracy, macro-F1, per-class precision/recall hoặc metric theo task.
- Learning rate của từng parameter group.
- Gradient norm hoặc update norm theo stage.
- Trainable parameter count.
- Runtime, peak memory và số optimizer updates.

Nếu train loss giảm nhưng validation tăng, có thể đang overfit hoặc cập nhật quá mạnh. Nếu cả train và validation đều không cải thiện, LR có thể quá nhỏ, head chưa học hoặc preprocessing/model mismatch.

### Bước 7 — Kiểm tra catastrophic forgetting

Nếu có khả năng đánh giá trên source validation set hoặc một benchmark giữ lại, theo dõi hiệu năng source task trước/sau fine-tuning. Với nhiều task, có thể đo forgetting trên các task trước đó.

Giảm source performance không phải lúc nào cũng xấu nếu target task là mục tiêu duy nhất, nhưng cần được biết khi backbone sẽ được tái sử dụng.

### Bước 8 — Chọn checkpoint và đánh giá test

Chọn checkpoint bằng validation metric đã định trước. Sau khi khóa schedule, LR multipliers, preprocessing và model selection rule, đánh giá test một lần. Nếu đổi quyết định sau khi xem test, cần một test set độc lập mới để báo cáo không thiên lệch.

## 15. Chẩn đoán learning-rate imbalance và lỗi fine-tuning

### Head học quá nhanh

Dấu hiệu:

- Train loss giảm rất nhanh nhưng validation kém.
- Head weights thay đổi mạnh qua vài updates.
- Logits quá tự tin trên train samples nhưng không tổng quát hóa.

Có thể giảm head LR, tăng regularization/augmentation hoặc dùng warmup. Kiểm tra label noise và class imbalance trước khi chỉ chỉnh optimizer.

### Backbone thay đổi quá mạnh

Dấu hiệu:

- Validation metric giảm sau khi mở khóa backbone.
- Feature distributions thay đổi mạnh so với pretrained checkpoint.
- Source-task performance giảm đáng kể.
- Train loss dao động hoặc tăng sau khi mở khóa thêm stages.

Giảm backbone LR, tăng layer-wise decay, mở khóa ít stage hơn hoặc dùng gradual unfreezing. Có thể giữ BatchNorm statistics cố định nếu batch nhỏ, nhưng phải kiểm tra domain shift.

### Backbone không thích nghi đủ

Dấu hiệu:

- Head-only và partial fine-tuning đều plateau.
- Target domain khác biệt rõ với source.
- Training loss và validation loss đều còn cao.

Thử mở khóa thêm stages, tăng backbone LR có kiểm soát, hoặc điều chỉnh preprocessing/architecture. Cần xác minh nhãn và dữ liệu trước khi kết luận LR quá nhỏ.

### Scheduler step sai đơn vị

Một lỗi thường gặp là cấu hình warmup/cosine theo số steps nhưng lại gọi scheduler theo epoch, hoặc ngược lại. Điều này làm LR giảm quá nhanh hoặc quá chậm.

Ghi rõ scheduler unit là optimizer updates hay epochs. Với gradient accumulation, số optimizer updates ít hơn số microbatches. Với distributed training, scheduler thường step theo optimizer update toàn cục, không step riêng từng worker.

### Optimizer bỏ sót parameters

Nếu mở khóa layer sau khi tạo optimizer nhưng không thêm parameters vào optimizer, chúng có gradient nhưng không được optimizer cập nhật. Có thể kiểm tra:

- Tập tên parameters có requires_grad=True.
- Tập parameters trong optimizer.param_groups.
- Tham số có thay đổi sau optimizer step hay không.

Kiểm tra cả parameters bị gán trùng vào nhiều groups và parameters không thuộc group nào.

### Weight decay quá lớn với pretrained weights

Weight decay mạnh có thể kéo parameters pretrained khỏi điểm khởi tạo hữu ích, nhất là khi LR cũng lớn. Thử giảm weight decay cho backbone, dùng AdamW và tách norm/bias groups. Không kết luận weight decay là nguyên nhân nếu chưa kiểm tra LR và gradient/update scale.

### Catastrophic forgetting

Fine-tuning có thể làm giảm khả năng của model trên source task hoặc domain cũ. Có thể giảm LR backbone, dùng rehearsal/mixed data nếu được phép, regularization hoặc parameter-efficient adaptation. Nếu chỉ target task quan trọng, trade-off cần được ghi rõ theo mục tiêu triển khai.

## 16. Case study: fine-tune ResNet cho tập ảnh sản phẩm

Giả sử có ResNet pretrained trên ImageNet và một tập ảnh sản phẩm gồm 12 classes. Mỗi class có số lượng ảnh khác nhau, tổng dữ liệu target nhỏ hơn tập pretraining nhiều bậc. Mục tiêu là phân loại sản phẩm mới với macro-F1 tốt và hạn chế overfitting.

### Thiết kế model

- Giữ ResNet backbone pretrained.
- Thay classification head bằng Linear layer có 12 outputs.
- Chuẩn hóa ảnh theo preprocessing tương thích checkpoint.
- Chia train/validation/test theo product IDs để ảnh của cùng một sản phẩm không lọt vào nhiều split.

### Các cấu hình so sánh

| Run | Chiến lược | Learning rate |
| --- | --- | --- |
| A | Frozen backbone + head | Head: $1\times10^{-3}$ |
| B | Full fine-tuning, uniform LR | Toàn mạng: $1\times10^{-4}$ |
| C | Discriminative LR | Head: $1\times10^{-3}$; layer4: $1\times10^{-4}$; layer3: $5\times10^{-5}$; tầng đầu: $1\times10^{-5}$ |
| D | Gradual unfreezing + discriminative LR | Head trước, sau đó layer4, cuối cùng toàn backbone |

Các LR chỉ là giá trị khởi đầu minh họa, không phải cấu hình tối ưu đã được benchmark.

### Protocol

1. Dùng cùng split, augmentation, batch size và evaluation code.
2. Chạy mỗi cấu hình với cùng danh sách seeds.
3. Tune LR/schedule trên validation macro-F1.
4. Theo dõi train/validation loss, per-class recall, LR từng group và peak memory.
5. Kiểm tra hiệu năng theo class frequency và nhóm ảnh có điều kiện ánh sáng khác nhau.
6. Chọn cấu hình theo validation rồi đánh giá test một lần.

### Diễn giải kết quả

Nếu C/D cải thiện macro-F1 so với A, điều đó gợi ý một phần backbone cần thích nghi với target domain. Nếu A ngang hoặc hơn C/D, frozen features có thể đã đủ hoặc target dataset quá nhỏ để fine-tune nhiều tham số. Nếu B kém C, uniform LR có thể cập nhật các tầng pretrained quá mạnh hoặc head chưa được tối ưu phù hợp.

Không thể kết luận discriminative LR luôn tốt hơn uniform LR từ một dataset. Cần báo mean/std qua seeds và kiểm tra liệu khác biệt có ổn định trên test/holdout domain hay không.

## 17. Các lỗi thường gặp

1. **Dùng cùng LR cho mọi tầng theo mặc định:** có thể cập nhật backbone pretrained quá mạnh hoặc làm head học quá chậm.
2. **Đặt backbone LR quá nhỏ:** model không thích nghi được với target domain.
3. **Đặt head LR quá lớn:** head overfit hoặc làm logits bất ổn.
4. **Nhầm discriminative LR với scheduler:** một kỹ thuật phân nhóm parameters, kỹ thuật kia thay đổi LR theo thời gian.
5. **LLRD index ngược:** layer gần input nhận LR lớn hơn ngoài ý muốn.
6. **Không kiểm tra parameter groups:** prefix sai có thể gán LR sai hoặc bỏ sót parameters.
7. **Mở khóa layer nhưng quên optimizer:** parameters mới không được cập nhật.
8. **Thêm parameter group mà không kiểm tra scheduler:** base_lrs và schedule có thể không còn khớp.
9. **Tạo lại AdamW mà không ghi nhận reset state:** moment estimates bị mất giữa các phases.
10. **Gọi model.train() rồi quên BatchNorm:** running statistics vẫn thay đổi dù parameters đã frozen.
11. **Đóng băng BatchNorm quá mức:** statistics pretrained có thể không phù hợp target domain.
12. **Weight decay lên bias/norm không phù hợp:** có thể làm thay đổi scale/shift không cần thiết.
13. **Scheduler step sai tần suất:** LR giảm nhanh/chậm khác thiết kế.
14. **Không tính gradient accumulation:** tổng scheduler steps bị khai báo sai.
15. **Chọn schedule bằng test set:** tạo selection bias.
16. **Không chạy nhiều seeds:** đánh giá bị chi phối bởi initialization hoặc sampling noise.
17. **Chỉ báo accuracy trên dữ liệu lệch lớp:** bỏ sót class hiếm.
18. **Bỏ qua source performance:** không phát hiện catastrophic forgetting khi cần tái sử dụng model.
19. **Thay LR, augmentation và unfreezing cùng lúc:** không xác định được nguyên nhân cải thiện.
20. **Coi layer đầu luôn tổng quát:** domain shift có thể làm cả low-level features cần adaptation.

## 18. Bài tập tự luyện

### Bài A — Tính discriminative learning rates

Base learning rate là $8\times10^{-4}$. Head có multiplier 1, backbone stage cuối 0,1, stage giữa 0,05 và stage đầu 0,01. Tính learning rate cho từng group.

### Bài B — LLRD

Một backbone có 5 layer groups, layer gần output nhất dùng LR $2\times10^{-4}$ và decay factor $\lambda=0,8$. Tính LR của group cách top 1, 2 và 4 bước.

### Bài C — Chọn chiến lược unfreezing

Target dataset rất nhỏ và domain gần source. Đề xuất thứ tự fine-tuning và giải thích khi nào nên dừng ở frozen head hoặc partial fine-tuning.

### Bài D — Scheduler

Một training run có 10.000 optimizer updates, warmup 500 updates. Nêu công thức warmup + cosine sau warmup và vì sao không nên gọi scheduler theo từng microbatch nếu đang gradient accumulation.

### Bài E — BatchNorm

Backbone BatchNorm parameters có requires_grad=False nhưng running mean/variance vẫn thay đổi. Vì sao? Nêu cách giữ running statistics pretrained trong khi head vẫn train.

### Bài F — Optimizer state

Sau phase head-only, nhóm mở khóa layer4 và tạo optimizer AdamW mới. Điều gì xảy ra với moment estimates của head? Nêu một lựa chọn khác và trade-off.

### Bài G — Đánh giá

Uniform LR đạt train accuracy cao hơn nhưng validation macro-F1 thấp hơn discriminative LR. Đề xuất các phân tích để xác định nguyên nhân và cách báo cáo.

### Đáp án tự đối chiếu

**A.** Head: $8\times10^{-4}$; stage cuối: $8\times10^{-5}$; stage giữa: $4\times10^{-5}$; stage đầu: $8\times10^{-6}$.

**B.** Cách top 1: $2\times10^{-4}\times0,8=1,6\times10^{-4}$. Cách top 2: $1,28\times10^{-4}$. Cách top 4: $8,192\times10^{-5}$.

**C.** Bắt đầu frozen backbone + head. Nếu validation còn cải thiện khi mở khóa stage cuối, chuyển sang partial fine-tuning với LR backbone nhỏ hơn head. Dừng nếu validation đạt ngưỡng, full fine-tuning không cải thiện ổn định hoặc train/validation gap tăng.

**D.** Warmup multiplier có thể là $(t+1)/500$ cho $t<500$; sau đó dùng $\frac12[1+\cos(\pi(t-500)/(10000-500))]$, có thể thêm LR floor. Với gradient accumulation, scheduler step sau optimizer update thực tế; step từng microbatch làm schedule chạy nhanh hơn số updates dự kiến.

**E.** requires_grad chỉ đóng băng gradient/parameter updates; BatchNorm running statistics là buffers được cập nhật trong training mode. Gọi model.train(), sau đó đặt các BatchNorm modules của backbone về eval; affine parameters vẫn có thể train nếu requires_grad=True.

**F.** Tạo optimizer mới reset Adam first/second moments của head và các parameters khác. Có thể giữ optimizer hiện tại rồi add_param_group cho layer4, nhưng cần đồng bộ scheduler và kiểm tra LR/base_lrs.

**G.** So sánh train/validation curves, per-class recall/F1, LR/gradient norms theo group, trainable parameter counts, seeds và class imbalance. Uniform LR có thể overfit hoặc phá biểu diễn pretrained. Báo mean/std, validation/test metrics, schedule, compute và protocol split; không chỉ báo train accuracy.

## 19. Checklist thiết kế fine-tuning schedule

- [ ] Xác định source checkpoint, target task và mức độ domain shift.
- [ ] Xác định đơn vị split độc lập để tránh leakage.
- [ ] Thiết lập frozen-head baseline.
- [ ] So sánh partial và full fine-tuning khi phù hợp.
- [ ] Chọn parameter groups rõ ràng theo module/stage.
- [ ] Kiểm tra mọi trainable parameter thuộc đúng một group.
- [ ] Đặt head LR và backbone LR/multipliers có cơ sở.
- [ ] Nếu dùng LLRD, xác minh layer index và decay direction.
- [ ] Chọn gradual unfreezing hoặc full unfreezing theo dữ liệu/validation.
- [ ] Xác định optimizer, weight decay và no-decay parameters.
- [ ] Quyết định BatchNorm running statistics policy.
- [ ] Chọn scheduler và đơn vị step (epoch hay optimizer update).
- [ ] Với gradient accumulation, step scheduler sau optimizer update thực tế.
- [ ] Khi unfreeze, cập nhật optimizer groups và scheduler nhất quán.
- [ ] Ghi rõ optimizer state được giữ hay reset giữa các phases.
- [ ] Theo dõi LR, loss, metrics, gradient/update norms và parameter counts.
- [ ] Chạy nhiều seeds và báo độ biến thiên.
- [ ] Đánh giá per-class/subgroup và catastrophic forgetting khi cần.
- [ ] Chọn checkpoint bằng validation, đánh giá test sau khi khóa cấu hình.
- [ ] Lưu checkpoint, config, data version, seeds và evaluation protocol.

**Kết luận:** Discriminative learning rate giúp điều chỉnh tốc độ cập nhật theo vai trò của từng nhóm tầng; layer-wise decay là một cách triển khai có hệ thống theo độ sâu. Gradual unfreezing kiểm soát thời điểm mở khóa các tầng, còn warmup/cosine hoặc scheduler khác điều chỉnh learning rate theo thời gian. Khi kết hợp các kỹ thuật này, cần quản lý parameter groups, optimizer state, BatchNorm statistics và scheduler steps nhất quán. Trong **AI_DEEP_LEARNING**, lựa chọn fine-tuning schedule phải được so sánh với frozen-head và uniform-LR baselines trên validation protocol phù hợp, đồng thời cân nhắc hiệu năng, độ ổn định và chi phí triển khai.
