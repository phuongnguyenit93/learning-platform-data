# Chọn bước tổng hợp theo độ rộng biểu đồ và chu kỳ lấy mẫu

> **Chương:** Dashboard và cảnh báo. **Phạm vi:** Chọn khoảng thời gian cho mỗi điểm hiển thị (aggregation window/downsampling step) dựa trên time range, chiều rộng vùng vẽ và chu kỳ lấy mẫu thực tế. Bài dùng InfluxDB OSS 2.x với Flux, đồng thời đối chiếu cú pháp InfluxQL và InfluxDB 3 SQL để tránh dùng nhầm biến theo sản phẩm. Trọng tâm là độ phân giải biểu đồ và ý nghĩa thống kê của phép tổng hợp; không đi sâu vào dựng dashboard hoàn chỉnh hoặc cấu hình notification endpoint.

## 1. Vì sao phải chọn bước tổng hợp?

Một cảm biến có thể gửi dữ liệu mỗi 5 giây, tương đương 17.280 điểm/ngày cho mỗi series. Khi hiển thị 30 ngày trên một panel rộng 1.200 pixel, vẽ toàn bộ hơn nửa triệu điểm của mỗi series không giúp người xem phân biệt thêm chi tiết ở độ phân giải màn hình đó. Query và truyền quá nhiều điểm làm tăng tải InfluxDB, thời gian phản hồi, bộ nhớ của dashboard và độ khó đọc của biểu đồ.

Downsampling theo thời gian gom nhiều điểm nguồn vào một cửa sổ (window), rồi tính một giá trị đại diện cho cửa sổ đó. Ví dụ `mean` tạo trung bình, `max` giữ đỉnh, `last` lấy giá trị cuối. Kết quả thường có ít điểm hơn, phù hợp độ rộng biểu đồ.

Điều quan trọng là chọn window đủ rộng để không trả quá nhiều điểm, nhưng không rộng đến mức xóa mất tín hiệu cần quan sát. Cùng một measurement có thể cần bước tổng hợp khác nhau khi người dùng xem 15 phút, 24 giờ hoặc 30 ngày.

### Phân biệt bốn khoảng thời gian

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Sampling interval | Khoảng cách giữa hai lần nguồn phát mẫu | Sensor gửi mỗi 10 giây |
| Aggregation window | Khoảng thời gian gom các mẫu thành một kết quả | Trung bình mỗi 90 giây |
| Dashboard refresh interval | Tần suất dashboard chạy lại query | Làm mới mỗi 30 giây |
| Retention period | Thời gian dữ liệu được giữ trong bucket | Giữ raw data 30 ngày |

Bốn giá trị này phục vụ mục đích khác nhau. Refresh mỗi 10 giây không khiến sensor có thêm mẫu mới nếu nó chỉ gửi mỗi phút. Retention 30 ngày cũng không có nghĩa biểu đồ 30 ngày phải trả raw points.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Tính khoảng tổng hợp từ time range và chiều rộng vùng vẽ.
- Đưa sampling interval vào quyết định để tránh tạo nhiều window rỗng.
- Chọn `mean`, `max`, `min`, `last`, `count`, `sum` theo ý nghĩa metric.
- Dùng `v.windowPeriod` trong dashboard InfluxDB 2.x.
- Dùng đúng interval macro của Grafana cho Flux, InfluxQL và SQL.
- Hiểu cách `aggregateWindow()` xử lý group key, timestamp và cửa sổ rỗng.
- Phân biệt độ phân giải hiển thị với chu kỳ đánh giá cảnh báo.
- Nhận biết khi nào cần pre-aggregate dữ liệu thay vì tính lại ở mỗi lần mở dashboard.

## 2. Công thức chọn bước tổng hợp từ độ rộng biểu đồ

### 2.1. Xác định các đầu vào

Gọi:

- `T`: khoảng thời gian đang xem, tính bằng giây (`stop - start`).
- `W`: chiều rộng thực tế của vùng vẽ trong panel, tính bằng pixel.
- `r`: số điểm mục tiêu trên mỗi pixel. Với đường xu hướng thông thường, bắt đầu từ `r = 1`; nếu cần nhiều chi tiết hơn, có thể thử `r = 1.5` hoặc `2`.
- `S`: chu kỳ lấy mẫu điển hình của nguồn dữ liệu, tính bằng giây.
- `E`: bước tổng hợp cần chọn.

Số điểm mục tiêu cho mỗi series:

\[
N_{\text{target}} = W \times r
\]

Bước tối thiểu theo độ phân giải màn hình:

\[
E_{\text{pixel}} = \frac{T}{N_{\text{target}}}
                 = \frac{T}{W \times r}
\]

Nếu cần tổng hợp, không nên chọn window nhỏ hơn chu kỳ lấy mẫu điển hình. Bước khởi đầu:

\[
E_{\text{candidate}} = \max(E_{\text{pixel}}, S)
\]

Sau đó làm tròn **lên** một khoảng dễ đọc, chẳng hạn 10 giây, 30 giây, 1 phút, 5 phút hoặc 1 giờ. Làm tròn xuống có thể khiến số điểm vượt ngân sách hiển thị.

Đây là quy tắc thiết kế thực dụng, không phải giới hạn cứng của InfluxDB. Nếu dữ liệu lấy mẫu không đều, dùng median của khoảng cách giữa các mẫu gần đây làm `S` ban đầu; đồng thời kiểm tra tỷ lệ mất mẫu và phân bố thời gian thực tế.

### 2.2. Khi nào không cần tổng hợp?

Nếu:

\[
E_{\text{pixel}} < S
\]

thì số raw point ước tính trong time range đã không vượt quá số điểm mục tiêu:

\[
N_{\text{raw}} \approx \frac{T}{S} < W \times r
\]

Trong trường hợp này, đọc raw points thường giữ được chi tiết tốt hơn. Không cần tạo window 1 giây cho sensor chỉ gửi mỗi 10 giây; phần lớn window sẽ rỗng hoặc chứa tối đa một mẫu.

Nếu muốn làm mượt tín hiệu, có thể chủ động chọn window lớn hơn `S`, nhưng đó là quyết định phân tích dữ liệu, không phải yêu cầu của pixel budget.

### 2.3. Làm tròn lên theo khoảng dễ đọc

Một tập khoảng thường dùng:

| Độ lớn | Các bước gợi ý |
|---|---|
| Giây | 1s, 2s, 5s, 10s, 15s, 30s |
| Phút | 1m, 2m, 5m, 10m, 15m, 30m |
| Giờ | 1h, 2h, 3h, 6h, 12h |
| Ngày | 1d, 2d, 7d |
| Lịch | 1w, 1mo, 1y |

Không bắt buộc dùng đúng tập này. Hãy chọn bước tương thích với cadence nguồn, cách người dùng đọc biểu đồ và ranh giới nghiệp vụ. Khoảng 90 giây hoặc 20 phút cũng hợp lệ nếu nó giải quyết đúng ngân sách điểm.

### 2.4. Ví dụ tính toán

Giả sử panel có vùng vẽ rộng 1.200 pixel, hiển thị một series cảm biến gửi mẫu mỗi 10 giây, và dùng `r = 1`.

| Time range | `T` (giây) | `E_pixel = T/1200` | So với `S = 10s` | Bước nên thử |
|---|---:|---:|---|---|
| 15 phút | 900 | 0,75s | Nhỏ hơn sampling interval | Raw points |
| 24 giờ | 86.400 | 72s | Lớn hơn sampling interval | 90s |
| 7 ngày | 604.800 | 504s = 8,4m | Lớn hơn sampling interval | 10m |
| 30 ngày | 2.592.000 | 2.160s = 36m | Lớn hơn sampling interval | 1h |

Với 24 giờ và bước 90 giây:

\[
\frac{86.400}{90} = 960
\]

Biểu đồ nhận khoảng 960 điểm mỗi series, nhỏ hơn 1.200 pixel. Nếu chọn 1 phút thì có khoảng 1.440 điểm, hơi vượt ngân sách một điểm/pixel; nếu chọn 2 phút thì chỉ còn 720 điểm và đường xu hướng mượt hơn nhưng mất bớt chi tiết.

### 2.5. Tính theo số series, không chỉ một đường

Pixel budget thường áp dụng cho từng series hiển thị. Tổng số giá trị trả về xấp xỉ:

\[
N_{\text{total}} \approx
N_{\text{series}} \times N_{\text{windows per series}}
\]

Ví dụ 40 host, mỗi host 960 điểm, sẽ tạo khoảng 38.400 giá trị trước khi dashboard xử lý. Nếu panel vẽ hàng trăm hoặc hàng nghìn series, cần lọc tag, giảm số series, tăng window hoặc chia panel theo nhóm. Tăng window không thay thế được việc kiểm soát cardinality và số series.

## 3. Sampling interval quyết định mức chi tiết có thể quan sát

### 3.1. Chu kỳ lấy mẫu cố định

Với nguồn gửi đều mỗi 10 giây:

- Window 2 giây không tạo thêm thông tin; đa số window không có mẫu.
- Window 10 giây thường có khoảng một mẫu mỗi window.
- Window 1 phút gom khoảng sáu mẫu.
- Window 5 phút gom khoảng ba mươi mẫu.

Nếu mục tiêu là xu hướng ổn định, 1–5 phút có thể phù hợp. Nếu cần phát hiện spike ngắn, window dài và `mean` có thể làm spike biến mất; cân nhắc `max` hoặc giữ raw data ở panel chi tiết.

### 3.2. Chu kỳ lấy mẫu không đều

Một số hệ thống gửi dữ liệu theo sự kiện, có jitter hoặc mất kết nối. Không nên suy ra `S` từ một cấu hình lý thuyết nếu dữ liệu thực tế khác đáng kể.

Hãy kiểm tra:

1. Khoảng cách giữa các `_time` liên tiếp của cùng một series.
2. Median và percentile cao của khoảng cách mẫu.
3. Số khoảng bị thiếu hoặc thời gian mất kết nối.
4. Sự khác biệt giữa các loại sensor/host.

Nếu một sensor gửi mỗi 5 giây và sensor khác gửi mỗi phút, không nên ép cả hai vào cùng một cadence chỉ vì chúng nằm trong một measurement. Có thể giữ cùng một dashboard nhưng đặt query hoặc panel theo nhóm cadence.

### 3.3. Cẩn thận với mean trên dữ liệu không đều

`mean` trong `aggregateWindow()` là trung bình các mẫu có trong window, mỗi mẫu đóng góp như nhau. Nếu sensor gửi dày hơn trong lúc giá trị cao và thưa hơn trong lúc giá trị thấp, trung bình mẫu có thể không bằng trung bình theo thời gian.

Với dữ liệu không đều:

- Kiểm tra phân bố sampling interval trước khi diễn giải `mean`.
- Dùng resampling/interpolation có chủ đích nếu nghiệp vụ yêu cầu trung bình theo thời gian.
- Hiển thị khoảng trống khi mất dữ liệu; không tự điền 0 nếu 0 không phải giá trị đo thực.
- Dùng `count` để biết một window có bao nhiêu mẫu, nếu độ đầy đủ dữ liệu quan trọng.

## 4. Chọn hàm tổng hợp theo ý nghĩa metric

Chọn window đúng nhưng hàm tổng hợp sai vẫn làm biểu đồ gây hiểu nhầm.

| Loại dữ liệu | Hàm thường phù hợp | Cần lưu ý |
|---|---|---|
| Gauge liên tục: nhiệt độ, CPU utilization, độ ẩm | `mean` | Làm mượt xu hướng; có thể che spike ngắn |
| Gauge cần giữ ngưỡng cực đại | `max` | Giữ đỉnh trong window, không cho biết đỉnh kéo dài bao lâu |
| Gauge cần biên dưới | `min` | Giữ giá trị thấp nhất |
| Trạng thái hiện tại hoặc giá trị mới nhất | `last` | Hiển thị mẫu cuối, không phải trung bình |
| Số sự kiện phát sinh trong window | `count` | Đếm số record có mặt |
| Lượng tăng theo từng mẫu, ví dụ số giao dịch mỗi batch | `sum` | Chỉ cộng khi mỗi record là một lượng gia tăng độc lập |
| Counter tích lũy: bytes_total, requests_total | `last` để xem tổng tích lũy; tính delta/rate trước khi tổng hợp | Không cộng các giá trị counter tích lũy |
| Phân bố có đuôi dài, latency | `quantile` như p95/p99 | Cần đủ mẫu; mean có thể che tail latency |

### 4.1. Gauge: mean và max có thể kể hai câu chuyện khác nhau

Giả sử CPU utilization trong một phút có 6 mẫu:

```text
20, 22, 21, 95, 23, 20
```

- `mean` khoảng 33,5%: mô tả mức trung bình trong phút.
- `max` bằng 95%: giữ lại spike cao nhất.

Nếu dashboard chỉ dùng mean, người vận hành có thể bỏ lỡ một đợt quá tải ngắn. Với metric quan trọng, có thể tạo hai series/panel (mean và max) hoặc chọn max cho màn hình giám sát đỉnh.

### 4.2. Counter: không lấy mean/sum trực tiếp trên số tích lũy

Counter `requests_total` tăng từ 1000 lên 1600. Cộng các giá trị 1000 và 1600 không có ý nghĩa là số request trong khoảng; trung bình hai giá trị cũng không phải tốc độ.

Muốn hiển thị tốc độ, tính rate giữa các mẫu rồi tổng hợp rate theo window. Flux `derivative(unit: 1s)` tính tốc độ thay đổi trên mỗi giây giữa hai record liên tiếp và giả định các record đã được sắp theo `_time`. Nếu counter có thể reset hoặc wrap, dùng `increase()` trước để chuẩn hóa chuỗi thành tổng các chênh lệch không âm; sau đó mới tính rate nếu cần. `increase()` xử lý reset bằng giả định mức tăng thực ít nhất bằng chênh lệch không âm quan sát được, vì vậy có thể mất một phần độ chính xác quanh thời điểm reset tùy cadence scrape. Không cộng raw counter values bằng `sum`.

### 4.3. Event: count khác sum

Nếu mỗi record là một lần đăng nhập, `count` trả số lần đăng nhập trong window. Nếu mỗi record chứa field `bytes_sent_delta` là số byte tăng thêm trong batch, `sum` có thể trả tổng byte trong window. Hai phép tổng hợp có ý nghĩa khác nhau dù cùng trả một con số.

### 4.4. Percentile cho latency

Latency thường có phân bố lệch: phần lớn request nhanh nhưng một nhóm nhỏ rất chậm. Mean có thể che tail latency. Với Flux, `aggregateWindow()` hỗ trợ hàm tùy biến có tham số, ví dụ p95:

```flux
|> aggregateWindow(
    every: v.windowPeriod,
    column: "_value",
    fn: (column, tables=<-) =>
        tables |> quantile(q: 0.95, column: column),
    createEmpty: false
)
```

Không so sánh p95 của các window có số mẫu quá ít như thể chúng có độ tin cậy tương đương. Khi window nhỏ, hãy hiển thị thêm `count` hoặc tăng window để đủ mẫu.

## 5. Dùng aggregateWindow() trong dashboard InfluxDB 2.x

### 5.1. Biến dashboard tự động

Dashboard cells trong InfluxDB OSS 2.x cung cấp các biến có sẵn:

| Biến | Ý nghĩa |
|---|---|
| `v.timeRangeStart` | Thời điểm bắt đầu do time range selector chọn |
| `v.timeRangeStop` | Thời điểm kết thúc do time range selector chọn |
| `v.windowPeriod` | Khoảng window được tính dựa trên chiều rộng pixel của cell để nhắm một điểm trên mỗi pixel |

Vì vậy, query có thể thay đổi độ phân giải khi người dùng thay time range hoặc kích thước cell mà không phải sửa `every` bằng tay.

### 5.2. Ví dụ Flux dùng window tự động

Giả sử bucket `telemetry` có measurement `environment`, field `temperature_c`, tag `sensor_id`:

```flux
from(bucket: "telemetry")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false
    )
    |> yield(name: "mean")
```

Query này:

1. Lấy time range của dashboard.
2. Lọc đúng measurement và field để giảm dữ liệu phải xử lý.
3. Dùng `v.windowPeriod` để chọn window theo độ rộng cell.
4. Tính mean trong từng window.
5. Bỏ window rỗng để không tạo các bảng không có mẫu.

Tag như `sensor_id` vẫn phân biệt series nếu nó thuộc group key của dữ liệu đầu vào. Nếu muốn gộp hoặc tách nhóm khác đi, thay đổi group key có chủ đích trước khi tổng hợp.

### 5.3. Ví dụ cố định bước 90 giây

Khi cần so sánh với kết quả tự động hoặc dashboard có yêu cầu resolution cố định:

```flux
from(bucket: "telemetry")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 90s,
        fn: mean,
        createEmpty: false
    )
    |> yield(name: "mean_90s")
```

Bước cố định hữu ích khi cần so sánh báo cáo giữa các lần xem. Đổi lại, khi time range hoặc chiều rộng panel thay đổi mạnh, số điểm trả về không còn tự điều chỉnh theo pixel.

### 5.4. Giữ riêng từng sensor

Nếu muốn một đường cho mỗi sensor, để tag `sensor_id` trong group key. Ví dụ rõ ràng:

```flux
from(bucket: "telemetry")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> group(columns: ["sensor_id"])
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false
    )
    |> sort(columns: ["_time"])
```

Chỉ đưa các tag cần phân biệt series vào `group()`. Group theo nhiều tag có cardinality cao sẽ tạo nhiều series và làm tăng số điểm tổng thể. Không group theo `_time` trước `aggregateWindow()`, vì `_time` trong group key khiến cửa sổ không còn gom các thời điểm như mong muốn.

### 5.5. Chú ý group key và cột đầu ra

`aggregateWindow()` yêu cầu `_start` và `_stop`, thường được tạo bởi `range()`. Nó được thiết kế cho dữ liệu mà `_time` không nằm trong group key.

Sau tổng hợp:

- Giá trị aggregate được ghi ở `_value`.
- `_time` được gán lại từ `timeSrc`; mặc định là `_stop`.
- `timeDst` mặc định là `_time`.
- Các cột không thuộc group key, ngoài cột được aggregate, có thể bị loại khỏi output.

Nếu biểu đồ hoặc phép biến đổi tiếp theo cần một tag/cột nào đó, giữ nó trong group key hoặc xử lý pipeline để bảo toàn đúng metadata. Đừng giả định mọi cột input đều còn nguyên sau `aggregateWindow()`.

### 5.6. Window rỗng và dữ liệu bị mất

`aggregateWindow()` mặc định `createEmpty: true`. Với dashboard sensor thưa hoặc có khoảng mất kết nối, thường nên đặt rõ `createEmpty: false` để không tạo window rỗng không cần thiết.

Lưu ý:

- Aggregate functions có thể tạo empty tables khi `createEmpty: true`.
- Selector functions như `last` được thiết kế để bỏ empty tables.
- Window không có mẫu không đồng nghĩa giá trị bằng 0.
- Nếu cần biểu diễn mất kết nối, hãy xây dựng logic kiểm tra freshness/gap riêng; không điền 0 để giả vờ sensor đã đo được giá trị 0.

### 5.7. Timestamp đại diện cho window

Mặc định `timeSrc: "_stop"` gán `_time` bằng ranh giới cuối của window. Có thể chọn `_start` nếu muốn điểm được gắn với đầu window:

```flux
|> aggregateWindow(
    every: v.windowPeriod,
    fn: mean,
    timeSrc: "_start",
    timeDst: "_time",
    createEmpty: false
)
```

Điều này ảnh hưởng vị trí điểm trên trục thời gian và cách người xem hiểu khoảng tổng hợp. Chọn một quy ước nhất quán giữa các panel cùng loại.

### 5.8. Cửa sổ theo lịch và múi giờ

Khoảng `1d` thường được hiểu là duration 24 giờ. Báo cáo theo ngày lịch địa phương cần chú ý múi giờ và ranh giới ngày. Flux `aggregateWindow()` hỗ trợ `location` cho calendar windows và `offset` để dịch ranh giới.

Một điểm dễ nhầm: Flux mặc định tính tuần từ Unix epoch 1970-01-01, là thứ Năm, nên `every: 1w` mặc định bắt đầu tuần vào thứ Năm. Nếu báo cáo tuần bắt đầu thứ Hai, tài liệu Flux hướng dẫn dùng `offset: -3d`.

Không dùng `offset` để sửa sai timestamp nguồn. Offset chỉ dịch ranh giới cửa sổ tổng hợp.

## 6. Chọn interval tự động trong Grafana

### 6.1. Grafana tính interval từ range và panel width

Grafana tính `$__interval` dựa trên time range và số điểm tối đa mà panel có thể hiển thị; chiều rộng panel ảnh hưởng đến resolution. Công thức gần đúng:

\[
\text{\$__interval} \approx
\frac{\text{time range}}{\text{panel resolution}}
\]

Khi panel rộng hơn, Grafana có thể chọn interval nhỏ hơn. Khi người dùng xem lịch sử dài hơn, interval thường lớn hơn để giữ số điểm trong giới hạn.

### 6.2. Flux trong Grafana

Với data source InfluxDB cấu hình Flux, dùng biến Flux `v.windowPeriod`:

```flux
from(bucket: "telemetry")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false
    )
```

Grafana thay các macro time range/window bằng giá trị theo dashboard hiện tại. Kiểm tra query inspector khi cần biết interval thực tế đã được thay vào.

### 6.3. Đặt Min time interval theo cadence nguồn

Trong InfluxDB data source settings của Grafana, `Min time interval` đặt sàn cho auto group-by interval. Grafana khuyến nghị giá trị này khớp tần suất ghi dữ liệu.

Ví dụ:

| Chu kỳ ghi | Min time interval nên thử |
|---|---|
| 1 giây | 1s |
| 10 giây | 10s |
| 30 giây | 30s |
| 1 phút | 1m |
| 5 phút | 5m |

Nếu sensor chỉ ghi mỗi phút mà panel tạo window 10 giây, nhiều window sẽ rỗng hoặc chỉ có một điểm; tăng min interval lên 1 phút giúp query tránh yêu cầu độ phân giải không có trong dữ liệu. Có thể ghi đè min interval ở panel khi một panel cần resolution khác.

`Min time interval` là sàn cho auto group-by, không phải lệnh thay đổi sampling interval hoặc resample dữ liệu trong InfluxDB.

### 6.4. InfluxQL trong Grafana

Với InfluxQL, macro `$__interval` được dùng trong `GROUP BY time()`:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE $timeFilter
GROUP BY time($__interval), "sensor_id"
fill(null)
```

Nếu cần interval cố định để so sánh số liệu giữa các lần xem, thay `$__interval` bằng duration cụ thể như `time(1m)`. Lưu ý `GROUP BY time()` cần aggregate/selector function và time range trong `WHERE`.

### 6.5. InfluxDB 3 SQL

InfluxDB 3 không hỗ trợ Flux. Với InfluxDB 3, dùng SQL và `DATE_BIN()` để gom timestamp thành time bins:

```sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS time,
    sensor_id,
    AVG(temperature_c) AS mean_temperature
FROM environment
WHERE
    time >= NOW() - INTERVAL '24 hours'
GROUP BY 1, sensor_id
ORDER BY time
```

Trong Grafana, macro `$__dateBin(time)` có thể dùng để chọn bin interval tự động theo panel:

```sql
SELECT
    $__dateBin(time),
    sensor_id,
    AVG(temperature_c) AS mean_temperature
FROM environment
WHERE $__timeFilter(time)
GROUP BY 1, sensor_id
ORDER BY 1
```

Xác nhận query editor và phiên bản InfluxDB/Grafana đang dùng hỗ trợ đúng macro. Không dán `v.windowPeriod` vào SQL hoặc `$__interval` vào Flux như thể chúng là cùng một cú pháp.

## 7. So sánh cùng một dữ liệu ở nhiều resolution

Giả sử một sensor gửi mỗi 10 giây trong 24 giờ, panel rộng 1.200 pixel:

| Query | Window | Số điểm tối đa ước tính/series | Kết quả trực quan |
|---|---:|---:|---|
| Raw | Không tổng hợp | 8.640 | Nhiều hơn pixel; tốn query và render |
| Mean | 30s | 2.880 | Vẫn vượt đáng kể ngân sách |
| Mean | 90s | 960 | Phù hợp khoảng một điểm/pixel |
| Mean | 5m | 288 | Xu hướng rất gọn, chi tiết giảm |
| Max | 90s | 960 | Giữ spike trong từng window |
| Last | 90s | 960 | Hiển thị trạng thái/mẫu cuối mỗi window |

Không có một window đúng cho mọi panel. Dashboard vận hành có thể dùng:

- Panel overview 7 ngày: mean mỗi 10 phút.
- Panel chi tiết 1 giờ: raw hoặc mean mỗi 10 giây.
- Panel cảnh báo nhiệt độ vượt ngưỡng: max mỗi 1 phút.
- Panel trạng thái cảm biến: last mỗi 30 giây.

Hãy đặt tên panel/legend thể hiện phép tổng hợp, ví dụ `CPU mean / 5m` hoặc `CPU max / 1m`. Nếu không, người xem có thể hiểu nhầm một giá trị max là mức tải liên tục trong cả window.

## 8. Độ phân giải dashboard không phải độ phân giải cảnh báo

Dashboard tối ưu để con người nhìn xu hướng ở chiều rộng pixel hữu hạn. Cảnh báo tối ưu để phát hiện điều kiện nghiệp vụ đúng thời điểm. Không lấy window của panel overview làm window cho alert một cách máy móc.

Ví dụ:

- Sensor gửi mỗi 10 giây.
- Dashboard 24 giờ dùng mean mỗi 90 giây để hiển thị xu hướng.
- Cảnh báo quá nhiệt cần phát hiện spike nhanh: có thể đánh giá max trên cửa sổ 30–60 giây và chạy evaluation mỗi 10–30 giây, tùy SLA và khả năng chịu tải.
- Pending period được chọn theo thời gian vi phạm cần duy trì, không dựa trên pixel width.

Trong Grafana, alert rule có `evaluation interval`, `pending period` và tùy chọn `keep firing for`. Evaluation interval quy định tần suất kiểm tra rule; pending period quy định điều kiện phải kéo dài bao lâu trước khi firing. Đây là các tham số riêng với interval của dashboard panel.

Nếu cảnh báo cần bắt spike 5 giây nhưng query dùng mean 5 phút, spike có thể biến mất trước khi điều kiện được đánh giá. Hãy dùng `max`, percentile phù hợp hoặc truy vấn raw ở resolution đáp ứng yêu cầu phát hiện.

## 9. Tối ưu số query và khối lượng dữ liệu

### 9.1. Mỗi panel refresh đều tạo query

Với Grafana, mỗi panel gửi query tới InfluxDB khi dashboard refresh. Khối lượng query tăng theo:

\[
Q_{\text{minute}} =
N_{\text{panels}} \times
N_{\text{queries per panel}} \times
\frac{60}{\text{refresh seconds}} \times
N_{\text{viewers}}
\]

Ví dụ 20 panel, mỗi panel một query, refresh 10 giây tạo ít nhất 120 query/phút cho mỗi người xem. Nhiều người cùng mở dashboard làm tải tăng tương ứng.

Các cách giảm tải:

- Tăng refresh interval hoặc tắt auto-refresh ở dashboard không cần realtime.
- Giảm panel/query trùng lặp.
- Lọc measurement, field và tag trước khi tổng hợp.
- Đặt min interval phù hợp sampling cadence.
- Tăng window cho time range dài.
- Dùng query caching nếu nền tảng Grafana hỗ trợ.

### 9.2. Giới hạn series và group key

Một query có 1.000 series, mỗi series 1.000 windows vẫn có thể trả khoảng một triệu giá trị. Pixel budget không tự giới hạn số series.

- Chỉ hiển thị các host/sensor cần thiết.
- Dùng variable để người dùng chọn nhóm thay vì vẽ tất cả series.
- Tránh group theo tag có cardinality quá lớn.
- Kiểm tra Max series của Grafana data source nếu dashboard có quá nhiều series.
- Tách panel theo mục đích thay vì đặt mọi metric vào một panel.

### 9.3. Khi nào cần pre-aggregate?

`aggregateWindow()` hoặc `DATE_BIN()` tính kết quả khi query chạy. Với time range dài, nhiều dashboard và nhiều người xem, cùng một phép tổng hợp có thể bị tính lặp đi lặp lại.

Hãy cân nhắc lưu rollup/pre-aggregated data khi:

- Dashboard thường xuyên xem lịch sử dài.
- Nhiều panel dùng cùng window và cùng phép tổng hợp.
- Query raw mất nhiều thời gian dù đã giới hạn range và series.
- Chính sách retention giữ raw ngắn hạn nhưng cần số liệu tổng hợp dài hạn.

Trong InfluxDB 2.x có thể dùng Tasks để ghi kết quả tổng hợp sang bucket/measurement khác theo lịch. Thiết kế rollup phải xác định rõ window, hàm tổng hợp, group key, xử lý late data và cách sửa dữ liệu backfill. Đừng lưu rollup nếu dashboard chỉ có ít người xem và query raw đã đủ nhanh.

## 10. Những lỗi chọn window thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Nhiều điểm rỗng | Window nhỏ hơn sampling interval | Tăng window hoặc dùng raw points |
| Spike biến mất | Dùng mean trên window quá rộng | Dùng max/percentile hoặc giảm window |
| Biểu đồ quá nhiều điểm | Window quá nhỏ so với time range và panel width | Tính lại `T / (W × r)` |
| Biểu đồ thay đổi khi resize panel | Auto interval được tính lại theo pixel width | Đây là hành vi bình thường; đặt interval cố định nếu cần so sánh |
| Giá trị khác giữa edit mode và view mode | Panel có width khác nên Grafana chọn interval khác | Đặt Min interval hoặc Max data points cố định |
| Counter có giá trị vô lý | Sum/mean trên counter tích lũy | Tính delta/rate trước khi tổng hợp |
| Tổng sự kiện quá nhỏ | Dùng mean thay cho count | Dùng count hoặc sum của delta đúng semantics |
| Dashboard không thể hiện mất kết nối | Điền 0 cho window không có mẫu | Dùng null/gap và logic freshness riêng |
| Query vẫn chậm dù giảm điểm | Nhiều series hoặc filter yếu | Lọc tag/series, giảm panel và query range |
| Grafana query sai cú pháp | Dùng nhầm macro giữa Flux, InfluxQL và SQL | Flux: `v.windowPeriod`; InfluxQL: `$__interval`; SQL: `$__dateBin(...)` |
| Dùng Flux trên InfluxDB 3 | Flux không được hỗ trợ trên InfluxDB 3 | Dùng SQL/`DATE_BIN()` hoặc query language được sản phẩm hỗ trợ |
| Alert không phát hiện spike ngắn | Dùng interval overview và mean dài cho alert | Thiết kế window/evaluation riêng cho SLA phát hiện |

## 11. Lab: chọn window cho cảm biến nhiệt độ

### Bối cảnh

Bucket `telemetry` có measurement `environment`, field `temperature_c`, tag `sensor_id`. Telegraf hoặc gateway ghi một mẫu mỗi 10 giây. Dashboard cell rộng khoảng 1.200 pixel.

### Bước 1 — Chạy raw query trong 15 phút

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.sensor_id == "sensor-17"
    )
    |> sort(columns: ["_time"])
```

Ước tính số điểm raw: `900 / 10 = 90`. Vì 90 điểm nhỏ hơn 1.200 pixel, giữ raw data là hợp lý.

### Bước 2 — Tính window cho 24 giờ

\[
E_{\text{pixel}} = \frac{24 \times 60 \times 60}{1200}
                  = 72\text{ giây}
\]

Vì sampling interval là 10 giây, chọn window dễ đọc tiếp theo là 90 giây. Số kết quả ước tính: `86.400 / 90 = 960`.

### Bước 3 — Chạy aggregateWindow cố định

```flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.sensor_id == "sensor-17"
    )
    |> aggregateWindow(
        every: 90s,
        fn: mean,
        createEmpty: false
    )
    |> yield(name: "mean_90s")
```

So sánh đường raw và đường mean 90 giây. Xác định các spike ngắn bị làm mượt ở mean.

### Bước 4 — So sánh mean và max

Đổi `fn: mean` thành `fn: max`, chạy lại và so sánh. Mean mô tả mức trung bình; max giữ đỉnh cao nhất trong từng cửa sổ. Chọn biểu đồ theo câu hỏi vận hành cần trả lời.

### Bước 5 — Thử biến dashboard tự động

Trong dashboard cell của InfluxDB OSS 2.x, thay `every: 90s` bằng:

```flux
every: v.windowPeriod
```

Thay time range từ 15 phút sang 24 giờ và 7 ngày. Quan sát window và số điểm thay đổi theo độ rộng cell.

### Bước 6 — Thử cadence khác

Giả sử sensor chỉ ghi mỗi phút. Nếu Grafana đang dùng auto interval nhỏ hơn một phút, đặt `Min time interval` của InfluxDB data source là `1m`, rồi quan sát số window rỗng và số điểm trả về.

### Bước 7 — Kiểm tra alert độc lập

Tạo một query giám sát nhiệt độ có cửa sổ phù hợp thời gian phát hiện, ví dụ max mỗi 30 giây. Đặt evaluation interval và pending period theo yêu cầu nghiệp vụ. So sánh với panel overview 90 giây để thấy hai độ phân giải có mục tiêu khác nhau.

## 12. Checklist trước khi lưu dashboard

- [ ] Đã xác định time range mặc định và các time range người dùng thường chọn.
- [ ] Đã đo chiều rộng vùng vẽ thực tế, không dùng chiều rộng toàn màn hình.
- [ ] Đã biết sampling interval thực tế của từng nhóm metric.
- [ ] Đã tính `T / (W × r)` và làm tròn window lên.
- [ ] Nếu `E_pixel < S`, đã cân nhắc giữ raw points.
- [ ] Đã chọn hàm tổng hợp theo semantics: mean, max, min, last, count, sum hoặc percentile.
- [ ] Không sum trực tiếp counter tích lũy.
- [ ] Với dữ liệu không đều, đã đánh giá ảnh hưởng của mean và số mẫu mỗi window.
- [ ] Flux query có `range()` trước `aggregateWindow()`.
- [ ] Flux query dùng `v.windowPeriod` trong InfluxDB UI dashboard.
- [ ] Grafana Flux dùng macro Flux phù hợp; InfluxQL dùng `$__interval`; SQL dùng `DATE_BIN`/macro tương ứng.
- [ ] Grafana Min time interval khớp cadence ghi dữ liệu.
- [ ] Đã kiểm tra group key, số series và tổng số điểm trả về.
- [ ] Window rỗng không bị điền 0 nếu 0 không phải dữ liệu đo.
- [ ] Timestamp của aggregate được hiểu đúng theo `_start`/`_stop`.
- [ ] Đã kiểm tra hành vi khi resize panel và đổi time range.
- [ ] Alert có evaluation interval/window riêng theo yêu cầu phát hiện.
- [ ] Refresh interval, số panel, số query và số viewer không tạo tải vượt khả năng InfluxDB.
- [ ] Đã cân nhắc rollup nếu cùng query tổng hợp bị lặp thường xuyên trên lịch sử dài.

## 13. Ghi nhớ và tài liệu tham khảo

- Bước tổng hợp được quyết định bởi time range, pixel width và sampling cadence; công thức khởi đầu là `E = max(T / (W × r), S)`, rồi làm tròn lên.
- Nếu raw point count đã nhỏ hơn pixel budget, không cần downsample chỉ vì có thể làm vậy.
- Chọn aggregate function theo semantics của metric; mean, max, last, count và sum không thể thay thế cho nhau.
- InfluxDB OSS 2 dashboard cells có `v.timeRangeStart`, `v.timeRangeStop` và `v.windowPeriod`; `v.windowPeriod` hướng tới một điểm/pixel.
- Flux `aggregateWindow()` cần `_start`/`_stop` từ `range()`, mặc định gắn timestamp aggregate theo `_stop`, và mặc định `createEmpty: true`.
- Grafana `$__interval` phụ thuộc time range và panel width; `Min time interval` nên khớp tần suất ghi dữ liệu.
- InfluxQL dùng `GROUP BY time(interval)`; InfluxDB 3 SQL dùng `DATE_BIN()`. Flux không được hỗ trợ trên InfluxDB 3.
- Độ phân giải biểu đồ không phải chu kỳ đánh giá alert; alert cần window, evaluation interval và pending period theo mục tiêu phát hiện.
- Khi query lặp lại trên lịch sử dài, cân nhắc rollup/task để tránh tính lại cùng một phép tổng hợp.

Tài liệu chính thức:

1. [InfluxDB OSS 2 — Visualize data](https://docs.influxdata.com/influxdb/v2/get-started/visualize/) — dashboard variables và `v.windowPeriod` được tính theo pixel width của cell.
2. [InfluxDB OSS 2 — Use and manage dashboard variables](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/) — `v.timeRangeStart`, `v.timeRangeStop`, `v.windowPeriod`.
3. [Flux — aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/) — `every`, `period`, `offset`, `fn`, `timeSrc`, `timeDst`, `createEmpty` và group key.
4. [InfluxDB OSS 2 — Window and aggregate data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/window-aggregate/) — windowing, aggregate output và timestamp.
5. [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/) — query languages, Min time interval và cấu hình Flux/InfluxQL/SQL.
6. [Grafana — InfluxDB query editor](https://grafana.com/docs/grafana/latest/datasources/influxdb/query-editor/) — macro Flux và query editor.
7. [Grafana — Troubleshoot InfluxDB data source issues](https://grafana.com/docs/grafana/latest/datasources/influxdb/troubleshooting/) — panel width, auto interval, query load và downsampling.
8. [InfluxDB OSS 2 — InfluxQL GROUP BY](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/group-by/) — `GROUP BY time()` và `fill()`.
9. [InfluxDB 3 Core — SQL date and time functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `DATE_BIN()` và ranh giới bin.
10. [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/) — tổng hợp theo time-based interval.
11. [Grafana — Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/) — evaluation group interval, pending period và keep firing for.
12. [Flux — increase()](https://docs.influxdata.com/influxdb/v2/query-data/flux/increase/) — tổng chênh lệch không âm và xử lý counter reset/wrap.
13. [Flux — derivative()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/derivative/) — tính tốc độ thay đổi trên mỗi đơn vị thời gian.
