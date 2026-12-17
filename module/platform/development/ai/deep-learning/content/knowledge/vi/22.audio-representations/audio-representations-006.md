# Augmentation bằng nhiễu, time shift, thay đổi tốc độ và SpecAugment

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao augmentation giúp mô hình âm thanh tổng quát hóa tốt hơn trước nhiễu, khác biệt người nói, tốc độ nói và điều kiện thu.
2. Phân biệt augmentation trên waveform với augmentation trên spectrogram hoặc log-Mel features.
3. Trộn nhiễu theo SNR mục tiêu và tính hệ số scale để kiểm soát mức nhiễu.
4. Thực hiện time shift mà không tạo hiện tượng cuộn tín hiệu từ cuối về đầu.
5. Phân biệt speed perturbation làm thay đổi pitch với time stretching giữ pitch.
6. Mô tả và triển khai frequency masking, time masking của SpecAugment.
7. Xây dựng pipeline augmentation có kiểm soát, giữ đúng nhãn và tránh rò rỉ dữ liệu.
8. Đánh giá hiệu quả augmentation trên dữ liệu sạch và dữ liệu nhiễu bằng metric phù hợp.

Bài thuộc chương **Biểu diễn âm thanh** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Với âm thanh, cùng một nội dung có thể được thu ở nhiều micro, khoảng cách, phòng, mức âm lượng và tốc độ khác nhau. Augmentation tạo ra các biến thể hợp lý từ dữ liệu train để mô hình học những đặc trưng bền vững hơn.

> **Ý chính:** Nhiễu, time shift và speed perturbation thường biến đổi waveform trước khi trích xuất đặc trưng. SpecAugment che một số dải tần hoặc khoảng thời gian trên spectrogram/log-Mel features. Mỗi phép biến đổi phải phù hợp với nhãn và tác vụ; augmentation quá mạnh có thể xóa mất thông tin cần nhận dạng.

## 1. Vì sao cần augmentation cho âm thanh?

Một mô hình âm thanh có thể học quá sát điều kiện thu của tập train. Khi triển khai, tín hiệu có thể khác vì:

- Microphone, codec, sample rate hoặc thiết bị thu khác nhau.
- Tiếng quạt, xe cộ, người nói khác hoặc nhạc nền.
- Người nói ở xa/gần micro hoặc thay đổi âm lượng.
- Tốc độ nói, nhịp điệu và khoảng lặng khác nhau.
- Phòng có phản xạ âm hoặc tín hiệu bị cắt/đệm.

Augmentation tạo thêm biến thể từ cùng một bản ghi, giúp mô hình không phụ thuộc quá mức vào một điều kiện cụ thể.

### 1.1. Augmentation không tạo thêm nội dung ngữ nghĩa

Một phép biến đổi hợp lệ thường giữ nguyên nhãn của mẫu. Ví dụ, trộn một lượng nhiễu nền vừa phải vào câu nói vẫn có thể giữ nguyên transcript. Nhưng nếu nhiễu quá lớn khiến lời nói không nghe được, nhãn transcript không còn phản ánh tín hiệu đầu vào một cách đáng tin cậy.

Vì vậy, cần xác định:

- Tác vụ là nhận dạng tiếng nói (ASR), phân loại âm thanh, phát hiện sự kiện hay định vị sự kiện theo thời gian.
- Phép biến đổi nào được xem là label-preserving.
- Mức biến đổi tối đa mà mô hình vẫn có thể học đúng nhãn.

### 1.2. Hai vị trí áp dụng augmentation

| Vị trí | Dữ liệu được biến đổi | Ví dụ |
|---|---|---|
| Waveform-level | Mẫu tín hiệu theo thời gian | Additive noise, time shift, speed perturbation, gain |
| Feature-level | Spectrogram, log-Mel hoặc feature tensor | Frequency masking, time masking, time warping |

Waveform augmentation thay đổi tín hiệu trước hoặc trong bước trích xuất feature. SpecAugment thay đổi biểu diễn thời gian–tần số sau khi đã tính spectrogram/log-Mel.

## 2. Chuẩn hóa waveform trước augmentation

Waveform số thường được biểu diễn bởi:

\[
x[n],\quad n=0,1,\ldots,N-1,
\]

trong đó \(N\) là số mẫu và sample rate \(f_s\) có đơn vị samples/second.

Thời lượng tín hiệu:

\[
\boxed{T=\frac{N}{f_s}.}
\]

Ví dụ, tín hiệu có 48.000 samples ở 16.000 Hz có thời lượng:

\[
T=\frac{48.000}{16.000}=3\text{ giây}.
\]

Trước khi augment, nên kiểm tra:

- Sample rate và số kênh.
- Kiểu dữ liệu float/integer và quy ước biên độ.
- Tín hiệu có NaN/Inf hoặc clipping hay không.
- Độ dài, vùng im lặng đầu/cuối và mức DC offset.
- Noise source có cùng sample rate và số kênh hay chưa.

Nhiều pipeline chuyển waveform PCM sang float, thường chuẩn hóa gần khoảng \([-1,1]\). Không được giả định mọi file đều có cùng sample rate hoặc mức biên độ.

### 2.1. Mono và stereo

Nếu tác vụ không cần thông tin không gian, có thể chuyển stereo thành mono bằng trung bình các kênh:

\[
x_{\mathrm{mono}}[n]=\frac{1}{C}\sum_{c=1}^{C}x_c[n].
\]

Nhưng phép gộp này có thể làm mất thông tin định hướng hoặc triệt tiêu thành phần khi hai kênh lệch pha. Với tác vụ định vị nguồn âm, spatial audio hoặc binaural, cần giữ cấu trúc kênh.

## 3. Additive noise: trộn nhiễu vào waveform

Cho tín hiệu sạch \(x[n]\) và nhiễu \(v[n]\). Tín hiệu sau augmentation:

\[
\boxed{y[n]=x[n]+\alpha v[n],}
\]

trong đó \(\alpha\) điều khiển biên độ nhiễu.

Nhiễu có thể lấy từ:

- White noise hoặc colored noise tổng hợp.
- Noise recordings thực tế như tiếng quạt, xe, điều hòa.
- Babble noise (nhiều người nói cùng lúc).
- Ambience của môi trường triển khai.

Nhiễu thực tế thường đa dạng hơn Gaussian white noise đơn giản, nhưng phải bảo đảm dữ liệu noise có quyền sử dụng và không làm lộ nội dung ngoài tập train.

## 4. SNR và cách scale nhiễu

Signal-to-Noise Ratio (SNR) đo tỷ lệ công suất tín hiệu với công suất nhiễu:

\[
\boxed{
\mathrm{SNR}_{dB}
=10\log_{10}\left(\frac{P_x}{P_v}\right).
}
\]

Với waveform rời rạc, công suất trung bình có thể ước lượng:

\[
P_x=\frac{1}{N}\sum_{n=0}^{N-1}x[n]^2,
\qquad
P_v=\frac{1}{N}\sum_{n=0}^{N-1}v[n]^2.
\]

Muốn trộn nhiễu đạt SNR mục tiêu \(s\) dB, cần:

\[
\mathrm{SNR}_{dB}
=10\log_{10}\left(
\frac{P_x}{\alpha^2P_v}
\right).
\]

Suy ra:

\[
\boxed{
\alpha=
\sqrt{\frac{P_x}{P_v\,10^{s/10}}}.
}
\]

### 4.1. Ví dụ tính scale

Giả sử công suất tín hiệu \(P_x=0,04\), công suất noise segment \(P_v=0,01\), SNR mục tiêu 10 dB:

\[
\alpha=
\sqrt{\frac{0,04}{0,01\times10}}
=\sqrt{0,4}\approx0,6325.
\]

Nhiễu sau scale có công suất:

\[
\alpha^2P_v=0,4\times0,01=0,004.
\]

Do đó:

\[
10\log_{10}(0,04/0,004)=10\text{ dB}.
\]

SNR cao nghĩa là tín hiệu sạch nổi bật hơn; SNR thấp nghĩa là nhiễu mạnh hơn. Ví dụ, 20 dB thường sạch hơn 5 dB.

### 4.2. Chọn SNR trong huấn luyện

Thay vì luôn dùng một SNR cố định, có thể lấy ngẫu nhiên trong một khoảng phù hợp dữ liệu triển khai. Ví dụ, một thí nghiệm ASR có thể thử các mức 5–20 dB, nhưng đây chỉ là khoảng minh họa; môi trường thực tế có thể cần dải khác.

Nên theo dõi:

- SNR trước/sau augmentation.
- Tỷ lệ mẫu được augment.
- Phân phối noise source.
- Hiệu năng theo từng SNR trên validation/test robustness.

### 4.3. Lưu ý về im lặng và clipping

Nếu \(P_x\) gần 0, SNR tính trên toàn đoạn có thể không phản ánh mức nhiễu so với tiếng nói. Với ASR, có thể tính công suất trên vùng speech-active bằng VAD hoặc dùng segment có tiếng nói. Tránh chia cho công suất noise bằng 0; cần epsilon hoặc bỏ noise segment không hợp lệ.

Sau khi cộng nhiễu, biên độ có thể vượt phạm vi PCM. Clipping bằng cách ép cứng về \([-1,1]\) có thể làm méo tín hiệu và thay đổi SNR thực tế. Nên đo clipping rate; nếu cần lưu PCM, chọn headroom/limiter phù hợp và đo lại SNR sau xử lý.

## 5. Time shift: dịch tín hiệu theo thời gian

Time shift dịch waveform sang trái hoặc phải một lượng thời gian \(\tau\). Số mẫu dịch:

\[
\boxed{\Delta n=\operatorname{round}(\tau f_s).}
\]

Ví dụ, với \(f_s=16.000\) Hz và dịch 100 ms:

\[
\Delta n=0,1\times16.000=1.600\text{ samples}.
\]

### 5.1. Zero-fill shift

Khi dịch sang phải, các vị trí đầu được điền 0; khi dịch sang trái, các vị trí cuối được điền 0. Phần tín hiệu bị đẩy ra ngoài cửa sổ bị cắt:

\[
y[n]=
\begin{cases}
x[n-\Delta n],& n-\Delta n\in[0,N-1],\\
0,&\text{ngược lại}.
\end{cases}
\]

Zero-fill tránh đưa đoạn cuối tín hiệu quay về đầu.

### 5.2. Circular shift có thể gây lỗi

Hàm roll/circular shift thường đưa mẫu bị đẩy khỏi cuối về đầu. Điều này tạo một điểm nối nhân tạo giữa hai đoạn thời gian vốn không liền nhau. Với âm thanh, điểm nối có thể tạo click hoặc cấu trúc giả.

Chỉ dùng circular shift nếu tác vụ thật sự có tính tuần hoàn và ranh giới vòng lặp là hợp lệ. Với speech/audio clips thông thường, zero-fill hoặc crop/pad thường an toàn hơn.

### 5.3. Time shift có giữ nhãn không?

- Phân loại toàn clip: dịch nhẹ thường giữ nhãn nếu nội dung chính vẫn còn trong cửa sổ.
- ASR: dịch toàn câu và thêm khoảng lặng có thể giữ transcript; nhưng cắt mất đầu/cuối câu có thể làm mất từ.
- Phát hiện sự kiện theo thời gian: timestamp/segment labels phải được dịch cùng tín hiệu.
- Dự báo chuỗi thời gian đồng bộ: cần dịch cả target hoặc xem xét quan hệ thời gian giữa input và target.

Không áp dụng một quy tắc shift chung cho mọi tác vụ. Phải giữ tính nhất quán giữa waveform và annotation.

## 6. Speed perturbation và time stretching

Speed perturbation thay đổi tốc độ phát lại của waveform. Nếu tăng tốc độ, thời lượng giảm; nếu giảm tốc độ, thời lượng tăng.

Gọi \(r\) là hệ số tốc độ phát:

\[
\boxed{T'=\frac{T}{r}.}
\]

- \(r>1\): phát nhanh hơn, thời lượng ngắn hơn.
- \(0<r<1\): phát chậm hơn, thời lượng dài hơn.
- \(r=1\): không thay đổi.

### 6.1. Resampling-based speed perturbation

Một cách đơn giản là thay đổi sample-rate diễn giải của tín hiệu rồi resample về sample rate mục tiêu. Cách này thay đổi cả thời lượng và pitch:

- Tăng tốc: pitch tăng.
- Giảm tốc: pitch giảm.

Ví dụ, một câu dài 3 giây được phát nhanh hơn với \(r=1,1\):

\[
T'=\frac{3}{1,1}\approx2,727\text{ giây}.
\]

Nếu sample rate đầu ra là 16 kHz, độ dài mới xấp xỉ:

\[
N'=16.000\times2,727\approx43.636\text{ samples}.
\]

### 6.2. Pitch-preserving time stretch

Time stretching thay đổi thời lượng nhưng cố gắng giữ pitch không đổi, thường bằng thuật toán xử lý miền thời gian/tần số như phase vocoder hoặc thuật toán chuyên dụng.

Phân biệt:

| Phương pháp | Thời lượng | Pitch |
|---|---|---|
| Resampling-based speed perturbation | Thay đổi | Thường thay đổi theo tốc độ |
| Pitch-preserving time stretch | Thay đổi | Cố gắng giữ gần như không đổi |
| Pitch shift | Có thể giữ thời lượng | Thay đổi pitch |

Không gọi mọi phép thay đổi tốc độ là time stretch giữ pitch. Hai phép biến đổi có tác động âm học khác nhau và có thể tạo ra độ tự nhiên khác nhau.

### 6.3. Khi nào speed perturbation hữu ích?

- ASR cần chịu được người nói nhanh/chậm.
- Dữ liệu huấn luyện ít người nói hoặc ít phong cách phát âm.
- Muốn tăng đa dạng thời lượng mà không thu thêm bản ghi.

Nhưng thay đổi quá mạnh có thể làm âm vị biến dạng, mất phụ âm ngắn hoặc tạo mẫu không tự nhiên. Cần giới hạn hệ số quanh 1 và kiểm tra nghe mẫu.

## 7. SpecAugment: augmentation trên spectrogram

SpecAugment áp dụng các phép che (masking) lên biểu diễn thời gian–tần số, thường là log-Mel filterbank features:

\[
X\in\mathbb{R}^{F\times T},
\]

trong đó:

- \(F\): số mel bins hoặc frequency channels.
- \(T\): số frame thời gian.

Các phép cơ bản:

1. Frequency masking: che một dải tần liên tiếp.
2. Time masking: che một khoảng frame liên tiếp.
3. Time warping: biến dạng trục thời gian theo một số cách trong phiên bản gốc; nhiều pipeline hiện đại chỉ dùng frequency/time masking.

### 7.1. Frequency masking

Chọn điểm bắt đầu \(f_0\) và độ rộng \(f\), sau đó thay các hàng feature trong dải:

\[
X[f_0:f_0+f,\ t]\leftarrow m,
\]

với \(m\) là mask value (thường là 0 sau khi feature đã được chuẩn hóa phù hợp).

Frequency masking khiến mô hình không phụ thuộc quá mức vào một dải tần cụ thể. Nó có thể mô phỏng việc một phần phổ bị suy giảm hoặc che lấp.

### 7.2. Time masking

Chọn điểm bắt đầu \(t_0\) và độ rộng \(t\), che các frame:

\[
X[f,\ t_0:t_0+t]\leftarrow m.
\]

Time masking khuyến khích mô hình dựa vào ngữ cảnh xung quanh thay vì một đoạn frame cụ thể. Nếu mask quá dài, có thể xóa mất âm tiết hoặc sự kiện quan trọng.

### 7.3. Mask value

Nếu log-Mel features đã được chuẩn hóa zero-mean, giá trị 0 có thể là điểm trung bình hợp lý. Nếu chưa chuẩn hóa, thay bằng 0 có thể tương ứng một mức năng lượng cụ thể và tạo phân phối nhân tạo. Cần xác định mask value theo quy ước feature extraction/normalization.

## 8. Các tham số SpecAugment

Một cấu hình SpecAugment có thể bao gồm:

- \(F_{\max}\): độ rộng frequency mask tối đa.
- \(T_{\max}\): độ rộng time mask tối đa.
- \(m_F\): số frequency masks.
- \(m_T\): số time masks.
- Mask value.
- Có bật time warping hay không.

Ví dụ minh họa với log-Mel có 80 bins và 1.000 frames:

- Frequency mask width tối đa 8 bins.
- Time mask width tối đa 80 frames.
- 2 frequency masks và 2 time masks.

Đây chỉ là cấu hình ví dụ để hiểu tham số, không phải giá trị mặc định phù hợp mọi dataset. Tỷ lệ che tương đối quan trọng hơn con số tuyệt đối khi feature resolution thay đổi.

### 8.1. Độ mạnh augmentation

Augmentation quá yếu có thể không tạo khác biệt đáng kể; augmentation quá mạnh làm mất thông tin cần học. Nên ablate:

- Chỉ frequency masking.
- Chỉ time masking.
- Kết hợp hai phép.
- Thay đổi số mask và độ rộng tối đa.

Đánh giá trên validation clean và robustness set. Nếu chỉ tăng robustness nhưng giảm mạnh hiệu năng clean, cần cân nhắc mục tiêu triển khai.

## 9. So sánh waveform augmentation và SpecAugment

| Phép biến đổi | Áp dụng ở đâu? | Điều gì thay đổi? | Lưu ý chính |
|---|---|---|---|
| Additive noise | Waveform | Tín hiệu cộng nhiễu | Kiểm soát SNR, clipping, noise source |
| Time shift | Waveform | Vị trí nội dung theo thời gian | Không wrap; đồng bộ timestamp/label |
| Speed perturbation | Waveform | Tốc độ và thường cả pitch | Độ dài thay đổi; kiểm tra pitch |
| Time stretching | Waveform | Thời lượng, cố gắng giữ pitch | Artefact của thuật toán |
| Frequency masking | Spectrogram/log-Mel | Một dải frequency bị che | Chọn mask width theo số bins |
| Time masking | Spectrogram/log-Mel | Một đoạn frame bị che | Tránh che mất phần lớn nội dung |

Waveform augmentation có thể tác động đến feature extraction ở mọi tầng sau đó. SpecAugment chỉ biến đổi feature đã trích xuất; nó không tương đương với việc thêm nhiễu thực tế vào tín hiệu.

## 10. Xây dựng pipeline augmentation

Một pipeline huấn luyện ASR có thể có thứ tự:

1. Đọc waveform và chuẩn hóa định dạng.
2. Resample về sample rate chuẩn.
3. Áp dụng speed perturbation nếu được chọn.
4. Áp dụng time shift nhẹ nếu phù hợp.
5. Trộn noise ở SNR được lấy mẫu.
6. Trích xuất spectrogram/log-Mel.
7. Chuẩn hóa feature.
8. Áp dụng SpecAugment.
9. Đưa feature cùng transcript vào mô hình.

Thứ tự có thể thay đổi tùy pipeline, nhưng cần cố định và ghi rõ. Ví dụ, thêm noise trước khi tính log-Mel khác với thêm nhiễu trực tiếp vào feature tensor.

### 10.1. Xác suất áp dụng từng phép

Không nhất thiết áp dụng tất cả augmentation lên mọi mẫu. Có thể dùng xác suất độc lập:

| Augmentation | Xác suất áp dụng minh họa |
|---|---:|
| Noise mixing | 0,5 |
| Time shift | 0,3 |
| Speed perturbation | 0,5 |
| SpecAugment | 1,0 |

Các giá trị chỉ minh họa cách cấu hình. Cần tune theo kích thước dữ liệu, tác vụ và phân phối điều kiện triển khai.

### 10.2. Giữ đúng nhãn

- ASR: transcript giữ nguyên khi biến đổi không làm mất hoặc thay đổi nội dung lời nói.
- Audio classification: class label giữ nguyên nếu augmentation không biến mẫu sang lớp khác.
- Sound event detection: nếu shift/warp thời gian, phải biến đổi event timestamps tương ứng.
- Frame-level labels: cần cập nhật alignment sau thay đổi duration hoặc crop.

Nếu speed perturbation làm thay đổi thời lượng, transcript cấp câu có thể giữ nguyên nhưng alignment frame/token có thể thay đổi. Với tác vụ giám sát theo frame, cần tính lại alignment hoặc biến đổi nhãn đồng bộ.

## 11. PyTorch: trộn noise theo SNR mục tiêu

Ví dụ dưới đây nhận waveform và noise có shape \([C,T]\), cùng device/dtype. Noise được lặp nếu ngắn hơn tín hiệu và lấy một đoạn ngẫu nhiên nếu dài hơn.

~~~python
import torch


def add_noise_at_snr(waveform, noise, snr_db, eps=1e-8):
    # waveform, noise: [channels, samples]
    if waveform.ndim != 2 or noise.ndim != 2:
        raise ValueError("waveform và noise phải có shape [C, T]")

    channels, num_samples = waveform.shape
    if num_samples == 0 or noise.size(-1) == 0:
        raise ValueError("waveform và noise phải có ít nhất một sample")
    noise = noise.to(device=waveform.device, dtype=waveform.dtype)

    if noise.size(0) == 1 and channels > 1:
        noise = noise.expand(channels, -1)
    elif noise.size(0) != channels:
        raise ValueError("Số kênh noise không tương thích")

    if noise.size(-1) < num_samples:
        repeats = (num_samples + noise.size(-1) - 1) // noise.size(-1)
        noise = noise.repeat(1, repeats)

    max_start = noise.size(-1) - num_samples
    start = int(torch.randint(max_start + 1, (1,)).item())
    noise = noise[:, start:start + num_samples]

    signal_power = waveform.square().mean(dim=-1, keepdim=True)
    noise_power = noise.square().mean(dim=-1, keepdim=True)
    signal_power = signal_power.clamp_min(eps)
    noise_power = noise_power.clamp_min(eps)

    target_noise_power = signal_power / (10.0 ** (snr_db / 10.0))
    scale = torch.sqrt(target_noise_power / noise_power)
    return waveform + scale * noise


waveform = torch.randn(1, 16000) * 0.05
noise = torch.randn(1, 24000) * 0.02
augmented = add_noise_at_snr(waveform, noise, snr_db=10.0)
print(augmented.shape)  # [1, 16000]
~~~

Hàm trên tính SNR riêng cho từng kênh và không clipping đầu ra. Nếu tín hiệu gần im lặng, SNR theo toàn đoạn không đại diện tốt cho SNR speech-active; trong ASR thực tế nên cân nhắc VAD hoặc vùng hoạt động. Cần đo clipping sau trộn và xử lý headroom nếu ghi thành PCM.

## 12. PyTorch: time shift và speed perturbation

### 12.1. Time shift không cuộn vòng

~~~python
import torch


def time_shift_zero_fill(waveform, shift_samples):
    # waveform: [..., T]; shift dương dịch sang phải.
    num_samples = waveform.size(-1)
    shift_samples = int(shift_samples)

    if abs(shift_samples) >= num_samples:
        return torch.zeros_like(waveform)

    output = torch.zeros_like(waveform)
    if shift_samples > 0:
        output[..., shift_samples:] = waveform[..., :-shift_samples]
    elif shift_samples < 0:
        output[..., :shift_samples] = waveform[..., -shift_samples:]
    else:
        output.copy_(waveform)
    return output


def random_time_shift(waveform, sample_rate, max_shift_seconds=0.1):
    if max_shift_seconds < 0:
        raise ValueError("max_shift_seconds không được âm")
    max_samples = int(round(max_shift_seconds * sample_rate))
    shift = int(torch.randint(
        -max_samples, max_samples + 1, (1,)
    ).item())
    return time_shift_zero_fill(waveform, shift)
~~~

Đoạn code dùng zero-fill để tránh nối tín hiệu cuối về đầu. Nếu shift vượt quá độ dài mẫu, đầu ra là im lặng; trong pipeline thực tế nên giới hạn max shift nhỏ hơn nhiều so với duration.

### 12.2. Resampling-based speed perturbation

~~~python
import torchaudio.functional as AF


def speed_perturb_resample(waveform, sample_rate, speed_factor):
    if speed_factor <= 0:
        raise ValueError("speed_factor phải lớn hơn 0")
    if abs(speed_factor - 1.0) < 1e-8:
        return waveform

    # Diễn giải tín hiệu như được lấy mẫu ở rate cao/thấp hơn,
    # sau đó resample về sample_rate mục tiêu.
    interpreted_rate = int(round(sample_rate * speed_factor))
    if interpreted_rate <= 0:
        raise ValueError("speed_factor tạo ra sample rate không hợp lệ")
    return AF.resample(
        waveform,
        orig_freq=interpreted_rate,
        new_freq=sample_rate,
    )
~~~

Với quy ước speed_factor lớn hơn 1 là phát nhanh hơn, output có số mẫu ít hơn và pitch tăng. Đây là resampling-based speed perturbation, không phải pitch-preserving time stretch. Trong pipeline thật cần kiểm tra phiên bản torchaudio, sample-rate handling và thời lượng đầu ra.

## 13. PyTorch: SpecAugment với frequency và time masking

Ví dụ sau nhận log-Mel tensor đã chuẩn hóa có shape \([B,F,T]\). Mask value mặc định là 0, phù hợp khi feature đã được chuẩn hóa sao cho 0 là giá trị nền/trung bình.

~~~python
import torch


def spec_augment(
    features,
    num_freq_masks=2,
    max_freq_width=8,
    num_time_masks=2,
    max_time_width=80,
    mask_value=0.0,
):
    # features: [B, F, T]
    if features.ndim != 3:
        raise ValueError("features phải có shape [B, F, T]")
    if min(num_freq_masks, max_freq_width, num_time_masks, max_time_width) < 0:
        raise ValueError("Số mask và mask width không được âm")

    output = features.clone()
    batch_size, num_mels, num_frames = output.shape

    for batch_index in range(batch_size):
        for _ in range(num_freq_masks):
            width = int(torch.randint(
                0, min(max_freq_width, num_mels) + 1, (1,)
            ).item())
            if width:
                start = int(torch.randint(
                    0, num_mels - width + 1, (1,)
                ).item())
                output[batch_index, start:start + width, :] = mask_value

        for _ in range(num_time_masks):
            width = int(torch.randint(
                0, min(max_time_width, num_frames) + 1, (1,)
            ).item())
            if width:
                start = int(torch.randint(
                    0, num_frames - width + 1, (1,)
                ).item())
                output[batch_index, :, start:start + width] = mask_value

    return output


log_mel = torch.randn(4, 80, 500)
masked = spec_augment(
    log_mel,
    num_freq_masks=2,
    max_freq_width=8,
    num_time_masks=2,
    max_time_width=60,
)
print(masked.shape)  # [4, 80, 500]
~~~

Đây là bản minh họa đơn giản, không bao gồm time warping và không xử lý length mask cho từng mẫu có độ dài khác nhau trong cùng batch. Nếu batch đã padding theo chiều thời gian, nên truyền lengths hoặc mask để không đặt augmentation vào vùng padding và không làm thay đổi quy ước độ dài hợp lệ.

## 14. Đánh giá augmentation

Đánh giá phải phản ánh điều kiện triển khai. Nên có ít nhất hai tập đánh giá:

1. **Clean validation/test:** không áp dụng augmentation ngẫu nhiên; đo chất lượng trên phân phối sạch.
2. **Robustness test:** các điều kiện nhiễu/biến đổi được định nghĩa trước, có SNR hoặc mức perturbation rõ ràng.

Không dùng dữ liệu test để chọn dải augmentation hoặc tune hyperparameters. Nếu cần một bộ robustness riêng, giữ nó tách biệt khỏi tập train và validation.

### 14.1. Metric theo tác vụ

| Tác vụ | Metric gợi ý | Cần phân tích thêm |
|---|---|---|
| ASR | WER, CER | Theo SNR, người nói, độ dài câu, noise type |
| Phân loại âm thanh | Accuracy, macro-F1, per-class recall | Confusion matrix, điều kiện thu |
| Sound event detection | Event-based F1, segment-based F1, mAP tùy benchmark | Onset/offset tolerance, event duration |
| Speaker recognition | EER, minDCF hoặc metric benchmark | Channel, noise, session và speaker split |

Với ASR, WER được tính:

\[
\boxed{\mathrm{WER}=\frac{S+D+I}{N},}
\]

trong đó \(S\) là substitutions, \(D\) là deletions, \(I\) là insertions và \(N\) là số từ trong reference. WER thấp hơn là tốt hơn. CER tương tự ở cấp ký tự.

### 14.2. Đo độ bền theo SNR

Có thể báo WER hoặc accuracy ở nhiều mức SNR, ví dụ 20, 10, 5 và 0 dB nếu phù hợp ứng dụng. Dùng cùng tập utterances và noise conditions giữa các mô hình để so sánh công bằng. Không gộp mọi điều kiện thành một con số nếu một mô hình chỉ cải thiện ở một vùng SNR.

### 14.3. Nghe kiểm tra mẫu

Metric số không phát hiện hết artefact âm thanh. Nên nghe:

- Clean waveform.
- Sau noise mixing.
- Sau time shift.
- Sau speed perturbation.
- Sau feature masking nếu có cách tái dựng/hiển thị phù hợp.

Kiểm tra clipping, click ở biên, pitch bất thường, tín hiệu quá ngắn và mức che SpecAugment. Lưu một số mẫu trước/sau với seed cố định để debug.

## 15. Lỗi thường gặp và cách tránh

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Trộn noise mà không kiểm soát SNR | Mức nhiễu giữa mẫu không nhất quán | Scale theo công suất và log SNR |
| Noise khác sample rate | Thời lượng/pitch sai hoặc trộn sai thời gian | Resample noise về cùng sample rate |
| Noise khác số kênh | Lỗi shape hoặc broadcast ngoài ý muốn | Quy định mono/stereo và kiểm tra channel |
| Clipping sau noise mixing | Méo waveform và đổi SNR | Đo peak/clipping, giữ headroom |
| Circular time shift trên speech | Tạo click và nối hai đầu không liên quan | Zero-fill hoặc crop/pad |
| Shift quá lớn | Cắt mất từ hoặc sự kiện chính | Giới hạn theo duration và tác vụ |
| Nhầm speed perturbation với time stretch | Pitch thay đổi ngoài dự kiến | Ghi rõ thuật toán và đo pitch/duration |
| Speed factor quá cực đoan | Âm vị/sự kiện bị biến dạng | Tune dải hẹp, nghe mẫu |
| SpecAugment mask quá rộng | Xóa thông tin nhận dạng | Giới hạn tỷ lệ bins/frames bị che |
| Mask 0 trên feature chưa chuẩn hóa | Tạo giá trị năng lượng không phù hợp | Chọn mask value theo feature normalization |
| Augment cả validation/test khi chọn checkpoint | Metric không phản ánh phân phối clean | Giữ validation clean, robustness set riêng |
| Chia train/test sau khi tạo crop/augment | Các bản gần trùng xuất hiện ở hai split | Split theo recording/speaker/session trước augmentation |
| Không cập nhật timestamp sau shift/warp | Nhãn frame/event lệch tín hiệu | Biến đổi annotation đồng bộ |

## 16. Bài tập tự kiểm tra

### Bài 1 — Thời lượng và số mẫu

Một waveform mono có sample rate 16 kHz và thời lượng 4,5 giây.

1. Tính số samples.
2. Nếu dịch tín hiệu 75 ms, cần dịch bao nhiêu samples?
3. Vì sao không thể áp dụng cùng số samples khi sample rate đổi thành 48 kHz?

### Bài 2 — Tính SNR và noise scale

Tín hiệu có công suất \(P_x=0,02\), noise segment có công suất \(P_v=0,005\). Muốn tạo SNR 10 dB:

1. Tính hệ số scale \(\alpha\).
2. Tính công suất noise sau scale.
3. Nếu mục tiêu đổi thành 20 dB, \(\alpha\) tăng hay giảm?

### Bài 3 — Chọn noise augmentation

Một hệ thống ASR dùng trong nhà máy có tiếng máy, quạt và nhiều người nói.

1. Vì sao chỉ dùng white noise có thể chưa đủ?
2. Đề xuất nguồn noise phù hợp.
3. Nêu hai kiểm tra cần làm sau khi trộn.

### Bài 4 — Time shift và nhãn

Một clip dài 5 giây có sự kiện âm thanh bắt đầu ở 1,2 giây và kết thúc ở 2,0 giây. Dịch waveform sang phải 0,3 giây.

1. Timestamp mới của sự kiện là bao nhiêu nếu không bị cắt?
2. Nếu chỉ dịch waveform mà không dịch annotation, điều gì xảy ra khi train frame-level?
3. Vì sao circular shift không phù hợp trong ví dụ này?

### Bài 5 — Speed perturbation

Một utterance dài 6 giây được áp dụng speed factor 1,2.

1. Thời lượng mới xấp xỉ bao nhiêu?
2. Với resampling-based speed perturbation, pitch thay đổi thế nào?
3. Time stretching giữ pitch khác ở điểm nào?

### Bài 6 — SpecAugment

Log-Mel tensor có 80 mel bins và 400 frames. Cấu hình dùng hai frequency masks tối đa 8 bins và hai time masks tối đa 40 frames.

1. Frequency masking tác động lên chiều nào?
2. Time masking tác động lên chiều nào?
3. Vì sao cần giảm mask width nếu utterance chỉ có 50 frames?
4. Nếu feature chưa zero-mean, cần xem xét điều gì về mask value?

### Bài 7 — Thiết kế pipeline

Thiết kế pipeline train cho ASR với waveform 16 kHz, noise recordings và log-Mel features.

1. Sắp xếp các bước resample, speed perturbation, time shift, noise mixing, feature extraction và SpecAugment.
2. Nêu bước nào làm thay đổi duration.
3. Nêu điều kiện để transcript giữ nguyên.

### Bài 8 — Đánh giá robustness

Bạn có hai mô hình: A train không augmentation; B train với noise + SpecAugment.

1. Thiết kế clean test và noisy test.
2. Nêu metric ASR cần báo.
3. Làm thế nào xác định B thực sự robust hơn thay vì chỉ tốt hơn ở một noise type?
4. Những yếu tố nào phải giữ cố định giữa A và B?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** \(N=16.000\times4,5=72.000\) samples. Shift 75 ms: \(0,075\times16.000=1.200\) samples. Ở 48 kHz, 75 ms tương ứng 3.600 samples vì số mẫu phụ thuộc sample rate.

**Bài 2.** \(\alpha=\sqrt{0,02/(0,005\times10)}=\sqrt{0,4}\approx0,6325\). Noise power sau scale \(=0,6325^2\times0,005\approx0,002\). Với SNR 20 dB, noise power mục tiêu thấp hơn nên alpha giảm.

**Bài 3.** White noise không mô phỏng đầy đủ cấu trúc phổ/thời gian của máy móc và babble. Dùng noise recordings tại nhà máy, quạt, máy vận hành, babble hoặc ambience hợp pháp. Kiểm tra SNR sau trộn, clipping/peak, sample rate/channel và nghe mẫu.

**Bài 4.** Timestamp mới 1,5–2,3 giây nếu sự kiện không bị cắt. Nếu không dịch annotation, frame labels lệch so với waveform. Circular shift đưa phần cuối clip về đầu, tạo nội dung không liên tục và có thể làm event giả ở ranh giới.

**Bài 5.** \(T'=6/1,2=5\) giây. Resampling-based speed perturbation làm pitch tăng khi tăng tốc. Pitch-preserving time stretch thay đổi duration nhưng cố gắng giữ pitch bằng thuật toán xử lý chuyên dụng.

**Bài 6.** Frequency mask tác động chiều 80 mel bins; time mask tác động chiều 400 frames. Với clip 50 frames, mask 40 có thể che gần hết thông tin; cần giới hạn theo tỷ lệ chiều dài. Nếu feature chưa zero-mean, chọn mask value theo baseline/mean phù hợp.

**Bài 7.** Một thứ tự hợp lý: chuẩn hóa sample rate → speed perturbation → time shift → noise mixing → log-Mel extraction → feature normalization → SpecAugment. Speed perturbation làm thay đổi duration; time shift có thể thêm/cắt khoảng lặng và cũng thay đổi vị trí nội dung. Transcript giữ nguyên nếu không mất hoặc thay đổi nội dung lời nói; frame alignment cần cập nhật nếu có.

**Bài 8.** Clean test không augment; noisy test dùng cùng utterances với các noise type/SNR đã định nghĩa. Báo WER/CER tổng và theo từng SNR/noise type, có thể thêm latency. B cần cải thiện ổn định trên nhiều điều kiện, không chỉ một noise. Giữ cùng split, tokenizer, kiến trúc, training budget, optimizer, decoding, sample rate và evaluation protocol.

</details>

## 17. Checklist khi áp dụng audio augmentation

- [ ] Đã xác định tác vụ và phép biến đổi có giữ nguyên nhãn hay không.
- [ ] Sample rate, channel count, dtype và biên độ waveform được kiểm tra.
- [ ] Noise được resample/căn kênh trước khi trộn.
- [ ] SNR mục tiêu và hệ số noise scale được ghi lại.
- [ ] Đã kiểm tra silence, noise power gần 0, peak amplitude và clipping.
- [ ] Time shift dùng zero-fill/crop phù hợp, không wrap tín hiệu ngoài ý muốn.
- [ ] Speed perturbation ghi rõ có thay pitch hay giữ pitch.
- [ ] Duration/alignment/timestamps được cập nhật nếu tác vụ cần giám sát theo thời gian.
- [ ] SpecAugment ghi số mask, width, feature shape và mask value.
- [ ] Padding lengths được xử lý để không augment vùng padding như nội dung.
- [ ] Train/validation/test được chia trước khi tạo các bản augment/crop.
- [ ] Clean evaluation và robustness evaluation được báo riêng.
- [ ] Đã nghe mẫu trước/sau và đo metric theo noise/SNR/nhóm dữ liệu.

**Kết luận:** Noise mixing, time shift, speed perturbation và SpecAugment giúp mô hình âm thanh học được biểu diễn bền vững trước biến thiên của tín hiệu. Noise mixing cần kiểm soát SNR; time shift phải tránh wrap và giữ annotation đồng bộ; speed perturbation cần phân biệt thay đổi pitch với time stretching giữ pitch; SpecAugment cần chọn mask width/value phù hợp với log-Mel features. Hiệu quả phải được xác nhận bằng clean evaluation, robustness evaluation và kiểm tra âm thanh thực tế.
