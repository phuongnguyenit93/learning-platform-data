# Khoảng thời gian đóng, mở và quy ước đầu bao gồm, cuối loại trừ

> **Chương:** Nền tảng thời gian  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; hiểu tags, fields, timestamp, phân biệt phiên bản và ngôn ngữ truy vấn, làm việc với Telegraf, lưu giữ và cảnh báo.

## 1. Vì sao ranh giới thời gian quan trọng?

Một hệ thống lưu 1.000 phép đo nhiệt độ mỗi phút sẽ sớm phải trả lời những câu hỏi như “Nhiệt độ trung bình từ 10:00 đến 10:05 là bao nhiêu?”, “Lấy toàn bộ dữ liệu của ngày hôm qua”, “Chia ngày thành các cửa sổ 5 phút để tạo biểu đồ” hoặc “Chạy lại một phần dữ liệu mà không đếm trùng?”. Mỗi câu hỏi cần xác định **điểm có timestamp đúng tại mốc bắt đầu và kết thúc có được tính hay không**.

Thời gian trong cơ sở dữ liệu chuỗi thời gian là một trục số có độ phân giải nhất định; khác biệt giữa `<` và `<=` chỉ xuất hiện ở biên nhưng có thể làm sai tổng, trung bình, đếm sự kiện và cảnh báo. Một quy ước nhất quán giúp mọi đoạn dữ liệu liên tiếp **không bị bỏ sót, không bị lấy hai lần tại ranh giới**.

**Quy ước ưu tiên trong bài:**

```text
[start, end)  <=>  start <= timestamp < end
      ^                          ^
  lấy mốc đầu              bỏ mốc cuối
```

Với hai cửa sổ kề nhau `[10:00, 10:05)` và `[10:05, 10:10)`, mẫu xảy ra **đúng 10:05:00** thuộc cửa sổ thứ hai, không thuộc cửa sổ thứ nhất.

Sau bài học, bạn có thể đọc được bốn loại khoảng, viết truy vấn thời gian tương đương trong **InfluxQL 1.x, Flux 2.x và SQL InfluxDB 3**, phân biệt timestamp của mẫu với nhãn thời gian của kết quả tổng hợp, và tránh lỗi biên khi chia batch, đặt retention, lập lịch cảnh báo hoặc chuyển đổi múi giờ.

## 2. Bốn loại khoảng thời gian: đóng, mở và nửa mở

Gọi `a` là mốc bắt đầu, `b` là mốc kết thúc, với `a < b`. Trong toán học:

| Ký hiệu | Tên thường gọi | Điều kiện để timestamp `t` thuộc khoảng | Có lấy đúng `a`? | Có lấy đúng `b`? |
| --- | --- | --- | --- | --- |
| `[a, b]` | Đóng hai đầu | `a <= t <= b` | Có | Có |
| `(a, b)` | Mở hai đầu | `a < t < b` | Không | Không |
| `[a, b)` | Nửa mở: đóng đầu, mở cuối | `a <= t < b` | Có | Không |
| `(a, b]` | Nửa mở: mở đầu, đóng cuối | `a < t <= b` | Không | Có |

Ví dụ nếu `a = 10:00:00`, `b = 10:05:00` thì điểm đúng `10:00:00` **chỉ có mặt** trong các khoảng bắt đầu bằng dấu `[`; điểm đúng `10:05:00` **chỉ có mặt** trong các khoảng kết thúc bằng dấu `]`. Một điểm nằm giữa, chẳng hạn `10:03:00`, có mặt trong cả bốn.

**Kiểm tra nhanh bằng bảng ranh giới:**

| Timestamp | `[10:00, 10:05]` | `(10:00, 10:05)` | `[10:00, 10:05)` | `(10:00, 10:05]` |
| --- | --- | --- | --- | --- |
| `10:00:00` | ✓ | ✗ | ✓ | ✗ |
| `10:03:00` | ✓ | ✓ | ✓ | ✓ |
| `10:05:00` | ✓ | ✗ | ✗ | ✓ |

Trong phần còn lại, **nửa mở đầu bao gồm, cuối loại trừ `[a, b)`** là quy ước chuẩn để chia timeline. Điều đó **không** có nghĩa InfluxDB luôn tự hiểu mọi truy vấn là nửa mở: bạn phải đọc API hoặc viết rõ toán tử so sánh.

### Các trường hợp đặc biệt

- `[a, a)` **rỗng** vì không có `t` nào vừa thỏa `t >= a` vừa thỏa `t < a`. Không chạy query “một khoảng bằng 0” rồi kết luận nguồn mất dữ liệu.
- `[a, a]` về mặt toán học chứa **một thời điểm** `a`; có trả về point hay không còn tùy dữ liệu thực sự có timestamp chính xác bằng `a`.
- Với `b < a`, khoảng `[a, b)` không có thời điểm nào; ứng dụng nên phát hiện input đảo thứ tự và báo lỗi thay vì ngầm đổi đầu/cuối.
- Mặc dù timestamp được lưu rời rạc đến giây/mili giây/nano giây, không nên thay `t < b` bằng `t <= b - 1ms`: dữ liệu có thể có độ phân giải micro/nano giây, khiến các điểm ở phần cuối bị mất.

## 3. Bộ dữ liệu kiểm chứng: điểm nằm đúng trên biên

Giả sử cảm biến phòng A tại site `hn` tạo năm lần đo. Từng dòng InfluxDB line protocol chứa measurement `environment`, tags `site=hn,room=A`, field `temperature_c` và timestamp epoch **nanosecond**:

```text
environment,site=hn,room=A temperature_c=20.0 1735689600000000000
environment,site=hn,room=A temperature_c=24.0 1735689840000000000
environment,site=hn,room=A temperature_c=26.0 1735689900000000000
environment,site=hn,room=A temperature_c=30.0 1735690140000000000
environment,site=hn,room=A temperature_c=35.0 1735690200000000000
```

Năm timestamp trên lần lượt là `2025-01-01T00:00:00Z`, `00:04:00Z`, `00:05:00Z`, `00:09:00Z` và `00:10:00Z`. Ký hiệu `Z` biểu thị UTC, không phải giờ Việt Nam. Mốc 2025 ở đây là **dữ liệu giả lập để minh họa toán tử**; khi chạy thực tế cần tạo dữ liệu còn nằm trong chính sách retention.

| Điểm | Timestamp UTC | `temperature_c` | `[00:00, 00:05)` | `[00:05, 00:10)` | `[00:10, 00:15)` |
| --- | --- | ---: | :---: | :---: | :---: |
| P1 | `00:00:00` | 20.0 | ✓ | | |
| P2 | `00:04:00` | 24.0 | ✓ | | |
| P3 | `00:05:00` | 26.0 | | ✓ | |
| P4 | `00:09:00` | 30.0 | | ✓ | |
| P5 | `00:10:00` | 35.0 | | | ✓ |

Từ bảng này:

- Truy vấn `[00:00, 00:10)` trả **P1, P2, P3, P4**; không lấy P5.
- Truy vấn `[00:00, 00:10]` (đóng cả hai đầu) trả **cả năm điểm**, gồm P5.
- Trung bình cửa sổ `[00:00, 00:05)` là `(20 + 24) / 2 = 22.0°C`.
- Trung bình cửa sổ `[00:05, 00:10)` là `(26 + 30) / 2 = 28.0°C`; **P5 = 35.0°C** sẽ góp vào cửa sổ kế tiếp, nếu cửa sổ đó được query.

```mermaid
flowchart LR
    A["00:00 P1=20"] --> B["00:04 P2=24"]
    B --> C["00:05 P3=26"]
    C --> D["00:09 P4=30"]
    D --> E["00:10 P5=35"]
```

*Trong sơ đồ thời gian, ranh giới giữa hai cửa sổ là 00:05; dấu `[` của cửa sổ mới giữ P3, dấu `)` của cửa sổ cũ loại P3. Biểu diễn không theo tỷ lệ các khoảng cách phút.*

## 4. Tại sao `[start, end)` hợp với time series?

### 4.1. Ghép hai khoảng liên tiếp không trùng, không hở

Với ba mốc `a < b < c`:

```text
Khoảng A: [a, b)
Khoảng B:       [b, c)
Hợp lại:  [a,       c)
Giao nhau: rỗng
```

Mẫu tại đúng `b` được loại khỏi A và đưa vào B. Đây là tính chất quan trọng khi chia dữ liệu thành **5 phút, 1 giờ, 1 ngày**, hoặc khi đưa mỗi đoạn truy vấn vào một batch xử lý. Nếu dùng cả hai đoạn đóng `[a, b]` và `[b, c]`, timestamp `b` sẽ được tính **hai lần** khi nối kết quả, khiến `COUNT` hoặc tổng bị lệch.

Độ rộng khoảng (elapsed duration) là `b - a`. Với `[00:00, 00:05)`, độ dài là **5 phút**; không cần lấy “23:59:59.999999999” hay một mốc cuối giả định để đủ một ngày.

### 4.2. Thực hành theo cursor và batch

Một pipeline xử lý dữ liệu theo từng đoạn có thể dùng:

```text
cursor = 2025-01-01T00:00:00Z
batch_1 = [00:00, 00:05)  → lưu kết quả và checkpoint 00:05
batch_2 = [00:05, 00:10)  → lưu kết quả và checkpoint 00:10
batch_3 = [00:10, 00:15)  → ...
```

Nếu batch 2 khởi động lại, chỉ cần truy vấn lại `[00:05, 00:10)`. Khi checkpoint cập nhật sau khi xử lý thành công, không tạo trùng do **biên truy vấn**. Tuy nhiên, retry có thể tái xử lý **toàn batch**: bộ ghi đích vẫn cần idempotency/deduplication phù hợp. Đặc biệt với dữ liệu đến muộn (event time cũ nhưng ingest mới), một checkpoint cố định theo thời gian sự kiện có thể bỏ lỡ point đến sau; cần cơ chế **allowed lateness/watermark**, truy vấn chồng lấn có kiểm soát và khử trùng ở đầu ra.

### 4.3. Vì sao không lấy `end - 1 đơn vị`?

Đây là mẹo dễ sai khi thay `< end` bằng `<= end - epsilon`. Nếu chọn `epsilon = 1ms` nhưng source gửi nanosecond, point tại `00:04:59.999500000Z` vẫn thuộc `[00:00,00:05)`, song lại bị loại khỏi `<= 00:04:59.999Z`. Dữ liệu còn có thể đổi precision khi nâng SDK/thiết bị. Viết nguyên quy tắc `time < end` hoạt động nhất quán qua mọi precision có thể so sánh được.

## 5. InfluxDB 1.x OSS: InfluxQL với toán tử thời gian tường minh

InfluxDB 1.x OSS dùng **database và retention policy**, truy vấn thường viết bằng **InfluxQL**. Giả sử bạn đã ghi năm point vào database `building`, measurement `environment`. Chọn dữ liệu phòng A trong đúng khoảng `[00:00,00:10)`:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:10:00Z'
  AND "site" = 'hn'
  AND "room" = 'A'
ORDER BY time ASC
```

Kết quả mong đợi là **bốn điểm** với các giá trị `20.0, 24.0, 26.0, 30.0`. Mặc dù InfluxQL **có** hỗ trợ cả `<`, `<=`, `>`, `>=` cho timestamp, quy ước nửa mở ở đây là do **bạn chủ động dùng `>=` và `<`**.

Để gom thành hai cửa sổ 5 phút:

```sql
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:10:00Z'
  AND "site" = 'hn'
  AND "room" = 'A'
GROUP BY time(5m) fill(none)
```

Với dữ liệu mẫu và cửa sổ 5 phút bắt đầu tại các mốc UTC tròn phút, giá trị nhận được là **22.0** cho cửa sổ `[00:00,00:05)` và **28.0** cho cửa sổ `[00:05,00:10)`. InfluxQL `GROUP BY time(5m)` thông thường gắn **mốc bắt đầu** của cửa sổ vào thời gian kết quả. `fill(none)` không tạo thêm hàng cho các cửa sổ không có point.

**Lỗi phổ biến:** dùng `time <= '2025-01-01T00:10:00Z'` khi chỉ định kết thúc “10 phút” sẽ lấy luôn P5 tại 00:10; trung bình toàn khoảng có thể thành `(20+24+26+30+35)/5=27°C` thay cho `(20+24+26+30)/4=25°C`. Hãy xác định câu hỏi là “qua hết 00:10:00” hay “đến ngay trước 00:10:00” trước khi chọn toán tử.

## 6. InfluxDB 2.x OSS: Flux `range()` đã có ngữ nghĩa nửa mở

InfluxDB 2.x OSS thường dùng **Flux** truy vấn bucket; `range(start: ..., stop: ...)` định nghĩa sẵn **start bao gồm, stop loại trừ**. Giả sử bucket `building` đang chứa cùng năm point:

```flux
from(bucket: "building")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T00:10:00Z
  )
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r.room == "A")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> keep(columns: ["_time", "_value"])
```

Kết quả gồm bốn giá trị `20.0, 24.0, 26.0, 30.0`. Point tại `stop = 00:10:00` **không** có trong đầu ra. Khác InfluxQL, Flux biểu diễn tên field trong `_field` và giá trị trong `_value`.

Để tạo hai điểm tổng hợp theo cửa sổ:

```flux
from(bucket: "building")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T00:10:00Z
  )
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r.room == "A")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

Flux `aggregateWindow()` mặc định dùng `timeSrc: "_stop"` để gán `_time` cho kết quả tổng hợp, nghĩa là **nhãn thời gian là cuối cửa sổ**, còn các point được chọn theo `[start,stop)`. Vì thế có thể thấy kết quả:

| Cửa sổ chứa point | Point được dùng | Mean | Nhãn `_time` mặc định của Flux |
| --- | --- | ---: | --- |
| `[00:00, 00:05)` | P1, P2 | 22.0 | `00:05:00Z` |
| `[00:05, 00:10)` | P3, P4 | 28.0 | `00:10:00Z` |

**Đừng nhầm nhãn 00:10 với việc điểm P5 tại 00:10 đã được đưa vào phép tính.** Nhãn của một điểm tổng hợp và timestamp của point gốc là hai khái niệm khác nhau. Nếu cần hiển thị theo mốc đầu cửa sổ, cấu hình `timeSrc: "_start"` trong `aggregateWindow()` và xác minh cách chart xử lý timestamp của kết quả. `createEmpty: false` không sinh các cửa sổ hoàn toàn không có dữ liệu.

## 7. InfluxDB 3 Core: SQL và InfluxQL, không dùng Flux

InfluxDB 3 Core lưu dữ liệu trong **database** và hiển thị measurement của line protocol thành **table**. Engine hỗ trợ **SQL hoặc InfluxQL**, không hỗ trợ Flux. Với database `building` và table `environment`, SQL sau thực hiện cùng lựa chọn `[00:00,00:10)`:

```sql
SELECT time, temperature_c
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:10:00Z'
  AND site = 'hn'
  AND room = 'A'
ORDER BY time ASC;
```

Kết quả vẫn là **P1–P4**, không có P5. Cột `time` chứa timestamp; `temperature_c` là cột giá trị, khác cấu trúc `_field`/`_value` của Flux. SQL cũng có thể viết điều kiện đóng cả hai đầu bằng `BETWEEN start AND end` (tương đương `>= start AND <= end` trong trường hợp timestamp không NULL), nhưng **không sử dụng `BETWEEN` khi yêu cầu các khoảng kề nhau không trùng biên**.

Tổng hợp theo cửa sổ 5 phút:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  AVG(temperature_c) AS mean_temperature_c,
  COUNT(*) AS sample_count
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:10:00Z'
  AND site = 'hn'
  AND room = 'A'
GROUP BY 1
ORDER BY window_start;
```

`DATE_BIN(INTERVAL '5 minutes', time)` gán mỗi point vào **mốc bắt đầu** của ô thời gian 5 phút (mặc định neo vào Unix epoch). Trong ví dụ, kết quả là:

| `window_start` | `mean_temperature_c` | `sample_count` |
| --- | ---: | ---: |
| `2025-01-01T00:00:00Z` | 22.0 | 2 |
| `2025-01-01T00:05:00Z` | 28.0 | 2 |

Nếu muốn thử cùng truy vấn theo **InfluxQL mà InfluxDB 3 Core hỗ trợ**, dùng cú pháp predicate `time >= ... AND time < ...` tương tự InfluxDB 1.x, nhưng thực thi bằng endpoint/ngôn ngữ InfluxQL của InfluxDB 3. Không coi một cú pháp SQL bất kỳ có thể chạy trong InfluxQL hoặc ngược lại.

### So sánh ranh giới và cách gắn nhãn qua ba phiên bản

| Nền tảng | Cách chỉ định `[start,end)` | Hàm tạo cửa sổ 5 phút | Nhãn thời gian thường nhận |
| --- | --- | --- | --- |
| InfluxDB 1.x, InfluxQL | `WHERE time >= start AND time < end` | `GROUP BY time(5m)` | **Đầu** cửa sổ |
| InfluxDB 2.x, Flux | `range(start: start, stop: end)` | `aggregateWindow(every: 5m, fn: mean)` | **Cuối** cửa sổ mặc định |
| InfluxDB 3 Core, SQL | `WHERE time >= start AND time < end` | `DATE_BIN(INTERVAL '5 minutes', time)` | **Đầu** cửa sổ |

Các phép tính mean đều cho kết quả **22, 28** khi dữ liệu và phạm vi giống nhau. Nếu nhìn biểu đồ bị “lệch” 5 phút sau khi đổi từ SQL/InfluxQL sang Flux, hãy kiểm tra **nhãn cửa sổ** trước khi kết luận số đo được ghi sai timestamp.

## 8. Khoảng tương đối: 15 phút gần đây và thời điểm `now()`

Trong hệ thống cảnh báo và dashboard, người xem thường muốn khoảng “15 phút vừa qua” thay cho thời gian cố định. Dạng logic vẫn là `[now - 15 phút, now)`, nhưng `now` được xác định tại **thời điểm query**.

**InfluxQL (InfluxDB 1.x):**

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= now() - 15m
  AND time <  now()
  AND "site" = 'hn'
GROUP BY time(1m), "room" fill(none)
```

**Flux (InfluxDB 2.x OSS):**

```flux
from(bucket: "building")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c" and r.site == "hn")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Không ghi `stop` thì Flux `range()` dùng `now()` làm mốc cuối (loại trừ). Câu lệnh này lọc **15 phút trượt**, khác với “15 phút tròn trên đồng hồ”. Nếu chạy lúc `10:07:25`, khoảng được hỏi có đầu xấp xỉ `09:52:25`, nên cửa sổ 1 phút đầu và cuối có thể là **cửa sổ chưa đủ số mẫu**.

**SQL (InfluxDB 3 Core):**

```sql
SELECT room, AVG(temperature_c) AS mean_temperature_c
FROM environment
WHERE time >= NOW() - INTERVAL '15 minutes'
  AND time <  NOW()
  AND site = 'hn'
GROUP BY room;
```

Với dashboard cập nhật liên tục, mỗi lần query sẽ có khoảng thời gian mới; sự khác nhau nhỏ giữa hai lần gọi là hành vi dự kiến. Với **đối soát, xuất dữ liệu theo trang, replay hay nhiều câu query phải khớp hoàn toàn**, hãy xác định `start` và `end` **một lần** ở tầng điều phối rồi truyền cùng hai giá trị cố định vào tất cả query, thay vì để mỗi query tự gọi `now()` tại thời điểm khác nhau.

### Đồng hồ, trễ gửi và mốc “hiện tại”

Cảm biến có thể đo lúc 10:04:59 nhưng Telegraf chỉ gửi lúc 10:05:02. Nếu timestamp của point là **event time** 10:04:59, point thuộc `[10:00,10:05)`, dù server nhận sau 10:05. Nếu collector gán timestamp theo **ingest time** 10:05:02 thì point thuộc `[10:05,10:10)`. Hai cách có mục đích khác nhau: thống kê quá trình vật lý cần thời điểm đo, giám sát độ trễ ingest cần biết thời điểm nhận; nên lưu thêm metadata cần thiết nếu nghiệp vụ cần cả hai.

Khoảng trễ cũng ảnh hưởng alert: “không nhận được điểm trong 3 phút” thường đo theo **độ tươi dữ liệu đã nhận**; “cảm biến không tạo quan sát trong 3 phút” cần xem **event timestamp** và điều kiện đồng bộ đồng hồ. Dữ liệu đến muộn có thể làm thay đổi mean của một cửa sổ lịch sử; dashboard phải có chiến lược cập nhật và chấp nhận dữ liệu trễ phù hợp.

## 9. Múi giờ, ngày lịch và lỗi `23:59:59`

InfluxDB biểu diễn thời điểm theo trục UTC; khi người dùng nói “ngày 01/01 tại Việt Nam”, đó là **một ngày lịch theo múi giờ `Asia/Ho_Chi_Minh`**. Ngày địa phương bắt đầu lúc 00:00 UTC+07 và kết thúc ngay trước 00:00 UTC+07 hôm sau.

Khoảng ngày **01/01/2025 tại Việt Nam**:

```text
Giờ Việt Nam:
[2025-01-01T00:00:00+07:00, 2025-01-02T00:00:00+07:00)

Quy đổi sang UTC để truy vấn:
[2024-12-31T17:00:00Z,      2025-01-01T17:00:00Z)
```

Ví dụ SQL InfluxDB 3:

```sql
SELECT COUNT(*) AS samples
FROM environment
WHERE time >= TIMESTAMP '2024-12-31T17:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T17:00:00Z'
  AND site = 'hn';
```

Nếu truy vấn nhầm `[2025-01-01T00:00:00Z,2025-01-02T00:00:00Z)`, bạn đang lấy **ngày UTC**, tức lệch 7 giờ so với ngày lịch Việt Nam. Không nên dùng mốc `23:59:59` làm cuối ngày vì còn các phép đo ở `23:59:59.123`, `23:59:59.999999999`. Hãy lấy **00:00 ngày hôm sau, loại trừ**.

Trong các múi giờ có chuyển giờ mùa hè (DST), ngày địa phương có thể dài **23 hoặc 25 giờ**. Khi tạo khoảng theo **ngày lịch**, hãy xác định hai lần 00:00 ở múi giờ thực (IANA time zone, ví dụ `America/New_York`), rồi chuyển từng mốc sang UTC. Không mặc định cộng đúng `24h` cho mọi ngày địa phương trên thế giới. Việt Nam hiện không áp dụng DST nên ngày Việt Nam thông thường dài 24 giờ.

### Timestamp có độ phân giải khác nhau

Timestamp của line protocol có thể được gửi theo độ chính xác giây, mili giây, micro giây hoặc nano giây khi chỉ định precision phù hợp. Giá trị `1735689600` **theo giây** và `1735689600000000000` **theo nanosecond** biểu thị cùng mốc `2025-01-01T00:00:00Z` khi được diễn giải đúng precision. Không dùng phép cộng `1` lên timestamp epoch mà không biết đơn vị. Ngữ nghĩa `start <= t < end` không thay đổi theo precision; chính **đơn vị nhập và độ chính xác so sánh** mới quyết định có lấy đúng point tại biên hay không.

## 10. Cửa sổ tổng hợp, retention và cảnh báo: tác động của biên

### 10.1. Cửa sổ đầy đủ và cửa sổ dở dang

Một lịch tổng hợp cố định có thể chạy các khoảng `[10:00,10:05)`, `[10:05,10:10)`, `[10:10,10:15)`. Nếu một query chỉ hỏi `[10:03,10:08)` rồi chạy `DATE_BIN(5m, time)`, hàng tổng hợp ở 10:00 và 10:05 chỉ dùng **phần có mặt trong range**, không phải đủ 5 phút; so sánh chúng với cửa sổ đầy đủ có thể làm sai ngữ nghĩa.

Để tính trung bình phục vụ **SLA, báo cáo hay cảnh báo**, hãy lựa chọn rõ:

- Chỉ xuất kết quả của **cửa sổ đã hoàn tất** so với mốc quan sát.
- Hoặc cho phép cửa sổ chưa hoàn tất, nhưng gắn nhãn và kiểm tra số mẫu bằng `COUNT`, không so sánh mù quáng với cửa sổ đủ số mẫu.
- Đối với dữ liệu không đều, mean của **các mẫu** không tự động là **trung bình có trọng số theo thời gian**. Ví dụ cảm biến gửi rất dày khi có lỗi, mean mẫu có thể bị lệch; cần xác định phép tổng hợp phù hợp với mục đích.

### 10.2. Retention không phải toán tử biên của query

Ở **InfluxDB 1.x**, giới hạn lưu giữ được cấu hình bằng **retention policy**; ở **2.x OSS**, bằng **retention của bucket**; ở **3 Core**, bằng **retention của database**. Nếu point cũ không còn được lưu, query với điều kiện biên chính xác cũng không thể tự lấy lại được. Với 2.x TSM, việc xóa shard theo retention có thể diễn ra theo chu kỳ, nên không được đồng nhất mốc retention với một query filter tức thời. Với 3 Core, cơ chế hết hạn ở tầng truy vấn và dọn vật lý được triển khai riêng.

Đặc biệt, một khoảng `[start,end)` là **điều kiện lọc dữ liệu được query**; retention là **chính sách tồn tại của dữ liệu**; còn khoảng lấy dữ liệu của dashboard là **yêu cầu hiển thị**. Ba mốc này có thể khác nhau hoàn toàn.

### 10.3. Query phục vụ alert

Giả sử rule “mỗi 5 phút, cảnh báo nếu nhiệt độ trung bình phòng A cao hơn 30°C”. Nếu thời điểm đánh giá cố định là 10:10, lựa chọn nhất quán là lấy `[10:05,10:10)`. Point đúng 10:10 được xét ở lần tiếp theo; rule không đếm trùng qua hai lần. Với rule thời gian thực “trong 5 phút gần nhất”, khoảng `[now()-5m,now())` trượt theo thời điểm đánh giá; nếu muốn đánh giá cửa sổ tròn phút, cần lượng hóa mốc `now()` về ranh giới đã chọn.

Một khoảng không có point nên được phân loại riêng là **no data**, không nên suy diễn giá trị 0. Không có point ở `[10:05,10:10)` có thể do mất mạng, Telegraf chậm flush, bộ nhớ đệm chưa gửi, sai timezone hoặc retention, chứ không nhất thiết là nhiệt độ bằng 0°C. Với 2.x OSS, check và notification rules có thể vận hành trên kết quả query; với phiên bản khác, cơ chế cảnh báo tùy công cụ/tích hợp.

## 11. Các sai lầm thường gặp và cách kiểm tra

| Tình huống | Nguyên nhân | Cách sửa/kiểm tra |
| --- | --- | --- |
| Hai trang dữ liệu có point trùng đúng mốc chia trang | Cả hai dùng `<= end` và `>= next_start` với `end=next_start` | Chuyển sang `[start,end)` trên toàn chuỗi batch |
| Điểm đúng 00:05 “biến mất” khỏi cửa sổ trước | Đây là hành vi đúng của `[00:00,00:05)` | Kiểm tra nó xuất hiện trong `[00:05,00:10)` |
| Biểu đồ Flux có điểm tổng hợp gắn nhãn 00:10 | `aggregateWindow` mặc định gắn nhãn **cuối** cửa sổ | Kiểm tra `timeSrc: "_stop"`; nhãn không chứng minh P5 được lấy |
| Truy vấn ngày 01/01 bị lệch 7 giờ | Trộn ngày UTC với ngày Việt Nam | Chuyển hai mốc ngày địa phương sang UTC riêng |
| Bỏ sót mili/nano giây cuối ngày | `end <= 23:59:59` hoặc trừ 1ms | Dùng `< 00:00` ngày tiếp theo |
| Mean 5 phút thiếu mẫu | Cửa sổ dở dang, dữ liệu đến trễ, nguồn gửi không đều | Kiểm tra count, event time và thời điểm hoàn thành cửa sổ |
| Không thấy kết quả dù điều kiện đúng | Dữ liệu đã hết retention hoặc chưa ingest | Kiểm tra ingest, bucket/database, retention, clock |
| Retry vẫn gây trùng báo cáo | Xử lý lại toàn batch hoặc nguồn đến muộn, không phải chỉ trùng biên | Thiết kế checkpoint sau commit và idempotency/dedup phù hợp |

## 12. Thực hành có đáp án

Cho sáu sự kiện tại phòng A, thời gian UTC:

```text
09:59:59.999Z  E0
10:00:00.000Z  E1
10:04:59.999Z  E2
10:05:00.000Z  E3
10:09:59.999Z  E4
10:10:00.000Z  E5
```

**Câu 1.** Query `[10:00,10:05)` lấy những sự kiện nào?  
**Đáp án:** E1, E2. E0 ở trước start; E3 đúng end nên bị loại.

**Câu 2.** Query `[10:05,10:10)` lấy gì? Nếu gộp hai kết quả thì có trùng không?  
**Đáp án:** E3, E4. Hợp của hai khoảng là E1, E2, E3, E4, **không trùng và không hở** giữa 10:00 và 10:10.

**Câu 3.** Một script dùng SQL `BETWEEN '10:00' AND '10:05'` rồi tiếp tục `BETWEEN '10:05' AND '10:10'`. Điều gì xảy ra?  
**Đáp án:** E3 được lấy ở **cả hai** khoảng do `BETWEEN` bao gồm hai đầu. Hãy đổi thành `>= start AND < end`.

**Câu 4.** Truy vấn Flux `range(start: 10:00, stop: 10:10)` rồi `aggregateWindow(every: 5m, fn: count)` trả điểm có `_time=10:10`. E5 tại 10:10 có bị tính không?  
**Đáp án:** Không. Đó thường là **nhãn cuối** của cửa sổ `[10:05,10:10)`, vốn loại E5.

**Câu 5.** Cần xuất một ngày dữ liệu của Việt Nam bắt đầu `2025-01-01T00:00:00+07:00`. Mốc UTC cuối loại trừ là gì?  
**Đáp án:** `2025-01-01T17:00:00Z` (00:00 ngày **02/01** tại Việt Nam). Mốc UTC đầu bao gồm là `2024-12-31T17:00:00Z`.

**Câu 6.** Pipeline xử lý `[00:00,00:05)` hoàn tất rồi chuyển cursor sang 00:05, nhưng một point có event time 00:04:59 đến trễ sau đó. Chỉ dùng nửa mở đã đủ bảo đảm không mất point chưa?  
**Đáp án:** Chưa. Nửa mở giải quyết **trùng biên**; cần chính sách **lateness/watermark**, reprocess/overlap có kiểm soát và idempotency để nhận point đến trễ.

## 13. Những quy tắc mang vào hệ thống thực

1. Đặt chuẩn cho pipeline, API và truy vấn theo `[start,end)`; công bố rõ `start` bao gồm, `end` loại trừ.
2. Dùng `time >= start AND time < end` cho InfluxQL/SQL; dùng `range(start:, stop:)` cho Flux (start gồm, stop loại).
3. Chọn mốc UTC cố định trong các tác vụ yêu cầu tái lập; xác định mốc ở múi giờ địa phương trước khi chuyển sang UTC cho báo cáo theo ngày lịch.
4. Khi xem kết quả aggregate, xác định **thời gian gán nhãn cửa sổ**, cách căn cửa sổ, số mẫu và sự khác nhau giữa mean trên mẫu với giá trị tại biên.
5. Đánh giá riêng độ trễ ingest, retention và trạng thái thiếu dữ liệu. Một quy ước ranh giới đúng không tự giải quyết đồng bộ đồng hồ hoặc dữ liệu đến muộn.

### Tài liệu chính thức để đối chiếu theo phiên bản

- [InfluxDB OSS 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): toán tử so sánh thời gian, timestamp RFC3339 và `GROUP BY time()`.
- [InfluxDB OSS 2.x — Query data](https://docs.influxdata.com/influxdb/v2/get-started/query/): `range()` với start inclusive và stop exclusive.
- [Flux — aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/): cách chia cửa sổ, `timeSrc`, `timeDst`, `createEmpty`.
- [InfluxDB 3 Core — Basic SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): điều kiện time range tuyệt đối và tương đối trong SQL.
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): `DATE_BIN` và mốc gốc cửa sổ.
- [InfluxDB 3 Core — InfluxQL WHERE](https://docs.influxdata.com/influxdb3/core/reference/influxql/where/): các toán tử `>=`, `<` và cú pháp time range.
- [InfluxDB 2 OSS — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/): retention theo bucket và lịch xóa shard.
