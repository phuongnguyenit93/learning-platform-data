# Xử lý cohort chưa trưởng thành và dữ liệu quan sát chưa đủ dài

## Mục tiêu học tập

Trong chương **Cohort và giữ chân** của module **DATA_ANALYTICS**, một cohort mới thường có vẻ “churn rất mạnh” trên dashboard, đơn giản vì người dùng của cohort ấy **chưa có đủ thời gian để quay lại**. Nếu hệ thống còn nhận sự kiện trễ, một cohort đã đủ số ngày trên lịch vẫn có thể **chưa đủ dữ liệu đáng tin** để kết luận.

Ví dụ: phân tích giữ chân ngày 28 (D28) cho người dùng mới tham gia cách đây 8 ngày là không hợp lệ nếu điền tất cả những người chưa thấy quay lại thành **0**. Dữ liệu không nói họ sẽ không quay lại ở D28; chỉ nói **ngày D28 của họ chưa xảy ra**. Hiện tượng này liên quan đến **right censoring** và **cohort maturity**.

Sau bài này, bạn có thể:

1. Định nghĩa **cohort, t0, ngày tương đối Dk, retention window, snapshot** và đơn vị phân tích trước khi tính tỷ lệ.
2. Phân biệt **cohort đã trưởng thành (mature)**, **chưa trưởng thành (immature)**, **không quay lại sau một cửa sổ hoàn chỉnh**, **mất khả năng quan sát** và **sự kiện đến muộn**.
3. Xây **maturity mask** để giữ ô chưa đủ theo dõi là **NA/NULL**, không điền 0% rồi làm sai heatmap.
4. Đối soát đúng **D2, D7 và D28 exact-day retention** trên cohort có đủ cửa sổ.
5. Thấy được thiên lệch khi dùng **tất cả user mới** làm mẫu số cho một mốc tương lai chưa diễn ra.
6. Tách **độ dài follow-up** khỏi **độ trễ ingest/watermark**, tính ngày dữ liệu cuối cùng đáng tin.
7. Phân biệt **retention một ngày**, **retention trong một khoảng ngày** và **xác suất có lần quay lại đầu tiên**; không trộn chỉ số Kaplan–Meier với Dk exact retention.
8. Dùng **Python/pandas, SQL PostgreSQL minh họa và base R** tạo dữ liệu, tính bảng cohort, kiểm tra độ trưởng thành, thể hiện dữ liệu thiếu đúng nghĩa và lập khuyến nghị có căn cứ.

> **Dữ liệu xuyên suốt hoàn toàn giả lập.** Các user_id, hoạt động và tỷ lệ được tạo ra để kiểm tra số học, không phản ánh hành vi người dùng thật. Dù một phép tính đúng về kỹ thuật, nó chỉ có thể làm căn cứ kinh doanh khi định nghĩa active, nguồn dữ liệu, quan sát theo thời gian và điều kiện suy luận được xác minh.

## 1. Một cohort mới có thể chưa thất bại: nó chỉ chưa đến ngày đo

Nhóm sản phẩm đặt câu hỏi:

> “Trong số người dùng lần đầu nhận được giá trị từ sản phẩm, bao nhiêu người quay lại tạo hành động giá trị ở ngày thứ 7 và ngày thứ 28?”

Một analyst xuất bảng tại thời điểm **15/12/2026, 00:00 UTC**. Cohort bắt đầu **12/12/2026** mới có các ngày D0, D1, D2 đã trôi qua đầy đủ trong dữ liệu cơ sở. Ngày D7 của cohort này là **19/12/2026**, **chưa xảy ra** tại lúc xuất bảng.

Nếu analyst chia số người đã có sự kiện D7 cho **tất cả** người mới từ đầu tháng 11 đến ngày 12/12, họ đang gán **“không quan sát được trong tương lai” = “đã rời bỏ”**.

Ba trạng thái cần tách:

| Trạng thái tại mốc Dk | Ý nghĩa | Giá trị retention có được ghi? |
| --- | --- | --- |
| **Mature, có value_action đúng Dk** | Đã quan sát hết Dk, người dùng có hành vi | **1** |
| **Mature, không có value_action đúng Dk** | Đã quan sát hết Dk, không thấy hành vi theo định nghĩa | **0**, nếu nguồn theo dõi đủ tin cậy |
| **Immature, chưa đến cuối Dk** | Chưa đủ thời gian để quyết định | **NA/unknown**, không phải 0 |
| **Đã tới Dk nhưng nguồn event chưa đủ watermark** | Có thể còn sự kiện chưa ingest | **NA/pending** |
| **Không xác minh được khả năng quan sát hoặc quyền dữ liệu** | Outcome có thể không đo được nhất quán | **Flag/đánh giá riêng**, không tự coi 0 |

Trong thực hành, “chưa trưởng thành” (*immature cohort*) nói về **cơ hội hoàn thành cửa sổ đo**; còn **censoring** nói về giới hạn thông tin follow-up. Chúng liên quan nhưng không hoàn toàn đồng nghĩa.

## 2. Chốt cohort, t0 và outcome trước khi kiểm tra maturity

### 2.1. Cohort được tạo khi nào?

Trong ví dụ, một **người dùng đã xác thực** đi vào cohort tại **lần đầu có sự kiện first_value**. Đó là một mốc giá trị ban đầu giả định, không phải ngày cài app hay ngày đăng ký.

- **User grain:** user_id.
- **t0:** timestamp của first_value đầu tiên.
- **Cohort date:** ngày lịch UTC chứa t0.
- **Cohort size:** distinct user_id có t0 trong ngày cohort tương ứng.
- **Return event:** value_action sau t0.
- **Outcome Dk:** có ít nhất một value_action vào **ngày UTC cách ngày cohort k ngày**.
- **Cửa sổ theo dõi:** phụ thuộc k, tất cả cohort phải đủ thời gian cho ngày mục tiêu hoàn tất.

Đổi mốc cohort từ signup sang first_value sẽ thay đổi **quần thể**, không chỉ đổi tên cột. Với tracking thực tế, cần biết first_value có được ghi đầy đủ, chỉ phát một lần hay không.

### 2.2. Exact-day retention Dk

Gọi \(C_c\) là tập user_id thuộc cohort ngày \(c\). Gọi \(A_d\) là tập user_id có value_action hợp lệ trong ngày UTC \(d\).

Khi **ngày \(c+k\) đã hoàn tất và dữ liệu đáng tin**:

\[
\boxed{
R^{exact}_{c,k}
=
\frac{|C_c\cap A_{c+k}|}{|C_c|}.
}
\]

- **D0** là ngày cohort; nếu first_value không được tính là value_action, không tự coi D0 return=100%.
- **D1** là **ngày lịch kế tiếp**, không nhất thiết là “chính xác sau 24 giờ” tính từ timestamp t0.
- **D7** nghĩa hoạt động vào **ngày thứ bảy sau ngày cohort**.
- **D28** nghĩa hoạt động vào **ngày thứ 28**, không đòi hỏi hoạt động ở D7.

**Retention theo exact day không nhất thiết giảm đơn điệu.** Người dùng có thể **không** active D7 nhưng **có** active D28, nên D28 của một cohort có thể cao hơn D7. Đừng ép các tỷ lệ này thành hình tam giác giảm dần bằng nội suy.

### 2.3. Trở lại trong khoảng ngày khác với exact day

Nếu định nghĩa **D7–D13 window retention**:

\[
R^{[7,13]}_{c}
=
\frac{
|\{u\in C_c:\exists d\in[c+7,c+13],\,u\in A_d\}|
}{
|C_c|
}.
\]

Một user active D10 nhưng không D7:

- **D7 exact = 0**.
- **D7–D13 window = 1**.

**Cửa sổ D7–D13 chỉ mature khi hết D13**, không phải khi vừa hết D7. Đây là nguồn sai sót quan trọng khi gọi mọi con số “weekly retention”.

### 2.4. Rolling 7-day return khác D7 exact

Một số dashboard định nghĩa “retained in week 1” là **có một hành động trong D1–D7**, số khác dùng **D7–D13**. Hai định nghĩa khác nhau; khi so dữ liệu phải có **metric contract**, không dựa vào nhãn “W1”.

### 2.5. Không tráo hạt dữ liệu

| Khái niệm | Đúng đơn vị nếu muốn user retention | Không được thay bằng |
| --- | --- | --- |
| **Cohort size** | Distinct user_id first_value | Số first_value event rows |
| **Returners** | Distinct user_id đạt window | Số lượt value_action |
| **Entry date** | Ngày UTC t0 đầu tiên của user | Ngày cuối người đó login |
| **Dk numerator** | User trong cohort có event đúng Dk | User bất kỳ hoạt động ngày đó |
| **Dk denominator** | User cohort có cửa sổ mature | Tất cả user cohort mới chưa đủ Dk |
| **Business value** | Công việc hoàn tất, booking, giá trị có ý nghĩa | Không tự suy từ số lần mở app |

## 3. Khi nào một cohort được coi là trưởng thành?

### 3.1. Tách bốn mốc thời gian

Một bản ghi cần phân biệt:

1. **Cohort entry t0:** người dùng bắt đầu quan sát.
2. **Target day/window end:** ngày outcome cần đo.
3. **Observation cutoff:** hết ngày nào dữ liệu đã được thu và cho phép sử dụng.
4. **As-of/snapshot extraction:** thời điểm báo cáo chạy, có thể muộn hơn observation cutoff do ingestion delay.

Giả sử ngày cohort là \(c\), muốn đo exact Dk. Gọi \(L\) là **ngày cuối cùng đã được quan sát đầy đủ và đáng tin**.

\[
\boxed{
M_{c,k}
=
\mathbf 1(c+k\le L).
}
\]

Nếu \(M_{c,k}=0\), ô retention phải là **NULL/NA**.

Nếu \(M_{c,k}=1\), ta mới xét **value_action vào đúng ngày c+k** và ghi 1/0 cho từng user, với giả định khả năng ghi nhận outcome đủ tin cậy.

### 3.2. Quy tắc này thay đổi với retention theo khoảng

Với window D7–D13, cần:

\[
\boxed{
M_{c,[7,13]}=\mathbf 1(c+13\le L).
}
\]

Với outcome “booking trong 28 ngày kể từ t0 theo giờ”, maturity cần đủ tới **t0 + 28×24 giờ** và cả ingestion lag tương ứng, không chỉ so **hai ngày lịch**.

**Luôn viết mốc kết thúc mục tiêu**, rồi mới định nghĩa maturity. Không có một số ngày maturity dùng được cho mọi metric.

### 3.3. Ngày hoàn tất cần quy ước rõ

Ví dụ: snapshot lúc **15/12/2026, 00:00 UTC**, không giả định còn sự kiện đến trễ.

- Ngày **14/12/2026** đã kết thúc.
- Ngày **15/12/2026** mới bắt đầu, chưa hoàn tất.
- Ngày tin cậy cuối cùng \(L\) là **14/12/2026**.

Một cohort có target D7 = 14/12 thì mature nếu dữ liệu ngày 14/12 đầy đủ; target D7 = 15/12 **chưa** mature ngay tại 00:00 ngày 15/12.

Nếu dashboard chạy lúc 15/12 18:00 UTC, **ngày 15/12 vẫn chưa hoàn tất**, trừ khi metric định nghĩa đúng theo elapsed hours và cho phép quan sát tới thời điểm đó.

## 4. Bộ dữ liệu thực hành giả lập: 24 người, bốn cohort

Chúng ta tạo **24 user_id duy nhất**. Mỗi cohort có **6 user** và một ngày entry chung. Tất cả user có first_value lúc **09:00 UTC** của ngày cohort; các value_action quay lại xảy ra lúc **11:00 UTC** của ngày tương đối được ghi trong bảng.

### 4.1. Bảng cohort và ngày mục tiêu

| Cohort | User IDs | Số user | Ngày first_value | D2 | D7 | D28 |
| --- | --- | ---: | --- | --- | --- | --- |
| **A** | U01–U06 | **6** | **02/11/2026** | 04/11 | 09/11 | 30/11 |
| **B** | U07–U12 | **6** | **16/11/2026** | 18/11 | 23/11 | 14/12 |
| **C** | U13–U18 | **6** | **07/12/2026** | 09/12 | 14/12 | 04/01/2027 |
| **D** | U19–U24 | **6** | **12/12/2026** | 14/12 | 19/12 | 09/01/2027 |

**Nguồn dữ liệu:** toàn bộ sự kiện trong bảng là giả lập, không có nguồn ngoài. Snapshot cơ sở: **15/12/2026, 00:00 UTC**; trong thế giới giả lập này, tất cả event đến trước snapshot đều được biết ngay và không có event hỏng.

**Cẩn thận:** các ngày tháng ở năm 2027 thuộc tương lai so với snapshot của ví dụ, không phải người dùng đã “không quay lại”.

### 4.2. Ai có value_action ở từng ngày tương đối?

| Cohort | D2 (user_id có value_action) | D7 | D28 |
| --- | --- | --- | --- |
| **A** | **U01, U03, U06** | **U01, U02, U03, U04** | **U01, U02, U05** |
| **B** | **U07, U08, U10** | **U07, U09** | **U07, U10** |
| **C** | **U13, U16, U17** | **U13, U14, U15, U18** | **Chưa tới ngày 04/01/2027** |
| **D** | **U19, U20, U21** | **Chưa tới ngày 19/12/2026** | **Chưa tới ngày 09/01/2027** |

Chỉ tạo sự kiện **vào những mốc đã tới** trong snapshot. Không sinh bản ghi value_action tương lai cho C/D.

Trong kịch bản này:

- **24** first_value events.
- **12** value_action ở D2.
- **10** value_action ở D7.
- **5** value_action ở D28.
- Tổng event rows giả lập = **51**.

**Lưu ý:** Không có sự kiện vào ngày mục tiêu trưởng thành nghĩa là **0** theo định nghĩa, nhưng chỉ vì bài đã giả định nguồn event đầy đủ. Trong hệ thống thật, trước tiên phải kiểm tra event completeness, consent và dữ liệu tới muộn.

### 4.3. Trường hợp trở lại sau khi vắng mặt

U05:

- Không xuất hiện D7.
- Có value_action ở D28.

Do đó:

\[
R^{exact}_{U05,D7}=0,\qquad
R^{exact}_{U05,D28}=1.
\]

Việc một user không active ngày thứ bảy **không có nghĩa user đó mãi mãi churn**. Đó cũng là lý do không được xem **exact-day retention** như một đường sống sót đơn điệu.

## 5. Bảng retention đúng: chưa mature phải là NA

Tại snapshot **15/12/2026, 00:00 UTC**, dữ liệu hoàn tất đến **14/12/2026**.

| Cohort | Size | D2 exact | D7 exact | D28 exact |
| --- | ---: | ---: | ---: | ---: |
| **A — 02/11** | 6 | **3/6 = 50,00%** | **4/6 = 66,67%** | **3/6 = 50,00%** |
| **B — 16/11** | 6 | **3/6 = 50,00%** | **2/6 = 33,33%** | **2/6 = 33,33%** |
| **C — 07/12** | 6 | **3/6 = 50,00%** | **4/6 = 66,67%** | **NA (chưa mature)** |
| **D — 12/12** | 6 | **3/6 = 50,00%** | **NA (chưa mature)** | **NA (chưa mature)** |

### 5.1. Bảng đúng không phải một tam giác toàn số 0

Ô **C-D28** và **D-D7/D28** phải hiển thị:

- **NA**.
- “Chưa đủ dữ liệu”.
- Hoặc màu trung tính riêng cho trạng thái **pending/immature**, không chung bảng màu với 0%.

Nếu gán **0%**, người xem có thể hiểu cohort mới giữ chân kém, trong khi thật ra **chưa tồn tại cơ hội được quan sát**.

### 5.2. Các tỷ lệ gộp chỉ trên cohort mature

**D2:** cả bốn cohort đều đủ cửa sổ:

\[
\boxed{
R_{D2}=\frac{3+3+3+3}{6+6+6+6}
=\frac{12}{24}=50\%.
}
\]

**D7:** cohort A, B, C mature; D chưa:

\[
\boxed{
R_{D7}=\frac{4+2+4}{6+6+6}
=\frac{10}{18}\approx55{,}56\%.
}
\]

**D28:** chỉ A, B mature:

\[
\boxed{
R_{D28}=\frac{3+2}{6+6}
=\frac{5}{12}\approx41{,}67\%.
}
\]

Đây là tỷ lệ theo **các user có đầy đủ cửa sổ của mốc tương ứng**, không phải cùng một population cho cả ba cột.

### 5.3. Phép tính sai thường gặp

Nếu lấy **24 người** ở mọi mẫu số và coi các cohort chưa mature như không giữ chân:

\[
R^{naive}_{D7}=\frac{10}{24}=\boxed{41{,}67\%}
\]

thay vì **55,56%**.

\[
R^{naive}_{D28}=\frac5{24}=\boxed{20{,}83\%}
\]

thay vì **41,67%**.

Sự khác biệt **không phải do người dùng bị mất**, mà vì denominator đã chứa **6 người chưa thể có kết quả D7** và **12 người chưa thể có kết quả D28**.

**Không gọi phương pháp đúng là “bỏ người dùng kém đi để tăng KPI”.** Các cohort chưa mature được đánh dấu **chưa đủ theo dõi theo lịch**, một tiêu chí được xác định **trước khi nhìn outcome**. Tuy nhiên, các cohort đủ D28 đều **cũ hơn** cohort mới, do đó còn vấn đề so sánh theo thời kỳ cần nêu ở mục 10.

## 6. Python: sinh event log giả lập, không có file ngoài

Code Python dưới đây chạy độc lập với **pandas** và **NumPy**. Nó tạo **24 first_value**, **27 value_action** (12 D2 + 10 D7 + 5 D28), tổng **51 event**.

~~~python
import numpy as np
import pandas as pd

as_of = pd.Timestamp("2026-12-15T00:00:00Z")

cohort_spec = [
    ("A", "2026-11-02", 1, 6),
    ("B", "2026-11-16", 7, 12),
    ("C", "2026-12-07", 13, 18),
    ("D", "2026-12-12", 19, 24),
]

# Mỗi mục key = ngày tương đối; value = người có hoạt động
# quay lại đúng ngày ấy. Không nhập outcome trong tương lai.
returners = {
    2: [
        "U01", "U03", "U06",
        "U07", "U08", "U10",
        "U13", "U16", "U17",
        "U19", "U20", "U21",
    ],
    7: [
        "U01", "U02", "U03", "U04",
        "U07", "U09",
        "U13", "U14", "U15", "U18",
    ],
    28: [
        "U01", "U02", "U05",
        "U07", "U10",
    ],
}

user_cohorts = {}

for cohort_name, start_day, first_id, last_id in cohort_spec:
    for user_num in range(first_id, last_id + 1):
        user_id = f"U{user_num:02d}"
        user_cohorts[user_id] = {
            "cohort": cohort_name,
            "cohort_date": pd.Timestamp(start_day, tz="UTC"),
        }

rows = []

def append_event(user_id, event_name, event_ts):
    rows.append({
        "event_id": f"EV{len(rows)+1:03d}",
        "user_id": user_id,
        "event_name": event_name,
        "event_ts": event_ts,
        "source": "synthetic",
    })

# first_value vào 09:00 UTC của ngày cohort.
for user_id, details in user_cohorts.items():
    entry_ts = details["cohort_date"] + pd.Timedelta(hours=9)
    assert entry_ts < as_of
    append_event(user_id, "first_value", entry_ts)

# value_action vào 11:00 UTC của ngày Dk.
for day_offset, users in returners.items():
    for user_id in users:
        details = user_cohorts[user_id]
        target_ts = (
            details["cohort_date"]
            + pd.Timedelta(days=day_offset, hours=11)
        )
        assert target_ts < as_of
        append_event(user_id, "value_action", target_ts)

events = (
    pd.DataFrame(rows)
    .sort_values(["event_ts", "event_id"])
    .reset_index(drop=True)
)

assert len(events) == 51
assert events["event_id"].is_unique
assert events["user_id"].nunique() == 24
assert events["event_name"].eq("first_value").sum() == 24
assert events["event_name"].eq("value_action").sum() == 27
assert (events["event_ts"] < as_of).all()

print(events.head(12).to_string(index=False))
~~~

### 6.1. Tạo bảng cohort thực sự từ raw event

Không lấy **ngày value_action gần nhất** làm cohort date. Chọn **first_value đầu tiên** theo user_id.

~~~python
entry = (
    events.loc[events["event_name"].eq("first_value"),
               ["user_id", "event_ts"]]
    .groupby("user_id", as_index=False)["event_ts"]
    .min()
    .rename(columns={"event_ts": "t0"})
)

entry["cohort_date"] = entry["t0"].dt.normalize()

activity = events.loc[
    events["event_name"].eq("value_action"),
    ["user_id", "event_ts"]
].copy()

activity = activity.merge(
    entry[["user_id", "cohort_date"]],
    on="user_id",
    how="inner",
    validate="many_to_one",
)

activity["activity_date"] = activity["event_ts"].dt.normalize()
activity["day_offset"] = (
    activity["activity_date"] - activity["cohort_date"]
).dt.days

assert len(entry) == 24
assert entry["user_id"].is_unique
assert entry["cohort_date"].nunique() == 4
assert activity["day_offset"].isin([2, 7, 28]).all()

print(entry.head())
print(activity.groupby("day_offset")["user_id"].nunique())
~~~

**Ghi chú khi ứng dụng thực:** Nếu cùng user phát nhiều first_value do retry, phải dùng **nguồn activation chuẩn và quy tắc dedup**; nếu có user chuyển identity từ anonymous sang authenticated, cần nối có bằng chứng và tuân quyền dữ liệu. Không dùng **device_id** làm **user_id** cho cohort retention mà không xem xét thiết bị dùng chung/cross-device.

## 7. Python: maturity mask trước, đếm returners sau

Dưới đây là hàm tính **exact Dk retention** theo cohort. Nó **không** đánh dấu user chưa trưởng thành thành nonreturner.

### 7.1. Tính ngày đáng tin cuối

Với snapshot đúng 00:00 UTC trong mô phỏng:

~~~python
last_trusted_day = as_of.normalize() - pd.Timedelta(days=1)

assert last_trusted_day == pd.Timestamp(
    "2026-12-14", tz="UTC"
)

print("Last fully observed date:", last_trusted_day.date())
~~~

Nếu dữ liệu thật có event lateness, **last_trusted_day** phải lấy theo **watermark/SLA chất lượng của nguồn**, không mặc định ngày hôm qua.

### 7.2. Hàm retention_table: NA cho cohort chưa mature

~~~python
import pandas as pd
import numpy as np

def exact_retention_table(
    entry_df, activity_df, k, trusted_day
):
    results = []

    for cohort_day, group in entry_df.groupby(
        "cohort_date", sort=True
    ):
        users = set(group["user_id"])
        target_day = cohort_day + pd.Timedelta(days=k)

        mature = target_day <= trusted_day
        n_cohort = len(users)

        if mature:
            eligible_activity = activity_df.loc[
                activity_df["activity_date"].eq(target_day)
                & activity_df["user_id"].isin(users)
            ]

            n_return = eligible_activity["user_id"].nunique()
            rate = n_return/n_cohort if n_cohort else np.nan
        else:
            # KHÔNG gán 0 cho điều chưa quan sát đủ.
            n_return = None
            rate = np.nan

        results.append({
            "cohort_date": cohort_day,
            "k": k,
            "target_date": target_day,
            "n_cohort": n_cohort,
            "mature": mature,
            "n_return": n_return,
            "retention": rate,
        })

    return pd.DataFrame(results)


tables = {
    k: exact_retention_table(
        entry, activity, k, last_trusted_day
    )
    for k in [2, 7, 28]
}

for k, table in tables.items():
    print(f"D{k}")
    print(table[[
        "cohort_date", "n_cohort",
        "target_date", "mature",
        "n_return", "retention",
    ]].to_string(index=False))

assert tables[2]["mature"].tolist() == [True]*4
assert tables[7]["mature"].tolist() == [True, True, True, False]
assert tables[28]["mature"].tolist() == [
    True, True, False, False
]

assert tables[7]["n_return"].tolist()[:3] == [4, 2, 4]
assert tables[28]["n_return"].tolist()[:2] == [3, 2]
assert pd.isna(tables[7]["retention"].iloc[3])
assert pd.isna(tables[28]["retention"].iloc[2])
assert pd.isna(tables[28]["retention"].iloc[3])
~~~

**Lưu ý:** Hàm sử dụng active event ở đúng target date. Vì entry và value_action trong mô phỏng đều có thời điểm/đơn vị UTC nhất quán và return xảy ra sau t0, các phép đếm đúng cho ví dụ. Với dữ liệu thật, phải kiểm tra **kỳ tính, timestamp, sự kiện bị trùng, quyền dữ liệu và activity sau t0**.

### 7.3. Gộp tỷ lệ theo người, không lấy trung bình tùy tiện

~~~python
def pooled_mature_retention(table):
    mature_rows = table.loc[table["mature"]]

    n = int(mature_rows["n_cohort"].sum())
    y = int(mature_rows["n_return"].sum())

    return {
        "cohorts_mature": len(mature_rows),
        "users_mature": n,
        "returners": y,
        "rate": y/n if n else np.nan,
    }

pooled = {
    k: pooled_mature_retention(table)
    for k, table in tables.items()
}

print(pooled)

assert pooled[2]["users_mature"] == 24
assert pooled[2]["returners"] == 12
assert np.isclose(pooled[2]["rate"], 0.50)

assert pooled[7]["users_mature"] == 18
assert pooled[7]["returners"] == 10
assert np.isclose(pooled[7]["rate"], 10/18)

assert pooled[28]["users_mature"] == 12
assert pooled[28]["returners"] == 5
assert np.isclose(pooled[28]["rate"], 5/12)
~~~

Nếu các cohort có quy mô khác nhau, **trung bình các tỷ lệ cohort không trọng số** không bằng tỷ lệ gộp người dùng. Chọn cách tính theo **estimand**:

- **Overall mature-user retention:** tổng returners / tổng mature users.
- **Average-cohort retention:** trung bình tỷ lệ của các cohort mature, mỗi cohort trọng số ngang nhau.
- **Standardized retention:** dùng trọng số quần thể mục tiêu đã chốt khi mix cohort khác nhau.

Không dùng cách cho ra số đẹp nhất rồi đổi nhãn KPI.

## 8. Sai lầm “điền 0 cho mọi ô chưa có event”

Xét một code thường gặp:

~~~python
# SAI: mọi user cohort được đưa vào D28, kể cả chưa có ngày D28.
all_users = entry["user_id"].nunique()

observed_d28_users = activity.loc[
    activity["day_offset"].eq(28), "user_id"
].nunique()

naive_d28 = observed_d28_users / all_users
print("NAIVE (không dùng):", naive_d28)

assert all_users == 24
assert observed_d28_users == 5
assert np.isclose(naive_d28, 5/24)
~~~

Kết quả **20,83%** không phản ánh đúng D28 retention của các cohort mature.

Nguyên nhân:

- C/D chưa có **D28**.
- Người dùng C/D không thể có event đúng D28 trong snapshot.
- Chia cho 24 tạo **mẫu số không tương thích** với khả năng có mặt trong tử số.

### 8.1. Vì sao không sửa bằng “lọc user từng active D28”?

Một cách sai khác:

> “Chỉ giữ người dùng đã active D28 rồi chia số returning cho mẫu.”

Đây là điều kiện hóa **trên outcome**, loại người mature không quay lại; kết quả có thể gần **100%** và vô nghĩa.

Quy tắc đúng là:

> **Quyết định maturity bằng ngày cohort và khả năng quan sát — trước khi nhìn event return.**

### 8.2. Bằng chứng rằng censoring không bằng churn

U18 ở cohort C có event D7 nhưng D28 nằm ở **04/01/2027**. Tại ngày 15/12, ta biết U18 **đã active D7**; ta **chưa biết** U18 có active D28 hay không.

Cả hai khẳng định sau đều sai:

- “U18 chắc chắn không retained ở D28”.
- “U18 chắc chắn retained ở D28”.

Phải ghi **NA** cho outcome D28 của U18.

### 8.3. Khi ngày đã mature mà không thấy event

Với U06 ở cohort A:

- D7 là 09/11, đã mature.
- U06 có D2 nhưng không có D7.
- Nếu event source đầy đủ theo contract, **D7 exact outcome=0**.

Không tự đổi 0 này thành NA chỉ vì người dùng không mở app. Một cửa sổ **đã quan sát đầy đủ và không có outcome** khác với một cửa sổ **chưa quan sát đủ**.

## 9. Hai lớp maturity: ngày đã trôi qua và dữ liệu đã về đủ

### 9.1. “Ngày đã tới” không có nghĩa “log đã đáng tin”

Một event được tạo lúc 23:55 ngày 14/12 có thể vào warehouse lúc 08:00 ngày 15/12. Nếu báo cáo chạy lúc 00:00 ngày 15/12, ngày 14/12 đã hoàn thành theo lịch nhưng **chưa chắc hoàn tất theo ingestion**.

Các timestamp cần phân biệt:

| Timestamp | Ý nghĩa |
| --- | --- |
| **event_ts** | Thời điểm hoạt động xảy ra, dùng cho Dk khi đáng tin |
| **received_at** | Thời điểm pipeline nhận event |
| **processed_at** | Thời điểm đưa vào bảng curated |
| **snapshot_at** | Thời điểm chạy và đóng băng kết quả |
| **event-time watermark** | Mốc đảm bảo theo chính sách rằng event trước mốc đã đủ dữ liệu |
| **target_day_end** | Cuối ngày tương đối cần đo |

### 9.2. Ví dụ buffer độ trễ 48 giờ

Giả sử trong một **kịch bản kiểm tra độ nhạy riêng**, dữ liệu có thể đến trễ tối đa **48 giờ** theo một giả định/SLA được xác nhận.

Snapshot vẫn lúc **15/12/2026, 00:00 UTC**. Ngày đầy đủ có thể tin cậy một cách bảo thủ là **12/12/2026**, vì các event cuối ngày 13/12 chưa chắc đã có đủ 48 giờ để tới warehouse.

Khi đó:

| Mốc | Cohort mature nếu trusted through **14/12** | Cohort mature nếu trusted through **12/12** |
| --- | --- | --- |
| **D2** | A, B, C, D | **A, B, C** |
| **D7** | A, B, C | **A, B** |
| **D28** | A, B | **A** |

Với dữ liệu thực, buffer 48h **không tự là bảo đảm tuyệt đối** nếu hệ thống thỉnh thoảng trễ lâu hơn. Một event-time watermark được đo và kiểm soát bởi pipeline đáng tin hơn một hằng số chọn tùy tiện.

### 9.3. Khi đổi watermark, mẫu số thay đổi

Tỷ lệ trong kịch bản buffer 48h:

| Mốc | Cohort đủ dữ liệu | Returners / mature users | Tỷ lệ |
| --- | --- | --- | --- |
| D2 | A, B, C | **9/18** | **50,00%** |
| D7 | A, B | **6/12** | **50,00%** |
| D28 | A | **3/6** | **50,00%** |

Không được so D28 **3/6** của kịch bản nguồn trễ với D28 **5/12** của nguồn không trễ rồi kết luận người dùng tự nhiên tăng retention. **Population được đưa vào đo khác nhau**.

### 9.4. Python làm watermark sensitivity

~~~python
# Dữ liệu giả lập cơ sở đọc đủ event tới 14/12.
trusted_no_lag = last_trusted_day

# Nếu policy đòi buffer 48 giờ, chỉ tính các ngày
# đã kết thúc trọn 48 giờ trước as_of.
trusted_48h = (
    as_of
    - pd.Timedelta(hours=48)
    - pd.Timedelta(nanoseconds=1)
).normalize()

assert trusted_no_lag == pd.Timestamp(
    "2026-12-14", tz="UTC"
)
assert trusted_48h == pd.Timestamp(
    "2026-12-12", tz="UTC"
)

tables_48h = {
    k: exact_retention_table(
        entry, activity, k, trusted_48h
    )
    for k in [2, 7, 28]
}
pooled_48h = {
    k: pooled_mature_retention(t)
    for k, t in tables_48h.items()
}

assert pooled_48h[2]["users_mature"] == 18
assert pooled_48h[2]["returners"] == 9

assert pooled_48h[7]["users_mature"] == 12
assert pooled_48h[7]["returners"] == 6

assert pooled_48h[28]["users_mature"] == 6
assert pooled_48h[28]["returners"] == 3

print("Trusted through:", trusted_48h.date())
print(pooled_48h)
~~~

**Ý nghĩa của kiểm tra:** đây là so sánh **khả năng bao phủ dữ liệu** của cùng mô phỏng, không phải ước tính hiệu quả một thay đổi sản phẩm.

## 10. Chỉ chọn cohort mature vẫn có thể tạo thiên lệch thời kỳ

### 10.1. Mature cohorts là những cohort cũ hơn

Ở snapshot 15/12:

- D28 chỉ có **A/B**.
- D7 có **A/B/C**.
- D2 có **A/B/C/D**.

Nếu product launch, campaign, seasonality, người dùng mới hoặc lỗi tracking thay đổi theo thời gian, các nhóm **không có cùng cơ cấu**.

Do đó:

> D2 = 50%, D7 = 55,56%, D28 = 41,67% **không phải** một đường giảm giữ chân được theo dõi trên cùng tập 24 người.

### 10.2. So sánh theo cùng cohort trưởng thành

Nếu muốn nhìn D7 và D28 trên **cùng những người có đủ D28**, chỉ dùng **A và B**:

\[
D7_{A+B}=\frac{4+2}{12}=\boxed{50\%},
\]

\[
D28_{A+B}=\frac{3+2}{12}
=\boxed{41{,}67\%}.
\]

So sánh này có **mẫu số cùng quần thể A+B**, nhưng hai event không cần nested nên vẫn không phải survival curve.

### 10.3. Không gọi complete-case sample là quần thể hiện tại

Ngay cả tỷ lệ D28 đúng là **5/12=41,67%** trong mô phỏng, nó đo **cohort A/B**, không tự là “D28 của cohort C/D sau này cũng sẽ 41,67%”.

Muốn dự báo cohort mới:

- Xét biến đổi sản phẩm và traffic mix.
- Kiểm tra seasonality theo lịch.
- Theo dõi các cohort mature tương đồng.
- Có mô hình forecast/survival với giả định minh bạch.
- Báo khoảng bất định và đánh giá ngoài mẫu.
- Không biến forecast thành một **số quan sát đã xảy ra**.

### 10.4. Cohort mix và Simpson-type reversals

Giả sử một báo cáo có tỷ lệ giữ chân theo:

- Nguồn quảng cáo.
- Sản phẩm.
- Người dùng mới/cũ.
- Khu vực.
- Nền tảng thiết bị.

Nếu tỷ trọng các nhóm thay đổi, retention gộp có thể thay đổi dù tỷ lệ trong từng nhóm ổn định. Cần xem **cohort size và mix theo thời kỳ** trước khi gán thay đổi cho UX.

Tuy nhiên không tự phân nhóm theo **hành vi hậu t0** rồi so như đặc điểm ban đầu; có thể tạo selection bias và leakage.

## 11. Right censoring: một khái niệm rộng hơn ô Dk chưa mature

Trong mô hình **time-to-event**, ta định nghĩa thời gian cho tới một biến cố. Ví dụ:

> “Sau first_value, mất bao nhiêu ngày cho tới **lần value_action quay lại đầu tiên**?”

Với user \(i\):

- \(T_i\): thời gian thật tới **lần trở lại đầu tiên**.
- \(C_i\): thời gian kết thúc khả năng quan sát (*censoring time*).
- \(X_i=\min(T_i,C_i)\): thời gian quan sát được.
- \(\delta_i=\mathbf 1(T_i\le C_i)\): biết event đã xảy ra hay chưa.

Nếu \(\delta_i=0\), ta biết người dùng **chưa có biến cố tới ngày C_i**, nhưng chưa biết sẽ có biến cố sau đó không.

### 11.1. Administrative right censoring

Vì dữ liệu được trích tại một ngày cố định, người mới tham gia có ít follow-up hơn. Đây là dạng **administrative censoring**.

Ví dụ một người first_value **12/12** và snapshot **15/12 00:00**:

- Đã có thông tin từ ngày entry tới cuối **14/12**.
- Không có thông tin cho mốc D7 **19/12**.
- Không được kết luận họ không trở lại tới D7.

### 11.2. Một số “mất quan sát” không phải censoring độc lập

- User opt-out/thu hồi quyền thu thập analytics.
- Ứng dụng ngừng gửi log trên một phiên bản.
- Người dùng đổi thiết bị và không thể liên kết identity hợp lệ.
- Hệ thống tracking bị lỗi một nền tảng.
- Người dùng rời dịch vụ vì không hài lòng, đồng thời mất contact/observability.

Các tình huống này có thể liên quan **khả năng quay lại**, tức **informative censoring**. Không đơn giản bỏ những user đó để tính retained rate rồi giả định phần còn lại đại diện toàn bộ.

**Nguyên tắc:** một ngày cuối cùng có event **không tự là ngày cuối cùng người dùng còn có thể được quan sát**. Người dùng không gửi event trong 20 ngày có thể là **không active** trên một hệ thống quan sát đầy đủ, chứ không phải bị censor ở event cuối.

### 11.3. Left truncation và cohort lịch sử thiếu

Một dạng lỗi khác: bạn chỉ có event log từ **01/11**, nhưng một user thật sự first_value từ **tháng 9**. Nếu lấy “event đầu tiên có trong dữ liệu” làm t0, user ấy bị chuyển thành người mới tháng 11 — sai cohort.

Đây là vấn đề **lịch sử trước thời điểm bắt đầu quan sát (left truncation/limited lookback)**, cần phân biệt với right censoring cuối kỳ.

Nếu muốn tạo cohort first-ever:

- Cần nguồn activation toàn lịch sử hoặc lookback được định nghĩa rõ.
- Không tự đồng nhất first_seen_in_dataset với first-ever.
- Dùng enrollment/source-of-truth để xác định quần thể.
- Nêu giới hạn của người dùng có lịch sử chưa biết.

## 12. Kaplan–Meier: hữu ích cho thời gian tới biến cố, không thay Dk exact

### 12.1. Cumulative first return khác “active đúng ngày Dk”

Kaplan–Meier (KM) thường ước lượng hàm sống sót:

\[
S(t)=P(T>t),
\]

với \(T\) là **thời gian đến lần quay lại đầu tiên**.

Khi các giả định phù hợp:

\[
\widehat S(t)=
\prod_{t_j\le t}
\left(1-\frac{d_j}{n_j}\right),
\]

trong đó:

- \(n_j\) là số đối tượng **còn at risk ngay trước** thời điểm biến cố \(t_j\).
- \(d_j\) là số người có biến cố ở \(t_j\).
- Người bị censor rời khỏi tập at risk **sau thời điểm censor**, không bị coi là đã có event.
- \(1-\widehat S(t)\) ước lượng **xác suất đã có lần quay lại đầu tiên tới t**.

Nó **không** bằng “có value_action đúng D7” nếu người dùng đã quay lại D2 nhưng không D7.

### 12.2. Ví dụ KM riêng, không cộng vào 24 user ở bài chính

Sáu người **K01–K06** có dữ liệu thời gian tới **first return**:

| User | Thời gian quan sát (ngày) | Biến cố quay lại? | Ghi chú |
| --- | ---: | --- | --- |
| K01 | 2 | 1 | Return ở ngày 2 |
| K02 | 5 | 1 | Return ở ngày 5 |
| K03 | 5 | 1 | Return ở ngày 5 |
| K04 | 7 | 0 | Right-censored ở ngày 7 |
| K05 | 9 | 1 | Return ở ngày 9 |
| K06 | 12 | 0 | Right-censored ở ngày 12 |

Tại thời điểm các biến cố:

| Thời điểm | At risk trước biến cố | Event count | Ước lượng survival sau biến cố |
| --- | ---: | ---: | ---: |
| 2 | 6 | 1 | \(5/6≈0,8333\) |
| 5 | 5 | 2 | \((5/6)(3/5)=0,5\) |
| 7 | — | **Censor 1** | Vẫn 0,5; risk set giảm cho mốc sau |
| 9 | 2 | 1 | \((0,5)(1-1/2)=0,25\) |

Vậy:

\[
\boxed{
\widehat P(T\le9)
=1-\widehat S(9)=1-0{,}25=75\%.
}
\]

Trong sáu người, **4/6=66,67%** được thấy đã quay lại trước/đúng ngày 9. Ước lượng KM **75%** khác vì xử lý K04 bị censor trước ngày 9 dưới giả định phù hợp.

**Không diễn giải KM=75% là “D9 exact retention 75%”.** Đây là xác suất **đã có ít nhất một lần quay lại tới ngày 9**, từ dữ liệu time-to-first-return và giả định censoring.

### 12.3. Điều kiện và rủi ro khi dùng KM

KM giả định ít nhất:

- Censoring không cung cấp thông tin về nguy cơ biến cố tương lai **sau khi điều kiện hóa trên các yếu tố phù hợp**.
- Thời điểm event và censor được đo đúng, rõ ràng.
- Không có cơ chế biến cố cạnh tranh hoặc thay đổi risk set bị bỏ qua nghiêm trọng.
- Các cohort thời kỳ khác nhau đủ tương đồng để gộp nếu dùng một đường chung.

Nếu user mất tracking chính vì không hài lòng, censoring có thể **informative**. Nếu người dùng phải có nhiều lần quay lại mới nhận giá trị, time-to-first-return chưa phản ánh retention liên tục.

Không dùng KM để “tô” tương lai của cohort mới như thể đã quan sát được. Những đoạn cuối đường KM với rất ít user at risk phải có **n at risk và độ bất định**.

### 12.4. Python tính KM thủ công cho ví dụ riêng

~~~python
import pandas as pd
import numpy as np

km_sample = pd.DataFrame({
    "user_id": ["K01", "K02", "K03", "K04", "K05", "K06"],
    "observed_days": [2, 5, 5, 7, 9, 12],
    "returned": [1, 1, 1, 0, 1, 0],
})

survival = 1.0
km_rows = []

for t in sorted(km_sample.loc[
    km_sample["returned"].eq(1), "observed_days"
].unique()):
    at_risk = int(km_sample["observed_days"].ge(t).sum())

    events_at_t = int((
        km_sample["observed_days"].eq(t)
        & km_sample["returned"].eq(1)
    ).sum())

    survival *= 1 - events_at_t/at_risk

    km_rows.append({
        "day": t,
        "at_risk": at_risk,
        "return_events": events_at_t,
        "survival": survival,
        "cumulative_first_return": 1-survival,
    })

km_table = pd.DataFrame(km_rows)
print(km_table)

assert km_table["at_risk"].tolist() == [6, 5, 2]
assert km_table["return_events"].tolist() == [1, 2, 1]
assert np.isclose(km_table["survival"].iloc[-1], 0.25)
assert np.isclose(
    km_table["cumulative_first_return"].iloc[-1], 0.75
)
~~~

**Giải thích:** `at_risk` trong code chỉ là số người có observed_days ≥ t; những người đã có biến cố trước đó có observed_days nhỏ hơn t và rời tập, người bị censor trước t cũng rời tập. Với tie giữa event/censor tại cùng t, cần quy tắc rõ ràng và thư viện sống sót phù hợp; kịch bản này không có tie event/censor ở cùng ngày.

## 13. Người đang active, người được phép đo và người bị mất quan sát

### 13.1. Ba mẫu số không thể hoán đổi

1. **Full entry cohort:** tất cả user đủ điều kiện tại t0.
2. **Mature entry cohort:** những user có cửa sổ mục tiêu đã hoàn tất theo thời điểm đáng tin.
3. **Observed users after t0:** người có ít nhất một event sau t0.

Chỉ nhóm (2) mới là mẫu số thích hợp cho **Dk exact retention complete-window** ở bài này; không chọn nhóm (3), vì lọc theo outcome sau t0 sẽ tạo **survivor/selection bias**.

### 13.2. Đã có dữ liệu nhưng không trả lời được vẫn khác chưa có dữ liệu

Ví dụ một người đăng nhập nhưng analytics opt-out sau D1:

- Backend có thể vẫn biết booking nghiệp vụ.
- Client value_action có thể không được phép thu sau D1.
- Việc thiếu event client không nhất thiết là **không active**.

Nếu mục tiêu là retention value_action client, cần mô tả **population có quyền quan sát** và cách xử lý opt-out theo chính sách. Không cố liên kết danh tính hoặc phục hồi hành vi vượt quyền.

### 13.3. Khoảng im lặng không tự là censor

Nếu sự kiện value_action đáng tin trên mọi nền tảng và user vẫn thuộc quần thể quan sát, việc **không phát value_action trong một ngày đã mature** là outcome 0 hợp lệ.

Đừng tự định nghĩa censoring tại **last_event_ts**: làm vậy mọi người dùng không trở lại sau lần cuối sẽ “bị censor” thay vì có thể bị ghi không-retained, làm estimate cao giả.

### 13.4. Cohort thay đổi tính hợp lệ theo thời gian

Nếu user bị đình chỉ, xóa tài khoản hoặc mất quyền sử dụng giữa kỳ, cần định nghĩa rõ:

- Outcome vẫn có nghĩa trong follow-up hay không?
- Đây là **competing event**, churn chính thức, hay censor?
- Trạng thái đó có bị treatment hoặc hành vi tác động không?
- Mục tiêu kinh doanh muốn đánh giá **mọi user được nhận vào cohort** hay chỉ user còn đủ điều kiện tiếp tục?

Không có câu trả lời chung. Phải chốt estimand trước khi chọn loại bỏ, censor hay ghi outcome.

## 14. SQL PostgreSQL: cohort maturity và exact-day retention

Giả sử kho dữ liệu có bảng sự kiện **analytics.events** với:

- **user_id**: principal người dùng.
- **event_id**: khóa sự kiện logic.
- **event_name**: first_value hoặc value_action.
- **event_ts**: timestamptz UTC hoặc có offset.
- **analytics_allowed** và **is_test_user** nếu có trong mô hình sản xuất.

Đây là **mã tham khảo**, không truy cập bất kỳ hệ thống thật nào. Để chạy trong production, thay bảng và điều kiện bằng data contract chính thức.

### 14.1. Tạo cohort từ first-ever activation

~~~sql
-- PostgreSQL minh họa. Cần toàn bộ lịch sử activation
-- để MIN(first_value) thật sự là first-ever.
WITH cohort AS (
    SELECT
        e.user_id,
        MIN(e.event_ts) AS t0,
        (MIN(e.event_ts) AT TIME ZONE 'UTC')::date
            AS cohort_date
    FROM analytics.events AS e
    WHERE e.event_name = 'first_value'
      AND e.user_id IS NOT NULL
      AND e.analytics_allowed IS TRUE
      AND e.is_test_user IS FALSE
    GROUP BY e.user_id
)
SELECT *
FROM cohort
WHERE cohort_date IN (
    DATE '2026-11-02',
    DATE '2026-11-16',
    DATE '2026-12-07',
    DATE '2026-12-12'
)
ORDER BY cohort_date, user_id;
~~~

**Nếu chỉ có lịch sử từ 01/11**, query MIN(event_ts) chỉ là first_seen_trong_phần_dữ_liệu, không chắc first-ever. Cần kiểm tra nguồn activation hoặc bắt buộc cohort sau đủ lookback.

### 14.2. Khử trùng user-day trước khi tính retention

~~~sql
WITH activity_user_day AS (
    SELECT DISTINCT
        e.user_id,
        (e.event_ts AT TIME ZONE 'UTC')::date
            AS activity_date
    FROM analytics.events AS e
    WHERE e.event_name = 'value_action'
      AND e.user_id IS NOT NULL
      AND e.analytics_allowed IS TRUE
      AND e.is_test_user IS FALSE
      AND e.event_ts < TIMESTAMPTZ '2026-12-15 00:00:00+00'
)
SELECT
    activity_date,
    COUNT(*) AS distinct_active_user_days
FROM activity_user_day
GROUP BY activity_date
ORDER BY activity_date;
~~~

Một user có thể phát nhiều value_action trong cùng ngày. Bảng **activity_user_day** ngăn việc đếm một người hai lần trong exact Dk retention.

Trong pipeline thật, event_id cũng cần dedup/integrity check theo mục tiêu; **DISTINCT user-day** không thay cho QA sự kiện bị gán nhầm user, timestamp hoặc identity.

### 14.3. Maturity mask với D2/D7/D28

~~~sql
WITH cohort AS (
    SELECT
        e.user_id,
        (MIN(e.event_ts) AT TIME ZONE 'UTC')::date
            AS cohort_date
    FROM analytics.events AS e
    WHERE e.event_name = 'first_value'
      AND e.user_id IS NOT NULL
      AND e.analytics_allowed IS TRUE
      AND e.is_test_user IS FALSE
    GROUP BY e.user_id
    HAVING (MIN(e.event_ts) AT TIME ZONE 'UTC')::date IN (
        DATE '2026-11-02', DATE '2026-11-16',
        DATE '2026-12-07', DATE '2026-12-12'
    )
),
activity_user_day AS (
    SELECT DISTINCT
        e.user_id,
        (e.event_ts AT TIME ZONE 'UTC')::date
            AS activity_date
    FROM analytics.events AS e
    WHERE e.event_name = 'value_action'
      AND e.user_id IS NOT NULL
      AND e.analytics_allowed IS TRUE
      AND e.is_test_user IS FALSE
      AND e.event_ts < TIMESTAMPTZ '2026-12-15 00:00:00+00'
),
targets AS (
    SELECT k
    FROM (VALUES (2), (7), (28)) AS v(k)
),
outcomes AS (
    SELECT
        c.cohort_date,
        t.k,
        COUNT(*) AS n_cohort,
        COUNT(a.user_id) AS n_return_seen,
        (c.cohort_date + t.k <= DATE '2026-12-14')
            AS is_mature
    FROM cohort AS c
    CROSS JOIN targets AS t
    LEFT JOIN activity_user_day AS a
      ON a.user_id = c.user_id
     AND a.activity_date = c.cohort_date + t.k
    GROUP BY c.cohort_date, t.k
)
SELECT
    cohort_date,
    k,
    n_cohort,
    is_mature,
    CASE
        WHEN is_mature THEN n_return_seen
        ELSE NULL
    END AS n_return,
    CASE
        WHEN is_mature THEN
            n_return_seen::numeric / NULLIF(n_cohort, 0)
        ELSE NULL
    END AS retention_exact
FROM outcomes
ORDER BY cohort_date, k;
~~~

Kỳ vọng từ dữ liệu giả lập:

- Cohort A: D2 **3/6**, D7 **4/6**, D28 **3/6**.
- Cohort B: D2 **3/6**, D7 **2/6**, D28 **2/6**.
- Cohort C: D2 **3/6**, D7 **4/6**, D28 **NULL**.
- Cohort D: D2 **3/6**, D7 **NULL**, D28 **NULL**.

**Điểm quan trọng:** Trong phần SELECT cuối, **is_mature được kiểm tra trước khi xuất n_return**. Một COUNT bằng 0 ở ngày **chưa mature** không được báo là “0 người retained”.

### 14.4. Query gộp mature cohort ở từng k

~~~sql
WITH cohort_retention AS (
    -- Thay bằng kết quả SELECT ở mục 14.3 đã
    -- materialize, gồm cohort_date, k, n_cohort,
    -- n_return, retention_exact và is_mature.
    SELECT
        cohort_date, k, n_cohort, n_return, is_mature
    FROM analytics.cohort_retention_daily
)
SELECT
    k,
    COUNT(*) AS n_mature_cohorts,
    SUM(n_cohort) AS n_mature_users,
    SUM(n_return) AS n_returners,
    SUM(n_return)::numeric / NULLIF(SUM(n_cohort), 0)
        AS pooled_retention
FROM cohort_retention
WHERE is_mature IS TRUE
GROUP BY k
ORDER BY k;
~~~

Bảng **analytics.cohort_retention_daily** trong query này là **một materialized result giả định**, không phải dữ liệu đã tồn tại. Nếu không materialize, ghép logic CTE mục 14.3 vào trước phần aggregate. Tỷ lệ đúng là tổng tử số / tổng mẫu số mature, không phải AVG(retention_exact) khi cohort size khác nhau.

### 14.5. Độ trễ: đổi trusted day, không sửa output bằng tay

Nếu chính sách yêu cầu chỉ tin tới **12/12/2026**, thay đúng biến trusted day trong logic maturity, không sửa riêng những dòng C/D cho “đẹp”:

~~~sql
-- Trong CTE parameters của một truy vấn production:
SELECT
    DATE '2026-12-12' AS last_trusted_event_day,
    TIMESTAMPTZ '2026-12-15 00:00:00+00'
        AS snapshot_at;
~~~

**Tốt hơn:** một bảng pipeline watermark cung cấp mốc đáng tin theo **nguồn event và partition**. Nếu nguồn first_value server và value_action client có SLA khác nhau, báo cáo phải xét mốc bao phủ tương ứng, không mặc định chúng hoàn thành cùng lúc.

## 15. R base: tái tạo 24 user và tính maturity

Đoạn **base R** sau hoàn toàn độc lập với Python, không cần file. Chúng ta xây bảng cohort và ngày value_action từ đúng các ID ở mục 4.

~~~r
cohort <- data.frame(
  user_id = sprintf("U%02d", 1:24),
  cohort_date = as.Date(rep(
    c("2026-11-02", "2026-11-16",
      "2026-12-07", "2026-12-12"),
    each = 6
  )),
  stringsAsFactors = FALSE
)

returners <- list(
  "2" = c(
    "U01","U03","U06",
    "U07","U08","U10",
    "U13","U16","U17",
    "U19","U20","U21"
  ),
  "7" = c(
    "U01","U02","U03","U04",
    "U07","U09",
    "U13","U14","U15","U18"
  ),
  "28" = c(
    "U01","U02","U05",
    "U07","U10"
  )
)

first_value <- data.frame(
  user_id = cohort$user_id,
  event_date = cohort$cohort_date,
  event_name = "first_value",
  stringsAsFactors = FALSE
)

activity_list <- list()

for (day_text in names(returners)) {
  k <- as.integer(day_text)
  ids <- returners[[day_text]]
  idx <- match(ids, cohort$user_id)

  stopifnot(!any(is.na(idx)))

  activity_list[[day_text]] <- data.frame(
    user_id = ids,
    event_date = cohort$cohort_date[idx] + k,
    event_name = "value_action",
    stringsAsFactors = FALSE
  )
}

activity <- do.call(rbind, activity_list)
row.names(activity) <- NULL

events <- rbind(first_value, activity)
row.names(events) <- NULL

snapshot <- as.Date("2026-12-15")
trusted_day <- snapshot - 1

stopifnot(
  nrow(cohort)==24,
  nrow(first_value)==24,
  nrow(activity)==27,
  nrow(events)==51,
  length(unique(cohort$user_id))==24,
  max(activity$event_date) <= trusted_day
)

print(head(events))
~~~

### 15.1. R: giữ NA khi chưa mature

~~~r
exact_retention <- function(k, trusted_day) {
  result <- list()
  cohort_days <- sort(unique(cohort$cohort_date))

  for (i in seq_along(cohort_days)) {
    cday <- cohort_days[i]
    user_ids <- cohort$user_id[
      cohort$cohort_date == cday
    ]
    target <- cday + k
    mature <- target <= trusted_day

    if (mature) {
      returned <- unique(activity$user_id[
        activity$event_date == target &
        activity$user_id %in% user_ids
      ])
      y <- length(returned)
      rate <- y / length(user_ids)
    } else {
      y <- NA_integer_
      rate <- NA_real_
    }

    result[[i]] <- data.frame(
      cohort_date = cday,
      k = k,
      n_cohort = length(user_ids),
      target_date = target,
      mature = mature,
      n_return = y,
      retention = rate
    )
  }

  do.call(rbind, result)
}

d2 <- exact_retention(2, trusted_day)
d7 <- exact_retention(7, trusted_day)
d28 <- exact_retention(28, trusted_day)

print(d2)
print(d7)
print(d28)

stopifnot(
  identical(as.logical(d2$mature), rep(TRUE, 4)),
  identical(as.logical(d7$mature), c(TRUE,TRUE,TRUE,FALSE)),
  identical(as.logical(d28$mature), c(TRUE,TRUE,FALSE,FALSE)),
  identical(d7$n_return[1:3], c(4L,2L,4L)),
  identical(d28$n_return[1:2], c(3L,2L))
)
~~~

### 15.2. R: tỷ lệ gộp trên cohort mature

~~~r
pool_retention <- function(tab) {
  eligible <- tab[tab$mature, ]

  n <- sum(eligible$n_cohort)
  y <- sum(eligible$n_return)

  data.frame(
    k=unique(tab$k),
    mature_users=n,
    returned=y,
    rate=if (n>0) y/n else NA_real_
  )
}

pooled <- rbind(
  pool_retention(d2),
  pool_retention(d7),
  pool_retention(d28)
)

print(pooled)

stopifnot(
  identical(as.integer(pooled$mature_users), c(24L,18L,12L)),
  identical(as.integer(pooled$returned), c(12L,10L,5L)),
  isTRUE(all.equal(pooled$rate, c(12/24,10/18,5/12)))
)
~~~

**R không cần set.seed:** dữ liệu được khai báo bằng danh sách ID và ngày có sẵn, không lấy mẫu ngẫu nhiên.

## 16. Trực quan hóa cohort: 0% và NA phải khác màu

Một **cohort heatmap** phổ biến:

- Hàng: cohort date.
- Cột: D2, D7, D28.
- Giá trị: retained user / mature cohort users.
- **Ô chưa mature:** NA, tô xám/hatch riêng hoặc ghi chữ “pending”.
- **Ô mature thật sự 0%:** màu của đầu thang số, không giống NA.

### 16.1. Biểu diễn bảng đúng

| Cohort | D2 | D7 | D28 |
| --- | ---: | ---: | ---: |
| 02/11 | 50,00% | 66,67% | 50,00% |
| 16/11 | 50,00% | 33,33% | 33,33% |
| 07/12 | 50,00% | 66,67% | **Chưa đủ thời gian** |
| 12/12 | 50,00% | **Chưa đủ thời gian** | **Chưa đủ thời gian** |

**Một lỗi nghiêm trọng:** tô màu ô “NA” giống ô “0%”, người xem sẽ hiểu cohort gần đây mất hết khách trước khi tới ngày đo.

### 16.2. Python: tạo ma trận retention với NA

~~~python
import pandas as pd
import numpy as np

heatmap_df = pd.DataFrame({
    f"D{k}": table.set_index("cohort_date")["retention"]
    for k, table in tables.items()
})

assert heatmap_df.shape == (4, 3)
assert pd.isna(heatmap_df.iloc[2, 2])
assert pd.isna(heatmap_df.iloc[3, 1])
assert pd.isna(heatmap_df.iloc[3, 2])

print((heatmap_df*100).round(2))
~~~

### 16.3. Python: vẽ heatmap có “pending”

Code dùng Matplotlib, không yêu cầu thư viện heatmap ngoài.

~~~python
import matplotlib.pyplot as plt
import numpy as np

values = heatmap_df.to_numpy(dtype=float)
masked = np.ma.masked_invalid(values)

fig, ax = plt.subplots(figsize=(9, 4.8))
cmap = plt.get_cmap("YlGnBu").copy()
cmap.set_bad(color="#DDDDDD")

im = ax.imshow(
    masked, cmap=cmap, vmin=0, vmax=1,
    aspect="auto"
)

ax.set_xticks(range(values.shape[1]))
ax.set_xticklabels(heatmap_df.columns)

ax.set_yticks(range(values.shape[0]))
ax.set_yticklabels([
    d.strftime("%d/%m/%Y")
    for d in heatmap_df.index
])

for row_i in range(values.shape[0]):
    for col_i in range(values.shape[1]):
        rate = values[row_i, col_i]

        text_label = (
            f"{rate*100:.1f}%"
            if not np.isnan(rate)
            else "Chưa đủ\nthời gian"
        )

        ax.text(
            col_i, row_i, text_label,
            ha="center", va="center", fontsize=9,
            color=("white" if np.isfinite(rate) and rate>=0.55
                   else "black")
        )

fig.colorbar(
    im, ax=ax, label="Exact-day retention (0–1)"
)

ax.set_title(
    "Cohort retention giả lập — snapshot 15/12/2026 00:00 UTC"
)
ax.set_xlabel("Ngày tương đối sau first_value")
ax.set_ylabel("Cohort date (UTC)")

fig.tight_layout()
plt.show()
~~~

**QA hình:** số trên ô phải đối chiếu với bảng đếm gốc; kiểm tra phiên bản Matplotlib khi dùng phương thức copy colormap. Nếu triển khai production, thêm legend/alt text cho màu xám, font đủ lớn và **cohort size** (ở đây mỗi cohort 6) để người xem không so rate của cohort n nhỏ như bằng chứng chính xác tuyệt đối.

### 16.4. Không dùng biểu đồ đường nối các ô NA thành zero

Với biểu đồ line retention theo ngày tương đối:

- Không nối từ D7 của cohort C tới điểm **D28=0** tự điền.
- Không dùng **forward-fill** để dự đoán một giá trị chưa tới.
- Có thể cho đường của cohort C dừng ở ngày đủ tin cậy.
- Với nhiều ngày, giới hạn đường tại **last mature age** của từng cohort.

Một đường dừng sớm **không cho thấy churn hoàn toàn**; nó cho thấy **thiếu follow-up**.

## 17. Chọn phép tổng hợp phù hợp với mục tiêu kinh doanh

### 17.1. Người dùng mới nhất hay người dùng đủ trưởng thành?

Nếu lãnh đạo muốn biết:

> “D28 retention của những cohort **đã quan sát đủ** là bao nhiêu?”

Trả lời trong mô phỏng:

> “Ở snapshot 15/12/2026, chỉ cohort 02/11 và 16/11 đã có D28 đầy đủ. Trong 12 người thuộc hai cohort, 5 người có value_action vào đúng D28 (**41,67%**). Cohort 07/12 và 12/12 chưa đủ 28 ngày nên không tính vào tỷ lệ này.”

Nếu lãnh đạo hỏi:

> “D28 của cohort mới từ tháng 12 dự kiến sẽ là bao nhiêu?”

**Dữ liệu không cho một tỷ lệ D28 quan sát được** cho cohort tháng 12 tại snapshot này. Có thể:

- Báo chưa đủ trưởng thành và lịch dự kiến cập nhật.
- Dùng mô hình dự báo có giả định, kiểm tra sai số ngoài mẫu.
- Nêu khoảng bất định, dữ liệu tham chiếu và khả năng drift.

Không gọi dự báo là “D28 thực tế”.

### 17.2. Các mốc báo cáo cần nêu denominator

Một bảng tóm tắt tối thiểu:

| Metric | Returned | Eligible mature | Rate | Độ bao phủ |
| --- | ---: | ---: | ---: | --- |
| **D2 exact** | 12 | 24 | 50,00% | 4/4 cohort |
| **D7 exact** | 10 | 18 | 55,56% | 3/4 cohort |
| **D28 exact** | 5 | 12 | 41,67% | 2/4 cohort |

**Rate và coverage phải đi cùng nhau.** Một D28 cao tính trên 2/4 cohort có thể không đại diện cho các cohort mới khi sản phẩm vừa thay đổi.

### 17.3. N khác nhau làm độ bất định khác nhau

Trong bài, mẫu rất nhỏ:

- D7 chỉ có 18 người mature.
- D28 chỉ có 12 người mature.

Nếu các user được coi là đơn vị độc lập trong mô hình Bernoulli đơn giản, có thể ước lượng khoảng tin cậy tỷ lệ, chẳng hạn **Wilson 95% CI**. Nhưng thực tế:

- User trong cùng account/đợt acquisition có thể phụ thuộc.
- Cohort calendar có thể không đại diện.
- Outcome có thể bị ảnh hưởng bởi tracking/maturity.
- Khoảng tin cậy không giải quyết được selection, confounding hoặc censoring không ngẫu nhiên.

**Không khẳng định chắc chắn D7 “tốt hơn” D28 chỉ vì 55,56% > 41,67%**: hai tỷ lệ còn dùng những cohort khác nhau, và exact-day không phải survival curve giảm đơn điệu.

### 17.4. Khi cần so hai cohort

Nếu so A và B ở D28:

- A: **3/6=50%**.
- B: **2/6=33,33%**.
- Hiệu mô tả: **+16,67 điểm phần trăm** (A−B).

Mẫu mỗi nhóm chỉ sáu user, nên **không có cơ sở để gọi hiệu ứng sản phẩm chắc chắn**. Hơn nữa A và B bắt đầu hai ngày khác nhau, có thể khác traffic, thời kỳ, thiết bị, hoặc campaign; đây là **observational cohort comparison**.

## 18. Quy trình QA: trước khi ghi 0 phải chứng minh cửa sổ hoàn chỉnh

### 18.1. Checklist dữ liệu nguồn

| Kiểm tra | Lý do |
| --- | --- |
| **t0 first-ever đúng** | Tránh người dùng cũ bị đưa vào cohort mới |
| **Cohort ID nhất quán** | Không dùng user_id ở entry, device_id ở return |
| **Timezone đúng** | Một event 00:30 UTC có thể thuộc ngày khác ở địa phương |
| **Same value_action definition** | Nếu đổi tracking sẽ tạo retention giả |
| **Event_id retry dedup** | Không tăng activity event rows vì retry |
| **Unique user-day** | Không đếm một user hai lần tại Dk |
| **User identity stitching có bằng chứng** | Không gộp thiết bị chung hay tách một user nhiều device tùy tiện |
| **Snapshot và watermark đúng** | Cohort chưa đủ thời gian không nhận 0 |
| **Late arrival** | Return event chưa ingest có thể tạo false negative |
| **Source coverage** | SDK version hoặc nền tảng có thể mất log |
| **Consent/permission state** | Không dùng sự kiện không được phép xử lý |
| **Bot/test traffic** | Hoạt động giả làm méo numerator |
| **Cohort size và mix** | Retention gộp có thể đổi vì mix shift |
| **Outcome maturity by k** | D2, D7 và D28 có các mẫu số khác nhau |
| **N at risk/coverage** | Tránh trình bày tỷ lệ khi chỉ vài cohort đủ hạn |
| **Metric version** | Định nghĩa trước và sau release phải truy lại được |

### 18.2. Python assertions cho bảng maturity

~~~python
# Bảng ở mục 7 phải giữ retention=NA nếu chưa mature.
for k, table in tables.items():
    assert table["n_cohort"].eq(6).all()

    mature = table.loc[table["mature"]]
    immature = table.loc[~table["mature"]]

    assert mature["n_return"].notna().all()
    assert mature["retention"].between(0, 1).all()

    assert immature["n_return"].isna().all()
    assert immature["retention"].isna().all()

    assert (
        mature["target_date"] <= last_trusted_day
    ).all()

    assert (
        immature["target_date"] > last_trusted_day
    ).all()

# Không được xuất giá trị D28 cho cohort C/D.
assert pd.isna(tables[28]["retention"].iloc[2])
assert pd.isna(tables[28]["retention"].iloc[3])

print("MATURITY_MASK_QA=PASS")
~~~

### 18.3. Một kiểm tra nghiệp vụ đặc biệt quan trọng

Khi có booking/giá trị trả lại đáng tin ở backend, hãy đối soát các user đã có outcome với client value_action. Nếu nhiều user **có booking nhưng thiếu value_action**, câu hỏi retention đang đo **hành vi client được log**, không nhất thiết đo **giá trị tạo ra**.

Khi đúng mục tiêu kinh doanh, có thể chọn **booking_completed trên ledger** làm outcome thay vì app_open/value_action. Nhưng phải sửa lại **metric contract** và kiểm tra mốc maturity/độ trễ của ledger. Không âm thầm trộn hai nguồn thay vì đối soát.

## 19. Retention trong A/B test: censoring và đơn vị phân bổ

### 19.1. Phải đảm bảo follow-up tương đương giữa treatment và control

Trong A/B test triển khai dần, nhiều người vào treatment **muộn hơn** control. Nếu chỉ xét “đã có D28 return hay chưa” tại cùng snapshot rồi ghi chưa tới D28 thành 0:

- Arm nhiều user mới hơn sẽ có nhiều **false nonreturners**.
- Hiệu ước lượng sẽ trộn **thiếu follow-up** với tác động của treatment.

Cách thực hành:

1. Chốt **eligibility và t0** trước.
2. Randomize đúng **user/account/cluster**.
3. Chỉ phân tích D28 exact cho **đơn vị đã đủ cửa sổ và nguồn dữ liệu** ở cả hai arm, với quy tắc ngày chốt xác định trước.
4. Hoặc dùng thiết kế survival/time-to-event với censoring phù hợp nếu đó là estimand cần đo.
5. Giữ phân tích **intention-to-treat** theo đơn vị gán và không lọc hậu randomization dựa trên hành vi tương tác.
6. Báo số đơn vị đủ follow-up **theo từng arm**, SRM/assignment QA và guardrails.

### 19.2. Chọn mature cohorts dựa ngày vào có thể phù hợp nhưng chưa đủ

Lọc theo **ngày cohort + target window <= watermark** là quy tắc xác định trước, thường không phụ thuộc outcome. Tuy nhiên, nếu treatment làm thay đổi **thời điểm người dùng kích hoạt first_value**, rồi analyst chỉ lấy người đã kích hoạt để phân tích, có thể đã **điều kiện hóa lên biến hậu treatment**.

Do đó cần:

- Phân biệt **cohort entry trước randomization** với first_value xảy ra **sau randomization**.
- Xác định estimand là **retention của những người đã activate** hay **tác động ITT trên toàn bộ đơn vị được gán**.
- Không gọi một phân tích “chỉ user đã first_value” là ITT cho tất cả user randomize.

### 19.3. User-day không phải đơn vị độc lập

Một user có thể tạo rất nhiều events trong 28 ngày; nếu randomization theo user, inference không được coi mọi user-day/event là quan sát độc lập. Với account randomization, cần chú ý clustering theo account và interference giữa thành viên.

### 19.4. Không tùy chọn D7/D14/D28 sau khi xem kết quả

Nếu thử hàng chục mốc retention rồi chọn mốc có chênh lệch đẹp, có nguy cơ **multiple testing và lựa chọn hậu kết quả**. Chốt primary retention window, cohort maturity, dữ liệu trễ, phương pháp và guardrail trước.

**Một biểu đồ retention có NA được xử lý đúng vẫn không tự chứng minh nhân quả.** Thiết kế thí nghiệm và tính bất định là phần riêng.

## 20. Lỗi phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Ghi D28=0 cho cohort mới 8 ngày | Churn ảo | Maturity mask, NA |
| Coi D7 đã tới lúc 00:00 ngày D7 | Chưa đủ ngày mục tiêu | Cần hết D7 nếu exact calendar day |
| Bỏ ingestion lag | Outcome đến muộn thành nonreturner | Watermark đáng tin |
| Dùng event nhận lúc nào làm ngày active | Event trễ bị chuyển ngày | Event-time với clock/source QA |
| Dùng timezone khác giữa entry và return | Day offset sai | Một chuẩn timezone/có version |
| Gọi first_seen trong 1 tháng là first-ever | Người cũ vào cohort mới | Activation ledger/lịch sử |
| Đếm event rows thay user_id | User nhiều action phình numerator | DISTINCT user-day/user |
| Dùng device_id cho return, user_id cho cohort | Sai identity unit | Mapping có bằng chứng và quyền |
| Cộng cohort size vào denominator mọi Dk | Cohort chưa mature kéo thấp rate | Chỉ mature cohorts |
| Chọn người có return làm mẫu | Retention gần 100% | Chọn eligibility trước outcome |
| Coi không có event ngày mature là “censored” | Retention cao giả | Nếu quan sát đầy đủ, outcome=0 |
| Coi opt-out là không active không điều kiện | Bias và vấn đề quyền dữ liệu | Phân loại khả năng quan sát |
| Gọi missing do mất SDK là churn | Lỗi đo lường thành hành vi | Audit SDK/source |
| Lấy D7 exact làm D1–D7 window | Sai định nghĩa | Nêu start/end days |
| Chỉ cần tới D7 để đo D7–D13 | Window chưa trưởng thành | Chờ hết D13 |
| Lấy average of cohort rates khi muốn user-pooled | Trọng số khác | Tổng y / tổng n mature |
| Gộp cohorts cũ và mới rồi so D7/D28 như cùng population | Hiểu sai age profile | So same mature cohorts |
| Tô ô NA cùng màu ô 0% | Cohort mới trông churn hết | Màu/pending riêng |
| Fill-forward NA sau D7 | Bịa D28 | Để trống/đường dừng |
| Không báo eligible n và coverage | Rate trông chính xác giả | Báo n, k, maturity |
| Dùng KM first return để gọi D7 exact | Sai estimand | Tách cumulative first-return vs exact day |
| KM mà censor do churn liên quan outcome | Informative censoring bias | Sensitivity/model phù hợp |
| Coi mỗi user-day độc lập trong A/B | SE nhỏ giả | Infer theo randomization/cluster |
| Retention của người activate hậu randomization gọi ITT | Selection hậu treatment | Dùng toàn bộ randomized units theo estimand |
| Đọc đường retention giảm thành tác động của một sản phẩm | Cohort mix/time confounding | Thiết kế causal riêng |
| Dùng forecast thay số quan sát mà không ghi chú | Tương lai thành “fact” | Tách observed/forecast |
| Chạy dashboard nhiều lần mà không lưu snapshot | Số lịch sử thay đổi không giải thích được | Version data/source/watermark |

## 21. Bài tập thực hành

**Tất cả bài 1–17 và 20–22** sử dụng bộ dữ liệu giả lập **24 user A/B/C/D** ở mục 4–9, trừ nơi bài ghi rõ một tình huống độc lập. **Bài 18–19** có dữ liệu riêng và không được cộng vào 24 user ở bài chính.

### Bài 1 — Định nghĩa maturity

Cohort D bắt đầu **12/12/2026** và snapshot lúc **15/12/2026 00:00 UTC**, dữ liệu cơ sở tin cậy tới hết 14/12.

1. D2 đã mature chưa?
2. D7 đã mature chưa?
3. D28 đã mature chưa?
4. Mỗi câu trả lời đòi kiểm tra mốc nào?

### Bài 2 — Tính ngày Dk

Tính target date D2, D7 và D28 cho cohort **B (16/11/2026)** và **C (07/12/2026)**. Mốc nào đã mature tại snapshot cơ sở?

### Bài 3 — Tỷ lệ cohort A

Cohort A có 6 user; D2 có 3, D7 có 4, D28 có 3. Tính retention exact của từng ngày, và giải thích vì sao không thể diễn giải ba số như xác suất survival giảm đơn điệu.

### Bài 4 — Xử lý ô thiếu

Cohort C không có value_action ở D28 trong snapshot. Có phải 0/6=0% không? Hãy viết trạng thái cần xuất lên heatmap và thời điểm D28 mới có thể hoàn tất.

### Bài 5 — Tỷ lệ D7 gộp

Tính D7 retention từ cohort mature A/B/C và so với phép tính sai lấy cả cohort D làm mẫu số.

### Bài 6 — Tỷ lệ D28 gộp

Tính D28 retention đúng và tỷ lệ sai khi dùng 24 người ở mẫu số. Chênh lệch là bao nhiêu điểm phần trăm?

### Bài 7 — So cùng population

Tính D7 và D28 của cùng cohort A+B. Vì sao so 10/18 với 5/12 không cùng population dù mỗi tỷ lệ riêng đều đúng theo maturity?

### Bài 8 — Exact day khác window retention

Trong cohort A, U06 active D2 nhưng không D7; U05 active D28 nhưng không D7.

1. D7 exact của U06 là bao nhiêu?
2. D1–D7 window của U06 là bao nhiêu?
3. D28 exact của U05 là bao nhiêu?
4. Cửa sổ D7–D13 mature khi nào?

### Bài 9 — Ngày đã qua nhưng event chưa đáng tin

Nếu snapshot vẫn 15/12 00:00 nhưng ingest có thể trễ 48 giờ, ngày nào là last trusted completed day? Các cohort nào mature cho D2, D7, D28?

### Bài 10 — So tỷ lệ khi đổi watermark

Tính pooled D2, D7 và D28 nếu chỉ tin dữ liệu qua hết **12/12**. Vì sao không nên gọi sự thay đổi của D28 là cải thiện sản phẩm?

### Bài 11 — Dữ liệu không đủ lịch sử

Một warehouse chỉ có event từ 01/11, nhưng một user đã first_value từ tháng 9. Nếu lấy MIN(first_value) trong warehouse, sai gì? Nên dùng nguồn/giới hạn nào?

### Bài 12 — Không có event là nonretained hay censored?

Một user thuộc A, không có value_action D28 và event source đã được QA đầy đủ. Một user khác thuộc D, không có value_action D28 vì D28 chưa tới. Kết quả đúng của hai người khác nhau thế nào?

### Bài 13 — SQL cohort maturity

Viết điều kiện SQL để quyết định exact D28 mature với target date cohort_date+28 và trusted day=14/12/2026. Tại sao COUNT returners=0 chưa đủ để xuất 0%?

### Bài 14 — Python end-to-end

Chạy các khối Python mục 6–9:

1. Tạo 24 user_id và 51 events.
2. Tạo bảng entry cohort chính xác.
3. Đếm D2/D7/D28 theo cohort.
4. Giữ đúng ba ô NA.
5. Xác minh tỷ lệ gộp 12/24, 10/18 và 5/12.

### Bài 15 — R end-to-end

Chạy các khối base R mục 15. Kết quả mature mask và pooled rates phải giống Python ở đâu? Vì sao ví dụ không cần random seed?

### Bài 16 — Trực quan hóa

Thiết kế heatmap retention có bốn hàng và ba cột. Quy định rõ cách mã hóa 0%, NA và tỷ lệ có dữ liệu; viết một alt text hai đến ba câu cho người không nhìn được hình.

### Bài 17 — Dữ liệu tới muộn và watermark

Sự kiện value_action của U13 ở D7 xảy ra **14/12 11:00 UTC** nhưng được nhận **15/12 08:00 UTC**. Báo cáo chạy 15/12 00:00 sẽ gặp lỗi gì nếu chưa chờ đủ? Phân biệt target date mature theo lịch và dữ liệu đủ theo ingestion.

### Bài 18 — Kaplan–Meier (dữ liệu riêng)

Với K01–K06 ở mục 12, tính survival sau biến cố ngày 2, 5 và 9. Tại sao không lấy 4/6 thay cho KM một cách máy móc? Vì sao kết quả KM không phải exact D9 retention?

### Bài 19 — Opt-out (tình huống riêng)

Một user được xác thực có first_value D0 nhưng thu hồi quyền thu thập client analytics ở D3; hệ thống vẫn có booking ledger được phép dùng cho báo cáo nghiệp vụ.

Có được ghi “không active D7=0” chỉ vì không có client event? Nêu cách mô tả giới hạn, nguồn thay thế và nguyên tắc quyền dữ liệu.

### Bài 20 — Maturity trong A/B test

Treatment và control randomize cùng ngày nhưng nhiều người treatment chỉ có first_value sau randomization. Analyst lọc “những người đã first_value đủ 28 ngày” rồi gọi hiệu D28 là ITT. Sai ở đâu? Nên xác định đơn vị và estimand thế nào?

### Bài 21 — Thay đổi KPI theo nhu cầu

Một công cụ quyết toán chỉ cần dùng mỗi tháng, nhưng PM chọn D7 exact retention và gắn nhãn “churn” cho ai không active ngày 7. Hãy đề xuất retention metric thay thế và điều kiện maturity của metric ấy.

### Bài 22 — Viết báo cáo quyết định

Viết 6–8 câu cho lãnh đạo tóm tắt D7/D28 của dữ liệu giả lập, bao gồm đúng mẫu số mature, ba ô NA, cảnh báo không so population khác nhau và kế hoạch cập nhật dữ liệu.

### Gợi ý tự đối chiếu

1. **Bài 1:** D2 target=14/12 **mature**; D7 target=19/12 **chưa**; D28 target=09/01/2027 **chưa**. Cần biết ngày cuối được quan sát đáng tin và ngày kết thúc target.
2. **Bài 2:** B: D2=18/11, D7=23/11, D28=14/12, **cả ba mature**. C: D2=09/12 và D7=14/12 **mature**, D28=04/01/2027 **chưa**.
3. **Bài 3:** A: **3/6=50%, 4/6≈66,67%, 3/6=50%**. Exact-day event không cần liên tục; U05 có thể trở lại D28 mà không active D7.
4. **Bài 4:** **NA/pending**, không phải 0%. Target D28 của C là **04/01/2027**; cần hết ngày đó và đủ ingestion/watermark mới chốt.
5. **Bài 5:** D7 mature A/B/C: **(4+2+4)/18=10/18≈55,56%**. Lỗi thêm D vào mẫu: **10/24≈41,67%**.
6. **Bài 6:** D28 đúng A/B: **(3+2)/12=5/12≈41,67%**. Sai lấy toàn bộ: **5/24≈20,83%**. Chênh lệch **20,83 pp**.
7. **Bài 7:** A+B D7 **6/12=50%**, D28 **5/12≈41,67%**. Tổng D7 10/18 có thêm cohort C; hai mẫu khác nhau về thời kỳ và thành phần.
8. **Bài 8:** U06: D7 exact **0**, D1–D7 window **1** vì có D2. U05 D28 exact **1**. D7–D13 mature khi **hết D13** (và log đủ tin cậy).
9. **Bài 9:** Với snapshot 15/12 00:00 và buffer 48h, last trusted completed day **12/12**. D2 mature **A/B/C**; D7 **A/B**; D28 **A**.
10. **Bài 10:** D2 **9/18=50%**, D7 **6/12=50%**, D28 **3/6=50%**. D28 được tính từ **một cohort A** thay vì A+B, không chứng minh thay đổi hành vi.
11. **Bài 11:** Người dùng cũ có thể bị nhận nhầm là new cohort; cần nguồn activation toàn lịch sử, lookback đủ hoặc nêu rõ first-observed chứ không gọi first-ever.
12. **Bài 12:** A-D28 với nguồn đủ mà không có event ⇒ **0**. D-D28 chưa đủ ngày ⇒ **NA/unknown**. Cần phân biệt missing event do tracking với không hoạt động đã quan sát đầy đủ.
13. **Bài 13:** `cohort_date + 28 <= DATE '2026-12-14'` sau khi xác minh nguồn hoàn chỉnh. Chỉ khi true mới xuất 0/positive; false xuất **NULL**.
14. **Bài 14:** **24 first_value**, **27 value_action**, **51 tổng event**; maturity D2 4 cohort, D7 3 cohort, D28 2 cohort; các ô thiếu là C-D28, D-D7, D-D28; pooled **50%, 55,56%, 41,67%**.
15. **Bài 15:** R có **24 user, 51 event, 4 cohort**, maturity và tỷ lệ trùng bảng Python. Dữ liệu khai báo cố định, **không có lấy mẫu ngẫu nhiên**.
16. **Bài 16:** 0% theo thang màu tỷ lệ; NA màu trung tính có nhãn “chưa đủ thời gian”. Alt text ví dụ: “Bảng cohort A/B có D28 50%/33,33%; C/D chưa đủ ngày D28. D7 C là 66,67%, D chưa đủ D7. Các tỷ lệ chưa chứng minh tác động nguyên nhân.”
17. **Bài 17:** Nếu báo cáo chạy trước khi U13 được ingest, D7 của C có thể bị tính thiếu (3/6 thay vì 4/6). D7 đã qua hết theo lịch, nhưng **chưa đủ sự kiện đáng tin** nếu không có watermark; chờ/cập nhật snapshot.
18. **Bài 18:** KM survival sau D2 **5/6**, sau D5 **1/2**, sau D9 **1/4**; cumulative first return **75%**. K04 censor ở D7 nên không coi là nonreturner D9; đây là xác suất đã có **first return tới ngày 9**, không phải active đúng ngày 9.
19. **Bài 19:** Không mặc định 0 khi client event không được phép quan sát. Phải tuân chính sách, ghi khả năng observability/nhóm excluded được phê duyệt, và nếu định nghĩa outcome phù hợp có thể đo booking bằng ledger được phép; không tự fingerprint hoặc backfill.
20. **Bài 20:** first_value là biến có thể phát sinh **sau assignment**, lọc theo nó có thể là post-treatment selection; không gọi mẫu “đã activated” là ITT của tất cả randomized units. Chốt t0/eligibility trước randomization hoặc định nghĩa estimand khác và nêu giới hạn.
21. **Bài 21:** Dùng **next-cycle retention**, **tỷ lệ công việc tháng tiếp theo hoàn tất đúng hạn** hoặc retention theo cửa sổ nhu cầu; maturity cần **đến cuối kỳ nhu cầu tiếp theo + độ trễ nguồn**.
22. **Bài 22:** Ví dụ: “Tại snapshot 15/12/2026 00:00 UTC, D7 exact retention quan sát được của ba cohort trưởng thành A/B/C là **10/18=55,56%**. D28 chỉ quan sát đủ ở A/B, với **5/12=41,67%**. Cohort C chưa mature D28, còn D chưa mature D7 và D28; các ô này hiển thị NA chứ không phải 0%. D7 và D28 tổng hợp từ **các tập cohort khác nhau**, nên không thể đọc phần chênh như một survival curve. Khi cần so cùng quần thể A/B, D7 là **6/12=50%** và D28 là **5/12=41,67%**. Nhóm sẽ kiểm tra watermark, identity, event completeness và lưu snapshot trước khi cập nhật cohort mới. Không kết luận một thay đổi sản phẩm gây ảnh hưởng chỉ từ tỷ lệ mô tả.”

## Kết luận

**Cohort chưa trưởng thành không phải cohort churn.** Với exact Dk retention, trước tiên phải xác nhận **cả ngày mục tiêu Dk đã trôi qua và mọi sự kiện quan trọng đã được quan sát đủ**. Cohort hoặc user chưa có follow-up đầy đủ phải nhận **NA/pending**, không bị ép thành 0% vì “chưa thấy sự kiện”. Ngược lại, khi nguồn theo dõi đã đầy đủ mà user không active vào ngày mature, **0** là outcome hợp lệ theo định nghĩa.

Trong ví dụ DATA_ANALYTICS, **24 user** được chia vào bốn cohort. Tại snapshot 15/12/2026 00:00 UTC, D2 đúng là **12/24=50%**, D7 là **10/18≈55,56%**, D28 là **5/12≈41,67%**; ba ô cohort chưa mature được giữ **NA**. Cần nhìn cả **watermark, coverage, cohort mix, retention window và dữ liệu lịch sử**, không chỉ những ô có màu trong heatmap. Python, SQL và R giúp đảm bảo phép đếm có thể tái lập, còn phân tích survival, dự báo hay A/B test đòi hỏi giả định và thiết kế riêng. Một báo cáo giữ chân tốt phải nói rõ **đã biết gì, chưa thể biết gì và khi nào dữ liệu mới đủ**, từ đó hỗ trợ **khuyến nghị kinh doanh có căn cứ**.
