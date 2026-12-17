# Thiết kế mô hình gọn nhẹ với MobileNet và EfficientNet

Mô hình thị giác không chỉ cần dự đoán chính xác. Khi chạy trên điện thoại, camera thông minh, thiết bị IoT hoặc máy chủ có ngân sách hạn chế, mô hình còn phải đáp ứng giới hạn về **độ trễ, bộ nhớ, kích thước tệp, năng lượng và thông lượng**. MobileNet và EfficientNet là hai họ kiến trúc CNN được thiết kế để cân bằng các yêu cầu này theo những cách khác nhau.

MobileNet tập trung vào các phép tích chập hiệu quả, đặc biệt là **depthwise separable convolution**, cùng các block residual gọn nhẹ. EfficientNet xây dựng một kiến trúc nền rồi mở rộng đồng thời chiều sâu, chiều rộng và độ phân giải theo một quy tắc compound scaling. EfficientNetV2 tiếp tục điều chỉnh block và quy trình huấn luyện để cải thiện hiệu quả ở các quy mô khác nhau.

Bài học thuộc chương **Kiến trúc thị giác** của module **AI_DEEP_LEARNING**. Nội dung phục vụ việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, đồng thời cung cấp cách tư duy có thể áp dụng khi so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua thực nghiệm.

> **Nguyên tắc thiết kế:** Mô hình có ít tham số hoặc FLOPs thấp chưa chắc chạy nhanh nhất trên thiết bị đích. Hãy chọn kiến trúc theo **độ chính xác trên dữ liệu mục tiêu và chi phí đo được trên phần cứng triển khai**, không chỉ theo một con số lý thuyết.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao convolution chuẩn tốn chi phí lớn và cách depthwise separable convolution giảm phép tính.
2. Phân tích MobileNetV1, MobileNetV2 và MobileNetV3 qua width multiplier, resolution multiplier, inverted residual và linear bottleneck.
3. Mô tả MBConv, squeeze-and-excitation và compound scaling trong EfficientNet.
4. Phân biệt EfficientNet với EfficientNetV2, bao gồm Fused-MBConv và progressive learning.
5. Tính gần đúng MACs, tham số và kích thước feature map của một block.
6. Chọn model variant và input resolution theo ràng buộc triển khai.
7. Dùng pretrained model trong PyTorch và TensorFlow/Keras, thay classifier head và fine-tune có kiểm soát.
8. Phân biệt FLOPs, MACs, parameter count, latency, throughput, peak memory và năng lượng.
9. Lập benchmark công bằng, có warm-up, đo p50/p95 latency và đánh giá trên đúng runtime.
10. Kết hợp quantization, pruning, knowledge distillation và kiểm thử chất lượng để đưa mô hình lên thiết bị.

## 2. Vì sao cần kiến trúc gọn nhẹ?

CNN phân loại ảnh thường gồm các lớp convolution, normalization, activation, pooling và classifier. Ở độ phân giải lớn, các feature map trung gian có thể chiếm nhiều bộ nhớ; convolution lặp lại trên nhiều channel tạo lượng phép toán lớn.

Khi triển khai, các ràng buộc thường gặp:

- **Latency:** thời gian xử lý một ảnh, thường cần đo p50 và p95.
- **Throughput:** số ảnh xử lý mỗi giây khi có nhiều request hoặc batch.
- **Model size:** kích thước trọng số lưu trữ hoặc tải xuống.
- **Peak memory:** bộ nhớ đỉnh cho weights, activation, workspace và runtime.
- **Energy:** năng lượng cho mỗi dự đoán hoặc mỗi đơn vị thời gian.
- **Accuracy/quality:** chất lượng theo nhiệm vụ và phân phối dữ liệu thực tế.
- **Robustness:** khả năng hoạt động với ánh sáng, góc chụp, thiết bị và miền dữ liệu khác nhau.

Một model nhỏ hơn có thể giảm thời gian tải và bộ nhớ trọng số, nhưng chưa chắc giảm activation memory hoặc latency. Ví dụ, phép toán depthwise có ít MACs nhưng có thể không tận dụng GPU tốt bằng convolution dày đặc do truy cập bộ nhớ và hiệu quả kernel.

## 3. Chi phí của convolution chuẩn

Xét một input feature map có kích thước \(H\times W\), \(M\) input channels và một convolution tạo \(N\) output channels với kernel \(K\times K\), stride và padding cho output có kích thước \(H_o\times W_o\).

Số MACs (multiply-accumulate operations) gần đúng:

\[
\boxed{
\operatorname{MACs}_{\mathrm{standard}}
=H_oW_oMNK^2
}
\]

Nếu có bias, số phép cộng bias bổ sung thường nhỏ hơn đáng kể so với phép tính convolution và thường được bỏ qua trong ước lượng sơ bộ.

Số tham số kernel:

\[
\boxed{
P_{\mathrm{standard}}=MNK^2
}
\]

Nếu có bias, cộng thêm \(N\) tham số. Công thức chưa tính normalization, classifier head hoặc các layer khác.

### 3.1. Ví dụ

Cho:

- \(H_o=W_o=56\);
- \(M=32\);
- \(N=64\);
- \(K=3\).

Số MACs:

\[
56\cdot56\cdot32\cdot64\cdot9
=57.802.752.
\]

Số tham số kernel:

\[
32\cdot64\cdot9=18.432.
\]

Đây là chi phí của một lớp convolution chuẩn trong ví dụ, không phải toàn bộ mạng.

### 3.2. MACs và FLOPs

Một MAC thường gồm một phép nhân và một phép cộng. Tùy quy ước, tài liệu có thể báo:

- 1 MAC;
- 2 FLOPs cho một MAC (một multiply và một add);
- hoặc một quy ước đếm khác có nêu rõ cách tính.

Khi so sánh hai nguồn FLOPs, cần kiểm tra công cụ đếm có tính bias, activation, pooling, normalization và các phép toán phụ hay không. Không so sánh trực tiếp các số liệu dùng quy ước khác nhau.

## 4. Depthwise separable convolution

MobileNetV1 sử dụng rộng rãi **depthwise separable convolution**, tách convolution chuẩn thành hai bước:

1. **Depthwise convolution:** áp một kernel không gian riêng cho từng input channel.
2. **Pointwise convolution:** dùng kernel \(1\times1\) để kết hợp các channel thành output channels.

### 4.1. Depthwise convolution

Với \(M\) input channels, mỗi channel có một kernel \(K\times K\). Nếu depth multiplier bằng 1, số MACs:

\[
\operatorname{MACs}_{\mathrm{depthwise}}
=H_oW_oMK^2.
\]

Phép toán lọc không gian được thực hiện riêng trên từng channel, không trộn thông tin giữa channel.

### 4.2. Pointwise convolution

Sau depthwise, pointwise convolution \(1\times1\) trộn \(M\) channel thành \(N\) output channels:

\[
\operatorname{MACs}_{\mathrm{pointwise}}
=H_oW_oMN.
\]

Tổng chi phí:

\[
\boxed{
\operatorname{MACs}_{\mathrm{separable}}
=H_oW_o(MK^2+MN)
}
\]

Tỷ lệ so với convolution chuẩn:

\[
\boxed{
\frac{\operatorname{MACs}_{\mathrm{separable}}}
{\operatorname{MACs}_{\mathrm{standard}}}
=\frac1N+\frac1{K^2}
}
\]

với giả định depth multiplier bằng 1 và cùng kích thước output.

### 4.3. Ví dụ so sánh

Với \(K=3\), \(M=32\), \(N=64\), tỷ lệ:

\[
\frac1{64}+\frac1{9}
\approx0{,}1267.
\]

Depthwise separable convolution dùng khoảng 12,67% số MACs của convolution chuẩn trong ví dụ lý tưởng này, tương đương giảm khoảng 87,33% MACs của lớp đó.

Tính trực tiếp:

\[
\operatorname{MACs}_{\mathrm{depthwise}}
=56\cdot56\cdot32\cdot9
=903.168,
\]

\[
\operatorname{MACs}_{\mathrm{pointwise}}
=56\cdot56\cdot32\cdot64
=6.422.528,
\]

\[
\operatorname{MACs}_{\mathrm{separable}}
=7.325.696.
\]

So với 57.802.752 MACs của convolution chuẩn, số phép tính giảm mạnh. Tuy nhiên, latency thực tế còn phụ thuộc kernel implementation, layout, kích thước tensor, memory bandwidth và phần cứng.

### 4.4. Điểm mạnh và giới hạn

**Điểm mạnh:**

- Giảm số tham số và MACs so với convolution chuẩn.
- Tách việc lọc không gian và trộn channel.
- Phù hợp với các thiết bị có ngân sách compute hạn chế.

**Giới hạn:**

- Depthwise convolution có thể khó tận dụng phần cứng song song như convolution dày đặc.
- Hai bước riêng có thể tạo thêm chi phí đọc/ghi activation.
- Một số runtime tối ưu depthwise tốt, một số runtime khác lại không.
- Giảm MACs không bảo đảm giảm latency cùng tỷ lệ.

## 5. MobileNetV1: width multiplier và resolution multiplier

MobileNetV1 xây dựng mạng từ các block depthwise separable convolution. Hai tham số điều chỉnh quy mô phổ biến:

- **Width multiplier \(\alpha\):** giảm hoặc tăng số channel.
- **Resolution multiplier \(\rho\):** thay đổi độ phân giải đầu vào và các feature map không gian.

### 5.1. Width multiplier

Nếu layer chuẩn có \(M\) input channels và \(N\) output channels, phiên bản width multiplier dùng gần đúng:

\[
M_\alpha=\alpha M,\qquad N_\alpha=\alpha N.
\]

Với pointwise convolution, MACs tỷ lệ gần với \(\alpha^2\); với depthwise convolution, MACs tỷ lệ gần với \(\alpha\), nếu các yếu tố khác giữ nguyên.

Do pointwise thường chiếm phần lớn chi phí, giảm width multiplier có thể làm giảm đáng kể MACs và số tham số. Nhưng số channel nhỏ hơn cũng làm giảm năng lực biểu diễn.

### 5.2. Resolution multiplier

Nếu chiều cao và chiều rộng đầu vào cùng được nhân với \(\rho\), số vị trí không gian gần tỷ lệ:

\[
H_oW_o\propto\rho^2.
\]

Vì vậy, MACs convolution thường giảm gần theo \(\rho^2\), còn số tham số không đổi khi chỉ thay độ phân giải.

Ví dụ giảm input từ \(224\times224\) xuống \(160\times160\):

\[
\rho=\frac{160}{224}\approx0{,}714,
\qquad \rho^2\approx0{,}510.
\]

Chi phí không gian có thể còn khoảng 51% nếu các tầng có kích thước tỷ lệ tương ứng. Thực tế còn phụ thuộc rounding, stem, pooling và shape từng stage.

### 5.3. Kết hợp hai hệ số

Với depthwise separable network, giảm đồng thời width và resolution làm giảm compute mạnh. Một ước lượng thô cho các lớp pointwise chi phối:

\[
\operatorname{MACs}\propto\alpha^2\rho^2.
\]

Đây là xấp xỉ để hiểu xu hướng, không phải công thức chính xác cho toàn mạng. Các tầng depthwise, classifier, rounding channel và overhead runtime khiến scaling thực tế khác.

### 5.4. Chọn alpha và resolution

| Thay đổi | Tác động thường gặp | Rủi ro |
|---|---|---|
| Giảm \(\alpha\) | Ít channel, ít tham số và compute | Mất năng lực biểu diễn |
| Giảm \(\rho\) | Ít pixel, giảm activation và compute | Mất chi tiết vật thể nhỏ |
| Tăng \(\alpha\) | Tăng năng lực channel | Tăng weights và compute |
| Tăng \(\rho\) | Giữ nhiều chi tiết ảnh | Tăng compute gần bậc hai theo kích thước |

Với phát hiện vật thể nhỏ hoặc phân loại lỗi bề mặt mảnh, giảm độ phân giải quá nhiều có thể làm mất tín hiệu quan trọng dù model vẫn chạy nhanh.

## 6. MobileNetV2: inverted residual và linear bottleneck

MobileNetV2 thay đổi block cơ bản để cải thiện luồng biểu diễn trong mạng gọn nhẹ. Hai ý tưởng quan trọng:

- **Inverted residual:** mở rộng channel ở giữa block, xử lý depthwise, rồi chiếu về số channel hẹp.
- **Linear bottleneck:** không dùng activation phi tuyến mạnh sau projection về bottleneck hẹp.

### 6.1. Cấu trúc block

Một inverted residual block điển hình:

1. Expansion \(1\times1\): tăng channel từ \(C_{in}\) lên \(tC_{in}\).
2. Activation (thường ReLU6).
3. Depthwise convolution \(K\times K\), có thể stride 1 hoặc 2.
4. Activation ReLU6.
5. Projection \(1\times1\): giảm về \(C_{out}\), thường không có activation phi tuyến sau projection.
6. Residual connection nếu stride bằng 1 và số channel đầu vào/đầu ra tương thích.

Hệ số \(t\) là expansion factor. Khi \(t=1\), một số block không cần expansion layer riêng.

~~~mermaid
flowchart LR
    A["Input: C_in"] --> B["1×1 Expansion"]
    B --> C["ReLU6"]
    C --> D["K×K Depthwise"]
    D --> E["ReLU6"]
    E --> F["1×1 Linear Projection"]
    A --> G{"Stride=1 và shape khớp?"}
    F --> G
    G -->|Có| H["Cộng residual"]
    G -->|Không| I["Output"]
    H --> I
~~~

### 6.2. Vì sao gọi là inverted residual?

Residual block kiểu ResNet thường mở rộng biểu diễn ở nhánh chính và giữ đường skip ở không gian channel rộng. MobileNetV2 dùng bottleneck hẹp ở đầu/cuối block, còn phần xử lý trung gian có nhiều channel hơn. Đường residual nối hai biểu diễn hẹp khi shape cho phép, vì vậy gọi là inverted residual.

### 6.3. Vì sao projection là linear?

Trong một không gian biểu diễn rất hẹp, activation như ReLU có thể xóa nhiều thông tin do các giá trị âm bị cắt về 0. Projection tuyến tính giữ khả năng truyền thông tin qua bottleneck tốt hơn trong thiết kế này.

Điều đó không có nghĩa mọi activation đều có hại hoặc mọi layer projection đều phải linear. Đây là lựa chọn kiến trúc phù hợp với cách MobileNetV2 nén biểu diễn.

### 6.4. Chi phí gần đúng của block

Với feature map \(H_o\times W_o\), \(C_{in}\), expansion factor \(t\), output channels \(C_{out}\), kernel \(K\times K\), một block có chi phí chính:

\[
\operatorname{MACs}
\approx H_1W_1(C_{in}\cdot tC_{in})
+H_2W_2(tC_{in}K^2)
+H_2W_2(tC_{in}C_{out}),
\]

trong đó \(H_1,W_1\) là kích thước sau expansion (thường giữ nguyên), còn \(H_2,W_2\) là kích thước sau depthwise theo stride. Công thức bỏ qua normalization, activation, residual và bias.

Expansion factor lớn tăng compute ở pointwise expansion/projection, nhưng có thể cải thiện năng lực biểu diễn. Không nên chọn \(t\) chỉ theo số MACs; cần benchmark.

## 7. MobileNetV3: tối ưu theo phần cứng và kiến trúc

MobileNetV3 kết hợp thiết kế kiến trúc tự động và điều chỉnh thủ công theo mục tiêu triển khai. Hai biến thể nổi bật là **MobileNetV3-Large** và **MobileNetV3-Small**.

Các thành phần thường gặp:

- Inverted residual blocks.
- Depthwise convolution.
- Squeeze-and-excitation (SE) ở một số block.
- Activation h-swish hoặc ReLU tùy stage.
- Điều chỉnh stem, head và số channel theo biến thể.
- Tối ưu kiến trúc theo latency mục tiêu trên thiết bị tham chiếu.

### 7.1. Squeeze-and-excitation

SE học trọng số theo channel để điều chỉnh mức đóng góp của từng channel.

Với feature map \(X\in\mathbb R^{C\times H\times W}\), bước squeeze dùng global average pooling:

\[
z_c=\frac1{HW}\sum_{h,w}X_{c,h,w}.
\]

Bước excitation qua một mạng nhỏ:

\[
s=\sigma(W_2\,\delta(W_1z)),
\]

trong đó \(\delta\) là activation, \(\sigma\) thường là sigmoid. Đầu ra scale:

\[
\widetilde X_{c,h,w}=s_cX_{c,h,w}.
\]

SE thêm tham số và phép tính, nhưng cho phép mô hình điều chỉnh trọng số channel theo ngữ cảnh ảnh. Hiệu quả phụ thuộc nhiệm vụ và chi phí triển khai.

### 7.2. Hard-swish

Swish có dạng:

\[
\operatorname{swish}(x)=x\sigma(x).
\]

Hard-swish là xấp xỉ tính toán thuận tiện hơn:

\[
\boxed{
\operatorname{h\text{-}swish}(x)
=x\frac{\operatorname{ReLU6}(x+3)}6
}
\]

Nó giữ tính phi tuyến mượt tương đối trong vùng hoạt động nhưng dùng các phép toán đơn giản hơn trong một số runtime. Hiệu quả tốc độ phụ thuộc hỗ trợ kernel và compiler.

### 7.3. Large hay Small?

- **Large:** thường phù hợp khi ngân sách compute/bộ nhớ lớn hơn và cần chất lượng cao hơn.
- **Small:** nhắm tới thiết bị và ngân sách nhỏ hơn.

Không suy ra biến thể Small luôn nhanh hơn trên mọi chip hoặc Large luôn chính xác hơn trên mọi tập dữ liệu. Hãy đo trên runtime thực, với cùng preprocessing, batch và chế độ precision.

## 8. EfficientNet: MBConv và compound scaling

EfficientNet bắt đầu từ một kiến trúc baseline được tìm kiếm, sau đó mở rộng mạng theo ba chiều cùng lúc:

1. **Depth:** số block/lớp.
2. **Width:** số channel.
3. **Resolution:** kích thước ảnh đầu vào.

Ý tưởng là khi tăng ngân sách compute, không chỉ tăng một chiều mà phân bổ đồng thời để duy trì cân bằng giữa độ sâu, độ rộng và chi tiết ảnh.

### 8.1. MBConv

MBConv (mobile inverted bottleneck convolution) có cấu trúc gần với inverted residual block:

1. Expansion \(1\times1\) nếu expansion ratio lớn hơn 1.
2. Depthwise convolution.
3. SE trong các block được cấu hình.
4. Activation (EfficientNet ban đầu thường dùng Swish/SiLU).
5. Projection \(1\times1\) tuyến tính.
6. Residual nếu stride và channel phù hợp.

MBConv kết hợp lợi thế của depthwise separable convolution và inverted residual. Trong EfficientNet, các stage có thể dùng kernel size, expansion ratio và số repeats khác nhau.

### 8.2. Compound scaling

Gọi \(\phi\) là hệ số quy mô tổng thể. Một quy tắc scaling:

\[
\boxed{
d=\alpha^\phi,\qquad
w=\beta^\phi,\qquad
r=\gamma^\phi
}
\]

với:

- \(d\): hệ số chiều sâu;
- \(w\): hệ số chiều rộng;
- \(r\): hệ số độ phân giải;
- \(\alpha,\beta,\gamma\): các hệ số được chọn trong quá trình thiết kế.

Để giới hạn compute tăng theo một ngân sách mục tiêu, EfficientNet dùng ràng buộc gần đúng:

\[
\boxed{\alpha\beta^2\gamma^2\approx2}.
\]

Lý do: tăng depth gần tuyến tính chi phí, còn tăng width và resolution thường làm chi phí tăng gần theo bình phương. Khi \(\phi\) tăng một đơn vị, compute mục tiêu có xu hướng tăng khoảng gấp đôi theo xấp xỉ này.

Đây là quy tắc thiết kế/ước lượng; kiến trúc thực tế có rounding channel, số block nguyên và các tầng có chi phí khác nhau nên không nhất thiết đạt đúng tỷ lệ 2.

### 8.3. EfficientNet-B0 đến B7

Các biến thể EfficientNet-B0 đến B7 mở rộng từ baseline B0. Độ phân giải đầu vào thường được khuyến nghị trong cấu hình phổ biến:

| Variant | Input resolution thường dùng |
|---|---:|
| B0 | 224 |
| B1 | 240 |
| B2 | 260 |
| B3 | 300 |
| B4 | 380 |
| B5 | 456 |
| B6 | 528 |
| B7 | 600 |

Đây là kích thước quy ước thường gặp của họ model, không phải yêu cầu cứng cho mọi pipeline. Nếu đổi resolution, cần fine-tune/đánh giá lại vì scale vật thể, memory và chi phí tính toán đều thay đổi.

### 8.4. Vì sao compound scaling hữu ích?

Nếu chỉ tăng depth, mạng có thể sâu hơn nhưng feature map không đủ rộng hoặc ảnh đầu vào không đủ chi tiết. Nếu chỉ tăng width, số channel tăng nhưng receptive field theo tầng không tăng tương ứng. Nếu chỉ tăng resolution, mạng có nhiều pixel hơn nhưng năng lực channel/depth có thể không đủ để khai thác.

Compound scaling tìm cách mở rộng cân bằng cả ba chiều. Đây là nguyên tắc hữu ích khi thiết kế họ model theo nhiều ngân sách, thay vì chọn một kích thước mạng duy nhất.

## 9. EfficientNetV2: Fused-MBConv và progressive learning

EfficientNetV2 điều chỉnh kiến trúc và quy trình huấn luyện để cải thiện tốc độ huấn luyện, hiệu quả tham số và khả năng mở rộng ở các kích thước khác nhau.

Hai ý tưởng đáng chú ý:

### 9.1. Fused-MBConv

MBConv thường dùng expansion \(1\times1\) rồi depthwise convolution. Ở một số stage, đặc biệt phần đầu mạng với feature map lớn và channel chưa quá rộng, hai bước này có thể không tận dụng phần cứng tốt.

Fused-MBConv thay expansion và depthwise bằng một convolution chuẩn có kernel không gian, sau đó có projection nếu cần. Ý tưởng là dùng phép convolution dày đặc có kernel tối ưu tốt trên GPU/accelerator, dù số MACs lý thuyết có thể lớn hơn depthwise separable.

Do đó, **ít MACs hơn không luôn đồng nghĩa nhanh hơn**. Fused-MBConv là ví dụ cho thấy kiến trúc có thể chủ động tăng phép tính để đổi lấy kernel hiệu quả và tốc độ thực tế.

### 9.2. Progressive learning

Progressive learning tăng dần độ khó của quá trình huấn luyện, thường bằng cách thay đổi độ phân giải ảnh và điều chỉnh regularization/augmentation theo từng giai đoạn.

- Giai đoạn đầu dùng resolution nhỏ hơn để huấn luyện nhanh.
- Các giai đoạn sau tăng resolution để mô hình học chi tiết hơn.
- Augmentation/regularization có thể được điều chỉnh tương ứng với kích thước ảnh và độ khó.

Không phải cứ tăng resolution theo epoch là tự động tương đương progressive learning của EfficientNetV2. Cần thiết kế lịch rõ ràng, đồng bộ augmentation, batch size và learning rate.

## 10. So sánh MobileNet và EfficientNet

| Khía cạnh | MobileNetV1/V2/V3 | EfficientNet |
|---|---|---|
| Mục tiêu thiết kế | Mô hình gọn, hướng tới thiết bị di động/edge | Cân bằng accuracy và compute qua scaling |
| Phép toán nổi bật | Depthwise separable convolution | MBConv, SE; V2 có Fused-MBConv |
| Điều chỉnh kích thước | Width/resolution multiplier, biến thể Small/Large | Compound scaling depth/width/resolution |
| Residual | Inverted residual trong V2/V3 | MBConv thường có residual khi phù hợp |
| Channel attention | SE trong một số block V3 | SE trong MBConv của nhiều biến thể |
| Activation | ReLU6, h-swish tùy model | Swish/SiLU; cấu hình khác ở V2 |
| Điểm cần benchmark | Depthwise kernel và memory overhead | Fused/dense kernel, resolution và memory |
| Lựa chọn thực tế | Khi latency/size edge là ưu tiên chính | Khi cần nhiều mức cân bằng accuracy/compute |

Không có họ model nào thắng tuyệt đối. MobileNet có thể phù hợp hơn cho một thiết bị di động có runtime tối ưu depthwise; EfficientNet có thể đạt trade-off tốt hơn cho một ngân sách accuracy/compute khác. Kết quả phụ thuộc dữ liệu, số lớp, độ phân giải, phần cứng và runtime.

## 11. Chọn variant theo ngân sách triển khai

Một quy trình chọn model nên bắt đầu bằng ràng buộc đo được.

### 11.1. Xác định ngân sách

Ví dụ:

- Latency p95 dưới 30 ms trên thiết bị mục tiêu.
- Model file dưới 15 MB.
- Peak memory dưới 200 MB.
- Macro-F1 validation không thấp hơn ngưỡng nghiệp vụ.
- Throughput tối thiểu khi xử lý batch 1 hoặc batch nhiều ảnh.

Các con số trên chỉ minh họa cách viết yêu cầu; dự án thực cần xác định theo thiết bị và ứng dụng.

### 11.2. Lập candidate set

Có thể bắt đầu với:

- MobileNetV2 hoặc MobileNetV3-Small cho thiết bị giới hạn.
- MobileNetV3-Large khi có thêm compute.
- EfficientNet-B0/B1 cho baseline hiệu quả.
- EfficientNet-B2 trở lên khi có ngân sách resolution/compute lớn hơn.
- EfficientNetV2 khi runtime và quy trình huấn luyện phù hợp với các block mới.

Đây là tập ứng viên ban đầu, không phải thứ hạng chất lượng. Nếu dùng model pretrained, ghi rõ weights source và preprocessing tương ứng.

### 11.3. Chọn theo Pareto frontier

Một model bị model khác chi phối nếu model kia vừa:

- Có metric chất lượng cao hơn hoặc bằng;
- Có latency thấp hơn hoặc bằng;
- Có kích thước và memory không lớn hơn;
- Và ít nhất một tiêu chí tốt hơn rõ rệt.

Tập các model không bị model khác chi phối tạo thành **Pareto frontier**. Nhóm triển khai chọn một điểm trên frontier theo ưu tiên thực tế: chất lượng, latency, memory, energy hoặc chi phí.

## 12. Transfer learning và fine-tuning

Với dữ liệu có nhãn hạn chế, pretrained model thường là điểm bắt đầu tốt. Quy trình phổ biến:

1. Tải backbone pretrained.
2. Thay classifier head theo số lớp của bài toán.
3. Freeze backbone ở giai đoạn đầu, huấn luyện head.
4. Unfreeze một phần hoặc toàn bộ backbone.
5. Fine-tune với learning rate nhỏ hơn cho backbone.
6. Chọn checkpoint theo validation metric.
7. Đánh giá test sau khi khóa cấu hình.

### 12.1. Khi nào freeze backbone?

Freeze có thể hữu ích khi:

- Dataset nhỏ;
- Domain gần với pretraining;
- Cần baseline nhanh;
- Compute hạn chế.

Nhưng nếu ảnh triển khai khác nhiều so với ImageNet (ảnh nhiệt, ảnh công nghiệp, ảnh y tế, ảnh dưới nước), fine-tune có thể cần thiết để thích nghi biểu diễn.

### 12.2. Differential learning rates

Có thể dùng learning rate khác nhau:

\[
\eta_{\mathrm{head}}>\eta_{\mathrm{backbone}}.
\]

Head mới thường cần học nhanh hơn; backbone pretrained cần cập nhật thận trọng để tránh phá vỡ biểu diễn hữu ích. Đây là heuristic, cần validation để lựa chọn.

### 12.3. BatchNorm trong fine-tuning

MobileNet/EfficientNet có thể chứa BatchNorm. Khi batch nhỏ, running statistics có thể không ổn định. Một số quy trình freeze BN statistics hoặc giữ BN ở eval trong khi train phần còn lại. Cần ghi rõ:

- Freeze toàn bộ layer hay chỉ running statistics;
- Affine weight/bias của BN có được học không;
- model.train()/eval() được gọi thế nào;
- Validation và inference dùng trạng thái nào.

Không mặc định freeze backbone đồng nghĩa với freeze mọi hành vi của BatchNorm nếu code chuyển mode không được kiểm soát.

## 13. PyTorch: dùng MobileNetV3 và EfficientNet-B0 pretrained

Ví dụ dùng torchvision. Tên enum và preprocessing có thể thay đổi giữa phiên bản; nên kiểm tra phiên bản torchvision và weights tương ứng.

### 13.1. MobileNetV3-Large

~~~python
import torch
from torch import nn
from torchvision.models import (
    mobilenet_v3_large,
    MobileNet_V3_Large_Weights,
)

weights = MobileNet_V3_Large_Weights.DEFAULT
model = mobilenet_v3_large(weights=weights)

num_classes = 5
in_features = model.classifier[-1].in_features
model.classifier[-1] = nn.Linear(in_features, num_classes)

# Preprocessing đúng với weights pretrained:
preprocess = weights.transforms()

images = torch.randn(2, 3, 224, 224)
logits = model(images)
print(logits.shape)  # (2, 5)
~~~

Tensor ngẫu nhiên trong ví dụ chỉ minh họa shape; dữ liệu thật cần đi qua transform của weights và DataLoader.

### 13.2. EfficientNet-B0

~~~python
import torch
from torch import nn
from torchvision.models import (
    efficientnet_b0,
    EfficientNet_B0_Weights,
)

weights = EfficientNet_B0_Weights.DEFAULT
model = efficientnet_b0(weights=weights)

num_classes = 5
in_features = model.classifier[-1].in_features
model.classifier[-1] = nn.Linear(in_features, num_classes)

preprocess = weights.transforms()

images = torch.randn(2, 3, 224, 224)
logits = model(images)
print(logits.shape)  # (2, 5)
~~~

### 13.3. Freeze backbone và huấn luyện head

~~~python
for parameter in model.features.parameters():
    parameter.requires_grad = False

optimizer = torch.optim.AdamW(
    model.classifier.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

criterion = nn.CrossEntropyLoss()

model.train()
for images, labels in train_loader:
    images = images.to(device)
    labels = labels.to(device)

    optimizer.zero_grad(set_to_none=True)
    logits = model(images)
    loss = criterion(logits, labels)
    loss.backward()
    optimizer.step()
~~~

Khi model.train() được gọi, BatchNorm trong backbone vẫn có thể cập nhật running statistics dù parameters đã freeze. Nếu chủ đích muốn giữ cả statistics, cần quản lý chế độ train/eval của các layer BN một cách rõ ràng sau mỗi lần chuyển mode.

### 13.4. Fine-tune backbone với learning rate thấp hơn

~~~python
for parameter in model.features.parameters():
    parameter.requires_grad = True

optimizer = torch.optim.AdamW(
    [
        {"params": model.features.parameters(), "lr": 1e-5},
        {"params": model.classifier.parameters(), "lr": 1e-4},
    ],
    weight_decay=1e-4,
)
~~~

Đây là cấu hình minh họa. Chọn learning rate, scheduler, augmentation, batch size và epoch theo validation. Không dùng test để điều chỉnh các tham số này.

## 14. TensorFlow/Keras: MobileNetV2 và EfficientNetB0

TensorFlow/Keras cung cấp các model application pretrained. Phải dùng preprocessing phù hợp với từng model.

### 14.1. MobileNetV2

~~~python
import tensorflow as tf

num_classes = 5

base = tf.keras.applications.MobileNetV2(
    input_shape=(224, 224, 3),
    include_top=False,
    weights="imagenet",
)
base.trainable = False

inputs = tf.keras.Input(shape=(224, 224, 3))
x = tf.keras.applications.mobilenet_v2.preprocess_input(inputs)
x = base(x, training=False)
x = tf.keras.layers.GlobalAveragePooling2D()(x)
x = tf.keras.layers.Dropout(0.2)(x)
outputs = tf.keras.layers.Dense(num_classes)(x)

model = tf.keras.Model(inputs, outputs)
model.compile(
    optimizer=tf.keras.optimizers.Adam(1e-3),
    loss=tf.keras.losses.SparseCategoricalCrossentropy(
        from_logits=True
    ),
    metrics=["accuracy"],
)
~~~

MobileNetV2 preprocess_input thường chuyển pixel về miền \([-1,1]\). Nếu dùng pipeline đã chuẩn hóa theo cách khác, không áp preprocessing lần thứ hai.

### 14.2. EfficientNetB0

~~~python
import tensorflow as tf

num_classes = 5

base = tf.keras.applications.EfficientNetB0(
    include_top=False,
    weights="imagenet",
    input_shape=(224, 224, 3),
)
base.trainable = False

inputs = tf.keras.Input(shape=(224, 224, 3))
# EfficientNet Keras có lớp rescaling/normalization trong model
# ở các phiên bản hiện hành; đầu vào thường ở miền pixel 0..255.
x = base(inputs, training=False)
x = tf.keras.layers.GlobalAveragePooling2D()(x)
x = tf.keras.layers.Dropout(0.2)(x)
outputs = tf.keras.layers.Dense(num_classes)(x)

model = tf.keras.Model(inputs, outputs)
model.compile(
    optimizer=tf.keras.optimizers.Adam(1e-3),
    loss=tf.keras.losses.SparseCategoricalCrossentropy(
        from_logits=True
    ),
    metrics=["accuracy"],
)
~~~

Với EfficientNet Keras, preprocessing có thể đã được tích hợp trong model; API preprocess_input ở nhiều phiên bản là phép identity. Hãy kiểm tra documentation và model config của phiên bản đang dùng. **Không áp MobileNetV2 preprocess_input [-1,1] lên EfficientNet nếu model đã kỳ vọng pixel 0..255 và có Rescaling nội bộ.**

### 14.3. Fine-tune

~~~python
base.trainable = True

# Có thể giữ một số layer đầu đóng băng nếu dataset nhỏ.
for layer in base.layers[:100]:
    layer.trainable = False

model.compile(
    optimizer=tf.keras.optimizers.Adam(1e-5),
    loss=tf.keras.losses.SparseCategoricalCrossentropy(
        from_logits=True
    ),
    metrics=["accuracy"],
)
~~~

Sau khi thay đổi trainable flags, cần compile lại model để cấu hình trainable được áp dụng trong quá trình fit. Khi fine-tune với batch nhỏ, chú ý BatchNorm; lời gọi base(..., training=False) trong head model giúp giữ hành vi inference của base trong ví dụ, nhưng lựa chọn chính xác tùy chiến lược BN.

## 15. Đo latency, throughput và memory đúng cách

### 15.1. FLOPs không phải latency

Latency chịu ảnh hưởng bởi:

- Phần cứng CPU/GPU/NPU và phiên bản driver;
- Kernel implementation và compiler;
- Memory bandwidth và cache;
- Layout NCHW/NHWC;
- Batch size;
- Precision FP32/FP16/BF16/INT8;
- Runtime PyTorch, TensorRT, Core ML, TFLite hoặc ONNX Runtime;
- Chi phí preprocessing, data transfer và post-processing.

Một model ít FLOPs hơn vẫn có thể chậm hơn nếu các phép toán không được tối ưu tốt hoặc tạo nhiều kernel launch nhỏ.

### 15.2. Benchmark trên thiết bị mục tiêu

Cần đo riêng:

1. Model-only latency: chỉ forward.
2. End-to-end latency: preprocessing, transfer, inference, post-processing.
3. Throughput: ảnh/giây theo batch size thực tế.
4. Peak memory: weights, activation và runtime workspace.
5. Model artifact size: file weights sau khi export/quantize.
6. Energy: nếu thiết bị và công cụ đo hỗ trợ.

Với ứng dụng tương tác, p95 latency có thể quan trọng hơn mean vì người dùng cảm nhận các trường hợp chậm. Với xử lý batch ngoại tuyến, throughput có thể là ưu tiên.

### 15.3. Ví dụ benchmark PyTorch CUDA

~~~python
import time
import torch

model.eval().cuda()
x = torch.randn(1, 3, 224, 224, device="cuda")

# Warm-up để runtime khởi tạo kernel và cache.
with torch.inference_mode():
    for _ in range(30):
        _ = model(x)

torch.cuda.synchronize()
torch.cuda.reset_peak_memory_stats()

times_ms = []
with torch.inference_mode():
    for _ in range(200):
        start = time.perf_counter()
        _ = model(x)
        torch.cuda.synchronize()
        end = time.perf_counter()
        times_ms.append((end - start) * 1000)

times_ms.sort()
p50 = times_ms[len(times_ms) // 2]
p95 = times_ms[int(0.95 * (len(times_ms) - 1))]
peak_mb = torch.cuda.max_memory_allocated() / (1024 ** 2)

print("p50 latency (ms):", p50)
print("p95 latency (ms):", p95)
print("peak allocated memory (MiB):", peak_mb)
~~~

Đây là benchmark tối giản. Đồng bộ CUDA trong mỗi lượt giúp đo thời gian hoàn tất forward nhưng làm thay đổi overhead đo; với benchmark production cần cân nhắc CUDA events, số lượt lặp lớn hơn, nhiều process isolation và profiler. Phải ghi rõ có tính preprocessing và transfer hay không. Không so sánh kết quả GPU benchmark với CPU benchmark mà bỏ qua phần cứng.

## 16. Quantization, pruning và knowledge distillation

Sau khi chọn kiến trúc, có thể tối ưu thêm cho triển khai.

### 16.1. Quantization

Quantization giảm độ chính xác biểu diễn trọng số/activation, ví dụ từ FP32 sang FP16 hoặc INT8.

Lợi ích có thể gồm:

- Giảm kích thước model;
- Giảm băng thông bộ nhớ;
- Tăng tốc trên phần cứng có hỗ trợ;
- Giảm năng lượng.

Các lựa chọn thường gặp:

- **Post-training quantization (PTQ):** chuyển đổi sau khi huấn luyện, thường dùng calibration data.
- **Quantization-aware training (QAT):** mô phỏng hiệu ứng quantization trong quá trình train để mô hình thích nghi.

Không phải mọi depthwise/SE/activation đều được hỗ trợ tối ưu như nhau trong mọi runtime. Sau quantization cần đánh giá lại metric, latency, memory và lỗi theo nhóm dữ liệu.

### 16.2. Pruning

Pruning loại bỏ một phần trọng số hoặc cấu trúc:

- Unstructured pruning: đặt một số trọng số về 0.
- Structured/channel pruning: loại channel, filter hoặc block.

Unstructured sparsity chỉ giúp tăng tốc nếu runtime/hardware có hỗ trợ sparse kernel hiệu quả. Structured pruning thường dễ tạo tensor nhỏ hơn nhưng có thể cần fine-tune lại và kiểm tra tương thích shape.

### 16.3. Knowledge distillation

Dùng một teacher model mạnh để hướng dẫn student model nhỏ hơn. Với logits teacher \(z_t\), student \(z_s\), nhiệt độ \(T\):

\[
p_t=\operatorname{softmax}(z_t/T),
\qquad
p_s=\operatorname{softmax}(z_s/T).
\]

Một objective thường dùng:

\[
L=(1-\lambda)L_{\mathrm{hard}}
+\lambda T^2D_{\mathrm{KL}}(p_t\|p_s).
\]

Trong đó \(L_{\mathrm{hard}}\) học từ nhãn thật và KL term khớp phân phối mềm của teacher. Distillation có thể giúp MobileNet/student giữ chất lượng tốt hơn, nhưng cần kiểm tra teacher có phù hợp domain và teacher outputs có được tạo từ dữ liệu hợp lệ hay không.

### 16.4. Thứ tự tối ưu hợp lý

Một quy trình có thể là:

1. Chọn baseline kiến trúc và preprocessing.
2. Đo accuracy, latency, memory ở FP32.
3. Thử input resolution và variant phù hợp.
4. Fine-tune hoặc distill.
5. Thử quantization.
6. Chỉ thử pruning khi runtime có khả năng khai thác sparsity.
7. Benchmark lại toàn pipeline trên thiết bị đích.

Mỗi bước phải lưu cấu hình và kết quả riêng để biết cải thiện đến từ thay đổi nào.

## 17. Thiết kế benchmark công bằng

Khi so sánh MobileNetV3 và EfficientNet-B0, không nên chỉ chạy hai model với cấu hình mặc định rồi kết luận tổng quát.

Cần kiểm soát:

- Cùng dataset version và split;
- Cùng label mapping;
- Cùng preprocessing theo từng pretrained weights;
- Cùng protocol augmentation hoặc nêu rõ khác biệt;
- Cùng ngân sách tuning và số seed;
- Cùng tiêu chí chọn checkpoint;
- Cùng thiết bị, runtime, precision và batch size khi đo latency;
- Cùng warm-up, số lần lặp và cách tổng hợp p50/p95;
- Cùng định nghĩa model size và memory;
- Test chỉ dùng sau khi đã khóa model và threshold.

Nếu mỗi model có input resolution khuyến nghị khác nhau, nên báo hai loại so sánh:

1. **Native configuration:** mỗi model dùng resolution chuẩn của variant.
2. **Matched resolution:** cả hai dùng cùng resolution, nếu kiến trúc/runtime hỗ trợ.

Cách thứ nhất so sánh gói model được khuyến nghị; cách thứ hai cô lập một phần ảnh hưởng độ phân giải. Cả hai có thể hữu ích, nhưng phải mô tả đúng câu hỏi.

### 17.1. Bảng benchmark mẫu

| Model | Resolution | Params | MACs | p50 latency | p95 latency | Peak memory | Primary metric |
|---|---:|---:|---:|---:|---:|---:|---:|
| MobileNetV2 | 224 | Đo | Đo | Đo | Đo | Đo | Đo |
| MobileNetV3-Small | 224 | Đo | Đo | Đo | Đo | Đo | Đo |
| MobileNetV3-Large | 224 | Đo | Đo | Đo | Đo | Đo | Đo |
| EfficientNet-B0 | 224 | Đo | Đo | Đo | Đo | Đo | Đo |
| EfficientNet-B1 | 240 | Đo | Đo | Đo | Đo | Đo | Đo |

Không điền số liệu ước đoán vào bảng benchmark. Nếu dùng thông số từ paper/model card, ghi rõ nguồn và protocol của nguồn; không trình bày chúng như kết quả đo trên thiết bị của dự án.

## 18. Các lỗi thường gặp

1. **Chọn model chỉ theo số tham số:** bỏ qua activation memory, latency và runtime.
2. **Cho rằng depthwise luôn nhanh hơn:** kernel depthwise có thể không được phần cứng tối ưu.
3. **Giảm resolution quá mạnh:** vật thể nhỏ hoặc chi tiết bề mặt có thể biến mất.
4. **Giảm width mà không fine-tune:** năng lực biểu diễn thay đổi, metric có thể giảm.
5. **So sánh MobileNet và EfficientNet bằng preprocessing khác nhau:** kết quả không còn công bằng.
6. **Áp sai preprocessing pretrained:** ví dụ dùng [-1,1] cho model đang kỳ vọng pixel 0..255.
7. **Quên BatchNorm khi freeze backbone:** running statistics có thể vẫn thay đổi trong train mode.
8. **Dùng model.eval() để đo nhưng bỏ preprocessing:** latency end-to-end bị đánh giá thiếu.
9. **Đo GPU mà không synchronize hoặc warm-up:** số latency không phản ánh thời gian thực.
10. **So sánh batch size khác nhau:** latency batch 1 và throughput batch lớn trả lời hai câu hỏi khác nhau.
11. **Nhầm MACs với FLOPs:** cần nêu quy ước đếm.
12. **Quantize mà không calibration/đánh giá lại:** accuracy có thể giảm ở một số lớp hoặc nhóm.
13. **Prune unstructured rồi kỳ vọng model tự chạy nhanh:** runtime có thể vẫn xử lý tensor dense.
14. **Chọn checkpoint theo test:** tạo leakage.
15. **Báo một lần đo latency:** thiếu độ biến thiên và ảnh hưởng tải hệ thống.
16. **Dùng một kết luận cho mọi thiết bị:** runtime, chip và compiler có thể đảo thứ hạng model.

## 19. Bài tập thực hành

### Bài 1 — Tính chi phí separable convolution

Một lớp có \(M=24\) input channels, \(N=48\) output channels, kernel \(3\times3\), output map \(32\times32\).

1. Tính MACs convolution chuẩn.
2. Tính MACs depthwise.
3. Tính MACs pointwise.
4. Tính tỷ lệ separable/standard và phần trăm giảm MACs.

### Bài 2 — Width và resolution multiplier

Một MobileNetV1 baseline có chi phí pointwise convolution chi phối. Bạn giảm width multiplier từ 1 xuống 0,75 và resolution từ 224 xuống 160.

1. Tính \(\alpha^2\rho^2\), với \(\rho=160/224\).
2. Ước lượng tỷ lệ MACs pointwise còn lại so với baseline.
3. Nêu hai lý do kết quả đo thực tế có thể khác ước lượng.

### Bài 3 — Inverted residual

Một block MobileNetV2 có \(C_{in}=32\), expansion factor \(t=6\), \(C_{out}=24\), kernel depthwise \(3\times3\), output map sau depthwise là \(28\times28\). Giả sử expansion map cũng \(28\times28\).

1. Số channel sau expansion là bao nhiêu?
2. Viết ba phép convolution trong block.
3. Có residual connection trực tiếp không nếu stride=1? Vì sao?

### Bài 4 — Compound scaling

Giả sử \(\alpha=1{,}2\), \(\beta=1{,}1\), \(\gamma=1{,}1\).

1. Tính \(\alpha\beta^2\gamma^2\).
2. Giá trị gần 2 có ý nghĩa gì trong quy tắc compound scaling?
3. Vì sao model thực tế không nhất thiết có đúng gấp đôi MACs sau mỗi bước phi?

### Bài 5 — Chọn model cho thiết bị

Một ứng dụng camera cần p95 latency dưới 25 ms, peak memory dưới 150 MiB và macro-F1 ít nhất 0,90. Ba model có kết quả giả định:

| Model | p95 | Memory | Macro-F1 |
|---|---:|---:|---:|
| A | 18 ms | 120 MiB | 0,885 |
| B | 23 ms | 145 MiB | 0,912 |
| C | 28 ms | 110 MiB | 0,925 |

1. Model nào thỏa tất cả ràng buộc?
2. Vì sao model C không được chọn dù F1 cao nhất?
3. Nếu model B sau INT8 đạt 19 ms, 90 MiB, F1=0,904, cần kiểm tra gì trước triển khai?

### Bài 6 — Preprocessing pretrained

Một pipeline dùng MobileNetV2 pretrained và EfficientNetB0 pretrained trong Keras.

1. Vì sao không thể áp cùng một preprocessing một cách máy móc?
2. MobileNetV2 application thường dùng miền pixel nào sau preprocess_input?
3. EfficientNet Keras ở nhiều phiên bản xử lý rescaling như thế nào?
4. Cần lưu thông tin gì để inference tái tạo đúng preprocessing?

### Bài 7 — Benchmark latency

Một nhóm đo model A 100 lượt ngay sau khi khởi động runtime, còn model B được warm-up 50 lượt rồi đo 500 lượt. Có thể so sánh p50 latency trực tiếp không? Hãy đề xuất protocol đo công bằng gồm warm-up, synchronization, batch size, runtime và thống kê.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**

Convolution chuẩn:

\[
32\cdot32\cdot24\cdot48\cdot9
=10.616.832\ \text{MACs}.
\]

Depthwise:

\[
32\cdot32\cdot24\cdot9
=221.184.
\]

Pointwise:

\[
32\cdot32\cdot24\cdot48
=1.179.648.
\]

Tổng separable \(=1.400.832\) MACs. Tỷ lệ:

\[
1.400.832/10.616.832\approx0{,}1319.
\]

Phần trăm giảm khoảng \(86{,}81\%\).

**Bài 2.** \(\rho=160/224\approx0{,}7143\). Tỷ lệ xấp xỉ:

\[
0{,}75^2\cdot0{,}7143^2\approx0{,}287.
\]

Pointwise MACs còn khoảng 28,7% baseline theo mô hình xấp xỉ. Thực tế khác do rounding channel, stem/head, các tầng depthwise, padding/shape và overhead runtime.

**Bài 3.** Expansion channels \(=32\cdot6=192\). Block gồm expansion 1×1 (32→192), depthwise 3×3 trên 192 channel, projection 1×1 (192→24). Không có residual trực tiếp vì \(C_{in}=32\) khác \(C_{out}=24\), nên shape không khớp dù stride=1.

**Bài 4.**

\[
1{,}2\cdot1{,}1^2\cdot1{,}1^2
=1{,}2\cdot1{,}21\cdot1{,}21
\approx1{,}7569.
\]

Giá trị gần 2 thể hiện ngân sách compute dự kiến tăng xấp xỉ gấp đôi khi tăng phi một đơn vị theo quy tắc. Model thực tế có rounding channel, số block nguyên, các stage khác nhau và overhead không được mô hình hóa trong xấp xỉ.

**Bài 5.** Chỉ model B thỏa cả ba ràng buộc: p95 23 ms, memory 145 MiB và macro-F1 0,912. C vi phạm latency. Với B INT8 cần kiểm tra accuracy theo từng lớp/nhóm, calibration, runtime có kernel INT8 thật, p95 trên thiết bị đích, memory end-to-end, preprocessing và độ ổn định.

**Bài 6.** Pretrained weights được huấn luyện với quy trình input khác nhau. MobileNetV2 preprocess_input thường đưa pixel về [-1,1]. EfficientNet Keras ở nhiều phiên bản có rescaling/normalization tích hợp và nhận pixel 0..255. Cần lưu model/version, input color order, range, resize/crop, interpolation, normalization và label mapping.

**Bài 7.** Không thể so sánh công bằng vì số warm-up, số lượt đo và trạng thái runtime khác nhau. Dùng cùng thiết bị/runtime/precision/batch, warm-up cố định, đồng bộ GPU trước và sau mỗi vùng đo hoặc dùng CUDA events, chạy đủ số lần, ghi p50/p95/throughput và memory, lặp lại trong điều kiện tải hệ thống tương tự. Nếu đo end-to-end, tính cả preprocessing và transfer cho cả hai model.

</details>

## 20. Checklist thiết kế và triển khai

Trước khi chọn kiến trúc:

- [ ] Xác định nhiệm vụ, metric chính và dữ liệu mục tiêu.
- [ ] Ghi ngân sách latency, memory, model size, throughput và energy nếu cần.
- [ ] Chọn candidate MobileNet/EfficientNet phù hợp với runtime.
- [ ] Ghi input resolution và preprocessing theo pretrained weights.
- [ ] Xác định chiến lược transfer learning, freeze và fine-tune.

Khi huấn luyện:

- [ ] Dùng split train/validation/test phù hợp, tránh leakage theo người dùng/đối tượng/chuỗi.
- [ ] Chọn checkpoint theo validation metric.
- [ ] Ghi optimizer, learning rate, batch size, precision và seed.
- [ ] Theo dõi metric theo lớp/nhóm, không chỉ accuracy tổng.
- [ ] Kiểm tra BatchNorm và trạng thái train/eval khi freeze backbone.

Khi tối ưu và triển khai:

- [ ] Đo baseline FP32 trên thiết bị/runtime đích.
- [ ] Đo p50/p95 latency, throughput và peak memory sau warm-up.
- [ ] Thử resolution/width variant có kiểm soát.
- [ ] Đánh giá lại sau distillation, quantization hoặc pruning.
- [ ] Kiểm tra export, preprocessing, output mapping và post-processing.
- [ ] Đánh giá test sau khi khóa model và toàn bộ pipeline.
- [ ] Lưu model artifact, config, code revision và benchmark protocol.

MobileNet và EfficientNet cung cấp hai cách tiếp cận quan trọng để thiết kế CNN gọn nhẹ: **giảm chi phí phép tích chập và tái tổ chức luồng channel** ở MobileNet; **mở rộng cân bằng depth, width và resolution** ở EfficientNet. Hiệu quả cuối cùng không được quyết định bởi tên kiến trúc hay FLOPs riêng lẻ. Nó phải được chứng minh bằng metric trên dữ liệu mục tiêu và phép đo latency, bộ nhớ, throughput trên đúng phần cứng triển khai trong **AI_DEEP_LEARNING**.

