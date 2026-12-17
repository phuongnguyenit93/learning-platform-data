# Chọn size, count hoặc nunique để tính mẫu số theo nhóm

## 1. Vấn đề cốt lõi: mẫu số đang đếm cái gì?

Trong **Data Analytics**, một phép chia tưởng đơn giản như “số khách chuyển đổi / số khách truy cập” có thể cho kết quả sai nếu **tử số và mẫu số không cùng đơn vị quan sát**. Với pandas, ba hàm thường gặp là **size**, **count** và **nunique**. Chúng đều có thể cho ra số nguyên khi GroupBy, nhưng trả lời **ba câu hỏi khác nhau**:

- **size:** có bao nhiêu **dòng** thuộc nhóm, kể cả dòng có giá trị thiếu?
- **count:** một **cột cụ thể** có bao nhiêu giá trị **không thiếu** trong nhóm?
- **nunique:** một **cột cụ thể** có bao nhiêu giá trị **phân biệt** trong nhóm, mặc định bỏ qua giá trị thiếu?

Ví dụ, một người có thể tạo ba sự kiện ứng dụng, thực hiện hai checkout nhưng chỉ là **một người dùng**. Nếu muốn đo tỷ lệ người dùng hoàn tất mua, đếm dòng sự kiện bằng size thay cho đếm người dùng bằng nunique sẽ làm mẫu số sai. Ngược lại, nếu muốn đo tỷ lệ sự kiện thiếu mã người dùng, dùng count(user_id) làm mẫu số sẽ vô tình bỏ chính những dòng thiếu cần phát hiện.

Bài học này hướng tới việc dùng **pandas/NumPy để khám phá dữ liệu và xây chỉ số kinh doanh đúng grain**, qua đó hỗ trợ kiểm định, phân khúc, phân tích thử nghiệm, dự báo và đưa ra khuyến nghị có căn cứ.

Sau bài học, bạn cần có khả năng:

1. Giải thích sự khác biệt của size, count và nunique đối với giá trị trùng, NULL/NaN và nhóm có khóa NULL.
2. Chọn **mẫu số nghiệp vụ** dựa trên câu hỏi cần trả lời, không dựa trên hàm nào cho kết quả “đẹp”.
3. Viết **groupby(...).agg(...)** tạo nhiều phép đo trong cùng một bảng.
4. Chuẩn hóa grain từ bảng sự kiện sang checkout hoặc người dùng trước khi tính tỷ lệ.
5. Kiểm tra các tỷ lệ khi lọc dữ liệu, ghép bảng, phân khúc và tổng hợp lại.

## 2. Ba phép đếm: định nghĩa chính xác

Giả sử dữ liệu có các cột **channel, event_id, user_id, checkout_id**. Một nhóm là tất cả dòng có cùng channel.

| Phép tính pandas | Đếm gì? | Giá trị thiếu ở cột được đếm | Giá trị trùng ở cột được đếm | Ví dụ câu hỏi |
| --- | --- | --- | --- | --- |
| **GroupBy.size()** | Số **dòng** của nhóm | Vẫn tính dòng | Mỗi dòng tính một lần | Có bao nhiêu sự kiện được ghi? |
| **GroupBy['user_id'].count()** | Số dòng có user_id **không thiếu** | Bỏ dòng thiếu user_id khỏi số đếm | Vẫn đếm các lần xuất hiện lặp | Có bao nhiêu sự kiện gắn được ID người dùng? |
| **GroupBy['user_id'].nunique()** | Số user_id **khác nhau** | Mặc định bỏ NA | Cùng ID tính một lần trong mỗi nhóm | Có bao nhiêu người dùng nhận diện được? |

Về mặt công thức, với nhóm \(g\) có \(n_g\) dòng và trường \(x_i\):

\[
\begin{aligned}
\operatorname{size}(g)&=n_g,\\
\operatorname{count}(x\mid g)&=\sum_{i\in g}\mathbf{1}\{x_i\ \text{không thiếu}\},\\
\operatorname{nunique}(x\mid g)&=\left|\{x_i:i\in g,\ x_i\ \text{không thiếu}\}\right|.
\end{aligned}
\]

Do đó, trên cùng một cột và cùng nhóm thông thường:

\[
0\leq\operatorname{nunique}(x\mid g)
\leq\operatorname{count}(x\mid g)
\leq\operatorname{size}(g).
\]

**Chú ý:** size không nhận tên cột; count và nunique phải nói rõ đang đếm **cột nào**. Nếu gọi **DataFrameGroupBy.count()**, pandas trả về số giá trị không thiếu **cho từng cột**, không phải số dòng chung của nhóm.

### Một vài bẫy về giá trị “thiếu”

- Giá trị số **0** vẫn được tính bởi count và có thể là một giá trị phân biệt của nunique; 0 **không phải** NaN.
- Chuỗi rỗng **""** và chuỗi chỉ có khoảng trắng thường **không tự được coi là NA**; cần chuẩn hóa theo hợp đồng dữ liệu nếu chúng biểu diễn thiếu.
- **None, numpy.nan và pandas.NA** thường được nhận diện là thiếu trong các cột tương ứng. Mức độ hỗ trợ phụ thuộc kiểu dữ liệu; nên kiểm tra bằng **isna()**.
- Với **nunique(dropna=False)**, NA được tính là **một giá trị phân biệt** trong nhóm. Điều đó không có nghĩa nhiều dòng user_id thiếu cùng thuộc **một khách hàng thật**.
- **groupby(..., dropna=False)** kiểm soát việc giữ **nhóm có khóa NA**, khác hoàn toàn với tham số **nunique(dropna=False)** kiểm soát giá trị NA **bên trong một nhóm**.

## 3. Bộ dữ liệu xuyên suốt: 17 event, nhiều checkout và khách trùng kênh

Giả sử một nền tảng đặt thuê ghi lại event khi khách bắt đầu checkout, đặt thuê thành công hoặc thanh toán thất bại. Bộ dữ liệu **giả định để học**, không phải dữ liệu thực của một công ty:

| Event ID | Channel | User ID | Checkout ID | Event type |
| --- | --- | --- | --- | --- |
| E01 | App | U01 | K01 | checkout_started |
| E02 | App | U01 | K01 | booking_confirmed |
| E03 | App | U01 | K02 | checkout_started |
| E04 | App | U02 | K03 | checkout_started |
| E05 | App | U02 | K03 | booking_confirmed |
| E06 | App | U03 | K04 | checkout_started |
| E07 | App | *NULL* | K05 | checkout_started |
| E08 | App | U03 | K04 | payment_failed |
| E09 | Web | U01 | K06 | checkout_started |
| E10 | Web | U01 | K06 | booking_confirmed |
| E11 | Web | U01 | K07 | checkout_started |
| E12 | Web | U05 | K08 | checkout_started |
| E13 | Web | U06 | K09 | checkout_started |
| E14 | Web | U06 | K09 | booking_confirmed |
| E15 | Web | *NULL* | K10 | checkout_started |
| E16 | Web | U06 | K09 | booking_confirmed |
| E17 | *NULL* | U07 | K11 | checkout_started |

Các giả định nghiệp vụ được công bố:

- **Mỗi event_id là một dòng thông điệp**; E14 và E16 là hai thông điệp xác nhận cùng **checkout K09**, có thể đến từ cơ chế gửi lại. Chúng **không** phải hai booking độc lập.
- **checkout_id ổn định và duy nhất cho một checkout**; channel của cùng một checkout không đổi. Mỗi checkout trong ví dụ đều có checkout_started và đã qua thời hạn chờ hoàn tất cần thiết.
- **user_id có thể thiếu** với checkout của khách chưa nhận diện; không tự coi tất cả NA là một người.
- **U01 xuất hiện ở cả App và Web**, mỗi channel có checkout khác nhau. Vì vậy tổng người dùng duy nhất theo channel có thể lớn hơn số người dùng duy nhất toàn nền tảng.
- Sự kiện **booking_confirmed** xác nhận checkout đã hoàn tất theo định nghĩa ví dụ; payment_failed không đồng nghĩa checkout chắc chắn không thể được xác nhận sau đó.
- Bảng này **đang ở grain một dòng/event**, không phải một dòng/checkout hoặc một dòng/khách.

Với cùng bảng dữ liệu, có ít nhất ba câu hỏi hợp lý nhưng khác mẫu số:

1. **Tỷ lệ event có user_id:** số event gắn được user_id / tổng event. Mẫu số đếm bằng size.
2. **Số khách nhận diện được theo channel:** đếm các giá trị user_id phân biệt bằng nunique.
3. **Tỷ lệ checkout hoàn tất:** số checkout duy nhất từng xác nhận / số checkout hợp lệ. Phải về **grain checkout**, không chia số event booking_confirmed cho số event bất kỳ.

## 4. Khám phá size, count và nunique trong pandas

Đoạn Python dưới đây tự tạo bộ dữ liệu ở mục 3. Có thể dùng trong notebook với **pandas**; các phép kiểm tra được viết để người học tự chạy khi thực hành. Trong tài liệu này, mã là **minh họa**, không có tuyên bố đã được chạy trên một hệ thống thực tế.

~~~python
import pandas as pd

records = [
    ("E01", "App", "U01", "K01", "checkout_started"),
    ("E02", "App", "U01", "K01", "booking_confirmed"),
    ("E03", "App", "U01", "K02", "checkout_started"),
    ("E04", "App", "U02", "K03", "checkout_started"),
    ("E05", "App", "U02", "K03", "booking_confirmed"),
    ("E06", "App", "U03", "K04", "checkout_started"),
    ("E07", "App", None,  "K05", "checkout_started"),
    ("E08", "App", "U03", "K04", "payment_failed"),
    ("E09", "Web", "U01", "K06", "checkout_started"),
    ("E10", "Web", "U01", "K06", "booking_confirmed"),
    ("E11", "Web", "U01", "K07", "checkout_started"),
    ("E12", "Web", "U05", "K08", "checkout_started"),
    ("E13", "Web", "U06", "K09", "checkout_started"),
    ("E14", "Web", "U06", "K09", "booking_confirmed"),
    ("E15", "Web", None,  "K10", "checkout_started"),
    ("E16", "Web", "U06", "K09", "booking_confirmed"),
    ("E17", None,  "U07", "K11", "checkout_started"),
]

events = pd.DataFrame(
    records,
    columns=["event_id", "channel", "user_id", "checkout_id", "event_type"],
)
events["channel"] = events["channel"].astype("string")
events["user_id"] = events["user_id"].astype("string")

assert len(events) == 17
assert events["event_id"].is_unique
assert events["checkout_id"].nunique() == 11
assert events["user_id"].nunique() == 6

profile = (
    events.groupby("channel", dropna=False)
    .agg(
        event_rows=("event_id", "size"),
        identified_events=("user_id", "count"),
        unique_users=("user_id", "nunique"),
        nonmissing_checkout_rows=("checkout_id", "count"),
        unique_checkouts=("checkout_id", "nunique"),
        confirmed_event_rows=(
            "event_type", lambda s: s.eq("booking_confirmed").sum()
        ),
    )
)
profile["missing_user_rows"] = (
    profile["event_rows"] - profile["identified_events"]
)
profile["missing_user_pct"] = (
    100 * profile["missing_user_rows"] / profile["event_rows"]
).round(2)
print(profile)
~~~

**Kết quả kỳ vọng:**

| Channel | event_rows: size | identified_events: count(user_id) | unique_users: nunique(user_id) | unique_checkouts | confirmed_event_rows | missing_user_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| App | **8** | **7** | **3** | **5** | **2** | **12,50%** |
| Web | **8** | **7** | **3** | **5** | **3** | **12,50%** |
| *NULL* | **1** | **1** | **1** | **1** | **0** | **0,00%** |
| **Tổng theo dòng** | **17** | **15** | *Không cộng trực tiếp* | **11** | **5** | **2/17 = 11,76%** |

App và Web đều có 8 **event**, nhưng mỗi nhóm chỉ có 3 **user_id duy nhất nhận diện được** và 5 **checkout duy nhất**. Trong Web, có **3 event booking_confirmed** nhưng chỉ **2 checkout thành công** (K06 và K09). Việc đếm event xác nhận sẽ phóng đại số lượt hoàn tất nếu một trạng thái được phát lại.

**Chú ý về dòng “Tổng”:** số event và số event thiếu user_id có thể cộng qua những nhóm channel loại trừ nhau. Nhưng **3 người App + 3 người Web + 1 người ở channel chưa biết = 7 lượt người theo nhóm**, trong khi chỉ có **6 user_id duy nhất toàn bảng** vì U01 có mặt ở hai kênh. Vì vậy, tổng global phải tính lại bằng nunique trên **toàn bộ** dữ liệu, không cộng unique theo các phân khúc chồng lấn về thành viên.

## 5. Size: mẫu số khi mỗi dòng là một đối tượng quan sát

Với **một dòng trên mỗi sự kiện**, size chính là số sự kiện. Với **một dòng trên mỗi checkout**, size có thể là số checkout. Như vậy size không tự hiểu nghiệp vụ: **nó đếm grain của bảng hiện tại**.

Một phép đo chất lượng dữ liệu điển hình là tỷ lệ thiếu user_id:

\[
\text{Missing User ID Rate}_g
=\frac{\text{số event thiếu user\_id trong nhóm }g}
{\text{tổng số event trong nhóm }g}\times100\%.
\]

Trong ví dụ: App có 1/8 = **12,5%**; Web có 1/8 = **12,5%**; toàn bộ có 2/17 = **11,76%**. Nếu dùng count(user_id) cho mẫu số, chính hai event thiếu sẽ bị loại và không còn là tỷ lệ thiếu trên toàn bộ event.

~~~python
size_by_channel = events.groupby("channel", dropna=False).size()
count_by_channel = (
    events.groupby("channel", dropna=False)["user_id"].count()
)
missing_pct = (
    100 * (size_by_channel - count_by_channel) / size_by_channel
)

assert size_by_channel.loc["App"] == 8
assert count_by_channel.loc["App"] == 7
assert round(missing_pct.loc["App"], 2) == 12.50
~~~

**Khi size là lựa chọn đúng:** số dòng/event, số lần thử thanh toán (sau khi đảm bảo một dòng/attempt), số checkout sau khi chuẩn hóa một dòng/checkout, số khách trong bảng một dòng/khách. **Khi size không đúng:** dữ liệu event nhiều dòng/checkout nhưng câu hỏi là số checkout, hoặc dữ liệu JOIN bị nhân dòng.

## 6. Count: mẫu số của các giá trị thực sự quan sát được

Count đếm các giá trị **không NA** ở **một cột đã chọn**. Nó hữu ích khi chỉ số được định nghĩa trên các bản ghi có giá trị quan sát được, ví dụ: **trung bình giá trị khảo sát trên các phản hồi hợp lệ**.

Ví dụ nhỏ:

| Channel | amount_vnd |
| --- | ---: |
| App | 0 |
| App | NULL |
| App | 200.000 |
| Web | 100.000 |
| Web | NULL |

- **App:** size = 3 dòng, count(amount_vnd) = 2, nunique(amount_vnd) = 2. **Số 0 được tính** là giá trị đã biết.
- **Web:** size = 2, count(amount_vnd) = 1, nunique(amount_vnd) = 1.

~~~python
amounts = pd.DataFrame({
    "channel": ["App", "App", "App", "Web", "Web"],
    "amount_vnd": [0, None, 200000, 100000, None],
})

amount_profile = amounts.groupby("channel").agg(
    rows=("amount_vnd", "size"),
    observed_amounts=("amount_vnd", "count"),
    distinct_observed_amounts=("amount_vnd", "nunique"),
    mean_observed=("amount_vnd", "mean"),
)
print(amount_profile)
# App: rows=3, observed_amounts=2, mean_observed=100000
# Web: rows=2, observed_amounts=1, mean_observed=100000
~~~

Hàm mean mặc định bỏ qua giá trị thiếu, nên trung bình App được tính trên **2 số có mặt**, không phải 3 dòng. Khi báo cáo, phải nói rõ số quan sát thực tế (**n=2**), vì mức thiếu có thể liên quan đến loại giao dịch hoặc kết quả cần phân tích.

**Không dùng count để suy ra số khách hàng** nếu một khách xuất hiện nhiều dòng: count(user_id) có thể bằng 7 nhưng chỉ có 3 user_id phân biệt. Tương tự, count của trường tiền đo số giá trị tiền được quan sát, không đo tổng số checkout khi tiền còn thiếu.

## 7. Nunique: đếm thực thể duy nhất, nhưng phải chọn đúng ID

Để đếm khách hàng nhận diện được theo channel, dùng:

~~~python
unique_users_by_channel = (
    events.groupby("channel", dropna=False)["user_id"].nunique()
)
overall_unique_users = events["user_id"].nunique()

assert unique_users_by_channel.loc["App"] == 3
assert unique_users_by_channel.loc["Web"] == 3
assert overall_unique_users == 6
~~~

**Cột ID quyết định ý nghĩa phép đếm:**

- nunique(user_id) trả lời có bao nhiêu người dùng **nhận diện được**.
- nunique(checkout_id) trả lời có bao nhiêu quy trình checkout khác nhau.
- nunique(order_id) trả lời có bao nhiêu đơn đặt hàng khác nhau **nếu** order_id ổn định và đúng grain nghiệp vụ.
- nunique(event_id) trả lời có bao nhiêu mã event; nó không đồng nghĩa số checkout hoặc số khách.

**Nunique không tự sửa dữ liệu định danh.** Nếu một người có hai user_id, hai ID sẽ được đếm là hai người. Ngược lại, khách vãng lai có user_id NULL không thể được tự coi là một người duy nhất. Cần có chính sách identity stitching, định nghĩa phiên, kiểm tra quyền riêng tư và mức bao phủ dữ liệu trước khi dùng số người dùng như một sự thật kinh doanh.

### Hai loại dropna hoàn toàn khác nhau

~~~python
# Giữ hay bỏ nhóm có CHANNEL bị NA:
events.groupby("channel").size()                 # Mặc định bỏ nhóm NA
events.groupby("channel", dropna=False).size()   # Giữ nhóm NA: 1 event

# Có coi USER_ID bị NA là một loại giá trị phân biệt hay không:
events.groupby("channel", dropna=False)["user_id"].nunique()
events.groupby("channel", dropna=False)["user_id"].nunique(dropna=False)
~~~

Với App, nunique(user_id) mặc định bằng **3**; nunique(dropna=False) sẽ bằng **4**, bởi NA được tính như **một giá trị/nhãn phân biệt**. Con số 4 **không có nghĩa đã nhận diện bốn người thật**: chỉ cho biết trong nhóm có ba ID được biết và một trạng thái thiếu ID. Với phân tích chất lượng hoặc phân bố danh mục, việc coi NA là một danh mục có thể hợp lý; với **số khách thật**, thường không hợp lý.

## 8. Tính tỷ lệ chuyển đổi: phải trở về grain checkout

Giờ câu hỏi thay đổi thành: **“Trong những checkout được bắt đầu, bao nhiêu phần trăm được xác nhận đặt thuê?”** Mẫu số nghiệp vụ là checkout hợp lệ **duy nhất**, không phải event và cũng không phải người dùng.

Trong ví dụ, mỗi checkout có đúng một sự kiện bắt đầu và đã đủ thời gian quan sát. Quy ước:

\[
\text{Checkout Conversion}_g
=\frac{\#\{\text{checkout thuộc nhóm }g\text{ có booking\_confirmed}\}}
{\#\{\text{checkout hợp lệ thuộc nhóm }g\}}\times100\%.
\]

Nếu dùng COUNT của event xác nhận / size của toàn bộ event:

- App: 2 / 8 = **25%** — sai mẫu số vì 8 là số **event**.
- Web: 3 / 8 = **37,5%** — vừa sai mẫu số, vừa đếm lặp xác nhận K09.

**Cách đúng:** tạo **một dòng mỗi checkout**, sau đó gắn cờ xác nhận 0/1 và tổng hợp theo channel.

~~~python
# Tiếp tục dùng DataFrame events ở mục 4.
# Kiểm tra trước: cùng checkout không được có nhiều channel.
channel_counts_per_checkout = (
    events.groupby("checkout_id")["channel"].nunique(dropna=False)
)
assert channel_counts_per_checkout.le(1).all()

# Đơn vị đầu ra: 1 dòng / checkout_id.
checkouts = (
    events.groupby(["checkout_id", "channel"], dropna=False, as_index=False)
    .agg(
        event_rows=("event_id", "size"),
        has_start=("event_type", lambda s: s.eq("checkout_started").any()),
        confirmed=("event_type", lambda s: s.eq("booking_confirmed").any()),
    )
)

assert checkouts["checkout_id"].is_unique
assert len(checkouts) == 11
assert checkouts["has_start"].all()

eligible = checkouts.loc[checkouts["has_start"]].copy()
conversion = (
    eligible.groupby("channel", dropna=False)
    .agg(
        started_checkouts=("checkout_id", "size"),
        confirmed_checkouts=("confirmed", "sum"),
    )
)
conversion["conversion_pct"] = (
    100 * conversion["confirmed_checkouts"]
    / conversion["started_checkouts"]
).round(2)

assert conversion.loc["App", "started_checkouts"] == 5
assert conversion.loc["App", "confirmed_checkouts"] == 2
assert conversion.loc["Web", "started_checkouts"] == 5
assert conversion.loc["Web", "confirmed_checkouts"] == 2
assert eligible["confirmed"].sum() == 4
print(conversion)
~~~

**Kết quả đúng:**

| Channel | Checkout hợp lệ (mẫu số) | Checkout confirmed (tử số) | Conversion |
| --- | ---: | ---: | ---: |
| App | 5 | 2 | **40%** |
| Web | 5 | 2 | **40%** |
| *NULL* | 1 | 0 | **0%** |
| **Toàn bộ** | **11** | **4** | **36,36%** |

Ở đây có thể dùng **size** làm mẫu số *sau khi* bảng được đưa về một dòng mỗi checkout. Cũng có thể dùng **nunique(checkout_id)** nếu vẫn giữ nhiều dòng/event nhưng đã có cách đúng để tạo tử số theo checkout. Cách chuẩn hóa một dòng/checkout thường dễ kiểm tra hơn, nhất là khi kết hợp nhiều điều kiện nghiệp vụ.

**Đừng tính mức chuyển đổi bằng trung bình số event có nhãn confirmed**. Một checkout càng có nhiều event trạng thái, trọng số của nó trong bảng event càng lớn, tạo kết quả lệch.

### Nếu một checkout có nhiều trạng thái hoặc chưa đủ thời gian

Mã trên chỉ phù hợp với giả định mỗi checkout đã qua **cửa sổ theo dõi** và booking_confirmed là tín hiệu hợp lệ. Trong hệ thống thật cần kiểm tra:

- Phân biệt checkout mới bắt đầu và checkout đã đủ 24 giờ/7 ngày để xác định outcome.
- Tách thử lại thanh toán với booking thành công; có thể có nhiều payment attempt.
- Xác định trường hợp hủy/hoàn tiền: “từng confirmed”, “đang hiệu lực”, “hoàn tất sử dụng” là các metric khác nhau.
- Kiểm tra event đến muộn, trạng thái cập nhật và việc trùng checkout_id xuyên kênh.
- Nếu có sự kiện không chứa checkout_id, **không thể** tự khắc phục bằng cách dùng size hay nunique trên các event còn lại; cần đối soát nguồn hoặc báo giới hạn.

## 9. Muốn đo tỷ lệ khách hàng có checkout thành công thì sao?

Đây là **một câu hỏi khác** với tỷ lệ checkout. Mẫu số là **người dùng có ID được nhận diện và có ít nhất một checkout hợp lệ**. Tử số là **người dùng trong mẫu đó có ít nhất một checkout confirmed**, dù họ hoàn tất bao nhiêu lần.

Trước hết, xác định user_id ổn định trong từng checkout. Trong ví dụ, mọi dòng của một checkout đều gắn cùng user_id (hoặc đều thiếu). Việc lấy duy nhất từ bảng event này được phép **sau khi đã kiểm tra quy tắc đó**:

~~~python
identity_cardinality = (
    events.groupby("checkout_id")["user_id"].nunique(dropna=False)
)
assert identity_cardinality.eq(1).all()

checkout_user = events[["checkout_id", "user_id"]].drop_duplicates()
assert checkout_user["checkout_id"].is_unique

customer_checkouts = eligible.merge(
    checkout_user, on="checkout_id", how="left", validate="one_to_one"
)
known_customers = customer_checkouts.loc[
    customer_checkouts["user_id"].notna()
].copy()

# Grain đầu tiên: một dòng cho mỗi channel x user_id.
user_channel = (
    known_customers.groupby(
        ["channel", "user_id"], dropna=False, as_index=False
    )
    .agg(any_confirmed=("confirmed", "max"))
)

user_segment_rates = (
    user_channel.groupby("channel", dropna=False)
    .agg(
        identifiable_users=("user_id", "size"),
        users_with_confirmation=("any_confirmed", "sum"),
    )
)
user_segment_rates["user_conversion_pct"] = (
    100 * user_segment_rates["users_with_confirmation"]
    / user_segment_rates["identifiable_users"]
).round(2)

# Grain toàn nền tảng: một dòng cho mỗi người, không phân biệt channel.
global_users = known_customers.groupby("user_id").agg(
    any_confirmed=("confirmed", "max")
)
global_identifiable_users = len(global_users)
global_confirmed_users = int(global_users["any_confirmed"].sum())

assert global_identifiable_users == 6
assert global_confirmed_users == 3
assert user_segment_rates.loc["App", "identifiable_users"] == 3
assert user_segment_rates.loc["Web", "identifiable_users"] == 3
print(user_segment_rates)
print("Global identifiable-user conversion:", 3 / 6)
~~~

**Kết quả phân khúc theo user_id nhận diện được:**

| Channel | Người dùng nhận diện được có checkout | Người có ít nhất một checkout confirmed | Tỷ lệ |
| --- | ---: | ---: | ---: |
| App | 3 | 2 | **66,67%** |
| Web | 3 | 2 | **66,67%** |
| *NULL* | 1 | 0 | **0%** |

**Tỷ lệ toàn nền tảng là 3/6 = 50%**, không phải 4/7 = 57,14% khi cộng tử và mẫu của các channel, bởi **U01 xuất hiện ở App và Web**. Vì vậy, **nunique không có tính cộng dồn qua các nhóm có thành viên chồng lấn**.

Ngoài ra, những checkout thiếu user_id **K05 và K10 không nằm trong tỷ lệ của người dùng nhận diện được**. Nếu việc thiếu ID không ngẫu nhiên, tỷ lệ này có thể không đại diện cho tất cả người mua; phải báo tỷ lệ coverage và kiểm tra nhóm khách vãng lai.

## 10. Khi nào size, count và nunique phù hợp làm mẫu số?

| Câu hỏi kinh doanh hoặc dữ liệu | Grain cần đếm | Hàm phù hợp | Điều kiện/giới hạn |
| --- | --- | --- | --- |
| Bao nhiêu event được ghi theo ngày? | Một dòng/event | **size** | Không nhầm event retry với thao tác nghiệp vụ duy nhất |
| Tỷ lệ event bị thiếu user_id? | Một dòng/event | **size** làm mẫu số, count(user_id) để suy số có mặt | Chuẩn hóa chuỗi rỗng nếu chúng là giá trị thiếu |
| Có bao nhiêu giá trị amount được quan sát? | Dòng có amount không NA | **count(amount)** | Số 0 vẫn được tính; đây không phải số giao dịch nếu một giao dịch nhiều dòng |
| Bao nhiêu checkout bắt đầu theo channel? | Một dòng/checkout hoặc ID checkout duy nhất | **size** sau chuẩn hóa, hoặc **nunique(checkout_id)** | Phải định nghĩa checkout đủ điều kiện và kiểm tra NULL/trùng ID |
| Bao nhiêu người dùng đã hoạt động theo channel? | Người dùng duy nhất | **nunique(user_id)** | ID thiếu/đổi, cross-channel, bot, gộp danh tính |
| Tỷ lệ checkout confirmed? | Checkout đủ điều kiện | size của bảng checkout một dòng/ID | Tử số phải là checkout có cờ confirmed; không đếm event xác nhận |
| Tỷ lệ khách có ít nhất một checkout confirmed? | Người dùng có ID nhận diện được | size của bảng một dòng/user, hoặc nunique(user_id) | Gộp khách xuyên checkout; xác định cách xử lý khách chưa nhận diện |
| Trung bình điểm khảo sát đã trả lời? | Phản hồi hợp lệ của biến điểm | **count(score)** là số quan sát có mặt | Kiểm tra chọn mẫu: người không trả lời có thể khác người trả lời |
| Tỷ lệ lỗi theo từng lần thanh toán? | Payment attempt duy nhất | size sau chuẩn hóa attempt_id | Một checkout có nhiều attempt; cần định nghĩa lỗi theo attempt |

**Nguyên tắc chung:** hãy trả lời câu hỏi **“mỗi đơn vị được quyền xuất hiện bao nhiêu lần trong mẫu số?”** trước khi lựa chọn hàm. Không có một hàm nào “đúng nhất” cho tất cả các tỷ lệ.

## 11. Những điểm nâng cao trong pandas dễ khiến số liệu đổi ngầm

### 11.1. GroupBy mặc định có thể bỏ nhóm có khóa NA

~~~python
by_channel_default = events.groupby("channel").size()
by_channel_with_na = events.groupby("channel", dropna=False).size()

assert by_channel_default.sum() == 16
assert by_channel_with_na.sum() == 17
~~~

Đối với báo cáo phân khúc, mất một nhóm **UNKNOWN channel** có thể khiến tổng không khớp. Nếu không muốn đưa nhóm ấy vào KPI, hãy **loại có chủ đích và báo số lượng bị loại**, thay vì bỏ im lặng.

### 11.2. Trọng số dòng và lỗi nhân dòng do JOIN

Giả sử bảng checkout một dòng/ID được nối với bảng payment_attempt nhiều dòng/checkout. Sau JOIN, size đo **số hàng kết quả**, không còn đo số checkout. count(checkout_id) cũng tăng tương ứng; chỉ nunique(checkout_id) còn cho số ID khác nhau nếu không bị mất khóa, nhưng **SUM(amount)** vẫn có thể bị nhân lên.

Cách an toàn là tạo bảng attempt một dòng/checkout với các chỉ số đã tổng hợp, sau đó JOIN có kiểm tra validate="one_to_one" hoặc "one_to_many" đúng chiều. Kiểm tra số hàng trước/sau và tỷ lệ khóa không khớp.

### 11.3. Zero, NA và chuỗi rỗng không đồng nghĩa

~~~python
s = pd.Series([0, None, "", " ", 2])

assert len(s) == 5
assert s.count() == 4          # Chỉ None bị coi là NA ngay lúc này
assert s.nunique() == 4        # 0, "", " ", 2

# Nếu chuỗi rỗng/whitespace là mã thiếu theo hợp đồng dữ liệu:
normalized = s.astype("string").str.strip().replace("", pd.NA)
assert normalized.count() == 2  # Các giá trị 0 và 2
~~~

Với cột được chuẩn hóa thành chuỗi, giá trị 0 trở thành chuỗi **"0"** nhưng vẫn **được quan sát**. Chỉ thực hiện chuyển kiểu và thay thế mã thiếu khi phù hợp nghiệp vụ; không xóa số 0 nếu số 0 hợp lệ.

### 11.4. GroupBy trên cột phân loại (Categorical)

Nếu channel có kiểu **Categorical** với danh mục dự kiến App, Web, Partner nhưng chưa có sự kiện Partner, pandas có thể hiển thị hoặc bỏ các nhóm rỗng tùy tham số **observed** và phiên bản. Hãy chỉ định **observed=True/False** có chủ đích khi cần giữ đủ danh mục trên báo cáo. Một nhóm không có event chưa chắc có nghĩa nguồn đã xác nhận **0 hoạt động**; vẫn cần kiểm tra độ đầy đủ dữ liệu.

### 11.5. Mẫu số bằng 0

Với một phân khúc không có đối tượng đủ điều kiện, tỷ lệ phải là **không xác định**, không phải 0%. Trước phép chia, xử lý mẫu số bằng 0 thành NA/NaN hoặc báo “không có quan sát”.

~~~python
import numpy as np

totals = pd.DataFrame({
    "segment": ["A", "B"],
    "successes": [4, 0],
    "eligible": [10, 0],
})

totals["rate"] = (
    totals["successes"]
    / totals["eligible"].replace(0, np.nan)
)
assert totals.loc[0, "rate"] == 0.4
assert pd.isna(totals.loc[1, "rate"])
~~~

Với NumPy, **np.where** cũng hữu ích để tạo cờ điều kiện, nhưng không tự giải quyết việc một dòng có đại diện đúng **checkout/khách** hay không. Grain và định nghĩa eligibility vẫn là điều kiện tiên quyết.

## 12. Transform để giữ mẫu số của nhóm trên từng dòng

Khi cần tính tỷ trọng sự kiện hoặc gắn kết quả theo nhóm vào từng dòng gốc, **transform** có thể tiện hơn merge bảng tổng hợp:

~~~python
events["group_event_rows"] = (
    events.groupby("channel", dropna=False)["event_id"]
    .transform("size")
)
events["group_user_nonmissing"] = (
    events.groupby("channel", dropna=False)["user_id"]
    .transform("count")
)
events["group_unique_users"] = (
    events.groupby("channel", dropna=False)["user_id"]
    .transform("nunique")
)

assert events.loc[events["event_id"].eq("E01"), "group_event_rows"].iloc[0] == 8
assert events.loc[events["event_id"].eq("E01"), "group_user_nonmissing"].iloc[0] == 7
assert events.loc[events["event_id"].eq("E01"), "group_unique_users"].iloc[0] == 3
~~~

Transform trả một kết quả có cùng số hàng với đầu vào để mỗi event biết quy mô nhóm của nó. **Không cộng các giá trị transform trên từng dòng** để tìm tổng số khách: cùng mẫu số của nhóm đã được lặp lại trên tất cả sự kiện trong nhóm. Khi làm tính tỷ lệ **trên thực thể**, nên tổng hợp trước về đúng grain và chỉ dùng transform khi có mục đích rõ ràng.

Ví dụ một tỷ trọng sự kiện theo channel có thể tính từ profile hoặc bằng size/len(events): App = 8/17 ≈ **47,06%**, Web = 8/17 ≈ **47,06%**, channel NULL = 1/17 ≈ **5,88%**. Đây là **tỷ trọng event**, không phải tỷ trọng khách hàng hay tỷ trọng checkout.

## 13. Kiểm tra tính nhất quán và độ tin cậy trước khi dùng mẫu số

Một pipeline phân tích tốt không chỉ cho ra phần trăm mà còn giữ được tử số, mẫu số và các kiểm tra:

| Kiểm tra | Mục đích | Kỳ vọng ở ví dụ |
| --- | --- | --- |
| **Số hàng nguồn** | Phát hiện thiếu hoặc nhân bản bản ghi | 17 event |
| **Event ID duy nhất** | Không có bản sao cùng event_id ngoài dự kiến | 17 event_id phân biệt |
| **Checkout ID duy nhất sau chuẩn hóa** | Đảm bảo grain đúng | 11 checkout |
| **Khách nhận diện được toàn cục** | Đếm lại ngoài phân khúc | 6 user_id duy nhất |
| **Dòng thiếu user_id** | Đánh giá coverage của số người dùng | 2/17 event thiếu ID |
| **Bản ghi có channel NULL** | Không bỏ mất nhóm khi GroupBy | 1 event; 1 checkout |
| **Sự kiện xác nhận vs checkout confirmed** | Tìm sự kiện gửi lại | 5 event xác nhận, 4 checkout xác nhận |
| **Tính hợp lệ của tỷ lệ** | Tử số không vượt mẫu số | App 2/5, Web 2/5, NULL 0/1 |
| **Số tổng và số theo nhóm** | Kiểm tra cộng dồn đúng loại đại lượng | Event/checkout cộng được; unique user qua channel không cộng được |

### Quy trình chuyển từ câu hỏi kinh doanh sang lựa chọn mẫu số

~~~mermaid
flowchart TD
    A["Đọc câu hỏi và xác định KPI"] --> B{"Mẫu số cần đếm đơn vị nào?"}
    B -->|"Dòng/event"| C["size trên bảng đúng grain"]
    B -->|"Giá trị quan sát"| D["count trên cột mục tiêu"]
    B -->|"Thực thể duy nhất"| E["nunique trên khóa đã kiểm chứng"]
    C --> F["Kiểm tra NULL, lọc eligibility và JOIN"]
    D --> F
    E --> F
    F --> G["Chuẩn hóa về cùng grain của tử/mẫu"]
    G --> H["Đếm, chia, đối soát theo nhóm và tổng"]
    H --> I["Ghi giới hạn coverage và diễn giải kinh doanh"]
~~~

Khi trình bày kết quả, luôn giữ **cột mẫu số** bên cạnh **cột tỷ lệ**. Chênh lệch 2/5 và 200/500 đều là 40% nhưng có mức bất định rất khác nhau. Đối với kiểm định giả thuyết hoặc A/B test, cần xác định **đơn vị phân ngẫu nhiên**, **đơn vị phân tích** và sự phụ thuộc giữa nhiều hành động của cùng người, thay vì mặc định mọi event là quan sát độc lập.

## 14. Bài tập thực hành

### Đề bài

Một nhóm phân tích nhận bảng **giả định độc lập với ví dụ K01–K11**, trong đó mỗi dòng là một event của một phiên gửi yêu cầu đặt thuê:

| Event | Kênh | user_id | checkout_id | event_type |
| --- | --- | --- | --- | --- |
| T1 | Mobile | A | X1 | checkout_started |
| T2 | Mobile | A | X1 | booking_confirmed |
| T3 | Mobile | A | X2 | checkout_started |
| T4 | Mobile | B | X3 | checkout_started |
| T5 | Mobile | *NULL* | X4 | checkout_started |
| T6 | Desktop | C | X5 | checkout_started |
| T7 | Desktop | C | X5 | booking_confirmed |
| T8 | Desktop | D | X6 | checkout_started |
| T9 | Desktop | D | X6 | booking_confirmed |
| T10 | Desktop | D | X6 | booking_confirmed |

Giả sử tất cả checkout có mã duy nhất, đã đủ thời gian quan sát; T9 và T10 là hai event xác nhận **cùng checkout X6**; các event còn lại không thiếu ngoại trừ user_id ở T5.

**Yêu cầu:**

1. Theo từng kênh, tính **size**, **count(user_id)**, **nunique(user_id)** và **nunique(checkout_id)**.
2. Tính tỷ lệ dòng thiếu user_id trong mỗi kênh, ghi rõ **mẫu số**.
3. Tính tỷ lệ checkout có booking_confirmed theo kênh. Cho biết vì sao **đếm event booking_confirmed** có thể sai.
4. Tính tỷ lệ **người dùng nhận diện được có ít nhất một checkout confirmed**, theo từng kênh. Tỷ lệ này có cùng ý nghĩa với tỷ lệ checkout không?
5. Nếu kênh thứ ba không có checkout hợp lệ, tỷ lệ chuyển đổi của nhóm ấy nên hiển thị bao nhiêu?

### Tự đối chiếu

- **Mobile:** 5 dòng, count(user_id) = **4**, nunique(user_id) = **2** (A, B), nunique(checkout_id) = **4** (X1–X4). **Desktop:** 5 dòng, count(user_id) = **5**, nunique(user_id) = **2** (C, D), nunique(checkout_id) = **2** (X5, X6).
- Tỷ lệ thiếu user_id theo event: **Mobile = 1/5 = 20%**, **Desktop = 0/5 = 0%**. Mẫu số là số event, không phải số event có ID.
- Tỷ lệ checkout xác nhận: **Mobile = 1/4 = 25%** (X1); **Desktop = 2/2 = 100%** (X5, X6). T7, T9, T10 là **3 event xác nhận**, nhưng chỉ có **2 checkout Desktop** được xác nhận.
- Người dùng có checkout confirmed: **Mobile = 1/2 = 50%** (A trên hai người A,B); **Desktop = 2/2 = 100%** (C,D). X4 thiếu user_id nên không được biến thành một người nhận diện được.
- Với kênh không có checkout đủ điều kiện, **0/0 là không xác định**, cần báo **N/A/NULL**, không ghi tỷ lệ bằng 0%.

## 15. Checklist: chọn mẫu số trước khi viết phép chia

- [ ] Tôi biết rõ KPI đang đo **event, lần thử, checkout, order hay người dùng**.
- [ ] Tôi đã xác minh **grain của từng bảng** và khóa định danh có duy nhất/ổn định không.
- [ ] Tôi hiểu size đếm **dòng**, count đếm **giá trị có mặt**, nunique đếm **giá trị phân biệt**.
- [ ] Tôi phân biệt **NULL, chuỗi rỗng, 0** và các mã không áp dụng theo hợp đồng dữ liệu.
- [ ] Tôi đã quyết định có giữ **nhóm khóa NULL** bằng groupby(dropna=False) hay loại có lý do.
- [ ] Tôi không dùng nunique(dropna=False) để biến nhiều user_id thiếu thành **một người thật**.
- [ ] Tôi đã áp dụng **eligibility** trước khi tính mẫu số; cohort và cửa sổ theo dõi đủ dữ liệu.
- [ ] Tử số và mẫu số **cùng đơn vị quan sát** và được tính trên cùng phạm vi thời gian/phân khúc.
- [ ] Nếu dữ liệu event nhiều dòng/checkout, tôi đã chuẩn hóa về **một dòng/checkout** hoặc đếm DISTINCT phù hợp.
- [ ] Tôi đã kiểm tra JOIN không nhân dòng hoặc làm mất khóa; có đối soát trước/sau.
- [ ] Tôi biết **unique qua các nhóm có thể không cộng được** nếu khách xuất hiện nhiều nhóm.
- [ ] Khi nhóm không có mẫu số, tôi để tỷ lệ **không xác định**, không mặc định 0%.
- [ ] Báo cáo hiển thị **số lượng tử số, mẫu số, tỷ lệ**, mức độ thiếu và giả định nhận diện.
- [ ] Tôi đã kiểm tra số toàn cục với số theo nhóm và ghi lại giới hạn diễn giải trước khi khuyến nghị.

**Ghi nhớ:** **size, count và nunique không phải ba cách viết tương đương của một phép đếm.** Hàm đúng được quyết định bởi **câu hỏi kinh doanh, grain của dữ liệu và quy tắc thiếu/trùng**. Hãy xác định đối tượng nào được tính đúng một lần, chuẩn hóa dữ liệu về đối tượng đó rồi mới chia tỷ lệ. Khi làm như vậy, phân tích bằng pandas/NumPy mới tạo được chỉ số đáng tin để phân khúc, kiểm định giả thuyết, phân tích thử nghiệm, dự báo và ra quyết định có căn cứ.
