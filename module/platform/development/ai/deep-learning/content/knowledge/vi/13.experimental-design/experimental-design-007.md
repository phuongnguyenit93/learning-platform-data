# Dùng early stopping và successive halving cho tìm kiếm cấu hình

> **Học phần:** **AI_DEEP_LEARNING** — chương **Thiết kế thực nghiệm**. Việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị thường đòi hỏi nhiều lần thử kiến trúc, learning rate, batch size và mức regularization. **Early stopping** dừng một lần huấn luyện khi validation không còn cải thiện; **successive halving** phân bổ ngân sách nhỏ cho nhiều cấu hình rồi tăng ngân sách cho những cấu hình triển vọng. Bài học trình bày nguyên lý, điều kiện áp dụng, cách kết hợp hai kỹ thuật và cách đánh giá lựa chọn cuối cùng mà không làm rò rỉ tập test.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích early stopping như một quy tắc chọn thời điểm dừng dựa trên validation, với patience, min_delta và checkpoint tốt nhất.
2. Mô tả successive halving qua số cấu hình, ngân sách ban đầu, hệ số giảm \(\eta\), các rung và tiêu chí thăng hạng.
3. Tính số cấu hình còn lại và tổng ngân sách trong một lịch successive halving cụ thể.
4. Chọn đơn vị tài nguyên phù hợp: epoch, optimizer step, số mẫu/token đã xử lý, FLOPs hoặc wall-clock time.
5. Nhận diện nguy cơ loại nhầm cấu hình học chậm, validation nhiễu, khác biệt seed, batch size và chi phí mỗi bước.
6. Triển khai early stopping trong PyTorch và mô tả bộ điều phối successive halving có khả năng tiếp tục từ checkpoint.
7. Thiết kế quy trình tìm kiếm công bằng, dùng validation để chọn cấu hình và chỉ dùng test sau khi đã chốt lựa chọn.

## 2. Bài toán tìm kiếm cấu hình

Một cấu hình huấn luyện có thể được mô tả:

\[
\lambda=(\text{architecture},\text{learning rate},\text{batch size},
\text{weight decay},\text{dropout},\text{augmentation},\ldots).
\]

Với mỗi \(\lambda\), mô hình được huấn luyện theo ngân sách \(r\), rồi đánh giá bằng metric validation \(m(\lambda,r)\). Mục tiêu là tìm cấu hình có chất lượng tốt trong giới hạn tài nguyên:

\[
\lambda^*=\arg\max_{\lambda\in\Lambda}
m_{\mathrm{val}}(\lambda,r_{\max})
\]

hoặc tối thiểu hóa validation loss nếu metric cần tối thiểu. Trong thực tế, không thể huấn luyện mọi cấu hình đến \(r_{\max}\) khi \(|\Lambda|\) lớn; đây là lý do dùng các chiến lược dừng và phân bổ ngân sách.

### 2.1. Phân biệt ba tập dữ liệu

- **Train:** dùng tính gradient và cập nhật tham số.
- **Validation:** dùng so sánh cấu hình, chọn checkpoint, điều chỉnh learning rate/patience và quyết định thăng hạng.
- **Test:** dùng đánh giá cuối sau khi đã chốt quy trình và cấu hình.

Không dùng test loss để early stop, không dùng test metric để quyết định cấu hình nào được successive halving giữ lại. Nếu liên tục nhìn test rồi sửa search space, test đã trở thành một phần của quá trình lựa chọn và không còn là đánh giá độc lập.

### 2.2. Cần xác định metric trước khi chạy

| Mục tiêu | Ví dụ metric | Hướng tối ưu |
| --- | --- | --- |
| Phân loại cân bằng | Accuracy | Maximize |
| Phân loại mất cân bằng | Macro-F1, balanced accuracy, AUPRC | Maximize |
| Segmentation | Dice, mIoU | Maximize |
| Nhận dạng tiếng nói | WER/CER | Minimize |
| Dự báo chuỗi | MAE/RMSE theo horizon | Minimize |
| Retrieval/ranking | Recall@K, MRR, NDCG@K | Maximize |
| Đồ thị | Node/graph F1, link prediction AP | Tùy metric, thường maximize |

Metric phải có định nghĩa và giao thức cố định: cách xử lý lớp hiếm, threshold, padding, query không có positive, mức relevance, horizon và cách gộp theo mẫu/nhóm. Nếu mỗi cấu hình được chấm bằng một biến thể metric khác nhau, việc xếp hạng không còn công bằng.

## 3. Early stopping: dừng một lần huấn luyện đúng thời điểm

### 3.1. Nguyên lý

Trong quá trình train, đánh giá metric validation định kỳ. Lưu checkpoint khi metric cải thiện; nếu qua một số lần đánh giá liên tiếp không có cải thiện đủ lớn, dừng run.

Với validation loss cần **minimize**, một giá trị mới được xem là cải thiện khi:

\[
L_{\mathrm{val}}^{(t)} < L_{\mathrm{best}}-\delta,
\]

trong đó \(\delta=\text{min\_delta}\ge0\). Với metric cần **maximize** như F1, điều kiện là:

\[
M_{\mathrm{val}}^{(t)} > M_{\mathrm{best}}+\delta.
\]

Nếu không có cải thiện trong \(p\) lần đánh giá liên tiếp (patience = p), thuật toán dừng. Patience đếm **lần kiểm tra validation**, không mặc định là epoch: nếu validation chạy mỗi 2 epoch, patience 5 tương ứng 10 epoch không cải thiện.

### 3.2. Best checkpoint và last checkpoint

Hai trạng thái cần phân biệt:

- **Best checkpoint:** trọng số ở lần validation đạt metric tốt nhất; thường dùng đánh giá cuối và suy luận.
- **Last checkpoint:** trạng thái mới nhất của run; có thể dùng để tiếp tục huấn luyện hoặc kiểm tra sự cố.

Khi early stopping kích hoạt ở epoch 30 nhưng validation tốt nhất ở epoch 22, mô hình cuối cùng dùng để đánh giá thường phải **khôi phục checkpoint epoch 22**. Nếu chỉ lưu trọng số epoch 30, ta đã đánh mất trạng thái tốt nhất theo tiêu chí chọn.

Để tiếp tục huấn luyện chính xác từ last checkpoint, cần thêm optimizer state, scheduler state, AMP scaler, RNG, epoch/step và sampler state khi phù hợp; chỉ lưu model weights không bảo toàn đầy đủ quỹ đạo tối ưu.

### 3.3. Chọn patience và min_delta

Không có một cặp tham số phù hợp cho mọi bài toán. Một số nguyên tắc:

- Patience quá nhỏ có thể dừng trước khi learning rate schedule giảm hoặc trước khi mô hình thoát plateau ngắn.
- Patience quá lớn làm giảm lợi ích tiết kiệm tài nguyên và có thể tiếp tục overfit.
- Min_delta quá nhỏ khiến nhiễu validation được coi là cải thiện; quá lớn bỏ qua những tiến bộ nhỏ nhưng ổn định.
- Nếu validation metric có độ nhiễu cao, nên đánh giá trên đủ mẫu, theo dõi moving trend nhưng vẫn lưu metric gốc.
- Khi dùng scheduler ReduceLROnPlateau, early stopping thường cần kiên nhẫn đủ lâu để mô hình có cơ hội cải thiện sau khi LR giảm.

Nên quy định rõ số lần validation, tần suất đánh giá, metric chính, chiều tối ưu và cách xử lý NaN/Inf trước khi chạy.

### 3.4. Early stopping là một dạng điều chuẩn

Dừng sớm có thể hạn chế việc mô hình tiếp tục khớp các chi tiết riêng của train sau khi validation đã đạt đỉnh. Tuy nhiên, đây là một lựa chọn dựa trên validation, không phải bảo đảm chống overfitting:

- Validation có thể nhỏ hoặc không đại diện cho triển khai.
- Nhiều lần thử cấu hình có thể khiến người nghiên cứu overfit vào validation.
- Mô hình học chậm có thể cần nhiều bước hơn để đạt chất lượng tốt.
- Nếu metric không ổn định, thời điểm dừng có thể phụ thuộc seed.

Vì vậy, early stopping nên đi cùng split đúng, regularization hợp lý, nhiều seed và đánh giá cuối trên test độc lập.

## 4. Triển khai early stopping bằng PyTorch

Lớp dưới đây hỗ trợ metric cần minimize hoặc maximize, có patience, min_delta và lưu **best model weights** trên CPU. Nếu metric không hữu hạn, ví dụ sẽ báo lỗi để người huấn luyện kiểm tra thay vì coi NaN là một lần đánh giá bình thường.

~~~python
import math


class EarlyStopping:
    def __init__(self, patience=8, min_delta=0.0, mode="min"):
        if patience < 1:
            raise ValueError("patience must be >= 1")
        if min_delta < 0:
            raise ValueError("min_delta must be >= 0")
        if mode not in ("min", "max"):
            raise ValueError("mode must be 'min' or 'max'")

        self.patience = patience
        self.min_delta = min_delta
        self.mode = mode
        self.best_value = None
        self.best_epoch = None
        self.bad_checks = 0
        self.best_state = None

    def update(self, value, model, epoch):
        value = float(value)
        if not math.isfinite(value):
            raise FloatingPointError(
                f"Validation metric is not finite: {value}"
            )

        if self.best_value is None:
            improved = True
        elif self.mode == "min":
            improved = value < self.best_value - self.min_delta
        else:
            improved = value > self.best_value + self.min_delta

        if improved:
            self.best_value = value
            self.best_epoch = epoch
            self.bad_checks = 0
            self.best_state = {
                name: tensor.detach().cpu().clone()
                for name, tensor in model.state_dict().items()
            }
        else:
            self.bad_checks += 1

        should_stop = self.bad_checks >= self.patience
        return improved, should_stop

    def restore_best(self, model):
        if self.best_state is None:
            raise RuntimeError("No best checkpoint has been recorded")
        model.load_state_dict(self.best_state)
~~~

Ví dụ tích hợp với vòng huấn luyện:

~~~python
stopper = EarlyStopping(
    patience=8,
    min_delta=1e-4,
    mode="min",  # validation loss
)

for epoch in range(1, max_epochs + 1):
    train_one_epoch(model, train_loader, optimizer, criterion, device)

    val_loss = evaluate_loss(
        model, validation_loader, criterion, device
    )

    improved, should_stop = stopper.update(
        val_loss, model, epoch
    )

    print({
        "epoch": epoch,
        "val_loss": val_loss,
        "best_val_loss": stopper.best_value,
        "best_epoch": stopper.best_epoch,
        "improved": improved,
        "bad_checks": stopper.bad_checks,
    })

    if should_stop:
        print("Early stopping triggered")
        break

stopper.restore_best(model)
~~~

Các hàm train_one_epoch và evaluate_loss là một phần của pipeline huấn luyện. Hàm đánh giá phải đặt model.eval() và dùng torch.no_grad(); validation preprocessing phải cố định. Ví dụ lưu state dict để khôi phục mô hình tốt nhất, chưa lưu optimizer/scheduler/RNG để resume.

Nếu metric cần maximize, ví dụ dùng mode="max" với validation macro-F1. Không đổi mode chỉ để làm cho con số có vẻ cải thiện; phải xác định chiều tối ưu theo metric.

## 5. Successive halving: nhiều cấu hình, ngân sách tăng dần

### 5.1. Ý tưởng

Giả sử có \(n_0\) cấu hình ứng viên. Thay vì huấn luyện tất cả đến ngân sách lớn nhất:

1. Cho mọi cấu hình một ngân sách nhỏ \(r_0\).
2. Đánh giá cùng metric validation tại mức ngân sách đó.
3. Giữ lại khoảng \(1/\eta\) cấu hình tốt nhất, loại phần còn lại.
4. Tăng ngân sách của cấu hình được giữ lên khoảng \(\eta\) lần.
5. Lặp lại cho tới ngân sách tối đa.

Trong đó \(\eta>1\) là **reduction factor**. \(\eta=3\) có nghĩa sau mỗi rung, thường chỉ giữ khoảng một phần ba số cấu hình. Rung là một mức ngân sách tại đó các trial được đánh giá và xếp hạng.

### 5.2. Công thức số cấu hình và ngân sách

Với các rung có ngân sách hình học:

\[
r_j=\min(r_{\max},r_0\eta^j),
\]

và số cấu hình còn lại xấp xỉ:

\[
n_j\approx\left\lceil\frac{n_0}{\eta^j}\right\rceil.
\]

Tại rung j, mọi cấu hình đang hoạt động phải được đánh giá ở **cùng mức ngân sách tích lũy** \(r_j\), rồi xếp hạng theo cùng tiêu chí validation. Quy tắc làm tròn (floor/ceil) cần được xác định trong implementation; số cấu hình thực tế có thể khác công thức xấp xỉ.

### 5.3. Ví dụ: 81 cấu hình, eta = 3

Chọn \(r_0=1\) epoch và \(r_{\max}=27\) epoch:

| Rung | Ngân sách tích lũy mỗi cấu hình | Số cấu hình trước đánh giá | Số cấu hình được giữ (xấp xỉ) |
| --- | ---: | ---: | ---: |
| 0 | 1 epoch | 81 | 27 |
| 1 | 3 epoch | 27 | 9 |
| 2 | 9 epoch | 9 | 3 |
| 3 | 27 epoch | 3 | 1 |

~~~mermaid
flowchart TD
    A["81 cấu hình × 1 epoch"] --> B["Giữ 27 cấu hình tốt nhất"]
    B --> C["27 cấu hình × 3 epoch"]
    C --> D["Giữ 9 cấu hình"]
    D --> E["9 cấu hình × 9 epoch"]
    E --> F["Giữ 3 cấu hình"]
    F --> G["3 cấu hình × 27 epoch"]
    G --> H["Chọn cấu hình tốt nhất"]
~~~

Nếu tiếp tục từ checkpoint ở mỗi rung, ngân sách bổ sung là:

- Rung đầu: \(81\times1=81\) epoch-cấu-hình.
- Rung tiếp: \(27\times(3-1)=54\).
- Rung tiếp: \(9\times(9-3)=54\).
- Rung cuối: \(3\times(27-9)=54\).

Tổng khoảng \(81+54+54+54=243\) epoch-cấu-hình. Nếu huấn luyện toàn bộ 81 cấu hình tới 27 epoch, chi phí là \(81\times27=2187\) epoch-cấu-hình. Trong ví dụ lý tưởng, successive halving dùng khoảng \(243/2187=11{,}1\%\) lượng tài nguyên huấn luyện đó, chưa tính overhead khởi tạo, validation, checkpoint và lập chỉ mục.

Con số này giả định có thể **tiếp tục đúng trạng thái** giữa các rung và mỗi epoch của các cấu hình có chi phí tương đương. Nó không phải mức tiết kiệm được bảo đảm trong mọi hệ thống.

### 5.4. Vì sao phải resume trial khi được thăng hạng?

Khi một cấu hình được giữ lại ở rung 1 sau 3 epoch, rung kế tiếp nên huấn luyện **thêm 6 epoch** để đạt tổng 9, tiếp tục từ checkpoint rung trước. Nếu khởi tạo lại từ đầu ở mỗi rung, ta lãng phí các epoch đã chạy và thay đổi ngẫu nhiên của trial; khi đó phép so sánh giữa cấu hình được thăng hạng và kết quả cũ có thể không còn nhất quán.

Checkpoint của trial cần lưu ít nhất:

- model weights;
- optimizer state và scheduler state;
- epoch/step, samples/tokens seen;
- AMP scaler nếu có;
- RNG state của Python, NumPy, PyTorch/CUDA và sampler khi cần;
- cấu hình, seed, version dữ liệu và metric rung gần nhất.

Nếu muốn mỗi rung dùng một seed mới hoặc trung bình nhiều seed, phải định nghĩa đó là **một giao thức khác** và cấp ngân sách tương ứng; không âm thầm đổi seed giữa các rung.

## 6. Chọn resource và reduction factor

### 6.1. Resource không phải lúc nào cũng là epoch

| Resource | Khi hữu ích | Hạn chế |
| --- | --- | --- |
| Epoch | Dataset và batch size cố định, mỗi epoch có ý nghĩa tương đương | Chi phí khác khi model/batch/sequence length thay đổi |
| Optimizer steps | So số lần cập nhật tham số | Mỗi step có thể xử lý số mẫu khác nhau |
| Samples/tokens seen | So lượng dữ liệu mô hình đã tiếp xúc | Chi phí tính toán trên mỗi mẫu/token có thể khác |
| FLOPs hoặc compute budget | So chi phí tính toán gần với mục tiêu | Ước lượng và đo không đơn giản; FLOPs không luôn phản ánh latency |
| Wall-clock time | Có giới hạn thời gian triển khai/thí nghiệm | Phụ thuộc phần cứng, tải máy, I/O và hiệu suất implementation |

Nếu tìm cả batch_size, epoch không còn cùng lượng cập nhật hoặc số mẫu đã xem. Nếu tìm kiến trúc nhỏ và lớn, một epoch của mạng lớn có thể tốn nhiều thời gian hơn. Vì vậy phải chọn resource phù hợp với câu hỏi nghiên cứu: **hiệu quả theo số dữ liệu**, **theo số cập nhật**, hay **theo thời gian/chi phí**.

### 6.2. Chọn eta

- **Eta lớn** (ví dụ 4 hoặc 5): loại nhiều cấu hình mỗi rung, tiết kiệm chi phí nhưng rủi ro loại nhầm cấu hình tiềm năng cao.
- **Eta nhỏ** (ví dụ 2 hoặc 3): sàng lọc từ từ, nhiều cấu hình được quan sát ở các mức ngân sách, nhưng chi phí và số rung có thể tăng.
- Rung đầu quá thấp có thể không đủ để các cấu hình phân biệt; rung cuối có thể chỉ còn một vài ứng viên và nhạy với seed.

Nên chọn min_resource, max_resource, eta theo kinh nghiệm pilot, độ dài warmup và ngân sách. Không có một eta tối ưu chung cho mọi bài toán.

## 7. Kết hợp early stopping và successive halving

Hai kỹ thuật làm việc ở hai cấp độ khác nhau:

| Kỹ thuật | Đơn vị quyết định | Câu hỏi |
| --- | --- | --- |
| Early stopping | Một trial/cấu hình | Trial này có còn cải thiện trên validation không? |
| Successive halving | Nhóm trial | Cấu hình nào xứng đáng nhận thêm ngân sách so với các cấu hình khác? |

Một quy trình kết hợp hợp lý:

1. **Successive halving** đặt các mốc ngân sách chung và quyết định thăng hạng.
2. Trong mỗi trial, có thể dùng **early stopping cục bộ** sau một số lần đánh giá, nhưng không nên dừng trước khi trial đạt min_resource tối thiểu cần thiết để so sánh.
3. Ở rung cuối hoặc giai đoạn xác nhận, dùng early stopping với patience đủ lớn để chọn checkpoint tốt nhất.
4. Chạy lại các ứng viên hàng đầu trên nhiều seed hoặc split để kiểm tra độ ổn định.
5. Chốt cấu hình và đánh giá test theo protocol đã định.

Nếu early stopping cục bộ dừng trial trước khi tới rung, cần định nghĩa rõ cách xử lý: loại trial, giữ metric/checkpoint cuối, hay đánh dấu thất bại. Không xếp hạng một trial đã dừng ở 2 epoch cạnh trial đã chạy 9 epoch như thể hai trial có cùng resource.

### 7.1. Cẩn thận với cấu hình học chậm

Một cấu hình có learning rate thấp hoặc warmup dài có thể trông kém ở rung đầu nhưng tốt hơn sau nhiều epoch. Nếu successive halving loại nó quá sớm, kết quả tìm kiếm bị thiên lệch về **cấu hình học nhanh lúc đầu**, không nhất thiết là cấu hình tốt nhất ở ngân sách lớn.

Giải pháp:

- Đặt min_resource đủ lớn để vượt warmup và giai đoạn khởi động.
- Dùng learning-rate schedule tương thích với budget; tránh mỗi rung vô tình dừng ngay trong warmup.
- Theo dõi learning curve ở nhiều seed trong pilot.
- Nếu metric sớm không dự đoán tốt metric cuối, giảm eta hoặc dùng Hyperband/ASHA với nhiều mức khởi đầu.
- Dành giai đoạn xác nhận cho các cấu hình gần nhau thay vì tin tuyệt đối vào thứ hạng rung sớm.

## 8. Nhiễu validation và nguy cơ chọn nhầm

### 8.1. Metric validation có thể không ổn định

Các nguyên nhân:

- Validation set nhỏ hoặc thiếu lớp hiếm.
- Metric tính theo nhóm có ít quan sát.
- Một số seed tạo ra learning curve khác nhau.
- Augmentation ngẫu nhiên hoặc evaluation không cố định.
- Validation distribution khác train hoặc thay đổi theo thời gian.

Nếu hai cấu hình có validation F1 lần lượt 0,812 và 0,815 trên một tập nhỏ, chênh lệch có thể chỉ do nhiễu mẫu. Successive halving có thể loại cấu hình tốt chỉ vì sai khác ngẫu nhiên ở rung đầu.

### 8.2. Các cách tăng độ tin cậy

- Dùng validation đủ lớn và có split theo group/time đúng nhiệm vụ.
- Đánh giá xác định (không random augmentation) hoặc cố định seed nếu phép đo có ngẫu nhiên.
- Khi cần, dùng nhiều seed và xếp hạng theo trung bình hoặc một tiêu chí ổn định được định trước.
- Lưu metric gốc, không chỉ lưu thứ hạng hoặc moving average.
- Với nhiều cấu hình gần nhau, có thể tăng số lần đánh giá/seed trước khi loại.
- Không dùng test để phá hòa giữa hai cấu hình.

Dùng nhiều seed ngay từ rung đầu tăng chi phí. Một chiến lược thực tế là sàng lọc bằng một seed cố định, rồi **xác nhận top-k bằng nhiều seed** ở ngân sách lớn hơn; phải ghi rõ đây là thiết kế hai giai đoạn và không so trực tiếp độ tin cậy của các giai đoạn như nhau.

## 9. Successive halving, Hyperband và ASHA

### 9.1. Successive halving (SH)

SH dùng một nhóm cấu hình ban đầu và một ngân sách nhỏ, sau đó lặp lại việc giữ top fraction và tăng resource. Nó dễ hiểu, dễ kiểm soát nhưng dạng đồng bộ phải chờ **tất cả trial trong rung** hoàn thành trước khi xếp hạng.

### 9.2. Hyperband

Hyperband chạy nhiều **bracket** successive halving với các mức ngân sách khởi đầu và số cấu hình ban đầu khác nhau. Một bracket có thể thử rất nhiều cấu hình ở resource rất nhỏ; bracket khác thử ít cấu hình hơn nhưng cấp resource ban đầu lớn hơn. Mục đích là giảm phụ thuộc vào việc chọn duy nhất một min_resource hoặc một phân bổ giữa **độ rộng tìm kiếm** và **độ sâu huấn luyện**.

Hyperband vẫn dùng ý tưởng successive halving trong từng bracket; nó không phải một loss hay optimizer mới.

### 9.3. ASHA

ASHA (Asynchronous Successive Halving Algorithm) giảm thời gian chờ bằng cách cho trial hoàn thành rung có thể được thăng hạng mà không cần mọi trial khác cùng rung kết thúc. Điều này hữu ích khi nhiều worker/GPU có tốc độ khác nhau hoặc trial có thời gian chạy không đồng đều.

Đổi lại, thứ tự hoàn thành có thể ảnh hưởng thời điểm thăng hạng; cần log rõ rung, resource và quyết định promotion. ASHA không làm biến mất các rủi ro về validation noise, slow starters hay resource không công bằng.

| Phương pháp | Điểm chính | Phù hợp khi |
| --- | --- | --- |
| Early stopping | Dừng một trial theo tiến triển validation | Một cấu hình có learning curve và cần chọn checkpoint |
| Successive halving | Sàng lọc đồng bộ theo các rung | Có nhiều cấu hình và resource chuẩn hóa được |
| Hyperband | Nhiều bracket SH với ngân sách khởi đầu khác nhau | Chưa chắc mức resource ban đầu hợp lý |
| ASHA | SH bất đồng bộ, giảm barrier | Nhiều worker và thời gian trial không đồng đều |

## 10. Quy trình thiết kế tìm kiếm cấu hình

### 10.1. Xác định search space có chủ đích

Ví dụ các tham số:

| Nhóm | Tham số | Cách chọn thường gặp |
| --- | --- | --- |
| Optimizer | learning rate | Log-uniform trong khoảng có cơ sở |
| Regularization | weight decay, dropout | Khoảng tuyến tính/log tùy thang |
| Kiến trúc | hidden width, số tầng, attention heads | Tập giá trị rời rạc hợp lệ |
| Dữ liệu | augmentation strength, crop scale | Khoảng có bảo toàn nhãn |
| Huấn luyện | batch size, warmup steps | Giá trị phù hợp bộ nhớ và schedule |

Không đưa các cấu hình không hợp lệ vào search space (ví dụ embedding dimension không chia hết số attention heads). Ghi seed, data split, preprocessing và metric cố định cho mọi trial.

### 10.2. Quy trình từng bước

1. **Pilot:** chạy một số cấu hình nhỏ để ước lượng thời gian, learning curve, mức nhiễu validation và resource tối thiểu.
2. **Định nghĩa resource:** chọn epoch/steps/samples/tokens/FLOPs/time; quy định ngân sách tối thiểu và tối đa.
3. **Tạo candidate:** dùng random search hoặc một chiến lược lấy mẫu có kiểm soát để tạo nhiều cấu hình đa dạng.
4. **Chạy rung đầu:** mỗi cấu hình nhận cùng resource và được đánh giá bằng cùng metric validation.
5. **Promotion:** giữ top \(1/\eta\) theo quy tắc định trước; lưu checkpoint và toàn bộ trạng thái cần resume.
6. **Tiếp tục:** tăng resource cho trial được giữ; không khởi tạo lại nếu mục tiêu là tiếp tục cùng run.
7. **Xác nhận top-k:** chạy nhiều seed, kiểm tra learning curve và metric theo nhóm.
8. **Chốt cấu hình:** chọn theo validation và mục tiêu chi phí/hiệu năng đã định.
9. **Đánh giá test:** chỉ thực hiện sau khi search và lựa chọn hoàn tất; báo cáo theo protocol cố định.
10. **Lưu hồ sơ:** search space, rung, eta, resource, trial bị dừng/thăng hạng, checkpoint, seed và thời gian.

### 10.3. Pseudocode điều phối successive halving

Đoạn dưới đây mô tả logic; advance_trial phải **resume checkpoint** và huấn luyện thêm cho tới resource tích lũy mục tiêu. Đây là pseudocode, không phải API của một thư viện cụ thể.

~~~python
def successive_halving(
    configurations,
    min_resource,
    max_resource,
    eta,
    advance_trial,
    validation_score,
    mode="max",
):
    if not configurations:
        raise ValueError("configurations must not be empty")
    if eta <= 1 or mode not in ("min", "max"):
        raise ValueError("eta must be > 1 and mode must be 'min' or 'max'")
    active = [create_trial(config) for config in configurations]
    resource = min_resource

    while True:
        results = []

        for trial in active:
            # Tiếp tục từ checkpoint hiện tại đến resource tích lũy.
            advance_trial(trial, target_resource=resource)
            score = validation_score(trial)
            results.append((score, trial))

        # Sắp theo chiều tối ưu của metric đã chọn.
        results.sort(key=lambda item: item[0], reverse=(mode == "max"))

        if resource >= max_resource:
            return results[0][1]

        keep_count = max(1, len(active) // eta)
        active = [trial for _, trial in results[:keep_count]]
        resource = min(max_resource, resource * eta)
~~~

Trong implementation thật, cần bổ sung:

- hướng tối ưu metric (min/max), xử lý ties và metric không hữu hạn;
- quy tắc làm tròn số trial giữ lại;
- trial thất bại/timeout và giới hạn tài nguyên;
- lưu metadata, checkpoint, RNG và trạng thái scheduler;
- kiểm tra tất cả trial trong rung thực sự đạt cùng resource trước khi xếp hạng;
- resume sau khi job bị gián đoạn và bảo đảm không ghi đè artifact của trial khác.

Pseudocode giữ active trial cùng state; không tạo một model mới ở mỗi rung. Nếu advance_trial khởi tạo lại model thay vì resume, thuật toán không còn thực hiện cùng giao thức ngân sách tích lũy đã mô tả.

## 11. Ví dụ ngân sách và cách diễn giải

Giả sử có 27 cấu hình, \(\eta=3\), resource ban đầu 2 epoch và tối đa 54 epoch. Các rung:

| Rung | Resource tích lũy | Trial đang chạy | Trial giữ lại |
| --- | ---: | ---: | ---: |
| 0 | 2 epoch | 27 | 9 |
| 1 | 6 epoch | 9 | 3 |
| 2 | 18 epoch | 3 | 1 |
| 3 | 54 epoch | 1 | 1 (đích) |

Với checkpoint continuation, ngân sách tính theo epoch-cấu-hình:

\[
27(2)+9(6-2)+3(18-6)+1(54-18)
=54+36+36+36=162.
\]

Nếu huấn luyện toàn bộ 27 cấu hình tới 54 epoch, ngân sách là:

\[
27\times54=1458.
\]

Tỷ lệ ngân sách lý tưởng là \(162/1458\approx11{,}1\%\). Tính toán này **không bao gồm** validation, khởi tạo, checkpoint I/O, thời gian chạy cấu hình lớn hơn và chi phí điều phối. Nó cũng giả định resource là epoch tương đương và các trial được resume đúng.

**Diễn giải:** SH tiết kiệm bằng cách không cấp ngân sách lớn cho mọi ứng viên. Nó không đảm bảo tìm được cấu hình tốt nhất trong toàn search space; nếu cấu hình tốt học chậm và bị loại ở rung đầu, kết quả cuối có thể kém hơn tìm kiếm đầy đủ.

## 12. Các bẫy thực nghiệm và cách xử lý

| Bẫy | Hậu quả | Cách giảm rủi ro |
| --- | --- | --- |
| Rung đầu quá ngắn | Loại nhầm cấu hình cần warmup/học chậm | Pilot và đặt min_resource đủ lớn |
| Validation quá nhỏ/nhiễu | Thứ hạng rung thay đổi do may rủi | Validation đủ lớn, nhiều seed ở top-k |
| Epoch không công bằng | Cấu hình batch/model khác nhau nhận resource khác về bản chất | Dùng steps/samples/tokens/compute/time phù hợp |
| Không resume checkpoint | Lãng phí huấn luyện và thay đổi quỹ đạo trial | Lưu model, optimizer, scheduler, RNG và sampler |
| Scheduler bị reset ở mỗi rung | Learning rate schedule không còn như thiết kế | Lưu/khôi phục scheduler state, định nghĩa lịch theo tổng budget |
| Dùng test để thăng hạng | Rò rỉ vào quá trình lựa chọn | Chỉ dùng validation; test cuối cùng |
| Search space quá rộng/không hợp lý | Tốn ngân sách cho cấu hình vô ích | Dùng prior/domain knowledge và pilot |
| Chọn cấu hình theo một seed | Winner's curse, kết quả không ổn định | Xác nhận nhiều seed/split |
| Early stopping trước min_resource | Trial có resource thấp bị so với trial chạy đủ | Không cho dừng trước mức tối thiểu hoặc đánh dấu rõ |
| Cấu hình có chi phí bước khác nhau | SH có thể ưu tiên mô hình nhanh theo epoch | Chọn resource phù hợp mục tiêu và báo wall-clock |
| Nhiều lần tuning cùng validation | Overfit vào validation | Giữ test độc lập; báo số trial và quy trình chọn |

### 12.1. Scheduler và resource phải nhất quán qua rung

Giả sử một trial có tổng budget 27 epoch và dùng cosine decay. Nếu mỗi rung khởi tạo scheduler mới với T_max bằng resource rung thì learning rate schedule thay đổi theo rung; trial được đánh giá ở 3, 9 và 27 epoch có thể đã chạy **ba lịch khác nhau**. Nên định nghĩa lịch theo tổng ngân sách dự kiến, lưu scheduler state và tiếp tục cùng trial, hoặc chủ động thiết kế schedule theo rung và công bố đây là một phần của thuật toán tìm kiếm.

Tương tự, nếu mỗi rung đổi số mẫu mỗi epoch, batch size hoặc augmentation, metric giữa các rung không còn phản ánh cùng quá trình. Mọi thay đổi có chủ đích phải được đưa vào search space và quy tắc resource.

### 12.2. Validation và multiple comparisons

Khi hàng trăm cấu hình đều được chọn theo cùng validation set, cấu hình thắng cuộc có thể thắng một phần do **nhiễu ngẫu nhiên** của validation. Đây là winner's curse. Các bước giảm rủi ro:

- không chọn quá nhiều metric rồi chỉ báo metric tốt nhất;
- khóa metric chính trước tìm kiếm;
- giữ một tập test độc lập;
- xác nhận top-k qua nhiều seed hoặc split;
- nếu có dữ liệu nhóm/thời gian, dùng bootstrap/split ở đúng đơn vị độc lập;
- báo số lượng trial, search space và ngân sách đã sử dụng.

Không thể khẳng định kết quả đã tổng quát hóa chỉ vì early stopping và SH đều dùng validation; chúng vẫn là những quyết định thích nghi với validation.

## 13. Áp dụng theo miền dữ liệu

| Miền | Resource nên cân nhắc | Metric validation | Rủi ro riêng |
| --- | --- | --- | --- |
| Ảnh | Epoch, số ảnh đã xem, FLOPs hoặc thời gian GPU | Accuracy/F1, mAP, Dice/mIoU | Augmentation, resolution, class imbalance, đối tượng nhỏ |
| Âm thanh | Audio seconds, frames/tokens, optimizer steps | WER/CER, event F1 | Độ dài clip, sample rate, speaker split, warmup feature encoder |
| Văn bản | Non-padding tokens, steps, compute | Task F1/EM, validation CE/perplexity | Padding ratio, context length, learning rate warmup |
| Chuỗi thời gian | Số cửa sổ/thời điểm đã xem, forecast steps | MAE/RMSE theo horizon | Time split, seasonality, leakage và drift |
| Đồ thị | Nodes/edges sampled, steps, wall-clock | Node/graph F1, link AP/AUC | Graph size/degree, neighbor sampling, transductive/inductive split |

Với mô hình Transformer, resource theo **non-padding tokens** thường phản ánh lượng dữ liệu hữu ích tốt hơn epoch nếu sequence length biến động; nhưng attention compute còn phụ thuộc chiều dài chuỗi. Với GNN, số graph không phản ánh khối lượng khi kích thước graph khác nhau; nodes/edges sampled hoặc wall-clock có thể thích hợp hơn.

Nếu cấu hình tìm kiếm gồm resolution ảnh, context length hoặc số neighbor của GNN, các giá trị này làm thay đổi chi phí mỗi bước và có thể thay đổi bản chất nhiệm vụ. Cần ghi chúng như tham số cấu hình và chọn resource có ý nghĩa với mục tiêu.

## 14. Báo cáo kết quả tìm kiếm

Một báo cáo nên có ít nhất:

| Nhóm | Trường cần lưu |
| --- | --- |
| Search space | Tên tham số, miền giá trị, cách lấy mẫu và constraint |
| Successive halving | \(\eta\), min/max resource, rung, số trial mỗi rung, quy tắc promotion |
| Trial | Trial ID, config, seed, trạng thái, checkpoint, resource thực tế |
| Metric | Tên, chiều tối ưu, split, thời điểm đánh giá, giá trị gốc |
| Early stopping | Patience, min_delta, tần suất validation, best epoch/step |
| Compute | GPU/CPU, wall-clock, samples/tokens, memory và thời gian validation |
| Xác nhận | Số seed/split ở top-k, mean/SD hoặc khoảng bất định |
| Final evaluation | Cấu hình đã chốt và metric test theo protocol |

Ví dụ bảng giả định:

| Trial | LR | Weight decay | Val macro-F1 tại 2 epoch | Quyết định |
| --- | ---: | ---: | ---: | --- |
| A | 1e-2 | 1e-4 | 0,71 | Giữ |
| B | 1e-4 | 1e-3 | 0,54 | Loại |
| C | 3e-3 | 1e-4 | 0,74 | Giữ |
| D | 1e-3 | 1e-2 | 0,62 | Loại |

Các giá trị trên **chỉ minh họa**. Không kết luận trial B kém ở ngân sách lớn chỉ từ 2 epoch nếu learning curve cho thấy warmup dài; cần min_resource đủ lớn hoặc xác nhận riêng các cấu hình có thể học chậm.

## 15. Bài tập và tự đối chiếu

### 15.1. Đề bài

1. Một early stopper kiểm tra validation loss mỗi epoch, patience=4, min_delta=0,01. Best loss hiện tại là 0,50. Các loss mới lần lượt là 0,495; 0,487; 0,480; 0,476. Lần nào được tính là cải thiện? Khi nào bộ đếm bad checks tăng?
2. Nếu validation được chạy mỗi 3 epoch và patience bằng 5 lần kiểm tra, tối đa cần bao nhiêu epoch liên tiếp không cải thiện trước khi dừng, giả sử lần kiểm tra đầu tiên đã có best?
3. Successive halving bắt đầu với 81 cấu hình, eta=3, resource 1 epoch, tối đa 27 epoch. Liệt kê số cấu hình và resource ở mỗi rung.
4. Với lịch ở câu 3, tính tổng epoch-cấu-hình nếu tiếp tục checkpoint giữa các rung; so với huấn luyện toàn bộ cấu hình tới 27 epoch.
5. Một nhóm tìm cả batch size 32 và 256, nhưng dùng epoch làm resource. Vì sao có thể không công bằng? Nêu hai lựa chọn resource khác và giới hạn của mỗi lựa chọn.
6. Một trial có warmup 10 epoch nhưng successive halving loại sau 2 epoch. Sai lầm thiết kế nào có thể xảy ra? Cách sửa?
7. Vì sao không nên dùng test macro-F1 để xếp hạng trial tại từng rung?
8. Early stopping dừng ở epoch 40 nhưng validation tốt nhất ở epoch 31. Nên dùng checkpoint nào để đánh giá cuối? Cần lưu gì nếu muốn resume từ epoch 40?
9. Hai trial có validation score 0,812 và 0,815 trên 60 mẫu. Có nên promotion chỉ dựa vào thứ hạng đó không? Cần cân nhắc gì?
10. Successive halving đồng bộ có 8 worker nhưng một trial mất gấp 10 lần thời gian các trial khác. Hiện tượng nào xảy ra và phương pháp nào có thể giảm thời gian chờ?
11. Scheduler cosine được khởi tạo lại ở mỗi rung với T_max bằng resource rung. Điều gì thay đổi giữa các trial/rung và tại sao cần ghi rõ?
12. Một trial dừng sớm trước khi đạt resource rung nhưng vẫn được xếp hạng cạnh các trial đã chạy đủ. Điều gì không công bằng?

### 15.2. Tự đối chiếu

1. Với min_delta=0,01, cải thiện phải thấp hơn best ít nhất 0,01. 0,495 không đạt; 0,487 đạt (0,50 − 0,487 = 0,013) và cập nhật best. 0,480 không đạt vì chỉ thấp hơn best mới 0,007 nên bad checks tăng 1; 0,476 đạt vì thấp hơn 0,487 đúng 0,011 và reset bộ đếm.
2. Patience 5 lần kiểm tra tương ứng 5 lần validation không cải thiện; nếu kiểm tra mỗi 3 epoch thì tối đa khoảng **15 epoch** giữa các lần có cải thiện và lần dừng (tùy quy ước bắt đầu đếm ở mốc validation nào).
3. Rung 0: 81 cấu hình × 1 epoch; rung 1: 27 × 3; rung 2: 9 × 9; rung 3: 3 × 27.
4. \(81(1)+27(3-1)+9(9-3)+3(27-9)=81+54+54+54=243\) epoch-cấu-hình. Full search là \(81\times27=2187\); tỷ lệ lý tưởng khoảng 11,1%, chưa tính overhead.
5. Batch 256 xử lý nhiều mẫu mỗi epoch nhưng có ít optimizer steps hơn; chi phí bước cũng khác. Có thể dùng **samples seen** (cân bằng lượng dữ liệu, không cân bằng compute) hoặc **wall-clock/FLOPs** (cân bằng chi phí, nhưng phụ thuộc phần cứng/đo đạc).
6. Min_resource quá thấp, trial chưa qua warmup nên metric sớm không dự báo chất lượng cuối. Tăng min_resource, điều chỉnh schedule/warmup và chạy pilot để xem learning curve.
7. Test là đánh giá cuối độc lập; dùng nó để promotion sẽ biến test thành một phần quá trình tuning, gây optimistic bias. Chỉ dùng validation cho từng rung.
8. Dùng **best checkpoint epoch 31** để đánh giá theo tiêu chí validation. Muốn resume epoch 40 cần model, optimizer, scheduler, epoch/step, RNG, scaler và sampler state khi cần.
9. Chưa nên kết luận chắc. Validation nhỏ tạo metric nhiễu; cần xem số mẫu/nhóm, độ bất định, seed hoặc đánh giá bổ sung trên validation theo protocol đã định, không dùng test để phá hòa.
10. Các worker phải chờ trial chậm nhất hoàn thành rung, tạo **straggler/barrier delay**. ASHA bất đồng bộ có thể cho trial hoàn tất sớm được xét promotion mà không đợi tất cả.
11. Mỗi rung tạo một lịch LR khác nhau; trial có thể bị reset warmup/decay hoặc dùng schedule không tương đương. Nên định nghĩa lịch theo tổng budget, lưu scheduler state và mô tả nếu chủ động đổi schedule theo rung.
12. Trial đã nhận ít resource hơn nên metric có thể chưa phản ánh cùng mức huấn luyện. Phải chờ đạt resource tối thiểu, đánh dấu trial failed/stopped theo quy tắc hoặc so sánh bằng giao thức có điều chỉnh resource được công bố.

## 16. Checklist trước khi chạy early stopping và successive halving

- [ ] Metric validation chính, chiều tối ưu, cách gộp và split đã được định nghĩa trước.
- [ ] Test được giữ độc lập, không dùng cho stopping, promotion hoặc tuning.
- [ ] Early stopping có patience, min_delta, tần suất validation và quy tắc khôi phục best checkpoint.
- [ ] Search space hợp lệ, có prior/domain knowledge và ngân sách pilot.
- [ ] Successive halving có min/max resource, eta, số rung và quy tắc làm tròn/promotion rõ.
- [ ] Resource phản ánh mục tiêu so sánh; nếu batch/model khác nhau, không mặc định epoch là công bằng.
- [ ] Trial được resume đúng checkpoint và giữ trạng thái optimizer/scheduler/RNG cần thiết.
- [ ] Warmup và slow-starting configurations có đủ ngân sách trước khi bị loại.
- [ ] Validation đủ tin cậy; có chiến lược xử lý ties, noise và metric không hữu hạn.
- [ ] Top-k được xác nhận qua nhiều seed/split khi cần.
- [ ] Có log trial, rung, resource, metric, checkpoint, wall-clock và trạng thái.
- [ ] Kết quả cuối được đánh giá trên test sau khi lựa chọn đã chốt, kèm chi phí và giới hạn.

**Kết luận:** Early stopping chọn **khi nào dừng một lần huấn luyện** dựa trên validation; successive halving chọn **cấu hình nào được nhận thêm ngân sách** trong một tập ứng viên. Hai kỹ thuật có thể bổ sung cho nhau nhưng đều phụ thuộc chất lượng validation, định nghĩa resource và tốc độ học ban đầu. Khi checkpoint được tiếp tục đúng cách, rung được so sánh công bằng và test được giữ độc lập, chúng giúp giảm chi phí tìm kiếm mà vẫn duy trì bằng chứng thực nghiệm có thể kiểm tra.
