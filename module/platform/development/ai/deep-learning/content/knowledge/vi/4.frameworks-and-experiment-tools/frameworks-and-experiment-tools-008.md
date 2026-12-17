# Ghi nhận chỉ số, histogram và ảnh mẫu bằng công cụ theo dõi huấn luyện

Huấn luyện mạng nơ-ron không chỉ là chạy vòng lặp tối ưu và nhận một con số accuracy cuối cùng. Trong dự án học sâu, ta thường phải so sánh kiến trúc, cách biểu diễn dữ liệu và phương pháp tối ưu trên **ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị**. Để biết một thử nghiệm tiến triển hay gặp vấn đề, cần ghi lại diễn biến của hàm mất mát, các metric đánh giá, phân phối tham số/gradient và một số ví dụ đầu vào–đầu ra theo thời gian.

Bài học thuộc chương **Công cụ thực hành** của module **AI_DEEP_LEARNING**. Trọng tâm là thiết kế một quy trình ghi nhận thí nghiệm có thể đọc lại, tái lập và so sánh. Ta sẽ dùng **TensorBoard** qua giao diện **PyTorch SummaryWriter** làm ví dụ triển khai hoàn chỉnh; các nguyên tắc về tên metric, trục bước, tập đánh giá và chọn mẫu cũng áp dụng cho những nền tảng theo dõi khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **scalar**, **histogram**, **ảnh mẫu** và metadata của một lần chạy.
2. Thiết kế tên chỉ số, trục thời gian và tần suất ghi phù hợp với bước tối ưu và epoch.
3. Tính đúng loss trung bình, accuracy và metric trên tập validation; tránh so sánh sai mẫu số.
4. Ghi scalar, histogram tham số/gradient và ảnh tensor bằng SummaryWriter.
5. Đọc biểu đồ để phát hiện dấu hiệu overfitting, mất ổn định tối ưu hoặc lỗi dữ liệu.
6. Tổ chức nhiều lần chạy để so sánh kiến trúc, learning rate, seed và các thay đổi thực nghiệm một cách công bằng.

## 1. Vì sao theo dõi huấn luyện là một phần của thực nghiệm?

Giả sử hai mô hình phân loại ảnh có accuracy validation cuối cùng đều đạt 88%. Chỉ một con số này không cho biết:

- Mô hình nào học ổn định hơn, hội tụ nhanh hơn hoặc nhạy cảm với learning rate?
- Train loss có tiếp tục giảm trong khi validation loss tăng hay không?
- Một lớp có gradient gần như bằng 0 trong suốt quá trình huấn luyện?
- Ảnh mẫu có bị chuẩn hóa sai, nhầm nhãn hoặc bị thay đổi khi augmentation?
- Kết quả có được tính trên cùng tập dữ liệu, cùng cách tiền xử lý và cùng định nghĩa metric?

Bảng điều khiển theo dõi thí nghiệm giúp trả lời những câu hỏi đó dựa trên dữ liệu đã ghi, thay vì dựa vào trí nhớ hoặc vài dòng in ra terminal. Một bản ghi hữu ích nên liên kết **kết quả** với **cấu hình** và **bối cảnh tạo ra kết quả**.

| Loại thông tin | Ví dụ | Trả lời câu hỏi |
|---|---|---|
| Scalar (số đơn) | loss, accuracy, F1, learning rate, gradient norm | Kết quả thay đổi thế nào theo bước hoặc epoch? |
| Histogram (phân phối) | trọng số, bias, activation, gradient | Giá trị tập trung ở đâu, có lệch hoặc có ngoại lệ bất thường không? |
| Ảnh mẫu | ảnh đầu vào, ảnh dự đoán, mask phân đoạn, ảnh tái tạo | Mô hình thực sự đang nhìn thấy và tạo ra dữ liệu gì? |
| Metadata | tên kiến trúc, seed, batch size, phiên bản dữ liệu, commit | Có thể tái lập và so sánh các lần chạy hay không? |
| Artifact | checkpoint, báo cáo, cấu hình, bảng dự đoán | Có thể dùng lại mô hình và kiểm tra kết quả chi tiết không? |

Bài này tập trung thực hành ba loại đầu tiên, đồng thời ghi metadata tối thiểu để so sánh.

## 2. Mô hình tổ chức: run, tag và global step

### 2.1. Một lần chạy (run) là gì?

Một **run** là một lần thực hiện cấu hình huấn luyện cụ thể, chẳng hạn:

- Kiến trúc: mô hình tuyến tính, CNN, Transformer hoặc GNN.
- Bộ dữ liệu và cách chia train/validation/test.
- Seed, batch size, optimizer, learning rate, lịch giảm learning rate.
- Phương pháp tiền xử lý, augmentation và định nghĩa loss.

Ngay cả khi hai lần chạy có cùng cấu hình nhưng seed khác nhau, nên ghi chúng thành **hai run riêng** để không trộn đường cong. Đường dẫn log có thể phản ánh nhóm thí nghiệm:

~~~text
runs/
  ai_deep_learning/
    linear_lr1e-2_seed2026_<run-id>/
    linear_lr1e-3_seed2026_<run-id>/
    cnn_lr1e-3_seed2026_<run-id>/
~~~

Tên run cần đủ thông tin để nhận diện, nhưng không cần cố chứa toàn bộ cấu hình. Hãy ghi lại cấu hình chi tiết bên trong run, gồm dữ liệu, phiên bản mã và lựa chọn metric khi triển khai thực tế.

### 2.2. Tag và trục bước

Một **tag** là tên chuỗi số liệu hoặc hình ảnh, ví dụ **train/loss_step**, **train/loss_epoch**, **val/loss_epoch**, **parameters/linear_weight**. Dấu gạch chéo trong tag giúp nhóm nội dung trong nhiều giao diện theo dõi.

**global_step** là vị trí của bản ghi trên trục x. Nó có thể là:

- **Bước cập nhật**: tăng sau mỗi lần optimizer cập nhật tham số.
- **Epoch**: tăng khi hoàn thành một lượt duyệt tập train.
- **Số mẫu hoặc token đã xử lý**: hữu ích khi so sánh cấu hình có batch size hoặc chiều dài chuỗi khác nhau.

Chọn đúng trục cho từng loại biểu đồ và giữ quy ước nhất quán trong các run muốn đối chiếu. Một run có 100 bước/epoch và run khác có 1.000 bước/epoch **không thể diễn giải tốc độ học theo epoch giống như theo số bước**.

| Tag đề xuất | Trục x | Tần suất minh họa | Ý nghĩa |
|---|---|---|---|
| train/loss_step | Bước optimizer | Mỗi 10–100 bước | Theo dõi biến thiên ngắn hạn của loss. |
| train/loss_epoch | Epoch | Mỗi epoch | Tổng hợp kết quả huấn luyện trong epoch. |
| val/loss_epoch | Epoch | Mỗi lần validation | Đánh giá lỗi trên dữ liệu chưa dùng để tối ưu. |
| train/accuracy_epoch | Epoch | Mỗi epoch | Tỷ lệ đúng trên tập train. |
| val/accuracy_epoch | Epoch | Mỗi lần validation | Tỷ lệ đúng trên tập validation. |
| train/grad_norm_l2 | Bước optimizer | Mỗi 10–100 bước | Theo dõi độ lớn gradient. |
| parameters/first_layer_weight | Epoch | Mỗi vài epoch | Xem phân phối trọng số. |
| gradients/first_layer_weight | Epoch | Mỗi vài epoch | Xem phân phối gradient. |
| samples/validation | Epoch hoặc mốc đánh giá | Khi cần | Quan sát mẫu cố định và đầu ra tương ứng. |

Các tần suất chỉ là điểm khởi đầu. Mô hình nhỏ có thể ghi thường xuyên hơn; mô hình lớn và chạy dài phải cân bằng giữa khả năng chẩn đoán với dung lượng, tốc độ và chi phí lưu trữ.

## 3. Ghi scalar: loss, metric, tốc độ học

### 3.1. Loss và metric có mục đích khác nhau

**Loss** là đại lượng được tối ưu theo gradient. **Metric** như accuracy, F1, precision, recall, IoU, WER, MAE hoặc recall@k đo chất lượng theo tiêu chí của nhiệm vụ. Một mô hình có loss giảm chưa chắc metric nhiệm vụ tăng tương ứng.

Ví dụ:

- Phân loại ảnh: cross entropy, accuracy, macro-F1, ma trận nhầm lẫn.
- Nhận dạng âm thanh/giọng nói: loss huấn luyện, word error rate, độ trễ xử lý.
- Văn bản: cross entropy, accuracy trên token hợp lệ, perplexity hoặc recall@k tùy nhiệm vụ.
- Dự báo chuỗi thời gian: MSE/MAE và sai số theo từng khoảng dự báo.
- Phân loại nút đồ thị: loss, accuracy/F1 theo phân hoạch train–validation–test.

Cần nêu rõ metric được tính **trên tập nào**, **trong chế độ nào** (train/eval), **với trọng số/mẫu số nào** và **theo quy ước nào**. Đừng gộp các metric có ý nghĩa khác nhau vào một tag.

### 3.2. Trung bình loss theo số mẫu, không mặc định theo số batch

Với minibatch thứ \(b\), có \(n_b\) mẫu và loss \(L_b\) đã được tính trung bình theo mẫu, loss trung bình của epoch là:

\[
\boxed{\bar L_{\mathrm{epoch}}
=\frac{\sum_{b=1}^{B} n_bL_b}{\sum_{b=1}^{B}n_b}.}
\]

Nếu batch cuối nhỏ hơn, lấy trung bình cộng đơn giản các \(L_b\) sẽ cho nó trọng số ngang với batch lớn. Đối với các loss tính trung bình trên **token hợp lệ**, **pixel hợp lệ** hoặc **cặp mẫu**, mẫu số phải nhất quán với đúng số phần tử tham gia loss; không thể tự động thay bằng số ảnh.

Accuracy phân loại được tính từ **tổng số dự đoán đúng / tổng số mẫu hợp lệ**:

\[
\mathrm{accuracy}
=\frac{\sum_b \mathrm{correct}_b}{\sum_b n_b}.
\]

Không nên lấy trung bình các F1 từng minibatch để kết luận F1 toàn tập: cần tổng hợp các dự đoán/nhãn hoặc đủ số đếm cần thiết rồi mới tính F1.

### 3.3. Tách train và validation

Trong huấn luyện, gọi **model.train()** để dùng hành vi huấn luyện của các lớp như Dropout/BatchNorm. Khi đánh giá, gọi **model.eval()** và thông thường dùng **torch.inference_mode()** hoặc **torch.no_grad()**. Validation không được dùng để cập nhật gradient bằng optimizer.

Một đường **train/loss_epoch** trung bình từ các minibatch trong cả epoch phản ánh nhiều trạng thái tham số khác nhau, trong khi **val/loss_epoch** cuối epoch phản ánh mô hình sau cập nhật của epoch đó. Nếu cần so sánh hai loss tại **đúng một checkpoint**, hãy tính thêm loss của tập train ở chế độ eval tại cùng thời điểm. Điều này đặc biệt quan trọng khi đọc “generalization gap”.

Nếu validation tập trung vào một nhóm đối tượng hoặc thời gian cụ thể, hãy giữ phương pháp chia dữ liệu phù hợp với nhiệm vụ (theo người dùng, thiết bị, thời gian, nhóm liên quan...) để hạn chế rò rỉ giữa các phân hoạch.

## 4. Ghi histogram: nhìn được những gì một scalar che khuất

Một scalar như **gradient norm = 12** chỉ cho biết một đặc trưng tổng hợp. Histogram cho biết **phân phối** hàng nghìn phần tử gradient hoặc tham số tại một thời điểm: giá trị nằm quanh 0 hay dạt sang một bên, có đuôi dài hoặc vài phần tử rất lớn không.

Ví dụ với vector trọng số:

\[
W=(0.01,\;0.02,\;-0.01,\;0.00,\;3.50).
\]

Trung bình có thể không cho thấy rõ rằng một phần tử \(3.50\) khác rất nhiều so với các phần tử còn lại. Histogram giúp nhận ra phần tử nằm ngoài phần lớn phân phối.

### 4.1. Loại histogram hữu ích

| Dữ liệu ghi | Có thể giúp quan sát | Không nên suy ra vội |
|---|---|---|
| Trọng số theo layer | Phân phối dịch chuyển, độ phân tán tăng/giảm, ngoại lệ | Histogram hẹp không tự động chứng minh mô hình học kém. |
| Gradient theo layer | Giá trị gần 0, độ trải rộng, ngoại lệ lớn | Gradient nhỏ không luôn là lỗi; có thể gần điểm tối ưu hoặc do tần suất cập nhật. |
| Activation | Nhiều giá trị bằng 0, biên độ bất thường, thay đổi theo thời gian | Không thể xác định chính xác nguyên nhân chỉ bằng một histogram. |
| Sai số dự đoán | Độ lệch, phân phối sai số theo nhóm dữ liệu | Một histogram gộp không cho thấy sai số của từng nhóm nếu không tách nhóm. |

Histogram nên có **tên layer rõ ràng** và **mốc bước chính xác**. Với mạng rất lớn, không cần ghi histogram của mọi tham số sau từng minibatch; có thể chọn một số lớp đại diện và ghi theo epoch hoặc theo các mốc cố định.

### 4.2. Trọng số, gradient và thời điểm đo

Trong vòng lặp huấn luyện thông thường:

~~~python
optimizer.zero_grad(set_to_none=True)
loss.backward()
# Đây là thời điểm lấy gradient vừa tính.
optimizer.step()
# Đây là thời điểm tham số đã được cập nhật.
~~~

Gradient trong **parameter.grad** sau backward phản ánh những phép tính của batch vừa xử lý. Khi gọi optimizer.step(), trọng số được cập nhật; gradient không mặc nhiên biến mất. Nếu muốn so sánh **gradient trước cập nhật** và **trọng số sau cập nhật**, cần gắn nhãn mốc đo một cách rõ ràng.

Nếu muốn xem thay đổi của gradient theo layer, thường ghi thêm **L2 norm của gradient** để dễ đọc xu hướng và dùng histogram để phân tích phân phối tại những mốc đáng chú ý.

### 4.3. Gradient nhỏ, lớn và bất thường

- Gradient quá nhỏ qua nhiều lớp/step có thể liên quan đến *vanishing gradient*, hàm kích hoạt bão hòa, lựa chọn loss hoặc biểu diễn không phù hợp.
- Một số gradient cực lớn có thể là dấu hiệu mất ổn định hoặc *exploding gradient*.
- NaN/Inf cần được chẩn đoán từ dữ liệu, phép toán, learning rate hoặc độ ổn định số; không nên cố vẽ histogram như thể đó là một phân phối bình thường.

Các dấu hiệu này chỉ là **manh mối**. Hãy xem đồng thời scalar, histogram, kiến trúc và mẫu dự đoán để tránh kết luận sai.

## 5. Ghi ảnh mẫu: quan sát dữ liệu và đầu ra bằng mắt

Ảnh mẫu có thể phát hiện lỗi mà loss không giải thích được, ví dụ:

- Ảnh bị đảo kênh màu hoặc giá trị nằm ngoài dải hiển thị.
- Augmentation làm mất vùng chứa đối tượng, thay vì chỉ tạo biến thể hợp lý.
- Nhãn bị lệch so với ảnh.
- Mask phân đoạn bị lệch kích thước hoặc gán nhầm lớp.
- Mô hình tái tạo ra ảnh quá mờ, bị bão hòa sáng hoặc bỏ sót cấu trúc quan trọng.

### 5.1. Kích thước tensor và dải giá trị

Giao diện ảnh của TensorBoard thường nhận định dạng:

| Dữ liệu | Shape ví dụ | Đối số dataformats |
|---|---|---|
| Một ảnh RGB | \(3\times H\times W\) | CHW |
| Một ảnh xám | \(1\times H\times W\) | CHW |
| Nhiều ảnh RGB | \(N\times3\times H\times W\) | NCHW |
| Một ảnh kiểu HWC | \(H\times W\times3\) | HWC |

Khi log, hãy chọn định dạng trùng thứ tự chiều thực tế. Các ảnh float để hiển thị nên đưa về dải hợp lý, thường **[0, 1]**, hoặc dùng ảnh uint8 trong **[0, 255]**. Những tensor đã chuẩn hóa theo trung bình/độ lệch chuẩn để đưa vào mô hình **không tự động** là ảnh trực quan đúng màu.

Ví dụ một ảnh RGB đã chuẩn hóa theo từng kênh bằng \(\mathbf{z}=(\mathbf{x}-\boldsymbol\mu)/\boldsymbol\sigma\) muốn đưa về không gian hiển thị cần:

\[
\boxed{\mathbf{x}_{\mathrm{display}}
=\operatorname{clip}(\mathbf{z}\odot\boldsymbol\sigma+\boldsymbol\mu,\;0,\;1).}
\]

Chỉ dùng công thức này nếu biết đúng \(\boldsymbol\mu,\boldsymbol\sigma\) đã dùng để chuẩn hóa đầu vào. Không áp một cặp mean/std đoán mò lên tensor hoặc embedding.

### 5.2. Giữ bộ mẫu cố định để so sánh

Khi log ảnh qua nhiều epoch, nên dùng **cùng một tập mẫu validation cố định**:

- Có ví dụ dễ, khó và một số lỗi điển hình.
- Không chọn ảnh chỉ vì mô hình dự đoán tốt.
- Ghi rõ nhãn thật, nhãn dự đoán hoặc phần chú thích tương ứng.
- Với segmentation, đặt ảnh gốc, mask thật và mask dự đoán theo cùng thứ tự; với tái tạo, dùng cùng dải hiển thị.
- Đối với bài toán nhận dạng ảnh, có thể ghi ảnh đã augmentation riêng để quan sát tiền xử lý; không nhầm chúng với các ảnh validation nguyên gốc.

Ảnh mẫu giúp **giải thích** hành vi của mô hình; một số ít ảnh không thay thế việc đánh giá trên tập đầy đủ. Cần hạn chế ghi dữ liệu nhạy cảm hoặc dữ liệu chưa được phép chia sẻ lên nền tảng theo dõi bên ngoài.

### 5.3. Khi dữ liệu gốc không phải ảnh

- **Âm thanh:** ghi spectrogram dưới dạng ảnh để quan sát dải tần, đồng thời ghi loss hoặc WER; nếu công cụ hỗ trợ, có thể ghi âm thanh mẫu với sample rate đúng.
- **Văn bản:** ghi các cặp câu–dự đoán hoặc bản tóm tắt dưới dạng text; ảnh heatmap attention chỉ là phần hỗ trợ diễn giải.
- **Chuỗi thời gian:** ghi đồ thị tín hiệu gốc, mục tiêu và dự báo trên cùng trục thời gian, không đảo thứ tự mẫu.
- **Đồ thị:** trực quan hóa một đồ thị con và dự đoán nút/cạnh với chú thích; cần phân biệt đồ thị dữ liệu với đồ thị tính toán.

Không nên tạo ảnh minh họa hấp dẫn nhưng mất tỷ lệ, đơn vị hoặc trật tự thời gian cần thiết để đánh giá.

## 6. Công cụ ví dụ: TensorBoard và SummaryWriter

**TensorBoard** là một giao diện quan sát thông tin thí nghiệm. Với PyTorch, **torch.utils.tensorboard.SummaryWriter** có thể ghi scalar, histogram, image, text và các loại summary khác thành tệp sự kiện (event files). TensorBoard đọc các tệp này để hiển thị dashboard.

Một số phương thức cơ bản:

| API PyTorch | Dữ liệu đầu vào | Ví dụ tag |
|---|---|---|
| **writer.add_scalar(tag, scalar_value, global_step)** | Một số | train/loss_step |
| **writer.add_histogram(tag, values, global_step)** | Tensor hoặc mảng nhiều phần tử | parameters/conv1_weight |
| **writer.add_image(tag, img_tensor, global_step, dataformats="CHW")** | Một ảnh | images/input_0 |
| **writer.add_images(tag, img_tensor, global_step, dataformats="NCHW")** | Một batch ảnh | images/validation |
| **writer.add_text(tag, text_string, global_step)** | Văn bản hoặc cấu hình | run/config |
| **writer.flush()** | Không cần đầu vào | Đẩy dữ liệu đang đệm ra tệp |
| **writer.close()** | Không cần đầu vào | Hoàn tất ghi và giải phóng tài nguyên |

Có thể cài các gói cần cho ví dụ minh họa trong môi trường Python phù hợp:

~~~bash
pip install torch tensorboard
~~~

Lệnh trên là chỉ dẫn chạy trong môi trường học tập; lựa chọn phiên bản PyTorch cần tương thích phần cứng và môi trường của người học. Ví dụ dưới đây dùng dữ liệu tổng hợp, không cần tải tập dữ liệu thật hoặc cài thêm thư viện xử lý ảnh.

### 6.1. Ví dụ hoàn chỉnh: một mô hình phân loại ảnh xám giả lập

Mục tiêu: huấn luyện một mạng nhỏ phân loại hai kiểu ảnh \(16\times16\) và ghi đầy đủ:

- **Loss từng bước** và **L2 norm gradient**.
- **Loss/accuracy theo epoch** trên train và validation.
- **Histogram trọng số** và **histogram gradient** của lớp tuyến tính đầu tiên.
- **Ảnh validation cố định**, dải hiển thị đúng quy ước.
- **Cấu hình thí nghiệm**, seed và đường dẫn riêng cho run.

Dữ liệu ảnh ở đây được tạo ngẫu nhiên: lớp 1 có vùng trung tâm sáng, lớp 0 có vùng trung tâm tối, cộng nhiễu Gauss. Đây là ví dụ về cách gắn thiết bị theo dõi vào pipeline, **không phải bộ dữ liệu để đánh giá khả năng ứng dụng thực tế**.

~~~python
from datetime import datetime
from pathlib import Path
from uuid import uuid4
import json

import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.tensorboard import SummaryWriter

seed = 2026
torch.manual_seed(seed)
generator = torch.Generator().manual_seed(seed)

config = {
    "model": "mlp_256_32_2",
    "dataset": "synthetic_gray_16x16",
    "seed": seed,
    "batch_size": 16,
    "learning_rate": 0.01,
    "epochs": 5,
}

run_id = f"mlp_seed{seed}_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:6]}"
log_dir = Path("runs") / "ai_deep_learning" / run_id
writer = SummaryWriter(log_dir=str(log_dir))

# Một generator dùng xuyên suốt để tạo train và validation độc lập.
def make_dataset(num_samples, rng):
    labels = torch.randint(0, 2, (num_samples,), generator=rng)
    images = 0.25 * torch.randn(
        num_samples, 1, 16, 16, generator=rng
    )
    signal = (2 * labels.float() - 1).view(-1, 1, 1, 1) * 0.8
    images[:, :, 4:12, 4:12] += signal
    return images, labels

train_x, train_y = make_dataset(128, generator)
val_x, val_y = make_dataset(32, generator)

model = nn.Sequential(
    nn.Flatten(),
    nn.Linear(16 * 16, 32),
    nn.ReLU(),
    nn.Linear(32, 2),
)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=config["learning_rate"],
)

batch_size = config["batch_size"]
global_step = 0

try:
    # Cấu hình giúp phân biệt lần chạy và đối chiếu về sau.
    writer.add_text(
        "run/config",
        json.dumps(config, ensure_ascii=False, indent=2),
        global_step=0,
    )

    # Ảnh mô hình nhận nằm xấp xỉ trong [-1.5, 1.5].
    # Tạo bản hiển thị bằng cùng một phép đổi dải, không sửa val_x.
    preview = ((val_x[:8].clamp(-1.5, 1.5) + 1.5) / 3.0)
    writer.add_images(
        "samples/validation_fixed",
        preview,
        global_step=0,
        dataformats="NCHW",
    )
    writer.add_text(
        "samples/labels",
        f"Nhãn thật của 8 ảnh đầu: {val_y[:8].tolist()}",
        global_step=0,
    )

    for epoch in range(1, config["epochs"] + 1):
        model.train()
        order = torch.randperm(len(train_y), generator=generator)

        loss_weighted_sum = 0.0
        correct_count = 0
        sample_count = 0

        for batch_indices in order.split(batch_size):
            batch_x = train_x[batch_indices]
            batch_y = train_y[batch_indices]

            logits = model(batch_x)
            loss = F.cross_entropy(logits, batch_y)

            optimizer.zero_grad(set_to_none=True)
            loss.backward()

            # Độ lớn L2 của toàn bộ gradient trước optimizer.step().
            grad_norm_sq = sum(
                p.grad.detach().square().sum().item()
                for p in model.parameters()
                if p.grad is not None
            )
            grad_norm = grad_norm_sq ** 0.5

            optimizer.step()
            global_step += 1

            size = batch_y.numel()
            sample_count += size
            loss_weighted_sum += loss.item() * size
            correct_count += (
                (logits.argmax(dim=1) == batch_y).sum().item()
            )

            # Scalar rẻ hơn histogram; vẫn có thể lấy mẫu theo bước.
            if global_step % 2 == 0:
                writer.add_scalar(
                    "train/loss_step",
                    loss.item(),
                    global_step,
                )
                writer.add_scalar(
                    "train/grad_norm_l2",
                    grad_norm,
                    global_step,
                )

        train_loss = loss_weighted_sum / sample_count
        train_accuracy = correct_count / sample_count

        model.eval()
        with torch.inference_mode():
            val_logits = model(val_x)
            val_loss = F.cross_entropy(val_logits, val_y).item()
            val_accuracy = (
                (val_logits.argmax(dim=1) == val_y)
                .float()
                .mean()
                .item()
            )

        # Các scalar theo epoch dùng cùng trục epoch.
        writer.add_scalar("train/loss_epoch", train_loss, epoch)
        writer.add_scalar(
            "train/accuracy_epoch", train_accuracy, epoch
        )
        writer.add_scalar("val/loss_epoch", val_loss, epoch)
        writer.add_scalar(
            "val/accuracy_epoch", val_accuracy, epoch
        )
        writer.add_scalar(
            "train/learning_rate",
            optimizer.param_groups[0]["lr"],
            epoch,
        )

        # Cột trọng số đầu tiên: model[1] là nn.Linear.
        first_linear = model[1]
        writer.add_histogram(
            "parameters/first_linear_weight",
            first_linear.weight.detach().cpu(),
            epoch,
        )

        # Đây là gradient còn lưu từ minibatch cuối của epoch.
        # Vì gradient đã tính ở train mode, không phải từ validation.
        if first_linear.weight.grad is not None:
            writer.add_histogram(
                "gradients/first_linear_weight_last_batch",
                first_linear.weight.grad.detach().cpu(),
                epoch,
            )

        print(
            f"epoch={epoch} step={global_step} "
            f"train_loss={train_loss:.4f} "
            f"val_loss={val_loss:.4f} "
            f"val_acc={val_accuracy:.3f}"
        )

    writer.flush()
    print(f"TensorBoard logs: {log_dir}")
finally:
    writer.close()
~~~

Mỗi run trong ví dụ ghi vào thư mục mới; **global_step** tăng qua các minibatch, còn biểu đồ có hậu tố **_epoch** sử dụng trục epoch \(1,2,\ldots\). Tên histogram **last_batch** nhắc rằng nó chỉ đại diện gradient của batch cuối, không phải phân phối gradient của cả epoch.

Ví dụ chạy trên CPU với dữ liệu giả lập nhỏ để người học dễ kiểm tra. Nếu chuyển sang GPU, việc gọi **.item()** liên tục để log có thể gây đồng bộ CPU/GPU và làm giảm thông lượng. Khi huấn luyện lớn, nên giảm tần suất lấy scalar/gradient về CPU và chọn một số layer đại diện.

### 6.2. Khởi chạy giao diện xem bản ghi

Từ thư mục chứa **runs/**, chạy:

~~~bash
tensorboard --logdir runs/ai_deep_learning --port 6006
~~~

Sau đó mở địa chỉ do TensorBoard hiển thị, thường là:

~~~text
http://localhost:6006/
~~~

Thư mục cha **runs/ai_deep_learning** chứa các run con, vì vậy TensorBoard có thể hiển thị nhiều lần chạy để so sánh. Nếu chạy trong container, máy chủ từ xa hoặc môi trường notebook, cần cấu hình cách mở cổng/đường dẫn theo môi trường đang dùng; **localhost** trên máy người dùng không luôn trỏ đến nơi TensorBoard đang chạy.

Trong dashboard, tìm các nhóm dữ liệu tương ứng:

1. **Scalars:** loss, accuracy, gradient norm và learning rate.
2. **Histograms/Distributions:** phân phối trọng số và gradient theo các mốc epoch.
3. **Images:** tám ảnh validation tổng hợp, hiển thị cùng một tập mẫu ở bước 0.
4. **Text:** cấu hình và nhãn thật của các ảnh mẫu.

Dùng cùng quy ước tag qua các run để việc lọc, bật/tắt run và chồng biểu đồ có ý nghĩa. Tính năng giao diện có thể thay đổi giữa các phiên bản, nhưng dữ liệu cốt lõi của những phương thức ghi trên vẫn là scalar, histogram, image và text.

### 6.3. Ghi một ảnh riêng hoặc ảnh đã khôi phục chuẩn hóa

Khi có tensor ảnh RGB đã chuẩn hóa theo mean/std, có thể ghi lại ở dải [0,1] bằng phép khôi phục:

~~~python
import torch

# image_chw có shape [3, H, W] và đã chuẩn hóa theo mean/std.
# Thay các giá trị bên dưới bằng đúng mean/std của pipeline dữ liệu.
mean = torch.tensor([0.5, 0.5, 0.5]).view(3, 1, 1)
std = torch.tensor([0.2, 0.2, 0.2]).view(3, 1, 1)

display_image = (
    image_chw.detach().cpu() * std + mean
).clamp(0, 1)

writer.add_image(
    "samples/rgb_example",
    display_image,
    global_step=epoch,
    dataformats="CHW",
)
~~~

Đây là **mẫu tích hợp**, giả định **image_chw** và **writer** đã có trong chương trình. Với ảnh grayscale, cần shape **[1, H, W]** và hệ số chuẩn hóa tương ứng. Khi ghi ảnh sau augmentation, hãy ghi rõ ảnh đó thuộc train hay validation và ảnh đã được biến đổi như thế nào.

## 7. Đọc biểu đồ theo câu hỏi thực nghiệm

Dashboard hữu ích nhất khi gắn với một giả thuyết có thể kiểm chứng. Sau đây là một số mẫu quan sát thường gặp.

### 7.1. Train loss giảm, validation loss tăng

**Quan sát:** train/loss_epoch tiếp tục giảm, val/loss_epoch đạt mức thấp nhất rồi tăng trong nhiều lần đánh giá; train accuracy cao hơn đáng kể validation accuracy.

**Khả năng cần kiểm tra:** mô hình đang overfit, dữ liệu train/validation không cùng phân phối, quá ít dữ liệu hoặc augmentation/regularization chưa phù hợp.

**Bước kiểm chứng:** xem epoch có validation loss thấp nhất, so sánh hình mẫu dự đoán sai, kiểm tra cách chia dữ liệu và thử điều chuẩn/early stopping. Không thể kết luận chỉ từ một đoạn đường cong ngắn hoặc một run có seed duy nhất.

### 7.2. Loss đột ngột tăng mạnh, gradient bất thường

**Quan sát:** train loss tăng vọt, grad_norm_l2 tăng mạnh; histogram gradient có đuôi dài hoặc chứa ngoại lệ lớn.

**Khả năng cần kiểm tra:** learning rate cao, đầu vào bất thường, điểm dữ liệu làm loss rất lớn, bất ổn số hoặc gradient exploding.

**Bước kiểm chứng:** xác định minibatch/step gặp sự kiện, kiểm tra tính hữu hạn của loss/gradient, xem learning rate ở thời điểm đó; cân nhắc điều chỉnh optimizer, chuẩn hóa dữ liệu hoặc gradient clipping sau khi xác định nguyên nhân. Với mô hình hỗn hợp độ chính xác, cần xét cả quá trình scale/unscale gradient trước khi log hoặc clipping.

### 7.3. Scalar ổn nhưng ảnh mẫu cho thấy lỗi

**Quan sát:** accuracy trung bình có vẻ tốt, nhưng ảnh trực quan bị đảo màu, mặt nạ lệch kích thước hoặc tất cả mẫu đều đến cùng một lớp dễ.

**Khả năng cần kiểm tra:** lỗi pipeline hiển thị, nhầm thứ tự kênh, vấn đề dữ liệu/nhãn hoặc bộ mẫu chưa đại diện.

**Bước kiểm chứng:** đối chiếu ảnh raw và ảnh sau tiền xử lý, khôi phục chuẩn hóa đúng, kiểm tra nhãn/thứ tự mẫu và xem metric theo từng nhóm hoặc từng lớp. Không tự thay đổi dữ liệu huấn luyện chỉ vì lỗi nằm ở bước hiển thị.

### 7.4. Histogram trọng số hẹp hoặc nhiều gradient bằng 0

**Quan sát:** phân phối weight/gradient gần 0 trong nhiều lớp; loss giảm chậm.

**Khả năng cần kiểm tra:** khởi tạo, vùng bão hòa của activation, learning rate, regularization, chính sách đóng băng tham số hoặc mô hình không nhận đúng đầu vào.

**Bước kiểm chứng:** kiểm tra xem các tham số có **requires_grad=True**, có gradient khác None, có được truyền cho optimizer; quan sát activation và kiểm tra đầu vào. Histogram đơn lẻ chưa đủ để xác định lỗi.

## 8. So sánh thí nghiệm công bằng

Một run có validation accuracy cao hơn không đủ để khẳng định một kiến trúc tốt hơn nếu điều kiện đánh giá khác nhau. Khi so sánh, cần cố định hoặc ghi rõ:

| Thành phần | Ví dụ cần giữ nhất quán |
|---|---|
| Dữ liệu | Phiên bản dữ liệu, train/val/test split, quy tắc loại bỏ mẫu, cách xử lý missing value. |
| Metric | Công thức, mẫu số, xử lý nhãn thiếu, threshold dự đoán, cách gộp theo lớp. |
| Ngân sách tối ưu | Số bước, số token/mẫu đã xem, số epoch, batch size hiệu dụng. |
| Cách đánh giá | Chế độ eval, tiền xử lý validation, cách chọn checkpoint. |
| Ngẫu nhiên | Seed, số lần chạy lặp và độ biến thiên giữa các run. |
| Tài nguyên | Phần cứng, độ chính xác số, thời gian, bộ nhớ nếu hiệu năng là mục tiêu. |

Ví dụ thực nghiệm nhỏ có thể so sánh hai learning rate khác nhau: **1e-2** và **1e-3**, giữ nguyên dữ liệu, mô hình, metric và ngân sách. Ghi hai run riêng; so sánh đường **val/loss_epoch** trên cùng trục epoch, đồng thời ghi **train/learning_rate**, các histogram và chỉ số tổng quan. Nếu batch size khác nhau, cân nhắc thêm số bước hoặc số mẫu đã xử lý làm trục so sánh.

Khi chạy nhiều seed, báo cáo **trung bình và độ phân tán** của metric trên các seed, thay vì chỉ chọn seed tốt nhất. Cần nêu quy tắc chọn checkpoint trước khi nhìn vào kết quả test cuối cùng; không sử dụng test set liên tục để tinh chỉnh thiết kế mô hình.

### 8.1. Một phiếu ghi chú thí nghiệm tối thiểu

Để người khác có thể đọc lại kết quả, phần mô tả của run nên trả lời:

- **Mục tiêu:** ví dụ kiểm tra tác động của learning rate đến tốc độ hội tụ của CNN.
- **Thay đổi:** thông số nào thay đổi, thông số nào giữ cố định.
- **Dữ liệu và chia tập:** nguồn và phiên bản dữ liệu, thời điểm hoặc khóa phân chia.
- **Phép đo:** định nghĩa, đơn vị và tập đánh giá của từng metric.
- **Kết quả và giới hạn:** giá trị tốt nhất theo quy tắc lựa chọn, bước/epoch đạt được, độ biến thiên giữa seed.
- **Bằng chứng:** đường scalar, histogram, một số ảnh mẫu và checkpoint khi cần.

Thông tin này có thể lưu bằng **add_text**, tệp cấu hình, và/hoặc hệ thống quản lý thí nghiệm; mục tiêu là khiến kết luận **đối chiếu được**, không phải chỉ làm dashboard có nhiều hình.

## 9. Chi phí theo dõi và khả năng tái lập

### 9.1. Log phù hợp với nhịp huấn luyện

Ghi dữ liệu cũng tiêu thụ tài nguyên:

- **Scalar:** thường nhẹ, nhưng gọi .item() hoặc chuyển từ GPU sang CPU quá dày có thể tạo nhiều điểm đồng bộ.
- **Histogram:** phải đọc nhiều giá trị và tạo tóm tắt phân phối; chi phí thường cao hơn scalar.
- **Ảnh:** chiếm dung lượng và thời gian mã hóa; nên giới hạn số mẫu, độ phân giải và tần suất.
- **Text và artifact:** hữu ích cho tái lập, nhưng nên chọn nội dung có mục đích rõ ràng.

Ví dụ, một mô hình lớn có thể log scalar mỗi 50 bước, histogram vài lớp đại diện mỗi epoch, ảnh mẫu mỗi 5 epoch hoặc tại một số checkpoint đáng chú ý. Đây là **quy tắc tổ chức gợi ý**, không phải ngưỡng bắt buộc.

Khi log nhiều tiến trình hoặc nhiều GPU, cần tránh mọi tiến trình cùng ghi các tag trùng lặp một cách không có chủ đích. Thường một tiến trình chịu trách nhiệm ghi metric đã được tổng hợp; nếu mỗi tiến trình ghi riêng, hãy đặt nhãn theo rank để đọc đúng ý nghĩa.

### 9.2. Dung lượng, quyền truy cập và dữ liệu cá nhân

Không mặc định mọi ảnh, câu văn, đoạn hội thoại hay clip âm thanh đều được phép tải lên dịch vụ theo dõi từ xa. Với dữ liệu có thể nhận diện người dùng hoặc thuộc tài sản nội bộ, hãy tuân thủ chính sách lưu trữ và phân quyền của dự án. Có thể sử dụng dữ liệu tổng hợp, dữ liệu đã ẩn danh hoặc công cụ lưu cục bộ khi phù hợp.

Bên cạnh log, cần giữ **checkpoint và cấu hình** trong một hệ thống lưu trữ có khả năng truy vết. Log một đường loss đẹp nhưng mất checkpoint/seed/dataset version sẽ khiến việc tái lập hoặc đánh giá lại khó khăn.

### 9.3. Các nền tảng theo dõi phổ biến

| Công cụ | Đặc điểm thường dùng | Điểm cần cân nhắc |
|---|---|---|
| **TensorBoard** | Ghi sự kiện cục bộ, trực quan scalar, histogram, ảnh, text | Cần quản lý thư mục run và metadata theo quy trình dự án. |
| **MLflow Tracking** | Ghi tham số, metric, artifact và tổ chức run/thí nghiệm | Cần cấu hình nơi lưu dữ liệu và tracking server nếu muốn cộng tác tập trung. |
| **Weights & Biases** | Dashboard so sánh run, đồ thị, bảng và quản lý artifact | Cần xét kết nối dịch vụ, quyền truy cập và chính sách dữ liệu. |

Không nhất thiết dùng tất cả. Hãy chọn công cụ phù hợp môi trường và mức độ cộng tác; quan trọng nhất vẫn là **tính đúng đắn của dữ liệu ghi và khả năng đọc lại thí nghiệm**.

## 10. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Dashboard trống | Sai đường dẫn log, chưa ghi event hoặc chưa flush | Xem log_dir trong chương trình, lệnh --logdir, thời điểm flush/close. |
| Hai run bị gộp vào một đường | Cùng log_dir hoặc tên run bị tái sử dụng | Mỗi run có thư mục riêng, metadata rõ ràng. |
| Biểu đồ nhảy lùi trục x | global_step bị reset, trộn epoch với optimizer step | Kiểm tra đơn vị global_step và bộ đếm tăng xuyên suốt. |
| Accuracy train và val không so sánh được | Khác tập/chế độ/thời điểm/checkpoint hoặc cách gộp | Ghi rõ định nghĩa metric và cách tính. |
| Histogram gradient trống | grad=None, chưa backward, tham số đóng băng | Xem requires_grad, optimizer, vị trí gọi backward và zero_grad. |
| Histogram quá chậm hoặc tệp lớn | Ghi toàn bộ tensor lớn quá thường xuyên | Giảm tần suất/layer hoặc lấy mẫu có kiểm soát và ghi rõ phương pháp. |
| Ảnh chỉ thấy trắng/đen hoặc màu lạ | Sai thang giá trị, dataformats hay mean/std | Kiểm tra shape, min/max, dtype, việc khôi phục chuẩn hóa. |
| Ảnh và nhãn không khớp | Shuffle/augmentation nhưng dùng nhãn từ thứ tự cũ | Chọn mẫu cố định, giữ image–label liên kết qua cùng chỉ số. |
| Không nhận ra kết quả tốt nhất | Chỉ theo dõi train loss hoặc không ghi mốc checkpoint | Ghi val metric, quy tắc chọn checkpoint và tham số tương ứng. |
| Run tái lập cho kết quả rất khác | Seed hoặc các nguồn không quyết định chưa được kiểm soát | Ghi seed, môi trường, dữ liệu, thiết lập tính xác định và độ biến thiên. |

### 10.1. Quy tắc phát hiện giá trị không hữu hạn

Đôi khi loss hoặc gradient là NaN/Inf. Nên dừng hoặc gắn cờ sự cố dựa trên điều kiện cụ thể, đồng thời lưu lại bước và cấu hình cần thiết để tái hiện.

~~~python
import torch

# Mẫu mã dùng trong vòng lặp huấn luyện sau khi đã có loss.
if not torch.isfinite(loss.detach()):
    raise RuntimeError("Loss không hữu hạn ở bước hiện tại")

# Sau backward, kiểm tra gradient trước optimizer.step().
for name, parameter in model.named_parameters():
    gradient = parameter.grad
    if gradient is not None and not torch.isfinite(gradient).all():
        raise RuntimeError(f"Gradient không hữu hạn tại {name}")
~~~

Đoạn trên giả định đã có các biến **loss** và **model** trong vòng lặp. Cách kiểm tra đầy đủ tùy môi trường, đặc biệt khi dùng mixed precision với cơ chế gradient scaling; cần chú ý thời điểm kiểm tra gradient trước hay sau khi unscale.

## 11. Tự luyện tập và đối chiếu

**Bài 1 — Tính scalar epoch.** Ba minibatch có lần lượt \(n_1=8,n_2=8,n_3=4\) mẫu và loss trung bình \(L_1=0.30,L_2=0.20,L_3=0.50\). Hãy tính loss trung bình toàn epoch theo số mẫu. Nếu chỉ lấy trung bình ba loss, kết quả khác bao nhiêu?

**Bài 2 — Thiết kế dashboard.** Bạn huấn luyện mô hình phân đoạn ảnh trong 30 epoch. Hãy đề xuất ít nhất sáu tag: hai scalar train, hai metric validation, một histogram, một nhóm ảnh mẫu. Chọn đơn vị trục x và tần suất ghi hợp lý; nêu cách giữ tập ảnh so sánh ổn định.

**Bài 3 — Phân tích sự cố.** Từ epoch 8, train loss tiếp tục giảm nhưng validation loss tăng. Histogram gradient bình thường, song ảnh validation cho thấy mô hình nhầm một nhóm nhãn hiếm. Hãy nêu ít nhất hai giả thuyết và các phép kiểm chứng phù hợp; có đủ căn cứ kết luận lỗi optimizer hay không?

**Bài 4 — Shape ảnh.** Một batch gồm 12 ảnh RGB có shape \([12,3,64,64]\). Bạn muốn ghi batch này bằng SummaryWriter. Phải chọn phương thức và dataformats nào? Nếu tensor đang được chuẩn hóa theo mean/std từng kênh, bước cần thiết trước khi ghi là gì?

**Bài 5 — So sánh công bằng.** Run A có batch size 32, 1000 bước; run B có batch size 128, 1000 bước. Cả hai cùng dữ liệu nhưng learning rate khác nhau. So sánh ở cùng bước 1000 có nghĩa là đã xử lý lượng dữ liệu tương đương không? Những yếu tố khác cần kiểm soát để kết luận learning rate nào tốt hơn?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. \(\bar L=(8\cdot0.30+8\cdot0.20+4\cdot0.50)/(8+8+4)=6/20=0.30\). Trung bình cộng theo batch là \((0.30+0.20+0.50)/3=1/3\approx0.3333\), cao hơn \(0.0333\) vì batch cuối chỉ có bốn mẫu nhưng được tính ngang một batch tám mẫu.
2. Ví dụ: **train/loss_step** theo bước, **train/learning_rate** theo bước, **val/loss_epoch** theo epoch, **val/mean_iou_epoch** theo epoch, **gradients/decoder_weight** mỗi 2–5 epoch, **samples/validation_fixed** gồm ảnh–mask thật–mask dự đoán ở mỗi 5 epoch. Cần thống nhất cùng tập ảnh, màu nhãn và thang hiển thị.
3. Có thể mô hình overfit vào lớp phổ biến hoặc tập train/validation lệch phân phối; cũng có thể nhãn/tiền xử lý của lớp hiếm bị lỗi. Kiểm tra per-class IoU, phân phối lớp, ví dụ raw và sau augmentation, cách chia tập và seed. Chưa đủ căn cứ quy lỗi cho optimizer.
4. Dùng **writer.add_images(tag, images, global_step, dataformats="NCHW")**. Cần khôi phục đúng mean/std rồi clip về dải hiển thị phù hợp; không dùng trực tiếp tensor chuẩn hóa như ảnh RGB bình thường.
5. Không. Nếu mỗi bước đều dùng batch đầy đủ, A đã xử lý khoảng 32.000 lượt mẫu còn B khoảng 128.000 lượt mẫu (bỏ qua các bước cuối nhỏ hơn và các cơ chế tích lũy); vì thế ngân sách dữ liệu khác nhau. Cần xem effective batch size, số mẫu/token, số lần lặp, seed, optimizer, lịch learning rate, đánh giá trên cùng tập và nhiều lần chạy.

</details>

## Ghi nhớ khi áp dụng

- **Scalar** cho biết xu hướng hiệu quả huấn luyện và đánh giá; định nghĩa metric và mẫu số phải rõ ràng.
- **Histogram** giúp quan sát phân phối tham số, activation, gradient; kết luận cần đối chiếu với loss, metric và dữ liệu.
- **Ảnh mẫu** kiểm tra pipeline và kết quả thực tế; giữ bộ mẫu cố định, chú thích đúng nhãn và khôi phục giá trị hiển thị đúng quy ước.
- **Tag, global_step và run riêng** là điều kiện để so sánh biểu đồ theo đúng đơn vị.
- **SummaryWriter** cung cấp các thao tác add_scalar, add_histogram, add_image/add_images và add_text; cần flush/close và tổ chức log_dir.
- Một thí nghiệm có giá trị khi người khác có thể hiểu **cấu hình, dữ liệu, phép đo, dấu vết huấn luyện và giới hạn kết luận** từ các bản ghi của nó.
