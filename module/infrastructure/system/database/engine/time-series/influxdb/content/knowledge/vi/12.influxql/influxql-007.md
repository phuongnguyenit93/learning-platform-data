# GROUP BY tag, GROUP BY time và căn chỉnh cửa sổ

## Mục tiêu: tổng hợp chuỗi thời gian theo chiều dữ liệu và theo khoảng thời gian

Một hệ thống giám sát nhà máy có thể ghi nhiệt độ mỗi phút từ hàng trăm cảm biến ở nhiều dây chuyền. Người vận hành cần trả lời các câu hỏi khác nhau:

- Nhiệt độ trung bình của **từng nhà máy** trong ca sáng là bao nhiêu?
- Mỗi **dây chuyền** có giá trị nhiệt độ lớn nhất theo từng 15 phút là bao nhiêu?
- Có những khoảng 15 phút nào **không có dữ liệu**? Có nên hiển thị khoảng trống hay thay bằng giá trị trước đó?
- Vì sao truy vấn từ 08:06 đến 08:18 lại trả một hàng có timestamp 08:00?
- Làm thế nào để một cửa sổ ngày bắt đầu lúc nửa đêm theo giờ địa phương thay vì 00:00 UTC?

Trong InfluxQL, `GROUP BY` giải quyết hai chiều tổng hợp chính: **nhóm theo tag** và **nhóm theo khoảng thời gian**. Có thể kết hợp chúng để tạo một chuỗi kết quả cho từng nhóm thiết bị/site trong mỗi cửa sổ. Cách chia cửa sổ và cách lọc thời gian là hai cơ chế độc lập; hiểu đúng mối quan hệ này giúp tránh nhãn thời gian gây hiểu nhầm và tránh tính thiếu/thừa dữ liệu ở biên.

Bài thuộc chương **InfluxQL** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Trọng tâm là cú pháp `GROUP BY`, các ranh giới cửa sổ `time()`, offset, `fill()` và múi giờ. Ví dụ dùng InfluxQL trên InfluxDB 1.x/2.x có hỗ trợ InfluxQL và InfluxDB 3 Core; cú pháp truy cập API/database khác nhau theo sản phẩm, nhưng ý nghĩa nhóm dữ liệu cần được kiểm tra trên đúng engine đang vận hành.

Sau bài học, bạn có thể:

1. Nhóm dữ liệu theo một tag, nhiều tag, tất cả tag hoặc tag khớp biểu thức.
2. Dùng `GROUP BY time()` để tổng hợp theo cửa sổ cố định.
3. Giải thích vì sao timestamp trả về có thể nằm trước thời điểm bắt đầu `WHERE`.
4. Dùng `time(interval, offset)` để căn chỉnh cửa sổ theo ca/ngày nghiệp vụ.
5. Chọn `fill(null)`, `fill(none)`, `fill(0)`, `fill(previous)` hoặc `fill(linear)` đúng ý nghĩa dữ liệu.
6. Phân biệt thời gian UTC, timestamp cửa sổ và cách hiển thị bằng `tz()`.

## 1. GROUP BY hoạt động trên những thành phần nào?

Một point InfluxDB thường gồm measurement/table, tag set, field set và timestamp. `GROUP BY` phân chia các point thành nhóm dựa trên **tag key** và/hoặc **cửa sổ thời gian**; hàm aggregate/selector trong `SELECT` tính kết quả cho từng nhóm.

Ví dụ dữ liệu:

```text
environment,site=plant-a,line=assembly-1,device=s-01 temperature_c=26.4,humidity_pct=61.2 1796630520000000000
environment,site=plant-a,line=assembly-1,device=s-02 temperature_c=27.1,humidity_pct=60.8 1796630820000000000
environment,site=plant-a,line=assembly-2,device=s-03 temperature_c=25.8,humidity_pct=58.1 1796631120000000000
environment,site=plant-b,line=assembly-1,device=s-04 temperature_c=29.2,humidity_pct=55.4 1796631480000000000
```

Trong ví dụ:

- `environment` là measurement (InfluxDB 3 biểu diễn dữ liệu theo table).
- `site`, `line`, `device` là tag keys; giá trị như `plant-a`, `assembly-1`, `s-01` là tag values.
- `temperature_c`, `humidity_pct` là field keys.
- Số ở cuối mỗi dòng là timestamp nanosecond.

Một nhóm theo `site` sẽ gom các point có cùng `site` vào một nhóm. Nhóm theo `site, line` sẽ tách tiếp từng dây chuyền trong cùng site. Nhóm theo `time(15m)` lại gom các point có timestamp thuộc cùng cửa sổ 15 phút.

| Kiểu nhóm | Dùng để trả lời | Kết quả |
|---|---|---|
| `GROUP BY "site"` | Trung bình theo nhà máy/site | Một nhóm cho mỗi giá trị site |
| `GROUP BY "site", "line"` | So sánh từng dây chuyền trong mỗi site | Một nhóm cho mỗi cặp site-line |
| `GROUP BY time(15m)` | Diễn biến trung bình theo thời gian | Một kết quả cho mỗi cửa sổ 15 phút |
| `GROUP BY time(15m), "site"` | Diễn biến theo thời gian của từng site | Một chuỗi cửa sổ cho mỗi site |
| `GROUP BY *, time(15m)` | Nhóm theo mọi tag và thời gian | Nhiều chuỗi theo mọi tổ hợp tag |

**Giới hạn cần nhớ:** InfluxQL hỗ trợ nhóm theo **tag**, không hỗ trợ `GROUP BY` theo field. Nếu muốn nhóm theo giá trị field như `temperature_c`, cần thay đổi mô hình dữ liệu hoặc thực hiện phép phân loại/tổng hợp ở tầng khác; không viết `GROUP BY "temperature_c"` và kỳ vọng InfluxQL chia nhóm theo field.

`GROUP BY` không sửa dữ liệu đã lưu. Nó chỉ tạo kết quả tổng hợp lúc truy vấn; muốn lưu dữ liệu downsample thành measurement/table khác cần một quy trình ghi kết quả riêng.

## 2. Nhóm theo một tag hoặc nhiều tag

### 2.1. Một tag: mỗi site là một nhóm

Tính nhiệt độ trung bình và lớn nhất theo site trong một khoảng thời gian:

```sql
SELECT
  MEAN("temperature_c"),
  MAX("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY "site";
```

Kết quả logic có một nhóm cho `plant-a` và một nhóm cho `plant-b`. Mỗi nhóm chứa hai aggregate: `mean` và `max`. Khi dùng InfluxDB CLI, tag values thường xuất hiện ở phần header của từng series; trong kết quả dạng bảng/API, tag key có thể xuất hiện thành cột group key.

Điều kiện `WHERE "site" = 'plant-a'` sẽ lọc dữ liệu trước khi tính aggregate. Nếu vừa lọc vừa `GROUP BY "site"`, kết quả chỉ còn một nhóm site; trường hợp đó thường không cần nhóm theo tag ấy nữa, trừ khi query có mục đích khác.

### 2.2. Nhiều tag: mỗi tổ hợp là một nhóm

Muốn so sánh từng dây chuyền trong từng site:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY "site", "line";
```

Ví dụ các nhóm:

| site | line | Aggregate |
|---|---|---|
| plant-a | assembly-1 | Trung bình của mọi point thuộc cặp này |
| plant-a | assembly-2 | Trung bình của mọi point thuộc cặp này |
| plant-b | assembly-1 | Trung bình của mọi point thuộc cặp này |

Thứ tự tag keys trong `GROUP BY` không làm thay đổi kết quả nhóm. `GROUP BY "site", "line"` và `GROUP BY "line", "site"` tạo cùng các tổ hợp; chọn thứ tự dễ đọc cho đội vận hành.

### 2.3. Nhóm theo tất cả tag: `GROUP BY *`

Nếu muốn mỗi series tag set riêng biệt:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY *;
```

`*` có nghĩa là **mọi tag keys** của measurement/table, không phải mọi field. Nếu dữ liệu có `site`, `line`, `device`, `firmware`, `rack`, `zone` và nhiều tag khác, tất cả đều tham gia tạo nhóm. Số nhóm có thể tăng rất nhanh theo tích số giá trị của từng tag.

Chỉ dùng `GROUP BY *` khi thực sự cần phân biệt mọi series. Nếu dashboard chỉ so sánh theo site, hãy ghi rõ `GROUP BY "site"` để tránh trả hàng nghìn chuỗi không cần thiết.

### 2.4. Nhóm theo một tập tag keys khớp regex

InfluxQL hỗ trợ regular expression để chọn tag keys trong một số phiên bản/engine:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY /^site$|^line$/;
```

Regex trên chọn tag key `site` hoặc `line`; nó không lọc tag values. Regex trong `GROUP BY` là cách chọn **cột tag dùng để phân nhóm**. Muốn lọc giá trị, đặt điều kiện trong `WHERE`, ví dụ `"site" =~ /^plant-/`.

Nếu cần truy vấn tương thích giữa nhiều phiên bản, ưu tiên chỉ định tên tag tường minh. Kiểm tra tài liệu engine nếu dùng regex hoặc cú pháp nâng cao.

### 2.5. Không thể nhóm trực tiếp theo field

Ví dụ sau không phải truy vấn nhóm field hợp lệ:

```sql
-- Không dùng:
SELECT MEAN("humidity_pct")
FROM "environment"
GROUP BY "temperature_c";
```

`temperature_c` là field, không phải tag. Nếu nghiệp vụ cần nhóm thành dải nhiệt độ như `normal`, `warning`, `critical`, có thể phân loại ở producer/processor và ghi thêm tag có miền giá trị nhỏ như `temperature_band`. Không chuyển một field đo liên tục có vô số giá trị thành tag chỉ để tiện `GROUP BY`, vì điều đó có thể tạo cardinality rất cao.

### 2.6. Timestamp của truy vấn chỉ nhóm theo tag

Khi chỉ nhóm theo tag mà không có `time()`, kết quả vẫn có thể có cột `time` đại diện mốc tổng hợp/default time range, không phải thời điểm đo thực tế. Trong một số kết quả CLI InfluxDB 1.x, timestamp có thể hiện `1970-01-01T00:00:00Z`; InfluxDB 3 Core có thể dùng đầu default time range. Vì vậy, luôn đặt time range rõ ràng trong `WHERE` và đừng diễn giải timestamp tổng hợp đó như thời điểm sensor gửi point.

## 3. Nhóm theo cửa sổ thời gian với GROUP BY time()

`time(interval)` chia trục thời gian thành những cửa sổ có độ dài cố định. Aggregate hoặc selector trong `SELECT` được tính riêng cho từng cửa sổ.

### 3.1. Cú pháp cơ bản

```sql
SELECT <AGGREGATE_OR_SELECTOR>("field_key")
FROM "measurement"
WHERE
  time >= '<start-time>'
  AND time <  '<end-time>'
GROUP BY time(<interval>);
```

Ví dụ tính nhiệt độ trung bình mỗi 15 phút:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(15m);
```

Các interval thường dùng:

| Interval | Ý nghĩa |
|---|---|
| `10s` | Cửa sổ 10 giây |
| `1m` | Cửa sổ 1 phút |
| `15m` | Cửa sổ 15 phút |
| `1h` | Cửa sổ 1 giờ |
| `1d` | Cửa sổ cố định 24 giờ |
| `1w` | Cửa sổ cố định 7 ngày |

Đây là duration cố định, không phải lịch tháng theo số ngày thực tế. Không giả định `1d` tự hiểu ngày địa phương hoặc `1w` tự bắt đầu vào thứ Hai.

### 3.2. Hàm aggregate và selector

`GROUP BY time()` cần một hàm aggregate hoặc selector trong `SELECT`. Một số hàm hay gặp:

| Hàm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| `MEAN(field)` | Trung bình trong cửa sổ | Nhiệt độ trung bình 15 phút |
| `MIN(field)` / `MAX(field)` | Cực tiểu/cực đại | Nhiệt độ thấp nhất/cao nhất |
| `SUM(field)` | Tổng | Tổng năng lượng trong giờ |
| `COUNT(field)` | Số giá trị field có mặt | Số lần ghi trong cửa sổ |
| `FIRST(field)` / `LAST(field)` | Giá trị đầu/cuối theo thời gian | Trạng thái/giá trị gần cuối cửa sổ |
| `MEDIAN(field)` | Trung vị | Giảm ảnh hưởng của outlier |
| `PERCENTILE(field, n)` | Phân vị | p95 latency nếu engine hỗ trợ hàm này |

Kiểm tra hàm được hỗ trợ trong đúng phiên bản/engine, nhất là khi dùng InfluxDB 3 InfluxQL compatibility. Không trộn raw field với aggregate trong cùng `SELECT` nếu cú pháp/engine không cho phép.

### 3.3. Một cửa sổ có thể có nhiều aggregate

```sql
SELECT
  MEAN("temperature_c"),
  MIN("temperature_c"),
  MAX("temperature_c"),
  COUNT("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(15m);
```

Mỗi hàng kết quả đại diện cho một cửa sổ 15 phút; các cột aggregate mô tả những point nằm trong cửa sổ ấy. `COUNT("temperature_c")` đếm số giá trị field được ghi, không phải số giây trong cửa sổ và cũng không chứng minh cảm biến đã gửi đều đặn.

### 3.4. Chọn interval theo tần suất nguồn và mục tiêu

| Dữ liệu nguồn | Câu hỏi | Interval khởi đầu có thể thử |
|---|---|---|
| CPU mỗi 10 giây | Xu hướng theo phút | `1m` hoặc `5m` |
| Nhiệt độ mỗi phút | Biến động theo ca | `5m` hoặc `15m` |
| Sự kiện rời rạc | Đếm số sự kiện theo giờ | `1h` |
| Năng lượng/counter mỗi 30 giây | Tổng hợp theo ngày | `1h` hoặc `1d`, tùy semantics counter |

Interval quá lớn làm mất chi tiết biến động; interval quá nhỏ có thể tạo nhiều hàng rỗng và tăng chi phí truy vấn. Chọn interval theo độ phân giải mà dashboard/cảnh báo thực sự cần, không theo thói quen.

## 4. Kết hợp GROUP BY tag và time

Đây là mẫu phổ biến nhất cho metrics nhiều thiết bị: mỗi tag group có một chuỗi tổng hợp theo thời gian.

### 4.1. Mỗi site có một chuỗi 15 phút

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
GROUP BY time(15m), "site";
```

Kết quả logic:

| time (UTC, đầu cửa sổ) | site | mean |
|---|---|---:|
| 08:00 | plant-a | 26.7 |
| 08:15 | plant-a | 27.1 |
| 08:30 | plant-a | 26.9 |
| 08:00 | plant-b | 29.0 |
| 08:15 | plant-b | 29.4 |
| 08:30 | plant-b | 29.2 |

Trong CLI v1/v2, kết quả thường được chia thành các series có phần `tags: site=...`; trong kết quả dạng bảng/API, tag keys có thể xuất hiện thành cột group key. Điều quan trọng là mỗi nhóm site có chuỗi cửa sổ riêng.

### 4.2. Nhóm theo nhiều chiều và thời gian

```sql
SELECT
  MEAN("temperature_c"),
  MAX("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
GROUP BY time(15m), "site", "line"
fill(null);
```

Mỗi chuỗi kết quả tương ứng một cặp `site + line`. Nếu mỗi site có 10 line và mỗi line có 20 device, thêm tag `device` vào nhóm có thể tăng số chuỗi từ khoảng 20 lên khoảng 400. Hãy chỉ nhóm đến mức cần cho câu hỏi phân tích.

### 4.3. Lọc tag trước, sau đó nhóm phần còn lại

Muốn xem các dây chuyền ở `plant-a` theo 5 phút:

```sql
SELECT MAX("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
GROUP BY time(5m), "line";
```

Điều kiện tag trong `WHERE` thu hẹp dữ liệu đầu vào. `GROUP BY "line"` giữ các line riêng biệt trong site đã chọn. Đây là mẫu hữu ích khi dashboard có bộ lọc site và panel cần một chuỗi cho từng line.

## 5. Căn chỉnh cửa sổ: vì sao timestamp có thể nằm ngoài WHERE?

Đây là điểm dễ gây hiểu nhầm nhất của `GROUP BY time()`.

**Ranh giới cửa sổ được căn theo các mốc thời gian preset**, độc lập với `WHERE`. `WHERE` lọc các point thô được phép tham gia aggregate; `time()` quyết định point thuộc cửa sổ nào và timestamp trả về là **đầu cửa sổ**. Do đó timestamp kết quả có thể sớm hơn thời điểm bắt đầu `WHERE`, nhưng aggregate chỉ tính những point thỏa điều kiện `WHERE`.

### 5.1. Ví dụ cửa sổ 12 phút

Giả sử một cảm biến có point tại:

| Timestamp | water_level |
|---|---:|
| 00:00 UTC | 8.120 |
| 00:06 UTC | 8.005 |
| 00:12 UTC | 7.887 |
| 00:18 UTC | 7.762 |

Chạy:

```sql
SELECT COUNT("water_level")
FROM "h2o_feet"
WHERE
  "location" = 'coyote_creek'
  AND time >= '2015-08-18T00:06:00Z'
  AND time <  '2015-08-18T00:18:00Z'
GROUP BY time(12m);
```

Các cửa sổ cố định vẫn là:

| Cửa sổ | Point thỏa WHERE nằm trong cửa sổ | Timestamp kết quả |
|---|---|---|
| `[00:00, 00:12)` | 00:06 (8.005) | 00:00 |
| `[00:12, 00:24)` | 00:12 (7.887) | 00:12 |

Kết quả:

```text
time                   count
2015-08-18T00:00:00Z   1
2015-08-18T00:12:00Z   1
```

Timestamp `00:00` không có nghĩa query đã lấy point 00:00. Nó chỉ là **nhãn đầu cửa sổ**; point 00:00 bị loại bởi `WHERE time >= 00:06`.

### 5.2. Cửa sổ là nửa mở

Một cửa sổ thời gian được hiểu theo dạng `[start, end)`: bao gồm điểm đúng tại đầu cửa sổ và không bao gồm điểm đúng tại cuối cửa sổ. Ví dụ:

- `time(12m)` ở mốc 00:00 tạo cửa sổ `[00:00, 00:12)`.
- Point tại đúng 00:12 thuộc cửa sổ kế tiếp `[00:12, 00:24)`.

Để chia một khoảng truy vấn thành các đoạn liền kề không đếm trùng điểm ở biên, ưu tiên điều kiện:

```sql
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
```

Nếu dùng `<= end` trong cả hai query kế tiếp, point nằm đúng mốc end có thể xuất hiện ở cả hai kết quả. Dùng nửa mở giúp ghép các cửa sổ liên tục và dễ đối soát.

### 5.3. Cửa sổ đầu/cuối có thể chỉ chứa một phần dữ liệu

Nếu `WHERE` bắt đầu giữa cửa sổ, hàng đầu tiên vẫn có timestamp đầu cửa sổ nhưng chỉ aggregate phần point từ thời điểm bắt đầu query. Tương tự, cửa sổ cuối có thể chỉ chứa point đến thời điểm kết thúc query.

Khi hiển thị biểu đồ, đừng mặc định mỗi hàng luôn đại diện đủ 15 phút nếu thời gian truy vấn bắt đầu/kết thúc lệch khỏi biên. Để so sánh các khoảng đầy đủ, căn `WHERE` theo đúng biên cửa sổ hoặc sử dụng offset phù hợp.

## 6. Dịch chuyển ranh giới bằng time(interval, offset)

Mặc định, InfluxDB dùng các mốc tròn được căn theo epoch/preset boundary. `offset` dịch các mốc ấy tiến hoặc lùi một khoảng duration. Offset có thể dương hoặc âm.

### 6.1. Cú pháp và ví dụ

```sql
SELECT COUNT("water_level")
FROM "h2o_feet"
WHERE
  "location" = 'coyote_creek'
  AND time >= '2015-08-18T00:06:00Z'
  AND time <  '2015-08-18T00:18:00Z'
GROUP BY time(12m, 6m);
```

`time(12m, 6m)` dịch ranh giới 12 phút thêm 6 phút. Cửa sổ cần dùng lúc này là `[00:06, 00:18)`, khớp chính xác với `WHERE`, nên hai point 00:06 và 00:12 được tính chung và timestamp trả về là 00:06.

| Cấu hình | Ranh giới liên quan | Point được tính | Timestamp |
|---|---|---|---|
| `time(12m)` | 00:00–00:12 | 00:06 | 00:00 |
| `time(12m, 6m)` | 00:06–00:18 | 00:06 và 00:12 | 00:06 |

### 6.2. Offset dương và âm

Ví dụ cửa sổ một giờ dịch 15 phút:

```sql
-- Ranh giới dịch tiến 15 phút
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T04:00:00Z'
GROUP BY time(1h, 15m);

-- Ranh giới dịch lùi 15 phút
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T04:00:00Z'
GROUP BY time(1h, -15m);
```

Offset dương và âm đều hợp lệ; chọn dấu sao cho đầu cửa sổ khớp với ranh giới nghiệp vụ. Một offset có thể làm cửa sổ đầu tiên bắt đầu trước `WHERE` hoặc cửa sổ cuối nằm ngoài khoảng truy vấn. Những cửa sổ không có point hợp lệ sẽ không tạo aggregate có dữ liệu; kết quả rỗng/null còn phụ thuộc `fill()` và engine.

### 6.3. Căn ngày theo giờ Việt Nam

InfluxDB lưu timestamp theo UTC. Giờ Việt Nam (Asia/Ho_Chi_Minh) là UTC+7. Nếu muốn cửa sổ ngày 24 giờ bắt đầu lúc **00:00 giờ Việt Nam**, ranh giới tương ứng là 17:00 UTC của ngày trước. Có thể dịch cửa sổ ngày lùi 7 giờ:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-06T17:00:00Z'
  AND time <  '2026-12-07T17:00:00Z'
GROUP BY time(1d, -7h)
tz('Asia/Ho_Chi_Minh');
```

Ở đây:

- `time(1d, -7h)` đặt cửa sổ 24 giờ bắt đầu tại 17:00 UTC, tức 00:00 ngày tiếp theo theo giờ Việt Nam.
- `tz('Asia/Ho_Chi_Minh')` hiển thị timestamp kết quả với offset địa phương `+07:00`.
- `WHERE` vẫn dùng thời điểm UTC có `Z`, giúp ranh giới truy vấn rõ ràng.

Offset là duration cố định. Với timezone có DST, offset cố định không tự thay đổi theo mùa; phải cân nhắc lịch địa phương và kiểm tra các ngày chuyển DST. Việt Nam hiện không áp dụng DST, nhưng vẫn nên lưu timestamp UTC và chỉ chuyển timezone ở tầng truy vấn/hiển thị.

## 7. Xử lý khoảng trống bằng fill()

Một cửa sổ không có point có thể xuất hiện như khoảng trống trong chuỗi kết quả. `fill()` thay đổi cách biểu diễn những cửa sổ rỗng; nó **không tạo point thật** trong database và không chứng minh cảm biến đã đo được giá trị.

### 7.1. Các chế độ fill

| Cú pháp | Hành vi | Khi nào cân nhắc |
|---|---|---|
| Mặc định / `fill(null)` | Giữ timestamp cửa sổ, giá trị aggregate là null | Muốn thể hiện rõ thiếu dữ liệu |
| `fill(none)` | Bỏ hàng rỗng, không trả timestamp cho cửa sổ đó | Chỉ cần các cửa sổ có dữ liệu |
| `fill(0)` hoặc `fill(100)` | Thay aggregate null bằng số được chỉ định | Chỉ khi nghiệp vụ xác định giá trị thiếu tương đương số đó |
| `fill(previous)` | Dùng giá trị aggregate không-null gần nhất trước đó | Trạng thái giữ nguyên giữa hai lần cập nhật, nếu nghiệp vụ cho phép |
| `fill(linear)` | Nội suy tuyến tính giữa hai giá trị có dữ liệu | Xu hướng liên tục như nhiệt độ/độ ẩm khi giả định nội suy hợp lý |

Ví dụ giữ khoảng trống:

```sql
SELECT MAX("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(5m)
fill(null);
```

Ví dụ thay khoảng trống bằng 0:

```sql
SELECT SUM("event_count")
FROM "device_events"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(5m)
fill(0);
```

`fill(0)` chỉ phù hợp nếu không có event trong cửa sổ có nghĩa là **số event bằng 0**. Với cảm biến nhiệt độ, không có point thường có nghĩa là không nhận được phép đo; điền 0°C sẽ tạo thông tin sai.

### 7.2. fill(previous) không kéo dữ liệu từ ngoài query range

Giả sử cửa sổ 08:00 có giá trị 26.5, 08:05 rỗng và 08:10 có giá trị 27.0. `fill(previous)` có thể dùng 26.5 cho cửa sổ 08:05:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:15:00Z'
GROUP BY time(5m)
fill(previous);
```

Nhưng nếu rút ngắn `WHERE` để bắt đầu tại 08:05, giá trị 08:00 nằm ngoài query range. InfluxDB 1.x không dùng kết quả trước đó ngoài phạm vi truy vấn để lấp 08:05; cửa sổ đầu tiên vẫn có thể null. Nếu cần mang trạng thái từ trước khoảng truy vấn, phải mở rộng time range hoặc xử lý carry-forward ở tầng ứng dụng.

### 7.3. fill(linear) cần hai điểm biên

Nội suy tuyến tính cần một giá trị có dữ liệu ở trước và một giá trị có dữ liệu ở sau khoảng trống, cả hai phải nằm trong query range. Nếu một đầu mút nằm ngoài phạm vi, InfluxDB 1.x không đủ dữ liệu để nội suy các cửa sổ đó.

Không dùng `fill(linear)` cho:

- Counter tích lũy hoặc số lần sự kiện.
- Trạng thái Boolean rời rạc như online/offline.
- Sự kiện cảnh báo mà không có nghĩa giá trị thay đổi tuyến tính.

Nội suy là một **giả định toán học**, không phải phép đo mới. Nếu hiển thị giá trị nội suy trên dashboard, cần phân biệt với dữ liệu quan sát thực.

### 7.4. Fill không tạo dữ liệu khi toàn bộ khoảng truy vấn rỗng

Trong InfluxDB 1.x, nếu không có point nào nằm trong toàn bộ `WHERE` time range, `fill()` không tự ép truy vấn trả ra một dãy số. `fill()` xử lý cửa sổ rỗng trong một chuỗi có dữ liệu phù hợp, không thay thế việc kiểm tra nguồn ingest hoặc tình trạng thiết bị. Hành vi cụ thể có thể khác giữa engine/phiên bản; xác minh bằng truy vấn thử trên sản phẩm đang dùng.

## 8. Múi giờ và timestamp kết quả

### 8.1. Dữ liệu lưu UTC

InfluxDB lưu timestamp theo UTC. InfluxQL `tz()` thêm offset của timezone vào timestamp trả về, bao gồm DST nếu timezone có áp dụng. Ví dụ:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T01:00:00Z'
GROUP BY time(15m)
tz('Asia/Ho_Chi_Minh');
```

Timestamp đầu cửa sổ 00:00 UTC sẽ được hiển thị thành 07:00+07:00. `tz()` thay đổi cách biểu diễn timestamp kết quả; nó không thay đổi timestamp đã lưu.

### 8.2. tz() không thay thế offset căn cửa sổ

Hai việc khác nhau:

- `time(interval, offset)` quyết định **ranh giới cửa sổ**.
- `tz('Asia/Ho_Chi_Minh')` quyết định **timezone offset trong timestamp trả về**.

Nếu chỉ thêm `tz()` mà không điều chỉnh offset, cửa sổ `time(1d)` vẫn dựa trên mốc UTC/preset boundary. Muốn ngày địa phương bắt đầu lúc 00:00, phải căn cửa sổ bằng offset phù hợp như ví dụ `time(1d, -7h)`, sau đó dùng `tz()` để hiển thị.

### 8.3. Tuần và tháng không phải lịch địa phương

`time(1w)` là khoảng 7 ngày cố định được căn theo epoch; epoch Unix bắt đầu vào thứ Năm, nên cửa sổ tuần có thể bắt đầu thứ Năm UTC. Nó không tự hiểu tuần làm việc thứ Hai–Chủ nhật.

Tương tự, `1d` là 24 giờ cố định, không phải một ngày lịch có thể dài 23/25 giờ ở timezone có DST. Nếu báo cáo cần tuần/tháng lịch, cần chọn offset và khoảng truy vấn có chủ đích hoặc xử lý lịch ở tầng ứng dụng/BI; đừng giả định duration cố định tương đương calendar month.

## 9. Mẫu truy vấn thực tế

### 9.1. Nhiệt độ trung bình theo dây chuyền, mỗi 15 phút

```sql
SELECT
  MEAN("temperature_c"),
  MAX("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T16:00:00Z'
GROUP BY time(15m), "line"
fill(null);
```

### 9.2. Số sự kiện lỗi theo site, mỗi giờ

```sql
SELECT SUM("event_count")
FROM "device_events"
WHERE
  "severity" = 'error'
  AND time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY time(1h), "site"
fill(0);
```

Chỉ dùng `fill(0)` nếu pipeline đảm bảo mỗi event được ghi với `event_count` phù hợp và khoảng không có point đồng nghĩa không có event. Nếu nguồn có thể mất kết nối, không có point cũng có thể có nghĩa là **chưa thu thập được**; khi đó null an toàn hơn zero.

### 9.3. Lấy giá trị cuối trong mỗi cửa sổ

```sql
SELECT LAST("motor_rpm")
FROM "motor"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(5m), "device_id";
```

`LAST()` chọn giá trị có timestamp mới nhất trong mỗi nhóm. Nó phù hợp để tóm tắt giá trị gần cuối cửa sổ; nó không chứng minh rằng thiết bị đã gửi mẫu đúng vào cuối cửa sổ. Nếu cửa sổ không có mẫu, xem xét `fill()` theo ngữ nghĩa.

### 9.4. So sánh trung bình và cực đại theo site trong toàn ca

```sql
SELECT
  MEAN("temperature_c"),
  MAX("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'
GROUP BY "site";
```

Truy vấn này không chia cửa sổ thời gian. Mỗi site chỉ có một kết quả aggregate cho toàn bộ ca trong `WHERE`. Nếu muốn biểu đồ theo thời gian, thêm `time(15m)` vào `GROUP BY`.

### 9.5. Dùng wildcard khi cần phân tích từng series

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY *, time(5m);
```

Truy vấn này nhóm theo mọi tag keys và mỗi cửa sổ 5 phút. Chỉ chạy khi cần phân tích mọi series; nếu có tag `device_id` cho hàng nghìn cảm biến, kết quả có thể rất lớn. Ưu tiên tag tường minh và thêm filter `WHERE` để giới hạn tập thiết bị.

## 10. Khác biệt cần lưu ý giữa các thế hệ InfluxDB

| Sản phẩm | Mô hình dữ liệu và truy vấn | Điểm cần kiểm tra với GROUP BY |
|---|---|---|
| InfluxDB 1.x | Database, retention policy, measurement; InfluxQL là ngôn ngữ truy vấn chính | Dùng cú pháp `GROUP BY tag`/`time()` truyền thống; time grouping cần time range trong `WHERE` |
| InfluxDB 2.x | Bucket; Flux là trải nghiệm truy vấn mặc định, có InfluxQL compatibility qua API/DBRP mapping | Đảm bảo bucket có DBRP mapping phù hợp và endpoint InfluxQL tương thích được bật |
| InfluxDB 3 Core/Enterprise | Database/table; hỗ trợ InfluxQL compatibility cùng SQL | `GROUP BY` theo tag/time và `fill()` được tài liệu Core mô tả; kết quả query có thể thêm cột `iox::measurement` và các group keys |

Không suy rằng mọi InfluxDB Cloud/Clustered/Enterprise edition hỗ trợ cùng một tập InfluxQL chỉ vì cú pháp giống nhau. Xác định đúng sản phẩm, phiên bản, query endpoint và tính năng được hỗ trợ. Đặc biệt, không nhầm `GROUP BY` InfluxQL với `GROUP BY` SQL hoặc `group()`/`aggregateWindow()` của Flux; ba ngôn ngữ có cú pháp và semantics riêng.

### 10.1. Lưu ý result set của InfluxDB 3 Core

Khi query có `GROUP BY`, InfluxDB 3 Core có thể trả:

- Các cột được liệt kê trong `SELECT`.
- Cột `time` chứa timestamp của record/window.
- Cột `iox::measurement` chứa tên measurement/table.
- Các cột group key được chỉ định trong `GROUP BY`.

Khi tích hợp API hoặc dashboard, kiểm tra result schema thực tế thay vì giả định kết quả giống hệt CLI InfluxDB 1.x. Ví dụ CLI v1 có thể chia series thành nhiều block `tags: site=...`, trong khi API v3 trả group keys như cột.

## 11. Tối ưu và kiểm soát chất lượng kết quả

### 11.1. Giới hạn thời gian rõ ràng

Luôn thêm `WHERE time >= ... AND time < ...` cho truy vấn vận hành. Nó giới hạn lượng dữ liệu được đọc và làm rõ khoảng dữ liệu thô tham gia aggregate. Với InfluxDB 1.x/2.x, `GROUP BY time()` yêu cầu time range trong `WHERE`; InfluxDB 3 Core có default time range nhưng vẫn nên chỉ định tường minh để kết quả dễ dự đoán.

### 11.2. Chọn đúng tag keys

- Chỉ nhóm theo những tag cần trả lời câu hỏi.
- Dùng `WHERE` lọc site, line hoặc device trước khi nhóm.
- Tránh `GROUP BY *` trên measurement có nhiều tag/cardinality cao.
- Không nhóm theo field; nếu cần phân loại field liên tục, cân nhắc tạo tag band có miền giá trị nhỏ ở pipeline.

### 11.3. Chọn interval hợp lý

- Interval nhỏ tăng số hàng và có thể tạo nhiều cửa sổ trống.
- Interval lớn che mất spike ngắn hoặc biến động nhanh.
- Căn `WHERE` theo cửa sổ nếu cần so sánh đầy đủ các bucket.
- Với dữ liệu thưa, kiểm tra số point mỗi bucket và cách `fill()` trước khi diễn giải.

### 11.4. Không dùng fill để che lỗi ingest

Nếu hàng loạt cửa sổ nhiệt độ bị null, hãy kiểm tra Telegraf, MQTT/Kafka lag, API, timestamp và trạng thái thiết bị. `fill(0)` hoặc `fill(previous)` có thể làm dashboard trông liên tục trong khi nguồn đang mất dữ liệu. Dùng null khi thiếu dữ liệu mang ý nghĩa chưa biết; chỉ điền số khi domain xác nhận cách diễn giải đó.

### 11.5. Phân biệt aggregate với sample thực

`MEAN`, `MAX`, `COUNT`, `FIRST` và `LAST` tạo giá trị tổng hợp theo nhóm. Timestamp kết quả thường là đầu cửa sổ, không phải timestamp của point được chọn. Nếu cần thời điểm chính xác của sample lớn nhất/nhỏ nhất, kiểm tra chức năng selector phù hợp và result schema của engine; đừng đọc timestamp đầu cửa sổ như thời điểm spike xảy ra.

## 12. Bài tập thực hành và đáp án

### Bài A — Nhóm theo tag

Một measurement `environment` có tags `site`, `line`, `device` và field `temperature_c`. Viết query tính nhiệt độ trung bình theo site trong một ca 8 giờ.

**Đáp án:**

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'
GROUP BY "site";
```

### Bài B — Nhóm theo tag và thời gian

Tính nhiệt độ cao nhất theo từng line mỗi 10 phút, chỉ trong `plant-a`.

**Đáp án:**

```sql
SELECT MAX("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
GROUP BY time(10m), "line"
fill(null);
```

### Bài C — Giải thích timestamp

Query có `WHERE time >= 08:06 AND time < 08:18` và `GROUP BY time(12m)` trả hai timestamp `08:00` và `08:12`. Vì sao?

**Đáp án:** cửa sổ preset là `[08:00, 08:12)` và `[08:12, 08:24)`. `WHERE` chỉ giữ point từ 08:06 đến trước 08:18. Timestamp output là đầu cửa sổ, do đó hàng đầu là 08:00 dù không có point trước 08:06 được tính.

### Bài D — Căn ca bắt đầu lúc 06:00 giờ Việt Nam

Ca bắt đầu 06:00 Asia/Ho_Chi_Minh, tương ứng 23:00 UTC ngày hôm trước. Chọn offset để tạo cửa sổ 8 giờ bắt đầu tại mốc đó.

**Đáp án gợi ý:** thử `time(8h, -1h)` vì mốc 23:00 UTC lệch một giờ trước 00:00 UTC. Kết hợp `tz('Asia/Ho_Chi_Minh')` để hiển thị offset địa phương và kiểm tra các cửa sổ đầu/cuối bằng dữ liệu thực.

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-06T23:00:00Z'
  AND time <  '2026-12-07T07:00:00Z'
GROUP BY time(8h, -1h)
tz('Asia/Ho_Chi_Minh');
```

### Bài E — Chọn fill đúng

| Tình huống | Lựa chọn phù hợp | Vì sao |
|---|---|---|
| Đếm event; không có point nghĩa là không phát sinh event | Có thể `fill(0)` | Zero có nghĩa nghiệp vụ rõ |
| Cảm biến mất kết nối, không biết nhiệt độ | `fill(null)` | Không biến thiếu dữ liệu thành số đo |
| Trạng thái thiết bị chỉ gửi khi thay đổi | Có thể `fill(previous)` | Nếu trạng thái được hiểu là giữ nguyên cho tới event tiếp theo |
| Nhiệt độ biến thiên liên tục và cần đường xu hướng | Có thể `fill(linear)` | Chỉ khi nội suy được chấp nhận và đánh dấu là ước lượng |
| Chỉ cần các bucket có dữ liệu | `fill(none)` | Bỏ hàng rỗng |

## 13. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `GROUP BY "temperature_c"` lỗi hoặc không nhóm như mong muốn | `temperature_c` là field | Nhóm theo tag key; phân loại field ở pipeline nếu cần |
| Mỗi site có nhiều dòng ngoài dự kiến | Đang nhóm thêm tag khác hoặc `GROUP BY *` | Liệt kê tag keys cụ thể |
| Timestamp kết quả sớm hơn `WHERE` | Timestamp là đầu cửa sổ preset | Căn query range hoặc dùng offset; không coi là point trước range |
| Cửa sổ đầu/cuối có ít point | `WHERE` cắt ngang bucket | Căn `WHERE` theo boundary hoặc chấp nhận bucket partial |
| Kết quả ngày bắt đầu 07:00 thay vì 00:00 địa phương | `tz()` chỉ đổi cách hiển thị; cửa sổ vẫn UTC-aligned | Dùng offset phù hợp rồi `tz()` |
| Có nhiều hàng null | Bucket rỗng hoặc nguồn không gửi | Kiểm tra ingest; chọn fill đúng semantics |
| `fill(previous)` không lấy giá trị trước khoảng query | Giá trị trước nằm ngoài `WHERE` | Mở rộng time range hoặc carry-forward ở tầng khác |
| `fill(linear)` không lấp đầu/cuối | Thiếu một điểm biên trong query range | Mở rộng range hoặc giữ null |
| `fill(0)` làm biểu đồ trông như thiết bị đo 0 | Giá trị thiếu bị diễn giải thành zero | Dùng null cho sensor nếu không có phép đo |
| Query chậm hoặc trả quá nhiều series | Interval quá nhỏ, nhóm nhiều tag/cardinality cao | Thu hẹp time range, filter tag, giảm chiều nhóm |
| InfluxDB 2 không tìm thấy measurement | Bucket chưa có DBRP mapping cho InfluxQL | Kiểm tra DBRP và endpoint tương thích |
| Kết quả v3 có thêm cột `iox::measurement` | Result schema của InfluxDB 3 | Xử lý cột metadata theo API/result format của v3 |

## 14. Checklist trước khi đưa query vào dashboard

- [ ] Đã xác nhận tag keys dùng để nhóm; không nhầm tag với field.
- [ ] Aggregate/selector trong `SELECT` phù hợp câu hỏi nghiệp vụ.
- [ ] `WHERE` có time range tường minh, tốt nhất dùng `>= start` và `< end`.
- [ ] Đã xác định cửa sổ cố định và timestamp output là đầu cửa sổ.
- [ ] `offset` được tính theo UTC và đã kiểm tra mốc đầu/cuối.
- [ ] Nếu cần ngày/ca địa phương, đã tách logic căn cửa sổ khỏi hiển thị timezone.
- [ ] `fill()` được chọn theo nghĩa dữ liệu; không thay missing sensor readings bằng zero tùy tiện.
- [ ] Đã kiểm tra `fill(previous)`/`fill(linear)` ở biên query range.
- [ ] Số tag combinations và số bucket không vượt ngân sách truy vấn.
- [ ] Query đã được thử trên đúng sản phẩm/phiên bản InfluxDB và đúng endpoint InfluxQL.

## Tài liệu chính thức để đối chiếu

1. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — `GROUP BY` tag, time intervals, offset, fill và timezone.
2. [InfluxDB 2 OSS — GROUP BY clause](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/group-by/) — InfluxQL compatibility cho bucket/DBRP và cách nhóm theo tag/time.
3. [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/) — group expressions, time windows, offset, fill và result set.
4. [InfluxDB 3 Core — InfluxQL date and time functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/date-time/) — `time()` và `tz()`.
5. [InfluxDB 3 Core — InfluxQL functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/) — aggregate, selector và các hàm InfluxQL được hỗ trợ.

**Ghi nhớ:** `GROUP BY tag` tạo nhóm theo chiều dữ liệu; `GROUP BY time()` tạo nhóm theo cửa sổ thời gian; kết hợp hai loại để có chuỗi tổng hợp cho từng nhóm. `WHERE` lọc point thô, còn `time()` căn cửa sổ và đặt timestamp kết quả. Offset dịch ranh giới; `fill()` chỉ thay cách biểu diễn cửa sổ rỗng; `tz()` định dạng thời gian hiển thị. Khi tách rõ các vai trò này, kết quả InfluxQL sẽ dễ kiểm chứng và không đánh tráo khoảng trống thành dữ liệu đo thật.
