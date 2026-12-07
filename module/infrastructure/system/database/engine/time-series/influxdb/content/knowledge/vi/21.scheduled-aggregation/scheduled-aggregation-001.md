# Giảm độ phân giải và thiết kế nhiều tầng lưu trữ

> **Chương:** Tổng hợp định kỳ  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Thiết kế dữ liệu raw và rollup theo nhiều độ phân giải; phối hợp retention với InfluxQL Continuous Queries ở InfluxDB 1.x, Flux Tasks ở InfluxDB 2.x và Downsampler plugin của InfluxDB 3 Core. Trọng tâm là bảo toàn ý nghĩa thống kê, lập lịch tổng hợp, xử lý dữ liệu đến trễ và tránh mất dữ liệu khi raw hết hạn.

## 1. Vì sao cần giảm độ phân giải?

Một hệ thống giám sát có thể thu nhiệt độ, áp suất, CPU, bộ nhớ hoặc lưu lượng mạng mỗi 5–10 giây. Một thiết bị gửi 10 giây một điểm sẽ tạo 8.640 điểm/ngày cho mỗi field. Với hàng nghìn thiết bị và nhiều field, dữ liệu raw tăng rất nhanh; dashboard xem một năm dữ liệu cũng không nhất thiết cần hiển thị từng điểm 10 giây.

Giảm độ phân giải (*downsampling*) tạo ra các điểm tổng hợp theo cửa sổ dài hơn:

- Raw 10 giây: giữ lịch sử chi tiết để điều tra sự cố gần đây.
- Rollup 1 phút: giữ xu hướng trong vài tháng.
- Rollup 1 giờ: giữ xu hướng dài hạn trong vài năm.
- Rollup 1 ngày: phục vụ báo cáo theo mùa/năm nếu nghiệp vụ cần.

Mục tiêu là giảm số điểm phải lưu và scan, đồng thời giữ được những thông tin quan trọng cho truy vấn dài hạn. Downsampling là phép biến đổi có mất mát: từ các giá trị gốc không thể khôi phục lại toàn bộ chuỗi raw chỉ bằng mean/min/max. Vì vậy phải quyết định rõ raw cần giữ bao lâu và loại thống kê nào cần tồn tại ở các tầng sau.

## 2. Phân biệt downsampling, aggregation và retention

Ba khái niệm thường đi cùng nhau nhưng giải quyết ba việc khác nhau:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Aggregation | Tóm tắt nhiều điểm thành một kết quả như thế nào? | `mean`, `min`, `max`, `sum`, `count`, `last` |
| Downsampling | Chuyển chuỗi dày thành chuỗi thưa hơn ra sao? | Từ 10 giây/điểm thành 1 phút/điểm |
| Retention | Mỗi tầng giữ dữ liệu trong bao lâu? | Raw 7 ngày, 1 phút 90 ngày, 1 giờ 2 năm |

Aggregation là phép tính; downsampling là cách áp dụng phép tính theo cửa sổ thời gian; retention là chính sách vòng đời dữ liệu. Chỉ tạo rollup mà không đặt retention cho raw thì dung lượng vẫn tiếp tục tăng. Chỉ xóa raw mà chưa xác nhận rollup đã hoàn thành có thể làm mất dữ liệu vĩnh viễn.

## 3. Thiết kế nhiều tầng lưu trữ

### 3.1. Ví dụ kiến trúc ba tầng

Giả sử hệ thống cảm biến nhà máy ghi một điểm mỗi 10 giây:

| Tầng | Độ phân giải | Thời gian lưu minh họa | Mục đích |
| --- | --- | --- | --- |
| `raw_7d` | 10 giây | 7 ngày | Điều tra chi tiết, đối chiếu sự kiện |
| `rollup_1m_90d` | 1 phút | 90 ngày | Dashboard vận hành theo ngày/tuần |
| `rollup_1h_2y` | 1 giờ | 2 năm | Xu hướng dài hạn, báo cáo quản trị |
| `rollup_1d_5y` (tùy chọn) | 1 ngày | 5 năm | Báo cáo mùa vụ/năm, tuân thủ |

Các con số trên chỉ là ví dụ thiết kế. Retention thực tế phụ thuộc yêu cầu điều tra, pháp lý, độ phân giải cảm biến, dung lượng, số lượng tag và chi phí truy vấn.

```mermaid
flowchart LR
    A["Telegraf / ứng dụng<br/>raw 10 giây"] --> B["Tầng raw<br/>giữ 7 ngày"]
    B --> C["Rollup 1 phút<br/>giữ 90 ngày"]
    C --> D["Rollup 1 giờ<br/>giữ 2 năm"]
    D --> E["Rollup 1 ngày<br/>giữ 5 năm"]
    B --> Q["Dashboard gần đây"]
    C --> Q
    D --> R["Dashboard dài hạn"]
    E --> R
    B -. "hết hạn sau khi rollup hoàn tất" .-> X["Retention xóa raw"]
```

Một pipeline nhiều tầng thường tổng hợp tầng kế tiếp từ tầng trước để giảm lượng dữ liệu phải scan. Ví dụ tầng 1 giờ đọc rollup 1 phút thay vì đọc toàn bộ raw 10 giây. Điều này chỉ đúng nếu rollup trung gian lưu đủ thống kê để tính lại chính xác các chỉ số cần dùng.

### 3.2. Chọn độ phân giải theo mục đích truy vấn

Không nên chọn interval chỉ vì nó chia hết cho interval của Telegraf. Hãy bắt đầu từ câu hỏi người dùng cần trả lời:

- Dashboard realtime: raw hoặc 10–30 giây.
- So sánh thiết bị theo phút: rollup 1 phút.
- Phân tích ca sản xuất: rollup 5 hoặc 15 phút, căn theo giờ bắt đầu ca.
- Báo cáo ngày: rollup 1 giờ hoặc 1 ngày.
- Điều tra spike: cần giữ min/max hoặc raw; mean đơn thuần có thể che mất đỉnh ngắn.

Nếu nguồn ghi 10 giây nhưng dashboard chỉ đọc 1 phút, không nhất thiết phải giữ sáu điểm raw cho mỗi phút trong tầng dài hạn. Tuy nhiên, phải giữ raw trong một khoảng đủ dài để xử lý late data, backfill và điều tra sự cố.

### 3.3. Ước lượng số điểm và dung lượng

Với chu kỳ ingest `s` giây, số điểm của một series trong một ngày xấp xỉ:

\[
N_{\text{day}} = \frac{86\,400}{s}
\]

Với 10 giây/điểm, một series tạo 8.640 điểm/ngày. Nếu có 5.000 series và giữ raw 7 ngày:

\[
8\,640 \times 5\,000 \times 7 = 302\,400\,000
\]

điểm logic trước khi tính tag/field, index, WAL, TSM compression và overhead. Rollup 1 phút chỉ tạo 1.440 điểm/ngày/series, tức ít hơn raw 6 lần nếu mỗi cửa sổ có dữ liệu. Rollup 1 giờ tạo 24 điểm/ngày/series.

Đây là ước lượng số điểm, không phải dự báo byte chính xác. Dung lượng thực tế phụ thuộc số tag, số field, kiểu dữ liệu, độ nén, cardinality, shard và compaction. Hãy đo bytes/point trên dữ liệu đại diện rồi nhân với số điểm dự kiến.

## 4. Chọn thống kê để không làm sai ý nghĩa dữ liệu

### 4.1. Không phải field nào cũng dùng mean

| Loại dữ liệu | Thống kê phù hợp thường gặp | Cẩn trọng |
| --- | --- | --- |
| Gauge: nhiệt độ, CPU %, độ ẩm | mean, min, max, count, last | Mean có thể che spike; giữ min/max nếu cần cảnh báo |
| Counter tích lũy: bytes, requests, energy counter | first, last, delta/increase, reset count | Không lấy mean của counter rồi gọi đó là lưu lượng |
| Event: lỗi, giao dịch, trạng thái | count theo loại, first/last, số lần chuyển trạng thái | Không gộp mất phân loại hoặc thứ tự sự kiện quan trọng |
| Histogram/latency distribution | bucket counts, histogram hoặc sketch phù hợp | Không thể cộng/trung bình các percentile tùy ý |
| Giá trị trạng thái rời rạc | last, duration theo trạng thái, count theo trạng thái | Mean của mã trạng thái thường vô nghĩa |

Một điểm rollup tốt phản ánh đúng câu hỏi nghiệp vụ. Với nhiệt độ, có thể lưu mean/min/max/count. Với counter mạng, nên tính delta trong cửa sổ và lưu tổng byte/request thay vì mean của giá trị counter tích lũy.

### 4.2. Lưu sum và count để tính mean nhiều tầng

Giả sử phút thứ nhất có 60 mẫu và mean là 20 °C; phút thứ hai chỉ có 30 mẫu và mean là 30 °C. Trung bình đúng của hai phút gộp là:

\[
\frac{20 \times 60 + 30 \times 30}{60 + 30} = 23.33
\]

Trung bình đơn giản của hai mean là 25 °C, sai vì hai phút có số mẫu khác nhau.

Vì vậy, khi cần rollup từ phút lên giờ, lưu các sufficient statistics:

- `temperature_sum`: tổng các giá trị hợp lệ.
- `temperature_count`: số mẫu hợp lệ.
- `temperature_min`: giá trị nhỏ nhất.
- `temperature_max`: giá trị lớn nhất.
- `temperature_last`: giá trị cuối cùng nếu nghiệp vụ cần snapshot.

Tầng giờ tính:

\[
\text{mean}_{1h} =
\frac{\sum \text{temperature\_sum}_{1m}}
{\sum \text{temperature\_count}_{1m}}
\]

Min của giờ là min của các min phút; max của giờ là max của các max phút. `last` phải chọn theo timestamp lớn nhất, không phải lấy last tùy theo thứ tự bảng.

### 4.3. Những phép tổng hợp có thể và không thể kết hợp

| Thống kê ở tầng thấp | Có thể tổng hợp lên tầng cao? | Cách làm |
| --- | --- | --- |
| `sum` | Có | Sum các sum |
| `count` | Có | Sum các count |
| `min` | Có | Min các min |
| `max` | Có | Max các max |
| `mean` | Có điều kiện | Cần weighted mean từ sum/count |
| `first` / `last` | Có điều kiện | Chọn theo timestamp thực, giữ timestamp nguồn |
| Percentile p95/p99 | Không từ percentile đơn lẻ | Giữ histogram/bucket/sketch hoặc tính lại từ raw |
| Standard deviation | Có điều kiện | Cần count, sum và sum of squares hoặc thuật toán mergeable tương ứng |

Không lấy trung bình của các p95 theo giờ để tạo p95 theo ngày. Phân vị không có tính chất kết hợp đơn giản như sum/min/max.

## 5. Schema cho dữ liệu rollup

### 5.1. Giữ đúng chiều phân tích

Rollup phải giữ các tag mà người dùng cần lọc hoặc nhóm trong truy vấn dài hạn, ví dụ `site`, `device_id`, `line`, `region`. Nếu bỏ một tag khỏi rollup, sau này không thể tách số liệu theo chiều đó.

Không giữ mọi tag theo thói quen. Tag có cardinality cao như `request_id`, `trace_id`, `session_id` có thể làm rollup gần như không giảm số series. Hãy chọn dimension cần phân tích dài hạn; các ID duy nhất có thể không phù hợp làm tag của tầng tổng hợp.

### 5.2. Đặt tên measurement và field dễ hiểu

Ví dụ:

| Measurement | Field | Ý nghĩa |
| --- | --- | --- |
| `sensor_readings` | `temperature_c` | Giá trị raw |
| `sensor_1m` | `temperature_mean` | Mean của cửa sổ 1 phút |
| `sensor_1m` | `temperature_min` / `temperature_max` | Cực trị trong phút |
| `sensor_1m` | `temperature_sum` / `temperature_count` | Thành phần để rollup tiếp |
| `sensor_1h` | `temperature_mean` | Mean có trọng số trong giờ |

Không dùng cùng tên field cho hai ý nghĩa khác nhau. Ví dụ `temperature` trong raw là một mẫu, nhưng trong rollup lại là mean của một phút; người đọc query có thể hiểu nhầm. Hậu tố `_mean`, `_min`, `_max`, `_sum`, `_count` giúp schema tự mô tả.

### 5.3. Timestamp của rollup

Chọn một quy ước nhất quán: timestamp của rollup là **thời điểm bắt đầu cửa sổ**. Ví dụ cửa sổ `[10:00, 10:01)` có timestamp `10:00:00Z`. Quy ước này giúp nối các tầng và tránh gán mean của một phút vào thời điểm cuối phút.

Nếu hệ thống dùng cửa sổ theo ca sản xuất hoặc timezone địa phương, phải xác định rõ offset và cách xử lý đổi giờ mùa hè nếu có. InfluxDB thường lưu timestamp theo UTC; giờ địa phương nên là quy tắc phân tích/hiển thị, không nên âm thầm đổi instant của điểm.

## 6. InfluxDB 1.x: Retention Policy và Continuous Query

### 6.1. Retention Policy chia vòng đời dữ liệu

Trong InfluxDB 1.x, database có thể chứa nhiều Retention Policy (RP). Mỗi RP quy định thời gian giữ dữ liệu và shard group duration. RP mặc định nhận write khi client không chỉ định RP. Có thể đặt raw RP ngắn làm DEFAULT và tạo RP dài hơn cho rollup.

Ví dụ tạo database và hai tầng:

```sql
CREATE DATABASE "factory";

CREATE RETENTION POLICY "raw_7d"
ON "factory"
DURATION 7d
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "rollup_90d"
ON "factory"
DURATION 90d
REPLICATION 1;

CREATE RETENTION POLICY "rollup_2y"
ON "factory"
DURATION 104w
REPLICATION 1;
```

Trên single-node, replication factor phải là 1. Khi đặt raw_7d làm DEFAULT, dữ liệu mới ghi không chỉ định RP sẽ vào tầng raw. Rollup phải được ghi rõ vào RP đích bằng cú pháp fully qualified; nếu bỏ tên RP, InfluxDB ghi vào RP mặc định.

### 6.2. Continuous Query tạo rollup realtime

Continuous Query là một truy vấn InfluxQL được InfluxDB thực thi định kỳ. Cú pháp cơ bản cần:

- Một hoặc nhiều hàm aggregate/selector trong SELECT.
- Mệnh đề INTO chỉ measurement đích.
- GROUP BY time() để xác định độ phân giải.

Ví dụ tạo rollup 1 phút:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_1m"
ON "factory"
BEGIN
  SELECT
    MEAN("temperature_c") AS "temperature_mean",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max",
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count"
  INTO "rollup_90d"."sensor_1m"
  FROM "raw_7d"."sensor_readings"
  GROUP BY time(1m), "site", "device_id"
END
```

CQ này đọc field temperature_c trong RP raw_7d, gom theo cửa sổ 1 phút và theo site/device, sau đó ghi các thống kê vào measurement sensor_1m thuộc RP rollup_90d. Các tag được nêu trong GROUP BY được giữ làm chiều series của kết quả. Tag nguồn không nằm trong group key có thể bị chuyển thành field trong kết quả INTO; hãy chọn dimensions có chủ đích.

Basic CQ chạy cùng nhịp với time interval. Ví dụ GROUP BY time(1m) thì CQ chạy mỗi phút, đọc cửa sổ thời gian vừa kết thúc và ghi timestamp đại diện đầu cửa sổ. Không cần tự thêm WHERE time cho basic CQ: InfluxDB tự tạo time range khi thực thi và bỏ qua time range do người dùng thêm trong WHERE của CQ.

### 6.3. Tạo tầng giờ từ tầng phút

Nếu rollup 1 phút đã lưu sum/count/min/max, có thể tính tầng giờ mà không đọc raw:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_1h"
ON "factory"
BEGIN
  SELECT
    SUM("temperature_sum") / SUM("temperature_count")
      AS "temperature_mean",
    MIN("temperature_min") AS "temperature_min",
    MAX("temperature_max") AS "temperature_max",
    SUM("temperature_sum") AS "temperature_sum",
    SUM("temperature_count") AS "temperature_count"
  INTO "rollup_2y"."sensor_1h"
  FROM "rollup_90d"."sensor_1m"
  GROUP BY time(1h), "site", "device_id"
END
```

Mean giờ được tính từ tổng sum chia tổng count nên đúng cả khi số mẫu từng phút khác nhau. Nếu chỉ lưu temperature_mean ở tầng phút, không thể tính mean giờ có trọng số chính xác trừ khi mọi phút có cùng số mẫu hợp lệ.

### 6.4. CQ nâng cao: RESAMPLE EVERY và FOR

Basic CQ chỉ xử lý cửa sổ realtime gần nhất. Nếu dữ liệu có thể đến trễ, dùng cú pháp nâng cao để chạy thường xuyên hơn và tính lại một khoảng gần đây:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_1m_late"
ON "factory"
RESAMPLE EVERY 1m FOR 5m
BEGIN
  SELECT
    MEAN("temperature_c") AS "temperature_mean",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max",
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count"
  INTO "rollup_90d"."sensor_1m"
  FROM "raw_7d"."sensor_readings"
  GROUP BY time(1m), "site", "device_id"
END
```

EVERY điều khiển tần suất chạy; FOR điều khiển độ dài time range được đọc lại. Với ví dụ này, mỗi phút CQ tính lại tối đa 5 phút gần nhất. Các cửa sổ chồng lấp sẽ được ghi lại cùng timestamp/series/field và điểm mới ghi hợp nhất/ghi đè field tương ứng. FOR phải đủ lớn để bao phủ EVERY hoặc GROUP BY time interval; nếu nhỏ hơn giới hạn, CQ bị từ chối.

Đặt FOR theo độ trễ thực tế của nguồn. FOR quá ngắn có thể bỏ sót dữ liệu đến trễ; FOR quá dài làm tăng công việc đọc và ghi lặp. CQ không đảm bảo sửa được dữ liệu đến sau khi cửa sổ đã nằm ngoài FOR; trường hợp đó cần backfill có kiểm soát.

### 6.5. Backfill dữ liệu lịch sử

CQs hoạt động trên dữ liệu realtime. Khi tạo CQ sau khi đã có lịch sử, hoặc khi cần sửa lại rollup do dữ liệu late hơn FOR, chạy một truy vấn INTO thông thường với time range tường minh:

```sql
SELECT
  MEAN("temperature_c") AS "temperature_mean",
  MIN("temperature_c") AS "temperature_min",
  MAX("temperature_c") AS "temperature_max",
  SUM("temperature_c") AS "temperature_sum",
  COUNT("temperature_c") AS "temperature_count"
INTO "rollup_90d"."sensor_1m"
FROM "raw_7d"."sensor_readings"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
GROUP BY time(1m), "site", "device_id";
```

Chạy backfill theo các lát thời gian vừa phải để giới hạn tải và có thể retry. Đảm bảo timestamp và group dimensions giống CQ realtime để kết quả backfill ghi đúng vào các điểm rollup tương ứng. Nếu CQ chạy đồng thời trên cùng khoảng, nên phối hợp lịch để tránh cạnh tranh I/O và ghi đè không cần thiết.

### 6.6. Kiểm tra và quản lý CQ/RP

Các lệnh quản trị thường dùng trong InfluxDB 1.x:

```sql
SHOW RETENTION POLICIES ON "factory";
SHOW CONTINUOUS QUERIES;
```

Đọc thử dữ liệu ở đúng RP:

```sql
SELECT *
FROM "rollup_90d"."sensor_1m"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 10;
```

Nếu truy vấn không chỉ rõ RP, InfluxDB đọc RP DEFAULT; rollup ở RP khác có thể không xuất hiện. Khi dashboard dài hạn không thấy dữ liệu, kiểm tra RP đích và tên RP trong FROM trước khi kết luận CQ không chạy.

### 6.7. Các giới hạn cần nhớ của CQ

- CQ basic không backfill dữ liệu cũ.
- CQ không tạo kết quả cho cửa sổ không có điểm; basic syntax bỏ qua fill().
- Nếu không group theo tag, INTO có thể chuyển tag thành field.
- CQ dùng time boundary và đồng hồ local của server; đồng bộ NTP để tránh lịch lệch.
- Offset trong GROUP BY time() thay đổi ranh giới cửa sổ và thời điểm thực thi.
- CQ chỉ là một phần của pipeline; retention vẫn có thể xóa raw theo lịch riêng.

Lưu ý: CQ `cq_sensor_1m_late` ở mục 6.4 là một phương án thay thế CQ cơ bản nếu cần resample; không bật đồng thời hai CQ cùng ghi một tầng nếu không có lý do rõ ràng. Hai CQ sẽ đọc/ghi trùng và làm tăng tải.

## 7. InfluxDB 2.x: Flux Tasks và bucket

### 7.1. Bucket thay cho database/retention policy

InfluxDB OSS 2.x vẫn dùng TSM storage engine, nhưng lớp quản lý dữ liệu chuyển sang organization và bucket. Bucket là nơi lưu dữ liệu có retention period riêng. Một pipeline thường tạo:

- Bucket raw có retention ngắn, ví dụ `raw-7d`.
- Bucket rollup phút có retention dài hơn, ví dụ `rollup-90d`.
- Bucket rollup giờ có retention dài hơn nữa, ví dụ `rollup-2y`.

Task đọc bucket nguồn bằng `from()`, chọn time range bằng `range()`, lọc bằng `filter()`, tổng hợp bằng `aggregateWindow()` và ghi sang bucket đích bằng `to()`. Khác CQ 1.x, lịch task được định nghĩa riêng trong `option task`, không suy ra trực tiếp từ cửa sổ aggregate.

### 7.2. Ví dụ task downsample 1 phút

Task dưới đây chạy mỗi giờ, chờ 5 phút để dữ liệu từ edge device đến muộn, đọc lại hai giờ gần nhất và ghi rollup phút. Cửa sổ chồng lấp cho phép tính lại phút trước đó; các điểm cùng timestamp, measurement, tag set và field sẽ được cập nhật tại bucket đích.

```flux
option task = {
    name: "downsample_temperature_1m",
    every: 1h,
    offset: 5m,
}

from(bucket: "raw-7d")
    |> range(start: -duration(v: int(v: task.every) * 2))
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
    )
    |> map(fn: (r) => ({
        r with
        _measurement: "sensor_1m",
        _field: "temperature_mean",
    }))
    |> to(bucket: "rollup-90d", org: "ops")
```

Trong ví dụ này:

- `every: 1h` là lịch chạy task; `aggregateWindow(every: 1m)` là độ phân giải đầu ra. Hai interval có vai trò khác nhau.
- `offset: 5m` trì hoãn task để đón dữ liệu đến trễ khoảng vài phút.
- `range` đọc hai khoảng task để tính lại cửa sổ bị ảnh hưởng; chọn khoảng này theo SLA lateness và chi phí đọc.
- `createEmpty: false` không tạo hàng cho phút không có dữ liệu.
- `timeSrc: "_start"` đặt timestamp kết quả tại đầu phút.
- `map` đổi measurement và field name ở tầng rollup; tag columns vẫn được giữ trong record.
- `to()` ghi kết quả sang bucket đích.

Task scheduler không cam kết thực thi chính xác tại từng thời điểm lịch. Cần theo dõi task run log, duration và lỗi ghi. Nếu task chạy chậm hơn chu kỳ, các lần chạy có thể bị trễ; không giả định task là bộ lập lịch thời gian thực.

### 7.3. Lưu nhiều thống kê trong cùng một task

Với gauge cần mean, min, max, sum và count, có thể tạo các nhánh aggregate trên cùng dữ liệu rồi union trước khi ghi. Ví dụ rút gọn:

```flux
option task = {name: "sensor_1m_stats", every: 1h, offset: 5m}

base =
    from(bucket: "raw-7d")
        |> range(start: -duration(v: int(v: task.every) * 2))
        |> filter(fn: (r) =>
            r._measurement == "sensor_readings" and
            r._field == "temperature_c"
        )

meanData =
    base
        |> aggregateWindow(every: 1m, fn: mean, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_mean"}))

minData =
    base
        |> aggregateWindow(every: 1m, fn: min, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_min"}))

maxData =
    base
        |> aggregateWindow(every: 1m, fn: max, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_max"}))

sumData =
    base
        |> aggregateWindow(every: 1m, fn: sum, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_sum"}))

countData =
    base
        |> aggregateWindow(every: 1m, fn: count, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_count"}))

union(tables: [meanData, minData, maxData, sumData])
    |> to(bucket: "rollup-90d", org: "ops")

countData
    |> to(bucket: "rollup-90d", org: "ops")
```

Các nhánh mean/min/max/sum phải tạo cùng schema Flux để union hoạt động; tags cần giữ nguyên và mỗi nhánh đổi _field sang tên riêng. countData được ghi riêng vì count trả _value kiểu integer, còn mean thường trả float; cách tách này giữ kiểu count nguyên và tránh union các cột _value không tương thích. Trong triển khai thực tế, xác minh schema đầu ra bằng query thử và kiểm tra count đúng field không null. Nếu workload rất lớn, đo chi phí chạy nhiều nhánh; có thể cân nhắc pipeline reduce phù hợp.

### 7.4. Task cho tầng giờ

Tầng giờ có thể đọc rollup phút. Với mean có trọng số, không lấy mean của field temperature_mean. Hãy tổng hợp temperature_sum và temperature_count bằng sum trong cửa sổ giờ; sau đó tính:

```text
temperature_mean_1h = sum(temperature_sum_1m)
                     / sum(temperature_count_1m)
```

Min giờ lấy min của temperature_min theo phút; max giờ lấy max của temperature_max. Có thể ghi các thành phần này vào bucket rollup-2y rồi tính mean khi query, hoặc dùng Flux pivot/reduce để tạo field mean cuối cùng. Việc giữ sum/count ở bucket giờ giúp tiếp tục tổng hợp lên ngày mà không làm sai trọng số.

### 7.5. Late data và cửa sổ tính lại

Task offset giải quyết độ trễ thường gặp, không phải mọi dạng dữ liệu đến muộn. Ví dụ offset 5 phút phù hợp nếu phần lớn thiết bị gửi trễ dưới 5 phút. Nếu dữ liệu có thể trễ 2 giờ:

- Tăng range overlap để task đọc lại đủ thời gian bị ảnh hưởng.
- Giữ raw lâu hơn khoảng lateness tối đa và thời gian xử lý sự cố.
- Có quy trình backfill cho dữ liệu đến ngoài overlap.
- Ghi cùng timestamp/tag/field để kết quả được cập nhật tại đúng bucket.

Không đặt offset lớn tùy ý nếu không có số liệu lateness; task sẽ chờ lâu hơn và làm rollup mới xuất hiện chậm hơn.

### 7.6. Tạo, kiểm tra và vận hành task

Task script có thể được tạo qua UI hoặc CLI/API của InfluxDB 2.x. Các bước kiểm tra nên gồm:

1. Kiểm tra source bucket có dữ liệu trong range.
2. Chạy Flux script thủ công trên một time range nhỏ.
3. Xác nhận measurement, field, tag và timestamp trong bucket đích.
4. Tạo task với quyền đọc source và ghi destination phù hợp.
5. Kiểm tra lịch chạy, run duration, lỗi và số hàng được ghi.
6. Chạy thử backfill riêng trước khi raw hết retention.

Task có thể được xem và quản lý qua CLI/UI; dùng task run logs để xác định lần chạy thất bại hoặc bị trễ. Không chỉ dựa vào việc task tồn tại để kết luận rollup đã đầy đủ.

## 8. InfluxDB 3 Core: Downsampler plugin và database retention

InfluxDB 3 Core dùng kiến trúc khác 1.x/2.x; không có CQ InfluxQL kiểu 1.x hoặc Flux Task kiểu 2.x như cùng một cơ chế nội bộ. Tài liệu InfluxDB 3 Core cung cấp Downsampler plugin trong Processing Engine:

- Plugin hỗ trợ scheduled trigger để tổng hợp dữ liệu lịch sử theo lịch.
- Có trigger HTTP/on-demand cho backfill.
- Có thể cấu hình source measurement, target measurement, window, interval, calculations, field và tag filters.
- Bản ghi rollup có thể bổ sung metadata như record_count, time_from và time_to.

Ví dụ scheduled trigger theo tài liệu plugin:

```bash
influxdb3 create trigger \
  --database system_metrics \
  --path "gh:influxdata/downsampler/downsampler.py" \
  --trigger-spec "every:1h" \
  --trigger-arguments 'source_measurement=cpu,target_measurement=cpu_hourly,interval=1h,window=6h,calculations=avg,specific_fields=usage_user.usage_system.usage_idle' \
  cpu_hourly_downsample
```

Đây là plugin của Processing Engine, cần khởi chạy InfluxDB 3 Core với plugin directory/Processing Engine phù hợp. Không trình bày nó như tính năng CQ hay Flux Task mặc định của 1.x/2.x. Kiểm tra trạng thái hỗ trợ, trigger specification và phiên bản plugin trước khi triển khai.

Retention InfluxDB 3 Core cũng khác: database retention period được áp dụng ở query time; điểm hết hạn có thể không còn queryable dù việc xóa vật lý khỏi storage chưa hoàn tất. Giá trị retention 0 có nghĩa dữ liệu hết hạn ngay ở query time trong InfluxDB 3 Core, khác InfluxDB 1.x/2.x nơi duration 0 thường mang nghĩa retention vô hạn. Không bê nguyên cấu hình retention giữa các thế hệ.

## 9. Đọc dữ liệu từ nhiều tầng

### 9.1. Chọn tầng theo time range và độ phân giải cần thiết

Ứng dụng/dashboard nên chọn tầng theo time range:

| Time range | Tầng gợi ý | Lý do |
| --- | --- | --- |
| 15 phút gần nhất | Raw | Cần chi tiết và phát hiện spike |
| 24 giờ gần nhất | Raw hoặc 1 phút | Tùy mức chi tiết của biểu đồ |
| 30 ngày | 1 phút | Giảm số điểm scan |
| 6–18 tháng | 1 giờ | Đủ cho xu hướng dài hạn |
| Nhiều năm | 1 ngày | Phù hợp báo cáo tổng quan |

Không nên truy vấn raw nhiều năm rồi mới GROUP BY time() nếu đã có rollup tương ứng. Query raw dài hạn tốn I/O và CPU hơn, đồng thời có thể vượt giới hạn query. Ngược lại, không dùng rollup 1 giờ cho điều tra sự cố kéo dài 3 phút; rollup không chứa chi tiết đó.

### 9.2. Ghép tầng ở ranh giới thời gian

Nếu dashboard hiển thị 30 ngày gần nhất nhưng cần 10 phút cuối ở độ phân giải raw, phần truy vấn có thể chia thành hai khoảng không chồng lấp:

1. Raw: từ now()-10m đến now().
2. Rollup 1 phút: từ now()-30d đến now()-10m.

Điều kiện time range phải dùng cùng timezone và quy ước nửa mở để tránh trùng/mất điểm tại ranh giới. Nếu hai tầng dùng timestamp đại diện khác nhau (đầu cửa sổ so với cuối cửa sổ), cần chuẩn hóa trước khi nối kết quả.

### 9.3. Không cộng hai tầng đã bao phủ cùng một khoảng

Raw và rollup thường mô tả cùng một dữ liệu ở hai độ phân giải. Không cộng count hoặc sum của raw và rollup nếu hai khoảng thời gian chồng nhau; đó là đếm dữ liệu hai lần. Chọn một nguồn cho mỗi khoảng hoặc cắt time range sao cho không giao nhau.

## 10. Tính đúng đắn khi ghi lại rollup

### 10.1. Point identity và cập nhật kết quả

Trong InfluxDB, point được nhận diện bởi measurement, tag set và timestamp. Khi ghi lại cùng identity, field set mới được merge với field set đã có; field trùng tên được cập nhật bằng giá trị mới, còn field không xuất hiện trong write mới có thể vẫn tồn tại.

Vì vậy, một task resample phải ghi lại đầy đủ bộ field đã định nghĩa cho rollup. Nếu lần đầu ghi mean/min/max/count nhưng lần chạy sau chỉ ghi mean/count, min/max cũ có thể còn lại và tạo ra một point không nhất quán.

Nếu cần bỏ một field khỏi schema, hãy có migration rõ ràng: xóa khoảng rollup bị ảnh hưởng hoặc ghi sang measurement/version mới. Không trông chờ write thiếu field sẽ tự xóa field cũ.

### 10.2. Idempotency của backfill

Backfill an toàn khi cùng một khoảng đầu vào, cùng schema và cùng quy tắc window tạo ra cùng point identity. Các lần chạy lặp lại sẽ cập nhật đúng các điểm rollup tương ứng. Để đạt điều đó:

- Cố định start/stop, interval, offset và timezone.
- Dùng cùng tag dimensions và tên measurement/field.
- Ghi timestamp theo đầu cửa sổ thống nhất.
- Ghi lại toàn bộ field của rollup trong mỗi lần tính.
- Không dùng timestamp hiện tại làm timestamp rollup nếu muốn retry/backfill.

Nếu aggregation thay đổi (ví dụ từ mean đơn giản sang weighted mean), ghi rõ version schema hoặc rebuild khoảng lịch sử bị ảnh hưởng. Trộn hai công thức trong cùng field làm dữ liệu dài hạn mất ý nghĩa.

### 10.3. Late data và giới hạn thời gian raw

Raw retention phải dài hơn tổng thời gian cần để:

1. Chờ dữ liệu đến trễ.
2. Chạy task/CQ.
3. Phát hiện và xử lý lần chạy thất bại.
4. Backfill lại khoảng bị thiếu.

Nếu raw chỉ giữ 1 ngày nhưng task lỗi 3 ngày mới được phát hiện, dữ liệu để tái tạo rollup đã hết hạn. Chọn raw retention theo SLA khôi phục và lịch trực vận hành, không chỉ theo chi phí ổ đĩa.

### 10.4. Không xóa raw trước khi rollup được xác minh

Retention tự động không biết liệu CQ/task của bạn đã thành công hay chưa. Một cấu hình raw retention ngắn có thể xóa dữ liệu trước khi pipeline tổng hợp xong. Hãy tạo cảnh báo cho:

- Rollup không có điểm mới nhất trong ngưỡng dự kiến.
- Số cửa sổ rollup thấp bất thường so với số cửa sổ có dữ liệu.
- Task/CQ lỗi hoặc bị trễ.
- Raw sắp hết hạn nhưng khoảng tương ứng chưa có rollup.

Chỉ coi một tầng đã sẵn sàng khi kiểm tra được timestamp mới nhất, độ phủ cửa sổ và số mẫu hợp lệ.

## 11. Các bẫy thường gặp khi giảm độ phân giải

| Bẫy | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Mean của mean | Sai trọng số khi số mẫu mỗi cửa sổ khác nhau | Lưu sum/count và tính weighted mean |
| Chỉ lưu mean | Mất spike ngắn và cực trị | Lưu min/max hoặc histogram tùy use case |
| Lấy mean của counter | Không phản ánh lưu lượng/độ tăng | Tính delta/increase và xử lý reset |
| Bỏ tag cần phân tích | Không thể tách rollup theo site/device | Chốt group dimensions trước khi tạo tầng |
| Giữ tag ID duy nhất | Cardinality của rollup vẫn rất cao | Chỉ giữ tag phục vụ phân tích dài hạn |
| CQ basic không backfill | Khoảng lịch sử trước khi tạo CQ bị thiếu | Chạy INTO backfill có time range tường minh |
| Task không có offset | Bỏ sót dữ liệu edge đến trễ | Đặt offset/overlap theo SLA lateness |
| Raw hết hạn trước khi task chạy | Mất dữ liệu chưa tổng hợp | Chạy pipeline sớm và giữ raw đủ dài |
| Resample chỉ ghi một phần field | Field cũ còn sót, point không nhất quán | Ghi đủ field hoặc xóa/rebuild khoảng đó |
| Timestamp cửa sổ không thống nhất | Trùng hoặc lệch điểm giữa tầng | Chuẩn hóa start-of-window và offset |
| Ghép raw với rollup trùng time range | Đếm hai lần | Chia khoảng không giao nhau |
| Không theo dõi run logs | Không phát hiện task/CQ ngừng chạy | Theo dõi freshness, duration và số hàng |

## 12. Vận hành và kiểm tra chất lượng rollup

### 12.1. Các chỉ số vận hành cần theo dõi

Theo dõi ít nhất:

- **Freshness:** timestamp mới nhất ở từng tầng so với thời gian hiện tại.
- **Coverage:** số cửa sổ có kết quả so với số cửa sổ kỳ vọng có dữ liệu.
- **Sample count:** số mẫu gốc được tổng hợp; phát hiện mất dữ liệu hoặc thay đổi tần suất ingest.
- **Task/CQ health:** lần chạy gần nhất, duration, lỗi, độ trễ so với lịch.
- **Storage:** dung lượng raw/rollup, số series và tốc độ tăng theo ngày.
- **Backfill lag:** khoảng lịch sử chưa được tái tổng hợp.

Freshness một mình không đủ: task có thể tạo điểm mới nhất nhưng bỏ sót một khoảng cũ ở giữa. Coverage và count giúp phát hiện lỗ hổng dữ liệu.

### 12.2. Kiểm tra parity giữa raw và rollup

Trong một khoảng thử nghiệm còn đủ raw:

1. Tính mean/min/max/count trực tiếp từ raw.
2. Đọc rollup cùng khoảng và cùng tag dimensions.
3. So sánh timestamp cửa sổ và số lượng cửa sổ.
4. So mean theo weighted mean từ sum/count.
5. So min/max và kiểm tra count.
6. Thử cửa sổ không có điểm, late data và dữ liệu bị reset nếu là counter.

Sai số số thực nên dùng tolerance phù hợp với kiểu field và cách aggregate. Không làm tròn raw và rollup trước khi so sánh vì có thể che lỗi.

### 12.3. Lịch chạy và tài nguyên

Task/CQ càng thường xuyên và overlap càng dài thì càng đọc lại nhiều dữ liệu. Chọn lịch chạy sao cho:

- Task hoàn tất trước khi raw retention loại dữ liệu.
- Thời gian chạy bình thường nhỏ hơn chu kỳ chạy.
- Backfill có giới hạn batch và không cạnh tranh quá mức với ingest.
- Có khoảng thời gian dự phòng cho retry và phục hồi.

Nếu task mỗi giờ thường mất 70 phút, lịch đã không ổn định dù không có lỗi cú pháp. Giảm lượng dữ liệu mỗi lần, tối ưu filter, chia batch backfill hoặc tăng tài nguyên phù hợp.

## 13. Backfill thủ công trong InfluxDB 2.x

Task định kỳ phù hợp với dữ liệu mới; khi cần tổng hợp một khoảng lịch sử cũ, chạy Flux script với start/stop cố định rồi ghi sang bucket rollup. Ví dụ minh họa:

```flux
from(bucket: "raw-7d")
    |> range(
        start: 2026-12-01T00:00:00Z,
        stop: 2026-12-02T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
    )
    |> map(fn: (r) => ({
        r with
        _measurement: "sensor_1m",
        _field: "temperature_mean",
    }))
    |> to(bucket: "rollup-90d", org: "ops")
```

Backfill phải dùng cùng window, timestamp alignment, tag dimensions và field schema với task realtime. Chạy theo ngày/tuần hoặc batch vừa đủ để dễ retry; ghi lại khoảng đã xử lý và so sánh số cửa sổ trước khi cho raw hết hạn. Đoạn Flux ở trên minh họa backfill cho schema mean-only; nếu bucket đích lưu mean/min/max/sum/count, chạy lại đầy đủ các nhánh như mục 7.3 để tránh để sót field cũ.
## 14. Bài lab: xây pipeline raw → phút → giờ

Lab dùng InfluxDB OSS 2.x trong môi trường thử nghiệm. Giả sử organization là ops; tạo bucket raw-7d, rollup-90d và rollup-2y với retention tương ứng. Không dùng dữ liệu production để thử backfill hoặc thay đổi retention.

### Bước 1 — Ghi dữ liệu raw

Ghi dữ liệu line protocol có tag site/device_id và field temperature_c mỗi 10 giây. Giữ timestamp cố định để có thể chạy lại cùng fixture. Query raw và xác nhận số mẫu, time range và tag dimensions.

### Bước 2 — Kiểm tra phép aggregate thủ công

Chạy Flux query trên một khoảng 10 phút, dùng aggregateWindow với every 1m và fn mean. Đối chiếu số cửa sổ với số phút có dữ liệu. Thử thêm min, max, sum và count để xác nhận thống kê mong muốn.

### Bước 3 — Tạo task phút

Tạo task tương tự mục 7.2 hoặc 7.3. Đặt offset theo độ trễ thực tế của nguồn; ban đầu có thể dùng 5 phút trong fixture. Chờ task chạy và query bucket rollup-90d. Kiểm tra timestamp ở đầu cửa sổ, field name và tag.

### Bước 4 — Mô phỏng dữ liệu đến trễ

Ghi bổ sung một point có timestamp thuộc phút đã tổng hợp. Chờ task có overlap chạy lại hoặc chạy backfill thủ công. Xác nhận điểm rollup tương ứng được cập nhật; kiểm tra cả mean, min, max, sum và count nếu đã lưu.

### Bước 5 — Tạo tầng giờ

Đọc rollup phút, tổng hợp sum/count/min/max theo cửa sổ 1 giờ. Tính mean giờ bằng tổng sum chia tổng count. So sánh với phép tính trực tiếp từ raw trong cùng giờ; hai kết quả phải khớp trong tolerance đã chọn.

### Bước 6 — Thử retention và backfill

Trong bucket thử nghiệm, đặt retention raw ngắn hơn thời gian lưu rollup. Xác nhận rollup vẫn tồn tại sau khi raw hết hạn. Thử tạo một khoảng rollup bị thiếu và chạy backfill trước khi raw hết hạn; ghi lại cách phát hiện khoảng thiếu.

### Bước 7 — Báo cáo parity

Lập bảng cho mỗi tầng:

| Tầng | Số cửa sổ kỳ vọng | Số cửa sổ thực tế | Mean khớp raw? | Min/max khớp? | Count đủ? |
| --- | ---: | ---: | --- | --- | --- |
| 1 phút |  |  |  |  |  |
| 1 giờ |  |  |  |  |  |

Không đánh dấu PASS chỉ vì số điểm bằng nhau. Cần so tag dimensions, timestamp, giá trị thống kê và số mẫu gốc.

## 15. Checklist thiết kế và triển khai

- [ ] Xác định mục tiêu truy vấn và độ phân giải cần giữ ở từng tầng.
- [ ] Chọn raw retention đủ dài cho lateness, lịch chạy, retry và backfill.
- [ ] Chọn aggregation phù hợp với gauge, counter, event hoặc histogram.
- [ ] Lưu sum/count nếu cần tính mean chính xác qua nhiều tầng.
- [ ] Lưu min/max nếu cần phát hiện spike; không chỉ giữ mean.
- [ ] Chốt tag dimensions của rollup và loại tag cardinality không cần thiết.
- [ ] Chuẩn hóa timestamp tại đầu cửa sổ, timezone và offset.
- [ ] Với InfluxDB 1.x, cấu hình RP và CQ đúng source/destination RP.
- [ ] Với InfluxDB 2.x, cấu hình source/destination bucket, task every/offset và range overlap.
- [ ] Với InfluxDB 3 Core, xác nhận Processing Engine/Downsampler plugin và retention semantics.
- [ ] Backfill lịch sử trước khi raw hết hạn.
- [ ] Resample phải ghi lại toàn bộ field của schema rollup.
- [ ] Theo dõi freshness, coverage, count, task/CQ health và dung lượng.
- [ ] Đối chiếu raw và rollup định kỳ bằng cùng time range và tag dimensions.

## 16. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 1 OSS — Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/): thiết kế raw/rollup, retention policy và continuous query.
2. [InfluxDB 1 OSS — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/): CQ basic/advanced, RESAMPLE, EVERY, FOR, tag preservation, backfill và time boundaries.
3. [InfluxDB 2 OSS — Downsample data with a task](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/): task downsampling, source/destination bucket, aggregateWindow và late data offset.
4. [InfluxDB 2 OSS — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/): task options, schedule, range, transformation và to().
5. [InfluxDB 3 Core — Downsampler plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/): scheduled trigger, on-demand backfill, calculations và metadata của rollup.
6. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/): database retention period và query-time enforcement.

**Ghi nhớ:** Nhiều tầng lưu trữ chỉ đáng tin cậy khi mỗi tầng có độ phân giải, retention, schema và thống kê được định nghĩa rõ. InfluxDB 1.x dùng RP + CQ; InfluxDB 2.x dùng bucket + Flux Task; InfluxDB 3 Core có thể dùng Downsampler plugin/trigger. Chọn thống kê có thể kết hợp (đặc biệt sum/count cho mean), căn timestamp thống nhất, cho phép tính lại cửa sổ có late data và chỉ để raw hết hạn sau khi rollup đã được xác minh.