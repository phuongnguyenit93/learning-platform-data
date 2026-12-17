# Broadcasting, indexing, slicing và thao tác theo batch

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Tensor và autograd  
> **Phạm vi:** Các thao tác tensor cần thiết khi thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; ví dụ sử dụng PyTorch.

Một mạng nơ-ron hiếm khi xử lý từng số riêng lẻ. Đầu vào thường là **tensor nhiều chiều** chứa nhiều mẫu trong một batch; mỗi chiều biểu diễn một ý nghĩa, chẳng hạn số mẫu, kênh ảnh, thời gian hoặc đặc trưng. Vì thế, người học phải nắm được ba nhóm thao tác nền tảng:

- **Broadcasting:** phối hợp tensor có kích thước khác nhau một cách có quy tắc, chẳng hạn chuẩn hóa từng kênh ảnh bằng cùng một bộ tham số.
- **Indexing và slicing:** chọn đúng mẫu, vị trí thời gian, kênh, token hay nhóm phần tử mà không làm nhầm chiều.
- **Thao tác theo batch:** thực hiện phép biến đổi trên nhiều mẫu cùng lúc, hiểu chiều được giữ, chiều bị giảm, cách xử lý chuỗi dài ngắn khác nhau và đường truyền gradient qua các thao tác.

Mục tiêu của bài là giúp bạn **đọc và tự suy luận hình dạng (shape)** trước khi chạy chương trình, viết được phép tính vector hóa và kiểm soát các lỗi thường gặp về bộ nhớ, rò rỉ thông tin giữa mẫu và autograd. Các ví dụ đều dùng tensor nhỏ để có thể tự kiểm tra bằng tay.

## 1. Trước hết: mỗi chiều tensor có một ý nghĩa

Tensor là một mảng nhiều chiều cùng kiểu dữ liệu. Trong PyTorch, `tensor.shape` mô tả số phần tử theo từng trục; `tensor.ndim` là số trục; `tensor.dtype` là kiểu số; `tensor.device` là nơi lưu trữ và tính toán (CPU/GPU).

~~~python
import torch

x = torch.arange(24, dtype=torch.float32).reshape(2, 3, 4)

print(x.shape)       # torch.Size([2, 3, 4])
print(x.ndim)        # 3
print(x.numel())     # 24
print(x.dtype)       # torch.float32
print(x.device)      # cpu, nếu tạo mặc định trên CPU
~~~

Ở đây, **shape `[2, 3, 4]` chưa nói lên ý nghĩa dữ liệu**. Nó có thể là 2 chuỗi × 3 thời điểm × 4 đặc trưng, hoặc 2 ảnh × 3 kênh × 4 pixel đã rút gọn. Ý nghĩa của các trục phải được định nghĩa trong hợp đồng dữ liệu.

| Dữ liệu / tác vụ | Shape thường gặp | Ý nghĩa trục |
|---|---|---|
| Batch ảnh cho CNN | `[B, C, H, W]` | Mẫu, kênh, chiều cao, chiều rộng |
| Batch ảnh dùng bố cục channels-last | `[B, H, W, C]` | Mẫu, chiều cao, chiều rộng, kênh |
| Embedding văn bản | `[B, L, D]` | Mẫu, số token, chiều embedding |
| Logit phân loại | `[B, K]` | Mẫu, số lớp |
| Âm thanh dạng sóng đơn kênh | `[B, T]` | Mẫu, số điểm thời gian |
| Phổ âm thanh, theo một quy ước | `[B, F, T]` | Mẫu, dải tần, khung thời gian |
| Chuỗi thời gian đa biến | `[B, T, F]` | Mẫu, thời điểm, đặc trưng |
| Đồ thị có số nút biến đổi | `[N_total, D]` và vector `batch` | Nút của nhiều đồ thị ghép lại, đặc trưng, ID đồ thị |

Các ký hiệu: `B` là batch size; `C` số kênh; `H, W` kích thước không gian; `L` độ dài chuỗi; `T` số bước thời gian; `F` số đặc trưng hoặc số dải tần tùy ngữ cảnh; `D` chiều biểu diễn; `K` số lớp.

**Quy ước quan trọng:** Tensor ảnh PyTorch cho `torch.nn.Conv2d` thường có bố cục **`[B,C,H,W]`**. Tensor NLP thường có `[B,L,D]`. Không được hoán đổi hai trục vì chúng có cùng kích thước trong một ví dụ nhỏ rồi cho rằng chương trình đúng.

~~~python
B, C, H, W = 4, 3, 16, 16
images = torch.rand(B, C, H, W)
assert images.shape == (4, 3, 16, 16)

# Ảnh đầu tiên còn [C, H, W]; batch size không còn tồn tại.
one_image = images[0]
assert one_image.shape == (3, 16, 16)

# Giữ chiều batch để đưa một ảnh vào Conv2d:
one_image_as_batch = images[0:1]
assert one_image_as_batch.shape == (1, 3, 16, 16)
~~~

Khi đọc một phép toán, hãy trả lời ba câu hỏi: **trục nào chứa mẫu?**, **trục nào chứa đặc trưng cần tác động?**, **đầu ra dự kiến có shape nào?**

## 2. Broadcasting: khi nào hai tensor có thể tính cùng nhau?

### 2.1. Quy tắc so khớp từ chiều cuối

Broadcasting cho phép thực hiện phép toán theo phần tử, ví dụ `a + b` hoặc `a * b`, mà không cần tự sao chép tensor nhỏ thành một tensor lớn. PyTorch so khớp shape **từ phải sang trái**:

1. Nếu số chiều khác nhau, coi những chiều còn thiếu ở **bên trái** là kích thước 1.
2. Hai chiều tương ứng tương thích khi **bằng nhau** hoặc **ít nhất một chiều có kích thước 1**.
3. Kích thước đầu ra tại mỗi chiều là kích thước nhận được sau khi mở rộng chiều 1 tới chiều tương ứng. Nếu có cặp kích thước không tương thích, phép toán thất bại.

Với một trục, phép “mở rộng” kích thước 1 có nghĩa cùng một giá trị được dùng lặp lại ở các vị trí theo trục đó. Điều này không đồng nghĩa PyTorch luôn cấp phát một bản sao đầy đủ của toán hạng.

~~~text
A:             [2, 3, 1]
B:                [3, 5]
B được hiểu:   [1, 3, 5]
Kết quả:       [2, 3, 5]

A:             [4, 5]
B:                [4]
                      ^
                  5 và 4 khác nhau, đều không phải 1 -> lỗi
~~~

| Shape A | Shape B | Shape kết quả | Diễn giải |
|---|---|---|---|
| `[3, 1]` | `[1, 4]` | `[3, 4]` | Mỗi hàng và mỗi cột được kết hợp |
| `[2, 3, 5]` | `[3, 1]` | `[2, 3, 5]` | B được hiểu là `[1, 3, 1]` |
| `[8, 12, 64]` | `[64]` | `[8, 12, 64]` | Cùng một vector đặc trưng cho mọi mẫu và thời điểm |
| `[16, 1, 32]` | `[1, 7, 1]` | `[16, 7, 32]` | Mở rộng trên các trục tương ứng |
| `[4, 5]` | `[4]` | **Lỗi** | Hai chiều cuối là 5 và 4 |
| `[8, 3, 224, 224]` | `[3]` | **Lỗi** | 3 của tensor nhỏ so với W=224, không phải với C=3 |

~~~python
a = torch.arange(3, dtype=torch.float32).reshape(3, 1)
b = torch.tensor([10., 20., 30., 40.]).reshape(1, 4)
c = a + b

print(c)
# tensor([[10., 20., 30., 40.],
#         [11., 21., 31., 41.],
#         [12., 22., 32., 42.]])
assert c.shape == (3, 4)

print(torch.broadcast_shapes((2, 3, 1), (3, 5)))
# torch.Size([2, 3, 5])
~~~

### 2.2. Điều chỉnh trục bằng `None`, `unsqueeze` và `reshape`

Giả sử `images` có shape `[B, C, H, W]` và muốn chuẩn hóa **theo từng kênh** bằng `mean`, `std` có shape `[C]`:

~~~python
images = torch.rand(4, 3, 16, 16)
mean = torch.tensor([0.40, 0.50, 0.60])
std = torch.tensor([0.20, 0.25, 0.30])

# Cần đưa trục kênh ở vị trí thứ 1, đồng thời giữ các trục còn lại.
mean = mean.reshape(1, 3, 1, 1)
std = std.reshape(1, 3, 1, 1)
normalized = (images - mean) / std

assert mean.shape == (1, 3, 1, 1)
assert normalized.shape == (4, 3, 16, 16)

# Cách tương đương từ vector mean ban đầu:
mean_vector = torch.tensor([0.40, 0.50, 0.60])
assert mean_vector[None, :, None, None].shape == (1, 3, 1, 1)
assert mean_vector.unsqueeze(0).unsqueeze(-1).unsqueeze(-1).shape == (1, 3, 1, 1)
~~~

Trong ví dụ này, trục `B` và hai trục không gian được broadcast; cùng một giá trị trung bình theo kênh dùng cho tất cả ảnh và vị trí pixel. **Không** viết `images - mean_vector`: trục cuối của ảnh là `W=16`, không tương thích với `C=3`. Ngay cả khi kích thước W tình cờ bằng 3 và phép trừ chạy được, kết quả vẫn sai về ý nghĩa.

Các hằng số chuẩn hóa phải được xác định từ **dữ liệu huấn luyện hoặc cấu hình của mô hình tiền huấn luyện**, không ước lượng từ test. Kiểu dữ liệu và thiết bị của chúng phải tương thích với tensor ảnh.

Một ứng dụng tương tự cho văn bản: `x` có shape `[B,L,D]`, vector `bias` có shape `[D]` thì `x + bias` là hợp lệ, vì bias tác động theo trục đặc trưng cuối cùng.

### 2.3. `expand` và `repeat` khác nhau về bộ nhớ

~~~python
base = torch.tensor([[1.], [2.], [3.]])  # [3, 1]

shared = base.expand(3, 4)  # [3, 4], view với trục có stride = 0
copied = base.repeat(1, 4)  # [3, 4], tạo dữ liệu lặp

assert torch.equal(shared, copied)
assert shared.shape == (3, 4)
~~~

- `expand` chỉ mở rộng các trục vốn có kích thước 1 (hoặc thêm chiều đầu hợp lệ), **thường không sao chép dữ liệu**; nhiều phần tử logic có thể cùng trỏ tới một vị trí bộ nhớ. Không sửa in-place một tensor đã `expand` khi nhiều phần tử cùng chia sẻ vị trí nhớ.
- `repeat` thực sự sao chép dữ liệu theo số lần chỉ định nên có thể tốn nhiều bộ nhớ.
- Khi viết `a + b`, broadcasting không đòi hỏi dựng sẵn các bản sao đã mở rộng của `a`/`b`; **tensor kết quả** vẫn cần bộ nhớ, trừ những trường hợp tối ưu hoặc thực thi đặc biệt.

Nếu chỉ cần phép cộng/trừ/nhân theo quy tắc broadcast, thường không cần gọi `expand` hoặc `repeat`. Hãy ưu tiên làm rõ shape của toán hạng.

## 3. Indexing và slicing: đọc chính xác dữ liệu đã chọn

### 3.1. Basic indexing: số nguyên, khoảng cắt, dấu ba chấm, thêm trục

Khởi tạo tensor có giá trị dễ tính nhẩm:

~~~python
x = torch.arange(2 * 3 * 4).reshape(2, 3, 4)
print(x)
# tensor([[[ 0,  1,  2,  3],
#          [ 4,  5,  6,  7],
#          [ 8,  9, 10, 11]],
#         [[12, 13, 14, 15],
#          [16, 17, 18, 19],
#          [20, 21, 22, 23]]])
~~~

| Biểu thức | Shape | Ý nghĩa |
|---|---|---|
| `x[0]` | `[3, 4]` | Chọn mẫu đầu tiên; bỏ trục được đánh chỉ số số nguyên |
| `x[0:1]` | `[1, 3, 4]` | Chọn mẫu đầu nhưng **giữ** trục batch |
| `x[:, 1:3, :]` | `[2, 2, 4]` | Giữ cả batch và chọn trục giữa từ 1 đến trước 3 |
| `x[:, :, ::2]` | `[2, 3, 2]` | Lấy cột có chỉ số 0, 2 |
| `x[..., -1]` | `[2, 3]` | Chọn phần tử cuối theo trục cuối |
| `x[:, None, :, :]` | `[2, 1, 3, 4]` | Chèn trục kích thước 1 tại vị trí thứ 1 |

Cú pháp slice là `start:stop:step`, trong đó `stop` **không bao gồm**. Chỉ số âm như `-1` là phần tử cuối; `...` viết gọn các trục chưa liệt kê. Với PyTorch, nên dùng bước dương trong slicing thông thường, không giả định cú pháp đảo chiều bằng bước âm của NumPy luôn được hỗ trợ.

~~~python
assert x[1, 2, 1].item() == 21
assert x[:, 1:3, ::2].shape == (2, 2, 2)
assert x[:, -1, :].shape == (2, 4)
~~~

**Chú ý quan trọng về view:** basic indexing bằng slice thông thường trả về **view** chia sẻ dữ liệu với tensor gốc. Thay đổi in-place trên view có thể làm thay đổi tensor gốc. Dù tiện về bộ nhớ, việc này có thể phá đồ thị gradient hoặc làm hỏng dữ liệu đang được tái sử dụng.

### 3.2. Advanced indexing: chọn nhiều vị trí tùy ý

~~~python
x = torch.arange(24).reshape(2, 3, 4)
selected_channels = x[:, [2, 0], :]
assert selected_channels.shape == (2, 2, 4)

mask = (x % 2 == 0)
even_values = x[mask]
assert even_values.shape == (12,)  # Boolean mask trên toàn tensor -> 1D
~~~

Indexing bằng tensor/list số nguyên hoặc mặt nạ Boolean là **advanced indexing**. Khi **đọc**, advanced indexing tạo một tensor kết quả mới, khác với view của slice thông thường.

Một điểm dễ nhầm: dùng **hai mảng chỉ số cùng lúc** nghĩa là chọn các cặp tọa độ tương ứng, không tự tạo mọi tổ hợp hàng × cột.

~~~python
a = torch.arange(12).reshape(3, 4)

paired = a[[0, 2], [1, 3]]
print(paired.tolist())      # [1, 11] -> (hàng 0, cột 1), (hàng 2, cột 3)

rows = torch.tensor([0, 2])
cols = torch.tensor([1, 3])
grid = a[rows[:, None], cols[None, :]]
print(grid.tolist())        # [[1, 3], [9, 11]]
assert grid.shape == (2, 2)
~~~

Biểu thức `rows[:, None]` có shape `[2,1]` và `cols[None,:]` có shape `[1,2]`; hai bộ chỉ số **broadcast** thành `[2,2]`, tạo lưới tọa độ. Đây là ví dụ broadcasting ngay trong phép indexing.

### 3.3. Chọn một phần tử theo nhãn ở mỗi hàng batch

Trong phân loại, mô hình xuất `logits` shape `[B,K]`; mỗi mẫu có một nhãn `target`. Ta muốn chọn đúng logit của lớp thật cho mỗi mẫu:

~~~python
logits = torch.tensor([
    [1., 2., 0.],
    [4., 0., 1.]
])                             # [B=2, K=3]
target = torch.tensor([1, 0])  # [B=2]
rows = torch.arange(target.numel())

chosen = logits[rows, target]
print(chosen.tolist())         # [2.0, 4.0]
assert chosen.shape == (2,)

# Phép gather tương đương:
chosen_by_gather = logits.gather(
    dim=1, index=target[:, None]
).squeeze(1)
assert torch.equal(chosen, chosen_by_gather)
~~~

**Phân biệt hai biểu thức:** `logits[:, target]` chọn các **cột** cho **mọi** mẫu (shape `[B,B]` trong ví dụ này), còn `logits[rows,target]` lấy **một cột riêng cho từng mẫu** (shape `[B]`). Đây là lỗi shape phổ biến trong việc tự xây hàm loss hoặc tính điểm lớp mục tiêu.

### 3.4. Lọc bằng Boolean mask và cập nhật phần tử

~~~python
values = torch.tensor([1., -2., 3., -4.])
positive = values[values > 0]  # [1., 3.], tensor mới khi đọc advanced index

positive.mul_(10)             # Sửa bản đã chọn, không sửa values
assert values.tolist() == [1., -2., 3., -4.]

values[values < 0] = 0        # Ghi qua advanced indexing vào tensor gốc
assert values.tolist() == [1., 0., 3., 0.]
~~~

Mặt nạ phải phù hợp với các trục được đánh chỉ số. Với mask trùng toàn bộ shape đầu vào, `x[mask]` chọn mọi phần tử đúng và trả về tensor 1D; số phần tử phụ thuộc dữ liệu. Điều này có thể làm mất trục batch, gây khó khăn cho tính loss từng mẫu.

Khi có autograd, **tránh các cập nhật in-place tùy tiện** trên tensor hoặc view đang tham gia tính gradient. Các thao tác như `masked_fill` không có dấu gạch dưới trả về kết quả mới, thường dễ kiểm soát hơn `masked_fill_`. Khi cần giữ dữ liệu gốc, dùng `clone()` có chủ đích.

## 4. Biến đổi shape để thao tác theo batch

### 4.1. `unsqueeze`, `squeeze`, `flatten` và `reshape`

~~~python
x = torch.rand(8, 3, 16, 16)  # [B, C, H, W]

flat = x.flatten(start_dim=1)
assert flat.shape == (8, 3 * 16 * 16)

same_flat = x.reshape(8, -1)
assert same_flat.shape == flat.shape

pooled = x.mean(dim=(2, 3))
assert pooled.shape == (8, 3)  # Global average pooling qua H và W

pooled_keep = x.mean(dim=(2, 3), keepdim=True)
assert pooled_keep.shape == (8, 3, 1, 1)

as_one_sample = x[0].unsqueeze(0)
assert as_one_sample.shape == (1, 3, 16, 16)
~~~

`flatten(start_dim=1)` giữ nguyên trục batch và trải phẳng các trục còn lại; thường dùng trước tầng fully connected. **Không** dùng `x.flatten()` nếu vẫn cần tách biệt các mẫu, vì nó đưa cả batch vào một vector duy nhất.

`squeeze()` loại bỏ **mọi** trục có kích thước 1. Khi batch size bằng 1, `squeeze()` có thể vô tình xóa trục batch. Hãy chỉ định đúng `dim` hoặc dùng phép slicing phù hợp:

~~~python
y = torch.randn(1, 3, 1, 4)
print(y.squeeze().shape)       # [3, 4], mất trục batch
print(y.squeeze(2).shape)      # [1, 3, 4], giữ batch
~~~

`reshape` có thể trả về view **hoặc** tạo bản sao tùy cách lưu dữ liệu, nên không nên dựa vào việc nó luôn chia sẻ bộ nhớ. `view` yêu cầu bố trí bộ nhớ (stride) tương thích.

### 4.2. Hoán vị trục: `transpose` và `permute`

~~~python
time_features = torch.rand(8, 20, 64)         # [B, T, F]
features_time = time_features.transpose(1, 2)  # [B, F, T]
assert features_time.shape == (8, 64, 20)

images_nchw = torch.rand(8, 3, 16, 16)
images_nhwc = images_nchw.permute(0, 2, 3, 1)
assert images_nhwc.shape == (8, 16, 16, 3)
~~~

`transpose(1,2)` đổi chỗ hai trục; `permute` chỉ ra toàn bộ thứ tự mới. Cả hai thường trả về view có stride khác; tensor sau hoán vị có thể **không contiguous**.

~~~python
a = torch.arange(24).reshape(2, 3, 4)
b = a.transpose(1, 2)       # [2, 4, 3], không contiguous

flattened = b.reshape(2, 12)  # Hợp lệ; có thể cần sao chép
assert flattened.shape == (2, 12)

# Nếu thật sự cần dùng view trên dữ liệu liên tục:
flattened_view = b.contiguous().view(2, 12)
assert torch.equal(flattened, flattened_view)
~~~

Nhiều hàm PyTorch tự xử lý non-contiguous tensor, vì vậy chỉ gọi `contiguous()` khi có yêu cầu rõ ràng; việc chuyển sang contiguous có thể tạo bản sao lớn.

### 4.3. `stack` và `cat`: thêm trục hay nối trục có sẵn?

~~~python
image_a = torch.ones(3, 8, 8)   # [C, H, W]
image_b = torch.zeros(3, 8, 8)

batch = torch.stack([image_a, image_b], dim=0)
assert batch.shape == (2, 3, 8, 8)  # Thêm trục B mới

batch_a = torch.rand(2, 3, 8, 8)
batch_b = torch.rand(4, 3, 8, 8)
combined = torch.cat([batch_a, batch_b], dim=0)
assert combined.shape == (6, 3, 8, 8)  # Nối dọc trục B có sẵn
~~~

- `stack` yêu cầu các tensor đầu vào **cùng shape**, rồi tạo **một trục mới**.
- `cat` yêu cầu mọi trục **ngoại trừ trục nối** có kích thước giống nhau; trục nối có độ dài bằng tổng độ dài tương ứng.
- Nối các ảnh `[C,H,W]` bằng `cat(...,dim=0)` cho `[2C,H,W]`, tức là ghép **kênh**, không tạo batch. Nhầm lẫn này có thể khiến mạng chạy với cấu trúc đầu vào sai.

## 5. Vector hóa phép tính trên batch

Lợi ích của batch là thực hiện cùng một phép toán cho nhiều mẫu qua các phép tensor, tận dụng khả năng tính song song của CPU/GPU. Khi vector hóa, **phải giữ ranh giới giữa các mẫu** trừ khi phép toán chủ đích tổng hợp thông tin trên batch.

### 5.1. Phép tính theo từng mẫu, từng kênh và toàn batch

~~~python
x = torch.rand(4, 3, 8, 8)  # [B=4, C=3, H=8, W=8]

# Trung bình không gian cho mỗi mẫu và mỗi kênh:
per_image_channel = x.mean(dim=(2, 3))        # [4, 3]

# Trung bình tất cả pixel/kênh nhưng riêng từng mẫu:
per_image_scalar = x.mean(dim=(1, 2, 3))      # [4]

# Trung bình batch trên từng vị trí và từng kênh:
across_batch = x.mean(dim=0)                  # [3, 8, 8]

# Trung bình toàn bộ dữ liệu:
global_mean = x.mean()                        # scalar, shape []
~~~

Hai kết quả `per_image_scalar` và `global_mean` mang ý nghĩa rất khác nhau: một vector gồm bốn giá trị của bốn ảnh, một số duy nhất gộp cả batch. Trong mạng nơ-ron, nhầm `dim=0` với `dim=1` có thể trộn thông tin giữa các mẫu mà không gây lỗi chạy.

Khi muốn trừ đi trung bình **riêng của mỗi ảnh**, cần giữ các trục đã giảm để broadcast đúng:

~~~python
center = x.mean(dim=(1, 2, 3), keepdim=True)  # [B, 1, 1, 1]
x_centered = x - center                       # [B, C, H, W]
assert x_centered.shape == x.shape
~~~

Chú ý: chuẩn hóa từng ảnh như trên khác với chuẩn hóa cố định theo thống kê tập train, và có thể làm mất tín hiệu độ sáng tuyệt đối. Chọn cách nào là quyết định mô hình cần kiểm chứng trên dữ liệu phù hợp.

### 5.2. Loss theo batch: giữ reduction có chủ đích

~~~python
import torch.nn.functional as F

logits = torch.randn(4, 3, requires_grad=True)  # [B=4, K=3]
target = torch.tensor([0, 2, 1, 2])             # [B=4]

loss_each = F.cross_entropy(logits, target, reduction="none")
assert loss_each.shape == (4,)                   # Mỗi mẫu một loss

loss = loss_each.mean()                          # Scalar
loss.backward()                                  # Tính gradient cho logits
assert logits.grad.shape == (4, 3)
~~~

`reduction="mean"` (mặc định của nhiều hàm loss) thường tạo scalar để tối ưu. Nếu cần **trọng số riêng từng mẫu**, có thể lấy loss không reduce rồi nhân trọng số và chuẩn hóa theo quy tắc đã định:

~~~python
weights = torch.tensor([1., 1., 2., 2.])
weighted_mean = (loss_each.detach() * weights).sum() / weights.sum()
# detach chỉ dùng ở ví dụ quan sát giá trị; khi HUẤN LUYỆN,
# bỏ detach để gradient truyền qua loss_each:
trainable_weighted_mean = (loss_each * weights).sum() / weights.sum()
~~~

Ví dụ này giả định trọng số không âm và mẫu số khác 0. Với token/mẫu có mask, dùng số phần tử thực sự hợp lệ làm mẫu số; đừng trung bình luôn cả vị trí padding hoặc vô tình nhân đôi trọng số.

### 5.3. Chuỗi dài ngắn khác nhau: padding và mask

Ảnh trong một batch thường có thể được đưa về cùng kích thước; văn bản, âm thanh, chuỗi thời gian lại có độ dài khác nhau. Để tạo tensor dày đặc, ta có thể **padding** đến độ dài chung và tạo mask đánh dấu dữ liệu thật.

~~~python
import torch
from torch import nn

# ID=0 là padding; các ID khác biểu diễn token thật.
tokens = torch.tensor([
    [4, 5, 6, 0],
    [7, 8, 0, 0],
    [9, 0, 0, 0],
])                                               # [B=3, L=4]
mask = tokens != 0                              # [B, L], True ở token thật

embedding = nn.Embedding(
    num_embeddings=20, embedding_dim=6, padding_idx=0
)
features = embedding(tokens)                    # [B, L, D=6]

expanded_mask = mask.unsqueeze(-1)              # [B, L, 1]
masked_sum = (features * expanded_mask).sum(dim=1)  # [B, D]
lengths = mask.sum(dim=1).clamp_min(1).unsqueeze(-1)  # [B, 1]
mean_features = masked_sum / lengths            # [B, D]

assert mean_features.shape == (3, 6)
~~~

**Vì sao phải mask?** Nếu tính `features.mean(dim=1)`, vị trí padding bị đưa vào mẫu số như một token thật. Kể cả khi embedding của padding bằng 0, chuỗi có nhiều padding sẽ bị kéo giảm độ lớn biểu diễn. `mask.unsqueeze(-1)` đưa shape `[B,L]` thành `[B,L,1]` để nhân broadcast theo chiều embedding `D`. `clamp_min(1)` tránh chia cho 0 với chuỗi rỗng; cần quy định riêng cách hệ thống xử lý chuỗi hoàn toàn rỗng.

Trong Transformer, mask còn được dùng để ngăn attention nhìn vào vị trí padding hoặc vị trí tương lai (causal mask). **Padding mask** và **causal mask** giải quyết hai mục đích khác nhau; shape cần khớp với cách triển khai attention cụ thể.

### 5.4. Chuỗi thời gian và âm thanh

~~~python
series = torch.randn(5, 12, 7)  # [B=5, T=12, F=7]

last_step = series[:, -1, :]   # [B=5, F=7]
recent_4 = series[:, -4:, :]   # [B=5, T=4, F=7]
time_mean = series.mean(dim=1) # [B=5, F=7]
one_sensor = series[:, :, 2]  # [B=5, T=12]

# Ví dụ phổ âm thanh được lưu dưới dạng [B, F, T].
spectrogram = torch.rand(5, 80, 100)
freq_gain = torch.ones(80).view(1, 80, 1)
scaled = spectrogram * freq_gain
assert scaled.shape == (5, 80, 100)
~~~

Khi dự báo chuỗi thời gian, slicing phải tuân thủ **mốc thời điểm dự đoán**: không đưa các bước tương lai, nhãn tương lai hay thống kê chuẩn hóa được tính từ dữ liệu tương lai vào đầu vào. Với âm thanh, hãy xác định rõ trục tần số và trục thời gian của pipeline: `[B,F,T]` và `[B,T,F]` đều có thể gặp.

### 5.5. Batch đồ thị: khi `stack` không phải đáp án

Hai đồ thị có thể có số nút và số cạnh khác nhau, ví dụ đồ thị A có 3 nút, đồ thị B có 5 nút. Không thể `stack` trực tiếp đặc trưng nút có shape `[3,D]` và `[5,D]`. Một chiến lược phổ biến trong GNN là **ghép tất cả nút** thành `[8,D]`, lưu vector xác định nút thuộc đồ thị nào:

~~~python
nodes_a = torch.randn(3, 4)
nodes_b = torch.randn(5, 4)

all_nodes = torch.cat([nodes_a, nodes_b], dim=0)  # [8, D=4]
batch_ids = torch.tensor([0, 0, 0, 1, 1, 1, 1, 1])

assert all_nodes.shape == (8, 4)
assert batch_ids.shape == (8,)

# Tổng hợp đặc trưng nút theo đồ thị (sum pooling).
graph_sum = torch.zeros(2, 4)
graph_sum.index_add_(dim=0, index=batch_ids, source=all_nodes)
assert graph_sum.shape == (2, 4)
~~~

Đây chỉ là phép tổng hợp nút; GNN thực tế còn phải ghép và đánh lại chỉ số cạnh (edge index) theo offset của từng đồ thị, đồng thời tránh tạo cạnh nối nhầm hai đồ thị độc lập. Một số thư viện graph learning cung cấp cấu trúc batch chuyên dụng để xử lý điều này.

## 6. Broadcasting, indexing và gradient trong autograd

PyTorch autograd ghi lại các phép toán khả vi trên tensor có `requires_grad=True`. Broadcasting và nhiều phép chọn/đổi shape vẫn nằm trong đồ thị tính toán, nhưng chiều gradient trả về phải phù hợp với shape của tensor gốc.

### 6.1. Gradient qua broadcasting được cộng dồn trên các chiều mở rộng

Xét một vector trọng số `w` dùng chung cho hai mẫu:

\[
X =
\begin{bmatrix}
2 & 3 & 4\\
5 & 7 & 11
\end{bmatrix},\quad
w=[w_1,w_2,w_3],\quad
L=\sum_{b=1}^{2}\sum_{j=1}^{3}X_{bj}w_j.
\]

Vì mỗi `w_j` tác động lên cả hai hàng, ta có \(\partial L/\partial w_j=\sum_b X_{bj}\), tức gradient sẽ được **cộng theo batch**:

~~~python
X = torch.tensor([[2., 3., 4.],
                  [5., 7., 11.]])
w = torch.tensor([1., 2., 3.], requires_grad=True)

loss = (X * w).sum()         # X:[2,3], w:[3] -> broadcast thành [2,3]
loss.backward()

print(w.grad)                # tensor([7., 10., 15.])
assert torch.equal(w.grad, X.sum(dim=0))
~~~

**Hệ quả:** tensor broadcast có thể trông như có nhiều phần tử độc lập trên kết quả, nhưng thực ra các vị trí đó chia sẻ cùng tham số. Khi gọi `backward()`, autograd trả gradient theo shape gốc bằng cách tổng hợp phần đóng góp ở mọi vị trí sử dụng tham số đó.

Nếu thay `loss.sum()` bằng `loss.mean()` trên sáu phần tử, gradient sẽ được chia cho 6. Vì thế, **quy tắc reduction ảnh hưởng trực tiếp đến độ lớn gradient** và nên được ghi rõ khi so sánh thí nghiệm tối ưu.

### 6.2. Gradient qua indexing và slicing

~~~python
z = torch.tensor([1., 2., 3., 4.], requires_grad=True)
picked = z[[1, 1, 3]]    # chọn z[1] hai lần và z[3] một lần
result = picked.sum()
result.backward()

print(z.grad)             # tensor([0., 2., 0., 1.])
~~~

Autograd đưa gradient về các vị trí tương ứng trong tensor gốc; khi cùng vị trí xuất hiện nhiều lần, đóng góp gradient được cộng. Slicing, `gather`, `reshape`, `transpose`, `sum`, `mean` và các phép toán khả vi thường cho phép gradient truyền về đầu vào thích hợp. **Index tensor nguyên hoặc Boolean mask không có gradient theo chính chỉ số/mask**: việc chọn vị trí là thao tác rời rạc.

Không nên lạm dụng `detach()`, `.item()` hoặc chuyển tensor sang NumPy giữa đường tính loss vì chúng có thể cắt đường truyền gradient. `.item()` phù hợp để ghi log giá trị scalar, nhưng kết quả trả về là số Python và không thể backpropagate.

### 6.3. In-place, view và đồ thị gradient

Slicing cơ bản chia sẻ bộ nhớ nên một phép ghi in-place lên view có thể thay đổi tensor gốc; `expand` có thể tạo các địa chỉ logic chung một vùng nhớ. Khi một tensor đã được dùng để tính gradient, PyTorch có thể cấm hoặc báo lỗi nếu giá trị cần cho `backward()` bị sửa in-place. Không nên “lách lỗi” bằng thay đổi dữ liệu qua các đường phụ.

~~~python
base = torch.tensor([1., 2., 3.], requires_grad=True)
safe_input = base.clone()
safe_output = safe_input * 2
loss = safe_output.sum()
loss.backward()
assert torch.equal(base.grad, torch.tensor([2., 2., 2.]))
~~~

`clone()` tạo bản sao nhưng **vẫn duy trì** đường gradient tới tensor nguồn nếu nguồn yêu cầu gradient; `detach()` tạo tensor tách khỏi đồ thị. Hai thao tác này phục vụ mục đích khác nhau. Cách an toàn khi mới học là ưu tiên phép toán tạo tensor mới và chỉ tối ưu in-place khi đã hiểu rõ dữ liệu, view, phiên bản tensor và hành vi autograd.

## 7. Hiệu năng và bộ nhớ khi vector hóa

Vector hóa thường giúp giảm overhead của vòng lặp Python và tận dụng tăng tốc phần cứng, nhưng **không phải mọi biểu thức không có vòng lặp đều rẻ**.

### 7.1. Broadcasting có thể tạo tensor trung gian khổng lồ

~~~python
left = torch.randn(100, 1, 64)    # [N=100, 1, D=64]
right = torch.randn(1, 200, 64)   # [1, M=200, D=64]
pairwise = left - right           # [N=100, M=200, D=64]
assert pairwise.shape == (100, 200, 64)
~~~

Trên ví dụ nhỏ, `pairwise` chỉ có 1,28 triệu phần tử. Nhưng nếu `N=M=10_000` và `D=128`, tensor trung gian có **12,8 tỷ phần tử**, tương đương khoảng **51,2 GB chỉ cho dữ liệu float32** (chưa tính gradient, bộ đệm và tensor khác). Tránh tạo trực tiếp các cặp tổ hợp quá lớn; cân nhắc tính theo khối (chunk), nhân ma trận hoặc kernel tối ưu phù hợp.

### 7.2. Tối ưu theo đúng trục và đúng chi phí

Một số quy tắc thực hành:

- Dùng `matmul`/toán tử tensor sẵn có cho các phép tuyến tính hoặc giảm chiều thông dụng thay vì vòng lặp Python theo từng mẫu.
- Giữ trục batch được xác định rõ; dùng `dim`/`keepdim` thay vì dựa vào mặc định của `sum` hay `mean`.
- Chỉ dùng `repeat` khi thực sự cần sao chép; `expand`/broadcast thường nhẹ hơn đối với các chiều kích thước 1.
- Theo dõi dtype: `float64` chiếm gấp đôi bộ nhớ `float32` cho cùng số phần tử; mixed precision có thể tăng tốc nhưng cần kiểm soát độ ổn định số học.
- Kiểm tra device/dtype trước phép tính; tensor trên CPU và GPU không tự cộng với nhau theo ý muốn. Đưa các hằng số mới tạo về device/dtype phù hợp khi cần.
- Đo thời gian và bộ nhớ trên **batch size, shape và phần cứng thực tế**; hiệu năng của tensor nhỏ có thể khác hoàn toàn dữ liệu triển khai.

Khi benchmark GPU, cần đồng bộ hóa thiết bị đúng cách để đo thời gian thực thi vì các lệnh GPU có thể chạy bất đồng bộ. Bài này tập trung vào tính đúng shape và ý nghĩa phép toán; tối ưu hiệu năng nên dựa vào phép đo sau khi đã xác nhận kết quả.

## 8. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `RuntimeError: size ... must match ...` khi cộng/trừ | Hai chiều từ phải sang trái không tương thích | In `.shape`, viết hai shape căn từ phải sang trái, chèn `unsqueeze` đúng trục |
| Phép toán chạy nhưng kết quả sai | Broadcast trùng kích thước ngẫu nhiên theo **trục sai** | Đặt tên trục `B,C,H,W`/`B,T,F`, dùng shape giả có kích thước phân biệt |
| `mat1 and mat2 shapes cannot be multiplied` | Kích thước đặc trưng không phù hợp tầng tuyến tính | Kiểm tra `flatten(start_dim=1)` và số chiều `in_features` |
| `view size is not compatible...` | Tensor sau `transpose`/`permute` không contiguous | Dùng `reshape` hoặc `contiguous().view` khi cần |
| Batch size 1 làm mô hình báo shape sai | `squeeze()` xóa nhầm trục B | Chỉ định `squeeze(dim)` hoặc giữ batch bằng slicing |
| Mask tạo vector 1D ngoài dự kiến | `x[boolean_mask]` chọn phần tử đúng và dồn chúng | Dùng `masked_fill`, phép nhân mask có broadcast hoặc lưu chiều bằng `unsqueeze` |
| Loss và metric sai khi chuỗi có padding | Tính trung bình cả vị trí padding | Giữ mask `[B,L]`, mở rộng theo trục D, chia cho số vị trí hợp lệ |
| Autograd báo lỗi về sửa tensor in-place | Ghi đè tensor/view cần cho `backward()` | Tránh in-place, tạo tensor mới hoặc `clone()` khi đúng mục đích |
| Không đủ bộ nhớ dù dùng `expand` | Phép toán phía sau vẫn tạo tensor kết quả lớn | Ước lượng số phần tử đầu ra, dùng chunk hoặc thuật toán thay thế |
| Dữ liệu theo batch bị trộn nhầm | Giảm theo `dim=0` hoặc ghép `cat` sai trục | Đối chiếu từng trục với định nghĩa và kiểm tra shape đầu ra |

Bạn có thể tạo hàm kiểm tra shape đơn giản trong khâu phát triển:

~~~python
def check_image_batch(x, expected_channels=3):
    assert isinstance(x, torch.Tensor), "Đầu vào phải là torch.Tensor"
    assert x.ndim == 4, f"Cần [B,C,H,W], nhận {tuple(x.shape)}"
    assert x.shape[1] == expected_channels, (
        f"Cần C={expected_channels}, nhận C={x.shape[1]}"
    )
    assert x.shape[0] > 0, "Batch rỗng"
    return x

check_image_batch(torch.zeros(2, 3, 8, 8))
~~~

Kiểm tra shape là một phần của kiểm thử, nhưng **không đủ bảo đảm đúng ngữ nghĩa**: `[B,T,F]` và `[B,F,T]` có thể giống nhau về kích thước nếu `T=F`. Khi cần, hãy kiểm tra cả nội dung mẫu chuẩn và những trường hợp bất thường.

## 9. Bài tập thực hành tự kiểm tra

Các bài dưới đây độc lập với nhau. Hãy dự đoán shape/giá trị trước khi chạy PyTorch. Không cần bộ dữ liệu bên ngoài.

### Bài 1 — Broadcasting theo kênh ảnh

Cho `images` có shape `[6,3,8,8]` và `bias` có shape `[3]`. Hãy viết một biểu thức đưa bias vào đúng trục kênh để cộng vào tất cả ảnh và mọi vị trí, đồng thời giữ shape đầu ra. Giải thích vì sao `images + bias` không phù hợp.

### Bài 2 — Slicing theo nhiều trục

Với `x = torch.arange(24).reshape(2,3,4)`, dự đoán:

1. Shape của `x[:, 1:, ::2]`.
2. Giá trị của `x[1,2,1]`.
3. Shape khác nhau thế nào giữa `x[0]` và `x[0:1]`?

### Bài 3 — Chỉ số lớp theo từng mẫu

Cho `scores = torch.tensor([[1.,2.,3.],[4.,5.,6.]])` và `labels = torch.tensor([2,0])`. Dùng **một phép advanced indexing** để lấy vector `[3.,4.]`. Vì sao `scores[:, labels]` không đúng mục đích?

### Bài 4 — Trung bình chuỗi có padding

Cho tensor `features` shape `[2,3,2]`:

~~~python
features = torch.tensor([
    [[1., 2.], [3., 4.], [0., 0.]],
    [[5., 6.], [0., 0.], [0., 0.]]
])
mask = torch.tensor([
    [True, True, False],
    [True, False, False]
])
~~~

Hãy tính embedding trung bình cho từng mẫu, **không tính padding**, và xác định shape, giá trị đầu ra.

### Bài 5 — Gradient qua broadcast

Cho:

~~~python
X = torch.tensor([[1., 3.], [2., 4.]])
w = torch.tensor([0.5, 2.0], requires_grad=True)
loss = (X * w).sum()
~~~

Dự đoán `w.grad` sau `loss.backward()`. Nếu đổi `sum()` thành `mean()`, gradient sẽ thay đổi thế nào?

### Gợi ý lời giải và tự đối chiếu

**Bài 1.**

~~~python
images = torch.zeros(6, 3, 8, 8)
bias = torch.tensor([0.1, 0.2, 0.3])
out = images + bias[None, :, None, None]  # bias: [1,3,1,1]
assert out.shape == images.shape
~~~

`images + bias` so trục cuối W=8 với 3 nên lỗi. Thậm chí nếu W=3, cách này sẽ cộng theo chiều rộng thay vì theo kênh.

**Bài 2.** `x[:,1:,::2]` có shape `[2,2,2]`; `x[1,2,1] = 21`; `x[0]` có shape `[3,4]` còn `x[0:1]` có shape `[1,3,4]`.

**Bài 3.**

~~~python
scores = torch.tensor([[1., 2., 3.], [4., 5., 6.]])
labels = torch.tensor([2, 0])
selected = scores[torch.arange(scores.shape[0]), labels]
assert selected.tolist() == [3., 4.]
~~~

`scores[:,labels]` chọn cột 2 và cột 0 **cho cả hai hàng**, tạo tensor `[2,2]`, không phải một score riêng của mỗi hàng.

**Bài 4.**

~~~python
valid = mask.unsqueeze(-1)               # [2,3,1]
summed = (features * valid).sum(dim=1)   # [2,2]
count = mask.sum(dim=1, keepdim=True)    # [2,1]
pooled = summed / count.clamp_min(1)
print(pooled.tolist())                  # [[2.0, 3.0], [5.0, 6.0]]
~~~

Đầu ra có shape `[2,2]`; trung bình mẫu đầu là `[(1+3)/2,(2+4)/2]=[2,3]`, mẫu thứ hai chỉ có một token thật nên vẫn là `[5,6]`.

**Bài 5.** Với `sum()`, gradient của `w` là tổng các giá trị theo từng cột `X`, tức `[1+2,3+4]=[3,7]`. Với `mean()` trên bốn tích, gradient là `[3/4,7/4]=[0.75,1.75]`.

~~~python
X = torch.tensor([[1., 3.], [2., 4.]])
w = torch.tensor([0.5, 2.0], requires_grad=True)
loss = (X * w).sum()
loss.backward()
assert torch.allclose(w.grad, torch.tensor([3., 7.]))
~~~

## 10. Quy trình thao tác tensor an toàn trong một thí nghiệm học sâu

Trước khi ghép phép tính mới vào CNN, Transformer, RNN hay GNN, hãy ghi rõ các trục, biến đổi và điều kiện về gradient:

1. **Đặt tên trục:** chẳng hạn `[B,C,H,W]`, `[B,L,D]` hoặc `[N_total,D]`; xác định trục mẫu, trục đặc trưng và trục thời gian.
2. **Dự đoán shape đầu ra** của từng phép tính; với broadcasting, so khớp các trục từ phải sang trái và xác nhận cùng ý nghĩa.
3. **Chọn phép thao tác đúng:** slice để lấy khoảng, advanced indexing để chọn các chỉ số, `stack` để tạo trục mới, `cat` để nối trục có sẵn, `reshape`/`permute` để đổi bố cục.
4. **Xác định trục được reduce:** `sum`/`mean` trên thời gian, đặc trưng hay batch; dùng `keepdim=True` nếu cần broadcast ngược trở lại.
5. **Kiểm tra batch biến thiên:** B=1, chuỗi có padding, mẫu rỗng, số nút đồ thị khác nhau, nhãn lớp hiếm và kích thước biên.
6. **Giữ đường gradient hợp lệ:** tránh sửa in-place tùy tiện, hiểu gradient được cộng trên chiều broadcast và lưu ý chỉ số nguyên/mask không nhận gradient.
7. **Xem xét chi phí:** tính số phần tử của tensor trung gian, kiểm tra dtype/device và đo trên phần cứng, batch size mục tiêu.

**Ghi nhớ:** thao tác tensor đúng không chỉ là làm cho PyTorch hết báo lỗi. Bạn cần hiểu mỗi trục đại diện cho dữ liệu nào, phép tính có vô tình trộn mẫu hay không, gradient sẽ đi về đâu và lượng bộ nhớ đầu ra có phù hợp không. Nền tảng này giúp thiết kế, huấn luyện và đánh giá mạng nơ-ron một cách có kiểm soát trên nhiều loại dữ liệu và kiến trúc.
