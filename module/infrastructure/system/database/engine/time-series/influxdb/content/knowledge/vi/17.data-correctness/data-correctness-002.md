# Chọn cửa sổ theo nghiệp vụ và tránh đếm trùng ở ranh giới

> **Chương:** Tính đúng đắn dữ liệu  
> **Phạm vi:** Chọn loại cửa sổ thời gian phù hợp với câu hỏi vận hành hoặc nghiệp vụ; xác định ranh giới bao gồm/loại trừ; căn chỉnh cửa sổ theo lịch, ca làm việc và múi giờ; xử lý dữ liệu đến muộn, ghi lại dữ liệu và điểm trùng. Nội dung tập trung vào tính đúng đắn của kết quả khi phân vùng và tổng hợp chuỗi thời gian trong InfluxDB 1.x, 2.x và 3.x.
>
> **Kết quả cần đạt:** Giải thích được vì sao cùng một tập điểm có thể cho kết quả khác khi đổi cửa sổ; thiết kế được các khoảng không chồng lấn; nhận diện trường hợp chồng lấn có chủ ý; kiểm tra điểm nằm đúng ranh giới; và tránh nhầm duplicate do truy vấn với duplicate point do ghi dữ liệu.

## 1. Cửa sổ thời gian là một quy tắc phân loại dữ liệu

Cửa sổ thời gian (time window) xác định tập điểm nào được tính cùng nhau. Khi truy vấn metrics, cảm biến hoặc sự kiện, một điểm thường được gán vào cửa sổ dựa trên timestamp của nó.

Giả sử có các điểm nhiệt độ:

| Timestamp UTC | temperature_c |
| --- | ---: |
| 08:00:00 | 25.0 |
| 08:04:59 | 25.2 |
| 08:05:00 | 25.4 |
| 08:09:59 | 25.6 |
| 08:10:00 | 25.8 |

Nếu chia thành các cửa sổ 5 phút liên tiếp, điểm đúng 08:05:00 phải thuộc cửa sổ bắt đầu lúc 08:05:00. Nó không được tính cả vào cửa sổ 08:00–08:05 và cửa sổ 08:05–08:10.

Một cửa sổ cần được định nghĩa bằng ít nhất bốn quyết định:

1. **Độ dài:** 1 phút, 5 phút, 1 giờ, một ngày hay một tháng lịch?
2. **Mốc căn chỉnh:** đầu giờ UTC, nửa đêm địa phương, đầu ca hay một mốc do nghiệp vụ quy định?
3. **Cách di chuyển:** các cửa sổ liên tiếp không chồng lấn hay cửa sổ trượt có phần giao nhau?
4. **Thời điểm chốt:** dữ liệu đến muộn trong bao lâu vẫn được phép cập nhật kết quả?

Cửa sổ không chỉ là tham số kỹ thuật. Chọn sai cửa sổ có thể làm sai số request, sản lượng, điện năng, số cảnh báo hoặc thời gian vi phạm SLA.

---

## 2. Chọn cửa sổ theo câu hỏi nghiệp vụ

Không nên chọn khoảng 5 phút hay 1 giờ chỉ vì đó là giá trị mặc định quen thuộc. Hãy bắt đầu từ câu hỏi mà người dùng cần trả lời.

| Câu hỏi | Cửa sổ phù hợp | Ví dụ |
| --- | --- | --- |
| Hệ thống đang hoạt động ra sao ngay lúc này? | Rolling window | CPU trung bình trong 5 phút gần nhất |
| Có bao nhiêu request trong mỗi khoảng báo cáo? | Fixed tumbling window | Tổng request theo từng 5 phút |
| Tốc độ có vượt ngưỡng liên tục không? | Sliding window | Kiểm tra trung bình 5 phút, cập nhật mỗi phút |
| Báo cáo sản lượng theo ngày làm việc | Calendar/business window | 07:00 hôm nay đến 07:00 ngày mai |
| Đối soát theo ca sản xuất | Shift window | Ca sáng, ca chiều, ca đêm |
| Đếm số phiên hoạt động ngăn cách bởi thời gian im lặng | Session window | Một phiên kết thúc khi thiết bị không gửi sự kiện trong 20 phút |
| Kiểm tra dữ liệu có đến đủ nhịp không? | Window theo cadence dự kiến | Mỗi thiết bị phải gửi ít nhất một mẫu mỗi phút |

### 2.1. Cửa sổ cố định không chồng lấn (tumbling)

Cửa sổ tumbling có độ dài cố định và nối tiếp nhau. Mỗi timestamp thuộc đúng một cửa sổ trong cùng một hệ quy chiếu.

Ví dụ cửa sổ 5 phút:

- [08:00, 08:05)
- [08:05, 08:10)
- [08:10, 08:15)

Đây là lựa chọn phù hợp cho:

- Tổng request theo từng khoảng.
- Số sự kiện phát sinh mỗi 5 phút.
- Nhiệt độ trung bình mỗi 15 phút.
- Sản lượng theo giờ hoặc theo ca.
- Downsampling để giảm số điểm hiển thị.

Nếu mục tiêu là lập báo cáo cộng dồn, tumbling thường dễ kiểm chứng vì các khoảng không chia sẻ điểm dữ liệu.

### 2.2. Cửa sổ trượt (sliding)

Cửa sổ trượt có thể dài hơn khoảng cách giữa hai lần đánh giá. Ví dụ: tính trung bình của 5 phút dữ liệu, nhưng cập nhật mỗi phút.

Các cửa sổ:

- [08:00, 08:05)
- [08:01, 08:06)
- [08:02, 08:07)
- [08:03, 08:08)

Một điểm ở 08:03 có thể xuất hiện trong nhiều cửa sổ. Đây là hành vi có chủ ý khi cần đánh giá liên tục, nhưng kết quả giữa các cửa sổ **không phải các phần độc lập để cộng lại**.

Sliding window phù hợp với:

- Alert cần đánh giá lại mỗi phút trên dữ liệu 5 phút.
- Moving average để làm mượt tín hiệu.
- Phát hiện xu hướng hoặc tình trạng kéo dài.
- Theo dõi SLA bằng khoảng nhìn lùi liên tục.

Không cộng số đếm của các cửa sổ trượt để tạo tổng kỳ báo cáo. Một sự kiện có thể đã được đếm trong nhiều cửa sổ.

### 2.3. Cửa sổ lịch (calendar window)

Cửa sổ lịch bám theo ranh giới giờ, ngày, tuần hoặc tháng:

- Mỗi giờ từ phút 00.
- Mỗi ngày từ 00:00 theo múi giờ nghiệp vụ.
- Mỗi tuần bắt đầu vào thứ Hai hoặc ngày đã quy định.
- Mỗi tháng từ ngày đầu tháng đến ngày đầu tháng kế tiếp.

Cửa sổ lịch phù hợp với báo cáo doanh thu, sản lượng, năng lượng, lịch trực và đối soát.

Cần ghi rõ múi giờ của lịch. Ngày 2026-12-06 tại Việt Nam bắt đầu lúc 2026-12-05T17:00:00Z. Nếu dùng nửa đêm UTC, báo cáo sẽ lệch 7 giờ so với ngày địa phương.

### 2.4. Cửa sổ theo ca hoặc mốc nghiệp vụ

Ca sản xuất không nhất thiết bắt đầu lúc nửa đêm. Ví dụ nhà máy có ba ca:

| Ca | Giờ địa phương | Ranh giới UTC tại Việt Nam |
| --- | --- | --- |
| Ca sáng | 07:00–15:00 | 00:00–08:00Z |
| Ca chiều | 15:00–23:00 | 08:00–16:00Z |
| Ca đêm | 23:00–07:00 hôm sau | 16:00–00:00Z hôm sau |

Để đối soát, hãy lưu quy tắc ca gồm múi giờ, giờ bắt đầu, độ dài và cách xử lý ngày đổi lịch. Không nên lấy các cửa sổ 8 giờ bắt đầu từ 00:00 UTC rồi gọi chúng là ca sáng/chiều/đêm nếu ranh giới thực tế không trùng.

Với ca đêm qua ngày, mã ca hoặc ngày sản xuất có thể dựa trên ngày bắt đầu ca, không phải ngày lịch tại thời điểm kết thúc. Quy tắc này cần được thống nhất ở tầng nghiệp vụ.

### 2.5. Cửa sổ phiên (session window)

Session window gom các sự kiện thành một phiên dựa trên khoảng im lặng giữa hai sự kiện. Ví dụ, nếu thiết bị không phát sự kiện trong 20 phút thì phiên được xem là kết thúc.

Đây là loại cửa sổ dựa trên dữ liệu và quy tắc inactivity, không tương đương với GROUP BY time(20m):

- time(20m) chia thời gian thành các đoạn cố định có mốc bắt đầu xác định.
- Session window bắt đầu theo sự kiện đầu tiên và kết thúc khi khoảng cách giữa hai sự kiện vượt ngưỡng.

Các hàm time-window cố định trong InfluxQL, Flux aggregateWindow() và SQL DATE_BIN() không tự biến một khoảng cố định thành session window. Nếu nghiệp vụ cần sessionization, phải xây dựng bước phát hiện khoảng gián đoạn bằng truy vấn/phép xử lý phù hợp với phiên bản hoặc xử lý ở tầng ứng dụng.

---

## 3. Quy tắc ranh giới: dùng khoảng nửa mở

### 3.1. Định nghĩa [start, stop)

Quy ước nên dùng cho các khoảng liền nhau là:

- Bao gồm điểm có timestamp bằng start.
- Loại trừ điểm có timestamp bằng stop.

Viết dưới dạng:

~~~sql
WHERE time >= start_time
  AND time < stop_time
~~~

Ví dụ:

| Khoảng | Điều kiện | Điểm 08:05:00 |
| --- | --- | --- |
| Cửa sổ A | time >= 08:00 AND time < 08:05 | Không thuộc |
| Cửa sổ B | time >= 08:05 AND time < 08:10 | Thuộc |
| Cửa sổ C | time >= 08:10 AND time < 08:15 | Không thuộc |

Nếu các cửa sổ nối tiếp nhau, mỗi điểm nằm đúng ranh giới chỉ được nhận bởi cửa sổ bắt đầu tại thời điểm đó.

### 3.2. Vì sao không dùng hai đầu đều bao gồm?

Nếu truy vấn cả hai khoảng đều dùng BETWEEN hoặc <= stop, điểm đúng 08:05:00 sẽ được trả về trong cả hai truy vấn:

- A: 08:00 <= time <= 08:05
- B: 08:05 <= time <= 08:10

Khi cộng hai kết quả, điểm ranh giới bị đếm hai lần.

Với dữ liệu nanosecond, không nên chữa lỗi bằng cách trừ một nanosecond khỏi stop. Cách đó buộc ứng dụng phụ thuộc vào độ chính xác timestamp và dễ sai khi đổi precision. Dùng điều kiện nửa mở để diễn đạt ý định rõ ràng.

### 3.3. Chia một ngày thành các cửa sổ liên tiếp

Một ngày UTC được chia thành 24 cửa sổ giờ:

| Cửa sổ | Start | Stop |
| --- | --- | --- |
| 1 | 00:00 | 01:00 |
| 2 | 01:00 | 02:00 |
| 3 | 02:00 | 03:00 |
| ... | ... | ... |
| 24 | 23:00 | 00:00 ngày kế tiếp |

Cửa sổ cuối phải dùng ngày kế tiếp làm stop. Khi ghép dữ liệu nhiều ngày, luôn tạo cặp mốc start/stop liên tục và nhất quán.

### 3.4. Điểm nằm đúng ranh giới là trường hợp phải kiểm thử

Giả sử cần tổng hợp [08:00, 09:00). Hãy kiểm thử ít nhất các timestamp:

| Timestamp | Kỳ vọng |
| --- | --- |
| 07:59:59.999999999 | Loại |
| 08:00:00.000000000 | Nhận |
| 08:59:59.999999999 | Nhận |
| 09:00:00.000000000 | Loại |
| 09:00:00.000000001 | Loại |

Bộ kiểm thử này phát hiện lỗi so sánh > thay vì >=, dùng <= ở stop hoặc sai precision.

---

## 4. Căn chỉnh cửa sổ với mốc thời gian đúng

Một cửa sổ 5 phút không tự động bắt đầu từ lúc truy vấn chạy. Nhiều hàm InfluxDB căn chỉnh cửa sổ theo mốc gốc hoặc các ranh giới định sẵn.

Ví dụ query từ 08:02 đến 08:17 với cửa sổ 5 phút có thể trả nhãn cửa sổ 08:00, 08:05, 08:10 và 08:15. Tuy nhiên, điểm trước 08:02 vẫn bị loại bởi time predicate; nhãn 08:00 không có nghĩa query đã đọc dữ liệu trước 08:02.

Cần phân biệt:

- **Query range:** giới hạn các điểm thô được phép tham gia tính toán.
- **Window boundary:** xác định điểm nào thuộc cùng một nhóm.
- **Output timestamp:** nhãn đại diện cho cửa sổ; có thể là start hoặc stop tùy ngôn ngữ/hàm.

### 4.1. Chọn origin

Khi nghiệp vụ cần cửa sổ bắt đầu tại một mốc riêng, hãy cấu hình origin/offset thay vì tự dịch timestamp của từng điểm.

Ví dụ cửa sổ 15 phút bắt đầu từ 07:00 địa phương Việt Nam. Mốc này tương ứng 00:00 UTC. Nếu cửa sổ 8 giờ bắt đầu từ 07:00 địa phương, các ranh giới tiếp theo là 00:00Z, 08:00Z và 16:00Z.

Không tự cộng offset vào cột time rồi group nếu mục tiêu chỉ là đổi ranh giới. Việc dịch timestamp có thể làm sai thời điểm sự kiện gốc.

### 4.2. Múi giờ và ngày lịch

Cửa sổ 24 giờ cố định và một ngày lịch không phải lúc nào cũng tương đương ở các vùng có daylight saving time. Ngày lịch có thể dài 23 hoặc 25 giờ khi đồng hồ địa phương đổi giờ.

Với báo cáo theo lịch địa phương:

- Chọn tên múi giờ, không chỉ một offset cố định, nếu vùng có DST.
- Tạo ranh giới theo lịch địa phương rồi chuyển về UTC để lọc dữ liệu.
- Kiểm tra ngày chuyển DST và các giờ địa phương không tồn tại hoặc xuất hiện hai lần.
- Không mặc định mỗi ngày lịch luôn có đúng 86.400 giây.

Việt Nam hiện dùng UTC+07:00 ổn định, nhưng các hệ thống tổng hợp nhiều quốc gia cần xử lý quy tắc múi giờ của từng địa điểm.

---

## 5. Thực hiện cửa sổ trong InfluxDB 3 SQL

### 5.1. DATE_BIN tạo các cửa sổ cố định

Trong InfluxDB 3 SQL, DATE_BIN(interval, time[, origin]) đưa timestamp về đầu bin gần nhất theo khoảng đã chọn. Origin mặc định là Unix epoch.

Ví dụ tổng request theo từng 5 phút:

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '5 minutes',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS window_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= TIMESTAMP '2026-12-06T08:00:00Z'
    AND time < TIMESTAMP '2026-12-06T09:00:00Z'
GROUP BY window_start, service
ORDER BY window_start, service;
~~~

window_start là nhãn đầu cửa sổ. Điều kiện WHERE xác định khoảng dữ liệu thô được đưa vào tổng hợp. Nếu query bắt đầu giữa một bin, bin đầu tiên có thể có nhãn sớm hơn thời điểm bắt đầu query nhưng chỉ chứa điểm nằm trong time range.

### 5.2. Dùng origin để căn chỉnh ca làm việc

Giả sử ca bắt đầu 07:00 giờ Việt Nam, tương ứng 00:00 UTC. Với bin 8 giờ, có thể dùng origin tương ứng:

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '8 hours',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS shift_start_utc,
    device_id,
    SUM(production_count) AS units_produced
FROM production_metrics
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
GROUP BY shift_start_utc, device_id
ORDER BY shift_start_utc, device_id;
~~~

Ở ví dụ này, các cửa sổ bắt đầu 00:00Z, 08:00Z và 16:00Z, tương ứng 07:00, 15:00 và 23:00 tại Việt Nam.

Nếu mốc ca không trùng với origin mặc định, truyền origin rõ ràng. Không suy ra ca từ nhãn ngày UTC.

### 5.3. Dùng DATE_BIN_GAPFILL khi cần hàng cho cửa sổ trống

DATE_BIN_GAPFILL() tạo hàng cho bin không có điểm, với giá trị aggregate ban đầu là null. Hàm yêu cầu có time bounds trong WHERE.

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '5 minutes', time) AS window_start,
    device_id,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-06T08:00:00Z'
    AND time < TIMESTAMP '2026-12-06T09:00:00Z'
GROUP BY window_start, device_id
ORDER BY window_start, device_id;
~~~

Một bin trống có nghĩa không có quan sát phù hợp trong khoảng đó. Nó không tự động có nghĩa nhiệt độ bằng 0, thiết bị tắt hoặc cảm biến gửi giá trị bình thường.

Có thể dùng LOCF (last observation carried forward) hoặc INTERPOLATE() để lấp khoảng trống khi nghiệp vụ cho phép:

- LOCF có thể hợp lý với một gauge giữ trạng thái đến lần đo mới, nhưng cần giới hạn thời gian giữ giá trị.
- INTERPOLATE có thể hợp lý với một tín hiệu biến đổi liên tục và có giả định nội suy phù hợp.
- Không dùng hai cách trên để tạo ra sự kiện hoặc request chưa từng xảy ra.
- Không thay null bằng 0 cho counter, lỗi, sản lượng hoặc số lần giao dịch nếu không có quy tắc nghiệp vụ xác nhận.

Trong InfluxDB 3 Core, DATE_BIN_GAPFILL hiện hỗ trợ các khoảng đến tuần; các khoảng tháng, năm và thế kỷ không được hỗ trợ bởi hàm này. Kiểm tra tài liệu của edition/release đang chạy trước khi dựa vào tính năng gapfill.

### 5.4. Cửa sổ theo giờ địa phương trong SQL

Nếu cần bin theo giờ trên đồng hồ địa phương thay vì ranh giới UTC, InfluxDB 3 Core có DATE_BIN_WALLCLOCK(). Hàm dùng múi giờ của timestamp đầu vào để tính ranh giới.

Ví dụ tổng hợp theo ngày Việt Nam:

~~~sql
SELECT
    DATE_BIN_WALLCLOCK(
        INTERVAL '1 day',
        tz(time, 'Asia/Ho_Chi_Minh')
    ) AS local_day,
    device_id,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-05T17:00:00Z'
    AND time < TIMESTAMP '2026-12-06T17:00:00Z'
GROUP BY local_day, device_id
ORDER BY local_day, device_id;
~~~

DATE_BIN_WALLCLOCK() hỗ trợ các khoảng từ nanosecond đến tuần; không hỗ trợ tháng, năm hoặc thế kỷ. Với vùng có DST, ranh giới giờ địa phương có thể bị nhảy hoặc lặp. Cần kiểm thử các ngày chuyển DST nếu báo cáo có yêu cầu lịch địa phương.

---

## 6. Thực hiện cửa sổ trong Flux của InfluxDB 2.x

### 6.1. range() tạo giới hạn đầu vào nửa mở

Trong Flux, range(start:, stop:) bao gồm timestamp bằng start và loại timestamp bằng stop. Nó cũng thêm _start và _stop vào group key để các bước windowing biết giới hạn truy vấn.

~~~flux
from(bucket: "factory_metrics")
    |> range(
        start: 2026-12-06T08:00:00Z,
        stop: 2026-12-06T09:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
~~~

Dùng cùng quy tắc nửa mở khi chia truy vấn thành các lô liên tiếp. Không dùng stop của lô trước làm inclusive endpoint.

### 6.2. aggregateWindow() cho tumbling window

Ví dụ tổng request mỗi 5 phút:

~~~flux
from(bucket: "factory_metrics")
    |> range(
        start: 2026-12-06T08:00:00Z,
        stop: 2026-12-06T09:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
    |> aggregateWindow(
        every: 5m,
        period: 5m,
        fn: sum,
        createEmpty: false,
        timeSrc: "_start",
    )
~~~

every là khoảng cách giữa các lần bắt đầu cửa sổ. period là độ dài cửa sổ. Khi period bằng every, các cửa sổ nối tiếp nhau và không chồng lấn.

aggregateWindow() mặc định dùng _stop làm nguồn timestamp đầu ra và ghi vào _time. Nếu dashboard cần nhãn đầu cửa sổ, có thể đặt timeSrc: "_start". Cần thống nhất cách gắn nhãn giữa các query; nếu một query dùng đầu cửa sổ và query khác dùng cuối cửa sổ, việc join theo _time có thể lệch.

### 6.3. Sliding window với every nhỏ hơn period

Ví dụ tính tổng trong 5 phút, cập nhật mỗi phút:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.service == "checkout"
    )
    |> aggregateWindow(
        every: 1m,
        period: 5m,
        fn: sum,
        createEmpty: false,
        timeSrc: "_stop",
    )
~~~

Mỗi cửa sổ mới cách cửa sổ trước một phút nhưng chứa năm phút dữ liệu. Một request có thể tham gia năm kết quả liên tiếp. Đây là cách hợp lệ để tạo tín hiệu alert trượt, nhưng không được cộng các kết quả đó để tính tổng 30 phút.

Nếu cần một báo cáo tổng request theo từng phút không chồng lấn, đặt every: 1m và period: 1m.

### 6.4. period nhỏ hơn every tạo khoảng trống

Nếu every: 5m nhưng period: 2m, chỉ hai phút đầu của mỗi chu kỳ được đưa vào aggregate; ba phút còn lại không thuộc cửa sổ nào. Điều này có thể là chủ ý cho một số nghiệp vụ, nhưng thường là cấu hình sai khi mục tiêu là báo cáo liên tục.

| every | period | Kết quả |
| --- | --- | --- |
| 5m | 5m | Tumbling, không chồng lấn |
| 1m | 5m | Sliding, cửa sổ chồng lấn |
| 5m | 2m | Có khoảng thời gian không được tính |
| 5m | 10m | Chồng lấn 5 phút giữa các cửa sổ |

### 6.5. offset và location căn chỉnh ranh giới

Flux aggregateWindow() hỗ trợ offset để dịch ranh giới và location để xác định múi giờ khi tính cửa sổ lịch.

Ví dụ tuần bắt đầu vào thứ Hai thay vì thứ Năm (mốc tuần mặc định theo Unix epoch):

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
    |> aggregateWindow(
        every: 1w,
        offset: -3d,
        fn: sum,
        createEmpty: false,
        timeSrc: "_start",
    )
~~~

Nếu cần cửa sổ theo múi giờ địa phương:

~~~flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "factory_metrics")
    |> range(start: -30d)
    |> filter(fn: (r) => r._measurement == "production_metrics")
    |> aggregateWindow(
        every: 1d,
        fn: sum,
        createEmpty: false,
        timeSrc: "_start",
    )
~~~

location ảnh hưởng tới ranh giới cửa sổ theo múi giờ; timestamp trong _time vẫn biểu diễn UTC. Khi so sánh kết quả từ nhiều hệ thống, cần thống nhất cả timezone và origin/offset.

### 6.6. createEmpty không tạo ra số đo bằng 0

createEmpty: true có thể tạo bảng trống cho các cửa sổ không có dữ liệu. Aggregate functions có thể giữ bảng trống; selector functions được thiết kế để bỏ bảng trống.

Không suy ra thiết bị không phát sinh lỗi chỉ vì cửa sổ trống. Phải phân biệt:

- Không có mẫu nào đến.
- Có mẫu với giá trị bằng 0.
- Có mẫu nhưng field cần đọc là null/không tồn tại.
- Thiết bị không hoạt động hoặc không được giám sát.

---

## 7. Thực hiện cửa sổ trong InfluxQL

### 7.1. GROUP BY time() dùng các ranh giới định sẵn

InfluxQL sử dụng GROUP BY time(interval[, offset]) để tổng hợp dữ liệu theo các cửa sổ thời gian.

~~~sql
SELECT
    SUM("request_count")
FROM "http_requests"
WHERE
    time >= '2026-12-06T08:00:00Z'
    AND time < '2026-12-06T09:00:00Z'
GROUP BY time(5m), "service";
~~~

Các ranh giới cửa sổ được căn theo các mốc thời gian định sẵn, độc lập với điểm bắt đầu của WHERE. Vì vậy nếu query bắt đầu 08:02, cửa sổ đầu có thể được gắn nhãn 08:00 nhưng chỉ chứa các điểm từ 08:02 trở đi.

Timestamp trả về là đầu cửa sổ. Đừng nhầm nhãn 08:00 với việc query đã đọc dữ liệu trước 08:02.

### 7.2. offset dịch ranh giới cửa sổ

Có thể dùng offset để căn cửa sổ theo ca hoặc lịch nghiệp vụ:

~~~sql
SELECT
    SUM("production_count")
FROM "production_metrics"
WHERE
    time >= '2026-12-06T00:00:00Z'
    AND time < '2026-12-07T00:00:00Z'
GROUP BY time(8h, 0h), "device_id";
~~~

Với báo cáo theo ngày Việt Nam, nửa đêm địa phương tương ứng 17:00 UTC ngày trước đó. Có thể căn cửa sổ ngày bằng offset 17 giờ:

~~~sql
SELECT
    SUM("production_count")
FROM "production_metrics"
WHERE
    time >= '2026-12-05T17:00:00Z'
    AND time < '2026-12-06T17:00:00Z'
GROUP BY time(1d, 17h), "device_id";
~~~

Offset của InfluxQL dịch ranh giới UTC; nó không phải cơ chế timezone-aware cho mọi quy tắc DST. Với vùng có daylight saving time, dùng cách xử lý lịch/múi giờ của hệ thống hỗ trợ thay vì hard-code một offset quanh năm.

### 7.3. fill() thay đổi cách thể hiện cửa sổ trống

Ví dụ:

~~~sql
SELECT
    COUNT("request_id")
FROM "http_requests"
WHERE
    time >= '2026-12-06T08:00:00Z'
    AND time < '2026-12-06T09:00:00Z'
GROUP BY time(5m), "service" fill(null);
~~~

fill(null) giữ rõ khoảng không có dữ liệu. Các lựa chọn như fill(0) hoặc fill(previous) có thể thay đổi cách diễn giải:

- fill(0) chỉ đúng nếu không có điểm thực sự có nghĩa là số lượng bằng 0.
- fill(previous) chỉ hợp lý với một số gauge/state có thể giữ nguyên đến lần cập nhật kế tiếp.
- Không dùng fill để biến mất kết nối hoặc thiếu telemetry thành một giá trị nghiệp vụ hợp lệ.

---

## 8. Dữ liệu đến muộn và ghi lại dữ liệu cũ

### 8.1. Event time khác arrival time

Timestamp của điểm thường đại diện cho thời điểm sự kiện/đo lường xảy ra. Thời điểm hệ thống nhận hoặc ghi điểm có thể muộn hơn.

Ví dụ:

- Cảm biến đo lúc 08:04:58.
- Gateway mất mạng và gửi lại lúc 08:12:00.
- Điểm vẫn có event time 08:04:58.

Khi truy vấn theo time, điểm thuộc cửa sổ 08:00–08:05 dù được ghi vào hệ thống sau đó. Vì vậy kết quả của cửa sổ lịch sử có thể thay đổi sau khi dữ liệu đến muộn.

Nếu cần đo độ trễ ingest, hãy lưu riêng thời điểm nhận dữ liệu, ví dụ field received_at, hoặc phát sự kiện audit riêng. Không thay timestamp sự kiện bằng thời điểm nhận chỉ để làm cho dữ liệu “mới hơn”; như vậy sẽ làm sai thời gian xảy ra sự kiện.

### 8.2. Thiết lập grace period trước khi chốt báo cáo

Nếu telemetry có thể đến muộn tối đa 3 phút, hệ thống báo cáo có thể chờ một khoảng grace period trước khi coi cửa sổ đã hoàn tất.

Ví dụ truy vấn chỉ xử lý các điểm cũ hơn thời điểm hiện tại 3 phút:

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    host,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '30 minutes'
    AND time < NOW() - INTERVAL '3 minutes'
GROUP BY window_start, host
ORDER BY window_start, host;
~~~

Khoảng 3 phút chỉ là ví dụ. Giá trị thật phải dựa trên phân bố độ trễ đo được, khả năng retry và yêu cầu độ trễ báo cáo.

InfluxDB lưu và truy vấn theo timestamp của điểm; việc một báo cáo đã được nghiệp vụ “chốt” sau bao lâu là quy tắc của ứng dụng/pipeline. Nếu hệ thống cho phép điểm đến muộn cập nhật lại báo cáo, hãy chạy lại hoặc tính lại các cửa sổ bị ảnh hưởng.

### 8.3. Không chỉ kiểm tra cửa sổ đang mở

Một job chỉ truy vấn phút hiện tại sẽ bỏ sót điểm đến muộn của phút trước. Cách vận hành thường an toàn hơn là:

1. Xác định độ trễ ingest điển hình và mức trễ tối đa chấp nhận.
2. Mỗi lần chạy, đọc lại một vùng lịch sử có overlap đủ lớn.
3. Tính lại toàn bộ aggregate của các cửa sổ trong vùng đó.
4. Ghi kết quả theo cách idempotent hoặc thay thế có kiểm soát.
5. Theo dõi số điểm đến muộn và số cửa sổ bị điều chỉnh.

Đọc lại vùng lịch sử có chủ ý không đồng nghĩa với đếm trùng. Đếm trùng xảy ra khi kết quả của các lần chạy bị cộng dồn mà không có khóa hoặc quy tắc thay thế rõ ràng.

### 8.4. Điểm đến sai thứ tự thời gian

Dữ liệu có thể đến theo thứ tự khác với timestamp:

- Điểm A có event time 08:05, đến lúc 08:06.
- Điểm B có event time 08:03, đến lúc 08:07.

Khi tính theo event time, B vẫn thuộc trước A. Không dùng thứ tự nhận dữ liệu như thứ tự sự kiện nếu nguồn có khả năng gửi lại hoặc buffer.

Với counter, gauge và sự kiện, hãy chọn phép tổng hợp phù hợp với ý nghĩa dữ liệu. Một counter được gửi lại muộn không thể được cộng như một delta mới nếu đó chỉ là một snapshot cũ.

---

## 9. Duplicate point khi ghi dữ liệu khác với đếm trùng ở cửa sổ

Hai vấn đề thường bị nhầm:

- **Window overlap:** cùng một điểm hợp lệ xuất hiện trong nhiều cửa sổ truy vấn do thiết kế sliding window.
- **Duplicate point:** nhiều lần ghi có cùng định danh điểm trong storage.

Giải quyết một vấn đề không tự giải quyết vấn đề còn lại.

### 9.1. Định danh point

Với InfluxDB line protocol, point được xác định bởi:

- Measurement/table.
- Toàn bộ tag set.
- Timestamp.

Field key/value không làm point trở thành một định danh mới. Thêm field version=2 không tạo point riêng nếu measurement, tag set và timestamp vẫn giống nhau.

Ví dụ hai lần ghi cùng identity:

~~~text
http_requests,host=edge-01,service=checkout request_count=10i 1796544000000000000
http_requests,host=edge-01,service=checkout error_count=1i 1796544000000000000
~~~

Đây là hai lần ghi cùng point identity. Chúng không phải hai event độc lập chỉ vì field khác nhau.

### 9.2. InfluxDB 1.x và 2.x

Trong InfluxDB 1.x/2.x, nếu ghi lại point có cùng measurement, tag set và timestamp:

- Field set mới được hợp nhất với field set cũ.
- Field key không xung đột được giữ lại.
- Nếu cùng field key xuất hiện ở cả hai lần ghi, giá trị của lần ghi mới được ưu tiên theo hành vi duplicate point được tài liệu hóa.

Điều này hữu ích cho retry một point hoặc bổ sung field, nhưng có thể gây sai nếu hai sự kiện độc lập vô tình có cùng timestamp và tag set.

### 9.3. InfluxDB 3 Core

Trong InfluxDB 3 Core, point có cùng table, tag set và timestamp cũng được hợp nhất field set. Tuy nhiên, nếu các lần ghi trùng cùng một field key, giá trị được giữ lại **không được bảo đảm là giá trị của lần ghi sau**.

Không dùng duplicate overwrite như cơ chế upsert để duy trì “giá trị mới nhất” trong InfluxDB 3 Core. Cần chọn mô hình ghi append-only hoặc thiết kế định danh khác theo tài liệu sản phẩm.

Không suy hành vi của mọi edition InfluxDB 3 chỉ từ tài liệu Core; xác minh đúng sản phẩm và release đang triển khai.

### 9.4. Retry và replay phải có quy tắc idempotency

Khi client không nhận được phản hồi ghi, nó có thể retry. Nếu lần ghi đầu đã thành công, retry cùng payload có thể gặp lại cùng point identity.

Trước khi bật retry/replay, cần xác định:

- Timestamp có ổn định giữa các lần retry không?
- Tag set có ổn định không?
- Payload có giống hoàn toàn không?
- Một lần replay là khôi phục cùng dữ liệu hay là một sự kiện mới?
- Nếu cùng field thay đổi giữa hai lần ghi, phiên bản InfluxDB xử lý xung đột ra sao?

Với InfluxDB 3 Core, không dựa vào thứ tự ghi để giải quyết xung đột field. Với mọi phiên bản, đừng coi việc thêm field event_id là cách tạo point riêng vì field không tham gia identity.

### 9.5. Bảo toàn hai sự kiện thực sự khác nhau

Giả sử hai cảnh báo độc lập xảy ra cùng timestamp, cùng measurement và cùng tag set. Nếu cần lưu cả hai, chúng phải có identity khác nhau.

Có thể cân nhắc:

- Thêm tag định danh sự kiện nếu yêu cầu truy vấn và cardinality cho phép.
- Dùng timestamp chính xác đủ phân biệt nếu hai sự kiện thực sự có thời điểm khác nhau.
- Dùng kho sự kiện chuyên dụng nếu event ID có cardinality rất cao hoặc yêu cầu lưu audit nguyên bản.

Không tăng timestamp giả tạo một nanosecond chỉ để né duplicate nếu điều đó làm sai thứ tự/thời điểm nghiệp vụ. Không thêm tag ngẫu nhiên cho mọi metric mà không đánh giá tác động cardinality.

### 9.6. Telegraf Dedup processor không phải bộ khử trùng lặp event ID

Telegraf có processor dedup để lọc metrics mà field values lặp lại chính xác so với giá trị trước. Plugin có thể lưu trạng thái qua lần chạy nếu cấu hình state file.

Nó hữu ích khi muốn giảm các lần gửi gauge không đổi, nhưng không tương đương một bộ khử trùng lặp sự kiện theo event ID:

- Hai sự kiện khác nhau có cùng field values vẫn có thể là hai sự kiện hợp lệ.
- Một gauge lặp giá trị có thể là quan sát theo chu kỳ cần giữ để chứng minh sensor còn hoạt động.
- Nếu lọc dữ liệu không đổi, có thể mất thông tin về cadence và freshness.

Chỉ bật dedup sau khi xác định loại metric và mục tiêu quan sát.

---

## 10. Tổng hợp nhiều cửa sổ mà không cộng trùng

### 10.1. Không cộng kết quả của sliding windows

Giả sử một request xuất hiện lúc 08:03 và các cửa sổ 5 phút được đánh giá mỗi phút. Request đó có thể nằm trong kết quả 08:00–08:05, 08:01–08:06, 08:02–08:07, 08:03–08:08 và 08:04–08:09.

Nếu cộng năm kết quả, một request bị tính năm lần. Các kết quả sliding window là các góc nhìn chồng lấn, không phải các phần để ghép thành tổng.

### 10.2. Không cộng average mà bỏ qua số mẫu

Giả sử:

- Cửa sổ A có 100 mẫu, trung bình 20.
- Cửa sổ B có 10 mẫu, trung bình 80.

Trung bình của hai trung bình là 50, nhưng trung bình của toàn bộ 110 mẫu là:

**(100 × 20 + 10 × 80) / 110 = 25.45**

Để gộp nhiều cửa sổ, cần giữ tổng giá trị và số mẫu (sum/count), hoặc tính lại từ dữ liệu thô. Không lấy trung bình các average nếu số lượng mẫu mỗi cửa sổ khác nhau.

### 10.3. COUNT và COUNT DISTINCT có ngữ nghĩa khác nhau

- COUNT(*) đếm số dòng/điểm được truy vấn.
- COUNT(field) đếm số giá trị field không null theo semantics của SQL.
- COUNT(DISTINCT device_id) đếm định danh thiết bị duy nhất trong phạm vi cửa sổ.

Nếu một thiết bị xuất hiện trong nhiều cửa sổ, cộng các kết quả COUNT(DISTINCT device_id) không tạo ra số thiết bị duy nhất của toàn kỳ. Phải tính distinct trên toàn kỳ hoặc hợp nhất tập định danh trước khi đếm.

### 10.4. Counter snapshot không phải delta

Một field như requests_total là snapshot tích lũy. Không cộng các snapshot theo từng mẫu để ra tổng request; việc đó cộng lặp các request đã được đếm ở mẫu trước.

Cần chuyển snapshot thành delta giữa hai mẫu hợp lệ, xử lý reset/rollover, rồi mới tổng hợp delta theo cửa sổ nghiệp vụ. Nếu cửa sổ bắt đầu giữa hai mẫu, phải xác định mẫu trước cửa sổ có được dùng làm baseline hay không.

### 10.5. Gapfill không biến khoảng trống thành dữ liệu thật

Khi dùng fill, LOCF, INTERPOLATE hoặc gapfill, hãy giữ khả năng phân biệt:

- Có quan sát thật.
- Không có quan sát.
- Có giá trị được suy diễn.

Nếu downstream cộng hoặc đếm các giá trị được lấp mà không biết nguồn gốc, báo cáo có thể biến thiếu telemetry thành sản lượng hoặc sự kiện giả.

---

## 11. Ví dụ xuyên suốt: Tổng request theo giờ và dữ liệu đến muộn

Giả sử hệ thống cần báo cáo tổng request của dịch vụ checkout theo từng giờ UTC. Khoảng báo cáo là ngày 6 tháng 12, từ 00:00 đến 24:00 UTC.

### 11.1. Truy vấn từng giờ bằng SQL InfluxDB 3

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
    AND service = 'checkout'
GROUP BY hour_start, service
ORDER BY hour_start;
~~~

Mỗi điểm ở đúng 01:00:00 thuộc cửa sổ 01:00–02:00. Cửa sổ 00:00–01:00 không bao gồm điểm đúng 01:00.

### 11.2. Cùng mục tiêu bằng Flux

~~~flux
from(bucket: "factory_metrics")
    |> range(
        start: 2026-12-06T00:00:00Z,
        stop: 2026-12-07T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.service == "checkout"
    )
    |> aggregateWindow(
        every: 1h,
        period: 1h,
        fn: sum,
        createEmpty: false,
        timeSrc: "_start",
    )
~~~

Dùng _start làm timestamp đầu ra để nhãn giờ thể hiện đầu cửa sổ. Nếu dùng mặc định _stop, cần nhớ _time sẽ mang mốc cuối cửa sổ.

### 11.3. Cùng mục tiêu bằng InfluxQL

~~~sql
SELECT SUM("request_count")
FROM "http_requests"
WHERE
    "service" = 'checkout'
    AND time >= '2026-12-06T00:00:00Z'
    AND time < '2026-12-07T00:00:00Z'
GROUP BY time(1h);
~~~

InfluxQL căn cửa sổ theo ranh giới định sẵn; query range chỉ quyết định điểm thô nào được tính. Một nhãn cửa sổ có thể nằm trước thời điểm bắt đầu query nếu query bắt đầu giữa một bin.

### 11.4. Xử lý request đến muộn

Một request có event time 00:59:58 nhưng chỉ được gửi tới InfluxDB lúc 01:04. Nó thuộc giờ 00:00–01:00, không thuộc giờ 01:00–02:00.

Nếu báo cáo giờ 00:00–01:00 đã chạy lúc 01:01, kết quả ban đầu có thể thiếu request này. Hệ thống cần:

1. Chọn grace period theo độ trễ ingest đo được.
2. Đọc lại các cửa sổ gần nhất sau grace period.
3. Tính lại tổng của từng cửa sổ thay vì cộng phần retry vào tổng cũ.
4. Ghi kết quả đã tính lại theo khóa cửa sổ/service hoặc lưu bảng kết quả có version.
5. Theo dõi số lượng bản ghi đến muộn để điều chỉnh grace period.

---

## 12. Quy trình kiểm chứng tính đúng đắn

Trước khi đưa một truy vấn cửa sổ vào dashboard, alert hoặc báo cáo, kiểm tra theo trình tự:

1. **Xác định đối tượng đếm:** point, event, request, snapshot, delta hay thiết bị duy nhất?
2. **Chọn loại cửa sổ:** tumbling, sliding, calendar, shift hay session.
3. **Chốt timezone và origin:** UTC, địa phương, đầu ca hay mốc tùy chỉnh?
4. **Chốt ranh giới:** start inclusive, stop exclusive.
5. **Kiểm tra cửa sổ đầu/cuối:** query bắt đầu giữa bin có nhãn sớm hơn không; có điểm ngoài khoảng bị loại đúng không?
6. **Kiểm tra overlap:** nếu period > every, mỗi điểm có xuất hiện nhiều lần theo đúng ý định không?
7. **Kiểm tra timestamp output:** nhãn là start hay stop?
8. **Kiểm tra missing data:** null, zero, LOCF và interpolation có ý nghĩa đúng với metric không?
9. **Kiểm tra late arrival:** điểm cũ có được gửi lại; cửa sổ lịch sử có được tính lại không?
10. **Kiểm tra duplicate point:** retry có cùng measurement/table, tag set và timestamp không?
11. **Kiểm tra version semantics:** đặc biệt xung đột field khi duplicate write trên InfluxDB 3 Core.
12. **So sánh với dữ liệu thô:** tự tính một vài cửa sổ nhỏ, gồm điểm ngay trước, đúng tại và ngay sau ranh giới.

### 12.1. Bộ test ranh giới tối thiểu

Với cửa sổ [08:00, 08:05), tạo dữ liệu kiểm thử có timestamp:

- 07:59:59.999999999 — phải bị loại.
- 08:00:00.000000000 — phải được nhận.
- 08:04:59.999999999 — phải được nhận.
- 08:05:00.000000000 — phải bị loại khỏi cửa sổ này.
- 08:05:00.000000000 — phải được nhận ở cửa sổ tiếp theo.

Sau đó chạy query cho hai cửa sổ liên tiếp và xác nhận tổng số điểm của hai kết quả bằng số điểm thô trong [08:00, 08:10), với điều kiện không có sliding overlap.

### 12.2. Bộ test late data và retry

- Ghi một điểm có event time thuộc cửa sổ đã qua.
- Chạy query trước khi ghi và ghi lại kết quả.
- Ghi điểm đến muộn.
- Chạy lại query cùng time range và xác nhận cửa sổ cũ được cập nhật.
- Gửi retry cùng payload để xác minh behavior theo phiên bản.
- Gửi hai payload cùng identity nhưng field value xung đột để kiểm tra chính sách; không dựa vào last write wins ở InfluxDB 3 Core.

---

## 13. Ma trận lựa chọn theo phiên bản InfluxDB

| Nền tảng | Cách tạo cửa sổ | Căn chỉnh | Lưu ý |
| --- | --- | --- | --- |
| InfluxDB 1.x InfluxQL | GROUP BY time(interval[, offset]) | Ranh giới preset và offset | WHERE giới hạn điểm thô; output time là đầu cửa sổ |
| InfluxDB 2.x Flux | aggregateWindow() hoặc window() | every, period, offset, location | range() start inclusive, stop exclusive; output timestamp cấu hình được |
| InfluxDB 2.x InfluxQL compatibility | GROUP BY time() | Ranh giới preset và offset | Cần đúng database/retention policy mapping |
| InfluxDB 3 Core SQL | DATE_BIN() | Interval và origin | Output là đầu bin; origin mặc định Unix epoch |
| InfluxDB 3 Core SQL gapfill | DATE_BIN_GAPFILL() | Interval và origin | Cần time bounds; hàng trống ban đầu là null |
| InfluxDB 3 Core SQL theo giờ địa phương | DATE_BIN_WALLCLOCK() | Múi giờ của timestamp và origin | Lưu ý DST và giới hạn đơn vị interval |
| InfluxDB 3 Core InfluxQL | GROUP BY time() | Ranh giới preset và offset | Không trộn cú pháp SQL với InfluxQL |

Các ví dụ trong bài là mẫu theo từng ngôn ngữ và sản phẩm. Trước khi triển khai, xác nhận đúng endpoint, edition, phiên bản và tính năng được hỗ trợ.

---

## 14. Bài thực hành: Đối soát sản lượng theo ca và request theo giờ

Giả sử bucket factory_metrics chứa:

- Measurement production_metrics, field production_count, tag device_id.
- Measurement http_requests, field request_count, tag service, host.
- Measurement device_events, field event_code, tag device_id.

### Bước 1 — Chọn ranh giới nghiệp vụ

Nhà máy dùng ba ca 8 giờ, bắt đầu lúc 07:00, 15:00 và 23:00 giờ Việt Nam. Chuyển sang UTC và ghi rõ:

- Ca 1: [00:00Z, 08:00Z)
- Ca 2: [08:00Z, 16:00Z)
- Ca 3: [16:00Z, 00:00Z ngày tiếp theo)

Giải thích vì sao dùng [start, stop) giúp điểm đúng 08:00Z chỉ thuộc ca 2.

### Bước 2 — Tổng hợp theo giờ bằng SQL 3.x

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
GROUP BY hour_start, service
ORDER BY hour_start, service;
~~~

Kiểm tra điểm ở 01:00:00 được đưa vào cửa sổ nào.

### Bước 3 — Tạo sliding window cho cảnh báo

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.service == "checkout"
    )
    |> aggregateWindow(
        every: 1m,
        period: 5m,
        fn: sum,
        createEmpty: false,
        timeSrc: "_stop",
    )
~~~

Giải thích vì sao các kết quả liên tiếp chồng lấn và vì sao không cộng chúng để ra tổng 30 phút.

### Bước 4 — Kiểm tra điểm đến muộn

Ghi một điểm có event time thuộc cửa sổ trước nhưng đến sau thời điểm báo cáo. Chạy lại query cùng time range và xác nhận aggregate lịch sử thay đổi.

Đề xuất grace period dựa trên dữ liệu độ trễ, không chọn một khoảng tùy ý rồi coi đó là đảm bảo.

### Bước 5 — Kiểm tra duplicate point

Ghi hai dòng có cùng measurement/table, tag set và timestamp nhưng field khác nhau. Đối chiếu hành vi của phiên bản InfluxDB đang dùng. Không giả định InfluxDB 3 Core luôn giữ giá trị của lần ghi sau.

### Tiêu chí hoàn thành

- [ ] Chọn được loại cửa sổ theo câu hỏi nghiệp vụ.
- [ ] Phân biệt tumbling và sliding window.
- [ ] Dùng khoảng nửa mở cho các kỳ liền nhau.
- [ ] Giải thích được origin/offset và nhãn output.
- [ ] Phân biệt event time và arrival time.
- [ ] Có quy tắc grace period và tính lại cửa sổ cũ.
- [ ] Phân biệt duplicate point với window overlap.
- [ ] Nêu đúng khác biệt duplicate field conflict giữa InfluxDB 1.x/2.x và 3 Core.
- [ ] Kiểm thử điểm trước, đúng tại và sau ranh giới.

---

## 15. Checklist production

### Thiết kế cửa sổ

- [ ] Đã xác định câu hỏi nghiệp vụ trước khi chọn interval.
- [ ] Đã chọn tumbling, sliding, calendar, shift hoặc session window phù hợp.
- [ ] Đã xác định timezone và origin.
- [ ] Đã xác định every và period nếu dùng Flux.
- [ ] Đã kiểm tra offset nếu dùng InfluxQL hoặc Flux.
- [ ] Đã xác định output timestamp là đầu hay cuối cửa sổ.

### Ranh giới và tổng hợp

- [ ] Dùng start inclusive, stop exclusive.
- [ ] Không dùng BETWEEN cho các partition cần ghép liên tiếp nếu không xử lý endpoint trùng.
- [ ] Có test timestamp ngay trước, đúng tại và ngay sau biên.
- [ ] Không cộng các kết quả sliding window.
- [ ] Không cộng average mà bỏ qua số mẫu.
- [ ] Không cộng counter snapshot như thể chúng là delta.

### Dữ liệu đến muộn và duplicate

- [ ] Phân biệt event time với thời điểm ingest.
- [ ] Có grace period phù hợp với độ trễ thực tế.
- [ ] Có quy trình tính lại cửa sổ khi dữ liệu cũ đến muộn.
- [ ] Retry/replay có identity và payload ổn định.
- [ ] Không dùng field event_id để giả định tạo point identity mới.
- [ ] Đã xác nhận behavior duplicate point theo phiên bản InfluxDB.
- [ ] Không dùng Telegraf Dedup để loại sự kiện chỉ vì field values lặp lại.

**Ghi nhớ:** Một cửa sổ đúng phải trả lời đúng câu hỏi nghiệp vụ, dùng ranh giới nhất quán và có chính sách cho dữ liệu đến muộn. Khoảng nửa mở giúp các kỳ tumbling ghép liền nhau mà không đếm hai lần. Sliding window được phép chồng lấn nhưng kết quả không thể cộng như các phần độc lập. Duplicate point là vấn đề định danh khi ghi dữ liệu; cách xử lý xung đột field còn phụ thuộc thế hệ InfluxDB.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — DATE_BIN, DATE_BIN_GAPFILL, DATE_BIN_WALLCLOCK và origin.
2. [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/sql/where/) — lọc timestamp bằng điều kiện thời gian.
3. [InfluxDB 3 Core — InfluxQL GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/) — ranh giới preset, offset và fill của GROUP BY time().
4. [InfluxDB 1.x — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/) — cú pháp GROUP BY time() và offset.
5. [Flux — range()](https://docs.influxdata.com/flux/v0/stdlib/universe/range/) — start được bao gồm và stop bị loại trừ.
6. [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — every, period, offset, location, timeSrc, timeDst và createEmpty.
7. [Flux — window()](https://docs.influxdata.com/flux/v0/stdlib/universe/window/) — phân vùng bản ghi, _start, _stop và cửa sổ chồng lấn.
8. [Flux — timezone.location()](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/) — xác định location cho ranh giới cửa sổ theo timezone.
9. [InfluxDB OSS 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — union field set và cách giữ hai point có cùng identity.
10. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — point identity, duplicate point và cảnh báo overwrite không xác định.
11. [Telegraf — Dedup processor plugin](https://docs.influxdata.com/telegraf/v1/processor-plugins/dedup/) — lọc metrics có field values lặp lại.
12. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — cú pháp SQL và các hàm thời gian được hỗ trợ.
