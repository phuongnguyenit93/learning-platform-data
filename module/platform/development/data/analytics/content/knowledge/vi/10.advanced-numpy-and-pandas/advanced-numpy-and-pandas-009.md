# Kiểm soát nhóm có khóa thiếu và danh mục chưa xuất hiện khi dùng groupby

> **Chương:** NumPy và pandas nâng cao  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Hai kiểu “không thấy nhóm” có ý nghĩa hoàn toàn khác nhau

Một nhà phân tích nhận dữ liệu đơn thuê rồi chạy:

~~~python
df.groupby("channel").size()
~~~

Bảng kết quả hiển thị các kênh **organic**, **paid**, **partner**. Người đọc có thể tưởng rằng cả hệ thống chỉ có ba kênh, không có đơn thiếu kênh và cũng không tồn tại các kênh khác. Cả ba kết luận ấy đều chưa chắc đúng.

Có ít nhất hai trường hợp cần kiểm soát riêng:

1. **Nhóm có khóa thiếu (missing group key):** một hoặc nhiều dòng có giá trị khóa nhóm là **None**, **np.nan** hoặc **pd.NA**. Trong nhiều trường hợp, **DataFrame.groupby** mặc định sử dụng **dropna=True**, nên các dòng đó bị loại khỏi kết quả nhóm dù vẫn tồn tại trong dữ liệu.
2. **Danh mục hợp lệ nhưng chưa xuất hiện (unobserved category):** hệ thống có danh mục kênh **affiliate**, nhưng kỳ này **không có đơn nào** mang mã affiliate. Nếu dữ liệu chỉ là chuỗi thông thường, **groupby** không tự biết affiliate phải xuất hiện với giá trị 0. Nếu khóa có kiểu **Categorical**, cách hiển thị danh mục chưa có quan sát lại phụ thuộc tham số **observed**.

Hai trường hợp này **không giống nhau**:

- **Khóa thiếu:** có bản ghi thật nhưng chưa xác định được nhóm.
- **Danh mục chưa xuất hiện:** có nhóm hợp lệ trong từ điển phân loại, nhưng không có bản ghi thuộc nhóm ấy trong tập dữ liệu đang xem.
- **Mã lạ chưa được ánh xạ:** có giá trị nguồn nhưng chưa có định nghĩa nhóm chuẩn. Đây là **vấn đề thứ ba**, không nên trộn với khóa thiếu hoặc số lượng bằng 0.

Nếu không phân biệt, báo cáo theo kênh có thể **không cộng lại bằng tổng đơn**, biểu đồ bỏ mất nhóm mới, hoặc tỷ lệ được tính trên mẫu số sai.

**Kết quả học tập:** Người học biết dùng **dropna**, **observed**, **CategoricalDtype**, **reindex**, **MultiIndex.from_product**, các hàm **size/count/nunique**, và kiểm tra đối soát để tạo bảng nhóm đầy đủ, giải thích rõ sự khác biệt giữa **0**, **khóa NA** và **không đủ dữ liệu**.

## 2. Chốt câu hỏi kinh doanh và độ hạt dữ liệu

Giả sử đội vận hành một nền tảng cho thuê muốn xem:

> Trong các đơn thuê thực của tháng 6/2026, có bao nhiêu đơn theo **kênh thu hút** và **vùng vận hành**? Có bao nhiêu đơn đạt trạng thái hợp lệ, đơn hủy? Dashboard phải hiện đầy đủ danh mục kênh/vùng đã phê duyệt, kể cả khi chưa có đơn; đồng thời không được làm biến mất những đơn **thiếu khóa phân nhóm**.

**Tất cả dữ kiện sau là giả định phục vụ học tập**, không lấy từ sản phẩm thực tế.

Quy ước đo:

| Thành phần | Quy ước |
| --- | --- |
| **Grain** | Một dòng trên mỗi **order_id**, không đếm lặp đơn |
| **Phạm vi** | Đơn được tạo trong tháng 6/2026 theo giờ Việt Nam, đã được trích xuất nhất quán; bộ mẫu đã giới hạn đúng tháng |
| **Loại đơn thử nghiệm** | Chỉ đưa các dòng **is_test=False** đã xác minh vào KPI |
| **Đơn hợp lệ** | Trạng thái **COMPLETED** hoặc **CONFIRMED**, theo quy ước minh họa |
| **Đơn hủy** | Trạng thái **CANCELLED** |
| **Đơn chờ** | Trạng thái **PENDING** |
| **Kênh đã được duyệt** | organic, paid, partner, affiliate |
| **Vùng đã được duyệt** | north, south, central |
| **Khóa phân nhóm bị thiếu** | Giữ dưới nhãn kỹ thuật riêng **MISSING_KEY** |
| **Giá trị tiền** | amount_vnd, đơn vị VND; giá trị thiếu **không mặc nhiên bằng 0** |
| **Thời điểm và phiên bản** | Một snapshot của nguồn, định nghĩa trạng thái và từ điển danh mục nhất quán |

Trong bộ mẫu, kênh **affiliate** và vùng **central** là những nhóm **được định nghĩa sẵn** nhưng không có đơn. Nhãn **MISSING_KEY** không phải kênh kinh doanh thứ năm: nó đại diện cho **bản ghi chưa biết phải gán vào nhóm nào**.

Một nguyên tắc xuyên suốt: **“Danh mục có 0 đơn” không đồng nghĩa “không có nhu cầu”**. Đó chỉ là **0 bản ghi trong phạm vi và bản trích xuất đã định nghĩa**; hệ thống có thể chưa mở kênh, tracking bị lỗi hoặc dữ liệu chưa đồng bộ.

## 3. Bộ dữ liệu giả định và kết quả cần bảo toàn

### 3.1. Các đơn đầu vào

Tập nguồn có **13 đơn** được giả định đều tạo trong tháng 6. Dòng R110 là đơn thử nghiệm và sẽ bị loại. Ký hiệu **—** có nghĩa dữ liệu đang thiếu, không phải chuỗi ký tự “—”.

| order_id | channel | region | status | is_test | amount_vnd |
| --- | --- | --- | --- | --- | ---: |
| R101 | organic | north | COMPLETED | False | 500.000 |
| R102 | paid | south | COMPLETED | False | 800.000 |
| R103 | organic | south | CANCELLED | False | 300.000 |
| R104 | paid | north | CONFIRMED | False | 600.000 |
| R105 | partner | north | COMPLETED | False | 700.000 |
| R106 | **—** | south | COMPLETED | False | 450.000 |
| R107 | organic | **—** | COMPLETED | False | 550.000 |
| R108 | paid | south | CANCELLED | False | 200.000 |
| R109 | partner | south | PENDING | False | 250.000 |
| R110 | organic | north | COMPLETED | **True** | 900.000 |
| R111 | paid | north | COMPLETED | False | **—** |
| R112 | **—** | **—** | CANCELLED | False | 100.000 |
| R113 | organic | south | CONFIRMED | False | 650.000 |

Sau khi loại R110, còn **12 đơn**:

- Kênh organic: **4** đơn; paid: **4**; partner: **2**; thiếu channel: **2** (R106 và R112).
- Vùng north: **4** đơn; south: **6**; thiếu region: **2** (R107 và R112).
- Có **3 đơn thiếu ít nhất một khóa**: R106, R107, R112. R112 thiếu **cả hai** khóa; không được cộng \(2+2=4\) rồi kết luận có bốn đơn lỗi.
- Trạng thái: **6 COMPLETED**, **2 CONFIRMED**, **3 CANCELLED**, **1 PENDING**.
- Số đơn hợp lệ: \(6+2=\boxed{8}\); đơn hủy: **3**; đơn chờ: **1**.
- Trong **8 đơn hợp lệ**, có **1 đơn thiếu amount_vnd** (R111). Tổng tiền **đã được ghi nhận** ở bảy đơn hợp lệ còn lại là **4.250.000 VND**; chưa thể gọi đây là tổng giá trị đầy đủ của cả tám đơn.

Kiểm tra bất biến về số đơn:

\[
12=4+4+2+2=4+6+2=8+3+1.
\]

Các phép cộng tương ứng với **phân nhóm kênh**, **phân nhóm vùng**, và **phân loại trạng thái**; mỗi phép cộng chỉ hợp lệ vì các nhóm cùng một chiều **loại trừ nhau**.

### 3.2. Tạo DataFrame bằng pandas

Chạy các đoạn code trong bài **theo thứ tự**. Ví dụ dùng pandas và kiểu nullable có sẵn; không cần kết nối cơ sở dữ liệu hoặc tập tin ngoài.

~~~python
import pandas as pd
from pandas.api.types import CategoricalDtype

records = [
    ("R101", "organic", "north", "COMPLETED", False, 500_000),
    ("R102", "paid", "south", "COMPLETED", False, 800_000),
    ("R103", "organic", "south", "CANCELLED", False, 300_000),
    ("R104", "paid", "north", "CONFIRMED", False, 600_000),
    ("R105", "partner", "north", "COMPLETED", False, 700_000),
    ("R106", None, "south", "COMPLETED", False, 450_000),
    ("R107", "organic", None, "COMPLETED", False, 550_000),
    ("R108", "paid", "south", "CANCELLED", False, 200_000),
    ("R109", "partner", "south", "PENDING", False, 250_000),
    ("R110", "organic", "north", "COMPLETED", True, 900_000),
    ("R111", "paid", "north", "COMPLETED", False, None),
    ("R112", None, None, "CANCELLED", False, 100_000),
    ("R113", "organic", "south", "CONFIRMED", False, 650_000),
]

cols = [
    "order_id", "channel", "region", "status",
    "is_test", "amount_vnd"
]
df = pd.DataFrame(records, columns=cols)

df["channel"] = df["channel"].astype("string")
df["region"] = df["region"].astype("string")
df["status"] = df["status"].astype("string")
df["is_test"] = df["is_test"].astype("boolean")
df["amount_vnd"] = pd.array(df["amount_vnd"], dtype="Int64")

assert len(df) == 13
assert df["order_id"].notna().all()
assert df["order_id"].is_unique

# Cờ test ở bộ mẫu không có NA; dùng fillna(False) cho mặt nạ.
# Dòng is_test chưa biết không được tự xem là đơn thật.
non_test = df["is_test"].eq(False).fillna(False)
scoped = df.loc[non_test].copy()

assert len(scoped) == 12
assert "R110" not in scoped["order_id"].tolist()

scoped["is_valid"] = scoped["status"].isin(
    ["COMPLETED", "CONFIRMED"]
)
scoped["is_cancelled"] = scoped["status"].eq(
    "CANCELLED"
).fillna(False)
scoped["is_pending"] = scoped["status"].eq(
    "PENDING"
).fillna(False)

assert int(scoped["is_valid"].sum()) == 8
assert int(scoped["is_cancelled"].sum()) == 3
assert int(scoped["is_pending"].sum()) == 1
~~~

**Không dùng dữ liệu tổng hợp đã mất khóa để kiểm tra chất lượng khóa.** Việc đếm thiếu channel/region phải thực hiện trên **scoped** hoặc bảng nguồn còn giữ dòng gốc, trước khi chọn cách nhóm.

Trong hệ thống thật, cũng cần kiểm tra rằng **một dòng thực sự tương ứng một order_id**. Nếu JOIN với bảng sản phẩm khiến một đơn có nhiều dòng, **groupby().size()** sẽ đếm dòng chứ không còn đếm đơn duy nhất; khi đó cần khôi phục grain hoặc dùng cách đếm distinct có kiểm soát.

## 4. dropna: tại sao tổng số dòng biến mất khi groupby?

### 4.1. Hành vi mặc định dễ gây hiểu nhầm

~~~python
naive = scoped.groupby("channel").size()
print(naive)
print("Tổng theo nhóm:", int(naive.sum()))
~~~

Với nhóm khóa kiểu **string** và hành vi groupby mặc định **dropna=True**, kết quả là:

| channel | Số đơn |
| --- | ---: |
| organic | 4 |
| paid | 4 |
| partner | 2 |
| **Tổng hiển thị** | **10** |

Nhưng **scoped có 12 đơn**. Hai đơn R106 và R112 có channel thiếu bị bỏ khỏi kết quả nhóm.

Đây không phải lỗi của hàm SUM; các bản ghi ấy **không có khóa để gán vào nhóm được hiển thị**, nên tổng theo nhóm nhỏ hơn tổng dữ liệu.

### 4.2. Giữ cả nhóm có khóa NA bằng dropna=False

~~~python
by_channel_with_na = (
    scoped.groupby("channel", dropna=False)
    .size()
    .rename("orders")
)

print(by_channel_with_na)
assert int(by_channel_with_na.sum()) == 12
~~~

Kết quả có thêm nhóm khóa **<NA>** với **2 đơn**:

| channel | Số đơn |
| --- | ---: |
| organic | 4 |
| paid | 4 |
| partner | 2 |
| **<NA>** | **2** |
| **Tổng** | **12** |

Với **dropna=False**, pandas giữ các dòng có khóa nhóm thiếu thành nhóm NA theo quy tắc của phiên bản đang dùng.

Cần phân biệt hai việc:

- **Giữ nhóm NA trong kết quả** giúp tránh mất bản ghi về mặt thống kê.
- **Xác định channel thật của bản ghi** là vấn đề truy vết/đồng bộ nguồn. groupby không giải quyết được danh tính kênh bị thiếu.

Không tự sửa dữ liệu gốc bằng cách thay channel thiếu thành organic hoặc paid chỉ để các tỷ lệ trông “đẹp” hơn.

### 4.3. value_counts cũng có chính sách đối với NA

~~~python
print(scoped["channel"].value_counts(dropna=False))
~~~

**Series.value_counts(dropna=False)** giúp xem tần suất mã và NA trước khi tổng hợp. Nó hữu ích để kiểm tra danh mục bất thường, nhưng khi cần **nhiều khóa**, **nhiều chỉ số** và định nghĩa nghiệp vụ phức tạp thì **groupby** cùng một lớp chuẩn hóa vẫn phù hợp hơn.

## 5. Thiếu khóa ở nhiều chiều: không cộng tỷ lệ thiếu máy móc

Đơn R112 thiếu cả channel và region. Nếu đếm số dòng có ít nhất một lỗi khóa, phải dùng **phép hợp**, không cộng hai số lượng riêng lẻ:

~~~python
missing_channel = scoped["channel"].isna()
missing_region = scoped["region"].isna()

missing_any = missing_channel | missing_region
missing_both = missing_channel & missing_region

assert int(missing_channel.sum()) == 2
assert int(missing_region.sum()) == 2
assert int(missing_any.sum()) == 3
assert int(missing_both.sum()) == 1

print(
    scoped.loc[
        missing_any, ["order_id", "channel", "region"]
    ]
)
~~~

Kết quả cần có **R106, R107, R112**.

Công thức tập hợp:

\[
|A\cup B|=|A|+|B|-|A\cap B|
=2+2-1=\boxed{3}.
\]

Nếu mẫu số là **12 đơn phi test**:

- Tỷ lệ thiếu channel: \(2/12\approx16{,}67\%\).
- Tỷ lệ thiếu region: \(2/12\approx16{,}67\%\).
- Tỷ lệ thiếu **ít nhất một khóa**: \(3/12=25\%\).

Không báo 33,33% bằng cách cộng hai tỷ lệ thiếu; thao tác đó **đếm hai lần** đơn R112.

### Các phép groupby nhiều khóa

~~~python
# Giữ kết hợp có khóa NA của từng chiều.
two_keys_with_na = (
    scoped.groupby(
        ["channel", "region"], dropna=False
    ).size()
)

print(two_keys_with_na)
assert int(two_keys_with_na.sum()) == 12
~~~

Ở đây, một đơn có channel thiếu và region south vẫn phải xuất hiện tại **(NA, south)**; đơn thiếu cả hai khóa thuộc **(NA, NA)**. Không được chỉ giữ các dòng mà **tất cả chiều đều có giá trị**, vì bảng báo cáo khi ấy không còn phản ánh toàn bộ quần thể.

Tuy nhiên, nếu muốn dashboard luôn có đầy đủ **cả danh mục chưa phát sinh**, chỉ **dropna=False** vẫn chưa đủ. Đó là nhiệm vụ của kiểu **Categorical** và/hoặc **reindex**.

## 6. observed: danh mục có định nghĩa nhưng chưa có dòng

### 6.1. Một cột string chỉ biết các giá trị đã xuất hiện

Nếu channel đang là chuỗi và không có bản ghi affiliate, nhóm affiliate **không thể tự hiện lên** từ dữ liệu:

~~~python
scoped.groupby("channel", dropna=False).size()
~~~

Kết quả không chứa affiliate; không thể từ đó suy ra rằng affiliate là mã không hợp lệ hay doanh nghiệp không có kênh ấy.

Muốn hiển thị danh mục ổn định, cần một **từ điển các mức hợp lệ** độc lập với dữ liệu tháng đang xem.

### 6.2. CategoricalDtype lưu tập danh mục đã phê duyệt

Ta định nghĩa năm mức hiển thị của channel và bốn mức của region. **MISSING_KEY** là nhãn kỹ thuật dành riêng cho dòng thiếu, **không phải mã nguồn**:

~~~python
channel_levels = [
    "organic", "paid", "partner", "affiliate", "MISSING_KEY"
]
region_levels = [
    "north", "south", "central", "MISSING_KEY"
]

channel_dtype = CategoricalDtype(
    categories=channel_levels, ordered=True
)
region_dtype = CategoricalDtype(
    categories=region_levels, ordered=True
)
~~~

Vì affiliate và central được định nghĩa trong **categories**, pandas biết rằng đây là danh mục hợp lệ ngay cả khi tháng 6 chưa có dòng nào thuộc chúng.

**Cảnh báo quan trọng:** ép một mã chuỗi **không có trong categories** sang kiểu Categorical có thể làm nó trở thành **giá trị thiếu**. Nếu ngay sau đó gộp toàn bộ NA thành MISSING_KEY, bạn có thể vô tình trộn **mã nguồn mới chưa được ánh xạ** với **khóa thực sự trống**. Phải kiểm tra mã lạ trước khi ép kiểu.

### 6.3. Phân biệt observed=True và observed=False

Khi groupby sử dụng khóa **Categorical**, hai cách nhìn khác nhau:

- **observed=True:** chỉ trả những **mức/nhóm thực sự xuất hiện** trong dòng dữ liệu.
- **observed=False:** với nhóm Categorical, có thể bao gồm **các mức chưa xuất hiện**; đối với nhiều khóa phân loại, số nhóm có thể tăng mạnh do các tổ hợp danh mục chưa quan sát.

**Giá trị mặc định của observed đã thay đổi giữa các phiên bản pandas**, vì vậy đối với báo cáo cần tái lập, hãy **ghi rõ observed=True hoặc observed=False**, thay vì dựa vào mặc định của môi trường chạy.

Trong bài, ta chủ động dùng **observed=True** để tính trên tổ hợp thực sự xuất hiện rồi **reindex** trên danh mục đầy đủ để kiểm soát đầu ra và cách điền nhóm 0.

## 7. Chuẩn hóa khóa có thiếu mà không nuốt mất mã lạ

Cách an toàn hơn là **kiểm tra các mã thật** trước khi chuẩn hóa:

~~~python
allowed_channels = {
    "organic", "paid", "partner", "affiliate"
}
allowed_regions = {
    "north", "south", "central"
}

raw_channels = set(scoped["channel"].dropna().tolist())
raw_regions = set(scoped["region"].dropna().tolist())

unexpected_channels = raw_channels - allowed_channels
unexpected_regions = raw_regions - allowed_regions

if unexpected_channels or unexpected_regions:
    raise ValueError(
        "Mã nguồn chưa được ánh xạ: "
        f"channel={sorted(unexpected_channels)}, "
        f"region={sorted(unexpected_regions)}"
    )

# Tránh đụng với một giá trị raw thật có tên giống nhãn kỹ thuật.
assert "MISSING_KEY" not in raw_channels
assert "MISSING_KEY" not in raw_regions

# Tạo cột nhóm, giữ nguyên các cột raw channel/region.
scoped["channel_key"] = (
    scoped["channel"]
    .fillna("MISSING_KEY")
    .astype(channel_dtype)
)
scoped["region_key"] = (
    scoped["region"]
    .fillna("MISSING_KEY")
    .astype(region_dtype)
)

assert scoped["channel_key"].isna().sum() == 0
assert scoped["region_key"].isna().sum() == 0
~~~

Sau bước này:

- **R106, R112:** channel_key = MISSING_KEY.
- **R107, R112:** region_key = MISSING_KEY.
- **affiliate** vẫn là danh mục hợp lệ nhưng **chưa có dòng**.
- **central** vẫn là danh mục hợp lệ nhưng **chưa có dòng**.
- Các cột **channel** và **region** gốc còn nguyên để đối soát lỗi khóa.

Nếu có raw code **referral** mới mà chưa được chủ sở hữu phê duyệt, kiểm tra **unexpected_channels** sẽ dừng pipeline minh họa. Trong sản phẩm thật, có thể dùng một danh mục **UNMAPPED_CODE** được quản trị, song phải tách nó khỏi **MISSING_KEY**:

| Trường hợp | Bằng chứng ở nguồn | Nhãn báo cáo tạm thời |
| --- | --- | --- |
| Khóa không có giá trị | NULL/NA thật | MISSING_KEY |
| Có mã lạ | Ví dụ referral | UNMAPPED_CODE hoặc chặn, theo data contract |
| Mã hợp lệ nhưng kỳ này không có đơn | affiliate | 0 đơn khi hiện đủ danh mục |
| Không biết kỳ dữ liệu đã đủ chưa | Watermark/ETL chưa hoàn chỉnh | NOT_READY/INCOMPLETE; **không tự điền 0** |

Nhãn kỹ thuật phải được giữ riêng khỏi danh mục kinh doanh khi diễn giải tỷ lệ, so sánh phân khúc hay ra quyết định.

## 8. groupby một khóa: đối soát giữa nhóm thực có và danh mục đầy đủ

### 8.1. Chỉ lấy các nhóm có dòng

~~~python
observed_counts = (
    scoped.groupby(
        "channel_key", observed=True, dropna=False
    )
    .size()
    .rename("orders")
)

print(observed_counts)
assert len(observed_counts) == 4
assert int(observed_counts.sum()) == 12
~~~

Có **4 nhóm có dòng thực**: organic, paid, partner và MISSING_KEY. Không có affiliate.

### 8.2. Hiển thị cả nhóm chưa có đơn

Vì channel_key đã có **CategoricalDtype**, có thể viết:

~~~python
all_category_counts = (
    scoped.groupby(
        "channel_key", observed=False, dropna=False
    )
    .size()
    .rename("orders")
)

assert int(all_category_counts.loc["affiliate"]) == 0
assert int(all_category_counts.sum()) == 12
~~~

Tuy nhiên, để tránh phụ thuộc vào chi tiết hiển thị theo phiên bản và kiểm soát thứ tự, có thể đặt **observed=True** rồi **reindex** trên danh mục đã duyệt:

~~~python
display_counts = observed_counts.reindex(
    channel_levels, fill_value=0
)

assert display_counts.index.tolist() == channel_levels
assert int(display_counts.loc["affiliate"]) == 0
assert int(display_counts.loc["MISSING_KEY"]) == 2
assert int(display_counts.sum()) == 12

print(display_counts)
~~~

| channel_key | orders |
| --- | ---: |
| organic | 4 |
| paid | 4 |
| partner | 2 |
| affiliate | **0** |
| MISSING_KEY | **2** |
| **Tổng** | **12** |

**Thao tác reindex không làm xuất hiện giao dịch mới.** Nó chỉ thêm **hàng đại diện cho danh mục đã định nghĩa**, với quy tắc điền 0 cho **số lượng bản ghi**.

Nếu thiếu dữ liệu do pipeline lỗi, việc reindex điền 0 có thể gây ngộ nhận. Trước khi xuất bản, cần xác nhận kỳ báo cáo **đã đủ dữ liệu**; trong trường hợp chưa đủ, đánh dấu **INCOMPLETE** thay vì mặc định coi tất cả nhóm không thấy là 0 thật.

## 9. groupby nhiều khóa: tạo đủ mọi tổ hợp bằng MultiIndex

Một dashboard có thể yêu cầu bảng **kênh × vùng** luôn có đủ hàng/cột, ngay cả khi không có đơn ở vùng central hoặc kênh affiliate.

### 9.1. Tổ hợp thực sự xuất hiện

~~~python
actual_combinations = (
    scoped.groupby(
        ["channel_key", "region_key"],
        observed=True,
        dropna=False,
    )
    .size()
    .rename("orders")
)

print(actual_combinations)
assert len(actual_combinations) == 9
assert int(actual_combinations.sum()) == 12
~~~

Có **9 tổ hợp đã quan sát**. Đây không phải toàn bộ khả năng theo từ điển nhóm.

### 9.2. Danh mục đầy đủ có 5 × 4 = 20 tổ hợp

~~~python
complete_index = pd.MultiIndex.from_product(
    [channel_levels, region_levels],
    names=["channel_key", "region_key"],
)

complete_counts = actual_combinations.reindex(
    complete_index, fill_value=0
)

assert len(complete_counts) == 20
assert int(complete_counts.sum()) == 12

matrix = (
    complete_counts
    .unstack("region_key")
    .reindex(
        index=channel_levels,
        columns=region_levels,
    )
)

assert int(matrix.loc["organic", "north"]) == 1
assert int(matrix.loc["organic", "south"]) == 2
assert int(matrix.loc["MISSING_KEY", "MISSING_KEY"]) == 1
assert int(matrix.to_numpy().sum()) == 12
print(matrix)
~~~

**Ma trận kết quả mong đợi:**

| channel_key \ region_key | north | south | central | MISSING_KEY | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| organic | 1 | 2 | 0 | 1 | **4** |
| paid | 2 | 2 | 0 | 0 | **4** |
| partner | 1 | 1 | 0 | 0 | **2** |
| affiliate | 0 | 0 | 0 | 0 | **0** |
| MISSING_KEY | 0 | 1 | 0 | 1 | **2** |
| **Tổng** | **4** | **6** | **0** | **2** | **12** |

Nhóm **(MISSING_KEY, south)** có R106; nhóm **(organic, MISSING_KEY)** có R107; nhóm **(MISSING_KEY, MISSING_KEY)** có R112. Tất cả đều có mặt và chỉ đếm **một lần trong đúng tổ hợp**.

Số ô là \(5\times4=20\), nhưng chỉ **9 ô có số lượng dương**. Không được coi 11 ô còn lại là lỗi dữ liệu: nhiều ô biểu diễn các tổ hợp **hợp lệ nhưng chưa xảy ra**.

### 9.3. Vì sao không luôn đặt observed=False cho mọi groupby nhiều khóa?

Giả sử có 500 danh mục sản phẩm, 100 vùng và 24 tháng, một lưới đủ là:

\[
500\times100\times24=1.200.000\ \text{tổ hợp}.
\]

Nếu dữ liệu thực chỉ quan sát một phần nhỏ, xuất mọi tổ hợp làm tăng bộ nhớ và kích thước báo cáo. Khi cần báo cáo đầy đủ:

1. Nhóm **observed=True** để tính trên dữ liệu thật.
2. Chọn **các chiều và kỳ thực sự cần hiển thị**.
3. Tạo grid bằng **MultiIndex.from_product** hoặc bảng danh mục quản trị.
4. **reindex** theo grid ấy và điền 0 **chỉ cho chỉ số mà 0 mang nghĩa hợp lệ**.

Đừng tự mở rộng tích Descartes rất lớn khi dashboard chỉ cần các kênh và vùng hiện đang có quyền hoạt động trong kỳ.

## 10. Phân biệt size, count, nunique và tổng giá trị

Đối với nhóm khóa đúng, hàm tổng hợp vẫn có các định nghĩa khác nhau:

| Hàm | Đo gì? | Xử lý NA ở cột giá trị |
| --- | --- | --- |
| **groupby().size()** | Số **dòng** trong mỗi nhóm | Không loại dòng vì cột giá trị khác thiếu |
| **groupby()[col].count()** | Số giá trị **không NA** của col | Bỏ các giá trị thiếu ở col |
| **groupby()[col].nunique()** | Số giá trị khác nhau của col | Mặc định **dropna=True** cho col |
| **groupby()[col].sum()** | Tổng các giá trị không thiếu của col | Có thể trả 0 trên tập thiếu nếu dùng hành vi mặc định; cần xem **min_count** |
| **groupby()[col].mean()** | Trung bình các giá trị không NA | Mẫu số là các giá trị có mặt, không phải số dòng nếu có NA |

**Ví dụ quan trọng:** Trong nhóm paid có **4 đơn**, nhưng R111 thiếu amount_vnd. Vì vậy:

~~~python
paid = scoped.loc[scoped["channel"] == "paid"]

assert len(paid) == 4
assert int(paid["amount_vnd"].count()) == 3
assert int(paid["amount_vnd"].isna().sum()) == 1
~~~

Nếu lấy **COUNT(amount_vnd)** và gọi là “số đơn paid”, kết quả sẽ là **3** thay vì **4**.

### 10.1. Count distinct chỉ tương đương size khi grain đúng

~~~python
by_channel_quality = (
    scoped.groupby(
        "channel_key", observed=True, dropna=False
    )
    .agg(
        source_rows=("order_id", "size"),
        distinct_orders=("order_id", "nunique"),
        amount_present=("amount_vnd", "count"),
    )
)

assert (
    by_channel_quality["source_rows"]
    == by_channel_quality["distinct_orders"]
).all()
~~~

Đối với bộ mẫu, **source_rows = distinct_orders** do mỗi đơn đúng một dòng. Trong hệ thống thực có bảng item hoặc event lịch sử, hai chỉ số có thể khác; phải xác định nguyên nhân trước khi dùng phép SUM/COUNT để báo cáo số đơn.

### 10.2. Tổng tiền và lỗi “không có dữ liệu” thành 0

Trong 8 đơn hợp lệ, có **7 đơn ghi amount_vnd** và **1 đơn thiếu** (R111).

~~~python
eligible = scoped.loc[scoped["is_valid"]].copy()

assert len(eligible) == 8
assert int(eligible["amount_vnd"].count()) == 7
assert int(eligible["amount_vnd"].isna().sum()) == 1

recorded_value_vnd = eligible["amount_vnd"].sum(
    min_count=1
)
assert int(recorded_value_vnd) == 4_250_000

print("Giá trị đã ghi nhận:", recorded_value_vnd)
~~~

Con số **4.250.000 VND là tổng phần tiền đã biết**, không chứng minh giá trị đầy đủ của cả tám đơn. Nếu đặt thiếu tiền bằng 0 rồi gọi đây là “doanh thu thực tế”, báo cáo sẽ đánh đồng **không biết giá trị** với **giá trị bằng 0**.

Khi cần tổng theo nhóm, lưu **cả số giao dịch đủ điều kiện và số tiền chưa có**, ví dụ:

~~~python
value_by_channel = (
    eligible.groupby(
        "channel_key", observed=True, dropna=False
    )
    .agg(
        valid_orders=("order_id", "nunique"),
        amounts_present=("amount_vnd", "count"),
        amount_missing=("amount_vnd", lambda s: s.isna().sum()),
        recorded_value_vnd=(
            "amount_vnd",
            lambda s: s.sum(min_count=1),
        ),
    )
)

print(value_by_channel)
~~~

| channel_key | valid_orders | amounts_present | amount_missing | recorded_value_vnd |
| --- | ---: | ---: | ---: | ---: |
| organic | 3 | 3 | 0 | 1.700.000 |
| paid | 3 | 2 | **1** | 1.400.000 |
| partner | 1 | 1 | 0 | 700.000 |
| MISSING_KEY | 1 | 1 | 0 | 450.000 |
| **Tổng** | **8** | **7** | **1** | **4.250.000** |

Nhóm affiliate chưa có đơn hợp lệ nên **không xuất hiện** trong bảng tổng hợp trên; nếu muốn hiện affiliate trong biểu đồ, có thể **reindex** ở lớp trình bày. Khi đó, **số đơn bằng 0** là có nghĩa, nhưng **giá trị tổng** cần chọn quy tắc trình bày riêng: 0 nếu thật sự không có đơn và dữ liệu đã hoàn chỉnh; **NA/INCOMPLETE** nếu còn giao dịch đủ điều kiện nhưng chưa biết số tiền.

## 11. Tỷ lệ theo nhóm: nhóm 0 đơn không phải tỷ lệ 0%

Để tính tỷ lệ đơn hợp lệ trong từng kênh, trước tiên đếm số đơn và số hợp lệ:

~~~python
channel_counts = (
    scoped.groupby(
        "channel_key", observed=True, dropna=False
    )
    .agg(
        orders=("order_id", "nunique"),
        valid_orders=("is_valid", "sum"),
        cancelled_orders=("is_cancelled", "sum"),
        pending_orders=("is_pending", "sum"),
    )
    .reindex(channel_levels, fill_value=0)
)

channel_counts["valid_rate"] = (
    channel_counts["valid_orders"]
    .div(
        channel_counts["orders"].where(
            channel_counts["orders"].ne(0)
        )
    )
)

assert int(channel_counts["orders"].sum()) == 12
assert int(channel_counts["valid_orders"].sum()) == 8
assert int(channel_counts["cancelled_orders"].sum()) == 3
assert int(channel_counts["pending_orders"].sum()) == 1
assert pd.isna(channel_counts.loc["affiliate", "valid_rate"])
~~~

Bảng mong đợi:

| channel_key | orders | valid_orders | cancelled_orders | pending_orders | valid_rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| organic | 4 | 3 | 1 | 0 | 75% |
| paid | 4 | 3 | 1 | 0 | 75% |
| partner | 2 | 1 | 0 | 1 | 50% |
| affiliate | **0** | 0 | 0 | 0 | **Không xác định (0/0)** |
| MISSING_KEY | 2 | 1 | 1 | 0 | 50% |
| **Tổng** | **12** | **8** | **3** | **1** | **66,67%** |

**Tỷ lệ tổng** là \(8/12=66{,}67\%\), **không** phải trung bình cộng các tỷ lệ 75%, 75%, 50% và 50%. Khi tổng hợp tỷ lệ, phải dùng **tổng tử số/tổng mẫu số** phù hợp.

Đối với affiliate, **0 đơn trong mẫu số** làm tỷ lệ 0/0 **không xác định**. Gán tỷ lệ 0% sẽ gây hiểu lầm: 0% nghĩa là có mẫu số quan sát và không có đơn hợp lệ, còn **NA** có nghĩa là không có dữ liệu để ước lượng tỷ lệ.

### 11.1. Mẫu số thay đổi khi bỏ nhóm khóa thiếu

Nếu không giữ nhóm MISSING_KEY, tổng đơn theo các kênh có mã sẽ là **10**, không còn **12**. Khi đó:

- Tỷ trọng organic trên **tất cả đơn** là \(4/12=33{,}33\%\).
- Tỷ trọng organic trên **các đơn có channel xác định** là \(4/10=40\%\).

**Cả hai tỷ lệ đều có thể đúng**, nhưng trả lời **hai câu hỏi khác nhau**. Nếu dashboard không ghi mẫu số, người đọc có thể tưởng 40% là tỷ trọng organic trong toàn bộ nền tảng.

Đặc biệt, đơn có channel thiếu vẫn có trạng thái, số tiền và khả năng hoàn tất; việc loại các đơn ấy không ngẫu nhiên có thể tạo **thiên lệch phân tích phân khúc**. Cần theo dõi tính đầy đủ của khóa trước khi so sánh hiệu quả kênh.

## 12. Một số thao tác pandas tương tự nhưng không thay thế được nhau

### 12.1. value_counts(dropna=False)

~~~python
scoped["channel"].value_counts(dropna=False)
~~~

Dùng để khám phá nhanh phân phối mã, gồm NA. Nhưng nó **không tạo sẵn affiliate** nếu affiliate chưa xuất hiện trong dữ liệu string. Muốn thêm danh mục cố định, cần **CategoricalDtype hoặc reindex**.

### 12.2. pd.crosstab và pivot_table

**pd.crosstab** thuận tiện để lập bảng hai chiều:

~~~python
quick = pd.crosstab(
    scoped["channel_key"],
    scoped["region_key"],
    dropna=False,
)

print(quick)
~~~

Khi các khóa có kiểu Categorical, cách thể hiện những mức chưa xuất hiện có thể bị ảnh hưởng bởi tham số **dropna**, kiểu dữ liệu và phiên bản pandas. Với báo cáo cần bảo đảm **chính xác tất cả tổ hợp và thứ tự**, cách nhóm quan sát rồi **reindex bằng MultiIndex.from_product** ở mục 9 minh bạch hơn.

**pivot_table** cũng có các tham số như **observed**, **dropna**, **fill_value**, **aggfunc**; không nên mặc định nó dùng cùng chính sách NA với groupby ở mọi phiên bản. Hãy kiểm tra số dòng/tổng sau khi tạo pivot và đặt rõ các tham số liên quan.

### 12.3. groupby(..., as_index=False)

~~~python
flat_table = (
    scoped.groupby(
        "channel_key", observed=True, dropna=False,
        as_index=False,
    )
    .agg(orders=("order_id", "nunique"))
)
~~~

**as_index=False** chủ yếu quyết định **hình dạng kết quả** (khóa nhóm trở thành cột thay vì index), **không** tự giữ NA hoặc thêm danh mục chưa quan sát. Muốn kiểm soát hai hành vi ấy vẫn phải xét **dropna/observed** và chuẩn hóa danh mục.

### 12.4. nunique(dropna=...) trên cột giá trị

~~~python
print(scoped["channel"].nunique(dropna=True))
print(scoped["channel"].nunique(dropna=False))
~~~

Trong bộ mẫu:

- **dropna=True:** có **3** mã kênh **đã xuất hiện và không NA**.
- **dropna=False:** có **4** “giá trị” khi xem NA như một loại giá trị đặc biệt.
- Nhưng từ điển kinh doanh có **4 mã kênh hợp lệ**, trong đó affiliate chưa xuất hiện.

Ba con số **3**, **4** và **4** đến từ **ba khái niệm khác nhau**; chúng trùng một phần về số học nhưng không thể hoán đổi ý nghĩa.

## 13. Kiểm soát mã mới, thay đổi danh mục và phiên bản mapping

Một mã như **referral** có thể xuất hiện ở dữ liệu tháng sau dù từ điển hiện tại chỉ có organic, paid, partner, affiliate. Nếu chạy:

~~~python
# Nguy cơ khi dùng tùy tiện:
# scoped["channel"].astype(channel_dtype)
~~~

giá trị referral không thuộc categories có thể thành NA. Nếu lại gán tất cả NA thành MISSING_KEY, bảng báo cáo sẽ **che mất sự xuất hiện của mã mới**.

### Chiến lược an toàn

1. **Lưu raw code** nguyên vẹn và mã nguồn phát sinh.
2. **Đọc từ điển danh mục có phiên bản**, gồm ngày hiệu lực và người phụ trách.
3. **Phân loại rõ**: mã đã duyệt, **raw NULL**, mã lạ/chưa được phê duyệt và danh mục hợp lệ chưa xuất hiện.
4. **Báo số dòng mỗi nhóm** và ảnh hưởng đến KPI; không mặc nhiên loại bản ghi chưa map khỏi tổng.
5. **Quy định ngưỡng lỗi**: với KPI nhạy cảm, một mã chưa xác minh có thể khiến báo cáo phải tạm dừng; với dashboard vận hành, có thể hiển thị nhóm UNMAPPED_CODE rõ ràng theo chính sách.
6. **Chỉ công bố tỷ lệ/tổng theo kênh khi mapping được kiểm tra** hoặc nêu phần dữ liệu chưa phân nhóm đầy đủ.

Một bảng từ điển có thể gồm:

~~~text
source_system
code_set_version
raw_code
canonical_code
valid_from
valid_to_exclusive
approval_status
approved_by
~~~

Danh mục có thể **đổi tên**, **gộp**, **tách** hoặc **tái sử dụng mã** theo thời gian. Nếu chỉ dùng CategoricalDtype cứng trong một notebook mà không truy vết phiên bản, báo cáo lịch sử có thể thay đổi khi từ điển được cập nhật. Cần lưu **code_set_version**, thời điểm hiệu lực và quy tắc xây nhóm.

### Số 0, NA và UNMAPPED_CODE trong quyết định kinh doanh

| Hiển thị | Ý nghĩa có thể chấp nhận | Không được kết luận |
| --- | --- | --- |
| affiliate: **0 đơn** | Mã được duyệt, không có bản ghi trong kỳ/snapshot đủ dữ liệu | “Kênh này không bao giờ có nhu cầu” |
| MISSING_KEY: **2 đơn** | Có hai đơn nhưng không biết channel | “Đây là hai đơn thuộc kênh mới” |
| UNMAPPED_CODE: **n đơn** | Có raw code nhưng chưa có mapping được duyệt | “Tự động gộp vào paid” |
| Giá trị tiền: **NA** | Không đủ dữ liệu để xác định giá trị | “Giá trị tiền bằng 0” |
| Tỷ lệ affiliate: **NA** | Không có mẫu số hợp lệ | “Tỷ lệ hợp lệ 0%” |
| Kỳ báo cáo: **INCOMPLETE** | Pipeline/batch chưa bảo đảm đủ nguồn | “Không có dữ liệu nên điền mọi nhóm bằng 0” |

## 14. Quy trình kiểm thử và xuất bảng nhóm đáng tin cậy

Một pipeline phân tích có thể dùng chuỗi kiểm tra sau:

~~~mermaid
flowchart TD
    A["Chốt metric, grain và kỳ báo cáo"] --> B["Kiểm tra khóa nhóm và mã raw"]
    B --> C["Tách missing / unmapped / approved"]
    C --> D{"Mã và chất lượng đủ điều kiện?"}
    D -- "Chưa" --> E["Cách ly, cảnh báo hoặc chặn báo cáo"]
    D -- "Đủ" --> F["Gán CategoricalDtype có phiên bản"]
    F --> G["Groupby observed=True, giữ nhóm missing"]
    G --> H["Reindex theo danh mục hoặc grid đã duyệt"]
    H --> I["Kiểm tra tổng, mẫu số và NA/0"]
    I --> J["Công bố bảng, ghi mốc và giới hạn"]
~~~

**Các kiểm tra nên tự động hóa:**

~~~python
# Khối này dùng scoped, channel_counts và complete_counts
# đã được tạo ở các mục trước.
expected_orders = 12

# Tổng theo kênh, vùng, trạng thái phải quay về cùng quần thể.
assert len(scoped) == expected_orders
assert int(channel_counts["orders"].sum()) == expected_orders
assert int(complete_counts.sum()) == expected_orders
assert (
    int(scoped["is_valid"].sum())
    + int(scoped["is_cancelled"].sum())
    + int(scoped["is_pending"].sum())
) == expected_orders

# Không đánh mất dòng vì thiếu một hoặc hai khóa.
assert int(scoped["channel"].isna().sum()) == 2
assert int(scoped["region"].isna().sum()) == 2
assert int(
    (
        scoped["channel"].isna()
        | scoped["region"].isna()
    ).sum()
) == 3

# Có đủ danh mục nhưng không tự tạo đơn thật.
assert len(channel_counts) == 5
assert int(channel_counts.loc["affiliate", "orders"]) == 0
assert len(complete_counts) == 20

# Nhóm không có mẫu số không có tỷ lệ 0% giả.
assert pd.isna(channel_counts.loc["affiliate", "valid_rate"])

# Có một đơn hợp lệ thiếu tiền; tổng tiền chưa đủ.
assert int(
    scoped.loc[scoped["is_valid"], "amount_vnd"].isna().sum()
) == 1
~~~

Trong báo cáo sản xuất, nên thêm **kiểm tra trùng order_id**, version của mã danh mục, tổng theo vùng, số raw code chưa map, kiểm tra pipeline đủ chín và log bản ghi bị loại. Cũng cần kiểm tra kết quả trên **bộ dữ liệu biên** như: mọi channel đều NA, không có đơn, chỉ có affiliate, mã mới xuất hiện, có hàng trong danh mục nhưng không có dữ liệu tiền.

### Gợi ý tối ưu khi dữ liệu lớn

- Dùng **Categorical** cho các chiều có tập giá trị vừa phải, rõ định nghĩa; có thể giảm bộ nhớ và giúp nhóm hiệu quả trong nhiều trường hợp.
- Ưu tiên **groupby observed=True** khi số tổ hợp danh mục rất lớn, sau đó chỉ mở rộng những tổ hợp dashboard thực sự cần.
- Tránh gọi **MultiIndex.from_product** trên những danh mục có số mức rất lớn nếu không có giới hạn hợp lý; số tổ hợp tăng theo **tích** số chiều.
- Đừng bỏ bước kiểm tra **unexpected raw codes** chỉ để tối ưu tốc độ: một mã mới bị ép thành NA có thể gây sai quyết định.
- Ghi rõ phiên bản pandas và đặt **observed/dropna** tường minh để giảm rủi ro khi nâng cấp thư viện.

## 15. Bài tập thực hành và tự đối chiếu

### Đề bài

Dùng bộ dữ liệu và mã ở mục 3; giả sử các điều kiện nghiệp vụ không thay đổi.

1. Có bao nhiêu dòng nguồn và bao nhiêu đơn sau khi loại test?
2. Nếu chạy **scoped.groupby("channel").size()** với khóa string và dropna mặc định, tổng theo kênh là bao nhiêu? Vì sao không khớp tổng?
3. Cần thay đổi tham số nào để giữ cả nhóm khóa channel thiếu?
4. Có bao nhiêu đơn thiếu channel, thiếu region, thiếu **ít nhất một** khóa và thiếu **cả hai** khóa?
5. Danh mục channel **affiliate** không có đơn. Tại sao không thể dựa vào kết quả groupby chuỗi để kết luận affiliate là danh mục không hợp lệ?
6. Khác biệt giữa **observed=True** và **observed=False** khi groupby Categorical là gì?
7. Sau khi tạo **CategoricalDtype** và **reindex** như bài, bảng nhóm kênh có bao nhiêu hàng? Số đơn từng hàng?
8. Ma trận kênh × vùng có bao nhiêu tổ hợp đã được định nghĩa? Bao nhiêu tổ hợp thực sự quan sát?
9. Tại ô **(MISSING_KEY, MISSING_KEY)** có bao nhiêu đơn? Đơn nào?
10. Trong nhóm paid, **size()** và **count(amount_vnd)** khác nhau bao nhiêu? Vì sao?
11. Tổng giá trị tiền của các đơn hợp lệ đã có amount_vnd là bao nhiêu? Có thể gọi đây là tổng tiền hoàn chỉnh của mọi đơn hợp lệ không?
12. Tỷ lệ đơn hợp lệ của affiliate là **0% hay NA**? Vì sao?
13. Khi nguồn có thêm mã referral chưa được phê duyệt, điều gì nguy hiểm nếu ép mã thẳng sang Categorical rồi gộp NA thành MISSING_KEY?
14. Nếu dashboard báo organic chiếm **40%** thay vì **33,33%**, đó chắc chắn là một lỗi tính toán hay có thể là hai mẫu số khác nhau?

### Tự đối chiếu

1. **13** dòng nguồn, **12** đơn phi test; loại R110.
2. Tổng hiển thị **10**, thiếu R106 và R112 vì hai dòng có channel NA và groupby mặc định loại khóa NA.
3. Dùng **dropna=False**, hoặc tạo **nhãn nhóm missing được quản lý** mà không xóa bản ghi gốc.
4. Thiếu channel **2**, thiếu region **2**, thiếu ít nhất một **3**, thiếu cả hai **1** (R112).
5. Vì nhóm affiliate **chưa quan sát trong kỳ**, không phải mã nguồn sai. Cần từ điển danh mục để biết những mức hợp lệ dù chưa có bản ghi.
6. **observed=True** trả nhóm thực có; **observed=False** có thể thêm các mức Categorical chưa quan sát, nhất là khi nhóm nhiều chiều. Nên đặt tham số rõ ràng.
7. **5 hàng**: organic 4, paid 4, partner 2, affiliate 0, MISSING_KEY 2; tổng 12.
8. **20 tổ hợp** từ \(5\times4\) mức; **9 tổ hợp** thực sự có đơn.
9. **1 đơn** là R112.
10. **size = 4**, **count(amount_vnd) = 3**, do R111 thiếu tiền.
11. **4.250.000 VND** là tổng **giá trị đã ghi nhận của bảy đơn hợp lệ**; còn một đơn hợp lệ thiếu amount, nên chưa được gọi là tổng đủ.
12. **NA/không xác định** vì mẫu số 0; không thể tính 0/0 thành 0%.
13. referral có thể trở thành NA do không nằm trong tập categories; nếu gộp cùng MISSING_KEY sẽ **che giấu mã mới** và có thể làm sai chất lượng tracking/phân khúc.
14. Có thể cả hai đều đúng với **mẫu số khác nhau**: 4/10 trên các đơn có mã kênh đã biết là 40%; 4/12 trên mọi đơn phi test là 33,33%. Phải ghi rõ mẫu số và tỷ lệ thiếu khóa.

## 16. Checklist trước khi công bố groupby

~~~text
ĐỊNH NGHĨA
[ ] Đã chốt KPI, kỳ, snapshot và grain một dòng/đơn hoặc distinct đúng.
[ ] Có danh mục giá trị hợp lệ và phiên bản từ điển.
[ ] Phân biệt nhóm không có dữ liệu với nhóm dữ liệu không hoàn chỉnh.

KHÓA NHÓM
[ ] Kiểm tra NA riêng cho từng khóa và cho ít nhất một khóa thiếu.
[ ] Không tự loại dòng chỉ vì một trường phân khúc NA.
[ ] Không dùng nhãn MISSING_KEY trùng mã raw có thật.
[ ] Mã mới chưa được duyệt không bị ép thành NA rồi nuốt mất.
[ ] Có chính sách rõ cho MISSING_KEY và UNMAPPED_CODE.

GROUPBY
[ ] Đặt dropna minh bạch; kiểm tra tổng trước/sau khi nhóm.
[ ] Đặt observed tường minh cho khóa Categorical.
[ ] Nếu cần đủ danh mục, tạo categories hoặc reindex theo từ điển.
[ ] Khi cần đủ tổ hợp, giới hạn grid và dùng MultiIndex.from_product.
[ ] Không mở rộng lưới tổ hợp quá lớn chỉ để điền 0.

CHỈ SỐ VÀ ĐỐI SOÁT
[ ] Phân biệt size, count, nunique và sum(min_count=1).
[ ] Kiểm tra tiền/giá trị thiếu, không tự coi NA bằng 0.
[ ] Nhóm 0 đơn có tỷ lệ NA, không tạo tỷ lệ 0% giả.
[ ] Tổng theo kênh, vùng, trạng thái đối soát với tổng quần thể.
[ ] Tỷ lệ theo phân khúc có mẫu số được mô tả rõ.
[ ] Báo số dòng thiếu/mã lạ cùng ảnh hưởng tới chỉ số.
[ ] Có version pandas, mã nguồn, run_id và kết quả kiểm tra cần lưu.
~~~

**Ghi nhớ:** Trong pandas, **khóa nhóm bị thiếu** và **danh mục hợp lệ nhưng chưa có quan sát** là hai vấn đề độc lập. Dùng **dropna** để kiểm soát dòng có khóa NA; dùng **CategoricalDtype**, **observed** và **reindex** để kiểm soát các mức chưa xuất hiện. Luôn tách **MISSING_KEY** khỏi **UNMAPPED_CODE**, phân biệt **0** với **không đủ dữ liệu**, và đối soát số dòng, số đơn cùng mẫu số trước khi biến bảng groupby thành kết luận kinh doanh.
