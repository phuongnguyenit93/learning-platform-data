# Truy vấn nhiều measurement và giới hạn ghép dữ liệu của InfluxQL

> **Chương:** InfluxQL. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giải thích cách đọc dữ liệu từ nhiều measurement trong một câu SELECT, dùng danh sách measurement hoặc regex ở FROM, hiểu cách InfluxDB trả kết quả và phân biệt thao tác này với JOIN. Trọng tâm là giới hạn của InfluxQL khi cần ghép các phép đo liên quan theo thời gian/tag, khác biệt giữa InfluxDB 1.x, OSS 2.x và 3 Core, cùng các cách chọn công cụ phù hợp khi cần kết hợp dữ liệu.

## 1. Mục tiêu và phạm vi

Một hệ thống giám sát thường lưu dữ liệu thành nhiều measurement:

- cpu: mức sử dụng CPU theo host.
- mem: dung lượng bộ nhớ theo host.
- disk: dung lượng đĩa theo mount point.
- weather: nhiệt độ/độ ẩm theo sensor.
- alarm_events: sự kiện cảnh báo theo thiết bị.

Khi cần đọc nhanh CPU và memory trong cùng một khoảng thời gian, InfluxQL cho phép một số cách truy vấn nhiều measurement. Nhưng khi cần ghép một mẫu CPU với một mẫu memory theo cùng host/time, hoặc tính cpu_usage / memory_used từ hai measurement, giới hạn của InfluxQL trở nên quan trọng.

Sau bài này, người học có thể:

1. Viết SELECT ... FROM measurement_a, measurement_b và dùng regex để chọn một nhóm measurement.
2. Hiểu kết quả multi-measurement query theo từng thế hệ InfluxDB.
3. Dùng WHERE, GROUP BY time() và tag filters mà không nhầm chúng với phép ghép bản ghi.
4. Phân biệt multi-measurement read với relational JOIN.
5. Nhận biết vì sao trùng timestamp hoặc tag không tự tạo quan hệ giữa hai measurement.
6. Chọn cách xử lý khi cần cross-measurement math, correlation hoặc ghép sự kiện.

**Phạm vi:** tập trung vào multi-measurement SELECT và giới hạn ghép dữ liệu của InfluxQL. Bài không đi sâu vào thiết kế schema tổng thể, cú pháp JOIN SQL chi tiết ngoài phần so sánh, hay xử lý pipeline bằng Telegraf.

## 2. Measurement và series: hai khái niệm cần tách biệt

Trong InfluxDB 1.x/2.x, measurement là nhóm dữ liệu tương tự table; mỗi measurement có thể có fields và tags riêng. Series được xác định bởi measurement cùng tag set.

Ví dụ line protocol:

~~~text
cpu,host=app-01 usage_idle=94.8,usage_user=3.2 1796644800000000000
mem,host=app-01 used_percent=68.4,available=3221225472i 1796644800000000000
disk,host=app-01,path=/var used_percent=72.1 1796644800000000000
~~~

Ở đây:

- Có ba measurement: cpu, mem, disk.
- host=app-01 là tag chung, nhưng không làm ba measurement trở thành một bảng quan hệ.
- usage_idle, usage_user, used_percent, available là các field thuộc measurement tương ứng.
- Timestamp trùng nhau biểu thị thời điểm ghi; nó không phải khóa ngoại tự động liên kết các điểm.

Một database có thể lưu các phép đo liên quan về cùng host, cùng thời điểm, nhưng InfluxQL vẫn coi chúng là các measurement riêng. Muốn kết hợp chúng thành một bản ghi duy nhất cần ngôn ngữ/cơ chế có khả năng join hoặc dữ liệu đã được hợp nhất từ trước.

## 3. Đọc nhiều measurement bằng danh sách trong FROM

### 3.1. Cú pháp

InfluxQL cho phép liệt kê nhiều measurement, phân cách bằng dấu phẩy:

~~~sql
SELECT *
FROM "cpu", "mem"
WHERE time >= now() - 1h
~~~

Trong InfluxDB 1.x và OSS 2.x InfluxQL compatibility, đây là một cách đọc nhiều measurement trong cùng một câu lệnh. Ví dụ chính thức cho thấy kết quả được chia thành các result groups có tên measurement riêng, chẳng hạn Name: cpu và Name: mem.

### 3.2. Ví dụ với các phép đo khác nhau

~~~sql
SELECT *
FROM "cpu", "mem", "disk"
WHERE time >= now() - 30m
~~~

Kết quả có thể gồm:

- Nhóm cpu với các field như usage_idle, usage_user.
- Nhóm mem với used_percent, available.
- Nhóm disk với used_percent và tag path.

Trong TSM 1.x/2.x, các nhóm này được trả riêng theo measurement/series. Cùng một câu lệnh giúp client lấy nhiều nguồn trong một request, nhưng dữ liệu vẫn không được ghép theo host và time.

### 3.3. Chỉ chọn field cần thiết

~~~sql
SELECT "usage_idle", "host"
FROM "cpu"
WHERE time >= now() - 15m
  AND "host" = 'app-01'
~~~

Đọc measurement khác bằng câu lệnh riêng:

~~~sql
SELECT "used_percent", "host"
FROM "mem"
WHERE time >= now() - 15m
  AND "host" = 'app-01'
~~~

Nếu mục tiêu là xem cả hai chuỗi, có thể dùng danh sách FROM; nếu mục tiêu là tính toán giữa hai field thuộc hai measurement, cách viết đó không đủ.

### 3.4. Tên field không tồn tại ở mọi measurement

~~~sql
SELECT "usage_idle", "used_percent"
FROM "cpu", "mem"
WHERE time >= now() - 1h
~~~

usage_idle thuộc cpu, còn used_percent thuộc mem. Trong kết quả TSM, mỗi measurement vẫn có result group riêng; field không có trong measurement đó sẽ không tạo ra phép ghép hoặc giá trị thay thế. Không hiểu câu lệnh này như một bảng SQL đã join với hai cột căn chỉnh theo host/time.

## 4. Chọn measurement bằng regular expression

### 4.1. FROM regex

Khi cần đọc một nhóm measurement có tên theo quy ước, InfluxQL hỗ trợ regex trong FROM:

~~~sql
SELECT *
FROM /^sensor_.*/
WHERE time >= now() - 1h
~~~

Ví dụ này chọn các measurement có tên bắt đầu bằng sensor_. Regex dùng cú pháp Go/RE2 theo tài liệu InfluxQL.

### 4.2. Nhóm nhiều measurement theo prefix

~~~sql
SELECT *
FROM /^(cpu|mem|disk)$/
WHERE time >= now() - 30m
~~~

Regex này chọn chính xác các measurement cpu, mem, disk. Nếu danh sách cố định và ngắn, viết tên measurement tường minh thường dễ đọc và ít tốn công so khớp hơn.

### 4.3. Regex không phải JOIN

~~~sql
SELECT MEAN("used_percent")
FROM /^mem_.*/
WHERE time >= now() - 1h
GROUP BY time(5m), "host"
~~~

Query tính mean cho các measurement khớp regex theo từng measurement/series mà engine hỗ trợ; nó không kết hợp field used_percent với field của measurement khác. Regex chỉ mở rộng phạm vi nguồn ở FROM.

Regex có chi phí so khớp cao hơn tên chính xác. Tránh regex quá rộng trên database có nhiều measurement khi chỉ cần một vài nguồn cụ thể.

## 5. WHERE và GROUP BY khi FROM có nhiều measurement

### 5.1. WHERE time dùng chung phạm vi truy vấn

~~~sql
SELECT *
FROM "cpu", "mem"
WHERE time >= now() - 1h
  AND time < now()
~~~

Time predicate giới hạn dữ liệu của các nguồn được chọn. Đây là cách cần thiết để tránh quét phạm vi không cần thiết, nhưng không căn chỉnh hai measurement thành cùng một hàng.

### 5.2. Tag filter chỉ có ý nghĩa với measurement có tag đó

~~~sql
SELECT *
FROM "cpu", "mem", "disk"
WHERE time >= now() - 1h
  AND "host" = 'app-01'
~~~

Nếu cả ba measurement đều có tag host, điều kiện có thể lọc từng nguồn theo host. Nếu measurement disk chỉ dùng tag node hoặc mount, điều kiện host không thể tự suy ra quan hệ tương đương. Cần chuẩn hóa tag ở tầng ghi hoặc query riêng cho nguồn có schema khác.

### 5.3. GROUP BY time() không gom chéo measurement

~~~sql
SELECT MEAN("usage_idle")
FROM "cpu", "mem"
WHERE time >= now() - 1h
GROUP BY time(5m), "host"
~~~

GROUP BY time(5m), host áp dụng cách nhóm kết quả theo cửa sổ thời gian và tag cho các series được truy vấn. Nó không thực hiện phép ghép giữa cpu và mem, cũng không tạo một hàng có cả usage_idle lẫn used_percent.

Trong TSM 1.x/2.x, kết quả aggregate vẫn được phân tách theo measurement/series. Nếu field không tồn tại trong một measurement, measurement đó không cung cấp field để tính.

### 5.4. Không trộn aggregate và field thô trong cùng SELECT

InfluxQL không cho phép trộn aggregate function với field expression không aggregate trong cùng SELECT theo cách SQL tổng quát:

~~~sql
-- Ví dụ không hợp lệ
SELECT MEAN("usage_idle"), "used_percent"
FROM "cpu", "mem"
GROUP BY time(5m)
~~~

Ngay cả khi các field nằm ở cùng measurement, cần viết query theo quy tắc aggregate của InfluxQL. Khi các field nằm ở các measurement khác nhau, giới hạn cross-measurement còn khiến phép tính càng không thể thực hiện bằng cách ghép FROM.

## 6. Kết quả multi-measurement khác nhau theo thế hệ

### 6.1. InfluxDB 1.x (TSM)

Ví dụ:

~~~sql
SELECT *
FROM "h2o_feet", "h2o_pH"
~~~

Tài liệu 1.x hiển thị kết quả thành các nhóm riêng:

~~~text
Name: h2o_feet
time                  location       water_level
2019-08-17T00:00:00Z  santa_monica   2.064

Name: h2o_pH
time                  location       pH
2019-08-17T00:00:00Z  coyote_creek   7.00
~~~

Client nhận nhiều result groups. Các điểm cùng timestamp vẫn nằm trong nhóm measurement tương ứng; InfluxQL không tự nối hai dòng thành một dòng có water_level và pH.

### 6.2. InfluxDB OSS 2.x qua InfluxQL compatibility

OSS 2.x hỗ trợ InfluxQL qua compatibility API và DBRP mapping. Tài liệu SELECT của OSS 2.x cũng định nghĩa FROM measurement,measurement và minh họa nhiều result groups theo measurement.

Ví dụ:

~~~sql
SELECT *
FROM "temperature", "humidity"
WHERE time >= now() - 1h
~~~

Điều kiện là các measurement nằm trong phạm vi database/retention policy được ánh xạ qua DBRP tương ứng. Không nhầm tên bucket với database/RP; nếu mapping sai, query có thể không tìm thấy nguồn hoặc đọc sai nơi.

Một trang FAQ của OSS 2.x có câu chữ nói InfluxQL không hỗ trợ query nhiều measurement. Cần hiểu giới hạn ở đây là **không hỗ trợ kết hợp dữ liệu giữa measurement theo kiểu quan hệ**: tài liệu SELECT chính thức vẫn mô tả FROM có nhiều measurement và ví dụ trả kết quả riêng từng nguồn. Khi phụ thuộc vào client/edition/compatibility cụ thể, hãy kiểm tra behavior của đúng endpoint đang dùng.

### 6.3. InfluxDB 3 Core

InfluxDB 3 Core tiếp tục hỗ trợ InfluxQL. Tài liệu Core minh họa:

~~~sql
SELECT *
FROM home, weather
~~~

Ví dụ Core trả về một result table với các cột đến từ các measurement; những cột không có ở một measurement không có giá trị trong hàng tương ứng. Đây là cách trình bày khác với result groups TSM 1.x/2.x.

Điểm cốt lõi vẫn không đổi: FROM home, weather là multi-measurement read. Nó không phải JOIN ... ON ..., không căn chỉnh hàng theo time/room/sensor, và không tạo quan hệ khóa giữa các measurement.

### 6.4. Bảng so sánh

| Khả năng | InfluxDB 1.x | OSS 2.x InfluxQL compatibility | InfluxDB 3 Core InfluxQL |
| --- | --- | --- | --- |
| FROM liệt kê nhiều measurement | Có | Có trong SELECT reference | Có |
| FROM regex chọn nhiều measurement | Có | Có | Có |
| Cùng câu lệnh đọc nhiều nguồn | Có | Có | Có |
| Kết quả thường thấy trong tài liệu | Nhiều result groups theo measurement | Nhiều result groups theo measurement | Ví dụ Core trả một result table với cột hợp nhất |
| JOIN theo time/tag | Không | Không trong InfluxQL | Không trong InfluxQL |
| Cross-measurement math/grouping | Không | Không trong InfluxQL | Không trong InfluxQL |
| JOIN bằng SQL | Không có SQL engine tương ứng | Không qua InfluxQL; Flux có join | Có trong SQL của Core |

Định dạng trả về cụ thể còn phụ thuộc query API/CLI và client. Ứng dụng nên xử lý đúng response schema, không giả định mọi phiên bản đều trả một bảng phẳng.

## 7. Multi-measurement SELECT không phải JOIN

### 7.1. So sánh hai thao tác

| Đặc điểm | InfluxQL FROM m1, m2 | Relational JOIN |
| --- | --- | --- |
| Chọn dữ liệu từ nhiều nguồn | Có | Có |
| Ghép hàng theo điều kiện ON | Không | Có |
| Căn chỉnh theo timestamp và tag | Không tự động | Có thể định nghĩa rõ |
| Kết hợp cột hai nguồn vào một hàng theo khóa | Không phải semantics của InfluxQL | Có |
| Inner/left/right/full join | Không | Tùy query engine |
| Tính toán trực tiếp giữa field ở hai measurement | Không | Có thể sau khi join |

Ví dụ hai measurement có dữ liệu cùng time và host:

~~~text
cpu,host=app-01 usage_user=3.2 1796644800000000000
mem,host=app-01 used_percent=68.4 1796644800000000000
~~~

Multi-measurement query có thể đọc cả hai nguồn, nhưng không biến chúng thành một point duy nhất. Trùng time và host không tạo ra JOIN ON cpu.time = mem.time AND cpu.host = mem.host.

### 7.2. Không thể viết phép tính chéo measurement

Ví dụ mong muốn tính tỷ lệ CPU user trên memory:

~~~sql
-- Ý tưởng này không được InfluxQL hỗ trợ:
SELECT "cpu"."usage_user" / "mem"."used_percent"
FROM "cpu", "mem"
~~~

InfluxQL không có cú pháp tham chiếu field theo alias bảng như SQL, không có JOIN, và không ghép bản ghi trước khi thực hiện phép toán.

### 7.3. Không thể dùng GROUP BY để tạo join key

~~~sql
SELECT MEAN("usage_user"), MEAN("used_percent")
FROM "cpu", "mem"
WHERE time >= now() - 1h
GROUP BY time(5m), "host"
~~~

Không diễn giải câu lệnh này như một hàng kết quả cho từng host có cả hai mean. GROUP BY trong InfluxQL chia series theo tag và cửa sổ thời gian; nó không nối kết quả aggregate của hai measurement.

## 8. Subquery: hữu ích nhưng không thay thế JOIN

InfluxQL có subquery, tức query con nằm trong FROM của query ngoài. Ví dụ tính trung bình của một phép tính tạo từ hai field trong **cùng measurement**:

~~~sql
SELECT MEAN("net_delta")
FROM (
  SELECT "bytes_sent" - "bytes_recv" AS "net_delta"
  FROM "network"
  WHERE time >= now() - 1h
)
~~~

Query con tạo field net_delta; query ngoài aggregate field đó. Đây là phép biến đổi trong một luồng measurement, không phải ghép hai measurement khác nhau.

Không nhầm:

- **Subquery:** query trên kết quả của một query khác.
- **JOIN:** ghép các hàng từ hai nguồn dựa trên điều kiện khóa.
- **Multi-measurement FROM:** đọc nhiều measurement trong một query, không định nghĩa quan hệ ghép.

Nếu cần join, lồng nhiều subquery trong FROM không tự tạo ra cú pháp ON hoặc semantics join mà InfluxQL không có.

## 9. Những giới hạn khác khi đọc nhiều measurement

### 9.1. Schema không đồng nhất

Measurement cpu có usage_idle, measurement mem có used_percent; cùng một tên field ở hai measurement cũng có thể mang ý nghĩa/đơn vị khác nhau. Khi đọc nhiều nguồn, kiểm tra schema và unit thay vì chỉ dựa vào tên field.

### 9.2. Tag keys không nhất quán

Một measurement dùng host, nguồn khác dùng node. Điều kiện WHERE host='app-01' không tự lọc measurement chỉ có tag node. Nếu cần lọc/ghép nhất quán, chuẩn hóa tên tag ở producer hoặc dùng phép chuyển đổi ngoài InfluxQL.

### 9.3. Tần suất và timestamp khác nhau

CPU có thể được ghi mỗi 10 giây, memory mỗi 60 giây, event mỗi khi phát sinh. Dù hai measurement có chung host, chúng không có bảo đảm point ở mọi timestamp đều tồn tại. InfluxQL không tự nội suy, nearest-neighbor join hay align theo cửa sổ khi đọc nhiều measurement.

### 9.4. Field types khác nhau

Field cùng tên nhưng kiểu dữ liệu khác nhau giữa measurement có thể làm kết quả khó xử lý hoặc gây xung đột ở client/format. Kiểm tra field types trước khi đưa kết quả nhiều nguồn vào một ứng dụng.

### 9.5. Regex và phạm vi truy vấn rộng

FROM /.*/ có thể đọc mọi measurement trong database. Kết hợp SELECT * và time range lớn có thể tạo nhiều series/result groups và payload lớn. Chỉ dùng regex rộng khi thực sự cần; giới hạn time range, field và số nguồn.

### 9.6. Không dùng OR để tạo nhiều khoảng thời gian rời rạc

InfluxQL không hỗ trợ OR giữa nhiều điều kiện time range theo cách SQL thông thường; query có thể trả rỗng. Khi cần nhiều khoảng rời nhau, chạy các query riêng hoặc dùng ngôn ngữ query phù hợp.

## 10. Cách thay thế khi cần kết hợp dữ liệu

### 10.1. InfluxDB OSS 2.x: dùng Flux join

Flux hỗ trợ join các stream từ measurement/bucket khác nhau. Ví dụ hai measurement cùng có field và tag host:

~~~flux
cpuData =
  from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
      r._measurement == "cpu" and r._field == "usage_user"
    )

memData =
  from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
      r._measurement == "mem" and r._field == "used_percent"
    )

join(
  tables: {cpu: cpuData, mem: memData},
  on: ["_time", "host"]
)
~~~

Join trên yêu cầu hai stream có các cột khóa tương thích. Nếu chu kỳ lấy mẫu khác nhau, exact timestamp equality có thể không ghép được; cần window/aggregate hoặc chiến lược align trước khi join. Flux chỉ áp dụng cho các triển khai InfluxDB hỗ trợ Flux như OSS 2.x; **InfluxDB 3 Core không hỗ trợ Flux**.

### 10.2. InfluxDB 3 Core: dùng SQL JOIN

InfluxDB 3 Core cung cấp SQL engine có hỗ trợ INNER, LEFT, RIGHT và FULL OUTER JOIN. Ví dụ ghép nhiệt độ với sự kiện cảnh báo theo sensor và timestamp:

~~~sql
SELECT
  t.time,
  t.sensor,
  t.temperature_c,
  a.severity,
  a.message
FROM temperature AS t
LEFT JOIN alarm_events AS a
  ON t.time = a.time
 AND t.sensor = a.sensor
WHERE t.time >= now() - INTERVAL '1 hour'
ORDER BY t.time;
~~~

Đây mới là join quan hệ: điều kiện ON định nghĩa cách ghép hàng. Nếu hai bảng có nhiều dòng trùng cùng khóa time + sensor, kết quả có thể nhân số hàng (many-to-many); cần kiểm tra tính duy nhất của khóa hoặc aggregate trước khi join.

Không dùng cú pháp SQL JOIN trong InfluxQL. Chọn query language là sql khi gọi query API/CLI Core.

### 10.3. Gộp dữ liệu ở producer hoặc pipeline

Nếu hai phép đo luôn phát sinh cùng lúc và cần đọc như một bản ghi, có thể ghi các field liên quan vào cùng measurement với cùng tag set và timestamp:

~~~text
host_metrics,host=app-01 usage_user=3.2,mem_used_percent=68.4 1796644800000000000
~~~

Cách này chỉ phù hợp khi hai giá trị có cùng ngữ nghĩa sự kiện, chu kỳ và vòng đời. Nếu chúng có tần suất hoặc owner khác nhau, giữ measurement riêng và thực hiện join ở tầng hỗ trợ join.

Một lựa chọn khác là tạo measurement dẫn xuất từ ứng dụng, task hoặc pipeline ngoài sau khi ghép/align; phải ghi rõ nguồn gốc và thời điểm tính để người dùng phân biệt dữ liệu gốc với dữ liệu tổng hợp.

### 10.4. Bảng chọn giải pháp

| Nhu cầu | InfluxDB 1.x | OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Đọc nhiều measurement, xem kết quả riêng | InfluxQL comma-FROM/regex | InfluxQL comma-FROM/regex | InfluxQL comma-FROM/regex |
| Join theo time/tag | Ứng dụng/pipeline ngoài; TICKscript có giới hạn | Flux join hoặc ứng dụng | SQL JOIN |
| Cross-measurement arithmetic | Tiền xử lý hoặc ứng dụng | Flux/ứng dụng | SQL JOIN rồi tính |
| Đọc một tập measurement theo prefix | InfluxQL regex FROM | InfluxQL regex FROM | InfluxQL regex FROM hoặc SQL |
| Chuẩn hóa thành một point | Ghi từ producer/pipeline | Ghi từ producer/task/pipeline | Ghi từ producer/Processing Engine/SQL workflow phù hợp |

## 11. Lab: phân biệt multi-source read và JOIN

### 11.1. Điều kiện

Dùng database thử nghiệm có hai measurement:

- cpu: tags host, fields usage_user, usage_idle.
- mem: tag host, field used_percent.

Hai measurement nên có một vài timestamp giống nhau để kiểm tra trực quan. Chỉ query dữ liệu; không cần ghi hoặc xóa điểm trong lab này.

### 11.2. Bước 1 — đọc riêng từng measurement

~~~sql
SELECT "usage_user", "host"
FROM "cpu"
WHERE time >= now() - 30m
~~~

~~~sql
SELECT "used_percent", "host"
FROM "mem"
WHERE time >= now() - 30m
~~~

Ghi nhận schema, tần suất và timestamp của từng nguồn.

### 11.3. Bước 2 — đọc hai measurement trong một câu

~~~sql
SELECT *
FROM "cpu", "mem"
WHERE time >= now() - 30m
~~~

Quan sát result groups/rows theo phiên bản. Xác định dữ liệu CPU và memory có được hiển thị ở cùng một hàng theo host/time không. Trên TSM 1.x/2.x, kết quả tài liệu hóa là các nhóm riêng theo measurement; trên Core, kết quả ví dụ có thể được biểu diễn trong một bảng rộng với các cột hợp nhất.

### 11.4. Bước 3 — thử regex FROM

~~~sql
SELECT *
FROM /^(cpu|mem)$/
WHERE time >= now() - 30m
~~~

So sánh với danh sách measurement tường minh. Regex giúp chọn theo quy tắc tên; nó không tạo join.

### 11.5. Bước 4 — xác nhận giới hạn ghép

Đặt câu hỏi: có thể tính trực tiếp usage_user / used_percent từ hai measurement bằng InfluxQL không? Không. FROM cpu, mem không cung cấp alias/ON và không ghép các hàng.

Nếu lab chạy trên OSS 2.x, thực hiện join bằng Flux với khóa _time và host. Nếu chạy trên 3 Core, thực hiện SQL JOIN. So sánh số hàng và các trường null/không khớp khi timestamp không đồng nhất.

### 11.6. Tiêu chí hoàn thành

- Viết được query comma-FROM và regex-FROM.
- Giải thích kết quả nhiều nguồn khác nhau giữa TSM 1.x/2.x và Core.
- Chứng minh được timestamp/tag trùng không tự tạo JOIN.
- Chọn đúng Flux (OSS 2.x), SQL JOIN (3 Core) hoặc xử lý ngoài cho nhu cầu ghép.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Chỉ thấy một measurement | Measurement còn lại không có điểm trong time range hoặc regex không khớp | Query riêng từng measurement, xác minh tên và time range |
| Kết quả thành nhiều nhóm riêng | Hành vi result groups của TSM | Xử lý từng group trong client; không mong chờ join |
| Một measurement có cột trống | Measurement đó không có field tương ứng | Đọc schema riêng và kiểm tra field keys |
| WHERE host lọc thiếu dữ liệu | Một nguồn dùng tag khác hoặc không có tag host | Chuẩn hóa tag hoặc query riêng |
| GROUP BY time không tạo một hàng có cả hai field | GROUP BY không phải JOIN | Dùng Flux/SQL JOIN hoặc ghi dữ liệu đã hợp nhất |
| Query regex chậm | Regex match quá nhiều measurement | Dùng danh sách tên tường minh và time predicate |
| Query Core trả bảng hợp nhất nhưng không có row ghép | Multi-measurement SELECT không có điều kiện ON | Viết SQL JOIN |
| Flux join không có kết quả | Timestamp/tag key không khớp chính xác hoặc schema khác | Kiểm tra keys, window và align streams |
| SQL JOIN tạo quá nhiều hàng | Khóa join không duy nhất ở một/both sides | Aggregate/deduplicate theo khóa trước khi join |
| InfluxQL query bị từ chối trong Core | Dùng tính năng InfluxQL chưa hỗ trợ | Đối chiếu feature support; chuyển sang SQL nếu phù hợp |

## 13. Checklist trước khi viết query nhiều measurement

- [ ] Xác định InfluxDB 1.x, OSS 2.x hay 3 Core.
- [ ] Kiểm tra các measurement cùng database/DBRP context.
- [ ] Dùng tên measurement tường minh khi danh sách nhỏ; regex khi có quy tắc tên rõ.
- [ ] Thêm time predicate để giới hạn dữ liệu.
- [ ] Chọn field cần thiết thay vì SELECT * nếu payload lớn.
- [ ] Kiểm tra tag keys và field keys có giống nhau giữa các measurement không.
- [ ] Không giả định tag/time trùng nhau sẽ tự JOIN.
- [ ] Không viết cross-measurement arithmetic bằng InfluxQL.
- [ ] Hiểu cách client biểu diễn result groups/result table theo phiên bản.
- [ ] Dùng Flux join cho OSS 2.x nếu cần ghép stream.
- [ ] Dùng SQL JOIN cho InfluxDB 3 Core nếu cần ghép bảng.
- [ ] Kiểm tra tính duy nhất của join keys và xử lý timestamp không đồng bộ.

## 14. Tài liệu tham khảo chính thức

- [InfluxDB 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): cú pháp FROM nhiều measurement, ví dụ result groups và regex.
- [InfluxDB 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/): giới hạn cross-measurement math/grouping và JOIN.
- [InfluxDB OSS 2.x — SELECT statement](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/select/): FROM nhiều measurement và ví dụ kết quả.
- [InfluxDB OSS 2.x — FAQ](https://docs.influxdata.com/influxdb/v2/reference/faq/): giới hạn khi cần truy vấn/kết hợp nhiều measurement bằng InfluxQL.
- [InfluxDB OSS 2.x — Flux vs InfluxQL](https://docs.influxdata.com/influxdb/v2/reference/flux/flux-vs-influxql/): các tác vụ Flux hỗ trợ như joins và math across measurements.
- [InfluxDB 3 Core — InfluxQL SELECT statement](https://docs.influxdata.com/influxdb3/core/reference/influxql/select/): FROM nhiều measurement/subquery và ví dụ Core.
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL và InfluxQL, giới hạn ngôn ngữ và lựa chọn query.
- [InfluxDB 3 Core — SQL JOIN clause](https://docs.influxdata.com/influxdb3/core/reference/sql/join/): INNER/LEFT/RIGHT/FULL JOIN và điều kiện ON.
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): khả năng SQL, gồm JOIN nhiều bảng.

**Kết quả cần nhớ:** FROM m1, m2 giúp một câu InfluxQL đọc dữ liệu từ nhiều measurement; regex giúp chọn measurement theo tên. Hai khả năng này không tạo phép ghép bản ghi. Muốn căn chỉnh theo thời gian/tag, tính toán giữa các nguồn hoặc tạo một hàng chứa field của nhiều measurement, hãy dùng công cụ có JOIN (Flux trên OSS 2.x, SQL trên InfluxDB 3 Core) hoặc chuẩn bị dữ liệu hợp nhất ở tầng producer/pipeline.
