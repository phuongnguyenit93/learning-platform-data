# Đếm tham số, ước lượng FLOPs và chi phí lưu activation

## 1. Vì sao phải tính cả ba loại chi phí?

Một mạng truyền thẳng (*feedforward neural network*) có thể đạt độ chính xác tốt nhưng vẫn không phù hợp để triển khai nếu quá chậm, tiêu thụ quá nhiều bộ nhớ hoặc mất quá lâu để huấn luyện. Trong module **AI_DEEP_LEARNING**, việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị cần đi kèm khả năng **định lượng và so sánh chi phí thực nghiệm** của các kiến trúc.

Ba câu hỏi khác nhau phải được trả lời:

1. **Mô hình lưu bao nhiêu tham số?** Đây là số phần tử học được trong các tensor trọng số, bias và các tham số khác. Nó ảnh hưởng đến dung lượng mô hình, bộ nhớ tham số và trạng thái tối ưu.
2. **Một lượt tính toán cần bao nhiêu phép toán?** Số MACs hoặc FLOPs phản ánh khối lượng công việc số học theo một quy ước cụ thể, nhưng không trực tiếp cho biết thời gian chạy.
3. **Trong forward và backward phải giữ bao nhiêu activation?** Bộ nhớ cho đầu vào, đầu ra trung gian và các tensor cần thiết để tính gradient phụ thuộc mạnh vào batch size, kích thước biểu diễn, dtype và cách triển khai.

Những đại lượng này có liên hệ nhưng **không thay thế nhau**. Một mô hình ít tham số vẫn có thể cần nhiều phép toán nếu cùng trọng số được áp dụng lặp lại trên nhiều vị trí; một mô hình nhỏ vẫn có thể hết bộ nhớ GPU nếu lưu activation của chuỗi hoặc ảnh rất lớn.

| Đại lượng | Ký hiệu thường gặp | Đơn vị báo cáo | Phụ thuộc batch size? |
| --- | --- | --- | --- |
| Số tham số | \(P\) | Tham số, triệu tham số (M) | Không |
| Số phép nhân–cộng | MACs | MAC, MMAC, GMAC | Có nếu báo cáo theo batch |
| Số phép toán dấu phẩy động | FLOPs | FLOP, MFLOP, GFLOP | Có nếu báo cáo theo batch |
| Tốc độ phần cứng | FLOP/s | GFLOP/s, TFLOP/s | Phụ thuộc bài toán và thiết bị |
| Bộ nhớ tham số/gradient/optimizer | \(M_{\mathrm{state}}\) | Byte, MiB, GiB | Thường ít phụ thuộc batch |
| Bộ nhớ activation | \(M_{\mathrm{act}}\) | Byte, MiB, GiB | Thường tăng theo batch |

**Quy ước của bài:** một phép nhân và một phép cộng được tính là **hai FLOPs** khi ước lượng chi phí số học của lớp tuyến tính. Một phép *multiply–accumulate* (MAC) tương ứng xấp xỉ hai FLOPs. Phải ghi rõ quy ước này khi so sánh với tài liệu hoặc công cụ khác; một số nguồn gọi MAC là một “operation”.

## 2. Đếm tham số của lớp tuyến tính

### 2.1. Công thức của `Linear` / `Dense`

Xét một lớp đầy đủ kết nối nhận vector \(x\in\mathbb{R}^{d_{\mathrm{in}}}\) và tạo vector \(y\in\mathbb{R}^{d_{\mathrm{out}}}\):

\[
y=Wx+b,
\quad
W\in\mathbb{R}^{d_{\mathrm{out}}\times d_{\mathrm{in}}},
\quad
b\in\mathbb{R}^{d_{\mathrm{out}}}.
\]

Mỗi đầu ra sử dụng một trọng số cho từng đầu vào. Vì vậy:

\[
\boxed{
P_{\mathrm{Linear}}
=d_{\mathrm{in}}d_{\mathrm{out}}+
\begin{cases}
d_{\mathrm{out}},&\text{nếu có bias},\\
0,&\text{nếu không có bias}.
\end{cases}}
\]

Ví dụ `nn.Linear(128, 256, bias=True)` có:

\[
128\times256+256
=32\,768+256
=\boxed{33\,024\text{ tham số}}.
\]

Trọng số `weight` có shape `[256,128]`; bias có shape `[256]`. Kích thước batch **không xuất hiện** trong công thức đếm tham số: lớp vẫn dùng cùng ma trận cho mọi mẫu trong batch.

Nếu không dùng bias, số tham số chỉ còn \(d_{\mathrm{in}}d_{\mathrm{out}}\). Bias thường ít đáng kể so với ma trận khi \(d_{\mathrm{in}}\) lớn, nhưng vẫn cần tính nếu muốn báo cáo chính xác.

### 2.2. Mạng truyền thẳng nhiều tầng

Một MLP gồm các tầng tuyến tính với độ rộng:

\[
d_0\rightarrow d_1\rightarrow\cdots\rightarrow d_L.
\]

Giả sử tầng \(i\) có bias, số tham số toàn mạng là:

\[
\boxed{P_{\mathrm{MLP}}=\sum_{i=1}^{L}
(d_{i-1}d_i+d_i).}
\]

Với MLP \(\mathbf{128\rightarrow256\rightarrow128\rightarrow10}\):

| Tầng | Shape trọng số | Tham số weight | Tham số bias | Tổng tầng |
| --- | --- | ---: | ---: | ---: |
| Linear 1 | \([256,128]\) | 32.768 | 256 | 33.024 |
| Linear 2 | \([128,256]\) | 32.768 | 128 | 32.896 |
| Linear 3 | \([10,128]\) | 1.280 | 10 | 1.290 |
| **Tổng** | | **66.816** | **394** | **67.210** |

Một mô hình PyTorch tương ứng:

```python
from torch import nn

model = nn.Sequential(
    nn.Linear(128, 256),
    nn.ReLU(),
    nn.Linear(256, 128),
    nn.ReLU(),
    nn.Linear(128, 10),
)
```

`ReLU` không có tham số học được. Tuy nhiên, lớp này vẫn thực hiện phép toán và có thể làm phát sinh tensor cần lưu khi huấn luyện.

### 2.3. Những thành phần dễ bị đếm sai

| Thành phần | Có tham số học được? | Cách đếm |
| --- | --- | --- |
| `Linear(m,n)` có bias | Có | \(mn+n\) |
| `Linear(m,n,bias=False)` | Có | \(mn\) |
| ReLU, GELU, sigmoid | Thông thường không | 0 tham số; vẫn tốn tính toán |
| Dropout | Không | 0 tham số; khi train có thể cần mask |
| `BatchNorm1d(n, affine=True)` | Có | \(2n\) cho hệ số scale và bias |
| `LayerNorm(n, elementwise_affine=True)` | Có | Thường \(2n\) với normalized shape `(n,)` |
| Embedding \((V,d)\) | Có | \(Vd\), dù mỗi lượt chỉ tra một phần token |
| Bias/logit có thể học riêng | Có | Đếm theo shape thực của tham số |

Đối với BatchNorm, running mean/running variance thông thường là **buffer** chứ không phải tham số học qua optimizer, nhưng vẫn chiếm bộ nhớ. `LayerNorm` có normalized shape nhiều chiều thì số phần tử tham số scale/bias bằng tích các chiều ấy, không nhất thiết chỉ là \(2n\).

**Đếm tham số duy nhất:** nếu cùng một trọng số được sử dụng ở hai nơi (*weight tying*), nó chỉ là **một** tập tham số lưu trữ, dù có thể được dùng trong tính toán nhiều lần. Ngược lại, hai lớp có cùng shape nhưng có trọng số riêng thì phải cộng cả hai. Khi đóng băng một tầng bằng `requires_grad=False`, **tổng tham số của mô hình không giảm**; chỉ số tham số cần gradient giảm.

## 3. Ước lượng MACs và FLOPs cho forward

### 3.1. Một lớp Dense cần bao nhiêu phép toán?

Với đầu vào một batch:

\[
X\in\mathbb{R}^{B\times d_{\mathrm{in}}},
\qquad
Y=XW^\top+b\in\mathbb{R}^{B\times d_{\mathrm{out}}},
\]

trong đó \(B\) là batch size. Mỗi phần tử đầu ra cần tổng hợp \(d_{\mathrm{in}}\) tích. Vì có \(B\,d_{\mathrm{out}}\) phần tử đầu ra:

\[
\boxed{\mathrm{MACs}_{\mathrm{Linear,forward}}
=B\,d_{\mathrm{in}}d_{\mathrm{out}}}
\]

và theo quy ước hai FLOPs cho một MAC:

\[
\boxed{\mathrm{FLOPs}_{\mathrm{Linear,forward}}
\approx2B\,d_{\mathrm{in}}d_{\mathrm{out}}.}
\]

Một phép nhân hai số và cộng tích vào tổng là một MAC. Nếu đếm chính xác các phép nhân và phép cộng vô hướng khi có bias, mỗi phần tử đầu ra có \(d_{\mathrm{in}}\) phép nhân, \(d_{\mathrm{in}}-1\) phép cộng để cộng các tích và thêm một phép cộng bias: tổng \(2d_{\mathrm{in}}\) phép toán. Với lớp không có bias, tổng theo cách đếm đó là \(2d_{\mathrm{in}}-1\) phép toán trên mỗi phần tử đầu ra. Các tài liệu thường dùng **ước lượng** \(2B\,d_{\mathrm{in}}d_{\mathrm{out}}\) để nhất quán, bỏ qua các chi tiết nhỏ về bias hoặc hàm kích hoạt.

Ví dụ `Linear(128,256)` với \(B=64\):

\[
\mathrm{MACs}=64\times128\times256
=2\,097\,152,
\]

\[
\mathrm{FLOPs}\approx2\times2\,097\,152
=4\,194\,304\approx4{,}19\ \mathrm{MFLOPs}.
\]

Khi tăng \(B\) từ 64 lên 128, **số tham số không đổi**, nhưng tổng MACs/FLOPs cho batch tăng gấp đôi. FLOPs **trên một mẫu** vẫn như cũ nếu shape và kiến trúc không đổi.

### 3.2. MLP nhiều tầng

Với các kích thước \(d_0,\dots,d_L\):

\[
\boxed{\mathrm{MACs}_{\mathrm{MLP,forward}}
=B\sum_{i=1}^{L}d_{i-1}d_i}
\]

và:

\[
\boxed{\mathrm{FLOPs}_{\mathrm{MLP,forward}}
\approx 2B\sum_{i=1}^{L}d_{i-1}d_i.}
\]

Áp dụng cho mạng \(128\rightarrow256\rightarrow128\rightarrow10\), \(B=64\):

| Tầng | MACs trên một mẫu | MACs trên batch 64 | FLOPs trên batch 64 (xấp xỉ) |
| --- | ---: | ---: | ---: |
| 128 → 256 | 32.768 | 2.097.152 | 4.194.304 |
| 256 → 128 | 32.768 | 2.097.152 | 4.194.304 |
| 128 → 10 | 1.280 | 81.920 | 163.840 |
| **Tổng tuyến tính** | **66.816** | **4.276.224** | **8.552.448** |

Theo đó, một forward với batch 64 cần khoảng **8,55 MFLOPs** cho các phép nhân ma trận. Các phép ReLU, loss, phép sao chép và chuẩn bị dữ liệu **chưa được cộng vào**. Nếu so sánh những mô hình có các toán tử phi tuyến rất khác nhau, phải tính hoặc đo thêm những toán tử đó.

### 3.3. FLOPs khác FLOP/s và thời gian chạy

- **FLOP:** một phép toán dấu phẩy động.
- **FLOPs:** cách gọi thông dụng cho *số lượng phép toán*, ví dụ 8,55 triệu phép cho một forward.
- **FLOP/s:** tốc độ thực thi phép toán mỗi giây, ví dụ một phần cứng có mức thông lượng lý thuyết tính bằng TFLOP/s.
- **Latency:** thời gian thực để xử lý một đầu vào hoặc một batch, bao gồm các chi phí liên quan.
- **Throughput:** số mẫu/token xử lý trên một đơn vị thời gian, thường tính bằng mẫu/s hoặc token/s.

Nếu một phép tính gồm \(F\) FLOPs và thiết bị thực sự duy trì thông lượng \(R\) FLOP/s cho đúng phép toán ấy, thời gian tính toán lý tưởng xấp xỉ \(F/R\). Đây **không phải dự đoán thời gian chạy đáng tin** nếu chưa xét truyền dữ liệu, cấp phát bộ nhớ, lập lịch kernel, mức song song, hỗ trợ dtype, kích thước batch và mức sử dụng phần cứng.

Mô hình ít FLOPs có thể chậm hơn do nhiều kernel nhỏ, truy cập bộ nhớ không thuận lợi hoặc các phép toán ít được tối ưu. Ngược lại, một lớp ma trận lớn có thể tận dụng GPU hiệu quả hơn dù FLOPs cao.

### 3.4. Forward và backward không cùng chi phí

Với một lớp tuyến tính, ta có ba tích ma trận chính khi huấn luyện:

\[
\begin{aligned}
Y &= XW^\top,\\
\frac{\partial L}{\partial W} &=
\left(\frac{\partial L}{\partial Y}\right)^\top X,\\
\frac{\partial L}{\partial X} &=
\frac{\partial L}{\partial Y}W.
\end{aligned}
\]

Mỗi phép nhân ma trận có chi phí gần \(2B\,d_{\mathrm{in}}d_{\mathrm{out}}\) FLOPs (với shape thông thường). Vì vậy:

\[
\boxed{\mathrm{FLOPs}_{\mathrm{train,Linear}}
\approx 3\times\mathrm{FLOPs}_{\mathrm{forward,Linear}}}
\]

**chỉ là ước lượng** cho trường hợp cần tính cả gradient của trọng số lẫn gradient của đầu vào. Với lớp đầu tiên nhận dữ liệu không yêu cầu gradient, phép \(\partial L/\partial X\) có thể không cần thực hiện. Các hàm kích hoạt, chuẩn hóa, loss, thuật toán optimizer, gradient clipping và checkpointing cũng thay đổi tổng chi phí.

Không nên ghi “3×” như một định luật chính xác cho mọi kiến trúc. Thời gian huấn luyện thực tế còn bao gồm chuẩn bị batch, truyền CPU–GPU, đồng bộ, cập nhật tham số và overhead của framework.

## 4. Ước lượng bộ nhớ activation

### 4.1. Activation là gì?

*Activation* là tensor trung gian sinh ra khi mạng xử lý dữ liệu. Ví dụ:

\[
\underbrace{X}_{[B,d_0]}
\longrightarrow
\underbrace{Z_1=XW_1^\top+b_1}_{[B,d_1]}
\longrightarrow
\underbrace{A_1=\mathrm{ReLU}(Z_1)}_{[B,d_1]}
\longrightarrow\cdots
\]

Ở **inference**, mô hình có thể giải phóng nhiều tensor trung gian ngay khi chúng không còn cần thiết. Ở **training**, autograd phải giữ một số tensor để tính gradient, chẳng hạn đầu vào của Linear, kết quả/đầu vào cần thiết cho activation, mask của dropout hoặc các tensor dùng bởi hàm loss.

Nếu một tensor chứa \(N\) phần tử, mỗi phần tử chiếm \(s\) byte:

\[
\boxed{M_{\mathrm{tensor}}=N\times s\text{ byte}.}
\]

Một tensor có shape \([B,d]\) dùng `float32` chiếm:

\[
M=4Bd\text{ byte}.
\]

Ví dụ tensor \([64,256]\) ở `float32` có \(64\times256=16\,384\) phần tử, chiếm \(65\,536\) byte = **64 KiB**.

| Kiểu dữ liệu | Dung lượng thông thường mỗi phần tử | Ghi chú |
| --- | ---: | --- |
| float64 | 8 byte | Độ chính xác cao, tốn bộ nhớ |
| float32 | 4 byte | Phổ biến cho tham số và tính toán |
| float16 / bfloat16 | 2 byte | Có thể tiết kiệm bộ nhớ tensor được lưu ở kiểu này |
| int64 | 8 byte | Thường gặp với chỉ số lớp, token, cạnh |
| int32 | 4 byte | Phù hợp một số phép chỉ số/cấu hình |
| bool / uint8 | Thường 1 byte trong tensor thông thường | Không quy đổi thành một bit nếu chưa có cơ chế đóng gói |

**1 KiB = 1.024 byte, 1 MiB = 1.048.576 byte;** còn KB/MB trong hệ thập phân dựa trên 1.000. Một phép ước lượng cần nêu rõ đơn vị để tránh hiểu khác nhau.

### 4.2. Bảng activation của MLP ví dụ

Xét \(128\rightarrow256\rightarrow128\rightarrow10\), \(B=64\), mọi tensor bên dưới dùng `float32`.

| Tensor được quan sát trong forward | Shape | Số phần tử | Bộ nhớ |
| --- | --- | ---: | ---: |
| Đầu vào \(X\) | \([64,128]\) | 8.192 | 32 KiB |
| Activation sau ReLU 1 \(A_1\) | \([64,256]\) | 16.384 | 64 KiB |
| Activation sau ReLU 2 \(A_2\) | \([64,128]\) | 8.192 | 32 KiB |
| Logits cuối \(Z_3\) | \([64,10]\) | 640 | 2,5 KiB |
| **Tổng dung lượng bốn tensor nếu cùng tồn tại** | | **33.408** | **130,5 KiB** |

**130,5 KiB không phải số đo đỉnh VRAM của quá trình huấn luyện.** Đây chỉ là tổng các tensor được liệt kê, với giả định chúng đồng thời chiếm các vùng nhớ riêng. Autograd có thể lưu thêm các pre-activation, output, mặt nạ hoặc metadata; một số tensor có thể chia sẻ storage hoặc được giải phóng sớm. Bộ cấp phát, kernel và thư viện toán học cũng có thể cần vùng nhớ tạm.

Một cách ước lượng ban đầu cho MLP không có chia sẻ bộ nhớ phức tạp là:

\[
\boxed{M_{\mathrm{activation,rough}}
\sim s\,B\sum_{i=0}^{L}d_i.}
\]

Đây là **ước lượng quy mô**, không phải công thức chính xác cho bộ nhớ mà autograd giữ. Để lập kế hoạch bộ nhớ huấn luyện cần xét rõ tensor nào được lưu cho backward, mức độ chồng lấp vòng đời tensor và hoạt động allocator.

### 4.3. Activation và tham số mở rộng khác nhau

| Thay đổi | Số tham số | FLOPs mỗi batch | Activation thường cần |
| --- | --- | --- | --- |
| Tăng batch \(B\) gấp đôi | Không đổi | Khoảng gấp đôi | Thường khoảng gấp đôi |
| Tăng độ rộng của một hidden layer | Tăng tùy lớp kề | Tăng tùy phép nhân kề | Tăng theo số chiều activation |
| Thêm một tầng hidden mới | Tăng | Tăng | Có thêm tensor trung gian |
| Giảm dtype activation từ 4 xuống 2 byte | Không đổi số tham số | MACs thường không đổi | Có thể giảm khoảng một nửa cho tensor được lưu ở dtype đó |
| Freeze một số lớp | Tổng tham số không đổi | Forward gần như không đổi | Có thể giảm một phần bộ nhớ/backward khi không cần gradient |

Việc freeze **chỉ một vài tham số** không bảo đảm giảm activation tương ứng: nếu gradient vẫn phải truyền qua lớp để tối ưu các tầng đứng trước, autograd còn có thể phải lưu thông tin cho backward. Phải xem đồ thị tính toán thực tế.

### 4.4. Inference, training, residual và dropout

Ở inference, khi dùng `torch.inference_mode()`, mạng thường không lưu các tensor phục vụ backward. Vì vậy **bộ nhớ activation tại đỉnh của inference thường thấp hơn training**, dù vẫn phải giữ những tensor cần cho nhánh song song, residual hoặc đầu ra cuối.

Trong mạng có residual `y = F(x) + x`, \(x\) phải tồn tại đến phép cộng residual. Các nhánh song song có thể khiến nhiều tensor cùng sống tại một thời điểm. Với dropout lúc train, framework có thể cần lưu mask hoặc thông tin tương đương để backward. LayerNorm và các activation phức tạp có thể có vùng lưu trữ riêng. Do đó, cộng kích thước các output theo tên lớp là cách **nhìn quy mô**, còn đo đỉnh bộ nhớ cần công cụ quan sát trên hệ thống chạy thật.

## 5. Bài toán mẫu xuyên suốt: đếm cả mô hình, phép toán và bộ nhớ

Giả sử thiết kế bộ phân loại có:

- Input: 128 đặc trưng.
- Hidden 1: 256 nút, ReLU.
- Hidden 2: 128 nút, ReLU.
- Output: 10 logits.
- Batch size: 64.
- Tham số, gradient và activation minh họa ở `float32` (4 byte/phần tử).

### 5.1. Tham số

\[
\begin{aligned}
P_1 &=128\cdot256+256=33\,024,\\
P_2 &=256\cdot128+128=32\,896,\\
P_3 &=128\cdot10+10=1\,290,\\
\boxed{P_{\mathrm{total}}}&=67\,210.
\end{aligned}
\]

Riêng tham số float32 chiếm:

\[
M_{\mathrm{weights}}
=67\,210\times4
=268\,840\ \text{byte}
\approx262{,}54\ \text{KiB}.
\]

### 5.2. FLOPs cho forward

\[
\begin{aligned}
\mathrm{MACs}
&=64(128\cdot256+256\cdot128+128\cdot10)\\
&=64(66\,816)=4\,276\,224,\\
\mathrm{FLOPs}
&\approx2\times4\,276\,224\\
&=\boxed{8\,552\,448\approx8{,}55\ \mathrm{MFLOPs}}.
\end{aligned}
\]

Con số này **chỉ tính phép nhân ma trận** theo quy ước của bài. Loss và các chi phí khác cần được bổ sung khi đo toàn bộ bước train.

### 5.3. Activation và optimizer

Tổng kích thước bốn tensor đầu vào, hai hidden activation và logits là **130,5 KiB** nếu cùng được giữ ở float32. Ngoài ra, nếu mọi tham số đều cần gradient, tensor gradient có tổng kích thước xấp xỉ **262,54 KiB**.

Với Adam/AdamW, mỗi tham số float32 thường có hai trạng thái optimizer float32 là momen bậc một \(m\) và momen bậc hai \(v\); vì vậy một ước lượng **phần bộ nhớ phụ thuộc tham số** là:

\[
\begin{aligned}
M_{\mathrm{param+grad+Adam}}
&\approx P\times(4+4+4+4)\\
&=67\,210\times16\\
&=\boxed{1\,075\,360\ \text{byte}\approx1{,}026\ \text{MiB}}.
\end{aligned}
\]

Con số này chưa bao gồm activation được giữ cho backward, workspace, overhead của framework, bộ nhớ do các phép cập nhật optimizer tạm thời tạo ra, bộ nhớ dữ liệu và CUDA context. Với một số optimizer hoặc chế độ precision khác, bố cục trạng thái cũng khác.

**Cần phân biệt:** 130,5 KiB là tổng của một số tensor đầu ra/đầu vào, còn 1,026 MiB là ước lượng tham số + gradient + trạng thái AdamW. Cộng hai số này **không tạo ra số đo VRAM chính xác**. Nó chỉ cung cấp một mốc tối thiểu/khởi đầu để nhận ra thành phần chi phí nào đáng chú ý.

## 6. Bộ nhớ training: gradient, optimizer và trạng thái mô hình

### 6.1. Thành phần bộ nhớ chính

Một ước lượng tổng quát:

\[
\boxed{
M_{\mathrm{peak}}
\approx M_{\mathrm{parameters}}
+M_{\mathrm{gradients}}
+M_{\mathrm{optimizer}}
+M_{\mathrm{saved\ activations}}
+M_{\mathrm{workspace}}
+M_{\mathrm{other}}.
}
\]

Các thành phần có thể **không tồn tại đồng thời**, và vùng nhớ có thể được tái sử dụng. Vì vậy biểu thức trên mô tả nguồn chi phí, không phải phép cộng chính xác cho mọi thời điểm. Cách đo đỉnh thực tế phải căn cứ vào runtime.

Giả sử mỗi tham số và trạng thái đều lưu float32 và mọi tham số đều được cập nhật:

| Cấu hình | Tham số | Gradient | Trạng thái optimizer | Tổng gần đúng trên mỗi tham số |
| --- | ---: | ---: | ---: | ---: |
| Inference chỉ lưu weights | 4 B | 0 | 0 | 4 B |
| Training với SGD không momentum | 4 B | 4 B | 0 | 8 B |
| Training với SGD + momentum | 4 B | 4 B | 4 B | 12 B |
| Training với Adam/AdamW | 4 B | 4 B | 8 B | 16 B |

**Các số này là mô hình ước lượng** chứ không phải cam kết từ framework. Trạng thái optimizer có thể chưa cấp phát trước lần `step()` đầu tiên; một số phương pháp dùng `float16`/`bfloat16`, bản sao master float32, optimizer 8-bit hoặc tham số được phân mảnh. Một số triển khai optimizer tạo tensor tạm hoặc sử dụng cơ chế cập nhật khác nên peak memory có thể lớn hơn.

Ví dụ với **100 triệu tham số** và AdamW float32:

\[
100\,000\,000\times16
=1{,}6\times10^9\ \text{byte}
\approx1{,}49\ \text{GiB}
\]

chỉ cho bốn nhóm weights, gradient, hai momen. Bộ nhớ activation có thể vượt đáng kể con số này nếu batch, chiều dài chuỗi hoặc độ phân giải cao.

### 6.2. Mixed precision không đồng nghĩa chia đôi mọi bộ nhớ

Nếu dùng `float16` hoặc `bfloat16`, nhiều activation có thể được lưu 2 byte/phần tử thay vì 4. Tuy nhiên:

- Trọng số có thể vẫn được lưu ở float32.
- Một số phép toán giữ accumulation hoặc trạng thái nội bộ ở độ chính xác cao hơn.
- Adam thường duy trì momen ở float32 trong nhiều cấu hình.
- Loss scaling có thể cần cho float16; tính ổn định số khác giữa float16 và bfloat16.
- Một số buffer/mask/index sử dụng dtype không đổi.

Do đó, khi so sánh fp32 và AMP, cần đo riêng **peak allocated memory**, thời gian chạy và chất lượng học; không nhân tất cả chi phí với hệ số 0,5 một cách máy móc.

### 6.3. Gradient accumulation và activation checkpointing

**Gradient accumulation** chia batch hiệu dụng thành nhiều *microbatch*, tính gradient lần lượt rồi cộng dồn trước một bước optimizer. Nếu batch hiệu dụng \(B_{\mathrm{eff}}=128\) được chia thành 4 microbatch kích thước 32, bộ nhớ activation mỗi lượt thường gần trường hợp batch 32 hơn batch 128, trong khi gradient và trạng thái optimizer vẫn phải tồn tại. Lưu ý xử lý reduction của loss nhất quán và các lớp phụ thuộc thống kê minibatch như BatchNorm có thể tạo khác biệt.

**Activation checkpointing** không lưu một số tensor trung gian trong forward mà tính lại chúng trong backward. Điều này có thể giảm bộ nhớ activation với **đổi lại chi phí tính toán lớn hơn**. Hiệu quả phụ thuộc vị trí checkpoint, đồ thị tính toán, seed/ngẫu nhiên và hành vi của các toán tử.

Ngoài ra có thể giảm chiều rộng, chiều sâu, batch, độ dài chuỗi, độ phân giải, thay optimizer, hoặc dùng cơ chế phân phối trạng thái trên nhiều GPU. Mỗi phương án cần đối chiếu cả **chất lượng dự đoán, FLOPs, peak memory, latency và throughput**.

## 7. Kiểm tra bằng PyTorch

### 7.1. Đếm tham số và byte thực của tensor

Đoạn mã sau chỉ dùng CPU, vì vậy không yêu cầu máy có GPU. Nó tạo chính xác mạng ở ví dụ xuyên suốt:

```python
import torch
from torch import nn

model = nn.Sequential(
    nn.Linear(128, 256),
    nn.ReLU(),
    nn.Linear(256, 128),
    nn.ReLU(),
    nn.Linear(128, 10),
)

params = list(model.parameters())
param_count = sum(p.numel() for p in params)
trainable_count = sum(p.numel() for p in params if p.requires_grad)
param_bytes = sum(p.numel() * p.element_size() for p in params)
buffer_bytes = sum(b.numel() * b.element_size() for b in model.buffers())

print("parameters:", param_count)
print("trainable:", trainable_count)
print("parameter bytes:", param_bytes)
print("buffer bytes:", buffer_bytes)

assert param_count == 67_210
assert trainable_count == 67_210
assert param_bytes == 268_840
assert buffer_bytes == 0  # MLP này không có buffer.
```

`numel()` đếm số phần tử của tensor; `element_size()` trả số byte mỗi phần tử. Cách này hữu ích hơn việc mặc định mọi mô hình dùng float32, nhất là khi một số tham số có dtype khác. Đối với các tham số được **chia sẻ storage** hoặc các tensor được truy cập bằng nhiều đường dẫn, cần tránh đếm trùng: `model.parameters()` thông thường duyệt những đối tượng tham số duy nhất, nhưng một phép kiểm toán bộ nhớ thực vẫn phải xét storage và các bản sao có thể tồn tại ở nơi khác.

### 7.2. Tính toán MACs/FLOPs bằng công thức

```python
batch_size = 64
layer_dims = [(128, 256), (256, 128), (128, 10)]

macs_per_sample = sum(d_in * d_out for d_in, d_out in layer_dims)
macs_per_batch = batch_size * macs_per_sample
flops_per_batch = 2 * macs_per_batch

print("MACs per sample:", macs_per_sample)  # 66816
print("MACs per batch:", macs_per_batch)    # 4276224
print("FLOPs per batch:", flops_per_batch)  # 8552448

assert macs_per_sample == 66_816
assert macs_per_batch == 4_276_224
assert flops_per_batch == 8_552_448
```

Đoạn mã đếm **phép nhân ma trận Linear** từ các kích thước do người dùng cung cấp, không phải công cụ phân tích toàn bộ graph tự động. Nếu thêm layer, phân nhánh, chia sẻ trọng số, normalization hoặc phép toán ngoài Linear thì phải cập nhật biểu thức. Một công cụ profiling khác có thể dùng quy ước MAC/FLOP khác nên số báo cáo chưa chắc giống hệt.

### 7.3. Tính dung lượng các tensor nhìn thấy trong forward

```python
import torch

B = 64
activation_shapes = {
    "input": (B, 128),
    "hidden_1": (B, 256),
    "hidden_2": (B, 128),
    "logits": (B, 10),
}

bytes_per_value = torch.tensor(0.0, dtype=torch.float32).element_size()
activation_bytes = {
    name: torch.Size(shape).numel() * bytes_per_value
    for name, shape in activation_shapes.items()
}

for name, size in activation_bytes.items():
    print(f"{name:10s}: {size / 1024:.1f} KiB")

print("Sum of listed tensors:", sum(activation_bytes.values()) / 1024, "KiB")
assert sum(activation_bytes.values()) == 133_632
```

Đây là phép **ước lượng theo shape**. Nó không ghi nhận những gì autograd thực sự giữ trong suốt backward và không đo peak memory.

### 7.4. Dùng `torch.profiler` để quan sát toán tử

Khi cần kiểm tra thực nghiệm, PyTorch profiler có thể hiển thị thời gian, một số thống kê bộ nhớ và FLOPs của những toán tử được hỗ trợ. Ví dụ bên dưới dùng chính `model` được tạo ở mục 7.1:

```python
import torch
from torch.profiler import ProfilerActivity, profile

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device).eval()
x = torch.randn(64, 128, device=device)

activities = [ProfilerActivity.CPU]
if device.type == "cuda":
    activities.append(ProfilerActivity.CUDA)

with profile(
    activities=activities,
    record_shapes=True,
    profile_memory=True,
    with_flops=True,
) as prof:
    with torch.inference_mode():
        output = model(x)

print(prof.key_averages().table(sort_by="self_cpu_time_total", row_limit=10))
```

`with_flops=True` **không đếm đầy đủ mọi loại toán tử**; phạm vi hỗ trợ thay đổi theo phiên bản/backend và có thể chỉ bao gồm một số phép nhân ma trận/tích chập. Profiler cũng có overhead. Vì vậy nên phân biệt **FLOPs ước lượng bằng lý thuyết**, FLOPs do profiler ghi nhận, và **thời gian đo trên phần cứng**.

### 7.5. Đo đỉnh bộ nhớ GPU khi huấn luyện

Đoạn sau **chỉ chạy khi CUDA khả dụng** và minh họa peak memory được bộ cấp phát CUDA của PyTorch theo dõi. Nó không đo toàn bộ bộ nhớ mà hệ điều hành/driver sử dụng:

```python
import torch
import torch.nn.functional as F
from torch import nn

if torch.cuda.is_available():
    device = torch.device("cuda")
    model = nn.Sequential(
        nn.Linear(128, 256), nn.ReLU(),
        nn.Linear(256, 128), nn.ReLU(),
        nn.Linear(128, 10),
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    x = torch.randn(64, 128, device=device)
    targets = torch.randint(0, 10, (64,), device=device)

    # Warm-up để khởi tạo optimizer state trước khoảng đo.
    optimizer.zero_grad(set_to_none=True)
    loss = F.cross_entropy(model(x), targets)
    loss.backward()
    optimizer.step()
    torch.cuda.synchronize()

    optimizer.zero_grad(set_to_none=True)
    torch.cuda.reset_peak_memory_stats(device)
    before = torch.cuda.memory_allocated(device)

    loss = F.cross_entropy(model(x), targets)
    loss.backward()
    optimizer.step()
    torch.cuda.synchronize()

    peak = torch.cuda.max_memory_allocated(device)
    reserved = torch.cuda.memory_reserved(device)
    print("Allocated before:", before, "bytes")
    print("Peak allocated:", peak, "bytes")
    print("Peak minus baseline:", peak - before, "bytes")
    print("Reserved at end:", reserved, "bytes")
else:
    print("Không có CUDA: dùng công thức/shape để ước lượng bộ nhớ.")
```

Giá trị `max_memory_allocated()` là **đỉnh bộ nhớ tensor được allocator PyTorch quản lý**, không tự động trừ bộ nhớ mô hình/optimizer đã có trước thời điểm reset. `memory_reserved()` có thể lớn hơn `memory_allocated()` vì caching allocator giữ vùng nhớ dự trữ. Hiệu số `peak - before` chỉ cho biết mức tăng so với baseline ở thời điểm đo, **không phải toàn bộ bộ nhớ cần để chạy mô hình từ trạng thái rỗng**.

Để so sánh các kiến trúc, cần giữ nhất quán GPU, phiên bản PyTorch/CUDA, batch size, dtype, warm-up, trạng thái optimizer và thời điểm reset thống kê. Với một benchmark nghiêm túc, đo lặp lại, xác định rõ có tính quá trình cấp phát/copy dữ liệu hay không, và tránh chạy workload GPU khác cùng lúc.

## 8. So sánh chi phí khi thay đổi kiến trúc

### 8.1. Độ rộng và độ sâu

Với một hidden layer:

\[
d_{\mathrm{in}}\rightarrow h\rightarrow d_{\mathrm{out}},
\]

số tham số có bias là:

\[
P=d_{\mathrm{in}}h+h+hd_{\mathrm{out}}+d_{\mathrm{out}}.
\]

Nếu tăng \(h\) lên gấp đôi trong khi đầu vào/đầu ra không đổi, phần chi phí phụ thuộc \(h\) gần **gấp đôi**. Nhưng khi có nhiều lớp hidden nối nhau cùng độ rộng \(h\), những ma trận \(h\times h\) đóng góp \(\mathcal{O}(h^2)\). Tăng đồng thời chiều rộng của **hai phía** một ma trận gấp đôi làm số trọng số và MACs của ma trận đó **gấp bốn**.

Với nhiều tầng \([d,h,h,\ldots,h,k]\), mỗi tầng hidden \(h\rightarrow h\) mới thường thêm khoảng \(h^2\) tham số và \(2Bh^2\) FLOPs forward, đồng thời tạo thêm activation cỡ \(Bh\) phần tử cần xem xét.

Tăng độ sâu giúp mạng có thêm tầng biến đổi nhưng kéo dài đường truyền gradient và tăng chi phí activation. Không thể kết luận mô hình sâu hay rộng “tốt hơn” chỉ từ số tham số hoặc FLOPs; cần đánh giá chất lượng, latency và peak memory theo đúng tác vụ.

### 8.2. MLP dùng nhiều token hoặc nhiều vị trí

Một mô hình có thể áp dụng cùng MLP cho **mỗi token** trong văn bản/âm thanh, mỗi patch ảnh, hoặc mỗi nút đồ thị. Nếu có \(T\) vị trí trên mỗi mẫu, hai lớp Feed-Forward Network thường có dạng:

\[
d\rightarrow d_{\mathrm{ff}}\rightarrow d.
\]

Với bias:

\[
P_{\mathrm{FFN}}
=d\,d_{\mathrm{ff}}+d_{\mathrm{ff}}
+d_{\mathrm{ff}}d+d.
\]

Nếu có batch \(B\) và \(T\) vị trí, bỏ qua activation phi tuyến:

\[
\begin{aligned}
\mathrm{MACs}_{\mathrm{FFN}}
&=BT(2d\,d_{\mathrm{ff}}),\\
\mathrm{FLOPs}_{\mathrm{FFN}}
&\approx4BT\,d\,d_{\mathrm{ff}}.
\end{aligned}
\]

**Tham số FFN không tăng theo \(B\) hoặc \(T\)** vì trọng số được tái sử dụng; FLOPs và activation lại thường tăng theo \(BT\). Chẳng hạn, một FFN trong Transformer dùng chung trọng số cho hàng trăm token có thể cần nhiều FLOPs dù số tham số của FFN không thay đổi.

Một tensor trung gian sau lớp mở rộng có shape \([B,T,d_{\mathrm{ff}}]\), chiếm khoảng:

\[
M=BTd_{\mathrm{ff}}s.
\]

Nếu \(B=16\), \(T=512\), \(d_{\mathrm{ff}}=2048\), dtype float16 (2 byte/phần tử), riêng **một** tensor như vậy có:

\[
16\cdot512\cdot2048\cdot2
=33\,554\,432\text{ byte}
=32\text{ MiB}.
\]

Con số trên không bao gồm attention, residual, layer norm, mask, gradient và các bản sao khác. Đây là một lý do nhiều mô hình chuỗi tốn bộ nhớ activation dù đã dùng mixed precision.

### 8.3. Tham số không nói hết FLOPs: đối chiếu với convolution

Xét tích chập thông thường \(\mathrm{Conv2d}\) có \(C_{\mathrm{in}}\) kênh vào, \(C_{\mathrm{out}}\) kênh ra, kernel \(k_h\times k_w\), groups \(g\) và bias:

\[
P_{\mathrm{conv}}=
C_{\mathrm{out}}\left(\frac{C_{\mathrm{in}}}{g}\right)k_hk_w+C_{\mathrm{out}}.
\]

Với output có kích thước \(B\times C_{\mathrm{out}}\times H_{\mathrm{out}}\times W_{\mathrm{out}}\):

\[
\mathrm{MACs}_{\mathrm{conv}}
=BH_{\mathrm{out}}W_{\mathrm{out}}C_{\mathrm{out}}
\left(\frac{C_{\mathrm{in}}}{g}\right)k_hk_w.
\]

Ví dụ Conv2d \(3\rightarrow16\), kernel \(3\times3\), bias, groups=1 có **448 tham số**. Với input \([8,3,32,32]\) và padding bảo toàn output \(32\times32\), layer này cần **3.538.944 MACs** hay khoảng **7,08 MFLOPs**. Một lớp rất ít tham số vẫn cần tính toán đáng kể do mỗi kernel được sử dụng tại nhiều vị trí ảnh.

Quy tắc tương tự xuất hiện với mạng xử lý chuỗi, mạng đồ thị và các toán tử dùng chung trọng số: phải tách **khối lượng tham số lưu trữ** khỏi **số lần sử dụng tham số trên dữ liệu**.

## 9. Kết nối với năm loại dữ liệu học sâu

| Loại dữ liệu | Nơi thường dùng mạng truyền thẳng | Tham số chi phối | Điểm khiến FLOPs/activation lớn |
| --- | --- | --- | --- |
| Ảnh | Classification head, MLP-Mixer, FFN trên patch | Số đặc trưng đầu vào, số hidden, số lớp | Số patch/độ phân giải và batch lớn |
| Âm thanh | Phân loại đoạn, FFN theo frame | Chiều embedding và hidden | Thời lượng âm thanh, số frame mỗi giây |
| Văn bản | Feed-forward block trong Transformer, token classifier | Hidden dimension, FFN expansion ratio | Độ dài chuỗi, số token/batch |
| Chuỗi thời gian | MLP dự báo, xử lý các cửa sổ/biến | Cửa sổ đầu vào, số biến, hidden | Cửa sổ dài, số bước dự báo, nhiều biến |
| Đồ thị | MLP trên đặc trưng nút/cạnh, update function của GNN | Chiều đặc trưng, hidden, số lớp | Số nút/cạnh được lấy mẫu, batch graph |

Ví dụ dự báo từ chuỗi thời gian: nếu nối phẳng \([T,F]\) thành vector \(TF\) rồi đưa qua Linear \((TF)\rightarrow h\), tầng đầu có \(TFh+h\) tham số. Tăng chiều dài cửa sổ \(T\) làm **số tham số tầng đầu tăng**. Ngược lại, nếu áp dụng cùng Linear \(F\rightarrow h\) cho từng thời điểm, số tham số không tăng theo \(T\), nhưng FLOPs và activation tăng theo số bước thời gian.

Với ảnh, việc nối phẳng ảnh \(224\times224\times3\) rồi nối thẳng với hidden 1024 tạo khoảng \(154\) triệu trọng số chỉ ở tầng đầu; dùng encoder phù hợp cấu trúc không gian thường hợp lý hơn. Đó là một ví dụ cho thấy **cách biểu diễn đầu vào** quyết định chi phí của mạng truyền thẳng.

Với đồ thị, một MLP dùng chung trên mọi nút có số tham số cố định theo chiều đặc trưng, nhưng chi phí thực thi phụ thuộc số nút trong batch. Tổng chi phí của GNN còn có thêm message passing, lấy mẫu lân cận và đọc/ghi cấu trúc cạnh, nên không thể suy ra từ số tham số của riêng MLP.

## 10. Một quy trình đo và báo cáo công bằng

Khi so sánh hai kiến trúc hoặc phương pháp tối ưu, nên ghi cùng một tập điều kiện:

| Khía cạnh | Cần báo cáo |
| --- | --- |
| Input | Shape, batch size, chiều dài chuỗi, độ phân giải, số nút/cạnh |
| Parameter count | Tổng và trainable; có tính bias, embedding, norm không; có weight sharing không |
| FLOPs/MACs | Số **trên mẫu hay trên batch**, forward hay train, quy ước 1 MAC = 2 FLOPs |
| Activation | Shape, dtype, tensor nào được tính, inference hay training |
| Optimizer/state | SGD/AdamW, dtype của weights/grad/moments, có master weights không |
| Hardware/backend | CPU/GPU, phiên bản thư viện, precision, thiết lập kernel |
| Hiệu năng chạy | Latency, throughput, peak allocated/reserved, warm-up và số lần lặp |
| Chất lượng mô hình | Metric trên validation/test độc lập, seed, độ biến thiên kết quả |

Các bước cơ bản:

1. **Đếm tham số tĩnh** từ shape kiến trúc hoặc `model.parameters()`.
2. **Ước lượng FLOPs** từng lớp theo các toán tử thực sự chạy; ghi rõ phép toán nào bị bỏ qua.
3. **Ước lượng activation** từ shape và dtype, thêm các tensor được lưu cho backward.
4. **Đo trên phần cứng thật** với cùng batch/precision, warm-up, đồng bộ GPU đúng và nhiều lần lặp.
5. **So sánh chất lượng–chi phí**: metric dự đoán, peak memory, latency, throughput và khả năng tái lập.

**Một thay đổi ít FLOPs hơn chỉ thực sự đáng áp dụng khi** nó đáp ứng mục tiêu chất lượng và giảm một chi phí có ý nghĩa trong luồng vận hành. Ví dụ, giảm 10% FLOPs của head nhưng toàn bộ hệ thống tốn phần lớn thời gian ở encoder và truyền dữ liệu có thể tạo cải thiện end-to-end rất nhỏ.

### 10.1. Sai lầm thường gặp

- **Đánh đồng tham số với phép toán:** tham số chia sẻ có thể được sử dụng ở nhiều vị trí.
- **Đổi MACs sang FLOPs không ghi quy ước:** dễ làm số liệu chênh nhau khoảng hai lần.
- **Báo cáo FLOPs per sample cho một mô hình và per batch cho mô hình khác:** so sánh không hợp lệ.
- **Gọi FLOPs là thời gian chạy:** bỏ qua hiệu quả phần cứng, transfer và memory bandwidth.
- **Chỉ tính weight khi ước lượng training VRAM:** bỏ sót gradient, optimizer state và saved activation.
- **Cộng mọi tensor theo output shape rồi khẳng định đó là peak:** không xét vòng đời tensor và allocator.
- **Giả định mixed precision luôn giảm một nửa toàn bộ VRAM:** một số trạng thái vẫn ở float32.
- **Bỏ qua phần backward:** chi phí huấn luyện lớn hơn forward, mức tăng phụ thuộc đồ thị thực tế.
- **Tin hoàn toàn kết quả từ một profiler:** phạm vi hỗ trợ FLOPs và overhead đo khác nhau theo công cụ.
- **Đổi kiến trúc và batch size cùng lúc rồi quy kết thay đổi latency cho kiến trúc:** cần giữ giao thức so sánh nhất quán.

## 11. Bài tập tự kiểm tra

Hãy tự tính trước khi xem đáp án. Tất cả số FLOPs trong bài tập dùng quy ước **1 MAC ≈ 2 FLOPs**, bỏ qua activation phi tuyến, bias và loss khi ước lượng FLOPs.

### Bài 1 — Đếm tham số Dense

Một mạng phân loại có các tầng \(20\rightarrow40\rightarrow3\), mọi Linear đều có bias, giữa hai Linear là ReLU. Hãy tính tổng số tham số học được.

### Bài 2 — FLOPs và batch size

Vẫn với mạng ở bài 1, batch size \(B=32\). Hãy tính MACs và FLOPs cho **một forward của cả batch**. Nếu tăng batch size lên 64 thì số tham số, MACs trên mẫu và FLOPs trên batch thay đổi thế nào?

### Bài 3 — Chi phí lưu activation

Ở bài 1, với \(B=32\) và `float32`, chỉ tính tensor sau hidden layer \([32,40]\) và logits \([32,3]\). Hai tensor này có tổng bao nhiêu byte và KiB? Tại sao kết quả không phải peak memory training?

### Bài 4 — Optimizer state

Giả sử mạng có 100 triệu tham số float32 và tất cả cần gradient. Ước lượng tổng dung lượng cho weights, gradients và hai trạng thái AdamW float32. Chưa tính activation, workspace và overhead.

### Bài 5 — Tăng chiều rộng

Trong MLP \(\,128\rightarrow256\rightarrow128\rightarrow10\,\), nếu thay cả hai hidden layer thành 512 và 256, số trọng số của phép biến đổi *hidden 1 → hidden 2* đổi theo tỷ lệ nào? Số tham số tổng thể có nhất thiết tăng cùng tỷ lệ không?

### Bài 6 — Lặp lại trọng số trên token

Một FFN dạng \(\,d=256\rightarrow d_{\mathrm{ff}}=1024\rightarrow d=256\,\) được áp dụng độc lập cho mỗi token, dùng chung trọng số. Với \(B=8\) và \(T=128\), hãy tính số tham số **có bias**, MACs cho các Linear trong forward trên cả batch và dung lượng một tensor trung gian \([8,128,1024]\) ở float16.

### Bài 7 — Đọc kết quả profiler

Một báo cáo ghi “1 GMAC” và báo cáo khác ghi “2 GFLOPs” cho cùng phép nhân ma trận. Chúng có mâu thuẫn không? Nếu một mô hình có số FLOPs thấp hơn 20% nhưng latency thực tế lại cao hơn, nên điều tra những nguyên nhân nào?

### Đáp án đối chiếu

**Bài 1.**

\[
\begin{aligned}
P_1&=20\cdot40+40=840,\\
P_2&=40\cdot3+3=123,\\
\boxed{P_{\mathrm{total}}}&=963.
\end{aligned}
\]

ReLU có 0 tham số học được.

**Bài 2.** MACs mỗi mẫu \(=20\cdot40+40\cdot3=920\). Với batch 32: \(32\cdot920=29\,440\) MACs, khoảng \(58\,880\) FLOPs. Batch 64 có khoảng \(117\,760\) FLOPs. Tham số vẫn **963**, MACs trên một mẫu vẫn **920**.

**Bài 3.** Hai tensor có \(32\cdot40+32\cdot3=1\,376\) phần tử. Ở float32, tổng \(1\,376\cdot4=5\,504\) byte \(=5{,}375\) KiB. Chưa tính input, tensor cần backward, gradient, optimizer, workspace và bộ nhớ khác.

**Bài 4.** \(100\,000\,000\cdot(4+4+4+4)=1\,600\,000\,000\) byte, xấp xỉ \(1{,}49\) GiB. Đây chỉ là ước lượng phần bộ nhớ phụ thuộc tham số, không phải peak VRAM.

**Bài 5.** Ma trận hidden–hidden ban đầu có \(256\cdot128=32\,768\) trọng số; sau đổi có \(512\cdot256=131\,072\) trọng số, **gấp bốn**. Tầng input→hidden tăng gấp đôi, tầng hidden→output tăng gấp đôi; do đó tổng tham số toàn mạng không nhất thiết gấp bốn.

**Bài 6.**

\[
\begin{aligned}
P&=256\cdot1024+1024+1024\cdot256+256\\
&=\boxed{525\,568},\\
\mathrm{MACs}
&=8\cdot128\cdot(256\cdot1024+1024\cdot256)\\
&=\boxed{536\,870\,912},\\
\mathrm{FLOPs}
&\approx1\,073\,741\,824\approx1{,}074\ \mathrm{GFLOPs}.
\end{aligned}
\]

Tensor \([8,128,1024]\) có \(1\,048\,576\) phần tử, ở float16 chiếm \(2\,097\,152\) byte **= 2 MiB**. Bộ nhớ này chỉ tính một tensor; chưa tính autograd và các phần còn lại của mô hình.

**Bài 7.** Với quy ước 1 MAC ≈ 2 FLOPs, **1 GMAC ≈ 2 GFLOPs** là hai cách đếm tương đương cho cùng phép toán. Nếu latency cao hơn dù FLOPs thấp, cần xem CPU–GPU transfer, nhiều kernel nhỏ, layout và truy cập bộ nhớ, mức song song, dtype, hiệu quả thư viện tính toán, sự đồng bộ, batch size và các toán tử chưa được FLOPs estimator tính vào.

## 12. Checklist trước khi công bố kết quả

Trước khi kết luận một kiến trúc “nhẹ hơn”, “nhanh hơn” hay “ít tốn bộ nhớ hơn”, hãy tự trả lời:

1. **Tôi đã đếm đúng tham số chưa?** Bao gồm bias, norm, embedding và loại trừ phần weight sharing bị đếm trùng.
2. **Tôi đang báo cáo MACs hay FLOPs?** Đã nêu rõ hệ số chuyển đổi, forward/training và per sample/per batch?
3. **Tôi đã xét activation chưa?** Batch, số token/patch/nút, dtype, tensor lưu cho backward và peak measurement có được nêu rõ?
4. **Tôi có tính optimizer và gradient không?** Biết rõ loại optimizer, precision và cách cấp phát trạng thái?
5. **Tôi đã đo trên cùng điều kiện chưa?** Device, seed, batch, shape, dtype, warm-up, đồng bộ, phiên bản thư viện và cách lấy số đo?
6. **Mức cải thiện có giúp nhiệm vụ không?** Chất lượng trên tập đánh giá độc lập, latency thực, throughput và bộ nhớ có đáp ứng yêu cầu sản phẩm?

**Ghi nhớ:** Số tham số cho biết một phần **mô hình phải lưu gì**; FLOPs mô tả **khối lượng phép toán theo quy ước**; activation và optimizer quyết định phần lớn **bộ nhớ cần trong quá trình học**. Chỉ khi kết hợp cả ba với đo đạc trên thiết bị thực và kết quả đánh giá mô hình, ta mới có thể so sánh kiến trúc mạng truyền thẳng và phương pháp tối ưu trên cơ sở thực nghiệm đáng tin cậy.
