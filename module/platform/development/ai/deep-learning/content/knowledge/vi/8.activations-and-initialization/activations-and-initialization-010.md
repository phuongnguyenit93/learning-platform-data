# So sánh cách khởi tạo dưới cùng kiến trúc, seed và ngân sách huấn luyện

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Kích hoạt và khởi tạo  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, biểu diễn và phương pháp tối ưu dựa trên kết quả thực nghiệm.

Khi một mạng sâu học chậm hoặc loss dao động, một lời giải thường được đề xuất là “đổi cách khởi tạo trọng số”. Nhưng để biết **khởi tạo có thật sự tạo ra khác biệt**, phải tổ chức thí nghiệm công bằng: cùng kiến trúc, hàm kích hoạt, dữ liệu, cách chia tập, seed được kiểm soát, số bước cập nhật và ngân sách tìm siêu tham số. Nếu đồng thời đổi số tầng, optimizer hoặc learning rate, kết quả không còn chỉ phản ánh cách khởi tạo.

Bài này xây dựng quy trình so sánh các phương án như **khởi tạo mặc định của PyTorch, Xavier/Glorot, He/Kaiming, orthogonal** và những đối chứng có chủ đích. Ta phân tích tác động của chúng lên kích hoạt (*forward signal*), gradient (*backward signal*), tốc độ hội tụ và chất lượng trên dữ liệu chưa thấy; sau đó hiện thực một thí nghiệm PyTorch có thể chạy lại.

Sau khi học, bạn có thể:

1. Giải thích vì sao thang đo trọng số lúc bắt đầu ảnh hưởng đến activation và gradient qua nhiều tầng.
2. Phân biệt các giả định, công thức và giới hạn của Xavier, He, orthogonal, mặc định framework và khởi tạo bằng 0.
3. Thiết kế phép so sánh **chỉ thay một yếu tố chính**: phương pháp khởi tạo.
4. Hiểu đúng ý nghĩa của **cùng seed**, cách kiểm soát thứ tự minibatch và sự khác biệt giữa số bước cập nhật với thời gian chạy thực.
5. Đọc báo cáo nhiều seed, gradient theo tầng, loss và metric validation/test để đưa ra kết luận có giới hạn.

## 1. Vì sao khởi tạo là một biến thí nghiệm quan trọng?

### 1.1. Trọng số đầu tiên quyết định tín hiệu đi qua mạng

Xét tầng truyền thẳng:

\[
\mathbf z_\ell = W_\ell \mathbf h_{\ell-1}+\mathbf b_\ell,
\qquad
\mathbf h_\ell=\phi(\mathbf z_\ell).
\]

Giá trị ban đầu của \(W_\ell\) ảnh hưởng đến phân phối tiền kích hoạt \(\mathbf z_\ell\); phân phối này lại quyết định các đầu ra sau hàm kích hoạt \(\phi\). Nếu các tầng làm tín hiệu giảm dần, biểu diễn ở tầng sâu có thể mất khác biệt giữa các mẫu. Nếu các tầng liên tục khuếch đại, giá trị có thể trở nên quá lớn hoặc tạo điều kiện số học bất ổn.

Backpropagation cũng chịu tác động đó. Với Jacobian \(J_\ell=\partial \mathbf h_\ell/\partial \mathbf h_{\ell-1}\), gradient tại tầng sớm liên quan đến tích:

\[
\frac{\partial \mathcal L}{\partial \mathbf h_k}
=J_{k+1}^{\top}J_{k+2}^{\top}\cdots J_L^{\top}
\frac{\partial \mathcal L}{\partial \mathbf h_L}.
\]

Các giá trị kỳ dị và hướng của các Jacobian ảnh hưởng đến gradient đi ngược. **Khởi tạo có thể thay đổi tình trạng biến mất/bùng nổ gradient ngay từ bước 0**, trước khi optimizer cập nhật bất kỳ trọng số nào.

~~~mermaid
flowchart LR
    A["Cách khởi tạo W, b"] --> B["Phân phối z ở mỗi tầng"]
    B --> C["Activation / độ bão hòa"]
    C --> D["Jacobian qua các tầng"]
    D --> E["Gradient tại các tầng sớm"]
    E --> F["Bước cập nhật của optimizer"]
    F --> G["Đường cong train/validation"]
~~~

Các mũi tên phản ánh những mối liên hệ cần đo, không khẳng định chỉ có khởi tạo quyết định kết quả cuối: cấu trúc dữ liệu, loss, learning rate, optimizer, normalization, residual connections và cách lấy batch cũng góp phần quan trọng.

### 1.2. Khởi tạo tác động lên hai vấn đề khác nhau

| Vấn đề | Quan sát có thể gặp | Cần đo |
|---|---|---|
| **Dòng tín hiệu forward** | Phương sai activation giảm về 0 hoặc phóng đại qua tầng; sigmoid/tanh bão hòa; nhiều ReLU tắt | RMS, độ lệch chuẩn, giá trị cực trị và tỷ lệ activation bằng 0 theo tầng |
| **Dòng gradient backward** | Gradient ở đầu mạng rất nhỏ hoặc tăng vọt; loss bất ổn | Norm/RMS gradient theo tầng, tỷ lệ `NaN/Inf`, mức cập nhật tương đối |
| **Hội tụ khi huấn luyện** | Loss giảm rất chậm hoặc dao động; sensitivity với learning rate | Train/validation loss tại cùng số bước, số bước đạt mục tiêu đã định |
| **Khả năng tổng quát hóa** | Train loss tốt nhưng validation/test kém | Metric trên tập chưa dùng để cập nhật trọng số |
| **Tài nguyên thực** | Thí nghiệm chậm, quá bộ nhớ, phải biên dịch/lặp nhiều lần | Thời gian, bộ nhớ, số lần chạy và ngân sách tuning |

Gradient rất nhỏ không tự động là lỗi nếu mô hình đã hội tụ. Ngược lại, gradient lớn không mặc nhiên là học tốt: nó có thể gây cập nhật không ổn định. Đánh giá phải liên kết các đo lường này với loss và metric.

## 2. Hai đại lượng: fan-in và fan-out

Với tầng tuyến tính có \(d_{\text{in}}\) đặc trưng đầu vào và \(d_{\text{out}}\) đặc trưng đầu ra:

- **fan-in** \(=d_{\text{in}}\): số nguồn tín hiệu đi vào một neuron.
- **fan-out** \(=d_{\text{out}}\): số đơn vị đầu ra nhận thông tin từ lớp.

Trong PyTorch, `nn.Linear(d_in, d_out).weight` có shape `[d_out, d_in]`. Với convolution, fan-in/fan-out còn bao gồm số kênh và kích thước kernel theo quy ước tính của lớp.

Giả sử các thành phần \(x_j\) có kỳ vọng bằng 0 và phương sai tương đương nhau, các trọng số \(w_{ij}\) cũng có kỳ vọng bằng 0, và các hạng tử trong tổng độc lập theo giả định lý tưởng; đồng thời bỏ qua bias. Với:

\[
z_i=\sum_{j=1}^{d_{\text{in}}}w_{ij}x_j,
\]

ta có xấp xỉ:

\[
\operatorname{Var}(z_i)
\approx d_{\text{in}}\operatorname{Var}(w_{ij})
\operatorname{Var}(x_j).
\]

Nếu chọn \(\operatorname{Var}(w)\) không thích hợp, phương sai có thể thay đổi theo mỗi tầng. **Mục tiêu lý thuyết của các khởi tạo dựa trên phương sai** là giữ tín hiệu forward/backward trong một thang đo hợp lý ở những giả định nhất định.

Các giả định về độc lập, phân phối tương tự giữa các neuron và kiến trúc đơn giản không luôn đúng trong mạng thực. Có attention, residual, normalization hoặc kết nối chia sẻ tham số, công thức cơ bản chỉ là điểm xuất phát.

## 3. Những phương án khởi tạo cần so sánh

### 3.1. Khởi tạo mặc định của `nn.Linear`

Một tầng `nn.Linear` khi được tạo bởi PyTorch có bộ khởi tạo mặc định cho trọng số và bias. Trong cách hiện thực thông dụng, các trọng số có phân phối đều với biên \(\pm1/\sqrt{\mathrm{fan\_in}}\), tương ứng một dạng Kaiming uniform với tham số làm ra thang đo đó. Không nên đồng nhất **mặc định của mọi layer** với một quy tắc duy nhất: `Conv2d`, `Embedding`, `LSTM` hoặc layer tùy biến có thể dùng mặc định khác.

Đây là đối chứng hữu ích vì nó phản ánh điều nhà phát triển có thể nhận được khi chỉ tạo layer và không can thiệp vào trọng số. Trong thí nghiệm của bài, **bias được đặt về 0 ở mọi phương án** để so sánh tập trung hơn vào trọng số; vì vậy đối chứng này là *mặc định trọng số của Linear với bias đồng nhất bằng 0*.

### 3.2. Xavier/Glorot

Khởi tạo Xavier/Glorot thường chọn phương sai trọng số:

\[
\boxed{\operatorname{Var}(W_{ij})=
\frac{2}{\mathrm{fan\_in}+\mathrm{fan\_out}}}
\]

cho bản có gain bằng 1, với các dạng uniform hoặc normal:

\[
\begin{aligned}
W_{ij}&\sim\mathcal U(-a,a),
&a&=\sqrt{\frac{6}{\mathrm{fan\_in}+\mathrm{fan\_out}}},\\
\text{hoặc } W_{ij}&\sim\mathcal N(0,\sigma^2),
&\sigma^2&=\frac{2}{\mathrm{fan\_in}+\mathrm{fan\_out}}.
\end{aligned}
\]

Xavier được xây dựng để cân bằng thang tín hiệu forward/backward trong các điều kiện lý tưởng. Nó thường được thử cùng tanh hoặc các tầng tuyến tính có kích hoạt phù hợp; hệ số `gain` có thể điều chỉnh theo phi tuyến. Khi dùng Xavier gain 1 trên ReLU sâu, không được mặc định đó là lựa chọn tối ưu; việc co tín hiệu vẫn có thể xuất hiện.

~~~python
torch.nn.init.xavier_uniform_(linear.weight, gain=1.0)
torch.nn.init.zeros_(linear.bias)
~~~

Đoạn trên giả sử đã có biến `linear` là một `nn.Linear`; ví dụ thí nghiệm đầy đủ ở mục 7 tạo và khởi tạo layer thực tế.

### 3.3. He/Kaiming cho ReLU

Với ReLU và một số giả định về phân phối đối xứng trước kích hoạt, **He/Kaiming forward** thường chọn:

\[
\boxed{\operatorname{Var}(W_{ij})\approx
\frac{2}{\mathrm{fan\_in}}.}
\]

Lý do trực giác: ReLU đưa phần âm về 0, làm giảm **moment bậc hai** của tín hiệu sau kích hoạt trong trường hợp phân phối đối xứng quanh 0; phương sai trọng số lớn hơn giúp bù đắp. Không nên diễn giải máy móc rằng “ReLU luôn làm phương sai giảm đúng một nửa”: đầu ra ReLU có trung bình khác 0, nên phương sai và moment bậc hai không giống nhau.

~~~python
torch.nn.init.kaiming_normal_(
    linear.weight, mode="fan_in", nonlinearity="relu"
)
torch.nn.init.zeros_(linear.bias)
~~~

Hai chế độ thường gặp:

- `fan_in`: hướng đến việc bảo toàn thang tín hiệu forward.
- `fan_out`: hướng đến việc bảo toàn thang gradient backward theo giả định dùng trong phép suy ra.

Với Leaky ReLU, cần cấu hình độ dốc âm phù hợp khi tính gain. Với tanh, GELU, SiLU hoặc attention, không thể chỉ gắn nhãn “Kaiming” rồi kết luận chắc chắn phù hợp mà không xem activation/kiến trúc.

### 3.4. Khởi tạo orthogonal

Khởi tạo trực giao tạo ma trận có các hàng hoặc cột trực giao (tùy hình dạng) rồi nhân hệ số `gain`. Với ma trận vuông lý tưởng \(Q^\top Q=I\), phép nhân \(Q\) có thể giữ chuẩn vector trước khi áp dụng activation; khi ghép với gain phù hợp có thể hỗ trợ dòng tín hiệu qua mạng.

~~~python
torch.nn.init.orthogonal_(
    linear.weight, gain=torch.nn.init.calculate_gain("relu")
)
~~~

Tuy nhiên, một tầng hình chữ nhật không thể đồng thời có mọi hàng và mọi cột trực chuẩn; ReLU, bias, dữ liệu và nhiều tầng liên tiếp cũng làm thay đổi Jacobian. **Orthogonal không bảo đảm gradient không biến mất hoặc bùng nổ**; phải quan sát thực nghiệm.

### 3.5. Trọng số rất nhỏ và bằng 0: hai đối chứng cảnh báo

**Trọng số rất nhỏ** như `Normal(0, 0.01²)` ở mọi tầng có thể làm tín hiệu và gradient co mạnh khi mạng đủ sâu, đặc biệt khi không có residual/normalization. Nhưng không thể kết luận nó luôn thất bại ở mọi kiến trúc.

**Tất cả trọng số và bias ở tầng ẩn bằng 0** thường gây vấn đề **đối xứng neuron**. Các đơn vị cùng tầng bắt đầu giống nhau và nhận cập nhật tương tự; với ReLU tại 0, gradient theo nhánh đó trong PyTorch cũng bằng 0. Mạng nhiều tầng vì vậy có thể không học được đặc trưng đa dạng. Khởi tạo 0 toàn bộ trọng số tầng ẩn là **đối chứng âm** để minh họa, không phải khuyến nghị huấn luyện.

Trái lại, một số kiến trúc residual chủ động đặt **một thành phần cuối nhánh residual** gần hoặc bằng 0 để khối ban đầu gần identity. Không được suy từ thực hành này rằng khởi tạo toàn bộ mạng bằng 0 là hợp lý.

### 3.6. Bảng giả thuyết trước thí nghiệm

| Phương án | Cách đặt trọng số tầng ẩn | Điều dự đoán cần kiểm chứng |
|---|---|---|
| `linear_default` | Mặc định `nn.Linear`, bias được đồng nhất bằng 0 | Mốc kỹ thuật gần với cách dùng framework trực tiếp |
| `xavier_uniform` | Xavier uniform, gain = 1 | Dòng tín hiệu phụ thuộc mức hợp với ReLU và độ sâu |
| `kaiming_normal` | He normal, `fan_in`, ReLU | Có thể giữ moment forward hợp lý hơn cho ReLU sâu |
| `orthogonal_relu` | Orthogonal, gain = \(\sqrt2\) | Có thể ổn định một số hướng tín hiệu; cần đo thực tế |
| `tiny_normal` | Normal mean 0, std 0.01 | Nguy cơ gradient/activation rất nhỏ |
| `all_zero_hidden` | Mọi trọng số tầng ẩn bằng 0 | Đối chứng âm về đối xứng và gradient, không dùng làm mô hình ứng viên |

Đây là **các giả thuyết**, không phải kết quả đo. Thứ hạng cuối cùng có thể thay đổi theo dataset, số tầng, activation, optimizer, seed và ràng buộc hệ thống.

## 4. Thế nào là so sánh “cùng kiến trúc”?

### 4.1. Giữ nguyên mọi yếu tố ngoài khởi tạo

Trong một thí nghiệm nhận dạng mẫu từ vector đặc trưng:

| Yếu tố | Cấu hình minh họa cần cố định |
|---|---|
| **Kiến trúc** | 7 tầng ẩn Linear + ReLU, width = 64, đầu ra Linear(64,1) |
| **Đầu vào** | 16 đặc trưng cho mỗi mẫu; đầu ra là một logit nhị phân |
| **Loss** | `BCEWithLogitsLoss` hoặc `binary_cross_entropy_with_logits` với reduction mean |
| **Optimizer** | AdamW, learning rate \(10^{-3}\), weight decay \(10^{-4}\) |
| **Kích hoạt** | ReLU ở mọi tầng ẩn, không dropout và không normalization |
| **Dữ liệu** | Một bộ train/validation/test cố định và tiền xử lý giống nhau |
| **Batch** | 128 mẫu một bước; cùng chuỗi chỉ số minibatch trong từng seed |
| **Ngân sách huấn luyện** | 400 optimizer steps, không early stopping trong lần so sánh chính |
| **Đánh giá** | Cùng các bước checkpoint, cùng chỉ số, ngưỡng phân loại 0,5 |
| **Thiết bị** | Cùng CPU/GPU, dtype, phiên bản framework và cấu hình đo |
| **Biến thay đổi chính** | Cách khởi tạo **trọng số tầng ẩn** |

Chỉ cần thay ReLU thành tanh mà giữ nguyên phương pháp khởi tạo, ta đã mở thêm biến **hàm kích hoạt**, làm kết luận về khởi tạo khó tách. Nếu muốn so sánh cặp *activation × initialization*, hãy thiết kế một thí nghiệm nhân tố riêng, ví dụ tanh–Xavier và ReLU–Kaiming, và thừa nhận khi đó hai yếu tố cùng thay đổi.

Trong thí nghiệm chính, **trọng số tầng đầu ra được giữ cùng giá trị trong từng seed cho mọi phương án**. Việc này giúp cô lập tác động của khởi tạo tầng ẩn. Nó cũng có nghĩa kết luận chỉ áp dụng trực tiếp cho phép thay trọng số tầng ẩn, không phải đánh giá mọi cách khởi tạo có thể áp dụng cho toàn bộ mạng.

### 4.2. “Cùng kiến trúc” phải bao gồm đường truyền gradient

Số neuron và số layer giống nhau chưa đủ nếu một biến thể có residual, normalization, dropout hoặc thay thứ tự `Linear → ReLU`. Những yếu tố này làm thay đổi Jacobian, số phép tính và cách chạy train/eval. Để cô lập hiệu ứng init:

1. Tạo cùng loại model bằng **một hàm dựng duy nhất**.
2. Giữ nguyên shape, thứ tự và cách kết nối của layer.
3. Chỉ thay hàm điền giá trị ban đầu vào tham số đã chọn.
4. Tạo optimizer **mới** cho mỗi model, với cùng siêu tham số và trạng thái ban đầu.
5. Bảo đảm mọi phiên bản đều train/eval theo cùng lịch và thang loss.

Đối với CNN, cần giữ kernel, padding, stride và layout; Transformer phải giữ attention heads, độ sâu, normalization và vị trí residual; GNN phải giữ rule message passing, neighborhood sampling và batching.

## 5. “Cùng seed” nghĩa là gì, và **không** nghĩa là gì?

### 5.1. Seed điều khiển dòng số ngẫu nhiên

Một pseudo-random generator với cùng seed và cùng chuỗi lời gọi thường tạo cùng chuỗi số trên môi trường tương thích. Tuy nhiên:

- Xavier, Kaiming và orthogonal **biến đổi số ngẫu nhiên bằng những thuật toán khác nhau**. Đặt seed bằng nhau **không khiến trọng số đầu ra giống nhau**; nếu giống nhau thì không còn là so sánh các cách khởi tạo khác nhau.
- Khi khởi tạo một model mới, số lần lấy ngẫu nhiên trong từng phương pháp có thể khác. Nếu đồng thời dùng chung generator cho minibatch hoặc dropout, thứ tự dữ liệu có thể bị thay đổi **một cách vô ý**.
- Seed chung không bảo đảm kết quả **bitwise identical** trên mọi GPU, phiên bản thư viện và thuật toán song song.

Một quy ước thực nghiệm tốt là dùng **seed theo cặp**:

~~~text
Seed 17: default, Xavier, Kaiming, Orthogonal, ...
Seed 29: default, Xavier, Kaiming, Orthogonal, ...
Seed 43: default, Xavier, Kaiming, Orthogonal, ...
~~~

Trong **mỗi seed**, mọi phương án nhận cùng tập train/validation/test, cùng chuỗi minibatch và cùng trọng số khởi tạo của các tầng được giữ cố định. Từ seed này sang seed khác, các phương án cùng chịu sự thay đổi của điều kiện ngẫu nhiên tương ứng. Ta có thể so sánh **độ chênh trong từng seed**, thay vì lấy lần tốt nhất của phương án A so với lần tệ nhất của B.

### 5.2. Tách các nguồn ngẫu nhiên

Các nguồn cần kiểm soát gồm:

- **Phân chia dữ liệu:** chia train/validation/test trước và giữ nguyên với mọi phương án.
- **Khởi tạo model:** reset seed trước khi tạo model hoặc dùng generator phù hợp.
- **Thứ tự batch:** tạo chuỗi chỉ số minibatch bằng generator **độc lập** với lời gọi khởi tạo trọng số.
- **Data augmentation:** nếu dùng, cố gắng áp cùng biến đổi ngẫu nhiên tương ứng cho cùng mẫu trong các nhánh so sánh, hoặc thiết kế random streams riêng và ghi lại.
- **Dropout và lớp stochastic:** nếu muốn cô lập init, có thể loại khỏi benchmark ban đầu; nếu giữ, cần kiểm soát hoặc ghi nhận luồng ngẫu nhiên.
- **Backend song song:** nếu cần tái lập chặt, xem xét thuật toán deterministic phù hợp, đặc biệt trên GPU, và báo cáo giới hạn.

**Cùng seed là điều kiện cần để tăng khả năng tái lập**, không phải bằng chứng kết quả đã tái lập. Nên chạy nhiều seed và ghi chênh lệch kết quả.

### 5.3. Khi nào chạy nhiều seed?

Với một seed, thí nghiệm trả lời câu hỏi “chuyện gì xảy ra trong lần chạy này”. Để so sánh bền vững hơn, nên dùng ít nhất vài seed độc lập, có thể bắt đầu ba seed để học quy trình rồi mở rộng khi kết luận có ý nghĩa thực tiễn.

Ví dụ, kết quả giả định trên validation:

| Seed | Xavier F1 | Kaiming F1 | Hiệu \(F1_K-F1_X\) |
|---:|---:|---:|---:|
| 17 | 0,76 | 0,79 | +0,03 |
| 29 | 0,82 | 0,81 | −0,01 |
| 43 | 0,74 | 0,80 | +0,06 |

Chênh lệch trung bình trong **ví dụ giả định** là:

\[
\bar\Delta=(0{,}03-0{,}01+0{,}06)/3\approx0{,}0267.
\]

Với chỉ ba seed, mức chênh nhỏ và có seed đảo chiều, **không đủ để khẳng định** Kaiming sẽ thắng trong mọi lần huấn luyện. Để kết luận nghiêm túc, cần thêm seed và khoảng tin cậy/khoảng biến thiên phù hợp, đồng thời xác nhận trên tập kiểm thử đã giữ độc lập.

## 6. “Cùng ngân sách huấn luyện” cần định nghĩa cụ thể

### 6.1. Số epoch, optimizer step và số mẫu đã xử lý

**Epoch** là một lượt đi qua tập train theo quy tắc DataLoader; **optimizer step** là một lần cập nhật tham số. Với dataset kích thước \(N\), batch size \(B\) và `drop_last`, số step/epoch có thể khác. Nếu có gradient accumulation, số microbatch cũng khác số lần optimizer cập nhật.

Để cô lập khởi tạo, một cách đơn giản là:

\[
\text{BUDGET}=(S,B,\text{optimizer},\text{scheduler}),
\]

trong đó \(S\) là số **optimizer steps**, \(B\) là batch size. Trong ví dụ này đặt \(S=400\), \(B=128\), cùng chuỗi chỉ số batch và không dùng early stopping. Dữ liệu được lấy mẫu có hoàn lại để tạo một lịch step cố định; vì thế **400 step không được gọi là số epoch cụ thể**.

Với batch cố định, lượng phần tử được dùng để cập nhật tính theo lượt là \(400\times128=51\,200\) mẫu (*sample exposures*, có thể trùng lặp). Đây không phải 51.200 mẫu duy nhất.

### 6.2. Vì sao không dừng sớm tùy phương án ở lần so sánh chính?

Nếu Xavier dừng ở bước 120 còn Kaiming chạy đến bước 400, điểm cuối trộn lẫn **init** với **số bước đã học**. Trong thí nghiệm cô lập, hãy báo kết quả tại các mốc giống nhau, chẳng hạn bước 0, 100, 200 và 400, và lấy **checkpoint bước 400** làm so sánh chính.

Có thể tổ chức **thí nghiệm phụ** về hiệu quả thời gian: đo số bước đến khi đạt một ngưỡng validation cố định. Khi đó tiêu chí dừng và ngân sách tối đa phải thống nhất, đồng thời trình bày đây là một mục tiêu đo khác.

### 6.3. Số bước giống nhau không có nghĩa thời gian máy giống nhau

Các khởi tạo thường chỉ khác giai đoạn đầu của mạng cùng kiến trúc nên chi phí mỗi forward/backward có thể gần nhau, nhưng điều này cần đo, không được mặc định. Nếu một biến thể bị `NaN` ở bước 70, không thể coi đó là một run hoàn thành 400 step; hãy ghi **run mất ổn định tại bước 70**.

Có hai ngân sách cần phân biệt:

1. **Ngân sách học:** số optimizer steps, số mẫu được xử lý, số lượt truy cập dữ liệu.
2. **Ngân sách thực thi:** giây GPU/CPU, bộ nhớ, năng lượng và chi phí tuning.

Nên báo **cả hai**, nhưng chỉ chọn một quy tắc chính trước khi chạy. Ví dụ trong bài ưu tiên **cùng optimizer steps**, thời gian thực thi là chỉ số bổ sung.

## 7. Thí nghiệm PyTorch tự chứa: chỉ thay khởi tạo tầng ẩn

Ví dụ sau sử dụng **dữ liệu tổng hợp để học phương pháp**, không phải benchmark chuẩn của ngành. Mô hình có 7 tầng ẩn ReLU, mỗi tầng width 64, cùng đầu ra một logit. Nhãn nhị phân phụ thuộc **tương tác phi tuyến** giữa các đặc trưng nên mạng có lý do để học biểu diễn, thay vì chỉ mô phỏng một ranh giới tuyến tính.

### 7.1. Sinh và cố định dữ liệu một lần

~~~python
import math
import torch
import torch.nn.functional as F
from torch import nn

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
DATA_SEED = 2026

# Sinh dữ liệu trên CPU bằng generator riêng, độc lập với seed của mô hình.
data_gen = torch.Generator(device="cpu").manual_seed(DATA_SEED)
X = torch.randn(5120, 16, generator=data_gen)
score = (
    X[:, 0] * X[:, 1]
    + 0.5 * torch.sin(2.0 * X[:, 2])
    - 0.25 * X[:, 3]
)
y = (score > 0).float().unsqueeze(1)  # [5120, 1]

# Chia cố định 4096 train / 512 validation / 512 test.
order = torch.randperm(X.shape[0], generator=data_gen)
tr, va, te = order[:4096], order[4096:4608], order[4608:]
X_train, y_train = X[tr], y[tr]
X_val, y_val = X[va], y[va]
X_test, y_test = X[te], y[te]

assert X_train.shape == (4096, 16)
assert X_val.shape == (512, 16)
assert X_test.shape == (512, 16)
assert y_train.shape == (4096, 1)
~~~

Trong ví dụ, ta chưa chuẩn hóa vì các biến đầu vào được sinh từ phân phối chuẩn đơn vị và bài chỉ tập trung vào init. Với dữ liệu thực, cần kiểm tra đơn vị từng đặc trưng, tính tham số chuẩn hóa **chỉ trên train** và áp cùng phép biến đổi cho validation/test. Nếu có nhiều ảnh của cùng sản phẩm hoặc chuỗi của cùng một thiết bị, phải chia theo nhóm/thời gian để tránh rò rỉ.

### 7.2. Dùng một định nghĩa model duy nhất

~~~python
class DeepMLP(nn.Module):
    def __init__(self, input_dim=16, width=64, hidden_layers=7):
        super().__init__()
        self.hidden = nn.ModuleList(
            [nn.Linear(input_dim, width)]
            + [nn.Linear(width, width)
               for _ in range(hidden_layers - 1)]
        )
        self.head = nn.Linear(width, 1)

    def forward(self, x):
        for layer in self.hidden:
            x = F.relu(layer(x))
        return self.head(x)  # [B, 1], raw logits

def make_model(method, seed):
    # Reset cùng seed khi tạo từng model của cùng một lượt so sánh.
    torch.manual_seed(seed)
    model = DeepMLP()

    with torch.no_grad():
        # Đồng nhất tất cả bias để cô lập so sánh trọng số.
        for layer in [*model.hidden, model.head]:
            nn.init.zeros_(layer.bias)

        for layer in model.hidden:
            if method == "linear_default":
                # Giữ weight do nn.Linear sinh mặc định.
                pass
            elif method == "xavier_uniform":
                nn.init.xavier_uniform_(layer.weight, gain=1.0)
            elif method == "kaiming_normal":
                nn.init.kaiming_normal_(
                    layer.weight, mode="fan_in", nonlinearity="relu"
                )
            elif method == "orthogonal_relu":
                nn.init.orthogonal_(layer.weight, gain=math.sqrt(2.0))
            elif method == "tiny_normal":
                nn.init.normal_(layer.weight, mean=0.0, std=0.01)
            elif method == "all_zero_hidden":
                nn.init.zeros_(layer.weight)
            else:
                raise ValueError(f"Unknown initialization: {method}")

    # Head weight được giữ từ constructor, giống nhau trong cùng seed.
    return model.to(DEVICE)

METHODS = [
    "linear_default",
    "xavier_uniform",
    "kaiming_normal",
    "orthogonal_relu",
    "tiny_normal",
    "all_zero_hidden",
]
~~~

Các điểm kiểm soát trong mã:

- Cấu trúc model, số tham số và số phép toán giống nhau giữa các phương án.
- Mỗi lần `make_model(method, seed)`, các tầng đều được tạo sau cùng một thao tác reset seed. Trọng số tầng đầu ra sau constructor **giống nhau trong một seed** vì phần khởi tạo riêng chỉ tác động các tầng ẩn.
- Mọi bias bị đưa về 0; phần so sánh chỉ thay cách khởi tạo **hidden weight**.
- Không dùng dropout/BatchNorm/residual, giúp tránh một số nguồn biến động khi quan sát gradient. Điều này làm thí nghiệm **có tính cô lập**, nhưng chưa đại diện cho mọi mạng sản xuất.
- Khởi tạo bằng 0 chỉ là **đối chứng âm**. Không dùng kết quả của nó để kết luận mọi kiến trúc đặt trọng số một phần bằng 0 đều bất khả thi.

### 7.3. Tạo lịch minibatch độc lập với khởi tạo

Để mọi phương án trong cùng seed nhìn thấy **đúng các batch theo cùng thứ tự**, dùng generator CPU riêng:

~~~python
STEPS = 400
BATCH_SIZE = 128
LR = 1e-3
WEIGHT_DECAY = 1e-4

def batch_schedule(seed, steps=STEPS):
    batch_gen = torch.Generator(device="cpu").manual_seed(10_000 + seed)
    # Lấy mẫu có hoàn lại từ train; các lần chạy cùng seed có chỉ số giống nhau.
    return [
        torch.randint(len(X_train), (BATCH_SIZE,), generator=batch_gen)
        for _ in range(steps)
    ]
~~~

Không dùng một generator toàn cục được tiêu thụ xen kẽ bởi init, DataLoader và dropout; cách đó có thể khiến batch thay đổi khi đổi thuật toán khởi tạo, mặc dù seed đầu tiên giống nhau.

### 7.4. Đánh giá và ghi gradient

~~~python
@torch.no_grad()
def evaluate(model, X_cpu, y_cpu):
    model.eval()
    logits = model(X_cpu.to(DEVICE))
    target = y_cpu.to(DEVICE)
    loss = F.binary_cross_entropy_with_logits(logits, target)

    predicted = torch.sigmoid(logits) >= 0.5
    actual = target >= 0.5
    tp = int((predicted & actual).sum().item())
    fp = int((predicted & ~actual).sum().item())
    fn = int((~predicted & actual).sum().item())

    # Quy ước minh họa khi không có mẫu dự đoán dương.
    precision = tp / (tp + fp) if tp + fp > 0 else 0.0
    recall = tp / (tp + fn) if tp + fn > 0 else 0.0
    f1 = (
        2.0 * precision * recall / (precision + recall)
        if precision + recall > 0 else 0.0
    )
    accuracy = (predicted == actual).float().mean().item()
    return {
        "bce": loss.item(),
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }

def gradient_rms(parameter):
    if parameter.grad is None:
        return float("nan")
    return parameter.grad.detach().square().mean().sqrt().item()

def initial_diagnostics(model):
    # Một batch chung, đo gradient trước bước cập nhật đầu tiên.
    idx = torch.arange(BATCH_SIZE)
    model.train()
    model.zero_grad(set_to_none=True)
    logit = model(X_train[idx].to(DEVICE))
    loss = F.binary_cross_entropy_with_logits(
        logit, y_train[idx].to(DEVICE)
    )
    loss.backward()
    report = {
        "initial_probe_loss": loss.detach().item(),
        "grad_first_hidden_rms": gradient_rms(model.hidden[0].weight),
        "grad_last_hidden_rms": gradient_rms(model.hidden[-1].weight),
        "grad_head_rms": gradient_rms(model.head.weight),
    }
    model.zero_grad(set_to_none=True)  # Probe không được làm thay đổi update.
    return report
~~~

**Vì sao dùng gradient RMS?** Norm \(L_2\) của tensor nhiều phần tử thường lớn hơn tensor ít phần tử ngay cả khi từng phần tử có độ lớn tương đương. RMS \(\sqrt{\sum g_i^2/n}\) giúp đọc thang đo gradient trên mỗi phần tử; vẫn cần đối chiếu shape, loss và số tham số khi so sánh các kiến trúc khác nhau.

### 7.5. Huấn luyện đúng số step và phát hiện run không hợp lệ

~~~python
def run_one(method, seed):
    model = make_model(method, seed)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY
    )
    batches = batch_schedule(seed)
    diagnostics = initial_diagnostics(model)
    checkpoints = {0: evaluate(model, X_val, y_val)}
    steps_completed = 0
    failed_step = None

    for step, idx in enumerate(batches, start=1):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        logits = model(X_train[idx].to(DEVICE))
        target = y_train[idx].to(DEVICE)
        loss = F.binary_cross_entropy_with_logits(logits, target)

        if not bool(torch.isfinite(loss).item()):
            failed_step = step
            break

        loss.backward()
        gradients_finite = all(
            bool(torch.isfinite(p.grad).all().item())
            for p in model.parameters() if p.grad is not None
        )
        if not gradients_finite:
            failed_step = step
            break

        optimizer.step()
        steps_completed = step

        if step in (100, 200, 300, STEPS):
            checkpoints[step] = evaluate(model, X_val, y_val)

    return {
        "method": method,
        "seed": seed,
        "diagnostics": diagnostics,
        "steps_completed": steps_completed,
        "failed_step": failed_step,
        "validation": checkpoints,
        "model": model,
    }

# Mỗi seed tạo các so sánh theo cặp, cùng dữ liệu và lịch minibatch.
SEEDS = [17, 29, 43]
runs = [run_one(method, seed) for seed in SEEDS for method in METHODS]

for r in runs:
    final_val = r["validation"].get(STEPS)
    print(
        r["seed"], r["method"],
        "steps:", r["steps_completed"],
        "failed_step:", r["failed_step"],
        "initial_grad_first:", r["diagnostics"]["grad_first_hidden_rms"],
        "final_val:", final_val,
    )
~~~

**Cách hiểu kết quả:** nếu `failed_step` khác `None` thì run **không hoàn thành ngân sách 400 bước**; không thể chỉ lấy metric bước gần nhất để so ngang với run hoàn thành. Ghi riêng tỷ lệ run thất bại hoặc thời điểm không ổn định.

Trong ví dụ không có checkpointing ra đĩa; `runs` giữ model cuối trong bộ nhớ để tiện học. Với thí nghiệm lớn, nên lưu **cấu hình + metric + checkpoint cần thiết** theo từng seed và phương án, tránh giữ nhiều mạng lớn đồng thời. Tập `X_test, y_test` được chuẩn bị nhưng **chưa dùng** trong quá trình chọn phương án.

Mã trên dùng PyTorch cơ bản, không yêu cầu tải dữ liệu bên ngoài. Kết quả cụ thể phụ thuộc phiên bản thư viện, thiết bị và thuật toán backend; vì vậy không đưa ra các con số thực nghiệm giả dưới dạng kết quả chạy thật.

## 8. Kiểm chứng tính công bằng trước khi đọc kết quả

### 8.1. Đối chiếu mô hình và tham số

Một phép so sánh chỉ có ý nghĩa khi các model có **cùng tham số về hình dạng**, dù giá trị khởi tạo khác nhau:

~~~python
models = {m: make_model(m, 17) for m in METHODS}

def parameter_signature(model):
    return [(name, tuple(p.shape)) for name, p in model.named_parameters()]

reference = parameter_signature(models[METHODS[0]])
assert all(parameter_signature(m) == reference for m in models.values())

def count_parameters(model):
    return sum(p.numel() for p in model.parameters())

print("parameters:", count_parameters(models[METHODS[0]]))

# Head weight phải đồng nhất trong một seed vì không khởi tạo lại head.
head_ref = models[METHODS[0]].head.weight.detach()
assert all(
    torch.equal(m.head.weight.detach(), head_ref)
    for m in models.values()
)
~~~

Chỉ số `parameter_signature` kiểm tra cấu trúc nhưng chưa xác nhận toàn bộ đồ thị forward giống nhau. Vì các phương án đều dùng cùng class `DeepMLP` và cùng `forward`, điều kiện kiến trúc được kiểm soát trực tiếp.

### 8.2. Đối chiếu lịch dữ liệu

~~~python
schedule_a = batch_schedule(17)
schedule_b = batch_schedule(17)
schedule_c = batch_schedule(29)

assert all(torch.equal(a, b) for a, b in zip(schedule_a, schedule_b))
assert any(not torch.equal(a, c) for a, c in zip(schedule_a, schedule_c))
~~~

Lịch batch của cùng seed phải giống nhau. Lịch khác seed nên khác nhau trong ví dụ này, nhưng nguyên tắc quan trọng là **mỗi cặp phương án cùng seed nhận lịch giống hệt**. Khi DataLoader dùng nhiều worker, augmentation hoặc đọc dữ liệu phân tán, cần thiết kế cơ chế seed và ghi dữ liệu tách riêng cho từng nguồn ngẫu nhiên.

### 8.3. Không vô tình thay loss hay optimizer

Nếu mô hình A dùng AdamW \(10^{-3}\), mô hình B dùng SGD \(10^{-2}\), kết luận “A hơn B vì initialization” không hợp lệ. Tương tự, nếu A dùng gradient clipping còn B không, clipping có thể làm thay đổi cả tốc độ học và độ ổn định.

Trong mã chính:

- Mọi run bắt đầu từ **optimizer mới**, cùng cấu hình.
- Chỉ số minibatch trong cùng seed giống nhau.
- Không đổi scheduler, weight decay, loss reduction hoặc ngưỡng phân loại.
- Không dùng early stopping khác nhau giữa các phương án.
- Bất kỳ run nào gặp loss/gradient không hữu hạn đều được đánh dấu thất bại, không tự được “cứu” bằng thay learning rate trong cùng bảng so sánh.

## 9. Đo activation và gradient ở **bước 0**

Loss ban đầu và gradient đầu tiên cho thấy cơ chế khởi tạo ảnh hưởng thế nào **trước khi có bất kỳ học tập nào**. Tuy vậy, chỉ nhìn gradient lớp đầu và lớp cuối chưa đủ; có thể khảo sát mọi tầng.

### 9.1. Theo dõi RMS activation và tỷ lệ ReLU bằng 0

~~~python
@torch.no_grad()
def activation_report(model, X_cpu):
    model.eval()
    h = X_cpu.to(DEVICE)
    rows = []
    for i, layer in enumerate(model.hidden):
        z = layer(h)
        h = F.relu(z)
        rows.append({
            "layer": i,
            "pre_activation_rms": z.square().mean().sqrt().item(),
            "post_activation_rms": h.square().mean().sqrt().item(),
            "relu_zero_fraction": (h == 0).float().mean().item(),
        })
    return rows

for method in METHODS:
    m = make_model(method, seed=17)
    stats = activation_report(m, X_train[:128])
    print(method, stats[0], stats[-1])
~~~

Khi trọng số quá nhỏ, `post_activation_rms` có thể giảm theo độ sâu. Khi `all_zero_hidden`, giá trị sau ReLU bằng 0 ở mọi tầng ẩn; tỷ lệ ReLU bằng 0 bằng 1. Tỷ lệ bằng 0 cao **không tự chứng minh nơ-ron đã “chết” vĩnh viễn**: phải kiểm tra nhiều batch và nhiều bước huấn luyện, vì một nơ-ron có thể hoạt động với các đầu vào khác.

### 9.2. Theo dõi gradient theo từng tầng

~~~python
def layer_gradient_report(model, batch_x, batch_y):
    model.zero_grad(set_to_none=True)
    logits = model(batch_x.to(DEVICE))
    loss = F.binary_cross_entropy_with_logits(
        logits, batch_y.to(DEVICE)
    )
    loss.backward()

    rows = []
    for i, layer in enumerate(model.hidden):
        g = layer.weight.grad
        rows.append({
            "layer": i,
            "grad_rms": g.detach().square().mean().sqrt().item()
                        if g is not None else float("nan"),
            "grad_finite": bool(torch.isfinite(g).all().item())
                           if g is not None else False,
        })
    model.zero_grad(set_to_none=True)
    return rows

m = make_model("kaiming_normal", seed=17)
print(layer_gradient_report(m, X_train[:128], y_train[:128]))
~~~

**Đọc theo chuỗi các tầng:** nếu RMS giảm nhiều bậc khi từ tầng cuối quay về tầng đầu, đó là tín hiệu cần tìm nguyên nhân gradient co. Nếu RMS cực lớn hoặc không hữu hạn ở một số tầng, cần kiểm tra gradient bùng nổ hoặc tràn số. Với optimizer thích nghi như AdamW, **mức cập nhật thực** còn phụ thuộc vào trạng thái optimizer và tham số, nên không thể suy tốc độ học chỉ từ raw gradient RMS.

### 9.3. Phân biệt norm, RMS và tỷ lệ cập nhật

Cho tensor gradient có \(n\) phần tử:

\[
\lVert g\rVert_2=\sqrt{\sum_{i=1}^n g_i^2},
\qquad
\operatorname{RMS}(g)=\frac{\lVert g\rVert_2}{\sqrt n}.
\]

Với layer có kích thước khác nhau, RMS có thể dễ so sánh hơn norm tổng. Tuy nhiên, khi một phương án dùng trọng số lớn hơn theo init, cùng gradient RMS chưa có cùng ý nghĩa. Một chỉ số bổ sung là:

\[
r_{\mathrm{update}}=
\frac{\lVert W_{\mathrm{after}}-W_{\mathrm{before}}\rVert_2}
{\lVert W_{\mathrm{before}}\rVert_2+\varepsilon}.
\]

Chỉ số này cần được diễn giải cẩn thận khi \(\lVert W_{\mathrm{before}}\rVert\) gần 0. Đối với đối chứng khởi tạo toàn 0, mẫu số rất nhỏ khiến tỷ lệ không có ý nghĩa nếu không báo đầy đủ cách xử lý.

## 10. Đọc đường cong huấn luyện và quyết định trên validation

### 10.1. Không chọn phương pháp theo một điểm số bước cuối

Giả sử một run có loss bước 400 thấp nhưng giai đoạn đầu bất ổn, còn run khác giảm nhanh hơn đến bước 100 rồi chậm lại. Tùy mục tiêu, hai lựa chọn có thể dẫn đến quyết định khác nhau:

- **Cố định 400 bước:** đánh giá chất lượng ở checkpoint bước 400.
- **Mục tiêu train nhanh:** đo số bước đến một ngưỡng validation chung.
- **Giới hạn độ trễ triển khai:** cùng kiến trúc thường gần nhau về chi phí suy luận, nhưng vẫn cần đo trên phần cứng đích.
- **Ưu tiên độ ổn định:** xem tỷ lệ thất bại/`NaN`, độ biến thiên theo seed và độ nhạy với batch.

Trong lần so sánh chính của bài, ta chọn **validation BCE ở bước 400** làm thước đo lựa chọn trước, sau đó xem accuracy, precision, recall và F1. Nếu bài toán thực có lớp lỗi hiếm hoặc chi phí bỏ sót cao, cần định nghĩa chỉ số chính khác phù hợp trước khi chạy.

### 10.2. Mẫu bảng ghi kết quả

**Đây là biểu mẫu để điền số đo**, không phải dữ liệu đã chạy:

| Phương án | Seed | RMS grad tầng đầu (step 0) | Val BCE @100 | Val BCE @400 | Val F1 @400 | Hoàn thành 400 step? |
|---|---:|---:|---:|---:|---:|---|
| Default | 17 | Đo | Đo | Đo | Đo | Ghi |
| Xavier | 17 | Đo | Đo | Đo | Đo | Ghi |
| Kaiming | 17 | Đo | Đo | Đo | Đo | Ghi |
| Orthogonal | 17 | Đo | Đo | Đo | Đo | Ghi |
| Tiny normal | 17 | Đo | Đo | Đo | Đo | Ghi |
| Zero hidden | 17 | Đo | Đo | Đo | Đo | Ghi |
| ... | 29, 43 | ... | ... | ... | ... | ... |

Với nhiều seed, báo **trung bình**, **độ lệch chuẩn** (mô tả), **trung vị** nếu phân phối lệch, và đặc biệt là **chênh lệch theo cặp** giữa các phương án trên cùng seed. Khi số seed ít, không nên trình bày khoảng tin cậy quá hẹp hoặc tuyên bố vượt trội thống kê từ một vài lần chạy.

### 10.3. Chọn test đúng thời điểm

Tập test của ví dụ đã được tách trước nhưng chưa dùng trong vòng đánh giá init. Quy trình hợp lý:

1. Dùng train để cập nhật; validation để so sánh phương pháp init và chọn cấu hình, trong ngân sách tuning đã công bố.
2. Khóa lựa chọn (và nếu cần, quy tắc gộp kết quả theo seed hoặc cách chọn checkpoint).
3. Chạy đánh giá cuối trên **test độc lập**.
4. Báo kết quả cùng độ biến thiên, confusions, độ trễ và giới hạn dữ liệu.

Nếu liên tục quay lại thay init/hyperparameter sau mỗi lần nhìn test, tập test đã trở thành một phần của quá trình lựa chọn và không còn là ước lượng độc lập đáng tin cậy.

## 11. Kiến trúc khác có thể cần cách khởi tạo khác

Bài thí nghiệm cô lập init trên MLP dùng ReLU. Khi mở rộng sang các kiến trúc khác trong AI_DEEP_LEARNING, cần xác định lại giả định và chỗ áp dụng khởi tạo:

| Dữ liệu/kiến trúc | Cần chú ý khi khởi tạo | Phép đo bổ sung |
|---|---|---|
| **Ảnh / CNN** | fan-in tính cả kernel và kênh; ReLU, BN và skip ảnh hưởng | RMS activation/grad theo block, train/validation accuracy, tốc độ và VRAM |
| **Âm thanh / RNN, LSTM** | Ma trận hồi quy lặp theo thời gian, cổng sigmoid/tanh; thường cân nhắc orthogonal cho recurrent weights | Gradient theo độ dài chuỗi, ổn định hidden state, WER/F1 nếu phù hợp |
| **Văn bản / Transformer** | Attention projections, MLP, residual scale, LayerNorm/RMSNorm; không có một quy tắc duy nhất cho mọi ma trận | Gradient embedding/attention/MLP, ổn định loss, token throughput |
| **Chuỗi thời gian / TCN, Transformer** | Dilated convolution, chuẩn hóa, xử lý chuỗi dài và dự báo tương lai | Lỗi theo horizon, gradient theo tầng/cửa sổ thời gian |
| **Đồ thị / GNN** | Message passing, aggregation, độ phân bố bậc nút, residual và normalization | Gradient theo layer, oversmoothing/oversquashing, metric theo loại nút |

**Không thay đổi hàm kích hoạt trong cùng thí nghiệm cô lập init.** Nếu muốn chứng minh Xavier hợp tanh còn Kaiming hợp ReLU hơn trong bối cảnh cụ thể, làm thí nghiệm khác với ma trận đầy đủ:

| | Xavier | Kaiming | Orthogonal |
|---|---|---|---|
| Tanh | Đo | Đo | Đo |
| ReLU | Đo | Đo | Đo |
| Leaky ReLU | Đo | Đo | Đo |

Trong ma trận này, so sánh theo **hàng** kiểm tra tác động init khi activation cố định. So sánh các hàng hoặc chọn cặp tốt nhất khác nhau giữa hàng sẽ trộn hiệu ứng activation, nên cần báo riêng.

### 11.1. Ảnh hưởng của normalization và residual

BatchNorm/LayerNorm có thể thay đổi phân phối activation, còn residual tạo đường truyền identity cho gradient. Chúng thường làm mạng sâu ổn định hơn trong các bối cảnh phù hợp, nhưng cũng thay đổi mức nhạy với init.

Do đó, có hai câu hỏi nghiên cứu khác nhau:

- **Câu hỏi A:** Với kiến trúc không normalization/residual, init nào giúp học tốt hơn?
- **Câu hỏi B:** Với kiến trúc có normalization/residual đúng như sẽ triển khai, init nào cải thiện chất lượng thêm bao nhiêu?

Không lấy kết quả A rồi khẳng định B nếu chưa đo. Một số mạng hiện đại có các quy tắc init riêng cho nhánh residual hoặc trọng số của attention; nên đánh giá trong toàn bộ thiết kế của kiến trúc.

## 12. Sai lầm thường gặp trong thực nghiệm

### “Đặt cùng seed thì mọi thứ đã công bằng”

Chưa đủ. Seed không tự đồng bộ lịch batch giữa các thuật toán nếu các lời gọi RNG có thứ tự khác nhau. Cần kiểm soát split, augmentation, mô hình, optimizer, precision, thứ tự minibatch và các biến ngẫu nhiên khác.

### “Thay init rồi thay luôn learning rate để phương án đó đẹp hơn”

Khi làm vậy, ta so sánh **pipeline gồm init + learning rate**. Điều này có thể phù hợp nếu mục tiêu là tìm pipeline tốt nhất, nhưng không kết luận được riêng ảnh hưởng của init. Nếu tuning theo từng phương pháp, cần quy định **cùng không gian tìm kiếm và số trial**, rồi công bố rõ.

### “Khởi tạo tốt nhất là phương án có training loss nhỏ nhất”

Train loss chỉ phản ánh mức khớp train; cần xem validation/test, độ ổn định qua seed, thời gian hội tụ và yêu cầu nhiệm vụ. Trong dữ liệu mất cân bằng, accuracy lớn có thể che khuất recall của lớp hiếm.

### “Xavier hoặc Kaiming luôn bảo đảm không biến mất gradient”

Những công thức dựa trên giả định thống kê và thang phương sai, không điều khiển chính xác toàn bộ tích Jacobian. Depth rất lớn, activation bão hòa, normalization và thiết kế residual có thể làm kết quả khác dự đoán. **Gradient RMS theo tầng và loss** là phép kiểm chứng trực tiếp hơn.

### “Orthogonal luôn giữ nguyên mọi gradient”

Với ma trận vuông trực giao, phép nhân tuyến tính có thể giữ chuẩn vector. Nhưng mạng còn có phi tuyến, bias, ma trận không vuông, phép cộng nhánh và loss; tổng thể không còn đơn giản là tích của các phép biến đổi trực giao lý tưởng.

### “Khởi tạo toàn 0 là baseline đủ tốt để làm mạng sâu”

Với các tầng ẩn đồng dạng, khởi tạo toàn 0 gây đối xứng và có thể triệt gradient qua ReLU. Đây là đối chứng để kiểm chứng vấn đề khởi tạo. Nó khác với việc đặt bias bằng 0 hoặc dùng zero initialization **có chọn lọc** ở một nhánh residual.

### “Chạy 400 step trên tất cả phương án có nghĩa là thời gian huấn luyện bằng nhau”

400 step tạo ngân sách cập nhật giống nhau, **không bảo đảm wall-clock giống nhau**. Cần đo thời gian riêng khi so sánh chi phí, và ghi lại run bị lỗi sớm.

### “Một seed chứng minh Kaiming tốt hơn Xavier”

Một seed là một lần thử nghiệm. Cần nhiều seed, phân tích chênh lệch theo cặp và đánh giá dữ liệu độc lập để biết kết luận có bền vững không.

## 13. Tình huống tổng hợp: chọn phương án cho MLP phân loại lỗi sản phẩm

Một nhóm muốn phân loại sản phẩm lỗi/đạt từ 16 đặc trưng ảnh đã trích xuất. Mạng dùng 7 tầng ẩn ReLU, cùng kích thước hidden và loss BCE. Nhóm định so sánh **Xavier, Kaiming, orthogonal và default**.

### 13.1. Thống nhất tiêu chí trước khi chạy

Giả sử mục tiêu triển khai minh họa yêu cầu recall lớp lỗi ít nhất 90%, precision ít nhất 70% và p95 độ trễ suy luận dưới 100 ms. Trong thí nghiệm init, nhóm đặt chỉ số chính ban đầu là **validation BCE ở bước 400** để đo chất lượng tối ưu chung; sau đó kiểm tra precision/recall tại ngưỡng được chọn từ validation. Việc mô hình đạt BCE thấp **không tự bảo đảm** đạt hai ngưỡng nghiệp vụ.

Chỉ số phụ: initial gradient RMS ở ba tầng đại diện, số run có `NaN/Inf`, time per 400 steps, tỷ lệ ReLU bằng 0 và biến thiên giữa năm seed.

### 13.2. Diễn giải ba kết quả giả định

**Tình huống A:** Xavier và Kaiming có BCE validation cuối gần nhau, nhưng Kaiming hội tụ nhanh hơn trong 100 bước đầu. Nếu sản phẩm cần huấn luyện lại rất thường xuyên và chỉ có 100 bước cập nhật, lợi ích này có thể đáng quan tâm. Với ngân sách chính 400 bước, phải dựa vào kết quả 400 bước để chọn.

**Tình huống B:** Kaiming có loss trung bình tốt hơn, nhưng một seed rất kém; orthogonal ổn định hơn qua seed. Khi đó lựa chọn phụ thuộc mức chấp nhận biến động và chi phí chạy lại. Không nên lấy một seed tốt nhất để công bố kết quả chính.

**Tình huống C:** Tất cả phương án đều có recall dưới 90% trên validation, dù tốc độ học khác nhau. Điều này không thể giải quyết chỉ bằng chọn init “thắng cuộc”; nhóm cần xem dữ liệu, kiến trúc, nhãn, ngưỡng và cách tạo đặc trưng. Không chuyển sang test nhiều lần để tìm ngưỡng thắng.

### 13.3. Kết luận có thể bảo vệ được

Một phát biểu có căn cứ cần bao gồm **điều kiện và bằng chứng**, ví dụ:

> “Trên dữ liệu phiên bản X, MLP 7 tầng ẩn ReLU, AdamW 400 bước và ba seed đã định, phương án Kaiming có validation BCE trung bình thấp hơn Xavier. Chúng tôi đã so sánh cùng split, thứ tự minibatch và budget; mức chênh và tính ổn định được trình bày theo seed. Kết quả chưa khẳng định phương án đó tốt nhất cho CNN/Transformer hay cho bộ dữ liệu khác.”

Đây là **mẫu câu báo cáo**, không phải tuyên bố kết quả của mã trong bài.

## 14. Bài tập thực hành và đáp án tự đối chiếu

### Bài 1 — Tính fan-in và độ lệch chuẩn

Một tầng `nn.Linear(100, 50)` dùng ReLU. Tính:

1. `fan_in` và `fan_out`.
2. Phương sai Xavier gain 1, và độ lệch chuẩn tương ứng.
3. Phương sai He normal `fan_in`, và độ lệch chuẩn tương ứng.

Giả sử chỉ xét công thức lý tưởng, chưa có residual hoặc normalization.

### Bài 2 — Xác định biến gây nhiễu

Hai run cùng dataset và cùng seed:

- A: MLP 7 tầng ReLU, Xavier, AdamW lr = 0,001, 400 steps.
- B: MLP 5 tầng tanh, Kaiming, AdamW lr = 0,0001, 250 steps.

Có thể kết luận rằng sự khác biệt validation F1 là do khởi tạo không? Hãy nêu ít nhất bốn yếu tố phải đồng nhất nếu muốn so sánh riêng init.

### Bài 3 — Phân biệt “cùng seed” và “cùng minibatch”

Hai nhánh đều gọi `torch.manual_seed(17)` lúc đầu. Nhánh A tạo model với Xavier, nhánh B tạo model với orthogonal; sau đó cả hai dùng `torch.randperm` từ RNG toàn cục. Thứ tự minibatch có chắc giống nhau không? Đề xuất cách sửa.

### Bài 4 — Tính ngân sách lấy mẫu

Thí nghiệm dùng 600 optimizer steps, batch size 64, lấy mẫu có hoàn lại. Có bao nhiêu **lượt xuất hiện mẫu** được đưa vào các bước cập nhật? Có thể suy ra số lượng mẫu **duy nhất** đã được thấy không?

### Bài 5 — Đọc chênh lệch theo seed

Validation BCE ở bước 400 có kết quả giả định:

| Seed | Xavier | Kaiming |
|---:|---:|---:|
| 1 | 0,40 | 0,35 |
| 2 | 0,32 | 0,34 |
| 3 | 0,38 | 0,33 |

Tính \(\Delta_s=\mathrm{BCE}_{K,s}-\mathrm{BCE}_{X,s}\) cho từng seed và \(\bar\Delta\). Vì BCE nhỏ hơn là tốt hơn, kết quả gợi ý điều gì? Có đủ bằng chứng về vượt trội tổng quát không?

### Bài 6 — Phân tích gradient ban đầu

Một mạng ReLU 10 tầng có gradient RMS từ tầng gần đầu \(10^{-10}\), tầng gần cuối \(10^{-3}\) và train loss không giảm qua nhiều bước. Hãy nêu các phép kiểm tra trước khi quy kết hoàn toàn cho khởi tạo và hai phương án can thiệp có thể thử **tách biệt**.

### Lời giải tự đối chiếu

**Bài 1.** `fan_in=100`, `fan_out=50`. Xavier gain 1: \(\operatorname{Var}(W)=2/(100+50)=1/75\approx0{,}01333\), nên \(\operatorname{std}(W)\approx0{,}1155\). He fan-in: \(\operatorname{Var}(W)=2/100=0{,}02\), nên \(\operatorname{std}(W)\approx0{,}1414\).

**Bài 2.** Không thể quy kết riêng init vì thay đồng thời số tầng, activation, learning rate và số step. Cần giữ kiến trúc, activation, loss, optimizer/LR, lịch batch, budget, split và metric tương đương.

**Bài 3.** Không chắc giống nhau: Xavier và orthogonal có thể tiêu thụ số ngẫu nhiên khác nhau trước khi gọi `randperm`. Tạo một `torch.Generator().manual_seed(batch_seed)` riêng cho lịch batch, hoặc dựng lịch batch một lần rồi chia sẻ cho cả hai run.

**Bài 4.** Có \(600\times64=38\,400\) **lượt xuất hiện mẫu**. Không thể suy ngay số mẫu duy nhất vì lấy mẫu có hoàn lại và một mẫu có thể xuất hiện nhiều lần.

**Bài 5.** \(\Delta_1=-0{,}05\), \(\Delta_2=+0{,}02\), \(\Delta_3=-0{,}05\); \(\bar\Delta=(-0{,}05+0{,}02-0{,}05)/3\approx-0{,}0267\). Kaiming có BCE trung bình thấp hơn trong ví dụ này, nhưng seed 2 đảo chiều; ba seed chưa đủ để khẳng định ưu thế bền vững ở mọi bài toán.

**Bài 6.** Kiểm tra: đường gradient có bị `detach/no_grad`, layer bị freeze hay không; dữ liệu, loss, learning rate, nhãn và reduction đúng không; activation có chết/bão hòa, norm hữu hạn và mức cập nhật tham số ra sao. Hai thử nghiệm độc lập có thể là đổi cách init để phù hợp ReLU **trên cùng kiến trúc**, và bổ sung residual/normalization trong **thí nghiệm kiến trúc riêng**. Không coi hai thay đổi đồng thời là bằng chứng riêng về init.

## 15. Checklist khi công bố kết quả so sánh khởi tạo

| Nội dung bắt buộc | Câu hỏi kiểm chứng |
|---|---|
| **Giả thuyết rõ ràng** | Đang kiểm tra khả năng giữ tín hiệu, tốc độ hội tụ hay chất lượng cuối? |
| **Kiến trúc cố định** | Số tầng, width, activation, normalization, residual, output head có thật sự giống nhau? |
| **Biến can thiệp duy nhất** | Chỉ hidden weight init thay đổi? Bias và head được giữ bằng cách nào? |
| **Nguồn ngẫu nhiên** | Seed model, seed dữ liệu, thứ tự batch, augmentation/dropout có được kiểm soát? |
| **Ngân sách** | Bao nhiêu optimizer steps, batch size, lượt mẫu, scheduler và budget tuning? |
| **Dữ liệu** | Split không rò rỉ, tiền xử lý chỉ fit trên train, validation/test được dùng đúng vai trò? |
| **Dòng tín hiệu** | Có activation RMS, tỷ lệ ReLU không hoạt động và gradient RMS theo tầng ở bước 0? |
| **Ổn định huấn luyện** | Có báo `NaN/Inf`, run dừng sớm, learning curves và mức cập nhật trọng số? |
| **Độ bền kết quả** | Có nhiều seed, chênh lệch theo cặp, độ biến thiên và giới hạn suy luận? |
| **Chỉ số cuối** | Có validation/test metric đúng mục tiêu, kèm precision/recall nếu lớp hiếm? |
| **Chi phí** | Có thời gian chạy, bộ nhớ, số lần thử nghiệm và phần cứng/phiên bản thư viện? |
| **Tính tái lập** | Có mã, phiên bản dữ liệu, cấu hình, seed, checkpoint cần thiết và mô tả phép đo? |

**Ghi nhớ:** khởi tạo quyết định thang tín hiệu và gradient lúc bắt đầu huấn luyện, nhưng hiệu quả phụ thuộc kiến trúc, activation, dữ liệu và optimizer. Để so sánh công bằng, **giữ cùng kiến trúc, tập dữ liệu, seed được kiểm soát và ngân sách optimizer steps; chỉ thay cách khởi tạo đang nghiên cứu**. Báo kết quả theo nhiều seed, đo gradient và learning curves, giữ test độc lập, và phân biệt cải thiện ban đầu với chất lượng tổng quát sau cùng. Một kết luận về khởi tạo chỉ có giá trị trong điều kiện thí nghiệm đã công bố.
