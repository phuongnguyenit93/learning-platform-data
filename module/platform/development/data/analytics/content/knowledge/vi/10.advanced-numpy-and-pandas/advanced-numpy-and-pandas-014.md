# Kiểm thử giá trị, chỉ mục, kiểu và sai số bằng pandas.testing và numpy.testing

> **Thông điệp chính:** Một phép tính phân tích không chỉ cần “ra con số gần đúng”, mà còn phải giữ **đúng đối tượng, đúng thứ tự/nhãn, đúng kiểu dữ liệu và đúng mức sai số chấp nhận được**. `pandas.testing` giúp so sánh cấu trúc và giá trị của `DataFrame`, `Series`, `Index`; `numpy.testing` giúp kiểm thử mảng và kết quả số học, gồm các phép so sánh có dung sai.

Trong chương **NumPy và pandas nâng cao** của module **DATA_ANALYTICS**, chúng ta dùng Python hoặc R để biến câu hỏi kinh doanh thành phân tích dữ liệu có thể kiểm chứng: khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Một báo cáo KPI có thể trông hợp lý nhưng vẫn sai nếu sau phép ghép dữ liệu một thành phố bị lặp, kết quả phân nhóm mất nhãn, số nguyên tiền tệ bị đổi thành `float`, hoặc ngưỡng so sánh sai số quá lỏng. Kiểm thử là cách phát hiện những lỗi này **trước khi xuất kết quả cho người ra quyết định**.

Sau bài học, bạn sẽ biết cách:

1. Phân biệt kiểm thử **giá trị, cấu trúc/nhãn, kiểu dữ liệu, số thiếu và độ chính xác số học**.
2. Sử dụng `pandas.testing.assert_frame_equal`, `assert_series_equal` và `assert_index_equal` theo đúng yêu cầu.
3. Sử dụng `numpy.testing.assert_array_equal` và `assert_allclose`; chọn `rtol` và `atol` có căn cứ.
4. Thiết kế kiểm thử tự chứa cho một pipeline tính KPI, phát hiện lỗi join, đổi thứ tự và sai kiểu.
5. Tổ chức các kiểm thử để khi thất bại biết **sai điều gì và ảnh hưởng quyết định kinh doanh ra sao**.

## 1. Vì sao kiểm thử “giá trị bằng nhau” chưa đủ?

Giả sử dashboard báo:

| city | confirmed_orders | confirmed_amount_vnd |
|---|---:|---:|
| HCM | 2 | 250.000 |
| HN | 1 | 100.000 |

Những tình huống sau đều có thể khiến báo cáo sai dù một vài tổng số vẫn giống nhau:

- Hai dòng thành phố bị **đổi nhãn**: 250.000 được gán cho HN thay vì HCM.
- Một phép `merge` nhân đôi đơn nhưng một phép cộng ở bước khác vô tình bù lại, khiến tổng cuối không đổi.
- `confirmed_amount_vnd` biến từ `int64` thành `float64`; hôm nay số vẫn bằng nhau, nhưng về sau pipeline có thể mất độ chính xác khi xử lý giá trị tiền lớn.
- Một giá trị thiếu `pd.NA` bị thay bằng **0**: đó là thay đổi ý nghĩa dữ liệu, không chỉ thay đổi kiểu.
- Dữ liệu mô hình/dự báo lệch `0,000001` do số học dấu phẩy động, nhưng phép kiểm thử dùng `==` báo lỗi dù sai khác đó nằm trong giới hạn được phép.

Vì vậy, một **hợp đồng kiểm thử** nên trả lời:

| Chiều kiểm tra | Câu hỏi cần trả lời | Công cụ thường dùng |
|---|---|---|
| **Giá trị** | Các con số/chuỗi/giá trị thiếu có giống kết quả mong đợi? | `assert_frame_equal`, `assert_series_equal`, `assert_array_equal`. |
| **Nhãn và thứ tự** | Hàng/cột có đúng khóa, đúng tên, đúng thứ tự khi thứ tự quan trọng? | `assert_index_equal` và so sánh pandas nghiêm ngặt. |
| **Kiểu dữ liệu** | Tiền có còn là số nguyên hoặc nullable integer? Ngày có đúng kiểu timezone? | `check_dtype=True`, kiểm tra `dtype`, `pd.api.types`. |
| **Sai số số học** | Kết quả tính gần đúng có nằm trong khoảng cho phép? | `assert_allclose`, `check_exact=False` với `rtol`/`atol`. |
| **Bất biến nghiệp vụ** | Số đơn không âm, khóa đơn duy nhất, tổng các nhóm khớp tổng nguồn? | `assert`/`pytest` + kiểm tra đặc thù nghiệp vụ. |

**Quan trọng:** Kiểm thử kỹ thuật cho biết pipeline có tuân thủ **hợp đồng đã viết** hay không. Nếu hợp đồng kinh doanh sai ngay từ đầu, mọi bài kiểm thử vẫn có thể “xanh” nhưng KPI chưa chắc đúng mục đích. Vì vậy phải kiểm thử cùng với việc rà soát định nghĩa chỉ số.

## 2. Hai bộ công cụ phục vụ mục tiêu khác nhau

### 2.1. pandas.testing: so sánh cả nhãn và giá trị

Các hàm thường gặp:

| Hàm | Đối tượng | Nội dung quan trọng được kiểm tra |
|---|---|---|
| `pd.testing.assert_frame_equal(left, right, ...)` | `DataFrame` | Giá trị, chỉ mục hàng/cột, tên và kiểu theo các tham số kiểm tra. |
| `pd.testing.assert_series_equal(left, right, ...)` | `Series` | Giá trị, `Index`, tên series và kiểu dữ liệu. |
| `pd.testing.assert_index_equal(left, right, ...)` | `Index` | Các nhãn, thứ tự, tên và kiểu chỉ mục theo cấu hình. |

Khi không giống nhau, các hàm phát sinh `AssertionError` với thông tin chênh lệch để hỗ trợ tìm lỗi. Chúng phù hợp hơn việc chỉ kiểm `DataFrame.equals(...)` nếu cần đặt chính sách chi tiết về dtype, thứ tự hoặc tolerance.

### 2.2. numpy.testing: kiểm thử số học và cấu trúc mảng

| Hàm | Dùng khi nào? | Chú ý |
|---|---|---|
| `np.testing.assert_array_equal(actual, desired)` | So giá trị mảng **chính xác** theo điều kiện so sánh của NumPy. | Khi kiểu dữ liệu là một phần hợp đồng, kiểm tra `dtype` riêng; không chỉ dựa vào số nhìn giống nhau. |
| `np.testing.assert_allclose(actual, desired, rtol=..., atol=...)` | So mảng chứa kết quả tính toán `float` có sai số làm tròn chấp nhận được. | Phải chọn rõ ngưỡng sai số; không dùng cho lỗi nhầm đơn vị, nhầm đối tượng hoặc sai khóa. |
| `np.testing.assert_equal(actual, desired)` | So sánh giá trị/mảng với thông báo lỗi thuận tiện. | Không thay thế kiểm tra nhãn của pandas. |

Mảng NumPy **không mang nhãn hàng/cột theo nghĩa DataFrame**. Nếu chuyển `DataFrame` sang `to_numpy()` rồi kiểm thử giá trị, bạn có thể vô tình bỏ qua việc cột `HN` và `HCM` bị tráo nhãn. Khi nhãn có ý nghĩa kinh doanh, ưu tiên kiểm thử bằng pandas **trước khi** rút thành mảng.

## 3. Bộ dữ liệu và kết quả mong đợi tự chứa

Ví dụ này **hoàn toàn giả định để học**, không phải dữ liệu doanh nghiệp thật. Một nền tảng cho thuê ghi nhận năm đặt chỗ:

| booking_id | city | status | amount_vnd |
|---|---|---|---:|
| B001 | HN | confirmed | 100.000 |
| B002 | HCM | confirmed | 200.000 |
| B003 | HN | cancelled | 150.000 |
| B004 | HCM | confirmed | 50.000 |
| B005 | HCM | pending | 100.000 |

**Quy tắc nghiệp vụ:**

- Một dòng đại diện cho một `booking_id` duy nhất; đây là **grain** của bảng.
- `confirmed_orders` là số đơn có `status == "confirmed"` trong thành phố.
- `confirmed_amount_vnd` là **tổng số tiền niêm yết trong dữ liệu mẫu** trên các đơn có trạng thái `confirmed`; chưa phải doanh thu được ghi nhận hay tiền thực nhận.
- `total_orders` gồm **mọi trạng thái**, để dùng làm mẫu số khi cần tính tỷ lệ xác nhận.
- Kết quả sắp theo `city` tăng dần để so sánh tái lập.

Kết quả mong đợi:

| city | total_orders | confirmed_orders | confirmed_amount_vnd |
|---|---:|---:|---:|
| HCM | 3 | 2 | 250.000 |
| HN | 2 | 1 | 100.000 |

Tổng hai thành phố là `5` đơn, `3` đơn xác nhận và `350.000 VND` trên các đơn xác nhận. Nếu tính tỷ lệ xác nhận trên mọi đơn, HCM là `2/3 ≈ 66,67%` và HN là `1/2 = 50%`.

### 3.1. Dựng dữ liệu và tính KPI bằng pandas

```python
import numpy as np
import pandas as pd

orders = pd.DataFrame({
    "booking_id": ["B001", "B002", "B003", "B004", "B005"],
    "city": ["HN", "HCM", "HN", "HCM", "HCM"],
    "status": ["confirmed", "confirmed", "cancelled",
               "confirmed", "pending"],
    "amount_vnd": [100_000, 200_000, 150_000, 50_000, 100_000],
})

def calculate_city_metrics(data: pd.DataFrame) -> pd.DataFrame:
    # Hợp đồng: mỗi booking_id là duy nhất.
    assert data["booking_id"].notna().all()
    assert data["booking_id"].is_unique
    assert data["city"].notna().all()
    assert data["amount_vnd"].notna().all()

    enriched = data.assign(
        is_confirmed=data["status"].eq("confirmed"),
        confirmed_amount=data["amount_vnd"].where(
            data["status"].eq("confirmed"), 0
        ),
    )
    return (
        enriched.groupby("city", as_index=False, sort=True)
        .agg(
            total_orders=("booking_id", "size"),
            confirmed_orders=("is_confirmed", "sum"),
            confirmed_amount_vnd=("confirmed_amount", "sum"),
        )
        .reset_index(drop=True)
    )

actual = calculate_city_metrics(orders)

expected = pd.DataFrame({
    "city": ["HCM", "HN"],
    "total_orders": [3, 2],
    "confirmed_orders": [2, 1],
    "confirmed_amount_vnd": [250_000, 100_000],
})

print(actual)
```

**Diễn giải:** Ở đây `status` quyết định đơn nào đóng góp tiền vào `confirmed_amount`; các đơn chưa xác nhận vẫn được giữ để tính `total_orders`. Dữ liệu tiền giả định không thiếu và là số nguyên VND. Trong pipeline thật, phải có quy tắc riêng cho dữ liệu tiền thiếu, hủy/hoàn tiền và điều kiện đủ công bố KPI.

## 4. Kiểm thử giá trị và cấu trúc DataFrame bằng assert_frame_equal

Một bài kiểm thử nghiêm ngặt:

```python
pd.testing.assert_frame_equal(
    actual,
    expected,
    check_dtype=True,
    check_exact=True,
    check_index_type="exact",
    check_column_type="exact",
    check_names=True,
)
```

Hàm sẽ **không trả dữ liệu** khi thành công; khi phát hiện khác biệt, nó báo `AssertionError`.

Ở đoạn mã trên, ta yêu cầu:

- **Giá trị chính xác** (`check_exact=True`): phù hợp với số lượng đơn và số tiền nguyên VND trong bộ dữ liệu.
- **Kiểu dữ liệu trùng** (`check_dtype=True`): ví dụ `int64` khác `float64`.
- **Kiểu/chỉ mục hàng và cột, tên nhãn** nhất quán; so theo cấu trúc thay vì chỉ so danh sách giá trị.

### 4.1. Chủ động tạo lỗi giá trị

```python
wrong_value = expected.copy()
wrong_value.loc[
    wrong_value["city"].eq("HCM"),
    "confirmed_amount_vnd",
] = 250_001

# Dòng sau được kỳ vọng phát sinh AssertionError:
# pd.testing.assert_frame_equal(
#     wrong_value, expected, check_dtype=True, check_exact=True
# )
```

Sai khác **1 VND** khiến bài kiểm thử thất bại vì số tiền nguyên trong tình huống này phải **khớp chính xác**. Điều đó tốt hơn việc cho dung sai `±100 VND` mà không có căn cứ kinh doanh.

### 4.2. Giá trị đúng nhưng cột sai thứ tự

```python
reordered_columns = actual[
    ["confirmed_amount_vnd", "city", "total_orders", "confirmed_orders"]
]

# Dự kiến thất bại khi so trực tiếp với expected vì thứ tự cột khác.
# pd.testing.assert_frame_equal(reordered_columns, expected)
```

Trong nhiều hợp đồng dữ liệu (xuất CSV, giao diện API, bảng downstream), thứ tự cột là một phần của đầu ra. Nếu thứ tự không quan trọng, có thể **chuẩn hóa lại thứ tự cột theo schema đã chốt** trước khi so, thay vì nới toàn bộ kiểm tra một cách vô điều kiện.

### 4.3. Kiểm tra schema tách khỏi giá trị

Một test có thể vừa xác nhận tên cột, vừa xác nhận kết quả:

```python
expected_columns = pd.Index([
    "city", "total_orders", "confirmed_orders", "confirmed_amount_vnd",
])

pd.testing.assert_index_equal(
    actual.columns, expected_columns, exact=True, check_names=True
)
pd.testing.assert_frame_equal(
    actual, expected, check_dtype=True, check_exact=True
)
```

Điều này hữu ích khi một báo cáo có hàng chục cột và thay đổi nhầm tên cột có thể làm hỏng pipeline nhận dữ liệu.

## 5. Kiểm thử Index: đúng khóa, nhãn và thứ tự

Khi dữ liệu được gắn với khách hàng, thành phố hoặc ngày, **chỉ mục không phải thông tin trang trí**. Nếu cùng hai con số nhưng gán cho hai thành phố khác nhau, đó là lỗi nội dung.

### 5.1. So sánh chỉ mục có tên

```python
left = pd.Index(["B001", "B002"], name="booking_id")
right = pd.Index(["B001", "B002"], name="booking_id")

pd.testing.assert_index_equal(
    left, right, exact=True, check_names=True
)
```

Nếu `right` có tên `transaction_id` thay vì `booking_id`, kiểm thử có `check_names=True` sẽ phát hiện sự khác biệt schema. Nếu thứ tự B001/B002 bị đảo, phép kiểm tra nghiêm ngặt cũng phát hiện.

### 5.2. Row order có phải một phần của hợp đồng không?

Trường hợp **thứ tự có ý nghĩa** (chuỗi thời gian, thứ hạng, dữ liệu dành cho giao diện có sắp xếp), giữ kiểm thử nghiêm ngặt:

```python
indexed = actual.set_index("city")
reversed_rows = indexed.iloc[::-1]

# Dự kiến thất bại do thứ tự index đảo.
# pd.testing.assert_frame_equal(indexed, reversed_rows)
```

Trường hợp **không quan tâm thứ tự hàng**, nhưng **mỗi nhãn khóa duy nhất**:

```python
assert indexed.index.is_unique
assert reversed_rows.index.is_unique

pd.testing.assert_frame_equal(
    indexed, reversed_rows,
    check_like=True,
    check_dtype=True,
    check_exact=True,
)
```

`check_like=True` cho phép đối chiếu các hàng/cột theo **nhãn tương ứng** mà không yêu cầu cùng thứ tự. Không dùng lựa chọn này để che việc hàng không có khóa tin cậy, nhãn trùng hoặc một bộ phận dữ liệu bị gán sai đối tượng. Với dữ liệu có nhãn trùng, trước tiên phải kiểm tra grain và tìm nguyên nhân; không tự coi mọi thứ tự tương đương.

Cách thường dễ giải thích hơn trong test pipeline là chuẩn hóa rõ ràng:

```python
canonical_actual = indexed.sort_index()
canonical_expected = reversed_rows.sort_index()

pd.testing.assert_frame_equal(
    canonical_actual, canonical_expected,
    check_dtype=True, check_exact=True
)
```

Dù chọn `check_like` hay `sort_index`, hãy ghi rõ **vì sao thứ tự không có ý nghĩa nghiệp vụ**. Thứ tự giao dịch trong chuỗi thời gian không được bỏ qua khi phân tích lũy kế hoặc diễn biến theo phút.

### 5.3. Đếm đúng đối tượng sau merge

Một phép `merge` có thể nhân bản đơn nếu bảng tham chiếu chứa nhiều hàng trên cùng khóa. Ngoài test dữ liệu cuối, cần xác nhận tính duy nhất theo grain:

```python
assert orders["booking_id"].is_unique
assert orders["booking_id"].notna().all()
assert len(orders) == orders["booking_id"].nunique()
```

Với phép join, tham số `validate` giúp chặn bội số ngoài mong đợi **ngay khi ghép**:

```python
one_price_per_booking = pd.DataFrame({
    "booking_id": ["B001", "B002", "B003", "B004", "B005"],
    "base_price_vnd": [100_000, 200_000, 150_000, 50_000, 100_000],
})

enriched_orders = orders.merge(
    one_price_per_booking,
    on="booking_id",
    how="left",
    validate="one_to_one",
)

assert len(enriched_orders) == len(orders)
assert enriched_orders["booking_id"].is_unique
```

`validate="one_to_one"` kiểm tra quan hệ khóa giữa hai bảng, không chứng minh giá đã đúng thời điểm bán. Nếu cần ghép giá theo hiệu lực thời gian, phải kiểm tra **khóa và cửa sổ hiệu lực**, cùng việc mỗi giao dịch có đúng một mức giá phù hợp.

## 6. Kiểu dữ liệu: số “trông giống nhau” chưa chắc cùng nghĩa

### 6.1. int64, float64 và nullable Int64

`pandas` phân biệt `int64` (số nguyên không chứa `pd.NA` theo cách thông thường), `float64` và `Int64` (kiểu số nguyên nullable của pandas). Việc một cột số nguyên bị ép thành float sau khi có dữ liệu thiếu có thể là dấu hiệu cần rà soát quy tắc nhập.

```python
expected_amount = pd.Series(
    [100_000, pd.NA],
    index=pd.Index(["B001", "B999"], name="booking_id"),
    name="amount_vnd",
    dtype="Int64",
)

actual_amount_float = pd.Series(
    [100_000.0, float("nan")],
    index=pd.Index(["B001", "B999"], name="booking_id"),
    name="amount_vnd",
    dtype="float64",
)

# Dự kiến thất bại do dtype khác (và cần kiểm tra khác biệt biểu diễn thiếu):
# pd.testing.assert_series_equal(
#     actual_amount_float, expected_amount,
#     check_dtype=True, check_exact=True
# )
```

Không nên đặt `check_dtype=False` trên toàn bộ test chỉ để “cho qua”. Hãy tự hỏi kiểu dữ liệu có phải phần quan trọng của hợp đồng không. Với **tiền VND dạng đơn vị nhỏ nhất**, kiểu nguyên có thể là yêu cầu; với **tỷ lệ**, float có thể hợp lý; với **timestamp**, đúng timezone rất quan trọng.

### 6.2. Giá trị thiếu và số 0

`pd.NA` hoặc `NaN` thể hiện giá trị **thiếu/chưa biết**, không mặc định tương đương với 0.

```python
expected_nullable = pd.Series(
    [100_000, pd.NA], dtype="Int64", name="amount_vnd"
)
incorrect_filled = pd.Series(
    [100_000, 0], dtype="Int64", name="amount_vnd"
)

# Dự kiến thất bại: thiếu dữ liệu đã bị thay thành 0.
# pd.testing.assert_series_equal(
#     incorrect_filled, expected_nullable, check_exact=True
# )
```

Nếu `0` là giá trị hợp lệ trong hợp đồng (ví dụ đơn miễn phí), nó vẫn khác với “chưa biết tiền”. Trong pipeline, nên có test **độ phủ dữ liệu** và theo dõi số giá trị thiếu trước/sau xử lý.

### 6.3. Kiểm tra kiểu bằng pandas API

```python
from pandas.api.types import is_integer_dtype, is_numeric_dtype

assert is_integer_dtype(actual["confirmed_amount_vnd"])
assert is_numeric_dtype(actual["confirmed_amount_vnd"])
assert not actual["confirmed_amount_vnd"].isna().any()
```

Các kiểm tra kiểu như trên hữu ích, nhưng kiểm tra `dtype` cụ thể còn cần thiết khi hợp đồng phân biệt `int32`, `int64`, `Int64` hoặc kiểu dữ liệu có múi giờ. Thay đổi kiểu có chủ đích phải có phiên bản schema và test tương ứng.

## 7. Sai số số học: khi nào dùng chính xác, khi nào dùng dung sai?

Các phép đếm đơn và tổng tiền theo **số nguyên VND** trong ví dụ phải khớp **chính xác**. Ngược lại, các tỷ lệ tính bằng `float` hoặc đầu ra thuật toán số có thể có sai khác nhỏ vì biểu diễn dấu phẩy động.

### 7.1. numpy.testing.assert_array_equal: kiểm tra đúng giá trị

```python
counts_actual = actual["confirmed_orders"].to_numpy()
counts_expected = np.array([2, 1])

np.testing.assert_array_equal(counts_actual, counts_expected)
assert counts_actual.dtype == counts_expected.dtype
```

Khi cần hợp đồng **dtype** cụ thể, hãy kiểm tra riêng `dtype`. `assert_array_equal` tập trung vào sự bằng nhau của dữ liệu mảng theo quy tắc so sánh NumPy; nó **không kiểm tra nhãn** như `pandas.testing`.

### 7.2. numpy.testing.assert_allclose: kiểm tra gần đúng

Công thức quan trọng của phép so gần đúng theo `numpy.testing.assert_allclose(actual, desired, rtol, atol)`, đối với giá trị hữu hạn, là:

```text
abs(actual - desired) <= atol + rtol * abs(desired)
```

Trong đó:

- `atol` — **dung sai tuyệt đối**: thích hợp khi sai số nhỏ có ý nghĩa theo đơn vị cụ thể, đặc biệt gần 0.
- `rtol` — **dung sai tương đối**: cho phép sai số tỷ lệ theo độ lớn giá trị kỳ vọng.
- `desired` là mốc tham chiếu; công thức **không đối xứng hoàn toàn** nếu đảo vai trò `actual` và `desired`.

Ví dụ một thuật toán tính tỷ lệ kỳ vọng 10%, trả về 10,000001%:

```python
rates_expected = np.array([0.10, 0.20], dtype=float)
rates_actual = np.array([0.10000001, 0.2], dtype=float)

np.testing.assert_allclose(
    rates_actual,
    rates_expected,
    rtol=1e-6,
    atol=1e-9,
)
```

Tại phần tử đầu, `abs(0.10000001 - 0.10) = 1e-8`, trong khi ngưỡng `1e-9 + 1e-6 × 0.10 = 1.01e-7`, nên kiểm tra **đạt**.

Với KPI tỷ lệ từ dữ liệu mẫu, tính bằng mảng để kiểm tra riêng quy trình chia:

```python
rates = (
    actual["confirmed_orders"].to_numpy(dtype=float)
    / actual["total_orders"].to_numpy(dtype=float)
)
reference = np.array([2/3, 1/2], dtype=float)

np.testing.assert_allclose(
    rates, reference, rtol=1e-12, atol=0.0
)
```

Kết quả theo thứ tự HCM, HN là khoảng `0,6666666667` và `0,5`. Test này kiểm tra tính toán tỷ lệ, **nhưng đã dựa vào thứ tự hàng**; cần kiểm tra nhãn với pandas trước khi chuyển sang NumPy để không đánh tráo thành phố.

### 7.3. Gần 0: rtol không đủ

Giả sử giá trị kỳ vọng bằng 0 và kết quả thực tế khác 0 một lượng rất nhỏ:

```python
np.testing.assert_allclose(
    np.array([1e-9]),
    np.array([0.0]),
    rtol=0.0,
    atol=1e-8,
)
```

Khi `desired = 0`, phần `rtol * abs(desired)` bằng 0; **chỉ `atol` quyết định ngưỡng**. Vì vậy không nên chọn `atol` quá lớn chỉ để tránh test thất bại: một sai khác 0,001 có thể chấp nhận trong phép tính đo nhiệt độ, nhưng có thể không chấp nhận với tỷ lệ lỗi cực nhỏ hoặc chỉ tiêu tài chính đã làm tròn theo đơn vị nhỏ nhất.

### 7.4. pandas.testing với tolerance

`pandas.testing.assert_frame_equal` cũng hỗ trợ so sánh gần đúng qua `check_exact=False` và tham số `rtol`, `atol`:

```python
actual_rate = pd.DataFrame(
    {"conversion_rate": [0.10000001]},
    index=pd.Index(["week_01"], name="week"),
)
expected_rate = pd.DataFrame(
    {"conversion_rate": [0.10]},
    index=pd.Index(["week_01"], name="week"),
)

pd.testing.assert_frame_equal(
    actual_rate,
    expected_rate,
    check_dtype=True,
    check_exact=False,
    rtol=1e-6,
    atol=1e-9,
)
```

Ưu điểm so với chuyển ngay sang mảng NumPy là vẫn có thể kiểm tra **nhãn và cấu trúc DataFrame**. Các mặc định chi tiết của `pandas.testing` và `numpy.testing` có thể khác theo phiên bản thư viện; để test có ý nghĩa lâu dài, hãy **chỉ rõ** `check_exact`, `rtol` và `atol` thay vì phụ thuộc vào giá trị mặc định.

### 7.5. Tolerance không phải ngưỡng ra quyết định kinh doanh

Đây là hai loại ngưỡng **khác nhau**:

| Loại | Ví dụ | Mục đích |
|---|---|---|
| **Dung sai kỹ thuật** | Hai cách tính tỷ lệ sai nhau tối đa `1e-8` do số học float. | Đảm bảo hai triển khai toán học tương đương trong giới hạn máy tính. |
| **Ngưỡng nghiệp vụ** | Một thay đổi sản phẩm cần tăng tỷ lệ chuyển đổi ít nhất 0,5 **điểm phần trăm** để hòa vốn. | Quyết định có nên triển khai, điều tra hay thử nghiệm tiếp. |
| **Ngưỡng thống kê** | Khoảng tin cậy cho hiệu ứng hoặc kiểm định giả thuyết. | Đánh giá độ bất định từ dữ liệu mẫu; không phải rounding error. |

Không được dùng `assert_allclose` để kết luận hai nhóm A/B “không khác nhau có ý nghĩa thống kê”, hoặc dùng kiểm định thống kê để che lỗi tính toán. Đó là hai loại kiểm tra phục vụ hai mục tiêu khác nhau.

## 8. Kiểm thử mảng nhiều chiều, kích thước và trục

NumPy thường dùng để tính ma trận đặc trưng, dự báo theo thời gian hoặc kết quả số của mô hình. Trước khi so giá trị, cần biết **shape**, **axis** và ý nghĩa các chiều.

```python
import numpy as np

# Hàng: HCM, HN. Cột: tổng đơn, đơn xác nhận.
matrix_actual = np.array([[3, 2], [2, 1]], dtype=np.int64)
matrix_expected = np.array([[3, 2], [2, 1]], dtype=np.int64)

assert matrix_actual.shape == (2, 2)
assert matrix_actual.ndim == 2
assert matrix_actual.dtype == np.dtype("int64")
np.testing.assert_array_equal(matrix_actual, matrix_expected)
```

Nếu nhầm trục và tạo ma trận chuyển vị, dữ liệu có thể còn chứa cùng các số nhưng mang ý nghĩa khác. Với mảng đối xứng, chuyển vị thậm chí cho kết quả số y hệt; vì vậy **kiểm tra shape và giá trị không thay thế kiểm tra hợp đồng nhãn/trục**. Trong các bài toán có nhãn, giữ mapping hàng/cột bên cạnh mảng và kiểm tra nó.

### Các kiểm tra NumPy cần dùng đúng ngữ nghĩa

```python
x = np.array([1.0, 2.0])
y = np.array([1.0 + 1e-9, 2.0])

# Phù hợp khi phép toán được phép sai số nhỏ.
np.testing.assert_allclose(x, y, rtol=1e-8, atol=1e-8)

# Phù hợp khi giá trị phải giống chính xác.
np.testing.assert_array_equal(
    np.array([2, 1]),
    np.array([2, 1]),
)
```

Với mảng có giá trị `NaN` hoặc `Inf`, cần xem đây là **giá trị thiếu/lỗi** hay đầu ra được cho phép. Tham số `equal_nan=True` trong `assert_allclose` có thể cho phép `NaN` ở cùng vị trí được xem là tương đương khi **hợp đồng thực sự cho phép**, nhưng không nên bật để che việc mô hình phát sinh `NaN` bất ngờ. Nên kiểm tra riêng tính hữu hạn nếu bài toán yêu cầu:

```python
predictions = np.array([0.2, 0.5, 0.7])
assert np.isfinite(predictions).all()
assert ((predictions >= 0) & (predictions <= 1)).all()
```

Tương tự, phép so số học gần đúng không được phép **broadcast** làm bạn quên kiểm tra kích thước mong đợi. Hãy assert `shape` rõ ràng trước khi so mảng khi nó là một phần của schema.

## 9. Thiết kế test theo những lỗi phân tích có thể xảy ra

### 9.1. Bộ kiểm thử nhỏ cho pipeline KPI

```python
def test_city_metrics_exact():
    got = calculate_city_metrics(orders)
    pd.testing.assert_frame_equal(
        got, expected,
        check_dtype=True,
        check_exact=True,
        check_index_type="exact",
        check_column_type="exact",
    )

def test_metric_invariants():
    got = calculate_city_metrics(orders)

    # Dữ liệu không mất hoặc nhân bản đơn khi phân theo thành phố.
    assert got["total_orders"].sum() == len(orders)
    assert got["confirmed_orders"].sum() == (
        orders["status"].eq("confirmed").sum()
    )

    # Số đơn xác nhận không thể vượt tổng số đơn trong từng nhóm.
    assert (got["confirmed_orders"] <= got["total_orders"]).all()

    # Tổng tiền trên các nhóm phải đúng với tập đơn confirmed ở nguồn.
    expected_money = orders.loc[
        orders["status"].eq("confirmed"),
        "amount_vnd",
    ].sum()
    assert got["confirmed_amount_vnd"].sum() == expected_money
```

Một test kỳ vọng cụ thể cho thấy **giá trị đúng** trên tập dữ liệu mẫu; các test bất biến cho thấy những quan hệ **luôn phải đúng theo định nghĩa**. Nên có cả hai. Ví dụ, một hàm viết sai nhưng trả về tổng nhóm bằng tổng nguồn do cùng logic sai vẫn có thể qua bất biến; test với kết quả kỳ vọng sẽ phát hiện.

### 9.2. Test lỗi có chủ đích, không chỉ test “đường đẹp”

Hãy đặt tình huống dữ liệu xấu:

```python
def test_duplicate_booking_rejected():
    duplicated = pd.concat(
        [orders, orders.iloc[[0]]],
        ignore_index=True,
    )
    assert not duplicated["booking_id"].is_unique

    # Trong pytest, xác nhận pipeline từ chối input sai grain:
    import pytest
    with pytest.raises(AssertionError):
        calculate_city_metrics(duplicated)
```

Test này giả định hàm sử dụng `assert` để kiểm tra hợp đồng đầu vào. Trong dịch vụ sản xuất, thường nên phát sinh ngoại lệ có loại riêng (`ValueError` hoặc lỗi kiểm tra dữ liệu), ghi lý do và cách ly dữ liệu. `assert` của Python có thể bị vô hiệu hóa khi chạy với chế độ tối ưu hóa `-O`, nên **không dựa vào `assert` để bảo vệ luồng xử lý sản xuất**; vẫn có thể dùng `assert` trong bộ kiểm thử.

### 9.3. Những trường hợp biên nên thêm

| Trường hợp | Kiểm tra mong đợi |
|---|---|
| Không có đơn ở một thành phố | Có cần hiển thị thành phố với chỉ số 0? Nếu có, phải ghép thêm bảng danh mục thành phố; `groupby` nguồn không tự tạo nhóm rỗng. |
| Chỉ có một đơn | `COUNT` và tổng tiền đúng, không tạo dòng thừa. |
| `booking_id` trùng | Dừng hoặc cách ly theo quy tắc grain. |
| `city` bị thiếu | Dừng hoặc tạo nhóm “chưa rõ” có kiểm soát; không tự âm thầm bỏ bản ghi khỏi KPI. |
| `amount_vnd` thiếu | Không coi `NaN` là 0 nếu chưa có quy tắc; kiểm tra số bản ghi thiếu. |
| Sau join, một đơn có nhiều dòng | Dùng `merge(validate=...)`, kiểm tra tập khóa và số dòng. |
| Kết quả trả nhãn đúng nhưng thứ tự khác | Chốt liệu thứ tự quan trọng; nếu không, sort theo khóa ổn định trước khi so. |
| Kết quả tỷ lệ lệch rất nhỏ | Dùng tolerance được giải thích, không dùng `==` bừa bãi. |
| Dự báo có `NaN` hoặc `Inf` | Kiểm tra tính hữu hạn và cơ chế sinh giá trị bất thường. |
| Dữ liệu datetime | Kiểm tra dtype timestamp, timezone và mốc kỳ đo; cùng chuỗi giờ địa phương không bảo đảm cùng instant. |

## 10. Chọn độ nghiêm ngặt theo bản chất dữ liệu

| Đầu ra | Chính sách kiểm thử ưu tiên | Vì sao |
|---|---|---|
| Số đơn, số phiên, số khách duy nhất | **So chính xác** giá trị nguyên và khóa. | Một đơn chênh lệch là sai lệch thật cần giải thích. |
| Số tiền lưu bằng số nguyên VND | **So chính xác** và kiểm tra dtype. | Không có lý do kỹ thuật để chấp nhận lệch VND trên phép cộng nguyên không làm tròn. |
| Số tiền được xử lý bằng `Decimal` | So giá trị đúng quy tắc làm tròn/tỷ giá đã phê duyệt. | Tránh dung sai float che sai quy tắc tiền tệ. |
| Tỷ lệ chuyển đổi hoặc dự báo dạng float | `allclose` với ngưỡng nhỏ có căn cứ. | Sai số biểu diễn và thuật toán số có thể tồn tại. |
| Bảng gắn nhãn khách hàng/thành phố | `assert_frame_equal` với index/column/dtype chính xác. | Nhầm đối tượng khiến khuyến nghị sai dù tổng không đổi. |
| Ma trận mô hình không có nhãn | Kiểm tra `shape`, `dtype`, giá trị và trục theo tài liệu. | Mảng giống số nhưng đặt sai chiều vẫn có thể vô nghĩa. |

**Quy tắc thực hành:** Bắt đầu kiểm thử **nghiêm ngặt**, sau đó chỉ nới những điều kiện có **lý do kỹ thuật hoặc nghiệp vụ**. Nếu thay `check_dtype=False` hay tăng `atol`, phải nêu rõ tại sao sự khác biệt được phép và bổ sung test bảo vệ những chiều còn quan trọng.

## 11. Quy trình kiểm thử trong phân tích dữ liệu

```mermaid
flowchart TD
    A["Câu hỏi kinh doanh và KPI"] --> B["Hợp đồng dữ liệu: grain, khóa, dtype, đơn vị"]
    B --> C["Dữ liệu ví dụ + đầu ra kỳ vọng có kiểm chứng"]
    C --> D["Kiểm thử pandas: nhãn, giá trị, kiểu, NA"]
    D --> E["Kiểm thử NumPy: shape, số học, dung sai"]
    E --> F["Bất biến: tổng nhóm, số khóa, giới hạn hợp lệ"]
    F --> G{"Đạt?"}
    G -->|Không| H["Phân loại sai lệch, sửa logic hoặc làm rõ định nghĩa"]
    H --> B
    G -->|Có| I["Báo cáo KPI kèm phạm vi và chất lượng dữ liệu"]
```

Nên giữ test gần mã biến đổi, chạy lại khi thay cấu trúc bảng, phiên bản thư viện, logic join hoặc nghiệp vụ. Nếu một test thất bại sau thay đổi định nghĩa **có chủ đích**, cần cập nhật hợp đồng và giá trị kỳ vọng qua quy trình đánh giá, không đơn giản xóa test để “xanh”.

Khi test phục vụ mô hình thống kê, còn cần kiểm tra về dữ liệu huấn luyện, chia tập, rò rỉ thông tin, tính tái lập và đánh giá ngoài mẫu. Các hàm `pandas.testing`/`numpy.testing` **không thể thay thế** kiểm định giả thuyết thống kê, đánh giá tác động nhân quả hoặc kiểm định chất lượng mô hình theo dữ liệu thực tế.

## 12. Bài tập thực hành

Hãy dựa trên bộ dữ liệu và các đoạn mã ở mục 3; tự dự đoán trước khi xem lời giải.

**Bài 1 — Kiểm tra giá trị.** Trong bảng KPI mẫu, ai đó sửa `confirmed_orders` của HCM từ 2 thành 3 nhưng giữ nguyên số tiền 250.000 VND. `assert_frame_equal` với `check_exact=True` có phát hiện không? Bất biến `confirmed_orders <= total_orders` có phát hiện không?

**Bài 2 — Đổi nhãn.** Hai hàng HCM và HN bị đổi vị trí khi xuất báo cáo, nhưng tên thành phố và mọi số liệu vẫn đi cùng hàng tương ứng. Khi nào nên xem là lỗi? Nêu hai cách kiểm thử tùy hợp đồng.

**Bài 3 — Dtype và dữ liệu thiếu.** `expected` có cột `amount_vnd` kiểu `Int64` gồm `[100000, pd.NA]`, còn `actual` có `float64` với `[100000.0, NaN]`. Vì sao `check_dtype=True` hữu ích? Có nên dùng `fillna(0)` để test qua?

**Bài 4 — Tolerance.** Với `desired=0.10` và `actual=0.10000001`, `rtol=1e-6`, `atol=1e-9`: phép kiểm thử `assert_allclose` đạt không? Hãy tính ngưỡng sai số.

**Bài 5 — Sai số gần 0.** Nếu `desired=0`, `actual=1e-9`, `rtol=0.01` và `atol=0`, có đạt không? Vì sao không thể chỉ dựa vào `rtol`?

**Bài 6 — Join nhân dòng.** Một bảng giá có hai dòng trùng `booking_id="B002"`. Join với `orders` rồi tính tổng, hàng B002 xuất hiện hai lần. Nên thêm phép kiểm nào ở bước ghép và ở bước tính KPI?

**Bài 7 — Chọn công cụ.** Nếu cần so sánh hai `DataFrame` chứa thành phố, ngày, tổng đơn và tỷ lệ chuyển đổi: nên chỉ dùng `np.testing.assert_allclose(df1.to_numpy(), df2.to_numpy())` hay nên giữ so sánh bằng pandas? Vì sao?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** `assert_frame_equal` **phát hiện** 3 khác 2. Bất biến `confirmed_orders <= total_orders` **không phát hiện** vì 3 <= 3 vẫn đúng. Cần test kỳ vọng giá trị và đối soát tổng xác nhận nguồn.
- **Bài 2:** Nếu yêu cầu xuất bảng có thứ tự cố định, test nghiêm ngặt phải thất bại. Nếu chỉ quan tâm ánh xạ thành phố → số liệu, đặt `city` làm index duy nhất rồi so `check_like=True` hoặc `sort_index` trước khi so; không bỏ qua kiểm tra nhãn.
- **Bài 3:** `Int64` nullable và `float64` có khác biệt về schema, độ chính xác và cách diễn giải dữ liệu thiếu. `check_dtype=True` bắt lỗi; không được thay `pd.NA` bằng 0 chỉ để kiểm thử qua nếu 0 không phải giá trị thực.
- **Bài 4:** Sai khác `1e-8`; ngưỡng `1e-9 + 1e-6 × 0.10 = 1.01e-7`. **Đạt** vì `1e-8 <= 1.01e-7`.
- **Bài 5:** **Không đạt**, vì `rtol × |desired| = 0` và `atol=0`, trong khi sai khác là `1e-9`. Gần 0 cần cân nhắc `atol` theo ý nghĩa đại lượng.
- **Bài 6:** Dùng `merge(validate="many_to_one")` nếu bảng đơn là bên trái và bảng giá được kỳ vọng mỗi khóa một dòng, hoặc `validate="one_to_one"` khi cả hai đều phải duy nhất. Kiểm tra `booking_id` trước/sau ghép, số dòng và tổng theo grain; không dùng `drop_duplicates` để che dữ liệu giá trùng.
- **Bài 7:** **Giữ pandas.testing** để kiểm tra index/columns, dtype, giá trị thiếu và nhãn thành phố/ngày. Sau đó có thể dùng `numpy.testing.assert_allclose` cho phần mảng số tính gần đúng **nếu** đã cố định rõ thứ tự, shape và mapping nhãn.

</details>

## Ghi nhớ

- **Giá trị đúng thôi chưa đủ:** kết quả phân tích còn cần đúng **nhãn, thứ tự khi có ý nghĩa, kiểu dữ liệu và số thiếu**.
- Dùng `pandas.testing.assert_frame_equal`, `assert_series_equal` và `assert_index_equal` để bảo vệ hợp đồng `DataFrame`/`Series`/`Index`.
- Dùng `numpy.testing.assert_array_equal` cho kết quả chính xác và `assert_allclose` cho số học gần đúng; **ghi rõ `rtol`, `atol`**.
- Đếm đơn và cộng tiền nguyên thường cần **khớp chính xác**; tỷ lệ/dự báo dạng float có thể dùng dung sai kỹ thuật nhưng không được nhầm với ngưỡng nghiệp vụ hoặc ý nghĩa thống kê.
- Kết hợp **đầu ra kỳ vọng, kiểm tra bất biến, dữ liệu lỗi có chủ đích và đối soát grain/khóa** để phát hiện lỗi trước khi dùng KPI làm căn cứ quyết định.

