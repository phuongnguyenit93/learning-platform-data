# Chuẩn hóa và cân bằng nhiều hàm mất mát

Trong học đa nhiệm (multi-task learning), một mạng nơ-ron dùng chung một phần biểu diễn để giải quyết nhiều tác vụ cùng lúc. Ví dụ, một mô hình thị giác có thể vừa phân loại loại vật thể, vừa dự đoán bounding box, vừa phân đoạn ảnh; một mô hình ngôn ngữ có thể vừa phân loại ý định, vừa nhận diện thực thể và vừa dự đoán cảm xúc. Mỗi tác vụ có hàm mất mát riêng, nhưng các hàm mất mát cùng cập nhật một số tham số dùng chung.

Vấn đề xuất hiện khi các loss có thang đo khác nhau hoặc học với tốc độ khác nhau. Regression loss đo theo đơn vị của target, classification loss thường là cross-entropy, segmentation loss có thể tính theo pixel, còn auxiliary losses có thể có độ lớn hoàn toàn khác. Nếu cộng trực tiếp, loss có trị số lớn có thể chi phối tổng objective. Ngược lại, cân bằng chỉ theo trị số loss cũng chưa đủ: hai task có loss bằng nhau vẫn có thể tạo gradient với norm và hướng rất khác nhau.

Bài học này trình bày cách **chuẩn hóa và cân bằng nhiều hàm mất mát** trong multi-task learning. Ta bắt đầu bằng cách tính loss đúng trên từng task, xử lý target có thang đo khác nhau và missing labels; sau đó thiết lập trọng số cố định, adaptive weighting dựa trên uncertainty hoặc tốc độ học, rồi phân tích gradient conflict và các phương pháp như GradNorm, PCGrad. Cuối cùng, bài học xây dựng một pipeline PyTorch và quy trình đánh giá để kiểm tra việc cân bằng có thực sự cải thiện từng task hay không.

Bài học thuộc chương **Học đa nhiệm** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Các nguyên tắc trong bài có thể áp dụng cho nhiều kiến trúc và loại dữ liệu, miễn là các task có phần tham số dùng chung.

Sau bài học, người học có thể:

1. Viết objective tổng hợp từ nhiều task losses.
2. Phân biệt loss scale, task learning speed, gradient magnitude và gradient conflict.
3. Chuẩn hóa loss theo số phần tử hợp lệ và thang đo target.
4. Chọn trọng số cố định hoặc adaptive weighting phù hợp.
5. Giải thích uncertainty weighting, GradNorm, DWA và PCGrad.
6. Xử lý task thiếu nhãn, batch không có target và task có số mẫu khác nhau.
7. Triển khai baseline multi-task training trong PyTorch.
8. Đánh giá cả hiệu năng từng task lẫn trade-off giữa các task.

## 1. Mô hình học đa nhiệm

Một mô hình multi-task thường có backbone dùng chung và nhiều task heads:

\[
h_i(x)=g_i(f_\theta(x)),
\qquad i=1,\ldots,T,
\]

trong đó:

- \(f_\theta\): shared backbone/encoder.
- \(g_i\): head dành cho task \(i\).
- \(T\): số tác vụ.
- \(\theta\): tham số dùng chung.
- \(\phi_i\): tham số riêng của head \(i\).

Ví dụ với ảnh:

| Thành phần | Tác vụ | Output |
|---|---|---|
| Shared CNN/ViT | Trích xuất đặc trưng | Feature map/vector |
| Head 1 | Classification | Class logits |
| Head 2 | Regression | Bounding box coordinates |
| Head 3 | Segmentation | Pixel-wise class logits |

Các task heads có thể có loss riêng:

\[
\mathcal L_1,\mathcal L_2,\ldots,\mathcal L_T.
\]

Tổng objective tác động lên backbone và các heads. Vì backbone được chia sẻ, gradient từ một task có thể hỗ trợ hoặc cản trở task khác.

~~~mermaid
flowchart TB
    A["Input"] --> B["Shared backbone"]
    B --> C["Classification head"]
    B --> D["Regression head"]
    B --> E["Segmentation head"]
    C --> F["Loss 1"]
    D --> G["Loss 2"]
    E --> H["Loss 3"]
    F --> I["Normalize + weight + combine"]
    G --> I
    H --> I
    I --> J["Shared parameter update"]
~~~

## 2. Objective tổng hợp

Dạng cơ bản:

\[
\mathcal L_{\mathrm{total}}=
\sum_{i=1}^{T}\lambda_i\mathcal L_i,
\]

trong đó \(\lambda_i\ge0\) là trọng số của task \(i\). Nếu tất cả \(\lambda_i=1\), mô hình dùng tổng loss không trọng số.

Gradient theo shared parameters:

\[
\nabla_\theta\mathcal L_{\mathrm{total}}
=\sum_{i=1}^{T}
\lambda_i\nabla_\theta\mathcal L_i.
\]

Do đó, \(\lambda_i\) điều chỉnh mức đóng góp gradient của từng task. Tuy nhiên, ảnh hưởng thực tế còn phụ thuộc norm và hướng của \(\nabla_\theta\mathcal L_i\), không chỉ trị số scalar \(\mathcal L_i\).

### 2.1. Tổng có trọng số và trung bình có trọng số

Có thể dùng:

\[
\mathcal L_{\mathrm{sum}}=
\sum_i\lambda_i\mathcal L_i
\]

hoặc:

\[
\mathcal L_{\mathrm{mean}}=
\frac{\sum_i\lambda_i\mathcal L_i}
{\sum_i\lambda_i}.
\]

Nếu \(\lambda_i\) cố định, hai cách chỉ khác một hệ số scale chung của objective; với optimizer và schedule phù hợp, nghiệm tối ưu lý tưởng không đổi nhưng tốc độ cập nhật thực tế có thể đổi. Khi số task có mặt trong batch thay đổi, mẫu số theo tổng trọng số active tasks có thể giúp ổn định scale giữa các batch. Cần chọn một quy ước nhất quán và ghi rõ khi báo cáo.

## 3. Vì sao cần chuẩn hóa loss?

Các loss khác nhau có thể có scale khác nhau vì:

1. **Đơn vị target:** MSE trên giá nhà tính bằng đồng có thể lớn hơn MSE trên nhiệt độ chuẩn hóa.
2. **Reduction:** `sum` tăng theo số phần tử; `mean` lấy trung bình.
3. **Số phần tử:** segmentation tính trên hàng nghìn pixel, classification chỉ có một nhãn mỗi ảnh.
4. **Phân phối target:** variance/noise và mức độ khó của từng task khác nhau.
5. **Định nghĩa loss:** CE, MSE, Dice, contrastive và regularization không có cùng đơn vị.
6. **Missing labels:** số ví dụ có nhãn cho từng task có thể khác nhau.

Nếu không chuẩn hóa, một loss có trị số lớn có thể chi phối tổng. Nhưng chuẩn hóa không có nghĩa mọi loss phải có trị số đúng bằng nhau; mục tiêu là tạo các thành phần so sánh được và có đóng góp phù hợp với bài toán.

### 3.1. Ví dụ về scale

Giả sử:

\[
\mathcal L_{\mathrm{class}}=0.8,\qquad
\mathcal L_{\mathrm{reg}}=250.
\]

Nếu cộng trực tiếp, regression loss chiếm gần như toàn bộ trị số tổng. Nhưng không thể kết luận regression có gradient lớn gấp \(250/0.8\) lần classification: gradient phụ thuộc đạo hàm của từng loss theo tham số.

### 3.2. Loss magnitude không phải gradient magnitude

Hai task có:

\[
\mathcal L_1=1.0,\qquad\mathcal L_2=1.0
\]

nhưng có thể có:

\[
\|\nabla_\theta\mathcal L_1\|_2
\gg
\|\nabla_\theta\mathcal L_2\|_2.
\]

Vì vậy, cần phân biệt:

- **Loss scale:** trị số của hàm mất mát.
- **Gradient norm:** độ lớn gradient task tạo ra trên shared parameters.
- **Gradient direction:** hướng cập nhật mà task đề xuất.
- **Learning speed:** tốc độ giảm loss tương đối theo thời gian.

Một phương pháp chỉ chuẩn hóa loss magnitude không tự động giải quyết gradient imbalance hoặc gradient conflict.

## 4. Tính loss đúng trước khi cân bằng

Trước khi chọn \(\lambda_i\), phải bảo đảm từng \(\mathcal L_i\) được tính đúng.

### 4.1. Classification

Với single-label classification, Cross Entropy thường được lấy trung bình trên số mẫu hợp lệ:

\[
\mathcal L_{\mathrm{CE}}=
-\frac{1}{N}\sum_{n=1}^{N}
\log p_\theta(y_n\mid x_n).
\]

Trong PyTorch, `CrossEntropyLoss(reduction="mean")` nhận logits và class indices; không áp softmax trước loss.

### 4.2. Regression

MSE:

\[
\mathcal L_{\mathrm{MSE}}=
\frac{1}{N}\sum_{n=1}^{N}
(y_n-\hat y_n)^2.
\]

MSE có đơn vị bình phương của target. Nếu một task dự đoán nhiệt độ theo độ C và task khác dự đoán khoảng cách theo micromet, scale loss có thể chênh lệch lớn chỉ do đơn vị đo.

### 4.3. Segmentation và dense prediction

Segmentation loss có thể được tính trên pixel hợp lệ. Nếu ảnh có kích thước khác nhau hoặc nhiều vùng ignore, phải chia cho số pixel hợp lệ thay vì tổng pixel padded. Với Dice loss, cần xác định rõ reduction theo class, ảnh hay toàn batch.

### 4.4. Auxiliary losses

Loss phụ như feature alignment, reconstruction, contrastive hoặc weight regularization có thể có scale rất khác. Cần tách rõ loss của task chính và regularization term; không nhất thiết coi regularization là một task ngang hàng.

## 5. Chuẩn hóa target cho regression

Với target liên tục, chuẩn hóa theo thống kê của train set:

\[
\tilde y_i=
\frac{y_i-\mu_i^{\mathrm{train}}}
{\sigma_i^{\mathrm{train}}+\epsilon}.
\]

Sau đó dự đoán \(\tilde y_i\) và tính loss trên thang đã chuẩn hóa. Khi inference, chuyển dự đoán về đơn vị gốc:

\[
\hat y_i=
\tilde{\hat y}_i\sigma_i^{\mathrm{train}}
+\mu_i^{\mathrm{train}}.
\]

Chỉ fit \(\mu_i,\sigma_i\) trên train split. Không tính thống kê trên validation/test rồi dùng để train. Với target có outliers, có thể dùng robust scaling (median/IQR) hoặc biến đổi log nếu semantics cho phép.

### 5.1. Chuẩn hóa không thay thế trọng số task

Chuẩn hóa target làm loss dễ so sánh hơn về đơn vị, nhưng không bảo đảm task có cùng độ khó hoặc tầm quan trọng. Sau chuẩn hóa vẫn có thể cần \(\lambda_i\) hoặc adaptive weighting.

### 5.2. Không chuẩn hóa nhãn phân loại như regression

Class IDs là category, không phải đại lượng liên tục. Không z-score class indices rồi dùng MSE cho classification. Dùng loss phù hợp semantics như cross-entropy hoặc BCE.

## 6. Reduction và số lượng nhãn hợp lệ

Một batch có thể có:

- 64 nhãn classification.
- 20 mẫu có target regression.
- 12 ảnh có segmentation labels.

Nếu mỗi loss dùng `sum`, task có nhiều phần tử sẽ tự nhiên có trị số lớn hơn. Thường nên lấy mean trên phần tử hợp lệ của từng task:

\[
\mathcal L_i=
\frac{\sum_j m_{ij}\ell_{ij}}
{\sum_j m_{ij}+\epsilon},
\]

trong đó \(m_{ij}=1\) nếu phần tử có nhãn hợp lệ.

Không tính loss trên padding, ignore labels hoặc missing targets. Nếu một task không có nhãn hợp lệ trong batch, bỏ task đó khỏi objective của batch thay vì đưa loss bằng NaN hoặc tự coi là loss 0 có gradient.

## 7. Missing labels và task không có mặt trong batch

Trong multi-task datasets, không phải mỗi mẫu đều có mọi nhãn. Ví dụ một ảnh có class label nhưng không có bounding box; một bản ghi cảm biến có nhiệt độ nhưng thiếu áp suất.

Quy tắc:

1. Tính mask hợp lệ cho từng task.
2. Chọn các output/targets hợp lệ trước khi gọi loss.
3. Tính mean theo số phần tử hợp lệ.
4. Chỉ cộng task vào objective khi batch có ít nhất một target hợp lệ.
5. Theo dõi tần suất task active để phát hiện task hiếm bị học thiếu.

Nếu chỉ một task active trong batch, objective của batch chỉ có task đó. Nếu muốn scale gradient ổn định giữa các batch có số task active khác nhau, có thể chuẩn hóa theo tổng trọng số của các task active; phải áp dụng nhất quán và không làm mất ý nghĩa trọng số ưu tiên.

## 8. Chuẩn hóa loss theo baseline ban đầu

Một cách heuristic là chia mỗi task loss cho giá trị tham chiếu ban đầu:

\[
\tilde{\mathcal L}_i(t)=
\frac{\mathcal L_i(t)}
{\mathcal L_i(0)+\epsilon}.
\]

Khi đó, loss gần 1 ở thời điểm đầu; có thể so sánh mức giảm tương đối giữa tasks.

Ưu điểm:

- Giảm ảnh hưởng của khác biệt scale ban đầu.
- Dễ theo dõi tốc độ tiến bộ tương đối.
- Có thể dùng làm baseline trước khi thử adaptive weighting.

Hạn chế:

- Loss ban đầu phụ thuộc initialization, batch và random seed.
- Nếu loss ban đầu rất nhỏ, tỷ số không ổn định.
- Mức giảm tương đối không phản ánh trực tiếp business importance.
- Không giải quyết gradient conflict.

Có thể dùng moving average hoặc một tập warm-up batches làm reference. Cần cố định cách tính reference và chỉ dùng train data.

## 9. Trọng số cố định (fixed loss weighting)

Baseline dễ hiểu nhất là chọn trọng số cố định:

\[
\mathcal L_{\mathrm{total}}=
\lambda_1\mathcal L_1+\cdots+
\lambda_T\mathcal L_T.
\]

Ví dụ:

\[
\mathcal L=
1.0\mathcal L_{\mathrm{class}}+
0.2\mathcal L_{\mathrm{box}}+
0.5\mathcal L_{\mathrm{mask}}.
\]

Trọng số phản ánh mức ưu tiên hoặc scale đã hiệu chỉnh trên validation. Không có quy tắc rằng tổng trọng số phải bằng 1, dù chuẩn hóa tổng về 1 có thể giúp đọc cấu hình dễ hơn.

### 9.1. Cách chọn trọng số ban đầu

Một quy trình thực tế:

1. Tính từng loss độc lập và xác minh reduction/masking.
2. Ghi nhận loss values và gradient norms ở một vài batch đầu.
3. Chuẩn hóa target liên tục và tính mean loss trên phần tử hợp lệ.
4. Chọn trọng số khởi đầu sao cho không task nào chi phối ngoài ý muốn.
5. Huấn luyện baseline và quan sát metric riêng từng task.
6. Điều chỉnh trên validation theo ưu tiên ứng dụng.

Không nên chọn weights chỉ để làm các con số loss bằng nhau; hãy xem metric cuối và tác động lên shared representation.

### 9.2. Ưu và nhược điểm

Ưu điểm:

- Dễ giải thích và tái lập.
- Không thêm tham số học được.
- Cho phép thể hiện ưu tiên của sản phẩm/ứng dụng.

Nhược điểm:

- Cần tuning thủ công.
- Có thể nhạy với thay đổi dataset, batch composition và loss definitions.
- Một bộ weights có thể không tối ưu cho mọi giai đoạn huấn luyện.

## 10. Weight warm-up và lịch trọng số

Một task phụ có thể gây nhiễu khi backbone chưa học representation cơ bản. Có thể tăng dần trọng số của task đó:

\[
\lambda_i(t)=
\lambda_i^{\max}
\min\left(1,\frac{t}{t_{\mathrm{warmup}}}\right).
\]

Ví dụ, auxiliary consistency loss bắt đầu với trọng số 0 và tăng lên 0.1 trong 5 epoch. Cách này giảm ảnh hưởng đột ngột của loss phụ.

Có thể dùng schedule theo epoch hoặc optimizer steps. Phải ghi rõ `t` tính theo epoch, step hay số mẫu; cùng một lịch có tác động khác nhau nếu batch size thay đổi.

### 10.1. Curriculum theo task

Một số bài toán có thể học theo thứ tự: task đơn giản/nhãn dày trước, task khó/nhãn thưa sau. Đây là curriculum learning, khác với việc chỉ cân bằng scale. Nếu task phụ chỉ được mở sau warm-up, cần bảo đảm model không bị đánh giá lệch giữa các giai đoạn.

## 11. Uncertainty weighting

Uncertainty weighting học trọng số task dựa trên độ bất định (homoscedastic uncertainty) gắn với từng tác vụ. Ý tưởng: task có noise/uncertainty lớn hơn có thể được gán mức đóng góp thấp hơn trong objective, đồng thời mô hình học tham số uncertainty.

Với regression Gaussian và variance \(\sigma_i^2\), negative log-likelihood có dạng (bỏ hằng số):

\[
\mathcal L_i^{\mathrm{reg}}=
\frac{1}{2\sigma_i^2}\mathcal L_i+
\frac12\log\sigma_i^2.
\]

Đặt \(s_i=\log\sigma_i^2\):

\[
\mathcal L_i^{\mathrm{reg}}=
\frac12e^{-s_i}\mathcal L_i+\frac12s_i.
\]

Với classification, có thể dùng một dạng uncertainty-weighted objective gần đúng:

\[
\mathcal L_i^{\mathrm{class}}
=e^{-s_i}\mathcal L_i+\frac12s_i,
\]

với cách suy ra/chuẩn hóa phụ thuộc likelihood và convention của mô hình. Một số implementation dùng hệ số khác nhau hoặc absorb hằng số vào tham số. Cần giữ đúng công thức tương ứng với loss reduction và parameterization.

### 11.1. Ý nghĩa của log variance

- \(s_i\) lớn: \(e^{-s_i}\) nhỏ, giảm trọng số loss task \(i\), nhưng có penalty tăng theo \(s_i\).
- \(s_i\) nhỏ: task được tăng trọng số, nhưng penalty/gradient ngăn \(s_i\) giảm vô hạn.

Term log-variance rất quan trọng. Nếu chỉ nhân loss với \(e^{-s_i}\) mà bỏ penalty, mô hình có thể đẩy uncertainty lên vô hạn để triệt tiêu loss.

### 11.2. Ưu và nhược điểm

Ưu điểm:

- Tự học trọng số thay vì tune tất cả bằng tay.
- Có diễn giải xác suất trong các giả định likelihood tương ứng.
- Có thể thích nghi khi độ nhiễu task khác nhau.

Hạn chế:

- Classification formula thường là approximation hoặc phụ thuộc mô hình xác suất cụ thể.
- Uncertainty không đồng nghĩa task importance.
- Task hiếm hoặc loss bị sai reduction có thể khiến uncertainty học lệch.
- Không trực tiếp xử lý gradient conflict giữa các task.

Không diễn giải \(\sigma_i\) là thước đo độ khó duy nhất của task; nó phản ánh noise/uncertainty theo giả định mô hình.

## 12. PyTorch: uncertainty weighting

Một module đơn giản có thể học log-variance cho từng task:

~~~python
import torch
from torch import nn

class UncertaintyWeighting(nn.Module):
    def __init__(self, task_names, task_types):
        super().__init__()
        self.task_names = list(task_names)
        self.task_types = dict(task_types)
        self.log_vars = nn.Parameter(
            torch.zeros(len(self.task_names))
        )

    def forward(self, losses):
        # losses chỉ chứa task có target hợp lệ trong batch.
        total = None
        active = 0

        for index, name in enumerate(self.task_names):
            if name not in losses:
                continue

            loss = losses[name]
            s = self.log_vars[index]
            precision = torch.exp(-s)

            if self.task_types[name] == "regression":
                weighted = 0.5 * precision * loss + 0.5 * s
            elif self.task_types[name] == "classification":
                # Classification weighting là dạng gần đúng phổ biến.
                weighted = precision * loss + 0.5 * s
            else:
                raise ValueError(f"Unknown task type: {name}")

            total = weighted if total is None else total + weighted
            active += 1

        if active == 0:
            raise ValueError("Batch không có task nào có target hợp lệ")
        return total
~~~

Ví dụ optimizer phải bao gồm cả model và weighting module:

~~~python
optimizer = torch.optim.AdamW(
    list(model.parameters()) + list(weighting.parameters()),
    lr=1e-4,
)
~~~

Loss dict chỉ đưa vào các task active. Nếu task không có nhãn trong batch, không thêm riêng penalty \(s_i\) của task đó vào objective; nếu không, uncertainty có thể được cập nhật dù task không có supervision. Với mixed task types, phải xác định đúng loại loss và công thức likelihood tương ứng.

## 13. Dynamic Weight Average (DWA)

Dynamic Weight Average điều chỉnh task weights dựa trên tốc độ giảm loss tương đối trong các epoch gần nhất. Nếu loss task giảm chậm hơn, phương pháp có thể tăng trọng số task đó.

Một dạng:

\[
r_i(t)=
\frac{\mathcal L_i(t-1)}
{\mathcal L_i(t-2)+\epsilon},
\]

\[
\lambda_i(t)=
\frac{N_{\mathrm{task}}\exp(r_i(t)/\tau)}
{\sum_j\exp(r_j(t)/\tau)},
\]

trong đó \(\tau\) là temperature và \(N_{\mathrm{task}}\) là số task active được dùng trong phép tính.

Trọng số có tổng bằng số task, nên trung bình weights bằng 1.

Ở hai epoch đầu, chưa đủ hai loss snapshots để tính tỷ lệ; có thể khởi tạo weights bằng nhau và bắt đầu DWA từ epoch thứ ba. Với task absent ở một epoch, cần quy định cách cập nhật loss history (ví dụ giữ moving average gần nhất) và chỉ chuẩn hóa trên tập task active; không xem loss thiếu là 0.

### 13.1. Diễn giải

- \(r_i\) gần 1: loss gần như không đổi giữa hai epoch.
- \(r_i<1\): loss đang giảm.
- \(r_i>1\): loss đang tăng.

Task có tỷ lệ \(r_i\) cao hơn nhận weight lớn hơn theo softmax. Temperature nhỏ làm weights khác nhau mạnh hơn; temperature lớn làm weights gần đồng đều.

### 13.2. Hạn chế

- Loss ratio nhiễu nếu epoch có ít mẫu hoặc task labels thưa.
- Một task có thể khó/không thể giảm do label noise; DWA có thể tăng trọng số quá mức.
- Cần lưu loss history theo task và xử lý task absent.
- DWA dựa vào loss dynamics, không trực tiếp xem xét gradient directions.

## 14. GradNorm: cân bằng gradient norms

GradNorm điều chỉnh task weights để cân bằng độ lớn gradient từ từng task trên shared parameters. Khác với uncertainty weighting, phương pháp này dùng thông tin gradient để điều chỉnh trọng số.

Loss có trọng số:

\[
\mathcal L_i^{(w)}(t)=w_i(t)\mathcal L_i(t).
\]

Chọn một tập shared parameters \(W\), thường là các tham số của shared backbone gần task heads. Gradient norm task \(i\):

\[
G_i(t)=
\left\|
\nabla_W\left(w_i(t)\mathcal L_i(t)\right)
\right\|_2.
\]

Tốc độ học tương đối:

\[
\tilde L_i(t)=
\frac{\mathcal L_i(t)}
{\mathcal L_i(0)+\epsilon},
\qquad
r_i(t)=
\frac{\tilde L_i(t)}
{\frac1T\sum_j\tilde L_j(t)}.
\]

Mục tiêu gradient:

\[
G_i^*(t)=\bar G(t)\,r_i(t)^\alpha,
\qquad
\bar G(t)=\frac1T\sum_iG_i(t).
\]

GradNorm tối thiểu hóa:

\[
\mathcal L_{\mathrm{GradNorm}}=
\sum_i|G_i(t)-G_i^*(t)|.
\]

\(\alpha\) điều khiển mức độ nhấn mạnh task đang học chậm. Task giảm loss chậm hơn có \(r_i\) lớn và nhận target gradient norm lớn hơn.

### 14.1. Cập nhật task weights

Weights \(w_i\) được học bằng gradient của GradNorm objective. Sau cập nhật, thường chuẩn hóa lại để:

\[
\sum_i w_i=T.
\]

Điều này giữ scale tổng task weights tương đối ổn định.

### 14.2. Lựa chọn shared parameters

GradNorm cần đo gradient trên shared parameters. Nếu chọn quá ít hoặc quá gần output, gradient có thể không đại diện; nếu chọn toàn bộ backbone, tính toán tốn kém. Cần ghi rõ layer dùng để đo và giữ nhất quán giữa các thí nghiệm.

### 14.3. Hạn chế

- Cần tính gradient norm riêng từng task, tăng chi phí.
- Cần chọn \(\alpha\), reference losses và shared layer.
- Task absent/missing labels cần xử lý trước khi cập nhật weights.
- Cân bằng norm không bảo đảm gradient cùng hướng; conflict vẫn có thể tồn tại.

## 15. Gradient conflict giữa các task

Hai task có thể muốn cập nhật shared parameters theo hướng khác nhau. Với hai gradient:

\[
g_i=\nabla_\theta\mathcal L_i,\qquad
g_j=\nabla_\theta\mathcal L_j,
\]

cosine similarity:

\[
\cos(g_i,g_j)=
\frac{g_i^\top g_j}
{\|g_i\|_2\|g_j\|_2+\epsilon}.
\]

Diễn giải:

- Dương: hai task có xu hướng cập nhật tương đồng.
- Gần 0: hai gradient gần trực giao.
- Âm: một cập nhật có thể làm tăng loss của task kia cục bộ.

Đây là xung đột gradient (gradient conflict). Cân bằng loss magnitudes hoặc gradient norms không loại bỏ được xung đột về hướng.

### 15.1. Ví dụ trực giác

Một backbone nhận diện vật thể và dự đoán thuộc tính màu. Nếu feature phục vụ nhận diện hình dạng, task classification có thể ưu tiên invariance với màu; task color prediction lại cần giữ thông tin màu. Hai task có thể kéo shared representation theo hướng trái ngược.

### 15.2. Khi nào cần xử lý conflict?

- Một task tăng loss trong khi task khác giảm nhanh.
- Một task có metric validation xấu đi sau khi thêm task mới.
- Cosine similarity giữa task gradients âm thường xuyên.
- Shared backbone học kém hơn baseline single-task.

Không phải mọi gradient conflict đều xấu: multi-task learning có thể có trade-off Pareto tự nhiên. Mục tiêu là tìm cân bằng phù hợp, không bắt buộc mọi gradient phải cùng hướng.

## 16. PCGrad: project conflicting gradients

PCGrad (projecting conflicting gradients) xử lý cặp gradient có tích vô hướng âm. Với gradient task \(g_i\) và \(g_j\), nếu:

\[
g_i^\top g_j<0,
\]

thay \(g_i\) bằng phép chiếu đã loại thành phần xung đột:

\[
g_i\leftarrow
g_i-
\frac{g_i^\top g_j}
{\|g_j\|_2^2+\epsilon}g_j.
\]

Sau khi xử lý các cặp task theo thứ tự được xáo trộn, tổng hợp các gradient đã project để cập nhật shared parameters.

### 16.1. Ý nghĩa hình học

PCGrad loại thành phần của \(g_i\) nằm ngược hướng với \(g_j\) khi hai gradient conflict. Thành phần không conflict được giữ lại. Phương pháp hướng tới giảm cập nhật gây hại giữa tasks.

### 16.2. Hạn chế

- Cần tính gradient riêng cho từng task.
- Kết quả có thể phụ thuộc thứ tự task được project.
- Chỉ xử lý gradient conflict trên shared parameters được chọn.
- Không bảo đảm tối ưu đồng thời mọi task hoặc đạt điểm Pareto tốt nhất.

## 17. So sánh các phương pháp cân bằng

| Phương pháp | Tín hiệu dùng để cân bằng | Ưu điểm | Hạn chế |
|---|---|---|---|
| Fixed weights | Trọng số thủ công | Đơn giản, dễ giải thích | Cần tuning |
| Initial-loss normalization | Loss tương đối so với ban đầu | Baseline scale-aware | Nhạy với reference |
| Uncertainty weighting | Learned task uncertainty | Tự học weights | Phụ thuộc likelihood assumptions |
| DWA | Tốc độ giảm loss | Adaptive theo learning progress | Không nhìn gradient direction |
| GradNorm | Gradient norm và relative training rate | Cân bằng mức đóng góp gradient | Tốn gradient computation |
| PCGrad | Cosine/dot product của gradients | Xử lý conflict | Thêm chi phí, phụ thuộc thứ tự |
| MGDA | Pareto multi-objective gradients | Có cơ sở multi-objective | Tối ưu/triển khai phức tạp hơn |

Không có phương pháp tốt nhất cho mọi bài toán. Nên bắt đầu bằng fixed-weight baseline có loss normalization đúng, rồi chỉ thêm adaptive weighting/gradient surgery khi có bằng chứng về imbalance hoặc conflict.

## 18. Multi-Gradient Descent Algorithm (MGDA)

Multi-objective optimization xem mỗi task loss là một mục tiêu riêng. Thay vì chọn trọng số thủ công, MGDA tìm một tổ hợp lồi của task gradients:

\[
g_{\mathrm{MGDA}}=
\sum_{i=1}^{T}\alpha_i g_i,
\qquad
\alpha_i\ge0,\quad
\sum_i\alpha_i=1.
\]

Các \(\alpha_i\) được chọn để tìm hướng descent chung (thường liên quan đến gradient có norm nhỏ nhất trong convex hull của task gradients), nhằm đạt điều kiện Pareto-stationarity theo giả định thuật toán.

MGDA phù hợp khi muốn xử lý multi-task learning như một bài toán tối ưu đa mục tiêu. Tuy nhiên, phải xác định shared parameters dùng để tính gradients và có thể cần giải bài toán con mỗi step. Với số task lớn, chi phí có thể đáng kể.

## 19. Gradient accumulation và task-specific batches

Không phải task nào cũng có nhãn trên cùng mẫu. Có thể dùng:

- Một batch chung có mask cho từng task.
- Batch riêng cho từng task rồi tích lũy gradients.
- Task-balanced sampler để kiểm soát số lần mỗi task xuất hiện.

Nếu dùng task-specific batches, cần cẩn thận với BatchNorm, optimizer step frequency và gradient scale. Ví dụ task A được cập nhật 4 lần trong khi task B một lần sẽ tạo khác biệt về effective training frequency dù loss weights bằng nhau.

### 19.1. Tích lũy gradient theo task

Một quy trình:

1. Tính loss task A trên batch A và lấy gradient shared parameters.
2. Tính loss task B trên batch B và lấy gradient.
3. Kết hợp gradients theo weights hoặc gradient surgery.
4. Thực hiện một optimizer step.

Nếu gọi `optimizer.step()` riêng sau mỗi task, thứ tự cập nhật có thể ảnh hưởng kết quả và không tương đương với tổng weighted loss trong cùng một step.

## 20. Kiểm soát số lượng mẫu mỗi task

Task có dataset lớn có thể xuất hiện thường xuyên hơn task hiếm. Một số chiến lược:

- Oversample task ít dữ liệu.
- Task-balanced batch sampling.
- Temperature-based task sampling.
- Accumulate batches để mỗi optimizer step có đủ task gradients.
- Dùng mask/weights để tránh task hiếm biến mất trong nhiều steps.

Oversampling làm tăng số lần lặp lại cùng dữ liệu, có thể gây overfit. Task sampling và loss weighting là hai cơ chế khác nhau: sampling quyết định task xuất hiện bao nhiêu lần; weighting quyết định gradient đóng góp bao nhiêu khi task xuất hiện.

## 21. Kiểm tra gradient norms và cosine similarities

Để chẩn đoán imbalance, theo dõi:

\[
G_i=\|\nabla_{\theta_{\mathrm{shared}}}\mathcal L_i\|_2.
\]

Và pairwise cosine:

\[
C_{ij}=
\frac{g_i^\top g_j}
{\|g_i\|_2\|g_j\|_2+\epsilon}.
\]

Nên đo trên một số layer shared đại diện, cùng batch/step protocol và cùng cách reduction. Nếu đo gradient norm trên toàn model, head-specific parameters có thể làm so sánh giữa tasks thiếu ý nghĩa vì mỗi task có head riêng.

### 21.1. Logging theo thời gian

Ghi:

- Raw loss và normalized loss từng task.
- Task weights theo epoch/step.
- Gradient norm trên shared layer.
- Gradient cosine matrix.
- Metric validation từng task.
- Số samples/labels hợp lệ của từng task.

Nếu weights tăng mạnh liên tục, cần kiểm tra task có label noise, loss normalization sai hoặc không đủ dữ liệu.

## 22. Lựa chọn phương pháp theo tình huống

| Quan sát | Phương pháp nên thử trước |
|---|---|
| Loss scales khác nhau do đơn vị target | Chuẩn hóa target và reduction |
| Một loss có số pixel/token lớn hơn | Mean trên phần tử hợp lệ |
| Task có độ nhiễu khác nhau | Uncertainty weighting |
| Task giảm loss với tốc độ khác nhau | DWA hoặc GradNorm |
| Gradient norms chênh lệch mạnh | GradNorm |
| Gradient directions thường xung đột | PCGrad hoặc MGDA |
| Task hiếm xuất hiện trong batch | Task-balanced sampling/accumulation |
| Ứng dụng có ưu tiên task rõ ràng | Fixed weights theo mục tiêu |

Các phương pháp có thể kết hợp nhưng không nên bật tất cả cùng lúc. Bắt đầu bằng baseline rõ ràng, sau đó thay một cơ chế mỗi lần để biết cải thiện đến từ đâu.

## 23. Ví dụ PyTorch: shared backbone và nhiều heads

Ví dụ dưới đây có hai task:

- Classification: dự đoán một trong \(K\) lớp.
- Regression: dự đoán một giá trị liên tục.

Backbone dùng chung một vector feature; mỗi task có head riêng.

~~~python
import torch
from torch import nn

class MultiTaskModel(nn.Module):
    def __init__(self, input_dim, hidden_dim, num_classes):
        super().__init__()
        self.shared = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.class_head = nn.Linear(hidden_dim, num_classes)
        self.reg_head = nn.Linear(hidden_dim, 1)

    def forward(self, x):
        features = self.shared(x)
        return {
            "class_logits": self.class_head(features),
            "regression": self.reg_head(features).squeeze(-1),
        }
~~~

Trong mô hình ảnh thực tế, `shared` có thể là CNN/ViT; các heads có thể là classification, bounding-box regression và segmentation decoder. Ví dụ MLP chỉ giúp làm rõ cách kết hợp loss.

## 24. Tính loss theo từng task và mask nhãn thiếu

Classification target dùng `-100` làm ignore label; regression target có thể chứa NaN nếu thiếu:

~~~python
import torch
import torch.nn.functional as F

def compute_task_losses(outputs, batch):
    losses = {}

    class_target = batch["class_target"]
    class_valid = class_target != -100
    if class_valid.any():
        losses["classification"] = F.cross_entropy(
            outputs["class_logits"][class_valid],
            class_target[class_valid].long(),
            reduction="mean",
        )

    reg_target = batch["reg_target"]
    reg_pred = outputs["regression"]
    reg_valid = torch.isfinite(reg_target)
    if reg_valid.any():
        losses["regression"] = F.smooth_l1_loss(
            reg_pred[reg_valid],
            reg_target[reg_valid],
            reduction="mean",
        )

    return losses
~~~

Mask được áp dụng trước khi tính loss nên NaN không đi vào phép toán. Với multi-dimensional regression, `reg_valid` có thể có shape theo từng phần tử; cần bảo đảm prediction và target được mask cùng vị trí. Nếu một task không có nhãn hợp lệ, key của task đó không xuất hiện trong `losses`.

## 25. Tổng loss với trọng số cố định

~~~python
def combine_fixed_losses(losses, task_weights):
    active_names = [
        name for name in losses
        if name in task_weights
    ]
    if not active_names:
        raise ValueError("Batch không có task loss hợp lệ")

    total = sum(
        task_weights[name] * losses[name]
        for name in active_names
    )
    return total
~~~

Training loop:

~~~python
task_weights = {
    "classification": 1.0,
    "regression": 0.25,
}

optimizer = torch.optim.AdamW(
    model.parameters(), lr=1e-3, weight_decay=1e-4
)

for batch in train_loader:
    x = batch["input"].to(device)
    batch = {
        key: value.to(device) if torch.is_tensor(value) else value
        for key, value in batch.items()
    }

    model.train()
    optimizer.zero_grad(set_to_none=True)
    outputs = model(x)
    losses = compute_task_losses(outputs, batch)
    if not losses:
        # Không có target hợp lệ cho bất kỳ task nào trong batch.
        continue
    total_loss = combine_fixed_losses(losses, task_weights)
    total_loss.backward()
    optimizer.step()
~~~

Đây là baseline tổng loss. `task_weights` phải được chọn trên validation; không dùng test để điều chỉnh. Nếu batch có task không active, tổng hiện tại chỉ cộng các task có loss. Có thể chia thêm cho tổng weights của active tasks nếu muốn ổn định scale theo số task có mặt; khi đó phải áp dụng cùng quy ước cho mọi phase và ghi rõ.

## 26. Ví dụ masked loss cho segmentation

Với logits `[B, C, H, W]` và target `[B, H, W]`, `ignore_index` loại pixel không có nhãn:

~~~python
import torch.nn.functional as F

def masked_segmentation_ce(
    logits, target, ignore_index=255
):
    valid = target != ignore_index
    if not valid.any():
        return None
    return F.cross_entropy(
        logits, target.long(),
        ignore_index=ignore_index,
        reduction="mean",
    )
~~~

Nếu segmentation task không có pixel hợp lệ, trả `None` và bỏ task khỏi tổng loss của batch. Với Dice loss hoặc class-wise loss, cần xử lý riêng lớp không xuất hiện và xác định reduction nhất quán.

## 27. Pseudocode GradNorm

GradNorm cần gradient norm của từng task trên shared parameters và phải giữ graph để gradient của norm truyền về task weights. Pseudocode:

~~~python
# shared_params: parameters của một layer/backbone dùng chung
# task_weights: trainable vector w_i, khởi tạo bằng 1
# losses: scalar mean loss cho các task active

weighted_losses = [
    task_weights[i] * losses[name]
    for i, name in enumerate(active_task_names)
]

gradient_norms = []
for weighted_loss in weighted_losses:
    grads = torch.autograd.grad(
        weighted_loss,
        shared_params,
        retain_graph=True,
        create_graph=True,
        allow_unused=True,
    )
    valid_norms = [
        grad.norm(2) for grad in grads if grad is not None
    ]
    gradient_norms.append(
        torch.stack(valid_norms).norm(2)
    )

# Tính relative training rates từ loss / initial_loss.
# Dừng gradient qua target norms (detach G_bar và r_i).
# Tối ưu GradNorm objective để cập nhật task_weights.
# Tối ưu model bằng tổng weighted_losses.
# Sau cập nhật, chuẩn hóa task_weights để tổng bằng số task.
~~~

Đây là khung thuật toán, không phải một training loop hoàn chỉnh. Trong implementation, cần tách optimizer cho model và task weights, xử lý active-task indices nhất quán, tránh cập nhật model parameters bằng GradNorm auxiliary objective, và detach target gradient norms theo thuật toán. Khi một task absent, không tạo gradient norm giả bằng 0; chỉ tính trên active tasks và cập nhật weight tương ứng.

## 28. Pseudocode PCGrad

PCGrad tính gradients riêng rồi project các cặp conflict:

~~~python
# task_grads[i] là vector gradient đã flatten trên shared parameters.
projected = [g.clone() for g in task_grads]

for i in range(num_tasks):
    for j in random_permutation_except(i):
        dot = torch.dot(projected[i], task_grads[j])
        if dot < 0:
            denom = torch.dot(task_grads[j], task_grads[j])
            projected[i] = (
                projected[i]
                - dot / (denom + 1e-12) * task_grads[j]
            )

combined_grad = torch.stack(projected).mean(dim=0)
~~~

Sau đó cần ánh xạ `combined_grad` trở lại tensors tương ứng với shared parameters và gán vào `.grad` trước `optimizer.step()`. Với task-specific head parameters, có thể giữ gradients riêng của từng task; PCGrad chủ yếu điều chỉnh phần parameters dùng chung. Đây là pseudocode để minh họa, không thay thế một implementation đã kiểm tra đầy đủ cho model nhiều device/DDP.

## 29. Đánh giá hiệu quả cân bằng loss

Không đánh giá phương pháp cân bằng chỉ bằng `total_loss`. Tổng loss có thể giảm trong khi một task quan trọng suy giảm.

Nên báo:

- Metric validation riêng từng task.
- Macro/weighted aggregate metric nếu có ý nghĩa.
- Loss curves và task weights theo epoch.
- Gradient norms và pairwise cosine similarities.
- Trainable parameters, compute và memory overhead.
- Stability qua nhiều random seeds.
- Kết quả theo subgroup/domain và mức độ missing labels.

### 29.1. Pareto trade-off

Trong multi-task learning, một model có thể cải thiện task A nhưng làm task B giảm nhẹ. Một nghiệm Pareto-optimal là nghiệm mà không thể cải thiện một mục tiêu mà không làm ít nhất một mục tiêu khác xấu đi (trong tập nghiệm đang xét).

Không có một aggregate metric duy nhất luôn thể hiện đúng trade-off. Cần nêu task nào là primary, task nào là auxiliary, ngưỡng chất lượng tối thiểu và chi phí chấp nhận được.

### 29.2. So sánh với single-task baselines

Huấn luyện mỗi task riêng biệt tạo baseline quan trọng:

- Nếu multi-task cải thiện nhiều task, có bằng chứng về positive transfer.
- Nếu một task giảm mạnh, có thể có negative transfer.
- Nếu tổng metric tốt hơn nhưng primary task giảm, cần xem lại weights/selection criterion.

Single-task baselines nên dùng cùng split, preprocessing và model capacity ở mức có thể so sánh.

## 30. Thiết kế thí nghiệm ablation

Một bảng thí nghiệm gợi ý:

| Experiment | Loss normalization | Weighting/gradient method |
|---|---|---|
| A | Mean valid elements | Equal weights |
| B | Target standardization + mean | Fixed tuned weights |
| C | Mean valid elements | Uncertainty weighting |
| D | Mean valid elements | DWA |
| E | Mean valid elements | GradNorm |
| F | Mean valid elements | PCGrad |

Giữ nguyên backbone, data split, augmentation, optimizer budget và validation protocol. Thay một cơ chế mỗi lần để tách được tác động. Nếu phương pháp cần gradient riêng, báo thêm thời gian/compute overhead.

## 31. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Cộng raw losses khác đơn vị | Một task chi phối objective | Chuẩn hóa target/reduction |
| Dùng `sum` cho task có nhiều pixel/token | Loss tăng theo số phần tử | Mean trên phần tử hợp lệ |
| So sánh loss values như gradient norms | Chẩn đoán sai imbalance | Đo gradient norm trên shared parameters |
| Chia loss cho initial loss rất nhỏ | Tỷ số bất ổn | Dùng epsilon/reference moving average |
| Tính loss trên missing labels/NaN | NaN gradient hoặc bias | Mask trước loss |
| Gán loss 0 cho task absent và vẫn update uncertainty | Weight task thay đổi dù không có supervision | Bỏ task absent khỏi objective |
| Chỉ cân bằng gradient norms | Không xử lý gradient conflict | Theo dõi cosine, thử PCGrad/MGDA |
| Tăng weight task khó vô hạn | Label noise chi phối training | Kiểm tra chất lượng nhãn và giới hạn weights |
| Task hiếm không xuất hiện trong batch | Task bị under-trained | Task-balanced sampling/accumulation |
| Cập nhật optimizer sau mỗi task riêng | Thứ tự task ảnh hưởng nghiệm | Accumulate gradients hoặc dùng protocol rõ ràng |
| Dùng validation/test để chọn weights | Leakage | Tune trên validation, test cuối |
| Chỉ báo total loss | Che giấu task bị suy giảm | Báo metric riêng từng task |

## 32. Quy trình xây dựng multi-task loss balancing

1. **Định nghĩa tasks:** output, target schema, primary/auxiliary role và metric từng task.
2. **Kiểm tra dữ liệu:** label coverage, missingness, task frequency và leakage.
3. **Chọn loss đúng:** CE/BCE, MSE/Huber, Dice, contrastive hoặc likelihood.
4. **Chuẩn hóa target:** fit statistics trên train nếu task regression có scale khác nhau.
5. **Chuẩn hóa reduction:** mean trên examples/tokens/pixels hợp lệ.
6. **Thiết lập baseline:** equal weights hoặc fixed weights có lý do.
7. **Theo dõi diagnostics:** raw losses, normalized losses, gradient norms và cosine.
8. **Chọn phương pháp adaptive:** uncertainty, DWA, GradNorm hoặc PCGrad khi cần.
9. **Xử lý task absent:** active masks, task sampling và weight normalization nhất quán.
10. **Đánh giá:** metric từng task, Pareto trade-off, subgroup và stability.
11. **Ablation:** so sánh với single-task và các weighting methods.
12. **Đóng gói:** loss definitions, weights/schedules, normalization stats và label masks.

## 33. Bài tập thực hành

### Bài A — Loss scale

Một mô hình có hai task:

\[
\mathcal L_1=0.6,\qquad
\mathcal L_2=120.
\]

1. Nếu cộng raw losses, task nào chi phối trị số tổng?
2. Vì sao không thể kết luận gradient task 2 lớn gấp 200 lần?
3. Nêu hai cách chuẩn hóa trước khi chọn weights.

### Bài B — Reduction

Task classification có 32 labels hợp lệ. Task segmentation có 32 ảnh, mỗi ảnh 64×64 pixel nhưng chỉ 75% pixel có nhãn.

1. Có bao nhiêu pixel hợp lệ?
2. Vì sao `reduction="sum"` khiến segmentation loss có scale phụ thuộc kích thước ảnh?
3. Nên tính mean trên phần tử nào?

### Bài C — Missing task labels

Một batch có class labels cho 10 mẫu, regression labels chỉ có 3 mẫu và task segmentation không có pixel hợp lệ.

1. Task nào được đưa vào objective batch?
2. Regression loss cần chia cho bao nhiêu phần tử nếu mỗi mẫu có một target scalar?
3. Vì sao không nên thêm uncertainty penalty cho segmentation task absent?

### Bài D — Uncertainty weighting

Với regression task, \(s=\log\sigma^2=0\) và \(\mathcal L=4\).

1. Tính weighted term \(\frac12e^{-s}\mathcal L+\frac12s\).
2. Nếu \(s\) tăng lên, hệ số trước loss thay đổi thế nào?
3. Vì sao cần log-variance penalty?

### Bài E — DWA

Hai task có:

\[
r_1=0.8,\qquad r_2=1.2.
\]

1. Task nào có loss giảm chậm hơn?
2. Với temperature thấp, softmax weights có xu hướng thế nào?
3. Vì sao DWA có thể tăng weight cho task noisy?

### Bài F — Gradient conflict

Hai gradient có:

\[
g_1=(1,0),\qquad g_2=(-1,1).
\]

1. Tích vô hướng \(g_1^\top g_2\) bằng bao nhiêu?
2. Cosine similarity có âm không?
3. PCGrad sẽ project \(g_1\) theo \(g_2\) như thế nào?

### Bài G — Chọn phương pháp

Một mô hình có ba task. Loss scales đã được chuẩn hóa, nhưng task A giảm nhanh, task B giảm chậm, còn gradients A và C thường có cosine âm.

1. Phương pháp nào phù hợp để điều chỉnh learning speed?
2. Phương pháp nào nhắm đến gradient conflict?
3. Vì sao chỉ dùng uncertainty weighting có thể chưa giải quyết đủ?

### Bài H — Thiết kế ablation

Một hệ thống classification + regression + segmentation có nhãn thiếu ở nhiều mẫu.

1. Đề xuất baseline loss computation.
2. Đề xuất ít nhất ba weighting experiments.
3. Liệt kê metrics/diagnostics cần báo để kết luận phương pháp nào tốt hơn.

## 34. Tự đối chiếu

**Bài A:** Task 2 chi phối trị số raw sum vì 120 lớn hơn 0.6 nhiều. Không thể kết luận gradient lớn gấp 200 lần vì đạo hàm theo shared parameters còn phụ thuộc model Jacobian và hướng gradient. Có thể chuẩn hóa regression targets theo train mean/std; tính mean loss trên phần tử hợp lệ; hoặc dùng initial-loss normalization làm baseline.

**Bài B:** Pixel hợp lệ \(32\times64\times64\times0.75=98.304\). `sum` làm segmentation loss tăng theo số pixel và độ phân giải. Dùng mean trên pixel có nhãn hợp lệ, bỏ ignore pixels khỏi denominator.

**Bài C:** Classification và regression active; segmentation absent nên bỏ khỏi objective batch. Regression scalar có 3 phần tử hợp lệ nên mean chia cho 3. Nếu thêm uncertainty penalty khi không có segmentation supervision, log-variance có thể được cập nhật dù task không có dữ liệu trong batch.

**Bài D:** Với \(s=0\), \(e^{-s}=1\), weighted term \(=0.5\times4+0=2\). Khi \(s\) tăng, \(e^{-s}\) giảm nên hệ số loss giảm. Penalty \(0.5s\) ngăn mô hình tăng uncertainty vô hạn để triệt tiêu loss.

**Bài E:** Task 2 giảm chậm hơn vì \(r_2=1.2\) lớn hơn 1; task 1 có \(r_1=0.8\) đang giảm nhanh hơn. Temperature thấp tạo phân phối weights sắc hơn, ưu tiên task có ratio lớn. Task noisy có thể giảm loss chậm và bị tăng weight dù không thể học tốt do label noise.

**Bài F:** \(g_1^\top g_2=1(-1)+0(1)=-1\), nên cosine âm. PCGrad project \(g_1\) khỏi thành phần ngược hướng \(g_2\):

\[
g_1'=g_1-
\frac{-1}{(-1)^2+1^2}g_2
=(1,0)+\frac12(-1,1)
=(0.5,0.5).
\]

**Bài G:** DWA hoặc GradNorm có thể điều chỉnh learning speed; GradNorm trực tiếp dùng relative training rates và gradient norms. PCGrad xử lý cặp gradients có tích vô hướng âm. Uncertainty weighting học task noise/uncertainty nhưng không trực tiếp project hướng gradient xung đột.

**Bài H:** Dùng CE trên class labels hợp lệ, regression Huber/MSE sau chuẩn hóa target và segmentation CE/Dice trên valid pixels. So sánh equal weights, fixed tuned weights, uncertainty weighting, DWA/GradNorm và PCGrad nếu có conflict. Báo metric riêng từng task, loss curves, valid-label counts, weights, gradient norms/cosines, compute và nhiều seeds.

## 35. Ghi nhớ

- Multi-task objective thường là tổng có trọng số của từng task loss.
- Chuẩn hóa đúng reduction, đơn vị target và valid-element counts trước khi cân bằng.
- Loss magnitude, gradient norm, gradient direction và learning speed là các khái niệm khác nhau.
- Fixed weights là baseline rõ ràng; chọn theo validation và mục tiêu ứng dụng.
- Uncertainty weighting học task weights từ giả định likelihood/noise và cần log-variance penalty.
- DWA dựa trên tốc độ giảm loss; GradNorm cân bằng gradient norms và relative training rates.
- PCGrad xử lý cặp gradient conflict; MGDA xem bài toán dưới góc độ multi-objective optimization.
- Missing labels phải được mask trước loss; task absent không được tạo gradient/uncertainty update giả.
- Task sampling frequency và loss weighting là hai cơ chế khác nhau.
- Đánh giá phải báo metric riêng từng task, trade-off Pareto, stability và compute overhead.

Chuẩn hóa và cân bằng nhiều hàm mất mát là một phần cốt lõi của multi-task learning. Bắt đầu bằng loss definitions đúng, target scales hợp lý và valid-label masking; sau đó dùng fixed weights làm baseline và chọn adaptive weighting hoặc gradient surgery dựa trên diagnostics. Một mô hình multi-task tốt cần cải thiện mục tiêu tổng thể mà vẫn giữ các task quan trọng ở mức chất lượng chấp nhận được.
