# Quantization sau huấn luyện và dữ liệu calibration

Quantization sau huấn luyện (Post-Training Quantization, PTQ) giảm độ chính xác số học của trọng số và/hoặc activation sau khi mô hình đã được huấn luyện. Thay vì lưu và tính toán mọi tensor bằng floating point 32-bit, hệ thống có thể dùng integer 8-bit (INT8), hoặc định dạng thấp hơn tùy phần cứng. Việc này có thể giảm kích thước mô hình, dung lượng bộ nhớ, băng thông và thời gian inference.

Với static PTQ, mô hình cần một giai đoạn **calibration**: chạy một tập input đại diện qua mô hình để observer ước lượng khoảng giá trị của activation và thiết lập scale, zero point. Calibration không cập nhật trọng số như training. Chất lượng của tập calibration ảnh hưởng đến mức clipping, độ phân giải lượng tử và sai số đầu ra. Nếu dữ liệu này không phản ánh input production, mô hình lượng tử hóa có thể giảm chất lượng đáng kể dù quy trình convert chạy thành công.

Bài học thuộc chương **Nén mô hình** của mô-đun **AI_DEEP_LEARNING**, tập trung vào PTQ và cách thiết kế dữ liệu calibration. Nội dung phân biệt static, dynamic và weight-only quantization; trình bày công thức lượng tử hóa, observer, quy trình PyTorch, đánh giá chất lượng và các lỗi triển khai thường gặp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích quantization và lý do dùng số nguyên độ rộng thấp trong inference.
2. Phân biệt PTQ với Quantization-Aware Training (QAT).
3. Phân biệt static PTQ, dynamic quantization và weight-only quantization.
4. Diễn giải scale, zero point, rounding, clipping và quantization error.
5. Phân biệt symmetric/asymmetric và per-tensor/per-channel quantization.
6. Giải thích observer và vai trò của calibration data.
7. Thiết kế calibration set đại diện cho input production.
8. Phân biệt calibration trong quantization với probability calibration.
9. Triển khai static PTQ bằng PyTorch: fuse, prepare, calibrate và convert.
10. Đánh giá accuracy, model size, latency, throughput và memory.
11. Chẩn đoán lỗi do outlier, preprocessing mismatch và calibration distribution shift.
12. Xây dựng quy trình kiểm thử và triển khai mô hình quantized có thể tái lập.

## 2. Quantization là gì?

### 2.1. Biểu diễn số học

Mô hình float32 thường dùng 32 bit cho mỗi giá trị. Quantization ánh xạ giá trị floating point sang một tập giá trị rời rạc có ít bit hơn, thường là INT8 cho trọng số và activation trong các pipeline CPU inference.

Một phép ánh xạ tuyến tính affine thường được dùng:

\[
q=\operatorname{clip}\left(
\operatorname{round}\left(\frac{x}{s}\right)+z,\ q_{\min},q_{\max}
\right),
\]

trong đó:

- \(x\): giá trị floating point ban đầu.
- \(q\): giá trị integer sau lượng tử hóa.
- \(s\): scale, khoảng cách giữa hai mức lượng tử liên tiếp.
- \(z\): zero point, integer biểu diễn giá trị thực bằng 0.
- \(q_{\min},q_{\max}\): giới hạn của kiểu integer.

Giá trị gần đúng sau khi dequantize:

\[
\hat{x}=s(q-z).
\]

Quantization thay thế nhiều phép tính float bằng phép tính integer được backend hỗ trợ. Một số hệ thống giữ accumulation ở kiểu rộng hơn, chẳng hạn INT32, để hạn chế overflow khi cộng nhiều tích số.

### 2.2. Vì sao cần scale và zero point?

Scale quyết định độ phân giải. Scale nhỏ tạo bước lượng tử nhỏ, nhưng có thể không bao phủ hết miền giá trị. Scale lớn bao phủ miền rộng hơn nhưng làm sai số làm tròn tăng.

Zero point cho phép biểu diễn miền không đối xứng bằng integer. Với affine quantization, giá trị thực 0 được ánh xạ chính xác tới integer zero point, điều này quan trọng với activation có nhiều giá trị 0 sau ReLU.

### 2.3. Sai số lượng tử hóa

Nếu không xảy ra clipping và dùng rounding gần nhất, sai số lượng tử hóa lý tưởng có độ lớn không vượt quá khoảng nửa bước scale:

\[
|x-\hat{x}|\leq\frac{s}{2}.
\]

Trong thực tế, sai số của một layer lan truyền qua các layer tiếp theo. Một thay đổi nhỏ ở activation có thể làm thay đổi argmax, bounding box, token hoặc quyết định cuối cùng, đặc biệt khi output ban đầu gần ranh giới.

### 2.4. Clipping

Nếu \(x\) nằm ngoài miền được observer chọn, giá trị bị kẹp về biên integer. Clipping làm mất thông tin ở vùng ngoài miền. Nếu chọn miền quá rộng để bao phủ outlier hiếm, scale cũng rộng và các giá trị phổ biến có độ phân giải thấp hơn. Thiết kế calibration cần cân bằng clipping và rounding error.

## 3. Các dạng quantization sau huấn luyện

### 3.1. Static PTQ

Static PTQ lượng tử hóa trọng số và activation. Activation range được ước lượng trước bằng calibration data:

1. Chọn model float đã huấn luyện.
2. Gắn observer vào các vị trí phù hợp.
3. Chạy input calibration qua model.
4. Observer thu thập thống kê activation.
5. Convert model sang quantized operators.

Ưu điểm là inference có thể dùng integer kernels cho cả weight và activation. Hạn chế là cần calibration đại diện và backend hỗ trợ các operator tương ứng.

### 3.2. Dynamic quantization

Dynamic quantization thường lượng tử hóa trọng số trước, còn activation được lượng tử hóa hoặc xử lý theo dynamic range ở thời điểm inference tùy operator/backend.

Phương pháp này thường phù hợp với các module Linear, LSTM hoặc một số recurrent modules trên CPU. Nó thường không cần calibration pass riêng giống static PTQ vì activation range được xử lý động khi chạy.

Ưu điểm là quy trình đơn giản và có thể giảm kích thước trọng số. Hạn chế là lợi ích phụ thuộc kiến trúc, batch size và backend; không phải mọi layer đều được hỗ trợ.

### 3.3. Weight-only quantization

Weight-only quantization lưu trọng số ở độ rộng thấp, còn activation và phần lớn phép tính có thể vẫn ở floating point hoặc được giải lượng tử theo cách backend hỗ trợ.

Phương pháp này phổ biến với các mô hình lớn, đặc biệt khi memory bandwidth của trọng số là nút thắt. Có thể dùng INT8 hoặc 4-bit và các định dạng chuyên biệt. Không nên mặc định weight-only INT4 sẽ chạy nhanh hơn trên mọi phần cứng; tốc độ phụ thuộc kernel thực thi.

### 3.4. PTQ và QAT

| Đặc điểm | PTQ | QAT |
|---|---|---|
| Thời điểm | Sau khi train xong | Trong giai đoạn fine-tuning/training |
| Cập nhật weight | Không trong calibration | Có |
| Calibration data | Cần cho static PTQ | Dữ liệu training/fine-tuning mô phỏng quantization |
| Chi phí | Thường thấp hơn | Cao hơn |
| Độ chính xác | Có thể giảm, tùy mô hình | Có thể phục hồi tốt hơn khi PTQ giảm chất lượng |
| Phù hợp | Mô hình đã ổn định, cần triển khai nhanh | Mô hình nhạy với quantization hoặc PTQ không đạt mục tiêu |

PTQ thường là bước thử đầu tiên vì ít tốn chi phí. Nếu sai số vượt ngưỡng chấp nhận, có thể thử thay observer, calibration set, mixed precision hoặc QAT.

## 4. Calibration trong quantization

### 4.1. Calibration làm nhiệm vụ gì?

Trong static PTQ, calibration chạy các input qua model đã gắn observer. Observer ghi nhận thống kê tensor, chẳng hạn:

- Minimum và maximum.
- Histogram của activation.
- Phân phối theo channel.
- Thống kê dùng để chọn clipping range.

Sau calibration, các thống kê này được dùng để tính scale và zero point cho quantized tensor.

Calibration **không** có nghĩa là cập nhật trọng số bằng gradient. Không có optimizer step hay backward trong calibration pass.

### 4.2. Calibration không phải probability calibration

Hai khái niệm có tên gần nhau nhưng mục tiêu khác nhau:

| Khái niệm | Mục tiêu | Dữ liệu/đầu ra được hiệu chỉnh |
|---|---|---|
| Quantization calibration | Ước lượng miền số của tensor để lượng tử hóa | Activation/weight ranges, scale và zero point |
| Probability calibration | Làm confidence phù hợp hơn với tần suất dự đoán đúng | Xác suất dự đoán và nhãn |

Static PTQ có thể dùng calibration inputs không cần nhãn. Probability calibration thường cần nhãn để đánh giá hoặc fit mapping confidence. Không được dùng ECE như metric đánh giá scale/zero point của quantization.

### 4.3. Calibration set có cần label không?

Thông thường không cần label để observer thu thập activation ranges. DataLoader có thể trả (input, label), nhưng calibration loop chỉ dùng input.

Nếu muốn chọn clipping range bằng cách tối ưu task accuracy hoặc loss, nhãn có thể hữu ích cho bước phân tích/tuning riêng. Khi đó phải xem đây là lựa chọn tham số theo validation, không còn là quan sát range đơn thuần; không dùng test set để tối ưu.

### 4.4. Calibration set khác training set ở điểm nào?

Calibration set là tập input đại diện cho phân phối inference mục tiêu. Nó có thể là một tập con được chọn từ training data hoặc một calibration split riêng. Điều quan trọng là tính đại diện và quy trình tách biệt với test cuối cùng, không phải tên split.

Nếu production khác training về thiết bị, độ phân giải, ánh sáng, ngôn ngữ, độ dài chuỗi hoặc preprocessing, calibration set cần phản ánh những điều kiện inference thực tế đó.

## 5. Thiết kế calibration data đại diện

### 5.1. Đại diện cho phân phối production

Chọn mẫu từ nguồn và thời điểm tương tự dữ liệu triển khai. Cần kiểm tra các yếu tố ảnh hưởng activation distribution:

- Lớp hoặc loại nội dung.
- Nguồn thu thập và thiết bị.
- Kích thước, độ phân giải và tỷ lệ khung hình.
- Độ sáng, nhiễu, blur và occlusion.
- Độ dài văn bản/chuỗi và padding ratio.
- Sample rate, âm lượng và điều kiện nền với audio.
- Các nhánh input, modality hoặc điều kiện optional.

Nếu calibration chỉ có ảnh sạch, model có thể không được hiệu chỉnh tốt cho ảnh thiếu sáng nếu production thường gặp điều kiện đó.

### 5.2. Phân tầng và bao phủ long tail

Một cách thực dụng là phân tầng calibration candidates theo class, domain hoặc input condition rồi chọn mẫu từ từng tầng. Không nhất thiết phải lấy đúng tỷ lệ như dataset train; cần phản ánh phân phối production và các trường hợp có ý nghĩa vận hành.

Long-tail samples có thể ít gặp nhưng quan trọng. Có thể đưa một số trường hợp biên vào calibration để observer nhìn thấy miền activation rộng hơn. Tuy nhiên, nếu cố ý oversample outlier quá mức, range có thể bị mở rộng không cần thiết và làm giảm độ phân giải của phần lớn dữ liệu.

### 5.3. Kích thước calibration set

Không có số lượng cố định phù hợp cho mọi kiến trúc. Kích thước phụ thuộc:

- Độ phức tạp và độ sâu mô hình.
- Số lượng activation observers.
- Độ đa dạng của input.
- Độ ổn định của activation ranges.
- Phương pháp observer.
- Ngân sách thời gian calibration.

Có thể bắt đầu với một tập nhỏ nhưng đa dạng, sau đó tăng dần và theo dõi min/max, histogram, quantization parameters và task metrics. Nếu các thống kê và metric vẫn thay đổi đáng kể khi bổ sung mẫu, calibration set có thể chưa đủ đại diện.

### 5.4. Giữ preprocessing giống production

Calibration input phải đi qua đúng preprocessing:

- Resize/crop và interpolation.
- Channel order, dtype và value range.
- Normalization mean/std.
- Tokenization, padding và truncation.
- Audio resampling và feature extraction.
- Missing-value handling.
- Chuẩn hóa theo sensor hoặc đơn vị đo.

Nếu model nhận input đã normalize khi production nhưng calibration dùng input raw, observer sẽ đo miền giá trị sai. Cần kiểm tra preprocessing trước khi xem xét thay đổi qconfig.

### 5.5. Hạn chế augmentation ngẫu nhiên

Thông thường calibration nên dùng preprocessing deterministic, không thêm random crop, color jitter hoặc noise ngoài phân phối production. Nếu production thật sự dùng augmentation-time transformations hoặc stochastic preprocessing, calibration cần mô phỏng chính xác hành vi đó và ghi rõ seed.

Với calibration lặp lại, nên cố định thứ tự và seed để so sánh observer hoặc qconfig công bằng.

### 5.6. Tránh leakage và bảo vệ dữ liệu

- Không dùng test labels để chọn quantization parameters.
- Không dùng test set để điều chỉnh clipping threshold rồi báo test như đánh giá độc lập.
- Chỉ sử dụng dữ liệu có quyền truy cập và quyền dùng cho calibration.
- Loại bỏ thông tin nhạy cảm không cần thiết theo policy dữ liệu.
- Ghi lại nguồn, thời điểm, preprocessing và phiên bản calibration set.

Calibration không cần label nhưng vẫn có thể chứa dữ liệu nhạy cảm. Không nhầm “không cần label” với “không cần quản trị dữ liệu”.

## 6. Symmetric, asymmetric và granularity

### 6.1. Asymmetric quantization

Với miền thực \([x_{\min},x_{\max}]\), một cách chọn affine parameters là:

\[
s=\frac{x_{\max}-x_{\min}}{q_{\max}-q_{\min}},
\]

\[
z=\operatorname{clip}\left(
\operatorname{round}\left(q_{\min}-\frac{x_{\min}}{s}\right),
q_{\min},q_{\max}
\right).
\]

Asymmetric quantization cho phép zero point khác 0, hữu ích khi activation range không đối xứng, ví dụ activation sau ReLU có miền chủ yếu không âm.

### 6.2. Symmetric quantization

Symmetric quantization chọn miền quanh 0 và thường đặt zero point bằng 0 (hoặc giá trị trung tâm theo quy ước integer):

\[
s\approx\frac{\max(|x_{\min}|,|x_{\max}|)}{q_{\mathrm{positive}}}.
\]

Ở đây \(q_{\mathrm{positive}}\) là biên dương của miền integer; với quy ước signed INT8 đối xứng thường dùng giá trị 127. Cách này đơn giản cho một số phép nhân ma trận và weight quantization. Nếu dữ liệu lệch mạnh về một phía, symmetric range có thể lãng phí một phần mức integer.

### 6.3. Per-tensor quantization

Mỗi tensor dùng một cặp scale/zero point. Ưu điểm là đơn giản và ít metadata. Nhược điểm là các channel có range khác nhau phải dùng chung miền lượng tử hóa.

### 6.4. Per-channel quantization

Mỗi output channel của weight có thể dùng scale riêng. Nếu các channel có biên độ khác nhau, per-channel quantization thường giảm sai số so với một scale chung.

Đổi lại, backend cần hỗ trợ layout và operator tương ứng. Không phải mọi activation hay mọi phép toán đều dùng per-channel quantization.

### 6.5. Lựa chọn thực tế

| Lựa chọn | Đặc điểm | Trường hợp thường gặp |
|---|---|---|
| Symmetric | Miền cân quanh 0 | Trọng số, một số kernel integer |
| Asymmetric | Có zero point tùy chỉnh | Activation không đối xứng |
| Per-tensor | Một scale cho cả tensor | Đơn giản, dễ hỗ trợ |
| Per-channel | Scale theo channel | Weight của Conv/Linear |
| INT8 | 256 mức integer | Phổ biến cho CPU/mobile inference |
| INT4/low-bit | Ít mức hơn | Weight-only hoặc backend chuyên biệt |

Backend và operator support quyết định cấu hình nào thực thi được. Một qconfig hợp lệ về mặt toán học chưa chắc convert hoặc chạy được trên mọi device.

## 7. Observer và cách chọn miền activation

### 7.1. MinMaxObserver

MinMaxObserver theo dõi min và max trong quá trình calibration. Sau đó dùng miền quan sát được để tính quantization parameters.

Ưu điểm:

- Dễ hiểu.
- Nhanh.
- Phản ánh trực tiếp range đã thấy.

Hạn chế:

- Một outlier có thể mở rộng range rất lớn.
- Không trực tiếp tối ưu task accuracy.
- Kết quả phụ thuộc calibration examples.

### 7.2. HistogramObserver

HistogramObserver thu thập histogram của activation rồi dùng phương pháp chọn miền/clipping theo cấu hình observer. Nó có thể hữu ích khi phân phối có outlier và cần cân bằng clipping với độ phân giải.

Histogram không tự bảo đảm chọn threshold tốt nhất cho mọi task. Cần so sánh metric sau convert.

### 7.3. Moving-average observers

Một số observer dùng moving average để cập nhật thống kê thay vì lưu toàn bộ min/max tích lũy. Cách này thường xuất hiện trong các workflow QAT hoặc khi muốn thống kê thích ứng. Cần hiểu semantics observer cụ thể trong phiên bản PyTorch đang dùng.

### 7.4. Calibration method và clipping

Một số toolchain hỗ trợ percentile calibration, entropy/KL-based clipping hoặc MSE-based range selection. Các phương pháp này chọn range nhằm giảm một loại sai số hoặc giữ phần lớn khối lượng phân phối.

Chúng không tương đương nhau:

- Min-max cố bao phủ mọi giá trị đã thấy.
- Percentile có thể bỏ qua một phần tail.
- Histogram/KL tìm range dựa trên phân phối histogram.
- MSE-based selection tìm range giảm reconstruction error theo metric đã chọn.

Tên và cách triển khai có thể khác giữa PyTorch, ONNX Runtime, TensorRT và các deployment toolchains.

## 8. Quy trình static PTQ đầu-cuối

Một pipeline static PTQ có thể chia thành các bước:

1. Chọn checkpoint float32 và khóa model ở eval mode.
2. Chọn backend/target device hỗ trợ quantized operators.
3. Fuse các pattern layer được backend hỗ trợ.
4. Gán qconfig và chuẩn bị model để gắn observer.
5. Chạy calibration inputs qua model ở inference mode.
6. Convert observer statistics thành quantization parameters và quantized modules.
7. So sánh output với float baseline.
8. Đánh giá task metrics và benchmark trên thiết bị mục tiêu.
9. Lưu model, qconfig/backend và metadata calibration.

~~~text
      Trained FP32 checkpoint
                |
                v
           model.eval()
                |
                v
          Fuse supported ops
                |
                v
       Assign qconfig / prepare
                |
                v
       Prepared model + observers
                |
       Representative calibration data
                |
                v
          Calibration forward
                |
                v
        Observer statistics
                |
                v
             Convert
                |
                v
          Quantized model
                |
          /             \
         v               v
  Task evaluation   Device benchmark
         \               /
          \             /
           Deployment decision
~~~

## 9. Thực hành PyTorch: static INT8 PTQ

Ví dụ dùng eager-mode quantization với một CNN nhỏ và CPU backend. API torch.ao.quantization và operator support có thể thay đổi giữa các phiên bản PyTorch; hãy kiểm tra phiên bản/runtime mục tiêu trước khi triển khai. Các workflow mới hơn có thể dùng torchao hoặc export-based quantization.

### 9.1. Mô hình có QuantStub và DeQuantStub

~~~python
import torch
import torch.nn as nn
import torch.ao.quantization as tq


class QuantizableCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.quant = tq.QuantStub()

        self.conv1 = nn.Conv2d(3, 16, kernel_size=3, padding=1)
        self.relu1 = nn.ReLU()
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.fc = nn.Linear(16, num_classes)

        self.dequant = tq.DeQuantStub()

    def fuse_model(self):
        tq.fuse_modules(
            self,
            [["conv1", "relu1"]],
            inplace=True,
        )

    def forward(self, inputs):
        x = self.quant(inputs)
        x = self.conv1(x)
        x = self.pool(x)
        x = torch.flatten(x, start_dim=1)
        x = self.fc(x)
        return self.dequant(x)
~~~

QuantStub đánh dấu điểm chuyển từ float input sang quantized representation. DeQuantStub chuyển output về float nếu phần còn lại của application cần logits float. Fusion Conv+ReLU cho phép backend dùng một fused operator nếu được hỗ trợ.

### 9.2. Chọn backend

~~~python
import torch


def choose_quantized_backend():
    supported = torch.backends.quantized.supported_engines

    if "x86" in supported:
        return "x86"
    if "fbgemm" in supported:
        return "fbgemm"
    if "qnnpack" in supported:
        return "qnnpack"

    raise RuntimeError(
        f"No supported quantized CPU backend: {supported}"
    )


backend = choose_quantized_backend()
torch.backends.quantized.engine = backend
print("Quantized backend:", backend)
~~~

x86 hoặc fbgemm thường phù hợp với CPU x86; qnnpack thường được dùng trên ARM/mobile. Danh sách backend phụ thuộc build PyTorch. Việc backend xuất hiện trong danh sách chưa bảo đảm mọi operator của model đều được hỗ trợ.

### 9.3. Chuẩn bị model và observer

~~~python
import copy
import torch
import torch.ao.quantization as tq


float_model = QuantizableCNN(num_classes=10)
# Nạp checkpoint đã train trước khi quantize.
# float_model.load_state_dict(torch.load(checkpoint_path, map_location="cpu"))

float_model = float_model.cpu().eval()

model_to_quantize = copy.deepcopy(float_model)
model_to_quantize.fuse_model()

model_to_quantize.qconfig = tq.get_default_qconfig(backend)

prepared_model = tq.prepare(
    model_to_quantize,
    inplace=False,
)
prepared_model.eval()
~~~

Model phải ở eval mode trước khi fuse/prepare để các module như BatchNorm được xử lý theo trạng thái inference. Ví dụ CNN này không có BatchNorm; với kiến trúc có BatchNorm, cần fuse đúng pattern và theo hướng dẫn của backend.

### 9.4. Calibration loader minh họa

~~~python
from torch.utils.data import DataLoader, Subset


# calibration_dataset cần trả (input, label) hoặc chỉ input.
# Chọn indices đại diện, không lấy ngẫu nhiên một cách thiếu kiểm soát.
calibration_subset = Subset(
    calibration_dataset,
    calibration_indices,
)

calibration_loader = DataLoader(
    calibration_subset,
    batch_size=32,
    shuffle=False,
    num_workers=2,
)
~~~

Các giá trị batch size và worker ở trên chỉ là ví dụ. Chọn batch size theo bộ nhớ và throughput; chọn indices theo coverage của input production, không theo một con số cố định.

### 9.5. Chạy calibration pass

~~~python
import torch


def run_calibration(prepared_model, calibration_loader, max_batches=None):
    prepared_model.eval()
    batches_seen = 0

    with torch.inference_mode():
        for batch in calibration_loader:
            if isinstance(batch, (tuple, list)):
                inputs = batch[0]
            else:
                inputs = batch

            inputs = inputs.cpu()
            prepared_model(inputs)

            batches_seen += 1
            if max_batches is not None and batches_seen >= max_batches:
                break

    if batches_seen == 0:
        raise ValueError("Calibration loader không có batch nào")

    return batches_seen


num_calibration_batches = run_calibration(
    prepared_model,
    calibration_loader,
)
print("Calibration batches:", num_calibration_batches)
~~~

Calibration loader phải dùng preprocessing đúng với production. Không cần label cho observer. Không gọi loss.backward() hoặc optimizer.step(); mục tiêu là thu thập activation statistics, không train model.

### 9.6. Convert sang quantized model

~~~python
import torch.ao.quantization as tq


quantized_model = tq.convert(
    prepared_model,
    inplace=False,
)
quantized_model.eval()

print(quantized_model)
~~~

Sau convert, một số layer sẽ trở thành quantized modules. Model cần chạy trên device/backend phù hợp. Nếu gặp lỗi operator không hỗ trợ, kiểm tra qconfig, fusion pattern, input dtype, quantized engine và phiên bản PyTorch.

## 10. Dynamic quantization bằng PyTorch

Dynamic quantization có workflow ngắn hơn và thường nhắm vào Linear/RNN modules. Ví dụ:

~~~python
import torch
import torch.nn as nn
import torch.ao.quantization as tq


float_model = MyTextModel().cpu().eval()

dynamic_model = tq.quantize_dynamic(
    float_model,
    {nn.Linear, nn.LSTM, nn.GRU},
    dtype=torch.qint8,
)

dynamic_model.eval()
~~~

Đây là minh họa cho mô hình có các module được backend hỗ trợ. Không phải mọi kiến trúc đều được lượng tử hóa; Conv2d không tự động trở thành static INT8 chỉ vì nằm trong tập module truyền vào. Dynamic quantization thường không cần calibration loader như static PTQ.

## 11. Đánh giá mô hình sau quantization

### 11.1. So sánh với float baseline

Dùng cùng test set và preprocessing cho model float và quantized. Theo dõi:

- Accuracy hoặc task metric chính.
- Per-class metrics.
- Confusion matrix.
- Output/logit difference.
- Tỷ lệ prediction thay đổi.
- Robustness trên input khó hoặc domain phụ.
- Calibration của xác suất nếu ứng dụng phụ thuộc confidence.

Sai khác output có thể xuất hiện ngay cả khi accuracy tổng thể gần như không đổi. Với detection, segmentation hoặc generation, cần đánh giá bằng metric phù hợp thay vì chỉ top-1 accuracy.

### 11.2. Output error

Với output float \(y\) và output quantized \(\hat{y}\), có thể đo:

\[
MAE=\frac{1}{N}\sum_i|y_i-\hat{y}_i|,
\]

\[
RMSE=
\sqrt{\frac{1}{N}\sum_i(y_i-\hat{y}_i)^2}.
\]

Các metric này đo độ gần của output số học, nhưng không thay thế task metric. Một logit thay đổi nhỏ có thể đảo argmax nếu hai lớp gần nhau; ngược lại, logit error lớn ở lớp không liên quan có thể không đổi quyết định.

### 11.3. Model size và memory

Đo:

- Kích thước checkpoint trên đĩa.
- Resident memory khi load.
- Peak memory trong inference.
- Memory bandwidth nếu có công cụ profiling.
- Kích thước metadata/packing của quantized weights.

Không nên chỉ ước lượng model size bằng số parameter nhân 1 byte. File thực tế còn có metadata, scale/zero point, packing và các tensor chưa được quantize.

### 11.4. Latency và throughput

Benchmark trên thiết bị triển khai thật:

- Warm-up trước khi đo.
- Cùng batch size và input shape.
- Cùng thread count và runtime settings.
- Báo p50/p95 latency.
- Báo throughput ở batch size phù hợp.
- Đo cold start và model loading nếu ứng dụng nhạy với thời gian khởi động.

Quantized model không nhất thiết nhanh hơn nếu backend không có kernel tối ưu, model nhỏ bị overhead chi phối hoặc chuyển đổi quantize/dequantize quá nhiều giữa các layer.

### 11.5. Tiêu chí quyết định

Một PTQ candidate chỉ nên được chọn khi đồng thời đáp ứng:

1. Task metric nằm trong mức suy giảm cho phép.
2. Latency/throughput đạt mục tiêu.
3. Memory và model size cải thiện có ý nghĩa.
4. Operator coverage và runtime ổn định trên target device.
5. Không có subgroup hoặc input condition bị suy giảm nghiêm trọng.
6. Quy trình có thể tái lập và rollback được.

## 12. Chẩn đoán vấn đề calibration và quantization

### 12.1. Calibration set không đại diện

**Triệu chứng:** float model tốt nhưng quantized model giảm mạnh trên production-like inputs.

**Nguyên nhân:** observer chỉ nhìn thấy một phần miền activation.

**Xử lý:** phân tích nguồn input, thêm các condition còn thiếu và chạy calibration lại bằng tập đại diện hơn.

### 12.2. Outlier mở rộng range

**Triệu chứng:** phần lớn activation tập trung ở vùng hẹp nhưng quantization resolution kém.

**Nguyên nhân:** một số outlier làm min/max range rất rộng.

**Xử lý:** kiểm tra histogram; thử HistogramObserver hoặc clipping strategy được backend hỗ trợ; đánh giá clipping error và task metric.

### 12.3. Clipping quá mạnh

**Triệu chứng:** quantized outputs lệch rõ trên các input có activation lớn.

**Nguyên nhân:** calibration range quá hẹp hoặc tail không được đại diện.

**Xử lý:** bổ sung mẫu chứa các trường hợp biên thực tế; kiểm tra observer và clipping threshold.

### 12.4. Preprocessing mismatch

**Triệu chứng:** model quantized sai lệch nhiều dù calibration set có vẻ đa dạng.

**Nguyên nhân:** normalization, resize, tokenization hoặc input scale không giống production.

**Xử lý:** dùng chung preprocessing implementation và test input tensor sau preprocessing giữa calibration và inference.

### 12.5. Operator không được hỗ trợ

**Triệu chứng:** convert thất bại hoặc inference báo lỗi quantized operator.

**Nguyên nhân:** backend không hỗ trợ layer, fusion pattern hoặc tensor layout.

**Xử lý:** kiểm tra operator support matrix, qconfig, backend và phiên bản; giữ một số layer ở float hoặc chọn deployment path khác.

### 12.6. Quantize/dequantize quá thường xuyên

**Triệu chứng:** model quantized lớn hơn kỳ vọng hoặc latency không cải thiện.

**Nguyên nhân:** các layer float và quantized xen kẽ gây conversion overhead.

**Xử lý:** fuse pattern phù hợp, giữ các đoạn computation quantized liên tục và xem profiler để xác định điểm chuyển đổi.

### 12.7. Calibration pass vô tình train model

**Triệu chứng:** BatchNorm statistics hoặc parameters thay đổi trong lúc calibration.

**Nguyên nhân:** model chưa ở eval mode hoặc code gọi training logic.

**Xử lý:** đặt eval(), dùng torch.inference_mode() và không chạy optimizer/backward.

## 13. Calibration và distribution shift sau triển khai

### 13.1. Calibration chỉ đại diện cho một phân phối

Observer parameters được fit từ input calibration tại một thời điểm. Nếu production thay đổi mạnh, activation range có thể khác.

Ví dụ:

- Camera hoặc sensor mới.
- Ảnh có độ phân giải khác.
- Người dùng gửi văn bản dài hơn.
- Âm thanh có sample rate hoặc noise profile khác.
- Dữ liệu theo mùa hoặc domain mới.

### 13.2. Theo dõi activation range

Có thể lấy mẫu production input đã được phép sử dụng, ghi nhận range/percentile và so sánh với calibration statistics. Không cần lưu raw sensitive inputs nếu chỉ thống kê đã đủ cho mục tiêu giám sát.

Các tín hiệu theo dõi:

- Tỷ lệ activation nằm ngoài calibration range.
- Histogram drift.
- Tỷ lệ clipping/saturation.
- Task metric từ nhãn đến trễ.
- Tỷ lệ output disagreement giữa float shadow model và quantized model.

### 13.3. Khi nào cần recalibrate?

Cân nhắc calibration lại khi:

- Input distribution thay đổi đáng kể.
- Preprocessing thay đổi.
- Model weights hoặc architecture thay đổi.
- Runtime/backend thay đổi.
- Monitoring cho thấy clipping hoặc task degradation.

Recalibration cần version hóa và đánh giá trên validation/test phù hợp. Không cập nhật scale/zero point trực tiếp từ production stream mà không có kiểm soát chất lượng và rollback.

## 14. Mixed precision và fallback

Không nhất thiết mọi layer đều phải quantize cùng một mức. Một số layer nhạy cảm có thể giữ float16/bfloat16/float32, trong khi các layer khác dùng INT8. Đây là mixed precision hoặc selective quantization.

Một chiến lược có kiểm soát:

1. Quantize các layer được backend hỗ trợ.
2. Đo sai số từng block/layer.
3. Xác định layer gây suy giảm lớn.
4. Giữ layer nhạy cảm ở precision cao hơn.
5. Đo lại end-to-end vì chuyển đổi dtype có overhead.
6. So sánh accuracy, latency và memory trên target device.

Không nên chọn fallback chỉ từ layer-wise error. Một layer có sai số lớn có thể ít ảnh hưởng output, trong khi sai số nhỏ ở layer nhạy cảm có thể làm thay đổi quyết định.

## 15. Các lỗi thường gặp

**Dùng calibration set quá nhỏ hoặc quá đồng nhất.** Observer không thấy đủ miền activation. Tăng diversity và kiểm tra thống kê có hội tụ.

**Chọn calibration data chỉ từ mẫu dễ.** Các trường hợp biên hoặc long tail có thể bị clipping. Bao phủ điều kiện production quan trọng.

**Dùng test set để chọn clipping/threshold.** Làm mất tính độc lập của đánh giá. Tách calibration, validation và test.

**Nhầm calibration với training.** Static PTQ calibration không cập nhật weight. Dùng eval/inference mode.

**Nhầm quantization calibration với probability calibration.** Một bên ước lượng tensor ranges, bên kia hiệu chỉnh xác suất dự đoán.

**Bỏ qua preprocessing.** Observer đo input distribution khác production. Dùng chung pipeline.

**Cho rằng INT8 luôn nhanh hơn float.** Backend, operator coverage và conversion overhead quyết định tốc độ.

**Không kiểm tra operator support.** Một số layer không có quantized kernel. Xem support của runtime cụ thể.

**Chỉ đo model size.** Mô hình nhỏ hơn có thể chậm hơn hoặc kém chính xác. Đo cả task metrics và latency.

**Không kiểm tra subgroup.** Accuracy tổng thể có thể che giấu suy giảm ở một domain/class.

**Không version hóa calibration data.** Không thể tái lập scale/zero point hoặc giải thích regression.

**Không có rollback.** Quantized artifact cần được so sánh và triển khai có kiểm soát với float baseline.

## 16. Bài tập thực hành

### Bài 1. Tính scale và zero point

Một activation có miền calibration \([-1.0, 3.0]\), dùng affine quantization unsigned 8-bit với \(q_{\min}=0\), \(q_{\max}=255\).

1. Tính scale theo min-max formula.
2. Tính zero point trước khi rounding.
3. Nêu cách clamp zero point vào miền integer.
4. Giải thích giá trị thực 0 được biểu diễn như thế nào.

### Bài 2. Chọn calibration set

Một image classifier được train trên ảnh 224×224, RGB, normalized bằng mean/std cố định. Production nhận ảnh từ ba loại camera, có cả điều kiện thiếu sáng và motion blur.

1. Nêu các tầng nên dùng để phân tầng calibration data.
2. Preprocessing nào phải giữ giống production?
3. Vì sao chỉ lấy ảnh rõ từ một camera là chưa đủ?
4. Có cần label để chạy MinMaxObserver không?

### Bài 3. Phân biệt hai kiểu calibration

Một nhóm gọi temperature scaling là “calibration” và dùng ECE để đánh giá PTQ.

1. Nêu mục tiêu của quantization calibration.
2. Nêu mục tiêu của probability calibration.
3. Metric hoặc thống kê nào phù hợp để đánh giá activation quantization?
4. Vì sao ECE không đo chất lượng scale/zero point?

### Bài 4. Chọn observer

Một layer có activation histogram tập trung gần 0 nhưng xuất hiện một số outlier rất lớn.

1. MinMaxObserver có thể gặp vấn đề gì?
2. HistogramObserver có thể giúp ở điểm nào?
3. Nếu clipping tail, rủi ro nào cần kiểm tra?
4. Vì sao vẫn phải đánh giá task metric sau convert?

### Bài 5. Lập kế hoạch PTQ

Mô hình float32 đã train xong và cần triển khai trên CPU. Hãy mô tả pipeline gồm backend, fusion, qconfig, prepare, calibration, convert, test và benchmark. Nêu cách lưu metadata để tái lập.

### Bài 6. Chẩn đoán suy giảm

Sau static PTQ, accuracy tổng giảm nhẹ nhưng một nhóm ảnh thiếu sáng giảm mạnh; latency chỉ cải thiện rất ít.

1. Nêu các nguyên nhân có thể.
2. Calibration set cần được xem xét thế nào?
3. Cần kiểm tra preprocessing, observer và operator coverage ra sao?
4. Nêu hai phương án fallback nếu PTQ không đạt yêu cầu.

### Gợi ý tự đối chiếu

**Bài 1.**

\[
s=\frac{3-(-1)}{255}=\frac{4}{255}\approx0.015686.
\]

Zero point trước rounding:

\[
z^*=0-\frac{-1}{s}
=\frac{255}{4}\approx63.75.
\]

Làm tròn thành 64 và clamp trong [0,255]. Giá trị thực 0 được biểu diễn bằng integer 64; dequantize cho \(s(64-64)=0\).

**Bài 2.**

Phân tầng theo camera, điều kiện sáng, blur và các lớp/scene quan trọng. Giữ đúng RGB, resize, normalization và dtype như production. Một camera/ảnh rõ không đại diện các miền activation của camera khác và ảnh thiếu sáng. MinMaxObserver chỉ cần input, không cần label.

**Bài 3.**

Quantization calibration ước lượng activation ranges và scale/zero point. Probability calibration làm confidence khớp tần suất đúng. Có thể đánh giá quantization bằng task metric, output error, clipping/saturation rate, layer-wise error và runtime metrics. ECE đo calibration xác suất dự đoán, không đo độ phù hợp của integer ranges.

**Bài 4.**

MinMaxObserver có thể bị outlier mở rộng range, làm giảm resolution ở vùng phổ biến. HistogramObserver có thể hỗ trợ chọn clipping range từ phân phối histogram. Clipping tail có thể làm mất tín hiệu quan trọng ở input hiếm. Cần kiểm tra task metrics trên cả mẫu thường và mẫu biên.

**Bài 5.**

Khóa float checkpoint, chọn CPU backend, fuse pattern, gán qconfig, prepare observers, chạy calibration inputs trong eval/inference mode, convert, so sánh với float trên test độc lập, benchmark trên CPU mục tiêu. Lưu model hash, PyTorch version, backend, qconfig, calibration dataset version, preprocessing, seed và metrics.

**Bài 6.**

Calibration thiếu ảnh thiếu sáng, preprocessing mismatch, outlier/clipping, layer nhạy hoặc backend thiếu kernel tối ưu đều có thể gây suy giảm. Bổ sung calibration examples đại diện; so sánh activation ranges và output errors theo subgroup. Nếu PTQ vẫn không đạt, thử mixed precision/giữ layer nhạy ở float hoặc QAT.

## 17. Checklist PTQ và calibration data

- **Khóa baseline:** lưu checkpoint float và task metrics.
- **Chọn target:** xác định runtime, CPU/GPU/mobile và quantized backend.
- **Kiểm tra operator support:** xác nhận các layer và fusion pattern được hỗ trợ.
- **Chọn scheme:** static, dynamic, weight-only; symmetric/asymmetric; per-tensor/per-channel.
- **Thiết kế calibration set:** đại diện nguồn, lớp, domain, điều kiện và long tail.
- **Giữ preprocessing:** cùng resize, normalization, tokenization, audio pipeline và input dtype.
- **Tách dữ liệu:** không dùng test để chọn quantization parameters.
- **Chọn observer:** MinMax, Histogram hoặc phương pháp clipping phù hợp.
- **Chạy calibration:** eval mode, inference mode, không backward/optimizer.
- **Convert:** xác nhận quantized operators và backend.
- **Đánh giá chất lượng:** task metrics, per-class/subgroup, output error và clipping.
- **Benchmark:** model size, memory, latency p50/p95 và throughput trên thiết bị thật.
- **Kiểm tra shift:** theo dõi activation range và production input drift.
- **Version hóa:** model, qconfig, backend, calibration set, preprocessing và runtime.
- **Rollback:** giữ float artifact và quy trình quay lại nếu quantized model suy giảm.

**Ghi nhớ:** Static PTQ dùng calibration data để observer ước lượng activation ranges, sau đó tính scale/zero point và convert model; calibration không cập nhật trọng số và thường không cần label. Chất lượng calibration phụ thuộc mức độ đại diện của dữ liệu production và preprocessing phải nhất quán. MinMax đơn giản nhưng nhạy với outlier; histogram hoặc clipping methods có thể hữu ích nhưng phải đánh giá lại trên task. Dynamic và weight-only quantization có yêu cầu khác static PTQ. Chỉ chọn quantized model sau khi kiểm tra đồng thời chất lượng dự đoán, operator support, latency, memory và hành vi trên các nhóm input quan trọng.

