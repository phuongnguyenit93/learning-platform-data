# Phân biệt resample theo kỳ với rolling theo số dòng hoặc thời gian

Một nhóm tăng trưởng nhìn biểu đồ và nói: “Tổng đơn thuê của ba ngày gần nhất tăng lên 8 đơn”. Nhóm phân tích khác cũng dùng dữ liệu đó nhưng báo **5 đơn**, dù cả hai đều dùng pandas và cùng nói “cửa sổ ba”. Hai con số có thể **đều được tính đúng theo cú pháp** nhưng trả lời những câu hỏi khác nhau: ba **dòng quan sát gần nhất**, ba **ngày lịch vừa qua**, hay một **kỳ ba ngày cố định**?

Bài học thuộc chương **NumPy và pandas nâng cao** trong học phần **DATA_ANALYTICS**. Học phần hướng đến chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở bài này, ta dùng pandas để phân biệt ba cách đặt “cửa sổ” thời gian, chọn cách tính theo mục tiêu kinh doanh và ngăn những sai lệch do ngày thiếu, mẫu số, múi giờ hoặc thông tin tương lai.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `resample()` **gom bản ghi vào các kỳ cố định**, còn `rolling()` **tính thống kê trên những cửa sổ trượt có thể chồng lấn**.
2. Phân biệt `rolling(window=3)` (ba dòng quan sát) và `rolling("3D")` (các quan sát trong khoảng ba ngày tính lùi theo thời gian).
3. Sử dụng `DatetimeIndex`, `sort_index()`, `resample("D")`, `resample("3D")`, `rolling(3)` và `rolling("3D")` với dữ liệu không đều theo ngày.
4. Hiểu ảnh hưởng của `closed`, `label`, `origin`, `min_periods`, thiếu ngày và múi giờ.
5. Kết hợp **resample rồi rolling** để tính tổng/trung bình trượt trên **ngày lịch** khi dữ liệu nguồn chưa đều.
6. Chọn cách tính tỷ lệ chuyển đổi có tử số, mẫu số đúng; tránh trung bình các tỷ lệ ngày và tránh **data leakage** trong dự báo.

## 2. Phân biệt ngay từ câu hỏi kinh doanh

| Kỹ thuật | Cửa sổ được xác định bằng | Các nhóm/cửa sổ có chồng lấn? | Phù hợp khi hỏi |
|---|---|---|---|
| **`resample("D")`** | Các ngày lịch cố định, ví dụ 00:00–trước 00:00 ngày sau | **Không** | “Mỗi ngày có bao nhiêu đơn?” |
| **`resample("3D")`** | Các khối ba ngày cố định được neo theo lịch hoặc `origin` | **Không** | “Mỗi kỳ ba ngày cố định có bao nhiêu đơn?” |
| **`rolling(window=3)`** | **Ba dòng** liên tiếp trong thứ tự dữ liệu | **Có** | “Trung bình ba lần quan sát gần nhất là bao nhiêu?” |
| **`rolling("3D")`** | Khoảng **ba ngày tính lùi từ mỗi mốc thời gian** | **Có** | “Trong ba ngày gần thời điểm này, tổng đơn là bao nhiêu?” |
| **`resample("D").sum().rolling(3)`** | Đưa dữ liệu về **mỗi ngày** rồi lấy **ba ngày liên tiếp** | **Có sau resample** | “Tổng ba ngày lịch liên tiếp, kể cả ngày không có đơn, là bao nhiêu?” |

**Điểm mấu chốt:** số `3` trong `rolling(3)` **không có nghĩa là ba ngày**. Nó là ba hàng dữ liệu, trừ khi bảng đã được chuẩn hóa để mỗi ngày có đúng một hàng. Ngược lại, `"3D"` là một khoảng thời gian; số quan sát trong khoảng đó có thể là một, hai, ba hoặc rất nhiều dòng.

~~~mermaid
flowchart TD
    A["Bài toán kinh doanh cần tổng hợp theo thời gian"] --> B{"Muốn kết quả cho kỳ cố định?"}
    B -- "Có" --> C["resample: nhóm theo ngày, tuần, tháng hoặc kỳ có neo"]
    B -- "Không" --> D{"Cửa sổ tính theo hàng hay độ dài thời gian?"}
    D -- "Số quan sát" --> E["rolling(window=3): ba hàng gần nhất"]
    D -- "Khoảng thời gian" --> F["rolling('3D'): quan sát trong ba ngày lùi"]
    C --> G{"Muốn làm mượt theo nhiều kỳ?"}
    G -- "Có" --> H["resample trước, rolling sau"]
    G -- "Không" --> I["Dùng bảng tổng hợp theo kỳ"]
~~~

Không có lựa chọn nào tốt hơn cho **mọi** câu hỏi. Lựa chọn đúng phụ thuộc vào **mốc thời gian, đơn vị quan sát và quyết định** mà KPI hỗ trợ.

## 3. Dữ liệu giả định: các ngày có đơn không liên tục

Giả sử một nền tảng cho thuê thiết bị lưu tổng các phiên đủ điều kiện và đơn thuê hoàn tất tại những ngày có hoạt động. Mỗi dòng ở ví dụ đại diện cho **một ngày UTC có ghi nhận hoạt động**; không phải một giao dịch đơn lẻ.

**Toàn bộ dữ liệu và giả định trong bài chỉ phục vụ học tập**, không phải số liệu của một hệ thống thực tế.

| Ngày UTC | Phiên đủ điều kiện (`eligible_sessions`) | Đơn hoàn tất (`completed_orders`) | Giá trị đơn hoàn tất giả định (`value_vnd`) |
|---|---:|---:|---:|
| 01/11/2026 | 10 | 2 | 200.000 |
| 02/11/2026 | 5 | 1 | 100.000 |
| 04/11/2026 | 12 | 3 | 450.000 |
| 07/11/2026 | 3 | 1 | 120.000 |
| 08/11/2026 | 20 | 4 | 600.000 |
| 10/11/2026 | 8 | 2 | 360.000 |
| **Tổng** | **58** | **13** | **1.830.000** |

Các ngày 03/11, 05/11, 06/11 và 09/11 **không có dòng nguồn**. Để minh họa resample về ngày, ta **giả định đã đối soát với hệ thống nguồn rằng đây là ngày hoạt động bằng 0**, không phải ngày bị thiếu dữ liệu do lỗi ghi log. Trong dự án thật, phải xác minh giả định này; pandas không thể tự phân biệt **“không có sự kiện”** với **“sự kiện không được nạp”**.

Cột `value_vnd` là giá trị minh họa của đơn hoàn tất, chưa khẳng định là doanh thu thực thu hay lợi nhuận. Nếu tính KPI tài chính, phải xác định thêm giảm giá, hoàn tiền và chi phí liên quan.

### 3.1. Tạo bộ dữ liệu tự chạy bằng pandas

Đoạn mã dưới đây không cần tệp bên ngoài. Mỗi ngày được biểu diễn ở **00:00 UTC**, giúp các ví dụ về biên ngày có thể đối chiếu dễ dàng.

~~~python
import pandas as pd
import numpy as np

df = pd.DataFrame({
    "event_date": pd.to_datetime([
        "2026-11-01",
        "2026-11-02",
        "2026-11-04",
        "2026-11-07",
        "2026-11-08",
        "2026-11-10",
    ], utc=True),
    "eligible_sessions": [10, 5, 12, 3, 20, 8],
    "completed_orders": [2, 1, 3, 1, 4, 2],
    "value_vnd": [200_000, 100_000, 450_000,
                  120_000, 600_000, 360_000],
})

# Chỉ số thời gian phải được sắp theo thứ tự tăng dần.
df = df.sort_values("event_date").set_index("event_date")

assert isinstance(df.index, pd.DatetimeIndex)
assert df.index.is_monotonic_increasing
assert df.index.is_unique
assert len(df) == 6
assert df["eligible_sessions"].sum() == 58
assert df["completed_orders"].sum() == 13
assert df["value_vnd"].sum() == 1_830_000

print(df)
~~~

**Tại sao dùng `DatetimeIndex`?** `resample("D")` và `rolling("3D")` cần một trục thời gian thích hợp (chẳng hạn `DatetimeIndex`); một cột ngày còn ở dạng chuỗi không đủ để tính cửa sổ thời gian đúng. Có thể dùng tham số `on="event_date"` với DataFrame chưa đặt index, nhưng phải bảo đảm cột đó thật sự là datetime và được sắp xếp phù hợp.

## 4. `resample()`: gom dữ liệu thành các kỳ thời gian **không chồng lấn**

`resample` gần với `groupby`, nhưng cách tạo nhóm dựa trên lịch. Mỗi bản ghi được đưa vào **một kỳ** theo quy tắc ranh giới, nhãn và múi giờ.

### 4.1. Tổng hợp theo từng ngày lịch

~~~python
daily = df.resample("D").sum()

print(daily[["eligible_sessions", "completed_orders"]])
print("Số ngày trong khoảng:", len(daily))  # 10
~~~

Với quy ước có thể xác nhận ngày không có dòng nguồn bằng **0 hoạt động**, kết quả như sau:

| Ngày UTC | Phiên đủ điều kiện | Đơn hoàn tất |
|---|---:|---:|
| 01/11 | 10 | 2 |
| 02/11 | 5 | 1 |
| 03/11 | 0 | 0 |
| 04/11 | 12 | 3 |
| 05/11 | 0 | 0 |
| 06/11 | 0 | 0 |
| 07/11 | 3 | 1 |
| 08/11 | 20 | 4 |
| 09/11 | 0 | 0 |
| 10/11 | 8 | 2 |

Từ sáu dòng nguồn, `resample("D")` tạo **mười kỳ ngày** từ 01/11 đến 10/11. Hàm `sum()` trong ví dụ trả **0** cho kỳ không có dòng. Việc này chỉ có ý nghĩa **không phát sinh hoạt động** nếu hệ thống nguồn đã đủ dữ liệu và định nghĩa của KPI cho phép 0.

**Không nên** mặc định ngày bị thiếu do job ingest lỗi cũng là 0. Ở phần xử lý missing, ta sẽ phân biệt **ngày rỗng do không có sự kiện** với **ngày không đủ dữ liệu**.

### 4.2. Chia thành các kỳ ba ngày cố định

~~~python
by_fixed_3d = df.resample(
    "3D",
    origin="start_day",
    label="left",
    closed="left",
).agg({
    "eligible_sessions": "sum",
    "completed_orders": "sum",
    "value_vnd": "sum",
})

print(by_fixed_3d[["eligible_sessions", "completed_orders"]])
~~~

`origin="start_day"` neo các kỳ cố định từ đầu ngày đầu tiên có dữ liệu (01/11/2026 UTC trong ví dụ). `closed="left"` đưa thời điểm bằng đầu kỳ vào kỳ đó và loại thời điểm bằng cuối kỳ. `label="left"` dùng **đầu kỳ** làm tên hàng.

| Nhãn đầu kỳ | Khoảng thời gian UTC | Phiên | Đơn hoàn tất |
|---|---|---:|---:|
| 01/11 | [01/11, 04/11) | 15 | 3 |
| 04/11 | [04/11, 07/11) | 12 | 3 |
| 07/11 | [07/11, 10/11) | 23 | 5 |
| 10/11 | [10/11, 13/11) | 8 | 2 |
| **Tổng** | | **58** | **13** |

Ký hiệu **[a, b)** nghĩa là gồm `a` và không gồm `b`. Ví dụ đơn tại **07/11 00:00** thuộc kỳ bắt đầu 07/11, **không** thuộc kỳ kết thúc tại mốc đó.

**Đặc tính quan trọng:** các kỳ **không chồng lên nhau**; một dòng nguồn chỉ thuộc một kỳ. Nhờ đó cộng tổng của các kỳ ba ngày bằng tổng toàn bộ dữ liệu (**13 đơn**), nếu không thay bộ lọc và không có lỗi nguồn.

### 4.3. `resample("W")`, `resample("MS")` và nhãn kỳ

~~~python
# Gom theo tuần, cần xác nhận ngày kết thúc và nhãn tuần.
weekly = df.resample("W").sum()

# Gom theo các tháng dương lịch, nhãn ở đầu tháng.
monthly = df.resample("MS").sum()
~~~

- `"D"`: ngày.
- `"W"`: kỳ tuần theo quy tắc mặc định của pandas (thường neo đến Chủ nhật). Có thể dùng neo cụ thể như `"W-MON"`, nhưng cần xác minh ranh giới, `closed` và `label`.
- `"MS"`: đầu tháng (*month start*); tạo các tháng lịch có nhãn đầu tháng.
- `"3D"`: khối ba ngày liên tiếp theo điểm neo, **không phải ba dòng dữ liệu**.

Cần phân biệt **kỳ lịch** với **khoảng thời gian tính lùi**. `resample("MS")` tạo tháng 11 và tháng 12; nó không tạo “30 ngày gần nhất” tại mỗi thời điểm. Đồng thời, `resample("3D")` không chạy cửa sổ ba ngày mới ở **mỗi dòng**.

Khi dùng kỳ cố định, ghi rõ **kỳ bắt đầu khi nào, kết thúc khi nào và ngày gắn nhãn là ngày nào**. Hai bảng có thể có số giống nhau nhưng nhãn khác nhau nếu đặt `label` khác, dẫn đến JOIN sai ngày trong dashboard.

### 4.4. Cẩn trọng với trung bình của các kỳ

~~~python
# Trung bình số đơn trên một NGÀY CÓ DÒNG QUAN SÁT:
mean_observed_day = df["completed_orders"].mean()  # 13/6 ≈ 2.167

# Trung bình số đơn trên MỖI NGÀY LỊCH trong khoảng 01–10/11:
mean_calendar_day = daily["completed_orders"].mean()  # 13/10 = 1.3
~~~

Hai kết quả trả lời hai câu hỏi khác nhau: bình quân trên ngày có ghi nhận hoạt động và bình quân trên **mười ngày lịch**. Không được thay mẫu số mà không thay tên chỉ số.

Với dữ liệu sự kiện thô nhiều bản ghi/ngày, `df["completed_orders"].mean()` còn có thể là trung bình **trên dòng sự kiện**, không phải trên ngày. Phải xác định **grain** trước khi dùng `mean()`.

## 5. `rolling(window=3)`: ba **dòng** liên tiếp trong dữ liệu

Đây là cách trượt theo **số quan sát**, không căn cứ các dòng cách nhau bao nhiêu ngày.

~~~python
rolling_3rows = df["completed_orders"].rolling(
    window=3,
    min_periods=3,
).sum()

print(rolling_3rows)
~~~

| Ngày gắn kết quả | Ba dòng được lấy | Tổng đơn của ba dòng |
|---|---|---:|
| 01/11 | Chưa đủ 3 dòng | NaN |
| 02/11 | Chưa đủ 3 dòng | NaN |
| 04/11 | 01/11, 02/11, 04/11 | 6 |
| 07/11 | 02/11, 04/11, 07/11 | 5 |
| **08/11** | **04/11, 07/11, 08/11** | **8** |
| **10/11** | **07/11, 08/11, 10/11** | **7** |

Tại **08/11**, tổng bằng **3 + 1 + 4 = 8**. Nhưng ba dòng đó trải từ ngày 04/11 đến 08/11, tức phủ nhiều hơn ba ngày lịch. Nếu báo là “đơn của ba ngày gần nhất”, kết luận **sai định nghĩa**.

Tại **10/11**, ba dòng cuối gồm ngày 07/11, 08/11 và 10/11; có một khoảng trống ngày 09/11. Cửa sổ này trải hơn ba ngày lịch dù chỉ chứa ba dòng.

### 5.1. `min_periods`: bao nhiêu giá trị hợp lệ là đủ?

Với `rolling(3)`, `min_periods` mặc định bằng kích thước cửa sổ (3), nên hai vị trí đầu ra NaN do chưa đủ ba quan sát. Nếu dùng:

~~~python
partial_rows = df["completed_orders"].rolling(
    window=3, min_periods=1
).sum()
~~~

thì vị trí đầu tiên cho **2**, vị trí thứ hai cho **3**, dù **chưa đủ ba dòng**. Đây là **cửa sổ chưa trưởng thành**. Có thể cần cho dashboard, nhưng phải gắn nhãn và không so với cửa sổ đầy đủ như thể điều kiện tương đương.

**Lưu ý:** `min_periods` kiểm soát số **quan sát không thiếu** tối thiểu trong cửa sổ, không phải độ dài thời gian đã được quan sát. Nếu một dòng có NaN, cửa sổ ba dòng vẫn có thể chỉ có hai giá trị số hợp lệ.

### 5.2. Khi nào rolling theo số dòng là đúng?

Nó phù hợp nếu câu hỏi là:

- “Biến động của **ba phiên thử nghiệm gần nhất** như thế nào?”
- “Trung bình **năm ca xử lý hỗ trợ gần nhất**?”
- “Sau khi đã có **một dòng cho mỗi ngày lịch**, trung bình **bảy ngày** gần nhất?”

Tình huống cuối có điều kiện quan trọng: dữ liệu phải thực sự có **một hàng cho mọi ngày trong lịch cần xét**, và chính sách xử lý ngày thiếu phải rõ ràng.

## 6. `rolling("3D")`: cửa sổ trượt theo **độ dài thời gian**

Với `DatetimeIndex` tăng dần, có thể yêu cầu tính tổng những quan sát nằm trong **ba ngày tính lùi từ mỗi timestamp**.

~~~python
rolling_3days = df["completed_orders"].rolling(
    window="3D",
    min_periods=1,
    closed="right",
).sum()

print(rolling_3days)
~~~

Với `closed="right"`, cửa sổ tại mốc `t` là **(t − 3 ngày, t]**: chứa mốc hiện tại nhưng **không** chứa thời điểm đúng ba ngày trước. Cách viết tường minh giúp người khác không nhầm về biên.

| Ngày đánh giá UTC | Các ngày có bản ghi trong (t−3D, t] | Tổng đơn |
|---|---|---:|
| 01/11 | 01/11 | 2 |
| 02/11 | 01/11, 02/11 | 3 |
| 04/11 | 02/11, 04/11 | 4 |
| 07/11 | 07/11 | 1 |
| **08/11** | **07/11, 08/11** | **5** |
| **10/11** | **08/11, 10/11** | **6** |

**Tại 08/11:** khoảng thời gian xét là **sau 05/11 00:00 đến hết 08/11 00:00**. Chỉ có ngày 07/11 và 08/11 với tổng **1 + 4 = 5**. Ngày 04/11 không nằm trong khoảng này dù là dòng thứ ba tính từ cuối.

**Tại 10/11:** khoảng xét là **sau 07/11 00:00 đến hết 10/11 00:00**. Do mốc 07/11 nằm đúng biên trái nên **bị loại**; kết quả là **4 + 2 = 6**. Nếu sử dụng `closed="both"`, mốc biên trái có thể được tính vào, làm kết quả khác. Vì vậy cần chốt biên theo định nghĩa KPI.

### 6.1. Số dòng trong cửa sổ thời gian không cố định

`rolling("3D")` có thể gặp:

- Hai dòng trong ba ngày tại 08/11.
- Một dòng tại 07/11.
- Hàng trăm dòng nếu dữ liệu là các sự kiện mức giao dịch.
- Không đủ quan sát để tính chỉ số ổn định tại đầu chuỗi.

Pandas không tự tạo thêm hàng cho ngày chưa xuất hiện khi gọi `rolling("3D")`. Nó chỉ xét các **dòng hiện có** nằm trong khoảng thời gian tương ứng.

### 6.2. `min_periods` không có nghĩa “đã đủ ba ngày”

~~~python
sparse = df["completed_orders"].rolling(
    window="3D", min_periods=2
).sum()
~~~

Yêu cầu trên cần **ít nhất hai giá trị không thiếu trong khoảng ba ngày**, không kiểm tra rằng **đã quan sát đủ từng ngày lịch**. Một cửa sổ chỉ có hai sự kiện trong cùng 10 phút vẫn có thể đạt `min_periods=2`.

Nếu mục tiêu là “có dữ liệu hợp lệ cho đủ ba ngày lịch”, cần **tạo trục ngày lịch**, xác định ngày 0 đã được xác minh và ngày chưa biết rồi đặt quy tắc kiểm tra độ phủ. Không thể thay thế kiểm tra độ phủ bằng `min_periods` trên dữ liệu sự kiện không đều.

### 6.3. Điều kiện thời gian của rolling

- Trục thời gian phải là kiểu phù hợp; các cửa sổ như `"3D"` yêu cầu chỉ số thời gian hoặc cột `on=` có kiểu datetime/timedelta tương thích.
- Phải **sắp xếp tăng dần** theo thời gian trong nhóm được tính; không dựa vào thứ tự dòng file.
- Các timestamp trùng nhau vẫn có thể là sự kiện hợp lệ, nhưng kết quả tại các dòng trùng có thể phụ thuộc **thứ tự các dòng** đối với những cửa sổ có biên trùng. Khi mục tiêu là thống kê **theo ngày**, nên tổng hợp về ngày trước nếu cần kết quả bất biến theo thứ tự sự kiện.
- Các nguồn có timestamp thiếu hoặc sai múi giờ phải được xử lý trước. `rolling("3D")` không tự sửa ngày sai.

## 7. So sánh ba kết quả trên **cùng bộ dữ liệu**

Bảng này là lõi của bài học:

| Vị trí quan sát | `rolling(3)`: ba dòng | `rolling("3D")`: ba ngày lùi | Nhận xét |
|---|---:|---:|---|
| **08/11** | **8 đơn** | **5 đơn** | `rolling(3)` lấy thêm 04/11 nằm ngoài ba ngày |
| **10/11** | **7 đơn** | **6 đơn** | Dòng 07/11 nằm đúng biên trái, nên time-based với `closed="right"` loại ra |

Còn `resample("3D")` không trả kết quả riêng “tại 08/11” theo cách trên. Nó đặt 08/11 vào **kỳ cố định 07/11–trước 10/11**, tổng **5 đơn** cho toàn kỳ, gắn nhãn **07/11**. Con số **5** tình cờ trùng tổng rolling ba ngày tại 08/11 trong ví dụ; **ý nghĩa và thời điểm cập nhật khác nhau**.

Truy vấn kiểm tra nhanh bằng Python:

~~~python
t08 = pd.Timestamp("2026-11-08", tz="UTC")
t10 = pd.Timestamp("2026-11-10", tz="UTC")

assert rolling_3rows.loc[t08] == 8.0
assert rolling_3days.loc[t08] == 5.0
assert rolling_3rows.loc[t10] == 7.0
assert rolling_3days.loc[t10] == 6.0

assert by_fixed_3d.loc[
    pd.Timestamp("2026-11-07", tz="UTC"),
    "completed_orders",
] == 5

print("Ba dòng tại 08/11:", rolling_3rows.loc[t08])  # 8
print("Ba ngày tại 08/11:", rolling_3days.loc[t08])  # 5
~~~

Nếu một dashboard đặt nhãn “**3-day moving sum**” nhưng thực hiện `rolling(3)` trên bảng không đều ngày, dashboard có thể gây hiểu nhầm ngay cả khi không có lỗi chạy chương trình.

## 8. Kết hợp `resample` và `rolling`: làm việc theo ngày lịch liên tục

Để tính đúng **tổng ba ngày lịch liên tiếp** (kể cả ngày có 0 đơn), có thể:

1. Đưa dữ liệu về **một dòng/mỗi ngày** bằng `resample("D")`.
2. Xác nhận **ngày không có bản ghi** nghĩa là 0 hoạt động hay **dữ liệu bị thiếu**.
3. Gọi `rolling(3)` trên dãy ngày đã có khoảng cách đều.

~~~python
daily = df.resample("D").sum()

daily["orders_3_calendar_days"] = (
    daily["completed_orders"]
    .rolling(window=3, min_periods=3)
    .sum()
)

print(daily[[
    "completed_orders", "orders_3_calendar_days"
]])
~~~

Trong dữ liệu mẫu, các ngày rỗng đã được xác minh là không có hoạt động, nên các giá trị 0 do `resample("D").sum()` được chấp nhận.

| Ngày UTC | Đơn trong ngày | Tổng 3 ngày lịch gần nhất |
|---|---:|---:|
| 01/11 | 2 | NaN |
| 02/11 | 1 | NaN |
| 03/11 | 0 | 3 |
| 04/11 | 3 | 4 |
| 05/11 | 0 | 3 |
| 06/11 | 0 | 3 |
| 07/11 | 1 | 1 |
| 08/11 | 4 | **5** |
| 09/11 | 0 | 5 |
| 10/11 | 2 | **6** |

Tại **08/11**, ba ngày lịch là **06/11, 07/11, 08/11**: **0 + 1 + 4 = 5**. Tại **10/11**, ba ngày lịch là **08/11, 09/11, 10/11**: **4 + 0 + 2 = 6**.

Hai kết quả trùng `rolling("3D")` trên những mốc sự kiện này vì dữ liệu nằm đúng **00:00 UTC**, mỗi ngày có tối đa một dòng, và những ngày không có bản ghi thực sự có hoạt động 0. **Không mặc định chúng luôn trùng** nếu timestamp nằm rải trong ngày, có nhiều sự kiện hoặc dữ liệu thiếu chưa được phân loại.

### 8.1. `resample("D")` rồi rolling khác `rolling("3D")` trực tiếp khi nào?

| Khác biệt | Rolling theo thời gian trên sự kiện | Resample ngày rồi rolling theo 3 dòng |
|---|---|---|
| **Mốc đánh giá** | Ở từng timestamp của dòng nguồn | Ở từng ngày lịch |
| **Khoảng thời gian** | Ví dụ ba ngày tính lùi từ 15:30 tại thời điểm sự kiện | Ba ngày lịch đầy đủ theo quy tắc gắn nhãn |
| **Ngày không có sự kiện** | Không tự tạo hàng | Có thể xuất hiện hàng 0 hoặc missing tùy xử lý |
| **Nhiều sự kiện/ngày** | Có thể có nhiều kết quả trong cùng ngày | Có một kết quả/ngày sau tổng hợp |
| **Mục đích** | Phát hiện biến động khi sự kiện mới đến | Dashboard KPI theo ngày, xu hướng trên lịch |

Nếu nhu cầu là “**số đơn của 72 giờ gần nhất tại 15:30**”, rolling `"3D"` trực tiếp trên timestamp sự kiện phù hợp hơn. Nếu nhu cầu là “**tổng đơn của ngày hôm nay và hai ngày lịch trước**”, resample về ngày rồi rolling ba dòng thường diễn đạt rõ ràng hơn.

### 8.2. Thay đổi cỡ cửa sổ và `min_periods`

~~~python
daily["avg_7_days"] = (
    daily["completed_orders"]
    .rolling(window=7, min_periods=7)
    .mean()
)

daily["sum_7_days_partial"] = (
    daily["completed_orders"]
    .rolling(window=7, min_periods=1)
    .sum()
)
~~~

Cột `avg_7_days` chỉ có giá trị khi đã có bảy ngày với số liệu không thiếu. Cột `sum_7_days_partial` cho kết quả kể từ ngày đầu, nhưng các giá trị đầu chuỗi dựa trên **ít hơn bảy ngày**. Khi so sánh giai đoạn đầu với những giai đoạn đủ bảy ngày, phải nêu khác biệt này.

Một cách khác là giữ `min_periods=7` và đánh dấu trạng thái **“chưa đủ cửa sổ”** ở đầu chuỗi. Đây thường là lựa chọn an toàn nếu KPI được trình bày như mức trung bình bảy ngày đầy đủ.

## 9. Missing và ngày không có sự kiện: phân biệt 0 với “chưa biết”

Đây là điểm dễ làm hỏng kết quả thực tế nhất.

Giả sử ngày 06/11 không có dòng nguồn. Có ít nhất hai khả năng:

- **Không phát sinh sự kiện thật:** 0 phiên và 0 đơn là đúng.
- **Pipeline ghi log bị gián đoạn:** số phiên và đơn của ngày đó **chưa biết**. Gán 0 sẽ kéo thấp tổng và tạo một khoảng giảm giả.

`resample("D").sum()` trên bảng chỉ có những ngày phát sinh bản ghi có thể cho **0** ở cả hai trường hợp. **pandas không thể suy luận nguyên nhân dữ liệu vắng mặt**.

### 9.1. Báo riêng mức độ phủ dữ liệu nguồn

~~~python
daily_sum = df.resample("D").sum()

# Đếm số dòng nguồn trong từng ngày lịch.
rows_in_source_day = df["completed_orders"].resample("D").size()

coverage = pd.DataFrame({
    "source_rows": rows_in_source_day,
    "completed_orders_sum": daily_sum["completed_orders"],
})
coverage["has_source_row"] = coverage["source_rows"].gt(0)

print(coverage.loc["2026-11-03":"2026-11-06"])
~~~

Ngày 03/11, 05/11, 06/11 có `source_rows = 0`. Đó là tín hiệu **không có dòng** chứ chưa tự chứng minh **không có đơn**. Với ví dụ này, ta đã giả định các ngày đó được bên nguồn xác nhận 0 hoạt động nên có thể dùng tổng 0. Trong dữ liệu thật, cần đối soát tình trạng ingest hoặc heartbeat.

### 9.2. Nếu ngày không có dòng là dữ liệu chưa đủ

Không nên thay chúng bằng 0. Có thể gắn NA ở những ngày không có bản ghi:

~~~python
# Chỉ là một phương án kiểm tra thận trọng:
# ngày không có dòng nguồn được coi là chưa xác minh.
uncertain_daily = daily_sum["completed_orders"].where(
    rows_in_source_day.gt(0),
    pd.NA,
)

strict_3_days = uncertain_daily.rolling(
    window=3,
    min_periods=3,
).sum()

print(strict_3_days.loc["2026-11-08"])
# NaN: cửa sổ 06/11–08/11 có ngày 06/11 chưa xác minh
~~~

Với chính sách này, cửa sổ **chưa đủ độ phủ** trả NaN thay vì số 5. Tuy nhiên, cách làm chỉ là **quy tắc an toàn khi chưa xác minh**; nó không cho biết ngày nào thực sự 0. Sau khi xác minh ngày 06/11 là 0 hoạt động, có thể cập nhật dữ liệu đã được thẩm định để tính KPI.

### 9.3. Tránh forward fill các số đếm

`ffill()` thường thích hợp cho một số **trạng thái tồn kho** hoặc giá trị giữ nguyên đến khi có cập nhật, nếu hợp đồng nghiệp vụ cho phép. Nhưng với **số đơn trong ngày**, dùng `ffill()` sẽ sao chép số đơn ngày hôm trước sang ngày không có dữ liệu, tạo đơn **không hề xảy ra**.

Đặc biệt không lấy một bảng doanh thu/ngày rồi `ffill()` theo phản xạ. Phải phân biệt biến **stock** (mức tại thời điểm) với biến **flow** (lượng phát sinh trong kỳ).

## 10. Cách tính tỷ lệ chuyển đổi trong cửa sổ trượt

Một KPI thường gặp là **tỷ lệ đơn hoàn tất trên phiên đủ điều kiện**. Tính trung bình tỷ lệ của từng ngày có thể cho kết quả sai nếu số phiên từng ngày khác nhau.

Ngày **07/11**: 1/3 ≈ **33,33%**. Ngày **08/11**: 4/20 = **20%**. Trung bình không trọng số của hai tỷ lệ là **26,67%**, nhưng tỷ lệ đúng cho toàn bộ 23 phiên ở hai ngày là:

\[
\frac{1+4}{3+20} = \frac{5}{23} \approx 21{,}74\%.
\]

Đó là khác biệt giữa **trung bình các tỷ lệ** và **tỷ lệ của tổng số đếm**.

### 10.1. Tính từ tổng tử số và mẫu số

~~~python
# Cửa sổ ba ngày tính lùi tại mỗi timestamp có dữ liệu.
rolling_counts = (
    df[["completed_orders", "eligible_sessions"]]
    .rolling(window="3D", min_periods=1, closed="right")
    .sum()
)

rolling_counts["completion_rate_3d"] = (
    rolling_counts["completed_orders"]
    / rolling_counts["eligible_sessions"].replace(0, np.nan)
)

t08 = pd.Timestamp("2026-11-08", tz="UTC")
print(rolling_counts.loc[t08, "completed_orders"])   # 5
print(rolling_counts.loc[t08, "eligible_sessions"])  # 23
print(rolling_counts.loc[t08, "completion_rate_3d"]) # 5/23 ≈ 0.2174
~~~

Không chia trực tiếp cho 0: mẫu số bằng 0 thường có nghĩa tỷ lệ **không xác định**, không mặc định là tỷ lệ 0%. Nên ghi trạng thái thiếu hoặc không áp dụng và xem lý do nghiệp vụ.

### 10.2. Tỷ lệ theo kỳ cố định

~~~python
rate_by_3day_period = (
    by_fixed_3d["completed_orders"]
    / by_fixed_3d["eligible_sessions"].replace(0, np.nan)
)

print(rate_by_3day_period)
# Kỳ 01/11: 3/15 = 20.00%
# Kỳ 04/11: 3/12 = 25.00%
# Kỳ 07/11: 5/23 ≈ 21.74%
# Kỳ 10/11: 2/8  = 25.00%
~~~

Nếu `by_fixed_3d` là kỳ cố định, tỷ lệ được tính **trên tổng của từng kỳ**. Nếu cần tỷ lệ trượt, phải cộng tử/mẫu trong **cùng cửa sổ trượt** trước khi chia. Không nên lấy `rolling(3).mean()` trên các tỷ lệ ngày rồi gọi đó là tỷ lệ tổng của ba ngày.

### 10.3. Khi dữ liệu có nhiều dòng cho cùng người dùng

Trong nền tảng đặt thuê, “phiên đủ điều kiện” và “người dùng đủ điều kiện” là **hai mẫu số khác nhau**. Khi cần tỷ lệ theo người dùng duy nhất, không thể chỉ cộng số user distinct của từng ngày nếu một người xuất hiện nhiều ngày. Cần giữ dữ liệu cấp user (hoặc cấu trúc tập hợp/sketch có quy tắc sai số) để tính distinct của **toàn cửa sổ**.

`resample` và `rolling` không tự xử lý trùng định danh giữa các kỳ. Đúng thời gian chưa đủ nếu **đơn vị đếm** sai.

## 11. Múi giờ, ranh giới và dữ liệu đến trễ

### 11.1. Chọn lịch của doanh nghiệp trước khi resample

Trong ví dụ, index là UTC. Nếu doanh nghiệp báo cáo theo **ngày tại Việt Nam**, cần chuyển **timestamp** sang `Asia/Ho_Chi_Minh` trước khi `resample("D")`:

~~~python
# df.index là DatetimeIndex có timezone UTC.
df_vn = df.tz_convert("Asia/Ho_Chi_Minh")
daily_vn = df_vn.resample("D").sum()
~~~

`tz_convert()` **chuyển cùng một thời điểm tuyệt đối** sang múi giờ khác; `tz_localize()` dùng để **gắn múi giờ cho timestamp chưa có timezone**. Nhầm hai hàm có thể khiến một giao dịch sát nửa đêm bị gán sang ngày/tháng sai.

Ví dụ một sự kiện lúc **30/11 18:00 UTC** là **01/12 01:00 tại Việt Nam**. Khi tính KPI theo tháng, sự kiện này thuộc **tháng 11 UTC** nhưng **tháng 12 theo giờ Việt Nam**.

Cũng cần xác nhận liệu câu hỏi yêu cầu **72 giờ thực** hay **ba ngày lịch địa phương**. Với các khu vực có đổi giờ mùa hè, ranh giới ngày lịch có thể không tương đương một số giờ cố định; khi đó cách resample theo lịch địa phương và rolling theo độ dài thời gian cần được chọn có chủ ý. Việt Nam hiện dùng UTC+7, nhưng một hệ thống nhiều quốc gia không thể dùng một múi giờ cho mọi thị trường mà không có quy định.

### 11.2. Biên cửa sổ

Hai biểu thức sau **khác nhau** nếu có dữ liệu đúng ở ranh giới:

~~~python
right_only = df["completed_orders"].rolling(
    "3D", closed="right"
).sum()

both_sides = df["completed_orders"].rolling(
    "3D", closed="both"
).sum()
~~~

Tại **10/11 00:00 UTC**, thời điểm **07/11 00:00 UTC** đúng ba ngày trước. Với `closed="right"`, bản ghi ngày 07/11 bị loại; với `closed="both"`, nó được tính vào. Vì vậy, cần ghi rõ khoảng **(t−3D, t]** hay **[t−3D, t]**, nhất là khi so sánh báo cáo giữa các hệ thống.

### 11.3. Dữ liệu đến trễ và thời điểm chốt

Một đơn hoàn tất lúc 23:55 ngày 07/11 có thể chỉ được đưa vào kho lúc 01:00 ngày 08/11. Nếu xem KPI của 07/11 vào hai thời điểm khác nhau, tổng có thể thay đổi.

Nên có cả **event_time** (thời điểm hoạt động thực sự diễn ra) và **ingested_at** (thời điểm hệ thống nhận). Cần ghi:

- Thời điểm **chốt snapshot** của báo cáo.
- Chính sách cập nhật lại ngày/kỳ cũ khi có bản ghi đến trễ.
- Cách thông báo **restate** số liệu đã công bố.
- Cửa sổ nào chưa đủ dữ liệu, dù đã đủ số ngày lịch.

Một phép `rolling` chính xác về mặt số học vẫn có thể sai cho vận hành nếu đầu vào chỉ mới nạp một phần.

## 12. Rolling theo nhóm: tránh trộn các thị trường và phân khúc

Giả sử dữ liệu thuộc nhiều khu vực. Tính rolling trên toàn bộ bảng sẽ trộn đơn của Hà Nội và TP.HCM nếu không phân nhóm.

~~~python
events = pd.DataFrame({
    "region": ["HN", "HN", "HN", "HCM", "HCM"],
    "event_time": pd.to_datetime([
        "2026-11-01", "2026-11-02", "2026-11-04",
        "2026-11-01", "2026-11-03",
    ], utc=True),
    "completed_orders": [1, 2, 3, 2, 5],
})

# Mỗi khu vực được sắp riêng theo thời gian.
events = events.sort_values(["region", "event_time"])

by_region = (
    events.groupby("region")
    .rolling(window="3D", on="event_time", min_periods=1)
    ["completed_orders"]
    .sum()
)

print(by_region)
~~~

Truy vấn trả về tổng trượt **riêng trong từng region**. Kết quả nhóm có thể mang **MultiIndex**, nên trước khi JOIN về bảng gốc phải kiểm tra khóa và thứ tự index. Không nên gán kết quả `by_region.to_numpy()` ngược vào DataFrame đã xáo thứ tự vì có thể gắn số liệu của thị trường này cho thị trường khác.

Nếu muốn **kỳ ngày lịch cho từng khu vực**, có thể nhóm theo region rồi resample theo ngày ở từng nhóm, nhưng phải quyết định xử lý ngày không hoạt động và tình trạng thiếu dữ liệu **riêng cho từng khu vực**.

### 12.1. Cảnh báo thiên lệch khi phân khúc thay đổi

Nếu tuần này có thêm nhiều khu vực hoặc nguồn truy cập mới, tổng đơn rolling toàn hệ thống có thể tăng chỉ vì **phạm vi quan sát mở rộng**, không phải tỷ lệ chuyển đổi của từng khu vực được cải thiện. Nên xem đồng thời:

- Tổng theo cùng phạm vi địa lý/sản phẩm.
- Tỷ lệ trên mẫu số phù hợp.
- Số khu vực/ngày có dữ liệu.
- Phân tích theo cohort hoặc phân khúc có quy tắc xác định từ trước.

Cửa sổ thời gian đúng không thay thế việc kiểm tra **cơ cấu quần thể**.

## 13. Chọn cách tính theo tình huống thực tế

| Tình huống | Cách làm phù hợp | Cảnh báo |
|---|---|---|
| Tổng đơn theo từng ngày kinh doanh | `resample("D").sum()` sau khi chuyển múi giờ | Xác minh ngày 0 hay ngày thiếu |
| Tổng đơn theo tuần/tháng lịch | `resample("W")` / `resample("MS")` | Ghi rõ ranh giới, nhãn kỳ |
| Bình quân ba lần đo thiết bị gần nhất | `rolling(3).mean()` trên thứ tự đo | Ba lần đo không nhất thiết cách nhau đều |
| Tổng giao dịch trong 72 giờ đến từng sự kiện | `rolling("3D").sum()` trên DatetimeIndex UTC | Biên và `min_periods` |
| Tổng đơn của hôm nay và hai ngày lịch trước | `resample("D").sum().rolling(3).sum()` | Chỉ điền 0 nếu ngày không có sự kiện được xác minh |
| Xu hướng trung bình bảy ngày của KPI ngày | Resample ngày, rồi `rolling(7).mean()` | Cửa sổ chưa đủ bảy ngày; KPI tỷ lệ phải tính tử/mẫu |
| Tỷ lệ chuyển đổi ba ngày trượt | Rolling tổng số đơn và tổng số phiên, rồi **chia hai tổng** | Không trung bình tỷ lệ theo ngày nếu trọng số khác nhau |
| Theo dõi riêng từng khu vực | `groupby(region)` rồi resample/rolling | Không trộn nhóm; xử lý index kết quả |
| Dự báo kết quả ngày mai | Dùng rolling **chỉ từ ngày đã biết trước mốc dự báo** | Không dùng cửa sổ chứa dữ liệu tương lai |

### 13.1. Quy trình lựa chọn có thể tái sử dụng

**Bước 1 — Định nghĩa mục tiêu.** Viết đầy đủ: “Tính tổng **đơn hoàn tất** trong **ba ngày lịch gần nhất theo giờ Việt Nam**, cập nhật sau khi dữ liệu cuối ngày được đối soát.”

**Bước 2 — Xác nhận đơn vị bản ghi.** Một dòng là sự kiện hay tổng một ngày? Trạng thái nào tính là đơn hoàn tất? Có bản ghi trùng không?

**Bước 3 — Xác nhận trục thời gian.** Dùng thời điểm tạo, thanh toán hay hoàn tất? Cột timestamp có múi giờ không? Dùng lịch UTC hay lịch địa phương?

**Bước 4 — Chọn cửa sổ.** Cần kỳ cố định không chồng lấn (`resample`), số quan sát (`rolling(3)`) hay độ dài thời gian trượt (`rolling("3D")`)?

**Bước 5 — Quy định dữ liệu thiếu.** Ngày không có sự kiện có chắc là 0 không? Có cần đủ ba ngày hoặc một ngưỡng độ phủ? Ngày hiện tại đã kết thúc chưa?

**Bước 6 — Đối soát.** Trên một vài ngày kiểm tra, liệt kê chính xác những bản ghi nằm trong cửa sổ, tự cộng và so với pandas.

**Bước 7 — Công bố có giới hạn.** Nêu rõ dạng cửa sổ, mẫu số và tình trạng độ trễ; không đặt tên “trung bình 3 ngày” cho kết quả của ba bản ghi rời rạc.

## 14. Phân tích dự báo: tránh dùng dữ liệu tương lai

Trong dự báo, một cửa sổ rolling có thể bị dùng sai nếu lấy cả giá trị cần dự đoán làm đặc trưng.

Giả sử muốn dự đoán **số đơn ngày t** từ dữ liệu đến hết **ngày t−1**. Cột sau tạo đặc trưng từ **ba ngày lịch trước t**, không dùng số đơn của t:

~~~python
daily = df.resample("D").sum()

# Chỉ áp dụng vì ví dụ đã xác nhận ngày không có sự kiện là 0.
daily["past_3day_orders"] = (
    daily["completed_orders"]
    .shift(1)                 # bỏ ngày đang dự báo
    .rolling(window=3, min_periods=3)
    .sum()
)

print(daily[["completed_orders", "past_3day_orders"]])
~~~

Ví dụ tại **10/11**, đặc trưng quá khứ gồm **07/11, 08/11, 09/11**: **1 + 4 + 0 = 5**; nó không sử dụng 2 đơn của ngày 10/11. Nếu chỉ viết `daily["completed_orders"].rolling(3).sum()` để làm đặc trưng dự báo tại chính ngày 10/11, tổng đó chứa **giá trị cần dự đoán**, gây **rò rỉ dữ liệu (data leakage)**.

Cũng cần tránh `center=True` cho đặc trưng được dùng vào thời điểm hiện tại nếu cửa sổ trung tâm nhìn sang các ngày tương lai. Một kỳ **resample tuần** chỉ có đầy đủ kết quả khi tuần đã kết thúc; không được gắn tổng cuối tuần vào tất cả những ngày trong tuần như dữ liệu đã biết từ trước.

Khi đánh giá mô hình, dùng **chia tập theo thời gian**, kiểm soát thời điểm dữ liệu thực sự sẵn có và tính lại biến đổi trong từng giai đoạn phù hợp. Một cửa sổ được mã hóa đúng không đảm bảo mô hình có thể áp dụng thực tế nếu đặc trưng chưa sẵn có lúc dự báo.

## 15. Những lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| `rolling(7)` trên các ngày thưa nhưng gọi “7 ngày” | Lấy bảy **dòng**, có thể trải nhiều tuần | Dùng `rolling("7D")` hoặc resample về ngày rồi rolling 7 |
| `resample("7D")` để tạo “7 ngày gần nhất” tại mỗi ngày | Chỉ tạo các khối tuần cố định, không trượt theo ngày | Dùng rolling sau khi chuẩn hóa ngày |
| Không sắp xếp theo timestamp | Kết quả rolling theo thứ tự dòng sai, time-window có thể lỗi | Parse datetime, sắp xếp tăng dần |
| Dùng ngày theo UTC nhưng gắn nhãn ngày Việt Nam | Giao dịch qua nửa đêm bị gán sai ngày | Chuyển múi giờ trước khi gom kỳ |
| Tự động `fillna(0)` ở ngày mất log | Biến dữ liệu chưa biết thành 0 giả | Theo dõi độ phủ và trạng thái ingest |
| Dùng `ffill()` cho số đơn/ngày | Nhân số đơn của ngày trước sang ngày sau | Chỉ áp dụng fill khi nghiệp vụ xác nhận phù hợp |
| `min_periods=1` nhưng báo “cửa sổ đủ 7 ngày” | Đầu chuỗi dùng ít quan sát hơn các đoạn sau | Chọn yêu cầu đủ ngày hoặc hiển thị số ngày quan sát |
| `rolling("3D")` không quy định biên | Khác kết quả ở timestamp đúng điểm cắt | Ghi `closed` và đối soát ví dụ biên |
| Lấy trung bình các tỷ lệ ngày | Trọng số khác nhau làm sai tỷ lệ chung | Cộng tử số và mẫu số trong cửa sổ rồi chia |
| Cộng số khách unique từng ngày vào tuần | Một khách ở nhiều ngày bị đếm lặp | Tính distinct trên toàn cửa sổ theo ID |
| Tính rolling lẫn nhiều thị trường | Xu hướng vùng này bị ảnh hưởng bởi vùng khác | Groupby theo đúng phân khúc trước |
| Dùng full-week resample cho dự báo giữa tuần | Sử dụng kết quả tương lai | Chỉ dùng dữ liệu đã có tại thời điểm dự báo |
| Nhầm `mean()` theo dòng với trung bình theo ngày lịch | Mẫu số không phù hợp mục tiêu | Kiểm tra grain, resample ngày rồi mới tính |
| Chỉ nhìn biểu đồ mà không đối soát số | Không thấy ngộ nhận về cửa sổ | Lấy vài mốc thời gian, liệt kê bản ghi và tự tính |

## 16. Bài tập thực hành

### Đề bài

Dùng đúng **sáu dòng dữ liệu giả định ở mục 3**, theo UTC. Đã giả định các ngày không có dòng trong khoảng 01–10/11 được nguồn xác nhận **không phát sinh hoạt động**, nên được coi là 0 khi đưa về bảng ngày lịch.

1. **Nhận biết kỹ thuật:** phân biệt `resample("3D")`, `rolling(3)` và `rolling("3D")` về ranh giới kỳ, số dòng và độ chồng lấn.
2. **Tính ba dòng:** tại ngày **08/11**, `rolling(3).sum()` trên `completed_orders` bằng bao nhiêu? Những ngày nào được tính?
3. **Tính ba ngày lùi:** tại **08/11 00:00 UTC**, `rolling("3D", closed="right").sum()` bằng bao nhiêu? Những ngày nào được tính?
4. **Điểm biên:** tại **10/11 00:00 UTC**, vì sao hai cách rolling ở câu 2–3 khác nhau? Nếu đổi `closed="both"`, bản ghi ngày nào có thể được cộng thêm?
5. **Kỳ cố định:** với `resample("3D", origin="start_day", label="left", closed="left")`, kỳ có nhãn **07/11** bao gồm những ngày nào và có bao nhiêu đơn? Kỳ có nhãn 10/11 có bao nhiêu?
6. **Điền ngày lịch:** dùng `resample("D").sum().rolling(3, min_periods=3).sum()` cho **08/11** và **10/11**. Vì sao kết quả trùng rolling thời gian trong ví dụ này nhưng không phải luôn trùng?
7. **Tỷ lệ:** tính tỷ lệ `completed_orders / eligible_sessions` của cửa sổ ba ngày lùi tại **08/11**. Vì sao không thể dùng trung bình không trọng số của tỷ lệ hai ngày 07/11 và 08/11?
8. **Độ phủ:** nếu **06/11** thực chất thiếu dữ liệu do job lỗi, có được coi số đơn 06/11 bằng 0 không? Nên thay đổi cách báo cáo KPI ba ngày ra sao?
9. **Dự báo:** muốn dự đoán số đơn ngày 10/11 từ dữ liệu đến hết ngày 09/11, ba ngày lịch trước gồm ngày nào và tổng số đơn là bao nhiêu? Giải thích vai trò của `shift(1)`.
10. **Nghiệp vụ:** đội quản lý muốn so sánh tổng đơn theo các **tháng lịch ở Việt Nam**, không theo UTC. Hãy nêu cách chuyển múi giờ và lý do phải làm trước resample.
11. **Thiết kế code:** viết hai lệnh pandas để tạo (a) số đơn theo ngày lịch, (b) trung bình số đơn bảy ngày trượt với yêu cầu có đủ bảy ngày, dựa trên `df` ở mục 3.
12. **Đối soát:** nêu ít nhất bốn kiểm tra dữ liệu để một dashboard “tổng đơn 7 ngày” không bị hiểu sai.

### Gợi ý tự đối chiếu

1. `resample("3D")` chia **các kỳ cố định không chồng lấn**; `rolling(3)` lấy **ba hàng gần nhất**; `rolling("3D")` lấy **các hàng trong khoảng ba ngày tính lùi** tại mỗi mốc. Hai dạng rolling có thể chồng lấn.
2. **8 đơn**, từ **04/11 (3) + 07/11 (1) + 08/11 (4)**.
3. **5 đơn**, từ **07/11 (1) + 08/11 (4)**. Ngày 04/11 ở ngoài khoảng (05/11, 08/11].
4. `rolling(3)` lấy ngày 07/11, 08/11 và 10/11, được **7**. `rolling("3D", closed="right")` chỉ lấy 08/11 và 10/11, được **6**, vì 07/11 đúng biên trái. `closed="both"` cho phép tính cả dòng 07/11 và khi đó tổng sẽ là **7**.
5. Kỳ [07/11,10/11) chứa 07/11 và 08/11, tổng **5**; kỳ [10/11,13/11) có **2** đơn.
6. Ngày 08/11: **0+1+4=5**. Ngày 10/11: **4+0+2=6**. Trùng vì nguồn ở nửa đêm UTC, mỗi ngày tối đa một dòng và các ngày rỗng đã được xác minh là 0; không đúng trong mọi trường hợp có nhiều timestamp/ngày.
7. Tỷ lệ đúng là **5/23 ≈ 21,74%**. Trung bình \((1/3 + 4/20)/2\) ≈ **26,67%** vì mỗi ngày có số phiên khác nhau.
8. **Không**. Ngày thiếu log phải được ghi là **chưa biết** và cần báo độ phủ. Cửa sổ 06–08/11 có thể bị đánh dấu chưa đủ dữ liệu, không dùng số 5 như số đã xác nhận.
9. Ba ngày trước 10/11 là **07/11, 08/11, 09/11**, tổng **1+4+0=5**. `shift(1)` tránh đưa 2 đơn ngày đang dự báo vào đặc trưng.
10. Nếu DatetimeIndex đã có UTC, dùng `df.tz_convert("Asia/Ho_Chi_Minh").resample("MS").sum()`. Mốc UTC sát nửa đêm có thể thuộc ngày/tháng khác theo giờ Việt Nam.
11. Ví dụ:

    ~~~python
    daily_orders = df["completed_orders"].resample("D").sum()
    average_7d = daily_orders.rolling(7, min_periods=7).mean()
    ~~~

    Chỉ dùng số 0 ở ngày không có dòng nếu đã xác nhận hoạt động thực sự bằng 0.

12. Ví dụ: timestamp đúng kiểu và múi giờ; thứ tự ngày; cấp bản ghi và trùng khóa; ngày không có dữ liệu vs 0; trạng thái đơn hoàn tất; `closed` và `min_periods`; mẫu số và độ phủ; dữ liệu tới trễ; cửa sổ dự báo không chứa thông tin tương lai.

## 17. Checklist trước khi đưa KPI resample/rolling lên dashboard

- [ ] Đã nêu **câu hỏi kinh doanh** và đơn vị quan sát (giao dịch, ngày, phiên hay khách).
- [ ] Đã xác định **timestamp nghiệp vụ**: tạo, thanh toán, hoàn tất hoặc thời gian ghi vào hệ thống.
- [ ] Đã chuyển cột thời gian sang datetime hợp lệ và **sắp xếp tăng dần**.
- [ ] Đã thống nhất **múi giờ, ngày kinh doanh và ranh giới kỳ**.
- [ ] Biết `resample` tạo **kỳ không chồng lấn** và `rolling` tạo **cửa sổ trượt**.
- [ ] Không gọi `rolling(7)` là bảy ngày khi các hàng còn cách ngày không đều.
- [ ] Đã đặt rõ cửa sổ theo **số dòng**, **thời gian trôi qua** hay **ngày lịch**.
- [ ] Với các kỳ cố định, đã xem `label`, `closed`, `origin` và cách neo kỳ.
- [ ] Với rolling, đã chọn `min_periods`, biên cửa sổ và xử lý kỳ chưa đủ dữ liệu.
- [ ] Ngày không có bản ghi đã được phân loại **0 thực sự** hoặc **chưa có dữ liệu**.
- [ ] Khi tính tỷ lệ, đã tổng hợp đúng **tử số và mẫu số trong cùng cửa sổ**.
- [ ] Khi tính số khách unique, đã loại trùng **trên toàn cửa sổ**, không cộng distinct ngày.
- [ ] Có kiểm tra số dòng, khóa trùng, cập nhật trễ và biến động nguồn dữ liệu.
- [ ] Có đối soát bằng cách tính tay tại vài mốc, đặc biệt **mốc trùng biên**.
- [ ] Trong dự báo, cửa sổ đầu vào chỉ chứa dữ liệu **sẵn có trước thời điểm dự đoán**.
- [ ] Báo cáo ghi rõ **tình trạng hoàn thiện của kỳ**, đặc biệt ngày hiện tại và cohort mới.

**Ghi nhớ:** `resample` trả lời **“mỗi kỳ cố định có bao nhiêu?”**; `rolling(3)` trả lời **“ba dòng gần nhất thế nào?”**; `rolling("3D")` trả lời **“trong khoảng ba ngày tính lùi tại thời điểm này thế nào?”**. Khi cần tổng ba **ngày lịch** liên tiếp từ dữ liệu thưa, hãy **resample về ngày rồi rolling**, nhưng chỉ coi ngày không có dòng là 0 nếu được nguồn xác minh. Việc chọn đúng loại cửa sổ, mốc thời gian, mẫu số và độ phủ dữ liệu là điều kiện để KPI và dự báo phục vụ quyết định kinh doanh có căn cứ.
