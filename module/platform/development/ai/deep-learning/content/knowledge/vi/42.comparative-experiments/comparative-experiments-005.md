# So sánh mô hình dùng phổ với mô hình dùng waveform cho âm thanh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt waveform với biểu diễn thời gian–tần số như STFT và mel spectrogram.
2. Giải thích thông tin được giữ lại hoặc mất đi khi chuyển waveform sang magnitude spectrogram.
3. So sánh kiến trúc 1D CNN/temporal model với 2D CNN/Transformer trên spectrogram.
4. Phân tích trade-off về inductive bias, dữ liệu, compute, memory và khả năng triển khai.
5. Thiết kế benchmark công bằng, kiểm soát sample rate, duration, split, augmentation và pretrained data.
6. Chọn metric phù hợp cho audio classification, event detection, speech recognition và source separation.
7. Triển khai pipeline PyTorch cho mel spectrogram và raw waveform.
8. Đánh giá quality, latency, throughput, memory và độ ổn định qua nhiều seeds.
9. Xác định khi nào nên dùng spectrogram, waveform hoặc mô hình kết hợp.

Bài thuộc chương **So sánh thực nghiệm** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Với âm thanh, waveform là tín hiệu biên độ theo thời gian; spectrogram biểu diễn năng lượng hoặc biên độ theo các dải tần qua thời gian. Hai cách biểu diễn dẫn đến inductive bias và kiến trúc khác nhau, do đó không thể kết luận một cách luôn tốt hơn. Kết quả phụ thuộc task, dữ liệu, frontend, mô hình, ngân sách huấn luyện và điều kiện triển khai.

> **Ý chính:** Spectrogram biến tín hiệu thành cấu trúc thời gian–tần số mà CNN 2D có thể khai thác; raw waveform giữ tín hiệu theo mẫu thời gian và để mạng học bộ lọc từ dữ liệu. Magnitude spectrogram bỏ thông tin pha, trong khi complex STFT có thể giữ pha. So sánh có ý nghĩa phải dùng cùng dữ liệu và protocol, đồng thời báo quality lẫn chi phí thực tế.

## 1. Hai cách biểu diễn âm thanh

### 1.1. Waveform

Waveform số là chuỗi mẫu biên độ x[n], với n từ 0 đến N-1. Nếu sample rate là fs mẫu/giây, thời lượng tín hiệu là N/fs. Ví dụ, một đoạn mono dài 5 giây ở 16 kHz có 80.000 samples.

Waveform giữ trực tiếp các mẫu của dạng sóng theo thời gian, do đó bảo toàn thông tin biên độ, timing và quan hệ pha có trong tín hiệu đã lấy mẫu. Mạng nhận waveform phải học các bộ lọc để trích xuất đặc trưng có ích từ chuỗi dài này.

### 1.2. STFT và spectrogram

Short-Time Fourier Transform (STFT) phân tích tín hiệu trong các cửa sổ ngắn chồng lấn:

~~~text
X(m,k) = sum_n x[n + mH] w[n] exp(-j 2 pi k n / N_FFT)
~~~

Trong đó w là window function, H là hop length, N_FFT là số điểm FFT, m là frame theo thời gian và k là frequency bin. STFT tạo tensor phức gồm real và imaginary components.

Magnitude spectrogram dùng |X(m,k)|; power spectrogram dùng |X(m,k)| bình phương. Hai dạng này dễ đưa vào CNN 2D nhưng bỏ phase của từng bin. Complex spectrogram giữ cả real và imaginary components nên có thể giữ thông tin pha, đổi lại kiến trúc và loss cần xử lý số phức hoặc hai kênh tương ứng.

### 1.3. Mel spectrogram

Mel scale nén trục tần số theo cảm nhận thính giác. Một filterbank tổng hợp năng lượng từ các FFT bins thành các mel bands. Thường lấy log của mel power cộng epsilon để tạo log-mel spectrogram.

Log-mel spectrogram thường có kích thước nhỏ hơn linear-frequency spectrogram và là frontend phổ biến cho speech/audio classification. Việc chuyển sang mel làm giảm độ phân giải tần số theo cách có chủ đích; nó không phải biểu diễn không mất thông tin.

## 2. Spectrogram giữ gì và bỏ gì?

| Biểu diễn | Giữ lại | Mất hoặc nén |
|---|---|---|
| Raw waveform | Mẫu biên độ theo thời gian, timing và phase của tín hiệu lấy mẫu | Chưa có cấu trúc tần số tường minh; mạng phải tự học frontend |
| Complex STFT | Biên độ và phase theo time-frequency bins | Phụ thuộc window/FFT/hop; biểu diễn có redundancy do overlap |
| Magnitude/power STFT | Năng lượng theo thời gian và frequency bins | Bỏ phase |
| Mel spectrogram | Năng lượng theo thời gian trên mel bands, thường ở log scale | Nén frequency resolution và thường bỏ phase |

Không nên nói mọi spectrogram đều mất phase: điều này đúng với magnitude/power representation, không đúng với complex STFT được lưu đầy đủ.

### 2.1. Time–frequency resolution

Window dài hơn thường cải thiện phân giải tần số nhưng làm giảm khả năng định vị sự kiện rất ngắn theo thời gian. Window ngắn hơn cải thiện time localization nhưng frequency resolution thấp hơn. Đây là trade-off time–frequency, không thể tối đa đồng thời cả hai.

Hop length quyết định mức overlap và số frame. Hop nhỏ tạo nhiều frame hơn, tăng kích thước tensor và compute. Hop lớn giảm compute nhưng có thể bỏ qua chi tiết timing.

### 2.2. Tính bất biến và inductive bias

Spectrogram 2D cho phép CNN học các pattern cục bộ theo trục thời gian và tần số. Local patterns như harmonic stacks, onset và formant structures có thể được phát hiện bởi kernels 2D. Tuy nhiên, translation invariance theo frequency không phải lúc nào cũng đúng về mặt âm học: dịch một pattern từ low frequency lên high frequency có thể đổi ý nghĩa.

Waveform model nhận tín hiệu theo thời gian, có thể học filterbank và đặc trưng phù hợp với dữ liệu. Nó không bị ép dùng mel scale hoặc fixed windowing, nhưng thường phải học nhiều cấu trúc cơ bản hơn và có thể cần dữ liệu/compute lớn hơn.

## 3. Kiến trúc thường dùng với spectrogram

### 3.1. 2D CNN

Input thường có shape [batch, channels, frequency_bins, frames]. 2D CNN áp dụng convolution trên hai trục frequency và time. Các tầng đầu có thể học onset, harmonic bands và local textures; tầng sâu kết hợp chúng thành event hoặc semantic representations.

Ưu điểm:

- Tận dụng cấu trúc time–frequency có sẵn.
- Có thể dùng kiến trúc CNN và kỹ thuật transfer learning quen thuộc.
- Có ít time steps hơn raw waveform; tổng số phần tử còn phụ thuộc số mel/frequency bins và hop length.
- Dễ quan sát spectrogram và activation maps để debug.

Hạn chế:

- Chất lượng phụ thuộc frontend và lựa chọn FFT/window/hop/mel bins.
- Magnitude-only representation bỏ phase.
- Fixed frontend có thể loại bỏ thông tin hữu ích cho một số tác vụ.
- Frequency/time axes có semantics khác nhau dù convolution xử lý tương tự.

### 3.2. 2D ResNet, Efficient CNN và audio Transformers

Các kiến trúc thường gặp gồm ResNet-like CNN cho log-mel spectrogram, Efficient/Mobile CNN cho thiết bị hạn chế, Vision Transformer hoặc audio Transformer trên spectrogram patches, và convolutional stem kết hợp Transformer để giảm sequence length.

Transformer có thể học quan hệ dài hạn giữa các time-frequency patches, nhưng attention cost và memory phụ thuộc số tokens/patches. Patch size và spectrogram resolution cần được chọn theo latency/memory budget.

### 3.3. Augmentation trên spectrogram

- SpecAugment: time masking và frequency masking.
- Mixup/CutMix biến thể cho spectrogram.
- Time/frequency masking hoặc local erasing.
- Gain/noise/reverb augmentation trước khi tính spectrogram.

SpecAugment làm mất một số vùng thời gian/tần số trong training để tăng robustness. Không áp dụng masking tùy tiện lên mọi tác vụ: với pitch estimation hoặc narrowband event detection, frequency bands cụ thể có thể mang ý nghĩa thiết yếu.

## 4. Kiến trúc thường dùng với raw waveform

### 4.1. 1D CNN

Waveform input thường có shape [batch, channels, samples]. 1D convolution trượt theo trục thời gian.

Ưu điểm:

- Học filter trực tiếp từ waveform.
- Không cần cố định mel filterbank.
- Giữ chi tiết pha và timing ở input.
- Có thể tối ưu end-to-end với task objective.

Hạn chế:

- Sequence length rất lớn so với số frame spectrogram.
- Receptive field phải đủ rộng để nắm cấu trúc âm học dài.
- Downsampling/stride cần thiết kế cẩn thận để tránh aliasing hoặc mất onset.
- Training có thể cần nhiều dữ liệu và compute hơn.

### 4.2. Temporal convolution và residual waveform networks

Các mạng 1D residual hoặc temporal convolutional networks (TCN) dùng kernels, dilation và downsampling để tăng receptive field. Dilation lớn giúp nhìn context dài mà không tăng số layers tương ứng, nhưng có thể tạo sampling gaps nếu thiết kế không phù hợp.

Một waveform network thực tế thường có frontend convolution stride nhỏ, residual blocks để tăng channels và receptive field, downsampling theo thời gian để giảm sequence length, và pooling hoặc temporal head để tạo output.

### 4.3. Learnable filterbanks và Sinc-based frontends

Thay vì học mọi convolution weights tự do, có thể giới hạn filter đầu tiên theo cấu trúc band-pass hoặc sinc filters. Cách này tạo inductive bias gần filterbank, giảm số tham số frontend và có thể giúp học hiệu quả hơn trong một số setting.

Các kiến trúc như SincNet học cutoff frequencies của các filter dạng sinc. Đây vẫn là waveform-based learning dù frontend có cấu trúc tần số.

### 4.4. Pretrained waveform encoders

Các self-supervised speech/audio encoders có thể học representations từ lượng lớn waveform chưa gán nhãn. Fine-tuning student/head trên task downstream đôi khi giảm nhu cầu labels. Khi so sánh với spectrogram models, phải ghi rõ pretraining data, objective, compute và khả năng trùng lặp dữ liệu; nếu chỉ một nhánh được dùng pretrained encoder, kết luận sẽ lẫn ảnh hưởng của representation với lợi thế pretraining.

## 5. So sánh tổng quan

| Tiêu chí | Spectrogram-based | Raw waveform-based |
|---|---|---|
| Input | [B, C, F, T] | [B, C, N] |
| Frontend | STFT/mel, thường cố định | Học từ waveform hoặc learnable filterbank |
| Inductive bias | Time–frequency patterns | Temporal filters và waveform structure |
| Phase | Magnitude thường bỏ; complex STFT giữ | Giữ mẫu tín hiệu gốc |
| Temporal steps | Thường ít hơn | Bằng số waveform samples |
| Tổng số phần tử input | Phụ thuộc F × T, channels và hop length | Phụ thuộc channels × samples |
| Kiến trúc phổ biến | 2D CNN, ViT, audio Transformer | 1D CNN, TCN, waveform Transformer |
| Data requirement | Fixed frontend cung cấp prior hữu ích | End-to-end frontend có thể cần nhiều dữ liệu hơn |
| Interpretability | Spectrogram/attention dễ quan sát hơn | Filter và temporal activation cần phân tích |
| Streaming | Có thể streaming với STFT overlap buffer | Có thể streaming với causal/temporal model |
| Compute | Có thêm STFT/mel transform; model có thể gọn | Raw sequence dài; frontend và backbone có thể nặng |
| Điểm mạnh điển hình | Classification/event recognition, speech pipelines | End-to-end learning, phase-sensitive hoặc waveform-specific tasks |

Đây là xu hướng, không phải kết luận cố định. Một spectrogram Transformer có thể đắt hơn một waveform CNN nhỏ; một waveform model có thể nhanh hơn nếu kernel và downsampling phù hợp. Cần đo trên cùng hardware và workload.

## 6. Lựa chọn theo tác vụ

### 6.1. Audio classification

Ví dụ: nhận diện tiếng chó sủa, còi xe, tiếng máy móc hoặc thể loại âm nhạc.

Log-mel spectrogram + 2D CNN là baseline mạnh và dễ triển khai vì nhiều tác vụ phụ thuộc pattern thời gian–tần số. Raw waveform model phù hợp để kiểm tra liệu frontend học được có cải thiện quality, nhất là khi chi tiết pha/timing hữu ích hoặc dữ liệu đủ lớn.

### 6.2. Sound event detection

Sự kiện âm thanh có thời điểm bắt đầu/kết thúc, nên temporal resolution rất quan trọng. Cần so sánh frame-level/event-level metrics, latency và window/hop. Spectrogram giúp định vị vùng tần số; waveform model có thể giữ onset detail. Streaming detection cần causal context và đo detection delay.

### 6.3. Speech recognition

Speech recognition thường đánh giá bằng WER/CER. Log-mel frontend là lựa chọn phổ biến; raw waveform/self-supervised encoders có thể học representation mạnh từ pretraining. Cần kiểm soát tokenizer, language model decoding, text normalization và external data để so sánh công bằng.

### 6.4. Source separation và enhancement

Các tác vụ khôi phục waveform cần output phase/complex spectrum hoặc waveform trực tiếp. Magnitude-only input có thể không đủ để tái tạo tín hiệu chính xác nếu không có phase estimation/reconstruction stage. Có thể dùng complex spectrogram models, waveform-to-waveform models hoặc hybrid architectures.

Metric thường gồm SI-SDR/SI-SNR, STOI/PESQ khi phù hợp, cùng listening tests có protocol rõ. Objective metrics không thay thế đánh giá nghe có kiểm soát.

### 6.5. Acoustic scene và environmental monitoring

Spectrogram thường dễ phân tích dải tần và sự kiện; waveform hữu ích khi transient timing hoặc sensor-specific characteristics quan trọng. Domain shift theo microphone, vị trí, enclosure và noise cần được kiểm tra.

## 7. Những yếu tố quyết định chất lượng biểu diễn

### 7.1. Sample rate

Sample rate quyết định Nyquist frequency, bằng một nửa sample rate. Âm thanh 16 kHz chỉ biểu diễn được tần số dưới 8 kHz theo giới hạn lấy mẫu lý tưởng. Resampling không thể khôi phục tần số đã bị loại bỏ khi thu âm ở sample rate thấp. Cần thống nhất sample rate hoặc đánh giá rõ tác động khi resample.

### 7.2. Mono và stereo

Downmix stereo thành mono làm mất spatial/channel information. Với sound localization, binaural audio hoặc multi-microphone tasks, số channels và cách xử lý channel là một phần của input contract. Không downmix mặc định nếu spatial cues quan trọng.

### 7.3. Duration và crop policy

Clip dài hơn tạo nhiều waveform samples hoặc spectrogram frames hơn. Nếu model dùng fixed duration:

- Crop ngẫu nhiên khi training có thể tăng augmentation.
- Center crop khi evaluation có thể bỏ sự kiện ở đầu/cuối.
- Padding bằng zero có thể tạo vùng im lặng giả.
- Chunking cần quy tắc ghép scores/outputs rõ ràng.

Hai nhánh phải dùng cùng clip boundaries hoặc cùng policy được định nghĩa tương đương.

### 7.4. Normalization

Waveform có thể được normalize theo peak, RMS hoặc dataset statistics. Spectrogram có thể log-transform và normalize theo frequency bands hoặc global statistics. Không dùng thống kê validation/test để fit normalization. Ghi rõ normalization scope và chỉ fit trên training split.

## 8. Thiết kế benchmark công bằng

Một phép so sánh tốt cần cô lập câu hỏi: khác biệt do representation hay do dữ liệu, model size, pretraining hoặc compute?

### 8.1. Cố định dữ liệu và split

- Dùng cùng source recordings, labels và clip durations.
- Split theo speaker, recording session, device hoặc site khi cần để tránh leakage.
- Không để các crop gần như trùng từ cùng recording xuất hiện ở train và test.
- Giữ test set độc lập và chỉ dùng sau khi chọn cấu hình.
- Báo class distribution, duration distribution và subgroup coverage.

Với speech, split ngẫu nhiên theo utterance có thể làm cùng speaker xuất hiện ở train/test. Với environmental audio, cùng recording/location/device có thể rò rỉ đặc trưng nền. Chọn split theo đơn vị độc lập phù hợp với mục tiêu tổng quát hóa.

### 8.2. Cố định preprocessing và augmentation

Ghi lại sample rate và resampling implementation; mono/stereo và channel order; clip duration, crop, pad và chunk policy; waveform normalization; STFT window, FFT size, hop length, window function; mel bins, frequency limits, power/log transform và normalization; noise, gain, reverb, time stretch, pitch shift và masking.

Augmentations không cần giống thao tác từng bước nếu một thao tác chỉ có nghĩa trên một representation, nhưng phải tương đương về mục tiêu và mức độ biến đổi dữ liệu. Ví dụ, SpecAugment không tương đương chính xác với waveform noise augmentation.

### 8.3. Kiểm soát model và training budget

Nên báo ít nhất hai kiểu so sánh:

1. **Matched training budget:** cùng số samples/epochs hoặc compute budget để so hiệu quả học.
2. **Best practical configuration:** mỗi nhánh được tune hợp lý trong cùng giới hạn thời gian/compute.

Ngoài ra ghi parameter count, FLOPs/MACs nếu đo được và định nghĩa rõ, batch size, optimizer, learning-rate schedule, epochs, early stopping, số updates, pretrained checkpoint/corpus, GPU type/count, wall-clock và energy/cost nếu có.

Không thể đồng thời buộc mọi thứ bằng nhau khi hai input representation có chi phí frontend khác nhau. Vì vậy, báo cả model-only compute và end-to-end compute (gồm decode/resample/STFT) để người đọc hiểu trade-off.

### 8.4. Nhiều seeds và uncertainty

Chạy nhiều random seeds và báo mean ± standard deviation hoặc confidence interval. Với test predictions ghép cặp, có thể dùng paired bootstrap trên recordings/speakers thay vì coi mọi frame/crop là độc lập. Báo số runs và đơn vị resampling.

## 9. Metric đánh giá theo tác vụ

| Tác vụ | Metric chính | Metric bổ sung |
|---|---|---|
| Audio classification | Accuracy, macro-F1, balanced accuracy | AUROC, calibration, confusion matrix |
| Multi-label tagging | mAP, macro/micro F1 | Per-class AP, threshold sensitivity |
| Sound event detection | Event-based F1, segment-based F1 | Onset/offset error, detection delay |
| Speech recognition | WER, CER | Real-time factor, latency |
| Speaker verification | EER, minDCF | ROC/DET, subgroup performance |
| Source separation | SI-SDR/SI-SNR | STOI/PESQ khi phù hợp, listening test |
| Audio regression | MAE/RMSE | Calibration/uncertainty nếu có |

Không so sánh trực tiếp một metric giữa các tác vụ khác nhau. Đối với classification mất cân bằng, accuracy có thể gây hiểu lầm; macro-F1 hoặc balanced accuracy thường cung cấp thêm thông tin.

### 9.1. Quality gap và statistical significance

Nếu metric càng cao càng tốt, có thể định nghĩa delta quality bằng metric waveform trừ metric spectrogram. Nếu metric càng thấp càng tốt, định nghĩa hiệu số theo chiều ngược lại hoặc báo từng giá trị. Chỉ nói một nhánh “tốt hơn” khi chênh lệch có ý nghĩa thực tế và uncertainty đủ nhỏ; không dựa vào khác biệt rất nhỏ trên một seed.

## 10. PyTorch: tạo log-mel spectrogram

Ví dụ dùng torchaudio. Input waveform có shape [batch, samples] và đã resample về sample rate thống nhất. Transform trả log-mel features [batch, mel_bands, frames]; thêm channel dimension để đưa vào CNN 2D.

~~~python
import torch
import torchaudio


class LogMelFrontend(torch.nn.Module):
    def __init__(
        self,
        sample_rate=16000,
        n_fft=400,
        win_length=400,
        hop_length=160,
        n_mels=80,
    ):
        super().__init__()
        self.mel = torchaudio.transforms.MelSpectrogram(
            sample_rate=sample_rate,
            n_fft=n_fft,
            win_length=win_length,
            hop_length=hop_length,
            n_mels=n_mels,
            power=2.0,
        )

    def forward(self, waveform):
        if waveform.ndim != 2:
            raise ValueError("waveform cần shape [B, N]")
        if not torch.isfinite(waveform).all():
            raise ValueError("waveform chứa NaN hoặc Inf")
        mel_power = self.mel(waveform)
        log_mel = torch.log(mel_power.clamp_min(1e-8))
        return log_mel.unsqueeze(1)
~~~

Đây là log-power mel frontend, không phải log-magnitude STFT. Nếu model cần magnitude hoặc complex STFT, chọn transform và loss tương ứng. Với streaming, phải giữ overlap buffer giữa các chunks để STFT không tạo discontinuity ở ranh giới chunk.

## 11. PyTorch: baseline CNN cho spectrogram

Ví dụ CNN 2D tối giản cho classification. Input là [batch, 1, mel_bands, frames]; adaptive pooling giúp nhận frame lengths khác nhau trong giới hạn memory.

~~~python
import torch
import torch.nn as nn


class SpectrogramCNN(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=True),
        )
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.head = nn.Linear(128, num_classes)

    def forward(self, log_mel):
        x = self.features(log_mel)
        x = self.pool(x).flatten(1)
        return self.head(x)
~~~

Baseline này phù hợp minh họa, chưa phải kiến trúc state-of-the-art. Với event detection cần giữ temporal dimension ở head thay vì global average pool toàn bộ thời gian.

## 12. PyTorch: baseline CNN cho raw waveform

Ví dụ 1D CNN dùng stride để giảm chiều thời gian dần. Input có shape [batch, 1, samples] cho audio mono. Kernel và stride phải được chọn theo sample rate, duration và tần số sự kiện cần phát hiện.

~~~python
import torch
import torch.nn as nn


class ResidualWaveBlock(nn.Module):
    def __init__(self, channels, dilation):
        super().__init__()
        padding = 4 * dilation
        self.net = nn.Sequential(
            nn.Conv1d(
                channels, channels, kernel_size=9,
                padding=padding, dilation=dilation
            ),
            nn.BatchNorm1d(channels),
            nn.GELU(),
            nn.Conv1d(
                channels, channels, kernel_size=9,
                padding=padding, dilation=dilation
            ),
            nn.BatchNorm1d(channels),
        )
        self.activation = nn.GELU()

    def forward(self, x):
        return self.activation(x + self.net(x))


class WaveformCNN(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv1d(1, 32, kernel_size=15, stride=4, padding=7),
            nn.BatchNorm1d(32),
            nn.GELU(),
            nn.Conv1d(32, 64, kernel_size=9, stride=4, padding=4),
            nn.BatchNorm1d(64),
            nn.GELU(),
            nn.Conv1d(64, 128, kernel_size=7, stride=4, padding=3),
            nn.BatchNorm1d(128),
            nn.GELU(),
            ResidualWaveBlock(128, dilation=1),
            ResidualWaveBlock(128, dilation=2),
            ResidualWaveBlock(128, dilation=4),
            ResidualWaveBlock(128, dilation=8),
        )
        self.pool = nn.AdaptiveAvgPool1d(1)
        self.head = nn.Linear(128, num_classes)

    def forward(self, waveform):
        if waveform.ndim != 3:
            raise ValueError("waveform cần shape [B, 1, N]")
        x = self.features(waveform)
        x = self.pool(x).squeeze(-1)
        return self.head(x)
~~~

Các residual blocks dùng dilation để mở rộng receptive field sau khi downsample. Với audio dài hoặc task cần context dài hơn, vẫn cần tính receptive field theo kernel/stride/dilation và cân nhắc hierarchical pooling, temporal attention hoặc chunking. Không xem số layers tương đương với khả năng nhìn toàn bộ clip.

## 13. Quy trình thực nghiệm mẫu

Một protocol có thể tổ chức như sau:

1. Chọn một task và định nghĩa target metrics.
2. Chuẩn hóa sample rate, channels và clip policy.
3. Tạo train/validation/test split theo speaker/recording/device phù hợp.
4. Xây dựng spectrogram baseline và waveform baseline.
5. Match optimizer, scheduler, augmentation intent và training budget.
6. Tune mỗi nhánh trên validation với search budget được ghi rõ.
7. Chạy nhiều seeds và lưu checkpoint/config.
8. Đánh giá test một lần theo protocol đã khóa.
9. Đo inference latency, throughput và peak memory trên hardware mục tiêu.
10. Báo ablations và limitations.

### 13.1. Bảng kết quả cần báo

| Nhóm | Trường cần ghi |
|---|---|
| Data | Dataset/version, split unit, sample rate, duration, channels |
| Frontend | STFT/mel parameters hoặc waveform normalization |
| Model | Architecture, parameters, pretrained checkpoint |
| Training | Batch, optimizer, epochs/steps, seeds, compute budget |
| Quality | Primary/secondary metrics và confidence intervals |
| Efficiency | Preprocess time, model latency, end-to-end latency, throughput, memory |
| Deployment | Hardware, runtime, batch/concurrency, streaming constraints |

### 13.2. Ablation study

Với spectrogram: linear STFT vs mel; magnitude vs power/log-power; FFT/window/hop và số mel bins; SpecAugment on/off; fixed frontend vs learnable frontend.

Với waveform: kernel size/stride và downsampling schedule; raw waveform normalization; learnable filterbank vs unconstrained convolution; receptive field/dilation; pretrained vs training from scratch.

Với cả hai: data scale, augmentation, model capacity, training compute và duration/context window.

## 14. Streaming và triển khai thực tế

Không nên mặc định spectrogram là offline và waveform là streaming. Cả hai đều có thể streaming nếu kiến trúc và frontend được thiết kế causal hoặc có latency hữu hạn.

### 14.1. Spectrogram streaming

STFT cần overlap giữa các windows. Khi chia audio thành chunks, giữ buffer cuối chunk trước để tính frame tiếp theo đúng như xử lý toàn đoạn. Centered STFT có thể cần look-ahead samples; điều này tạo algorithmic latency. Có thể dùng causal/left-aligned framing nếu latency thấp quan trọng.

### 14.2. Waveform streaming

Waveform model cần causal convolution hoặc state cache để không nhìn vào future samples. Stride/downsampling phải duy trì alignment qua chunk boundaries. Reset state ở mỗi chunk có thể làm output không nhất quán.

### 14.3. Đo latency thực tế

Báo decode/resample time, feature extraction time (nếu có), model inference time, chunk duration và algorithmic look-ahead, end-to-end latency và real-time factor, throughput khi có concurrent streams, peak memory theo số streams.

Real-time factor (RTF) được định nghĩa bằng processing time chia cho audio duration. RTF nhỏ hơn 1 nghĩa là xử lý nhanh hơn thời lượng audio trong điều kiện đo. Tuy nhiên, RTF trung bình không cho biết chunk-level latency hoặc jitter.

## 15. Chọn spectrogram, waveform hay hybrid?

### 15.1. Ưu tiên spectrogram khi

- Dữ liệu vừa hoặc nhỏ và muốn inductive bias time–frequency mạnh.
- Task phụ thuộc rõ vào energy bands, harmonics hoặc spectral textures.
- Cần baseline gọn, dễ quan sát và dễ tái lập.
- Runtime có optimized 2D CNN kernels.
- Frontend STFT/mel đã phù hợp với domain.

### 15.2. Ưu tiên waveform khi

- Muốn học frontend end-to-end từ raw signal.
- Timing/phase hoặc chi tiết waveform có ý nghĩa.
- Có dữ liệu, compute hoặc pretrained waveform encoder đủ mạnh.
- Cần kiểm tra lợi ích của learned filterbanks.
- Task yêu cầu tái tạo waveform hoặc tối ưu objective trên tín hiệu.

### 15.3. Cân nhắc hybrid khi

- Spectral representation cung cấp global context nhưng waveform giữ fine timing.
- Model dùng waveform frontend học được rồi tạo latent time-frequency features.
- Có hai nhánh waveform/spectrogram và fusion ở intermediate representations.
- Một nhánh xử lý transient, nhánh kia xử lý harmonic/long-range structure.

Hybrid có thể cải thiện quality nhưng tăng memory, latency và complexity. Cần chứng minh mỗi nhánh đóng góp bằng ablation; nếu không, model chỉ phức tạp hơn mà không có lợi ích đo được.

## 16. Lỗi thường gặp khi so sánh

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi magnitude spectrogram là biểu diễn giữ toàn bộ tín hiệu | Bỏ qua phase loss | Phân biệt magnitude, power và complex STFT |
| So model pretrained với model train from scratch | Lẫn lợi thế pretraining với representation | Match pretraining data/budget hoặc báo riêng |
| Split ngẫu nhiên theo crop | Leakage từ cùng recording/speaker | Split theo recording/speaker/device |
| Không thống nhất sample rate | Input frequency content khác nhau | Resample có kiểm soát và ghi rõ |
| Downmix stereo tùy tiện | Mất spatial cues | Giữ channels khi task cần |
| Dùng center crop duy nhất | Bỏ sự kiện ở đầu/cuối | Multi-crop hoặc full-clip evaluation |
| Chỉ báo accuracy | Che giấu class imbalance | Macro-F1, balanced accuracy, per-class metrics |
| Chỉ đo model inference | Bỏ qua resampling/STFT cost | Đo cả preprocessing và end-to-end |
| Dùng một seed | Kết luận thiếu ổn định | Nhiều seeds và confidence intervals |
| Không đo streaming delay | RTF tốt nhưng phản hồi trễ | Báo look-ahead, chunk latency và jitter |
| Dùng cùng số epochs nhưng compute rất khác | So sánh training budget không công bằng | Báo epochs, updates, FLOPs/GPU-hours |
| Dùng SpecAugment như waveform augmentation tương đương | Mức biến đổi dữ liệu không tương đương | Mô tả augmentation intent và ablation |

## 17. Bài tập tự kiểm tra

### Bài 1 — Kích thước waveform

Một clip mono dài 4 giây được lấy mẫu ở 16 kHz.

1. Có bao nhiêu waveform samples?
2. Nếu đổi sample rate thành 48 kHz mà giữ nguyên duration, số samples thay đổi thế nào?
3. Nyquist frequency của hai sample rates là bao nhiêu?

### Bài 2 — STFT frames

Một waveform có 16.000 samples. STFT dùng n_fft=400, win_length=400, hop_length=160, center=False.

1. Số frames được tạo theo công thức valid framing là bao nhiêu?
2. Nếu giảm hop length xuống 80, số frames thay đổi thế nào?
3. Trade-off compute và temporal resolution là gì?

### Bài 3 — Phase

Một nhóm nghiên cứu nói magnitude spectrogram giữ nguyên toàn bộ thông tin waveform.

1. Phát biểu này sai ở đâu?
2. Complex STFT giữ thêm thông tin gì?
3. Khi nào phase có thể quan trọng?

### Bài 4 — Fair comparison

Spectrogram model đạt macro-F1 0,86; waveform model đạt 0,87. Waveform model dùng pretrained encoder trên corpus lớn hơn.

1. Có thể kết luận representation waveform tốt hơn không?
2. Cần kiểm soát hoặc báo thêm điều gì?
3. Thiết kế một ablation để tách ảnh hưởng pretraining.

### Bài 5 — Split leakage

Dataset có nhiều crops từ cùng một recording. Các crops được chia ngẫu nhiên vào train và test.

1. Vì sao metric có thể cao giả tạo?
2. Nên split theo đơn vị nào?
3. Cần kiểm tra leakage bằng cách nào?

### Bài 6 — Chọn metric

Bạn xây dựng hai hệ thống: audio event detection theo thời gian và speech recognition.

1. Chọn metric chính cho từng task.
2. Metric nào đo độ trễ phát hiện sự kiện?
3. Vì sao accuracy không phải metric đủ cho speech recognition?

### Bài 7 — Streaming

Một hệ thống xử lý 10 giây audio trong 2 giây nhưng phải đợi đủ 10 giây mới trả kết quả.

1. Tính RTF.
2. Hệ thống có phù hợp cảnh báo real-time không?
3. Cần đo thêm những đại lượng nào?

### Bài 8 — Chọn representation

Bạn cần nhận diện tiếng va đập ngắn và phân loại tiếng máy chạy liên tục trong môi trường công nghiệp.

1. Spectrogram và waveform có ưu/nhược điểm gì?
2. Thiết kế baseline và hybrid ablation.
3. Nêu protocol kiểm tra robustness theo microphone, vị trí và noise.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** 4 nhân 16.000 bằng 64.000 samples. Ở 48 kHz có 192.000 samples. Nyquist lần lượt là 8 kHz và 24 kHz; resampling lên 48 kHz không tạo lại tần số đã mất trong bản thu 16 kHz.

**Bài 2.** Với center=False, số frames là floor((N-win_length)/hop)+1. Hop 160: floor((16000-400)/160)+1 = 98 frames. Hop 80: 196 frames. Hop nhỏ tăng temporal sampling và compute/memory.

**Bài 3.** Magnitude loại bỏ phase của complex STFT nên không giữ đầy đủ thông tin để tái tạo waveform duy nhất. Complex STFT giữ real/imaginary hoặc magnitude/phase. Phase quan trọng trong reconstruction, source separation và enhancement.

**Bài 4.** Chưa thể kết luận waveform representation tốt hơn vì pretraining corpus/compute là confounder. Cần ghi dữ liệu, checkpoint, updates và compute. So sánh waveform encoder train from scratch hoặc pretrain cả hai nhánh với corpus/budget tương đương.

**Bài 5.** Crops gần nhau có nền, speaker, noise và nội dung trùng nên test không độc lập. Split theo recording/session/speaker hoặc site tùy mục tiêu. Kiểm tra source IDs, duplicate hashes và overlap metadata giữa splits.

**Bài 6.** Event detection dùng event-based/segment-based F1; speech recognition dùng WER/CER. Detection delay hoặc onset/offset error đo thời điểm phát hiện. Accuracy không phản ánh insertions, deletions và substitutions trong chuỗi từ.

**Bài 7.** RTF = 2/10 = 0,2. Xử lý nhanh hơn thời lượng audio nhưng không real-time nếu đợi hết clip mới trả output. Cần chunk latency, algorithmic look-ahead, jitter, detection delay và streaming throughput.

**Bài 8.** Spectrogram giúp nhận diện harmonic/spectral patterns và dễ kiểm tra; waveform giữ transient timing/phase nhưng input dài và cần receptive field phù hợp. So sánh log-mel CNN, waveform 1D CNN và hybrid với ablation từng nhánh. Test trên microphone/site held-out, noise/gain/reverb conditions và báo macro-F1, event delay, latency, memory.

</details>

## 18. Checklist trước khi kết luận mô hình nào tốt hơn

- [ ] Tác vụ, input duration và deployment setting được định nghĩa.
- [ ] Phân biệt rõ raw waveform, complex STFT, magnitude/power STFT và mel spectrogram.
- [ ] Sample rate, channels, resampling và crop/pad policy được cố định.
- [ ] Spectrogram parameters (FFT/window/hop/mel/log) được ghi.
- [ ] Waveform normalization và model receptive field được ghi.
- [ ] Split theo speaker/recording/device/site phù hợp, tránh leakage.
- [ ] Pretrained checkpoints, pretraining data và compute được công bố.
- [ ] Training budget và augmentation intent được so sánh công bằng.
- [ ] Metric chính/phụ phù hợp task và class distribution.
- [ ] Có nhiều seeds và uncertainty estimates.
- [ ] Đo preprocessing cost, model latency, throughput và peak memory.
- [ ] Streaming benchmark báo chunk latency, look-ahead và RTF.
- [ ] Có ablation cho frontend, architecture và augmentation.
- [ ] Kết luận nêu giới hạn dữ liệu, domain và hardware.

**Kết luận:** Spectrogram và waveform là hai lựa chọn biểu diễn bổ sung hơn là hai đối thủ có một đáp án chung. Spectrogram cung cấp cấu trúc thời gian–tần số hữu ích và thường tạo baseline hiệu quả; waveform cho phép học frontend trực tiếp và giữ chi tiết tín hiệu, nhưng có thể cần nhiều compute và dữ liệu hơn. Chỉ benchmark có kiểm soát, metric đúng task và đo chi phí end-to-end mới cho biết lựa chọn nào phù hợp với ứng dụng âm thanh cụ thể.
