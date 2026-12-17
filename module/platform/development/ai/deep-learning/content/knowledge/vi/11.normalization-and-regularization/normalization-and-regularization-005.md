# Weight decay, early stopping và kiểm soát độ phức tạp mô hình

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Chuẩn hóa và điều chuẩn  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Một mạng nơ-ron có thể đạt loss rất thấp trên dữ liệu huấn luyện nhưng dự đoán kém trên những mẫu chưa từng gặp. Điều này đặc biệt dễ xảy ra khi mạng nhiều tham số, dữ liệu ít, nhãn nhiễu hoặc quá trình huấn luyện tiếp tục tối ưu các chi tiết riêng của tập train. **Weight decay** và **early stopping** là hai công cụ điều chuẩn (*regularization*) phổ biến để kiểm soát hiện tượng đó: công cụ thứ nhất tác động lên cách tham số thay đổi trong mỗi bước tối ưu, còn công cụ thứ hai quyết định **dừng tại thời điểm nào** trên quỹ đạo huấn luyện.

Tuy nhiên, “thêm weight decay” hay “bật early stopping” không tự động làm mô hình tốt hơn. Chúng có thể giảm overfitting, nhưng cũng có thể gây **underfitting** nếu áp dụng quá mạnh. Để kết luận có căn cứ, cần theo dõi cả train/validation loss, lựa chọn tham số điều chuẩn trên validation, giữ test độc lập và so sánh bằng cùng dữ liệu, kiến trúc, seed và ngân sách thực nghiệm.

Sau bài này, người học có thể:

1. Phân biệt **lỗi huấn luyện**, **lỗi tổng quát hóa**, **năng lực biểu diễn** và **độ phức tạp hiệu dụng** của mạng.
2. Suy ra quan hệ giữa điều chuẩn \(L_2\), weight decay kiểu SGD và **decoupled weight decay** trong AdamW.
3. Thiết kế early stopping với `patience`, `min_delta`, khôi phục checkpoint tốt nhất, không làm rò rỉ thông tin từ test.
4. So sánh weight decay và early stopping qua thí nghiệm có đối chứng, bao gồm số bước huấn luyện thực và dao động theo seed.
5. Chọn giải pháp kiểm soát độ phức tạp phù hợp với mạng xử lý ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## 1. Bắt đầu từ overfitting và khả năng tổng quát hóa

### 1.1. Ba tập dữ liệu có vai trò khác nhau

Giả sử mạng \(f_\theta(\mathbf x)\) dự đoán nhãn hoặc giá trị mục tiêu \(y\). Quá trình huấn luyện tối thiểu hóa loss trên tập train:

\[
\mathcal L_{\mathrm{train}}(\theta)
=\frac{1}{N_{\mathrm{train}}}
\sum_{i\in\mathrm{train}}\ell(f_\theta(\mathbf x_i),y_i).
\]

Nhưng điều ta thực sự quan tâm là lỗi dự đoán trên các mẫu mới, được xấp xỉ bằng tập validation/test độc lập theo đúng phân phối triển khai quan tâm.

| Tập | Vai trò đúng | Việc cần tránh |
|---|---|---|
| **Train** | Cập nhật trọng số và trạng thái optimizer | Đánh giá khả năng tổng quát hóa chỉ bằng loss train |
| **Validation** | Chọn weight decay, patience, kiến trúc, learning rate, checkpoint và ngưỡng quyết định | Cập nhật trọng số bằng nhãn validation trong quá trình chọn mô hình thông thường |
| **Test** | Đánh giá cuối sau khi quy trình lựa chọn đã khóa | Liên tục nhìn test để chọn hyperparameter, thời điểm dừng hoặc mô hình |

**Overfitting** thường được nhận diện khi train loss tiếp tục giảm, nhưng validation loss không cải thiện hoặc tăng trên một khoảng có ý nghĩa. Tuy nhiên, validation loss dao động trong vài epoch không tự đủ để kết luận overfitting: có thể là nhiễu do tập validation nhỏ, phân phối batch hoặc cách đánh giá stochastic.

Ngược lại, nếu train loss và validation loss đều cao và cải thiện rất ít, hãy xem xét **underfitting**, tối ưu chưa đủ, lỗi dữ liệu hoặc mô hình không phù hợp trước khi tăng mức điều chuẩn.

### 1.2. Khoảng cách train–validation không phải chỉ số duy nhất

Một cách mô tả là:

\[
\mathrm{gap}=\mathcal L_{\mathrm{val}}-\mathcal L_{\mathrm{train}}.
\]

Gap lớn có thể gợi ý overfitting, nhưng cần so sánh hai loss được tính **tương đương**. Ví dụ, nếu train loss bao gồm augmentation, dropout và phần phạt trọng số còn validation loss không bao gồm, lấy hiệu trực tiếp có thể gây hiểu nhầm. Khi vẽ generalization gap, nên đánh giá **cùng task loss** trên train và validation trong `model.eval()`, không đưa penalty vào riêng một vế; đồng thời nêu rõ cách tính.

Một mạng có gap nhỏ nhưng cả hai loss đều cao vẫn có thể underfit. Một mạng có gap dương nhưng validation metric đáp ứng SLA có thể vẫn phù hợp triển khai. **Mục tiêu là lỗi trên dữ liệu mới và chi phí vận hành**, không phải làm gap bằng 0 bằng mọi giá.

### 1.3. Vì sao mạng nhiều tham số dễ ghi nhớ nhiễu?

Khi khả năng biểu diễn lớn so với lượng thông tin hữu ích trong dữ liệu, mạng có thể khớp cả quy luật thật lẫn nhiễu, ví dụ nhãn bị sai, đặc trưng vô tình tương quan với nhãn hoặc điều kiện đo chỉ xuất hiện trong train. Điều chuẩn nhằm đặt thêm ràng buộc hoặc ưu tiên lên lời giải được chọn.

Không nên đồng nhất **nhiều tham số = chắc chắn overfit**. Khả năng tổng quát hóa còn phụ thuộc kiến trúc, dữ liệu, augmentation, optimizer, quỹ đạo học, normalization và cấu trúc bài toán. Số tham số là một thước đo quy mô hữu ích nhưng không mô tả hết độ phức tạp hiệu dụng của mạng.

## 2. Weight decay: làm gì với trọng số?

### 2.1. Điều chuẩn \(L_2\) trong hàm mục tiêu

Với loss dữ liệu \(\mathcal L_{\mathrm{data}}(\theta)\), một cách điều chuẩn là thêm penalty:

\[
\boxed{
\mathcal J(\theta)
=\mathcal L_{\mathrm{data}}(\theta)
+\frac{\lambda}{2}\lVert\mathbf w\rVert_2^2,
\qquad \lambda\ge0.
}
\]

Ở đây \(\mathbf w\) là tập trọng số **được chọn để điều chuẩn**, không nhất thiết bao gồm mọi tham số \(\theta\). Hệ số \(1/2\) là quy ước giúp đạo hàm đơn giản:

\[
\nabla_{\mathbf w}\mathcal J
=\nabla_{\mathbf w}\mathcal L_{\mathrm{data}}
+\lambda\mathbf w.
\]

Penalty làm việc sử dụng trọng số lớn có “giá” trong hàm mục tiêu. Điều này có thể ưu tiên lời giải có norm nhỏ hơn, nhưng **không bảo đảm** luôn có ranh giới quyết định đơn giản hơn theo mọi nghĩa hay xác suất đã được hiệu chuẩn.

**Lưu ý về thuật ngữ:** Trong thực hành, “\(L_2\) regularization” và “weight decay” thường được dùng gần nhau, nhưng **không hoàn toàn đồng nhất với mọi optimizer**. Cần xem chính xác phép cập nhật tham số.

### 2.2. Với SGD cơ bản, \(L_2\) và weight decay có thể tương đương

Đặt \(\mathbf g_t=\nabla_{\mathbf w}\mathcal L_{\mathrm{data}}(\mathbf w_t)\). SGD **không momentum**, learning rate \(\eta_t\), với penalty \(L_2\) như trên:

\[
\begin{aligned}
\mathbf w_{t+1}
&=\mathbf w_t-\eta_t(\mathbf g_t+\lambda\mathbf w_t)\\
&=\boxed{(1-\eta_t\lambda)\mathbf w_t-\eta_t\mathbf g_t.}
\end{aligned}
\]

Ta thấy có hai phần:

1. **Co trọng số:** nhân \(\mathbf w_t\) với \(1-\eta_t\lambda\).
2. **Bước học theo dữ liệu:** trừ \(\eta_t\mathbf g_t\).

Trong điều kiện này, phép co trực tiếp `weight decay` và cách cộng gradient \(L_2\) tương đương nếu dùng cùng \(\lambda\), lịch learning rate và tập tham số chịu phạt.

**Ví dụ một chiều:** \(w_t=2\), \(g_t=0{,}5\), \(\eta=0{,}1\), \(\lambda=0{,}2\):

\[
w_{t+1}
=(1-0{,}1\cdot0{,}2)\cdot2-0{,}1\cdot0{,}5
=1{,}96-0{,}05
=\boxed{1{,}91}.
\]

Nếu không weight decay (\(\lambda=0\)), bước SGD cho \(w_{t+1}=1{,}95\). Chênh lệch do thành phần co trọng số trong ví dụ là \(0{,}04\).

### 2.3. Adam: vì sao cần phân biệt \(L_2\) và AdamW?

Adam duy trì các ước lượng moment của gradient và chuẩn hóa cập nhật theo từng tọa độ. Nếu cộng \(\lambda\mathbf w_t\) vào gradient **trước khi** cập nhật moment:

\[
\mathbf g_t^{\mathrm{coupled}}
=\mathbf g_t+\lambda\mathbf w_t,
\]

thành phần điều chuẩn cũng đi qua các phép trung bình trượt và chuẩn hóa thích nghi. Vì vậy kết quả **không nói chung tương đương** với việc co trực tiếp trọng số ngoài cập nhật Adam.

**AdamW** dùng *decoupled weight decay*. Ở dạng khái niệm:

\[
\boxed{
\mathbf w_{t+1}
=(1-\eta_t\lambda)\mathbf w_t
-\eta_t\,\operatorname{AdamUpdate}(\mathbf g_t).
}
\]

Trong đó \(\operatorname{AdamUpdate}\) biểu thị bước cập nhật thích nghi tính từ **gradient của loss dữ liệu**, không chứa thêm \(\lambda\mathbf w_t\) ở moment chỉ vì weight decay. Công thức trên mô tả cơ chế tổng quát; những lựa chọn implementation như epsilon, AMSGrad và thứ tự thao tác cần xem tài liệu/framework đang dùng.

| Lựa chọn | Penalty đi vào gradient cập nhật moment? | Co trọng số tách rời? |
|---|---|---|
| SGD cơ bản + \(L_2\) | Có | Công thức có thể viết lại thành phép co tương đương |
| Adam với \(L_2\) cộng vào gradient | Có | Không mặc nhiên tương đương decoupled decay |
| AdamW | Không, phần decay tách khỏi moment | Có |

**Kết luận:** Khi thiết kế thí nghiệm, phải ghi rõ **optimizer và biến thể weight decay**, không báo mỗi \(\lambda=0{,}01\) mà thiếu tên optimizer.

### 2.4. Decay phụ thuộc learning rate và số bước

Nếu tạm bỏ qua bước gradient dữ liệu, sau \(T\) bước với \(\eta\) và \(\lambda\) cố định:

\[
\mathbf w_T=(1-\eta\lambda)^T\mathbf w_0.
\]

Với \(\eta\lambda\) nhỏ:

\[
(1-\eta\lambda)^T\approx e^{-\eta\lambda T}.
\]

Vì thế, **cùng \(\lambda\)** nhưng khác learning rate hoặc số bước sẽ tạo mức co tích lũy khác nhau. Khi có scheduler:

\[
\mathbf w_T\text{ (chỉ xét decay)}
=\left[\prod_{t=0}^{T-1}(1-\eta_t\lambda)\right]\mathbf w_0.
\]

Trong mạng thực, gradient dữ liệu được cộng vào liên tục nên không thể lấy công thức “chỉ decay” làm nghiệm chính xác của trọng số cuối. Nó chỉ giải thích vì sao **ngân sách huấn luyện và lịch learning rate là yếu tố phải kiểm soát** khi so sánh strength của weight decay.

## 3. Chọn tham số nào để weight decay?

### 3.1. Không nhất thiết phạt mọi tham số

Một chính sách phổ biến trong nhiều mô hình là:

- Áp weight decay lên **weight matrix** của Linear/Conv và một số ma trận chiếu.
- Không decay **bias**, các tham số scale/shift của normalization (nếu có), và những tham số đặc biệt mà kiến trúc xác định không nên phạt.

Đây là **quy ước thực hành**, không phải định lý bắt buộc. Một số kiến trúc hoặc tài liệu dùng nhóm tham số khác, ví dụ embedding hoặc các tham số được học với ý nghĩa riêng. Quan trọng là **ghi lại chính sách đã chọn** và không vô tình thay đổi nó giữa các run.

### 3.2. Ví dụ AdamW với parameter groups

~~~python
import torch
from torch import nn

model = nn.Sequential(
    nn.Linear(16, 64),
    nn.LayerNorm(64),
    nn.ReLU(),
    nn.Linear(64, 1),
)

decay_params, no_decay_params = [], []
for name, parameter in model.named_parameters():
    if not parameter.requires_grad:
        continue
    # Quy tắc minh họa: ma trận trọng số (>=2 chiều) nhận decay;
    # bias và tham số scale/shift 1 chiều không nhận decay.
    if parameter.ndim >= 2:
        decay_params.append(parameter)
    else:
        no_decay_params.append(parameter)

optimizer = torch.optim.AdamW(
    [
        {"params": decay_params, "weight_decay": 0.01},
        {"params": no_decay_params, "weight_decay": 0.0},
    ],
    lr=1e-3,
)
~~~

Quy tắc dựa trên số chiều hoạt động tốt cho minh họa Linear/LayerNorm, nhưng **không đủ cho mọi mô hình**. Ví dụ, một số tham số ma trận có thể cần loại khỏi decay theo thiết kế, hoặc một tensor một chiều có thể không đơn giản là bias/normalization. Trong hệ thống lớn, nên xây nhóm theo **loại module và tên/ý nghĩa tham số**, kiểm tra rằng mỗi tham số có trainable xuất hiện đúng một lần và lưu danh sách nhóm vào cấu hình thí nghiệm.

### 3.3. Weight decay không phải “chuẩn hóa dữ liệu”

Tên chương học gồm **chuẩn hóa và điều chuẩn**, nhưng cần phân biệt:

| Kỹ thuật | Tác động chính | Ví dụ |
|---|---|---|
| **Standardization dữ liệu** | Biến đổi thang/độ lệch của đặc trưng đầu vào | \(x'=(x-\mu)/\sigma\) |
| **BatchNorm/LayerNorm** | Chuẩn hóa activation theo các trục quy định, thường có tham số affine | `nn.BatchNorm2d`, `nn.LayerNorm` |
| **Weight decay** | Điều chỉnh cập nhật tham số, thường khuyến khích norm trọng số nhỏ hơn | `AdamW(weight_decay=...)` |
| **Early stopping** | Chọn thời điểm kết thúc huấn luyện dựa trên validation | `patience`, khôi phục best checkpoint |

Các kỹ thuật này giải quyết vấn đề khác nhau và có thể tương tác. Đặc biệt với normalization, việc scale một ma trận trọng số có thể không làm thay đổi output theo cách trực tiếp như ở mạng không normalization; vì vậy hiệu quả của decay phụ thuộc kiến trúc.

## 4. Early stopping: chọn điểm dừng trên quỹ đạo học

### 4.1. Vì sao validation loss có thể tốt nhất trước epoch cuối?

Hãy tưởng tượng mạng đang học:

~~~mermaid
flowchart LR
    INIT["Khởi tạo"] --> EARLY["Học quy luật chính"]
    EARLY --> BEST["Checkpoint validation tốt nhất"]
    BEST --> LATE["Tiếp tục khớp train, có thể khớp nhiễu"]
    LATE --> FINAL["Epoch cuối theo ngân sách tối đa"]
~~~

Train loss có thể tiếp tục giảm vì optimizer tối ưu đúng hàm mục tiêu trên train, nhưng sau một thời điểm, những cập nhật thêm có thể làm validation loss tăng. **Early stopping** chọn checkpoint theo một quy tắc quan sát validation thay vì mặc định sử dụng tham số ở epoch cuối.

Đây là một dạng **implicit regularization**: nó hạn chế thời gian mô hình tiếp tục thích nghi với train, không nhất thiết thêm penalty trực tiếp lên tham số như weight decay.

### 4.2. `patience`, `min_delta` và lịch đánh giá

Một quy tắc thường gặp cho loss cần **giảm**:

- **Monitor:** `validation_loss` được đánh giá ở cuối mỗi epoch hoặc theo một lịch định trước.
- **Best:** giá trị validation tốt nhất **theo quy tắc cải thiện đã định**.
- **`min_delta`:** mức giảm tối thiểu được tính là một lần cải thiện đáng kể.
- **`patience`:** số lần đánh giá liên tiếp không đạt cải thiện trước khi dừng.
- **`max_epochs`:** giới hạn trên, ngay cả khi validation còn cải thiện.
- **`restore_best`:** sau khi dừng, khôi phục trọng số từ checkpoint được chọn.

Ví dụ, dùng điều kiện:

\[
\mathcal L_{\mathrm{val,new}}
<\mathcal L_{\mathrm{val,best}}-\delta,
\]

với \(\delta=\texttt{min\_delta}\). Khi điều kiện này đúng, cập nhật best checkpoint và đặt lại bộ đếm không cải thiện. Nếu không, tăng bộ đếm; khi đạt `patience` thì dừng.

**Điểm dễ nhầm:** ý nghĩa `min_delta`, quy tắc bằng nhau, epoch đánh giá đầu tiên và việc có khôi phục best hay không **có thể khác nhau giữa thư viện**. Khi viết code riêng, hãy nêu rõ quy tắc đang dùng; ở đây, cải thiện phải **lớn hơn** \(\delta\) theo chiều giảm loss.

### 4.3. Ví dụ tính tay với patience

Giả sử `min_delta=0.001`, `patience=3`, theo dõi validation MSE:

| Epoch | Validation MSE | Cải thiện so với best? | Bộ đếm không cải thiện |
|---:|---:|---|---:|
| 1 | 0,520 | Lần đầu: lưu best | 0 |
| 2 | 0,440 | Có | 0 |
| 3 | 0,400 | Có | 0 |
| 4 | 0,405 | Không | 1 |
| 5 | 0,403 | Không | 2 |
| 6 | 0,408 | Không | 3 → dừng |

**Kết luận:** dừng ở cuối epoch 6, nhưng **trọng số dùng để dự đoán** nên được khôi phục từ **epoch 3** nếu cấu hình chọn best checkpoint. Việc chỉ gọi `break` mà không khôi phục trọng số khiến model còn ở epoch 6, có thể không đạt metric tương ứng best validation.

Nếu validation loss rất nhiễu, patience ngắn có thể dừng trước khi mô hình thực sự học xong. Patience dài lại tốn tài nguyên và có nguy cơ tiếp tục khớp nhiễu. Có thể chọn cùng learning rate scheduler, warmup hoặc smoothing có quy tắc rõ ràng, nhưng những yếu tố này cần được kiểm soát khi so sánh.

### 4.4. Không dùng test để dừng

Đánh giá test sau **mỗi epoch** rồi chọn epoch có test loss nhỏ nhất là **test leakage**. Dù chưa dùng gradient từ test, thông tin test đã tham gia quyết định mô hình; kết quả cuối vì thế bị thiên lệch lạc quan.

Đúng quy trình: chọn quy tắc dừng, `patience`, `min_delta` và checkpoint qua validation; **sau khi khóa lựa chọn**, mới dùng test để đánh giá. Nếu điều chỉnh thêm sau khi xem test, cần có bộ test khác chưa bị sử dụng để ước lượng độc lập.

## 5. Weight decay và early stopping: giống và khác

| Tiêu chí | Weight decay | Early stopping |
|---|---|---|
| Biến trực tiếp | Phép cập nhật tham số tại mỗi optimizer step | Số bước/epoch huấn luyện và checkpoint cuối |
| Tham số chính | \(\lambda\), chính sách tham số chịu decay, optimizer/LR | Monitor, `patience`, `min_delta`, lịch đánh giá, `max_epochs` |
| Cần validation? | Để chọn strength/kiểm chứng chất lượng | Trực tiếp cần để quyết định dừng |
| Có thay số tham số mạng? | Không | Không |
| Có thể giảm train fit? | Có, khi penalty đủ mạnh | Có, khi dừng sớm |
| Có thể gây underfitting? | Có khi \(\lambda\) quá lớn | Có khi dừng trước khi học đủ |
| Chi phí | Thao tác mỗi step, thường nhỏ; tuning tốn nhiều run | Đánh giá định kỳ và lưu checkpoint; có thể tiết kiệm bước train |
| Tương tác optimizer | SGD, Adam coupled, AdamW khác nhau | Dừng phụ thuộc learning rate, scheduler và quỹ đạo optimizer |
| Kết quả cuối | Tham số của bước được chọn theo quy trình | Thường khôi phục tham số có validation tốt nhất |

Hai phương pháp **có thể kết hợp**. Ví dụ AdamW với \(\lambda>0\) được huấn luyện tối đa 150 epoch, nhưng dừng nếu validation không cải thiện trong 15 epoch. Khi đó cả shrinkage lẫn độ dài quỹ đạo học đều ảnh hưởng. Không thể quy mọi cải thiện cho một yếu tố nếu không dùng thí nghiệm đối chứng.

## 6. Kiểm soát độ phức tạp: không chỉ là weight decay

### 6.1. Quy mô kiến trúc và năng lực biểu diễn

Các yếu tố có thể điều chỉnh **khả năng biểu diễn** của mạng:

- **Số tầng (depth):** nhiều lớp phi tuyến có thể học biểu diễn phân cấp, nhưng tăng chi phí và ảnh hưởng gradient.
- **Chiều rộng (width):** nhiều neuron/hidden units cho phép biểu diễn phong phú hơn, đồng thời tăng tham số và bộ nhớ.
- **Kích thước embedding và số attention heads/layers:** tác động khả năng mô hình hóa quan hệ trong Transformer.
- **Số kênh/convolution blocks:** ảnh hưởng khả năng trích xuất đặc trưng ở CNN.
- **Số lượt message passing:** tăng phạm vi thông tin ở GNN nhưng cũng làm nổi bật oversmoothing/oversquashing trong một số cấu hình.

Giảm kiến trúc có thể giúp giảm overfitting và độ trễ, nhưng cũng có thể làm underfit. **Không nên chọn mạng nhỏ nhất chỉ vì nó có ít tham số**, cũng như không chọn mạng lớn nhất chỉ vì nó đạt train accuracy cao nhất.

### 6.2. Điều chuẩn tường minh và ngầm định

| Phương pháp | Cơ chế chính | Giới hạn cần nhớ |
|---|---|---|
| Weight decay/\(L_2\) | Khuyến khích norm trọng số nhỏ, hoặc co trực tiếp tham số | Không trực tiếp giảm số lượng tham số; phụ thuộc optimizer |
| \(L_1\) penalty | Khuyến khích một số trọng số về 0 | Không tự bảo đảm giảm thời gian chạy nếu vẫn dùng dense operations |
| Dropout | Ngẫu nhiên vô hiệu một phần activation khi train | Train/eval khác nhau, cần chọn tỷ lệ bằng validation |
| Data augmentation | Tạo biến thể dữ liệu hợp lệ theo tính bất biến nhiệm vụ | Augmentation sai có thể đổi nhãn/ngữ nghĩa |
| Early stopping | Hạn chế độ dài quá trình tối ưu | Phụ thuộc validation, nhiễu và patience |
| Giảm width/depth | Hạ dung lượng biểu diễn và chi phí | Có thể đánh mất năng lực học quy luật |
| Pruning/quantization | Giảm bớt trọng số hoạt động hoặc độ chính xác biểu diễn | Chất lượng và tốc độ thực tế tùy phần cứng/kernel |

BatchNorm/LayerNorm chủ yếu điều chỉnh thống kê activation và điều kiện tối ưu; chúng **có thể ảnh hưởng đến generalization** nhưng không nên gọi đơn giản là “tương đương weight decay”.

### 6.3. “Độ phức tạp hiệu dụng” khác số tham số

Hai mạng cùng số tham số có thể tổng quát hóa khác nhau nếu một mạng dùng augmentation, weight decay hoặc early stopping còn mạng kia thì không. Ngược lại, mạng rất lớn có thể học tốt dữ liệu mới nhờ kiến trúc, optimizer và phân phối dữ liệu phù hợp.

Vì vậy, kiểm soát độ phức tạp nên được xem là **quá trình phối hợp kiến trúc, dữ liệu và huấn luyện**, không phải chỉ nhìn `count_parameters()`. Phải đo performance/latency/bộ nhớ khi triển khai nếu mục tiêu là chi phí vận hành.

## 7. Thiết kế thí nghiệm công bằng: factorial 2 × 2

Để cô lập weight decay và early stopping, ta dùng **cùng một kiến trúc MLP**, dữ liệu và lịch minibatch. Thay hai yếu tố:

1. **Weight decay:** \(\lambda=0\) hoặc \(\lambda=0{,}01\).
2. **Stopping:** chạy đủ `max_epochs` hoặc bật early stopping với cùng `patience/min_delta`.

| Cấu hình | Weight decay AdamW | Early stopping | Mục tiêu |
|---|---:|---|---|
| A | 0 | Không | Baseline không áp hai biện pháp |
| B | 0,01 | Không | Ước lượng tác động riêng của weight decay trong ngân sách cố định |
| C | 0 | Có | Ước lượng tác động riêng của early stopping |
| D | 0,01 | Có | Xem hiệu quả kết hợp và tương tác |

**Không kết luận B−A hay D−C là “tác động thuần” trong mọi tình huống ngoài thí nghiệm**: ảnh hưởng còn phụ thuộc seed, dữ liệu, kiến trúc và siêu tham số. Nhưng ma trận 2 × 2 giúp tách rõ câu hỏi hơn việc so một baseline yếu với một hệ thống đã thay nhiều thứ cùng lúc.

### 7.1. Quy tắc kiểm soát

- **Một kiến trúc:** giữ depth, width, kích hoạt, số tham số, loss; ví dụ MLP ba tầng ẩn, ReLU, đầu ra hồi quy.
- **Một bộ dữ liệu:** dùng cùng train/validation/test split; không lấy thông tin test để lựa chọn.
- **Seed theo cặp:** trong từng seed, các cấu hình có cùng khởi tạo mô hình và cùng thứ tự minibatch.
- **Một optimizer:** dùng AdamW cho cả bốn cấu hình; chỉ khác tham số `weight_decay`.
- **Một learning rate và lịch:** giữ LR không đổi trong thí nghiệm chính để dễ cô lập.
- **Một ngân sách tối đa:** mọi run được phép đến `max_epochs`; early stopping có thể dừng sớm **theo quy tắc chung**.
- **Cùng lịch validation:** đánh giá mỗi epoch bằng task loss, không tính penalty và không để dropout/BatchNorm gây khác biệt ngẫu nhiên trong đo.
- **Nhiều seed:** báo kết quả trung bình và độ biến thiên theo seed, không chọn một lần đẹp nhất.

### 7.2. Hai loại ngân sách phải báo cùng nhau

Early stopping **theo định nghĩa** có thể dùng ít optimizer steps hơn mô hình chạy đủ epoch. Nếu ép mọi run thực hiện chính xác cùng số bước, đó không còn là thí nghiệm đo lợi ích tiết kiệm của stopping.

Do vậy, nên báo đồng thời:

1. **Ngân sách được cấp**: cùng `max_epochs` và điều kiện phần cứng.
2. **Ngân sách thực dùng**: epoch và số optimizer steps đã chạy trước khi dừng.

Nếu muốn so sánh **tác động của weight decay ở cùng ngân sách huấn luyện**, dùng **B và A ở epoch cuối như nhau**. Nếu muốn đánh giá **chính sách training hoàn chỉnh**, so sánh A/B/C/D theo metric validation/test và chi phí thực đã dùng; đây là một câu hỏi bổ sung, không được tráo đổi hai đại lượng.

## 8. Thực hành PyTorch: tạo dữ liệu và mô hình cố định

Ví dụ này dùng dữ liệu tổng hợp để minh họa phương pháp, **không phải kết quả benchmark thực tế**. Mạng dự đoán một hàm phi tuyến của 12 đặc trưng; ta cố tình thêm nhiễu vào **nhãn train** nhằm tạo tình huống mạng có thể khớp nhiễu. Validation/test dùng giá trị mục tiêu sạch, phản ánh mục tiêu học hàm cơ sở trong ví dụ giả định.

### 8.1. Sinh dữ liệu với generator riêng

~~~python
import copy
import statistics
import torch
from torch import nn
import torch.nn.functional as F

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
DATA_SEED = 2026
gen = torch.Generator(device="cpu").manual_seed(DATA_SEED)

# 1.280 mẫu, 12 đặc trưng, dữ liệu phân phối chuẩn đơn vị.
X = torch.randn(1280, 12, generator=gen)
Y_clean = (
    torch.sin(X[:, 0:1] * X[:, 1:2])
    + 0.25 * X[:, 2:3].square()
    - 0.30 * X[:, 3:4]
    + 0.15 * X[:, 4:5]
)

# Phân tách một lần: 256 train, 512 validation, 512 test.
indices = torch.randperm(len(X), generator=gen)
tr, va, te = indices[:256], indices[256:768], indices[768:]
X_train, X_val, X_test = X[tr], X[va], X[te]
Y_train_clean = Y_clean[tr]
Y_val, Y_test = Y_clean[va], Y_clean[te]

# Chỉ train bị nhiễu nhãn; validation và test không bị nhiễu.
Y_train = Y_train_clean + 0.30 * torch.randn(
    Y_train_clean.shape, generator=gen
)

assert X_train.shape == (256, 12)
assert X_val.shape == (512, 12)
assert X_test.shape == (512, 12)
assert Y_train.shape == (256, 1)
~~~

Vì các biến đầu vào được sinh theo phân phối đã biết, ví dụ không thêm standardization. Với dữ liệu thực, phải fit các tham số chuẩn hóa **chỉ trên train**, sau đó áp cùng phép biến đổi lên validation/test; chia theo sản phẩm, người dùng, nguồn dữ liệu hoặc thời gian khi các mẫu có phụ thuộc để tránh rò rỉ.

**Giới hạn của dữ liệu tổng hợp:** ở đây train có nhiễu nhãn còn validation/test sạch là lựa chọn cố ý để quan sát overfitting noise; nếu ứng dụng thật có nhiễu nhãn ở mọi tập, phải mô phỏng đúng phân phối triển khai thay vì áp dụng máy móc cấu hình này.

### 8.2. Một kiến trúc duy nhất cho cả bốn cấu hình

~~~python
class RegressionMLP(nn.Module):
    def __init__(self, input_dim=12, width=128):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(input_dim, width),
            nn.ReLU(),
            nn.Linear(width, width),
            nn.ReLU(),
            nn.Linear(width, width),
            nn.ReLU(),
            nn.Linear(width, 1),
        )

    def forward(self, x):
        return self.network(x)  # [B, 1]

def make_model(seed):
    torch.manual_seed(seed)
    return RegressionMLP().to(DEVICE)

def make_optimizer(model, weight_decay):
    matrices = []
    biases_and_others = []
    for parameter in model.parameters():
        if not parameter.requires_grad:
            continue
        if parameter.ndim >= 2:
            matrices.append(parameter)
        else:
            biases_and_others.append(parameter)

    return torch.optim.AdamW(
        [
            {"params": matrices, "weight_decay": weight_decay},
            {"params": biases_and_others, "weight_decay": 0.0},
        ],
        lr=1e-3,
    )

def count_parameters(model):
    return sum(p.numel() for p in model.parameters())

print("Tổng số tham số:", count_parameters(make_model(17)))
~~~

Mọi phương án dùng cùng class, cùng kích thước tầng và cùng hàm forward. Để tránh trộn lẫn tác động, thí nghiệm **không thêm dropout, BatchNorm, gradient clipping hoặc scheduler**. Bias không nhận decay ở cả bốn phương án, còn các weight matrix nhận mức decay do cấu hình quy định.

### 8.3. Thứ tự minibatch độc lập với khởi tạo

~~~python
MAX_EPOCHS = 120
BATCH_SIZE = 64
PATIENCE = 15
MIN_DELTA = 1e-4

def make_epoch_batches(seed):
    batch_gen = torch.Generator(device="cpu").manual_seed(10_000 + seed)
    all_epochs = []
    for _ in range(MAX_EPOCHS):
        order = torch.randperm(len(X_train), generator=batch_gen)
        all_epochs.append(list(order.split(BATCH_SIZE)))
    return all_epochs

@torch.no_grad()
def evaluate_mse(model, x_cpu, y_cpu):
    model.eval()
    prediction = model(x_cpu.to(DEVICE))
    return F.mse_loss(prediction, y_cpu.to(DEVICE)).item()
~~~

Các cách khởi tạo/optimizer có thể tiêu thụ số ngẫu nhiên khác nhau; tạo lịch batch bằng một generator riêng giúp mọi cấu hình trong cùng seed nhìn thấy **chính xác cùng các chỉ số** khi còn đang huấn luyện. Do không có dropout/augmentation trong mô hình, đây là nguồn ngẫu nhiên chính cần đồng bộ sau khởi tạo.

## 9. Huấn luyện có/không early stopping và khôi phục best checkpoint

### 9.1. Một vòng huấn luyện chung

~~~python
CONFIGS = [
    {"name": "A_no_decay_fixed", "decay": 0.0, "early": False},
    {"name": "B_decay_fixed", "decay": 0.01, "early": False},
    {"name": "C_no_decay_early", "decay": 0.0, "early": True},
    {"name": "D_decay_early", "decay": 0.01, "early": True},
]
SEEDS = [17, 29, 43]

def train_one(config, seed):
    model = make_model(seed)
    optimizer = make_optimizer(model, config["decay"])
    schedule = make_epoch_batches(seed)

    history = []
    best_val = float("inf")
    best_epoch = 0
    best_state = None
    bad_evals = 0
    completed_steps = 0
    failed_epoch = None

    for epoch, batches in enumerate(schedule, start=1):
        model.train()
        for ids in batches:
            optimizer.zero_grad(set_to_none=True)
            prediction = model(X_train[ids].to(DEVICE))
            loss = F.mse_loss(prediction, Y_train[ids].to(DEVICE))

            if not bool(torch.isfinite(loss).item()):
                failed_epoch = epoch
                break

            loss.backward()
            all_gradients_finite = all(
                bool(torch.isfinite(p.grad).all().item())
                for p in model.parameters() if p.grad is not None
            )
            if not all_gradients_finite:
                failed_epoch = epoch
                break

            optimizer.step()
            completed_steps += 1

        if failed_epoch is not None:
            break

        train_mse = evaluate_mse(model, X_train, Y_train)
        val_mse = evaluate_mse(model, X_val, Y_val)
        history.append({
            "epoch": epoch,
            "train_task_mse": train_mse,
            "val_task_mse": val_mse,
        })

        # Cải thiện hợp lệ: giảm hơn MIN_DELTA so với best đã chốt.
        if val_mse < best_val - MIN_DELTA:
            best_val = val_mse
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
            bad_evals = 0
        else:
            bad_evals += 1

        if config["early"] and bad_evals >= PATIENCE:
            break

    # Nếu train lỗi số học, báo lỗi và không dùng run để chọn mô hình.
    valid_run = failed_epoch is None and bool(history)
    if valid_run and config["early"]:
        # Chọn checkpoint best theo quy tắc validation nói trên.
        model.load_state_dict(best_state)

    final_val = (
        evaluate_mse(model, X_val, Y_val)
        if valid_run else float("nan")
    )
    return {
        "config": config["name"],
        "seed": seed,
        "early": config["early"],
        "decay": config["decay"],
        "valid_run": valid_run,
        "failed_epoch": failed_epoch,
        "epochs_ran": len(history),
        "optimizer_steps": completed_steps,
        "best_epoch": best_epoch,
        "best_val_mse": best_val,
        "final_val_mse": final_val,
        "history": history,
        "model": model,  # Chỉ để demo; với mạng lớn nên lưu checkpoint.
    }

runs = [
    train_one(config, seed)
    for seed in SEEDS
    for config in CONFIGS
]

for result in runs:
    print(
        result["seed"],
        result["config"],
        "steps=", result["optimizer_steps"],
        "epochs=", result["epochs_ran"],
        "best_epoch=", result["best_epoch"],
        "final_val_mse=", result["final_val_mse"],
        "failed=", result["failed_epoch"],
    )
~~~

**Giải thích quy tắc:**

- Với A/B, model được **giữ ở epoch cuối** (120 epoch nếu hoàn tất) để so sánh tác động riêng của weight decay dưới ngân sách cố định. `best_epoch` vẫn được ghi để chẩn đoán nhưng không dùng để thay trọng số của A/B.
- Với C/D, quá trình có thể dừng trước 120 epoch; model cuối được **khôi phục về best checkpoint theo validation**. Vì vậy `epochs_ran` có thể lớn hơn `best_epoch`.
- Nếu run có loss/gradient không hữu hạn, `valid_run=False`; không được tự động xếp hạng nó ngang với run hoàn tất.
- `MIN_DELTA=1e-4` và `PATIENCE=15` là thiết lập minh họa cho bài tập, **không phải lựa chọn tối ưu chung**.
- Khôi phục **trọng số mô hình** là đủ cho đánh giá checkpoint. Nếu muốn **tiếp tục huấn luyện từ best epoch**, cần lưu và khôi phục thêm optimizer state, scheduler, AMP scaler, các RNG state và trạng thái liên quan để tiếp tục đúng quỹ đạo.

**Cảnh báo về bộ nhớ:** Ví dụ giữ mọi model trong `runs` chỉ để dễ đối chiếu. Khi mô hình lớn, nên lưu metric/chỉ số và checkpoint cần thiết ra bộ lưu trữ thí nghiệm, không giữ hàng chục bản mạng GPU cùng lúc. Mỗi run nên có optimizer mới và trạng thái độc lập.

### 9.2. Đối chiếu tính tương đương của khởi tạo

~~~python
a = make_model(17)
b = make_model(17)

for (name_a, p_a), (name_b, p_b) in zip(
    a.named_parameters(), b.named_parameters()
):
    assert name_a == name_b
    assert torch.equal(p_a.detach(), p_b.detach())

assert count_parameters(a) == count_parameters(b)
~~~

Đây là phép đối chiếu model được tạo **trước bước cập nhật**. Sau huấn luyện, các cấu hình đương nhiên có tham số khác nhau vì weight decay và thời điểm dừng khác nhau. Tập seed theo cặp giúp so sánh chênh lệch giữa các cấu hình trong điều kiện ban đầu tương ứng, nhưng **một seed không đủ để chứng minh hiệu quả bền vững**.

## 10. Tổng hợp nhiều seed và chọn cấu hình bằng validation

### 10.1. Tách kết quả theo cấu hình

~~~python
def valid_results_for(name):
    rows = [r for r in runs if r["config"] == name]
    if len(rows) != len(SEEDS) or not all(r["valid_run"] for r in rows):
        return None
    return rows

summary = []
for config in CONFIGS:
    name = config["name"]
    rows = valid_results_for(name)
    if rows is None:
        print(name, "có run không hợp lệ; cần điều tra riêng")
        continue

    values = [r["final_val_mse"] for r in rows]
    epochs = [r["epochs_ran"] for r in rows]
    steps = [r["optimizer_steps"] for r in rows]
    summary.append({
        "config": name,
        "mean_val_mse": statistics.mean(values),
        "std_val_mse": statistics.stdev(values),
        "mean_epochs_ran": statistics.mean(epochs),
        "mean_optimizer_steps": statistics.mean(steps),
    })

for row in summary:
    print(row)
~~~

Với **ba seed**, độ lệch chuẩn chỉ mang tính mô tả; một kết quả khác biệt nhỏ không đủ để tuyên bố vượt trội thống kê hay khái quát sang dataset khác. Nên tăng số seed nếu quyết định dựa vào khác biệt nhỏ, báo chênh lệch theo cặp và thời gian/chi phí mỗi run.

### 10.2. Chỉ dùng test sau khi đã chọn

~~~python
if summary:
    # Quy tắc chọn minh họa: mean validation MSE thấp nhất.
    selected = min(summary, key=lambda row: row["mean_val_mse"])
    selected_name = selected["config"]
    chosen_runs = valid_results_for(selected_name)

    # Chỉ lúc này mới đánh giá test đối với cấu hình đã chọn.
    test_mse_values = [
        evaluate_mse(r["model"], X_test, Y_test)
        for r in chosen_runs
    ]
    print("selected configuration:", selected_name)
    print("test MSE per seed:", test_mse_values)
    print("mean test MSE:", statistics.mean(test_mse_values))
~~~

Trong dự án thực, việc chọn hyperparameter và báo test có thể dùng một protocol tái huấn luyện được định nghĩa trước (ví dụ dùng train+validation sau khi khóa hyperparameter và dành một tập hiệu chỉnh riêng cho early stopping). **Không tự động trộn train+validation** ở ví dụ vì early stopping đang cần validation để quyết định checkpoint; nếu đổi quy trình phải xác định lại tập monitor hoặc dùng nested validation.

### 10.3. Đọc “độ mạnh” của kết luận

Nếu B có validation MSE tốt hơn A nhưng D không tốt hơn C, có thể weight decay giúp trong chế độ huấn luyện đủ ngân sách, nhưng lợi ích **giảm hoặc đổi khi dùng early stopping**. Nếu C tốt hơn A và chạy ít bước hơn, early stopping có thể cải thiện tính thực dụng; vẫn cần xem độ biến thiên theo seed và chi phí đánh giá/lưu checkpoint.

Kết quả cần nêu **giới hạn thí nghiệm**: dữ liệu tổng hợp, số seed ít, một kiến trúc MLP và bộ ngưỡng điều chuẩn chưa tuning rộng. Không suy ra CNN/Transformer/GNN sẽ có cùng thứ hạng.

## 11. Đường cong học và dấu hiệu underfitting

Một bảng đo để nhận diện xu hướng:

| Epoch | Train task loss | Validation task loss | Diễn giải minh họa |
|---:|---:|---:|---|
| 1 | 0,80 | 0,86 | Mô hình mới học |
| 20 | 0,38 | 0,47 | Cả hai giảm |
| 40 | 0,21 | 0,35 | Validation tiếp tục tốt |
| 60 | 0,12 | 0,34 | Validation cải thiện chậm |
| 80 | 0,07 | 0,39 | Gap tăng, gợi ý overfitting |
| 100 | 0,04 | 0,44 | Train tốt nhưng validation xấu hơn |

**Các con số trong bảng chỉ là tình huống giả định**, không phải output chạy code. Có thể chọn checkpoint gần epoch 60 dựa trên quy tắc validation, nhưng `patience`/`min_delta` cụ thể và đường cong thật sẽ quyết định thời điểm dừng.

Khi tăng weight decay quá mạnh, có thể thấy train loss dừng ở mức cao (ví dụ 0,50) và validation loss cũng không cải thiện. Đây là dấu hiệu xem xét **underfitting**, không phải thành công vì gap nhỏ.

Một phương pháp chỉ tốt hơn theo **train loss** nhưng thua theo validation/test không đáp ứng mục tiêu điều chuẩn. Đồng thời, nếu validation tăng vì dữ liệu validation khác phân phối không mong muốn hoặc dữ liệu bị sai nhãn, cần điều tra thiết kế tập đánh giá trước khi quy lỗi cho overfitting.

### 11.1. Vẽ đường cong từ kết quả thực nghiệm

~~~python
# Tùy chọn khi đã có matplotlib; vẽ các run cùng seed để so sánh.
import matplotlib.pyplot as plt

seed_to_plot = 17
for r in runs:
    if r["seed"] != seed_to_plot or not r["history"]:
        continue
    epochs = [h["epoch"] for h in r["history"]]
    vals = [h["val_task_mse"] for h in r["history"]]
    plt.plot(epochs, vals, label=r["config"])

plt.xlabel("Epoch đã thực hiện")
plt.ylabel("Validation MSE (task loss)")
plt.title(f"Weight decay / early stopping, seed={seed_to_plot}")
plt.legend()
plt.show()
~~~

Khi early stopping kết thúc sớm, đường cong của nó ngắn hơn; đây là **kết quả đúng của policy dừng**, không phải dữ liệu còn thiếu. Để kiểm chứng riêng tác động decay dưới ngân sách cố định, tập trung A và B ở cùng epoch. Nếu cần so sánh C/D về chi phí, ghi cả số bước thực chạy.

## 12. Chọn \(\lambda\), patience và ngân sách tuning

### 12.1. Tuning có kiểm soát

Một lưới thử khởi đầu có thể là:

- **Weight decay:** \(\lambda\in\{0,\ 10^{-4},\ 10^{-3},\ 10^{-2},\ 10^{-1}\}\).
- **Patience:** \(p\in\{5,10,15,25\}\) lần đánh giá.
- **Min delta:** lựa chọn theo thang validation metric, ví dụ \(0,\ 10^{-4},\ 10^{-3}\) với MSE có thang gần 1.

Những số này **chỉ là lưới minh họa**, không có ngưỡng chung tốt nhất. Nếu task loss là cross-entropy, MAE hay một metric có thang khác, `min_delta` cần được định nghĩa lại tương ứng.

Điều quan trọng là **ngân sách tìm kiếm phải rõ ràng**: nếu phương án A được thử hai cấu hình còn B được thử 100 cấu hình, B có lợi thế chọn model. Công bố số trial, khoảng tìm kiếm và cách chọn bằng validation, không chỉ công bố trial thắng.

### 12.2. Patience đếm số lần đánh giá, không nhất thiết số epoch

Nếu validation được tính **mỗi 5 epoch**, `patience=3` tương ứng ba lần đánh giá không cải thiện, thường trải qua 15 epoch sau lần tốt nhất. Nếu đánh giá mỗi epoch, ba lần không cải thiện xảy ra nhanh hơn nhiều. Do đó, kết quả `patience=3` chỉ có ý nghĩa khi biết **evaluation frequency**.

Với validation nhỏ hoặc có độ nhiễu lớn, có thể dùng minimum training epochs, warmup, trung bình trượt hoặc một metric ổn định hơn. Nhưng các quy tắc này phải được định nghĩa **trước khi so sánh**, không điều chỉnh sau khi nhìn test.

### 12.3. Learning rate scheduler tương tác với early stopping

Ví dụ, một scheduler giảm learning rate sau khi validation chững lại có thể giúp loss cải thiện thêm sau nhiều epoch. Nếu early stopping quá sớm, training chưa kịp hưởng lợi từ việc giảm learning rate. Vì vậy:

- Khi dùng `ReduceLROnPlateau`, chọn patience của scheduler và early stopping sao cho quy tắc có ý nghĩa và tránh dừng trước cơ hội điều chỉnh LR.
- Lưu scheduler state cùng optimizer/model nếu cần tiếp tục huấn luyện.
- Báo LR theo epoch khi so sánh, nhất là nếu weight decay được nhân với LR trong bước co trọng số.

Không có công thức universal cho hai patience. Hãy dựa vào validation curves, ngân sách và loại task.

## 13. Những lỗi triển khai hay gặp

### 13.1. “Adam có weight_decay” luôn tương đương AdamW

Không đúng. **Coupled \(L_2\)** qua gradient/moment và **decoupled decay** trong AdamW khác nhau về toán học. Khi dùng thư viện, ghi **lớp optimizer, phiên bản, tập tham số và weight_decay**; không suy từ tên hyperparameter rằng hai run là tương đương.

### 13.2. “Đặt weight_decay=0,1 làm mô hình chỉ còn 10% tham số”

Weight decay thường co **giá trị tham số**, không xóa tham số và không giảm cấu trúc dense. Nếu mục tiêu là giảm memory/latency khi chạy, cần thiết kế mạng nhỏ hơn, pruning/quantization phù hợp hoặc phần cứng hỗ trợ sparse thực sự.

### 13.3. “Early stopping là dừng khi train loss không giảm”

Quy tắc phổ biến dùng **validation metric** vì mục tiêu là chất lượng trên dữ liệu chưa dùng để học. Train loss không giảm có thể là plateau tối ưu, còn train loss giảm mạnh không đảm bảo validation tốt hơn.

### 13.4. “Có early stopping thì không cần restore best”

Nếu chỉ dừng sau `patience` epoch, trọng số hiện tại có thể thuộc checkpoint validation kém hơn. Cần quyết định **khôi phục checkpoint tốt nhất** hay dùng trọng số cuối và báo rõ; hai chiến lược không tương đương.

### 13.5. “Validation loss có penalty còn test loss không có thì so sánh được”

Nếu validation metric để chọn checkpoint được tính bằng \(\mathcal L_{\mathrm{task}}+\lambda\lVert w\rVert^2/2\), phương án có \(\lambda\) khác sẽ bị đánh giá theo **tiêu chí khác**. Khi so sánh phương án, nên theo dõi **cùng task metric** trên validation, không cộng penalty riêng theo cấu hình vào thước đo chung trừ khi mục tiêu đã định nghĩa như vậy.

### 13.6. “Một seed đủ để khẳng định regularization tốt hơn”

Không đủ. Initialization, thứ tự batch và nhiễu dữ liệu có thể làm đường học thay đổi. Cần nhiều seed, chênh lệch theo cặp, khoảng biến thiên, và không dùng test để chọn run tốt nhất.

### 13.7. “Validation càng xem nhiều càng chính xác”

Validation được dùng để chọn hàng trăm cấu hình có nguy cơ **overfit validation**. Khi tuning rất nhiều, cân nhắc nested validation hoặc một bộ đánh giá cuối độc lập nghiêm ngặt, đồng thời công bố quy trình chọn.

### 13.8. “Weight decay càng lớn càng tránh overfitting”

Decay quá lớn có thể kéo trọng số về gần 0, khiến mô hình không học đủ quy luật. Tối ưu cần cân bằng mức fit train với chất lượng validation và độ ổn định.

## 14. Liên hệ với các họ mạng trong AI_DEEP_LEARNING

| Tác vụ/kiến trúc | Điều cần cân nhắc với weight decay | Early stopping/complexity |
|---|---|---|
| **Ảnh / CNN** | Chọn nhóm weight conv/linear, cân nhắc bias/BatchNorm, tương tác augmentation | Dừng theo validation accuracy/loss; giảm width/depth nếu latency quan trọng |
| **Văn bản / Transformer** | AdamW, chính sách decay cho attention/MLP/embedding và normalization theo kiến trúc | Validation theo task và tokenization, scheduler/warmup ảnh hưởng thời điểm dừng |
| **Âm thanh / CNN, Conformer, RNN** | Chú ý tham số recurrent, các tầng normalization, dữ liệu thời lượng biến đổi | Theo dõi WER/F1/MAE và tính độc lập theo người nói/thiết bị |
| **Chuỗi thời gian** | Weight decay không thay thế kiểm soát rò rỉ thời gian hoặc phân phối thay đổi | Dùng split theo thời gian, kiểm định rolling-origin; dừng theo horizon mục tiêu |
| **Đồ thị / GNN** | Tác động lên projection/message passing; normalization và skip có thể thay đổi vai trò norm | Chia node/graph phù hợp, tránh leakage cạnh; chiều sâu còn bị giới hạn bởi oversmoothing/oversquashing |

Một lỗi nghiêm trọng trong dữ liệu chuỗi thời gian là chia train/validation/test ngẫu nhiên trên các cửa sổ chồng lấn đến mức tương lai bị rò vào train. Early stopping lúc đó có thể chọn checkpoint “rất tốt” trên validation nhưng không phản ánh khả năng dự báo triển khai.

Trong ảnh hoặc âm thanh, nhiều mẫu của cùng đối tượng/người nói có thể phụ thuộc; chia theo **đối tượng hoặc phiên thu** đôi khi cần thiết hơn chia ngẫu nhiên. Trong đồ thị, kiểu **transductive** hay **inductive** quyết định thông tin cấu trúc nào được phép biết trong train/validation/test. Chính sách regularization không sửa được một thiết kế đánh giá sai.

## 15. Bài tập vận dụng và lời giải tự đối chiếu

Các dữ kiện dưới đây là giả định độc lập, đủ để tính tay; không đại diện cho kết quả đã chạy.

### Bài tập 1 — Cập nhật SGD có weight decay

Cho tham số vô hướng \(w=4\), gradient task loss \(g=0{,}8\), learning rate \(\eta=0{,}05\), hệ số \(\lambda=0{,}1\). Không dùng momentum. Tính bước SGD với penalty \(L_2=\lambda w^2/2\) và so sánh với bước không decay.

### Bài tập 2 — Co trọng số tích lũy

Giả sử **bỏ qua hoàn toàn gradient task loss**, \(\eta=0{,}01\), \(\lambda=0{,}1\). Sau 100 optimizer steps, trọng số bị nhân với hệ số bao nhiêu? Nêu vì sao hệ số này không phải công thức trọng số cuối khi có gradient dữ liệu.

### Bài tập 3 — Xác định early stopping

Validation loss qua các epoch là:

| Epoch | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Loss | 0,50 | 0,44 | 0,41 | 0,42 | 0,415 | 0,418 | 0,40 |

Với `min_delta=0`, `patience=3`, monitor mỗi epoch và lưu best khi loss **nhỏ hơn** best trước đó: dừng ở epoch nào? Khôi phục checkpoint epoch nào? Epoch 7 có được đánh giá không?

### Bài tập 4 — Cùng budget hay khác budget?

A và B cùng architecture, seed và optimizer. A dùng weight decay 0, huấn luyện 200 epoch; B dùng weight decay 0,01 và dừng ở epoch 80 vì validation chững lại. Có thể khẳng định chênh lệch test là “do weight decay” không? Hãy thiết kế ma trận tối thiểu để tách tác động.

### Bài tập 5 — Underfitting hay overfitting?

Hai mô hình có cùng tập:

- Mô hình P: train MSE = 0,02; validation MSE = 0,28.
- Mô hình Q: train MSE = 0,30; validation MSE = 0,33.

Nếu chỉ dựa vào hai cặp số này, có thể kết luận chắc chắn điều gì, và cần kiểm tra thêm điều gì trước khi lựa chọn?

### Bài tập 6 — Chọn tham số không decay

Trong một Transformer có ma trận projection, bias và trọng số LayerNorm, hãy nêu một chính sách weight decay phổ biến, lý do cần cố định chính sách đó khi so sánh và tình huống không nên suy máy móc từ `parameter.ndim`.

### Bài tập 7 — Phát hiện validation leakage

Nhóm huấn luyện 50 cấu hình và 10 seed, rồi chọn duy nhất run có **test F1 cao nhất** để công bố. Đây là lỗi gì? Cách thiết kế lại quy trình chọn mô hình?

### Lời giải tự đối chiếu

**Bài 1.** Gradient có penalty là \(g+\lambda w=0{,}8+0{,}4=1{,}2\). Cập nhật cho \(w'=4-0{,}05\cdot1{,}2=3{,}94\). Không decay: \(w'=4-0{,}05\cdot0{,}8=3{,}96\). Phép co trong trường hợp SGD cơ bản đúng với công thức \((1-\eta\lambda)w-\eta g\).

**Bài 2.** Mỗi bước co theo \(1-\eta\lambda=1-0{,}001=0{,}999\), sau 100 bước là \(0{,}999^{100}\approx0{,}9048\). Khi có gradient task loss, mỗi bước còn cộng phần thay đổi theo dữ liệu, nên không thể chỉ nhân \(0{,}9048\) với trọng số đầu để có tham số cuối.

**Bài 3.** Best tại epoch 3 với loss 0,41. Epoch 4, 5, 6 liên tiếp không cải thiện; `patience=3` làm dừng **cuối epoch 6** và khôi phục **epoch 3**. Epoch 7 (loss 0,40) **không được chạy/đánh giá** trong policy này, minh họa rằng patience có thể dừng trước một cải thiện xuất hiện muộn.

**Bài 4.** Không thể quy chênh lệch riêng cho decay, vì cả **số epoch/checkpoint** đã đổi. Dùng thí nghiệm 2 × 2: decay 0/0,01 và stopping cố định/early; với hai run cố định giữ đúng 200 epoch, trong hai run early dùng cùng patience/min_delta/max epochs, đồng thời báo epoch thực chạy.

**Bài 5.** P có khoảng cách train–validation lớn, gợi ý overfitting; Q có cả hai MSE cao, gợi ý underfitting **nếu các loss được đo tương đương và dữ liệu đại diện**. Nhưng không thể suy nguyên nhân chỉ từ hai số: cần xem quy mô train, nhãn, noise, cách đo, dữ liệu có leakage không, validation split, metric nghiệp vụ và biến thiên theo seed. Về validation MSE trong hai số minh họa, P thấp hơn Q (0,28 so với 0,33), nên không được chọn Q chỉ vì gap nhỏ.

**Bài 6.** Có thể decay các ma trận attention/MLP, không decay bias và tham số scale/shift LayerNorm, theo chính sách của kiến trúc. Giữ cố định nhóm tham số để thay đổi metric được quy đúng cho strength/policy đang xét. Quy tắc `ndim>=2` chỉ là heuristic; embedding, tham số chia sẻ hoặc tensor có ý nghĩa đặc biệt có thể cần quy tắc riêng.

**Bài 7.** Việc chọn trên test làm **rò rỉ tập kiểm thử vào quá trình lựa chọn mô hình**, khiến điểm test được công bố có thiên lệch lạc quan. Chọn hyperparameter/checkpoint dựa vào train/validation hoặc cross-validation; khóa quy trình, rồi đánh giá test độc lập một lần theo protocol đã định. Nếu tiếp tục điều chỉnh dựa trên test, cần thêm tập kiểm thử chưa từng tham gia lựa chọn.

## 16. Checklist lựa chọn và báo cáo điều chuẩn

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Mục tiêu là gì? | Giảm lỗi trên dữ liệu mới, cải thiện calibration, tốc độ, chi phí hay độ ổn định? |
| Có overfitting thật không? | Train/validation task loss và metric có được tính tương đương theo thời gian? |
| Weight decay dùng kiểu nào? | SGD + \(L_2\), Adam coupled hay AdamW decoupled? |
| \(\lambda\) tác động lên gì? | Chính sách nhóm tham số, bias/norm/embedding có được ghi rõ? |
| LR và số step cố định? | Có ghi optimizer, LR scheduler, batch size, weight decay strength và ngân sách? |
| Early stopping rõ ràng? | Monitor, `patience`, `min_delta`, tần suất đánh giá, `max_epochs`? |
| Có restore checkpoint không? | Model state nào được dùng để suy luận? Nếu tiếp tục train có lưu optimizer/scheduler/RNG state? |
| Validation/test độc lập? | Có tránh leakage theo mẫu, nhóm, người dùng, thiết bị và thời gian? |
| Cùng điều kiện đối chứng? | Kiến trúc, dữ liệu, seed, minibatch, loss và phần cứng có nhất quán? |
| Có báo đủ ngân sách? | `max_epochs` và epochs/optimizer steps thực chạy của từng run? |
| Có kiểm soát độ phức tạp khác? | Width/depth, augmentation, dropout, normalization có được giữ cố định hoặc báo riêng? |
| Kết quả có bền vững? | Có nhiều seed, chênh lệch theo cặp, khoảng biến thiên và test cuối độc lập? |
| Có phù hợp triển khai? | Có theo dõi chất lượng theo nhóm, latency, VRAM và drift sau triển khai? |

**Ghi nhớ:** **Weight decay** điều chỉnh cập nhật tham số; trong SGD cơ bản có liên hệ trực tiếp với penalty \(L_2\), còn AdamW dùng **decoupled weight decay** không tương đương cách cộng \(L_2\) vào moment của Adam. **Early stopping** giới hạn quỹ đạo học bằng tín hiệu validation và thường cần khôi phục checkpoint tốt nhất. Cả hai có thể giảm overfitting nhưng cũng có thể gây underfitting, và không trực tiếp làm mạng có ít tham số hơn. Muốn kết luận giải pháp nào hữu ích, hãy so sánh **cùng kiến trúc, dữ liệu, seed và ngân sách được định nghĩa rõ**, đánh giá theo validation/test đúng vai trò và báo cả chất lượng lẫn chi phí huấn luyện.
