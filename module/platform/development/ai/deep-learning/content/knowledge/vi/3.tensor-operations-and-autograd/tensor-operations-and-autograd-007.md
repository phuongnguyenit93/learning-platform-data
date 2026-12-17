# Quản lý gradient, detach và ngữ cảnh không ghi đồ thị

Trong deep learning, PyTorch có thể tự động tính đạo hàm thông qua **autograd**. Tuy nhiên, mô hình huấn luyện đúng không chỉ phụ thuộc vào việc gọi backward: người xây dựng mô hình còn phải quyết định **phép toán nào cần được ghi vào đồ thị**, **gradient nào được tích lũy**, và **lúc nào cần chủ động ngắt đường truyền gradient**. Quản lý sai các quyết định này có thể khiến mô hình không học, cập nhật tham số nhiều lần ngoài ý muốn, tiêu tốn bộ nhớ hoặc tạo ra kết quả đánh giá khó giải thích.

Bài học thuộc chương **Tensor và autograd** của module **AI_DEEP_LEARNING**, nơi người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Các kỹ thuật dưới đây được sử dụng khi so sánh kiến trúc, cách học biểu diễn, phương pháp tối ưu và kết quả thực nghiệm trên những loại dữ liệu đó.

## 1. Mục tiêu

Sau khi học, bạn có thể:

1. Mô tả cách PyTorch ghi đồ thị tính toán và truyền gradient ngược.
2. Phân biệt thuộc tính requires_grad, gradient trong tensor .grad và trạng thái có bật ghi đồ thị hay không.
3. Quản lý vòng đời gradient bằng zero_grad, backward và optimizer.step; giải thích gradient accumulation.
4. Dùng detach đúng cách để ngắt gradient mà vẫn hiểu tác động chia sẻ bộ nhớ.
5. Phân biệt torch.no_grad(), torch.inference_mode(), torch.enable_grad() và model.eval().
6. Áp dụng những công cụ này khi đóng băng backbone, trích xuất đặc trưng, huấn luyện nhiều thành phần, xử lý chuỗi dài và đánh giá mô hình.
7. Nhận diện các lỗi âm thầm làm mất gradient, giữ đồ thị quá lâu hoặc làm sai thí nghiệm.

## 2. Autograd ghi đồ thị và tính đạo hàm như thế nào?

### 2.1. Đồ thị tính toán động

Giả sử \(x\) là biến đầu vào và \(w\) là tham số:

\[
y=wx^2,\qquad L=(y-t)^2.
\]

Để cập nhật \(w\), ta cần đạo hàm:

\[
\frac{\partial L}{\partial w}
=2(y-t)x^2.
\]

Khi gradient mode được bật, các phép toán áp dụng lên tensor có requires_grad=True sẽ tạo quan hệ giữa đầu ra và đầu vào. Autograd dùng **quy tắc dây chuyền** để đi ngược từ \(L\) đến \(w\) và tính gradient.

~~~mermaid
flowchart LR
    X["x: đầu vào"] --> S["Bình phương x²"]
    S --> M["Nhân với w"]
    W["w: tham số cần học"] --> M
    M --> L["Loss L"]
    T["t: nhãn mục tiêu"] --> L
    L -. "backward: truyền đạo hàm" .-> W
~~~

PyTorch dùng **đồ thị động**: thông thường đồ thị được tạo trong lần chạy forward và các phần trung gian cần thiết được giải phóng sau backward. Nếu chạy forward một lần nữa, ta xây đồ thị mới; không cần thiết lập trước một đồ thị cố định cho mọi batch.

### 2.2. requires_grad, is_leaf, grad_fn và .grad

Các khái niệm cần tách biệt:

| Thuộc tính / API | Trả lời câu hỏi | Ghi nhớ |
|---|---|---|
| requires_grad | Tensor này có cần autograd theo dõi đạo hàm khi ghi đồ thị không? | Thường True trên tham số cần huấn luyện. |
| is_leaf | Đây có phải tensor lá trong ý nghĩa của autograd không? | Tensor tham số do người dùng tạo trực tiếp thường là lá. |
| grad_fn | Tensor được tạo bởi phép toán nào có ghi đồ thị? | Tensor trung gian thường có grad_fn; tensor lá thường không. |
| .grad | Gradient được tích lũy vào tensor này sau backward là bao nhiêu? | Mặc định chỉ tensor lá có requires_grad=True được điền .grad. |
| torch.is_grad_enabled() | Ngữ cảnh hiện tại có đang ghi đồ thị ngược không? | Có thể bật/tắt tạm thời, độc lập với cờ trên tensor. |

Ví dụ có thể chạy trực tiếp:

~~~python
import torch

x = torch.tensor([2.0, -1.0], requires_grad=True)
y = x * 3.0
loss = y.square().sum()

print(x.is_leaf)          # True
print(y.is_leaf)          # False
print(x.grad_fn)          # None
print(y.grad_fn)          # đối tượng backward của phép nhân
print(x.grad)             # None: chưa chạy backward

loss.backward()

print(x.grad)             # tensor([36., -18.])
print(y.grad)             # None theo mặc định
~~~

Vì \(L=\sum_i(3x_i)^2=9\sum_i x_i^2\), đạo hàm theo mỗi \(x_i\) là \(18x_i\), nên gradient là \([36,-18]\).

Nếu thực sự cần xem gradient của tensor **không phải lá**, có thể gọi y.retain_grad() **trước** backward. Việc lưu gradient trung gian làm tốn thêm bộ nhớ và không cần thiết cho luồng huấn luyện thông thường.

**Điểm quan trọng:** requires_grad=True trên tham số không tự làm gradient xuất hiện. Gradient chỉ được tính sau khi có một đường đi còn nối loss với tham số và thực hiện phép đạo hàm thích hợp.

### 2.3. Loss vô hướng và loss dạng vector

backward() không truyền đối số thường dùng cho loss vô hướng. Với loss dạng vector, PyTorch cần vector để nhân với Jacobian:

~~~python
x = torch.tensor([1.0, 2.0, 3.0], requires_grad=True)
v = x.square()

# Đạo hàm của tổng ba phần tử:
v.backward(gradient=torch.ones_like(v))
print(x.grad)   # tensor([2., 4., 6.])
~~~

Nếu mục tiêu là loss trung bình, thường đơn giản và rõ ràng hơn khi gọi loss_per_item.mean().backward().

## 3. Vòng đời gradient trong huấn luyện

### 3.1. Vì sao phải xóa gradient?

Sau backward(), PyTorch **cộng dồn** gradient vào .grad của các tensor lá. Nó không tự thay thế gradient cũ bằng gradient mới. Hành vi này hỗ trợ gradient accumulation, nhưng cũng có thể dẫn đến cập nhật sai nếu quên xóa gradient.

Ví dụ:

~~~python
import torch

w = torch.tensor(2.0, requires_grad=True)

loss1 = w.square()         # đạo hàm 2*w = 4
loss1.backward()
print(w.grad.item())       # 4.0

loss2 = w.square()         # đồ thị mới, đạo hàm vẫn bằng 4
loss2.backward()
print(w.grad.item())       # 8.0, đã cộng dồn

w.grad = None              # xóa gradient
loss3 = w.square()
loss3.backward()
print(w.grad.item())       # 4.0
~~~

Trong huấn luyện dùng optimizer, cách chuẩn là xóa gradient qua optimizer.zero_grad(). Chỉ những tham số thuộc optimizer đó mới được xử lý; nếu có nhiều optimizer hoặc có tensor cần gradient ngoài optimizer, hãy quản lý chúng riêng.

### 3.2. Một vòng cập nhật tiêu chuẩn

~~~python
import torch
from torch import nn

model = nn.Linear(10, 3)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
criterion = nn.CrossEntropyLoss()

features = torch.randn(16, 10)
labels = torch.randint(0, 3, (16,))

model.train()                         # cấu hình hành vi tầng khi huấn luyện

optimizer.zero_grad(set_to_none=True)  # 1. bỏ gradient vòng trước
logits = model(features)              # 2. tạo đồ thị forward
loss = criterion(logits, labels)      # 3. tính loss
loss.backward()                       # 4. tích lũy gradient
optimizer.step()                      # 5. cập nhật tham số

print(float(loss.detach()))          # giá trị dùng ghi log
~~~

Thứ tự cốt lõi là:

~~~text
zero_grad → forward → loss → backward → optimizer.step
~~~

zero_grad(set_to_none=True) đặt .grad thành None (thay vì tạo/ghi số 0 trong vùng nhớ gradient). Cách này có thể giảm thao tác bộ nhớ. Một tham số có grad=None thường bị optimizer **bỏ qua bước cập nhật**, còn grad là tensor toàn số 0 vẫn có thể đi qua xử lý của optimizer, bao gồm một số cơ chế như weight decay hoặc trạng thái động lượng. Do đó None và 0 không hoàn toàn đồng nghĩa trong mọi optimizer.

### 3.3. Gradient accumulation để mô phỏng batch lớn

Giả sử giới hạn bộ nhớ GPU chỉ cho phép micro-batch 8 mẫu, nhưng muốn có gradient tương ứng với batch 32 mẫu. Nếu bốn micro-batch có kích thước bằng nhau và loss trả về trung bình theo micro-batch, ta có thể:

~~~python
accumulation_steps = 4
optimizer.zero_grad(set_to_none=True)

for micro_x, micro_y in four_micro_batches:
    logits = model(micro_x)
    loss = criterion(logits, micro_y) / accumulation_steps
    loss.backward()

optimizer.step()
~~~

Sau bốn lần backward, gradient tích lũy xấp xỉ gradient của **loss trung bình trên 32 mẫu** nếu loss phân rã theo từng mẫu và không có thành phần tương tác giữa các micro-batch. Nếu micro-batch có kích thước khác nhau, phải trọng số theo số mẫu hoặc phần tử hợp lệ; chia cho số micro-batch đơn thuần có thể sai.

**Giới hạn cần kiểm chứng:** BatchNorm, một số cách lấy mẫu, augmentation phụ thuộc batch, loss tương tác giữa các cặp mẫu và randomness của dropout có thể khiến huấn luyện bằng nhiều micro-batch không trùng hoàn toàn với forward trên một batch lớn, dù tổng gradient được chuẩn hóa đúng.

### 3.4. Gradient clipping

Khi gradient có chuẩn quá lớn (ví dụ trong RNN hoặc mô hình sâu), có thể giới hạn chuẩn gradient **sau backward, trước optimizer.step**:

~~~python
optimizer.zero_grad(set_to_none=True)
loss = criterion(model(features), labels)
loss.backward()

total_norm = torch.nn.utils.clip_grad_norm_(
    model.parameters(), max_norm=1.0
)
optimizer.step()
~~~

clip_grad_norm_ thay đổi các gradient hiện có tại chỗ và trả về chuẩn gradient tổng trước khi cắt. Cắt gradient không đảm bảo nghiệm tốt hơn; cần xem loss, độ ổn định, chuẩn gradient và chất lượng trên tập đánh giá khi so sánh các cấu hình.

Với mixed precision có gradient scaling, phải **unscale** gradient trước khi clipping để ngưỡng cắt được tính trên gradient theo thang thực:

~~~python
# Minh họa thứ tự dùng GradScaler trong huấn luyện AMP trên CUDA
scaler.scale(loss).backward()
scaler.unscale_(optimizer)
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
scaler.step(optimizer)
scaler.update()
~~~

Đoạn trên là phần tiếp nối của forward/loss đã chạy trong ngữ cảnh autocast và có scaler khởi tạo phù hợp. Không gọi optimizer.step() thêm lần nữa trong chính vòng cập nhật này.

## 4. detach: ngắt cạnh truyền gradient

### 4.1. detach làm gì?

tensor.detach() tạo một tensor mới **không còn lịch sử autograd ngược** của phép tính trước đó. Kết quả mặc định có requires_grad=False, grad_fn=None, nhưng vẫn **chia sẻ cùng vùng lưu trữ dữ liệu** với tensor nguồn.

~~~python
import torch

x = torch.tensor(2.0, requires_grad=True)
a = x * 3.0
b = a.detach()

print(a.requires_grad)  # True
print(b.requires_grad)  # False
print(b.grad_fn)        # None
~~~

Trong đồ thị:

~~~mermaid
flowchart LR
    X["x (cần gradient)"] --> A["a = 3x"]
    A --> L1["Loss 1"]
    A --> D["b = a.detach()"]
    D --> L2["Loss 2"]
    L1 -. "gradient về x" .-> X
    L2 -. "đường gradient dừng ở detach" .-> D
~~~

Nếu loss tổng gồm một nhánh phụ thuộc a và một nhánh phụ thuộc b, chỉ nhánh còn nối với a mới truyền gradient về x.

### 4.2. Ví dụ tách nhánh: xem đúng đạo hàm

~~~python
x = torch.tensor(2.0, requires_grad=True)

a = 3.0 * x              # a = 6
b = a.detach()            # b = 6, ngắt đồ thị ở đây
loss = a.square() + b.square()
loss.backward()

print(loss.item())        # 72.0
print(x.grad.item())      # 36.0, chỉ từ a**2
~~~

Ta có:

\[
L=(3x)^2+\operatorname{stopgrad}(3x)^2.
\]

Giá trị tại \(x=2\) là 72; nhưng đạo hàm qua nhánh thứ hai bằng 0 nên:

\[
\frac{dL}{dx}=18x=36.
\]

Nếu bỏ detach thì \(L=18x^2\) và đạo hàm tại \(x=2\) là 72. **Giá trị forward giống nhau không có nghĩa gradient giống nhau.** Đây là lý do detach phải được coi là một quyết định học thuật về nơi gradient được phép chảy qua.

### 4.3. detach, clone và chia sẻ bộ nhớ

| Thao tác | Còn lịch sử gradient? | Dữ liệu có thể chia sẻ bộ nhớ với nguồn? | Mục đích điển hình |
|---|---|---|---|
| y = x | Giống x | Có, cùng tensor | Đặt bí danh. |
| y = x.clone() | Có, nếu x đang được theo dõi | Không, tạo bản sao | Cần bộ nhớ riêng nhưng vẫn giữ đường gradient. |
| y = x.detach() | Không | **Có** | Ngắt gradient mà không cần sao chép dữ liệu. |
| y = x.detach().clone() | Không | Không | Bản sao độc lập để lưu hoặc chỉnh sửa. |
| y = x.detach().requires_grad_() | Tạo điểm bắt đầu đạo hàm mới | Có thể có | Coi giá trị hiện tại là biến lá mới. |

Vì detach có thể chia sẻ bộ nhớ, sửa tại chỗ tensor đã detach cũng có thể thay đổi tensor nguồn và ảnh hưởng đến các giá trị autograd cần cho backward, thậm chí gây lỗi kiểm tra phiên bản. Khi muốn lưu một bản snapshot để chỉnh sửa, dùng detach().clone().

Không nên dùng thuộc tính .data để lách qua autograd: thay đổi dữ liệu theo cách đó có thể né cơ chế kiểm tra an toàn và tạo gradient sai. Nếu cần biến thể tại chỗ của tham số trong thuật toán tối ưu thủ công, dùng torch.no_grad() và kiểm soát bước cập nhật rõ ràng.

**Lưu ý về detach_():** Đây là thao tác tại chỗ, không hoạt động với mọi tensor view và thay đổi chính tensor đang tham chiếu. detach() (không có dấu gạch dưới) thường an toàn, dễ đọc và thích hợp hơn.

### 4.4. detach khác gì với chuyển đổi số để ghi log?

loss.detach() trả lại **tensor** đã ngắt gradient. loss.item() chuyển tensor **một phần tử** thành số Python (nếu có GPU, thao tác này có thể đồng bộ CPU–GPU). Cả hai thường phù hợp để ghi số loss ra ngoài đồ thị, nhưng .item() không còn là tensor để tiếp tục tính toán có đạo hàm.

~~~python
# Ghi log, không lưu đồ thị autograd qua nhiều bước
history.append(loss.detach().cpu().item())

# Nếu cần lưu snapshot tensor độc lập:
snapshot = features.detach().clone()
~~~

Nếu tạo danh sách history bằng chính loss hoặc output có grad_fn trên hàng nghìn bước, danh sách có thể giữ tham chiếu đến đồ thị và làm tăng tiêu thụ bộ nhớ.

## 5. Các ngữ cảnh điều khiển việc ghi đồ thị

PyTorch cung cấp các chế độ thực thi để kiểm soát autograd. Chúng khác với thuộc tính requires_grad của từng tensor.

### 5.1. torch.no_grad()

Trong khối with torch.no_grad():, phần lớn phép toán mới **không được autograd ghi vào đồ thị ngược**, ngay cả khi đầu vào có requires_grad=True. Chế độ này thích hợp cho suy luận, đánh giá, cập nhật tham số thủ công hoặc thao tác phụ trợ không cần gradient.

~~~python
x = torch.tensor(2.0, requires_grad=True)

y = x * 3                 # có grad_fn
with torch.no_grad():
    z = x * 3             # không có grad_fn
    print(torch.is_grad_enabled())  # False

print(y.requires_grad)     # True
print(z.requires_grad)     # False
print(x.requires_grad)     # True: cờ gốc của x không đổi
~~~

no_grad tác động đến việc ghi đồ thị của **các phép toán trong khối**, không xóa lịch sử đã tồn tại trên tensor trước đó và không tự thay đổi requires_grad của tham số. Có một ngoại lệ về hàm tạo tensor/factory nhận tham số requires_grad riêng: các hàm này vẫn có thể tạo tensor với requires_grad=True bên trong no_grad. Ngoài ra, no_grad không nhằm tắt forward-mode automatic differentiation; phần này cần cơ chế xử lý riêng nếu sử dụng.

### 5.2. torch.inference_mode()

torch.inference_mode() cũng không ghi đồ thị ngược, đồng thời bỏ qua một số cơ chế theo dõi bổ sung như view tracking và cập nhật version counter; vì vậy có thể hiệu quả hơn trong suy luận thuần túy.

~~~python
model.eval()
with torch.inference_mode():
    predictions = model(features)
    classes = predictions.argmax(dim=1)
~~~

**Giới hạn quan trọng:** Tensor được **tạo trong inference_mode** chịu một số hạn chế khi muốn đưa trở lại phép tính autograd sau đó. Không nên giữ những tensor này để tham gia trực tiếp vào phần huấn luyện cần gradient; nếu phải tái sử dụng như dữ liệu ở bên ngoài ngữ cảnh này, hãy tạo bản sao tensor thông thường ở bên ngoài, ví dụ clone() khi phù hợp. inference_mode cũng vô hiệu hóa forward-mode AD.

Nếu mục tiêu là trích xuất đầu ra tạm thời chỉ để tính metric hoặc triển khai suy luận, inference_mode thường là lựa chọn tốt. Nếu dự định dùng kết quả trong những phép tính huấn luyện tiếp theo, hãy cân nhắc no_grad và kiểm tra đường truyền gradient mong muốn.

### 5.3. torch.enable_grad() và torch.set_grad_enabled()

torch.enable_grad() tạm thời bật lại ghi đồ thị, kể cả khi đang ở trong no_grad:

~~~python
x = torch.tensor(2.0, requires_grad=True)

with torch.no_grad():
    a = x.square()
    with torch.enable_grad():
        b = x.square()

print(a.requires_grad)    # False
print(b.requires_grad)    # True
~~~

torch.set_grad_enabled(flag) hữu ích khi cùng một hàm phục vụ cả huấn luyện và kiểm thử:

~~~python
def forward_loss(model, x, y, need_gradient: bool):
    with torch.set_grad_enabled(need_gradient):
        prediction = model(x)
        loss = torch.nn.functional.mse_loss(prediction, y)
    return loss
~~~

Khi cần gradient, hàm gọi phải thực hiện backward trên loss và đảm bảo các tensor đầu vào phù hợp. Khi không cần, graph không được ghi cho các phép toán vừa thực hiện. Những grad mode này là trạng thái theo thread, có thể lồng nhau; kết thúc ngữ cảnh thì trạng thái bên ngoài được khôi phục. enable_grad không phải công cụ để vượt qua các hạn chế riêng của inference_mode.

### 5.4. So sánh ba chế độ và detach

| Cơ chế | Phạm vi tác dụng | Có ghi đồ thị cho phép toán mới? | Có thay đổi dữ liệu / history của tensor nguồn? | Trường hợp nên dùng |
|---|---|---|---|---|
| detach() | Một tensor và các phép tính phụ thuộc vào bản đã detach | Nhánh trước detach bị ngắt; có thể tạo đồ thị mới nếu bật requires_grad trên tensor kết quả | Tạo tensor mới ngắt history, thường chia sẻ storage | Ngắt gradient tại điểm xác định. |
| no_grad() | Khối lệnh | Không (trừ những ngoại lệ tạo tensor nêu trên) | Không xóa history có sẵn; chỉ đổi cách chạy phép toán mới | Đánh giá, xử lý tạm, cập nhật thủ công. |
| inference_mode() | Khối lệnh | Không | Tensor tạo trong khối có hạn chế autograd bổ sung | Suy luận chỉ đọc, đo hiệu năng. |
| enable_grad() | Khối lệnh | Có khi đầu vào/tham số cần gradient, trong grad mode thông thường | Không | Bật lại gradient cục bộ. |

Cần phân biệt **ngắt một nhánh** (detach) với **ngừng ghi đồ thị cho cả một vùng phép toán** (no_grad/inference_mode). Thay thế tùy tiện giữa các công cụ có thể làm đứt gradient đến những mô-đun khác.

## 6. model.train(), model.eval() và grad mode là hai trục độc lập

model.train() và model.eval() thay đổi **hành vi của một số lớp**, điển hình:

- Dropout: trong train thường lấy mẫu mặt nạ ngẫu nhiên; trong eval không áp dropout theo cách huấn luyện.
- BatchNorm: trong train dùng thống kê batch và cập nhật running statistics; trong eval thường dùng running statistics đã lưu, theo thiết lập theo dõi thống kê.

**model.eval() không tự gọi no_grad()** và không ngăn tham số nhận gradient. Tương tự, model.train() không bảo đảm phép toán được ghi đồ thị nếu đang ở trong no_grad.

| Trạng thái module | Grad mode | Hệ quả |
|---|---|---|
| model.train() | Bật (mặc định) | Huấn luyện thông thường, có thể ghi đồ thị. |
| model.eval() | Bật (mặc định) | Hành vi eval của các lớp, **vẫn có thể** tính gradient; hữu ích khi phân tích saliency. |
| model.train() | no_grad() | Hành vi train của Dropout/BatchNorm nhưng không ghi đồ thị ngược. |
| model.eval() | inference_mode() | Cấu hình điển hình cho đánh giá/suy luận không cần gradient. |

Một vòng đánh giá thông thường:

~~~python
model.eval()
total_loss = 0.0
total_count = 0

with torch.inference_mode():
    for batch_x, batch_y in validation_loader:
        logits = model(batch_x)
        # reduction="sum" để cộng theo số mẫu cho ví dụ phân loại
        batch_loss_sum = torch.nn.functional.cross_entropy(
            logits, batch_y, reduction="sum"
        )
        total_loss += batch_loss_sum.item()
        total_count += batch_y.size(0)

mean_loss = total_loss / total_count
model.train()  # chỉ khôi phục nếu trước đó đã ở chế độ train
~~~

Mẫu này giả định mỗi batch_y có một nhãn lớp cho mỗi ví dụ. Với bài toán chuỗi có padding hay loss quy đổi theo token, mẫu số phải phù hợp với đơn vị metric (token hợp lệ, mẫu, frame...). Khi chuyển đổi giữa train và eval trong hàm dùng chung, nên ghi nhớ trạng thái model.training ban đầu và khôi phục trạng thái đó nếu cần.

## 7. Đóng băng backbone và huấn luyện riêng phần đầu

Một kịch bản phổ biến: dùng encoder ảnh đã học, đóng băng tham số encoder, rồi huấn luyện một classifier mới.

~~~python
import torch
from torch import nn

encoder = nn.Sequential(
    nn.Linear(128, 64),
    nn.ReLU()
)
head = nn.Linear(64, 5)

for param in encoder.parameters():
    param.requires_grad_(False)

optimizer = torch.optim.AdamW(head.parameters(), lr=1e-3)

encoder.eval()
head.train()

x = torch.randn(16, 128)
y = torch.randint(0, 5, (16,))

with torch.no_grad():
    features = encoder(x)

logits = head(features)          # đồ thị cho tham số head vẫn được ghi
loss = nn.CrossEntropyLoss()(logits, y)

optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()

print(head.weight.grad is None)  # False
print(encoder[0].weight.grad)    # None
~~~

Phân biệt ba hành động:

1. **requires_grad_(False)** trên tham số encoder: khóa gradient đến các tham số đó, nhưng không nhất thiết ngăn ghi đồ thị cho gradient của **đầu vào** hoặc các tham số khác.
2. **no_grad()** quanh forward encoder: ngăn ghi đồ thị trong vùng đó; tiết kiệm tài nguyên khi thật sự không cần gradient đi qua encoder.
3. **encoder.eval()**: đổi hành vi của các lớp như Dropout/BatchNorm, không tự khóa gradient tham số.

Nếu cần tối ưu đầu vào \(x\) (ví dụ tối ưu embedding đầu vào, saliency, adversarial training) hoặc cần gradient xuyên qua encoder đến một module đứng trước nó, **không dùng no_grad() cho encoder**. Có thể giữ requires_grad_(False) đối với tham số encoder mà vẫn cho gradient đi qua các phép toán encoder để đến đầu vào.

Nếu muốn fine-tune encoder, phải bật lại requires_grad cho những tham số được chọn, đưa tham số đó vào optimizer phù hợp và chạy forward trong grad mode. Với BatchNorm, còn phải quyết định có cập nhật thống kê chạy hay không theo mục tiêu thực nghiệm.

## 8. Detach trong mô hình tuần tự và huấn luyện nhiều thành phần

### 8.1. Ngắt lịch sử ở ranh giới chuỗi (truncated BPTT)

Trong RNN xử lý chuỗi dài, trạng thái ẩn \(h_t\) nối các bước thời gian. Nếu giữ nguyên tensor chứa lịch sử tính toán qua nhiều đoạn dữ liệu, đồ thị có thể kéo dài liên tục và tiêu thụ bộ nhớ lớn.

Một mô hình đơn giản theo đoạn:

~~~python
hidden = None

for sequence_chunk, target_chunk in chunks:
    if hidden is not None:
        hidden = hidden.detach()

    optimizer.zero_grad(set_to_none=True)
    prediction, hidden = model(sequence_chunk, hidden)
    loss = loss_fn(prediction, target_chunk)
    loss.backward()
    optimizer.step()
~~~

**Giả định:** model trả hidden dạng tensor; với LSTM, hidden thường là một tuple (h, c), cần detach **từng phần tử**. Các đoạn phải được tổ chức đúng thứ tự thời gian và trạng thái phải đặt lại khi chuyển sang chuỗi độc lập.

Ở ranh giới giữa các đoạn, detach làm ngừng gradient đi qua phần quá khứ. Đây là **truncated backpropagation through time (TBPTT)**: một lựa chọn đổi giữa bộ nhớ/chi phí và phạm vi phụ thuộc dài hạn mà mô hình có thể học. Không phải cách tự động sửa mọi vấn đề biến mất/nổ gradient.

### 8.2. Huấn luyện discriminator trong GAN

Giả sử generator tạo ảnh giả và discriminator đánh giá ảnh. Khi **huấn luyện discriminator**, ta thường không muốn backprop vào generator:

~~~python
optimizer_d.zero_grad(set_to_none=True)

fake_images = generator(noise).detach()
score_fake = discriminator(fake_images)
score_real = discriminator(real_images)

loss_d = discriminator_loss(score_real, score_fake)
loss_d.backward()
optimizer_d.step()
~~~

Ở **bước huấn luyện generator**, phải chạy generator để giữ đồ thị gradient của nó và không detach kết quả trước khi đi qua discriminator:

~~~python
optimizer_g.zero_grad(set_to_none=True)

fake_images = generator(noise)
score_fake = discriminator(fake_images)
loss_g = generator_loss(score_fake)

loss_g.backward()
optimizer_g.step()
~~~

Nếu không muốn tích lũy gradient của discriminator trong pha huấn luyện generator, có thể tạm đặt requires_grad_(False) cho tham số discriminator trước forward và khôi phục sau pha đó; đường gradient qua discriminator đến fake_images vẫn cần được giữ. Việc này khác với bọc discriminator trong no_grad(), vì no_grad() sẽ cắt luôn đường gradient generator cần dùng.

Trong thực tế phải kiểm soát đúng các optimizer, lịch cập nhật, batch và loss; hai đoạn trên chỉ minh họa vị trí detach, chưa phải một triển khai GAN đầy đủ.

### 8.3. Target network và mục tiêu tự giám sát

Một mạng target cung cấp giá trị đích để mạng online học theo. Nếu mục tiêu không được huấn luyện trong bước hiện tại, dùng no_grad để tạo đích:

~~~python
# online_net: mạng được tối ưu
# target_net: mạng target đã được quản lý/cập nhật riêng
optimizer.zero_grad(set_to_none=True)

online_prediction = online_net(inputs)
with torch.no_grad():
    target_prediction = target_net(target_inputs)

loss = torch.nn.functional.mse_loss(
    online_prediction, target_prediction
)
loss.backward()
optimizer.step()
~~~

Loss vẫn có gradient đối với online_net; target_prediction là giá trị đối chiếu không truyền gradient. Nếu thuật toán yêu cầu giáo viên, EMA target hay stop-gradient ở một nhánh cụ thể, việc cập nhật target network phải theo đúng thiết kế đó. Không phải mọi bài toán có hai mạng đều cần detach một nhánh.

### 8.4. Dữ liệu đồ thị và cache embedding

Trong GNN, embedding nút có thể nối qua nhiều tầng truyền thông điệp. Nếu cache embedding cho nhiều bước huấn luyện, lưu cả tensor có grad_fn có thể giữ đồ thị của lần forward trước. Dùng embedding.detach() khi cache chỉ để truy xuất hoặc đánh giá, hoặc detach().clone() nếu cần bản sao không chia sẻ bộ nhớ.

Nếu muốn cập nhật encoder đồ thị từ loss của tác vụ downstream, **không được detach embedding trước head**. Điểm đặt detach phải dựa trên mục tiêu tối ưu, không chỉ dựa trên việc muốn tiết kiệm bộ nhớ.

## 9. Tính gradient tường minh bằng torch.autograd.grad

Không phải lần nào ta cần gradient cũng cần ghi vào .grad của tham số và gọi optimizer.

torch.autograd.grad(outputs, inputs) trả về gradient của outputs theo inputs, **không tự cộng gradient vào inputs.grad**:

~~~python
import torch

x = torch.tensor([1.0, 2.0, 3.0], requires_grad=True)
score = (x.square()).sum()

(grad_x,) = torch.autograd.grad(score, x)

print(grad_x)  # tensor([2., 4., 6.])
print(x.grad)  # None
~~~

Cách này hữu ích khi tính sensitivity/saliency theo đầu vào, gradient penalty hoặc đạo hàm phục vụ thuật toán riêng.

Nếu tính đạo hàm bậc cao, có thể cần create_graph=True để lưu đồ thị của phép tính gradient. Nếu cố dùng backward nhiều lần trên **cùng** đồ thị đã được giải phóng, PyTorch có thể báo lỗi. Chỉ dùng retain_graph=True khi thực sự cần tái sử dụng đồ thị và biết chi phí bộ nhớ; phương án đơn giản hơn thường là cộng các hạng loss rồi backward một lần hoặc forward lại khi phù hợp.

## 10. Những lỗi phổ biến và cách chẩn đoán

### 10.1. Loss không có đường gradient

~~~python
pred = model(inputs)
loss = criterion(pred.detach(), targets)
loss.backward()  # có thể báo lỗi: tensor loss không cần gradient
~~~

Nếu nhánh loss duy nhất đi qua pred.detach(), autograd không còn đường về model. Trong loss phức hợp, chương trình vẫn có thể chạy nhưng chỉ một số nhánh được cập nhật.

**Kiểm tra:** in loss.requires_grad, pred.requires_grad, pred.grad_fn; kiểm tra điều kiện dùng detach/no_grad; sau backward xem .grad của những tham số cần học.

### 10.2. Nhầm zero_grad với optimizer.step

Nếu thực hiện zero_grad sau backward nhưng trước optimizer.step, gradient vừa tính bị xóa. Ngược lại, nếu không zero_grad ở ranh giới bước mới, gradient từ batch cũ sẽ tiếp tục tích lũy.

Hãy xác định rõ **đơn vị cập nhật**: một batch, nhiều micro-batch hoặc một vòng loss nhiều nhánh; chỉ zero_grad ở đầu mỗi đơn vị đó.

### 10.3. Sử dụng view hoặc sửa tại chỗ dữ liệu đã detach

Detach không đồng nghĩa deep copy. Các phép sửa tại chỗ trên vùng storage dùng chung có thể làm thay đổi tensor nguồn, gây lỗi backward hoặc giá trị không mong muốn.

**Cách phòng tránh:** nếu cần chỉnh sửa độc lập, dùng tensor.detach().clone(); hạn chế các thao tác in-place trên tensor có liên hệ với đồ thị đang dùng.

### 10.4. Giữ đồ thị qua danh sách hoặc thống kê

~~~python
# Dễ giữ history của nhiều iteration:
bad_history.append(loss)

# Chỉ cần số liệu:
good_history.append(loss.detach().item())
~~~

Nếu cần phép tính gradient qua nhiều bước, lưu loss với history có thể là chủ đích. Nếu chỉ phục vụ logging, nên cắt history. Với GPU, item() có thể tạo điểm đồng bộ; trong một vòng huấn luyện tốc độ cao, nên cân nhắc tần suất log.

### 10.5. Gộp nhầm model.eval với không ghi đồ thị

~~~python
model.eval()
prediction = model(inputs)  # Vẫn có thể ghi đồ thị
~~~

Với đánh giá thông thường, dùng model.eval() kết hợp no_grad()/inference_mode(). Ngược lại, nếu cần saliency qua lớp CNN hoặc mô hình văn bản, giữ grad mode trong eval và chuẩn bị inputs.requires_grad_(True) theo bài toán phân tích.

### 10.6. Quên bật lại gradient khi fine-tune

Nếu tham số vẫn requires_grad=False, kể cả đã đưa vào optimizer thì backward không tạo gradient cho chúng. Nếu tham số đã bật lại nhưng **không có mặt trong optimizer**, .grad có thể xuất hiện mà optimizer.step() vẫn không cập nhật chúng.

Kiểm tra đồng thời: cờ requires_grad, đường đi loss, trạng thái grad mode, tập tham số của optimizer và lịch zero_grad/step.

### 10.7. Thay thế detach bằng in-place hoặc .data

Không dùng tensor.data để ngắt gradient hay cập nhật tham số. Dùng detach, no_grad hoặc phương pháp tối ưu được hỗ trợ rõ ràng. Với cập nhật thủ công:

~~~python
with torch.no_grad():
    for param in model.parameters():
        if param.grad is not None:
            param.add_(param.grad, alpha=-learning_rate)
~~~

Ví dụ này chỉ mô tả SGD đơn giản không có momentum/weight decay; với huấn luyện thực tế nên dùng optimizer tiêu chuẩn.

## 11. Checklist khi tối ưu và đánh giá

| Bạn muốn làm gì? | Lựa chọn thông thường | Điều cần kiểm chứng |
|---|---|---|
| Huấn luyện toàn bộ mạng | train(), grad mode mặc định, zero_grad → backward → step | .grad khác None trên tham số cần học; loss có xu hướng giảm. |
| Chỉ huấn luyện head | Khóa tham số encoder; no_grad encoder nếu không cần đạo hàm xuyên qua | Head vẫn có gradient; encoder không được cập nhật. |
| Trích embedding làm đặc trưng cố định | encoder.eval(), no_grad hoặc inference_mode | Có tái sử dụng embedding trong đồ thị huấn luyện sau này không? |
| Đánh giá/tính metric | eval() và inference_mode() | Đơn vị mẫu/label/token khi cộng metric; trạng thái module sau khi đánh giá. |
| Ghi log loss | loss.detach().item() | Tránh giữ graph và gọi item quá thường xuyên. |
| Giữ snapshot tensor độc lập | detach().clone() | Không cần đường gradient về tensor nguồn. |
| Ngắt đường gradient giữa hai khối | detach() tại đúng ranh giới | Không cắt nhầm gradient downstream cần dùng. |
| Tích lũy gradient để batch hiệu dụng lớn | Nhiều backward, một step, chuẩn hóa loss | Kích thước micro-batch và loss phụ thuộc batch. |
| Chống gradient quá lớn | clip_grad_norm_ sau backward | Nếu AMP scaling, unscale trước khi clip. |
| Tính saliency/đạo hàm theo input | autograd.grad hoặc backward với input requires_grad=True | Không bọc phần forward cần đạo hàm bằng no_grad/inference_mode. |

Thực nghiệm nên ghi rõ phiên bản mô hình, seed, batch size, gradient accumulation steps, thiết lập train/eval, các lớp đã đóng băng, gradient clipping và cách đo loss. Các lựa chọn này có thể thay đổi tốc độ, bộ nhớ, độ ổn định và khả năng khái quát, đặc biệt khi so sánh các kiến trúc mạng trên cùng bộ dữ liệu.

## 12. Bài tập tự thực hành

### Bài 1. Tích lũy gradient

Cho \(w=3\), requires_grad=True. Chạy hai lần forward độc lập với cùng loss \(L=w^2\), mỗi lần gọi backward nhưng không xóa .grad giữa hai lần.

- Giá trị .grad sau lần thứ nhất và lần thứ hai là bao nhiêu?
- Nếu muốn cập nhật theo gradient của **một** loss, cần làm gì trước lần thứ hai?

### Bài 2. Ngắt một nhánh

Cho \(x=2\), \(a=4x\), \(b=a.detach()\), \(L=a^2+3b^2\).

- Tính giá trị \(L\).
- Tính gradient thực sự của \(L\) theo \(x\) mà autograd tạo ra.
- Nếu bỏ detach, gradient sẽ là bao nhiêu?

### Bài 3. Chọn chế độ phù hợp

Bạn có một encoder ảnh có trọng số được đóng băng và một classifier mới. Sau đó cần hai thí nghiệm độc lập:

1. Huấn luyện classifier từ embedding cố định.
2. Tính đạo hàm loss của classifier theo pixel đầu vào để trực quan hóa vùng ảnh ảnh hưởng đến kết quả.

Hãy giải thích khi nào dùng no_grad quanh encoder và khi nào không được dùng.

### Bài 4. Tìm lỗi

~~~python
model.train()
for x, y in train_loader:
    optimizer.zero_grad()
    logits = model(x)
    loss = criterion(logits, y)
    loss.backward()
    optimizer.zero_grad()
    optimizer.step()
~~~

Vì sao mô hình không cập nhật theo gradient vừa tính? Sửa thứ tự thao tác.

### Bài 5. Nối chuỗi thời gian

Một RNN xử lý 100 đoạn liên tiếp của cùng chuỗi. Mỗi lần forward trả ra hidden state dùng cho đoạn kế tiếp. Muốn chỉ backprop qua từng đoạn hiện tại, cần xử lý hidden thế nào? Nếu hidden là tuple gồm hai tensor, cần thao tác ra sao?

<details>
<summary>Đáp án và giải thích</summary>

**Bài 1:** Sau lần đầu, .grad = \(2w=6\). Sau lần hai, .grad = \(6+6=12\). Nếu chỉ muốn gradient của loss mới, đặt .grad=None hoặc gọi zero_grad() trước lần forward/backward tiếp theo.

**Bài 2:** \(a=8\), \(b=8\), \(L=8^2+3\cdot8^2=256\). Chỉ nhánh \(a^2=16x^2\) truyền gradient, nên \(dL/dx=32x=64\). Nếu bỏ detach, \(L=64x^2\) và \(dL/dx=128x=256\) tại \(x=2\).

**Bài 3:** Trong thí nghiệm (1), có thể chạy encoder trong no_grad và huấn luyện head bình thường vì không cần đạo hàm ngược qua encoder. Với (2), muốn có gradient theo ảnh đầu vào thì forward phải ghi đồ thị qua encoder; chỉ đóng băng **tham số** encoder bằng requires_grad_(False), bật requires_grad=True trên đầu vào và để grad mode hoạt động.

**Bài 4:** zero_grad() ngay trước optimizer.step() đã xóa gradient. Chỉ cần một lần zero_grad ở đầu bước, sau đó forward → loss → backward → step; bỏ lời gọi zero_grad thứ hai.

**Bài 5:** Tại đầu mỗi đoạn (trừ đoạn đầu), đặt hidden = hidden.detach() để cắt graph của đoạn trước. Với tuple (h, c), dùng hidden = tuple(state.detach() for state in hidden). Khi bắt đầu chuỗi độc lập, cần đặt lại trạng thái phù hợp; không truyền hidden của chuỗi này sang chuỗi khác ngoài chủ đích mô hình.

</details>

## 13. Tổng hợp: chọn đúng công cụ theo mục tiêu

Ba câu hỏi trước khi viết code autograd là:

1. **Tham số hoặc đầu vào nào thật sự cần đạo hàm?** Thiết lập requires_grad và danh sách tham số của optimizer tương ứng.
2. **Loss cần truyền gradient đi qua những phép toán nào?** Giữ graph trên đường học, đặt detach đúng ranh giới và chỉ dùng no_grad/inference_mode ở vùng không cần gradient.
3. **Gradient của bước cập nhật gồm những lần backward nào?** Xóa .grad đúng lúc, chuẩn hóa các phần loss, clipping nếu cần, rồi mới optimizer.step.

Với mục tiêu **AI_DEEP_LEARNING** — thiết kế, huấn luyện và đánh giá các mạng cho nhiều loại dữ liệu — hiểu đúng gradient giúp phân biệt một thay đổi kiến trúc thực sự có ích với một thí nghiệm vô tình thay đổi luồng gradient, trạng thái tầng hoặc cách tích lũy loss. Việc quan sát cả gradient, metric, bộ nhớ và điều kiện chạy là nền tảng để so sánh phương pháp học biểu diễn và tối ưu một cách có cơ sở.
