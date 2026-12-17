# Tác động của phép toán in-place và biến không được kết nối với loss

Trong học sâu, một vòng huấn luyện thường làm ba việc: tính đầu ra bằng các phép toán trên **tensor**, tính **loss**, rồi truyền đạo hàm ngược qua **đồ thị tính toán** để cập nhật trọng số. Hai vấn đề dễ gây lỗi nhưng có bản chất khác nhau là:

- **Phép toán in-place** thay đổi trực tiếp nội dung tensor đã tồn tại. Nếu thay đổi một giá trị mà cơ chế tự động vi phân còn cần dùng khi truyền ngược, phép tính gradient có thể thất bại hoặc cho kết quả không đáng tin khi dùng cách can thiệp không được hỗ trợ.
- **Biến không được kết nối với loss** là tensor hoặc tham số không có đường phụ thuộc khả vi từ nó đến giá trị loss được tính trong lượt chạy đó. Vì vậy, autograd không tạo gradient cho biến ấy qua loss đang xét.

Hai hiện tượng xuất hiện ở nhiều kiến trúc mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Hiểu và kiểm tra chúng giúp phân biệt **lỗi cập nhật tensor** với **lỗi luồng gradient**, tránh kết luận sai khi so sánh kiến trúc, cách học biểu diễn hoặc phương pháp tối ưu bằng thực nghiệm.

Bài học tập trung vào ngữ nghĩa autograd và các ví dụ **PyTorch**. Những nguyên tắc về đường phụ thuộc và đạo hàm theo quy tắc dây chuyền cũng hữu ích khi làm việc với các framework khác, dù thông báo lỗi và API có thể khác.

## 1. Autograd cần lưu những gì?

Xét mô hình đơn giản:

\[
h=Wx+b,\qquad a=\operatorname{sigmoid}(h),\qquad L=(a-y)^2.
\]

Quá trình tính từ đầu vào tới loss tạo thành đồ thị có hướng, trong đó mỗi nút là một phép toán và các cạnh biểu thị quan hệ phụ thuộc:

~~~mermaid
flowchart LR
    X["x"] --> M["Nhân ma trận"]
    W["W"] --> M
    M --> B["Cộng bias"]
    BI["b"] --> B
    B --> S["Sigmoid"]
    S --> E["Sai số bình phương"]
    Y["Nhãn y"] --> E
    E --> L["Loss L"]
~~~

Khi gọi **backward**, autograd áp dụng quy tắc dây chuyền theo chiều ngược của các đường dẫn liên quan đến loss. Để tính đạo hàm, một số toán tử cần **lưu lại** giá trị đầu vào, đầu ra hoặc thông tin trung gian của bước forward. Ví dụ, đạo hàm của sigmoid có thể tính bằng đầu ra:

\[
\frac{d\,\operatorname{sigmoid}(h)}{dh}=a(1-a).
\]

Nếu một tensor được giữ lại để tính gradient bị ghi đè trước backward, autograd có thể không còn dữ liệu nhất quán với phép tính forward. PyTorch theo dõi thay đổi in-place bằng cơ chế **version counter** và thường phát hiện lỗi này khi backward.

Một số thuộc tính hữu ích khi đọc một tensor:

| Thuộc tính / API | Ý nghĩa | Lưu ý |
|---|---|---|
| **requires_grad** | Có cần autograd theo dõi các phép toán đủ điều kiện từ tensor này không? | Đúng không bảo đảm tensor cuối cùng có kết nối tới một loss cụ thể. |
| **is_leaf** | Tensor có phải là nút lá theo quy ước của autograd không? | Trọng số mô hình thường là tensor lá; tensor trung gian thường không phải lá. |
| **grad_fn** | Phép toán backward tạo ra tensor, nếu có | Là một dấu hiệu kiểm tra đồ thị, không thay thế kiểm tra đường tới loss. |
| **grad** | Gradient đã được tích lũy cho tensor | Mặc định gradient được lưu ở tensor lá cần grad; tensor trung gian thường cần **retain_grad()** để xem. |
| **backward()** | Truyền gradient ngược từ đầu ra | Loss scalar thường được gọi trực tiếp; đầu ra không scalar cần cung cấp gradient khởi đầu. |

**Quan trọng:** Autograd không lưu một đồ thị cố định cho cả chương trình. Đồ thị được xây dựng động theo các phép toán **thực sự chạy trong forward hiện tại**. Nếu một nhánh có điều kiện không được chọn, tham số riêng của nhánh đó có thể không xuất hiện trong đồ thị của lượt huấn luyện này.

## 2. Phép toán in-place là gì?

Phép toán **in-place** cập nhật dữ liệu của tensor hiện hữu thay vì tạo tensor kết quả mới theo cách thông thường. Trong PyTorch, nhiều phương thức in-place có dấu gạch dưới ở cuối tên.

~~~python
import torch

x = torch.tensor([1.0, 2.0])

y = x + 3             # Out-of-place: tạo tensor kết quả mới.
x.add_(3)             # In-place: thay đổi trực tiếp x.
# x giờ là tensor([4., 5.]); y vẫn là tensor([4., 5.]).

x += 1                # Thường có ngữ nghĩa cập nhật in-place.
x[0] = 10             # Ghi qua phép gán chỉ số: cũng thay đổi tensor.
~~~

Phân biệt các biểu thức thường gặp:

| Cách viết | Tác động thông thường |
|---|---|
| **x = x + delta** | Tạo kết quả mới và gán tên x sang kết quả đó. |
| **x += delta** | Thường sửa trực tiếp tensor mà x đang tham chiếu. |
| **x.add_(delta)**, **x.relu_()** | Chỉnh tensor tại chỗ. |
| **x[index] = value** | Ghi trực tiếp qua chỉ số hoặc một view. |
| **torch.relu(x)**, **x.clone()** | Tạo tensor kết quả mới; clone vẫn có đường gradient tới x nếu đang theo dõi. |

Một **view** như kết quả của nhiều thao tác **view()**, **transpose()** hoặc slicing có thể chia sẻ vùng nhớ với tensor gốc. Vì thế, cập nhật view cũng có thể thay đổi dữ liệu của tensor gốc. Không nên chỉ nhìn tên biến để xác định liệu hai tensor có chia sẻ dữ liệu.

### In-place không phải luôn sai

Sửa dữ liệu trực tiếp có thể tiết kiệm cấp phát bộ nhớ. PyTorch cho phép một số phép in-place nếu chúng tương thích với việc tính đạo hàm. Tuy nhiên, khả năng chạy qua forward **không bảo đảm** backward sẽ thành công: điều này phụ thuộc tensor nào được các toán tử lưu lại, quan hệ phụ thuộc và thời điểm sửa.

Chẳng hạn, ví dụ sau thường hợp lệ:

~~~python
import torch

x = torch.tensor([1.0, 2.0], requires_grad=True)
h = x * 2             # h là tensor trung gian.
h.add_(3)             # h mới: [5., 7.]
loss = h.square().sum()
loss.backward()

print(x.grad)         # tensor([20., 28.])
~~~

Ở đây, quá trình backward của phép nhân với hằng số không cần giữ nguyên giá trị **h** trước khi cộng, còn phép **square()** được thực hiện sau phép cộng. Kết quả gradient phù hợp với hàm \(L=\sum_i(2x_i+3)^2\). Đây là một trường hợp có thể chạy đúng, **không phải quy tắc cho phép sửa mọi tensor trung gian**.

## 3. Khi in-place phá hỏng backward

### Trường hợp A — Sửa một tensor đang được lưu cho backward

~~~python
import torch

x = torch.tensor([1.0, 2.0], requires_grad=True)
p = torch.sigmoid(x)
loss = p.sum()

p.add_(1.0)           # Thay đổi đầu ra sigmoid sau khi đã dùng tính loss.
loss.backward()       # RuntimeError về biến bị sửa bởi in-place.
~~~

Backward của sigmoid dùng đầu ra **p**. Sau khi thực hiện **add_()**, version counter của p đã thay đổi; giá trị lưu cho đạo hàm không còn khớp trạng thái forward. PyTorch thường đưa ra lỗi có nội dung tương tự:

~~~text
one of the variables needed for gradient computation
has been modified by an inplace operation ...
~~~

Một cách viết an toàn, khi không chủ đích chỉnh tensor gốc, là:

~~~python
x = torch.tensor([1.0, 2.0], requires_grad=True)
p = torch.sigmoid(x)
p_shifted = p + 1.0   # Tensor mới; p vẫn giữ giá trị của forward.
loss = p_shifted.sum()
loss.backward()
print(x.grad)         # Gradient theo sigmoid tại x.
~~~

### Trường hợp B — Sửa tensor lá cần tính gradient

~~~python
x = torch.tensor([1.0, 2.0], requires_grad=True)
x.add_(1.0)           # RuntimeError: leaf Variable requires grad ...
~~~

PyTorch chặn nhiều phép in-place trực tiếp trên **tensor lá đang requires_grad**, vì cập nhật này dễ gây nhập nhằng giữa dữ liệu được tối ưu và đồ thị đạo hàm. Tensor lá thường là **nn.Parameter** trong mô hình.

Nếu thật sự muốn thực hiện một bước cập nhật tham số thủ công, thao tác đó phải diễn ra ở **thời điểm phù hợp, sau backward**, trong ngữ cảnh không ghi nhận gradient:

~~~python
import torch

w = torch.tensor(2.0, requires_grad=True)
loss = (w - 5.0).square()
loss.backward()

with torch.no_grad():
    w -= 0.1 * w.grad

w.grad = None         # Chuẩn bị cho lượt tính gradient tiếp theo.
print(w.item())       # 2.6 vì gradient ban đầu là -6.
~~~

Các optimizer chuẩn, như **torch.optim.SGD** hoặc **AdamW**, tự quản lý cập nhật tham số. Trong huấn luyện thông thường, nên dùng **optimizer.step()** sau backward.

### Trường hợp C — Sửa dưới no_grad vẫn làm hỏng đồ thị cũ

**torch.no_grad()** chỉ tạm ngừng ghi nhận các phép toán mới vào đồ thị; nó không bảo vệ các giá trị mà đồ thị **đã tạo** cần dùng cho backward.

~~~python
import torch

x = torch.tensor([1.0, 2.0], requires_grad=True)
loss = x.square().sum()

with torch.no_grad():
    x.add_(1.0)       # Vẫn làm thay đổi version của x.

loss.backward()       # Lỗi: square backward cần giá trị x ban đầu.
~~~

Quy tắc thực hành: **không chỉnh trực tiếp tham số hoặc activation còn cần cho một backward chưa hoàn tất**, kể cả bên trong **no_grad()**. Nếu đang tích lũy gradient từ nhiều forward/backward, tránh **optimizer.step()** ở giữa khi các đồ thị cũ vẫn cần tham số ở phiên bản ban đầu.

### Trường hợp D — Sửa view và nhánh dùng chung

Giả sử một activation được dùng ở hai nhánh:

~~~python
x = torch.tensor([1.0, 2.0], requires_grad=True)
a = x * 2.0
branch_1 = a.square().sum()    # Có thể cần a nguyên vẹn.
branch_2 = a[:1]               # View của a.
branch_2.add_(10.0)            # Chỉnh cả dữ liệu phía sau view.
branch_1.backward()            # Có nguy cơ lỗi version mismatch.
~~~

Đặc biệt với **residual connection**, **multi-head architecture** hoặc các nhánh chia sẻ activation, phép sửa in-place ở một nhánh có thể làm ảnh hưởng nhánh kia.

Giải pháp thường dùng là tạo một tensor mới cho nhánh cần biến đổi:

~~~python
branch_2 = a[:1] + 10.0        # Không ghi đè dữ liệu của a.
~~~

**clone()** có thể tạo bản sao dữ liệu độc lập và vẫn duy trì luồng gradient, nhưng không bảo đảm an toàn cho mọi kiểu chỉnh sửa tiếp theo. Hãy kiểm tra xem **bản sao đó** có tiếp tục bị toán tử khác lưu cho backward hay không.

## 4. Biến “không được kết nối với loss” có nghĩa gì?

Với loss \(L\) và tham số \(w\), autograd chỉ có thể truyền đạo hàm từ \(L\) về \(w\) khi tồn tại một chuỗi các phép toán được theo dõi nối **w đến L**. Trong một lượt forward, nếu **w không được dùng trên đường dẫn tạo ra loss**, ta gọi w là **unused** hoặc **disconnected** đối với loss đó.

~~~mermaid
flowchart LR
    X["Đầu vào x"] --> ENC["Encoder"]
    ENC --> HEAD["Head phân loại"]
    HEAD --> LOSS["Loss"]
    U["Tham số w_unused"] --> AUX["Nhánh phụ"]
    AUX --> LOG["Đầu ra chỉ dùng để ghi log"]
~~~

Nhánh phụ có thể được tính đầy đủ nhưng đầu ra của nó **không tham gia loss**. Khi gọi backward từ loss, gradient không chảy về **w_unused** qua nhánh này.

Ví dụ:

~~~python
import torch

w_used = torch.tensor(2.0, requires_grad=True)
w_unused = torch.tensor(4.0, requires_grad=True)

loss = (3.0 * w_used).square()
loss.backward()

print(w_used.grad)     # tensor(36.)
print(w_unused.grad)   # None
~~~

Tại \(w_{\mathrm{used}}=2\), ta có \(L=9w_{\mathrm{used}}^2\) và

\[
\frac{\partial L}{\partial w_{\mathrm{used}}}
=18w_{\mathrm{used}}=36.
\]

Biến **w_unused** có **requires_grad=True**, nhưng không xuất hiện trong phép tính loss, nên **grad** vẫn là **None** sau backward (giả định chưa có gradient tồn lại từ lượt trước).

### Không có đường đi khác với có đạo hàm bằng 0

Hai trường hợp sau không tương đương:

- **Disconnected:** không có đường phụ thuộc từ biến đến loss trong đồ thị đang xét. Autograd thường trả **None** cho gradient của biến ấy.
- **Connected nhưng gradient bằng 0:** biến có tham gia biểu thức tính loss nhưng đạo hàm tại giá trị hiện tại bằng **0**. Autograd có thể trả một tensor chứa các số 0.

~~~python
import torch

a = torch.tensor(2.0, requires_grad=True)
b = torch.tensor(5.0, requires_grad=True)
c = torch.tensor(7.0, requires_grad=True)

loss = (a - 2.0).square() + 0.0 * b
loss.backward()

print(a.grad)   # tensor(0.): đã kết nối, nhưng tại điểm cực tiểu.
print(b.grad)   # tensor(0.): đã kết nối qua phép nhân với 0.
print(c.grad)   # None: c không tham gia tính loss.
~~~

Điều này ảnh hưởng cả **optimizer**: một tham số có **grad=None** thường được optimizer chuẩn bỏ qua tại bước cập nhật; một tham số có gradient bằng 0 vẫn có thể chịu tác động của **weight decay**, momentum hoặc trạng thái tích lũy, tùy optimizer và cấu hình.

## 5. Tại sao đường gradient bị đứt?

### 5.1. Giá trị chỉ được dùng để ghi log

Nếu một nhánh chỉ đóng góp cho biểu đồ hoặc thông tin giám sát nhưng không được cộng vào loss, tham số của nhánh ấy không nhận gradient từ loss.

~~~python
features = encoder(inputs)
prediction = prediction_head(features)
aux_output = auxiliary_head(features)

loss = criterion(prediction, targets)
log_value = aux_output.detach().mean().item()  # Chỉ ghi log.
loss.backward()

# Tham số riêng của auxiliary_head không có đường tới loss.
~~~

Nếu mục tiêu học yêu cầu nhánh phụ được tối ưu, cần xây dựng một thành phần loss thực sự từ **aux_output** và cộng có chủ đích vào tổng loss:

~~~python
main_loss = criterion(prediction, targets)
aux_loss = aux_criterion(aux_output, auxiliary_targets)
loss = main_loss + 0.2 * aux_loss
loss.backward()
~~~

Hệ số \(0.2\) chỉ minh họa; trong thí nghiệm thật cần chọn và báo cáo trọng số theo bài toán. Không nên nối nhánh phụ vào loss chỉ để loại bỏ cảnh báo về unused parameter nếu kiến trúc chủ đích không huấn luyện nhánh đó.

### 5.2. Dùng detach, no_grad hoặc chuyển sang giá trị Python

**detach()** tạo tensor tách khỏi đồ thị autograd hiện tại. Đây là công cụ phù hợp khi cố tình dừng gradient (ví dụ teacher model, target network hoặc một nhánh không cần tối ưu), nhưng có thể là lỗi nếu áp dụng nhầm:

~~~python
w = torch.tensor(2.0, requires_grad=True)
pred = 3.0 * w

detached = pred.detach()
loss = (detached - 5.0).square()

print(loss.requires_grad)  # False
# loss.backward() sẽ báo lỗi vì loss không có grad_fn.
~~~

Tương tự, việc dùng **loss.item()** đưa giá trị loss thành số Python và làm mất đường đạo hàm. Ghi log bằng **loss.item()** là bình thường; dùng nó làm đầu vào để tạo một “loss mới” rồi backward là sai:

~~~python
w = torch.tensor(2.0, requires_grad=True)
original_loss = (w - 5.0).square()

bad_loss = torch.tensor(original_loss.item(), requires_grad=True)
bad_loss.backward()
print(w.grad)               # None: loss mới độc lập với w.
~~~

Nên dùng chính tensor loss để backward:

~~~python
w = torch.tensor(2.0, requires_grad=True)
loss = (w - 5.0).square()
metric = loss.item()        # Chỉ dùng để ghi log hoặc hiển thị.
loss.backward()             # Gradient đi về w.
~~~

Các nguyên nhân tương tự:

- Tạo **torch.tensor(existing_tensor)** từ một tensor đang theo dõi: tạo tensor mới sao chép dữ liệu và không duy trì lịch sử gradient; để kết hợp nhiều tensor có liên hệ, thường dùng **torch.stack()** hoặc **torch.cat()**.
- Chuyển tensor sang NumPy qua **detach().cpu().numpy()**, rồi tạo tensor mới từ kết quả: đường đạo hàm cũ không còn.
- Đặt đoạn forward cần tính gradient vào **torch.no_grad()** hoặc **torch.inference_mode()**.
- Dùng các lựa chọn rời rạc không khả vi như **argmax** để quyết định giá trị đích mà muốn truyền đạo hàm ngược qua chính quyết định rời rạc đó. Lưu ý: nếu dùng chỉ số đã chọn để lấy giá trị từ một tensor nguồn, vẫn có thể có gradient đối với **giá trị được lấy**, nhưng không có gradient thông thường đối với chỉ số chọn rời rạc.

### 5.3. Nhánh điều kiện không chạy

~~~python
if use_audio_branch:
    z = audio_encoder(audio)
else:
    z = text_encoder(tokens)

loss = classifier(z).square().mean()
loss.backward()
~~~

Trong một lượt mà **use_audio_branch=True**, tham số chỉ nằm trong **text_encoder** không có đường tới loss. Ở lượt khác, nhánh này có thể được dùng. Do đó **grad=None trong một batch không chứng minh một tham số bị bỏ quên vĩnh viễn**.

Trong mô hình đa nhánh, mạng chuyên gia (mixture of experts), mô hình đa phương thức hoặc các kiến trúc có định tuyến động, số tham số tham gia một lượt forward có thể thay đổi. Nếu dùng huấn luyện phân tán, cần cấu hình cơ chế xử lý tham số không được dùng phù hợp với chiến lược phân tán và cấu trúc mô hình; ví dụ DDP có tùy chọn **find_unused_parameters** cho một số trường hợp.

### 5.4. Tham số bị đóng băng hoặc không được đưa vào optimizer

Đây là hai lỗi thực hành khác nhau:

- **p.requires_grad=False:** autograd không tính gradient cho tham số p; có thể chủ đích khi **fine-tuning** chỉ một phần mô hình.
- **p.requires_grad=True** nhưng **p không nằm trong optimizer.param_groups:** p vẫn có thể nhận gradient, song optimizer hiện tại không cập nhật nó.

Do đó, khi phát hiện một lớp không học, phải kiểm tra **đường tới loss**, trạng thái **requires_grad** và **danh sách tham số của optimizer** riêng biệt.

## 6. Phân biệt None, 0 và gradient chưa được lưu

Không nên kết luận tất cả các tensor có **grad=None** đều không kết nối với loss.

| Quan sát | Những khả năng cần kiểm tra |
|---|---|
| **loss.requires_grad=False** | Toàn bộ biểu thức loss có thể đã bị detach hoặc tính trong no_grad, hoặc không có đầu vào cần grad. |
| **p.requires_grad=True**, **p.grad=None** sau backward | p không được dùng; hoặc chưa được kiểm tra đúng lượt, gradient đã bị xóa, hay không có gradient được tích lũy vào tensor đó. |
| **p.grad là tensor 0** | Gradient toán học bằng 0, có phép nhân chặn gradient, hay có cấu trúc khiến gradient triệt tiêu. |
| **h.grad=None** nhưng h là tensor trung gian | Theo mặc định autograd không giữ gradient ở tensor không phải lá; dùng **h.retain_grad()** trước backward nếu muốn xem. |
| Tham số có gradient nhưng giá trị không đổi | Có thể do learning rate, clipping, optimizer không quản lý tham số, chính sách đóng băng hoặc thay đổi quá nhỏ. |

Ví dụ xem gradient trên activation trung gian:

~~~python
x = torch.tensor([1.0, 2.0], requires_grad=True)
h = x * 3.0
h.retain_grad()               # Yêu cầu giữ grad cho tensor trung gian.
loss = h.square().sum()
loss.backward()

print(x.grad)                 # tensor([18., 36.])
print(h.grad)                 # tensor([ 6., 12.])
~~~

Nếu chỉ kiểm tra **h.grad** mà chưa gọi **retain_grad()**, việc thấy **None** là hành vi bình thường và không chứng minh h bị ngắt kết nối.

Để phân tích **None** sau backward, nên xóa gradient cũ ngay trước forward của lượt đang xét:

~~~python
optimizer.zero_grad(set_to_none=True)
output = model(inputs)
loss = criterion(output, targets)
loss.backward()

for name, parameter in model.named_parameters():
    if parameter.requires_grad and parameter.grad is None:
        print("Không có gradient trong lượt này:", name)
~~~

Chọn **set_to_none=True** làm rõ tình trạng “chưa nhận gradient” khi đọc **grad**, vì gradient của bước cũ không được giữ lại. Tuy nhiên, chương trình cần phân biệt chủ ý của nhánh điều kiện và tình trạng có lỗi thực sự.

## 7. Dùng autograd.grad để kiểm tra kết nối có chủ đích

**torch.autograd.grad()** có thể tính đạo hàm trực tiếp đối với một tập tensor, không cần đợi giá trị được lưu vào thuộc tính **grad**:

~~~python
import torch

w1 = torch.tensor(2.0, requires_grad=True)
w2 = torch.tensor(4.0, requires_grad=True)
loss = (3.0 * w1).square()

g1, g2 = torch.autograd.grad(
    loss,
    inputs=(w1, w2),
    allow_unused=True,
)

print(g1)     # tensor(36.)
print(g2)     # None
~~~

Với **allow_unused=False** (khi không bật cấu hình materialize gradient khác), việc yêu cầu đạo hàm theo tensor không được dùng trong đồ thị sẽ báo lỗi. Với **allow_unused=True**, gradient của tensor không kết nối thường là **None**, giúp kiểm tra dễ hơn. Nếu dùng **materialize_grads=True**, cách biểu diễn gradient không được sử dụng có thể chuyển thành tensor 0, nên cần hiểu cấu hình trước khi giải thích kết quả.

Trong một vòng huấn luyện, nếu cần chẩn đoán kết nối **trước** backward rồi vẫn gọi backward trên cùng đồ thị, dùng **retain_graph=True** cho lần kiểm tra:

~~~python
# Đặt trong bước debug, trước loss.backward(), sau khi có loss.
params = [
    (name, p)
    for name, p in model.named_parameters()
    if p.requires_grad
]

if loss.requires_grad and params:
    probe = torch.autograd.grad(
        loss,
        [p for _, p in params],
        allow_unused=True,
        retain_graph=True,
    )
    for (name, _), g in zip(params, probe):
        print(name, "UNUSED" if g is None else "CONNECTED")

loss.backward()
~~~

Đoạn kiểm tra giả định mọi thành phần **params** là tensor cần grad trong cùng đồ thị tính loss. Chỉ nên dùng cho **bước debug** hoặc vài tham số đã chọn: tính đạo hàm hai lần và giữ đồ thị tạm thời có thể tăng thời gian lẫn bộ nhớ. Một mô hình rất lớn nên bắt đầu từ các tham số nghi ngờ thay vì kiểm tra toàn bộ mạng ở mọi batch.

Nếu **loss.requires_grad=False**, không nên gọi đoạn **autograd.grad()** như trên: trước tiên cần truy nguyên vì sao loss đã mất lịch sử.

## 8. Quy trình debug in-place và disconnected gradient

Hai loại lỗi thường cần đường điều tra khác nhau.

### Nếu backward báo lỗi in-place

1. **Đọc vị trí gây lỗi** và xem tensor nào được thông báo là đã bị chỉnh sửa; lỗi có thể xảy ra ở backward nhưng thao tác gây lỗi nằm ở forward trước đó.
2. **Bật anomaly detection** trong một lượt debug để định vị toán tử forward đã lưu dữ liệu cho backward.
3. **Tìm các phép thay đổi trực tiếp** như **add_()**, **relu_()**, **copy_()**, **+=**, gán bằng chỉ số, sửa tensor qua view, hoặc cập nhật tham số quá sớm.
4. **Đổi sang out-of-place** nơi không cần sửa trực tiếp và chạy lại đúng tình huống gây lỗi.
5. **Kiểm tra thứ tự optimizer.step()**: không cập nhật tham số khi còn backward đang cần phiên bản cũ của chúng.

Ví dụ bật chế độ chẩn đoán:

~~~python
import torch

with torch.autograd.detect_anomaly():
    x = torch.tensor([1.0, 2.0], requires_grad=True)
    y = torch.sigmoid(x)
    loss = y.sum()
    y.add_(1.0)
    loss.backward()            # In thêm thông tin phục vụ truy lỗi.
~~~

**detect_anomaly()** tăng chi phí thực thi; chỉ bật khi cần điều tra. Một số lỗi liên quan đến tensor đã được sửa được phát hiện nhờ version counter, nhưng không nên dựa vào việc mọi kiểu can thiệp dữ liệu đều sẽ có thông báo rõ ràng.

### Nếu một tham số không có gradient

1. Kiểm tra **loss.requires_grad**, **loss.grad_fn** và xem loss có phải là tensor được tính từ output của model hay không.
2. Kiểm tra **parameter.requires_grad**, **parameter.is_leaf** và thời điểm **zero_grad()**, **backward()**.
3. Tìm xem **forward của lượt này có thực sự dùng tham số** không; xét các nhánh điều kiện hoặc đầu ra chỉ dùng ghi log.
4. Kiểm tra các thao tác làm đứt đường phụ thuộc: **detach()**, **item()**, tạo tensor mới từ số Python, **no_grad()**, NumPy hoặc thao tác rời rạc.
5. Dùng **autograd.grad(..., allow_unused=True)** trên một vài tensor nghi ngờ; phân biệt **None** với tensor gradient bằng **0**.
6. Nếu tham số có gradient nhưng không đổi khi tối ưu, kiểm tra **optimizer.param_groups**, learning rate, lịch cập nhật và các thao tác sửa tham số.

Sơ đồ quyết định:

~~~mermaid
flowchart TD
    A["Backward không như mong đợi"] --> B{"Có lỗi về in-place / version?"}
    B -->|Có| C["Tìm phép sửa tensor và view sau forward"]
    C --> D["Đổi sang out-of-place hoặc sửa đúng thời điểm"]
    B -->|Không| E{"Loss có requires_grad?"}
    E -->|Không| F["Kiểm tra detach, item, no_grad, tạo tensor mới"]
    E -->|Có| G{"Tham số có grad sau backward?"}
    G -->|None| H["Kiểm tra đường tới loss, nhánh động, trạng thái lá"]
    G -->|Tensor 0| I["Kiểm tra đạo hàm tại dữ liệu hiện tại"]
    G -->|Khác 0| J["Kiểm tra optimizer và cập nhật tham số"]
~~~

## 9. Ba tình huống thường gặp trong mô hình học sâu

### 9.1. ReLU tại chỗ trong nhánh residual

Một thiết kế có thể dùng cùng activation cho **đường tắt** và **nhánh biến đổi**:

~~~python
residual = x
h = some_layer(x)
h = torch.relu(h)           # Kết quả mới, giữ giá trị đầu vào của ReLU.
out = h + residual
~~~

Nếu thay bằng **relu(inplace=True)** hoặc **relu_()**, cần hiểu h có đang được nhánh khác dùng hoặc backward cần giữ giá trị trước ReLU hay không. Một kiến trúc sử dụng ReLU in-place hợp lệ **không có nghĩa** tùy ý thay mọi ReLU thành in-place là an toàn.

### 9.2. Mô hình đa đầu ra nhưng chỉ tối ưu một đầu

Ví dụ một encoder có đầu phân loại và đầu dự đoán phụ. Khi **loss chỉ dùng đầu phân loại**, tham số riêng của đầu phụ không nhận gradient:

~~~python
shared = encoder(x)
logits = class_head(shared)
reconstruction = reconstruction_head(shared)

loss = classification_loss(logits, labels)
loss.backward()                  # reconstruction_head không nhận gradient.
~~~

Nếu mục tiêu là **multi-task learning**, cần có loss phụ phù hợp; nếu chỉ dùng **reconstruction** để giám sát hoạt động, việc không có gradient cho đầu phụ có thể là chủ đích. Khi báo cáo kết quả thực nghiệm, phải chỉ rõ **đầu nào được huấn luyện** và **đầu nào chỉ được tính để quan sát**.

### 9.3. Cập nhật tham số giữa các backward

Huấn luyện tích lũy gradient thường thực hiện nhiều lần backward trước một lần cập nhật:

~~~python
optimizer.zero_grad(set_to_none=True)

for inputs, targets in microbatches:
    output = model(inputs)
    loss = criterion(output, targets) / len(microbatches)
    loss.backward()

optimizer.step()
~~~

Mẫu này giả định các **microbatch** có vai trò ngang nhau trong cách chuẩn hóa loss. Với kích thước khác nhau hoặc loss đã được lấy trung bình trên những số phần tử khác nhau, cần điều chỉnh trọng số nếu muốn khớp mục tiêu loss trên toàn batch. Điểm quan trọng đối với autograd là **không gọi optimizer.step() trước khi hoàn tất các backward còn phụ thuộc vào trạng thái tham số cũ**.

## 10. Thực hành: quan sát hai lỗi và cách khắc phục

Để tự kiểm tra, hãy chạy các đoạn ngắn **độc lập** sau trong môi trường có PyTorch.

**Bài A — Một phép in-place lỗi:**

~~~python
import torch

x = torch.tensor([0.0, 1.0], requires_grad=True)
y = torch.sigmoid(x)
loss = y.sum()
y.mul_(2.0)                # Sửa y sau khi y đã được lưu.
loss.backward()            # Dự kiến báo lỗi version mismatch.
~~~

Hãy thay đoạn cuối để **tạo y2 trước khi tính loss**: viết **y2 = y * 2.0**, tiếp theo là **loss = y2.sum()**, rồi mới gọi **loss.backward()**; bỏ hai dòng tính loss và sửa y tại chỗ của phiên bản cũ. Giải thích tại sao phiên bản mới vẫn truyền gradient về x.

**Bài B — None khác gradient bằng 0:**

~~~python
import torch

p = torch.tensor(3.0, requires_grad=True)
q = torch.tensor(8.0, requires_grad=True)
r = torch.tensor(5.0, requires_grad=True)

loss = (p - 3.0).square() + 0.0 * q
loss.backward()

print(p.grad, q.grad, r.grad)
~~~

Tự dự đoán kết quả trước khi chạy. Sau đó, hãy thay **0.0 * q** bằng **q.square()** và giải thích vì sao **q.grad** thay đổi, còn **r.grad** vẫn giữ nguyên.

**Bài C — Một nhánh bị tách khỏi loss:**

~~~python
import torch

w = torch.tensor(4.0, requires_grad=True)
prediction = 2.0 * w
observed = prediction.detach()
loss = (observed - 10.0).square()

print(loss.requires_grad)
# Không gọi backward trước khi sửa vì loss đã mất kết nối.
~~~

Hãy bỏ **detach()**, chạy lại với **loss.backward()** và xác định đạo hàm theo w. Đối chiếu với công thức

\[
L(w)=(2w-10)^2,\qquad \frac{dL}{dw}=4(2w-10).
\]

Với \(w=4\), gradient phải bằng \(-8\). Việc nhận đúng \(-8\) xác nhận đường gradient từ loss về w đã được nối lại.

### Tự đối chiếu kết quả

- **A:** Backward của sigmoid cần đầu ra y đã lưu. Phép nhân tại chỗ sửa y; phép nhân out-of-place tạo y2 mới và cho phép autograd dùng y gốc khi tính đạo hàm.
- **B:** Lúc đầu, **p.grad=0**, **q.grad=0**, **r.grad=None**. Sau khi thay bằng **q.square()**, gradient q là \(2q=16\), còn r vẫn không tham gia loss.
- **C:** **loss.requires_grad=False** trước khi sửa. Khi dùng **observed=prediction**, loss liên hệ đến w và đạo hàm tại w bằng \(-8\).

## 11. Tóm tắt và nguyên tắc áp dụng

| Câu hỏi | Cách diễn giải và hành động |
|---|---|
| In-place có luôn bị cấm? | Không. Nó chỉ an toàn khi tương thích với những giá trị mà backward cần và quy tắc chỉnh sửa tensor lá/view. |
| Có thể dùng no_grad để sửa tensor trước backward? | Không nên; **no_grad** không ngăn version counter thay đổi và không khôi phục dữ liệu cũ. |
| Vì sao requires_grad=True nhưng grad=None? | Có thể tensor không nối đến loss, chưa tích lũy gradient, hoặc là tensor trung gian không tự lưu grad. |
| None và 0 có giống nhau? | Không. **None** thường là chưa có gradient được tích lũy; tensor 0 là gradient có giá trị bằng 0. |
| Khi nào detach đúng? | Khi chủ ý **dừng gradient**, chẳng hạn tách target/teacher hoặc ghi log; cần nhận thức hệ quả tới loss. |
| Muốn xác minh nhánh có học không, xem gì? | Đường đi từ nhánh tới loss, grad sau backward và việc optimizer thực sự cập nhật tham số. |

Khi một mô hình học sâu huấn luyện thất bại, cần trả lời hai câu hỏi theo thứ tự: **Tensor nào đã bị sửa sau khi autograd cần lưu giá trị của nó?** và **Những tham số dự định tối ưu có thật sự tham gia tạo ra loss của lượt forward đó không?** Trả lời riêng từng câu hỏi sẽ giúp sửa lỗi chính xác và thiết kế thí nghiệm đáng tin cậy.
