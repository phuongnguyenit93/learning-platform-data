# Phân đoạn, padding và batching âm thanh có độ dài khác nhau

Trong module **AI_DEEP_LEARNING**, mô hình học sâu xử lý ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị bằng cách học biểu diễn phù hợp với cấu trúc dữ liệu. Âm thanh thường được lưu thành waveform có số mẫu thay đổi theo thời lượng và sample rate. Một batch gồm nhiều bản ghi vì thế hiếm khi có cùng số mẫu hoặc số frame. Nếu không chuẩn hóa phân đoạn, padding và batching, mô hình có thể nhận sai căn chỉnh thời gian, tính loss trên vùng đệm hoặc lãng phí bộ nhớ cho padding.

**Phân đoạn âm thanh** chia bản ghi dài thành các đoạn phù hợp với tác vụ và giới hạn tính toán. **Padding** đưa chuỗi có độ dài khác nhau về kích thước tensor chung. **Batching** gom ví dụ để tận dụng phần cứng, đồng thời cần giữ metadata về độ dài thật để mô hình biết đâu là dữ liệu hợp lệ. Ba bước này phải phối hợp với sample rate, số kênh, feature extraction, nhãn theo thời gian và cách đánh giá.

Bài học thuộc chương **Biểu diễn âm thanh** trình bày cách chia waveform theo thời gian, chia theo frame, tạo cửa sổ chồng lấn, xử lý đoạn cuối, resampling, mono/stereo, padding và masks, length-aware batching, bucketing và dynamic batching. Các ví dụ PyTorch minh họa dataset, collate function, masked pooling, RNN packing, Transformer masks và CTC input lengths. Mục tiêu là xây dựng pipeline đúng về thời gian, tiết kiệm tài nguyên và có thể tái lập.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao waveform và feature sequences có độ dài khác nhau.
2. Phân biệt phân đoạn theo thời lượng cố định, điểm im lặng và sự kiện.
3. Chuyển thời gian sang chỉ số mẫu bằng sample rate và giữ đúng timestamp.
4. Chọn segment length, hop/stride và overlap phù hợp với tác vụ.
5. Xử lý đoạn cuối ngắn hơn cửa sổ và tránh làm mất dữ liệu.
6. Phân biệt waveform padding với feature-frame padding.
7. Tạo length tensors và boolean masks để phân biệt dữ liệu thật với padding.
8. Hiểu right padding, left padding và ảnh hưởng tới sequence models.
9. Xây dựng collate function cho waveform hoặc feature sequences có độ dài khác nhau.
10. Dùng bucketing và dynamic batching để giảm padding waste.
11. Điều chỉnh lengths sau convolutional subsampling và feature extraction.
12. Mask loss/pooling đúng cách cho classification, frame-level tasks và CTC.
13. Xử lý sample rate, channel count và normalization nhất quán.
14. Kiểm tra data leakage, label alignment và biên segment.
15. Đánh giá trade-off giữa segment size, latency, context và memory.

## 2. Vì sao âm thanh có độ dài khác nhau?

Waveform số hóa là dãy mẫu:

\[
x[n],\quad n=0,1,\ldots,N-1.
\]

Nếu sample rate là `f_s` mẫu/giây và bản ghi kéo dài T giây, số mẫu xấp xỉ:

\[
N=T f_s.
\]

Ví dụ, bản ghi dài 3 giây ở 16 kHz có 48.000 mẫu; bản ghi 7 giây có 112.000 mẫu. Nếu batch chứa cả hai, tensor dense cần có cùng chiều dài ở trục thời gian.

Độ dài thay đổi do thời lượng bản ghi, sample rate, khoảng im lặng, cách cắt utterance/event và feature extraction. Cùng một đoạn 2 giây có 32.000 mẫu ở 16 kHz và 96.000 mẫu ở 48 kHz. Sample rate không phải tốc độ phát; chỉ đổi metadata sample rate mà không resample sẽ làm thay đổi tốc độ và cao độ.

### 2.1. Số kênh cũng có thể khác nhau

Audio có thể mono, stereo hoặc multichannel. Batch dense cần thống nhất cả số kênh lẫn chiều dài. Có thể chuyển về mono nếu tác vụ không cần thông tin không gian, hoặc giữ số kênh theo cấu hình microphone. Không nên âm thầm bỏ kênh khi vị trí hay pha âm thanh có ý nghĩa.

## 3. Chuẩn hóa audio trước khi phân đoạn

Pipeline nên thống nhất định dạng trước khi tạo segment:

1. Đọc waveform và sample rate thật từ file.
2. Kiểm tra file rỗng, giá trị không hữu hạn và clipping.
3. Chọn chính sách mono/stereo/multichannel.
4. Resample về sample rate mục tiêu nếu cần.
5. Giữ metadata về thời lượng và timestamp.
6. Áp dụng normalization theo chính sách đã chọn.
7. Sau đó mới chia segment và tạo features.

### 3.1. Resampling

Giả sử nguồn có sample rate `f_{src}` và đích là `f_{dst}`. Resampling tạo dãy mẫu mới tương ứng cùng tín hiệu thời gian trên lưới lấy mẫu khác. Khi downsample, cần bộ lọc anti-aliasing để hạn chế thành phần tần số cao gấp vào dải thấp.

```python
import torchaudio

waveform, sample_rate = torchaudio.load("recording.wav")
target_sample_rate = 16000

if sample_rate != target_sample_rate:
    waveform = torchaudio.functional.resample(
        waveform,
        orig_freq=sample_rate,
        new_freq=target_sample_rate,
    )
    sample_rate = target_sample_rate
```

Torchaudio thường trả waveform shape (channels, samples). Sau resample phải dùng sample rate mới khi chuyển timestamp thành sample indices.

### 3.2. Mono conversion

Nếu tác vụ chỉ cần nội dung âm thanh và nguồn stereo không mang thông tin không gian quan trọng, có thể lấy trung bình kênh:

```python
# waveform: (channels, samples)
mono = waveform.mean(dim=0)
```

Đây là lựa chọn đơn giản, không phải lúc nào cũng an toàn. Hai kênh có thể lệch pha hoặc chứa tín hiệu khác nhau; phép trung bình có thể làm suy giảm âm thanh. Với spatial audio hoặc hướng nguồn, hãy giữ kênh theo thiết kế mô hình.

### 3.3. Normalization

Các lựa chọn thường gặp là giữ biên độ gốc, peak normalization, RMS normalization hoặc chuẩn hóa theo thống kê tập train. Peak/RMS normalization theo clip có thể làm thay đổi quan hệ loudness giữa các bản ghi. Nếu loudness là tín hiệu cần học, không nên chuẩn hóa tùy tiện từng đoạn. Thống kê normalization phải được ước lượng từ train rồi áp dụng nhất quán cho validation/test.

## 4. Phân đoạn theo thời lượng cố định

Cách đơn giản là chia waveform thành các cửa sổ có thời lượng cố định `T_{seg}`. Nếu sample rate là `f_s`:

\[
N_{seg}=\lfloor T_{seg}f_s\rfloor.
\]

Với waveform dài N mẫu, các đoạn không chồng lấn bắt đầu tại `s_k=kN_{seg}`. Đoạn thứ k là:

\[
x_k=x[s_k:\min(s_k+N_{seg},N)].
\]

Fixed windows hữu ích cho phân loại âm thanh, xử lý streaming, giới hạn memory và tạo examples từ recording dài. Nhược điểm là biên segment có thể cắt ngang từ, tiếng nói hoặc sự kiện. Nếu nhãn gắn với cả recording, không mặc định mọi segment có cùng nhãn.

### 4.1. Chọn segment length

| Tác vụ | Cân nhắc |
|---|---|
| Keyword spotting | Bao trọn từ khóa và ngữ cảnh ngắn trước/sau |
| Speech command classification | Bao trọn câu lệnh, tránh cắt âm đầu/cuối |
| Speaker recognition | Đủ thời lượng tiếng nói để biểu diễn speaker ổn định |
| Sound event detection | Phù hợp thời lượng sự kiện và độ chính xác timestamp |
| Music tagging | Đủ đoạn nhạc để chứa cấu trúc cần nhận diện |
| ASR | Phù hợp utterance, context và giới hạn latency |

Segment ngắn giảm memory và latency nhưng thiếu ngữ cảnh. Segment dài chứa nhiều ngữ cảnh nhưng batch size giảm và có thể trộn nhiều sự kiện/lớp. Không có segment length tối ưu cho mọi tác vụ; cần đo trên validation.

## 5. Hop length, overlap và cửa sổ chồng lấn

Thay vì nối các đoạn sát nhau, có thể dùng hop size `H` nhỏ hơn segment length `N_{seg}`. Độ overlap là:

\[
N_{overlap}=N_{seg}-H.
\]

Nếu segment dài 4 giây và hop 3 giây, hai đoạn kế tiếp chồng nhau 1 giây.

```mermaid
flowchart LR
    A["Segment 1: 0–4 s"] --> B["Segment 2: 3–7 s"]
    B --> C["Segment 3: 6–10 s"]
    D["Overlap: 1 s"] -.-> A
    D -.-> B
```

Overlap giảm khả năng sự kiện bị cắt đúng tại biên, giữ ngữ cảnh trước/sau và hỗ trợ cửa sổ trượt. Đổi lại, overlap làm tăng số segment và chi phí. Một vùng thời gian có thể xuất hiện trong nhiều segment; khi ghép kết quả cần quy tắc merge như trung bình score, ưu tiên vùng trung tâm hoặc temporal NMS.

### 5.1. Tránh leakage do overlap

Nếu chia train/test sau khi tạo các segment chồng lấn, hai segment gần như giống nhau có thể rơi vào hai split khác nhau. Hãy chia theo recording/session/speaker/source trước, rồi mới phân đoạn từng split. Các segment có chung bản ghi gốc phải ở cùng split.

## 6. Xử lý đoạn cuối ngắn hơn cửa sổ

Khi N không chia hết cho hop hoặc segment length, đoạn cuối có thể ngắn hơn các đoạn trước. Ba chính sách phổ biến:

1. **Giữ đoạn cuối ngắn:** bảo toàn dữ liệu; cần variable length hoặc padding khi batch.
2. **Pad đoạn cuối:** tạo segment đủ kích thước; cần lưu valid length và mask.
3. **Drop đoạn cuối:** đơn giản nhưng làm mất dữ liệu, có thể bỏ sót event ở cuối.

Ví dụ recording dài 10,5 giây, segment 4 giây, hop 3 giây có thể tạo các đoạn 0–4, 3–7, 6–10 và 9–10,5 giây. Segment cuối dài 1,5 giây. Có thể giữ nguyên rồi pad lúc collate; timestamp thật vẫn là 9–10,5 giây, phần pad không phải dữ liệu đã ghi.

## 7. Chuyển timestamp sang sample indices

Với sample rate `f_s` và thời điểm bắt đầu `t_0`, chỉ số mẫu gần đúng:

\[
n_0=\lfloor t_0f_s\rfloor,\qquad
n_1=\lfloor t_1f_s\rfloor.
\]

Đoạn tương ứng là `x[n_0:n_1]`; Python slicing không bao gồm chỉ số cuối. Ví dụ event từ 1,25 đến 2,75 giây ở 16 kHz có start index 20.000, end index 44.000 và dài 24.000 samples.

Nếu annotation timestamp tính theo file gốc, sau resample phải dùng sample rate đích để tính indices trên waveform mới. Không tái sử dụng sample indices cũ. Với frame-level labels, sai lệch còn phụ thuộc hop length và quy ước frame center/start.

## 8. Phân đoạn theo silence hoặc utterance

Fixed windows không phải cách duy nhất. Có thể chia theo ranh giới ngôn ngữ hoặc âm thanh:

- Voice Activity Detection (VAD) tìm vùng có tiếng nói.
- Silence-based segmentation chia tại khoảng im lặng đủ dài.
- Forced alignment gắn timestamp cho token/word khi có transcript.
- Event segmentation tìm khoảng thời gian của còi, tiếng gõ hoặc tiếng động cơ.
- Manual annotation xác định biên sự kiện theo rubric.

VAD thường tạo speech regions với start/end timestamps. Có thể thêm padding thời gian ngắn trước/sau vùng speech để giữ âm đầu/cuối. Silence threshold cần điều chỉnh theo noise floor; môi trường có âm nền liên tục có thể khiến silence-based segmentation không hiệu quả.

Với ASR, utterance segmentation giúp transcript gắn với một đoạn audio có nghĩa. Với sound event detection, một recording có thể chứa nhiều sự kiện chồng lấn; event labels cần giữ timestamp riêng thay vì ép một nhãn duy nhất cho cả đoạn nếu tác vụ là multi-label/frame-level.

## 9. Frame-level representation và độ dài sau feature extraction

Nhiều mô hình nhận log-Mel spectrogram hoặc feature frames thay vì waveform trực tiếp. Số frame phụ thuộc sample rate, window length/n_fft, hop length, center/padding convention và cách xử lý biên. Với STFT, số frame không phải lúc nào cũng đơn giản bằng `N/hop_length`.

### 9.1. Log-Mel spectrogram

Pipeline thường gồm chia waveform thành frame chồng lấn, áp dụng window function, tính STFT, lấy magnitude/power spectrum, áp dụng Mel filter bank và log compression. Feature tensor có thể có shape `(mel_bins, frames)` hoặc `(frames, mel_bins)` tùy thư viện. Trước batching phải thống nhất trục thời gian.

### 9.2. Waveform padding và feature padding

Padding waveform thêm mẫu số 0 trước khi tính spectrogram. Padding feature thêm frame vector sau feature extraction. Hai cách không luôn tương đương ở vùng biên vì STFT window có thể bao quanh sample boundary và log transform có epsilon/floor.

Nếu model được huấn luyện theo một pipeline cụ thể, inference phải tuân theo pipeline đó. Lưu cả waveform_lengths và feature_lengths khi cần. Không dùng số waveform samples thay cho số feature frames.

## 10. Padding: đưa chuỗi về cùng shape

Với các chuỗi độ dài `L_1,\ldots,L_B`, padding tạo tensor có chiều dài:

\[
L_{\max}=\max_i L_i.
\]

Ví dụ right padding:

```text
A: [a1, a2, a3, a4, a5]
B: [b1, b2, b3, PAD, PAD]
C: [c1, c2, c3, c4, PAD]
```

Batch tensor có shape `(B,L_{max},F)` nếu mỗi frame có F feature dimensions.

- Waveform thường pad bằng 0.0.
- Log-Mel có thể pad bằng giá trị phù hợp với feature normalization.
- Token IDs dùng pad token ID riêng.
- Labels thường dùng ignore index như -100 cho vị trí không có target.

Padding value phải phù hợp representation. Nếu feature được chuẩn hóa zero-mean, pad bằng 0 có thể hợp lý, nhưng mask vẫn cần thiết để phân biệt padding với dữ liệu thật.

### 10.1. Right padding và left padding

Right padding đặt phần đệm sau chuỗi thật; đây là lựa chọn phổ biến cho audio encoder và RNN packing. Left padding đặt phần đệm trước chuỗi; một số causal decoder dùng quy ước này để căn chỉnh vị trí cuối, nhưng position IDs và masks phải đúng. Không đổi padding side tùy tiện giữa train và inference.

## 11. Lengths và masks

Padding chỉ làm tensor có shape đều; nó không biến vùng pad thành dữ liệu hợp lệ. Với lengths `[L_1,\ldots,L_B]`, valid mask:

\[
M_{i,t}=
\begin{cases}
1,&t<L_i,\\
0,&t\ge L_i.
\end{cases}
\]

```python
import torch

lengths = torch.tensor([5, 3, 4])
positions = torch.arange(int(lengths.max()))
valid_mask = positions[None, :] < lengths[:, None]

print(valid_mask)
# True = frame hợp lệ; False = padding
```

Ở đây True có nghĩa dữ liệu hợp lệ. Một số API dùng quy ước ngược: PyTorch Transformer key_padding_mask dùng True để chỉ vị trí cần bỏ qua. Khi đó:

```python
key_padding_mask = ~valid_mask
# encoder(features, src_key_padding_mask=key_padding_mask)
```

Hãy kiểm tra semantics của từng API. Không truyền valid_mask trực tiếp nếu API mong padding_mask.

### 11.1. Mask không tự động ngăn mọi ảnh hưởng padding

Một model có convolution, normalization hoặc pooling có thể bị ảnh hưởng bởi vùng pad trước khi attention mask được áp dụng. Attention mask không nhất thiết xóa ảnh hưởng padding đã lan qua convolution. Với convolutional encoder, cần tính output lengths, dùng masking đúng chỗ hoặc bảo đảm pooling chỉ lấy vùng hợp lệ. BatchNorm cũng có thể bị ảnh hưởng bởi padding trong batch statistics.

## 12. Collate function cho waveform

Dataset thường trả về một waveform có độ dài riêng cho mỗi sample. DataLoader gọi collate function để gom chúng thành batch. Hàm sau dùng right padding và trả về lengths cùng valid mask.

```python
import torch
from torch.nn.utils.rnn import pad_sequence

def collate_waveforms(batch):
    # Mỗi phần tử: (waveform_mono_1d, label)
    waveforms, labels = zip(*batch)

    if any(wav.ndim != 1 for wav in waveforms):
        raise ValueError("Ví dụ này yêu cầu waveform mono 1D")

    lengths = torch.tensor(
        [wav.numel() for wav in waveforms],
        dtype=torch.long,
    )

    padded = pad_sequence(
        waveforms,
        batch_first=True,
        padding_value=0.0,
    )

    positions = torch.arange(padded.shape[1])
    valid_mask = positions[None, :] < lengths[:, None]

    return {
        "waveforms": padded,
        "lengths": lengths,
        "valid_mask": valid_mask,
        "labels": torch.as_tensor(labels),
    }
```

### 12.1. Sử dụng với DataLoader

```python
from torch.utils.data import DataLoader

loader = DataLoader(
    dataset,
    batch_size=8,
    shuffle=True,
    collate_fn=collate_waveforms,
    num_workers=2,
    pin_memory=True,
)

for batch in loader:
    waveforms = batch["waveforms"]
    lengths = batch["lengths"]
    valid_mask = batch["valid_mask"]
    labels = batch["labels"]
```

Pin memory có thể hỗ trợ chuyển tensor sang CUDA không đồng bộ khi dùng đúng cách. Số worker cần điều chỉnh theo I/O, CPU và môi trường; tăng worker không phải lúc nào cũng nhanh hơn.

### 12.2. Collate feature sequences

Nếu dataset trả feature shape `(frames,feature_dim)`, có thể dùng cùng nguyên tắc:

```python
def collate_features(batch):
    # Mỗi phần tử: (features [T, F], label)
    features, labels = zip(*batch)

    lengths = torch.tensor(
        [item.shape[0] for item in features],
        dtype=torch.long,
    )
    padded = pad_sequence(
        features,
        batch_first=True,
        padding_value=0.0,
    )

    positions = torch.arange(padded.shape[1])
    valid_mask = positions[None, :] < lengths[:, None]

    return {
        "features": padded,
        "lengths": lengths,
        "valid_mask": valid_mask,
        "labels": torch.as_tensor(labels),
    }
```

Nếu feature layout là `(channels,frames)`, cần transpose hoặc dùng collate phù hợp. Không để trục feature và trục thời gian bị đảo.

## 13. Masked pooling và loss

Nếu model tạo frame embeddings `H\in\mathbb R^{B\times T\times D}`, global mean pooling phải bỏ frame padding:

\[
z_b=
\frac{\sum_t M_{b,t}H_{b,t}}
{\max(1,\sum_t M_{b,t})}.
\]

```python
def masked_mean(features, valid_mask):
    # features: (B, T, D), valid_mask: (B, T)
    weights = valid_mask.unsqueeze(-1).to(features.dtype)
    summed = (features * weights).sum(dim=1)
    counts = weights.sum(dim=1).clamp_min(1.0)
    return summed / counts
```

Nếu không mask, clip ngắn bị kéo trung bình về giá trị padding; kết quả phụ thuộc số frame pad và độ dài clip trong batch.

### 13.1. Frame-level loss

Với logits `(B,T,C)` và targets `(B,T)`, tính loss chỉ trên frame hợp lệ:

```python
import torch.nn.functional as F

def masked_frame_cross_entropy(logits, targets, valid_mask):
    per_frame = F.cross_entropy(
        logits.transpose(1, 2),
        targets,
        reduction="none",
    )
    weights = valid_mask.to(per_frame.dtype)
    return (per_frame * weights).sum() / weights.sum().clamp_min(1.0)
```

Với multi-label event detection, thay cross entropy bằng BCE phù hợp và mask từng frame/class. Nếu một frame có nhiều event đồng thời, không dùng single-class target một cách máy móc.

### 13.2. Clip-level labels

Nếu mỗi segment có một label, loss được tính trên mỗi clip. Nhưng label phải đúng với cách cắt. Nếu segment chỉ chứa một phần sự kiện hoặc không có sự kiện, cần quy tắc gán nhãn rõ: positive, negative, ignore hoặc multi-label. Không gán nhãn recording-level cho mọi segment nếu nhãn không hiện diện trong từng đoạn.

## 14. RNN và packed sequences

RNN có thể xử lý padded sequences nhưng nếu chạy qua cả padding, hidden states có thể tiếp tục cập nhật trên vùng pad. pack_padded_sequence cho phép RNN bỏ qua các bước sau độ dài thật.

```python
import torch.nn as nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence

rnn = nn.GRU(
    input_size=40,
    hidden_size=128,
    batch_first=True,
)

# features: (B, T, F), lengths: CPU tensor
packed = pack_padded_sequence(
    features,
    lengths.cpu(),
    batch_first=True,
    enforce_sorted=False,
)
packed_output, hidden = rnn(packed)

output, output_lengths = pad_packed_sequence(
    packed_output,
    batch_first=True,
)
```

Lengths phải là số nguyên dương và không vượt T. API thường yêu cầu lengths ở CPU. enforce_sorted=False cho phép batch chưa sắp xếp theo length; nếu tự sort, phải lưu permutation để khôi phục thứ tự output/labels. PackedSequence phù hợp với RNN, không thể truyền trực tiếp vào mọi Transformer hoặc convolution module.

## 15. Transformer encoder và padding mask

Transformer thường xử lý tensor dense và dùng padding mask để ngăn attention tới các frame không hợp lệ.

```python
import torch.nn as nn

encoder_layer = nn.TransformerEncoderLayer(
    d_model=128,
    nhead=4,
    batch_first=True,
)
encoder = nn.TransformerEncoder(
    encoder_layer,
    num_layers=4,
)

# features: (B, T, 128)
positions = torch.arange(features.shape[1], device=features.device)
valid_mask = positions[None, :] < lengths.to(features.device)[:, None]
padding_mask = ~valid_mask

encoded = encoder(
    features,
    src_key_padding_mask=padding_mask,
)
pooled = masked_mean(encoded, valid_mask)
```

Giữ lengths vẫn cần thiết để tính output lengths sau subsampling, tính loss theo frame/CTC, cắt output về vùng hợp lệ và ghép dự đoán về timestamp gốc. Positional encodings cũng phải được xây dựng nhất quán với padding side.

## 16. Cập nhật length qua convolution và subsampling

Audio encoders thường giảm số frame bằng convolution stride hoặc pooling. Với input length L, convolution 1D cho output length:

\[
L_{out}=
\left\lfloor
\frac{L+2p-d(k-1)-1}{s}+1
\right\rfloor,
\]

trong đó k là kernel size, s là stride, p là padding và d là dilation. Với nhiều tầng, áp công thức lần lượt cho từng tầng.

```python
def conv_output_lengths(lengths, kernel_size, stride, padding, dilation=1):
    return (
        (lengths + 2 * padding - dilation * (kernel_size - 1) - 1)
        // stride
        + 1
    )

lengths = torch.tensor([101, 80, 55])
out_lengths = conv_output_lengths(
    lengths,
    kernel_size=3,
    stride=2,
    padding=1,
)
print(out_lengths)  # tensor([51, 40, 28])
```

Không chỉ chia length cho tổng stride nếu các tầng có padding, dilation hoặc rounding khác nhau. Lengths phải khớp chính xác cấu hình encoder.

## 17. CTC và input lengths

Trong ASR, Connectionist Temporal Classification (CTC) học alignment giữa frame sequence và transcript mà không cần timestamp từng token. CTC loss cần biết số frame đầu ra hợp lệ của mỗi sample. Nếu waveform/feature được padding, các frame padding không được xem là dữ liệu thật.

```python
import torch.nn.functional as F

# log_probs: (T, B, C), đã log_softmax theo vocabulary
# input_lengths: (B,), độ dài output frames hợp lệ sau encoder
# targets: target IDs nối hoặc padded theo API đang dùng
# target_lengths: (B,), độ dài transcript không tính padding

ctc_loss = F.ctc_loss(
    log_probs,
    targets,
    input_lengths,
    target_lengths,
    blank=blank_id,
    reduction="mean",
    zero_infinity=True,
)
```

Một target cần đủ nhiều frame để có alignment hợp lệ. Repeated labels có thể cần thêm blank separation. Kiểm tra input_lengths sau subsampling, target_lengths, blank_id, log_probs shape và thứ tự samples sau sort/bucketing. Không đưa pad token vào transcript như nhãn thực.

## 18. Bucketing theo độ dài

Nếu batch có một audio rất dài và nhiều audio ngắn, Lmax lớn làm tăng padding waste. Bucketing nhóm các ví dụ có độ dài gần nhau.

Một chỉ số đơn giản:

\[
\text{efficiency}=
\frac{\sum_i L_i}{B L_{\max}}.
\]

Ví dụ lengths [100, 110, 120, 500] có efficiency:

\[
\frac{830}{4\times500}=0.415.
\]

Chỉ khoảng 41,5% vị trí thời gian chứa dữ liệu hợp lệ.

### 18.1. Bucketing có shuffle

Một cách thực tế:

1. Shuffle indices.
2. Chia thành các pools lớn.
3. Sort cục bộ trong mỗi pool theo length.
4. Tạo batches từ các ví dụ gần nhau.
5. Shuffle thứ tự các batches.

Cách này giảm padding nhưng vẫn tạo tính ngẫu nhiên tương đối. Không nên luôn duyệt toàn bộ dữ liệu theo length tăng dần ở mọi epoch.

### 18.2. Dynamic batching theo tổng frames

Thay vì cố định số sample mỗi batch, đặt giới hạn tổng frame:

\[
\sum_{i\in batch}L_i\le T_{budget}.
\]

Audio dài sẽ có ít sample hơn mỗi batch; audio ngắn có thể có nhiều sample hơn. Cách này giúp kiểm soát memory/compute. Nếu cắt hoặc loại ví dụ vượt max duration, cần ghi chính sách và báo tỷ lệ dữ liệu bị ảnh hưởng.

## 19. Segment-level batching và label alignment

Khi một recording được chia thành nhiều segment, mỗi segment nên giữ metadata: recording_id, start_time, end_time, sample_rate sau resampling, segment index, speaker_id nếu có, labels/event timestamps và valid_samples nếu đã pad.

Nếu recording có nhãn “còi xe xuất hiện” nhưng còi chỉ xuất hiện trong 0,5 giây của bản ghi 20 giây, gán positive cho mọi segment có thể tạo nhãn nhiễu. Cần xác định nhãn theo segment: positive, negative hoặc ignore nếu không chắc.

Nếu nhãn có timestamp, sau khi cắt segment [s,e), chuyển event time về local time bằng cách trừ s. Nếu event chỉ giao một phần segment, giữ khoảng giao và xác định quy tắc nhãn. Khi overlap, event có thể xuất hiện trong nhiều segment; khi đánh giá cần ghép dự đoán về timeline recording gốc và tránh đếm trùng.

Với ASR, transcript phải được chia tương ứng với audio chunk. Cắt audio giữa từ mà vẫn chia transcript theo số ký tự tùy ý sẽ tạo target sai. Dùng forced alignment, timestamp annotation hoặc chunk boundaries có overlap và quy tắc stitching rõ ràng.

## 20. Streaming và chunked inference

Trong streaming, hệ thống nhận audio theo các chunk liên tiếp. Cần phân biệt chunk input, model context/cache, output latency và lookahead. Chunk quá ngắn khiến model thiếu ngữ cảnh; chunk quá dài tăng latency và memory. Overlap hoặc lookahead có thể cải thiện biên nhưng làm tăng compute.

Một số model giữ hidden state, convolution cache hoặc attention cache qua chunk. State phải được chuyển đúng giữa các chunk cùng recording và reset ở recording/session mới.

Quy tắc ghép output phụ thuộc tác vụ:
- ASR: ghép token sequences, xử lý duplicate tokens ở overlap và timestamp.
- Event detection: merge intervals và score theo thời gian.
- Classification: tổng hợp clip/segment scores bằng mean, max hoặc learned pooling.
- Speaker diarization: ghép speaker embeddings/clusters qua chunk.

Quy tắc ghép là một phần của pipeline và cần cố định khi so sánh model.

## 21. Thực hành: phân đoạn waveform và giữ đoạn cuối

Ví dụ chia waveform mono thành cửa sổ fixed length, có hop size và giữ đoạn cuối ngắn. Hàm trả cả start sample để giữ timestamp.

```python
import torch

def split_waveform(
    waveform,
    sample_rate,
    segment_seconds=4.0,
    hop_seconds=3.0,
):
    segment_size = round(segment_seconds * sample_rate)
    hop_size = round(hop_seconds * sample_rate)

    if segment_size <= 0 or hop_size <= 0:
        raise ValueError("segment/hop phải dương")
    if waveform.ndim != 1:
        raise ValueError("Yêu cầu waveform mono 1D")

    segments = []
    starts = []
    start = 0

    while start < waveform.numel():
        end = min(start + segment_size, waveform.numel())
        segments.append(waveform[start:end])
        starts.append(start)

        if end == waveform.numel():
            break
        start += hop_size

    return segments, starts


audio = torch.randn(10 * 16000 + 8000)
segments, starts = split_waveform(
    audio,
    sample_rate=16000,
    segment_seconds=4.0,
    hop_seconds=3.0,
)

print([segment.numel() for segment in segments])
print([start / 16000 for start in starts])
```

Đoạn code giữ đoạn cuối ngắn và không tạo thêm cửa sổ căn về cuối. Nếu cần mọi cửa sổ đủ segment_size, có thể pad từng segment và trả valid length riêng. Nếu cần phủ chính xác đuôi recording, hãy kiểm tra để không tạo nhiều segment gần như trùng lặp.

## 22. Thực hành: pad segment và trả lengths

```python
from torch.nn.utils.rnn import pad_sequence

def collate_segments(segments):
    lengths = torch.tensor(
        [segment.numel() for segment in segments],
        dtype=torch.long,
    )
    waveforms = pad_sequence(
        segments,
        batch_first=True,
        padding_value=0.0,
    )
    valid_mask = (
        torch.arange(waveforms.shape[1])[None, :]
        < lengths[:, None]
    )

    return waveforms, lengths, valid_mask


batch_waveforms, lengths, mask = collate_segments(segments[:3])
print(batch_waveforms.shape)
print(lengths)
print(mask.sum(dim=1))
```

mask.sum(dim=1) phải bằng lengths. Đây là invariant hữu ích để kiểm tra collate function.

## 23. Thực hành: kiểm tra spectrogram và frame lengths

```python
import torchaudio

def waveform_to_logmel(
    waveform,
    sample_rate=16000,
    n_fft=400,
    hop_length=160,
    n_mels=80,
):
    transform = torchaudio.transforms.MelSpectrogram(
        sample_rate=sample_rate,
        n_fft=n_fft,
        hop_length=hop_length,
        n_mels=n_mels,
    )
    mel = transform(waveform)
    return torch.log(mel.clamp_min(1e-6))


waveform = torch.randn(16000)
logmel = waveform_to_logmel(waveform)
print(logmel.shape)  # (n_mels, frames)
```

Nếu tính log-Mel cho từng clip trước khi collate, pad theo trục frames. Với batch waveform đã pad rồi mới tính spectrogram, cần xác định feature lengths và xử lý biên theo cùng feature extractor. Đừng giả định số frame của audio padded bằng số frame của audio thật cộng một hằng số mà chưa kiểm tra center, pad và window settings.

## 24. Thiết kế benchmark phân đoạn và batching

Một benchmark cần tách ảnh hưởng của preprocessing, segmentation, batching và model.

### 24.1. Câu hỏi thí nghiệm

- Segment length ngắn/dài ảnh hưởng task metric và latency ra sao?
- Overlap có cải thiện recall ở biên sự kiện không?
- Giữ/pad/drop đoạn cuối làm thay đổi kết quả thế nào?
- Bucketing giảm padding waste và peak memory bao nhiêu?
- Fixed batch size hay frame-budget batching ổn định hơn?
- Resampling và mono conversion ảnh hưởng chất lượng ra sao?
- Chunked inference khác full-recording inference thế nào?

### 24.2. Baseline và ablation

Có thể so sánh variable-length batch với padding ngẫu nhiên, length bucketing, dynamic batching theo tổng frame budget, fixed windows không overlap/có overlap, silence/VAD-based segments, giữ đoạn cuối ngắn so với pad/drop và waveform input so với log-Mel features.

Khi ablate một thành phần, giữ các yếu tố khác cố định. Ví dụ so overlap cần giữ tổng thời gian dữ liệu và cách merge predictions có kiểm soát.

### 24.3. Metric nên báo

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Chất lượng tác vụ | Accuracy/F1, WER/CER, event mAP/F1 | Chất lượng dự đoán |
| Biên thời gian | Boundary error, onset/offset error | Độ chính xác timestamp |
| Hiệu quả batch | Padding efficiency | Tỷ lệ frame/sample hữu ích |
| Hiệu năng | Samples/sec, audio seconds/sec, latency p50/p95 | Tốc độ |
| Bộ nhớ | Peak GPU memory | Khả năng mở rộng batch |
| Độ phủ | Tỷ lệ audio bị drop/truncate | Mức dữ liệu được sử dụng |
| Robustness | Metric theo duration/noise/channel | Khả năng chịu biến thiên |

Kiểm soát recording-level split, sample rate/channel policy, segment duration/hop, feature extractor, phần cứng, batch policy và dtype. Chọn threshold/merge rules trên validation; chỉ đánh giá test sau khi chốt pipeline.

## 25. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Audio phát nhanh/chậm bất thường | Gán nhầm sample rate sau resampling | Đọc sample rate thật và kiểm tra duration |
| Event bị mất ở cuối file | Drop remainder hoặc slicing sai | Kiểm tra segment cuối và timestamp |
| Batch có shape lỗi | Channel count hoặc feature dimension khác nhau | Chuẩn hóa channels/layout trước collate |
| Model học padding | Không dùng lengths/masks hoặc loss mask sai | Kiểm tra valid_mask và masked loss |
| Accuracy phụ thuộc batch neighbors | Padding ảnh hưởng pooling/normalization | So inference đơn lẻ và trong batch |
| CTC loss vô hạn | input_lengths sau subsampling sai hoặc target quá dài | Tính output lengths qua từng tầng |
| Frame labels lệch thời gian | Nhầm sample rate, hop length hoặc center convention | Vẽ timestamp lên spectrogram |
| RNN output sai với batch variable length | Không pack hoặc lengths sai | So sánh packed với xử lý từng sample |
| Transformer chú ý vùng pad | Mask polarity/shape sai | Kiểm tra True/False semantics của API |
| GPU memory tăng bất thường | Một batch có Lmax rất lớn | Dùng bucketing hoặc frame budget |
| Throughput thấp | Padding waste hoặc DataLoader nghẽn | Đo efficiency, I/O và worker settings |
| Train/test metric quá cao | Segment overlap rò giữa splits | Split theo recording/session trước segmenting |
| Dự đoán trùng ở vùng overlap | Chưa merge segment outputs | Dùng quy tắc timestamp/score fusion |
| Nhãn segment không nhất quán | Gán recording label cho mọi chunk | Kiểm tra event timestamp và ignore regions |

## 26. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Số mẫu theo thời lượng

Một audio dài 2,5 giây được lấy mẫu ở 16 kHz. Có bao nhiêu sample? Nếu resample lên 48 kHz, số sample xấp xỉ bao nhiêu?

<details>
<summary>Đáp án bài 1</summary>

Ở 16 kHz: 2,5 × 16.000 = 40.000 mẫu. Ở 48 kHz: 2,5 × 48.000 = 120.000 mẫu. Thời lượng giữ nguyên; phải resample waveform, không chỉ đổi metadata.

</details>

### Bài 2 — Segment và overlap

Recording dài 12 giây, segment 5 giây, hop 4 giây. Liệt kê các khoảng segment nếu giữ đoạn cuối ngắn và bắt đầu từ thời điểm 0.

<details>
<summary>Đáp án bài 2</summary>

Các segment: 0–5, 4–9 và 8–12 giây. Segment cuối dài 4 giây vì bị giới hạn bởi cuối recording. Hai cặp segment kế tiếp overlap 1 giây.

</details>

### Bài 3 — Timestamp sang sample index

Một event bắt đầu ở 0,75 giây và kết thúc ở 1,5 giây. Với sample rate 16 kHz, tính start index, end index và số mẫu.

<details>
<summary>Đáp án bài 3</summary>

Start = 0,75 × 16.000 = 12.000; end = 1,5 × 16.000 = 24.000; length = 12.000 mẫu, tương ứng 0,75 giây.

</details>

### Bài 4 — Padding mask

Ba feature sequences có lengths [6, 4, 2]. Viết số vị trí padding của batch khi right-pad về length 6. Vì sao cần mask?

<details>
<summary>Đáp án bài 4</summary>

Số padding lần lượt là 0, 2 và 4 frame. Mask giúp attention, pooling và loss bỏ qua các vị trí đệm; nếu không, kết quả có thể phụ thuộc số padding trong batch.

</details>

### Bài 5 — Padding efficiency

Batch có lengths [100, 120, 180, 200]. Tính padding efficiency theo công thức tổng lengths chia cho B nhân Lmax.

<details>
<summary>Đáp án bài 5</summary>

Tổng lengths = 600; B × Lmax = 4 × 200 = 800. Efficiency = 600/800 = 0,75, tức 75% vị trí thời gian là dữ liệu hợp lệ.

</details>

### Bài 6 — Conv subsampling

Một tầng Conv1d có L = 99, kernel = 3, stride = 2, padding = 1, dilation = 1. Tính output length.

<details>
<summary>Đáp án bài 6</summary>

Lout = floor((99 + 2 - 2 - 1)/2 + 1) = floor(98/2 + 1) = 50. Nếu có thêm tầng stride, phải áp dụng công thức tiếp trên length 50.

</details>

### Bài 7 — CTC lengths

Một audio có 1.000 feature frames và encoder giảm thời gian hai lần với stride 2, padding theo cùng quy tắc đã biết. Vì sao không truyền 1.000 làm input_lengths cho CTC?

<details>
<summary>Đáp án bài 7</summary>

CTC nhận log probabilities sau encoder, nên input_lengths phải là số output frames hợp lệ sau tất cả tầng subsampling, không phải số frame trước encoder. Dùng length sai có thể khiến CTC tính cả padding hoặc vượt output tensor.

</details>

### Bài 8 — Leakage do overlap

Các segment overlap được tạo trước rồi chia ngẫu nhiên theo segment sang train/test. Vì sao đây là leakage và cách sửa?

<details>
<summary>Đáp án bài 8</summary>

Hai segment từ cùng recording có thể chia sẻ phần waveform gần như giống nhau và xuất hiện ở cả train/test. Hãy chia theo recording/session/speaker trước, rồi mới phân đoạn từng split.

</details>

### Bài 9 — Nhãn clip-level

Một recording 30 giây có tiếng còi chỉ trong 1 giây. Nếu chia thành 10 segment 3 giây, có nên gán positive cho cả 10 segment không? Giải thích.

<details>
<summary>Đáp án bài 9</summary>

Không nên mặc định. Chỉ segment chứa tiếng còi nên positive nếu nhãn segment-level; các đoạn khác có thể negative hoặc ignore tùy quy tắc annotation. Gán nhãn recording-level cho mọi segment sẽ tạo label noise.

</details>

### Bài 10 — Thiết kế benchmark batching

Đề xuất cách so sánh random batching, length bucketing và dynamic frame-budget batching. Nêu ít nhất ba metric và các yếu tố phải giữ cố định.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Giữ recording-level split, sample rate, channel policy, feature extractor, model, optimizer và phần cứng cố định. Đo task metric như F1/WER, padding efficiency, audio seconds/sec, latency p50/p95 và peak memory. Dùng cùng tập ví dụ và số frame hữu ích; ghi batch size thay đổi, frame budget và worker settings. Chọn cấu hình bằng validation.

</details>

## 27. Checklist trước khi huấn luyện

- [ ] Đã đọc sample rate và số kênh thật từ từng file.
- [ ] Đã thống nhất target sample rate và resample waveform đúng cách.
- [ ] Đã xác định mono/stereo/multichannel policy.
- [ ] Đã xác định segment duration, hop, overlap và cách xử lý đoạn cuối.
- [ ] Đã chia train/validation/test theo recording/session trước khi tạo segment.
- [ ] Đã giữ recording_id, start/end time và valid sample count cho mỗi segment.
- [ ] Đã thống nhất feature extraction và frame-length convention.
- [ ] Đã tạo padding cùng lengths và valid masks.
- [ ] Đã kiểm tra mask polarity theo API của model.
- [ ] Đã mask pooling/loss và cập nhật lengths sau subsampling.
- [ ] Đã kiểm tra CTC input_lengths/target_lengths nếu dùng CTC.
- [ ] Đã thử length bucketing hoặc dynamic batching.
- [ ] Đã đo padding efficiency, throughput, latency và peak memory.
- [ ] Đã kiểm tra alignment của transcript/event labels sau segmentation.
- [ ] Đã lưu preprocessing config, sample rate, segment/hop và phiên bản thư viện.

## 28. Ghi nhớ cốt lõi

Âm thanh có độ dài khác nhau vì thời lượng, sample rate, số kênh và cách phân đoạn khác nhau. Trước khi batching, cần chuẩn hóa sample rate/channel policy, giữ timestamp và tạo segments theo yêu cầu tác vụ. Fixed windows đơn giản và dễ triển khai; overlap giúp giảm lỗi biên nhưng tăng số lượng segment; VAD/utterance/event segmentation giữ ranh giới có ý nghĩa hơn nhưng phụ thuộc chất lượng detector/annotation.

Padding chỉ tạo tensor cùng shape, không biến vùng đệm thành dữ liệu thật. Luôn giữ lengths và masks, mask loss/pooling đúng cách và cập nhật lengths sau convolutional subsampling. Bucketing hoặc dynamic batching giảm padding waste, nhưng phải giữ tính ngẫu nhiên và không để segment cùng recording rơi vào nhiều split.

Với **AI_DEEP_LEARNING**, một pipeline audio tốt phải bảo toàn quan hệ giữa sample rate, thời gian, segment, frame và nhãn. Hãy đánh giá cả chất lượng tác vụ lẫn boundary accuracy, padding efficiency, latency và memory trên cùng protocol; không chọn segment size hay batch policy chỉ dựa vào tốc độ.
