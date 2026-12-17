# Tạo biến thời gian, cờ sự kiện và nhóm có ý nghĩa nghiệp vụ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển câu hỏi kinh doanh thành bộ **biến dẫn xuất (derived features)** có tên, kiểu dữ liệu, quy tắc và đơn vị quan sát rõ ràng.
2. Tạo biến **ngày, giờ, tháng, đầu tuần, thứ trong tuần, cuối tuần, khung giờ** từ timestamp, xử lý đúng múi giờ và sự kiện đến muộn.
3. Tạo **cờ sự kiện** như is_purchase, is_view, is_late và cờ có điều kiện mà không nhầm giá trị thiếu với False.
4. Phân nhóm giao dịch theo **ngưỡng có ý nghĩa nghiệp vụ**, phân biệt lần mua đầu tiên quan sát được với lần mua tiếp theo và với lần mua đầu tiên trong toàn bộ lịch sử.
5. Dùng pandas hoặc NumPy để tổng hợp, đối soát số dòng và số tiền, nhận diện rò rỉ dữ liệu tương lai trước khi đưa biến vào phân tích thử nghiệm, phân khúc hay dự báo.

Trong module **DATA_ANALYTICS**, nhà phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. Trong phần **Làm sạch và biến đổi**, tạo biến không chỉ là thêm cột bằng một dòng lệnh: mỗi biến phải phản ánh một **quy tắc nghiệp vụ có thể giải thích và kiểm tra**. Một biến sai múi giờ hoặc một cờ mua hàng tính từ dữ liệu tương lai có thể khiến KPI và mô hình trở nên thuyết phục nhưng không đáng tin.

## 1. Từ dữ liệu thô đến biến có ý nghĩa

Giả sử nhóm sản phẩm muốn trả lời ba câu hỏi:

- **Thời điểm:** Khách tương tác nhiều vào ngày nào, khung giờ nào? Các giao dịch được ghi nhận đúng ngày địa phương chưa?
- **Hành vi:** Bao nhiêu sự kiện xem sản phẩm, thêm giỏ và mua thành công? Dữ liệu có bị gửi lặp hoặc đến chậm không?
- **Nhóm nghiệp vụ:** Những đơn giá trị nhỏ/vừa/lớn đóng góp bao nhiêu tiền? Đơn nào là lần mua tiếp theo của một khách trong tập dữ liệu đang quan sát?

Ba nhóm biến cần tạo:

| Nhóm biến | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Biến thời gian** | local_date, local_hour, week_start, daypart, is_weekend | Mô tả **khi nào** sự kiện xảy ra theo đồng hồ nghiệp vụ. |
| **Cờ sự kiện** | is_view, is_cart, is_purchase, is_late | Mô tả **sự kiện thuộc loại nào** hoặc có thỏa một điều kiện rõ ràng không. |
| **Nhóm nghiệp vụ** | order_value_band, observed_purchase_sequence | Phân loại **giao dịch/khách** theo quy tắc có mục đích phân tích. |

Một biến tốt cần đi kèm ít nhất sáu thành phần: **tên**, **định nghĩa**, **grain**, **kiểu/đơn vị**, **thời điểm mà biến có thể biết được**, **cách xử lý thiếu hoặc ngoại lệ**.

### 1.1. Phân biệt grain trước khi tạo biến

**Grain** là đơn vị mỗi dòng đại diện cho:

| Bảng | Một dòng là gì? | Khóa phù hợp |
| --- | --- | --- |
| events_raw | Một dòng sự kiện được hệ thống ghi nhận, có thể lặp do retry. | event_id cần được xác thực. |
| events_clean | Một sự kiện logic đã khử trùng theo khóa nguồn. | event_id duy nhất. |
| purchases | Một sự kiện mua thành công, được đối soát với đơn. | event_id; order_id duy nhất nếu một đơn sinh một sự kiện mua theo hợp đồng. |
| daily_event_summary | Một ngày địa phương. | local_date. |
| daily_purchase_summary | Một ngày có đơn mua hợp lệ. | local_date. |
| customer_purchase_sequence | Một lần mua của khách theo thứ tự thời gian quan sát. | order_id hoặc khóa sự kiện mua. |

Không nhầm **một người dùng**, **một lần mua**, **một sự kiện** và **một phiên**. Nếu người U02 mua hai đơn, đó có thể là hai lần mua hợp lệ. Nếu cùng event_id được gửi hai lần do retry, đó lại là trường hợp cần kiểm tra nạp trùng.

## 2. Dữ liệu ví dụ: sự kiện thương mại điện tử

Toàn bộ dữ liệu dưới đây là **giả định phục vụ học tập**. Sự kiện xảy ra từ ngày 01 đến 03/11/2026 theo UTC; doanh nghiệp báo cáo theo **Asia/Ho_Chi_Minh (UTC+07)**. Sự kiện mua thành công có mã đơn và giá trị đơn VND. Với mục đích bài tập, mỗi order_id chỉ thuộc một sự kiện purchase_success logic, không có hoàn tiền hoặc phí ngoài bảng.

| event_id | user_id | event_name | channel | event_ts (UTC) | ingested_at (UTC) | order_id | amount_vnd |
| --- | --- | --- | --- | --- | --- | --- | ---: |
| E01 | U01 | view_product | web | 01/11 16:55 | 01/11 16:56 | — | — |
| E02 | U01 | add_to_cart | web | 01/11 16:58 | 01/11 17:00 | — | — |
| E03 | U01 | purchase_success | web | 01/11 17:05 | 01/11 17:08 | O101 | 120.000 |
| E04 | U02 | view_product | app | 02/11 02:00 | 02/11 02:02 | — | — |
| E05 | U02 | add_to_cart | app | 02/11 02:04 | 02/11 02:05 | — | — |
| E06 | U02 | purchase_success | app | 02/11 02:12 | 02/11 02:14 | O102 | 80.000 |
| E07 | U03 | view_product | web | 02/11 04:00 | 02/11 04:01 | — | — |
| E08 | U03 | purchase_success | web | 02/11 04:10 | 02/11 04:24 | O103 | 250.000 |
| E09 | U04 | view_product | app | 02/11 14:00 | 02/11 14:01 | — | — |
| E10 | U04 | add_to_cart | app | 02/11 14:06 | 02/11 14:08 | — | — |
| E11 | U05 | view_product | web | 03/11 01:00 | 03/11 01:02 | — | — |
| E12 | U05 | purchase_success | web | 03/11 01:20 | **04/11 01:25** | O104 | 60.000 |
| E13 | U02 | purchase_success | app | 03/11 03:00 | 03/11 03:06 | O105 | 180.000 |
| E14 | U06 | view_product | app | 03/11 13:30 | 03/11 13:31 | — | — |
| E15 | U06 | purchase_success | app | 03/11 13:40 | 03/11 13:42 | O106 | 300.000 |

Ngoài 15 dòng logic trong bảng trên, tệp nạp thô còn có **một bản sao hoàn toàn giống E15** do gửi lại sự kiện, nên số dòng **thô là 16**, nhưng chỉ có **15 event_id khác nhau**.

Các chi tiết chủ ý trong ví dụ:

1. **E01** xảy ra lúc 16:55 UTC ngày 01/11, tức **23:55 ngày 01/11 theo giờ Việt Nam**.
2. **E03** xảy ra lúc 17:05 UTC ngày 01/11, tức **00:05 ngày 02/11 theo giờ Việt Nam**. Hai sự kiện của U01 diễn ra cách nhau mười phút nhưng thuộc **hai ngày báo cáo địa phương**.
3. **E12** xảy ra sáng 03/11 theo giờ địa phương nhưng được kho nhận sau đó hơn **24 giờ**. Không dùng ngày ingest thay cho ngày xảy ra.
4. **E13** là **một đơn khác** của U02, không phải bản ghi bị lặp của E06. U02 có **hai đơn**, O102 và O105.
5. **E15** bị nạp trùng cùng event_id và toàn bộ nội dung. Đây mới là trường hợp khử trùng có cơ sở trong bài học.

### 2.1. Kết quả nền cần giữ được sau biến đổi

Sau khi xác minh và bỏ bản sao retry E15:

- **15 sự kiện logic**: 6 view_product, 3 add_to_cart, 6 purchase_success.
- **6 người dùng** U01–U06; **5 người có ít nhất một lần mua** (U01, U02, U03, U05, U06).
- **6 đơn hàng khác nhau**, tổng giá trị đơn **990.000 VND**.
- Theo kênh của **sự kiện mua**: web có **430.000 VND**; app có **560.000 VND**.
- Theo ngày mua **địa phương**: ngày 02/11 có **3 đơn, 450.000 VND**; ngày 03/11 có **3 đơn, 540.000 VND**.
- Với SLA ingest **15 phút**, chỉ **E12** đến trễ theo bộ dữ liệu giả định.

Đây là các **bất biến dùng để kiểm tra code**. Nếu một phép tạo biến làm thay đổi số đơn hoặc tổng tiền mà không có chủ đích nghiệp vụ, phải điều tra trước khi dùng kết quả.

## 3. Dựng dữ liệu bằng Python và xác thực khóa

Các đoạn mã tiếp theo dùng **Python, pandas, NumPy** và có thể chạy lần lượt trong một notebook. Cần cài pandas và NumPy trong môi trường học. Không cần tải dữ liệu ngoài.

~~~python
import numpy as np
import pandas as pd
from datetime import date

# Cột thời gian được nhập dưới dạng ISO 8601 với Z = UTC.
records = [
    ("E01", "U01", "view_product", "web", "2026-11-01T16:55:00Z",
     "2026-11-01T16:56:00Z", None, None),
    ("E02", "U01", "add_to_cart", "web", "2026-11-01T16:58:00Z",
     "2026-11-01T17:00:00Z", None, None),
    ("E03", "U01", "purchase_success", "web", "2026-11-01T17:05:00Z",
     "2026-11-01T17:08:00Z", "O101", 120000),
    ("E04", "U02", "view_product", "app", "2026-11-02T02:00:00Z",
     "2026-11-02T02:02:00Z", None, None),
    ("E05", "U02", "add_to_cart", "app", "2026-11-02T02:04:00Z",
     "2026-11-02T02:05:00Z", None, None),
    ("E06", "U02", "purchase_success", "app", "2026-11-02T02:12:00Z",
     "2026-11-02T02:14:00Z", "O102", 80000),
    ("E07", "U03", "view_product", "web", "2026-11-02T04:00:00Z",
     "2026-11-02T04:01:00Z", None, None),
    ("E08", "U03", "purchase_success", "web", "2026-11-02T04:10:00Z",
     "2026-11-02T04:24:00Z", "O103", 250000),
    ("E09", "U04", "view_product", "app", "2026-11-02T14:00:00Z",
     "2026-11-02T14:01:00Z", None, None),
    ("E10", "U04", "add_to_cart", "app", "2026-11-02T14:06:00Z",
     "2026-11-02T14:08:00Z", None, None),
    ("E11", "U05", "view_product", "web", "2026-11-03T01:00:00Z",
     "2026-11-03T01:02:00Z", None, None),
    ("E12", "U05", "purchase_success", "web", "2026-11-03T01:20:00Z",
     "2026-11-04T01:25:00Z", "O104", 60000),
    ("E13", "U02", "purchase_success", "app", "2026-11-03T03:00:00Z",
     "2026-11-03T03:06:00Z", "O105", 180000),
    ("E14", "U06", "view_product", "app", "2026-11-03T13:30:00Z",
     "2026-11-03T13:31:00Z", None, None),
    ("E15", "U06", "purchase_success", "app", "2026-11-03T13:40:00Z",
     "2026-11-03T13:42:00Z", "O106", 300000),
]

cols = [
    "event_id", "user_id", "event_name", "channel",
    "event_ts_utc", "ingested_at_utc", "order_id", "amount_vnd"
]
raw = pd.DataFrame(records, columns=cols)

# Tạo thêm bản sao retry E15, tương đương 16 dòng tệp nạp.
raw = pd.concat(
    [raw, raw.loc[raw["event_id"].eq("E15")]],
    ignore_index=True
)

assert len(raw) == 16
assert raw["event_id"].nunique() == 15
assert raw.duplicated(["event_id"], keep=False).sum() == 2
print(raw.tail(3))
~~~

### 3.1. Khử trùng có kiểm soát, không xóa mọi sự kiện cùng user_id

Trước khi bỏ dòng lặp, cần biết **event_id có thật sự định danh một sự kiện logic** và hai dòng trùng event_id có **nội dung nhất quán** hay không. Đoạn sau kiểm tra các trường không phải event_id có bị mâu thuẫn trong cùng nhóm event_id:

~~~python
assert raw["event_id"].notna().all()
assert raw.columns.is_unique

payload_cols = [c for c in raw.columns if c != "event_id"]
conflict_by_id = (
    raw.groupby("event_id", dropna=False)[payload_cols]
       .nunique(dropna=False)
       .gt(1)
       .any(axis=1)
)
assert not conflict_by_id.any()

# Vì các bản trùng trong ví dụ là bản sao hệt nhau:
events = raw.drop_duplicates("event_id", keep="first").copy()
assert len(events) == 15
assert events["event_id"].is_unique
assert events["user_id"].nunique() == 6
~~~

**Điều không nên làm:** drop_duplicates theo user_id. Điều đó giữ tối đa một sự kiện mỗi người và làm mất mọi hành trình cũng như những đơn mua tiếp theo của U02. Nếu trùng event_id nhưng payload **mâu thuẫn**, không được tùy ý giữ dòng đầu: cần điều tra phiên bản, nguồn, tính bất biến và quy tắc ưu tiên bản ghi.

### 3.2. Chuẩn hóa thời gian và giá trị

~~~python
for col in ["event_ts_utc", "ingested_at_utc"]:
    events[col] = pd.to_datetime(
        events[col], utc=True, errors="raise"
    )

events["amount_vnd"] = pd.to_numeric(
    events["amount_vnd"], errors="raise"
)

assert events["event_ts_utc"].notna().all()
assert events["ingested_at_utc"].notna().all()
assert events[["event_id", "user_id", "event_name", "channel"]].notna().all().all()
assert set(events["event_name"]) <= {
    "view_product", "add_to_cart", "purchase_success"
}
assert set(events["channel"]) <= {"web", "app"}
~~~

Trong dữ liệu thật, errors="raise" giúp phát hiện ngay timestamp hoặc giá trị số sai định dạng. Nếu dùng **errors="coerce"**, những chuỗi không phân tích được sẽ thành **NaT/NaN**; cần lưu danh sách dòng bị lỗi và quy tắc xử lý riêng, không tự coi là dữ liệu hợp lệ rồi tiếp tục tổng hợp.

**Giá trị thiếu mang ý nghĩa theo điều kiện:** event view_product không có order_id và amount_vnd là **bình thường**. Ngược lại, purchase_success thiếu order_id/amount_vnd là **vi phạm hợp đồng đang giả định**. Không tự thay số tiền null của một giao dịch chưa biết thành 0 VND.

## 4. Tạo biến thời gian từ timestamp

### 4.1. Phân biệt event time, ingest time và ngày báo cáo

- **event_ts_utc:** sự kiện **xảy ra** khi nào, dùng để gán ngày hành vi và tính trình tự.
- **ingested_at_utc:** hệ thống phân tích **nhận** bản ghi khi nào, dùng để đánh giá độ trễ hoặc khả năng tái tạo báo cáo tại một thời điểm.
- **local_ts:** thời điểm xảy ra được đổi sang **múi giờ nghiệp vụ** để lập lịch theo ngày, giờ, tuần, tháng địa phương.

Nếu một khách mua lúc **17:05 UTC ngày 01/11**, sự kiện phải thuộc **ngày 02/11 tại Việt Nam**. Nếu lấy trực tiếp ngày UTC, báo cáo sẽ gán sai kỳ. Nếu thay event time bằng ingest time, giao dịch E12 sẽ bị đưa sang **ngày 04/11**, dù thực sự phát sinh **ngày 03/11** theo cả UTC và Việt Nam.

### 4.2. Tạo ngày, giờ, thứ, tuần, tháng

~~~python
TZ = "Asia/Ho_Chi_Minh"
events["local_ts"] = events["event_ts_utc"].dt.tz_convert(TZ)

events["local_date"] = events["local_ts"].dt.date
events["local_hour"] = events["local_ts"].dt.hour
events["weekday_index"] = events["local_ts"].dt.dayofweek
events["is_weekend"] = events["weekday_index"].isin([5, 6])
events["month_key"] = events["local_ts"].dt.strftime("%Y-%m")

# Đầu tuần quy định là thứ Hai 00:00 theo giờ địa phương.
events["week_start"] = (
    events["local_ts"].dt.normalize()
    - pd.to_timedelta(events["weekday_index"], unit="D")
).dt.date

assert events.loc[
    events["event_id"].eq("E01"), "local_date"
].iloc[0] == date(2026, 11, 1)
assert events.loc[
    events["event_id"].eq("E03"), "local_date"
].iloc[0] == date(2026, 11, 2)
assert events.loc[
    events["event_id"].eq("E03"), "local_hour"
].iloc[0] == 0
assert events.loc[
    events["event_id"].eq("E01"), "week_start"
].iloc[0] == date(2026, 10, 26)
assert events.loc[
    events["event_id"].eq("E03"), "week_start"
].iloc[0] == date(2026, 11, 2)
~~~

Các quy tắc:

| Biến | Kiểu và phạm vi | Ý nghĩa |
| --- | --- | --- |
| local_ts | Datetime có timezone | Sự kiện theo giờ Việt Nam. |
| local_date | Ngày | Nhóm sự kiện theo **ngày địa phương**. |
| local_hour | Số nguyên 0–23 | Giờ xảy ra sự kiện tại địa phương. |
| weekday_index | Số 0–6 | Thứ Hai = 0, Chủ nhật = 6 theo pandas. |
| is_weekend | Boolean | Thứ Bảy/Chủ nhật **theo quy ước của ví dụ**. |
| month_key | Chuỗi YYYY-MM | Khóa tháng dễ báo cáo. |
| week_start | Ngày | Ngày đầu tuần là **thứ Hai**, không theo ISO week-string nếu chưa kiểm tra kỳ/năm. |

Ở ví dụ, **01/11/2026 là Chủ nhật**, vì vậy E01 và E02 có is_weekend = True, tổng **2 sự kiện cuối tuần**. Sự kiện E03 cách E02 chỉ 7 phút nhưng thuộc **thứ Hai**, nên không cùng nhóm cuối tuần.

**Chú ý về tuần:** Một ngày Chủ nhật có thể thuộc **tuần bắt đầu từ thứ Hai của tháng trước**. Ví dụ E01 ở ngày 01/11 nhưng week_start là 26/10. Không suy ra tuần từ phần ngày trong tháng một cách thủ công; cũng không dùng số tuần mà quên năm khi tổng hợp qua nhiều năm.

### 4.3. Biến khung giờ theo quy tắc kinh doanh

Giả sử sản phẩm muốn chia thời điểm trong ngày thành bốn nhóm:

| Nhóm | Giờ địa phương | Ý nghĩa trong bài |
| --- | --- | --- |
| **Đêm** | 00:00 đến trước 06:00 | Giao dịch hoặc hoạt động ngoài giờ sáng. |
| **Sáng** | 06:00 đến trước 12:00 | Khung hoạt động buổi sáng. |
| **Chiều** | 12:00 đến trước 18:00 | Khung hoạt động buổi chiều. |
| **Tối** | 18:00 đến trước 24:00 | Khung hoạt động buổi tối. |

~~~python
events["daypart"] = pd.cut(
    events["local_hour"],
    bins=[-1, 5, 11, 17, 23],
    labels=["Đêm", "Sáng", "Chiều", "Tối"],
    include_lowest=True
)

assert events["daypart"].notna().all()

daypart_event_counts = (
    events.groupby("daypart", observed=True)
          .agg(events=("event_id", "size"))
)
print(daypart_event_counts)
~~~

Kết quả theo **sự kiện logic**: **Đêm = 1**, **Sáng = 8**, **Tối = 6**; nhóm Chiều không có sự kiện trong mẫu. Tham số observed=True giúp bảng tổng hợp không bắt buộc sinh hàng cho nhóm categorical chưa xuất hiện.

Các ngưỡng này là **quy ước minh họa**, không phải chuẩn chung. Với nhà hàng, vận tải, chăm sóc khách hoặc đội trực đêm, khung giờ nghiệp vụ có thể khác. Nếu thay quy tắc, cần ghi phiên bản để có thể so sánh các kỳ.

## 5. Tạo cờ sự kiện và cờ chất lượng dữ liệu

### 5.1. Cờ theo loại sự kiện

Cờ (*flag*) thường có giá trị True/False và trả lời **một điều kiện quan sát được**. Với mỗi dòng events:

~~~python
events["is_view"] = events["event_name"].eq("view_product")
events["is_cart"] = events["event_name"].eq("add_to_cart")
events["is_purchase"] = events["event_name"].eq("purchase_success")

assert events["is_view"].sum() == 6
assert events["is_cart"].sum() == 3
assert events["is_purchase"].sum() == 6

# Ba loại sự kiện loại trừ nhau trong hợp đồng của ví dụ.
assert (
    events[["is_view", "is_cart", "is_purchase"]]
    .sum(axis=1)
    .eq(1)
    .all()
)
~~~

Các cờ trên có **grain sự kiện**. Với một sự kiện mua, is_purchase = True không nói người dùng đó **chuyển đổi trong một phiên hay cửa sổ hành vi cụ thể**. Muốn tính conversion theo phiên, phải định nghĩa phiên, mốc bắt đầu, sự kiện tiếp theo hợp lệ và cửa sổ thời gian; không lấy COUNT(purchase_success) chia COUNT(view_product) rồi mặc định gọi là chuyển đổi.

Trong ví dụ có **6 sự kiện view và 6 sự kiện purchase**. Tỷ lệ 6/6 = 100% chỉ là **tỷ số số sự kiện**, không phải bằng chứng phễu chuyển đổi 100%. U02 có hai đơn mua nhưng chỉ một lượt xem được ghi trong tập, một số người mua không có add_to_cart; các sự kiện còn qua ranh giới ngày.

### 5.2. Cờ giao dịch có trường bắt buộc và trường không áp dụng

Với hợp đồng giả định, chỉ purchase_success phải có order_id và amount_vnd; sự kiện view hoặc add_to_cart **không áp dụng** hai trường đó:

~~~python
purchase_mask = events["is_purchase"]
nonpurchase_mask = ~purchase_mask

assert events.loc[purchase_mask, "order_id"].notna().all()
assert events.loc[purchase_mask, "amount_vnd"].notna().all()
assert events.loc[purchase_mask, "amount_vnd"].ge(0).all()

assert events.loc[nonpurchase_mask, "order_id"].isna().all()
assert events.loc[nonpurchase_mask, "amount_vnd"].isna().all()

orders = events.loc[purchase_mask].copy()
assert orders["order_id"].is_unique
assert len(orders) == 6
assert orders["amount_vnd"].sum() == 990_000
~~~

Không nên điền **0 VND** cho tất cả các dòng không phải purchase rồi mô tả rằng có 9 “đơn bằng 0”. Những dòng đó **không phải đơn hàng**. Đặt giá trị không áp dụng là null và chỉ đưa **đơn có thực** vào bảng đo tiền giúp phân biệt một giao dịch 0 VND hợp lệ với một sự kiện không mang số tiền.

### 5.3. Cờ đến muộn theo SLA ingest

SLA giả định: sự kiện có ingested_at trong **15 phút sau event_ts** được coi là đến đúng hạn:

~~~python
events["latency_min"] = (
    events["ingested_at_utc"] - events["event_ts_utc"]
).dt.total_seconds() / 60

# Trong dữ liệu mẫu, timestamp đầy đủ và ingest không đi trước event.
assert events["latency_min"].notna().all()
assert events["latency_min"].ge(0).all()

events["is_late"] = events["latency_min"].gt(15)
assert events["is_late"].sum() == 1

late_events = events.loc[
    events["is_late"],
    ["event_id", "event_name", "latency_min"]
]
print(late_events)
# E12, purchase_success, 1445 phút = 24 giờ 5 phút.
~~~

Với 15 sự kiện đã nhận được, **14 đúng hạn, 1 trễ**, tỷ lệ sự kiện được đo đúng hạn là **14/15 ≈ 93,33%**. Tuy nhiên, phép đo này **không nhìn thấy những sự kiện không bao giờ đến kho**. Muốn đánh giá toàn bộ sự kiện kỳ vọng cần đối soát với nguồn phát hoặc một hệ thống kiểm soát độc lập.

Nếu timestamp thiếu hoặc latency âm, không nên tự tính is_late = False. Trong pipeline thật, có thể dùng **kiểu boolean cho phép NA** để giữ trạng thái không thể kết luận:

~~~python
# Mẫu tổng quát khi dữ liệu có timestamp thiếu hoặc sai.
latency = (
    events["ingested_at_utc"] - events["event_ts_utc"]
).dt.total_seconds() / 60

late_nullable = pd.Series(
    pd.NA, index=events.index, dtype="boolean"
)
measurable = latency.notna() & latency.ge(0)
late_nullable.loc[measurable] = latency.loc[measurable].gt(15)

events["is_late_nullable"] = late_nullable
assert events["is_late_nullable"].notna().all()  # Chỉ cho mẫu.
~~~

Cờ True/False/NA truyền đạt ba trạng thái **vi phạm**, **không vi phạm** và **chưa thể đánh giá**. Chúng không tương đương nhau. Khi báo cáo, hãy ghi rõ mẫu số **sự kiện có thể đo** và số sự kiện không thể đo riêng.

## 6. Tạo nhóm nghiệp vụ cho đơn hàng

### 6.1. Đặt ngưỡng theo quyết định cần hỗ trợ

Giả sử đội kinh doanh muốn biết đóng góp từ ba **nhóm giá trị đơn**:

| Nhóm | Quy tắc theo VND | Ý nghĩa trong ví dụ |
| --- | --- | --- |
| **Nhỏ** | 0 ≤ amount_vnd < 100.000 | Đơn dưới 100 nghìn. |
| **Vừa** | 100.000 ≤ amount_vnd < 250.000 | Đơn từ 100 nghìn đến dưới 250 nghìn. |
| **Lớn** | amount_vnd ≥ 250.000 | Đơn từ 250 nghìn trở lên. |

Đây là **ngưỡng minh họa**, không phải chuẩn chung cho mọi công ty. Trong môi trường thật có thể đặt ngưỡng theo cấu trúc lợi nhuận, chương trình freeship, cấp thành viên hoặc phân phối dữ liệu đã được xem xét. Nếu ngưỡng thay đổi, cần phiên bản quy tắc để tránh so sánh hai kỳ dưới hai cách phân nhóm khác nhau.

Sử dụng **pd.cut**:

~~~python
orders["order_value_band"] = pd.cut(
    orders["amount_vnd"],
    bins=[0, 100_000, 250_000, np.inf],
    labels=["Nhỏ", "Vừa", "Lớn"],
    right=False,
    include_lowest=True,
)

assert orders["order_value_band"].notna().all()

band_summary = (
    orders.groupby("order_value_band", observed=True)
          .agg(
              order_count=("order_id", "nunique"),
              revenue_vnd=("amount_vnd", "sum")
          )
)
print(band_summary)
assert band_summary["order_count"].sum() == 6
assert band_summary["revenue_vnd"].sum() == 990_000
~~~

Kết quả:

| order_value_band | Đơn hàng | Giá trị đơn (VND) | Các đơn |
| --- | ---: | ---: | --- |
| Nhỏ | 2 | 140.000 | O102 80.000; O104 60.000 |
| Vừa | 2 | 300.000 | O101 120.000; O105 180.000 |
| Lớn | 2 | 550.000 | O103 250.000; O106 300.000 |
| **Tổng** | **6** | **990.000** | |

**Kiểm tra ranh giới:**

- **99.999 VND** thuộc Nhỏ.
- **100.000 VND** thuộc Vừa.
- **249.999 VND** thuộc Vừa.
- **250.000 VND** thuộc Lớn.

Với **right=False**, khoảng được hiểu dạng **[cận dưới, cận trên)**. Nếu dùng tùy tiện mặc định right=True, một đơn ở đúng ngưỡng có thể sang nhóm khác. Cần thống nhất giới hạn bao gồm hay không trước khi so sánh chỉ số.

### 6.2. Cờ đơn giá trị lớn và dữ liệu không áp dụng

Trên bảng orders (chỉ chứa sự kiện mua), cờ đơn lớn là:

~~~python
orders["is_high_value"] = orders["amount_vnd"].ge(250_000)
assert orders["is_high_value"].sum() == 2
~~~

Nếu muốn gắn cờ lên bảng events, phải tránh nhầm một sự kiện **không phải mua** thành một “đơn không lớn”:

~~~python
events["is_high_value_order"] = pd.Series(
    pd.NA, index=events.index, dtype="boolean"
)
events.loc[purchase_mask, "is_high_value_order"] = (
    events.loc[purchase_mask, "amount_vnd"].ge(250_000)
)

assert events["is_high_value_order"].eq(True).sum() == 2
assert events.loc[~purchase_mask, "is_high_value_order"].isna().all()
~~~

Với một dòng view_product, **NA** trong cờ đơn lớn có nghĩa là **câu hỏi không áp dụng**. Không nên tự diễn giải nó thành False trong mọi phân tích. Trong bảng đơn, mỗi dòng đã có tiền hợp lệ, nên cờ True/False là đủ.

### 6.3. Đơn mua đầu tiên quan sát được hay đơn mua tiếp theo?

Một phép nhóm thường dùng là phân biệt **đơn đầu tiên** và **đơn mua lại**. Nhưng cần xác định **cửa sổ lịch sử**. Trong bộ mẫu chỉ có các sự kiện từ 01–03/11, nên ta chỉ có thể nói **“đơn đầu tiên được quan sát trong bộ dữ liệu”**, không chắc đây là lần mua đầu tiên trong đời khách.

~~~python
# Dùng event time để xác định thứ tự mua, không dùng ingest time.
# event_id là tie-breaker kỹ thuật; nguồn thật có thể cần sequence.
orders = orders.sort_values(
    ["user_id", "event_ts_utc", "event_id"],
    kind="mergesort"
).copy()

orders["purchase_ordinal_observed"] = (
    orders.groupby("user_id").cumcount() + 1
)
orders["purchase_group"] = np.where(
    orders["purchase_ordinal_observed"].eq(1),
    "Lần đầu quan sát",
    "Mua tiếp trong dữ liệu"
)

print(orders[[
    "user_id", "order_id",
    "purchase_ordinal_observed", "purchase_group"
]])

assert orders["purchase_ordinal_observed"].eq(1).sum() == 5
assert orders["purchase_ordinal_observed"].gt(1).sum() == 1
~~~

Trong dữ liệu mẫu:

- U01/O101, U02/O102, U03/O103, U05/O104, U06/O106 là **năm đơn đầu tiên quan sát được**, tổng **810.000 VND**.
- U02/O105 là **một đơn mua tiếp theo trong tập**, giá trị **180.000 VND**.

**Không dùng MAX của lịch sử tương lai khi tạo biến ở thời điểm quá khứ.** Nếu mục tiêu là xây dựng đặc trưng dự báo tại ngày 02/11, cần chỉ dùng các lần mua đã **xảy ra và có sẵn** trước thời điểm dự đoán. Nếu nguồn không có đủ lịch sử trước 01/11, chỉ nên gắn tên **“first observed”** hoặc phân nhóm “chưa xác định lịch sử trước kỳ” thay vì tuyên bố khách mới tuyệt đối.

### 6.4. Nhóm người dùng khác nhóm đơn hàng

Khi tính số khách mua, dùng **nunique(user_id)** trên tập orders. Trong ví dụ có **6 đơn** nhưng chỉ **5 người mua**, vì U02 có hai đơn. Nếu mục tiêu là nhóm người mua lại:

- **Ở grain đơn:** O105 là một đơn mua tiếp theo trong tập, O102 là đơn đầu tiên quan sát được.
- **Ở grain khách:** U02 là một khách có từ hai đơn trong tập. Nhóm khách mua lặp có **1 người**, không phải một tỷ lệ chắc chắn về tất cả khách hàng đã từng mua lại.

Một khách có thể thuộc nhiều nhóm đơn hàng trong cùng kỳ nếu giá trị các đơn khác nhau. **Không cộng số khách duy nhất của các nhóm tiền** rồi kết luận đó là số khách duy nhất toàn kỳ.

## 7. Từ biến dẫn xuất đến bảng phân tích và đối soát KPI

### 7.1. Đếm sự kiện theo ngày địa phương

~~~python
daily_events = (
    events.groupby("local_date", as_index=False)
          .agg(
              event_count=("event_id", "size"),
              views=("is_view", "sum"),
              carts=("is_cart", "sum"),
              purchases=("is_purchase", "sum"),
          )
          .sort_values("local_date")
)
print(daily_events)

assert daily_events["event_count"].tolist() == [2, 8, 5]
assert daily_events["views"].tolist() == [1, 3, 2]
assert daily_events["carts"].tolist() == [1, 2, 0]
assert daily_events["purchases"].tolist() == [0, 3, 3]
assert daily_events["event_count"].sum() == 15
~~~

| Ngày địa phương | Sự kiện | View | Add to cart | Purchase |
| --- | ---: | ---: | ---: | ---: |
| 01/11/2026 | 2 | 1 | 1 | 0 |
| 02/11/2026 | 8 | 3 | 2 | 3 |
| 03/11/2026 | 5 | 2 | 0 | 3 |
| **Tổng** | **15** | **6** | **3** | **6** |

Số purchase ngày 03 có thể lớn hơn số view cùng ngày, vì người dùng có thể tương tác ngày khác, mua nhiều lần hoặc có sự kiện chưa được ghi. **Không** lấy mua/view theo ngày rồi tự gọi đó là tỷ lệ chuyển đổi phễu. Phễu cần **đơn vị quan sát** (phiên hoặc người dùng), **thứ tự sự kiện** và **cửa sổ chuyển đổi** rõ ràng.

### 7.2. Tổng hợp tiền và số đơn đúng grain

~~~python
daily_orders = (
    orders.groupby("local_date", as_index=False)
          .agg(
              order_count=("order_id", "nunique"),
              revenue_vnd=("amount_vnd", "sum"),
          )
          .sort_values("local_date")
)

channel_orders = (
    orders.groupby("channel", as_index=False)
          .agg(
              order_count=("order_id", "nunique"),
              revenue_vnd=("amount_vnd", "sum"),
          )
          .sort_values("channel")
)

print(daily_orders)
print(channel_orders)

assert daily_orders["order_count"].tolist() == [3, 3]
assert daily_orders["revenue_vnd"].tolist() == [450_000, 540_000]
assert channel_orders["revenue_vnd"].sum() == 990_000
~~~

| Ngày mua địa phương | Số đơn | Giá trị đơn (VND) |
| --- | ---: | ---: |
| 02/11/2026 | 3 | 450.000 |
| 03/11/2026 | 3 | 540.000 |
| **Tổng** | **6** | **990.000** |

| Kênh của sự kiện mua | Số đơn | Giá trị đơn (VND) |
| --- | ---: | ---: |
| app | 3 | 560.000 |
| web | 3 | 430.000 |

Các bảng trên trả lời câu hỏi **phân bố đơn hàng đã quan sát**, không cho biết kênh nào có tỷ lệ chuyển đổi tốt hơn nếu thiếu mẫu số là số người hoặc phiên đủ điều kiện. Ngoài ra, ngày báo cáo **01/11 không có đơn mua** nên không xuất hiện ở bảng daily_orders; nếu cần biểu đồ liên tục các ngày, chỉ điền giá trị 0 cho ngày 01 sau khi xác nhận nguồn ngày đó đã đầy đủ.

### 7.3. Đối soát nhiều cách nhóm với tổng nguồn

~~~python
assert len(raw) == 16
assert len(events) == 15
assert orders["order_id"].nunique() == 6
assert orders["amount_vnd"].sum() == 990_000

assert daily_events["event_count"].sum() == len(events)
assert daily_events["purchases"].sum() == len(orders)

assert daily_orders["order_count"].sum() == len(orders)
assert daily_orders["revenue_vnd"].sum() == orders["amount_vnd"].sum()

assert channel_orders["order_count"].sum() == len(orders)
assert channel_orders["revenue_vnd"].sum() == orders["amount_vnd"].sum()

assert band_summary["order_count"].sum() == len(orders)
assert band_summary["revenue_vnd"].sum() == orders["amount_vnd"].sum()

print("PASS: số dòng, số đơn và tiền khớp giữa các bước.")
~~~

Vì các nhóm ngày, kênh và khoảng giá trị trong ví dụ **không chồng lắp**, việc cộng các nhóm giữ nguyên tổng. Với các chiều **chồng lắp** (chẳng hạn một đơn được gắn nhiều kênh marketing), cần quy tắc phân bổ doanh thu hoặc phân biệt rõ KPI “đơn có tiếp xúc” không cộng được như “đơn duy nhất”.

## 8. Dữ liệu đến muộn và rò rỉ thông tin tương lai

### 8.1. Cùng một sự kiện, hai câu hỏi thời gian khác nhau

Xét E12:

- **event_ts_utc:** 03/11/2026 01:20 UTC, tương ứng **03/11 08:20 tại Việt Nam**.
- **ingested_at_utc:** 04/11/2026 01:25 UTC, tương ứng **04/11 08:25 tại Việt Nam**.
- **Độ trễ:** 1 ngày 5 phút = **1.445 phút**.

Nếu dùng **local_date từ event time**, đơn O104 trị giá 60.000 VND thuộc doanh thu ngày **03/11**. Nhưng nếu tái dựng một báo cáo **đã có thể nhìn thấy ngay cuối ngày 03/11 theo giờ Việt Nam**, E12 **chưa tồn tại trong kho**.

### 8.2. Tái tạo báo cáo theo những gì kho đã biết

Giả sử chốt báo cáo tại **00:00 ngày 04/11 theo giờ Việt Nam**; dùng điều kiện ingested_at sớm hơn thời điểm đó:

~~~python
cutoff_utc = pd.Timestamp(
    "2026-11-04T00:00:00+07:00"
).tz_convert("UTC")

known_at_cutoff = events.loc[
    events["ingested_at_utc"] < cutoff_utc
].copy()

nov3_known_purchases = known_at_cutoff.loc[
    known_at_cutoff["is_purchase"]
    & known_at_cutoff["local_date"].eq(date(2026, 11, 3))
]

nov3_final_purchases = orders.loc[
    orders["local_date"].eq(date(2026, 11, 3))
]

assert nov3_known_purchases["order_id"].nunique() == 2
assert nov3_known_purchases["amount_vnd"].sum() == 480_000
assert nov3_final_purchases["order_id"].nunique() == 3
assert nov3_final_purchases["amount_vnd"].sum() == 540_000
~~~

Hai bức tranh khác nhau:

| Góc nhìn doanh thu ngày 03/11 | Số đơn | Giá trị (VND) |
| --- | ---: | ---: |
| **Dữ liệu đã đến kho trước 00:00 ngày 04/11 giờ VN** | 2 | 480.000 |
| **Dữ liệu lịch sử sau khi E12 được nạp bổ sung** | 3 | 540.000 |
| **Chênh lệch do E12 đến muộn** | 1 | 60.000 |

Chênh lệch không có nghĩa thị trường tạo thêm giao dịch vào ngày 04/11; đó là sự thay đổi **tính đầy đủ của dữ liệu ngày 03/11**. Trong một dashboard, nên công bố **data freshness**, thời điểm chốt và trạng thái backfill. Với mô hình dự báo, nếu xây đặc trưng **tại cuối 03/11**, không được sử dụng E12 nếu tại thời điểm ấy kho chưa biết nó; đây là một dạng **look-ahead leakage**.

### 8.3. Cờ giao dịch đã xảy ra khác cờ đã được biết

**is_purchase** chỉ phụ thuộc event_name của sự kiện. Nó không nói sự kiện có sẵn ở thời điểm ra quyết định hay chưa. Một cờ **available_by_cutoff** cần so sánh ingested_at với cutoff; nếu muốn tính đúng trạng thái dự đoán tại T, chỉ dùng biến dựa trên thông tin **có thể biết tại T** và đủ điều kiện về thời gian hiệu lực.

Đây là khác biệt giữa:

- **Phân tích lịch sử cuối cùng (hồi tố):** dùng dữ liệu đã được bổ sung, mô tả các sự kiện thực sự xảy ra trong kỳ.
- **Tái dựng báo cáo theo thời điểm quyết định:** chỉ dùng dữ liệu đã sẵn sàng trước T.

Không thay toàn bộ event time bằng ingest time chỉ để tránh chênh lệch; cách đúng là **lưu cả hai thời điểm** và chọn đúng trục theo câu hỏi.

## 9. Những lỗi thường gặp khi tạo biến

### 9.1. Cắt ngày UTC trước khi chuyển múi giờ

~~~python
# Sai nếu ngày kinh doanh được định nghĩa theo giờ Việt Nam:
events["wrong_report_date"] = events["event_ts_utc"].dt.date

# Đúng với định nghĩa trong bài:
events["report_date"] = (
    events["event_ts_utc"]
        .dt.tz_convert("Asia/Ho_Chi_Minh")
        .dt.date
)

e03 = events.loc[events["event_id"].eq("E03")].iloc[0]
assert e03["wrong_report_date"] == date(2026, 11, 1)
assert e03["report_date"] == date(2026, 11, 2)
~~~

Định nghĩa **ngày báo cáo** là một quyết định nghiệp vụ. Với công ty hoạt động đa quốc gia, có thể cần ngày của cửa hàng, thị trường, khách hàng hoặc múi giờ chuẩn công ty; không tự áp cùng một múi giờ cho mọi KPI.

### 9.2. Lấy giờ ingest làm giờ xảy ra hành vi

Một sự kiện đến chậm sẽ bị gán vào ngày/giờ ingest, sai khi phân tích thời điểm người dùng **thực sự hành động**. Chỉ dùng ingest timestamp khi đo pipeline, kiểm toán nạp dữ liệu hoặc tái dựng thông tin đã biết. Nếu đồng hồ ở thiết bị phát sự kiện không đáng tin, cần có bước đánh giá và hiệu chỉnh nguồn, không tự mặc định event_ts hoàn toàn đúng.

### 9.3. Cờ sai vì NULL bị biến thành False

Ví dụ phép so sánh amount_vnd >= 250.000 trên một giá trị NaN có thể trả False trong một số kiểu dữ liệu. Nhưng đối với **sự kiện view**, câu hỏi “đơn có giá trị lớn không?” **không áp dụng**; đối với **một purchase thiếu amount**, câu hỏi **chưa thể đánh giá**. Cần phân biệt **False**, **NA**, **not applicable**, và quy tắc ghi nhận ngoại lệ.

### 9.4. Đếm trùng từ sự kiện retry

Nếu chưa bỏ bản sao E15:

- raw có **16 dòng**, không phải 16 hành động logic.
- Cộng giá trị của mọi dòng purchase trong raw cho kết quả **1.290.000 VND**, vì O106 300.000 bị cộng hai lần.
- Đếm distinct event_id vẫn có thể ra 15, nhưng **SUM tiền vẫn sai**.

Không khử trùng theo số tiền: hai đơn khác nhau có thể cùng amount_vnd; không khử trùng theo user_id nếu một khách được phép có nhiều đơn.

### 9.5. Ngưỡng nhóm không có ý nghĩa hoặc không ổn định

Một phân nhóm như “nhỏ = dưới 100 nghìn” chỉ có ích khi đáp ứng mục đích: ưu đãi freeship, chi phí xử lý đơn, biên lợi nhuận hay phân tích AOV. Nếu mỗi tháng tự thay ngưỡng theo quantile mà không ghi lại phiên bản, so sánh “tỷ trọng nhóm lớn” qua các tháng trở nên khó hiểu vì **định nghĩa nhóm đã thay đổi**.

Không dùng thông tin cần dự báo để xác định nhóm đầu vào. Ví dụ phân nhóm “khách trung thành” từ tổng số đơn trong **cả năm** rồi dùng nhóm đó để dự báo hành vi **tháng Một** tạo biến biết trước tương lai. Hãy tính trạng thái khách theo lịch sử có sẵn **tính đến thời điểm dự báo**.

### 9.6. Nhầm nhóm tại event với nhóm tại khách hàng

Nếu U02 mua một đơn nhỏ và một đơn vừa, họ xuất hiện trong **hai nhóm đơn**. Đếm người mua duy nhất theo từng band rồi cộng các nhóm có thể cho tổng người lớn hơn số người thực tế. Khi tạo **nhóm khách hàng**, cần định nghĩa một quy tắc cấp khách, chẳng hạn band của đơn gần nhất tại thời điểm T, doanh thu 30 ngày gần nhất hoặc số lần mua tích lũy đến T, và bảo đảm **một dòng/khách** nếu KPI yêu cầu.

### 9.7. Một biến không có kiểm tra sau biến đổi

Sau mọi bước tạo biến, hãy kiểm tra:

- **Kiểu dữ liệu**: Date, datetime có timezone, boolean hoặc categorical có đúng không?
- **Giá trị thiếu**: phát sinh mới ở cột nào, có phải thiếu hợp lệ không?
- **Phạm vi và khóa**: số dòng, mã sự kiện/đơn duy nhất có thay đổi không?
- **Ranh giới**: ngày sát nửa đêm, phút 15 của SLA, mức tiền đúng 100.000 và 250.000.
- **Tổng và mẫu số**: số đơn, tổng tiền, số sự kiện trước/sau có còn khớp?
- **Thời điểm sẵn sàng**: biến có dùng dữ liệu sau thời điểm ra quyết định không?

## 10. Tạo bảng đặc trưng có hợp đồng rõ ràng

Một bảng đặc trưng dùng cho phân tích có thể lưu **metadata**:

| Tên biến | Grain | Công thức/quy tắc | Ràng buộc quan trọng |
| --- | --- | --- | --- |
| local_date | Sự kiện | event_ts_utc đổi sang Asia/Ho_Chi_Minh rồi lấy ngày. | Không lấy trực tiếp ngày UTC hoặc ngày ingest. |
| week_start | Sự kiện | Ngày thứ Hai đầu tuần chứa local_date. | Tuần có thể bắt đầu ở tháng/năm khác. |
| daypart | Sự kiện | Cắt local_hour theo [0,6), [6,12), [12,18), [18,24). | Ngưỡng giờ là quy ước nghiệp vụ có phiên bản. |
| is_purchase | Sự kiện | event_name = purchase_success. | Không tự đồng nghĩa với khách đã chuyển đổi trong phiên. |
| is_late | Sự kiện có đủ thời gian | latency_min > 15 phút. | Null/âm không được coi như đúng hạn. |
| order_value_band | Đơn hợp lệ | [0,100k), [100k,250k), [250k,∞). | Chỉ áp dụng khi biết tiền đơn; VND. |
| purchase_ordinal_observed | Đơn của khách | Thứ tự event_ts trong lịch sử đang xét. | Không gọi là lần mua đầu tiên toàn bộ nếu thiếu lịch sử. |
| available_by_cutoff | Sự kiện tại mốc T | ingested_at_utc trước T. | Tính ở thời điểm cụ thể; không dùng dữ liệu tương lai. |

Các bước biến đổi nên được **viết thành những hàm hoặc phép biến đổi có tên**, lưu phiên bản và kiểm tra trước khi xuất bảng. Ví dụ:

~~~python
def assert_order_feature_contract(order_df):
    assert order_df["order_id"].notna().all()
    assert order_df["order_id"].is_unique
    assert order_df["amount_vnd"].notna().all()
    assert order_df["amount_vnd"].ge(0).all()
    assert order_df["local_date"].notna().all()
    assert order_df["order_value_band"].notna().all()

assert_order_feature_contract(orders)

assert orders["order_value_band"].value_counts().sum() == 6
assert orders["purchase_group"].notna().all()
assert orders["amount_vnd"].sum() == 990_000
~~~

Hợp đồng này chỉ phản ánh **phạm vi của bài**. Trên dữ liệu thật, một đơn có thể có giá trị âm hợp lệ nếu bảng dùng để ghi hoàn tiền/điều chỉnh; khi đó phải thay đổi tên trường và quy tắc thay vì loại bừa những bản ghi bất thường.

## 11. Bài tập thực hành

### Bài A — Biến thời gian

Sử dụng bộ **16 dòng thô**, sau khi xử lý bản sao E15 còn **15 sự kiện**:

1. E01, E02 và E03 thuộc ngày nào theo UTC, ngày nào theo **giờ Việt Nam**?
2. E01 và E03 có cùng week_start không nếu tuần bắt đầu từ thứ Hai?
3. Bao nhiêu sự kiện logic thuộc nhóm cuối tuần? Bao nhiêu sự kiện thuộc khung Đêm, Sáng, Chiều, Tối theo định nghĩa ở mục 4?
4. Vì sao không nên nhóm đơn O104 theo ngày ingested_at nếu mục tiêu là doanh thu theo **ngày xảy ra mua**?

### Bài B — Cờ sự kiện và kiểm tra nguồn

1. Tính tổng số sự kiện view, cart, purchase sau khử trùng.
2. Với SLA 15 phút tính từ event_ts đến ingested_at, sự kiện nào trễ và độ trễ là bao nhiêu?
3. Nếu bỏ qua khử trùng E15 và SUM amount_vnd trên mọi dòng purchase, kết quả sai là bao nhiêu?
4. Với một dòng view không có order_id và amount_vnd, nên gắn cờ đơn lớn bằng False hay NA? Giải thích.

### Bài C — Nhóm giá trị và phân khúc mua

1. Áp dụng ba band tiền Nhỏ, Vừa, Lớn vào sáu đơn; tính số đơn và tổng tiền của mỗi band.
2. Đơn có giá trị đúng **100.000 VND** hoặc **250.000 VND** được xếp vào nhóm nào?
3. U02 có bao nhiêu đơn trong tập? Đơn nào là lần đầu quan sát, đơn nào là lần tiếp theo? Vì sao chưa thể gọi O102 là lần mua đầu tiên trong đời U02?
4. Có bao nhiêu khách mua khác nhau? Vì sao không được dùng số đơn thay thế số người mua?

### Bài D — Đối soát theo ngày và thời điểm biết dữ liệu

1. Tính số đơn và tổng giá trị đơn theo **local_date** ngày 02 và 03/11/2026.
2. Tính tổng theo kênh app và web; các nhóm có cộng lại đúng 990.000 VND không?
3. Nếu báo cáo chốt đúng **00:00 ngày 04/11 giờ Việt Nam**, đơn O104 đã đến kho chưa? Khi đó biết được bao nhiêu tiền từ các đơn phát sinh ngày 03?
4. Sau khi E12 được nạp, tổng ngày 03 thay đổi như thế nào? Nếu dùng để huấn luyện mô hình dự báo tại cuối 03/11, vì sao cần quan tâm?

### Bài E — Phát hiện định nghĩa biến sai

Một đồng nghiệp viết:

~~~python
# Ví dụ có vấn đề, KHÔNG dùng làm bảng phân tích cuối.
wrong = raw.copy()
wrong["event_ts_utc"] = pd.to_datetime(
    wrong["event_ts_utc"], utc=True
)
wrong["report_date"] = wrong["event_ts_utc"].dt.date
wrong["is_big_purchase"] = wrong["amount_vnd"].ge(250_000)
wrong["customer_is_returning"] = (
    wrong.groupby("user_id")["event_id"].transform("size") > 1
)
~~~

Hãy giải thích **ít nhất bốn vấn đề** và đề xuất cách sửa theo grain, múi giờ, điều kiện áp dụng và cửa sổ lịch sử.

### Tự đối chiếu

<details>
<summary>Đáp án và gợi ý</summary>

**Bài A:** E01 và E02 thuộc **01/11** cả theo UTC lẫn giờ Việt Nam; E03 thuộc **01/11 theo UTC** nhưng **02/11 theo giờ Việt Nam**. E01 có week_start **26/10/2026**; E03 có **02/11/2026**. Có **2 sự kiện cuối tuần**; theo khung giờ có **Đêm 1, Sáng 8, Chiều 0, Tối 6**. O104 phát sinh ngày 03 nhưng kho nhận ngày 04; dùng ngày ingest sẽ chuyển sai ngày hành vi.

**Bài B:** Sau khử trùng có **6 view, 3 cart, 6 purchase** (15 sự kiện). E12 trễ **1.445 phút**; các sự kiện khác không vượt 15 phút. Nếu không loại bản sao E15, tổng tiền sai là **1.290.000 VND**, thay vì 990.000 VND. Với view, cờ **is_high_value_order** nên là **NA/không áp dụng**, không phải False cho một đơn thực sự có giá trị nhỏ.

**Bài C:** Nhỏ: **2 đơn, 140.000 VND**; Vừa: **2 đơn, 300.000 VND**; Lớn: **2 đơn, 550.000 VND**. **100.000** vào Vừa, **250.000** vào Lớn vì khoảng trái đóng/phải mở. U02 có **O102** là đơn đầu tiên quan sát và **O105** là đơn mua tiếp theo; tập dữ liệu có thể thiếu giao dịch lịch sử trước 01/11. Có **5 khách mua** khác nhau nhưng **6 đơn**, vì U02 mua hai lần.

**Bài D:** Ngày 02/11 có **3 đơn, 450.000 VND**; ngày 03/11 có **3 đơn, 540.000 VND**. Web **430.000**, app **560.000**; tổng khớp **990.000 VND**. Khi chốt đúng 00:00 04/11 giờ Việt Nam, E12 **chưa được ingest**: kho mới biết **2 đơn, 480.000 VND** của ngày 03. Sau khi nạp bổ sung, tăng **60.000 VND** thành 540.000 VND. Dùng E12 để mô phỏng quyết định ngay cuối 03/11 là dùng thông tin **chưa có tại thời điểm đó**, gây rò rỉ dữ liệu tương lai.

**Bài E:** Có ít nhất bốn vấn đề: (1) Dữ liệu **raw còn bản sao E15**, nên số tiền và số sự kiện có thể bị nhân; (2) report_date đang cắt theo **UTC**, không theo ngày địa phương đã định; (3) is_big_purchase trả False cho dòng không phải mua hoặc thiếu tiền thay vì **NA/không thể đánh giá**; (4) customer_is_returning đang đếm **số sự kiện**, không đếm **số đơn mua**, nên một người xem/giỏ nhiều lần cũng bị gọi là “khách mua lại”; (5) biến theo **toàn bộ tập dữ liệu** có thể dùng sự kiện tương lai khi áp dụng vào một kỳ quá khứ. Cần khử trùng theo event_id đã xác minh, đổi timezone trước khi cắt ngày, chỉ tính cờ trên purchase hợp lệ, xác định thứ tự các đơn theo event time và giới hạn dữ liệu theo thời điểm có thể biết.

</details>

## Ghi nhớ

- **Biến thời gian** phải được tạo trên **event time đã đổi sang múi giờ nghiệp vụ** nếu mục tiêu là phân tích thời điểm hành vi. Giữ ingest time riêng để biết dữ liệu đến lúc nào.
- **Cờ sự kiện** được định nghĩa tại một grain và một điều kiện cụ thể. True, False và NA có thể mang ba ý nghĩa khác nhau; sự kiện không phải mua không tự trở thành đơn giá trị thấp.
- **Nhóm nghiệp vụ** cần ngưỡng, ranh giới, đơn vị tiền, phiên bản và mục đích sử dụng rõ ràng. Không gọi “khách mới” chỉ vì đó là lần mua đầu tiên trong một tập lịch sử thiếu.
- **Khử trùng đúng khóa** và kiểm tra số dòng/số đơn/tổng tiền trước khi tổng hợp; COUNT DISTINCT không tự sửa phép SUM trên dữ liệu lặp.
- **Không để thông tin đến muộn hoặc từ tương lai chảy ngược** vào biến dùng cho quyết định tại thời điểm T.

Trước khi đưa một biến mới vào dashboard, mô hình hoặc báo cáo, hãy hỏi: **“Biến này nói về đối tượng nào, tại thời điểm nào, dựa trên dữ liệu đã biết khi nào, và có quy tắc nghiệp vụ nào chứng minh cách nhóm là đúng?”**
