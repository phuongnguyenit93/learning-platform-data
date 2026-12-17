# Thao tác mảng và vector hóa bằng NumPy

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tạo và kiểm tra mảng NumPy (`ndarray`), hiểu ý nghĩa của `shape`, `ndim`, `size` và `dtype` đối với dữ liệu học máy.
2. Lấy mẫu và cột đặc trưng bằng slicing, chỉ số nâng cao và mặt nạ Boolean; phân biệt **view** với **copy** để tránh sửa dữ liệu ngoài ý muốn.
3. Sử dụng **phép toán vector hóa (vectorization)**, **broadcasting** và phép gộp theo trục (`axis`) để thay thế các vòng lặp xử lý từng phần tử.
4. Viết những phép tính thiết yếu của ML bằng NumPy: chuẩn hóa đặc trưng, dự đoán tuyến tính, hàm sigmoid, hàm mất mát và các chỉ số phân loại.
5. Nhận diện lỗi hình dạng mảng, kiểu dữ liệu, chia cho 0, tràn số và **rò rỉ dữ liệu (data leakage)** khi chuẩn bị đặc trưng.

Bài thuộc chương **Công cụ thực hành** của module **AI_MACHINE_LEARNING**. Module hướng đến chuyển bài toán thực tế thành tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. NumPy cung cấp nền tảng tính toán mảng để biểu diễn dữ liệu và thực hiện những phép toán cốt lõi trong quy trình này.

> Các đoạn Python sử dụng `import numpy as np` và giả định môi trường đã cài NumPy. Chúng là ví dụ học tập tự chứa; các số liệu minh họa trong bài không phải kết quả thực nghiệm của một hệ thống thật.

## 1. Từ dữ liệu nghiệp vụ đến mảng NumPy

Giả sử cần dự đoán học viên có nguy cơ không hoạt động trong 7 ngày tiếp theo. Tại một thời điểm chốt dữ liệu, với mỗi học viên ta biết:

- `days_inactive`: số ngày chưa học;
- `overdue_assignments`: số bài đã quá hạn;
- `completed_lessons_7d`: số bài hoàn thành trong 7 ngày trước đó.

Một bảng dữ liệu số có thể biểu diễn bằng **ma trận đặc trưng** `X`, trong đó **mỗi hàng là một học viên, mỗi cột là một đặc trưng**:

| Học viên | days_inactive | overdue_assignments | completed_lessons_7d |
|---|---:|---:|---:|
| A | 1 | 0 | 5 |
| B | 4 | 2 | 0 |
| C | 2 | 1 | 3 |
| D | 7 | 3 | 0 |

~~~python
import numpy as np

X = np.array([
    [1, 0, 5],
    [4, 2, 0],
    [2, 1, 3],
    [7, 3, 0],
], dtype=np.float64)

print(X.shape)  # (4, 3): 4 mẫu, 3 đặc trưng
print(X.ndim)   # 2: mảng hai chiều
print(X.size)   # 12: tổng số phần tử
print(X.dtype)  # float64
~~~

**`ndarray`** là kiểu mảng nhiều chiều chủ đạo của NumPy. Khác với một danh sách Python có thể chứa phần tử thuộc nhiều kiểu, một mảng NumPy thông thường chứa các phần tử cùng một **kiểu dữ liệu số học** và sắp xếp chúng trong vùng nhớ có cấu trúc. Nhờ vậy, NumPy có thể thực hiện nhiều phép toán theo khối mà không phải gọi vòng lặp Python cho từng ô.

Ký hiệu toán học cho một tập dữ liệu có \(n\) mẫu và \(d\) đặc trưng là:

\[
X \in \mathbb{R}^{n \times d}, \qquad
y \in \{0,1\}^{n}.
\]

Với ví dụ trên, \(n=4\), \(d=3\). Vector nhãn `y` có thể là:

~~~python
y = np.array([0, 1, 0, 1], dtype=np.int64)
print(y.shape)  # (4,)
~~~

Nhãn 1 được quy ước là “không có hoạt động trong 7 ngày sau thời điểm chốt”. Trong dữ liệu thực, nhãn này **chỉ biết sau khi đủ 7 ngày quan sát**, không được sử dụng làm đặc trưng khi dự đoán.

### 1.1. Shape quan trọng hơn cách mảng được in ra

Một vector một chiều `(3,)`, vector hàng `(1, 3)` và vector cột `(3, 1)` không có cùng hình dạng:

~~~python
v = np.array([2.0, 4.0, 6.0])
row = v.reshape(1, 3)
column = v.reshape(3, 1)

print(v.shape)       # (3,)
print(row.shape)     # (1, 3)
print(column.shape)  # (3, 1)
~~~

Đây là khác biệt thiết yếu khi nhân ma trận, chuẩn hóa dữ liệu hoặc truyền dữ liệu tới mô hình. NumPy không tự hiểu rằng một vector phải là vector hàng hay cột chỉ vì các giá trị được in trên một dòng.

## 2. Tạo mảng, chuyển kiểu và biến đổi hình dạng

### 2.1. Một số cách khởi tạo thường dùng

~~~python
import numpy as np

empty_features = np.zeros((4, 3), dtype=np.float64)
flags = np.ones(4, dtype=bool)
indices = np.arange(5)                 # [0 1 2 3 4]
thresholds = np.linspace(0, 1, 5)      # [0.   0.25 0.5  0.75 1.  ]
identity = np.eye(3)                   # Ma trận đơn vị 3 x 3
~~~

| Hàm | Mục đích |
|---|---|
| `np.array(data, dtype=...)` | Tạo mảng mới từ dữ liệu đầu vào; có thể chuyển kiểu |
| `np.asarray(data, dtype=...)` | Chuyển dữ liệu thành mảng; có thể dùng lại mảng gốc nếu phù hợp |
| `np.zeros(shape)` / `np.ones(shape)` | Khởi tạo mảng với giá trị xác định |
| `np.arange(start, stop, step)` | Tạo dãy giá trị cách đều; điểm cuối không được bao gồm |
| `np.linspace(start, stop, num)` | Tạo số lượng điểm xác định giữa hai đầu; mặc định gồm điểm cuối |
| `np.eye(n)` | Ma trận đơn vị kích thước \(n \times n\) |
| `reshape` | Đổi hình dạng khi tổng số phần tử không đổi |

Khi cần các giá trị số thực nằm trong khoảng xác định, `linspace` thường dễ kiểm soát số lượng điểm hơn `arange` với bước thập phân, vì phép tính số thực có sai số biểu diễn.

### 2.2. Dùng `reshape`, `ravel` và phép chuyển vị

~~~python
a = np.arange(12)          # shape (12,)
matrix = a.reshape(3, 4)   # shape (3, 4)
print(matrix)
# [[ 0  1  2  3]
#  [ 4  5  6  7]
#  [ 8  9 10 11]]

print(matrix.T.shape)             # (4, 3)
print(matrix.reshape(2, 6).shape) # (2, 6)
print(matrix.ravel().shape)       # (12,)
~~~

`reshape` chỉ hợp lệ nếu tích các chiều mới bằng số phần tử ban đầu: không thể đổi mảng 12 phần tử thành `(5, 3)`. Có thể dùng `-1` cho **một** chiều để NumPy suy ra số phần tử:

~~~python
print(a.reshape(-1, 3).shape)  # (4, 3)
~~~

**Lưu ý về bộ nhớ:** `reshape` và `ravel` có thể trả về view hoặc copy, tùy bố cục bộ nhớ. Đừng mặc định rằng mọi thay đổi trên kết quả sẽ hoặc sẽ không ảnh hưởng mảng ban đầu. Nếu cần bảo đảm độc lập, gọi `.copy()`.

### 2.3. Kiểu dữ liệu (`dtype`) và độ chính xác

~~~python
scores = np.array([0.5, 1.5, 2.5], dtype=np.float64)
counts = np.array([1, 2, 3], dtype=np.int64)
mask = np.array([True, False, True], dtype=bool)

print(scores.dtype)  # float64
print(counts.dtype)  # int64
print(mask.dtype)    # bool

counts_float = counts.astype(np.float64)
~~~

- `int64` phù hợp cho nhiều số đếm, chỉ số và nhãn nguyên.
- `float64` có độ chính xác cao và thường là lựa chọn đơn giản cho bài tập tính toán số.
- `float32` có thể giảm dung lượng bộ nhớ và được nhiều pipeline tối ưu, nhưng cần cân nhắc sai số số học.
- `bool` thuận tiện để đánh dấu điều kiện và lọc dòng.

Với thao tác tạo dữ liệu số từ nguồn ngoài, cần kiểm tra giá trị không hợp lệ và kiểu không mong đợi:

~~~python
raw = np.array([["1", "2"], ["3", "4"]])
numeric = raw.astype(np.float64)
print(numeric.dtype)  # float64
~~~

Nếu dữ liệu có chuỗi không thể chuyển sang số, `astype` sẽ báo lỗi; không nên tùy tiện bỏ qua để tiếp tục huấn luyện. Tránh để dữ liệu số vô tình trở thành mảng `dtype=object`, vì nó thường làm giảm hiệu quả phép toán và có thể khiến kết quả khó kiểm soát.

## 3. Truy cập hàng, cột và nhóm mẫu

### 3.1. Chỉ số và slicing

Với ma trận `X` có 4 hàng, 3 cột:

~~~python
print(X[0, 0])       # 1.0: hàng A, cột days_inactive
print(X[1])          # [4. 2. 0.]: hàng B, shape (3,)
print(X[:, 0])       # [1. 4. 2. 7.]: cột thứ nhất
print(X[:, 0:1].shape) # (4, 1): vẫn giữ chiều cột
print(X[:2, :2])     # [[1. 0.]
                     #  [4. 2.]]
print(X[-1])         # hàng cuối (D)
~~~

Trong `X[rows, columns]`, dấu `:` nghĩa là lấy tất cả chỉ số trên trục tương ứng. Khoảng slicing `start:stop` **không bao gồm stop**.

### 3.2. View và copy: lỗi rất dễ gặp

**Slicing cơ bản** thông thường tạo **view** — kết quả tham chiếu cùng vùng nhớ với mảng ban đầu:

~~~python
values = np.array([10, 20, 30, 40])
part = values[1:3]
part[0] = 999
print(values)  # [ 10 999  30  40]
~~~

Nếu muốn tách độc lập:

~~~python
values = np.array([10, 20, 30, 40])
part = values[1:3].copy()
part[0] = 999
print(values)  # [10 20 30 40]
~~~

**Chỉ số nâng cao (advanced indexing)** dùng danh sách/mảng chỉ số hoặc mặt nạ Boolean khi **đọc** sẽ tạo copy:

~~~python
values = np.array([10, 20, 30, 40])
picked = values[[1, 3]]
picked[0] = 999
print(values)  # [10 20 30 40]
~~~

Tuy nhiên, thao tác **gán trực tiếp qua chỉ số nâng cao** vẫn cập nhật mảng gốc:

~~~python
values[[1, 3]] = -1
print(values)  # [10 -1 30 -1]
~~~

Sự phân biệt này quan trọng khi chuẩn hóa hoặc chỉnh sửa cột đặc trưng: vô tình sửa `X` gốc có thể khiến dữ liệu giữa các thí nghiệm không còn như nhau.

### 3.3. Mặt nạ Boolean và lọc mẫu

~~~python
high_risk_mask = X[:, 0] >= 3
print(high_risk_mask)  # [False  True False  True]

high_risk_students = X[high_risk_mask]
print(high_risk_students.shape)  # (2, 3)

# Kết hợp điều kiện bằng &, | và ~; đặt mỗi điều kiện trong ngoặc.
needs_review = (X[:, 0] >= 3) | (X[:, 1] >= 2)
print(np.flatnonzero(needs_review))  # [1 3]
~~~

Toán tử `and` / `or` của Python không thực hiện logic theo từng phần tử trên mảng. Với NumPy, dùng `&`, `|`, `~` và ngoặc quanh từng điều kiện để tránh lỗi ưu tiên toán tử.

Ví dụ khi muốn tạo nhãn giả lập bằng một **luật**:

~~~python
rule_predictions = (
    (X[:, 0] >= 3) | (X[:, 1] >= 2)
).astype(np.int64)
print(rule_predictions)  # [0 1 0 1]
~~~

Đó là dự đoán theo luật được viết sẵn, không phải mô hình ML đã học từ dữ liệu. Việc chuyển sang NumPy chỉ thay đổi **cách tính nhanh và gọn**.

## 4. Vector hóa: thay vòng lặp phần tử bằng phép toán mảng

**Vector hóa** là cách biểu diễn phép tính trên các mảng/vùng dữ liệu bằng toán tử và hàm NumPy, thay cho vòng lặp Python xử lý từng phần tử. Nhiều toán tử NumPy gọi những đoạn mã được tối ưu ở tầng thấp, nên thường cho hiệu quả tốt trên dữ liệu số lớn.

### 4.1. Cùng một phép tính, hai cách viết

Giả sử điểm nguy cơ minh họa được xác định bằng công thức:

\[
s_i=2\cdot d_i+3\cdot o_i-c_i
\]

với \(d_i\) là số ngày không học, \(o_i\) là số bài quá hạn và \(c_i\) là số bài hoàn thành gần đây.

~~~python
# Cách 1: vòng lặp Python
loop_scores = []
for row in X:
    score = 2 * row[0] + 3 * row[1] - row[2]
    loop_scores.append(score)
loop_scores = np.array(loop_scores)

# Cách 2: vector hóa theo cột
vector_scores = 2 * X[:, 0] + 3 * X[:, 1] - X[:, 2]

print(vector_scores)  # [-3. 14.  4. 23.]
print(np.array_equal(loop_scores, vector_scores))  # True
~~~

Các điểm này chỉ minh họa một công thức tùy chọn, **không có ý nghĩa xác suất**. Để biến điểm thành quyết định, cần định nghĩa ngưỡng và đánh giá với dữ liệu có nhãn.

Trong bài toán có rất ít phần tử, vòng lặp có thể hoàn toàn phù hợp. Vector hóa thường có lợi nhất khi cùng một phép toán áp dụng trên nhiều giá trị; cũng cần cân nhắc việc tạo mảng trung gian và lượng bộ nhớ tiêu thụ.

### 4.2. Universal functions (`ufunc`)

NumPy cung cấp các phép toán theo từng phần tử:

~~~python
a = np.array([1.0, 4.0, 9.0])

print(np.sqrt(a))                  # [1. 2. 3.]
print(np.log1p(a))                 # log(1 + a), ổn định khi a nhỏ
print(np.maximum(a, 4.0))          # [4. 4. 9.]
print(np.clip(a, 2.0, 8.0))        # [2. 4. 8.]
print(np.isfinite(a))              # [ True  True  True]
~~~

Hàm `np.where(condition, x, y)` chọn giá trị theo điều kiện mà không cần viết vòng lặp:

~~~python
scores = np.array([-2.0, 0.0, 3.0, 9.0])
labels = np.where(scores >= 1.0, 1, 0)
print(labels)  # [0 0 1 1]
~~~

**Chú ý:** `np.where` là phép chọn giá trị theo mảng, không phải cơ chế thực thi có điều kiện để tránh tính nhánh lỗi. Biểu thức ở cả hai nhánh có thể đã được tính trước; cần xử lý số học không hợp lệ từ đầu.

### 4.3. `np.vectorize` không có nghĩa là tăng tốc

Hàm `np.vectorize` giúp gọi một hàm Python theo kiểu cú pháp mảng, nhưng chủ yếu mang lại **sự tiện dụng về giao diện**, không phải cam kết sử dụng phép toán mức thấp nhanh như ufunc. Khi cần hiệu năng, hãy ưu tiên toán tử mảng, ufunc, tích ma trận và các phép gộp phù hợp.

## 5. Broadcasting: thực hiện phép toán trên các shape khác nhau

**Broadcasting** cho phép NumPy áp dụng một phép toán theo phần tử trên những mảng có hình dạng khác nhau mà không cần sao chép thủ công các giá trị lặp lại.

Nguyên tắc: so sánh các chiều **từ phải sang trái**. Hai kích thước tương thích nếu chúng **bằng nhau** hoặc **một trong hai bằng 1**. Chiều còn thiếu được coi như kích thước 1.

Ví dụ:

| Shape A | Shape B | Kết quả | Hợp lệ? |
|---|---|---|---|
| `(4, 3)` | `(3,)` | `(4, 3)` | Có: vector theo từng cột |
| `(4, 3)` | `(4, 1)` | `(4, 3)` | Có: một giá trị theo từng hàng |
| `(4, 3)` | `()` | `(4, 3)` | Có: scalar |
| `(4, 3)` | `(4,)` | — | Không: chiều cuối 3 và 4 không tương thích |
| `(4, 1)` | `(1, 3)` | `(4, 3)` | Có: tạo ma trận theo quy tắc kết hợp |

### 5.1. Trừ giá trị trung bình cho từng cột

~~~python
X = np.array([
    [1, 0, 5],
    [4, 2, 0],
    [2, 1, 3],
    [7, 3, 0],
], dtype=np.float64)

mean_by_feature = X.mean(axis=0)
print(mean_by_feature)        # [3.5 1.5 2. ]
print(mean_by_feature.shape)  # (3,)

centered = X - mean_by_feature
print(centered.shape)         # (4, 3)
~~~

Mỗi hàng trừ cùng một vector trung bình theo cột. Không cần dùng `np.tile` để tạo 4 bản sao của vector.

### 5.2. Một giá trị khác nhau cho mỗi hàng

~~~python
row_offsets = np.array([10, 20, 30, 40], dtype=np.float64)

# Sai: (4, 3) - (4,) không broadcasting được.
# X - row_offsets

correct = X - row_offsets[:, None]
print(row_offsets[:, None].shape)  # (4, 1)
print(correct.shape)               # (4, 3)
~~~

`None` hay `np.newaxis` thêm một chiều kích thước 1. Với ma trận đặc trưng, đây là cách rất thường dùng để biểu diễn một giá trị áp dụng cho toàn bộ các cột của một hàng.

### 5.3. Broadcasting tiện lợi nhưng có thể tạo mảng rất lớn

Nếu cần ma trận khoảng cách giữa \(N\) điểm, cách viết:

~~~python
points = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]])
differences = points[:, None, :] - points[None, :, :]
print(differences.shape)  # (3, 3, 2)
~~~

Đúng về toán học, nhưng khi \(N\) rất lớn, mảng trung gian có shape `(N, N, d)` sẽ tốn bộ nhớ theo \(O(N^2 d)\). Không phải biểu thức vector hóa nào cũng tiết kiệm bộ nhớ. Với dữ liệu lớn, cần cân nhắc tính theo khối (batch/chunk) hoặc thuật toán được tối ưu cho tác vụ.

## 6. Phép gộp và ý nghĩa của `axis`

Với ma trận `X` có shape `(n_samples, n_features)`:

- `axis=0`: gộp qua **các hàng/mẫu**, cho một giá trị trên mỗi cột/đặc trưng.
- `axis=1`: gộp qua **các cột/đặc trưng**, cho một giá trị trên mỗi hàng/mẫu.
- Không chỉ định `axis`: gộp tất cả phần tử, thường ra scalar.

~~~python
print(X.sum())          # 28.0: tổng tất cả phần tử
print(X.sum(axis=0))    # [14.  6.  8.]: tổng theo cột
print(X.sum(axis=1))    # [ 6.  6.  6. 10.]: tổng theo hàng
print(X.mean(axis=0))   # [3.5 1.5 2. ]: trung bình từng đặc trưng
print(X.max(axis=1))    # [5. 4. 3. 7.]: giá trị lớn nhất từng hàng
~~~

**Quy tắc hình dạng cần thuộc:** với ma trận `X.shape == (4, 3)`:

- `X.mean(axis=0).shape == (3,)`;
- `X.mean(axis=1).shape == (4,)`;
- `X.mean(axis=1, keepdims=True).shape == (4, 1)`;
- `X.mean(axis=0, keepdims=True).shape == (1, 3)`.

### 6.1. Giữ chiều với `keepdims`

~~~python
row_mean = X.mean(axis=1, keepdims=True)
print(row_mean.shape)     # (4, 1)
row_centered = X - row_mean
print(row_centered.shape) # (4, 3)
~~~

`keepdims=True` giúp giữ những trục đã gộp dưới dạng kích thước 1, rất hữu ích khi muốn broadcasting kết quả ngược lại lên mảng gốc.

### 6.2. Trung bình, phương sai và độ lệch chuẩn

Trong chuẩn hóa đặc trưng:

\[
\mu_j=\frac{1}{n}\sum_{i=1}^n X_{ij},\qquad
\sigma_j=\sqrt{\frac{1}{n}\sum_{i=1}^n(X_{ij}-\mu_j)^2}.
\]

`np.std(X, axis=0)` mặc định tính độ lệch chuẩn quần thể (`ddof=0`), tức chia cho \(n\). Trong một số bài toán thống kê muốn ước lượng từ mẫu, cần `ddof=1`; không nên đổi tùy tiện giữa hai quy ước khi đối chiếu kết quả.

~~~python
means = X.mean(axis=0)
stds = X.std(axis=0)
print(means.shape, stds.shape)  # (3,) (3,)
~~~

Khi một cột là hằng số, `stds` của cột đó bằng 0. Nếu chia trực tiếp sẽ sinh NaN hoặc infinity. Cách xử lý ổn định sẽ được trình bày ở phần thực hành.

### 6.3. Kiểm tra dữ liệu thiếu

NumPy dùng `np.nan` để biểu diễn một số dạng giá trị số thiếu:

~~~python
sample = np.array([[1.0, np.nan], [3.0, 5.0]])

print(np.isnan(sample))
# [[False  True]
#  [False False]]

print(np.nanmean(sample, axis=0))  # [2. 5.]
~~~

`np.nanmean` bỏ qua NaN khi tính trung bình, **không có nghĩa dữ liệu đã sạch**. Cột toàn NaN không có trung bình hữu hạn và có thể phát sinh cảnh báo. Trong pipeline thật, phải có chính sách xử lý thiếu, phát hiện trường hợp bất thường và chỉ học tham số thay thế trên dữ liệu train.

## 7. Đại số tuyến tính bằng mảng

### 7.1. Phân biệt nhân từng phần tử và nhân ma trận

~~~python
a = np.array([[1.0, 2.0], [3.0, 4.0]])
b = np.array([[2.0, 0.0], [1.0, 2.0]])

print(a * b)
# [[2. 0.]
#  [3. 8.]]

print(a @ b)
# [[ 4.  4.]
#  [10.  8.]]
~~~

`*` thực hiện phép **nhân theo từng phần tử** (và broadcasting nếu phù hợp). `@` thực hiện **nhân ma trận (matmul)**. Nếu `A` có shape `(m, k)` và `B` có shape `(k, n)` thì `A @ B` có shape `(m, n)`.

### 7.2. Tính dự đoán tuyến tính cho toàn bộ mẫu

Giả sử mô hình tuyến tính dùng 3 đặc trưng:

\[
z_i=w_1x_{i1}+w_2x_{i2}+w_3x_{i3}+b,\qquad
z=Xw+b.
\]

~~~python
weights = np.array([0.8, 1.2, -0.5])
bias = -1.0

scores = X @ weights + bias
print(scores.shape)  # (4,)
print(scores)        # [-2.7  4.6  0.3  8.2]
~~~

Để kiểm tra một giá trị: hàng A là `[1, 0, 5]` nên \(z_A=0{,}8\cdot1+1{,}2\cdot0-0{,}5\cdot5-1=-2{,}7\).

Nếu có nhiều đầu ra, trọng số có thể là ma trận `W` shape `(n_features, n_outputs)` và công thức trở thành `X @ W + b`, với `b` có thể broadcasting theo cột đầu ra.

### 7.3. Hàm sigmoid và dự đoán xác suất minh họa

Để biến điểm tuyến tính thành giá trị trong khoảng (0, 1), hồi quy logistic sử dụng:

\[
\sigma(z)=\frac{1}{1+e^{-z}}.
\]

~~~python
def sigmoid(z):
    # Chặn z để giảm nguy cơ tràn số trong exp ở ví dụ cơ bản.
    z = np.clip(np.asarray(z, dtype=np.float64), -500.0, 500.0)
    return 1.0 / (1.0 + np.exp(-z))

probabilities = sigmoid(scores)
predictions = (probabilities >= 0.5).astype(np.int64)

print(probabilities.shape)  # (4,)
print(predictions)          # [0 1 1 1]
~~~

Trọng số trên được **chọn thủ công để minh họa phép toán**. Không nên gọi các số thu được là “xác suất nguy cơ đã được hiệu chuẩn” nếu chưa có quá trình huấn luyện và đánh giá. Điểm mô hình cần kiểm tra trên dữ liệu mới và dùng ngưỡng phù hợp với chi phí cảnh báo sai/bỏ sót.

### 7.4. Vector hóa hàm mất mát

Nếu muốn đo độ lệch dự đoán của một bài toán hồi quy:

\[
\operatorname{MSE}=\frac{1}{n}\sum_{i=1}^{n}(\hat y_i-y_i)^2.
\]

~~~python
y_true = np.array([2.0, 4.0, 6.0])
y_pred = np.array([2.5, 3.0, 6.5])

mse = np.mean((y_pred - y_true) ** 2)
mae = np.mean(np.abs(y_pred - y_true))

print(mse)  # 0.5
print(mae)  # 0.666666...
~~~

Lưu ý: nếu `y_true` có shape `(n,)` nhưng `y_pred` có shape `(n, 1)`, NumPy có thể broadcasting thành `(n, n)` mà **không báo lỗi**; công thức mất mát sẽ tính sai ý nghĩa.

~~~python
y_true = np.array([0.0, 1.0, 0.0])
y_pred_col = np.array([[0.2], [0.7], [0.3]])

print((y_pred_col - y_true).shape)  # (3, 3): SAI ý nghĩa

y_pred_1d = y_pred_col.ravel()
assert y_pred_1d.shape == y_true.shape
print(np.mean((y_pred_1d - y_true) ** 2))
~~~

**Nguyên tắc:** trước khi tính metric hoặc loss, kiểm tra `shape` và ý nghĩa của các trục. Đừng chỉ kiểm tra xem phép toán có chạy thành công hay không.

## 8. Bài thực hành: chuẩn hóa đặc trưng không làm rò rỉ dữ liệu

Đối với mô hình học máy cổ điển, các cột đặc trưng thường khác đơn vị và thang đo: “số ngày” và “số bài” không có cùng phạm vi. Chuẩn hóa z-score là một cách biến đổi:

\[
X'_{ij}=\frac{X_{ij}-\mu_j}{\sigma_j},
\]

trong đó \(\mu_j,\sigma_j\) phải được ước lượng **trên tập train**. Tập validation/test chỉ được **transform bằng thống kê đã học**, không được dùng để chọn lại các thống kê.

### 8.1. Ví dụ dữ liệu

Trong ví dụ sau, 4 hàng đầu tạo thành tập **train** và 2 hàng cuối là **validation**. Các con số giả định chỉ phục vụ tính toán.

~~~python
import numpy as np

X_train = np.array([
    [1.0, 0.0, 5.0],
    [4.0, 2.0, 0.0],
    [2.0, 1.0, 3.0],
    [7.0, 3.0, 0.0],
])
y_train = np.array([0, 1, 0, 1], dtype=np.int64)

X_valid = np.array([
    [3.0, 1.0, 2.0],
    [5.0, 2.0, 1.0],
])
y_valid = np.array([0, 1], dtype=np.int64)

assert X_train.shape == (4, 3)
assert X_valid.shape == (2, 3)
assert y_train.shape == (4,)
~~~

Trong hệ thống thực, cần tách dữ liệu theo **thời gian dự đoán** khi đánh giá nguy cơ hoạt động tương lai và kiểm tra việc nhiều bản ghi của cùng học viên có thể gây lệch phép đo. Dữ liệu ví dụ được trình bày sẵn thành các tập, không thể hiện một quy trình tách lịch sử hoàn chỉnh.

### 8.2. Fit thống kê trên train, áp dụng sang validation

~~~python
feature_mean = X_train.mean(axis=0)
feature_std = X_train.std(axis=0)

# Cột hằng số có std = 0: dùng 1 để giá trị sau trừ mean là 0.
safe_std = np.where(feature_std == 0, 1.0, feature_std)

X_train_scaled = (X_train - feature_mean) / safe_std
X_valid_scaled = (X_valid - feature_mean) / safe_std

print(feature_mean)         # [3.5 1.5 2. ]
print(X_train_scaled.shape) # (4, 3)
print(X_valid_scaled.shape) # (2, 3)
print(np.allclose(X_train_scaled.mean(axis=0), 0.0))  # True
~~~

**Sai:** tính `mean` hay `std` trên `np.vstack([X_train, X_valid])` rồi dùng các giá trị đó trước khi báo cáo hiệu quả trên validation. Khi đó quá trình chuẩn hóa đã **nhìn thấy** phân phối của tập dùng để đánh giá. Tương tự, tính trung bình riêng từ validation rồi chuẩn hóa validation khiến cách biến đổi thay đổi theo tập dự đoán và không phản ánh một pipeline đã chốt.

Nếu dữ liệu có NaN, cần thiết kế bước điền thiếu bằng giá trị học trên train trước khi chuẩn hóa; không áp dụng công thức trên như thể mọi giá trị đều hợp lệ. Việc bỏ hẳn một hàng/cột, thêm cờ thiếu hoặc dùng mô hình phù hợp với NaN cũng là những lựa chọn cần đánh giá theo bài toán.

### 8.3. Dùng shape để xác thực một pipeline

~~~python
def validate_feature_matrix(data, expected_columns):
    array = np.asarray(data, dtype=np.float64)
    if array.ndim != 2:
        raise ValueError("Dữ liệu phải có shape (n_samples, n_features)")
    if array.shape[1] != expected_columns:
        raise ValueError("Sai số cột đặc trưng")
    if not np.isfinite(array).all():
        raise ValueError("Có NaN hoặc vô cực trong đặc trưng")
    return array

X_checked = validate_feature_matrix(X_valid_scaled, expected_columns=3)
print(X_checked.shape)  # (2, 3)
~~~

Kiểm tra `np.isfinite` trong hàm trên là **chính sách cụ thể** dành cho trường hợp đã chuẩn hóa và yêu cầu đầu vào hữu hạn. Nếu bài toán cần giữ NaN để xử lý ở bước sau thì không dùng nguyên hàm này.

### 8.4. Biến đầu ra thành cảnh báo và tính chỉ số

Để minh họa tính metric bằng NumPy, giả sử một baseline trả ra các nhãn sau trên một tập kiểm thử **giả định khác**, đã có nhãn thực tế:

~~~python
y_true = np.array([1, 0, 1, 0, 1, 0, 0, 1])
y_pred = np.array([1, 1, 1, 0, 0, 0, 0, 1])

assert y_true.shape == y_pred.shape
assert set(np.unique(y_true)).issubset({0, 1})
assert set(np.unique(y_pred)).issubset({0, 1})

tp = np.sum((y_true == 1) & (y_pred == 1))
fp = np.sum((y_true == 0) & (y_pred == 1))
fn = np.sum((y_true == 1) & (y_pred == 0))
tn = np.sum((y_true == 0) & (y_pred == 0))

precision = tp / (tp + fp) if tp + fp > 0 else 0.0
recall = tp / (tp + fn) if tp + fn > 0 else 0.0
f1 = (
    2 * precision * recall / (precision + recall)
    if precision + recall > 0 else 0.0
)
accuracy = (tp + tn) / y_true.size

print(tp, fp, fn, tn)       # 3 1 1 3
print(precision, recall)    # 0.75 0.75
print(f1, accuracy)         # 0.75 0.75
~~~

Đây là ví dụ về **vector hóa phép đánh giá**, không phải kết quả của mô hình tuyến tính ở mục trước. Việc tách hai ví dụ giúp tránh ngộ nhận các con số metric đã được đo từ quá trình huấn luyện.

## 9. Hiệu năng và bộ nhớ: vector hóa có giới hạn

### 9.1. Chi phí bộ nhớ ước tính

Với mảng số liên tục (không tính phần metadata), dung lượng phần tử xấp xỉ:

\[
\text{bytes} = \text{size} \times \text{itemsize}.
\]

~~~python
small = np.ones((1000, 100), dtype=np.float32)
print(small.size)      # 100000
print(small.itemsize)  # 4 byte/phần tử
print(small.nbytes)    # 400000 byte
~~~

Chuyển sang `float64` tăng kích thước phần tử số thực từ 4 lên 8 byte. Nhưng không nên luôn chuyển về `float32` chỉ để tiết kiệm bộ nhớ: độ chính xác và độ ổn định số học của một số thuật toán cũng cần được kiểm tra.

### 9.2. Tránh tạo mảng trung gian không cần thiết

Phép tính như `(X - mean) / std` có thể tạo mảng trung gian. Khi bộ nhớ là giới hạn chính, có thể cân nhắc phép toán tại chỗ trên một **bản sao riêng**:

~~~python
scaled = X_train.astype(np.float64, copy=True)
scaled -= feature_mean
scaled /= safe_std
~~~

Không làm điều này trên một view trỏ về bảng dữ liệu cần giữ nguyên, nếu việc chỉnh sửa đó khiến các lần thử nghiệm sau bị thay đổi đầu vào.

### 9.3. Cách đo hiệu năng đúng

Khi muốn chứng minh vector hóa nhanh hơn vòng lặp:

1. So sánh hai cách **tính cùng kết quả**, cùng `dtype` và cùng kích thước dữ liệu.
2. Kiểm tra kết quả bằng `np.allclose` cho số thực (thay vì chỉ nhìn giá trị in ra).
3. Đo lặp lại nhiều lần sau khi khởi động các thư viện cần thiết, trên dữ liệu đủ lớn.
4. Ghi lại bộ nhớ, thời gian tạo mảng trung gian và điều kiện máy chạy.

Ví dụ có thể dùng `timeit` trong môi trường chạy Python được phép sử dụng. Không nên đưa ra các tỷ lệ “nhanh hơn 100 lần” nếu chưa có phép đo được tái lập; nhiều thao tác nhỏ hoặc thuật toán đòi hỏi xử lý theo nhánh không nhận được cùng lợi ích.

## 10. Những lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
|---|---|---|
`ValueError` do shape không tương thích | Hai chiều cuối không thể broadcasting | In `a.shape` và `b.shape`; thêm trục `[:, None]` hoặc định hình lại đúng ý nghĩa |
Loss ra một số nhưng sai bất thường | Mảng `(n, 1)` bị trừ với `(n,)` thành `(n, n)` | Kiểm tra shape và `assert y_true.shape == y_pred.shape` |
Chỉnh một mảng làm thay đổi mảng khác | Slicing tạo view | Dùng `.copy()` khi cần dữ liệu độc lập |
Toán tử logic báo lỗi hoặc kết quả lạ | Dùng `and`/`or` cho mảng, thiếu ngoặc | Dùng `(cond_a) & (cond_b)`, `(cond_a) | (cond_b)` |
Giá trị NaN/infinity xuất hiện | Chia cho 0, thiếu dữ liệu, tràn số | Kiểm tra `np.isfinite`, `np.isnan`, các mẫu ngoại lệ và mẫu số |
Kết quả gộp ra 4 số thay vì 3 số | Chọn nhầm `axis` | Với `(n_samples, n_features)`, gộp đặc trưng qua mẫu bằng `axis=0` |
Phép toán chậm bất ngờ | Mảng `object`, vòng lặp Python hoặc tạo mảng trung gian lớn | Kiểm tra `dtype`, `nbytes` và shape của các mảng tạm |
Độ chính xác validation cao bất thường | Biến đổi đặc trưng đã dùng dữ liệu validation/test, đặc trưng từ tương lai | Rà soát thời điểm dữ liệu, fit phép biến đổi trên train |
Kết quả sai sau khi đổi thứ tự cột | Vector trọng số không còn khớp với cột đặc trưng | Giữ danh sách tên cột cố định và kiểm tra số cột/trật tự |
Đọc dự đoán đơn lẻ nhưng bị sai kích thước | Chuyển một mẫu `(d,)` thay cho `(1, d)` | Dùng `sample.reshape(1, -1)` nếu API yêu cầu ma trận |

### Một số câu lệnh kiểm tra nhanh

~~~python
def inspect_array(name, array):
    a = np.asarray(array)
    print(
        name,
        "shape=", a.shape,
        "dtype=", a.dtype,
        "ndim=", a.ndim,
        "nbytes=", a.nbytes,
    )
    if np.issubdtype(a.dtype, np.number):
        print("finite=", np.isfinite(a).all())

inspect_array("X", X)
inspect_array("y", y)
~~~

Khi phân tích một phép tính có vấn đề, in **shape và dtype trước**, rồi mới xem vài giá trị đại diện. Điều này thường cho thấy nguyên nhân nhanh hơn việc in toàn bộ ma trận lớn.

## 11. Bài tập thực hành

Hãy giải trước khi mở phần tự đối chiếu. Có thể tự tạo môi trường Python với NumPy để chạy các ví dụ; không cần mô hình ML hay tập dữ liệu ngoài.

### Bài 1 — Hình dạng, lọc dòng và vector hóa luật

Cho ma trận:

~~~python
import numpy as np

X = np.array([
    [0, 0, 5],
    [4, 1, 1],
    [2, 3, 2],
    [6, 0, 0],
], dtype=np.float64)
~~~

Yêu cầu:

1. Cho biết `shape`, `ndim` và `size`.
2. Lấy cột thứ nhất thành vector một chiều và thành ma trận cột hai chiều.
3. Tạo mask cho luật “không học từ 3 ngày trở lên **hoặc** có ít nhất 2 bài quá hạn”.
4. Đếm số học viên thỏa luật và lấy các hàng tương ứng; không dùng vòng lặp Python.

### Bài 2 — Chọn đúng `axis`

Vẫn với mảng `X` ở Bài 1:

1. Tính trung bình từng đặc trưng.
2. Tính tổng ba đặc trưng của mỗi học viên.
3. Trừ trung bình cột khỏi từng phần tử, rồi kiểm tra trung bình của từng cột đã gần 0 hay chưa.
4. Giải thích vì sao `X - X.mean(axis=1)` gây lỗi shape trong ví dụ này.

### Bài 3 — Nhận diện lỗi broadcasting âm thầm

Cho:

~~~python
y_true = np.array([1.0, 0.0, 1.0])
y_pred = np.array([[0.8], [0.3], [0.6]])
~~~

Yêu cầu:

1. Tính shape của `y_pred - y_true` mà không chạy chương trình.
2. Sửa để tính MSE giữa từng cặp nhãn và dự đoán tương ứng.
3. Giải thích vì sao mã ban đầu chạy được nhưng có thể báo kết quả sai.

### Bài 4 — Chuẩn hóa chỉ từ train

Cho:

~~~python
train = np.array([
    [1.0, 10.0],
    [3.0, 10.0],
    [5.0, 10.0],
])
valid = np.array([[7.0, 10.0]])
~~~

Yêu cầu:

1. Tính vector trung bình và độ lệch chuẩn trên `train` với `ddof=0`.
2. Viết phép chuẩn hóa không chia cho 0 và áp dụng chung cho `valid`.
3. Vì sao không được tính lại trung bình từ `valid` để chuẩn hóa validation?
4. Cho biết shape của mảng sau chuẩn hóa.

### Bài 5 — Chọn phép toán đúng

Cho `A.shape == (5, 3)`, `w.shape == (3,)`, `b` là scalar:

1. Viết biểu thức dự đoán tuyến tính cho 5 mẫu mà không dùng vòng lặp.
2. Shape kết quả là gì?
3. Biểu thức `A * w` khác gì `A @ w`?
4. Khi thêm một mẫu mới `sample.shape == (3,)`, cần tạo shape nào để ghép cùng `A` theo trục hàng?

## 12. Tự đối chiếu lời giải

### Lời giải Bài 1

~~~python
print(X.shape, X.ndim, X.size)  # (4, 3) 2 12

first_1d = X[:, 0]             # (4,)
first_2d = X[:, 0:1]           # (4, 1)
mask = (X[:, 0] >= 3) | (X[:, 1] >= 2)

print(mask)                    # [False  True  True  True]
print(np.count_nonzero(mask))  # 3
print(X[mask].shape)           # (3, 3)
~~~

### Lời giải Bài 2

~~~python
means = X.mean(axis=0)
row_sums = X.sum(axis=1)
X_centered = X - means

print(means)                              # [3.  1.  2.]
print(row_sums)                           # [5. 6. 7. 6.]
print(np.allclose(X_centered.mean(axis=0), 0.0))  # True
~~~

`X.mean(axis=1)` có shape `(4,)` trong khi `X` có shape `(4, 3)`; hai chiều cuối 4 và 3 không tương thích. Nếu muốn trừ trung bình **theo từng hàng**, dùng `X.mean(axis=1, keepdims=True)` có shape `(4, 1)`.

### Lời giải Bài 3

~~~python
print((y_pred - y_true).shape)  # (3, 3): broadcasting ngoài ý muốn

y_pred_1d = y_pred[:, 0]
assert y_true.shape == y_pred_1d.shape
mse = np.mean((y_pred_1d - y_true) ** 2)
print(mse)  # (0.04 + 0.09 + 0.16) / 3 = 0.096666...
~~~

Trong biểu thức ban đầu, từng giá trị của vector `y_true` bị trừ khỏi **mỗi hàng** của `y_pred`, tạo 9 sai số thay vì 3 sai số theo đúng từng cặp.

### Lời giải Bài 4

~~~python
mu = train.mean(axis=0)           # [3. 10.]
sigma = train.std(axis=0)         # [sqrt(8/3) 0.]
denom = np.where(sigma == 0, 1.0, sigma)

train_scaled = (train - mu) / denom
valid_scaled = (valid - mu) / denom

print(train_scaled.shape)         # (3, 2)
print(valid_scaled.shape)         # (1, 2)
print(valid_scaled[0, 1])         # 0.0
~~~

`valid` là dữ liệu để đánh giá, không được dùng để tính lại tham số tiền xử lý. Cột thứ hai có giá trị hằng số 10 ở train, nên sau khi trừ trung bình và dùng mẫu số 1, nó trở thành 0. Cách xử lý này giữ phép tính hữu hạn nhưng không tạo thông tin phân biệt mới từ cột hằng số.

### Lời giải Bài 5

~~~python
scores = A @ w + b     # shape (5,)
new_row = sample.reshape(1, -1)  # shape (1, 3)
A_extended = np.vstack([A, new_row])  # shape (6, 3)
~~~

`A * w` tạo **ma trận (5, 3)** vì nhân từng cột với một hệ số tương ứng; `A @ w` tạo **vector (5,)** vì nhân ma trận–vector và cộng ba thành phần của mỗi hàng.

## 13. Checklist trước khi dùng NumPy trong pipeline ML

1. **Đúng đơn vị quan sát:** hàng là mẫu, cột là đặc trưng, các cột có thứ tự ổn định.
2. **Shape rõ ràng:** ghi được `(n_samples, n_features)` và shape của nhãn, trọng số, dự đoán.
3. **Dtype phù hợp:** các cột số ở kiểu số, không có chuỗi hoặc `object` bất ngờ.
4. **Chính sách dữ liệu thiếu:** phát hiện NaN, infinity, lỗi chia cho 0 trước khi tính metric.
5. **Không sửa đầu vào ngoài ý muốn:** nhận biết view/copy và chỉ dùng phép toán tại chỗ trên dữ liệu cho phép thay đổi.
6. **Vector hóa có ý nghĩa:** dùng ufunc, broadcasting, phép gộp và nhân ma trận thay vòng lặp khi phù hợp; kiểm soát mảng trung gian lớn.
7. **Không rò rỉ dữ liệu:** các thống kê tiền xử lý phải học trên train, áp dụng nhất quán cho validation/test.
8. **Kết quả được kiểm chứng:** so sánh với vài phép tính tay hoặc baseline đơn giản, kiểm tra shape trước khi tin giá trị metric.

NumPy giúp chuyển bảng số liệu thành phép toán minh bạch và có thể mở rộng. Việc nắm vững **mảng, trục, broadcasting, vector hóa và đại số tuyến tính** giúp bạn xây dựng đặc trưng, xử lý đầu vào và kiểm tra mô hình học máy cổ điển mà vẫn kiểm soát được nguồn gốc dữ liệu, độ chính xác số và khả năng khái quát hóa của kết quả.
