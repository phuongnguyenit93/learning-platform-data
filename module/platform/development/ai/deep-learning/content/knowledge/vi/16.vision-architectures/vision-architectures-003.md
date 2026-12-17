# Kết nối dày đặc và tái sử dụng đặc trưng trong DenseNet

Trong một mạng CNN thông thường, đặc trưng từ lớp sớm phải đi qua nhiều phép biến đổi để tới các lớp sâu. Một lớp phía sau có thể phải **học lại** thông tin cạnh, kết cấu hoặc hình dạng mà các lớp trước đã phát hiện. Khi mạng ngày càng sâu, việc truyền gradient và duy trì thông tin hữu ích cũng có thể khó khăn. **DenseNet (Densely Connected Convolutional Network)** giải quyết theo một thiết kế khác: **mỗi lớp trong một dense block nhận đặc trưng của tất cả các lớp trước và đưa đặc trưng mới của mình cho mọi lớp sau trong cùng block**.

Thay vì chỉ nối đầu ra lớp trước với lớp sau, DenseNet tạo nhiều đường truy cập trực tiếp tới các biểu diễn cũ, thúc đẩy **feature reuse** (tái sử dụng đặc trưng). Điều này có thể giúp một mô hình sâu học hiệu quả với số tham số vừa phải, nhưng phải đánh đổi bằng chi phí bộ nhớ và ghép tensor. Việc DenseNet có tốt hơn một CNN khác hay không phải được kiểm chứng trên cùng dữ liệu, ngân sách và giao thức đánh giá.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc và cách học biểu diễn qua thực nghiệm. Bài thuộc chương **Kiến trúc thị giác**, tập trung vào DenseNet cho ảnh; những điểm liên hệ với spectrogram, segmentation và các bài toán khác được chỉ rõ ở phần ứng dụng.

Sau bài này, người học có thể:

- Phân biệt **dense connection** với kết nối tuần tự, residual addition của ResNet và skip concatenation của U-Net.
- Viết công thức truyền thuận của dense block và tính đúng số kênh đầu vào/đầu ra với **growth rate** \(k\).
- Hiểu vai trò **bottleneck (1×1 convolution)**, **transition layer**, **compression factor** và DenseNet-BC.
- Phân tích đường truyền thông tin, gradient, số tham số và chi phí bộ nhớ.
- Xây dựng mạng DenseNet nhỏ bằng PyTorch, kiểm tra shape, gradient và train/validation/test.
- Thiết kế thí nghiệm đối chứng để đo lợi ích của feature reuse thay vì dựa vào cảm giác kiến trúc “sâu hơn” hoặc “nhiều đường nối hơn”.

## 1. Từ CNN tuần tự đến kết nối dày đặc

### 1.1. CNN tuần tự: mỗi lớp nhận đầu ra lớp gần nhất

Trong mạng tích chập tuần tự, tầng thứ \(\ell\) có dạng:

\[
\boldsymbol{x}_{\ell}
=H_{\ell}(\boldsymbol{x}_{\ell-1}),
\]

trong đó \(H_{\ell}\) có thể là chuỗi convolution, normalization và activation. Đầu ra của tầng trước là đầu vào trực tiếp của tầng sau. Để sử dụng một đặc trưng rất sớm, các tầng sâu phải nhận được thông tin đã được truyền qua toàn bộ chuỗi biến đổi trung gian.

Ví dụ, lớp đầu có thể phát hiện cạnh ngang, lớp giữa kết hợp cạnh thành góc, lớp sâu kết hợp các cấu trúc thành bộ phận của đối tượng. Kiến trúc tuần tự có thể học tốt, nhưng không cung cấp sẵn đường tắt từ lớp phát hiện cạnh tới mọi lớp phía sau.

### 1.2. ResNet: cộng phần điều chỉnh vào biểu diễn hiện có

Một residual block thường viết:

\[
\boldsymbol{x}_{\ell+1}
=\boldsymbol{x}_{\ell}
+F_{\ell}(\boldsymbol{x}_{\ell}).
\]

Đây là **phép cộng theo phần tử**. Shortcut và nhánh \(F\) phải có shape tương thích; nếu khác số kênh hoặc độ phân giải, một phép chiếu shortcut thường được sử dụng. Khi shape không đổi, đầu vào có đường đi trực tiếp qua phần identity của phép cộng.

Residual connection có lợi ích truyền gradient trực tiếp và giúp mạng học phần điều chỉnh. Tuy vậy, sau phép cộng, biểu diễn cũ và phần điều chỉnh được **trộn vào cùng các kênh**; chúng không còn là hai nhóm kênh tách biệt.

### 1.3. DenseNet: nối các bản đồ đặc trưng theo kênh

Trong một **dense block**, tầng thứ \(\ell\) nhận phép nối các đầu ra trước đó:

\[
\boxed{
\boldsymbol{x}_{\ell}
=H_{\ell}
\bigl([\boldsymbol{x}_{0},
\boldsymbol{x}_{1},\ldots,
\boldsymbol{x}_{\ell-1}]\bigr)
}.
\]

Dấu ngoặc vuông \([\cdot]\) chỉ **concatenation theo chiều kênh**, không phải phép cộng. Mỗi tầng sinh thêm một nhóm bản đồ đặc trưng mới, trong khi các đặc trưng cũ tiếp tục hiện diện ở đầu vào của những tầng sau.

~~~mermaid
flowchart LR
    X0["x0: đặc trưng đầu block"] --> H1["H1 → x1"]
    X0 --> H2["H2 → x2"]
    H1 --> H2
    X0 --> H3["H3 → x3"]
    H1 --> H3
    H2 --> H3
    X0 --> OUT["Concat x0,x1,x2,x3"]
    H1 --> OUT
    H2 --> OUT
    H3 --> OUT
~~~

Trong sơ đồ, mỗi \(H_{\ell}\) thực sự nhận **tensor đã ghép** từ tất cả đầu ra trước đó, không phải các đầu vào rời rạc được xử lý độc lập. Các mũi tên biểu thị quyền truy cập đặc trưng. Sau block, ta thu được:

\[
\boldsymbol{X}_{L}
=[\boldsymbol{x}_{0},
\boldsymbol{x}_{1},\ldots,
\boldsymbol{x}_{L}].
\]

Lưu ý: tên **DenseNet** nói về *dense connectivity* (kết nối dày đặc), **không** có nghĩa mô hình chỉ dùng các tầng fully connected `nn.Linear`.

### 1.4. Ba cách kết nối dưới cùng một góc nhìn

| Thuộc tính | CNN tuần tự | ResNet | DenseNet |
| --- | --- | --- | --- |
| Dữ liệu truyền giữa các tầng | Đầu ra tầng gần nhất | Đầu ra tầng gần nhất cộng shortcut | Tất cả đặc trưng trước trong cùng dense block |
| Phép kết hợp | Biến đổi nối tiếp | Cộng theo phần tử | Nối theo chiều kênh |
| Giữ riêng nhóm feature cũ | Không bảo đảm | Không, sau phép cộng đã trộn | Có, ở những kênh được nối vào tensor |
| Số kênh bên trong khối | Theo thiết kế từng tầng | Thường giữ ổn định trong block | Tăng theo growth rate \(k\) |
| Đường gradient ngắn | Ít đường tắt trực tiếp | Có identity/projection shortcut | Có đường tới các feature cũ qua concatenation |
| Thách thức | Tối ưu mạng sâu | Shape để cộng, độ lớn residual | Chi phí activation/concatenation, tăng số kênh |

**Không nên nói rằng DenseNet luôn tốt hơn ResNet.** Kết quả phụ thuộc depth, width, dữ liệu, chính sách khởi tạo, batch size, cách huấn luyện và ngân sách phần cứng.

## 2. Dense block và growth rate

### 2.1. Growth rate \(k\)

Giả sử đầu vào dense block có \(C_0\) kênh và mỗi dense layer **tạo mới đúng \(k\) kênh**. Khi đó:

- Layer 1 nhận \(C_0\) kênh, sinh \(k\) kênh.
- Layer 2 nhận \(C_0+k\) kênh, sinh \(k\) kênh.
- Layer \(\ell\) nhận \(C_0+(\ell-1)k\) kênh.
- Kết thúc \(L\) layers, tensor ghép chứa:

\[
\boxed{
C_{\mathrm{out}}=C_0+Lk
}.
\]

**Growth rate** không phải learning rate. Nó là số **kênh mới mà mỗi dense layer bổ sung**. Growth rate nhỏ khuyến khích lớp mới sử dụng lại nhiều feature đã có; growth rate lớn tăng năng lực sinh feature mới nhưng cũng làm tăng chi phí tính toán, bộ nhớ và số tham số.

**Ví dụ:** \(C_0=32\), \(k=16\), \(L=4\).

| Vị trí | Số kênh được đưa vào \(H_\ell\) | Số kênh mới | Tổng số kênh đã lưu |
| --- | ---: | ---: | ---: |
| Trước block | — | — | 32 |
| Layer 1 | 32 | 16 | 48 |
| Layer 2 | 48 | 16 | 64 |
| Layer 3 | 64 | 16 | 80 |
| Layer 4 | 80 | 16 | 96 |

Vì thế block có đầu ra shape \([B,96,H,W]\), nếu đầu vào là \([B,32,H,W]\) và các phép convolution trong block không đổi kích thước không gian.

### 2.2. Giữ nguyên kích thước không gian bên trong block

Phép nối `torch.cat(..., dim=1)` cho tensor ảnh dạng `[B,C,H,W]` yêu cầu tất cả tensor có cùng \(B,H,W\). Dense layers thường dùng convolution \(3\times3\), stride 1, padding 1 để giữ nguyên chiều cao và chiều rộng.

Nếu một layer vô tình dùng stride 2 làm giảm \(H,W\) thì không thể nối kết quả với các feature cũ cùng block khi chưa đưa chúng về cùng độ phân giải. DenseNet chuẩn tách việc giảm độ phân giải thành **transition layer nằm giữa các dense block**.

### 2.3. Một dense layer học điều gì?

Mỗi tầng \(H_\ell\) nhận tập feature hiện có và tạo ra \(k\) feature mới. Những feature mới có thể kết hợp:

- Thông tin mức thấp: cạnh, kết cấu, gradient màu.
- Thông tin mức trung bình: mô-típ không gian và bộ phận.
- Thông tin mức cao: đặc trưng có liên quan hơn tới nhãn.

Tầng sâu có thể trực tiếp lựa chọn các kênh hữu ích từ mọi tầng trước thông qua trọng số convolution. Điều này là cơ sở của **feature reuse**, nhưng không chứng minh rằng tất cả feature cũ đều được sử dụng hoặc hữu ích. Muốn kiểm tra thực nghiệm, cần quan sát activation, trọng số/độ nhạy và hiệu quả ablation trên dữ liệu.

### 2.4. Tại sao chỉ cần mỗi layer tạo một số kênh vừa phải?

Trong CNN tuần tự, một layer có thể phải đưa thông tin mới và tái tạo thông tin cũ trong cùng đầu ra. DenseNet lưu lại tensor cũ và yêu cầu mỗi layer bổ sung một lượng feature mới. Một giá trị \(k\) tương đối nhỏ vẫn có thể cho biểu diễn phong phú nhờ mạng dùng đồng thời nhiều feature được tạo ở các độ sâu khác nhau.

Tuy nhiên, số kênh được **đưa vào** layer \(\ell\) vẫn tăng. Vì vậy không thể suy ra \(k\) nhỏ đồng nghĩa chi phí tính toán toàn block luôn nhỏ.

## 3. Đường đi thông tin và gradient

### 3.1. Đường tắt khi nối theo kênh

Xét một tầng đơn giản:

\[
\boldsymbol{y}=
[\boldsymbol{x},H(\boldsymbol{x})].
\]

Nếu loss \(\mathcal{L}\) phụ thuộc vào cả hai nhóm kênh của \(\boldsymbol{y}\), gradient theo \(\boldsymbol{x}\) gồm hai nguồn:

\[
\boxed{
\nabla_{\boldsymbol{x}}\mathcal{L}
=\underbrace{
\nabla_{\boldsymbol{y}_{\mathrm{copy}}}\mathcal{L}
}_{\text{đường sao chép trực tiếp}}
+J_H(\boldsymbol{x})^\top
\underbrace{
\nabla_{\boldsymbol{y}_{\mathrm{new}}}\mathcal{L}
}_{\text{đường qua tầng mới}}
}.
\]

Các ký hiệu `copy` và `new` chỉ hai phần của tensor sau khi nối. Công thức cho thấy đường đi trực tiếp qua phần feature cũ và đường qua phép biến đổi \(H\). Đây là một trực giác tương tự residual shortcut, nhưng **toán tử ghép là concatenation chứ không phải addition**.

Trong dense block nhiều tầng, một feature được tạo sớm có thể nhận gradient từ nhiều tầng sâu sử dụng nó. Nhờ có những đường đi ngắn, mô hình có thêm cơ hội truyền tín hiệu huấn luyện tới các tầng đầu.

### 3.2. Không có định lý rằng mọi gradient đều lớn

Dense connections có thể giảm khó khăn của tối ưu mạng sâu, nhưng không bảo đảm gradient:

- Không biến mất nếu nhánh tiêu thụ feature gần như không nhạy với feature đó.
- Không bùng nổ nếu nhiều đường đóng góp gradient khuếch đại.
- Không ổn định tuyệt đối khi learning rate, normalization hoặc initialization không phù hợp.

Một downstream layer vẫn có thể gán trọng số gần 0 cho những kênh cũ và gần như không dùng chúng. Ngoài ra, feature maps sau transition hoặc classifier còn đi qua phép biến đổi khác. Cần đo gradient norm, activation norm, validation metric và độ ổn định khi thay chiều sâu để đánh giá lợi ích thực tế.

### 3.3. Feature reuse và deep supervision gián tiếp

DenseNet không nhất thiết có một loss riêng cho từng layer. Nhưng khi các feature sớm được nối trực tiếp tới nhiều layer sau và cuối cùng tới loss, chúng có các đường đi gradient bổ sung, đôi khi được diễn giải là một dạng **deep supervision ngầm/gián tiếp**.

Không nên hiểu điều này như kiến trúc có nhiều auxiliary classifiers: dense connection chỉ làm thay đổi đồ thị tính toán; nó không tự thêm loss tại từng độ sâu.

## 4. DenseNet-BC: bottleneck và compression

### 4.1. Vì sao không dùng convolution 3×3 trực tiếp ở mọi layer?

Tầng \(\ell\) nhận \(C_{\ell}=C_0+(\ell-1)k\) kênh và sinh \(k\) kênh. Với convolution \(3\times3\) thông thường, không có bias, số trọng số là:

\[
P_{\ell}^{3\times3}=9C_{\ell}k.
\]

Khi \(\ell\) tăng, số kênh đầu vào tăng, và convolution \(3\times3\) phải xử lý ngày càng nhiều kênh. Một giải pháp là thêm **bottleneck convolution \(1\times1\)** để đưa số kênh đầu vào về một mức trung gian trước phép \(3\times3\).

### 4.2. Bottleneck: BN–ReLU–Conv 1×1–BN–ReLU–Conv 3×3

Một dense layer kiểu **DenseNet-B** thường có:

\[
\begin{aligned}
\boldsymbol{u}_{\ell}
&=\operatorname{Conv}_{1\times1}^{\,bk}
\bigl(\operatorname{ReLU}(\operatorname{BN}(\boldsymbol{X}_{\ell-1}))\bigr),\\
\boldsymbol{x}_{\ell}
&=\operatorname{Conv}_{3\times3}^{\,k}
\bigl(\operatorname{ReLU}(\operatorname{BN}(\boldsymbol{u}_{\ell}))\bigr),
\end{aligned}
\]

trong đó \(\boldsymbol{X}_{\ell-1}=[\boldsymbol{x}_0,\ldots,\boldsymbol{x}_{\ell-1}]\) và \(b\) là **bottleneck factor**, thường chọn \(b=4\). Vì vậy convolution \(1\times1\) sinh \(4k\) kênh, còn convolution \(3\times3\) sinh **\(k\) kênh mới**.

~~~mermaid
flowchart TD
    X["Concat feature trước: C kênh"] --> N1["BatchNorm → ReLU"]
    N1 --> C1["Conv 1×1: C → 4k kênh"]
    C1 --> N2["BatchNorm → ReLU"]
    N2 --> C3["Conv 3×3: 4k → k kênh"]
    C3 --> NEW["Feature mới: k kênh"]
    X --> CONCAT["Concat theo kênh"]
    NEW --> CONCAT
    CONCAT --> OUT["C + k kênh"]
~~~

Nếu chỉ tính convolution weights và bỏ qua bias/normalization, một tầng bottleneck có:

\[
\boxed{
P_{\ell}^{\mathrm{BC}}
=C_{\ell}(4k)
+9(4k)k
=4kC_{\ell}+36k^2.
}
\]

Nếu \(C_{\ell}\) lớn, phần \(1\times1\) có thể giảm số phép nhân so với dùng \(3\times3\) trực tiếp trên tất cả kênh. Nhưng **bottleneck không luôn làm giảm tham số** đối với block nhỏ hoặc \(C_{\ell}\) thấp: việc thêm convolution \(1\times1\) và trung gian \(4k\) đôi khi còn làm tham số tăng. Phải tính theo shape cụ thể.

### 4.3. DenseNet-C và transition layer

Giữa hai dense block, số kênh có thể đã tăng đáng kể. Một **transition layer** thường gồm:

\[
\operatorname{BN}
\rightarrow\operatorname{ReLU}
\rightarrow\operatorname{Conv}_{1\times1}
\rightarrow\operatorname{AvgPool}_{2\times2,\;s=2}.
\]

Phép convolution \(1\times1\) thay đổi số kênh; pooling giảm \(H,W\). Với **compression factor** \(\theta\) thỏa \(0<\theta\leq1\):

\[
\boxed{
C_{\mathrm{transition}}
=\left\lfloor\theta C_{\mathrm{block}}\right\rfloor.
}
\]

Ví dụ, block có \(C_{\mathrm{block}}=256\) và \(\theta=0.5\) sẽ cho 128 kênh sau convolution \(1\times1\). Nếu feature map trước transition là \([B,256,56,56]\), sau convolution và pooling trở thành \([B,128,28,28]\).

**DenseNet-C** dùng compression ở transition. **DenseNet-BC** kết hợp bottleneck bên trong mỗi dense layer (**B**) và compression giữa các dense block (**C**).

Transition layer không phải một dense layer sinh \(k\) kênh; nó chủ động **giảm** số kênh và/hoặc độ phân giải, nên không tuân công thức \(C_{\mathrm{out}}=C_{\mathrm{in}}+Lk\) của dense block.

### 4.4. Vì sao cần chia mạng thành nhiều dense block?

Nếu nối mọi feature từ đầu đến cuối một mạng rất sâu ở cùng độ phân giải:

- Số kênh liên tục tăng, làm các convolution phía sau đắt hơn.
- Feature map độ phân giải lớn chiếm nhiều bộ nhớ.
- Không có cơ chế chuyển biểu diễn qua nhiều mức không gian.
- Việc dùng một feature ở mọi nơi có thể không cần thiết.

Chia thành các dense block và transition cho phép **tái sử dụng đặc trưng mạnh trong từng mức độ phân giải**, đồng thời nén và lấy mẫu xuống khi chuyển stage.

## 5. Một kiến trúc tiêu biểu: DenseNet-121

DenseNet có nhiều biến thể về số lượng dense layers ở từng block, growth rate và compression. **DenseNet-121** là một cấu hình thường được dùng để minh họa cấu trúc cho bài toán phân loại ảnh.

Với đầu vào RGB \([B,3,224,224]\), growth rate \(k=32\), bottleneck \(4k\), compression \(0.5\), cách bố trí tiêu biểu có bốn dense block với số dense layers lần lượt **6–12–24–16**.

| Stage | Phép toán chính | Số kênh đầu ra | Kích thước không gian |
| --- | --- | ---: | --- |
| Input | Ảnh RGB | 3 | \(224\times224\) |
| Stem | Conv 7×7 stride 2, BN, ReLU, max pool stride 2 | 64 | \(56\times56\) |
| Dense block 1 | 6 dense layers, mỗi layer thêm 32 kênh | \(64+6(32)=256\) | \(56\times56\) |
| Transition 1 | Compression 0.5, average pooling stride 2 | 128 | \(28\times28\) |
| Dense block 2 | 12 dense layers | \(128+12(32)=512\) | \(28\times28\) |
| Transition 2 | Compression 0.5, average pooling stride 2 | 256 | \(14\times14\) |
| Dense block 3 | 24 dense layers | \(256+24(32)=1024\) | \(14\times14\) |
| Transition 3 | Compression 0.5, average pooling stride 2 | 512 | \(7\times7\) |
| Dense block 4 | 16 dense layers | \(512+16(32)=1024\) | \(7\times7\) |
| Head | Final BN/ReLU, global average pooling, classifier | Số lớp | \(1\times1\) trước classifier |

Đầu ra trước classifier là vector \(1024\) chiều/mẫu. Với \(C\) lớp, một Linear classifier trả logits shape \([B,C]\). Bảng trên giả định padding/stride thông dụng của kiến trúc ImageNet; kích thước không gian cần tính lại nếu dùng ảnh đầu vào khác.

**Tên “121” không phải số dense layers.** Tổng các dense layers là \(6+12+24+16=58\); vì mỗi dense layer kiểu bottleneck có **hai convolution**, riêng chúng đã có 116 convolution. Cách đếm tên kiến trúc còn bao gồm convolution đầu, các transition convolution và lớp phân loại. Vì vậy không được đồng nhất “121” với “121 lần concatenation”.

### 5.1. Khác biệt giữa mô hình quy mô ImageNet và ví dụ thực hành

Với ảnh nhỏ \(32\times32\), sử dụng ngay stem 7×7 stride 2 rồi max pooling có thể giảm độ phân giải quá sớm. Trong bài thực hành ta dùng **stem 3×3 stride 1** và mạng ít dense layers hơn, để:

- Bảo toàn đủ thông tin không gian cho ảnh nhỏ.
- Chạy trên CPU/GPU phổ thông.
- Dễ xác minh shape và số kênh.
- Giữ rõ cơ chế dense concatenation, bottleneck và transition.

Mạng thực hành là một **DenseNet nhỏ tự xây dựng**, không phải bản sao đầy đủ của DenseNet-121.

## 6. Chi phí tham số, phép tính và bộ nhớ

### 6.1. Tổng số tham số của dense block đơn giản

Giả sử block gồm \(L\) layers, mỗi layer chỉ có Conv \(3\times3\), nhận toàn bộ feature trước và sinh \(k\) kênh. Bỏ bias và BatchNorm, tổng số convolution weights là:

\[
\begin{aligned}
P_{\mathrm{simple}}
&=\sum_{\ell=1}^{L}9k(C_0+(\ell-1)k)\\
&=\boxed{
9k\left(LC_0+\frac{kL(L-1)}2\right)
}.
\end{aligned}
\]

Với \(C_0,k\) cố định, số tham số tăng **bậc hai theo \(L\)** trong mô hình đếm này. Vì vậy không thể diễn giải DenseNet là kiến trúc mà số tham số luôn tăng tuyến tính theo độ sâu.

Đối với DenseNet-BC, tổng trọng số convolution của một block theo cấu hình trên là:

\[
\begin{aligned}
P_{\mathrm{BC}}
&=\sum_{\ell=1}^{L}
\left[4k(C_0+(\ell-1)k)+36k^2\right]\\
&=\boxed{
4k\left(LC_0+\frac{kL(L-1)}2\right)
+36Lk^2
}.
\end{aligned}
\]

Đây là công thức **chỉ tính convolution kernel weights**; số tham số đầy đủ còn bao gồm BN scale/shift, classifier và các transition/stem conv. Số lượng phép tính cũng phụ thuộc \(H,W\), kernel, stride, batch size và phần mềm thực thi.

### 6.2. Ví dụ tính tay chi phí layer

Với \(C_0=32\), \(k=16\), \(L=4\):

\[
\sum_{\ell=1}^{4}C_\ell
=32+48+64+80=224.
\]

Block chỉ dùng Conv 3×3 có:

\[
P_{\mathrm{simple}}
=9(16)(224)
=\boxed{32\,256}.
\]

Block bottleneck \(4k=64\) có:

\[
\begin{aligned}
P_{\mathrm{BC}}
&=64(224)+4\left[9(64)(16)\right]\\
&=14\,336+36\,864
=\boxed{51\,200}.
\end{aligned}
\]

Ở cấu hình nhỏ này, bottleneck có **nhiều** kernel weights hơn, dù ở các layer nhận hàng trăm/hàng nghìn kênh, bottleneck có thể rẻ hơn. Đây là lý do cần tính và đo chi phí thực, không kết luận chỉ từ tên gọi “bottleneck”.

### 6.3. Feature maps, concatenation và activation memory

Một tensor đặc trưng shape \([B,C,H,W]\) với số byte/phần tử \(s\) cần xấp xỉ:

\[
M_{\mathrm{tensor}}=BCHWs.
\]

Nếu giữ mọi feature để nối ở các layer sau, bộ nhớ và dữ liệu phải truy cập phụ thuộc số layer và số kênh tích lũy. Một cách cài đặt đơn giản có thể tạo tensor `torch.cat` mới ở mỗi layer, phát sinh:

- Tạm cấp phát bộ nhớ cho tensor đã ghép.
- Sao chép/đọc lại feature ở nhiều bước.
- Lưu trung gian cho autograd khi backward.
- Overhead của nhiều BN, ReLU và convolution.

**Số tham số ít không đồng nghĩa VRAM ít hoặc tốc độ nhanh.** DenseNet có thể tiết kiệm tham số trong một số cấu hình so với các kiến trúc khác, nhưng activation memory và truy cập bộ nhớ có thể cao.

### 6.4. Giảm chi phí bộ nhớ

Các kỹ thuật thường gặp gồm:

1. **Bottleneck và compression:** giảm lượng kênh phải xử lý, nhất là ở stage sâu.
2. **Activation checkpointing:** chỉ giữ một phần activation trong forward và tính lại những phần cần thiết ở backward; tiết kiệm bộ nhớ đổi bằng thêm tính toán.
3. **Mixed precision:** giảm số byte/phần tử cho các phép toán hỗ trợ, nhưng phải kiểm tra ổn định số học.
4. **Giảm batch size, growth rate hoặc số layer:** giảm trực tiếp nhiều chi phí, nhưng cũng thay đổi năng lực mô hình.
5. **Cài đặt hiệu quả hơn:** tránh giữ những tensor tạm không cần thiết, profile allocator và phân biệt tham số, gradient, optimizer state với activations.

Checkpointing không phải loại bỏ mọi activation; nó thay đổi thời điểm và số lần lưu/tính lại. BatchNorm, Dropout và trạng thái ngẫu nhiên cần được xử lý đúng trong quá trình recomputation. Không nên sao chép các đoạn mã checkpointing phức tạp vào mô hình mà không kiểm thử gradient và hành vi train/eval.

## 7. Thực hành PyTorch: tạo DenseNet nhỏ từ đầu

Phần này tạo mô hình cho ảnh \([B,3,32,32]\), gồm hai dense block và một transition. Code không tải ảnh hoặc mô hình từ Internet. Mục tiêu chính là thấy được cách nối feature, kiểm soát growth rate và bảo đảm gradient chạy qua toàn bộ mạng.

Yêu cầu: Python có cài **PyTorch**. Mọi ví dụ trong phần 7–9 dùng chung các class và hàm được định nghĩa ở các khối mã trước đó.

### 7.1. Xây một DenseLayer kiểu bottleneck

~~~python
import torch
from torch import nn


class DenseLayer(nn.Module):
    """Một layer sinh thêm growth_rate kênh đặc trưng."""

    def __init__(self, in_channels, growth_rate,
                 bottleneck_factor=4, drop_rate=0.0):
        super().__init__()
        if in_channels < 1 or growth_rate < 1:
            raise ValueError("Số kênh và growth_rate phải dương.")
        if bottleneck_factor < 1:
            raise ValueError("bottleneck_factor phải >= 1.")

        intermediate = bottleneck_factor * growth_rate
        self.norm1 = nn.BatchNorm2d(in_channels)
        self.act1 = nn.ReLU(inplace=False)
        self.conv1 = nn.Conv2d(
            in_channels, intermediate, kernel_size=1, bias=False
        )

        self.norm2 = nn.BatchNorm2d(intermediate)
        self.act2 = nn.ReLU(inplace=False)
        self.conv2 = nn.Conv2d(
            intermediate, growth_rate,
            kernel_size=3, stride=1, padding=1, bias=False
        )
        self.dropout = nn.Dropout2d(p=drop_rate)
        self.growth_rate = growth_rate

    def forward(self, previous_features):
        # previous_features là list các tensor [B, C_i, H, W].
        combined = torch.cat(previous_features, dim=1)
        out = self.conv1(self.act1(self.norm1(combined)))
        out = self.conv2(self.act2(self.norm2(out)))
        return self.dropout(out)
~~~

Hàm `forward` chỉ trả về **\(k\) kênh mới**. Việc nối các feature cũ và mới thành đầu ra block được giao cho class `DenseBlock` ở mục tiếp theo.

**Tại sao không thay `torch.cat` bằng phép cộng?** Các tensor feature cũ có thể khác số kênh, và ta muốn giữ các nhóm đặc trưng tách biệt. Phép cộng sẽ trộn các feature theo phần tử và không thể hiện đúng công thức DenseNet.

Trong bản thực hành, `Dropout2d` được đặt sau đầu ra convolution mới; `drop_rate=0` mặc định để dễ phân tích. Nó chỉ ảnh hưởng hành vi train, không làm thay đổi số kênh. Các biến thể DenseNet có thể chọn loại dropout khác hoặc bỏ dropout; cần mô tả khi so sánh kết quả.

### 7.2. Ghép nhiều DenseLayer thành DenseBlock

~~~python
class DenseBlock(nn.Module):
    def __init__(self, in_channels, growth_rate, num_layers,
                 bottleneck_factor=4, drop_rate=0.0):
        super().__init__()
        if num_layers < 1:
            raise ValueError("DenseBlock cần ít nhất một layer.")

        self.layers = nn.ModuleList()
        channels = in_channels

        for _ in range(num_layers):
            self.layers.append(
                DenseLayer(
                    in_channels=channels,
                    growth_rate=growth_rate,
                    bottleneck_factor=bottleneck_factor,
                    drop_rate=drop_rate,
                )
            )
            channels += growth_rate

        self.out_channels = channels

    def forward(self, x):
        features = [x]
        for layer in self.layers:
            new_feature = layer(features)
            features.append(new_feature)
        return torch.cat(features, dim=1)


torch.manual_seed(7)
example = torch.randn(2, 32, 16, 16)
block = DenseBlock(
    in_channels=32, growth_rate=16, num_layers=4
)
block_output = block(example)

assert block.out_channels == 32 + 4 * 16 == 96
assert block_output.shape == (2, 96, 16, 16)
print("DenseBlock shape:", tuple(block_output.shape))
~~~

Ở mỗi vòng lặp:

1. `features` chứa đầu vào ban đầu và tất cả nhóm feature mới đã tạo.
2. `DenseLayer` ghép toàn bộ feature đó để tính thêm \(k\) kênh.
3. Nhóm feature mới được thêm vào danh sách, **không ghi đè** lên feature cũ.
4. Kết thúc block, toàn bộ danh sách được ghép thành output.

Đây là cách viết ưu tiên rõ ràng cho mục đích học tập. Mỗi lần `torch.cat` có thể tạo tensor trung gian; những implementation tối ưu hiệu năng có thể sử dụng memory-efficient features, activation checkpointing hoặc cách sắp xếp khác. Không nên xem code giáo dục này là bản benchmark tối ưu cho GPU lớn.

### 7.3. TransitionLayer để nén và giảm độ phân giải

~~~python
class TransitionLayer(nn.Module):
    def __init__(self, in_channels, compression=0.5):
        super().__init__()
        if not 0.0 < compression <= 1.0:
            raise ValueError("compression phải trong (0, 1].")
        out_channels = max(1, int(in_channels * compression))

        self.net = nn.Sequential(
            nn.BatchNorm2d(in_channels),
            nn.ReLU(inplace=False),
            nn.Conv2d(
                in_channels, out_channels,
                kernel_size=1, bias=False
            ),
            nn.AvgPool2d(kernel_size=2, stride=2),
        )
        self.out_channels = out_channels

    def forward(self, x):
        return self.net(x)


transition = TransitionLayer(in_channels=96, compression=0.5)
transition_output = transition(block_output)
assert transition_output.shape == (2, 48, 8, 8)
print("Transition shape:", tuple(transition_output.shape))
~~~

Ở ví dụ này, kích thước không gian \(16\times16\) giảm thành \(8\times8\), và 96 kênh thành 48 kênh. Phép nén có thể bỏ bớt thông tin nhưng giúp kiểm soát chi phí; nó không phải một identity shortcut xuyên giữa các block.

### 7.4. Kết hợp thành classifier

~~~python
class SmallDenseNet(nn.Module):
    def __init__(self, num_classes=2, growth_rate=12,
                 compression=0.5, drop_rate=0.0):
        super().__init__()
        self.stem = nn.Conv2d(
            3, 24, kernel_size=3, stride=1, padding=1, bias=False
        )
        self.block1 = DenseBlock(
            in_channels=24, growth_rate=growth_rate,
            num_layers=4, drop_rate=drop_rate
        )
        self.transition = TransitionLayer(
            in_channels=self.block1.out_channels,
            compression=compression,
        )
        self.block2 = DenseBlock(
            in_channels=self.transition.out_channels,
            growth_rate=growth_rate,
            num_layers=3, drop_rate=drop_rate
        )
        self.norm = nn.BatchNorm2d(self.block2.out_channels)
        self.activation = nn.ReLU(inplace=False)
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.classifier = nn.Linear(
            self.block2.out_channels, num_classes
        )

    def forward_features(self, x):
        x = self.stem(x)
        x = self.block1(x)
        x = self.transition(x)
        x = self.block2(x)
        return self.activation(self.norm(x))

    def forward(self, x):
        x = self.forward_features(x)
        x = self.pool(x).flatten(1)
        return self.classifier(x)


torch.manual_seed(11)
model = SmallDenseNet(num_classes=2, growth_rate=12)
image_batch = torch.randn(2, 3, 32, 32, requires_grad=True)

logits = model(image_batch)
assert logits.shape == (2, 2)

loss = logits.square().mean()
loss.backward()
assert image_batch.grad is not None
assert torch.isfinite(image_batch.grad).all()
assert all(
    p.grad is not None and torch.isfinite(p.grad).all()
    for p in model.parameters() if p.requires_grad
)

model.eval()
with torch.inference_mode():
    feature_maps = model.forward_features(image_batch.detach())
assert feature_maps.shape == (2, 72, 16, 16)
print("Shape và gradient: PASS")
~~~

Với \(k=12\):

- Stem có 24 kênh và đầu ra \(32\times32\).
- Block 1 tạo thêm \(4(12)=48\) kênh, tổng **72**.
- Transition nén \(72\to36\) kênh và giảm không gian về \(16\times16\).
- Block 2 tạo thêm \(3(12)=36\) kênh, tổng **72**.
- Global average pooling đưa feature thành vector 72 chiều.
- Classifier xuất **2 logits/mẫu**, chưa qua softmax.

Đoạn assert gradient chỉ chứng minh backward tạo giá trị hữu hạn ở một input ngẫu nhiên; nó không bảo đảm mô hình sẽ đạt metric tốt trên dữ liệu thật.

### 7.5. Đếm tham số và kiểm tra shape theo stage

~~~python
def count_parameters(net):
    return sum(p.numel() for p in net.parameters()
               if p.requires_grad)


@torch.no_grad()
def inspect_stages(net, x):
    net.eval()
    x = net.stem(x)
    print("Stem:", tuple(x.shape))
    x = net.block1(x)
    print("Dense block 1:", tuple(x.shape))
    x = net.transition(x)
    print("Transition:", tuple(x.shape))
    x = net.block2(x)
    print("Dense block 2:", tuple(x.shape))


print("Số tham số học:", count_parameters(model))
inspect_stages(model, torch.randn(2, 3, 32, 32))
~~~

Khi kiểm tra các mô hình có BatchNorm, dùng `eval()` cùng context no-grad/inference để tránh vô tình cập nhật running statistics trong bước kiểm tra shape. Nếu dự kiến tiếp tục train ngay sau khi inspect, gọi `model.train()` lại tại đầu vòng train.

## 8. Thử nghiệm có train/validation/test

Một mô hình chạy đúng shape chưa nói lên chất lượng biểu diễn. Để kiểm tra pipeline mà không cần tải dữ liệu bên ngoài, ta tạo bộ ảnh **tổng hợp** với tín hiệu lớp nằm ở những vùng/kênh khác nhau. Tác vụ này được cố ý thiết kế đơn giản để thực hành, không đại diện hiệu quả của DenseNet trên một bộ ảnh tự nhiên thực.

### 8.1. Dữ liệu ảnh tổng hợp

~~~python
from torch.utils.data import DataLoader, TensorDataset

SEED = 2026
generator = torch.Generator().manual_seed(SEED)
n_samples = 1800

images = torch.randn(
    n_samples, 3, 32, 32, generator=generator
) * 0.5
targets = torch.randint(
    low=0, high=2, size=(n_samples,), generator=generator
)

# Tạo tín hiệu phân loại theo kênh và vùng không gian:
# lớp 1: vùng sáng ở kênh đỏ góc trên trái;
# lớp 0: vùng sáng ở kênh xanh lá góc dưới phải.
images[targets == 1, 0, 4:12, 4:12] += 1.0
images[targets == 0, 1, 20:28, 20:28] += 1.0

order = torch.randperm(n_samples, generator=generator)
train_ids = order[:1200]
val_ids = order[1200:1500]
test_ids = order[1500:]

# Thống kê chuẩn hóa chỉ được tính từ tập train.
mean = images[train_ids].mean(
    dim=(0, 2, 3), keepdim=True
)
std = images[train_ids].std(
    dim=(0, 2, 3), keepdim=True,
    unbiased=False
).clamp_min(1e-6)
images = (images - mean) / std

train_data = TensorDataset(images[train_ids], targets[train_ids])
val_data = TensorDataset(images[val_ids], targets[val_ids])
test_data = TensorDataset(images[test_ids], targets[test_ids])

def make_train_loader(seed):
    return DataLoader(
        train_data,
        batch_size=64,
        shuffle=True,
        drop_last=False,
        generator=torch.Generator().manual_seed(seed),
    )

val_loader = DataLoader(val_data, batch_size=128, shuffle=False)
test_loader = DataLoader(test_data, batch_size=128, shuffle=False)
assert len(train_data) == 1200
assert len(val_data) == len(test_data) == 300
~~~

Với dataset thực, nên thêm preprocessing/augmentation thích hợp cho train, nhưng validation/test phải dùng cùng quy ước chuẩn hóa và không fit lại bằng thống kê của các tập ấy. Nếu nhiều ảnh đến từ cùng một đối tượng, bệnh nhân, phiên chụp hoặc video, chia theo **group** chứ không chia ngẫu nhiên từng ảnh nếu mục tiêu là đánh giá trên group chưa gặp.

### 8.2. CNN tuần tự làm baseline

Để không đánh giá DenseNet trong chân không, ta tạo một CNN thuần chuỗi convolution cùng kích thước đầu vào và đầu ra, với quy mô tham số tương đối gần:

~~~python
class PlainCNN(nn.Module):
    def __init__(self, num_classes=2):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 24, 3, padding=1, bias=False),
            nn.BatchNorm2d(24),
            nn.ReLU(inplace=False),
            nn.Conv2d(24, 36, 3, padding=1, bias=False),
            nn.BatchNorm2d(36),
            nn.ReLU(inplace=False),
            nn.AvgPool2d(2),
            nn.Conv2d(36, 48, 3, padding=1, bias=False),
            nn.BatchNorm2d(48),
            nn.ReLU(inplace=False),
            nn.Conv2d(48, 72, 3, padding=1, bias=False),
            nn.BatchNorm2d(72),
            nn.ReLU(inplace=False),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.classifier = nn.Linear(72, num_classes)

    def forward(self, x):
        x = self.features(x).flatten(1)
        return self.classifier(x)


plain = PlainCNN()
dense = SmallDenseNet()
print("PlainCNN parameters:", count_parameters(plain))
print("SmallDenseNet parameters:", count_parameters(dense))
~~~

Đây là **baseline tham khảo**, chưa phải ablation thuần túy của mỗi loại kết nối: số convolution, cách nối feature và topology khác nhau. Đếm tham số để thấy quy mô thực; muốn kết luận tác động nhân quả của dense connections cần thêm đối chứng kiểm soát depth, width, FLOPs, bộ nhớ và ngân sách huấn luyện.

### 8.3. Hàm đánh giá thống nhất

~~~python
import torch.nn.functional as F


def evaluate_classifier(model, loader, device):
    model.eval()
    loss_sum = 0.0
    correct = 0
    n = 0

    with torch.inference_mode():
        for x, y in loader:
            x = x.to(device)
            y = y.to(device)
            logits = model(x)
            loss_sum += F.cross_entropy(
                logits, y, reduction="sum"
            ).item()
            correct += (logits.argmax(dim=1) == y).sum().item()
            n += y.numel()

    if n == 0:
        raise ValueError("Loader đánh giá rỗng.")
    return {
        "loss": loss_sum / n,
        "accuracy": correct / n,
    }
~~~

Loss dùng reduction `sum` rồi chia tổng số mẫu, tránh cho batch cuối có trọng số quá lớn. `model.eval()` tắt Dropout và sử dụng running statistics của BatchNorm; `inference_mode()` tắt ghi đồ thị gradient. Hàm không chứa `backward()` hay `optimizer.step()`.

### 8.4. Huấn luyện hai kiến trúc với cùng giao thức

~~~python
import copy

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)


def run_experiment(name, model_factory, seed=123, max_epochs=12):
    # Cố định random seed và bắt đầu mỗi run bằng model mới.
    torch.manual_seed(seed)
    net = model_factory().to(device)
    train_loader = make_train_loader(SEED + 10)

    optimizer = torch.optim.AdamW(
        net.parameters(), lr=1e-3, weight_decay=1e-4
    )
    best_val_loss = float("inf")
    best_epoch = 0
    best_state = copy.deepcopy(net.state_dict())
    history = []

    for epoch in range(1, max_epochs + 1):
        net.train()
        train_loss_sum = 0.0
        train_samples = 0

        for x, y in train_loader:
            x = x.to(device)
            y = y.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = net(x)
            loss = F.cross_entropy(logits, y)
            loss.backward()
            optimizer.step()

            train_loss_sum += loss.item() * y.numel()
            train_samples += y.numel()

        val_metrics = evaluate_classifier(net, val_loader, device)
        history.append({
            "epoch": epoch,
            "train_loss": train_loss_sum / train_samples,
            "val_loss": val_metrics["loss"],
            "val_accuracy": val_metrics["accuracy"],
        })
        if val_metrics["loss"] < best_val_loss:
            best_val_loss = val_metrics["loss"]
            best_epoch = epoch
            best_state = copy.deepcopy(net.state_dict())

    # Dùng validation để chọn epoch, không dùng test.
    net.load_state_dict(best_state)
    test_metrics = evaluate_classifier(net, test_loader, device)
    return {
        "name": name,
        "parameters": count_parameters(net),
        "best_epoch": best_epoch,
        "best_val_loss": best_val_loss,
        "test_accuracy": test_metrics["accuracy"],
        "test_loss": test_metrics["loss"],
        "history": history,
        "model": net,
    }


experiments = [
    run_experiment("PlainCNN", lambda: PlainCNN()),
    run_experiment("SmallDenseNet", lambda: SmallDenseNet()),
]

for result in experiments:
    print(
        result["name"],
        "params=", result["parameters"],
        "best_epoch=", result["best_epoch"],
        "val_loss=", round(result["best_val_loss"], 4),
        "test_accuracy=", round(result["test_accuracy"], 4),
    )
~~~

**Không có điểm số được hứa hẹn** cho ví dụ này; kết quả phải lấy từ lần chạy thật. Với một bài tập mô phỏng đơn giản, cả hai mô hình có thể học tốt và chênh lệch có thể nhỏ hoặc thay đổi giữa các seed.

Lưu ý về công bằng: hai mô hình cùng dữ liệu, cùng loss, optimizer, learning rate, batch size, số epoch, cách chọn best checkpoint và seed thiết lập, nhưng **khác topology, số tầng convolution và chi phí thực tế**. Một thí nghiệm nghiên cứu tốt hơn nên báo thêm FLOPs, thời gian huấn luyện, GPU peak memory và kết quả nhiều seed; có thể điều chỉnh width để số tham số và/hoặc số phép tính gần nhau trước khi so sánh. Không sửa kiến trúc hay các siêu tham số dựa trên test đã quan sát.

### 8.5. Bảng ghi thực nghiệm

| Run | Mô hình | Growth rate | Số tham số | Validation loss tốt nhất | Test accuracy | Thời gian train | Peak VRAM |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R01 | PlainCNN | Không áp dụng | Đo khi chạy | Đo khi chạy | Đo khi chạy | Đo khi chạy | Đo khi chạy |
| R02 | SmallDenseNet | 12 | Đo khi chạy | Đo khi chạy | Đo khi chạy | Đo khi chạy | Đo khi chạy |
| R03 | SmallDenseNet biến thể | 8 hoặc 16 | Đo khi chạy | Đo khi chạy | Đo khi chạy | Đo khi chạy | Đo khi chạy |

Các ô là **mẫu báo cáo**, không phải dữ liệu đã đo. Nếu thay growth rate, phải ghi rõ vì số kênh, tham số và chi phí thay đổi. Nếu chọn cấu hình bằng validation qua nhiều lần thử, đánh giá test sau khi chốt lựa chọn, không dùng test để tìm \(k\) tối ưu.

## 9. Kiểm tra feature reuse và thiết kế ablation

### 9.1. Xác minh feature cũ được giữ nguyên trong concatenation

Trong `DenseBlock` đã định nghĩa, đầu vào của block là nhóm feature đầu tiên của output. Do đó, nếu không có phép biến đổi đặc biệt lên nhóm này, ta có thể kiểm tra chính xác phép sao chép tensor:

~~~python
torch.manual_seed(101)
block = DenseBlock(
    in_channels=8, growth_rate=4,
    num_layers=3, drop_rate=0.0
)
block.eval()
probe = torch.randn(2, 8, 6, 6, requires_grad=True)

out = block(probe)
assert out.shape == (2, 20, 6, 6)
torch.testing.assert_close(
    out[:, :8], probe, rtol=0.0, atol=0.0
)

# Thử loss chỉ phụ thuộc phần feature gốc được giữ lại.
direct_loss = out[:, :8].sum()
direct_loss.backward()
torch.testing.assert_close(
    probe.grad, torch.ones_like(probe),
    rtol=0.0, atol=0.0
)
print("Kiểm tra đường nối trực tiếp: PASS")
~~~

Đây là một **sanity check của đồ thị tính toán**, không phải bằng chứng DenseNet luôn có gradient mạnh hoặc accuracy cao. Trong nhiệm vụ thật, loss không chỉ nhìn phần kênh gốc; downstream classifier kết hợp nhiều nhóm feature, và gradient cuối cùng còn phụ thuộc các trọng số đã học.

### 9.2. Quan sát gradient theo dense layer

Có thể đăng ký forward hook để giữ các đầu ra mới của từng dense layer, sau đó đọc chuẩn gradient của chúng khi tính một loss:

~~~python
torch.manual_seed(102)
probe_net = SmallDenseNet(num_classes=2)
probe_net.eval()  # BN dùng running stats; autograd vẫn bật.

outputs_by_layer = {}
handles = []

def capture_output(index):
    def hook(module, inputs, output):
        output.retain_grad()
        outputs_by_layer[index] = output
    return hook

for layer_index, layer in enumerate(probe_net.block1.layers):
    handles.append(
        layer.register_forward_hook(capture_output(layer_index))
    )

probe_inputs = torch.randn(8, 3, 32, 32)
probe_targets = torch.randint(0, 2, (8,))
probe_net.zero_grad(set_to_none=True)
probe_logits = probe_net(probe_inputs)
probe_loss = F.cross_entropy(probe_logits, probe_targets)
probe_loss.backward()

for index in sorted(outputs_by_layer):
    grad = outputs_by_layer[index].grad
    print(f"Layer {index + 1}: grad norm = {grad.norm().item():.5g}")

for handle in handles:
    handle.remove()
~~~

Hàm `retain_grad()` cho phép xem gradient của **activation trung gian**, không chỉ gradient của tham số. Trong thí nghiệm đầy đủ, nên lặp phép đo sau những epoch xác định, với nhiều batch/seed và chuẩn hóa theo kích thước tensor nếu muốn so sánh gradient norm giữa các layer có shape khác nhau.

Gradient norm **không phải thước đo feature importance độc lập**: giá trị lớn có thể xuất hiện do scale của loss, chuẩn hóa hoặc nhánh sau, chứ không nhất thiết biểu thị feature tốt.

### 9.3. Cách thiết kế ablation cho DenseNet

Muốn xác định một thay đổi thực sự mang lại lợi ích gì, hãy đặt giả thuyết và chỉ thay những biến được nêu:

| Thí nghiệm | Yếu tố thay đổi | Những gì cần giữ/ghi rõ |
| --- | --- | --- |
| A — Growth rate | \(k=8,12,16\) | Cùng dataset, số dense layers, optimizer, seed; báo số tham số/FLOPs/memory vì thay \(k\) cũng thay chi phí |
| B — Bottleneck | Có/không Conv 1×1 | Cùng \(C_0,k,L\); báo số phép tính và tham số, vì topology khác |
| C — Compression | \(\theta=0.5,0.75,1.0\) | Cùng block layout; đo ảnh hưởng đến số kênh transition, latency và accuracy |
| D — Số layers | Chẳng hạn 3/4 hoặc 6/8 | Cùng growth rate, đồng thời báo số bước, tham số và bộ nhớ |
| E — Dense vs. residual | Concatenation so với residual addition | Cần thiết kế projection/width tương ứng; đếm tham số và FLOPs, dùng cùng budget |
| F — Checkpointing | Bật/tắt recomputation khi train | Kiểm tra gradient gần tương đương, cùng batch, đo peak VRAM và thời gian |

Trong ablation ở mức nghiên cứu, nên chạy nhiều seed, báo mean/độ lệch và dùng validation để chọn cấu hình; test dành cho kết quả cuối. Không thể kết luận “dense connections giúp tăng accuracy” nếu cùng lúc tăng gấp đôi số tham số hoặc thay toàn bộ quy trình augment.

### 9.4. Kiểm tra bộ nhớ và thời gian

Với GPU CUDA, có thể đo peak memory đã được PyTorch allocator ghi nhận trong một bước train:

~~~python
# Đo chỉ khi có CUDA; minh họa cách dùng API, không có kết quả cố định.
if torch.cuda.is_available():
    device = torch.device("cuda")
    gpu_model = SmallDenseNet().to(device)
    optimizer = torch.optim.AdamW(gpu_model.parameters(), lr=1e-3)
    inputs = torch.randn(16, 3, 32, 32, device=device)
    labels = torch.randint(0, 2, (16,), device=device)

    torch.cuda.reset_peak_memory_stats(device)
    gpu_model.train()
    optimizer.zero_grad(set_to_none=True)
    loss = F.cross_entropy(gpu_model(inputs), labels)
    loss.backward()
    optimizer.step()
    torch.cuda.synchronize(device)

    peak_mb = torch.cuda.max_memory_allocated(device) / (1024 ** 2)
    print("Peak allocated by PyTorch (MiB):", round(peak_mb, 2))
~~~

`max_memory_allocated` theo dõi bộ nhớ **được cấp phát bởi PyTorch allocator**, không phải tổng bộ nhớ GPU ở cấp hệ điều hành. Số đo phụ thuộc batch, độ phân giải, precision, optimizer, thiết bị, phiên bản thư viện và trạng thái warm-up. Với đo thời gian GPU, cần đồng bộ CUDA trước và sau đoạn được tính giờ để tránh đọc thời gian thấp giả tạo do thực thi bất đồng bộ.

Nếu muốn so sánh memory và throughput, áp dụng cùng quy trình warm-up/đo cho các mô hình và báo cả **số tham số**, **training peak memory**, **latency**, **throughput** cùng thiết bị cụ thể.

## 10. Ứng dụng và giới hạn của DenseNet

### 10.1. Phân loại ảnh

DenseNet thường được dùng làm mạng trích đặc trưng cho ảnh. Trong phân loại, feature maps của block cuối đi qua normalization/activation, global average pooling và classifier. Tùy dữ liệu, có thể huấn luyện từ đầu hoặc fine-tune backbone đã pretrained.

Khi fine-tune, cần giữ đúng preprocessing của pretrained weights, chẳng hạn miền giá trị ảnh, số kênh, resize/crop và normalization. Không chỉ thay Linear cuối rồi giả định input bất kỳ sẽ phù hợp. Nếu số lớp thay đổi, kiểm tra shape `[B,num_classes]` và dùng loss tương ứng với bài toán.

### 10.2. Phân đoạn ảnh và phát hiện đối tượng

DenseNet có thể làm **encoder/backbone** để tạo feature maps ở nhiều độ phân giải cho segmentation hoặc detection. Dense connections bên trong một block giúp tái sử dụng đặc trưng; decoder/feature pyramid có thể dùng thêm skip hoặc fusion riêng để kết hợp feature maps giữa các stage.

**Phân biệt hai phạm vi skip:**

- **DenseNet:** nối những feature ở các tầng trước **trong cùng dense block**.
- **U-Net:** chuyển feature từ encoder sang decoder, thường nối theo kênh sau khi căn chỉnh độ phân giải.

Chúng có thể xuất hiện đồng thời trong một kiến trúc, nhưng không phải là một cơ chế duy nhất.

### 10.3. Ảnh y sinh và dữ liệu không gian hẹp

Trong một số tác vụ ảnh y sinh, mạng có nhiều đường tái sử dụng feature có thể hữu ích khi số mẫu huấn luyện hạn chế. Tuy nhiên, kết quả phụ thuộc nhãn, cách chia theo bệnh nhân/cơ sở, cân bằng lớp, độ phân giải và augmentation.

Không được xem ít tham số hơn là bảo đảm không overfit. Đặc biệt với nhiều ảnh của cùng bệnh nhân, phải chia theo **bệnh nhân hoặc nhóm độc lập**, tránh cho ảnh gần trùng nhau xuất hiện ở train và test.

### 10.4. Âm thanh dạng spectrogram

Spectrogram thường có dạng tensor \([B,C,F,T]\), với \(F\) là trục tần số và \(T\) là thời gian. Có thể áp dụng DenseNet 2D trên các bản đồ thời gian–tần số, nhưng cần bảo đảm pooling/stride không phá hủy những chi tiết thời gian quan trọng.

Một stem cho ảnh RGB có 3 kênh không phù hợp nguyên dạng nếu spectrogram chỉ có một kênh; phải thay số kênh đầu vào và đánh giá lại pretrained weight strategy. Tương tự, việc augmentation spectrogram cần phản ánh âm học thay vì sao chép máy móc color jitter của ảnh.

### 10.5. Khi DenseNet có thể không phù hợp

DenseNet không nhất thiết là lựa chọn tốt khi:

- Thiết bị rất hạn chế VRAM hoặc băng thông bộ nhớ.
- Mạng cần thông lượng rất cao và concatenation tạo overhead đáng kể.
- Bài toán có cấu trúc thời gian dài, quan hệ văn bản hoặc cấu trúc đồ thị mà CNN 2D không mô tả đầy đủ.
- Chi phí triển khai ưu tiên latency/energy hơn lợi ích accuracy nhỏ.
- Một kiến trúc ResNet, ConvNeXt hoặc Transformer cho trade-off tốt hơn trên dữ liệu và phần cứng thực tế.

Việc quyết định nên dùng DenseNet, ResNet hay một họ mạng thị giác khác cần dựa trên cùng data split, cùng metric và ngân sách, không chỉ vào độ sâu, số tham số hoặc danh tiếng kiến trúc.

## 11. Lỗi thường gặp và cách chẩn đoán

| Lỗi/hiểu nhầm | Hệ quả | Cách kiểm tra và sửa |
| --- | --- | --- |
| Dùng phép cộng thay vì nối feature | Mất cơ chế dense feature reuse, có thể lỗi shape | Dùng `torch.cat(features, dim=1)` trong định nghĩa DenseNet. |
| Nối theo chiều batch `dim=0` | Trộn số mẫu thành batch lớn hơn, nhãn lệch | Với `[B,C,H,W]`, nối theo **`dim=1`**. |
| Quên cập nhật `in_channels` của layer tiếp theo | Convolution nhận sai số kênh | Dùng `C_in = C0 + (layer_index) * k` theo chỉ số từ 0. |
| Tưởng growth rate là tổng số kênh output | Ước lượng sai shape và tham số | Mỗi layer **thêm** \(k\) kênh; cuối block \(C_0+Lk\). |
| Dùng stride 2 bên trong dense block | Các feature có \(H,W\) khác nhau, không nối được | Giữ kích thước không gian trong block; downsample ở transition. |
| Quên compression ở transition | Số kênh tăng quá nhanh, tốn bộ nhớ | Tính \(C_{\mathrm{out}}=\lfloor\theta C\rfloor\), kiểm tra \(\theta\). |
| Nhầm bottleneck \(4k\) với số kênh mới | Số kênh dự đoán sau block bị sai | Conv 1×1 tạo \(4k\) trung gian, Conv 3×3 tạo **\(k\) mới**. |
| Khẳng định bottleneck luôn giảm parameters | Có thể sai ở \(C_{\ell}\) nhỏ | Đếm trọng số theo từng phép convolution và profile thực. |
| Dùng một list Python thường thay vì `nn.ModuleList` để chứa layers | Tham số trong list có thể không được đăng ký | Dùng `nn.ModuleList` hoặc `nn.Sequential` phù hợp. |
| Giữ nhiều bản `cat`/activation không cần thiết | VRAM tăng cao, dễ OOM | Profile memory; cân nhắc checkpointing, giảm \(k\), batch hoặc độ phân giải. |
| BatchNorm với batch quá nhỏ | Thống kê train không ổn định | Tăng batch hoặc thử GroupNorm/normalization phù hợp. |
| Không gọi `model.eval()` khi validation | BatchNorm/Dropout tiếp tục hành vi train | Dùng `model.eval()` với `torch.inference_mode()` và không optimizer step. |
| Dùng preprocessing khác pretrained weights | Đầu vào lệch phân phối đã huấn luyện | Đọc và giữ đúng transform của weights được chọn. |
| So hai mạng khác tham số/FLOPs nhưng quy lợi ích cho dense connections | Kết luận ablation không công bằng | Báo và cố gắng kiểm soát tham số, FLOPs, thời gian, số bước. |
| Chọn growth rate hoặc checkpoint bằng test accuracy | Test bị rò vào quá trình lựa chọn | Chọn bằng validation; chỉ test sau khi đã chốt cấu hình. |
| Chỉ nhìn accuracy mà bỏ qua latency/VRAM | Cấu hình khó triển khai dù dự đoán tốt | Báo thêm throughput, latency, peak memory và kích thước model. |

### 11.1. Quy trình debug một DenseNet mới

1. **In shape của mọi stage:** sau stem, mỗi dense block, mỗi transition và classifier.
2. **Tính số kênh bằng tay:** với mỗi block dùng \(C_0+Lk\); với transition dùng \(\lfloor\theta C\rfloor\).
3. **Kiểm tra phép nối:** tất cả tensor trong một block có cùng batch/height/width; concatenate đúng chiều kênh.
4. **Kiểm tra đăng ký tham số:** `list(model.named_parameters())` phải chứa cả Conv/BatchNorm của mọi dense layer.
5. **Thử backward trên một batch nhỏ:** loss hữu hạn, gradient không phải `None` ở những tham số phải được học.
6. **Đo activation/gradient norms:** so theo stage và theo thời điểm train khi nghi ngờ vanishing/exploding.
7. **Đo bộ nhớ:** phân biệt allocated/reserved GPU memory và đo với batch/precision thực tế.
8. **Xác nhận validation độc lập:** không cập nhật optimizer hoặc BN running stats trong eval.
9. **Lưu checkpoint:** giữ model weights, preprocessing, cấu hình growth rate, block layout, compression và label mapping.
10. **Thử nạp lại:** suy luận trên cùng input và so logits trước/sau khi lưu để phát hiện khác biệt cấu hình.

### 11.2. Cơ hội tối ưu và những đánh đổi

Nếu model không học tốt, đừng tự động tăng \(k\) hoặc số layers. Hãy bắt đầu bằng một baseline rất nhỏ, xác nhận loss giảm trên tập train nhỏ, kiểm tra augmentation/normalization và dùng learning-rate range thích hợp. Khi đã có pipeline đúng, thay từng yếu tố:

- Tăng \(k\) nếu nghi ngờ thiếu dung lượng biểu diễn, đồng thời ghi thay đổi chi phí.
- Tăng số dense layers nếu cần depth lớn hơn và có dữ liệu/ngân sách đủ.
- Giảm compression nếu muốn giữ nhiều kênh qua transition; đổi lại VRAM và FLOPs có thể tăng.
- Thêm regularization khi train loss thấp nhưng validation loss xấu; kiểm tra data leakage và các nhóm dữ liệu trước.
- Dùng checkpointing nếu bộ nhớ là giới hạn, chấp nhận thời gian train dài hơn.

Mỗi thay đổi nên có giả thuyết, tiêu chí đánh giá và ngân sách rõ ràng. Không nên kết luận chỉ từ một seed hoặc chỉ từ một lần chạy ở batch size rất nhỏ.

## 12. Bài tập thực hành

Các bài tập độc lập. Hãy tự giải trước khi mở phần đáp án, không dùng kết quả của bài này làm dữ kiện cho bài khác.

### Bài 1 — Growth rate và kích thước tensor

Một dense block nhận \([B,48,28,28]\), gồm 5 dense layers, growth rate \(k=12\), các convolution giữ nguyên kích thước không gian.

1. Mỗi layer nhận bao nhiêu kênh?
2. Mỗi layer sinh thêm bao nhiêu kênh?
3. Shape đầu ra block là gì?

### Bài 2 — Số tham số của Conv 3×3 đơn giản

Cho dense block với \(C_0=32\), \(k=8\), \(L=4\). Mỗi layer chỉ dùng một Conv \(3\times3\), không bias, sinh \(k\) kênh. Tính số convolution kernel weights toàn block.

### Bài 3 — Bottleneck có luôn tiết kiệm?

Một dense layer nhận 120 kênh, growth rate \(k=24\), bottleneck factor \(b=4\), không bias.

1. Convolution 1×1 sinh bao nhiêu kênh trung gian?
2. Tính số tham số Conv 1×1 và Conv 3×3 trong bottleneck.
3. So với Conv 3×3 trực tiếp từ 120 xuống 24 kênh, bottleneck dùng nhiều hay ít kernel weights hơn?

### Bài 4 — Transition và block tiếp theo

Một dense block bắt đầu 64 kênh, có 6 layers, \(k=16\). Input không gian \(32\times32\). Transition dùng compression \(\theta=0.5\), AvgPool \(2\times2\) stride 2. Sau đó là dense block thứ hai có 4 layers và \(k=16\).

Tính số kênh cuối block 1, shape sau transition và số kênh cuối block 2.

### Bài 5 — DenseNet-121

Một cấu hình DenseNet-121 có stem 64 kênh, growth rate 32, số layers ở bốn dense block là \([6,12,24,16]\), compression \(\theta=0.5\) ở ba transition. Tính lần lượt số kênh:

- Sau dense block 1 và transition 1.
- Sau dense block 2 và transition 2.
- Sau dense block 3 và transition 3.
- Sau dense block 4.

Cho biết vì sao số 121 không phải số lần concat trong mạng.

### Bài 6 — Dense concatenation hay residual addition?

Một feature map đầu vào có shape \([B,32,16,16]\), nhánh biến đổi trả \([B,16,16,16]\).

1. Nếu dùng DenseNet concatenation, shape output là gì?
2. Nếu dùng ResNet addition, phép cộng trực tiếp có hợp lệ không?
3. Có thể làm gì để cộng được trong thiết kế ResNet? Việc đó có còn là identity shortcut nguyên dạng không?

### Bài 7 — Tính bộ nhớ của feature map

Một tensor có shape \([8,96,16,16]\) ở precision FP32, mỗi phần tử 4 byte.

1. Tính dung lượng tensor theo byte và MiB (\(1\ \mathrm{MiB}=2^{20}\) byte).
2. Vì sao tổng VRAM dùng khi train một DenseNet lớn hơn dung lượng của riêng một tensor này?

### Bài 8 — Sửa lỗi triển khai DenseBlock

Một người viết:

~~~python
features = x
for layer in layers:
    new_feature = layer([features])
    features = features + new_feature
return features
~~~

Giả sử `x` có 24 kênh và `new_feature` có 12 kênh. Chỉ ra lỗi toán tử và lỗi tổ chức feature; viết lại pseudocode đúng của DenseBlock.

### Bài 9 — Đường gradient qua concatenation

Cho \(y=[x,F(x)]\) và loss tuyến tính \(\mathcal{L}=a^\top x+b^\top F(x)\), với \(a,b\) là vector hệ số có chiều phù hợp. Viết \(\nabla_x\mathcal{L}\) bằng Jacobian \(J_F(x)\) và giải thích vì sao không thể kết luận gradient luôn không biến mất.

### Bài 10 — Thiết kế thực nghiệm cho bài toán ảnh

Bạn có bộ dữ liệu ảnh gồm nhiều ảnh của cùng một đối tượng từ các góc chụp khác nhau, mục tiêu là dự đoán trên đối tượng **chưa gặp**. Hãy đề xuất:

1. Cách chia train/validation/test và cách xử lý preprocessing.
2. Những mô hình baseline cần so sánh với DenseNet.
3. Cách kiểm soát ngân sách và lựa chọn siêu tham số.
4. Ít nhất bốn metric/tài nguyên cần báo cáo.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Số kênh đầu vào năm layers: \(48,60,72,84,96\). Mỗi layer sinh thêm \(12\) kênh. Sau block có \(48+5\cdot12=\boxed{108}\) kênh, đầu ra \(\boxed{[B,108,28,28]}\).

**Bài 2.** Số kênh đầu vào bốn layers: \(32,40,48,56\), tổng \(176\). Mỗi Conv 3×3 có \(9C_{\ell}\cdot8\) trọng số, nên cả block có \(9\cdot8\cdot176=\boxed{12\,672}\) kernel weights. Không tính BatchNorm, bias và classifier.

**Bài 3.** Bottleneck có \(4k=96\) kênh trung gian. Conv 1×1: \(120\cdot96=\boxed{11\,520}\). Conv 3×3: \(9\cdot96\cdot24=\boxed{20\,736}\). Tổng bottleneck \(=32\,256\). Conv 3×3 trực tiếp: \(9\cdot120\cdot24=\boxed{25\,920}\). Ở ví dụ này bottleneck **nhiều** hơn \(6\,336\) weights; không nên mặc định bottleneck luôn rẻ hơn.

**Bài 4.** Dense block 1: \(64+6\cdot16=\boxed{160}\) kênh. Transition: \(\lfloor0.5\cdot160\rfloor=80\) kênh, không gian giảm \(32\times32\to16\times16\), shape \(\boxed{[B,80,16,16]}\). Dense block 2: \(80+4\cdot16=\boxed{144}\) kênh.

**Bài 5.** Block 1: \(64+6\cdot32=\boxed{256}\); transition 1: **128**. Block 2: \(128+12\cdot32=\boxed{512}\); transition 2: **256**. Block 3: \(256+24\cdot32=\boxed{1024}\); transition 3: **512**. Block 4: \(512+16\cdot32=\boxed{1024}\). Số 121 thuộc cách đếm các tầng có trọng số trong cấu hình DenseNet-BC, không phải số dense layers (ở đây là 58) hay số lần ghép tensor.

**Bài 6.** Concatenation theo kênh trả \(\boxed{[B,48,16,16]}\). Không thể cộng theo phần tử tensor 32 và 16 kênh. ResNet có thể chiếu shortcut 32→16 bằng Conv 1×1 rồi cộng, hoặc thiết kế nhánh \(F\) trả 32 kênh. Nếu dùng phép chiếu shortcut, đường shortcut không còn là identity nguyên dạng.

**Bài 7.** Số phần tử \(8\cdot96\cdot16\cdot16=196\,608\). FP32 cần \(196\,608\cdot4=\boxed{786\,432\text{ byte}}=\boxed{0.75\text{ MiB}}\). Khi train còn nhiều activation trung gian, các bản concat, tham số, gradient, optimizer states, temporary workspaces và overhead allocator; vì vậy tổng VRAM lớn hơn một tensor.

**Bài 8.** Phép `features + new_feature` là addition và còn có thể lỗi vì 24 khác 12 kênh. Ngoài ra, `features` chỉ chứa tensor tích lũy thay vì một danh sách đầy đủ các đầu ra trước. Pseudocode đúng:

~~~python
features = [x]
for layer in layers:
    new_feature = layer(features)
    features.append(new_feature)
return torch.cat(features, dim=1)
~~~

**Bài 9.** Theo quy tắc dây chuyền:

\[
\boxed{\nabla_x\mathcal{L}=a+J_F(x)^\top b}.
\]

Hạng \(a\) đến từ phần feature được sao chép trực tiếp. Nhưng nếu \(a\) và \(J_F^\top b\) triệt tiêu hoặc downstream không dùng feature cũ (\(a\approx0\)), gradient vẫn có thể nhỏ. Dense connection tăng đường truyền thông tin, không bảo đảm gradient luôn khác 0.

**Bài 10.** Chia theo **ID đối tượng** để mọi ảnh của cùng đối tượng chỉ nằm trong một tập; fit mọi thống kê có học trên train và áp dụng cố định cho validation/test. So với một CNN tuần tự và một ResNet phù hợp, đồng thời ghi tham số/FLOPs để tránh so sánh bất công. Dùng cùng split, augmentation protocol, loss, optimizer budget, số steps/epochs, seed hoặc nhiều seed; chọn growth rate, compression và checkpoint theo validation. Báo ít nhất accuracy/macro-F1 (hoặc metric phù hợp), validation loss, test metric cuối, số tham số, FLOPs, latency, peak VRAM và độ biến thiên giữa seed. Không dùng test để lặp lại lựa chọn cấu hình.

</details>

## 13. Checklist hoàn thành bài DenseNet

- [ ] Phân biệt **dense concatenation** với residual addition và skip giữa encoder/decoder.
- [ ] Viết được \(\boldsymbol{x}_{\ell}=H_{\ell}([\boldsymbol{x}_0,\ldots,\boldsymbol{x}_{\ell-1}])\).
- [ ] Tính đúng \(C_{\mathrm{out}}=C_0+Lk\) và số kênh đầu vào từng dense layer.
- [ ] Biết bottleneck Conv 1×1 sinh \(4k\) kênh trung gian, Conv 3×3 sinh \(k\) kênh mới.
- [ ] Tính đúng compression \(C_{\mathrm{transition}}=\lfloor\theta C\rfloor\) và giảm độ phân giải tại transition.
- [ ] Kiểm tra được cấu hình DenseNet-121 với bốn block 6–12–24–16.
- [ ] Đọc được shape `[B,C,H,W]` và nối theo chiều kênh `dim=1`.
- [ ] Biết DenseNet có thể giảm trùng lặp feature nhưng không bảo đảm ít VRAM hoặc nhanh hơn.
- [ ] Xây và kiểm tra được DenseLayer, DenseBlock, transition, global pooling và classifier trong PyTorch.
- [ ] Đã kiểm tra forward/backward, finite loss/gradients và đúng train/eval mode.
- [ ] Có baseline cùng giao thức, lưu số tham số, thời gian, bộ nhớ và metric thật.
- [ ] Dùng validation để chọn mô hình, test độc lập để đánh giá cuối.
- [ ] Ghi cấu hình growth rate, số layers, compression, optimizer, input transforms và seed để tái lập.

**Kết luận:** DenseNet khuyến khích tái sử dụng đặc trưng bằng cách cho mỗi dense layer nhìn thấy **toàn bộ feature đã tạo trước trong cùng block**. Growth rate \(k\) quyết định số kênh mới được thêm ở mỗi tầng; bottleneck và transition giúp kiểm soát chi phí khi số kênh tăng. Các đường concatenation tạo thêm lối truyền tín hiệu và gradient, nhưng không loại bỏ nhu cầu thiết kế normalization, optimizer và dữ liệu đúng cách. Giá trị của DenseNet cần được chứng minh bằng thực nghiệm công bằng về **chất lượng dự đoán, số tham số, chi phí tính toán, bộ nhớ và khả năng tổng quát hóa**.
