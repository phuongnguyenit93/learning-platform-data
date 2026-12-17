# Early fusion, late fusion và fusion ở mức biểu diễn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích bài toán học đa phương thức và vai trò của fusion giữa các modality.
2. Phân biệt early fusion, representation-level/intermediate fusion và late fusion theo vị trí kết hợp thông tin.
3. Chọn chiến lược fusion dựa trên mức độ đồng bộ, tương thích biểu diễn, chất lượng dữ liệu và yêu cầu triển khai.
4. Mô tả các phép kết hợp phổ biến: concatenation, sum, weighted averaging, gating, bilinear interaction và cross-attention.
5. Xử lý modality có độ dài, tần suất lấy mẫu hoặc thời điểm quan sát khác nhau bằng alignment, padding và masks.
6. Thiết kế mô hình có khả năng chịu missing modalities, noisy modalities và modality quality thay đổi.
7. Triển khai các baseline early, representation-level và late fusion bằng PyTorch.
8. Đánh giá mô hình đa phương thức bằng ablation, modality robustness, calibration, task metrics và chi phí tính toán.

Bài thuộc chương **Học đa phương thức** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Trong nhiều tác vụ, một modality chỉ cung cấp một phần thông tin: ảnh cho biết hình dạng, văn bản mô tả ngữ cảnh, âm thanh thể hiện tín hiệu thời gian và cảm biến cung cấp phép đo định lượng. Fusion kết hợp những nguồn thông tin đó để tạo dự đoán tốt hơn hoặc representation giàu thông tin hơn.

> **Ý chính:** Early fusion kết hợp dữ liệu ở mức đầu vào sau khi căn chỉnh; representation-level fusion kết hợp feature vectors hoặc token representations do các encoder tạo ra; late fusion kết hợp logits, probabilities hoặc quyết định từ các mô hình riêng. Không có chiến lược tốt nhất cho mọi bài toán: lựa chọn phụ thuộc alignment, quan hệ giữa modality, lượng dữ liệu, missingness và chi phí.

## 1. Học đa phương thức và fusion

Một mẫu đa phương thức có thể biểu diễn:

\[
\mathbf x=(x^{(1)},x^{(2)},\ldots,x^{(M)}),
\]

trong đó \(x^{(m)}\) là dữ liệu của modality thứ \(m\). Ví dụ:

- Ảnh và văn bản mô tả cùng một sản phẩm.
- Video và audio ghi cùng một sự kiện.
- ECG, huyết áp và hồ sơ lâm sàng của cùng một bệnh nhân.
- Chuỗi giá, tin tức và chỉ báo kinh tế tại cùng giai đoạn.
- Node features, quan hệ đồ thị và văn bản gắn với node.

Mục tiêu supervised có thể là:

\[
\hat y=f_\theta(x^{(1)},\ldots,x^{(M)}).
\]

Fusion là cơ chế để thông tin từ nhiều modality ảnh hưởng đến dự đoán hoặc representation chung.

### 1.1. Vì sao cần nhiều modality?

Các modality có thể bổ sung cho nhau:

- **Complementary information:** mỗi modality mang một phần tín hiệu khác nhau.
- **Redundancy:** nhiều modality cùng phản ánh một thuộc tính, giúp tăng độ tin cậy.
- **Disambiguation:** một modality giúp giải nghĩa modality khác.
- **Robustness:** khi một nguồn dữ liệu nhiễu hoặc thiếu, nguồn khác có thể hỗ trợ.

Tuy nhiên, nhiều modality không mặc nhiên tốt hơn. Một nguồn nhiễu, sai lệch hoặc không liên quan có thể làm giảm hiệu năng. Mô hình cần học khi nào nên dùng, giảm trọng số hoặc bỏ qua thông tin của từng nguồn.

## 2. Ba vị trí fusion chính

Phân loại phổ biến dựa trên thời điểm các modality được kết hợp:

<text weight="semibold">Sơ đồ luồng xử lý</text>

~~~text
EARLY FUSION (input-level)
Modality A ----\
                +--> Align / normalize / concatenate --> Shared model --> Prediction
Modality B ----/

REPRESENTATION-LEVEL (intermediate)
Modality A --> Encoder A --> Feature A --\
                                          +--> Feature fusion --> Head --> Prediction
Modality B --> Encoder B --> Feature B --/

LATE FUSION (decision-level)
Modality A --> Model A --> Score / probability --\
                                                  +--> Decision fusion --> Prediction
Modality B --> Model B --> Score / probability --/
~~~

### 2.1. Early fusion

Early fusion kết hợp các modality ở mức input hoặc ngay sau bước tiền xử lý rất sớm. Dữ liệu được căn chỉnh theo sample/time/position rồi ghép thành một tensor hoặc chuỗi chung trước khi phần lớn mạng học đặc trưng.

Ví dụ:

- Ghép các kênh cảm biến đã đồng bộ thành một vector.
- Ghép các kênh tín hiệu cảm biến hoặc low-level numeric features đã resample/căn chỉnh về cùng timeline.
- Ghép các nhóm scalar measurements của cùng một sample thành một vector đầu vào cho shared MLP.

Với modality dị thể như pixel ảnh và token IDs, không nên nối trực tiếp các giá trị thô chỉ vì có thể tạo tensor. Chúng không cùng miền biểu diễn; thường cần modality-specific stems/encoders rồi mới fusion ở mức representation.

Ưu điểm:

- Mô hình có thể học tương tác chéo từ các tầng đầu.
- Không cần huấn luyện các model độc lập hoàn toàn.
- Có thể khai thác tương quan mức thấp giữa modality.

Hạn chế:

- Cần alignment và preprocessing cẩn thận.
- Kích thước đầu vào có thể lớn.
- Modality có scale, noise hoặc missingness khác nhau có thể chi phối optimization.
- Khó tái sử dụng một encoder pretrained riêng cho từng modality nếu phải thay đổi input stem.

Early fusion phù hợp khi các nguồn dữ liệu đã đồng bộ tốt, có quan hệ mức thấp rõ ràng và việc ghép input không phá hủy cấu trúc riêng của modality.

### 2.2. Representation-level fusion

Representation-level fusion (còn gọi intermediate/feature-level fusion) dùng encoder riêng hoặc shared encoders để biến mỗi modality thành feature representation, sau đó kết hợp các feature trước head dự đoán:

\[
h_m=f_{\theta_m}(x^{(m)}),\qquad
h_{\mathrm{fused}}=g(h_1,\ldots,h_M).
\]

Phép kết hợp \(g\) có thể là concatenation, sum, gating, attention hoặc bilinear interaction.

Ưu điểm:

- Mỗi encoder có thể giữ inductive bias riêng: CNN cho ảnh, Transformer cho văn bản, temporal CNN/RNN cho chuỗi.
- Không cần raw modalities có cùng kích thước hoặc cấu trúc.
- Có thể tận dụng pretrained encoders.
- Có thể học tương tác giữa modalities ở một hoặc nhiều tầng.

Hạn chế:

- Cần chọn feature dimension và cách alignment.
- Encoder riêng tăng số tham số và chi phí.
- Nếu fusion quá muộn hoặc representation đã mất thông tin, tương tác quan trọng có thể không còn.

Đây là lựa chọn linh hoạt cho dữ liệu dị thể như ảnh-văn bản, audio-video hoặc sensor-text.

### 2.3. Late fusion

Late fusion huấn luyện hoặc chạy các model riêng cho từng modality, sau đó kết hợp score, logits, probabilities hoặc quyết định:

\[
p(y\mid x^{(1)},\ldots,x^{(M)})
\approx
\sum_{m=1}^{M}w_m p_m(y\mid x^{(m)}),
\]

với \(w_m\ge0\) và \(\sum_m w_m=1\).

Ưu điểm:

- Mỗi modality có thể dùng model và pipeline riêng.
- Dễ thay thế hoặc thêm/bớt một model.
- Có thể hoạt động khi các modality không đồng bộ ở mức raw input.
- Dễ triển khai ensemble và debug từng nhánh.

Hạn chế:

- Tương tác giữa modalities chỉ xuất hiện ở quyết định cuối, nên khó học quan hệ tinh vi.
- Cần hiệu chỉnh/calibrate score giữa các nhánh.
- Một modality sai tự tin có thể kéo kết quả chung theo hướng sai.
- Không khai thác trực tiếp cross-modal token interactions.

Late fusion phù hợp khi các model unimodal đã mạnh, modality có pipeline độc lập hoặc hệ thống cần modularity và khả năng thay đổi nguồn dữ liệu.

## 3. So sánh tổng quát

| Tiêu chí | Early fusion | Representation-level fusion | Late fusion |
|---|---|---|---|
| Điểm kết hợp | Input/đầu pipeline | Sau encoder, trước head | Logits/probabilities/decision |
| Alignment | Thường cần chặt ở input | Cần alignment ở feature/token nếu có tương tác | Có thể ít yêu cầu đồng bộ hơn |
| Encoder | Thường shared hoặc stem sớm | Encoder riêng hoặc shared | Thường model riêng |
| Tương tác cross-modal | Có thể học từ tầng sớm | Học trực tiếp ở feature/attention layers | Hạn chế ở mức score |
| Tận dụng pretrained model | Có thể khó nếu input stem khác | Linh hoạt | Linh hoạt nhất theo nhánh |
| Missing modality | Cần thiết kế input mask/imputation | Có thể mask/drop nhánh | Dễ bỏ nhánh và renormalize weights |
| Modularity | Thấp hơn | Trung bình | Cao |
| Compute | Một model lớn trên input ghép | Nhiều encoder và fusion block | Nhiều model, có thể chạy song song |
| Debug | Khó tách đóng góp từng modality | Có thể ablate từng encoder/fusion | Dễ kiểm tra từng model |

Không nên xem ba nhóm là ranh giới tuyệt đối. Một kiến trúc có thể dùng early fusion trong một phần pipeline, representation fusion ở Transformer layers và late fusion giữa nhiều heads.

## 4. Căn chỉnh dữ liệu trước khi fusion

Fusion chỉ có ý nghĩa khi các modality được ghép đúng sample và đúng ngữ cảnh. Alignment có thể theo:

- **Sample-level:** ảnh, caption và metadata cùng một ID.
- **Temporal:** audio/video/sensor được đồng bộ theo timestamp.
- **Spatial:** ảnh, depth map, segmentation mask hoặc point cloud cùng hệ tọa độ.
- **Token/semantic:** các đoạn văn bản hoặc sự kiện tương ứng với vùng/thời điểm trong modality khác.

### 4.1. Temporal alignment

Giả sử audio lấy mẫu 16 kHz, video 30 FPS và cảm biến 1 Hz. Không thể ghép index thứ \(i\) của ba mảng một cách trực tiếp. Cần dùng timestamp hoặc window:

\[
\mathcal W_t=[t-\Delta_{\mathrm{past}},t].
\]

Mỗi modality được resample, aggregate hoặc encode thành representation tương ứng với window \(t\). Cần xác định:

- Clock/timezone và đơn vị timestamp.
- Độ trễ giữa sensor và event.
- Cách xử lý missing timestamps.
- Window size và quy tắc gán nhãn.
- Cách tránh dùng dữ liệu xảy ra sau thời điểm dự đoán.

### 4.2. Padding và masks

Với chuỗi có độ dài khác nhau, padding về cùng length và truyền attention mask/validity mask. Nếu không mask, mô hình có thể học từ padding như dữ liệu thật.

### 4.3. Alignment sai tạo shortcut

Nếu caption của một ảnh bị ghép nhầm với ảnh khác, mô hình nhận positive pair sai. Nếu sensor window chứa dữ liệu sau thời điểm target, mô hình bị temporal leakage. Kiểm tra sample IDs, timestamps và vài ví dụ ghép thủ công trước khi train.

## 5. Phép kết hợp ở representation level

### 5.1. Concatenation

\[
h_{\mathrm{fused}}=[h_1;h_2;\ldots;h_M].
\]

Đây là baseline đơn giản, giữ thông tin từng modality ở các block feature riêng. Head phía sau tự học cách kết hợp. Các vector nên được chuẩn hóa/scale hợp lý; modality có dimension lớn hơn có thể chi phối số tham số đầu head.

### 5.2. Element-wise sum hoặc average

\[
h_{\mathrm{fused}}=\sum_m w_m h_m.
\]

Cần các representations có cùng dimension và semantic space đủ tương thích. Sum/average tiết kiệm tham số nhưng có thể làm mất thông tin modality-specific.

### 5.3. Gated fusion

Mạng học trọng số phụ thuộc input:

\[
\alpha_m=\operatorname{softmax}_m(a(h_1,\ldots,h_M)),
\]

\[
h_{\mathrm{fused}}=\sum_m\alpha_m W_m h_m.
\]

Gate có thể giảm ảnh hưởng modality nhiễu ở một sample. Tuy nhiên, gate không tự động giải quyết missingness hoặc calibration; cần train với missing/noisy patterns đại diện và kiểm tra phân phối trọng số.

### 5.4. Bilinear interaction

Bilinear layer mô hình hóa tương tác giữa các chiều feature:

\[
u=h_1^\top W h_2.
\]

Nó có thể biểu diễn tương tác phong phú hơn concatenation nhưng số tham số tăng theo dimension. Factorized bilinear hoặc low-rank projections thường được dùng để giảm chi phí.

### 5.5. Cross-attention

Với modality A làm query và modality B làm key/value:

\[
Q=X_AW_Q,\quad K=X_BW_K,\quad V=X_BW_V,
\]

\[
\boxed{
\operatorname{CrossAttn}(X_A,X_B)=
\operatorname{softmax}\left(\frac{QK^\top}{\sqrt{d_k}}+M\right)V.
}
\]

Mask \(M\) loại các token padding hoặc cặp không hợp lệ. Cross-attention cho phép mỗi token của một modality chọn thông tin liên quan từ modality kia. Nó mạnh khi cần alignment mềm như từ-vùng ảnh hoặc audio-video, nhưng compute/memory attention tăng theo tích độ dài token của hai modality.

## 6. Chọn chiến lược theo cấu trúc dữ liệu

### 6.1. Ảnh và văn bản

- Early fusion raw pixel + raw token IDs thường không tự nhiên vì hai loại dữ liệu khác cấu trúc.
- Representation fusion dùng image encoder và text encoder, sau đó concatenate, cross-attend hoặc align embeddings.
- Late fusion kết hợp score từ image classifier và text classifier khi hai nhánh có dự đoán riêng.

Nếu mục tiêu là retrieval ảnh-văn bản, có thể dùng contrastive alignment trong embedding space; đây là một dạng học biểu diễn liên phương thức, không đơn thuần là late decision fusion.

### 6.2. Audio và video

Hai modality cùng mô tả một timeline nhưng tần suất khác nhau. Có thể:

- Early fusion sau khi resample thành đồng bộ frame/window.
- Representation fusion bằng audio encoder và video encoder, sau đó temporal cross-attention.
- Late fusion giữa audio event classifier và video event classifier.

Không nên nội suy audio thành frame hoặc video thành audio samples một cách tùy tiện; giữ đặc trưng riêng rồi align ở feature level thường hợp lý hơn.

### 6.3. Sensor modalities

Với nhiều sensor có cùng timestamp và cùng sample interval, early fusion bằng concatenation là baseline mạnh. Nếu sensor có sampling rates khác nhau hoặc missingness khác nhau, encode từng sensor rồi representation fusion thường linh hoạt hơn.

### 6.4. Knowledge graph và văn bản

Node/edge structure và text descriptions có thể encode riêng. Representation fusion kết hợp node embeddings với text embeddings; cross-attention có thể lấy thông tin từ mô tả liên quan. Late fusion phù hợp khi graph model và text model đã có scores độc lập.

## 7. Missing modalities và modality dropout

Trong deployment, một hoặc nhiều modality có thể vắng mặt:

- Camera mất tín hiệu nhưng microphone còn hoạt động.
- User không cung cấp ảnh, chỉ nhập văn bản.
- Sensor lỗi hoặc packet bị mất.
- Metadata không đầy đủ.

Nếu train chỉ với đủ tất cả modality, mô hình có thể thất bại khi một nhánh vắng mặt.

### 7.1. Chiến lược xử lý

- **Masking:** truyền availability mask để mô hình biết modality nào tồn tại.
- **Modality dropout:** ngẫu nhiên bỏ một số modality trong training.
- **Imputation:** dự đoán/điền dữ liệu thiếu bằng phương pháp được fit trên train.
- **Subset training:** huấn luyện trên nhiều tổ hợp modality.
- **Late fusion fallback:** chỉ kết hợp các nhánh hiện diện và chuẩn hóa lại trọng số.

Không thay modality thiếu bằng vector zero mà không báo cho mô hình đó là missing; zero có thể là giá trị hợp lệ trong dữ liệu.

### 7.2. Modality dropout

Với xác suất \(p_m\), có thể drop modality \(m\) trong mỗi sample hoặc batch. Cần tránh drop tất cả modality cùng lúc trừ khi có fallback được định nghĩa. Xác suất drop nên mô phỏng tình huống triển khai, không chỉ chọn ngẫu nhiên tùy ý.

### 7.3. Reliability-aware gating

Nếu một modality có chất lượng biến thiên, có thể thêm quality features như signal-to-noise ratio, blur score hoặc missing fraction vào gate. Các quality features này phải được tính từ thông tin có sẵn tại inference và không chứa nhãn.

## 8. Loss functions cho mô hình đa phương thức

Tùy tác vụ, objective có thể kết hợp:

\[
\mathcal L=
\mathcal L_{\mathrm{task}}
+\lambda_a\mathcal L_{\mathrm{align}}
+\lambda_c\mathcal L_{\mathrm{consistency}}
+\lambda_r\mathcal L_{\mathrm{regularization}}.
\]

- Task loss: cross entropy, regression loss, detection/segmentation loss.
- Alignment loss: contrastive loss kéo representations tương ứng lại gần và phân biệt cặp không tương ứng.
- Consistency loss: khuyến khích dự đoán ổn định khi một modality bị perturb/drop.
- Regularization: weight decay, modality dropout hoặc constraint riêng.

Không phải bài toán nào cũng cần tất cả thành phần. Các hệ số \(\lambda\) phải được tune trên validation và báo trong protocol.

### 8.1. Modality-specific losses

Có thể có auxiliary head cho từng modality:

\[
\mathcal L_{\mathrm{aux}}=\sum_m\lambda_m
\mathcal L_m(\hat y_m,y).
\]

Auxiliary losses giúp mỗi encoder học tín hiệu riêng, nhưng nếu trọng số quá lớn, các nhánh có thể tối ưu riêng mà không học tương tác hữu ích. Theo dõi loss từng nhánh và fusion head.

## 9. PyTorch: early fusion baseline

Ví dụ dùng ba vector feature đã được căn chỉnh theo sample: ảnh, audio và metadata. Trong ví dụ này, mỗi vector đã được flatten/encode bằng preprocessing cố định; chúng được ghép ngay trước một shared MLP. Với raw tensors dị thể, cần modality-specific preprocessing trước khi ghép và nên gọi rõ đây là input-level feature fusion.

~~~python
import torch
from torch import nn


class EarlyFusionMLP(nn.Module):
    def __init__(self, image_dim, audio_dim, meta_dim,
                 hidden_dim, num_classes):
        super().__init__()
        input_dim = image_dim + audio_dim + meta_dim
        self.shared = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, image_features, audio_features, meta_features):
        batch_size = image_features.size(0)
        if audio_features.size(0) != batch_size:
            raise ValueError("audio batch không khớp image batch")
        if meta_features.size(0) != batch_size:
            raise ValueError("metadata batch không khớp image batch")

        fused_input = torch.cat(
            [image_features, audio_features, meta_features], dim=1
        )
        return self.shared(fused_input)
~~~

Đây là baseline early fusion trên các input feature vectors đã căn chỉnh, không phải ví dụ ghép trực tiếp pixel với token IDs. Trong pipeline thực tế, chuẩn hóa từng modality trên train split và giữ preprocessing giống nhau khi validation/test/inference.

## 10. PyTorch: representation-level concatenation

Mỗi modality có encoder riêng, sau đó ghép hidden representations:

~~~python
import torch
from torch import nn


class RepresentationFusion(nn.Module):
    def __init__(self, image_dim, audio_dim, text_dim,
                 hidden_dim, num_classes):
        super().__init__()
        self.image_encoder = nn.Sequential(
            nn.Linear(image_dim, hidden_dim),
            nn.ReLU(),
        )
        self.audio_encoder = nn.Sequential(
            nn.Linear(audio_dim, hidden_dim),
            nn.ReLU(),
        )
        self.text_encoder = nn.Sequential(
            nn.Linear(text_dim, hidden_dim),
            nn.ReLU(),
        )
        self.fusion_head = nn.Sequential(
            nn.Linear(3 * hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, image, audio, text):
        h_image = self.image_encoder(image)
        h_audio = self.audio_encoder(audio)
        h_text = self.text_encoder(text)
        fused = torch.cat([h_image, h_audio, h_text], dim=1)
        return self.fusion_head(fused)
~~~

Các encoder ở đây là MLP minh họa. Có thể thay bằng CNN, Transformer, speech encoder hoặc pretrained encoders mà không đổi nguyên lý fusion. Khi dùng pretrained encoder, cần chuẩn hóa input theo đúng checkpoint và quyết định frozen hay fine-tune.

## 11. PyTorch: gated representation fusion

Gate dự đoán trọng số theo từng sample:

~~~python
import torch
from torch import nn


class GatedFusion(nn.Module):
    def __init__(self, input_dims, hidden_dim, num_classes):
        super().__init__()
        self.encoders = nn.ModuleList([
            nn.Sequential(
                nn.Linear(dim, hidden_dim),
                nn.ReLU(),
            )
            for dim in input_dims
        ])
        self.gate = nn.Linear(
            len(input_dims) * hidden_dim, len(input_dims)
        )
        self.head = nn.Linear(hidden_dim, num_classes)

    def forward(self, *modalities, available=None):
        if len(modalities) != len(self.encoders):
            raise ValueError("số modalities không khớp cấu hình")

        features = [
            encoder(x)
            for encoder, x in zip(self.encoders, modalities)
        ]
        stacked = torch.stack(features, dim=1)  # [B, M, H]
        gate_input = torch.cat(features, dim=1)
        gate_logits = self.gate(gate_input)
        if available is not None:
            if available.shape != gate_logits.shape:
                raise ValueError("availability mask phải có shape [B, M]")
            available = available.to(
                device=gate_logits.device, dtype=torch.bool
            )
            if not torch.all(available.any(dim=1)):
                raise ValueError("mỗi sample cần ít nhất một modality")
            gate_logits = gate_logits.masked_fill(~available, float("-inf"))
        weights = torch.softmax(gate_logits, dim=1)
        fused = torch.sum(stacked * weights.unsqueeze(-1), dim=1)
        return self.head(fused), weights
~~~

Trọng số gate có shape [B,M], thay đổi theo sample. Có thể log weights để hiểu modality nào được mô hình sử dụng, nhưng không diễn giải trực tiếp weights như quan hệ nhân quả hoặc độ quan trọng tuyệt đối; chúng phụ thuộc scale, encoder và cách tham số hóa.

## 12. PyTorch: late fusion và missing modality

Late fusion kết hợp probabilities từ các classifier riêng. Hàm sau renormalize weights theo các modality hiện diện của từng sample:

~~~python
import torch


def masked_late_fusion(probabilities, available, weights=None):
    # probabilities: [B, M, C], mỗi nhánh đã softmax theo class.
    # available: [B, M], True nếu modality hiện diện.
    if probabilities.ndim != 3 or available.ndim != 2:
        raise ValueError("shape phải là probabilities [B,M,C], available [B,M]")
    batch_size, num_modalities, _ = probabilities.shape
    if num_modalities < 1 or probabilities.size(2) < 1:
        raise ValueError("cần ít nhất một modality và một class")
    if available.shape != (batch_size, num_modalities):
        raise ValueError("availability mask không khớp probabilities")
    available = available.to(device=probabilities.device, dtype=torch.bool)
    if not torch.all(available.any(dim=1)):
        raise ValueError("mỗi sample cần ít nhất một modality")
    if not torch.isfinite(probabilities).all() or torch.any(probabilities < 0):
        raise ValueError("probabilities phải hữu hạn và không âm")
    if not torch.allclose(
        probabilities.sum(dim=-1),
        torch.ones_like(probabilities.sum(dim=-1)),
        atol=1e-3,
        rtol=1e-3,
    ):
        raise ValueError("mỗi modality phải cung cấp probabilities đã chuẩn hóa")

    if weights is None:
        weights = torch.ones(
            num_modalities,
            device=probabilities.device,
            dtype=probabilities.dtype,
        )
    else:
        weights = weights.to(
            device=probabilities.device,
            dtype=probabilities.dtype,
        )
    if (
        weights.shape != (num_modalities,)
        or not torch.isfinite(weights).all()
        or torch.any(weights < 0)
    ):
        raise ValueError("weights phải là vector không âm có chiều M")

    effective = available.to(probabilities.dtype) * weights.unsqueeze(0)
    weight_sums = effective.sum(dim=1, keepdim=True)
    if torch.any(weight_sums <= 0):
        raise ValueError("mỗi sample cần ít nhất một modality có weight dương")
    effective = effective / weight_sums
    fused_probabilities = torch.sum(
        probabilities * effective.unsqueeze(-1), dim=1
    )
    return fused_probabilities
~~~

Mỗi nhánh phải dùng cùng class order và output calibration đủ tương thích. Có thể calibrate temperature hoặc học fusion weights trên validation. Không fit weights bằng test labels. Nếu tất cả modality đều thiếu, cần một fallback rõ ràng như prior prediction, abstention hoặc yêu cầu thêm dữ liệu; code trên chủ động báo lỗi.

## 13. Huấn luyện với missing modalities

Một batch có thể drop modality để mô hình học dự đoán trong nhiều tình huống:

~~~python
import torch


def apply_modality_dropout(modalities, drop_probability, generator=None):
    if not 0.0 <= drop_probability < 1.0:
        raise ValueError("drop_probability phải thuộc [0, 1)")
    if not modalities:
        raise ValueError("cần ít nhất một modality")

    batch_size = modalities[0].size(0)
    num_modalities = len(modalities)
    device = modalities[0].device
    if any(
        value.size(0) != batch_size or value.device != device
        for value in modalities
    ):
        raise ValueError("các modalities phải cùng batch size và device")
    keep = torch.rand(
        batch_size, num_modalities, device=device, generator=generator
    ) >= drop_probability

    # Bảo đảm mỗi sample còn ít nhất một modality.
    all_dropped = ~keep.any(dim=1)
    if all_dropped.any():
        fallback = torch.randint(
            num_modalities, (int(all_dropped.sum()),),
            device=device, generator=generator,
        )
        rows = torch.where(all_dropped)[0]
        keep[rows, fallback] = True

    masked = []
    for index, value in enumerate(modalities):
        mask = keep[:, index]
        shape = (batch_size,) + (1,) * (value.ndim - 1)
        masked.append(value * mask.reshape(shape).to(value.dtype))
    return masked, keep
~~~

Khi dùng gated fusion ở trên, truyền cả mask trả về từ dropout để gate gán trọng số bằng 0 cho modality đã bị drop: gọi forward với các tensor đã mask và tham số available bằng keep. Nếu dùng một fusion head khác, cũng phải đưa availability mask vào mô hình hoặc dùng missing embedding riêng. Zeroing input chỉ an toàn khi mô hình biết đó là missing hoặc zero được dành riêng làm missing token/value. Nếu zero là dữ liệu hợp lệ, hãy dùng learned missing embedding, explicit mask hoặc modality-specific imputation. Generator truyền vào hàm dropout phải cùng device với tensors. Phân phối dropout cần mô phỏng patterns có thể xảy ra ở inference.

## 14. Đánh giá mô hình fusion

Một protocol tốt cần trả lời: fusion có thực sự cải thiện so với từng modality riêng không, cải thiện trong trường hợp nào và phải trả thêm bao nhiêu chi phí?

### 14.1. Unimodal baselines

Huấn luyện/đánh giá mỗi modality riêng:

\[
M_1,\ M_2,\ \ldots,\ M_M.
\]

Sau đó so với fusion model. Nếu fusion không vượt baseline tốt nhất, cần xem lại alignment, quality imbalance, architecture hoặc optimization.

### 14.2. Ablation theo modality

Đánh giá:

- Tất cả modalities.
- Bỏ từng modality một.
- Chỉ một modality.
- Các subset modality thường gặp trong deployment.

Chênh lệch giữa full model và model bỏ modality cho thấy đóng góp thực nghiệm của nhánh đó trong protocol, nhưng không phải causal importance nếu các model được train khác điều kiện.

### 14.3. Robustness khi modality hỏng hoặc thiếu

Kiểm tra:

- Missing one modality.
- Missing nhiều modality.
- Noise/blur/dropout/corruption tăng dần.
- Timestamp misalignment hoặc delayed modality.
- Domain shift riêng từng modality.

Báo hiệu năng theo pattern missing/noise, không chỉ trung bình trên dữ liệu đầy đủ.

### 14.4. Calibration và uncertainty

Khi fusion kết hợp probabilities, calibration của từng nhánh quan trọng. Có thể báo ECE, Brier score, reliability diagrams và selective risk. Một nhánh rất tự tin nhưng sai có thể làm late fusion lệch mạnh.

### 14.5. Chi phí

Báo:

- Số tham số và tham số trainable.
- Training time và peak memory.
- Inference latency/throughput.
- Chi phí alignment/preprocessing.
- Chi phí truyền dữ liệu giữa thiết bị nếu modalities đến từ nhiều nguồn.

Late fusion có thể chạy các nhánh song song; latency tổng phụ thuộc nhánh chậm nhất cộng chi phí kết hợp. Representation fusion có thể cần lưu nhiều activations; cross-attention tăng compute theo token lengths.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Ghép modalities sai sample ID | Positive associations sai | Kiểm tra IDs và alignment |
| Ghép theo index dù timestamp khác nhau | Temporal mismatch | Align theo timestamp/window |
| Không normalize từng modality | Nhánh scale lớn chi phối | Fit normalization trên train |
| Padding không có mask | Model học từ token giả | Dùng attention/validity masks |
| Early fusion raw modalities dị thể | Input không có cấu trúc chung | Dùng stems/encoders riêng rồi feature fusion |
| Concatenate feature dimensions không cân nhắc | Head bị một modality lớn chi phối | Projection, normalization hoặc gating |
| Late fusion cộng logits chưa calibrate | Nhánh scale lớn lấn át | Calibrate probabilities hoặc học weights trên validation |
| Missing modality thay bằng zero không mask | Zero bị hiểu là quan sát thật | Explicit availability mask/missing embedding |
| Train chỉ với full modalities | Suy giảm mạnh khi thiếu nhánh | Modality dropout/subset training |
| Chỉ báo full-model score | Không biết nhánh nào tạo lợi ích | Unimodal baselines và ablations |
| Dùng test để chọn fusion weights | Leakage | Chọn trên validation |
| Gate weights bị diễn giải như causal importance | Kết luận quá mức | Kết hợp ablation và perturbation tests |

## 16. Thiết kế benchmark fusion công bằng

Khi so sánh early, representation-level và late fusion:

1. Dùng cùng train/validation/test IDs và group/time split.
2. Giữ cùng preprocessing và alignment protocol.
3. Dùng cùng primary metric và class mapping.
4. Tuning budget tương đương.
5. Báo số tham số, training compute và inference cost.
6. Lặp nhiều seeds khi dữ liệu nhỏ hoặc kết quả biến động.
7. Đánh giá đủ modality và missing-modality scenarios.
8. Giữ test set cho báo cáo cuối, không chọn fusion weights trên test.

Các chiến lược có số tham số khác nhau; không nhất thiết ép bằng nhau, nhưng cần báo capacity để người đọc hiểu trade-off.

## 17. Bài tập tự kiểm tra

### Bài 1 — Phân loại fusion

Một hệ thống có hai encoder riêng cho ảnh và văn bản, sau đó concatenate hidden vectors rồi đưa vào classifier.

1. Đây là loại fusion nào?
2. Nếu chỉ kết hợp probabilities từ hai classifier độc lập thì thuộc loại nào?
3. Nếu ghép các sensor channels đã đồng bộ trước shared CNN/MLP thì thuộc loại nào?

### Bài 2 — Chọn kiến trúc

Bạn xây dựng hệ thống nhận diện hoạt động từ video 30 FPS và audio 16 kHz.

1. Vì sao raw early fusion khó thực hiện trực tiếp?
2. Đề xuất một representation-level design.
3. Trong trường hợp nào late fusion là baseline hợp lý?

### Bài 3 — Gated fusion

Một sample có gate weights cho image/audio/text lần lượt là 0,6; 0,3; 0,1.

1. Các trọng số có tổng bằng bao nhiêu?
2. Nếu audio bị missing, cần làm gì với weights?
3. Vì sao không thể kết luận image có tầm quan trọng nhân quả 60%?

### Bài 4 — Cross-attention

Modality A có 20 tokens, modality B có 50 tokens.

1. Attention score matrix có kích thước bao nhiêu khi A queries B keys?
2. Mask có vai trò gì?
3. Vì sao cross-attention có thể tốn bộ nhớ khi cả hai sequence dài?

### Bài 5 — Missing modality

Trong production, camera mất tín hiệu ở 15% samples.

1. Nêu ba chiến lược giúp mô hình hoạt động khi camera thiếu.
2. Vì sao zero input cần availability mask?
3. Thiết kế một robustness evaluation.

### Bài 6 — Late fusion probabilities

Hai classifier cho probabilities:

\[
p_1=[0,8;0,2],\qquad p_2=[0,3;0,7].
\]

Với weights \(w_1=0,75\), \(w_2=0,25\):

1. Tính fused probability.
2. Lớp nào được dự đoán?
3. Nếu classifier thứ hai không có dữ liệu cho sample, trọng số còn lại cần chuẩn hóa thế nào?

### Bài 7 — Ablation

Fusion model đạt macro-F1 0,88; image-only 0,84; text-only 0,86. Khi bỏ text, model còn 0,85.

1. Full fusion cải thiện bao nhiêu so với baseline tốt nhất?
2. Text branch có vẻ đóng góp như thế nào trong ablation này?
3. Vì sao cần lặp seeds và xem per-class metrics?

### Bài 8 — Thiết kế benchmark

Thiết kế thí nghiệm so sánh early, representation và late fusion cho hệ thống dự đoán trạng thái máy từ ảnh camera, âm thanh và sensor time series.

1. Xác định alignment và split để tránh leakage.
2. Chọn một kiến trúc cho mỗi loại fusion.
3. Chọn primary/secondary metrics.
4. Đánh giá missing/noisy modality ra sao?
5. Báo compute, latency và uncertainty như thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Concatenate hidden vectors là representation-level fusion. Kết hợp probabilities là late fusion. Ghép sensor channels đã đồng bộ trước shared model là early fusion.

**Bài 2.** Audio và video khác sampling rate, tensor structure và temporal resolution nên raw concat không tự nhiên. Có thể dùng audio encoder và video encoder, temporal pooling/alignment rồi cross-attention hoặc gated feature fusion. Late fusion hợp lý khi audio/video classifiers độc lập đã mạnh hoặc cần hệ thống modular.

**Bài 3.** Tổng bằng 1. Khi audio missing, loại audio khỏi mask rồi renormalize weights trên image/text. Gate weights phụ thuộc kiến trúc, scale và dữ liệu; chúng không phải phép đo causal importance.

**Bài 4.** Score matrix có shape [20,50] cho một head. Mask loại padding/invalid tokens. Attention cần lưu/tính tương tác theo tích độ dài hai sequence, nên chi phí tăng nhanh khi cả hai dài.

**Bài 5.** Modality dropout, explicit availability mask, subset training hoặc late-fusion fallback. Zero có thể là giá trị hợp lệ nên phải phân biệt missing với observed-zero. Đánh giá đủ camera/audio/sensor, camera missing, từng modality noisy và nhiều pattern kết hợp.

**Bài 6.** Fused probability = \(0,75[0,8;0,2]+0,25[0,3;0,7]=[0,675;0,325]\), dự đoán lớp 1. Nếu classifier 2 missing, renormalize classifier 1 về weight 1.

**Bài 7.** Full fusion hơn baseline tốt nhất 0,02 macro-F1. Bỏ text giảm từ 0,88 xuống 0,85, gợi ý text có đóng góp trong mô hình đã train, nhưng cần cẩn trọng vì ablation retraining/inference masking khác nhau. Seeds và per-class metrics cho biết độ ổn định và nhóm được hưởng lợi.

**Bài 8.** Đồng bộ theo timestamp/window, split theo máy/phiên/thời gian trước khi tạo windows; không để window chồng lấn xuyên split. Early: ghép sensor features đã resample; representation: CNN/audio encoder/temporal encoder rồi gated/cross-attention; late: ba classifiers và calibrated probability fusion. Metrics có macro-F1, AUCPR, calibration và task cost. Test từng modality missing/noisy và combinations. Báo seeds/CI, trainable parameters, training time, latency, throughput và peak memory.

</details>

## 18. Checklist trước khi chọn chiến lược fusion

- [ ] Đã xác định modality, sample IDs, timestamp và alignment requirements.
- [ ] Early, representation-level và late fusion được định nghĩa đúng theo điểm kết hợp.
- [ ] Có unimodal baselines để biết mỗi modality đóng góp gì.
- [ ] Preprocessing/normalization được fit trên train split.
- [ ] Sequence padding đi kèm attention/validity masks.
- [ ] Group/time split ngăn leakage giữa cùng entity hoặc windows chồng lấn.
- [ ] Missing modality được biểu diễn bằng mask/fallback rõ ràng.
- [ ] Đã đánh giá noisy, delayed và missing-modality scenarios.
- [ ] Late-fusion probabilities được calibrate hoặc weights chọn trên validation.
- [ ] Fusion weights/gate không được diễn giải quá mức như causal importance.
- [ ] Có ablation full model, unimodal và leave-one-modality-out.
- [ ] Báo primary metric, subgroup metrics và uncertainty.
- [ ] Báo số tham số, training compute, latency, throughput và memory.
- [ ] Test set không tham gia chọn kiến trúc, weights hoặc hyperparameters.

**Kết luận:** Early fusion kết hợp dữ liệu ở đầu pipeline và phù hợp khi các modality đã đồng bộ, có thể ghép mà vẫn giữ cấu trúc. Representation-level fusion cho phép encoder chuyên biệt học feature rồi kết hợp bằng concatenation, gating hoặc cross-attention; đây là lựa chọn linh hoạt cho modality dị thể. Late fusion kết hợp score/probabilities, dễ modular và chịu missing modality hơn nhưng khó học tương tác sâu. Chọn phương pháp dựa trên alignment, chất lượng từng nguồn, tình huống thiếu dữ liệu và chi phí; xác nhận bằng unimodal baselines, ablation và robustness evaluation.
