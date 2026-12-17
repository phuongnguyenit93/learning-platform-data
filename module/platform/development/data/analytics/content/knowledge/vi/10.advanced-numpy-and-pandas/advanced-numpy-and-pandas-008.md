# Chọn agg, transform hoặc apply theo hình dạng kết quả mong muốn

Trong **DATA_ANALYTICS**, mục tiêu không chỉ là chạy được mã Python hoặc R mà còn là chuyển đúng câu hỏi kinh doanh thành bảng phân tích có **đơn vị quan sát, công thức và phạm vi kết luận** rõ ràng. Với pandas, nhiều lỗi tinh vi không xuất phát từ phép cộng sai mà từ việc **chọn sai hình dạng kết quả**: cần một bảng theo kênh nhưng lại nhận một giá trị cho từng đơn, hoặc cần gắn chỉ số nhóm về từng đơn nhưng lại chỉ nhận hai dòng tổng hợp.

Ba công cụ quan trọng khi làm việc theo nhóm là **`GroupBy.agg`**, **`GroupBy.transform`** và **`GroupBy.apply`**. Chúng đều có thể làm việc với dữ liệu đã nhóm, nhưng không nên dùng thay thế cho nhau theo thói quen. Câu hỏi đầu tiên cần đặt ra là:

> **Kết quả mong muốn có bao nhiêu hàng, được gắn với khóa nào và có cần giữ thứ tự/chỉ mục của dữ liệu đầu vào không?**

Bài thuộc chương **NumPy và pandas nâng cao** trình bày cách chọn thao tác dựa trên **shape/grain của đầu ra**, dùng một bộ dữ liệu đơn hàng giả định để tính KPI, phân khúc và chuẩn bị dữ liệu cho những bước phân tích tiếp theo. Toàn bộ tên bảng, ID, ngày và số tiền đều là **dữ liệu minh họa**, không phải dữ liệu thực của doanh nghiệp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **grain** (một hàng đại diện cho gì), **group key**, số nhóm, kích thước đầu ra và chỉ mục pandas.
2. Chọn `agg` khi cần **một kết quả tổng hợp cho mỗi nhóm**.
3. Chọn `transform` khi cần **tính thống kê theo nhóm nhưng trả về giá trị gắn với từng hàng đầu vào**.
4. Chọn `apply` khi cần **hàm tùy biến trên từng nhóm**, đặc biệt nếu số hàng hoặc cấu trúc đầu ra không phải dạng tổng hợp chuẩn hay biến đổi đồng kích thước.
5. Viết các phép kiểm tra số dòng, khóa duy nhất, chỉ mục và đối soát tử số/mẫu số.
6. Tránh nhầm `size`, `count`, `nunique`, tỷ lệ trung bình và các lỗi do dữ liệu thiếu hoặc `apply` tạo kết quả không mong muốn.
7. Chuẩn bị dữ liệu đủ tin cho EDA, phân khúc, kiểm định giả thuyết và dự báo.

## 2. Bản đồ quyết định: muốn kết quả có hình dạng nào?

Giả sử dữ liệu có **8 đơn hàng** thuộc **2 kênh** organic và paid.

| Nhu cầu nghiệp vụ | Kết quả mong muốn | Công cụ nên ưu tiên |
| --- | --- | --- |
| Mỗi kênh có bao nhiêu đơn, bao nhiêu đơn xác nhận và tổng giá trị bao nhiêu? | **2 hàng**: một hàng cho mỗi kênh | `groupby(...).agg(...)` |
| Trên từng đơn, thêm tổng giá trị đặt thuê của **kênh mà đơn đó thuộc về** | **8 hàng**, thẳng hàng với 8 đơn gốc | `groupby(...).transform(...)` |
| Trên từng đơn, thêm tỷ lệ đơn xác nhận của kênh | **8 hàng**, một tỷ lệ nhóm được lặp đúng nhóm | `transform("mean")` trên cờ 0/1 |
| Chọn **2 đơn giá trị cao nhất ở mỗi kênh**, giữ các dòng đơn được chọn | **4 hàng** (2 × 2), tập con hàng gốc | `groupby(...).apply(custom_function)` hoặc kỹ thuật sort/rank phù hợp |
| Tính một thống kê tùy biến rất phức tạp, nhiều cột đầu vào và đầu ra có cấu trúc riêng | Hình dạng do hàm định nghĩa | `apply`, sau khi xem có cách vector hóa/`agg` đơn giản hơn không |

### Một cách nhớ chính xác

- **`agg` = reduce:** giảm nhiều hàng trong mỗi nhóm thành thống kê nhóm, thường **một hàng/mỗi tổ hợp khóa nhóm** khi dùng named aggregation.
- **`transform` = broadcast về hàng:** tính theo nhóm nhưng giữ **một giá trị cho mỗi hàng trong đối tượng được transform**; rất hữu ích khi thêm cột vào bảng gốc.
- **`apply` = hàm tự định nghĩa:** kết quả linh hoạt: scalar, Series hoặc DataFrame; **shape và index phụ thuộc hàm trả về, tùy chọn GroupBy và phiên bản pandas**. Vì linh hoạt nên phải kiểm tra đầu ra kỹ hơn.

Đây là **quy tắc lựa chọn thực dụng**, không có nghĩa `apply` không thể mô phỏng `agg` hay `transform`. Khi một phép tính chuẩn đã được pandas hỗ trợ, ưu tiên `agg`/`transform` vì rõ ý nghĩa và thường dễ tối ưu hơn.

### Đừng nhầm shape với grain

Một DataFrame `(2, 5)` chỉ cho biết **2 hàng × 5 cột**; để biết có đúng một hàng/kênh không, phải kiểm tra **khóa kênh duy nhất**. Tương tự, một Series `transform` có 8 giá trị không chắc đã được gán đúng nếu vô tình đổi chỉ mục hoặc nối nhầm theo vị trí.

Vì vậy cần ghi ba thứ trước khi tính:

1. **Grain đầu vào:** một hàng = một đơn hàng hợp lệ.
2. **Khóa nhóm:** `channel`.
3. **Hợp đồng đầu ra:** một hàng/kênh, một giá trị/đơn hay một số dòng chọn lọc/kênh.

## 3. Bộ dữ liệu giả định và định nghĩa KPI

Câu hỏi kinh doanh: **“Tỷ lệ đơn được xác nhận và tổng giá trị đơn được xác nhận theo kênh là bao nhiêu? Mỗi đơn đóng góp bao nhiêu vào tổng của kênh? Những đơn có giá trị lớn nhất ở từng kênh là đơn nào?”**

Dữ liệu giả định:

| order_id | customer_id | channel | status | amount_vnd |
| --- | --- | --- | --- | ---: |
| O001 | C01 | organic | confirmed | 120.000 |
| O002 | C02 | organic | confirmed | 80.000 |
| O003 | C01 | organic | cancelled | 60.000 |
| O004 | C03 | organic | confirmed | 100.000 |
| O005 | C04 | paid | confirmed | 200.000 |
| O006 | C05 | paid | cancelled | 70.000 |
| O007 | C04 | paid | confirmed | 150.000 |
| O008 | C06 | paid | confirmed | 90.000 |

**Giả định và giới hạn:**

- Một hàng là một **order_id duy nhất**; khách hàng có thể tạo nhiều đơn.
- `amount_vnd` là **giá trị đơn được ghi nhận trong tập minh họa**, luôn không âm, không phải bằng chứng đã nhận tiền hay doanh thu kế toán.
- `confirmed` có nghĩa trạng thái bằng `"confirmed"` tại thời điểm dữ liệu được lấy; trạng thái `"cancelled"` không được tính vào tổng giá trị **đơn xác nhận**.
- Tỷ lệ đơn xác nhận = **số đơn trạng thái confirmed / số đơn trong phạm vi nhóm**.
- Chưa có dữ liệu về quảng cáo, chi phí, phân bổ ngẫu nhiên hay thời kỳ đủ dài; không thể kết luận một kênh **gây ra** kết quả tốt hơn.

### Ô 1 — Tạo dữ liệu nội tuyến và kiểm tra grain

~~~python
import numpy as np
import pandas as pd

orders = pd.DataFrame(
    [
        ("O001", "C01", "organic", "confirmed", 120_000),
        ("O002", "C02", "organic", "confirmed", 80_000),
        ("O003", "C01", "organic", "cancelled", 60_000),
        ("O004", "C03", "organic", "confirmed", 100_000),
        ("O005", "C04", "paid", "confirmed", 200_000),
        ("O006", "C05", "paid", "cancelled", 70_000),
        ("O007", "C04", "paid", "confirmed", 150_000),
        ("O008", "C06", "paid", "confirmed", 90_000),
    ],
    columns=[
        "order_id", "customer_id", "channel",
        "status", "amount_vnd",
    ],
)

assert orders.shape == (8, 5)
assert orders["order_id"].is_unique
assert orders["order_id"].notna().all()
assert orders["channel"].notna().all()
assert orders["status"].isin(["confirmed", "cancelled"]).all()
assert orders["amount_vnd"].notna().all()
assert (orders["amount_vnd"] >= 0).all()

# Cờ 0/1: trung bình của cờ trong một nhóm là tỷ lệ đơn xác nhận.
orders["is_confirmed"] = orders["status"].eq("confirmed").astype(int)

# Chỉ giữ giá trị đơn khi đã confirmed (không phải doanh thu kế toán).
orders["confirmed_value_vnd"] = np.where(
    orders["is_confirmed"].eq(1),
    orders["amount_vnd"],
    0,
)

print(orders.to_string(index=False))
assert orders.shape == (8, 7)
assert orders["is_confirmed"].sum() == 6
assert orders["amount_vnd"].sum() == 870_000
assert orders["confirmed_value_vnd"].sum() == 740_000
~~~

**Đối chiếu bằng tay:**

- Organic: 4 đơn, 3 confirmed, **360.000 VND** giá trị tất cả đơn, **300.000 VND** giá trị đơn confirmed, 3 khách hàng phân biệt.
- Paid: 4 đơn, 3 confirmed, **510.000 VND** giá trị tất cả đơn, **440.000 VND** giá trị đơn confirmed, 3 khách hàng phân biệt.
- Toàn bộ: 8 đơn, 6 confirmed, **870.000 VND** giá trị tất cả đơn và **740.000 VND** giá trị đơn confirmed.

Các kết quả này là mốc độc lập để kiểm tra mã ở các phần sau.

## 4. Dùng agg khi cần một hàng cho mỗi nhóm

`GroupBy.agg` thích hợp với báo cáo KPI theo kênh, ngày, phân khúc, cohort hoặc tổ hợp nhóm. Với **named aggregation**, mỗi chỉ số chỉ rõ **cột đầu vào và hàm tổng hợp**; đầu ra dễ đọc và có thể kiểm tra.

### Ô 2 — Tổng hợp KPI theo channel

~~~python
by_channel = (
    orders.groupby("channel", as_index=False)
    .agg(
        orders=("order_id", "nunique"),
        unique_customers=("customer_id", "nunique"),
        confirmed_orders=("is_confirmed", "sum"),
        all_order_value_vnd=("amount_vnd", "sum"),
        confirmed_value_vnd=("confirmed_value_vnd", "sum"),
    )
    .sort_values("channel")
    .reset_index(drop=True)
)

by_channel["confirmed_order_rate"] = (
    by_channel["confirmed_orders"] / by_channel["orders"]
)

print(by_channel.to_string(index=False))

assert by_channel.shape == (2, 7)
assert by_channel["channel"].is_unique
assert set(by_channel["channel"]) == {"organic", "paid"}
assert by_channel["orders"].sum() == len(orders)
assert by_channel["confirmed_orders"].sum() == 6
assert by_channel["confirmed_value_vnd"].sum() == 740_000
~~~

**Đầu ra kỳ vọng:**

| channel | orders | unique_customers | confirmed_orders | all_order_value_vnd | confirmed_value_vnd | confirmed_order_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| organic | 4 | 3 | 3 | 360.000 | 300.000 | 75,00% |
| paid | 4 | 3 | 3 | 510.000 | 440.000 | 75,00% |

Kết quả là **2 hàng** thay vì 8. `groupby("channel", as_index=False)` giữ khóa kênh dưới dạng cột để tiện xuất báo cáo/merge. Nếu không chỉ định, pandas thường đặt khóa nhóm làm index; lúc đó muốn lấy thành cột có thể dùng `reset_index()`.

### Vì sao dùng nunique, không luôn dùng count?

| Phép đo | Đếm gì? | Trên ví dụ |
| --- | --- | --- |
| `GroupBy.size()` | Số hàng của nhóm, **bao gồm cả hàng có giá trị thiếu** trong các cột khác | Mỗi kênh có 4 hàng |
| `GroupBy["customer_id"].count()` | Số hàng có `customer_id` **khác null** | Mỗi kênh có 4 nếu không thiếu customer_id |
| `GroupBy["customer_id"].nunique()` | Số khách hàng **phân biệt**, mặc định không tính null | Mỗi kênh có 3 |
| `GroupBy["order_id"].nunique()` | Số đơn hàng phân biệt | Mỗi kênh có 4 nếu ID không trùng |
| `GroupBy["is_confirmed"].sum()` | Số đơn confirmed vì cờ 0/1 | Mỗi kênh có 3 |

Nếu một khách đặt hai đơn, số khách không bằng số đơn. **Một phép `agg` hợp lệ về kỹ thuật vẫn có thể đo sai KPI** nếu chọn sai đơn vị.

### Ô 3 — GroupBy với hai khóa

Nếu muốn chia đồng thời theo **kênh × trạng thái**:

~~~python
by_channel_status = (
    orders.groupby(["channel", "status"], as_index=False)
    .agg(
        orders=("order_id", "nunique"),
        value_vnd=("amount_vnd", "sum"),
    )
    .sort_values(["channel", "status"])
    .reset_index(drop=True)
)

print(by_channel_status.to_string(index=False))

assert len(by_channel_status) == 4
assert not by_channel_status[["channel", "status"]].duplicated().any()
assert by_channel_status["orders"].sum() == 8
assert by_channel_status["value_vnd"].sum() == 870_000
~~~

Kết quả có **4 hàng**, một hàng cho từng **tổ hợp khóa xuất hiện**:

| channel | status | orders | value_vnd |
| --- | --- | ---: | ---: |
| organic | cancelled | 1 | 60.000 |
| organic | confirmed | 3 | 300.000 |
| paid | cancelled | 1 | 70.000 |
| paid | confirmed | 3 | 440.000 |

Với các cột dạng categorical, pandas có những tùy chọn như `observed` điều khiển việc có đưa ra những tổ hợp danh mục **chưa quan sát** hay không. Khi cần số hàng cố định, phải quy định rõ tập nhóm kỳ vọng và tùy chọn groupby thay vì mặc định mọi tổ hợp sẽ xuất hiện.

## 5. Dùng transform khi muốn trả giá trị về từng dòng gốc

Giả sử muốn làm báo cáo mức **đơn hàng** nhưng mỗi đơn cần thêm:

- Tổng giá trị đơn confirmed của **kênh** mà đơn đó thuộc về.
- Giá trị đơn trung bình của kênh.
- Tỷ lệ đơn confirmed của kênh.
- Tỷ trọng đóng góp của đơn vào **tổng giá trị đơn confirmed của chính kênh**.

Nếu chỉ dùng `agg`, ta nhận một hàng/kênh, **không phải một cột có 8 giá trị tương ứng 8 đơn**. Với `transform`, các thống kê nhóm được đưa về từng dòng theo **chỉ mục của dữ liệu đầu vào**.

### Ô 4 — Tạo cột thống kê nhóm trên từng đơn

~~~python
enriched = orders.copy()

enriched["channel_total_confirmed_vnd"] = (
    enriched.groupby("channel")["confirmed_value_vnd"]
    .transform("sum")
)

enriched["channel_mean_order_vnd"] = (
    enriched.groupby("channel")["amount_vnd"]
    .transform("mean")
)

enriched["channel_confirmed_rate"] = (
    enriched.groupby("channel")["is_confirmed"]
    .transform("mean")
)

assert enriched.shape == (8, 10)
assert enriched.index.equals(orders.index)

# Mỗi đơn organic nhận tổng kênh là 300.000 VND;
# mỗi đơn paid nhận tổng kênh là 440.000 VND.
assert enriched.loc[
    enriched["channel"].eq("organic"),
    "channel_total_confirmed_vnd",
].eq(300_000).all()

assert enriched.loc[
    enriched["channel"].eq("paid"),
    "channel_total_confirmed_vnd",
].eq(440_000).all()

assert enriched["channel_confirmed_rate"].eq(0.75).all()
~~~

**Các giá trị được lặp lại đúng nhóm:**

| order_id | channel | confirmed_value_vnd | channel_total_confirmed_vnd | channel_mean_order_vnd | channel_confirmed_rate |
| --- | --- | ---: | ---: | ---: | ---: |
| O001 | organic | 120.000 | 300.000 | 90.000 | 75% |
| O002 | organic | 80.000 | 300.000 | 90.000 | 75% |
| O003 | organic | 0 | 300.000 | 90.000 | 75% |
| O004 | organic | 100.000 | 300.000 | 90.000 | 75% |
| O005 | paid | 200.000 | 440.000 | 127.500 | 75% |
| O006 | paid | 0 | 440.000 | 127.500 | 75% |
| O007 | paid | 150.000 | 440.000 | 127.500 | 75% |
| O008 | paid | 90.000 | 440.000 | 127.500 | 75% |

**Diễn giải chuẩn:** `channel_mean_order_vnd` được tính trên **tất cả đơn trong kênh**, kể cả cancelled. Nó **không** phải giá trị trung bình **chỉ các đơn confirmed**. Nếu câu hỏi yêu cầu loại confirmed, phải lọc/đổi tử số-mẫu số theo định nghĩa, không chỉ đổi tên cột.

**Cảnh báo về cộng lặp:** sau khi `transform("sum")`, tổng kênh được **lặp lại ở từng dòng**. Nếu cộng `enriched["channel_total_confirmed_vnd"].sum()`, ta có \(4\times300\,000+4\times440\,000=2\,960\,000\) VND, **không phải** tổng giá trị confirmed 740.000 VND. Cột này dùng để so sánh/gắn ngữ cảnh cho từng đơn, không được cộng lần nữa như cột giao dịch.

### Ô 5 — Tính tỷ trọng đóng góp an toàn

~~~python
numerator = enriched["confirmed_value_vnd"].to_numpy(dtype=float)
denominator = enriched[
    "channel_total_confirmed_vnd"
].to_numpy(dtype=float)

enriched["share_of_channel_confirmed"] = np.divide(
    numerator,
    denominator,
    out=np.full(len(enriched), np.nan, dtype=float),
    where=denominator > 0,
)

assert enriched.shape == (8, 11)

shares_by_channel = enriched.groupby(
    "channel"
)["share_of_channel_confirmed"].sum(min_count=1)

np.testing.assert_allclose(
    shares_by_channel.sort_index().to_numpy(),
    [1.0, 1.0],
)

print(
    enriched[
        [
            "order_id",
            "channel",
            "confirmed_value_vnd",
            "channel_total_confirmed_vnd",
            "share_of_channel_confirmed",
        ]
    ].round({"share_of_channel_confirmed": 4}).to_string(index=False)
)
~~~

Ví dụ kết quả tỷ trọng:

| order_id | Kênh | Giá trị confirmed | Tỷ trọng trong kênh |
| --- | --- | ---: | ---: |
| O001 | organic | 120.000 | 40,00% |
| O002 | organic | 80.000 | 26,67% |
| O003 | organic | 0 | 0,00% |
| O004 | organic | 100.000 | 33,33% |
| O005 | paid | 200.000 | 45,45% |
| O006 | paid | 0 | 0,00% |
| O007 | paid | 150.000 | 34,09% |
| O008 | paid | 90.000 | 20,45% |

Tổng tỷ trọng của các đơn trong **mỗi kênh** bằng 100% nếu tổng giá trị confirmed của kênh dương. Khi tổng bằng 0, tỷ trọng **không xác định**; `np.divide(..., where=..., out=...)` ở trên dùng `NaN` chứ không tự cho tất cả dòng 0%.

### Transform không chỉ có sum và mean

Một ví dụ khác là gắn giá trị lớn nhất của kênh vào từng đơn:

~~~python
enriched["channel_max_order_vnd"] = (
    enriched.groupby("channel")["amount_vnd"].transform("max")
)

assert enriched.loc[
    enriched["channel"].eq("organic"),
    "channel_max_order_vnd",
].eq(120_000).all()

assert enriched.loc[
    enriched["channel"].eq("paid"),
    "channel_max_order_vnd",
].eq(200_000).all()
~~~

Hàm `transform` có thể nhận tên phép tổng hợp hỗ trợ sẵn hoặc hàm phù hợp với **hợp đồng về shape của transform**. Khi dùng hàm tự viết, đầu ra phải có kích thước tương thích với mỗi nhóm hoặc được broadcast từ scalar; không nên dùng transform để loại hẳn các dòng của nhóm.

## 6. Dùng apply khi một hàm cần trả về số dòng tùy biến

Giả sử câu hỏi thay đổi thành:

**“Chọn hai đơn có giá trị lớn nhất ở mỗi kênh, giữ ID và giá trị đơn; nếu bằng nhau thì ưu tiên ID nhỏ hơn.”**

Đầu ra mong muốn không phải một hàng/kênh (`agg`), cũng không phải một giá trị cho mọi dòng (`transform`). Đây là **tập con hàng**, tối đa hai hàng cho mỗi nhóm — một trường hợp dễ minh họa sức mạnh của `GroupBy.apply`.

### Ô 6 — Hàm tùy biến lấy hai đơn lớn nhất mỗi kênh

~~~python
def take_top_two(group):
    # group chỉ chứa order_id và amount_vnd.
    # Thêm order_id làm tiêu chí phụ để kết quả ổn định khi bằng tiền.
    return (
        group.sort_values(
            ["amount_vnd", "order_id"],
            ascending=[False, True],
        )
        .head(2)
    )

top_two = (
    orders.groupby("channel", sort=True)[
        ["order_id", "amount_vnd"]
    ]
    .apply(take_top_two)
    .reset_index(level=0)
    .reset_index(drop=True)
)

print(top_two.to_string(index=False))

assert top_two.shape == (4, 3)
assert list(top_two["order_id"]) == [
    "O001", "O004", "O005", "O007"
]
assert top_two.groupby("channel").size().to_dict() == {
    "organic": 2,
    "paid": 2,
}
~~~

**Đầu ra kỳ vọng:**

| channel | order_id | amount_vnd |
| --- | --- | ---: |
| organic | O001 | 120.000 |
| organic | O004 | 100.000 |
| paid | O005 | 200.000 |
| paid | O007 | 150.000 |

**Giải thích chỉ mục và kết quả:** `apply` chạy `take_top_two` riêng cho từng DataFrame con. Hàm trả tối đa hai dòng mỗi nhóm. Kết quả mặc định có thể mang **MultiIndex** gồm khóa kênh và chỉ mục dòng cũ; `reset_index(level=0)` đưa kênh thành cột, rồi `reset_index(drop=True)` tạo chỉ mục hàng phẳng. Cấu trúc index có thể thay đổi theo cách dùng `group_keys` hoặc tùy chọn pandas, do đó phải kiểm tra đầu ra thay vì giả định giống dữ liệu đầu vào.

Ở mã trên, ta **chọn cột đầu vào trước khi gọi apply**: `[["order_id", "amount_vnd"]]`. Điều này giúp hàm tránh phụ thuộc vào việc pandas có truyền cả **cột khóa nhóm** vào DataFrame con hay không — một điểm có thay đổi/deprecation giữa các phiên bản pandas. Khi xử lý dữ liệu thực, vẫn cần ghi phiên bản pandas và kiểm tra code trong môi trường của dự án.

### Vì sao không dùng apply cho mọi thứ?

Trong bài toán chọn top-k đơn giản, còn có cách dùng **sort + GroupBy.head** dễ đọc và thường tránh chạy hàm Python tùy biến cho mỗi nhóm:

~~~python
top_two_without_apply = (
    orders.sort_values(
        ["channel", "amount_vnd", "order_id"],
        ascending=[True, False, True],
    )
    .groupby("channel", sort=False)
    .head(2)
    [["channel", "order_id", "amount_vnd"]]
    .reset_index(drop=True)
)

pd.testing.assert_frame_equal(top_two, top_two_without_apply)
~~~

Kết quả hai cách phải giống nhau trong ví dụ. **Thứ tự ưu tiên**: nếu `agg`, `transform`, `rank`, `nlargest`, `head` hoặc phép tính vector hóa diễn đạt được yêu cầu rõ ràng, hãy thử các cách ấy trước. `apply` cần thiết khi logic theo nhóm phức tạp hoặc cấu trúc đầu ra khó biểu diễn bằng phép nhóm chuẩn; không phải mặc định tốt nhất cho hiệu năng.

### Apply có thể trả về scalar hoặc Series

Một hàm tùy biến có thể trả một **Series nhiều thống kê theo nhóm**, chẳng hạn vừa tính tỷ lệ confirmed vừa tính số khách hàng phân biệt. Đầu ra khi ấy có thể là **một hàng/kênh**, gần giống `agg`:

~~~python
def summarize_group(group):
    return pd.Series({
        "order_count": len(group),
        "confirmed_count": int(group["is_confirmed"].sum()),
        "confirmed_value_vnd": int(
            group["confirmed_value_vnd"].sum()
        ),
    })

summary_via_apply = (
    orders.groupby("channel")[
        ["order_id", "is_confirmed", "confirmed_value_vnd"]
    ]
    .apply(summarize_group)
    .reset_index()
)

assert len(summary_via_apply) == 2
assert summary_via_apply["confirmed_value_vnd"].sum() == 740_000
~~~

Đây là cú pháp hợp lệ về ý tưởng, nhưng vì cùng số liệu có thể tính rõ ràng bằng `agg`, **ưu tiên `agg`**. Không chọn `apply` chỉ vì nó có thể làm nhiều thứ.

## 7. So sánh kết quả dưới dạng hợp đồng dữ liệu

Ba thao tác được trình bày lại theo đúng dữ liệu ví dụ:

| Tiêu chí | `agg` | `transform` | `apply` |
| --- | --- | --- | --- |
| Câu hỏi thường gặp | “Từng kênh có tổng bao nhiêu?” | “Mỗi đơn thuộc kênh có tổng bao nhiêu?” | “Lấy top-2 đơn mỗi kênh theo quy tắc riêng” |
| Hình dạng kỳ vọng | 2 hàng × số chỉ số/khóa | 8 giá trị cho mỗi cột biến đổi | 4 hàng trong ví dụ top-2; nói chung tùy hàm |
| Grain | Một hàng/kênh | Một hàng/đơn | Tập dòng được chọn, thường thay đổi grain |
| Index | Thường khóa nhóm hoặc index sau reset | **Canh hàng với index đầu vào** | Có thể tạo MultiIndex/khác đầu vào |
| Có thể gán làm cột trực tiếp vào `orders`? | Không theo mặc định vì chỉ 2 hàng; cần merge/map có khóa | Có, nếu Series cùng index/shape | Không mặc định; phải kiểm tra shape/key |
| Phù hợp KPI tổng hợp | Rất phù hợp | Phù hợp khi cần gắn thống kê nhóm vào hàng | Chỉ khi logic quá phức tạp |
| Hiệu năng và tính rõ ràng | Thường tốt với các phép tổng hợp chuẩn | Thường tốt với phép biến đổi chuẩn | Cần thận trọng với hàm Python theo nhóm |

### Một lỗi gán kết quả phổ biến

Mã sau không phải cách đúng để thêm tổng kênh vào từng đơn:

~~~python
# KHÔNG LÀM: series tổng hợp có 2 nhãn kênh,
# không phải 8 giá trị theo chỉ mục từng đơn.
wrong_group_total = orders.groupby("channel")["amount_vnd"].sum()

# orders["channel_total"] = wrong_group_total
# Với chỉ mục mặc định 0..7 của orders và chỉ mục tên kênh
# của wrong_group_total, pandas sẽ căn theo nhãn -> nhiều NaN.
~~~

Nếu đã có bảng `agg` và muốn đưa thống kê về đơn, cần dùng `merge` có kiểm tra quan hệ:

~~~python
group_amount = (
    orders.groupby("channel", as_index=False)
    .agg(channel_all_amount=("amount_vnd", "sum"))
)

merged = orders.merge(
    group_amount,
    on="channel",
    how="left",
    validate="many_to_one",
)

assert len(merged) == len(orders)
assert merged["channel_all_amount"].notna().all()
assert merged.loc[
    merged["channel"].eq("organic"),
    "channel_all_amount",
].eq(360_000).all()
~~~

Đây là phương án hợp lệ, nhất là khi muốn nối **nhiều thống kê nhóm** từ một bảng tổng hợp đã tính sẵn. Tuy nhiên, nếu chỉ cần một vài cột gắn theo nhóm mà không cần xuất bảng agg, `transform` thường ngắn gọn hơn.

## 8. Kiểm tra dữ liệu thiếu và nhóm không xuất hiện

Các kết quả trước chỉ đúng vì có **8 đơn, `channel` không null, ID duy nhất, mọi giá trị tiền hợp lệ**. Trong thực tế cần kiểm tra:

- **Khóa nhóm thiếu:** pandas `groupby` theo mặc định thường bỏ các hàng có khóa nhóm null (`dropna=True`). Khi cần giữ nhóm “không rõ kênh”, dùng lựa chọn như `dropna=False` và xác định cách trình bày nhóm thiếu; đừng để mất hàng rồi báo rằng hai kênh bao phủ toàn bộ đơn.
- **Khóa ID trùng:** `len(df)` và `nunique(order_id)` không bằng nhau; cần điều tra grain trước khi dùng `size` làm mẫu số.
- **Cột số tiền thiếu:** `sum` có thể bỏ qua null, và trong một số tình huống trả 0 cho nhóm toàn null nếu không quy định `min_count`; phải có chính sách rõ.
- **Nhóm không có đơn confirmed:** tổng confirmed bằng 0 làm tỷ trọng `confirmed_value / group_confirmed_total` không xác định; dùng `NaN` theo chính sách, đừng âm thầm gán 100% hay 0%.
- **Nhóm bị lọc ở những bước khác nhau:** `agg` và `transform` chỉ so sánh được nếu dùng cùng phạm vi và định nghĩa.
- **Nhóm phân chia nhiều chiều:** `groupby(["month", "channel"])` tạo thống kê cho **tổ hợp month × channel**, không giống nhóm chỉ theo `channel`. Một đơn có thể nhận tổng tháng-kênh khác tổng toàn kỳ-kênh.
- **Bảng sau merge:** kiểm tra ràng buộc một-nhiều; một nguồn tham chiếu không duy nhất có thể tạo fan-out, nhân giá trị tiền dù agg ban đầu đúng.

### Một ví dụ về số 0 và dữ liệu chưa biết

Nếu một nhóm có ba đơn cancelled và không có đơn confirmed, `confirmed_value_vnd.sum()` bằng **0** là kết quả hợp lệ với dữ liệu đầy đủ. Nhưng nếu nguồn sự kiện confirmed bị chậm đồng bộ, con số 0 đó chưa đủ tin. Mọi phép `agg`/`transform`/`apply` đều làm việc trên **dữ liệu có sẵn**, không tự phát hiện nguồn bị thiếu.

Ghi rõ trạng thái chất lượng nguồn, độ mới, thời điểm chốt và đối tượng đủ điều kiện khi tính KPI.

## 9. Tỷ lệ đúng mẫu số và đơn vị suy luận

Không phải chỉ số nào cũng là “trung bình của một cột”. Cần hiểu cấu trúc của metric:

- Với `is_confirmed` là 0/1 và **mỗi dòng là một đơn đủ điều kiện**, `mean()` theo nhóm bằng **số đơn confirmed / tổng số đơn**. Đây là tính chất toán học của chỉ báo nhị phân.
- Với `confirmed_value_vnd`, `mean()` trên **mọi đơn** khác “giá trị trung bình **trên các đơn confirmed**”.
- Khi muốn gộp tỷ lệ hai kênh, phải dùng **tổng tử số / tổng mẫu số** chứ không mặc định lấy trung bình hai tỷ lệ.

Trong dữ liệu ví dụ, hai kênh đều có 4 đơn và tỷ lệ 75%, nên trung bình hai tỷ lệ cũng 75% **do sự trùng hợp của mẫu**. Với số đơn khác nhau, trung bình không trọng số có thể sai đáng kể.

### Ô 7 — Kiểm tra KPI tổng bằng tử số và mẫu số

~~~python
total_confirmed = int(orders["is_confirmed"].sum())
total_orders = int(orders["order_id"].nunique())

overall_confirmed_rate = total_confirmed / total_orders

recomputed_from_groups = (
    by_channel["confirmed_orders"].sum()
    / by_channel["orders"].sum()
)

assert total_orders == 8
assert total_confirmed == 6
assert overall_confirmed_rate == 0.75
assert np.isclose(recomputed_from_groups, overall_confirmed_rate)

print(f"Toan bo: {overall_confirmed_rate:.2%}")  # 75.00%
~~~

Trong phân tích sâu hơn, phải xét **đơn vị độc lập**: khách C01 có hai đơn, C04 cũng có hai đơn; nếu kiểm định giả thuyết trên từng đơn và giả định tất cả đơn độc lập, sai số chuẩn có thể bị đánh giá sai. Chọn `agg` ở mức đơn hay khách hàng phải xuất phát từ câu hỏi và thiết kế phân tích, không chỉ từ sự thuận tiện của pandas.

**Đừng suy diễn nhân quả:** số confirmed và giá trị đơn của paid cao/thấp không chứng minh kênh thu hút là nguyên nhân, vì cơ cấu khách, sản phẩm, thời gian, giá và các biến khác có thể khác nhau. Muốn kiểm định tác động cần thiết kế phù hợp.

## 10. Tối ưu hiệu năng và khả năng tái lập

Trên dữ liệu lớn:

1. **Ưu tiên toán tử có sẵn**: `sum`, `mean`, `size`, `nunique`, `rank`, `cumcount`, `cumsum`, `shift`; nhiều trường hợp chúng có thể tránh `apply` chạy hàm Python trên từng nhóm.
2. **Giảm dữ liệu trước khi nhóm**: chỉ lấy cột cần dùng, lọc thời gian và trạng thái theo định nghĩa KPI, kiểm tra grain và khóa.
3. **Không tính cùng một thống kê lặp lại không cần thiết**: nếu cần nhiều chỉ số ở cấp kênh, `agg` một lần rồi `merge(validate="many_to_one")` có thể hợp lý.
4. **Không dựa vào thứ tự nhóm ngầm định**: dùng `sort_values` hoặc `reindex` theo danh sách nhãn được duyệt trước khi so sánh.
5. **Kiểm tra index khi gán cột**: pandas ưu tiên **căn theo nhãn index**, không luôn gán theo vị trí; nếu có reorder/reindex, hãy xác nhận khóa.
6. **Ghi phiên bản pandas/NumPy và nguồn dữ liệu**: kết quả của các hàm tùy biến qua `apply`, đặc biệt cấu trúc grouping columns/index, có thể thay đổi theo phiên bản. Tránh phụ thuộc vào cấu trúc chưa được kiểm tra.
7. **Chạy notebook từ đầu** và đối chiếu số liệu sau mỗi thay đổi: một bảng đang có trong bộ nhớ không chứng minh pipeline có thể tái lập.

Về độ phức tạp, `apply` có thể tiện khi giải quyết bài toán đặc thù, nhưng chạy mã Python trên nhiều nhóm thường tốn chi phí hơn các phép tổng hợp được tối ưu. **Không thể suy ra mọi `apply` đều chậm hơn mọi `agg`** mà không đo, nhưng thứ tự ưu tiên trên giúp mã dễ kiểm tra và bảo trì.

## 11. Checklist chọn công cụ trước khi viết code

- [ ] Tôi biết một hàng đầu vào đại diện cho **đơn, khách, phiên hay sự kiện**.
- [ ] Tôi xác định rõ **khóa nhóm** và dự kiến có bao nhiêu nhóm/tổ hợp nhóm.
- [ ] Tôi đã ghi **shape/grain đầu ra** mong muốn trước khi chọn thao tác.
- [ ] Nếu cần một hàng/nhóm và phép tổng hợp chuẩn → ưu tiên `agg`.
- [ ] Nếu cần một giá trị/đầu vào theo thống kê nhóm → ưu tiên `transform`.
- [ ] Nếu cần tập con hàng/đầu ra tùy biến → cân nhắc `apply`, rồi so cách vector hóa.
- [ ] Tôi kiểm tra `shape`, số hàng, chỉ mục và **tính duy nhất của khóa đầu ra**.
- [ ] Tôi đối soát tổng theo nhóm với tổng đầu vào theo **cùng định nghĩa**.
- [ ] Tôi xử lý rõ nhóm thiếu, giá trị null, mẫu số bằng 0 và dữ liệu đến muộn.
- [ ] Tôi không cộng lại các cột tổng nhóm **đã được lặp bởi transform**.
- [ ] Tôi chọn đúng đơn vị cho tỷ lệ và suy luận thống kê.
- [ ] Tôi có thể giải thích cho người kinh doanh kết quả áp dụng cho nhóm nào và giới hạn của nó.

## 12. Bài tập thực hành

**Bài 1 — Chọn theo hình dạng:** Với 8 đơn và 2 kênh ở bài, hãy chọn `agg`, `transform` hoặc `apply` cho ba yêu cầu: (a) tổng tiền confirmed của từng kênh; (b) thêm tổng tiền confirmed của kênh vào từng dòng đơn; (c) chọn hai đơn giá trị lớn nhất mỗi kênh. Dự đoán số hàng đầu ra.

**Bài 2 — Đối soát dữ liệu:** Tính bằng tay số đơn, số khách duy nhất, số đơn confirmed, tổng `amount_vnd` và tổng `confirmed_value_vnd` cho organic, paid và toàn bộ. Vì sao tổng số khách duy nhất giữa các kênh không phải lúc nào cũng bằng số khách duy nhất toàn bộ?

**Bài 3 — Sai lầm với transform:** Một đồng nghiệp cộng `channel_total_confirmed_vnd` trên cả 8 đơn rồi báo tổng 2.960.000 VND. Hãy giải thích phép tính ấy lấy ở đâu ra và tổng đúng là bao nhiêu.

**Bài 4 — Index và merge:** Vì sao gán trực tiếp `orders.groupby("channel")["amount_vnd"].sum()` vào cột mới của `orders` có thể tạo NaN? Hãy viết cách sửa bằng `transform("sum")` hoặc `merge(..., validate="many_to_one")`.

**Bài 5 — Dùng apply có cần thiết?** Một người viết `groupby.apply` với hàm chỉ trả `sum(amount_vnd)` cho từng kênh. Cách nào thường ngắn gọn và dễ kiểm tra hơn? Khi nào `apply` thực sự đáng dùng?

**Bài 6 — Đổi yêu cầu:** Người quản lý muốn **hai đơn confirmed có giá trị cao nhất mỗi kênh**, không tính cancelled. Trong dữ liệu ví dụ, top-2 theo kênh có thay đổi không? Cần đặt bộ lọc trạng thái trước hay sau khi xếp top-k, và vì sao?

**Bài 7 — Phạm vi suy luận:** Bảng `by_channel` cho thấy paid có 440.000 VND giá trị đơn confirmed và organic có 300.000 VND. Có được kết luận “paid hiệu quả hơn và nên tăng ngân sách” không? Cần thu thập thêm những dữ liệu và thiết kế phân tích nào?

### Đáp án tự đối chiếu

1. **Bài 1:** (a) `agg` → 2 hàng; (b) `transform` → 8 hàng với cột mới; (c) `apply` hoặc sort + `groupby.head(2)` → 4 hàng trong ví dụ. Luôn kiểm tra số nhóm khi dữ liệu không đủ hai đơn/nhóm.
2. **Bài 2:** Organic: **4 đơn, 3 khách, 3 confirmed, 360.000 VND tổng đơn, 300.000 VND confirmed**. Paid: **4 đơn, 3 khách, 3 confirmed, 510.000 VND tổng đơn, 440.000 VND confirmed**. Toàn bộ: **8 đơn, 6 confirmed, 870.000 VND tổng đơn, 740.000 VND confirmed**; ví dụ này có **6 khách khác nhau**. Nếu một khách xuất hiện ở nhiều kênh, tổng số khách unique theo kênh có thể **lớn hơn** unique trên toàn bộ.
3. **Bài 3:** Tổng 300.000 VND được lặp ở 4 đơn organic và 440.000 VND được lặp ở 4 đơn paid; cộng lại thành \(4\times300\,000+4\times440\,000=2\,960\,000\). Tổng confirmed đúng là \(300\,000+440\,000=740\,000\) VND.
4. **Bài 4:** Pandas căn Series theo **nhãn index**, còn GroupBy sum có index là `organic`/`paid`, khác index 0–7 của `orders`. Dùng `orders.groupby("channel")["amount_vnd"].transform("sum")` để trả 8 giá trị, hoặc kết quả `agg` rồi merge bằng `channel` và kiểm tra `many_to_one`.
5. **Bài 5:** Dùng `groupby("channel")["amount_vnd"].sum()` hoặc named `agg`. `apply` hữu ích khi cần trả tập con hàng/logic riêng phức tạp không diễn đạt gọn bằng phép chuẩn, nhưng phải kiểm tra shape/index.
6. **Bài 6:** Không đổi trong ví dụ: organic vẫn **O001, O004**, paid vẫn **O005, O007** vì hai đơn cancelled đều không nằm trong top-2 giá trị cao nhất của kênh. Tuy nhiên, phải **lọc confirmed trước khi chọn top-k** để đáp ứng đúng câu hỏi khi dữ liệu thay đổi.
7. **Bài 7:** Chưa. Cần ít nhất **số lượt tiếp cận, chi phí thu hút, chuyển đổi theo cùng mẫu số, giá trị ròng, hoàn tiền, cơ cấu khách và thời gian**, rồi lựa chọn phương pháp đánh giá phù hợp; chênh lệch tổng giá trị không chứng minh tác động nhân quả của kênh.

## Ghi nhớ

- **Chọn thao tác theo hình dạng kết quả muốn có**, không theo việc hàm nào quen tay.
- **`agg` giảm dữ liệu về cấp nhóm; `transform` trả giá trị về từng hàng; `apply` linh hoạt nhưng cần kiểm soát cấu trúc đầu ra.**
- **Shape đúng chưa chắc grain đúng.** Kiểm tra khóa, index, số hàng và đối soát tổng trước khi gắn kết quả vào bảng khác.
- **Tổng nhóm bị lặp bởi transform không được cộng tiếp như giá trị giao dịch.**
- **Đúng KPI cần đúng mẫu số và trạng thái dữ liệu**; chọn công cụ pandas không thay thế việc xác minh phạm vi, chất lượng và điều kiện suy luận.

Trong DATA_ANALYTICS, thói quen xác định **“một hàng đầu ra đại diện cho gì?”** trước khi dùng `agg`, `transform` hay `apply` là nền tảng để dữ liệu được chuẩn bị đúng cho phân khúc, kiểm định giả thuyết, dự báo và khuyến nghị có căn cứ.
