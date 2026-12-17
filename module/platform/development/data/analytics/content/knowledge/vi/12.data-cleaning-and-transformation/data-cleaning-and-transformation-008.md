# Chuyển dữ liệu giữa dạng dài và dạng rộng

> **Nguyên tắc:** Chuyển dạng dữ liệu (*reshape*) là thay đổi **cách tổ chức các quan sát và biến**, không phải tự động tạo thêm giao dịch hay xóa mất quan sát. Muốn chuyển đúng, phải xác định **khóa duy nhất, đơn vị quan sát (*grain*), trường đo lường và quy tắc xử lý tổ hợp thiếu hoặc trùng** trước khi dùng `melt()`, `pivot()`, `pivot_table()` hay `pivot_longer()` / `pivot_wider()`.

Trong chương **Làm sạch và biến đổi** của module **DATA_ANALYTICS**, chúng ta chuẩn bị dữ liệu phục vụ một quy trình đi từ câu hỏi kinh doanh đến phân tích có căn cứ. Python hoặc R có thể được dùng để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Nhưng một phép xoay bảng sai có thể làm chỉ số bị nhân đôi, đánh tráo nhóm hoặc biến dữ liệu chưa biết thành số 0. Bài này tập trung vào **chuyển dữ liệu giữa dạng dài và dạng rộng một cách có thể kiểm tra, tái lập và bảo toàn ý nghĩa nghiệp vụ**.

**Sau bài học, bạn có thể:**

1. Phân biệt dạng dài (*long/tidy*) và dạng rộng (*wide*) dựa trên khóa và grain.
2. Dùng `pandas.melt()`, `DataFrame.pivot()`, `pivot_table()`, `stack()/unstack()` và các thao tác liên quan đúng ngữ nghĩa.
3. Dùng `tidyr::pivot_longer()` và `pivot_wider()` trong R, kể cả trường hợp nhiều chỉ số.
4. Phát hiện khóa trùng, tổ hợp thiếu, kiểu dữ liệu thay đổi và nguy cơ tổng hợp sai.
5. Đối soát phép chuyển đi–về, thiết kế kiểm tra chất lượng và diễn giải ảnh hưởng đến KPI kinh doanh.

## 1. Dạng dài và dạng rộng khác nhau như thế nào?

Giả sử ứng dụng cho thuê cần theo dõi số đơn **được xác nhận** theo **thành phố, tuần bắt đầu và kênh**. Ta có hai cách trình bày **cùng một dữ liệu**.

### Dạng dài (*long*)

Mỗi dòng đại diện cho **một tổ hợp (`city`, `week_start`, `channel`)**. Kênh là một **giá trị trong cột**; số đơn là một **biến đo**.

| city | week_start | channel | confirmed_orders |
|---|---|---|---:|
| HCM | 2026-12-07 | mobile | 8 |
| HCM | 2026-12-07 | web | 5 |
| HCM | 2026-12-14 | mobile | 11 |
| HCM | 2026-12-14 | web | 6 |
| HN | 2026-12-07 | mobile | 4 |
| HN | 2026-12-07 | web | 3 |
| HN | 2026-12-14 | mobile | 7 |
| HN | 2026-12-14 | web | 5 |
| **Tổng** | | | **49** |

Các mốc ngày trên là **thứ Hai bắt đầu tuần**, dùng theo lịch ngày tại **Asia/Ho_Chi_Minh**. Đây là **dữ liệu giả định dùng để học**, không phải dữ liệu hoạt động thật. Mỗi giá trị là số đơn đã được tổng hợp hợp lệ ở grain này, không phải số dòng sự kiện thô.

### Dạng rộng (*wide*)

Mỗi dòng đại diện cho **một tổ hợp (`city`, `week_start`)**. Từng giá trị `channel` trở thành **một cột**.

| city | week_start | mobile | web | weekly_total |
|---|---|---:|---:|---:|
| HCM | 2026-12-07 | 8 | 5 | 13 |
| HCM | 2026-12-14 | 11 | 6 | 17 |
| HN | 2026-12-07 | 4 | 3 | 7 |
| HN | 2026-12-14 | 7 | 5 | 12 |
| **Tổng** | | **30** | **19** | **49** |

Cột `weekly_total` được **tính thêm sau** chuyển dạng, không phải một kênh. Nếu sau này chuyển bảng rộng về dài, phải **chỉ chọn `mobile` và `web`** để tránh tính dòng “total” như một kênh mới và đếm trùng.

### So sánh để chọn dạng phù hợp

| Tiêu chí | Dạng dài | Dạng rộng |
|---|---|---|
| **Khóa của một dòng** | `city` + `week_start` + `channel` | `city` + `week_start` |
| **Trường phân loại kênh** | Một cột `channel` | Tên nhiều cột như `mobile`, `web` |
| **Thêm kênh mới** | Thêm những dòng có `channel` mới | Thường phải có cột mới |
| **Nhóm và biểu đồ** | Thuận tiện cho `groupby`, faceting, nhiều biểu đồ và mô hình theo nhóm | Tiện cho bảng so sánh cạnh nhau, ma trận đặc trưng, một số thuật toán |
| **Rủi ro chính** | Khóa không thực sự duy nhất, dẫn đến cộng lặp | Tổ hợp thiếu, trùng khóa khi xoay, cột động quá nhiều và hiểu nhầm `NA` là 0 |
| **Cần nhớ** | “Một biến phân loại nằm ở một cột” | “Các mức của biến phân loại nằm trong tên cột” |

Không có dạng nào **luôn tốt hơn**. Dạng phù hợp phụ thuộc vào tác vụ tiếp theo. Việc chuyển dạng không chứng minh các số đo gốc đã đúng; nó chỉ thay cách biểu diễn.

## 2. Xác định khóa và grain trước khi xoay

Trước mọi phép chuyển, viết rõ hợp đồng:

| Thành phần | Quy tắc trong ví dụ |
|---|---|
| **Quan sát ở bảng dài** | Một thành phố × một tuần × một kênh. |
| **Khóa duy nhất của dạng dài** | (`city`, `week_start`, `channel`). |
| **Khóa duy nhất của dạng rộng** | (`city`, `week_start`). |
| **Biến được xoay thành cột** | `channel`, có hai giá trị `mobile` và `web`. |
| **Biến giá trị** | `confirmed_orders`, kiểu nguyên, không âm. |
| **Nguồn giá trị** | Số đơn xác nhận đã được tính **một lần trên một `booking_id` hợp lệ**, không phải số event có thể bị retry. |
| **Múi giờ** | Tuần kinh doanh xác định bằng ngày tại Asia/Ho_Chi_Minh. |
| **Tổ hợp thiếu** | Chưa biết là **0** hay **thiếu dữ liệu** cho đến khi xác minh ở nguồn. |
| **Tổ hợp trùng** | Phải điều tra nguồn; chỉ cộng khi các dòng đại diện cho những thành phần **không trùng nhau và cộng được**. |

Hai dòng trùng cùng (`city`, `week_start`, `channel`) có thể là:

1. **Bản sao kỹ thuật:** dữ liệu bị nạp lại, không được cộng lần nữa.
2. **Hai phần của một tổng:** ví dụ hai cửa hàng riêng biệt trong cùng thành phố; có thể cộng nếu mỗi đơn xuất hiện đúng một lần và KPI có tính cộng được.
3. **Hai phiên bản của cùng KPI:** số liệu sơ bộ và số liệu đã chốt; không được cộng, phải chọn phiên bản theo chính sách.
4. **Thiếu chiều khóa:** dữ liệu thực còn phân theo loại sản phẩm/nhóm khách, nhưng bảng đang bỏ trường đó.

Vì vậy, **`pivot()` báo lỗi trùng khóa là một tín hiệu cần kiểm tra, không phải trở ngại phải che đi bằng `aggfunc='sum'`**.

## 3. Pandas: từ dạng dài sang dạng rộng bằng pivot()

Đây là ví dụ Python/pandas **tự chứa**, không cần tệp ngoài. Mọi phép kiểm tra đều dựa trên tám dòng ở mục 1.

```python
import pandas as pd

rows = [
    ("HCM", "2026-12-07", "mobile",  8),
    ("HCM", "2026-12-07", "web",     5),
    ("HCM", "2026-12-14", "mobile", 11),
    ("HCM", "2026-12-14", "web",     6),
    ("HN",  "2026-12-07", "mobile",  4),
    ("HN",  "2026-12-07", "web",     3),
    ("HN",  "2026-12-14", "mobile",  7),
    ("HN",  "2026-12-14", "web",     5),
]

long_df = pd.DataFrame(
    rows,
    columns=["city", "week_start", "channel", "confirmed_orders"],
)
long_df["week_start"] = pd.to_datetime(
    long_df["week_start"], format="%Y-%m-%d"
)

keys_long = ["city", "week_start", "channel"]
assert len(long_df) == 8
assert not long_df.duplicated(subset=keys_long).any()
assert long_df["confirmed_orders"].notna().all()
assert (long_df["confirmed_orders"] >= 0).all()
assert long_df["confirmed_orders"].sum() == 49

wide_df = (
    long_df.pivot(
        index=["city", "week_start"],
        columns="channel",
        values="confirmed_orders",
    )
    .rename_axis(columns=None)
    .reset_index()
    .loc[:, ["city", "week_start", "mobile", "web"]]
    .sort_values(["city", "week_start"])
    .reset_index(drop=True)
)

wide_df["weekly_total"] = wide_df["mobile"] + wide_df["web"]

assert len(wide_df) == 4
assert wide_df["weekly_total"].sum() == 49
assert wide_df[["mobile", "web"]].sum().sum() == 49
print(wide_df)
```

**Giải thích:**

- `index=["city", "week_start"]`: các cột **giữ làm khóa của mỗi dòng rộng**.
- `columns="channel"`: các giá trị `mobile` và `web` trở thành tên cột.
- `values="confirmed_orders"`: giá trị được đặt vào ô giao giữa khóa dòng và kênh.
- `pivot()` **không tổng hợp** nhiều dòng vào một ô. Khi có hai bản ghi cùng khóa dòng và kênh, nó phát sinh lỗi.
- `rename_axis(columns=None)` chỉ bỏ tên trục cột do pivot tạo ra; không đổi nội dung dữ liệu.
- `reset_index()` chuyển các khóa dòng từ `MultiIndex` về cột thường để dễ xuất bảng hoặc ghép với dữ liệu khác.

**Đầu ra:** HCM có tổng 13 và 17 theo hai tuần; HN là 7 và 12. Tổng 49 đơn được **bảo toàn** vì đây là phép chuyển dạng thuần túy trên khóa duy nhất và không có tổ hợp thiếu.

### 3.1. Tại sao không nhóm theo thành phố một mình?

Nếu viết `index="city"` nhưng dữ liệu còn hai tuần cho cùng kênh, mỗi ô (`city`, `channel`) chứa **hai giá trị**. `pivot()` sẽ báo lỗi. Lỗi không nằm ở pandas mà ở việc bạn đã **bỏ quên `week_start` khỏi grain**.

Nếu câu hỏi thật sự chỉ cần tổng hai tuần theo thành phố, trước tiên phải có yêu cầu kinh doanh về kỳ cộng và điều kiện dữ liệu đầy đủ, sau đó **tổng hợp theo (`city`, `channel`)** rồi mới xoay. Khi đó kết quả có grain mới và **không phải** phép chuyển dạng giữ nguyên mức chi tiết ban đầu.

## 4. Pandas: từ dạng rộng trở lại dạng dài bằng melt()

`melt()` lấy một hoặc nhiều **cột giá trị** và đưa chúng thành các cặp **tên biến – giá trị**, trong khi giữ các cột định danh.

```python
restored_long = (
    wide_df.melt(
        id_vars=["city", "week_start"],
        value_vars=["mobile", "web"],  # KHÔNG lấy weekly_total
        var_name="channel",
        value_name="confirmed_orders",
    )
    .sort_values(["city", "week_start", "channel"])
    .reset_index(drop=True)
)

expected_long = (
    long_df.sort_values(["city", "week_start", "channel"])
           .reset_index(drop=True)
)

pd.testing.assert_frame_equal(
    restored_long[expected_long.columns],
    expected_long,
    check_dtype=True,
    check_exact=True,
)
assert len(restored_long) == 8
assert restored_long["confirmed_orders"].sum() == 49
```

**Ý nghĩa của các tham số:**

| Tham số | Vai trò trong ví dụ |
|---|---|
| `id_vars` | Hai khóa `city` và `week_start` được lặp lại theo mỗi kênh. |
| `value_vars` | Hai cột `mobile` và `web` sẽ được trải xuống các dòng. |
| `var_name` | Tên cột mới chứa tên kênh: `channel`. |
| `value_name` | Tên cột mới chứa số đơn: `confirmed_orders`. |

Với phép xoay thuần túy, đối soát **đi–về** là một cách kiểm tra mạnh: chuẩn hóa cùng thứ tự hàng và cột rồi kiểm tra nhãn, giá trị, kiểu dữ liệu. Nhưng **chỉ đối soát tổng là chưa đủ**: hai thành phố có thể bị tráo số đơn mà tổng 49 vẫn không đổi.

### 4.1. Lỗi hay gặp: đưa tổng vào cùng nhóm cột

Nếu dùng:

```python
# SAI nếu muốn khôi phục bảng dài gồm đúng 2 kênh.
wrong_long = wide_df.melt(
    id_vars=["city", "week_start"],
    var_name="channel",
    value_name="confirmed_orders",
)
```

Pandas sẽ đưa cả `weekly_total` thành **“channel = weekly_total”**. Mỗi dòng rộng lúc đó đóng góp thêm một bản ghi bằng tổng hai kênh, làm tổng số đơn sau melt thành **98 thay vì 49**. Các cột tổng phụ, tỷ lệ hoặc thuộc tính khác phải được **loại khỏi `value_vars`** khi không cùng loại chỉ số.

## 5. Khi khóa trùng: phân biệt pivot() và pivot_table()

Giả sử bảng dài ở mục 3 có thêm một dòng **HCM, 2026-12-07, mobile, 2**. Đây là **tình huống giả định riêng** để minh họa lỗi khóa; **không cộng vào bộ dữ liệu chuẩn 49 đơn**.

```python
duplicate_case = pd.concat(
    [
        long_df,
        pd.DataFrame({
            "city": ["HCM"],
            "week_start": [pd.Timestamp("2026-12-07")],
            "channel": ["mobile"],
            "confirmed_orders": [2],
        }),
    ],
    ignore_index=True,
)

assert duplicate_case.duplicated(
    ["city", "week_start", "channel"]
).sum() == 1

# Sẽ báo ValueError vì một ô đích có hai hàng ứng viên:
# duplicate_case.pivot(
#     index=["city", "week_start"],
#     columns="channel",
#     values="confirmed_orders",
# )
```

Một cách **tổng hợp có chủ đích** là:

```python
aggregated_wide = duplicate_case.pivot_table(
    index=["city", "week_start"],
    columns="channel",
    values="confirmed_orders",
    aggfunc="sum",
)
# HCM, 2026-12-07, mobile lúc này bằng 8 + 2 = 10.
```

Nhưng hãy hỏi dòng **2** có nghĩa gì:

- Nếu đó là **hai đơn bổ sung, không trùng** với tám đơn ban đầu và cùng thuộc nhóm, số 10 có thể đúng.
- Nếu đó là **bản sao hoặc một phiên bản tính lại** của cùng những đơn đã có, tổng 10 là **sai**.
- Nếu các hàng là **tỷ lệ chuyển đổi** đã tính ở hai phân khúc, dùng `aggfunc="sum"` hầu như chắc chắn sai. Phải quay về **tử số và mẫu số** để tính tỷ lệ gộp có trọng số.

Lưu ý: nếu bỏ `aggfunc`, `pivot_table()` **mặc định tính trung bình** cho biến giá trị, không phải tổng. Với dữ liệu đếm đơn, giá trị trung bình 5 giữa 8 và 2 **không phải** số đơn. Vì vậy phải viết rõ phép tổng hợp và lý do nghiệp vụ.

### 5.1. Quy trình phát hiện khóa trùng trước khi xoay

```python
duplicate_groups = (
    duplicate_case.groupby(
        ["city", "week_start", "channel"],
        dropna=False,
    )
    .agg(
        source_rows=("confirmed_orders", "size"),
        total_if_additive=("confirmed_orders", "sum"),
    )
    .reset_index()
    .query("source_rows > 1")
)

print(duplicate_groups)
```

Kết quả có một nhóm HCM/2026-12-07/mobile với **2 dòng nguồn**. `total_if_additive = 10` chỉ là **phương án nếu cộng được**, chưa phải giá trị chính thức. Kiểm tra nguồn gốc `booking_id`, lần nạp, phiên bản KPI và các chiều còn thiếu trước khi quyết định.

**Không dùng `drop_duplicates()` hoặc `aggfunc="first"` như mẹo khiến lỗi biến mất.** Hai cách đó cần một quy tắc nghiệp vụ giải thích bản nào được giữ hoặc vì sao có thể bỏ một bản.

## 6. Tổ hợp thiếu: NA khác số 0

Giả sử từ bảng chuẩn, ta **bỏ dòng HN – 2026-12-14 – web (5 đơn)** để tạo một bộ dữ liệu **bị thiếu có chủ đích**. Khi pivot:

```python
incomplete = long_df.loc[
    ~(
        long_df["city"].eq("HN")
        & long_df["week_start"].eq(pd.Timestamp("2026-12-14"))
        & long_df["channel"].eq("web")
    )
].copy()

wide_incomplete = incomplete.pivot(
    index=["city", "week_start"],
    columns="channel",
    values="confirmed_orders",
)

print(wide_incomplete)
# Ô HN / 2026-12-14 / web là NaN.
```

Có ba tình huống nghiệp vụ rất khác nhau:

1. **Không có đơn nào thật** (*true zero*): nguồn xác nhận toàn bộ nhóm kênh/tuần đã được theo dõi đầy đủ, nhưng số đơn bằng 0. Khi đó điền 0 có thể đúng.
2. **Thiếu dữ liệu** (*unknown*): nguồn chưa gửi, log lỗi hoặc kỳ chưa chốt. Điền 0 sẽ **làm thấp KPI** và che lỗi.
3. **Không áp dụng** (*structural missing*): kênh web chưa mở ở thành phố đó trong tuần ấy. Đây có thể cần nhãn “không áp dụng” thay vì 0 để tránh hiểu nhầm hiệu quả kinh doanh.

Với bộ dữ liệu bị bỏ một dòng ở trên, **không có bằng chứng** rằng HN không có đơn web tuần 14/12; ta biết dòng đó đã bị bỏ khỏi nguồn minh họa. Phải để **thiếu** và điều tra, không tự điền 0.

Khi cần biểu diễn số đếm nhưng vẫn giữ giá trị thiếu, dùng kiểu nullable integer:

```python
wide_nullable = wide_incomplete.astype("Int64")
assert pd.isna(
    wide_nullable.loc[("HN", pd.Timestamp("2026-12-14")), "web"]
)
```

Pandas thường dùng `NaN` và có thể chuyển cột số nguyên thành `float` nếu sau pivot có tổ hợp thiếu. `astype("Int64")` (chữ **I viết hoa**) cho phép số nguyên đi kèm `pd.NA`, thích hợp khi hợp đồng đầu ra cần số nguyên hoặc không xác định.

Chỉ khi có **quy tắc nghiệp vụ đã xác minh** rằng mọi tổ hợp vắng mặt thực sự là 0, mới cân nhắc:

```python
# Chỉ dùng nếu nguồn xác nhận tổ hợp vắng mặt = 0!
wide_zero_only_if_verified = wide_incomplete.fillna(0).astype("int64")
```

Việc áp dụng `fillna(0)` máy móc có thể làm giảm tổng so với thực tế mà không báo sai. Ngược lại, khi các số 0 đã được ghi thành **dòng hợp lệ với `confirmed_orders=0`**, hãy giữ nguyên số 0 đó; không loại nó vì tưởng “không có dữ liệu”.

### 6.1. Hoàn thiện danh mục tổ hợp kỳ vọng

Nếu hợp đồng quy định mỗi **thành phố đang hoạt động × tuần đã chốt × kênh được mở** bắt buộc phải có một dòng, có thể đối chiếu tập khóa kỳ vọng:

```python
expected_keys = pd.MultiIndex.from_product(
    [
        ["HCM", "HN"],
        pd.to_datetime(["2026-12-07", "2026-12-14"]),
        ["mobile", "web"],
    ],
    names=["city", "week_start", "channel"],
)

observed_keys = pd.MultiIndex.from_frame(
    incomplete[["city", "week_start", "channel"]]
)
missing_keys = expected_keys.difference(observed_keys)
print(missing_keys)
# Một tổ hợp còn thiếu: HN / 2026-12-14 / web.
```

Trong thực tế, không nên tạo mọi tổ hợp kiểu tích Descartes nếu một số thành phố chưa kinh doanh hoặc kênh chưa triển khai. Danh mục kỳ vọng cần xuất phát từ **lịch hoạt động, hiệu lực kênh và phạm vi báo cáo đã được xác nhận**, không phải danh sách toàn bộ giá trị từng xuất hiện.

## 7. Nhiều chỉ số: tránh gộp các đại lượng không cùng nghĩa

Một bộ dữ liệu thực tế thường chứa cả **số người đủ điều kiện** và **số người chuyển đổi**. Để tính tỷ lệ, phải giữ cả **tử số** và **mẫu số** khi chuyển dạng.

Tạo một ví dụ nhỏ, **độc lập với phép tổng số đơn 49 ở mục 1**, gồm cùng thành phố và một tuần nhưng chỉ tập trung vào tỷ lệ người dùng:

| city | week_start | channel | converted_users | eligible_users | conversion_rate |
|---|---|---|---:|---:|---:|
| HCM | 2026-12-07 | mobile | 8 | 100 | 8% |
| HCM | 2026-12-07 | web | 5 | 20 | 25% |

Nếu muốn tỷ lệ chuyển đổi chung HCM tuần đó:

\[
\text{Conversion rate}
=\frac{8+5}{100+20}
=\frac{13}{120}
\approx 10{,}83\%.
\]

**Sai:** lấy trung bình không trọng số của 8% và 25% để được **16,5%**. Hai kênh có mẫu số khác nhau nên trung bình thẳng hai tỷ lệ không đại diện cho tỷ lệ toàn bộ người dùng.

### 7.1. pivot() nhiều biến giá trị trong pandas

```python
rates_long = pd.DataFrame({
    "city": ["HCM", "HCM"],
    "week_start": pd.to_datetime(
        ["2026-12-07", "2026-12-07"]
    ),
    "channel": ["mobile", "web"],
    "converted_users": [8, 5],
    "eligible_users": [100, 20],
})

rates_wide = rates_long.pivot(
    index=["city", "week_start"],
    columns="channel",
    values=["converted_users", "eligible_users"],
)

# Khi values là nhiều cột, pandas tạo cột MultiIndex.
rates_wide.columns = [
    f"{metric}_{channel}" for metric, channel in rates_wide.columns
]
rates_wide = rates_wide.reset_index()

rates_wide["conversion_rate_total"] = (
    (rates_wide["converted_users_mobile"]
     + rates_wide["converted_users_web"])
    /
    (rates_wide["eligible_users_mobile"]
     + rates_wide["eligible_users_web"])
)

assert abs(
    rates_wide.loc[0, "conversion_rate_total"] - 13 / 120
) < 1e-12
```

Sau bước này, các cột `converted_users_mobile`, `converted_users_web`, `eligible_users_mobile` và `eligible_users_web` là các biến đo có nhãn kênh. **Không** tính tổng `conversion_rate` trực tiếp nếu bạn muốn tỷ lệ gộp.

### 7.2. Đưa nhiều chỉ số về dạng dài với wide_to_long()

Nếu tên cột theo quy ước **`<metric>_<channel>`**, pandas cung cấp `wide_to_long()`:

```python
rates_restored = pd.wide_to_long(
    rates_wide.drop(columns=["conversion_rate_total"]),
    stubnames=["converted_users", "eligible_users"],
    i=["city", "week_start"],
    j="channel",
    sep="_",
    suffix="mobile|web",
).reset_index()

rates_restored = rates_restored.sort_values(
    ["city", "week_start", "channel"]
).reset_index(drop=True)

pd.testing.assert_frame_equal(
    rates_restored[
        ["city", "week_start", "channel",
         "converted_users", "eligible_users"]
    ],
    rates_long.sort_values(
        ["city", "week_start", "channel"]
    ).reset_index(drop=True),
    check_dtype=True,
    check_exact=True,
)
```

`wide_to_long()` giúp khi **tên các cột đã mã hóa hai chiều**: tên chỉ số và tên kênh. Tuy nhiên, hãy ghi rõ quy tắc đặt tên và kiểm tra `i` là khóa duy nhất. Nếu tên cột không nhất quán, nên chuẩn hóa schema trước khi cố tách tên bằng dấu gạch dưới.

## 8. R: pivot_longer() và pivot_wider() trong tidyr

Trong hệ sinh thái R, `tidyr` hỗ trợ cùng ý tưởng: `pivot_wider()` biến giá trị phân loại thành tên cột, còn `pivot_longer()` đưa nhiều cột thành dòng.

### 8.1. Ví dụ R tự chứa: dài → rộng → dài

Cần có `tidyr` và `dplyr` trong môi trường học R; ví dụ không truy cập dữ liệu ngoài.

```r
library(tidyr)
library(dplyr)

long_r <- tibble(
  city = c("HCM", "HCM", "HCM", "HCM",
           "HN",  "HN",  "HN",  "HN"),
  week_start = as.Date(c(
    "2026-12-07", "2026-12-07",
    "2026-12-14", "2026-12-14",
    "2026-12-07", "2026-12-07",
    "2026-12-14", "2026-12-14"
  )),
  channel = c("mobile", "web", "mobile", "web",
              "mobile", "web", "mobile", "web"),
  confirmed_orders = c(8L, 5L, 11L, 6L, 4L, 3L, 7L, 5L)
)

stopifnot(
  nrow(long_r) == 8L,
  sum(long_r$confirmed_orders) == 49,
  nrow(distinct(long_r, city, week_start, channel)) == 8L
)

wide_r <- long_r %>%
  pivot_wider(
    id_cols = c(city, week_start),
    names_from = channel,
    values_from = confirmed_orders
  ) %>%
  mutate(weekly_total = mobile + web) %>%
  arrange(city, week_start)

print(wide_r)
# Bốn dòng: HCM (13,17); HN (7,12).

restored_r <- wide_r %>%
  pivot_longer(
    cols = c(mobile, web),       # Không chọn weekly_total
    names_to = "channel",
    values_to = "confirmed_orders"
  ) %>%
  arrange(city, week_start, channel)

expected_r <- long_r %>%
  arrange(city, week_start, channel)

stopifnot(
  nrow(restored_r) == 8L,
  sum(restored_r$confirmed_orders) == 49,
  isTRUE(all.equal(
    restored_r, expected_r,
    check.attributes = TRUE
  ))
)
```

Trong `pivot_wider()`:

- `id_cols` là các khóa sẽ giữ thành dòng.
- `names_from` xác định trường trở thành tên cột.
- `values_from` xác định giá trị chứa trong mỗi ô.
- Khi nhiều dòng cùng rơi vào một ô, `pivot_wider()` có thể cảnh báo và tạo **list-column** nếu không được chỉ dẫn cách xử lý. Đó là tín hiệu cần kiểm tra khóa.
- `values_fn` có thể xác định phép tổng hợp (ví dụ `sum`) **chỉ khi có chính sách cộng hợp lệ**.
- `values_fill` có thể điền giá trị vào các tổ hợp thiếu **chỉ khi hiểu rõ ý nghĩa của phần thiếu**.

`pivot_longer()` cho phép chỉ định rõ các cột `mobile`, `web`; nếu dùng `cols = -c(city, week_start)` trên bảng có `weekly_total`, bạn sẽ vô tình trải thêm cả cột tổng.

### 8.2. Tình huống nhiều chỉ số: .value và names_pattern

Giả sử dữ liệu rộng có bốn cột `converted_users_mobile`, `converted_users_web`, `eligible_users_mobile` và `eligible_users_web`. Có thể tách **tên chỉ số** và **kênh** bằng biểu thức chính quy, dùng `.value` để chỉ ra phần nào của tên cột phải trở thành **tên cột đo lường**:

```r
wide_rates_r <- tibble(
  city = "HCM",
  week_start = as.Date("2026-12-07"),
  converted_users_mobile = 8L,
  converted_users_web = 5L,
  eligible_users_mobile = 100L,
  eligible_users_web = 20L
)

long_rates_r <- wide_rates_r %>%
  pivot_longer(
    cols = matches("^(converted_users|eligible_users)_(mobile|web)$"),
    names_to = c(".value", "channel"),
    names_pattern = "^(converted_users|eligible_users)_(mobile|web)$"
  )

stopifnot(
  nrow(long_rates_r) == 2L,
  sum(long_rates_r$converted_users) == 13,
  sum(long_rates_r$eligible_users) == 120
)
```

Kết quả có hai dòng (`mobile`, `web`), giữ **hai cột đo lường** `converted_users` và `eligible_users`. Regex được viết rõ vì tên chỉ số vốn đã chứa dấu gạch dưới; dùng `names_sep = "_"` một cách máy móc sẽ tách sai thành quá nhiều phần.

## 9. MultiIndex, stack() và unstack() trong pandas

Pandas còn có `stack()`/`unstack()` để chuyển một cấp `Index`/`MultiIndex` giữa hàng và cột. Đây là cách làm mạnh khi dữ liệu đã có nhiều cấp chỉ mục.

```python
indexed = long_df.set_index(
    ["city", "week_start", "channel"]
)["confirmed_orders"]

wide_with_multiindex = indexed.unstack("channel")
print(wide_with_multiindex)

# Đối chiếu với pivot tương đương sau khi sắp cùng nhãn.
pd.testing.assert_frame_equal(
    wide_with_multiindex.sort_index(axis=0).sort_index(axis=1),
    long_df.pivot(
        index=["city", "week_start"],
        columns="channel",
        values="confirmed_orders",
    ).sort_index(axis=0).sort_index(axis=1),
    check_dtype=True,
    check_exact=True,
)
```

`unstack("channel")` đưa cấp chỉ mục `channel` thành các cột. Ngược lại, `stack()` có thể đưa cột thành cấp chỉ mục, nhưng hành vi liên quan các ô thiếu và cách triển khai có thể thay đổi giữa phiên bản pandas. Nếu phải giữ chính xác thông tin tổ hợp thiếu, hãy **quy định rõ có giữ ô thiếu hay bỏ chúng** và kiểm thử kết quả trên phiên bản pandas được dùng.

Không dùng `reset_index()` hoặc `stack()` chỉ để khiến mã ngắn; lựa chọn phải dựa trên yêu cầu đầu ra và khả năng giữ nhãn, kiểu dữ liệu, giá trị thiếu.

## 10. Đơn vị quan sát thay đổi thế nào sau reshape?

Một phép `pivot` trên khóa duy nhất **không thay giá trị**, nhưng chuyển số dòng/cột:

- Trước: **8 dòng dài**, mỗi dòng thành phố × tuần × kênh.
- Sau: **4 dòng rộng**, mỗi dòng thành phố × tuần và **2 cột kênh**.
- Sau `melt` đúng cột: quay về **8 dòng dài**.

Với mô hình phân tích:

- **Biểu đồ theo kênh:** dạng dài thuận tiện khi mỗi dòng là một quan sát–nhóm và `channel` được dùng như màu/nhãn.
- **So sánh hai kênh cùng một tuần:** dạng rộng thuận tiện để tính `mobile - web`, nhưng phải hiểu số chênh lệch là **số đơn**, không phải tác động nhân quả của kênh.
- **Dự báo theo tuần:** dạng rộng có thể tạo feature `mobile` và `web`; nếu dùng để dự báo tương lai, phải xác định **những số đo đó đã biết tại thời điểm dự báo hay chưa**, tránh rò rỉ dữ liệu.
- **Thử nghiệm A/B:** giữ grain đơn vị ngẫu nhiên hóa trước, không lấy mỗi cột treatment/control trên một dòng như bằng chứng hai nhóm được ghép cặp khi thực tế độc lập.
- **Phân khúc:** một khách có thể xuất hiện nhiều dòng dài theo giao dịch, nhưng bảng rộng một dòng/khách phải có quy tắc gộp trước và kiểm tra khóa khách.

Đừng nhầm **giảm số dòng vì chuyển dữ liệu sang dạng rộng** với việc dữ liệu bị loại, hay **tăng số dòng do `melt`** với việc phát sinh giao dịch mới. Điều quan trọng là **tập quan sát đúng và giá trị theo từng khóa được bảo toàn**.

## 11. Kiểm tra chất lượng trước và sau chuyển dạng

Một quy trình đáng tin gồm bốn lớp kiểm tra.

### 11.1. Trước khi pivot: schema, khóa, danh mục

```python
assert set(long_df.columns) == {
    "city", "week_start", "channel", "confirmed_orders"
}
assert long_df[keys_long].notna().all().all()
assert not long_df.duplicated(keys_long).any()
assert set(long_df["channel"]) <= {"mobile", "web"}
assert pd.api.types.is_integer_dtype(long_df["confirmed_orders"])
assert (long_df["confirmed_orders"] >= 0).all()
```

Khi dữ liệu thô là event stream có nhiều dòng trên mỗi đơn, những kiểm tra này không đủ: phải xây metric đúng grain và xử lý retry/trạng thái trước. `reshape` không thay thế quy trình làm sạch ở lớp nguồn.

### 11.2. Sau khi pivot: số dòng và tổng

```python
assert wide_df[["city", "week_start"]].duplicated().sum() == 0
assert len(wide_df) == long_df[
    ["city", "week_start"]
].drop_duplicates().shape[0]
assert wide_df[["mobile", "web"]].sum().sum() == (
    long_df["confirmed_orders"].sum()
)
```

Đối soát tổng phù hợp khi các giá trị là **số đếm cộng được** và mỗi ô đúng một thành phần. Với tỷ lệ đã chia hoặc chỉ số trung bình, **không** cộng các giá trị theo cách này; hãy đối soát tử số, mẫu số hoặc công thức tổng hợp.

### 11.3. Đối chiếu theo khóa, không chỉ tổng

```python
original = long_df.sort_values(keys_long).reset_index(drop=True)
roundtrip = (
    wide_df.melt(
        id_vars=["city", "week_start"],
        value_vars=["mobile", "web"],
        var_name="channel",
        value_name="confirmed_orders",
    )
    .sort_values(keys_long)
    .reset_index(drop=True)
)
pd.testing.assert_frame_equal(
    roundtrip[original.columns],
    original,
    check_dtype=True,
    check_exact=True,
)
```

Nếu hai số của HN và HCM vô tình bị đổi chỗ, tổng 49 vẫn đúng nhưng **assert theo khóa** sẽ phát hiện.

### 11.4. Dữ liệu thiếu, thứ tự và kiểu

- Kiểm tra cột kênh bị thiếu hoặc phát sinh ngoài danh mục kỳ vọng; pivot có thể tạo **cột động** theo giá trị thực có trong nguồn.
- Cần có **thứ tự hiển thị xác định** sau chuyển dạng để tái lập báo cáo, nhưng không nhầm thay đổi thứ tự với thay đổi ngữ nghĩa.
- Kiểm tra cột `confirmed_orders` giữ kiểu nguyên; sau pivot có ô thiếu có thể trở thành `float`. Kiểm tra lại kiểu nullable và chính sách giá trị thiếu.
- Kiểm tra **không có cột KPI phụ** như `weekly_total` bị đưa xuống dòng khi melt.
- Nếu có số đơn bị âm hoặc tổng bất thường, phải tìm nguyên nhân ở **ngữ nghĩa KPI** trước khi làm phép cộng hoặc fill.

## 12. Những sai lầm hay gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Pivot chỉ theo `city` nhưng dữ liệu còn `week_start` | Nhiều dòng vào cùng ô; `pivot()` báo lỗi. | Giữ đủ khóa ở `index` hoặc tổng hợp theo kỳ có chủ đích. |
| Dùng `pivot_table()` mặc định khi muốn đếm đơn | Mặc định trung bình, có thể làm mất nghĩa số đếm. | Xác định grain và chỉ dùng `aggfunc="sum"` nếu các thành phần cộng được. |
| Xử lý trùng bằng `first` hoặc `drop_duplicates` không có quy tắc | Mất giao dịch hoặc che lỗi nguồn. | Kiểm tra retry, version, chiều khóa và nguồn có thẩm quyền. |
| `fillna(0)` cho mọi ô thiếu | Biến “chưa biết” hoặc “không áp dụng” thành 0. | Phân biệt true zero, missing data và structural missing. |
| Melt mọi cột trừ ID | `weekly_total` hoặc tỷ lệ bị hiểu như một kênh. | Chỉ rõ `value_vars`/`cols` cho các chỉ số cùng loại. |
| Ghép nhiều chỉ số thành một cột `value` rồi cộng | Trộn số người, số tiền và tỷ lệ. | Dùng cấu trúc nhiều cột đo lường, quy ước tên và đơn vị. |
| Coi trung bình các tỷ lệ kênh là tỷ lệ gộp | Sai khi quy mô mẫu số khác nhau. | Tính tổng tử số / tổng mẫu số. |
| Bỏ nhãn khi `to_numpy()` | Có thể tráo thành phố/kênh mà test không biết. | Kiểm tra khóa/nhãn bằng pandas trước khi chuyển mảng. |
| Không kiểm tra cột mới theo tên kênh | Một giá trị kênh viết sai tạo cột mới và làm thiếu cột kỳ vọng. | Chuẩn hóa danh mục và kiểm thử schema. |
| Đổi giá trị 0 thành NA hoặc ngược lại khi đi–về | Không thể đối soát đúng mức độ đầy đủ. | Ghi quy tắc NA rõ ràng, kiểm tra trước/sau từng bước. |
| Bảng rộng quá nhiều cột động | Khó bảo trì schema, mô hình và quy trình xuất báo cáo. | Cân nhắc giữ bảng dài và chuyển rộng chỉ tại điểm sử dụng. |
| Dùng bảng đã tổng hợp để suy nguyên nhân | Mất chi tiết và có thể tạo tương quan giả do gộp nhóm. | Giữ khả năng truy vết đến grain nguồn; thiết kế suy luận riêng. |

## 13. Mẫu kiểm tra trước khi bàn giao bảng đã reshape

```text
CÂU HỎI KINH DOANH:
- Quyết định cần dùng bảng sau chuyển dạng là gì?
- KPI nào, đơn vị gì, kỳ đo và timezone nào?

BẢNG NGUỒN:
- Một dòng đại diện cho gì?
- Khóa duy nhất và các chiều dữ liệu:
- Các biến đo, giá trị thiếu và quy tắc đơn vị:
- Số dòng, số khóa, số nhóm, tổng đối soát:

CHUYỂN DẠNG:
- Long -> wide hay wide -> long?
- id_vars/index; columns/names_from; values/values_from:
- Nếu có nhiều bản ghi trong một ô: điều tra hay tổng hợp?
- Nếu có tổ hợp thiếu: 0, chưa biết hay không áp dụng?
- Có cột tổng/tỷ lệ nào cần loại khỏi melt?

SAU CHUYỂN:
- Grain và khóa đầu ra:
- Cột kỳ vọng; dtype, null, thứ tự:
- Kiểm tra phép chuyển đi-về:
- Đối soát tổng/tử số/mẫu số theo từng khóa:
- Ngoại lệ chưa xử lý và người phụ trách:
```

Tài liệu này giúp người nhận bảng phân biệt **thay đổi hình dạng** với **thay đổi phương pháp tính KPI**. Việc chuyển dạng có thể lặp lại trong mỗi pipeline; hợp đồng và kiểm tra nên được viết thành test tự động.

## 14. Bài tập tự kiểm tra

Dựa trên bộ dữ liệu **8 dòng, 49 đơn** ở mục 1, hãy tự làm trước khi xem gợi ý. Các câu nêu thêm dòng dữ liệu hoặc mẫu số là **tình huống riêng**, không tự cộng vào bộ chuẩn.

**Bài 1 — Xác định grain.** Bảng dài có khóa duy nhất nào? Bảng rộng có khóa nào? Vì sao chỉ dùng `city` làm `index` trong `pivot()` là chưa đủ?

**Bài 2 — Tính bảng rộng.** Hãy điền `mobile`, `web` và `weekly_total` cho HCM tuần 07/12 và HN tuần 14/12. Tổng đơn toàn bảng là bao nhiêu?

**Bài 3 — Melt đúng cột.** Từ bảng rộng có `mobile`, `web`, `weekly_total`, cần chọn những cột nào làm `value_vars` để khôi phục đúng bảng dài? Nếu lấy cả ba, tổng số đơn sau chuyển dạng sẽ thành bao nhiêu?

**Bài 4 — Dữ liệu trùng.** Một dòng bổ sung ghi HCM/07-12/mobile = 2. `pivot()` có xử lý được không? Nếu dùng `pivot_table(aggfunc="sum")` sẽ cho số bao nhiêu, và khi nào kết quả đó mới đáng tin?

**Bài 5 — Tổ hợp thiếu.** Nếu thiếu bản ghi HN/14-12/web, nên điền 0 hay NA? Hãy liệt kê bằng chứng cần có để quyết định.

**Bài 6 — Tỷ lệ có trọng số.** Kênh mobile có 8 người chuyển đổi trên 100 người đủ điều kiện, web có 5 trên 20. Tỷ lệ chuyển đổi gộp là bao nhiêu? Vì sao 16,5% không phải đáp án?

**Bài 7 — Chọn công cụ.** Trong pandas, khi đã có MultiIndex (`city`, `week_start`, `channel`), hàm nào đưa `channel` thành cột? Trong R, dùng hàm nào để đổi các cột `mobile` và `web` thành dòng?

**Bài 8 — Kiểm thử.** Vì sao chỉ kiểm tra tổng 49 sau phép chuyển đi–về chưa đủ? Hãy nêu ít nhất hai kiểm tra khác.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Khóa dài là (`city`, `week_start`, `channel`); khóa rộng là (`city`, `week_start`). Chỉ dùng `city` làm index khiến hai tuần của cùng kênh rơi vào một ô.
- **Bài 2:** HCM 07/12: mobile **8**, web **5**, total **13**. HN 14/12: mobile **7**, web **5**, total **12**. Toàn bảng **49**.
- **Bài 3:** Chọn `value_vars=["mobile", "web"]`. Nếu lấy cả `weekly_total`, tổng sau melt là **98** (49 từ hai kênh cộng thêm 49 từ cột tổng).
- **Bài 4:** `pivot()` báo lỗi vì khóa trùng; `pivot_table(aggfunc="sum")` cho **10** ở ô HCM/07-12/mobile. Chỉ đúng nếu dòng 2 là thành phần bổ sung **không trùng** và KPI có tính cộng được; không đúng nếu là retry/version.
- **Bài 5:** Mặc định **NA/chưa biết** và kiểm tra lịch hoạt động kênh, độ đầy đủ dữ liệu, trạng thái chốt kỳ, đối soát đơn nguồn. Chỉ điền 0 nếu xác minh rằng có hoạt động theo dõi đầy đủ và thực sự không có đơn.
- **Bài 6:** `(8+5)/(100+20)=13/120≈10,83%`. Trung bình `(8%+25%)/2=16,5%` không trọng số nên sai vì mẫu số hai kênh khác nhau.
- **Bài 7:** Pandas: `unstack("channel")`; R: `tidyr::pivot_longer()` với `cols=c(mobile, web)`.
- **Bài 8:** Kiểm tra khóa duy nhất, tập nhãn/cột, từng giá trị theo khóa, dtype, giá trị thiếu và `assert_frame_equal` sau chuẩn hóa thứ tự; tổng bằng nhau không phát hiện việc tráo số giữa các thành phố.

</details>

## Ghi nhớ

- **Dạng dài** giữ các mức phân loại trong **cột giá trị**; **dạng rộng** trải chúng thành **nhiều cột**. Cả hai cần định nghĩa grain rõ ràng.
- `melt()`/`pivot_longer()` trải cột thành dòng; `pivot()`/`pivot_wider()` đưa giá trị phân loại thành tên cột. `stack()/unstack()` thao tác trên các cấp chỉ mục.
- **`pivot()` không tổng hợp**; khóa trùng là tín hiệu phải điều tra. `pivot_table()`/`values_fn` chỉ được dùng tổng hợp khi đã xác minh phép toán hợp lệ.
- **NA không tự động là 0**. Chuyển dạng phải giữ được ý nghĩa thiếu dữ liệu, kiểu số, nhãn và phạm vi kỳ đo.
- Đối với tỷ lệ, hãy gộp **tử số và mẫu số**, không cộng hoặc trung bình tỷ lệ thiếu căn cứ.
- Một phép chuyển dạng tốt phải **đối soát được theo khóa và chỉ số**, hỗ trợ phân tích cùng quyết định kinh doanh mà không tạo mất mát hay nhân bản quan sát.

