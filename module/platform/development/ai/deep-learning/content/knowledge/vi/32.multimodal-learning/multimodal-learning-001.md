# Xác định phương thức, cách căn chỉnh và mục tiêu học chung

> **Chương:** Học đa phương thức  
> **Mô-đun:** AI_DEEP_LEARNING

Học đa phương thức (multimodal learning) kết hợp thông tin từ hai hay nhiều phương thức dữ liệu (modalities), chẳng hạn ảnh, văn bản, âm thanh, video, chuỗi cảm biến và đồ thị. Mỗi phương thức mô tả một khía cạnh khác nhau của cùng đối tượng hoặc sự kiện. Một video có thể chứa khung hình, âm thanh và phụ đề; một hệ thống robot có thể nhận ảnh camera, point cloud, trạng thái khớp và lệnh ngôn ngữ.

Để xây dựng mô hình đa phương thức, cần trả lời ba câu hỏi theo đúng thứ tự. **Ta đang có những phương thức nào và mỗi phương thức mang thông tin gì?** **Các mẫu giữa các phương thức liên hệ với nhau ở cấp nào và được căn chỉnh ra sao?** **Mô hình cần học mục tiêu chung nào để khai thác các quan hệ đó?** Nếu ghép nhầm ảnh với caption, lệch timestamp hoặc ép các phương thức không tương thích vào cùng một vector, mô hình có thể học liên kết sai dù loss vẫn giảm.

Bài học này xây dựng quy trình xác định modality, mô tả alignment (căn chỉnh), chọn cách fusion (hợp nhất) và định nghĩa objective chung. Ví dụ thực hành dùng cặp ảnh-văn bản để học embedding chung bằng contrastive learning, đồng thời mở rộng sang audio-video, chuỗi thời gian, dữ liệu cảm biến và đồ thị.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt modality, sample, view, feature representation và label.
2. Xác định mỗi modality mang thông tin bổ sung hay trùng lặp với modality khác.
3. Phân biệt alignment theo instance, thời gian, không gian, token/region và ngữ nghĩa.
4. Chọn cách căn chỉnh dữ liệu phù hợp với quan hệ giữa các nguồn.
5. Phân biệt early fusion, intermediate fusion, late fusion và shared embedding.
6. Chọn objective chung: supervised prediction, contrastive alignment, matching, reconstruction hoặc kết hợp.
7. Thiết kế mô hình có encoder riêng và projection/fusion modules phù hợp.
8. Xử lý cặp dữ liệu thiếu, lệch, nhiều-positive và false negatives.
9. Triển khai dual encoder ảnh-văn bản và symmetric contrastive loss bằng PyTorch.
10. Đánh giá alignment, retrieval, downstream utility và robustness theo từng modality.

## 1. Modality là gì và cần xác định điều gì?

### 1.1. Khái niệm modality

Modality là một loại hình dữ liệu có cách thu nhận, cấu trúc và đặc tính thống kê riêng. Một đối tượng có thể được quan sát qua nhiều modality:

| Modality | Ví dụ đầu vào | Cấu trúc thường gặp | Thông tin có thể mang |
| --- | --- | --- | --- |
| Ảnh | Ảnh RGB, ảnh y tế, ảnh vệ tinh | Lưới 2D, channels | Hình dạng, màu sắc, bố cục, vật thể |
| Văn bản | Caption, câu hỏi, báo cáo | Token sequence | Khái niệm, quan hệ, ý định, mô tả |
| Âm thanh | Speech, tiếng động, nhạc | Waveform hoặc spectrogram | Nội dung lời nói, người nói, sự kiện âm thanh |
| Video | Chuỗi frames | Không gian 2D + thời gian | Chuyển động, hành động, diễn biến |
| Chuỗi thời gian | Sensor readings, giá, telemetry | Chuỗi giá trị theo timestamp | Xu hướng, chu kỳ, trạng thái động |
| Đồ thị | Mạng xã hội, phân tử, quan hệ thực thể | Nodes, edges, attributes | Cấu trúc liên kết và quan hệ |
| Point cloud | LiDAR, depth sensors | Tập điểm 3D | Hình học và vị trí không gian |

Một modality có thể có nhiều định dạng. Ví dụ âm thanh có thể được biểu diễn bằng waveform, spectrogram hoặc token codec; chúng vẫn xuất phát từ cùng nguồn âm thanh nhưng có đặc tính biểu diễn khác nhau. Cần ghi rõ dạng dữ liệu thực tế đưa vào encoder.

### 1.2. Modality, view và feature không giống nhau

- **Modality:** loại nguồn dữ liệu, ví dụ ảnh hoặc văn bản.
- **View:** một quan sát hoặc biến đổi của cùng mẫu, ví dụ hai crop từ một ảnh.
- **Feature representation:** vector/tensor được encoder tạo ra từ modality.
- **Label/target:** mục tiêu dự đoán được cung cấp cho tác vụ.

Hai ảnh crop từ cùng một ảnh thường là hai views của cùng modality. Ảnh và caption thường là hai modalities khác nhau nhưng có thể mô tả cùng một đối tượng.

### 1.3. Lập hồ sơ cho từng modality

Trước khi thiết kế model, hãy mô tả mỗi modality theo các trường:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| Source | Dữ liệu đến từ cảm biến, hệ thống hay người dùng nào? |
| Unit of observation | Một ảnh, một đoạn audio, một phiên, một node hay một cửa sổ thời gian? |
| Identity key | Khóa nào xác định các quan sát thuộc cùng đối tượng/sự kiện? |
| Timestamp | Có thời điểm thu thập, thời lượng và độ trễ không? |
| Coordinate system | Có tọa độ ảnh, camera, world frame hoặc đơn vị vật lý không? |
| Granularity | Mẫu là toàn bộ tài liệu, câu, frame, token hay segment? |
| Missingness | Modality có thể vắng mặt hoặc không hợp lệ không? |
| Quality | Có confidence, noise level, sensor status hoặc annotation quality không? |
| Availability | Thông tin này có thực sự sẵn có tại thời điểm inference không? |

Ví dụ một mẫu video có:
- Video ID để xác định phiên.
- Timestamp của từng frame.
- Audio track cùng đồng hồ thời gian.
- Subtitle có start/end time.
- Metadata của camera.
- Nhãn hành động ở cấp clip.

Nếu bỏ qua khóa và timestamp, ta có thể ghép nhầm subtitle của clip này với frame của clip khác hoặc ghép đúng clip nhưng sai thời điểm.

### 1.4. Bổ sung hay trùng lặp thông tin?

Các modality có thể:
- **Bổ sung (complementary):** ảnh cho biết hình dạng, văn bản cung cấp tên/ý nghĩa.
- **Trùng lặp (redundant):** hai cảm biến đo gần cùng một đại lượng.
- **Bất đồng (conflicting):** một cảm biến lỗi hoặc caption sai với hình ảnh.
- **Có điều kiện (conditional):** một modality chỉ hữu ích trong một số bối cảnh.

Không nên mặc định càng nhiều modality càng tốt. Nếu một nguồn nhiễu, lỗi hoặc không sẵn có khi triển khai, nó có thể làm mô hình yếu đi. Hãy đánh giá từng modality riêng và cả khi kết hợp.

## 2. Xác định quan hệ và cấp độ alignment

Alignment là quá trình xác định những phần dữ liệu ở các modality khác nhau tương ứng với nhau. Nó có thể là ghép toàn mẫu, đồng bộ theo thời gian, căn chỉnh không gian hoặc liên hệ ngữ nghĩa.

### 2.1. Instance-level alignment

Mỗi mẫu của modality A được ghép với một mẫu của modality B cùng mô tả một đối tượng hoặc sự kiện.

Ví dụ:
- Ảnh sản phẩm ↔ mô tả sản phẩm.
- Bản ghi speech ↔ transcript.
- Video clip ↔ caption toàn clip.
- Bài viết ↔ ảnh minh họa.

Đây là dạng alignment thường dùng cho dual-encoder contrastive learning. Cần có stable pair ID hoặc metadata xác nhận cặp đúng. Cùng một người dùng hay cùng một thư mục không đủ chứng minh hai mẫu là positive.

### 2.2. Temporal alignment

Các modality được đồng bộ theo thời gian:
- Audio với video frames.
- Nhiều cảm biến trên cùng thiết bị.
- Video với subtitle.
- Dữ liệu sinh lý với sự kiện được ghi nhận.

Timestamp có thể khác clock, sampling rate hoặc độ trễ. Một pipeline cần xác định:
1. Clock gốc và timezone/time unit.
2. Offset giữa các nguồn.
3. Sampling interval và timestamp convention (start, center hay end).
4. Chính sách resampling/interpolation.
5. Cửa sổ ghép cặp và tolerance cho phép.
6. Cách xử lý missing/late observations.

Ví dụ, frame video ở 10 Hz và audio feature ở 100 Hz không thể ghép một-một theo index. Cần ánh xạ bằng timestamp hoặc gom audio frames vào cửa sổ tương ứng với mỗi video frame/clip.

### 2.3. Spatial alignment

Alignment không gian cần thiết khi modality dùng tọa độ khác nhau:
- Camera image ↔ LiDAR point cloud.
- Ảnh y tế từ nhiều thiết bị hoặc lát cắt.
- RGB ↔ depth map.
- Robot camera ↔ robot/world coordinates.

Các yếu tố thường cần:
- Camera intrinsics/extrinsics.
- Coordinate transforms.
- Units và axis convention.
- Calibration version.
- Occlusion và field of view.
- Resizing/cropping transform phải cập nhật tọa độ tương ứng.

Sai calibration có thể khiến feature từ hai modality gắn vào những vị trí khác nhau. Loss vẫn có thể giảm bằng shortcut, nhưng mô hình không học đúng correspondence hình học.

### 2.4. Token-, region- hoặc segment-level alignment

Một mẫu có thể cần căn chỉnh ở mức chi tiết hơn:
- Từ/cụm từ ↔ vùng ảnh.
- Phoneme ↔ đoạn waveform.
- Subtitle token ↔ video segment.
- Node ↔ thực thể được nhắc trong văn bản.
- Sensor event ↔ đoạn mô tả trong nhật ký.

Alignment có thể là một-nhiều hoặc nhiều-nhiều. Ví dụ một caption mô tả nhiều vùng trong ảnh; một vùng có thể được nhắc bằng nhiều từ. Khi đó, loss chỉ dùng cặp toàn mẫu có thể chưa đủ để học quan hệ chi tiết.

### 2.5. Semantic alignment

Không phải lúc nào cũng có timestamp hay pair ID chính xác. Ta có thể chỉ biết hai mẫu chia sẻ khái niệm:
- Hai bản mô tả cùng sự kiện nhưng khác câu chữ.
- Audio và video cùng thuộc lớp hành động.
- Nhiều cảm biến phản ánh cùng trạng thái vận hành.
- Một node và một đoạn văn bản cùng nói về một thực thể.

Semantic alignment thường yếu hơn exact pairing. Có thể dùng class labels, metadata, ontology hoặc weak supervision để tạo positive sets; cần ghi rõ nguồn liên kết và độ tin cậy.

### 2.6. Alignment một-một, một-nhiều và nhiều-nhiều

| Quan hệ | Ví dụ | Thiết kế thường dùng |
| --- | --- | --- |
| Một-một | Một ảnh ↔ một mô tả chính | Pairwise contrastive/matching |
| Một-nhiều | Một ảnh ↔ nhiều caption | Multi-positive contrastive hoặc caption aggregation |
| Nhiều-một | Nhiều frames ↔ một clip label | Temporal pooling hoặc sequence encoder |
| Nhiều-nhiều | Audio segments ↔ video segments | Temporal correspondence, cross-attention |
| Weak/partial | Hai mẫu cùng chủ đề nhưng không có cặp chính xác | Weak supervision, group positives, robust objectives |

Ép quan hệ một-nhiều thành một-một bằng cách chọn ngẫu nhiên một positive có thể làm mất thông tin. Ngược lại, coi mọi mẫu cùng class là positive có thể tạo cặp sai nếu class quá rộng.

## 3. Từ alignment tới fusion

Alignment xác định phần dữ liệu nào liên hệ với nhau; fusion quyết định mô hình kết hợp thông tin đó ở đâu và bằng cách nào. Hai khái niệm liên quan nhưng không thay thế nhau.

### 3.1. Early fusion

Ghép dữ liệu hoặc feature ở đầu pipeline trước khi phần lớn mạng xử lý.

Ví dụ:
- Ghép RGB và depth thành channels.
- Ghép nhiều sensor readings đã đồng bộ thành vector.
- Ghép token sequence từ nhiều nguồn theo format chung.

Ưu điểm:
- Mô hình có thể học tương tác sớm giữa các feature.
- Có thể đơn giản về mặt kiến trúc khi dữ liệu đã cùng dạng.

Hạn chế:
- Đòi hỏi alignment tốt từ đầu.
- Khó xử lý modality có sampling rate hoặc cấu trúc khác nhau.
- Một modality missing có thể làm hỏng input chung.
- Feature scale và normalization cần được kiểm soát.

### 3.2. Intermediate fusion

Mỗi modality có encoder riêng; feature ở tầng trung gian được kết hợp bằng concatenation, gating, cross-attention hoặc co-attention.

```text
Image ──> Image encoder ──┐
                          ├── Fusion block ──> Shared representation
Text  ──> Text encoder ───┘
```

Ưu điểm:
- Mỗi encoder học đặc trưng phù hợp modality.
- Fusion module có thể học tương tác có điều kiện.
- Có thể kết hợp token/frame/region-level features.

Hạn chế:
- Cần thiết kế mask cho sequence lengths và missing modalities.
- Cross-attention tốn compute theo độ dài token/patch.
- Alignment yếu có thể làm attention ghép sai phần tử.

### 3.3. Late fusion

Mỗi modality có thể tạo dự đoán riêng; sau đó kết hợp logits, scores hoặc probabilities.

Ví dụ:

$$
\hat y
=
\sum_{m=1}^{M}w_m\hat y^{(m)},
\qquad
\sum_m w_m=1.
$$

Ưu điểm:
- Mỗi modality có thể hoạt động độc lập.
- Dễ thay hoặc bỏ một nhánh.
- Phù hợp khi các encoder đã có năng lực dự đoán tốt.

Hạn chế:
- Tương tác sâu giữa modalities bị hạn chế.
- Score calibration quan trọng.
- Một modality quá tự tin có thể lấn át các modality khác.

### 3.4. Shared embedding space

Mỗi modality có encoder riêng nhưng projection head ánh xạ về cùng không gian vector:

$$
z_m=g_m(f_m(x_m))\in\mathbb R^d.
$$

Các mẫu được căn chỉnh sẽ có embedding gần nhau theo similarity đã chọn. Cách này phù hợp cho:
- Cross-modal retrieval.
- Image-text search.
- Audio-text matching.
- Zero-shot classification qua text prototypes.
- Alignment giữa các modality ở cấp instance.

Shared embedding không bắt buộc phải dùng chung encoder. Thường cần encoder riêng vì ảnh và văn bản có cấu trúc khác nhau. Cái được chia sẻ là không gian biểu diễn và objective alignment.

### 3.5. Chọn fusion theo deployment

Cần hỏi:
- Có phải lúc inference luôn có đủ modalities không?
- Có thể dự đoán khi một sensor bị lỗi không?
- Latency cho phép cross-attention không?
- Cần truy hồi chéo modality hay chỉ dự đoán một label?
- Có cần giải thích modality nào đóng góp?
- Có thể lưu embeddings trước hay phải encode online?

Nếu hệ thống cần hoạt động khi thiếu audio, một kiến trúc chỉ chấp nhận đồng thời image+audio có thể không đáp ứng yêu cầu. Cần train với modality dropout, missingness masks hoặc nhánh dự phòng.

## 4. Chọn mục tiêu học chung

Một objective đa phương thức nên phản ánh quan hệ thực sự giữa modalities và downstream task.

### 4.1. Supervised shared prediction

Khi có nhãn chung $y$, các modality được hợp nhất để dự đoán:

$$
h=\operatorname{Fusion}(h_1,\ldots,h_M),
\qquad
\hat y=g(h),
$$

$$
\mathcal L_{\mathrm{sup}}=\mathcal L(\hat y,y).
$$

Ví dụ:
- Ảnh + báo cáo để phân loại bệnh.
- Audio + video để nhận dạng hành động.
- Cảm biến + log văn bản để dự báo lỗi.
- Text + graph context để phân loại thực thể.

Ưu điểm là objective gắn trực tiếp với tác vụ. Hạn chế là cần nhãn đủ chất lượng; mô hình có thể bỏ qua một modality nếu modality khác đã đủ dự đoán.

### 4.2. Contrastive alignment

Với cặp positive giữa modality A và B, encoder tạo embeddings $z_i^A,z_i^B$. Mục tiêu kéo positive lại gần và phân biệt với cặp không khớp.

Với batch có $N$ cặp một-một, similarity matrix:

$$
S_{ij}=\frac{(z_i^A)^\top z_j^B}{\tau},
$$

trong đó embeddings thường L2-normalized và $\tau$ là temperature. Target cho query A_i là B_i. Loss image-to-text:

$$
\mathcal L_{A\rightarrow B}
=
-\frac{1}{N}\sum_{i=1}^{N}
\log
\frac{\exp(S_{ii})}
{\sum_{j=1}^{N}\exp(S_{ij})}.
$$

Loss chiều ngược:

$$
\mathcal L_{B\rightarrow A}
=
-\frac{1}{N}\sum_{i=1}^{N}
\log
\frac{\exp(S_{ii})}
{\sum_{j=1}^{N}\exp(S_{ji})}.
$$

Symmetric contrastive objective:

$$
\mathcal L_{\mathrm{contrastive}}
=
\frac{1}{2}
\left(
\mathcal L_{A\rightarrow B}
+
\mathcal L_{B\rightarrow A}
\right).
$$

Objective này phù hợp khi batch pairs được ghép đúng. Nếu một ảnh có nhiều caption đúng trong batch, coi các caption còn lại là negatives tạo false negatives; cần multi-positive loss hoặc mask các cặp liên quan đã biết.

### 4.3. Matching objective

Một mô hình matching nhận cặp (A, B) và dự đoán chúng có khớp hay không:

$$
p_\theta(r=1\mid x^A,x^B).
$$

Có thể dùng binary cross entropy với positive và negative pairs. Matching head thường học tương tác chi tiết hơn shared embedding retrieval, nhưng cần tạo negative pairs phù hợp và có thể tốn chi phí đánh giá tất cả cặp.

### 4.4. Reconstruction và masked prediction

Một modality có thể được dự đoán từ modality khác hoặc từ phần còn lại:
- Text-to-image generation.
- Audio conditioned on video.
- Reconstruct masked sensor channels.
- Predict missing modality embeddings.
- Masked token/frame/patch prediction.

Một dạng objective:

$$
\mathcal L_{\mathrm{recon}}
=
\mathbb E
\left[
d\left(
x^B,\,
D_\psi(z^A)
\right)
\right],
$$

trong đó $D_\psi$ là decoder dự đoán modality B từ biểu diễn A. Reconstruction giúp học thông tin chung nhưng có thể khiến mô hình ưu tiên chi tiết low-level thay vì semantics nếu loss không phù hợp.

### 4.5. Joint objective

Có thể kết hợp nhiều mục tiêu:

$$
\mathcal L_{\mathrm{total}}
=
\lambda_{\mathrm{sup}}\mathcal L_{\mathrm{sup}}
+
\lambda_{\mathrm{align}}\mathcal L_{\mathrm{contrastive}}
+
\lambda_{\mathrm{recon}}\mathcal L_{\mathrm{recon}}.
$$

Trọng số cần được chọn bằng validation và theo dõi từng loss. Không cộng trực tiếp các loss khác thang đo mà không kiểm tra gradient contribution.

### 4.6. Objective nào trả lời câu hỏi nào?

| Mục tiêu | Quan hệ được học | Khi phù hợp |
| --- | --- | --- |
| Supervised prediction | Các modality cùng giúp dự đoán target | Có labels và deployment task rõ |
| Contrastive alignment | Các cặp liên quan nằm gần nhau | Retrieval, matching, zero-shot transfer |
| Pair matching | Một cặp có khớp hay không | Reranking hoặc xác minh cặp |
| Cross-modal reconstruction | Một modality dự đoán modality khác | Thiếu modality, generative learning |
| Masked modeling | Dự đoán phần bị che từ context đa nguồn | Pretraining quy mô lớn |
| Joint objective | Kết hợp nhiều quan hệ | Muốn representation vừa align vừa phục vụ task |

Không phải bài toán nào cũng cần shared embedding. Nếu mục tiêu là phân loại sự cố từ nhiều cảm biến, supervised fusion có thể phù hợp hơn. Nếu mục tiêu là tìm caption từ ảnh, contrastive shared embedding trực tiếp hơn.

## 5. Ví dụ: ảnh và văn bản được căn chỉnh theo cặp

Ta có dataset gồm các cặp (image, caption). Mỗi ảnh có thể có một caption chính trong ví dụ đơn giản. Mục tiêu là:
- Image encoder tạo vector ảnh.
- Text encoder tạo vector văn bản.
- Projection heads ánh xạ cả hai sang cùng embedding dimension.
- Contrastive loss xếp caption đúng cao hơn caption khác trong batch và ngược lại.

### 5.1. Kiến trúc dual encoder

Một helper đơn giản để lấy vector pooled từ output của encoder:

```python
import torch


def pooled_encoder_features(output, attention_mask=None):
    if isinstance(output, torch.Tensor):
        return output

    pooled = getattr(output, "pooler_output", None)
    if pooled is not None:
        return pooled

    tokens = getattr(output, "last_hidden_state", None)
    if tokens is not None:
        if attention_mask is None:
            # Quy ước phổ biến với encoder có CLS token.
            return tokens[:, 0]

        mask = attention_mask.unsqueeze(-1).to(tokens.dtype)
        return (
            (tokens * mask).sum(dim=1)
            / mask.sum(dim=1).clamp_min(1)
        )

    raise TypeError(
        "Cần tensor pooled hoặc output có pooler_output/last_hidden_state"
    )
```

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class ImageTextDualEncoder(nn.Module):
    def __init__(
        self,
        image_encoder,
        text_encoder,
        image_dim,
        text_dim,
        projection_dim=256,
    ):
        super().__init__()
        self.image_encoder = image_encoder
        self.text_encoder = text_encoder

        self.image_projection = nn.Linear(
            image_dim,
            projection_dim,
            bias=False,
        )
        self.text_projection = nn.Linear(
            text_dim,
            projection_dim,
            bias=False,
        )

        self.logit_scale = nn.Parameter(
            torch.tensor(1.0 / 0.07).log()
        )

    def forward(self, images, input_ids, attention_mask):
        image_features = pooled_encoder_features(
            self.image_encoder(images)
        )
        text_features = pooled_encoder_features(
            self.text_encoder(
                input_ids=input_ids,
                attention_mask=attention_mask,
            ),
            attention_mask=attention_mask,
        )

        image_embeddings = F.normalize(
            self.image_projection(image_features),
            dim=-1,
        )
        text_embeddings = F.normalize(
            self.text_projection(text_features),
            dim=-1,
        )

        # Giới hạn scale để tránh logits tăng không kiểm soát.
        scale = self.logit_scale.exp().clamp(max=100.0)

        return image_embeddings, text_embeddings, scale
```

Đây là wrapper minh họa. Encoder ảnh phải trả về vector [batch, image_dim]; encoder văn bản phải trả về pooled vector [batch, text_dim]. Helper ưu tiên pooler_output; nếu chỉ có last_hidden_state, nó dùng CLS token cho ảnh và attention-mask-aware mean pooling cho văn bản. Với kiến trúc không có CLS token hoặc có pooling convention riêng, hãy thay helper theo model card. Nếu image encoder trả feature map, cần global pooling trước projection.

### 5.2. Symmetric contrastive loss

```python
def symmetric_contrastive_loss(
    image_embeddings,
    text_embeddings,
    logit_scale,
):
    if (
        image_embeddings.ndim != 2
        or text_embeddings.ndim != 2
        or image_embeddings.shape != text_embeddings.shape
    ):
        raise ValueError(
            "Hai embedding phải là ma trận 2D cùng shape sau projection"
        )

    batch_size = image_embeddings.size(0)
    if batch_size < 2:
        raise ValueError("Cần ít nhất 2 cặp trong batch để có negatives")

    logits = logit_scale * (
        image_embeddings @ text_embeddings.T
    )
    targets = torch.arange(
        batch_size,
        device=logits.device,
    )

    image_to_text = F.cross_entropy(logits, targets)
    text_to_image = F.cross_entropy(logits.T, targets)

    return 0.5 * (image_to_text + text_to_image)
```

Đường chéo logits là positive pairs vì image và caption được giữ cùng thứ tự. Mọi phần tử ngoài đường chéo được coi là negatives trong ví dụ một-positive-per-image. Nếu batch có duplicate images, nhiều caption đúng hoặc các ảnh cùng một sự kiện, cần mask/multi-positive targets thay vì mặc định mọi cặp ngoài đường chéo là negative.

### 5.3. Một training step

Giả sử batch từ DataLoader có:
- images: tensor ảnh.
- input_ids: token IDs.
- attention_mask: mask token hợp lệ.

```python
def train_image_text_step(
    model,
    batch,
    optimizer,
    device,
):
    model.train()

    images = batch["images"].to(device)
    input_ids = batch["input_ids"].to(device)
    attention_mask = batch["attention_mask"].to(device)

    image_z, text_z, scale = model(
        images,
        input_ids,
        attention_mask,
    )

    loss = symmetric_contrastive_loss(
        image_z,
        text_z,
        scale,
    )

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

    return {
        "loss": float(loss.detach()),
        "logit_scale": float(scale.detach()),
    }
```

Trong pipeline thực tế, cần áp dụng image preprocessing và tokenizer đúng với pretrained encoders. Nếu một ảnh có nhiều captions, dataset có thể lấy một caption ngẫu nhiên mỗi epoch, nhưng validation/test cần relevance judgments phản ánh tất cả caption đúng.

### 5.4. Đánh giá cross-modal retrieval

Sau khi học embedding chung:
- Image-to-text: ảnh query, tìm caption gần nhất.
- Text-to-image: caption query, tìm ảnh gần nhất.

Với embeddings đã normalize, similarity matrix là phép nhân ma trận. Có thể báo Recall@1, Recall@5, Recall@10 và mean reciprocal rank. Nếu một ảnh có nhiều caption đúng, relevance phải đánh dấu toàn bộ caption đó; không đánh giá chỉ theo index đường chéo.

Ví dụ tính Recall@K cho trường hợp mỗi query có một positive index:

```python
@torch.no_grad()
def paired_recall_at_k(
    query_embeddings,
    gallery_embeddings,
    ks=(1, 5, 10),
):
    query = F.normalize(query_embeddings, dim=-1)
    gallery = F.normalize(gallery_embeddings, dim=-1)

    if (
        query.ndim != 2
        or gallery.ndim != 2
        or query.size(0) == 0
        or gallery.size(0) == 0
        or query.size(1) != gallery.size(1)
    ):
        raise ValueError("Query/gallery phải là ma trận embedding không rỗng, cùng dimension")
    if query.size(0) != gallery.size(0):
        raise ValueError(
            "Ví dụ paired retrieval giả định hai tập có cùng số cặp"
        )
    if not ks or min(ks) < 1 or max(ks) > gallery.size(0):
        raise ValueError("Mỗi K phải nằm trong [1, gallery_size]")

    scores = query @ gallery.T
    targets = torch.arange(
        query.size(0),
        device=query.device,
    )

    max_k = max(ks)
    top_indices = scores.topk(max_k, dim=1).indices

    result = {}
    for k in ks:
        hits = (
            top_indices[:, :k] == targets[:, None]
        ).any(dim=1)
        result[f"recall_at_{k}"] = float(hits.float().mean())

    return result
```

Hàm này chỉ đúng với một positive được ghép theo cùng index. Với multi-caption hoặc nhiều positive, hãy truyền relevance matrix và kiểm tra query có ít nhất một positive trong gallery. Không được dùng test labels để điều chỉnh encoder hoặc temperature.

## 6. Căn chỉnh khi dữ liệu không khớp hoàn hảo

### 6.1. Missing modalities

Một số mẫu có thể thiếu một modality:
- Video không có audio.
- Sensor bị mất gói tin.
- Một ảnh không có caption.
- Một phiên không có transcript.

Các lựa chọn:
- Train trên các cặp có đủ modalities cho objective alignment.
- Dùng mask để chỉ tính loss ở modality hiện có.
- Modality dropout để mô hình học chịu được thiếu nguồn.
- Distillation từ mô hình đủ modality sang mô hình ít modality.
- Dùng modality-specific fallback hoặc late fusion.

Không thay dữ liệu thiếu bằng tensor zero rồi coi đó là quan sát bình thường nếu model không được huấn luyện để phân biệt missingness. Cần có availability mask hoặc missing token phù hợp.

### 6.2. Noisy pairing và weak alignment

Cặp dữ liệu có thể không hoàn toàn đúng:
- Caption mô tả một phần ảnh.
- Transcript có lỗi nhận dạng.
- Sensor timestamp lệch.
- Metadata ghép nhầm record.
- Video clip chứa nhiều sự kiện nhưng label chỉ mô tả một sự kiện.

Có thể:
- Loại các cặp chất lượng thấp theo rule độc lập.
- Gán confidence weight cho pair.
- Dùng robust loss hoặc soft targets.
- Dùng nhiều positive candidates.
- Kiểm tra mẫu khó bằng human audit.
- Đánh giá theo confidence/quality buckets.

Nếu confidence được tạo từ nhãn test hoặc kết quả của model đang đánh giá, cần tránh leakage trong cách lọc cặp.

### 6.3. Temporal alignment không chính xác

Với audio-video, timestamp có thể lệch do:
- Audio/video start offset.
- Frame dropping.
- Variable frame rate.
- Buffering hoặc sensor latency.
- Clock drift.

Một quy trình:
1. Chuẩn hóa timestamp về cùng time base.
2. Ước lượng offset trên calibration/metadata hợp lệ.
3. Đồng bộ hoặc resample theo mục tiêu.
4. Chọn tolerance window.
5. Tạo positive pairs trong cửa sổ đó.
6. Kiểm tra alignment bằng một tập mẫu thủ công.

Không dùng tương lai nếu downstream task là dự đoán online tại thời điểm hiện tại. Temporal alignment trong training phải tôn trọng thông tin có sẵn tại inference.

### 6.4. Multi-positive và false negatives

Trong batch contrastive đơn giản, các cặp ngoài đường chéo được coi là negatives. Điều đó sai khi:
- Nhiều captions cùng mô tả một ảnh.
- Hai ảnh khác nhau cùng thể hiện một đối tượng cần xem là positive.
- Nhiều sensor windows cùng thuộc một event.
- Các đoạn audio khác nhau cùng speaker/semantic content.

Có thể xây positive mask $P_{ij}$ từ metadata. Một objective multi-positive có thể tăng tổng xác suất trên mọi positives:

$$
\mathcal L_i
=
-\log
\frac{
\sum_{j\in P(i)}
\exp(S_{ij})
}{
\sum_{j\in C(i)}
\exp(S_{ij})
}.
$$

Cần định nghĩa $P(i)$ và $C(i)$ cẩn thận; positive set quá rộng sẽ kéo những mẫu chỉ liên quan lỏng lẻo lại gần nhau.

### 6.5. Một modality lấn át modality khác

Một encoder có thể mạnh hơn, dữ liệu sạch hơn hoặc có nhiều thông tin dự đoán hơn. Dấu hiệu:
- Bỏ một modality nhưng metric gần như không đổi.
- Fusion model chỉ dựa vào một nhánh.
- Modality yếu có gradient nhỏ hoặc representation ít thay đổi.
- Performance sụt mạnh khi modality mạnh bị thiếu.

Cách kiểm tra:
- Train/evaluate từng modality riêng.
- Modality ablation: bỏ từng nhánh ở inference.
- Modality dropout trong training.
- Kiểm tra calibration và feature scale.
- Báo metric theo từng điều kiện availability.

## 7. Tránh leakage trong dữ liệu đa phương thức

Leakage thường xảy ra qua ID, thời gian hoặc source overlap:
- Cùng video xuất hiện dưới nhiều clip ở train và test.
- Caption gần trùng từ cùng tài liệu nằm ở hai split.
- Các audio segments từ cùng recording bị chia ngẫu nhiên.
- Cùng bệnh nhân/thiết bị xuất hiện ở hai tập khi mục tiêu là unseen entity.
- Ảnh và metadata được tạo từ nhãn target.
- Future sensor values được dùng để căn chỉnh mẫu dự báo quá khứ.

Quy trình an toàn:
1. Xác định unit of generalization: người, thiết bị, video, session, document, graph hoặc thời gian.
2. Split theo unit đó trước khi tạo crops, windows, chunks và augmentations.
3. Giữ source IDs để audit overlap.
4. Fit normalization/tokenizer adaptation hoặc feature transforms chỉ trên vùng được phép.
5. Định nghĩa modality availability theo deployment.
6. Dùng validation để chọn alignment tolerance, loss weights và model config.
7. Chỉ dùng test một lần để báo cáo cuối.

Trong contrastive learning, test labels có thể dùng để đánh giá retrieval relevance sau khi encoder đã khóa. Chúng không được dùng để chọn positive pairs trong training hoặc điều chỉnh model.

## 8. Đánh giá mô hình đa phương thức

### 8.1. Đánh giá từng modality riêng

Trước khi đánh giá fusion, cần baseline từng modality:
- Image-only.
- Text-only.
- Audio-only.
- Sensor-only.
- Graph-only.

Điều này cho biết mỗi nguồn mang bao nhiêu tín hiệu. Nếu model đa phương thức không vượt modality mạnh nhất, cần xem alignment/fusion có thực sự giúp không.

### 8.2. Đánh giá alignment

Tùy mục tiêu:
- Cross-modal Recall@K/MRR/mAP.
- Positive-vs-negative similarity gap.
- Pair matching AUROC/AUPRC.
- Temporal localization error.
- Region-token alignment accuracy.
- Retrieval coverage theo modality/domain.

Không dùng một metric retrieval để tuyên bố alignment không gian chính xác; mỗi loại alignment cần metric phù hợp.

### 8.3. Đánh giá downstream utility

Nếu mục tiêu là dự đoán:
- Classification: accuracy, macro-F1, AUROC/PR-AUC.
- Regression: MAE/RMSE.
- Detection/segmentation: mAP, IoU/Dice.
- Forecasting: MAE/RMSE theo horizon.
- Graph tasks: metric theo node/graph/link protocol.

Báo metric từng task và từng modality availability condition.

### 8.4. Robustness và modality ablation

Đánh giá:
- Khi một modality bị thiếu.
- Khi audio có noise hoặc sensor có dropout.
- Khi timestamp lệch trong tolerance hợp lý.
- Khi ảnh bị blur/occlusion.
- Khi text có typo hoặc truncation.
- Khi một domain/site thay đổi.

Ablation:
- Full modalities.
- Bỏ modality A.
- Bỏ modality B.
- Chỉ modality A.
- Chỉ modality B.
- Fusion khác nhau.

Nếu performance giảm mạnh khi thiếu một modality, cần cân nhắc fallback, modality dropout hoặc model chuyên biệt.

### 8.5. Báo cáo theo nhóm và độ bất định

Chênh lệch performance có thể bị che bởi trung bình:
- Theo domain, sensor, site hoặc device.
- Theo class/event.
- Theo pair quality/alignment confidence.
- Theo mức missingness.
- Theo độ dài clip/sequence.
- Theo số positive candidates.

Chạy nhiều seeds/splits khi phù hợp, báo mean/std hoặc confidence intervals. Nếu mẫu cùng source phụ thuộc nhau, bootstrap theo source group thay vì coi từng crop/frame là độc lập.

## 9. Thiết kế thí nghiệm và ablation

Một thí nghiệm có thể đi theo trình tự:

1. Xây baseline từng modality.
2. Xác minh pair IDs/timestamps/calibration trên mẫu thủ công.
3. Train shared-embedding contrastive model hoặc supervised fusion baseline.
4. So sánh early/intermediate/late fusion nếu phù hợp.
5. Ablate từng modality.
6. Thử missing-modality và noisy-alignment conditions.
7. Đánh giá retrieval/alignment và downstream task.
8. Báo compute, latency, memory và độ ổn định.

Bảng kết quả mẫu:

| Model | Image-only metric | Text-only metric | Multimodal metric | Missing-modality metric |
| --- | ---: | ---: | ---: | ---: |
| Single modality A | ... | — | — | ... |
| Single modality B | — | ... | — | ... |
| Late fusion | ... | ... | ... | ... |
| Shared embedding | ... | ... | ... | ... |
| Cross-attention fusion | ... | ... | ... | ... |

Đây là khung báo cáo, không phải kết quả thực nghiệm. Metric cần thay theo tác vụ; không đặt accuracy cạnh Recall@K rồi so trực tiếp.

### 9.1. Câu hỏi ablation

- Alignment chính xác hơn có cải thiện không?
- Dùng timestamp tolerance khác nhau ảnh hưởng ra sao?
- Một modality có thực sự đóng góp?
- Multi-positive loss có giảm false negatives?
- Modality dropout có giúp khi deployment thiếu nguồn?
- Early fusion có tốt hơn late fusion trong cùng compute budget?
- Objective contrastive có cải thiện downstream so với supervised-only không?

Mỗi thí nghiệm nên thay một yếu tố có chủ đích, giữ split và evaluation protocol cố định.

## 10. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Contrastive loss giảm nhưng retrieval kém | Pair IDs sai hoặc false negatives | Audit pairs, positive masks và relevance |
| Image-text similarity cao cho mọi cặp | Embedding collapse hoặc temperature/normalization lỗi | Kiểm tra variance, similarity distribution và gradients |
| Một modality không đóng góp | Encoder yếu, data thiếu hoặc fusion bị lấn át | Single-modality baselines và modality ablation |
| Audio-video alignment kém | Offset/clock drift/frame rate không được xử lý | Đồng bộ timestamp và kiểm tra calibration |
| Model chỉ hoạt động khi đủ modalities | Không train với missingness | Modality dropout, masks và fallback |
| Kết quả tốt trên random split, kém source split | Source overlap/near duplicates | Group split theo source IDs |
| Fusion model overfit | Quá nhiều tham số hoặc dữ liệu paired ít | Regularization, frozen encoders, late fusion |
| Matching head tốt nhưng retrieval kém | Reranker không thay thế candidate retrieval | Đánh giá retrieval stage riêng |
| Một modality bị nhiễu làm output sụp | Model phụ thuộc quá mức vào modality đó | Noise augmentation, gating hoặc uncertainty-aware fusion |
| Region/token alignment sai | Chỉ có clip-level pairing | Thu thập fine-grained correspondence hoặc weak labels |
| Temporal model nhìn thấy tương lai | Window alignment dùng timestamp tương lai | Enforce availability cutoff |
| Metric tổng thể tốt nhưng một domain kém | Domain imbalance hoặc sensor shift | Báo group metrics và domain adaptation |

## 11. Checklist thiết kế multimodal learning

### Modality
- [ ] Liệt kê tất cả modalities và định dạng đầu vào.
- [ ] Xác định unit of observation, source ID và availability time.
- [ ] Ghi rõ mỗi modality bổ sung/trùng lặp thông tin gì.
- [ ] Xác định modality có thể missing hoặc noisy không.

### Alignment
- [ ] Chọn instance-, temporal-, spatial-, token/region- hay semantic alignment.
- [ ] Kiểm tra pair IDs/timestamps/calibration.
- [ ] Xác định one-to-one, one-to-many hay many-to-many.
- [ ] Định nghĩa tolerance, confidence và positive set.
- [ ] Audit false negatives và weak pairs.

### Fusion và objective
- [ ] Chọn early, intermediate, late fusion hoặc shared embedding.
- [ ] Mỗi modality có encoder/preprocessing phù hợp.
- [ ] Objective phản ánh downstream task và alignment.
- [ ] Cân bằng loss và theo dõi gradient contribution.
- [ ] Có mask/strategy cho missing modalities.

### Đánh giá
- [ ] Có single-modality baselines.
- [ ] Đánh giá alignment và downstream utility riêng.
- [ ] Có modality ablation và missing-modality tests.
- [ ] Split theo source/entity/time trước augmentation.
- [ ] Báo group metrics, nhiều seeds và compute/latency.

## 12. Bài tập tự kiểm tra

### Bài 1 — Xác định modalities

Một hệ thống giám sát nhà máy thu thập camera video, audio, nhiệt độ và vibration sensor. Hãy liệt kê modality, unit of observation, identity key và thông tin bổ sung mà mỗi nguồn mang lại.

### Bài 2 — Chọn alignment

Một video dài 10 phút có audio track và phụ đề với timestamp. Mục tiêu là nhận diện sự kiện âm thanh trong từng đoạn 2 giây. Nên dùng loại alignment nào? Cần xử lý những vấn đề timestamp nào?

### Bài 3 — Một ảnh nhiều caption

Một ảnh có 5 caption đúng. Nếu dùng batch contrastive một-positive-per-image và 4 caption còn lại xuất hiện như negatives, vấn đề gì xảy ra? Nêu một cách sửa.

### Bài 4 — Chọn fusion

Một thiết bị có camera RGB và depth map đã calibration theo từng pixel. So sánh early fusion với intermediate fusion. Khi nào ghép channels là hợp lý?

### Bài 5 — Chọn objective

Một ứng dụng cần tìm caption phù hợp với ảnh trong gallery lớn. Contrastive shared embedding hay supervised classification head phù hợp trực tiếp hơn? Nêu lý do và metric đánh giá.

### Bài 6 — Missing modality

Trong production, audio thường mất gói nhưng video vẫn có. Hãy đề xuất cách huấn luyện và đánh giá để mô hình vẫn hoạt động khi thiếu audio.

### Bài 7 — Leakage

Một dataset gồm nhiều clip cắt từ cùng video gốc. Nhóm nghiên cứu random split theo clip rồi train video-text contrastive model. Vì sao retrieval test có thể lạc quan? Nên split theo đơn vị nào?

### Bài 8 — Modality dominance

Fusion model đạt điểm gần bằng image-only model, và bỏ text ở inference gần như không đổi kết quả. Hãy nêu các giả thuyết và thí nghiệm để xác định text có đóng góp thực sự không.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Video là modality không gian-thời gian, unit có thể là clip/frame; audio là waveform/segment; nhiệt độ và vibration là time series. Identity key nên là machine/session/event ID; timestamp đồng bộ theo cùng time base. Video cho bối cảnh trực quan, audio cho âm thanh bất thường, nhiệt độ cho trạng thái nhiệt, vibration cho rung động cơ học.

**Bài 2:** Temporal alignment ở cấp segment. Cần chuẩn hóa clock/timezone, offset audio-video, frame rate, subtitle start/end times, sampling interval và tolerance window. Căn các segment 2 giây theo timestamp, không theo index nếu sampling rates khác nhau.

**Bài 3:** Các caption cùng ảnh là false negatives dù đều đúng. Dùng multi-positive contrastive loss, positive mask hoặc lấy nhiều caption làm positives cho cùng image.

**Bài 4:** Early fusion ghép RGB và depth channels sau calibration; hợp lý khi hai tensor cùng grid và transform đồng bộ. Intermediate fusion dùng encoder riêng rồi kết hợp feature, linh hoạt hơn khi chất lượng/độ phân giải hoặc missingness khác nhau.

**Bài 5:** Contrastive shared embedding phù hợp trực tiếp với cross-modal retrieval vì có thể index gallery embeddings và xếp hạng theo similarity. Đánh giá Recall@K, mAP/MRR và query coverage; classification head chỉ phù hợp nếu bài toán là chọn trong tập class cố định.

**Bài 6:** Dùng modality availability mask, modality dropout hoặc training batches có lúc thiếu audio; có thể có video-only fallback. Đánh giá full, audio-missing và noise/dropout conditions; báo metric từng nhóm.

**Bài 7:** Clip từ cùng video chia qua train/test có nội dung gần trùng, khiến encoder thấy source của test trong pretraining. Split theo video gốc hoặc source session trước khi cắt clip và tạo augmentation.

**Bài 8:** Text có thể không chứa thông tin bổ sung, alignment sai, text encoder yếu hoặc loss/gradient bị image branch chi phối. Thử text-only baseline, kiểm tra pair quality, shuffle text làm negative control, ablate text khi train/inference và đo theo các nhóm chỉ text mới cung cấp thông tin.

</details>

## 13. Tài liệu tham khảo

- [Learning Transferable Visual Models From Natural Language Supervision (CLIP)](https://arxiv.org/abs/2103.00020): contrastive alignment giữa ảnh và văn bản.
- [Multimodal Machine Learning: A Survey and Taxonomy](https://arxiv.org/abs/1705.09406): taxonomy về representation, alignment, fusion và co-learning.
- [Multimodal Machine Learning: A Brief Overview](https://arxiv.org/abs/1912.12711): tổng quan các vấn đề và hướng tiếp cận đa phương thức.
- [ViLBERT: Pretraining Task-Agnostic Visiolinguistic Representations](https://arxiv.org/abs/1908.02265): tương tác giữa image regions và text tokens qua co-attention.
- [Learning Joint 2D-3D Representations for Depth Completion](https://arxiv.org/abs/1803.06186): ví dụ kết hợp thông tin ảnh và hình học độ sâu.
- [PyTorch](https://pytorch.org/docs/stable/index.html): tensor, autograd, data loading và training.

Thư viện và kiến trúc không thể tự xác định cặp dữ liệu đúng. Identity keys, timestamp, calibration, relevance và modality availability phải được định nghĩa từ quy trình thu thập và yêu cầu triển khai.

## Tổng kết

Thiết kế multimodal learning bắt đầu bằng việc xác định modalities và vai trò thông tin của từng nguồn. Sau đó chọn cấp alignment phù hợp: instance, temporal, spatial, token/region hoặc semantic. Khi correspondence đã rõ, ta mới chọn cách fusion như early, intermediate, late fusion hoặc shared embedding, rồi định nghĩa objective chung phù hợp với retrieval, prediction, matching hay reconstruction.

Một mô hình đa phương thức chỉ có ích khi các nguồn được ghép đúng và đóng góp vào mục tiêu. Hãy xây single-modality baselines, audit alignment, xử lý missingness/false negatives, split theo source trước augmentation và đánh giá cả khi một modality suy giảm hoặc vắng mặt. Loss giảm là tín hiệu tối ưu hóa; bằng chứng cuối cùng phải đến từ alignment metrics và downstream performance trong điều kiện triển khai thực tế.

