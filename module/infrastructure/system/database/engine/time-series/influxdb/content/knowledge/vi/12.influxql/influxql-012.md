# Truy vấn con, SELECT INTO và các tính năng chỉ có ở sản phẩm tương ứng

> **Chương:** InfluxQL. **Phạm vi:** Dùng truy vấn con để biến đổi kết quả trung gian; ghi kết quả truy vấn bằng `SELECT INTO`; tự động hóa downsample bằng Continuous Queries (CQ); và chọn cơ chế tương ứng trên InfluxDB 1.x, 2.x, 3 Core/Enterprise. Trọng tâm là ranh giới tính năng giữa các sản phẩm. Cú pháp `SELECT`, `WHERE`, `GROUP BY` cơ bản được xem là kiến thức nền.

## 1. Một bài toán, nhiều lớp truy vấn và nhiều cách triển khai

Giả sử hệ thống giám sát HVAC ghi hai field `supply_kw` và `return_kw` cho mỗi thiết bị. Dashboard cần tính công suất chênh lệch rồi lấy trung bình theo giờ. Một phép tính trực tiếp như sau không được InfluxQL hỗ trợ:

```sql
SELECT MEAN("supply_kw" - "return_kw")
FROM "hvac"
WHERE time >= now() - 1h
```

Có thể tách phép tính thành hai lớp: truy vấn con tính hiệu cho từng point; truy vấn ngoài tổng hợp field trung gian:

```sql
SELECT MEAN("difference")
FROM (
  SELECT "supply_kw" - "return_kw" AS "difference"
  FROM "hvac"
)
WHERE time >= now() - 1h
```

Nếu muốn lưu kết quả để dashboard đọc nhanh, InfluxDB 1.x có thể dùng `SELECT ... INTO`. Nếu muốn phép tổng hợp chạy tự động theo chu kỳ, 1.x có Continuous Query. Hai cơ chế này không phải một: `SELECT INTO` là truy vấn ghi một lần theo yêu cầu; CQ là định nghĩa truy vấn được server chạy lặp lại.

Khi chuyển sang InfluxDB 2.x hoặc 3.x, cùng một nhu cầu phải chọn công cụ theo sản phẩm: InfluxQL compatibility của 2.x chỉ đọc bằng `SELECT`, Flux Tasks xử lý công việc định kỳ; InfluxDB 3 dùng SQL/InfluxQL để truy vấn và Processing Engine hoặc pipeline riêng để tạo dữ liệu dẫn xuất. Không thể suy ra tính năng chỉ từ việc một sản phẩm có parser InfluxQL.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết truy vấn con trong `FROM`, hiểu thứ tự thực thi inner query rồi outer query.
- Dùng subquery để tính toán trước khi aggregate, gom nhiều tầng và mô phỏng điều kiện kiểu `HAVING`.
- Biết các giới hạn quan trọng: không có `HAVING` trong InfluxQL, không đặt nhiều câu `SELECT` trong cùng một subquery.
- Dùng `SELECT INTO` để ghi kết quả truy vấn trong InfluxDB 1.x, chọn đúng database/RP/measurement và giữ tag.
- Phân biệt backfill bằng `SELECT INTO` với CQ chạy định kỳ trên dữ liệu mới.
- Chọn CQ, Flux Task hoặc Processing Engine theo thế hệ InfluxDB và xác minh feature support của edition đang chạy.

## 2. Truy vấn con trong InfluxQL

### 2.1. Khái niệm và thứ tự thực thi

Subquery là một câu truy vấn được đặt trong mệnh đề `FROM` của câu truy vấn bên ngoài:

```text
SELECT_clause
FROM (
  SELECT_statement
)
```

InfluxDB thực hiện **truy vấn bên trong trước**, sau đó chuyển tập kết quả trung gian cho truy vấn ngoài. Truy vấn ngoài cần có ít nhất `SELECT` và `FROM`; subquery phải được bao trong dấu ngoặc đơn. Các clause của truy vấn con có thể gồm `WHERE`, `GROUP BY`, `ORDER BY`, `LIMIT` và các phép tính mà phiên bản hỗ trợ.

Hãy xem mỗi tầng như một bước xử lý dữ liệu:

1. Inner query chọn measurement, tính biểu thức hoặc aggregate và tạo cột trung gian.
2. Outer query đọc các cột đó như một nguồn dữ liệu, rồi tiếp tục aggregate, lọc hoặc sắp xếp.
3. Kết quả cuối cùng được trả cho client; subquery không tự ghi dữ liệu vào measurement mới.

Subquery phù hợp khi một phép tính phải được thực hiện **trước** aggregate, hoặc cần aggregate kết quả đã aggregate. Nó cũng giúp mô phỏng một số điều kiện kiểu SQL `HAVING`, vì InfluxQL không có clause `HAVING`.

### 2.2. Tính toán field trước khi aggregate

Ví dụ hai field `dogs` và `cats` ghi số lượng vật nuôi trong một lần đo. Muốn lấy trung bình chênh lệch:

```sql
SELECT MEAN("difference")
FROM (
  SELECT "dogs" - "cats" AS "difference"
  FROM "pet_daycare"
)
WHERE time >= now() - 24h
```

Inner query tạo field trung gian `difference = dogs - cats`; outer query mới tính `MEAN(difference)`. Đây là cách thay thế biểu thức toán học đặt trực tiếp bên trong hàm aggregate, vốn không được InfluxQL hỗ trợ theo cách trên.

Ví dụ metrics mạng: tính lượng byte gửi trừ byte nhận rồi lấy trung bình trong cửa sổ một giờ:

```sql
SELECT MEAN("net_delta")
FROM (
  SELECT "bytes_sent" - "bytes_recv" AS "net_delta"
  FROM "interface"
)
WHERE time >= now() - 1h
```

Nếu muốn tính theo từng host, có thể giữ tag `host` trong kết quả trung gian và nhóm ở tầng ngoài:

```sql
SELECT MEAN("net_delta")
FROM (
  SELECT "bytes_sent" - "bytes_recv" AS "net_delta"
  FROM "interface"
)
WHERE time >= now() - 1h
GROUP BY "host"
```

Khi xây query thực tế, hãy kiểm tra tên field, kiểu dữ liệu và tag được giữ qua từng tầng. Nếu inner query không tạo ra field hoặc dimension mà outer query tham chiếu, kết quả sẽ rỗng hoặc parser báo lỗi.

### 2.3. Aggregate kết quả đã aggregate

Một truy vấn con có thể tổng hợp theo một chiều, sau đó truy vấn ngoài tiếp tục tổng hợp:

```sql
SELECT SUM("room_max")
FROM (
  SELECT MAX("temperature_c") AS "room_max"
  FROM "room_temp"
  GROUP BY "room"
)
```

Ý nghĩa:

- Inner query tìm nhiệt độ cao nhất của từng phòng.
- Outer query cộng các giá trị cực đại theo phòng.

Đây là hai phép aggregate ở hai cấp dữ liệu khác nhau. Không nên viết `SUM(MAX(...))` như thể mọi hàm InfluxQL đều có thể lồng trực tiếp; subquery làm rõ ranh giới giữa kết quả trung gian và phép tổng hợp cuối.

### 2.4. Mô phỏng điều kiện HAVING

InfluxQL không có `HAVING`. Nếu cần chỉ lấy các cửa sổ 5 phút có nhiệt độ trung bình vượt 30 °C, hãy tính trung bình trong inner query, rồi lọc alias ở outer query:

```sql
SELECT "avg_temp"
FROM (
  SELECT MEAN("temperature_c") AS "avg_temp"
  FROM "room_temp"
  GROUP BY time(5m), "site"
)
WHERE time >= now() - 6h
  AND "avg_temp" > 30
```

Đây là cách diễn đạt tương tự:

```sql
-- Đây không phải cú pháp InfluxQL hợp lệ:
SELECT MEAN("temperature_c")
FROM "room_temp"
GROUP BY time(5m), "site"
HAVING MEAN("temperature_c") > 30
```

Điều kiện `avg_temp > 30` ở outer query áp dụng lên **kết quả đã được aggregate**, đúng với ý nghĩa lọc sau tổng hợp. Nếu đặt điều kiện `temperature_c > 30` trong inner query, ý nghĩa thay đổi: hệ thống loại các point thấp trước khi tính trung bình, do đó kết quả không còn là trung bình của toàn bộ điểm trong cửa sổ.

### 2.5. Lồng nhiều subquery

InfluxQL cho phép nhiều tầng subquery:

```sql
SELECT MAX("avg_room_temp")
FROM (
  SELECT MEAN("temperature_c") AS "avg_room_temp"
  FROM (
    SELECT "temperature_c"
    FROM "room_temp"
    WHERE "sensor_state" = 'valid'
  )
  GROUP BY time(5m), "room"
)
```

Đọc từ trong ra ngoài:

1. Lớp trong chọn các điểm có trạng thái cảm biến hợp lệ.
2. Lớp giữa tính trung bình 5 phút theo phòng.
3. Lớp ngoài lấy giá trị trung bình cao nhất trong tập kết quả.

Không lạm dụng quá nhiều tầng. Mỗi tầng làm tăng độ khó khi kiểm tra kiểu field, timestamp, tag và chi phí query. Nếu một biểu thức SQL phức tạp hơn nhiều tầng InfluxQL, hãy cân nhắc SQL ở InfluxDB 3 hoặc pipeline xử lý riêng.

### 2.6. Giới hạn và tối ưu subquery

**Không đặt nhiều câu `SELECT` trong cùng một subquery.** Cấu trúc sau không hợp lệ:

```sql
SELECT *
FROM (
  SELECT "temperature_c" FROM "room_temp";
  SELECT "humidity_pct" FROM "room_temp"
)
```

Một subquery chỉ chứa một statement `SELECT`. Có thể lồng nhiều subquery, nhưng không thể dùng dấu chấm phẩy để ghép hai SELECT thành một nguồn dữ liệu.

**Đặt time predicate ở outer query khi có thể.** Tài liệu InfluxData chỉ ra hai query sau có thể trả cùng kết quả, nhưng cách đặt giới hạn thời gian ở outer query hiệu quả hơn:

```sql
-- Khuyến nghị: time bound ở outer query
SELECT "derived_value"
FROM (
  SELECT "raw_value" AS "derived_value"
  FROM "sensor"
)
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
```

```sql
-- Cùng mục tiêu, nhưng time bound đặt ở inner query
SELECT "derived_value"
FROM (
  SELECT "raw_value" AS "derived_value"
  FROM "sensor"
  WHERE time >= '2026-12-01T00:00:00Z'
    AND time <  '2026-12-02T00:00:00Z'
)
```

Với truy vấn có subquery và time range, ưu tiên time bound ở outer query theo hướng dẫn tối ưu của InfluxDB. Vẫn phải kiểm tra kết quả thực tế khi query có `GROUP BY time()`, alias hoặc filter theo dimension; không di chuyển mọi điều kiện từ inner ra outer một cách máy móc vì có thể thay đổi ngữ nghĩa.

Các nguyên tắc kiểm tra:

- Giữ khoảng thời gian rõ ràng, có cả cận dưới và cận trên khi xử lý batch/backfill.
- Không dùng subquery để che một query quét dữ liệu không giới hạn.
- Đặt alias rõ ràng cho field trung gian; không phụ thuộc tên cột tự sinh.
- Kiểm tra dữ liệu rỗng và epoch 0: aggregate không có timestamp đầu ra có thể trả epoch 0 như giá trị timestamp null-equivalent.
- Chỉ dùng function lồng trực tiếp khi function đó được tài liệu liệt kê hỗ trợ; nếu không, dùng subquery.

## 3. SELECT INTO: ghi kết quả query thành measurement

### 3.1. SELECT INTO làm gì?

Trong InfluxDB 1.x, clause `INTO` ghi kết quả của một truy vấn `SELECT` vào measurement đích:

```text
SELECT_clause INTO <measurement_name>
FROM_clause [WHERE_clause] [GROUP_BY_clause]
```

Ví dụ downsample một lần:

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
INTO "room_temp_5m"
FROM "room_temp"
WHERE time >= now() - 24h
GROUP BY time(5m), "site"
```

Query đọc các điểm trong 24 giờ, tính trung bình theo cửa sổ 5 phút và ghi kết quả vào measurement `room_temp_5m`. Đây là một **write operation**. Nó không chỉ trả dữ liệu về client; kết quả còn được lưu trong database.

### 3.2. Chọn database và retention policy đích

InfluxDB 1.x hỗ trợ các dạng tên đích:

| Dạng INTO | Nơi ghi |
|---|---|
| `INTO "measurement"` | Database đang `USE` trong CLI và RP mặc định; với HTTP API, database ở query parameter `db` và RP mặc định |
| `INTO "database"."retention_policy"."measurement"` | Database và RP được chỉ định tường minh |
| `INTO "database".."measurement"` | Database chỉ định và RP mặc định của database đó |

Ví dụ ghi sang RP lưu lâu hơn:

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
INTO "sensors"."monthly"."room_temp_5m"
FROM "sensors"."raw"."room_temp"
WHERE time >= now() - 7d
GROUP BY time(5m), "site"
```

Trong ví dụ, source nằm trong database `sensors`, RP `raw`; destination nằm trong RP `monthly`. Cả hai RP phải tồn tại và được cấu hình phù hợp. Đừng nhầm `INTO` target với database/bucket của hệ thống khác.

Khi gọi HTTP API v1, truy vấn có `INTO` cần gửi bằng `POST` tới `/query`; truyền database bằng `db` và query đã URL-encode trong `q`. Với CLI, bảo đảm đã `USE` đúng database nếu dùng tên measurement không fully qualify.

### 3.3. Bảo toàn tag khi ghi kết quả

Một lỗi dữ liệu quan trọng của `SELECT INTO` là tag nguồn có thể bị chuyển thành field ở measurement đích nếu query không nhóm theo tag. Điều này có thể làm các point trước đây phân biệt bằng tag trở thành duplicate point và ghi đè lẫn nhau.

Ví dụ nguồn:

```text
room_temp,site=hcm temperature_c=30.1
room_temp,site=danang temperature_c=29.8
```

Hai point khác nhau nhờ tag `site`. Nếu ghi kết quả bằng query không giữ tag:

```sql
SELECT * INTO "room_temp_copy"
FROM "room_temp"
```

tag `site` có thể trở thành field trong dữ liệu đích. Khi identity point không còn phân biệt theo tag, các point cùng measurement và timestamp có nguy cơ bị hợp nhất/ghi đè.

Để bảo toàn các tag, nhóm theo các tag key cần giữ hoặc dùng `GROUP BY *`:

```sql
SELECT "temperature_c"
INTO "room_temp_copy"
FROM "room_temp"
GROUP BY *
```

Với downsample, thường nhóm theo time bucket và các tag cần bảo toàn:

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
INTO "room_temp_5m"
FROM "room_temp"
GROUP BY time(5m), "site"
```

Không mặc định `SELECT * INTO` là bản sao an toàn. Trước khi chạy trên dữ liệu quan trọng, kiểm tra tag set của nguồn, nhóm đích, số point dự kiến và truy vấn readback sau khi ghi.

### 3.4. Backfill và ghi trùng

`SELECT INTO` phù hợp để backfill dữ liệu lịch sử hoặc tạo một bản tổng hợp một lần. Nếu chạy lại cùng một khoảng thời gian:

- Các point đích có cùng measurement, tag set và timestamp có thể được merge.
- Field trùng key có thể nhận giá trị mới, ghi đè giá trị cũ.
- Nếu group/tag khác nhau hoặc timestamp bucket khác, có thể sinh thêm point.
- Nếu query không có time bound, có thể quét và ghi lại toàn bộ lịch sử ngoài ý muốn.

Trước khi replay/backfill:

1. Xác định chính xác khoảng thời gian nguồn.
2. Chọn measurement/RP đích và retention.
3. Xác nhận tag nào phải được giữ.
4. Chạy query thử trên khoảng nhỏ và đếm kết quả.
5. Ghi theo các khoảng không chồng lấn hoặc có quy tắc overwrite rõ ràng.
6. Đọc lại dữ liệu đích, so sánh số point và giá trị aggregate.

Đừng dùng `SELECT INTO` làm cơ chế exactly-once. Nó không thay thế một workflow có checkpoint, ledger và đối soát cho backfill quy mô lớn.

## 4. Continuous Queries trong InfluxDB 1.x

### 4.1. CQ khác SELECT INTO như thế nào?

Continuous Query là một InfluxQL query được InfluxDB chạy tự động theo chu kỳ trên dữ liệu thời gian thực và lưu kết quả vào measurement đích.

| Tiêu chí | SELECT INTO | Continuous Query |
|---|---|---|
| Cách kích hoạt | Người dùng gửi query | Server tự chạy theo lịch |
| Phạm vi dữ liệu | Khoảng thời gian query chỉ định | Khoảng thời gian được CQ scheduler tính từ `now()` và `GROUP BY time()` |
| Mục tiêu | Backfill, copy hoặc tính toán một lần | Downsample/rollup dữ liệu mới liên tục |
| Quản lý | Query trực tiếp | `CREATE CONTINUOUS QUERY`, `SHOW CONTINUOUS QUERIES`, `DROP CONTINUOUS QUERY` |
| Chạy lại lịch sử | Có thể chỉ định time range | CQ cơ bản không backfill lịch sử; dùng `SELECT INTO` |

### 4.2. Cú pháp CQ cơ bản

```sql
CREATE CONTINUOUS QUERY "cq_room_temp_5m"
ON "sensors"
BEGIN
  SELECT MEAN("temperature_c")
  INTO "room_temp_5m"
  FROM "room_temp"
  GROUP BY time(5m), "site"
END
```

CQ cơ bản yêu cầu:

- Một hoặc nhiều function trong `SELECT`.
- Clause `INTO` để lưu kết quả.
- `GROUP BY time()` để xác định cửa sổ và nhịp chạy.

CQ chạy theo interval của `GROUP BY time()`, tại các ranh giới thời gian do server/database xác định. Ví dụ `time(5m)` khiến CQ chạy theo nhịp 5 phút. Server tự sinh time range cho mỗi lần chạy; không cần viết `WHERE time >= now() - 5m` trong CQ cơ bản. Nếu tự đặt time range trong query của CQ, hệ thống bỏ qua phần time range do người dùng khai báo.

### 4.3. Resample dữ liệu đến muộn

Thiết bị edge có thể gửi metric trễ. CQ nâng cao dùng `RESAMPLE EVERY ... FOR ...` để chạy thường xuyên hơn hoặc đọc lại một cửa sổ rộng hơn:

```sql
CREATE CONTINUOUS QUERY "cq_room_temp_resample"
ON "sensors"
RESAMPLE EVERY 1m FOR 15m
BEGIN
  SELECT MEAN("temperature_c")
  INTO "room_temp_5m"
  FROM "room_temp"
  GROUP BY time(5m), "site"
END
```

Ở đây CQ kiểm tra mỗi phút và resample cửa sổ 15 phút; các lần chạy có thể tính lại những khoảng gần đây để bắt dữ liệu đến muộn. Chọn `EVERY`/`FOR` dựa trên latency của nguồn, độ trễ chấp nhận được và tải ghi. Cửa sổ resample quá dài hoặc chạy quá thường xuyên có thể làm tăng write amplification.

### 4.4. Khoảng thời gian không có dữ liệu và tag

- CQ cơ bản không ghi kết quả cho interval không có dữ liệu.
- CQ cơ bản bỏ qua `fill()` nếu thêm vào query; cần xem advanced CQ hoặc logic xử lý khác khi cần điền giá trị.
- Các query `INTO` mặc định có thể chuyển tag thành field; dùng `GROUP BY *` hoặc nhóm theo tag cần giữ.
- CQ hoạt động trên dữ liệu thời gian thực; dùng `SELECT INTO` để backfill các timestamp cũ.

Những chi tiết này quan trọng với dashboard: khoảng trống do không có point khác với giá trị zero. Không tự điền 0 nếu nghiệp vụ cần phân biệt “không có mẫu” với “giá trị đo bằng 0”.

### 4.5. Quản lý và quan sát CQ

Trong CLI InfluxDB 1.x:

```sql
SHOW CONTINUOUS QUERIES
```

Lệnh liệt kê CQ theo database. Chỉ admin user được quản lý CQ. Khi cần xóa CQ:

```sql
DROP CONTINUOUS QUERY "cq_room_temp_5m" ON "sensors"
```

Trước khi drop, xác minh downstream dashboard có còn đọc measurement tổng hợp hay không. Xóa CQ chỉ dừng lịch chạy; measurement kết quả vẫn là dữ liệu riêng và cần retention/cleanup theo policy.

## 5. Tính năng tương ứng ở InfluxDB 2.x

### 5.1. InfluxQL compatibility chỉ đọc bằng SELECT

InfluxDB OSS 2.x và Cloud TSM có InfluxQL compatibility API để hỗ trợ client cũ. `SELECT` truy vấn bucket thông qua DBRP mapping; nhưng `SELECT INTO` **không được hỗ trợ**. Câu `SELECT` trong compatibility API là read-only. Tập compatibility vẫn cho phép một số lệnh có tác động dữ liệu như `DELETE` và `DROP MEASUREMENT`; không coi endpoint này là read-only tuyệt đối.

Vì `CREATE` không thuộc tập lệnh InfluxQL compatibility được hỗ trợ, Continuous Query của 1.x cũng không thể được giữ nguyên bằng cách gửi `CREATE CONTINUOUS QUERY` tới `/query`. Việc query được một measurement qua DBRP không có nghĩa có thể ghi kết quả query sang measurement khác bằng InfluxQL.

### 5.2. Flux Tasks thay cho CQ

Trong InfluxDB 2.x, công việc downsample/rollup định kỳ được triển khai bằng **Flux Task**. Một task có lịch chạy, nguồn dữ liệu, bước xử lý và đích ghi. Ví dụ:

```flux
option task = {
  name: "room_temp_downsample_5m",
  every: 1h,
  offset: 5m
}

from(bucket: "sensors_raw")
  |> range(start: -task.every)
  |> filter(fn: (r) => r._measurement == "room_temp")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> to(bucket: "sensors_5m")
```

Task chạy mỗi giờ, đọc khoảng thời gian tương ứng với `task.every`, gom dữ liệu thành cửa sổ 5 phút và ghi sang bucket đích. `offset` có thể giúp chờ dữ liệu đến trễ trước khi xử lý. Task không bảo đảm chạy đúng chính xác thời điểm lịch; cần theo dõi task run logs và xử lý backlog.

Flux Task không phải một cú pháp khác của `SELECT INTO`; nó là workflow riêng của InfluxDB 2.x. Khi chuyển CQ từ 1.x, phải chuyển logic filter, aggregate, group key, time range, tag/field và destination sang Flux, rồi so sánh kết quả trước cutover.

### 5.3. Ma trận khả năng cho 2.x

| Tính năng | InfluxDB OSS 2.x / Cloud TSM |
|---|---|
| Subquery InfluxQL | Có qua v1 compatibility API theo tập InfluxQL được hỗ trợ |
| `SELECT INTO` | Không hỗ trợ |
| `SELECT` read-only | Có |
| `CREATE CONTINUOUS QUERY` | Không hỗ trợ qua InfluxQL compatibility |
| Scheduled downsample | Dùng Flux Tasks |
| Backfill một lần | Dùng Flux script/API/task phù hợp; không dùng InfluxQL `SELECT INTO` |
| DBRP mapping | Cần ánh xạ database/RP legacy tới bucket |

Nếu đang di chuyển dashboard cũ, có thể tiếp tục dùng subquery InfluxQL trong phạm vi hỗ trợ; nhưng các job ghi kết quả hoặc CQ cần được chuyển đổi riêng.

## 6. Tính năng tương ứng ở InfluxDB 3 Core và Enterprise

### 6.1. Subquery vẫn là một phần của InfluxQL

InfluxDB 3 Core và Enterprise có tài liệu InfluxQL subquery. Query con vẫn đặt trong `FROM`; outer query đọc kết quả inner query. Các ví dụ như aggregate kết quả đã aggregate hoặc tính trung bình của hiệu hai field vẫn là pattern hợp lệ theo tài liệu InfluxDB 3.

Tuy nhiên, InfluxQL trên storage engine 3 đang được tái kiến trúc; feature support thay đổi theo release. Không suy luận rằng một tính năng có trong InfluxDB 1.x chắc chắn có trong Core/Enterprise chỉ vì cú pháp subquery cơ bản chạy được. Kiểm tra feature support đúng edition và phiên bản triển khai.

### 6.2. Không mang SELECT INTO và CQ 1.x sang InfluxDB 3

InfluxDB 3 dùng SQL/InfluxQL cho truy vấn; tài liệu InfluxQL `SELECT` hiện mô tả truy vấn và không cung cấp clause `INTO` theo mô hình 1.x. Không dùng `SELECT INTO` hoặc `CREATE CONTINUOUS QUERY` như cơ chế ghi/định lịch trong InfluxDB 3.

Đối với dữ liệu dẫn xuất hoặc xử lý định kỳ, InfluxDB 3 Core/Enterprise có **Processing Engine** với plugin Python:

- Data-write trigger xử lý dữ liệu khi ghi vào table.
- Scheduled trigger chạy theo `every:` hoặc `cron:`.
- HTTP trigger gọi plugin theo request.
- Plugin có API local để query, ghi dữ liệu mới và quản lý state.

Ví dụ trigger chạy mỗi 5 phút:

```bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "rollup_room_temp.py" \
  --database sensors \
  room_temp_rollup
```

Plugin cần được cài trong Processing Engine plugin directory và implement đúng entry point cho scheduled trigger. Trong plugin, dùng API query để đọc dữ liệu, tính toán rồi `influxdb3_local.write()` hoặc `write_to_db()` để ghi point dẫn xuất. Đây là một cơ chế lập trình có trigger, không phải tự động chuyển một câu InfluxQL `SELECT` thành `INTO`.

### 6.3. Khác biệt Core và Enterprise cần kiểm tra

| Chủ đề | InfluxDB 3 Core | InfluxDB 3 Enterprise |
|---|---|---|
| InfluxQL subquery | Có tài liệu hỗ trợ | Có tài liệu hỗ trợ |
| `SELECT INTO` theo cú pháp 1.x | Không dùng như feature InfluxQL hiện hành | Không dùng như feature InfluxQL hiện hành |
| CQ 1.x | Không | Không |
| Scheduled Processing Engine | Có, nếu Processing Engine được kích hoạt | Có, theo cấu hình Processing Engine/cluster |
| Query execution | Engine Core, giới hạn và feature matrix riêng | Distributed/cluster capabilities; một số thông tin `EXPLAIN ANALYZE` có `remote_iterator` |
| Lịch sử và vận hành | Có giới hạn query time range của Core | Xem cấu hình, compaction và feature set Enterprise |

Enterprise có các năng lực triển khai phân tán; `EXPLAIN ANALYZE` có thể thể hiện `remote_iterator` khi query thực hiện trên node từ xa. Đây là thông tin execution/edition, không phải một cú pháp `SELECT INTO` mới. Luôn kiểm tra tài liệu edition và release đang chạy.

### 6.4. Chọn cách tạo dữ liệu dẫn xuất trong 3.x

- Dùng **SQL/InfluxQL** khi mục tiêu là truy vấn và trả kết quả cho dashboard/API.
- Dùng **Processing Engine** khi cần phản ứng theo write hoặc chạy plugin theo lịch, đồng thời query/ghi dữ liệu dẫn xuất trong database.
- Dùng **client/service bên ngoài** khi cần workflow phức tạp, orchestration nhiều hệ thống, checkpoint hoặc kiểm soát retry riêng.
- Dùng line protocol write API/client library để ghi batch đã tính từ hệ thống ngoài.

Nếu cần một pipeline có độ tin cậy cao, hãy thiết kế idempotency, timestamp, checkpoint, DLQ và readback; scheduled trigger tự nó không thay thế cơ chế đối soát dữ liệu.

## 7. Bảng quyết định theo tính năng và sản phẩm

| Nhu cầu | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core/Enterprise |
|---|---|---|---|
| Tính toán trung gian bằng subquery | InfluxQL native | InfluxQL compatibility, trong phạm vi hỗ trợ | InfluxQL subquery; kiểm tra feature support |
| Lồng nhiều subquery | Có | Có theo tài liệu InfluxQL 2.x | Có theo tài liệu Core/Enterprise |
| Lọc kết quả aggregate kiểu `HAVING` | Dùng outer query trên subquery | Dùng outer query trên subquery | Dùng outer query trên subquery hoặc SQL `HAVING` nếu dùng SQL |
| Ghi query result một lần bằng `SELECT INTO` | Có | Không | Không theo InfluxQL SELECT hiện hành |
| Downsample tự động bằng CQ | Có | Không; dùng Flux Task | Không; dùng Processing Engine hoặc pipeline riêng |
| Backfill lịch sử bằng InfluxQL `INTO` | Có | Không | Không |
| Scheduled transform | CQ | Flux Task | Scheduled Processing Engine plugin |
| Giữ client InfluxQL cũ | Native | v1 compatibility + DBRP mapping | v1 compatibility/native v3 API tùy client |

Một vài quy tắc nhanh:

1. **Chỉ cần biến đổi để query:** dùng subquery.
2. **Cần ghi một lần trên 1.x:** dùng `SELECT INTO`, có time bound và kiểm tra tag.
3. **Cần tự động hóa trên 1.x:** dùng CQ cho dữ liệu realtime; `SELECT INTO` cho backfill.
4. **Cần tự động hóa trên 2.x:** chuyển logic sang Flux Task.
5. **Cần tự động hóa trên 3.x:** dùng Processing Engine hoặc service ngoài; không mang nguyên CQ/`SELECT INTO` 1.x sang.

## 8. Lab InfluxDB OSS 1.8.x: subquery, INTO và CQ

**Điều kiện:** InfluxDB OSS 1.8.x đang chạy tại `http://localhost:8086`; có CLI `influx`. Chỉ chạy trong database lab riêng. Các lệnh `SELECT INTO`, `CREATE CONTINUOUS QUERY` ghi dữ liệu và tạo lịch chạy; không thực hiện trên database production.

### 8.1. Tạo database và dữ liệu mẫu

Từ shell:

```bash
influx -precision rfc3339
```

Trong InfluxQL CLI:

```sql
CREATE DATABASE "influxql_into_lab"
USE "influxql_into_lab"
```

Chèn một số point:

```sql
INSERT room_temp,site=hcm,room=lab temperature_c=31.0
INSERT room_temp,site=hcm,room=office temperature_c=29.0
INSERT room_temp,site=danang,room=lab temperature_c=30.5
INSERT room_temp,site=danang,room=office temperature_c=28.5
```

Không ghi timestamp để InfluxDB dùng thời điểm nhận hiện tại; điều này giúp các ví dụ `now()` hoạt động khi chạy lab. Xem dữ liệu:

```sql
SELECT * FROM "room_temp" WHERE time >= now() - 10m
```

### 8.2. Dùng subquery tính trung bình theo phòng

```sql
SELECT MAX("avg_temp")
FROM (
  SELECT MEAN("temperature_c") AS "avg_temp"
  FROM "room_temp"
  GROUP BY "room"
)
WHERE time >= now() - 10m
```

Inner query tính trung bình theo phòng; outer query tìm trung bình phòng cao nhất. Nếu muốn xem từng phòng, bỏ aggregate outer:

```sql
SELECT "avg_temp"
FROM (
  SELECT MEAN("temperature_c") AS "avg_temp"
  FROM "room_temp"
  GROUP BY "room"
)
WHERE time >= now() - 10m
```

### 8.3. Dùng subquery thay HAVING

```sql
SELECT "avg_temp"
FROM (
  SELECT MEAN("temperature_c") AS "avg_temp"
  FROM "room_temp"
  WHERE time >= now() - 10m
  GROUP BY "room"
)
WHERE "avg_temp" > 30
```

Kết quả chỉ giữ các nhóm phòng có nhiệt độ trung bình lớn hơn 30. Thử thay điều kiện thành `temperature_c > 30` ở inner query để quan sát ý nghĩa thay đổi: đó là lọc point trước khi aggregate, không phải lọc aggregate result.

### 8.4. Ghi rollup một lần bằng SELECT INTO

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
INTO "room_temp_5m"
FROM "room_temp"
WHERE time >= now() - 10m
GROUP BY time(5m), "site", "room"
```

Kiểm tra kết quả:

```sql
SELECT *
FROM "room_temp_5m"
WHERE time >= now() - 10m
```

Đếm point đích:

```sql
SELECT COUNT("mean_temperature_c")
FROM "room_temp_5m"
WHERE time >= now() - 10m
```

Trong query trên, `GROUP BY time(5m), site, room` giữ hai chiều tag cần thiết ở dữ liệu đích. Nếu bỏ tag khỏi grouping, kết quả có thể gộp các point trước đó được phân biệt bằng tag.

### 8.5. Tạo CQ cho dữ liệu realtime

```sql
CREATE CONTINUOUS QUERY "cq_room_temp_5m"
ON "influxql_into_lab"
BEGIN
  SELECT MEAN("temperature_c")
  INTO "room_temp_5m_cq"
  FROM "room_temp"
  GROUP BY time(5m), "site", "room"
END
```

Kiểm tra định nghĩa:

```sql
SHOW CONTINUOUS QUERIES
```

CQ chạy theo ranh giới 5 phút và xử lý dữ liệu realtime. Không chờ CQ backfill những point vừa chèn trước khi CQ được tạo; dùng `SELECT INTO` nếu cần nạp lại dữ liệu lịch sử. Khi hoàn thành lab, xóa CQ:

```sql
DROP CONTINUOUS QUERY "cq_room_temp_5m" ON "influxql_into_lab"
```

Measurement `room_temp_5m_cq` vẫn tồn tại sau khi drop CQ; chỉ xóa khi chắc chắn không cần kết quả lab.

## 9. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Parser lỗi khi dùng `HAVING` | InfluxQL không hỗ trợ `HAVING` | Đưa aggregate vào subquery rồi lọc alias ở outer query |
| Parser lỗi ở `MEAN(field_a - field_b)` | Biểu thức toán học đặt bên trong aggregate | Tính hiệu ở subquery, aggregate field trung gian |
| Parser lỗi khi có hai SELECT trong ngoặc | Một subquery chứa nhiều statement | Mỗi subquery chỉ có một SELECT; lồng nhiều tầng nếu cần |
| Query subquery chạy chậm | Time range không được giới hạn tốt hoặc đặt ở tầng không phù hợp | Đặt time predicate ở outer query theo hướng dẫn, kiểm tra `EXPLAIN ANALYZE` nếu có |
| `SELECT INTO` báo lỗi trên 2.x | InfluxQL compatibility không hỗ trợ `INTO` | Chuyển sang Flux Task hoặc pipeline ghi riêng |
| Tag biến thành field sau INTO | Query không nhóm theo tag cần giữ | Dùng `GROUP BY *` hoặc group theo tag key |
| Số point đích thấp hơn nguồn | Tag bị mất, điểm cùng identity bị hợp nhất, hoặc time range/grouping sai | Kiểm tra grouping, tag set, timestamp và readback |
| CQ không tạo kết quả ngay | CQ chỉ chạy theo interval/ranh giới lịch | Kiểm tra `SHOW CONTINUOUS QUERIES`, chờ chu kỳ hoặc dùng SELECT INTO để backfill |
| CQ bỏ qua `fill()` | CQ cơ bản không hỗ trợ fill cho interval rỗng | Dùng advanced CQ hoặc workflow khác; không mặc định zero |
| CQ có nhưng dashboard vẫn rỗng | Dashboard đọc nhầm measurement/RP hoặc CQ chưa chạy qua boundary | Kiểm tra destination, thời gian, default RP và lịch thực thi |
| Câu query chạy trên 1.x nhưng không chạy trên Core | InfluxQL 3 có feature coverage riêng | Kiểm tra feature support của Core/Enterprise và phiên bản |

## 10. Bài tập củng cố

### Bài 1 — Tính hiệu trước khi aggregate

Measurement `power` có hai field `input_kw` và `output_kw`. Viết query lấy trung bình phần công suất còn lại trong 30 phút gần nhất.

**Đáp án:**

```sql
SELECT MEAN("net_kw")
FROM (
  SELECT "input_kw" - "output_kw" AS "net_kw"
  FROM "power"
)
WHERE time >= now() - 30m
```

### Bài 2 — Lọc kết quả aggregate

Chỉ lấy các phòng có độ ẩm trung bình 5 phút vượt 75%. Vì sao không đặt `humidity > 75` ở inner query?

**Đáp án:**

```sql
SELECT "avg_humidity"
FROM (
  SELECT MEAN("humidity_pct") AS "avg_humidity"
  FROM "room_sensor"
  GROUP BY time(5m), "room"
)
WHERE "avg_humidity" > 75
```

Đặt `humidity_pct > 75` trong inner query sẽ loại point thấp trước khi tính trung bình, thay đổi ý nghĩa so với lọc các cửa sổ có average vượt ngưỡng.

### Bài 3 — Phát hiện lỗi trong subquery

Query sau sai ở đâu?

```sql
SELECT *
FROM (
  SELECT "temperature_c" FROM "room_temp";
  SELECT "humidity_pct" FROM "room_temp"
)
```

**Đáp án:** Một subquery không chứa nhiều statement SELECT. Muốn lấy hai field cùng measurement, viết một SELECT với hai field; nếu cần biến đổi hai bước, dùng hai tầng subquery lồng nhau theo cú pháp hợp lệ.

### Bài 4 — Bảo toàn tag khi INTO

Nguồn có tag `site` và `device`. Bạn muốn downsample theo 10 phút và giữ hai tag trong measurement đích. Viết phần `GROUP BY`.

**Đáp án:** `GROUP BY time(10m), "site", "device"` hoặc `GROUP BY time(10m), *` khi muốn giữ toàn bộ tag phù hợp. Sau đó đọc lại tag keys và số point đích để xác minh.

### Bài 5 — Chọn sản phẩm

Một hệ thống dùng InfluxDB 1.x có CQ downsample mỗi 5 phút. Sau khi chuyển sang InfluxDB OSS 2.x, `CREATE CONTINUOUS QUERY` và `SELECT INTO` không chạy. Cần làm gì?

**Đáp án:** Đây là giới hạn của InfluxQL compatibility. Chuyển logic định kỳ thành Flux Task; chuyển `SELECT INTO` backfill sang Flux script/API hoặc pipeline phù hợp. Giữ query read-only InfluxQL nếu nằm trong tập hỗ trợ và DBRP mapping đã đúng.

### Bài 6 — InfluxDB 3 Core

Một ứng dụng muốn dùng InfluxQL `SELECT INTO` để tạo rollup hằng giờ trên InfluxDB 3 Core. Cơ chế nào phù hợp?

**Đáp án:** Không dùng `SELECT INTO`/CQ kiểu 1.x. Có thể dùng Processing Engine scheduled plugin (nếu được kích hoạt) để query dữ liệu và ghi point dẫn xuất bằng local API, hoặc dùng service bên ngoài thực hiện query rồi write qua API/client. Cần thiết kế checkpoint, time range, idempotency và readback.

## 11. Checklist trước khi dùng subquery hoặc ghi kết quả

- [ ] Đã xác định sản phẩm/edition/version, endpoint và ngôn ngữ query.
- [ ] Subquery chỉ chứa một SELECT; outer query có SELECT và FROM; alias trung gian rõ ràng.
- [ ] Đã kiểm tra thứ tự xử lý inner/outer và sự khác nhau giữa filter point với filter aggregate.
- [ ] Đã đặt time range hợp lý; với time-bound subquery, cân nhắc đặt time predicate ở outer query.
- [ ] Đã xác minh function nesting được hỗ trợ hay cần subquery.
- [ ] Trước SELECT INTO, đã xác định database/RP/measurement đích, time range và số point dự kiến.
- [ ] Đã bảo toàn tag bằng GROUP BY tag key cần thiết hoặc GROUP BY *.
- [ ] Đã kiểm tra duplicate/overwrite và thực hiện readback sau khi ghi.
- [ ] Nếu dùng CQ, đã hiểu scheduler, interval, resample, no-data interval và giới hạn fill.
- [ ] Nếu dùng 2.x, đã chuyển CQ sang Flux Task và không gọi SELECT INTO qua InfluxQL compatibility.
- [ ] Nếu dùng 3.x, đã chọn Processing Engine hoặc pipeline ngoài cho scheduled transform; không giả định CQ/SELECT INTO 1.x tồn tại.

## 12. Ghi nhớ và tài liệu tham khảo

- **Subquery** là SELECT lồng trong FROM; InfluxDB chạy inner query trước outer query. Có thể lồng nhiều tầng nhưng không có nhiều SELECT statement trong cùng một subquery.
- InfluxQL không có HAVING; subquery có thể lọc kết quả aggregate ở tầng ngoài. Với time-bound subquery, tài liệu InfluxData khuyến nghị đặt time predicate ở outer query để cải thiện hiệu năng.
- **SELECT INTO** trong InfluxDB 1.x ghi kết quả query vào measurement đích. Đây là write operation; kiểm tra RP, time range và tag preservation trước khi chạy.
- **Continuous Query** là tính năng tự động chạy định kỳ của InfluxDB 1.x; CQ cơ bản cần function, INTO và GROUP BY time(). CQ realtime không thay thế backfill.
- **InfluxDB 2.x:** InfluxQL compatibility chỉ có SELECT read-only; SELECT INTO và CQ không được hỗ trợ. Dùng Flux Tasks cho xử lý định kỳ.
- **InfluxDB 3 Core/Enterprise:** subquery InfluxQL có tài liệu hỗ trợ, nhưng không mang CQ/SELECT INTO 1.x sang. Dùng Processing Engine hoặc pipeline ngoài cho transform/schedule.
- Tính năng thay đổi theo edition/release; kiểm tra feature support đúng sản phẩm trước migration.

Tài liệu chính thức:

1. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — subquery, INTO clause, syntax và behavior.
2. [InfluxDB 1 OSS — Subqueries / Data exploration](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/) — thứ tự thực thi, nested subqueries, time bounds và giới hạn.
3. [InfluxDB 1 OSS — INTO clause](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-into-clause) — destination measurement, database/RP và tag preservation.
4. [InfluxDB 1 OSS — Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/) — CQ basic/advanced, RESAMPLE, schedule, tag, fill và backfill.
5. [InfluxDB OSS 2.x — Subqueries](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/subqueries/) — subquery trong InfluxQL compatibility và cách tối ưu time bounds.
6. [InfluxDB OSS 2.x — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — tập lệnh hỗ trợ và không hỗ trợ, trong đó SELECT INTO không được hỗ trợ.
7. [InfluxDB OSS 2.x — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/) — Flux Tasks để downsample và ghi kết quả theo lịch.
8. [InfluxDB 3 Core — InfluxQL subqueries](https://docs.influxdata.com/influxdb3/core/reference/influxql/subqueries/) — subquery, nested query và time-bound optimization.
9. [InfluxDB 3 Enterprise — InfluxQL subqueries](https://docs.influxdata.com/influxdb3/enterprise/reference/influxql/subqueries/) — hỗ trợ subquery trong Enterprise.
10. [InfluxDB 3 Core — Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — write triggers, scheduled triggers, plugin query/write API.
11. [InfluxDB 3 Core — Processing Engine Python API](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — query và write data từ plugin.
12. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — feature matrix thay đổi theo release.
