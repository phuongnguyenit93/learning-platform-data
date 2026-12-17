# Đo ảnh hưởng của fillna, dropna và drop_duplicates tới tổng và phân phối

Trong **Data Analytics**, các bước làm sạch dữ liệu thường chỉ chiếm vài dòng pandas: điền giá trị thiếu bằng `fillna()`, bỏ dòng thiếu bằng `dropna()`, và loại dòng trùng bằng `drop_duplicates()`. Nhưng mỗi thao tác có thể **thay đổi quần thể được phân tích**, tổng số tiền, số đơn, giá trị trung bình, trung vị và hình dạng phân phối. Một báo cáo có thể trở nên “đẹp” hơn sau xử lý nhưng lại ít phản ánh thực tế kinh doanh hơn.

Giả sử người quản lý hỏi: **“Tổng giá trị đơn hàng và phân phối giá trị đơn trong tháng có thay đổi đáng kể không?”** Nếu một đơn lớn bị đồng bộ hai lần, tổng sẽ bị thổi phồng. Nếu hai đơn chưa có số tiền bị điền bằng **0**, trung bình có thể giảm mạnh dù không có giao dịch nào thực sự bằng 0. Nếu dùng `dropna()` để loại tất cả bản ghi thiếu, mẫu còn lại có thể lệch về một nhóm khách hoặc kênh nhất định.

Bài thuộc chương **NumPy và pandas nâng cao** này hướng dẫn **đo tác động trước–sau của từng phép xử lý**, không chỉ học cú pháp. Kết quả là một quy trình có thể tái lập, giúp người phân tích biết phép làm sạch đã thay đổi **điều gì, vì sao và có được phép dùng cho quyết định kinh doanh hay không**.

> **Dữ liệu học tập:** tất cả mã đơn, giá trị và kênh trong bài đều là **giả định**. Đơn vị tiền là **nghìn VND**. Các phương án điền giá trị thiếu chỉ minh họa độ nhạy của kết quả, **không phải ước lượng giá trị thực của hai đơn chưa có tiền**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ý nghĩa của **NULL/NaN**, **0 thật**, **bản sao kỹ thuật** và **giao dịch hợp lệ có giá trị bằng nhau**.
2. Giải thích phạm vi tác động của `fillna`, `dropna` và `drop_duplicates` đối với **số dòng, tổng, trung bình, trung vị, phân vị và tỷ trọng các nhóm giá trị**.
3. Xác định hạt dữ liệu (*grain*) và khóa phù hợp trước khi khử trùng; nhận diện trường hợp trùng khóa nhưng **mâu thuẫn nội dung**.
4. Viết mã pandas tự chứa để chạy các kịch bản xử lý riêng biệt và so sánh trên **cùng định nghĩa chỉ số**.
5. Kiểm tra tỷ lệ thiếu theo phân khúc, mức độ nhạy với giả định điền giá trị và nguy cơ thiên lệch chọn mẫu.
6. Đưa ra khuyến nghị sử dụng dữ liệu mà không coi dữ liệu đã được “làm sạch” là tự động chính xác.

## 2. Ba thao tác có ý nghĩa khác nhau

| Thao tác | Tác dụng kỹ thuật | Điều nó **không tự chứng minh** | Rủi ro phân tích |
| --- | --- | --- | --- |
| `fillna(value)` | Điền giá trị vào vị trí bị thiếu; mặc định trả đối tượng mới. | Giá trị được điền là giá trị giao dịch thật. | Thay tổng, trung bình, trung vị, tỷ lệ 0 và độ phân tán theo giả định. |
| `dropna(subset=[...])` | Loại những dòng thiếu ở cột được chỉ định. | Những dòng bị loại là không liên quan hoặc thiếu ngẫu nhiên. | Giảm mẫu số, mất đơn hàng và làm sai cơ cấu phân khúc. |
| `drop_duplicates(subset=[...])` | Giữ một bản ghi trong nhóm có giá trị khóa/bộ cột giống nhau. | Mọi bản ghi cùng khóa đều là bản sao có thể xóa. | Xóa nhầm phiên bản hợp lệ hoặc giữ sai bản khi có xung đột. |

**Cần đặt ba thao tác trong một hợp đồng đo lường.** Ví dụ, nếu một dòng là **một đơn ở một snapshot đã chốt**, `order_id` được kỳ vọng duy nhất. Nếu một dòng là **một sự kiện thanh toán**, nhiều sự kiện cùng `order_id` có thể hợp lệ và phải dùng `payment_id` hoặc `event_id`. Nếu bảng lưu lịch sử trạng thái, khóa có thể là `(order_id, version)`. Không nên khử trùng theo một khóa chỉ vì tên cột nghe có vẻ quen thuộc.

### 2.1. Khi nào giá trị 0 khác NaN?

- **0 hợp lệ:** đơn quà tặng đã được phê duyệt với giá trị thanh toán 0; đây là một giá trị quan sát được.
- **NaN do chưa đồng bộ:** bản ghi đơn có mặt nhưng giá trị thanh toán chưa được hệ thống nguồn xác nhận; **chưa biết là 0 hay một số khác**.
- **NaN do không áp dụng:** ví dụ trường phí hoàn tiền không có ý nghĩa cho giao dịch không hoàn tiền; có thể cần một chỉ số và cấu trúc dữ liệu khác, không phải điền chung mọi NaN.
- **Bản sao kỹ thuật:** cùng đơn, cùng trạng thái và cùng số tiền được tải hai lần qua API retry. Khử đúng bản sao này giúp tránh đếm đôi.

Vì vậy, một quy tắc “NaN → 0” hoặc “mọi dòng giống nhau → bỏ bớt” không an toàn khi chưa hiểu nguồn.

## 3. Tình huống xuyên suốt: một đơn lặp, hai đơn thiếu tiền

Giả sử bảng trích xuất từ API có **10 dòng thô**. Mỗi dòng được kỳ vọng đại diện cho **một đơn hàng ở cùng kỳ chốt**. Có một lần gửi lại cùng đơn `O06` nhưng `row_id` và `load_attempt` khác nhau. Hai đơn `O05`, `O08` chưa có giá trị tiền; `O03 = 0` là **đơn quà tặng được xác minh hợp lệ** và `O06 = 1.000` là **đơn giá trị cao có thật**.

| row_id | order_id | channel | amount_kvnd (nghìn VND) | load_attempt | Ghi chú |
| --- | --- | --- | ---: | ---: | --- |
| R01 | O01 | web | 100 | 1 | Đơn bình thường |
| R02 | O02 | web | 200 | 1 | Đơn bình thường |
| R03 | O03 | app | **0** | 1 | Quà tặng 0 VND, đã xác minh |
| R04 | O04 | app | 400 | 1 | Đơn bình thường |
| R05 | O05 | web | **NaN** | 1 | Chưa có số tiền |
| R06 | O06 | app | **1.000** | 1 | Đơn lớn hợp lệ |
| R07 | O06 | app | **1.000** | 2 | Bản gửi lặp của O06 |
| R08 | O07 | web | 300 | 1 | Đơn bình thường |
| R09 | O08 | app | **NaN** | 1 | Chưa có số tiền |
| R10 | O09 | web | 100 | 1 | Đơn bình thường |

Ta biết chắc trong ví dụ rằng R06 và R07 là hai lần nạp **cùng một đơn** với thuộc tính nghiệp vụ giống nhau. Trong thực tế, điều này phải được xác nhận từ định nghĩa khóa, log nguồn hoặc hệ thống có thẩm quyền trước khi dùng `drop_duplicates()`.

Các con số quan trọng ở **bảng thô**:

- Có **10 dòng** nhưng chỉ **9 `order_id` duy nhất**.
- Có **8 dòng có số tiền**, **2 dòng NaN**.
- Tổng các **số tiền quan sát được** là **3.100 nghìn VND**. Vì chứa bản sao O06, tổng này bị cộng **dư 1.000 nghìn VND** so với tổng những giá trị đã biết theo đơn duy nhất.
- Trung bình trên **8 giá trị không NaN** là \(3.100/8=\mathbf{387{,}5}\) nghìn VND. Đây là trung bình theo **dòng nạp**, chưa phải theo đơn duy nhất.
- Dòng `O03 = 0` không được xem là dòng thiếu; giá trị `O06 = 1.000` cũng không phải lỗi chỉ vì lớn.

**Mục tiêu kiểm tra:** đối chiếu các phương án trên cùng bộ dữ liệu, tách rõ **khử bản sao đã xác minh** với **giả định điền giá trị chưa biết**.

## 4. Bước 1 — Tạo dữ liệu và đo tình trạng ban đầu

Đoạn mã Python dưới đây tự chứa dữ liệu, cần `pandas` và `numpy`; nó không truy cập hệ thống bên ngoài.

~~~python
import numpy as np
import pandas as pd

raw = pd.DataFrame(
    [
        ("R01", "O01", "web", 100, 1),
        ("R02", "O02", "web", 200, 1),
        ("R03", "O03", "app",   0, 1),
        ("R04", "O04", "app", 400, 1),
        ("R05", "O05", "web", None, 1),
        ("R06", "O06", "app", 1000, 1),
        ("R07", "O06", "app", 1000, 2),
        ("R08", "O07", "web", 300, 1),
        ("R09", "O08", "app", None, 1),
        ("R10", "O09", "web", 100, 1),
    ],
    columns=[
        "row_id", "order_id", "channel",
        "amount_kvnd", "load_attempt",
    ],
)
raw["amount_kvnd"] = pd.to_numeric(
    raw["amount_kvnd"], errors="raise"
)

assert len(raw) == 10
assert raw["order_id"].nunique() == 9
assert raw["amount_kvnd"].isna().sum() == 2
assert raw["amount_kvnd"].eq(0).sum() == 1
assert raw["amount_kvnd"].sum() == 3100
assert raw["amount_kvnd"].count() == 8
print(raw)
~~~

Trong pandas:

- `Series.count()` **bỏ qua NaN**, còn `len(series)` vẫn đếm cả các dòng NaN.
- `Series.sum()` **mặc định bỏ qua NaN**; nếu tất cả giá trị đều thiếu, mặc định có thể trả 0, dễ làm người đọc hiểu nhầm thành “0 giao dịch”. Dùng `sum(min_count=1)` để nhận NaN khi không có giá trị hợp lệ.
- `Series.mean()` và `Series.median()` cũng thường bỏ qua NaN.
- `DataFrame.dropna()` **không sửa giá trị thật**; nó loại dòng khỏi quần thể trong bộ dữ liệu kết quả.

Phải phân biệt **“tổng của giá trị đã biết”** và **“tổng thực tế toàn bộ đơn trong kỳ”**. Khi O05 và O08 chưa có số tiền, chưa thể xác nhận tổng thật chỉ bằng phép `sum(skipna=True)`.

## 5. Bước 2 — Khử đúng bản sao bằng khóa và kiểm tra xung đột

### 5.1. Tại sao `drop_duplicates()` mặc định không đủ?

Nếu không truyền `subset`, pandas xét **toàn bộ các cột** của dòng. R06 và R07 khác `row_id` và `load_attempt`, do đó dù chúng cùng đại diện cho O06, `raw.drop_duplicates()` **không xóa** dòng nào trong bảng mẫu.

Nếu đặt `subset=["order_id"]`, pandas có thể chỉ giữ một dòng mỗi đơn, nhưng **nếu cùng order_id có số tiền hoặc kênh khác nhau**, việc giữ dòng đầu theo `keep="first"` sẽ che một xung đột nguồn. Ta phải kiểm tra điều kiện này **trước khi khử**:

~~~python
# Hợp đồng ví dụ: một đơn ở một kỳ chốt có một channel và amount.
business_cols = ["channel", "amount_kvnd"]
variants = (
    raw.groupby("order_id")[business_cols]
       .nunique(dropna=False)
       .gt(1)
       .any(axis=1)
)
conflicting_ids = variants[variants].index.tolist()
assert conflicting_ids == [], conflicting_ids

# Phát hiện và lưu dấu vết những dòng được xem là bản nạp lặp.
replayed = raw.loc[
    raw.duplicated(subset=["order_id"], keep="first")
].copy()
assert replayed["row_id"].tolist() == ["R07"]
assert len(raw.drop_duplicates()) == 10  # Hai attempt không giống cả dòng.

dedup = raw.drop_duplicates(
    subset=["order_id"], keep="first"
).copy()
assert len(dedup) == 9
assert dedup["order_id"].is_unique
assert dedup["amount_kvnd"].sum() == 2100
assert dedup["amount_kvnd"].isna().sum() == 2
~~~

Sau khi bỏ **một bản sao đã xác minh**, còn **9 đơn duy nhất**, trong đó **7 đơn có tiền**, **2 đơn thiếu tiền**. Tổng **giá trị đã biết** giảm từ **3.100 còn 2.100 nghìn VND**, vì không cộng O06 hai lần. Đây là một thay đổi có **bằng chứng kỹ thuật**, khác về bản chất với việc điền số tiền chưa biết.

> Với dữ liệu thực tế, `order_id` có thể không phải khóa duy nhất nếu có nhiều phiên bản, dòng hàng, lần thanh toán hoặc snapshot. Chỉ dùng logic trên khi đã xác nhận grain **một dòng/đơn/kỳ chốt**. Bản sao và bản gốc cần được ghi lại trong nhật ký xử lý, không xóa mất khả năng truy vết.

### 5.2. Giá trị cực lớn không tự động là trùng

`O06 = 1.000` là đơn lớn có thật. Loại giá trị lớn bằng ngưỡng ngoại lai không phải thao tác khử trùng; nó thay đổi **đại lượng cần phân tích**. Bước làm sạch kỹ thuật này chỉ bỏ **R07**, không bỏ O06. Nếu cần phân tích nhạy cảm với đơn lớn, nên trình bày phân phối và phân khúc riêng thay vì xóa không có căn cứ.

## 6. Bước 3 — So sánh `dropna` và các chiến lược `fillna`

Sau khi đã tạo `dedup`, tiếp tục các nhánh **độc lập** từ cùng một bộ dữ liệu gốc đã khử bản sao, tránh áp liên tiếp nhiều phương án làm khó quy trách nhiệm cho từng phép xử lý.

### 6.1. `dropna(subset=["amount_kvnd"])`: chỉ giữ đơn có tiền

~~~python
complete_case = dedup.dropna(
    subset=["amount_kvnd"]
).copy()

assert len(complete_case) == 7
assert complete_case["amount_kvnd"].sum() == 2100
assert complete_case["amount_kvnd"].mean() == 300
~~~

Trên bộ `dedup`, `dropna` bỏ **O05 và O08**, làm số dòng giảm **9 → 7**. Vì pandas `sum`, `mean` và `median` của cột số **vốn bỏ qua NaN**, tổng số tiền **đã biết** và trung bình **trên các giá trị đã biết** không đổi khi chỉ loại dòng thiếu ở chính cột đó.

**Điều thay đổi:** quần thể mà các chỉ số khác được tính trên nó. Nếu báo cáo số đơn, số khách, tỷ lệ sản phẩm hoặc phân khúc kênh bằng số dòng sau `dropna`, hai đơn thiếu tiền **biến mất khỏi mẫu**. Mức độ thiếu cũng có thể không đồng đều giữa các nhóm.

Trong thực tế, nên dùng `dropna(subset=[...])` để chỉ định rõ cột bắt buộc cho một phép đo. `dropna()` không có `subset` có thể xóa cả dòng có số tiền hợp lệ chỉ vì một cột tùy chọn như `comment` hoặc `sales_note` bị trống.

### 6.2. `fillna(0)`: tổng giữ nguyên, phân phối thay đổi

~~~python
zero_fill = dedup.copy()
zero_fill["amount_kvnd"] = (
    zero_fill["amount_kvnd"].fillna(0)
)

assert len(zero_fill) == 9
assert zero_fill["amount_kvnd"].sum() == 2100
assert round(zero_fill["amount_kvnd"].mean(), 2) == 233.33
assert zero_fill["amount_kvnd"].median() == 100
assert zero_fill["amount_kvnd"].eq(0).sum() == 3
~~~

Vì cộng thêm hai giá trị 0, **tổng vẫn là 2.100**, nhưng trung bình giảm **300 → 233,33**, trung vị giảm **200 → 100** nghìn VND. Số đơn có giá trị 0 từ **1 thật** trở thành **3**, trong đó **2 là giá trị được điền**, không phải bằng chứng có thêm hai đơn 0 đồng.

**Chỉ được coi `fillna(0)` là bước sửa dữ liệu thực** khi nguồn hoặc quy tắc nghiệp vụ xác nhận chính xác rằng **thiếu = 0** cho trường và loại bản ghi đó. Nếu thiếu vì chưa đồng bộ, đây chỉ là một **kịch bản giả định**, không phải số tiền đúng.

### 6.3. `fillna(median)`: kịch bản điền bằng trung vị toàn tập

~~~python
global_median = dedup["amount_kvnd"].median()  # 200
median_fill = dedup.copy()
median_fill["amount_kvnd"] = (
    median_fill["amount_kvnd"].fillna(global_median)
)

assert global_median == 200
assert len(median_fill) == 9
assert median_fill["amount_kvnd"].sum() == 2500
assert round(median_fill["amount_kvnd"].mean(), 2) == 277.78
assert median_fill["amount_kvnd"].median() == 200
~~~

Hai đơn thiếu được điền mỗi đơn **200 nghìn VND**, khiến tổng tăng từ **2.100 → 2.500 nghìn VND** và trung bình của chín dòng là **277,78**. Đây là kết quả dưới **giả định điền trung vị**, không được hiểu là đã thu hồi thêm 400 nghìn VND doanh thu.

Điền bằng trung vị thường làm giảm độ phân tán xung quanh mức điển hình và tăng mật độ tại giá trị trung vị. Nếu dùng số liệu điền để kiểm định giả thuyết, độ bất định có thể bị **đánh giá thấp** nếu không phản ánh tính chưa chắc chắn của giá trị thay thế.

### 6.4. `fillna` theo trung vị kênh: kết quả có thể khác

Trong bảng đã khử bản sao:

- **web** có các giá trị quan sát: **100, 200, 300, 100** → trung vị **150** nghìn VND; O05 thiếu.
- **app** có các giá trị quan sát: **0, 400, 1.000** → trung vị **400** nghìn VND; O08 thiếu.

~~~python
channel_fill = dedup.copy()
channel_medians = (
    channel_fill.groupby("channel")["amount_kvnd"]
                .transform("median")
)
channel_fill["amount_kvnd"] = (
    channel_fill["amount_kvnd"].fillna(channel_medians)
)

assert len(channel_fill) == 9
assert channel_fill["amount_kvnd"].sum() == 2650
assert round(channel_fill["amount_kvnd"].mean(), 2) == 294.44
assert channel_fill["amount_kvnd"].median() == 200
~~~

Khi điền theo kênh, O05 nhận **150**, O08 nhận **400**; tổng là **2.650 nghìn VND**. Điều này cho thấy **lựa chọn phương pháp điền có thể làm thay đổi tổng 150 nghìn VND** so với cách điền toàn tập (2.650 so với 2.500), dù số dòng và tỷ lệ thiếu ban đầu giống hệt.

Không có phương án nào tự động đúng hơn: việc điền theo kênh dựa vào giả định rằng phân phối của đơn thiếu **tương tự các đơn đã biết trong cùng kênh**. Giả định này có thể sai nếu số tiền thiếu chủ yếu ở đơn đang xử lý thất bại, đơn lớn, hay một loại giao dịch đặc biệt.

## 7. Bảng đối chiếu tác động tới tổng và phân phối

Để có bức tranh thống nhất, ta so sáu phiên bản:

| Phiên bản | Số dòng | Số tiền không NaN | Tổng tiền đã biết hoặc đã điền | Trung bình | Trung vị | Phân vị 75% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Thô, có O06 lặp** | 10 | 8 | 3.100 | 387,50 | 250 | 550 |
| **Đã khử bản sao O06** | 9 | 7 | 2.100 | 300,00 | 200 | 350 |
| **Khử bản sao + dropna tiền** | 7 | 7 | 2.100 | 300,00 | 200 | 350 |
| **Khử bản sao + fillna(0)** | 9 | 9 | 2.100 | 233,33 | 100 | 300 |
| **Khử bản sao + fillna(200)** | 9 | 9 | 2.500 | 277,78 | 200 | 300 |
| **Khử bản sao + fillna(trung vị kênh)** | 9 | 9 | 2.650 | 294,44 | 200 | 400 |

Đơn vị của các cột tiền là **nghìn VND**. Các giá trị trung bình được làm tròn **hai chữ số thập phân** khi hiển thị. Phân vị 75% dùng nội suy **linear** mặc định của `pandas.Series.quantile(0.75)`; một phương pháp xác định phân vị khác có thể cho giá trị khác trên mẫu nhỏ.

**Cách đọc bảng:**

1. **Khử bản sao hợp lệ** làm tổng quan sát giảm **1.000 nghìn VND**, phản ánh việc không tính hai lần cùng đơn O06.
2. **Dropna sau khử trùng** không đổi tổng và trung bình trên giá trị đã biết, nhưng giảm **số đơn trong bộ phân tích từ 9 xuống 7**.
3. **Fillna(0)** không đổi tổng nhưng làm **trung bình và trung vị giảm** do thêm hai số 0 vào phân phối.
4. **Điền trung vị** tạo giá trị tiền **không được quan sát trực tiếp**; tổng điền toàn tập và theo kênh khác nhau, nhấn mạnh tính phụ thuộc giả định.
5. **Không có giá trị nào ở đây chứng minh tổng thực tế của 9 đơn đã được xác định** khi hai đơn vẫn chưa có chứng từ tiền.

### 7.1. Đo hình dạng phân phối bằng các khoảng giá trị

Tính số bản ghi có tiền theo bốn khoảng: **=0**, **(0, 200]**, **(200, 500]**, **>500** nghìn VND.

| Phiên bản | =0 | (0, 200] | (200, 500] | >500 | Tổng có số tiền |
| --- | ---: | ---: | ---: | ---: | ---: |
| Thô | 1 | 3 | 2 | 2 | 8 |
| Khử bản sao | 1 | 3 | 2 | 1 | 7 |
| Khử bản sao + dropna | 1 | 3 | 2 | 1 | 7 |
| Khử bản sao + điền 0 | **3** | 3 | 2 | 1 | 9 |
| Khử bản sao + điền trung vị 200 | 1 | **5** | 2 | 1 | 9 |
| Khử bản sao + điền theo kênh | 1 | 4 | **3** | 1 | 9 |

Trong bảng thô, tỷ lệ dòng có số tiền **>500** là **2/8 = 25%**. Sau khi khử bản sao, tỷ lệ này là **1/7 ≈ 14,29%**. Sau khi điền 0, tỷ lệ trở thành **1/9 ≈ 11,11%**. Số đơn lớn có thật **không thay đổi** từ lúc khử trùng trở đi; tỷ lệ thay đổi do **mẫu số và quy tắc xử lý thiếu**.

Ngược lại, tỷ lệ bằng 0 tăng từ **1/7 ≈ 14,29%** trong dữ liệu đã biết sau khử trùng lên **3/9 = 33,33%** khi điền 0. Kết luận “tỷ lệ đơn 0 VND tăng” sẽ **sai về mặt nghiệp vụ** nếu hai số 0 mới chỉ là giả định.

### 7.2. Tách thay đổi có bằng chứng khỏi thay đổi do giả định

Có thể phân loại tác động theo ba nhóm:

| Nguồn thay đổi | Ví dụ | Cách diễn giải đúng |
| --- | --- | --- |
| **Sửa bản sao đã xác minh** | Bỏ lần nạp lại R07 của O06. | Không đếm hai lần một đơn; kết quả sau sửa có căn cứ hơn về grain. |
| **Giới hạn quần thể phân tích** | Chỉ giữ 7 đơn có giá trị tiền. | Mô tả **các đơn có tiền đã biết**, không đại diện tự động cho toàn bộ 9 đơn. |
| **Giả định để tính kịch bản** | Điền 0, 200, hoặc trung vị theo kênh. | Báo cáo **độ nhạy** khi thiếu được thay bằng những giá trị khác nhau, không tuyên bố số điền là quan sát thật. |

## 8. Mã pandas để so sánh các kịch bản có thể tái lập

Sau khi đã chạy các đoạn mã tạo `raw`, `dedup`, `complete_case`, `zero_fill`, `median_fill`, `channel_fill` ở trên, có thể dùng một hàm đo lường thống nhất. Hàm dưới đây **không thay dữ liệu tại chỗ**:

~~~python
def describe_scenario(frame: pd.DataFrame) -> pd.Series:
    amounts = frame["amount_kvnd"].dropna()
    if amounts.empty:
        return pd.Series({
            "rows": len(frame),
            "non_null": 0,
            "sum": np.nan,
            "mean": np.nan,
            "median": np.nan,
            "p75": np.nan,
            "zero_share": np.nan,
            "over_500_share": np.nan,
        })

    return pd.Series({
        "rows": len(frame),
        "non_null": len(amounts),
        "sum": amounts.sum(),
        "mean": amounts.mean(),
        "median": amounts.median(),
        "p75": amounts.quantile(0.75),
        "zero_share": amounts.eq(0).mean(),
        "over_500_share": amounts.gt(500).mean(),
    })


scenarios = {
    "raw": raw,
    "dedup": dedup,
    "complete_case": complete_case,
    "fill_zero": zero_fill,
    "fill_global_median": median_fill,
    "fill_channel_median": channel_fill,
}

comparison = pd.DataFrame({
    name: describe_scenario(frame)
    for name, frame in scenarios.items()
}).T

print(comparison.round(2))

assert comparison.loc["raw", "sum"] == 3100
assert comparison.loc["dedup", "sum"] == 2100
assert comparison.loc["complete_case", "rows"] == 7
assert comparison.loc["fill_zero", "median"] == 100
assert comparison.loc["fill_global_median", "sum"] == 2500
assert comparison.loc["fill_channel_median", "sum"] == 2650
assert comparison.loc["raw", "p75"] == 550
assert comparison.loc["dedup", "p75"] == 350
~~~

Lưu ý: trong phiên bản đã điền, `non_null` tăng vì các giá trị thay thế **không còn NaN**; nó **không có nghĩa số giao dịch được đo thật đã tăng**. Nếu cần theo dõi tính xác thực, hãy giữ một cột như `amount_was_missing` trước khi điền:

~~~python
flagged = dedup.copy()
flagged["amount_was_missing"] = (
    flagged["amount_kvnd"].isna()
)
flagged["amount_imputed"] = (
    flagged["amount_kvnd"].fillna(0)
)

assert flagged["amount_was_missing"].sum() == 2
assert flagged["amount_imputed"].notna().all()
# Không ghi đè amount_kvnd gốc: giữ nguyên 2 NaN để kiểm toán.
~~~

Trong bảng chính thức, có thể đặt tên rõ `amount_observed`, `amount_imputed`, `imputation_method` và `data_quality_status`, thay vì dùng cùng một cột khiến người sử dụng không phân biệt dữ liệu gốc với giá trị ước đoán.

## 9. Kiểm tra thiếu dữ liệu và thiên lệch theo phân khúc

Trong bộ dữ liệu **9 đơn duy nhất**, sau khử trùng:

| Kênh | Số đơn | Đơn thiếu tiền | Tỷ lệ thiếu | Tổng tiền đã biết (nghìn VND) |
| --- | ---: | ---: | ---: | ---: |
| web | 5 | 1 | **20%** | 700 |
| app | 4 | 1 | **25%** | 1.400 |
| **Tổng** | **9** | **2** | **22,22%** | **2.100** |

Có thể kiểm tra bằng:

~~~python
by_channel = (
    dedup.groupby("channel", dropna=False)
         .agg(
             orders=("order_id", "size"),
             missing_amount=("amount_kvnd",
                             lambda s: s.isna().sum()),
             known_sum=("amount_kvnd", "sum"),
         )
)
by_channel["missing_rate"] = (
    by_channel["missing_amount"] / by_channel["orders"]
)
print(by_channel)

assert by_channel.loc["web", "orders"] == 5
assert by_channel.loc["app", "orders"] == 4
assert by_channel.loc["web", "known_sum"] == 700
assert by_channel.loc["app", "known_sum"] == 1400
~~~

### 9.1. Cơ chế thiếu dữ liệu làm thay đổi khả năng suy luận

Trong phân tích dữ liệu thiếu, thường phân biệt:

- **MCAR — Missing Completely At Random:** xác suất bị thiếu không phụ thuộc cả giá trị đã quan sát lẫn chưa quan sát, theo mô hình xét. Đây là giả định mạnh, không tự đúng chỉ vì tỷ lệ thiếu thấp.
- **MAR — Missing At Random:** sau khi điều kiện hóa trên biến đã quan sát phù hợp, xác suất thiếu không phụ thuộc trực tiếp vào giá trị thiếu. Có thể cân nhắc mô hình điền/ước lượng có dùng những biến quan sát liên quan.
- **MNAR — Missing Not At Random:** xác suất thiếu còn phụ thuộc giá trị chưa quan sát, dù đã xét các biến quan sát trong mô hình. Ví dụ, đơn giá trị rất cao có thể hay thất bại ở bước ghi nhận tiền; việc điền trung vị dễ gây lệch.

**Không thể khẳng định MCAR, MAR hay MNAR chỉ từ bảng mẫu hoặc một phép kiểm định đơn giản.** Cần hiểu quy trình tạo dữ liệu, log lỗi, trạng thái nguồn và tiến hành phân tích độ nhạy phù hợp.

Trong bộ dữ liệu ví dụ, ta chỉ biết hai kênh đều có thiếu; chưa đủ bằng chứng về **giá trị thực của O05/O08** hay cơ chế thiếu. Bất kỳ phép điền nào đều phải trình bày như **một giả định**.

### 9.2. Ảnh hưởng đến phân khúc, A/B test và dự báo

- **Phân khúc:** nếu `dropna` loại nhiều khách giá trị cao, trung bình nhóm còn lại bị lệch; so sánh kênh cũng sai nếu tỷ lệ thiếu khác nhau.
- **Thử nghiệm A/B:** nếu tỷ lệ thiếu cao hơn ở nhánh treatment, phân tích chỉ trên dòng đầy đủ có thể tạo **thiên lệch chọn mẫu**, làm sai kích thước hiệu ứng; cần kiểm tra cơ chế ghi nhận và mẫu số theo nhánh.
- **Dự báo:** điền hàng loạt số 0 vào ngày/kỳ chưa đồng bộ có thể tạo các đáy giả, còn điền trung vị cố định có thể làm phân phối quá hẹp; mô hình học một xu hướng không có thật.
- **Kiểm định giả thuyết:** các số được điền không mang đầy đủ bất định như đo lường thật; kiểm định trực tiếp trên tập đã điền có nguy cơ quá tự tin nếu không điều chỉnh phương pháp.

Với mục tiêu yêu cầu suy luận thống kê, có thể cân nhắc **multiple imputation**, mô hình xác suất quan sát, trọng số hoặc mô hình đặc thù cho cơ chế thiếu. Lựa chọn phương pháp phụ thuộc dữ liệu và giả định; ví dụ bài học này chỉ dùng các cách điền đơn giản để **minh họa tác động**, không nhằm thay thế quy trình suy luận chuyên sâu.

## 10. Quy trình quyết định xử lý và xuất bản chỉ số

### Bước 1 — Viết hợp đồng đo lường

Ghi rõ **mỗi dòng đại diện cho gì**, khóa duy nhất, định nghĩa giá trị 0, thời điểm chốt, đơn vị tiền, bộ lọc hợp lệ và quần thể cần tính. Ví dụ này đo **giá trị đơn hàng giả định theo nghìn VND**, một dòng/đơn; không tự đồng nghĩa doanh thu thuần.

### Bước 2 — Kiểm tra lỗi nguồn trước khi điền giá trị

Xác minh bản sao qua khóa và thuộc tính nghiệp vụ; nếu cùng khóa có số tiền không khớp, **cách ly/xác minh**, không tự giữ dòng đầu. Đối chiếu với hệ thống đơn hàng hoặc thanh toán có thẩm quyền để tìm khả năng sửa được các giá trị NaN từ nguồn thật.

### Bước 3 — Lưu baseline và chạy phương án độc lập

Lưu bảng thô, bộ sau khử bản sao và từng kịch bản `dropna`/`fillna`, không áp nối tiếp vào cùng đối tượng rồi mất dấu. Đo **số dòng, số khóa duy nhất, tỷ lệ thiếu, tổng, trung bình, trung vị, phân vị, tỷ lệ 0 và tỷ lệ đơn lớn** ở mọi nhánh.

### Bước 4 — Phân tích độ nhạy và các nhóm

So chênh lệch giữa các phương án; đánh giá phần nào là **sửa lỗi đã xác minh** và phần nào do **giả định xử lý thiếu**. Xem phân phối theo kênh, loại khách, ngày và các nhóm quan trọng; tránh kết luận từ một tổng gộp có thể che vấn đề.

### Bước 5 — Chọn số liệu để báo cáo

Nếu hai đơn thiếu vẫn chưa được xác minh, một cách báo cáo phù hợp là:

> “Sau khi loại một bản sao nạp lại đã xác nhận, có **9 đơn duy nhất**, **7 đơn có số tiền đã biết**, với tổng số tiền đã biết **2.100 nghìn VND**. Hai đơn O05 và O08 đang thiếu số tiền, nên **chưa thể kết luận tổng tiền thực tế của cả 9 đơn**. Các kịch bản điền cho tổng **2.100–2.650 nghìn VND** là minh họa độ nhạy, không phải khoảng tin cậy thống kê hoặc cận chắc chắn của tổng thật.”

Trong thực tế, cần cân nhắc liệu chính sách cho phép công bố **bản sơ bộ** hay phải **chặn xuất bản** cho tới khi đủ dữ liệu và được đối chiếu. Nếu phát hiện thiếu nguồn hệ thống, ưu tiên khắc phục pipeline thay vì điền số để đạt đủ dòng.

### Bước 6 — Ghi dấu vết và tái lập

Lưu phiên bản dữ liệu, quy tắc làm sạch, danh sách khóa bị loại, số dòng trước–sau, số tiền bị ảnh hưởng, phương pháp điền, người phê duyệt và ngày chạy. Khi nguồn bổ sung số tiền thật, tính lại chỉ số, chỉ rõ chênh lệch so với bản sơ bộ và cập nhật báo cáo có kiểm soát.

## 11. Những ngộ nhận thường gặp

1. **“`fillna(0)` không thay tổng nên vô hại.”** Sai: nó đổi trung bình, trung vị, tỷ lệ 0, tỷ lệ phân khúc và có thể làm sai diễn giải nghiệp vụ.
2. **“`dropna()` không làm đổi mean nên không ảnh hưởng phân tích.”** Sai trong ví dụ chỉ khi xét **cùng cột tiền đã bỏ NaN**; số dòng, mẫu số và các cột khác vẫn có thể đổi mạnh.
3. **“`drop_duplicates()` luôn xóa sự kiện trùng.”** Sai: bản gửi lặp có thể khác `row_id`, `load_attempt` hoặc thời điểm nạp; phải chọn khóa nghiệp vụ.
4. **“Cùng `order_id` thì cứ giữ dòng đầu.”** Sai với bảng lịch sử hoặc khi các phiên bản có nội dung mâu thuẫn; cần hợp đồng grain và giải quyết xung đột.
5. **“Giá trị lớn là lỗi, giá trị 0 là thiếu.”** Sai: cần bằng chứng nghiệp vụ cho từng loại sự kiện.
6. **“Tổng điền trung vị là doanh thu dự kiến.”** Không có căn cứ: đó chỉ là **giá trị dưới một giả định điền đơn giản**, chưa có mô hình bất định hay xác nhận nguồn.
7. **“Kiểm tra mỗi tổng tiền là đủ.”** Sai: các phương án có thể có cùng tổng nhưng phân phối, số đơn và thành phần khách khác nhau.
8. **“Bảng sau làm sạch luôn tốt hơn bảng gốc.”** Sai nếu thao tác xóa đi sự kiện thật, che dữ liệu thiếu hoặc làm mất khả năng truy vết.

## 12. Bài tập vận dụng

Sử dụng **đúng 10 dòng giả định ở mục 3**, tách đề khỏi phần tự đối chiếu bên dưới.

1. Bảng thô có bao nhiêu dòng, bao nhiêu `order_id` duy nhất, bao nhiêu dòng có tiền và tổng tiền quan sát được? Vì sao `raw.drop_duplicates()` không xóa R07?
2. Nếu hạt dữ liệu là một dòng/đơn ở cùng kỳ chốt, hãy đề xuất khóa khử trùng và điều kiện bắt buộc kiểm tra trước khi loại R07.
3. Sau khi bỏ R07, tính số đơn, tổng tiền đã biết, trung bình, trung vị và phân vị 75% trên các số tiền còn lại.
4. Nếu chỉ dùng `dropna(subset=["amount_kvnd"])` sau khử trùng, những chỉ số số học nào của cột tiền không đổi? Chỉ số đếm nào thay đổi?
5. Nếu điền hai NaN bằng **0**, tổng, trung bình, trung vị và tỷ lệ đơn có giá trị bằng 0 thay đổi thế nào? Có thể tuyên bố xuất hiện thêm hai đơn quà tặng không?
6. Tính kết quả khi điền bằng **trung vị toàn tập**, sau đó bằng **trung vị riêng theo kênh**. Tại sao không nên chọn phương án có tổng cao hơn làm “đúng”?
7. Với giá trị lớn hơn **500 nghìn VND**, tính tỷ lệ trên **dòng có số tiền** trước khử trùng, sau khử trùng và sau điền 0. Giải thích sự thay đổi của mẫu số.
8. Một báo cáo A/B test có 30% số tiền bị thiếu ở nhánh B nhưng chỉ 2% ở nhánh A. Việc loại toàn bộ bản ghi thiếu có thể gây vấn đề gì?
9. Viết một thông báo tối đa bốn câu cho người quản lý: nêu **điều đã được xác minh**, **điều chưa biết**, **mức ảnh hưởng của thao tác làm sạch** và **hành động cần làm tiếp**.

### Tự đối chiếu

1. Có **10 dòng**, **9 order_id**, **8 dòng có tiền**, tổng quan sát **3.100 nghìn VND**. R06/R07 khác `row_id` và `load_attempt`, nên `drop_duplicates()` xét toàn bộ cột mặc định không loại R07.
2. Theo hợp đồng giả định, dùng **order_id**, sau khi xác minh các thuộc tính nghiệp vụ của cùng khóa **không mâu thuẫn**, và ghi dấu vết R07 là bản gửi lặp của O06.
3. Sau khử trùng có **9 đơn**, **7 đơn có tiền**, tổng đã biết **2.100**, trung bình **300**, trung vị **200**, phân vị 75% **350** nghìn VND.
4. Khi bỏ hai NaN khỏi chính cột tiền, **tổng, mean, median, phân vị trên giá trị không NaN** không đổi so với `dedup`; số dòng **9 → 7**, số đơn hiện diện trong tập phân tích giảm hai.
5. Tổng vẫn **2.100**, mean **233,33**, median **100** nghìn VND; tỷ lệ bằng 0 là **3/9 = 33,33%**, nhưng chỉ một đơn **O03** được xác nhận thực sự bằng 0. Hai số 0 còn lại là phép điền.
6. Trung vị toàn tập **200** cho tổng **2.500**, mean **277,78**; theo kênh: web **150**, app **400**, tổng **2.650**, mean **294,44** nghìn VND. Mỗi phép điền dựa vào giả định khác nhau; số lớn hơn không có nghĩa là chính xác hơn.
7. Trước khử trùng **2/8 = 25%**; sau khử trùng **1/7 ≈ 14,29%**; sau điền 0 **1/9 ≈ 11,11%**. Số đơn lớn thật giữ nguyên một, nhưng bản nạp lặp và mẫu số thay đổi.
8. Việc loại bản ghi thiếu tạo **khác biệt thành phần mẫu** giữa hai nhánh, có nguy cơ làm sai hiệu ứng ước lượng và độ tin cậy suy luận. Cần kiểm tra quy trình đo lường, lý do thiếu và đối chiếu theo nhánh.
9. Ví dụ: “Đã xác minh một bản sao của O06, sau khử trùng còn **9 đơn** nhưng chỉ **7 đơn có tiền**, tổng đã biết **2.100 nghìn VND**. Hai đơn O05/O08 chưa có số tiền nên tổng kỳ thực tế chưa thể kết luận. Các phương án điền 0, trung vị chung và trung vị kênh làm tổng kịch bản nằm từ **2.100 đến 2.650 nghìn VND**, không phải tổng thực đã xác minh. Cần đối chiếu hai đơn thiếu với nguồn thanh toán trước khi phát hành báo cáo chính thức.”

## Ghi nhớ

`drop_duplicates()` có thể sửa **đếm đôi** nếu chọn đúng khóa và đã xác minh bản sao; `dropna()` thay đổi **quần thể được quan sát**; `fillna()` tạo **giá trị theo giả định** và có thể đổi mạnh phân phối ngay khi tổng không đổi. Vì vậy, không chỉ kiểm tra số dòng sau làm sạch: cần so **tổng, mean, median, phân vị, tỷ lệ 0, tỷ lệ đơn lớn, độ thiếu theo phân khúc và bằng chứng nguồn**. Chỉ khi hiểu nguyên nhân thiếu/trùng và giới hạn của phép xử lý, dữ liệu NumPy/pandas mới là cơ sở đáng tin cho KPI, phân khúc, kiểm định và dự báo.
