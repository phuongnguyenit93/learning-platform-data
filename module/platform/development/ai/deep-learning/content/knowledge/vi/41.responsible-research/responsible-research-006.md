# Giới thiệu differential privacy và federated learning cùng các giới hạn

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Trách nhiệm nghiên cứu  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học giới thiệu hai hướng bảo vệ dữ liệu trong nghiên cứu và triển khai AI: Differential Privacy (DP) và Federated Learning (FL), cùng các giả định, giới hạn và cách đánh giá thực tế.

Mô hình học sâu có thể ghi nhớ một phần thông tin trong dữ liệu huấn luyện. Một mô hình được công bố hoặc một API chỉ trả prediction vẫn có thể làm lộ thông tin qua membership inference, model inversion, memorization hoặc phân tích gradient. Vì vậy, việc không chia sẻ trực tiếp file dữ liệu không đồng nghĩa dữ liệu đã được bảo vệ.

Differential Privacy là một khung toán học giới hạn mức độ mà việc có mặt hoặc vắng mặt của một cá nhân trong tập dữ liệu có thể làm thay đổi phân phối kết quả của thuật toán. Tham số epsilon (ε) và delta (δ) biểu diễn mức bảo đảm; chúng phải được gắn với định nghĩa đơn vị cá nhân, quan hệ giữa hai tập dữ liệu lân cận, cơ chế ngẫu nhiên và toàn bộ lịch sử sử dụng dữ liệu. DP không phải một nhãn nhị phân và không có một giá trị epsilon phù hợp cho mọi bài toán.

Federated Learning cho phép nhiều client hoặc tổ chức cùng huấn luyện mô hình mà dữ liệu thô thường được giữ tại nơi phát sinh. Các client gửi cập nhật mô hình hoặc gradient đến bộ điều phối để tổng hợp. Cách làm này giảm nhu cầu tập trung dữ liệu, nhưng cập nhật vẫn có thể tiết lộ thông tin; FL không tự động cung cấp bảo đảm Differential Privacy.

Bài học trình bày định nghĩa DP, cơ chế Laplace/Gaussian, DP-SGD, privacy accounting và user-level privacy; sau đó đi vào Federated Averaging, non-IID data, secure aggregation, các dạng DP trong môi trường liên kết và những rủi ro còn lại. Phần cuối xây dựng quy trình đánh giá chất lượng, quyền riêng tư, công bằng, bảo mật và khả năng tái lập.

Sau bài này, người học có thể:

1. Giải thích ý nghĩa của differential privacy và cặp tham số (ε, δ).
2. Phân biệt record-level DP với user-level DP và add/remove với replace-one adjacency.
3. Mô tả clipping, noise và privacy accounting trong DP-SGD.
4. Phân biệt central, local và distributed DP.
5. Giải thích Federated Learning, FedAvg, cross-device và cross-silo learning.
6. Phân biệt FL, secure aggregation, encryption và differential privacy.
7. Nhận diện membership inference, gradient leakage, model inversion và poisoning.
8. Phân tích đánh đổi giữa privacy, utility, communication, fairness và robustness.
9. Thiết kế đánh giá có threat model, privacy budget, utility metrics và giới hạn được công bố rõ ràng.

## 1. Vì sao cần bảo vệ quyền riêng tư trong học sâu?

### 1.1. Dữ liệu huấn luyện có thể nhạy cảm

Nhiều bài toán AI dùng dữ liệu gắn với cá nhân hoặc tổ chức:

- Ảnh y tế, hồ sơ bệnh án và dữ liệu sinh trắc học.
- Văn bản, email, hội thoại và tài liệu nội bộ.
- Âm thanh, giọng nói và bản ghi cuộc gọi.
- Vị trí, hành vi, giao dịch và chuỗi thời gian cá nhân.
- Quan hệ xã hội, tương tác hoặc đồ thị doanh nghiệp.

Ngay cả khi tên và mã định danh đã bị loại bỏ, tổ hợp thuộc tính hoặc mẫu hiếm vẫn có thể nhận diện lại một người. Pseudonymization và de-identification giúp giảm rủi ro nhưng không tương đương một bảo đảm toán học về riêng tư.

### 1.2. Mô hình cũng là bề mặt rò rỉ

Một số kiểu tấn công và rò rỉ thường được nghiên cứu:

- **Membership inference:** suy đoán một bản ghi có thuộc dữ liệu huấn luyện hay không.
- **Model inversion:** suy ra thuộc tính hoặc đại diện gần đúng của dữ liệu từ đầu ra mô hình.
- **Training data extraction/memorization:** khai thác nội dung hiếm mà mô hình đã ghi nhớ.
- **Gradient inversion:** tái dựng một phần dữ liệu từ gradient hoặc cập nhật mô hình.
- **Attribute inference:** suy đoán thuộc tính nhạy cảm từ prediction hoặc embedding.

Mức độ khả thi phụ thuộc kiến trúc, dữ liệu, quyền truy cập, số lần truy vấn và tri thức phụ trợ của kẻ tấn công.

### 1.3. Không có một biện pháp bảo vệ duy nhất

Các lớp bảo vệ giải quyết những rủi ro khác nhau:

| Biện pháp | Mục tiêu chính | Không tự giải quyết |
|---|---|---|
| Data minimization | Giảm lượng dữ liệu thu thập | Rò rỉ từ dữ liệu còn lại |
| Access control/encryption | Bảo vệ dữ liệu khi lưu/truyền và giới hạn người truy cập | Rò rỉ qua model output |
| Federated Learning | Giữ dữ liệu thô tại client/site trong quy trình huấn luyện | Leakage từ gradients/updates |
| Secure aggregation | Che từng update, chỉ tiết lộ aggregate theo protocol | Leakage từ aggregate và các lần quan sát khác |
| Differential Privacy | Giới hạn ảnh hưởng của một đơn vị dữ liệu lên kết quả | Poisoning, availability và mọi dạng lạm dụng khác |

Một hệ thống có thể cần kết hợp nhiều lớp.

## 2. Differential Privacy: định nghĩa và trực giác

### 2.1. Hai tập dữ liệu lân cận

DP định nghĩa mức thay đổi của thuật toán khi đầu vào thay đổi một đơn vị dữ liệu. Trước khi tính privacy budget, phải xác định “một đơn vị” là gì:

- **Record-level:** một ví dụ, một ảnh, một giao dịch hoặc một dòng dữ liệu.
- **User-level:** toàn bộ dữ liệu thuộc về một người dùng, có thể gồm nhiều bản ghi.
- **Organization-level:** toàn bộ đóng góp của một tổ chức/site trong một số bối cảnh liên kết.

Hai tập dữ liệu lân cận có thể khác nhau bởi việc thêm/bớt một đơn vị (add/remove adjacency), hoặc thay một đơn vị bằng một đơn vị khác (replace-one adjacency). Sensitivity và cách tính privacy phải nhất quán với adjacency đã chọn.

### 2.2. Định nghĩa (ε, δ)-DP

Một thuật toán ngẫu nhiên \(M\) thỏa mãn (ε, δ)-differential privacy nếu với mọi cặp dữ liệu lân cận \(D,D'\) và mọi tập kết quả có thể quan sát \(S\):

\[
\Pr[M(D)\in S]
\leq
e^\varepsilon\Pr[M(D')\in S]+\delta.
\]

Trong đó:

- \(M\): thuật toán có thể chứa ngẫu nhiên, ví dụ huấn luyện DP-SGD.
- \(D,D'\): hai tập dữ liệu chỉ khác một đơn vị theo adjacency đã chọn.
- \(S\): một tập các output có thể quan sát.
- \(\varepsilon\): tham số privacy; epsilon nhỏ thường biểu thị bảo đảm chặt hơn.
- \(\delta\): xác suất ngoại lệ cho phép trong bảo đảm approximate DP.

Pure DP có \(\delta=0\). Approximate DP cho phép \(\delta>0\), thường dùng với Gaussian mechanism và các cơ chế thực tế.

### 2.3. Trực giác

Nếu một cá nhân được thêm vào hoặc bỏ khỏi dữ liệu, phân phối kết quả của thuật toán không được thay đổi quá nhiều theo bất đẳng thức trên. Điều này làm giảm khả năng suy luận việc một cá nhân có mặt trong tập dữ liệu chỉ từ output.

DP không nói rằng output không chứa bất kỳ thông tin nào về một cá nhân. Nếu một thuộc tính đã có thể suy ra từ dữ liệu công khai hoặc từ mọi người trong quần thể, DP không xóa bỏ tri thức đó. Bảo đảm tập trung vào ảnh hưởng bổ sung của việc một đơn vị cụ thể tham gia dữ liệu.

### 2.4. Epsilon không phải phần trăm dữ liệu bị lộ

Không diễn giải epsilon là xác suất rò rỉ hoặc phần trăm người dùng được bảo vệ. Epsilon là tham số trong giới hạn tỷ số xác suất. Ý nghĩa thực tế còn phụ thuộc delta, adjacency, composition, sampling, số lần phát hành và prior knowledge.

### 2.5. Chọn adjacency trước khi chọn epsilon

Một mô hình có record-level DP không tự động có user-level DP. Nếu một người đóng góp hàng nghìn bản ghi, việc bảo vệ một bản ghi không bảo vệ toàn bộ đóng góp của người đó ở cùng mức. Cần clipping và accounting theo đúng đơn vị cần bảo vệ.

## 3. Privacy budget và cách đọc (ε, δ)

### 3.1. Epsilon

Epsilon đo mức nới lỏng trong bất đẳng thức DP. Với cùng adjacency, delta và cơ chế, epsilon thấp hơn thường mang lại bảo đảm mạnh hơn nhưng thường yêu cầu thêm noise hoặc giảm số lần sử dụng dữ liệu, làm utility giảm.

### 3.2. Delta

Delta là phần xác suất ngoại lệ trong approximate DP. Delta phải đủ nhỏ so với quy mô và bối cảnh dữ liệu, đồng thời phải được chọn và công bố trước. Không chọn delta chỉ vì nó làm kết quả accountant trông đẹp.

### 3.3. Composition

Nếu cùng dữ liệu được dùng trong nhiều lần phát hành hoặc nhiều bước huấn luyện, privacy loss tích lũy. Không thể báo epsilon của một step như epsilon của toàn bộ quá trình.

Với một chuỗi cơ chế \((\varepsilon_i,\delta_i)\)-DP, kể cả khi lựa chọn cơ chế sau phụ thuộc kết quả trước, basic composition cho một cận đơn giản:

\[
\varepsilon_{\mathrm{total}}\leq\sum_i\varepsilon_i,
\qquad
\delta_{\mathrm{total}}\leq\sum_i\delta_i.
\]

Đây là cận cơ bản có thể khá lỏng. Các accountant hiện đại như Rényi Differential Privacy (RDP) hoặc privacy loss distribution có thể cho cận chặt hơn, nhưng phải dùng đúng giả định và sampling scheme.

### 3.4. Post-processing

Nếu một output đã được tạo bằng cơ chế DP, mọi phép biến đổi tiếp theo chỉ dùng output đó và dữ liệu công khai sẽ không làm suy yếu bảo đảm DP. Đây là post-processing property. Nếu bước sau quay lại truy cập dữ liệu riêng tư, chọn checkpoint theo private validation hoặc phát hành thêm thống kê từ dữ liệu gốc, phần truy cập mới phải được phân tích và account riêng.

### 3.5. Privacy budget không phải ngân sách theo từng file

Budget gắn với toàn bộ chuỗi truy cập và phát hành liên quan đến cùng dữ liệu. Chạy nhiều thử nghiệm, chọn checkpoint, tune hyperparameters hoặc công bố nhiều báo cáo trên cùng tập dữ liệu đều có thể làm tăng privacy loss nếu các thao tác đó phụ thuộc dữ liệu.

### 3.6. Ví dụ đọc báo cáo

Một báo cáo ghi record-level \((\varepsilon=3,\delta=10^{-6})\)-DP cho một lần huấn luyện. Trước khi diễn giải, cần hỏi:

- Adjacency là add/remove hay replace-one?
- Một record tương ứng một người hay một ví dụ?
- Epsilon là của toàn bộ training run hay một phần?
- Accountant và sampling assumption nào được dùng?
- Có bao gồm hyperparameter tuning, checkpoint selection và repeated releases không?
- Output được phát hành cho ai và bao nhiêu lần?

Thiếu các thông tin này thì con số epsilon không đủ để đánh giá bảo đảm.

## 4. Các cơ chế Differential Privacy

### 4.1. Sensitivity

Sensitivity đo mức thay đổi tối đa của hàm \(f\) khi thay một đơn vị dữ liệu lân cận:

\[
\Delta f=\max_{D\sim D'}\|f(D)-f(D')\|.
\]

Norm và adjacency phải được chỉ rõ. Cơ chế thêm noise cần dựa trên sensitivity đã được giới hạn hoặc chứng minh.

### 4.2. Laplace mechanism

Với hàm có L1 sensitivity \(\Delta_1 f\), Laplace mechanism phát hành:

\[
M(D)=f(D)+\operatorname{Laplace}
\left(0,\frac{\Delta_1 f}{\varepsilon}\right).
\]

Trong đó noise được thêm độc lập theo từng thành phần theo cấu hình cơ chế. Laplace mechanism là ví dụ kinh điển cho pure epsilon-DP.

### 4.3. Gaussian mechanism

Gaussian mechanism thêm noise chuẩn:

\[
M(D)=f(D)+\mathcal N(0,\sigma^2 I).
\]

Với L2 sensitivity đã biết, chọn \(\sigma\) đủ lớn để đạt mục tiêu \((\varepsilon,\delta)\)-DP theo một định lý/cận phù hợp. Một cận cổ điển thường được trình bày dưới điều kiện nhất định:

\[
\sigma\geq
\frac{\Delta_2 f\sqrt{2\ln(1.25/\delta)}}{\varepsilon}.
\]

Công thức này là cận đủ đơn giản, không phải accountant tối ưu cho mọi tham số. Không dùng nó thay thế privacy accountant của pipeline thực tế, đặc biệt khi có subsampling và nhiều bước composition.

Một phiên bản cổ điển của cận này giả định \(0<\varepsilon<1\) cùng các điều kiện của Gaussian mechanism tương ứng. Với epsilon lớn hơn hoặc cấu hình khác, cần dùng định lý/công cụ accountant phù hợp thay vì ngoại suy công thức.

### 4.4. Clipping để giới hạn sensitivity

Trong huấn luyện, gradient có thể có norm rất lớn. Clipping từng gradient về giới hạn \(C\):

\[
\bar g_i=g_i\cdot
\min\left(1,\frac{C}{\|g_i\|_2}\right).
\]

Sau clipping, đóng góp của mỗi đơn vị bị giới hạn về norm tối đa \(C\). Đây là nền tảng để thêm Gaussian noise với scale được xác định từ \(C\).

Với add/remove adjacency, sensitivity của tổng clipped contributions có thể bị chặn bởi \(C\); với replace-one adjacency, thay một vector đã clip bằng vector khác có thể tạo chênh lệch đến \(2C\). Sensitivity của trung bình còn phụ thuộc denominator và quy tắc xử lý batch. Cần dùng đúng bound cho adjacency đã công bố.

### 4.5. Noise và utility

Noise lớn hơn thường tăng privacy protection theo cơ chế/accountant đã chọn nhưng làm gradient estimate nhiễu hơn. Mô hình có thể cần nhiều bước hơn, giảm accuracy hoặc không hội tụ. Clipping threshold quá thấp cũng làm gradient bias; quá cao làm sensitivity/noise scale tăng.

## 5. DP-SGD: huấn luyện mạng nơ-ron có Differential Privacy

### 5.1. Gradient thông thường

Với minibatch \(B\), SGD tính gradient trung bình:

\[
g=\frac{1}{|B|}\sum_{i\in B}g_i,
\]

trong đó \(g_i\) là gradient loss của ví dụ \(i\).

### 5.2. Gradient clipping theo từng ví dụ

DP-SGD tính gradient riêng cho từng example, clip mỗi gradient theo norm \(C\), rồi tổng hợp:

\[
\bar g_i=g_i\cdot
\min\left(1,\frac{C}{\|g_i\|_2}\right).
\]

### 5.3. Thêm Gaussian noise

Một dạng cập nhật minibatch:

\[
\tilde g=
\frac{1}{|B|}
\left(
\sum_{i\in B}\bar g_i+
\mathcal N(0,\sigma^2 C^2 I)
\right).
\]

Optimizer cập nhật weights bằng \(\tilde g\). Noise multiplier \(\sigma\), clipping norm \(C\), sampling rate và số steps cùng ảnh hưởng privacy accountant.

### 5.4. Quy trình DP-SGD

1. Chọn đơn vị cần bảo vệ và adjacency.
2. Chọn sampling scheme và batch size.
3. Tính per-example gradients.
4. Clip từng gradient theo norm \(C\).
5. Cộng Gaussian noise vào gradient tổng.
6. Chia theo quy ước batch và cập nhật optimizer.
7. Dùng accountant để tính privacy loss tích lũy.
8. Dừng hoặc điều chỉnh khi đạt privacy budget đã định.

### 5.5. Vì sao cần per-example gradients?

Clipping gradient trung bình của cả batch không tương đương clipping từng cá nhân. Nếu chỉ clip gradient tổng, một ví dụ có thể đóng góp quá lớn trước khi cộng noise. DP-SGD cần giới hạn contribution ở đúng đơn vị adjacency.

### 5.6. Sampling và privacy amplification

Lấy mẫu ngẫu nhiên một phần dữ liệu ở mỗi step có thể khuếch đại privacy theo các định lý tương ứng. Nhưng accountant phải khớp với sampling thực tế:

- Poisson sampling và fixed-size sampling có giả định khác nhau.
- Sampling theo user khác sampling theo record.
- Sampling có replacement khác sampling không replacement.
- Batch construction phụ thuộc dữ liệu có thể làm sai giả định.

Không nhập sampling rate vào accountant theo ước lượng tùy ý.

## 6. Privacy accounting trong huấn luyện

### 6.1. Những yếu tố làm privacy loss tăng

Thông thường, privacy loss tích lũy tăng theo:

- Số bước optimizer.
- Sampling rate.
- Noise multiplier.
- Cách composition/accountant.
- Số lần truy vấn hoặc phát hành phụ thuộc dữ liệu.

Quan hệ không phải lúc nào cũng tuyến tính theo epsilon; phải tính bằng accountant phù hợp.

### 6.2. Rényi Differential Privacy

RDP biểu diễn privacy loss ở nhiều bậc Rényi divergence. Sau khi cộng dồn qua các bước, có thể chuyển sang một cặp \((\varepsilon,\delta)\)-DP cho delta đã chọn. RDP hữu ích trong DP-SGD có sampling và nhiều iterations.

### 6.3. Privacy accountant

Accountant nhận các tham số như noise multiplier, sampling rate, number of steps và loại sampling để ước lượng epsilon tại delta. Báo cáo cần ghi tên thư viện/phiên bản, accountant type và mọi giả định quan trọng.

### 6.4. Early stopping và checkpoint selection

Chọn checkpoint theo validation loss có thể là post-processing nếu validation set không riêng tư hoặc việc lựa chọn không tạo thêm truy cập dữ liệu riêng tư. Nếu validation chứa dữ liệu nhạy cảm và được truy vấn lặp lại, việc tune và chọn checkpoint có thể tiêu thụ thêm privacy budget. Cần tính đúng luồng dữ liệu.

### 6.5. Hyperparameter tuning

Thử nhiều clipping norms, noise multipliers, learning rates hoặc architectures trên cùng dữ liệu riêng tư có thể phát sinh privacy loss. Dùng public validation data, private hyperparameter selection có DP hoặc tính toàn bộ các lần truy cập trong ngân sách.

### 6.6. Báo cáo minh bạch

Một báo cáo DP-SGD tối thiểu nên nêu:

- Đơn vị bảo vệ: record/user/site.
- Adjacency definition.
- Dataset size và sampling unit.
- Batch size, sampling rate, epochs/steps.
- Clipping norm và norm type.
- Noise multiplier.
- Accountant, phiên bản và delta.
- Epsilon cuối cùng.
- Các lần tuning/checkpoint selection có tính vào budget hay không.

## 7. Ví dụ DP-SGD với PyTorch và Opacus

Ví dụ dưới đây minh họa API phổ biến của Opacus cho một classifier. Phiên bản thư viện có thể thay đổi API và yêu cầu model compatibility; cần kiểm tra đúng version trước khi triển khai. Epsilon chỉ có ý nghĩa khi accountant và sampling assumptions phản ánh đúng data loader cùng toàn bộ training run.

### 7.1. Chuẩn bị model và optimizer

~~~python
import torch
from torch import nn
from opacus import PrivacyEngine

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = nn.Sequential(
    nn.Flatten(),
    nn.Linear(28 * 28, 256),
    nn.ReLU(),
    nn.Linear(256, 10),
).to(device)

optimizer = torch.optim.SGD(
    model.parameters(),
    lr=0.05,
    momentum=0.9,
)
criterion = nn.CrossEntropyLoss()
~~~

### 7.2. Chuyển training sang DP-SGD

~~~python
privacy_engine = PrivacyEngine(accountant="rdp")

model, optimizer, private_loader = privacy_engine.make_private(
    module=model,
    optimizer=optimizer,
    data_loader=train_loader,
    noise_multiplier=1.1,
    max_grad_norm=1.0,
)
~~~

Ở đây, noise multiplier và clipping norm chỉ là giá trị minh họa, không phải khuyến nghị mặc định. Hãy chọn chúng theo privacy target, dataset, số steps và utility experiments.

### 7.3. Training loop và đọc epsilon

~~~python
for epoch in range(num_epochs):
    model.train()
    for inputs, targets in private_loader:
        inputs = inputs.to(device)
        targets = targets.to(device)
        optimizer.zero_grad(set_to_none=True)
        logits = model(inputs)
        loss = criterion(logits, targets)
        loss.backward()
        optimizer.step()

    epsilon = privacy_engine.get_epsilon(delta=1e-6)
    print(
        f"epoch={epoch + 1}, "
        f"epsilon={epsilon:.3f}, delta={1e-6}"
    )
~~~

Đoạn code giả định train_loader được tạo từ train_dataset, num_epochs đã được cấu hình và optimizer được tạo sau khi model đã chuyển đến device. Trong một số phiên bản, model cần được wrap/validate theo hướng dẫn của Opacus. Kiểm tra cảnh báo về unsupported layers, per-sample gradients, data sampling và secure random number generation.

Ví dụ này minh họa record-level DP nếu mỗi sample của train_loader chính là đơn vị adjacency. Nếu một người có nhiều samples, kết quả epsilon không tự động là user-level DP.

Nếu threat model yêu cầu cryptographically secure randomness, cấu hình secure random generator theo hướng dẫn của phiên bản Opacus đang dùng (ví dụ secure mode và dependency tương ứng) rồi xác minh nó được bật trong training run.

### 7.4. Những điều code không tự chứng minh

Chỉ gọi PrivacyEngine không đủ để tuyên bố toàn bộ hệ thống đạt DP. Cần xác nhận:

- Accountant ghi nhận đúng số steps và sampling rate.
- Đơn vị adjacency là đơn vị muốn bảo vệ.
- Không có đường huấn luyện hoặc release khác bỏ qua DP.
- Validation, tuning và checkpoint selection không làm phát sinh truy cập riêng tư ngoài budget.
- Model artifact và mọi output phát hành thuộc phạm vi bảo đảm được mô tả.

## 8. Record-level và user-level DP

### 8.1. Record-level DP

Một record được thêm/bớt hoặc thay đổi trong adjacency. Phù hợp khi mỗi record tương ứng một đơn vị có ý nghĩa và một người chỉ đóng góp rất ít record, hoặc mục tiêu nghiên cứu thực sự là bảo vệ từng record.

### 8.2. User-level DP

Một user có thể đóng góp nhiều interactions, ảnh, tin nhắn hoặc samples. User-level DP định nghĩa adjacency theo toàn bộ dữ liệu của user. Để bảo vệ user, cần giới hạn tổng contribution của user trong mỗi lần tham gia:

1. Gom contribution theo user.
2. Clip norm của update/contribution ở cấp user.
3. Tổng hợp các user updates.
4. Thêm noise theo sensitivity user-level.
5. Dùng accountant theo sampling users.

### 8.3. Vì sao record-level không tự thành user-level?

Nếu một người có \(m\) records, composition của nhiều records có thể làm privacy loss lớn hơn nhiều so với bảo đảm cho một record. Không thể chỉ đổi tên báo cáo thành user-level mà không thay adjacency, clipping và accountant.

### 8.4. Contribution bounding

Trong dữ liệu có số record mỗi user không đồng đều, cần giới hạn số records hoặc tổng norm contribution của từng user. Nếu không, người dùng hoạt động nhiều có thể có ảnh hưởng lớn hơn và sensitivity tăng.

### 8.5. Cân bằng bảo vệ và utility

User-level DP thường khó hơn record-level vì một user đóng góp nhiều dữ liệu. Clipping theo user và noise có thể làm utility giảm; cần đo theo số users, phân phối số contributions và các nhóm người dùng.

## 9. Federated Learning là gì?

### 9.1. Ý tưởng cơ bản

Federated Learning phối hợp huấn luyện giữa nhiều client hoặc tổ chức mà dữ liệu thô thường không được chuyển về một kho tập trung. Server gửi model hiện tại, client huấn luyện cục bộ rồi gửi updates về để tổng hợp.

### 9.2. Cross-device và cross-silo

- **Cross-device FL:** nhiều thiết bị cá nhân, số lượng lớn, online không ổn định, tài nguyên hạn chế và client có thể rời phiên bất kỳ lúc nào.
- **Cross-silo FL:** một số tổ chức/hospital/bank/lab, số lượng client nhỏ hơn, kết nối ổn định hơn nhưng yêu cầu governance, legal agreement và trust giữa tổ chức.

Threat model và cách chọn client khác nhau giữa hai bối cảnh.

Trong cross-silo, một client thường là một tổ chức/site; bảo đảm client-level khi đó có thể là organization-level, không đồng nghĩa user-level cho từng bệnh nhân hoặc khách hàng trong site.

### 9.3. Luồng Federated Learning

~~~mermaid
flowchart TD
    S[Coordinator sends global model] --> A[Client A trains locally]
    S --> B[Client B trains locally]
    S --> C[Client C trains locally]
    A --> U[Client updates]
    B --> U
    C --> U
    U --> G[Aggregate updates]
    G --> N[New global model]
    N --> S
    A -. raw data stays local .-> A
    B -. raw data stays local .-> B
    C -. raw data stays local .-> C
~~~

Hình mô tả luồng khái niệm. Tùy kiến trúc, server có thể gửi model weights, optimizer state hoặc compressed deltas; client có thể gửi gradients, model deltas hoặc sufficient statistics.

### 9.4. Local training

Client nhận global model, chạy một hoặc nhiều local steps trên dữ liệu riêng, rồi gửi update. Local data có thể vẫn nằm tại thiết bị/site, nhưng model update là dữ liệu phát sinh từ quá trình học và cần được bảo vệ.

## 10. Federated Averaging (FedAvg)

### 10.1. Local updates

Ở round \(t\), server gửi weights \(w_t\) đến các client được chọn. Client \(k\) huấn luyện cục bộ để tạo \(w_{t+1}^{(k)}\) hoặc update \(\Delta_k=w_{t+1}^{(k)}-w_t\).

### 10.2. Weighted aggregation

FedAvg tổng hợp theo số lượng ví dụ cục bộ:

\[
w_{t+1}=
\sum_{k\in S_t}
\frac{n_k}{\sum_{j\in S_t}n_j}
w_{t+1}^{(k)},
\]

trong đó \(S_t\) là tập client tham gia round và \(n_k\) là số examples client k dùng trong local training.

Nếu tổng hợp model deltas:

\[
\Delta_t=
\sum_{k\in S_t}
\frac{n_k}{\sum_{j\in S_t}n_j}\Delta_k,
\qquad
w_{t+1}=w_t+\Delta_t.
\]

Đây là FedAvg cơ bản. Các hệ thống thực tế có thể giới hạn client contribution, số local steps, sample weights hoặc dùng thuật toán khác để xử lý non-IID data.

### 10.3. Local epochs và communication rounds

Tăng số local epochs giảm số lần phải liên lạc server cho cùng lượng local compute, nhưng có thể làm client models drift xa nhau khi dữ liệu non-IID. Quá ít local work làm communication overhead lớn.

### 10.4. Ví dụ tính FedAvg

Giả sử có hai client:

- Client A có 100 samples và model weight sau local training là 2,0.
- Client B có 300 samples và model weight sau local training là 3,0.

FedAvg:

\[
w_{\mathrm{new}}=
\frac{100}{400}\times2,0+
\frac{300}{400}\times3,0
=2,75.
\]

Đây là ví dụ một tham số vô hướng. Với neural network, phép tổng hợp áp dụng theo từng tensor có shape tương thích và cần quy tắc riêng cho non-floating buffers.

### 10.5. Weighted aggregation có thể ảnh hưởng privacy

Nếu trọng số \(n_k\) không bị giới hạn, client có lượng dữ liệu lớn có thể có contribution lớn hơn. Trong user-level DP, cần xác định sensitivity của weighted update, cap contribution hoặc dùng weighting scheme có phân tích privacy phù hợp. Không mặc định FedAvg weighting đã tương thích với user-level clipping.

## 11. Non-IID data và hệ thống không đồng nhất

### 11.1. Statistical heterogeneity

Dữ liệu client thường không cùng phân phối:

- Một hospital có nhóm bệnh nhân khác hospital khác.
- Một thiết bị dùng trong khu vực/ngôn ngữ khác.
- Người dùng có tần suất và loại tương tác khác nhau.
- Các site có quy trình thu thập hoặc label policy khác nhau.

Đây là non-IID data. Global model có thể tối ưu tốt trung bình nhưng kém trên một số client hoặc nhóm nhỏ.

### 11.2. Client drift

Khi mỗi client thực hiện nhiều local steps trên dữ liệu riêng, local update có thể hướng theo mục tiêu cục bộ khác nhau. Aggregation có thể dao động hoặc hội tụ chậm.

### 11.3. System heterogeneity

Client có CPU/GPU, memory, network, battery và availability khác nhau. Client chậm có thể bỏ lỡ round; client được chọn thường xuyên có thể trở nên đại diện quá mức.

### 11.4. Client sampling bias

Nếu chỉ client online hoặc có kết nối tốt được chọn, tập tham gia có thể khác population mục tiêu. Cần báo participation rate, client availability và phân phối đặc điểm của participants so với non-participants.

### 11.5. Phương pháp giảm ảnh hưởng non-IID

Có thể cân nhắc:

- Giảm local epochs hoặc local learning rate.
- FedProx hoặc các regularization cho local objectives.
- Server momentum/adaptive aggregation.
- Personalized FL hoặc clustered FL.
- Reweighting và client sampling có kiểm soát.
- Đánh giá per-client và subgroup metrics.

Không có thuật toán nào giải quyết mọi dạng non-IID. Biện pháp cần được đánh giá trên loại heterogeneity thực tế.

## 12. Secure aggregation và các lớp bảo vệ trong FL

### 12.1. Secure aggregation

Secure aggregation là giao thức mật mã cho phép server nhận tổng hoặc aggregate của nhiều client updates mà không quan sát từng update riêng lẻ, dưới các giả định về giao thức, số client tham gia và mức collusion.

### 12.2. Secure aggregation không phải DP

Secure aggregation che từng update trong quá trình tổng hợp. Nhưng aggregate vẫn có thể tiết lộ thông tin nếu nhóm quá nhỏ, server quan sát nhiều tập con khác nhau hoặc có collusion. DP thêm noise để giới hạn ảnh hưởng của một đơn vị lên output. Hai kỹ thuật giải quyết rủi ro khác nhau và có thể kết hợp.

### 12.3. Encryption in transit/at rest

TLS và encryption at rest bảo vệ dữ liệu khi truyền hoặc lưu. Khi server giải mã và xử lý update, dữ liệu có thể vẫn nhìn thấy với server. Encryption không tự tạo DP.

### 12.4. Trusted execution environments

TEE có thể chạy aggregation trong vùng thực thi được bảo vệ, nhưng cần xét trust vào hardware vendor, attestation, side channels, firmware và operational controls. TEE không thay thế threat analysis.

### 12.5. Tóm tắt lớp bảo vệ

| Kỹ thuật | Bảo vệ điều gì? | Giả định/giới hạn |
|---|---|---|
| FL | Dữ liệu thô thường ở local site | Updates vẫn có thể rò rỉ |
| Secure aggregation | Server không thấy từng update riêng | Protocol, threshold, collusion và dropout assumptions |
| Central DP | Output aggregate/model có giới hạn ảnh hưởng | Aggregator thường thấy raw updates trước noise |
| Distributed DP | Noise được đóng góp phân tán trước khi server thấy aggregate | Cần đủ honest clients và protocol đúng |
| Local DP | Client perturb dữ liệu/update trước khi gửi | Utility thường giảm mạnh hơn với cùng privacy target |
| Encryption | Bảo vệ dữ liệu khi truyền/lưu | Không che dữ liệu khỏi endpoint được phép xử lý |

## 13. Kết hợp Differential Privacy với Federated Learning

### 13.1. Central DP trong FL

Client gửi updates đến server. Server clip từng update, aggregate rồi thêm noise trước khi phát hành global model. Bảo đảm có thể ở mức user-level nếu mỗi client tương ứng một user và clipping/accounting được thiết kế đúng.

Nhược điểm: server có thể nhìn thấy updates riêng trước khi clipping/noise, nên central DP không tự bảo vệ khỏi một server tò mò.

### 13.2. Distributed DP

Nhiều client đóng góp noise shares để aggregate đã nhiễu trước khi server quan sát. Thường kết hợp secure aggregation để server chỉ thấy aggregate. Bảo đảm phụ thuộc số client thực sự đóng góp noise, dropout, collusion và protocol.

### 13.3. Local DP

Client tự thêm noise vào dữ liệu hoặc update trước khi gửi. Server không cần được tin cậy để thêm noise đúng. Đổi lại, noise được thêm trước khi tổng hợp nhiều client nên utility có thể giảm đáng kể.

### 13.4. Client-level clipping

Một update \(\Delta_k\) được clip:

\[
\bar\Delta_k=
\Delta_k\cdot
\min\left(1,\frac{C}{\|\Delta_k\|_2}\right).
\]

Sau đó aggregate các clipped updates và thêm Gaussian noise theo sensitivity, số client và quy ước trung bình/tổng. Nếu dùng weighted updates, cần phân tích sensitivity tương ứng thay vì áp dụng công thức không đổi.

### 13.5. Noise scale và số client

Trong aggregate của nhiều client, noise có thể được hiệu chỉnh theo tổng sensitivity. Distributed noise cần bảo đảm tổng noise variance đạt target sau khi xét dropout. Không chia noise tùy ý cho số client ban đầu nếu số client thực sự tham gia có thể thay đổi.

### 13.6. Accounting theo round

Mỗi round chọn một tập client và phát hành global model. Privacy accountant phải mô hình hóa sampling clients, clipping, noise và số rounds. Nếu client-level DP là mục tiêu, sampling rate phải tính theo population users/sites tương ứng.

## 14. Rò rỉ từ gradients và model updates

### 14.1. Gradient inversion

Gradient có thể chứa cấu trúc của input hoặc label, đặc biệt trong một số điều kiện batch nhỏ, kiến trúc và layer đầu. Attacker có thể tối ưu một input giả sao cho gradient của nó gần gradient quan sát được.

### 14.2. Membership inference

Attacker có thể so sánh confidence, loss hoặc các tín hiệu model output để suy đoán một record/user có thuộc training data. FL không loại bỏ rủi ro này vì global model vẫn được phát hành hoặc truy vấn.

### 14.3. Model inversion và memorization

Mô hình có thể ghi nhớ ví dụ hiếm hoặc thuộc tính nhạy cảm. Truy vấn có chọn lọc hoặc phân tích embedding/logits có thể làm lộ một phần thông tin.

### 14.4. Secure aggregation giúp gì?

Secure aggregation làm server khó quan sát update của từng client trong một round. Nó không loại bỏ leakage từ global model, aggregate qua nhiều rounds, client collusion hoặc output API.

### 14.5. DP giúp gì?

DP giới hạn mức độ một user/record có thể làm thay đổi phân phối output được bảo vệ, với điều kiện clipping, noise và accounting đúng. Nó không bảo đảm mọi thuộc tính suy ra từ output đều vô hại và không ngăn dữ liệu công khai được suy luận.

## 15. FL có thể bị tấn công như thế nào?

### 15.1. Model poisoning

Client độc hại gửi update được thiết kế để làm sai global model. Một client có thể cố tình gửi gradient lớn, sai hướng hoặc payload bất thường.

### 15.2. Backdoor attacks

Update độc hại có thể khiến model phản ứng theo một trigger cụ thể trong khi metric tổng thể vẫn tốt. Cần đánh giá trigger tests và behavior ở các subgroup/input patterns.

### 15.3. Sybil clients

Attacker tạo nhiều client giả để tăng ảnh hưởng trong aggregation hoặc vượt ngưỡng giả định của secure aggregation/distributed DP. Identity, enrollment và rate limiting là thành phần của threat model.

### 15.4. Robust aggregation

Một số phương pháp robust aggregation loại outlier hoặc dùng median/trimmed mean. Tuy nhiên, chúng có thể giảm utility khi clients thực sự non-IID và có thể xung đột với secure aggregation vì server không nhìn thấy từng update. Cần đánh giá cả robustness, privacy và fairness.

### 15.5. DP không phải cơ chế chống poisoning

DP giới hạn ảnh hưởng của một đơn vị theo sensitivity/noise assumptions; nó không thay thế authentication, client integrity, anomaly detection, robust aggregation hoặc incident response. Một attacker kiểm soát nhiều identities hoặc khai thác lỗi protocol vẫn có thể gây hại.

## 16. Đánh đổi giữa privacy, utility và hệ thống

### 16.1. Privacy-utility trade-off

Tăng noise hoặc giảm contribution bound thường làm privacy mạnh hơn theo accountant nhưng làm gradient/update kém chính xác. Hệ quả có thể gồm:

- Accuracy/F1 giảm.
- Convergence chậm hơn.
- Cần nhiều rounds hoặc data hơn.
- Một số class/segment hiếm suy giảm mạnh.
- Personalization kém hơn.

### 16.2. Communication cost

FL truyền model weights/updates nhiều lần. Với model lớn, chi phí network và năng lượng có thể cao; client có kết nối yếu có thể không hoàn thành round.

### 16.3. Computation và battery

DP-SGD cần per-example gradients, clipping và noise. Trên thiết bị nhỏ, memory và compute overhead có thể đáng kể. Cross-device FL còn cần cân nhắc battery, thermal throttling và background execution.

### 16.4. Fairness

Global average metric có thể che giấu client/site nhỏ hoặc nhóm yếu thế. DP noise có thể làm nhóm có ít dữ liệu suy giảm mạnh hơn. Client sampling có thể loại nhóm ít online. Báo per-client/per-group metrics và participation rates.

### 16.5. Robustness

DP không bảo đảm robustness với adversarial inputs. FL không tự bảo đảm các clients là honest. Cần đánh giá robustness và privacy như hai trục riêng.

### 16.6. Governance và consent

Giữ dữ liệu tại local site không tự động tạo quyền sử dụng dữ liệu. Cần kiểm tra mục đích xử lý, consent/legal basis, data sharing agreements, retention, data residency và quyền rút lui.

## 17. Thiết kế đánh giá có trách nhiệm

### 17.1. Viết threat model

Nêu rõ:

- Tài sản cần bảo vệ: record, user, organization, model, update hay metadata.
- Attacker: server tò mò, client độc hại, người dùng API, insider hoặc bên thứ ba.
- Quyền truy cập: raw updates, aggregate, model weights, logits, query API hay logs.
- Kiến thức phụ trợ và khả năng collusion.
- Mức bảo vệ cần đạt và rủi ro còn chấp nhận.

Không nói “dữ liệu an toàn” nếu chưa nêu attacker và phạm vi.

### 17.2. Privacy evaluation

Với DP, báo epsilon/delta, adjacency, unit, accountant, clipping, noise, sampling và composition. Với FL, báo client participation, secure aggregation assumptions, dropout và server visibility.

### 17.3. Attack-based evaluation

Có thể kiểm tra:

- Membership inference attack success/AUC.
- Gradient reconstruction quality.
- Attribute inference.
- Model extraction hoặc output leakage.
- Poisoning/backdoor success rate.

Attack không thành công trong một thiết lập không chứng minh không tồn tại attack khác. Ghi rõ attacker capability, data split và baseline.

### 17.4. Utility evaluation

Đánh giá trên held-out data theo task metrics; thêm per-class, per-site, per-user-group và distribution-shift tests. Với FL, báo global metric cùng phân phối metric giữa clients, không chỉ weighted mean.

### 17.5. System evaluation

Đo:

- Communication bytes/round.
- Số client tham gia và dropout rate.
- Round duration và straggler behavior.
- Client/server compute và memory.
- Battery/energy nếu có.
- Model size và inference latency.

### 17.6. Reproducibility

Ghi random seeds, client sampling, data partitions, optimizer, local epochs, rounds, DP parameters, accountant version, secure aggregation protocol, software/hardware versions và mọi exclusion.

## 18. Ví dụ FedAvg tổng hợp client updates

Đoạn code sau minh họa weighted averaging cho các floating-point model deltas có cùng keys và shapes. Nó không triển khai secure aggregation hoặc DP; không dùng trực tiếp cho dữ liệu nhạy cảm nếu chưa thêm các lớp bảo vệ cần thiết.

~~~python
import torch

def fedavg_deltas(client_updates):
    total_examples = sum(
        item["num_examples"] for item in client_updates
    )
    if total_examples <= 0:
        raise ValueError("total_examples must be positive")

    keys = set(client_updates[0]["delta"].keys())
    for item in client_updates[1:]:
        if set(item["delta"].keys()) != keys:
            raise ValueError("client update keys do not match")

    aggregated = {}
    for key in keys:
        reference = client_updates[0]["delta"][key]
        if not torch.is_floating_point(reference):
            raise TypeError(f"delta {key} must be floating point")

        value = torch.zeros_like(reference)
        for item in client_updates:
            weight = item["num_examples"] / total_examples
            delta = item["delta"][key]
            if delta.shape != reference.shape:
                raise ValueError(f"shape mismatch for {key}")
            value.add_(delta, alpha=weight)
        aggregated[key] = value

    return aggregated


# Server update:
# global_state[key] += aggregated_delta[key]
~~~

Code chỉ xử lý aggregation logic cơ bản. Production cần xác thực client, giới hạn contribution, xử lý client dropout, kiểm tra tensor metadata, bảo vệ transport, secure aggregation nếu threat model yêu cầu và privacy accounting nếu tuyên bố DP.

## 19. Ví dụ client-level clipping và noise

Đoạn dưới minh họa ý tưởng trên một update vector đã flatten. Đây không phải implementation DP hoàn chỉnh: cần xác định adjacency, sampling, aggregation denominator, sensitivity, noise calibration và accountant cho toàn bộ rounds.

~~~python
import torch

def clip_client_update(update, max_norm):
    norm = torch.linalg.vector_norm(update)
    factor = torch.clamp(
        max_norm / (norm + 1e-12),
        max=1.0,
    )
    return update * factor


def noisy_sum(clipped_updates, noise_std):
    if not clipped_updates:
        raise ValueError("at least one client update is required")

    total = torch.zeros_like(clipped_updates[0])
    for update in clipped_updates:
        total.add_(update)

    noise = torch.randn_like(total) * noise_std
    return total + noise
~~~

Trong ví dụ, noise_std phải được tính từ sensitivity và privacy target. Nếu phát hành average, mẫu số phải được xử lý nhất quán với client sampling và số client thực tế; số client thay đổi do dropout có thể ảnh hưởng sensitivity. Không lấy noise_std tùy ý rồi gắn nhãn output là DP.

Hàm randn_like ở đây chỉ minh họa phép cộng Gaussian noise và dùng RNG mặc định của PyTorch; nó không tự bảo đảm cryptographically secure randomness. Hệ thống cần DP production phải dùng cơ chế sinh số ngẫu nhiên phù hợp với threat model và thư viện DP đã được kiểm tra.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| Dữ liệu không rời thiết bị nghĩa là riêng tư tuyệt đối | Updates và model có thể rò rỉ thông tin |
| FL đồng nghĩa DP | FL thay đổi vị trí dữ liệu; DP giới hạn ảnh hưởng của một đơn vị |
| Epsilon là xác suất bị lộ | Epsilon là tham số trong bất đẳng thức DP |
| DP-SGD chỉ cần thêm Gaussian noise vào gradient batch | Cần per-example clipping, noise, sampling assumptions và accounting |
| Record-level DP bảo vệ cả người dùng | Cần user-level adjacency và contribution bounding |
| Secure aggregation làm model không rò rỉ | Nó che individual updates trong protocol, không che mọi aggregate/model output |
| Encryption thay thế DP | Encryption bảo vệ khi lưu/truyền, DP giới hạn ảnh hưởng qua output |
| DP chống model poisoning | Cần cơ chế xác thực và robust FL riêng |
| Accuracy tổng không giảm nghĩa là FL công bằng | Client/site nhỏ có thể chịu suy giảm lớn |
| Một epsilon bất kỳ chứng minh hệ thống an toàn | Cần adjacency, delta, accountant, composition và threat model |
| Attack không thành công nghĩa là không rò rỉ | Attack evaluation chỉ kiểm tra threat model và attack đã thử |
| Model update không phải dữ liệu cá nhân | Update có thể chứa thông tin từ local training examples |

## 21. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Diễn giải DP

Một thuật toán được báo cáo là (ε=2, δ=10^-6)-DP. Giải thích hai tham số này thể hiện điều gì và nêu hai thông tin còn thiếu trước khi đánh giá bảo đảm.

### Bài 2 — Adjacency

Một người dùng có 500 bản ghi giao dịch. Nếu adjacency chỉ thay đổi một giao dịch, bảo đảm đó là record-level hay user-level? Cần thay đổi gì để bảo vệ toàn bộ đóng góp của người dùng?

### Bài 3 — Clipping

Một gradient có L2 norm bằng 10 và clipping norm C=2. Tính hệ số clipping và norm sau clipping.

### Bài 4 — Gaussian mechanism

Một hàm có L2 sensitivity bằng 1. Cơ chế thêm Gaussian noise với standard deviation 2. Nêu vì sao chỉ biết hai số này vẫn chưa đủ để kết luận epsilon/delta chính xác.

### Bài 5 — FedAvg

Client A có 100 samples và update scalar là 0,2. Client B có 300 samples và update scalar là 0,4. Tính weighted average update.

### Bài 6 — FL và DP

Một hệ thống FL giữ dữ liệu tại client nhưng gửi gradient thô về server. Nêu hai rủi ro còn lại và hai kỹ thuật có thể kết hợp để giảm rủi ro.

### Bài 7 — User-level DP

Vì sao clipping từng record không tự bảo đảm user-level DP khi một user có nhiều records? Nêu cách giới hạn contribution ở cấp user.

### Bài 8 — Secure aggregation

Secure aggregation cho server thấy tổng update của 3 clients. Vì sao điều này chưa đủ để khẳng định có DP?

### Bài 9 — Đánh giá FL

Global accuracy tăng từ 88% lên 90%, nhưng accuracy ở một site nhỏ giảm từ 82% xuống 70%. Có nên kết luận mô hình mới tốt hơn không? Cần bổ sung phân tích nào?

### Lời giải tự đối chiếu

**Bài 1.** Epsilon giới hạn tỷ số xác suất giữa output trên hai tập dữ liệu lân cận; delta là xác suất ngoại lệ trong approximate DP. Cần biết adjacency/unit được bảo vệ, accountant/composition, sampling assumptions và toàn bộ số lần phát hành.

**Bài 2.** Đây là record-level adjacency vì chỉ một giao dịch thay đổi. Để user-level DP, định nghĩa adjacency theo toàn bộ 500 records của user, giới hạn tổng contribution của user và tính privacy budget theo sampling users.

**Bài 3.** Hệ số \(C/\|g\|=2/10=0,2\). Gradient sau clipping có norm 2.

**Bài 4.** Cần biết epsilon/delta target, sensitivity convention, cơ chế Gaussian và định lý/cận được dùng; nếu là nhiều bước còn cần composition/accountant. Một standard deviation riêng lẻ không xác định privacy guarantee đầy đủ.

**Bài 5.** Weighted average \(=(100/400)\times0,2+(300/400)\times0,4=0,35\).

**Bài 6.** Gradient inversion và membership inference vẫn có thể xảy ra. Có thể dùng secure aggregation để che từng client update và user-level DP để giới hạn ảnh hưởng của từng client/user lên aggregate/model.

**Bài 7.** Một user đóng góp nhiều record nên tổng ảnh hưởng có thể lớn dù mỗi record đã clip. Cần gom contribution theo user, clip tổng user update và account theo sampling users.

**Bài 8.** Secure aggregation che individual updates nhưng không thêm noise theo cơ chế DP và không chứng minh giới hạn ảnh hưởng của một client lên aggregate. Cần adjacency, sensitivity, noise mechanism và accountant.

**Bài 9.** Chưa thể kết luận tốt hơn nếu site nhỏ là nhóm quan trọng. Cần xem per-site sample size/uncertainty, label quality, client participation, fairness constraints và liệu site đó có bị distribution shift hay không; quyết định phải xét ngưỡng nghiệp vụ.

## 22. Checklist nghiên cứu và triển khai có trách nhiệm

- [ ] Xác định dữ liệu nhạy cảm và mục đích sử dụng.
- [ ] Viết threat model và attacker capabilities.
- [ ] Xác định đơn vị cần bảo vệ: record, user hay organization.
- [ ] Chọn add/remove hoặc replace-one adjacency.
- [ ] Phân biệt DP, FL, secure aggregation và encryption.
- [ ] Với DP-SGD, ghi clipping norm, noise multiplier, sampling và số steps.
- [ ] Dùng accountant phù hợp và tính composition qua toàn bộ releases.
- [ ] Tính cả hyperparameter tuning/checkpoint selection nếu truy cập dữ liệu riêng tư.
- [ ] Với FL, ghi cross-device/cross-silo, client sampling và dropout assumptions.
- [ ] Bảo vệ updates bằng transport/security controls và secure aggregation khi phù hợp.
- [ ] Nếu cần user-level DP, clip và account theo user contribution.
- [ ] Đánh giá gradient leakage, membership inference và poisoning theo threat model.
- [ ] Báo utility tổng thể và per-client/per-group metrics.
- [ ] Đo communication, compute, energy và participation rates.
- [ ] Kiểm tra fairness, non-IID data và distribution shift.
- [ ] Ghi data lineage, consent/governance, retention và access policy.
- [ ] Lưu code, config, seeds, library versions và accountant reports.
- [ ] Công bố assumptions, privacy limits và residual risks.

**Ghi nhớ:** Differential Privacy giới hạn định lượng mức ảnh hưởng của một đơn vị dữ liệu lên kết quả; Federated Learning thay đổi nơi dữ liệu được lưu và cách các bên phối hợp huấn luyện. FL không tự động tạo DP, secure aggregation không thay thế noise/accounting, và encryption không ngăn mọi leakage tại endpoint. Muốn bảo vệ người dùng thực sự, phải xác định đúng đơn vị adjacency, clip contribution, thêm noise theo cơ chế có chứng minh, tính privacy loss qua mọi rounds/releases và đánh giá cả utility, fairness, robustness lẫn rủi ro hệ thống. Hãy công bố rõ **điều gì được bảo vệ, trước đối thủ nào, theo giả định nào và những rủi ro nào vẫn còn**.
