# Phát hiện lỗi broadcasting khi mảng tương thích nhưng ghép sai chiều

Trong **Data Analytics**, NumPy và pandas giúp tính toán trên hàng nghìn hay hàng triệu bản ghi mà không phải lặp từng dòng. Nhưng một phép nhân **chạy được, không báo lỗi** không chứng minh rằng các hệ số đã được áp cho đúng khách hàng, kênh bán hoặc thời điểm. Hai mảng có hình dạng tương thích có thể **broadcast** theo chiều khác với ý định nghiệp vụ, tạo ra kết quả số học hợp lệ nhưng sai KPI, phân khúc và dự báo.

Ví dụ, nhóm phân tích có ma trận giá trị giao dịch theo **khách hàng × kênh** và vector chiết khấu **theo khách hàng**. Nếu số khách và số kênh tình cờ bằng nhau, NumPy có thể nhân vector đó **theo cột kênh**, thay vì **theo hàng khách**, mà không cảnh báo.

Bài thuộc chương **NumPy và pandas nâng cao** này hướng dẫn cách phát hiện lỗi **broadcasting tương thích về shape nhưng sai về ngữ nghĩa trục**, kiểm chứng bằng Python và ngăn sai lệch trước khi chuyển kết quả sang báo cáo kinh doanh.

> Mọi mã khách, dữ kiện và tỷ lệ ở đây là **giả định học tập**. Đơn vị tiền trong tình huống xuyên suốt là **nghìn VND**, không phải VND.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích quy tắc broadcasting của NumPy và cách các chiều được căn **từ phải sang trái**.
2. Phân biệt **shape tương thích**, **shape đầu ra đúng** và **phép ghép đúng theo ngữ nghĩa trục**.
3. Phát hiện lỗi im lặng với ma trận vuông, vector hàng/cột, và dữ liệu pandas bị mất nhãn khi gọi `.to_numpy()`.
4. Sử dụng `[:, None]`, `[None, :]`, `reshape`, `axis` và phép căn nhãn của pandas để thể hiện chủ đích.
5. Xây dựng kiểm tra bằng shape, khóa, bất biến nghiệp vụ, ví dụ tính tay và tổng đối chiếu.
6. Giải thích tác động của lỗi broadcasting lên số tổng, KPI và quyết định kinh doanh.

## 2. Quy tắc broadcasting: phép toán nào chạy được?

**Broadcasting** cho phép NumPy thực hiện phép toán theo phần tử giữa những mảng có số chiều hoặc kích thước khác nhau mà không nhất thiết sao chép toàn bộ dữ liệu trung gian.

Để kiểm tra tương thích, NumPy căn các chiều **từ phải sang trái**. Ở mỗi vị trí, hai chiều tương thích nếu kích thước **bằng nhau** hoặc **một trong hai bằng 1**; mảng ít chiều hơn được xem như có các chiều kích thước **1 ở phía trái**. Kích thước đầu ra ở mỗi chiều là kích thước lớn hơn.

| Shape trái | Shape phải | Shape đầu ra | Ý nghĩa của phép trải |
| --- | --- | --- | --- |
| `(4, 3)` | `(3,)` | `(4, 3)` | Ba hệ số được áp theo **ba cột** của mỗi hàng. |
| `(4, 3)` | `(4, 1)` | `(4, 3)` | Bốn hệ số được áp theo **bốn hàng**, trải qua các cột. |
| `(4, 3)` | `(1, 3)` | `(4, 3)` | Ba hệ số được áp theo cột. |
| `(4, 3)` | `(4,)` | **Lỗi** | Kích thước cuối 3 và 4 không tương thích. |
| `(3, 3)` | `(3,)` | `(3, 3)` | Phép toán **chạy được** và áp theo cột, dù vector có thể mang ý nghĩa theo hàng. |
| `(3, 1)` | `(3,)` | `(3, 3)` | Tạo mọi cặp hàng × phần tử vector, có thể vượt ý định ban đầu. |
| `(2, 3, 4)` | `(4,)` | `(2, 3, 4)` | Hệ số được áp theo trục cuối (4 phần tử). |

Ví dụ:

~~~python
import numpy as np

matrix = np.zeros((4, 3))
column_factor = np.array([1, 2, 3])        # (3,)
row_factor = np.array([10, 20, 30, 40])     # (4,)

print((matrix + column_factor).shape)        # (4, 3)
print((matrix + row_factor[:, None]).shape)  # (4, 3)

# matrix + row_factor -> ValueError: (4, 3) và (4,) không tương thích.
~~~

**Giới hạn cốt lõi:** NumPy biết độ dài các trục nhưng **không biết** trục số 0 là khách hàng, trục số 1 là kênh, hay vector chứa hệ số cho đối tượng nào. Tính tương thích kỹ thuật **không bảo đảm phép ghép đúng nghĩa**.

## 3. Tình huống kinh doanh: ma trận 3 × 3 có lỗi mà không báo lỗi

Giả sử ma trận `gmv` có **mỗi hàng là một khách hàng** (`C01`, `C02`, `C03`), **mỗi cột là một kênh** (`web`, `app`, `partner`). Mỗi ô là giá trị giao dịch theo đơn vị **nghìn VND**. Vector `discount_by_customer` có **một tỷ lệ chiết khấu cho mỗi khách**, áp đồng nhất trên tất cả các kênh của khách đó.

| Khách hàng | web | app | partner | Chiết khấu của khách |
| --- | ---: | ---: | ---: | ---: |
| C01 | 100 | 200 | 300 | 10% |
| C02 | 150 | 250 | 350 | 20% |
| C03 | 80 | 120 | 160 | 30% |

Mục tiêu cần tính:

\[
\mathrm{net}_{i,j}=\mathrm{gmv}_{i,j}(1-d_i),
\]

với \(i\) chỉ **khách hàng**, \(j\) chỉ **kênh**, \(d_i\) là tỷ lệ của **chính khách i**. Hệ số cần trải qua các **cột** nhưng vẫn gắn với đúng **hàng**.

### 3.1. Phép tính sai chiều nhưng hợp lệ về shape

~~~python
import numpy as np

gmv = np.array([
    [100., 200., 300.],  # C01
    [150., 250., 350.],  # C02
    [ 80., 120., 160.],  # C03
])
discount_by_customer = np.array([0.10, 0.20, 0.30])

print(gmv.shape)                   # (3, 3)
print(discount_by_customer.shape)  # (3,)

wrong = gmv * (1 - discount_by_customer)
print(wrong.shape)                 # (3, 3), không báo lỗi
print(wrong)
# [[ 90. 160. 210.]
#  [135. 200. 245.]
#  [ 72.  96. 112.]]
~~~

Vì shape `(3,)` được căn vào **chiều cuối** của `(3, 3)`, NumPy áp **10% cho toàn bộ cột web**, **20% cho cột app** và **30% cho cột partner**. Ý định lại là áp **10% cho C01**, **20% cho C02**, **30% cho C03**.

Lỗi khó thấy vì chương trình không báo `ValueError`, shape đầu ra vẫn là `(3, 3)`, không có `NaN`, các giá trị đều dương và một vài ô (như `C01/web` hay `C02/app`) tình cờ trùng với kết quả đúng.

### 3.2. Phép tính đúng: thêm chiều đơn vị theo cột

~~~python
correct = gmv * (1 - discount_by_customer)[:, None]
# Tương đương:
# correct = gmv * (1 - discount_by_customer).reshape(3, 1)

print((1 - discount_by_customer)[:, None].shape)  # (3, 1)
print(correct)
# [[ 90. 180. 270.]
#  [120. 200. 280.]
#  [ 56.  84. 112.]]
~~~

`[:, None]` (tương đương `[:, np.newaxis]`) biến vector `(3,)` thành `(3, 1)`: **một hệ số mỗi hàng**, và hệ số được trải qua ba cột của hàng đó.

| Khách | Tổng gốc (nghìn VND) | Tổng sai chiều | Tổng đúng chiều |
| --- | ---: | ---: | ---: |
| C01 | 600 | 460 | **540** |
| C02 | 750 | 580 | **600** |
| C03 | 360 | 280 | **252** |
| **Tổng** | **1.710** | **1.320** | **1.392** |

Vì vậy, cách broadcast sai làm tổng giá trị sau chiết khấu **thấp hơn 72 nghìn VND** so với tính đúng: **1.320** thay vì **1.392 nghìn VND**. Chênh lệch phát sinh từ phép tính, không phải thay đổi thật trong kinh doanh.

### 3.3. Kiểm tra shape chưa đủ: cần bất biến nghiệp vụ

~~~python
expected = np.array([
    [ 90., 180., 270.],
    [120., 200., 280.],
    [ 56.,  84., 112.],
])

np.testing.assert_allclose(correct, expected)
assert correct.shape == gmv.shape
assert wrong.shape == gmv.shape       # PASS, dù sai!
assert not np.allclose(wrong, expected)

# Bất biến theo khách: tổng sau chiết khấu phải bằng
# tổng gốc theo hàng nhân tỷ lệ của chính khách.
expected_customer_totals = (
    gmv.sum(axis=1) * (1 - discount_by_customer)
)
np.testing.assert_allclose(
    correct.sum(axis=1), expected_customer_totals
)
assert not np.allclose(
    wrong.sum(axis=1), expected_customer_totals
)

print(gmv.sum())      # 1710.0 nghìn VND
print(wrong.sum())    # 1320.0 nghìn VND
print(correct.sum())  # 1392.0 nghìn VND
~~~

Trong NumPy, `sum(axis=1)` cộng **qua các cột**, trả một giá trị **cho mỗi hàng khách**; `sum(axis=0)` cộng **qua các hàng**, trả một giá trị **cho mỗi cột kênh**. Phép kiểm tra dựa trên **tổng của từng khách** có khả năng phát hiện sai chiều tốt hơn một kiểm tra shape hoặc kiểm tra tổng chung đơn thuần.

Một bất biến đáng tin phải dựa trên **định nghĩa nghiệp vụ** hoặc kết quả đối chiếu độc lập, không chỉ sao chép lại cùng công thức bị nghi ngờ sang một dòng mã khác.

## 4. Bẫy thứ hai: hai vector vô tình tạo ma trận n × n

Broadcasting còn có thể tăng số chiều và số phần tử ngoài dự kiến. Ví dụ có ba khách với điểm gốc và mức cộng riêng:

~~~python
base_score = np.array([10, 20, 30]).reshape(3, 1)  # (3, 1)
adjustment = np.array([1, 2, 3])                     # (3,)

accidental = base_score + adjustment
print(accidental.shape)  # (3, 3)
print(accidental)
# [[11 12 13]
#  [21 22 23]
#  [31 32 33]]

correct_score = base_score + adjustment[:, None]
print(correct_score.shape)  # (3, 1)
print(correct_score[:, 0])  # [11 22 33]
~~~

Người phân tích mong **ba kết quả** `[11, 22, 33]` nhưng tạo ra **chín giá trị**, vì mỗi điểm gốc được cộng với **mọi** mức điều chỉnh. Với shape `(100_000, 1)` và `(100_000,)`, đầu ra có thể trở thành `(100_000, 100_000)` gồm **10 tỷ phần tử**; mảng `float64` như vậy cần khoảng **80 GB** chỉ cho dữ liệu kết quả.

Đó vừa là **lỗi số liệu**, vừa là **rủi ro bộ nhớ**. Khi dùng broadcasting, phải dự đoán **shape đầu ra và số phần tử** trước phép tính.

## 5. Đặt chiều theo đúng đối tượng

Với ma trận `(n_customers, n_channels)`:

| Hệ số muốn áp | Shape ban đầu | Shape chủ đích | Cách mở rộng |
| --- | --- | --- | --- |
| Theo **khách/hàng** | `(n_customers,)` | `(n_customers, 1)` | `factor[:, None]` |
| Theo **kênh/cột** | `(n_channels,)` | `(1, n_channels)` | `factor[None, :]` |
| Riêng từng ô | `(n_customers, n_channels)` | Giữ nguyên | `factor_matrix` |
| Chung cho tất cả | Scalar | Không cần mở rộng | `scalar` |

Trong tình huống cần áp hệ số theo kênh, ví dụ:

~~~python
channel_factor = np.array([0.90, 0.95, 0.80])
correct_by_channel = gmv * channel_factor[None, :]

assert correct_by_channel.shape == (3, 3)
np.testing.assert_allclose(
    correct_by_channel,
    gmv * channel_factor  # Lúc này vector đúng là theo cột.
)
~~~

Hai phép toán mở rộng chiều theo hàng và theo cột có thể **cùng cho một shape đầu ra**, nhưng trả lời các câu hỏi khác nhau.

Với tensor ba chiều `(batch, time, features)`, hệ số theo `features` có thể có shape `(features,)`, theo `batch` cần `(batch, 1, 1)`, và theo `time` cần `(1, time, 1)`. Khi các kích thước trục trùng nhau, càng phải ghi rõ tên trục thay vì chỉ nhìn shape.

## 6. pandas: căn nhãn có thể bảo vệ, nhưng cần chỉ đúng trục

`pandas.DataFrame` có **index** và **columns**, còn `Series` có **index**. Một phép toán giữa DataFrame và Series có thể **căn theo nhãn** thay vì chỉ theo vị trí. Tính năng này hữu ích để tránh áp tỷ lệ của khách A cho khách B, nhưng vẫn có nguy cơ sai nếu không chỉ rõ `axis`.

### 6.1. Gắn tên cho trục và nhân theo index khách

~~~python
import pandas as pd
import numpy as np

df = pd.DataFrame(
    [
        [100., 200., 300.],
        [150., 250., 350.],
        [ 80., 120., 160.],
    ],
    index=pd.Index(
        ["C01", "C02", "C03"],
        name="customer_id",
    ),
    columns=["web", "app", "partner"],
)

# Cố tình sắp Series khác thứ tự hàng của df.
customer_rate = pd.Series(
    {"C03": 0.30, "C01": 0.10, "C02": 0.20},
    name="discount_rate",
)

correct_df = df.mul(1 - customer_rate, axis="index")
print(correct_df)
#               web    app  partner
# customer_id
# C01          90.0  180.0    270.0
# C02         120.0  200.0    280.0
# C03          56.0   84.0    112.0

np.testing.assert_allclose(
    correct_df.to_numpy(),
    np.array([
        [ 90., 180., 270.],
        [120., 200., 280.],
        [ 56.,  84., 112.],
    ]),
)
~~~

`DataFrame.mul(Series, axis="index")` căn Series theo **nhãn của hàng**, nên dù tỷ lệ được lưu theo thứ tự `C03, C01, C02`, pandas vẫn áp đúng tỷ lệ cho từng khách.

**Phân biệt cách dùng `axis`:** với `.mul(..., axis="index")`, `axis` chỉ **trục mà Series phải được căn nhãn**. Còn `df.sum(axis=1)` có nghĩa **cộng theo chiều cột để cho một tổng mỗi hàng**. Cần đọc ngữ nghĩa của phương thức, không suy diễn từ cùng một con số `axis`.

### 6.2. Lỗi pandas mặc định căn Series theo cột

~~~python
df_numeric = pd.DataFrame(gmv)  # Cả index và columns: 0, 1, 2.
numeric_rate = pd.Series([0.10, 0.20, 0.30])

wrong_pd = df_numeric.mul(1 - numeric_rate)
correct_pd = df_numeric.mul(1 - numeric_rate, axis="index")

print(wrong_pd.to_numpy().sum())    # 1320.0
print(correct_pd.to_numpy().sum())  # 1392.0
~~~

Mặc định `DataFrame.mul(Series)` căn Series **theo các cột**. Vì cả nhãn hàng và cột tình cờ là `0, 1, 2`, thao tác sai **không sinh NaN và không báo lỗi**. Nếu cột được đặt tên `web`, `app`, `partner` còn Series có nhãn `C01`, `C02`, `C03`, phép căn mặc định có thể tạo các cột không khớp với NaN, dễ nhận ra hơn. Nhưng **không thấy NaN** không có nghĩa phép ghép chắc chắn đúng.

### 6.3. `.to_numpy()` bỏ nhãn và dùng thứ tự vị trí

~~~python
# customer_rate có thứ tự C03, C01, C02.
bad_positional = (
    df.to_numpy()
    * (1 - customer_rate.to_numpy())[:, None]
)

assert bad_positional.shape == df.shape  # Hợp lệ nhưng sai khách.
assert not np.allclose(
    bad_positional, correct_df.to_numpy()
)

# Bắt buộc căn nhãn về thứ tự hàng trước khi đổi sang NumPy.
aligned_rate = customer_rate.reindex(df.index)
assert aligned_rate.notna().all()

safe_numpy = df.to_numpy() * (
    1 - aligned_rate.to_numpy()
)[:, None]
np.testing.assert_allclose(
    safe_numpy, correct_df.to_numpy()
)
~~~

`to_numpy()` **không mang theo customer_id**. Hai mảng có cùng shape vẫn có thể ứng với hai thứ tự khách khác nhau. Do vậy, cần căn về **cùng khóa và thứ tự** trước khi đổi sang positional array.

### 6.4. Một hàm pandas có kiểm tra khóa

~~~python
def apply_discount_labeled(
    frame: pd.DataFrame,
    rate: pd.Series,
) -> pd.DataFrame:
    if not frame.index.is_unique or not rate.index.is_unique:
        raise ValueError("customer_id phai duy nhat")
    if not frame.index.difference(rate.index).empty:
        raise ValueError("thieu ty le cho customer_id")
    if not rate.index.difference(frame.index).empty:
        raise ValueError("thua customer_id ngoai pham vi")

    ordered = rate.reindex(frame.index)
    if ordered.isna().any():
        raise ValueError("ty le bi thieu")
    values = ordered.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("ty le khong huu han")
    if not ordered.between(0, 1).all():
        raise ValueError("ty le phai nam trong [0, 1]")

    result = frame.mul(1 - ordered, axis="index")
    assert result.index.equals(frame.index)
    assert result.columns.equals(frame.columns)
    return result


checked = apply_discount_labeled(df, customer_rate)
np.testing.assert_allclose(
    checked.to_numpy(), correct_df.to_numpy()
)
~~~

Hàm này phù hợp với giả định **một tỷ lệ/khách cho cùng một kỳ**. Trong hệ thống thật còn phải kiểm tra **đơn vị, kiểu dữ liệu, thời điểm hiệu lực, nguồn tỷ lệ và các cập nhật lịch sử**. Nếu khách có tỷ lệ khác nhau qua từng ngày, chỉ căn theo customer_id là chưa đủ: cần thêm khóa thời gian phù hợp.

## 7. Viết hợp đồng shape trong NumPy: cần thiết nhưng chưa đủ

Không phải dữ liệu nào cũng có nhãn. Với NumPy thuần, hãy biến các giả định về trục thành kiểm tra:

~~~python
import numpy as np


def apply_customer_discount(values_input, discounts_input):
    values = np.asarray(values_input, dtype=float)
    discounts = np.asarray(discounts_input, dtype=float)

    if values.ndim != 2:
        raise ValueError("matrix phai la (customer, channel)")
    if discounts.ndim != 1:
        raise ValueError("discount phai la vector 1D")
    if values.shape[0] != discounts.shape[0]:
        raise ValueError("so he so phai bang so customer")
    if not np.isfinite(values).all():
        raise ValueError("matrix chua NaN hoac infinity")
    if not np.isfinite(discounts).all():
        raise ValueError("discount chua NaN hoac infinity")
    if ((discounts < 0) | (discounts > 1)).any():
        raise ValueError("discount nam ngoai [0, 1]")

    result = values * (1 - discounts)[:, np.newaxis]
    if result.shape != values.shape:
        raise AssertionError("shape ket qua sai")
    return result


checked_numpy = apply_customer_discount(
    gmv, discount_by_customer
)
np.testing.assert_allclose(checked_numpy, correct)
~~~

Điểm giới hạn: khi ma trận vuông `(3, 3)`, nếu người gọi vô tình truyền **tỷ lệ theo kênh** cũng dài 3 vào tham số tỷ lệ theo khách, các kiểm tra `ndim` và độ dài vẫn có thể PASS. Muốn đảm bảo mạnh hơn phải dùng **nhãn customer_id**, hợp đồng nguồn rõ ràng và đối chiếu số liệu theo khách.

### 7.1. `np.broadcast_shapes` kiểm tra hình dạng, không kiểm tra ngữ nghĩa

~~~python
print(np.broadcast_shapes((3, 3), (3,)))    # (3, 3)
print(np.broadcast_shapes((3, 3), (3, 1)))  # (3, 3)
print(np.broadcast_shapes((3, 1), (3,)))    # (3, 3)
~~~

Hàm giúp dự đoán shape trước phép toán, hữu ích để chặn đầu ra quá lớn. Nhưng ba ví dụ đều cho shape hợp lệ và **không chứng minh hệ số đã áp đúng khách**. Tránh dùng `np.resize`, `np.tile` hoặc ép `reshape` tùy tiện chỉ để làm các kích thước “vừa nhau”; có thể lặp hoặc sắp dữ liệu theo thứ tự không có căn cứ nghiệp vụ.

## 8. Quy trình phát hiện lỗi broadcasting im lặng

### Bước 1 — Viết rõ ý nghĩa và thứ tự trục

| Biến | Grain | Shape | Thứ tự và đơn vị |
| --- | --- | --- | --- |
| `gmv` | Khách × kênh | `(3, 3)` | Hàng C01, C02, C03; cột web, app, partner; nghìn VND. |
| `discount_by_customer` | Một tỷ lệ/khách | `(3,)` | C01=10%, C02=20%, C03=30%. |
| `net` | Khách × kênh | `(3, 3)` | Mỗi hàng dùng tỷ lệ của **chính khách đó**. |

Nếu nguồn thực có khách thêm/bớt hoặc thứ tự thay đổi do `sort_values`, JOIN hay `groupby`, **độ dài vector bằng nhau không đảm bảo cùng người**.

### Bước 2 — Kiểm tra chiều và shape trước khi tính

Kiểm tra `ndim`, độ dài trục liên quan, shape đầu ra kỳ vọng và số phần tử tối đa. Ưu tiên viết mở rộng chiều có chủ đích. Với phép `(n, m) * (n,)`, nếu `n != m` NumPy thường báo lỗi; nếu `n == m`, phép toán có thể **chạy nhưng theo chiều cuối**. Không “sửa lỗi” bằng cách cắt vector hoặc lặp dữ liệu cho vừa shape.

### Bước 3 — Căn khóa trước khi chuyển sang mảng

Kiểm tra khóa **không thiếu, không thừa, không trùng**; dữ liệu đang theo thứ tự hàng hay cột; có bị đảo trục bởi `.T`, `transpose`, `pivot` hay không. Với pandas, dùng nhãn và `axis="index"` hoặc `axis="columns"` rõ ràng. Nếu phải gọi `.to_numpy()`, căn Series về đúng index/columns của DataFrame trước.

### Bước 4 — Tạo bộ thử có thể phân biệt hai chiều

Nếu cả ba tỷ lệ cùng là 10%, áp theo hàng hoặc cột có thể ra cùng kết quả, khiến kiểm thử **không phát hiện lỗi**. Hãy dùng tỷ lệ **10%, 20%, 30%**, các giá trị khác nhau theo hàng và cột, rồi kiểm tra:

1. **C01/app:** đúng `200 × 0,9 = 180`, không phải 160.
2. **C02/web:** đúng `150 × 0,8 = 120`, không phải 135.
3. **Tổng C03:** đúng `360 × 0,7 = 252`, không phải 280.
4. **Tổng cả ma trận:** đúng **1.392 nghìn VND**, không phải 1.320.

### Bước 5 — Đối chiếu ở nhiều cấp

So các ô tính tay, tổng **theo khách**, tổng **theo kênh**, tổng toàn cục và dữ liệu kiểm soát độc lập nếu có. Kiểm tra số hàng/cột và giá trị NaN sau căn nhãn. Một tổng chung khớp **không đủ** vì các sai lệch có thể bù trừ giữa những khách khác nhau.

### Bước 6 — Chặn phát hành nếu không đạt

Nếu phát hiện sai chiều hoặc sai nhãn, không đưa kết quả vào báo cáo, kiểm định hoặc mô hình dự báo. Cần sửa ghép trục, tính lại kỳ dữ liệu bị ảnh hưởng, đối chiếu các kết quả đã công bố và lưu nguyên nhân. Chỉ diễn giải biến động KPI như biến động kinh doanh khi đã loại trừ lỗi tính toán.

## 9. Những tình huống sai lệch liên quan

| Tình huống | Vì sao nguy hiểm | Cách kiểm soát |
| --- | --- | --- |
| **Ma trận vuông** | Vector theo hàng và vector theo cột có cùng độ dài, shape không báo lỗi. | Đặt tên trục, mở rộng chiều tường minh và đối chiếu theo đối tượng. |
| **Series đổi thứ tự** | `.to_numpy()` mất index, khiến tỷ lệ khách C03 áp lên C01. | `reindex` theo khóa đích và kiểm tra khóa trước. |
| **Trục bị đảo** | `.T` hoặc `transpose` đổi ý nghĩa trục dù shape ma trận vuông giữ nguyên. | Kiểm tra tên trục, một số ô đặc trưng và phép biến đổi. |
| **Hai vector tạo ma trận** | `(n, 1)` với `(n,)` có thể tạo `(n, n)` rất lớn. | Kiểm tra shape và bộ nhớ dự kiến trước phép toán. |
| **pandas căn nhãn sai** | `DataFrame.mul(Series)` mặc định theo cột, có thể ra số hợp lý khi nhãn số trùng nhau. | Chỉ định `axis`, kiểm tra NaN và tổng theo khóa. |
| **Tự điền NaN bằng 0** | Che giấu khóa không khớp hoặc trục bị căn sai. | Xác định lý do thiếu trước khi `fillna`. |
| **Nhầm tỷ lệ ngày và tỷ lệ gộp** | Broadcast trọng số đúng chiều vẫn có thể đi kèm định nghĩa KPI sai. | Gộp đúng tử số/mẫu số của tỷ lệ theo yêu cầu kinh doanh. |
| **Phân tích A/B hoặc dự báo** | Sai chiều tạo sai số phân khúc hoặc sai kích thước hiệu ứng. | Kiểm tra trên đúng đơn vị ngẫu nhiên hóa, khách và thời điểm. |

Ví dụ với tensor `(users, days, features)`, một vector hệ số theo **ngày** phải được mở rộng theo đúng trục thời gian, không để NumPy tự gán vào trục **features** chỉ vì hai trục trùng kích thước. Với dữ liệu thử nghiệm, mức điều chỉnh theo người dùng không được tự động áp theo kênh hoặc thời điểm; sai sót có thể tạo chênh lệch giả ngay cả khi mã kiểm định không báo lỗi.

## 10. Checklist trước khi công bố kết quả NumPy/pandas

| Câu kiểm tra | Điều kiện đạt |
| --- | --- |
| Mỗi trục có tên và grain rõ ràng chưa? | Biết hàng, cột, khách, kênh, thời gian và đơn vị. |
| Hệ số theo hàng hay cột? | `[:, None]` / `[None, :]` có lý do nghiệp vụ rõ ràng. |
| Shape có đúng không? | Đã xác minh nhưng **không coi là điều kiện đủ**. |
| Khóa có đúng và đủ không? | Không thừa, thiếu, trùng hoặc đổi thứ tự ngầm. |
| `.to_numpy()` có làm mất nhãn không? | Đã căn thứ tự bằng `reindex` trước khi chuyển. |
| Kiểm thử có phân biệt hai chiều không? | Giá trị/hệ số khác nhau và có kết quả tính tay. |
| Tổng theo đúng grain có khớp không? | Kiểm tra một số khách/kênh và bất biến của chỉ số. |
| Có NaN hay mảng lớn bất thường không? | Phát hiện trước khi tự động điền/ghi kết quả. |
| Có tác động đến KPI nào không? | Đánh giá số tổng, phân khúc, kiểm định và dự báo liên quan. |
| Có tiêu chí chặn phát hành không? | Có kiểm tra PASS/FAIL và chủ sở hữu xử lý. |

## 11. Bài tập vận dụng

Dùng đúng dữ liệu giả định ở mục 3. Hãy tự giải **trước khi xem phần đối chiếu**.

1. Vì sao `gmv * (1 - discount_by_customer)` chạy với `(3, 3)` và `(3,)` nhưng áp tỷ lệ sai?
2. Tính kết quả đúng và kết quả sai ở ô **C01/app**, **C02/web** và **C03/partner**. Có ô nào trùng nhau dù phép tính sai?
3. Tính tổng sau chiết khấu theo từng khách, tổng toàn ma trận và mức chênh lệch của hai cách broadcast.
4. Viết cách nhân đúng bằng NumPy (`[:, None]`) và pandas (`.mul(..., axis="index")`).
5. Nếu `base_score.shape == (3, 1)` và `adjustment.shape == (3,)`, đầu ra shape nào? Làm gì để chỉ có một điểm/khách?
6. Nếu Series chiết khấu theo thứ tự `C03, C01, C02`, còn DataFrame theo `C01, C02, C03`, vì sao dùng `.to_numpy()` trực tiếp vẫn sai ngay cả khi đã tạo vector `(3, 1)`?
7. Vì sao dữ liệu kiểm thử có mọi hệ số bằng 10% không đủ phát hiện lỗi ghép sai trục? Hãy đề xuất bộ thử khác.
8. Nếu tổng toàn kỳ tình cờ khớp dù broadcast sai chiều, hai kiểm tra bổ sung nào cần làm trước khi công bố?

### Tự đối chiếu

1. NumPy căn `(3,)` theo **chiều cuối** của `(3, 3)`, nên áp tỷ lệ theo **kênh/cột**. Vì có ba hàng và ba cột, shape không báo lỗi về ý định theo khách.
2. **C01/app:** đúng **180**, sai **160**; **C02/web:** đúng **120**, sai **135**; **C03/partner:** đúng và sai đều **112** (trùng ngẫu nhiên theo vị trí). Đơn vị nghìn VND.
3. Tổng đúng theo khách **540, 600, 252**, tổng đúng **1.392**; tổng sai theo khách **460, 580, 280**, tổng sai **1.320**. Sai lệch **−72 nghìn VND**.
4. NumPy: `gmv * (1 - discount_by_customer)[:, None]`; pandas: `df.mul(1 - customer_rate, axis="index")`, với kiểm tra khóa rõ ràng.
5. `(3, 1)` cộng `(3,)` tạo `(3, 3)` vì NumPy coi vector thứ hai như `(1, 3)`. Dùng `adjustment[:, None]` để tạo kết quả `(3, 1)`, tương ứng `[11, 22, 33]`.
6. `.to_numpy()` bỏ nhãn và giữ nguyên thứ tự giá trị; hệ số 30% của C03 có thể gán cho hàng C01. Cần `reindex(df.index)` và kiểm tra khóa trước khi chuyển.
7. Nếu mọi hệ số đều bằng 10%, áp theo hàng hay cột có cùng kết quả. Dùng **10%, 20%, 30%** và ma trận có giá trị khác nhau, đối chiếu những ô như C01/app và C02/web.
8. Kiểm tra **một vài ô theo khóa có kết quả tính tay**, **tổng theo từng khách**, **tổng theo kênh**, thứ tự/độ bao phủ khóa và kết quả từ phương pháp đối chiếu độc lập. Một tổng chung có thể trùng do bù trừ sai lệch.

## Ghi nhớ

**Broadcasting chỉ xác nhận kích thước có thể mở rộng để tính toán, không xác nhận hai mảng được ghép đúng ý nghĩa trục.** Khi số hàng và số cột tình cờ bằng nhau, vector `(n,)` có thể áp theo **cột** dù nó thực ra chứa hệ số theo **hàng**. Để ngăn lỗi, hãy nêu rõ **grain và thứ tự trục**, mở rộng chiều có chủ đích, dùng nhãn pandas khi phù hợp và kiểm tra **kết quả theo từng đối tượng** bên cạnh shape. Chỉ khi phép tính và dữ liệu đầu vào được xác minh, chúng mới là nền tảng đáng tin cho KPI, phân khúc, kiểm định và dự báo.
