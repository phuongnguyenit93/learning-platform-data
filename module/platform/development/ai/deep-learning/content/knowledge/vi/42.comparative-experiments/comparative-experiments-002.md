# So sánh MLP, CNN và Transformer trên bài toán ảnh phù hợp

Trong **AI_DEEP_LEARNING**, MLP, CNN và Transformer biểu diễn ảnh theo những cách khác nhau. MLP làm phẳng ảnh thành vector; CNN khai thác cấu trúc không gian bằng tích chập và chia sẻ trọng số; Vision Transformer (ViT) chia ảnh thành patch tokens rồi dùng self-attention để học quan hệ giữa các vùng ảnh.

Không có kiến trúc tốt nhất cho mọi bài toán. MLP là baseline đơn giản; CNN thường hiệu quả với dữ liệu ảnh vừa và nhỏ nhờ inductive bias về tính cục bộ; Transformer có khả năng mô hình hóa quan hệ toàn cục và thường phát huy tốt khi có dữ liệu lớn, pretraining hoặc regularization phù hợp. So sánh đúng cần xét đồng thời chất lượng dự đoán, dữ liệu, chi phí tính toán, bộ nhớ và mục tiêu triển khai.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cách MLP, CNN và Vision Transformer biểu diễn ảnh.
2. Phân tích inductive bias và mức phụ thuộc dữ liệu của từng kiến trúc.
3. Ước lượng độ phức tạp tham số, tính toán và bộ nhớ.
4. Chọn kiến trúc phù hợp với bài toán ảnh và điều kiện triển khai.
5. Thiết kế phép so sánh công bằng giữa các kiến trúc.
6. Phân biệt huấn luyện từ đầu với pretrained fine-tuning.
7. Đánh giá accuracy, F1, robustness, latency, throughput và memory.
8. Dùng giao diện PyTorch thống nhất để huấn luyện các mô hình.
9. Phân tích kết quả, ablation và sai khác giữa các seed.
10. Đưa ra kết luận có giới hạn và có thể tái lập.

## 1. Ba cách biểu diễn ảnh

### 1.1. MLP: xem ảnh như vector

Với ảnh RGB kích thước \(H\times W\), đầu vào có \(D=3HW\) giá trị. MLP làm phẳng tensor ảnh thành vector:

\[
x\in\mathbb{R}^{3\times H\times W}
\longrightarrow
\operatorname{vec}(x)\in\mathbb{R}^{3HW}.
\]

Một tầng fully connected thực hiện:

\[
h=\sigma(Wx+b).
\]

Mỗi neuron ở tầng kế tiếp có thể kết nối với mọi phần tử đầu vào. MLP không mã hóa tường minh cấu trúc lân cận của pixel hoặc tính tương đương khi vật thể dịch chuyển trong ảnh.

**Ưu điểm**

- Kiến trúc và cách triển khai đơn giản.
- Là baseline hữu ích để kiểm tra pipeline dữ liệu và huấn luyện.
- Có thể học quan hệ toàn cục qua nhiều tầng dense.
- Phù hợp với ảnh nhỏ, bài toán đơn giản hoặc dữ liệu đã biến đổi thành vector đặc trưng.

**Hạn chế**

- Tầng đầu tiên có thể có rất nhiều tham số.
- Làm phẳng ảnh làm mất cấu trúc không gian tường minh.
- Thường cần nhiều dữ liệu để tự học quy luật cục bộ mà CNN có sẵn.
- Khi tăng độ phân giải, kích thước đầu vào và chi phí tầng dense tăng nhanh.

MLP ở đây là mạng fully connected trên ảnh đã flatten. Nó khác MLP-Mixer, vốn trộn thông tin theo chiều token và channel sau khi chia ảnh thành patch.

### 1.2. CNN: khai thác cấu trúc cục bộ

CNN sử dụng convolution filters để xử lý các vùng lân cận. Một convolution 2D có dạng:

\[
Y_{o,i,j}=
\sum_{c=1}^{C_{\mathrm{in}}}
\sum_{u,v}
K_{o,c,u,v}X_{c,i+u,j+v}.
\]

Các filter được chia sẻ trên mọi vị trí không gian. Điều này tạo ra hai inductive bias quan trọng:

- **Local connectivity:** một filter quan sát vùng lân cận.
- **Weight sharing:** cùng filter được áp dụng ở nhiều vị trí.

Các tầng sâu hơn kết hợp đặc trưng từ vùng lớn hơn. Pooling hoặc stride giảm kích thước feature maps, còn residual connections giúp xây mạng sâu.

**Ưu điểm**

- Khai thác tính cục bộ và cấu trúc không gian tự nhiên của ảnh.
- Chia sẻ trọng số giúp số tham số ít phụ thuộc vào độ phân giải đầu vào.
- Thường có hiệu quả dữ liệu tốt khi huấn luyện từ đầu trên tập ảnh vừa hoặc nhỏ.
- Có nhiều kiến trúc và công cụ triển khai đã trưởng thành.

**Hạn chế**

- Receptive field cần đủ sâu hoặc có cơ chế đặc biệt để kết hợp quan hệ xa.
- Inductive bias cục bộ có thể không tối ưu cho mọi quan hệ toàn cục.
- Hiệu quả phụ thuộc depth, width, stride, normalization và receptive field.

### 1.3. Transformer cho ảnh: Vision Transformer

Vision Transformer (ViT) chia ảnh thành các patch không chồng lấn, thường có kích thước \(P\times P\). Mỗi patch được flatten và chiếu tuyến tính thành một token embedding. Thêm positional embeddings để giữ thông tin vị trí, sau đó đưa chuỗi token qua Transformer encoder.

Với ảnh vuông \(H\times H\), số patch là:

\[
N=\left(\frac{H}{P}\right)^2.
\]

Một token đặc biệt [CLS] có thể được thêm vào để tổng hợp thông tin cho phân loại. Self-attention cho phép mỗi token kết hợp thông tin từ các token khác:

\[
\operatorname{Attention}(Q,K,V)=
\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.
\]

**Ưu điểm**

- Mô hình hóa quan hệ giữa các vùng ảnh ở phạm vi toàn cục.
- Có thể học biểu diễn linh hoạt khi có dữ liệu và quy trình huấn luyện phù hợp.
- Transfer learning từ mô hình pretrained quy mô lớn thường đem lại lợi thế.
- Dễ kết hợp với các thành phần Transformer khác trong hệ thống đa phương thức.

**Hạn chế**

- ViT cơ bản ít có inductive bias về tính cục bộ và dịch chuyển hơn CNN.
- Huấn luyện từ đầu trên dữ liệu nhỏ có thể kém hiệu quả nếu thiếu augmentation/regularization phù hợp.
- Self-attention có chi phí tăng theo bình phương số token.
- Patch size, resolution, positional embedding và training recipe ảnh hưởng lớn đến kết quả.

Trong bài này, Transformer cho ảnh chủ yếu chỉ ViT dùng patch tokens. Hybrid CNN-Transformer và hierarchical vision transformers là biến thể riêng, cần ghi rõ khi so sánh.

## 2. So sánh inductive bias và khả năng học biểu diễn

| Thuộc tính | MLP trên ảnh flatten | CNN | Vision Transformer |
|---|---|---|---|
| Đơn vị đầu vào | Pixel/vector | Feature maps | Patch tokens |
| Cấu trúc cục bộ | Không mã hóa tường minh | Có qua convolution | ViT cơ bản học từ dữ liệu |
| Chia sẻ trọng số theo vị trí | Không ở tầng dense đầu tiên | Có trong convolution | Có projection/attention nhưng không tương đương convolution |
| Quan hệ toàn cục | Qua nhiều tầng dense | Qua depth/receptive field | Qua self-attention |
| Nhạy với độ phân giải | Tầng đầu phụ thuộc số pixel | Weights thường ít phụ thuộc resolution | Số token và attention cost phụ thuộc resolution/patch |
| Dữ liệu huấn luyện từ đầu | Cần kiểm soát capacity | Thường mạnh trên tập vừa/nhỏ | Có thể cần nhiều dữ liệu/regularization |
| Transfer learning | Ít phổ biến hơn trong vision hiện đại | Rất phổ biến | Rất phổ biến |
| Ứng dụng tiêu biểu | Baseline đơn giản | Classification, detection/segmentation backbone | Classification quy mô lớn, pretrained vision backbone |

### 2.1. Dịch chuyển và biến đổi hình học

Phép convolution có tính tương đương dịch chuyển trên lưới không gian khi bỏ qua hiệu ứng biên. Padding, stride và pooling có thể làm tính chất này chỉ còn gần đúng hoặc thay đổi cách biểu diễn vị trí; pooling có thể tăng tính ổn định với một số dịch chuyển nhỏ nhưng cũng làm mất thông tin vị trí.

MLP không có cơ chế tương đương dịch chuyển tự nhiên. Một vật thể dịch vài pixel có thể tạo vector đầu vào rất khác.

ViT dùng positional embeddings nên biểu diễn vị trí tường minh. Attention có thể học quan hệ xa, nhưng tính ổn định với dịch chuyển, crop hoặc biến dạng vẫn phụ thuộc dữ liệu, augmentation và positional encoding.

### 2.2. Local patterns và global context

CNN thường hiệu quả khi texture, cạnh, hình dạng cục bộ và cấu trúc phân cấp là tín hiệu quan trọng. ViT có lợi thế khi quan hệ giữa nhiều vùng ảnh đóng vai trò lớn và dữ liệu đủ để học các quan hệ đó. MLP có thể làm baseline cho ảnh nhỏ, nhưng thường không phải lựa chọn đầu tiên khi cần tận dụng cấu trúc không gian.

## 3. Độ phức tạp tham số, tính toán và bộ nhớ

### 3.1. MLP

Nếu tầng đầu tiên nhận \(D=CHW\) đầu vào và có \(d\) hidden units, số tham số của tầng này xấp xỉ:

\[
P_{\mathrm{MLP}}=Dd+d.
\]

Với ảnh \(224\times224\) RGB và \(d=512\), riêng tầng đầu đã có khoảng 77 triệu weights. Đây là lý do MLP flatten có thể tốn kém khi độ phân giải tăng.

### 3.2. CNN

Một convolution có kernel \(k\times k\), \(C_{\mathrm{in}}\) kênh vào và \(C_{\mathrm{out}}\) kênh ra có số weights:

\[
P_{\mathrm{conv}}=
k^2C_{\mathrm{in}}C_{\mathrm{out}}
\]

(chưa tính bias). Số weights không phụ thuộc trực tiếp vào chiều cao và chiều rộng ảnh, dù FLOPs và activation memory tăng theo kích thước feature maps.

### 3.3. Vision Transformer

Với \(N\) patch tokens và embedding dimension \(d\), self-attention có phần tính toán phụ thuộc:

\[
O(N^2d),
\]

còn projection và MLP block thường có thành phần cỡ:

\[
O(Nd^2).
\]

Vì \(N=(H/P)^2\), giảm patch size làm số token tăng nhanh. Giảm patch size một nửa trên cùng resolution làm số token tăng gấp bốn; phần attention theo \(N^2\) có thể tăng xấp xỉ 16 lần nếu các yếu tố khác giữ nguyên.

### 3.4. Không chỉ so parameter count

Hai model có cùng số tham số vẫn có thể khác FLOPs, activation memory, memory bandwidth và latency. Khi báo cáo nên nêu:

- Số parameters.
- FLOPs/MACs và cách công cụ tính.
- Peak RAM/VRAM.
- Batch size và input resolution.
- Latency ở batch 1 và throughput ở batch thực tế.
- Training time và time-to-quality.

FLOPs chỉ là ước lượng phép toán; latency thực tế còn phụ thuộc kernel, hardware, memory access và runtime.

## 4. Chọn kiến trúc theo bài toán ảnh

| Bối cảnh | Lựa chọn khởi đầu hợp lý | Lý do và điều kiện |
|---|---|---|
| Ảnh nhỏ, dataset nhỏ/vừa, huấn luyện từ đầu | CNN nhỏ | Inductive bias cục bộ và chia sẻ weights thường giúp hiệu quả dữ liệu |
| Cần baseline đơn giản để xác minh pipeline | MLP | Dễ triển khai, dễ phát hiện lỗi dữ liệu/label |
| Dataset lớn và đa dạng | CNN hoặc ViT | So sánh theo compute budget và training recipe |
| Có pretrained ViT chất lượng | ViT fine-tuning | Tận dụng biểu diễn đã học từ dữ liệu lớn |
| Quan hệ toàn cục giữa vùng ảnh quan trọng | ViT hoặc hybrid | Self-attention kết hợp thông tin giữa patch tokens |
| Detection/segmentation cần feature maps nhiều scale | CNN hoặc hierarchical/hybrid backbone | Decoder cần đặc trưng không gian và nhiều độ phân giải |
| Thiết bị biên có VRAM và latency hạn chế | CNN nhỏ hoặc model đã tối ưu | Đo trực tiếp memory, latency và energy trên thiết bị đích |

Đây là hướng chọn mô hình ban đầu, không phải quy tắc cứng. Cần xác minh bằng validation set, resource budget và yêu cầu triển khai.

### 4.1. Phân loại ảnh

Đây là bối cảnh thuận tiện để so sánh ba họ kiến trúc vì cả ba có thể nhận cùng ảnh và trả logits cho cùng số lớp. MLP là baseline, CNN là baseline có inductive bias phù hợp ảnh, ViT là mô hình patch-based có khả năng học quan hệ toàn cục.

### 4.2. Object detection và segmentation

Không nên so sánh một MLP classifier với một CNN detector rồi chỉ đối chiếu accuracy. Detection cần boxes/classes, segmentation cần dense masks. Hãy so backbone trong cùng một detector/segmenter, dùng cùng neck, decoder, loss, data pipeline và postprocessing; nếu thay toàn bộ hệ thống, phải mô tả rõ các thành phần khác nhau.

### 4.3. Ảnh y tế, công nghiệp và dữ liệu ít

Với dataset nhỏ, class imbalance hoặc ảnh độ phân giải cao, cần chú ý split theo bệnh nhân/thiết bị/site để tránh leakage. CNN thường là baseline quan trọng; ViT pretrained có thể hữu ích nhưng phải kiểm tra domain shift và calibration. MLP vẫn có thể dùng trên ảnh đã được crop/biến đổi thành vector, nhưng cần chứng minh lợi ích so với các lựa chọn có cấu trúc không gian.

## 5. Thiết kế thí nghiệm so sánh công bằng

### 5.1. Xác định câu hỏi

Trước khi chạy, xác định câu hỏi chính:

- Kiến trúc nào đạt accuracy tốt hơn trên cùng dữ liệu?
- Kiến trúc nào đạt quality target với ít compute hơn?
- Pretraining cải thiện từng kiến trúc bao nhiêu?
- Kiến trúc nào có latency/VRAM phù hợp thiết bị triển khai?
- Kiến trúc nào ổn định hơn khi dữ liệu ít hoặc có nhiễu?

Không nên gộp tất cả câu hỏi vào một con số duy nhất.

### 5.2. Khóa dataset và split

Ví dụ dùng CIFAR-10:

- 10 lớp ảnh màu.
- 50.000 ảnh trong training set chính thức.
- 10.000 ảnh trong test set chính thức.
- Kích thước ảnh \(32\times32\).

Chia một phần training set thành validation theo stratified split; không dùng test set để chọn hyperparameters hoặc checkpoint. Cố định sample IDs, class mapping, preprocessing và dataset version.

Với dữ liệu thực tế, split nên phản ánh cách mô hình sẽ gặp dữ liệu mới. Nếu nhiều ảnh đến từ cùng người, video, bệnh nhân, sản phẩm hoặc camera, cân nhắc group split để tránh cùng nguồn xuất hiện ở train và test.

### 5.3. Hai giao thức công bằng cần tách riêng

**Giao thức A — cùng recipe để cô lập kiến trúc**

- Cùng dataset, split, input resolution và preprocessing.
- Cùng số training examples, batch size/effective batch và số epochs.
- Cùng optimizer, learning-rate schedule và augmentation nếu khả thi.
- Cùng precision và phần cứng.
- Dùng để xem kiến trúc phản ứng thế nào dưới một recipe chung.

Giao thức này dễ diễn giải nhưng có thể không tối ưu cho từng họ model. CNN và ViT có thể ưa chuộng optimizer hoặc augmentation khác nhau.

**Giao thức B — recipe phù hợp từng kiến trúc với ngân sách tìm kiếm bằng nhau**

- Cho phép optimizer, learning rate, weight decay và augmentation khác nhau.
- Cấp cùng số trial hoặc cùng ngân sách tuning/compute.
- Chọn checkpoint bằng validation.
- Báo rõ cấu hình tốt nhất và toàn bộ ngân sách tuning.

Giao thức này trả lời kiến trúc nào có thể đạt kết quả tốt nhất khi được sử dụng đúng cách. Không nên chỉ tuning kỹ một model rồi so với baseline chưa tuning.

### 5.4. Parameter-matched và compute-matched

Không thể mặc định ba mô hình có cùng parameter count cũng có cùng FLOPs hoặc latency. Nên chọn một trong các góc nhìn và ghi rõ:

- **Parameter-matched:** số tham số gần nhau, so chất lượng trong giới hạn dung lượng weights.
- **Compute-matched:** FLOPs hoặc training compute gần nhau, so hiệu quả theo ngân sách tính toán.
- **Latency/memory-matched:** cấu hình được chọn để đáp ứng giới hạn thiết bị triển khai.

Nếu có đủ nguồn lực, báo nhiều góc nhìn. Không ép mọi tiêu chí thành một phép so sánh duy nhất.

### 5.5. Huấn luyện từ đầu và pretrained

Đây là hai thí nghiệm khác nhau:

- **From scratch:** mọi model bắt đầu từ khởi tạo ngẫu nhiên; so khả năng học từ cùng dữ liệu.
- **Pretrained fine-tuning:** model sử dụng weights đã học từ nguồn dữ liệu trước đó; phải ghi nguồn, dataset, license, resolution, preprocessing và cách fine-tune.

Không trộn kết quả pretrained ViT với CNN train-from-scratch rồi kết luận khác biệt chỉ do kiến trúc. Nếu so pretrained, hãy xây một track riêng và ghi điều kiện pretraining của từng model.

### 5.6. Random seeds và thống kê

Chạy nhiều seeds độc lập, ví dụ 3–5 seeds nếu ngân sách cho phép. Báo mean ± standard deviation, và có thể thêm confidence interval. Cố định cách tạo split và ghi seed của initialization, sampler và augmentation.

Nếu hai cấu hình dùng cùng split/seed, có thể phân tích chênh lệch theo cặp. Đừng chỉ báo best run vì dễ đánh giá quá cao kết quả.

## 6. Ví dụ kiến trúc trên CIFAR-10 bằng PyTorch

Để so sánh cùng giao diện, ba mô hình dưới đây đều nhận tensor NCHW kích thước \(B\times3\times32\times32\) và trả logits kích thước \(B\times10\). Đây là các baseline nhỏ để minh họa, không phải cấu hình tối ưu hoặc parameter-matched.

Các snippet dùng chung import `torch` và `torch.nn as nn` ở phần MLP; chạy lần lượt trong cùng môi trường Python.

### 6.1. MLP baseline

```python
import torch
import torch.nn as nn

class SmallMLP(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.network = nn.Sequential(
            nn.Flatten(),
            nn.Linear(3 * 32 * 32, 512),
            nn.GELU(),
            nn.Dropout(0.2),
            nn.Linear(512, 256),
            nn.GELU(),
            nn.Dropout(0.2),
            nn.Linear(256, num_classes),
        )

    def forward(self, x):
        return self.network(x)
```

### 6.2. CNN baseline

```python
class SmallCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 64, 3, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.GELU(),
            nn.Conv2d(64, 64, 3, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.GELU(),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, 3, padding=1, bias=False),
            nn.BatchNorm2d(128),
            nn.GELU(),
            nn.Conv2d(128, 128, 3, padding=1, bias=False),
            nn.BatchNorm2d(128),
            nn.GELU(),
            nn.MaxPool2d(2),
            nn.Conv2d(128, 256, 3, padding=1, bias=False),
            nn.BatchNorm2d(256),
            nn.GELU(),
            nn.AdaptiveAvgPool2d(1),
        )
        self.classifier = nn.Linear(256, num_classes)

    def forward(self, x):
        x = self.features(x).flatten(1)
        return self.classifier(x)
```

### 6.3. Vision Transformer nhỏ

Ví dụ này dùng patch size 4, vì vậy ảnh \(32\times32\) tạo \(8\times8=64\) patch tokens, cộng một [CLS] token. Positional embedding có kích thước cố định cho resolution này.

```python
class SmallViT(nn.Module):
    def __init__(
        self,
        image_size=32,
        patch_size=4,
        dim=192,
        depth=6,
        heads=3,
        num_classes=10,
        dropout=0.1,
    ):
        super().__init__()
        if image_size % patch_size != 0:
            raise ValueError("image_size must be divisible by patch_size")

        self.image_size = image_size
        grid = image_size // patch_size
        num_patches = grid * grid
        self.patch_embed = nn.Conv2d(
            3, dim, kernel_size=patch_size, stride=patch_size
        )
        self.cls_token = nn.Parameter(torch.zeros(1, 1, dim))
        self.pos_embed = nn.Parameter(
            torch.zeros(1, num_patches + 1, dim)
        )

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=dim,
            nhead=heads,
            dim_feedforward=4 * dim,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(
            encoder_layer, num_layers=depth
        )
        # TransformerEncoder clones the supplied layer; initialize each clone separately.
        for layer in self.encoder.layers:
            for parameter in layer.parameters():
                if parameter.dim() > 1:
                    nn.init.xavier_uniform_(parameter)
        self.norm = nn.LayerNorm(dim)
        self.head = nn.Linear(dim, num_classes)
        nn.init.trunc_normal_(self.cls_token, std=0.02)
        nn.init.trunc_normal_(self.pos_embed, std=0.02)

    def forward(self, x):
        if x.shape[-2:] != (self.image_size, self.image_size):
            raise ValueError("Input resolution does not match image_size")
        tokens = self.patch_embed(x).flatten(2).transpose(1, 2)
        cls = self.cls_token.expand(x.shape[0], -1, -1)
        tokens = torch.cat([cls, tokens], dim=1)
        tokens = tokens + self.pos_embed
        tokens = self.encoder(tokens)
        return self.head(self.norm(tokens[:, 0]))
```

Mô hình ViT này yêu cầu input resolution đúng với `image_size` đã dùng khi khởi tạo vì positional embedding có số token cố định. Muốn hỗ trợ resolution khác, cần thiết kế/interpolate positional embeddings và kiểm tra lại.

### 6.4. Kiểm tra giao diện trước khi huấn luyện

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
models = {
    "mlp": SmallMLP(),
    "cnn": SmallCNN(),
    "vit": SmallViT(),
}
dummy = torch.randn(4, 3, 32, 32, device=device)

for name, model in models.items():
    model = model.to(device).eval()
    with torch.inference_mode():
        logits = model(dummy)
    assert logits.shape == (4, 10), (name, logits.shape)
```

Kiểm tra này chỉ xác nhận input/output shape và khả năng forward cơ bản. Nó không chứng minh các mô hình có capacity, FLOPs hoặc chất lượng tương đương.

## 7. Quy trình huấn luyện chung

Để dùng chung training loop, mỗi model cần trả logits, không tự áp softmax trước CrossEntropyLoss.

```python
import torch.nn.functional as F

def train_one_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_correct = 0
    total_examples = 0

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)
        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = F.cross_entropy(logits, labels)
        loss.backward()
        optimizer.step()

        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size
        total_correct += (logits.argmax(dim=1) == labels).sum().item()
        total_examples += batch_size

    return {
        "loss": total_loss / total_examples,
        "accuracy": total_correct / total_examples,
    }
```

Hàm trên minh họa một epoch cơ bản. Trong thí nghiệm thật cần thêm validation, scheduler, checkpoint, logging, seed control và cấu hình precision. Khi dùng AMP, clipping hoặc gradient accumulation, phải giữ semantics cập nhật nhất quán và ghi trong báo cáo.

### 7.1. Recipe baseline gợi ý

Một baseline có thể dùng cross entropy, AdamW, cosine decay với warmup nếu cần, weight decay/dropout phù hợp, effective batch cố định và checkpoint selection theo validation metric. Sau đó chạy track tuning riêng cho từng kiến trúc với ngân sách ngang nhau. CNN có thể hưởng lợi từ SGD momentum; ViT thường dùng AdamW và augmentation/regularization mạnh hơn. Đây là lựa chọn cần đo, không phải giả định luôn đúng.

### 7.2. Augmentation

Với CIFAR-10, baseline augmentation thường gồm random crop có padding và random horizontal flip. Validation/test dùng preprocessing xác định, không augmentation ngẫu nhiên.

Để công bằng, track chung dùng cùng augmentation. Track tuned có thể dùng RandAugment, MixUp, CutMix, label smoothing hoặc random erasing, nhưng phải ghi rõ cấu hình và ngân sách tuning.

## 8. Metrics đánh giá

Với phân loại ảnh, báo top-1 accuracy, macro F1 nếu class distribution mất cân bằng, per-class precision/recall, confusion matrix và calibration khi xác suất dùng cho quyết định. Robustness có thể đo trên blur, noise, brightness/contrast shifts, crop, translation, occlusion, resolution changes hoặc domain/site/camera khác. Chọn corruption theo ứng dụng, không khái quát từ một loại biến đổi.

Về chi phí, báo parameter count, FLOPs/MACs và cách đếm, peak GPU memory, training time, time-to-quality, inference latency ở batch 1, throughput ở batch thực tế và artifact size. Đo latency trên cùng hardware, runtime, precision và warmup protocol. Nếu target là edge device, benchmark trực tiếp trên thiết bị đó.

## 9. Bảng kết quả và cách diễn giải

### 9.1. Mẫu bảng báo cáo

| Model | Training regime | Params | FLOPs/image | Accuracy | Macro F1 | Peak VRAM | Latency p50 | Images/s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| MLP | From scratch | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo |
| CNN | From scratch | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo |
| ViT | From scratch | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo |

Thêm mean ± standard deviation qua các seeds và ghi rõ resolution, batch size, precision, optimizer, epochs và hardware. Nếu có pretrained track, tạo bảng riêng.

### 9.2. Diễn giải kết quả

- **CNN tốt hơn ViT khi huấn luyện từ đầu trên tập nhỏ:** có thể phản ánh inductive bias cục bộ và hiệu quả dữ liệu; cần kiểm tra capacity, augmentation, schedule và tuning budget.
- **ViT tốt hơn khi dùng pretrained weights:** có thể do biểu diễn đã học từ dữ liệu lớn; không quy toàn bộ lợi thế cho kiến trúc nếu nguồn pretraining khác nhau.
- **MLP đạt kết quả thấp hơn:** có thể do flatten làm mất cấu trúc không gian và tầng dense không có weight sharing; MLP vẫn hữu ích làm baseline.
- **ViT có accuracy cao nhưng latency/VRAM lớn:** xem trade-off ở batch 1, batch thực tế và resolution mục tiêu; mọi thay đổi patch/resolution cần đánh giá lại quality.
- **CNN có throughput cao nhưng accuracy thấp hơn:** quyết định phụ thuộc SLO và chi phí sai dự đoán; báo Pareto frontier thay vì chỉ chọn theo accuracy.

## 10. Ablation studies cần thiết

1. **Data fraction:** huấn luyện với 10%, 25%, 50%, 100% dữ liệu để đo data efficiency.
2. **Pretraining:** from scratch so với pretrained fine-tuning trong track riêng.
3. **Input resolution:** tăng/giảm resolution với cùng preprocessing.
4. **ViT patch size:** thay patch size, theo dõi token count, attention cost và accuracy.
5. **CNN depth/width:** thay capacity hoặc receptive field.
6. **MLP hidden width:** xem capacity tăng có bù được thiếu spatial bias hay không.
7. **Augmentation:** baseline so với recipe mạnh hơn.
8. **Compute budget:** so quality theo cùng training FLOPs hoặc wall-clock budget.
9. **Batch size:** giữ effective batch hoặc báo rõ khi thay đổi.
10. **Precision:** FP32 so với AMP/quantization để đo numerical/quality trade-off.

Không thay nhiều yếu tố cùng lúc trong một ablation nếu muốn xác định nguyên nhân.

## 11. Kiểm soát sai lệch và rủi ro thực nghiệm

### 11.1. Data leakage

- Không dùng test set để chọn checkpoint/hyperparameters.
- Không để ảnh gần trùng hoặc cùng nguồn xuất hiện ở train và test khi điều đó làm rò rỉ thông tin.
- Với ảnh y tế, kiểm tra split theo bệnh nhân; với video, split theo video/scene nếu cần.
- Fit normalization hoặc preprocessing statistics chỉ trên training data.

### 11.2. Hyperparameter budget

Nếu ViT được thử hàng chục cấu hình còn MLP chỉ một cấu hình, best score không phải so sánh công bằng. Ghi số trials, search space, early stopping và compute đã dùng.

### 11.3. Model capacity và compute

Cùng epochs không nhất thiết là cùng compute. Model có FLOPs cao hơn có thể tốn nhiều GPU time hơn; model có throughput cao hơn có thể xử lý nhiều sample hơn trong cùng thời gian. Báo epochs, optimizer steps, samples seen, training time và ước lượng compute.

### 11.4. Randomness

Seed ảnh hưởng initialization, shuffle, augmentation và kernel behavior. Nhiều seeds giúp phân biệt cải thiện ổn định với một lần chạy may mắn. Ghi software/hardware versions và deterministic settings nếu có.

## 12. Chọn mô hình theo Pareto trade-off

Một mô hình có thể tốt hơn về accuracy nhưng kém hơn về latency hoặc memory. Có thể biểu diễn mục tiêu chọn mô hình như tối ưu đa mục tiêu:

\[
\max \ \mathrm{Quality}(m)
\]

với các ràng buộc:

\[
\mathrm{Latency}(m)\le L_{\max},\qquad
\mathrm{Memory}(m)\le M_{\max},\qquad
\mathrm{Cost}(m)\le C_{\max}.
\]

Một model nằm trên Pareto frontier nếu không thể cải thiện một mục tiêu mà không làm xấu ít nhất một mục tiêu khác trong tập tiêu chí đang xét.

Quy trình chọn:
- Loại cấu hình không đạt quality threshold.
- Loại cấu hình vượt latency/memory budget.
- So sánh các model còn lại theo cost, robustness và maintainability.
- Xác minh model được chọn trên dữ liệu và thiết bị triển khai thực tế.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| So MLP, CNN, ViT với input khác nhau | Không biết sai khác do kiến trúc hay preprocessing | Khóa input shape, normalization và split |
| Dùng test set để tuning | Ước lượng generalization lạc quan | Chọn bằng validation, test một lần cuối |
| So pretrained ViT với CNN from scratch | Gộp lợi ích pretraining vào lợi ích kiến trúc | Báo hai track riêng |
| Chỉ so số tham số | Bỏ qua FLOPs, memory và latency | Báo nhiều resource metrics |
| Dùng cùng optimizer nhưng không có track tuning | Recipe có thể thiên vị một kiến trúc | Có shared-recipe và tuned-recipe protocols |
| Tuning một model nhiều hơn model khác | Best score không công bằng | Cân bằng số trials/compute |
| Chỉ chạy một seed | Kết quả có thể do randomness | Chạy nhiều seeds và báo độ phân tán |
| ViT dùng patch quá lớn trên ảnh nhỏ | Mất chi tiết không gian | Ablation patch size và resolution |
| MLP flatten ảnh độ phân giải lớn | Tầng dense đầu quá nhiều weights | Dùng baseline phù hợp hơn hoặc giảm dimension có kiểm soát |
| So detection bằng accuracy classifier | Metric không phù hợp task | Dùng mAP/IoU và cùng detector/decoder |
| Chỉ báo accuracy | Bỏ qua latency, calibration và class imbalance | Báo macro F1, per-class và resource metrics |
| Kết luận từ một corruption | Khái quát robustness quá mức | Dùng nhiều biến đổi đại diện và dữ liệu thực |

## 14. Quy trình thực nghiệm đề xuất

1. **Định nghĩa task:** phân loại, detection, segmentation hay retrieval; xác định metric chính.
2. **Khóa dữ liệu:** split, sample IDs, preprocessing và class mapping.
3. **Chọn ba baseline:** MLP flatten, CNN nhỏ và ViT nhỏ cùng input/output contract.
4. **Kiểm tra pipeline:** forward shape, labels, loss và evaluation mode.
5. **Chạy shared recipe:** cùng batch/effective batch, epochs, optimizer và augmentation nếu khả thi.
6. **Chạy nhiều seeds:** lưu checkpoint và validation metrics từng seed.
7. **Chạy tuned track:** cấp ngân sách tuning ngang nhau cho từng kiến trúc.
8. **Đo resource:** parameters, FLOPs, peak memory, latency và throughput.
9. **Ablation:** data fraction, patch size, augmentation, resolution và pretraining.
10. **Phân tích thống kê:** mean/std, confidence interval và per-class behavior.
11. **Chọn Pareto candidate:** thỏa quality và deployment constraints.
12. **Báo cáo giới hạn:** nêu hardware, software, seeds, budget và điều kiện chưa kiểm tra.

## 15. Bài tập tự luyện

**Câu 1 — Inductive bias.** Nêu hai inductive bias quan trọng của CNN và giải thích vì sao chúng hữu ích cho ảnh.

**Câu 2 — MLP parameters.** Ảnh RGB kích thước \(32\times32\) được flatten thành vector bao nhiêu phần tử? Nếu tầng dense đầu có 512 hidden units, số weights của tầng này là bao nhiêu?

**Câu 3 — ViT tokens.** Ảnh \(224\times224\) dùng patch \(16\times16\). Có bao nhiêu patch tokens, chưa tính [CLS]? Nếu patch size giảm còn 8, số token thay đổi thế nào?

**Câu 4 — Attention complexity.** Vì sao giảm patch size có thể làm self-attention tốn kém hơn nhiều?

**Câu 5 — Chọn kiến trúc.** Với dataset ảnh nhỏ, huấn luyện từ đầu, cần một baseline mạnh và chi phí vừa phải, kiến trúc nào nên được thử trước? Giải thích.

**Câu 6 — Pretraining.** Vì sao không thể kết luận ViT tốt hơn CNN chỉ từ kết quả pretrained ViT so với CNN train-from-scratch?

**Câu 7 — Fairness.** Phân biệt parameter-matched và compute-matched experiments.

**Câu 8 — Metrics.** Ngoài accuracy, hãy nêu bốn chỉ số nên báo khi so sánh các kiến trúc.

**Câu 9 — Statistics.** Nếu CNN đạt \(91.2\%\pm0.3\%\) và ViT đạt \(91.4\%\pm0.8\%\) qua các seeds, có thể kết luận ViT tốt hơn chắc chắn không? Cần thêm thông tin gì?

**Câu 10 — Ablation.** Đề xuất hai ablation để kiểm tra liệu lợi thế của ViT đến từ pretraining hay patch size.

### Đáp án tự đối chiếu

1. Local connectivity và weight sharing. Chúng khai thác tính cục bộ, lặp lại của pattern ảnh và giảm số tham số cần học.
2. \(3\times32\times32=3072\) phần tử. Tầng dense có \(3072\times512=1.572.864\) weights, chưa tính 512 biases.
3. Với patch 16: \((224/16)^2=196\) tokens. Patch 8: \((224/8)^2=784\) tokens, gấp 4 lần.
4. Attention có thành phần \(O(N^2d)\); số tokens tăng 4 lần thì phần pairwise attention tăng xấp xỉ 16 lần.
5. CNN nhỏ là lựa chọn khởi đầu hợp lý vì inductive bias cục bộ và weight sharing thường giúp hiệu quả dữ liệu. Vẫn nên có MLP baseline và kiểm tra trên validation.
6. Khác biệt có thể đến từ pretraining data, lượng dữ liệu và recipe chứ không chỉ kiến trúc. Cần track from-scratch và pretrained có điều kiện được kiểm soát.
7. Parameter-matched giữ số weights gần nhau; compute-matched giữ FLOPs hoặc training compute gần nhau. Hai tiêu chí không bảo đảm đồng thời.
8. Ví dụ: macro F1, per-class recall, latency p95, throughput, peak VRAM, parameter count, FLOPs và calibration error.
9. Chưa thể kết luận chắc chắn. Cần số seeds, paired differences/confidence intervals, cùng split/recipe và đánh giá độ lớn cải thiện so với biến thiên.
10. So ViT from-scratch với pretrained ViT cùng kiến trúc; và giữ các yếu tố khác cố định để so patch size 8/16 (đồng thời ghi token count và compute).

## Ghi nhớ

- MLP flatten ảnh là baseline đơn giản nhưng không mã hóa cấu trúc không gian tường minh.
- CNN dùng local connectivity và weight sharing, thường hiệu quả dữ liệu tốt cho ảnh.
- ViT chia ảnh thành patch tokens và dùng self-attention để học quan hệ toàn cục.
- Số token ViT tăng theo bình phương tỷ lệ resolution/patch size; attention có thành phần \(O(N^2d)\).
- Chọn kiến trúc theo dữ liệu, task, pretraining, compute, memory và deployment target.
- Tách thí nghiệm from-scratch và pretrained fine-tuning.
- Dùng shared-recipe và tuned-recipe protocols để trả lời các câu hỏi khác nhau.
- Parameter count không thay thế FLOPs, latency, throughput và peak memory.
- Dùng validation để chọn model, giữ test set cho đánh giá cuối; chạy nhiều seeds.
- Báo cáo kết quả cùng uncertainty, ablations và giới hạn thực nghiệm.

So sánh MLP, CNN và Transformer có ý nghĩa khi ba mô hình được đánh giá trên cùng task, dữ liệu và tiêu chí rõ ràng. MLP giúp tạo baseline, CNN khai thác cấu trúc cục bộ, còn ViT học quan hệ giữa patch tokens và có thể tận dụng pretraining quy mô lớn. Kết luận tốt không chỉ nêu model đạt accuracy cao nhất mà còn giải thích điều kiện đạt kết quả, chi phí phải trả và giới hạn khi chuyển sang dữ liệu hoặc phần cứng khác.
