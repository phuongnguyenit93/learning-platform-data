# Tạo đặc trưng thời gian theo lịch, chu kỳ và khoảng cách sự kiện

## 1. Vì sao thời gian là nguồn đặc trưng quan trọng?

Một hệ thống bán hàng muốn dự đoán khách hàng có quay lại mua trong 30 ngày tới hay không. Hai khách hàng có cùng tổng số đơn hàng có thể có hành vi rất khác:

- Khách A vừa mua hàng hôm qua.
- Khách B đã 8 tháng chưa quay lại.
- Khách C thường mua vào cuối tuần.
- Khách D có xu hướng mua vào đầu tháng, ngay sau ngày nhận lương.

Nếu chỉ đếm tổng số đơn hàng, mô hình chưa nhìn thấy **thời điểm**, **nhịp lặp** và **khoảng cách giữa các sự kiện**. Các đặc trưng thời gian có thể bổ sung những tín hiệu này.

**Feature engineering theo thời gian (time-based feature engineering)** chuyển timestamp và lịch sử sự kiện thành các đặc trưng có ý nghĩa cho mô hình: giờ trong ngày, thứ trong tuần, mùa vụ, khoảng thời gian từ lần hoạt động gần nhất, số sự kiện trong cửa sổ quá khứ và khoảng cách giữa hai sự kiện liên tiếp.

Trong module **AI_MACHINE_LEARNING**, xây dựng đặc trưng là bước chuyển dữ liệu thô thành đầu vào có ích cho học máy. Đặc trưng thời gian cần được thiết kế theo đúng thời điểm dự đoán để mô hình học được quy luật lịch và hành vi mà không nhìn thấy thông tin tương lai.

Sau bài học, người học có thể:

1. Phân biệt timestamp sự kiện, thời điểm ghi nhận dữ liệu và thời điểm dự đoán.
2. Tạo đặc trưng lịch như giờ, thứ, tháng, cuối tuần và ngày lễ.
3. Mã hóa biến chu kỳ bằng cặp sin/cos để giữ quan hệ gần nhau ở hai đầu chu kỳ.
4. Tính khoảng cách từ sự kiện gần nhất, khoảng cách giữa các sự kiện và tần suất trong cửa sổ thời gian.
5. Xử lý múi giờ, thời gian mùa hè, dữ liệu thiếu, sự kiện trùng thời điểm và cửa sổ quá khứ.
6. Tránh rò rỉ dữ liệu khi tạo rolling features, chia tập theo thời gian và đánh giá mô hình.

## 2. Xác định đúng thời điểm trước khi tạo đặc trưng

### 2.1. Ba mốc thời gian không nên nhầm lẫn

Một bản ghi sự kiện có thể có nhiều timestamp:

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra | Khách nhấn nút mua lúc 09:15 |
| **Processing/ingestion time** | Thời điểm hệ thống nhận hoặc ghi sự kiện | Máy chủ nhận bản ghi lúc 09:15:08 |
| **Prediction cutoff time** | Thời điểm mô hình phải đưa ra dự đoán | Hệ thống dự đoán lúc 09:16 |

Trong bài toán dự đoán, đặc trưng chỉ được dùng thông tin **đã có thể biết tại prediction cutoff**. Event time có thể trước cutoff nhưng bản ghi chỉ được đồng bộ về sau; nếu hệ thống lúc đó chưa nhận được bản ghi, mô hình không thể dùng nó.

Khi nguồn dữ liệu có độ trễ, nên lưu cả event time và available/ingestion time. Một sự kiện chỉ được dùng nếu:

- Sự kiện đã xảy ra trước thời điểm dự đoán theo định nghĩa nghiệp vụ.
- Bản ghi đã sẵn sàng cho hệ thống trước thời điểm dự đoán.
- Giá trị của sự kiện không được tạo ra bằng một quy trình xảy ra sau cutoff.

### 2.2. Định nghĩa cutoff và khoảng dự báo

Ví dụ mỗi khách hàng có một dòng dữ liệu tại thời điểm **t₀**:

- Đặc trưng được tạo từ thông tin có sẵn đến t₀.
- Nhãn là khách có phát sinh đơn hàng trong khoảng **(t₀, t₀ + 30 ngày]** hay không.

Đây là một bài toán dự đoán tương lai. Nếu dùng sự kiện mua hàng xảy ra sau t₀ để tính đặc trưng, mô hình đã được xem đáp án một phần.

~~~text
Quá khứ có thể dùng                 Tương lai tạo nhãn
<--------------------------------|-------------------------------->
                                 t0
                                 |
                                 +---- cửa sổ dự đoán 30 ngày ---->

Đặc trưng: chỉ dùng thông tin sẵn có tại t0
Nhãn:      sự kiện xảy ra sau t0 trong khoảng dự báo
~~~

Với dữ liệu chuỗi thời gian, nên tạo snapshot hoặc bảng mẫu có cutoff rõ ràng. Mỗi dòng không chỉ có entity_id mà còn phải có **as_of_time** để biết đặc trưng được tính tại thời điểm nào.

### 2.3. Event time và múi giờ

Timestamp cần có quy ước múi giờ nhất quán:

- Có thể lưu thời điểm tuyệt đối dưới dạng UTC.
- Tạo đặc trưng lịch theo múi giờ địa phương có ý nghĩa với hành vi: múi giờ cửa hàng, khách hàng hoặc địa điểm diễn ra sự kiện.
- Không lấy giờ UTC thay cho giờ địa phương nếu hành vi phụ thuộc giờ mở cửa, ngày làm việc hoặc cuối tuần tại địa phương.
- Nếu dữ liệu timestamp không có timezone, phải biết nó được ghi theo múi giờ nào trước khi chuyển đổi.

Một ngày địa phương có thể dài 23 hoặc 25 giờ ở khu vực áp dụng daylight saving time (DST). Vì vậy:

- Tính **khoảng thời gian thực đã trôi qua** bằng timestamp có timezone hoặc UTC.
- Tính **giờ trong ngày, thứ và ngày lễ** theo lịch địa phương.
- Không giả định mọi ngày đều đúng 24 giờ nếu bài toán liên quan tới vùng có DST.

Ví dụ dữ liệu Việt Nam có thể dùng múi giờ IANA **Asia/Ho_Chi_Minh**. Nếu dữ liệu đến từ nhiều quốc gia, cần múi giờ theo từng địa điểm hoặc entity thay vì áp một múi giờ cho toàn bộ tập.

## 3. Tạo đặc trưng lịch (calendar features)

### 3.1. Thành phần thời gian cơ bản

Từ một timestamp địa phương, có thể tạo:

| Đặc trưng | Giá trị ví dụ | Ý nghĩa có thể khai thác |
| --- | --- | --- |
| year | 2026 | Xu hướng dài hạn, thay đổi chính sách |
| quarter | 4 | Mùa kinh doanh theo quý |
| month | 12 | Mùa vụ theo tháng |
| day | 15 | Ngày trong tháng |
| day_of_week | 1 | Thứ trong tuần, tùy quy ước 0 = Monday |
| hour | 9 | Giờ trong ngày |
| minute | 15 | Phút trong giờ |
| is_weekend | 0/1 | Cuối tuần hay ngày thường |
| is_month_start | 0/1 | Đầu tháng |
| is_month_end | 0/1 | Cuối tháng |
| is_business_day | 0/1 | Ngày làm việc theo lịch được chọn |
| is_holiday | 0/1 | Ngày lễ theo quốc gia/địa phương |

Không phải đặc trưng nào cũng có ích. Ví dụ day-of-month có thể có ý nghĩa với chu kỳ thanh toán, nhưng năm tuyệt đối có thể khiến mô hình học thuộc mốc thời gian của tập train mà không khái quát được. Cần chọn theo giả thuyết nghiệp vụ và kiểm tra trên dữ liệu tương lai.

### 3.2. Cuối tuần và ngày làm việc

Có thể tạo:

- is_weekend: thứ Bảy hoặc Chủ nhật theo lịch địa phương.
- is_business_day: ngày làm việc theo lịch của tổ chức.
- is_holiday: ngày lễ chính thức theo khu vực.
- is_day_before_holiday hoặc is_day_after_holiday nếu có lý do nghiệp vụ.

**Ngày nghỉ không đồng nhất với cuối tuần.** Một ngày làm việc có thể là ngày lễ, và một số ngành hoạt động cuối tuần. Lịch ngày lễ phải xác định đúng quốc gia, tỉnh/thành, năm và quy tắc nghỉ bù. Không tự suy ra ngày lễ chỉ từ ngày/tháng cố định nếu lịch có thay đổi hàng năm.

### 3.3. Đặc trưng tương tác lịch

Một số hành vi chỉ xuất hiện khi kết hợp hai yếu tố:

- Đơn hàng vào giờ cao điểm **và** cuối tuần.
- Lượt truy cập ban đêm **và** kênh ứng dụng.
- Ticket tạo ngay trước ngày lễ **và** nhóm hỗ trợ không trực.
- Doanh số đầu tháng **và** nhóm khách hàng doanh nghiệp.

Có thể tạo biến tương tác như:

- is_evening = hour thuộc khoảng giờ tối theo quy ước.
- is_peak_hour = hour thuộc khoảng cao điểm.
- weekend_peak = is_weekend × is_peak_hour.

Ngưỡng giờ phải dựa trên nghiệp vụ hoặc được lựa chọn trong tập train/validation. Không nên nhìn toàn bộ test để tìm khoảng giờ cho điểm mô hình cao nhất.

### 3.4. Lịch có thể mang ý nghĩa khác nhau theo địa phương

Một sự kiện lúc 08:00 có thể là đầu giờ làm việc ở nơi này nhưng là thời gian nghỉ ở nơi khác. Với dữ liệu đa địa điểm:

- Lưu timezone hoặc location timezone của từng entity.
- Chuyển timestamp sang giờ địa phương trước khi tạo hour/day-of-week.
- Nếu timezone thay đổi theo nơi cư trú hoặc địa điểm giao dịch, xác định đúng timezone tại thời điểm sự kiện.
- Giữ cả UTC nếu cần tính thời lượng chính xác hoặc nối sự kiện xuyên vùng.

## 4. Mã hóa đặc trưng chu kỳ bằng sin và cos

### 4.1. Vấn đề của số thứ tự tuyến tính

Giả sử hour có giá trị từ 0 đến 23. Nếu giữ trực tiếp số nguyên:

- 23 và 0 có chênh lệch số học là 23.
- Nhưng 23:00 và 00:00 chỉ cách nhau một giờ.

Tương tự, Chủ nhật và thứ Hai ở hai đầu tuần nhưng có quan hệ gần nhau. Nếu đưa các số thứ tự thô vào mô hình tuyến tính hoặc khoảng cách, mô hình có thể hiểu sai sự liên tục của chu kỳ.

### 4.2. Công thức sin/cos

Với một chu kỳ có **m** giá trị đều nhau và chỉ số bắt đầu từ 0, ta mã hóa:

**sin_feature = sin(2πx/m)**

**cos_feature = cos(2πx/m)**

Hai đặc trưng biểu diễn cùng một vị trí trên đường tròn. Cặp sin/cos tránh điểm đứt giữa cuối và đầu chu kỳ.

Ví dụ:

| Chu kỳ | x | m |
| --- | --- | ---: |
| Giờ trong ngày | hour | 24 |
| Thứ trong tuần | day_of_week (Monday=0) | 7 |
| Tháng | month − 1 | 12 |
| Phút trong giờ | minute | 60 |

Với giờ có cả phút, dùng **hour_fraction = hour + minute/60** rồi chia cho 24. Nếu có giây, có thể bổ sung giây/3600.

### 4.3. Ví dụ hai thời điểm gần nhau qua nửa đêm

- 23:00: x=23.
- 00:00: x=0.

Giá trị thô chênh 23, nhưng trên vòng tròn chu kỳ 24, hai điểm chỉ cách nhau một giờ. Cặp sin/cos đặt chúng ở gần nhau trên đường tròn đơn vị.

Cặp mã hóa cũng tránh việc coi tháng 12 và tháng 1 là hai tháng xa nhau. Tuy nhiên, sin/cos không thể hiện mọi cấu trúc lịch. Ví dụ số ngày trong mỗi tháng khác nhau; ngày 31 không tồn tại trong mọi tháng. Cần chọn định nghĩa chu kỳ phù hợp.

### 4.4. Khi nào nên dùng one-hot, ordinal hoặc sin/cos?

| Cách mã hóa | Phù hợp khi | Hạn chế |
| --- | --- | --- |
| Số thứ tự (ordinal) | Có thứ tự thực và khoảng cách có ý nghĩa gần tuyến tính | Có thể tạo khoảng cách sai ở chu kỳ |
| One-hot | Các nhóm rời rạc không cần quan hệ gần/xa | Tăng số cột; không tự biểu diễn tính liên tục |
| Sin/cos | Biến có chu kỳ liên tục hoặc tuần hoàn rõ | Cần chọn chu kỳ; chỉ hai chiều có thể không mô tả mẫu phức tạp |
| Spline/basis tuần hoàn | Quan hệ theo chu kỳ phức tạp, cần độ linh hoạt cao | Nhiều tham số, cần kiểm soát overfitting |

Không có quy tắc rằng tất cả biến lịch đều phải dùng sin/cos. Với day-of-week, one-hot có thể hữu ích nếu thứ Tư có hành vi khác rõ rệt so với các ngày khác. Có thể thử cả hai cách trong cùng quy trình validation.

### 4.5. Ví dụ tính giờ và thứ trong Python

~~~python
import numpy as np
import pandas as pd

ts = pd.Series(
    pd.to_datetime(
        [
            "2026-12-14 23:00:00+07:00",
            "2026-12-15 00:00:00+07:00",
            "2026-12-15 09:30:00+07:00",
        ],
        utc=True,
    )
)

local = ts.dt.tz_convert("Asia/Ho_Chi_Minh")

hour_fraction = (
    local.dt.hour
    + local.dt.minute / 60.0
    + local.dt.second / 3600.0
)

weekday = local.dt.dayofweek  # Monday = 0, Sunday = 6

features = pd.DataFrame({
    "hour_sin": np.sin(2 * np.pi * hour_fraction / 24),
    "hour_cos": np.cos(2 * np.pi * hour_fraction / 24),
    "weekday_sin": np.sin(2 * np.pi * weekday / 7),
    "weekday_cos": np.cos(2 * np.pi * weekday / 7),
})

print(features.round(4))
~~~

Ở đây timestamp đầu vào đã có offset +07:00; utc=True chuyển chúng thành thời điểm UTC, sau đó tz_convert đưa về múi giờ địa phương để lấy giờ và thứ. Nếu timestamp nguồn là chuỗi naive biểu diễn giờ địa phương, không được tự coi nó là UTC; cần tz_localize với timezone nguồn trước khi chuyển sang UTC.

## 5. Đặc trưng khoảng cách từ sự kiện (time since event)

### 5.1. Recency: lần gần nhất cách hiện tại bao lâu?

**Recency** đo thời gian đã trôi qua kể từ một sự kiện gần nhất tính đến cutoff.

Ví dụ tại thời điểm dự đoán t₀:

- last_login_time: thời điểm đăng nhập gần nhất.
- last_purchase_time: thời điểm mua gần nhất.
- last_support_ticket_time: thời điểm mở ticket gần nhất.

Công thức:

**time_since_event = t₀ − last_event_time**.

Có thể biểu diễn bằng giây, phút, giờ hoặc ngày. Đơn vị phải phù hợp với nghiệp vụ và được ghi rõ.

Ví dụ: cutoff là 10/01 lúc 12:00, lần đăng nhập gần nhất là 09/01 lúc 18:00:

**time_since_last_login = 18 giờ**.

Nếu sự kiện chưa từng xảy ra, giá trị này không phải 0. Nên biểu diễn:

- **has_previous_login = 0**.
- **hours_since_last_login = missing** hoặc giá trị thay thế theo quy trình.

Nếu điền 0, mô hình có thể hiểu rằng khách vừa đăng nhập ngay tại cutoff. Đây là cách mã hóa sai ý nghĩa.

### 5.2. Time since first event và tuổi vòng đời

Có thể tính:

- Account age: thời gian từ lúc tạo tài khoản tới cutoff.
- Customer tenure: thời gian quan hệ khách hàng đã tồn tại.
- Time since first purchase: thời gian từ lần mua đầu tiên.
- Time since subscription start: thời gian kể từ khi bắt đầu gói dịch vụ.

Những đặc trưng này phản ánh **vòng đời (lifecycle)**. Cần phân biệt thời điểm tạo tài khoản với thời điểm dữ liệu bắt đầu được quan sát; nếu hệ thống chỉ lưu lịch sử từ ngày triển khai, “lần đầu quan sát” không nhất thiết là “lần đầu thực sự”.

### 5.3. Khoảng cách giữa hai sự kiện liên tiếp

Với các sự kiện của một entity đã sắp xếp theo thời gian:

**inter_event_gapᵢ = event_timeᵢ − event_timeᵢ₋₁**.

Ví dụ khoảng cách giữa các lần mua giúp nhận diện:

- Khách mua đều đặn mỗi tuần.
- Khách có chu kỳ mua hàng dài.
- Khách đang có khoảng nghỉ dài bất thường.
- Hành vi sử dụng thay đổi so với lịch sử cá nhân.

Sự kiện đầu tiên của mỗi entity không có sự kiện trước đó, nên gap là missing. Cần thêm cờ **has_previous_event** hoặc một chiến lược xử lý missing phù hợp.

Nếu hai sự kiện có cùng timestamp, gap có thể bằng 0. Nếu thứ tự hai sự kiện đồng thời không có ý nghĩa, không nên giả tạo thứ tự chỉ bằng cách sắp xếp theo ID; cần xử lý theo nhóm thời điểm hoặc quy tắc nghiệp vụ.

### 5.4. Time to next event và nguy cơ rò rỉ

**Time to next event = next_event_time − t₀** chỉ được dùng nếu sự kiện tương lai đã được lên lịch và thông tin đó thực sự có sẵn tại t₀. Nếu next_event_time là thời điểm xảy ra thực tế mà chỉ biết sau này, đặc trưng này rò rỉ tương lai.

Ví dụ:

- Lịch giao hàng dự kiến đã xác nhận trước cutoff: có thể dùng thời gian còn lại đến lịch dự kiến.
- Thời điểm giao hàng thực tế được ghi sau cutoff: không được dùng để dự đoán tại cutoff.

Cần đặt câu hỏi cho từng timestamp: **hệ thống có biết giá trị này tại thời điểm dự đoán hay không?**

## 6. Đặc trưng tần suất và cửa sổ thời gian

### 6.1. Đếm sự kiện trong quá khứ

Một đặc trưng thường hữu ích là số lần sự kiện xảy ra trong cửa sổ trước cutoff:

**count_7d(t₀) = số sự kiện có timestamp trong [t₀−7 ngày, t₀)**.

Tương tự:

- số lần đăng nhập trong 24 giờ qua;
- số đơn hàng trong 30 ngày qua;
- số ticket trong 90 ngày qua;
- số lần lỗi trong 1 giờ trước;
- tổng doanh thu trong 30 ngày trước.

Ký hiệu **[t₀−7d, t₀)** có nghĩa bao gồm thời điểm biên đầu và loại trừ cutoff. Cách viết cửa sổ giúp tránh vô tình tính sự kiện xảy ra sau thời điểm dự đoán.

### 6.2. Rolling aggregation

Ngoài count, có thể tạo:

| Đặc trưng | Phép tổng hợp |
| --- | --- |
| events_7d | Đếm sự kiện trong 7 ngày trước |
| spend_30d | Tổng giá trị giao dịch trong 30 ngày trước |
| avg_gap_90d | Trung bình khoảng cách giữa sự kiện trong 90 ngày trước |
| max_amount_30d | Giá trị giao dịch lớn nhất trong 30 ngày trước |
| error_rate_7d | Tỷ lệ sự kiện lỗi trong cửa sổ 7 ngày |
| active_days_30d | Số ngày khác nhau có hoạt động trong 30 ngày |

Cần phân biệt **số sự kiện** với **số ngày hoạt động**. Một khách có thể tạo 10 sự kiện trong cùng một ngày; count là 10 nhưng active_days chỉ là 1.

### 6.3. Cửa sổ trượt và cửa sổ cố định

- **Rolling window:** cửa sổ kết thúc tại từng cutoff, ví dụ 7 ngày trước mỗi lần dự đoán.
- **Fixed/calendar window:** khoảng lịch cố định, ví dụ tháng 12 hoặc quý 4.
- **Expanding window:** tính từ thời điểm bắt đầu quan sát đến cutoff.
- **Session window:** nhóm sự kiện thành phiên dựa trên khoảng im lặng, ví dụ tách phiên nếu cách nhau hơn 30 phút.

Mỗi kiểu phản ánh một giả thuyết khác nhau. Cửa sổ 7 ngày đo hành vi gần đây; cửa sổ tháng lịch có thể phù hợp báo cáo doanh số; session window mô tả một đợt tương tác.

### 6.4. Cẩn thận với phép tổng hợp theo entity

Nếu dữ liệu có nhiều khách hàng, phải tính rolling feature **riêng từng khách hàng**. Nếu tính chung toàn bộ bảng, lịch sử của khách A có thể bị cộng vào đặc trưng của khách B.

Khi có nhiều loại sự kiện, cần nhóm đúng theo entity và loại sự kiện. Ví dụ **time_since_last_purchase** không được tính từ lần đăng nhập gần nhất.

## 7. Mùa vụ và xu hướng theo thời gian

### 7.1. Chu kỳ ngắn và chu kỳ dài

Một hệ thống có thể có nhiều chu kỳ đồng thời:

- **Trong ngày:** giờ cao điểm, giờ nghỉ.
- **Trong tuần:** ngày làm việc và cuối tuần.
- **Trong năm:** mùa du lịch, kỳ nghỉ, mùa mua sắm.
- **Theo lịch kinh doanh:** đầu tháng, cuối quý, kỳ thanh toán.

Có thể tạo nhiều cặp sin/cos với chu kỳ riêng. Không nên chỉ chọn chu kỳ theo cảm giác; kiểm tra bằng phân tích theo thời gian và validation trên giai đoạn tương lai.

### 7.2. Trend và calendar cycle là hai khái niệm khác nhau

- **Trend:** xu hướng dài hạn, như số đơn tăng dần theo năm.
- **Seasonality:** mẫu lặp lại theo chu kỳ, như doanh số tăng vào tháng 12.
- **Event effect:** tác động của sự kiện đặc biệt, như ngày ra mắt sản phẩm hoặc chiến dịch.
- **Calendar effect:** khác biệt giữa ngày thường, cuối tuần, ngày lễ.

Dùng năm tuyệt đối có thể giúp mô hình nắm xu hướng trong tập train nhưng dễ ngoại suy kém khi bước sang năm mới. Có thể dùng thời gian tương đối từ mốc triển khai, chỉ số xu hướng, hoặc mô hình thời gian phù hợp.

### 7.3. Ngày lễ và sự kiện đặc biệt

Đặc trưng ngày lễ có thể đến từ lịch chính thức hoặc bảng sự kiện nội bộ. Khi tạo dữ liệu cần:

- Chọn đúng quốc gia/khu vực và lịch nghỉ.
- Ghi phiên bản hoặc nguồn lịch.
- Phân biệt ngày nghỉ chính thức, ngày nghỉ bù, ngày làm việc đặc biệt.
- Không sử dụng thông tin chiến dịch chỉ được công bố sau cutoff.
- Xác định sự kiện một lần hay lặp lại hàng năm.

Không nên hard-code danh sách ngày lễ trong mã mô hình mà không có quy trình cập nhật. Nếu lịch thay đổi, đặc trưng được tạo lúc huấn luyện và lúc inference có thể không nhất quán.

## 8. Thực hành Python: tạo đặc trưng lịch và lịch sử sự kiện

Ví dụ sau dùng **pandas** và **numpy**. Dữ liệu minh họa có nhiều sự kiện của hai khách hàng. Giả định timestamp nguồn đã có offset hoặc là UTC. Nếu nguồn là giờ địa phương không có timezone, phải định vị múi giờ nguồn trước khi chuyển đổi.

### 8.1. Tạo đặc trưng lịch và khoảng cách sự kiện

~~~python
import numpy as np
import pandas as pd

events = pd.DataFrame(
    [
        ("C01", "login",    "2026-01-01 08:00:00+07:00", 10.0),
        ("C01", "purchase", "2026-01-02 19:30:00+07:00", 250.0),
        ("C01", "login",    "2026-01-05 23:00:00+07:00", 0.0),
        ("C01", "purchase", "2026-01-08 09:15:00+07:00", 120.0),
        ("C02", "login",    "2026-01-03 12:00:00+07:00", 0.0),
        ("C02", "login",    "2026-01-04 12:30:00+07:00", 0.0),
    ],
    columns=["customer_id", "event_type", "event_time", "amount"],
)

# Chuỗi đầu vào có timezone offset nên có thể chuẩn hóa về UTC.
events["event_time"] = pd.to_datetime(
    events["event_time"],
    utc=True,
)

events = events.sort_values(
    ["customer_id", "event_time"]
).copy()

# Calendar features được tính theo giờ địa phương.
local_time = events["event_time"].dt.tz_convert(
    "Asia/Ho_Chi_Minh"
)

events["hour_local"] = local_time.dt.hour
events["weekday_local"] = local_time.dt.dayofweek
events["month_local"] = local_time.dt.month
events["is_weekend"] = (
    local_time.dt.dayofweek >= 5
).astype("int8")

# Mã hóa chu kỳ giờ và thứ.
hour_fraction = (
    local_time.dt.hour
    + local_time.dt.minute / 60.0
    + local_time.dt.second / 3600.0
)

events["hour_sin"] = np.sin(
    2 * np.pi * hour_fraction / 24
)
events["hour_cos"] = np.cos(
    2 * np.pi * hour_fraction / 24
)

weekday = local_time.dt.dayofweek
events["weekday_sin"] = np.sin(
    2 * np.pi * weekday / 7
)
events["weekday_cos"] = np.cos(
    2 * np.pi * weekday / 7
)

# Khoảng cách từ sự kiện trước đó của cùng khách hàng.
events["previous_event_time"] = (
    events.groupby("customer_id")["event_time"].shift(1)
)

events["has_previous_event"] = (
    events["previous_event_time"].notna().astype("int8")
)

events["hours_since_previous_event"] = (
    events["event_time"] - events["previous_event_time"]
).dt.total_seconds() / 3600.0

# Ví dụ log transform cho khoảng cách không âm.
events["log_hours_since_previous_event"] = np.log1p(
    events["hours_since_previous_event"]
)

print(
    events[
        [
            "customer_id",
            "event_type",
            "event_time",
            "hour_local",
            "weekday_local",
            "hour_sin",
            "hour_cos",
            "has_previous_event",
            "hours_since_previous_event",
        ]
    ]
)
~~~

Ở dòng đầu của mỗi khách hàng, previous_event_time là missing, nên has_previous_event bằng 0. Không điền khoảng cách bằng 0 nếu chưa từng có sự kiện trước đó.

Ví dụ này tính khoảng cách giữa **mọi sự kiện liên tiếp** của một khách hàng. Nếu cần khoảng cách từ lần mua trước, phải lọc riêng event_type = purchase trước khi dùng groupby-shift, rồi nối kết quả lại theo cutoff.

### 8.2. Đếm sự kiện trong 7 ngày trước mỗi sự kiện

Đoạn mã dưới đây tạo số sự kiện trước đó trong cửa sổ **[t−7 ngày, t)** cho từng khách hàng. Sự kiện đúng tại cutoff không được tính vào lịch sử của chính dòng đó.

~~~python
def add_previous_7d_count(group):
    group = group.sort_values("event_time").copy()

    time_index = pd.DatetimeIndex(group["event_time"])
    indicator = pd.Series(
        1.0,
        index=time_index,
    )

    # closed='left': bao gồm đầu cửa sổ, loại trừ timestamp hiện tại.
    previous_counts = indicator.rolling(
        "7D",
        closed="left",
    ).sum()

    group["events_previous_7d"] = previous_counts.to_numpy()
    return group


parts = []
for customer_id, group in events.groupby(
    "customer_id",
    sort=False,
):
    parts.append(add_previous_7d_count(group))

events_with_history = pd.concat(parts).sort_index()

print(
    events_with_history[
        ["customer_id", "event_time", "events_previous_7d"]
    ]
)
~~~

Nếu nhiều sự kiện có cùng timestamp, cửa sổ đóng trái sẽ loại tất cả sự kiện đúng tại thời điểm đó khỏi lịch sử của nhau. Đây là lựa chọn bảo thủ khi không có thứ tự đáng tin cậy giữa những sự kiện đồng thời. Nếu nghiệp vụ có sequence number và thứ tự trong cùng timestamp thực sự quan trọng, phải định nghĩa cutoff và quy tắc sắp xếp tương ứng.

### 8.3. Tính khoảng cách từ lần mua gần nhất tại cutoff

Đối với một bảng snapshot dự đoán, mỗi dòng có customer_id và cutoff_time. Ta cần tìm lần mua gần nhất đã có trước cutoff:

~~~python
snapshots = pd.DataFrame(
    [
        ("C01", "2026-01-09 12:00:00+07:00"),
        ("C02", "2026-01-05 12:00:00+07:00"),
        ("C03", "2026-01-05 12:00:00+07:00"),
    ],
    columns=["customer_id", "cutoff_time"],
)

snapshots["cutoff_time"] = pd.to_datetime(
    snapshots["cutoff_time"],
    utc=True,
)

purchases = events.loc[
    events["event_type"].eq("purchase"),
    ["customer_id", "event_time"],
].rename(
    columns={"event_time": "last_purchase_time"}
)

# merge_asof yêu cầu sắp xếp theo khóa thời gian.
snapshots_sorted = snapshots.sort_values("cutoff_time")
purchases_sorted = purchases.sort_values("last_purchase_time")

features = pd.merge_asof(
    snapshots_sorted,
    purchases_sorted,
    left_on="cutoff_time",
    right_on="last_purchase_time",
    by="customer_id",
    direction="backward",
    allow_exact_matches=False,
)

features["has_previous_purchase"] = (
    features["last_purchase_time"].notna().astype("int8")
)

features["days_since_last_purchase"] = (
    features["cutoff_time"] - features["last_purchase_time"]
).dt.total_seconds() / 86400.0

print(features)
~~~

**Lưu ý quan trọng:** đoạn minh họa giả định mọi purchase trong bảng events đã có sẵn tại cutoff theo dữ liệu nguồn. Nếu có độ trễ ingestion, phải lọc theo thời điểm available_at hoặc dùng bảng lịch sử snapshot để chỉ lấy những sự kiện thực sự được biết tại cutoff. Việc chỉ kiểm tra event_time là chưa đủ trong hệ thống có dữ liệu đến muộn.

Nếu customer không có purchase trước cutoff, last_purchase_time là missing và has_previous_purchase bằng 0. Không biến missing thành “mua cách đây 0 ngày”.

### 8.4. Dùng đặc trưng trong Pipeline học máy

Sau khi tạo feature snapshot đúng cutoff, có thể đưa đặc trưng vào Pipeline:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression

numeric_features = [
    "hour_sin",
    "hour_cos",
    "weekday_sin",
    "weekday_cos",
    "days_since_last_purchase",
    "events_previous_7d",
]

categorical_features = [
    "event_type",
]

numeric_pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]
)

categorical_pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ]
)

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ],
)

model = Pipeline(
    steps=[
        ("preprocess", preprocessor),
        ("classifier", LogisticRegression(max_iter=2000)),
    ]
)

# X_train và y_train phải được tạo từ snapshot theo cutoff.
# model.fit(X_train, y_train)
~~~

Pipeline giúp học imputer, scaler và encoder trên train. Tuy nhiên, Pipeline **không tự ngăn rò rỉ trong logic tạo rolling feature**. Nếu đặc trưng đã chứa sự kiện sau cutoff trước khi đưa vào Pipeline, scaler và estimator vẫn sẽ học từ dữ liệu bị rò rỉ.

## 9. Kiểm soát rò rỉ thời gian và chia tập dữ liệu

### 9.1. Quy tắc as-of

Với mỗi dòng huấn luyện có cutoff t₀, một sự kiện e chỉ được dùng khi thỏa các điều kiện đã định nghĩa, thường gồm:

**event_time(e) < t₀**

và

**available_time(e) ≤ t₀**.

Dấu bằng ở event_time có thể được cho phép hoặc loại trừ tùy định nghĩa cutoff; phải nhất quán. Ví dụ trong bài dùng cửa sổ kết thúc mở [t−7d,t), nên sự kiện đúng tại t₀ bị loại.

Nếu nhãn dự đoán đơn hàng trong 30 ngày tới, đặc trưng không được dùng:

- Đơn hàng trong 30 ngày tương lai.
- Trạng thái “đã giao” được cập nhật sau cutoff.
- Thời gian xử lý cuối cùng của ticket.
- Lần đăng nhập gần nhất nếu lần đăng nhập đó xảy ra sau cutoff.
- Một aggregate tính trên toàn bộ lịch sử mà không cắt tại t₀.

### 9.2. Chia train/validation/test theo thời gian

Một ví dụ chia:

~~~text
Thời gian tăng dần ------------------------------------------------->

|--------- TRAIN ---------|------ VALIDATION ------|------ TEST ------|
        quá khứ                     sau train              tương lai

Fit quy trình trên train
Chọn cấu hình bằng validation
Đánh giá cuối trên test
~~~

Với dự báo tương lai, random split có thể làm các quan sát tương lai xuất hiện trong train trong khi quan sát quá khứ nằm ở test. Kết quả đánh giá khi đó không mô phỏng đúng tình huống triển khai.

Nếu có nhiều khách hàng hoặc thiết bị, còn cần xem xét chia theo entity để ngăn cùng một nhóm lọt vào cả train và test khi mục tiêu là khái quát sang khách hàng mới. Nếu mục tiêu là dự đoán các lần tiếp theo của khách hàng đã biết, chia theo thời gian và thiết kế đánh giá theo từng entity có thể phù hợp hơn. Cách chia phụ thuộc chính xác vào câu hỏi triển khai.

### 9.3. Rolling features giữa train và test

Tính rolling feature trên toàn bộ bảng theo thời gian **có thể hợp lệ** nếu mỗi dòng chỉ dùng lịch sử có sẵn tại cutoff của chính dòng đó và sự kiện quá khứ thực sự đã được biết lúc ấy. Ví dụ, một dòng test tháng 4 có thể dùng lịch sử tháng 3 đã có sẵn trước thời điểm dự đoán.

Nhưng nếu dùng thống kê được tính từ cả tương lai hoặc chuẩn hóa rolling bằng toàn bộ dữ liệu, sẽ phát sinh leakage. Cần phân biệt:

- **Dùng sự kiện quá khứ làm đầu vào:** có thể hợp lệ.
- **Fit tham số tiền xử lý trên toàn bộ train/test:** không hợp lệ.
- **Dùng kết quả tương lai để tạo feature quá khứ:** không hợp lệ.
- **Dùng lịch sử được đồng bộ muộn nhưng chưa có tại cutoff:** không hợp lệ.

### 9.4. Nhãn có khoảng quan sát tương lai

Nếu nhãn là “có mua trong 30 ngày sau cutoff”, cần xử lý những cutoff gần cuối dữ liệu mà chưa có đủ 30 ngày quan sát. Không thể gán 0 cho những trường hợp chưa đủ thời gian theo dõi; chúng là **censored / chưa quan sát đủ**, cần loại khỏi tập huấn luyện theo quy tắc hoặc xử lý bằng phương pháp phù hợp.

## 10. Các trường hợp dữ liệu đặc biệt

### 10.1. Timestamp thiếu hoặc không hợp lệ

Không nên tự thay timestamp thiếu bằng ngày hiện tại. Có thể:

- Đánh dấu missing và tạo cờ has_event_time.
- Loại bản ghi khỏi những feature cần thứ tự thời gian nếu không xác định được thứ tự.
- Truy xuất lại nguồn nếu timestamp là trường bắt buộc.
- Phân tích tỷ lệ thiếu theo nguồn, thời gian và nhóm entity.

Một timestamp không hợp lệ có thể làm sai toàn bộ rolling features của một entity nếu nó được sắp xếp ở vị trí không đúng.

### 10.2. Sự kiện trùng lặp

Một sự kiện có thể được gửi lại nhiều lần do retry hoặc đồng bộ. Nếu không deduplicate, count_7d có thể tăng giả tạo. Cần xác định event_id hoặc khóa nghiệp vụ để phân biệt:

- Hai sự kiện thực sự khác nhau nhưng cùng thời điểm.
- Một sự kiện bị gửi lặp.
- Hai bản ghi cập nhật của cùng sự kiện.

Không deduplicate chỉ theo timestamp vì nhiều giao dịch thật có thể cùng giây.

### 10.3. Khoảng thời gian rất dài hoặc lệch phải

Recency và inter-event gap thường có phân phối lệch phải. Có thể dùng:

- **log1p(gap)** nếu gap không âm.
- Giới hạn theo ngưỡng nghiệp vụ và thêm cờ vượt ngưỡng.
- Chia bin như 0–1 ngày, 1–7 ngày, 7–30 ngày, trên 30 ngày.
- Dùng mô hình xử lý phi tuyến.

Không nên tùy tiện clip mà không lưu thông tin. Ví dụ nếu cắt mọi gap trên 90 ngày thành 90, có thể thêm **gap_over_90d** để giữ tín hiệu rằng thời gian thực tế vượt ngưỡng.

### 10.4. Đơn vị thời gian

Cần thống nhất giây, phút, giờ hoặc ngày:

- 86.400 giây là 24 giờ theo thời lượng tuyệt đối.
- Một ngày lịch địa phương có thể không bằng 24 giờ ở vùng DST.
- “7 ngày gần nhất” có thể nghĩa 168 giờ đã trôi qua hoặc 7 ngày lịch địa phương.

Hai cách hiểu này khác nhau. Hãy xác định theo nghiệp vụ trước khi viết code.

### 10.5. Thời điểm lặp lại và ngày nhuận

- Tháng có số ngày khác nhau.
- Năm nhuận có ngày 29/2.
- Một số timezone có giờ bị lặp hoặc không tồn tại khi đổi DST.
- Tuần ISO và tuần theo lịch doanh nghiệp có thể bắt đầu ở ngày khác nhau.

Nếu mô hình phụ thuộc chu kỳ năm, cần chọn cách biểu diễn xử lý năm nhuận rõ ràng. Với chu kỳ theo tháng, mã hóa month bằng sin/cos đơn giản hơn nhưng vẫn cần cân nhắc mùa vụ không đều.

## 11. Đánh giá chất lượng đặc trưng thời gian

### 11.1. Kiểm tra logic trước khi huấn luyện

Với mỗi feature, hãy kiểm tra:

- Giá trị có nằm trong miền hợp lý không? hour phải từ 0 đến 23, dayofweek từ 0 đến 6.
- Các cặp sin/cos có nằm trong [-1,1] không?
- Khoảng thời gian có âm không? Nếu có, cần kiểm tra thứ tự hoặc timestamp.
- Dòng đầu của mỗi entity có được đánh dấu thiếu lịch sử không?
- Rolling count có chỉ dùng dữ liệu trước cutoff không?
- Cùng một entity có bị trộn với entity khác không?
- Dữ liệu tương lai có vô tình tham gia vào nhãn hoặc feature không?

Có thể viết kiểm tra tự động cho các bất biến:

~~~python
assert events["hour_local"].between(0, 23).all()
assert events["weekday_local"].between(0, 6).all()
assert events["hour_sin"].between(-1, 1).all()
assert events["hour_cos"].between(-1, 1).all()

known_gaps = events["hours_since_previous_event"].dropna()
assert (known_gaps >= 0).all()
~~~

Các kiểm tra này phát hiện lỗi cấu trúc cơ bản, nhưng không chứng minh không có leakage. Cần kiểm tra nguồn dữ liệu và cutoff.

### 11.2. So sánh ablation

Để biết đặc trưng thời gian có ích không, có thể so sánh:

- Baseline chỉ dùng đặc trưng hiện có.
- Baseline + calendar features.
- Baseline + recency/inter-event gaps.
- Baseline + rolling windows.
- Baseline + toàn bộ nhóm đặc trưng thời gian.

Giữ nguyên thuật toán, cách chia, metric và quy trình tuning. Nếu thêm một nhóm đặc trưng làm điểm validation tăng nhưng test tương lai giảm, có thể nhóm đó học thuộc mùa vụ hoặc đặc điểm riêng của giai đoạn train.

### 11.3. Kiểm tra drift

Phân phối hành vi theo thời gian có thể thay đổi khi:

- Lịch làm việc đổi.
- Sản phẩm mở thêm thị trường.
- Chiến dịch khuyến mãi thay đổi.
- Thói quen người dùng dịch chuyển.
- Nguồn sự kiện hoặc cách ghi timestamp thay đổi.

Theo dõi phân phối giờ, thứ, recency, số sự kiện theo cửa sổ và tỷ lệ missing. Nếu dữ liệu drift, không tự động refit scaler hoặc mô hình mà chưa đánh giá tác động và chính sách cập nhật.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng timestamp không có timezone như UTC | Giờ và ngày địa phương bị lệch | Xác định timezone nguồn, localize rồi convert |
| Dùng giờ UTC cho hành vi theo lịch địa phương | Sai hour, weekend và holiday | Chuyển sang timezone của địa điểm |
| Mã hóa hour 23 và 0 như hai số xa nhau | Mất tính liên tục qua nửa đêm | Dùng sin/cos hoặc mã hóa chu kỳ phù hợp |
| Coi mọi biến ngày đều cần sin/cos | Tạo đặc trưng không phù hợp ngữ nghĩa | Chọn ordinal, one-hot hoặc cyclic theo giả thuyết |
| Tính time since event từ sự kiện tương lai | Rò rỉ nhãn | Cắt lịch sử tại cutoff |
| Dùng event_time mà bỏ available_time | Dùng dữ liệu chưa được biết khi dự đoán | Áp dụng điều kiện as-of |
| Điền recency chưa từng xảy ra bằng 0 | Nhầm chưa có lịch sử với sự kiện vừa xảy ra | Giữ missing và thêm cờ has_previous |
| Rolling không group theo entity | Lịch sử khách A lọt vào khách B | Group đúng entity trước khi rolling |
| Rolling window bao gồm cutoff | Dùng chính sự kiện đang dự đoán | Dùng cửa sổ kết thúc mở hoặc shift phù hợp |
| Không deduplicate event | Count và frequency bị phóng đại | Xác định event_id và chính sách loại trùng |
| Tính gap trước khi sort | Khoảng cách âm hoặc sai thứ tự | Sort theo entity và timestamp |
| Random split cho bài dự báo tương lai | Đánh giá lạc quan | Dùng time-based split và cutoff |
| Nhãn ở cuối dữ liệu chưa đủ horizon bị gán 0 | Gán sai mẫu chưa quan sát đủ | Xử lý censoring/insufficient follow-up |
| Dùng lịch lễ sai quốc gia hoặc phiên bản | Calendar feature sai | Quản lý lịch theo địa điểm và phiên bản |
| Tạo quá nhiều feature lịch | Overfit, tăng chiều dữ liệu | Ablation và validation theo thời gian |

## 13. Quy trình xây dựng đặc trưng thời gian

Có thể áp dụng quy trình sau cho một bài toán thực tế:

1. **Xác định câu hỏi dự đoán:** dự đoán điều gì, tại cutoff nào và trong horizon bao lâu?
2. **Chuẩn hóa dữ liệu sự kiện:** định nghĩa event_id, entity_id, event_time, available_time, timezone và quy tắc deduplicate.
3. **Tạo snapshot/cutoff:** mỗi mẫu phải có as_of_time và thông tin nhãn ở tương lai tách riêng.
4. **Tạo calendar features:** hour, weekday, month, weekend, holiday theo timezone và lịch đúng.
5. **Tạo cyclic features:** chọn chu kỳ có ý nghĩa, mã hóa sin/cos hoặc one-hot/ordinal theo mục tiêu.
6. **Tạo recency và gaps:** sự kiện gần nhất, khoảng cách liên tiếp, thời gian vòng đời; giữ cờ missing.
7. **Tạo rolling features:** count, sum, mean, max trong cửa sổ chỉ chứa lịch sử có sẵn.
8. **Kiểm tra bất biến:** miền giá trị, timestamp âm, thứ tự sự kiện, ranh giới cửa sổ và entity.
9. **Chia dữ liệu theo thời gian/nhóm:** mô phỏng đúng tình huống triển khai.
10. **So sánh ablation:** đo đóng góp từng nhóm feature trên validation và test độc lập.
11. **Đóng gói pipeline:** lưu timezone, quy tắc lịch, code tạo feature và estimator cùng phiên bản.
12. **Giám sát khi vận hành:** drift, missing, event delay, timezone và tỷ lệ sự kiện trùng.

Một đặc trưng chỉ hữu ích khi **có thể tái tạo nhất quán** trong huấn luyện và dự đoán. Code feature, timezone, lịch ngày lễ, cửa sổ thời gian và cutoff đều là một phần của định nghĩa mô hình.

## 14. Bài tập tự luyện

### Bài 1 — Đặc trưng chu kỳ giờ

Một khách truy cập lúc 23:30 và một khách khác truy cập lúc 00:30.

1. Nếu dùng hour thô, chênh lệch số học là bao nhiêu?
2. Vì sao con số đó không phản ánh khoảng cách thời gian trên chu kỳ ngày?
3. Viết công thức sin/cos cho hour_fraction với chu kỳ 24.

### Bài 2 — Tính recency

Thời điểm dự đoán là 10/03 lúc 12:00 theo cùng một timezone. Lần mua gần nhất của khách A là 09/03 lúc 18:00; khách B chưa từng mua.

1. Tính hours_since_last_purchase của A.
2. Nên biểu diễn feature của B thế nào?
3. Vì sao không gán B bằng 0 giờ?

### Bài 3 — Cửa sổ 7 ngày

Cutoff là 10/01 lúc 12:00. Các sự kiện của một khách xảy ra tại:

- 03/01 lúc 11:59
- 03/01 lúc 12:00
- 05/01 lúc 09:00
- 10/01 lúc 11:59
- 10/01 lúc 12:00
- 10/01 lúc 12:01

Với cửa sổ [t₀−7 ngày, t₀):

1. Những sự kiện nào được tính?
2. Tổng count là bao nhiêu?
3. Vì sao sự kiện đúng cutoff không được tính?

### Bài 4 — Phát hiện leakage

Mục tiêu là dự đoán khách có mua trong 30 ngày sau ngày 01/04 hay không. Một nhóm tạo feature days_since_last_purchase bằng cách tìm giao dịch gần nhất trong toàn bộ bảng, gồm cả giao dịch tháng 4 và tháng 5.

1. Lỗi nằm ở đâu?
2. Đặc trưng đúng phải được tính theo mốc nào?
3. Nếu sự kiện đã xảy ra trước cutoff nhưng hệ thống chỉ nhận bản ghi sau cutoff, có được dùng không?

### Bài 5 — Chọn cách mã hóa lịch

Đề xuất cách mã hóa phù hợp cho:

1. Giờ trong ngày.
2. Ngày trong tuần khi có hành vi tuần hoàn.
3. Loại ngày lễ có tên rời rạc.
4. Năm tuyệt đối trong dữ liệu bán hàng nhiều năm.

Nêu một lý do cho mỗi lựa chọn.

### Bài 6 — Thiết kế rolling feature theo khách hàng

Một bảng có customer_id, event_time, event_type và amount. Mô hình dự đoán tại mỗi cutoff liệu khách có mua trong 14 ngày tới hay không.

Hãy đề xuất ít nhất ba feature quá khứ, viết rõ cửa sổ và điều kiện cutoff. Nêu hai kiểm tra cần làm để tránh leakage.

---

## 15. Đáp án tự đối chiếu

**Bài 1.**

1. Chênh lệch hour thô giữa 23 và 0 là **23** (nếu lấy hour nguyên); nếu dùng 23,5 và 0,5 thì chênh lệch số học là 23.
2. Trên chu kỳ 24 giờ, hai thời điểm chỉ cách nhau 1 giờ qua nửa đêm. Số thứ tự tuyến tính không biểu diễn được điểm nối cuối/đầu chu kỳ.
3. Với h = hour + minute/60: **sin(2πh/24)** và **cos(2πh/24)**. Dùng cùng một cặp để xác định vị trí trên đường tròn.

**Bài 2.**

1. Từ 09/03 18:00 đến 10/03 12:00 là **18 giờ**.
2. B nên có has_previous_purchase = 0; hours_since_last_purchase để missing hoặc xử lý theo pipeline có cờ missing.
3. 0 giờ có nghĩa sự kiện xảy ra đúng cutoff; B chưa từng mua nên đó là hai trạng thái khác nhau.

**Bài 3.**

1. Được tính: 03/01 12:00, 05/01 09:00, 10/01 11:59.
2. Count = **3**.
3. Cửa sổ kết thúc mở tại cutoff, nên sự kiện đúng t₀ chưa thuộc phần quá khứ được phép dùng; 10/01 12:01 chắc chắn là tương lai.

**Bài 4.**

1. Tìm giao dịch trong toàn bộ bảng khiến feature có thể lấy sự kiện sau cutoff, làm mô hình nhìn thấy tương lai.
2. Tính theo snapshot tại **01/04**: chỉ sự kiện có event_time trước cutoff và đã có sẵn cho hệ thống tại cutoff.
3. **Không**, nếu bản ghi chỉ được nhận sau cutoff và mô hình không thể biết nó lúc dự đoán. Cần điều kiện available_time ≤ cutoff.

**Bài 5.**

1. Giờ: sin/cos chu kỳ 24 để 23:00 gần 00:00.
2. Thứ: sin/cos chu kỳ 7 hoặc one-hot; thử validation vì tác động từng thứ có thể không trơn.
3. Ngày lễ: one-hot hoặc cờ theo loại lễ, vì các loại là nhóm rời rạc.
4. Năm: cân nhắc xu hướng tương đối từ mốc thời gian, biến trend hoặc hiệu ứng năm; tránh để mô hình học thuộc năm tuyệt đối nếu cần dự báo sang năm mới.

**Bài 6.**

Một bộ feature hợp lý:

- purchases_prev_7d: số giao dịch mua trong [cutoff−7 ngày, cutoff).
- spend_prev_30d: tổng amount giao dịch trong [cutoff−30 ngày, cutoff).
- hours_since_last_purchase: số giờ từ lần mua gần nhất trước cutoff; kèm has_previous_purchase.
- Có thể thêm active_days_prev_14d: số ngày có ít nhất một sự kiện trong [cutoff−14 ngày, cutoff).

Kiểm tra leakage: (1) chỉ dùng sự kiện có event_time trước cutoff và available_time không muộn hơn cutoff; (2) không dùng nhãn hoặc giao dịch trong 14 ngày sau cutoff để tạo feature. Ngoài ra cần group theo customer_id, sort theo thời gian và deduplicate event.

## 16. Ghi nhớ

- Đặc trưng thời gian chỉ có ý nghĩa khi xác định rõ **event time, available time và prediction cutoff**.
- Calendar features mô tả giờ, thứ, tháng, cuối tuần và ngày lễ; phải dùng timezone và lịch địa phương phù hợp.
- **Sin/cos** biểu diễn chu kỳ để giữ quan hệ gần nhau giữa cuối và đầu chu kỳ.
- **Recency** đo thời gian từ sự kiện gần nhất; **inter-event gap** đo khoảng cách giữa hai sự kiện; cần phân biệt chưa từng xảy ra với giá trị bằng 0.
- Rolling count/aggregate phải được tính theo đúng entity và cửa sổ quá khứ, thường có dạng [t−window, t).
- Sự kiện xảy ra trước cutoff nhưng được ghi nhận sau cutoff vẫn có thể gây leakage vì mô hình chưa biết nó tại thời điểm dự đoán.
- Chia tập theo thời gian khi dự báo tương lai, kiểm tra censoring, drift và khả năng tái tạo feature ở inference.

Một đặc trưng thời gian tốt không chỉ mô tả **sự kiện xảy ra lúc nào**, mà còn phải trả lời được **hệ thống đã biết điều đó khi nào, khoảng quá khứ nào được phép dùng và phép biến đổi có được tái tạo nhất quán lúc dự đoán hay không**.
