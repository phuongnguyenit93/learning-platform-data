# Fine-tuning mô hình âm thanh tiền huấn luyện khi dữ liệu gán nhãn ít

Trong nhiều bài toán âm thanh, thu thập waveform không quá khó nhưng gán nhãn đáng tin cậy lại tốn thời gian và chuyên môn. Một tập dữ liệu có thể chỉ có vài chục hoặc vài trăm ví dụ cho mỗi lớp, trong khi âm thanh thay đổi mạnh theo microphone, môi trường, người nói, thiết bị và cách phát âm. Huấn luyện mạng sâu từ đầu trên tập nhỏ thường dễ overfit và khó học được những đặc trưng âm học tổng quát.

**Fine-tuning (tinh chỉnh)** bắt đầu từ một mô hình đã học biểu diễn âm thanh trên tập dữ liệu lớn, sau đó điều chỉnh một phần hoặc toàn bộ tham số bằng dữ liệu của tác vụ đích. Mô hình tiền huấn luyện có thể đã học đặc trưng phổ, âm vị, nhịp điệu, người nói, sự kiện âm thanh hoặc quan hệ giữa audio và văn bản. Nhờ tái sử dụng biểu diễn này, ta có thể đạt chất lượng tốt hơn với ít nhãn hơn so với huấn luyện từ đầu.

Tuy nhiên, checkpoint lớn không tự động giải quyết dữ liệu ít. Chọn sai miền tiền huấn luyện, chia dữ liệu gây rò rỉ, learning rate quá cao, fine-tune quá nhiều tham số hoặc đánh giá trên các bản ghi gần trùng có thể tạo kết quả lạc quan giả. Bài học này trình bày cách chọn checkpoint, thiết kế freeze/unfreeze, dùng parameter-efficient fine-tuning, tăng cường dữ liệu, tối ưu và đánh giá đáng tin cậy.

Bài học thuộc chương **Mạng cho giọng nói** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Phạm vi bài này tập trung vào fine-tuning mô hình âm thanh tiền huấn luyện khi dữ liệu gán nhãn ít, với ví dụ chủ yếu cho phân loại âm thanh/giọng nói và nguyên tắc có thể mở rộng sang nhận dạng tiếng nói.

Sau bài học, người học có thể:

1. Giải thích vì sao biểu diễn âm thanh tiền huấn luyện giúp giảm nhu cầu nhãn.
2. Chọn checkpoint theo modality, mục tiêu pretraining, sample rate, ngôn ngữ và domain.
3. Thiết kế baseline frozen encoder, partial fine-tuning và full fine-tuning.
4. Áp dụng adapter/LoRA hoặc linear probing khi tài nguyên và nhãn hạn chế.
5. Xây dựng split, augmentation và sampling phù hợp với dữ liệu âm thanh ít nhãn.
6. Chọn optimizer, learning rate, regularization và early stopping để hạn chế overfitting.
7. Đánh giá theo speaker/source/domain, uncertainty và chi phí triển khai.

## 1. Vì sao dữ liệu gán nhãn âm thanh thường ít?

Một mẫu audio có thể kéo dài vài giây hoặc vài phút, nhưng nhãn đúng đôi khi cần người có chuyên môn:

- Nhận diện bệnh lý/biểu hiện trong âm thanh y sinh cần chuyên gia.
- Gán nhãn tiếng nói cần người thông thạo ngôn ngữ, phương ngữ và quy tắc phiên âm.
- Nhận diện sự kiện công nghiệp cần kỹ sư hiểu máy móc và điều kiện vận hành.
- Gán nhãn cảm xúc, giọng điệu hoặc trạng thái người nói có thể mang tính chủ quan.
- Dữ liệu nhạy cảm có thể bị hạn chế thu thập, lưu trữ hoặc chia sẻ.

Ngoài số lượng nhãn, dữ liệu còn có thể lệch phân bố:

- Nhiều mẫu từ một vài người nói hoặc một thiết bị.
- Ít mẫu cho lớp hiếm hoặc điều kiện môi trường khó.
- Train và production dùng microphone/sample rate khác nhau.
- Nhãn ở cấp clip không đủ chính xác cho từng frame/đoạn.
- Một bản ghi dài tạo ra nhiều crop gần giống nhau, nhưng không phải nhiều ví dụ độc lập.

Do đó, “10.000 clip” chưa chắc tương đương 10.000 quan sát độc lập. Cần xem số speaker, session, thiết bị, địa điểm, nguồn ghi và số positive độc lập của từng lớp.

## 2. Transfer learning cho âm thanh

Transfer learning tái sử dụng kiến thức từ một tác vụ/miền nguồn (source) cho tác vụ/miền đích (target). Với audio, mô hình nguồn thường được huấn luyện trên hàng nghìn đến hàng triệu giờ âm thanh hoặc lượng lớn clip có nhãn/metadata.

Pipeline khái quát:

~~~mermaid
flowchart TD
    A["Audio corpus lớn"] --> B["Pretraining"]
    B --> C["Checkpoint encoder / model"]
    D["Tập audio ít nhãn"] --> E["Task head + fine-tuning"]
    C --> E
    E --> F["Model cho tác vụ đích"]
    F --> G["Validation theo speaker / source"]
    G --> H["Test độc lập + triển khai"]
~~~

Mô hình đã tiền huấn luyện có thể học:

- Đặc trưng tần số, formant, harmonic và transient.
- Cấu trúc âm vị, âm tiết, từ và ngữ điệu.
- Đặc trưng speaker/channel hoặc điều kiện thu.
- Pattern sự kiện âm thanh, nhạc cụ và môi trường.
- Quan hệ giữa waveform, biểu diễn âm học và văn bản.

Fine-tuning điều chỉnh biểu diễn chung này để phục vụ nhãn đích. Nếu domain đích gần domain nguồn, một linear head hoặc vài layer fine-tune có thể đủ. Nếu domain khác xa, cần thích nghi nhiều hơn hoặc chọn checkpoint phù hợp hơn.

## 3. Các kiểu tiền huấn luyện âm thanh

### 3.1. Supervised pretraining

Mô hình học từ audio kèm nhãn, ví dụ:

- Phân loại sự kiện âm thanh.
- Nhận dạng người nói.
- Nhận dạng tiếng nói.
- Phân loại ngôn ngữ hoặc cảm xúc.

Ưu điểm là representation có thể gần với tác vụ có nhãn. Hạn chế là biểu diễn chịu ảnh hưởng taxonomy, chất lượng nhãn và domain của tập nguồn.

### 3.2. Self-supervised learning (SSL)

Self-supervised learning tạo mục tiêu từ chính dữ liệu chưa gán nhãn. Một số họ phương pháp:

- **Contrastive/context prediction:** phân biệt biểu diễn đúng với negative samples hoặc dự đoán latent targets.
- **Masked prediction:** che một phần frame/latent sequence và dự đoán nội dung bị che.
- **Clustering/quantization targets:** dự đoán pseudo-targets tạo từ clustering hoặc codebook.
- **Denoising/reconstruction:** khôi phục tín hiệu hoặc biểu diễn từ đầu vào bị nhiễu.

Các mô hình như wav2vec 2.0, HuBERT và WavLM là những ví dụ nổi bật về học biểu diễn tiếng nói bằng dữ liệu chưa gán nhãn quy mô lớn. SSL giúp tận dụng dữ liệu audio thô mà không cần transcript cho từng mẫu, nhưng không bảo đảm mọi thông tin được học đều hữu ích cho nhãn đích.

### 3.3. Audio-text contrastive learning

Một mô hình có thể học đưa audio và mô tả văn bản tương ứng vào không gian embedding chung. Biểu diễn kiểu này hữu ích cho retrieval, zero-shot classification hoặc khởi tạo mô hình đa phương thức. CLAP là ví dụ về hướng học tương phản audio-text.

Nếu nhãn đích là một chi tiết âm học rất chuyên biệt, mô hình audio-text tổng quát có thể cần fine-tune thêm. Text prompt và label description cũng ảnh hưởng mạnh tới zero-shot scores.

### 3.4. Generative hoặc sequence pretraining

Một số mô hình học dự đoán token âm thanh, tái tạo waveform/spectrogram hoặc dự đoán chuỗi token có cấu trúc. Chúng có thể phù hợp cho speech generation, enhancement hoặc codec modeling, nhưng không phải checkpoint nào cũng có encoder embedding thuận tiện cho classification.

## 4. Chọn checkpoint tiền huấn luyện

Không chọn mô hình chỉ theo số tham số hoặc danh tiếng. Hãy xét:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Modality | Checkpoint nhận waveform, spectrogram, audio tokens hay audio-text pair? |
| Tác vụ pretraining | Học speech, general audio, speaker, event, audio-text hay generation? |
| Domain | Dữ liệu nguồn có gần tiếng nói/âm thanh đích không? |
| Ngôn ngữ | Có bao phủ ngôn ngữ, giọng vùng miền và code-switching cần thiết không? |
| Sample rate | Model yêu cầu sample rate nào? Có resample được không? |
| Độ dài | Context window và cách xử lý clip dài có phù hợp không? |
| License | Có được phép dùng cho mục đích nghiên cứu/thương mại và dữ liệu nhạy cảm không? |
| Tài nguyên | Kích thước, VRAM, throughput và latency có đáp ứng không? |
| Tính sẵn có | Có processor, tokenizer, config và checkpoint tái lập được không? |

### 4.1. Một số họ mô hình tiêu biểu

| Họ mô hình | Ý tưởng/điểm mạnh | Điểm cần lưu ý khi fine-tune |
|---|---|---|
| wav2vec 2.0 | SSL trên waveform, contextual speech representations | Frontend convolution và transformer; sample rate/checkpoint config phải khớp |
| HuBERT | Masked prediction trên pseudo-label units | Hữu ích cho speech representation; cần hiểu preprocessing và model variant |
| WavLM | SSL speech representation, học nhiều điều kiện/đặc trưng tiếng nói | Chọn variant theo compute và domain |
| Whisper encoder | Encoder từ mô hình speech recognition đa ngôn ngữ | Có thể dùng embedding/audio encoder; chú ý frontend log-Mel và kiến trúc decoder gốc |
| BEATs | Self-supervised representation cho general audio events | Có thể phù hợp sound event classification; kiểm tra input feature recipe |
| CLAP | Joint audio-text embedding | Hữu ích cho zero-shot/retrieval; prompt và domain ảnh hưởng kết quả |

Tên họ mô hình không thay thế việc đọc model card/config/checkpoint cụ thể. Các biến thể cùng họ có thể khác sample rate, feature extractor, số layer, context length, mục tiêu pretraining và license.

## 5. Độ gần giữa source domain và target domain

Một checkpoint tốt thường có sự tương đồng với dữ liệu đích ở một số chiều:

- **Acoustic domain:** speech, music, environmental sound, machinery, medical audio.
- **Language/accent:** ngôn ngữ, phương ngữ, tốc độ nói, code-switching.
- **Recording channel:** microphone, codec, sampling rate, reverberation, noise.
- **Label semantics:** mục tiêu đích có liên quan đến thông tin mô hình nguồn đã học hay không.

Ví dụ:

- Nhận diện cảm xúc tiếng Việt từ lời nói: speech SSL đa ngôn ngữ có thể là điểm khởi đầu tốt hơn general environmental audio encoder.
- Phân loại tiếng máy bơm bất thường: general audio event encoder có thể phù hợp hơn speech-only model.
- Phát hiện từ khóa: speech encoder có lợi thế về âm vị, nhưng cần fine-tune theo cách phát âm, noise và thiết bị triển khai.

Domain gap không chỉ là khác ngôn ngữ. Một model speech thu trong phòng yên tĩnh có thể giảm chất lượng trên micro công nghiệp có tiếng ồn nền mạnh. Nên kiểm tra embedding distribution, validation performance và lỗi theo nhóm domain.

## 6. Phân biệt feature extractor, encoder và task head

Một mô hình audio classification thường có các thành phần:

1. **Frontend/feature extractor:** biến waveform thành latent frames hoặc spectrogram features.
2. **Encoder:** tổng hợp ngữ cảnh theo thời gian.
3. **Pooling:** biến chuỗi frame thành vector clip-level (mean, attentive pooling, CLS hoặc pooling chuyên biệt).
4. **Task head:** ánh xạ vector thành class logits hoặc output khác.

~~~mermaid
flowchart LR
    A["Waveform"] --> B["Frontend"]
    B --> C["Pretrained encoder"]
    C --> D["Frame embeddings"]
    D --> E["Pooling"]
    E --> F["Task head"]
    F --> G["Logits / prediction"]
~~~

Khi fine-tune, có thể đóng băng frontend/encoder và chỉ học pooling/head, mở một số layer trên cùng, hoặc cập nhật toàn bộ mô hình. Phải xác định rõ tham số nào được train và optimizer có chứa đúng các tham số đó.

## 7. Các chiến lược thích nghi với ít nhãn

| Chiến lược | Tham số cập nhật | Khi nên thử |
|---|---|---|
| Linear probing | Chỉ classifier trên embedding cố định | Rất ít nhãn, cần baseline nhanh |
| Frozen encoder + MLP/head | Encoder đóng băng, head linh hoạt hơn | Nhãn ít, muốn tránh phá representation |
| Partial fine-tuning | Mở một vài layer cuối | Domain đích khác nguồn ở mức vừa |
| Full fine-tuning | Cập nhật toàn bộ model | Có đủ nhãn/regularization và compute |
| Adapter/LoRA | Thêm hoặc cập nhật ít tham số | VRAM hạn chế, cần nhiều task/domain |
| Prompt/soft prompt (nếu kiến trúc hỗ trợ) | Học prompt/embedding nhỏ | Model có interface phù hợp và task có thể điều kiện hóa |

Không có chiến lược luôn tốt nhất. Thực nghiệm nên bắt đầu từ baseline ít tham số, sau đó tăng mức thích nghi khi validation cho thấy representation chưa đủ.

## 8. Linear probing: baseline cần có

Linear probing giữ encoder cố định, trích xuất embedding cho từng clip rồi huấn luyện một linear classifier. Nó trả lời câu hỏi: **representation tiền huấn luyện đã tách được các lớp đích đến mức nào nếu không thay đổi encoder?**

Quy trình:

1. Đặt encoder ở `eval()` và tắt gradient.
2. Tính embedding cho train/validation.
3. Lưu embedding hoặc cache theo phiên bản checkpoint/preprocessing.
4. Huấn luyện Logistic Regression hoặc Linear layer.
5. Chọn regularization trên validation.
6. Đánh giá test độc lập.

Ưu điểm: nhanh, ít tham số, dễ chạy nhiều seed và ít nguy cơ catastrophic forgetting. Hạn chế: không thích nghi được các layer biểu diễn nếu domain đích khác nguồn.

Linear probing là baseline quan trọng ngay cả khi mục tiêu cuối cùng là full fine-tuning. Nếu linear probe đã tốt, việc mở toàn bộ encoder có thể không cần thiết.

## 9. Frozen encoder và task head

Chiến lược tiếp theo là đóng băng pretrained encoder, nhưng huấn luyện một head có khả năng phi tuyến hoặc pooling học được. Cách này vẫn giữ phần lớn representation nguồn, trong khi head thích nghi với nhãn đích.

### 9.1. Khi nào freeze encoder?

Nên thử freeze khi:

- Số mẫu độc lập rất nhỏ.
- Checkpoint gần domain đích.
- VRAM hoặc thời gian huấn luyện hạn chế.
- Muốn giảm nguy cơ overfit và catastrophic forgetting.
- Cần trích xuất embedding dùng cho nhiều classifier khác nhau.

Freeze có thể không đủ khi nhãn phụ thuộc vào đặc trưng miền đích chưa được encoder biểu diễn tốt, chẳng hạn âm thanh máy móc đặc thù hoặc microphone rất khác nguồn.

### 9.2. Ví dụ PyTorch cho frozen encoder

Đoạn mã dưới đây minh họa một encoder đã có sẵn, trả về frame embeddings `[B,T,D]`. Tên `pretrained_encoder` là placeholder cho backbone cụ thể của dự án:

~~~python
import torch
from torch import nn

class FrozenAudioClassifier(nn.Module):
    def __init__(self, pretrained_encoder, hidden_dim, num_classes):
        super().__init__()
        self.encoder = pretrained_encoder
        for parameter in self.encoder.parameters():
            parameter.requires_grad = False

        self.head = nn.Sequential(
            nn.LayerNorm(hidden_dim),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(0.3),
            nn.Linear(hidden_dim // 2, num_classes),
        )

    def train(self, mode=True):
        super().train(mode)
        # Giữ encoder ở eval để dropout/normalization của backbone không đổi.
        self.encoder.eval()
        return self

    def forward(self, waveforms, attention_mask=None):
        with torch.no_grad():
            outputs = self.encoder(
                waveforms, attention_mask=attention_mask
            )
            frame_features = outputs.last_hidden_state  # [B, T, D]

        if attention_mask is None:
            pooled = frame_features.mean(dim=1)  # [B, D]
        else:
            # Xấp xỉ mask frame theo tỷ lệ chiều dài latent/input.
            frame_mask = torch.nn.functional.interpolate(
                attention_mask[:, None].float(),
                size=frame_features.size(1),
                mode="nearest",
            ).squeeze(1)
            weights = frame_mask.unsqueeze(-1)
            pooled = (frame_features * weights).sum(dim=1)
            pooled = pooled / weights.sum(dim=1).clamp_min(1.0)
        return self.head(pooled)
~~~

Ví dụ giả định encoder nhận `waveforms` và trả `last_hidden_state`; API thật có thể cần `input_values`, `input_features` hoặc một dictionary đầu vào khác. Nếu clip có độ dài khác nhau, phải dùng frame mask khi pooling, không lấy mean trên cả vùng padding.

Phép nội suy mask ở ví dụ là xấp xỉ để minh họa; khi dùng model cụ thể như wav2vec2, nên tạo latent-frame mask bằng hàm hỗ trợ của model hoặc tính đúng output lengths theo các convolution strides. Nếu batch gồm crop cùng độ dài và không có padding, có thể dùng mean pooling trực tiếp.

`torch.no_grad()` giảm memory cho encoder trong forward. Nếu chỉ đặt `requires_grad=False` nhưng không chuyển encoder sang eval, dropout vẫn có thể hoạt động; hành vi này đôi khi có chủ đích nhưng phải được xác định rõ.

## 10. Partial fine-tuning: mở một phần encoder

Partial fine-tuning chỉ mở một số layer, thường là các layer cuối của Transformer encoder hoặc một số block gần task head. Các layer đầu giữ đặc trưng âm học tổng quát; layer cuối thích nghi với nhãn đích.

### 10.1. Vì sao mở layer cuối?

Các layer đầu thường học pattern tương đối cục bộ như phổ, âm vị hoặc cấu trúc ngắn hạn. Các layer cao hơn có thể chứa thông tin ngữ cảnh/task-specific hơn. Đây là xu hướng thường quan sát, không phải quy luật tuyệt đối cho mọi kiến trúc.

Mở layer cuối có thể:

- Giảm số tham số cập nhật và memory so với full fine-tuning.
- Giữ lại một phần representation đã học.
- Cho phép thích nghi ở tầng gần output.
- Tạo điểm cân bằng giữa frozen encoder và full fine-tuning.

### 10.2. Ví dụ mở các layer cuối

Với một Transformer encoder có `encoder.layers` (cấu trúc cụ thể tùy model):

~~~python
def unfreeze_last_layers(encoder, num_layers_to_unfreeze):
    # Đóng băng toàn bộ trước.
    for parameter in encoder.parameters():
        parameter.requires_grad = False

    # Ví dụ giả định encoder.layers là ModuleList.
    layers = encoder.layers
    for layer in layers[-num_layers_to_unfreeze:]:
        for parameter in layer.parameters():
            parameter.requires_grad = True

    return encoder
~~~

Đây là mã khung, không phải API chung cho mọi audio model. Với wav2vec2/HuBERT hoặc encoder có feature extractor convolution riêng, cần xác định rõ phần frontend, projection, normalization và layer stack trong model thực tế. Tránh vô tình mở/đóng nhầm classifier head hoặc layer normalization.

### 10.3. Discriminative learning rates

Các phần khác nhau có thể dùng learning rate khác nhau:

- Head mới: learning rate lớn hơn.
- Layer cuối pretrained: learning rate nhỏ hơn.
- Layer đầu: learning rate rất nhỏ hoặc đóng băng.

Ví dụ:

~~~python
import torch

optimizer = torch.optim.AdamW([
    {"params": model.head.parameters(), "lr": 1e-3},
    {
        "params": model.encoder.layers[-2:].parameters(),
        "lr": 1e-5,
    },
], weight_decay=1e-2)
~~~

Mức learning rate chỉ là điểm khởi đầu; cần điều chỉnh theo batch size, optimizer, checkpoint và số lượng nhãn. Khi dùng model có parameter groups phức tạp, kiểm tra rằng mỗi tham số trainable xuất hiện đúng một lần trong optimizer.

## 11. Full fine-tuning

Full fine-tuning cập nhật toàn bộ hoặc gần như toàn bộ backbone cùng task head. Nó cho phép representation thích nghi mạnh nhất với domain/label đích, nhưng cần cẩn trọng hơn khi dữ liệu ít.

### 11.1. Khi nào full fine-tuning có ích?

- Domain đích khác đáng kể domain nguồn.
- Nhãn đích cần thông tin mà representation frozen chưa tách tốt.
- Có đủ mẫu độc lập và validation đáng tin cậy.
- Có compute để dùng learning rate nhỏ, regularization và thử nhiều seed.
- Có thể theo dõi hiệu suất theo speaker/device/domain để phát hiện overfit.

### 11.2. Rủi ro

- **Overfitting:** mô hình ghi nhớ speaker, session, noise hoặc recording setup.
- **Catastrophic forgetting:** cập nhật mạnh làm mất biểu diễn tổng quát có ích từ pretraining.
- **Representation collapse/drift:** embedding của các mẫu thay đổi mạnh và giảm khả năng tổng quát.
- **Unstable optimization:** gradient và learning rate lớn làm loss dao động hoặc diverge.

### 11.3. Nguyên tắc tối ưu

- Dùng learning rate nhỏ cho backbone pretrained.
- Dùng learning rate cao hơn cho head mới.
- Warmup ngắn nếu optimizer/model cần ổn định đầu quá trình.
- Weight decay và dropout vừa phải.
- Gradient clipping khi cần, đặc biệt với recurrent components.
- Early stopping theo validation metric đã định trước.
- Lưu checkpoint tốt nhất, không mặc định epoch cuối tốt nhất.

## 12. Parameter-efficient fine-tuning (PEFT)

PEFT điều chỉnh mô hình lớn bằng cách cập nhật một phần nhỏ tham số hoặc thêm module nhỏ. Điều này hữu ích khi GPU memory, thời gian hoặc số lượng task/domain bị giới hạn.

### 12.1. Adapter

Adapter thêm một mạng nhỏ vào giữa hoặc sau các block:

\[
h'=h+W_{\mathrm{up}}\phi(W_{\mathrm{down}}h).
\]

`W_down` giảm chiều xuống bottleneck, `W_up` chiếu trở lại chiều gốc. Backbone có thể đóng băng, chỉ adapter và task head được train.

Ưu điểm:

- Số tham số trainable nhỏ.
- Có thể lưu adapter riêng cho từng tác vụ.
- Dễ giữ checkpoint gốc bất biến.

Hạn chế là thêm compute/latency khi inference và adapter placement cần phù hợp kiến trúc.

### 12.2. LoRA

LoRA biểu diễn cập nhật trọng số bằng tích hai ma trận hạng thấp:

\[
W'=W+\Delta W,\qquad
\Delta W=\frac{\alpha}{r}BA,
\]

trong đó \(A\in\mathbb R^{r\times d_{\mathrm{in}}}\), \(B\in\mathbb R^{d_{\mathrm{out}}\times r}\), rank \(r\) nhỏ hơn nhiều so với kích thước đầy đủ. Trọng số gốc \(W\) thường được đóng băng; chỉ \(A,B\) được học.

LoRA thường được gắn vào các projection attention (Q/K/V/O) hoặc linear layers của Transformer. Với audio model, vị trí áp dụng phụ thuộc module naming và kiến trúc; không giả định mọi model có đúng tên `q_proj` hoặc `v_proj`.

### 12.3. So sánh PEFT và full fine-tuning

| Tiêu chí | Full fine-tuning | Adapter/LoRA |
|---|---|---|
| Tham số cập nhật | Phần lớn/toàn bộ backbone | Một phần nhỏ |
| Optimizer state | Lớn | Nhỏ hơn |
| Memory gradient | Cao | Thấp hơn đáng kể |
| Khả năng thích nghi | Linh hoạt | Bị giới hạn bởi vị trí/rank/module |
| Lưu model cho từng task | Có thể phải lưu toàn bộ weights | Có thể lưu adapter riêng |
| Inference overhead | Không nhất thiết thêm module | Có thể thêm overhead; LoRA có thể merge tùy triển khai |

PEFT không bảo đảm tốt hơn khi dữ liệu ít. Nó là một lựa chọn tiết kiệm tham số; vẫn cần chọn rank, target modules, regularization và validation.

## 13. Chọn chiến lược fine-tuning theo lượng nhãn

Không có ngưỡng số mẫu phổ quát, vì “ít” phụ thuộc độ phức tạp tác vụ, số lớp, speaker diversity và domain gap. Bảng sau là hướng dẫn khởi đầu:

| Tình huống | Chiến lược nên thử trước | Sau đó thử |
|---|---|---|
| Rất ít mẫu độc lập, checkpoint gần domain | Linear probing | Frozen encoder + regularized head |
| Ít mẫu, domain khác vừa phải | Frozen encoder hoặc LoRA | Partial fine-tuning |
| Nhãn đủ đa dạng, domain gap lớn | Partial fine-tuning | Full fine-tuning với LR nhỏ |
| Nhiều task cùng backbone, VRAM hạn chế | Adapter/LoRA | Adapter riêng hoặc shared backbone |
| Có nhiều audio thô nhưng ít transcript/labels | SSL/pretraining tiếp trên audio miền đích | Fine-tuning supervised |
| Nhãn cực hiếm | Metric/contrastive learning hoặc sampling phù hợp | Few-shot/prototype và human review |

Điều quan trọng là chạy cùng split và cùng metric cho các chiến lược. Nếu thay đổi split, augmentation và backbone đồng thời, khó xác định yếu tố nào tạo ra cải thiện.

## 14. Chuẩn bị dữ liệu ít nhãn

### 14.1. Metadata cần lưu

Mỗi recording nên có metadata đủ để kiểm soát split và phân tích:

| Trường | Mục đích |
|---|---|
| `recording_id` | Định danh bản ghi |
| `speaker_id` | Nhận diện người nói nếu có |
| `session_id` | Nhóm phiên thu |
| `source_id` | Thiết bị, địa điểm, dataset hoặc nguồn |
| `timestamp` | Thời điểm ghi, nếu có |
| `sample_rate` | Tần số lấy mẫu |
| `channels` | Mono/stereo/multi-channel |
| `duration` | Thời lượng |
| `label` | Nhãn clip/frame/sequence |
| `annotation_status` | Đã xác minh, không chắc chắn, cần review |

Không dùng speaker ID làm input classifier nếu mục tiêu là nhận diện trạng thái/ý định độc lập với người nói, trừ khi đó là đặc trưng được phép theo thiết kế và chính sách dữ liệu.

### 14.2. Chia train/validation/test theo nhóm

Nếu cùng một người nói xuất hiện trong cả train và test, mô hình có thể nhận ra speaker thay vì học đặc trưng mục tiêu. Tương tự, các crop từ cùng một recording không nên phân tán ngẫu nhiên qua nhiều split.

Các lựa chọn:

- **Speaker-independent split:** speaker ở test không xuất hiện trong train.
- **Session-independent split:** session thu ở test tách khỏi train.
- **Device/site split:** kiểm tra khả năng tổng quát hóa sang thiết bị/địa điểm mới.
- **Temporal split:** test ở giai đoạn thời gian sau.

Chọn split theo câu hỏi triển khai. Nếu sản phẩm sẽ phục vụ người nói hoàn toàn mới, speaker-independent test quan trọng. Nếu sản phẩm cá nhân hóa cho speaker đã biết, cần đánh giá riêng tình huống đó thay vì dùng một split duy nhất.

### 14.3. Kiểm tra trùng lặp và rò rỉ

- Hash waveform sau decode/resample để tìm bản sao chính xác.
- So sánh metadata để tìm crop từ cùng recording.
- Dùng audio fingerprint/embedding similarity để sàng lọc bản ghi gần giống.
- Kiểm tra các đoạn im lặng, background noise hoặc prompt đọc giống hệt nhau.
- Audit thủ công các cặp train-test similarity cao.

Nếu nhiều clip từ cùng một nguồn chứa nền âm thanh giống nhau, random split có thể làm test quá dễ. Cần báo rõ đơn vị độc lập thực sự.

## 15. Chất lượng và độ tin cậy của nhãn

Với dữ liệu ít, mỗi nhãn sai có ảnh hưởng lớn. Cần phân biệt:

- **Positive/negative đã xác minh:** nhãn đã được kiểm tra.
- **Uncertain:** người gán nhãn không chắc.
- **Unknown/unlabeled:** chưa có thông tin.
- **Out of scope:** mẫu không thuộc taxonomy hiện tại.

Không tự động biến uncertain/unknown thành negative. Có thể loại khỏi supervised loss, dùng soft labels nếu có xác suất đồng thuận đáng tin, hoặc chuyển human review.

### 15.1. Inter-annotator agreement

Nếu có nhiều annotator, đo mức độ đồng thuận bằng Cohen's kappa (hai người, nhãn categorical), Fleiss' kappa (nhiều người) hoặc Krippendorff's alpha theo loại dữ liệu. Với nhãn liên tục hoặc temporal boundaries, dùng metric phù hợp như tolerance-based agreement/IoU.

Agreement thấp có thể phản ánh taxonomy mơ hồ hoặc tín hiệu âm học khó phân biệt, không nhất thiết chỉ do annotator yếu. Cần adjudication và cập nhật guideline trước khi tăng model size.

### 15.2. Clip label và frame label

Một clip 10 giây có thể chứa sự kiện chỉ kéo dài 0,5 giây. Nếu gán nhãn clip-level “có sự kiện”, không thể mặc định toàn bộ frame đều positive. Khi train frame-level detector, cần timestamp/boundary hoặc weakly supervised objective phù hợp.

## 16. Chuẩn hóa waveform và frontend

Pretrained audio model thường yêu cầu quy trình đầu vào cụ thể:

- Sample rate đích.
- Số channel và cách downmix.
- Peak/RMS normalization hoặc không normalization.
- Cách crop/pad.
- Feature extractor (raw waveform, log-Mel, spectrogram).
- Window/hop, FFT size, Mel bins và frequency range nếu dùng spectrogram.

Phải giữ preprocessing giống model card/checkpoint. Đổi sample rate chỉ bằng cách sửa metadata là sai; cần resample waveform bằng bộ lọc phù hợp.

### 16.1. Chuẩn hóa theo clip và chuẩn hóa theo corpus

- **Per-clip normalization:** chuẩn hóa từng recording, có thể giảm khác biệt gain nhưng làm mất thông tin loudness tương đối.
- **Corpus normalization:** dùng mean/std tính từ train set, giữ thống kê nhất quán giữa mẫu.
- **Không normalization:** phù hợp nếu checkpoint đã được huấn luyện với scale đầu vào cố định và processor xử lý đúng.

Không tính mean/std trên toàn bộ train+validation+test. Không áp dụng peak normalization tùy tiện nếu loudness là tín hiệu quan trọng cho nhãn.

## 17. Data augmentation cho audio ít nhãn

Augmentation tạo biến thể từ mẫu train nhằm tăng độ đa dạng quan sát được. Với audio, augmentation nên mô phỏng biến thiên có thể gặp trong triển khai mà vẫn giữ nhãn đúng.

### 17.1. Augmentation waveform

- **Additive noise:** thêm noise nền với SNR được kiểm soát.
- **Room impulse response (RIR):** mô phỏng reverberation/phòng thu.
- **Gain perturbation:** thay đổi gain trong giới hạn thực tế.
- **Time shift/crop:** dịch đoạn âm thanh hoặc chọn crop khác.
- **Speed perturbation:** thay đổi tốc độ nhẹ, có thể làm thay đổi pitch tùy cách triển khai.
- **Band-pass/equalization:** mô phỏng đáp tuyến microphone/kênh truyền.
- **Codec/compression artifacts:** mô phỏng điều kiện truyền/lưu trữ nếu có trong production.

### 17.2. Augmentation trên spectrogram

- Time masking và frequency masking (SpecAugment).
- Frequency/time dropout.
- Random gain hoặc dynamic range perturbation trên magnitude/log-Mel.
- Mixup trên feature tensors nếu semantics và labels cho phép.

### 17.3. Giữ nguyên nhãn

Không phải augmentation nào cũng an toàn:

- Pitch shift có thể đổi giới tính cảm nhận/đặc trưng speaker hoặc làm thay đổi nhãn liên quan cao độ.
- Speed perturbation có thể đổi nhịp, duration hoặc trạng thái cần phát hiện.
- Noise quá mạnh có thể che mất sự kiện nhỏ.
- Reverb có thể biến dạng transient hoặc ranh giới sự kiện.
- Time crop có thể cắt mất phần mang bằng chứng của nhãn.

Với frame-level/temporal labels, mọi time shift, crop, stretch phải biến đổi timestamp tương ứng. Với clip-level labels, crop một phần không chứa sự kiện có thể làm nhãn của crop sai; có thể dùng crop có điều kiện hoặc weak-label policy.

### 17.4. Mixup

Mixup trộn hai ví dụ:

\[
\tilde x=\lambda x_i+(1-\lambda)x_j,
\]

\[
\tilde y=\lambda y_i+(1-\lambda)y_j,
\qquad \lambda\sim\operatorname{Beta}(\alpha,\alpha).
\]

Với single-label classification, \(\tilde y\) là soft target; cần loss hỗ trợ soft labels (ví dụ cross entropy với probability targets) hoặc kết hợp hai CE loss có trọng số. Với multi-label, có thể trộn vector target nếu semantics cho phép. Mixup không phù hợp tự động cho mọi tác vụ như speaker identity hoặc sự kiện có quan hệ thời gian phức tạp.

### 17.5. Augmentation phải thực hiện sau split

Chia recording gốc vào train/validation/test trước. Chỉ augment train; validation/test giữ dữ liệu thật đại diện cho deployment. Nếu tạo noise/reverb variants trước rồi chia ngẫu nhiên, bản gốc và biến thể có thể lọt vào các split khác nhau, tạo leakage.

## 18. Class imbalance và sampling

Dữ liệu ít thường đi cùng class imbalance. Ví dụ 90% clip là “normal”, 10% là “anomaly”. Accuracy 90% có thể đạt được bằng cách luôn dự đoán normal nhưng không phát hiện anomaly.

Các cách xử lý:

- **Class-weighted loss:** tăng trọng số lỗi ở lớp hiếm.
- **Weighted sampler:** tăng xác suất lấy mẫu lớp hiếm trong train.
- **Balanced batches:** xây batch có tỷ lệ lớp gần cân bằng.
- **Focal loss:** giảm ảnh hưởng ví dụ dễ, tập trung vào ví dụ khó.
- **Threshold tuning:** điều chỉnh decision threshold theo precision/recall/cost.
- **Thu thập thêm dữ liệu:** ưu tiên mẫu hiếm, đa dạng speaker/device/domain.

Không cân bằng validation/test bằng oversampling. Tập đánh giá cần phản ánh prevalence deployment hoặc có báo cáo thêm metric theo prevalence mục tiêu.

### 18.1. Class weights

Một khởi tạo thường dùng cho \(K\) lớp:

\[
w_k=\frac{N}{K\,N_k},
\]

trong đó \(N_k\) là số mẫu train của lớp \(k\). Có thể chuẩn hóa trọng số để trung bình gần 1. Nếu \(N_k=0\), lớp đó không có ví dụ train; không thể giải quyết bằng công thức weighting, cần dữ liệu hoặc chính sách riêng.

### 18.2. Weighted sampling

Weighted sampler thay đổi phân phối mẫu mà optimizer nhìn thấy. Nếu vừa oversample lớp hiếm vừa tăng class weight mạnh, hai hiệu ứng có thể cộng dồn quá mức và làm false positives tăng. Thử từng biện pháp riêng trước khi kết hợp.

Với nhiều crop từ cùng một recording, sampler nên cân nhắc nhóm recording/speaker để tránh một bản ghi hiếm xuất hiện quá nhiều lần và tạo batch gần như trùng lặp.

## 19. Optimizer và learning-rate schedule

Fine-tuning pretrained encoder thường nhạy với learning rate. Learning rate quá cao có thể phá representation đã học; quá thấp có thể không thích nghi được với domain đích.

Các nguyên tắc:

- Head mới thường dùng learning rate lớn hơn backbone.
- Backbone pretrained thường dùng learning rate nhỏ.
- Dùng AdamW hoặc optimizer phù hợp với model family.
- Warmup trong một phần đầu training nếu cần ổn định.
- Linear/cosine decay hoặc schedule khác theo tổng steps.
- Weight decay áp dụng có chọn lọc; thường loại bias/LayerNorm parameters theo recipe.
- Clip gradient norm nếu gradient spikes hoặc model family cần.

### 19.1. Ví dụ learning-rate groups

~~~python
import torch

optimizer = torch.optim.AdamW([
    {
        "params": model.base_model.parameters(),
        "lr": 1e-5,
    },
    {
        "params": model.classifier.parameters(),
        "lr": 1e-4,
    },
], weight_decay=0.01)
~~~

Đây là ví dụ theo model có `base_model` và `classifier` như một số Hugging Face task models. Tên thuộc tính khác nhau theo kiến trúc; cần kiểm tra `named_parameters()` và bảo đảm không có tham số trainable bị bỏ sót hoặc đưa vào optimizer hai lần.

### 19.2. Layer-wise learning-rate decay

Có thể giảm learning rate dần về phía layer đầu:

\[
\eta_\ell=\eta_{\mathrm{top}}\cdot\gamma^{(L-\ell)},
\qquad 0<\gamma<1,
\]

trong đó \(\ell\) là layer index và \(L\) là layer cuối. Layer đầu cập nhật ít hơn; layer cuối gần task head cập nhật nhiều hơn. Đây là một kỹ thuật cần ablation, không phải mặc định bắt buộc.

### 19.3. Warmup

Warmup tăng learning rate từ thấp lên giá trị đích trong một số bước đầu:

\[
\eta_t=\eta_{\max}\frac{t}{T_{\mathrm{warmup}}},
\qquad t\le T_{\mathrm{warmup}}.
\]

Warmup có thể hữu ích khi fine-tune mô hình lớn hoặc batch nhỏ. Nếu tổng số steps rất ít, warmup quá dài khiến phần lớn training chạy ở learning rate thấp; cần chọn tỷ lệ theo số bước thực tế.

## 20. Regularization và chống catastrophic forgetting

### 20.1. Weight decay

Weight decay hạn chế độ lớn trọng số và có thể giảm overfitting. AdamW tách weight decay khỏi adaptive gradient update. Cần chú ý bias và normalization parameters thường được loại khỏi weight decay theo recipe.

### 20.2. Dropout

Dropout ở task head hoặc một số layer có thể giảm overfit. Dropout quá cao ở head mới có thể làm mô hình khó học khi dữ liệu rất ít. Không nên thêm nhiều dropout vào backbone pretrained mà không kiểm tra ảnh hưởng.

### 20.3. Early stopping

Theo dõi validation metric phù hợp (macro-F1, AUROC, EER, WER hoặc metric tác vụ) và dừng khi không cải thiện sau một số lần đánh giá. Lưu checkpoint tốt nhất theo quy tắc đã định trước.

### 20.4. Discriminative fine-tuning

Giữ learning rate thấp ở layer đầu, cao hơn ở layer cuối và head. Cách này giảm thay đổi biểu diễn tổng quát trong khi cho phép thích nghi ở phần gần output.

### 20.5. L2-SP hoặc regularization về checkpoint gốc

Một cách giữ trọng số gần checkpoint pretrained là phạt độ lệch:

\[
\mathcal L_{\mathrm{total}}
=\mathcal L_{\mathrm{task}}
+\lambda\|\theta-\theta_0\|_2^2,
\]

trong đó \(\theta_0\) là trọng số pretrained. Đây là một dạng regularization về nghiệm nguồn; cần cân bằng \(\lambda\) để không cản trở thích nghi cần thiết.

Trong thực tế, penalty L2-SP thường áp dụng lên các tham số pretrained tương ứng; không phạt head mới khởi tạo như thể nó có trọng số nguồn hợp lệ.

## 21. Huấn luyện theo nhiều giai đoạn

Một quy trình thực tế có thể gồm:

1. **Stage A — Linear probe:** freeze encoder, train head.
2. **Stage B — Partial unfreeze:** mở một vài layer cuối với learning rate thấp.
3. **Stage C — Full/PEFT fine-tune:** chỉ thử nếu validation cho thấy cần thêm khả năng thích nghi.
4. **Stage D — Calibration/threshold selection:** dùng validation hoặc calibration split tách biệt.
5. **Stage E — Final evaluation:** chạy test đúng một lần sau khi khóa pipeline.

Không bắt buộc chạy tất cả stage. Nếu linear probe đã đạt yêu cầu và ổn định, có thể giữ mô hình đơn giản hơn. Nếu mở thêm layer làm validation tốt hơn nhưng speaker-independent test xấu đi, có thể mô hình đã học đặc trưng riêng của speaker/train sources.

## 22. Ví dụ fine-tuning Wav2Vec2 cho phân loại audio

Ví dụ sau minh họa một workflow với Hugging Face Transformers:

- Dùng `facebook/wav2vec2-base` làm pretrained checkpoint.
- Tạo classification head mới với số lớp đích.
- Dùng feature extractor đi kèm checkpoint.
- Chuẩn hóa mọi waveform về mono 16 kHz và crop/pad cùng thời lượng.
- Huấn luyện bằng CrossEntropy cho single-label classification.

Tên checkpoint chỉ là ví dụ; cần kiểm tra model card, license và compatibility của phiên bản thư viện đang dùng trước khi triển khai.

### 22.1. Tạo model và feature extractor

~~~python
import torch
from transformers import (
    AutoFeatureExtractor,
    AutoModelForAudioClassification,
)

checkpoint_name = "facebook/wav2vec2-base"
num_classes = 4
sample_rate = 16_000
clip_seconds = 5
max_samples = sample_rate * clip_seconds

feature_extractor = AutoFeatureExtractor.from_pretrained(
    checkpoint_name
)
model = AutoModelForAudioClassification.from_pretrained(
    checkpoint_name,
    num_labels=num_classes,
    ignore_mismatched_sizes=True,
)

model.config.id2label = {
    0: "class_a",
    1: "class_b",
    2: "class_c",
    3: "class_d",
}
model.config.label2id = {
    name: index
    for index, name in model.config.id2label.items()
}
model.config.problem_type = "single_label_classification"
~~~

Thông báo một số weights của classification head được khởi tạo mới là bình thường khi chuyển checkpoint backbone sang số lớp đích khác. Không được bỏ qua cảnh báo về backbone weights bị thiếu ngoài dự kiến; cần kiểm tra log loading để bảo đảm encoder thật sự được nạp từ checkpoint.

### 22.2. Chuẩn bị batch waveform

Giả sử `audio_arrays` là danh sách waveform mono đã resample về 16 kHz, mỗi phần tử là mảng số thực:

~~~python
import torch

def make_batch(audio_arrays, labels, feature_extractor):
    encoded = feature_extractor(
        audio_arrays,
        sampling_rate=16_000,
        padding="max_length",
        max_length=max_samples,
        truncation=True,
        return_tensors="pt",
    )
    encoded["labels"] = torch.tensor(labels, dtype=torch.long)
    return encoded
~~~

Fixed-length crop/pad giúp các waveform trong batch có cùng số mẫu. Cần xác định crop policy có giữ đủ bằng chứng của nhãn hay không; với sự kiện hiếm trong clip dài, random crop có thể thường xuyên cắt mất sự kiện. Với checkpoint/feature extractor yêu cầu attention mask hoặc có cách padding khác, hãy tuân theo model card và cấu hình tương ứng.

### 22.3. Full fine-tuning

~~~python
import torch
from torch.optim import AdamW

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
model.to(device)

optimizer = AdamW(
    model.parameters(),
    lr=1e-5,
    weight_decay=0.01,
)

def train_step(batch):
    model.train()
    batch = {
        key: value.to(device)
        for key, value in batch.items()
    }

    outputs = model(**batch)
    loss = outputs.loss

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_norm=1.0
    )
    optimizer.step()
    return float(loss.detach())
~~~

Đây là một train step tối giản, chưa bao gồm scheduler, mixed precision, gradient accumulation, checkpointing và validation. `lr=1e-5` chỉ là điểm bắt đầu; nên thử vài learning rates nhỏ quanh giá trị này với validation độc lập. Khi batch có `attention_mask`, feature extractor phải tạo mask đúng quy ước của model.

### 22.4. Frozen backbone

Một baseline khác là đóng băng base model và chỉ học projection/classifier head:

~~~python
for parameter in model.base_model.parameters():
    parameter.requires_grad = False

trainable_parameters = [
    parameter
    for parameter in model.parameters()
    if parameter.requires_grad
]
model.base_model.eval()  # Giữ dropout của backbone tắt khi chỉ train head.
optimizer = AdamW(
    trainable_parameters,
    lr=1e-3,
    weight_decay=0.01,
)
~~~

`base_model` là thuộc tính của một số Transformers `PreTrainedModel`; kiểm tra model class cụ thể. Nếu model không expose thuộc tính này, xác định backbone bằng `named_parameters()` thay vì đoán tên. Khi freeze, kiểm tra trainable parameter count và xác nhận classifier head vẫn được cập nhật.

Trong training loop của baseline frozen, sau mỗi lần gọi `model.train()` cần gọi lại `model.base_model.eval()` vì `model.train()` đệ quy bật train mode cho mọi module con. Một cách khác là bọc model trong module có override `train()` như ví dụ frozen encoder ở mục 9.

### 22.5. Multi-label classification

Nếu mỗi clip có thể mang nhiều nhãn, target cần là multi-hot float `[B,K]` và model phải dùng BCEWithLogits:

~~~python
model.config.problem_type = "multi_label_classification"

labels = torch.tensor([
    [1., 0., 1., 0.],
    [0., 1., 0., 0.],
], dtype=torch.float32)

outputs = model(
    input_values=input_values,
    labels=labels,
)
loss = outputs.loss
~~~

Đoạn này giả định task model hỗ trợ `problem_type="multi_label_classification"` và forward tính BCEWithLogitsLoss. Nếu dùng custom model/head, tự định nghĩa loss tương ứng. Không truyền class index `[B]` cho multi-label hoặc multi-hot `[B,K]` cho single-label CE.

## 23. Mixed precision và gradient accumulation

Khi fine-tune audio encoder lớn, GPU memory có thể giới hạn batch size. Hai kỹ thuật phổ biến:

- **Mixed precision:** dùng FP16/BF16 để giảm memory và tăng throughput trên phần cứng hỗ trợ.
- **Gradient accumulation:** chia batch logic lớn thành nhiều micro-batches, tích lũy gradient rồi mới optimizer step.

Ví dụ khung với CUDA FP16:

~~~python
import torch

scaler = torch.amp.GradScaler("cuda")
accumulation_steps = 4
optimizer.zero_grad(set_to_none=True)

for step, batch in enumerate(train_loader):
    batch = {
        key: value.to(device)
        for key, value in batch.items()
    }

    with torch.autocast(
        device_type="cuda",
        dtype=torch.float16,
    ):
        outputs = model(**batch)
    group_start = (step // accumulation_steps) * accumulation_steps
    group_size = min(
        accumulation_steps,
        len(train_loader) - group_start,
    )
    loss = outputs.loss / group_size

    scaler.scale(loss).backward()

    should_step = (
        (step + 1) % accumulation_steps == 0
        or (step + 1) == len(train_loader)
    )
    if should_step:
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(
            model.parameters(), max_norm=1.0
        )
        scaler.step(optimizer)
        scaler.update()
        optimizer.zero_grad(set_to_none=True)
~~~

Ví dụ giả định CUDA và PyTorch version có API `torch.amp` tương ứng. BF16 thường không cần GradScaler trên phần cứng hỗ trợ. Với gradient accumulation, loss được chia cho số micro-batches trong nhóm hiện tại; đoạn mã tính riêng nhóm cuối nếu số batch không chia hết cho `accumulation_steps`.

Gradient accumulation tăng effective batch size về mặt gradient, nhưng không hoàn toàn tương đương một batch lớn trong mọi trường hợp (ví dụ BatchNorm, stochastic layers, batch-dependent operations).

## 24. LoRA cho audio Transformer

Nếu encoder dựa trên Transformer và các projection layer có tên/kiểu được PEFT hỗ trợ, có thể áp dụng LoRA. Ví dụ dưới đây minh họa cách cấu hình; `target_modules` phải được xác định từ model thực tế:

~~~python
from peft import LoraConfig, TaskType, get_peft_model

lora_config = LoraConfig(
    task_type=TaskType.FEATURE_EXTRACTION,
    r=8,
    lora_alpha=16,
    lora_dropout=0.1,
    target_modules=["q_proj", "v_proj"],
    modules_to_save=["projector", "classifier"],
)

model = get_peft_model(model, lora_config)
model.print_trainable_parameters()
~~~

Không phải mọi audio Transformer đều đặt tên attention projection là `q_proj`/`v_proj`; một số dùng `q_proj`, `k_proj`, `v_proj`, `out_proj`, `qkv`, hoặc custom modules. Hãy in tên module:

~~~python
import torch

for name, module in model.named_modules():
    if isinstance(module, torch.nn.Linear):
        print(name)
~~~

Sau đó chọn target modules và `modules_to_save` đúng với kiến trúc. Trong ví dụ Wav2Vec2 sequence classification, `projector` và `classifier` là các tên thường gặp; model khác có thể đặt tên khác hoặc không có projector. Nếu LoRA được gắn vào model đã có classification head, kiểm tra head vẫn trainable. Một số PEFT version có task type/target handling khác nhau; đọc docs đúng version và kiểm tra trainable parameter count.

## 25. Early stopping và checkpoint selection

Với ít nhãn, training loss thường tiếp tục giảm trong khi validation metric bắt đầu giảm. Không nên chọn epoch cuối theo mặc định.

Một quy trình:

1. Chọn metric chính trước khi train (ví dụ macro-F1 hoặc AUROC).
2. Đánh giá validation sau mỗi epoch hoặc số steps cố định.
3. Lưu checkpoint khi metric cải thiện.
4. Dừng sau `patience` lần đánh giá không cải thiện.
5. Giữ optimizer/scheduler state nếu cần resume.
6. Không dùng test để chọn epoch, threshold hoặc hyperparameters.

Nếu validation set rất nhỏ, metric có thể dao động mạnh. Dùng repeated group splits hoặc cross-validation ở train/validation để ước lượng độ ổn định, nhưng vẫn giữ test cuối độc lập.

## 26. Đánh giá khi dữ liệu ít

Một tập test nhỏ tạo ra độ bất định lớn. Nếu chỉ có 10 mẫu positive, một dự đoán sai làm recall thay đổi 10 điểm phần trăm. Vì vậy, cần báo support và khoảng bất định, không chỉ một con số.

### 26.1. Metric cho audio classification

Tùy tác vụ, có thể báo:

- Accuracy: tỷ lệ dự đoán đúng tổng thể, dễ hiểu nhưng nhạy với imbalance.
- Balanced accuracy: trung bình recall theo lớp.
- Macro-F1: mỗi lớp có trọng số như nhau.
- Per-class precision/recall/F1: cho thấy lớp hiếm.
- AUROC: khả năng xếp hạng positive cao hơn negative trên nhiều threshold.
- AUPRC: hữu ích khi positive hiếm; baseline phụ thuộc prevalence.
- Confusion matrix: cho biết lớp nào bị nhầm với lớp nào.

Nếu sản phẩm phát hiện sự kiện hiếm, AUPRC, recall tại mức false alarm cho phép và false alarms/hour có thể hữu ích hơn accuracy.

### 26.2. Metric cho các tác vụ tiếng nói khác

| Tác vụ | Metric thường gặp | Lưu ý |
|---|---|---|
| Speech recognition (ASR) | WER, CER | Quy tắc normalize transcript ảnh hưởng metric |
| Speaker verification | EER, minDCF, ROC/DET | Cần protocol speaker-disjoint và trial list rõ |
| Speaker identification | Accuracy, macro-F1 | Kiểm tra speaker leakage |
| Keyword spotting | Recall, false alarms/hour, latency | Threshold và streaming protocol quan trọng |
| Sound event detection | Event-based F1, segment-based F1, mAP | Định nghĩa temporal tolerance/segment rõ |
| Emotion classification | Macro-F1, balanced accuracy, per-speaker analysis | Nhãn chủ quan, speaker bias dễ xuất hiện |

Không dùng WER để đánh giá audio classification hoặc macro-F1 để thay thế đầy đủ protocol ASR. Metric phải phản ánh đầu ra thực tế của tác vụ.

### 26.3. Confidence interval và bootstrap

Với test nhỏ, có thể bootstrap theo **đơn vị độc lập** (speaker, recording, session), không chỉ lấy mẫu từng crop nếu crop cùng recording tương quan:

1. Lấy mẫu có hoàn lại các nhóm độc lập.
2. Tính metric trên mỗi bootstrap sample.
3. Lấy percentile (ví dụ 2.5% và 97.5%) làm khoảng bất định.

Khoảng này mô tả biến thiên do mẫu test, không thay thế đánh giá domain shift. Nếu test có quá ít speaker hoặc nhóm, khoảng ước lượng vẫn không đáng tin.

## 27. Threshold, calibration và chi phí lỗi

Classifier thường tạo logits/probabilities; quyết định cuối phụ thuộc threshold. Với binary classification:

\[
\hat y=\mathbb 1[p(y=1\mid x)\ge\tau].
\]

Threshold 0.5 không mặc định tối ưu. Trong phát hiện bất thường, false negative có thể rất đắt; trong hệ thống cảnh báo, false positives quá nhiều có thể làm người dùng bỏ qua cảnh báo.

### 27.1. Chọn threshold trên validation

- Chọn threshold tối đa F1 hoặc balanced accuracy.
- Chọn threshold đạt recall tối thiểu trong khi precision cao nhất.
- Chọn threshold theo false alarms/hour.
- Tối ưu expected cost dựa trên chi phí false positive/false negative.

Sau khi chọn, khóa threshold trước test. Nếu validation nhỏ, threshold có thể overfit; cân nhắc threshold chung, smoothing hoặc human review.

### 27.2. Calibration

Một model có thể xếp hạng tốt nhưng xác suất không phản ánh tần suất đúng thực tế. Có thể kiểm tra reliability diagram, Expected Calibration Error (ECE) hoặc Brier score:

\[
\operatorname{Brier}=
\frac1N\sum_{i=1}^{N}(p_i-y_i)^2.
\]

Các cách calibration gồm temperature scaling, Platt scaling hoặc isotonic regression. Fit calibrator trên validation/calibration split riêng, không dùng test cuối. Với ít mẫu, isotonic có thể overfit; temperature scaling thường ít tham số hơn.

## 28. Semi-supervised learning và tận dụng audio chưa gán nhãn

Nếu có nhiều audio thô nhưng ít nhãn, có thể bổ sung dữ liệu chưa gán nhãn theo một số hướng:

### 28.1. Continued self-supervised pretraining

Tiếp tục SSL trên audio miền đích có thể giúp encoder thích nghi với microphone, noise, ngôn ngữ hoặc acoustic patterns đặc thù. Tuy nhiên:

- Dữ liệu chưa nhãn phải được kiểm tra chất lượng và quyền sử dụng.
- Cần giữ validation/test tách biệt với dữ liệu dùng continued pretraining nếu mục tiêu đánh giá là generalization tới nguồn mới.
- Continued pretraining có thể gây forgetting nếu dữ liệu miền đích hẹp; có thể trộn một phần dữ liệu nguồn hoặc dùng learning rate nhỏ.
- Không dùng test audio để điều chỉnh model nếu test được giữ độc lập cho đánh giá cuối.

### 28.2. Pseudo-labeling

Một model teacher dự đoán nhãn cho dữ liệu chưa gán nhãn. Chỉ chọn dự đoán đủ tin cậy, sau đó huấn luyện student hoặc fine-tune lại model:

~~~mermaid
flowchart TD
    A["Audio chưa gán nhãn"] --> B["Teacher đã fine-tune"]
    B --> C["Pseudo-label + confidence"]
    C --> D{"Qua ngưỡng tin cậy?"}
    D -->|"Có"| E["Tập pseudo-labeled"]
    D -->|"Không"| F["Chưa dùng / human review"]
    E --> G["Train student hoặc fine-tune"]
    G --> H["Đánh giá trên test có nhãn độc lập"]
~~~

Rủi ro: teacher sai có thể tự củng cố lỗi; threshold cao có thể chỉ giữ lớp dễ/phổ biến; threshold thấp thêm nhiễu nhãn. Cần theo dõi số pseudo-label theo lớp, precision trên một tập audit có nhãn và độ đa dạng nguồn.

### 28.3. Consistency regularization

Hai phiên bản augmentation của cùng audio được yêu cầu tạo dự đoán nhất quán. Ý tưởng này giả định augmentation giữ nhãn. Nếu augmentation làm thay đổi nội dung/nhãn, consistency loss có thể ép mô hình học sai.

## 29. Active learning: chọn mẫu nào để gán nhãn tiếp?

Khi ngân sách annotation hạn chế, không nhất thiết gán nhãn ngẫu nhiên. Active learning chọn các mẫu có giá trị thông tin cao:

- **Uncertainty sampling:** entropy cao hoặc margin nhỏ giữa hai lớp đầu.
- **Diversity sampling:** chọn embedding đại diện nhiều cụm/điều kiện thu khác nhau.
- **Query-by-committee:** chọn mẫu mà nhiều model bất đồng.
- **Rare-event mining:** ưu tiên mẫu có khả năng chứa sự kiện hiếm.
- **Human-in-the-loop:** chuyên gia xác minh các trường hợp ranh giới hoặc nguy cơ cao.

Không chỉ chọn các mẫu khó. Nếu chỉ gán nhãn uncertainty cao, dữ liệu mới có thể tập trung vào vùng nhiễu/ngoại lệ; cần kết hợp diversity và sampling đại diện. Đánh giá active learning bằng learning curve: metric theo số lượng nhãn được cấp.

## 30. Few-shot và metric learning

Trong một số tác vụ, số lớp có thể thay đổi hoặc mỗi lớp chỉ có rất ít ví dụ. Khi đó, metric learning/prototype-based classification có thể là hướng thử:

1. Encoder biến audio thành embedding \(z=f_\theta(x)\).
2. Tạo prototype cho lớp \(k\) bằng trung bình embedding support examples:

\[
c_k=\frac{1}{|S_k|}\sum_{x_i\in S_k}f_\theta(x_i).
\]

3. Dự đoán query bằng khoảng cách đến prototype:

\[
\hat y=\arg\min_k d(f_\theta(x),c_k).
\]

Có thể dùng cosine distance hoặc Euclidean distance. Cách này phù hợp khi embedding có cấu trúc tốt và support set đại diện; prototype bị lệch nếu chỉ có một vài ví dụ cùng speaker/device.

Metric learning như contrastive/triplet loss cần positive/negative pairs được tạo đúng. Không để cùng recording/crop gần trùng xuất hiện như hai ví dụ độc lập giữa train và test.

## 31. Domain adaptation và robust evaluation

Một model có thể đạt validation tốt nhưng thất bại khi microphone, codec, phòng thu hoặc speaker thay đổi. Nên đánh giá theo domain:

- Speaker chưa từng thấy.
- Microphone/device mới.
- Phòng thu/địa điểm mới.
- Noise level/SNR khác nhau.
- Ngôn ngữ/giọng vùng miền khác.
- Clip dài/ngắn và sample rate khác.

Các biện pháp:

- Augmentation mô phỏng domain variation.
- Fine-tune với một lượng nhỏ dữ liệu đích đã xác minh.
- Domain-adversarial training hoặc domain-specific normalization khi có căn cứ.
- Test-time adaptation chỉ khi protocol cho phép và không dùng nhãn test.
- Giám sát drift và thu thập thêm nhãn ở domain mới.

Không nên tuyên bố mô hình robust chỉ từ random split. Cần nêu rõ domain nào đã được kiểm tra và domain nào chưa.

## 32. Ablation study cho fine-tuning ít nhãn

Một thiết kế thực nghiệm có thể so sánh:

| Cấu hình | Encoder | Trainable parameters | Mục tiêu |
|---|---|---:|---|
| A | Random initialization | Toàn bộ | Baseline huấn luyện từ đầu |
| B | Pretrained frozen | Head | Linear/frozen baseline |
| C | Pretrained frozen | Head + pooling | Kiểm tra pooling/task head |
| D | Pretrained partial | Head + vài layer cuối | Thích nghi vừa |
| E | Pretrained full | Toàn bộ | Thích nghi mạnh |
| F | Pretrained + LoRA/adapter | Head + PEFT | Hiệu quả tham số |

Giữ cố định:

1. Speaker/session/source splits.
2. Audio preprocessing và augmentation policy (trừ thí nghiệm ablation augmentation riêng).
3. Số mẫu nhãn và label mapping.
4. Training budget/early stopping protocol.
5. Validation metric và threshold selection.
6. Test set chỉ dùng cho đánh giá cuối.

Báo thêm:

- Số tham số tổng và trainable.
- Peak GPU memory.
- Training time và inference latency.
- Số seed/repeated splits.
- Metric trung bình và độ phân tán.

### 32.1. Learning curve theo số nhãn

Huấn luyện trên các tập con có tỷ lệ nhãn khác nhau, ví dụ 5%, 10%, 25%, 50%, 100% của train set. Lặp nhiều seed hoặc group subsamples để thấy mô hình nào hiệu quả khi ngân sách nhãn tăng.

Không lấy một tập con ngẫu nhiên duy nhất làm kết luận; đặc biệt với lớp hiếm, số positive có thể thay đổi lớn giữa các subsample.

## 33. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chọn checkpoint chỉ theo số tham số | Domain/language/preprocessing không phù hợp | So model card, sample rate, task và license |
| Sai sample rate hoặc frontend | Input distribution khác pretraining | Dùng processor đúng và resample thật |
| Random split các crop cùng recording | Leakage, test quá lạc quan | Group split theo recording/speaker/session |
| Fine-tune toàn bộ với LR cao | Catastrophic forgetting/overfit | Freeze/partial/PEFT, LR nhỏ |
| Chỉ báo train loss | Không phát hiện overfit | Theo dõi validation theo nhóm |
| Freeze encoder nhưng để dropout hoạt động ngoài ý muốn | Embedding dao động khi trích xuất | Đặt encoder eval hoặc chủ động chọn train mode |
| Pooling cả vùng padding | Biểu diễn bị nhiễm padding | Dùng mask/length-aware pooling |
| Augmentation làm đổi nhãn | Input-target mismatch | Audit augmentation và cập nhật timestamp |
| Oversample cả validation/test | Metric không còn đại diện deployment | Chỉ resample train |
| Kết hợp mạnh class weight và oversampling | False positive tăng | Ablation từng biện pháp |
| Chọn threshold trên test | Leakage từ test | Tune trên validation |
| Dùng pseudo-label mà không audit | Lỗi teacher tự củng cố | Threshold, diversity và human audit |
| Đánh giá trên ít speaker | Khoảng bất định lớn, thiếu generalization | Báo speaker count và group bootstrap |
| Dùng metric không đúng tác vụ | Kết luận không phản ánh mục tiêu | Chọn metric theo ASR/KWS/Speaker/Sound event |
| Không lưu processor/config/label map | Inference không tái lập | Version toàn pipeline |

## 34. Quy trình thực hiện

1. **Định nghĩa tác vụ và nhãn:** clip-level, frame-level, ASR, KWS, speaker hay event detection.
2. **Audit dữ liệu:** số recording độc lập, speaker, session, device, class support và annotation quality.
3. **Chọn checkpoint:** modality, pretraining objective, language/domain, sample rate, license và compute.
4. **Khóa preprocessing:** decode, resample, channels, crop/pad, feature extractor và normalization.
5. **Tạo group/time splits:** train/validation/test theo mục tiêu deployment.
6. **Chạy linear probe:** kiểm tra chất lượng representation frozen.
7. **Chạy frozen head và partial fine-tuning:** dùng LR phân biệt cho head/backbone.
8. **Thử PEFT/full fine-tuning:** chỉ khi validation cho thấy cần thêm thích nghi.
9. **Chọn augmentation/sampling:** bảo toàn nhãn, chỉ áp dụng trong train.
10. **Tune threshold/calibration:** trên validation/calibration split.
11. **Đánh giá test:** metric task-specific, per-class, subgroup và khoảng bất định.
12. **Phân tích lỗi:** speaker/domain, noise, crop, label ambiguity và false alarms.
13. **Đóng gói:** checkpoint, processor, sample rate, label mapping, threshold và config.
14. **Giám sát production:** drift, confidence, human override và chất lượng theo nguồn.

## 35. Triển khai và suy luận

Một mô hình fine-tune chỉ có thể tái lập khi đóng gói cả encoder weights và toàn bộ quy trình tạo input:

- Model checkpoint/config và phiên bản thư viện.
- Feature extractor/processor và sample rate.
- Quy tắc mono/stereo, resampling, crop/pad và normalization.
- Label mapping, decision threshold và calibration parameters.
- Maximum duration/context length và cách xử lý clip dài.

### 35.1. Inference single-label

~~~python
import torch

@torch.inference_mode()
def predict_audio_batch(
    audio_arrays, feature_extractor, model, device, id2label
):
    model.eval()
    encoded = feature_extractor(
        audio_arrays,
        sampling_rate=16_000,
        padding="max_length",
        max_length=80_000,
        truncation=True,
        return_tensors="pt",
    )
    encoded = {
        key: value.to(device)
        for key, value in encoded.items()
    }
    logits = model(**encoded).logits
    probabilities = torch.softmax(logits, dim=-1)
    scores, indices = probabilities.max(dim=-1)
    labels = [id2label[int(index)] for index in indices.cpu()]
    return labels, scores.cpu(), probabilities.cpu()
~~~

Hàm giả định audio arrays đã được decode/resample thành mono 16 kHz, và model đã được fine-tune cho cùng label mapping. Nếu model cần attention mask, feature extractor phải trả đúng mask; nếu dùng clip dài hơn 5 giây, cần cùng crop/chunk policy như lúc train.

### 35.2. Inference multi-label

~~~python
import torch

@torch.inference_mode()
def decode_audio_multilabel(logits, thresholds, label_names):
    probabilities = torch.sigmoid(logits)
    threshold_tensor = torch.as_tensor(
        thresholds,
        dtype=probabilities.dtype,
        device=probabilities.device,
    )
    selected = probabilities >= threshold_tensor
    decoded = [
        [
            label_names[index]
            for index, active in enumerate(row.tolist())
            if active
        ]
        for row in selected
    ]
    return decoded, probabilities
~~~

Threshold phải được chọn trên validation/calibration split và lưu cùng model. Nếu không nhãn nào vượt threshold, cần định nghĩa policy rõ ràng (không có nhãn, ngoài taxonomy hay human review).

### 35.3. Theo dõi sau triển khai

Theo dõi:

- Tỷ lệ clip lỗi decode, clip rỗng, quá ngắn/dài và sample rate ngoài dự kiến.
- Phân bố score, predicted labels và tỷ lệ abstain/human review.
- Hiệu suất theo speaker/device/site/noise khi có ground truth đã xác minh.
- Latency p50/p95, throughput, peak memory và false alarms/hour nếu phù hợp.
- Thay đổi distribution embedding/score theo thời gian.

Không tự động fine-tune lại từ pseudo-label production mà không audit. Lưu version model, processor và threshold để có thể rollback khi chất lượng giảm.

## 36. Bài tập thực hành

### Bài A — Chọn chiến lược fine-tuning

Một bộ dữ liệu phân loại 4 loại tiếng máy có 120 recording đã gán nhãn, thu từ 6 thiết bị. Mỗi thiết bị ghi 20 recording. Nhóm có một audio SSL encoder tiền huấn luyện trên speech.

1. Vì sao random split theo crop có thể tạo kết quả lạc quan?
2. Đề xuất split để kiểm tra tổng quát hóa sang thiết bị mới.
3. Nên bắt đầu bằng linear probe, partial fine-tuning hay full fine-tuning? Giải thích.
4. Vì sao checkpoint speech SSL có thể không phải lựa chọn tối ưu?

### Bài B — Tính learning rate theo layer

Một encoder có 12 layer, layer index từ 0 đến 11. Learning rate top layer là \(2\times10^{-5}\), layer-wise decay \(\gamma=0.8\).

1. Tính learning rate layer 11.
2. Tính learning rate layer 10.
3. Tính learning rate layer 0 theo công thức \(\eta_\ell=\eta_{\mathrm{top}}\gamma^{11-\ell}\).
4. Giải thích vì sao layer đầu có learning rate thấp hơn.

### Bài C — Class imbalance

Train set có 900 clip normal và 100 clip anomaly.

1. Tính class weight theo \(w_k=N/(K N_k)\) cho hai lớp.
2. Vì sao accuracy có thể gây hiểu nhầm?
3. Nêu hai metric phù hợp hơn cho anomaly detection.
4. Vì sao không oversample test set?

### Bài D — Augmentation có an toàn không?

Một model phát hiện tiếng còi báo động. Nhóm dự định:

1. Thêm noise nền ở SNR 15 dB.
2. Time shift 200 ms.
3. Pitch shift +5 semitones.
4. Crop ngẫu nhiên 1 giây từ clip 10 giây.

Với mỗi phép biến đổi, phân tích điều kiện để nhãn còn đúng và rủi ro cần kiểm tra.

### Bài E — Pseudo-labeling

Teacher model dự đoán 1.000 clip chưa gán nhãn. Có 100 pseudo-label confidence trên 0.95 nhưng tất cả thuộc lớp normal; lớp anomaly không có mẫu nào vượt ngưỡng.

1. Vì sao chỉ chọn confidence cao có thể làm lệch dữ liệu?
2. Nêu hai cách tăng diversity/coverage.
3. Cần audit điều gì trước khi dùng pseudo-label?

### Bài F — Đánh giá ít speaker

Test set có 30 clip nhưng chỉ từ 2 speaker, mỗi clip được chia thành nhiều crop.

1. Vì sao bootstrap theo crop có thể đánh giá quá lạc quan độ ổn định?
2. Đơn vị bootstrap nào phù hợp hơn?
3. Cần báo thông tin gì ngoài metric trung bình?

### Bài G — Thiết kế ablation

Nhóm muốn so frozen encoder, partial fine-tuning, full fine-tuning và LoRA trên một tác vụ speech emotion classification.

Hãy nêu:

1. Những yếu tố cần giữ cố định.
2. Metric chính và metric theo nhóm.
3. Các chi phí vận hành cần đo.
4. Cách đánh giá theo ngân sách nhãn 10%, 25%, 50%, 100%.

## 37. Tự đối chiếu

**Bài A:** Random split crop có thể đưa crop từ cùng recording/device vào cả train và test; mô hình nhận ra background/channel thay vì học loại máy. Dùng leave-one-device-out hoặc group split theo device để test domain mới, đồng thời giữ train/validation tách recording. Bắt đầu bằng linear probe/frozen encoder vì chỉ có 120 recording; sau đó thử partial fine-tuning với LR nhỏ. Speech SSL học đặc trưng tiếng nói, trong khi nhãn tiếng máy cần acoustic patterns khác; general audio/industrial checkpoint có thể phù hợp hơn.

**Bài B:** Layer 11: \(2\times10^{-5}\). Layer 10: \(2\times10^{-5}\times0.8=1.6\times10^{-5}\). Layer 0: \(2\times10^{-5}\times0.8^{11}\approx1.718\times10^{-6}\). Layer đầu có LR thấp để giữ đặc trưng tổng quát và giảm forgetting; công thức là một lựa chọn cần validation.

**Bài C:** \(N=1000\), \(K=2\). Normal weight \(=1000/(2\times900)\approx0.556\); anomaly weight \(=1000/(2\times100)=5\). Accuracy có thể cao nếu dự đoán normal cho hầu hết mẫu. Xem anomaly recall, precision, macro-F1, AUPRC hoặc false alarms/hour. Không oversample test vì test phải phản ánh phân phối triển khai.

**Bài D:** Noise 15 dB có thể an toàn nếu vẫn giữ tiếng còi nghe/nhận diện được và noise đại diện môi trường thật. Time shift 200 ms giữ nhãn clip-level nhưng phải dịch timestamp nếu frame-level. Pitch shift 5 semitones có thể đổi đặc trưng âm học/ý nghĩa tín hiệu còi, cần kiểm tra xem nhãn có bất biến không; không áp dụng mặc định. Crop 1 giây có thể bỏ mất tiếng còi, vì vậy chỉ giữ crop có sự kiện hoặc cập nhật nhãn theo nội dung crop.

**Bài E:** Confidence cao có thể chỉ thu được lớp dễ/phổ biến, làm pseudo dataset lệch normal và không bổ sung anomaly. Có thể chọn theo diversity embedding, lấy mẫu uncertainty trong lớp hiếm hoặc dùng threshold theo lớp sau calibration. Cần audit precision pseudo-label trên tập con có người xác minh, phân bố class/source/speaker, duplicate leakage và chất lượng audio.

**Bài F:** Các crop cùng speaker tương quan; bootstrap crop coi chúng độc lập và làm khoảng bất định quá hẹp. Bootstrap theo speaker (nhưng chỉ có hai nhóm thì ước lượng vẫn rất yếu) hoặc recording/session độc lập phù hợp hơn. Báo số speaker, số recording, số crop, support mỗi lớp, protocol split và khoảng bất định; cần thêm speaker độc lập để kết luận tổng quát hóa.

**Bài G:** Giữ cùng speaker/session split, preprocessing, augmentation, label set, training budget và validation policy. Báo macro-F1/weighted-F1, per-class precision/recall, confusion matrix và subgroup theo speaker/noise. Đo trainable parameters, GPU memory, training time, latency, throughput và model size. Tạo các group subsamples 10/25/50/100% train labels, giữ validation/test cố định, lặp nhiều seed/subsample và vẽ learning curves.

## 38. Ghi nhớ

- Fine-tuning tái sử dụng biểu diễn từ mô hình âm thanh tiền huấn luyện để giảm nhu cầu nhãn, nhưng hiệu quả phụ thuộc domain, language, sample rate và objective nguồn.
- Luôn có **linear probing/frozen encoder** làm baseline trước khi mở nhiều layer.
- Partial fine-tuning, full fine-tuning và LoRA/adapter là các mức thích nghi khác nhau; chọn bằng validation và ngân sách compute.
- Dữ liệu ít cần split theo speaker, recording, session, device hoặc site phù hợp; crop cùng recording không phải ví dụ độc lập.
- Augmentation phải giữ nhãn; time transform cần cập nhật timestamp nếu target ở cấp frame.
- Learning rate backbone thường nhỏ hơn head; regularization, early stopping và checkpoint selection giúp hạn chế overfitting/forgetting.
- Metric phải đúng tác vụ: macro-F1/AUPRC cho phân loại lệch lớp, WER cho ASR, EER cho speaker verification, false alarms/hour cho keyword spotting.
- Pseudo-label và active learning có thể giảm chi phí annotation nhưng cần diversity, audit và test độc lập.
- Lưu model cùng processor, sample rate, preprocessing, label mapping, threshold và version.

Fine-tuning mô hình âm thanh với ít nhãn là quá trình cân bằng giữa kiến thức đã học và mức thích nghi cần thiết cho domain đích. Bắt đầu bằng một checkpoint phù hợp, đánh giá frozen representation, mở tham số có kiểm soát và kiểm tra theo speaker/device độc lập sẽ giúp kết quả phản ánh khả năng triển khai thực tế hơn.
