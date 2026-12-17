# Huấn luyện Transformer với warmup, khởi tạo và lịch tối ưu phù hợp

Transformer có thể biểu diễn quan hệ giữa nhiều vị trí trong chuỗi, nhưng việc huấn luyện ổn định đòi hỏi phối hợp đúng giữa **khởi tạo tham số, chuẩn hóa, optimizer, learning-rate schedule và cách tổ chức batch**. Learning rate quá lớn ở đầu quá trình có thể làm các cập nhật đầu tiên phá vỡ biểu diễn; learning rate quá nhỏ làm mô hình học chậm; còn một lịch giảm không phù hợp có thể khiến mô hình chưa hội tụ hoặc mất khả năng thích nghi trước khi kết thúc ngân sách huấn luyện.

Bài học tập trung vào cách xây dựng một quy trình huấn luyện Transformer có thể kiểm soát và tái lập: chọn initialization phù hợp với kiến trúc, dùng Adam/AdamW đúng cách, thiết kế warmup và decay, quản lý gradient, token padding, mixed precision và checkpoint. Các ví dụ áp dụng cho mô hình văn bản, âm thanh, chuỗi thời gian và các Transformer trên dữ liệu thị giác.

Bài học thuộc chương **Attention và Transformer** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Learning-rate schedule không thể sửa một kiến trúc hoặc pipeline có lỗi. Trước khi tinh chỉnh warmup, hãy xác minh tensor shape, mask, loss, initialization, số token hợp lệ và quy trình validation. Mọi con số learning rate, warmup steps và weight decay trong bài là điểm khởi đầu cần kiểm chứng trên dữ liệu và ngân sách thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao Transformer nhạy với initialization, learning rate và độ sâu mạng.
2. Phân biệt Pre-LayerNorm và Post-LayerNorm, hiểu ảnh hưởng đến dòng gradient.
3. Chọn cách khởi tạo Linear, embedding, LayerNorm và residual branch phù hợp.
4. Phân biệt Adam với AdamW và hiểu decoupled weight decay.
5. Giải thích mục đích warmup và viết được lịch warmup kết hợp decay.
6. So sánh Noam/inverse-square-root, cosine decay và linear decay.
7. Xác định learning rate schedule theo optimizer update hoặc số token đã xử lý.
8. Quản lý batch theo token, gradient accumulation, clipping và mixed precision.
9. Tính loss đúng khi có PAD, causal mask và target shift.
10. Viết ví dụ huấn luyện Transformer trong PyTorch và TensorFlow/Keras.
11. Theo dõi dấu hiệu mất ổn định và thiết kế validation/checkpoint.
12. So sánh các lịch tối ưu bằng thực nghiệm có kiểm soát.

## 2. Vì sao huấn luyện Transformer cần thiết kế cẩn thận?

Một Transformer encoder/decoder gồm nhiều khối attention và feed-forward nối qua residual connections. Mỗi khối có thể có nhiều phép chiếu Linear, normalization, activation và attention. Sai lệch ở một số bước đầu có thể lan truyền qua nhiều lớp.

Các hiện tượng thường gặp:

- **Gradient quá lớn:** loss tăng đột ngột, gradient norm cao, tham số cập nhật quá mạnh.
- **Gradient quá nhỏ:** loss giảm rất chậm hoặc một số lớp học yếu.
- **Loss/activation thành NaN hoặc Inf:** có thể do learning rate, precision, dữ liệu hoặc phép toán không ổn định.
- **Warmup quá ngắn:** cập nhật đầu tiên quá lớn khi biểu diễn còn ngẫu nhiên.
- **Warmup quá dài:** mô hình dành nhiều ngân sách ở learning rate thấp và học chậm.
- **Decay quá sớm:** learning rate giảm trước khi mô hình đạt vùng hội tụ tốt.
- **Decay quá muộn:** mô hình dao động quanh nghiệm hoặc chưa tinh chỉnh đủ.
- **Batch không nhất quán:** số token hợp lệ thay đổi mạnh nhưng learning rate và loss normalization không được kiểm soát.

Không có một schedule tối ưu cho mọi Transformer. Mô hình encoder nhỏ, decoder ngôn ngữ rất lớn, Transformer cho âm thanh và Vision Transformer có quy mô dữ liệu, batch, độ sâu và mục tiêu khác nhau.

## 3. Initialization: khởi tạo tham số trước khi học

Initialization quyết định phân phối giá trị ban đầu của trọng số. Một khởi tạo phù hợp giúp tín hiệu forward và gradient không tăng/giảm quá nhanh qua nhiều lớp.

### 3.1. Xavier/Glorot initialization

Với Linear có \(n_{\mathrm{in}}\) đầu vào và \(n_{\mathrm{out}}\) đầu ra, Xavier cân bằng phương sai theo hai chiều:

\[
\operatorname{Var}(W)\approx
\frac{2}{n_{\mathrm{in}}+n_{\mathrm{out}}}.
\]

Dạng uniform thường dùng giới hạn:

\[
W_{ij}\sim
\mathcal U\left(
-\sqrt{\frac{6}{n_{\mathrm{in}}+n_{\mathrm{out}}}},
+\sqrt{\frac{6}{n_{\mathrm{in}}+n_{\mathrm{out}}}}
\right).
\]

Xavier thường là lựa chọn hợp lý cho Linear trong Transformer dùng activation gần tuyến tính hoặc attention projections. Đây là baseline, không phải yêu cầu cứng cho mọi kiến trúc.

### 3.2. Kaiming/He initialization

Kaiming initialization được thiết kế để phù hợp với activation như ReLU. Một dạng phương sai:

\[
\operatorname{Var}(W)\approx\frac{2}{n_{\mathrm{in}}}.
\]

Nếu feed-forward block dùng ReLU, He initialization có thể là lựa chọn phù hợp. Với GELU, SwiGLU hoặc các activation khác, cần dùng recipe của kiến trúc hoặc thử nghiệm thay vì áp công thức một cách máy móc.

### 3.3. Embedding initialization

Token embedding là bảng:

\[
E\in\mathbb R^{V\times d_{\mathrm{model}}},
\]

trong đó \(V\) là vocabulary size. Các mô hình thường khởi tạo embedding bằng phân phối chuẩn có độ lệch chuẩn nhỏ, chẳng hạn một giá trị theo recipe kiến trúc (ví dụ 0,02 trong một số họ mô hình). Không có một std duy nhất đúng cho mọi model.

Nếu có PAD token, embedding PAD có thể được cố định bằng zero hoặc được xử lý bằng mask tùy thiết kế. Điều quan trọng là PAD không được trở thành tín hiệu nội dung trong attention/loss.

### 3.4. LayerNorm initialization

LayerNorm thường khởi tạo:

\[
\gamma=\mathbf 1,\qquad \beta=\mathbf 0.
\]

Điều này làm normalization ban đầu gần phép chuẩn hóa chuẩn trước khi học scale/shift. Với RMSNorm, thường chỉ có scale và khởi tạo bằng 1; chi tiết tùy implementation.

### 3.5. Khởi tạo residual branch

Trong mạng rất sâu, nhiều residual branch có thể cộng dồn. Một số kiến trúc dùng residual scaling, depth-aware initialization hoặc zero-init cho projection cuối của một nhánh để kiểm soát độ lớn cập nhật ban đầu.

Không tự ý thêm hệ số residual scaling vào pretrained model hoặc kiến trúc có recipe riêng. Khi huấn luyện từ đầu, dùng đúng khởi tạo được thiết kế cho biến thể Transformer đang triển khai.

### 3.6. Tránh khởi tạo lại pretrained weights

Nếu tải checkpoint pretrained rồi thay classifier head, chỉ khởi tạo head mới. Khởi tạo lại toàn bộ backbone sẽ xóa thông tin đã học.

Với tied embeddings (embedding và output projection dùng chung trọng số), không khởi tạo cùng tham số hai lần theo hai recipe khác nhau. Kiểm tra việc chia sẻ tham số trước khi áp dụng initialization thủ công.

## 4. Pre-LayerNorm và Post-LayerNorm

LayerNorm có thể được đặt trước hoặc sau nhánh attention/feed-forward.

### 4.1. Post-LN

Dạng Post-LN thường được mô tả:

\[
x_{l+1}=\operatorname{LN}(x_l+F(x_l)).
\]

Residual branch \(F\) được cộng vào input, sau đó kết quả được chuẩn hóa. Transformer ban đầu dùng kiểu tổ chức này.

### 4.2. Pre-LN

Dạng Pre-LN:

\[
x_{l+1}=x_l+F(\operatorname{LN}(x_l)).
\]

Normalization nằm trước nhánh biến đổi, còn đường residual đi qua trực tiếp. Cách này thường tạo đường gradient ổn định hơn trong mạng sâu và phổ biến ở nhiều Transformer hiện đại.

### 4.3. So sánh

| Khía cạnh | Post-LN | Pre-LN |
|---|---|---|
| Vị trí LayerNorm | Sau phép cộng residual | Trước attention/MLP branch |
| Đường residual | Đi qua LayerNorm sau cộng | Có đường identity trực tiếp |
| Độ ổn định ở mạng sâu | Có thể nhạy với learning rate/warmup | Thường dễ tối ưu hơn ở độ sâu lớn |
| Tương thích checkpoint | Phải đúng kiến trúc gốc | Phải đúng kiến trúc gốc |
| Có thể thay trực tiếp? | Không | Không |

Pre-LN không loại bỏ nhu cầu warmup, clipping hoặc initialization tốt. Post-LN cũng không mặc định thất bại; nó có thể hoạt động tốt với recipe phù hợp. Không chuyển đổi vị trí LayerNorm của model pretrained rồi kỳ vọng giữ nguyên hành vi.

## 5. Adam và AdamW

### 5.1. Adam

Adam duy trì trung bình động của gradient và bình phương gradient:

\[
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
\]

\[
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
\]

Sau bias correction:

\[
\hat m_t=\frac{m_t}{1-\beta_1^t},\qquad
\hat v_t=\frac{v_t}{1-\beta_2^t}.
\]

Cập nhật tham số:

\[
\theta_t=
\theta_{t-1}
-\eta\frac{\hat m_t}{\sqrt{\hat v_t}+\epsilon}.
\]

Adam thích nghi learning rate theo từng tham số thông qua ước lượng moment. Điều này thường hữu ích cho các bài toán có gradient thưa hoặc scale khác nhau.

### 5.2. Weight decay và L2 regularization

L2 penalty thường cộng vào loss:

\[
L_{\mathrm{total}}=L_{\mathrm{task}}+\frac{\lambda}{2}\|\theta\|_2^2.
\]

Khi dùng optimizer thích nghi như Adam, đưa penalty vào gradient không tương đương hoàn toàn với việc giảm trực tiếp trọng số theo một hệ số decay độc lập, do gradient bị điều chỉnh bởi moment.

### 5.3. AdamW: decoupled weight decay

AdamW tách weight decay khỏi gradient của loss. Một cách viết khái quát:

\[
\theta_t
=\theta_{t-1}
-\eta\frac{\hat m_t}{\sqrt{\hat v_t}+\epsilon}
-\eta\lambda\theta_{t-1}.
\]

Đây là cách decouple decay khỏi adaptive gradient update. AdamW thường được dùng làm baseline cho Transformer hiện đại.

### 5.4. Betas và epsilon

Một số cấu hình thường gặp:

| Ngữ cảnh | Betas thường thấy | Epsilon | Ghi chú |
|---|---|---|---|
| Transformer gốc trong paper | (0,9; 0,98) | \(10^{-9}\) | Dùng Adam cùng Noam schedule |
| Nhiều recipe Transformer hiện đại | (0,9; 0,95) | \(10^{-8}\) | Thay đổi theo kiến trúc và precision |
| Fine-tune pretrained model | (0,9; 0,999) hoặc recipe checkpoint | \(10^{-8}\) | Learning rate nhỏ, cần validation |

Đây là ví dụ về recipe đã được dùng, không phải bảng quy tắc phổ quát. Khi tái lập một model, ưu tiên cấu hình của paper/checkpoint tương ứng.

## 6. Parameter groups và weight decay

Không phải mọi tham số đều cần weight decay giống nhau. Một recipe phổ biến là:

- Áp dụng weight decay cho phần lớn ma trận trọng số Linear/attention;
- Không áp dụng hoặc áp dụng riêng cho bias;
- Thường không decay tham số scale/bias của LayerNorm/RMSNorm;
- Xử lý embedding và output head theo recipe cụ thể.

Ví dụ phân nhóm trong PyTorch:

~~~python
decay_params = []
no_decay_params = []

for name, parameter in model.named_parameters():
    if not parameter.requires_grad:
        continue

    is_norm_or_bias = (
        parameter.ndim == 1
        or name.endswith(".bias")
        or "norm" in name.lower()
    )

    if is_norm_or_bias:
        no_decay_params.append(parameter)
    else:
        decay_params.append(parameter)

optimizer = torch.optim.AdamW(
    [
        {"params": decay_params, "weight_decay": 0.1},
        {"params": no_decay_params, "weight_decay": 0.0},
    ],
    lr=3e-4,
    betas=(0.9, 0.95),
    eps=1e-8,
)
~~~

Giá trị weight decay 0,1 và learning rate trong ví dụ chỉ minh họa. Một số kiến trúc có embedding hoặc tham số đặc biệt cần xử lý riêng. Không dùng quy tắc parameter.ndim == 1 làm tiêu chí duy nhất nếu model có tensor một chiều không phải normalization.

## 7. Warmup: tăng learning rate có kiểm soát ở đầu quá trình

### 7.1. Warmup là gì?

Warmup bắt đầu bằng learning rate thấp rồi tăng dần tới mức mục tiêu trong một số optimizer updates đầu tiên.

Với warmup tuyến tính trong \(W\) bước và peak learning rate \(\eta_{\max}\):

\[
\boxed{
\eta_t=\eta_{\max}\frac{t}{W},
\quad 1\le t\le W
}
\]

Sau bước W, lịch chuyển sang giai đoạn decay hoặc giữ learning rate tùy recipe.

### 7.2. Vì sao warmup có ích?

Ở đầu quá trình:

- Trọng số mới khởi tạo chưa tạo biểu diễn hữu ích;
- Moment estimates của Adam còn đang hình thành;
- Activation và gradient có thể thay đổi mạnh;
- Batch đầu tiên có thể có phân phối khác các batch tiếp theo;
- Mạng sâu có thể nhạy với cập nhật lớn ở residual branches.

Warmup giảm độ lớn cập nhật ban đầu và cho optimizer thời gian tích lũy moment. Nó thường cải thiện độ ổn định, nhưng không phải lúc nào cũng cần warmup dài.

### 7.3. Chọn số warmup steps

Một số recipe dùng vài trăm đến vài nghìn optimizer updates; một số recipe hiện đại chọn warmup theo tỷ lệ tổng số steps hoặc số token. Ví dụ 1–10% tổng số updates có thể là vùng thử ban đầu, nhưng tỷ lệ phù hợp tùy model, batch và dataset.

Không chọn warmup chỉ theo số epoch nếu mỗi epoch có số batch/token khác nhau. Ghi rõ:

- Warmup tính theo optimizer updates hay tokens;
- Batch size và gradient accumulation;
- Tổng số updates dự kiến;
- Peak learning rate;
- Quy tắc chuyển sang decay.

### 7.4. Warmup không phải gradient clipping

Warmup điều chỉnh learning rate theo thời gian. Gradient clipping giới hạn norm của gradient tại từng update. Hai kỹ thuật giải quyết vấn đề khác nhau và có thể dùng đồng thời.

## 8. Noam schedule: warmup và inverse-square-root decay

Transformer gốc dùng một lịch thường được gọi là Noam schedule. Với số bước \(t\), dimension \(d_{\mathrm{model}}\) và warmup \(W\):

\[
\boxed{
\eta_t
=d_{\mathrm{model}}^{-1/2}
\min\left(t^{-1/2},\ tW^{-3/2}\right)
}
\]

Có thể thêm hệ số nhân \(f\) để điều chỉnh scale:

\[
\eta_t
=f\,d_{\mathrm{model}}^{-1/2}
\min\left(t^{-1/2},\ tW^{-3/2}\right).
\]

### 8.1. Hai giai đoạn

- Khi \(t<W\), learning rate tăng tuyến tính theo t.
- Khi \(t>W\), learning rate giảm theo \(t^{-1/2}\).

Đỉnh learning rate ở gần bước warmup W:

\[
\eta_{\mathrm{peak}}
=f\,d_{\mathrm{model}}^{-1/2}W^{-1/2}.
\]

Do có hệ số \(d_{\mathrm{model}}^{-1/2}\), scale phụ thuộc dimension của biểu diễn.

### 8.2. Ví dụ trực giác

Nếu giữ \(d_{\mathrm{model}}\) và W cố định:

- Ở bước 100, nếu còn trong warmup, learning rate bằng một phần của peak;
- Ở bước W, đạt peak;
- Sau W, learning rate giảm chậm theo căn bậc hai của số bước.

Noam schedule không có một learning rate peak được nhập trực tiếp như cosine schedule; peak xuất phát từ \(d_{\mathrm{model}}\), W và hệ số f.

### 8.3. PyTorch LambdaLR cho Noam

~~~python
import math
import torch

d_model = 512
warmup_steps = 4000
factor = 1.0

def noam_multiplier(step_index):
    # LambdaLR truyền step_index bắt đầu từ 0.
    step = max(step_index + 1, 1)
    return (
        factor
        * (d_model ** -0.5)
        * min(
            step ** -0.5,
            step * (warmup_steps ** -1.5),
        )
    )

optimizer = torch.optim.Adam(
    model.parameters(),
    lr=1.0,  # base LR; multiplier tạo Noam scale
    betas=(0.9, 0.98),
    eps=1e-9,
)
scheduler = torch.optim.lr_scheduler.LambdaLR(
    optimizer,
    lr_lambda=noam_multiplier,
)
~~~

Với cấu hình này, giá trị learning rate thực là base LR nhân multiplier. Khi huấn luyện, gọi scheduler.step() sau optimizer update thành công. Các API scheduler có thể khác chi tiết theo phiên bản PyTorch; kiểm tra optimizer.param_groups[0]["lr"] ở vài bước đầu để xác nhận warmup đúng.

## 9. Warmup kết hợp cosine decay

Cosine decay tăng/giảm learning rate theo nửa chu kỳ cosine. Sau warmup, một lịch phổ biến:

\[
\eta_t
=\eta_{\min}
+\frac12(\eta_{\max}-\eta_{\min})
\left[
1+\cos\left(
\pi\frac{t-W}{T-W}
\right)
\right],
\]

với \(W\le t\le T\), trong đó T là tổng số optimizer updates.

Có thể đặt:

\[
\eta_{\min}=r\eta_{\max}
\]

với r là minimum LR ratio, ví dụ 0 hoặc 0,1 trong một số recipe.

### 9.1. Ưu điểm

- Dễ xác định peak learning rate;
- Learning rate giảm mượt;
- Phù hợp khi biết trước tổng số steps;
- Có thể dùng cho pretraining hoặc fine-tuning.

### 9.2. Hạn chế

- Cần ước lượng tổng số steps;
- Nếu training kéo dài hơn kế hoạch, LR có thể đã gần min;
- Nếu dừng sớm, lịch có thể chưa hoàn thành;
- Restart schedule hoặc cosine cycles tạo một recipe khác cần ghi rõ.

## 10. Linear decay và inverse-square-root decay

### 10.1. Linear decay

Sau warmup, learning rate giảm tuyến tính từ peak xuống min:

\[
\eta_t
=\eta_{\max}
-\frac{t-W}{T-W}
(\eta_{\max}-\eta_{\min}).
\]

Linear decay đơn giản, dễ tái lập và được dùng trong nhiều recipe pretraining/fine-tuning.

### 10.2. Inverse-square-root decay

\[
\eta_t\propto t^{-1/2}
\]

sau warmup. Noam schedule dùng dạng này. Lịch giảm tương đối chậm, phù hợp một số bài toán seq2seq/Transformer.

### 10.3. So sánh

| Schedule | Giai đoạn đầu | Sau warmup | Cần biết tổng steps? | Thường phù hợp |
|---|---|---|---:|---|
| Noam | Linear warmup | \(t^{-1/2}\) | Không bắt buộc | Recipe Transformer gốc |
| Warmup + cosine | Linear warmup | Cosine decay | Có | Training có ngân sách steps cố định |
| Warmup + linear | Linear warmup | Linear decay | Có | Fine-tuning hoặc lịch đơn giản |
| Constant after warmup | Linear warmup | Giữ LR | Không | Một số tác vụ/recipe đặc thù |
| Reduce-on-plateau | Tùy cấu hình | Dựa validation metric | Không cố định | Một số supervised tasks; cần cẩn trọng với validation nhiễu |

Reduce-on-plateau không thay thế một recipe Transformer đã được xác nhận. Validation metric của generation có thể nhiễu và tốn thời gian; scheduler phản ứng với metric không ổn định có thể làm learning rate thay đổi ngoài ý muốn.

## 11. Chọn peak learning rate và batch size

Learning rate tối ưu phụ thuộc vào:

- Kiến trúc và độ sâu;
- Pre-LN hay Post-LN;
- Batch size theo số token;
- Số layer và hidden dimension;
- Optimizer, betas, epsilon và weight decay;
- Precision FP32/BF16/FP16;
- Dataset size và noise;
- Fine-tuning hay training from scratch.

### 11.1. Batch size theo token

Với ngôn ngữ, batch size theo số chuỗi có thể gây hiểu nhầm vì độ dài câu khác nhau. Một batch 32 chuỗi ngắn có thể chứa ít token hơn nhiều so với 32 chuỗi dài.

Nên ghi:

\[
\text{tokens per update}
\approx
\text{tokens per microbatch}
\times
\text{gradient accumulation}
\times
\text{number of devices}.
\]

Nếu padding nhiều, phân biệt tổng vị trí tensor với số token hợp lệ. Loss thường nên được chuẩn hóa theo số token hợp lệ.

### 11.2. Gradient accumulation

Gradient accumulation mô phỏng batch lớn bằng nhiều microbatch trước khi optimizer update:

1. Zero gradient;
2. Backward trên từng microbatch;
3. Cộng gradient;
4. Clip gradient sau khi tích lũy;
5. Optimizer step;
6. Scheduler step.

Nếu scheduler tăng step ở mỗi microbatch thay vì mỗi optimizer update, warmup/decay sẽ chạy nhanh hơn dự kiến. Nếu microbatch có số token hợp lệ khác nhau, cần chuẩn hóa gradient theo tổng số token hợp lệ của cả accumulation window để tránh mỗi microbatch có trọng số ngang nhau một cách sai lệch.

### 11.3. Không scale learning rate một cách máy móc

Tăng batch size không đồng nghĩa có thể tăng learning rate theo đúng cùng tỷ lệ trong mọi Transformer. Hãy thử một số peak LR trong validation, giữ các yếu tố khác cố định và theo dõi loss/gradient norm.

## 12. Gradient clipping và ổn định số học

### 12.1. Global norm clipping

Với gradient gộp \(g\), global norm:

\[
\|g\|_2=\sqrt{\sum_i g_i^2}.
\]

Nếu norm lớn hơn ngưỡng c, scale gradient:

\[
g\leftarrow g\cdot\min\left(1,\frac{c}{\|g\|_2}\right).
\]

Một ngưỡng như 1,0 có thể là điểm bắt đầu trong một số recipe, nhưng cần kiểm tra phân phối norm thực tế.

### 12.2. Khi nào clip?

- Sau backward;
- Sau khi unscale gradient nếu dùng GradScaler FP16;
- Sau khi cộng gradient accumulation;
- Trước optimizer step.

Clip từng microbatch trước khi cộng có thể khác clip gradient tổng; nếu dùng accumulation, ghi rõ cách làm.

### 12.3. Theo dõi gradient norm

Ghi global norm theo optimizer update hoặc theo một khoảng steps. Nếu norm thường xuyên vượt ngưỡng, clipping có thể hoạt động liên tục và làm thay đổi cập nhật. Cần xem xét learning rate, loss scaling, dữ liệu bất thường hoặc bug trong mask/loss.

### 12.4. Mixed precision

- BF16 có exponent range rộng hơn FP16 và thường ít cần GradScaler trên phần cứng hỗ trợ.
- FP16 có thể cần gradient scaling để tránh underflow.
- Một số phép toán nhạy cảm có thể cần tính bằng FP32.
- Kiểm tra loss, gradient và output có NaN/Inf.

Mixed precision là lựa chọn tính toán, không thay thế initialization hoặc schedule phù hợp.

## 13. Loss, padding và causal mask trong training

Với language modeling hoặc seq2seq, logits thường có shape:

\[
Z\in\mathbb R^{B\times T\times V},
\]

trong đó V là vocabulary size. Target token có shape \((B,T)\).

Cross-entropy phải bỏ PAD/ignore positions:

\[
L=
-\frac1{N_{\mathrm{valid}}}
\sum_{(b,t)\in\mathcal V}
\log p_\theta(y_{b,t}\mid x_b).
\]

Ba loại mask cần tách biệt:

- **Padding mask:** ngăn attention sử dụng PAD như token thật.
- **Causal mask:** ngăn decoder nhìn token tương lai.
- **Loss mask/ignore index:** loại vị trí PAD hoặc nhãn không hợp lệ khỏi loss.

Mask sai có thể khiến loss giảm nhưng mô hình học sai nhiệm vụ. Ví dụ decoder causal thiếu mask có thể nhìn đáp án tương lai khi training, tạo metric train rất cao nhưng inference thất bại.

## 14. PyTorch: warmup + cosine schedule

Ví dụ sau dùng peak learning rate, warmup steps và tổng số optimizer updates đã biết. LambdaLR được gọi sau mỗi optimizer update.

~~~python
import math
import torch

peak_lr = 3e-4
warmup_steps = 2_000
total_steps = 100_000
min_lr_ratio = 0.1

def warmup_cosine_multiplier(step_index):
    # step_index của LambdaLR bắt đầu từ 0.
    step = step_index + 1

    if step <= warmup_steps:
        return step / warmup_steps

    progress = (step - warmup_steps) / max(
        total_steps - warmup_steps, 1
    )
    progress = min(max(progress, 0.0), 1.0)

    cosine = 0.5 * (1.0 + math.cos(math.pi * progress))
    return min_lr_ratio + (1.0 - min_lr_ratio) * cosine

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=peak_lr,
    betas=(0.9, 0.95),
    eps=1e-8,
    weight_decay=0.1,
)

scheduler = torch.optim.lr_scheduler.LambdaLR(
    optimizer,
    lr_lambda=warmup_cosine_multiplier,
)
~~~

Lịch được xác định theo optimizer updates, không theo số batch đã đọc. Nếu training dùng gradient accumulation, scheduler.step() chỉ được gọi sau optimizer update. Kiểm tra learning rate đầu, ở cuối warmup và gần cuối lịch trước khi chạy dài.

## 15. PyTorch: một vòng training Transformer có clipping

Ví dụ giả định model nhận input_ids và attention_mask, trả logits \((B,T,V)\); target đã được shift phù hợp với kiến trúc. Mẫu này dùng BF16 autocast trên CUDA nếu thiết bị hỗ trợ.

~~~python
import torch
import torch.nn.functional as F

device = torch.device("cuda")
model = model.to(device)
model.train()

pad_id = 0
max_grad_norm = 1.0

for batch in train_loader:
    input_ids = batch["input_ids"].to(device)
    attention_mask = batch["attention_mask"].to(device)
    targets = batch["labels"].to(device)

    optimizer.zero_grad(set_to_none=True)

    with torch.autocast(
        device_type="cuda",
        dtype=torch.bfloat16,
    ):
        logits = model(
            input_ids=input_ids,
            attention_mask=attention_mask,
        )
        vocab_size = logits.size(-1)
        loss = F.cross_entropy(
            logits.reshape(-1, vocab_size).float(),
            targets.reshape(-1),
            ignore_index=pad_id,
        )

    loss.backward()

    grad_norm = torch.nn.utils.clip_grad_norm_(
        model.parameters(),
        max_grad_norm,
    )

    optimizer.step()
    scheduler.step()

    # Có thể ghi loss, LR và grad_norm vào logger.
~~~

Đây là skeleton, không phải API chung cho mọi Transformer. Một số model trả object có trường logits, một số cần decoder_input_ids, labels hoặc mask riêng. Dùng BF16 chỉ khi GPU/runtime hỗ trợ; nếu dùng FP16, cần GradScaler và unscale trước clipping. Nếu optimizer step bị bỏ qua do overflow, scheduler cũng không nên tiến thêm một update.

### 15.1. Gradient accumulation

Với accumulation factor A, chỉ optimizer update sau A microbatch. Mẫu khái quát:

~~~python
optimizer.zero_grad(set_to_none=True)

for micro_step, batch in enumerate(train_loader):
    logits = model(...)
    loss = compute_loss(logits, batch) / accumulation_steps
    loss.backward()

    if (micro_step + 1) % accumulation_steps == 0:
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        scheduler.step()
        optimizer.zero_grad(set_to_none=True)
~~~

Đoạn trên giả định các microbatch có số token hợp lệ tương đương. Nếu độ dài khác nhau đáng kể, nên cộng loss dạng sum và chuẩn hóa theo tổng số token hợp lệ của accumulation window trước khi optimizer step.

## 16. TensorFlow/Keras: warmup + cosine decay

Keras cho phép định nghĩa learning-rate schedule phụ thuộc vào optimizer iteration.

~~~python
import math
import tensorflow as tf

class WarmupCosine(tf.keras.optimizers.schedules.LearningRateSchedule):
    def __init__(
        self,
        peak_lr,
        warmup_steps,
        total_steps,
        min_lr_ratio=0.1,
    ):
        super().__init__()
        self.peak_lr = peak_lr
        self.warmup_steps = warmup_steps
        self.total_steps = total_steps
        self.min_lr_ratio = min_lr_ratio

    def __call__(self, step):
        step = tf.cast(step, tf.float32)
        warmup = tf.cast(self.warmup_steps, tf.float32)
        total = tf.cast(self.total_steps, tf.float32)

        warmup_lr = self.peak_lr * (step + 1.0) / warmup

        progress = (step - warmup) / tf.maximum(total - warmup, 1.0)
        progress = tf.clip_by_value(progress, 0.0, 1.0)
        cosine = 0.5 * (1.0 + tf.cos(math.pi * progress))
        decay_lr = self.peak_lr * (
            self.min_lr_ratio + (1.0 - self.min_lr_ratio) * cosine
        )

        return tf.where(step < warmup, warmup_lr, decay_lr)

schedule = WarmupCosine(
    peak_lr=3e-4,
    warmup_steps=2_000,
    total_steps=100_000,
    min_lr_ratio=0.1,
)

optimizer = tf.keras.optimizers.AdamW(
    learning_rate=schedule,
    weight_decay=0.1,
    beta_1=0.9,
    beta_2=0.95,
    epsilon=1e-8,
    global_clipnorm=1.0,
)
~~~

Keras schedule nhận optimizer.iterations; do đó nó tăng theo optimizer updates. Nếu dùng custom training loop, đảm bảo chỉ apply gradients một lần cho mỗi update và không tự tăng step ở microbatch chưa cập nhật.

## 17. Theo dõi training và chẩn đoán lịch tối ưu

Không chỉ theo dõi training loss. Một dashboard tối thiểu nên có:

| Chỉ số | Dùng để phát hiện |
|---|---|
| Training loss | Mô hình có học hay không |
| Validation loss/metric | Tổng quát hóa, overfitting |
| Learning rate | Schedule có chạy đúng |
| Gradient global norm | Gradient quá lớn/nhỏ, clipping thường xuyên |
| Tokens per update | Batch thực tế và throughput |
| Updates/sec, tokens/sec | Hiệu quả huấn luyện |
| GPU memory | Giới hạn batch/context |
| NaN/Inf count | Bất ổn số học |
| Weight norm/activation statistics | Trọng số hoặc activation tăng bất thường |

### 17.1. Dấu hiệu learning rate quá cao

- Loss tăng mạnh hoặc dao động lớn ngay đầu;
- Gradient norm thường xuyên rất cao;
- Validation metric không ổn định;
- NaN/Inf xuất hiện sau một số updates;
- Model quality giảm khi tăng batch hoặc depth.

Thử giảm peak LR, kéo dài warmup, kiểm tra initialization và precision. Không tự động kéo dài warmup nếu nguyên nhân thực là bug mask hoặc dữ liệu.

### 17.2. Dấu hiệu learning rate quá thấp

- Training loss giảm rất chậm;
- Gradient norm nhỏ nhưng không có tiến triển;
- Mô hình chưa học được baseline trong ngân sách;
- Warmup chiếm tỷ lệ quá lớn trong toàn bộ training.

Thử tăng peak LR có kiểm soát hoặc rút ngắn warmup, giữ các yếu tố khác cố định.

### 17.3. Dấu hiệu decay không phù hợp

- LR giảm quá sớm: training còn cải thiện nhưng update trở nên quá nhỏ;
- LR giảm quá chậm: loss/metric dao động đến cuối;
- Min LR quá cao: model khó tinh chỉnh;
- Min LR bằng 0 quá sớm: không còn cập nhật có ích.

So sánh learning-rate curve với loss/validation curve, không đánh giá schedule chỉ bằng hình dạng toán học.

## 18. Validation, checkpoint và resume

Một quy trình tái lập cần lưu:

- Model state;
- Optimizer state (moment estimates);
- Scheduler state hoặc optimizer update count;
- GradScaler state nếu dùng FP16;
- Global step, epoch và số token đã xử lý;
- Config, seed, tokenizer/vocabulary và dataset revision;
- Best validation metric và quy tắc chọn checkpoint.

Nếu chỉ lưu model weights mà không lưu optimizer/scheduler state, resume có thể bắt đầu với moment estimates mới và learning rate sai vị trí.

Checkpoint best thường được chọn theo validation metric đã định; checkpoint latest dùng để resume. Không dùng test metric để chọn checkpoint hoặc điều chỉnh warmup/decay.

## 19. So sánh schedule bằng thực nghiệm

Muốn kết luận warmup-cosine tốt hơn Noam, cần kiểm soát các điều kiện:

1. Cùng kiến trúc, initialization và dữ liệu;
2. Cùng train/validation split;
3. Cùng effective tokens per update;
4. Cùng optimizer và weight decay, trừ yếu tố đang nghiên cứu;
5. Ngân sách optimizer updates hoặc tokens tương đương;
6. Cùng precision và phần cứng nếu so tốc độ;
7. Nhiều seed hoặc ít nhất báo rõ số lần chạy;
8. Chọn checkpoint theo cùng validation protocol.

Có thể so sánh theo hai góc nhìn:

- **Equal compute/tokens:** phương pháp nào cho metric tốt hơn trong cùng ngân sách;
- **Equal target quality:** phương pháp nào đạt ngưỡng chất lượng với ít tokens, thời gian hoặc năng lượng hơn.

Đừng chỉ so sánh best validation score nếu một schedule được thử nhiều peak LR/warmup hơn schedule còn lại. Ghi số cấu hình đã thử và ngân sách tuning.

### 19.1. Bảng thí nghiệm mẫu

| Run | Optimizer | Betas | Warmup | Decay | Peak LR | Tokens/update | Seed | Validation metric |
|---|---|---|---:|---|---:|---:|---:|---:|
| A | AdamW | (0,9; 0,95) | 2k | Cosine | 3e-4 | 64k | 1 | Đo |
| B | AdamW | (0,9; 0,95) | 4k | Cosine | 3e-4 | 64k | 1 | Đo |
| C | Adam | (0,9; 0,98) | 4k | Inverse sqrt | Theo Noam | 64k | 1 | Đo |

Các giá trị chỉ minh họa cách lập bảng, không phải kết quả hay khuyến nghị phổ quát. Với so sánh optimizer, cần quyết định có giữ weight decay tương đương về ý nghĩa hay dùng recipe tối ưu riêng cho từng optimizer.

## 20. Quy trình chọn cấu hình ban đầu

Một quy trình thực tế:

1. Xác minh model forward, mask, target shift và loss trên batch nhỏ.
2. Chọn initialization đúng recipe; không khởi tạo lại checkpoint pretrained.
3. Dùng AdamW hoặc optimizer theo paper/checkpoint.
4. Chọn batch theo số token hợp lệ và phần cứng.
5. Chọn peak LR thử nghiệm ở phạm vi nhỏ.
6. Thêm warmup tuyến tính; xác định warmup theo optimizer updates/tokens.
7. Chọn cosine, linear hoặc inverse-square-root decay theo ngân sách.
8. Dùng gradient clipping nếu recipe yêu cầu hoặc norm có đuôi lớn.
9. Bật BF16/FP16 sau khi baseline FP32 ổn định.
10. Theo dõi train/validation loss, LR, gradient norm và tokens/sec.
11. Lưu checkpoint kèm optimizer/scheduler state.
12. So sánh trên validation; giữ test cho đánh giá cuối.

Với fine-tuning pretrained model, peak LR thường nhỏ hơn training from scratch. Có thể dùng differential learning rates cho backbone và task head, nhưng schedule phải đồng bộ hoặc được định nghĩa rõ theo từng parameter group.

## 21. Các lỗi thường gặp

1. **Dùng peak LR quá lớn ngay từ đầu:** có thể làm loss/gradient mất ổn định.
2. **Warmup quá dài:** tiêu tốn phần lớn ngân sách ở LR thấp.
3. **Warmup quá ngắn:** cập nhật đầu quá mạnh với model sâu hoặc batch lớn.
4. **Gọi scheduler theo microbatch:** schedule chạy nhanh hơn số optimizer updates thực.
5. **Không ghi total steps:** cosine/linear decay không thể tái lập.
6. **Nhầm Adam weight decay với AdamW:** cách regularization không tương đương.
7. **Decay LayerNorm/bias theo cùng recipe mà không kiểm tra:** có thể làm thay đổi hành vi normalization.
8. **Khởi tạo lại pretrained backbone:** làm mất trọng số đã học.
9. **Không xử lý tied weights:** cùng một tham số có thể bị init hoặc decay không nhất quán.
10. **Clip trước khi unscale FP16 gradient:** ngưỡng clipping không còn đúng scale.
11. **Clip từng microbatch thay vì gradient tích lũy:** tạo cập nhật khác dự kiến.
12. **Tính loss trên PAD:** mô hình bị tối ưu cho vị trí giả.
13. **Causal mask sai:** decoder có thể nhìn đáp án tương lai.
14. **Không chuẩn hóa theo token hợp lệ:** loss/batch thay đổi theo tỷ lệ padding.
15. **Dùng FP16 khi không kiểm tra overflow:** NaN/Inf có thể xuất hiện.
16. **Chỉ nhìn training loss:** không biết schedule có cải thiện tổng quát hóa.
17. **Resume thiếu scheduler/optimizer state:** quá trình tiếp tục không giống run ban đầu.
18. **So sánh schedule với ngân sách tuning khác nhau:** kết luận bị thiên lệch.
19. **Chọn schedule bằng test:** làm rò rỉ test vào quá trình phát triển.
20. **Cho rằng một warmup ratio đúng cho mọi model:** bỏ qua độ sâu, batch, optimizer và dữ liệu.

## 22. Bài tập thực hành

### Bài 1 — Tính Noam learning rate

Một Transformer có \(d_{\mathrm{model}}=512\), warmup \(W=4.000\), factor \(f=1\).

1. Viết công thức learning rate.
2. Tại sao learning rate tăng tuyến tính trước bước 4.000?
3. Sau warmup, learning rate thay đổi theo hàm nào?
4. Nếu tăng \(d_{\mathrm{model}}\) gấp 4 lần và giữ W, peak LR thay đổi ra sao?

### Bài 2 — So sánh warmup-cosine

Peak LR \(=2\times10^{-4}\), warmup 1.000 steps, total 11.000 steps, min LR ratio 0.

1. LR ở bước 500 là bao nhiêu?
2. LR ở bước 1.000 là bao nhiêu?
3. LR ở giữa giai đoạn decay (bước 6.000) là bao nhiêu?
4. Vì sao cần biết total steps?

### Bài 3 — Adam và AdamW

Giải thích sự khác nhau giữa đưa L2 penalty vào loss của Adam và dùng decoupled weight decay trong AdamW. Vì sao hai cách không tương đương hoàn toàn với optimizer thích nghi?

### Bài 4 — Parameter groups

Một Transformer có Linear weights, bias, LayerNorm scale/bias và token embedding. Đề xuất nhóm tham số decay/no-decay. Nêu vì sao cần kiểm tra recipe cụ thể của kiến trúc.

### Bài 5 — Gradient accumulation

Batch hiệu dụng cần 64.000 token mỗi optimizer update. Một GPU xử lý được 8.000 token mỗi microbatch và dùng 4 GPU.

1. Cần bao nhiêu microbatch accumulation trên mỗi GPU?
2. Khi nào gọi optimizer.step()?
3. Khi nào gọi scheduler.step()?
4. Vì sao cần chuẩn hóa loss theo tổng token hợp lệ?

### Bài 6 — Chẩn đoán training

Sau 300 updates, loss tăng mạnh và gradient norm liên tục vượt 100. Hãy nêu ít nhất bốn yếu tố cần kiểm tra trước khi chỉ tăng warmup steps.

### Bài 7 — Pre-LN và Post-LN

Viết công thức hai cấu trúc. Vì sao Pre-LN thường dễ tối ưu hơn trong mạng sâu? Có nên thay Post-LN thành Pre-LN trong checkpoint pretrained không?

### Bài 8 — Thiết kế thí nghiệm schedule

Thiết kế một thí nghiệm so sánh Noam với warmup-cosine cho cùng Transformer. Nêu biến kiểm soát, biến thay đổi, metric, ngân sách và quy tắc chọn checkpoint.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**

\[
\eta_t=512^{-1/2}
\min(t^{-1/2},t\cdot4000^{-3/2}).
\]

Trước W, nhánh \(tW^{-3/2}\) nhỏ hơn nên LR tăng tuyến tính theo t. Sau W, nhánh \(t^{-1/2}\) chi phối nên LR giảm theo inverse square root. Nếu d_model tăng 4 lần, hệ số \(d_{\mathrm{model}}^{-1/2}\) giảm còn một nửa, vì vậy peak LR giảm một nửa khi các yếu tố khác giữ nguyên.

**Bài 2.** Warmup tuyến tính:
\[
LR(500)=2\cdot10^{-4}\cdot500/1000=1\cdot10^{-4}.
\]
Ở bước 1.000, LR đạt \(2\cdot10^{-4}\). Giai đoạn decay dài 10.000 steps; bước 6.000 nằm giữa giai đoạn nên cosine có góc \(\pi/2\), LR bằng một nửa peak \(=1\cdot10^{-4}\). Total steps xác định chiều dài và tốc độ decay; nếu thay đổi tổng ngân sách, lịch cũng thay đổi.

**Bài 3.** L2 penalty cộng \(\lambda\theta\) vào gradient trước khi Adam điều chỉnh theo moment và scale từng tham số. AdamW thực hiện weight decay tách khỏi adaptive gradient update. Vì phép biến đổi gradient của Adam phụ thuộc moment/scale, decay trong gradient không tương đương với giảm trực tiếp tham số theo cùng một hệ số.

**Bài 4.** Thường decay Linear weights và có thể embedding theo recipe; no-decay bias và LayerNorm/RMSNorm scale/bias. Tied embedding/output weights và tham số đặc biệt cần xử lý một lần. Một số recipe có quy tắc riêng, nên cần theo paper/checkpoint thay vì áp một heuristic cho mọi model.

**Bài 5.** Bốn GPU cùng xử lý 8.000 token/microbatch cho tổng 32.000 token mỗi vòng microbatch; cần accumulation 2 lần để đạt 64.000 token/update. Gọi optimizer.step() sau microbatch thứ hai và scheduler.step() sau optimizer update thành công. Chuẩn hóa theo tổng token hợp lệ để batch có nhiều PAD không bị gán trọng số sai so với batch có nhiều token thật.

**Bài 6.** Kiểm tra: learning rate/optimizer betas; initialization và residual scaling; target shift và causal/padding mask; dữ liệu/nhãn có giá trị bất thường; loss có bị tính trên PAD; mixed precision overflow; gradient accumulation và loss normalization; model train/eval/normalization state. Sau khi loại trừ lỗi pipeline mới thử giảm peak LR, tăng warmup hoặc clip gradient.

**Bài 7.** Post-LN: \(x_{l+1}=LN(x_l+F(x_l))\). Pre-LN: \(x_{l+1}=x_l+F(LN(x_l))\). Pre-LN có đường residual identity trực tiếp, thường giúp gradient truyền ổn định qua mạng sâu. Không thay đổi kiểu LN của pretrained checkpoint vì làm thay đổi kiến trúc và phân phối biểu diễn.

**Bài 8.** Giữ model, tokenizer, data/split, initialization, token batch, precision, số seed và compute tương đương. Chỉ thay schedule (Noam so với warmup-cosine); chọn peak/warmup theo validation với ngân sách tuning cân bằng. Báo validation metric, train loss, tokens/sec, gradient norm và thời gian/compute; chọn checkpoint bằng cùng một metric validation và test sau khi khóa protocol.

</details>

## 23. Checklist huấn luyện Transformer

**Trước training**

- [ ] Đúng kiến trúc Pre-LN/Post-LN và initialization theo recipe.
- [ ] Không khởi tạo lại pretrained weights.
- [ ] Adam/AdamW, betas, epsilon và weight decay được ghi.
- [ ] Parameter groups decay/no-decay được kiểm tra.
- [ ] Peak LR, warmup, decay và tổng optimizer updates được xác định.
- [ ] Batch size theo token và gradient accumulation được tính.

**Trong training**

- [ ] Scheduler tiến theo optimizer updates thành công.
- [ ] Loss bỏ PAD/ignore positions.
- [ ] Padding mask và causal mask được kiểm tra riêng.
- [ ] Gradient clipping được áp dụng đúng thời điểm.
- [ ] BF16/FP16 và GradScaler được cấu hình đúng.
- [ ] Theo dõi loss, validation, LR, gradient norm và tokens/sec.
- [ ] Checkpoint lưu optimizer/scheduler state để resume.

**Khi đánh giá**

- [ ] Chọn checkpoint theo validation metric đã định.
- [ ] So sánh schedule với cùng ngân sách tokens/updates.
- [ ] Báo số seed, compute, thời gian và metric.
- [ ] Kiểm tra chất lượng theo độ dài chuỗi/nhóm dữ liệu khi cần.
- [ ] Giữ test độc lập cho đánh giá cuối.
- [ ] Lưu config, code revision và preprocessing để tái lập.

Huấn luyện Transformer hiệu quả là sự phối hợp giữa initialization, normalization, optimizer, warmup, decay, batch theo token và kiểm soát gradient. Noam, warmup-cosine và linear decay là những lựa chọn khác nhau, không phải công thức thay thế lẫn nhau trong mọi hoàn cảnh. Khi từng thành phần được xác định rõ, kiểm tra bằng validation và ghi lại cùng ngân sách thực nghiệm, nhóm có thể so sánh kiến trúc và phương pháp tối ưu đáng tin cậy hơn trong **AI_DEEP_LEARNING**.

