# Kết hợp nhiều loss và lựa chọn hệ số cân bằng

Một mạng nơ-ron có thể cần giải quyết **nhiều mục tiêu cùng lúc**. Chẳng hạn, hệ thống thị giác máy tính vừa phân loại vật thể vừa dự đoán tọa độ hộp bao; mô hình tiếng nói vừa nhận dạng nội dung vừa nhận diện người nói; bộ mã hóa đồ thị vừa dự đoán nhãn nút vừa bảo toàn cấu trúc liên kết. Ngay cả bài toán chỉ có một đầu ra cũng có thể dùng thêm loss điều chuẩn, loss nhất quán hoặc loss tương phản.

Khi đó, câu hỏi không chỉ là “dùng hàm mất mát nào?”, mà còn là **kết hợp chúng như thế nào để gradient khuyến khích đúng hành vi mong muốn**. Đặt hệ số quá nhỏ có thể làm một nhiệm vụ hầu như không được học; đặt hệ số quá lớn có thể khiến nhiệm vụ ấy chi phối quá trình tối ưu, đôi khi làm nhiệm vụ chính kém đi.

Bài học thuộc chương **Hàm mất mát** của mô-đun **AI_DEEP_LEARNING**. Kiến thức này hỗ trợ thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng **kết quả thực nghiệm** thay vì chỉ dựa trên giá trị loss tổng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết một hàm mục tiêu gồm nhiều loss, phân biệt loss nhiệm vụ, loss phụ trợ và regularization.
2. Phân tích ảnh hưởng của hệ số cân bằng đến **độ lớn và hướng gradient** trên các tham số được chia sẻ.
3. Phân biệt **thang đo loss**, **cách reduction**, **số nhãn hợp lệ** và **đơn vị đo** trước khi so sánh các thành phần.
4. Lựa chọn hệ số cố định bằng thực nghiệm có kiểm soát trên tập validation.
5. Giải thích ý tưởng và giới hạn của các cách đặt trọng số thích nghi như **uncertainty weighting**, **GradNorm** và các cách xử lý xung đột gradient.
6. Viết một ví dụ PyTorch có shared encoder, hai đầu dự đoán, logging riêng từng loss và kiểm tra gradient.
7. Báo cáo trade-off giữa các metric nhiệm vụ mà không suy luận sai từ việc tổng loss giảm.

## 2. Từ một loss đến nhiều mục tiêu

### 2.1. Công thức cơ bản

Giả sử mô hình có \(K\) thành phần mất mát \(\mathcal L_1,\ldots,\mathcal L_K\). Một cách kết hợp phổ biến là **tổng có trọng số**:

\[
\boxed{
\mathcal L_{\mathrm{total}}(\theta)
=
\sum_{k=1}^{K}\lambda_k\,
\mathcal L_k(\theta)
}
\]

trong đó:

- \(\theta\): tập tham số của mô hình.
- \(\mathcal L_k\): loss của nhiệm vụ hoặc ràng buộc thứ \(k\).
- \(\lambda_k\geq0\): hệ số cân bằng; \(\lambda_k=0\) nghĩa là thành phần đó **không đóng góp gradient** vào tổng loss tại thời điểm ấy.
- Các \(\lambda_k\) có thể **cố định** hoặc **thay đổi trong quá trình huấn luyện**.

Ví dụ trong bài toán phát hiện vật thể:

\[
\mathcal L
=
\lambda_{\mathrm{cls}}\mathcal L_{\mathrm{cls}}
+
\lambda_{\mathrm{box}}\mathcal L_{\mathrm{box}}
+
\lambda_{\mathrm{obj}}\mathcal L_{\mathrm{obj}}.
\]

Các thành phần có thể lần lượt đo sai nhãn lớp, sai vị trí hộp bao và độ tin cậy có vật thể. Công thức này chỉ mô tả cấu trúc chung; từng kiến trúc có thể sử dụng loss và normalization cụ thể khác nhau.

### 2.2. Ba lý do kết hợp loss

| Loại kết hợp | Ví dụ | Mục tiêu |
|---|---|---|
| **Đa nhiệm (multi-task)** | Một encoder, đầu phân loại và đầu hồi quy | Học biểu diễn dùng chung phục vụ nhiều đầu ra |
| **Loss phụ trợ (auxiliary)** | Phân loại chính + dự đoán thêm thuộc tính hoặc đặc trưng trung gian | Cung cấp tín hiệu học bổ sung; giảm nguy cơ chỉ học một biểu diễn hẹp |
| **Regularization / ràng buộc** | Loss nhiệm vụ + L2, nhất quán dự đoán hoặc ràng buộc vật lý | Khuyến khích nghiệm có tính chất mong muốn |

**Không đánh đồng các khái niệm:** hệ số class-weight trong một cross-entropy dùng để xử lý mất cân bằng lớp **khác** với hệ số cân bằng giữa hai nhiệm vụ. Tương tự, weight decay do optimizer thực hiện có thể không tương đương hoàn toàn với việc cộng một hạng \(\lambda\|\theta\|_2^2\) vào loss, nhất là với optimizer dùng **decoupled weight decay** như AdamW.

### 2.3. Đồ thị tính toán của hai nhiệm vụ

```text
                         ┌──► Head A ──► Loss A ── × λA ──┐
Dữ liệu ──► Encoder chung ┤                               ├──► Tổng ──► Backward
                         └──► Head B ──► Loss B ── × λB ──┘
                                  │                 │
                       gradient từng head    gradient cùng chảy về encoder
```

Với \(\theta_s\) là tham số encoder dùng chung:

\[
\nabla_{\theta_s}\mathcal L_{\mathrm{total}}
=
\lambda_A\nabla_{\theta_s}\mathcal L_A
+
\lambda_B\nabla_{\theta_s}\mathcal L_B
\]

**khi \(\lambda_A,\lambda_B\) là các hằng số cố định đối với \(\theta_s\)**. Nếu hệ số được dự đoán từ chính \(\theta_s\) mà không tách gradient, quy tắc tích còn phát sinh các đạo hàm \(\nabla_{\theta_s}\lambda_k\); không thể bỏ qua chúng.

Một head chỉ tham gia \(\mathcal L_A\) thường nhận gradient từ loss A, còn encoder dùng chung nhận **tổng đóng góp**. Chính sự tương tác ở encoder là lý do trọng số loss ảnh hưởng đến chất lượng học biểu diễn.

## 3. Không thể chọn hệ số chỉ bằng cách nhìn giá trị loss

Giả sử tại một bước:

\[
\mathcal L_{\mathrm{cls}}=0.8,
\qquad
\mathcal L_{\mathrm{reg}}=12.
\]

Nếu chọn \(\lambda_{\mathrm{cls}}=\lambda_{\mathrm{reg}}=1\), tổng là \(12.8\). Nếu giữ \(\lambda_{\mathrm{cls}}=1\) và dùng \(\lambda_{\mathrm{reg}}=0.05\):

\[
\mathcal L_{\mathrm{total}}
=
0.8+0.05\times12=1.4.
\]

Tuy nhiên, việc phần regression sau khi nhân trọng số còn \(0.6\) và classification là \(0.8\) **không chứng minh hai nhiệm vụ có ảnh hưởng tối ưu tương đương**. Lý do:

1. Loss được tính bằng những công thức và đơn vị khác nhau.
2. Gradient của từng loss phụ thuộc đạo hàm qua toàn bộ đồ thị, không chỉ phụ thuộc giá trị loss.
3. Hai gradient có thể **cùng hướng** hoặc **đối nghịch**.
4. Số mẫu/điểm ảnh/token có nhãn hợp lệ của từng loss có thể khác nhau.
5. Một loss giảm nhanh có thể đơn giản vì nhiệm vụ dễ hơn, không nhất thiết vì nó đang chi phối toàn bộ quá trình học.

### 3.1. Thang đo và đơn vị vật lý

Xét hồi quy một độ dài. Nếu dùng MSE với đơn vị **mét**, sai số 2 m tạo loss \(2^2=4\ \mathrm{m}^2\). Khi đổi nhãn sang **centimét**, cùng sai số là 200 cm và MSE trở thành \(200^2=40\,000\ \mathrm{cm}^2\). Mô hình vẫn dự đoán cùng một sai lệch vật lý nhưng **giá trị MSE đã tăng \(10^4\) lần**.

Vì vậy, hệ số \(\lambda_{\mathrm{reg}}\) phù hợp với MSE tính bằng mét **không thể áp dụng nguyên xi** nếu đổi sang centimet.

Một giải pháp thực tiễn là **chuẩn hóa target hồi quy bằng thống kê tập train**, ví dụ:

\[
y'=\frac{y-\mu_{\mathrm{train}}}{s_{\mathrm{train}}},
\qquad s_{\mathrm{train}}>0.
\]

Sau đó tính loss hồi quy trên \(y'\), nhưng khi đánh giá sai số nghiệp vụ thì **đổi dự đoán về đơn vị gốc**. Không tính \(\mu,s\) trên toàn bộ dữ liệu kể cả test để tránh rò rỉ thông tin.

### 3.2. Reduction làm thay đổi thang đo

Giả sử tensor sai số bình phương có \(B\times C\) phần tử:

\[
\mathcal L_{\mathrm{sum}}=\sum_{i=1}^{B}\sum_{j=1}^{C}e_{ij}^2,
\]

\[
\mathcal L_{\mathrm{mean}}
=\frac1{BC}\sum_{i,j}e_{ij}^2.
\]

Tại cùng tham số và dữ liệu:

\[
\nabla_\theta\mathcal L_{\mathrm{sum}}
=
BC\,\nabla_\theta\mathcal L_{\mathrm{mean}}.
\]

Với \(B=16\) và \(C=32\), chênh hệ số là \(512\). Đây là lý do phải kiểm tra `reduction="mean"`, `reduction="sum"` và các hàm loss mặc định trước khi chọn hệ số cân bằng.

**Điểm quan trọng:** khái niệm “mean” giữa các thư viện hoặc các loss không luôn dùng cùng mẫu số. Có loss lấy trung bình trên phần tử, loss theo số mẫu, theo token hợp lệ, theo số đối tượng dương hoặc theo từng ảnh rồi mới lấy trung bình batch. Phải xác định mẫu số trong **định nghĩa thật** của từng thành phần.

### 3.3. Nhãn thiếu, mask và số phần tử hợp lệ

Trong bài toán đa nhiệm, không phải mẫu nào cũng có nhãn cho mọi head. Ví dụ chỉ 30% ảnh có hộp bao, còn tất cả ảnh có nhãn lớp. Nếu lấy tổng loss hộp bao chia cho toàn bộ batch, gradient regression bị giảm theo tỷ lệ có nhãn; nếu chia theo số phần tử được gán nhãn, độ lớn regression nhất quán hơn giữa batch.

Với mask \(m_i\in\{0,1\}\):

\[
\mathcal L_{\mathrm{masked}}
=
\frac{\sum_i m_i\ell_i}
{\sum_i m_i}
\qquad\text{khi }\sum_i m_i>0.
\]

Nếu không có nhãn hợp lệ trong batch, cần quy ước rõ: bỏ qua loss phụ đó trong bước hiện tại hoặc trả về **zero được xử lý có chủ đích**, tránh phép chia cho 0. Cũng cần cân nhắc có nên cập nhật head phụ trong các bước thiếu nhãn hay không.

Ví dụ PyTorch:

```python
import torch
import torch.nn.functional as F

prediction = torch.tensor([2.0, 4.0, 7.0], requires_grad=True)
target = torch.tensor([1.0, -1.0, 8.0])
valid = torch.tensor([True, False, True])

per_item = F.smooth_l1_loss(prediction, target, reduction="none")
if valid.any().item():
    loss_aux = per_item[valid].mean()
else:
    # Gắn với đồ thị prediction, giá trị 0 và gradient 0.
    loss_aux = prediction.sum() * 0.0

print(loss_aux.item())
```

Đối với tensor segmentation, mask có thể là \((B,H,W)\), trong khi loss chưa reduction có thể chứa nhiều trục; phải xác minh shape và cách broadcast để tránh nhân mask sai. Với cross-entropy có `ignore_index`, cần hiểu cách thư viện loại trừ phần tử và tính mẫu số.

## 4. Gradient mới là tín hiệu trực tiếp cho việc học

### 4.1. Độ lớn gradient

Đặt:

\[
g_k=\nabla_{\theta_s}\mathcal L_k.
\]

Với hai loss và hệ số cố định:

\[
g_{\mathrm{total}}=\lambda_1g_1+\lambda_2g_2.
\]

Ảnh hưởng của mỗi nhiệm vụ trong bước gradient descent phụ thuộc **\(\lambda_k\|g_k\|\)** và **hướng** của \(g_k\), không chỉ \(\lambda_k\mathcal L_k\).

Nếu \(\lambda_1=1,\lambda_2=0.1\), nhưng \(\|g_2\|=100\|g_1\|\), thì đóng góp gradient của nhiệm vụ 2 vẫn có chuẩn lớn gấp khoảng 10 lần nhiệm vụ 1 trước khi cộng hướng. Do đó cân bằng **giá trị loss** và cân bằng **gradient** là hai bài toán khác nhau.

### 4.2. Xung đột gradient

Hai nhiệm vụ có thể đề xuất cập nhật encoder theo hai hướng trái nhau. Đo mức tương đồng bằng cosine:

\[
\operatorname{cos}(g_1,g_2)
=
\frac{g_1^\top g_2}{\|g_1\|_2\|g_2\|_2}
\]

khi hai chuẩn gradient đều khác 0.

- \(\operatorname{cos}>0\): hai hướng có thành phần hỗ trợ lẫn nhau.
- \(\operatorname{cos}\approx0\): hai hướng gần trực giao.
- \(\operatorname{cos}<0\): có thành phần xung đột; giảm loss này bằng một bước nhỏ có thể làm loss kia tăng theo xấp xỉ bậc nhất.

Ví dụ:

\[
g_1=(2,0),
\qquad
g_2=(-1,1).
\]

Tích vô hướng \(g_1^\top g_2=-2<0\). Nếu \(\lambda_1=\lambda_2=1\):

\[
g_{\mathrm{total}}=(1,1).
\]

Nếu \(\lambda_1=1\), \(\lambda_2=2\):

\[
g_{\mathrm{total}}=(0,2).
\]

Chỉ đổi hệ số đã thay đổi **hướng cập nhật**, dù hình dạng của hai hàm loss không đổi. Không có quy tắc “trọng số bằng nhau là công bằng” nếu nhiệm vụ có gradient rất khác nhau.

### 4.3. Đo ở **tham số chung** thay vì một head riêng

Nếu lấy gradient loss phân loại trên tham số riêng của head hồi quy, kết quả có thể là `None` vì head hồi quy không tham gia loss ấy. Để xem hai nhiệm vụ tranh chấp tài nguyên biểu diễn, hãy đo gradient của **shared encoder**:

\[
g_{\mathrm{cls}}=
\nabla_{\theta_{\mathrm{encoder}}}\mathcal L_{\mathrm{cls}},
\qquad
g_{\mathrm{reg}}=
\nabla_{\theta_{\mathrm{encoder}}}\mathcal L_{\mathrm{reg}}.
\]

Theo dõi:

- Chuẩn gradient \(\|g_k\|_2\) và chuẩn sau trọng số \(\lambda_k\|g_k\|_2\).
- Cosine giữa các gradient.
- Mức thay đổi các loss nhiệm vụ và metric validation.
- Gradient theo từng tầng nếu có hiện tượng một loss chi phối chỉ vài tầng.

**Không lấy số đo từ một mini-batch làm kết luận cuối**: gradient biến đổi theo dữ liệu, thời điểm huấn luyện và loss. Nên lấy một số batch đại diện, nhiều seed hoặc đo theo epoch trong ngân sách phù hợp.

## 5. Chọn hệ số cố định một cách có cơ sở

### 5.1. Xác định nhiệm vụ chính và ràng buộc

Trước khi thử hệ số, xác định **metric nào thực sự quan trọng**. Ví dụ hệ thống dự báo cần:

- Tối đa hóa F1 phân loại trên tập validation.
- Đồng thời giữ MAE dự báo thời gian dưới một ngưỡng nghiệp vụ.

Có thể diễn đạt mục tiêu:

\[
\max_{\theta}\operatorname{F1}_{\mathrm{val}}(\theta)
\quad\text{với ràng buộc}\quad
\operatorname{MAE}_{\mathrm{val}}(\theta)\leq\tau.
\]

Đây là **tiêu chí lựa chọn mô hình**, không trực tiếp là loss khả vi dùng để backpropagation: F1 có phép đếm rời rạc và thường không dùng làm loss trực tiếp. Khi train ta tối ưu các surrogate như cross-entropy và Smooth L1; khi chọn hệ số ta đánh giá **metric validation**.

### 5.2. Chọn loss nền và hệ số tham chiếu

Một điểm khởi đầu đơn giản:

\[
\mathcal L_{\mathrm{total}}
=
\mathcal L_{\mathrm{main}}
+\beta\mathcal L_{\mathrm{aux}},
\qquad \beta\geq0.
\]

Giữ hệ số loss chính bằng 1 để tránh dư thừa một bậc tự do khi tìm kiếm. Nếu nhân **tất cả** hệ số bởi cùng một hằng \(c>0\), gradient của loss tổng cũng nhân \(c\). Với SGD cơ bản, hiệu ứng có thể tương tự đổi learning rate, nhưng với Adam, clipping, weight decay hoặc các thủ tục khác, **không thể giả định hoàn toàn tương đương**.

Đối với hai thành phần sau khi chuẩn hóa, có thể bắt đầu thử các hệ số theo thang logarit, ví dụ:

\[
\beta\in\{0,\ 0.05,\ 0.2,\ 1,\ 5\}.
\]

Đây là **tập ứng viên minh họa** để khám phá mức ảnh hưởng của loss phụ; không có cơ sở để coi một giá trị luôn tối ưu cho mọi bài toán. Nếu tất cả cấu hình đều quá lệch, hãy thu hẹp/mở rộng phạm vi dựa trên số đo ban đầu.

### 5.3. Quy trình lựa chọn

1. **Định nghĩa nhiệm vụ và metric**: accuracy/F1 cho phân loại, MAE/RMSE cho hồi quy, IoU/Dice cho phân đoạn, metric phù hợp với bài toán.
2. **Chuẩn hóa công thức**: kiểm tra reduction, đơn vị của target, mask, phân phối nhãn và xử lý mất cân bằng lớp.
3. **Chạy baseline từng nhiệm vụ**: với \(\beta=0\) cho loss phụ, hiểu rằng head phụ **không có tín hiệu giám sát để học**; có thể cần thêm baseline chỉ loss phụ.
4. **Đo quy mô loss và gradient**: ít nhất ghi từng thành phần và chuẩn gradient có trọng số ở vài bước đầu.
5. **Quét \(\beta\)**: cố định split, preprocessing, kiến trúc, optimizer, số epoch hoặc ngân sách huấn luyện và quy trình đánh giá.
6. **Lặp nhiều seed**: báo metric trung bình và độ phân tán; ưu tiên nghiệm ổn định thay vì chọn run may mắn.
7. **Chọn bằng validation** theo tiêu chí đã đặt trước. Tập test chỉ dùng cho **đánh giá cuối**, không dùng để chỉnh \(\beta\) lặp đi lặp lại.
8. **Giữ lại lịch sử**: lưu Git commit, cấu hình, hệ số, log riêng từng loss, checkpoint và metric.

### 5.4. Không chỉ xem loss tổng

Giả sử một lần huấn luyện cho bảng sau (các số chỉ là **minh họa về cách báo cáo**, không phải kết quả đo từ code trong bài):

| Hệ số \(\beta\) | F1 validation | MAE validation (giây) | Nhận xét |
|---:|---:|---:|---|
| 0 | 0.88 | 8.5 | Không huấn luyện loss phụ; MAE không đáng tin làm baseline cho head hồi quy |
| 0.1 | 0.89 | 3.8 | Có cải thiện cả hai mục tiêu |
| 0.5 | 0.90 | 2.9 | Cân bằng tốt trong điều kiện minh họa |
| 2.0 | 0.86 | 2.3 | Hồi quy tốt hơn nhưng F1 giảm |
| 5.0 | 0.81 | 2.1 | Loss phụ chi phối nhiệm vụ chính |

Nếu yêu cầu tối thiểu F1 là \(0.89\) và mục tiêu còn lại là MAE nhỏ nhất, hệ số \(0.5\) là lựa chọn hợp lệ trong bảng giả định. Nếu ưu tiên duy nhất MAE mà không có ngưỡng F1, có thể đi đến quyết định khác.

**Lưu ý:** không so sánh trực tiếp giá trị \(\mathcal L_{\mathrm{total}}\) giữa hai \(\beta\) khác nhau như thể đó là cùng một đại lượng đánh giá. Mỗi \(\beta\) đã định nghĩa một hàm mục tiêu khác. Để so sánh công bằng, xem metric của từng nhiệm vụ trên **cùng tập validation**.

## 6. Trade-off và cách nhìn Pareto

Một mô hình có thể tốt hơn ở nhiệm vụ A nhưng kém hơn ở nhiệm vụ B. Khi không có cấu hình nào đồng thời tối ưu mọi metric, ta có **đánh đổi (*trade-off*)**.

Với hai loss cần tối thiểu hóa, nghiệm \(\theta_a\) **chi phối** nghiệm \(\theta_b\) nếu:

\[
\mathcal L_1(\theta_a)\leq\mathcal L_1(\theta_b),
\quad
\mathcal L_2(\theta_a)\leq\mathcal L_2(\theta_b),
\]

và ít nhất một bất đẳng thức là nghiêm ngặt. Những nghiệm **không bị nghiệm khác chi phối** tạo thành một tập Pareto trong phạm vi những nghiệm được xét.

Có thể dùng **metric validation** (cùng chiều tối ưu sau quy đổi) để chọn điểm vận hành thực tế. Tổng có trọng số thường tìm các nghiệm theo một cách scalarization, nhưng **không bảo đảm tìm hết mọi nghiệm Pareto**, đặc biệt khi mặt đánh đổi phi lồi.

Trong thực hành:

- Nếu có một mục tiêu bắt buộc đạt ngưỡng an toàn/chất lượng, **lọc theo ngưỡng trước** rồi chọn trong các nghiệm còn lại.
- Nếu cần thỏa nhiều mục tiêu khó, cân nhắc cách tiếp cận tối ưu có ràng buộc hoặc phương pháp multi-objective chuyên biệt.
- Không tuyên bố một \(\beta\) là “tốt nhất” nếu chưa nêu rõ **hàm lợi ích hoặc tiêu chí lựa chọn**.

## 7. Các cách đặt trọng số thích nghi

Hệ số cố định dễ hiểu và là baseline tốt. Tuy nhiên, trong một số bài toán, tốc độ học của các nhiệm vụ thay đổi theo epoch; hệ số thích nghi có thể được cân nhắc.

### 7.1. Uncertainty weighting từ Gaussian likelihood

Xét hồi quy với sai số Gaussian có **phương sai không đổi theo mẫu** \(\sigma^2>0\). Nếu loss bình phương trung bình trên batch là:

\[
\mathcal L_{\mathrm{MSE}}
=\frac1N\sum_i(y_i-\hat y_i)^2,
\]

Gaussian NLL trung bình (bỏ hằng \(\tfrac12\log(2\pi)\)) là:

\[
\mathcal L_{\mathrm{Gauss}}
=
\frac{\mathcal L_{\mathrm{MSE}}}{2\sigma^2}
+\log\sigma.
\]

Đặt \(s=\log\sigma^2\), ta được:

\[
\boxed{
\mathcal L_{\mathrm{Gauss}}
=
\frac12 e^{-s}\mathcal L_{\mathrm{MSE}}
+\frac12s
}.
\]

Nếu \(s\) là một tham số học được, mô hình có thể tự điều chỉnh trọng số hiệu dụng \(e^{-s}/2\). Hạng \(\tfrac12s\) rất quan trọng: **bỏ hạng này sẽ khuyến khích tăng phương sai vô hạn để giảm phần sai số**.

Ví dụ kết hợp loss chính phân loại với loss hồi quy Gaussian:

\[
\mathcal L_{\mathrm{total}}
=
\mathcal L_{\mathrm{CE}}
+\frac12e^{-s}\mathcal L_{\mathrm{MSE}}
+\frac12s.
\]

Hạng hồi quy trên là một dạng weighting có cơ sở likelihood. Nó **không có nghĩa** loss CE và MSE có cùng ý nghĩa thống kê, cũng không tự bảo đảm hai nhiệm vụ được cân bằng hợp lý về chất lượng. Với classification, các công thức uncertainty weighting được đề xuất trong nghiên cứu có giả định/xấp xỉ riêng; không tùy tiện áp dụng chính xác công thức Gaussian cho categorical cross-entropy rồi gọi đó là NLL chuẩn.

Ví dụ PyTorch cho đầu ra hồi quy chuẩn hóa:

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

class CombinedObjective(nn.Module):
    def __init__(self):
        super().__init__()
        self.log_variance = nn.Parameter(torch.tensor(0.0))

    def forward(self, class_logits, class_target, reg_pred, reg_target):
        ce = F.cross_entropy(class_logits, class_target)
        mse = F.mse_loss(reg_pred, reg_target)
        s = self.log_variance
        gaussian_nll_without_constant = 0.5 * (
            torch.exp(-s) * mse + s
        )
        return ce + gaussian_nll_without_constant, ce, mse

objective = CombinedObjective()
# Khi huấn luyện, nhớ đưa objective.parameters() vào optimizer
# cùng với model.parameters(), nếu muốn học log_variance.
```

**Giới hạn thực tế:** nếu residual có thể gần bằng 0, mô hình phương sai tự do có nguy cơ đẩy phương sai về rất nhỏ và gây bất ổn số; có thể cần ràng buộc/hạn chế tham số và kiểm tra calibration. Với nhiều mục tiêu, diễn giải mỗi hệ số bằng bất định chỉ hợp lý nếu giả định likelihood của từng nhiệm vụ phù hợp. Trọng số học được **không thay thế** kiểm tra metric validation.

### 7.2. GradNorm: theo dõi mức đóng góp gradient

Ý tưởng của **GradNorm** là điều chỉnh trọng số dựa trên:

- Chuẩn gradient có trọng số của mỗi loss trên một tập **tham số dùng chung**.
- Tốc độ học tương đối của các nhiệm vụ, thường được đánh giá từ mức giảm loss so với trạng thái ban đầu.

Mục tiêu là tránh trường hợp một nhiệm vụ được tối ưu nhanh trong khi nhiệm vụ khác gần như không tiến triển, bằng cách thay đổi trọng số trong huấn luyện.

Triển khai đúng cần chú ý đạo hàm của trọng số, quy tắc cập nhật, chuẩn hóa hệ số và chi phí tính gradient bổ sung. **Không thể chỉ đặt \(\lambda_k\propto1/\mathcal L_k\) rồi gọi đó là GradNorm**; hai cách khác nhau về mục tiêu.

### 7.3. Xử lý xung đột gradient

Một nhóm phương pháp đa nhiệm tập trung vào **hướng gradient** thay vì chỉ thay hệ số loss. Ví dụ **PCGrad** đề xuất điều chỉnh/projection các gradient khi phát hiện tích vô hướng âm, nhằm giảm xung đột theo quy tắc của thuật toán.

Các phương pháp khác tìm hướng cập nhật theo tiêu chí đa mục tiêu hoặc xấp xỉ một nghiệm Pareto. Chúng có thể hữu ích nhưng tăng độ phức tạp tính toán, nhạy với lựa chọn tham số chung và **không luôn tốt hơn tổng có trọng số**. Phải đo metric nhiệm vụ, chi phí huấn luyện và độ ổn định trên dữ liệu thực tế.

### 7.4. Curriculum và lịch trọng số

Một chiến lược đơn giản là thay đổi hệ số theo thời gian:

\[
\mathcal L_t
=\mathcal L_{\mathrm{main}}+\beta(t)\mathcal L_{\mathrm{aux}}.
\]

Ví dụ, ở giai đoạn đầu có thể đặt \(\beta\) tương đối cao để học biểu diễn cơ sở, sau đó giảm hệ số phụ để tinh chỉnh nhiệm vụ chính; hoặc làm ngược lại tùy thiết kế. Đây là **giả thuyết thực nghiệm**, không có lịch tăng/giảm phổ quát.

Cần ghi lịch \(\beta(t)\) vào cấu hình, log giá trị tại mỗi epoch/step và kiểm soát việc thay lịch cùng lúc với learning rate scheduler nếu muốn phân biệt nguyên nhân cải thiện.

## 8. PyTorch thực hành: encoder chung với phân loại và hồi quy

Bài thực hành minh họa hai nhiệm vụ:

- **Nhiệm vụ A:** phân loại nhị phân từ đặc trưng \(x\), dùng `cross_entropy` trên **logits**.
- **Nhiệm vụ B:** dự đoán một giá trị thực, dùng `smooth_l1_loss` trên target **chuẩn hóa bằng thống kê train**.

Hai head dùng chung encoder MLP. Tổng loss:

\[
\mathcal L
=
\mathcal L_{\mathrm{CE}}
+\beta\mathcal L_{\mathrm{SmoothL1}}.
\]

Mọi dữ liệu đều **tổng hợp, cố định seed** và không cần tải qua mạng. Mã sử dụng CPU để dễ chạy ở nhiều môi trường. Mục đích là học cách lựa chọn hệ số bằng validation, **không giả định trước kết quả metric**.

### 8.1. Thiết kế giao thức

Giữ cố định giữa các cấu hình \(\beta\):

| Yếu tố | Quy tắc |
|---|---|
| Dữ liệu | 2.400 mẫu tổng hợp, 12 đặc trưng |
| Chia dữ liệu | 1.500 train, 450 validation, 450 test |
| Target regression | Chuẩn hóa bằng mean/std **chỉ từ train** |
| Kiến trúc | Encoder chung hai tầng ẩn, hai head |
| Loss | CE + \(\beta\) × Smooth L1 |
| Optimizer | AdamW, learning rate và epoch giữ nguyên |
| Ngẫu nhiên | Cùng seed khởi tạo và thứ tự mini-batch cho mỗi \(\beta\) |
| Chọn hệ số | Xem **validation accuracy** và **MAE ở đơn vị gốc** |
| Test | Giữ nguyên, **không sử dụng để chọn \(\beta\)** |

Dữ liệu phân loại và hồi quy cố ý phụ thuộc vào **các nhóm đặc trưng khác nhau**, nên mô hình có thể cần phân bổ biểu diễn cho hai nhiệm vụ. Trường hợp này không đại diện mọi bài toán đa nhiệm, nhưng giúp quan sát hiện tượng cạnh tranh năng lực học.

### 8.2. Mã hoàn chỉnh

```python
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset

N_SAMPLES = 2400
N_FEATURES = 12
DEVICE = torch.device("cpu")


def make_data():
    gen = torch.Generator().manual_seed(2026)
    x = torch.randn(N_SAMPLES, N_FEATURES, generator=gen)

    # Nhãn phân loại và hồi quy dùng các nhóm đặc trưng khác nhau.
    y_cls = (x[:, 0] + 0.6 * x[:, 1] > 0).long()
    y_reg = (
        2.0 * x[:, 2]
        - 1.3 * x[:, 3]
        + 0.2 * torch.randn(N_SAMPLES, generator=gen)
    )

    order = torch.randperm(N_SAMPLES, generator=gen)
    idx_train = order[:1500]
    idx_val = order[1500:1950]
    idx_test = order[1950:]  # Giữ riêng cho đánh giá cuối.

    # Fit thống kê chỉ trên tập train để tránh data leakage.
    reg_mean = y_reg[idx_train].mean()
    reg_std = y_reg[idx_train].std(unbiased=False).clamp_min(1e-8)
    y_reg_scaled = (y_reg - reg_mean) / reg_std

    train = TensorDataset(
        x[idx_train], y_cls[idx_train], y_reg_scaled[idx_train]
    )
    val = (x[idx_val], y_cls[idx_val], y_reg[idx_val],
           y_reg_scaled[idx_val])

    return train, val, (reg_mean, reg_std), idx_test


class MultiTaskNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(N_FEATURES, 32),
            nn.ReLU(),
            nn.Linear(32, 32),
            nn.ReLU(),
        )
        self.class_head = nn.Linear(32, 2)
        self.reg_head = nn.Linear(32, 1)

    def forward(self, x):
        features = self.encoder(x)
        class_logits = self.class_head(features)
        reg_scaled = self.reg_head(features).squeeze(-1)
        return class_logits, reg_scaled


@torch.no_grad()
def evaluate(model, val, reg_stats):
    x, class_target, reg_raw_target, reg_scaled_target = val
    reg_mean, reg_std = reg_stats

    model.eval()
    logits, reg_scaled_pred = model(x.to(DEVICE))
    class_target = class_target.to(DEVICE)
    reg_scaled_target = reg_scaled_target.to(DEVICE)
    reg_raw_target = reg_raw_target.to(DEVICE)

    reg_raw_pred = reg_scaled_pred * reg_std.to(DEVICE) + reg_mean.to(DEVICE)
    return {
        "val_ce": F.cross_entropy(logits, class_target).item(),
        "val_reg_smooth_l1": F.smooth_l1_loss(
            reg_scaled_pred, reg_scaled_target
        ).item(),
        "val_accuracy": (
            (logits.argmax(1) == class_target).float().mean().item()
        ),
        "val_reg_mae_original_units": (
            (reg_raw_pred - reg_raw_target).abs().mean().item()
        ),
    }


def gradient_diagnostics(model, batch, beta):
    """Đo gradient của từng loss lên shared encoder trước train."""
    x, y_cls, y_reg = batch
    logits, reg_pred = model(x.to(DEVICE))
    cls_loss = F.cross_entropy(logits, y_cls.to(DEVICE))
    reg_loss = F.smooth_l1_loss(reg_pred, y_reg.to(DEVICE))

    shared_params = tuple(model.encoder.parameters())
    g_cls = torch.autograd.grad(
        cls_loss, shared_params, retain_graph=True
    )
    g_reg = torch.autograd.grad(reg_loss, shared_params)

    # Flatten để đo chuẩn và cosine cho cùng tham số encoder.
    flat_cls = torch.cat([g.reshape(-1) for g in g_cls])
    flat_reg = torch.cat([g.reshape(-1) for g in g_reg])
    denom = (flat_cls.norm() * flat_reg.norm()).clamp_min(1e-12)
    return {
        "cls_grad_norm": flat_cls.norm().item(),
        "weighted_reg_grad_norm": (beta * flat_reg.norm()).item(),
        "grad_cosine": (
            torch.dot(flat_cls, flat_reg) / denom
        ).item(),
    }


def train_for_beta(beta, train, val, reg_stats, seed=42):
    # Khởi tạo giống nhau giữa các cấu hình beta.
    torch.manual_seed(seed)
    model = MultiTaskNet().to(DEVICE)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=1e-3, weight_decay=0.0
    )
    loader = DataLoader(
        train,
        batch_size=64,
        shuffle=True,
        num_workers=0,
        generator=torch.Generator().manual_seed(1234),
    )

    # Diagnostic dùng một batch cố định, không thay trọng số.
    fixed_batch = (
        train.tensors[0][:64],
        train.tensors[1][:64],
        train.tensors[2][:64],
    )
    initial_grads = gradient_diagnostics(model, fixed_batch, beta)

    for epoch in range(20):
        model.train()
        sum_ce, sum_reg, count = 0.0, 0.0, 0

        for x, y_cls, y_reg in loader:
            x = x.to(DEVICE)
            y_cls = y_cls.to(DEVICE)
            y_reg = y_reg.to(DEVICE)

            class_logits, reg_scaled_pred = model(x)
            ce = F.cross_entropy(class_logits, y_cls)
            reg = F.smooth_l1_loss(reg_scaled_pred, y_reg)
            total = ce + beta * reg

            optimizer.zero_grad(set_to_none=True)
            total.backward()
            optimizer.step()

            batch_size = x.shape[0]
            sum_ce += ce.item() * batch_size
            sum_reg += reg.item() * batch_size
            count += batch_size

        # Log từng loss không nhân hệ số để đối chiếu giữa beta.
        if epoch in (0, 19):
            print({
                "beta": beta,
                "epoch": epoch + 1,
                "train_ce": sum_ce / count,
                "train_reg": sum_reg / count,
            })

    return {
        "beta": beta,
        "initial_gradients": initial_grads,
        **evaluate(model, val, reg_stats),
    }


def main():
    train, val, reg_stats, idx_test = make_data()
    print("Test samples reserved:", idx_test.numel())

    for beta in (0.0, 0.05, 0.2, 1.0, 5.0):
        print(train_for_beta(beta, train, val, reg_stats))

    # Chọn beta trên validation rồi khóa cấu hình.
    # Chỉ khi đã chọn xong mới dùng test để đánh giá cuối.


if __name__ == "__main__":
    main()
```

### 8.3. Cách đọc kết quả đúng

- `train_ce` và `train_reg` được log **trước khi nhân hệ số**. Điều này cho phép so mức thay đổi từng nhiệm vụ giữa các cấu hình \(\beta\).
- `weighted_reg_grad_norm` biểu diễn \(\beta\|g_{\mathrm{reg}}\|\) ở **trạng thái khởi tạo**, cho biết tầm ảnh hưởng tương đối ban đầu của loss phụ đối với encoder.
- `grad_cosine` giúp xem hai nhiệm vụ có xu hướng hỗ trợ hay xung đột ở batch kiểm tra; số đo này không bảo đảm cả quá trình huấn luyện đều như vậy.
- `val_accuracy` và `val_reg_mae_original_units` là các metric có thể sử dụng để đánh giá trade-off.
- Khi \(\beta=0\), head hồi quy không nhận gradient từ loss hồi quy, nên metric regression chủ yếu phản ánh khả năng dự đoán của head chưa được huấn luyện theo mục tiêu ấy. Đây là **baseline loại bỏ nhiệm vụ phụ**, không phải mô hình hồi quy hoàn chỉnh.

**Giới hạn thực nghiệm:** ví dụ không chạy kiểm thử trên test, không lưu checkpoint và không lặp nhiều seed; đây là mã minh họa cơ chế điều chỉnh loss. Trước khi đưa vào một dự án nghiên cứu, cần bổ sung lưu cấu hình, lịch sử loss, metric và thống kê nhiều seed. Không khẳng định một \(\beta\) cụ thể thắng nếu chưa thực thi và đo.

### 8.4. Nếu cần thêm một metric phụ

Trong segmentation, có thể đo **Dice/IoU** trên validation dù loss huấn luyện là cross-entropy kết hợp Dice loss. Trong detection, theo dõi **mAP**, IoU hoặc chỉ số lỗi định vị bên cạnh loss classification và box regression. Với dữ liệu đếm, theo dõi MAE, deviance hoặc negative log-likelihood phù hợp. **Đừng thay metric nghiệp vụ bằng loss tổng có đơn vị tùy ý**.

## 9. Kết hợp loss trong các bài toán học sâu

| Miền | Các thành phần có thể kết hợp | Rủi ro khi chọn hệ số |
|---|---|---|
| **Ảnh – segmentation** | Cross-entropy pixel + Dice loss | Dice theo lớp và pixel có thang đo khác; lớp vắng mặt, mask và mất cân bằng foreground |
| **Ảnh – detection** | Classification/objectness + box regression/IoU | Số đối tượng dương khác nhau giữa ảnh và batch |
| **Âm thanh – speech** | CTC + loss decoder hoặc loss theo đặc trưng phổ | Các mục tiêu có chuỗi/đơn vị thời gian và cách normalization khác nhau |
| **Văn bản – đa nhiệm** | Phân loại văn bản + dự đoán token + contrastive | Token loss có thể lớn về tổng số phần tử, mask/độ dài câu làm đổi mẫu số |
| **Chuỗi thời gian** | Dự báo giá trị + dự báo biến cố + consistency | MSE phụ thuộc đơn vị; tỷ lệ sự kiện hiếm làm BCE khác thang |
| **Đồ thị** | Nhãn nút + dự đoán cạnh + contrastive | Số cạnh âm/dương, cách lấy mẫu và độ lớn đồ thị gây lệch tầm ảnh hưởng |
| **Mô hình sinh** | Reconstruction + KL divergence | Trọng số KL (ví dụ \(\beta\)-VAE) thay đổi chất lượng tái tạo và cấu trúc biến tiềm ẩn |
| **Physics-informed** | Sai số dữ liệu + residual phương trình + điều kiện biên | Các hạng phụ thuộc đơn vị vật lý, đạo hàm cao và mật độ điểm lấy mẫu |

Mỗi trường hợp là một **thiết kế hàm mục tiêu** cần kiểm định chứ không phải công thức mặc định. Khi dùng một loss đặc thù như Dice, focal hay contrastive, cần biết chính xác cách xử lý mẫu âm/dương, mẫu số, nhiệt độ, smoothing và gradient.

### 9.1. Ví dụ cross-entropy kết hợp Dice loss

Với segmentation nhị phân, giả sử \(p_i\in[0,1]\) là xác suất foreground và \(y_i\in\{0,1\}\):

\[
\operatorname{SoftDice}(p,y)
=
\frac{2\sum_i p_iy_i+\varepsilon}
{\sum_i p_i+\sum_i y_i+\varepsilon},
\qquad\varepsilon>0,
\]

\[
\mathcal L_{\mathrm{Dice}}
=1-\operatorname{SoftDice}(p,y).
\]

Một lựa chọn là:

\[
\mathcal L
=
\mathcal L_{\mathrm{BCE}}
+\lambda_{\mathrm{Dice}}\mathcal L_{\mathrm{Dice}}.
\]

Ở đây BCE thường nhận **logits**, còn Dice cần xác suất \(p=\sigma(z)\). Phải quy định Dice tính **theo từng ảnh rồi mean** hay **trên toàn batch**, cách xử lý ảnh không chứa foreground và cách áp dụng mask. Hai triển khai Dice khác nhau có thể có gradient và thang đo rất khác nhau.

Ví dụ minh họa:

```python
import torch
import torch.nn.functional as F

def bce_plus_soft_dice(logits, target, dice_weight=0.5, eps=1.0):
    # logits và target có cùng shape (B, 1, H, W).
    target = target.float()
    bce = F.binary_cross_entropy_with_logits(logits, target)
    probs = torch.sigmoid(logits)

    # Giảm theo từng ảnh trước, rồi lấy trung bình batch.
    dims = (1, 2, 3)
    overlap = (probs * target).sum(dim=dims)
    mass = probs.sum(dim=dims) + target.sum(dim=dims)
    dice = (2.0 * overlap + eps) / (mass + eps)
    dice_loss = (1.0 - dice).mean()
    return bce + dice_weight * dice_loss, bce, dice_loss
```

Cách viết này giả định target nhị phân hợp lệ và không có pixel cần ignore. Nếu có ignore mask, phải áp dụng thống nhất lên cả BCE và các tổng trong Dice, rồi xử lý trường hợp không có pixel hợp lệ. Không chỉ nhân mask ở loss tổng sau khi đã reduction.

## 10. Những sai lầm dễ mắc

**“Loss nào lớn hơn thì cứ giảm hệ số của loss ấy.”** Không đủ cơ sở. Giá trị loss phụ thuộc đơn vị/reduction và không phản ánh trực tiếp độ lớn hoặc hướng gradient.

**“Trọng số bằng nhau là đóng góp công bằng.”** Không nhất thiết, vì gradient mỗi nhiệm vụ lên encoder có thể chênh rất lớn.

**“Tổng loss thấp hơn là mô hình tốt hơn.”** Không thể so trực tiếp tổng loss khi hệ số hoặc định nghĩa loss khác nhau. Phải xem metric của từng nhiệm vụ trên cùng validation.

**“Có nhiều loss chắc chắn giúp biểu diễn tốt hơn.”** Không. Nhiệm vụ phụ có thể nhiễu, ít nhãn, xung đột gradient hoặc buộc encoder học đặc trưng không phù hợp với mục tiêu chính.

**“Bỏ qua nhãn thiếu bằng cách điền 0.”** Điền 0 rồi tính loss như nhãn thật có thể tạo gradient sai. Phải dùng mask/ignore policy nhất quán.

**“Hệ số học được tự giải quyết mọi cân bằng.”** Trọng số thích nghi có giả định và chi phí riêng, không bảo đảm nghiệm phù hợp tiêu chí nghiệp vụ.

**“Optimizer có weight decay thì luôn tương đương cộng L2 vào loss.”** Không đúng trong nhiều cấu hình optimizer, đặc biệt với decoupled weight decay. Cần phân biệt hạng mục tiêu thực sự đang được tối ưu.

**“Chỉ cần theo dõi gradient một head.”** Xung đột đa nhiệm xảy ra chủ yếu trên tham số chia sẻ; đo gradient head riêng không phản ánh đầy đủ.

**“Một seed tốt là đã tìm được hệ số tốt.”** Không. Kết quả chịu ảnh hưởng khởi tạo, chia dữ liệu, lịch minibatch và độ biến thiên huấn luyện.

**“Cân bằng loss bằng nhau từ epoch đầu đến cuối là tối ưu.”** Cả độ lớn và tốc độ cải thiện của các nhiệm vụ thay đổi theo thời gian, nên phải kiểm tra trade-off và động lực học của quá trình học.

## 11. Bài tập tự kiểm tra

### Bài 1. Tính loss tổng và nhận xét

Một mô hình có \(\mathcal L_A=0.6\), \(\mathcal L_B=4.0\) và \(\mathcal L_{\mathrm{total}}=\mathcal L_A+\beta\mathcal L_B\).

1. Tính tổng khi \(\beta=1\) và \(\beta=0.1\).
2. Việc hai thành phần **sau khi nhân hệ số** gần bằng nhau có đủ chứng minh tác động gradient cân bằng không? Vì sao?

### Bài 2. Reduction và thang gradient

Loss MSE được tính trên tensor shape \((8,16)\). Người thứ nhất dùng `sum()`, người thứ hai dùng `mean()`, các phép khác giống nhau.

1. Hai loss chênh nhau bao nhiêu lần?
2. Gradient theo tham số mô hình chênh hệ số nào?
3. Nếu sửa cách reduction, có nên giữ nguyên hệ số phối hợp với loss khác không?

### Bài 3. Hai hướng gradient

Cho \(g_1=(2,0)\) và \(g_2=(-1,1)\).

1. Tính tích vô hướng và cho biết có xung đột không.
2. Tính \(g_{\mathrm{total}}=g_1+2g_2\).
3. Vì sao chỉ nhìn \(\mathcal L_1,\mathcal L_2\) không đủ giải thích thay đổi hướng cập nhật?

### Bài 4. Chọn hệ số theo metric

Một mô hình phải đạt F1 validation ít nhất \(0.88\) và sau đó muốn MAE nhỏ nhất. Ba cấu hình cho kết quả **giả định**:

| \(\beta\) | F1 validation | MAE validation |
|---:|---:|---:|
| 0.1 | 0.90 | 3.5 |
| 1.0 | 0.89 | 2.6 |
| 5.0 | 0.84 | 1.9 |

Hãy chọn hệ số theo quy tắc đã đề ra và giải thích vì sao không chọn theo MAE đơn thuần.

### Bài 5. Tham số bất định học được

Xét:

\[
\mathcal L(s)=\tfrac12e^{-s}M+\tfrac12s,
\]

với \(M=\mathcal L_{\mathrm{MSE}}>0\) xem là hằng theo \(s\).

1. Tính \(\partial\mathcal L/\partial s\).
2. Giải nghiệm đứng yên theo \(s\).
3. Vì sao bỏ hạng \(\tfrac12s\) gây vấn đề?

### Bài 6. Mask nhãn thiếu

Có năm phần tử loss \((1,5,2,8,4)\) và mask \((1,0,1,0,1)\). Tính loss trung bình trên **phần tử hợp lệ**. Điều gì xảy ra nếu mask toàn 0 và code chia cho tổng mask?

### Gợi ý tự đối chiếu

1. Khi \(\beta=1\), tổng bằng \(0.6+4=4.6\); khi \(\beta=0.1\), tổng bằng \(0.6+0.4=1.0\). Hai thành phần có giá trị gần nhau không chứng minh hai gradient cùng chuẩn hoặc cùng hướng.
2. Có \(8\times16=128\) phần tử. Với cùng giá trị đầu vào, loss `sum` và gradient tương ứng lớn hơn `mean` **128 lần**. Nên xem lại hệ số phối hợp nếu đổi reduction.
3. \(g_1^\top g_2=-2\), có xung đột. \(g_{\mathrm{total}}=(2,0)+2(-1,1)=(0,2)\). Giá trị scalar loss không xác định hướng đạo hàm trong không gian tham số.
4. Chọn \(\beta=1.0\) vì thỏa F1 \(\geq0.88\) và có MAE nhỏ nhất trong các cấu hình hợp lệ. \(\beta=5.0\) không đáp ứng ràng buộc F1.
5. \(\partial\mathcal L/\partial s=\tfrac12(1-e^{-s}M)\). Nghiệm đứng yên \(e^s=M\), hay \(s=\log M\), trong mô hình với \(M>0\). Không có hạng \(s/2\), tăng \(s\) vô hạn làm giảm phần trọng số MSE về 0.
6. Chỉ lấy các phần tử 1, 2, 4: \((1+2+4)/3=7/3\approx2.333\). Mask toàn 0 gây chia cho 0; cần nhánh xử lý không có nhãn hợp lệ.

## 12. Ghi nhớ và checklist thực hành

Trước khi tuyên bố một cách kết hợp nhiều loss là có hiệu quả, hãy kiểm tra:

- **Mục tiêu rõ ràng:** nhiệm vụ chính, nhiệm vụ phụ và metric nghiệp vụ đã xác định.
- **Công thức rõ ràng:** đơn vị, target normalization, reduction, mask và hệ số từng loss đã ghi lại.
- **Gradient được kiểm tra:** chuẩn và hướng gradient trên encoder chung, đặc biệt ở giai đoạn đầu.
- **Thử nghiệm có kiểm soát:** cùng dữ liệu, split, kiến trúc, ngân sách huấn luyện và nhiều seed.
- **Báo cáo riêng từng nhiệm vụ:** không chỉ ghi một số total loss; dùng metric validation và phân tích trade-off.
- **Tránh test leakage:** hệ số được chọn bằng validation, test giữ cho đánh giá cuối.
- **Khả năng tái lập:** lưu cấu hình hiệu lực, trọng số, lịch \(\lambda_k(t)\), phiên bản mã và kết quả từng run.

**Thông điệp trung tâm:** hệ số cân bằng không chỉ điều chỉnh một phép cộng số học; nó định hình **hướng cập nhật của phần biểu diễn được chia sẻ**. Hãy lựa chọn hệ số từ bài toán, kiểm tra thang đo và gradient, rồi xác nhận bằng metric thực nghiệm của từng nhiệm vụ.

