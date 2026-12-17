# Quantization-aware training và đánh đổi chất lượng

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Nén mô hình  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào huấn luyện có nhận biết lượng tử hóa (Quantization-aware Training, QAT), cách mô phỏng sai số số học độ chính xác thấp và đánh đổi giữa chất lượng, kích thước, độ trễ cùng hiệu năng triển khai.

Quantization chuyển trọng số và/hoặc activation từ biểu diễn dấu phẩy động sang số nguyên có ít bit hơn, thường là INT8. Mô hình có thể giảm dung lượng lưu trữ, băng thông bộ nhớ và chi phí tính toán nếu phần cứng có kernel quantized phù hợp. Tuy nhiên, làm tròn và clipping tạo sai số; một số mạng nhạy với sai số này và có thể giảm accuracy hoặc metric nhiệm vụ đáng kể.

Post-training quantization (PTQ) lượng tử hóa mô hình sau khi đã huấn luyện, thường dùng calibration data để ước lượng dải activation. QAT đưa mô phỏng lượng tử hóa vào forward pass trong quá trình fine-tune hoặc training, nhờ đó optimizer có thể điều chỉnh trọng số để mô hình chịu được sai số lượng tử hóa. QAT thường hữu ích khi PTQ làm giảm chất lượng vượt ngưỡng chấp nhận, nhưng đòi hỏi dữ liệu huấn luyện, compute, quy trình triển khai và đánh giá kỹ hơn.

Bài học đi từ công thức affine quantization, scale, zero-point và quantization granularity đến observers, fake quantization và Straight-through Estimator. Các ví dụ PyTorch minh họa QAT eager-mode cho CNN, cách chuẩn bị mô hình, huấn luyện, đóng băng observer và convert sang quantized inference. Phần đánh đổi phân tích riêng chất lượng dự đoán, model size, latency, throughput, memory và mức hỗ trợ của thiết bị đích.

Sau bài này, người học có thể:

1. Giải thích quantization, scale, zero-point, clipping và rounding.
2. Phân biệt weight quantization, activation quantization, per-tensor và per-channel.
3. So sánh PTQ với QAT và chọn cách tiếp cận phù hợp.
4. Giải thích observer, fake quantization và gradient approximation trong QAT.
5. Xây dựng một quy trình QAT cơ bản bằng PyTorch.
6. Đánh giá ảnh hưởng của bit-width, calibration data và quantization granularity.
7. Đo chất lượng, model size, latency, throughput và memory trên target hardware.
8. Phát hiện trường hợp mô hình đã fake-quant nhưng inference vẫn chạy bằng floating point.
9. Phân tích kết quả và lựa chọn trade-off phù hợp với yêu cầu triển khai.

## 1. Quantization trong nén mô hình

### 1.1. Vì sao giảm độ chính xác số học?

Một mô hình FP32 dùng 32 bit cho mỗi trọng số. Nếu lưu trọng số bằng INT8, phần dữ liệu trọng số lý thuyết còn khoảng một phần tư. Với mô hình có hàng trăm triệu tham số, giảm dung lượng có thể:

- Giảm kích thước checkpoint và chi phí lưu trữ.
- Giảm lượng dữ liệu phải đọc từ bộ nhớ khi inference.
- Tăng khả năng đưa mô hình vào thiết bị có RAM/VRAM hạn chế.
- Tăng throughput hoặc giảm năng lượng nếu phần cứng hỗ trợ integer arithmetic hiệu quả.

Các lợi ích này không tự động xuất hiện chỉ vì trọng số được lưu dưới dạng INT8. Runtime phải có quantized operators tương ứng; nếu phần lớn phép toán fallback về FP32 hoặc cần chuyển đổi dtype liên tục, latency có thể không cải thiện.

### 1.2. Những thành phần có thể lượng tử hóa

| Thành phần | Nội dung | Ví dụ |
|---|---|---|
| Weights | Tham số học được của layer | Conv2d, Linear |
| Activations | Tensor trung gian trong forward | Feature maps, hidden states |
| Bias | Hệ số cộng trong layer | Conv/Linear bias |
| Gradients | Đại lượng dùng cập nhật tham số | Thường vẫn tính bằng floating point trong QAT |
| Optimizer states | Momentum, variance và trạng thái optimizer | Thường giữ độ chính xác cao khi QAT |

Trong pipeline INT8 phổ biến, weights và activations được quantize, phép nhân tích lũy thường dùng accumulator có độ rộng lớn hơn, ví dụ INT32. Bias có thể được biểu diễn theo scale kết hợp của input activation và weight. Chi tiết phụ thuộc backend và operator.

### 1.3. Weight-only, dynamic và static quantization

- **Weight-only quantization:** lượng tử hóa weights; activation có thể vẫn là floating point. Thường hữu ích cho mô hình lớn hoặc thiết bị có kernel weight-only.
- **Dynamic quantization:** weights được lượng tử hóa trước, dải activation được xác định động trong lúc chạy cho một số operator. Thường dễ áp dụng cho một số mô hình Linear/RNN.
- **Static quantization:** weights và activations dùng quantization parameters đã xác định trước; calibration hoặc QAT cung cấp scale/zero-point cho activation.

QAT thường nhắm đến static quantization: mô hình được huấn luyện với fake quant nodes mô phỏng định dạng mà runtime sẽ dùng.

## 2. Công thức affine quantization

### 2.1. Scale và zero-point

Một giá trị thực \(x\) được ánh xạ sang số nguyên \(q\):

\[
q=\operatorname{clamp}\left(
\operatorname{round}\left(\frac{x}{s}\right)+z,
q_{\min},q_{\max}
\right),
\]

trong đó:

- \(s>0\) là scale.
- \(z\) là zero-point nguyên.
- \(q_{\min},q_{\max}\) là giới hạn biểu diễn.
- clamp cắt giá trị nằm ngoài dải biểu diễn.

Khi chuyển ngược về miền thực:

\[
\hat x=s(q-z).
\]

Giá trị \(\hat x\) là xấp xỉ lượng tử hóa của \(x\). Sai số lượng tử hóa:

\[
e_q=\hat x-x.
\]

### 2.2. Vì sao cần zero-point?

Zero-point giúp biểu diễn số 0 thực chính xác trong miền số nguyên. Với quantization bất đối xứng, zero-point có thể khác 0 để tận dụng dải biểu diễn khi dữ liệu không phân bố cân xứng quanh 0.

Với quantization đối xứng, zero-point thường bằng 0 đối với số nguyên có dấu. Dải integer thực tế có thể là \([-127,127]\), \([-128,127]\) hoặc cấu hình backend khác; cần dùng đúng convention của runtime.

### 2.3. Chọn scale từ dải dữ liệu

Giả sử dải thực được chọn là \([x_{\min},x_{\max}]\), dải integer là \([q_{\min},q_{\max}]\). Một lựa chọn affine cơ bản:

\[
s=\frac{x_{\max}-x_{\min}}{q_{\max}-q_{\min}},
\]

\[
z=\operatorname{round}\left(
q_{\min}-\frac{x_{\min}}{s}
\right),
\]

sau đó giới hạn zero-point vào dải integer hợp lệ.

Đây là cách tính cơ bản; observer và backend có thể dùng quy tắc đối xứng, làm tròn hoặc clipping khác.

### 2.4. Rounding và clipping

Rounding ánh xạ giá trị thực về mức integer gần nhất. Clipping xử lý giá trị vượt dải:

- Nếu \(x\) lớn hơn dải trên, giá trị được đưa về \(q_{\max}\).
- Nếu \(x\) nhỏ hơn dải dưới, giá trị được đưa về \(q_{\min}\).

Clipping quá mạnh làm mất thông tin ở phần đuôi phân phối. Dải quá rộng làm độ phân giải trong vùng thường gặp giảm. Chọn dải là một trade-off giữa clipping error và rounding error.

### 2.5. Ví dụ số

Giả sử dùng quantization đối xứng INT8 với scale \(s=0,02\), zero-point \(z=0\), và \(x=0,309\):

\[
q=\operatorname{round}(0,309/0,02)=15,
\]

\[
\hat x=0,02\times15=0,30.
\]

Sai số là \(-0,009\). Ví dụ tránh trường hợp đúng điểm giữa hai mức lượng tử hóa, vì cách xử lý ties có thể phụ thuộc quy tắc rounding của implementation. Nếu \(x=3,0\) nhưng dải biểu diễn chỉ đến khoảng \(2,54\), giá trị sẽ bị clipping và sai số lớn hơn.

## 3. Quantization granularity

### 3.1. Per-tensor quantization

Một scale và zero-point được dùng cho toàn bộ tensor. Cách này đơn giản, ít metadata và thường dễ triển khai. Tuy nhiên, nếu các channel có dải giá trị rất khác nhau, một scale chung có thể làm một số channel bị clipping hoặc dùng không hết độ phân giải.

### 3.2. Per-channel quantization

Mỗi channel có scale riêng, thường áp dụng cho weights của Conv2d hoặc Linear. Với convolution, trục output channel thường là trục quantization per-channel. Cách này giúp giữ độ phân giải tốt hơn khi các filter có magnitude khác nhau.

Đổi lại, runtime cần hỗ trợ per-channel quantization và metadata scale theo channel. Không phải mọi operator hoặc accelerator đều hỗ trợ cùng một granularity.

### 3.3. Group-wise quantization

Group-wise quantization chia tensor thành các nhóm nhỏ, mỗi nhóm có scale riêng. Nó là lựa chọn trung gian giữa per-tensor và per-channel, thường gặp trong mô hình lớn hoặc weight-only quantization. Kích thước nhóm ảnh hưởng cả sai số lẫn chi phí metadata.

### 3.4. Activation quantization

Activation thường biến đổi theo input và layer, nên dải giá trị có thể thay đổi giữa batches. Static quantization cần observer/calibration hoặc QAT để ước lượng dải phù hợp. Activation quantization per-tensor thường phổ biến hơn do yêu cầu kernel và layout.

### 3.5. So sánh granularity

| Granularity | Scale | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Per-tensor | Một scale cho tensor | Đơn giản, ít metadata | Nhạy với channel có dải khác biệt |
| Per-channel | Một scale mỗi channel | Giữ chất lượng weights tốt hơn trong nhiều CNN | Cần kernel hỗ trợ và thêm metadata |
| Group-wise | Một scale mỗi nhóm | Cân bằng độ chính xác và chi phí | Phức tạp hơn, phụ thuộc kích thước nhóm |

## 4. Sai số lượng tử hóa và ảnh hưởng đến chất lượng

### 4.1. Rounding error

Khi không clipping, sai số rounding thường bị giới hạn bởi khoảng lượng tử hóa. Với quantization đều có step size \(s\), sai số tuyệt đối lý tưởng thường không vượt quá khoảng \(s/2\), tùy quy tắc tie-breaking và cách ánh xạ.

Sai số nhỏ ở một tensor riêng lẻ có thể lan truyền qua nhiều layer và thay đổi logits cuối. Tác động phụ thuộc độ nhạy của mô hình và phân phối input.

### 4.2. Clipping error

Clipping xuất hiện khi dữ liệu nằm ngoài dải observer đã chọn. Một vài activation outlier có thể kéo dải quantization rộng ra, làm các giá trị thường gặp có ít mức integer hơn. Ngược lại, clipping quá mạnh làm mất thông tin outlier có ích.

### 4.3. Accumulation error

Trong phép nhân ma trận/convolution quantized, nhiều tích được cộng dồn. Accumulator thường có độ rộng lớn hơn input quantization để giảm nguy cơ overflow. Tuy vậy, scale, zero-point, bias conversion và requantization giữa các layer vẫn ảnh hưởng kết quả.

### 4.4. Error propagation

Sai số ở layer đầu có thể thay đổi activation distribution ở các layer sau. Vì vậy, chỉ kiểm tra sai số weights là chưa đủ. Nên so sánh activation ranges, saturation rate và output logits qua nhiều layer.

### 4.5. Độ nhạy theo kiến trúc và nhiệm vụ

Mức nhạy quantization khác nhau:

- CNN có thể chịu INT8 tốt nếu dùng per-channel weights và QAT hợp lý.
- Transformer có thể nhạy với outlier activation ở attention, normalization hoặc projection layers.
- RNN có thể tích lũy sai số theo thời gian.
- Mô hình audio/time-series có thể nhạy với tín hiệu biên độ nhỏ hoặc sự kiện hiếm.
- Graph model có thể nhạy với node/degree distributions và các layer aggregation.

Không có quy tắc rằng mọi kiến trúc đều giảm cùng một lượng accuracy khi chuyển FP32 sang INT8.

## 5. PTQ và QAT

### 5.1. Post-training quantization

PTQ thực hiện sau khi mô hình đã huấn luyện:

1. Nạp checkpoint floating-point.
2. Chọn quantization scheme và target backend.
3. Dùng calibration data để ước lượng activation ranges nếu cần.
4. Convert model sang quantized representation.
5. Đánh giá chất lượng và hiệu năng.

PTQ nhanh, chi phí thấp và thường là bước thử đầu tiên. Nếu accuracy drop nhỏ, QAT có thể không cần thiết.

### 5.2. Quantization-aware training

QAT thêm fake quantization vào forward graph trong lúc training hoặc fine-tune. Weights và activations được mô phỏng như thể đã lượng tử hóa, nhưng tensor thường vẫn được lưu/tính bằng floating point trong quá trình huấn luyện.

Optimizer cập nhật weights dựa trên loss của forward đã mô phỏng quantization. Nhờ đó, mô hình có thể điều chỉnh tham số để giảm tác động của rounding và clipping trong inference quantized.

### 5.3. Bảng so sánh

| Tiêu chí | PTQ | QAT |
|---|---|---|
| Thời điểm | Sau training | Trong training/fine-tuning |
| Cần dữ liệu training | Không nhất thiết; cần calibration data cho static activation quantization | Thường cần dữ liệu đại diện và labels/loss phù hợp |
| Compute bổ sung | Thấp | Cao hơn |
| Khả năng phục hồi accuracy | Phụ thuộc mô hình và calibration | Có thể tốt hơn khi mô hình nhạy quantization |
| Độ phức tạp | Thấp hơn | Cao hơn |
| Tính phù hợp | Mô hình chịu quantization tốt | PTQ giảm chất lượng quá mức hoặc cần tối ưu sát target |

QAT không bảo đảm khôi phục toàn bộ chất lượng FP32. Nó chỉ tối ưu trong điều kiện mô phỏng và dữ liệu được cung cấp.

### 5.4. Quyết định có cần QAT không

Một quy trình hợp lý:

1. Đo baseline FP32.
2. Thử PTQ với calibration set đại diện.
3. Nếu metric vẫn trong giới hạn, dùng PTQ và xác nhận trên target hardware.
4. Nếu metric giảm quá mức, phân tích layer/activation nhạy.
5. Thử per-channel weights, clipping/calibration khác hoặc mixed precision.
6. Nếu vẫn chưa đạt, dùng QAT để fine-tune.

Không nên dùng QAT chỉ vì nó phức tạp hơn hoặc có vẻ tiên tiến hơn PTQ.

## 6. QAT hoạt động như thế nào?

### 6.1. Fake quantization

Fake quantization mô phỏng bước quantize rồi dequantize:

\[
x_{\mathrm{fake}}=
s\left(
\operatorname{clamp}
\left(
\operatorname{round}(x/s)+z,
q_{\min},q_{\max}
\right)-z
\right).
\]

Tensor đầu ra vẫn có dtype floating point, nhưng các giá trị bị ràng buộc theo lưới lượng tử hóa. Điều này cho phép forward mô phỏng sai số trong khi autograd vẫn có thể tính gradient xấp xỉ.

### 6.2. Observer

Observer theo dõi phân phối hoặc dải giá trị để ước lượng scale và zero-point. Các cách phổ biến:

- MinMax observer: theo dõi cực tiểu/cực đại.
- MovingAverageMinMax observer: làm trơn dải qua batches.
- Histogram observer: dùng histogram để chọn dải theo tiêu chí sai số.

Observer có thể được dùng cho weights hoặc activations. Cách chọn observer ảnh hưởng clipping và quantization error.

### 6.3. Straight-through Estimator

Rounding không khả vi tại các điểm rời rạc, và gradient thông thường gần như bằng 0 ở hầu hết vị trí. QAT thường dùng Straight-through Estimator (STE) để truyền gradient xấp xỉ qua fake quant.

Một mô hình đơn giản:

\[
\frac{\partial x_{\mathrm{fake}}}{\partial x}
\approx
\begin{cases}
1,& x\text{ nằm trong dải không clipping},\\
0,& x\text{ nằm ngoài dải}.
\end{cases}
\]

Đây là gradient surrogate, không phải đạo hàm chính xác của phép rounding. Nó cho phép optimizer điều chỉnh weights dù forward dùng quantization simulation.

### 6.4. Observer và fake quant có vai trò khác nhau

- Observer ước lượng quantization parameters.
- Fake quant áp dụng quantize-dequantize simulation trong forward.
- STE định nghĩa cách gradient đi qua phép lượng tử hóa không khả vi.

Không nên nhầm observer với module thực hiện phép tính quantized trong inference.

### 6.5. Freeze observer và BatchNorm

Trong QAT, observer có thể cập nhật ranges khi phân phối activation thay đổi. Gần cuối training, có thể đóng băng observer để scale/zero-point ổn định. Với các block Conv-BatchNorm, running statistics của BatchNorm cũng cần được quản lý theo lịch training phù hợp; cập nhật quá muộn có thể làm sai khác giữa fake-quant training và inference.

## 7. Quy trình QAT tổng quát

### 7.1. Bước 1: xác định target

Trước khi sửa model, xác định:

- Target device và runtime.
- Quantized backend.
- INT8 signed/unsigned hoặc bit-width khác.
- Static, dynamic hay weight-only quantization.
- Operator nào được hỗ trợ.
- Giới hạn accuracy/latency/memory.

Backend quyết định kernel và quantization scheme có thể triển khai.

### 7.2. Bước 2: đo baseline floating-point

Lưu checkpoint, metric validation/test, model size, latency, throughput và peak memory trên target hardware. Nếu không có baseline đo trong cùng điều kiện, không thể định lượng trade-off.

### 7.3. Bước 3: chuẩn bị calibration data

Calibration data phải đại diện cho input thực tế:

- Bao phủ class hoặc domain phổ biến.
- Có các dải giá trị và tình huống khó.
- Dùng cùng preprocessing với production.
- Không lấy test labels để tune quantization.

Với QAT, training/fine-tuning data phải phản ánh phân phối triển khai; validation/test được giữ riêng để đánh giá.

### 7.4. Bước 4: fuse module

Gộp các pattern như Conv-BatchNorm-ReLU hoặc Linear-BatchNorm-ReLU nếu backend hỗ trợ. Fusion giảm số operator và có thể cải thiện hiệu năng, đồng thời thay đổi cách biểu diễn module trong QAT.

### 7.5. Bước 5: gắn QAT configuration

Chọn qconfig và observer phù hợp backend. Chuẩn bị fake quant modules trước khi training. Kiểm tra model graph sau prepare để xác nhận đúng module được quan sát.

### 7.6. Bước 6: fine-tune

Thường dùng learning rate thấp hơn training ban đầu, theo dõi validation metric, saturation và activation ranges. Đặt lịch freeze observer/BatchNorm có kiểm soát.

### 7.7. Bước 7: convert và benchmark

Chuyển fake-quant model sang quantized model bằng convert. Sau đó chạy trên target runtime, xác minh operator coverage, dtype thực tế, latency và chất lượng. Fake-quant model chạy bằng float không phải bằng chứng đã đạt INT8 speedup.

## 8. PyTorch: mô hình CNN sẵn sàng cho QAT

Ví dụ dưới đây dùng eager-mode quantization trong torch.ao.quantization để minh họa cấu trúc QuantStub/DeQuantStub và Conv-BN-ReLU fusion. API quantization của PyTorch đang được phát triển theo hướng mới; cần đối chiếu phiên bản framework và backend mục tiêu trước khi dùng trong dự án thực tế.

### 8.1. Định nghĩa model

~~~python
import torch
from torch import nn
from torch.ao.quantization import QuantStub, DeQuantStub

class SmallQATCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.quant = QuantStub()

        self.conv1 = nn.Conv2d(
            3, 32, kernel_size=3, padding=1, bias=False
        )
        self.bn1 = nn.BatchNorm2d(32)
        self.relu1 = nn.ReLU(inplace=False)

        self.conv2 = nn.Conv2d(
            32, 64, kernel_size=3, stride=2,
            padding=1, bias=False
        )
        self.bn2 = nn.BatchNorm2d(64)
        self.relu2 = nn.ReLU(inplace=False)

        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.fc = nn.Linear(64, num_classes)
        self.dequant = DeQuantStub()

    def forward(self, x):
        x = self.quant(x)
        x = self.relu1(self.bn1(self.conv1(x)))
        x = self.relu2(self.bn2(self.conv2(x)))
        x = self.pool(x)
        x = torch.flatten(x, 1)
        x = self.fc(x)
        return self.dequant(x)
~~~

QuantStub và DeQuantStub đánh dấu ranh giới giữa float input/output với phần model được lượng tử hóa. Trong convert, chúng được thay bằng quantize/dequantize modules tương ứng theo backend.

### 8.2. Fuse và prepare QAT

~~~python
import torch
import torch.ao.quantization as quantization

def prepare_small_cnn_for_qat(model, backend="fbgemm"):
    supported = torch.backends.quantized.supported_engines
    if backend not in supported:
        raise ValueError(
            f"Backend {backend} is not supported. "
            f"Available backends: {supported}"
        )

    torch.backends.quantized.engine = backend
    model.train()

    quantization.fuse_modules(
        model,
        [
            ["conv1", "bn1", "relu1"],
            ["conv2", "bn2", "relu2"],
        ],
        inplace=True,
    )

    model.qconfig = quantization.get_default_qat_qconfig(backend)
    quantization.prepare_qat(model, inplace=True)
    return model
~~~

Backend fbgemm thường dùng cho CPU x86 trong các ví dụ eager-mode; qnnpack thường phù hợp một số thiết bị ARM. Backend thực tế và danh sách engine được hỗ trợ phụ thuộc bản build PyTorch. Không giả định một backend có mặt trên mọi máy.

### 8.3. Kiểm tra fake quant modules

~~~python
def list_fake_quant_modules(model):
    for module_name, module in model.named_modules():
        if isinstance(
            module,
            torch.ao.quantization.FakeQuantize,
        ):
            print(
                module_name,
                "scale=", module.scale.detach().cpu(),
                "zero_point=", module.zero_point.detach().cpu(),
                "observer_enabled=", module.observer_enabled,
            )
~~~

Các module và thuộc tính quan sát có thể khác theo phiên bản PyTorch. Dùng đoạn này để kiểm tra mô hình đã được prepare và observer có hoạt động; không dùng tên module làm bảo đảm operator sẽ được quantize khi convert.

## 9. Huấn luyện và đóng băng observer

### 9.1. QAT fine-tuning loop

~~~python
def train_qat_epoch(model, loader, optimizer, criterion, device):
    model.train()
    total_loss = torch.zeros((), device=device)
    total_examples = 0

    for inputs, targets in loader:
        inputs = inputs.to(device)
        targets = targets.to(device)

        optimizer.zero_grad(set_to_none=True)
        logits = model(inputs)
        loss = criterion(logits, targets)
        loss.backward()
        optimizer.step()

        batch_size = inputs.size(0)
        total_loss += loss.detach() * batch_size
        total_examples += batch_size

    return (total_loss / max(total_examples, 1)).item()
~~~

Ví dụ giả định model, loader, optimizer và criterion đã được tạo đúng. QAT thường bắt đầu từ pretrained FP32 checkpoint rồi fine-tune; learning rate và số epoch cần được chọn qua validation.

### 9.2. Lịch freeze observer

~~~python
def maybe_freeze_observers(model, epoch, freeze_epoch):
    if epoch >= freeze_epoch:
        model.apply(torch.ao.quantization.disable_observer)
~~~

Sau khi freeze observer, fake quant vẫn có thể hoạt động nhưng scale/zero-point không tiếp tục cập nhật. Chọn freeze_epoch dựa trên độ ổn định của activation ranges và validation results, không dùng một mốc cố định cho mọi bài toán.

### 9.3. Ghép các bước QAT

~~~python
def run_qat_finetuning(
    model,
    train_loader,
    optimizer,
    criterion,
    device,
    num_epochs,
    freeze_epoch,
):
    # Move model to device before creating the optimizer.
    history = []

    for epoch in range(num_epochs):
        train_loss = train_qat_epoch(
            model,
            train_loader,
            optimizer,
            criterion,
            device,
        )
        maybe_freeze_observers(
            model,
            epoch,
            freeze_epoch,
        )
        history.append({
            "epoch": epoch,
            "train_loss": train_loss,
        })

    return model, history

# Khởi tạo từ checkpoint FP32 đã load:
# qat_model = prepare_small_cnn_for_qat(fp32_model, backend="fbgemm")
# qat_model = qat_model.to(device)
# optimizer = torch.optim.SGD(qat_model.parameters(), lr=1e-4, momentum=0.9)
# qat_model, history = run_qat_finetuning(
#     qat_model, train_loader, optimizer, criterion,
#     device, num_epochs=10, freeze_epoch=7
# )
# quantized_model = convert_qat_model(qat_model, backend="fbgemm")
~~~

Trong ví dụ, observer được freeze sau khi hoàn tất epoch có chỉ số bằng freeze_epoch. Với lịch khác, có thể freeze trước epoch đó hoặc theo số optimizer steps; phải ghi rõ quy ước và đánh giá validation ở từng giai đoạn.

### 9.4. BatchNorm statistics

Với fused Conv-BN QAT modules, PyTorch có thể cung cấp hàm freeze BN statistics trong intrinsic QAT modules. Cách gọi phụ thuộc phiên bản và cấu trúc module. Cần kiểm tra module thực tế sau fusion và dùng API tương ứng; không gọi freeze BN cho model không có QAT BatchNorm module.

### 9.5. Validation trong QAT

Đánh giá ở eval mode:

~~~python
@torch.no_grad()
def evaluate_float_or_fake_quant(model, loader, device):
    model.eval()
    correct = torch.zeros((), dtype=torch.long, device=device)
    total = 0

    for inputs, targets in loader:
        inputs = inputs.to(device)
        targets = targets.to(device)
        logits = model(inputs)
        predictions = logits.argmax(dim=1)
        correct += (predictions == targets).sum()
        total += targets.numel()

    return (correct.float() / max(total, 1)).item()
~~~

Nếu model đang ở QAT state, validation ở eval mode vẫn dùng fake quant modules để mô phỏng lượng tử hóa. Đây là metric của mô hình mô phỏng, chưa phải hiệu năng inference của quantized backend sau convert.

## 10. Convert sang quantized inference

### 10.1. Convert

~~~python
def convert_qat_model(qat_model, backend="fbgemm"):
    torch.backends.quantized.engine = backend
    qat_model = qat_model.cpu().eval()
    quantized_model = torch.ao.quantization.convert(
        qat_model,
        inplace=False,
    )
    return quantized_model
~~~

Ví dụ này nhắm đến quantized CPU inference. Với accelerator khác, cần dùng export/conversion flow và runtime được nhà cung cấp hỗ trợ. Không phải mọi layer trong model đều có quantized kernel trên mọi backend.

### 10.2. Kiểm tra operator sau convert

~~~python
def print_quantized_modules(model):
    for name, module in model.named_modules():
        if "Quantized" in module.__class__.__name__:
            print(name, module.__class__.__name__)
~~~

Kiểm tra thêm graph hoặc profiler trace để xác định các phép toán có thực sự chạy bằng quantized kernels. Tên module là một tín hiệu sơ bộ; operator fallback, dequantize/requantize và backend dispatch vẫn cần kiểm tra.

### 10.3. Đánh giá quantized model

Sau convert, chạy evaluation trên CPU/target runtime với cùng preprocessing và test split như baseline. So sánh logits, accuracy hoặc metric nhiệm vụ, latency, throughput và memory. Không dùng kết quả validation của fake-quant model để thay thế kết quả của converted model.

## 11. Calibration và dữ liệu đại diện

### 11.1. Calibration set

Calibration set dùng để ước lượng activation ranges trong PTQ và có thể hỗ trợ kiểm tra phân phối cho QAT. Nó cần phản ánh input production, bao gồm preprocessing, resolution, sequence length và các tình huống phổ biến.

### 11.2. Kích thước calibration

Nhiều samples hơn không tự động tốt hơn nếu dữ liệu không đại diện. Một tập nhỏ nhưng bao phủ tốt có thể hữu ích hơn tập lớn bị lệch domain. Cần kiểm tra activation ranges khi thay đổi calibration samples.

### 11.3. Distribution shift

Nếu production input có độ sáng, noise, độ dài chuỗi hoặc ngôn ngữ khác calibration/training data, activation ranges có thể vượt dải đã học. Hệ quả là clipping và accuracy drop. Đánh giá thêm trên domain shift hợp lệ.

### 11.4. Không dùng test set để chọn quantization

Calibration, observer selection, clipping threshold và hyperparameters cần được chọn bằng training/validation data. Test set được giữ cho đánh giá cuối. Nếu repeatedly tune trên test, metric test không còn là estimate độc lập.

## 12. Mixed precision và selective quantization

### 12.1. Không nhất thiết mọi layer đều INT8

Một số layer có thể nhạy quantization hơn phần còn lại. Có thể giữ một số operator ở FP16/BF16/FP32 trong khi quantize phần lớn mạng. Cách này gọi là mixed precision hoặc selective quantization.

### 12.2. Layer sensitivity analysis

Thử lượng tử hóa từng nhóm layer hoặc tạm giữ layer ở floating point, sau đó đo:

- Thay đổi task metric.
- Activation saturation.
- Logit error.
- Latency và memory.

Chọn layer giữ độ chính xác cao dựa trên cả chất lượng lẫn chi phí runtime; mỗi float island có thể thêm cast hoặc cản trở kernel fusion.

### 12.3. First/last layers

Input stem, embedding, output projection hoặc classifier head đôi khi nhạy với quantization. Không mặc định phải giữ chúng ở FP32; hãy đo theo kiến trúc và backend.

### 12.4. Transformer và outlier activations

Một số Transformer có activation outliers ở projection hoặc attention-related tensors. Per-channel weights không tự giải quyết mọi activation outlier. Có thể cần clipping, group-wise schemes, smooth scaling hoặc precision cao hơn ở một số tensor.

### 12.5. Quantization của mô hình lớn

Với LLM, weight-only INT8/INT4, group-wise quantization và activation quantization có yêu cầu kernel khác nhau. QAT đầy đủ cho mô hình lớn có chi phí đáng kể; các phương pháp QAT/finetuning chuyên biệt có thể được dùng để cải thiện chất lượng. Không suy rộng ví dụ CNN eager-mode thành quy trình triển khai LLM hoàn chỉnh.

## 13. Đánh đổi chất lượng và hiệu năng

### 13.1. Chất lượng nhiệm vụ

Đo đúng metric theo tác vụ:

- Classification: accuracy, F1, AUROC.
- Detection: mAP và recall.
- Segmentation: mIoU, Dice.
- Language modeling: perplexity hoặc task score.
- Speech: WER/CER.
- Time series: MAE, RMSE hoặc metric vận hành.
- Graph: accuracy, F1 hoặc ranking metric.

Không chỉ báo training loss. Quantization có thể giữ loss trung bình nhưng làm giảm chất lượng ở nhóm hiếm hoặc lớp khó.

### 13.2. Model size

Với \(N\) weights, kích thước raw weights gần:

\[
M=N\times\frac{b_{\mathrm{bits}}}{8}.
\]

Chuyển FP32 sang INT8 có thể giảm raw weight storage xấp xỉ 4 lần; FP16 sang INT8 xấp xỉ 2 lần. Model file thực tế còn metadata, scales, zero-points, graph, bias và các tensor chưa quantize.

### 13.3. Latency

Đo latency sau warmup, tách preprocessing và model execution nếu phù hợp. Báo p50 và p95, batch size, input shape, thread count và thiết bị. Batch size nhỏ thường phản ánh latency tương tác; batch lớn phản ánh throughput.

### 13.4. Throughput

Throughput là số samples/tokens/frames xử lý trên một đơn vị thời gian. INT8 có thể tăng throughput khi hardware hỗ trợ integer kernels và memory bandwidth là bottleneck. Nếu workload bị giới hạn bởi data loading, CPU hoặc các operator float, cải thiện có thể nhỏ.

### 13.5. Memory và energy

Đo peak memory, activation memory, weight storage và energy/power nếu thiết bị cung cấp số liệu. Quantization có thể giảm weight memory nhưng activation buffers, workspace và runtime overhead vẫn đáng kể.

### 13.6. Bảng trade-off

| Lựa chọn | Chất lượng | Kích thước | Latency/throughput | Khi phù hợp |
|---|---|---|---|---|
| FP32 | Thường là baseline chất lượng | Lớn | Phụ thuộc hardware | Accuracy ưu tiên, debug/reference |
| FP16/BF16 | Thường giữ chất lượng tốt nếu hỗ trợ | Nhỏ hơn FP32 | Tốt trên accelerator phù hợp | GPU/accelerator hỗ trợ floating-point thấp |
| INT8 PTQ | Có thể giảm metric tùy mô hình | Raw weights nhỏ | Có thể nhanh hơn nếu có kernel | Model chịu quantization và cần triển khai nhanh |
| INT8 QAT | Có thể phục hồi một phần accuracy so với PTQ | Tương tự INT8 runtime | Có thể nhanh nếu backend tối ưu | PTQ chưa đạt quality target |
| INT4/weight-only | Có thể giảm chất lượng nếu mô hình nhạy | Rất nhỏ | Phụ thuộc kernel chuyên dụng | Mô hình lớn, giới hạn bộ nhớ |
| Mixed precision | Giữ layer nhạy ở độ chính xác cao | Trung gian | Phụ thuộc float islands | Cần cân bằng chất lượng và tốc độ |

### 13.7. Chất lượng không chỉ là accuracy trung bình

Phân tích:

- Per-class/per-domain metrics.
- Calibration của confidence scores.
- Robustness với noise và distribution shift.
- Worst-group performance.
- Rare events và safety-critical cases.

QAT có thể giữ accuracy tổng nhưng vẫn làm một nhóm nhỏ suy giảm đáng kể.

## 14. Thiết kế thí nghiệm so sánh PTQ và QAT

### 14.1. Các cấu hình cần so sánh

Một thí nghiệm tối thiểu có thể gồm:

1. FP32 baseline.
2. PTQ INT8 per-tensor.
3. PTQ INT8 per-channel weights.
4. QAT INT8 với cấu hình backend mục tiêu.
5. Mixed precision nếu có layer nhạy.

Giữ cùng model architecture, dataset split và evaluation protocol.

### 14.2. Kiểm soát biến

Ghi rõ:

- Checkpoint khởi tạo.
- Training/fine-tuning data và seed.
- Calibration samples.
- Qconfig, observer, bit-width và granularity.
- Learning rate, epochs và freeze schedule.
- Backend, runtime, hardware và compiler.
- Input shape, batch size và threading.

### 14.3. Đo chất lượng

Đánh giá FP32, fake-quant và converted quantized model trên cùng validation/test split. Báo absolute metric và delta so với FP32:

\[
\Delta Q=Q_{\mathrm{quantized}}-Q_{\mathrm{FP32}}.
\]

Với metric mà giá trị thấp là tốt, ví dụ WER hoặc RMSE, cần diễn giải dấu theo đúng chiều metric.

### 14.4. Đo latency công bằng

Đo trên target device, cùng runtime, warmup, input shape, batch size và thread count. Dùng cùng cách đồng bộ timer. Báo p50/p95, throughput và peak memory. Tránh so sánh FP32 trên GPU với INT8 trên CPU rồi quy toàn bộ chênh lệch cho quantization.

### 14.5. Lặp lại và độ bất định

Chạy nhiều lần nếu runtime có biến thiên đáng kể. Với training QAT, dùng nhiều training seeds hoặc ít nhất ghi seed và variance. Với inference latency, đo đủ iterations sau warmup và báo phân phối, không chỉ một lần chạy.

## 15. Phân tích layer sensitivity

### 15.1. So sánh activation ranges

Ghi min/max, percentile và saturation ratio của activation ở các layer quan trọng. Saturation ratio:

\[
r_{\mathrm{sat}}=
\frac{\#\{x:x<x_{\min}\ \text{hoặc}\ x>x_{\max}\}}
{\#\text{elements}}.
\]

Tỷ lệ saturation cao có thể cho thấy quantization range không phù hợp. Tuy nhiên, saturation thấp không bảo đảm layer không nhạy với rounding.

### 15.2. Logit deviation

Với output logits FP32 \(z\) và quantized \(\hat z\), có thể tính:

\[
\operatorname{MAE}_{\mathrm{logit}}
=\frac1C\sum_{c=1}^{C}|z_c-\hat z_c|.
\]

Ngoài MAE, xem cosine similarity, top-1 agreement và margin change giữa top classes.

### 15.3. Layer-wise ablation

Thử giữ một layer hoặc block ở floating point trong khi phần còn lại quantized. Nếu metric phục hồi đáng kể, layer đó có thể nhạy. Nhưng float island thêm conversion overhead, nên phải đo latency end-to-end sau khi giữ layer.

### 15.4. Chọn granularity

Nếu weights giữa các output channels có magnitude khác biệt, per-channel quantization có thể giảm error. Nếu activation có outliers, thử observer/clipping khác hoặc precision cao hơn. Mỗi thay đổi cần validation và benchmark lại.

## 16. Lỗi thường gặp khi triển khai QAT

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Nghĩ fake quant đồng nghĩa inference INT8 | Báo speedup không tồn tại | Convert và chạy target runtime |
| Dùng calibration data lệch domain | Scale không phù hợp, clipping | Chọn samples đại diện |
| Freeze observer quá sớm | Scale chưa ổn định | Theo dõi ranges và validation |
| Không quản lý BatchNorm | Train/inference statistics lệch | Dùng lịch BN phù hợp |
| Quantize mọi layer mặc định | Một số layer nhạy làm metric giảm | Sensitivity analysis và selective quantization |
| Dùng per-tensor weights khi channel lệch mạnh | Một số channel mất độ phân giải | Thử per-channel |
| Chỉ đo accuracy tổng | Che giấu nhóm hiếm suy giảm | Báo per-class/domain metrics |
| Không kiểm tra operator coverage | Float fallback làm mất speedup | Profile converted graph |
| So sánh khác hardware/runtime | Kết luận sai về quantization | Đo trên cùng target |
| Không warmup latency | Kết quả nhiễu bởi khởi tạo | Warmup và đo nhiều iterations |
| QAT learning rate quá cao | Fine-tuning không ổn định | Dùng LR thấp và theo dõi validation |
| Dùng test set để chọn qconfig | Test leakage | Tune trên validation |
| Không lưu qconfig/backend | Không tái lập được model | Lưu config và version |

## 17. Ví dụ đọc kết quả thực nghiệm

Giả sử một CNN phân loại ảnh có các kết quả giả định:

| Cấu hình | Accuracy | Model size | Latency p50 | Peak memory |
|---|---:|---:|---:|---:|
| FP32 | 92,4% | 40 MB | 8,0 ms | 180 MB |
| INT8 PTQ | 90,8% | 11 MB | 5,2 ms | 95 MB |
| INT8 QAT | 92,0% | 11,5 MB | 5,3 ms | 97 MB |

Các số liệu chỉ minh họa cách phân tích, không phải benchmark thực tế.

### 17.1. Chất lượng

PTQ giảm 1,6 điểm phần trăm accuracy so với FP32. QAT giảm 0,4 điểm phần trăm. QAT phục hồi 1,2 điểm phần trăm so với PTQ trong ví dụ này.

### 17.2. Kích thước

INT8 PTQ và QAT có model size nhỏ hơn đáng kể. QAT có metadata hoặc tensor phụ làm file lớn hơn một chút, điều này không bất thường.

### 17.3. Latency

INT8 giảm latency p50 từ 8,0 ms xuống khoảng 5,2–5,3 ms trên cùng target. Không nên kết luận từ model size; latency cần được đo trực tiếp.

### 17.4. Quyết định

Nếu ứng dụng yêu cầu accuracy ít nhất 91,5% và latency dưới 6 ms, QAT đáp ứng cả hai điều kiện trong ví dụ. PTQ đạt latency nhưng không đạt quality target. Nếu ngưỡng accuracy là 92,3%, cả hai quantized options đều chưa đạt.

## 18. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Quantization step

Một tensor dùng symmetric INT8 với scale \(s=0,05\), zero-point bằng 0. Giá trị thực \(x=0,18\). Tính integer value và dequantized value nếu dùng rounding gần nhất.

### Bài 2 — Model size

Mô hình có 25 triệu weights. Ước lượng raw weight storage khi dùng FP32 và INT8 theo MB thập phân. Tỷ lệ giảm lý thuyết là bao nhiêu?

### Bài 3 — Per-channel

Hai output channels có dải weights lần lượt là [-0,2; 0,2] và [-4; 4]. Vì sao per-tensor scale có thể làm channel thứ nhất mất độ phân giải?

### Bài 4 — PTQ và QAT

PTQ giảm accuracy 2 điểm phần trăm, trong khi yêu cầu sản phẩm cho phép giảm tối đa 0,5 điểm. Nêu hai hướng xử lý trước khi quyết định dùng QAT.

### Bài 5 — Accuracy delta

FP32 đạt 94,0% accuracy, QAT đạt 93,6%. Tính accuracy delta theo điểm phần trăm và relative drop so với FP32.

### Bài 6 — Saturation ratio

Trong một activation tensor có 1.000.000 phần tử, 25.000 phần tử vượt quantization range. Tính saturation ratio.

### Bài 7 — Latency speedup

FP32 có latency p50 12 ms, INT8 có latency p50 8 ms. Tính speedup. Nêu hai điều kiện cần giữ giống nhau để so sánh công bằng.

### Bài 8 — Fake quant và converted model

Một model QAT có validation accuracy tốt nhưng latency không đổi so với FP32. Nêu hai khả năng cần kiểm tra.

### Bài 9 — Chọn phương án triển khai

FP32 đạt 90% accuracy và latency 10 ms. PTQ đạt 88% và 6 ms. QAT đạt 89,7% và 6,2 ms. Sản phẩm yêu cầu accuracy ít nhất 89,5% và latency không quá 7 ms. Chọn cấu hình phù hợp và giải thích.

### Lời giải tự đối chiếu

**Bài 1.** \(q=\operatorname{round}(0,18/0,05)=\operatorname{round}(3,6)=4\). Dequantized value \(\hat x=4\times0,05=0,20\).

**Bài 2.** FP32: \(25.000.000\times4=100.000.000\) bytes = 100 MB. INT8: 25.000.000 bytes = 25 MB. Raw weights giảm khoảng 4 lần, tương đương giảm 75%; file thực tế còn metadata và tensor chưa quantize.

**Bài 3.** Scale per-tensor phải bao phủ dải [-4; 4], nên step size lớn hơn nhiều so với dải [-0,2; 0,2]. Channel nhỏ chỉ sử dụng một phần nhỏ mức integer và bị rounding error tương đối lớn. Per-channel cho channel nhỏ scale riêng.

**Bài 4.** Có thể thử calibration set đại diện hơn và per-channel weight quantization/observer phù hợp trước. Nếu vẫn không đạt, fine-tune bằng QAT hoặc giữ một số layer nhạy ở precision cao.

**Bài 5.** Accuracy delta \(=93,6-94,0=-0,4\) điểm phần trăm. Relative drop \(=0,4/94,0\approx0,426\%\).

**Bài 6.** \(25.000/1.000.000=0,025=2,5\%\).

**Bài 7.** Speedup \(=12/8=1,5\times\). Cần cùng target hardware/runtime, cùng input shape/batch size, preprocessing, warmup và thread settings.

**Bài 8.** Model có thể vẫn chạy fake quant bằng floating point vì chưa convert; hoặc converted model có operator fallback/float islands và không dùng quantized kernels hiệu quả. Kiểm tra module sau convert và profiler trace trên target.

**Bài 9.** QAT phù hợp: accuracy 89,7% vượt ngưỡng 89,5%, latency 6,2 ms thấp hơn giới hạn 7 ms. Cần xác nhận các số đo đến từ cùng hardware, runtime và test protocol trước khi phát hành.

## 19. Checklist QAT và đánh giá trade-off

- [ ] Ghi target device, runtime và quantized backend.
- [ ] Lưu FP32 checkpoint và baseline metrics.
- [ ] Chọn static/dynamic/weight-only quantization theo workload.
- [ ] Chọn bit-width, signedness và quantization granularity.
- [ ] Chọn calibration/training data đại diện.
- [ ] Tách training, validation và test.
- [ ] Kiểm tra observer và fake quant modules sau prepare.
- [ ] Fuse operator patterns nếu backend hỗ trợ.
- [ ] Chọn learning rate và QAT schedule phù hợp.
- [ ] Theo dõi observer ranges và saturation.
- [ ] Freeze observer/BatchNorm theo protocol có kiểm tra.
- [ ] Đánh giá fake-quant model ở eval mode.
- [ ] Convert model sang quantized representation.
- [ ] Xác minh operator coverage và float fallback.
- [ ] Benchmark converted model trên target hardware.
- [ ] Báo accuracy/task metrics và per-group performance.
- [ ] Báo model size, latency p50/p95, throughput và peak memory.
- [ ] Giữ cùng input shape, batch, runtime và preprocessing khi so sánh.
- [ ] Đo energy/power nếu yêu cầu triển khai có giới hạn năng lượng.
- [ ] Lưu qconfig, backend, framework version và conversion settings.
- [ ] Chọn cấu hình theo ngưỡng chất lượng và hiệu năng của ứng dụng.

**Ghi nhớ:** QAT mô phỏng rounding và clipping trong forward để optimizer điều chỉnh mô hình chịu được sai số lượng tử hóa. Scale, zero-point, observer, fake quant và STE là các thành phần cốt lõi; per-channel hoặc selective quantization có thể giúp layer nhạy giữ chất lượng. Nhưng fake-quant training chưa phải quantized deployment. Hãy convert và benchmark trên đúng target runtime, kiểm tra operator coverage, rồi so sánh chất lượng, kích thước, latency, throughput và memory trong cùng điều kiện. Lựa chọn tốt là cấu hình đáp ứng đồng thời **quality target và giới hạn triển khai**, không nhất thiết là cấu hình có bit-width thấp nhất.
