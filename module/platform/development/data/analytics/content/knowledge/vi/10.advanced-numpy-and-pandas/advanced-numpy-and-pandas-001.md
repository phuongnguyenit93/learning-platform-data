# Kiểm tra shape, axis và kết quả tổng hợp trên từng chiều của mảng

Trong **DATA_ANALYTICS**, một kết luận kinh doanh đáng tin không chỉ yêu cầu công thức đúng mà còn cần **đúng đơn vị phân tích và chiều tổng hợp**. Khi dùng Python, đặc biệt là NumPy và pandas, sai một tham số `axis` có thể khiến số tổng vẫn có vẻ hợp lý nhưng đại diện cho **kênh** thay vì **ngày**, hoặc cộng lẫn **số phiên** với **số chuyển đổi**.

Bài thuộc chương **NumPy và pandas nâng cao** hướng dẫn kiểm tra `shape`, hiểu cách `axis` hoạt động, bảo toàn ý nghĩa của từng chiều, đối soát tổng và tính tỷ lệ đúng mẫu số. Nội dung kết nối trực tiếp với mục tiêu module: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, khám phá dữ liệu bằng Python hoặc R, kiểm định giả thuyết, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ.

**Tất cả số liệu trong bài là giả định để học**; không phải dữ liệu của một nền tảng hoặc kết quả đo lường thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Đọc và kiểm tra `ndim`, `shape`, `size`, `dtype` của mảng NumPy.
2. Giải thích chính xác **chiều nào bị rút gọn** khi dùng `sum(axis=...)`, `mean(axis=...)` hoặc `keepdims=True`.
3. Truy xuất dữ liệu đúng trục bằng slicing, hiểu `axis` âm, nhiều trục cùng lúc và thao tác đổi trục.
4. Tổng hợp số phiên và số chuyển đổi theo **ngày, kênh và toàn bộ** mà không cộng nhầm hai đại lượng.
5. Tính tỷ lệ chuyển đổi bằng **tổng tử số chia tổng mẫu số**, tránh trung bình tỷ lệ không trọng số.
6. Dùng kiểm tra hình dạng, phép đối soát và pandas `groupby` để xác nhận kết quả.
7. Nhận diện những rủi ro từ broadcasting, reshape, dữ liệu thiếu và mẫu số bằng 0.

## 2. Nền tảng: shape, axis, ndim, size và dtype

Một mảng NumPy có các thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa | Ví dụ với shape `(3, 2, 2)` |
| --- | --- | --- |
| `ndim` | Số trục (số chiều) | 3 |
| `shape` | Kích thước của **từng trục**, theo đúng thứ tự | 3 × 2 × 2 |
| `size` | Tổng số phần tử | 12 |
| `dtype` | Kiểu dữ liệu của phần tử | Chẳng hạn `int64` |
| `axis` | Chỉ số trục dùng để chọn chiều thao tác, bắt đầu từ 0 | 0, 1, 2 |

Với shape `(3, 2, 2)`, ý nghĩa thực tế của ba trục **không được NumPy tự lưu tên**. Người lập mô hình phải gán nhãn và duy trì:

| Axis | Kích thước | Ý nghĩa trong bài |
| ---: | ---: | --- |
| **0** | 3 | Ngày kinh doanh |
| **1** | 2 | Kênh: organic, paid |
| **2** | 2 | Loại đại lượng: sessions, converted |

Ta viết gọn:

\[
A\in\mathbb{N}_0^{3\times2\times2},
\]

với `A[d, c, m]` là giá trị ở ngày `d`, kênh `c`, đại lượng `m`. Chẳng hạn `A[1, 0, 1]` là **số chuyển đổi của ngày thứ hai ở kênh organic**, không phải một phép tổng hợp.

Một mảng shape `(3, 2)` có thể là **3 ngày × 2 kênh**, nhưng cũng có thể là **3 kênh × 2 đại lượng**. **Shape xác định kích thước, không tự xác định ngữ nghĩa**: luôn đi kèm danh sách tên trục và thứ tự nhãn.

### Quy tắc nhớ về axis

Đối với `np.sum(A, axis=k)`, trục `k` là **trục bị cộng dồn và biến mất** nếu không dùng `keepdims`. Các trục còn lại giữ nguyên thứ tự.

- `axis=0`: cộng dồn **qua ba ngày** → còn **kênh × đại lượng**, shape `(2, 2)`.
- `axis=1`: cộng dồn **qua hai kênh** → còn **ngày × đại lượng**, shape `(3, 2)`.
- `axis=2`: cộng dồn **qua hai loại đại lượng** → còn **ngày × kênh**, shape `(3, 2)`, nhưng phép cộng này **không có ý nghĩa KPI** vì cộng số phiên với số chuyển đổi.
- `axis=(0, 1)`: cộng dồn **ngày và kênh** → còn **loại đại lượng**, shape `(2,)`.
- `axis=None`: cộng dồn **mọi trục** → trả về một số; trong dữ liệu này nó trộn phiên với chuyển đổi, **không nên dùng** cho phân tích kinh doanh.

## 3. Dựng mảng ví dụ kinh doanh có nhãn

**Câu hỏi:** trong ba ngày 01–03/11/2026, tổng số phiên truy cập và số phiên có đặt thuê xác nhận theo **ngày**, theo **kênh** và trên **toàn bộ dữ liệu** là bao nhiêu? Tỷ lệ chuyển đổi tương ứng là bao nhiêu?

**Định nghĩa:** một phiên chỉ được đếm một lần trong mẫu số của kênh/ngày; một phiên có ít nhất một đặt thuê được xác nhận trong cùng phiên được đếm **một lần** vào tử số. Dữ liệu đã được tổng hợp với hai đại lượng `sessions` và `converted`, cùng grain **ngày × kênh**. Không có chiều người dùng hoặc đơn hàng trong mảng.

Dữ liệu giả định:

| Ngày | Kênh | Số phiên (sessions) | Phiên chuyển đổi (converted) |
| --- | --- | ---: | ---: |
| 01/11/2026 | organic | 120 | 24 |
| 01/11/2026 | paid | 80 | 8 |
| 02/11/2026 | organic | 100 | 20 |
| 02/11/2026 | paid | 150 | 15 |
| 03/11/2026 | organic | 180 | 54 |
| 03/11/2026 | paid | 70 | 7 |

Không có dữ liệu khuyến mại, chi phí hoặc cơ chế phân bổ ngẫu nhiên ở đây; do đó **chưa đủ cơ sở để kết luận kênh nào gây ra tỷ lệ chuyển đổi tốt hơn**.

### Ô 1 — Tạo mảng NumPy 3 chiều

~~~python
import numpy as np
import pandas as pd

days = ["2026-11-01", "2026-11-02", "2026-11-03"]
channels = ["organic", "paid"]
metrics = ["sessions", "converted"]

# Thứ tự trục: [day, channel, metric].
A = np.array([
    [[120, 24], [ 80,  8]],  # 01/11
    [[100, 20], [150, 15]],  # 02/11
    [[180, 54], [ 70,  7]],  # 03/11
], dtype=np.int64)

print("ndim:", A.ndim)             # 3
print("shape:", A.shape)           # (3, 2, 2)
print("size:", A.size)             # 12
print("dtype:", A.dtype)           # int64
print("A[1, 0, 1]:", A[1, 0, 1])  # 20

assert A.ndim == 3
assert A.shape == (len(days), len(channels), len(metrics))
assert A.size == 3 * 2 * 2
assert np.issubdtype(A.dtype, np.integer)
assert A[1, 0, 1] == 20
~~~

Câu `A.shape == (3, 2, 2)` chưa đủ chứng minh toàn bộ ngữ nghĩa, nhưng giúp phát hiện dữ liệu có số ngày, kênh hoặc loại metric không như mong đợi. Trong hệ thống thật, việc kiểm tra danh sách nhãn, khóa duy nhất và phiên bản định nghĩa phải được làm trước khi tạo `A`.

### Ô 2 — Tách đúng hai đại lượng bằng slicing

~~~python
sessions = A[:, :, 0]
converted = A[:, :, 1]

print("sessions.shape:", sessions.shape)    # (3, 2)
print("converted.shape:", converted.shape)  # (3, 2)

print(sessions)
# [[120  80]
#  [100 150]
#  [180  70]]

print(converted)
# [[24  8]
#  [20 15]
#  [54  7]]

assert sessions.shape == (3, 2)
assert converted.shape == (3, 2)
assert np.all(sessions >= 0)
assert np.all(converted >= 0)
assert np.all(converted <= sessions)
~~~

Ở mảng hai chiều `sessions`, trục **0** vẫn là ngày, trục **1** vẫn là kênh. Nhưng với `A` ba chiều, trục **2** là loại đại lượng. **Axis được hiểu theo mảng đầu vào của phép toán**, không phải dựa vào tên biến chung.

**Chú ý về view:** slicing cơ bản như `A[:, :, 0]` thường tạo **view** chia sẻ bộ nhớ với `A`. Nếu sửa `sessions[0, 0]`, có thể làm đổi `A`. Khi cần chỉnh độc lập, dùng `A[:, :, 0].copy()`; trong bài giữ dữ liệu nguồn bất biến để mọi phép tính có thể đối soát.

## 4. Cộng theo axis trên mảng 3 chiều

### Ô 3 — Tổng hợp theo kênh, theo ngày và toàn bộ

~~~python
# Cộng qua ngày: còn [channel, metric].
by_channel = A.sum(axis=0)

# Cộng qua kênh: còn [day, metric].
by_day = A.sum(axis=1)

# Cộng qua ngày và kênh: còn [metric].
overall = A.sum(axis=(0, 1))

print("by_channel.shape:", by_channel.shape)  # (2, 2)
print(by_channel)
# [[400  98]
#  [300  30]]

print("by_day.shape:", by_day.shape)          # (3, 2)
print(by_day)
# [[200  32]
#  [250  35]
#  [250  61]]

print("overall.shape:", overall.shape)        # (2,)
print(overall)                                # [700 128]

np.testing.assert_array_equal(
    by_channel, np.array([[400, 98], [300, 30]])
)
np.testing.assert_array_equal(
    by_day, np.array([[200, 32], [250, 35], [250, 61]])
)
np.testing.assert_array_equal(overall, np.array([700, 128]))
~~~

Có thể kiểm tra kết quả bằng phép cộng tay:

| Phân đoạn | Sessions | Converted |
| --- | ---: | ---: |
| Organic, cả 3 ngày | 120 + 100 + 180 = **400** | 24 + 20 + 54 = **98** |
| Paid, cả 3 ngày | 80 + 150 + 70 = **300** | 8 + 15 + 7 = **30** |
| Ngày 01/11, cả hai kênh | 120 + 80 = **200** | 24 + 8 = **32** |
| Ngày 02/11, cả hai kênh | 100 + 150 = **250** | 20 + 15 = **35** |
| Ngày 03/11, cả hai kênh | 180 + 70 = **250** | 54 + 7 = **61** |
| **Tổng toàn bộ** | **700** | **128** |

**Hai phép đối soát bắt buộc:**

\[
\sum_{\text{ngày}} \text{by\_day}
=\sum_{\text{kênh}}\text{by\_channel}
=[700,\ 128].
\]

Nếu tổng theo ngày và tổng theo kênh khác nhau, ít nhất một bước tổng hợp, lọc hoặc định nghĩa đã không nhất quán.

### Phân biệt axis với phần tử được giữ lại

Điều dễ nhầm là câu “tổng hợp theo ngày”:

- Nếu muốn **mỗi ngày một dòng kết quả**, ta **giữ trục ngày** và cộng **trục kênh**, tức `A.sum(axis=1)`.
- Nếu muốn **cộng dồn xuyên suốt các ngày**, ta **loại trục ngày**, tức `A.sum(axis=0)`, kết quả chia theo kênh.

Vì vậy nên nói cụ thể **“giữ chiều nào, cộng trên chiều nào”** thay vì chỉ nói “theo ngày”.

### Ô 4 — Kiểm tra tính bảo toàn khi cộng

~~~python
# Cùng một đại lượng, cộng theo thứ tự nào cũng cho tổng như nhau
# khi dữ liệu là số nguyên không âm và không có giá trị bị thiếu.
total_by_day = by_day.sum(axis=0)
total_by_channel = by_channel.sum(axis=0)

np.testing.assert_array_equal(total_by_day, overall)
np.testing.assert_array_equal(total_by_channel, overall)

# Kiểm tra độc lập trên mảng sessions/converted đã tách.
assert sessions.sum() == 700
assert converted.sum() == 128
np.testing.assert_array_equal(
    sessions.sum(axis=0), np.array([400, 300])
)
np.testing.assert_array_equal(
    sessions.sum(axis=1), np.array([200, 250, 250])
)
~~~

**Không dùng** `A.sum(axis=2)` để tính một KPI. Lệnh này cộng hai loại đại lượng không đồng nhất, tạo mảng:

~~~python
mixed = A.sum(axis=2)
print(mixed.shape)  # (3, 2)
print(mixed)
# [[144  88]
#  [120 165]
#  [234  77]]
~~~

Kết quả có shape hợp lệ, không có lỗi Python, nhưng **144 = 120 phiên + 24 phiên chuyển đổi** không phải chỉ số kinh doanh có nghĩa. Đây là ví dụ rõ nhất rằng **shape đúng chưa đủ; axis phải đúng về nghiệp vụ**.

## 5. Axis âm, nhiều axis và keepdims

NumPy cho phép sử dụng trục âm tính từ cuối:

| Cách viết | Ý nghĩa trên `A.shape == (3, 2, 2)` |
| --- | --- |
| `axis=-1` | Trục 2, tức loại đại lượng |
| `axis=-2` | Trục 1, tức kênh |
| `axis=-3` | Trục 0, tức ngày |
| `axis=(0, 1)` | Cộng đồng thời ngày và kênh; giữ loại đại lượng |
| `keepdims=True` | Giữ chiều đã cộng dưới dạng **kích thước 1** |

### Ô 5 — Shape khi keepdims=True

~~~python
# Cộng qua kênh, nhưng vẫn giữ trục kênh với kích thước 1.
day_totals_3d = A.sum(axis=1, keepdims=True)

# Cộng qua ngày, giữ trục ngày với kích thước 1.
channel_totals_3d = A.sum(axis=0, keepdims=True)

# Cộng ngày và kênh, giữ hai trục này với kích thước 1.
grand_totals_3d = A.sum(axis=(0, 1), keepdims=True)

assert day_totals_3d.shape == (3, 1, 2)
assert channel_totals_3d.shape == (1, 2, 2)
assert grand_totals_3d.shape == (1, 1, 2)

np.testing.assert_array_equal(
    A.sum(axis=-2), A.sum(axis=1)
)
np.testing.assert_array_equal(
    A.sum(axis=(-3, -2)), A.sum(axis=(0, 1))
)
~~~

Với `keepdims=True`, NumPy vẫn giữ **vị trí trục** trong shape, nên thuận tiện khi broadcast tổng hoặc trọng số trở lại mảng gốc. Tuy nhiên, cần xác minh rằng phép toán broadcast đó đúng ý nghĩa.

### Thao tác đổi vị trí trục

Nếu cần thứ tự **kênh × ngày × đại lượng**, không được chỉ sửa tên trục trong tài liệu. Cần chuyển dữ liệu thật sự:

~~~python
A_channel_first = np.transpose(A, axes=(1, 0, 2))

assert A_channel_first.shape == (2, 3, 2)
assert A_channel_first[0, 1, 1] == A[1, 0, 1] == 20

# Bây giờ axis=1 là ngày, không còn là kênh.
np.testing.assert_array_equal(
    A_channel_first.sum(axis=1), by_channel
)
~~~

Sau `transpose`, phép `sum(axis=1)` có kết quả theo **kênh** vì trục ngày hiện nằm ở vị trí 1. **Không thể suy ngữ nghĩa axis chỉ từ con số 0/1/2 mà không biết thứ tự trục của biến hiện tại.**

## 6. Broadcasting: shape tương thích chưa chắc phép tính có nghĩa

Broadcasting cho phép NumPy tính toán giữa các mảng có shape khác nhau nếu các chiều tương ứng tính từ **bên phải** bằng nhau hoặc một bên bằng 1. Đây là cơ chế mạnh, nhưng cũng tạo nhiều lỗi im lặng.

Ví dụ với `sessions.shape == (3, 2)`:

- `sessions.sum(axis=0)` có shape `(2,)`: tổng theo **kênh**. NumPy có thể broadcast mảng này vào `(3, 2)` theo chiều kênh.
- `sessions.sum(axis=1)` có shape `(3,)`: tổng theo **ngày**. Không tự tương thích với `(3, 2)` vì hai chiều cuối là 3 và 2, khác nhau.
- `sessions.sum(axis=1, keepdims=True)` có shape `(3, 1)`: mỗi tổng ngày được broadcast trên hai cột kênh, **đúng ý nghĩa** nếu muốn tỷ trọng kênh trong từng ngày.

### Ô 6 — Tính tỷ trọng phiên mỗi kênh trong cùng ngày

~~~python
# Mỗi ngày có tổng phiên riêng; giữ axis kênh kích thước 1.
sessions_per_day = sessions.sum(axis=1, keepdims=True)

assert sessions.shape == (3, 2)
assert sessions_per_day.shape == (3, 1)

shares = np.divide(
    sessions,
    sessions_per_day,
    out=np.full(sessions.shape, np.nan, dtype=float),
    where=sessions_per_day > 0,
)

print(shares)
# [[0.6        0.4       ]
#  [0.4        0.6       ]
#  [0.72       0.28      ]]

np.testing.assert_allclose(
    shares,
    np.array([[0.6, 0.4], [0.4, 0.6], [0.72, 0.28]])
)
np.testing.assert_allclose(shares.sum(axis=1), [1.0, 1.0, 1.0])
~~~

**Tại sao `where=...`?** Nếu một ngày không có phiên nào, mẫu số bằng 0 và tỷ trọng chưa xác định; biểu diễn là `NaN` (chưa xác định) thay vì tự điền 0 hoặc ∞. Mảng `out` được khởi tạo bằng `np.nan` để phần tử không được phép chia **có giá trị xác định về chính sách xử lý thiếu**, tránh giữ phần tử rác chưa khởi tạo.

### Một phép broadcast có thể chạy nhưng sai nghiệp vụ

~~~python
channel_totals = sessions.sum(axis=0)  # shape (2,): [400, 300]

# Hợp lệ về shape: mỗi dòng ngày được chia theo tổng cả kỳ của kênh.
fraction_of_channel_total = sessions / channel_totals

assert fraction_of_channel_total.shape == (3, 2)
np.testing.assert_allclose(
    fraction_of_channel_total.sum(axis=0), [1.0, 1.0]
)
~~~

Đây là **tỷ trọng đóng góp của mỗi ngày trong tổng phiên của từng kênh**, không phải tỷ trọng kênh trong mỗi ngày như `shares` ở trên. Cùng shape `(3, 2)`, cả hai đều chạy và đều có giá trị 0–1, nhưng trả lời **hai câu hỏi khác nhau**. Muốn diễn giải đúng phải kiểm tra chiều đang được chuẩn hóa.

## 7. Tính tỷ lệ chuyển đổi: ratio of sums, không phải mean of ratios

Tỷ lệ chuyển đổi của một tập phiên được định nghĩa:

\[
r=\frac{\sum \text{converted}}{\sum \text{sessions}},
\]

với mẫu số dương và tử số không vượt mẫu số.

**Đặc biệt:** tỷ lệ toàn kỳ là **tổng tử số / tổng mẫu số**, không phải trung bình số học của các tỷ lệ ngày nếu số phiên mỗi ngày khác nhau.

### Ô 7 — Tỷ lệ ở đúng từng cấp tổng hợp

~~~python
def safe_rate(converted_array, session_array):
    """Chia phần tử tương ứng; trả NaN khi không có phiên."""
    numerator = np.asarray(converted_array, dtype=float)
    denominator = np.asarray(session_array, dtype=float)
    result = np.full(np.broadcast_shapes(
        numerator.shape, denominator.shape
    ), np.nan, dtype=float)
    return np.divide(
        numerator,
        denominator,
        out=result,
        where=denominator > 0,
    )

# Mức ngày × kênh: shape (3, 2).
rate_by_day_channel = safe_rate(converted, sessions)

# Mức ngày: shape (3,).
rate_by_day = safe_rate(by_day[:, 1], by_day[:, 0])

# Mức kênh: shape (2,).
rate_by_channel = safe_rate(by_channel[:, 1], by_channel[:, 0])

# Toàn bộ: scalar numpy 0 chiều.
rate_all = float(safe_rate(overall[1], overall[0]))

np.testing.assert_allclose(
    rate_by_day_channel,
    np.array([[0.20, 0.10], [0.20, 0.10], [0.30, 0.10]])
)
np.testing.assert_allclose(rate_by_day, [0.16, 0.14, 0.244])
np.testing.assert_allclose(rate_by_channel, [0.245, 0.10])
assert abs(rate_all - 128 / 700) < 1e-12

print("Ngày:", np.round(100 * rate_by_day, 2))
# [16.  14.  24.4]
print("Kênh:", np.round(100 * rate_by_channel, 2))
# [24.5 10. ]
print("Toàn bộ:", f"{rate_all:.2%}")  # 18.29%
~~~

**Bảng kết quả:**

| Cấp phân tích | Phiên | Chuyển đổi | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Ngày 01/11 | 200 | 32 | **16,00%** |
| Ngày 02/11 | 250 | 35 | **14,00%** |
| Ngày 03/11 | 250 | 61 | **24,40%** |
| Organic (ba ngày) | 400 | 98 | **24,50%** |
| Paid (ba ngày) | 300 | 30 | **10,00%** |
| **Tất cả phiên** | **700** | **128** | **≈18,29%** |

**Phân biệt các cách tính:**

- Trung bình không trọng số **ba tỷ lệ ngày**: \((16\%+14\%+24{,}4\%)/3 \approx18{,}13\%\). **Không bằng** tỷ lệ toàn kỳ khoảng 18,29% vì ngày có 200 phiên và ngày có 250 phiên không cùng trọng số.
- Trung bình không trọng số **hai tỷ lệ kênh**: \((24{,}5\%+10\%)/2=17{,}25\%\). **Không bằng** tỷ lệ toàn kỳ khoảng 18,29% vì organic có 400 phiên còn paid có 300.
- Tỷ lệ đúng **đã gộp**: \(128/700\approx18{,}29\%\).

Tỷ lệ toàn kỳ cũng có thể là trung bình có trọng số theo mẫu số:

\[
r_{\text{all}}
=\frac{400}{700}\times0{,}245
+\frac{300}{700}\times0{,}10
=\frac{128}{700}.
\]

### Ô 8 — Kiểm chứng sai lệch nếu lấy mean không trọng số

~~~python
wrong_mean_of_daily_rates = rate_by_day.mean()
wrong_mean_of_channel_rates = rate_by_channel.mean()

correct_rate = converted.sum() / sessions.sum()

print(f"Mean rate theo ngày: {wrong_mean_of_daily_rates:.2%}")
print(f"Mean rate theo kênh: {wrong_mean_of_channel_rates:.2%}")
print(f"Ratio of sums: {correct_rate:.2%}")

assert abs(correct_rate - 128 / 700) < 1e-12
assert not np.isclose(wrong_mean_of_daily_rates, correct_rate)
assert not np.isclose(wrong_mean_of_channel_rates, correct_rate)

# Nếu muốn tính từ các tỷ lệ đã gộp theo kênh:
weighted_from_channel = np.average(
    rate_by_channel,
    weights=by_channel[:, 0],
)
assert np.isclose(weighted_from_channel, correct_rate)
~~~

**Vì sao điều này quan trọng cho DATA_ANALYTICS?** Sai cách gộp tỷ lệ có thể đảo kết luận khi tỷ trọng các nhóm biến động. Trước khi phân tích phân khúc, dự báo hay kiểm định, cần chốt **tử số, mẫu số, đơn vị và trọng số** trong metric dictionary. Không điều chỉnh trọng số sau khi nhìn kết quả chỉ để tạo xu hướng mong muốn.

## 8. Đổi shape bằng reshape: bảo toàn số phần tử, không bảo toàn nhãn

`reshape` sắp xếp lại dữ liệu theo thứ tự duyệt phần tử, không tự biết trục nào là ngày/kênh/metric. Ví dụ, `A.reshape(6, 2)` có thể biểu diễn sáu tổ hợp **ngày × kênh** với hai metric nếu dùng thứ tự mặc định phù hợp; nhưng `A.reshape(2, 3, 2)` **không tương đương** `transpose(A, (1, 0, 2))` về ý nghĩa dù cả hai cùng có shape `(2, 3, 2)`.

### Ô 9 — So sánh reshape và transpose

~~~python
flat_rows = A.reshape(-1, 2)
assert flat_rows.shape == (6, 2)
np.testing.assert_array_equal(flat_rows[0], [120, 24])
np.testing.assert_array_equal(flat_rows[1], [80, 8])
np.testing.assert_array_equal(flat_rows[2], [100, 20])

proper_transpose = A.transpose(1, 0, 2)
misleading_reshape = A.reshape(2, 3, 2)

assert proper_transpose.shape == misleading_reshape.shape
assert not np.array_equal(proper_transpose, misleading_reshape)

# Dữ liệu ở [channel=organic, day thứ hai, converted].
assert proper_transpose[0, 1, 1] == 20
assert misleading_reshape[0, 1, 1] == 8
~~~

**Kết luận:** `reshape` chỉ phù hợp khi ta biết cách ánh xạ thứ tự phần tử vào hình dạng mới. `transpose`/`moveaxis` dùng khi muốn **chuyển vị trí các trục giữ nguyên quan hệ phần tử**. Nếu nhãn rất quan trọng, cân nhắc dùng pandas MultiIndex hoặc cấu trúc có nhãn chiều, đồng thời kiểm thử tính nhất quán.

Một kiểm tra hữu ích trước và sau reshape:

~~~python
assert A.size == flat_rows.size
np.testing.assert_array_equal(
    flat_rows.reshape(A.shape), A
)
~~~

Phép này chứng minh khả năng khôi phục theo **cùng thứ tự reshape**, chưa chứng minh một thao tác reshape bất kỳ giữ đúng nhãn ngày/kênh.

## 9. Đối soát NumPy với pandas: axis và groupby

Ở pandas, DataFrame có hai trục:

- `DataFrame.sum(axis=0)`: cộng **theo hàng**, trả một giá trị **cho mỗi cột**.
- `DataFrame.sum(axis=1)`: cộng **theo cột**, trả một giá trị **cho mỗi hàng**.

Tuy nhiên, sau khi đổi mảng 3 chiều thành bảng phẳng có nhãn ngày/kênh, người học thường dùng **`groupby` theo cột nhãn** thay vì dựa vào số trục của mảng gốc. Không nên nghĩ `groupby("day")` tương đương `A.sum(axis=0)`: ở mảng `A`, `axis=0` **loại bỏ chiều ngày**; còn pandas `groupby("day")` **giữ ngày làm nhóm**.

### Ô 10 — Chuyển thành DataFrame có nhãn

~~~python
# Vì A được tạo theo thứ tự [day, channel, metric],
# các cặp day-channel xuất hiện theo thứ tự tích Descartes bên dưới.
index = pd.MultiIndex.from_product(
    [days, channels],
    names=["day", "channel"],
)

df = pd.DataFrame(
    A.reshape(-1, 2),
    index=index,
    columns=["sessions", "converted"],
).reset_index()

print(df.to_string(index=False))

assert df.shape == (6, 4)
assert not df[["day", "channel"]].duplicated().any()
assert df["sessions"].sum() == 700
assert df["converted"].sum() == 128
~~~

**Bảng đầu ra:**

| day | channel | sessions | converted |
| --- | --- | ---: | ---: |
| 2026-11-01 | organic | 120 | 24 |
| 2026-11-01 | paid | 80 | 8 |
| 2026-11-02 | organic | 100 | 20 |
| 2026-11-02 | paid | 150 | 15 |
| 2026-11-03 | organic | 180 | 54 |
| 2026-11-03 | paid | 70 | 7 |

Bước này phụ thuộc **một cách có chủ ý** vào thứ tự `days` rồi `channels` trong khi tạo `A` và trong `MultiIndex.from_product`. Nếu nguồn dữ liệu được sắp xếp khác, không thể `reshape` rồi gán nhãn tùy tiện. Trong dữ liệu thật, nên tạo pivot/groupby theo khóa ngày-kênh rõ ràng rồi `reindex` với thứ tự trục đã xác nhận.

### Ô 11 — GroupBy và đối soát chéo với NumPy

~~~python
pd_by_day = (
    df.groupby("day", sort=False)[["sessions", "converted"]].sum()
)
pd_by_channel = (
    df.groupby("channel", sort=False)[["sessions", "converted"]].sum()
)

# Chỉ định lại thứ tự nhãn trước khi so sánh với ndarray.
pd_by_day = pd_by_day.reindex(days)
pd_by_channel = pd_by_channel.reindex(channels)

np.testing.assert_array_equal(pd_by_day.to_numpy(), by_day)
np.testing.assert_array_equal(pd_by_channel.to_numpy(), by_channel)

# Series tổng cột: tương ứng với [sessions, converted] toàn bộ.
pd_overall = df[["sessions", "converted"]].sum(axis=0)
np.testing.assert_array_equal(
    pd_overall.to_numpy(), overall
)

print("Theo ngày:")
print(pd_by_day)
print("Theo kênh:")
print(pd_by_channel)
~~~

**Cẩn trọng:** `df[["sessions", "converted"]].sum(axis=1)` là phép cộng hai cột **khác đơn vị/ý nghĩa**, tương tự lỗi `A.sum(axis=2)`. pandas có thể tính không lỗi, nhưng kết quả “sessions + converted” không phải KPI có nghĩa. Chỉ dùng `sum(axis=1)` khi những cột thực sự là **các thành phần cộng được** (ví dụ doanh thu theo các sản phẩm, với cùng đơn vị tiền và quy tắc định nghĩa).

### Khi nào nên dùng pandas thay vì mảng thuần?

- Có **nhãn chiều** phong phú, khóa không đều, dữ liệu thiếu nhóm, nhiều biến có kiểu khác nhau → pandas phù hợp cho làm sạch, ghép bảng, `groupby` và đối soát.
- Có khối số học đa chiều đồng nhất, phép toán tuyến tính/vector hóa rõ hình dạng → NumPy thường gọn, nhanh và dễ kiểm soát shape.
- Trong cả hai cách, **đúng cấu trúc dữ liệu và ý nghĩa KPI** vẫn quan trọng hơn chọn thư viện.

## 10. Dữ liệu thiếu và mẫu số bằng 0 không phải hai trạng thái giống nhau

Trong ví dụ, mọi tổ hợp ngày × kênh đều có số phiên dương. Với dữ liệu thật, cần phân biệt:

1. **Đã đo và không có phiên**: sessions = 0, converted = 0, tỷ lệ chuyển đổi không xác định do mẫu số bằng 0.
2. **Không có bản ghi vì hệ thống chưa nhận dữ liệu**: chưa biết sessions và converted; không tự thay bằng 0.
3. **Có phiên nhưng mất kết quả chuyển đổi**: sessions có thể biết, converted thiếu; tính tỷ lệ như thể converted = 0 làm lệch kết quả xuống.
4. **Dữ liệu đủ nhưng một nhóm không xuất hiện theo định nghĩa**: cần xác định đây là số 0 thật hay tập nhóm không thuộc phạm vi.

### Ô 12 — Chia an toàn khi một nhóm không có phiên

~~~python
example_sessions = np.array([[10, 0], [20, 5]])
example_converted = np.array([[2, 0], [4, 1]])

rates = safe_rate(example_converted, example_sessions)

np.testing.assert_allclose(rates[0, 0], 0.2)
assert np.isnan(rates[0, 1])
np.testing.assert_allclose(rates[1, :], [0.2, 0.2])

print(rates)
# [[0.2 nan]
#  [0.2 0.2]]
~~~

Nếu mảng có `np.nan`, `np.sum` thường cho `nan` ở phần tổng có dữ liệu thiếu; `np.nansum` bỏ qua `nan`. **Việc bỏ qua không chứng minh giá trị thiếu bằng 0** hoặc tập đối tượng đầy đủ. Trong báo cáo cần tính thêm số giá trị thiếu, tỷ lệ bao phủ và quy tắc có cho phép cộng phần quan sát hay không.

### Dtype, số nguyên lớn và độ chính xác

- `dtype=np.int64` giúp đếm phiên/đơn với độ chính xác số nguyên trong giới hạn kiểu, nhưng phép nhân/tổng trên số nguyên cực lớn vẫn có nguy cơ **overflow**; cần kiểm tra độ lớn đầu vào.
- Tỷ lệ phải tính bằng phép chia ra số thực; cách làm trong bài dùng `np.divide` với mảng float.
- Không nên làm tròn số trung gian trước khi cộng hoặc so sánh ngưỡng. Chỉ làm tròn ở lớp trình bày.
- Với tiền tệ cần chính xác đến đơn vị nhỏ, dùng kiểu số nguyên theo đơn vị quy ước hoặc số thập phân phù hợp; tránh tích lũy sai số của float cho kế toán.

## 11. Quy trình kiểm tra shape và axis trước khi tin kết quả

Một chuỗi kiểm tra ngắn, có thể tái sử dụng:

1. **Viết hợp đồng chiều:** shape mong đợi và tên từng axis, thứ tự nhãn của ngày/kênh/metric.
2. **Xác nhận đầu vào:** `ndim`, `shape`, `dtype`, tập giá trị hợp lệ, null, số phần tử, unique keys ở dữ liệu nguồn.
3. **Mô tả ý nghĩa thao tác:** trước khi tính `sum(axis=k)`, nói rõ **trục bị cộng** và **trục được giữ**.
4. **Khẳng định shape đầu ra:** đặt `assert result.shape == (...)` ngay sau phép tổng hợp.
5. **Kiểm tra vài ô bằng tay:** ví dụ organic 400/98 và ngày 03/11 là 250/61.
6. **Đối soát bảo toàn:** tổng theo ngày bằng tổng theo kênh bằng tổng toàn bộ, theo đúng metric.
7. **Chốt tỷ lệ từ count:** cộng tử số/mẫu số ở cùng phạm vi rồi mới chia, dùng quy tắc mẫu số 0/thiếu dữ liệu rõ ràng.
8. **Đối chiếu độc lập:** có thể dùng pandas `groupby` trên bảng có nhãn để phát hiện nhầm trục.
9. **Giải thích giới hạn:** kết quả mô tả không tự chứng minh nguyên nhân hoặc khả năng suy rộng.

### Ô 13 — Hàm kiểm tra có thể tái sử dụng trong notebook

~~~python
def validate_daily_channel_metrics(values, n_days, n_channels):
    arr = np.asarray(values)

    assert arr.ndim == 3, "Cần [day, channel, metric]"
    assert arr.shape == (n_days, n_channels, 2)
    assert np.issubdtype(arr.dtype, np.integer)
    assert np.all(arr >= 0), "Không chấp nhận số đếm âm"
    assert np.all(
        arr[:, :, 1] <= arr[:, :, 0]
    ), "Số phiên chuyển đổi không thể nhiều hơn tổng phiên"

    daily = arr.sum(axis=1)
    channel = arr.sum(axis=0)
    total = arr.sum(axis=(0, 1))

    assert daily.shape == (n_days, 2)
    assert channel.shape == (n_channels, 2)
    assert total.shape == (2,)

    np.testing.assert_array_equal(daily.sum(axis=0), total)
    np.testing.assert_array_equal(channel.sum(axis=0), total)
    return daily, channel, total

checked_day, checked_channel, checked_overall = (
    validate_daily_channel_metrics(
        A,
        n_days=len(days),
        n_channels=len(channels),
    )
)

np.testing.assert_array_equal(checked_day, by_day)
np.testing.assert_array_equal(checked_channel, by_channel)
np.testing.assert_array_equal(checked_overall, overall)
print("PASS: đúng shape, đúng đại lượng và tổng bảo toàn.")
~~~

**Giới hạn của kiểm tra:** nếu dữ liệu bị đảo trục nhưng hai trục tình cờ có cùng kích thước, một số assert shape vẫn có thể PASS. Muốn bảo vệ ý nghĩa, phải đối soát nhãn và một vài tọa độ có kết quả biết trước, hoặc giữ dữ liệu trong cấu trúc có tên trục, không chỉ mảng số.

## 12. Sai lầm thường gặp

| Sai lầm | Triệu chứng | Cách khắc phục |
| --- | --- | --- |
| Nghĩ `axis=0` là “trả ra số theo ngày” | Nhận shape kênh × metric | Nhớ `axis=0` **loại trục ngày**, không giữ nó |
| Cộng `axis=2` rồi gọi số KPI | Cộng sessions + converted | Tách metric hoặc chọn rõ cột trước khi tính |
| Chỉ xem shape mà không xem nhãn | Kết quả giống kích thước nhưng bị gán sai ngày/kênh | Lưu bản đồ trục, kiểm tra tọa độ có nhãn |
| Dùng `reshape` như `transpose` | Shape đúng nhưng dữ liệu bị tráo nhãn | Dùng `transpose`/`moveaxis` khi đổi vị trí trục |
| Broadcasting theo tổng sai chiều | Tỷ trọng ngày trong kênh bị gọi là tỷ trọng kênh trong ngày | Chỉ rõ mẫu số, dùng `keepdims` và kiểm tra tổng các tỷ trọng |
| Trung bình các tỷ lệ sau phân nhóm | KPI chung lệch so với tỷ lệ count tổng | Tính ratio of sums hoặc weighted mean có trọng số mẫu số |
| Chia cho zero | `inf`/`nan` không được kiểm soát | `np.divide(..., where=..., out=...)`, chính sách “không xác định” |
| Dùng `np.nansum` để che phần thiếu | Tổng trông hợp lệ nhưng không đủ dữ liệu | Báo cáo missingness và phạm vi quan sát |
| Thay đổi một view sau slicing | Mảng gốc bị sửa ngoài ý muốn | Dùng `copy()` khi cần độc lập, kiểm tra tính bất biến |
| Không đối soát với bảng có nhãn | Khó phát hiện trục sai vì dữ liệu thuần số | So với pandas GroupBy theo ngày/kênh có khóa tường minh |
| Khẳng định chênh lệch kênh là tác động | Đưa ra quyết định không có bằng chứng nhân quả | Ghi mô tả là mô tả; kiểm định/thiết kế phù hợp khi cần |

## 13. Bài tập tự thực hành

**Bài 1 — Dự đoán shape, không chạy trước.** Với mảng `A.shape == (3, 2, 2)` ở bài, hãy cho biết shape của:

- `A.sum(axis=0)`;
- `A.sum(axis=1, keepdims=True)`;
- `A.sum(axis=(0, 1))`;
- `A[:, :, 0]`;
- `A.transpose(1, 0, 2)`.

Đồng thời diễn giải mỗi trục của đầu ra.

**Bài 2 — Phép cộng theo ý nghĩa.** Người quản lý yêu cầu “số phiên và số chuyển đổi **cho từng ngày**, cộng tất cả kênh”. Nên dùng `axis` nào? Kết quả của ngày 03/11 là bao nhiêu?

**Bài 3 — Kiểm định tỷ lệ tổng.** Một người lấy trung bình 16%, 14% và 24,4% rồi báo tỷ lệ toàn kỳ. Hãy giải thích vì sao không đúng và tính lại bằng tổng tử số/mẫu số.

**Bài 4 — Phân đoạn và broadcasting.** Viết mảng tỷ trọng **organic và paid trong tổng phiên của từng ngày**. Những tổng nào phải bằng 1? Vì sao `sessions / sessions.sum(axis=0)` trả lời câu hỏi khác?

**Bài 5 — Reshape và dữ liệu thiếu.** Nếu `A` được chuyển thành shape `(2, 3, 2)` bằng `reshape`, có được gọi trục 0 là kênh và trục 1 là ngày không? Nếu một ngày paid có sessions = 0 và converted = 0, nên điền tỷ lệ chuyển đổi bằng số nào?

**Bài 6 — Đối soát pandas.** Tạo DataFrame với các cột `day`, `channel`, `sessions`, `converted`. Dùng `groupby` so số tổng ngày và kênh với các mảng NumPy. Tại sao việc gắn nhãn trước khi groupby giúp phát hiện lỗi?

### Đáp án tự đối chiếu

1. **Bài 1:** `(2, 2)` (kênh × metric); `(3, 1, 2)` (ngày × trục kênh kích thước 1 × metric); `(2,)` (metric); `(3, 2)` (ngày × kênh); `(2, 3, 2)` (kênh × ngày × metric).
2. **Bài 2:** `A.sum(axis=1)`, vì cần **cộng qua kênh nhưng giữ ngày**. Ngày 03/11 có **250 phiên, 61 phiên chuyển đổi**.
3. **Bài 3:** Trung bình không trọng số khoảng **18,13%**; tỷ lệ đúng là \(128/700\approx18{,}29\%\). Các ngày có 200, 250 và 250 phiên nên trọng số khác nhau.
4. **Bài 4:** `[[0.6,0.4],[0.4,0.6],[0.72,0.28]]`, **tổng theo cột kênh trong từng ngày** là 1, tức `shares.sum(axis=1)` bằng `[1,1,1]`. Chuẩn hóa theo tổng kênh `axis=0` tạo tỷ trọng **đóng góp của ngày trong mỗi kênh**, không phải tỷ trọng kênh trong ngày.
5. **Bài 5:** **Không**, `reshape` không tự hoán vị trục theo nhãn; dùng `transpose` và kiểm chứng tọa độ. Tỷ lệ khi mẫu số bằng 0 là **không xác định** (ví dụ NaN), không tự điền 0.
6. **Bài 6:** `groupby("day")` cho `[[200,32],[250,35],[250,61]]`; `groupby("channel")` cho organic `[400,98]`, paid `[300,30]`. Nhãn cho phép đối chiếu **đúng tên ngày/kênh**, không chỉ đúng shape hay tổng chung.

## Ghi nhớ

- **Trục nào được nêu trong `axis` là trục bị rút gọn**, trừ khi dùng `keepdims=True` để giữ kích thước 1.
- **Shape chỉ mô tả kích thước; ý nghĩa nằm ở nhãn trục.** Kiểm tra thứ tự trục trước và sau slicing, transpose, reshape.
- **Cùng một shape không có nghĩa cùng một đại lượng**: đừng cộng sessions với converted hoặc áp broadcast sai mẫu số.
- **Tỷ lệ tổng phải tính trên tổng tử số và tổng mẫu số**, không mặc định trung bình các tỷ lệ con.
- **Luôn đối soát** tổng theo ngày, theo kênh, toàn bộ và qua một biểu diễn có nhãn như pandas; xử lý rõ dữ liệu thiếu và mẫu số 0.
- **Kết quả mô tả cần giới hạn suy luận**: chênh lệch giữa các kênh không tự chứng minh quan hệ nhân quả hoặc bảo đảm dự báo tốt.

Trong DATA_ANALYTICS, thói quen kiểm tra **shape → ý nghĩa axis → tổng bảo toàn → tỷ lệ đúng mẫu số → giới hạn kết luận** là hàng rào quan trọng trước khi chuyển dữ liệu sang phân khúc, kiểm định giả thuyết hoặc dự báo.
