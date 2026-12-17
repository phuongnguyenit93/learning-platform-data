# So sánh Adam, AdamW và SGD theo hội tụ và khả năng tổng quát

Trong học sâu, chọn **optimizer** không chỉ là chọn một dòng mã để cập nhật trọng số. Với cùng kiến trúc, dữ liệu và loss, **SGD**, **Adam** và **AdamW** có thể tạo ra đường học, độ ổn định, nhu cầu tinh chỉnh siêu tham số và chất lượng dự đoán ngoài tập huấn luyện khác nhau. Tuy vậy, không có kết luận đúng cho mọi tình huống rằng “Adam hội tụ nhanh nhất” hay “SGD luôn tổng quát hóa tốt nhất”.

Bài thuộc chương **Tối ưu hóa** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm. Trọng tâm là **cơ chế toán học**, **sự khác nhau giữa regularization ghép vào gradient và weight decay tách rời**, và **cách tổ chức thí nghiệm** để phân biệt hội tụ trên train với chất lượng trên validation/test.

Sau bài này, người học có thể:

1. Giải thích các bước cập nhật tham số của **SGD (có/không momentum)**, **Adam** và **AdamW**.
2. Phân biệt **L2 penalty**, **coupled weight decay** và **decoupled weight decay**; hiểu vì sao Adam và AdamW khác nhau khi có weight decay.
3. Đo **hội tụ theo số bước cập nhật và thời gian**, cùng **khả năng tổng quát** trên dữ liệu chưa dùng để huấn luyện.
4. Đề xuất các siêu tham số và lịch learning rate cần kiểm tra, không áp đặt một cấu hình cho mọi kiến trúc.
5. Chạy và diễn giải một thí nghiệm PyTorch có cùng dữ liệu, khởi tạo, batch order, ngân sách huấn luyện và quy tắc chọn mô hình.

## 1. Tối ưu điều gì, và đo kết quả như thế nào?

Giả sử mô hình có tham số \(\theta\), dự đoán \(f_\theta(x)\), dữ liệu huấn luyện gồm \(N\) ví dụ. Mục tiêu kinh điển là giảm hàm mất mát thực nghiệm:

\[
\mathcal L_{\mathrm{train}}(\theta)
=\frac{1}{N}\sum_{i=1}^{N}
\ell\bigl(f_\theta(x_i),y_i\bigr).
\]

Trong mini-batch training, gradient được ước lượng trên tập con \(B_t\):

\[
g_t=\nabla_\theta
\left[\frac{1}{|B_t|}\sum_{i\in B_t}
\ell\bigl(f_\theta(x_i),y_i\bigr)\right].
\]

Optimizer chuyển \(g_t\) thành bước cập nhật \(\theta_{t+1}\). Nhưng **giảm loss trên train** và **học được quy luật áp dụng tốt cho dữ liệu mới** là hai mục tiêu liên quan nhưng không đồng nhất.

| Khái niệm | Câu hỏi đo lường | Thước đo phù hợp |
|---|---|---|
| **Hội tụ tối ưu (optimization convergence)** | Loss train giảm nhanh và ổn định tới mức nào? | Train loss theo optimizer step; tỷ lệ bước lỗi/NaN |
| **Hiệu quả tính toán** | Mất bao lâu và tốn bao nhiêu tài nguyên để đạt một mức loss/metric? | Wall-clock time, peak memory, throughput |
| **Khả năng tổng quát (generalization)** | Mô hình hoạt động ra sao trên ví dụ chưa dùng học? | Validation/test metric theo nghiệp vụ |
| **Khoảng cách tổng quát (generalization gap)** | Chênh lệch giữa train và validation/test trên **cùng thước đo** là bao nhiêu? | Ví dụ: val MAE trừ train MAE |
| **Tính ổn định** | Kết quả có phụ thuộc quá nhiều vào seed, split và cấu hình không? | Trung bình, độ lệch/độ phân tán nhiều lần chạy |

Khoảng cách train–validation lớn **có thể** báo hiệu overfitting hoặc distribution shift, nhưng không tự giải thích nguyên nhân. Một optimizer đạt train loss thấp hơn có thể có validation tốt hơn, tương đương hoặc kém hơn. Đặc biệt, **test không được dùng để điều chỉnh optimizer hay lựa chọn siêu tham số**.

~~~mermaid
flowchart LR
    D["Dữ liệu train"] --> F["Forward + loss"]
    F --> G["Backward: gradient g_t"]
    G --> O["SGD / Adam / AdamW"]
    O --> P["Tham số mới"]
    P --> F
    P --> V["Validation độc lập"]
    V --> S["Chọn cấu hình / checkpoint"]
    S --> T["Test một lần sau khi chốt"]
~~~

## 2. SGD: cập nhật theo hướng gradient

**Stochastic Gradient Descent (SGD)** trong huấn luyện mini-batch dùng:

\[
\theta_{t+1}=\theta_t-\eta_t g_t,
\]

với \(\eta_t>0\) là **learning rate** tại bước \(t\). Bước cập nhật có hướng ngược với gradient batch hiện tại, cùng một hệ số \(\eta_t\) cho các thành phần tham số nếu không có parameter group riêng.

### 2.1. Điểm mạnh và hạn chế của SGD cơ bản

- Cơ chế dễ giải thích, trạng thái optimizer ít hơn các phương pháp theo dõi moment.
- Không cần lưu hai bộ thống kê thích nghi cho từng phần tử tham số.
- Phụ thuộc mạnh vào **thang gradient** và lựa chọn learning rate. Nếu learning rate lớn, loss có thể dao động hoặc phân kỳ; nếu quá nhỏ, tiến triển chậm.
- Do nhiễu mini-batch và địa hình loss phi lồi, đường học không nhất thiết giảm đều từng bước.

Khi nói “SGD”, cần phân biệt **SGD thuần** và **SGD có momentum**: trong nhiều thí nghiệm thị giác máy tính, cấu hình gọi ngắn gọn là “SGD” thực tế có **momentum** và một lịch giảm learning rate.

### 2.2. Momentum tích lũy hướng cập nhật

Một cách biểu diễn SGD momentum thường gặp:

\[
v_t=\mu v_{t-1}+g_t,\qquad
\theta_{t+1}=\theta_t-\eta_t v_t,
\]

với \(v_0=0\) và \(0\le\mu<1\) (ví dụ \(\mu=0.9\)). Các biến thể cài đặt có thể khác ở cách nhân \(\eta_t\), khởi tạo buffer và xử lý dampening; vì thế nên đọc đúng quy ước của framework.

**Trực giác:** nếu nhiều gradient liên tiếp chỉ gần cùng một hướng, momentum tích lũy chúng để bước đi nhất quán hơn. Nếu gradient đảo chiều liên tục theo một trục, buffer có thể giảm dao động. Nhưng động lượng cũng có thể gây **overshoot** nếu learning rate/momentum không phù hợp.

**Nesterov momentum** điều chỉnh cách ước lượng hướng cập nhật bằng tín hiệu dự kiến ở bước tiếp theo (theo từng quy ước triển khai). Trong PyTorch, có thể bật bằng `SGD(..., momentum=0.9, nesterov=True)` khi các điều kiện tham số được đáp ứng. Đây là một biến thể cần ghi rõ, không nên gộp không phân biệt vào kết quả của momentum thường.

~~~python
import torch

model = torch.nn.Linear(8, 1)
optimizer = torch.optim.SGD(
    model.parameters(),
    lr=0.05,
    momentum=0.9,
    weight_decay=0.0,
)
~~~

**Lưu ý:** `weight_decay` trong SGD chuẩn của PyTorch được cộng vào gradient theo cơ chế regularization kiểu L2, rồi mới được xử lý bởi momentum (nếu có). Vì vậy, khi dùng momentum, nó **không tương đương hoàn toàn** với một phép nhân decay tách rời tham số sau bước cập nhật.

## 3. Adam: learning rate thích nghi theo từng tham số

**Adam** kết hợp hai thống kê lũy thừa mũ của gradient:

- **Moment bậc một** \(m_t\): trung bình động của gradient, mang thông tin gần giống momentum.
- **Moment bậc hai chưa trừ trung bình** \(v_t\): trung bình động của \(g_t^2\), phản ánh quy mô gradient theo từng tọa độ.

Với phép nhân và bình phương theo **từng phần tử tham số**:

\[
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
\]

\[
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
\]

Khi \(m_0=v_0=0\), hai moment ban đầu bị lệch về 0. Adam dùng **bias correction**:

\[
\hat m_t=\frac{m_t}{1-\beta_1^t},
\qquad
\hat v_t=\frac{v_t}{1-\beta_2^t}.
\]

Bước cập nhật cơ bản (chưa xét weight decay):

\[
\theta_{t+1}
=\theta_t-\eta_t\frac{\hat m_t}
{\sqrt{\hat v_t}+\varepsilon}.
\]

Các giá trị thường dùng để **bắt đầu thử nghiệm** là \(\beta_1=0.9\), \(\beta_2=0.999\), \(\varepsilon=10^{-8}\), nhưng không phải tối ưu cho mọi batch, loss, dtype hoặc mô hình.

### 3.1. Vì sao Adam có thể tiến nhanh ở giai đoạn đầu?

Một tọa độ có gradient thường rất lớn sẽ có \(v_t\) lớn, khiến bước cập nhật được chia bởi một mẫu số lớn hơn. Một tọa độ có gradient nhỏ và đều có thể nhận một bước tương đối lớn hơn so với cách dùng cùng learning rate cho tất cả tọa độ như SGD.

Điều này có thể hữu ích khi gradient **khác thang giữa các lớp hoặc embedding**, tín hiệu thưa hoặc mô hình khó điều chỉnh bằng một learning rate SGD duy nhất. Nhưng “adaptive” **không có nghĩa** mọi tọa độ đều có bước nhỏ hơn hay Adam miễn nhiễm với loss bùng nổ: \(\eta_t\), \(\varepsilon\), moment, gradient clipping và dữ liệu vẫn ảnh hưởng mạnh.

Với batch thay đổi, \(v_t\) có quán tính do \(\beta_2\); nó không lập tức khớp độ lớn gradient mới. Vì vậy đổi batch size, chiến lược sampling, weight decay hoặc lịch learning rate có thể thay đổi hiệu quả của Adam.

### 3.2. Đổi lại cần lưu trạng thái optimizer

SGD thuần không cần buffer momentum; SGD có momentum thường lưu một buffer kích thước tương đương tham số. Adam lưu **hai bộ moment** \(m_t,v_t\). Với mô hình lớn, trạng thái này có thể tăng bộ nhớ đáng kể bên cạnh **tham số**, **gradient** và **activation**. Chi phí thực tế còn phụ thuộc dtype, fused/foreach implementation, sharding và framework.

~~~python
optimizer = torch.optim.Adam(
    model.parameters(),
    lr=1e-3,
    betas=(0.9, 0.999),
    eps=1e-8,
    weight_decay=0.0,
)
~~~

## 4. Adam và AdamW khác nhau ở weight decay

Đây là khác biệt quan trọng nhất giữa **Adam** theo cách dùng `weight_decay` ghép vào gradient truyền thống và **AdamW**.

### 4.1. Regularization L2: cộng penalty vào hàm mục tiêu

Với hệ số \(\lambda\ge0\), thêm vào loss:

\[
\mathcal L_{\mathrm{reg}}(\theta)
=\mathcal L_{\mathrm{data}}(\theta)
+\frac{\lambda}{2}\|\theta\|_2^2.
\]

Đạo hàm:

\[
\nabla_\theta\mathcal L_{\mathrm{reg}}
=g_t+\lambda\theta_t.
\]

Nếu **optimizer dùng vector \(g_t+\lambda\theta_t\)** để tính cả moment và phương sai thích nghi, thành phần penalty cũng được đi qua **bộ tiền điều kiện thích nghi**. Đây là kiểu **coupled weight decay**.

Trong SGD **không momentum**, không có adaptive scaling, bước cập nhật với L2:

\[
\theta_{t+1}
=\theta_t-\eta_t(g_t+\lambda\theta_t)
=(1-\eta_t\lambda)\theta_t-\eta_tg_t.
\]

Do đó, với SGD thuần, L2 và một phép decay nhân tham số **có thể tương đương ở một bước** theo cách chọn hệ số. **Sự tương đương này không được chuyển máy móc sang Adam** và cũng cần xét riêng SGD momentum.

### 4.2. Adam với coupled weight decay

Trong dạng Adam truyền thống có L2 đi kèm, gradient được thay bằng:

\[
\tilde g_t=g_t+\lambda\theta_t,
\]

rồi dùng \(\tilde g_t\) để cập nhật \(m_t\), \(v_t\), bias correction và bước adaptive. Vì penalty bị điều chỉnh bởi mẫu số \(\sqrt{\hat v_t}+\varepsilon\), ảnh hưởng giảm độ lớn trọng số **không còn tách biệt khỏi thống kê gradient của bài toán**.

### 4.3. AdamW: tách decay khỏi cập nhật adaptive

AdamW tính moment từ **gradient của loss dữ liệu** \(g_t\), rồi áp dụng bước:

\[
\theta_{t+1}
=(1-\eta_t\lambda)\theta_t
-\eta_t\frac{\hat m_t}{\sqrt{\hat v_t}+\varepsilon}.
\]

Hai thành phần dễ phân biệt:

1. **Decoupled weight decay:** \(-\eta_t\lambda\theta_t\).
2. **Adaptive gradient update:** \(-\eta_t\hat m_t/(\sqrt{\hat v_t}+\varepsilon)\).

Vì vậy AdamW làm cho mục tiêu điều chỉnh **learning rate** và mức **decay** tách biệt hơn so với Adam dùng coupled L2. Tuy nhiên, \(\eta_t\) vẫn xuất hiện trong **cả hai** thành phần, nghĩa là lịch learning rate cũng thay đổi lượng decay mỗi bước.

~~~python
# Với API PyTorch thông dụng:
adam = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=0.01)
adamw = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=0.01)
# Adam truyền thống: ghép thành phần L2 vào gradient.
# AdamW: decay tách rời khỏi bước adaptive.
~~~

Nếu phiên bản framework cung cấp tùy chọn **decoupled weight decay ngay trong Adam**, kết quả phải được diễn giải theo **cấu hình thực** thay vì chỉ dựa vào tên optimizer. Trong bài này, “Adam” là biến thể **coupled L2**, “AdamW” là biến thể **decoupled**.

### 4.4. Một bước cập nhật bằng tay

Giả sử tham số vô hướng \(\theta_0=1\), gradient loss dữ liệu \(g_1=2\), learning rate \(\eta=0.1\), decay \(\lambda=0.1\). Giả sử moment khởi đầu bằng 0, đây là bước Adam đầu tiên và \(\varepsilon\) rất nhỏ so với \(|g|\).

| Phương pháp | Phép tính | Tham số sau một bước |
|---|---|---:|
| SGD + L2, **không momentum** | \(1-0.1(2+0.1\times1)\) | **0.79** |
| Adam + coupled L2 | Gradient đưa vào Adam là 2.1; ở bước đầu, cập nhật adaptive xấp xỉ \(0.1\) | **≈ 0.90** |
| AdamW | Decay \(0.1\times0.1\times1=0.01\), cập nhật adaptive xấp xỉ \(0.1\) | **≈ 0.89** |

Ở bước đầu, bias correction làm cho \(\hat m_1\approx g_1\), \(\hat v_1\approx g_1^2\); vì vậy cập nhật Adam có độ lớn xấp xỉ \(\eta\) khi \(|g_1|\gg\varepsilon\). Ví dụ này minh họa **cách áp dụng decay**, không chứng minh optimizer nào hội tụ hay tổng quát tốt hơn trên mạng thật.

**Quan trọng:** cùng một giá trị `weight_decay=0.01` trong Adam, AdamW và SGD **không bảo đảm mức regularization thực tế tương đương**. Muốn so sánh công bằng, cần điều chỉnh siêu tham số bằng validation hoặc thiết kế thí nghiệm cô lập khác biệt cơ chế.

## 5. Bảng tổng quan ba phương pháp

| Tiêu chí | SGD / SGD + momentum | Adam (coupled L2) | AdamW (decoupled decay) |
|---|---|---|---|
| Hướng cập nhật | Gradient batch, có thể được tích lũy bằng momentum | Moment bậc một và hai của gradient đã gồm thành phần L2 nếu bật | Moment bậc một và hai của gradient loss, decay tách riêng |
| Learning rate | Một hệ số cho các tham số trong cùng group | Điều chỉnh mức cập nhật theo từng tọa độ thông qua moment bậc hai | Tương tự Adam |
| Trạng thái phụ | Không có (SGD thuần) hoặc buffer momentum | Hai bộ moment trên tham số | Hai bộ moment trên tham số |
| Weight decay | Thường là L2 cộng vào gradient, đi qua momentum nếu có | L2 cộng vào gradient và đi qua adaptive scaling | Nhân co tham số tách khỏi adaptive scaling |
| Độ nhạy LR | Thường cần chọn LR và schedule cẩn thận | Vẫn cần LR/schedule phù hợp, có thể thuận tiện ở khởi đầu | Tương tự Adam, cần tune thêm decay |
| Tốc độ giảm train loss | Có thể chậm hơn dưới cấu hình không phù hợp | Có thể nhanh ở giai đoạn đầu; không bảo đảm mọi bài | Thường tương tự Adam nhưng có thể khác khi bật decay |
| Khả năng tổng quát | Có thể rất tốt khi tune đúng, không phải định lý luôn vượt Adam | Phụ thuộc bài toán và regularization | Có thể thuận lợi hơn Adam coupled L2, không bảo đảm luôn thắng |
| Nơi thường thử | CNN, mô hình ảnh; baseline đơn giản | MLP, embedding, Transformer và bài toán gradient khác thang | Phổ biến khi cần adaptive optimizer với decoupled decay |

Các nhận định là **khuynh hướng hoặc động cơ thiết kế**, không phải thứ hạng cố định. Bộ siêu tham số, kích thước batch, kiến trúc, chuẩn hóa, lịch học và ngân sách tính toán có thể làm đổi thứ tự kết quả.

## 6. Hội tụ nhanh theo bước khác hội tụ nhanh theo thời gian

Một optimizer có thể cần **ít bước cập nhật** để đạt loss mục tiêu, nhưng mỗi bước tốn thời gian hoặc bộ nhớ hơn. Ngược lại, một thuật toán đơn giản có thể thực thi rất nhanh ở một kích thước mô hình nhất định.

Khi đo, nên dùng **hai trục hoành**:

1. **Optimizer steps hoặc số mẫu đã xử lý** để đánh giá hiệu quả tối ưu trên cùng lượng tín hiệu dữ liệu.
2. **Thời gian thực (wall-clock)** để đánh giá hiệu quả tài nguyên, trong cùng phần cứng và cấu hình chạy.

Với GPU, cần **warm-up benchmark**, đồng bộ khi đo thời gian nơi thích hợp, và giữ cùng mixed precision, batch size, data loader, chế độ compile/fused. Nếu không, chênh lệch có thể phản ánh overhead truyền dữ liệu hoặc kernel thay vì bản chất optimizer.

Không nên so “50 epochs Adam” với “100 epochs SGD” rồi kết luận chỉ dựa vào loss cuối. Một phép so sánh rõ ràng cần công bố **số bước**, **số mẫu đã đi qua**, **LR schedule**, **thời gian**, **bộ nhớ** và tiêu chí dừng. Nếu dùng early stopping, phải ghi checkpoint được chọn theo validation và số bước tương ứng.

## 7. Khả năng tổng quát: vì sao không có người thắng tuyệt đối?

Trong mạng sâu, loss không lồi và quá trình tối ưu chịu ảnh hưởng từ khởi tạo, nhiễu mini-batch, dữ liệu tăng cường, dropout, normalization và lịch learning rate. Các optimizer có thể đi tới các vùng tham số khác nhau, nhưng **không thể suy ra chất lượng tổng quát chỉ từ độ lớn train loss** hoặc một mô tả đơn giản về “độ phẳng” của cực tiểu.

Một số tình huống cần phân biệt:

- **Adam giảm train loss nhanh hơn, validation ngang hoặc kém hơn:** có thể do hiệu ứng regularization, lịch học, overfitting hoặc chưa tune thích hợp.
- **SGD đạt validation tốt hơn ở cuối lịch dài:** có thể là một kết quả thực nghiệm có giá trị trên cấu hình đó, **không chứng minh** SGD thắng trên mọi tác vụ.
- **AdamW hơn Adam khi có decay:** có thể do decay tách khỏi thích nghi moment phù hợp hơn, nhưng mức lợi ích còn tùy bài toán, LR và decay.
- **Cả ba đạt train rất tốt, test giảm:** có thể vấn đề chính nằm ở rò rỉ dữ liệu, phân bố train/test khác nhau, nhãn nhiễu hoặc overfitting; đổi optimizer không thay thế kiểm tra dữ liệu.

Để nói một phương pháp **tổng quát hóa tốt hơn**, cần giữ test độc lập và báo metric đúng bài toán (accuracy/F1 cho phân loại, MAE/RMSE cho hồi quy, AP/IoU cho phát hiện hoặc segmentation, và thước đo cho chuỗi/đồ thị). Nếu thay optimizer cùng lúc với augmentation, kiến trúc và LR schedule, không thể quy toàn bộ khác biệt cho optimizer.

## 8. Siêu tham số và lịch learning rate cần khảo sát

| Thành phần | Có ở đâu? | Tác động cần kiểm chứng |
|---|---|---|
| **Learning rate \(\eta\)** | Cả ba | Quy mô cập nhật; quá cao dễ bất ổn, quá thấp học chậm |
| **Momentum \(\mu\)** | SGD momentum | Tích lũy hướng gradient, có thể giảm dao động hoặc tăng overshoot |
| **\(\beta_1\)** | Adam, AdamW | Quán tính moment bậc một |
| **\(\beta_2\)** | Adam, AdamW | Quán tính độ lớn gradient bình phương |
| **\(\varepsilon\)** | Adam, AdamW | Ổn định số và ảnh hưởng bước cập nhật ở tọa độ có moment bậc hai nhỏ |
| **Weight decay \(\lambda\)** | Cả ba, nhưng cách áp khác | Co tham số/regularization; không cùng hiệu quả với cùng trị số |
| **Batch size** | Cả ba | Nhiễu gradient, số bước/epoch, throughput, bộ nhớ |
| **Learning-rate schedule** | Cả ba | Warm-up, giảm dần, cosine, step decay; ảnh hưởng hội tụ cuối |
| **Gradient clipping** | Cả ba | Giới hạn gradient quá lớn, hữu ích với chuỗi hoặc loss không ổn định |

### 8.1. Learning-rate schedule

SGD có thể hưởng lợi từ **learning rate ban đầu phù hợp**, sau đó giảm theo step hoặc cosine để tinh chỉnh vùng nghiệm. Adam/AdamW cũng thường được phối hợp với **warm-up** hoặc lịch giảm học, đặc biệt trong mô hình lớn. Tuy vậy, không có quy tắc “SGD cần schedule còn Adam thì không”.

Ví dụ một lịch **cosine annealing** trong PyTorch:

~~~python
optimizer = torch.optim.AdamW(
    model.parameters(), lr=3e-4, weight_decay=0.01
)
scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
    optimizer, T_max=100
)
for epoch in range(100):
    # train_one_epoch(...) tự chạy forward/backward/optimizer.step().
    train_one_epoch(model, optimizer, train_loader)
    scheduler.step()  # Ở đây T_max được hiểu theo số lần step mỗi epoch.
~~~

Đoạn trên là **mẫu cấu trúc**: các tên `train_one_epoch` và `train_loader` cần được định nghĩa trong dự án thật. Nếu gọi scheduler mỗi **batch** thay vì mỗi epoch, cần đặt `T_max` theo tổng số **batch steps**, không giữ nguyên số 100 mà không giải thích.

### 8.2. Gradient clipping không thay đổi định nghĩa optimizer

Gradient clipping thường được gọi sau `loss.backward()` và trước `optimizer.step()`:

~~~python
optimizer.zero_grad(set_to_none=True)
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
~~~

Clipping làm thay đổi gradient đi vào optimizer và do đó cả moment của Adam/AdamW; nếu chỉ bật clipping cho một optimizer, bạn đã thay đổi **hai yếu tố** trong thí nghiệm. Khi dùng AMP với gradient scaling, phải **unscale gradient trước clipping**. Thứ tự thực thi cần thống nhất trong mọi biến thể.

## 9. Weight decay nên áp dụng cho tham số nào?

Trong nhiều kiến trúc, mọi tham số **không có cùng vai trò**. Ma trận trọng số của lớp Linear hoặc convolution thường là đối tượng được xem xét regularize, trong khi **bias**, các hệ số **scale/shift của normalization** hoặc tham số có cấu trúc đặc biệt có thể được để **không decay** theo quy ước của kiến trúc.

Một mẫu tạo **parameter groups** cho AdamW:

~~~python
import torch

def adamw_with_parameter_groups(model, lr=3e-4, weight_decay=0.01):
    decay, no_decay = [], []
    for name, parameter in model.named_parameters():
        if not parameter.requires_grad:
            continue
        if parameter.ndim >= 2:
            decay.append(parameter)
        else:
            no_decay.append(parameter)

    return torch.optim.AdamW(
        [
            {"params": decay, "weight_decay": weight_decay},
            {"params": no_decay, "weight_decay": 0.0},
        ],
        lr=lr,
    )
~~~

Quy tắc `ndim >= 2` là **heuristic minh họa** giúp tách nhiều ma trận trọng số và các vector bias/norm. Nó **không phải tiêu chuẩn cho mọi mô hình**: embedding, tham số học có ý nghĩa vật lý, positional embedding, tensor low-rank hoặc các cấu trúc tùy chỉnh có thể cần chính sách riêng. Trong dự án thật nên rà soát danh sách tên tham số của từng nhóm và bảo đảm **không bỏ sót hoặc cho một tham số vào hai nhóm**.

Vì vậy, khi so sánh Adam với AdamW, không chỉ báo “weight_decay = 0.01”, mà còn báo **nhóm tham số nào thực sự bị decay**. Một thí nghiệm đổi từ “decay mọi tham số” sang “chỉ decay weight matrix” đồng thời với thay optimizer sẽ khó phân biệt nguồn gốc cải thiện.

### Khi nào weight decay không đồng nghĩa với tăng độ chính xác?

Weight decay có thể giúp hạn chế tham số tăng quá lớn và làm mô hình ít phụ thuộc vào một số cách khớp dữ liệu train, nhưng **không bảo đảm giảm overfitting**. Nếu mạng vốn underfit, decay quá mạnh có thể làm cả train và validation kém đi. Nếu trọng số đi qua normalization hoặc các phép biến đổi có tính bất biến theo thang, ảnh hưởng của decay còn phức tạp hơn trực giác “trọng số nhỏ luôn tốt”.

## 10. Thí nghiệm PyTorch: so sánh SGD, Adam và AdamW

Thí nghiệm dưới đây sử dụng **dữ liệu hồi quy phi tuyến tổng hợp**, không giả định hiệu suất nào là kết quả thực tế. Chúng ta cố định kiến trúc, phép chia dữ liệu, phép chuẩn hóa, khởi tạo, thứ tự mini-batch và ngân sách **80 epoch** trong mỗi lần chạy.

Ta khảo sát hai câu hỏi riêng:

1. **Không có decay:** SGD momentum so với Adam và AdamW có `weight_decay=0`; Adam và AdamW gần như cùng quy tắc cập nhật trong điều kiện này (sai khác nhỏ có thể xuất phát từ triển khai số).
2. **Có decay:** Adam dùng coupled L2 so với AdamW dùng decoupled decay, với cùng learning rate và cùng hệ số `weight_decay` để quan sát khác biệt cơ chế. Cùng một hệ số **không bảo đảm** mức regularization tương đương.

Các learning rate dưới đây là **cấu hình ban đầu minh họa**; phép so sánh nghiêm túc cần thêm ngân sách tune learning rate/decay cho mỗi phương pháp.

### 10.1. Tạo và chia dữ liệu trước khi fit thống kê

~~~python
import copy
import torch
from torch import nn

rng = torch.Generator().manual_seed(2026)
n = 3000

# Dữ liệu tổng hợp độc lập: 8 đặc trưng và một nhãn liên tục.
X = torch.randn(n, 8, generator=rng)
noise = 0.10 * torch.randn(n, 1, generator=rng)
y = (
    0.8 * torch.sin(X[:, 0:1])
    + 0.6 * X[:, 1:2] * X[:, 2:3]
    + 0.25 * X[:, 3:4].square()
    - 0.7 * X[:, 4:5]
    + noise
)

X_train, X_val, X_test = X[:2100], X[2100:2550], X[2550:]
y_train, y_val, y_test = y[:2100], y[2100:2550], y[2550:]

# Thống kê chỉ được fit từ train.
x_mean = X_train.mean(dim=0, keepdim=True)
x_scale = X_train.std(dim=0, correction=0, keepdim=True).clamp_min(1e-6)
y_mean = y_train.mean(dim=0, keepdim=True)
y_scale = y_train.std(dim=0, correction=0, keepdim=True).clamp_min(1e-6)

def normalize_x(value):
    return (value - x_mean) / x_scale

def normalize_y(value):
    return (value - y_mean) / y_scale

def inverse_y(value):
    return value * y_scale + y_mean

Xt, Xv, Xh = map(normalize_x, (X_train, X_val, X_test))
yt, yv = normalize_y(y_train), normalize_y(y_val)

assert Xt.shape == (2100, 8) and yt.shape == (2100, 1)
assert Xv.shape == (450, 8) and Xh.shape == (450, 8)
~~~

Các ví dụ trong bộ tổng hợp được lấy từ phân bố cố định; vì vậy chia theo khoảng chỉ số không có dụng ý mô phỏng biến thiên thời gian. Nếu thay bằng dữ liệu thật có thứ tự thời gian, cùng bệnh nhân/khách hàng, cùng thiết bị hoặc các cửa sổ chồng lấn, cần thiết kế **time/group split** phù hợp và ngăn rò rỉ giữa train/validation/test.

### 10.2. Cùng một mạng và cùng các mini-batch

~~~python
def make_model():
    return nn.Sequential(
        nn.Linear(8, 64), nn.ReLU(),
        nn.Linear(64, 32), nn.ReLU(),
        nn.Linear(32, 1),
    )

configs = [
    {"name": "SGD_momentum",    "kind": "sgd",   "lr": 0.02,  "wd": 0.0},
    {"name": "Adam_no_decay",   "kind": "adam",  "lr": 0.003, "wd": 0.0},
    {"name": "AdamW_no_decay",  "kind": "adamw", "lr": 0.003, "wd": 0.0},
    {"name": "Adam_coupled",    "kind": "adam",  "lr": 0.003, "wd": 0.01},
    {"name": "AdamW_decoupled", "kind": "adamw", "lr": 0.003, "wd": 0.01},
]

def make_optimizer(model, cfg):
    if cfg["kind"] == "sgd":
        return torch.optim.SGD(
            model.parameters(), lr=cfg["lr"],
            momentum=0.9, weight_decay=cfg["wd"]
        )
    if cfg["kind"] == "adam":
        return torch.optim.Adam(
            model.parameters(), lr=cfg["lr"],
            betas=(0.9, 0.999), weight_decay=cfg["wd"]
        )
    return torch.optim.AdamW(
        model.parameters(), lr=cfg["lr"],
        betas=(0.9, 0.999), weight_decay=cfg["wd"]
    )
~~~

Để so riêng **SGD và các phương pháp adaptive**, hai learning rate 0.02 và 0.003 **không phải cùng một phép đo độ lớn cập nhật**. Chúng chỉ là các giá trị khởi đầu thuộc những vùng thường thử tương ứng. Muốn so ai đạt khả năng tốt nhất trong một ngân sách tối ưu, cần cho từng optimizer **cơ hội tune learning rate và schedule với ngân sách công bằng**.

### 10.3. Một lần huấn luyện, ghi lại đường loss và chọn checkpoint

~~~python
def run_experiment(cfg, seed=123):
    # Cùng seed -> cùng tham số khởi tạo giữa các cấu hình.
    torch.manual_seed(seed)
    model = make_model()
    optimizer = make_optimizer(model, cfg)
    loss_fn = nn.MSELoss()

    # Cùng thứ tự xáo trộn train giữa các cấu hình có cùng seed.
    batch_rng = torch.Generator().manual_seed(10_000 + seed)
    history = []
    best_val = float("inf")
    best_state = None
    best_epoch = None

    for epoch in range(80):
        model.train()
        for ids in torch.randperm(
            len(Xt), generator=batch_rng
        ).split(64):
            pred = model(Xt[ids])
            loss = loss_fn(pred, yt[ids])
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            train_mse = loss_fn(model(Xt), yt).item()
            val_mse = loss_fn(model(Xv), yv).item()
        history.append({
            "epoch": epoch + 1,
            "train_mse": train_mse,
            "val_mse": val_mse,
        })

        if val_mse < best_val:
            best_val = val_mse
            best_state = copy.deepcopy(model.state_dict())
            best_epoch = epoch + 1

    assert best_state is not None
    model.load_state_dict(best_state)
    return {
        "model": model,
        "best_val_mse": best_val,
        "best_epoch": best_epoch,
        "history": history,
    }


results = {}
for cfg in configs:
    item = run_experiment(cfg, seed=123)
    results[cfg["name"]] = item
    print(
        cfg["name"],
        "best epoch =", item["best_epoch"],
        "validation MSE (normalized) =", round(item["best_val_mse"], 5),
    )
~~~

Trong ví dụ trên, mỗi phương án có cùng **số epoch tối đa**, cùng batch size, cùng khởi tạo và cùng thứ tự batch; checkpoint chọn theo validation. Mẫu không có BatchNorm/Dropout nên sự khác nhau giữa `train()` và `eval()` không tác động tới cách tính forward; ở mô hình có các module này, cần đặc biệt dùng đúng chế độ khi đo metric.

**Không đọc test trong vòng tìm cấu hình.** `results` giữ lại lịch sử và checkpoint để có thể dựng đồ thị train/validation MSE theo epoch. Nếu thấy train MSE của một optimizer thấp nhanh hơn nhưng validation MSE không cải thiện tương ứng, đó là bằng chứng cụ thể rằng tốc độ học trên train không đủ xác định phương án được chọn.

### 10.4. Chốt cấu hình bằng validation, rồi mới mở test

~~~python
# Chỉ dùng validation để chọn trong các cấu hình đã định trước.
selected_name = min(
    results, key=lambda name: results[name]["best_val_mse"]
)
selected = results[selected_name]
chosen_model = selected["model"]

chosen_model.eval()
with torch.no_grad():
    predicted_test = inverse_y(chosen_model(Xh))
    test_mae = (predicted_test - y_test).abs().mean().item()
    test_rmse = (
        (predicted_test - y_test).square().mean().sqrt().item()
    )

print("Chọn theo validation:", selected_name)
print("Test MAE (đơn vị nhãn gốc):", round(test_mae, 5))
print("Test RMSE (đơn vị nhãn gốc):", round(test_rmse, 5))
~~~

Mã **không khẳng định trước** cấu hình được chọn hay các chỉ số, vì cần chạy mới biết kết quả. Đây là **một seed** trên dữ liệu tổng hợp; nó chỉ minh họa một quy trình có thể lặp lại, chưa đủ để kết luận tổng quát giữa các optimizer.

Để so sánh chuyên sâu, nên chạy **nhiều seed**, thử tập learning rate/schedule/decay hợp lý riêng cho mỗi phương pháp, và đo thêm wall-clock, peak memory. Nếu tối ưu theo chất lượng tại một giới hạn thời gian, phải dùng **ngân sách wall-clock công bằng**, không chỉ số epoch. Giới hạn khả năng tổng quát hóa cần được đánh giá trên **test độc lập** theo phân bố triển khai.

### 10.5. Vẽ đường hội tụ từ lịch sử

Nếu có Matplotlib, bạn có thể khảo sát trực quan diễn tiến loss:

~~~python
import matplotlib.pyplot as plt

plt.figure(figsize=(9, 5))
for name, item in results.items():
    val_curve = [row["val_mse"] for row in item["history"]]
    plt.plot(range(1, len(val_curve) + 1), val_curve, label=name)

plt.xlabel("Epoch")
plt.ylabel("Validation MSE (trên nhãn chuẩn hóa)")
plt.title("So sánh đường học của các cấu hình optimizer")
plt.yscale("log")
plt.legend()
plt.grid(alpha=0.2)
plt.show()
~~~

Đồ thị này dùng **epoch** làm trục hoành, chưa phải thời gian chạy. Muốn so sánh tính hiệu quả trên phần cứng, cần đo **cả thời gian thực**. Đồng thời nên vẽ **train MSE** trên đồ thị riêng hoặc lưu bảng để kiểm tra cách khoảng cách train–validation thay đổi.

## 11. Cách đọc đường hội tụ mà không kết luận vội

Một thí nghiệm optimizer thường tạo ra ba loại diễn tiến:

**Tình huống A — Train và validation cùng giảm nhanh.** Điều này cho thấy phương pháp đang học có hiệu quả ở giai đoạn quan sát. Vẫn cần nhìn xem validation đã ổn định chưa và chi phí thực tế ra sao; **tốc độ đầu kỳ** không đủ chứng minh chất lượng sau cùng.

**Tình huống B — Train tiếp tục giảm nhưng validation tăng.** Có thể đã overfit, hoặc có thay đổi phân bố hay nhiễu. Chọn checkpoint theo validation và kiểm tra regularization, lượng dữ liệu, augmentation, early stopping. Không mặc định đổi Adam sang SGD là giải pháp.

**Tình huống C — Train loss giảm rất chậm hoặc dao động mạnh.** Có thể learning rate chưa phù hợp, gradient bùng nổ, khởi tạo, normalization, loss scaling hoặc thông tin dữ liệu không đủ. Cần xem gradient norm và learning rate thực tế trước khi kết luận “optimizer kém”.

**Tình huống D — Hai phương pháp có train loss gần nhau nhưng validation khác nhau.** Chênh lệch có thể gắn với implicit bias của quá trình cập nhật, regularization và đường học; cần nhiều seed và kiểm định để biết khác biệt có ổn định không.

### Kiểm tra trạng thái optimizer và gradient

Khi debug, những thông tin sau đặc biệt hữu ích:

~~~python
# Sau loss.backward(), trước optimizer.step():
total_sq = 0.0
for p in model.parameters():
    if p.grad is not None:
        total_sq += p.grad.detach().float().square().sum().item()
grad_l2 = total_sq ** 0.5

learning_rates = [group["lr"] for group in optimizer.param_groups]
print("Gradient L2 norm:", grad_l2)
print("Learning rates:", learning_rates)
~~~

Đoạn trên chỉ là phép kiểm tra **norm toàn cục**, không đủ để biết một lớp cụ thể bị mất gradient. Nếu gặp vấn đề, hãy theo dõi thêm norm theo lớp, tỷ lệ gradient bằng 0, hiện tượng NaN/Inf, phân bố activation và phần tử parameter có grad `None`.

Đừng dựa vào **độ lớn tuyệt đối của training loss** để so hai thí nghiệm có cách giảm loss, label smoothing, trọng số lớp, batch size hoặc loss scaling khác nhau. So sánh loss chỉ có ý nghĩa khi định nghĩa và reduction thực sự nhất quán.

## 12. Lựa chọn theo kiến trúc và dạng dữ liệu

Mục tiêu là tạo điểm khởi đầu hợp lý, không phải bảng xếp hạng chung:

| Bài toán / kiến trúc | Phương án đáng thử đầu tiên | Điều cần đo |
|---|---|---|
| **MLP cho dữ liệu dạng bảng** | AdamW hoặc Adam; thêm SGD momentum làm đối chứng | MAE/RMSE, ổn định theo seed, chi phí tune |
| **CNN cho ảnh** | SGD momentum + LR schedule và AdamW | Accuracy, mAP, tốc độ hội tụ, tổng thời gian |
| **Transformer cho văn bản** | AdamW với warm-up và LR schedule phù hợp | Loss/metric validation, ổn định gradient, bộ nhớ |
| **Âm thanh** | AdamW/Adam hoặc SGD theo encoder | Metric phát hiện/phân loại, độ trễ, tỷ lệ nhãn hiếm |
| **Chuỗi thời gian** | AdamW/Adam và SGD nếu phù hợp | Sai số theo chân trời, drift, ổn định qua cửa sổ thời gian |
| **GNN và học biểu diễn đồ thị** | Adam/AdamW; khảo sát SGD khi hợp lý | Metric theo nút/cạnh, cách lấy mẫu neighbor/negative, độ ổn định |
| **Fine-tuning mô hình tiền huấn luyện** | Optimizer/lịch LR được kiểm chứng cho kiến trúc, thường có AdamW | LR theo nhóm tham số, quên kiến thức cũ, quá khớp dữ liệu nhỏ |

Trong mô hình đã tiền huấn luyện, chọn optimizer còn liên quan đến **learning rate cho backbone và head**, số tầng được đóng băng, decay với normalization/embedding và việc dùng lại các thiết lập từng được kiểm chứng. Không nên thay nguyên cấu hình huấn luyện chỉ vì một optimizer cho đường loss ban đầu đẹp hơn.

### Không để optimizer che giấu vấn đề dữ liệu

- **Ảnh:** dữ liệu augment có thể đổi phân bố batch, làm thay đổi gradient; phải dùng cùng augmentation khi so sánh.
- **Âm thanh:** một sự kiện được cắt thành nhiều frame gần giống có thể làm số mẫu hiệu dụng thấp hơn số hàng.
- **Văn bản:** padding, masking và độ dài chuỗi ảnh hưởng loss reduction; phải giữ cùng cách chuẩn hóa loss.
- **Chuỗi thời gian:** chia ngẫu nhiên các cửa sổ chồng lấn có thể khiến validation lạc quan bất kể optimizer.
- **Đồ thị:** negative sampling và neighborhood sampling làm đổi phân bố batch; cần giữ quy tắc giống nhau, đánh giá trên đúng đồ thị/thời điểm.

Chất lượng tổng quát có thể bị chi phối chủ yếu bởi **đơn vị quan sát, rò rỉ thông tin, chất lượng nhãn và phép chia dữ liệu**, không phải bởi tên optimizer.

## 13. Thiết kế so sánh thực nghiệm có giá trị

Có ít nhất hai câu hỏi thí nghiệm khác nhau. Cần chọn một hoặc trình bày tách biệt.

### Thí nghiệm A — So cơ chế cập nhật trong điều kiện được kiểm soát

Giữ cố định:

1. **Cùng data split**, pipeline và cách fit thống kê tiền xử lý.
2. **Cùng model, khởi tạo và thứ tự mini-batch** ở mỗi seed.
3. **Cùng định nghĩa loss**, batch size, clipping, precision và ngân sách bước cập nhật.
4. Khi muốn cô lập khác biệt giữa **Adam và AdamW**, so cả `weight_decay=0` rồi đến những giá trị decay khác 0; ghi rõ Adam có dùng coupled L2 hay không.
5. Lưu loss/metric theo **optimizer step** và theo **thời gian chạy**; công bố learning rate, decay, betas, momentum và schedule.

Thí nghiệm này trả lời “các quy tắc cập nhật khác nhau như thế nào dưới những điều kiện cụ thể?”, nhưng không nhất thiết cho biết **optimizer tối ưu nhất sau khi tune**.

### Thí nghiệm B — So chất lượng tốt nhất với ngân sách tune công bằng

Cho từng optimizer một không gian tìm kiếm LR, weight decay, schedule và các tham số riêng **hợp lý**. Cố định ngân sách tìm kiếm (ví dụ cùng số lần thử hoặc cùng thời gian CPU/GPU), cùng validation protocol và cùng tiêu chí chọn. Sau đó mới so chất lượng/chi phí của **cấu hình tốt nhất trong ngân sách ấy**.

Nếu cho AdamW 40 lần tune nhưng SGD chỉ một learning rate tùy ý, kết luận AdamW vượt SGD có thể chỉ phản ánh **chênh lệch ngân sách điều chỉnh siêu tham số**.

### Bảng đề xuất cho báo cáo

| Trường cần báo | Vì sao cần |
|---|---|
| Optimizer và biến thể | Phân biệt SGD thuần/momentum/Nesterov, Adam coupled, AdamW decoupled |
| LR đầu, schedule và warm-up | Thứ tự hội tụ thay đổi mạnh theo lịch |
| Momentum/betas/epsilon | Làm rõ các thống kê tích lũy |
| Weight decay và parameter groups | Tránh so cùng trị số nhưng chính sách regularization khác |
| Batch size, gradient accumulation, clipping | Làm rõ số bước và gradient hiệu dụng |
| Seed, số lần lặp, phép chia dữ liệu | Kiểm tra độ ổn định và tính độc lập |
| Best validation epoch/step | Biết checkpoint được chọn từ đâu |
| Train metric tại best checkpoint | Có cơ sở xem generalization gap |
| Validation/test metric | Đo chất lượng ngoài train, tránh chọn từ test |
| Wall-clock, throughput, peak memory | Đo hiệu quả triển khai/training |

Nếu báo cáo một số trung bình qua nhiều seed, cần nêu **số lần chạy**, **cách tính độ biến thiên** và điều kiện mà mỗi seed được dùng. Khi test có ít mẫu hoặc biến động lớn theo thời gian, nên tính thêm khoảng tin cậy phù hợp với **đơn vị quan sát độc lập**, thay vì xem mọi cửa sổ hoặc pixel như các quan sát độc lập.

## 14. Những nhầm lẫn thường gặp

| Nhận định hoặc dấu hiệu | Vấn đề | Hướng xử lý |
|---|---|---|
| “Adam luôn hội tụ nhanh hơn SGD.” | Không đúng cho mọi mục tiêu, LR, schedule và thước đo thời gian | So theo steps, wall-clock và validation ở ngân sách phù hợp |
| “SGD luôn tổng quát hóa tốt hơn Adam.” | Không phải định lý đúng cho mọi mạng/dữ liệu | Dùng nhiều seed, tune công bằng và test độc lập |
| “Adam và AdamW chỉ khác tên.” | Khác cách xử lý decay khi decay khác 0 | So coupled L2 với decoupled và ghi cấu hình |
| “Đặt cùng weight_decay là regularization như nhau.” | Coupled/decoupled và momentum xử lý khác nhau | Tune và báo loại decay, parameter groups |
| “AdamW không dùng L2 nên không regularize.” | Decoupled decay vẫn co tham số, có tác dụng regularization | Phân biệt penalty trong loss với shrinkage của tham số |
| “Weight decay càng lớn càng tổng quát tốt.” | Decay quá mức có thể gây underfitting | Tìm mức phù hợp trên validation |
| “Tối ưu train loss thấp nhất thì test chắc chắn tốt.” | Overfitting hoặc shift có thể làm test giảm | Chọn checkpoint theo validation, giữ test độc lập |
| “Adam không cần lịch giảm learning rate.” | Chất lượng cuối có thể phụ thuộc schedule | Thử schedule và warm-up khi thích hợp |
| “SGD dùng quá nhiều bộ nhớ trạng thái.” | SGD thuần ít trạng thái; Adam/AdamW có hai moment | Đo peak memory thực tế trên cùng dtype/implementation |
| “Kết quả của một seed đủ kết luận.” | Độ nhạy khởi tạo và batch noise có thể lớn | Báo nhiều seed và độ phân tán |
| “Mô hình kém vì optimizer yếu.” | Có thể sai nhãn, leak, batch, normalization hoặc LR | Debug dữ liệu, gradient và baseline trước |

## 15. Bài tập thực hành

### Bài A — Cập nhật SGD momentum bằng tay

Cho tham số vô hướng \(\theta_0=2\), \(v_0=0\), \(\eta=0.1\), \(\mu=0.9\), **không weight decay**. Hai gradient mini-batch lần lượt là \(g_1=0.5\) và \(g_2=0.2\).

**Yêu cầu:** dùng công thức \(v_t=\mu v_{t-1}+g_t\), \(\theta_t=\theta_{t-1}-\eta v_t\) để tính \(v_1,\theta_1,v_2,\theta_2\).

### Bài B — Phân biệt Adam và AdamW ở bước đầu

Cho \(\theta_0=2\), \(g_1=-4\), \(\eta=0.01\), \(\lambda=0.1\). Hai moment khởi đầu bằng 0, có bias correction, \(\varepsilon\) đủ nhỏ để bỏ qua trong tính gần đúng.

**Yêu cầu:** ước lượng tham số sau bước đầu của (1) Adam với coupled L2 và (2) AdamW decoupled. Vì sao cùng `weight_decay` nhưng kết quả khác nhau?

### Bài C — Chọn mô hình theo khả năng tổng quát

Hai mô hình dùng **cùng định nghĩa MSE và phép chia** ở checkpoint được chọn:

| Mô hình | Train MSE | Validation MSE |
|---|---:|---:|
| A | 0.05 | 0.10 |
| B | 0.06 | 0.08 |

**Yêu cầu:** mô hình nào có train loss thấp hơn, mô hình nào nên được ưu tiên theo validation, và generalization gap quan sát được là bao nhiêu? Có thể khẳng định B sẽ tốt hơn trên test hay không?

### Bài D — Thiết kế thí nghiệm công bằng

Một nhóm so SGD momentum chạy **60 epoch, LR cố định** với AdamW chạy **150 epoch, cosine schedule, warm-up**, sau đó thấy AdamW có validation tốt hơn. Hãy chỉ ra ít nhất **bốn yếu tố** cần được kiểm soát hoặc công bố nếu muốn đánh giá vai trò của optimizer thay vì toàn bộ công thức huấn luyện.

### Bài E — Phân tích một lỗi tối ưu

Trong một mô hình chuỗi, SGD có train loss dao động mạnh; AdamW giảm loss ổn định nhưng validation vẫn rất kém. Đội nhóm định tăng weight decay AdamW gấp 100 lần.

**Yêu cầu:** đề xuất các phép kiểm tra theo thứ tự trước khi thay decay mạnh; vì sao hai hiện tượng có thể do những nguyên nhân khác nhau?

### Tự đối chiếu

**Bài A:** \(v_1=0.5\), \(\theta_1=2-0.1(0.5)=1.95\). Bước hai có \(v_2=0.9(0.5)+0.2=0.65\), nên \(\theta_2=1.95-0.1(0.65)=1.885\).

**Bài B:** Adam coupled dùng gradient \(\tilde g_1=-4+0.1(2)=-3.8\). Với bias correction ở bước đầu, bước adaptive xấp xỉ **+0.01**, nên \(\theta_1\approx2.01\). AdamW áp decay \(2(1-0.01\times0.1)=1.998\), đồng thời bước adaptive theo \(g_1=-4\) xấp xỉ **+0.01**, nên \(\theta_1\approx2.008\). Khác biệt từ việc decay ở bên trong hay ngoài moment thích nghi.

**Bài C:** A có train MSE thấp hơn; B có validation MSE tốt hơn nên được ưu tiên **nếu MSE validation là tiêu chí lựa chọn đã chốt**. Gap A = \(0.10-0.05=0.05\), gap B = \(0.08-0.06=0.02\). Chưa thể chắc B thắng test, vì validation vẫn là một phép đo hữu hạn có nhiễu.

**Bài D:** Cần so/công bố **số bước/epoch, batch size, wall-clock**, learning rate và schedule, warm-up, weight decay/parameter groups, cách khởi tạo, seed, clipping và ngân sách tune. Có thể làm hai thí nghiệm: cùng cấu hình tối đa để cô lập cơ chế và cho mỗi optimizer tune công bằng để đo phương án tốt nhất.

**Bài E:** Đầu tiên kiểm tra **dữ liệu/nhãn/split** và metric validation, rồi xem learning rate cùng schedule của SGD, gradient norm/NaN, batch size, chuẩn hóa và khả năng overfit một batch nhỏ. Với AdamW, xem dấu hiệu overfit (train–validation gap), drift, rò rỉ, đánh giá theo nhóm và mức decay hiện tại. Tăng decay 100 lần có thể gây **underfitting** mà không sửa vấn đề dữ liệu hoặc định nghĩa nhãn.

## 16. Ghi nhớ

- **SGD** cập nhật theo gradient mini-batch; **momentum** tích lũy hướng. SGD đơn giản nhưng vẫn cần lựa chọn learning rate và schedule phù hợp.
- **Adam** dùng moment bậc một và hai có bias correction để điều chỉnh bước theo từng tọa độ; có thể giúp huấn luyện thuận tiện khi gradient khác thang, đổi lại thêm trạng thái optimizer.
- **AdamW** khác Adam coupled L2 ở chỗ **weight decay được áp dụng tách khỏi adaptive update**, nên cần phân biệt cơ chế trước khi so cùng hệ số regularization.
- **Hội tụ trên train** không đồng nghĩa **tổng quát hóa**. Hãy theo dõi train/validation loss, metric nghiệp vụ, số bước và wall-clock.
- **Không có optimizer thắng tuyệt đối**: LR, schedule, batch, clipping, augmentation, khởi tạo và cách chia dữ liệu có thể làm đổi kết luận.
- **Thực nghiệm đáng tin** cần train/validation/test rõ ràng, lựa chọn bằng validation, nhiều seed, ngân sách tune công bằng và test độc lập.

Với bất kỳ kiến trúc mạng nơ-ron nào, từ CNN, Transformer, mạng chuỗi đến GNN, lựa chọn SGD, Adam hay AdamW nên là **một giả thuyết có thể kiểm chứng bằng thước đo phù hợp và điều kiện thí nghiệm được công bố**—không phải một quy tắc học thuộc rằng phương pháp nào luôn hội tụ hoặc tổng quát hóa tốt hơn.
