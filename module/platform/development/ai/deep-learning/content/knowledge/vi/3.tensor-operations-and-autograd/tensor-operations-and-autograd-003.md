# Reshape, transpose, view và các lỗi về tính liên tục bộ nhớ

> **Chương:** Tensor và autograd  
> **Mô-đun:** AI_DEEP_LEARNING

Khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, chúng ta liên tục thay đổi hình dạng tensor: ghép batch, tách các head của attention, chuyển trục kênh ảnh, hoặc làm phẳng đầu ra trước khi tính loss. Cùng một kích thước đầu ra, các thao tác **`reshape`**, **`view`** và **`transpose`** có thể cho dữ liệu khác nhau, yêu cầu bộ nhớ khác nhau và dẫn đến lỗi lúc chạy.

Bài học sử dụng **PyTorch**, chủ yếu trên tensor đặc có bố cục strided thông thường. Mục tiêu là hiểu cả **giá trị logic**, **shape**, **stride**, **chia sẻ bộ nhớ** và **luồng gradient**, để chọn thao tác đúng thay vì thử ngẫu nhiên đến khi code hết lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thay đổi hình dạng với hoán vị trục và giải thích tại sao chúng không tương đương.
2. Đọc `shape`, `stride()`, `storage_offset()`, `is_contiguous()` và giải thích được cách định vị phần tử.
3. Xác định khi nào `view()` có thể hoạt động, khi nào `reshape()` có thể cần bản sao, và khi nào nên dùng `contiguous()`.
4. Sửa lỗi sau `transpose()`, `permute()`, slicing và `expand()` mà vẫn bảo đảm thứ tự dữ liệu.
5. Giải thích việc sao chép bộ nhớ tác động thế nào đến hiệu năng, aliasing và autograd.

## 1. Phân biệt shape với thứ tự phần tử

Một tensor có:

- **Shape:** kích thước mỗi chiều, ví dụ `(2, 3)`; số phần tử là tích các kích thước.
- **Thứ tự trục:** mỗi chiều mang một ý nghĩa như batch, thời gian, channel, height, width hoặc attention head.
- **Giá trị logic:** giá trị khi truy cập tensor tại một bộ chỉ số, chẳng hạn `x[1, 2]`.
- **Bố cục bộ nhớ:** cách các giá trị logic được ánh xạ tới vùng lưu trữ; có thể khác dù hai tensor có cùng shape.

Xét ví dụ:

```python
import torch

x = torch.arange(6).reshape(2, 3)
print(x)
# tensor([[0, 1, 2],
#         [3, 4, 5]])

print(x.shape)   # torch.Size([2, 3])
print(x.numel()) # 6
```

Hai cách tạo tensor có shape `(3, 2)`:

```python
a = x.reshape(3, 2)
b = x.transpose(0, 1)

print(a)
# tensor([[0, 1],
#         [2, 3],
#         [4, 5]])

print(b)
# tensor([[0, 3],
#         [1, 4],
#         [2, 5]])
```

Cả hai có shape `(3, 2)` nhưng:

- `reshape(3, 2)` tái diễn giải **chuỗi phần tử theo thứ tự logic hiện tại** vào hình dạng mới.
- `transpose(0, 1)` **hoán đổi ý nghĩa và vị trí của hai trục**: phần tử `b[j, i] == x[i, j]`.

Đây là khác biệt căn bản. Nếu cần biến dữ liệu ảnh từ `(N, C, H, W)` sang `(N, H, W, C)`, dùng `permute`, **không** dùng `reshape` chỉ để làm cho shape trông khớp.

## 2. Storage, stride và tính liên tục

### 2.1. Stride cho biết cách đi từ phần tử này sang phần tử khác

Với tensor đặc có bố cục strided, PyTorch mô tả cách truy cập phần tử bằng:

- **Storage:** vùng lưu trữ chứa các phần tử.
- **Storage offset:** vị trí phần tử logic đầu tiên tính từ đầu storage (đơn vị: phần tử).
- **Stride của từng trục:** số vị trí cần dịch trong storage khi chỉ số của trục đó tăng 1.

Với một tensor hai chiều `x`, vị trí tính theo phần tử trong storage được mô tả bởi:

$$
\operatorname{offset}(x[i,j])
= \operatorname{storage\_offset}(x)
+ i \cdot \operatorname{stride}_0
+ j \cdot \operatorname{stride}_1.
$$

Ví dụ:

```python
x = torch.arange(12).reshape(3, 4)
print(x.shape)          # torch.Size([3, 4])
print(x.stride())       # (4, 1)
print(x.storage_offset())  # 0
print(x.is_contiguous())   # True
```

Trong cách lưu row-major thông thường, để đi sang **cột kế tiếp** chỉ cần bước 1 phần tử; để đi xuống **hàng kế tiếp** cần bước 4 phần tử. Do đó `x[2, 1]` ứng với vị trí `2*4 + 1 = 9` trong storage.

### 2.2. Transpose thay stride mà thường không sao chép dữ liệu

```python
t = x.transpose(0, 1)
print(t.shape)           # torch.Size([4, 3])
print(t.stride())        # (1, 4)
print(t.storage_offset())  # 0
print(t.is_contiguous())   # False
```

Tensor `t` đọc các phần tử theo trục đã đổi. Với tensor đặc strided, `transpose` tạo một **view chia sẻ vùng lưu trữ** với `x`, thường không sao chép dữ liệu ngay lúc chuyển trục.

| Tensor | Shape | Stride | Contiguous theo dạng mặc định? |
| --- | --- | --- | --- |
| `x` | `(3, 4)` | `(4, 1)` | Có |
| `x.transpose(0, 1)` | `(4, 3)` | `(1, 4)` | Không |
| `x.transpose(0, 1).contiguous()` | `(4, 3)` | `(3, 1)` | Có |

**Contiguous** trong bố cục mặc định nghĩa là các phần tử theo thứ tự logic được tổ chức phù hợp với kiểu lưu trữ row-major không có khoảng trống giữa các phần tử cần duyệt. Một tensor không contiguous vẫn hoàn toàn có thể truy cập và tính toán được; nó chỉ có bố cục khác.

**Lưu ý về kích thước bằng 1:** stride của các chiều có size 1 có thể không ảnh hưởng đến tính liên tục; không nên tự kết luận `is_contiguous()` bằng cách so sánh stride với một mẫu duy nhất. Hãy dùng API kiểm tra.

### 2.3. View là cách nhìn khác trên cùng vùng lưu trữ

Một **view** không sở hữu bản sao giá trị độc lập: hai tensor có thể dùng chung storage với shape và stride khác nhau. Điều này tiết kiệm bộ nhớ nhưng làm cho việc ghi dữ liệu trở nên quan trọng.

```python
x = torch.arange(6).reshape(2, 3)
t = x.transpose(0, 1)

t[0, 1] = 99
print(x[1, 0].item())  # 99: sửa t cũng sửa dữ liệu của x

c = t.contiguous()
c[0, 1] = 77
print(x[1, 0].item())  # 99: c có vùng lưu trữ riêng ở ví dụ này
```

Trong ví dụ trên `t` không contiguous, nên `contiguous()` phải tạo bản sao có bố cục mới. Nếu đầu vào **đã** contiguous theo memory format yêu cầu, `contiguous()` có thể trả lại chính tensor đó, không tạo bản sao.

Đừng dùng `data_ptr()` làm phép kiểm tra tổng quát duy nhất về chia sẻ storage: view có `storage_offset` khác 0 có thể có con trỏ phần tử đầu tiên khác nhau dù chung storage. Trong code ứng dụng, hãy dựa vào hợp đồng API hơn là các thuộc tính nội bộ như `_base`.

## 3. `view()`, `reshape()`, `transpose()` và `permute()`

### 3.1. Bảng so sánh

| API | Mục đích | Thứ tự giá trị logic | Chia sẻ storage / sao chép | Điểm dễ lỗi |
| --- | --- | --- | --- | --- |
| `x.view(new_shape)` | Đổi shape bằng view nếu stride cho phép | Giữ thứ tự duyệt logic | **Bắt buộc chia sẻ storage**, nếu không biểu diễn được sẽ báo lỗi | Gọi sau transpose, permute hoặc slicing không tương thích |
| `x.reshape(new_shape)` | Đổi shape | Giữ thứ tự duyệt logic | **Có thể trả view hoặc bản sao** | Giả định luôn rẻ hoặc luôn chung storage |
| `x.transpose(dim0, dim1)` | Đổi chỗ hai trục | Thay ánh xạ chỉ số theo hai trục | View với tensor đặc strided thông thường | Nhầm với reshape |
| `x.permute(*dims)` | Sắp xếp lại nhiều trục | Thay ánh xạ chỉ số theo thứ tự trục | View với tensor đặc strided thông thường | Sai thứ tự chiều batch, channel, sequence, head |
| `x.contiguous()` | Bố trí lại theo thứ tự bộ nhớ contiguous | Giữ nguyên giá trị và shape logic | Sao chép **nếu cần**, còn lại dùng lại tensor | Dùng tràn lan gây copy tốn kém |
| `torch.flatten(x, ...)` | Gộp một dải chiều | Giữ thứ tự duyệt logic | Có thể view hoặc copy | Cho rằng mọi flatten là miễn phí |

Lưu ý: `view` trong bảng là **`view(shape)`**, không phải dạng overload `view(dtype)` dùng để diễn giải kiểu dữ liệu.

### 3.2. `view()` không chỉ kiểm tra số lượng phần tử

Quy tắc về tổng số phần tử:

$$
\prod_i \text{old\_shape}[i] = \prod_j \text{new\_shape}[j].
$$

Đây là **điều kiện cần**, không đủ cho `view`. Shape mới còn phải biểu diễn được bằng stride của vùng lưu trữ hiện tại mà không sắp xếp lại dữ liệu.

```python
x = torch.arange(12).reshape(3, 4)  # contiguous
a = x.view(2, 6)                     # Hợp lệ, không copy
b = x.view(-1)                       # (12,); -1 được suy ra

print(a.shape, b.shape)
# torch.Size([2, 6]) torch.Size([12])

# x.view(5, 3)  # RuntimeError: số phần tử không khớp (12 != 15)
```

Với tensor contiguous thông thường, nhiều cách gộp/tách chiều có cùng số phần tử sẽ tạo được view. Với tensor không contiguous, **một số `view` vẫn hợp lệ** nếu stride tương thích; không nên kết luận mọi tensor không contiguous đều cấm `view`.

### 3.3. Lỗi thường gặp: `view` sau `transpose`

```python
x = torch.arange(12).reshape(3, 4)
t = x.transpose(0, 1)

# t.view(-1)
# RuntimeError: view size is not compatible with input tensor's
# size and stride ... Use .reshape(...) instead.

r = t.reshape(-1)
print(r.tolist())
# [0, 4, 8, 1, 5, 9, 2, 6, 10, 3, 7, 11]
```

Với `t` ở ví dụ này, `view(-1)` không thể ghép các chiều bằng stride hiện tại. `reshape(-1)` vẫn cho dữ liệu theo thứ tự logic cần thiết, **và trường hợp cụ thể này phải thực hiện copy**.

Có hai cách sửa, tùy chủ đích:

```python
# Cách 1: ngắn, cho phép PyTorch quyết định view hay copy.
flat1 = t.reshape(-1)

# Cách 2: chủ động chuyển về contiguous rồi tạo view.
flat2 = t.contiguous().view(-1)

assert torch.equal(flat1, flat2)
```

Hai cách đều giữ đúng **thứ tự logic của tensor đã transpose**. Nếu chỉ cần một phép toán PyTorch hỗ trợ tensor strided và không cần đổi shape, **không cần** thêm `contiguous()`.

### 3.4. Khi nào `reshape` trả view, khi nào trả copy?

`reshape` ưu tiên biểu diễn shape mới bằng view nếu khả thi; nếu không, nó tạo bản sao với bố cục thích hợp. **Mã nguồn phụ thuộc vào việc `reshape` có copy hay không là mã dễ lỗi**, bởi kết quả có thể khác khi shape/stride đầu vào đổi.

```python
x = torch.arange(12).reshape(3, 4)

same_storage = x.reshape(2, 6)  # Trường hợp này có thể là view
t = x.transpose(0, 1)
copied = t.reshape(-1)          # Trường hợp này cần copy

print(same_storage.shape)  # torch.Size([2, 6])
print(copied.shape)        # torch.Size([12])
```

Nếu bạn **cần chắc chắn thao tác không sao chép và chia sẻ storage**, sử dụng `view` trên shape/stride tương thích. Nếu bạn **cần chắc chắn bố cục contiguous**, gọi `contiguous()` ở nơi thật sự cần. Nếu bạn chỉ cần shape logic đúng, `reshape` thường dễ dùng hơn.

## 4. Các tình huống làm tensor không contiguous

### 4.1. Đổi trục bằng transpose/permute

```python
images = torch.randn(2, 3, 4, 5)  # (N, C, H, W)
nhwc = images.permute(0, 2, 3, 1)  # (N, H, W, C)

print(nhwc.shape)            # torch.Size([2, 4, 5, 3])
print(nhwc.is_contiguous())  # False trong ví dụ này
```

`permute` thay đổi ánh xạ chỉ số của các trục. Nếu thay bằng:

```python
wrong = images.reshape(2, 4, 5, 3)
```

`wrong` có **shape đúng nhưng giá trị ở các vị trí sai theo ý nghĩa channel**. Đây là lỗi nguy hiểm vì chương trình có thể chạy bình thường, trong khi đầu vào cho mô hình đã bị tráo thứ tự.

### 4.2. Slicing có bước nhảy

```python
x = torch.arange(20).view(4, 5)
s = x[:, ::2]  # Giữ các cột 0, 2, 4

print(s.shape)            # torch.Size([4, 3])
print(s.stride())         # (5, 2)
print(s.is_contiguous())  # False

# s.view(-1)  # Không ghép chiều được trong ví dụ này
flat = s.reshape(-1)
print(flat.tolist())
# [0, 2, 4, 5, 7, 9, 10, 12, 14, 15, 17, 19]
```

Slicing cơ bản thường tạo view có stride/offset mới. Các thao tác chỉ số nâng cao có thể tạo bản sao; đừng suy rộng quy tắc từ slicing thông thường sang mọi loại indexing.

### 4.3. Broadcasting qua `expand` và stride bằng 0

```python
x = torch.tensor([[1.0, 2.0, 3.0]])  # (1, 3)
e = x.expand(4, 3)                  # (4, 3)

print(e.stride())  # (0, 1)
print(e)
# tensor([[1., 2., 3.],
#         [1., 2., 3.],
#         [1., 2., 3.],
#         [1., 2., 3.]])
```

Stride 0 ở chiều hàng có nghĩa là **bốn hàng logic cùng trỏ đến một hàng storage**. `expand` tiết kiệm bộ nhớ, nhưng không tạo bốn bản sao độc lập. Tránh thao tác ghi in-place lên tensor expanded có phần tử chồng lấp; nếu cần các hàng có vùng lưu trữ độc lập, dùng `clone()` hoặc cách sao chép phù hợp.

### 4.4. Memory format `channels_last` là trường hợp riêng

PyTorch có memory format dành cho một số tác vụ ảnh 4D. Một tensor vẫn có **shape logic NCHW**, nhưng cách sắp xếp trong bộ nhớ có thể tối ưu theo channels-last:

```python
x = torch.randn(2, 3, 4, 5)  # Shape logic (N, C, H, W)
y = x.contiguous(memory_format=torch.channels_last)

print(y.shape)  # torch.Size([2, 3, 4, 5]) - shape không đổi
print(y.is_contiguous())  # False trong ví dụ kích thước này
print(y.is_contiguous(memory_format=torch.channels_last))  # True
```

**Đừng nhầm** `channels_last` với chuyển shape NCHW → NHWC bằng `permute`. Memory format nói về **bố cục lưu trữ**, còn `permute` nói về **thứ tự trục logic**. `is_contiguous()` mặc định và `is_contiguous(memory_format=...)` có thể trả kết quả khác nhau.

## 5. Tính đúng, chia sẻ bộ nhớ và autograd

### 5.1. Biến đổi shape vẫn có thể truyền gradient

Trong hệ thống autograd, các thao tác có gradient hợp lệ như `view`, `reshape`, `transpose` và `contiguous` (kể cả khi phát sinh bản sao) vẫn nằm trong đồ thị tính toán. Bản sao dữ liệu **không đồng nghĩa ngắt gradient**.

```python
import torch

base = torch.arange(6, dtype=torch.float32, requires_grad=True)
x = base.view(2, 3)
t = x.transpose(0, 1)    # (3, 2); view không contiguous
z = t.reshape(-1)        # Ở đây cần copy, nhưng có autograd

loss = z.square().sum()
loss.backward()

print(base.grad)
# tensor([0., 2., 4., 6., 8., 10.])
```

Vì `loss = \sum_i base_i^2` nên đạo hàm theo mỗi phần tử là `2 base_i`. Các thao tác đổi cách nhìn giữ nguyên mối liên hệ này.

**Lưu ý về leaf tensor:** trong ví dụ trên, `base` là leaf tensor có `requires_grad=True`, còn `x` là view không phải leaf. Vì vậy cần đọc `base.grad` sau `backward()`. Với tensor trung gian không phải leaf, `.grad` thường không được lưu tự động nếu không gọi `retain_grad()`.

### 5.2. In-place trên view có thể phá autograd

```python
base = torch.ones(2, 3, requires_grad=True)
t = base.transpose(0, 1)

# t.add_(1)  # Có thể RuntimeError: view của leaf đòi hỏi grad
```

Ngay cả với trường hợp không báo lỗi lập tức, việc sửa in-place một tensor mà phép tính backward cần dùng lại có thể khiến autograd phát hiện **version mismatch** hoặc cho logic không mong muốn. Vì vậy:

- Không dùng `.data` để vượt cơ chế theo dõi autograd.
- Tránh in-place tùy tiện trên tensor dùng chung storage.
- Dùng phép toán out-of-place, chẳng hạn `t = t + 1`, nếu cần bảo toàn đồ thị.
- Khi thật sự cần một bản sao độc lập trước khi chỉnh sửa, cân nhắc `clone()`; `clone()` vẫn có gradient. `detach()` mới cắt quan hệ autograd với nguồn.

`contiguous()` không thay thế một cách chắc chắn cho `clone()`: nếu đầu vào đã contiguous, kết quả có thể vẫn chia sẻ storage.

### 5.3. Phân biệt `clone`, `detach`, `contiguous`

| Thao tác | Bản sao mới chắc chắn? | Còn liên hệ gradient với nguồn? | Ý nghĩa chính |
| --- | --- | --- | --- |
| `x.clone()` | Có | Có, nếu nguồn tham gia autograd | Tạo vùng lưu trữ độc lập |
| `x.detach()` | Không; thường chia sẻ storage | Không | Ngắt đường gradient |
| `x.contiguous()` | Chỉ khi cần thay bố cục | Có, nếu nguồn tham gia autograd | Đảm bảo bố cục bộ nhớ yêu cầu |
| `x.reshape(...)` | Phụ thuộc stride/shape | Có, nếu phép toán hỗ trợ grad | Đổi shape |

Không dùng `detach` để “sửa” lỗi không contiguous: thao tác này giải quyết một vấn đề hoàn toàn khác và có thể làm mất gradient cần thiết cho huấn luyện.

## 6. Ví dụ trong mô hình học sâu

### 6.1. Làm phẳng feature map trước tầng tuyến tính

Giả sử feature map có kích thước `(B, C, H, W)`. Để đưa từng mẫu qua tầng `Linear`, thường gộp các chiều từ `C` trở đi:

```python
import torch
import torch.nn as nn

features = torch.randn(8, 16, 7, 7)  # (B, C, H, W)
flat = torch.flatten(features, start_dim=1)  # (8, 784)
head = nn.Linear(16 * 7 * 7, 10)
logits = head(flat)                       # (8, 10)
```

`torch.flatten` biểu đạt rõ ý định và có thể view hoặc copy tùy bố cục đầu vào. Nếu trước đó có `permute` hoặc slicing, hãy kiểm tra xem chi phí copy có đáng kể không. Không dùng `view(B, -1)` một cách máy móc khi tensor đầu vào có thể không tương thích stride.

### 6.2. Tách head cho attention

Cho tensor đầu vào sau phép chiếu `q` có shape `(B, L, H\cdot D)`, với `B` là batch, `L` là độ dài chuỗi, `H` số head và `D` chiều mỗi head.

```python
B, L, H, D = 2, 5, 4, 8
q = torch.randn(B, L, H * D)

q = q.reshape(B, L, H, D)  # (2, 5, 4, 8)
q = q.transpose(1, 2)     # (2, 4, 5, 8) = (B, H, L, D)

print(q.shape)            # torch.Size([2, 4, 5, 8])
print(q.is_contiguous())  # False trong ví dụ này

# Nếu API tiếp theo đòi tensor contiguous hoặc view gộp head:
q_flat = q.contiguous().view(B * H, L, D)
print(q_flat.shape)       # torch.Size([8, 5, 8])
```

Đổi `reshape(B, L, H, D)` thành `reshape(B, H, L, D)` **không thay thế** `transpose(1, 2)`: việc đó cho shape mong muốn nhưng đặt phần tử vào sai head hoặc sai vị trí chuỗi.

### 6.3. Ảnh, âm thanh, chuỗi thời gian và đồ thị

| Miền | Shape thường gặp | Vì sao cần đổi trục/shape | Rủi ro |
| --- | --- | --- | --- |
| Ảnh | `(B,C,H,W)`, `(B,H,W,C)` | Tương thích API hoặc tính toán theo channel | `reshape` nhầm với `permute` |
| Âm thanh | `(B,C,T)`, `(B,T,C)` | Chuyển từ convolution sang mô hình chuỗi | Lẫn thời gian và kênh |
| Văn bản | `(B,L,D)`, `(B,H,L,D_h)` | Chia attention head, gộp chiều để tính attention | Sai thứ tự token hoặc head |
| Chuỗi thời gian | `(B,T,F)`, `(B,F,T)` | Đổi giữa mô hình tuần tự và convolution 1D | Thay ý nghĩa trục đặc trưng |
| Đồ thị | `(N,F)`, `(B,N,F)` với batch có padding | Ghép/tách dữ liệu đỉnh cho xử lý theo batch | Gộp nhầm đỉnh thuộc các đồ thị khác nhau |

Trong mọi trường hợp, **ghi rõ ý nghĩa từng chiều ngay tại nơi biến đổi** hữu ích hơn nhiều so với chỉ chú thích tổng số phần tử.

## 7. Khắc phục lỗi bằng một quy trình có thể lặp lại

Khi gặp `RuntimeError: view size is not compatible with input tensor's size and stride`, hoặc khi shape đúng nhưng kết quả mô hình sai bất thường, kiểm tra theo thứ tự:

1. **Ý nghĩa các trục:** Tại sao cần shape mới? Bạn muốn **gộp/tách trục**, hay **đổi vị trí trục**?
2. **Bất biến số phần tử:** `numel()` đầu vào và đầu ra phải bằng nhau đối với `view/reshape` không thêm/bớt dữ liệu.
3. **Metadata:** In `shape`, `stride()`, `storage_offset()` và `is_contiguous()` trên tensor ngay trước dòng lỗi.
4. **Nguồn bố cục:** Tìm xem tensor vừa qua `transpose`, `permute`, slicing, `expand` hay một phép xử lý custom không.
5. **Sửa đúng theo ý định:** Đổi trục bằng `transpose/permute`; đổi shape bằng `reshape` hoặc `contiguous().view(...)` nếu cần; không thay `transpose` bằng `reshape`.
6. **Kiểm tra thứ tự giá trị:** Chạy một tensor nhỏ có giá trị phân biệt được (chẳng hạn `arange`) và xác minh chỉ số cụ thể.
7. **Đo tác động:** Với tensor lớn, kiểm tra peak memory và latency nếu thêm `contiguous()` hoặc `reshape()` có thể tạo copy.
8. **Kiểm tra gradient:** Nếu đang huấn luyện, xác nhận `loss.backward()` hoạt động và gradient về đến các tham số dự kiến.

Đoạn in thông tin đơn giản:

```python
def inspect_tensor(name: str, x: torch.Tensor) -> None:
    print(
        name,
        "shape=", tuple(x.shape),
        "stride=", x.stride(),
        "offset=", x.storage_offset(),
        "contiguous=", x.is_contiguous(),
        "requires_grad=", x.requires_grad,
    )

x = torch.arange(12).reshape(3, 4)
t = x.transpose(0, 1)
inspect_tensor("x", x)
inspect_tensor("t", t)
```

Khi đo hiệu năng trên GPU, chú ý phép tính có thể bất đồng bộ: dùng công cụ benchmark phù hợp hoặc đồng bộ thiết bị tại ranh giới đo, thay vì tin vào thời gian Python đo không đồng bộ.

## 8. Chi phí ẩn và lựa chọn API thực dụng

Giả sử tensor có `N` phần tử, mỗi phần tử `b` byte. Một lần sao chép đầy đủ có thể cần xấp xỉ `N\times b` byte **dung lượng đích** ngoài bộ nhớ nguồn, đồng thời phải đọc và ghi dữ liệu. Với tensor có **20 triệu phần tử FP32**, bản sao dữ liệu cần khoảng **80 MB** bộ nhớ đích theo đơn vị thập phân, chưa tính chi phí bổ sung của runtime và bộ tối ưu.

| Mục tiêu | Lựa chọn hợp lý ban đầu |
| --- | --- |
| Chỉ đổi hình dạng và giữ thứ tự logic | `reshape(...)` |
| Cần xác nhận không sao chép, chấp nhận lỗi khi stride không hợp | `view(...)` |
| Cần đổi ý nghĩa vị trí trục | `transpose(...)` hoặc `permute(...)` |
| API tiếp theo yêu cầu contiguous | `contiguous()` tại ranh giới gọi API |
| Cần bản sao độc lập vì sẽ ghi dữ liệu | `clone()` |
| Cần gộp nhiều chiều với ý nghĩa rõ ràng | `torch.flatten(...)` |
| Cần bảo toàn gradient | Dùng các phép biến đổi có autograd, tránh `detach()` ngoài ý muốn |

Tối ưu chỉ nên thực hiện sau khi xác minh **tính đúng** và **đo đúng trên thiết bị đích**. Chèn `contiguous()` vào mọi nơi dễ tạo bộ nhớ trung gian và chi phí di chuyển dữ liệu không cần thiết; dùng `reshape` ở nơi có thể copy cũng cần được đánh giá khi làm việc với tensor rất lớn.

## 9. Bài thực hành tự kiểm tra

### Bài 1 — Phân biệt reshape và transpose

Cho:

```python
x = torch.tensor([[10, 20, 30], [40, 50, 60]])
a = x.reshape(3, 2)
b = x.transpose(0, 1)
```

Hãy viết giá trị của `a` và `b`, giải thích vì sao shape giống nhau mà giá trị khác nhau.

### Bài 2 — Chẩn đoán stride

Cho:

```python
x = torch.arange(24).reshape(2, 3, 4)
t = x.permute(0, 2, 1)
```

Hãy xác định `shape`, `stride()` và `is_contiguous()` của `t`. Dự đoán kết quả của `t.view(-1)` và đưa ra cách lấy một vector một chiều có giá trị theo đúng thứ tự logic của `t`.

### Bài 3 — Kiểm tra alias và gradient

Viết chương trình ngắn dùng `transpose` để tạo view, chứng minh thay đổi trên view làm thay đổi tensor gốc trong ví dụ **không dùng autograd**. Sau đó tạo một tensor leaf với `requires_grad=True`, gọi `transpose` → `reshape` → tính bình phương và tổng, chạy `backward()` rồi xem gradient của leaf.

### Bài 4 — Sửa bug chuyển kênh ảnh

Một hàm nhận `images` có shape `(B, C, H, W)` và viết:

```python
nhwc = images.reshape(B, H, W, C)
```

Hãy sửa để giữ đúng ý nghĩa pixel/channel và giải thích vì sao việc shape khớp là chưa đủ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `a = [[10,20],[30,40],[50,60]]`; `b = [[10,40],[20,50],[30,60]]`. `reshape` duyệt giá trị logic theo thứ tự cũ, `transpose` đổi ánh xạ chỉ số.

**Bài 2:** `x.stride() = (12,4,1)`; `t.shape = (2,4,3)`, `t.stride() = (12,1,4)`, `t.is_contiguous() = False`. Trong trường hợp này `t.view(-1)` báo lỗi vì không ghép được các chiều bằng stride hiện tại; dùng `t.reshape(-1)` hoặc `t.contiguous().view(-1)`.

**Bài 3:** `transpose` trên tensor đặc thông thường tạo view chung storage nên sửa một phần tử view sẽ thấy trong tensor gốc. Với autograd, phép đổi trục/shape vẫn truyền gradient; bình phương và tổng cho gradient `2x` ở leaf ban đầu. Không ghi in-place lên view của leaf đang theo dõi gradient.

**Bài 4:** Dùng `nhwc = images.permute(0, 2, 3, 1)`. `reshape` giữ thứ tự phần tử khi sắp xếp lại shape, còn `permute` đưa channel cuối theo đúng ánh xạ chỉ số.

</details>

## Tổng kết

Để làm việc chắc chắn với tensor trong học sâu, cần phân biệt **shape logic** với **bố cục lưu trữ**. `reshape` và `view` đổi shape; `transpose` và `permute` đổi trục; `contiguous` điều chỉnh bố cục bộ nhớ. `view` chỉ hoạt động khi stride tương thích, còn `reshape` có thể phát sinh bản sao. View thường chia sẻ storage với dữ liệu gốc, trong khi bản sao có thể tăng bộ nhớ nhưng vẫn giữ đường gradient.

Khi một thao tác tensor lỗi hoặc mô hình cho kết quả bất thường, đừng chỉ nhìn `shape`. Hãy kiểm tra **ý nghĩa trục, giá trị tại các chỉ số, stride, tính liên tục, chia sẻ storage và gradient**. Đó là nền tảng để triển khai đúng và so sánh hiệu năng các kiến trúc một cách đáng tin cậy.
