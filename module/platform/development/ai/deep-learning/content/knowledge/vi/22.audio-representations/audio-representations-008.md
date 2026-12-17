# CNN, RNN và Transformer cho phân loại âm thanh

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Biểu diễn âm thanh  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào phân loại âm thanh bằng CNN, RNN và Transformer.

Phân loại âm thanh là bài toán dự đoán nhãn từ một tín hiệu âm thanh, chẳng hạn nhận diện tiếng chó sủa, còi xe, tiếng mưa, nhạc cụ hoặc loại sự kiện môi trường. Mô hình có thể nhận waveform trực tiếp hoặc một biểu diễn thời gian–tần số như spectrogram hay log-Mel spectrogram. CNN thường học mẫu cục bộ trên phổ; RNN mô hình hóa diễn tiến theo thời gian; Transformer dùng attention để kết hợp thông tin giữa các frame ở những khoảng cách khác nhau.

Không có kiến trúc nào tốt nhất cho mọi bộ dữ liệu. Lựa chọn phụ thuộc kích thước dữ liệu, độ dài clip, cấu trúc thời gian, độ trễ, tài nguyên và cách chia tập đánh giá. Bài học này đi từ tiền xử lý tín hiệu đến ba họ kiến trúc, mô hình lai, huấn luyện và đánh giá để người học có thể xây dựng baseline và so sánh thực nghiệm có kiểm soát.

Sau bài này, người học có thể:

1. Phân biệt waveform, spectrogram, Mel spectrogram và log-Mel spectrogram.
2. Chuẩn bị audio nhất quán về sample rate, số kênh, độ dài và chuẩn hóa.
3. Giải thích cách CNN, RNN và Transformer xử lý cấu trúc âm thanh.
4. Xây dựng classifier bằng PyTorch cho từng họ kiến trúc.
5. Xử lý clip có độ dài khác nhau, padding và mask thời gian.
6. Áp dụng augmentation phù hợp và tránh làm thay đổi nhãn ngoài ý muốn.
7. Chọn loss, metric và cách chia dữ liệu phù hợp với phân loại âm thanh.
8. So sánh mô hình theo chất lượng, độ trễ, bộ nhớ và khả năng tổng quát hóa.

## 1. Bài toán phân loại âm thanh

### 1.1. Đầu vào và đầu ra

Đầu vào thường là một đoạn waveform:

\[
x[n],\qquad n=0,\ldots,N-1,
\]

trong đó \(N\) là số mẫu audio. Với sample rate \(f_s\), thời lượng clip xấp xỉ \(N/f_s\) giây.

Đầu ra có thể là:

- **Single-label classification:** mỗi clip thuộc đúng một lớp, ví dụ một trong mười loại âm thanh.
- **Multi-label classification:** một clip có thể chứa nhiều sự kiện cùng lúc, ví dụ tiếng mưa và tiếng xe.
- **Frame-level/event classification:** dự đoán lớp theo từng khoảng thời gian hoặc phát hiện thời điểm sự kiện xuất hiện.

Bài học chủ yếu xét clip-level classification. Với multi-label, frame-level hoặc sound event detection, cần thay đổi cách tạo nhãn, loss và metric tương ứng.

### 1.2. Ví dụ ứng dụng

| Ứng dụng | Nhãn có thể dự đoán |
|---|---|
| Âm thanh môi trường | Mưa, gió, còi xe, tiếng bước chân |
| Giám sát máy móc | Hoạt động bình thường, rung bất thường, tiếng va đập |
| Âm nhạc | Thể loại, nhạc cụ, loại tiết tấu |
| Âm thanh sinh học | Loài chim, tiếng côn trùng, tiếng động vật |
| Âm thanh trong nhà | Chuông cửa, báo động, tiếng thiết bị |

Mỗi ứng dụng có yêu cầu khác nhau. Ví dụ, hệ thống báo động có thể ưu tiên recall của lớp nguy hiểm; hệ thống gắn thẻ nhạc có thể quan tâm macro F1 và khả năng dự đoán nhiều nhãn.

### 1.3. Những yếu tố làm bài toán khó

- Cùng một sự kiện có thể phát ra âm thanh khác nhau do khoảng cách, thiết bị ghi hoặc môi trường.
- Nhiều nguồn âm có thể chồng lấn.
- Một số lớp hiếm hơn nhiều so với lớp khác.
- Âm thanh có cấu trúc theo thời gian; một frame riêng lẻ có thể không đủ để nhận diện sự kiện.
- Nhiễu nền, reverberation, clipping và khác biệt microphone tạo domain shift.
- Nhãn clip-level có thể không mô tả chính xác mọi sự kiện bên trong clip.

Do đó, chất lượng mô hình không chỉ phụ thuộc kiến trúc mà còn phụ thuộc quy trình thu âm, annotation và split dữ liệu.

## 2. Biểu diễn âm thanh: waveform và phổ

### 2.1. Waveform

Waveform là chuỗi biên độ theo thời gian. Với audio mono, đầu vào thường có shape [N]; theo batch có thể là [B, N]. Với audio stereo, có thêm chiều channel, ví dụ [B, C, N].

Ưu điểm:

- Giữ thông tin tín hiệu gốc.
- Không cần chọn trước một phép biến đổi phổ.
- Có thể học trực tiếp đặc trưng từ tín hiệu bằng 1D CNN hoặc các kiến trúc raw-audio.

Hạn chế:

- Waveform ở sample rate cao có số phần tử rất lớn.
- Mô hình phải tự học các cấu trúc tần số và biến thiên theo thời gian.
- Cần nhiều dữ liệu và compute hơn trong nhiều thiết lập.

### 2.2. Short-Time Fourier Transform (STFT)

Tín hiệu âm thanh thay đổi theo thời gian. STFT chia tín hiệu thành các cửa sổ ngắn, áp dụng cửa sổ (window) rồi tính Fourier transform trên từng đoạn:

\[
X(m,k)=\sum_n x[n]\,w[n-mH]\,
e^{-j2\pi kn/N_{\mathrm{FFT}}},
\]

trong đó:

- \(w\) là hàm cửa sổ, ví dụ Hann.
- \(H\) là hop length, tức số mẫu dịch giữa hai frame.
- \(N_{\mathrm{FFT}}\) là kích thước FFT.
- \(m\) là chỉ số frame thời gian và \(k\) là bin tần số.

Spectrogram thường dùng biên độ hoặc công suất:

\[
S(m,k)=|X(m,k)|^2.
\]

Trục ngang biểu diễn thời gian, trục dọc biểu diễn tần số. Spectrogram cho thấy năng lượng ở các vùng tần số thay đổi như thế nào theo thời gian.

### 2.3. Mel spectrogram

Thang Mel mô phỏng gần đúng độ phân giải tần số của thính giác: phân giải dày hơn ở vùng tần số thấp và thưa hơn ở vùng cao. Mel filterbank gộp các FFT bins thành một số dải Mel:

\[
M(m,r)=\sum_k F_r(k)\,S(m,k),
\]

trong đó \(F_r(k)\) là bộ lọc Mel thứ \(r\).

Mel spectrogram thường có shape [n_mels, time_frames]. Số dải Mel nhỏ hơn số FFT bins, giúp biểu diễn gọn hơn và thường phù hợp cho phân loại âm thanh.

### 2.4. Log-Mel spectrogram

Năng lượng âm thanh có dải động lớn. Dùng log giúp nén dải giá trị:

\[
L(m,r)=\log(M(m,r)+\epsilon),
\]

với \(\epsilon>0\) nhỏ để tránh log(0). Một số pipeline dùng decibel thay cho log tự nhiên. Phải giữ nhất quán phép biến đổi giữa train, validation và inference.

### 2.5. So sánh biểu diễn

| Biểu diễn | Shape điển hình | Ưu điểm | Hạn chế |
|---|---|---|---|
| Waveform | [B, C, N] | Giữ tín hiệu gốc | Chuỗi rất dài, khó học đặc trưng ban đầu |
| STFT magnitude/power | [B, F, T] | Giữ cấu trúc thời gian–tần số | Nhiều bins, dải động lớn |
| Mel spectrogram | [B, M, T] | Gọn hơn, theo thang Mel | Mất một phần độ phân giải tần số |
| Log-Mel | [B, M, T] | Nén dải động, tiện cho CNN/Transformer | Phụ thuộc tham số và chuẩn hóa |

Không có biểu diễn tối ưu cho mọi tác vụ. Phân loại tiếng chim có thể cần chi tiết tần số cao; nhận diện âm thanh máy móc có thể cần các harmonic hoặc transient cụ thể. Hãy thử nghiệm với biểu diễn phù hợp đặc tính tín hiệu.

## 3. Tiền xử lý audio

### 3.1. Sample rate

Sample rate là số mẫu mỗi giây. Khi resample từ \(f_s\) sang \(f'_s\), tín hiệu phải được nội suy và lọc phù hợp; không được chỉ thay metadata sample rate mà không biến đổi waveform.

Ví dụ, đổi audio 48 kHz thành 16 kHz làm giảm số mẫu còn khoảng một phần ba. Điều này giảm chi phí nhưng có thể loại bỏ nội dung tần số cao. Chọn sample rate dựa trên dải tần có ý nghĩa của tác vụ và model checkpoint.

### 3.2. Số kênh

Các lựa chọn phổ biến:

- Chuyển stereo thành mono bằng cách trộn hai kênh, nếu thông tin không gian không quan trọng.
- Giữ nhiều kênh nếu vị trí/pha giữa microphone mang thông tin.
- Chọn một kênh theo quy tắc cố định nếu dữ liệu có kênh nhiễu hoặc kênh không đồng nhất.

Không tự động gộp stereo nếu tác vụ phụ thuộc hướng âm thanh. Khi chuyển mono, cần dùng cùng quy tắc cho toàn bộ split.

### 3.3. Chuẩn hóa biên độ

Có thể chuẩn hóa waveform theo peak hoặc RMS, nhưng phải cân nhắc xem âm lượng tuyệt đối có mang thông tin cho lớp hay không. Ví dụ tiếng cảnh báo có mức âm lượng tương đối quan trọng trong một số ứng dụng.

Với log-Mel features, có thể chuẩn hóa theo thống kê train:

\[
\hat X=\frac{X-\mu_{\mathrm{train}}}
{\sigma_{\mathrm{train}}+\epsilon}.
\]

Tính \(\mu\) và \(\sigma\) trên train rồi áp dụng cố định cho validation/test. Không tính lại thống kê từ test nếu quy trình yêu cầu đánh giá độc lập.

### 3.4. Độ dài clip

Các clip thường có độ dài khác nhau. Một số chính sách:

- Crop ngẫu nhiên đoạn có độ dài cố định khi huấn luyện.
- Pad hoặc crop về độ dài cố định cho baseline CNN.
- Chia clip dài thành nhiều window và tổng hợp dự đoán.
- Dùng batch có padding cùng length và truyền valid lengths/mask cho RNN/Transformer.

Padding có thể làm thay đổi thống kê pooling nếu không xử lý đúng. Với CNN dùng adaptive pooling đơn giản, padding dài có thể ảnh hưởng đầu ra; nên dùng crop cố định hoặc masked pooling phù hợp.

### 3.5. Window, hop và thời lượng frame

Với sample rate \(f_s\), window length \(N_w\) tương ứng thời lượng:

\[
t_w=\frac{N_w}{f_s}.
\]

Hop length \(H\) tương ứng khoảng cách giữa hai frame:

\[
t_h=\frac{H}{f_s}.
\]

Ví dụ \(f_s=16.000\), n_fft=400, hop_length=160 tương ứng cửa sổ khoảng 25 ms và bước nhảy 10 ms. Đây là cấu hình minh họa phổ biến, không phải giá trị bắt buộc.

Window ngắn có độ phân giải thời gian tốt hơn nhưng độ phân giải tần số thấp hơn; window dài tăng độ phân giải tần số nhưng làm mờ biến đổi nhanh.

## 4. Chuẩn bị log-Mel spectrogram bằng torchaudio

### 4.1. Trích xuất feature

Ví dụ dưới đây nhận waveform mono đã resample về 16 kHz:

~~~python
import torch
import torchaudio

sample_rate = 16_000
mel_transform = torchaudio.transforms.MelSpectrogram(
    sample_rate=sample_rate,
    n_fft=400,
    win_length=400,
    hop_length=160,
    n_mels=80,
    power=2.0,
)

def waveform_to_logmel(waveform):
    # waveform: [1, num_samples], mono
    if waveform.ndim != 2 or waveform.shape[0] != 1:
        raise ValueError("Expected mono waveform with shape [1, N]")
    mel = mel_transform(waveform)
    logmel = torch.log(mel.clamp_min(1e-10))
    return logmel.squeeze(0)  # [n_mels, time_frames]
~~~

Đoạn mã tạo log-Mel bằng log tự nhiên. Nếu dùng dB conversion, pre-emphasis, loudness normalization hoặc feature normalization, cần cố định các tham số và lưu chúng cùng model.

### 4.2. Đọc file, chuyển mono và resample

~~~python
import torchaudio

def load_mono_resampled(path, target_sr=16_000):
    waveform, original_sr = torchaudio.load(path)

    # Trung bình các kênh; chỉ dùng nếu mono phù hợp với bài toán.
    waveform = waveform.mean(dim=0, keepdim=True)

    if original_sr != target_sr:
        waveform = torchaudio.functional.resample(
            waveform,
            orig_freq=original_sr,
            new_freq=target_sr,
        )
    return waveform
~~~

Nếu dữ liệu stereo mang tín hiệu không gian, không dùng phép trung bình kênh này. Nếu corpus có nhiều codec hoặc sample rate, cần kiểm tra lỗi decode và lưu metadata gốc.

### 4.3. Crop hoặc pad về thời lượng cố định

~~~python
import torch.nn.functional as F

def fix_waveform_length(waveform, target_samples, training):
    num_samples = waveform.shape[-1]
    if num_samples > target_samples:
        if training:
            start = torch.randint(
                0, num_samples - target_samples + 1, (1,)
            ).item()
        else:
            start = max(0, (num_samples - target_samples) // 2)
        waveform = waveform[..., start:start + target_samples]
    elif num_samples < target_samples:
        waveform = F.pad(
            waveform, (0, target_samples - num_samples)
        )
    return waveform
~~~

Random crop tạo biến thiên hữu ích khi nhãn vẫn đúng trên đoạn con. Với clip có sự kiện rất ngắn hoặc chỉ xuất hiện ở cuối, random crop có thể bỏ mất sự kiện; cần chọn crop strategy dựa trên annotation.

### 4.4. Chuẩn hóa feature

~~~python
def normalize_logmel(logmel, mean, std, eps=1e-6):
    return (logmel - mean) / (std + eps)
~~~

Mean/std nên được ước lượng từ tập train sau khi áp dụng chính sách preprocessing. Nếu chuẩn hóa từng clip riêng, âm lượng tương đối giữa clip có thể bị loại bỏ; lựa chọn này cần được đánh giá.

## 5. CNN cho phân loại âm thanh

### 5.1. Ý tưởng

Với log-Mel spectrogram, có thể xem feature như ảnh một kênh:

\[
X\in\mathbb R^{B\times1\times M\times T},
\]

trong đó \(M\) là số Mel bins và \(T\) là số frame thời gian.

CNN dùng kernel hai chiều để học các mẫu cục bộ trên trục tần số và thời gian. Các mẫu này có thể phản ánh harmonic, onset, tiếng gõ, dải nhiễu hoặc cấu trúc âm thanh ngắn.

### 5.2. Các tầng điển hình

Một CNN classifier có thể gồm:

1. Conv2D trích xuất local patterns.
2. BatchNorm hoặc GroupNorm ổn định đặc trưng.
3. ReLU/GELU tạo phi tuyến.
4. Pooling giảm kích thước thời gian/tần số.
5. Nhiều block CNN để tăng receptive field.
6. Global pooling và linear classifier.

### 5.3. CNN học gì trên spectrogram?

- Kernel theo thời gian có thể nhận diện onset hoặc chuỗi năng lượng ngắn.
- Kernel theo tần số có thể nhận diện dải harmonic hoặc vùng năng lượng.
- Nhiều tầng kết hợp mẫu cục bộ thành cấu trúc phức tạp hơn.

CNN không mặc định hiểu toàn bộ thứ tự thời gian dài. Pooling mạnh theo trục thời gian có thể làm mất thông tin thứ tự; receptive field giới hạn có thể không đủ cho sự kiện dài.

### 5.4. Ưu điểm và hạn chế

| Ưu điểm CNN | Hạn chế CNN |
|---|---|
| Tận dụng cấu trúc cục bộ thời gian–tần số | Quan hệ xa cần nhiều tầng hoặc cơ chế bổ sung |
| Tính toán song song tốt | Pooling có thể làm mất chi tiết thời gian |
| Phù hợp với dataset vừa/nhỏ khi regularization tốt | Nhạy với preprocessing và kích thước crop |
| Có nhiều kiến trúc đã được kiểm chứng | Global pooling đơn giản có thể bỏ qua thứ tự sự kiện |

### 5.5. CNN classifier bằng PyTorch

Mô hình sau giả định input đã được crop/pad về kích thước feature thống nhất:

~~~python
import torch
from torch import nn

class ConvBlock(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.block = nn.Sequential(
            nn.Conv2d(
                in_channels, out_channels,
                kernel_size=3, padding=1, bias=False
            ),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2),
        )

    def forward(self, x):
        return self.block(x)

class CNNAudioClassifier(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        self.features = nn.Sequential(
            ConvBlock(1, 32),
            ConvBlock(32, 64),
            ConvBlock(64, 128),
        )
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(0.3),
            nn.Linear(128, num_classes),
        )

    def forward(self, logmel):
        # logmel: [B, 1, n_mels, time_frames]
        x = self.features(logmel)
        x = self.pool(x)
        return self.classifier(x)

model = CNNAudioClassifier(num_classes=10)
features = torch.randn(4, 1, 80, 200)
logits = model(features)
print(logits.shape)  # [4, 10]
~~~

Adaptive average pooling cho phép mô hình nhận các kích thước feature khác nhau, nhưng nếu batch đã pad với nhiều frame rỗng, pooling vẫn tính các vùng đó. Với clip độ dài thay đổi đáng kể, dùng crop cố định, masked pooling hoặc thiết kế xử lý length rõ ràng.

### 5.6. 1D CNN trên waveform

Thay vì spectrogram, 1D CNN nhận waveform [B, C, N]. Các convolution kernel học filter theo thời gian; nhiều tầng và stride giảm độ dài. Mô hình raw-audio có thể học đặc trưng trực tiếp nhưng thường cần receptive field đủ dài, preprocessing cẩn thận và dữ liệu/compute phù hợp.

Một số kiến trúc audio dùng convolution với stride lớn, residual blocks hoặc multi-scale kernels để xử lý chuỗi mẫu dài. Không nên so sánh raw-waveform CNN với log-Mel CNN mà bỏ qua khác biệt sample rate, số lượng đầu vào và chi phí preprocessing.

## 6. RNN: mô hình hóa diễn tiến thời gian

### 6.1. Ý tưởng

RNN xử lý chuỗi theo từng bước thời gian. Với input frame \(x_t\) và hidden state trước đó \(h_{t-1}\):

\[
h_t=f(x_t,h_{t-1}).
\]

Hidden state truyền thông tin từ các frame trước đến frame hiện tại. Với audio, mỗi frame có thể là một vector Mel features hoặc CNN features.

### 6.2. Vanilla RNN, GRU và LSTM

- **Vanilla RNN:** cấu trúc đơn giản nhưng khó học phụ thuộc dài do vanishing/exploding gradients.
- **GRU:** dùng update/reset gates để điều tiết thông tin; thường gọn hơn LSTM.
- **LSTM:** dùng cell state và các cổng input/forget/output để giữ thông tin dài hạn.

GRU/LSTM thường là baseline tốt khi chuỗi có cấu trúc thời gian rõ và dữ liệu không quá lớn.

### 6.3. Unidirectional và bidirectional

Unidirectional RNN chỉ dùng quá khứ:

\[
h_t=f(x_t,h_{t-1}).
\]

Bidirectional RNN chạy hai hướng và ghép hidden states:

\[
h_t=[\overrightarrow h_t;\overleftarrow h_t].
\]

Bidirectional phù hợp phân loại clip offline vì có thể dùng cả frame trước và sau. Nhưng nó không phù hợp trực tiếp cho streaming thời gian thực nếu cần dự đoán ngay khi chưa có tương lai.

### 6.4. RNN với log-Mel features

Log-Mel có shape [B, 1, M, T]. Đưa về [B, T, M] để mỗi frame là một vector đầu vào:

\[
X_{\mathrm{seq}}\in\mathbb R^{B\times T\times M}.
\]

RNN tổng hợp thông tin theo thời gian; có thể dùng hidden state cuối hoặc pooling trên toàn bộ hidden states để phân loại.

### 6.5. GRU classifier với variable lengths

Khi batch có padding, `pack_padded_sequence` giúp GRU bỏ qua phần frame padding. Lengths phải là số frame hợp lệ sau feature extraction:

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence

class GRUAudioClassifier(nn.Module):
    def __init__(
        self,
        n_mels,
        hidden_size,
        num_classes,
        num_layers=2,
        bidirectional=True,
    ):
        super().__init__()
        self.bidirectional = bidirectional
        self.gru = nn.GRU(
            input_size=n_mels,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=bidirectional,
            dropout=0.2 if num_layers > 1 else 0.0,
        )
        output_dim = hidden_size * (2 if bidirectional else 1)
        self.classifier = nn.Linear(output_dim, num_classes)

    def forward(self, logmel, lengths):
        # logmel: [B, 1, n_mels, T]
        # lengths: [B], số frame hợp lệ của từng clip
        x = logmel.squeeze(1).transpose(1, 2)  # [B, T, n_mels]
        packed = pack_padded_sequence(
            x,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        _, hidden = self.gru(packed)

        if self.bidirectional:
            # hidden: [num_layers * 2, B, hidden_size]
            representation = torch.cat(
                [hidden[-2], hidden[-1]], dim=-1
            )
        else:
            representation = hidden[-1]
        return self.classifier(representation)

model = GRUAudioClassifier(
    n_mels=80,
    hidden_size=128,
    num_classes=10,
)
batch_features = torch.randn(3, 1, 80, 150)
frame_lengths = torch.tensor([150, 120, 95])
logits = model(batch_features, frame_lengths)
print(logits.shape)  # [3, 10]
~~~

Không truyền số sample waveform vào lengths; phải truyền số frame feature hợp lệ. Với STFT, số frame phụ thuộc n_fft, hop_length, center và cách padding. Hãy tính lengths theo đúng feature extraction hoặc tạo features trước rồi lưu lengths.

### 6.6. Ưu điểm và hạn chế

| Ưu điểm RNN | Hạn chế RNN |
|---|---|
| Mô hình hóa thứ tự frame trực tiếp | Các bước thời gian phụ thuộc tuần tự |
| GRU/LSTM có cơ chế giữ thông tin | Khó song song hóa theo chiều thời gian |
| Có thể xử lý chuỗi biến độ dài | Padding/packing cần xử lý chính xác |
| Bidirectional phù hợp phân loại offline | Không dùng tương lai trong streaming nếu bidirectional |

## 7. Transformer cho phân loại âm thanh

### 7.1. Ý tưởng

Transformer dùng self-attention để mỗi frame hoặc patch kết hợp thông tin từ các frame khác. Với sequence features:

\[
X\in\mathbb R^{B\times T\times d},
\]

attention tạo các trọng số phụ thuộc nội dung:

\[
\mathrm{Attention}(Q,K,V)
=\mathrm{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.
\]

Không giống RNN, self-attention có thể tính tương tác giữa nhiều vị trí song song trong một layer. Nó có thể kết nối các sự kiện cách xa nhau trong clip.

### 7.2. Token âm thanh

Đầu vào Transformer có thể được tổ chức thành:

- Một token cho mỗi frame log-Mel.
- Một token cho mỗi patch thời gian–tần số.
- Các embedding từ CNN frontend.
- Các token được học hoặc biểu diễn từ raw audio.

Nếu mỗi frame là một token, số token bằng số frame. Nếu chia spectrogram thành patch, số token có thể giảm nhưng kích thước patch ảnh hưởng chi tiết thời gian/tần số.

### 7.3. Positional encoding

Attention thuần túy không tự biết thứ tự frame. Cần thêm positional encoding hoặc positional bias:

\[
Z=X+P,
\]

trong đó \(P\) mã hóa vị trí. Có thể dùng sinusoidal encoding, learned positional embeddings hoặc relative position bias. Nếu bỏ tín hiệu vị trí, mô hình khó phân biệt các chuỗi có cùng tập frame nhưng thứ tự khác nhau.

### 7.4. Padding mask

Với batch có độ dài khác nhau, frame padding không nên tham gia làm Key/Value. Trong nn.TransformerEncoder, src_key_padding_mask dùng True để đánh dấu vị trí bị bỏ qua. Đây là quy ước cần phân biệt với một số API attention khác.

Khi pooling đầu ra, cũng cần bỏ qua hidden states của frame padding. Chỉ mask attention mà vẫn average pooling toàn bộ frame có thể làm embedding clip bị lệch.

### 7.5. Transformer encoder classifier bằng PyTorch

Ví dụ dưới đây nhận log-Mel [B, 1, n_mels, T], dùng một frame làm token và masked mean pooling:

~~~python
import math
import torch
from torch import nn

class SinusoidalPositionEncoding(nn.Module):
    def __init__(self, d_model, max_len=5000):
        super().__init__()
        position = torch.arange(max_len).unsqueeze(1)
        div_term = torch.exp(
            torch.arange(0, d_model, 2)
            * (-math.log(10_000.0) / d_model)
        )
        pe = torch.zeros(max_len, d_model)
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(
            position * div_term[:pe[:, 1::2].shape[1]]
        )
        self.register_buffer("pe", pe.unsqueeze(0))

    def forward(self, x):
        # x: [B, T, d_model]
        if x.size(1) > self.pe.size(1):
            raise ValueError("Sequence exceeds max positional length")
        return x + self.pe[:, :x.size(1)]

class TransformerAudioClassifier(nn.Module):
    def __init__(
        self,
        n_mels,
        d_model,
        num_heads,
        num_layers,
        num_classes,
        max_len=5000,
    ):
        super().__init__()
        self.input_proj = nn.Linear(n_mels, d_model)
        self.position = SinusoidalPositionEncoding(
            d_model, max_len=max_len
        )
        layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=num_heads,
            dim_feedforward=4 * d_model,
            dropout=0.1,
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(
            layer, num_layers=num_layers
        )
        self.classifier = nn.Linear(d_model, num_classes)

    def forward(self, logmel, lengths):
        # logmel: [B, 1, n_mels, T]
        x = logmel.squeeze(1).transpose(1, 2)  # [B, T, n_mels]
        batch_size, time_steps, _ = x.shape
        positions = torch.arange(time_steps, device=x.device)
        valid = positions[None, :] < lengths.to(x.device)[:, None]
        padding_mask = ~valid  # True = ignore trong TransformerEncoder

        x = self.input_proj(x)
        x = self.position(x)
        x = self.encoder(
            x,
            src_key_padding_mask=padding_mask,
        )

        valid_float = valid.unsqueeze(-1).to(x.dtype)
        pooled = (x * valid_float).sum(dim=1)
        pooled = pooled / valid_float.sum(dim=1).clamp_min(1.0)
        return self.classifier(pooled)

model = TransformerAudioClassifier(
    n_mels=80,
    d_model=128,
    num_heads=4,
    num_layers=3,
    num_classes=10,
)
batch_features = torch.randn(3, 1, 80, 150)
frame_lengths = torch.tensor([150, 120, 95])
logits = model(batch_features, frame_lengths)
print(logits.shape)  # [3, 10]
~~~

Ví dụ là baseline minh họa, chưa tối ưu kernel hoặc streaming. lengths phải cùng device khi tạo mask; trong pipeline thực tế hãy chuyển lengths sang device của input. Với clip dài, số frame lớn làm attention tốn bộ nhớ bậc hai; có thể dùng patching, pooling frontend hoặc attention theo cửa sổ.

### 7.6. Ưu điểm và hạn chế

| Ưu điểm Transformer | Hạn chế Transformer |
|---|---|
| Kết nối trực tiếp các frame xa nhau | Dense self-attention có chi phí bậc hai theo số token |
| Tính toán song song trong sequence | Thường cần dữ liệu hoặc pretraining tốt |
| Dễ kết hợp nhiều loại token/feature | Cần positional information và mask đúng |
| Có thể dùng pretrained audio encoders | Fine-tuning và inference có thể tốn bộ nhớ |

## 8. CNN, RNN và Transformer: so sánh kiến trúc

### 8.1. So sánh theo cấu trúc dữ liệu

| Tiêu chí | CNN | RNN (GRU/LSTM) | Transformer |
|---|---|---|---|
| Input điển hình | [B, 1, M, T] spectrogram | [B, T, M] frame sequence | [B, T, d] token sequence |
| Quan hệ chính | Mẫu cục bộ thời gian–tần số | Diễn tiến tuần tự | Quan hệ giữa nhiều vị trí |
| Song song theo thời gian | Tốt | Hạn chế | Tốt trong training dense attention |
| Phụ thuộc dài | Cần receptive field đủ lớn | Qua hidden/cell state | Qua attention trực tiếp |
| Variable length | Crop/pad/masked pooling | Packing hoặc masking | Padding mask và masked pooling |
| Điểm cần chú ý | Pooling làm mất chi tiết | Gradient và tuần tự | Attention memory/compute |

### 8.2. Khi nào bắt đầu với CNN?

CNN thường là baseline hợp lý khi:

- Dataset nhỏ hoặc vừa.
- Spectrogram đã thể hiện rõ mẫu cục bộ.
- Cần inference nhanh.
- Clip có độ dài được chuẩn hóa.
- Muốn có mô hình đơn giản để kiểm tra pipeline.

### 8.3. Khi nào thử RNN?

GRU/LSTM đáng thử khi:

- Thứ tự và diễn tiến sự kiện quan trọng.
- Số frame vừa phải.
- Cần mô hình tuần tự hoặc streaming với unidirectional RNN.
- Muốn một baseline temporal model gọn.

### 8.4. Khi nào thử Transformer?

Transformer phù hợp để thử khi:

- Quan hệ xa giữa các sự kiện có ích.
- Có đủ dữ liệu hoặc checkpoint pretrained phù hợp.
- Cần kết hợp nhiều modality hoặc token types.
- Tài nguyên cho phép attention trên sequence length cần thiết.

Đây là định hướng chọn baseline. Quyết định cuối cùng cần dựa trên validation/test protocol và chi phí inference thực tế.

## 9. Mô hình lai CNN-RNN và CNN-Transformer

### 9.1. CRNN

Convolutional Recurrent Neural Network (CRNN) kết hợp:

1. CNN frontend trích xuất mẫu cục bộ từ spectrogram.
2. Gom trục tần số thành vector feature cho mỗi frame.
3. GRU/LSTM mô hình hóa diễn tiến theo thời gian.
4. Pooling và classifier tạo nhãn clip.

CNN giảm nhiễu cục bộ và rút gọn biểu diễn; RNN học quan hệ thời gian trên feature đã nén. CRNN thường là lựa chọn đáng thử khi CNN đơn chưa nắm đủ trình tự sự kiện.

### 9.2. CNN-Transformer

CNN có thể giảm kích thước spectrogram và tạo patch embeddings; Transformer tiếp tục mô hình hóa quan hệ giữa các patch. Cách này giảm số token attention và thêm inductive bias cục bộ.

### 9.3. Global pooling và attention pooling

Sau encoder, có thể tổng hợp frame bằng mean/max pooling hoặc attention pooling:

\[
\alpha_t=\mathrm{softmax}(w^\top h_t),\qquad
z=\sum_t\alpha_t h_t.
\]

Attention pooling học frame nào quan trọng cho dự đoán. Tuy nhiên, trọng số pooling không tự động là giải thích đầy đủ về nguyên nhân mô hình chọn một lớp.

### 9.4. Clip-level và frame-level labels

Nếu chỉ có nhãn clip, mô hình có thể học rằng clip chứa một lớp nhưng không biết lớp xuất hiện lúc nào. Nếu dùng frame-level labels, có thể huấn luyện thêm temporal head hoặc event detector. Không được suy ra frame-level ground truth từ clip label mà không có giả định weak supervision rõ ràng.

## 10. Data augmentation cho audio

### 10.1. Waveform augmentation

- **Additive noise:** thêm nhiễu nền ở SNR được kiểm soát.
- **Gain perturbation:** thay đổi âm lượng trong giới hạn hợp lý.
- **Time shift:** dịch sự kiện trong clip nếu nhãn không phụ thuộc vị trí.
- **Time stretch:** thay đổi tốc độ mà ít thay đổi cao độ theo thuật toán phù hợp.
- **Pitch shift:** thay đổi cao độ; hữu ích với một số tác vụ nhưng có thể phá nhãn nhạc cụ/loài.
- **Mixup waveform:** trộn hai tín hiệu và kết hợp nhãn theo tỷ lệ nếu giả định multi-source phù hợp.

### 10.2. Spectrogram augmentation

SpecAugment thường dùng:

- Time masking: che một số frame liên tiếp.
- Frequency masking: che một số dải Mel.
- Time warping: biến dạng trục thời gian theo policy.

Ví dụ, che một dải tần có thể giúp model không phụ thuộc quá mức vào một vùng hẹp. Nhưng mask quá lớn có thể xóa toàn bộ tín hiệu phân biệt của lớp hiếm.

### 10.3. Mixup cho phân loại

Với hai mẫu \((x_i,y_i)\), \((x_j,y_j)\):

\[
\tilde x=\lambda x_i+(1-\lambda)x_j,
\]
\[
\tilde y=\lambda y_i+(1-\lambda)y_j,
\]

với \(\lambda\in[0,1]\). Với single-label classification, target trở thành phân phối mềm; có thể dùng soft-label cross entropy. Với multi-label, phải xác định cách trộn target và ý nghĩa nhãn khi hai sự kiện cùng tồn tại.

### 10.4. Augmentation phải giữ nhãn

Không phải phép biến đổi nào cũng bảo toàn lớp. Time stretch mạnh có thể đổi đặc trưng loài chim; pitch shift có thể làm thay đổi lớp nhạc cụ; cắt clip có thể bỏ mất tiếng còi. Hãy audit audio sau augmentation và kiểm tra hiệu quả theo từng lớp.

## 11. Huấn luyện mô hình phân loại

### 11.1. Single-label classification

Với \(C\) lớp và logits \(z\in\mathbb R^C\), dùng softmax cross entropy:

\[
\mathcal L_{\mathrm{CE}}
=-\log\frac{e^{z_y}}{\sum_{c=1}^{C}e^{z_c}}.
\]

PyTorch CrossEntropyLoss nhận logits chưa qua softmax và nhãn class index kiểu integer.

### 11.2. Multi-label classification

Nếu một clip có thể chứa nhiều lớp đồng thời, dùng sigmoid độc lập cho từng lớp và Binary Cross Entropy with logits:

\[
\mathcal L_{\mathrm{BCE}}
=-\sum_c
[y_c\log\sigma(z_c)
+(1-y_c)\log(1-\sigma(z_c))].
\]

Không dùng softmax single-label cho bài toán multi-label vì softmax buộc tổng xác suất các lớp bằng 1, không phù hợp khi nhiều lớp cùng đúng.

### 11.3. Class imbalance

Nếu lớp hiếm ít xuất hiện, mô hình có thể thiên về lớp phổ biến. Có thể cân nhắc:

- Class-weighted loss.
- WeightedRandomSampler hoặc balanced sampling.
- Focal loss trong một số thiết lập.
- Thu thập thêm mẫu cho lớp hiếm.
- Augmentation có kiểm soát cho lớp ít dữ liệu.

Sampling và class weights cần được đánh giá cẩn thận; oversampling quá mức có thể khiến mô hình ghi nhớ bản ghi hiếm.

### 11.4. Training step

~~~python
import torch
from torch import nn

model = CNNAudioClassifier(num_classes=10).to(device)
criterion = nn.CrossEntropyLoss()
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=3e-4,
    weight_decay=1e-4,
)

model.train()
for logmel, labels in train_loader:
    logmel = logmel.to(device)
    labels = labels.to(device)

    logits = model(logmel)
    loss = criterion(logits, labels)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_norm=5.0
    )
    optimizer.step()
~~~

Đây là vòng lặp minh họa cho single-label CNN với feature shape cố định. Với GRU/Transformer, batch cần thêm lengths; với multi-label, đổi criterion và target sang multi-hot vectors.

### 11.5. Validation và checkpoint

Trong validation:

- Gọi model.eval() và tắt gradient.
- Dùng preprocessing deterministic giống inference.
- Không áp augmentation ngẫu nhiên.
- Tính metric trên toàn validation set.
- Lưu checkpoint theo metric mục tiêu và cấu hình preprocessing.

Không chọn checkpoint chỉ theo training loss. Cần theo dõi metric phù hợp và kiểm tra các lớp quan trọng.

## 12. Chia tập dữ liệu và tránh leakage

### 12.1. Vì sao random split có thể sai?

Nếu cùng một bản ghi dài được cắt thành nhiều clip, các clip gần giống có thể lọt vào train và test. Mô hình có thể học microphone, nền âm hoặc người nói thay vì sự kiện cần phân loại.

Các nhóm cần cân nhắc:

- Speaker hoặc người tạo âm thanh.
- Recording session.
- Thiết bị/microphone.
- Địa điểm hoặc môi trường.
- File gốc và các crop được tạo từ file đó.
- Ngày/phiên bản thu thập.

### 12.2. Group split

Nếu mục tiêu là tổng quát hóa sang người nói hoặc session mới, dùng group split để tất cả clip thuộc cùng nhóm chỉ xuất hiện trong một split. Ví dụ, GroupKFold hoặc GroupShuffleSplit có thể chia theo speaker/session ID.

Nếu mục tiêu là nhận diện môi trường thu mới, có thể split theo địa điểm hoặc thiết bị. Cách split phải mô phỏng deployment scenario.

### 12.3. Test set cố định

Test set chỉ dùng để báo cáo cuối. Không điều chỉnh augmentation, architecture hoặc threshold liên tục theo test. Nếu dùng nhiều benchmark, ghi rõ phiên bản và chính sách truy cập.

### 12.4. Metadata cần lưu

| Trường | Mục đích |
|---|---|
| file_id | Định danh bản ghi |
| source_id | Nguồn dữ liệu |
| speaker/session_id | Group split và phân tích |
| sample_rate | Kiểm tra preprocessing |
| duration | Phân tích theo độ dài |
| label(s) | Nhãn mục tiêu |
| device/location | Phân tích domain shift |
| split | Train/validation/test |

## 13. Đánh giá mô hình

### 13.1. Accuracy

Accuracy là tỷ lệ dự đoán đúng trên toàn bộ mẫu:

\[
\mathrm{Accuracy}=
\frac{\#\text{predictions correct}}{\#\text{samples}}.
\]

Accuracy dễ hiểu nhưng có thể gây hiểu lầm khi dữ liệu mất cân bằng. Nếu 95% mẫu thuộc một lớp, mô hình luôn đoán lớp đó vẫn đạt 95% accuracy.

### 13.2. Precision, recall và F1

Với một lớp xem như positive:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN},
\]

\[
F1=2\frac{\mathrm{Precision}\cdot\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}.
\]

- Precision cao: ít báo nhầm.
- Recall cao: ít bỏ sót.
- F1 cân bằng precision và recall.

### 13.3. Macro và micro averaging

- **Macro F1:** tính F1 từng lớp rồi lấy trung bình; mỗi lớp có trọng số như nhau.
- **Micro F1:** cộng TP/FP/FN toàn bộ lớp rồi tính F1; lớp có nhiều mẫu ảnh hưởng lớn hơn.
- **Weighted F1:** trung bình F1 theo support từng lớp.

Với lớp hiếm, macro F1 thường giúp nhìn rõ chất lượng hơn accuracy. Nên báo thêm support và per-class recall.

### 13.4. Confusion matrix

Confusion matrix cho biết lớp thật bị dự đoán thành lớp nào. Ví dụ tiếng mưa có thể bị nhầm với tiếng nước chảy; tiếng quạt có thể nhầm với tiếng máy điều hòa. Phân tích ma trận nhầm lẫn giúp xác định lớp nào cần thêm dữ liệu hoặc feature phù hợp.

### 13.5. ROC-AUC và PR-AUC

Với score theo lớp:

- ROC-AUC đánh giá trade-off TPR/FPR trên các threshold.
- PR-AUC đánh giá precision-recall và thường hữu ích hơn khi positive class hiếm.

Với multi-class, cần nêu rõ one-vs-rest, macro/micro averaging và cách tính. Với multi-label, tính metric từng lớp rồi tổng hợp theo quy tắc xác định.

### 13.6. Calibration và threshold

Softmax/sigmoid scores không mặc nhiên là xác suất đã calibration. Nếu hệ thống cần quyết định theo ngưỡng, chọn threshold trên validation và đánh giá calibration. Không chọn threshold theo test.

### 13.7. Độ trễ và tài nguyên

Ngoài chất lượng, cần đo:

- Thời gian trích xuất feature.
- Thời gian forward model.
- Tổng latency từ file/waveform đến kết quả.
- Throughput theo batch.
- GPU/CPU memory.
- Kích thước checkpoint.
- Năng lượng hoặc chi phí xử lý nếu deployment bị giới hạn.

CNN có thể rất nhanh khi feature đã có; nhưng nếu preprocessing STFT tốn thời gian trên CPU, tổng latency vẫn có thể cao. So sánh end-to-end trên cùng thiết bị và batch setting.

## 14. Transfer learning và pretrained audio models

### 14.1. Vì sao dùng pretrained model?

Audio datasets có gán nhãn thường nhỏ hơn nhiều so với lượng tín hiệu có thể thu thập. Pretrained audio encoder đã học các đặc trưng âm thanh từ dữ liệu lớn, sau đó có thể fine-tune cho tác vụ đích.

Các họ mô hình có thể gặp:

- CNN pretrained trên audio event datasets.
- Transformer audio encoder pretrained bằng masked prediction hoặc contrastive objectives.
- Audio spectrogram transformers.
- Mô hình audio-language học biểu diễn chung giữa âm thanh và văn bản.

### 14.2. Freeze hay fine-tune?

- **Frozen encoder:** giữ encoder cố định, huấn luyện classifier head. Nhanh và ít tham số trainable nhưng domain adaptation hạn chế.
- **Partial fine-tuning:** mở một số tầng cuối hoặc adapter.
- **Full fine-tuning:** cập nhật toàn bộ encoder, linh hoạt hơn nhưng tốn compute và dễ overfit nếu dữ liệu nhỏ.

Có thể bắt đầu bằng frozen baseline rồi so sánh với fine-tuning có learning rate nhỏ cho backbone.

### 14.3. Đúng preprocessing của checkpoint

Pretrained model có thể yêu cầu sample rate, channel count, crop length, normalization, spectrogram parameters hoặc tokenizer audio riêng. Dùng sai preprocessing có thể làm chất lượng giảm mạnh dù checkpoint đúng.

Không mặc định model pretrained trên 16 kHz cũng nhận tốt audio 48 kHz chỉ bằng cách đổi metadata. Hãy theo đúng model card và kiểm tra sample input/output.

## 15. Phân loại clip và phát hiện sự kiện theo thời gian

### 15.1. Clip-level classification

Một nhãn gán cho toàn bộ clip. Mô hình có thể dùng global pooling hoặc hidden state tổng hợp. Nếu clip chứa nhiều sự kiện nhưng chỉ có một nhãn chính, quy tắc annotation cần xác định lớp ưu tiên.

### 15.2. Multi-label clip classification

Một clip có thể chứa nhiều lớp. Target là vector multi-hot:

\[
y\in\{0,1\}^C.
\]

Mỗi lớp dùng sigmoid score và BCE-with-logits. Threshold có thể khác nhau theo lớp và phải chọn trên validation.

### 15.3. Sound event detection

Sound event detection dự đoán lớp theo thời gian. Output có thể là ma trận:

\[
Z\in\mathbb R^{T\times C},
\]

với score cho từng lớp ở mỗi frame. Cần nhãn thời gian hoặc weak-label learning; đánh giá có thể dùng event-based F1, segment-based metrics và quy tắc onset/offset tolerance.

### 15.4. Không nhầm các metric

Clip-level accuracy không đủ để đánh giá event detection. Một mô hình có thể phân loại đúng clip nhưng dự đoán sai thời điểm sự kiện. Hãy chọn metric theo granularity của nhãn và đầu ra.

## 16. Thiết kế thí nghiệm so sánh CNN, RNN và Transformer

### 16.1. Giữ điều kiện so sánh công bằng

Khi so sánh kiến trúc:

1. Dùng cùng train/validation/test splits.
2. Dùng cùng nhãn và preprocessing nếu biểu diễn đầu vào tương thích.
3. Giữ cùng quy tắc augmentation hoặc ghi rõ khác biệt.
4. Tuning hyperparameters trên validation với ngân sách tương đương.
5. Báo số tham số, thời gian train, latency và memory.
6. Chạy nhiều seed nếu ngân sách cho phép.

Nếu CNN dùng crop 5 giây còn Transformer dùng clip 20 giây, kết quả không chỉ phản ánh kiến trúc. Cần ghi rõ sự khác biệt.

### 16.2. Ma trận thí nghiệm

| Run | Kiến trúc | Feature | Mục tiêu so sánh |
|---|---|---|---|
| A | CNN 2D | Log-Mel | Baseline cục bộ |
| B | BiGRU | Log-Mel frames | Ảnh hưởng mô hình hóa thời gian |
| C | Transformer encoder | Log-Mel frames/patches | Ảnh hưởng attention |
| D | CRNN | Log-Mel | Kết hợp CNN và RNN |
| E | Pretrained audio encoder | Theo checkpoint | Giá trị transfer learning |

Đây là ma trận gợi ý. Không cần chạy mọi cấu hình nếu không phù hợp ngân sách; chọn baseline có ý nghĩa và mô tả rõ lý do.

### 16.3. Báo cáo kết quả

Một bảng báo cáo nên có:

| Model | Accuracy | Macro F1 | Params | Latency/clip | Peak memory |
|---|---:|---:|---:|---:|---:|
| CNN | Đo thực nghiệm | Đo thực nghiệm | Đo | Đo | Đo |
| BiGRU | Đo thực nghiệm | Đo thực nghiệm | Đo | Đo | Đo |
| Transformer | Đo thực nghiệm | Đo thực nghiệm | Đo | Đo | Đo |

Không điền số liệu giả định vào bảng kết quả. Ghi seed, checkpoint, hardware, batch size, audio duration và preprocessing để kết quả có thể tái lập.

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Train tốt, test kém | Leakage hoặc domain shift | Group split theo file gốc/session/thiết bị |
| Model chỉ đoán lớp phổ biến | Class imbalance | Confusion matrix, per-class recall, sampling |
| CNN nhạy với clip dài | Padding ảnh hưởng pooling | Crop cố định hoặc masked pooling |
| GRU kết quả bất ổn | Lengths sai hoặc padding chưa pack | Kiểm tra số frame hợp lệ sau STFT |
| Transformer sinh NaN | Mask sai hoặc hàng bị mask toàn bộ | Kiểm tra valid frames và padding mask |
| Transformer quá chậm | Sequence quá dài | Tăng hop, patching, pooling hoặc window attention |
| Hiệu quả giảm sau resample | Mất dải tần hữu ích hoặc resample sai | Kiểm tra sample rate thực và phổ |
| Âm thanh stereo kém | Gộp kênh làm mất thông tin không gian | So sánh mono với multi-channel |
| Augmentation làm giảm F1 lớp hiếm | Crop/pitch/time stretch phá đặc trưng lớp | Nghe mẫu augmented và phân tích per-class |
| Validation cao bất thường | Cùng file/session nằm ở nhiều split | Kiểm tra group IDs và near-duplicates |
| Offline tốt, deployment kém | Preprocessing hoặc model version không đồng bộ | So sánh feature tensors train/inference |
| Accuracy cao nhưng lớp hiếm tệ | Metric tổng che khuất lỗi | Macro F1, PR-AUC, per-class recall |

Một quy trình debug hữu ích là nghe các mẫu false positives/false negatives, xem waveform và log-Mel spectrogram, kiểm tra metadata, rồi so sánh dự đoán theo source/session.

## 18. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Thời lượng audio

Một waveform có 160.000 mẫu ở sample rate 16 kHz. Tính thời lượng clip. Nếu resample đúng sang 8 kHz, số mẫu xấp xỉ bao nhiêu để giữ nguyên thời lượng?

### Bài 2 — Window và hop

Với sample rate 16 kHz, n_fft=400 và hop_length=160, tính thời lượng cửa sổ và khoảng cách giữa hai frame theo mili giây.

### Bài 3 — Shape log-Mel

Một batch có 12 clip, 80 Mel bins và 300 frames. Nêu shape input cho CNN 2D và shape sequence nếu đưa vào GRU theo quy ước batch-first.

### Bài 4 — Chọn kiến trúc

Một tác vụ phân loại âm thanh môi trường có dataset 4.000 clip, clip dài 5 giây và cần baseline chạy nhanh trên CPU. Đề xuất kiến trúc đầu tiên và giải thích. Nêu một mô hình tiếp theo để so sánh nếu thứ tự sự kiện quan trọng.

### Bài 5 — Padding trong GRU

Một batch có số frame hợp lệ [100, 80, 55], nhưng tensor đã pad về 100 frame. Vì sao phải truyền lengths vào pack_padded_sequence? Nếu truyền [100, 100, 100] thì vấn đề gì xảy ra?

### Bài 6 — Causal và bidirectional

Vì sao bidirectional GRU có thể phù hợp phân loại clip offline nhưng không phù hợp trực tiếp với streaming cần dự đoán ngay khi audio đang được thu?

### Bài 7 — Class imbalance

Dataset có 900 mẫu lớp A và 100 mẫu lớp B. Một model đạt accuracy 90% nhưng recall lớp B bằng 0. Nêu metric và một số cách cải thiện cần thử.

### Bài 8 — Group split

Mỗi file ghi âm 60 giây được chia thành 12 crop 5 giây. Vì sao random split từng crop có thể gây leakage? Nên chia theo đơn vị nào?

### Bài 9 — Clip-level và event-level

Một clip 10 giây có tiếng còi chỉ xuất hiện trong 0,5 giây. Model dự đoán đúng clip có tiếng còi nhưng không xác định thời điểm. Đây là kết quả phù hợp cho bài toán nào và chưa đủ cho bài toán nào?

### Lời giải tự đối chiếu

**Bài 1.** Thời lượng \(160.000/16.000=10\) giây. Resample đúng sang 8 kHz giữ 10 giây nên có khoảng \(8.000\times10=80.000\) mẫu.

**Bài 2.** Window \(400/16.000=0,025\) giây = 25 ms. Hop \(160/16.000=0,01\) giây = 10 ms.

**Bài 3.** CNN: [12, 1, 80, 300]. GRU: [12, 300, 80]; lengths là vector [12] chứa số frame hợp lệ của từng clip.

**Bài 4.** Bắt đầu với CNN 2D trên log-Mel spectrogram, crop/pad độ dài cố định, vì CNN có thể học mẫu cục bộ và chạy song song. Nếu thứ tự sự kiện quan trọng, so sánh thêm GRU/BiGRU hoặc CRNN.

**Bài 5.** Packing giúp GRU dừng ở frame hợp lệ, không cập nhật hidden state bằng padding. Nếu truyền toàn 100, model xử lý thêm 20 và 45 frame padding ở hai mẫu ngắn, làm representation cuối bị ảnh hưởng.

**Bài 6.** Bidirectional GRU cần cả frame tương lai để tạo hidden representation. Streaming chưa có các frame tương lai nên phải chờ hoặc thay bằng unidirectional/causal model, gây thêm latency nếu đợi một cửa sổ.

**Bài 7.** Accuracy che khuất lớp B. Theo dõi macro F1, per-class recall, confusion matrix và PR-AUC lớp B. Thử class weights, balanced sampling, thu thập thêm mẫu B hoặc focal loss; đánh giá false positives sau điều chỉnh.

**Bài 8.** Crop cùng file có nền âm, speaker và thiết bị giống nhau. Random split có thể để crop gần như tương tự ở train và test. Chia theo file gốc hoặc recording session trước khi tạo crop.

**Bài 9.** Dự đoán đúng clip phù hợp clip-level classification. Nó chưa đủ cho sound event detection vì không cho biết onset/offset hoặc khoảng thời gian tiếng còi xuất hiện.

## 19. Checklist triển khai audio classifier

- [ ] Đã xác định single-label, multi-label hay event-level task.
- [ ] Sample rate và số kênh nhất quán giữa train/inference.
- [ ] Resample thực sự waveform, không chỉ sửa metadata.
- [ ] STFT/Mel parameters được cố định và version hóa.
- [ ] Log-Mel normalization dùng thống kê train hoặc policy đã xác định.
- [ ] Crop/padding không loại bỏ sự kiện quan trọng.
- [ ] Lengths phản ánh số frame hợp lệ sau feature extraction.
- [ ] CNN không bị ảnh hưởng không kiểm soát bởi padding trong pooling.
- [ ] RNN dùng packing/mask đúng khi sequence có độ dài khác nhau.
- [ ] Transformer dùng positional encoding và padding mask đúng.
- [ ] Augmentation bảo toàn nhãn theo đặc tính từng lớp.
- [ ] Train/validation/test được chia theo file gốc, speaker/session hoặc domain phù hợp.
- [ ] Đã kiểm tra class imbalance và báo per-class metrics.
- [ ] Loss phù hợp single-label hay multi-label.
- [ ] Đã đánh giá accuracy, macro F1, confusion matrix và metric theo mục tiêu.
- [ ] Đo latency end-to-end, memory và chi phí preprocessing.
- [ ] Đã so sánh baseline CNN với RNN/Transformer trong điều kiện công bằng.
- [ ] Model checkpoint đi kèm cấu hình preprocessing và label mapping.

**Ghi nhớ:** CNN học mẫu cục bộ trên spectrogram; RNN như GRU/LSTM mô hình hóa diễn tiến frame theo thời gian; Transformer dùng self-attention để kết nối các frame xa nhau. Log-Mel là biểu diễn phổ gọn và thường hiệu quả cho baseline, nhưng phải giữ nhất quán sample rate, STFT, Mel parameters và normalization. Với sequence biến độ dài, RNN cần lengths/packing, Transformer cần padding mask và masked pooling; CNN cần kiểm soát ảnh hưởng của padding. Chia dữ liệu theo file gốc, speaker hoặc session để tránh leakage. Hãy so sánh kiến trúc trên cùng protocol và đánh giá **macro F1, per-class recall, latency cùng khả năng tổng quát hóa** thay vì chỉ nhìn accuracy.
