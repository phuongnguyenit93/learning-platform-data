# Phép tổng hợp COUNT, SUM, MEAN, MIN và MAX

> **Chương:** InfluxQL. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài này hướng dẫn dùng năm hàm thường gặp để đếm, cộng, tính trung bình, tìm giá trị nhỏ nhất và lớn nhất trên dữ liệu chuỗi thời gian. Các ví dụ dùng metrics CPU, nhưng cùng cách tư duy áp dụng cho sensor, độ trễ request, lưu lượng mạng và số sự kiện.

Một dashboard giám sát có thể cần trả lời: host đã gửi bao nhiêu mẫu, tổng số request là bao nhiêu, CPU sử dụng trung bình thế nào, nhiệt độ thấp nhất/cao nhất trong một ca trực là bao nhiêu? InfluxQL cung cấp các hàm `COUNT()`, `SUM()`, `MEAN()`, `MIN()` và `MAX()` để thực hiện các phép tính đó ngay trong truy vấn.

Có một phân biệt quan trọng: `COUNT`, `SUM` và `MEAN` là **aggregate functions**; `MIN` và `MAX` là **selector functions**. MIN/MAX chọn giá trị cực trị và có thể mang theo timestamp của điểm được chọn. Vì vậy, không nên coi cả năm hàm có cùng cách trả kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mỗi hàm đang tính trên field values nào và bỏ qua dữ liệu nào.
2. Phân biệt số field values với số points hoặc số series.
3. Chọn hàm đúng cho số mẫu, tổng lượng, giá trị trung bình, cực tiểu và cực đại.
4. Kết hợp hàm với `WHERE`, `GROUP BY` theo tag và `GROUP BY time()`.
5. Đọc timestamp trong kết quả aggregate và selector.
6. Xử lý khoảng thời gian trống bằng `fill()` mà không tạo ra số liệu gây hiểu nhầm.
7. Kiểm tra phạm vi hỗ trợ trên InfluxDB 1.x, InfluxDB 2.x dùng InfluxQL và InfluxDB 3 Core.

## 2. Năm hàm và hai nhóm ngữ nghĩa

### 2.1. Bảng chọn nhanh

| Hàm | Nhóm | Kết quả | Field type chính |
| --- | --- | --- | --- |
| `COUNT(field)` | Aggregate | Số field values khác null | Mọi kiểu field |
| `SUM(field)` | Aggregate | Tổng các giá trị | Integer và float |
| `MEAN(field)` | Aggregate | Trung bình cộng | Integer và float |
| `MIN(field)` | Selector | Giá trị nhỏ nhất, kèm ngữ nghĩa timestamp của điểm được chọn | Integer và float |
| `MAX(field)` | Selector | Giá trị lớn nhất, kèm ngữ nghĩa timestamp của điểm được chọn | Integer và float |

**Aggregate** tính một kết quả từ một tập giá trị. Ví dụ, `SUM` không chọn một point cụ thể; nó cộng các giá trị trong phạm vi lọc. Với aggregate query không có `GROUP BY time()`, InfluxQL cần một timestamp đại diện cho kết quả tổng hợp; timestamp này không phải thời điểm của một mẫu đo cụ thể.

**Selector** chọn một giá trị từ dữ liệu đầu vào. `MIN` và `MAX` tìm điểm có field value nhỏ nhất/lớn nhất. Khi truy vấn không chia theo time windows, timestamp kết quả có thể chỉ ra thời điểm của điểm được chọn. Khi dùng `GROUP BY time()`, InfluxQL trả timestamp đại diện cho cửa sổ theo quy tắc của phiên bản.

### 2.2. COUNT đếm giá trị field, không mặc định đếm points

`COUNT("usage_pct")` đếm số giá trị không null của field `usage_pct`. Nếu một point có field `usage_pct` và `requests`, nó chứa hai field observations; nhưng `COUNT("usage_pct")` chỉ tính một giá trị.

`COUNT(*)` trả số đếm **riêng cho từng field key** có trong measurement, không cộng tất cả fields thành một tổng row count. Nếu measurement có `usage_pct` và `requests`, kết quả có thể gồm các cột `count_usage_pct` và `count_requests`.

Do đó, muốn đếm số lần đo CPU, phải chỉ rõ field đại diện cho mỗi lần đo, ví dụ `COUNT("usage_pct")`. Đừng dùng `COUNT(*)` rồi diễn giải một cột bất kỳ là tổng số points.

### 2.3. SUM và MEAN không cộng hoặc lấy trung bình xuyên field

`SUM("usage_pct")` chỉ cộng field `usage_pct`. `SUM(*)` tạo một kết quả riêng cho từng field có kiểu số. Nó không cộng nhiệt độ với độ ẩm hoặc CPU với số request thành một tổng duy nhất.

`MEAN` cũng hoạt động riêng theo field key. Khi so sánh trung bình, phải chắc chắn các giá trị có cùng đơn vị và cùng ý nghĩa. Trung bình CPU theo phần trăm không thể cộng với trung bình số request/giây để tạo ra một chỉ số có ý nghĩa.

### 2.4. MIN và MAX là selector, không phải phép aggregate thông thường

`MIN` và `MAX` được xếp vào nhóm selector trong tài liệu InfluxQL. Ngoài giá trị cực trị, chúng còn gắn kết quả với timestamp của điểm được chọn khi truy vấn không group theo time. Nếu cần biết “nhiệt độ cao nhất là bao nhiêu và xảy ra khi nào”, `MAX` là lựa chọn tự nhiên.

Nếu truy vấn cùng lúc nhiều selector có timestamp khác nhau, đừng mặc định một timestamp chung có thể đại diện cho mọi giá trị. InfluxQL có quy tắc timestamp riêng cho selector và aggregate; mục 7 sẽ phân tích.


## 3. Dataset thực hành: metrics CPU của hai host

Dùng measurement `cpu` với tag `host` và hai fields `usage_pct`, `requests`. Ba mẫu được ghi ở ba thời điểm; host `web01` không có field `requests` ở mẫu thứ hai.

~~~text
cpu,host=web01 usage_pct=10.0,requests=5i 1735689600000000000
cpu,host=web01 usage_pct=20.0 1735689900000000000
cpu,host=web01 usage_pct=30.0,requests=7i 1735690200000000000
cpu,host=web02 usage_pct=50.0,requests=4i 1735689600000000000
cpu,host=web02 usage_pct=40.0,requests=6i 1735689900000000000
cpu,host=web02 usage_pct=60.0,requests=8i 1735690200000000000
~~~

Các timestamp ở ví dụ là nanosecond UTC:

| Timestamp | Thời điểm UTC | Ý nghĩa |
| --- | --- | --- |
| `1735689600000000000` | 2025-01-01 00:00:00 | Mẫu thứ nhất |
| `1735689900000000000` | 2025-01-01 00:05:00 | Mẫu thứ hai |
| `1735690200000000000` | 2025-01-01 00:10:00 | Mẫu thứ ba |

Tập dữ liệu có 6 points: mỗi host có 3 points. Tuy nhiên, số field values khác nhau:

- `usage_pct` có 6 giá trị.
- `requests` có 5 giá trị vì web01 thiếu field này ở mẫu thứ hai.
- Tổng cộng có 11 field observations, không phải 6.

Các phép tính mong đợi trên toàn bộ dữ liệu:

| Field | COUNT | SUM | MEAN | MIN | MAX |
| --- | ---: | ---: | ---: | ---: | ---: |
| `usage_pct` | 6 | 210 | 35 | 10 (web01, 00:00) | 60 (web02, 00:10) |
| `requests` | 5 | 30 | 6 | 4 (web02, 00:00) | 8 (web02, 00:10) |

Bảng trên là kết quả tính toán từ sáu points minh họa. Những truy vấn bên dưới dùng cùng dataset để kiểm tra kết quả trong InfluxQL.

## 4. COUNT(): đếm số field values có dữ liệu

### 4.1. Cú pháp cơ bản

~~~sql
SELECT COUNT("field_key")
FROM "measurement"
WHERE <condition>;
~~~

Đếm số mẫu CPU có field `usage_pct`:

~~~sql
SELECT COUNT("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

Kết quả mong đợi:

| time | count |
| --- | ---: |
| 2025-01-01T00:00:00Z | 6 |

Vì truy vấn có lower time bound, timestamp đại diện cho kết quả aggregate là mốc `2025-01-01T00:00:00Z`. Nếu aggregate không có time range, InfluxQL dùng epoch 0 làm timestamp null-equivalent (xem mục 9). Con số 6 là số giá trị `usage_pct` khác null, không phải số series hoặc cardinality.

### 4.2. Đếm theo từng host

~~~sql
SELECT COUNT("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

Kết quả mong đợi:

| host | count |
| --- | ---: |
| `web01` | 3 |
| `web02` | 3 |

Đếm field `requests` theo host:

~~~sql
SELECT COUNT("requests")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

| host | count |
| --- | ---: |
| `web01` | 2 |
| `web02` | 3 |

Đây là cách phát hiện nguồn gửi thiếu field. Nếu dashboard chỉ đếm points hoặc đếm `usage_pct`, nó không nhận ra `requests` bị thiếu ở một số mẫu.

### 4.3. COUNT(*) và nhiều field keys

~~~sql
SELECT COUNT(*)
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

Kết quả có một cột đếm cho mỗi field key:

| time | count_requests | count_usage_pct |
| --- | ---: | ---: |
| 2025-01-01T00:00:00Z | 5 | 6 |

Thứ tự cột do engine/client hiển thị; hãy đọc tên output field. `COUNT(*)` hữu ích khi cần nhìn độ đầy đủ của nhiều fields, nhưng không nên cộng các cột để suy ra số points vì một point có thể chứa nhiều field values.

### 4.4. Đếm distinct values

InfluxQL cho phép lồng `DISTINCT()` bên trong `COUNT()`:

~~~sql
SELECT COUNT(DISTINCT("status_code"))
FROM "http_requests"
WHERE time >= now() - 1h;
~~~

Truy vấn đếm số giá trị status code khác nhau trong field `status_code`. Nó khác `COUNT("status_code")`: một bên đếm số quan sát có giá trị, một bên đếm số giá trị phân biệt. Chỉ dùng khi cần cardinality của field value, không dùng thay cho số request.

### 4.5. COUNT và dữ liệu thiếu

- Field không xuất hiện trong point không được tính như một giá trị 0.
- Field kiểu string hoặc boolean vẫn có thể được đếm bằng `COUNT`.
- Điều kiện `WHERE` lọc points trước khi tính; điều kiện theo tag như `host='web01'` chia phạm vi theo nguồn.
- `COUNT` không đếm tag values và không phải phép đo số series.

Với metrics định kỳ, so sánh `COUNT(field)` với số mẫu dự kiến có thể giúp phát hiện agent mất kết nối, sensor ngừng phát hoặc pipeline lọc mất dữ liệu.


## 5. SUM(): cộng giá trị trong phạm vi truy vấn

### 5.1. Cú pháp và ví dụ

~~~sql
SELECT SUM("field_key")
FROM "measurement"
WHERE <condition>;
~~~

Tổng mức CPU usage trong dataset:

~~~sql
SELECT SUM("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

Kết quả: `210` (10 + 20 + 30 + 50 + 40 + 60).

Tổng request counter theo host:

~~~sql
SELECT SUM("requests")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

| host | sum |
| --- | ---: |
| `web01` | 12 |
| `web02` | 18 |

### 5.2. SUM có ý nghĩa hay không phụ thuộc đơn vị và cách thu thập

`SUM` cộng các quan sát, không tự hiểu đơn vị nghiệp vụ:

- Tổng số request trong khoảng thời gian có thể có ý nghĩa nếu mỗi field value là số request tăng thêm trong một batch/interval.
- Nếu `requests_total` là **counter tích lũy** của process tại mỗi lần lấy mẫu, cộng các giá trị counter sẽ đếm lặp phần đã tích lũy. Khi đó cần dùng chênh lệch counter hoặc một cách tính rate phù hợp, không dùng SUM trực tiếp.
- Cộng phần trăm CPU của nhiều lần lấy mẫu không phải “tổng CPU utilization” theo thời gian; hãy dùng MEAN hoặc phân tích theo khoảng thời gian.
- Không cộng các fields khác đơn vị chỉ vì chúng đều là số.

Ví dụ counter tích lũy:

| Thời điểm | `requests_total` |
| --- | ---: |
| 00:00 | 100 |
| 00:05 | 150 |
| 00:10 | 210 |

`SUM(requests_total) = 460` không phải tổng request phát sinh trong 10 phút. Số request tăng thêm là 110 (210 − 100), giả sử counter không reset. Đây là lý do phải hiểu semantics của field trước khi chọn hàm.

### 5.3. SUM(*) không phải tổng mọi field vào một cột

~~~sql
SELECT SUM(*)
FROM "cpu"
WHERE time >= now() - 1h;
~~~

InfluxQL tạo các output field riêng cho những field số. Ví dụ `sum_usage_pct` và `sum_requests` là hai phép cộng độc lập. Không dùng `SUM(*)` để trộn các metric có đơn vị khác nhau.

## 6. MEAN(): trung bình cộng của các field values

### 6.1. Cú pháp và cách tính

~~~sql
SELECT MEAN("field_key")
FROM "measurement"
WHERE <condition>;
~~~

Với `usage_pct`, trung bình của sáu giá trị là:

~~~text
MEAN = (10 + 20 + 30 + 50 + 40 + 60) / 6 = 35
~~~

Truy vấn:

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

Kết quả mong đợi: `35`.

### 6.2. Trung bình theo host

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

| host | mean |
| --- | ---: |
| `web01` | 20 |
| `web02` | 50 |

Mỗi host có ba mẫu trong dataset. Nếu số mẫu giữa các host khác nhau, mỗi mean vẫn được tính từ các giá trị thực có trong nhóm đó; không tự bù những mẫu thiếu.

### 6.3. Mean không nhất thiết là trung bình theo thời gian

`MEAN` tính trung bình cộng các điểm quan sát, mỗi giá trị có trọng số như nhau. Nếu sensor phát dữ liệu không đều:

| Thời điểm | Nhiệt độ |
| --- | ---: |
| 00:00 | 20 |
| 00:01 | 30 |
| 00:59 | 90 |

`MEAN` là khoảng 46,67, nhưng đó không phải trung bình có trọng số theo thời lượng trong một giờ. Nếu giả định mỗi mẫu được giữ cho tới lần đo tiếp theo, trung bình theo thời lượng là khoảng 30,83: giá trị 30 tồn tại trong 58 phút, còn 20 và 90 chỉ tồn tại mỗi giá trị một phút. Muốn tính time-weighted average cần xác định mô hình nội suy/giữ mẫu và cách tính diện tích dưới đường cong.

Với metrics được lấy mẫu đều đặn, MEAN thường dễ diễn giải hơn. Với dữ liệu event-driven hoặc sensor phát theo ngưỡng thay đổi, hãy kiểm tra tần suất và khoảng cách giữa timestamps trước khi gọi kết quả là “trung bình theo thời gian”.

### 6.4. MEAN cần field kiểu số

`MEAN` hỗ trợ field số integer và float. Không dùng trực tiếp trên string field như `status` hoặc boolean field như `healthy`. Nếu cần thống kê trạng thái, cân nhắc đếm event/giá trị theo cách phù hợp, hoặc chuyển trạng thái thành field số có quy ước rõ ràng ở pipeline ghi dữ liệu.

## 7. MIN() và MAX(): tìm cực trị và hiểu timestamp

### 7.1. Cú pháp cơ bản

~~~sql
SELECT MIN("field_key")
FROM "measurement"
WHERE <condition>;

SELECT MAX("field_key")
FROM "measurement"
WHERE <condition>;
~~~

Tìm mức CPU usage thấp nhất và cao nhất:

~~~sql
SELECT MIN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';

SELECT MAX("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

Kết quả là `10` và `60`. Trong InfluxQL, `MIN`/`MAX` là selector functions: nếu truy vấn riêng từng selector, timestamp có thể là thời điểm của point chứa giá trị cực trị. Trong dataset này, min 10 ở web01 lúc 00:00; max 60 ở web02 lúc 00:10.

### 7.2. Cực trị theo từng host

~~~sql
SELECT MIN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";

SELECT MAX("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

| host | MIN | Thời điểm | MAX | Thời điểm |
| --- | ---: | --- | ---: | --- |
| `web01` | 10 | 00:00 | 30 | 00:10 |
| `web02` | 40 | 00:05 | 60 | 00:10 |

Tag `host` phân chia tập đầu vào thành hai nhóm; MIN/MAX được tính riêng trong từng nhóm. Khi cần đưa tag/field gắn với giá trị cực trị vào kết quả, InfluxQL cho phép chọn thêm tag key hoặc field key liên quan cùng selector theo cú pháp được tài liệu phiên bản hỗ trợ. Kiểm tra truy vấn trên đúng engine, nhất là khi có nhiều tags hoặc ties.

### 7.3. MIN và MAX chỉ nhận field số

`MIN` và `MAX` trong InfluxQL hỗ trợ field integer và float. Chúng không phải hàm so sánh chuỗi để tìm tên host theo thứ tự alphabet, cũng không phải cách chọn tag nhỏ nhất/lớn nhất. Nếu cần lọc hoặc nhóm theo tag, dùng `WHERE` và `GROUP BY`.

### 7.4. Khi nhiều points cùng giá trị cực trị

Nếu nhiều points có cùng giá trị nhỏ nhất/lớn nhất, không nên giả định selector sẽ đại diện duy nhất cho một event cụ thể nếu nghiệp vụ cần phân biệt các bản ghi đồng hạng. Hãy kiểm tra tie behavior của phiên bản đang dùng và thiết kế truy vấn/định danh bổ sung. MIN/MAX trả lời “giá trị cực trị là bao nhiêu”; không nên mặc định chúng là cơ chế phân trang hay chọn duy nhất một sự kiện.


## 8. Kết hợp aggregate với GROUP BY time()

### 8.1. Chia dữ liệu thành các time windows

`GROUP BY time(interval)` chia dữ liệu thành các cửa sổ thời gian rồi áp dụng hàm cho từng cửa sổ:

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY time(10m), "host";
~~~

Với dataset mẫu, cửa sổ 10 phút đầu chứa điểm lúc 00:00 và 00:05; cửa sổ kế tiếp bắt đầu lúc 00:10:

| host | Window start | Giá trị | MEAN |
| --- | --- | --- | ---: |
| `web01` | 00:00 | 10, 20 | 15 |
| `web01` | 00:10 | 30 | 30 |
| `web02` | 00:00 | 50, 40 | 45 |
| `web02` | 00:10 | 60 | 60 |

Cùng cách đó, thay MEAN bằng COUNT, SUM, MIN hoặc MAX để tính số mẫu, tổng và cực trị trong mỗi cửa sổ.

### 8.2. Cửa sổ không nhất thiết bắt đầu đúng WHERE time

Ranh giới cửa sổ `GROUP BY time()` được căn theo các mốc thời gian chuẩn của engine, không đơn giản lấy timestamp bắt đầu trong `WHERE` làm mốc đầu tiên. Vì vậy, nếu query bắt đầu lúc 00:03 với `time(10m)`, cửa sổ có thể vẫn được gắn nhãn 00:00, tùy time boundary và offset. Có thể dùng offset trong `time(interval, offset)` để dịch ranh giới nếu nghiệp vụ cần chia ca hoặc chu kỳ khác chuẩn.

Luôn đặt điều kiện time range rõ ràng trong `WHERE` để giới hạn dữ liệu đầu vào; `GROUP BY time()` quyết định cách gom các điểm đã qua lọc thành windows.

### 8.3. COUNT, SUM, MEAN, MIN và MAX trong từng window

Ví dụ đếm số mẫu CPU theo host mỗi 5 phút:

~~~sql
SELECT COUNT("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Tổng giá trị field trong mỗi window:

~~~sql
SELECT SUM("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Giá trị trung bình:

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Cực trị:

~~~sql
SELECT MIN("usage_pct"), MAX("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Không chọn window quá nhỏ so với tần suất ingest. Nếu mỗi host chỉ phát một mẫu mỗi phút mà group theo 1 giây, phần lớn cửa sổ sẽ trống và dashboard tạo nhiều hàng rỗng hoặc null. Ngược lại, window quá lớn che mất spike ngắn.

## 9. Timestamp và khoảng thời gian trống

### 9.1. Timestamp của aggregate không phải timestamp của một point

Cần phân biệt ba trường hợp:

| Trường hợp | Timestamp kết quả thường thấy | Ý nghĩa |
| --- | --- | --- |
| Aggregate như COUNT/SUM/MEAN, không có time range | Epoch 0 (`1970-01-01T00:00:00Z`) trong InfluxQL v1/TSM | Timestamp null-equivalent cho một kết quả tổng hợp trên nhiều thời điểm |
| Aggregate có điều kiện time range, không group theo time | InfluxQL v1/TSM trả lower time bound của query | Mốc đại diện cho phạm vi đã tổng hợp, không phải thời điểm của một mẫu; xác minh trên InfluxDB 3 edition/release đích |
| Có `GROUP BY time()` | Ranh giới bắt đầu của window | Nhãn thời gian của bucket kết quả |
| MIN/MAX selector không group theo time | Timestamp của điểm được chọn trong InfluxQL v1/TSM | Thời điểm xảy ra cực trị |
| MIN/MAX selector có `GROUP BY time()` | Ranh giới window theo hành vi selector trong InfluxQL | Không phải lúc nào cũng là timestamp gốc của điểm cực trị |

Ví dụ aggregate có time range trên InfluxDB 1.x:

~~~sql
SELECT SUM("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z';
~~~

Theo hành vi InfluxQL v1, timestamp kết quả là lower bound `2025-01-01T00:00:00Z`; nó không có nghĩa tổng 210 được đo đúng tại thời điểm 00:00. Khi chạy trên InfluxDB 3 Core/edition khác, xác nhận timestamp trả về bằng một query thử nghiệm vì không nên mặc định mọi chi tiết timestamp legacy giống hệt nhau.

### 9.2. Khi nhiều hàm cùng xuất hiện trong SELECT

Có thể đặt nhiều hàm trong cùng SELECT và phân cách bằng dấu phẩy. Tuy nhiên, khi kết hợp selectors có timestamps khác nhau hoặc trộn aggregate với selector, đừng mặc định timestamp của hàng kết quả chỉ ra thời điểm của từng giá trị.

Ví dụ trong InfluxDB 1.x, truy vấn cùng `MIN` và `MAX` trên toàn measurement có thể trả timestamp epoch 0, bởi vì hai giá trị cực trị có thể đến từ hai thời điểm khác nhau. Nếu cần xác định thời điểm cực tiểu và cực đại, chạy selector riêng hoặc kiểm tra cách engine trả timestamp cho từng nhóm.

### 9.3. Dùng fill cho window không có dữ liệu

Khi `GROUP BY time()` tạo một window không có điểm, kết quả có thể là null hoặc một giá trị mặc định theo hàm/engine. `fill()` cho phép thay cách biểu diễn các khoảng trống:

~~~sql
SELECT COUNT("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host" fill(0);
~~~

Một số lựa chọn thường gặp:

| fill option | Ý nghĩa | Khi nào cân nhắc |
| --- | --- | --- |
| `fill(null)` | Giữ null và timestamp của window | Biểu diễn rõ là không có dữ liệu |
| `fill(none)` | Không trả window rỗng | Khi chỉ muốn các khoảng có dữ liệu |
| `fill(0)` hoặc số khác | Điền giá trị cố định | COUNT sự kiện khi “không có bản ghi” thật sự đồng nghĩa số lượng 0 |
| `fill(previous)` | Dùng giá trị trước đó | Một số trạng thái có semantics giữ nguyên đến lần cập nhật tiếp |
| `fill(linear)` | Nội suy tuyến tính | Chỉ khi nghiệp vụ cho phép ước lượng giữa các điểm |

Không điền 0 một cách máy móc cho MEAN, MIN hoặc MAX. Không có phép đo không đồng nghĩa nhiệt độ bằng 0 hoặc CPU bằng 0. Với sensor mất kết nối, fill(0) có thể che giấu lỗi nguồn bằng cách biến khoảng trống thành một giá trị có vẻ hợp lệ.

**Khác biệt phiên bản:** InfluxDB 1.x mô tả COUNT trả 0 cho window không có dữ liệu theo mặc định, trong khi nhiều hàm khác trả null; `fill()` có thể thay giá trị 0 đó. Tài liệu InfluxDB 3 Core mô tả window rỗng trả hàng có timestamp và giá trị null, sau đó `fill()` thay giá trị null. Khi di trú, kiểm thử COUNT/fill trên đúng phiên bản thay vì dựa vào giả định giống hệt v1.

## 10. Viết truy vấn dễ đọc, đúng phạm vi và tiết kiệm tài nguyên

### 10.1. Lọc trước khi tổng hợp

Đặt time range càng cụ thể càng tốt và lọc theo tags cần thiết:

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE "site" = 'hcm'
  AND "host" = 'web01'
  AND time >= now() - 30m
GROUP BY time(1m);
~~~

Điều này giúp truy vấn chỉ xử lý phạm vi cần thiết. Một dashboard không cần lịch sử 30 ngày thì không nên quét cả tháng cho mỗi lần refresh.

### 10.2. Đặt alias cho kết quả

~~~sql
SELECT
  COUNT("usage_pct") AS "sample_count",
  SUM("usage_pct") AS "usage_sum",
  MEAN("usage_pct") AS "usage_mean"
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY "host";
~~~

Alias giúp dashboard, API consumer và người đọc nhận ra ý nghĩa cột. Nếu chọn nhiều hàm cùng field, tên output mặc định có thể là `count`, `sum`, `mean`; dùng `AS` để tạo tên ổn định cho ứng dụng.

### 10.3. Không trộn mục đích phân tích

- Dùng COUNT để kiểm tra số lượng quan sát/độ đầy đủ dữ liệu.
- Dùng SUM cho lượng tích lũy theo interval khi field thực sự là giá trị gia tăng.
- Dùng MEAN cho mức trung bình của các quan sát, chú ý tần suất lấy mẫu.
- Dùng MIN/MAX để phát hiện cực trị; khi cần thời điểm cực trị, đọc timestamp đúng ngữ nghĩa selector.
- Dùng WHERE/GROUP BY để xác định rõ nguồn và khoảng thời gian.

### 10.4. Không coi một query chạy được trên v1 là bảo đảm chạy trên mọi InfluxDB

InfluxQL có trên InfluxDB 1.x; InfluxDB 2.x có thể dùng InfluxQL thông qua DBRP mapping cho bucket tương ứng; InfluxDB 3 Core cung cấp InfluxQL nhưng đang tái triển khai một số phần để phù hợp storage engine mới.

Tại tài liệu InfluxDB 3 Core hiện hành, `COUNT()`, `MEAN()` và `SUM()` nằm trong danh sách aggregate functions được hỗ trợ; `MIN()` và `MAX()` nằm trong danh sách selector functions được hỗ trợ. Điều đó xác nhận năm hàm trong bài có sẵn trên Core, nhưng không bảo đảm mọi cú pháp, metaquery hoặc mọi hành vi legacy khác đều giống InfluxDB 1.x. Kiểm tra bảng feature support của edition và release cụ thể trước khi đưa query vào production.


## 11. Bài lab: tính thống kê CPU từ HTTP API

Lab giả định InfluxDB 1.x/2.x endpoint InfluxQL tương thích đang có database `metrics` và measurement `cpu` chứa dataset ở mục 3. Với InfluxDB 3 Core, dùng InfluxQL API/native query tương ứng của Core và database thử nghiệm.

### Bước 1: kiểm tra dữ liệu thô

~~~sql
SELECT "usage_pct", "requests"
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
ORDER BY time ASC;
~~~

Xác nhận số points, tags và những field bị thiếu trước khi tổng hợp. Nếu nguồn thực tế có thêm host hoặc thời gian khác, kết quả sẽ khác bảng mong đợi.

### Bước 2: chạy COUNT và kiểm tra độ đầy đủ

~~~sql
SELECT COUNT("usage_pct"), COUNT("requests")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

Kỳ vọng web01 có `3` giá trị usage và `2` giá trị requests; web02 có `3` giá trị cho cả hai fields.

### Bước 3: chạy SUM và MEAN

~~~sql
SELECT SUM("usage_pct"), MEAN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

Kỳ vọng web01 `sum=60, mean=20`; web02 `sum=150, mean=50`.

### Bước 4: chạy MIN và MAX

~~~sql
SELECT MIN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";

SELECT MAX("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

Kỳ vọng web01 có min 10/max 30; web02 có min 40/max 60. Đọc timestamp selector để biết điểm cực trị xuất hiện lúc nào khi engine trả timestamp gốc.

### Bước 5: so sánh với time windows

~~~sql
SELECT MEAN("usage_pct"), COUNT("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY time(10m), "host";
~~~

Kỳ vọng bốn nhóm có mean: web01 15 và 30; web02 45 và 60. COUNT ở mỗi window lần lượt là 2 và 1 cho mỗi host. Nếu ranh giới time window trong môi trường thực tế lệch so với ví dụ, kiểm tra offset và preset time boundaries của engine.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| COUNT nhỏ hơn số points | Field bị thiếu ở một số points; WHERE loại dữ liệu | Đếm field cụ thể, kiểm tra dữ liệu thô và điều kiện lọc |
| COUNT(*) trả nhiều cột | Mỗi field key có cột count riêng | Đọc đúng tên output; dùng COUNT(field) nếu chỉ quan tâm một field |
| SUM lớn bất thường | Cộng counter tích lũy thay vì delta; time range quá rộng | Kiểm tra semantics counter và giới hạn khoảng thời gian |
| MEAN thấp/cao bất thường | Sampling không đều, giá trị lỗi hoặc đơn vị không đồng nhất | So count, min/max và lịch lấy mẫu |
| MIN/MAX không trả thời điểm mong đợi | Đang dùng aggregate/selector cùng nhau hoặc GROUP BY time thay đổi timestamp | Chạy selector riêng, kiểm tra phiên bản và time grouping |
| Window trống hiện null | Không có point trong bucket hoặc fill mặc định | Dùng fill theo ý nghĩa nghiệp vụ; không thay null bằng 0 tùy tiện |
| Query chậm | Khoảng thời gian quá rộng, quá nhiều tag groups/windows | Thu hẹp WHERE, giảm độ chi tiết window, lọc tag |
| InfluxDB 3 báo query không hỗ trợ | Cú pháp legacy chưa được port hoặc edition khác | Kiểm tra InfluxQL feature support của đúng edition |

## 13. Bài tập tự kiểm tra

### Bài 1 — Đếm giá trị bị thiếu

Có 10 points trong measurement `sensor`. Field `temp_c` có mặt ở cả 10 points, field `humidity_pct` chỉ có mặt ở 7 points. Kết quả của `COUNT("temp_c")` và `COUNT("humidity_pct")` là bao nhiêu?

**Đáp án:** 10 và 7. COUNT đếm non-null field values của field được chỉ định, không đếm số points chung cho measurement.

### Bài 2 — COUNT(*) có đếm points không?

Một measurement có 4 points, mỗi point chứa hai fields `temp_c` và `humidity_pct`. `COUNT(*)` có trả một cột bằng 8 không?

**Đáp án:** Không. COUNT(*) trả số đếm riêng cho từng field key: hai cột, mỗi cột 4. Tổng số field observations là 8, còn số points là 4.

### Bài 3 — SUM counter

Một counter tích lũy có các giá trị 100, 150, 210. `SUM` trả 460. Vì sao 460 không phải số request trong khoảng?

**Đáp án:** Các giá trị đã bao gồm tổng trước đó; cộng chúng làm đếm lặp. Nếu counter không reset, số request phát sinh giữa mẫu đầu và cuối là 210 − 100 = 110.

### Bài 4 — MEAN và sampling không đều

Sensor ghi 20°C lúc 00:00, 30°C lúc 00:01 và 40°C lúc 00:59. MEAN trả bao nhiêu? Có thể gọi đó là trung bình theo thời lượng một giờ không?

**Đáp án:** MEAN cộng ba giá trị rồi chia ba, bằng 30°C. Đây là trung bình của các quan sát, không phải trung bình có trọng số theo thời gian; lịch lấy mẫu không đều khiến hai khái niệm khác nhau.

### Bài 5 — MIN và MAX theo host

Host A có CPU values 12, 18, 25; host B có 30, 22, 35. Kết quả MIN/MAX khi `GROUP BY host` là gì?

**Đáp án:** Host A min 12, max 25; host B min 22, max 35. Mỗi tag group được tính độc lập.

### Bài 6 — Fill cho dữ liệu thiếu

Một dashboard biểu diễn MEAN nhiệt độ mỗi 5 phút. Có một window không có mẫu vì sensor mất kết nối. Nếu dùng `fill(0)`, rủi ro gì?

**Đáp án:** Dashboard sẽ hiển thị 0°C như một kết quả đo, trong khi thực tế không có dữ liệu. Giữ null hoặc dùng trạng thái missing/stale để phân biệt sensor không gửi dữ liệu với nhiệt độ bằng 0.

### Bài 7 — Timestamp của kết quả tổng hợp

Một truy vấn `SUM("requests")` trên toàn khoảng thời gian trả timestamp epoch 0. Điều đó có nghĩa dữ liệu được ghi năm 1970 không?

**Đáp án:** Không. Epoch 0 là timestamp null-equivalent dùng làm mốc đại diện cho aggregate không có một thời điểm duy nhất. Hãy đọc time range trong WHERE để hiểu phạm vi đã tính.

## 14. Ghi nhớ

- `COUNT(field)` đếm field values khác null; `COUNT(*)` trả số đếm riêng theo từng field key, không phải tổng points.
- `SUM(field)` cộng giá trị số. Trước khi dùng, xác định field là delta hay counter tích lũy và kiểm tra đơn vị.
- `MEAN(field)` là trung bình cộng các quan sát; nếu sampling không đều, nó không tự trở thành trung bình có trọng số theo thời gian.
- `MIN(field)` và `MAX(field)` là selector functions, chọn giá trị cực trị và có ngữ nghĩa timestamp riêng.
- `GROUP BY tag` tính riêng cho từng nhóm; `GROUP BY time()` chia dữ liệu thành các cửa sổ có ranh giới chuẩn của engine.
- `fill()` thay cách biểu diễn window trống; không điền 0 cho mọi metric nếu 0 không phải giá trị đo thực.
- InfluxDB 3 Core hiện hỗ trợ COUNT, SUM, MEAN, MIN và MAX trong InfluxQL; vẫn phải kiểm tra đúng edition/release và hành vi tương thích trước khi di trú.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — InfluxQL functions: COUNT, SUM, MEAN, MIN, MAX và output timestamp](https://docs.influxdata.com/influxdb/v1/query_language/functions/)
2. [InfluxDB 3 Core — InfluxQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/aggregates/)
3. [InfluxDB 3 Core — InfluxQL selector functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/selectors/)
4. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/)
5. [InfluxDB 3 Core — GROUP BY clause và time windows](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/)
6. [InfluxDB 3 Core — Query data with InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/influxql/)
7. [InfluxDB 1 OSS — Explore data: GROUP BY time intervals và fill()](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)

*Nội dung về InfluxDB 3 Core dựa trên feature support và function references hiện hành. Các ví dụ InfluxQL 1.x được ghi rõ khi mô tả hành vi timestamp/fill legacy. Hãy chạy kiểm thử trên đúng phiên bản/edition trước khi áp dụng production. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
