# Từ LeNet, AlexNet và VGG đến các nguyên tắc thiết kế CNN

> **Học phần:** **AI_DEEP_LEARNING** — chương **Kiến trúc thị giác**. Mạng tích chập (Convolutional Neural Network — CNN) khai thác cấu trúc không gian của ảnh bằng kết nối cục bộ, chia sẻ trọng số và xây dựng biểu diễn phân cấp. Bài học đi từ **LeNet-5**, **AlexNet** và **VGG** để rút ra các nguyên tắc thiết kế CNN: chọn kernel, stride, padding, số kênh, pooling, receptive field, độ sâu, số tham số và chi phí tính toán. Người học sẽ tính shape bằng tay, so sánh kiến trúc và triển khai các mô hình minh họa bằng PyTorch.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của convolution, local connectivity, weight sharing, activation và pooling trong CNN.
2. Mô tả các đặc điểm lịch sử và thiết kế của LeNet-5, AlexNet, VGG-16 và VGG-19.
3. Tính kích thước feature map sau convolution/pooling và số tham số của một layer.
4. Tính receptive field lý thuyết và giải thích quan hệ giữa kernel, stride, padding, dilation và độ phân giải không gian.
5. So sánh việc tăng độ sâu, tăng số kênh, dùng kernel lớn và xếp chồng nhiều kernel nhỏ.
6. Nhận biết tradeoff giữa accuracy, số tham số, FLOPs, memory, latency và khả năng triển khai.
7. Xây dựng CNN cơ bản bằng PyTorch, kiểm tra shape, chọn loss/optimizer và tránh lỗi thường gặp.
8. Thiết kế thí nghiệm so sánh kiến trúc trên cùng dữ liệu, protocol và ngân sách.

## 2. Vì sao ảnh cần một kiến trúc có cấu trúc không gian?

Ảnh thường được biểu diễn thành tensor:

\[
X\in\mathbb R^{C\times H\times W},
\]

trong đó \(C\) là số kênh màu/đặc trưng, \(H\) là chiều cao và \(W\) là chiều rộng. Ảnh RGB thường có \(C=3\); ảnh xám thường có \(C=1\).

Một mô hình fully connected đơn giản có thể flatten ảnh thành vector \(CHW\), rồi kết nối mọi pixel với mọi neuron ở tầng kế tiếp. Cách này bỏ qua cấu trúc lân cận và tạo nhiều tham số. Ví dụ ảnh RGB 224×224 có:

\[
3\times224\times224=150\,528
\]

giá trị đầu vào. Nếu nối trực tiếp tới 1.000 neuron, layer đầu đã cần khoảng 150,5 triệu trọng số (chưa tính bias).

CNN sử dụng **kernel/filter** nhỏ trượt qua ảnh. Mỗi filter học một mẫu cục bộ như cạnh, góc hoặc kết cấu. Cùng một bộ trọng số được áp dụng tại nhiều vị trí, giúp giảm số tham số và tận dụng cấu trúc không gian.

### 2.1. Ba ý tưởng cốt lõi

**Kết nối cục bộ (local connectivity):** mỗi vị trí đầu ra chỉ phụ thuộc vào một vùng lân cận của đầu vào. Một kernel 3×3 chỉ nhìn 9 vị trí không gian trên mỗi kênh đầu vào tại một lần áp dụng.

**Chia sẻ trọng số (weight sharing):** cùng một kernel được dùng tại mọi vị trí không gian. Bộ lọc phát hiện cạnh dọc không cần học một bản sao riêng cho góc trái và góc phải.

**Biểu diễn phân cấp (hierarchical representation):** các tầng đầu thường học đặc trưng cục bộ; các tầng sâu kết hợp chúng thành bộ phận và cấu trúc phức tạp hơn. Đây là xu hướng thường quan sát được, không phải quy tắc rằng mọi neuron luôn có thể gán một ý nghĩa đơn giản.

### 2.2. Một convolution tạo ra điều gì?

Với input có \(C_{\mathrm{in}}\) kênh và output có \(C_{\mathrm{out}}\) kênh, một convolution chuẩn dùng:

\[
W\in\mathbb R^{C_{\mathrm{out}}\times C_{\mathrm{in}}\times K_h\times K_w}.
\]

Mỗi output channel có một kernel bao phủ tất cả input channels. Với stride 1 và padding phù hợp, filter trượt qua các vị trí để tạo một feature map. Một output channel không phải là một pixel hay một lớp; nó là một bản đồ đáp ứng của bộ lọc đã học.

Convolution thường được theo sau bởi activation như ReLU:

\[
\operatorname{ReLU}(z)=\max(0,z).
\]

Activation phi tuyến cho phép nhiều tầng convolution biểu diễn hàm phức tạp hơn một phép biến đổi tuyến tính duy nhất.

## 3. Tính shape của convolution và pooling

### 3.1. Công thức kích thước đầu ra

Với một chiều đầu vào có kích thước \(H\), kernel \(K\), padding \(P\), stride \(S\), dilation \(D\), kích thước đầu ra là:

\[
\boxed{
H_{\mathrm{out}}=
\left\lfloor
\frac{H+2P-D(K-1)-1}{S}+1
\right\rfloor.
}
\]

Chiều rộng tính tương tự. Effective kernel size là:

\[
K_{\mathrm{eff}}=D(K-1)+1.
\]

Với convolution thường \(D=1\), công thức rút gọn thành:

\[
H_{\mathrm{out}}=
\left\lfloor\frac{H+2P-K}{S}\right\rfloor+1.
\]

Trong PyTorch, tham số Conv2d là input channels, output channels, kernel_size, stride, padding, dilation và groups. Padding có thể là số nguyên hoặc tuple; chế độ padding chuỗi như same cần xem giới hạn của stride và phiên bản API đang dùng.

### 3.2. Ví dụ tính tay

Input 32×32, kernel 5×5, stride 1, padding 0:

\[
H_{\mathrm{out}}=\frac{32-5}{1}+1=28.
\]

Input 32×32, kernel 3×3, stride 1, padding 1:

\[
H_{\mathrm{out}}=\frac{32+2-3}{1}+1=32.
\]

Input 32×32, kernel 3×3, stride 2, padding 1:

\[
H_{\mathrm{out}}=
\left\lfloor\frac{32+2-3}{2}\right\rfloor+1
=16.
\]

Một convolution 3×3, stride 1, padding 1 giữ nguyên H/W; nó thay đổi số kênh theo số output channels. Stride 2 thường giảm kích thước gần một nửa, nhưng công thức floor có thể làm kích thước lẻ lệch khác một đơn vị.

### 3.3. Pooling

Max pooling lấy giá trị lớn nhất trong vùng, average pooling lấy trung bình. Pooling không có bộ lọc học như convolution chuẩn; nó tổng hợp phản hồi trong vùng cục bộ.

Ví dụ MaxPool2d kernel 2, stride 2 thường biến feature map 32×32 thành 16×16. Pooling giảm độ phân giải không gian và chi phí ở các tầng sau, đồng thời làm biểu diễn bớt nhạy với dịch chuyển nhỏ trong vùng pooling.

Pooling cũng có mặt trái: nó có thể loại bỏ vị trí chính xác hoặc chi tiết nhỏ. Với segmentation, keypoint và detection, giảm độ phân giải quá mạnh có thể làm mất cấu trúc cần dự đoán; decoder/skip connections hoặc feature pyramid có thể giúp phục hồi thông tin đa tỉ lệ.

### 3.4. Padding và biên ảnh

Không padding (valid) làm feature map nhỏ dần. Padding thêm giá trị ở biên, thường là 0, để kiểm soát kích thước hoặc giữ thông tin vùng biên. Padding không tạo thêm dữ liệu thật; nó đưa một giả định về phần nằm ngoài ảnh.

Với ảnh nhỏ, dùng nhiều convolution valid liên tiếp có thể làm feature map co rất nhanh. Với ảnh lớn, padding same hoặc padding thủ công thường giúp giữ độ phân giải qua một block.

## 4. Số tham số và chi phí convolution

### 4.1. Số tham số

Với convolution chuẩn, kernel \(K_h\times K_w\), \(C_{\mathrm{in}}\) input channels và \(C_{\mathrm{out}}\) output channels:

\[
\boxed{
P=K_hK_wC_{\mathrm{in}}C_{\mathrm{out}}+C_{\mathrm{out}}
}
\]

nếu dùng bias. Nếu bias=False, bỏ số hạng \(C_{\mathrm{out}}\).

Ví dụ Conv2d 3→64, kernel 3×3, có bias:

\[
P=3\times3\times3\times64+64=1\,792.
\]

Nếu flatten ảnh 224×224×3 và dùng Linear tới 64 neuron, số tham số là:

\[
150\,528\times64+64=9\,633\,856.
\]

Sự khác biệt lớn đến từ việc convolution dùng kernel nhỏ được chia sẻ tại mọi vị trí.

### 4.2. FLOPs và kích thước feature map

Số tham số không cho biết toàn bộ chi phí tính toán. Một convolution có output \(H_o\times W_o\times C_o\) cần xấp xỉ:

\[
\mathrm{MACs}=H_oW_oC_o(K_hK_wC_i)
\]

phép multiply-accumulate (MACs), bỏ qua bias. Nếu một MAC được tính là hai FLOPs (một phép nhân và một phép cộng), FLOPs xấp xỉ \(2\times\mathrm{MACs}\). Một số công cụ báo MACs, số khác báo FLOPs; cần ghi quy ước.

Ví dụ cùng một kernel 3×3, 64→64, số tham số cố định theo H/W nhưng chi phí tính toán tăng theo diện tích feature map. Vì vậy tầng đầu ở độ phân giải cao có thể tốn compute đáng kể dù số kênh ít.

### 4.3. Parameter memory không phải inference memory

Số tham số nhân bytes mỗi phần tử chỉ ước lượng dung lượng weights. Runtime còn có activation, input/output, workspace và buffer. Training thường cần thêm gradient và optimizer states; Adam có thể giữ moment bậc một và hai cho tham số.

Khi so kiến trúc, nên báo ít nhất:
- số tham số;
- MACs/FLOPs với input shape cố định;
- peak memory trong workload cụ thể;
- latency/throughput trên phần cứng mục tiêu;
- chất lượng nhiệm vụ.

## 5. LeNet-5: CNN cho chữ số viết tay

**LeNet-5** gắn với công trình của Yann LeCun và cộng sự về nhận dạng chữ viết tay, được công bố rộng rãi vào cuối thập niên 1990. Nó minh họa một CNN nhỏ với convolution, subsampling và các tầng kết nối đầy đủ. Input cổ điển thường được trình bày là ảnh xám 32×32.

### 5.1. Luồng kiến trúc cổ điển

Một cách mô tả các kích thước chính của LeNet-5:

| Tầng | Phép toán | Shape không gian | Số feature maps |
| --- | --- | ---: | ---: |
| Input | Ảnh xám | 32×32 | 1 |
| C1 | Conv 5×5, stride 1, valid | 28×28 | 6 |
| S2 | Subsampling 2×2 | 14×14 | 6 |
| C3 | Conv 5×5 | 10×10 | 16 |
| S4 | Subsampling 2×2 | 5×5 | 16 |
| C5 | Conv 5×5 | 1×1 | 120 |
| F6 | Fully connected | — | 84 |
| Output | 10 lớp chữ số | — | 10 |

Trong LeNet-5 gốc, các tầng subsampling có hệ số/độ lệch học được và kết nối C3 dùng một pattern kết nối không đầy đủ giữa feature maps trước và sau. Các bản triển khai hiện đại thường thay bằng Conv2d thông thường, pooling chuẩn và Linear; chúng giữ ý tưởng tổng thể nhưng **không phải bản tái tạo từng chi tiết của kiến trúc gốc**.

Tầng C5 có kernel 5×5 trên 16 feature maps 5×5, tạo 120 giá trị 1×1. Có thể xem nó như một phép kết hợp toàn bộ vùng không gian còn lại trước các tầng phân loại.

### 5.2. Những nguyên tắc rút ra từ LeNet

- **Kernel nhỏ và kết nối cục bộ:** học đặc trưng chữ viết từ vùng lân cận.
- **Giảm độ phân giải từng bước:** subsampling giảm chi phí và tạo tính bền với dịch chuyển nhỏ.
- **Tăng số kênh khi giảm H/W:** tầng sâu có thể lưu nhiều loại đặc trưng hơn trong không gian nhỏ hơn.
- **Kết hợp convolution và fully connected:** feature map cuối được dùng cho phân loại.
- **Mô hình nhỏ:** phù hợp dữ liệu/thiết bị có tài nguyên hạn chế và dễ hiểu để học nguyên lý.

LeNet được thiết kế cho chữ số viết tay, không nên lấy nguyên xi để xử lý ảnh tự nhiên độ phân giải lớn. Input, số lớp, độ phức tạp dữ liệu và loại augmentation cần được thiết kế lại.

## 6. AlexNet: mở rộng CNN cho ImageNet

**AlexNet** tạo dấu mốc quan trọng tại ImageNet Large Scale Visual Recognition Challenge năm 2012. Kiến trúc này cho thấy CNN sâu hơn, ReLU, GPU training và augmentation có thể đem lại bước tiến lớn trên phân loại ảnh quy mô lớn.

### 6.1. Cấu trúc tổng quát

AlexNet thường được tóm tắt là **5 convolutional layers + 3 fully connected layers**. Một cấu hình minh họa phổ biến:

| Khối | Cấu hình khái quát | Vai trò |
| --- | --- | --- |
| Conv1 | 96 filters 11×11, stride 4 | Nhận đặc trưng thô ở vùng lớn, giảm H/W nhanh |
| Pool1 | MaxPool 3×3, stride 2 | Giảm độ phân giải |
| Conv2 | 256 filters 5×5, padding phù hợp | Học tổ hợp đặc trưng sâu hơn |
| Pool2 | MaxPool 3×3, stride 2 | Giảm kích thước |
| Conv3 | 384 filters 3×3 | Tăng biểu diễn ở độ phân giải còn lại |
| Conv4 | 384 filters 3×3 | Kết hợp feature maps |
| Conv5 | 256 filters 3×3 | Đặc trưng cấp cao |
| Pool3 | MaxPool 3×3, stride 2 | Chuẩn bị cho classifier |
| FC | 4096 → 4096 → số lớp | Phân loại |

Chi tiết kích thước chính xác phụ thuộc cách biểu diễn input/crop/padding. Bản mô tả phổ biến dùng crop 224×224 hoặc input 227×227 trong các sơ đồ triển khai; khi tính shape phải lấy đúng convention của implementation đang xét.

### 6.2. ReLU và tối ưu

AlexNet sử dụng ReLU thay cho các activation sigmoid/tanh phổ biến trước đó ở các tầng ẩn:

\[
\operatorname{ReLU}(x)=\max(0,x).
\]

ReLU tính đơn giản và không bão hòa ở phía dương như sigmoid/tanh, giúp tối ưu mạng sâu hiệu quả hơn trong thiết lập đó. Nó vẫn có thể tạo neuron chết nếu một đơn vị luôn nhận đầu vào âm; learning rate và phân phối activation vẫn quan trọng.

### 6.3. Các kỹ thuật đáng chú ý

- **Data augmentation:** random crops và horizontal flips tạo biến thiên hình học; color PCA perturbation được dùng để thay đổi màu theo một mô hình nhiễu cụ thể.
- **Dropout:** được dùng ở các fully connected layers để giảm overfitting.
- **Local Response Normalization (LRN):** một dạng chuẩn hóa đáp ứng giữa các kênh, có vai trò lịch sử trong kiến trúc; nhiều CNN hiện đại dùng BatchNorm hoặc không dùng LRN.
- **Overlapping max pooling:** pooling 3×3 stride 2 làm vùng pooling chồng lấn.
- **GPU training:** kiến trúc ban đầu được thiết kế để huấn luyện trên hai GPU; một số convolution dùng nhóm kết nối (grouped convolution) theo phân chia GPU.
- **ReLU:** tăng tốc hội tụ thực nghiệm so với các activation bão hòa trong thiết lập được báo cáo.

Không phải mọi kỹ thuật trên đều là yêu cầu của CNN hiện đại. Chúng giải thích bối cảnh lịch sử và tradeoff của AlexNet.

### 6.4. Ý nghĩa và giới hạn

AlexNet chứng minh rằng tăng năng lực mô hình, dữ liệu lớn, GPU và regularization có thể kết hợp để cải thiện mạnh chất lượng nhận dạng ảnh. Tuy nhiên:
- Kernel đầu 11×11 stride 4 làm mất độ phân giải sớm hơn nhiều thiết kế hiện đại.
- Hai fully connected layers 4096 chiều có số tham số lớn.
- LRN thường không phải lựa chọn mặc định trong kiến trúc hiện đại.
- Thiết kế ImageNet classification không tự động phù hợp segmentation, detection hoặc thiết bị edge.

## 7. VGG: độ sâu thông qua các kernel 3×3

**VGG** (Visual Geometry Group, Oxford) nổi bật với cách thiết kế đơn giản và có hệ thống: xếp chồng nhiều convolution 3×3, xen kẽ max pooling để giảm kích thước không gian. Các cấu hình nổi tiếng là VGG-16 và VGG-19.

### 7.1. Cấu hình VGG-16

VGG-16 có 13 convolution layers và 3 fully connected layers, tổng cộng 16 tầng có trọng số theo cách đếm truyền thống:

| Block | Số convolution | Channels | Pooling sau block |
| --- | ---: | ---: | --- |
| 1 | 2 | 64 | 2×2, stride 2 |
| 2 | 2 | 128 | 2×2, stride 2 |
| 3 | 3 | 256 | 2×2, stride 2 |
| 4 | 3 | 512 | 2×2, stride 2 |
| 5 | 3 | 512 | 2×2, stride 2 |
| Classifier | 3 Linear | — | 4096 → 4096 → số lớp |

Với input 224×224, các block giữ nguyên kích thước không gian trong convolution 3×3 padding 1, sau mỗi max pooling kích thước giảm một nửa:

\[
224\to112\to56\to28\to14\to7.
\]

Sau block 5, feature map là 7×7×512. Classifier truyền thống flatten rồi dùng fully connected layers. Chính phần classifier này góp phần lớn vào số tham số của VGG-16.

### 7.2. VGG-19

VGG-19 có 16 convolution layers và 3 fully connected layers. Số convolution trong 5 block lần lượt là 2, 2, 4, 4, 4. Cả VGG-16 và VGG-19 đều dùng kernel 3×3 cho convolution và pooling 2×2 theo cấu hình tiêu chuẩn.

VGG-19 sâu hơn, thường có số tham số lớn hơn và chi phí tính toán cao hơn VGG-16. Nhiều tầng hơn không tự động đảm bảo tốt hơn trên mọi dataset; cần xem dữ liệu, pretrained weights, compute và mục tiêu.

### 7.3. Vì sao xếp chồng 3×3?

Hai convolution 3×3 stride 1 liên tiếp có receptive field lý thuyết tương đương 5×5; ba tầng 3×3 tương đương 7×7 (bỏ qua pooling/stride ở giữa).

Với cùng số kênh \(C\), một convolution 5×5 có \(25C^2\) trọng số cho mỗi cặp input/output channels, trong khi hai convolution 3×3 có khoảng \(2\times9C^2=18C^2\). Ba convolution 3×3 có \(27C^2\), trong khi một convolution 7×7 có \(49C^2\).

Xếp chồng nhiều tầng nhỏ:
- tạo thêm activation phi tuyến giữa các convolution;
- có thể giảm số tham số so với một kernel lớn có receptive field tương đương;
- cho phép xây dựng biểu diễn sâu, phân cấp.

Nhưng nhiều tầng cũng tăng số lần tính toán, memory activation, thời gian truyền dữ liệu và khó tối ưu hơn nếu không có thiết kế phù hợp. So sánh tham số trên giả định số kênh không đổi; nếu channel width thay đổi, phải tính lại.

### 7.4. Đặc điểm và giới hạn của VGG

**Ưu điểm:**
- Cấu trúc đều đặn, dễ hiểu, dễ thay đổi số block.
- Feature maps phân cấp hữu ích cho transfer learning.
- Là baseline mạnh và dễ tái tạo cho nhiều bài toán thị giác.

**Hạn chế:**
- VGG-16/19 có số tham số lớn (VGG-16 thường khoảng 138 triệu tham số với classifier ImageNet tiêu chuẩn).
- Fully connected classifier truyền thống tiêu tốn nhiều tham số.
- Convolution 3×3 dày đặc ở độ phân giải cao tạo chi phí FLOPs đáng kể.
- Không có skip connections trong thiết kế VGG gốc; tối ưu mạng rất sâu có thể khó hơn các kiến trúc residual sau này.
- Không nên mặc định cần dùng classifier 4096 chiều cho mọi bài toán transfer learning; thay head bằng pooling và classifier nhỏ có thể giảm mạnh kích thước.

## 8. So sánh LeNet, AlexNet và VGG

| Thuộc tính | LeNet-5 | AlexNet | VGG-16/19 |
| --- | --- | --- | --- |
| Bối cảnh | Chữ số/chữ viết tay | ImageNet quy mô lớn | ImageNet và feature transfer |
| Đầu vào thường minh họa | 32×32 grayscale | RGB crop khoảng 224/227 | RGB 224×224 |
| Convolution | Ít tầng, feature maps nhỏ | 5 conv, kernel đầu lớn | 13 hoặc 16 conv, chủ yếu 3×3 |
| Activation lịch sử | Tanh/sigmoid-like | ReLU | ReLU |
| Downsampling | Subsampling | Stride lớn và max pooling | Max pooling giữa block |
| Classifier | Fully connected nhỏ | FC 4096, 4096, class | FC 4096, 4096, class |
| Regularization/normalization | Thiết kế nhỏ, subsampling | Augmentation, dropout, LRN | Augmentation, dropout trong classifier |
| Điểm nhấn | CNN gọn, chia sẻ trọng số | GPU, ReLU, quy mô dữ liệu | Độ sâu từ nhiều kernel 3×3 |
| Hạn chế chính | Không đủ năng lực cho nhiều ảnh tự nhiên phức tạp | Downsampling sớm, FC lớn | Rất nhiều tham số và compute |

Lịch sử không phải một cuộc đua chỉ tăng số tầng. Mỗi kiến trúc phản ánh điều kiện dữ liệu, phần cứng và cách tối ưu của thời kỳ đó. Các nguyên tắc vẫn có giá trị: receptive field, resolution, parameter sharing, regularization, feature hierarchy và compute budget.

## 9. Receptive field: một neuron nhìn thấy bao nhiêu vùng ảnh?

Receptive field lý thuyết là vùng input có thể ảnh hưởng tới một vị trí feature ở tầng hiện tại. Nó tăng theo kernel, stride và dilation.

Đặt:
- \(r_l\): kích thước receptive field tại tầng \(l\);
- \(j_l\): khoảng cách giữa hai vị trí feature liền kề ở tầng \(l\), quy về pixel input;
- \(k_l\): kernel size;
- \(s_l\): stride;
- \(d_l\): dilation.

Khởi tạo \(r_0=1,\ j_0=1\), sau một tầng:

\[
r_l=r_{l-1}+(k_l-1)d_lj_{l-1},
\]

\[
j_l=j_{l-1}s_l.
\]

### 9.1. Ví dụ ba convolution 3×3

Giả sử ba convolution liên tiếp, mỗi tầng stride 1, dilation 1:

- Ban đầu: \(r_0=1\).
- Sau conv1: \(r_1=1+(3-1)\times1=3\).
- Sau conv2: \(r_2=3+2=5\).
- Sau conv3: \(r_3=5+2=7\).

Vậy receptive field lý thuyết là 7×7. Nếu giữa các convolution có pooling stride 2, jump \(j\) tăng và các tầng sau mở rộng receptive field nhanh hơn.

### 9.2. Receptive field lý thuyết và effective receptive field

Receptive field lý thuyết là vùng có đường truyền ảnh hưởng tới neuron. Trong mạng đã học, mức ảnh hưởng thực tế (effective receptive field) thường tập trung mạnh ở một phần vùng đó và phụ thuộc trọng số, dữ liệu, activation. Do đó, chỉ tính receptive field không cho biết mô hình thực sự dùng mọi pixel trong vùng với mức độ như nhau.

### 9.3. Chọn receptive field theo nhiệm vụ

- Nhận diện texture nhỏ có thể cần giữ độ phân giải cao và receptive field cục bộ.
- Phân loại toàn ảnh cần kết hợp ngữ cảnh rộng hơn.
- Detection vật thể lớn/nhỏ cần đặc trưng đa tỉ lệ.
- Segmentation cần cả ngữ cảnh toàn cục và vị trí biên chi tiết.

Tăng kernel hoặc thêm pooling có thể mở rộng receptive field nhưng làm mất chi tiết không gian; dilation có thể tăng receptive field mà không tăng số tham số kernel, nhưng có thể tạo pattern lấy mẫu thưa nếu dùng quá mức.

## 10. Các nguyên tắc thiết kế CNN hiện đại

### 10.1. Kernel size

- 3×3 là lựa chọn phổ biến vì cân bằng vùng cục bộ, chi phí và khả năng xếp chồng.
- 1×1 convolution trộn thông tin giữa channels tại từng vị trí, thay đổi số kênh mà không trộn trực tiếp vị trí lân cận.
- 5×5 hoặc 7×7 có thể hữu ích khi cần vùng nhìn rộng sớm, nhưng chi phí tăng theo diện tích kernel.
- Dilation tăng receptive field mà không tăng số phần tử kernel, đổi lại lấy mẫu thưa.

Không có kernel tốt nhất độc lập với resolution, task và compute.

### 10.2. Số kênh (width)

Tăng output channels cho phép lưu nhiều loại feature maps hơn, nhưng số tham số convolution chuẩn tăng tuyến tính theo \(C_{\mathrm{out}}\) và đồng thời phụ thuộc \(C_{\mathrm{in}}\). Nếu tăng gấp đôi cả input và output channels, số trọng số convolution xấp xỉ tăng gấp bốn.

Thiết kế phổ biến là tăng channels khi giảm H/W qua các stage. Điều này giữ một lượng biểu diễn tăng lên khi feature map nhỏ hơn, nhưng không phải công thức bắt buộc.

### 10.3. Stride và downsampling

Downsampling giảm chi phí các tầng sâu và tăng jump \(j\), nhưng làm mất thông tin không gian. Có thể downsample bằng:
- convolution stride 2;
- max/average pooling stride 2;
- patch embedding hoặc stem chuyên biệt.

Chọn vị trí downsampling phải xét kích thước đối tượng và nhiệm vụ. Với vật thể nhỏ, giảm H/W quá sớm dễ làm tín hiệu biến mất.

### 10.4. Normalization và activation

BatchNorm thường được đặt sau convolution và trước ReLU trong nhiều CNN hiện đại:

~~~text
Conv -> BatchNorm -> ReLU
~~~

Đây là một pattern phổ biến, không phải cấu trúc bắt buộc của LeNet, AlexNet hay VGG gốc. BatchNorm dùng thống kê minibatch khi train và running statistics ở eval; batch quá nhỏ hoặc phân phối train/eval khác có thể gây vấn đề. GroupNorm/LayerNorm có thể phù hợp hơn trong một số điều kiện.

ReLU đơn giản, hiệu quả; LeakyReLU/SiLU/GELU là các lựa chọn khác tùy kiến trúc. Không nên thay activation chỉ vì tên gọi hiện đại mà không có ablation.

### 10.5. Global average pooling và classifier head

Thay vì flatten toàn bộ feature map 7×7×512 thành vector rất lớn rồi dùng Linear 4096, có thể dùng Global Average Pooling:

\[
z_c=\frac{1}{HW}\sum_{i=1}^{H}\sum_{j=1}^{W}X_{cij}.
\]

Mỗi channel được trung bình trên không gian, tạo vector có số chiều bằng số channels. Sau đó dùng Linear nhỏ để dự đoán lớp. Điều này giảm số tham số classifier đáng kể, nhưng có thể làm mất thông tin vị trí chi tiết; không phải lúc nào cũng phù hợp với detection/segmentation.

### 10.6. Grouped và depthwise separable convolution

Convolution nhóm (groups = \(g\)) chia channels thành \(g\) nhóm độc lập. Số tham số:

\[
P=\frac{K_hK_wC_{\mathrm{in}}C_{\mathrm{out}}}{g}
+C_{\mathrm{out}}
\]

nếu có bias và số channels chia hết cho groups. Depthwise convolution là trường hợp groups = \(C_{\mathrm{in}}\), thường tạo một hoặc nhiều filter cho từng input channel; pointwise 1×1 convolution sau đó trộn channels.

Depthwise separable convolution có thể giảm MACs đáng kể, được dùng trong kiến trúc mobile như MobileNet. Nhưng tốc độ thực tế còn phụ thuộc kernel implementation, memory bandwidth và phần cứng; ít FLOPs không luôn đồng nghĩa latency thấp hơn.

## 11. Từ kiến trúc lịch sử tới lựa chọn backbone cho tác vụ

| Tác vụ | Đặc điểm cần quan tâm | Gợi ý thiết kế |
| --- | --- | --- |
| Image classification | Ngữ cảnh toàn ảnh, phân biệt lớp | Backbone phân cấp, global pooling, classifier head |
| Object detection | Vị trí, kích thước nhiều tỉ lệ | Feature pyramid, high-resolution stages, detection head |
| Semantic segmentation | Biên và ngữ cảnh pixel | Encoder-decoder, skip connections, multi-scale features |
| Keypoint/pose | Vị trí chính xác | Giữ feature map độ phân giải cao hoặc decoder phù hợp |
| Medical imaging | Vật thể nhỏ, cấu trúc và domain shift | Kiểm tra resolution, crop, augmentation, split theo bệnh nhân |
| Edge/mobile vision | Latency, memory, power | Mobile-friendly blocks, quantization-aware design, profiling |
| Transfer learning | Dữ liệu gán nhãn ít | Backbone pretrained, fine-tune có kiểm soát |

LeNet, AlexNet và VGG chủ yếu được trình bày như kiến trúc CNN cho phân loại. Khi chuyển sang detection/segmentation, head và cách kết hợp feature maps cần thay đổi. Không nên dùng accuracy classification làm bằng chứng đầy đủ cho chất lượng segmentation hoặc localization.

## 12. Ví dụ PyTorch: CNN kiểu LeNet cho ảnh 32×32

Ví dụ sau là **LeNet-style CNN hiện đại**, không tái tạo chính xác LeNet-5 gốc. Nó dùng Conv2d, ReLU, MaxPool2d và Linear để minh họa shape và vòng forward. Input là ảnh RGB 32×32, ví dụ cho CIFAR-like dataset; với ảnh xám, đổi input channels từ 3 thành 1.

~~~python
import torch
from torch import nn


class LeNetStyle(nn.Module):
    def __init__(self, in_channels=3, num_classes=10):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(in_channels, 6, kernel_size=5),  # 32 -> 28
            nn.ReLU(),
            nn.MaxPool2d(kernel_size=2, stride=2),     # 28 -> 14
            nn.Conv2d(6, 16, kernel_size=5),           # 14 -> 10
            nn.ReLU(),
            nn.MaxPool2d(kernel_size=2, stride=2),     # 10 -> 5
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(16 * 5 * 5, 120),
            nn.ReLU(),
            nn.Linear(120, 84),
            nn.ReLU(),
            nn.Linear(84, num_classes),
        )

    def forward(self, x):
        x = self.features(x)
        return self.classifier(x)


model = LeNetStyle(in_channels=3, num_classes=10)
x = torch.randn(8, 3, 32, 32)
logits = model(x)

assert logits.shape == (8, 10)
~~~

### 12.1. Tính shape

- Input: [8, 3, 32, 32].
- Conv 5×5 valid: [8, 6, 28, 28].
- Pool 2×2 stride 2: [8, 6, 14, 14].
- Conv 5×5 valid: [8, 16, 10, 10].
- Pool 2×2 stride 2: [8, 16, 5, 5].
- Flatten: [8, 400].
- Linear: [8, 120] → [8, 84] → [8, 10].

Kích thước batch 8 không ảnh hưởng số tham số; nó chỉ thay đổi số mẫu chạy qua model.

### 12.2. Vòng train tối thiểu

~~~python
import torch.nn.functional as F

optimizer = torch.optim.SGD(
    model.parameters(), lr=0.01, momentum=0.9
)

images = torch.randn(8, 3, 32, 32)
labels = torch.randint(0, 10, (8,), dtype=torch.long)

model.train()
optimizer.zero_grad(set_to_none=True)
logits = model(images)
loss = F.cross_entropy(logits, labels)
loss.backward()
optimizer.step()
~~~

Model trả **logits thô**. CrossEntropyLoss/F.cross_entropy đã xử lý log-softmax nội bộ; không cần softmax trước loss. Nhãn class index có dtype long và shape [B].

## 13. Ví dụ PyTorch: VGG-style blocks

Một block VGG thường gồm nhiều convolution 3×3 padding 1 và ReLU, sau đó max pooling 2×2. Ví dụ sau dùng số channels nhỏ hơn VGG ImageNet để minh họa nguyên lý và tiết kiệm tài nguyên:

~~~python
from torch import nn


class VGGBlock(nn.Module):
    def __init__(self, in_channels, out_channels, num_convs):
        super().__init__()
        layers = []
        for index in range(num_convs):
            current_in = in_channels if index == 0 else out_channels
            layers.extend([
                nn.Conv2d(
                    current_in, out_channels,
                    kernel_size=3, stride=1, padding=1
                ),
                nn.ReLU(inplace=True),
            ])
        layers.append(nn.MaxPool2d(kernel_size=2, stride=2))
        self.block = nn.Sequential(*layers)

    def forward(self, x):
        return self.block(x)


class SmallVGG(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.features = nn.Sequential(
            VGGBlock(3, 32, 2),
            VGGBlock(32, 64, 2),
            VGGBlock(64, 128, 3),
        )
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.classifier = nn.Linear(128, num_classes)

    def forward(self, x):
        x = self.features(x)
        x = self.pool(x).flatten(1)
        return self.classifier(x)


model = SmallVGG(num_classes=10)
logits = model(torch.randn(4, 3, 64, 64))
assert logits.shape == (4, 10)
~~~

Đây là VGG-inspired model nhỏ, không phải VGG-16/19 chuẩn. AdaptiveAvgPool2d cho phép classifier nhận vector 128 chiều sau khi tổng hợp không gian, giảm số tham số so với fully connected 4096 chiều của cấu hình VGG cổ điển.

## 14. Kiểm tra kiến trúc và benchmark công bằng

### 14.1. Kiểm tra shape trước khi train

Một lỗi phổ biến là Linear layer nhận sai số đầu vào do tính nhầm H/W sau pooling. Có thể in shape:

~~~python
def inspect_shapes(model, x):
    model.eval()
    with torch.inference_mode():
        for name, module in model.named_children():
            x = module(x)
            print(name, tuple(x.shape))
    return x
~~~

Hàm này chỉ hiển thị các child modules cấp cao nhất; với module lồng nhau, dùng forward hooks hoặc in shape trong forward để quan sát từng tầng. Luôn thử một batch nhỏ trước khi khởi động training dài.

### 14.2. Đếm tham số

~~~python
def count_parameters(model):
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(
        p.numel() for p in model.parameters()
        if p.requires_grad
    )
    return {
        "total": total,
        "trainable": trainable,
        "non_trainable": total - trainable,
    }
~~~

Đếm tham số không bao gồm mọi buffer trong state_dict; BatchNorm running statistics là ví dụ buffer. Khi báo model size, nên bổ sung file artifact thực tế.

### 14.3. Thiết kế ablation LeNet-style, AlexNet-style và VGG-style

Để so kiến trúc, giữ cố định:

- train/validation/test split và preprocessing;
- input resolution, số lớp, metric và cách tổng hợp;
- optimizer, learning-rate tuning budget, batch/effective batch;
- số seed và ngân sách compute;
- chính sách augmentation và early stopping;
- protocol latency/memory nếu có đánh giá triển khai.

Có thể thay đổi một nhóm yếu tố mỗi thí nghiệm:
- kernel đầu tiên 11×11 so với 3×3;
- pooling sớm so với downsampling theo stage;
- số convolution trong block;
- width/channel multiplier;
- classifier flatten-FC so với global average pooling;
- pretrained so với training from scratch.

Nếu kiến trúc có input resolution hoặc số FLOPs rất khác, cần báo metric cùng compute/time. Không kết luận VGG “tốt hơn” chỉ vì nó có nhiều tham số hơn mà không so ngân sách và dữ liệu phù hợp.

## 15. Các lỗi thường gặp khi thiết kế CNN

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tính sai output shape | Linear nhận sai số chiều hoặc runtime error | Tính công thức H/W, chạy dummy forward |
| Flatten quá sớm | Mất cấu trúc không gian và tăng tham số | Giữ feature maps qua nhiều tầng convolution |
| Downsample quá mạnh | Mất vật thể nhỏ/biên | Giữ high-resolution features hoặc dùng decoder |
| Kernel lớn ở nhiều tầng | Tăng tham số và compute | Thử xếp chồng 3×3, đo tradeoff |
| Tăng channels đồng loạt | Parameter/MACs tăng nhanh | Tăng width có chọn lọc, profiling |
| Dùng softmax trước CrossEntropyLoss | Tối ưu sai thang logits và giảm ổn định số | Truyền logits thô |
| Dùng input normalization không nhất quán | Pretrained backbone nhận phân phối khác | Dùng đúng mean/std và preprocessing của checkpoint |
| Nhầm VGG-style với VGG gốc | Báo sai kiến trúc/số tham số | Ghi rõ block config, classifier và normalization |
| Dùng accuracy cho dữ liệu mất cân bằng | Che lỗi lớp hiếm | Báo macro-F1, recall, confusion matrix |
| So latency không cùng batch/shape | Benchmark không công bằng | Cố định workload, warmup, synchronization |
| Chỉ so số tham số | Bỏ qua activation, memory và latency | Đo peak memory, FLOPs/MACs và latency thực |
| Train/validation leakage qua ảnh gần trùng | Metric quá lạc quan | Split theo nguồn/đối tượng trước augmentation |

## 16. Bài tập và tự đối chiếu

### 16.1. Đề bài

1. Input 64×64 đi qua Conv2d kernel 3, stride 2, padding 1. Tính output H/W.
2. Conv2d có 3 input channels, 32 output channels, kernel 5×5, bias=True. Tính số tham số.
3. Input 32×32 đi qua Conv 5×5 valid, MaxPool 2×2 stride 2, Conv 5×5 valid, MaxPool 2×2 stride 2. Tính H/W sau mỗi tầng.
4. LeNet-style ở mục 12 có feature map cuối 16×5×5. Flatten có bao nhiêu phần tử? Vì sao batch size không nằm trong in_features?
5. Hai convolution 3×3 stride 1 liên tiếp có receptive field lý thuyết bao nhiêu? Ba tầng có receptive field bao nhiêu?
6. So sánh số trọng số cho một cặp input/output channels của một convolution 5×5 với hai convolution 3×3, giả sử số kênh trung gian bằng nhau và bỏ qua bias.
7. VGG-16 có bao nhiêu convolution layers và bao nhiêu fully connected layers trong cấu hình ImageNet truyền thống?
8. Tại sao AlexNet sử dụng ReLU có lợi trong bối cảnh mạng sâu của nó? ReLU có nhược điểm nào?
9. Vì sao một convolution 3×3 stride 1 padding 1 giữ nguyên H/W? Điều gì xảy ra nếu stride đổi thành 2?
10. Một mô hình classification đạt accuracy cao nhưng detection box kém. Vì sao không thể dùng accuracy classification để kết luận detection tốt?
11. Một CNN có 20 triệu tham số FP32. Ước lượng raw weight size theo MB và MiB. Đây có phải peak VRAM?
12. Một VGG-style model thay classifier FC lớn bằng Global Average Pooling. Lợi ích và thông tin có thể mất là gì?

### 16.2. Tự đối chiếu

1. \(H_o=\lfloor(64+2-3)/2\rfloor+1=\lfloor63/2\rfloor+1=32\). Output 32×32.
2. \(5\times5\times3\times32+32=2\,432\) tham số.
3. 32 → Conv valid 5×5: 28 → Pool 2: 14 → Conv valid 5×5: 10 → Pool 2: 5. Cuối 5×5.
4. \(16\times5\times5=400\) phần tử mỗi mẫu. Batch là chiều số lượng mẫu, Linear xử lý cùng một phép biến đổi cho mỗi mẫu nên không nằm trong in_features.
5. Hai tầng: \(1+2+2=5\), receptive field 5×5. Ba tầng: \(1+2+2+2=7\), receptive field 7×7.
6. Một 5×5: \(25C^2\). Hai 3×3: \(18C^2\). Hai tầng 3×3 dùng ít hơn 28% trọng số theo giả định kênh bằng nhau, đồng thời có thêm một activation phi tuyến nếu đặt giữa hai tầng.
7. 13 convolution và 3 fully connected, tổng 16 tầng có trọng số.
8. ReLU đơn giản, gradient không bão hòa ở phía dương và hỗ trợ tối ưu nhanh trong thiết lập AlexNet. Nhược điểm: neuron có thể chết nếu luôn nhận đầu vào âm; activation cũng không bị chặn trên.
9. Công thức với H=H_in, K=3, P=1, S=1 cho H_out=H. Khi S=2, kích thước giảm xấp xỉ một nửa (với input 32 cho output 16).
10. Classification chỉ dự đoán lớp ảnh; detection còn cần vị trí, kích thước và matching bounding boxes theo IoU. Accuracy không đo localization.
11. \(20\,000\,000\times4=80\,000\,000\) bytes = 80 MB ≈ 76,3 MiB. Không; peak VRAM còn gồm activation, workspace, input/output và runtime.
12. Global Average Pooling giảm số tham số classifier và có thể giảm overfitting/size; đổi lại nó gộp thông tin không gian và có thể làm mất vị trí chi tiết hữu ích cho nhiệm vụ localization.

## 17. Checklist thiết kế và đánh giá CNN

- [ ] Xác định input channels, resolution, task và cấu trúc nhãn trước khi chọn backbone.
- [ ] Tính shape sau từng convolution/pooling bằng công thức hoặc dummy forward.
- [ ] Tính số tham số, MACs/FLOPs với quy ước rõ ràng.
- [ ] Xem receptive field, downsampling và kích thước đối tượng cần nhận diện.
- [ ] Chọn kernel, stride, padding và channels theo ngân sách và nhiệm vụ.
- [ ] Phân biệt kiến trúc gốc với biến thể hiện đại (BatchNorm, GAP, classifier head).
- [ ] Kiểm tra normalization phù hợp, nhất là khi dùng pretrained weights.
- [ ] Dùng logits thô với CrossEntropyLoss; kiểm tra shape/dtype của labels.
- [ ] Đánh giá metric phù hợp và theo lớp/nhóm, không chỉ accuracy.
- [ ] So sánh kiến trúc trên cùng split, augmentation, tuning budget và nhiều seed.
- [ ] Đo latency, throughput, peak memory và artifact size trên phần cứng triển khai.
- [ ] Ghi rõ giới hạn của kết quả và không suy rộng từ classification sang detection/segmentation.

**Kết luận:** LeNet cho thấy sức mạnh của kết nối cục bộ và chia sẻ trọng số trong một CNN gọn; AlexNet minh họa vai trò của ReLU, GPU, augmentation và quy mô dữ liệu; VGG cho thấy cách xây dựng mạng sâu bằng các convolution 3×3 lặp lại. Từ ba kiến trúc này, thiết kế CNN có thể được xem như bài toán cân bằng **receptive field, độ phân giải, số kênh, độ sâu, số tham số và chi phí tính toán**. Không có cấu hình tốt nhất cho mọi ảnh: lựa chọn đúng phải được kiểm chứng bằng metric nhiệm vụ và benchmark trong điều kiện triển khai.
