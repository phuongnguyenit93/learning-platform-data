# Lựa chọn normalization theo loại dữ liệu và kích thước batch

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **normalization bên trong mạng nơ-ron** khác với chuẩn hóa đặc trưng đầu vào và các biện pháp điều chuẩn (*regularization*) như weight decay, dropout.
2. Xác định trục tính thống kê của **Batch Normalization (BN), Layer Normalization (LN), Group Normalization (GN), Instance Normalization (IN)** và **Root Mean Square Normalization (RMSNorm)** trên các tensor thường gặp.
3. Chọn và biện luận phương án normalization theo **kiểu dữ liệu, shape, micro-batch trên mỗi thiết bị, mức phụ thuộc giữa mẫu và hành vi suy luận**.
4. Phân tích ảnh hưởng của **batch nhỏ, gradient accumulation, train/eval, chạy nhiều GPU, padding và dữ liệu có thứ tự thời gian**.
5. Triển khai các phương án bằng PyTorch, phát hiện lỗi sai chiều, thống kê sai, sử dụng thông tin tương lai và so sánh thực nghiệm không công bằng.
6. Lập một thí nghiệm có đối chứng và báo cáo loss, metric, gradient, thời gian, bộ nhớ cùng độ biến động qua nhiều seed.

Đây là bài thuộc chương **Chuẩn hóa và điều chuẩn** trong module **AI_DEEP_LEARNING**. Module tập trung vào việc **thiết kế, huấn luyện và đánh giá mạng nơ-ron** cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Chọn normalization đúng là một quyết định thiết kế quan trọng vì nó thay đổi phép tính trong mô hình, tương tác với optimizer và có thể quyết định mô hình chạy ổn định hay thất bại ở batch nhỏ.

> **Phạm vi:** Các hướng chọn bên dưới là *điểm khởi đầu để thử nghiệm*, không phải định luật "CNN luôn dùng BN" hoặc "Transformer luôn dùng LN". Một lựa chọn chỉ được xem là phù hợp sau khi kiểm tra shape, mục tiêu học, dữ liệu, điều kiện suy luận và kết quả thực tế.

## 1. Ba khái niệm dễ bị nhầm: chuẩn hóa dữ liệu, normalization và regularization

### 1.1. Chuẩn hóa dữ liệu đầu vào

Trước khi huấn luyện, ta có thể đưa các đặc trưng về thang đo phù hợp:

\[
x_j^{\text{scaled}}=\frac{x_j-\mu_j^{\text{train}}}
{\sqrt{(\sigma_j^{\text{train}})^2+\varepsilon}}.
\]

Các thống kê \(\mu_j^{\text{train}},\sigma_j^{\text{train}}\) phải được tính **chỉ từ dữ liệu train** rồi áp dụng nhất quán cho validation, test và sản xuất. Nếu lấy mean/variance từ dữ liệu validation/test, ta có nguy cơ rò rỉ thông tin từ tập đánh giá vào quá trình xây mô hình.

Ví dụ, ta có thể chuẩn hóa các đặc trưng MFCC của âm thanh, đầu vào bảng số liệu hoặc giá trị pixel ảnh. Phép chuẩn hóa này là bước **tiền xử lý**, không nhất thiết có tham số học bởi gradient.

### 1.2. Normalization bên trong mạng

Với một nhóm \(S\) gồm \(m\) giá trị activation, một dạng chuẩn hóa phổ biến là:

\[
\mu_S=\frac1m\sum_{i\in S}x_i,\qquad
\sigma_S^2=\frac1m\sum_{i\in S}(x_i-\mu_S)^2,
\]

\[
\boxed{y_i=\gamma_i\frac{x_i-\mu_S}{\sqrt{\sigma_S^2+\varepsilon}}+\beta_i.}
\]

Ở đây:

- **\(S\)** là nhóm phần tử được dùng để tính thống kê. Chọn \(S\) khác nhau chính là khác biệt cốt lõi giữa BN, LN, GN và IN.
- **\(\varepsilon>0\)** giúp tránh chia cho 0 khi variance rất nhỏ.
- **\(\gamma,\beta\)** là hệ số scale/shift có thể học được ở những cấu hình bật affine; không phải mọi chuẩn hóa đều có cả hai.
- Phép normalization xảy ra **trên activation trung gian** và thường thuộc đồ thị tính toán của mạng.

Normalization có thể ảnh hưởng điều kiện tối ưu và gradient. Nhưng nó **không bảo đảm** luôn làm loss nhỏ hơn hoặc mô hình tổng quát hóa tốt hơn.

### 1.3. Regularization là câu chuyện khác

Các kỹ thuật regularization nhằm kiểm soát quá khớp hoặc độ phức tạp, ví dụ **weight decay, dropout, data augmentation và early stopping**. Một số normalization có hiệu ứng nhiễu do thống kê batch khi train, đôi khi mang tác dụng điều chuẩn *gián tiếp*, nhưng **normalization không đồng nghĩa regularization**.

| Kỹ thuật | Câu hỏi chính | Ví dụ |
|---|---|---|
| Tiền xử lý/standardization | Đầu vào có được đưa về thang đo phù hợp và không rò rỉ train–test? | Chuẩn hóa theo mean/std tính trên train. |
| Normalization của activation | Những phần tử nào được dùng để chuẩn hóa ở mỗi lớp, và train/eval có giống nhau không? | BN, LN, GN, IN, RMSNorm. |
| Regularization | Làm sao hạn chế overfitting hoặc ràng buộc tham số? | L2/weight decay, dropout, augmentation. |
| Optimization | Tham số được cập nhật theo gradient ra sao? | SGD, AdamW, learning-rate schedule. |

Không nên chữa lỗi **batch nhỏ gây thống kê BN không ổn định** bằng cách chỉ tăng weight decay; hai kỹ thuật tác động lên các thành phần khác nhau.

## 2. Trước khi chọn norm: đọc đúng shape và trục thống kê

Các tensor phổ biến:

- **CNN ảnh:** \([B,C,H,W]\), trong đó \(B\) là batch, \(C\) là kênh, \(H,W\) là chiều không gian.
- **Temporal CNN/audio dạng channels-first:** \([B,C,T]\), \(T\) là thời gian.
- **Transformer:** \([B,T,D]\), \(D\) là chiều embedding/feature, \(T\) là số token/bước.
- **Bảng/vector đặc trưng:** \([B,D]\).
- **GNN dùng node features:** \([N_{\mathrm{nodes}},D]\); nếu ghép nhiều đồ thị, cần biết các nút thuộc đồ thị nào.

**Trục thống kê** là trục được gom để tính mean và variance. Một norm có thể chuẩn hóa theo từng **kênh**, từng **token**, từng **mẫu** hoặc từng **nhóm kênh**. Hai lớp mang tên gần giống nhau không mặc định có cùng trục.

| Lớp PyTorch | Đầu vào ví dụ | Phần tử được gom tính thống kê | Shape tham số affine mặc định |
|---|---|---|---|
| `nn.BatchNorm2d(C)` | \([B,C,H,W]\) | Cho từng kênh \(c\), gom \(B,H,W\). | \(\gamma,\beta:[C]\). |
| `nn.BatchNorm1d(C)` | \([B,C,T]\) | Cho từng kênh \(c\), gom \(B,T\). | \([C]\). |
| `nn.BatchNorm1d(D)` | \([B,D]\) | Cho từng đặc trưng \(d\), gom \(B\). | \([D]\). |
| `nn.LayerNorm(D)` | \([B,T,D]\) | Cho từng mẫu và token, gom \(D\) chiều cuối. | \([D]\). |
| `nn.GroupNorm(G,C)` | \([B,C,H,W]\) | Trong từng mẫu: gom \(C/G\) kênh cùng nhóm và \(H,W\). | \([C]\). |
| `nn.InstanceNorm2d(C)` | \([B,C,H,W]\) | Trong từng mẫu và kênh: gom \(H,W\). | Có thể bật \([C]\); mặc định `affine=False`. |
| `nn.RMSNorm(D)` khi bản cài hỗ trợ | \([B,T,D]\) | Cho từng token, gom bình phương trên \(D\) chiều cuối; **không trừ mean**. | Thường có scale \([D]\), không bắt buộc shift. |

### 2.1. Sơ đồ minh họa trục chuẩn hóa

~~~mermaid
flowchart TB
    X["Tensor CNN: B × C × H × W"] --> BN["BatchNorm: theo mỗi C, gom B × H × W"]
    X --> GN["GroupNorm: theo mỗi mẫu, gom nhóm C × H × W"]
    X --> IN["InstanceNorm: theo mỗi mẫu và C, gom H × W"]
    T["Tensor token: B × T × D"] --> LN["LayerNorm(D): theo từng token, gom D"]
    T --> RMS["RMSNorm(D): theo từng token, lấy RMS trên D"]
~~~

Trong thực hành, thao tác như `transpose`, `permute`, flatten và reshape **có thể thay đổi trục mà lớp norm nhìn thấy**. Ví dụ, đưa trực tiếp tensor \([B,T,D]\) vào `BatchNorm1d(D)` không có nghĩa nó tự biết \(D\) nằm ở chiều cuối. Với tensor ba chiều, lớp này mong kênh/đặc trưng ở chiều **thứ hai**, tức \([B,D,T]\). Cần chuyển trục đúng hoặc chọn LayerNorm.

## 3. Batch Normalization: điểm mạnh và phụ thuộc vào batch

Với một kênh \(c\) trên tensor ảnh \([B,C,H,W]\), BN khi train thường tính thống kê từ \(m=BHW\) phần tử của kênh đó:

\[
\mu_c=\frac1{BHW}\sum_{b,h,w}x_{b,c,h,w},
\quad
\sigma_c^2=\frac1{BHW}\sum_{b,h,w}(x_{b,c,h,w}-\mu_c)^2.
\]

Sau đó mỗi phần tử ở kênh \(c\) được chuẩn hóa và áp dụng \(\gamma_c,\beta_c\). BN có thể phù hợp CNN khi các activation trong batch và các vị trí không gian cung cấp thống kê hữu ích, đồng thời mang lại hiệu năng tính toán tốt trên phần cứng phù hợp.

### 3.1. Bằng cách nào train khác eval?

Trong cấu hình thông thường `track_running_stats=True`:

| Chế độ | Thống kê dùng để chuẩn hóa | Điểm cần nhớ |
|---|---|---|
| `model.train()` | Mean/variance tính từ batch hiện tại. | Một mẫu có thể chịu ảnh hưởng bởi những mẫu khác trong batch. |
| `model.eval()` | Running mean/variance tích lũy khi train. | Thường không phụ thuộc cách ghép mẫu vào batch suy luận; cần running stats được học phù hợp. |

**Running mean/variance là buffer**, không phải trọng số cập nhật bằng gradient. Chúng được cập nhật theo cơ chế tích lũy riêng. Với PyTorch, cách tính variance để chuẩn hóa batch và cách lưu ước lượng vào running buffer có chi tiết về ước lượng biased/unbiased; vì vậy không suy tất cả từ một công thức toy với chỉ hai mẫu.

Nếu đặt `track_running_stats=False`, BN có thể dùng thống kê từ batch **cả ở eval**, thay vì running buffers. Điều này có thể khiến dự đoán phụ thuộc thành phần batch suy luận. Cần ghi rõ cấu hình thay vì mặc định mọi BN ở eval đều giống nhau.

### 3.2. Batch size bằng 1: có phải BatchNorm luôn hỏng?

**Không.** Cần phân biệt số mẫu \(B\) và **số phần tử được gom trong mỗi kênh**:

- `BatchNorm1d(D)` với \([1,D]\) khi train: chỉ có **một giá trị mỗi kênh**; nhiều triển khai sẽ báo lỗi do không thể ước lượng variance hữu ích.
- `BatchNorm2d(C)` với \([1,C,16,16]\) khi train: mỗi kênh có \(1\times16\times16=256\) phần tử không gian nên có thể tính thống kê.
- `BatchNorm2d(C)` với \([1,C,1,1]\) khi train: chỉ có **một giá trị mỗi kênh**; cấu hình mặc định của PyTorch sẽ báo lỗi.

Tuy nhiên, **256 vị trí của cùng một ảnh không phải 256 mẫu độc lập về mặt thống kê**. Nếu ảnh có nhiều pixel tương quan hoặc feature map biến động theo từng ảnh, running stats vẫn có thể nhiễu và validation performance có thể kém.

### 3.3. Batch lớn có luôn tốt hơn cho BN không?

Không có ngưỡng \(B=8\), \(16\) hay \(32\) áp dụng cho mọi mô hình. Khi quyết định, phải xem:

- Batch size **thực trên mỗi thiết bị** và số vị trí không gian/thời gian còn lại ở tầng.
- Mức tương quan của mẫu trong batch (ảnh cùng người, frame cùng video, đoạn cùng bản ghi...).
- Phân phối activation có ổn định giữa các domain, lớp hay thời điểm không.
- Có chạy nhiều GPU với BN riêng từng thiết bị hay đồng bộ thống kê.
- Tại inference, mẫu chạy đơn lẻ, theo luồng, hay theo batch khác hẳn train.

BN có thể hoạt động tốt với batch nhỏ ở một mạng CNN và gặp vấn đề tại mạng khác. **Thực nghiệm theo validation và quan sát train/eval** mới quyết định.

## 4. LayerNorm, GroupNorm, InstanceNorm và RMSNorm

### 4.1. LayerNorm: thường phù hợp dữ liệu token

Với một token có vector \(x\in\mathbb{R}^{D}\):

\[
\mu=\frac1D\sum_{j=1}^{D}x_j,\quad
\sigma^2=\frac1D\sum_{j=1}^{D}(x_j-\mu)^2,
\quad
y_j=\gamma_j\frac{x_j-\mu}{\sqrt{\sigma^2+\varepsilon}}+\beta_j.
\]

Với \([B,T,D]\), `nn.LayerNorm(D)` tính mean/variance **riêng cho từng token ở từng mẫu**. Nó không cần thống kê chung của batch, nên thích hợp khi số câu, chuỗi hoặc mẫu trong batch thay đổi.

**Chú ý layout ảnh:** `nn.LayerNorm(C)` áp dụng tự nhiên nếu kênh nằm cuối, chẳng hạn \([B,H,W,C]\). Với \([B,C,H,W]\), `nn.LayerNorm(C)` không tự chuẩn hóa trục kênh. Muốn chuẩn hóa \(C\) trên từng pixel, có thể chuyển sang channels-last trước rồi chuyển lại. `nn.LayerNorm([C,H,W])` là **một phép chuẩn hóa khác**: nó gom cả kênh và không gian và, khi bật `elementwise_affine`, có các tham số theo từng vị trí \([C,H,W]\), phụ thuộc kích thước ảnh.

### 4.2. GroupNorm: chuẩn hóa theo nhóm kênh của từng mẫu

Với \(C\) kênh, chia thành \(G\) nhóm, mỗi nhóm có \(C/G\) kênh; cần \(C\) chia hết cho \(G\). Trên \([B,C,H,W]\), mỗi mẫu và mỗi nhóm dùng mean/variance qua các kênh trong nhóm cùng \(H,W\).

Các điểm thực hành:

- Không cần running mean/variance phụ thuộc batch.
- Thường là ứng viên tốt khi CNN có **micro-batch nhỏ trên GPU** hoặc ảnh độ phân giải cao.
- Không có quy tắc số nhóm tốt nhất. Thử một vài giá trị chia hết \(C\) (ví dụ \(1,4,8,16\) nếu hợp lệ), rồi so validation metric và throughput.
- `GroupNorm(1,C)` và một số cấu hình LayerNorm có thể gần nhau **về trục thống kê**, nhưng không mặc định tương đương do khác trục áp dụng affine.

GroupNorm có thể dùng ở cả train/eval với cùng quy tắc lấy thống kê từ đầu vào hiện tại. Điều đó không có nghĩa hai lần chạy mô hình **toàn bộ** sẽ giống nhau nếu các lớp khác có dropout hoặc yếu tố ngẫu nhiên.

### 4.3. InstanceNorm: chuẩn hóa theo từng mẫu và kênh

Với ảnh \([B,C,H,W]\), InstanceNorm tính thống kê qua \(H,W\) **riêng cho mỗi mẫu và mỗi kênh**. Nó có thể hữu ích trong các bài toán xử lý ảnh/phong cách, nơi muốn giảm ảnh hưởng của thống kê về độ sáng hoặc tương phản ở từng mẫu. Nhưng nếu **mức năng lượng âm thanh, độ sáng ảnh hay biên độ cảm biến** mang thông tin quan trọng cho nhãn, chuẩn hóa theo từng instance có thể làm mất tín hiệu đó.

Trong PyTorch, `nn.InstanceNorm2d` mặc định **không có affine học được** và thường **không theo dõi running stats**. Muốn so sánh số tham số và hành vi train/eval công bằng, phải ghi rõ `affine` và `track_running_stats`.

### 4.4. RMSNorm: scale theo RMS, không trừ mean

Với vector \(x\in\mathbb R^{D}\):

\[
\boxed{
\operatorname{RMSNorm}(x)
=\gamma\odot
\frac{x}{\sqrt{\frac1D\sum_{j=1}^{D}x_j^2+\varepsilon}}.
}
\]

RMSNorm khác LayerNorm vì **không trừ mean**. Vì vậy không thể thay LN bằng RMSNorm rồi coi kết quả forward hoặc gradient là như nhau. RMSNorm thường xuất hiện trong một số kiến trúc Transformer hiện đại; khả năng sử dụng lớp dựng sẵn phụ thuộc phiên bản framework/backend, nên cần kiểm tra môi trường triển khai.

### 4.5. Bảng lựa chọn nhanh

| Chuẩn hóa | Phụ thuộc mẫu khác trong batch? | Có running stats mặc định? | Thường cân nhắc khi |
|---|---|---|---|
| BatchNorm | **Có trong train** | Thường **có** | CNN với thống kê kênh đủ ổn định, cần hiệu năng tốt. |
| LayerNorm | **Không** nếu normalized_shape chỉ thuộc mỗi mẫu/token | **Không** | Transformer, MLP theo token, dữ liệu batch biến đổi. |
| GroupNorm | **Không** | **Không** | CNN batch nhỏ, ảnh lớn, hệ thống phân tán có batch/GPU thấp. |
| InstanceNorm | **Không** | Mặc định PyTorch **không** | Các tác vụ cần tính bất biến đối với mức tín hiệu từng instance, nếu không xóa đặc trưng hữu ích. |
| RMSNorm | **Không** nếu theo đặc trưng mỗi token | **Không** | Kiến trúc thiết kế sẵn quanh RMSNorm, Transformer phù hợp. |

## 5. Batch vật lý, batch hiệu dụng và chạy nhiều GPU

Một lỗi rất thường gặp là nghĩ rằng **gradient accumulation tự làm BatchNorm nhìn thấy batch lớn hơn**. Không phải vậy.

Giả sử có \(G=4\) GPU, mỗi GPU xử lý **micro-batch 2 mẫu**, rồi tích lũy gradient \(K=8\) bước trước một optimizer step. Batch hiệu dụng (giả sử chia đều và không bỏ mẫu) là:

\[
\boxed{B_{\mathrm{effective}}=G\times B_{\mathrm{micro/GPU}}\times K
=4\times2\times8=64.}
\]

Nhưng nếu dùng **BatchNorm thông thường trên từng GPU**, mỗi forward trên một GPU chỉ thấy **2 mẫu** (cộng các vị trí không gian tương ứng), **không phải 64**. Các mẫu trong những lần forward trước được cộng gradient, chứ thống kê normalization không tự lưu lại để gom qua 8 micro-batch.

| Cơ chế | Mức gom thống kê BN thông thường | Mức gom gradient |
|---|---|---|
| Một GPU, batch 2 | Batch 2 (và trục không gian nếu có). | Gradient từ 2 mẫu khi step ngay. |
| 4 GPU, mỗi GPU batch 2, đồng bộ gradient | BN mặc định **riêng từng GPU**, 2 mẫu/GPU. | Khi dùng data parallel thích hợp: gradient đóng góp từ 8 mẫu. |
| 4 GPU, mỗi GPU batch 2, accumulation 8 | BN vẫn 2 mẫu/GPU/lần forward. | Một step có thể đại diện 64 mẫu, nếu loss được chuẩn hóa đúng. |
| 4 GPU, mỗi GPU batch 2, **SyncBatchNorm** phù hợp | Có thể gộp thống kê qua **8 mẫu tại một forward** của nhóm process; không gộp qua 8 lần accumulation. | Tùy chế độ phân tán và accumulation. |

**SyncBatchNorm** có thể cải thiện ước lượng thống kê khi batch/GPU nhỏ và có nhiều GPU, nhưng đòi hỏi hỗ trợ backend/phân tán và tốn giao tiếp. Nó không phải giải pháp luôn tốt hơn GN/LN. Trong PyTorch, tính phù hợp và giới hạn của `SyncBatchNorm` phải được xác nhận theo phiên bản và thiết lập DistributedDataParallel đang chạy.

### 5.1. Gradient accumulation vẫn có những khác biệt khác

Một batch lớn tính trong một forward và nhiều micro-batch cộng gradient **có thể khác nhau** khi:

- BatchNorm sử dụng thống kê của từng micro-batch.
- Dropout hoặc augmentation được lấy mẫu độc lập trong từng lần forward.
- Loss sử dụng số lượng **token/mẫu hợp lệ khác nhau** nhưng người lập trình chia đều cho số micro-batch.
- Phép toán số học có thứ tự cộng khác nhau, gây sai số floating point.

Khi mục tiêu là trung bình trên toàn bộ \(N\) mẫu hợp lệ trong một cửa sổ accumulation:

\[
g_{\mathrm{window}}=\frac1N\sum_{i=1}^{N}\nabla_\theta\ell_i.
\]

Nếu micro-batch \(j\) có \(n_j\) mẫu và mean gradient \(g_j\), phải dùng:

\[
\boxed{g_{\mathrm{window}}=\frac{\sum_j n_jg_j}{\sum_j n_j}.}
\]

Chia đều \((g_1+\cdots+g_K)/K\) chỉ tương đương nếu các micro-batch có cùng số mẫu/đơn vị loss và không có những yếu tố phụ thuộc batch.

## 6. Lựa chọn normalization cho ảnh và CNN

### 6.1. Phân loại ảnh với batch vừa hoặc lớn

Với ảnh \([B,C,H,W]\), một baseline thông dụng là:

\[
\operatorname{Conv2d}\rightarrow\operatorname{BatchNorm2d}
\rightarrow\operatorname{ReLU}.
\]

Lý do thử BN: thống kê theo kênh trên nhiều mẫu và nhiều vị trí không gian có thể hợp lý, các thư viện hỗ trợ hiệu quả, và nhiều kiến trúc CNN đã được thiết kế xung quanh nó. Trong cấu hình `Conv2d(..., bias=False) → BatchNorm2d(..., affine=True)`, bias của convolution thường không cần thiết vì BN có tham số shift riêng và phép chuẩn hóa có thể loại bỏ một dịch chuyển hằng trên kênh trong điều kiện phù hợp.

**Nhưng** nếu ảnh trong một batch xuất phát từ các domain khác nhau (chẳng hạn máy chụp khác nhau) hoặc các hình liên tiếp có tương quan mạnh, thống kê BN có thể không đại diện cho suy luận.

### 6.2. Detection/segmentation/ảnh lớn: micro-batch nhỏ

Khi ảnh lớn làm micro-batch trên mỗi GPU chỉ còn 1 hoặc 2, **GroupNorm** là ứng viên nên thử vì không phụ thuộc mẫu khác trong batch. Một số kiến trúc dùng **frozen BatchNorm** nếu muốn giữ thống kê đã học ở giai đoạn pretrain, nhưng điều này có nghĩa là các thống kê đó **không được cập nhật bình thường** trên tập mới. Nó không tương đương chuyển toàn bộ BN thành GN.

Nếu đang fine-tune một backbone đã pretrain với BN, đổi toàn bộ BN sang GN có thể thay đổi mạnh mô hình và quy mô tham số/động học. Nên so các phương án có kiểm soát: giữ BN và điều chỉnh train/eval phù hợp, frozen BN, hoặc chuyển norm theo thiết kế có chủ đích.

### 6.3. Ảnh phong cách hoặc thay đổi ánh sáng

InstanceNorm có thể là lựa chọn thú vị trong style transfer hoặc các bài toán muốn giảm ảnh hưởng thống kê cường độ từng instance. Với bài toán mà **độ sáng tuyệt đối là tín hiệu quan trọng**, ví dụ phân tích năng lượng ánh sáng trong ảnh cảm biến, phải kiểm tra xem IN có xóa mất thông tin cần thiết không.

**Thử nghiệm cần ghi:** Top-1 accuracy/macro-F1 hoặc metric segmentation, peak VRAM, ảnh/giây, độ ổn định train và validation theo domain. Không đánh giá lựa chọn norm chỉ qua train loss.

## 7. Lựa chọn normalization cho âm thanh

Âm thanh thường đi qua hai nhánh xử lý:

1. **CNN trên spectrogram/log-Mel:** tensor có thể là \([B,C,F,T]\), với tần số \(F\) và thời gian \(T\).
2. **Mạng xử lý chuỗi/Transformer:** biểu diễn thường được đổi thành \([B,T,D]\).

Với CNN spectrogram, BN2d hoặc GN là những ứng viên tự nhiên về mặt shape. Nhưng **độ dài âm thanh khác nhau** thường khiến batch chứa padding (thêm frame 0 ở cuối chuỗi ngắn). Nếu áp dụng BN2d trên tensor có padding, các frame padding **có thể tham gia vào mean/variance**, làm sai thống kê của kênh khi tỷ lệ padding thay đổi.

Trong encoder theo token, `LayerNorm(D)` chuẩn hóa từng frame/token qua các chiều đặc trưng, tránh phải gộp thống kê giữa các câu có độ dài khác nhau. Tuy nhiên LN **không tự che padding** trong attention hay loss: còn phải mask vị trí không hợp lệ.

### 7.1. Ví dụ quyết định

Một lớp nhận dạng tiếng nói dùng các câu có độ dài từ 2 đến 15 giây, micro-batch/GPU chỉ 2. Nếu đưa nhiều câu ngắn và một câu rất dài vào cùng batch, tỷ lệ padding cao. Nên cân nhắc:

- **Bucketing theo độ dài** để giảm padding.
- Dùng LN trong phần chuỗi; GN ở CNN nếu BN phụ thuộc batch quá mạnh.
- Giữ **attention mask, loss mask và độ dài thực** trong pipeline.
- Đo WER/CER và tốc độ theo **frame hoặc token hợp lệ**, không chỉ số batch/giây.

Không thể kết luận "LN luôn tốt hơn BN cho âm thanh". Tác vụ phân loại sự kiện âm thanh với độ dài cố định và batch lớn có thể đạt kết quả tốt với BN trong CNN.

## 8. Lựa chọn normalization cho văn bản và Transformer

Với \([B,T,D]\), **LayerNorm trên \(D\)** và **RMSNorm trên \(D\)** thường được cân nhắc trong các khối Transformer, vì:

- Mỗi token được chuẩn hóa trên các đặc trưng của chính nó, không bị ảnh hưởng trực tiếp bởi câu khác trong batch.
- Batch size và độ dài chuỗi có thể biến đổi trong giới hạn kiến trúc.
- Không cần running statistics vốn có thể khó ổn định nếu phân phối câu thay đổi.

### 8.1. Pre-norm và post-norm là lựa chọn thứ tự, không phải chọn loại norm

Hai cách đặt LN quanh một sublayer \(F\) thường gặp:

\[
\text{Pre-norm:}\quad y=x+F(\operatorname{LN}(x)),
\]
\[
\text{Post-norm:}\quad y=\operatorname{LN}(x+F(x)).
\]

Pre-norm giữ đường tắt trực tiếp đến phép cộng, thường là điểm khởi đầu thuận lợi với Transformer sâu; post-norm vẫn có thể phù hợp khi có cấu hình huấn luyện tương ứng. **Vị trí normalization và loại normalization là hai quyết định riêng**: có thể có pre-LN, post-LN hoặc kiến trúc dùng RMSNorm.

### 8.2. Padding và loss theo token

LayerNorm(D) không trộn thống kê giữa các token, nên một token hợp lệ không bị thay mean/variance do có thêm những token padding **chỉ bởi phép LN đó**. Nhưng:

- Các token padding vẫn có thể sinh activation không bằng 0, nhất là khi LN có bias học được.
- Attention cần **key padding mask** và có thể cần causal mask.
- Loss cần bỏ token padding; nếu không, nhiều padding làm sai objective và gradient.
- Khi accumulation qua các micro-batch có số token khác nhau, normalization của loss phải theo **tổng token hợp lệ** nếu mục tiêu là mean loss trên token.

Không tự suy rằng "dùng LayerNorm nên không cần mask".

## 9. Lựa chọn normalization cho chuỗi thời gian

Chuỗi thời gian có thêm một ràng buộc: **thông tin tương lai không được phép tham gia dự đoán quá khứ**, nếu bài toán là dự báo trực tuyến hoặc causal forecasting.

Với tensor \([B,T,D]\), `LayerNorm(D)` chuẩn hóa các đặc trưng **ở từng thời điểm**; phép LN này không gom thống kê qua thời gian. Điều đó thuận tiện khi mỗi bước chỉ được dùng thông tin có tại bước đó, nhưng **không đảm bảo toàn mô hình causal** nếu convolution/attention hoặc preprocessing vẫn nhìn tương lai.

Với temporal CNN \([B,C,T]\), `BatchNorm1d(C)` khi train gom cả \(B\) và \(T\). Nếu sử dụng toàn bộ chuỗi chứa cả thời điểm tương lai so với một dự đoán ở thời điểm sớm, thống kê trên \(T\) có thể trở thành **đường rò rỉ thông tin**. Trong mô hình chỉ dự báo sau khi đã quan sát toàn bộ cửa sổ quá khứ, việc chuẩn hóa **chỉ trên cửa sổ quá khứ đã biết** có thể chấp nhận được.

### 9.1. Ví dụ chia và chuẩn hóa đúng

Bài toán: dùng 24 giờ gần nhất để dự báo giờ tiếp theo.

1. Tách train/validation/test **theo thời gian**, xác định rõ thời điểm dự báo.
2. Chuẩn hóa dữ liệu đầu vào với thống kê **fit trên train**; không dùng thống kê tập test để sửa quá khứ.
3. Tại mỗi dự đoán, chỉ đưa vào **24 giờ lịch sử đã biết**.
4. Nếu dùng normalization theo từng cửa sổ, thống kê được tính **chỉ trên 24 giờ lịch sử**; không dùng giờ mục tiêu hoặc các bước sau nó.
5. Đo MAE/RMSE theo horizon và các đợt thay đổi chế độ hoạt động (*regime shift*).

Một số kỹ thuật chuyên biệt cho chuỗi thời gian chuẩn hóa theo instance rồi đảo chuẩn hóa đầu ra, nhưng cần kiểm tra định nghĩa, thông tin có sẵn và cách suy luận; không nên xem chúng tương đương LN/GN thông thường.

## 10. Lựa chọn normalization cho đồ thị và GNN

Trong GNN, tensor đặc trưng nút thường là \([N_{\mathrm{nodes}},D]\). Một mini-batch có thể gồm **nhiều đồ thị có số nút rất khác nhau** hoặc một tiểu đồ thị lấy mẫu từ một đồ thị lớn. Vì thế khái niệm "batch" không phải lúc nào cũng là số hàng trong tensor.

### 10.1. BatchNorm trên đặc trưng nút

Nếu dùng `BatchNorm1d(D)` trên tensor \([N_{\mathrm{nodes}},D]\), mỗi đặc trưng được chuẩn hóa trên **các nút trong tensor hiện tại**. Khi ghép đồ thị A có 1.000 nút và đồ thị B có 10 nút, thống kê gom nút có thể bị đồ thị A chi phối. Các nút có liên hệ qua cạnh còn có thể tương quan mạnh, nên không nên coi 1.010 nút như 1.010 mẫu độc lập.

### 10.2. LayerNorm theo nút và graph-wise norm

- `LayerNorm(D)` trên \([N_{\mathrm{nodes}},D]\) chuẩn hóa **từng nút qua \(D\) đặc trưng**, không cần biết nút thuộc đồ thị nào.
- Các phương pháp **graph-wise normalization** có thể tính thống kê riêng theo **mỗi đồ thị** hoặc dùng quy tắc chuyên biệt, nhưng phải có vector chỉ định nút thuộc graph nào; gọi chung là "GraphNorm" không có nghĩa cùng API/giả định với `nn.GroupNorm` của ảnh.
- Khi dùng neighbor sampling, batch có thể thay đổi tập nút/hàng xóm; phải kiểm tra điều này tác động thế nào tới thống kê norm và phân phối của các mini-batch.

Với tác vụ đồ thị, còn cần quy định rõ đánh giá **transductive** hay **inductive**, các cạnh/nút nào được phép sử dụng ở train và test. Norm không tự sửa lỗi **data leakage qua cạnh**.

### 10.3. Chọn phương án theo mục tiêu đồ thị

Nếu dự đoán nhãn từng nút trên một đồ thị lớn, LN theo nút là baseline dễ kiểm soát vì không phụ thuộc phân phối nút trong batch. Nếu phân loại **toàn đồ thị** và các đồ thị có quy mô khác nhau, nên thử normalization theo đồ thị hoặc cơ chế pooling phù hợp để không cho đồ thị nhiều nút lấn át thống kê. BatchNorm cũng có thể dùng hiệu quả trong GNN tùy thiết kế; cần đo trên split và sampler thật.

## 11. Sơ đồ quyết định chọn normalization

~~~mermaid
flowchart TD
    A["Bắt đầu: biết shape, batch/GPU, tác vụ và inference"] --> B{"Dữ liệu theo token [B,T,D]?"}
    B -->|Có| C["Thử LayerNorm(D) hoặc RMSNorm(D)"]
    B -->|Không| D{"CNN channels-first [B,C,H,W]?"}
    D -->|Có| E{"Batch/GPU và thống kê BN ổn định?"}
    E -->|Có| F["Thử BatchNorm2d(C)"]
    E -->|Không| G["Thử GroupNorm(G,C), cân nhắc frozen BN"]
    D -->|Không| H{"Nút hoặc đồ thị [N,D]?"}
    H -->|Có| I["Thử LayerNorm theo nút hoặc norm theo graph"]
    H -->|Không| J["Xác định trục thống kê và thử baseline đơn giản"]
    C --> K["Kiểm tra mask, causal và train/eval"]
    F --> K
    G --> K
    I --> K
    J --> K
    K --> L["Đo validation, gradient, throughput, bộ nhớ, độ ổn định"]
~~~

Sơ đồ **không thay thế phân tích dữ liệu**. Chẳng hạn spectrogram có thể đi qua CNN rồi Transformer, cần những norm khác nhau ở các đoạn khác nhau; GNN có thể chứa MLP trên node features và pooling graph-wise.

### 11.1. Checklist ra quyết định trước khi code

| Câu hỏi | Nếu câu trả lời là... | Cần xem xét |
|---|---|---|
| Tensor có shape và layout nào? | \([B,C,H,W]\), \([B,T,D]\) hoặc \([N,D]\) | Dùng đúng `BatchNorm2d`, `LayerNorm(D)`, `GroupNorm` hay chuẩn hóa theo graph. |
| Micro-batch/GPU nhỏ? | 1–2 trong CNN | Thử GN/LN; kiểm tra BN theo kênh và số vị trí không gian còn lại. |
| Có nhiều thiết bị và accumulation? | Batch hiệu dụng lớn nhưng micro-batch nhỏ | Đừng mặc định BN có thống kê theo effective batch; cân nhắc SyncBN hoặc GN. |
| Độ dài chuỗi biến thiên? | Có padding | LN theo token, mask loss/attention; BN qua thời gian cần kiểm soát padding. |
| Tác vụ có tính causal? | Dự báo hoặc autoregressive | Không để norm/tiền xử lý đưa thông tin tương lai vào dự đoán. |
| Inference từng mẫu hoặc domain khác? | Có | Kiểm tra hành vi train/eval, running stats, domain shift. |
| Thông tin mức tín hiệu có quan trọng? | Biên độ/độ sáng chứa nhãn | Thận trọng với normalization theo instance loại bỏ mean/scale. |

## 12. PyTorch: so sánh BatchNorm và GroupNorm trên CNN nhỏ

Đoạn mã sau tạo mô hình phân loại ảnh giả lập \([B,3,16,16]\). Chỉ thay loại normalization ở lớp convolution. Dùng **dữ liệu tổng hợp** để kiểm tra đúng shape và vòng forward/backward; **không dùng loss/accuracy trên dữ liệu này làm bằng chứng chất lượng thật**.

~~~python
import torch
from torch import nn
from torch.nn import functional as F


class SmallCNN(nn.Module):
    def __init__(self, norm_type="batch"):
        super().__init__()
        self.conv = nn.Conv2d(3, 16, kernel_size=3, padding=1, bias=False)
        if norm_type == "batch":
            self.norm = nn.BatchNorm2d(16)
        elif norm_type == "group":
            self.norm = nn.GroupNorm(num_groups=4, num_channels=16)
        elif norm_type == "instance":
            self.norm = nn.InstanceNorm2d(
                16, affine=True, track_running_stats=False
            )
        else:
            raise ValueError("norm_type must be batch/group/instance")
        self.activation = nn.ReLU()
        self.head = nn.Linear(16, 3)  # 3 nhãn loại trừ nhau

    def forward(self, x):
        h = self.activation(self.norm(self.conv(x)))
        h = h.mean(dim=(2, 3))  # Global average pooling -> [B,16]
        return self.head(h)      # 3 logits, shape [B,3]


torch.manual_seed(2026)

for norm_name, batch_size in [
    ("batch", 8),
    ("batch", 1),
    ("group", 1),
    ("instance", 1),
]:
    model = SmallCNN(norm_name)
    optimizer = torch.optim.SGD(model.parameters(), lr=0.05)
    images = torch.randn(batch_size, 3, 16, 16)
    labels = torch.randint(0, 3, (batch_size,))

    model.train()
    optimizer.zero_grad(set_to_none=True)
    logits = model(images)
    loss = F.cross_entropy(logits, labels)
    loss.backward()
    optimizer.step()

    assert logits.shape == (batch_size, 3)
    print(
        "norm=", norm_name,
        "batch=", batch_size,
        "loss=", round(loss.item(), 4),
        "output=", tuple(logits.shape),
    )

    model.eval()
    with torch.no_grad():
        eval_logits = model(images)
    print("eval output:", tuple(eval_logits.shape))
~~~

**Ý nghĩa:**

- `BatchNorm2d(16)` với **B=1** vẫn có thể thực hiện phép chuẩn hóa ở đây vì feature map của mỗi kênh có \(16\times16\) vị trí, chứ không chỉ một giá trị. Không được suy từ mã này rằng BN với B=1 luôn ổn định cho mọi dữ liệu.
- `GroupNorm(4,16)` sử dụng thống kê trong từng mẫu, theo nhóm kênh và vị trí không gian.
- `InstanceNorm2d(16, affine=True)` được bật affine rõ ràng để dễ so sánh tham số scale/shift với BN/GN; trên bài toán thật cần cân nhắc có giữ thông tin mức tín hiệu hay không.
- Các mô hình được tạo từ những khởi tạo khác nhau, dữ liệu giả lập khác nhau theo batch; đây là **smoke check về code**, không phải thí nghiệm công bằng để kết luận loại norm nào tốt hơn.

### 12.1. Một phép thử riêng về khác biệt train/eval

~~~python
import torch
from torch import nn

torch.manual_seed(123)
x = torch.randn(4, 4, 8, 8)
bn = nn.BatchNorm2d(4, affine=True, track_running_stats=True)
gn = nn.GroupNorm(2, 4)

bn.train()
y_bn_train = bn(x).detach()
bn.eval()
with torch.no_grad():
    y_bn_eval = bn(x)

gn.train()
y_gn_train = gn(x).detach()
gn.eval()
with torch.no_grad():
    y_gn_eval = gn(x)

print("BN mean absolute difference:",
      (y_bn_train - y_bn_eval).abs().mean().item())
print("GN mean absolute difference:",
      (y_gn_train - y_gn_eval).abs().mean().item())
~~~

Khi BN dùng running stats chưa bằng thống kê của batch vừa xử lý, `y_bn_train` và `y_bn_eval` có thể khác. GN dùng thống kê từ đầu vào ở cả hai chế độ nên kết quả của **riêng lớp GN** trên cùng đầu vào, cùng tham số thường giống nhau (bỏ qua sai số số học). Đừng diễn giải sự khác nhau train/eval của một **mô hình lớn** là chỉ do norm nếu còn dropout, data augmentation hoặc phép toán ngẫu nhiên.

### 12.2. Kiểm tra LayerNorm đúng trục kênh

Với \([B,C,H,W]\), nếu muốn LN **theo kênh ở từng pixel**, cần đưa kênh về chiều cuối:

~~~python
class ChannelLayerNorm2d(nn.Module):
    def __init__(self, channels):
        super().__init__()
        self.norm = nn.LayerNorm(channels)

    def forward(self, x):
        # [B,C,H,W] -> [B,H,W,C] -> LN(C) -> [B,C,H,W]
        x = x.permute(0, 2, 3, 1)
        x = self.norm(x)
        return x.permute(0, 3, 1, 2).contiguous()


test_x = torch.randn(2, 16, 8, 8)
test_y = ChannelLayerNorm2d(16)(test_x)
assert test_y.shape == test_x.shape
~~~

Đoạn này minh họa **chọn trục chính xác**, không khẳng định LN theo kênh là thay thế tương đương BN hay GN. Trong thực tế, việc chuyển layout có chi phí; nên đo throughput/VRAM nếu áp dụng cho nhiều tầng.

## 13. PyTorch: chuỗi có padding và masked loss

Ví dụ đầu vào \([B,T,D]\) với độ dài khác nhau: \(B=3,T=6,D=8\), các chuỗi dài lần lượt 6, 4 và 2 token. Ta áp dụng `LayerNorm(D)` rồi tính MSE **chỉ trên token hợp lệ**.

~~~python
import torch
from torch import nn

torch.manual_seed(42)
B, T, D = 3, 6, 8
lengths = torch.tensor([6, 4, 2])
valid = torch.arange(T).unsqueeze(0) < lengths.unsqueeze(1)  # [B,T]

features = torch.randn(B, T, D)
features = features * valid.unsqueeze(-1)  # padding bằng 0
targets = torch.zeros_like(features)        # chỉ là target giả lập

norm = nn.LayerNorm(D)
predictions = norm(features)                # [B,T,D]

errors = (predictions - targets).square()   # [B,T,D]
valid_float = valid.unsqueeze(-1).to(errors.dtype)
masked_mse = (errors * valid_float).sum() / (valid.sum() * D)

assert predictions.shape == (B, T, D)
print("Valid tokens:", int(valid.sum()))       # 6 + 4 + 2 = 12
print("Masked mean MSE:", masked_mse.item())

masked_mse.backward()
print("LayerNorm weight grad shape:", tuple(norm.weight.grad.shape))
~~~

**Điểm cần quan sát:**

1. LN lấy thống kê theo \(D=8\) của từng token; padding của chuỗi khác không tham gia vào thống kê của token hợp lệ qua phép LN này.
2. `valid` là mask \([B,T]\); phép chia cho `valid.sum()*D` đúng với **MSE trên mọi phần tử feature của các token hợp lệ**. Với cross-entropy một nhãn/token hoặc loss được định nghĩa theo chuỗi, mẫu số sẽ khác.
3. Nếu bỏ mask rồi lấy `.mean()` trên toàn tensor, có thể đưa **token padding** vào objective. Ở mạng thật, padding còn có thể ảnh hưởng qua attention/convolution, nên mask chỉ ở loss **không đủ** để ngăn mọi đường ảnh hưởng.
4. Code không huấn luyện mô hình ngôn ngữ hoàn chỉnh; đây là ví dụ tự chứa để minh họa **axis của norm và denominator của masked loss**.

## 14. So sánh thực nghiệm normalization cho một bài toán thực

### 14.1. Đề xuất thí nghiệm CNN với các batch khác nhau

Giả sử bài toán là phân loại ảnh thành 5 lớp bằng CNN trên GPU có VRAM hạn chế. Ta chọn cùng dataset, split train/validation/test, kiến trúc ngoài norm, augmentation, loss và tiêu chí checkpoint.

| Mã thí nghiệm | Normalization | Micro-batch/GPU | Accumulation | Câu hỏi kiểm chứng |
|---|---|---:|---:|---|
| **N1** | BatchNorm2d | 16 | 1 | Baseline BN ở batch/GPU tương đối lớn. |
| **N2** | BatchNorm2d | 2 | 8 | Effective batch 16 có khiến BN tương đương N1 không? **Không mặc định.** |
| **N3** | GroupNorm | 2 | 8 | GN có ổn định hơn BN ở micro-batch nhỏ không? |
| **N4** | InstanceNorm2d với affine rõ ràng | 2 | 8 | IN có cải thiện hay làm mất thông tin mức tín hiệu? |

**Ghi chú về đối chứng:** N1 và N2/N3/N4 có thể đạt cùng batch hiệu dụng 16, nhưng số lần forward/backward và thống kê BN của mỗi lần khác nhau. Việc thay norm cũng làm mô hình không hoàn toàn giống nhau; đó là **biến được nghiên cứu**, không phải lỗi cần che giấu. Muốn so cost, cần ghi thời gian mỗi optimizer step, throughput, peak VRAM và số mẫu xử lý.

### 14.2. Đo những gì?

| Nhóm chỉ số | Chỉ số nên lưu | Vì sao quan trọng |
|---|---|---|
| **Chất lượng** | Train loss, validation loss, accuracy, macro-F1; test sau khi chốt cấu hình. | Tránh chỉ chọn norm giúp giảm train loss. |
| **Tính ổn định** | Số lần NaN/Inf, gradient norm theo stage, độ biến động metric qua seed. | Một cấu hình có thể đạt accuracy cao nhưng hay thất bại. |
| **Hiệu năng** | Ảnh/giây, thời gian/epoch, thời gian đạt metric mục tiêu. | So chi phí huấn luyện thực tế. |
| **Tài nguyên** | Peak RAM/VRAM, số batch/GPU, số lần accumulation, tổng optimizer steps. | Kiểm tra có triển khai được trên thiết bị mục tiêu. |
| **Hành vi suy luận** | `eval()` đúng, latency B=1, kết quả trên domain/máy chụp khác. | BN running stats có thể không đại diện cho môi trường triển khai. |

Đối với **văn bản**, nên dùng tokens/s, số token hợp lệ và metric phù hợp (perplexity hoặc task metric); với **âm thanh**, số frame/giây và WER/CER; với **chuỗi thời gian**, MAE/RMSE theo horizon; với **GNN**, metric trên split node/edge/graph và số nút/cạnh xử lý.

### 14.3. Quy trình kiểm chứng

1. **Kiểm tra dữ liệu:** Tách train/validation/test theo đối tượng, người nói, thời gian hoặc đồ thị phù hợp với tác vụ.
2. **Ghi định nghĩa tensor:** Shape, layout, padding, số phần tử dùng cho mỗi norm và loại mask.
3. **Kiểm tra forward/backward:** Với một batch thật, kiểm tra output shape, finite loss, gradient và thống kê BN nếu có.
4. **Giữ đối chứng:** Cùng optimizer, learning-rate schedule, seed hoặc phân phối seed, số mẫu/epoch, ngân sách huấn luyện và cách chọn checkpoint; ghi mọi khác biệt cần thiết.
5. **Chạy nhiều seed:** Nhất là khi các cấu hình có kết quả gần nhau; báo mean và độ lệch/biến động thay vì chỉ chọn run tốt nhất.
6. **Đánh giá trong `eval()`:** Đo trên validation/test với cách sử dụng batch gần điều kiện suy luận thực tế.
7. **Kết luận theo mục tiêu:** Ưu tiên giải pháp đáp ứng chất lượng, độ ổn định, độ trễ và tài nguyên; không nhất thiết là norm có train loss thấp nhất.

**Không điền con số benchmark giả định thành kết quả đo.** Nếu chưa chạy thí nghiệm, các bảng ở trên chỉ là thiết kế và cần bổ sung số liệu thực.

## 15. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Gợi ý xử lý |
|---|---|---|
| `Expected more than 1 value per channel` khi train BN | BN1d nhận \([1,D]\) hoặc BN2d nhận \([1,C,1,1]\), không đủ phần tử thống kê. | Thử GN/LN, đổi kích thước batch/feature map hoặc dùng BN với cấu hình được xác minh; đừng chỉ tăng gradient accumulation. |
| Lỗi `num_channels must be divisible by num_groups` | Số nhóm GN không chia hết số kênh. | Chọn \(G\) là ước của \(C\), kiểm tra số kênh sau convolution. |
| LN báo `normalized_shape` không khớp | Nhầm layout \([B,C,H,W]\) với \([B,H,W,C]\). | Chuyển kênh về chiều cuối khi dùng LN(C), hoặc thiết kế normalized_shape phù hợp. |
| Train tốt nhưng eval giảm mạnh với BN | Running stats nhiễu/chưa phù hợp, dùng sai chế độ, domain shift. | Kiểm tra `train()/eval()`, split, phân phối train/test, running buffers. |
| Chất lượng phụ thuộc nhóm mẫu suy luận | BN tính thống kê từ batch ở eval khi `track_running_stats=False`, hoặc có trạng thái khác phụ thuộc batch. | Kiểm tra cấu hình norm, đặt inference đúng chế độ và thử batch khác nhau. |
| Đổi accumulation mà metric thay đổi mạnh | Micro-batch BN khác, loss chuẩn hóa sai, số optimizer step/learning rate đổi. | Ghi batch/GPU và effective batch; chuẩn hóa loss theo mẫu/token hợp lệ, kiểm soát schedule. |
| Audio/text có padding cho loss lạ | Norm theo thời gian bị nhiễm padding hoặc loss chưa mask đúng. | Bucket theo độ dài, LN theo token, masked loss và attention mask. |
| Dự báo chuỗi thời gian tốt bất thường | Dùng thống kê tương lai trong preprocessing/norm, split cửa sổ không đúng. | Kiểm tra tính causal và fit scaler trên train, đánh giá theo thời gian. |
| GNN kém trên đồ thị nhỏ dù train tốt trên đồ thị lớn | Thống kê norm bị chi phối bởi graph nhiều nút, split/sampling khác nhau. | Kiểm tra phân bố số nút; thử LN theo nút hoặc norm graph-wise. |
| GN và LN có số tham số khác dự kiến | LN được áp dụng qua cả \([C,H,W]\), còn GN có affine theo kênh. | Đếm tham số, kiểm tra trục và shape \(\gamma,\beta\); đừng coi hai API tương đương. |

### 15.1. Tìm lỗi bằng một mẫu có kiểm soát

Khi nghi norm sai, hãy ghi **cùng một tensor** trước và sau normalization:

- `x.shape` và `y.shape`.
- Mean/variance theo **trục thực sự được chuẩn hóa**, không phải mean toàn tensor.
- `model.training`, `track_running_stats`, `affine` và \(\varepsilon\).
- Số kênh, nhóm và số phần tử thống kê mỗi group.
- Tỷ lệ token/frame padding; vị trí mask.
- Giá trị hữu hạn của loss, gradient norm và train/validation metric.

Với một lớp chuẩn hóa có affine, đầu ra sau normalization **không nhất thiết có mean bằng 0 và variance bằng 1**, vì còn \(\gamma,\beta\). Hơn nữa, mean/variance đo trên toàn tensor không nhất thiết trùng các thống kê được chuẩn hóa theo từng kênh/token/nhóm.

## 16. Bài tập thực hành

### Bài 1 — Xác định trục chuẩn hóa

Cho tensor ảnh \([B,C,H,W]=[2,8,4,4]\).

1. BatchNorm2d(8) tính thống kê của mỗi kênh từ bao nhiêu phần tử?
2. GroupNorm(4,8) tính thống kê cho mỗi mẫu và mỗi nhóm từ bao nhiêu phần tử?
3. InstanceNorm2d(8) tính thống kê cho mỗi mẫu và kênh từ bao nhiêu phần tử?
4. Nếu dùng LayerNorm([8,4,4]) cho một mẫu, có bao nhiêu phần tử được gom? Có giống LN theo kênh ở từng pixel không?

### Bài 2 — Hiểu batch hiệu dụng

Một hệ thống có 2 GPU, mỗi GPU xử lý micro-batch 3 mẫu, tích lũy gradient 5 lần rồi cập nhật.

1. Tính batch hiệu dụng trong điều kiện các micro-batch đủ mẫu.
2. BatchNorm2d thông thường trên mỗi GPU thấy mấy mẫu trong một forward?
3. Nếu dùng SyncBatchNorm gộp thống kê giữa cả hai GPU, bao nhiêu mẫu có thể tham gia tại **một forward**?
4. Vì sao không thể nói thống kê BN đã được tính từ batch hiệu dụng?

### Bài 3 — BatchNorm ở batch size 1

Xét hai tensor \([1,16]\) và \([1,16,8,8]\) trong chế độ train. Giả sử dùng `BatchNorm1d(16)` cho tensor thứ nhất và `BatchNorm2d(16)` cho tensor thứ hai.

1. Mỗi kênh được gom bao nhiêu phần tử ở hai trường hợp?
2. Trường hợp nào có nguy cơ bị thư viện từ chối vì chỉ một giá trị mỗi kênh?
3. Có thể kết luận trường hợp còn lại cho running stats đáng tin cậy không? Vì sao?

### Bài 4 — Dữ liệu có padding

Một batch gồm ba câu dài 6, 4 và 2 token, được pad đến 6 token, embedding có \(D=8\).

1. Có tổng bao nhiêu token **hợp lệ**?
2. Nếu tính MSE theo mọi thành phần embedding của token hợp lệ, mẫu số bằng bao nhiêu?
3. LayerNorm(8) có tự bỏ token padding khỏi loss không?
4. Vì sao BatchNorm1d trên cả trục thời gian có thể gặp vấn đề nếu phần lớn vị trí là padding?

### Bài 5 — Chọn norm cho ảnh và âm thanh

Một nhóm dùng CNN để phân loại ảnh \(1024\times1024\) với micro-batch/GPU bằng 1. Nhóm khác xử lý log-Mel spectrogram của các đoạn âm thanh có độ dài biến đổi, có padding tới đoạn dài nhất trong batch.

1. Đề xuất hai ứng viên normalization cho bài ảnh và lý do.
2. Đề xuất phương án cho CNN và encoder chuỗi của bài âm thanh.
3. Nêu ít nhất ba chỉ số cần đo trước khi chốt lựa chọn.

### Bài 6 — Chuỗi thời gian và dữ liệu tương lai

Mô hình dự báo giờ \(t+1\) từ 24 giờ trước đó. Một người thiết kế preprocessing tính mean/std từ **cả năm dữ liệu**, bao gồm giai đoạn test, rồi chuẩn hóa mọi cửa sổ.

1. Hãy xác định nguy cơ.
2. Đề xuất cách fit scaler và xử lý từng cửa sổ mà không dùng thông tin tương lai.
3. Với \([B,T,D]\), LayerNorm(D) chuẩn hóa những trục nào? Dùng LN này có đủ để đảm bảo mô hình causal không?

### Bài 7 — Đồ thị có kích thước khác nhau

Mini-batch GNN gồm đồ thị A có 1.000 nút và đồ thị B có 10 nút, mỗi nút có vector 32 chiều.

1. Nếu ghép node features thành \([1010,32]\) và dùng `BatchNorm1d(32)`, thống kê mỗi đặc trưng được tính từ bao nhiêu nút?
2. Vì sao điều này có thể gây thiên lệch về phía đồ thị A?
3. Nêu hai lựa chọn thay thế và điều cần kiểm tra để đánh giá công bằng.

### Bài 8 — Thiết kế thí nghiệm đối chứng

Bạn cần chọn normalization cho CNN phân loại 5 lớp, có thể thử BN, GN và IN. Hãy viết bảng thí nghiệm với **micro-batch/GPU, accumulation, effective batch, số nhóm GN và cấu hình affine của IN**, sau đó:

1. Chỉ ra biến muốn nghiên cứu và biến cần giữ cố định.
2. Nêu ít nhất bốn metric hoặc thông số vận hành phải ghi.
3. Giải thích vì sao không nên kết luận chỉ từ một seed hoặc một con số train loss.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** BN2d: mỗi kênh gom \(2\cdot4\cdot4=32\) giá trị. GN(4,8): mỗi nhóm có \(8/4=2\) kênh, nên mỗi mẫu/nhóm gom \(2\cdot4\cdot4=32\) giá trị. IN2d: mỗi mẫu/kênh gom \(4\cdot4=16\) giá trị. LN([8,4,4]) gom \(8\cdot4\cdot4=128\) giá trị mỗi mẫu; không giống LN(C) trên mỗi pixel.

**Bài 2.** Effective batch \(2\cdot3\cdot5=30\) mẫu. BN thông thường thấy 3 mẫu/GPU/forward; SyncBN có thể gộp thống kê của 6 mẫu giữa hai GPU **trong cùng forward**. Accumulation cộng gradient qua 5 forward, không hợp nhất thống kê BN qua thời gian.

**Bài 3.** \([1,16]\) có 1 phần tử mỗi kênh và BN1d ở train thường báo lỗi. \([1,16,8,8]\) có \(8\cdot8=64\) phần tử mỗi kênh và có thể tính thống kê. Nhưng các vị trí không gian tương quan, không phải 64 ảnh độc lập; running stats vẫn có thể không đại diện.

**Bài 4.** Số token hợp lệ \(6+4+2=12\). MSE tính trên mọi feature hợp lệ chia cho \(12\cdot8=96\). LN(D) không loại padding khỏi loss; cần mask. BN qua batch/thời gian có thể đưa padding vào mean/variance và làm thống kê phụ thuộc tỷ lệ câu ngắn/dài.

**Bài 5.** Ảnh batch nhỏ: thử GN và BN giữ/freeze thống kê phù hợp với pretrain, đo validation và stability; không mặc định BN sẽ thất bại. Âm thanh: CNN có thể thử GN hoặc BN có xử lý padding, phần encoder chuỗi thử LN theo token; bucket độ dài, mask attention/loss. Theo dõi macro-F1/accuracy hoặc WER/CER, latency, throughput, VRAM, độ biến động qua seed và hành vi eval.

**Bài 6.** Fit scaler trên toàn bộ năm làm rò rỉ thống kê của test/future. Fit scaler trên train rồi áp dụng nhất quán; tại dự báo chỉ dùng lịch sử sẵn có. LN(D) chuẩn hóa **D đặc trưng từng thời điểm** và không tự khiến attention, convolution hay các phép xử lý khác trở nên causal.

**Bài 7.** BN1d gom 1.010 nút trên mỗi feature. Đồ thị A đóng góp khoảng \(1000/1010\) nút, nên thống kê có thể bị A chi phối. Thử LN theo từng nút hoặc graph-wise norm có chỉ số graph đúng; đánh giá trên split và sampler cùng loại với triển khai thực.

**Bài 8.** Giữ cùng split, backbone, augmentation, optimizer, LR schedule, effective batch và tiêu chí checkpoint nếu muốn so norm; nhưng phải ghi rõ BN nhìn micro-batch nào. Log validation accuracy/macro-F1, loss, gradient norm, tốc độ, peak VRAM, train/eval và nhiều seed. Một run hoặc train loss thấp không đủ cho kết luận chất lượng/chi phí.

</details>

## 17. Checklist khi triển khai và kết luận

- [ ] Tôi đã phân biệt **chuẩn hóa đầu vào**, **normalization trong mạng** và **regularization**.
- [ ] Tôi biết layout và shape chính xác của tensor; đã kiểm tra **trục thống kê** mà norm sử dụng.
- [ ] Tôi hiểu **micro-batch/GPU** khác **effective batch**, và accumulation không tự gộp thống kê BN.
- [ ] Nếu dùng BN, tôi đã kiểm tra số phần tử/kênh, running buffers, chế độ `train()` và `eval()`.
- [ ] Nếu dùng GN, số nhóm chia hết số kênh; nếu dùng LN trên ảnh, trục kênh và tham số affine phù hợp.
- [ ] Nếu dùng chuỗi văn bản hoặc âm thanh, tôi đã có **mask padding** trong attention/loss và không để norm tính thống kê từ padding không mong muốn.
- [ ] Nếu dự báo chuỗi thời gian, mọi phép chuẩn hóa và input đều tuân theo **thông tin có tại thời điểm dự báo**.
- [ ] Nếu dùng GNN, tôi biết norm hoạt động trên node, graph hay batch; split và sampler phản ánh tác vụ thật.
- [ ] Tôi đã chạy forward/backward trên dữ liệu đại diện, kiểm tra output shape, gradient, NaN/Inf, RAM/VRAM.
- [ ] Tôi đã đo validation/test phù hợp, throughput, latency và độ biến động; không kết luận từ train loss hoặc một run đơn lẻ.

**Kết luận:** Lựa chọn normalization là lựa chọn **những phần tử nào được dùng để chuẩn hóa ở mỗi lớp và dưới điều kiện nào**. Với CNN, BatchNorm có thể là baseline tốt khi thống kê batch ổn định, còn GroupNorm thường đáng thử khi micro-batch nhỏ. Với token/Transformer, LayerNorm hoặc RMSNorm thuận tiện vì hoạt động theo đặc trưng từng token. Với ảnh phong cách, âm thanh độ dài biến thiên, chuỗi thời gian causal và đồ thị có kích thước khác nhau, cần xem thêm tính bất biến mong muốn, padding, split và cấu trúc tương quan. Quyết định cuối cùng nên dựa trên **thực nghiệm có đối chứng** cùng độ ổn định, độ chính xác và chi phí vận hành — không chỉ tên hàm normalization.
