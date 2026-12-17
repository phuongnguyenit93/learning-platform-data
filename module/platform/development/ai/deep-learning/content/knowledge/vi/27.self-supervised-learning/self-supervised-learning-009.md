# Masked autoencoding cho ảnh và masked prediction cho chuỗi

Học tự giám sát (self-supervised learning) tạo tín hiệu huấn luyện từ chính dữ liệu chưa gán nhãn. Một cách phổ biến là **che một phần đầu vào rồi yêu cầu mô hình dự đoán lại phần bị che**. Mô hình phải khai thác ngữ cảnh còn lại để suy ra nội dung bị ẩn, từ đó học biểu diễn hữu ích trước khi fine-tune cho tác vụ cụ thể.

Hai hướng tiêu biểu:

- **Masked Autoencoding (MAE) cho ảnh:** chia ảnh thành các patch, che một tỷ lệ patch, mã hóa các patch còn nhìn thấy và dùng decoder tái tạo nội dung patch bị che.
- **Masked prediction cho chuỗi:** che một số thời điểm, đoạn thời gian, feature hoặc patch thời gian rồi dự đoán giá trị/biểu diễn bị ẩn dựa trên ngữ cảnh còn lại.

Cùng dùng ý tưởng mask, nhưng cấu trúc dữ liệu khác nhau. Ảnh có quan hệ không gian hai chiều; chuỗi có thứ tự thời gian, xu hướng, mùa vụ và có thể có ràng buộc nhân quả. Vì vậy, cách tạo mask, cách mã hóa vị trí, mục tiêu dự đoán và cách tránh rò rỉ thông tin phải được thiết kế theo modality.

Bài thuộc chương **Học tự giám sát** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích masked prediction như một pretext task không cần nhãn thủ công.
- Mô tả pipeline MAE cho ảnh từ patch embedding đến reconstruction.
- Giải thích vì sao MAE thường mã hóa các patch nhìn thấy trước, rồi mới đưa mask tokens vào decoder.
- Phân biệt pixel reconstruction với dự đoán visual tokens hoặc latent targets.
- Thiết kế mask cho chuỗi theo điểm, đoạn liên tục, feature và patch thời gian.
- Chọn bidirectional hoặc causal context theo mục tiêu pretraining và deployment.
- Viết masked loss chỉ tính trên vị trí bị che.
- Đánh giá representation bằng linear probe, fine-tuning và downstream tasks.
- Phát hiện data leakage, shortcut learning và mismatch giữa pretraining với tác vụ triển khai.

## 1. Masked prediction trong học tự giám sát

Giả sử dữ liệu đầu vào là x. Tạo một mask M để chia dữ liệu thành phần quan sát được và phần bị che:

$$
x_{\mathrm{visible}}=(1-M)\odot x,
\qquad
x_{\mathrm{masked}}=M\odot x.
$$

M có giá trị 1 ở vị trí bị che và 0 ở vị trí được giữ lại. Mô hình nhận phần visible cùng thông tin vị trí, rồi dự đoán target tại các vị trí masked.

Mục tiêu tổng quát:

$$
\mathcal{L}_{\mathrm{masked}}=
\frac{
\sum_i M_i\,\ell(\hat{y}_i,y_i)
}{
\sum_i M_i+\epsilon
}.
$$

Chỉ các vị trí bị che đóng góp vào loss. Nếu tính loss trên cả visible và masked positions, mô hình có thể giảm loss bằng cách sao chép những vị trí đã thấy mà không học cách suy luận phần bị ẩn.

### 1.1. Vì sao che dữ liệu tạo được tín hiệu học?

Trong supervised learning, nhãn y được cung cấp từ bên ngoài. Trong masked prediction, target là một phần của dữ liệu gốc đã có sẵn trước khi tạo mask. Mô hình học dự đoán phần bị ẩn dựa trên ngữ cảnh:

$$
\hat{x}_{M}=g_\theta(x_{\bar{M}},M),
$$

trong đó \(\bar{M}\) là tập vị trí không bị che.

Nhiệm vụ này khuyến khích encoder học cấu trúc và quan hệ trong dữ liệu. Tuy nhiên, mô hình chỉ học điều mà pretext task yêu cầu. Nếu che quá dễ, mô hình có thể nội suy cục bộ; nếu che quá khó, tín hiệu huấn luyện có thể trở nên nhiễu hoặc bất khả thi.

### 1.2. Masking không phải dropout

Dropout thường đặt một số activation về 0 trong quá trình huấn luyện để regularize mạng. Masked prediction tạo một nhiệm vụ dự đoán target đã bị ẩn: mô hình không được cung cấp một phần input và phải khôi phục hoặc dự đoán phần đó.

Hai kỹ thuật có thể cùng xuất hiện nhưng có vai trò khác nhau:

- Dropout regularize activation hoặc kết nối.
- Masked prediction tạo mục tiêu tự giám sát từ dữ liệu.

### 1.3. Các lựa chọn target

Mô hình có thể dự đoán:

- Giá trị pixel hoặc patch pixels.
- Feature phổ/âm học.
- Token rời rạc được tạo bởi tokenizer.
- Latent representation từ một teacher model.
- Giá trị liên tục hoặc vector feature của chuỗi.

Target quyết định thông tin mô hình được khuyến khích học. Pixel reconstruction giữ chi tiết đầu vào; token/latent prediction có thể nhấn mạnh cấu trúc đã được mã hóa bởi tokenizer hoặc teacher.

## 2. Masked Autoencoding cho ảnh

### 2.1. Chia ảnh thành patch

Cho ảnh:

$$
x\in\mathbb{R}^{H\times W\times C}.
$$

Chọn patch size P, giả sử H và W chia hết cho P. Số patch:

$$
N=\frac{H}{P}\cdot\frac{W}{P}.
$$

Mỗi patch có kích thước \(P\times P\times C\), sau flatten thành vector:

$$
x_p\in\mathbb{R}^{P^2C}.
$$

Mỗi patch được chiếu tuyến tính thành token embedding:

$$
e_p=x_pW_E+b_E.
$$

Thêm positional embedding để encoder biết patch đến từ vị trí nào trong lưới ảnh.

~~~text
Ảnh đầu vào
    |
    v
Chia thành patch
    |
    v
Patch embeddings + positional embeddings
    |
    v
Chọn visible patches và masked patches
    |
    v
Encoder chỉ xử lý visible patches
    |
    v
Thêm mask tokens ở decoder
    |
    v
Decoder dự đoán patch targets
    |
    v
Masked reconstruction loss
~~~

### 2.2. Random masking

MAE thường tạo một hoán vị ngẫu nhiên các patch trong mỗi ảnh, giữ lại một phần và che phần còn lại. Tỷ lệ mask:

$$
r_{\mathrm{mask}}=
\frac{N_{\mathrm{masked}}}{N}.
$$

Tỷ lệ mask cao làm nhiệm vụ khó hơn và giảm số token encoder cần xử lý. Trong MAE gốc, tỷ lệ khoảng 75% thường được dùng cho ảnh tự nhiên, nhưng đây không phải quy tắc cho mọi dataset, kích thước patch hoặc kiến trúc.

Random patch masking phân tán các vùng bị che trên ảnh. Các vùng visible còn lại cung cấp ngữ cảnh toàn cục để dự đoán nội dung bị ẩn.

### 2.3. Encoder chỉ xử lý visible patches

Đây là điểm thiết kế quan trọng của MAE. Thay vì thay patch bị che bằng một mask token rồi vẫn chạy encoder trên toàn bộ N token, MAE loại các masked patches khỏi encoder sequence.

Nếu chỉ giữ tỷ lệ \(1-r_{\mathrm{mask}}\), số token encoder giảm còn:

$$
N_{\mathrm{visible}}=(1-r_{\mathrm{mask}})N.
$$

Self-attention có chi phí bậc hai theo số token ở phần attention, nên giảm sequence length có thể tiết kiệm đáng kể compute và memory.

### 2.4. Decoder và mask tokens

Encoder tạo latent representations cho visible patches. Decoder cần dự đoán toàn bộ lưới patch, nên:

1. Chiếu encoder outputs về decoder dimension.
2. Đưa mask token vào các vị trí bị che.
3. Khôi phục thứ tự patch ban đầu bằng inverse permutation.
4. Thêm positional embeddings cho toàn bộ vị trí.
5. Dùng decoder dự đoán target cho từng patch.

Mask token là vector học được dùng làm placeholder cho vị trí không có encoder output. Decoder nhận cả visible representations và mask tokens, nhờ vậy có thể tái tạo lưới ảnh đầy đủ.

### 2.5. Reconstruction target và loss

Một thiết kế phổ biến dự đoán pixel values của từng patch. Với target patch \(x_p\) và dự đoán \(\hat{x}_p\):

$$
\mathcal{L}_{\mathrm{MAE}}=
\frac{1}{|\mathcal{M}|}
\sum_{p\in\mathcal{M}}
\frac{1}{P^2C}
\|\hat{x}_p-x_p\|_2^2,
$$

trong đó \(\mathcal{M}\) là tập patch bị che.

Một số implementation chuẩn hóa pixel target trong từng patch trước khi tính loss. Việc này làm thay đổi trọng số tương đối giữa các patch và cần được ghi rõ trong cấu hình.

Chỉ tính loss trên masked patches giúp encoder học dự đoán vùng chưa quan sát. Nếu tính cả visible patches, mục tiêu có thể bị chi phối bởi việc tái tạo phần đã nhìn thấy.

### 2.6. Vì sao decoder thường nhẹ hơn encoder?

Encoder cần học representation tổng quát và xử lý visible tokens. Decoder chủ yếu phục vụ pretext reconstruction và có thể bị bỏ sau pretraining.

Dùng decoder nhẹ giúp:

- Giảm chi phí huấn luyện.
- Tập trung năng lực biểu diễn vào encoder.
- Dễ chuyển encoder sang classification, detection hoặc segmentation.

Khi fine-tune downstream, thường chỉ giữ encoder và thêm prediction head phù hợp.

## 3. Các biến thể masked image modeling

MAE là một nhánh trong họ masked image modeling (MIM). Các phương pháp khác nhau ở target và cách tạo tín hiệu học.

### 3.1. Pixel reconstruction

Mô hình dự đoán pixel values của vùng bị che. Cách này giữ target trực tiếp từ ảnh gốc, không cần tokenizer bên ngoài.

Hạn chế là pixel loss có thể tập trung vào màu sắc, texture hoặc chi tiết tần số cao; các chi tiết đó chưa chắc là semantic features hữu ích cho downstream task.

### 3.2. Discrete visual tokens

Một số phương pháp mã hóa patch thành token rời rạc bằng visual tokenizer, sau đó dự đoán token bị che. BEiT là ví dụ dùng visual tokens làm target.

Mục tiêu:

$$
\mathcal{L}_{\mathrm{token}}=
-\sum_{p\in\mathcal{M}}
\log p_\theta(q_p\mid x_{\mathrm{visible}}),
$$

trong đó \(q_p\) là token target của patch p.

Ưu điểm là target có thể nhấn mạnh cấu trúc thị giác ở cấp cao hơn pixel. Hạn chế là chất lượng phụ thuộc tokenizer và cách tạo target.

### 3.3. Teacher/latent targets

Một hướng khác dự đoán biểu diễn từ teacher hoặc target encoder. Mô hình học khớp latent features tại vùng bị che thay vì tái tạo pixel trực tiếp.

Target latent có thể bỏ qua một số chi tiết pixel không quan trọng và nhấn mạnh semantic structure. Tuy nhiên, teacher có thể mang thiên lệch hoặc giới hạn của dữ liệu pretraining.

### 3.4. Chọn target theo downstream task

| Mục tiêu pretraining | Target | Điểm mạnh | Hạn chế cần xét |
|---|---|---|---|
| MAE pixel | Pixel/patch values | Đơn giản, target trực tiếp | Có thể ưu tiên chi tiết low-level |
| Discrete MIM | Visual token | Học cấu trúc qua tokenizer | Phụ thuộc tokenizer |
| Latent prediction | Teacher/target features | Có thể nhấn mạnh semantic features | Phụ thuộc teacher và target space |

Không nên kết luận target latent luôn tốt hơn pixel target. Cần so sánh downstream performance, dữ liệu, compute và độ ổn định.

## 4. Masked prediction cho chuỗi

### 4.1. Biểu diễn chuỗi đầu vào

Với chuỗi đa biến:

$$
X\in\mathbb{R}^{T\times F},
$$

trong đó T là số thời điểm và F là số feature/channel. Mỗi hàng có thể là một timestamp; mỗi cột là một biến như nhiệt độ, lưu lượng hoặc sensor reading.

Mô hình có thể token hóa theo:

- **Point tokens:** mỗi timestamp là một token chứa F features.
- **Feature tokens:** mỗi feature/channel được biểu diễn riêng.
- **Temporal patches:** nhóm một đoạn liên tiếp gồm P thời điểm thành một token.
- **Spatio-temporal tokens:** kết hợp thời gian với sensor/node/location.

Lựa chọn tokenization ảnh hưởng khả năng mô hình hóa phụ thuộc theo thời gian và giữa các biến.

### 4.2. Mask theo điểm

Che ngẫu nhiên một số phần tử \(x_{t,f}\). Mô hình dự đoán giá trị bị che từ các thời điểm và feature còn lại.

Ưu điểm:

- Đơn giản.
- Có thể tạo nhiều vị trí target.
- Hữu ích khi dữ liệu thiếu rải rác.

Hạn chế:

- Nếu chỉ che ít điểm, nhiệm vụ có thể quá dễ do các điểm lân cận tương quan mạnh.
- Không mô phỏng tốt khoảng trống dài liên tục.
- Mô hình có thể học nội suy cục bộ thay vì cấu trúc dài hạn.

### 4.3. Mask theo đoạn liên tục

Che một block thời gian:

$$
\mathcal{M}=\{t_0,t_0+1,\ldots,t_0+L-1\}.
$$

Mô hình phải suy ra một đoạn dài từ context trước/sau hoặc từ các biến khác. Đây là pretext task gần với xử lý missing block trong chuỗi thực.

Độ dài block cần đa dạng. Block quá ngắn có thể quá dễ; block quá dài có thể không thể suy luận nếu không có tính chu kỳ hoặc biến liên quan.

### 4.4. Mask theo feature/channel

Che toàn bộ một feature trong một số thời điểm hoặc cả cửa sổ. Mô hình phải khai thác quan hệ giữa các biến.

Ví dụ, khi che lưu lượng của một sensor, mô hình có thể dùng áp suất, trạng thái máy hoặc các sensor lân cận. Đây là cách kiểm tra biểu diễn đa biến, nhưng chỉ hữu ích nếu các feature có quan hệ ổn định và hợp lệ.

### 4.5. Mask theo temporal patches

Chia chuỗi thành các patch độ dài P:

$$
X_j=X_{jP:(j+1)P-1,:}.
$$

Mỗi patch được flatten hoặc chiếu thành token embedding. Mask một số patch rồi dự đoán lại nội dung của chúng.

Patching giảm sequence length, phù hợp Transformer với chuỗi dài. Tuy nhiên, patch quá lớn có thể làm mất chi tiết ngắn hạn; patch quá nhỏ làm tăng số token và chi phí attention.

### 4.6. Positional và temporal encoding

Transformer không tự biết thứ tự thời gian nếu không có positional/temporal information. Có thể dùng:

- Sinusoidal positional embeddings.
- Learned positional embeddings.
- Relative position bias.
- Time-delta encoding cho timestamp không đều.
- Calendar features như giờ, thứ, ngày lễ.
- Time2Vec hoặc các time encodings học được.

Với dữ liệu irregular sampling, khoảng cách thời gian thực giữa hai quan sát quan trọng. Hai token liền nhau trong sequence index có thể cách nhau vài phút hoặc vài ngày.

## 5. Bidirectional context và causal context

Đây là khác biệt quan trọng khi dùng masked prediction cho chuỗi.

### 5.1. Bidirectional masked modeling

Encoder có thể nhìn thấy cả các thời điểm trước và sau vị trí bị che. Điều này hữu ích cho:

- Imputation offline.
- Học biểu diễn tổng quát từ chuỗi đã thu thập.
- Phân loại toàn bộ đoạn chuỗi.
- Phân tích tín hiệu sau khi đã có toàn bộ quan sát.

Ví dụ, dự đoán điểm ở giữa một đoạn có thể dùng cả context trái và phải.

### 5.2. Causal forecasting

Trong forecasting online, tại forecast origin t, mô hình chỉ được dùng dữ liệu đến t để dự báo tương lai:

$$
P(X_{t+1:t+H}\mid X_{1:t}).
$$

Nếu pretraining dùng bidirectional attention trên các cửa sổ có cả dữ liệu sau forecast origin, representation có thể học từ tương lai mà hệ thống triển khai không có. Điều đó tạo mismatch hoặc leakage nếu protocol không tách rõ.

Đối với forecasting, có thể:

- Dùng causal attention mask.
- Tạo masked targets chỉ ở horizon tương lai nhưng input chỉ chứa quá khứ.
- Dùng rolling windows để mô phỏng forecast origin.
- Pretrain bidirectional trên train history, sau đó fine-tune causal, nếu protocol dữ liệu cho phép và không để lộ test future.

Không phải mọi bidirectional pretraining đều sai; vấn đề là thông tin nào được phép có trong mỗi split và thời điểm dự báo.

### 5.3. Phân biệt masked imputation với forecasting

Masked imputation dự đoán giá trị đã bị che bên trong một cửa sổ, có thể dùng context hai phía. Forecasting dự đoán giá trị tương lai chưa quan sát và thường chỉ dùng context quá khứ.

Hai bài toán có thể dùng cùng kiến trúc nhưng khác attention mask, vị trí target và giao thức đánh giá.

## 6. Loss cho masked prediction trên chuỗi

### 6.1. MSE và MAE

Với target liên tục:

$$
\mathcal{L}_{\mathrm{MSE}}=
\frac{\sum_{t,f}M_{t,f}
(\hat{x}_{t,f}-x_{t,f})^2}
{\sum_{t,f}M_{t,f}+\epsilon}.
$$

$$
\mathcal{L}_{\mathrm{MAE}}=
\frac{\sum_{t,f}M_{t,f}
|\hat{x}_{t,f}-x_{t,f}|}
{\sum_{t,f}M_{t,f}+\epsilon}.
$$

MSE phạt mạnh sai số lớn; MAE bền hơn với outlier. Huber loss là lựa chọn trung gian.

### 6.2. Chuẩn hóa target

Nếu các feature có đơn vị khác nhau, loss tổng có thể bị feature có scale lớn chi phối. Có thể chuẩn hóa theo feature bằng statistics train:

$$
z_{t,f}=\frac{x_{t,f}-\mu_f}{\sigma_f+\epsilon}.
$$

Sau khi dự đoán, inverse transform nếu cần đánh giá trên đơn vị gốc. Không fit normalization bằng toàn bộ test hoặc target horizon.

### 6.3. Weighted masked loss

Một số feature hoặc thời điểm có mức quan trọng khác nhau. Có thể dùng trọng số:

$$
\mathcal{L}=
\frac{\sum_{t,f}M_{t,f}w_{t,f}
\ell(\hat{x}_{t,f},x_{t,f})}
{\sum_{t,f}M_{t,f}w_{t,f}+\epsilon}.
$$

Trọng số phải được định nghĩa trước và chỉ dựa trên thông tin hợp lệ. Không đặt trọng số cao cho vùng test khó sau khi đã xem kết quả nếu mục tiêu là benchmark khách quan.

### 6.4. Missing values có sẵn trong dữ liệu

Cần phân biệt:

- **Artificial mask:** vị trí vốn quan sát được nhưng bị che để tạo pretext target.
- **Natural missing:** vị trí thiếu từ nguồn dữ liệu.

Loss reconstruction chỉ tính ở artificial mask nơi có ground truth. Natural missing không có target để so sánh, nên không được tính vào reconstruction loss như thể có giá trị thật.

Có thể tạo input mask riêng và target mask riêng. Điều này giúp mô hình phân biệt dữ liệu bị che có ground truth với dữ liệu vốn không quan sát được.

## 7. Masking strategy và độ khó của pretext task

### 7.1. Mask ratio

Mask ratio thấp:

- Có nhiều context visible.
- Dự đoán dễ hơn.
- Có thể học nội suy cục bộ hoặc sao chép lân cận.

Mask ratio cao:

- Nhiệm vụ khó hơn.
- Buộc mô hình khai thác ngữ cảnh rộng.
- Có thể làm target không thể suy luận nếu che mất thông tin quan trọng.

Không có một mask ratio tối ưu cho mọi modality. Cần tune trên validation/pretraining protocol và đánh giá downstream.

### 7.2. Random masking

Che vị trí ngẫu nhiên độc lập. Dễ triển khai và tạo nhiều tổ hợp mask. Tuy nhiên, với chuỗi có autocorrelation cao, điểm bị che thường có thể được nội suy từ hai điểm sát bên.

### 7.3. Block masking

Che đoạn liên tục hoặc vùng patch liền kề. Hữu ích khi muốn học ngữ cảnh dài hạn hoặc mô phỏng gap thực tế. Cần chọn block length theo sampling frequency và dynamics.

### 7.4. Structured masking

Che theo cấu trúc:

- Một channel hoặc nhóm sensor.
- Một khoảng giờ/ngày.
- Một vùng không gian trong ảnh.
- Một dải tần trong spectrogram.
- Một nhóm patch liên tiếp.

Structured masking kiểm tra khả năng suy luận quan hệ giữa các phần của dữ liệu, nhưng phải phản ánh tình huống có thể gặp trong ứng dụng.

### 7.5. Multi-scale masking

Kết hợp mask ngắn và dài để mô hình học cả chi tiết cục bộ lẫn phụ thuộc xa. Với chuỗi, có thể dùng block lengths khác nhau; với ảnh, có thể kết hợp patch-level và region-level masking.

### 7.6. Mask phải được lấy mẫu độc lập với target label

Trong pretraining không nhãn, mask thường được lấy mẫu từ quy tắc dữ liệu. Nếu cách mask phụ thuộc nhãn downstream, mô hình có thể vô tình học tín hiệu nhãn qua pattern mask. Khi đánh giá supervised downstream, cần bảo đảm mask generation không sử dụng label test.

## 8. So sánh masked autoencoding cho ảnh và masked prediction cho chuỗi

| Tiêu chí | Ảnh MAE | Chuỗi masked prediction |
|---|---|---|
| Đơn vị token | Patch không gian | Timestamp, feature hoặc temporal patch |
| Cấu trúc | Hai chiều không gian | Có thứ tự thời gian, có thể đa biến |
| Mask phổ biến | Random patch masking | Point, block, channel, temporal patch |
| Positional information | 2D positional embedding | Temporal/relative/time-delta encoding |
| Target | Pixel patch, visual token hoặc latent | Giá trị, feature, token hoặc latent |
| Context | Visible patches ở nhiều vị trí ảnh | Trước/sau hoặc chỉ quá khứ tùy mục tiêu |
| Rủi ro riêng | Học low-level pixel details | Future leakage, seasonality shortcut, nonstationarity |
| Downstream | Classification, detection, segmentation | Forecasting, classification, imputation, anomaly detection |

Điểm chung là học biểu diễn bằng cách dự đoán phần bị ẩn. Điểm khác là quy tắc hợp lệ về ngữ cảnh: ảnh thường có thể dùng thông tin ở mọi hướng không gian; chuỗi forecasting phải tôn trọng thời điểm dự báo.

## 9. Đánh giá mô hình masked pretraining

Không nên chỉ báo masked reconstruction loss rồi kết luận representation tốt. Loss thấp chứng minh mô hình làm tốt pretext task theo target đã chọn; nó chưa chứng minh khả năng chuyển giao.

### 9.1. Pretext metrics

Với ảnh pixel target:

- Masked-patch MSE/MAE.
- PSNR/SSIM hoặc perceptual metrics phù hợp.
- Qualitative reconstruction.

Với chuỗi:

- Masked MAE/RMSE.
- Error theo gap length.
- Error theo feature/channel.
- Error theo mùa vụ, regime và thời gian.

Chỉ tính metric ở vị trí masked có ground truth.

### 9.2. Linear probing

Đóng băng encoder sau pretraining, lấy embedding và huấn luyện linear classifier/regressor trên một lượng nhãn cố định.

Linear probe đo lượng thông tin downstream có thể khai thác bằng một head tuyến tính đơn giản. Cần giữ cùng latent representation pooling, split, nhãn và tuning budget khi so sánh phương pháp.

### 9.3. Fine-tuning

Fine-tune toàn bộ encoder trên downstream task. Báo:

- Hiệu năng cuối.
- Số nhãn sử dụng.
- Số epoch và compute.
- Learning rate và schedule.
- Mức độ cải thiện so với training from scratch.

Fine-tuning có thể che sự khác biệt giữa representation ban đầu nếu downstream labels đủ lớn; nên báo cả linear probe và fine-tuning.

### 9.4. Downstream task cho ảnh

- Classification: accuracy, macro-F1, top-k accuracy.
- Detection: mAP.
- Segmentation: mIoU, Dice.
- Retrieval: Recall@k, mAP hoặc nDCG.

Chọn metric theo tác vụ và phân tích theo nhóm dữ liệu.

### 9.5. Downstream task cho chuỗi

- Forecasting: MAE, RMSE, MASE hoặc metric nghiệp vụ.
- Classification: accuracy, macro-F1, AUROC/PR-AUC.
- Imputation: MAE/RMSE trên các vị trí bị che có ground truth.
- Anomaly detection: precision/recall, PR-AUC, false alarm rate và detection delay.

Với forecasting, phải dùng temporal split và đảm bảo input tại forecast origin không chứa future values.

### 9.6. Sample efficiency

Một mục tiêu của self-supervised pretraining là cải thiện hiệu quả sử dụng nhãn. Có thể fine-tune/probe với 1%, 5%, 10%, 25%, 50% và 100% training labels, sau đó vẽ performance theo label budget.

Nếu pretraining có ích, representation thường cho hiệu năng tốt hơn khi nhãn downstream hạn chế. Nhưng lợi ích phụ thuộc domain similarity và pretraining data.

## 10. Thiết kế thí nghiệm có thể tái lập

1. Xác định modality, downstream task và split trước khi pretrain.
2. Chọn patch/tokenization và mask generation.
3. Xác định target: pixel, value, token hay latent.
4. Fit preprocessing chỉ trên train; lưu normalization statistics.
5. Chọn mask ratio, mask shape và block length bằng validation.
6. Huấn luyện encoder-decoder với masked loss.
7. Lưu checkpoint encoder và cấu hình pretraining.
8. Đánh giá pretext loss trên validation/test theo protocol.
9. Đóng băng encoder để chạy linear probe.
10. Fine-tune downstream với label budget cố định.
11. Lặp nhiều seed và báo mean/std hoặc confidence interval.
12. So sánh với training from scratch và baseline phù hợp.
13. Báo parameter count, pretraining compute, memory và inference latency.
14. Kiểm tra lỗi theo mask pattern, độ dài chuỗi, nhóm ảnh và domain.

### 10.1. Baseline cần có

Với ảnh:

- Random initialization + supervised training.
- ImageNet/supervised pretrained encoder nếu phù hợp.
- MAE với nhiều mask ratios.
- Một MIM target khác nếu nghiên cứu target design.

Với chuỗi:

- Training from scratch.
- Masked pretraining với random point mask.
- Block/temporal patch masking.
- Causal objective nếu downstream là forecasting online.
- Baseline imputation/forecasting đơn giản.

Baseline phải có cùng split và dữ liệu hợp lệ. Nếu dùng external pretraining, báo nguồn và khả năng trùng lặp dữ liệu.

## 11. Ví dụ Python: masked patch loss cho ảnh

Đoạn code dưới đây minh họa cách chuyển ảnh thành patch vectors và tính loss chỉ trên patch bị che. Nó không cài đặt toàn bộ Transformer MAE; encoder/decoder cần được định nghĩa riêng.

~~~python
import torch

def patchify(images, patch_size):
    # images: [B, C, H, W]
    batch, channels, height, width = images.shape
    p = patch_size
    if height % p != 0 or width % p != 0:
        raise ValueError("H và W phải chia hết cho patch_size")

    x = images.reshape(
        batch, channels, height // p, p, width // p, p
    )
    x = x.permute(0, 2, 4, 3, 5, 1)
    return x.reshape(batch, -1, p * p * channels)

def masked_patch_mse(pred_patches, target_patches, mask):
    # pred/target: [B, num_patches, patch_dim]
    # mask: [B, num_patches], True nghĩa là patch bị che.
    per_patch = (pred_patches - target_patches).pow(2).mean(dim=-1)
    weights = mask.to(per_patch.dtype)
    return (per_patch * weights).sum() / weights.sum().clamp_min(1.0)
~~~

Ví dụ sử dụng:

~~~python
images = torch.randn(8, 3, 224, 224)
target = patchify(images, patch_size=16)

batch_size, num_patches, patch_dim = target.shape
mask = torch.zeros(batch_size, num_patches, dtype=torch.bool)
num_masked = int(0.75 * num_patches)
random_order = torch.rand(batch_size, num_patches).argsort(dim=1)
masked_indices = random_order[:, :num_masked]
mask.scatter_(1, masked_indices, True)

# Giả định decoder trả prediction cùng shape với target.
prediction = torch.randn_like(target)
loss = masked_patch_mse(prediction, target, mask)
~~~

Mask ví dụ trên chỉ dùng để minh họa shape; trong MAE thực tế nên lấy ngẫu nhiên riêng cho từng ảnh, đồng thời lưu permutation/indices để khôi phục đúng vị trí patch ở decoder.

## 12. Ví dụ Python: masked loss cho chuỗi đa biến

~~~python
import torch

def masked_sequence_mse(pred, target, mask, feature_weights=None):
    # pred/target: [B, T, F]
    # mask: [B, T, F], True tại vị trí target bị che và có ground truth.
    if pred.shape != target.shape or mask.shape != target.shape:
        raise ValueError("pred, target và mask phải cùng shape [B, T, F]")

    weights = mask.to(device=pred.device, dtype=pred.dtype)
    if feature_weights is not None:
        feature_weights = feature_weights.to(
            device=pred.device, dtype=pred.dtype
        )
        weights = weights * feature_weights.view(1, 1, -1)

    squared_error = (pred - target).pow(2)
    return (squared_error * weights).sum() / weights.sum().clamp_min(1.0)

# Ví dụ:
batch, steps, features = 4, 96, 6
target = torch.randn(batch, steps, features)
prediction = torch.randn_like(target)

mask = torch.rand(batch, steps, features) < 0.25
feature_weights = torch.ones(features)

loss = masked_sequence_mse(
    prediction, target, mask, feature_weights
)
~~~

Trong dữ liệu thực, phải kết hợp artificial mask với natural missing mask. Chỉ vị trí vừa được che có ground truth mới được đưa vào loss. Nếu feature có scale khác nhau, chuẩn hóa theo train hoặc dùng trọng số có lý do; không để feature lớn chi phối loss ngoài ý muốn.

## 13. Data leakage và các bẫy thực nghiệm

### 13.1. Leakage theo thời gian

Với chuỗi, nếu chia random windows từ cùng một timeline, cửa sổ train có thể chồng lấn hoặc nằm sau cửa sổ test. Điều này làm validation/test không độc lập theo thời gian.

Nên split theo thời gian hoặc theo entity/session tùy mục tiêu tổng quát hóa. Nếu đánh giá forecasting, dùng rolling-origin hoặc holdout tương lai.

### 13.2. Future context trong pretraining

Bidirectional masked prediction có thể dùng cả hai phía của vị trí mask. Đây là hợp lệ cho imputation offline, nhưng cần cẩn trọng khi downstream là forecasting online.

Nếu pretraining data chứa thời điểm tương lai của test period, mô hình đã tiếp xúc với phân phối/giá trị test. Cần giới hạn pretraining corpus trong phần dữ liệu được phép và nêu rõ transductive setting nếu dùng dữ liệu không nhãn từ test domain.

### 13.3. Normalization leakage

Không fit mean/std, min/max hoặc quantiles trên toàn bộ chuỗi trước khi chia split. Với chuỗi, thống kê từ tương lai có thể tiết lộ thay đổi level hoặc scale.

Fit statistics trên train history rồi transform validation/test. Với online adaptive normalization, mô phỏng đúng cập nhật chỉ từ dữ liệu đã quan sát.

### 13.4. Mask shortcut

Nếu mask luôn xuất hiện ở cùng vị trí hoặc cùng pattern, mô hình có thể học quy luật mask thay vì cấu trúc dữ liệu. Randomize vị trí, đa dạng mask pattern và đánh giá trên pattern chưa thấy.

### 13.5. Pretext loss thấp không bảo đảm transfer tốt

Mô hình có thể tái tạo pixel/giá trị cục bộ rất tốt nhưng không học semantic features cần cho downstream task. Cần kiểm tra linear probe, fine-tuning và robustness.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Tính loss trên cả visible và masked positions | Mô hình có thể ưu tiên sao chép phần đã thấy | Chỉ tính loss trên target bị che |
| Dùng mask ratio quá thấp | Pretext task quá dễ, học nội suy cục bộ | Thử nhiều mask ratios và block sizes |
| Mask ratio quá cao không kiểm tra | Target có thể không suy luận được | Chọn theo validation và modality |
| Dùng pixel loss rồi kết luận semantic representation tốt | Reconstruction không đo trực tiếp task utility | Chạy linear probe/fine-tuning |
| Cho encoder ảnh xử lý mask tokens dù mục tiêu là MAE hiệu quả | Tăng sequence length và compute không cần thiết | Encode visible patches, thêm mask tokens ở decoder |
| Không khôi phục đúng patch order | Target và prediction lệch vị trí | Lưu permutation và inverse permutation |
| Mask chuỗi từng điểm duy nhất | Không mô phỏng gap dài | Thử block/channel/patch masking |
| Dùng bidirectional context cho forecasting online mà không kiểm soát | Future leakage hoặc train-deploy mismatch | Dùng causal protocol và temporal split |
| Coi natural missing là target có ground truth | Loss tính trên giá trị không tồn tại | Tách input mask và target mask |
| Chuẩn hóa bằng toàn bộ train+test | Leakage | Fit normalization trên train |
| Chỉ báo masked loss | Không biết representation chuyển giao ra sao | Linear probe, fine-tune và downstream metrics |
| So sánh model với compute budget khác nhau | Kết luận không công bằng | Báo compute, parameter count và tuning budget |

## 15. Quy trình chọn masked pretraining

1. **Xác định downstream task:** image classification/detection hay forecasting/imputation/sequence classification?
2. **Chọn đơn vị token:** image patch, time step, feature channel hay temporal patch.
3. **Chọn target:** pixel, visual token, latent target hoặc giá trị/feature chuỗi.
4. **Thiết kế mask:** random, block, structured hoặc multi-scale.
5. **Xác định context hợp lệ:** bidirectional cho tác vụ offline; causal khi cần dự báo online.
6. **Chọn architecture:** ViT/MAE encoder-decoder hoặc Transformer/temporal encoder-decoder.
7. **Chọn objective:** masked MSE/MAE, token cross-entropy hoặc latent prediction loss.
8. **Kiểm soát dữ liệu:** split, normalization, natural missingness và thời điểm thông tin khả dụng.
9. **Pretrain và lưu encoder:** ghi mask ratio, patch size, target, optimizer, compute và seed.
10. **Đánh giá pretext task:** reconstruction trên masked positions có ground truth.
11. **Đánh giá transfer:** linear probe, fine-tune và sample efficiency.
12. **Phân tích lỗi:** mask pattern, domain, độ dài, feature/channel và nhóm dữ liệu.

## 16. Bài tập tự kiểm tra

1. Masked prediction tạo tín hiệu tự giám sát từ dữ liệu như thế nào?
2. Vì sao MAE chia ảnh thành patch thay vì che từng pixel độc lập?
3. Tại sao MAE encoder thường chỉ xử lý visible patches?
4. Mask token được sử dụng ở giai đoạn nào trong kiến trúc MAE điển hình?
5. Nếu ảnh 224×224 được chia patch 16×16, có bao nhiêu patch?
6. Với 196 patches và mask ratio 75%, còn bao nhiêu visible patches?
7. Pixel reconstruction và discrete visual-token prediction khác nhau ở target nào?
8. Nêu ba kiểu mask phù hợp cho chuỗi thời gian và tình huống mỗi kiểu mô phỏng.
9. Phân biệt masked imputation bidirectional với causal forecasting.
10. Vì sao không được tính masked loss trên natural missing positions?
11. Nếu chuỗi có sáu feature với đơn vị khác nhau, cần làm gì trước khi cộng loss?
12. Một mô hình có masked reconstruction loss thấp nhưng linear probe kém. Có thể kết luận gì?
13. Vì sao cần báo sample efficiency khi đánh giá self-supervised pretraining?
14. Thiết kế thí nghiệm so sánh random point masking và block masking cho chuỗi cảm biến.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Chọn một phần dữ liệu làm target, che nó khỏi input rồi dùng phần còn lại dự đoán target đã biết từ dữ liệu gốc.
2. Patch giữ cấu trúc không gian cục bộ và giảm số token so với pixel-level tokens.
3. Giảm sequence length, compute và memory; encoder tập trung học representation từ nội dung quan sát được.
4. Decoder nhận mask tokens tại các vị trí bị che để dự đoán toàn bộ patch grid.
5. \(224/16=14\) patch mỗi chiều; tổng \(14\times14=196\).
6. Visible fraction 25%, nên \(196\times0.25=49\) visible patches.
7. Pixel target là giá trị ảnh; discrete token target là mã rời rạc từ visual tokenizer.
8. Point mask mô phỏng thiếu rải rác; block mask mô phỏng mất tín hiệu liên tục; channel mask mô phỏng hỏng một sensor/feature.
9. Bidirectional imputation có thể dùng context trước và sau gap; causal forecasting chỉ dùng quá khứ tại forecast origin để dự đoán tương lai.
10. Natural missing không có ground truth quan sát được để tính lỗi; chỉ artificial masks trên vị trí gốc có dữ liệu mới được dùng làm target.
11. Chuẩn hóa feature bằng statistics train hoặc cân nhắc loss weights để feature scale lớn không chi phối.
12. Mô hình học tốt pretext reconstruction nhưng chưa tạo embedding tuyến tính hữu ích cho nhãn; cần thử fine-tuning, target/mask khác hoặc kiểm tra domain alignment.
13. Nó cho biết pretraining có giảm nhu cầu nhãn và cải thiện hiệu quả học downstream hay không.
14. Dùng cùng split theo thời gian, model, optimizer và budget; tạo point masks và contiguous blocks với nhiều độ dài; đánh giá masked MAE/RMSE theo gap length và downstream forecasting/imputation, lặp nhiều seed.

</details>

**Ghi nhớ:** Masked autoencoding cho ảnh che patch không gian, mã hóa phần visible rồi tái tạo patch bị che; masked prediction cho chuỗi che thời điểm, đoạn hoặc feature và dự đoán từ ngữ cảnh hợp lệ. Loss phải tập trung vào target bị che có ground truth. Với chuỗi, cần phân biệt bidirectional imputation và causal forecasting, chia dữ liệu theo thời gian và tránh mọi dạng future leakage. Giá trị của representation cuối cùng phải được xác nhận bằng downstream tasks, không chỉ bằng masked reconstruction loss.
