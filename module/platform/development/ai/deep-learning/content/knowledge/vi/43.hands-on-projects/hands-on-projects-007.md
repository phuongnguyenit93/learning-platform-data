# Phân loại sự kiện âm thanh bằng log-mel spectrogram và mạng nơ-ron

Dự án này xây dựng một pipeline phân loại sự kiện âm thanh từ waveform đến dự đoán lớp. Âm thanh được chuẩn hóa về sample rate và độ dài thống nhất, chuyển thành log-mel spectrogram, sau đó đưa vào mạng convolutional neural network (CNN). Quy trình bao gồm tổ chức dữ liệu, chia tập không rò rỉ, huấn luyện, đánh giá, phân tích lỗi và đóng gói inference.

Log-mel spectrogram biểu diễn năng lượng âm thanh theo thời gian và các dải tần mel. Biểu diễn này giữ cấu trúc thời gian–tần số, đồng thời nén trục tần số theo thang mel gần với độ phân giải cảm nhận của thính giác. CNN có thể học các mẫu như tiếng gõ, còi, tiếng động cơ, tiếng chó sủa hoặc tiếng mưa từ các vùng thời gian–tần số.

Bài học thuộc chương **Dự án thực hành** của mô-đun **AI_DEEP_LEARNING**, tập trung vào phân loại sự kiện âm thanh bằng log-mel spectrogram và mạng nơ-ron. Ví dụ triển khai dùng bài toán **single-label clip classification**: mỗi clip có một nhãn chính. Nếu dữ liệu có nhiều sự kiện đồng thời và nhiều nhãn đúng cho cùng clip, cần chuyển sang thiết kế multi-label được nêu ở phần đánh giá.

## 1. Kết quả cần đạt

Sau khi hoàn thành dự án, người học có thể:

1. Xây dựng manifest chứa đường dẫn audio, nhãn, nhóm nguồn và split.
2. Chia train/validation/test theo recording, subject, session hoặc nguồn để tránh leakage.
3. Đọc waveform, chuyển stereo thành mono theo một chính sách nhất quán và resample.
4. Chuẩn hóa clip về độ dài phù hợp với bài toán.
5. Tính log-mel spectrogram bằng PyTorch/Torchaudio.
6. Áp dụng augmentation chỉ trên tập train.
7. Xây dựng CNN nhận tensor spectrogram và dự đoán class logits.
8. Huấn luyện với Cross Entropy, class weighting và early stopping.
9. Đánh giá bằng macro-F1, balanced accuracy, per-class metrics và confusion matrix.
10. Phân tích lỗi theo lớp, chất lượng âm thanh và điều kiện ghi âm.
11. Lưu checkpoint kèm label mapping và cấu hình preprocessing.
12. Viết hàm inference sử dụng cùng preprocessing với lúc huấn luyện.

### Môi trường thực hành

Dùng Python 3.10 trở lên với PyTorch và Torchaudio có phiên bản tương thích với nhau, cùng NumPy, pandas và scikit-learn. Ghi lại phiên bản thư viện và CUDA/runtime nếu có GPU; không cài một bản Torchaudio không khớp bản PyTorch vì audio operators có thể không hoạt động.

## 2. Phát biểu bài toán và giả định

### 2.1. Input và output

Một clip audio có waveform:

\[
x[n],\quad n=0,\ldots,N-1.
\]

Sau preprocessing, clip có sample rate \(f_s\) và số mẫu cố định \(N=f_sT_c\), trong đó \(T_c\) là thời lượng clip tính bằng giây.

Mô hình dự đoán một trong C lớp:

\[
\hat y=\arg\max_{c\in\{0,\ldots,C-1\}}p_\theta(c\mid x).
\]

Trong huấn luyện, mạng trả logits \(z\in\mathbb{R}^{C}\). Dùng Cross Entropy trực tiếp trên logits; không thêm softmax trước loss vì CrossEntropyLoss đã kết hợp log-softmax và negative log likelihood.

### 2.2. Single-label và multi-label

Dự án chính giả định mỗi clip có một nhãn mục tiêu. Ví dụ một clip được gán dog_bark hoặc siren.

Nếu một clip có thể đồng thời chứa nhiều sự kiện, ví dụ rain và thunder, bài toán là multi-label:
- Output dùng một logit cho mỗi class.
- Activation xác suất dùng sigmoid độc lập theo class.
- Loss thường là BCEWithLogitsLoss.
- Metric gồm per-class average precision, macro/micro F1 và threshold-specific precision/recall.
- Threshold cần chọn trên validation, không tối ưu trên test.

Không chuyển một bài toán multi-label thành single-label bằng cách lấy nhãn phổ biến nhất nếu điều đó làm mất ý nghĩa dữ liệu.

### 2.3. Phân loại clip và phát hiện thời điểm sự kiện

Clip classification trả lời “clip này có sự kiện nào là chính?”. Nó không xác định chính xác thời điểm bắt đầu/kết thúc sự kiện.

Nếu yêu cầu là event detection trên audio dài:
1. Chia stream thành các cửa sổ trượt.
2. Chạy clip classifier trên từng cửa sổ.
3. Gộp các cửa sổ liên tiếp theo class và threshold.
4. Làm mượt kết quả, áp dụng minimum duration/merge gap.
5. Đánh giá cả class và temporal localization.

Kết quả cửa sổ trượt chỉ cho vị trí xấp xỉ theo window/hop. Muốn đánh giá event boundaries chính xác cần nhãn thời gian và metric localization phù hợp.

### 2.4. Xác định yêu cầu trước khi chọn cấu hình

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Domain | Âm thanh môi trường, thiết bị, giao thông, gia đình hay công nghiệp? |
| Classes | Danh sách nhãn và định nghĩa từng lớp là gì? |
| Unit | Một file, một recording hay một cửa sổ là một sample? |
| Label | Single-label hay multi-label? Có nhãn unknown/other không? |
| Sample rate | Nguồn có sample rate nào và cần giữ dải tần đến đâu? |
| Duration | Clip ngắn nhất/dài nhất và event duration là bao nhiêu? |
| Split | Có subject/session/site/source IDs để tách nhóm không? |
| Deployment | CPU hay GPU, batch hay streaming, latency budget là gì? |

Các con số trong ví dụ dưới đây là cấu hình khởi đầu minh họa. Cần điều chỉnh theo dataset, dải tần của sự kiện và thiết bị triển khai; chúng không phải thông số tối ưu phổ quát.

## 3. Chuẩn bị dữ liệu và manifest

### 3.1. Chọn dataset có nguồn gốc rõ ràng

Có thể dùng một bộ dữ liệu công khai về âm thanh môi trường hoặc dữ liệu do tổ chức thu thập. Trước khi sử dụng, ghi:
- Nguồn tải hoặc quy trình thu thập.
- License và điều kiện sử dụng.
- Danh sách class và định nghĩa label.
- Sample rate, bit depth, số channel.
- Cách chia tập chính thức nếu dataset cung cấp.
- Các recording/session/subject có liên quan.
- Hạn chế về privacy, consent và retention.

Nếu dataset có official split được thiết kế theo recording hoặc source, ưu tiên giữ split đó và ghi rõ protocol. Không tự trộn lại official test set để tìm cấu hình tốt hơn.

### 3.2. Cấu trúc thư mục gợi ý

~~~text
audio-event-project/
├── data/
│   ├── raw/
│   │   ├── event_a/
│   │   ├── event_b/
│   │   └── event_c/
│   └── manifests/
│       ├── manifest_all.csv
│       ├── train.csv
│       ├── validation.csv
│       └── test.csv
├── configs/
│   └── baseline.yaml
├── checkpoints/
├── reports/
│   ├── metrics.json
│   └── confusion_matrix.csv
└── src/
    ├── dataset.py
    ├── model.py
    ├── train.py
    └── predict.py
~~~

Đây là cách tổ chức tham khảo. Đường dẫn dữ liệu thực tế có thể khác, nhưng manifest và checkpoint cần giữ đủ thông tin để tái lập.

### 3.3. Manifest

Mỗi dòng mô tả một clip:

| Field | Ý nghĩa | Ví dụ |
|---|---|---|
| file_path | Đường dẫn tương đối tới audio | event_a/rec_001.wav |
| label | Nhãn chính | dog_bark |
| group_id | Nhóm recording/subject/session/source | session_01 |
| duration_sec | Thời lượng clip | 5.0 |
| sample_rate | Sample rate gốc | 44100 |
| split | Train/validation/test | train |

group_id là trường quan trọng để chống leakage. Nếu nhiều clip được cắt từ cùng một recording, tất cả phải nằm trong cùng một split. Tùy domain, group có thể là speaker, subject, thiết bị, địa điểm, ngày ghi âm hoặc session.

### 3.4. Không chia ngẫu nhiên các đoạn cắt từ cùng recording

Nếu một recording dài được cắt thành nhiều clip, các clip có thể chứa cùng nền âm, micro, người nói hoặc sự kiện. Chia ngẫu nhiên từng clip có thể khiến train và test gần như trùng nguồn.

Hãy chia theo group trước, rồi mới cắt thành windows. Nếu dùng official split, xác minh group IDs không giao nhau giữa các split.

### 3.5. Kiểm tra dữ liệu trước huấn luyện

Tạo báo cáo:
- File không đọc được.
- Sample rate và channel count.
- Duration min/median/max.
- Clip rỗng hoặc gần như im lặng.
- Label counts.
- Group counts theo label.
- Trùng file/hash.
- Nhãn thiếu hoặc label ngoài vocabulary.
- Các group có cùng nguồn xuất hiện ở nhiều split.

Không xóa im lặng hoặc outlier chỉ vì chúng làm metric xấu. Trước tiên xác định chúng là lỗi thu thập hay trường hợp hợp lệ của production.

## 4. Chia train, validation và test

### 4.1. Vai trò của từng split

- **Train:** fit model parameters, class weights và preprocessing statistics.
- **Validation:** chọn hyperparameters, early stopping, threshold và model checkpoint.
- **Test:** ước lượng chất lượng cuối cùng sau khi đã khóa cấu hình.

Không dùng test để chọn số mel bins, clip duration, augmentation hay threshold.

### 4.2. Stratified group split

Khi không có official split, có thể dùng StratifiedGroupKFold để cố gắng giữ tỷ lệ class trong khi không tách group. Ví dụ dưới đây tạo một test fold, sau đó chia phần còn lại thành train và validation.

~~~python
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold


def make_group_splits(manifest, seed=42):
    required = {"file_path", "label", "group_id"}
    missing = required - set(manifest.columns)
    if missing:
        raise ValueError(f"Manifest thiếu cột: {sorted(missing)}")

    if manifest["file_path"].duplicated().any():
        raise ValueError("Manifest có file_path trùng lặp")

    if manifest[["label", "group_id"]].isna().any().any():
        raise ValueError("label và group_id không được rỗng")

    outer = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=seed,
    )

    train_val_pos, test_pos = next(
        outer.split(
            manifest,
            y=manifest["label"],
            groups=manifest["group_id"],
        )
    )

    train_val = manifest.iloc[train_val_pos].copy()

    inner = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=seed + 1,
    )

    train_pos, val_pos = next(
        inner.split(
            train_val,
            y=train_val["label"],
            groups=train_val["group_id"],
        )
    )

    train = train_val.iloc[train_pos].copy()
    validation = train_val.iloc[val_pos].copy()
    test = manifest.iloc[test_pos].copy()

    train_groups = set(train["group_id"])
    val_groups = set(validation["group_id"])
    test_groups = set(test["group_id"])

    assert train_groups.isdisjoint(val_groups)
    assert train_groups.isdisjoint(test_groups)
    assert val_groups.isdisjoint(test_groups)

    classes = set(manifest["label"])
    for name, frame in [
        ("train", train),
        ("validation", validation),
        ("test", test),
    ]:
        missing_classes = classes - set(frame["label"])
        if missing_classes:
            raise ValueError(
                f"{name} thiếu class: {sorted(missing_classes)}. "
                "Cần điều chỉnh group split hoặc dùng official split phù hợp."
            )

    train = train.assign(split="train")
    validation = validation.assign(split="validation")
    test = test.assign(split="test")

    return pd.concat(
        [train, validation, test],
        axis=0,
    ).sort_index()
~~~

StratifiedGroupKFold chỉ cố gắng cân bằng phân phối lớp; với class hiếm hoặc group chứa nhiều label, một fold có thể thiếu class. Nếu code báo thiếu class, xem lại số group, số fold và cách định nghĩa group; không nhân bản sample sang test để lấp class. Với dataset nhỏ, dùng official split hoặc thiết kế split thủ công có ghi nhận.

### 4.3. Lưu split cố định

Sau khi tạo split, lưu manifest đã gắn nhãn split và version hóa. Mọi lần chạy model phải dùng cùng file split để so sánh công bằng.

~~~python
import pandas as pd


manifest = pd.read_csv("data/manifests/manifest_all.csv")
split_manifest = make_group_splits(manifest, seed=42)
split_manifest.to_csv(
    "data/manifests/manifest_group_split_seed42.csv",
    index=False,
)

# Từ lần chạy tiếp theo, nạp lại đúng split đã lưu.
manifest = pd.read_csv(
    "data/manifests/manifest_group_split_seed42.csv"
)
~~~

### 4.4. Kiểm tra phân phối

Báo số clip, số group và số mẫu từng class trong mỗi split. Tỷ lệ class không cần giống tuyệt đối nếu group split không cho phép, nhưng chênh lệch lớn phải được ghi nhận và cân nhắc trong đánh giá.

## 5. Waveform và preprocessing

### 5.1. Sample rate

Sample rate là số mẫu waveform mỗi giây. Nếu audio được thu ở 44.1 kHz nhưng model dùng 16 kHz, cần resample waveform. Không được chỉ thay metadata sample rate mà không resample dữ liệu.

Với sample rate 16 kHz, Nyquist frequency là 8 kHz. Nếu sự kiện có thông tin quan trọng ở tần số cao hơn, không thể giữ phần đó sau khi downsample xuống 16 kHz. Chọn sample rate dựa trên nội dung âm thanh và chi phí inference.

### 5.2. Stereo sang mono

Ví dụ dùng trung bình các channel:

\[
x_{\mathrm{mono}}[n]=\frac{1}{C}\sum_{c=1}^{C}x_c[n].
\]

Đây là chính sách đơn giản, không phù hợp mọi recording. Nếu hai channel có phase khác nhau, phép trung bình có thể làm suy giảm một số thành phần. Nếu vị trí nguồn âm hoặc spatial cues quan trọng, giữ stereo hoặc dùng mô hình nhiều channel.

### 5.3. Resampling

Khi file có sample rate khác target rate, dùng resampler có anti-alias filtering:

~~~python
import torch
import torchaudio


def load_mono_resampled(path, target_sample_rate=16000):
    waveform, source_sample_rate = torchaudio.load(str(path))

    if waveform.ndim != 2 or waveform.shape[0] == 0 or waveform.shape[1] == 0:
        raise ValueError(f"Waveform không hợp lệ: {path}")

    if not torch.isfinite(waveform).all():
        raise ValueError(f"Waveform chứa NaN/Inf: {path}")

    # Chính sách baseline: trộn các channel thành mono.
    waveform = waveform.mean(dim=0, keepdim=True)

    if source_sample_rate != target_sample_rate:
        waveform = torchaudio.functional.resample(
            waveform,
            orig_freq=source_sample_rate,
            new_freq=target_sample_rate,
        )

    return waveform
~~~

Cần kiểm tra clipping, NaN/Inf và file decode lỗi. Không normalize biên độ từng clip một cách máy móc nếu loudness/amplitude là tín hiệu có ý nghĩa cho task. Nếu cần loudness normalization, xác định thuật toán và áp dụng nhất quán.

### 5.4. Độ dài clip cố định

CNN batch training cần tensor cùng kích thước. Có thể:
- Pad clip ngắn bằng zero.
- Crop clip dài về duration mục tiêu.
- Dùng sliding windows cho recording dài.
- Dùng pooling/masking nếu kiến trúc hỗ trợ độ dài biến thiên.

Ví dụ clip dài 5 giây ở 16 kHz có 80.000 samples. Đây là cấu hình minh họa, không phải giới hạn của dự án.

### 5.5. Chọn crop có xét vị trí sự kiện

Random crop chỉ hợp lý khi nhãn clip vẫn đúng với phần crop được chọn. Nếu event chỉ xuất hiện trong một đoạn rất ngắn, random crop có thể cắt mất event nhưng vẫn giữ nhãn cũ, tạo label noise.

Với clip-level labels, cân nhắc:
- Dùng toàn bộ clip nếu độ dài cho phép.
- Center crop nếu event được căn giữa theo dataset design.
- Dùng nhiều crops và aggregate prediction.
- Dùng weakly supervised/multiple-instance learning khi chỉ biết clip có event nhưng không biết timestamp.

Không giả định crop bất kỳ vẫn giữ nhãn.

## 6. Log-mel spectrogram

### 6.1. STFT

Short-Time Fourier Transform (STFT) phân tích waveform trong các cửa sổ ngắn chồng lấp. Với window \(w[n]\), FFT size N và hop length H:

\[
X(m,k)=\sum_{n=0}^{N-1}x[n+mH]w[n]e^{-j2\pi kn/N}.
\]

m là frame theo thời gian, k là frequency bin. STFT cho biết năng lượng từng tần số thay đổi theo thời gian.

### 6.2. Mel filterbank

Thang mel phân bố các dải tần theo độ phân giải cảm nhận. Mel filterbank gộp năng lượng từ các FFT bins thành M mel bands:

\[
S_{\mathrm{mel}}(m,r)
=\sum_k H_r(k)|X(m,k)|^2,
\]

trong đó \(H_r(k)\) là filter thứ r.

Dùng power spectrogram trong ví dụ (power=2). Nếu dùng magnitude (power=1), cách tính và scale sẽ khác; cần ghi rõ trong config.

### 6.3. Log compression

Năng lượng có dynamic range lớn. Dùng log compression:

\[
L(m,r)=10\log_{10}(S_{\mathrm{mel}}(m,r)+\epsilon).
\]

Log-mel spectrogram giữ cấu trúc hai chiều:
- Trục dọc: mel frequency bins.
- Trục ngang: thời gian.
- Giá trị pixel: log power hoặc dB.

CNN xử lý biểu diễn này tương tự ảnh một channel, nhưng hai trục có ý nghĩa vật lý khác nhau.

### 6.4. Cấu hình khởi đầu

| Tham số | Giá trị minh họa | Ý nghĩa |
|---|---:|---|
| Sample rate | 16.000 Hz | Tần số lấy mẫu |
| Clip duration | 5 giây | Độ dài waveform |
| n_fft | 1.024 | FFT size |
| win_length | 1.024 | Độ dài cửa sổ |
| hop_length | 256 | Khoảng cách frame |
| n_mels | 64 | Số mel bands |
| f_min | 50 Hz | Biên tần thấp |
| f_max | 7.600 Hz | Biên tần cao |
| power | 2.0 | Power spectrogram |
| top_db | 80 dB | Giới hạn dynamic range sau log |

Với 16 kHz, Nyquist là 8 kHz nên f_max=7600 nằm dưới Nyquist. n_fft=1024 tương ứng cửa sổ khoảng 64 ms; hop_length=256 tương ứng bước khoảng 16 ms. Nếu event rất ngắn, có thể cần cửa sổ ngắn hơn; nếu cần phân giải tần số tốt hơn, có thể cần cửa sổ dài hơn.

### 6.5. Tính log-mel bằng Torchaudio

~~~python
import torch
import torchaudio


class LogMelExtractor:
    def __init__(
        self,
        sample_rate=16000,
        n_fft=1024,
        win_length=1024,
        hop_length=256,
        n_mels=64,
        f_min=50.0,
        f_max=7600.0,
        power=2.0,
        center=False,
        top_db=80.0,
    ):
        if f_max >= sample_rate / 2:
            raise ValueError("f_max phải nhỏ hơn Nyquist frequency")
        if power not in (1.0, 2.0):
            raise ValueError("Ví dụ này chỉ hỗ trợ power=1.0 hoặc power=2.0")

        self.mel = torchaudio.transforms.MelSpectrogram(
            sample_rate=sample_rate,
            n_fft=n_fft,
            win_length=win_length,
            hop_length=hop_length,
            n_mels=n_mels,
            f_min=f_min,
            f_max=f_max,
            power=power,
            center=center,
        )

        self.to_db = torchaudio.transforms.AmplitudeToDB(
            stype="power" if power == 2.0 else "magnitude",
            top_db=top_db,
        )

    def __call__(self, waveform):
        # waveform shape [1, num_samples]
        mel_power = self.mel(waveform)
        log_mel = self.to_db(mel_power)
        return log_mel
~~~

center=False tránh việc STFT tự pad ở hai đầu frame. Nếu dùng center=True hoặc một thư viện khác, số frame và biên thời gian có thể khác. Không trộn spectrogram được tạo từ các cấu hình khác nhau trong cùng một dataset.

### 6.6. Chuẩn hóa log-mel

Có thể chuẩn hóa theo từng mel band bằng mean/std tính từ training data:

\[
\tilde L_{r,t}=\frac{L_{r,t}-\mu_r}{\sigma_r+\epsilon}.
\]

Chỉ fit \(\mu_r,\sigma_r\) trên train. Dùng cùng thống kê cho validation, test và inference. Không tính mean/std từ toàn bộ dataset vì sẽ đưa thông tin phân phối test vào preprocessing.

Ví dụ tính thống kê từ training spectrograms chưa augmentation:

~~~python
import torch


@torch.inference_mode()
def estimate_mel_statistics(loader, device):
    total = None
    total_square = None
    count = 0

    for spectrograms, _ in loader:
        # [B, 1, mel_bins, frames] -> [B, mel_bins, frames]
        values = spectrograms[:, 0].to(device)

        batch_sum = values.sum(dim=(0, 2))
        batch_square = values.square().sum(dim=(0, 2))

        total = batch_sum if total is None else total + batch_sum
        total_square = (
            batch_square
            if total_square is None
            else total_square + batch_square
        )

        count += values.shape[0] * values.shape[2]

    if count == 0:
        raise ValueError("Training loader rỗng")

    mean = total / count
    variance = (total_square / count - mean.square()).clamp_min(0.0)
    std = variance.sqrt().clamp_min(1e-5)

    return mean.cpu(), std.cpu()
~~~

Để tính thống kê, dùng training dataset không augmentation và chưa áp dụng mel normalization. Sau đó lưu mean/std trong checkpoint hoặc artifact preprocessing. Trong thực tế có thể ước lượng trên một tập con train đủ đại diện nếu dữ liệu lớn, nhưng phải cố định cách lấy mẫu.

## 7. Augmentation cho audio

### 7.1. Mục tiêu

Augmentation tạo biến thiên hợp lý để model không phụ thuộc quá mức vào recording conditions. Augmentation phải giữ nhãn với xác suất cao.

Một số kỹ thuật:
- Random gain.
- Background noise ở mức phù hợp.
- Time shift.
- Random crop nếu nhãn vẫn hợp lệ.
- Frequency masking.
- Time masking.
- Mixup nếu cách trộn label phù hợp task.

### 7.2. SpecAugment

SpecAugment che một số dải mel hoặc khoảng thời gian trên spectrogram. Ví dụ:
- Frequency masking: che một số mel bands.
- Time masking: che một số frames.

~~~python
import torchaudio


frequency_mask = torchaudio.transforms.FrequencyMasking(
    freq_mask_param=8,
)

time_mask = torchaudio.transforms.TimeMasking(
    time_mask_param=30,
)


def apply_spec_augment(log_mel):
    log_mel = frequency_mask(log_mel)
    log_mel = time_mask(log_mel)
    return log_mel
~~~

Chỉ áp dụng augmentation trên train. Validation/test dùng preprocessing xác định và không random. Mức mask phải đủ nhẹ để không xóa toàn bộ đặc trưng của event ngắn.

### 7.3. Augmentation không phù hợp

- Pitch shift quá mạnh có thể đổi danh tính nguồn âm.
- Time stretch có thể làm thay đổi temporal cues.
- Noise lớn có thể che mất sự kiện.
- Crop sai vị trí có thể bỏ event nhưng giữ nhãn.
- Mixup giữa hai class có thể tạo sample không còn có một label duy nhất.

Bắt đầu bằng augmentation đơn giản, đo từng kỹ thuật bằng ablation và kiểm tra ví dụ nghe/spectrogram trước khi tăng độ mạnh.

## 8. Dataset class và DataLoader

Đoạn code sau minh họa dataset cho manifest đã có split. file_path là đường dẫn tương đối từ data_root; label_to_idx được tạo từ train labels.

~~~python
from pathlib import Path

import torch
import torch.nn.functional as F
import torchaudio
from torch.utils.data import Dataset


class AudioEventDataset(Dataset):
    def __init__(
        self,
        manifest,
        data_root,
        label_to_idx,
        sample_rate=16000,
        clip_seconds=5.0,
        n_fft=1024,
        win_length=None,
        hop_length=256,
        n_mels=64,
        f_min=50.0,
        f_max=7600.0,
        power=2.0,
        center=False,
        top_db=80.0,
        training=False,
        random_crop=False,
        mel_mean=None,
        mel_std=None,
    ):
        self.frame = manifest.reset_index(drop=True)
        self.data_root = Path(data_root)
        self.label_to_idx = label_to_idx
        self.sample_rate = sample_rate
        self.target_samples = int(sample_rate * clip_seconds)
        self.training = training
        self.random_crop = random_crop
        if win_length is None:
            win_length = n_fft

        self.mel_extractor = LogMelExtractor(
            sample_rate=sample_rate,
            n_fft=n_fft,
            win_length=win_length,
            hop_length=hop_length,
            n_mels=n_mels,
            f_min=f_min,
            f_max=f_max,
            power=power,
            center=center,
            top_db=top_db,
        )

        self.mel_mean = mel_mean
        self.mel_std = mel_std

        self.frequency_mask = torchaudio.transforms.FrequencyMasking(8)
        self.time_mask = torchaudio.transforms.TimeMasking(30)

    def __len__(self):
        return len(self.frame)

    def _fit_length(self, waveform):
        length = waveform.shape[-1]

        if length > self.target_samples:
            max_start = length - self.target_samples

            if self.training and self.random_crop:
                start = torch.randint(0, max_start + 1, (1,)).item()
            else:
                start = max_start // 2

            waveform = waveform[:, start:start + self.target_samples]

        elif length < self.target_samples:
            missing = self.target_samples - length
            waveform = F.pad(waveform, (0, missing))

        return waveform

    def __getitem__(self, index):
        row = self.frame.iloc[index]
        path = self.data_root / str(row["file_path"])

        waveform = load_mono_resampled(
            path,
            target_sample_rate=self.sample_rate,
        )

        waveform = self._fit_length(waveform)
        log_mel = self.mel_extractor(waveform)

        if self.mel_mean is not None and self.mel_std is not None:
            mean = self.mel_mean.view(1, -1, 1)
            std = self.mel_std.view(1, -1, 1)
            log_mel = (log_mel - mean) / std

        if self.training:
            log_mel = self.frequency_mask(log_mel)
            log_mel = self.time_mask(log_mel)

        label = self.label_to_idx[str(row["label"])]
        return log_mel, label
~~~

Nếu dùng random crop, cần bảo đảm nhãn clip-level còn đúng với crop. Ví dụ code giả định dữ liệu được gán nhãn sao cho crop train vẫn đại diện event; nếu không, tắt random crop hoặc thiết kế multiple-crop/weak-label approach.

### 8.1. Tạo label mapping

~~~python
train_manifest = manifest[manifest["split"] == "train"].copy()
validation_manifest = manifest[manifest["split"] == "validation"].copy()
test_manifest = manifest[manifest["split"] == "test"].copy()

class_names = sorted(train_manifest["label"].unique().tolist())
label_to_idx = {
    name: index
    for index, name in enumerate(class_names)
}

for split_name, frame in [
    ("validation", validation_manifest),
    ("test", test_manifest),
]:
    unknown = set(frame["label"]) - set(label_to_idx)
    if unknown:
        raise ValueError(
            f"{split_name} có nhãn không xuất hiện trong train: {unknown}"
        )
~~~

Lưu class_names hoặc label_to_idx cùng checkpoint. Không tạo label mapping độc lập cho từng split vì index của class có thể khác nhau.

### 8.2. Ước lượng mel statistics trước augmentation

Tạo một training dataset không augmentation, không normalization để tính mean/std:

~~~python
from torch.utils.data import DataLoader


stats_dataset = AudioEventDataset(
    train_manifest,
    data_root="data/raw",
    label_to_idx=label_to_idx,
    training=False,
    random_crop=False,
)

stats_loader = DataLoader(
    stats_dataset,
    batch_size=32,
    shuffle=False,
    num_workers=4,
)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
mel_mean, mel_std = estimate_mel_statistics(stats_loader, device)
~~~

Sau đó tạo train/validation/test datasets với cùng mel_mean và mel_std. Chỉ train dataset bật augmentation. Với validation/test, training=False và random_crop=False.

### 8.3. DataLoader

~~~python
from torch.utils.data import DataLoader


train_dataset = AudioEventDataset(
    train_manifest,
    "data/raw",
    label_to_idx,
    training=True,
    random_crop=False,
    mel_mean=mel_mean,
    mel_std=mel_std,
)

validation_dataset = AudioEventDataset(
    validation_manifest,
    "data/raw",
    label_to_idx,
    training=False,
    mel_mean=mel_mean,
    mel_std=mel_std,
)

test_dataset = AudioEventDataset(
    test_manifest,
    "data/raw",
    label_to_idx,
    training=False,
    mel_mean=mel_mean,
    mel_std=mel_std,
)

train_loader = DataLoader(
    train_dataset,
    batch_size=32,
    shuffle=True,
    num_workers=4,
    pin_memory=torch.cuda.is_available(),
)

validation_loader = DataLoader(
    validation_dataset,
    batch_size=32,
    shuffle=False,
    num_workers=4,
    pin_memory=torch.cuda.is_available(),
)

test_loader = DataLoader(
    test_dataset,
    batch_size=32,
    shuffle=False,
    num_workers=4,
    pin_memory=torch.cuda.is_available(),
)
~~~

Batch size, workers và pin memory cần điều chỉnh theo CPU, GPU và kích thước spectrogram. Nếu môi trường Windows hoặc notebook gặp vấn đề multiprocessing, thử num_workers=0 để debug trước.

Khi chạy thành file Python trên Windows với num_workers lớn hơn 0, đặt phần khởi tạo dataset, DataLoader và training dưới điều kiện `if __name__ == "__main__":` để tránh worker khởi tạo lại toàn bộ chương trình. Trong notebook có thể bắt đầu bằng num_workers=0.

## 9. Xây dựng CNN classifier

### 9.1. Input shape

Một log-mel spectrogram có shape [1, n_mels, frames]. Sau batching, CNN nhận:

\[
[B,1,M,T].
\]

M là số mel bins, T là số frames. CNN dùng convolution 2D để học pattern đồng thời trên trục tần số và thời gian.

### 9.2. Kiến trúc baseline

~~~python
import torch
import torch.nn as nn


class ConvBlock(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()

        self.block = nn.Sequential(
            nn.Conv2d(
                in_channels,
                out_channels,
                kernel_size=3,
                padding=1,
                bias=False,
            ),
            nn.BatchNorm2d(out_channels),
            nn.GELU(),
            nn.MaxPool2d(kernel_size=2),
        )

    def forward(self, x):
        return self.block(x)


class AudioEventCNN(nn.Module):
    def __init__(self, num_classes, dropout=0.3):
        super().__init__()

        self.features = nn.Sequential(
            ConvBlock(1, 32),
            ConvBlock(32, 64),
            ConvBlock(64, 128),
        )

        self.pool = nn.AdaptiveAvgPool2d((1, 1))

        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(128, num_classes),
        )

    def forward(self, x):
        x = self.features(x)
        x = self.pool(x)
        logits = self.classifier(x)
        return logits
~~~

Adaptive average pooling giúp model nhận spectrogram có số frames khác nhau trong một số cấu hình, nhưng dataset baseline vẫn dùng clip duration cố định để batching và so sánh nhất quán.

### 9.3. Kiểm tra shape trước khi train

~~~python
model = AudioEventCNN(num_classes=len(class_names)).to(device)

example_spectrograms, example_labels = next(iter(train_loader))
example_spectrograms = example_spectrograms.to(device)

with torch.inference_mode():
    example_logits = model(example_spectrograms)

assert example_logits.shape == (
    example_spectrograms.shape[0],
    len(class_names),
)
assert torch.isfinite(example_logits).all()
~~~

Kiểm tra output có shape [batch, num_classes], không chứa NaN/Inf và label indices nằm trong [0, num_classes-1].

## 10. Huấn luyện và xử lý class imbalance

### 10.1. Cross Entropy

Với single-label classification:

\[
\mathcal{L}=
-\frac{1}{B}\sum_{i=1}^{B}
\log\frac{\exp(z_{i,y_i})}{\sum_{c=1}^{C}\exp(z_{i,c})}.
\]

Nếu class imbalance lớn, có thể dùng class weights tính từ training labels. Không tính weights từ validation/test.

### 10.2. Class weights

~~~python
import numpy as np
import torch
import torch.nn as nn


train_targets = np.array([
    label_to_idx[label]
    for label in train_manifest["label"]
])

class_counts = np.bincount(
    train_targets,
    minlength=len(class_names),
)

if np.any(class_counts == 0):
    raise ValueError("Có class không có sample trong training set")

class_weights = len(train_targets) / (
    len(class_names) * class_counts
)

criterion = nn.CrossEntropyLoss(
    weight=torch.tensor(
        class_weights,
        dtype=torch.float32,
        device=device,
    )
)
~~~

Class weights có thể giúp model chú ý class hiếm, nhưng không bảo đảm precision/recall tốt hơn cho mọi lớp. Có thể so sánh với unweighted loss hoặc sampler bằng ablation. Không dùng class weighting và oversampling mạnh đồng thời mà không đánh giá tác động tổng hợp.

### 10.3. Training epoch

~~~python
import torch


def train_one_epoch(model, loader, optimizer, criterion, device):
    model.train()
    total_loss = 0.0
    total_samples = 0

    for spectrograms, labels in loader:
        spectrograms = spectrograms.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)

        logits = model(spectrograms)
        loss = criterion(logits, labels)

        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            model.parameters(),
            max_norm=5.0,
        )
        optimizer.step()

        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size
        total_samples += batch_size

    if total_samples == 0:
        raise ValueError("Training loader rỗng")

    return total_loss / total_samples
~~~

### 10.4. Validation

~~~python
import torch
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)


@torch.inference_mode()
def evaluate_classifier(model, loader, device, num_classes):
    model.eval()

    all_targets = []
    all_predictions = []
    total_loss = 0.0
    total_samples = 0
    criterion = torch.nn.CrossEntropyLoss()

    for spectrograms, labels in loader:
        spectrograms = spectrograms.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)

        logits = model(spectrograms)
        loss = criterion(logits, labels)

        predictions = logits.argmax(dim=1)
        batch_size = labels.size(0)

        total_loss += loss.item() * batch_size
        total_samples += batch_size

        all_targets.extend(labels.cpu().tolist())
        all_predictions.extend(predictions.cpu().tolist())

    if total_samples == 0:
        raise ValueError("Evaluation loader rỗng")

    class_ids = list(range(num_classes))
    precision, recall, f1, support = precision_recall_fscore_support(
        all_targets,
        all_predictions,
        labels=class_ids,
        zero_division=0,
    )

    return {
        "loss": total_loss / total_samples,
        "accuracy": float(accuracy_score(all_targets, all_predictions)),
        "balanced_accuracy": float(
            balanced_accuracy_score(all_targets, all_predictions)
        ),
        "macro_f1": float(
            f1_score(
                all_targets,
                all_predictions,
                labels=class_ids,
                average="macro",
                zero_division=0,
            )
        ),
        "precision_per_class": precision.tolist(),
        "recall_per_class": recall.tolist(),
        "f1_per_class": f1.tolist(),
        "support_per_class": support.tolist(),
        "confusion_matrix": confusion_matrix(
            all_targets,
            all_predictions,
            labels=class_ids,
        ).tolist(),
        "sample_count": total_samples,
    }
~~~

Hàm evaluation trên dùng Cross Entropy không class weights để loss phản ánh trung bình mẫu theo cách thông thường. Nếu muốn theo dõi weighted validation loss, báo nó như metric phụ và vẫn giữ primary metric nhất quán.

### 10.5. Early stopping và lưu checkpoint tốt nhất

Chọn trước tiêu chí checkpoint, ví dụ validation macro-F1. Đoạn dưới lưu model tốt nhất theo metric này:

~~~python
import torch


def fit_model(
    model,
    train_loader,
    validation_loader,
    optimizer,
    criterion,
    device,
    num_classes,
    epochs,
    checkpoint_path,
    patience=8,
    artifact_metadata=None,
):
    best_score = float("-inf")
    best_epoch = 0
    epochs_without_improvement = 0

    for epoch in range(1, epochs + 1):
        train_loss = train_one_epoch(
            model,
            train_loader,
            optimizer,
            criterion,
            device,
        )

        validation = evaluate_classifier(
            model,
            validation_loader,
            device,
            num_classes,
        )

        score = validation["macro_f1"]
        print(
            f"epoch={epoch} "
            f"train_loss={train_loss:.4f} "
            f"val_macro_f1={score:.4f}"
        )

        if score > best_score:
            best_score = score
            best_epoch = epoch
            epochs_without_improvement = 0

            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "best_epoch": best_epoch,
                    "best_validation_macro_f1": best_score,
                    "num_classes": num_classes,
                    "metadata": artifact_metadata or {},
                },
                checkpoint_path,
            )
        else:
            epochs_without_improvement += 1

        if epochs_without_improvement >= patience:
            break

    return {
        "best_epoch": best_epoch,
        "best_validation_macro_f1": best_score,
    }
~~~

Trong checkpoint thực tế cần lưu thêm class_names, label mapping, sample rate, clip duration, log-mel parameters, mel mean/std, model config, dataset/split version và code version. Các giá trị này bảo đảm inference sử dụng đúng preprocessing và class order.

Ví dụ tạo metadata và chạy quy trình train/test sau khi đã tạo các DataLoader:

~~~python
import torch


artifact_metadata = {
    "class_names": class_names,
    "label_to_idx": label_to_idx,
    "sample_rate": 16000,
    "clip_seconds": 5.0,
    "log_mel": {
        "n_fft": 1024,
        "win_length": 1024,
        "hop_length": 256,
        "n_mels": 64,
        "f_min": 50.0,
        "f_max": 7600.0,
        "power": 2.0,
        "center": False,
        "top_db": 80.0,
    },
    "mel_mean": mel_mean.tolist(),
    "mel_std": mel_std.tolist(),
    "model_name": "AudioEventCNN",
    "model_config": {"dropout": 0.3},
    "dataset_version": "record-in-your-project",
    "split_version": "group-split-seed-42",
}

model = AudioEventCNN(num_classes=len(class_names)).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

fit_result = fit_model(
    model=model,
    train_loader=train_loader,
    validation_loader=validation_loader,
    optimizer=optimizer,
    criterion=criterion,
    device=device,
    num_classes=len(class_names),
    epochs=50,
    checkpoint_path="checkpoints/audio_event_cnn.pt",
    patience=8,
    artifact_metadata=artifact_metadata,
)

# Test chỉ chạy sau khi đã khóa cấu hình và chọn best checkpoint.
checkpoint = torch.load(
    "checkpoints/audio_event_cnn.pt",
    map_location=device,
)
model.load_state_dict(checkpoint["model_state_dict"])
test_metrics = evaluate_classifier(
    model,
    test_loader,
    device,
    num_classes=len(class_names),
)
print(test_metrics)
~~~

Các giá trị version trong metadata là chỗ điền thông tin thực tế của dự án, không phải version mặc định. Bảo đảm thư mục checkpoint đã tồn tại trước khi gọi torch.save.

### 10.6. Optimizer và reproducibility

Một baseline thường dùng AdamW:

~~~python
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)
~~~

Ghi lại random seed, Python/PyTorch/Torchaudio versions, CUDA/driver, batch size, optimizer steps và cấu hình augmentation. Chạy nhiều seeds nếu cần kết luận so sánh ổn định. Có thể bật deterministic algorithms để tăng khả năng tái lập, nhưng một số operator có thể chậm hoặc không hỗ trợ deterministic mode.

## 11. Đánh giá mô hình

### 11.1. Accuracy không đủ khi class imbalance

Nếu một class chiếm phần lớn dữ liệu, model luôn dự đoán class đó có thể đạt accuracy cao nhưng bỏ sót sự kiện hiếm.

Nên báo:
- Accuracy.
- Balanced accuracy.
- Macro-F1.
- Precision/recall/F1 theo class.
- Confusion matrix.
- Support của từng class.

Macro-F1 cho mỗi class trọng số như nhau; weighted-F1 trọng số theo support. Chọn metric chính theo chi phí lỗi của ứng dụng.

### 11.2. Confusion matrix

Confusion matrix giúp xác định các cặp âm thanh dễ nhầm:
- Rain và running water.
- Engine và air conditioner.
- Dog bark và other animal sounds.
- Footsteps và knocking.

Đây chỉ là ví dụ minh họa; nhầm lẫn thực tế phải được xác định từ dữ liệu. Xem cả số lượng tuyệt đối và ma trận chuẩn hóa theo true class.

### 11.3. Top-k và confidence

Với một số ứng dụng, top-3 predictions hữu ích cho human review. Tuy nhiên, top-k accuracy không thay thế top-1 metric nếu hệ thống chỉ tự động chọn một lớp.

Softmax score không tự động là xác suất đúng đã calibration. Nếu dùng confidence threshold để tự động chấp nhận hoặc chuyển human review, cần đánh giá calibration và chọn threshold trên validation.

### 11.4. Phân tích theo điều kiện thu âm

Đánh giá riêng theo:
- Recording device/microphone.
- Indoor/outdoor.
- Distance to source.
- Background noise.
- Sample rate gốc.
- Clip duration.
- Số channel.
- Source/session/site.

Một model có thể đạt macro-F1 tốt nhưng thất bại trên một microphone hoặc địa điểm mới. Slice phải có đủ mẫu và được định nghĩa trước hoặc ghi rõ là exploratory.

### 11.5. Kiểm tra robustness

Thử các perturbations có kiểm soát:
- Thêm noise ở các SNR hợp lý.
- Thay gain.
- Resample từ sample rates khác.
- Crop hoặc pad theo điều kiện thực tế.
- Thay background acoustics.
- Thử clip dài/ngắn.

Không dùng perturbation làm thay đổi bản chất label rồi vẫn coi nhãn gốc là ground truth. Ghi rõ mức perturbation và đánh giá degradation so với clean input.

### 11.6. Test set chỉ đánh giá cuối

Sau khi chọn architecture, mel parameters, augmentation, class weights và checkpoint theo validation, chạy test một lần theo protocol đã khóa. Nếu xem test rồi điều chỉnh cấu hình, cần coi lần test đó là exploratory và dùng một test period/dataset độc lập để xác nhận.

## 12. Inference và triển khai

### 12.1. Giữ preprocessing parity

Inference phải dùng cùng:
- Sample rate và resampling method.
- Channel policy.
- Clip duration/cropping.
- STFT/mel parameters.
- dB conversion.
- Mel mean/std.
- Class mapping.

Khác biệt preprocessing giữa training và serving có thể làm chất lượng giảm mạnh dù checkpoint không đổi.

### 12.2. Hàm dự đoán top-k

Ví dụ dưới đây giả định log_mel đã qua đúng preprocessing và normalization như lúc train:

~~~python
import torch
import torch.nn.functional as F


@torch.inference_mode()
def predict_log_mel(
    model,
    log_mel,
    class_names,
    device,
    top_k=3,
):
    model.eval()

    if log_mel.ndim == 3:
        log_mel = log_mel.unsqueeze(0)

    if log_mel.ndim != 4:
        raise ValueError(
            "log_mel phải có shape [B, 1, mel_bins, frames]"
        )

    logits = model(log_mel.to(device))
    probabilities = F.softmax(logits, dim=1)

    k = min(top_k, len(class_names))
    scores, indices = probabilities.topk(k, dim=1)

    results = []
    for row_scores, row_indices in zip(scores, indices):
        results.append([
            {
                "label": class_names[index.item()],
                "score": float(score.item()),
            }
            for score, index in zip(row_scores, row_indices)
        ])

    return results
~~~

Đầu ra là score do softmax tạo ra, chưa chắc đã calibration. Nếu hệ thống có threshold, hiệu chỉnh trên validation set và ghi rõ policy version.

### 12.3. Pipeline inference từ file audio

Hàm sau tái sử dụng chính sách channel, resampling, clip length, log-mel extractor và train-only normalization đã lưu. Nó dùng center crop cho clip dài, giống validation/test trong ví dụ.

~~~python
import torch
import torch.nn.functional as F


def preprocess_audio_file(
    path,
    sample_rate,
    clip_seconds,
    mel_extractor,
    mel_mean,
    mel_std,
):
    waveform = load_mono_resampled(
        path,
        target_sample_rate=sample_rate,
    )

    target_samples = int(sample_rate * clip_seconds)
    length = waveform.shape[-1]

    if length > target_samples:
        start = (length - target_samples) // 2
        waveform = waveform[:, start:start + target_samples]
    elif length < target_samples:
        waveform = F.pad(waveform, (0, target_samples - length))

    log_mel = mel_extractor(waveform)
    log_mel = (
        log_mel - mel_mean.view(1, -1, 1)
    ) / mel_std.view(1, -1, 1)

    return log_mel


@torch.inference_mode()
def predict_audio_file(
    path,
    model,
    class_names,
    device,
    mel_extractor,
    mel_mean,
    mel_std,
    sample_rate=16000,
    clip_seconds=5.0,
):
    log_mel = preprocess_audio_file(
        path=path,
        sample_rate=sample_rate,
        clip_seconds=clip_seconds,
        mel_extractor=mel_extractor,
        mel_mean=mel_mean,
        mel_std=mel_std,
    )

    return predict_log_mel(
        model=model,
        log_mel=log_mel,
        class_names=class_names,
        device=device,
        top_k=3,
    )
~~~

Có thể khôi phục model và preprocessing từ checkpoint:

~~~python
checkpoint = torch.load(
    "checkpoints/audio_event_cnn.pt",
    map_location=device,
)
metadata = checkpoint["metadata"]

class_names = metadata["class_names"]
mel_mean = torch.tensor(metadata["mel_mean"], dtype=torch.float32)
mel_std = torch.tensor(metadata["mel_std"], dtype=torch.float32)

model = AudioEventCNN(
    num_classes=len(class_names),
    **metadata["model_config"],
).to(device)
model.load_state_dict(checkpoint["model_state_dict"])

mel_extractor = LogMelExtractor(
    sample_rate=metadata["sample_rate"],
    **metadata["log_mel"],
)

prediction = predict_audio_file(
    path="data/raw/example.wav",
    model=model,
    class_names=class_names,
    device=device,
    mel_extractor=mel_extractor,
    mel_mean=mel_mean,
    mel_std=mel_std,
    sample_rate=metadata["sample_rate"],
    clip_seconds=metadata["clip_seconds"],
)
print(prediction)
~~~

Trong ứng dụng thực tế, tạo LogMelExtractor từ đúng metadata checkpoint thay vì lặp lại các default trong ví dụ. Nếu file dài chứa event không nằm ở center crop, dùng sliding-window inference và aggregate scores theo mục tiêu.

### 12.4. Sliding-window inference

Với recording dài, có thể chia thành window dài \(T_w\) và hop \(T_h\). Ví dụ window 5 giây, hop 1 giây tạo các dự đoán chồng lấp.

Có thể aggregate:
- Mean probabilities trên các windows.
- Max score cho từng event.
- Median hoặc smoothing theo thời gian.
- Hysteresis threshold để giảm bật/tắt liên tục.

Cách aggregate phụ thuộc yêu cầu: clip-level presence, event frequency hay timestamp localization. Nếu cần thời gian sự kiện, đánh giá với event annotations và tolerance window.

### 12.5. Theo dõi vận hành

Khi deploy, theo dõi:
- Audio decode failure.
- Sample rate/channel mismatch.
- Clip duration và silence ratio.
- Inference latency và throughput.
- Prediction class distribution.
- Confidence/entropy distribution.
- Tỷ lệ output bị reject/abstain.
- Model version và preprocessing version.
- Delayed labels/human corrections nếu có.

Prediction distribution drift không tự chứng minh accuracy giảm; cần nhãn hoặc review để xác nhận task performance.

## 13. Quy trình thực hiện dự án

### Giai đoạn 1 — Khảo sát và chuẩn bị dữ liệu

1. Chọn dataset và xác minh license.
2. Xác định class taxonomy và single-label/multi-label.
3. Tạo manifest.
4. Xác định group_id.
5. Kiểm tra file decode, duration, sample rate và class counts.
6. Tạo split theo group hoặc giữ official split.
7. Kiểm tra group disjointness và class coverage.

**Đầu ra:** manifest versioned và báo cáo data audit.

### Giai đoạn 2 — Xây dựng feature pipeline

1. Load waveform.
2. Chuyển channel theo policy.
3. Resample về target rate.
4. Pad/crop theo clip duration.
5. Tính power mel spectrogram.
6. Chuyển sang dB.
7. Fit mel mean/std chỉ trên train.
8. Xác minh output shape và finite values.
9. Nghe một số clip và xem spectrogram theo class.

**Đầu ra:** preprocessing config và log-mel examples.

### Giai đoạn 3 — Huấn luyện baseline

1. Tạo CNN baseline.
2. Kiểm tra output shape.
3. Train bằng Cross Entropy.
4. Thử class weights nếu imbalance.
5. Theo dõi train/validation loss và macro-F1.
6. Early stopping theo validation.
7. Lưu best checkpoint và preprocessing metadata.

**Đầu ra:** checkpoint, config và training log.

### Giai đoạn 4 — Đánh giá và phân tích lỗi

1. Load best checkpoint.
2. Chạy validation và test theo protocol.
3. Báo accuracy, balanced accuracy, macro-F1.
4. Xem per-class precision/recall và confusion matrix.
5. Phân tích slice theo device/source/noise.
6. Kiểm tra robustness và calibration nếu cần.
7. Ghi hạn chế và các lỗi còn lại.

**Đầu ra:** metrics report và error analysis.

### Giai đoạn 5 — Inference và bàn giao

1. Đóng gói model, label map và preprocessing config.
2. Kiểm tra một clip qua pipeline inference.
3. So sánh output offline với output serving.
4. Đo latency/throughput trên hardware mục tiêu.
5. Viết hướng dẫn input/output và model limitations.
6. Ghi model/data/code version.

**Đầu ra:** inference artifact và tài liệu sử dụng.

## 14. Cấu hình thực nghiệm và ablation

Không cần thay đổi nhiều thành phần ngay từ đầu. Bắt đầu với một baseline ổn định, sau đó thay một yếu tố hoặc dùng factorial design nếu nghi có interaction.

| Thí nghiệm | Thay đổi | Câu hỏi |
|---|---|---|
| E0 | Log-mel + CNN baseline | Có học được tín hiệu cơ bản không? |
| E1 | n_mels thấp/cao | Độ phân giải mel ảnh hưởng ra sao? |
| E2 | Clip duration ngắn/dài | Event context cần bao lâu? |
| E3 | SpecAugment off/on | Augmentation có giúp generalization? |
| E4 | Class weights off/on | Class hiếm có được cải thiện không? |
| E5 | CNN channels/depth | Capacity có đang quá nhỏ/lớn? |
| E6 | Sample rate khác | Dải tần cao có mang thông tin hữu ích? |

Giữ split, seed protocol, tuning budget và metric chính cố định. Không chọn cấu hình dựa trên test score.

### 14.1. Bảng kết quả cần điền

Không có kết quả benchmark nào được giả định trong bài học này. Hãy điền số liệu sau khi chạy trên dataset và phần cứng cụ thể.

| Run | Sample rate | Clip length | Mel bins | Augmentation | Macro-F1 | Balanced accuracy |
|---|---:|---:|---:|---|---:|---:|
| E0 | — | — | — | Off | — | — |
| E1 | — | — | — | Off | — | — |
| E2 | — | — | — | Off | — | — |
| E3 | — | — | — | On | — | — |
| E4 | — | — | — | On/Off | — | — |

Báo thêm:
- Per-class precision/recall/F1.
- Confusion matrix.
- Number of train/validation/test clips và groups.
- Mean/std qua seeds nếu có.
- Best epoch và early stopping.
- Parameter count.
- Inference p50/p95 latency.
- Peak memory.
- Hardware và library versions.

## 15. Lỗi thường gặp và cách khắc phục

**Chỉ đổi metadata sample rate.** Waveform vẫn giữ sample rate cũ nên tần số bị diễn giải sai. Dùng resampling thực sự.

**Chia ngẫu nhiên các clip cùng recording.** Model có thể học noise/background đặc trưng của recording. Split theo recording/session/source group.

**Fit mel normalization trên toàn bộ dữ liệu.** Test distribution rò vào preprocessing. Chỉ fit statistics trên train.

**Dùng random crop làm mất event.** Crop không còn chứa sự kiện nhưng vẫn giữ nhãn. Tắt random crop, dùng multiple crops hoặc thiết kế weakly supervised.

**Chọn f_max vượt Nyquist.** Mel filterbank yêu cầu miền tần hợp lệ. Kiểm tra f_max < sample_rate/2.

**Dùng quá nhiều mel bins hoặc FFT size không phù hợp.** Feature có thể tăng chi phí hoặc làm mờ event. Thử ablation theo temporal/frequency resolution.

**Augmentation quá mạnh.** Model học từ sample bị biến đổi không còn cùng nhãn. Nghe/xem các ví dụ augmented và kiểm tra label preservation.

**Chỉ báo accuracy.** Class phổ biến chi phối kết quả. Báo macro-F1, balanced accuracy và per-class metrics.

**Dùng softmax cho multi-label.** Softmax buộc các lớp cạnh tranh tổng bằng 1. Multi-label dùng sigmoid và BCEWithLogitsLoss.

**Đánh giá test lặp đi lặp lại.** Test bị dùng như validation. Khóa cấu hình và giữ test cho đánh giá cuối.

**Inference preprocessing khác training.** Log-mel distribution lệch. Dùng chung code/config và test parity bằng cùng một waveform.

**Coi clip classification là event localization.** Nhãn clip không cho biết thời gian bắt đầu/kết thúc. Cần sliding-window hoặc model temporal localization với timestamp labels.

## 16. Bài tập thực hành

### Bài 1. Thiết kế manifest và split

Một bộ dữ liệu có 12.000 clips thuộc 8 lớp. Mỗi clip được cắt từ một trong 300 recording; mỗi recording có thể tạo ra nhiều clip.

1. Manifest tối thiểu cần những trường nào?
2. Vì sao group_id nên là recording ID?
3. Hãy đề xuất cách chia train/validation/test không để recording xuất hiện ở nhiều split.
4. Nếu một class chỉ xuất hiện trong 2 recordings, cần lưu ý gì khi stratified group split?

### Bài 2. Chọn log-mel parameters

Một task nhận diện tiếng còi và tiếng va chạm ngắn. Dataset được resample về 16 kHz.

1. Nyquist frequency là bao nhiêu?
2. Vì sao f_max phải thấp hơn Nyquist?
3. Nếu tăng hop_length, số frames thay đổi thế nào?
4. Với event rất ngắn, cần cân nhắc điều gì khi chọn win_length và hop_length?

### Bài 3. Xử lý clip dài và ngắn

Một clip ngắn hơn 5 giây và một clip dài hơn 20 giây.

1. Nêu cách pad clip ngắn.
2. So sánh center crop và random crop cho clip dài.
3. Vì sao random crop có thể tạo label noise?
4. Nêu một cách aggregate nhiều window prediction.

### Bài 4. Class imbalance

Training set có phân phối class rất lệch; macro-F1 thấp dù accuracy tương đối cao.

1. Vì sao hai metric khác nhau?
2. Nêu cách tính class weights từ train labels.
3. So sánh class weighting và weighted sampler.
4. Vì sao không nên chọn class weights từ test performance?

### Bài 5. Phân tích confusion matrix

Model thường nhầm hai lớp âm thanh có phổ tần tương tự nhau.

1. Cần kiểm tra thêm những điều kiện recording nào?
2. Đề xuất một augmentation có thể hữu ích và một augmentation có thể gây hại.
3. Thiết kế một ablation để xác định nguyên nhân nhầm lẫn.

### Bài 6. Từ clip classification sang event detection

Một recording dài 60 giây có thể chứa nhiều sự kiện ở những thời điểm khác nhau.

1. Vì sao một prediction cho toàn recording không đủ?
2. Thiết kế sliding-window inference.
3. Cần những annotation nào để đánh giá temporal localization?
4. Phân biệt clip-level F1 và event-based F1.

### Gợi ý tự đối chiếu

**Bài 1.**

Manifest nên có file path, label, group ID, duration, sample rate và split. Các clips cùng recording có chung acoustic background nên cần ở cùng split. Có thể dùng official group split hoặc StratifiedGroupKFold rồi xác minh disjointness. Với class chỉ có hai groups, test/validation coverage sẽ khó bảo đảm; cần thêm dữ liệu hoặc ghi rõ giới hạn, không chia clip của cùng recording sang split khác.

**Bài 2.**

Nyquist là 8 kHz. f_max phải nhỏ hơn Nyquist để filterbank không yêu cầu tần số ngoài miền biểu diễn. Tăng hop length làm số frames giảm và temporal resolution thấp hơn. Với event ngắn, cần hop đủ nhỏ và window không quá dài để không làm nhòe thời điểm; đánh giá bằng spectrogram và ablation.

**Bài 3.**

Pad zero đến đủ số samples. Center crop ổn định nhưng có thể bỏ event ở đầu/cuối; random crop tăng diversity nhưng có thể cắt mất event trong clip-level labeling. Có thể chạy nhiều windows rồi lấy mean/max probability hoặc temporal smoothing theo yêu cầu.

**Bài 4.**

Accuracy bị class phổ biến chi phối, macro-F1 cho mỗi lớp trọng số ngang nhau. Class weight có thể tính tỷ lệ nghịch với số mẫu train. Weighted sampler thay đổi tần suất sample được lấy; class weighting thay đổi đóng góp loss. Chỉ dùng training labels để tránh leakage và không tối ưu trực tiếp theo test.

**Bài 5.**

Kiểm tra microphone, khoảng cách, background noise, source/session và label consistency. Noise nhẹ có thể giúp robustness; pitch/time stretch mạnh có thể thay đổi cue của class. Có thể so sánh mel bins/window sizes hoặc augmentation off/on trên cùng split và seeds, sau đó phân tích riêng hai class bị nhầm.

**Bài 6.**

Một vector dự đoán toàn recording không chỉ ra thời điểm sự kiện. Chia thành window có overlap, tính score từng window, aggregate và làm mượt theo thời gian. Cần ground-truth onset/offset hoặc frame/window labels. Clip-level F1 đánh giá nhãn toàn clip; event-based F1 cần ghép event predictions với annotated intervals theo overlap/tolerance.

## 17. Checklist hoàn thành dự án

- **Data provenance:** nguồn dữ liệu, license, label definitions và phiên bản.
- **Manifest:** file path, label, group ID, duration, sample rate và split.
- **Leakage:** recording/session/source groups disjoint giữa train, validation và test.
- **Data audit:** file hỏng, silence, duplicates, class counts và duration.
- **Waveform:** channel policy, sample rate, resampling và clip length.
- **Log-mel:** n_fft, win_length, hop_length, n_mels, f_min, f_max, power và dB range.
- **Normalization:** mean/std fit trên training data.
- **Augmentation:** chỉ bật ở train và giữ nhãn hợp lệ.
- **Model:** CNN input/output shapes và class mapping đúng.
- **Training:** loss, optimizer, class imbalance strategy, seeds và early stopping.
- **Evaluation:** macro-F1, balanced accuracy, per-class metrics và confusion matrix.
- **Robustness:** đánh giá theo noise, device, source và clip duration.
- **Checkpoint:** model weights, labels, preprocessing config, normalization stats và versions.
- **Inference:** cùng preprocessing với training; kiểm tra waveform parity.
- **Deployment:** latency, throughput, memory và monitoring.
- **Reporting:** lưu split, config, logs, kết quả thực đo và giới hạn.

**Ghi nhớ:** Pipeline phân loại sự kiện âm thanh phải giữ đúng mối liên hệ giữa waveform, log-mel spectrogram, nhãn và split. Chia dữ liệu theo recording/source để tránh leakage; resample waveform thực sự; fit normalization chỉ trên train; chỉ augmentation train khi nhãn vẫn hợp lệ. CNN nhận log-mel tensor và trả logits, còn macro-F1, balanced accuracy, per-class metrics và confusion matrix giúp đánh giá dữ liệu lệch lớp. Lưu preprocessing cùng checkpoint để inference tái lập được. Clip classification không tự cung cấp event timestamps; nếu cần localization, phải bổ sung sliding windows hoặc mô hình phát hiện thời gian và annotation tương ứng.

