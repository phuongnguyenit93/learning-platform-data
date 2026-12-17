# Thiết lập baseline và kiểm tra mô hình trên một batch nhỏ

> **Chương:** Quy trình huấn luyện  
> **Module:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **baseline** trong một thí nghiệm học sâu và phân biệt baseline dữ liệu, baseline mô hình đơn giản và baseline mạng nơ-ron.
2. Thiết lập một thí nghiệm có cùng dữ liệu, cách chia tập, tiền xử lý, metric và ngân sách để so sánh các phương pháp một cách có ý nghĩa.
3. Kiểm tra một **batch nhỏ** từ Dataset/DataLoader, xác minh shape, dtype, nhãn, mask và miền giá trị trước khi huấn luyện.
4. Chạy thử **forward → loss → backward → optimizer step**, xác nhận các gradient và tham số thực sự thay đổi.
5. Thực hiện phép thử **overfit một batch cố định** và hiểu những lỗi mà phép thử này có thể hoặc không thể phát hiện.
6. Phân tích các trường hợp loss không giảm, metric bất thường, `NaN`/`inf`, gradient bằng `None` hoặc dự đoán chỉ một lớp.
7. Báo cáo kết quả baseline có thể tái lập và mở rộng quy trình kiểm tra cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## 1. Vì sao phải thiết lập baseline trước khi huấn luyện mô hình phức tạp?

Một mô hình sâu đạt accuracy 90% không tự nó chứng minh mô hình hữu ích. Nếu 95% mẫu thuộc lớp phổ biến và dự đoán lớp đó luôn đúng 95%, mạng sâu đang kém hơn một quy tắc không cần huấn luyện. Tương tự, một mô hình Transformer có loss thấp nhưng cần thời gian gấp 20 lần một CNN nhỏ mà chỉ cải thiện metric không đáng kể có thể không phù hợp ràng buộc triển khai.

**Baseline** là mốc so sánh được định nghĩa rõ để trả lời:

- Bài toán có thể giải ở mức nào nếu chỉ dùng quy tắc đơn giản hoặc mô hình nhỏ?
- Pipeline dữ liệu, loss, nhãn và metric đã hợp lệ đến mức mô hình có thể học chưa?
- Kiến trúc hay thuật toán mới thật sự cải thiện so với phương án trước ở cùng tiêu chí không?
- Cải thiện có xứng đáng với thời gian huấn luyện, bộ nhớ, độ trễ và độ phức tạp tăng thêm không?

Baseline tốt phải **đơn giản, có thể chạy lại, có kết quả đo được trên dữ liệu độc lập**. Baseline không nhất thiết yếu; một mô hình tuyến tính mạnh trên embedding tiền huấn luyện có thể là mốc khá khó vượt.

### 1.1. Ba tầng baseline

| Tầng | Ví dụ | Điều giúp kiểm tra |
|---|---|---|
| **Quy tắc không học từ đặc trưng** | Luôn chọn lớp đa số, dự đoán giá trị trung vị, xếp theo độ phổ biến | Giá trị của việc học có vượt qua thói quen phân phối nhãn không? |
| **Mô hình truyền thống/đơn giản** | Logistic regression, linear probe, cây quyết định nhỏ, hồi quy tuyến tính | Tín hiệu trong đặc trưng đầu vào có đủ cho mô hình đơn giản không? |
| **Mạng nơ-ron tối giản** | MLP ít tầng, CNN nhỏ, encoder đóng băng + linear head | DataLoader, loss, gradient và optimizer đã hoạt động trong hệ học sâu chưa? |

Trong một nghiên cứu so sánh, có thể cần cả ba. Mỗi baseline phải được xây dựng **chỉ từ dữ liệu train**, không dùng nhãn validation/test để điều chỉnh quy tắc.

### 1.2. Baseline không phải “mô hình trước khi làm mọi thứ cho đúng”

Một baseline thiếu kiểm soát — ví dụ lấy trung bình toàn bộ dữ liệu trước khi chia tập, cho mô hình nhìn nhãn test hoặc không lưu seed — không phải mốc công bằng. Độ đơn giản của mô hình không bào chữa cho việc rò rỉ dữ liệu hoặc metric tính sai.

Baseline nên đi cùng **hợp đồng thí nghiệm**: dữ liệu nào được phép thấy, target có ý nghĩa gì, phép tiền xử lý nào được fit trên train, metric chính là gì, điều kiện nào coi là đạt và công bố giới hạn ra sao.

## 2. Xác định bài toán, đơn vị quan sát và metric trước khi viết mã

Giả sử bài toán ví dụ là phân loại nhị phân trạng thái thiết bị từ sáu đặc trưng số. Mô hình nhận \(x\in\mathbb{R}^{6}\), trả hai logits \(z\in\mathbb{R}^{2}\), và nhãn \(y\in\{0,1\}\).

Mục tiêu mô hình hóa:

\[
f_\theta:\mathbb R^6\rightarrow\mathbb R^2,\qquad
\hat y=\arg\max_{c\in\{0,1\}}f_\theta(x)_c.
\]

Sáu đặc trưng chỉ là ví dụ để kiểm thử pipeline. Trong hệ thống thực, chúng có thể là đặc trưng rút từ ảnh, tín hiệu cảm biến, âm thanh hoặc embedding của dữ liệu văn bản/đồ thị.

### 2.1. Mục tiêu và thước đo phải nhất quán

| Loại bài toán | Baseline giản đơn | Loss huấn luyện thông dụng | Metric cần xem xét |
|---|---|---|---|
| Phân loại nhiều lớp | Lớp phổ biến nhất trong train | Cross-entropy từ logits | Accuracy, macro-F1, recall từng lớp |
| Phân loại nhị phân mất cân bằng | Luôn đoán âm tính; quy tắc xác suất nền | BCE-with-logits hoặc cross-entropy | PR-AUC, recall, precision, chi phí sai sót |
| Hồi quy | Mean/median của target train | MSE, MAE, Huber | MAE, RMSE, \(R^2\) nếu phù hợp |
| Dự báo chuỗi thời gian | Giá trị gần nhất, mùa vụ lặp lại | MSE/MAE theo horizon | MAE theo horizon, sMAPE khi có ý nghĩa |
| Truy xuất/xếp hạng | Sắp theo độ phổ biến hoặc điểm truy hồi gốc | Pairwise/listwise/contrastive loss | Recall@K, MRR, NDCG@K |
| Phân đoạn ảnh | Mặt nạ nền hoặc quy tắc threshold đơn giản | CE/Dice phù hợp | IoU, Dice từng lớp |

**Metric không đồng nhất với loss.** Một mô hình có cross-entropy thấp hơn vẫn có thể có recall của lớp hiếm thấp hơn. Chọn metric theo tác động thực tế trước khi so baseline; báo cáo thêm những metric bổ trợ để không che giấu lỗi.

### 2.2. Khi nào accuracy dễ gây hiểu nhầm?

Giả sử có 1.000 ảnh, trong đó 970 ảnh không lỗi và 30 ảnh có lỗi. Baseline luôn dự đoán “không lỗi” đạt:

\[
\mathrm{Accuracy}=\frac{970}{1000}=97\%.
\]

Nhưng recall của lớp lỗi là 0. Nếu mục tiêu là phát hiện lỗi hiếm, accuracy cao này không phải thành công. Cần xem confusion matrix, recall/precision lớp lỗi, PR-AUC và chi phí bỏ sót.

Ngay cả khi một mạng đạt 98% accuracy, vẫn phải hỏi nó đã cải thiện **trên lớp quan trọng** hay chỉ làm tốt hơn lớp phổ biến. Khi thiết lập baseline, ghi lại phân phối nhãn và metric theo lớp/nhóm nguồn dữ liệu.

### 2.3. Chia train/validation/test theo đúng đối tượng độc lập

Không chia ngẫu nhiên từng hàng nếu nhiều hàng đến từ cùng thực thể, thời điểm hoặc tài nguyên gốc:

- **Ảnh:** nhiều góc chụp hoặc bản crop của cùng sản phẩm/bệnh nhân.
- **Âm thanh:** các đoạn được cắt từ một cuộc gọi.
- **Văn bản:** nhiều câu từ một tài liệu hoặc các bản diễn đạt gần trùng.
- **Chuỗi thời gian:** nhiều cửa sổ chồng lấn của cùng cảm biến; nhãn tương lai.
- **Đồ thị:** nút/cạnh có quan hệ, thông tin tương lai hoặc đánh giá inductive/transductive.

Nếu triển khai dự đoán cho thực thể mới, nên chia theo nhóm thực thể; nếu dự báo tương lai, dùng chia theo thời gian phù hợp. Các bước fit scaler, imputer, feature selector, tokenizer học từ corpus hoặc các thống kê mục tiêu **chỉ dùng train**.

## 3. Hợp đồng đầu vào cho một batch nhỏ

Một batch không chỉ là tensor. Nó còn mang thông tin về **mẫu nào, nhãn nào, thời điểm nào, mask nào**. Trước khi huấn luyện, phải biết đường đi từ dữ liệu nguồn đến batch:

~~~mermaid
flowchart LR
    A["Nguồn và nhãn gốc"] --> B["Dataset.__getitem__"]
    B --> C["Transform / tokenizer / sampler"]
    C --> D["Collate / padding / masks"]
    D --> E["Batch đưa vào model"]
    E --> F["Logits → loss → gradient"]
~~~

Mỗi khâu có thể gây lỗi độc lập. Ví dụ nhãn trên disk đúng nhưng một phép shuffle riêng cho target làm lệch tương ứng ảnh–nhãn; optimizer không thể tự sửa chuyện đó.

### 3.1. Kiểm tra shape và dtype cho phân loại nhiều lớp

Với batch \(B\) mẫu, \(C\) lớp:

\[
\text{input.shape}=(B,d),\quad
\text{logits.shape}=(B,C),\quad
\text{target.shape}=(B).
\]

Trong PyTorch, với `nn.CrossEntropyLoss` nhận target là **chỉ số lớp**, target thường có dtype `torch.long`, với \(0\leq y_i<C\). Output phải là **logits thô** — không cần tự softmax trước CrossEntropyLoss.

Các loại tác vụ khác có quy ước khác: với `BCEWithLogitsLoss`, target phải là tensor float cùng shape với logits; segmentation nhiều lớp dùng logits \((B,C,H,W)\), nhãn chỉ số lớp \((B,H,W)\); token IDs thường là số nguyên, không ép thành float trước embedding.

### 3.2. Checklist batch đầu tiên

Trên một batch từ train, ghi:

1. Kích thước, dtype và device của từng tensor.
2. Giá trị min/max, tỷ lệ `NaN`/`inf`, tỷ lệ giá trị rỗng/0 bất thường.
3. Tập nhãn, tần suất nhãn, bảng ánh xạ tên lớp ↔ class ID.
4. ID hoặc nguồn mẫu; xem trực tiếp vài cặp `(input, label)` sau toàn bộ transform.
5. Số phần tử có hiệu lực nếu có padding, mask hay dữ liệu dài ngắn khác nhau.
6. Đối chiếu một ví dụ gốc để biết nhãn và tiền xử lý không bị tráo.
7. Kiểm tra dấu hiệu leakage giữa train/validation/test trước khi tin vào metric.

Đừng mặc định batch đầu phải có đủ mọi lớp; với lớp hiếm, có thể nhiều batch chỉ chứa lớp phổ biến. Chọn thêm một **batch chẩn đoán có cả lớp hiếm**, nếu điều đó giúp kiểm thử, nhưng không dùng thủ thuật ấy để làm méo đánh giá cuối.

### 3.3. Kiểm tra dữ liệu có thể chạy trong PyTorch

Đoạn sau dành cho **đầu vào float, target class-index**, không phải hàm tổng quát cho mọi modality:

~~~python
import torch

def check_classification_batch(inputs, targets, num_classes):
    assert inputs.ndim >= 2
    assert inputs.shape[0] == targets.shape[0]
    assert inputs.is_floating_point()
    assert torch.isfinite(inputs).all().item(), "Input có NaN/inf"

    assert targets.ndim == 1
    assert targets.dtype == torch.long
    assert ((targets >= 0) & (targets < num_classes)).all().item()

    print("Input shape:", tuple(inputs.shape))
    print("Target shape:", tuple(targets.shape))
    print("Input range:", inputs.min().item(), inputs.max().item())
    print("Class counts:",
          torch.bincount(targets.cpu(), minlength=num_classes).tolist())
~~~

Với input quá lớn, không cần in tất cả giá trị. Một bảng thống kê và vài ví dụ được kiểm tra thủ công thường dễ tìm lỗi hơn hàng nghìn dòng log.

## 4. Xây dựng những baseline đầu tiên

### 4.1. Baseline lớp đa số

Trên tập train, tìm lớp phổ biến nhất:

\[
c^\star=\arg\max_c\sum_{i\in\mathrm{train}}\mathbf 1[y_i=c].
\]

Dự đoán \(c^\star\) cho mọi mẫu validation. Metric của baseline này không cần gradient hoặc GPU. **Không** được chọn \(c^\star\) bằng tần suất lớp của validation/test rồi gọi đó là baseline huấn luyện.

~~~python
import torch

train_labels = torch.tensor([0, 0, 1, 0, 1, 0])
val_labels = torch.tensor([1, 0, 1, 0])

majority_class = torch.bincount(train_labels).argmax()
predictions = torch.full_like(val_labels, majority_class.item())
accuracy = (predictions == val_labels).float().mean().item()

print("Majority class:", majority_class.item())
print("Validation accuracy:", accuracy)  # 0.5 trên ví dụ này
~~~

Với hồi quy, có thể thay bằng trung bình hoặc trung vị target train. Với chuỗi thời gian, baseline “dự báo như giá trị cuối cùng” thường có ý nghĩa hơn một hằng số toàn bộ tập.

### 4.2. Baseline mô hình đơn giản

Cho đầu vào vector \(x\in\mathbb R^d\), một lớp Linear tạo \(C\) logits:

\[
s(x)=Wx+b,\qquad W\in\mathbb R^{C\times d}.
\]

Đầu phân loại tuyến tính có thể là baseline mạnh nếu đặc trưng đầu vào đã tốt. Một MLP nhỏ có thêm hàm kích hoạt giúp học tương tác phi tuyến; nếu chưa vượt được baseline tuyến tính, cần xem dữ liệu, nhãn, mục tiêu và tối ưu trước khi tăng độ sâu thêm nhiều lần.

Khi so baseline tuyến tính và MLP, nên giữ cùng nguồn dữ liệu, cách chia tập, preprocessing, loss, metric và ngân sách thử nghiệm có giải trình. Số tham số khác nhau có thể được chấp nhận như một phần cấu hình baseline, nhưng phải **báo cáo rõ** chứ không tuyên bố hai mô hình có cùng độ phức tạp.

### 4.3. Baseline huấn luyện và baseline triển khai

Một mô hình nhỏ có validation accuracy tốt vẫn có thể không đạt yêu cầu latency hoặc bộ nhớ của ứng dụng. Nên lưu thêm:

- Số tham số trainable, kích thước checkpoint và dung lượng bộ nhớ đỉnh.
- Thông lượng ví dụ/giây hoặc token/giây, thời gian huấn luyện.
- Độ trễ suy luận tại batch size thực tế, nhất là p95/p99 nếu quan trọng.
- Số lỗi theo lớp/nguồn/thời kỳ, thay vì chỉ một metric tổng hợp.

Baseline nên đủ dễ để chạy lại sau khi pipeline dữ liệu hoặc thư viện thay đổi, tạo tín hiệu cảnh báo khi chất lượng bị suy giảm.

## 5. Smoke test: chỉ kiểm tra một lần forward và backward

Có ít nhất **ba phép kiểm tra** khác nhau thường bị gọi lẫn là “chạy thử một batch”:

| Phép kiểm tra | Công việc | Kết luận hợp lệ |
|---|---|---|
| **Forward smoke test** | Nạp một batch, chạy model, kiểm tra shape và loss hữu hạn | Model và loss có thể thực thi trên batch đó |
| **Backward/update smoke test** | Backward, kiểm tra gradient, chạy optimizer step và đo thay đổi tham số | Gradient đi được đến ít nhất các tham số cần học đã kiểm tra; optimizer cập nhật |
| **Overfit một batch cố định** | Huấn luyện lặp lại *đúng cùng các mẫu* đến khi loss rất thấp nếu bài toán cho phép | Pipeline có khả năng khớp batch nhỏ đã xác minh, dưới cấu hình kiểm tra |

**Forward pass thành công không có nghĩa model học được.** Một loss có giá trị vô hạn hoặc `grad=None` có thể chỉ lộ ra ở backward. Và backward thành công cũng chưa chứng minh nhãn, loss hoặc metric đúng về mặt nghiệp vụ.

### 5.1. Kiểm tra hàm loss bằng một ví dụ tính tay

Với phân loại nhiều lớp, logits của một mẫu \(z=(z_1,\dots,z_C)\), nhãn đúng \(y\):

\[
L_{\mathrm{CE}}(z,y)
=\log\!\left(\sum_{j=1}^C e^{z_j}\right)-z_y.
\]

Ví dụ logits \([2,0]\), nhãn class-index 0:

\[
L=\log(e^2+e^0)-2
=\log(1+e^{-2})\approx 0{,}1269.
\]

Kiểm tra số này với `F.cross_entropy(logits, target)` giúp tìm lỗi nhãn, shape hoặc việc softmax thừa. Không so sánh CrossEntropyLoss với nhãn chỉ số và BCEWithLogitsLoss nếu chưa làm rõ mô hình đang dùng một logit hay hai logits.

### 5.2. Kiểm tra gradient và cập nhật

Quy trình chuẩn của một bước huấn luyện trong PyTorch:

~~~python
model.train()
optimizer.zero_grad(set_to_none=True)

logits = model(inputs)
loss = criterion(logits, targets)
assert torch.isfinite(loss).item()
assert loss.requires_grad

loss.backward()

for name, param in model.named_parameters():
    if param.requires_grad:
        print(name, "grad exists:", param.grad is not None)

optimizer.step()
~~~

Các biến trên giả định đã được định nghĩa và đặt cùng thiết bị. Một tham số có `grad=None` **không luôn là lỗi**: nó có thể bị freeze, không nằm trên nhánh tính loss, hoặc vừa được zero theo `set_to_none=True` trước backward. Điều cần xem là các tham số **được kỳ vọng phải học** có gradient hữu hạn sau backward và optimizer có cập nhật đúng tập tham số hay không.

### 5.3. Kiểm tra tham số có thay đổi thật

~~~python
before = {
    name: p.detach().clone()
    for name, p in model.named_parameters()
}

optimizer.zero_grad(set_to_none=True)
loss = criterion(model(inputs), targets)
loss.backward()
optimizer.step()

for name, p in model.named_parameters():
    delta = (p.detach() - before[name]).abs().max().item()
    print(name, "max update:", delta)
~~~

Đo trên **cùng model** qua một lần step. Nếu tất cả tham số cần học không thay đổi trong nhiều bước, kiểm tra learning rate, `optimizer.param_groups`, `requires_grad`, các phép `detach`/`no_grad` và thứ tự `zero_grad/backward/step`. Với mixed precision, cần xem cả gradient scaling và việc bước cập nhật bị bỏ qua khi phát hiện nonfinite gradients.

## 6. Phép thử overfit một batch cố định

### 6.1. Mục tiêu khác validation

Lấy một batch rất nhỏ, sạch và giữ cố định mọi lần cập nhật. Nếu mạng có đủ năng lực, nhãn nhất quán và loss phù hợp, loss trên batch này thường có thể giảm mạnh, thậm chí accuracy train đạt gần 100% trong phân loại dễ.

**Tại sao đây là phép thử mạnh?**

- Loại bỏ thay đổi ngẫu nhiên do lấy mẫu batch.
- Khi lặp cùng vài ví dụ, mô hình nhỏ có cơ hội ghi nhớ cặp input–target.
- Nếu ngay cả batch cố định cũng không giảm loss, có thể tập trung kiểm tra dây chuyền model–loss–gradient–optimizer thay vì chạy nhiều epoch.

Tuy nhiên, không thể kết luận “backprop sai” chỉ vì overfit không đạt. Nguyên nhân còn có thể là mô hình thiếu năng lực, learning rate không hợp lý, nhãn mâu thuẫn, regularization quá mạnh, dropout/augmentation khiến input thay đổi, BatchNorm phụ thuộc batch hoặc loss chỉ giảm đến một mức không thể bằng 0 về mặt toán học.

### 6.2. Cách tạo batch chẩn đoán

Nên chọn 8–32 mẫu, có thể truy vết về dữ liệu gốc, chứa một số lớp liên quan, tránh nhãn xung đột và tránh transform ngẫu nhiên trong phép thử. Nếu dữ liệu cực ít, 2–4 mẫu cũng có giá trị.

Cần bảo đảm:

- `inputs` và `targets` không bị thay đổi trong suốt vòng lặp.
- Model được khởi tạo riêng cho thí nghiệm, không dùng checkpoint đã chọn bằng validation/test.
- Không áp dụng augmentation ngẫu nhiên, dropout mạnh hoặc weight decay nặng khi kiểm tra khả năng ghi nhớ cơ bản.
- Ghi loss đầu/cuối, accuracy trên chính batch và norm gradient; nếu metric không biến động, đo dự đoán thực từng mẫu.
- Sau phép thử, **khởi tạo lại** model và optimizer trước khi huấn luyện baseline thật để không vô tình cho các mẫu này ưu thế quá mức.

### 6.3. Một batch vẫn cần định nghĩa loss chính xác

Trong phân loại nhị phân theo hai logits, `CrossEntropyLoss` dùng shape \((B,2)\), target \((B,)\) dạng integer. Với một logit, dùng `BCEWithLogitsLoss` và target float cùng shape.

Nếu loss bị broadcast từ \((B,1)\) và \((B,)\) thành \((B,B)\), mô hình có thể tối ưu rất khó hiểu. Nếu target có mask bỏ toàn bộ phần tử, loss có thể bằng 0 hoặc NaN tùy cách cài, khiến phép thử không còn ý nghĩa.

### 6.4. Điều mà overfit một batch **không** chứng minh

- Không chứng minh mô hình sẽ khái quát sang dữ liệu validation/test.
- Không chứng minh annotation của toàn bộ dataset đúng.
- Không chứng minh dữ liệu không bị rò rỉ giữa các split.
- Không đánh giá được độ ổn định với batch có ảnh lớn, chuỗi dài hoặc đồ thị nhiều cạnh.
- Không khẳng định kiến trúc tối ưu so với baseline khác.
- Không chứng minh mọi kernel khác/thiết bị khác chạy đúng nếu chỉ thử CPU.

Nói cách khác, đây là **phép thử pipeline và khả năng tối ưu cục bộ**, không phải phép đo chất lượng sản phẩm cuối.

## 7. Thực hành hoàn chỉnh bằng PyTorch

Bài thực hành dùng dữ liệu tổng hợp nhỏ để thực hiện theo thứ tự:

1. Dựng baseline lớp phổ biến.
2. Kiểm tra batch và chạy một bước `forward → backward → step`.
3. Thử overfit chính batch đó với một **model mới**.
4. Huấn luyện và so sánh Linear với MLP trên toàn tập train.
5. Đánh giá hai mô hình trên validation chưa dùng để tính gradient.

### 7.1. Tạo dữ liệu và phân chia

Đầu vào gồm 6 đặc trưng số, nhãn được sinh từ một quy tắc kết hợp tuyến tính và tương tác nhỏ. Ví dụ này **không phải benchmark** và không dùng để kết luận rằng MLP luôn hơn mô hình tuyến tính.

~~~python
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

rng = torch.Generator().manual_seed(2026)
features = torch.randn(640, 6, generator=rng)

latent = (
    1.2 * features[:, 0]
    - 0.8 * features[:, 1]
    + 0.4 * features[:, 2]
    + 0.2 * features[:, 0] * features[:, 3]
)
targets = (latent > 0).long()

permutation = torch.randperm(640, generator=rng)
train_idx, val_idx = permutation[:512], permutation[512:]

x_train, y_train = features[train_idx], targets[train_idx]
x_val, y_val = features[val_idx], targets[val_idx]

assert x_train.shape == (512, 6)
assert y_train.shape == (512,)
assert x_val.shape == (128, 6)
assert set(train_idx.tolist()).isdisjoint(set(val_idx.tolist()))
~~~

Mỗi dòng được tạo độc lập trong ví dụ này, nên chia ngẫu nhiên theo hàng là hợp lý. Dự án ảnh/âm thanh/chuỗi/đồ thị thật phải chọn chiến lược chia theo thực thể hoặc thời gian khi có phụ thuộc. Với các phép chuẩn hóa dữ liệu thật, chỉ fit trên train rồi chuyển cùng phép biến đổi sang validation.

### 7.2. Baseline lớp phổ biến

~~~python
majority_class = torch.bincount(
    y_train, minlength=2
).argmax()

majority_predictions = torch.full_like(y_val, majority_class.item())
majority_val_accuracy = (
    (majority_predictions == y_val).float().mean().item()
)
print("majority class:", majority_class.item())
print("majority validation accuracy:", majority_val_accuracy)
~~~

Giá trị này là mốc để so sánh hai mô hình có học. Nếu nhãn phân bố không cân bằng, nên báo cáo thêm confusion matrix hoặc metric theo lớp.

### 7.3. Lấy một batch và kiểm tra ngay

~~~python
diagnostic_loader = DataLoader(
    TensorDataset(x_train, y_train),
    batch_size=16,
    shuffle=False,
)

xb, yb = next(iter(diagnostic_loader))
check_classification_batch(xb, yb, num_classes=2)

torch.manual_seed(13)
smoke_model = nn.Sequential(
    nn.Linear(6, 16),
    nn.ReLU(),
    nn.Linear(16, 2),
)
criterion = nn.CrossEntropyLoss()
optimizer = torch.optim.Adam(smoke_model.parameters(), lr=0.02)

initial_logits = smoke_model(xb)
assert initial_logits.shape == (16, 2)
assert torch.isfinite(initial_logits).all().item()

initial_loss = criterion(initial_logits, yb)
assert initial_loss.ndim == 0
assert initial_loss.requires_grad
print("initial smoke loss:", initial_loss.item())
~~~

Mã ở mục 7.3 dùng hàm `check_classification_batch` được định nghĩa ở mục 3.3. Để chạy từng khối liên tiếp trong notebook, thực thi các khối theo đúng thứ tự. Khi lưu thành script, chép định nghĩa hàm kiểm tra trước khi sử dụng.

### 7.4. Kiểm tra backward và optimizer step

~~~python
before = [p.detach().clone() for p in smoke_model.parameters()]
optimizer.zero_grad(set_to_none=True)
loss = criterion(smoke_model(xb), yb)
loss.backward()

for name, param in smoke_model.named_parameters():
    assert param.grad is not None, f"Thiếu gradient: {name}"
    assert torch.isfinite(param.grad).all().item()
    print(name, "grad norm:", param.grad.detach().norm().item())

optimizer.step()

updates = [
    (p.detach() - old).abs().max().item()
    for p, old in zip(smoke_model.parameters(), before)
]
print("max updates:", updates)
assert any(delta > 0 for delta in updates)
~~~

Qua bước này, ta biết MLP minh họa nhận batch hợp lệ, sinh logits, tính cross-entropy, truyền được gradient và cập nhật tham số. Vẫn chưa có kết luận về khả năng khái quát.

### 7.5. Overfit một batch bằng mô hình mới

~~~python
def make_mlp():
    return nn.Sequential(
        nn.Linear(6, 16),
        nn.ReLU(),
        nn.Linear(16, 2),
    )

torch.manual_seed(14)
tiny_model = make_mlp()
tiny_optimizer = torch.optim.Adam(tiny_model.parameters(), lr=0.02)

with torch.no_grad():
    tiny_initial = criterion(tiny_model(xb), yb).item()

for step in range(300):
    tiny_model.train()
    tiny_optimizer.zero_grad(set_to_none=True)
    tiny_loss = criterion(tiny_model(xb), yb)
    tiny_loss.backward()
    tiny_optimizer.step()

tiny_model.eval()
with torch.no_grad():
    tiny_logits = tiny_model(xb)
    tiny_final = criterion(tiny_logits, yb).item()
    tiny_accuracy = (
        (tiny_logits.argmax(dim=1) == yb).float().mean().item()
    )

print("one-batch initial loss:", tiny_initial)
print("one-batch final loss:", tiny_final)
print("one-batch training accuracy:", tiny_accuracy)
~~~

Trên dữ liệu tổng hợp đơn giản, thông thường loss sẽ giảm rõ và accuracy batch tăng cao. Không áp đặt một ngưỡng như “luôn phải đạt chính xác 100% sau 300 bước” cho mọi mô hình: khởi tạo, cấu trúc dữ liệu, độ rộng và learning rate có thể tạo kết quả khác. Điều cần quan sát là **xu hướng loss giảm mạnh trên batch cố định**. Nếu không đạt, đo thêm gradient, dự đoán từng mẫu, LR và tính nhất quán nhãn trước khi quy lỗi cho autograd.

**Không sử dụng tiếp `tiny_model` làm baseline trên cả tập:** model này đã được cố ý luyện đi luyện lại một nhóm mẫu cụ thể. Ta sẽ khởi tạo mới trong phần tiếp theo.

### 7.6. So sánh hai baseline học được trên tập train

Code sau cố định kiến trúc đầu vào/đầu ra và loss, cho mỗi mô hình cùng số epoch, cùng batch size và dùng cùng seed để tạo trình tự shuffle. Hai mạng không cùng số tham số; đó là một khác biệt của baseline được chủ động so sánh.

~~~python
def make_linear():
    return nn.Linear(6, 2)

def train_baseline(make_model, seed=17, epochs=25):
    torch.manual_seed(seed)
    model = make_model()

    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
    loader = DataLoader(
        TensorDataset(x_train, y_train),
        batch_size=32,
        shuffle=True,
        generator=torch.Generator().manual_seed(777),
    )

    for epoch in range(epochs):
        model.train()
        for inputs, labels in loader:
            optimizer.zero_grad(set_to_none=True)
            logits = model(inputs)
            loss = criterion(logits, labels)
            loss.backward()
            optimizer.step()

        if epoch in [0, epochs - 1]:
            print(
                "epoch:", epoch + 1,
                "train loss (last batch):", round(loss.item(), 5),
            )

    model.eval()
    with torch.no_grad():
        val_logits = model(x_val)
        val_loss = criterion(val_logits, y_val).item()
        val_preds = val_logits.argmax(dim=1)
        val_accuracy = (
            (val_preds == y_val).float().mean().item()
        )

    parameter_count = sum(p.numel() for p in model.parameters())
    return model, {
        "parameters": parameter_count,
        "val_ce": val_loss,
        "val_accuracy": val_accuracy,
    }

linear_model, linear_metrics = train_baseline(make_linear)
mlp_model, mlp_metrics = train_baseline(make_mlp)

print("Majority val accuracy:", majority_val_accuracy)
print("Linear:", linear_metrics)
print("MLP:", mlp_metrics)
~~~

**Diễn giải:**

- Baseline đa số không học từ đặc trưng, nên không có train loss tương đương CrossEntropyLoss của mạng.
- Linear có \(6\times2+2=14\) tham số; MLP \(6\to16\to2\) có \((6\times16+16)+(16\times2+2)=146\) tham số.
- Cùng số epoch không nhất thiết là một phép so sánh **ngân sách tính toán bằng nhau**: số tham số, FLOPs và thời gian có khác biệt. Hãy báo cáo điều đó.
- Validation được dùng để so và chọn phương án; nếu muốn đánh giá cuối, cần giữ **test độc lập** chưa được dùng để điều chỉnh kiến trúc hoặc learning rate.
- Một seed không đủ để khẳng định một kiến trúc ổn định hơn. Với thí nghiệm nghiêm túc, lặp nhiều seed và báo cáo độ biến thiên.
- Dữ liệu tổng hợp có nhãn được sinh từ hàm khá đơn giản; kết quả trên đó không đại diện cho tác vụ ảnh, tiếng nói hay GNN thật.

### 7.7. Lưu lại những thông tin giúp người khác chạy lại

Có thể ghi cấu hình cho từng run:

~~~yaml
# Minh họa một manifest thí nghiệm; không phải file phải tạo trong bài này.
experiment_name: synthetic_binary_baseline
data_source: generated_in_memory
seed_data: 2026
train_samples: 512
validation_samples: 128
baseline_models: [majority, linear, mlp]
train_batch_size: 32
epochs: 25
loss: cross_entropy_from_logits
optimizer: adam
learning_rate: 0.01
selection_metric: validation_accuracy
~~~

Trong thực tế còn cần commit mã, phiên bản Python/framework, hash/phiên bản dataset, seed huấn luyện, phần cứng, định nghĩa metric và đường dẫn artifact/checkpoint. Nếu dùng ngưỡng dự đoán, phải ghi cách chọn ngưỡng bằng validation và tránh quyết định dựa trên test.

## 8. Khi phép thử một batch thất bại, điều tra thế nào?

Không phải mọi lỗi đều giống nhau. Nên bắt đầu bằng **biểu hiện đo được**, rồi dùng phép kiểm tra nhỏ nhất phân biệt các nguyên nhân.

| Biểu hiện | Nghi ngờ đầu tiên | Phép kiểm tra |
|---|---|---|
| Shape logits khác mong đợi | Số lớp/chiều đầu ra sai, flatten hoặc padding sai | In `input.shape`, `logits.shape`, `target.shape`; assert trước loss |
| Loss hữu hạn nhưng accuracy luôn một lớp | Mất cân bằng, mapping nhãn sai, mô hình chưa học | Xem `bincount` nhãn, một vài dự đoán, majority baseline |
| Loss NaN/inf | Dữ liệu không hữu hạn, log/division không ổn định, learning rate lớn | Kiểm tra giá trị từ đầu vào đến loss/gradient |
| `param.grad is None` | Freeze, detach/no_grad hoặc tham số không tham gia loss | Xem `requires_grad`, `grad_fn`, graph và optimizer param groups |
| Gradient bằng 0 | Dữ liệu/mask, activation bão hòa, nhánh không hoạt động | Kiểm tra activation, mask và gradient từng tầng |
| Gradient có nhưng tham số không đổi | Quên `step`, LR 0, optimizer cũ hoặc cập nhật rất nhỏ | So tham số trước/sau và kiểm tra `param_groups` |
| Loss không giảm trên batch cố định | Nhãn mâu thuẫn, LR, năng lực mô hình, regularization | Xác minh nhãn gốc, thử model nhỏ đủ biểu diễn, giảm bớt stochasticity |
| One-batch loss giảm, validation vẫn thấp | Overfitting, leakage, shift, dữ liệu train không đại diện | So metric train/val, kiểm tra split và từng nhóm dữ liệu |
| Chỉ lỗi với batch lớn | OOM, padding dài, loss scaling, BatchNorm | Log peak memory, shape xấu nhất, reduction và accumulation |
| Chỉ lỗi khi chuyển GPU | Device mismatch, dtype, kernel/backend khác, mixed precision | Chạy smoke test trên cùng thiết bị và dtype dự kiến |

### 8.1. Phân biệt loss sai với gradient sai

Ví dụ: `nn.CrossEntropyLoss` đã nhận logits thô. Nếu code dùng:

~~~python
probabilities = torch.softmax(logits, dim=1)
loss_wrong = torch.nn.functional.cross_entropy(
    probabilities, targets
)
~~~

gradient vẫn có thể hữu hạn và backward chạy được. Nhưng loss đang đánh giá **xác suất như logits mới**, không phải cross-entropy mong muốn từ logits gốc. Cách dùng đúng:

~~~python
loss_correct = torch.nn.functional.cross_entropy(
    logits, targets
)
~~~

Bởi vậy, “backward không báo lỗi” không chứng minh loss đúng. Nên tính tay một trường hợp nhỏ và đọc hợp đồng API loss.

### 8.2. Phân biệt `grad=None` và gradient bằng 0

Sau `optimizer.zero_grad(set_to_none=True)`, gradient chưa được tạo thường là `None`. Chỉ sau khi gọi `loss.backward()` và xác minh tham số có mặt trong nhánh tính loss mới có ý nghĩa kiểm tra `param.grad`.

Một tensor gradient toàn 0 có thể là **đạo hàm đúng** (ví dụ ReLU không hoạt động trên batch) chứ không nhất thiết là graph đứt. Nếu toàn bộ gradient ở các tầng quan trọng bằng 0, kiểm tra đầu vào, mask và activation trước khi sửa optimizer.

### 8.3. Khi nào dùng gradient check?

Với custom loss, custom autograd function hoặc phép toán phức tạp, có thể đối chiếu gradient autograd với sai phân trung tâm:

\[
g_j^{\mathrm{num}}
\approx
\frac{L(\theta+\varepsilon e_j)-L(\theta-\varepsilon e_j)}
{2\varepsilon}.
\]

Nên kiểm tra trên batch nhỏ, hàm trơn, dùng float64 và epsilon phù hợp. Tại điểm không khả vi của ReLU hoặc max, sai phân trung tâm có thể khác đạo hàm theo quy ước, không tự chứng minh backprop sai.

Gradient check chỉ xác minh **đạo hàm của loss đã lập trình**. Nó không xác minh nhãn gốc, mục tiêu nghiệp vụ hoặc sự độc lập giữa train/test.

### 8.4. Bước debug phải giảm độ phức tạp

Khi chưa tìm thấy nguyên nhân, thử một chuỗi thay đổi có kiểm soát:

1. Chạy CPU float32/float64 với mô hình nhỏ để loại trừ vấn đề thiết bị nếu khả thi.
2. Bỏ augmentation ngẫu nhiên, dropout và những bước preprocessing phức tạp trong phép thử batch cố định.
3. Tắt mixed precision để kiểm tra NaN/overflow; sau đó bật lại từng thành phần.
4. Đối chiếu loss với công thức tính tay ở một hoặc hai mẫu.
5. Kiểm tra cập nhật sau đúng một bước trước khi thay đổi nhiều siêu tham số.
6. Đưa từng thành phần thật trở lại, ghi thời điểm bắt đầu xuất hiện lỗi.

Đừng tắt các thành phần cần thiết một cách âm thầm trong thí nghiệm cuối; mục đích là **khoanh vùng lỗi**, sau đó trả về cấu hình thực với các kiểm tra đã chứng minh.

## 9. Tại sao overfit một batch có thể pass nhưng hệ thống vẫn sai?

Một mạng lớn có thể ghi nhớ 16 mẫu bất kỳ, kể cả nhãn sai. Khi dữ liệu train có nhãn lẫn lộn hoặc deployment khác điều kiện thu thập, việc ghi nhớ batch không đem lại khả năng khái quát.

### 9.1. Nhãn sai và rò rỉ dữ liệu

Nếu ảnh lỗi được gán nhầm thành bình thường, mô hình vẫn có thể học nhãn sai trên batch đó. Nếu cùng ảnh nằm trong train và validation dưới một bản resize, metric validation có thể lạc quan. Phải kiểm tra **chất lượng dữ liệu và cách chia tập** độc lập với smoke test.

### 9.2. Loss, metric và mục tiêu sản phẩm có thể không trùng

Một mô hình phân loại tín hiệu cảnh báo có thể giảm cross-entropy nhưng recall lớp sự cố hiếm vẫn thấp. Cần theo dõi metric gắn với hành động thực, phân tích ngưỡng ra quyết định và chi phí của false negative/false positive. Không dùng loss thấp làm điều kiện duy nhất để gọi baseline tốt.

### 9.3. BatchNorm và batch một mẫu

BatchNorm cần thống kê từ các phần tử phù hợp với cấu trúc tensor. Trong một số kiến trúc và kích thước không gian, batch một mẫu có thể làm BatchNorm không đủ phần tử để tính thống kê train hoặc cho hành vi rất khác full-batch. Vì vậy, khi test trên một batch cực nhỏ, có thể chọn mô hình không dùng BatchNorm, tạm dùng mô hình baseline khác hoặc dùng nhóm kích thước thích hợp; sau đó kiểm tra lại hành vi của kiến trúc thật.

Không nên sửa lỗi bằng cách đổi sang `model.eval()` rồi kết luận huấn luyện đã đúng: eval mode làm BatchNorm/Dropout thay đổi hành vi và không thay thế vòng train chuẩn.

### 9.4. Augmentation và stochastic layers

Nếu bật augmentation ngẫu nhiên, “cùng sample ID” vẫn có thể tạo các tensor đầu vào khác nhau ở mỗi step. Dropout cũng đưa ngẫu nhiên vào mạng. Phép thử overfit batch cố định nên hạn chế những nguồn thay đổi này khi mục tiêu là kiểm tra khả năng ghi nhớ; sau đó bật chúng trở lại để đánh giá quy trình train thật.

### 9.5. Batch nhỏ không đại diện trường hợp xấu nhất

Một batch gồm các chuỗi ngắn có thể qua kiểm tra nhưng batch chứa chuỗi dài gây OOM; một đồ thị ít cạnh có thể qua forward nhưng đồ thị nhiều láng giềng gây lỗi tensor shape hoặc bộ nhớ. Cần thêm smoke test trên các **hình dạng đầu vào đại diện, các trường hợp biên và kích thước khó nhất**.

## 10. Mở rộng baseline và kiểm tra theo từng loại dữ liệu

### 10.1. Ảnh

Baseline hợp lý có thể là quy tắc màu/độ sáng, logistic regression trên đặc trưng đơn giản, CNN nhỏ hoặc linear head trên embedding ảnh tiền huấn luyện. Cần kiểm tra:

- Ảnh giải mã được, kích thước/kênh màu đúng; `float32` và thang giá trị nhất quán.
- Nhãn khớp ảnh sau resize/crop/flip. Với segmentation, mask phải biến đổi hình học đồng bộ.
- Khi model trả logits \((B,C)\), target class-index có shape \((B,)\); segmentation thường là \((B,C,H,W)\) và \((B,H,W)\).
- Có ảnh gốc và ảnh gần trùng xuyên train/validation không?
- Một batch chứa ảnh độ phân giải cao nhất có qua forward/backward/optimizer step không?

Một CNN overfit được vài ảnh chưa cho biết nó phát hiện đối tượng thật hay chỉ ghi nhớ nền ảnh.

### 10.2. Âm thanh

Baseline có thể là thống kê phổ + logistic regression hoặc CNN nhỏ trên mel spectrogram. Trước khi đưa batch vào mạng:

- Xác minh sample rate, số kênh, độ dài, clipping, codec và mức tín hiệu.
- Nếu cắt một cuộc gọi thành nhiều đoạn, kiểm tra nhãn sự kiện/time offset theo đoạn.
- Nếu padding đến cùng chiều dài, loss và metric phải bỏ vùng padding khi thích hợp.
- Chia tập theo recording hoặc người nói/nguồn nếu mục tiêu triển khai cần khái quát sang các nhóm đó.
- Thử cả đoạn ngắn và đoạn dài để phát hiện OOM và lỗi mask.

Trong bài nhận diện tiếng nói, WER có thể là metric thích hợp hơn accuracy frame; loss CTC yêu cầu chiều dài input/target hợp lệ và target encoding đúng. Một batch CTC đơn giản vẫn cần kiểm tra quy ước blank và thời gian.

### 10.3. Văn bản

Baseline có thể là bag-of-words/TF–IDF + logistic regression, mean pooling embedding + linear head hoặc encoder nhỏ. Batch phải có:

- Token IDs và attention mask với shape và dtype theo tokenizer/model.
- `pad_token_id`, `ignore_index` và quy tắc shift nhãn nhất quán.
- Với mô hình sinh token kế tiếp, kiểm tra logits ở vị trí \(t\) đang so với **target đúng vị trí**; API của model có thể đã tự shift.
- Số token hợp lệ và tỷ lệ padding; một batch toàn padding có thể khiến loss không được định nghĩa.
- Tài liệu/paraphrase gần trùng có xuất hiện xuyên các split không?

Khi training với gradient accumulation, loss theo token thường phải cân theo **tổng số token hợp lệ**, không chỉ trung bình đều các microbatch có độ dài khác nhau.

### 10.4. Chuỗi thời gian

Baseline quan trọng là persistence (“giá trị kế tiếp bằng giá trị hiện tại”), seasonal naive hoặc một hồi quy tuyến tính từ các độ trễ. Một batch cần được kiểm tra bằng **timeline cụ thể**:

- Đầu vào kết thúc tại thời điểm \(t\); target thuộc horizon dự báo đã định.
- Các đặc trưng có sẵn thực sự trước hoặc tại \(t\), không rò rỉ tương lai.
- Bộ chuẩn hóa được fit từ train; các cửa sổ train/validation không chồng lấn theo giao thức đánh giá.
- Tensor có thể có dạng \((B,T,F)\) hoặc \((T,B,F)\), tùy API; không suy đoán trục.
- Metric được tính theo horizon và nhóm cảm biến, không chỉ trung bình toàn bộ.

Một RNN hoặc Transformer overfit một cửa sổ ngắn không chứng minh dự báo dài hạn tốt. Cần đo theo từng bước dự báo và kiểm tra drift qua thời gian.

### 10.5. Đồ thị

Baseline có thể là feature-only MLP (không dùng cạnh), label propagation theo giao thức hợp lệ hoặc một GNN nhỏ. Cần hiểu điều gì được phép nhìn trong bài toán **transductive** hay **inductive**.

Một batch GNN có thể bao gồm seed nodes, neighbor-sampled subgraph, `edge_index`, thuộc tính node/edge và mask chọn nút có nhãn. Kiểm tra:

- `edge_index` hợp lệ và ánh xạ node ID không bị lệch.
- Loss chỉ tính trên các seed nodes/nhãn hợp lệ theo thiết lập.
- Các cạnh tương lai không bị đưa vào nếu mục tiêu là dự đoán sự kiện tiếp theo.
- Batch lớn theo seed node có thể mở rộng thành lượng node/edge lớn; đo bộ nhớ theo kích thước subgraph thực.
- Gradient của encoder/message-passing layers thực sự được cập nhật, không bị cắt bởi thao tác detach không mong muốn.

Feature-only MLP giúp xác định giá trị bổ sung của cấu trúc đồ thị. Nếu GNN phức tạp không vượt qua MLP này, cần xem lại chất lượng cạnh, cách sampling, depth và quy tắc đánh giá.

## 11. Thiết kế thí nghiệm baseline công bằng

Sau khi smoke test và one-batch overfit thành công, mới có cơ sở chuyển sang thí nghiệm toàn tập. Một bảng kế hoạch:

| Thành phần | Điều phải cố định hoặc công bố |
|---|---|
| Tập dữ liệu | Phiên bản, nguồn, đặc trưng, nhãn, quy tắc làm sạch |
| Split | Train/validation/test; group/time split; rủi ro trùng |
| Tiền xử lý | Phép chuẩn hóa fit trên train; augmentation và mask |
| Mô hình | Kiến trúc, số tham số, pretrained weights nếu có |
| Loss | Công thức, cách giảm mean/sum, class weights, ignore-index |
| Optimizer | Thuật toán, LR, weight decay, scheduler, warmup |
| Batch | Physical/effective batch, accumulation, sampling policy |
| Ngân sách | Số epoch, optimizer steps, mẫu/token xử lý, wall-clock |
| Metric | Metric chính, metric theo lớp/nhóm, độ bất định |
| Chọn checkpoint | Theo validation, không theo test |
| Môi trường | Framework, phiên bản, seed, CPU/GPU, dtype |
| Kết quả | Chất lượng, tốc độ, bộ nhớ, lỗi điển hình và giới hạn |

### 11.1. Cùng epoch không đồng nghĩa cùng số phép tính

Một MLP nhỏ và Transformer lớn cùng chạy 10 epoch không tiêu thụ cùng FLOPs, thời gian hay bộ nhớ. Nếu mục tiêu là tìm mô hình tốt nhất dưới một ngân sách sản xuất, nên so **chất lượng theo thời gian/chi phí**. Nếu mục tiêu là kiểm tra tác động thuần của kiến trúc trong một điều kiện học cố định, có thể so cùng optimizer/epoch rồi báo cáo thêm chi phí thực.

### 11.2. Nhiều seed và độ bất định

Kết quả một lần chạy có thể phụ thuộc khởi tạo trọng số, thứ tự batch, augmentation hoặc tính không xác định của phép toán GPU. Với các mô hình có metric gần nhau, nên chạy nhiều seed và báo cáo trung bình/độ phân tán hoặc khoảng tin cậy thích hợp.

Đừng biến quá trình thử hàng chục mô hình theo validation thành kết luận chắc chắn chỉ từ sai khác 0,1 điểm phần trăm trên một tập nhỏ. Nếu chỉnh sửa liên tục theo metric test, test đã bị dùng làm validation và không còn là phép đánh giá cuối độc lập.

### 11.3. Theo dõi training curves

Log tối thiểu nên gồm train loss, validation loss, metric chính, learning rate, step/epoch, gradient norm khi cần và bộ nhớ. Ví dụ:

| Kiểu đường học | Giả thuyết cần kiểm tra |
|---|---|
| Train loss cao và không giảm | Shape/nhãn/loss sai, LR không hợp lý, model không đủ năng lực |
| Train loss giảm nhưng validation kém | Overfitting, dữ liệu lệch miền, split/label vấn đề |
| Train & validation đều khá tốt nhưng lớp hiếm kém | Metric tổng hợp che mất lỗi nhóm; cần xem recall từng lớp |
| Validation vượt trội bất thường | Có thể leakage, tập kiểm tra quá dễ hoặc trùng thực thể |
| Metric dao động mạnh | Batch quá nhỏ, LR cao, nguồn dữ liệu không đồng nhất, tập validation nhỏ |

Các dấu hiệu là **gợi ý điều tra**, không tự kết luận nguyên nhân. Ví dụ validation loss tăng trong khi accuracy tăng có thể xảy ra vì độ tự tin của một số dự đoán sai tăng; hai metric đo những tính chất khác nhau.

## 12. Tình huống thực hành: baseline cho phân loại ảnh lỗi sản phẩm

Một nhóm dự định dùng mô hình thị giác lớn để phát hiện lỗi trên ảnh thiết bị. Dữ liệu có 8.000 ảnh, trong đó 600 ảnh có lỗi. Các số liệu dưới đây là **giả định để luyện quyết định**, không phải kết quả benchmark thực.

### 12.1. Chuỗi baseline được đề xuất

1. **Kiểm tra dữ liệu:** ảnh đọc được, nhãn sau crop/resize đúng, ảnh cùng sản phẩm được phân vào cùng split.
2. **Baseline lớp đa số:** dự đoán mọi ảnh là bình thường; độ chính xác trên phân phối tương tự là khoảng \(7400/8000=92,5\%\), nhưng recall lỗi bằng 0.
3. **Baseline đặc trưng đơn giản:** ví dụ thống kê texture/độ sáng + logistic regression, đánh giá recall/precision lỗi.
4. **Baseline CNN nhỏ:** huấn luyện trên cùng split, kiểm tra forward/backward và overfit một batch nhỏ gồm cả hai lớp.
5. **Mô hình lớn:** chỉ mở rộng nếu có mục tiêu hiệu năng hoặc khả năng tổng quát hóa cụ thể mà các baseline chưa đạt.

### 12.2. Bảng kết quả giả định

| Phương án | Validation accuracy | Recall lớp lỗi | Thời gian huấn luyện | Nhận xét |
|---|---:|---:|---:|---|
| Đoán luôn “bình thường” | 92,5% | 0% | Gần như 0 | Không đáp ứng phát hiện lỗi |
| Logistic regression | 93,4% | 49% | 2 phút | Có tín hiệu nhưng còn bỏ sót nhiều |
| CNN nhỏ | 94,1% | 75% | 18 phút | Cải thiện rõ recall |
| Mô hình thị giác lớn | 94,4% | 76% | 95 phút | Chênh lệch nhỏ, cần kiểm định có ý nghĩa |

**Kết luận tạm thời:** CNN nhỏ có thể là lựa chọn thực tế hơn nếu độ trễ, thời gian và chi phí quan trọng; nhưng cần xem precision, số lượng lỗi được kiểm tra, khoảng tin cậy, hiệu năng theo camera và tập test độc lập trước khi chọn. Không kết luận mô hình lớn “vô ích” chỉ từ một bảng validation giả định.

### 12.3. Nếu CNN nhỏ không overfit được một batch

Các bước xử lý hợp lý:

1. Xem trực tiếp 16 ảnh và nhãn, kiểm tra có bản ghi sai hoặc mask lệch không.
2. Xác minh mô hình trả 2 logits/ảnh, nhãn class-index `Long` và loss là `CrossEntropyLoss(logits, y)`.
3. Đo `loss.requires_grad`, gradient từng tầng sau backward và mức thay đổi tham số.
4. Giảm augmentation ngẫu nhiên, thử batch cố định, learning rate phù hợp và mạng đủ nhỏ/đơn giản.
5. Kiểm tra dữ liệu thiếu tín hiệu hoặc nhãn mâu thuẫn; nếu có, đổi batch kiểm thử sạch.
6. Sau khi thành công, khởi tạo model mới và bật lại pipeline train đầy đủ.

Không lập tức chuyển sang backbone lớn hơn để “chữa” một pipeline chưa được kiểm chứng.

## 13. Câu hỏi và bài tập tự kiểm tra

### Bài 1 — Xác định baseline thật sự

Bộ dữ liệu phân loại có 900 mẫu lớp A và 100 mẫu lớp B. Một mô hình đạt 91% accuracy. Baseline lớp đa số đạt accuracy bao nhiêu? Có thể nói mô hình tốt chỉ dựa vào 91% không?

### Bài 2 — Shape của loss

Một mạng phân loại 4 lớp trả logits shape \((16,4)\). Người học truyền target shape \((16,1)\), dtype float, chứa giá trị 0–3 và dùng `CrossEntropyLoss`.

Hãy nêu cấu trúc target class-index đúng, phân biệt với trường hợp target là phân phối mềm.

### Bài 3 — Forward, backward và overfit

Một mô hình thực hiện forward thành công, loss hữu hạn, nhưng `model.layer.weight.grad` là `None` sau backward. Đã chứng minh được mô hình hoàn toàn không học chưa? Hãy liệt kê ba nguyên nhân cần kiểm tra.

### Bài 4 — Một batch ghi nhớ được có đủ không?

Mô hình CNN đạt 100% train accuracy trên 16 ảnh lặp lại, nhưng validation recall của lớp lỗi chỉ 20%. Điều này nói gì về phép thử one-batch và cần làm gì tiếp?

### Bài 5 — Rò rỉ ảnh gần trùng

Một tập ảnh có nhiều góc chụp của cùng sản phẩm. Người học chia ngẫu nhiên mỗi ảnh vào train/validation/test và mô hình đạt accuracy rất cao.

Tại sao đây có thể là đánh giá lạc quan nếu triển khai trên sản phẩm mới? Nêu cách chia tập tốt hơn.

### Bài 6 — So sánh chi phí

Baseline Linear đạt macro-F1 0,82 sau 3 phút; MLP đạt 0,83 sau 4 phút; Transformer đạt 0,84 sau 90 phút trên cùng validation. Cần thêm điều kiện nào để quyết định có nên dùng Transformer?

### Bài 7 — Bài toán chuỗi thời gian

Bạn cần dự báo nhiệt độ cảm biến trong 24 giờ tiếp theo. Hãy đề xuất một baseline không dùng mạng nơ-ron và một phép kiểm tra **một batch** để tránh dùng thông tin tương lai.

### Đáp án và gợi ý đối chiếu

**Bài 1.** Baseline đa số đạt \(900/(900+100)=90\%\). Mô hình 91% chỉ nhỉnh hơn một điểm phần trăm về accuracy, chưa đủ nói mô hình hữu ích. Cần recall/precision lớp B, chi phí sai sót, độ bất định và tập đánh giá đại diện.

**Bài 2.** Với `CrossEntropyLoss` dùng chỉ số lớp, target phải có shape \((16,)\), dtype `torch.long`, giá trị nguyên 0–3. Target dạng phân phối mềm (nếu API hỗ trợ) có shape \((16,4)\), dtype float và phân phối xác suất hợp lệ trên trục lớp; không dùng \((16,1)\) chứa class IDs dưới dạng float.

**Bài 3.** Chưa. Có thể tầng bị freeze (`requires_grad=False`), không tham gia nhánh loss, bị `detach/no_grad`, hoặc mã kiểm tra sau lệnh zero-grad không đúng thời điểm. Cần xem graph, trạng thái trainable và param groups của optimizer.

**Bài 4.** Phép thử cho thấy mô hình có thể ghi nhớ batch đã chọn; nó **không** chứng minh tổng quát hóa. Cần xem nhãn lớp lỗi, phân phối train/validation, sự cân bằng, metric theo lớp, leakage, augmentation và khả năng mô hình dự đoán lớp hiếm ở dữ liệu mới.

**Bài 5.** Nhiều ảnh của cùng sản phẩm chia sang các split không độc lập theo mục tiêu dự đoán cho sản phẩm mới. Chia theo `product_id`/thực thể gốc, rà soát ảnh gần trùng xuyên split và giữ test độc lập trước khi đánh giá lại.

**Bài 6.** Cần biết chênh lệch macro-F1 có ổn định qua nhiều seed/tập test không, yêu cầu latency/memory, số tham số, độ khó dữ liệu mới, metric từng lớp, ngân sách và giá trị thực của cải thiện nhỏ. Không nên chọn chỉ vì 0,84 là lớn nhất.

**Bài 7.** Baseline persistence: dự báo các bước tiếp theo bằng giá trị gần nhất có sẵn, hoặc seasonal naive dùng giá trị cùng giờ/ngày trước nếu có mùa vụ. Trên batch, đối chiếu timeline đầu vào kết thúc tại \(t\) và target chỉ bắt đầu sau \(t\); kiểm tra các scaler/statistics chỉ được fit trên train và không chứa tương lai.

## 14. Checklist trước khi mở rộng thí nghiệm

- [ ] Bài toán, nhãn, đơn vị quan sát và metric chính được định nghĩa rõ.
- [ ] Train/validation/test độc lập theo nhóm/thời gian phù hợp; tránh leakage.
- [ ] Có baseline không học và baseline đơn giản để đối chiếu.
- [ ] Các phép biến đổi có học thống kê chỉ được fit trên train.
- [ ] Một batch đã được kiểm tra shape, dtype, nhãn, mask, giá trị hữu hạn và ID mẫu.
- [ ] Model trả output có shape đúng; loss được tính đúng từ logits/prediction.
- [ ] Forward và backward chạy được, gradient có ở tham số cần học và hữu hạn.
- [ ] Optimizer cập nhật tham số, learning rate/batch size được ghi lại.
- [ ] Một batch sạch được thử overfit với model mới và hạn chế nguồn ngẫu nhiên.
- [ ] Model dùng cho huấn luyện toàn tập được khởi tạo lại sau phép thử one-batch.
- [ ] Có kết quả validation theo metric chính, metric theo nhóm và độ bất định khi cần.
- [ ] Có log cho seed, data version, code commit, optimizer, loss và phần cứng.
- [ ] Đã xem chi phí, latency, bộ nhớ bên cạnh metric dự báo.
- [ ] Test được giữ độc lập cho đánh giá cuối cùng sau khi chọn cấu hình.

## Kết luận

Thiết lập baseline và kiểm tra trên một batch nhỏ là **bước kiểm chứng thiết yếu của quy trình huấn luyện**. Baseline cho biết việc dùng mạng phức tạp tạo thêm giá trị ở đâu; forward/backward smoke test phát hiện lỗi API, shape và đường gradient; phép thử overfit batch cố định giúp khoanh vùng lỗi mô hình, loss và tối ưu trước khi tiêu tốn tài nguyên cho toàn dataset.

Không phép thử nào đứng một mình đủ bảo đảm khả năng khái quát. Cần kết hợp **dữ liệu được chia đúng**, mục tiêu loss phù hợp, metric nghiệp vụ, đánh giá độc lập và ghi lại các điều kiện huấn luyện. Quy trình này tạo nền tảng đáng tin cậy để tiếp tục thiết kế, huấn luyện và so sánh mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
