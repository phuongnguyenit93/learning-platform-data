# Window frame, trung bình trượt và tổng tích lũy

> **Chương:** SQL thời gian (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp và các thế hệ InfluxDB; thu thập bằng Telegraf, lưu giữ dữ liệu, cảnh báo và tối ưu vận hành.

## 1. Window function giữ từng hàng và bổ sung phép tính theo chuỗi

Trong InfluxDB 3 Core SQL, window function tính toán trên một tập hợp hàng có liên quan với hàng hiện tại nhưng vẫn giữ từng hàng trong kết quả. Đây là điểm khác biệt với aggregate thông thường có `GROUP BY`: aggregate gộp nhiều hàng thành một hàng cho mỗi nhóm, còn window function trả lại từng timestamp cùng giá trị được tính trên một cửa sổ liên quan.

Ví dụ sensor ghi nhiệt độ theo giờ. Ta muốn hiển thị từng phép đo cùng nhiệt độ trung bình của phòng, trung bình trượt ba giờ và tổng số sự kiện tích lũy đến thời điểm đó. Các phép tính này đều cần nhìn nhiều hàng, nhưng vẫn cần giữ timestamp gốc để vẽ biểu đồ.

| time | room | temp | avg_room_temp |
| --- | --- | ---: | ---: |
| 08:00 | kitchen | 21.0 | 22.0 |
| 09:00 | kitchen | 23.0 | 22.0 |
| 10:00 | kitchen | 22.0 | 22.0 |

Mỗi hàng vẫn là một quan sát. Cột `avg_room_temp` được tính trên partition `kitchen`.

```mermaid
flowchart TD
    A["Các hàng time-series"] --> B["PARTITION BY: chia theo series"]
    B --> C["ORDER BY: sắp thứ tự trong series"]
    C --> D["Frame: chọn các hàng liên quan"]
    D --> E["AVG / SUM / COUNT ... OVER"]
    E --> F["Mỗi hàng giữ nguyên + cột tính toán"]
```

Một window specification thường có ba phần:

```sql
function(expression) OVER (
  PARTITION BY series_key
  ORDER BY time
  frame_clause
)
```

- `PARTITION BY` chia dữ liệu thành các chuỗi độc lập, ví dụ mỗi host hoặc device.
- `ORDER BY` xác định thứ tự xử lý hàng trong mỗi chuỗi.
- `frame_clause` xác định tập hàng mà hàm được phép đọc khi tính cho hàng hiện tại.

InfluxDB 3 Core SQL dựa trên Apache Arrow DataFusion. Các ví dụ trong bài dùng cú pháp SQL window được tài liệu InfluxDB 3 Core hỗ trợ. <sup>[1], [2]</sup>

## 2. PARTITION BY, ORDER BY và thứ tự kết quả

### 2.1. PARTITION BY giữ các series độc lập

Giả sử bảng `host_metrics` chứa CPU của nhiều máy. Nếu tính trung bình trượt riêng từng host:

```sql
SELECT
  time,
  host,
  cpu_percent,
  AVG(cpu_percent) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
  ) AS cpu_avg_3_samples
FROM host_metrics
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY host, time;
```

`PARTITION BY host` tạo một partition cho mỗi host. Giá trị của `app01` không được dùng để tính trung bình cho `app02`. Nếu dữ liệu còn phân biệt theo site/device, đưa các chiều đó vào partition:

```sql
PARTITION BY site, device
```

Chỉ đưa các tag định danh chuỗi vào partition. Nếu partition thiếu `device`, các cảm biến khác nhau có thể bị trộn; nếu thêm một chiều không cần thiết, số partition tăng và mỗi partition có ít hàng hơn.

### 2.2. ORDER BY bên trong OVER không phải ORDER BY cuối query

`ORDER BY time` bên trong `OVER` xác định thứ tự mà window function sử dụng. `ORDER BY host, time` ở cuối câu query chỉ quyết định thứ tự các hàng trả về cho client.

Không có `ORDER BY` ở cuối query thì không nên giả định result set sẽ được hiển thị theo thời gian chỉ vì window specification đã sắp xếp dữ liệu.

### 2.3. Thời điểm trùng nhau

Nếu nhiều hàng trong cùng partition có cùng timestamp, cần xác định chúng là các quan sát đồng thời hay cần một thứ tự phụ. Với frame `ROWS`, kết quả phụ thuộc vị trí hàng, vì vậy nên có thêm cột tie-breaker ổn định trong `ORDER BY` nếu schema có, chẳng hạn sequence/event ID. Với frame `RANGE` theo timestamp, các hàng có cùng giá trị ORDER BY là peers và cùng nằm trong ranh giới thời gian đó; `RANGE` có offset bắt buộc chỉ dùng đúng một cột ORDER BY.

## 3. Window frame là gì?

Partition xác định toàn bộ chuỗi; frame xác định **một phần của partition** dùng để tính giá trị cho từng hàng. Khi hàng hiện tại di chuyển theo thời gian, frame cũng di chuyển theo.

Ví dụ với các hàng:

| Row | time | value |
| ---: | --- | ---: |
| 1 | 10:00 | 10 |
| 2 | 10:01 | 20 |
| 3 | 10:02 | 30 |
| 4 | 10:03 | 40 |
| 5 | 10:04 | 50 |

Ở hàng 4:

- `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` lấy hàng 2, 3, 4.
- `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` lấy hàng 1, 2, 3, 4.
- `ROWS BETWEEN CURRENT ROW AND 1 FOLLOWING` lấy hàng 4 và 5.

### 3.1. Các ranh giới frame

| Ranh giới | Ý nghĩa |
| --- | --- |
| `UNBOUNDED PRECEDING` | Bắt đầu từ hàng đầu tiên của partition |
| `n PRECEDING` | Bắt đầu hoặc kết thúc tại n đơn vị frame trước hàng hiện tại |
| `CURRENT ROW` | Hàng hiện tại hoặc peer group hiện tại tùy frame unit |
| `n FOLLOWING` | n đơn vị frame sau hàng hiện tại |
| `UNBOUNDED FOLLOWING` | Kết thúc tại hàng cuối partition |

Có thể viết:

```sql
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
```

Offset phải không âm. Ranh giới frame cần được đặt theo đúng thứ tự logic; ví dụ frame bắt đầu từ hàng sau hiện tại và kết thúc ở hàng trước hiện tại không tạo thành một frame hợp lệ.

### 3.2. Ba frame unit: ROWS, RANGE và GROUPS

| Frame unit | Đơn vị dịch chuyển | Dùng khi |
| --- | --- | --- |
| `ROWS` | Vị trí hàng | Muốn lấy đúng N quan sát gần nhất |
| `RANGE` | Khoảng giá trị của cột ORDER BY | Muốn lấy dữ liệu trong một khoảng thời gian thực |
| `GROUPS` | Nhóm peer có cùng giá trị ORDER BY | Muốn dịch chuyển theo nhóm giá trị trùng nhau |

### 3.3. ROWS: đếm số hàng, không đếm thời gian

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` lấy tối đa ba hàng: hai hàng trước và hàng hiện tại. Nếu dữ liệu đến mỗi phút đều đặn, đó có thể tương ứng ba phút quan sát; nếu dữ liệu mất mẫu hoặc đến không đều, nó vẫn chỉ là ba hàng.

Ví dụ:

```sql
AVG(temp) OVER (
  PARTITION BY room
  ORDER BY time
  ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
```

Frame này phù hợp với rolling average theo số mẫu. Nó không bảo đảm bao phủ đúng một khoảng thời gian như 15 phút.

### 3.4. RANGE: đếm theo giá trị thời gian

`RANGE` chọn các hàng có giá trị ORDER BY nằm trong khoảng so với hàng hiện tại. Với dữ liệu chuỗi thời gian, có thể dùng interval:

```sql
AVG(temp) OVER (
  PARTITION BY room
  ORDER BY time
  RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
)
```

Frame gồm các hàng có timestamp từ 15 phút trước đến timestamp hiện tại, bao gồm cả hai biên theo semantics của frame. Nếu sensor gửi mẫu không đều, mỗi hàng vẫn được tính trên khoảng thời gian thực 15 phút, không phụ thuộc số lượng mẫu trong khoảng đó.

Khi dùng `RANGE` với offset, phải có `ORDER BY` gồm **đúng một cột**. Với offset kiểu interval, cột đó phải là `time` hoặc kiểu timestamp. Không viết `ORDER BY host, time` trong frame RANGE có offset; hãy đưa host vào `PARTITION BY`.

### 3.5. GROUPS: đếm peer groups

Các hàng có cùng giá trị trên tất cả cột `ORDER BY` tạo thành một peer group. `GROUPS 1 PRECEDING` lấy peer group hiện tại và peer group ngay trước nó. Frame unit này hữu ích khi dữ liệu có nhiều hàng cùng timestamp hoặc khi thứ tự phân nhóm có ý nghĩa, nhưng với rolling time-series thông thường, `ROWS` và `RANGE` thường trực quan hơn.

## 4. Trung bình trượt theo số mẫu: ROWS

Moving average làm mượt dao động ngắn hạn bằng cách tính trung bình trên một frame dịch chuyển. Mỗi hàng vẫn giữ giá trị gốc và nhận thêm một cột trung bình trượt.

### 4.1. Trung bình ba quan sát gần nhất

```sql
SELECT
  time,
  device,
  temperature_c,
  AVG(temperature_c) OVER (
    PARTITION BY device
    ORDER BY time
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
  ) AS temp_avg_3_samples
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY device, time;
```

Giả sử các giá trị của một device là 20, 22, 24, 23, 25:

| Hàng | Giá trị gốc | Frame | Trung bình |
| ---: | ---: | --- | ---: |
| 1 | 20 | [20] | 20.00 |
| 2 | 22 | [20, 22] | 21.00 |
| 3 | 24 | [20, 22, 24] | 22.00 |
| 4 | 23 | [22, 24, 23] | 23.00 |
| 5 | 25 | [24, 23, 25] | 24.00 |

Ở đầu partition, frame chưa đủ ba hàng nên AVG tính trên những hàng hiện có. SQL không tự tạo hàng giả để đủ số mẫu.

### 4.2. Tại sao 2 PRECEDING tạo cửa sổ ba hàng?

Frame có cả hàng hiện tại. Vì vậy:

- `1 PRECEDING` + `CURRENT ROW` = tối đa 2 hàng.
- `2 PRECEDING` + `CURRENT ROW` = tối đa 3 hàng.
- `4 PRECEDING` + `CURRENT ROW` = tối đa 5 hàng.

Đây là lỗi off-by-one thường gặp khi đặt cửa sổ moving average.

### 4.3. Moving average không đều về thời gian

Nếu một sensor gửi lúc 10:00, 10:02 và 10:30, frame ba hàng sẽ lấy cả ba điểm dù khoảng cách thời gian không đều. Nếu mục tiêu là trung bình trong 15 phút gần nhất, hãy dùng `RANGE` với interval thay vì `ROWS`.

## 5. Trung bình trượt theo thời gian thực: RANGE

Với chuỗi không đều, câu hỏi thường là “trung bình trong 15 phút gần nhất” thay vì “trung bình ba hàng gần nhất”. Dùng `RANGE BETWEEN INTERVAL ... PRECEDING AND CURRENT ROW`:

```sql
SELECT
  time,
  room,
  temp,
  AVG(temp) OVER (
    PARTITION BY room
    ORDER BY time
    RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
  ) AS temp_avg_15m
FROM home
WHERE time >= now() - INTERVAL '2 hours'
ORDER BY room, time;
```

Ở mỗi hàng, frame bao gồm các quan sát của cùng room trong khoảng 15 phút trước đó đến hiện tại. Nếu một sensor gửi 2 mẫu trong 15 phút, AVG dùng 2 mẫu; nếu gửi 15 mẫu, AVG dùng 15 mẫu. Đây là trung bình theo các điểm quan sát nằm trong khoảng thời gian, không phải trung bình có trọng số theo thời lượng.

### 5.1. Ví dụ chuỗi gửi không đều

| time | temp |
| --- | ---: |
| 10:00 | 20 |
| 10:04 | 22 |
| 10:13 | 26 |
| 10:20 | 24 |

Tại 10:13, frame 15 phút chứa các điểm 10:00, 10:04 và 10:13:

\[
AVG = \frac{20+22+26}{3}=22.67
\]

Tại 10:20, frame bắt đầu từ 10:05 nên điểm 10:00 bị loại; frame chứa 10:13 và 10:20:

\[
AVG = \frac{26+24}{2}=25
\]

Điểm 10:00 không còn thuộc khoảng 15 phút gần nhất ở thời điểm 10:20.

### 5.2. RANGE không tạo timestamp bị thiếu

`RANGE` chỉ chọn các hàng hiện có dựa trên giá trị ORDER BY. Nó không tạo bucket, không chèn hàng cho phút không có phép đo và không điền null. Nếu không có hàng tại 10:10, query không tự sinh một hàng 10:10 chỉ vì frame là 15 phút.

Nếu cần chuỗi theo cadence cố định, phải tạo time grid hoặc resample ở bước khác trước khi áp dụng window function. Đừng nhầm moving average theo thời gian với hàm tạo bucket.

### 5.3. RANGE và timestamp trùng nhau

Với `ORDER BY time`, các hàng có cùng timestamp là peers. Chúng cùng thỏa điều kiện ranh giới RANGE tại timestamp đó. Nếu cần mỗi thiết bị độc lập, dùng `PARTITION BY device`; nếu có nhiều phép đo đồng thời trong cùng thiết bị, cần xác định chúng thuộc cùng frame hay phải phân biệt bằng một mô hình dữ liệu khác.

`RANGE` có offset bắt buộc một cột ORDER BY. Không thêm cột phụ để phá tie; nếu cần thứ tự từng hàng, cân nhắc `ROWS` với một thứ tự xác định.

## 6. Tổng tích lũy: cumulative sum

Tổng tích lũy cộng dồn giá trị từ đầu partition tới hàng hiện tại. Đây là cách tính tổng số request, event hoặc lượng dữ liệu đã phát sinh theo thời gian.

### 6.1. Cumulative sum theo host

```sql
SELECT
  time,
  host,
  request_delta,
  SUM(request_delta) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS requests_cumulative
FROM request_events
WHERE time >= now() - INTERVAL '1 day'
ORDER BY host, time;
```

Frame bắt đầu ở hàng đầu tiên của partition và kết thúc ở hàng hiện tại. Với mỗi host, tổng được tính lại độc lập:

| time | host | request_delta | requests_cumulative |
| --- | --- | ---: | ---: |
| 10:00 | app01 | 5 | 5 |
| 10:01 | app01 | 3 | 8 |
| 10:02 | app01 | 7 | 15 |
| 10:00 | app02 | 2 | 2 |
| 10:01 | app02 | 4 | 6 |

Tổng của `app02` bắt đầu lại ở 2 vì nó là partition khác.

### 6.2. Ý nghĩa của UNBOUNDED PRECEDING

`UNBOUNDED PRECEDING` đặt đầu frame ở hàng đầu tiên trong partition. Kết hợp với `CURRENT ROW` tạo running total:

```sql
SUM(value) OVER (
  PARTITION BY device
  ORDER BY time
  ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

Nếu thay bằng `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`, kết quả chỉ là tổng ba hàng gần nhất, không phải cumulative sum.

### 6.3. Cumulative sum reset theo partition và query range

Tổng tích lũy ở ví dụ trên bắt đầu từ hàng đầu tiên **được đưa vào partition sau WHERE**. Nếu query chỉ lấy 24 giờ gần nhất, tổng sẽ bắt đầu từ ngày hôm đó, không phải từ khi hệ thống được triển khai.

Muốn tổng từ đầu ca/ngày/tháng, phải đưa đúng lịch sử vào input và xác định partition reset theo kỳ. Có thể thêm biểu thức kỳ vào `PARTITION BY` khi SQL engine hỗ trợ biểu thức đó, hoặc tính theo từng khoảng bằng subquery/CTE.

### 6.4. Đừng cộng dồn counter đã là tổng tích lũy

Nếu field `requests_total` vốn là counter tích lũy do ứng dụng phát ra, dùng `SUM(requests_total) OVER (...)` sẽ cộng các snapshot của cùng một counter, dẫn tới số lớn sai nghĩa. Muốn tổng request mới phát sinh, cần tính delta giữa các snapshot (và xử lý reset/wrap) trước, rồi mới cumulative sum trên delta.

Phân biệt:

- `request_delta`: số request tăng thêm trong khoảng; có thể cộng dồn.
- `requests_total`: giá trị counter hiện tại; thường lấy snapshot mới nhất hoặc tính chênh lệch giữa các snapshot.

## 7. Kết hợp moving average và cumulative sum trong một query

Một truy vấn có thể tính nhiều window function trên cùng partition/order:

```sql
SELECT
  time,
  host,
  cpu_percent,
  AVG(cpu_percent) OVER (
    PARTITION BY host
    ORDER BY time
    RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
  ) AS cpu_avg_15m,
  MAX(cpu_percent) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
  ) AS cpu_peak_last_5_samples,
  SUM(request_delta) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS requests_total_in_range
FROM host_metrics
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY host, time;
```

Mỗi cột có frame riêng:

- `cpu_avg_15m` là trung bình theo khoảng thời gian thực.
- `cpu_peak_last_5_samples` là max của tối đa năm hàng gần nhất.
- `requests_total_in_range` là tổng cộng dồn từ đầu range đang truy vấn.

Không cần GROUP BY để gộp các timestamp. Các hàng gốc vẫn tồn tại cùng các cột tính toán mới.

## 8. WHERE, lịch sử đầu vào và frame ở biên

SQL áp dụng điều kiện `WHERE` trước khi tính window function. Điều này có hệ quả quan trọng: nếu query chỉ đọc một giờ gần nhất, moving average 15 phút tại hàng đầu tiên không thể sử dụng các điểm xảy ra trước giờ đó.

### 8.1. Vấn đề thiếu lookback

Giả sử dashboard chỉ muốn hiển thị 10:00–11:00, nhưng moving average cần 15 phút lịch sử. Nếu input bắt đầu đúng 10:00, giá trị trung bình tại 10:00 chỉ tính trên những hàng từ 10:00 trở đi; frame không thể nhìn ra 09:45–09:59 vì các hàng đó đã bị WHERE loại.

### 8.2. Dùng CTE để đọc thêm lookback rồi lọc output

```sql
WITH source_data AS (
  SELECT
    time,
    host,
    cpu_percent
  FROM host_metrics
  WHERE time >= now() - INTERVAL '75 minutes'
    AND time < now()
),
windowed AS (
  SELECT
    time,
    host,
    cpu_percent,
    AVG(cpu_percent) OVER (
      PARTITION BY host
      ORDER BY time
      RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
    ) AS cpu_avg_15m
  FROM source_data
)
SELECT
  time,
  host,
  cpu_percent,
  cpu_avg_15m
FROM windowed
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY host, time;
```

CTE `source_data` lấy thêm 15 phút dữ liệu trước mốc hiển thị. CTE `windowed` tính trung bình trên toàn input đã mở rộng. Query ngoài cùng mới cắt kết quả về một giờ cần hiển thị. Như vậy, hàng đầu tiên trong output có thể dùng các điểm trước mốc hiển thị để tính frame.

Với cumulative sum, cách mở rộng input còn quan trọng hơn: tổng tích lũy chỉ đúng từ đầu lịch sử mà query đã đọc. Nếu cần tổng từ đầu ngày hoặc đầu ca, input phải bao phủ từ thời điểm reset đó.

## 9. NULL và frame không đủ số hàng

### 9.1. AVG và SUM xử lý null

Các aggregate SQL như `AVG` và `SUM` bỏ qua giá trị null trong frame:

- `AVG(value)` tính trung bình trên các giá trị non-null.
- `SUM(value)` cộng các giá trị non-null.
- `COUNT(value)` đếm các giá trị non-null.
- `COUNT(*)` đếm số hàng trong frame, kể cả hàng có cột value null.

Nếu frame không có giá trị non-null, `AVG`/`SUM` trả null; `COUNT(value)` trả 0. Đừng thay null bằng 0 trước khi moving average nếu zero không phải quan sát thật, vì điều đó làm thay đổi mẫu số và hạ trung bình giả tạo.

### 9.2. Frame ở đầu partition

Ở những hàng đầu tiên, frame có thể chưa đủ kích thước:

- Với `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`, hàng đầu chỉ có một hàng; hàng thứ hai có hai hàng; từ hàng thứ ba mới có tối đa ba hàng.
- Với `RANGE INTERVAL '15 minutes' PRECEDING`, hàng đầu chỉ dùng các điểm có sẵn trong 15 phút trước nó. Nếu partition không có lịch sử trước đó, frame nhỏ hơn mong muốn.

Nếu dashboard yêu cầu “chỉ hiển thị moving average khi đủ 3 mẫu”, cần thêm điều kiện đếm mẫu, ví dụ tính `COUNT(value) OVER (...)` với cùng frame và chỉ hiển thị kết quả khi count đạt ngưỡng. Không tự điền số để làm frame có vẻ đủ.

### 9.3. CURRENT ROW, peers và timestamp trùng

Trong `RANGE` và `GROUPS`, `CURRENT ROW` liên quan đến peer group có cùng giá trị ORDER BY. Với `ORDER BY time`, các hàng cùng timestamp được xem là peers; chúng có thể cùng tham gia frame hiện tại.

Với `ROWS`, `CURRENT ROW` là vị trí hàng cụ thể. Nếu hai hàng cùng timestamp trong một partition, hãy bổ sung một tie-breaker ổn định vào ORDER BY để kết quả không phụ thuộc thứ tự không xác định. Với RANGE có offset, ORDER BY chỉ được có một cột nên hãy dùng partition key để tách series, hoặc xử lý duplicate timestamp trước.

## 10. Frame có FOLLOWING và cửa sổ nhìn về tương lai

Frame không bắt buộc chỉ nhìn quá khứ. Ví dụ:

```sql
AVG(temp) OVER (
  PARTITION BY room
  ORDER BY time
  ROWS BETWEEN 2 PRECEDING AND 1 FOLLOWING
)
```

Frame này dùng hai hàng trước, hàng hiện tại và một hàng sau. Nó có thể hữu ích cho phân tích offline, làm mượt dữ liệu lịch sử hoặc kiểm tra chất lượng sau khi toàn bộ khoảng dữ liệu đã có.

Nhưng hàng `FOLLOWING` cần dữ liệu tương lai so với hàng hiện tại. Với dashboard hoặc alert cần phản hồi ngay, phép tính sẽ phải chờ hàng tương lai xuất hiện hoặc sẽ không có đủ frame. Vì vậy:

- Moving average dùng cho cảnh báo thời gian thực thường kết thúc ở `CURRENT ROW`.
- Dùng `FOLLOWING` cho báo cáo phân tích đã hoàn tất hoặc tác vụ có độ trễ chấp nhận được.
- Không nhầm frame nhìn về tương lai với dự báo; nó sử dụng quan sát đã có sau thời điểm hàng hiện tại.

## 11. Đặt tên và tái sử dụng window specification

Khi nhiều hàm dùng cùng partition/order, có thể định nghĩa một window alias bằng mệnh đề `WINDOW`:

```sql
SELECT
  time,
  host,
  cpu_percent,
  AVG(cpu_percent) OVER recent_rows AS cpu_avg_5_samples,
  MAX(cpu_percent) OVER recent_rows AS cpu_max_5_samples
FROM host_metrics
WHERE time >= now() - INTERVAL '1 hour'
WINDOW recent_rows AS (
  PARTITION BY host
  ORDER BY time
  ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
)
ORDER BY host, time;
```

`recent_rows` giúp các biểu thức dùng chung một định nghĩa frame. Mỗi hàng lấy tối đa năm quan sát gần nhất. Nếu một hàm cần frame khác, khai báo một window alias khác hoặc viết `OVER` riêng.

## 12. Tính delta từ counter trước khi cộng dồn

Một số thiết bị xuất metric dạng counter tích lũy, ví dụ `requests_total`. Để tính lượng request phát sinh giữa hai lần đọc, dùng `LAG()` lấy snapshot trước:

```sql
WITH readings AS (
  SELECT
    time,
    host,
    requests_total,
    LAG(requests_total) OVER (
      PARTITION BY host
      ORDER BY time
    ) AS previous_total
  FROM host_counter
  WHERE time >= now() - INTERVAL '24 hours'
)
SELECT
  time,
  host,
  requests_total,
  previous_total,
  CASE
    WHEN previous_total IS NULL THEN NULL
    WHEN requests_total >= previous_total
      THEN requests_total - previous_total
    ELSE NULL
  END AS request_delta
FROM readings
ORDER BY host, time;
```

Ví dụ trên để null khi counter giảm, vì có thể đã reset hoặc wrap. Không tự coi counter giảm là delta âm hợp lệ. Tùy thiết bị, cần quy tắc xử lý reset riêng.

Điều kiện `WHERE time >= ...` được áp dụng trước `LAG()`. Vì vậy, hàng đầu tiên trong range không có snapshot trước đó trong input và `previous_total` sẽ null. Nếu cần tính delta cho chính hàng đầu tiên đang hiển thị, hãy đọc thêm ít nhất một snapshot trước mốc hiển thị trong CTE, tính LAG trên input mở rộng rồi lọc output ở query ngoài — cùng nguyên tắc lookback như moving average.

Sau khi có `request_delta` đã kiểm tra, mới tính tổng tích lũy:

```sql
WITH deltas AS (
  SELECT
    time,
    host,
    request_delta
  FROM request_deltas
)
SELECT
  time,
  host,
  request_delta,
  SUM(request_delta) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS requests_since_range_start
FROM deltas
ORDER BY host, time;
```

Hai bước này có thể gộp bằng CTE/subquery trong cùng query nếu schema và quy tắc reset đã rõ. Mục tiêu là cộng dồn **mức tăng**, không cộng dồn các snapshot counter lặp lại.

## 13. Hiệu năng và phạm vi truy vấn

Window function cần xác định partition, thứ tự và frame. Với dữ liệu lớn, bước sắp xếp trong từng partition và lượng lịch sử phải đọc có thể chi phối chi phí query.

### 13.1. Giới hạn time range trước khi tính window

Đưa predicate thời gian và điều kiện tag có chọn lọc vào input để giảm số hàng phải xử lý. Nếu cần lookback, chỉ mở rộng đúng bằng độ dài frame cần thiết, sau đó lọc output ở query ngoài. Không đọc toàn bộ retention chỉ để tính một moving average 15 phút.

### 13.2. Chọn partition vừa đủ

- Partition theo tag định danh series như host/device/site để không trộn dữ liệu.
- Tránh thêm các chiều không cần thiết vào partition vì chúng có thể tạo nhiều partition rất nhỏ.
- Không bỏ dimension cần thiết chỉ để giảm partition; việc đó có thể làm kết quả gộp nhiều thiết bị.

### 13.3. Chọn frame phù hợp

- Dùng `ROWS` cho số mẫu cố định; không cần diễn giải cadence thành thời gian nếu dữ liệu đến không đều.
- Dùng `RANGE` cho thời lượng thực; nhớ điều kiện một cột ORDER BY với offset.
- Dùng frame hữu hạn cho moving window; dùng `UNBOUNDED PRECEDING` khi thật sự cần tổng từ đầu partition.
- Không dùng `FOLLOWING` trong alert tức thời nếu không chấp nhận chờ dữ liệu tương lai.

### 13.4. Tái sử dụng window specification

Nếu nhiều hàm có cùng partition, order và frame, khai báo một alias bằng `WINDOW` để query dễ đọc và tránh sai lệch giữa các biểu thức. Đây là lợi ích rõ về tính nhất quán; không mặc định rằng alias luôn khiến engine chỉ thực hiện một lần sort hoặc một lần tính toán.

Đo query trên workload đại diện: số host, số point mỗi partition, độ dài range, tần suất sample và số window expression. Dùng profile/metrics của phiên bản InfluxDB triển khai để xác định chi phí thực tế.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Moving average có vẻ trộn nhiều host | Thiếu host trong `PARTITION BY` | Partition theo host/device/site đúng series |
| Trung bình ba phút không tương ứng 3 phút | Dùng `ROWS` trên dữ liệu không đều | Dùng `RANGE INTERVAL` nếu yêu cầu là thời lượng thực |
| `RANGE` báo lỗi ORDER BY | Có nhiều hơn một cột ORDER BY hoặc cột không phải timestamp khi dùng interval | Dùng đúng một cột time; đưa dimension vào PARTITION BY |
| Moving average đầu khoảng thấp hoặc thiếu lịch sử | `WHERE` cắt mất lookback trước mốc hiển thị | Mở rộng input bằng CTE/subquery, lọc output ở query ngoài |
| Cumulative sum bắt đầu từ 0 mỗi lần chạy | Input chỉ chứa range hiện tại | Đọc từ mốc reset cần thiết hoặc xác định rõ tổng chỉ trong range |
| Tổng tích lũy lớn bất thường | Đang SUM counter snapshot vốn đã tích lũy | Tính delta giữa các snapshot, xử lý reset rồi mới cộng dồn |
| Kết quả thay đổi khi timestamp trùng | `ROWS` thiếu tie-breaker ổn định | Bổ sung thứ tự phụ duy nhất nếu schema có |
| Window output không theo thứ tự mong muốn | Chỉ có ORDER BY trong OVER | Thêm ORDER BY cuối query |
| Moving average không đủ số mẫu ở đầu chuỗi | Frame chưa đủ hàng hoặc thiếu lookback | Kiểm tra COUNT trong cùng frame và quyết định có hiển thị hay không |
| Alert chậm khi dùng FOLLOWING | Frame cần hàng tương lai | Dùng frame kết thúc CURRENT ROW cho tính toán causal |
| Hàng bị thiếu nhưng query không tạo hàng mới | Window frame chỉ tính trên rows có sẵn | Tạo time grid/resample riêng nếu cần cadence đầy đủ |
| Null làm average thay đổi | AVG bỏ qua null, số mẫu thực ít hơn dự kiến | Kiểm tra COUNT(value) cùng frame; không tự thay null bằng zero |

## 15. Bài tập tự kiểm tra có đáp án

**Câu 1.** Muốn trung bình ba quan sát gần nhất, kể cả hàng hiện tại, dùng frame nào?  
**Đáp án:** `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`.

**Câu 2.** Muốn trung bình trong 15 phút gần nhất trên dữ liệu không đều, dùng frame nào?  
**Đáp án:** `RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW` với `ORDER BY time`.

**Câu 3.** Vì sao `RANGE` có offset interval không được có `ORDER BY host, time`?  
**Đáp án:** RANGE offset yêu cầu đúng một cột ORDER BY; với interval, cột đó phải là time/timestamp. Host nên nằm trong PARTITION BY.

**Câu 4.** `ROWS BETWEEN 4 PRECEDING AND CURRENT ROW` lấy tối đa bao nhiêu hàng?  
**Đáp án:** Năm hàng: bốn hàng trước và hàng hiện tại.

**Câu 5.** Cumulative sum dùng frame nào?  
**Đáp án:** `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, cùng PARTITION BY và ORDER BY phù hợp.

**Câu 6.** Vì sao cumulative sum chỉ có dữ liệu một giờ không phải tổng từ khi hệ thống bắt đầu?  
**Đáp án:** WHERE loại các hàng trước một giờ; window chỉ nhìn input còn lại. Cần đọc từ mốc reset hoặc lịch sử cần thiết.

**Câu 7.** Window function khác GROUP BY aggregate ở điểm nào?  
**Đáp án:** Window function giữ từng hàng và bổ sung giá trị tính toán; GROUP BY aggregate gộp các hàng thành kết quả theo nhóm.

**Câu 8.** `RANGE` có tự tạo hàng cho timestamp không có sample không?  
**Đáp án:** Không. Nó chỉ chọn các hàng đã có trong khoảng giá trị ORDER BY.

**Câu 9.** Vì sao SUM trên counter snapshot không phải cumulative sum đúng nghĩa?  
**Đáp án:** Mỗi snapshot đã chứa tổng trước đó; cộng các snapshot sẽ đếm lặp. Cần tính delta và xử lý reset trước.

**Câu 10.** Frame có `1 FOLLOWING` có phù hợp cho alert tức thời không?  
**Đáp án:** Thường không, vì phải chờ hàng tương lai. Dùng frame kết thúc tại CURRENT ROW cho xử lý nhân quả theo thời gian thực.

## 16. Checklist thiết kế window query

- [ ] Xác định mỗi partition tương ứng một series nào: host, device, site, room.
- [ ] Dùng `PARTITION BY` để không trộn các chuỗi độc lập.
- [ ] Dùng `ORDER BY time` cho phép tính theo thời gian và thêm tie-breaker khi dùng ROWS với timestamp trùng.
- [ ] Chọn `ROWS` khi muốn số mẫu cố định; chọn `RANGE` khi muốn khoảng thời gian thực.
- [ ] Với RANGE offset interval, chỉ dùng một cột ORDER BY kiểu timestamp.
- [ ] Viết frame tường minh, tránh nhầm số hàng do CURRENT ROW được tính trong frame.
- [ ] Dùng `UNBOUNDED PRECEDING ... CURRENT ROW` cho running total.
- [ ] Đọc thêm lookback bằng CTE/subquery nếu frame đầu output cần lịch sử trước mốc hiển thị.
- [ ] Kiểm tra null và số lượng mẫu trong frame.
- [ ] Không dùng FOLLOWING cho alert cần kết quả ngay nếu không chấp nhận độ trễ.
- [ ] Không SUM counter snapshot; tính delta và xử lý reset trước.
- [ ] Thêm ORDER BY cuối query để đảm bảo thứ tự output.
- [ ] Không kỳ vọng window frame tự tạo timestamp bị thiếu.

### Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/): OVER, PARTITION BY, ORDER BY, frame clause, RANGE/ROWS/GROUPS, frame boundaries và ví dụ moving average.
2. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): cú pháp SELECT, WITH/CTE, OVER và các hàm aggregate.
3. [InfluxDB 3 Core — Basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): mô hình query SQL, time predicate và result set.
4. [Apache DataFusion — Window functions](https://datafusion.apache.org/user-guide/sql/window_functions.html): cú pháp OVER, frame units và giới hạn RANGE offset.

**Ghi nhớ:** Window function giữ từng hàng và tính trên một frame trong partition. `ROWS` đếm số hàng; `RANGE` đo khoảng giá trị/thời gian; `GROUPS` đếm peer groups. Moving average cần frame phù hợp cadence, cumulative sum cần `UNBOUNDED PRECEDING ... CURRENT ROW`. Đọc đủ lookback, phân vùng đúng series và không cộng dồn counter snapshot nếu chưa tính delta.
