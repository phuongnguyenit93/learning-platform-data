# Học embedding âm thanh và truy hồi âm thanh tương tự

## 1. Bài toán: biến âm thanh thành vector có ý nghĩa

Một hệ thống tìm kiếm âm thanh cần trả lời câu hỏi: “Đoạn âm thanh nào trong kho dữ liệu gần với đoạn truy vấn nhất?”. Sự gần nhau có thể mang nhiều nghĩa. Hai bản ghi có thể giống nhau về âm sắc nhưng khác nội dung; hai tiếng còi có thể được thu bằng micro khác nhau nhưng cùng thuộc một lớp sự kiện; hai đoạn nhạc có thể cùng phong cách nhưng không có chung giai điệu.

**Audio embedding** là vector số được encoder tạo ra từ waveform hoặc đặc trưng âm thanh. Một embedding tốt cho truy hồi đặt những âm thanh liên quan gần nhau trong không gian vector và đẩy những âm thanh không liên quan ra xa, theo định nghĩa tương đồng của tác vụ.

**Audio similarity retrieval** là quy trình mã hóa âm thanh truy vấn thành vector, so sánh với vector đã lưu trong kho dữ liệu và trả về các mẫu phù hợp nhất. Hệ thống thường dùng cosine similarity hoặc inner product trên vector đã chuẩn hóa, sau đó có thể dùng approximate nearest neighbor (ANN) để tăng tốc khi kho dữ liệu lớn.

Trong chương **Biểu diễn âm thanh** của module **AI_DEEP_LEARNING**, bài học này kết nối tiền xử lý tín hiệu, học biểu diễn và đánh giá thực nghiệm. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; với âm thanh, embedding là cầu nối giữa encoder và các ứng dụng như tìm kiếm âm thanh, nhận dạng sự kiện, tìm đoạn nhạc tương tự hoặc truy hồi theo người nói.

> **Nguyên tắc:** “Tương tự” phải được định nghĩa theo mục tiêu trước khi huấn luyện. Embedding tối ưu cho nhận dạng người nói không nhất thiết phù hợp để tìm âm thanh cùng sự kiện; embedding nhạc theo thể loại không nhất thiết tìm được hai đoạn có cùng giai điệu.

### 1.1. Những loại tương đồng thường gặp

| Mục tiêu truy hồi | Hai âm thanh được xem là tương tự khi… | Ví dụ |
| --- | --- | --- |
| Ngữ nghĩa sự kiện | Chúng thể hiện cùng loại sự kiện/nguồn âm | Tiếng chó sủa ở hai môi trường khác nhau |
| Âm sắc/timbre | Màu âm, texture hoặc đặc trưng phổ gần nhau | Hai nhạc cụ có âm sắc tương tự |
| Giai điệu/nội dung nhạc | Chúng chia sẻ giai điệu, motif hoặc cấu trúc | Hai bản thu cùng một giai điệu |
| Người nói | Chúng được phát ra bởi cùng một người | Hai câu nói ở hai thời điểm |
| Môi trường | Chúng được thu trong môi trường âm học gần nhau | Tiếng ồn nhà máy và tiếng ồn máy móc cùng loại |
| Bản ghi trùng/near-duplicate | Chúng là cùng nội dung hoặc các phiên bản gần trùng | Bản nhạc cùng master, bản thu khác bitrate |

Một benchmark cần có quy tắc relevance rõ ràng. Nếu nhãn chỉ biểu thị “cùng lớp” nhưng mục tiêu sản phẩm là “cùng người nói”, metric có thể cao mà kết quả tìm kiếm vẫn sai nhu cầu.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả pipeline waveform → spectrogram/log-mel → encoder → embedding.
- Phân biệt embedding học bằng nhãn và embedding học tự giám sát/đối chiếu.
- Giải thích contrastive learning, InfoNCE, triplet loss và hard negatives.
- Chọn cách pooling, chuẩn hóa vector và metric similarity.
- Xây dựng pipeline truy hồi bằng exact search hoặc ANN index.
- Huấn luyện encoder âm thanh tối giản bằng PyTorch/torchaudio.
- Đánh giá retrieval bằng Recall@K, mAP, nDCG và các metric verification phù hợp.
- Tránh data leakage giữa các bản thu, người nói, phiên ghi hoặc track.

## 2. Từ waveform đến đặc trưng âm thanh

### 2.1. Waveform

Waveform là chuỗi mẫu rời rạc theo thời gian:

\[
x[n],\qquad n=0,\ldots,N-1.
\]

Nếu sample rate là \(f_s\) mẫu/giây, thời lượng xấp xỉ:

\[
T=\frac{N}{f_s}.
\]

Ví dụ, đoạn âm thanh dài 5 giây ở 16 kHz có:

\[
N=5\times16\,000=80\,000
\]

mẫu. Sample rate phải được ghi cùng waveform; cùng một mảng số nhưng diễn giải ở sample rate khác sẽ tương ứng thời lượng và tần số khác.

### 2.2. Các bước chuẩn hóa đầu vào

Một pipeline thường gồm:

1. Đọc file và xác định sample rate, số kênh, độ dài.
2. Chuyển stereo sang mono nếu tác vụ không cần thông tin không gian.
3. Resample về sample rate thống nhất.
4. Chuẩn hóa biên độ hoặc loudness theo protocol.
5. Cắt đoạn (crop), chia cửa sổ hoặc padding về độ dài phù hợp.
6. Tạo spectrogram/log-mel hoặc đưa waveform vào encoder trực tiếp.

Không nên tự động bỏ stereo trong bài toán định vị nguồn âm hoặc spatial audio. Với tác vụ speaker/semantic retrieval, mono có thể là baseline hợp lý, nhưng phải kiểm tra ảnh hưởng lên dữ liệu.

### 2.3. Resampling không phải đổi nhãn sample rate

Resampling tạo ra dãy mẫu mới để biểu diễn tín hiệu ở sample rate mục tiêu. Chỉ sửa metadata \(f_s\) mà không nội suy/lọc tín hiệu sẽ làm sai tốc độ phát và nội dung tần số.

Nếu hạ sample rate, thành phần vượt quá Nyquist frequency của sample rate mới cần được lọc chống aliasing. Dùng thư viện resampling có bộ lọc phù hợp; không lấy mỗi mẫu thứ \(k\) một cách tùy tiện.

### 2.4. Spectrogram STFT

Short-Time Fourier Transform (STFT) phân tích tín hiệu trong các cửa sổ ngắn, thường có overlap:

\[
X(m,k)=\sum_{n=0}^{L-1}
x[n+mH]w[n]e^{-j2\pi kn/L},
\]

trong đó:

- \(L\): độ dài frame/window.
- \(H\): hop length giữa hai frame liên tiếp.
- \(w[n]\): cửa sổ phân tích (ví dụ Hann).
- \(m\): chỉ số frame theo thời gian.
- \(k\): bin tần số.

Magnitude spectrogram:

\[
S(m,k)=|X(m,k)|
\]

hoặc power spectrogram:

\[
P(m,k)=|X(m,k)|^2.
\]

Spectrogram thể hiện cách năng lượng theo tần số thay đổi theo thời gian. Các lựa chọn window, hop, FFT size ảnh hưởng độ phân giải thời gian và tần số.

### 2.5. Mel spectrogram và log-mel

Thang Mel mô phỏng gần đúng độ phân giải tần số của thính giác: vùng tần số thấp được chia chi tiết hơn vùng tần số cao. Mel filterbank tổng hợp năng lượng từ các bin STFT thành \(M\) dải:

\[
E(m,r)=\sum_k H_r(k)P(m,k),
\]

với \(H_r(k)\) là bộ lọc Mel thứ \(r\).

Log-mel thường dùng:

\[
\boxed{L(m,r)=\log(E(m,r)+\epsilon).}
\]

Log nén dải động, giúp mô hình xử lý năng lượng trên thang thuận tiện hơn. Một số pipeline dùng dB conversion thay cho natural log; không trộn hai cách mà không ghi rõ.

### 2.6. Chọn sample rate, window và hop

| Tham số | Tác động | Cần cân nhắc |
| --- | --- | --- |
| Sample rate | Dải tần biểu diễn và số mẫu/giây | Băng thông tín hiệu, thiết bị, checkpoint |
| FFT/window size | Độ phân giải tần số/thời gian | Âm thanh có transient hay harmonic rõ |
| Hop length | Mật độ frame theo thời gian | Chi tiết chuyển động và chi phí |
| Số Mel bins | Số dải tần đầu vào | Chi tiết phổ và kích thước tensor |
| Crop duration | Ngữ cảnh encoder nhìn thấy | Sự kiện ngắn hay cấu trúc dài |

Không có bộ tham số đúng cho mọi loại âm thanh. Với tiếng động ngắn, window quá dài có thể làm mờ transient; với âm nhạc có cao độ/harmonic, độ phân giải tần số có thể quan trọng hơn.

## 3. Kiến trúc tạo audio embedding

### 3.1. CNN trên spectrogram

Có thể xem log-mel spectrogram như ảnh hai chiều: trục dọc là tần số Mel, trục ngang là thời gian. CNN dùng kernel cục bộ để học pattern như onset, harmonic, formant hoặc texture phổ.

Một CNN encoder điển hình:

1. Nhận tensor \([B,1,M,T]\).
2. Nhiều khối Conv2D, normalization và activation.
3. Pooling để giảm kích thước thời gian/tần số.
4. Global average pooling.
5. Projection layer tạo embedding chiều \(D_e\).

Ưu điểm là đơn giản, hiệu quả và dễ huấn luyện. Hạn chế là receptive field có thể chưa đủ cho quan hệ dài nếu mạng nông hoặc pooling quá mạnh.

### 3.2. CRNN

Convolutional Recurrent Neural Network kết hợp CNN và RNN/LSTM/GRU:

- CNN trích xuất pattern cục bộ theo thời gian và tần số.
- RNN xử lý chuỗi feature theo thời gian.
- Pooling hoặc hidden state tạo embedding cuối.

CRNN hữu ích khi thứ tự sự kiện theo thời gian quan trọng. Tuy nhiên, phần recurrent vẫn xử lý tuần tự, có thể tăng latency với chuỗi dài.

### 3.3. Transformer trên audio tokens

Transformer có thể nhận chuỗi frame embedding hoặc patch của spectrogram. Self-attention cho phép tổng hợp thông tin từ những thời điểm xa nhau. Cần positional encoding/time encoding để mô hình biết thứ tự và khoảng cách thời gian.

Audio Spectrogram Transformer (AST) là ví dụ kiến trúc dùng patch spectrogram theo hướng Vision Transformer. Các kiến trúc audio Transformer khác có thể dùng tokenization, convolutional frontend hoặc masking strategy riêng.

### 3.4. Encoder waveform trực tiếp

Một số mô hình học biểu diễn từ waveform bằng convolutional feature encoder rồi xử lý chuỗi latent frames. Ví dụ các họ self-supervised như wav2vec 2.0 và HuBERT học biểu diễn từ âm thanh chưa gán nhãn thông qua mục tiêu dự đoán/đối chiếu trên latent targets.

Ưu điểm:

- Học feature từ tín hiệu thay vì phụ thuộc hoàn toàn vào handcrafted representation.
- Có thể pretrain trên lượng âm thanh lớn không gán nhãn.
- Fine-tune cho ASR, speaker, event hoặc các tác vụ khác.

Hạn chế:

- Tốn compute và dữ liệu khi huấn luyện từ đầu.
- Checkpoint thường có sample rate, normalization và frontend assumptions cụ thể.
- Hidden states không tự động tối ưu cho audio similarity; cần pooling và objective phù hợp.

### 3.5. Chọn tầng và pooling

Encoder thường trả chuỗi hidden states:

\[
H=[h_1,\ldots,h_T]\in\mathbb R^{T\times D}.
\]

Để tạo vector cho clip, có thể:

- Mean pooling theo các frame hợp lệ.
- Statistics pooling (mean và standard deviation).
- Attention pooling học trọng số frame.
- Dùng token đặc biệt nếu kiến trúc có và checkpoint được huấn luyện theo cách đó.
- Pool theo cửa sổ rồi tổng hợp nhiều đoạn.

Với mean pooling có mask:

\[
\boxed{
z=\frac{\sum_{t=1}^{T}m_th_t}
{\sum_{t=1}^{T}m_t},
}
\]

trong đó \(m_t=1\) cho frame hợp lệ. Nếu bỏ qua mask, padding có thể làm embedding phụ thuộc độ dài batch thay vì nội dung âm thanh.

### 3.6. Chuẩn hóa embedding

Projection head thường tạo vector \(z\in\mathbb R^{D_e}\). L2 normalization:

\[
\boxed{\hat z=\frac{z}{\|z\|_2+\epsilon}.}
\]

Chuẩn hóa giúp cosine similarity tương đương inner product trên vector đơn vị. Nó thường hữu ích cho contrastive learning và nearest-neighbor search, nhưng không phải mọi objective đều yêu cầu chuẩn hóa; cần giữ đúng quy ước khi train và index.

## 4. Định nghĩa positive và negative pairs

### 4.1. Positive pair

Positive pair là hai mẫu được gán là liên quan theo mục tiêu retrieval. Có thể là:

- Hai đoạn cắt từ cùng một bản ghi nếu muốn nhận ra cùng nguồn âm.
- Hai bản thu của cùng một sự kiện nếu muốn tìm cùng loại sự kiện.
- Hai đoạn nhạc cùng tác phẩm hoặc cùng motif nếu mục tiêu là nhạc.
- Hai câu nói của cùng người nếu mục tiêu là speaker retrieval.
- Hai view augment từ cùng clip trong self-supervised contrastive learning.

Không nên mặc định hai đoạn cùng file luôn là positive: một file dài có thể chứa nhiều sự kiện khác nhau. Positive phải phù hợp semantic unit của tác vụ.

### 4.2. Negative pair

Negative pair là hai mẫu không liên quan theo định nghĩa đã chọn. Ví dụ:

- Tiếng còi xe so với tiếng chim nếu mục tiêu là event class.
- Hai người nói khác nhau nếu mục tiêu là speaker.
- Hai đoạn nhạc khác track nếu mục tiêu là track retrieval.

Negative sai có thể làm mô hình học sai. Hai bản thu khác nhau nhưng cùng một sự kiện/lớp có thể là false negative nếu objective coi chúng không liên quan.

### 4.3. Hard negatives

Hard negative là mẫu âm tính có vẻ gần với query theo embedding hiện tại hoặc đặc trưng bề mặt nhưng khác nhãn relevance. Ví dụ hai âm thanh cùng có tiếng động cơ nhưng một là xe máy, một là máy phát điện.

Hard negatives giúp mô hình học ranh giới tinh hơn, nhưng phải kiểm tra nhãn. Nếu hard negative thực ra là một mẫu liên quan, gradient sẽ đẩy hai mẫu đúng ra xa.

### 4.4. Batch construction

Một batch tốt cần đủ positive pairs và negative diversity. Các chiến lược:

- Hai augmentation views của mỗi clip.
- Nhiều mẫu cùng class để tạo supervised positives.
- Pairs theo speaker/session/track ID.
- Semi-hard negative mining trong batch hoặc từ memory bank.

Batch size lớn tạo nhiều in-batch negatives hơn nhưng tốn bộ nhớ. Cần tránh để nhiều crop gần trùng của cùng recording trở thành negatives của nhau.

## 5. Contrastive learning và các loss thường dùng

### 5.1. Contrastive objective

Mục tiêu chung là kéo embedding positive gần nhau và đẩy embedding negative xa nhau. Một cách xây dựng là dùng similarity score:

\[
s_{ij}=\frac{\hat z_i^\top\hat z_j}{\tau},
\]

trong đó \(\tau>0\) là temperature của contrastive loss. Temperature ở đây điều chỉnh độ sắc của phân phối logits trong objective huấn luyện; không nhầm với temperature sampling của language model.

### 5.2. InfoNCE với in-batch negatives

Giả sử mỗi audio clip có hai views \(z_i^{(a)}\), \(z_i^{(b)}\). Với anchor view \(a\), view \(b\) cùng clip là positive, các view của clip khác trong batch là negatives:

\[
\boxed{
\mathcal L_{a\rightarrow b}
=-\frac{1}{B}\sum_{i=1}^{B}
\log
\frac{\exp(\operatorname{sim}(z_i^{(a)},z_i^{(b)})/\tau)}
{\sum_{j=1}^{B}
\exp(\operatorname{sim}(z_i^{(a)},z_j^{(b)})/\tau)}.
}
\]

Có thể tính thêm chiều \(b\rightarrow a\) và lấy trung bình để objective đối xứng:

\[
\mathcal L_{\mathrm{sym}}
=\frac{1}{2}
(\mathcal L_{a\rightarrow b}+\mathcal L_{b\rightarrow a}).
\]

Với cosine similarity trên vector L2-normalized, \(\operatorname{sim}(u,v)=u^\top v\).

### 5.3. Triplet loss

Triplet gồm anchor \(a\), positive \(p\), negative \(n\):

\[
\boxed{
\mathcal L_{\mathrm{triplet}}
=\max(0,d(a,p)-d(a,n)+\alpha),
}
\]

trong đó \(d\) là distance và \(\alpha>0\) là margin. Loss bằng 0 khi negative xa anchor hơn positive ít nhất margin.

Triplet loss phụ thuộc cách chọn triplets. Nếu negative quá dễ, loss nhanh bằng 0 và học ít; nếu negative sai nhãn, mô hình bị phạt sai.

### 5.4. Supervised contrastive loss

Khi có class labels hoặc identity labels, supervised contrastive loss có thể dùng mọi mẫu cùng class làm positives cho một anchor, thay vì chỉ một view cùng clip. Điều này tạo nhiều quan hệ tích cực trong batch và phù hợp với mục tiêu class/identity retrieval.

Tuy nhiên, nhãn class có thể quá thô. Nếu truy hồi cần phân biệt các âm thanh trong cùng lớp, kéo tất cả mẫu cùng class về một vùng có thể làm mất đặc trưng cần thiết.

### 5.5. Chọn objective theo mục tiêu

| Objective | Khi phù hợp | Điểm cần kiểm tra |
| --- | --- | --- |
| InfoNCE / NT-Xent | Self-supervised với hai views hoặc pair labels | False negatives, batch size, temperature |
| Triplet loss | Có anchor-positive-negative rõ ràng | Mining strategy, margin |
| Supervised contrastive | Có class/identity labels | Độ chi tiết và độ tin cậy của labels |
| Classification pretraining | Có nhãn lớp và cần feature khởi tạo | Embedding có phân biệt trong cùng lớp hay không |
| Multi-task | Cần nhiều mục tiêu như event + speaker | Cân bằng loss và xung đột mục tiêu |

## 6. Augmentation cho audio contrastive learning

### 6.1. Mục đích

Augmentation tạo hai phiên bản khác nhau nhưng vẫn giữ thuộc tính mà embedding cần bất biến. Nếu muốn tìm cùng sự kiện bất kể âm lượng, gain augmentation có thể hợp lý. Nếu muốn tìm khác biệt về loudness, gain augmentation quá mạnh có thể xóa mất tín hiệu cần học.

### 6.2. Các augmentation phổ biến

| Augmentation | Thao tác | Rủi ro |
| --- | --- | --- |
| Random gain | Nhân waveform với hệ số biên độ | Có thể xóa đặc trưng loudness |
| Additive noise | Thêm nhiễu nền | Quá mạnh làm đổi lớp hoặc che sự kiện |
| Time shift/crop | Dịch hoặc cắt đoạn | Có thể cắt mất sự kiện ngắn |
| Time masking | Che một vùng thời gian trên spectrogram | Có thể che toàn bộ event |
| Frequency masking | Che một dải tần | Có thể bỏ đặc trưng âm sắc quan trọng |
| Time stretch | Thay tốc độ/thời lượng | Có thể làm thay đổi pitch tùy cách triển khai |
| Pitch shift | Dịch cao độ | Không phù hợp nếu pitch là nhãn/đặc trưng |
| Reverb | Mô phỏng phản xạ phòng | Có thể làm thay đổi nhận diện môi trường |
| Mixup | Trộn hai mẫu và nhãn/target | Khó định nghĩa relevance của hỗn hợp |

### 6.3. Augmentation phải bảo toàn relevance

Đối với speaker retrieval, pitch shift mạnh có thể làm sai identity cues. Đối với music key retrieval, pitch shift có thể thay đổi chính đặc tính cần tìm. Đối với environmental sound retrieval, noise augmentation nhẹ có thể giúp chống khác biệt micro/địa điểm.

Luôn tạo một tập validation có biến thiên thực tế để kiểm tra augmentation có giúp tổng quát hóa hay làm giảm khả năng phân biệt cần thiết.

### 6.4. Augmentation hai view

Hai view từ cùng clip có thể dùng các biến đổi độc lập:

\[
x_i^{(a)}=t_a(x_i),\qquad
x_i^{(b)}=t_b(x_i),
\]

trong đó \(t_a,t_b\) được lấy ngẫu nhiên từ augmentation family. Encoder học để:

\[
f_\theta(x_i^{(a)})\approx f_\theta(x_i^{(b)})
\]

trong không gian embedding. Dấu “gần nhau” ở đây do loss định nghĩa; không có nghĩa waveform hoặc spectrogram phải giống nhau.

## 7. Pipeline dữ liệu và chia tập

### 7.1. Metadata cần lưu

Mỗi audio item nên có:

- Audio ID và file path/URI.
- Sample rate, số kênh, thời lượng.
- Recording/source ID.
- Track/song ID hoặc event ID nếu có.
- Speaker ID, session ID hoặc device ID nếu liên quan.
- Nhãn relevance/class và mức độ tin cậy.
- Split và nguồn dữ liệu.

Metadata giúp tạo positive/negative pairs và kiểm soát leakage.

### 7.2. Chia train/validation/test đúng semantic unit

Không chia ngẫu nhiên từng crop nếu các crop đến từ cùng một recording. Khi đó một đoạn gần trùng có thể nằm ở train và một đoạn khác ở test, khiến retrieval score cao giả tạo.

Tùy tác vụ, có thể group split theo:

- Recording/source ID.
- Speaker ID.
- Track/song ID.
- Session hoặc thiết bị thu.
- Địa điểm/ngày thu.

Ví dụ, nếu mục tiêu là nhận dạng speaker trên phiên ghi mới, cần tách speaker/session theo đúng khả năng tổng quát hóa muốn đo. Nếu mục tiêu là tìm các crop từ cùng recording, có thể cần một protocol khác; phải mô tả rõ query và gallery có thể chia sẻ recording ID hay không.

### 7.3. Query và gallery

Trong retrieval evaluation:

- **Gallery/index:** tập audio đã mã hóa và lưu vector.
- **Query:** tập âm thanh truy vấn.
- **Relevance labels:** quy định item nào được xem là kết quả đúng cho mỗi query.

Query và gallery cần được tách theo protocol. Nếu query chính là bản sao của item trong gallery, metric chủ yếu đo duplicate lookup chứ chưa đo semantic similarity tổng quát.

### 7.4. Kiểm tra dữ liệu trước huấn luyện

- Phát hiện file hỏng, im lặng hoặc clipping.
- Kiểm tra sample rate thực tế và metadata.
- Kiểm tra độ dài, mức loudness và kênh.
- Phát hiện duplicate/near-duplicate.
- Xem phân bố nhãn và số mẫu theo nguồn.
- Xác nhận split không giao nhau ở semantic unit cần tách.

## 8. Xây dựng encoder audio embedding bằng PyTorch

### 8.1. Dataset đọc và chuẩn hóa waveform

Ví dụ sau dùng torchaudio. Mỗi item được chuyển mono, resample về sample rate mục tiêu và crop/pad về số mẫu cố định để DataLoader có thể ghép batch. Trong hệ thống thực tế, cần xác định chính sách crop (random khi train, center khi evaluation) và giữ metadata để truy vết.

```python
import torch
import torchaudio
from torch.utils.data import Dataset, DataLoader


class AudioCropDataset(Dataset):
    def __init__(
        self,
        paths,
        sample_rate=16000,
        duration=5.0,
        training=True,
    ):
        self.paths = [str(p) for p in paths]
        self.sample_rate = sample_rate
        self.num_samples = int(sample_rate * duration)
        self.training = training

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        waveform, original_sr = torchaudio.load(self.paths[index])
        # waveform: [channels, time]
        if waveform.numel() == 0 or waveform.shape[-1] == 0:
            raise ValueError(f"Audio rỗng hoặc không đọc được: {self.paths[index]}")
        waveform = waveform.mean(dim=0, keepdim=True)

        if original_sr != self.sample_rate:
            waveform = torchaudio.functional.resample(
                waveform, original_sr, self.sample_rate
            )

        length = waveform.shape[-1]
        if length > self.num_samples:
            if self.training:
                start = torch.randint(
                    0, length - self.num_samples + 1, (1,)
                ).item()
            else:
                start = (length - self.num_samples) // 2
            waveform = waveform[:, start:start + self.num_samples]
            valid_samples = self.num_samples
        elif length < self.num_samples:
            valid_samples = length
            waveform = torch.nn.functional.pad(
                waveform, (0, self.num_samples - length)
            )
        else:
            valid_samples = self.num_samples

        return waveform.squeeze(0), torch.tensor(valid_samples, dtype=torch.long)


# train_paths là danh sách đường dẫn audio đã được chia train theo recording/source.
train_dataset = AudioCropDataset(train_paths, training=True)
train_loader = DataLoader(
    train_dataset, batch_size=32, shuffle=True, num_workers=4,
    pin_memory=True, drop_last=True
)
```

Dataset này minh họa một crop cho mỗi file. Nếu một file chứa nhiều sự kiện hoặc nhiều người nói, cần cắt theo annotation/segment ID thay vì lấy crop tùy ý. Không để crop padding dài trở thành positive nếu phần nội dung thật quá ngắn.

### 8.2. Augmentation waveform đơn giản

```python
import torch


def augment_waveform(batch):
    # batch: [B, samples], cùng sample rate và cùng chiều dài.
    batch = batch.clone()
    batch_size = batch.shape[0]
    device = batch.device

    # Random gain độc lập theo item.
    gain_db = torch.empty(
        batch_size, 1, device=device
    ).uniform_(-6.0, 6.0)
    gain = 10.0 ** (gain_db / 20.0)
    batch = batch * gain

    # Additive noise theo mức tương đối với RMS từng item.
    rms = batch.pow(2).mean(dim=-1, keepdim=True).sqrt().clamp_min(1e-5)
    noise_scale = torch.empty(
        batch_size, 1, device=device
    ).uniform_(0.0, 0.03)
    noise = torch.randn_like(batch) * rms * noise_scale
    batch = batch + noise

    return batch.clamp(-1.0, 1.0)
```

Augmentation này chỉ là ví dụ nhẹ. Nó không thay thế noise recording thực, room impulse response, time/frequency masking hoặc augmentation chuyên biệt cho tác vụ.

### 8.3. CNN encoder từ log-mel spectrogram

Encoder dưới đây nhận waveform \([B,T]\), tạo log-mel \([B,1,M,F]\), qua CNN và masked mean pooling theo thời gian để thu vector cố định. L2 normalization được áp dụng ở đầu ra để dùng cosine similarity/InfoNCE.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchaudio


class AudioEmbeddingCNN(nn.Module):
    def __init__(
        self,
        sample_rate=16000,
        n_mels=64,
        embedding_dim=128,
    ):
        super().__init__()
        self.hop_length = 160
        self.mel = torchaudio.transforms.MelSpectrogram(
            sample_rate=sample_rate,
            n_fft=400,
            win_length=400,
            hop_length=self.hop_length,
            n_mels=n_mels,
            power=2.0,
        )
        self.features = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, padding=1, bias=False),
            nn.GroupNorm(4, 32),
            nn.GELU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1, bias=False),
            nn.GroupNorm(8, 64),
            nn.GELU(),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, kernel_size=3, padding=1, bias=False),
            nn.GroupNorm(8, 128),
            nn.GELU(),
        )
        self.projection = nn.Linear(128, embedding_dim)

    def forward(self, waveform, valid_samples=None):
        # waveform: [B, samples]
        mel_power = self.mel(waveform)
        log_mel = torch.log(mel_power.clamp_min(1e-6))

        if valid_samples is None:
            valid_frame_counts = torch.full(
                (waveform.shape[0],), log_mel.shape[-1],
                dtype=torch.long, device=waveform.device,
            )
        else:
            valid_samples = valid_samples.to(
                device=waveform.device, dtype=torch.long
            )
            # MelSpectrogram mặc định center=True.
            valid_frame_counts = (
                valid_samples // self.hop_length + 1
            ).clamp(min=1, max=log_mel.shape[-1])

        # Chỉ dùng frame hợp lệ để tính thống kê, không để padding
        # làm thay đổi mean/std của clip ngắn.
        frame_mask = (
            torch.arange(log_mel.shape[-1], device=log_mel.device)[None, :]
            < valid_frame_counts[:, None]
        )[:, None, :]
        valid_weight = frame_mask.to(log_mel.dtype)
        valid_count = (
            valid_weight.sum(dim=-1, keepdim=True) * log_mel.shape[-2]
        ).clamp_min(1.0)
        mean = (
            (log_mel * valid_weight).sum(dim=(-2, -1), keepdim=True)
            / valid_count
        )
        variance = (
            ((log_mel - mean).square() * valid_weight)
            .sum(dim=(-2, -1), keepdim=True)
            / valid_count
        )
        std = variance.sqrt().clamp_min(1e-5)
        log_mel = (log_mel - mean) / std

        x = log_mel.unsqueeze(1)  # [B, 1, n_mels, frames]
        x = self.features(x)
        # Hai MaxPool2d(2) giảm số frame theo hệ số 4.
        valid_frames = (valid_frame_counts // 4).clamp(
            min=1, max=x.shape[-1]
        )

        time_mask = (
            torch.arange(x.shape[-1], device=x.device)[None, :]
            < valid_frames[:, None]
        )[:, None, None, :]
        pooled_sum = (x * time_mask).sum(dim=(2, 3))
        pooled_count = (
            valid_frames.to(x.dtype) * x.shape[2]
        ).clamp_min(1.0)
        x = pooled_sum / pooled_count[:, None]
        z = self.projection(x)
        return F.normalize(z, p=2, dim=-1)


# model = AudioEmbeddingCNN(sample_rate=16000, embedding_dim=128)
# embeddings = model(waveform_batch)  # [B, 128]
```

Chuẩn hóa mean/std theo các frame hợp lệ làm giảm khác biệt loudness tổng thể. Nếu mục tiêu truy hồi phụ thuộc âm lượng hoặc dynamic range, cần bỏ/điều chỉnh bước này và thiết kế thí nghiệm riêng. Mask ở đây loại frame padding khỏi thống kê đầu vào và phép pooling cuối; convolution và GroupNorm vẫn có thể chịu ảnh hưởng ở vùng biên của clip ngắn. Nếu clip ngắn xuất hiện thường xuyên, nên dùng length buckets, crop policy phù hợp hoặc các lớp xử lý mask-aware. Kiến trúc CNN là baseline minh họa, không phải mô hình đạt SOTA.

## 9. Huấn luyện bằng contrastive InfoNCE

### 9.1. Loss đối xứng với hai views

```python
import torch
import torch.nn.functional as F


def symmetric_info_nce(z_a, z_b, temperature=0.07):
    if z_a.shape != z_b.shape:
        raise ValueError("Hai view phải có cùng shape")
    if z_a.shape[0] < 2:
        raise ValueError("In-batch negatives cần batch size >= 2")
    if temperature <= 0:
        raise ValueError("temperature phải lớn hơn 0")

    z_a = F.normalize(z_a, dim=-1)
    z_b = F.normalize(z_b, dim=-1)
    logits = (z_a @ z_b.T) / temperature
    targets = torch.arange(z_a.shape[0], device=z_a.device)

    loss_ab = F.cross_entropy(logits, targets)
    loss_ba = F.cross_entropy(logits.T, targets)
    return 0.5 * (loss_ab + loss_ba)
```

Trong batch này, phần tử ở cùng chỉ số là positive pair; các phần tử khác chỉ được xem là negatives nếu dữ liệu được lấy mẫu đúng. Nếu batch có hai crop khác nhau từ cùng một recording hoặc cùng một class relevance, chúng có thể là false negatives. Khi đó cần thay đổi batch sampler hoặc dùng supervised/multi-positive contrastive loss.

### 9.2. Vòng huấn luyện tối giản

```python
import torch


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = AudioEmbeddingCNN(
    sample_rate=16000,
    n_mels=64,
    embedding_dim=128,
).to(device)

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=3e-4,
    weight_decay=1e-4,
)

for epoch in range(20):
    model.train()
    running_loss = 0.0
    num_batches = 0

    for waveforms, valid_samples in train_loader:
        waveforms = waveforms.to(device, non_blocking=True)
        valid_samples = valid_samples.to(device, non_blocking=True)
        view_a = augment_waveform(waveforms)
        view_b = augment_waveform(waveforms)

        z_a = model(view_a, valid_samples)
        z_b = model(view_b, valid_samples)
        loss = symmetric_info_nce(z_a, z_b, temperature=0.07)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
        optimizer.step()

        running_loss += float(loss.detach())
        num_batches += 1

    mean_loss = running_loss / max(num_batches, 1)
    print(f"epoch={epoch + 1}, loss={mean_loss:.4f}")
```

Đây là self-supervised baseline dựa trên hai augmentation views. Nó học invariance đối với augmentation đã chọn, nhưng chưa chắc học đúng relevance của ứng dụng. Cần validation retrieval định kỳ; training loss giảm không chứng minh Recall@K tăng.

`drop_last=True` giữ batch huấn luyện có kích thước ổn định cho in-batch negatives. Đảm bảo tập train có ít nhất một batch đầy đủ; nếu dữ liệu ít, giảm batch size nhưng vẫn phải có tối thiểu hai clip trong mỗi batch.

### 9.3. Huấn luyện có nhãn

Nếu có labels, có thể dùng:

- Classification head để học phân biệt lớp, sau đó lấy penultimate layer làm embedding.
- Supervised contrastive loss để gom mẫu cùng lớp.
- Triplet loss với identity/event-aware sampling.
- Multi-task loss kết hợp classification và contrastive.

Ví dụ tổng quát:

\[
\mathcal L=
\lambda_{\mathrm{cls}}\mathcal L_{\mathrm{cls}}
+\lambda_{\mathrm{con}}\mathcal L_{\mathrm{contrastive}}.
\]

Các hệ số \(\lambda\) cần được chọn trên validation. Nếu classification loss chi phối hoàn toàn, embedding có thể tách lớp tốt nhưng không giữ được cấu trúc tương đồng bên trong lớp.

## 10. Tạo embedding và xây dựng chỉ mục truy hồi

### 10.1. Encode gallery

Sau huấn luyện, chuyển model sang eval mode và inference mode. Dùng cùng preprocessing, crop policy, sample rate, Mel parameters và normalization như khi tạo query embeddings.

```python
import torch


@torch.inference_mode()
def encode_loader(model, loader, device):
    model.eval()
    all_embeddings = []
    for waveforms, valid_samples in loader:
        waveforms = waveforms.to(device, non_blocking=True)
        valid_samples = valid_samples.to(device, non_blocking=True)
        embeddings = model(waveforms, valid_samples)
        all_embeddings.append(embeddings.cpu())
    return torch.cat(all_embeddings, dim=0)


# gallery_embeddings = encode_loader(model, gallery_loader, device)
# query_embeddings = encode_loader(model, query_loader, device)
```

Giữ mapping giữa row index và audio metadata. Không chỉ lưu vector; cần lưu audio ID, nguồn, duration, label/relevance và model version.

### 10.2. Cosine similarity

Với hai vector \(u,v\):

\[
\boxed{
\operatorname{cos}(u,v)=
\frac{u^\top v}{\|u\|_2\|v\|_2}.
}
\]

Giá trị gần 1 biểu thị cùng hướng; gần 0 biểu thị gần trực giao; gần -1 biểu thị ngược hướng. Với embedding L2-normalized, cosine similarity bằng inner product:

\[
\hat u^\top\hat v=\operatorname{cos}(u,v).
\]

### 10.3. Euclidean distance

\[
d_2(u,v)=\|u-v\|_2.
\]

Với vector đơn vị:

\[
\boxed{
\|\hat u-\hat v\|_2^2
=2-2\hat u^\top\hat v.
}
\]

Do đó, xếp hạng theo cosine similarity và Euclidean distance tương đương nếu tất cả vector đã được chuẩn hóa cùng cách. Nếu vector chưa chuẩn hóa, hai metric có thể xếp hạng khác nhau vì Euclidean còn chịu ảnh hưởng norm.

### 10.4. Exact nearest-neighbor search

Với gallery nhỏ/vừa, có thể tính ma trận similarity:

\[
S=QG^\top,
\]

trong đó \(Q\in\mathbb R^{N_q\times D}\) và \(G\in\mathbb R^{N_g\times D}\) đều đã chuẩn hóa. Top-k theo từng hàng là các ứng viên gần nhất.

```python
import torch


def exact_topk(query_embeddings, gallery_embeddings, k=10):
    query_embeddings = torch.nn.functional.normalize(
        query_embeddings, dim=-1
    )
    gallery_embeddings = torch.nn.functional.normalize(
        gallery_embeddings, dim=-1
    )
    scores = query_embeddings @ gallery_embeddings.T
    k = min(k, gallery_embeddings.shape[0])
    values, indices = scores.topk(k, dim=-1)
    return values, indices
```

Độ phức tạp tính toán xấp xỉ \(O(N_qN_gD)\); lưu toàn bộ score matrix cần \(O(N_qN_g)\) bộ nhớ. Với gallery lớn, không nhất thiết tạo ma trận đầy đủ.

### 10.5. Approximate Nearest Neighbor với FAISS

FAISS hỗ trợ exact và approximate vector search. Với vector đã chuẩn hóa, inner product tương đương cosine similarity:

```python
import faiss
import numpy as np


# gallery_embeddings: torch.Tensor [N, D], đã encode.
gallery = gallery_embeddings.detach().cpu().numpy().astype("float32")
query = query_embeddings.detach().cpu().numpy().astype("float32")

faiss.normalize_L2(gallery)
faiss.normalize_L2(query)

dimension = gallery.shape[1]
index = faiss.IndexFlatIP(dimension)  # exact inner-product search
index.add(gallery)

k = 10
scores, indices = index.search(query, k)
print(scores.shape, indices.shape)
```

IndexFlatIP là exact search, dễ dùng làm baseline. Với dữ liệu lớn hơn, có thể khảo sát HNSW, IVF hoặc IVF-PQ để giảm latency/chi phí bộ nhớ. ANN có thể bỏ sót nearest neighbors thật; phải đo recall của index so với exact search trên tập query đại diện.

### 10.6. Metadata và hậu xử lý

Sau khi lấy top-k indices, ánh xạ về metadata:

- Audio ID và URI.
- Tên sự kiện/track/speaker nếu được phép hiển thị.
- Thời điểm bắt đầu/kết thúc của crop.
- Score similarity.
- Nguồn và quyền sử dụng.

Có thể lọc kết quả cùng recording, cùng source hoặc trùng nội dung tùy mục tiêu. Hậu xử lý phải được đưa vào evaluation protocol để không báo metric của index thô nhưng triển khai lại dùng logic khác.

## 11. Đánh giá chất lượng audio retrieval

### 11.1. Recall@K

Với query \(q\), gọi \(R_q\) là tập gallery items liên quan và \(N_q^K\) là top-k kết quả. Recall@K:

\[
\boxed{
\operatorname{Recall@K}(q)=
\frac{|N_q^K\cap R_q|}{|R_q|}.
}
\]

Recall@K cao nghĩa là nhiều item liên quan xuất hiện trong top-k. Nếu một query có nhiều relevant items, metric đo tỷ lệ relevant items được tìm thấy.

### 11.2. Precision@K

\[
\boxed{
\operatorname{Precision@K}(q)=
\frac{|N_q^K\cap R_q|}{K}.
}
\]

Precision@K đo tỷ lệ kết quả top-k là relevant. Với số relevant items ít, có thể dùng \(K\) hiệu dụng hoặc quy ước khi gallery có ít hơn K items; phải thống nhất protocol.

### 11.3. Average Precision và mAP

Average Precision (AP) trung bình precision tại các rank mà một relevant item xuất hiện:

\[
\boxed{
\operatorname{AP}(q)=
\frac{1}{|R_q|}
\sum_{k=1}^{N_g}
\operatorname{Precision@k}(q)\,
\operatorname{rel}_q(k),
}
\]

trong đó \(\operatorname{rel}_q(k)\in\{0,1\}\) biểu thị kết quả ở rank \(k\) có liên quan hay không. mAP là trung bình AP qua các query:

\[
\operatorname{mAP}=\frac{1}{N_q}\sum_q\operatorname{AP}(q).
\]

AP/mAP xét thứ hạng của toàn bộ relevant items, không chỉ top-k cố định. Cần quy định cách xử lý query không có relevant gallery item; thường loại query đó khỏi mAP hoặc dùng quy ước benchmark rõ ràng.

### 11.4. nDCG@K

Nếu relevance có nhiều mức (ví dụ cùng bản ghi = 3, cùng sự kiện = 2, cùng chủ đề = 1), Normalized Discounted Cumulative Gain phù hợp hơn nhãn nhị phân:

\[
\operatorname{DCG@K}
=\sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)},
\]

\[
\boxed{
\operatorname{nDCG@K}
=\frac{\operatorname{DCG@K}}
{\operatorname{IDCG@K}}.
}
\]

IDCG là DCG của thứ hạng lý tưởng. nDCG nằm trong \([0,1]\) theo định nghĩa chuẩn và đánh giá cả relevance grade lẫn thứ tự kết quả.

### 11.5. Verification: ROC, EER

Nếu bài toán là quyết định hai đoạn có cùng speaker/identity hay không, có thể đánh giá verification:

- ROC curve: TPR theo FPR ở các threshold.
- AUC: diện tích dưới ROC.
- EER: điểm mà false acceptance rate và false rejection rate bằng nhau (hoặc gần bằng nhau theo nội suy).

Verification metrics không thay thế retrieval metrics. Một embedding có thể phân biệt same/different tốt ở một threshold nhưng chưa chắc xếp hạng gallery nhiều relevant items tốt.

### 11.6. Metric cho ANN index

Đánh giá hai lớp:

1. **Embedding quality:** Recall@K/mAP/nDCG so với exact similarity trên gallery.
2. **Index quality:** ANN recall so với exact nearest neighbors, latency, throughput và memory.

Nếu ANN recall thấp, không thể quy toàn bộ lỗi retrieval cho encoder. Cần phân biệt encoder không học được quan hệ với index xấp xỉ bỏ sót neighbor.

## 12. Phân tích lỗi và cải thiện retrieval

### 12.1. Xem top-k kết quả theo query

Với từng query, xem:

- Audio truy vấn và các kết quả top-k.
- Similarity scores.
- Label/relevance và nguồn recording.
- Duration/crop offset.
- Sample rate và preprocessing.
- Loại lỗi: false match, miss, near-duplicate hoặc noise.

Nghe trực tiếp các cặp truy vấn/kết quả thường giúp hiểu lỗi mà chỉ nhìn score không thấy. Với dữ liệu nhạy cảm, cần tuân thủ quyền truy cập và chính sách lưu/nghe audio.

### 12.2. Phân tích theo nhóm

Tách metric theo:

- Loại sự kiện/nhạc cụ/genre/speaker.
- Độ dài clip.
- SNR hoặc mức nhiễu.
- Thiết bị/micro và môi trường thu.
- Sample rate.
- Nguồn dữ liệu và session.
- Clip ngắn, clip im lặng hoặc nhiều sự kiện.

Một model có thể đạt mAP tốt trung bình nhưng kém rõ rệt với âm thanh ngoài trời hoặc micro khác miền.

### 12.3. Các nguyên nhân retrieval sai

| Triệu chứng | Nguyên nhân có thể | Thử nghiệm tiếp |
| --- | --- | --- |
| Cùng sự kiện nhưng score thấp | Augmentation không đủ, domain shift | Thêm biến thiên thiết bị/nhiễu hợp lý |
| Âm thanh khác nhưng score cao | False negatives hoặc nhãn relevance quá thô | Rà soát hard negatives và label policy |
| Tìm được cùng recording nhưng không cùng sự kiện | Crop sampling tạo leakage hoặc embedding thiên source | Split theo recording, kiểm tra event-level relevance |
| Clip dài bị score bất ổn | Mean pooling làm loãng sự kiện ngắn | Attention pooling, sliding windows hoặc max pooling |
| Nhạc cụ cùng họ bị gộp | Objective chỉ học class coarse | Thêm fine-grained labels/positive-negative pairs |
| Kết quả lệch theo sample rate | Resampling/preprocessing không nhất quán | Audit sample rate và filter |
| Recall exact cao nhưng ANN thấp | Index approximation quá mạnh | Tune nprobe/efSearch hoặc chọn index khác |
| Embedding collapse | Objective/batch/augmentation lỗi | Theo dõi variance, pairwise similarities và negatives |

### 12.4. Kiểm tra embedding collapse

Nếu mọi clip có vector gần như giống nhau, contrastive training không học được không gian phân biệt. Kiểm tra:

- Norm trước/sau normalization.
- Phân bố cosine similarity giữa positive và negative pairs.
- Variance theo từng chiều embedding.
- Số lượng unique nearest neighbors.
- Embedding có thay đổi khi thay input hay không.
- Batch có đủ negatives và labels có đúng không.

Chỉ nhìn training loss có thể bỏ sót collapse hoặc shortcut learning.

## 13. Thực nghiệm ablation và chọn mô hình

### 13.1. Các ablation hữu ích

| Thay đổi | Câu hỏi |
| --- | --- |
| Waveform encoder vs log-mel CNN | Frontend nào phù hợp dữ liệu và compute? |
| Mean vs attention pooling | Sự kiện có phân bố không đều theo thời gian không? |
| Có/không L2 normalization | Norm có mang tín hiệu hữu ích hay làm lệch similarity? |
| InfoNCE vs triplet | Objective nào phù hợp nhãn/pair structure? |
| Temperature khác nhau | Phân phối logits và hard negatives thay đổi ra sao? |
| Augmentation nhẹ/mạnh | Invariance có làm mất đặc trưng cần truy hồi không? |
| Embedding dimension | Chất lượng và chi phí lưu trữ cân bằng thế nào? |
| CNN vs AST/pretrained encoder | Pretraining có giúp tổng quát hóa không? |

### 13.2. Protocol công bằng

Khi so mô hình:

1. Cố định train/validation/test split và relevance definition.
2. Cố định query/gallery protocol.
3. Dùng cùng audio preprocessing hoặc ghi rõ khác biệt.
4. Dùng cùng ngân sách tuning và số seed nếu có thể.
5. Chọn checkpoint bằng validation mAP/Recall@K phù hợp.
6. Chỉ đánh giá test sau khi khóa pipeline.
7. Báo metric retrieval cùng latency, throughput, memory và embedding dimension.

### 13.3. Bảng báo cáo mẫu

| Encoder | Loss | Embedding dim | Recall@10 ↑ | mAP ↑ | nDCG@10 ↑ | Latency/query ↓ |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Log-mel CNN | InfoNCE | 128 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| CNN + supervised contrastive | SupCon | 128 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Pretrained audio Transformer | Fine-tune | 256 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

Đây là mẫu bảng để điền kết quả thực nghiệm, không phải số liệu benchmark.

### 13.4. Lựa chọn theo ràng buộc hệ thống

Một encoder lớn có thể tăng mAP nhưng làm latency encode query và chi phí index cao hơn. Nếu gallery được encode offline, query latency có thể là yếu tố quyết định; nếu audio đến liên tục và cần index online, throughput encode và cập nhật index cũng quan trọng.

Nên chọn mô hình trên Pareto trade-off giữa retrieval quality, latency, memory, storage và khả năng cập nhật.

## 14. Triển khai và vận hành kho audio embedding

### 14.1. Offline indexing

Quy trình thường gồm:

1. Thu thập audio hợp lệ và metadata.
2. Chuẩn hóa/resample/crop theo phiên bản preprocessing.
3. Encode gallery thành vector.
4. L2 normalize nếu dùng cosine/inner product.
5. Tạo exact hoặc ANN index.
6. Lưu mapping vector row → audio ID/segment ID.
7. Version hóa model, tokenizer/feature config và index.

### 14.2. Online query

Khi nhận query:

1. Kiểm tra định dạng và sample rate.
2. Áp dụng cùng preprocessing.
3. Encode bằng đúng model version.
4. Chuẩn hóa vector cùng quy ước.
5. Search top-k trong index.
6. Lọc quyền truy cập/metadata và áp dụng hậu xử lý.
7. Trả audio IDs, score và metadata cho phép hiển thị.

### 14.3. Version compatibility

Embedding từ hai checkpoint khác nhau thường không cùng hệ tọa độ. Nếu cập nhật encoder, nên tạo index mới hoặc thực hiện migration có đánh giá; không trộn tùy tiện vector cũ và mới. Lưu checksum/version cho:

- Model weights.
- Sample rate, channel policy, crop length.
- STFT/Mel parameters.
- Normalization và augmentation-independent inference path.
- Embedding dimension và L2 normalization.
- ANN index type và search parameters.

### 14.4. Theo dõi drift

Âm thanh mới có thể đến từ thiết bị, môi trường hoặc loại nội dung khác train set. Theo dõi:

- Phân bố embedding norm và cosine similarities.
- Tỷ lệ query không có kết quả đủ score.
- Phân bố top-k labels/source.
- Latency và lỗi decode.
- Recall/quality trên tập kiểm tra định kỳ có nhãn.

Không tự động coi score thấp là “không liên quan” nếu chưa calibration threshold theo validation và mức false acceptance/false rejection chấp nhận được.

## 15. Bài tập tự kiểm tra

Các số liệu sau là tình huống luyện tập, không phải kết quả benchmark của một mô hình cụ thể.

### Bài 1 — Số mẫu waveform

Một clip dài 3,5 giây được lấy mẫu ở 16 kHz. Clip có bao nhiêu sample? Nếu resample sang 8 kHz, cần thao tác gì với tín hiệu?

### Bài 2 — Định nghĩa positive

Bạn xây dựng hệ thống tìm âm thanh cùng loại sự kiện “tiếng còi xe”. Một clip còi xe trong đường hầm và một clip còi xe ngoài trời có thể là positive hay negative? Giải thích theo relevance definition.

### Bài 3 — Cosine similarity

Hai embedding đã chuẩn hóa:

\[
u=[1,0],\qquad
v=[0{,}8,0{,}6].
\]

Tính cosine similarity và squared Euclidean distance.

### Bài 4 — InfoNCE

Một batch có \(B=4\) clip, mỗi clip tạo hai views. Với mỗi anchor ở view A, có bao nhiêu positive trong view B và bao nhiêu in-batch negatives theo công thức một-positive? Vì sao false negatives có thể xuất hiện?

### Bài 5 — Triplet loss

Cho \(d(a,p)=0{,}3\), \(d(a,n)=0{,}8\), margin \(\alpha=0{,}2\). Tính triplet loss. Nếu negative distance giảm còn 0,4 thì loss bằng bao nhiêu?

### Bài 6 — Recall@K

Một query có 5 relevant items trong gallery. Top-10 kết quả chứa 3 relevant items. Tính Recall@10. Với một query khác có 10 relevant items trong gallery và top-10 chứa 8 relevant items, Recall@10 bằng bao nhiêu?

### Bài 7 — Split leakage

Một recording dài 10 phút được chia thành 100 crop. Nhóm nghiên cứu chia ngẫu nhiên crop vào train và test. Vì sao cách chia này có thể làm retrieval score cao giả tạo? Nêu cách chia thay thế.

### Bài 8 — Thiết kế thực nghiệm

Bạn cần xây hệ thống tìm âm thanh tương tự từ kho 1 triệu clip. Hãy đề xuất pipeline encoder, loss, vector index, metric đánh giá và các yếu tố vận hành cần đo. Nêu cách tách lỗi encoder khỏi lỗi ANN index.

### Đáp án và hướng tự đối chiếu

**Bài 1.**

\[
N=3{,}5\times16\,000=\boxed{56\,000\text{ samples}}.
\]

Khi đổi sang 8 kHz, phải resample tín hiệu bằng bộ lọc phù hợp để tạo chuỗi mẫu mới; không chỉ sửa metadata sample rate.

**Bài 2.** Nếu mục tiêu chỉ là cùng loại sự kiện, hai clip có thể là positive dù môi trường thu khác nhau. Nếu mục tiêu là truy hồi cùng recording/environment, chúng có thể không phải positive. Relevance definition quyết định nhãn.

**Bài 3.** Cả hai vector có norm 1:

\[
\operatorname{cos}(u,v)=u^\top v=\boxed{0{,}8}.
\]

\[
\|u-v\|_2^2=2-2(0{,}8)=\boxed{0{,}4}.
\]

**Bài 4.** Với mỗi anchor ở view A có 1 positive là view B cùng clip và \(B-1=3\) negatives là view B của các clip khác. False negatives xuất hiện nếu clip khác trong batch thực ra cũng liên quan theo mục tiêu retrieval, chẳng hạn cùng event class hoặc cùng speaker.

**Bài 5.**

\[
\mathcal L=\max(0,0{,}3-0{,}8+0{,}2)=\boxed{0}.
\]

Nếu \(d(a,n)=0{,}4\):

\[
\mathcal L=\max(0,0{,}3-0{,}4+0{,}2)
=\boxed{0{,}1}.
\]

**Bài 6.**

Với query thứ nhất:

\[
\operatorname{Recall@10}=3/5=\boxed{0{,}6}.
\]

Với query thứ hai:

\[
\operatorname{Recall@10}=8/10=\boxed{0{,}8}.
\]

**Bài 7.** Crop từ cùng recording có nền, micro, tiếng vọng và nội dung lân cận gần như giống nhau. Nếu train và test chia sẻ recording, model có thể nhận diện source/recording thay vì học đặc trưng tổng quát. Nên group split theo recording/source ID hoặc semantic unit tương ứng với mục tiêu triển khai.

**Bài 8.**

- Chuẩn hóa waveform/sample rate; dùng log-mel CNN hoặc pretrained audio encoder; pooling và L2 normalization.
- Huấn luyện bằng InfoNCE với two-view augmentation hoặc supervised contrastive/triplet nếu có labels.
- Encode gallery offline; dùng FAISS exact search làm baseline rồi benchmark HNSW/IVF/PQ.
- Đánh giá Recall@K, mAP, nDCG và chia query/gallery không leakage.
- Đo latency, throughput, memory, index size, update time và encode cost.
- So ANN results với exact top-k trên cùng query để đo ANN recall; nếu exact retrieval cũng kém thì cần cải thiện embedding/relevance labels.

## 16. Checklist trước khi triển khai audio similarity retrieval

### Dữ liệu và tín hiệu

- [ ] Đã định nghĩa “tương tự” theo tác vụ cụ thể.
- [ ] Sample rate, channel policy, duration và crop policy được cố định.
- [ ] Resampling thực sự biến đổi tín hiệu, không chỉ metadata.
- [ ] Có kiểm tra clip rỗng, im lặng, clipping và duplicate.
- [ ] Split theo recording/speaker/track/session phù hợp mục tiêu.

### Embedding và huấn luyện

- [ ] Encoder, tầng lấy feature và pooling được ghi rõ.
- [ ] Padding/mask không làm nhiễm embedding.
- [ ] Positive/negative pairs phản ánh relevance thật.
- [ ] Đã kiểm tra false negatives và hard-negative labels.
- [ ] Augmentation giữ lại đặc trưng cần truy hồi.
- [ ] Loss, temperature, embedding dimension và normalization được version hóa.

### Retrieval và đánh giá

- [ ] Query/gallery và relevance labels được định nghĩa rõ.
- [ ] Có baseline exact search.
- [ ] Recall@K, mAP/nDCG hoặc verification metrics phù hợp được báo cáo.
- [ ] ANN recall được đo so với exact neighbors.
- [ ] Có phân tích theo nguồn, độ dài, nhiễu và nhóm âm thanh.
- [ ] Đã nghe/kiểm tra các false positives và false negatives tiêu biểu.

### Vận hành

- [ ] Model/preprocessing/index versions tương thích.
- [ ] Có mapping vector index về audio metadata.
- [ ] Đã đo latency, throughput, memory và index size.
- [ ] Có cơ chế cập nhật/rebuild index khi model thay đổi.
- [ ] Ngưỡng score được chọn trên validation, không dựa vào test.

**Ghi nhớ:** Audio embedding là biểu diễn được học để bảo toàn loại tương đồng mà ứng dụng cần. Pipeline bắt đầu từ waveform và preprocessing nhất quán, đi qua encoder và pooling, rồi chuẩn hóa vector để so sánh. Contrastive learning cần positive/negative pairs đúng nghĩa; hard negatives và augmentation chỉ hữu ích khi không làm sai relevance. Retrieval cần được đánh giá bằng query/gallery protocol không leakage, metric xếp hạng phù hợp và phép so sánh ANN với exact search. Một hệ thống tốt phải cân bằng chất lượng tìm kiếm với latency, bộ nhớ, chi phí cập nhật và khả năng truy vết dữ liệu.
