# Học bằng tái tạo, dự đoán phần bị che và dự đoán ngữ cảnh

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Học tự giám sát  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cách tạo tín hiệu giám sát từ chính dữ liệu bằng các mục tiêu tái tạo, masked prediction và context prediction.

Trong nhiều bài toán, dữ liệu thô có thể thu thập với số lượng lớn nhưng nhãn do con người gán lại tốn kém. Học tự giám sát (*self-supervised learning*, SSL) khai thác cấu trúc sẵn có trong dữ liệu để tạo mục tiêu huấn luyện mà không cần nhãn thủ công cho từng mẫu. Một mô hình có thể học cách tái tạo đầu vào, dự đoán phần bị che hoặc dự đoán một vùng/ngữ cảnh khác của cùng mẫu.

Ba hướng này có chung ý tưởng tạo một *pretext task* (nhiệm vụ tiền đề), nhưng chúng đặt câu hỏi khác nhau. Tái tạo yêu cầu khôi phục tín hiệu đầu vào; masked prediction yêu cầu suy ra phần bị ẩn từ phần còn lại; context prediction yêu cầu dự đoán biểu diễn của một vùng, thời điểm hoặc view có quan hệ với ngữ cảnh hiện tại. Cách đặt mục tiêu quyết định thông tin nào mô hình phải giữ lại trong biểu diễn.

Sau bài này, người học có thể:

1. Giải thích self-supervised learning và vai trò của pretext task.
2. Xây dựng autoencoder và denoising autoencoder với reconstruction loss.
3. Phân biệt masked reconstruction, masked token prediction và causal prediction.
4. Thiết kế chiến lược masking cho ảnh, văn bản, âm thanh và đồ thị.
5. Giải thích context prediction và contrastive objective như InfoNCE.
6. Nhận diện shortcut, false negatives và leakage trong dữ liệu tự giám sát.
7. Viết các thành phần huấn luyện cơ bản bằng PyTorch.
8. Đánh giá biểu diễn bằng linear probe, fine-tuning và tác vụ downstream.

## 1. Học tự giám sát và pretext task

### 1.1. Từ dữ liệu chưa gán nhãn đến mục tiêu huấn luyện

Trong supervised learning, mỗi đầu vào \(x\) đi cùng nhãn \(y\) do con người hoặc một quy trình gán nhãn cung cấp. Mô hình học hàm:

\[
f_\theta(x)\rightarrow y.
\]

Trong self-supervised learning, nhãn hoặc mục tiêu huấn luyện được tạo từ chính dữ liệu \(x\), ví dụ:

- Che một phần ảnh rồi yêu cầu mô hình khôi phục vùng bị che.
- Che một số token trong câu rồi dự đoán token gốc.
- Dùng đoạn âm thanh trước để dự đoán biểu diễn của đoạn kế tiếp.
- Dự đoán đặc trưng của nút từ cấu trúc và các nút xung quanh.

Ta có thể biểu diễn quy trình bằng hai bước:

\[
\tilde x=T(x),\qquad
\hat z=f_\theta(\tilde x),
\]

trong đó \(T\) là phép biến đổi hoặc tạo ngữ cảnh, còn \(z\) là mục tiêu được suy ra từ dữ liệu gốc. Mục tiêu có thể là chính \(x\), một phần của \(x\), token bị che hoặc một embedding được tạo bởi nhánh mục tiêu.

### 1.2. Pretext task và downstream task

- **Pretext task:** nhiệm vụ tự giám sát dùng để học biểu diễn, ví dụ tái tạo patch ảnh hoặc dự đoán token bị che.
- **Downstream task:** nhiệm vụ cuối cùng cần giải quyết, ví dụ phân loại ảnh, nhận diện tiếng nói, dự báo chuỗi thời gian hoặc phân loại nút.

Mục tiêu pretext không nhất thiết trùng với mục tiêu cuối. Nó chỉ cần buộc mô hình học được các đặc trưng hữu ích cho một hoặc nhiều downstream tasks.

### 1.3. Self-supervised không đồng nghĩa với unsupervised hoàn toàn

SSL không cần nhãn thủ công cho từng ví dụ pretext, nhưng vẫn có thể cần:

- Quy tắc tạo dữ liệu hoặc cặp dương/âm.
- Kiến thức miền để chọn phép biến đổi phù hợp.
- Nhãn cho downstream evaluation.
- Một mô hình teacher hoặc target encoder.
- Bộ lọc chất lượng và kiểm tra dữ liệu.

Điểm cốt lõi là tín hiệu giám sát được tạo từ cấu trúc dữ liệu thay vì được gán trực tiếp bằng nhãn thủ công.

### 1.4. Ba họ mục tiêu trong bài

| Họ mục tiêu | Câu hỏi mô hình phải trả lời | Mục tiêu thường gặp |
|---|---|---|
| Reconstruction | Đầu vào ban đầu trông như thế nào? | Tái tạo \(x\) từ latent hoặc input bị nhiễu |
| Masked prediction | Phần bị che là gì? | Dự đoán token/patch/feature bị ẩn |
| Context prediction | Vùng hoặc thời điểm liên quan có biểu diễn gì? | Dự đoán latent tương lai hoặc ngữ cảnh khác |

Các họ có thể kết hợp. Ví dụ masked autoencoder vừa che patch vừa tái tạo patch gốc; một mô hình audio có thể dùng masked prediction cùng context contrastive loss.

## 2. Reconstruction learning và autoencoder

### 2.1. Cấu trúc encoder-decoder

Autoencoder học ánh xạ đầu vào sang một biểu diễn nén rồi giải mã trở lại:

\[
z=f_\theta(x),\qquad
\hat x=g_\phi(z).
\]

Trong đó:

- Encoder \(f_\theta\) biến đầu vào thành latent representation \(z\).
- Decoder \(g_\phi\) tạo reconstruction \(\hat x\).
- Reconstruction loss đo khác biệt giữa \(x\) và \(\hat x\).

Mục tiêu cơ bản:

\[
\mathcal L_{\mathrm{rec}}
=\frac{1}{N}\sum_{i=1}^{N}
\ell(x_i,\hat x_i).
\]

Latent dimension có thể nhỏ hơn đầu vào để tạo bottleneck, buộc encoder nén thông tin. Tuy nhiên, bottleneck không tự bảo đảm biểu diễn có ngữ nghĩa hoặc hữu ích cho tác vụ bất kỳ.

### 2.2. Mean squared error

Với đầu vào liên tục, một lựa chọn phổ biến là MSE:

\[
\mathcal L_{\mathrm{MSE}}
=\frac{1}{D}\sum_{j=1}^{D}
(x_j-\hat x_j)^2.
\]

MSE phạt sai số lớn mạnh hơn sai số nhỏ. Với dữ liệu ảnh đã chuẩn hóa hoặc feature liên tục, MSE thường dễ triển khai.

### 2.3. Mean absolute error

\[
\mathcal L_{\mathrm{MAE}}
=\frac{1}{D}\sum_{j=1}^{D}
|x_j-\hat x_j|.
\]

MAE ít nhạy với outliers hơn MSE. Việc chọn MSE hay MAE phụ thuộc phân phối tín hiệu và dạng sai số cần ưu tiên.

### 2.4. Reconstruction cho dữ liệu rời rạc

Nếu đầu vào là token IDs hoặc category IDs, không nên tính MSE trực tiếp trên số ID vì khoảng cách số giữa các ID không biểu diễn khoảng cách ngữ nghĩa. Thay vào đó, decoder dự đoán phân phối trên vocabulary/category và dùng cross-entropy:

\[
\mathcal L_{\mathrm{CE}}
=-\sum_{t\in\mathcal T}
\log p_\theta(x_t\mid z).
\]

Với văn bản, mô hình có thể tái tạo token sequence; với dữ liệu phân loại rời rạc, có thể dùng categorical likelihood.

### 2.5. Bottleneck và nguy cơ học identity mapping

Nếu encoder-decoder có năng lực quá lớn và không có ràng buộc, mô hình có thể học identity mapping: truyền gần như toàn bộ đầu vào qua latent rồi sao chép lại. Reconstruction loss thấp khi đó chưa chứng minh mô hình đã học cấu trúc hữu ích.

Các cách tạo áp lực học biểu diễn:

- Bottleneck giới hạn kích thước latent.
- Denoising: đưa đầu vào bị nhiễu nhưng yêu cầu tái tạo bản sạch.
- Sparse penalty: khuyến khích ít latent units hoạt động.
- Weight regularization hoặc contractive penalty.
- Masking: buộc suy ra phần không được quan sát trực tiếp.

Không phải kỹ thuật nào cũng phù hợp mọi dữ liệu. Ràng buộc quá mạnh có thể làm mất thông tin cần thiết.

## 3. Denoising autoencoder

### 3.1. Ý tưởng

Denoising autoencoder nhận bản đầu vào đã bị làm nhiễu hoặc biến đổi:

\[
\tilde x\sim q(\tilde x\mid x),
\]

nhưng target vẫn là dữ liệu sạch \(x\):

\[
z=f_\theta(\tilde x),\qquad
\hat x=g_\phi(z),
\]

\[
\mathcal L_{\mathrm{denoise}}
=\ell(x,\hat x).
\]

Mô hình không chỉ sao chép input mà phải học cách khôi phục cấu trúc từ tín hiệu không hoàn hảo.

### 3.2. Các dạng corruption

- Gaussian noise: thêm nhiễu chuẩn vào feature liên tục.
- Salt-and-pepper hoặc random replacement: thay một số giá trị.
- Dropout/zero masking: xóa ngẫu nhiên một phần feature.
- Blur hoặc crop: làm mất chi tiết ảnh.
- Audio noise: thêm tiếng ồn hoặc che một số dải thời gian/tần số.
- Token corruption: thay token bằng mask hoặc token ngẫu nhiên.

Phép corruption phải phù hợp với miền dữ liệu và giữ được mục tiêu khôi phục có ý nghĩa.

### 3.3. Ví dụ tính loss

Giả sử đầu vào sạch:

\[
x=[1,2,3],
\]

và decoder tạo:

\[
\hat x=[0.8,2.2,2.5].
\]

MSE:

\[
\mathcal L=
\frac{(1-0.8)^2+(2-2.2)^2+(3-2.5)^2}{3}
=\frac{0.04+0.04+0.25}{3}=0.11.
\]

Loss đo chất lượng reconstruction. Nó không trực tiếp cho biết latent có phân biệt tốt các lớp downstream hay không.

### 3.4. PyTorch: denoising autoencoder đơn giản

Ví dụ dùng vector feature liên tục, phù hợp minh họa nguyên lý:

~~~python
import torch
from torch import nn

class DenoisingAutoencoder(nn.Module):
    def __init__(self, input_dim=128, latent_dim=32):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Linear(64, latent_dim),
        )
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, 64),
            nn.ReLU(),
            nn.Linear(64, input_dim),
        )

    def forward(self, x_corrupted):
        z = self.encoder(x_corrupted)
        reconstruction = self.decoder(z)
        return reconstruction, z

model = DenoisingAutoencoder()
clean = torch.randn(16, 128)
corrupted = clean + 0.15 * torch.randn_like(clean)

reconstruction, latent = model(corrupted)
loss = nn.functional.mse_loss(reconstruction, clean)
print(reconstruction.shape, latent.shape, float(loss))
~~~

Training loop tối giản:

~~~python
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

model.train()
for clean in train_loader:
    clean = clean.to(device)
    corrupted = clean + 0.15 * torch.randn_like(clean)

    reconstruction, _ = model(corrupted)
    loss = nn.functional.mse_loss(reconstruction, clean)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
~~~

Ví dụ giả định train_loader trả về tensor sạch có shape [batch, input_dim]. Với ảnh hoặc spectrogram, encoder-decoder thường dùng convolution; với dữ liệu nhiều trường, có thể cần corruption và loss riêng cho từng loại feature.

## 4. Biến thể reconstruction

### 4.1. Sparse autoencoder

Sparse autoencoder khuyến khích latent representation thưa, tức chỉ một phần nhỏ units hoạt động mạnh. Một dạng objective:

\[
\mathcal L=
\mathcal L_{\mathrm{rec}}
+\lambda\|z\|_1.
\]

L1 penalty khuyến khích nhiều phần tử latent gần 0. Một cách khác là regularize activation statistics về một sparsity target. Sparse code có thể giúp biểu diễn các yếu tố riêng biệt hơn, nhưng sparsity quá mạnh làm giảm khả năng tái tạo.

### 4.2. Variational autoencoder

Variational Autoencoder (VAE) học phân phối latent thay vì một vector cố định. Encoder dự đoán tham số phân phối \(q_\phi(z\mid x)\), thường là Gaussian với mean và log variance. Objective âm ELBO:

\[
\mathcal L_{\mathrm{VAE}}
=\mathcal L_{\mathrm{rec}}
+\beta D_{\mathrm{KL}}
\left(q_\phi(z\mid x)\Vert p(z)\right).
\]

Reconstruction term giữ thông tin dữ liệu; KL term điều chỉnh latent distribution gần prior. VAE hữu ích cho generative modeling và latent space có cấu trúc xác suất, nhưng không phải mọi reconstruction task đều cần VAE.

### 4.3. Perceptual reconstruction

Với ảnh hoặc âm thanh, pixel-wise MSE có thể không phản ánh tốt chất lượng cảm nhận. Có thể so sánh feature maps từ một encoder cố định:

\[
\mathcal L_{\mathrm{perceptual}}
=\|\psi(x)-\psi(\hat x)\|^2.
\]

Đây là perceptual loss; nó đòi hỏi một feature extractor và lựa chọn tầng phù hợp. Nếu feature extractor đã được huấn luyện trên nhãn downstream, cần xem xét khả năng đưa giám sát ngoài vào pretext objective.

### 4.4. Reconstruction có thể ưu tiên chi tiết không cần thiết

Mô hình tái tạo cả những biến thiên ngẫu nhiên hoặc nhiễu nếu chúng chiếm nhiều năng lượng trong loss. Trong khi downstream task có thể chỉ cần cấu trúc ngữ nghĩa. Vì vậy, reconstruction tốt là một mục tiêu học biểu diễn có ích trong một số miền, nhưng không phải bảo đảm tổng quát hóa downstream.

## 5. Masked prediction: dự đoán phần bị che

### 5.1. Nguyên lý

Masked prediction chọn một tập vị trí \(\mathcal M\) để che trong đầu vào. Mô hình quan sát phần còn lại và dự đoán nội dung gốc tại các vị trí bị che:

\[
\tilde x=T_{\mathcal M}(x),
\]

\[
\mathcal L_{\mathrm{mask}}
=\sum_{i\in\mathcal M}
\ell(x_i,\hat x_i).
\]

Chỉ các vị trí bị che đóng góp loss trong cách thiết kế phổ biến. Điều này buộc mô hình dùng ngữ cảnh hai bên hoặc các vùng xung quanh để suy ra phần thiếu.

### 5.2. Khác với denoising autoencoder

Hai cách có thể dùng corruption giống nhau nhưng khác phạm vi loss:

- Denoising autoencoder thường tái tạo toàn bộ input sạch từ input bị nhiễu.
- Masked prediction thường chỉ tính loss trên vị trí bị che.

Đây là phân biệt theo objective phổ biến, không phải ranh giới tuyệt đối; một mô hình có thể kết hợp cả hai.

### 5.3. Masking theo token, patch hoặc vùng

- Văn bản: che token hoặc span token.
- Ảnh: chia ảnh thành patches rồi che một số patch.
- Âm thanh: che frame, time span hoặc frequency band.
- Chuỗi thời gian: che một đoạn liên tục hoặc một số kênh.
- Đồ thị: che node features, edge attributes hoặc một số quan hệ.

Masking ngẫu nhiên độc lập có thể tạo bài toán quá dễ hoặc phá cấu trúc. Mask theo span/patch thường buộc mô hình suy luận ngữ cảnh dài hơn.

## 6. Masked language modeling

### 6.1. Mục tiêu

Masked Language Modeling (MLM) che một số token trong câu và dự đoán token gốc. Ví dụ:

~~~text
Input:  "Mạng nơ-ron học [MASK] từ dữ liệu."
Target: "biểu diễn"
~~~

Encoder hai chiều có thể dùng cả token trước và sau vị trí bị che. Điều này khác causal language modeling, vốn chỉ dự đoán token tiếp theo từ ngữ cảnh bên trái.

### 6.2. Cách chọn vị trí mask

Trong recipe BERT gốc, khoảng 15% token được chọn làm prediction targets; trong số token được chọn, một phần được thay bằng [MASK], một phần bằng token ngẫu nhiên và một phần giữ nguyên. Tỷ lệ 80/10/10 là chi tiết của recipe đó, không phải quy tắc bắt buộc cho mọi MLM.

Việc giữ một số token nguyên trạng giúp giảm chênh lệch giữa input pretraining và downstream/inference, nơi token [MASK] có thể không xuất hiện.

### 6.3. Loss

Với tập vị trí mask \(\mathcal M\):

\[
\mathcal L_{\mathrm{MLM}}
=-\sum_{i\in\mathcal M}
\log p_\theta(x_i\mid\tilde x).
\]

Các token không bị chọn không đóng góp vào MLM loss trong objective cơ bản.

### 6.4. PyTorch: tạo labels cho MLM

Đoạn mã sau minh họa masking token IDs. Nó giả định tokenizer đã cung cấp mask_token_id, vocab_size và pad_token_id:

~~~python
import torch

def make_mlm_inputs(
    input_ids,
    mask_token_id,
    vocab_size,
    pad_token_id,
    mask_probability=0.15,
):
    labels = input_ids.clone()
    selected = (
        torch.rand(input_ids.shape, device=input_ids.device)
        < mask_probability
    )
    selected &= input_ids.ne(pad_token_id)

    labels[~selected] = -100
    corrupted = input_ids.clone()

    # Recipe minh họa: trong các vị trí được chọn,
    # 80% thay bằng MASK, 10% token ngẫu nhiên, 10% giữ nguyên.
    replace_mask = (
        torch.rand(input_ids.shape, device=input_ids.device) < 0.8
    ) & selected
    random_mask = (
        (torch.rand(input_ids.shape, device=input_ids.device) < 0.5)
        & selected
        & ~replace_mask
    )

    corrupted[replace_mask] = mask_token_id
    random_tokens = torch.randint(
        low=0,
        high=vocab_size,
        size=input_ids.shape,
        device=input_ids.device,
    )
    corrupted[random_mask] = random_tokens[random_mask]
    return corrupted, labels
~~~

Vì nhánh random_mask chỉ xét phần selected còn lại sau replace_mask, xác suất có điều kiện của nó xấp xỉ 50%, tương ứng khoảng 10% tổng vị trí selected; phần còn lại được giữ nguyên. Trong pipeline thực tế, cần loại special tokens khỏi selected mask nếu recipe yêu cầu.

### 6.5. Tính MLM loss

~~~python
import torch.nn.functional as F

outputs = model(input_ids=corrupted, attention_mask=attention_mask)
logits = outputs.logits  # [B, L, vocab_size]
loss = F.cross_entropy(
    logits.reshape(-1, logits.size(-1)),
    labels.reshape(-1),
    ignore_index=-100,
)
~~~

Vị trí label -100 bị bỏ qua trong cross entropy. Kiểm tra labels sau khi tạo để chắc chắn padding và token không được chọn đều không đóng góp loss.

## 7. Masked image modeling và Masked Autoencoder

### 7.1. Chia ảnh thành patches

Với ảnh \(x\in\mathbb R^{H\times W\times C}\), chia thành patches kích thước \(P\times P\). Số patch:

\[
N=\frac{H}{P}\frac{W}{P}
\]

nếu hai kích thước chia hết cho \(P\). Mỗi patch được flatten hoặc chiếu tuyến tính thành token embedding.

### 7.2. Che patch và dự đoán nội dung

Masked Autoencoder (MAE) thường:

1. Chia ảnh thành patch tokens.
2. Chọn một tỷ lệ patch để mask.
3. Encoder chỉ xử lý visible patches.
4. Decoder nhận latent visible tokens cùng mask tokens và positional embeddings.
5. Dự đoán pixel/patch targets tại các vị trí bị che.

Một điểm quan trọng của MAE là encoder không cần xử lý các mask tokens trong phần lớn kiến trúc; decoder nhẹ hơn nhận lại cấu trúc đầy đủ để tái tạo.

### 7.3. Mask ratio và chiến lược mask

Mask ratio cao có thể buộc mô hình học cấu trúc tổng thể, nhưng quá cao khiến bài toán không đủ thông tin để khôi phục. Mask ratio tối ưu phụ thuộc kích thước patch, loại ảnh, kiến trúc encoder-decoder và downstream task.

Có thể thử:

- Random patch masking.
- Block masking để che vùng liên tục.
- Multi-scale masking.
- Mask theo vùng có cấu trúc.

### 7.4. Pixel reconstruction và feature target

MAE có thể dự đoán pixel values của patch. Một số phương pháp khác dự đoán feature/latent targets thay vì pixel. Pixel loss nhạy với chi tiết bề mặt; feature loss có thể tập trung vào biểu diễn trừu tượng hơn nhưng phụ thuộc target encoder.

### 7.5. Lưu ý về thông tin vị trí

Nếu decoder không có positional information, nó khó biết patch bị che thuộc vị trí nào. Positional embeddings hoặc vị trí tương đối giúp mô hình gắn nội dung với cấu trúc không gian.

## 8. Masked prediction cho âm thanh và chuỗi thời gian

### 8.1. Âm thanh

Âm thanh có thể được biểu diễn thành waveform, spectrogram hoặc log-Mel frames. Các chiến lược masking:

- Mask time spans để buộc mô hình dùng ngữ cảnh trước/sau.
- Mask frequency bands để suy ra cấu trúc phổ.
- Mask time-frequency blocks.
- Mask latent tokens sau audio encoder.

Nếu chỉ che vài frame độc lập, mô hình có thể nội suy cục bộ quá dễ. Che span dài hơn có thể buộc mô hình nắm cấu trúc sự kiện.

### 8.2. Chuỗi thời gian

Với chuỗi \(x_{1:T}\), có thể che:

- Một số thời điểm rời rạc.
- Một đoạn liên tục.
- Một số biến/kênh.
- Một vùng thời gian–biến.

Target có thể là giá trị gốc hoặc latent representation. Khi đánh giá forecasting, cần phân biệt masked reconstruction offline với dự báo tương lai online: masked prediction có thể nhìn cả hai phía, còn dự báo tại origin không được dùng dữ liệu xảy ra sau origin.

### 8.3. Masking trong chuỗi nhiều biến

Nếu che toàn bộ một biến, mô hình học quan hệ giữa các kênh. Nếu che một đoạn thời gian, mô hình học nội suy hoặc khôi phục diễn tiến. Hai bài toán khác nhau và có thể tạo biểu diễn khác nhau.

### 8.4. Cẩn trọng với temporal leakage

Masked modeling cho phép dùng ngữ cảnh hai chiều trong pretraining offline. Nhưng không được lấy kết quả đó làm bằng chứng rằng mô hình có thể dự báo tương lai theo causal setting. Downstream forecasting phải đánh giá trên input chỉ chứa thông tin khả dụng tại forecast origin.

## 9. Masked prediction trên đồ thị

### 9.1. Che node features

Với graph \(G=(V,E)\), có thể chọn một tập nút \(\mathcal M\) và che node features của chúng. GNN dùng cấu trúc và features của các nút khác để dự đoán:

\[
\hat x_v=g_\theta(G_{\setminus\mathcal M}),
\qquad v\in\mathcal M.
\]

Loss có thể là MSE với features liên tục hoặc cross-entropy với category features.

### 9.2. Che edge hoặc quan hệ

Một bài toán khác là dự đoán cạnh bị ẩn. Mô hình dùng node embeddings để dự đoán khả năng liên kết giữa hai nút. Đây gần với link prediction; cần tách cạnh target khỏi graph được dùng để message passing để tránh leakage.

### 9.3. Masking theo loại feature

Nếu node có nhiều loại thuộc tính, có thể mask riêng từng nhóm:

- Numeric features.
- Categorical attributes.
- Text embeddings.
- Edge types.

Loss và decoder cần phù hợp kiểu dữ liệu. Không nên dùng MSE cho category IDs hoặc edge type IDs.

## 10. Context prediction: dự đoán ngữ cảnh

### 10.1. Ý tưởng chung

Context prediction không nhất thiết yêu cầu tái tạo chính xác đầu vào bị che. Thay vào đó, mô hình dùng một vùng hoặc đoạn làm context rồi dự đoán biểu diễn của vùng có quan hệ:

- Dự đoán latent của đoạn âm thanh kế tiếp từ đoạn trước.
- Dự đoán embedding của patch lân cận trong ảnh.
- Dự đoán một view khác của cùng đối tượng.
- Dự đoán representation của node/edge liên quan.
- Dự đoán thứ tự hoặc vị trí tương đối giữa các vùng.

Mục tiêu là học biểu diễn giữ thông tin hữu ích để nhận biết quan hệ giữa context và target.

### 10.2. Context và target representation

Gọi encoder tạo latent của một đoạn:

\[
z_t=g_{\mathrm{enc}}(x_t).
\]

Một context network tổng hợp các latent trước đó:

\[
c_t=g_{\mathrm{ctx}}(z_{\le t}).
\]

Mô hình dùng \(c_t\) để dự đoán hoặc so khớp target representation \(z_{t+k}\). Đây là dạng tổng quát của predictive representation learning.

### 10.3. Dự đoán tương lai trong latent space

Thay vì dự đoán trực tiếp waveform hoặc pixel, mô hình có thể dự đoán latent:

\[
\hat z_{t+k}=p_k(c_t).
\]

Latent target có thể được tạo bởi một encoder mục tiêu. Việc dự đoán latent có thể bỏ qua chi tiết ngẫu nhiên khó dự đoán trong tín hiệu thô, tập trung vào cấu trúc ổn định hơn.

### 10.4. Context prediction không đồng nghĩa next-token prediction

Next-token prediction là mục tiêu autoregressive cụ thể: dự đoán token kế tiếp từ token trước. Context prediction rộng hơn, có thể dự đoán một vùng xa hơn, một view khác, một vị trí tương đối hoặc một latent target; không nhất thiết phải tái tạo token gốc.

## 11. Contrastive predictive coding và InfoNCE

### 11.1. Positive và negative pairs

Contrastive context prediction thường có:

- Positive pair: context \(c_t\) và target latent \(z^+\) có quan hệ đúng, ví dụ target từ đoạn tương lai tương ứng.
- Negative pairs: các target latent khác được lấy làm ứng viên không đúng cho context hiện tại.

Mục tiêu làm score của positive cao hơn negatives.

### 11.2. Similarity score

Một score đơn giản:

\[
s(c,z)=\frac{c^\top z}{\|c\|_2\|z\|_2}.
\]

Có thể dùng dot product sau khi normalize hoặc một bilinear scoring function. Temperature \(\tau>0\) điều chỉnh độ sắc của softmax.

### 11.3. InfoNCE loss

Với một positive \(z_i^+\) và \(K\) negative candidates:

\[
\mathcal L_i=
-\log
\frac{\exp(s(c_i,z_i^+)/\tau)}
{\exp(s(c_i,z_i^+)/\tau)
+\sum_{j=1}^{K}\exp(s(c_i,z_{ij}^-)/\tau)}.
\]

Loss tăng khi positive score thấp hoặc negative scores cao. Mô hình học cách phân biệt target đúng trong tập candidate.

### 11.4. Ví dụ số

Giả sử logits sau khi chia temperature của positive và hai negatives là:

\[
[2,1,0].
\]

Xác suất softmax dành cho positive:

\[
p^+=\frac{e^2}{e^2+e^1+e^0}
\approx\frac{7.389}{7.389+2.718+1}
\approx0.665.
\]

InfoNCE loss:

\[
\mathcal L=-\log(0.665)\approx0.408.
\]

Nếu positive score tăng so với negatives, xác suất positive tăng và loss giảm.

### 11.5. PyTorch: InfoNCE trong batch

Ví dụ sau giả định mỗi context có đúng một target positive cùng chỉ số; target của các mẫu khác trong batch được dùng làm negatives:

~~~python
import torch
import torch.nn.functional as F

def batch_infonce(context, target, temperature=0.1):
    if context.shape != target.shape:
        raise ValueError("context and target shapes must match")
    if temperature <= 0:
        raise ValueError("temperature must be positive")

    context = F.normalize(context, dim=-1)
    target = F.normalize(target, dim=-1)
    logits = context @ target.T
    logits = logits / temperature
    labels = torch.arange(
        logits.size(0), device=logits.device
    )
    return F.cross_entropy(logits, labels)

context = torch.randn(16, 128, requires_grad=True)
future_target = torch.randn(16, 128, requires_grad=True)
loss = batch_infonce(context, future_target)
loss.backward()
print(float(loss))
~~~

Đây là dạng in-batch negatives đơn giản. Trong dữ liệu thật, target của mẫu khác có thể cũng liên quan đến context hiện tại; đó là false negative. Cần kiểm tra cấu trúc batch, loại bỏ các cặp có quan hệ dương đã biết hoặc dùng multi-positive objective nếu phù hợp.

## 12. Các dạng context prediction ngoài CPC

### 12.1. Spatial context prediction

Trong ảnh, có thể lấy một patch làm context và dự đoán vị trí tương đối của patch khác. Mục tiêu có thể là phân loại patch nằm bên trái, bên phải, phía trên hoặc phía dưới. Cách này buộc mô hình học một số quan hệ không gian.

Rủi ro: mô hình có thể học shortcut từ màu sắc, biên ảnh hoặc texture thay vì cấu trúc đối tượng. Cần thiết kế sampling và augmentation để giảm shortcut.

### 12.2. Temporal order prediction

Với video, âm thanh hoặc chuỗi thời gian, có thể xáo trộn các đoạn rồi yêu cầu mô hình xác định thứ tự đúng. Mục tiêu này học dấu hiệu diễn tiến nhưng có thể quá dễ nếu các đoạn có tín hiệu thời gian đặc trưng rõ hoặc quá khó nếu nội dung không có thứ tự tự nhiên.

### 12.3. Cross-view/context prediction

Từ một view hoặc augmentation, mô hình dự đoán embedding của view khác. Hai view cần giữ cùng thông tin cốt lõi dù khác nhiễu hoặc góc nhìn. Cách này gần với contrastive representation learning; mục tiêu thường là alignment giữa hai biểu diễn thay vì reconstruction thô.

### 12.4. Graph context prediction

Có thể dùng embedding của một subgraph để dự đoán embedding của subgraph lân cận hoặc loại quan hệ giữa hai vùng. Khi tạo positive/negative pairs, cần bảo đảm target không bị đưa vào graph context theo cách làm lộ đáp án.

## 13. So sánh reconstruction, masked prediction và context prediction

| Tiêu chí | Reconstruction | Masked prediction | Context prediction |
|---|---|---|---|
| Input | Toàn bộ hoặc bản bị nhiễu | Một phần dữ liệu bị che | Một vùng/view/context |
| Target | Dữ liệu gốc | Phần bị che | Vùng, latent hoặc quan hệ có liên quan |
| Loss thường gặp | MSE, MAE, likelihood | Cross-entropy, MSE trên mask | InfoNCE, ranking hoặc regression latent |
| Tín hiệu học | Khôi phục chi tiết đầu vào | Suy luận phần thiếu từ ngữ cảnh | Học quan hệ giữa các vùng/view |
| Rủi ro | Identity mapping, ưu tiên chi tiết nhiễu | Mask dễ, target leakage | False negatives, shortcut, sampling bias |
| Ví dụ | Autoencoder, denoising AE | BERT MLM, MAE | CPC, spatial/temporal context |

Ba hướng không loại trừ nhau. Một hệ thống có thể dùng masked reconstruction ở encoder và thêm contrastive loss giữa hai view.

## 14. Chọn mục tiêu theo modality

### 14.1. Ảnh

- Reconstruction: tái tạo ảnh hoặc feature maps.
- Masked prediction: che patch và dự đoán pixel/latent của patch.
- Context prediction: dự đoán vị trí tương đối hoặc latent của patch liên quan.

Với ảnh tự nhiên, pixel reconstruction có thể dành nhiều năng lực cho texture và màu sắc; downstream recognition thường cần đặc trưng ngữ nghĩa. Nên đánh giá cả frozen linear probe và fine-tuning.

### 14.2. Văn bản

- Reconstruction: encoder-decoder tái tạo chuỗi token.
- Masked prediction: MLM dự đoán token/span bị che.
- Context prediction: dự đoán câu/đoạn kế tiếp hoặc quan hệ giữa các đoạn.

Token IDs là category, vì vậy dùng cross-entropy hoặc likelihood phù hợp. Với ngôn ngữ, cách tạo mask và lựa chọn hai chiều/nhân quả ảnh hưởng loại thông tin mô hình được phép dùng.

### 14.3. Âm thanh

- Reconstruction: khôi phục waveform, spectrogram hoặc latent features.
- Masked prediction: dự đoán frame/span thời gian–tần số bị che.
- Context prediction: dự đoán latent của đoạn tương lai từ context quá khứ.

Waveform reconstruction có thể rất nhạy với pha và chi tiết tín hiệu; dự đoán latent có thể tập trung vào cấu trúc ngữ nghĩa hơn.

### 14.4. Chuỗi thời gian

- Reconstruction: khôi phục điểm hoặc đoạn bị nhiễu.
- Masked prediction: dự đoán kênh/thời đoạn bị che.
- Context prediction: dự đoán latent của đoạn tiếp theo hoặc horizon xa.

Nếu downstream task là forecasting, pretext objective và evaluation phải tôn trọng causal information set. Masked modeling hai chiều có thể hữu ích để học biểu diễn nhưng không tương đương với mô hình dự báo online.

### 14.5. Đồ thị

- Reconstruction: khôi phục node attributes hoặc adjacency.
- Masked prediction: dự đoán node/edge features bị che.
- Context prediction: dự đoán embedding của neighborhood hoặc subgraph liên quan.

Khi mask edge, phải xóa cạnh target khỏi graph dùng cho message passing nếu không muốn mô hình nhìn thấy đáp án.

## 15. Thiết kế corruption và masking tốt

### 15.1. Mức độ khó vừa đủ

Nếu corruption quá nhẹ, mô hình có thể khôi phục bằng nội suy đơn giản hoặc sao chép lân cận. Nếu quá mạnh, thông tin cần thiết bị mất và bài toán trở nên bất khả thi.

Nên thử nhiều mức corruption/mask ratio trên validation pretext và đánh giá downstream. Pretext loss giảm nhanh không chứng minh mức mask đang tạo biểu diễn tốt.

### 15.2. Mask ngẫu nhiên hay có cấu trúc?

- Random element masking kiểm tra khả năng khôi phục các phần rời rạc.
- Span/block masking buộc dùng ngữ cảnh dài hơn.
- Channel masking kiểm tra khả năng khai thác quan hệ giữa biến.
- Region/patch masking kiểm tra cấu trúc không gian.
- Temporal masking kiểm tra cấu trúc diễn tiến.

Chiến lược nên mô phỏng loại thiếu hụt hoặc quan hệ mà downstream task cần học.

### 15.3. Mask đặc biệt và padding

Không mask padding như thể đó là dữ liệu thật. Không tính loss trên padding. Với văn bản, cần xác định special tokens có được chọn làm target hay không. Với graph, node không có feature hoặc node padding trong mini-batch cần mask riêng.

### 15.4. Tránh target leakage

Nếu target bị che vẫn còn hiện diện qua một nhánh khác, embedding cache hoặc feature phụ, pretext task trở nên giả tạo. Ví dụ:

- Mask pixel nhưng cung cấp patch embedding đã tính từ ảnh gốc chưa mask.
- Che edge nhưng vẫn giữ edge đó trong adjacency.
- Che token nhưng target token được copy vào metadata.
- Dự đoán tương lai nhưng context chứa thống kê tính từ toàn bộ chuỗi.

Kiểm tra đường đi của thông tin trước khi chạy huấn luyện quy mô lớn.

## 16. Đánh giá biểu diễn đã học

### 16.1. Không chỉ nhìn pretext loss

Reconstruction loss thấp có thể chỉ cho biết decoder khôi phục tốt input. InfoNCE thấp có thể phản ánh phân biệt tốt trong batch negatives nhưng chưa chắc mô hình tổng quát hóa sang task đích. Cần đánh giá biểu diễn trên downstream tasks độc lập.

### 16.2. Linear probing

Giữ encoder cố định, lấy embedding \(z=f_\theta(x)\), rồi huấn luyện một linear classifier:

\[
\hat y=Wz+b.
\]

Linear probe đo mức độ thông tin hữu ích đã được mã hóa theo cách tuyến tính. Nó giảm khả năng classifier downstream tự học lại đặc trưng phức tạp.

### 16.3. Fine-tuning

Khởi tạo từ encoder SSL rồi cập nhật một phần hoặc toàn bộ tham số trên tập downstream có nhãn. Fine-tuning cho biết biểu diễn có thể thích nghi tốt đến đâu với tác vụ cụ thể.

Nên so sánh:

- Frozen encoder + linear head.
- Fine-tune một số tầng cuối.
- Full fine-tuning.
- Baseline train from scratch nếu đủ dữ liệu.

### 16.4. k-NN evaluation

Có thể đánh giá embedding bằng k-nearest neighbors: với mỗi mẫu test, tìm các embedding train gần nhất rồi dự đoán theo nhãn neighbor. k-NN không thay thế downstream training nhưng giúp kiểm tra cấu trúc lân cận trong embedding space.

### 16.5. Đánh giá theo miền và robustness

Kiểm tra theo:

- Domain/source khác nhau.
- Mức nhiễu và corruption.
- Độ dài hoặc kích thước đầu vào.
- Lớp hiếm.
- Ngôn ngữ hoặc thiết bị.
- Thay đổi phân phối theo thời gian.

Nếu pretext data và downstream data đến từ cùng nguồn, cần thêm split theo nguồn hoặc thời gian để kiểm tra khả năng chuyển miền.

## 17. Data pipeline và chống leakage

### 17.1. Tách dữ liệu trước khi tạo cặp hoặc view

Nên xác định train/validation/test split ở cấp mẫu gốc, người dùng, tài liệu, recording session hoặc graph family trước khi sinh crop, view và positive pairs. Nếu tạo nhiều view từ một mẫu rồi chia ngẫu nhiên từng view, các bản gần như giống nhau có thể lọt vào các split khác nhau.

### 17.2. Dữ liệu trùng lặp

Kiểm tra:

- Exact duplicates.
- Near duplicates.
- Các crop chồng lấn từ cùng file.
- Các phiên bản gần giống của cùng tài liệu.
- Các graph được tạo từ cùng một thực thể.

Trùng lặp giữa train và test có thể làm downstream evaluation quá lạc quan.

### 17.3. Normalization và preprocessing

Thống kê normalization nên được fit trên train data hoặc theo protocol đã định. Không dùng toàn bộ dataset nếu trong đó có validation/test và điều này làm rò rỉ phân phối tương lai.

### 17.4. Negative sampling

Trong contrastive learning, một sample khác không phải lúc nào cũng là negative thật. Hai ảnh có thể cùng lớp; hai đoạn âm thanh có thể chứa cùng sự kiện; hai tài liệu có thể cùng trả lời câu hỏi. False negatives có thể đẩy các biểu diễn liên quan ra xa.

Có thể giảm rủi ro bằng:

- Dùng metadata hoặc labels nếu có để tránh negative cùng nhóm.
- Multi-positive contrastive loss.
- Debiased sampling hoặc loại candidate có score quá cao theo policy.
- Kiểm tra thủ công các cặp negative khó.

### 17.5. Đánh giá downstream độc lập

Không chọn pretext checkpoint dựa trên test labels. Dùng validation downstream để chọn checkpoint/hyperparameters và giữ test đến lần báo cáo cuối.

## 18. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Reconstruction loss thấp nhưng downstream kém | Mô hình học chi tiết không hữu ích | Linear probe và fine-tuning |
| Autoencoder sao chép input | Bottleneck yếu hoặc capacity quá lớn | Kiểm tra latent, thử corruption/regularization |
| Denoising output quá mượt | Corruption mạnh hoặc MSE ưu tiên trung bình | Nghe/xem reconstruction và thử loss khác |
| MLM loss thấp bất thường | Mask labels sai hoặc target rò rỉ | Decode masked inputs và kiểm tra vị trí loss |
| Masked model không học ngữ cảnh | Mask quá ít hoặc nhiệm vụ quá dễ | Tăng span/block masking có kiểm soát |
| MAE mất cấu trúc vị trí | Positional embeddings hoặc patch indexing sai | Kiểm tra patch order và vị trí |
| CPC loss dao động | Negative sampling khó/không ổn định | Theo dõi positive-negative score và temperature |
| Contrastive model collapse | Embeddings gần như giống nhau | Kiểm tra norm, variance và pairwise similarity |
| False negatives nhiều | Batch chứa nhiều mẫu cùng ngữ nghĩa | Audit negative pairs và multi-positive labels |
| Graph masked prediction quá tốt | Cạnh/feature target vẫn còn trong input | Kiểm tra graph sau khi mask |
| SSL tốt trong miền train, kém miền mới | Shortcut hoặc domain overfit | Split theo source và robustness evaluation |
| Downstream test cao bất thường | Duplicate hoặc split leakage | Deduplicate trước khi tạo views/windows |

## 19. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Reconstruction loss

Đầu vào sạch là \(x=[1,2,3]\), reconstruction là \(\hat x=[0.8,2.2,2.5]\). Tính MSE.

### Bài 2 — Chọn loss theo kiểu dữ liệu

Bạn cần tái tạo một chuỗi token văn bản có vocabulary 30.000 token. Vì sao MSE trên token IDs không phù hợp? Nên dùng loss nào?

### Bài 3 — Denoising autoencoder

Một mô hình nhận waveform bị thêm Gaussian noise nhưng target là waveform sạch. Đây là loại objective nào? Nếu tính loss giữa output và waveform nhiễu thì mô hình đang học mục tiêu gì khác?

### Bài 4 — Masked prediction

Một chuỗi có 20 token, 4 token được chọn để mask. Nếu response-only MLM loss chỉ tính trên vị trí mask, có bao nhiêu vị trí đóng góp loss? Padding có được tính không?

### Bài 5 — Masked modeling và causal forecasting

Một mô hình masked time-series được phép nhìn cả trước và sau vị trí bị che. Vì sao kết quả tốt của nó không tự chứng minh mô hình có thể dự báo tương lai tại thời điểm hiện tại?

### Bài 6 — InfoNCE

Positive và hai negative có logits sau temperature là [2,1,0]. Tính softmax probability của positive và InfoNCE loss xấp xỉ.

### Bài 7 — False negative

Trong một batch contrastive, hai ảnh khác nhau nhưng đều chụp cùng loại xe buýt. Nếu ảnh thứ hai bị xem là negative của ảnh thứ nhất, rủi ro là gì? Nêu một cách giảm rủi ro.

### Bài 8 — Graph masking

Bạn che cạnh (u,v) để huấn luyện link prediction nhưng vẫn giữ cạnh đó trong edge_index khi tính node embeddings. Vì sao đây là leakage?

### Bài 9 — Đánh giá biểu diễn

Một encoder có pretext loss thấp nhưng linear probe kém. Nêu hai khả năng giải thích và hai thí nghiệm tiếp theo.

### Lời giải tự đối chiếu

**Bài 1.** MSE \(=((1-0.8)^2+(2-2.2)^2+(3-2.5)^2)/3=(0.04+0.04+0.25)/3=0.11\).

**Bài 2.** Token IDs là nhãn phân loại, khoảng cách số giữa ID không có ý nghĩa hình học. Dùng categorical cross-entropy trên logits vocabulary tại các vị trí cần tái tạo.

**Bài 3.** Đây là denoising autoencoder vì input bị nhiễu còn target là tín hiệu sạch. Nếu target là chính tín hiệu nhiễu, mô hình chủ yếu học tái tạo bản nhiễu thay vì khử nhiễu.

**Bài 4.** Có 4 vị trí mask đóng góp MLM loss. Padding không được tính; labels ở các vị trí không target thường đặt ignore index như -100.

**Bài 5.** Mô hình đã dùng ngữ cảnh tương lai để khôi phục vị trí bị che. Forecast tại origin không có các quan sát sau origin; cần causal split và đánh giá chỉ với information set khả dụng tại thời điểm dự báo.

**Bài 6.** \(p^+=e^2/(e^2+e^1+e^0)\approx0.665\). Loss \(-\log(0.665)\approx0.408\).

**Bài 7.** Ảnh cùng loại có thể là positive về mặt ngữ nghĩa nhưng bị xem là negative, khiến encoder đẩy biểu diễn cùng lớp ra xa. Có thể dùng multi-positive labels, metadata-aware sampling hoặc kiểm tra negative pairs.

**Bài 8.** Message passing đã nhìn thấy cạnh target nên representation có thể mã hóa trực tiếp sự tồn tại của cạnh. Phải loại cạnh target khỏi graph encoder input trong protocol link prediction phù hợp.

**Bài 9.** Có thể objective pretext ưu tiên chi tiết không liên quan downstream, hoặc encoder/decoder học shortcut. Thử linear probe theo nhiều lớp/tập con và fine-tune; đồng thời kiểm tra corruption/masking, latent variance và chất lượng dữ liệu.

## 20. Checklist thiết kế self-supervised objectives

- [ ] Đã xác định downstream task và loại biểu diễn cần học.
- [ ] Pretext task buộc mô hình khai thác cấu trúc có ý nghĩa.
- [ ] Reconstruction target phù hợp kiểu dữ liệu và likelihood.
- [ ] Denoising input và clean target được tách đúng.
- [ ] Masking không che padding hoặc special tokens ngoài policy.
- [ ] Loss chỉ tính trên vị trí target đã định.
- [ ] Mask ratio/corruption strength được kiểm tra trên validation.
- [ ] Patch/token/time positions được giữ đúng thứ tự.
- [ ] Context prediction xác định rõ positive và negative pairs.
- [ ] Đã xem xét false negatives trong contrastive batches.
- [ ] Không để target rò rỉ qua metadata, edge index hoặc feature cache.
- [ ] Train/validation/test split ở cấp mẫu gốc trước khi tạo views/crops.
- [ ] Normalization và preprocessing không dùng thông tin test.
- [ ] Đã kiểm tra collapse và variance của embeddings.
- [ ] Đánh giá bằng linear probe và fine-tuning.
- [ ] Có baseline train from scratch hoặc supervised khi phù hợp.
- [ ] Đánh giá robustness theo nguồn, miền và mức nhiễu.
- [ ] Checkpoint đi kèm preprocessing, mask policy và objective config.

**Ghi nhớ:** Reconstruction học khôi phục đầu vào hoặc bản sạch; masked prediction học suy ra token/patch/feature bị che từ phần còn lại; context prediction học quan hệ giữa một context và vùng/view/latent có liên quan. Denoising autoencoder dùng input bị nhiễu nhưng target sạch. MLM và MAE chỉ tính loss trên các vị trí được chọn theo policy; CPC thường dùng InfoNCE để phân biệt positive context-target với negatives. Không mục tiêu nào tự bảo đảm biểu diễn tốt cho mọi downstream task. Hãy kiểm soát masking, corruption, false negatives và leakage, rồi đánh giá encoder bằng **linear probe, fine-tuning và khả năng tổng quát hóa sang dữ liệu mới**.
