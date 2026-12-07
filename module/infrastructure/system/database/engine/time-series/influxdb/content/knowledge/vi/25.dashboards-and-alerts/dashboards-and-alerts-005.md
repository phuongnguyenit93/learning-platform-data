# Biểu diễn đơn vị, múi giờ, dữ liệu thiếu và nhiều chuỗi

> **Chương:** Dashboard và cảnh báo  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Chuẩn hóa cách dashboard đọc và trình bày dữ liệu chuỗi thời gian: đơn vị đo, timestamp và múi giờ, khoảng trống/null/zero, cách tạo cửa sổ thời gian và cách tách nhiều series theo tag. Ví dụ truy vấn phân biệt InfluxDB 1.x/2.x (InfluxQL hoặc Flux) với InfluxDB 3 (SQL).

## 1. Dashboard cần giữ đúng ý nghĩa của dữ liệu

Một biểu đồ có thể trông đẹp nhưng vẫn gây hiểu sai nếu trục tung không ghi đơn vị, thời gian hiển thị lệch múi giờ, khoảng mất dữ liệu bị nối thành đường liên tục hoặc nhiều thiết bị bị gộp vào một series.

Trước khi dựng panel, cần xác định bốn điều:

1. **Giá trị đại diện cho đại lượng nào?** Nhiệt độ, áp suất, độ ẩm, lưu lượng, công suất hay số lượng sự kiện.
2. **Giá trị được lưu theo đơn vị nào?** Ví dụ `temp_c` là °C, `pressure_kpa` là kPa, `humidity_pct` là phần trăm.
3. **Thời điểm nào được biểu diễn?** Thời điểm đo, thời điểm ingest hay mốc đầu/cuối của cửa sổ tổng hợp.
4. **Mỗi đường biểu diễn một đối tượng nào?** Một thiết bị, một site, một CPU core hay một tổ hợp tag.

InfluxDB lưu dữ liệu và trả kết quả truy vấn; cách định dạng số, chọn múi giờ trên trục thời gian, đặt tên đường và cách nối khoảng trống thường do dashboard/visualization quyết định. Không nên coi định dạng hiển thị là phép biến đổi dữ liệu.

Một quy ước thực tế là giữ dữ liệu đo ở đơn vị chuẩn đã thống nhất trong schema, giữ timestamp theo UTC và đưa nhãn nhận diện đối tượng vào tag. Dashboard sau đó chọn đơn vị trình bày, múi giờ và cách thể hiện dữ liệu thiếu theo mục đích sử dụng.

## 2. Biểu diễn đơn vị đo chính xác

### 2.1. InfluxDB không tự biết đơn vị của field

Field `temp=28.4` chỉ là một giá trị số. InfluxDB không thể tự suy ra nó là 28,4 °C, °F hay K. Tương tự, `value=12` có thể là 12 byte, 12 KiB, 12 watt hoặc 12 phần trăm.

Hãy làm rõ đơn vị qua tên field, schema, tài liệu dữ liệu và cấu hình dashboard:

| Đại lượng | Tên field gợi ý | Đơn vị lưu thống nhất | Lưu ý |
|---|---|---|---|
| Nhiệt độ | `temp_c` | °C | Không trộn Celsius và Fahrenheit trong cùng field |
| Độ ẩm tương đối | `humidity_pct` | % (0–100) | Ghi rõ quy ước 0–100, không trộn với 0–1 |
| Áp suất | `pressure_kpa` | kPa | Nếu nguồn là Pa, đổi trước khi ghi hoặc đặt field riêng |
| Công suất | `power_w` | W | Không trộn W và kW |
| Dung lượng | `memory_bytes` | byte | Dashboard có thể định dạng theo B, KiB, MiB |
| Lưu lượng | `flow_l_min` | L/min | Xác định đây là lưu lượng tức thời hay tổng lượng |
| Bộ đếm | `requests_total` | request | Bộ đếm tích lũy khác với tốc độ request/s |

Tên field có hậu tố đơn vị giúp người viết query và người cấu hình panel nhận ra ý nghĩa của số liệu. Nếu tổ chức dùng quy ước khác, hãy áp dụng thống nhất cho toàn bộ measurement/table và tài liệu schema.

### 2.2. Định dạng đơn vị không tự chuyển đổi số liệu

Trong Grafana, tùy chọn **Standard options → Unit** quyết định cách định dạng giá trị khi hiển thị. Ví dụ, chọn Celsius làm giá trị `28.4` hiển thị cùng ký hiệu °C. Tùy chọn này không biến `28.4` thành Fahrenheit hoặc chuyển dữ liệu trong InfluxDB.

Nếu field đang lưu bằng °C nhưng cần trình bày bằng °F, phải thực hiện phép biến đổi có chủ đích:

\[
F = C \times \frac{9}{5} + 32
\]

Ví dụ trong Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> map(fn: (r) => ({
        r with
        _value: r._value * 9.0 / 5.0 + 32.0,
        _field: "temp_f"
    }))
~~~

Ví dụ trong SQL của InfluxDB 3:

~~~sql
SELECT
    time,
    site,
    device,
    temp_c * 9.0 / 5.0 + 32.0 AS temp_f
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time;
~~~

Tên field kết quả phải thể hiện đơn vị mới. Không đặt nhãn °F cho số vẫn còn là °C.

Với đơn vị có tiền tố, cần hiểu chính xác dữ liệu nguồn. Chọn `bytes` trong Grafana có thể hiển thị 1.500.000 byte thành giá trị rút gọn theo thang phù hợp; chọn `bits/sec` cho một field đang lưu byte/s sẽ làm sai ý nghĩa nếu chưa nhân 8. Định dạng số và chuyển đổi đơn vị là hai thao tác riêng.

### 2.3. Phần trăm cần có một quy ước duy nhất

Hai cách lưu độ ẩm sau không tương đương về cách hiển thị:

- `humidity_pct = 65.0`: giá trị 65 phần trăm, thường đặt trục từ 0 đến 100.
- `humidity_ratio = 0.65`: tỷ lệ từ 0 đến 1, cần định dạng phần trăm có phép nhân 100 hoặc lưu rõ quy ước.

Nếu chọn unit Percentage (0–1) trong dashboard, hãy bảo đảm dữ liệu thực sự nằm trong miền 0–1. Nếu field chứa 65 nhưng dashboard hiểu là 0,65, biểu đồ sẽ hiển thị 6.500%. Cách an toàn là thống nhất ngay từ producer và dùng tên field chỉ rõ quy ước.

### 2.4. Không ghép các đại lượng khác đơn vị vào cùng một trục

Ví dụ, nhiệt độ °C và độ ẩm % có thể cùng thay đổi theo thời gian nhưng không có cùng đơn vị hoặc thang đo. Nếu đặt cả hai lên một trục tung, một đường có thể trông gần như phẳng hoặc biến động lớn giả tạo.

Ưu tiên:

- Tách panel nếu người xem cần so sánh giá trị tuyệt đối.
- Dùng hai trục riêng khi mối quan hệ thời gian thực sự cần được xem cùng nhau; ghi nhãn đơn vị rõ trên mỗi trục.
- Dùng biểu đồ chuẩn hóa (ví dụ index về 100 tại thời điểm bắt đầu) chỉ khi mục tiêu là so sánh xu hướng, và ghi rõ phép chuẩn hóa.
- Không dùng stacked series cho các đại lượng độc lập chỉ để tiết kiệm không gian.

Trong Grafana, field overrides cho phép đặt Unit, Display name, Axis placement và các thuộc tính riêng cho từng field/series. Dùng override khi một panel chứa nhiều trường có ý nghĩa khác nhau.

## 3. Timestamp và múi giờ

### 3.1. InfluxDB lưu timestamp theo UTC

Timestamp của InfluxDB là Unix time với độ phân giải nanosecond. InfluxDB lưu và trả timestamp theo UTC; múi giờ chủ yếu là cách chuyển đổi để hiển thị hoặc xác định ranh giới cửa sổ theo lịch.

Ví dụ, một phép đo lúc 07:00 tại Việt Nam (UTC+07:00) tương ứng `2025-01-01T00:00:00Z`. Đây là cùng một thời điểm, không phải hai sự kiện khác nhau.

Nên giữ timestamp UTC trong dữ liệu và trong logic so sánh. Khi hiển thị, chọn múi giờ của dashboard hoặc người xem. Tránh ghi lại timestamp địa phương như thể nó là UTC vì điều đó làm dịch chuyển thời điểm thực.

### 3.2. Chọn múi giờ dashboard

Trong InfluxDB OSS 2.x, dashboard cho phép chọn Local time hoặc UTC. Trong Grafana, cài đặt dashboard có thể dùng Browser time hoặc một múi giờ IANA cố định, chẳng hạn `Asia/Ho_Chi_Minh`, `Europe/London` hoặc `UTC`.

Cách chọn:

| Tình huống | Múi giờ nên dùng | Lý do |
|---|---|---|
| Dashboard cá nhân | Browser/local time | Người xem đọc theo giờ địa phương |
| NOC nhiều quốc gia | UTC hoặc cố định theo trung tâm vận hành | Mọi người đối chiếu cùng một mốc |
| Nhà máy ở một địa điểm | Múi giờ IANA của nhà máy | Ca làm và sự kiện theo giờ địa phương |
| Báo cáo gửi định kỳ | Múi giờ cố định | Kết quả không thay đổi theo máy người nhận |
| Điều tra incident phân tán | UTC | Dễ đối chiếu log nhiều hệ thống |

Nếu chọn Browser time, hai người ở hai múi giờ có thể nhìn cùng một điểm dữ liệu với nhãn giờ khác nhau. Điều đó bình thường nếu họ đang xem cùng một instant. Với báo cáo vận hành cần tái lập, nên lưu dashboard ở múi giờ cố định.

### 3.3. Chuyển múi giờ không thay đổi instant

Ví dụ:

~~~text
2025-01-01T00:00:00Z
2025-01-01T07:00:00+07:00
~~~

Hai chuỗi trên biểu diễn cùng một thời điểm. Nếu đổi từ UTC sang giờ Việt Nam, không cộng thêm bảy giờ vào dữ liệu rồi ghi lại thành timestamp mới; chỉ định dạng cùng instant theo offset `+07:00`.

InfluxDB 3 SQL hỗ trợ `tz()` để chuyển timestamp sang múi giờ chỉ định. Có thể dùng để tạo cột hiển thị trong kết quả bảng:

~~~sql
SELECT
    time,
    tz(time, 'Asia/Ho_Chi_Minh') AS local_time,
    site,
    temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
ORDER BY time;
~~~

Với biểu đồ time series, thường nên trả cột thời gian gốc và để dashboard định dạng trục theo timezone. Chỉ tạo cột `local_time` khi người dùng cần xem giờ địa phương trong bảng hoặc khi truy vấn cần ranh giới lịch địa phương.

### 3.4. Gom theo ngày địa phương khác với gom mỗi 24 giờ UTC

Một ngày lịch tại địa điểm có múi giờ UTC+07:00 bắt đầu lúc 00:00 địa phương, tương ứng 17:00 UTC của ngày trước. Nếu query gom theo ngày UTC, ranh giới sẽ khác ngày báo cáo của nhà máy.

Với Flux, `option location` đặt múi giờ mặc định cho các ranh giới window. Nó tác động đến cách tính window quanh các thay đổi giờ mùa hè, nhưng không thay đổi các giá trị trong cột `_time`, vốn vẫn là UTC:

~~~flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "telemetry")
    |> range(start: -7d)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(every: 1d, fn: mean)
~~~

Với InfluxDB 3 SQL, `date_bin()` tạo các bin theo khoảng thời gian với mốc origin; `date_bin_wallclock()` phù hợp khi cần cửa sổ theo giờ lịch của múi giờ cụ thể, nhất là quanh ranh giới DST:

~~~sql
SELECT
    date_bin_wallclock(
        INTERVAL '1 day',
        tz(time, 'Asia/Ho_Chi_Minh')
    ) AS local_day,
    site,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '7 days'
GROUP BY 1, site
ORDER BY 1, site;
~~~

Không áp dụng múi giờ địa phương cho mọi dashboard một cách máy móc. Chọn UTC cho đối chiếu hệ thống và múi giờ địa phương cho báo cáo theo ngày làm việc, ca vận hành hoặc lịch dân sự.

### 3.5. Chú ý DST và ranh giới ngày/tuần

Một số múi giờ có daylight saving time (DST), khiến một ngày lịch dài 23 hoặc 25 giờ. Cửa sổ cố định `24h` không luôn tương đương một ngày lịch ở các vùng đó.

Nếu báo cáo theo lịch địa phương, dùng hàm xử lý wall-clock và timezone database thay vì cộng một offset cố định. Với InfluxDB 3 SQL, `date_bin_wallclock()` xử lý các ranh giới lịch và DST theo timezone được chỉ định. Với Flux, dùng `timezone.location()` qua `option location` hoặc tham số `location` của các hàm window.

Việt Nam hiện không áp dụng DST, nhưng dữ liệu từ hệ thống đa quốc gia vẫn có thể cần xử lý các vùng có thay đổi offset. Không giả định mọi ngày đều có đúng 24 giờ khi tính báo cáo toàn cầu.

## 4. Hiểu đúng dữ liệu thiếu

### 4.1. Không có dữ liệu, null và zero là ba trạng thái khác nhau

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Không có row/point | Không có bản ghi tại thời điểm hoặc cửa sổ đó | Thiết bị mất kết nối, agent ngừng gửi |
| `null` | Có hàng hoặc cửa sổ tổng hợp nhưng giá trị field không có | Cửa sổ rỗng sau gap-fill, giá trị không xác định |
| `0` | Có giá trị đo bằng 0 | Công suất thực sự bằng 0 W, số request bằng 0 |

Không biến mọi khoảng trống thành 0. Nếu cảm biến nhiệt độ ngừng gửi, giá trị 0°C có thể khiến người vận hành nghĩ rằng nhiệt độ thực sự giảm mạnh. Ngược lại, với một counter sự kiện theo cửa sổ mà hợp đồng dữ liệu quy định không phát sinh sự kiện đồng nghĩa bằng 0, fill zero có thể hợp lý.

Dashboard nên giữ khả năng phân biệt:

- Không có điểm mới trong thời gian dự kiến.
- Query trả về null do một cửa sổ không có mẫu.
- Producer đã gửi một phép đo có giá trị 0.
- Dữ liệu bị loại do filter, retention hoặc time range.

### 4.2. Dữ liệu thiếu có nhiều nguyên nhân

Khi thấy một đoạn trống trên biểu đồ, kiểm tra lần lượt:

1. Thiết bị/agent có thực sự gửi dữ liệu trong khoảng đó không?
2. Timestamp nguồn có nằm trong time range của dashboard không?
3. Timestamp có bị lệch đơn vị (s/ms/ns) hoặc timezone không?
4. Query có filter sai tag, field hoặc measurement/table không?
5. Aggregation window có tạo hàng rỗng hay bỏ qua cửa sổ rỗng?
6. Retention policy hoặc bucket/database có xóa dữ liệu cũ không?
7. Dashboard có giới hạn số điểm, downsample hoặc refresh chậm không?

Một panel trống không tự chứng minh database không có dữ liệu. Hãy kiểm tra query trực tiếp với time range hẹp, sau đó so sánh kết quả thô với kết quả aggregate.

### 4.3. Chọn chính sách fill theo ý nghĩa của field

| Loại dữ liệu | Cách thể hiện khoảng thiếu | Khi nào có thể fill |
|---|---|---|
| Nhiệt độ/áp suất đo định kỳ | Để gap hoặc null | LOCF chỉ khi giá trị cũ còn có ý nghĩa và có giới hạn stale |
| Trạng thái thiết bị (on/off) | Giữ trạng thái gần nhất kèm thời gian cuối cập nhật | Có thể dùng LOCF trong thời gian tối đa cho phép |
| Số sự kiện trong mỗi bucket | Gap hoặc 0 theo hợp đồng producer | Fill 0 nếu không có row thực sự có nghĩa là không phát sinh |
| Counter tích lũy | Không tự đặt 0 | Giữ giá trị gần nhất nếu cần hiển thị trạng thái, nhưng không che mất khoảng mất mẫu |
| Giá trị suy ra từ hai mẫu | Để null nếu không đủ dữ kiện | Nội suy khi mô hình và khoảng cách mẫu cho phép |

`LOCF` (last observation carried forward) giữ lại giá trị gần nhất. Nó hữu ích cho trạng thái dạng bậc thang, nhưng có thể che giấu việc cảm biến đã ngừng gửi. Nếu dùng, nên đặt giới hạn tuổi dữ liệu (staleness) và hiển thị thời điểm mẫu cuối cùng.

Nội suy tuyến tính tạo ra giá trị ước tính giữa hai điểm đã biết. Không dùng nó cho sự kiện rời rạc, trạng thái boolean, cảnh báo hoặc số đếm nếu không có mô hình nghiệp vụ chứng minh phù hợp.

## 5. Xử lý khoảng trống theo từng thế hệ InfluxDB

### 5.1. InfluxQL: fill cho cửa sổ GROUP BY time()

InfluxQL hỗ trợ `GROUP BY time()` và `fill()` để xác định giá trị cho các khoảng thời gian không có dữ liệu. Ví dụ InfluxDB 1.x/2.x dùng InfluxQL:

~~~sql
SELECT mean("temp_c")
FROM "sensor_readings"
WHERE time >= now() - 6h AND time <= now()
GROUP BY time(5m), "site", "device"
fill(null);
~~~

Các lựa chọn thường gặp:

| `fill()` | Hành vi | Rủi ro/cách dùng |
|---|---|---|
| `fill(null)` | Giữ giá trị null ở bucket rỗng | Phù hợp để biểu diễn gap |
| `fill(0)` | Thay bucket rỗng bằng 0 | Chỉ dùng khi không có mẫu thực sự tương đương zero |
| `fill(previous)` | Dùng giá trị gần nhất trước đó | Có thể che giấu dữ liệu stale |
| `fill(linear)` | Nội suy tuyến tính giữa điểm có dữ liệu | Không phù hợp với mọi loại field |
| `fill(none)` | Bỏ các bucket rỗng | Có thể làm biểu đồ không thể hiện khoảng mất dữ liệu |

`GROUP BY time()` căn các bucket theo ranh giới thời gian chuẩn, độc lập với thời điểm bắt đầu trong `WHERE`. Timestamp đầu ra của bucket là ranh giới cửa sổ, không phải timestamp chính xác của một mẫu gốc. Khi đọc biểu đồ, cần hiểu đây là giá trị tổng hợp theo khoảng.

### 5.2. Flux 2.x: aggregateWindow và fill

Flux có `aggregateWindow()` để downsample theo cửa sổ thời gian:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: true
    )
~~~

`createEmpty: true` yêu cầu Flux phát ra bảng rỗng cho các window không có dữ liệu. Theo semantics của Flux, aggregate functions có thể trả bảng rỗng; selector functions như `last`/`max` loại bỏ bảng rỗng theo thiết kế. Bảng rỗng không đồng nghĩa với một hàng có `_time` và `_value = null`, vì vậy không giả định tùy chọn này tự tạo một điểm null tại mọi ranh giới thời gian.

Hàm `fill()` thay giá trị null trong các hàng đã tồn tại:

~~~flux
data
    |> fill(value: 0.0)
~~~

Hoặc giữ giá trị không null trước đó:

~~~flux
data
    |> fill(usePrevious: true)
~~~

**Giới hạn cần nhớ:** `fill()` không tự sinh thêm timestamp cho một khoảng hoàn toàn không có row. Nó chỉ thay null ở hàng hiện hữu. Vì vậy, `aggregateWindow(createEmpty: true)` và `fill()` giải quyết hai việc liên quan nhưng khác nhau; với selector hoặc yêu cầu nội suy đầy đủ, cần xem xét pipeline và dữ liệu đầu vào riêng.

Đối với dashboard đo nhiệt độ, cách an toàn thường là để null/gap hiển thị rõ. Chỉ dùng `fill(value: 0.0)` nếu 0 là ý nghĩa nghiệp vụ hợp lệ cho khoảng không có event.

### 5.3. InfluxDB 3 SQL: date_bin và date_bin_gapfill

`date_bin()` gom timestamp vào các khoảng đều nhau, nhưng không tự tạo hàng cho khoảng không có dữ liệu:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY _time, site, device
ORDER BY _time;
~~~

Để tạo hàng cho bucket thiếu dữ liệu, dùng `date_bin_gapfill()`:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time <= now()
GROUP BY _time, site, device
ORDER BY _time;
~~~

`date_bin_gapfill()` cần time bounds trong `WHERE`. Bucket rỗng được tạo với timestamp của bucket và giá trị aggregate là null. Có thể giữ null để dashboard hiển thị khoảng trống.

Nếu nghiệp vụ cho phép nội suy:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    interpolate(avg(temp_c)) AS avg_temp_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time <= now()
GROUP BY _time, site, device
ORDER BY _time;
~~~

Nếu cần giữ quan sát gần nhất:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    locf(avg(temp_c)) AS avg_temp_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time <= now()
GROUP BY _time, site, device
ORDER BY _time;
~~~

Cả `interpolate()` và `locf()` cần dùng với `date_bin_gapfill()` và biểu thức aggregate. `locf()` có thể tạo đường liên tục dù sensor đã ngừng gửi; dashboard production nên kết hợp thêm kiểm tra thời điểm cuối cùng có dữ liệu hoặc giới hạn staleness ở lớp truy vấn/ứng dụng.

### 5.4. Khoảng trống trên Grafana không giống fill trong query

Grafana có tùy chọn **Connect null values** cho time series:

- **Never:** không nối qua khoảng null.
- **Always:** nối các điểm ở hai phía khoảng null.
- **Threshold:** chỉ nối nếu khoảng cách không vượt ngưỡng cấu hình.

Tùy chọn này điều khiển cách vẽ đường, không tạo ra dữ liệu mới trong InfluxDB và không biến null thành zero. Nếu chọn Always, đường nối qua một khoảng mất telemetry dài có thể tạo ấn tượng rằng cảm biến vẫn gửi liên tục.

Với metric đo thực tế, nên bắt đầu bằng Never để giữ gap. Chỉ chọn Threshold khi chu kỳ lấy mẫu và độ trễ ingest đã được hiểu rõ. Với trạng thái giữ nguyên cho đến khi có sự kiện mới, có thể dùng LOCF trong truy vấn nhưng cần thể hiện trạng thái stale sau thời gian cho phép.

## 6. Hiển thị nhiều chuỗi trên cùng dashboard

### 6.1. Một series được phân biệt bởi tag set và measurement/table

Trong InfluxDB 1.x/2.x, một time series được nhận diện bởi measurement và tag set. Trong InfluxDB 3, table và tag set kết hợp với timestamp xác định các row. Tag như `site`, `device`, `host`, `region` thường mô tả đối tượng hoặc bối cảnh của phép đo.

Ví dụ các point:

~~~text
sensor_readings,site=plant-a,device=s07 temp_c=28.4 1735689600000000000
sensor_readings,site=plant-a,device=s08 temp_c=27.9 1735689600000000000
sensor_readings,site=plant-b,device=s12 temp_c=29.1 1735689600000000000
~~~

Nếu query chỉ lọc `_field = temp_c` mà không giữ hoặc group theo `site` và `device`, dashboard có thể nhận nhiều table/series hoặc một kết quả đã gộp, tùy pipeline. Muốn mỗi thiết bị là một đường riêng, cần giữ các tag định danh trong kết quả.

Không đưa những giá trị biến thiên theo từng event (ví dụ request ID ngẫu nhiên) vào legend nếu người xem không cần chúng. Một truy vấn trả hàng nghìn series sẽ khó đọc dù database vẫn truy vấn được.

### 6.2. InfluxQL: GROUP BY tag để tạo nhiều series

Trong InfluxQL, `GROUP BY` có thể nhóm theo một hoặc nhiều tag. Ví dụ:

~~~sql
SELECT mean("temp_c")
FROM "sensor_readings"
WHERE time >= now() - 6h
GROUP BY time(5m), "site", "device"
fill(null);
~~~

Mỗi tổ hợp `site` và `device` trở thành một nhóm kết quả. Dashboard có thể dùng tag values làm nhãn legend, chẳng hạn:

- `plant-a / s07`
- `plant-a / s08`
- `plant-b / s12`

InfluxQL không hỗ trợ `GROUP BY` field. Nếu muốn so sánh theo một dimension, dimension đó phải được thiết kế như tag phù hợp trong schema.

### 6.3. Flux: group key quyết định cách chia bảng

Flux tổ chức kết quả thành các bảng; group key cho biết những cột nào có cùng giá trị trong một bảng. Sau `filter()`, tag như `site` và `device` thường nằm trong group key và tạo các bảng riêng.

Ví dụ giữ một bảng cho mỗi site/device:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(every: 5m, fn: mean)
    |> group(columns: ["site", "device"])
    |> sort(columns: ["_time"])
~~~

`group()` thay đổi group key và có thể làm thay đổi số bảng đầu ra. Hàm này không đảm bảo thứ tự hàng; nếu pipeline cần thứ tự thời gian sau khi regroup, gọi `sort()`.

Không dùng `group()` không tham số một cách vô tình: `group()` với danh sách cột rỗng gộp dữ liệu thành một bảng, có thể trộn nhiều thiết bị vào cùng luồng. Chỉ gộp khi mục tiêu là tổng hợp các thiết bị thành một giá trị chung.

### 6.4. Flux pivot khi muốn nhiều field thành nhiều cột

Mặc định dữ liệu field trong Flux thường ở dạng long: mỗi field có `_field` và `_value`. Nếu cần vẽ nhiệt độ và độ ẩm thành hai field riêng trên cùng panel, có thể dùng `pivot()`:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        (r._field == "temp_c" or r._field == "humidity_pct")
    )
    |> aggregateWindow(every: 5m, fn: mean)
    |> pivot(
        rowKey: ["_time", "site", "device"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> group(columns: ["site", "device"])
    |> sort(columns: ["_time"])
~~~

Kết quả có các cột `temp_c` và `humidity_pct`. Đây là hai field có đơn vị khác nhau, vì vậy khi vẽ hãy đặt Unit/Axis riêng hoặc tách panel. `pivot()` chỉ thay đổi hình dạng bảng kết quả, không tự chuyển đổi đơn vị.

`pivot()` cần row key xác định một hàng logic. Nếu nhiều giá trị cùng rơi vào một tổ hợp row key và column key, một giá trị có thể ghi đè giá trị khác trong kết quả pivot. Hãy aggregate hoặc làm rõ identity trước khi pivot.

### 6.5. InfluxDB 3 SQL: GROUP BY tag và date_bin

SQL của InfluxDB 3 có thể nhóm theo tag columns và time bins:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY _time, site, device
ORDER BY _time, site, device;
~~~

Mỗi tổ hợp tag tạo một chuỗi kết quả riêng. Nếu chỉ cần xu hướng chung toàn nhà máy, bỏ `device` và `site` khỏi nhóm, nhưng phải hiểu rằng kết quả khi đó là giá trị tổng hợp giữa các thiết bị, không phải một series thiết bị.

Ví dụ tính trung bình theo site:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS _time,
    site,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY _time, site
ORDER BY _time, site;
~~~

Không chọn `device` trong query nếu đã chủ ý tổng hợp theo site; ngược lại, không bỏ tag device khi cần xác định thiết bị nào bất thường.

## 7. Đặt tên và định dạng nhiều series dễ đọc

### 7.1. Legend nên trả lời “đường này là của ai?”

Tên legend nên chứa đúng các dimension người xem cần phân biệt. Ví dụ:

| Tên khó hiểu | Tên dễ hiểu |
|---|---|
| `mean` | `plant-a / s07` |
| `temp_c {device=s07}` | `Nhiệt độ · Plant A · S07` |
| `value 1`, `value 2` | `Plant A / S07`, `Plant A / S08` |
| `sensor_readings` | `Nhiệt độ trung bình · Plant A` |

Trong Grafana, dùng Display name/field overrides hoặc alias theo label có sẵn của data frame. Đừng tạo tag mới chỉ để làm legend đẹp; hãy dùng dimension đã có ý nghĩa nghiệp vụ.

### 7.2. Giới hạn số series hiển thị

Một panel có hàng trăm đường thường không giúp người vận hành tìm nguyên nhân. Hãy:

- Cho phép lọc theo `site`, `device`, `host` bằng dashboard variables.
- Mặc định chỉ hiển thị một site hoặc nhóm thiết bị quan trọng.
- Dùng bảng để so sánh snapshot của nhiều thiết bị thay vì vẽ mọi đường cùng lúc.
- Dùng heatmap hoặc trạng thái theo hàng nếu mục tiêu là so sánh nhiều đối tượng.
- Tạo panel tổng hợp theo site/region và drill-down sang panel chi tiết.
- Giữ legend có tên dễ hiểu, có thể sort theo giá trị hoặc tên khi visualization hỗ trợ.

### 7.3. Không so sánh các chuỗi có đơn vị khác nhau như thể chúng đồng nhất

Nếu một panel có `temp_c`, `humidity_pct` và `power_w`, đặt Unit riêng cho từng field. Nếu chênh lệch scale lớn, tách panel hoặc dùng axis riêng với nhãn rõ ràng. Tooltip cần thể hiện đúng tên field và đơn vị để người xem không đọc nhầm.

Nếu chuẩn hóa về phần trăm thay đổi hoặc index, hãy đặt tên như `temp_index_100` và mô tả baseline. Không để một giá trị đã chuẩn hóa mang nhãn °C hoặc W.

## 8. Ví dụ tổng hợp: dashboard giám sát cảm biến nhiều site

### 8.1. Schema đầu vào

Giả sử các field được lưu thống nhất:

| Thành phần | Kiểu/ý nghĩa |
|---|---|
| `site` | Tag: nhà máy hoặc khu vực |
| `device` | Tag: mã cảm biến ổn định |
| `temp_c` | Field: nhiệt độ °C |
| `humidity_pct` | Field: độ ẩm 0–100% |
| `power_w` | Field: công suất W |
| `time` | Timestamp UTC của phép đo |

Dashboard có ba panel:

1. Nhiệt độ theo thiết bị: unit °C, nhiều series theo `site/device`.
2. Độ ẩm theo thiết bị: unit %, giới hạn trục phù hợp 0–100.
3. Công suất theo site: unit W hoặc kW, tổng hợp theo site.

Không ghép ba đại lượng vào cùng một trục tung. Dùng chung time range và timezone dashboard để đối chiếu thời điểm.

### 8.2. Query Flux cho nhiệt độ theo thiết bị

~~~flux
from(bucket: "telemetry")
    |> range(start: -12h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: true)
    |> group(columns: ["site", "device"])
    |> sort(columns: ["_time"])
~~~

Cấu hình hiển thị:

- Unit: Celsius.
- Display name: `site / device`.
- Connect null values: Never.
- Legend: hiển thị site và device.
- Dashboard timezone: `Asia/Ho_Chi_Minh` cho nhóm vận hành tại Việt Nam hoặc UTC cho nhóm vận hành toàn cầu.

### 8.3. Query SQL cho InfluxDB 3

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '12 hours'
    AND time <= now()
GROUP BY _time, site, device
ORDER BY _time, site, device;
~~~

Để giữ gap, không áp dụng `interpolate()` hoặc `locf()` khi chưa có yêu cầu nghiệp vụ. Panel có thể hiển thị null như khoảng trống.

### 8.4. Query InfluxQL cho InfluxDB 1.x/2.x

~~~sql
SELECT mean("temp_c")
FROM "sensor_readings"
WHERE time >= now() - 12h AND time <= now()
GROUP BY time(5m), "site", "device"
fill(null);
~~~

Đối với InfluxQL, tên tag trong `GROUP BY` phải tương ứng tag key thực tế. Nếu `device` đang là field, InfluxQL không thể dùng nó để tạo series group như một tag.

## 9. Chẩn đoán biểu đồ hiển thị sai

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Giá trị đúng nhưng ký hiệu đơn vị sai | Unit panel/override không đúng | Kiểm tra Standard options → Unit |
| Giá trị lớn gấp 100 lần | Dữ liệu % 0–100 nhưng dashboard hiểu 0–1 | Kiểm tra quy ước field và unit |
| Timestamp lệch 7 giờ | Browser time/UTC hoặc offset dữ liệu bị xử lý hai lần | So sánh timestamp UTC gốc và timezone dashboard |
| Báo cáo ngày lệch ngày | Gom theo UTC thay vì ngày lịch địa phương | Kiểm tra `location`, `date_bin_wallclock` hoặc timezone |
| Đường biểu đồ nối qua outage | Connect null values đang Always | Chuyển Never hoặc đặt Threshold |
| Khoảng trống biến thành 0 | Query `fill(0)` hoặc fill mặc định ở dashboard | Kiểm tra pipeline và hợp đồng dữ liệu |
| Nhiều thiết bị dính thành một đường | Group key/tag bị loại hoặc query tổng hợp quá rộng | Giữ `site`, `device` trong group/result |
| Quá nhiều legend | Query trả nhiều tổ hợp tag | Thêm filter/variable, tổng hợp hoặc drill-down |
| Hai đường cùng màu/khó phân biệt | Nhiều series và palette không đủ rõ | Giảm số series hoặc dùng bảng/heatmap |
| Có timestamp nhưng không có giá trị | Bucket rỗng được gap-fill thành null | Phân biệt null với zero và kiểm tra nguồn |
| Biểu đồ thiếu điểm đầu/cuối | Range/window alignment hoặc time bounds | Kiểm tra WHERE, `aggregateWindow` và bucket boundaries |
| Đường nhiệt độ phẳng sau khi sensor ngừng gửi | LOCF/previous fill không giới hạn | Kiểm tra thời điểm cuối cùng có dữ liệu và stale threshold |

## 10. Checklist trước khi chia sẻ dashboard

### Đơn vị và thang đo

- [ ] Mỗi field có đơn vị được thống nhất và có thể nhận biết.
- [ ] Đơn vị trên panel khớp đơn vị thực tế của dữ liệu.
- [ ] Nếu có đổi đơn vị, query thực hiện phép chuyển đổi rõ ràng.
- [ ] Phần trăm thống nhất 0–1 hoặc 0–100.
- [ ] Các đại lượng khác đơn vị không dùng chung một trục không phù hợp.

### Timestamp và múi giờ

- [ ] Timestamp gốc được lưu/hiểu theo UTC.
- [ ] Dashboard dùng timezone phù hợp với người xem và mục đích báo cáo.
- [ ] Báo cáo theo ngày địa phương dùng ranh giới lịch đúng timezone.
- [ ] Dữ liệu đa quốc gia có xử lý DST khi cần.
- [ ] Không cộng offset vào timestamp rồi lại áp timezone ở dashboard lần thứ hai.

### Dữ liệu thiếu

- [ ] Người xem phân biệt được null, no row và zero.
- [ ] `fill(0)` chỉ dùng khi nghiệp vụ xác nhận zero là giá trị đúng.
- [ ] LOCF có giới hạn staleness nếu dùng cho sensor/state.
- [ ] Nội suy chỉ dùng cho dữ liệu có mô hình phù hợp.
- [ ] Connect null values không che giấu outage.

### Nhiều chuỗi

- [ ] Query giữ các tag cần thiết để nhận diện series.
- [ ] Legend mô tả được site/device/host.
- [ ] Số series hiển thị vừa đủ để đọc.
- [ ] Các field có đơn vị khác nhau được định dạng riêng.
- [ ] Pivot/group không vô tình gộp các thiết bị độc lập.

## 11. Bài tập và lời giải

### Bài 1 — Unit trong dashboard có chuyển đổi dữ liệu không?

Field `temp_c` lưu số 28.4. Chọn Fahrenheit trong Unit option có tự biến 28.4°C thành 83.12°F không?

**Đáp án:** Không. Unit option định dạng giá trị và ký hiệu. Muốn đổi sang Fahrenheit, query hoặc lớp xử lý phải thực hiện `C * 9 / 5 + 32` và đặt tên field kết quả phù hợp.

### Bài 2 — Timestamp UTC và giờ địa phương

Một điểm có timestamp `2025-01-01T00:00:00Z`. Dashboard Việt Nam hiển thị 07:00. Có phải dữ liệu bị dịch chuyển không?

**Đáp án:** Không. Đó là cùng một instant được hiển thị ở UTC+07:00. Không ghi lại timestamp đã cộng bảy giờ.

### Bài 3 — Không có row có nghĩa là zero?

Một cảm biến ngừng gửi trong 15 phút. Query không trả row cho khoảng này. Có nên dùng `fill(0)`?

**Đáp án:** Không nếu field là nhiệt độ, áp suất hoặc trạng thái đo. Không có row có thể biểu thị outage; zero là một phép đo thực tế khác. Giữ gap hoặc dùng trạng thái stale riêng.

### Bài 4 — Flux fill có tạo timestamp mới không?

Pipeline Flux có `fill(value: 0.0)` nhưng một cửa sổ hoàn toàn không có row. `fill()` có tự tạo timestamp cho cửa sổ đó không?

**Đáp án:** Không. `fill()` thay null ở hàng đã có. Tạo empty windows bằng `aggregateWindow(createEmpty: true)` với semantics phù hợp, hoặc dùng phương pháp gap-fill khác.

### Bài 5 — SQL 3 gap-fill

Query SQL cần tạo bucket 5 phút cho khoảng không có dữ liệu. Dùng hàm nào?

**Đáp án:** `date_bin_gapfill(INTERVAL '5 minutes', time)` và cung cấp time bounds trong WHERE. Giá trị aggregate của bucket rỗng mặc định là null.

### Bài 6 — Khi nào dùng LOCF?

Một field biểu diễn trạng thái cửa van `open/closed` chỉ gửi khi trạng thái thay đổi. Có thể giữ trạng thái gần nhất trên dashboard không?

**Đáp án:** Có thể dùng LOCF nếu trạng thái có hiệu lực cho tới lần cập nhật kế tiếp. Tuy nhiên phải giới hạn thời gian stale hoặc hiển thị timestamp cập nhật cuối để không che giấu thiết bị mất liên lạc.

### Bài 7 — Vì sao cần tag device?

Một panel cần một đường riêng cho từng cảm biến. `device` hiện đang là field. Có thể `GROUP BY device` bằng InfluxQL không?

**Đáp án:** Không. InfluxQL GROUP BY chỉ nhóm theo tag và time interval. Nếu device là dimension nhận diện series, schema cần lưu nó dưới dạng tag phù hợp.

### Bài 8 — Flux group()

Sau khi query nhiều thiết bị, pipeline gọi `group()` không tham số. Vì sao các thiết bị có thể bị gộp vào một bảng?

**Đáp án:** `group()` với columns rỗng ungroup toàn bộ dữ liệu và gộp thành một bảng. Muốn giữ từng thiết bị, group theo `site` và `device` hoặc giữ group key thích hợp.

### Bài 9 — Pivot nhiệt độ và độ ẩm

Có nên pivot `temp_c` và `humidity_pct` vào cùng bảng không?

**Đáp án:** Có thể pivot để có hai cột cùng timestamp, nhưng hai field khác đơn vị. Dashboard cần Unit/Axis riêng hoặc tách panel; pivot không tự chuyển đổi đơn vị.

### Bài 10 — Một panel có hàng trăm thiết bị

Nhiều đường làm legend khó đọc. Nên giải quyết bằng cách nào?

**Đáp án:** Thêm filter/variable theo site hoặc device, hiển thị mặc định nhóm quan trọng, dùng panel tổng hợp và drill-down. Không tạo một tag ngẫu nhiên mới chỉ để đổi tên đường.

### Câu hỏi tự kiểm tra

1. **InfluxDB lưu timestamp theo múi giờ nào?** UTC.
2. **Dashboard timezone có thay đổi timestamp đã lưu không?** Không, chỉ thay đổi cách hiển thị.
3. **Unit trong Grafana làm gì?** Định dạng giá trị và đơn vị hiển thị.
4. **Muốn đổi °C sang °F phải làm gì?** Thực hiện phép biến đổi số liệu trong query/lớp xử lý.
5. **Null khác zero thế nào?** Null biểu thị không có giá trị; zero là giá trị số bằng 0.
6. **Không có row có nhất thiết là null không?** Không; query có thể không tạo row nào cho khoảng đó.
7. **LOCF là gì?** Last observation carried forward, giữ giá trị không null gần nhất.
8. **LOCF có thể che giấu điều gì?** Dữ liệu stale hoặc thiết bị ngừng gửi.
9. **Flux fill() có tự sinh empty window không?** Không; nó thay null ở hàng đã tồn tại.
10. **aggregateWindow(createEmpty: true) có tác dụng gì?** Yêu cầu tạo bảng rỗng cho window không có dữ liệu; aggregate và selector có semantics khác nhau.
11. **SQL 3 dùng hàm nào để tạo hàng cho bucket thiếu?** date_bin_gapfill().
12. **interpolate() khác locf() thế nào?** Nội suy giữa các giá trị so với giữ giá trị quan sát cuối.
13. **Grafana Connect null values có ghi dữ liệu vào InfluxDB không?** Không; nó chỉ điều khiển cách vẽ đường.
14. **InfluxQL GROUP BY có thể nhóm field không?** Không, chỉ nhóm tag và time interval.
15. **Flux group key quyết định điều gì?** Cách các row được phân thành các bảng đầu ra.
16. **pivot() làm gì?** Chuyển giá trị dọc theo column thành các cột ngang theo row/column key.
17. **Một series nên có nhãn nào?** Các dimension ổn định và có ý nghĩa như site/device/host.
18. **Vì sao không hiển thị mọi series cùng lúc?** Quá nhiều đường và legend làm giảm khả năng đọc/điều tra.
19. **Khi nào dùng date_bin_wallclock()?** Khi cần gom theo ranh giới giờ lịch của một timezone, đặc biệt quanh DST.
20. **Khi nào nên dùng UTC trên dashboard?** Khi đối chiếu hệ thống phân tán hoặc sự kiện nhiều múi giờ.

## 12. Tài liệu tham khảo chính thức

- [InfluxDB 2.x — Control an InfluxDB dashboard](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/control-dashboard/).
- [InfluxDB 3 Core — Time and time zones](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/).
- [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/).
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 Core — Fill gaps in data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/).
- [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/).
- [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
- [Flux — fill()](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/).
- [InfluxDB 2.x — Fill null values in data](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/).
- [Flux — group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/).
- [Flux — pivot()](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/).
- [Flux — Options and location](https://docs.influxdata.com/flux/v0/spec/options/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Modify dashboard settings and timezone](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/).
- [Grafana — Time series visualization and connect null values](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).

**Ghi nhớ:** đơn vị phải khớp giá trị thực, timestamp nên giữ UTC, còn dashboard chọn múi giờ hiển thị theo người xem hoặc lịch vận hành. Không đồng nhất no row, null và zero; fill, gap-fill và cách nối null trên biểu đồ là các thao tác khác nhau. Muốn nhiều series dễ đọc, giữ các tag nhận diện cần thiết trong kết quả, đặt legend rõ nghĩa, giới hạn số đường và định dạng riêng từng field có đơn vị khác nhau.
