# Lựa chọn batch size theo độ nhiễu gradient và giới hạn bộ nhớ

> **Chương:** Tối ưu hóa  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **batch size vật lý**, **batch size hiệu dụng** và tổng số mẫu/token được xử lý trong một bước cập nhật.
2. Dẫn xuất tác động của batch size lên kỳ vọng, phương sai và tỷ số tín hiệu–nhiễu của ước lượng gradient.
3. Giải thích vì sao batch nhỏ thường tạo gradient nhiễu hơn, còn batch lớn có thể tăng hiệu quả phần cứng nhưng không bảo đảm metric tốt hơn.
4. Ước lượng và đo **bộ nhớ đỉnh** khi huấn luyện, nhận biết chi phí của activation, optimizer state, gradient và workspace.
5. Dùng gradient accumulation, mixed precision, activation checkpointing, bucketing hoặc giảm độ dài dữ liệu để điều chỉnh yêu cầu bộ nhớ.
6. Thiết kế thí nghiệm PyTorch so sánh batch size công bằng theo ngân sách dữ liệu, tối ưu, bộ nhớ và thời gian.
7. Đề xuất cấu hình batch size có giải trình cho CNN, mô hình âm thanh/văn bản, chuỗi thời gian và GNN.

## 1. Batch size là gì và vì sao không có một con số tối ưu cho mọi mạng?

Trong huấn luyện mini-batch, mô hình không nhất thiết tính đạo hàm trên toàn bộ \(N\) mẫu trước mỗi cập nhật. Thay vào đó, mỗi bước dùng một nhóm gồm \(B\) mẫu để xấp xỉ gradient của hàm mất mát.

Nếu mỗi mẫu có loss \(\ell_i(\theta)\), mục tiêu trên tập train là:

\[
L(\theta)=\frac{1}{N}\sum_{i=1}^{N}\ell_i(\theta).
\]

Một mini-batch \(\mathcal B_t\) tạo ước lượng:

\[
\hat g_t=\frac{1}{B}\sum_{i\in\mathcal B_t}\nabla_\theta\ell_i(\theta_t),
\qquad
\theta_{t+1}=\theta_t-\eta_t\hat g_t
\]

đối với SGD cơ bản, với learning rate \(\eta_t\). Optimizer như AdamW còn dùng các trạng thái và phép biến đổi gradient khác, nhưng mini-batch vẫn quyết định thông tin được dùng trong mỗi lần cập nhật.

### 1.1. Ba khái niệm về batch không được lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Microbatch / batch vật lý** \(b\) | Số mẫu/token được forward và backward đồng thời trên **mỗi thiết bị** | 16 mẫu trên một GPU |
| **Số lần tích lũy** \(A\) | Số microbatch cộng gradient trước khi gọi optimizer step | 4 |
| **Batch hiệu dụng toàn cục** \(B_{\mathrm{global}}\) | Tổng số mẫu/token góp vào **một lần cập nhật** trên tất cả thiết bị | \(16\times4\times2=128\) mẫu nếu có 2 GPU |

Trong trường hợp đơn giản, mỗi GPU có microbatch bằng nhau, có \(W\) thiết bị đồng bộ và đúng \(A\) lần tích lũy:

\[
\boxed{B_{\mathrm{global}}=b\times A\times W.}
\]

Nếu microbatch cuối nhỏ hơn, số mẫu/token hợp lệ không đều hoặc dữ liệu bị bỏ bằng `drop_last`, công thức nhân đơn giản cần được điều chỉnh bằng **số phần tử đóng góp thực tế**. Với mô hình ngôn ngữ, “batch 8 chuỗi” có thể chứa 800 hoặc 8.000 token hợp lệ tùy độ dài và padding; vì vậy, nhiều hệ thống báo cáo thêm **token hiệu dụng mỗi lần cập nhật**.

Một **epoch** là một lượt đi qua tập train theo quy ước lấy mẫu. Với \(N=10.000\) mẫu, batch hiệu dụng 100 và không bỏ mẫu, một epoch có khoảng 100 optimizer step; với batch 1.000 chỉ khoảng 10 step. Cùng số epoch **không đồng nghĩa** cùng số lần cập nhật.

### 1.2. Ba ràng buộc cạnh tranh

Lựa chọn batch size thường là bài toán thỏa đồng thời:

- **Chất lượng tối ưu:** gradient đủ hữu ích để giảm loss và đạt metric validation/test tốt.
- **Tài nguyên:** batch vật lý phải vừa GPU/CPU RAM cùng dữ liệu và activation.
- **Hiệu quả vận hành:** thông lượng, thời gian hoàn thành một mục tiêu chất lượng, số lần đồng bộ và chi phí điện/toán.

Batch lớn thường khai thác khả năng song song của GPU tốt hơn **cho đến khi đạt điểm bão hòa**, nhưng cũng có thể làm số optimizer step trên một ngân sách epoch giảm, tăng bộ nhớ và thay đổi động lực tối ưu. Batch nhỏ có thêm bước cập nhật nhưng có overhead từng bước và gradient nhiễu hơn. **Không nên quyết định chỉ dựa trên số mẫu/giây hoặc chỉ dựa trên loss cuối train.**

## 2. Nhiễu gradient: nguồn gốc và mô hình toán học

### 2.1. Từ gradient từng mẫu đến gradient trung bình

Ký hiệu \(g_i(\theta)=\nabla_\theta\ell_i(\theta)\). Xem một mẫu \(i\) được rút ngẫu nhiên từ phân phối train; tại một giá trị \(\theta\) cố định, định nghĩa:

\[
\mu=\mathbb E[g_i],\qquad
\Sigma=\operatorname{Cov}(g_i).
\]

Nếu mini-batch gồm \(B\) mẫu **độc lập, cùng phân phối** (lấy mẫu có hoàn lại hoặc xấp xỉ tương ứng), thì:

\[
\mathbb E[\hat g_B]=\mu,\qquad
\operatorname{Cov}(\hat g_B)=\frac{\Sigma}{B}.
\]

Do đó:

\[
\boxed{
\mathbb E\left[\lVert\hat g_B-\mu\rVert_2^2\right]
=\frac{\operatorname{tr}(\Sigma)}{B}.
}
\]

Nghĩa là phương sai của trung bình gradient giảm tỷ lệ **\(1/B\)** và độ lệch chuẩn điển hình giảm tỷ lệ **\(1/\sqrt B\)**. Muốn giảm độ lệch chuẩn còn một nửa, cần tăng batch khoảng bốn lần dưới các giả thiết này.

Đây là mô hình lý thuyết tại **cùng tham số** \(\theta\). Trong huấn luyện thật, \(\theta\) thay đổi sau mỗi bước, mẫu thường được lấy không hoàn lại trong epoch, và gradient của các mẫu có thể có tương quan. Khi đó công thức \(1/B\) chỉ là một điểm xuất phát, không phải định luật chính xác trong mọi pipeline.

### 2.2. Lấy mẫu không hoàn lại có hiệu chỉnh quần thể hữu hạn

Nếu lấy ngẫu nhiên \(B\) mẫu *không hoàn lại* từ một tập hữu hạn \(N\) mẫu, độ biến thiên của gradient trung bình có thêm hệ số hiệu chỉnh:

\[
\operatorname{Cov}(\hat g_B)
=\frac{N-B}{N-1}\frac{\Sigma_N}{B}
\]

khi \(\Sigma_N\) được định nghĩa với mẫu số \(N\) theo phân phối đều trên tập hữu hạn. Nếu dùng hiệp phương sai mẫu với mẫu số \(N-1\), hình thức hệ số cần được viết tương ứng.

Khi \(B=N\), gradient full-batch của **chính tập train ấy** không còn sai số do chọn mini-batch; điều này không có nghĩa loss trên tập train bằng kỳ vọng loss ngoài quần thể hoặc mô hình khái quát tốt.

### 2.3. Ví dụ số cụ thể

Giả sử tại một checkpoint, mỗi mẫu tạo gradient vô hướng ngẫu nhiên có:

\[
\mathbb E[g_i]=2,\qquad \operatorname{Var}(g_i)=64.
\]

Với mini-batch độc lập, độ lệch chuẩn của gradient trung bình là:

\[
\operatorname{Std}(\hat g_B)=\frac8{\sqrt B}.
\]

| Batch \(B\) | Kỳ vọng gradient | Phương sai trung bình | Độ lệch chuẩn |
|---:|---:|---:|---:|
| 1 | 2 | 64 | 8 |
| 4 | 2 | 16 | 4 |
| 16 | 2 | 4 | 2 |
| 64 | 2 | 1 | 1 |
| 256 | 2 | 0,25 | 0,5 |

Bảng là **minh họa toán học giả định**, không phải kết quả đo từ mạng thực. Nó cho thấy tăng \(B\) giúp gradient trung bình ổn định hơn, nhưng chi phí xử lý để tạo một gradient cũng tăng cùng số mẫu.

### 2.4. Khi dữ liệu trong batch có tương quan

Nếu nhiều cửa sổ chuỗi thời gian cùng lấy từ một cảm biến, nhiều ảnh của cùng bệnh nhân hoặc nhiều đoạn âm thanh từ cùng bản ghi, gradient từng mẫu có thể tương quan. Khi đó:

\[
\operatorname{Cov}(\hat g_B)
=\frac1{B^2}\sum_{i=1}^{B}\sum_{j=1}^{B}
\operatorname{Cov}(g_i,g_j).
\]

Các hạng tử \(i\ne j\) không còn bằng 0. Tăng batch bằng cách thêm nhiều bản gần trùng có thể **không** làm giảm nhiễu nhanh như \(1/B\), đồng thời làm biến dạng phân phối huấn luyện.

Bởi vậy, cần lưu ý cách **lấy mẫu theo nhóm**, không chỉ số lượng hàng trong batch. Đôi khi batch chứa ít mẫu nhưng đến từ nhiều nguồn độc lập lại mang thông tin đa dạng hơn batch lớn gồm rất nhiều cửa sổ gần nhau.

## 3. Gradient noise scale và vùng batch có hiệu quả

### 3.1. Tỷ số tín hiệu–nhiễu

Với gradient kỳ vọng \(\mu\) và hiệp phương sai \(\Sigma\), một cách đo tương đối là:

\[
\operatorname{SNR}(B)
=\frac{\lVert\mu\rVert_2}
{\sqrt{\operatorname{tr}(\Sigma)/B}}
=\frac{\sqrt B\,\lVert\mu\rVert_2}
{\sqrt{\operatorname{tr}(\Sigma)}}.
\]

Định nghĩa một *gradient noise scale* dạng tỷ số:

\[
\boxed{
\mathcal G=
\frac{\operatorname{tr}(\Sigma)}
{\lVert\mu\rVert_2^2},
\qquad
\operatorname{SNR}(B)=\sqrt{\frac{B}{\mathcal G}}.
}
\]

Với định nghĩa trên, \(B\) cỡ \(\mathcal G\) cho SNR gần 1 trong mô hình lý tưởng. **Đây là thước đo chẩn đoán/heuristic**, không phải công thức đưa ra batch tối ưu chính xác. Trong tài liệu nghiên cứu có các quy ước noise scale khác nhau; cần ghi rõ định nghĩa và phương pháp ước lượng khi so sánh.

Ở gần điểm dừng, \(\lVert\mu\rVert\) có thể rất nhỏ, khiến tỷ số trên lớn hoặc không ổn định; cần kiểm tra cả độ lớn gradient trung bình và phương sai chứ không chỉ một con số.

### 3.2. Vì sao có hiện tượng lợi ích giảm dần?

Khi batch còn rất nhỏ, giảm nhiễu bằng cách thêm mẫu có thể làm mỗi hướng cập nhật đáng tin hơn. Khi batch đã đủ lớn, các mẫu bổ sung có thể ít thay đổi hướng gradient; chi phí tính toán tăng nhưng chất lượng cập nhật không tăng tương ứng.

Một vùng batch thường được gọi không chính thức là **critical batch size**: khoảng nơi hiệu quả tăng batch bắt đầu giảm mạnh theo một tiêu chuẩn đo xác định. Giá trị này:

- Có thể thay đổi theo giai đoạn huấn luyện, tham số \(\theta\), learning rate và optimizer.
- Phụ thuộc dữ liệu, kiến trúc, loss, sampling và số lượng token/mẫu hiệu lực.
- Không thể suy từ duy nhất dung lượng GPU hoặc số tham số.
- Cần được **ước lượng thực nghiệm**: tốc độ đạt một mức validation loss/metric so với số mẫu xử lý, số step và thời gian.

Vì vậy, không có ngưỡng cố định như “batch 32 luôn giúp khái quát tốt nhất” hoặc “batch 1024 luôn hiệu quả hơn”.

### 3.3. Nhiễu không phải lúc nào cũng xấu

Gradient nhiễu là kết quả của việc lấy mẫu; nó có thể ảnh hưởng quỹ đạo tối ưu, ví dụ giúp thuật toán rời khỏi một số vùng phẳng/kém thuận lợi hoặc tạo regularization ngầm trong những điều kiện nhất định. Tuy nhiên, mức nhiễu quá cao có thể khiến cập nhật dao động, tốc độ hội tụ giảm hoặc khó tối ưu loss.

**Phân biệt cẩn thận:**

- *Nhiễu lấy mẫu gradient:* chênh lệch gradient khi chọn mini-batch khác nhau tại cùng \(\theta\).
- *Nhiễu nhãn/dữ liệu:* nhãn sai, cảm biến sai hoặc quan sát không chính xác.
- *Nhiễu số học:* sai số làm tròn, overflow/underflow trong phép tính float.

Tăng batch có thể giảm thành phần thứ nhất dưới điều kiện thích hợp, nhưng không sửa nhãn sai hoặc phép toán số học bất ổn.

### 3.4. Learning rate có cần tăng theo batch không?

Một heuristic phổ biến cho một số cấu hình SGD là điều chỉnh learning rate khi tăng batch, đôi khi kèm **warmup**. Tuy nhiên, không có quy tắc tỷ lệ tuyến tính nào áp dụng an toàn cho mọi bài toán, đặc biệt với Adam/AdamW, mô hình nhỏ, loss không ổn định hoặc các thiết lập huấn luyện dài.

Khi thay batch size, có ba lựa chọn thí nghiệm rõ ràng:

1. **Giữ learning rate:** đo tác động tổng hợp của batch khi optimizer và các siêu tham số còn lại không đổi.
2. **Tuning learning rate riêng cho từng batch:** so sánh khả năng đạt metric tốt nhất với ngân sách tuning tương đương.
3. **Dùng một quy tắc scaling có giả thuyết:** ghi công thức, warmup, scheduler và kiểm định xem quy tắc có giúp ở miền batch đang xét không.

Không tự động tuyên bố phương án 2 hoặc 3 “công bằng hơn” trong mọi mục tiêu. Nếu nghiên cứu ảnh hưởng thuần của batch dưới cấu hình cố định, phương án 1 có giá trị; nếu chọn cấu hình sản xuất tốt nhất, tuning theo batch thường cần thiết. Quan trọng là **nêu rõ câu hỏi thực nghiệm trước khi chạy**.

## 4. Giới hạn bộ nhớ: điều gì thực sự nằm trên GPU?

Bộ nhớ huấn luyện không chỉ chứa trọng số mạng. Một cách tách chi phí đỉnh:

\[
M_{\mathrm{peak}}
\approx
M_{\mathrm{parameters}}
+M_{\mathrm{gradients}}
+M_{\mathrm{optimizer}}
+M_{\mathrm{activations}}
+M_{\mathrm{temporary}}
+M_{\mathrm{runtime}}.
\]

Các thành phần trên có thể có vòng đời chồng lấn phức tạp, và framework tái sử dụng bộ nhớ; đây là **mô hình khái niệm**, không phải phép cộng chính xác của một bộ cấp phát thực tế.

| Thành phần | Phụ thuộc nhiều vào | Ghi chú |
|---|---|---|
| Trọng số mô hình | Số tham số và dtype lưu trữ | Kể cả tham số không dùng trong batch vẫn có thể cư trú trên thiết bị |
| Gradient tham số | Tham số cần huấn luyện, dtype và cách zero gradient | Xuất hiện khi backward; có thể được tái sử dụng qua các bước |
| Optimizer state | Loại optimizer, dtype, số tham số trainable | Adam/AdamW thường có first/second moments |
| Activation lưu cho backward | **Microbatch vật lý**, chiều dài/độ phân giải, kiến trúc | Thường tăng mạnh khi tăng microbatch |
| Tensor tạm/workspace | Kernel, attention, convolution, sort/scatter, backend | Có thể thay đổi theo shape và phần cứng |
| Runtime, bộ đệm và fragmentation | Framework, driver, memory allocator, process khác | Không nhất thiết thể hiện như bộ nhớ tensor đang dùng |

### 4.1. Ước lượng thô cho optimizer state

Với \(P\) tham số float32 và mỗi tham số 4 byte:

- Trọng số: khoảng \(4P\) byte.
- Gradient: khoảng \(4P\) byte.
- Trạng thái momentum của SGD: thêm khoảng \(4P\) byte nếu dùng momentum.
- Hai moment của Adam/AdamW: thêm khoảng \(8P\) byte.

Vì vậy, trong một cấu hình AdamW toàn float32, **trọng số + gradient + hai moment** có thể xấp xỉ \(16P\) byte, **chưa tính activation, tensor tạm, runtime và các bản sao/đệm bổ sung**.

Nếu \(P=100\) triệu, giá trị thô này tương đương khoảng \(1{,}6\times10^9\) byte, tức khoảng 1,49 GiB theo \(2^{30}\) byte/GiB. Điều đó không có nghĩa GPU 2 GiB đủ để huấn luyện: activation và các thành phần khác có thể lớn hơn đáng kể.

Mixed precision không luôn giảm mọi thành phần cùng tỷ lệ. Một số quy trình giữ bản master weights, gradient hoặc optimizer state ở float32; cấu hình cụ thể tùy framework và cách cài đặt optimizer.

### 4.2. Activation thường liên hệ với microbatch

Trong nhiều mạng, tổng bộ nhớ activation có xu hướng tăng theo microbatch \(b\). Có thể dùng mô hình gần đúng tại một miền shape cố định:

\[
M_{\mathrm{peak}}(b)\approx M_{\mathrm{fixed}}+b\,M_{\mathrm{per\ sample}}.
\]

Tuy nhiên, hệ số này **không phải hằng số phổ quát**. Một số kernel đổi chiến lược theo kích thước input, allocator có thể giữ cache và các lớp attention có chi phí phụ thuộc chiều dài chuỗi \(T\), số head hoặc cách triển khai.

Ví dụ một attention tiêu chuẩn nếu hiện thực hóa ma trận score cho mỗi head có tensor theo kích thước \((b,H,T,T)\), tức kích thước trung gian tỷ lệ \(bHT^2\). Các kernel attention tối ưu về bộ nhớ có thể **tránh lưu ma trận \(T\times T\)** đầy đủ, nên không thể suy bộ nhớ thực tế chỉ từ biểu thức này.

### 4.3. Dung lượng GPU và bộ nhớ cấp phát là hai đại lượng khác nhau

Trong PyTorch CUDA:

- `torch.cuda.memory_allocated()`: bộ nhớ hiện đang được tensor cấp phát sử dụng theo bộ cấp phát của PyTorch.
- `torch.cuda.max_memory_allocated()`: đỉnh cấp phát tensor được theo dõi.
- `torch.cuda.memory_reserved()`: bộ nhớ do caching allocator của PyTorch dự trữ, có thể lớn hơn số tensor đang dùng.

Những số này không nhất thiết gồm toàn bộ bộ nhớ driver, thư viện khác hay tiến trình ngoài PyTorch. Muốn biết GPU còn chỗ để chạy hay không, cần đối chiếu cả bộ nhớ thiết bị khả dụng và dữ liệu thực tế của kernel.

Nếu mô hình lớn sát giới hạn, không nên chỉ chọn batch vừa chạy **một lần** trên batch ngắn nhất. Batch có chuỗi dài, ảnh độ phân giải lớn hoặc đồ thị nhiều cạnh có thể gây OOM ở bước kế tiếp. Cần đo trên các **shape đại diện và trường hợp xấu có khả năng xảy ra**.

### 4.4. Ví dụ dự toán bộ nhớ giả định

Giả sử một GPU có 12 GiB và cấu hình quan sát **giả định** sau:

\[
M_{\mathrm{fixed}}=5\ \mathrm{GiB},\qquad
M_{\mathrm{per\ sample}}\approx0{,}09\ \mathrm{GiB}.
\]

Nếu dành khoảng 1,5 GiB làm khoảng dự phòng theo chính sách của dự án, điều kiện ước lượng là:

\[
5+0{,}09b\leq12-1{,}5=10{,}5
\quad\Longrightarrow\quad b\lesssim61.
\]

Vì vậy có thể **thử** microbatch 32 trước, rồi đo bộ nhớ và thông lượng. Đây không phải cam kết batch 32 an toàn trên mọi shape hoặc thiết bị: mô hình tuyến tính theo \(b\) chỉ là giả định minh họa, còn workspace có thể nhảy bậc và fragment.

Các tỷ lệ dự phòng 10%, 20% hay một lượng GiB cố định đều chỉ là heuristic vận hành. Phải ưu tiên đo thực tế và chừa chỗ cho batch dài, biến động runtime và các tiến trình cùng sử dụng thiết bị.

## 5. Gradient accumulation: khi batch mong muốn lớn hơn batch vừa bộ nhớ

Gradient accumulation chia batch logic \(B\) thành \(A\) microbatch. Ta cộng gradient của từng microbatch mà **chưa cập nhật tham số**, sau đó mới `optimizer.step()`.

Với batch \(B\) gồm \(A\) nhóm có kích thước \(b_a\), mỗi mẫu có loss \(\ell_i\):

\[
L_B=\frac1B\sum_{a=1}^{A}\sum_{i\in \mathcal B_a}\ell_i,
\quad B=\sum_{a=1}^{A}b_a.
\]

Do đạo hàm tuyến tính qua phép cộng:

\[
\nabla_\theta L_B
=\sum_{a=1}^{A}\frac{b_a}{B}
\nabla_\theta\left(
\frac1{b_a}\sum_{i\in \mathcal B_a}\ell_i
\right).
\]

**Điểm quan trọng:** nếu các microbatch không bằng nhau, không được đơn giản chia mỗi mean loss cho \(A\) rồi coi là tương đương với mean loss theo mẫu. Hãy dùng **sum loss trên từng microbatch, sau đó chia cho tổng số mẫu hợp lệ**, hoặc cân theo \(b_a/B\).

### 5.1. Ví dụ kiểm chứng gradient gần tương đương trong PyTorch

Mã sau tạo hai bản model có cùng trọng số, một bản dùng batch 20 mẫu cùng lúc, bản kia dùng microbatch 6/6/6/2 mẫu. Chỉ so gradient **trước optimizer step**; không có BatchNorm/Dropout để giảm khác biệt do trạng thái/ngẫu nhiên.

~~~python
import copy

import torch
from torch import nn
import torch.nn.functional as F

torch.manual_seed(2026)
x = torch.randn(20, 5)
y = torch.randint(0, 3, (20,))

full = nn.Sequential(
    nn.Linear(5, 12),
    nn.ReLU(),
    nn.Linear(12, 3),
)
micro = copy.deepcopy(full)

# Gradient của mean cross-entropy trên toàn bộ batch.
full.zero_grad(set_to_none=True)
loss_full = F.cross_entropy(full(x), y, reduction="mean")
loss_full.backward()
full_grads = [p.grad.detach().clone() for p in full.parameters()]

# Tích lũy gradient, không step giữa microbatch.
micro.zero_grad(set_to_none=True)
for xb, yb in zip(x.split(6), y.split(6)):
    # reduction=sum rồi chia tổng số mẫu; microbatch cuối chỉ có 2.
    loss_chunk = F.cross_entropy(
        micro(xb), yb, reduction="sum"
    ) / len(y)
    loss_chunk.backward()

micro_grads = [p.grad.detach() for p in micro.parameters()]

for g_full, g_micro in zip(full_grads, micro_grads):
    assert torch.allclose(g_full, g_micro, rtol=1e-4, atol=1e-6)

print("Gradient accumulation matches the full batch (within tolerance).")
~~~

Sai khác làm tròn có thể xảy ra do thứ tự tính toán hoặc kernel; không nên đòi tương đương từng bit. Trong bài toán thực có BatchNorm, hành vi **có thể khác rõ** vì thống kê chuẩn hóa của mỗi microbatch không giống của cả batch.

### 5.2. Accumulation giúp gì và không giúp gì?

**Giúp:**

- Giảm bộ nhớ activation tại cùng số mẫu hiệu dụng mỗi lần cập nhật.
- Giữ cấu hình batch logic lớn khi thiết bị không đủ chứa đồng thời.
- Cân bằng chi phí đồng bộ gradient giữa nhiều GPU khi có tích lũy.

**Không nhất thiết giúp:**

- Tăng throughput bằng cách kỳ diệu: nhiều microbatch phải thực hiện nhiều forward/backward và có overhead.
- Giảm bộ nhớ trọng số/optimizer state; accumulation chủ yếu tiết kiệm activation của **batch vật lý**.
- Tạo kết quả đúng như batch lớn trong mọi trường hợp: BatchNorm, Dropout, stochastic layers, random sampling, gradient clipping và một số loss phụ thuộc toàn bộ danh sách/cặp có thể làm thay đổi phép tính.
- Bảo đảm gradient noise hoặc tổng quát hóa tương tự nếu nội dung của batch, loss weighting hoặc lịch cập nhật khác nhau.

Nếu dùng optimizer state theo bước (AdamW, scheduler, weight decay), **số lần optimizer step** phải được tính theo batch hiệu dụng, không theo số microbatch.

### 5.3. Lưu ý cho token và padding

Một loss ngôn ngữ có thể được trung bình trên số token hợp lệ. Giả sử microbatch A có 500 token và B có 1.500 token. Nếu lấy trung bình hai loss mean với trọng số bằng nhau, 500 token đầu được ưu tiên gấp ba lần 1.500 token còn lại.

Cách tương đương với loss mean trên 2.000 token là:

\[
L=\frac{500L_A^{\mathrm{mean}}+1500L_B^{\mathrm{mean}}}{2000}.
\]

Trong code, nên tính `reduction="sum"` của loss trên token hợp lệ của từng microbatch, rồi chia cho **tổng token hợp lệ của toàn batch logic**. Nếu kết hợp DDP, cần kiểm tra thêm quy tắc đồng bộ/mean gradient của thư viện để không chia hệ số world size hai lần.

### 5.4. DDP: batch toàn cục và chiều đồng bộ

Với \(W\) GPU, mỗi GPU xử lý \(b\) mẫu và `accum_steps=A\), batch toàn cục xấp xỉ \(bWA\). Nhưng cần giữ số mẫu thực tế và mask trong quá trình tính loss. Khi DDP đồng bộ gradient bằng cách lấy trung bình qua các rank, tổng trọng số giữa rank phải nhất quán; nếu rank có số mẫu/token hiệu lực khác nhau, mean đơn giản theo rank có thể khác mean theo tất cả mẫu/token.

Khi tích lũy nhiều microbatch trên DDP, có thể dùng cơ chế tránh đồng bộ ở những microbatch chưa đến bước step (chẳng hạn `no_sync` nếu thiết lập hỗ trợ), nhưng phải kiểm tra đúng phạm vi forward/backward và bước cuối đồng bộ. Đây là tối ưu hiệu năng, không được làm thay đổi loss mục tiêu.

## 6. Các phương án xử lý khi không đủ bộ nhớ

| Phương án | Tác động chính | Đổi lại / điểm cần kiểm tra |
|---|---|---|
| **Giảm microbatch** | Giảm activation cùng lúc | Nhiều bước hoặc nhiều lần accumulation, GPU có thể khai thác kém |
| **Gradient accumulation** | Giữ batch logic với microbatch nhỏ | Tăng số lần forward/backward, khác với full-batch khi có BN hoặc loss phụ thuộc mẫu chéo |
| **Mixed precision** (FP16/BF16) | Có thể giảm activation và tăng throughput | Phải kiểm tra ổn định số, kernel hỗ trợ và optimizer state; không phải lúc nào tiết kiệm toàn bộ bộ nhớ |
| **Activation checkpointing** | Lưu ít activation hơn bằng cách tính lại trong backward | Tăng tính toán; cần hiểu cách quản lý trạng thái ngẫu nhiên |
| **Giảm sequence length / độ phân giải** | Giảm activation, attention hoặc bộ nhớ batch | Có thể mất thông tin và làm thay đổi nhiệm vụ |
| **Bucketing/padding động** | Giảm token padding thừa khi độ dài đa dạng | Cần bảo đảm cách lấy mẫu/nhóm không gây thiên lệch |
| **Gradient/optimizer sharding** | Phân tán trạng thái qua nhiều thiết bị | Thêm truyền thông và độ phức tạp triển khai |
| **Frozen backbone / parameter-efficient tuning** | Giảm tham số cần gradient và optimizer state | Giới hạn mức độ thích nghi và không nhất thiết giảm activation cần cho mọi nhánh |
| **CPU offload / pipeline parallelism** | Di chuyển hoặc chia phần mô hình/trạng thái | Chi phí truyền dữ liệu, latency, quản lý đồng bộ |
| **Đổi kiến trúc/kernel** | Có thể giảm workspace/attention intermediates | Cần đối chiếu toán tử, tính đúng và gradient |

### 6.1. Chọn biện pháp theo thành phần nào đang chiếm bộ nhớ

Nếu bộ nhớ **bị chiếm chủ yếu bởi activation**, giảm microbatch, chiều dài chuỗi hoặc activation checkpointing thường là hướng thử đầu tiên.

Nếu bộ nhớ chủ yếu ở **tham số, gradient và optimizer state**, giảm batch vật lý có thể không đủ; cân nhắc optimizer khác, fine-tuning một phần hoặc sharding/offload. Nếu OOM xuất hiện chỉ ở vài batch có shape lớn, vấn đề có thể là độ dài chuỗi, độ phân giải, số cạnh/nút của đồ thị hoặc mức padding, chứ không phải số mẫu.

Đừng coi `torch.cuda.empty_cache()` là phương án sửa mọi OOM. Hàm này giải phóng những block cache không được sử dụng về bộ cấp phát, **không giải phóng tensor còn sống** và không sửa một forward/backward thật sự cần nhiều bộ nhớ hơn thiết bị có.

### 6.2. Mixed precision và gradient scaling

FP16 có miền số mũ tương đối hẹp. Gradient rất nhỏ có thể underflow; một số thiết lập cần `GradScaler`. BF16 có miền số mũ rộng hơn nhưng ít bit phần trị hơn float32. Việc autocast, lưu master weights và hỗ trợ kernel khác nhau theo thiết bị/framework; cần đo **cả loss lẫn chất lượng đánh giá**, không chỉ peak memory.

Trong quy trình FP16 với gradient scaling, nếu muốn clip gradient cần **unscale trước rồi clip**. Không được clip gradient đã nhân scale như thể đó là gradient gốc.

## 7. Batch size phụ thuộc cấu trúc dữ liệu

Mặc dù gradient mini-batch được viết tổng quát theo số mẫu, “một mẫu” có thể có chi phí tính toán rất khác nhau.

| Dữ liệu / kiến trúc | Điều khiến bộ nhớ biến động | Cách thử batch hợp lý |
|---|---|---|
| **Ảnh / CNN** | Độ phân giải \(H\times W\), số kênh, feature maps ở các tầng, augmentation | Đo ở độ phân giải train thật, kể cả crop/resize lớn nhất; thử microbatch theo bậc 2 |
| **Ảnh / Vision Transformer** | Số patch và attention theo số token/patch | Kiểm tra resolution, patch size, attention kernel và activation checkpointing |
| **Âm thanh** | Độ dài waveform, số frame phổ, biến thể codec/mel spectrogram | Bucket theo thời lượng, tính loss theo frame hợp lệ, tránh padding quá lớn |
| **Văn bản / Transformer** | Số token \(T\), context window, attention mask và KV/activation | Báo cáo token/bước, dùng padding động hoặc token-budget batching, đo các chuỗi dài |
| **Chuỗi thời gian** | Độ dài cửa sổ, số cảm biến, số bước dự báo, phép unroll của RNN | Kiểm soát sequence length và horizon; cân nhắc truncated BPTT khi phù hợp |
| **Đồ thị / GNN** | Số node/edge, bậc nút, số hop message passing, fan-out sampler | Đo node/edge được **thực sự mở rộng** trong batch, không chỉ số seed nodes |

### 7.1. Ảnh: số ảnh giống nhau chưa chắc cùng bộ nhớ

Batch 32 ảnh \(224\times224\) có thể nhẹ hơn rất nhiều so với batch 32 ảnh \(1024\times1024\). Khi huấn luyện với nhiều độ phân giải, phải xác định memory budget cho **biến thể lớn nhất có thể xuất hiện**. Giảm ảnh quá mức có thể xóa chi tiết lỗi cần dự đoán.

### 7.2. Văn bản: batch theo token thay vì số chuỗi

Hai batch cùng 8 chuỗi nhưng có độ dài tối đa 128 và 4.096 token không tương đương. Padding lên cùng chiều dài khiến những vị trí không mang thông tin cũng có thể tăng chi phí, tùy attention/kernel và masking.

Một chính sách hữu ích là giới hạn **tổng token đầu vào mỗi microbatch** thay vì số chuỗi cố định, kết hợp bucketing các chuỗi có độ dài gần nhau. Cần phân biệt token tính cho input, token hợp lệ đóng góp vào loss và token hiệu dụng sau accumulation. Các con số này không nhất thiết giống nhau.

### 7.3. Âm thanh và chuỗi thời gian: sự phụ thuộc giữa cửa sổ

Nếu nhiều cửa sổ chồng lấn thuộc cùng bản ghi hoặc thiết bị, batch lớn không tạo bấy nhiêu mẫu độc lập. Ngoài tương quan gradient, cách chia train/test theo cửa sổ có thể gây rò rỉ. Nên nhóm theo recording/device khi mục tiêu triển khai cần khái quát sang nhóm mới.

Nếu dùng RNN/LSTM, chiều dài chuỗi làm tăng vùng đồ thị tính toán phải lưu cho backward. Truncated backpropagation through time có thể giảm chi phí nhưng thay đổi phạm vi phụ thuộc mà gradient truyền qua; đó là **thay đổi phương pháp tối ưu**, không chỉ giảm batch size.

### 7.4. Đồ thị: số seed nodes không mô tả đủ chi phí

Một GNN 3 tầng sử dụng neighbor sampling có thể mở rộng một batch 64 seed nodes thành hàng nghìn node và nhiều cạnh trung gian, phụ thuộc bậc và fan-out. Nếu chỉ thống kê số seed, người học có thể nghĩ bộ nhớ không ổn định “vô cớ”.

Nên log số seed, số node/edge sau sampling, fan-out, độ sâu, activation và peak memory. Khi so sánh batch size, giữ chính sách neighbor sampling và quy ước loss theo **seed nodes được gán nhãn** nhất quán.

## 8. Quy trình lựa chọn batch size theo dữ liệu đo

Một quy trình thực tế gồm **hai vòng**: chọn microbatch vừa bộ nhớ và chọn batch hiệu dụng tối ưu theo tiêu chí chất lượng/chi phí.

~~~mermaid
flowchart TD
    A["Đặt mục tiêu: metric, thời gian, bộ nhớ"] --> B["Đo memory của một bước đầy đủ"]
    B --> C{"Microbatch vừa và có dự phòng?"}
    C -- "Không" --> D["Giảm microbatch / shape, checkpointing / offload"]
    D --> B
    C -- "Có" --> E["Đo throughput và GPU memory tại vài kích thước"]
    E --> F["Chọn batch hiệu dụng và accumulation"]
    F --> G["Tuning LR/scheduler với ngân sách công bằng"]
    G --> H["So validation metric, steps, samples, wall-time"]
    H --> I["Đo test độc lập sau khi chốt cấu hình"]
~~~

### Bước 1 — Cố định câu hỏi và giới hạn

Xác định trước:

- Metric chính: validation loss, NDCG, accuracy, F1, AUROC, WER hoặc chỉ số theo nghiệp vụ.
- Ngân sách: số epoch/mẫu/token, số giờ hoặc số optimizer step; mỗi loại trả lời **một câu hỏi khác nhau**.
- Giới hạn GPU RAM, phần cứng đang dùng và yêu cầu về latency/throughput.
- Tiêu chuẩn chất lượng tối thiểu: ví dụ metric validation không giảm quá một mức cho phép so với baseline.
- Các điều kiện cố định: dữ liệu, seed, mã mô hình, split, loss, optimizer và augmentation.

### Bước 2 — Đo bộ nhớ đỉnh của **toàn bước huấn luyện**

Một lần `model(x)` ở chế độ `no_grad` không đủ. Phải chạy:

1. Forward với dtype/sequence/resolution thực.
2. Loss và backward.
3. Gradient accumulation hoặc các bước đặc biệt dự kiến.
4. Optimizer step để state được khởi tạo.
5. Một vài bước sau đó để bắt các tensor tạm và batch khó.

Không chọn batch dựa trên bộ nhớ của bước forward đầu tiên, vì backward và việc tạo optimizer state có thể tăng bộ nhớ đáng kể.

### Bước 3 — Quét các microbatch phù hợp

Có thể thử các mức \(b\in\{4,8,16,32,64\}\) hoặc phạm vi phù hợp với thiết bị. Ở mỗi mức, ghi bộ nhớ đỉnh, throughput, latency mỗi step và số lần OOM. Không cần thử kích thước vượt xa khả năng thiết bị chỉ để lập bảng.

Một ví dụ kết quả **giả định** (không phải benchmark phần cứng thực):

| Microbatch vật lý | Bộ nhớ đỉnh (GiB) | Mẫu/giây | Trạng thái |
|---:|---:|---:|---|
| 8 | 6,0 | 220 | Vừa |
| 16 | 7,2 | 350 | Vừa |
| 32 | 9,8 | 440 | Vừa |
| 64 | 12,4 | — | Vượt GPU 12 GiB |

Nếu cần dành chỗ cho batch có shape lớn và tiến trình khác, **b=32 chưa chắc an toàn**, dù bảng cho thấy trong lần thử nó vừa. Có thể chọn b=16 với accumulation hoặc thử b=24/32 trên tập batch đa dạng để đo dư địa.

### Bước 4 — Chọn batch hiệu dụng theo một grid nhỏ

Giữ một số cấu hình đáng thử, ví dụ:

- **Cấu hình A:** microbatch 16, accumulation 1, \(B_{\mathrm{eff}}=16\).
- **Cấu hình B:** microbatch 16, accumulation 4, \(B_{\mathrm{eff}}=64\).
- **Cấu hình C:** microbatch 32, accumulation 4, \(B_{\mathrm{eff}}=128\).

Với mỗi cấu hình, công bố **số optimizer step**, tổng mẫu/token đi qua, learning rate schedule, thời gian chạy và validation metric. Khi b hoặc số lần tích lũy khác nhau, các mô hình có thể chạy cùng số mẫu nhưng khác số cập nhật; muốn phân tích tác động, có thể bổ sung thí nghiệm cố định số step rồi so chi phí và số mẫu tương ứng.

### Bước 5 — Chọn theo **thời gian đạt chất lượng**, không chỉ tốc độ xử lý

Hai cấu hình có thể có số mẫu/giây gần nhau nhưng số bước cập nhật và tốc độ cải thiện validation metric khác nhau. Một chỉ tiêu lựa chọn thực dụng là:

\[
T_{\text{target}}
=\min\{t:\text{metric validation tại thời điểm }t
\text{ đạt ngưỡng đặt trước}\}.
\]

Nếu không cấu hình nào đạt ngưỡng trong ngân sách, cần báo cáo thất bại đó và không suy diễn giá trị ngoài phạm vi đo. Cũng nên báo cáo metric tốt nhất trong ngân sách, chi phí năng lượng nếu quan trọng và độ dao động theo seed.

## 9. Thực hành PyTorch: so sánh batch, số step và thời gian

Bài thực hành dùng dữ liệu phân loại tổng hợp **chỉ để minh họa quy trình đo**, không chứng minh batch nào tốt nhất cho mọi mạng. Có 2.048 mẫu train và 512 mẫu validation, đầu vào 16 chiều, ba lớp. Tất cả cấu hình dùng cùng mạng MLP và split; thay đổi batch hiệu dụng, trong khi microbatch tối đa giữ ở 32.

### 9.1. Tạo dữ liệu và mô hình

~~~python
import math
import time

import torch
from torch import nn
from torch.nn import functional as F

generator = torch.Generator().manual_seed(2026)
num_train, num_val = 2048, 512
x = torch.randn(num_train + num_val, 16, generator=generator)
true_w = torch.randn(16, 3, generator=generator)
noise = 0.15 * torch.randn(
    num_train + num_val, 3, generator=generator
)
teacher_logits = x @ true_w + 0.6 * torch.sin(x[:, :3]) + noise
y = teacher_logits.argmax(dim=1)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
x_train, y_train = x[:num_train].to(device), y[:num_train].to(device)
x_val, y_val = x[num_train:].to(device), y[num_train:].to(device)

def make_model():
    return nn.Sequential(
        nn.Linear(16, 64),
        nn.ReLU(),
        nn.Linear(64, 3),
    ).to(device)

print("device:", device)
~~~

Đây là dữ liệu cùng phân phối sinh từ một hàm có thành phần phi tuyến. Mô hình nhỏ nên CPU cũng có thể chạy; trên GPU, thời gian đo không có ý nghĩa benchmark tuyệt đối nếu thiếu kiểm soát warmup, tải GPU, môi trường và số lần lặp.

### 9.2. Huấn luyện ở cùng ngân sách epoch

Mã dùng tổng loss `reduction="sum"` trên microbatch chia cho **số mẫu thực tế của batch logic**, để batch cuối nhỏ vẫn có trọng số đúng. `optimizer.step()` được gọi một lần cho **mỗi batch logic**.

~~~python
def synchronize_if_cuda():
    if device.type == "cuda":
        torch.cuda.synchronize()

@torch.no_grad()
def validation_accuracy(model):
    model.eval()
    logits = model(x_val)
    return (logits.argmax(dim=1) == y_val).float().mean().item()

def train_batch_config(logical_batch, microbatch_cap=32, epochs=12):
    torch.manual_seed(123)
    model = make_model()
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-3)

    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    synchronize_if_cuda()
    start = time.perf_counter()
    num_updates = 0

    # Dùng một lịch shuffle cố định theo epoch cho cả cấu hình.
    shuffle_rng = torch.Generator().manual_seed(777)

    for _ in range(epochs):
        order = torch.randperm(
            num_train, generator=shuffle_rng
        ).to(device)
        model.train()

        for ids in order.split(logical_batch):
            optimizer.zero_grad(set_to_none=True)
            effective_count = len(ids)

            for part_ids in ids.split(microbatch_cap):
                logits = model(x_train[part_ids])
                chunk_loss = F.cross_entropy(
                    logits,
                    y_train[part_ids],
                    reduction="sum",
                ) / effective_count
                chunk_loss.backward()

            optimizer.step()
            num_updates += 1

    synchronize_if_cuda()
    elapsed = time.perf_counter() - start
    peak_gib = None
    if device.type == "cuda":
        peak_gib = (
            torch.cuda.max_memory_allocated() / (1024 ** 3)
        )

    return {
        "batch": logical_batch,
        "microbatch_cap": microbatch_cap,
        "updates": num_updates,
        "examples_seen": epochs * num_train,
        "seconds": elapsed,
        "examples_per_second": epochs * num_train / elapsed,
        "val_accuracy": validation_accuracy(model),
        "peak_gpu_allocated_gib": peak_gib,
    }

for batch in [16, 64, 256]:
    result = train_batch_config(batch, microbatch_cap=32)
    print(result)
~~~

**Đọc kết quả:**

- Số ví dụ được xử lý là như nhau ở ba trường hợp: \(12\times2048=24.576\) ví dụ.
- Số bước optimizer khác nhau: \(12\times(2048/16)=1536\), \(12\times(2048/64)=384\), và \(12\times(2048/256)=96\).
- Với batch 64 và 256, mô hình tích lũy gradient qua các microbatch (mỗi microbatch tối đa 32).
- `peak_gpu_allocated_gib` là số bộ nhớ đỉnh tensor theo PyTorch CUDA, **không phải tổng VRAM đã chiếm của toàn hệ thống**.
- `val_accuracy` có thể khác cả do gradient noise **lẫn số cập nhật**, vì thí nghiệm cố định epoch chứ không cố định số step.
- Không chọn batch tốt nhất dựa trên thời gian một lần chạy chưa warmup hay dựa vào metric của một seed duy nhất.

### 9.3. Cần làm gì để biến minh họa thành thí nghiệm tin cậy?

1. **Lặp lại nhiều seed**, ghi trung bình và độ phân tán của validation metric. Nếu dùng GPU, kiểm soát tính không xác định của kernel trong khả năng cho phép.
2. **Đo các chế độ ngân sách khác nhau:** cùng số ví dụ, cùng optimizer step và cùng thời gian chạy. Mỗi chế độ trả lời câu hỏi khác nhau; không nên đánh tráo.
3. **Tuning learning rate và scheduler có công bằng:** batch lớn ít step hơn, nên lịch theo step/epoch hoặc warmup có thể gây khác biệt đáng kể.
4. **Đo batch thực tế khó nhất:** chuỗi dài, ảnh lớn, đồ thị có nhiều cạnh, loss có masking; synthetic MLP không đại diện bộ nhớ Transformer/CNN/GNN.
5. **Theo dõi gradient norm, train/validation loss và metric theo nhóm:** có thể phát hiện loss giảm nhưng khái quát kém hoặc một nhóm hiếm bị bỏ qua.
6. **Chọn trên validation, test một lần cuối:** không dùng test để tối ưu batch size hay learning rate.
7. **Công bố phần cứng và phiên bản:** thời gian chạy và throughput chỉ có ý nghĩa tương đối khi đo trong điều kiện được kiểm soát.

## 10. Ước lượng mức nhiễu gradient bằng một mẫu nhỏ

Có thể ước lượng noise scale tại **một checkpoint cụ thể** bằng cách tính gradient riêng cho từng mẫu của một batch đại diện. Đây là phép chẩn đoán tốn chi phí nên chỉ dùng với mẫu nhỏ hoặc dùng phép tính vector hóa chuyên dụng đã kiểm chứng.

Giả sử lưu \(m\) vector gradient từng mẫu \(g_1,\ldots,g_m\). Với \(m\geq2\):

\[
\hat\mu=\frac1m\sum_{i=1}^{m}g_i,\qquad
\widehat{\operatorname{tr}\Sigma}
=\frac1{m-1}\sum_{i=1}^m\lVert g_i-\hat\mu\rVert_2^2.
\]

Một ước lượng của \(\mathcal G\) là:

\[
\hat{\mathcal G}
=\frac{\widehat{\operatorname{tr}\Sigma}}
{\lVert\hat\mu\rVert_2^2}.
\]

**Lưu ý:** \(\hat\mu\) có nhiễu lấy mẫu. Khi số mẫu ít hoặc \(\mu\) gần 0, mẫu số khiến ước lượng thiếu ổn định, đôi khi bị thiên lệch lớn. Không nên sử dụng trực tiếp số này để “tự động chọn batch tối ưu” mà không kiểm tra bằng thí nghiệm.

### 10.1. Ví dụ tính trên một mạng nhỏ

~~~python
import torch
import torch.nn.functional as F
from torch import nn

torch.manual_seed(2026)

model = nn.Sequential(
    nn.Linear(3, 6),
    nn.Tanh(),
    nn.Linear(6, 2),
).double()

inputs = torch.randn(24, 3, dtype=torch.float64)
labels = torch.randint(0, 2, (24,))
params = tuple(model.parameters())

per_sample_gradients = []
for xi, yi in zip(inputs, labels):
    loss_i = F.cross_entropy(
        model(xi.unsqueeze(0)),
        yi.unsqueeze(0),
    )
    gi = torch.autograd.grad(loss_i, params)
    per_sample_gradients.append(
        torch.cat([part.reshape(-1) for part in gi])
    )

G = torch.stack(per_sample_gradients)
mean_grad = G.mean(dim=0)
trace_cov = G.var(dim=0, unbiased=True).sum()
signal_power = mean_grad.square().sum()

print("mean grad norm:", mean_grad.norm().item())
print("gradient variance trace:", trace_cov.item())

if signal_power.item() > 1e-12:
    noise_scale = (trace_cov / signal_power).item()
    print("illustrative gradient noise scale:", noise_scale)
    for batch in [1, 4, 16, 64]:
        snr_est = (
            batch * signal_power / trace_cov
        ).sqrt().item() if trace_cov.item() > 0 else float("inf")
        print("batch", batch, "estimated SNR:", snr_est)
else:
    print("Signal quá nhỏ: không ước lượng noise scale ổn định.")
~~~

Mã giả định tất cả 24 mẫu độc lập, cùng phân phối để diễn giải thống kê. Trong dự án thật:

- Thử đo ở **nhiều checkpoint** thay vì tại một bước duy nhất.
- Lấy mẫu đại diện từ các lớp/nhóm và chú ý hiệu ứng tương quan.
- Xem gradient theo layer nếu cần; một thước đo toàn mô hình có thể che giấu những tầng bị nhiễu mạnh.
- Nếu dùng augmentation hoặc dropout, cố định/ghi điều kiện ngẫu nhiên khi muốn tách nhiễu do chọn mẫu với nhiễu do các cơ chế này.
- Đánh giá lợi ích tăng batch trên **thời gian và metric**: \(\hat{\mathcal G}\) chỉ giúp đề xuất vùng cần quét.

## 11. Những sai lầm phổ biến khi chọn batch size

### 11.1. “Batch lớn luôn cho gradient đúng hơn và model tốt hơn”

Gradient trung bình trên batch lớn thường ít nhiễu lấy mẫu hơn theo giả thiết phù hợp, nhưng **ít nhiễu không đồng nghĩa validation/test tốt hơn**. Batch lớn có thể làm số bước tối ưu giảm nếu giữ số epoch, thay quỹ đạo học và cần điều chỉnh learning rate/scheduler.

**Khắc phục:** báo cáo cả gradient noise, số optimizer step, validation metric và thời gian để đạt ngưỡng chất lượng.

### 11.2. “Chỉ cần nhân loss với \(1/A\) là luôn tương đương full-batch”

Điều này chỉ đúng khi microbatch có số mẫu/đơn vị mất mát như nhau và loss reduction phù hợp. Với batch cuối nhỏ, token/pixel mask hoặc loss có quan hệ chéo giữa các mẫu, phép trung bình đơn giản có thể thay đổi objective.

**Khắc phục:** dùng trọng số dựa trên số mẫu/token hợp lệ; kiểm tra gradient accumulation với full-batch trên mô hình nhỏ khi phép toán cho phép.

### 11.3. “GPU không OOM ở batch đầu thì đã an toàn”

Batch đầu có thể ngắn, ít cạnh hoặc resolution thấp. Optimizer state còn chưa được khởi tạo đầy đủ; batch tiếp theo có thể gây OOM.

**Khắc phục:** đo toàn bước train trên nhiều shape, sau bước optimizer và trong một số vòng; chừa khoảng dự phòng hợp lý cho trạng thái thực tế.

### 11.4. “Hai cấu hình cùng batch hiệu dụng sẽ chạy nhanh như nhau”

Batch vật lý 8 tích lũy 16 lần và batch vật lý 128 không tích lũy có batch hiệu dụng 128, nhưng nhiều lần forward/backward có overhead khác nhau và GPU có thể sử dụng khác nhau. Một số loss/tầng cũng không tạo gradient tương đương.

**Khắc phục:** đo throughput và latency thực, xem memory, đồng bộ và tính tương đương của objective.

### 11.5. “Gradient noise lớn nên tăng batch để sửa nhãn sai”

Nếu dữ liệu có nhãn nhiễu hoặc lệch phân phối, tăng batch có thể làm trung bình gradient theo **một mục tiêu sai** ổn định hơn chứ không sửa mục tiêu. Cần xác minh nhãn, nguồn, transform, data leakage và loss trước khi coi batch là nguyên nhân.

### 11.6. “Cùng số epoch là so sánh hoàn toàn công bằng”

Với \(N=10.000\), batch 32 và batch 320 tạo số optimizer step khác nhau khoảng mười lần trong cùng epoch. Giữ cùng learning rate và scheduler theo step có thể làm tốc độ học khác nhau do cả batch và số cập nhật.

**Khắc phục:** tùy câu hỏi nghiên cứu, so sánh thêm ở cùng tổng mẫu/token, cùng optimizer step và cùng thời gian; công bố đầy đủ ngân sách.

### 11.7. “Tensor memory thấp hơn dung lượng GPU nên không thể OOM”

Tensor memory được báo bởi framework có thể không tính toàn bộ workspace, runtime hoặc tiến trình khác. Phân mảnh và kích thước cấp phát liên tục cũng ảnh hưởng.

**Khắc phục:** quan sát bộ nhớ thiết bị thực tế, đỉnh trong backward và workload xấu; không suy luận từ một con số duy nhất.

## 12. Tình huống thực hành: chọn batch cho hệ thống phân loại âm thanh

Một nhóm đang huấn luyện mạng phân loại sự kiện âm thanh trên GPU 12 GiB. Mỗi recording có thể dài 5–40 giây, sau tiền xử lý chuyển thành spectrogram. Nhóm thử hai cấu hình và ghi các số liệu **giả định** dưới đây để luyện cách ra quyết định; đây **không phải benchmark**:

| Cấu hình | Microbatch | Accumulation | Batch hiệu dụng | Peak memory | Throughput | Validation F1 |
|---|---:|---:|---:|---:|---:|---:|
| A | 8 | 1 | 8 | 6,1 GiB | 180 mẫu/s | 0,821 |
| B | 8 | 8 | 64 | 6,2 GiB | 165 mẫu/s | 0,830 |
| C | 16 | 4 | 64 | 9,7 GiB | 255 mẫu/s | 0,828 |
| D | 32 | 2 | 64 | OOM ở recording dài | — | — |

Các con số trên chưa gồm độ dao động nhiều seed và chưa chắc thử đủ thời lượng âm thanh dài; do đó chỉ cho thấy gợi ý, chưa đủ để đưa ra quyết định cuối.

### Cách phân tích

1. A và B có **microbatch vật lý 8** nhưng batch hiệu dụng khác nhau, nên khác nhiễu gradient, số optimizer step trên mỗi epoch và động lực tối ưu.
2. B và C có **cùng batch hiệu dụng 64**, nhưng microbatch khác nhau; C xử lý nhanh hơn theo số liệu giả định, song cần kiểm tra tính an toàn trên các recording 40 giây.
3. D thất bại về bộ nhớ, dù batch hiệu dụng bằng B/C. Đó là lý do cần phân biệt batch vật lý và hiệu dụng.
4. F1 của B và C chênh nhau 0,002; chưa đủ để kết luận B hơn C khi chưa xem độ bất định, cùng thời gian huấn luyện, số seed, cách chia recording và độ nhạy theo thời lượng.
5. Vì độ dài âm thanh thay đổi mạnh, có thể dùng bucketing theo thời lượng hoặc **giới hạn tổng số frame** trong mỗi microbatch, sau đó tính loss/accumulation theo số đơn vị hợp lệ.

### Quy trình đề xuất

Bắt đầu từ b=8 hoặc b=16 theo memory profile ở trường hợp dài, giữ khoảng dự phòng, sau đó đo nhiều seed và theo dõi **thời gian đạt F1 mục tiêu**. Nếu B ổn định hơn và đạt chất lượng cao hơn đủ rõ, dùng microbatch 8 + accumulation 8; nếu C thực sự an toàn trên các batch dài và đạt F1 tương đương, C có lợi thế thông lượng. Không quyết định chỉ từ một lần đo hoặc từ con số F1 nhỏ hơn sai số thống kê.

## 13. Bài tập tự kiểm tra

### Bài 1 — Độ lệch chuẩn của gradient

Tại một checkpoint, gradient từng mẫu có phương sai 36 trên một tọa độ và các mẫu độc lập. Tính phương sai và độ lệch chuẩn của gradient trung bình khi \(B=4\) và \(B=36\). Muốn giảm độ lệch chuẩn ba lần, phải tăng batch bao nhiêu lần theo mô hình lý tưởng?

### Bài 2 — Batch hiệu dụng trên nhiều GPU

Một hệ thống có 4 GPU, mỗi GPU dùng microbatch 6 mẫu và accumulation 5 bước. Batch hiệu dụng là bao nhiêu nếu mọi microbatch đầy đủ? Nếu microbatch cuối mỗi rank chỉ có 3 mẫu, phải điều chỉnh cách tính và loss normalization thế nào?

### Bài 3 — Giới hạn bộ nhớ

Một mô hình có chi phí cố định 4 GiB và chi phí tăng theo microbatch xấp xỉ 0,18 GiB mỗi mẫu. Thiết bị có 16 GiB, đội ngũ muốn chừa 2 GiB dự phòng. Tính \(b_{\max}\) lý thuyết theo mô hình tuyến tính và đề xuất một microbatch nên thử trước.

### Bài 4 — Loss theo token và accumulation

Microbatch A có 300 token hợp lệ, mean loss 2,0; microbatch B có 900 token, mean loss 1,0.

1. Trung bình **đúng theo token** của hai nhóm bằng bao nhiêu?
2. Nếu chỉ tính \((2{,}0+1{,}0)/2\), đã thay đổi trọng số của mỗi token như thế nào?

### Bài 5 — So sánh cùng số epoch

Một tập train có 9.600 mẫu và được huấn luyện 10 epoch không bỏ mẫu. Nếu batch hiệu dụng lần lượt 32 và 320, có bao nhiêu optimizer step trong mỗi thiết lập? Có được quy sự khác biệt metric hoàn toàn cho gradient noise không?

### Bài 6 — Thiết kế thí nghiệm trên đồ thị

Một GNN sử dụng batch 128 seed nodes. Ở những bước OOM, số node sau neighbor sampling tăng từ khoảng 2.000 lên 20.000. Bạn sẽ thu thập những metric nào để xác định nguyên nhân và điều chỉnh batch?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Với B=4, phương sai \(36/4=9\), độ lệch chuẩn \(3\). Với B=36, phương sai \(1\), độ lệch chuẩn \(1\). Muốn độ lệch chuẩn giảm ba lần phải tăng B **9 lần** theo công thức \(1/\sqrt B\).

**Bài 2.** Nếu đủ microbatch: \(4\times6\times5=120\) mẫu mỗi optimizer step. Nếu bước cuối của một vòng tích lũy ở mỗi rank chỉ có 3 mẫu, tổng thực tế là \(4\times(6+6+6+6+3)=108\) mẫu; loss phải được chuẩn hóa/cân theo số mẫu thật và quy tắc averaging của DDP, không giả sử còn 120.

**Bài 3.** Theo mô hình:

\[
4+0{,}18b\leq16-2=14
\quad\Rightarrow\quad
b\leq55{,}55.
\]

Số nguyên tối đa theo xấp xỉ là **55**. Nên thử microbatch 32 hoặc 48 trước, kiểm tra đỉnh memory và batch có shape lớn; không coi b=55 là an toàn vì mô hình tuyến tính có sai số.

**Bài 4.** Loss trung bình theo token:

\[
\frac{300\times2{,}0+900\times1{,}0}{1200}
=\frac{1500}{1200}
=1{,}25.
\]

Trung bình đơn giản bằng 1,5, tức trao cùng trọng số cho hai microbatch dù B có gấp ba số token; mỗi token của A nhận trọng số lớn gấp ba mỗi token của B.

**Bài 5.** Với batch 32: \(9600/32=300\) step/epoch, tổng **3.000 step**. Với batch 320: \(9600/320=30\) step/epoch, tổng **300 step**. Ngoài nhiễu gradient, số cập nhật, lịch learning rate và tương tác optimizer khác nhau. Cần thí nghiệm kiểm soát bổ sung trước khi kết luận.

**Bài 6.** Ghi số seed nodes, số node/edge sau từng tầng sampling, fan-out, độ dài/thuộc tính node, peak allocated/reserved memory, workspace và thời gian forward/backward. Điều chỉnh fan-out, sampling hoặc microbatch theo **ngân sách node/edge**, kết hợp accumulation và kiểm tra tác động đến chất lượng; không chỉ giảm số seed một cách mù quáng.

## 14. Checklist ra quyết định

- [ ] Nêu rõ batch vật lý, accumulation, world size và batch/token hiệu dụng.
- [ ] Đọc đúng loss reduction: trung bình theo mẫu, token, frame, pixel hay query?
- [ ] Hiểu giả thiết đằng sau công thức phương sai gradient giảm theo \(1/B\).
- [ ] Không nhầm gradient noise với nhãn nhiễu hoặc lỗi số học.
- [ ] Đo peak memory trên **forward + backward + optimizer step**, kể cả trường hợp input dài/lớn.
- [ ] Kiểm tra các thành phần bộ nhớ: trọng số, gradient, optimizer state, activation, workspace.
- [ ] Thử microbatch có dự phòng thay vì chọn sát đỉnh dung lượng.
- [ ] Nếu dùng accumulation, bảo đảm mean loss được chuẩn hóa theo số phần tử thực.
- [ ] Lưu ý BatchNorm, Dropout, loss theo cặp/danh sách và DDP có thể làm khác full-batch.
- [ ] Khi thay batch, kiểm soát và báo cáo learning rate, warmup, scheduler, số epoch và optimizer step.
- [ ] So sánh trên validation theo mục tiêu, nhiều seed và cả thời gian đạt chất lượng.
- [ ] Ghi throughput, peak memory, latency và số mẫu/token/step.
- [ ] Với dữ liệu biến thiên độ dài, cân nhắc token/frame/node/edge budget và bucketing.
- [ ] Chọn theo validation; giữ test độc lập cho kết quả cuối.

## Kết luận

Batch size là một **quyết định tối ưu hóa và thiết kế hệ thống**, không chỉ một tham số để “vừa GPU”. Batch nhỏ cho ước lượng gradient nhiễu hơn nhưng nhiều lần cập nhật theo số mẫu đi qua; batch lớn thường giảm phương sai lấy mẫu và có thể cải thiện hiệu quả phần cứng, song lợi ích giảm dần và không bảo đảm khái quát tốt hơn. Giới hạn bộ nhớ phần lớn liên quan đến **microbatch vật lý** và kích thước activation, trong khi batch hiệu dụng quyết định lượng thông tin được tổng hợp trước mỗi optimizer step.

Cách lựa chọn đáng tin cậy là đo bộ nhớ đỉnh của toàn bước huấn luyện, kiểm soát dữ liệu/loss, quét một số cấu hình microbatch–accumulation–learning rate, rồi so sánh **validation metric, thời gian, số step và mức biến thiên giữa các lần chạy**. Các hệ thống ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị còn cần cân nhắc resolution, token, frame và số node/edge. Chỉ khi các điều kiện này được công bố rõ, khác biệt kết quả giữa các kiến trúc và phương pháp tối ưu mới có thể được diễn giải thuyết phục.
