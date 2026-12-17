# So sánh optimizer theo cùng ngân sách tính toán và chất lượng đầu ra

Khi thử nhiều thuật toán tối ưu (*optimizer*) cho một mạng nơ-ron, câu hỏi thực tế không chỉ là **optimizer nào làm loss giảm nhanh hơn theo số bước?**. Còn phải hỏi: **với cùng lượng thời gian hoặc tài nguyên tính toán, thuật toán nào đạt chất lượng tốt hơn trên dữ liệu chưa dùng để huấn luyện?**

Ví dụ, AdamW có thể cải thiện loss rất nhanh ở những bước đầu nhưng cần thêm phép tính và bộ nhớ trạng thái so với SGD không dùng momentum. Nếu chỉ so sau 100 epoch mà bỏ qua thời gian chạy, kết luận về hiệu quả tài nguyên có thể sai. Ngược lại, nếu chỉ so thời gian/step, ta không biết một optimizer cần bao nhiêu bước để đạt chất lượng mong muốn. Một thí nghiệm tốt phải theo dõi **cả đường tiến triển chất lượng lẫn tài nguyên đã tiêu thụ**.

Bài học thuộc chương **Tối ưu hóa** của mô-đun **AI_DEEP_LEARNING**. Phương pháp so sánh có kiểm soát ở đây áp dụng khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, kể cả khi so sánh các kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ngân sách **bước cập nhật, số mẫu/token đã xử lý, FLOPs ước tính, wall-clock time và GPU-hours**.
2. Giải thích các khác biệt cơ bản giữa SGD, SGD có momentum, RMSprop, Adam và AdamW.
3. Xây dựng giao thức so sánh optimizer công bằng về dữ liệu, khởi tạo, batch, scheduler, precision, đánh giá và **ngân sách tìm siêu tham số**.
4. Đo hiệu năng theo **số bước, thời gian, thông lượng, thời gian để đạt ngưỡng chất lượng** và **chất lượng tốt nhất trong một ngân sách**.
5. Chọn learning rate riêng cho từng optimizer bằng validation mà không dùng test để tinh chỉnh.
6. Viết một thí nghiệm PyTorch có thể lặp lại, so sánh hai optimizer trên cùng chuỗi mini-batch và ngân sách cập nhật.
7. Phân tích trade-off về chất lượng, thời gian, bộ nhớ và độ ổn định qua nhiều seed.

## 2. “Tốt hơn” phải được định nghĩa rõ

Trước hết cần xác định **thứ gì được tối ưu**. Một optimizer có thể thắng theo tiêu chí này nhưng thua theo tiêu chí khác:

| Câu hỏi | Cách đo | Khi nào hữu ích |
|---|---|---|
| Chất lượng tốt nhất sau \(S\) bước? | Metric validation tại/before bước \(S\) | Muốn so khả năng sử dụng số lần cập nhật |
| Chất lượng tốt nhất trong \(T\) giây? | Metric validation theo wall-clock | Máy có giới hạn thời gian thực |
| Mất bao lâu để đạt một ngưỡng? | *Time-to-target* | Có yêu cầu chất lượng tối thiểu |
| Cần bao nhiêu mẫu/token để đạt ngưỡng? | *Sample/token efficiency* | Dữ liệu hoặc nhãn khan hiếm |
| Cần bao nhiêu bộ nhớ? | Peak VRAM/RAM và optimizer state | Huấn luyện trên GPU giới hạn bộ nhớ |
| Có ổn định qua seed không? | Trung bình, độ lệch chuẩn, tỷ lệ thất bại | Cần kết quả đáng tin cậy |
| Chất lượng cuối sau khi chọn checkpoint? | Metric trên validation; test dùng một lần ở cuối | Đánh giá khả năng khái quát |

**Không có một bảng xếp hạng optimizer phổ quát.** Kết quả phụ thuộc kiến trúc, dữ liệu, loss, batch size, learning rate, lịch giảm learning rate, weight decay, độ chính xác số và hạ tầng.

### 2.1. Tối ưu theo ràng buộc ngân sách

Nếu mục tiêu là tối đa hóa chất lượng validation \(Q_{\mathrm{val}}\) trong ngân sách \(B\):

\[
\boxed{
\max_{\text{optimizer},\,\text{hyperparameters}}
Q_{\mathrm{val}}
\quad
\text{với}\quad
C_{\mathrm{training}}+C_{\mathrm{tuning}}\leq B
}
\]

Ở đây \(C\) phải được đo bằng một đơn vị đã chọn, chẳng hạn GPU-hours hoặc chi phí tiền tệ tương đương. Nếu chỉ muốn so **một lần huấn luyện** sau khi tuning, cũng cần ghi rõ tuning là ngân sách **ngoài** thí nghiệm chính và cho biết chi phí tuning của từng optimizer.

Nếu metric là loss hoặc MAE cần **giảm**, đổi \(\max Q\) thành \(\min Q\). Chất lượng trên tập **test** không được dùng để quyết định optimizer hoặc learning rate trong vòng tìm kiếm này.

### 2.2. Chất lượng huấn luyện không phải chất lượng đầu ra

Loss train thấp hơn có thể phản ánh khả năng khớp dữ liệu train tốt hơn, **không nhất thiết** phản ánh khả năng khái quát. Khi so optimizer:

- Theo dõi **train loss** để hiểu quá trình tối ưu.
- Theo dõi **validation loss** và metric nghiệp vụ (accuracy/F1, AUROC, MAE, IoU, WER...).
- Lựa chọn siêu tham số và checkpoint bằng quy tắc đã định trên **validation**.
- Chỉ sau khi khóa lựa chọn mới đánh giá trên **test** chưa sử dụng.

Với bài toán nhiều mục tiêu, cần báo metric từng nhiệm vụ và tiêu chí chọn, thay vì chỉ một số tổng loss có hệ số tùy ý.

## 3. Nhắc lại các optimizer thường dùng

Đặt \(\theta_t\) là tham số ở bước \(t\), \(g_t=\nabla_\theta \mathcal L_t(\theta_t)\) là gradient ước lượng từ mini-batch và \(\eta>0\) là learning rate. Các công thức dưới đây trình bày **dạng cơ bản**; chi tiết của thư viện có thể thêm epsilon, bias correction, weight decay, Nesterov, damping hoặc lựa chọn triển khai khác.

### 3.1. SGD

**Stochastic Gradient Descent** cập nhật:

\[
\boxed{\theta_{t+1}=\theta_t-\eta g_t}.
\]

Ưu điểm: ít trạng thái bổ sung, dễ phân tích và chi phí phép toán mỗi tham số tương đối nhỏ. Nhược điểm: có thể dao động theo nhiễu mini-batch; việc chọn \(\eta\) và lịch giảm \(\eta\) có ảnh hưởng lớn.

### 3.2. SGD với momentum

Một cách biểu diễn momentum:

\[
v_t=\mu v_{t-1}+g_t,\qquad
\boxed{\theta_{t+1}=\theta_t-\eta v_t},
\]

trong đó \(0\leq\mu<1\). Với dạng cơ bản này, \(v_0=0\). Momentum tích lũy hướng gradient qua nhiều bước, giúp giảm dao động trên một số dạng địa hình loss.

**Lưu ý:** có nhiều quy ước định nghĩa biến momentum và vị trí hệ số \((1-\mu)\). Khi đọc tài liệu hoặc so kết quả, phải xác định công thức và tùy chọn của optimizer được dùng. Trong PyTorch, `torch.optim.SGD(momentum=0.9, nesterov=False)` với weight decay và dampening mặc định được đặt phù hợp với ý tưởng trên, nhưng có chi tiết xử lý bước đầu của momentum buffer.

### 3.3. RMSprop

RMSprop theo dõi moment bậc hai trượt của gradient:

\[
v_t=\rho v_{t-1}+(1-\rho)g_t^2,\qquad
\theta_{t+1}
=
\theta_t-
\eta\frac{g_t}{\sqrt{v_t}+\varepsilon}.
\]

Bình phương và phép chia thực hiện **theo từng phần tử**. RMSprop thích nghi tốc độ cập nhật theo lịch sử gradient của từng tọa độ. Công thức là mô tả đơn giản, chưa gồm biến thể **centered** hoặc momentum. Một số thư viện có thể đặt epsilon ở vị trí khác trong mẫu số; khi so về số học, phải xem đúng công thức triển khai.

### 3.4. Adam

Adam dùng cả moment bậc nhất và bậc hai:

\[
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
\qquad
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
\]

Với \(m_0=v_0=0\), hiệu chỉnh độ chệch ban đầu:

\[
\hat m_t=\frac{m_t}{1-\beta_1^t},
\qquad
\hat v_t=\frac{v_t}{1-\beta_2^t}.
\]

Bước cơ bản, không xét weight decay:

\[
\theta_{t+1}
=
\theta_t-
\eta\frac{\hat m_t}{\sqrt{\hat v_t}+\varepsilon}.
\]

Adam thích nghi theo tọa độ và có thêm trạng thái \(m_t,v_t\), nên thường tốn bộ nhớ hơn SGD. Đặc điểm hội tụ và chất lượng cuối **phụ thuộc cấu hình**, không thể kết luận Adam luôn nhanh hoặc tốt hơn SGD.

### 3.5. AdamW và decoupled weight decay

AdamW tách hạng weight decay khỏi gradient dùng để tính moment. Một cách viết khái niệm cho learning rate \(\eta\), weight decay \(\lambda\):

\[
\boxed{
\theta_{t+1}
=
(1-\eta\lambda)\theta_t
-
\eta\frac{\hat m_t}{\sqrt{\hat v_t}+\varepsilon}
}.
\]

Ở dạng này, moment được tính từ gradient loss không cộng \(\lambda\theta\) vào gradient trước khi cập nhật moment. Đây là **decoupled weight decay**.

- Nếu `weight_decay=0`, AdamW và Adam ở dạng cơ bản không có khác biệt do hạng weight decay.
- `AdamW(weight_decay=0.01)` **không tương đương tổng quát** `Adam` với L2 regularization truyền qua gradient.
- Khi so SGD có weight decay với AdamW có weight decay, cần mô tả chính sách decay thực tế, không chỉ ghi “cùng \(\lambda\)”.
- Trong nhiều mạng, bias và tham số normalization được loại khỏi nhóm weight decay; nếu áp dụng chính sách đó, **phải giữ nhất quán và ghi lại** cho các cấu hình được so.

### 3.6. Tổng quan chi phí

| Optimizer | Trạng thái bổ sung điển hình theo mỗi tham số | Đặc điểm thực nghiệm |
|---|---|---|
| SGD không momentum | Gần như không cần moment lịch sử | Ít memory state, nhạy với learning rate |
| SGD + momentum | Một momentum buffer | Có thêm bộ nhớ, có thể ổn định hướng cập nhật |
| RMSprop | Ít nhất một moment bậc hai; nhiều hơn nếu dùng momentum/centered | Thích nghi theo tọa độ |
| Adam/AdamW | Moment bậc nhất và bậc hai | Thường khoảng hai tensor trạng thái cho mỗi tham số |

Bảng **không** tính bộ nhớ tham số, gradient, activation, master weight khi mixed precision, tạm cấp phát và chi phí tùy kernel. Không nên lấy số lượng state tensor làm số đo chính xác về thời gian/step: hiệu năng còn tùy cách gộp phép toán, thiết bị và triển khai optimizer.

## 4. “Cùng ngân sách tính toán” có nhiều nghĩa

### 4.1. Cùng số bước cập nhật

Mỗi optimizer chạy \(S\) bước:

\[
B_{\mathrm{steps}}=S.
\]

Nếu mỗi bước dùng batch \(B\) mẫu thì số lượt xử lý mẫu là:

\[
N_{\mathrm{processed}}=S\times B.
\]

Ví dụ 400 bước, batch 128 cho \(51\,200\) lượt xử lý mẫu. **Đó không nhất thiết là 51.200 mẫu phân biệt**, vì dữ liệu có thể được lặp lại qua nhiều epoch hoặc được lấy mẫu có hoàn lại.

Đây là giao thức phù hợp để hỏi: **cùng số lần cập nhật và cùng dữ liệu đầu vào được trình bày, optimizer nào tối ưu hiệu quả hơn?** Tuy nhiên, mỗi optimizer có thể mất thời gian khác nhau cho cùng số bước.

### 4.2. Cùng số epoch

Nếu dữ liệu có \(N\) mẫu, batch size \(B\), trong thiết lập không bỏ mẫu và không tăng dữ liệu theo cách đặc biệt, số step mỗi epoch thường gần:

\[
\left\lceil \frac NB\right\rceil.
\]

Cùng số epoch dễ triển khai, nhưng có hạn chế:

- Batch size khác nhau dẫn đến số cập nhật khác nhau.
- Token-length bucketing hoặc batch theo token làm chi phí mỗi step khác.
- Với dữ liệu streaming hoặc lấy mẫu có hoàn lại, khái niệm epoch có thể không rõ.
- Augmentation, sequence length, kích thước ảnh và số cạnh đồ thị làm FLOPs/batch thay đổi.

Vì vậy, **cùng epoch không đồng nghĩa cùng chi phí**.

### 4.3. Cùng wall-clock time

Mỗi run được phép tối đa \(T\) giây/phút/giờ theo đồng hồ thực:

\[
B_{\mathrm{time}}=T.
\]

Giao thức này trả lời câu hỏi: **trong cùng khoảng thời gian sử dụng máy, cấu hình nào đạt chất lượng tốt hơn?**

Cần quy định thời gian có bao gồm:

- Đọc dữ liệu, CPU preprocessing và truyền dữ liệu lên GPU?
- Model/optimizer initialization và compile/warm-up?
- Kiểm tra validation, ghi log và checkpoint?
- DDP communication, đồng bộ đa GPU?
- Thời gian khởi tạo worker hay khôi phục checkpoint?

Không có một lựa chọn bắt buộc duy nhất, nhưng **mọi run phải được đo theo cùng ranh giới**. Trong tối ưu ứng dụng, thời gian đầu cuối thường có ý nghĩa hơn thời gian chỉ tính kernel GPU.

### 4.4. Cùng GPU-hours, FLOPs hoặc năng lượng

Một ước lượng tài nguyên là:

\[
\mathrm{GPU\mbox{-}hours}
=
(\text{số GPU})\times(\text{thời gian sử dụng GPU, giờ}).
\]

Hai run sử dụng phần cứng khác nhau không hoàn toàn so sánh được bằng GPU-hours đơn thuần: một GPU mạnh và một GPU yếu có năng lực khác nhau. Nếu mục tiêu là chi phí tiền tệ hoặc năng lượng, phải ghi loại thiết bị, đơn giá hoặc cách đo điện năng.

Một phương án khác là ước tính tổng số phép toán dấu phẩy động (**training FLOPs**), gồm forward, backward và overhead optimizer khi phù hợp. Với cùng kiến trúc, batch, chiều dài dữ liệu và số step, phần forward/backward thường gần bằng nhau, nhưng optimizer dùng lượng phép toán/bộ nhớ khác nhau. FLOPs ước tính **không thay thế** thời gian thực, bởi những pipeline giới hạn bởi bộ nhớ, I/O hoặc communication có thể không khai thác đủ năng lực tính toán.

### 4.5. Ngân sách tìm siêu tham số phải được tính riêng

Giả sử:

- Optimizer A được thử 20 learning rate rồi chọn cấu hình tốt nhất.
- Optimizer B chỉ dùng một learning rate mặc định.

Nếu A thắng, chưa biết phần lợi thế đến từ bản thân optimizer hay từ **ngân sách tuning lớn hơn**.

Một thí nghiệm công bằng nên:

1. Cho mỗi optimizer **số trial hoặc chi phí tìm kiếm tương đương**.
2. Tìm trên **thang hợp lý của riêng optimizer**; không ép SGD và AdamW dùng cùng learning rate tuyệt đối.
3. Ghi rõ số step/giây/GPU-hours mà mỗi trial được cấp.
4. Dùng cùng giao thức validation và lựa chọn checkpoint.
5. Nếu có early stopping hoặc phương pháp tìm kiếm thông minh, kiểm soát **tổng tài nguyên đã tiêu thụ**, không chỉ đếm số cấu hình thử.

Nếu ngân sách nghiên cứu đủ nhỏ, **random/grid search đơn giản với số trial bằng nhau** là baseline minh bạch. Một nghiên cứu nghiêm túc có thể dùng nhiều seed và ngân sách tuning lớn hơn, nhưng phải báo đầy đủ nguồn lực.

## 5. Những biến phải được kiểm soát

Muốn quy khác biệt quan sát được cho optimizer, phải giảm những biến gây nhiễu:

| Yếu tố | Quy tắc so sánh |
|---|---|
| **Dữ liệu và split** | Dùng cùng train/validation/test, cùng version và xử lý thiếu nhãn |
| **Model** | Giữ kiến trúc, số tham số, khởi tạo và cách dùng normalization |
| **Mini-batch** | Cùng batch size và, nếu có thể, cùng **chuỗi chỉ số mẫu** cho từng seed |
| **Loss** | Cùng công thức, reduction, class weight, label smoothing và regularization được định nghĩa rõ |
| **Precision** | Giữ `fp32`/`fp16`/`bf16` và chính sách gradient scaler nhất quán |
| **Learning rate** | Tune **riêng cho từng optimizer**, với ngân sách tuning tương đương |
| **Scheduler** | Dùng cùng khái niệm ngân sách; xác định warm-up/cosine/step decay và tune công bằng |
| **Weight decay** | Cố định 0 khi muốn cô lập cập nhật tối ưu; hoặc tune/ghi rõ chính sách nếu xét hệ thống thực tế |
| **Gradient clipping** | Cùng chính sách nếu áp dụng, ghi tỷ lệ bước bị clip; bản thân clip có thể tương tác optimizer |
| **Checkpoint** | Cùng tần suất validation và cùng tiêu chí chọn “best” |
| **Hạ tầng** | Cùng GPU/CPU, driver, framework, số worker và mức tải nền |
| **Ngẫu nhiên** | Cùng seed cho thí nghiệm ghép cặp, lặp nhiều seed độc lập |
| **Đo thời gian** | Đồng bộ GPU khi cần, warm-up, ranh giới đo và việc tính chi phí validation nhất quán |

**Chọn điều gì để cố định còn phụ thuộc mục tiêu:**

- Nếu chỉ muốn kiểm tra **cơ chế cập nhật**, có thể đặt weight decay bằng 0 và không dùng scheduler, nhưng bắt buộc tìm learning rate hợp lý.
- Nếu muốn so **hệ thống huấn luyện tối ưu thực tế**, cho phép mỗi optimizer có scheduler, weight decay và learning rate được tune riêng. Khi đó kết luận là về **toàn bộ cấu hình tối ưu**, không chỉ về một dòng phương trình cập nhật.
- Nếu muốn so **tốc độ triển khai**, giữ môi trường/phần cứng cố định, đo cả memory và throughput, có thể kiểm tra thêm các chế độ kernel của framework.

### 5.1. Hai câu hỏi nghiên cứu khác nhau

**Câu hỏi A: “Cùng 500 bước, optimizer nào đạt validation loss thấp hơn?”**

Cố định model, batch, dữ liệu, seed và lịch sampling; mỗi run chạy đúng 500 bước. Đồng thời log wall-clock và mức chiếm bộ nhớ để hiểu cái giá phải trả.

**Câu hỏi B: “Cùng 30 phút trên một GPU cụ thể, optimizer nào đạt metric tốt hơn?”**

Giới hạn thời gian đầu cuối 30 phút cho mỗi run, cho phép số step khác nhau theo tốc độ thực tế. Phải dùng cùng tần suất đánh giá theo thời gian/chi phí hoặc quy tắc đánh giá hợp lý; không so checkpoint của optimizer này tại 29 phút với optimizer kia tại 35 phút.

**Không thể dùng kết quả của câu hỏi A để trả lời trực tiếp câu hỏi B.** Chúng đánh giá hai dạng hiệu quả khác nhau.

## 6. Learning rate, scheduler và weight decay trong một benchmark công bằng

### 6.1. Vì sao learning rate phải được tune riêng?

Một optimizer dùng learning rate quá nhỏ sẽ tiến triển chậm, còn quá lớn có thể dao động hoặc diverge. AdamW thường sử dụng learning rate trên thang khác SGD có momentum, do cơ chế cập nhật khác nhau.

Ví dụ **dải tìm kiếm minh họa**, không phải bộ thông số tối ưu mặc định:

| Optimizer | Các learning rate ứng viên |
|---|---|
| SGD + momentum 0.9 | \(0.01,\ 0.03,\ 0.1\) |
| AdamW | \(0.0003,\ 0.001,\ 0.003\) |

Mỗi optimizer được cấp **ba trial**, mỗi trial cùng số step/validation, rồi chọn learning rate theo **validation loss**. Không chọn theo train loss hay test score.

Một optimizer thất bại tại một giá trị \(\eta\) không đồng nghĩa nó vô dụng; phải xem phạm vi tìm kiếm và độ ổn định qua seed. Nếu khoảng tìm kiếm đặt quá hẹp, kết luận chỉ có giá trị **trong khoảng đã khảo sát**.

### 6.2. Learning rate scheduler có thể đảo ngược kết quả

Mạng CNN huấn luyện dài bằng SGD có momentum thường rất nhạy với lịch giảm learning rate. Transformer với AdamW có thể cần warm-up hoặc các lịch khác tùy kiến trúc. Nếu so “SGD constant LR” với “AdamW có warm-up và cosine”, ta đang thay đổi **nhiều yếu tố cùng lúc**.

Một cách xử lý minh bạch là báo hai thí nghiệm:

1. **Tối ưu cơ bản:** mỗi optimizer tune learning rate, nhưng cùng chính sách không scheduler.
2. **Cấu hình tối ưu hóa thực tế:** mỗi optimizer được tune learning rate, weight decay và scheduler trong **ngân sách tìm kiếm tương đương**.

Nếu scheduler định nghĩa theo epoch, nhưng hai run có số step/epoch khác nhau, cần đổi về **global step hoặc số token/mẫu đã xử lý** khi muốn cùng ý nghĩa vật lý.

### 6.3. Tương tác giữa optimizer, batch size và gradient clipping

Batch lớn làm độ nhiễu mini-batch giảm trong một số tình huống, nhưng cũng đổi số lần cập nhật khi cố định số mẫu/epoch. Việc tăng batch size để tận dụng GPU có thể đổi bài toán tối ưu, không còn là so sánh “chỉ optimizer”.

Gradient clipping thường được dùng khi có gradient lớn, nhất là mô hình chuỗi sâu. Nếu một optimizer thường xuyên bị clip còn optimizer kia không, cần báo tỷ lệ clip và chuẩn gradient. Giữ clipping giống nhau là điều kiện dễ diễn giải cho baseline, nhưng trong so tối ưu ứng dụng có thể cần tune ngưỡng clipping công bằng.

## 7. Đánh giá chất lượng trong cùng ngân sách

### 7.1. Đường cong theo step và theo thời gian

Với mỗi run, ghi:

\[
\bigl(s,\ t_s,\ \mathcal L_{\mathrm{train}}(s),\
\mathcal L_{\mathrm{val}}(s),\
Q_{\mathrm{val}}(s)\bigr).
\]

Trong đó \(s\) là bước cập nhật, \(t_s\) là thời gian tính từ mốc bắt đầu thống nhất. Từ dữ liệu này, vẽ hai biểu đồ:

- **Metric validation theo step:** hiệu quả sử dụng số lần cập nhật.
- **Metric validation theo thời gian:** hiệu quả trong ngân sách wall-clock.

Một đường có thể tốt hơn theo step nhưng không tốt hơn theo thời gian nếu mỗi bước đắt hơn.

### 7.2. Thời gian để đạt ngưỡng (*time-to-target*)

Với metric càng cao càng tốt và ngưỡng \(Q^\star\):

\[
\boxed{
T_{\mathrm{target}}
=
\inf\{t_s:Q_{\mathrm{val}}(s)\geq Q^\star\}
}.
\]

Nếu chỉ đánh giá mỗi \(k\) bước, giá trị đo được là **thời điểm kiểm tra đầu tiên đạt ngưỡng**, không biết chính xác thời điểm giữa hai lần kiểm tra. Những run không đạt ngưỡng trong ngân sách phải được báo **“chưa đạt”**, không gán tùy tiện một thời gian giả.

Ví dụ **giả định**:

| Optimizer | Thời gian đến validation accuracy \(\geq86\%\) | Best accuracy tại 400 bước | Wall-clock tại 400 bước |
|---|---:|---:|---:|
| SGD + momentum | 70 giây | 87% | 96 giây |
| AdamW | 45 giây | 89% | 112 giây |

Ở ví dụ này, AdamW đạt ngưỡng sớm hơn và chất lượng sau 400 bước cao hơn, nhưng 400 bước của nó tốn thêm 16 giây. Với ngân sách **100 giây**, không được dùng 89% (đo ở 112 giây) để tuyên bố AdamW thắng; phải xem checkpoint/metric **trước hoặc tại** mốc 100 giây.

### 7.3. Chất lượng tốt nhất trong ngân sách

Nếu một run được phép thời gian \(T\), đặt:

\[
Q_{\mathrm{best}}(T)
=
\max_{s:t_s\leq T}Q_{\mathrm{val}}(s),
\]

hoặc dùng \(\min\) nếu metric là loss. Tập checkpoint phải tuân thủ mốc ngân sách và cùng tần suất đánh giá đã thỏa thuận.

**Chi phí validation:** nếu validation/chụp checkpoint được tính trong wall-clock, mọi run cần cùng chính sách đánh giá để tránh một optimizer được nhiều cơ hội chọn mô hình hơn. Nếu chỉ đo thời gian training và loại validation, phải báo riêng chi phí validation và không gọi đó là “toàn bộ thời gian thực nghiệm”.

### 7.4. Hiệu năng tính toán và bộ nhớ

Ngoài metric chất lượng, nên báo:

\[
\text{samples/s}
=
\frac{\text{số lượt mẫu được xử lý}}
{\text{wall-clock training time}},
\]

và nếu thích hợp:

\[
\text{speedup}_{A\to B}
=
\frac{T_A}{T_B}
\]

cho **cùng lượng công việc**. Đừng lấy \(T_A/T_B\) để kết luận B tốt hơn nếu \(A\) và \(B\) đạt chất lượng rất khác nhau.

Peak memory cũng quan trọng: optimizer dùng thêm state có thể giảm batch size hoặc buộc sử dụng gradient accumulation. Khi đó, hiệu quả thực tế thay đổi và cần thiết kế giao thức so sánh ở cấp **ngân sách bộ nhớ** bên cạnh step/time.

## 8. Lặp nhiều seed và đưa ra kết luận có cơ sở

Ngay cả với cùng model, loss và optimizer, kết quả có thể khác do:

- Khởi tạo trọng số.
- Thứ tự mini-batch.
- Augmentation, dropout và các bước lấy mẫu.
- Tính bất định của một số phép toán song song.
- Khác biệt hạ tầng khi dùng nhiều GPU hoặc mixed precision.

### 8.1. Thiết kế ghép cặp theo seed

Với mỗi seed \(r\), chạy **cả hai optimizer** trên cùng split và chuỗi mini-batch tương ứng. Từ đó tính:

\[
d_r=Q_{\mathrm{AdamW},r}-Q_{\mathrm{SGD},r}
\]

với metric càng cao càng tốt. Báo trung bình/độ phân tán của từng optimizer và của **chênh lệch ghép cặp** \(d_r\).

Ghép cặp giúp giảm nhiễu do khác khởi tạo/lịch dữ liệu so với việc mỗi optimizer dùng một bộ seed hoàn toàn khác, dù điều đó không bảo đảm biến thiên biến mất. Với ít seed, tránh kết luận quá mạnh từ chênh lệch nhỏ.

### 8.2. Những trường hợp phải báo là thất bại

- Loss xuất hiện `NaN`/`Inf`.
- Chạy vượt ngân sách tài nguyên.
- Hết bộ nhớ trên cấu hình đã định.
- Không đạt được ngưỡng metric trong thời gian cho phép.
- Job dừng vì lỗi hệ thống.

Không tự loại bỏ tất cả run thất bại của một optimizer rồi chỉ lấy trung bình những run tốt. Tỷ lệ thất bại là **một phần của độ tin cậy**. Nếu một cấu hình OOM trên phần cứng mục tiêu, đó là thông tin quan trọng dù chất lượng giả định của nó có thể cao.

## 9. Ví dụ PyTorch: so sánh SGD momentum và AdamW theo cùng số step

Ví dụ này xây một bài toán phân loại nhị phân **tổng hợp** để không phải tải dữ liệu ngoài. Ta so hai cấu hình:

- `SGD(momentum=0.9, weight_decay=0)`.
- `AdamW(weight_decay=0)` với các beta mặc định được khai báo rõ.

Cả hai dùng **cùng kiến trúc MLP, loss cross-entropy, batch size, chuỗi chỉ số mini-batch và số step**. Đặt weight decay bằng 0 để tạm tách riêng khác biệt giữa cơ chế cập nhật; phần này không đánh giá chính sách regularization tốt nhất cho từng thuật toán.

### 9.1. Quy tắc ngân sách của thí nghiệm

| Hạng mục | Giá trị |
|---|---|
| Đầu vào | 16 đặc trưng |
| Dữ liệu | 6.144 mẫu tổng hợp: 4.096 train, 1.024 validation, 1.024 test |
| Kiến trúc | MLP \(16\to64\to64\to2\), ReLU |
| Loss | `torch.nn.functional.cross_entropy` trên logits |
| Batch size | 128 |
| Ngân sách mỗi trial | **240 optimizer steps** |
| Tần suất validation | Mỗi 40 bước |
| Lịch learning rate | **Hằng số**, không scheduler |
| Tìm learning rate | **3 ứng viên/optimizer**, mỗi ứng viên cùng 240 steps |
| Chọn mô hình | Checkpoint có **validation loss nhỏ nhất** trong các lần đo |
| Đo thời gian | Wall-clock trong vòng train, gồm validation và copy checkpoint khi bật |
| Test | Chỉ dùng sau khi chọn optimizer bằng validation |

Với tập train có 4.096 mẫu, 240 bước × 128 mẫu/bước bằng 30.720 **lượt mẫu**; do ví dụ lấy mẫu **có hoàn lại**, con số này tương đương 7,5 lượt trên quy mô tập train, **không phải** 7,5 epoch duyệt mỗi mẫu đúng một lần.

### 9.2. Mã minh họa tự chứa

Chương trình chỉ cần PyTorch; có thể chạy trên CPU hoặc GPU CUDA nếu khả dụng. Để minh bạch, toàn bộ tensor dữ liệu tổng hợp được tạo một lần và chuyển sẵn đến thiết bị. **Benchmark này cố ý loại bỏ nút nghẽn đọc dữ liệu**; khi so hệ thống thực tế phải đo cả DataLoader, preprocessing và truyền dữ liệu.

```python
import copy
import statistics
import time

import torch
from torch import nn
from torch.nn import functional as F


STEPS = 240
BATCH_SIZE = 128
VAL_EVERY = 40
LR_GRID = {
    "sgd_momentum": (0.01, 0.03, 0.1),
    "adamw": (3e-4, 1e-3, 3e-3),
}
REPEAT_SEEDS = (101, 102, 103)


def sync_if_cuda(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def build_splits(device):
    """Tạo dữ liệu cố định. Test được giữ riêng để dùng sau lựa chọn."""
    generator = torch.Generator().manual_seed(2026)
    x = torch.randn(6144, 16, generator=generator)
    noise = 0.15 * torch.randn(6144, generator=generator)

    # Quy tắc nhãn phi tuyến: mô hình phải học tương tác đặc trưng.
    score = (
        x[:, 0] * x[:, 1]
        + 0.8 * x[:, 2]
        - 0.4 * x[:, 3]
        + noise
    )
    y = (score > 0).long()

    order = torch.randperm(len(y), generator=generator)
    index = {
        "train": order[:4096],
        "val": order[4096:5120],
        "test": order[5120:],
    }
    return {
        name: (x[idx].to(device), y[idx].to(device))
        for name, idx in index.items()
    }


class SmallMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(16, 64),
            nn.ReLU(),
            nn.Linear(64, 64),
            nn.ReLU(),
            nn.Linear(64, 2),
        )

    def forward(self, x):
        return self.net(x)


def build_optimizer(name, parameters, lr):
    if name == "sgd_momentum":
        return torch.optim.SGD(
            parameters,
            lr=lr,
            momentum=0.9,
            nesterov=False,
            weight_decay=0.0,
        )
    if name == "adamw":
        return torch.optim.AdamW(
            parameters,
            lr=lr,
            betas=(0.9, 0.999),
            eps=1e-8,
            weight_decay=0.0,
        )
    raise ValueError(f"Unknown optimizer: {name}")


@torch.no_grad()
def evaluate(model, data):
    model.eval()
    x, y = data
    logits = model(x)
    loss = F.cross_entropy(logits, y).item()
    accuracy = (
        (logits.argmax(dim=1) == y).float().mean().item()
    )
    return loss, accuracy


def train_one(name, lr, seed, splits, device, save_best=False):
    """Mỗi lần huấn luyện có cùng số bước và lịch mini-batch theo seed."""
    torch.manual_seed(seed)
    model = SmallMLP().to(device)
    optimizer = build_optimizer(name, model.parameters(), lr)

    x_train, y_train = splits["train"]
    # Tạo lịch mini-batch 240 bước, có hoàn lại, giống cho hai optimizer.
    generator = torch.Generator().manual_seed(seed + 50000)
    indices = torch.randint(
        low=0,
        high=len(y_train),
        size=(STEPS, BATCH_SIZE),
        generator=generator,
    ).to(device)

    best_loss = float("inf")
    best_accuracy = None
    best_step = None
    best_state = None
    history = []

    # Không tính thời gian khởi tạo mô hình, optimizer và tạo lịch lấy mẫu.
    sync_if_cuda(device)
    started = time.perf_counter()

    for step in range(1, STEPS + 1):
        model.train()
        batch_idx = indices[step - 1]
        x_batch = x_train[batch_idx]
        y_batch = y_train[batch_idx]

        optimizer.zero_grad(set_to_none=True)
        logits = model(x_batch)
        loss = F.cross_entropy(logits, y_batch)

        # Nếu loss không hữu hạn, coi trial là không hợp lệ;
        # không âm thầm bỏ qua kết quả lỗi.
        if not torch.isfinite(loss).item():
            raise FloatingPointError(
                f"Non-finite loss: {name}, lr={lr}, seed={seed}, step={step}"
            )

        loss.backward()
        optimizer.step()

        if step % VAL_EVERY == 0:
            val_loss, val_accuracy = evaluate(model, splits["val"])

            if val_loss < best_loss:
                best_loss = val_loss
                best_accuracy = val_accuracy
                best_step = step

                if save_best:
                    # Copy checkpoint tốt nhất ra CPU để dùng cuối cùng.
                    best_state = {
                        k: v.detach().cpu().clone()
                        for k, v in model.state_dict().items()
                    }

            # Tính đủ công việc CUDA đã phát lệnh trước khi đọc thời gian.
            sync_if_cuda(device)
            history.append({
                "step": step,
                "elapsed_s": time.perf_counter() - started,
                "val_loss": val_loss,
                "val_accuracy": val_accuracy,
            })

    sync_if_cuda(device)
    result = {
        "optimizer": name,
        "lr": lr,
        "seed": seed,
        "steps": STEPS,
        "processed_samples": STEPS * BATCH_SIZE,
        "wall_s": time.perf_counter() - started,
        "best_val_loss": best_loss,
        "val_accuracy_at_best_loss": best_accuracy,
        "best_step": best_step,
        "history": history,
    }
    return result, best_state


def main():
    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )
    splits = build_splits(device)
    print("Device:", device)
    print("Step budget per run:", STEPS)

    # PHA 1: Tìm learning rate. Mỗi optimizer có 3 trial, cùng seed,
    # cùng 240 bước/trial. Dựa hoàn toàn trên validation.
    selected_lr = {}
    for name, candidate_lrs in LR_GRID.items():
        trials = []
        for lr in candidate_lrs:
            result, _ = train_one(
                name, lr, seed=37, splits=splits, device=device
            )
            trials.append(result)
            print("Tuning:", name, lr, result["best_val_loss"])

        best_trial = min(trials, key=lambda r: r["best_val_loss"])
        selected_lr[name] = best_trial["lr"]
        print("Selected LR:", name, selected_lr[name])

    # PHA 2: Cố định LR đã chọn, chạy 3 seed ghép cặp cho cả
    # hai optimizer. Chưa được sử dụng tập test.
    comparison = {}
    checkpoints = {}
    for name, lr in selected_lr.items():
        rows, states = [], []
        for seed in REPEAT_SEEDS:
            result, best_state = train_one(
                name, lr, seed, splits, device, save_best=True
            )
            rows.append(result)
            states.append(best_state)
        comparison[name] = rows
        checkpoints[name] = states

        print(
            "Compare:", name,
            "mean_val_loss:",
            statistics.mean(r["best_val_loss"] for r in rows),
            "mean_val_accuracy:",
            statistics.mean(
                r["val_accuracy_at_best_loss"] for r in rows
            ),
            "mean_wall_s:",
            statistics.mean(r["wall_s"] for r in rows),
        )

    # Chọn optimizer theo mean best validation loss trên 3 seed.
    # Quy tắc này được xác định trước, không nhìn test.
    chosen = min(
        comparison,
        key=lambda name: statistics.mean(
            r["best_val_loss"] for r in comparison[name]
        ),
    )
    print("Chosen by validation:", chosen, selected_lr[chosen])

    # PHA 3: Chỉ sau khi lựa chọn đã khóa, đánh giá checkpoint
    # tốt nhất theo validation trên test ở các seed đã định.
    test_losses, test_accuracies = [], []
    for best_state in checkpoints[chosen]:
        model = SmallMLP().to(device)
        model.load_state_dict(best_state)
        test_loss, test_accuracy = evaluate(model, splits["test"])
        test_losses.append(test_loss)
        test_accuracies.append(test_accuracy)

    print("Final test mean loss:", statistics.mean(test_losses))
    print("Final test mean accuracy:",
          statistics.mean(test_accuracies))
    print("Final test accuracy std:",
          statistics.stdev(test_accuracies))


if __name__ == "__main__":
    main()
```

### 9.3. Đọc kết quả của mã đúng phạm vi

**Pha 1 – tuning:** mỗi optimizer được ba trial, mỗi trial 240 bước. Chương trình chọn learning rate có **best validation loss thấp nhất** trong những mốc đánh giá. Đây là một lần tìm kiếm **nhỏ**, chưa bảo đảm tìm đúng learning rate tốt nhất cho mỗi họ optimizer.

**Pha 2 – so sánh:** cả hai optimizer chạy trên các seed `101, 102, 103`, cùng model, cùng lịch lấy mẫu theo seed, cùng số bước và cùng tần suất validation. Báo **mean best validation loss**, accuracy tương ứng và wall-clock đo được.

**Pha 3 – test:** sau khi **chọn optimizer theo validation**, mới dùng các checkpoint tương ứng để đo test trên ba seed. Không nhìn test để sửa learning rate, đổi phương pháp, chọn seed hoặc quyết định thử lại. Nếu phát hiện lỗi giao thức và cần làm lại, phải giải thích và bảo vệ tính độc lập của tập test trong nghiên cứu nghiêm túc.

**Các giới hạn cố ý của ví dụ:**

- `wall_s` đo thời gian **vòng lặp huấn luyện và validation**, bao gồm sao chép checkpoint tốt nhất khi bật, nhưng **không** bao gồm tạo dữ liệu, dựng model/optimizer và tạo lịch batch trước vòng lặp. Đây là một ngân sách được định nghĩa rõ, **không phải chi phí đầu cuối đầy đủ**.
- Việc chuyển dữ liệu lên GPU đã làm **trước** khi đo; do đó kết quả không bao gồm chi phí DataLoader, decode, augmentation và H2D copy của một pipeline thực.
- `torch.manual_seed` giúp kiểm soát ngẫu nhiên nhưng **không bảo đảm kết quả bit-for-bit** trên mọi thiết bị và phiên bản CUDA/PyTorch.
- Đoạn kiểm tra `torch.isfinite(loss).item()` mỗi bước giúp phát hiện lỗi số học, nhưng gây đồng bộ GPU và có thể ảnh hưởng wall-clock. Đây là **cùng một overhead** cho hai optimizer trong ví dụ; để benchmark hiệu suất kernel nghiêm ngặt cần thiết kế phép đo ít đồng bộ hơn và vẫn bảo toàn kiểm tra lỗi.
- Chỉ có hai optimizer, một mô hình nhỏ và một dải learning rate hạn chế. Không được suy ra “optimizer X luôn tốt hơn” từ một kết quả như vậy.
- Việc lưu checkpoint theo validation khi `save_best=True` thêm một phần chi phí chuyển tensor về CPU. Hai optimizer tuân cùng quy tắc, nhưng số lần checkpoint được cập nhật có thể khác nhau; nếu chỉ muốn đo thời gian update thuần, hãy benchmark riêng phần optimizer step.

### 9.4. Muốn so **cùng thời gian** cần sửa giao thức ra sao?

Script ở trên dùng **fixed-step budget**, không phải **fixed-time budget**. Để chuyển sang fixed-time một cách có cơ sở:

1. Định nghĩa \(T\) (ví dụ 180 giây) và ranh giới đo: có/không bao gồm setup, data loading, validation, checkpoint.
2. Bắt đầu đồng hồ cho mỗi run theo cùng điều kiện warm-up.
3. Thực hiện bước cập nhật cho đến khi **ngân sách thời gian** đạt giới hạn; vì một bước không thể cắt đôi, xác định rõ chính sách cho phép hoặc không cho phép bắt đầu bước mới khi gần hết giờ.
4. Kiểm tra validation theo **cùng mốc thời gian** hoặc một lịch đánh giá tương đương để tránh sai lệch số lần có cơ hội đạt best checkpoint.
5. Chỉ chọn checkpoint/metric đã tạo trước hạn mức, và báo **số bước thực sự hoàn thành**.
6. Chạy lại nhiều seed. Ghi cả tổng chi phí tuning, bởi optimizer có tốc độ nhanh hơn có thể thực hiện nhiều trial hơn nếu được cùng GPU-hours.

Không thể đơn giản so hàng `wall_s` trong script fixed-step rồi gọi đó là “so trong cùng 180 giây”; cần **chạy lại với giới hạn thời gian thật**.

## 10. Mẫu báo cáo thực nghiệm và diễn giải

Một bảng cho mỗi optimizer sau khi tune nên có:

| Cột | Nội dung |
|---|---|
| Optimizer/config | Ví dụ `SGD+momentum(0.9)`, `AdamW(beta1=0.9,beta2=0.999)` |
| Learning rate đã chọn | Giá trị được chọn từ validation |
| Ngân sách tuning | Số trial × số bước hoặc tổng GPU-hours |
| Ngân sách đánh giá | Bước, mẫu/token, thời gian/GPU-hours |
| Validation metric | Mean ± std qua seed; tiêu chí best checkpoint |
| Time-to-target | Thời gian tới ngưỡng chất lượng đã định trước |
| Training throughput | Mẫu/s hoặc token/s |
| Peak memory | GPU memory/RAM cần thiết |
| Failure rate | Số lần NaN, OOM hoặc không đạt ngưỡng |
| Test metric cuối | Chỉ sau khi khóa phương án từ validation |

Ví dụ minh họa cho **đúng cùng 400 bước**:

| Cấu hình | Validation accuracy tốt nhất | Thời gian 400 bước | GPU memory peak |
|---|---:|---:|---:|
| SGD+momentum | 87% | 96 giây | 1,8 GiB |
| AdamW | 89% | 112 giây | 2,1 GiB |

Các con số này là **giả định để tập đọc kết quả**, không phải benchmark đã chạy. Trong tình huống giả định, AdamW có chất lượng cao hơn **sau 400 bước**, còn SGD+momentum dùng ít thời gian và bộ nhớ hơn. Muốn chọn trong ngân sách 100 giây, cần nhìn **đường cong validation theo thời gian trước mốc 100 giây**.

Một kết luận thận trọng sẽ có dạng:

> “Trong bài toán và môi trường được khảo sát, với cùng 400 bước huấn luyện và dải learning rate đã tìm, cấu hình AdamW cho validation accuracy cao hơn, nhưng thời gian và bộ nhớ lớn hơn. Kết luận về cùng ngân sách wall-clock cần thí nghiệm cố định thời gian; kết quả chỉ có giá trị trong phạm vi mô hình, dữ liệu và seed đã báo cáo.”

Một báo cáo tốt có thể thêm **Pareto frontier** giữa chất lượng và thời gian/bộ nhớ: cấu hình A bị chi phối nếu có cấu hình B **không tệ hơn về chất lượng lẫn tài nguyên**, và **tốt hơn ở ít nhất một chiều**.

## 11. Cách áp dụng cho các loại dữ liệu học sâu

| Miền | Đơn vị ngân sách hữu ích | Metric đầu ra | Nguồn gây nhiễu cần kiểm soát |
|---|---|---|---|
| **Ảnh – classification** | Số ảnh/step, GPU-hours | Accuracy, F1, AUROC khi phù hợp | Resize, augment, batch, crop, kích thước ảnh |
| **Ảnh – segmentation/detection** | Pixel/ảnh, FLOPs, wall-clock | IoU, Dice, mAP | Ảnh có nhiều kích thước, nhãn thiếu, loss nhiều thành phần |
| **Âm thanh** | Giây âm thanh, frame, token, GPU-hours | WER/CER, MAE hoặc metric audio phù hợp | Độ dài file, resample, masking, giải mã |
| **Văn bản** | **Số token** đã xử lý, FLOPs, wall-clock | Perplexity, accuracy, F1 hoặc metric nhiệm vụ | Sequence length, padding, tokenizer, batch theo token |
| **Chuỗi thời gian** | Số cửa sổ/điểm thời gian, wall-clock | MAE, RMSE, calibration | Chia theo thời gian, cửa sổ chồng lặp, horizon |
| **Đồ thị** | Số nút/cạnh được xử lý, thời gian, bộ nhớ | Node accuracy, link prediction metric | Neighbor sampling, degree, subgraph size, scatter operation |

Với văn bản, **cùng 100 step nhưng một run xử lý 1 triệu token còn run khác xử lý 300.000 token** thì không phải so cùng lượng dữ liệu đã học. Với đồ thị, số nút/cạnh thực sự trong batch có thể biến động mạnh do sampling; cùng số mẫu mục tiêu không bảo đảm cùng FLOPs.

Khi so **optimizer cho một kiến trúc nhất định**, cố định các yếu tố ấy càng chặt càng tốt. Khi so **hai hệ thống hoàn chỉnh khác kiến trúc**, chuyển trọng tâm sang chất lượng **dưới cùng ngân sách tài nguyên đo được**, kèm đánh đổi về latency suy luận và memory.

## 12. Những sai lầm thường gặp

**“Cùng số epoch là cùng ngân sách.”** Không nhất thiết: batch, số step, kích thước input, token/edge, độ chính xác số và tốc độ/step có thể khác nhau.

**“Optimizer A có validation loss thấp hơn sau 100 step nên luôn tốt hơn.”** Không kết luận được về thời gian, memory, các bước sau hoặc khả năng khái quát.

**“Cho SGD và AdamW cùng learning rate là công bằng.”** Không phải. Các thuật toán có thang cập nhật khác nhau; cần tuning hợp lý trong ngân sách tương đương.

**“Tôi thử 30 cấu hình AdamW và 1 cấu hình SGD; AdamW thắng.”** Kết quả trộn lẫn ưu thế tìm siêu tham số và ưu thế thuật toán.

**“Loss train thấp nhất là optimizer tốt nhất.”** Có thể overfit. Cần metric validation và test độc lập.

**“AdamW luôn nhanh hơn SGD.”** Không có định luật như vậy. “Nhanh” còn mơ hồ: ít step hơn, ít giây hơn hay ít GPU-hours hơn?

**“Cứ dùng weight decay=0.01 cho mọi optimizer thì đã giữ nguyên regularization.”** Không hoàn toàn, do cách áp dụng weight decay có thể khác. Cần ghi chính sách và nhóm tham số.

**“Đo thời gian GPU bằng `perf_counter` quanh một lệnh forward là đủ.”** CUDA có thể thực thi bất đồng bộ. Phải đồng bộ hóa đúng chỗ hoặc dùng CUDA event/profiler.

**“Loại run OOM hoặc NaN khỏi bảng thì kết quả sạch hơn.”** Làm sai lệch kết luận về độ ổn định. Phải báo số run thất bại.

**“Có cùng seed là bit-for-bit giống nhau.”** Không bảo đảm qua driver, thiết bị và kernel khác nhau; phải ghi rõ mức tái lập.

**“Đánh giá test sau mỗi lần thay learning rate chỉ là đo chất lượng.”** Đây là test leakage trong quá trình chọn mô hình. Phải dùng validation cho tuning, test cho đánh giá cuối.

## 13. Bài tập thực hành

### Bài 1. Chuyển đổi ngân sách

Mô hình có 24.000 mẫu train, batch size 200. Optimizer A chạy 12 epoch, Optimizer B chạy 1.200 bước.

1. Nếu duyệt đủ tập dữ liệu theo epoch, A chạy bao nhiêu bước?
2. Với batch 200, A và B đã xử lý bao nhiêu lượt mẫu?
3. Nếu B lấy mẫu có hoàn lại, vì sao không thể kết luận B đã thấy mọi mẫu số lần bằng nhau?

### Bài 2. Fixed-step khác fixed-time

Hai kết quả **giả định**:

| Optimizer | 600 bước | Best validation accuracy | Time-to-80%-accuracy |
|---|---:|---:|---:|
| A | 180 giây | 84% | 90 giây |
| B | 230 giây | 87% | 70 giây |

1. Nếu chỉ xét **đúng 600 bước**, mô hình nào có metric tốt hơn?
2. Nếu mục tiêu là **đạt 80% càng sớm càng tốt**, chọn mô hình nào?
3. Có thể chọn B cho ngân sách **200 giây** chỉ từ cột “87% ở 230 giây” không?

### Bài 3. Ngân sách tuning

Nhóm A thử 10 learning rate cho AdamW, mỗi trial 300 bước. Nhóm B thử 2 learning rate cho SGD, mỗi trial 300 bước.

1. Hai nhóm đã dùng bao nhiêu bước tuning?
2. Đề xuất cách so công bằng hơn nếu cả hai có cùng phần cứng và mỗi bước có chi phí gần tương đương.
3. Nếu mỗi bước AdamW đắt hơn, tại sao chỉ cân bằng số bước tuning vẫn chưa cân bằng wall-clock/GPU-hours?

### Bài 4. Tính memory optimizer state

Giả sử mô hình có 10 triệu tham số, lưu một tensor state `float32` tốn 4 byte/tham số. Bỏ qua overhead và các trạng thái khác.

1. Một momentum buffer dùng xấp xỉ bao nhiêu MB theo đơn vị thập phân?
2. Hai tensor moment của AdamW dùng bao nhiêu MB?
3. Vì sao kết quả không phải VRAM đỉnh của toàn bộ quá trình huấn luyện?

### Bài 5. Thiết kế thí nghiệm

Bạn muốn so SGD+momentum và AdamW trên bộ ảnh phân loại có 50.000 mẫu. Hãy đề xuất:

1. Đơn vị ngân sách chính và ngân sách phụ.
2. Ít nhất sáu yếu tố cần kiểm soát.
3. Cách tìm learning rate công bằng.
4. Cách chọn checkpoint và xử lý test.
5. Cách báo cáo nhiều seed và các run lỗi.

### Bài 6. Diễn giải chênh lệch qua seed

Với cùng ngân sách, chênh lệch validation accuracy của AdamW trừ SGD theo 5 seed là:

\[
(0.5,\,-0.2,\,0.1,\,0.4,\,-0.1)
\]

**điểm phần trăm**. Tính trung bình và cho biết có đủ cơ sở nói AdamW luôn thắng hay không.

### Gợi ý tự đối chiếu

**Bài 1.** Mỗi epoch có \(24\,000/200=120\) bước. A chạy \(120\times12=1\,440\) bước và xử lý \(288\,000\) lượt mẫu. B chạy \(1\,200\) bước và xử lý \(240\,000\) lượt mẫu. Nếu B lấy mẫu có hoàn lại, một số mẫu có thể xuất hiện nhiều lần trong khi mẫu khác chưa xuất hiện.

**Bài 2.** Theo cùng 600 bước, B có 87% so với A 84%. Theo time-to-target 80%, B đến đích ở 70 giây, sớm hơn A ở 90 giây. Không thể dùng 87% tại 230 giây để khẳng định kết quả tại 200 giây; cần đường metric theo thời gian.

**Bài 3.** AdamW: \(10\times300=3\,000\) bước tuning; SGD: \(2\times300=600\) bước. Có thể cho cùng số trial và cùng bước/trial, hoặc cấp cùng GPU-hours rồi theo dõi cách phân bổ tìm kiếm. Số bước bằng nhau chưa đảm bảo thời gian/GPU-hours bằng nhau nếu mỗi bước có chi phí khác.

**Bài 4.** \(10\,000\,000\times4=40\,000\,000\) byte \(\approx40\) MB cho một tensor. Hai tensor cần khoảng 80 MB. VRAM đỉnh còn gồm trọng số, gradient, activation, buffer, bộ nhớ tạm và overhead của framework.

**Bài 5.** Ví dụ: chính là **wall-clock/GPU-hours**, phụ là step và số mẫu xử lý; kiểm soát data split, model/init, batch, loss, augment, precision, hardware, evaluation. Cấp ngân sách LR search cân bằng; chọn checkpoint theo validation; dùng test sau khi khóa cấu hình; chạy các seed ghép cặp và báo thất bại.

**Bài 6.** Tổng chênh lệch bằng \(0.5-0.2+0.1+0.4-0.1=0.7\) điểm phần trăm. Trung bình \(0.7/5=0.14\) điểm phần trăm. Có seed âm, nên **không thể nói AdamW luôn thắng**. Cần báo độ phân tán và cân nhắc chênh lệch có ý nghĩa thực tế hay không.

## 14. Checklist để kết luận đúng

Trước khi công bố “optimizer A tốt hơn B”, hãy kiểm tra:

- **Mục tiêu rõ:** chất lượng sau số step, chất lượng theo thời gian, time-to-target hay chi phí thấp nhất?
- **Ngân sách rõ:** mỗi run và quá trình tuning dùng bao nhiêu step, mẫu/token, thời gian/GPU-hours?
- **Điều kiện ghép cặp:** dữ liệu, model, seed, batch, loss, precision, hardware, evaluation có tương ứng?
- **Siêu tham số công bằng:** learning rate, scheduler, weight decay và clipping được tune/ghi lại minh bạch?
- **Chất lượng đầu ra đúng:** dùng validation cho chọn cấu hình; test chỉ dùng ở bước đánh giá cuối?
- **Đo lường thực tế:** có đường metric theo step và thời gian, throughput, peak memory và tỷ lệ thất bại?
- **Kết quả bền vững:** có nhiều seed và độ phân tán, không bỏ qua run xấu hoặc bị lỗi?
- **Phạm vi kết luận:** nêu rõ mô hình, dữ liệu, tài nguyên, ngân sách và dải hyperparameter đã khảo sát?

**Ghi nhớ:** một optimizer không chỉ tạo ra đường giảm loss; nó tiêu thụ **thời gian, tính toán và bộ nhớ** để đổi lấy một mức **chất lượng đầu ra**. So sánh có giá trị khi định nghĩa ngân sách thống nhất, cấp cơ hội tuning công bằng, theo dõi metric validation qua quá trình học và chỉ đưa ra kết luận trong phạm vi bằng chứng thực nghiệm.

