# ORDER BY, LIMIT, SLIMIT và phân biệt điểm với chuỗi

> **Chương:** InfluxQL  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Hiểu cách InfluxQL sắp xếp điểm theo thời gian, giới hạn số điểm và số chuỗi kết quả, phân trang bằng OFFSET/SOFFSET; phân biệt đúng **point** với **series** để tránh đọc sai kết quả khi một measurement có nhiều tag set.

## 1. Bài toán: lấy dữ liệu mới nhất mà không cắt nhầm chuỗi

Một cụm máy chủ có measurement `cpu`. Mỗi host có nhiều CPU logic, mỗi điểm đo chứa các field như `usage_user` và `usage_idle`. Dashboard muốn lấy 5 lần đo gần nhất cho từng host/CPU để hiển thị tình trạng hiện tại.

Một câu query như:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
LIMIT 5
```

không đồng nghĩa “lấy 5 dòng mới nhất của toàn bộ measurement”. InfluxQL tổ chức kết quả theo **series**. Nếu measurement có nhiều tag set, `LIMIT 5` giới hạn số điểm trong từng series; query có thể trả nhiều hơn 5 dòng tổng cộng. Nếu muốn điểm mới nhất, cần sắp xếp giảm dần theo thời gian:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 5
```

Nếu muốn giới hạn thêm số series, dùng `SLIMIT`. Đây là hai trục độc lập:

- `LIMIT` giới hạn số **point** được trả trong mỗi series.
- `SLIMIT` giới hạn số **series** được trả về.

Để dùng đúng hai clause, trước hết phải hiểu point và series khác nhau như thế nào.

## 2. Phân biệt point và series

### 2.1. Point là một lần ghi tại một timestamp

Một point trong InfluxDB gồm measurement, tag set, timestamp và một hoặc nhiều field key/value.

```text
cpu,host=app-01,cpu=cpu-total usage_user=21.4,usage_idle=78.6 1760000000000000000
cpu,host=app-01,cpu=cpu-total usage_user=24.1,usage_idle=75.9 1760000010000000000
cpu,host=app-02,cpu=cpu-total usage_user=18.0,usage_idle=82.0 1760000000000000000
```

Có ba point trong ví dụ:

1. Host `app-01` tại timestamp thứ nhất.
2. Host `app-01` tại timestamp thứ hai.
3. Host `app-02` tại timestamp thứ nhất.

Hai point đầu có cùng measurement và tag set nhưng timestamp khác nhau. Point thứ ba có tag set khác nên thuộc series khác.

### 2.2. Series được xác định bởi measurement và tag set

**Series key** là tổ hợp measurement và toàn bộ tag key/value. Timestamp và field value không nằm trong series key.

| Measurement | Tag set | Timestamp | Field set | Series |
|---|---|---|---|---|
| `cpu` | `host=app-01,cpu=cpu-total` | T1 | user=21.4, idle=78.6 | A |
| `cpu` | `host=app-01,cpu=cpu-total` | T2 | user=24.1, idle=75.9 | A |
| `cpu` | `host=app-02,cpu=cpu-total` | T1 | user=18.0, idle=82.0 | B |

Ba point chỉ tạo **hai series**. Series A chứa hai point; series B có một point.

Một series có thể có nhiều field key. `usage_user` và `usage_idle` là hai field trong point của cùng series; chúng không tự tạo hai series khác nhau.

### 2.3. Tag set thay đổi thì series thay đổi

Với measurement `cpu`:

- `host=app-01,cpu=cpu-total` là một tag set.
- `host=app-01,cpu=cpu0` là tag set khác.
- `host=app-02,cpu=cpu-total` là tag set khác.

Nếu thay giá trị tag `host` hoặc `cpu`, dữ liệu thuộc một series khác. Nếu chỉ thay timestamp hoặc field value, vẫn thuộc series cũ.

```mermaid
flowchart TD
    M["Measurement: cpu"] --> A["Tag set A: host=app-01, cpu=cpu-total"]
    M --> B["Tag set B: host=app-01, cpu=cpu0"]
    M --> C["Tag set C: host=app-02, cpu=cpu-total"]
    A --> A1["Point tại T1"]
    A --> A2["Point tại T2"]
    A --> A3["Point tại T3"]
    B --> B1["Point tại T1"]
    C --> C1["Point tại T1"]
```

Vì vậy, point count trả lời có bao nhiêu lần đo/record được trả về; series count trả lời có bao nhiêu tổ hợp measurement + tag set tham gia kết quả. Không dùng hai khái niệm này thay thế nhau. Đây là nền tảng để hiểu `LIMIT` và `SLIMIT`.

## 3. ORDER BY: sắp xếp theo thời gian

### 3.1. Mặc định là thời gian tăng dần

Trong InfluxQL, kết quả `SELECT` mặc định được sắp theo `time` tăng dần trong từng series. Điểm cũ xuất hiện trước, điểm mới xuất hiện sau.

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= now() - 30m
  AND "site" = 'hn_plant'
LIMIT 10
```

Query trên trả các điểm theo thứ tự thời gian mặc định, tức là từ cũ tới mới trong phạm vi được chọn. Nếu dashboard cần điểm mới nhất trước, phải chỉ định:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= now() - 30m
  AND "site" = 'hn_plant'
ORDER BY time DESC
LIMIT 10
```

`DESC` là giảm dần: timestamp mới hơn đứng trước. `ASC` là tăng dần; có thể viết tường minh `ORDER BY time ASC`, nhưng đó cũng là mặc định.

### 3.2. ORDER BY chỉ sắp xếp theo time

InfluxQL hỗ trợ sắp xếp theo `time`, không phải tùy ý theo tag hoặc field:

```sql
-- ĐÚNG: sắp xếp theo timestamp
SELECT "temperature_c"
FROM "environment"
ORDER BY time DESC;

-- KHÔNG HỖ TRỢ như một ORDER BY thông thường:
SELECT "temperature_c"
FROM "environment"
ORDER BY "temperature_c" DESC;

-- KHÔNG HỖ TRỢ:
SELECT "temperature_c"
FROM "environment"
ORDER BY "site" ASC;
```

Nếu cần xếp hạng thiết bị theo nhiệt độ, dùng hàm/aggregate phù hợp trong InfluxQL hoặc lấy một tập dữ liệu đã giới hạn rồi sắp xếp ở ứng dụng. Không giả định `ORDER BY` của InfluxQL có đầy đủ khả năng như SQL quan hệ.

### 3.3. ORDER BY áp dụng trong từng series

Một measurement có thể có nhiều series. `ORDER BY time DESC` sắp điểm theo thời gian trong mỗi series. Không nên hiểu rằng tất cả điểm của mọi host sẽ được trộn vào một danh sách toàn cục rồi sort duy nhất theo time.

Ví dụ có hai series A và B:

```text
Series A (host=app-01): T1, T2, T3
Series B (host=app-02): T1, T2, T3
```

Với `ORDER BY time DESC`, thứ tự điểm trong mỗi series là `T3, T2, T1`. Kết quả client hiển thị các series thành từng nhóm; thứ tự các nhóm không phải cơ chế xếp hạng host theo thời gian mới nhất. Nếu ứng dụng cần bảng toàn cục theo timestamp, cần hiểu cấu trúc result series và merge/sort ở client sau khi giới hạn dữ liệu phù hợp.

### 3.4. ORDER BY kết hợp time range

Để tránh quét dữ liệu không cần thiết, luôn giới hạn time range:

```sql
SELECT "usage_user", "usage_system"
FROM "cpu"
WHERE time >= now() - 15m
  AND time < now()
ORDER BY time DESC
LIMIT 6;
```

Điều kiện `time` xác định khoảng dữ liệu có thể tham gia query. `ORDER BY time DESC` quyết định hướng sắp xếp điểm trong khoảng đó. `LIMIT 6` giới hạn số point theo từng series, không thay thế bộ lọc thời gian.

## 4. LIMIT và OFFSET: giới hạn hoặc bỏ qua point

### 4.1. LIMIT giới hạn point trong mỗi series

Cú pháp:

```sql
SELECT_clause
FROM_clause
[WHERE_clause]
[GROUP_BY_clause]
[ORDER_BY_clause]
LIMIT <N>
```

`N` là số nguyên không âm chỉ định số điểm tối đa được trả về cho **mỗi series** của kết quả. Nếu query chỉ có một series, kết quả có tối đa N point. Nếu query có nhiều series, tổng số dòng có thể lớn hơn N.

Ví dụ:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 3;
```

Giả sử query khớp bốn series: `app-01/cpu-total`, `app-01/cpu0`, `app-02/cpu-total` và `app-03/cpu-total`. Mỗi series có ít nhất ba point trong khoảng thời gian:

| Series | Point tối đa |
|---|---:|
| app-01 / cpu-total | 3 |
| app-01 / cpu0 | 3 |
| app-02 / cpu-total | 3 |
| app-03 / cpu-total | 3 |
| **Tổng tối đa** | **12** |

Do đó `LIMIT 3` không có nghĩa query trả tối đa ba dòng trên toàn measurement. Nó giới hạn ba point cho mỗi series.

### 4.2. OFFSET bỏ qua point đầu tiên trong mỗi series

Cú pháp:

```sql
SELECT_clause
FROM_clause
[WHERE_clause]
[GROUP_BY_clause]
[ORDER_BY_clause]
LIMIT <N> OFFSET <M>
```

`OFFSET M` bỏ qua M point trong kết quả của **mỗi series**, rồi `LIMIT N` lấy tối đa N point tiếp theo.

Ví dụ:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= now() - 1h
ORDER BY time DESC
LIMIT 5 OFFSET 10;
```

Với mỗi series cảm biến, query bỏ qua 10 điểm mới nhất trong time range rồi trả tối đa 5 điểm tiếp theo. Nếu có ba series phù hợp, có thể nhận tối đa 15 point.

Nếu bỏ `ORDER BY time DESC`, OFFSET áp dụng trên thứ tự mặc định tăng dần: bỏ các điểm cũ nhất trước, không phải các điểm mới nhất.

### 4.3. LIMIT không thay thế WHERE

`LIMIT` chỉ giới hạn lượng point được trả theo series; nó không có nghĩa database chỉ đọc đúng N điểm hoặc không cần time filter. Với dữ liệu lớn, hãy dùng `WHERE time ...` và tag filter để khoanh vùng dữ liệu trước khi chọn số điểm trả về.

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= now() - 1h
  AND time < now()
  AND "site" = 'hn_plant'
ORDER BY time DESC
LIMIT 10;
```

## 5. SLIMIT và SOFFSET: giới hạn hoặc bỏ qua series

### 5.1. SLIMIT giới hạn số series

Cú pháp:

```sql
SELECT_clause
FROM_clause
[WHERE_clause]
[GROUP_BY_clause]
[ORDER_BY_clause]
SLIMIT <N>
```

`SLIMIT N` giới hạn số **series** được trả về. Nó không giới hạn số point trong từng series.

```sql
SELECT "water_level"
FROM "h2o_feet"
SLIMIT 2;
```

Nếu measurement `h2o_feet` có nhiều tag set `location`, query chỉ trả tối đa hai series phù hợp. Mỗi series vẫn có thể chứa nhiều point trong time range nếu không có `LIMIT`.

### 5.2. SOFFSET bỏ qua series

`SOFFSET M` bỏ qua M series đầu tiên trong tập series của kết quả. Kết hợp `SLIMIT N` để lấy một đoạn series:

```sql
SELECT "water_level"
FROM "h2o_feet"
SLIMIT 2 SOFFSET 1;
```

Câu query bỏ qua một series rồi trả tối đa hai series tiếp theo. Nó không bỏ qua point bên trong mỗi series. Để giới hạn point trong từng series đồng thời giới hạn số series, kết hợp thêm `LIMIT`:

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE time >= now() - 7d
ORDER BY time DESC
LIMIT 10
SLIMIT 3;
```

Kết quả có tối đa ba series, mỗi series tối đa mười point trong time range; tổng tối đa lý thuyết là 30 point nếu mỗi series có đủ dữ liệu.

### 5.3. SLIMIT không phải top-N series

`SLIMIT 5` không có nghĩa “năm thiết bị hoạt động nhiều nhất”, “năm host mới nhất” hay “năm tag value lớn nhất”. Nó giới hạn số series được trả theo cách lựa chọn của engine/query; InfluxQL không cung cấp `ORDER BY tag` để xếp hạng series.

Nếu cần chọn đúng một tập thiết bị, lọc tag rõ ràng:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND ("device_id" = 's07' OR "device_id" = 's08' OR "device_id" = 's09')
ORDER BY time DESC
LIMIT 5;
```

Đừng dùng `SLIMIT` thay cho điều kiện lọc nghiệp vụ. Với dashboard cần kết quả nhất quán, lọc bằng tag và time range rõ ràng rồi mới dùng `SLIMIT` như giới hạn bảo vệ.

## 6. Phối hợp bốn clause: LIMIT, OFFSET, SLIMIT, SOFFSET

Bốn clause điều khiển hai chiều khác nhau:

| Clause | Đối tượng | Ý nghĩa |
|---|---|---|
| `LIMIT N` | Point | Trả tối đa N point cho mỗi series |
| `OFFSET M` | Point | Bỏ qua M point đầu trong mỗi series |
| `SLIMIT N` | Series | Trả tối đa N series |
| `SOFFSET M` | Series | Bỏ qua M series đầu |

Ví dụ đầy đủ:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 2h
  AND time < now()
ORDER BY time DESC
LIMIT 20 OFFSET 10
SLIMIT 5 SOFFSET 2;
```

Diễn giải:

1. Chọn dữ liệu measurement `cpu` trong hai giờ gần nhất.
2. Sắp điểm theo timestamp giảm dần trong từng series.
3. Bỏ qua 10 point đầu của mỗi series.
4. Lấy tối đa 20 point tiếp theo cho mỗi series.
5. Bỏ qua hai series đầu trong tập series kết quả.
6. Trả tối đa năm series tiếp theo.

Nếu năm series đều có đủ điểm, số point tối đa là 100. Không nhân thêm `SOFFSET` vào số point; `SOFFSET` chỉ bỏ series.

```mermaid
flowchart TD
    A["Tập dữ liệu measurement sau WHERE"] --> B["Nhóm theo series"]
    B --> C["Sắp xếp point theo time trong từng series"]
    C --> D["OFFSET: bỏ M point"]
    D --> E["LIMIT: lấy tối đa N point/series"]
    E --> F["SOFFSET: bỏ M series"]
    F --> G["SLIMIT: lấy tối đa N series"]
    G --> H["Kết quả query"]
```

Sơ đồ giúp hình dung hai trục point/series; thứ tự nội bộ thực tế còn phụ thuộc kế hoạch truy vấn và cách engine tạo kết quả. Dựa vào định nghĩa từng clause để hiểu giới hạn, không dùng sơ đồ như cam kết về thứ tự vật lý hoặc thứ tự tag set.

## 7. GROUP BY: point có thể là điểm đo hay điểm tổng hợp theo cửa sổ

Một query có `GROUP BY time()` tạo các giá trị tổng hợp theo cửa sổ thời gian. Kết quả mỗi bucket thời gian được trả như một point kết quả cho mỗi series/group.

```sql
SELECT mean("temperature_c")
FROM "environment"
WHERE time >= now() - 24h
GROUP BY time(1h), "site"
ORDER BY time DESC
LIMIT 12
SLIMIT 3;
```

Giải thích:

- `mean("temperature_c")` tính trung bình trong từng cửa sổ.
- `GROUP BY time(1h)` chia thời gian thành cửa sổ một giờ.
- `"site"` giữ các nhóm theo site.
- `ORDER BY time DESC` sắp cửa sổ mới hơn trước trong mỗi series/group.
- `LIMIT 12` giới hạn tối đa 12 điểm tổng hợp cho mỗi series kết quả.
- `SLIMIT 3` giới hạn tối đa ba series kết quả.

Ở đây một “point” trả về là **điểm tổng hợp** (một giá trị mean tại một bucket thời gian), không phải một raw point nguồn. Vì thế `LIMIT 12` có thể tương đương tối đa 12 bucket giờ trên mỗi series, chứ không phải chỉ 12 phép đo cảm biến ban đầu.

### 7.1. Khoảng GROUP BY time và số bucket

Nếu query 24 giờ với `time(1h)`, có tối đa khoảng 24 cửa sổ một giờ trong phạm vi, tùy ranh giới cửa sổ, điều kiện WHERE, timezone/offset và dữ liệu thực có. `LIMIT 12` chọn tối đa 12 điểm tổng hợp cho mỗi series. Khi dùng DESC, chúng là các điểm tổng hợp mới hơn trong thứ tự kết quả.

Không giả định query luôn trả đủ 24 bucket. Nếu không có dữ liệu trong bucket, kết quả còn phụ thuộc hàm tổng hợp và `fill()`. `LIMIT` không tự tạo các bucket rỗng.

### 7.2. Selector và aggregate

Các hàm selector như `last()`, `first()`, `max()`, `min()` và aggregate như `mean()`, `sum()`, `count()` thay đổi cách tạo điểm kết quả. `LIMIT` áp dụng lên điểm của kết quả query, không phải cơ chế giới hạn số raw point engine phải đọc để tính aggregate.

Ví dụ `SELECT last("temperature_c") FROM "environment" GROUP BY "site"` trả một giá trị cuối cho mỗi group/site; thêm `SLIMIT 3` giới hạn số series/group được trả. Nếu muốn lấy nhiều lần đo thô gần nhất, dùng field trực tiếp cùng `ORDER BY time DESC LIMIT N`, không dùng `last()`.

## 8. Ví dụ thực hành với dữ liệu h2o_feet

Measurement sample `h2o_feet` thường có tag `location` và field `water_level`. Đây là dataset thường dùng trong tài liệu InfluxDB để minh họa query theo series.

### 8.1. Xem các series hiện có

```sql
SHOW SERIES FROM "h2o_feet";
```

Mỗi series tương ứng một tổ hợp measurement và tag set. Nếu chỉ có tag `location` với hai giá trị, có thể có hai series; dataset thực tế có thể có nhiều tag hơn hoặc khác biệt tùy bản tải.

### 8.2. Lấy năm point mới nhất của một location

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
ORDER BY time DESC
LIMIT 5;
```

Vì điều kiện tag giới hạn location, query thường chỉ nhắm tới một series tương ứng. `LIMIT 5` khi đó trả tối đa năm point trong series này.

### 8.3. Lấy năm point đầu tiên trong time range

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
  AND time >= '2019-08-18T00:00:00Z'
  AND time < '2019-08-19T00:00:00Z'
LIMIT 5;
```

Không có `ORDER BY time DESC` nên thứ tự mặc định là tăng dần; query trả tối đa năm điểm sớm nhất trong time range cho series đó.

### 8.4. Giới hạn series và point đồng thời

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE time >= now() - 30d
ORDER BY time DESC
LIMIT 4
SLIMIT 2;
```

Query có tối đa hai series, mỗi series tối đa bốn point. Nếu measurement chỉ có một series trong phạm vi, kết quả chỉ có một series; nếu một series có ít hơn bốn point, kết quả series đó có ít hơn bốn dòng.

### 8.5. Dùng SOFFSET để kiểm tra nhóm series kế tiếp

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE time >= now() - 30d
SLIMIT 2 SOFFSET 2;
```

Query bỏ qua hai series rồi lấy tối đa hai series tiếp theo. Nó hữu ích để khám phá tập kết quả trong lab, nhưng không nên dùng như API pagination ổn định cho dashboard khi dữ liệu/series thay đổi.

## 9. Phân trang kết quả và giới hạn của OFFSET

### 9.1. OFFSET dễ hiểu nhưng có thể làm trang dịch chuyển

Giả sử dashboard lấy page 1:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= now() - 1h
ORDER BY time DESC
LIMIT 10 OFFSET 0;
```

Page 2:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= now() - 1h
ORDER BY time DESC
LIMIT 10 OFFSET 10;
```

Nếu có point mới được ghi giữa hai request, vị trí của các point trong thứ tự DESC thay đổi. Page 2 có thể lặp một số điểm từ page 1 hoặc bỏ qua điểm tùy cách dữ liệu thay đổi. Đây là vấn đề thường gặp của offset pagination trên tập dữ liệu đang ghi liên tục.

### 9.2. Giữ time range cố định

Để giảm dịch chuyển, chụp một mốc thời gian ở đầu phiên phân trang:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T09:00:00Z'
ORDER BY time DESC
LIMIT 10 OFFSET 0;
```

Trang kế tiếp dùng đúng time range đó và `OFFSET 10`. Cách này giữ phạm vi dữ liệu ổn định hơn nếu các point trong khoảng đã được ghi xong, nhưng vẫn có thể thay đổi nếu dữ liệu đến trễ, bị ghi lại hoặc bị xóa do retention.

### 9.3. Cursor theo timestamp

Với một series cụ thể, có thể dùng timestamp của point cuối trang trước làm cursor:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND "device_id" = 's07'
  AND time < '2026-12-07T08:42:10Z'
ORDER BY time DESC
LIMIT 10;
```

Cách này tránh phải bỏ qua một số lượng point lớn. Tuy nhiên, nếu nhiều point trong cùng series có timestamp trùng nhau hoặc query có nhiều series, chỉ dùng timestamp có thể bỏ sót point cùng thời điểm ở ranh giới. InfluxQL chỉ sort theo time, không hỗ trợ tie-breaker tùy ý theo tag/field; ứng dụng phải chọn time precision/identity và chiến lược phân trang phù hợp.

**Khuyến nghị:** với dashboard live, thường chỉ cần truy vấn time range gần nhất và LIMIT nhỏ. Với export lớn, chia theo time window cố định, lưu checkpoint và xử lý theo cửa sổ; không dùng OFFSET rất lớn như cơ chế đọc dữ liệu vô hạn.

### 9.4. SOFFSET không phải cursor theo series

`SOFFSET` bỏ qua một số series trong tập kết quả; InfluxQL không có `ORDER BY tag` để ứng dụng định nghĩa thứ tự series theo tên, mức độ hoạt động hoặc timestamp. Khi tập series thay đổi, page series có thể dịch chuyển. Nếu cần danh sách thiết bị cụ thể, hãy lọc tag rõ ràng hoặc lấy metadata series riêng rồi query từng nhóm theo yêu cầu.

## 10. Các lỗi hiểu sai thường gặp

| Cách hiểu sai | Thực tế |
|---|---|
| `LIMIT 5` trả tối đa 5 dòng toàn query | Giới hạn tối đa 5 point **mỗi series** |
| `SLIMIT 5` trả 5 point | Giới hạn tối đa 5 **series** |
| Series là một point | Series là measurement + tag set; chứa nhiều point theo thời gian |
| Field key tạo series riêng | Field key không thuộc series key |
| `ORDER BY time DESC` trộn mọi series thành một danh sách toàn cục | Sắp điểm theo thời gian trong từng series |
| Không có ORDER BY nghĩa là mới nhất trước | Mặc định time tăng dần |
| `ORDER BY "temperature" DESC` được hỗ trợ như SQL | InfluxQL chỉ hỗ trợ ORDER BY time |
| `OFFSET 10` bỏ 10 series | Bỏ 10 point trong mỗi series |
| `SOFFSET 10` bỏ 10 point | Bỏ 10 series |
| `LIMIT` thay thế time predicate | LIMIT giới hạn output, WHERE time khoanh vùng dữ liệu |
| `GROUP BY time()` làm LIMIT áp vào raw point | LIMIT áp lên điểm kết quả tổng hợp theo series |
| `SLIMIT` chọn top-N thiết bị mới nhất | Không; không có ORDER BY tag để xếp hạng series |
| OFFSET pagination luôn ổn định | Point mới, backfill hoặc retention có thể làm trang dịch chuyển |

## 11. Tương thích InfluxDB và endpoint truy vấn

InfluxQL có vị trí khác nhau theo thế hệ sản phẩm:

| Thế hệ | Cách dùng InfluxQL |
|---|---|
| InfluxDB 1.x | Ngôn ngữ query chính; thường gửi qua HTTP `/query` hoặc CLI InfluxQL |
| InfluxDB 2.x OSS | Có thể dùng InfluxQL qua API tương thích v1 `/query` với **DBRP mapping**; API v2 `/api/v2/query` dùng Flux |
| InfluxDB 3 Core | Có hỗ trợ InfluxQL theo giao thức/client được tài liệu hóa của sản phẩm, bao gồm IOx-specific Flight RPC; kiểm tra feature/version và không mặc định endpoint v1/2 tương đương |

Với InfluxDB 2.x, DBRP mapping liên kết database + retention policy theo cách gọi v1-compatible tới bucket tương ứng. Nếu query InfluxQL không tìm thấy database hoặc retention policy, kiểm tra mapping thay vì sửa tên bucket tùy tiện.

Không gửi câu InfluxQL vào `/api/v2/query` của OSS 2.x rồi mong Flux parser tự nhận diện. Nếu cần Flux, viết Flux; nếu cần InfluxQL trên 2.x, dùng endpoint tương thích v1 và DBRP mapping. Với InfluxDB 3, dùng đúng Flight/SQL/InfluxQL interface được công bố; cú pháp và hỗ trợ tính năng có thể khác bản TSM.

## 12. Bài thực hành: đo point và series bằng query

### 12.1. Chuẩn bị dữ liệu

Giả sử measurement `cpu` có ba series:

```text
cpu,host=app-01,cpu=cpu-total usage_idle=70.0
cpu,host=app-01,cpu=cpu0 usage_idle=60.0
cpu,host=app-02,cpu=cpu-total usage_idle=80.0
```

Mỗi series được ghi ít nhất 6 lần với timestamp khác nhau trong một khoảng thời gian. Dữ liệu trên chỉ minh họa tag set; để chạy lab cần có timestamp thực và dữ liệu đã ghi vào database.

### 12.2. Query tối đa hai point mỗi series

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 2;
```

Kỳ vọng: tối đa 2 point trên mỗi series. Với ba series và mỗi series có ít nhất hai point, tối đa sáu point tổng cộng.

### 12.3. Query một series

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
  AND "host" = 'app-01'
  AND "cpu" = 'cpu-total'
ORDER BY time DESC
LIMIT 2;
```

Kỳ vọng: chỉ series `app-01/cpu-total` được chọn, tối đa hai point.

### 12.4. Query hai series, mỗi series ba point

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 3
SLIMIT 2;
```

Kỳ vọng: tối đa hai series, tối đa ba point mỗi series; tổng tối đa sáu point nếu dữ liệu đủ. Không khẳng định hai series cụ thể nào được chọn nếu chưa lọc tag.

### 12.5. Kiểm tra kết quả

| Query | Số series tối đa | Point tối đa mỗi series | Tổng point tối đa |
|---|---:|---:|---:|
| `LIMIT 2` | Không giới hạn bởi SLIMIT | 2 | Phụ thuộc số series |
| `SLIMIT 2` | 2 | Không giới hạn bởi LIMIT | Phụ thuộc số point/series |
| `LIMIT 3 SLIMIT 2` | 2 | 3 | 6 |
| `LIMIT 5 OFFSET 10` | Không giới hạn bởi SLIMIT | 5 sau khi bỏ 10 | Phụ thuộc số series |
| `LIMIT 5 SLIMIT 3 SOFFSET 2` | 3 sau khi bỏ 2 series | 5 | Tối đa 15 |

Đối chiếu số series thực tế bằng `SHOW SERIES FROM "cpu"` hoặc công cụ khám phá phù hợp; query dữ liệu và metadata series có thể khác về phạm vi do time predicate, tag filter và quyền.

## 13. Bài tập và lời giải

### Bài 1 — Tính tổng số point tối đa

Một measurement có 8 series phù hợp. Query:

```sql
SELECT "value"
FROM "sensor"
WHERE time >= now() - 1d
ORDER BY time DESC
LIMIT 4;
```

**Đáp án:** tối đa 4 point mỗi series. Nếu cả 8 series đều có đủ dữ liệu, tổng tối đa 32 point. Không phải 4 point toàn query.

### Bài 2 — Phân biệt OFFSET và SOFFSET

Query A:

```sql
SELECT "value" FROM "sensor" LIMIT 10 OFFSET 20;
```

Query B:

```sql
SELECT "value" FROM "sensor" SLIMIT 10 SOFFSET 20;
```

**Đáp án:** A bỏ 20 point trong từng series rồi lấy tối đa 10 point tiếp theo; B bỏ 20 series rồi lấy tối đa 10 series tiếp theo. A điều khiển điểm; B điều khiển chuỗi.

### Bài 3 — Lấy điểm mới nhất cho từng thiết bị

Measurement `environment` có nhiều thiết bị, mỗi thiết bị là một series theo tag `device_id`. Bạn muốn 5 lần đo gần nhất của mỗi thiết bị.

**Đáp án:**

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 5;
```

Không thêm `SLIMIT` nếu muốn tất cả thiết bị phù hợp. Nếu chỉ cần 10 series để kiểm thử, thêm `SLIMIT 10` nhưng không coi đó là 10 thiết bị có nhiệt độ cao nhất.

### Bài 4 — Lấy 12 bucket trung bình theo giờ

Bạn cần 12 điểm trung bình theo giờ gần nhất cho mỗi site.

**Đáp án:**

```sql
SELECT mean("temperature_c")
FROM "environment"
WHERE time >= now() - 24h
GROUP BY time(1h), "site"
ORDER BY time DESC
LIMIT 12;
```

Mỗi điểm trả về là một bucket trung bình theo giờ cho một series/group; không phải raw sensor reading.

### Bài 5 — Dashboard phân trang bị lặp dữ liệu

Page 1 lấy `LIMIT 10 OFFSET 0`, page 2 lấy `LIMIT 10 OFFSET 10`. Giữa hai request có 3 point mới được ghi.

**Đáp án:** thứ tự DESC thay đổi, nên offset page 2 có thể lặp hoặc bỏ qua point. Chụp time range cố định cho phiên phân trang, cân nhắc cursor theo timestamp cho một series và xử lý điểm cùng timestamp; với export lớn, chia time window và checkpoint thay vì OFFSET sâu.

### Câu hỏi tự kiểm tra

1. **Point gồm gì?** Measurement, tag set, timestamp và field set.
2. **Series key gồm gì?** Measurement và toàn bộ tag set.
3. **Field key có tạo series mới không?** Không.
4. **ORDER BY mặc định theo chiều nào?** Time tăng dần.
5. **Muốn điểm mới nhất trước?** `ORDER BY time DESC`.
6. **ORDER BY có thể sort theo field/tag không?** Không, InfluxQL chỉ hỗ trợ time.
7. **LIMIT 5 có nghĩa gì khi có 4 series?** Tối đa 5 point cho mỗi series, tổng tối đa 20 nếu đủ dữ liệu.
8. **SLIMIT 3 có nghĩa gì?** Tối đa 3 series.
9. **OFFSET và SOFFSET khác gì?** OFFSET bỏ point; SOFFSET bỏ series.
10. **GROUP BY time(1h) thay đổi ý nghĩa point trả về ra sao?** Point kết quả là giá trị tổng hợp cho cửa sổ một giờ.
11. **LIMIT có thay WHERE time không?** Không; dùng time range để khoanh vùng.
12. **OFFSET pagination có ổn định khi dữ liệu liên tục ghi không?** Không bảo đảm; dùng time range cố định hoặc cursor phù hợp.
13. **InfluxDB 2.x gửi Flux và InfluxQL qua cùng endpoint không?** Không; Flux qua `/api/v2/query`, InfluxQL qua v1-compatible `/query` với DBRP mapping.
14. **SLIMIT có chọn top-N series theo field không?** Không; không có ORDER BY tag/field như SQL quan hệ.

## 14. Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/).
- [InfluxDB OSS 1.x — LIMIT and SLIMIT clauses](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-limit-and-slimit-clauses).
- [InfluxDB OSS 1.x — ORDER BY time](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-order-by-time-clause).
- [InfluxDB OSS 1.x — Series and series keys](https://docs.influxdata.com/influxdb/v1/concepts/glossary/#series).
- [InfluxDB OSS 2.x — InfluxQL query language](https://docs.influxdata.com/influxdb/v2/reference/syntax/influxql/).
- [InfluxDB OSS 2.x — Query InfluxQL with the v1 compatibility API](https://docs.influxdata.com/influxdb/v2/query-data/influxql/).
- [InfluxDB OSS 2.x — DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/).
- [InfluxDB 3 Core — InfluxQL through Flight RPC](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/).

**Ghi nhớ:** một **point** là một lần ghi tại timestamp với field set; một **series** là measurement cộng tag set. `ORDER BY time DESC` đưa điểm mới hơn lên trước trong từng series; `LIMIT/OFFSET` điều khiển số point trong mỗi series; `SLIMIT/SOFFSET` điều khiển số series. Luôn kết hợp time predicate và tag filter rõ ràng, hiểu output theo nhóm series, và tránh dùng OFFSET/SOFFSET như cơ chế phân trang ổn định khi dữ liệu vẫn đang thay đổi.
