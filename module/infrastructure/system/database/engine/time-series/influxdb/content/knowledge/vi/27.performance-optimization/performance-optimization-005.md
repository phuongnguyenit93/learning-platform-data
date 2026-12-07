# Tối ưu bộ lọc tag, phép nhóm và phép tổng hợp theo bộ máy

> **Chương: Tối ưu hiệu năng.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này tập trung vào ba thao tác ảnh hưởng trực tiếp tới chi phí truy vấn: lọc theo tag, nhóm theo chiều dữ liệu và tổng hợp theo cửa sổ thời gian. Cách tối ưu phải phù hợp với bộ máy lưu trữ và truy vấn: TSM/TSI của InfluxDB 1.x/2.x và DataFusion/Parquet của InfluxDB 3.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt cách TSM/TSI và DataFusion/Parquet xử lý tag, group và aggregate.
2. Giải thích vì sao tag được index trong TSM, trong khi field không có cùng cơ chế index.
3. Nhận diện tác động của series cardinality trong InfluxDB 1.x/2.x.
4. Giải thích vì sao InfluxDB 3 không chịu tác động cardinality theo cách của TSM nhưng vẫn bị ảnh hưởng bởi schema rộng và nhiều tag column.
5. Viết bộ lọc có time range, measurement/table, field và tag phù hợp.
6. Tổ chức Flux pipeline để tận dụng pushdown trong InfluxDB 2.x.
7. Dùng InfluxQL GROUP BY tag/time và Flux group()/aggregateWindow() đúng ngữ nghĩa.
8. Dùng SQL GROUP BY và DATE_BIN() để tổng hợp dữ liệu trong InfluxDB 3.
9. Chọn aggregate hoặc selector phù hợp với ý nghĩa metric.
10. Đọc Flux profiler hoặc EXPLAIN ANALYZE để tìm nút thắt.
11. Thiết kế benchmark có thể so sánh trước và sau tối ưu.
12. Tránh các lỗi như lọc sau khi đã materialize dữ liệu, group theo mọi tag hoặc tạo cửa sổ thời gian quá nhỏ.

## 2. Hai họ bộ máy cần phân biệt

Các nguyên tắc tối ưu không thể sao chép nguyên xi giữa các thế hệ InfluxDB vì cách tổ chức dữ liệu và thực thi truy vấn khác nhau.

| Thành phần | InfluxDB 1.x/2.x: TSM/TSI | InfluxDB 3: DataFusion/Parquet |
|---|---|---|
| Bộ máy lưu trữ | TSM, WAL, cache; TSI là chỉ mục series tùy cấu hình | Lưu trữ dạng cột Parquet, truy vấn bằng DataFusion |
| Đơn vị logic | Database/retention policy hoặc bucket, measurement, tag, field | Database, table, tag column, field column, time |
| Series/primary key | Series key gắn measurement, tag set và field key | Primary key của row là timestamp kết hợp tag set |
| Tag | Tag value được index; hữu ích để lọc và group | Tag vẫn là metadata column; thứ tự cột ảnh hưởng chi phí truy vấn |
| Cardinality | Nhiều series làm tăng kích thước index và chi phí quản lý | Tag value cardinality không còn làm giảm hiệu năng tổng thể theo cách TSM |
| Query language | InfluxQL; InfluxDB 2.x còn hỗ trợ Flux | SQL và InfluxQL; Flux không được hỗ trợ |
| Cách kiểm tra | Flux profiler, query duration, cardinality và index | EXPLAIN, EXPLAIN ANALYZE, scan/pruning metrics |

### 2.1. TSM/TSI: series index dẫn đường tới dữ liệu

Trong InfluxDB TSM, series key được xác định bởi measurement, tag set và field key. TSI lưu các series key được nhóm theo measurement, tag và field, giúp trả lời những câu hỏi như “có tag/measurement nào?” và “với tag set này có series key nào?”.

Tag filter có thể tận dụng index để tìm những series phù hợp. Nếu một tag chứa giá trị gần như duy nhất cho mỗi event, request hoặc session, số series có thể tăng rất nhanh. TSI giúp quản lý việc tìm series khi cardinality tăng, nhưng không làm cho cardinality cao trở nên miễn phí.

TSM tổ chức giá trị theo series key và thứ tự thời gian trong các file TSM dạng cột đã nén. Khi query chỉ cần một tập series và một time range hẹp, bộ máy có thể tránh đọc nhiều dữ liệu không liên quan.

### 2.2. InfluxDB 3: DataFusion thực thi trên dữ liệu cột

InfluxDB 3 dùng DataFusion làm query engine và Parquet làm định dạng dữ liệu cột. Thay vì phụ thuộc vào TSI series index giống TSM, query planner xây dựng logical plan và physical plan để đọc các column cần thiết, áp dụng filter và thực thi aggregate.

Trong InfluxDB 3, tag value cardinality không làm giảm hiệu năng tổng thể theo cơ chế series cardinality của các thế hệ trước. Tuy nhiên, điều này không có nghĩa có thể thêm vô hạn cột tag vào một table mà không có chi phí. Schema quá rộng, nhiều tag column và dữ liệu thưa có thể làm tăng chi phí ghi, sắp xếp và truy vấn.

Một khác biệt cần thiết kế từ đầu: lần ghi đầu tiên vào table quyết định thứ tự cột vật lý. Các cột xuất hiện sớm hơn thường được lọc và truy cập nhanh hơn. Đặt những tag được dùng thường xuyên nhất trong WHERE lên trước khi tạo table; thứ tự này không thể đổi sau lần ghi đầu tiên.

### 2.3. Chọn đúng query language

- InfluxDB 1.x: thường dùng InfluxQL trên TSM.
- InfluxDB 2.x: dùng InfluxQL hoặc Flux trên TSM.
- InfluxDB 3 Core/Enterprise: dùng SQL hoặc InfluxQL trên DataFusion/Parquet; Flux không được hỗ trợ.

Không lấy một ví dụ Flux của InfluxDB 2.x rồi chạy nguyên trên InfluxDB 3. Hãy xác định server version và query language trước khi tối ưu.

## 3. Mô hình chi phí của filter, group và aggregate

Một truy vấn time-series thường có thể tốn tài nguyên ở bốn nơi:

1. **Scan:** số file, series hoặc row phải đọc.
2. **Filter:** số row cần kiểm tra để giữ lại kết quả.
3. **Group:** số nhóm cần tạo và duy trì.
4. **Aggregate:** số điểm phải đưa vào phép tính và số cửa sổ phải phát ra.

Có thể dùng mô hình ước lượng để hiểu tác động của grouping:

**Số hàng kết quả xấp xỉ số nhóm × số cửa sổ.**

Đây là ước lượng cho truy vấn có aggregate theo time window; số hàng thực tế còn phụ thuộc dữ liệu thiếu, fill/gapfill và loại selector. Nếu group theo host, region, service và device_id, số nhóm tiềm năng có thể tăng theo tích số giá trị của các chiều đó.

Ví dụ, 2.000 host × 4 region × 20 service có thể tạo ra hàng chục nghìn tổ hợp nhóm, dù mỗi nhóm chỉ trả một hàng cho một cửa sổ. Giảm số nhóm không cần thiết thường hiệu quả hơn việc chỉ tăng CPU.

## 4. Thiết kế tag và field cho truy vấn

### 4.1. Quy tắc chung

Dùng tag cho metadata nhận diện nguồn hoặc ngữ cảnh; dùng field cho giá trị đo.

| Dữ liệu | Cách lưu thường phù hợp | Lý do |
|---|---|---|
| host | Tag | Dùng để lọc và group theo máy |
| region | Tag | Metadata ổn định, thường dùng trong dashboard |
| service | Tag | Phân nhóm theo dịch vụ |
| interface | Tag | Chiều nhận diện thiết bị hoặc cổng |
| cpu usage | Field | Giá trị số đo |
| temperature | Field | Giá trị số đo |
| request duration | Field | Giá trị số |
| request_id | Thường là field | Giá trị duy nhất hoặc thay đổi liên tục |
| random trace/span ID | Thường là field | Cardinality rất cao nếu biến thành tag |
| status class | Có thể là tag | Nếu tập giá trị nhỏ, ổn định và thường dùng để group |
| event payload | Field | Nội dung dữ liệu, không phải chiều nhận diện phổ biến |

Tag chỉ lưu giá trị chuỗi. Field có thể lưu số nguyên, số thực, chuỗi hoặc boolean tùy engine và schema.

### 4.2. Cardinality trong TSM/TSI

Trong TSM, mỗi tổ hợp measurement và tag set có thể tạo ra series; field key cũng tham gia series key. Vì vậy, tag có giá trị duy nhất cho từng request, UUID, email, URL đầy đủ hoặc session có thể tạo ra số series rất lớn.

Ví dụ schema rủi ro:

```text
http_request,host=api-01,request_id=7f0...,path=/checkout duration_ms=142
http_request,host=api-01,request_id=8a1...,path=/checkout duration_ms=156
```

Nếu request_id là tag, mỗi request có thể tạo một series riêng. Nếu request ID không phải chiều thường xuyên dùng để filter/group, hãy lưu nó thành field hoặc chuyển chi tiết event sang hệ thống log/tracing phù hợp.

Không có một ngưỡng cardinality duy nhất áp dụng cho mọi hệ thống. Tác động phụ thuộc RAM, số shard, TSI, số measurement và workload. Theo dõi số series, index memory, thời gian query và ingest trước khi thay schema.

### 4.3. Cardinality và schema trong InfluxDB 3

InfluxDB 3 không chịu tác động hiệu năng từ tag value cardinality theo cùng cách TSM. Tuy nhiên, schema có quá nhiều tag/field column vẫn có thể làm giảm hiệu năng:

- Nhiều cột làm tăng chi phí persist dữ liệu.
- Primary key chứa nhiều tag có thể làm tăng chi phí sắp xếp.
- Query chọn quá nhiều cột cần đọc và xử lý nhiều dữ liệu hơn.
- Schema không đồng nhất tạo nhiều null column và làm tăng công việc của engine.

Vì vậy, quy tắc cho InfluxDB 3 là: không cần né mọi tag value cardinality như TSM, nhưng vẫn phải giữ table có schema gọn, đồng nhất và chỉ chứa các chiều hữu ích.

## 5. Tối ưu bộ lọc tag

### 5.1. Luôn giới hạn time range

Time range là một trong những điều kiện quan trọng nhất của truy vấn time-series. Không query toàn bộ lịch sử nếu dashboard chỉ hiển thị 6 giờ gần nhất.

Mẫu InfluxQL:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE
    time >= now() - 24h
    AND time < now()
    AND "host" = 'server-01'
    AND "cpu" = 'cpu-total'
```

Mẫu SQL cho InfluxDB 3:

```sql
SELECT time, host, usage_idle
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
    AND host = 'server-01'
    AND cpu = 'cpu-total'
```

Hai mẫu đều giới hạn thời gian, lọc tag host/cpu và chỉ chọn field cần dùng. Cú pháp time interval khác nhau theo query language; không trộn cú pháp InfluxQL 24h vào SQL INTERVAL.

### 5.2. Dùng điều kiện tag chính xác khi có thể

Trong TSM, tag được index. Khi dashboard cần một host cụ thể, điều kiện equality như host = 'server-01' thường có thể thu hẹp series tốt hơn một regex rộng như host =~ /server-.*/.

Ưu tiên:

- Measurement/table cụ thể.
- Time range hẹp nhưng đủ cho yêu cầu.
- Tag equality hoặc danh sách giá trị hữu hạn.
- Field cần thiết.
- Tránh SELECT * nếu không cần mọi cột.

Regex hữu ích khi người dùng cần tìm một họ tag, nhưng pattern rộng có thể chọn nhiều series và làm tăng lượng dữ liệu phải xử lý. Nếu dashboard có danh sách host đã biết, dùng lựa chọn host cụ thể thay vì regex bao trùm cả fleet.

Trong InfluxDB 3, điều kiện tag vẫn là điều kiện trên column. Query planner có thể áp dụng filter trong kế hoạch scan. Hãy kiểm tra EXPLAIN ANALYZE để biết filter được áp dụng ở đâu và dữ liệu scan giảm bao nhiêu; không suy ra rằng tag equality luôn có cùng cơ chế index với TSI.

### 5.3. Lọc measurement/table và field sớm

Một query cần CPU usage không nên đọc toàn bộ measurement rồi mới loại các field khác.

Trong Flux, lọc _measurement và _field ngay sau range():

```flux
from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.host == "server-01" and
        r.cpu == "cpu-total"
    )
```

Cách này thu hẹp dữ liệu trước các phép group, map hoặc join tiếp theo. Không trì hoãn filter đến cuối pipeline.

### 5.4. Tránh tính toán inline trong filter Flux

Filter Flux có thể pushdown khi các giá trị so sánh là tĩnh. Nếu nối chuỗi hoặc tính toán ngay bên trong predicate, filter có thể không được pushdown; dữ liệu sau range sẽ được nạp vào bộ nhớ trước khi lọc.

Không nên:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r.region == v.provider + v.region
    )
```

Nên tính giá trị trước rồi truyền vào filter:

```flux
region = v.provider + v.region

from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) => r.region == region)
```

Cách thứ hai giúp filter giữ được khả năng pushdown theo hướng dẫn tối ưu Flux.

## 6. Tối ưu group trong TSM/TSI

### 6.1. InfluxQL: group theo đúng tag cần báo cáo

Trong InfluxQL, GROUP BY có thể nhóm theo tag, nhiều tag hoặc time interval.

Ví dụ tổng hợp CPU theo host trong từng cửa sổ 5 phút:

```sql
SELECT mean("usage_user") AS "cpu_user_mean"
FROM "cpu"
WHERE
    time >= now() - 6h
    AND time < now()
    AND "region" = 'ap-southeast'
GROUP BY time(5m), "host"
fill(null)
```

Truy vấn chỉ nhóm theo host vì dashboard cần một chuỗi cho mỗi host. Nếu dashboard chỉ cần một đường tổng hợp toàn region, bỏ host khỏi GROUP BY để giảm số nhóm.

GROUP BY * hoặc group theo nhiều tag sẽ giữ lại nhiều chiều dữ liệu. Chỉ dùng khi dashboard thực sự cần phân biệt từng tổ hợp tag.

### 6.2. Flux: group key quyết định cách chia bảng

Flux xử lý dữ liệu thành các table. Group key xác định các row thuộc cùng table. Mỗi tổ hợp giá trị trong các cột group key có thể tạo thành một table riêng.

Ví dụ giữ các chiều host và region:

```flux
from(bucket: "telegraf")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user" and
        r.region == "ap-southeast"
    )
    |> group(columns: ["host", "region", "_field"])
```

Nếu group theo host, region, service, container_id, request_id, số table có thể tăng rất nhanh. Chỉ giữ các cột mà kết quả cuối cần phân biệt.

### 6.3. Đặt group trước aggregate khi cần xác định từng chuỗi

Trong Flux, aggregateWindow áp dụng theo từng table/group key. Nếu cần một kết quả riêng cho mỗi host, phải bảo đảm host nằm trong group key trước khi aggregate.

```flux
from(bucket: "telegraf")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> group(columns: ["host", "_field"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
```

Không group theo tag không cần thiết chỉ vì nó có sẵn trong schema. Một group key nhiều chiều sẽ làm tăng số bảng Flux và công việc tổng hợp.

## 7. Tối ưu group trong InfluxDB 3

Trong SQL, GROUP BY tạo một nhóm cho mỗi tổ hợp giá trị của các cột được liệt kê. Các cột được chọn ngoài aggregate cần có mặt trong GROUP BY hoặc nằm trong biểu thức aggregate/selector phù hợp.

Ví dụ group theo host:

```sql
SELECT
    host,
    AVG(usage_user) AS cpu_user_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time < now()
GROUP BY host
```

Nếu dashboard cần cả region và host, thêm đúng hai chiều:

```sql
SELECT
    region,
    host,
    AVG(usage_user) AS cpu_user_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time < now()
GROUP BY region, host
```

Không thêm mọi tag vào GROUP BY. Nếu kết quả cần một giá trị mỗi host, group thêm container_id hoặc request_id sẽ thay đổi ngữ nghĩa và tăng số nhóm.

### 7.1. Thứ tự tag column trong InfluxDB 3

Trong InfluxDB 3 Core/Enterprise, lần ghi đầu tiên vào table xác định thứ tự cột vật lý. Các cột ở đầu thường được lọc/truy cập nhanh hơn.

Giả sử dashboard thường lọc region rồi host:

1. Đưa region lên trước trong thứ tự tag của lần ghi đầu tiên.
2. Đưa host tiếp theo.
3. Sau đó mới đến các tag ít được lọc hơn.
4. Đặt field đo sau các tag nhận diện theo schema phù hợp.
5. Giữ cấu trúc table đồng nhất trong các lần ghi.

Nếu table đã được tạo với thứ tự cột không phù hợp, không giả định có thể reorder cột trực tiếp. Đánh giá phương án table mới và backfill theo schema mong muốn trước khi thay đổi production.

Đây là tối ưu riêng của InfluxDB 3; không áp dụng khái niệm column order first write như một quy tắc TSI của InfluxDB 2.x.

## 8. Chọn phép tổng hợp đúng ngữ nghĩa

Tối ưu không chỉ là làm query chạy nhanh. Aggregate sai sẽ tạo dashboard nhanh nhưng hiển thị dữ liệu sai.

| Loại dữ liệu | Aggregate/selector thường phù hợp | Cần tránh |
|---|---|---|
| CPU utilization | mean, max | sum các phần trăm nếu không có ý nghĩa |
| Temperature | mean, min, max | sum nhiệt độ |
| Disk used_percent | last hoặc max | mean nếu mục tiêu là dung lượng cao nhất |
| Request count | sum hoặc count tùy cách lưu | mean của counter tích lũy |
| Counter bytes_total | tính delta/rate, xử lý reset | sum trực tiếp giá trị counter tích lũy |
| Latency | percentile, max, mean tùy SLO | chỉ dùng mean nếu cần tail latency |
| State boolean | last hoặc tỷ lệ true theo cửa sổ | cộng boolean mà không định nghĩa ý nghĩa |

### 8.1. Aggregate và selector khác nhau

Aggregate tính một giá trị đại diện từ nhiều row, ví dụ mean, sum, min, max, count.

Selector chọn một row hoặc giá trị theo quy tắc, ví dụ first, last, max hoặc min tùy API. Trong SQL InfluxDB 3, selector có thể trả cấu trúc chứa cả timestamp và value của row được chọn.

Nếu dashboard cần “giá trị mới nhất” và thời điểm của nó, dùng selector last thay vì chỉ tính mean. Nếu cần “đỉnh cao nhất trong cửa sổ”, dùng max selector khi cần biết cả thời điểm đỉnh.

### 8.2. Tránh average của các average

Giả sử host A có 100 mẫu, host B có 10 mẫu. Lấy trung bình hai giá trị trung bình của A và B sẽ cho mỗi host trọng số bằng nhau, không phải mỗi sample trọng số bằng nhau.

Để tính mean tổng hợp chính xác từ các nhóm:

- Lưu hoặc tính sum và count cho từng nhóm.
- Tính tổng sum chia tổng count.
- Không lấy trung bình đơn giản của các mean nếu số mẫu mỗi nhóm khác nhau.

Điều này đặc biệt quan trọng khi dữ liệu có missing samples hoặc tần suất gửi không đồng đều.

### 8.3. Chọn cửa sổ thời gian phù hợp

Cửa sổ quá ngắn tạo nhiều nhóm thời gian và nhiều kết quả. Ví dụ query 30 ngày dữ liệu với cửa sổ 1 giây có thể tạo hàng triệu cửa sổ cho mỗi group.

Chọn interval dựa trên:

- Độ phân giải dashboard cần hiển thị.
- Tần suất dữ liệu nguồn.
- Độ dài time range.
- Mục tiêu phát hiện spike.
- Ngân sách CPU, memory và kích thước response.

Ví dụ:

| Time range | Cửa sổ minh họa | Mục đích |
|---|---|---|
| 15 phút | 10–30 giây | Điều tra gần realtime |
| 6 giờ | 1–5 phút | Dashboard vận hành |
| 7 ngày | 5–15 phút | Xu hướng theo ngày |
| 30 ngày | 1 giờ | Báo cáo dài hạn |

Các khoảng trên là điểm bắt đầu để benchmark, không phải giới hạn cố định của InfluxDB.

### 8.4. Cẩn thận với empty windows và fill

InfluxQL có thể dùng fill behavior khi GROUP BY time tạo cửa sổ không có điểm. Flux aggregateWindow có createEmpty. InfluxDB 3 SQL có date_bin_gapfill khi cần lấp khoảng trống.

Chỉ lấp khoảng trống khi dashboard cần. Dùng fill zero cho temperature hoặc disk usage có thể khiến người xem hiểu nhầm “không có dữ liệu” thành “giá trị bằng zero”. Dữ liệu thiếu cần được phân biệt với dữ liệu đo bằng zero.

## 9. Mẫu tối ưu trên InfluxDB 1.x/2.x TSM

### 9.1. InfluxQL: lọc tag, group và aggregate

Ví dụ tổng hợp CPU theo host mỗi 5 phút:

```sql
SELECT
    mean("usage_idle") AS "usage_idle_mean"
FROM "cpu"
WHERE
    time >= now() - 24h
    AND time < now()
    AND "region" = 'ap-southeast'
    AND "cpu" = 'cpu-total'
GROUP BY time(5m), "host"
fill(null)
```

Lý do query gọn:

- Có time range giới hạn.
- Lọc region và cpu bằng tag.
- Chỉ tổng hợp field usage_idle.
- Group theo host vì đó là chiều cần hiển thị.
- Cửa sổ 5 phút giảm số row trả về so với raw samples.

Nếu chỉ cần mức sử dụng trung bình của toàn region, bỏ host khỏi GROUP BY. Nếu cần từng host nhưng không cần từng CPU core, lọc cpu='cpu-total' để tránh tạo nhiều chuỗi không cần thiết.

### 9.2. Flux: pushdown trước, xử lý trong memory sau

Ví dụ query tương đương:

```flux
host = "server-01"
region = "ap-southeast"

from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.host == host and
        r.region == region and
        r.cpu == "cpu-total"
    )
    |> group(columns: ["host", "region", "_field"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
    |> yield(name: "cpu_idle_mean")
```

Bắt đầu bằng range, filter, group và aggregate có thể pushdown. Sau khi một function không pushdown chạy, Flux có thể phải nạp dữ liệu vào memory và xử lý các bước tiếp theo tại query engine.

### 9.3. Trì hoãn các function nặng

Các function Flux như map(), reduce(), join(), union() và pivot() thường tốn CPU hoặc memory hơn các filter/aggregate cơ bản.

Nếu cần map() chỉ để gán một giá trị tĩnh, cân nhắc set(). Nếu cần join nhiều stream, hãy lọc time range, measurement, field và tag trước khi join để giảm lượng dữ liệu mỗi phía.

Ví dụ, không pivot raw data nhiều ngày trước khi lọc:

```flux
// Không nên: pivot dữ liệu rộng trước khi giới hạn host và field.
from(bucket: "telegraf")
    |> range(start: -30d)
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Nên lọc trước:

```flux
from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r.host == "server-01" and
        (r._field == "usage_idle" or r._field == "usage_user")
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

### 9.4. Dùng Flux profiler

Có thể bật profiler để xem thống kê query và operator:

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.host == "server-01"
    )
    |> group(columns: ["host", "_field"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
```

Profiler query cung cấp thống kê toàn script; profiler operator cho biết chi phí theo từng bước. So sánh trước/sau khi thay đổi filter, group hoặc window để xác định cải thiện thực tế.

## 10. Mẫu tối ưu trên InfluxDB 3 DataFusion/Parquet

### 10.1. SQL filter, DATE_BIN và GROUP BY

Ví dụ tổng hợp CPU theo region và host trong cửa sổ 5 phút:

```sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket,
    region,
    host,
    AVG(usage_idle) AS usage_idle_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
    AND region = 'ap-southeast'
    AND host = 'server-01'
    AND cpu = 'cpu-total'
GROUP BY 1, region, host
ORDER BY bucket
```

Giải thích:

- WHERE time giới hạn phạm vi thời gian cần scan.
- Tag predicates thu hẹp các row theo region, host và cpu.
- DATE_BIN gán mỗi timestamp vào một cửa sổ 5 phút.
- GROUP BY 1 nhóm theo cột bucket đã tính ở vị trí đầu tiên trong SELECT.
- region và host giữ lại các chiều mà dashboard cần phân biệt.
- AVG tính giá trị trung bình cho mỗi group/window.

Trong SQL InfluxDB 3, GROUP BY có thể dùng alias hoặc column ordinal. Khi alias của cột thời gian được đặt là time, engine có thể hiểu time trong GROUP BY là cột time nguồn; dùng ordinal 1 hoặc alias khác như bucket để tránh nhầm.

### 10.2. Chỉ group theo tag cần thiết

Nếu dashboard chỉ cần một giá trị trung bình theo region, query đơn giản hơn:

```sql
SELECT
    region,
    AVG(usage_idle) AS usage_idle_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
GROUP BY region
```

Không thêm host vào GROUP BY nếu người xem không cần từng host. Mỗi dimension bổ sung có thể tăng số group và chi phí repartition/aggregate.

### 10.3. Projection: chỉ đọc các cột cần thiết

Nếu dashboard chỉ cần time, host và usage_idle, tránh SELECT *. Đọc ít cột hơn giúp query engine xử lý ít dữ liệu hơn trong mô hình columnar.

```sql
SELECT time, host, usage_idle
FROM cpu
WHERE
    time >= now() - INTERVAL '1 hour'
    AND host = 'server-01'
ORDER BY time
```

Projection cần giữ các cột phục vụ filter, group, aggregate và output. Không bỏ cột đang được dùng trong WHERE hoặc GROUP BY.

### 10.4. Dùng selector khi cần giá trị gắn với timestamp

Để lấy giá trị lớn nhất và timestamp tương ứng cho mỗi room:

```sql
SELECT
    room,
    selector_max(temp, time)['time'] AS max_time,
    selector_max(temp, time)['value'] AS max_temp
FROM home
WHERE
    time >= now() - INTERVAL '24 hours'
GROUP BY room
```

Selector trả struct có time và value. Đây là cách phù hợp hơn nếu cần biết thời điểm xảy ra cực trị, thay vì chỉ lấy MAX(temp) và mất timestamp của row được chọn.

## 11. Đọc query plan của InfluxDB 3

DataFusion có thể hiển thị logical plan và physical plan qua EXPLAIN. EXPLAIN không thực thi statement; EXPLAIN ANALYZE thực thi và trả thêm runtime metrics.

Ví dụ:

```sql
EXPLAIN ANALYZE
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket,
    host,
    AVG(usage_idle) AS usage_idle_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
    AND host = 'server-01'
GROUP BY 1, host
```

Các thành phần có thể gặp:

| Thành phần plan | Ý nghĩa |
|---|---|
| ParquetExec | Đọc row groups/files từ Parquet |
| FilterExec | Áp dụng predicate filter |
| ProjectionExec | Chỉ giữ/tính các cột cần thiết |
| AggregateExec Partial | Tính aggregate cục bộ trên từng partition |
| RepartitionExec | Phân phối dữ liệu theo group key |
| AggregateExec Final | Hợp nhất kết quả aggregate |
| SortExec | Sắp xếp output nếu query yêu cầu |

Các chỉ số nên xem:

- bytes_scanned: lượng dữ liệu đọc.
- output_rows: số row sau một operator.
- elapsed_compute: thời gian tính toán.
- fetch_time: thời gian chờ lấy dữ liệu.
- row_groups_pruned_statistics: row groups được bỏ qua nhờ thống kê.
- pushdown_rows_filtered: số row bị loại trong quá trình scan khi predicate pushdown áp dụng.

Không yêu cầu mọi query phải có đúng cùng một operator plan. Plan phụ thuộc schema, dữ liệu, version và query. Mục tiêu là xác định filter có giảm scan không, projection có giới hạn cột không và aggregate có tạo quá nhiều group hay không.

## 12. So sánh kỹ thuật tối ưu theo engine

| Chủ đề | TSM/TSI: InfluxDB 1.x/2.x | DataFusion/Parquet: InfluxDB 3 |
|---|---|---|
| Filter tag | Tận dụng tag index; equality trên tag thường hiệu quả | Filter trên column; kiểm tra plan và scan metrics |
| Filter field | Field không có index như tag; có thể phải kiểm tra nhiều điểm trong series | DataFusion lọc field column trong scan/plan |
| Time range | Giới hạn shard/time range và dữ liệu cần đọc | Giới hạn file/row group/row cần scan; kiểm tra pruning |
| High cardinality | Nhiều series tăng chi phí TSI/index và memory | Tag value cardinality không gây tác động kiểu TSM; nhiều tag column vẫn tăng chi phí |
| Column order | Không dùng quy tắc first-write column order của InfluxDB 3 | Lần ghi đầu tiên quyết định thứ tự cột vật lý |
| Group | GROUP BY tag/time hoặc Flux group key | SQL GROUP BY theo column/expression |
| Time aggregation | InfluxQL time() hoặc Flux aggregateWindow() | DATE_BIN() và GROUP BY |
| Pushdown | Flux cần đặt các thao tác pushdown sớm | SQL optimizer tạo physical plan; xác minh bằng EXPLAIN ANALYZE |
| Profiling | Flux query/operator profiler | EXPLAIN ANALYZE/VERBOSE |

## 13. Quy trình benchmark trước và sau tối ưu

Không kết luận query nhanh hơn chỉ từ việc code ngắn hơn. Dùng cùng một workload và cùng dữ liệu.

### Bước 1 — Chốt workload

Ghi lại:

- Time range.
- Measurement/table.
- Tag filter.
- Field.
- Group dimensions.
- Aggregate function.
- Window duration.
- Kích thước kết quả mong muốn.
- Số request đồng thời.

### Bước 2 — Chụp baseline

Đo ít nhất:

- Query latency p50, p95, p99.
- CPU và memory của server.
- Bytes scanned hoặc số row/series được đọc nếu engine cung cấp.
- Số group và số row output.
- Thời gian client nhận đủ response.

### Bước 3 — Thay một yếu tố

Ví dụ lần lượt:

1. Thêm time range.
2. Thêm tag equality.
3. Bỏ các tag không cần khỏi GROUP BY.
4. Tăng window duration từ 30 giây lên 5 phút.
5. Chỉ SELECT các field cần thiết.
6. Đưa filter trước pivot/join/map.
7. Với InfluxDB 3, kiểm tra thứ tự tag column và query plan.

Không thay đồng thời tất cả yếu tố nếu muốn biết chính xác điều gì tạo ra cải thiện.

### Bước 4 — Chạy nhiều lần

Cache, file system, object store và tải nền có thể làm một lần đo lệch đáng kể. Chạy lặp trong điều kiện tương đương; tách lần warm-up khỏi kết quả chính nếu cần.

### Bước 5 — So sánh tính đúng đắn

So sánh số group, số row, giá trị aggregate và ranh giới cửa sổ. Query nhanh hơn nhưng thiếu host, mất tag hoặc thay đổi cách tính trung bình là regression.

## 14. Bài thực hành: tối ưu dashboard CPU

Giả sử Telegraf ghi measurement cpu với:

- Tag: host, region, cpu.
- Field: usage_idle, usage_user, usage_system.
- Tần suất: mỗi 10 giây.
- Dashboard: 24 giờ gần nhất, một đường cho mỗi host, trung bình mỗi 5 phút.

### 14.1. Query chưa tối ưu

```flux
from(bucket: "telegraf")
    |> range(start: -30d)
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r.region == "ap-southeast"
    )
    |> group(columns: [
        "host", "region", "cpu", "request_id"
    ])
    |> aggregateWindow(
        every: 10s,
        fn: mean,
        createEmpty: true
    )
```

Các vấn đề:

- Đọc 30 ngày dù dashboard chỉ cần 24 giờ.
- Pivot trước khi filter.
- Group theo request_id không cần thiết và có thể làm tăng group count.
- Giữ cpu dù dashboard chỉ cần cpu-total.
- Cửa sổ 10 giây tạo nhiều điểm output hơn yêu cầu.
- createEmpty=true có thể tạo nhiều cửa sổ rỗng.

### 14.2. Query Flux được tối ưu

```flux
from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.region == "ap-southeast" and
        r.cpu == "cpu-total"
    )
    |> group(columns: ["host", "region", "_field"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
```

Query mới giới hạn time range, lọc measurement/field/tag trước group, chỉ giữ các chiều cần hiển thị và giảm độ phân giải output xuống 5 phút.

### 14.3. Query SQL tương ứng cho InfluxDB 3

```sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket,
    host,
    AVG(usage_idle) AS usage_idle_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
    AND region = 'ap-southeast'
    AND cpu = 'cpu-total'
GROUP BY 1, host
ORDER BY bucket, host
```

Nếu query này chạy trên InfluxDB 3, dùng EXPLAIN ANALYZE để kiểm tra Parquet scan, filter predicate, pruning và số row sau aggregate. Không chuyển query Flux ở phần trước sang InfluxDB 3 vì Flux không được hỗ trợ ở thế hệ này.

### 14.4. Kiểm tra kết quả

- Có một chuỗi kết quả cho mỗi host.
- Mỗi điểm đại diện cho mean trong cửa sổ 5 phút.
- Chỉ lấy cpu-total.
- Không tạo group theo request_id hoặc chiều không dùng.
- Số row output giảm đáng kể so với raw samples.
- Giá trị mean được so sánh với query gốc trên cùng time range để xác nhận đúng.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| TSM query chậm dù chỉ trả ít row | Phải tìm qua quá nhiều series hoặc time range rộng | Lọc tag có chọn lọc, giới hạn time range, xem cardinality |
| TSI/index memory tăng | Tag có nhiều giá trị duy nhất | Chuyển ID không cần filter thành field; xem lại tag set |
| Filter Flux chạy chậm | Predicate không pushdown do biểu thức inline | Tính biến ngoài filter; đặt filter sớm |
| Flux memory tăng sau pivot | Pivot trước khi thu hẹp dữ liệu | Range/filter/group trước pivot |
| Dashboard tạo quá nhiều series | Group theo mọi tag | Chỉ group theo chiều người dùng cần |
| Aggregate trả quá nhiều điểm | Window quá nhỏ so với time range | Tăng interval hoặc dùng downsampled data |
| Dashboard mất spike | Dùng mean trong khi cần cực đại | Dùng max hoặc selector phù hợp |
| Disk average che dung lượng cao | Dùng mean thay vì last/max | Chọn last hoặc max theo nghiệp vụ |
| Trung bình tổng sai | Trung bình các mean không trọng số | Tổng sum và count rồi chia |
| InfluxDB 3 query đọc nhiều cột | SELECT * hoặc schema rộng | Projection cột cần thiết, giữ table gọn |
| InfluxDB 3 filter không giảm scan | Time/tag predicate chưa tạo pruning như kỳ vọng | Xem EXPLAIN ANALYZE, schema column order, time range |
| InfluxDB 3 group tốn CPU | Quá nhiều group key | Giảm chiều GROUP BY và aggregate theo mục đích |
| Query Flux báo unsupported trên v3 | Dùng query language của v2 | Dùng SQL hoặc InfluxQL trên InfluxDB 3 |

## 16. Checklist tối ưu production

- [ ] Đã xác định query chạy trên TSM/TSI hay DataFusion/Parquet.
- [ ] Đã xác định InfluxDB version và query language được hỗ trợ.
- [ ] Có time range rõ ràng cho mọi dashboard/query thường xuyên.
- [ ] Chỉ SELECT field và tag cần thiết.
- [ ] Dùng tag cho metadata được filter/group; field cho giá trị đo.
- [ ] Với TSM, đã kiểm tra high series cardinality và tag index.
- [ ] Với InfluxDB 3, đã kiểm tra wide/sparse schema và số tag columns.
- [ ] Với InfluxDB 3, tag thường được filter đã được ưu tiên trong thứ tự cột lần ghi đầu tiên.
- [ ] Filter measurement/table, field và tag trước các function nặng.
- [ ] Flux filter sử dụng giá trị tĩnh hoặc biến đã tính trước.
- [ ] Không pivot/join/map/reduce trước khi thu hẹp dữ liệu.
- [ ] Group key chỉ chứa chiều dashboard cần phân biệt.
- [ ] Không GROUP BY * nếu không có yêu cầu rõ ràng.
- [ ] Aggregate function phù hợp với ý nghĩa metric.
- [ ] Window duration phù hợp time range và độ phân giải.
- [ ] Chỉ fill/gapfill khi ứng dụng cần hiển thị khoảng trống.
- [ ] Đã dùng Flux profiler cho InfluxDB 2.x khi cần.
- [ ] Đã dùng EXPLAIN ANALYZE cho InfluxDB 3 khi cần.
- [ ] Đã so sánh latency, bytes/rows scanned, CPU và memory trước/sau.
- [ ] Đã xác nhận kết quả aggregate không đổi sai ngữ nghĩa.
- [ ] Đã kiểm thử với dữ liệu và concurrency gần production.

## 17. Phạm vi phiên bản và lưu ý tương thích

| Phiên bản/bộ máy | Nguyên tắc áp dụng |
|---|---|
| InfluxDB 1.x TSM | InfluxQL; tag index, series cardinality, GROUP BY tag/time |
| InfluxDB 2.x TSM | InfluxQL và Flux; TSI/series index; Flux pushdown và profiler |
| InfluxDB 2.10 | Kiểm tra danh sách pushdown của đúng release; không giả định mọi function combination đều được hỗ trợ |
| InfluxDB 3 Core | DataFusion/Parquet; SQL và InfluxQL; Flux không được hỗ trợ |
| InfluxDB 3 Enterprise | Cùng nguyên tắc schema/query DataFusion/Parquet; xem thêm tài liệu tuning theo deployment |

Một số tối ưu Flux phụ thuộc phiên bản server và query engine. Tài liệu Flux hiện hành nêu nhiều pushdown cho InfluxDB 2.10 và InfluxDB Cloud, đồng thời có một số khác biệt giữa hai nguồn. Luôn kiểm tra ma trận pushdown của phiên bản đang vận hành.

Với InfluxDB 3, schema và thứ tự column cần được hoạch định trước lần ghi đầu tiên. Nếu thay đổi mô hình query hoặc thêm chiều tag sau này, đánh giá tác động lên table hiện tại thay vì giả định thứ tự cột tự được tối ưu lại.

## 18. Kết luận

Tối ưu filter, group và aggregate phải bắt đầu từ bộ máy đang chạy. Với TSM/TSI của InfluxDB 1.x/2.x, tag index và series cardinality là hai yếu tố quan trọng; hãy lọc theo time range và tag sớm, giữ group key gọn và tận dụng Flux pushdown trước các function nặng. Với InfluxDB 3, DataFusion/Parquet xử lý truy vấn theo column và query plan; hãy ưu tiên các tag thường lọc trong thứ tự cột lần ghi đầu, giữ schema hẹp/đồng nhất, dùng WHERE và DATE_BIN/GROUP BY hợp lý, rồi xác minh bằng EXPLAIN ANALYZE.

Phép aggregate phải đúng ngữ nghĩa metric. Mean phù hợp với mức tải trung bình, max/last phù hợp với một số gauge, sum phù hợp với lượng tăng thêm, còn counter tích lũy cần xử lý delta/rate. Chọn đúng time window và group dimensions giúp giảm CPU, memory và số row trả về mà vẫn giữ dashboard chính xác.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS v2 — Optimize Flux queries, pushdowns, filter expressions, window sizes, heavy functions và profiler: https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/
2. InfluxDB OSS v2 — Storage engine, TSM, WAL, cache và TSI series index: https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/
3. InfluxDB OSS v2 — Schema design, tag indexing, field/tag choice và cardinality: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/
4. InfluxDB OSS v2 — Resolve high series cardinality: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/
5. InfluxDB 3 Core — Schema design recommendations, column order, wide/sparse schema và tag cardinality: https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/
6. InfluxDB 3 Core — SQL WHERE clause, filter fields/tags/time: https://docs.influxdata.com/influxdb3/core/reference/sql/where/
7. InfluxDB 3 Core — Aggregate data with SQL, GROUP BY, selectors và DATE_BIN: https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/
8. InfluxDB 3 Core — SQL GROUP BY: https://docs.influxdata.com/influxdb3/core/reference/sql/group-by/
9. InfluxDB 3 Core — DATE_BIN time function: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/
10. InfluxDB 3 Core — EXPLAIN and EXPLAIN ANALYZE: https://docs.influxdata.com/influxdb3/core/reference/sql/explain/
11. InfluxDB 3 Enterprise — Schema design recommendations: https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/
