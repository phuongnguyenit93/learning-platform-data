# Phân tích dữ liệu theo thời gian, thực thể và phân khúc

Một báo cáo cho thấy số lượt học tập tăng 20% trong tháng này. Nhưng điều gì đã thực sự thay đổi? Có thể số học viên hoạt động tăng, mỗi học viên hoạt động nhiều hơn, một nhóm khóa học mới được mở, hoặc dữ liệu của những ngày cuối tháng chưa được ghi nhận đầy đủ. Nếu chỉ nhìn tổng số, ta chưa phân biệt được những khả năng đó.

**Phân tích dữ liệu khám phá (Exploratory Data Analysis, EDA)** theo thời gian, thực thể và phân khúc giúp trả lời ba câu hỏi liên kết:

- **Khi nào** dữ liệu thay đổi? Xu hướng, mùa vụ, chu kỳ, đột biến hoặc độ trễ nào xuất hiện?
- **Ai/cái gì** tạo ra thay đổi? Mỗi học viên, khóa học, lớp học, thiết bị hoặc khách hàng có hành vi ra sao?
- **Nhóm nào** khác nhau? Chênh lệch có còn tồn tại khi so sánh các nhóm trong cùng điều kiện không?

Bài học thuộc chương **Khám phá dữ liệu** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. EDA theo ba chiều trên là bước giúp hiểu cấu trúc dữ liệu, chọn cách chia tập và phát hiện vấn đề trước khi xây dựng mô hình. **Mẫu hình quan sát được chưa tự chứng minh quan hệ nhân quả hoặc khả năng dự báo ở tương lai.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định đúng **đơn vị quan sát (grain)**, khóa thực thể, thời điểm sự kiện và thời điểm dữ liệu được ghi nhận.
2. Phân biệt dữ liệu sự kiện (event data), dữ liệu ảnh chụp trạng thái (snapshot) và dữ liệu bảng theo thực thể–thời gian (panel).
3. Chọn độ hạt thời gian, cửa sổ tổng hợp và mẫu số phù hợp để so sánh công bằng.
4. Phân tích xu hướng, mùa vụ, độ trễ, tự tương quan, điểm bất thường và thay đổi phân phối theo thời gian.
5. So sánh thực thể và phân khúc bằng thống kê có mẫu số, phân bố, độ bất định và cỡ mẫu rõ ràng.
6. Phát hiện những sai lệch do dữ liệu thiếu, thay đổi thành phần nhóm, Simpson's paradox, dữ liệu tương lai và rò rỉ mục tiêu.
7. Viết quy trình EDA bằng pandas có thể lặp lại và tạo đầu vào đáng tin cậy cho bước xây dựng đặc trưng, huấn luyện và đánh giá mô hình.

## 2. Ba trục phân tích và câu hỏi tương ứng

| Trục | Đơn vị/cách nhìn | Câu hỏi thường gặp | Kết quả hữu ích |
| --- | --- | --- | --- |
| **Thời gian** | Giờ, ngày, tuần, tháng hoặc thời điểm xảy ra sự kiện | Xu hướng có tăng? Có khác biệt cuối tuần? Thay đổi bắt đầu từ khi nào? | Chuỗi thời gian, phân rã mùa vụ, rolling statistics, phát hiện điểm bất thường. |
| **Thực thể (entity)** | Một học viên, khóa học, lớp, tài khoản, thiết bị hoặc đơn hàng | Ai có hành vi khác biệt? Một thực thể có bao nhiêu lần quan sát? | Phân phối theo thực thể, lịch sử, tần suất, mức biến động và bảng panel. |
| **Phân khúc (segment)** | Nhóm theo thuộc tính hoặc điều kiện đã định nghĩa | Nhóm mới/cũ, loại khóa, kênh, khu vực có khác nhau không? | Bảng so sánh nhóm, biểu đồ phân tầng, cohort và phân tích tương tác. |

Ba trục này nên được phân tích cùng nhau. Ví dụ, tổng lượt truy cập tăng theo ngày nhưng chỉ do một nhóm khóa học mới mở; các khóa học cũ không thay đổi. Nếu không phân đoạn theo khóa học và theo thời gian, ta có thể diễn giải nhầm tăng trưởng của thành phần dữ liệu thành tăng hoạt động của từng khóa.

### 2.1. Định nghĩa rõ câu hỏi trước khi vẽ

Một câu hỏi EDA tốt chỉ rõ:

- **Đại lượng:** số học viên hoạt động, lượt học, thời gian hoàn thành hay tỷ lệ nộp bài?
- **Đơn vị:** mỗi lượt sự kiện, mỗi học viên/ngày hay mỗi khóa học/tuần?
- **Khoảng thời gian:** theo giờ địa phương, ngày lịch, tuần học hay 7 ngày trượt?
- **Tập đủ điều kiện:** học viên đã ghi danh, học viên có hoạt động, hay mọi tài khoản?
- **Phân nhóm:** nhóm được xác định tại thời điểm nào, theo thuộc tính nào?
- **Mục đích:** mô tả dữ liệu, kiểm tra chất lượng, tìm giả thuyết hay chuẩn bị đặc trưng cho dự báo?

Ví dụ, “tỷ lệ hoàn thành tăng” chưa đủ rõ. Có thể cần định nghĩa: **trong số lượt ghi danh đã đủ 30 ngày quan sát, tỷ lệ hoàn thành học phần trong vòng 30 ngày là bao nhiêu theo tháng ghi danh?** Mẫu số và cửa sổ theo dõi là một phần của định nghĩa metric.

## 3. Xác định grain, thực thể và thời gian

Trước khi tổng hợp, cần biết một dòng dữ liệu đại diện cho điều gì. Đây là **grain** của bảng.

### 3.1. Sự kiện, snapshot và panel

| Dạng dữ liệu | Một dòng đại diện cho | Ví dụ cột | Phù hợp để |
| --- | --- | --- | --- |
| **Event table** | Một sự kiện đã xảy ra | event_id, entity_id, event_time, event_type | Đếm, tính tần suất, dựng chuỗi thời gian và lịch sử hành vi. |
| **Snapshot table** | Trạng thái của một thực thể tại thời điểm chụp | entity_id, snapshot_date, status, balance | Theo dõi trạng thái, thay đổi giữa các lần chụp. |
| **Panel table** | Một thực thể tại một kỳ thời gian | entity_id, period, target, features | So sánh cùng thực thể qua nhiều kỳ, mô hình hóa dữ liệu lặp. |
| **Dimension table** | Một thực thể hoặc thuộc tính mô tả | entity_id, region, signup_date, course_type | Gắn nhãn/thuộc tính vào sự kiện hoặc panel theo đúng hiệu lực thời gian. |

Ví dụ event table:

~~~text
event_id | learner_id | event_time          | event_type       | course_id
E001     | L01        | 2026-03-01 08:10:00 | open_lesson      | C10
E002     | L01        | 2026-03-01 08:15:00 | submit_quiz      | C10
E003     | L02        | 2026-03-01 09:05:00 | open_lesson      | C10
~~~

Trong bảng này, ba dòng là ba **sự kiện**, không phải ba học viên. Nếu muốn tính số học viên hoạt động trong ngày, phải đếm learner_id **phân biệt** theo ngày, không đếm số dòng. Nếu muốn tính số lượt tương tác, đếm sự kiện theo định nghĩa đã chọn.

### 3.2. Khóa và tính duy nhất

Một khóa có thể là:

- event_id duy nhất cho từng sự kiện.
- Cặp (learner_id, snapshot_date) duy nhất cho bảng snapshot mỗi ngày.
- Cặp (learner_id, course_id, enrollment_date) cho một lượt ghi danh.

Không được mặc định learner_id là duy nhất trong event table. Ngược lại, nếu snapshot được kỳ vọng một dòng mỗi học viên mỗi ngày mà có nhiều dòng trùng khóa, việc tính trung bình hoặc đếm số học viên sẽ sai.

Các kiểm tra ban đầu:

1. Đếm số dòng, số khóa phân biệt và số khóa trùng.
2. Kiểm tra null ở khóa và thời gian.
3. Xem nhiều dòng trùng khóa là lỗi ghi trùng, bản cập nhật nhiều phiên bản hay một grain khác chưa được mô tả.
4. Đối chiếu các bản ghi đầu/cuối và phân bố theo nguồn.
5. Ghi rõ quy tắc khử trùng lặp, không âm thầm xóa các dòng trông giống nhau.

### 3.3. Event time và processing time

Hai mốc thời gian thường bị nhầm:

- **Event time:** thời điểm sự kiện thực sự xảy ra hoặc được hệ thống nghiệp vụ ghi nhận là xảy ra.
- **Processing/ingestion time:** thời điểm dữ liệu đến kho hoặc được xử lý.

Ví dụ, một học viên nộp bài lúc 23:58 nhưng hệ thống đồng bộ lúc 00:07 ngày hôm sau. Phân tích theo event time đặt sự kiện vào ngày trước; phân tích theo ingestion time đặt nó vào ngày sau. Cả hai có thể hữu ích cho câu hỏi khác nhau, nhưng không thể tráo đổi mà không ghi rõ.

Nếu dữ liệu có cả hai cột, hãy xem **độ trễ**:

\[
\text{ingestion\_delay}
=\text{processing\_time}-\text{event\_time}.
\]

Phân tích độ trễ theo nguồn và thời gian giúp phát hiện một ngày có số sự kiện thấp do **chưa đồng bộ xong**. Không kết luận hoạt động giảm khi cửa sổ dữ liệu chưa hoàn chỉnh.

### 3.4. Múi giờ và ranh giới ngày

Một timestamp nên có múi giờ hoặc có quy tắc xác định múi giờ nguồn. Nếu dữ liệu lưu UTC nhưng báo cáo theo giờ Việt Nam, cần chuyển đổi trước khi gom nhóm theo ngày địa phương:

\[
\text{local\_time}
=\text{UTC time}\rightarrow\text{Asia/Ho\_Chi\_Minh}.
\]

Nếu nguồn gửi timestamp không có timezone, **không tự gán UTC** nếu thực tế là giờ địa phương. Phải biết quy ước nguồn rồi mới localize; nếu không, các sự kiện gần nửa đêm có thể bị đẩy sang ngày sai.

Ví dụ trong Python:

~~~python
import pandas as pd

# Trường hợp nguồn đã ghi timestamp có offset hoặc được quy ước là UTC:
events["event_time_utc"] = pd.to_datetime(
    events["event_time"], utc=True, errors="coerce"
)
events["event_time_local"] = (
    events["event_time_utc"].dt.tz_convert("Asia/Ho_Chi_Minh")
)

# Trường hợp nguồn là giờ địa phương không có timezone:
# chỉ dùng khi hợp đồng dữ liệu xác nhận đúng quy ước này.
local_naive = pd.to_datetime(
    events["event_time"], errors="coerce"
)
events["event_time_local"] = local_naive.dt.tz_localize(
    "Asia/Ho_Chi_Minh",
    ambiguous="NaT",
    nonexistent="NaT",
)
~~~

Đoạn thứ hai cần xử lý các timestamp mơ hồ/không tồn tại nếu múi giờ có chuyển đổi giờ mùa hè; Việt Nam hiện không áp dụng chuyển đổi giờ mùa hè, nhưng dữ liệu từ quốc gia khác có thể có. **Không dùng cả hai cách cho cùng một cột**; chọn theo hợp đồng dữ liệu thực tế.

## 4. Chọn độ hạt thời gian và cách tổng hợp

Một chuỗi theo phút có thể rất nhiễu; tổng theo tháng lại có thể che mất đột biến ngắn. Độ hạt phải xuất phát từ quyết định cần hỗ trợ.

### 4.1. Các độ hạt thường gặp

| Độ hạt | Hữu ích khi | Rủi ro |
| --- | --- | --- |
| Giây/phút | Theo dõi sự cố, độ trễ, tải hệ thống | Nhiễu cao, dữ liệu lớn, nhiều khoảng trống. |
| Giờ | Lập lịch hỗ trợ, phát hiện giờ cao điểm | Mẫu nhỏ trong mỗi giờ; hiệu ứng ngày/ca. |
| Ngày | Theo dõi hoạt động, lỗi, hoàn thành hằng ngày | Ngày cuối chưa đầy đủ, ngày lễ/tuần khác nhau. |
| Tuần | Xu hướng học tập hoặc kinh doanh theo tuần | Ranh giới tuần và tuần không đủ ngày có thể khác nhau. |
| Tháng | Mùa vụ dài, báo cáo quản trị | Ít điểm thời gian, khó phát hiện biến động ngắn. |

Nên giữ **timestamp gốc** và tạo các cột thời gian dẫn xuất (ngày, tuần, tháng, thứ trong tuần, giờ) có quy tắc rõ ràng. Đừng chỉ lưu dữ liệu đã gom tháng vì sẽ khó quay lại điều tra đột biến theo ngày.

### 4.2. Count, distinct count, rate và ratio

Các đại lượng dưới đây trả lời câu hỏi khác nhau:

- **Event count:** số dòng/sự kiện trong khoảng.
- **Distinct entity count:** số thực thể khác nhau có ít nhất một sự kiện.
- **Rate:** số sự kiện trên một đơn vị phơi nhiễm, ví dụ lượt yêu cầu/giờ mở cửa.
- **Ratio/rate of success:** số thành công chia cho số trường hợp đủ điều kiện.

Ví dụ: 100 lượt đăng nhập trong ngày có thể đến từ 100 học viên, hoặc từ 10 học viên mỗi người đăng nhập 10 lần. Tổng lượt đăng nhập bằng nhau, nhưng số người hoạt động và mức tập trung hoàn toàn khác.

Khi mẫu số khác nhau, so sánh **tỷ lệ** thường công bằng hơn số tuyệt đối:

\[
\text{completion rate}
=\frac{\text{số lượt ghi danh hoàn thành}}
{\text{số lượt ghi danh đủ điều kiện quan sát}}.
\]

Mẫu số phải được định nghĩa chính xác. Nếu một học viên chưa đủ thời gian để hoàn thành trong cửa sổ 30 ngày, đưa họ vào mẫu số của tỷ lệ 30 ngày sẽ làm tỷ lệ thấp giả tạo.

### 4.3. Tỷ lệ tổng hợp là tỷ số của tổng

Khi gộp nhiều nhóm, không nên lấy trung bình đơn giản các tỷ lệ nếu mẫu số khác nhau:

\[
\text{rate}_{\text{overall}}
=\frac{\sum_g \text{success}_g}
{\sum_g \text{eligible}_g}.
\]

Ví dụ nhóm A có 90 thành công trên 100 trường hợp (90%), nhóm B có 1 thành công trên 10 trường hợp (10%). Tỷ lệ chung là:

\[
\frac{90+1}{100+10}
=\frac{91}{110}\approx82{,}7\%.
\]

Trung bình không trọng số của hai tỷ lệ là \((90\%+10\%)/2=50\%\), không phải tỷ lệ chung. Hai số đều có thể hữu ích, nhưng trả lời câu hỏi khác nhau: tỷ lệ chung theo **trường hợp** so với trung bình hiệu suất **mỗi nhóm**.

### 4.4. Exposure và khoảng thời gian không bằng nhau

Nếu một cửa hàng mở 12 giờ còn cửa hàng khác mở 8 giờ, so sánh số đơn tuyệt đối có thể không công bằng. Cần tính:

\[
\text{orders per open hour}
=\frac{\text{orders}}{\text{open hours}}.
\]

Với dữ liệu đếm theo thời gian, exposure có thể là giờ hoạt động, số người có nguy cơ, số lượt truy cập hoặc tổng thời gian quan sát. Cần kiểm tra exposure có được đo nhất quán và có liên quan tới quá trình phát sinh sự kiện không.

### 4.5. Khoảng trống thời gian không đồng nghĩa số lượng bằng 0

Không có dòng dữ liệu trong một ngày có thể nghĩa là:

1. Đã quan sát đầy đủ và không có sự kiện (**zero event**).
2. Nguồn dữ liệu không gửi bản ghi (**missing feed**).
3. Hệ thống ngừng hoạt động (**outage**).
4. Đối tượng không thuộc tập đủ điều kiện (**not at risk/not enrolled**).

Chỉ trường hợp thứ nhất mới được tự động điền số 0. Điền 0 cho một ngày mất dữ liệu sẽ tạo ra xu hướng giảm giả. Nên xây lịch quan sát hoặc bảng calendar để xác định những ngày **đáng lẽ phải có dữ liệu**.

## 5. Khám phá mẫu hình theo thời gian

Chuỗi thời gian là một dãy quan sát được sắp xếp theo thời điểm. Thứ tự này mang thông tin: tráo ngẫu nhiên các dòng có thể giữ histogram nhưng phá hủy xu hướng, mùa vụ và tự tương quan.

### 5.1. Xu hướng, mùa vụ và biến động bất thường

- **Xu hướng (trend):** mức dài hạn tăng, giảm hoặc ổn định.
- **Mùa vụ (seasonality):** mẫu hình lặp lại theo chu kỳ có độ dài tương đối cố định, ví dụ thứ trong tuần hoặc tháng trong năm.
- **Chu kỳ (cycle):** dao động dài hạn không nhất thiết lặp theo chu kỳ cố định.
- **Nhiễu/dao động ngẫu nhiên:** biến thiên còn lại sau khi mô tả các cấu trúc chính.
- **Điểm bất thường (anomaly):** quan sát khác đáng kể so với bối cảnh; có thể là lỗi dữ liệu, sự cố hoặc một sự kiện thật.
- **Điểm thay đổi (change point):** thời điểm cơ chế hoặc mức phân phối có thể chuyển sang trạng thái khác.

Một biểu diễn khám phá thường dùng:

\[
y_t=\text{trend}_t+\text{seasonality}_t+\text{residual}_t
\]

Đây là dạng phân rã cộng tính minh họa. Nếu biên độ mùa vụ tăng theo mức chuỗi, dạng nhân tính hoặc biến đổi log có thể phù hợp hơn; không được mặc định phép cộng luôn đúng.

### 5.2. Tổng hợp theo ngày và thứ trong tuần

Với event table có cột thời gian đã chuẩn hóa:

~~~python
import pandas as pd

# Giả sử event_time_local đã là datetime có timezone phù hợp.
events = events.dropna(subset=["event_time_local", "learner_id"])

# Số sự kiện theo ngày:
daily_events = (
    events.set_index("event_time_local")
    .resample("D")
    .size()
    .rename("event_count")
)

# Số học viên phân biệt hoạt động theo ngày:
daily_learners = (
    events.groupby(events["event_time_local"].dt.floor("D"))["learner_id"]
    .nunique()
    .rename("active_learners")
)

# Thứ trong tuần: 0 = Monday, ..., 6 = Sunday trong pandas.
events["weekday"] = events["event_time_local"].dt.dayofweek
weekday_summary = (
    events.groupby("weekday")
    .agg(
        event_count=("event_id", "count"),
        active_learners=("learner_id", "nunique"),
    )
)
~~~

Lưu ý:

- **resample("D").size()** tạo số dòng/sự kiện; nó **không** tự tính số thực thể phân biệt.
- Nếu event_id có thể null hoặc lặp, count khác nunique; cần xác định khóa sự kiện trước khi đếm.
- Các ngày đầu/cuối chuỗi có thể không có đủ giờ quan sát. Nên lọc theo khoảng dữ liệu đầy đủ hoặc đánh dấu partial window.
- Nếu có ngày nguồn không gửi dữ liệu, resample có thể tạo khoảng trống. Chỉ fillna(0) sau khi đã xác minh đó là ngày được quan sát đầy đủ nhưng không có sự kiện.

### 5.3. Rolling statistics và so sánh cửa sổ

Trung bình trượt giúp làm dịu dao động ngắn:

\[
\operatorname{MA}_w(t)=\frac{1}{w}
\sum_{j=0}^{w-1}y_{t-j}.
\]

Trong pandas:

~~~python
daily = daily_events.asfreq("D").to_frame()

# Không điền zero một cách mặc định; giữ NaN để nhìn thấy ngày thiếu.
daily["mean_7d"] = daily["event_count"].rolling(
    window=7, min_periods=7
).mean()
daily["std_7d"] = daily["event_count"].rolling(
    window=7, min_periods=7
).std()

# So sánh với cửa sổ trước, không bao gồm ngày hiện tại.
daily["previous_7d_mean"] = (
    daily["event_count"].shift(1).rolling(7, min_periods=7).mean()
)
daily["change_vs_previous"] = (
    daily["event_count"] - daily["previous_7d_mean"]
)
~~~

Một cửa sổ 7 ngày **theo số hàng** chỉ có nghĩa là 7 ngày lịch nếu chuỗi đã được đưa về tần suất ngày và xử lý ngày thiếu đúng cách. Nếu muốn 7 ngày trượt theo thời gian thực trên dữ liệu timestamp, pandas còn hỗ trợ cửa sổ theo thời gian như **"7D"**; cần chú ý quy tắc biên cửa sổ và timestamp.

Không nên dùng trung bình trượt để thay thế dữ liệu gốc. Nó làm mất đỉnh ngắn và có thể che độ trễ hoặc thay đổi đột ngột. Giữ song song chuỗi gốc và chuỗi đã làm mượt.

### 5.4. Lag và tự tương quan

**Lag** là giá trị của chuỗi ở một thời điểm trước:

\[
\operatorname{lag}_k(y_t)=y_{t-k}.
\]

Tự tương quan ở độ trễ \(k\) mô tả mức liên hệ tuyến tính giữa \(y_t\) và \(y_{t-k}\). Có thể xem ACF để tìm mẫu hình lặp theo ngày/tuần hoặc độ bền của cú sốc:

~~~python
from statsmodels.graphics.tsaplots import plot_acf
import matplotlib.pyplot as plt

# Ví dụ chỉ dùng sau khi xác định chuỗi ngày liên tục và xử lý missing hợp lý.
series = daily["event_count"].dropna()
plot_acf(series, lags=28)
plt.tight_layout()
plt.show()
~~~

Nếu số lượt học tập thứ Hai tương quan với thứ Hai tuần trước, có thể tồn tại mùa vụ tuần. Nhưng ACF cao cũng có thể do xu hướng chưa được xử lý. Cần xem đồ thị chuỗi, sai phân hoặc phần dư sau khi loại cấu trúc đã mô hình hóa.

**Không dùng dropna() một cách vô thức** nếu nó làm hai ngày cách nhau một khoảng thời gian trở thành hai hàng kề nhau. Với chuỗi thời gian, khoảng cách thời gian giữa quan sát phải được bảo toàn; có thể cần giữ chỉ số ngày và chọn phương pháp xử lý missing phù hợp.

### 5.5. Phân biệt xu hướng với thay đổi thành phần

Giả sử tổng lượt tương tác tăng:

\[
\text{total}_t=\sum_{g=1}^{G}\text{events}_{g,t}.
\]

Tổng tăng có thể do:

- mỗi nhóm tăng cường độ hoạt động;
- số lượng thực thể trong từng nhóm tăng;
- có thêm nhóm mới;
- tỷ trọng các nhóm thay đổi;
- cửa sổ quan sát dài hơn hoặc độ bao phủ dữ liệu tốt hơn.

Vì vậy, nên vẽ **tổng số**, **số thực thể đủ điều kiện**, **số thực thể hoạt động** và **rate theo exposure** cạnh nhau. Nếu tổng tăng nhưng rate mỗi học viên ổn định, nguyên nhân có thể là quy mô người dùng tăng chứ không phải cường độ tương tác.

### 5.6. Điểm bất thường không đồng nghĩa lỗi

Một ngày tăng gấp ba có thể là:

1. Lỗi nạp trùng dữ liệu.
2. Chiến dịch hoặc đợt thi.
3. Sự cố hệ thống khiến nhiều yêu cầu hỗ trợ cùng xuất hiện.
4. Thay đổi cách ghi nhận sự kiện.

EDA nên đánh dấu và điều tra điểm bất thường trước khi xóa. Loại ngoại lệ chỉ vì nó làm biểu đồ khó nhìn có thể xóa chính hiện tượng quan trọng cần phát hiện. Ghi rõ **quy tắc đánh dấu**, **nguyên nhân xác minh được** và **cách xử lý**.

## 6. Phân tích theo thực thể

Phân tích tổng thể cho biết bức tranh chung; phân tích theo thực thể cho biết **độ không đồng nhất** ẩn phía sau bức tranh đó.

### 6.1. Chọn định nghĩa “hoạt động”

Một học viên có thể mở trang nhưng không học, xem video nhưng không hoàn thành bài tập, hoặc hoàn thành bài mà không đăng nhập lại. Không có một định nghĩa hoạt động phù hợp mọi câu hỏi.

Ví dụ các định nghĩa:

- **Active by event:** có ít nhất một sự kiện trong khoảng.
- **Active by meaningful action:** có sự kiện có ý nghĩa như làm bài, xem bài học đủ thời lượng hoặc gửi câu hỏi.
- **Retained:** quay lại trong cửa sổ thời gian đã xác định sau lần đầu.
- **Completed:** đạt tiêu chí hoàn thành được quy định trước.

Định nghĩa phải được giữ nhất quán giữa các kỳ và nhóm. Nếu hệ thống đổi tên hoặc thêm loại sự kiện, cần kiểm tra khả năng so sánh trước/sau.

### 6.2. Phân phối hoạt động theo thực thể

Với event table, có thể tính số sự kiện mỗi học viên:

~~~python
activity_by_learner = (
    events.groupby("learner_id")
    .agg(
        event_count=("event_id", "count"),
        active_days=("event_time_local", lambda s: s.dt.date.nunique()),
        first_event=("event_time_local", "min"),
        last_event=("event_time_local", "max"),
        course_count=("course_id", "nunique"),
    )
)

display(activity_by_learner.describe(
    percentiles=[0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
))
~~~

Đọc phân vị thay vì chỉ trung bình:

- Trung vị thấp nhưng trung bình cao có thể cho thấy một số thực thể hoạt động cực mạnh.
- Phân vị 90/99 giúp nhìn mức hoạt động cao, nhưng cần kiểm tra mẫu nhỏ và thực thể bất thường.
- Số ngày hoạt động và số sự kiện khác nhau: một người có 100 sự kiện trong một ngày không giống người có một sự kiện mỗi ngày trong 100 ngày.
- Một thực thể có ít sự kiện không nhất thiết là “kém”; có thể họ chỉ mới gia nhập hoặc không thuộc tập đủ điều kiện toàn kỳ.

### 6.3. Panel thực thể–thời gian

Một bảng panel có một hàng cho mỗi thực thể và kỳ:

| learner_id | date | event_count | active | course_type |
| --- | --- | ---: | ---: | --- |
| L01 | 2026-03-01 | 2 | 1 | recorded |
| L01 | 2026-03-02 | 0 | 0 | recorded |
| L02 | 2026-03-01 | 1 | 1 | live |
| L02 | 2026-03-02 | 3 | 1 | live |

Hàng có event_count = 0 chỉ được tạo khi **học viên đã thuộc tập đủ điều kiện và ngày đó đã quan sát đầy đủ**. Nếu L02 chỉ ghi danh ngày 2, không nên tạo hàng ngày 1 với số 0 rồi coi là không hoạt động.

Panel hữu ích để:

- So sánh thay đổi trong cùng thực thể.
- Tách biến động trong thực thể khỏi khác biệt giữa thực thể.
- Tạo đặc trưng trượt theo thời gian mà không trộn dữ liệu tương lai.
- Kiểm tra mức độ thiếu kỳ, số ngày quan sát và thời điểm tham gia/rời khỏi tập.

### 6.4. Within-entity và between-entity

Giả sử học viên L01 trung bình học 4 bài mỗi tuần, L02 trung bình 1 bài mỗi tuần. Khác biệt giữa hai người là **between-entity**. Nếu L01 học từ 2 lên 6 bài sau một thay đổi lịch học, đó là **within-entity**.

Gộp cả hai loại biến động có thể gây diễn giải sai. Một mô hình dự báo có thể cần đặc trưng:

- Mức hoạt động lịch sử của chính thực thể.
- Độ lệch so với mức trung bình cá nhân.
- Thay đổi gần đây so với lịch sử.
- Khác biệt của thực thể so với nhóm cùng loại.

Khi tạo đặc trưng này, cần chỉ dùng lịch sử có sẵn tại thời điểm dự báo. Trung bình toàn kỳ của một học viên có thể chứa **tương lai** nếu dùng để dự báo ở giữa kỳ.

### 6.5. Thực thể có vòng đời và độ phơi nhiễm khác nhau

Một học viên ghi danh ngày đầu tháng có nhiều ngày để tạo sự kiện hơn học viên ghi danh ngày cuối tháng. So sánh tổng hoạt động mà không xét số ngày đủ điều kiện sẽ thiên lệch.

Có thể báo:

- Tổng sự kiện trong toàn kỳ.
- Số ngày đủ điều kiện.
- Tỷ lệ ngày hoạt động trên ngày đủ điều kiện.
- Sự kiện trên ngày hoạt động hoặc trên tuần quan sát.
- Thời gian kể từ lần đầu ghi danh.

Nếu mục tiêu là dự báo rời bỏ, cần định nghĩa thời điểm bắt đầu quan sát, thời điểm kết thúc, censoring và nhãn rời bỏ. Người chưa rời bỏ khi kết thúc dữ liệu không mặc nhiên là “không bao giờ rời bỏ”.

## 7. Phân tích theo phân khúc

Phân khúc là nhóm quan sát được tạo theo một hoặc nhiều thuộc tính. Ví dụ: loại khóa học, khu vực, kênh đăng ký, nhóm thiết bị, tháng ghi danh hoặc mức kinh nghiệm.

### 7.1. Thuộc tính tĩnh và thuộc tính thay đổi theo thời gian

Một thuộc tính như **ngày đăng ký đầu tiên** thường tương đối cố định; thuộc tính như **trạng thái gói dịch vụ**, **khu vực hiện tại** hoặc **loại khóa học đang học** có thể thay đổi.

Khi phân đoạn dữ liệu lịch sử, phải biết thuộc tính được ghi nhận:

- Tại thời điểm xảy ra sự kiện.
- Tại thời điểm tạo báo cáo hiện tại.
- Hay là giá trị mới nhất được áp ngược về toàn bộ lịch sử.

Ví dụ một học viên chuyển từ gói miễn phí sang trả phí tháng 5. Nếu gắn nhãn “trả phí” cho tất cả sự kiện tháng 1–4, ta vô tình dùng **thông tin tương lai** để phân tích nhóm ở quá khứ. Cần bảng dimension có hiệu lực theo thời gian (valid-from/valid-to) hoặc snapshot thuộc tính tại thời điểm sự kiện.

### 7.2. Chọn biến phân khúc có ý nghĩa

Một phân khúc hữu ích thường:

1. Liên quan tới câu hỏi nghiệp vụ hoặc giả thuyết cần kiểm tra.
2. Có định nghĩa ổn định và có thể tái tạo.
3. Có đủ số quan sát để thống kê không quá nhiễu.
4. Không được xác định từ kết quả tương lai nếu đang phân tích dự báo.
5. Có thể diễn giải và sử dụng hợp lệ theo quyền dữ liệu.

Không nên chia quá nhiều nhóm chỉ để tìm ra một chênh lệch có vẻ nổi bật. Khi kiểm tra hàng trăm phân khúc, một số khác biệt lớn có thể xuất hiện do ngẫu nhiên.

### 7.3. Bảng so sánh phân khúc có mẫu số

Một bảng EDA nên có cả **số lượng** và **tỷ lệ**:

| Phân khúc | Đủ điều kiện | Thành công | Tỷ lệ | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Kênh A | 100 | 72 | 72% | Mẫu lớn hơn. |
| Kênh B | 20 | 18 | 90% | Tỷ lệ cao nhưng bất định lớn hơn. |
| Kênh C | 0 | 0 | Không xác định | Không có mẫu số, không được gán 0%. |

Tỷ lệ 90% ở nhóm B không tự chứng minh nhóm B tốt hơn A. Chênh lệch có thể do mẫu nhỏ, nhóm người khác nhau, thời điểm, độ khó của khóa hoặc quy trình chọn người. Nên kèm khoảng tin cậy hoặc khoảng bất định khi mục tiêu là so sánh suy luận, và nêu rõ cỡ mẫu.

### 7.4. Simpson's paradox: kết luận đổi chiều khi gộp nhóm

**Simpson's paradox** xảy ra khi một xu hướng xuất hiện trong từng nhóm riêng lẻ nhưng biến mất hoặc đảo chiều sau khi gộp các nhóm do tỷ trọng nhóm khác nhau.

Ví dụ giả định về tỷ lệ hoàn thành:

| Nhóm độ khó | Chương trình A | Tỷ lệ A | Chương trình B | Tỷ lệ B |
| --- | ---: | ---: | ---: | ---: |
| Khóa dễ | 90/100 | 90% | 19/20 | 95% |
| Khóa khó | 1/10 | 10% | 80/100 | 80% |
| **Tổng** | **91/110** | **82,7%** | **99/120** | **82,5%** |

Trong **từng nhóm độ khó**, B có tỷ lệ cao hơn A. Nhưng tỷ lệ tổng hợp của A lại nhỉnh hơn B vì A có nhiều lượt ở nhóm dễ, còn B có nhiều lượt ở nhóm khó. Kết luận tổng không thể thay thế kết luận có điều kiện theo nhóm.

Điều này không có nghĩa luôn phải phân tầng theo mọi thuộc tính. Cần chọn nhóm theo câu hỏi, cơ chế sinh dữ liệu và mục tiêu quyết định; nếu không, phân tầng quá mức có thể tạo bảng rất thưa hoặc che đi tổng tác động cần biết.

### 7.5. Tránh diễn giải nhân quả từ chênh lệch phân khúc

Nếu nhóm A hoàn thành nhiều hơn nhóm B, không thể kết luận việc thuộc nhóm A **gây ra** hoàn thành cao hơn. Các nhóm có thể khác về:

- Trình độ ban đầu hoặc mức độ sẵn sàng.
- Thời điểm tham gia và thời gian được quan sát.
- Độ khó khóa học, giảng viên hoặc khối lượng bài.
- Cách tuyển chọn hoặc điều kiện được đưa vào nhóm.
- Mức độ thiếu dữ liệu và tỷ lệ rời khỏi hệ thống.

EDA giúp tìm giả thuyết và phát hiện biến gây nhiễu tiềm năng. Để ước lượng tác động, cần thiết kế nghiên cứu hoặc phương pháp nhân quả phù hợp; bảng so sánh thô không đủ.

## 8. Cohort và vòng đời thực thể

Phân tích cohort nhóm các thực thể theo một mốc khởi đầu chung, ví dụ tháng ghi danh, tuần đăng ký hoặc lần đầu sử dụng sản phẩm. Sau đó so sánh hành vi ở **cùng khoảng thời gian kể từ khi bắt đầu**.

### 8.1. Cohort khác với nhóm theo lịch

- **Calendar period:** tất cả quan sát trong tháng 5, bất kể thực thể bắt đầu khi nào.
- **Cohort period:** các thực thể bắt đầu trong tháng 5; theo dõi họ ở tuần 0, tuần 1, tuần 2...

Nếu một học viên ghi danh ngày 2 và người khác ghi danh ngày 28, so sánh hoạt động ngày lịch của cả hai có thể không công bằng. Cohort đưa mỗi người về cùng mốc “thời gian kể từ lúc ghi danh”.

### 8.2. Định nghĩa retention rõ ràng

Một định nghĩa retention cần nêu:

- Mốc bắt đầu: ghi danh, đăng ký tài khoản hay lần hoạt động đầu tiên?
- Hành động quay lại được tính là gì?
- Cửa sổ: ngày 1, ngày 7, tuần 2 hay khoảng thời gian linh hoạt?
- Mẫu số: toàn bộ cohort ban đầu hay những người còn đủ điều kiện quan sát?
- Xử lý người ghi danh gần cuối dữ liệu như thế nào?

Ví dụ retention D7 có thể là tỷ lệ học viên trong cohort có ít nhất một hành động có ý nghĩa vào **ngày thứ 7 sau ghi danh**. Một định nghĩa khác là có hành động trong **cửa sổ ngày 7–13**. Hai cách không giống nhau; cần đặt tên và mô tả chính xác.

### 8.3. Ma trận cohort

| Cohort ghi danh | Tuần 0 | Tuần 1 | Tuần 2 | Tuần 3 |
| --- | ---: | ---: | ---: | ---: |
| Tháng 1 | 100% | 55% | 42% | 35% |
| Tháng 2 | 100% | 60% | 46% | Chưa đủ dữ liệu |
| Tháng 3 | 100% | 52% | Chưa đủ dữ liệu | Chưa đủ dữ liệu |

Các số là **minh họa**. Ô “chưa đủ dữ liệu” không phải 0%; cohort mới chưa có đủ thời gian quan sát tuần tương ứng. Nếu hiển thị thành 0, người đọc sẽ tưởng tất cả học viên đã rời đi.

### 8.4. Tạo cohort và hoạt động theo tuần bằng pandas

Giả sử có bảng ghi danh với một dòng mỗi học viên, và bảng sự kiện có nhiều dòng mỗi học viên:

~~~python
import pandas as pd

enrollments = enrollments.copy()
events = events.copy()

enrollments["signup_date"] = pd.to_datetime(
    enrollments["signup_date"], errors="coerce"
).dt.normalize()
events["event_date"] = pd.to_datetime(
    events["event_time_local"], errors="coerce"
).dt.tz_localize(None).dt.normalize()

# Chỉ lấy sự kiện được định nghĩa là hoạt động có ý nghĩa.
meaningful_events = events[
    events["event_type"].isin(["submit_quiz", "complete_lesson"])
].copy()

first_signup = enrollments[["learner_id", "signup_date"]].drop_duplicates(
    "learner_id"
)
activity = meaningful_events.merge(
    first_signup, on="learner_id", how="inner"
)
activity["week_index"] = (
    (activity["event_date"] - activity["signup_date"]).dt.days // 7
)
activity = activity[activity["week_index"] >= 0]

active_by_cohort = (
    activity.groupby(["signup_date", "week_index"])["learner_id"]
    .nunique()
    .rename("active_learners")
    .reset_index()
)

cohort_size = (
    first_signup.groupby("signup_date")["learner_id"]
    .nunique()
    .rename("cohort_size")
    .reset_index()
)

cohort = active_by_cohort.merge(cohort_size, on="signup_date")
cohort["retention"] = (
    cohort["active_learners"] / cohort["cohort_size"]
)
~~~

Đoạn code là **khung minh họa**, cần bổ sung kiểm tra khóa duy nhất, timezone, thời điểm cắt dữ liệu và cửa sổ quan sát trước khi dùng. Nếu nhiều dòng ghi danh cho một học viên, không được tùy tiện giữ dòng đầu tiên: phải chọn đúng đơn vị cohort (tài khoản hay lượt ghi danh). Nếu một học viên ghi danh nhiều khóa, khóa kết hợp có thể là (learner_id, course_id, enrollment_id).

Ở ví dụ này, event_time_local phải là timestamp đã chuyển về múi giờ địa phương trước đó; tz_localize(None) chỉ bỏ thông tin timezone sau khi đã giữ nguyên giờ địa phương để tính ngày. signup_date được giả định là ngày địa phương không có timezone. Hai cột phải cùng hệ quy chiếu ngày. Khi tạo retention cho tuần chưa kết thúc ở cuối tập dữ liệu, cần đánh dấu **chưa đủ thời gian theo dõi** và không coi phần thiếu hoạt động là retention bằng 0.

## 9. Kết hợp thời gian, thực thể và phân khúc

Phân tích theo ba chiều giúp trả lời câu hỏi cụ thể hơn tổng hợp một chiều:

| Câu hỏi | Phân tích gợi ý |
| --- | --- |
| Số học viên hoạt động tăng có phải vì mỗi người hoạt động nhiều hơn? | Theo dõi distinct learners và event/learner theo thời gian. |
| Một nhóm khóa có mức giảm hoạt động bất thường không? | Chuỗi theo ngày × course segment; so với cùng thứ trong tuần. |
| Học viên mới có hành vi khác học viên cũ không? | Cohort theo tháng ghi danh, theo dõi cùng tuần tuổi. |
| Tỷ lệ hoàn thành khác nhau có do độ khó khóa học không? | Phân tầng theo độ khó, giảng viên và cohort; giữ mẫu số đủ điều kiện. |
| Một đợt tăng đột biến có tập trung ở một nhóm không? | Phân tích entity contribution và segment contribution tại khoảng thời gian đó. |

### 9.1. Bảng panel theo ngày và phân khúc

Một bảng tổng hợp phù hợp có thể có grain:

\[
(\text{date},\ \text{course\_type},\ \text{region})
\]

và các cột:

- Số học viên đủ điều kiện.
- Số học viên hoạt động phân biệt.
- Số sự kiện có ý nghĩa.
- Số lượt hoàn thành.
- Tỷ lệ hoạt động và tỷ lệ hoàn thành.
- Số bản ghi thiếu hoặc chưa đồng bộ.

Không nên chỉ lưu tỷ lệ; cần lưu **tử số và mẫu số** để có thể tính lại tỷ lệ, khoảng bất định và tổng hợp chính xác.

### 9.2. Phân tích đóng góp vào thay đổi tổng

Nếu tổng sự kiện từ kỳ trước sang kỳ sau tăng, có thể tách thay đổi:

\[
\Delta E_g=E_{g,\text{new}}-E_{g,\text{old}},
\qquad
\Delta E_{\text{total}}=\sum_g\Delta E_g.
\]

Tính đóng góp từng nhóm giúp biết nhóm nào giải thích phần lớn biến động. Nhưng đóng góp là **mô tả số học**, không phải tác động nhân quả; một nhóm có thể tăng do chiến dịch, thay đổi tuyển chọn hoặc lỗi dữ liệu.

### 9.3. Phân tích thực thể dẫn dắt thay đổi

Một số ít thực thể có thể tạo phần lớn sự kiện. Có thể xem:

- Tỷ lệ tổng sự kiện do top 1%, top 10% thực thể tạo ra.
- Phân phối số sự kiện mỗi thực thể.
- Mức tập trung theo khóa, lớp hoặc kênh.
- Thay đổi của cùng thực thể trước/sau một mốc.

Chỉ số tập trung cần diễn giải theo mục tiêu. Trong hệ thống hỗ trợ, một vài tài khoản tạo nhiều yêu cầu có thể là dấu hiệu lỗi; trong khóa học video, một nhóm học viên học chuyên sâu có thể hoàn toàn bình thường.

## 10. Chất lượng dữ liệu khi phân tích theo ba chiều

EDA có thể tạo ra kết luận sai nếu dữ liệu thiếu, trùng hoặc lệch thời điểm. Cần kiểm tra chất lượng trước và trong khi tổng hợp.

### 10.1. Bốn trạng thái không được đánh đồng

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **Zero** | Đã quan sát đầy đủ, giá trị thực sự bằng 0. | Giữ 0; đây là thông tin. |
| **Missing** | Giá trị đáng lẽ được ghi nhận nhưng không có. | Giữ thiếu, điều tra nguyên nhân; chọn phương pháp xử lý theo cơ chế thiếu. |
| **Not applicable / not at risk** | Thực thể chưa tham gia hoặc không thuộc tập đủ điều kiện. | Đánh dấu ngoài phạm vi, không đưa vào mẫu số không phù hợp. |
| **Censored / chưa đủ thời gian** | Kết quả chưa thể quan sát đến hết cửa sổ theo dõi. | Ghi thời gian theo dõi; dùng phương pháp phù hợp như phân tích sống còn khi cần. |

Ví dụ một học viên ghi danh ngày 28 và báo cáo được tạo ngày 30. Học viên này mới có hai ngày quan sát; không thể gán “không hoàn thành trong 30 ngày” chỉ vì đến ngày 30 chưa thấy kết quả.

### 10.2. Cơ chế thiếu dữ liệu

Ba khái niệm thường gặp:

- **MCAR (Missing Completely At Random):** xác suất thiếu không phụ thuộc dữ liệu quan sát hoặc chưa quan sát.
- **MAR (Missing At Random):** sau khi điều kiện hóa theo biến quan sát, xác suất thiếu không còn phụ thuộc giá trị đang thiếu.
- **MNAR (Missing Not At Random):** xác suất thiếu còn phụ thuộc giá trị chưa quan sát hoặc cơ chế tạo ra giá trị đó.

Không thể xác định MCAR/MAR/MNAR chỉ bằng một biểu đồ. Cần hiểu quy trình ghi nhận. Ví dụ người dùng có kết nối kém có thể thiếu sự kiện nhiều hơn; khi đó các quan sát thiếu không ngẫu nhiên theo nhóm.

### 10.3. Kiểm tra trùng lặp và sự kiện đến muộn

Một số kiểm tra:

~~~python
# Các kiểm tra cần có event_id và event_time đã parse.
duplicate_event_ids = events["event_id"].duplicated(keep=False)
null_keys = events[["event_id", "learner_id"]].isna().any(axis=1)
invalid_times = events["event_time_local"].isna()

quality_summary = {
    "rows": len(events),
    "duplicate_event_id_rows": int(duplicate_event_ids.sum()),
    "rows_with_null_key": int(null_keys.sum()),
    "rows_with_invalid_time": int(invalid_times.sum()),
}
print(quality_summary)

# Nếu có processing_time, xem độ trễ đồng bộ.
events["ingestion_delay_hours"] = (
    events["processing_time"] - events["event_time_utc"]
).dt.total_seconds() / 3600
~~~

Đây là kiểm tra **đếm dòng có vấn đề**, không tự xóa chúng. Nếu một sự kiện được gửi lại nhiều lần nhưng có cùng event_id, có thể giữ phiên bản mới nhất theo quy tắc nguồn; nếu nhiều event_id khác nhau nhưng cùng nội dung, phải hiểu liệu đó là hai hành động thật hay lỗi phát sinh.

### 10.4. Outlier và giá trị không hợp lệ

Phân tích theo thực thể thường tạo phân phối lệch phải: phần lớn học viên có ít sự kiện, một số rất tích cực. Không nên xóa mọi giá trị cao hơn Q3 + 1,5 IQR một cách máy móc.

Phân biệt:

- **Lỗi dữ liệu:** timestamp nằm ngoài khoảng hệ thống hoạt động, số lượng âm không thể có, mã thực thể sai.
- **Giá trị cực đoan nhưng hợp lệ:** học viên dùng hệ thống nhiều, chiến dịch tăng tải, khóa học có bài tập đặc biệt.
- **Khác biệt do grain:** một dòng là một click trong nguồn này nhưng một dòng là một phiên trong nguồn khác.

Nếu dùng log transform hoặc winsorization cho mô hình sau này, phải ghi quy tắc, fit ngưỡng trên train khi cần và giữ khả năng truy ngược số liệu gốc. EDA nên báo cả kết quả trước và sau xử lý nếu quyết định đó ảnh hưởng kết luận.

## 11. Tổng hợp và phân đoạn bằng pandas

Một quy trình thực tế thường tạo bảng tổng hợp theo **thời gian × phân khúc**, sau đó nối với mẫu số hoặc bảng đủ điều kiện.

### 11.1. Tổng hợp số sự kiện và số thực thể

~~~python
daily_segment = (
    events.groupby([
        pd.Grouper(key="event_time_local", freq="D"),
        "course_type",
    ])
    .agg(
        event_count=("event_id", "count"),
        active_learners=("learner_id", "nunique"),
    )
    .reset_index()
    .rename(columns={"event_time_local": "date"})
)
~~~

Nếu cần tỷ lệ học viên hoạt động, cần có bảng **eligible learners theo ngày và phân khúc**:

~~~python
# eligible_daily phải có một dòng cho mỗi learner đủ điều kiện mỗi ngày.
eligible_counts = (
    eligible_daily.groupby(["date", "course_type"])["learner_id"]
    .nunique()
    .rename("eligible_learners")
    .reset_index()
)

segment_metrics = daily_segment.merge(
    eligible_counts,
    on=["date", "course_type"],
    how="outer",
)

segment_metrics["active_learners"] = (
    segment_metrics["active_learners"].fillna(0)
)
segment_metrics["activity_rate"] = (
    segment_metrics["active_learners"]
    / segment_metrics["eligible_learners"]
)
~~~

Đoạn code giả định các ngày trong eligible_daily đã được xác định đầy đủ và các nhóm có cùng quy tắc định nghĩa. Trước khi điền 0 cho số active ở một tổ hợp không có dòng, cần xác nhận ngày đó có đủ dữ liệu sự kiện; nếu feed bị thiếu, phép merge sẽ biến missing thành zero sai. Khi mẫu số bằng 0, activity_rate phải để thiếu/không xác định, không ép thành 0.

### 11.2. Tránh trung bình của trung bình

Giả sử lớp A có 10 học viên, trung bình 8 bài/người; lớp B có 100 học viên, trung bình 4 bài/người. Trung bình của hai lớp là 6 bài/lớp, nhưng trung bình mỗi học viên là:

\[
\frac{10\cdot8+100\cdot4}{10+100}
=\frac{480}{110}\approx4{,}36.
\]

Nếu câu hỏi là hoạt động của một học viên điển hình trong toàn bộ tập, phải dùng tổng số bài chia tổng số học viên (hoặc trung bình trên bảng thực thể). Nếu câu hỏi là hiệu suất trung bình của một lớp điển hình, trung bình không trọng số của các lớp có thể đúng. **Chọn trọng số theo đơn vị mà câu hỏi muốn đại diện.**

### 11.3. Tạo đặc trưng lịch sử không nhìn trước

Giả sử bảng panel có một hàng mỗi học viên/ngày, đã sắp xếp theo thời gian và có event_count. Một đặc trưng số sự kiện 7 ngày **trước ngày hiện tại**:

~~~python
panel = panel.sort_values(["learner_id", "date"]).copy()

panel["events_previous_7d"] = (
    panel.groupby("learner_id")["event_count"]
    .transform(
        lambda s: s.shift(1).rolling(window=7, min_periods=7).sum()
    )
)
~~~

Lệnh shift(1) loại ngày hiện tại khỏi cửa sổ. Tuy nhiên, cửa sổ theo 7 hàng chỉ tương đương 7 ngày lịch khi panel đã đầy đủ một hàng cho mỗi học viên/ngày đủ điều kiện. Nếu thiếu ngày, cần tạo lịch quan sát đúng hoặc dùng rolling theo thời gian với chỉ số datetime và xử lý cửa sổ cẩn thận.

Không dùng đặc trưng tính từ toàn bộ lịch sử sau khi kết thúc khóa học để dự báo rời bỏ ở tuần 2. Cần chốt **prediction time**, rồi chỉ lấy sự kiện trước thời điểm đó.

### 11.4. Phân đoạn theo thuộc tính có hiệu lực thời gian

Nếu thuộc tính thay đổi theo thời gian, dimension nên có khoảng hiệu lực:

| learner_id | segment | valid_from | valid_to |
| --- | --- | --- | --- |
| L01 | free | 2026-01-01 | 2026-05-01 |
| L01 | paid | 2026-05-01 | chưa kết thúc |

Khi gắn thuộc tính vào event, chọn dòng có:

\[
\text{valid\_from}\le\text{event\_time}
<\text{valid\_to}.
\]

Nếu valid_to chưa có, có thể xem là vô hạn trong mô hình dữ liệu. Cần kiểm tra các khoảng hiệu lực không chồng lấn và không có khoảng trống bất thường. Không nối dimension chỉ bằng learner_id rồi gắn **segment hiện tại** cho mọi sự kiện lịch sử.

## 12. Chọn biểu đồ cho đúng câu hỏi

Biểu đồ cần làm rõ đơn vị, mẫu số và chiều so sánh. Không có một loại biểu đồ phù hợp cho mọi phân tích.

| Câu hỏi | Biểu đồ nên cân nhắc | Điều cần thể hiện |
| --- | --- | --- |
| Tổng hoạt động thay đổi theo thời gian? | Line chart | Trục thời gian đều, khoảng thiếu, mốc sự kiện và cửa sổ đầy đủ. |
| Các nhóm có xu hướng khác nhau? | Multi-line hoặc small multiples | Giữ cùng thang đo; tránh quá nhiều đường chồng nhau. |
| Phân phối hoạt động theo học viên? | Histogram, ECDF, box/violin plot | Cỡ mẫu, đơn vị, phân vị và ngoại lệ. |
| Mức hoạt động thay đổi theo giờ và thứ? | Heatmap giờ × thứ | Mẫu số/exposure theo từng ô; màu không thay thế số lượng. |
| Cohort giữ chân qua thời gian? | Heatmap cohort × tuổi cohort | Ô chưa đủ quan sát phải để trống hoặc gắn nhãn riêng. |
| Tỷ lệ hoàn thành theo phân khúc? | Dot plot có khoảng tin cậy | Tử số, mẫu số, độ bất định và thứ tự nhóm. |
| Mỗi nhóm đóng góp bao nhiêu vào thay đổi? | Bar chart hoặc waterfall | Mốc so sánh và tổng thay đổi có kiểm tra số học. |
| Quan hệ giữa hai đại lượng theo thực thể? | Scatter plot, hexbin | Mỗi điểm là gì, mức chồng lấn và nhóm ngoại lệ. |

### 12.1. Đường thời gian không được tự động nối qua khoảng thiếu

Nếu ngày 4 và ngày 8 có dữ liệu nhưng ngày 5–7 mất nguồn, đường line chart nối thẳng hai điểm có thể tạo cảm giác biến động liên tục. Cần giữ khoảng trống, tô vùng dữ liệu chưa hoàn chỉnh hoặc vẽ thêm chỉ báo chất lượng dữ liệu.

### 12.2. Cùng thang đo hay trục riêng?

Khi so sánh nhóm, cùng trục y giúp nhận biết chênh lệch thực. Trục riêng cho từng nhóm có thể làm những xu hướng nhỏ trông giống nhau hoặc làm khác biệt có vẻ lớn. Nếu cần dùng trục kép, phải ghi rõ đơn vị và giải thích vì sao.

### 12.3. Tránh biểu đồ tỷ lệ không có cỡ mẫu

Một nhóm 1/2 = 50% và một nhóm 500/1000 = 50% có tỷ lệ bằng nhau nhưng độ bất định rất khác. Hiển thị mỗi tỷ lệ mà không có số lượng sẽ làm người đọc đánh giá quá cao những nhóm nhỏ. Dùng nhãn n, khoảng tin cậy hoặc chú giải cỡ mẫu khi cần.

## 13. Chia dữ liệu theo thời gian và thực thể để chuẩn bị mô hình

EDA là bước chuẩn bị cho mô hình hóa; những gì phát hiện ở đây ảnh hưởng trực tiếp tới cách tạo đặc trưng và đánh giá.

### 13.1. Chốt prediction time

Với mỗi dòng huấn luyện, cần xác định:

- **Prediction time:** thời điểm mô hình được phép đưa ra dự đoán.
- **Feature window:** khoảng lịch sử được phép dùng, kết thúc không muộn hơn prediction time.
- **Outcome window:** khoảng tương lai dùng để xác định nhãn.
- **Label availability time:** thời điểm nhãn thực sự có thể biết và dùng để huấn luyện.

Ví dụ dự báo học viên có hoàn thành trong 14 ngày tiếp theo tại cuối ngày 7:

~~~text
Ngày 1 ---------------- Ngày 7 | Ngày 8 ---------------- Ngày 21
        FEATURE WINDOW         |          OUTCOME WINDOW
                                ^
                         PREDICTION TIME
~~~

Không được dùng sự kiện ngày 8–21 để tạo đặc trưng cho dự đoán cuối ngày 7. Khi chia train/test theo thời gian, còn cần bảo đảm nhãn của các dòng train đã sẵn sàng **trước** thời điểm mô phỏng bắt đầu validation/test; nếu nhãn đến muộn, cần gap hoặc purge phù hợp.

### 13.2. Tránh rò rỉ do thực thể lặp lại

Nếu cùng học viên có nhiều dòng theo tuần, chia ngẫu nhiên từng dòng có thể đưa tuần 1 vào train và tuần 2 vào test. Mô hình có thể tận dụng đặc điểm riêng của người đã thấy, trong khi mục tiêu thật là dự báo cho học viên mới.

Chọn cách chia theo mục tiêu:

- Dự báo kỳ tiếp theo cho **cùng tập thực thể**: chia theo thời gian, giữ các thông tin lịch sử hợp lệ.
- Dự báo cho **thực thể chưa từng thấy**: chia theo entity/group; nếu tương lai cũng quan trọng, kết hợp group và time.
- Dự báo cho **các nhóm/chi nhánh mới**: giữ nguyên toàn bộ nhóm đó ở test nếu đây là tình huống triển khai.

Không có split đúng cho mọi mục tiêu. Phải viết rõ câu hỏi tổng quát hóa là sang **thời gian mới**, **thực thể mới**, **nhóm mới** hay kết hợp.

### 13.3. Tạo lag/rolling mà không nhìn tương lai

Ví dụ đặc trưng số sự kiện của 7 ngày trước thời điểm dự báo:

~~~python
panel = panel.sort_values(["learner_id", "date"]).copy()

panel["events_previous_7d"] = (
    panel.groupby("learner_id")["event_count"]
    .transform(
        lambda s: s.shift(1).rolling(7, min_periods=7).sum()
    )
)

# Nếu nhãn là hoàn thành trong 14 ngày tiếp theo:
# label phải được tính từ các sự kiện sau prediction_time,
# và không được đưa vào tập đặc trưng.
~~~

Trước khi dùng:

1. Kiểm tra panel có đúng một hàng mỗi học viên/ngày đủ điều kiện.
2. Xử lý ngày thiếu theo lịch quan sát, không tự điền zero.
3. Kiểm tra cửa sổ có đủ 7 ngày; nếu không, đánh dấu thiếu hoặc định nghĩa lại.
4. Xác nhận event_time không vượt prediction time.
5. Tạo nhãn từ outcome window tách biệt và chỉ dùng khi nhãn đã sẵn sàng.

## 14. Quy trình EDA có thể lặp lại

Một quy trình có thể dùng cho bài toán mới:

1. **Viết câu hỏi và định nghĩa metric:** đại lượng, đơn vị, mẫu số, cửa sổ thời gian và mục đích.
2. **Xác định grain và khóa:** một dòng là event, snapshot, entity hay entity-period?
3. **Kiểm tra chất lượng:** khóa trùng, missing, timestamp, độ trễ, đơn vị, miền giá trị và độ bao phủ.
4. **Chuẩn hóa thời gian:** timezone, event time, processing time, ngày lịch và calendar.
5. **Khám phá tổng thể theo thời gian:** trend, seasonality, rolling, lag, anomaly và drift.
6. **Khám phá theo thực thể:** số lần quan sát, phân phối hoạt động, vòng đời, độ tập trung và biến động trong/giữa thực thể.
7. **Phân đoạn và cohort:** định nghĩa nhóm tại đúng thời điểm, báo tử số/mẫu số, xem hiệu ứng thành phần và Simpson's paradox.
8. **Kiểm tra tương tác giữa ba trục:** ngày × nhóm × thực thể; tìm nhóm hoặc thời điểm tạo ra thay đổi.
9. **Ghi giả thuyết và giới hạn:** điều đã thấy, điều chưa biết, dữ liệu cần bổ sung và cách kiểm chứng.
10. **Chuẩn bị cho mô hình:** prediction time, feature/outcome window, split theo thời gian/nhóm và kế hoạch chống leakage.

~~~mermaid
flowchart TD
    A["Câu hỏi và định nghĩa metric"] --> B["Grain, entity, khóa và timestamp"]
    B --> C["Kiểm tra chất lượng và độ bao phủ"]
    C --> D["EDA theo thời gian"]
    C --> E["EDA theo thực thể"]
    C --> F["EDA theo phân khúc/cohort"]
    D --> G["Kết hợp ba chiều và giải thích mẫu hình"]
    E --> G
    F --> G
    G --> H["Ghi giả thuyết, sai lệch và giới hạn"]
    H --> I["Prediction time, feature/label window, split"]
    I --> J["Xây dựng và đánh giá mô hình"]
~~~

### 14.1. Nhật ký EDA tối thiểu

Mỗi phát hiện quan trọng nên ghi:

| Trường | Ví dụ nội dung |
| --- | --- |
| Câu hỏi | Hoạt động theo ngày có giảm trong nhóm khóa live không? |
| Dữ liệu | Bảng event, phiên bản và khoảng thời gian được dùng. |
| Grain | Một dòng mỗi sự kiện; khóa event_id. |
| Metric | Số học viên phân biệt/ngày và sự kiện/học viên đủ điều kiện. |
| Phân nhóm | course_type tại thời điểm event. |
| Phát hiện | Số sự kiện giảm, số học viên hoạt động ổn định. |
| Kiểm tra tiếp | Độ trễ ingestion, ngày chưa đủ dữ liệu và thay đổi taxonomy event. |
| Giới hạn | Chưa chứng minh nguyên nhân; cần đối chiếu nguồn và kỳ sau. |
| Quyết định mô hình | Có thể tạo đặc trưng lag theo ngày sau khi hoàn tất calendar. |

Nhật ký này giúp nhóm khác tái hiện phát hiện mà không cần dựa vào ảnh chụp biểu đồ hoặc trí nhớ người phân tích.

## 15. Những lỗi thường gặp khi phân tích ba chiều

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Đếm số dòng thay vì số thực thể phân biệt | Báo cáo active users cao hơn thực tế. | Xác định grain; dùng distinct count đúng khóa. |
| Gom theo ngày trước khi đổi timezone | Sự kiện gần nửa đêm vào sai ngày. | Chuẩn hóa timezone trước khi resample. |
| Coi ngày không có dòng là zero | Tạo xu hướng giảm giả khi feed bị lỗi. | Đối chiếu lịch quan sát và trạng thái nguồn. |
| So sánh tổng giữa nhóm có exposure khác nhau | Nhóm hoạt động lâu hơn có số lượng lớn hơn tự nhiên. | Báo rate với mẫu số/phơi nhiễm phù hợp. |
| Lấy trung bình không trọng số của các tỷ lệ | Tỷ lệ tổng sai khi mẫu số nhóm khác nhau. | Dùng tỷ số tổng nếu câu hỏi là trung bình theo đối tượng. |
| Gắn phân khúc hiện tại cho lịch sử | Rò rỉ thông tin tương lai và phân nhóm sai. | Dùng thuộc tính tại event time hoặc SCD hiệu lực thời gian. |
| Chỉ xem tổng, không phân tầng | Bỏ sót Simpson's paradox hoặc nhóm bất thường. | So sánh theo nhóm có căn cứ và báo mẫu số. |
| Dùng số liệu cohort chưa đủ thời gian | Cohort mới trông có retention thấp giả. | Đánh dấu cửa sổ chưa hoàn tất/censored. |
| Dùng rolling không shift | Đặc trưng chứa giá trị hiện tại hoặc tương lai. | Xác định prediction time và shift trước khi tính. |
| Chia ngẫu nhiên các dòng panel | Cùng thực thể xuất hiện ở train và test, đánh giá quá lạc quan. | Chia theo thời gian hoặc entity tùy mục tiêu tổng quát hóa. |
| Xóa outlier tự động | Loại bỏ sự kiện thật hoặc sự cố cần phát hiện. | Điều tra nguyên nhân, lưu quy tắc và so sánh trước/sau. |
| Thử quá nhiều phân khúc rồi chỉ báo nhóm nổi bật | Tăng nguy cơ kết luận giả do nhiều phép so sánh. | Định trước giả thuyết, ghi số phép thử và xác nhận trên dữ liệu mới. |
| Diễn giải chênh lệch mô tả thành nhân quả | Quyết định can thiệp dựa trên quan hệ chưa được xác minh. | Thiết kế nghiên cứu nhân quả phù hợp. |

## 16. Bài tập thực hành

Hãy tự giải trước khi xem gợi ý. Mọi số liệu trong các bài dưới đây là **dữ liệu giả định cho mục đích học tập**.

### Bài A — Xác định grain và phép đếm

Một bảng có 10.000 dòng sự kiện trong một ngày, 1.200 learner_id phân biệt và 300 course_id phân biệt. Một học viên có thể tạo nhiều sự kiện và học nhiều khóa.

1. Nếu câu hỏi là số tương tác, đại lượng nào cần báo?
2. Nếu câu hỏi là số học viên hoạt động, đại lượng nào cần báo?
3. Có thể lấy 10.000 chia 1.200 và gọi đó là số học viên trung bình mỗi khóa không? Vì sao?

### Bài B — Tỷ lệ và mẫu số

Nhóm A có 90 hoàn thành trên 100 lượt ghi danh đủ điều kiện. Nhóm B có 1 hoàn thành trên 10 lượt đủ điều kiện.

1. Tính tỷ lệ từng nhóm.
2. Tính tỷ lệ chung theo lượt ghi danh.
3. Tính trung bình không trọng số của hai tỷ lệ.
4. Hai kết quả sau cùng khác nhau vì lý do gì?

### Bài C — Simpson's paradox

Dùng bảng sau:

| Nhóm độ khó | A | B |
| --- | ---: | ---: |
| Dễ | 90/100 | 19/20 |
| Khó | 1/10 | 80/100 |

Tính tỷ lệ từng nhóm và tỷ lệ gộp của A, B. Chương trình nào có tỷ lệ cao hơn trong từng nhóm? Chương trình nào có tỷ lệ gộp cao hơn? Giải thích sự đảo chiều.

### Bài D — Chọn đúng thời gian

Một sự kiện xảy ra lúc 23:55 ngày 10/04 theo giờ Việt Nam. Kho dữ liệu nhận sự kiện lúc 16:58 UTC ngày 10/04.

1. Hai timestamp biểu diễn cùng thời điểm hay hai thời điểm khác nhau?
2. Nếu báo cáo theo ngày Việt Nam, sự kiện thuộc ngày nào?
3. Nếu nhóm theo ingestion date theo UTC, sự kiện thuộc ngày nào?
4. Điều gì có thể sai nếu timestamp địa phương không có timezone nhưng bị parse như UTC?

### Bài E — Event time và processing time

Trong 100 sự kiện của ngày D, 25 sự kiện được đồng bộ sang ngày D+1. Báo cáo theo processing time cho thấy D giảm 25% và D+1 tăng tương ứng.

1. Có đủ cơ sở kết luận hoạt động người dùng thay đổi không?
2. Nên dùng timestamp nào cho phân tích hành vi?
3. Processing time vẫn hữu ích cho câu hỏi nào?

### Bài F — Cohort chưa đủ theo dõi

Hai cohort có cùng 100 học viên. Cohort tháng 1 đã được theo dõi đủ 4 tuần; cohort tháng 3 mới chỉ có 2 tuần dữ liệu. Bảng retention tháng 3 hiển thị tuần 3 và tuần 4 bằng 0.

1. Vì sao cách hiển thị này sai?
2. Nên biểu diễn các ô chưa quan sát như thế nào?
3. Nếu muốn so sánh tuần 1, tuần 2 giữa hai cohort, điều kiện dữ liệu nào cần bảo đảm?

### Bài G — Tạo đặc trưng không nhìn trước

Mô hình dự báo tại cuối ngày 7 xem học viên có hoàn thành trong ngày 8–21 hay không. Một đặc trưng được tính là tổng số bài hoàn thành từ ngày 1–21.

1. Đặc trưng này có hợp lệ không?
2. Đề xuất một feature window và một outcome window phù hợp.
3. Vì sao chia ngẫu nhiên các dòng theo tuần có thể làm kết quả đánh giá quá lạc quan?

### Bài H — Phân biệt zero và missing

Ngày thứ Ba không có dòng sự kiện cho một khóa học. Log hệ thống cho thấy pipeline ingestion bị gián đoạn trong cả ngày. Ngày thứ Tư có nguồn hoạt động bình thường nhưng không có sự kiện.

1. Ngày nào có thể xem là zero event?
2. Ngày nào phải xem là missing/unknown?
3. Nếu điền 0 cho cả hai ngày, xu hướng sẽ bị ảnh hưởng ra sao?

### Bài I — Chọn biểu đồ

Chọn biểu đồ phù hợp cho từng câu hỏi:

1. Phân phối số sự kiện mỗi học viên trong 30 ngày.
2. Tỷ lệ retention theo tháng ghi danh và tuần tuổi.
3. Số sự kiện theo giờ trong từng thứ.
4. Xu hướng hoạt động theo ngày của 4 loại khóa.
5. Tỷ lệ hoàn thành theo 20 phân khúc có cỡ mẫu rất khác nhau.

Nêu thêm một thông tin bắt buộc cần hiển thị để tránh hiểu sai mỗi biểu đồ.

## 17. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. Báo **10.000 sự kiện** nếu event table có grain một dòng/sự kiện và khóa sự kiện hợp lệ.
2. Báo **1.200 học viên phân biệt hoạt động**.
3. Không. 10.000/1.200 là số sự kiện trung bình trên mỗi học viên hoạt động trong ngày. Muốn số học viên trung bình mỗi khóa cần đếm learner_id phân biệt theo course_id rồi xác định cách tổng hợp; một học viên có thể thuộc nhiều khóa.

**Bài B.**

1. A: \(90/100=90\%\); B: \(1/10=10\%\).
2. Chung: \((90+1)/(100+10)=91/110\approx82{,}7\%\).
3. Trung bình không trọng số: \((90\%+10\%)/2=50\%\).
4. Tỷ lệ chung theo lượt ghi danh gán trọng số lớn hơn cho nhóm có nhiều lượt; trung bình không trọng số coi mỗi nhóm có trọng số bằng nhau. Chọn theo câu hỏi, không chọn vì con số nào “đẹp”.

**Bài C.**

- Nhóm dễ: A = 90%, B = 95%.
- Nhóm khó: A = 10%, B = 80%.
- Gộp A: \(91/110\approx82{,}7\%\).
- Gộp B: \(99/120=82{,}5\%\).

B cao hơn trong từng nhóm, nhưng A nhỉnh hơn khi gộp. Thành phần mẫu khác nhau: A có tỷ trọng khóa dễ cao hơn, B có nhiều khóa khó hơn. Đây là ví dụ Simpson's paradox; cần báo cả phân tầng và tổng hợp, đồng thời không tự kết luận nhân quả.

**Bài D.**

1. 23:55 giờ Việt Nam (UTC+7) tương đương 16:55 UTC. Timestamp 16:58 UTC muộn hơn 3 phút, nên đây là hai thời điểm khác nhau: event xảy ra trước, ingestion sau.
2. Theo ngày Việt Nam, sự kiện thuộc ngày **10/04**.
3. Theo ingestion date UTC, dữ liệu được nhận ngày **10/04 UTC** trong ví dụ này; nếu ingestion vượt 17:00 UTC thì ngày UTC sẽ khác. Cần dùng đúng giá trị timestamp, không suy từ event date.
4. Parse giờ địa phương như UTC sẽ làm thời điểm bị lệch 7 giờ; sự kiện gần nửa đêm có thể sang ngày khác.

**Bài E.**

1. Không. Chênh lệch có thể do độ trễ đồng bộ.
2. Dùng event time để phân tích thời điểm hành vi xảy ra, nếu định nghĩa nguồn xác nhận đó là thời điểm đúng.
3. Processing time hữu ích cho giám sát pipeline, độ trễ ingestion, SLA đồng bộ và phát hiện dữ liệu đến muộn.

**Bài F.**

1. Tuần 3 và 4 của cohort tháng 3 chưa được quan sát đủ; gán 0 ngụ ý đã quan sát nhưng không ai quay lại.
2. Để trống/NA và gắn nhãn **chưa đủ follow-up**, hoặc loại khỏi phép so sánh tuần tương ứng theo quy tắc đã nêu.
3. Cùng định nghĩa hành động, cùng cửa sổ tuổi cohort, dữ liệu đủ theo dõi cho cả hai và mẫu số được xác định nhất quán.

**Bài G.**

1. Không hợp lệ; tổng ngày 8–21 nằm sau prediction time, là target leakage.
2. Feature window có thể ngày 1–7; outcome window ngày 8–21. Cần định nghĩa thời điểm nhãn sẵn sàng.
3. Cùng học viên xuất hiện trong train và test có thể làm mô hình nhận diện đặc điểm cá nhân; nếu mục tiêu là học viên mới, phải chia theo learner_id hoặc group.

**Bài H.**

1. Thứ Tư có nguồn hoạt động bình thường và không có sự kiện nên có thể xem là zero, nếu lịch quan sát xác nhận đầy đủ.
2. Thứ Ba là missing/unknown do pipeline gián đoạn.
3. Điền 0 cho thứ Ba sẽ làm hoạt động thấp giả, tạo mức giảm không có căn cứ và có thể làm lệch rolling average hoặc tỷ lệ nhóm.

**Bài I.**

1. Histogram/ECDF hoặc box plot; hiển thị số học viên và các phân vị, vì phân phối có thể lệch phải.
2. Heatmap cohort × tuần tuổi; để ô chưa đủ dữ liệu trống, kèm cohort size.
3. Heatmap giờ × thứ; hiển thị số ngày/quan sát trong mỗi ô hoặc exposure.
4. Multi-line chart hoặc small multiples; giữ cùng trục và ghi khoảng thiếu dữ liệu.
5. Dot plot với khoảng tin cậy hoặc khoảng bất định; ghi tử số, mẫu số và sắp xếp nhóm có quy tắc rõ ràng.

## 18. Ghi nhớ

- **Bắt đầu từ grain và định nghĩa metric.** Một dòng là sự kiện, thực thể hay thực thể–kỳ sẽ quyết định cách đếm và tổng hợp.
- **Thời điểm và múi giờ là một phần của dữ liệu.** Phân biệt event time, processing time, timezone và cửa sổ đầy đủ.
- **Tổng số, số thực thể phân biệt, rate và ratio trả lời những câu hỏi khác nhau.** Luôn nêu mẫu số và exposure.
- **Không đánh đồng zero, missing, not-at-risk và censored.** Điền 0 sai có thể tạo xu hướng giả và nhãn sai.
- **Phân tích theo thực thể và phân khúc để nhìn thấy dị biệt.** Dùng cohort, within/between entity, mẫu số và kiểm tra Simpson's paradox.
- **Thuộc tính phân khúc phải đúng tại thời điểm quan sát.** Gắn thuộc tính hiện tại cho quá khứ có thể gây leakage.
- **Không dùng tương lai để tạo đặc trưng hoặc chia tập.** Chốt prediction time, feature window, outcome window và mục tiêu tổng quát hóa.
- EDA là quá trình tạo và kiểm tra giả thuyết, không tự chứng minh nhân quả. Kết luận phải nêu bằng chứng, phạm vi, độ bất định và điều cần xác minh tiếp.
- Trong module **AI_MACHINE_LEARNING**, phân tích theo thời gian, thực thể và phân khúc giúp tạo dữ liệu và đặc trưng đúng hơn, thiết kế đánh giá phù hợp hơn và hiểu rõ mô hình có thể khái quát hóa tới **thời điểm, người dùng và nhóm nào**.
