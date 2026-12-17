# So sánh độ sâu, độ rộng, độ phân giải và chi phí tính toán

> **Chương:** Kiến trúc thị giác  
> **Mô-đun:** AI_DEEP_LEARNING

Khi thiết kế một mạng nơ-ron cho ảnh, câu hỏi không chỉ là nên dùng CNN hay Vision Transformer (ViT). Ta còn phải quyết định **mạng sâu đến đâu, mỗi tầng rộng bao nhiêu, ảnh đầu vào có độ phân giải nào**, và các lựa chọn đó làm thay đổi độ chính xác, bộ nhớ, độ trễ cũng như chi phí huấn luyện ra sao.

Ba trục **depth (độ sâu), width (độ rộng) và resolution (độ phân giải)** thường được gọi là các chiều mở rộng mô hình. Tăng một trục có thể cải thiện năng lực biểu diễn, nhưng cũng làm tăng chi phí theo cách khác nhau. Chi phí không chỉ là số tham số: một mô hình ít tham số vẫn có thể cần nhiều phép tính hoặc bộ nhớ activation lớn; một mô hình có FLOPs thấp cũng có thể chạy chậm trên phần cứng cụ thể.

Trong mô-đun **AI_DEEP_LEARNING**, ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Bài này tập trung vào kiến trúc thị giác, đồng thời xây dựng cách phân tích định lượng có thể dùng khi so sánh kiến trúc và phương pháp tối ưu qua thực nghiệm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích depth, width và resolution trong CNN/ViT.
2. Ước lượng cách số tham số, MACs/FLOPs và activation memory thay đổi khi mở rộng từng trục.
3. Phân biệt chi phí huấn luyện với chi phí suy luận, latency với throughput.
4. Nhận diện trade-off giữa năng lực biểu diễn, receptive field, chi tiết không gian và giới hạn phần cứng.
5. Thiết kế thí nghiệm so sánh công bằng theo cùng dữ liệu, chất lượng mục tiêu và ngân sách tính toán.
6. Đo số tham số, bộ nhớ và thời gian chạy bằng PyTorch, đồng thời hiểu giới hạn của các phép đo.
7. Chọn cấu hình phù hợp với mục tiêu triển khai thay vì chỉ tối đa hóa kích thước mô hình.

## 1. Ba trục mở rộng mô hình thị giác

```mermaid
flowchart TD
    A[Kiến trúc thị giác] --> B[Depth: số tầng / block]
    A --> C[Width: số kênh / hidden dimension]
    A --> D[Resolution: H x W / số patch]
    B --> E[Năng lực biểu diễn và đường truyền tuần tự]
    C --> F[Độ phong phú đặc trưng và chi phí mỗi tầng]
    D --> G[Chi tiết không gian và số vị trí xử lý]
    E --> H[Accuracy, latency, memory, energy]
    F --> H
    G --> H
```

| Trục | Trong CNN | Trong Vision Transformer | Câu hỏi chính |
| --- | --- | --- | --- |
| **Depth** | Số convolutional block/tầng | Số Transformer block | Mô hình cần bao nhiêu bước biến đổi đặc trưng? |
| **Width** | Số channel trong feature map | Hidden dimension $D$, số head (có ràng buộc với $D$) | Mỗi vị trí cần biểu diễn bao nhiêu đặc trưng? |
| **Resolution** | Chiều cao/rộng ảnh và feature map | Kích thước ảnh, số patch/token | Cần giữ bao nhiêu chi tiết/vị trí không gian? |

Ba trục có tương tác. Tăng resolution làm feature map lớn hơn ở nhiều tầng; tăng width khiến mỗi vị trí cần nhiều phép tính hơn; tăng depth lặp lại chi phí của các block. Vì thế, không thể đánh giá một lựa chọn chỉ bằng một con số độc lập.

## 2. Độ sâu (depth): thêm tầng và thêm bước biến đổi

### 2.1. Depth có ý nghĩa gì?

Mạng sâu xếp nhiều phép biến đổi liên tiếp để xây dựng biểu diễn từ đơn giản đến phức tạp. Trong CNN, các tầng đầu thường học cạnh, màu hoặc kết cấu cục bộ; các tầng sâu hơn có thể kết hợp chúng thành bộ phận và mẫu ngữ nghĩa. Trong ViT, mỗi block cập nhật token qua self-attention và MLP, cho phép thông tin giữa các vị trí tương tác.

Tăng depth có thể:
- Tăng số lần biến đổi phi tuyến và khả năng mô hình hóa quan hệ phức tạp.
- Mở rộng receptive field hiệu dụng của CNN, tùy kernel, stride và cách nối tầng.
- Tăng số bước message passing trong các kiến trúc có cấu trúc tương tự.
- Tăng chi phí tuần tự và độ khó tối ưu nếu đường truyền gradient dài.

Depth không bảo đảm accuracy tăng. Khi dữ liệu ít, regularization chưa phù hợp hoặc optimization khó, mạng sâu hơn có thể overfit hoặc không hội tụ tốt hơn.

### 2.2. Receptive field trong CNN

Với chuỗi convolution/pooling có kernel $k_l$ và stride $s_l$, có thể tính receptive field lý thuyết theo đệ quy:

$$
r_0=1,\qquad j_0=1,
$$
$$
r_l=r_{l-1}+(k_l-1)j_{l-1},
\qquad j_l=j_{l-1}s_l,
$$

trong đó $r_l$ là receptive field lý thuyết và $j_l$ là khoảng cách giữa hai vị trí kề nhau ở feature map tầng $l$, quy đổi về pixel đầu vào. Với dilation, thay $(k_l-1)$ bằng $d_l(k_l-1)$.

Ví dụ ba convolution $3\times3$, stride 1, dilation 1 có receptive field lý thuyết lần lượt 3, 5 và 7 pixel. Thêm tầng có thể giúp mỗi đặc trưng phụ thuộc vào vùng ảnh rộng hơn. Tuy nhiên, **receptive field lý thuyết không đồng nghĩa toàn bộ vùng đó đóng góp mạnh như nhau**; receptive field hiệu dụng thường tập trung quanh một vùng nhỏ hơn.

### 2.3. Chi phí khi tăng depth

Nếu lặp lại cùng một block có chi phí gần như cố định, tăng số block từ $L$ lên $2L$ thường làm FLOPs của phần block tăng xấp xỉ gấp đôi. Số tham số cũng tăng gần tuyến tính theo số block nếu mỗi block có cấu hình width giống nhau.

Trong huấn luyện, activation trung gian cần được giữ để backward. Nếu không checkpoint/recompute, tăng số tầng thường làm bộ nhớ activation tăng theo số block. Gradient checkpointing giảm bộ nhớ lưu activation bằng cách tính lại một phần forward khi backward, đổi lại tăng compute và thời gian.

Các kiến trúc residual (ResNet) giúp tối ưu mạng sâu bằng đường skip connection, nhưng không loại bỏ mọi vấn đề về chi phí, overfitting hay latency. Nhiều block tuần tự cũng có thể hạn chế mức song song hóa trong suy luận.

## 3. Độ rộng (width): nhiều kênh hoặc nhiều chiều đặc trưng

### 3.1. Width trong CNN

Width thường là số channel đầu ra của convolution. Tầng có nhiều channel hơn tạo nhiều bản đồ đặc trưng song song, giúp biểu diễn nhiều loại pattern tại cùng độ phân giải.

Tăng width có thể:
- Tăng năng lực biểu diễn của từng tầng.
- Tăng số tham số và phép tính của convolution.
- Tăng kích thước activation, thường làm áp lực bộ nhớ tăng nhanh.
- Tận dụng tốt hơn phần cứng song song trong một số cấu hình, nhưng cũng có thể vượt giới hạn bộ nhớ.

Với convolution chuẩn, nếu cả số channel đầu vào và đầu ra đều nhân với hệ số $w$, số tham số và MACs của tầng đó tăng xấp xỉ theo $w^2$ (giữ nguyên spatial size, kernel và groups). Đây là lý do tăng width gấp đôi thường tốn kém hơn tăng depth gấp đôi trong một số thiết kế.

Không phải mọi tầng đều tăng theo bình phương: tầng đầu nhận số channel ảnh cố định, tầng phân loại cuối có số lớp cố định, depthwise convolution và bottleneck có quy luật riêng.

### 3.2. Width trong Vision Transformer

Với ViT, width thường là hidden dimension $D$. Nó quyết định độ dài vector biểu diễn của mỗi token. Số attention head thường chia $D$ thành các head con; tăng head count mà giữ nguyên $D$ không đồng nghĩa tăng width theo cùng nghĩa.

Tăng $D$ thường làm:
- Projection query/key/value và projection đầu ra tốn nhiều phép tính hơn.
- MLP trong Transformer block có nhiều tham số hơn.
- Ma trận tham số của attention/MLP lớn hơn.
- Activation token có kích thước tỷ lệ với $ND$.

Nếu giữ số token $N$ cố định, chi phí MLP và projection thường tỷ lệ gần $D^2$, còn phần attention score/value có hạng tỷ lệ gần $N^2D$. Do đó tổng chi phí không chỉ là một hàm bình phương đơn giản trong mọi miền $N,D$.

### 3.3. Width quá lớn có thể gây lãng phí

Mở rộng width có thể tăng độ chính xác khi mô hình còn thiếu năng lực, nhưng lợi ích biên có thể giảm dần. Nếu dữ liệu không đủ đa dạng, mô hình có thể học shortcut hoặc overfit. Nếu batch size bị giảm do memory, tốc độ huấn luyện thực tế có thể xấu đi dù FLOPs trên mỗi mẫu tăng không nhiều.

Nên xem width cùng với số lượng mẫu, augmentation, regularization, normalization, optimizer và batch size hiệu dụng.

## 4. Độ phân giải (resolution): xử lý nhiều chi tiết không gian hơn

### 4.1. Resolution trong CNN

Ảnh $H\times W$ có $HW$ vị trí pixel. Tăng độ phân giải có thể giữ lại chi tiết nhỏ như vết nứt, chữ nhỏ hoặc cấu trúc mảnh. Tuy nhiên, các feature map ở tầng đầu cũng lớn hơn, nên convolution cần xử lý nhiều vị trí hơn.

Nếu tăng cả chiều cao và chiều rộng lên hệ số $r$, số pixel tăng $r^2$. Với CNN giữ nguyên kiến trúc và stride, MACs của các tầng còn giữ spatial size thường tăng gần $r^2$; bộ nhớ activation cũng tăng gần $r^2$ ở những tầng đó. Các tầng downsampling làm tỷ lệ chính xác khác đi theo từng stage.

Resolution cao không tự động tốt hơn: nó có thể làm nhiễu/chi tiết không liên quan nổi bật, thay đổi phân phối so với pretraining, tăng thời gian nạp dữ liệu và giảm batch size.

### 4.2. Resolution trong Vision Transformer

ViT thường chia ảnh thành patch kích thước $P\times P$. Nếu $H,W$ chia hết cho $P$, số token ảnh là:

$$
N=\frac{H}{P}\frac{W}{P}.
$$

Nếu tăng mỗi cạnh ảnh lên $r$ lần trong khi giữ patch size, số token tăng gần $r^2$. Phần self-attention toàn cục có chi phí theo $N^2D$, nên riêng hạng attention có thể tăng gần $r^4$; phần projection và MLP theo token thường tăng gần $r^2$ nếu $D$ giữ nguyên.

Ví dụ tăng cạnh ảnh từ 224 lên 448 với patch 16:
- Số patch mỗi chiều tăng từ 14 lên 28.
- Số patch tăng từ $14^2=196$ lên $28^2=784$, tức gấp 4.
- Số cặp token trong attention tăng theo $N^2$, tức gần gấp 16.

Đây là lý do tăng resolution cho ViT dùng global attention có thể rất tốn kém. Các kiến trúc window/local attention, hierarchical transformer hoặc token reduction thay đổi quy luật này; không áp công thức global attention cho mọi ViT.

### 4.3. Chi tiết ảnh và chiến lược resize/crop

Cần phân biệt:
- **Resize:** thay đổi kích thước ảnh, có thể làm méo tỷ lệ nếu không giữ aspect ratio.
- **Center crop:** lấy vùng giữa, có nguy cơ bỏ mất đối tượng lệch tâm.
- **Random crop:** augmentation hữu ích khi train nhưng không nên áp dụng ngẫu nhiên ở validation/test trừ khi giao thức đánh giá yêu cầu multi-crop.
- **Multi-scale evaluation:** chạy nhiều độ phân giải/crop rồi kết hợp kết quả; thường tăng chi phí suy luận.
- **Tiling:** chia ảnh lớn thành các vùng nhỏ, phù hợp ảnh vệ tinh/y tế/kiểm tra công nghiệp, nhưng cần xử lý biên và ghép dự đoán.

Chọn resolution phải xét kích thước đối tượng quan trọng trong pixel sau preprocessing, không chỉ kích thước ảnh gốc.

## 5. Ước lượng tham số và phép tính của convolution

Với convolution 2D chuẩn:
- Input có shape $B\times C_{in}\times H_{in}\times W_{in}$.
- Output có shape $B\times C_{out}\times H_{out}\times W_{out}$.
- Kernel $K_h\times K_w$, groups $g$.

Số tham số (có bias) là:

$$
P=K_hK_w\frac{C_{in}}{g}C_{out}+C_{out}.
$$

Kích thước output theo một chiều là:

$$
H_{out}=
\left\lfloor
\frac{H_{in}+2p_h-d_h(K_h-1)-1}{s_h}+1
\right\rfloor,
$$

và công thức tương tự cho $W_{out}$.

Số multiply-accumulate (MACs) của convolution xấp xỉ:

$$
MACs=
B H_{out}W_{out}C_{out}
\left(K_hK_w\frac{C_{in}}{g}\right).
$$

Một MAC là một phép nhân và một phép cộng tích lũy. Nhiều tài liệu quy ước $1$ MAC $\approx 2$ FLOPs; một số công cụ báo MACs, số khác báo FLOPs với quy ước khác. Khi so sánh, phải ghi rõ công cụ và cách đếm.

### 5.1. Ví dụ tính convolution

Cho input một ảnh batch 1, $C_{in}=32$, kích thước spatial $56\times56$; convolution kernel $3\times3$, padding 1, stride 1, $C_{out}=64$, groups 1.

Số tham số:

$$
P=3\cdot3\cdot32\cdot64+64=18{,}496.
$$

Output có shape $1\times64\times56\times56$. MACs:

$$
MACs=56\cdot56\cdot64\cdot3\cdot3\cdot32
=57{,}802{,}752.
$$

Theo quy ước 2 FLOPs/MAC, phép tính xấp xỉ 115,6 MFLOPs. Con số này chỉ cho convolution; chưa tính activation, normalization, pooling, residual addition, preprocessing hoặc các phép toán khác.

### 5.2. Vì sao parameter count không nói hết compute?

Hai mạng có cùng số tham số vẫn có thể có FLOPs khác nhau do:
- Feature map có độ phân giải khác nhau.
- Kernel size, stride, groups hoặc số lần lặp khác nhau.
- Một số tham số được dùng ở nhiều vị trí không gian.
- Attention xử lý số token khác nhau.
- Một kiến trúc dùng depthwise convolution, sparse operation hoặc operator đặc thù.

Ngược lại, mô hình có nhiều tham số trong fully connected layer có thể có chi phí inference thấp hơn một mạng convolution nhỏ hơn nhưng chạy trên feature map rất lớn. Vì thế cần đo cả **parameters, MACs/FLOPs, memory và latency**.

## 6. Ước lượng chi phí của Vision Transformer

Một Transformer encoder block điển hình có multi-head self-attention và MLP. Bỏ qua hệ số hằng và bias, với $N$ token, hidden dimension $D$, MLP expansion ratio $m$:

- Q/K/V và output projection: chi phí gần $O(ND^2)$.
- Tạo attention scores và áp dụng lên value: gần $O(N^2D)$.
- MLP: gần $O(mND^2)$.
- Số tham số mỗi block: gần $O(D^2)$ (không phụ thuộc trực tiếp vào $N$).

Với $L$ block, chi phí tổng xấp xỉ:

$$
C_{\mathrm{ViT}}
=O\left(L(ND^2+N^2D)\right)
$$

khi coi $m$ là hằng số. Patch embedding và classifier có thêm chi phí riêng.

Điểm đáng chú ý: **tăng resolution làm $N$ tăng**, còn **tăng width làm $D$ tăng**. Khi $N$ lớn, hạng $N^2D$ của global attention có thể chiếm tỷ trọng lớn; khi $D$ lớn, projection/MLP cũng rất đắt. Một mô hình ViT không nên chỉ báo số tham số mà bỏ qua số token ở độ phân giải triển khai.

## 7. So sánh quy luật mở rộng gần đúng

Bảng dưới giả định giữ nguyên các yếu tố khác và dùng kiến trúc tương đối đồng nhất. Đây là **ước lượng xu hướng**, không phải quy luật chính xác cho mọi mạng.

| Thay đổi | CNN: params | CNN: MACs | CNN: activation memory | ViT global attention |
| --- | --- | --- | --- | --- |
| Depth $L\to2L$ | Gần $2\times$ nếu block lặp có cấu hình cố định | Gần $2\times$ | Thường gần $2\times$ khi train không checkpoint | Compute gần $2\times$ |
| Width $C\to2C$ ở các tầng trong | Có thể gần $4\times$ | Có thể gần $4\times$ | Gần $2\times$ tensor activation nếu H/W cố định | $D\to2D$: params gần $4\times$; compute có nhiều hạng tăng khác nhau |
| Cạnh ảnh $H,W\to2H,2W$ | Params gần như không đổi | Gần $4\times$ ở phần spatial giữ tỷ lệ | Gần $4\times$ | $N\to4N$: attention term gần $16\times$; token-wise term gần $4\times$ |

Một số điều kiện làm quy luật thay đổi:
- CNN downsampling nhiều lần: số pixel ở tầng sâu không tăng bằng tầng đầu.
- Width multiplier không áp dụng cho mọi tầng: classifier, stem, bottleneck có thể bị giữ cố định.
- Depthwise/group convolution giảm số phép tính theo cách khác convolution chuẩn.
- ViT dùng window attention, pooling, token pruning hoặc hierarchical stages không còn global attention $N^2$ trên toàn bộ token.
- Batch size, padding, aspect ratio và kích thước đầu vào động ảnh hưởng memory/compute thực tế.

### 7.1. Compound scaling

Thay vì chỉ tăng một trục, một số thiết kế mở rộng depth, width và resolution đồng thời theo một quy tắc. Ý tưởng compound scaling là phân bổ ngân sách cho các chiều có liên hệ, thay vì tùy ý phóng to một chiều.

Một dạng biểu diễn khái niệm:

$$
d=\alpha^\phi,\qquad
w=\beta^\phi,\qquad
r=\gamma^\phi,
$$

với $\phi$ là hệ số mở rộng và $\alpha,\beta,\gamma$ là hệ số được chọn theo ngân sách compute. Các giá trị cụ thể phải được xác định qua thiết kế/benchmark; không có một bộ hệ số tối ưu cho mọi dataset, kiến trúc hay phần cứng.

Compound scaling có thể cải thiện hiệu quả sử dụng compute so với tăng tùy tiện, nhưng vẫn cần xác minh trên tác vụ mục tiêu. Độ phân giải cao có thể không có ích nếu dữ liệu không chứa chi tiết liên quan; depth cao có thể không hiệu quả nếu dữ liệu ít; width cao có thể tăng bộ nhớ vượt giới hạn.

## 8. Chi phí bộ nhớ: tham số, gradient, optimizer state và activation

Trong huấn luyện, tổng memory không chỉ là weights:

1. **Parameters:** trọng số mô hình.
2. **Gradients:** gradient của tham số sau backward.
3. **Optimizer states:** ví dụ Adam/AdamW lưu first moment và second moment; có thể thêm master weights tùy precision/training stack.
4. **Activations:** tensor trung gian cần cho backward.
5. **Temporary/workspace:** bộ nhớ cho convolution, attention, kernel và allocator.
6. **Input/batch và data pipeline:** tensor đầu vào, prefetch, pinned memory.

Với Adam, chỉ tính tham số FP32, gradient FP32 và hai moment FP32 đã xấp xỉ 4 nhóm byte cho mỗi tham số (4 byte × 4 = 16 bytes/parameter), chưa tính activation, buffer và overhead. Đây chỉ là ước lượng đơn giản; mixed precision, optimizer implementation, fused optimizer, sharding và master weights làm thay đổi con số.

**Training memory** thường lớn hơn inference memory vì cần gradient và activation. Một mô hình vừa đủ chạy inference chưa chắc train được ở cùng batch size. Gradient accumulation có thể giảm batch memory mỗi lần forward, còn gradient checkpointing giảm activation lưu giữ nhưng tăng compute.

## 9. Chi phí tính toán không chỉ là FLOPs

Các thước đo cần phân biệt:

| Chỉ số | Định nghĩa | Khi hữu ích |
| --- | --- | --- |
| Parameters | Số tham số học được | Dung lượng weights, một phần chi phí lưu trữ |
| MACs/FLOPs | Số phép toán ước lượng trên một input/batch | So sánh khối lượng tính toán lý thuyết |
| Peak memory | Bộ nhớ đỉnh trong workload cụ thể | Kiểm tra có chạy được trên thiết bị không |
| Latency | Thời gian xử lý một yêu cầu/batch | Ứng dụng cần phản hồi nhanh |
| Throughput | Số mẫu/ảnh/giây | Xử lý hàng loạt hoặc training |
| Energy/power | Năng lượng hoặc công suất tiêu thụ | Thiết bị biên, triển khai quy mô lớn |
| Accuracy/quality | Chất lượng dự đoán theo metric phù hợp | Giá trị tác vụ |
| Training cost | Thời gian, compute và dữ liệu để đạt chất lượng | So sánh hiệu quả phát triển mô hình |

FLOPs không dự báo chính xác latency vì:
- Phần cứng có mức tối ưu khác nhau cho convolution, matrix multiplication và attention.
- Kernel launch, memory bandwidth và data movement có thể là bottleneck.
- Tensor shape, batch size, precision, compiler và kernel fusion ảnh hưởng tốc độ.
- Một operator ít FLOPs nhưng không được phần cứng tối ưu có thể chạy chậm.
- Độ trễ end-to-end còn gồm decode ảnh, resize, truyền dữ liệu, post-processing và I/O.

Vì vậy, hãy đo trên **phần cứng và workload gần triển khai**, không chỉ dựa trên bảng FLOPs.

## 10. Ví dụ PyTorch: đo parameters, latency và peak memory

### 10.1. Đếm tham số

```python
def count_parameters(model):
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(
        p.numel() for p in model.parameters() if p.requires_grad
    )
    return {
        "total": total,
        "trainable": trainable,
        "non_trainable": total - trainable,
    }


stats = count_parameters(model)
print(stats)
```

Đếm tham số không yêu cầu forward. Nếu model có shared/tied parameters, cách đếm có thể cần kiểm tra xem API có đếm mỗi đối tượng một lần hay theo từng tên; hãy dùng cùng một quy ước khi so sánh.

### 10.2. Đo latency inference

Ví dụ sau đo thời gian một lần forward cho một batch cố định. Đồng bộ CUDA sau mỗi lượt giúp đo latency theo batch nhưng tạo overhead; không dùng số này như throughput tối đa.

```python
import time
import numpy as np
import torch


@torch.inference_mode()
def measure_latency(model, inputs, warmup=20, repeats=100):
    model.eval()

    for _ in range(warmup):
        _ = model(inputs)

    if inputs.is_cuda:
        torch.cuda.synchronize()

    elapsed_ms = []
    for _ in range(repeats):
        start = time.perf_counter()
        _ = model(inputs)
        if inputs.is_cuda:
            torch.cuda.synchronize()
        elapsed_ms.append((time.perf_counter() - start) * 1000)

    values = np.asarray(elapsed_ms)
    return {
        "mean_ms": float(values.mean()),
        "median_ms": float(np.percentile(values, 50)),
        "p90_ms": float(np.percentile(values, 90)),
        "p99_ms": float(np.percentile(values, 99)),
    }
```

Đo latency nên chạy nhiều lần, warm-up trước, giữ batch size và input shape cố định, đồng thời báo device, precision và phiên bản runtime. Khi cần đo throughput, chạy nhiều batch liên tiếp rồi đồng bộ một lần ở cuối; không đồng bộ sau từng forward vì điều đó làm thay đổi phép đo.

### 10.3. Đo peak CUDA memory

```python
def measure_cuda_peak_memory(model, inputs):
    if not inputs.is_cuda:
        raise ValueError("Ví dụ này yêu cầu CUDA tensor")

    model.eval()
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats(inputs.device)

    with torch.inference_mode():
        _ = model(inputs)

    torch.cuda.synchronize()
    return {
        "allocated_peak_mb": (
            torch.cuda.max_memory_allocated(inputs.device) / 1024**2
        ),
        "reserved_peak_mb": (
            torch.cuda.max_memory_reserved(inputs.device) / 1024**2
        ),
    }
```

Đây là peak cho **inference forward** của workload cụ thể, không phải training peak. Để đo training, phải tạo optimizer, reset gradient, chạy forward/loss/backward/step và đo peak trong đúng quy trình. Bộ nhớ reserved của caching allocator khác bộ nhớ allocated; cần ghi rõ chỉ số đang báo cáo.

### 10.4. Ước lượng FLOPs bằng profiler

PyTorch profiler có thể ước lượng FLOPs cho một số operator như convolution và matrix multiplication:

```python
import torch
from torch.profiler import profile, ProfilerActivity

activities = [ProfilerActivity.CPU]
if inputs.is_cuda:
    activities.append(ProfilerActivity.CUDA)

model.eval()
with torch.inference_mode():
    with profile(
        activities=activities,
        record_shapes=True,
        profile_memory=True,
        with_flops=True,
    ) as prof:
        _ = model(inputs)

print(prof.key_averages().table(
    sort_by="self_cpu_time_total",
    row_limit=20,
))
```

`with_flops=True` không bảo đảm đếm đầy đủ mọi operator tùy biến, phép toán tensor, preprocessing hoặc kernel fused; không dùng số profiler như một định nghĩa FLOPs tuyệt đối cho mọi kiến trúc. Nếu cần báo cáo chính thức, ghi phiên bản PyTorch, profiler, input shape và phạm vi operator được đếm; có thể đối chiếu một công cụ chuyên biệt và kiểm tra thủ công công thức của các block chính.

## 11. Thiết kế benchmark công bằng

Để so sánh depth, width và resolution, cần xác định trước câu hỏi. Ví dụ: “Ở cùng ngân sách inference, tăng resolution có cải thiện recall của đối tượng nhỏ hơn tăng width không?”

Giữ cố định hoặc ghi rõ:
- Dataset version, split manifest và quy tắc tránh leakage.
- Preprocessing, augmentation, class mapping và metric.
- Optimizer, scheduler, weight decay, số lần thử và seed.
- Batch size hoặc token/pixel budget; số optimizer step và số epoch.
- Precision (FP32, FP16, BF16), thiết bị, driver, compiler và runtime.
- Quy tắc chọn checkpoint và threshold.
- Cách đo latency, throughput, memory và energy.

**Không nên chỉ so các model ở cùng số epoch** nếu số step, batch size hoặc tổng lượng dữ liệu xử lý khác nhau. Cũng không nên so FLOPs của một model ở 224×224 với latency của model khác ở 384×384 mà không nêu workload.

### 11.1. Ablation: thay một trục mỗi lần

Một thiết kế cơ bản dùng baseline và thay từng trục:

| Run | Depth | Width | Resolution | Mục đích |
| --- | --- | --- | --- | --- |
| A | $L$ | $C$ | $R$ | Baseline |
| B | $2L$ | $C$ | $R$ | Đo tác động depth |
| C | $L$ | $2C$ | $R$ | Đo tác động width |
| D | $L$ | $C$ | $2R$ mỗi cạnh | Đo tác động resolution |

Bảng này giúp tách tác động từng chiều, nhưng chi phí mỗi run khác nhau. Nếu câu hỏi là **hiệu quả theo compute**, hãy bổ sung thiết kế so sánh tại ngân sách FLOPs/latency/memory gần tương đương, hoặc vẽ accuracy–compute frontier.

### 11.2. So sánh tại cùng ngân sách

Có thể lập các điểm:
- Accuracy/recall theo MACs.
- Accuracy theo latency p50/p95 trên thiết bị mục tiêu.
- Accuracy theo peak memory.
- Quality theo tổng GPU-hours hoặc năng lượng huấn luyện.

Không thể đồng thời giữ mọi thứ bằng nhau. Cần nói rõ trục ngân sách nào là điều kiện chính và báo cáo các trục còn lại để người đọc hiểu trade-off.

### 11.3. Ví dụ bảng báo cáo kết quả

Các ô dưới đây là **mẫu cấu trúc**, không phải số đo:

| Model | Params (M) | MACs (G) | Input | Peak memory (GB) | Latency p50 (ms) | Metric chính |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| Baseline | — | — | $R\times R$ | — | — | — |
| Deep | — | — | $R\times R$ | — | — | — |
| Wide | — | — | $R\times R$ | — | — | — |
| High-res | — | — | $2R\times2R$ | — | — | — |

Cần thêm độ lệch qua nhiều seed hoặc khoảng tin cậy khi dữ liệu cho phép. Nếu chỉ chạy một seed, nêu rõ đây là kết quả của một run, không khái quát thành ưu thế chắc chắn.

## 12. Ví dụ phân tích trade-off bằng quy luật scaling

Giả sử baseline CNN có:
- $L$ block với width đặc trưng $C$.
- Input $224\times224$.
- Mỗi block có chi phí gần như tương đương.
- Bỏ qua stem, head và các stage downsampling để phân tích xu hướng.

Khi đó:
- **Deep:** $2L,C,224$ → compute phần block xấp xỉ $2\times$.
- **Wide:** $L,2C,224$ → compute convolution chuẩn ở phần lớn block xấp xỉ $4\times$.
- **High-resolution:** $L,C,448$ → spatial positions tăng gần $4\times$, compute gần $4\times$ ở phần giữ cùng tỷ lệ spatial.

Nếu mục tiêu là tìm accuracy cao nhất trong ngân sách compute, ba lựa chọn không tương đương: deep dùng thêm bước biến đổi, wide tăng số đặc trưng mỗi vị trí, high-resolution tăng số vị trí/chi tiết. Cần kiểm tra loại lỗi mà mô hình đang mắc:
- Đối tượng nhỏ bị bỏ sót → thử tăng resolution hoặc multi-scale.
- Đặc trưng quá đơn giản, underfit → thử tăng width/depth.
- Mạng sâu khó tối ưu hoặc overfit → xem residual, regularization, dữ liệu và lịch learning rate trước khi tăng depth tiếp.
- Inference chậm do memory bandwidth → thay đổi kiến trúc/operator hoặc resolution có thể hiệu quả hơn chỉ giảm tham số.

Đối với ViT global attention, tăng cạnh ảnh 2 lần có thể làm hạng attention tăng gần 16 lần khi số patch tăng 4 lần. Do đó một lựa chọn resolution phù hợp với CNN có thể không phù hợp với ViT nếu chưa thay attention mechanism.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao gây hiểu nhầm | Cách khắc phục |
| --- | --- | --- |
| Dùng parameter count làm đại diện cho tốc độ | Không phản ánh spatial size, attention và phần cứng | Đo MACs/FLOPs và latency thực |
| Cho rằng tăng depth luôn tăng accuracy | Có thể khó tối ưu hoặc overfit | Theo dõi learning curve và validation |
| Nhân đôi width rồi dự đoán compute chỉ nhân đôi | Conv chuẩn thường có cả Cin và Cout tăng | Ước lượng theo công thức layer và profiler |
| Tăng resolution mà không tính patch count | Global attention tăng theo $N^2$ | Tính token count và attention cost |
| Đo latency ngay lần forward đầu | Có warm-up, compilation, allocator overhead | Warm-up và đo nhiều lượt |
| So batch size khác nhau | Latency/batch và throughput/mẫu không tương đương | Báo batch size và metric riêng |
| Chỉ báo peak memory inference | Không đại diện memory training | Đo workload train có backward/optimizer |
| Không ghi precision/runtime | Kernel và throughput thay đổi | Ghi thiết bị, dtype, phiên bản và compiler |
| So nhiều kiến trúc với split khác nhau | Chênh lệch có thể do dữ liệu | Khóa manifest và pipeline |
| Chọn model chỉ theo FLOPs | FLOPs không phản ánh end-to-end latency | Đo trên thiết bị triển khai |

## 14. Checklist chọn kiến trúc

### Trước khi thiết kế
- [ ] Xác định loại đối tượng và kích thước chi tiết quan trọng trong ảnh.
- [ ] Xác định mục tiêu tổng quát hóa, metric và split dữ liệu.
- [ ] Xác định giới hạn latency, throughput, memory và năng lượng.
- [ ] Chọn baseline phù hợp với dữ liệu và phần cứng.

### Khi thay đổi depth/width/resolution
- [ ] Ghi rõ số block, channel/hidden dimension và input resolution.
- [ ] Ước lượng params và MACs theo từng stage/block chính.
- [ ] Với ViT, ghi patch size, số token và loại attention.
- [ ] Theo dõi batch size hiệu dụng và memory activation.
- [ ] Thay một trục mỗi lần hoặc thiết kế factorial/compound scaling có chủ đích.

### Khi benchmark
- [ ] Cùng split, preprocessing, augmentation và tiêu chí chọn checkpoint.
- [ ] Warm-up, đồng bộ thiết bị đúng cách và đo nhiều lượt.
- [ ] Báo latency, throughput, peak memory, params và compute.
- [ ] Chạy nhiều seed hoặc nêu rõ giới hạn của một run.
- [ ] Đánh giá accuracy–cost frontier thay vì chỉ một con số.

## 15. Bài tập tự kiểm tra

### Bài 1 — Phân biệt ba trục

Giải thích depth, width và resolution trong một CNN phân loại ảnh. Với mỗi trục, nêu một lợi ích có thể có và một loại chi phí tăng theo.

### Bài 2 — Tính tham số convolution

Một convolution chuẩn có $C_{in}=16$, $C_{out}=32$, kernel $3\times3$, có bias. Tính số tham số. Nếu tăng cả $C_{in}$ và $C_{out}$ gấp đôi, số tham số mới xấp xỉ gấp mấy lần (bỏ qua bias)?

### Bài 3 — Tính MACs

Input batch 1 có shape $32\times32\times16$ theo thứ tự $H\times W\times C$. Dùng convolution $3\times3$, stride 1, padding 1, output channel 32. Tính MACs. Nếu giữ channel nhưng tăng H và W gấp đôi, MACs thay đổi thế nào?

### Bài 4 — ViT và resolution

ViT dùng patch size 16, ảnh vuông 224×224. Tính số patch. Nếu tăng ảnh lên 448×448 và giữ patch size, số patch tăng bao nhiêu lần? Hạng attention $N^2D$ thay đổi bao nhiêu lần nếu D không đổi?

### Bài 5 — Cùng FLOPs hay cùng latency?

Một model A có MACs thấp hơn model B nhưng latency trên thiết bị mục tiêu cao hơn. Nêu ít nhất bốn nguyên nhân có thể giải thích hiện tượng này.

### Bài 6 — Thiết kế ablation

Bạn muốn so depth và width cho một CNN. Hãy lập tối thiểu ba cấu hình và liệt kê các yếu tố phải giữ cố định để diễn giải chênh lệch có cơ sở.

### Bài 7 — Bộ nhớ huấn luyện

Vì sao một model có thể inference vừa GPU nhưng training không vừa? Nêu vai trò của parameters, gradients, optimizer states và activations; giải thích gradient checkpointing đánh đổi điều gì.

### Bài 8 — Chọn resolution

Một bài toán phát hiện vết nứt nhỏ trên ảnh công nghiệp. Khi nào tăng resolution có thể hữu ích? Cần kiểm tra thêm điều gì trước khi kết luận resolution cao hơn là tốt hơn?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Depth là số tầng/block; width là số channel hoặc hidden dimension; resolution là H×W/số patch. Depth tăng số bước biến đổi và chi phí gần tuyến tính theo số block; width tăng số đặc trưng và thường tăng compute/params gần bình phương ở convolution chuẩn; resolution tăng số vị trí, compute CNN gần tỷ lệ số pixel.

**Bài 2:** $P=3\times3\times16\times32+32=4.640$. Nếu cả Cin và Cout tăng gấp đôi, phần kernel weight tăng gần 4 lần; bias chỉ tăng 2 lần nên tổng xấp xỉ 4 lần khi bias nhỏ so với weight.

**Bài 3:** Output vẫn 32×32×32. MACs $=32\times32\times32\times3\times3\times16=4.718.592$. Tăng cả H/W gấp đôi làm số vị trí tăng 4 lần, nên MACs gần 4 lần nếu các yếu tố khác giữ nguyên.

**Bài 4:** Số patch ban đầu $(224/16)^2=196$. 448×448 có $(448/16)^2=784$, tăng 4 lần. Hạng attention $N^2D$ tăng $4^2=16$ lần nếu D giữ nguyên.

**Bài 5:** Memory bandwidth, kernel launch overhead, operator không được tối ưu, tensor shape/batch size, precision, compiler/fusion, data movement và preprocessing có thể làm model ít MACs chạy chậm hơn.

**Bài 6:** Baseline $(L,C)$, deep $(2L,C)$ và wide $(L,2C)$; giữ cùng dataset/split, preprocessing, optimizer/scheduler, ngân sách training, seed, precision, batch protocol và metric. Báo cả chi phí để biết run nào tốn compute hơn.

**Bài 7:** Training còn lưu gradient, optimizer states và activation cho backward; inference thường chỉ cần weights và activation đang dùng. Checkpointing giảm activation lưu bằng cách tính lại forward khi backward, đổi memory lấy compute/thời gian.

**Bài 8:** Resolution cao có thể giữ vết nứt rất nhỏ sau resize/crop. Cần kiểm tra kích thước vết nứt theo pixel, chất lượng ảnh gốc, noise, preprocessing, batch/memory, latency, metric trên validation đại diện và chi phí tăng thêm. Cũng có thể cân nhắc tiling hoặc multi-scale.

</details>

## 16. Tài liệu tham khảo

- [Deep Residual Learning for Image Recognition (ResNet)](https://arxiv.org/abs/1512.03385): residual connections và huấn luyện mạng sâu.
- [EfficientNet: Rethinking Model Scaling for Convolutional Neural Networks](https://arxiv.org/abs/1905.11946): compound scaling depth, width và resolution.
- [An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale (ViT)](https://arxiv.org/abs/2010.11929): patch tokens và Transformer cho ảnh.
- [PyTorch Profiler](https://docs.pytorch.org/docs/stable/profiler.html): đo thời gian, memory và một số ước lượng FLOPs.
- [PyTorch Benchmark Utilities](https://docs.pytorch.org/docs/stable/benchmark_utils.html): đo benchmark có kiểm soát.

Các công thức trong bài là mô hình ước lượng cho những block phổ biến. Khi báo cáo một kiến trúc cụ thể, cần tính theo graph thực tế, kiểm tra operator được profiler hỗ trợ và đo trên phần cứng mục tiêu.

## Tổng kết

**Depth** tăng số bước biến đổi, **width** tăng số đặc trưng mỗi tầng/token, còn **resolution** tăng số vị trí và chi tiết được xử lý. Với CNN chuẩn, tăng width thường làm tham số và compute tăng nhanh vì cả channel đầu vào lẫn đầu ra cùng lớn; tăng resolution làm compute/activation tăng theo số vị trí. Với ViT global attention, số patch tăng theo diện tích ảnh và hạng attention tăng theo bình phương số token, khiến resolution cao có thể đặc biệt tốn kém.

Không có một trục mở rộng luôn tốt nhất. Hãy liên hệ loại lỗi của mô hình với chiều cần mở rộng, ước lượng params/MACs/memory, sau đó benchmark latency và throughput trên thiết bị thật. Kết luận kiến trúc cần dựa trên **chất lượng dự đoán so với ngân sách tính toán và điều kiện triển khai**, với split, preprocessing và giao thức đánh giá nhất quán.

