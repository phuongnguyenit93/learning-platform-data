# So sánh inductive bias của CNN và Transformer

Khi thiết kế mô hình thị giác máy tính, hai họ kiến trúc thường được đặt cạnh nhau là **Convolutional Neural Network (CNN)** và **Vision Transformer (ViT)**. Cả hai đều có thể học đặc trưng từ ảnh và giải quyết các bài toán như phân loại, phát hiện đối tượng, phân đoạn hoặc nhận diện. Tuy nhiên, chúng đưa vào mô hình những giả định cấu trúc khác nhau. Các giả định đó được gọi là **inductive bias** và ảnh hưởng đến cách mô hình học, lượng dữ liệu cần thiết, khả năng khái quát hóa và chi phí tính toán.

CNN thiên về quan hệ cục bộ, chia sẻ bộ lọc theo vị trí và xây dựng biểu diễn phân cấp qua nhiều tầng. Transformer thị giác thường biến ảnh thành chuỗi patch token rồi dùng self-attention để học quan hệ giữa các vùng; nếu không bổ sung cấu trúc, nó có ít giả định về tính cục bộ hơn. Sự khác biệt này không có nghĩa CNN chỉ nhìn gần hay Transformer luôn hiểu toàn cảnh ngay từ đầu: receptive field của CNN có thể mở rộng tới toàn ảnh, còn Transformer có thể được bổ sung convolution, cửa sổ attention hoặc positional bias.

Bài thuộc chương **Kiến trúc thị giác** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích inductive bias và phân biệt nó với năng lực biểu diễn hay số lượng tham số.
- Phân tích locality, weight sharing, translation equivariance và hierarchical features trong CNN.
- Mô tả patch embedding, positional encoding và self-attention trong ViT.
- So sánh khả năng học quan hệ cục bộ/toàn cục, độ phức tạp tính toán và yêu cầu dữ liệu.
- Nhận diện các biến thể lai như ConvNeXt, hybrid ViT và Swin Transformer.
- Thiết kế thí nghiệm so sánh công bằng CNN và Transformer cho một nhiệm vụ thị giác cụ thể.

## 1. Inductive bias là gì?

**Inductive bias** là tập hợp các giả định hoặc thiên hướng được đưa vào một thuật toán học để thuật toán có thể suy rộng từ dữ liệu huấn luyện sang những trường hợp chưa quan sát. Khi dữ liệu hữu hạn, có rất nhiều hàm có thể khớp các ví dụ huấn luyện; inductive bias ảnh hưởng đến loại lời giải mà mô hình dễ tìm thấy hơn.

Ví dụ, khi nhìn ảnh con mèo, ta thường kỳ vọng một cạnh hoặc một hoa văn nhỏ vẫn là đặc trưng hữu ích dù nó xuất hiện ở góc trái hay góc phải. Một kiến trúc có **weight sharing** và xử lý các vùng lân cận giống nhau ở nhiều vị trí đã đưa giả định này vào cấu trúc của nó. CNN là ví dụ điển hình.

Với ảnh, một số giả định thường gặp:

- **Tính cục bộ (locality):** các pixel hoặc đặc trưng gần nhau thường có quan hệ mạnh.
- **Tính tương đương tịnh tiến (translation equivariance):** dịch đầu vào thì biểu diễn đầu ra dịch theo một cách tương ứng.
- **Tính bất biến tịnh tiến (translation invariance):** thay đổi vị trí của đối tượng không làm thay đổi quyết định cuối cùng, trong phạm vi biến đổi được xét.
- **Tính phân cấp (hierarchy):** các mẫu đơn giản kết hợp thành cấu trúc phức tạp hơn qua nhiều tầng.
- **Quan hệ dài hạn (long-range dependency):** các vùng xa nhau có thể mang thông tin liên quan.
- **Tính đa tỉ lệ (multi-scale structure):** cùng một loại đối tượng có thể xuất hiện ở kích thước khác nhau.

Inductive bias không phải là bảo đảm mô hình sẽ học đúng giả định. Nó làm cho một số biểu diễn hoặc lời giải dễ học hơn, hoặc làm giảm số giả thuyết mà mô hình phải tìm kiếm. Nếu giả định không phù hợp với dữ liệu, bias quá mạnh có thể làm mô hình khó học ra quan hệ cần thiết.

### 1.1. Inductive bias khác gì model capacity?

**Model capacity** mô tả mức độ phong phú của các hàm mà mô hình có thể biểu diễn. **Inductive bias** mô tả cách kiến trúc hoặc thuật toán ưu tiên một số cấu trúc/lời giải.

Hai mô hình có số tham số gần nhau vẫn có thể có inductive bias rất khác nhau. Ngược lại, hai mô hình có cùng một loại bias có thể có dung lượng khác nhau do số tầng, độ rộng, số head hoặc kích thước kernel.

Vì vậy, không thể kết luận CNN tốt hơn Transformer chỉ từ việc CNN có ít tham số hơn, hoặc Transformer tốt hơn chỉ vì có attention. Cần xem cả kiến trúc, dữ liệu, cách tiền huấn luyện và giao thức đánh giá.

## 2. CNN đưa locality và weight sharing vào cấu trúc như thế nào?

Một convolution 2D tính đặc trưng tại vị trí không gian bằng cách áp dụng cùng một kernel lên vùng lân cận. Với một kênh đầu ra:

$$
y_{i,j}=\sum_{u=0}^{k_H-1}\sum_{v=0}^{k_W-1}
w_{u,v}\,x_{i+u,j+v}.
$$

Với nhiều kênh đầu vào và đầu ra, phép tính còn cộng theo chiều kênh và có bias.

Hai đặc điểm quan trọng:

1. **Local connectivity:** mỗi vị trí đầu ra chỉ phụ thuộc một vùng cục bộ có kích thước do kernel và dilation quyết định.
2. **Weight sharing:** cùng một bộ trọng số được dùng tại nhiều vị trí không gian.

Nhờ vậy, một bộ lọc học phát hiện cạnh dọc ở vùng này có thể phát hiện cạnh tương tự ở vùng khác. Mô hình không cần học một bộ lọc độc lập cho từng tọa độ ảnh.

### 2.1. Translation equivariance

Trong trường hợp lý tưởng, convolution với stride 1 và cách xử lý biên phù hợp có tính **tương đương tịnh tiến**: nếu dịch ảnh, feature map cũng dịch tương ứng. Có thể viết trực giác:

$$
f(T_\delta x)=T_\delta f(x),
$$

trong đó \(T_\delta\) là phép dịch theo vector \(\delta\).

Tính chất này là một lý do CNN có thể tái sử dụng bộ lọc trên nhiều vị trí. Tuy nhiên, không nên diễn giải nó như một định luật tuyệt đối cho mọi CNN:

- Padding ở biên có thể phá vỡ tương đương chính xác.
- Stride lớn hơn 1 chỉ giữ tương đương với một số dịch chuyển tương thích lưới lấy mẫu; dịch một pixel có thể không tương đương với dịch hai pixel.
- Pooling, downsampling, crop và resize có thể làm thay đổi quan hệ vị trí.
- Dữ liệu có kích thước hữu hạn và cách căn chỉnh tọa độ ảnh cũng ảnh hưởng.

### 2.2. Equivariance không phải invariance

Hai khái niệm dễ bị nhầm:

- **Equivariance:** đầu ra thay đổi có cấu trúc tương ứng với biến đổi đầu vào. Ví dụ feature map dịch theo ảnh.
- **Invariance:** đầu ra không đổi dưới biến đổi đầu vào. Ví dụ nhãn phân loại vẫn là “mèo” khi con mèo nằm ở vị trí khác.

Convolution tự thân thường tạo equivariance, không tự động tạo invariance. Pooling, global average pooling, augmentation và các tầng tổng hợp thông tin có thể làm biểu diễn cuối ít nhạy với vị trí hơn. Mức bất biến thực tế phụ thuộc cả pipeline.

### 2.3. Hierarchical feature learning

Trong CNN sâu, các tầng đầu thường học cạnh, góc hoặc texture đơn giản; các tầng sau kết hợp chúng thành bộ phận và cấu trúc phức tạp hơn. Qua stride/pooling, receptive field của neuron tăng lên và feature map giảm kích thước.

Đây là một bias phân cấp có ích cho nhiều ảnh tự nhiên: các mẫu nhỏ kết hợp thành bộ phận, bộ phận kết hợp thành đối tượng hoặc cảnh. Các kiến trúc hiện đại có thể thay pooling bằng strided convolution, residual blocks hoặc thiết kế đa tỉ lệ, nhưng vẫn thường duy trì xử lý theo vùng lân cận.

## 3. ViT đưa ảnh thành chuỗi token như thế nào?

Vision Transformer (ViT) thường chia ảnh thành các patch không chồng lấp, làm phẳng mỗi patch rồi chiếu tuyến tính thành một vector có chiều \(D\). Vector này là **patch token**.

Với ảnh kích thước \(H\times W\), patch vuông kích thước \(P\times P\), số patch là:

$$
N=\frac{H}{P}\cdot\frac{W}{P},
$$

nếu \(H\) và \(W\) chia hết cho \(P\). Mỗi patch có \(P^2C\) giá trị trước khi được chiếu thành vector \(D\) chiều, trong đó \(C\) là số kênh ảnh.

Sau patch embedding, mô hình thường cộng positional embedding vào token để biểu diễn vị trí, rồi đưa chuỗi qua các Transformer encoder blocks.

### 3.1. Vì sao cần positional information?

Self-attention không tự biết một token đến từ góc trên trái hay dưới phải. Nếu chỉ hoán vị thứ tự token mà không có positional information, phép self-attention cơ bản có tính tương đương với hoán vị token: nó xử lý nội dung token nhưng không tự gắn ý nghĩa tọa độ 2D.

ViT vì vậy thường thêm positional embedding tuyệt đối hoặc tương đối. Có thể dùng embedding học được, embedding sin/cos hoặc các dạng bias vị trí khác. Cách mã hóa vị trí ảnh hưởng đến khả năng xử lý độ phân giải mới, kích thước ảnh khác hoặc cấu trúc không gian.

### 3.2. Self-attention tạo quan hệ giữa các vùng

Với ma trận token \(X\), một attention head tính:

$$
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V,
$$

$$
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}\right)V.
$$

Mỗi query token có thể kết hợp thông tin từ nhiều key token. Với global self-attention, một patch có thể trao đổi thông tin trực tiếp với patch ở xa trong cùng một layer.

Đây là một khác biệt đáng chú ý với convolution cục bộ: CNN thường phải đi qua nhiều tầng hoặc downsampling để truyền thông tin giữa hai vùng xa; global attention tạo đường kết nối trực tiếp giữa mọi cặp token.

Tuy nhiên, global attention không có nghĩa mô hình tự động hiểu quan hệ ngữ nghĩa toàn cục. Nó vẫn phải học query/key/value phù hợp từ dữ liệu, và chất lượng phụ thuộc vào dữ liệu, vị trí, kiến trúc và tối ưu hóa.

## 4. Inductive bias của CNN và Transformer: so sánh trực tiếp

| Khía cạnh | CNN truyền thống | Vision Transformer toàn cục |
|---|---|---|
| Kết nối ban đầu | Cục bộ theo kernel | Mọi token có thể tương tác qua self-attention |
| Chia sẻ trọng số | Kernel dùng lại trên nhiều vị trí | Các projection attention/MLP dùng chung theo token, nhưng attention phụ thuộc nội dung |
| Thông tin vị trí | Được ngầm mã hóa qua cấu trúc lưới và kernel | Thường cần positional embedding/bias rõ ràng |
| Tương đương tịnh tiến | Bias mạnh từ convolution; vẫn chịu ảnh hưởng stride/padding | Không tự nhiên như CNN; phụ thuộc patching, position encoding và thiết kế |
| Quan hệ toàn cục | Tăng dần qua độ sâu, receptive field và pooling | Có thể có tương tác toàn cục trong một block |
| Phân cấp đặc trưng | Thường rõ qua downsampling và nhiều stage | ViT gốc giữ chuỗi token ở độ phân giải cố định; biến thể phân cấp tạo nhiều stage |
| Đa tỉ lệ | Thường tích hợp qua feature pyramid/stage | Cần thiết kế hierarchical/windowed hoặc decoder để có đặc trưng đa tỉ lệ |
| Tính toán chính | Tích chập trên lưới không gian | Projection tuyến tính và attention trên token |
| Thiên hướng dữ liệu | Locality và translation structure thường hữu ích với ảnh tự nhiên | Ít bias cục bộ hơn ở ViT gốc; có thể cần nhiều dữ liệu hoặc tiền huấn luyện phù hợp |

Không nên xem bảng này như ranh giới cứng. CNN hiện đại có thể dùng attention toàn cục; Transformer có thể dùng convolutional stem, relative position bias hoặc window attention. Nhiều kiến trúc hiện nay kết hợp cả hai nhóm ý tưởng.

### 4.1. CNN có thật sự chỉ nhìn cục bộ?

Một convolution layer có kernel nhỏ chỉ nhìn vùng lân cận. Nhưng khi xếp nhiều tầng, receptive field lý thuyết tăng lên; với downsampling, một neuron ở tầng sâu có thể phụ thuộc vào phần lớn hoặc toàn bộ ảnh.

Điểm khác biệt là **cách thông tin toàn cục được tổng hợp**. CNN truyền thông tin qua các tầng cục bộ nối tiếp; ViT với global attention có thể kết nối trực tiếp hai patch xa nhau trong một block. Receptive field lý thuyết của CNN cũng không đồng nghĩa mọi pixel trong vùng đó có ảnh hưởng mạnh ngang nhau.

### 4.2. Transformer có thật sự không có locality?

ViT gốc không áp đặt kernel cục bộ như CNN, nhưng có nhiều cách đưa locality vào Transformer:

- Patch embedding có thể dùng convolutional stem.
- Relative position bias làm attention phụ thuộc khoảng cách/vị trí tương đối.
- Window attention giới hạn kết nối trong các cửa sổ cục bộ.
- Shifted windows cho phép thông tin truyền giữa các cửa sổ ở các block tiếp theo.
- Một số kiến trúc dùng convolution trong feed-forward hoặc trước/sau attention.

Do đó, khi nói “Transformer ít inductive bias cục bộ hơn CNN”, cần xác định đang nói tới ViT toàn cục cơ bản hay một biến thể đã thêm cấu trúc.

## 5. Dữ liệu và khả năng khái quát hóa

Một lý do CNN hoạt động tốt trong nhiều bài toán ảnh với dữ liệu vừa phải là các giả định locality và weight sharing phù hợp với cấu trúc ảnh tự nhiên. Mô hình có thể học bộ lọc tái sử dụng ở nhiều vị trí thay vì phải tự học lại mọi mẫu cho từng tọa độ.

ViT toàn cục cơ bản có ít bias hình ảnh hơn. Điều này có thể khiến nó cần nhiều ví dụ hoặc tiền huấn luyện tốt để học các quy luật không gian hữu ích. Nhưng khi có dữ liệu lớn, pretraining và recipe phù hợp, mô hình có thể tận dụng khả năng kết hợp thông tin toàn cục linh hoạt.

### 5.1. Không có quy tắc “CNN luôn cần ít dữ liệu, ViT luôn cần nhiều dữ liệu”

Đó là một xu hướng thường thấy trong các so sánh lịch sử, không phải định luật. Kết quả thay đổi theo:

- Kích thước, độ đa dạng và chất lượng dữ liệu.
- Pretraining có giám sát, tự giám sát hoặc dữ liệu tổng hợp.
- Augmentation, regularization và distillation.
- Kích thước mô hình và số bước huấn luyện.
- Cách chọn patch size, positional encoding và kiến trúc phân cấp.
- Mức độ tương đồng giữa miền pretraining và miền downstream.

Một ViT đã được tiền huấn luyện trên tập dữ liệu lớn có thể vượt CNN được huấn luyện từ đầu trên tập nhỏ. So sánh như vậy không cô lập được tác động kiến trúc; cần báo rõ nguồn pretraining và dữ liệu được dùng.

### 5.2. Khi dữ liệu nhỏ hoặc miền chuyên biệt

Trong ảnh y tế, ảnh vệ tinh, công nghiệp hoặc dữ liệu chuyên ngành, nhãn có thể đắt và phân phối khác ảnh web. CNN có thể là baseline mạnh nhờ bias cục bộ; Transformer pretrained có thể chuyển giao tốt nếu dữ liệu tiền huấn luyện phù hợp. Một mô hình hybrid cũng là lựa chọn đáng thử.

Không nên chọn kiến trúc chỉ dựa trên số lượng ảnh. Hãy kiểm tra độ đa dạng, số đối tượng độc lập, độ lệch giữa train và deployment, chất lượng nhãn và mức domain shift.

## 6. Chi phí tính toán và độ phân giải ảnh

Giả sử ảnh có \(N\) patch token, chiều embedding \(D\), số kênh convolution \(C\) và kernel kích thước \(k\times k\).

### 6.1. Global self-attention

Ma trận attention có kích thước \(N\times N\). Chi phí phần tương tác query-key và tổng hợp value có bậc:

$$
O(N^2D).
$$

Chi phí projection Q/K/V và MLP cũng đáng kể, thường có bậc tuyến tính theo \(N\) khi \(D\) cố định, nhưng phần attention pairwise tăng theo bình phương số token.

Vì \(N\) tăng theo diện tích ảnh chia cho diện tích patch, tăng gấp đôi chiều cao và chiều rộng làm số patch tăng khoảng bốn lần; phần tính toán attention pairwise có thể tăng khoảng mười sáu lần nếu giữ nguyên patch size và embedding width.

### 6.2. Convolution

Một convolution chuẩn có chi phí gần:

$$
O(HW\,k^2C_{\mathrm{in}}C_{\mathrm{out}}).
$$

Chi phí phụ thuộc diện tích feature map, kernel và số kênh. Convolution thường tận dụng tối ưu phần cứng tốt và có thể hiệu quả với ảnh độ phân giải cao. Nhưng CNN sâu có nhiều stage, nhiều kênh và các phép toán khác; không thể suy ra latency thực chỉ từ một công thức.

### 6.3. Patch size là một lựa chọn đánh đổi

Patch nhỏ:

- Tăng số token và chi phí attention.
- Giữ chi tiết không gian tốt hơn ở bước tokenization.
- Có thể hữu ích với đối tượng nhỏ hoặc tác vụ cần biên chính xác.

Patch lớn:

- Giảm số token và chi phí attention.
- Mỗi token gộp nhiều pixel nên mất một phần chi tiết ban đầu.
- Có thể gây khó cho các tác vụ cần định vị chính xác nếu decoder không khôi phục được thông tin đủ tốt.

Ví dụ ảnh \(224\times224\):

| Patch size | Số token không gồm class token |
|---:|---:|
| 16 × 16 | 196 |
| 14 × 14 | 256 |
| 8 × 8 | 784 |
| 4 × 4 | 3.136 |

Khi giảm patch size từ 16 xuống 8, số token tăng bốn lần và số cặp token tăng xấp xỉ mười sáu lần.

### 6.4. Window attention và kiến trúc phân cấp

Các Transformer như Swin giới hạn self-attention trong các cửa sổ có số token cố định, sau đó dịch cửa sổ giữa các block để tạo giao tiếp xuyên cửa sổ. Cách này làm giảm chi phí pairwise so với global attention trên toàn bộ ảnh và tạo đặc trưng theo nhiều stage.

Đây là một ví dụ về việc đưa locality và hierarchy vào Transformer. Nó thu hẹp một phần khác biệt inductive bias với CNN, dù cơ chế kết hợp thông tin vẫn khác convolution.

## 7. Các kiến trúc thị giác tiêu biểu và cách bias được điều chỉnh

### 7.1. CNN: ResNet và ConvNeXt

**ResNet** dùng residual connections để huấn luyện mạng sâu ổn định hơn. Các block convolution tiếp tục khai thác locality và weight sharing, trong khi downsampling tạo nhiều mức receptive field.

**ConvNeXt** hiện đại hóa thiết kế CNN theo một số lựa chọn huấn luyện và block thường gặp ở Transformer, nhưng vẫn giữ convolution làm phép toán không gian chính. Nó cho thấy CNN có thể tiếp thu nhiều thực hành thiết kế mới mà không cần thay toàn bộ bằng self-attention.

### 7.2. ViT

ViT cơ bản chia ảnh thành patch, chiếu thành token, cộng positional embedding rồi dùng các Transformer encoder blocks. Global attention cho phép token trao đổi thông tin rộng, còn patch projection và position embedding quyết định cách lưới ảnh được biểu diễn.

Ở ViT gốc, token thường giữ cùng số lượng qua nhiều block; nếu cần feature pyramid cho detection/segmentation, có thể cần decoder hoặc biến thể tạo feature ở nhiều độ phân giải.

### 7.3. Swin Transformer

Swin sử dụng window-based self-attention và shifted windows. Các stage giảm số token và tăng số chiều đặc trưng, tạo biểu diễn phân cấp phù hợp hơn với tác vụ dense prediction. Locality được đưa vào rõ hơn so với global ViT.

### 7.4. Hybrid CNN-Transformer

Một kiến trúc lai có thể dùng CNN stem để trích xuất cạnh/texture và giảm kích thước, sau đó chuyển feature map thành token cho Transformer học quan hệ rộng. Cách khác là xen kẽ convolution và attention trong các block.

Hybrid có thể cân bằng bias cục bộ và quan hệ toàn cục, nhưng cũng làm kiến trúc phức tạp hơn. Cần xác định phần nào tạo lợi ích qua ablation: stem, attention, vị trí tương tác, số stage hay pretraining.

## 8. Ví dụ PyTorch: CNN và patch-based Transformer

Ví dụ dưới đây là hai mô hình nhỏ để so sánh luồng xử lý. Chúng không được thiết kế để có cùng năng lực hoặc cùng số tham số; mục đích là nhìn thấy khác biệt giữa feature map cục bộ và chuỗi patch token.

### 8.1. CNN nhỏ

~~~python
import torch
from torch import nn

class SmallCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.GELU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.GELU(),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.GELU(),
            nn.AdaptiveAvgPool2d(1),
        )
        self.head = nn.Linear(128, num_classes)

    def forward(self, x):
        x = self.features(x).flatten(1)
        return self.head(x)

cnn = SmallCNN(num_classes=10)
images = torch.randn(4, 3, 224, 224)
logits = cnn(images)
print(logits.shape)  # [4, 10]
~~~

CNN giữ ảnh dưới dạng tensor lưới không gian. Các convolution đầu tiên dùng kernel cục bộ và chia sẻ trọng số; pooling giảm độ phân giải, còn global average pooling tổng hợp feature map trước classifier.

### 8.2. Patch embedding và Transformer encoder

~~~python
import torch
from torch import nn

class TinyVisionTransformer(nn.Module):
    def __init__(
        self,
        image_size=224,
        patch_size=16,
        in_channels=3,
        embed_dim=192,
        depth=4,
        num_heads=3,
        num_classes=10,
    ):
        super().__init__()
        if image_size % patch_size != 0:
            raise ValueError("image_size phải chia hết cho patch_size.")

        grid = image_size // patch_size
        num_patches = grid * grid

        self.patch_embed = nn.Conv2d(
            in_channels, embed_dim,
            kernel_size=patch_size,
            stride=patch_size,
        )
        self.cls_token = nn.Parameter(
            torch.zeros(1, 1, embed_dim)
        )
        self.pos_embed = nn.Parameter(
            torch.zeros(1, num_patches + 1, embed_dim)
        )
        layer = nn.TransformerEncoderLayer(
            d_model=embed_dim,
            nhead=num_heads,
            dim_feedforward=4 * embed_dim,
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers=depth)
        self.norm = nn.LayerNorm(embed_dim)
        self.head = nn.Linear(embed_dim, num_classes)

        nn.init.trunc_normal_(self.pos_embed, std=0.02)
        nn.init.trunc_normal_(self.cls_token, std=0.02)

    def forward(self, x):
        # [B, C, H, W] -> [B, D, H/P, W/P]
        x = self.patch_embed(x)
        # [B, D, Gh, Gw] -> [B, N, D]
        x = x.flatten(2).transpose(1, 2)

        cls = self.cls_token.expand(x.shape[0], -1, -1)
        x = torch.cat([cls, x], dim=1)
        x = x + self.pos_embed
        x = self.encoder(x)
        x = self.norm(x[:, 0])
        return self.head(x)

vit = TinyVisionTransformer()
images = torch.randn(4, 3, 224, 224)
logits = vit(images)
print(logits.shape)  # [4, 10]
~~~

Patch embedding trong ví dụ dùng convolution với kernel và stride bằng patch size để tạo các patch không chồng lấp. Sau đó feature map được làm phẳng thành chuỗi token và thêm class token cùng positional embedding.

Mô hình này chỉ là ví dụ sư phạm. Nó không có mọi chi tiết của một recipe ViT sản xuất như khởi tạo đầy đủ, regularization, stochastic depth, lịch học, augmentation hoặc tiền huấn luyện. Cũng không nên so sánh accuracy của hai mô hình ngẫu nhiên chưa huấn luyện.

### 8.3. Đếm token và ước lượng chi phí attention

~~~python
def patch_count(height, width, patch_size):
    if height % patch_size or width % patch_size:
        raise ValueError("Kích thước ảnh phải chia hết cho patch size.")
    return (height // patch_size) * (width // patch_size)

for patch in (16, 8, 4):
    n = patch_count(224, 224, patch)
    print(
        f"patch={patch}, tokens={n}, "
        f"attention_pairs={n * n:,}"
    )
~~~

Đoạn mã chỉ đếm số cặp token \(N^2\), chưa tính class token, batch size, số head, chiều embedding, projection, MLP, bộ nhớ và tối ưu kernel. Đây là cách nhanh để thấy vì sao patch nhỏ làm global attention đắt hơn.

## 9. Chọn kiến trúc theo nhiệm vụ thị giác

Không phải mọi tác vụ đều cần cùng một loại đặc trưng. Phân loại ảnh, detection và segmentation có yêu cầu khác nhau.

| Nhiệm vụ | Yêu cầu chính | Những lựa chọn đáng thử |
|---|---|---|
| Image classification | Nhận diện ngữ nghĩa toàn ảnh | ResNet/ConvNeXt, ViT, Swin, hybrid |
| Object detection | Định vị nhiều đối tượng ở nhiều kích thước | CNN + FPN, hierarchical Transformer, hybrid detector |
| Semantic segmentation | Dự đoán nhãn tại từng pixel | U-Net/CNN encoder-decoder, ViT/Swin encoder + decoder, hybrid |
| Instance segmentation | Vừa định vị instance vừa phân loại pixel/region | Backbone CNN hoặc Transformer với detection/segmentation head |
| Super-resolution | Khôi phục chi tiết không gian | CNN chuyên dụng, attention/hybrid tùy độ phân giải và chi phí |
| Ảnh độ phân giải rất cao | Bảo toàn chi tiết và kiểm soát bộ nhớ | CNN, window attention, patch tiling hoặc hierarchical model |

### 9.1. Phân loại ảnh

Global pooling của CNN và class token/global pooling của ViT đều có thể tạo biểu diễn toàn ảnh. CNN thường có bias cục bộ mạnh; ViT có thể học tương tác rộng giữa các patch. Khi ảnh có nhiều đối tượng nhỏ hoặc cấu trúc không gian phức tạp, cần kiểm tra xem patch size và độ phân giải token có giữ đủ thông tin hay không.

### 9.2. Detection và segmentation

Các tác vụ dense prediction cần feature map có tọa độ và độ phân giải phù hợp. CNN thường tạo feature pyramid tự nhiên qua các stage. ViT dạng chuỗi token cần decoder hoặc cấu trúc phân cấp để phục hồi feature map nhiều tỉ lệ. Swin và các hierarchical Transformer được thiết kế để hỗ trợ điều này.

Nếu dùng ViT patch lớn, thông tin chi tiết ở cấp pixel có thể không còn trong token đầu vào. Decoder có thể học phục hồi một phần, nhưng không thể tự tái tạo chi tiết không được bảo toàn trong representation.

## 10. Cách thiết kế so sánh thực nghiệm công bằng

Muốn đánh giá inductive bias, cần tránh để các yếu tố khác chi phối kết luận.

### 10.1. Xác định câu hỏi và baseline

Ví dụ câu hỏi: trên tập ảnh nhỏ với nhãn hạn chế, CNN, ViT và hybrid khác nhau thế nào về accuracy, độ ổn định giữa seed và chi phí huấn luyện?

Một thiết kế có thể gồm:

| Cấu hình | Kiến trúc | Khởi tạo | Mục đích |
|---|---|---|---|
| A | ResNet hoặc ConvNeXt | Huấn luyện từ đầu | CNN baseline |
| B | ViT với patch size cố định | Huấn luyện từ đầu | Đo ViT bias thấp hơn về locality |
| C | Swin hoặc hierarchical Transformer | Huấn luyện từ đầu | Đo tác động của window/local hierarchy |
| D | Hybrid CNN-Transformer | Huấn luyện từ đầu | Kiểm tra lợi ích kết hợp |
| E | CNN và ViT pretrained tương ứng | Cùng giao thức fine-tuning | Đánh giá chuyển giao từ pretraining |

Không gộp kết quả từ cấu hình pretrained với cấu hình train-from-scratch vào cùng một kết luận về kiến trúc nếu nguồn pretraining khác nhau.

### 10.2. Kiểm soát các biến

Giữ cố định hoặc báo rõ:

- Dataset version, split, preprocessing và độ phân giải ảnh.
- Augmentation, label smoothing, mixup/cutmix và regularization.
- Optimizer, learning-rate schedule, weight decay, warmup và batch size.
- Số epoch hoặc số optimizer steps; tổng thời gian và ngân sách compute.
- Kích thước mô hình, số tham số, FLOPs, peak memory và latency.
- Pretraining data, checkpoint nguồn và chính sách fine-tuning.
- Seed, số lần lặp và cách chọn checkpoint bằng validation.

Không nhất thiết mọi mô hình phải dùng đúng một learning rate nếu recipe tối ưu khác nhau; nhưng cần phân biệt **so sánh recipe tốt nhất** với **so sánh dưới cùng điều kiện huấn luyện**. Hai câu hỏi này có ý nghĩa khác nhau.

### 10.3. Chọn metric theo nhiệm vụ

- Classification: accuracy, top-k accuracy, macro-F1 khi lớp mất cân bằng.
- Detection: mAP theo giao thức IoU và kích thước đối tượng.
- Segmentation: mIoU, Dice, boundary metric nếu biên quan trọng.
- Deployment: latency, throughput, peak memory, model size và mức tiêu thụ năng lượng nếu đo được.

Nên báo mean và độ phân tán qua nhiều seed khi ngân sách cho phép. Một chênh lệch nhỏ trên một lần chạy có thể chỉ là biến động ngẫu nhiên.

## 11. Những nhận định sai thường gặp

| Nhận định | Cách hiểu chính xác hơn |
|---|---|
| CNN chỉ nhìn cục bộ | Mỗi layer convolution có kernel cục bộ, nhưng receptive field tăng qua nhiều tầng và downsampling |
| Transformer tự động hiểu toàn cục | Attention cho phép kết nối token rộng; mô hình vẫn cần học quan hệ có ích |
| CNN tự động bất biến tịnh tiến | Convolution chủ yếu tạo equivariance; invariance phụ thuộc pooling, augmentation, head và pipeline |
| ViT không có positional information | ViT thường cần positional embedding/bias hoặc cấu trúc khác để biểu diễn tọa độ |
| ViT luôn cần dữ liệu lớn | Nhu cầu dữ liệu phụ thuộc pretraining, augmentation, kiến trúc, recipe và miền ứng dụng |
| CNN luôn nhanh hơn Transformer | Latency phụ thuộc phần cứng, kernel tối ưu, kích thước mô hình, batch và độ phân giải |
| Global attention luôn tốt hơn local convolution | Quan hệ toàn cục có lợi khi cần; chi phí và nhiễu từ vùng không liên quan cũng cần cân nhắc |
| Transformer không thể có hierarchy | Swin và nhiều biến thể tạo feature pyramid hoặc nhiều stage |
| Số tham số bằng nhau nghĩa là công bằng | Còn khác FLOPs, memory traffic, receptive field, pretraining và ngân sách huấn luyện |
| Hybrid luôn tốt hơn từng thành phần | Kết hợp tăng khả năng nhưng cũng tăng độ phức tạp; cần ablation |

## 12. Quy trình lựa chọn kiến trúc trong dự án

Một quy trình thực tế:

1. **Mô tả dữ liệu:** kích thước ảnh, độ phân giải, số mẫu độc lập, số lớp, độ mất cân bằng, domain shift và chất lượng nhãn.
2. **Mô tả nhiệm vụ:** cần dự đoán toàn ảnh hay từng pixel/đối tượng; chi tiết nhỏ quan trọng đến mức nào?
3. **Dựng baseline CNN:** dùng kiến trúc và recipe đã được kiểm chứng để có mốc chất lượng, latency và memory.
4. **Thử Transformer phù hợp:** ViT cho global token interaction; Swin/hierarchical model khi cần nhiều mức không gian; hybrid khi cần cả locality và global context.
5. **Chọn patch/window và độ phân giải:** bảo đảm thông tin chi tiết còn đủ cho nhiệm vụ và ngân sách bộ nhớ cho phép.
6. **Kiểm soát pretraining và recipe:** tách thí nghiệm train-from-scratch khỏi fine-tuning pretrained.
7. **Đánh giá bằng validation:** dùng metric đúng mục tiêu, nhiều seed khi có thể và xem lỗi theo kích thước/nhóm dữ liệu.
8. **Đánh giá triển khai:** đo latency thực trên thiết bị đích, peak memory, throughput và độ ổn định.
9. **Chốt mô hình:** chọn bằng validation, khóa cấu hình rồi mới đánh giá test cuối.

Quyết định tốt nhất không nhất thiết là kiến trúc có accuracy cao nhất trong một lần chạy. Với hệ thống thực tế, chất lượng, độ ổn định, chi phí, khả năng cập nhật và yêu cầu giải thích có thể quan trọng ngang nhau.

## 13. Bài tập tự kiểm tra

Hãy giải thích bằng khái niệm hoặc phép tính:

1. Inductive bias là gì? Nêu hai inductive bias quan trọng của CNN.
2. Vì sao convolution có weight sharing có thể phát hiện cùng một mẫu ở nhiều vị trí?
3. Phân biệt translation equivariance và translation invariance. Convolution thường có tính chất nào?
4. Một CNN dùng kernel nhỏ ở mỗi tầng. Vì sao tầng sâu vẫn có thể tích hợp thông tin từ vùng xa?
5. Với ảnh 224 × 224 và patch size 16, ViT có bao nhiêu patch token? Nếu patch size giảm còn 8, số token tăng bao nhiêu lần và số cặp attention tăng xấp xỉ bao nhiêu lần?
6. Tại sao ViT cơ bản cần positional information?
7. Nêu một lợi thế và một hạn chế của global self-attention so với convolution cục bộ.
8. Vì sao Swin Transformer có thể được xem là đã đưa locality và hierarchy vào Transformer?
9. Một ViT pretrained trên dữ liệu lớn đạt kết quả cao hơn CNN train-from-scratch trên tập nhỏ. Vì sao chưa thể kết luận chênh lệch chỉ đến từ kiến trúc?
10. Nếu bài toán segmentation cần biên chính xác của đối tượng nhỏ, hãy nêu các yếu tố kiến trúc và thực nghiệm cần kiểm tra trước khi chọn patch size.
11. Hai mô hình có cùng số tham số nhưng khác latency nhiều. Hãy nêu các nguyên nhân có thể.
12. Thiết kế một ablation tối thiểu để kiểm tra lợi ích của convolutional stem trong một hybrid Transformer.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Inductive bias là các giả định cấu trúc giúp mô hình ưu tiên một số cách biểu diễn/khái quát hóa. CNN có locality và weight sharing, thường đi kèm translation equivariance.
2. Cùng một kernel được trượt qua mọi vị trí nên bộ lọc học một mẫu có thể được áp dụng ở nhiều tọa độ.
3. Equivariance nghĩa đầu ra biến đổi tương ứng; invariance nghĩa đầu ra không đổi. Convolution thường có equivariance trong điều kiện phù hợp, không tự tạo invariance tuyệt đối.
4. Nhiều tầng nối tiếp mở rộng receptive field; downsampling làm một đơn vị tầng sâu phụ thuộc vùng lớn hơn của ảnh gốc.
5. Có \(14\times14=196\) token. Patch 8 tạo \(28\times28=784\) token, gấp 4 lần; số cặp token tăng xấp xỉ \(4^2=16\) lần.
6. Self-attention cơ bản không tự gắn token với tọa độ ảnh; positional information cung cấp cấu trúc vị trí và thứ tự không gian.
7. Lợi thế: token có thể trao đổi thông tin trực tiếp giữa vùng xa. Hạn chế: chi phí attention toàn cục tăng theo bình phương số token và locality không được áp đặt mạnh như convolution.
8. Window attention giới hạn tương tác trong vùng cục bộ; shifted windows cho phép trao đổi giữa vùng, còn patch merging/stages tạo feature nhiều độ phân giải.
9. Pretraining data, số bước, augmentation, optimizer, kích thước mô hình và recipe khác nhau đều có thể tạo chênh lệch.
10. Xem patch size, độ phân giải đầu vào, hierarchical features, decoder, skip connections, stride, metric biên và hiệu năng trên đối tượng nhỏ.
11. FLOPs, loại phép toán, memory access, kích thước tensor, kernel implementation, phần cứng, batch size và mức độ tối ưu thư viện.
12. So sánh hybrid có convolutional stem với cùng cấu hình Transformer thay stem bằng patch projection trực tiếp; giữ dữ liệu, pretraining, recipe, ngân sách và head như nhau, báo metric cùng compute và lặp seed.

</details>

**Ghi nhớ:** CNN đưa locality, weight sharing và cấu trúc lưới vào mô hình, nhờ đó thường học hiệu quả các mẫu không gian lặp lại. ViT dùng patch token và self-attention để học quan hệ giữa vùng ảnh linh hoạt hơn, nhưng cần biểu diễn vị trí và phải cân nhắc chi phí theo số token. Các kiến trúc phân cấp và hybrid cho thấy hai hướng này có thể bổ sung cho nhau. Hãy chọn dựa trên dữ liệu, nhiệm vụ, recipe huấn luyện và chi phí triển khai, rồi xác nhận bằng thí nghiệm có kiểm soát.
