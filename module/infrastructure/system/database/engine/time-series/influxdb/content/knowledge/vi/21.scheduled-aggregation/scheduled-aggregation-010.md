# So sánh xử lý lúc ghi, xử lý định kỳ và tính trực tiếp lúc truy vấn

> **Chương:** Tổng hợp định kỳ. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học so sánh ba thời điểm tạo aggregate: ngay trên đường thu thập/ghi, theo lịch định kỳ và khi người dùng gửi query. Trọng tâm là chọn đúng cơ chế theo độ trễ, độ chính xác, khả năng nhận dữ liệu đến muộn, chi phí lưu trữ và mức linh hoạt; đồng thời phân biệt các cơ chế có tên khác nhau giữa InfluxDB 1.x, 2.x và 3.x.

## 1. Mục tiêu và phạm vi

Một hệ thống giám sát có thể thu thập CPU mỗi 10 giây, nhưng dashboard chỉ cần trung bình 5 phút; báo cáo vận hành cần tổng hợp theo ngày; kỹ sư phân tích sự cố đôi khi cần xem lại từng điểm thô trong 30 ngày trước. Không có một kiểu tổng hợp duy nhất phù hợp cho cả ba nhu cầu.

Sau bài này, người học có thể:

1. Phân biệt xử lý tại pipeline ghi, xử lý theo lịch và tổng hợp trực tiếp khi truy vấn.
2. Chọn processor hay aggregator của Telegraf khi xử lý trước khi ghi vào InfluxDB.
3. Giải thích Continuous Query (CQ) của InfluxDB 1.x, Flux Task của InfluxDB 2.x và Processing Engine trigger của InfluxDB 3.
4. Viết ví dụ tổng hợp cùng một tập dữ liệu bằng các cơ chế tương ứng.
5. Đánh giá tác động của độ trễ, dữ liệu đến muộn, backfill, chi phí lưu trữ và tải query.
6. Thiết kế rollup có thể chạy lặp an toàn, tránh ghi trùng hoặc bỏ sót cửa sổ.
7. Phân biệt aggregate có thể gộp tiếp như sum/count với aggregate không thể gộp chính xác bằng cách lấy trung bình đơn giản như mean/percentile.
8. Giữ dữ liệu thô và dữ liệu tổng hợp theo chính sách retention phù hợp.

**Phạm vi:** bài tập trung vào chiến lược tổng hợp dữ liệu chuỗi thời gian, không thay thế hướng dẫn chuyên sâu về schema, retention, alerting hay thiết kế dashboard. Các ví dụ dùng CPU metric và các cửa sổ thời gian ngắn để minh họa. Tên API, cú pháp và khả năng triển khai cần được xác nhận theo phiên bản đang chạy.

## 2. Ba thời điểm tạo aggregate

### 2.1. Xử lý lúc ghi (write-time)

Aggregate được tạo khi dữ liệu đi qua pipeline thu thập hoặc ngay sau khi InfluxDB nhận batch ghi.

Hai cách thường gặp:

- **Tại collector:** Telegraf processor biến đổi từng metric ngay khi nhận; Telegraf aggregator gom nhiều metric theo một cửa sổ period rồi phát metric tổng hợp ra output.
- **Tại InfluxDB 3:** Processing Engine có write trigger đọc batch mới được flush vào WAL và gọi process_writes(), sau đó plugin có thể tính toán hoặc ghi metric dẫn xuất.

Ưu điểm là kết quả có sớm và có thể giảm lượng dữ liệu phải lưu. Nhược điểm là quyết định tổng hợp nằm trên đường ingest; nếu bỏ metric gốc thì không thể khôi phục chi tiết đã loại bỏ từ chính rollup.

Lưu ý: write trigger InfluxDB 3 không phải hàm đồng bộ chạy bên trong giao dịch ghi của client. Trigger chạy khi batch được flush vào WAL (mặc định khoảng một giây), vì vậy nó là xử lý sau ghi với độ trễ thấp, không phải cam kết hoàn thành trước khi write API trả về.

### 2.2. Xử lý định kỳ (scheduled aggregation)

Một query hoặc plugin chạy theo chu kỳ hoặc cron, đọc một khoảng dữ liệu đã xác định, tính aggregate và ghi kết quả sang measurement/table/bucket đích.

Ví dụ:

- Mỗi 5 phút tính min/max/mean CPU của 5 phút vừa qua.
- Mỗi giờ tính tổng request và tỷ lệ lỗi theo service.
- Mỗi ngày tạo báo cáo năng lượng hoặc tổng số sự kiện.

Ưu điểm là gom được nhiều dữ liệu, có thể chờ một khoảng để nhận dữ liệu trễ và ghi kết quả vào kho rollup dùng lại. Nhược điểm là kết quả không có ngay khi điểm thô vừa đến; cần quản lý lịch, cửa sổ, retry, backfill và ghi lại kết quả khi cửa sổ cũ thay đổi.

### 2.3. Tính trực tiếp lúc truy vấn (query-time aggregation)

Không lưu trước aggregate. Query đọc dữ liệu nguồn trong time range, nhóm theo tag và cửa sổ thời gian rồi tính mean, sum, min, max, percentile hoặc hàm khác khi có yêu cầu.

Ưu điểm:

- Luôn tính từ dữ liệu nguồn hiện có.
- Dễ thay đổi khoảng thời gian, filter, grouping và hàm thống kê.
- Không cần duy trì bảng rollup hay lịch chạy.

Nhược điểm:

- Mỗi query phải thực hiện lại công việc tổng hợp.
- Query lịch sử rộng hoặc nhiều người dùng đồng thời có thể tốn CPU, RAM và I/O.
- Không tạo sẵn dataset nhỏ gọn để báo cáo hoặc trao đổi với hệ thống khác.

### 2.4. Sơ đồ luồng tổng quát

~~~mermaid
flowchart TD
    A[Metric thô từ cảm biến / Telegraf] --> B{Chọn thời điểm tổng hợp}
    B --> C[Write-time: processor / aggregator / write trigger]
    B --> D[Scheduled: CQ / Flux Task / scheduled plugin]
    B --> E[Query-time: GROUP BY / aggregateWindow / DATE_BIN]
    C --> F[(Kho dữ liệu)]
    D --> G[(Kho rollup)]
    E --> H[Kết quả truy vấn]
    F --> H
    G --> H
    F --> E
~~~

Ba lựa chọn không loại trừ nhau. Một hệ thống có thể tổng hợp sớm để giảm ingest, tổng hợp định kỳ để tạo rollup dài hạn và vẫn query dữ liệu thô cho điều tra.

## 3. Cùng một bài toán để so sánh

Giả sử Telegraf thu thập cpu_usage mỗi 10 giây, có tag host và field usage_user. Nhu cầu:

- Dashboard realtime: hiển thị giá trị mới nhất và trung bình ngắn hạn.
- Dashboard vận hành: hiển thị mean/min/max theo cửa sổ 5 phút.
- Báo cáo: lưu rollup theo giờ trong một năm.
- Điều tra: có thể xem lại dữ liệu 10 giây trong 7 ngày.

Một thiết kế có thể giữ dữ liệu ở hai độ phân giải:

| Dataset | Độ phân giải | Mục đích | Retention minh họa |
| --- | --- | --- | --- |
| cpu_raw | 10 giây | Điều tra chi tiết, đối chiếu sự cố | 7 ngày |
| cpu_5m | 5 phút | Dashboard và phân tích ngắn hạn | 90 ngày |
| cpu_1h | 1 giờ | Báo cáo dài hạn | 1 năm |

Các thời hạn trên chỉ là ví dụ. Chọn theo yêu cầu audit, khả năng phục hồi, chi phí lưu trữ và nhu cầu backfill.

Nếu chỉ lưu mean của từng cửa sổ 5 phút rồi lấy trung bình các giá trị mean đó để tạo rollup giờ, kết quả có thể sai khi số mẫu trong từng cửa sổ không bằng nhau. Nên lưu thêm sum và count để tính mean giờ bằng:

\[
\operatorname{mean}_{1h} =
\frac{\sum \operatorname{sum}_{5m}}
{\sum \operatorname{count}_{5m}}
\]

min của giờ là min của các min 5 phút; max của giờ là max của các max 5 phút. Percentile không thể gộp chính xác chỉ từ các percentile đã tính riêng, trừ khi lưu histogram/sketch phù hợp hoặc tính lại từ dữ liệu nguồn.

## 4. Xử lý tại collector: processor và aggregator của Telegraf

### 4.1. Processor và aggregator giải quyết hai việc khác nhau

Telegraf đặt processor và aggregator giữa input plugins và output plugins:

- **Processor** xử lý từng metric ngay khi đi qua pipeline, ví dụ đổi tên measurement/field, chuẩn hóa đơn vị, thêm tag, lọc hoặc tính một giá trị chỉ phụ thuộc metric hiện tại.
- **Aggregator** gom nhiều metric trong một cửa sổ period, sau đó phát metric mới như count, min, max, mean, quantile hoặc histogram.

Aggregator nhóm theo tổ hợp measurement, field và tag set mà plugin nhận. Nếu muốn gộp các series khác tag, cần cấu hình lựa chọn tag phù hợp; không vô tình gộp các host khác nhau thành một kết quả.

### 4.2. Các tham số cửa sổ quan trọng

| Tùy chọn | Ý nghĩa | Cần chú ý |
| --- | --- | --- |
| period | Độ dài cửa sổ aggregate | Metric có timestamp ngoài cửa sổ hiện tại bị bỏ qua |
| delay | Chờ trước khi flush cửa sổ | Cho input plugins thời gian phát metric cùng chu kỳ |
| grace | Thời gian chấp nhận metric đến muộn | Chỉ có ích khi metric trễ vẫn được đưa vào cửa sổ còn mở |
| drop_original | Có bỏ metric gốc sau khi aggregate không | Mặc định false, nên output nhận cả dữ liệu gốc và aggregate |
| taginclude | Giới hạn tag dùng để phân nhóm | Có thể giảm số nhóm và thay đổi ý nghĩa aggregate |

Telegraf aggregator mặc định có period = "30s", delay = "100ms", grace = "0s" và drop_original = false. Kiểm tra cấu hình của plugin và release đang dùng trước khi dựa vào mặc định.

### 4.3. Ví dụ: tính min, max và mean CPU mỗi 5 phút

~~~toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  totalcpu = true

[[aggregators.basicstats]]
  period = "5m"
  delay = "10s"
  grace = "30s"
  drop_original = false
  stats = ["min", "max", "mean"]
  namepass = ["cpu"]

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUX_TOKEN"
  database = "metrics"
~~~

Trong ví dụ, Telegraf vẫn gửi metric CPU gốc vì drop_original = false, đồng thời gửi các field thống kê theo cửa sổ. Nếu đặt drop_original = true, chỉ aggregate được gửi tới output này; dữ liệu 10 giây sẽ không có ở output đó.

### 4.4. Giữ raw và aggregate ở hai nơi

Nếu muốn raw và rollup có retention khác nhau, có thể giữ drop_original = false rồi dùng metric filters ở các output:

- Output raw nhận metric gốc.
- Output rollup chỉ nhận metric do aggregator phát.

Đặt name_override hoặc tag phân biệt cho aggregate để filter không nhầm dữ liệu. Nhớ rằng aggregate đi qua processor thêm một lượt; processor tùy biến không idempotent có thể biến đổi aggregate lần nữa. Telegraf cho phép lọc để aggregate bỏ qua processor không phù hợp.

### 4.5. Giới hạn của tổng hợp tại Telegraf

- Aggregator chỉ nhận metric có timestamp thuộc period hiện tại; dữ liệu quá cũ không tự động quay lại sửa cửa sổ đã flush.
- Nếu agent dừng hoặc mất kết nối, kết quả có thể thiếu cửa sổ; cần quan sát buffer, log và trạng thái agent.
- drop_original = true là quyết định giảm dữ liệu có mất mát; chỉ dùng khi đã xác định không cần raw cho điều tra hoặc backfill.
- Telegraf chạy ở nhiều host có thể tạo aggregate riêng theo từng agent. Nếu muốn aggregate toàn cụm, cần gộp các rollup theo tag và trọng số đúng ở tầng sau.

## 5. InfluxDB 1.x: Continuous Queries (CQ)

### 5.1. CQ là gì?

Continuous Query là câu lệnh InfluxQL được InfluxDB tự chạy định kỳ trên dữ liệu realtime và ghi kết quả vào measurement đích. Basic CQ cần có:

- Hàm aggregate hoặc selector trong SELECT.
- Mệnh đề INTO để ghi kết quả.
- GROUP BY time(interval) để xác định cửa sổ.

Ví dụ:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m" ON "metrics"
BEGIN
  SELECT
    mean("usage_user") AS "mean_usage_user",
    min("usage_user") AS "min_usage_user",
    max("usage_user") AS "max_usage_user"
  INTO "cpu_5m"
  FROM "cpu_raw"
  GROUP BY time(5m), "host"
END
~~~

CQ chạy cùng nhịp với interval trong GROUP BY time(). Với time(5m), nó chạy mỗi 5 phút và xử lý khoảng dữ liệu vừa kết thúc. InfluxDB tự xác định time range cho basic CQ; time filter do người dùng thêm trong WHERE của CQ basic sẽ bị bỏ qua.

### 5.2. Downsample sang retention policy khác

Trong InfluxDB 1.x, có thể ghi rollup sang retention policy dài hạn:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_1h" ON "metrics"
BEGIN
  SELECT
    sum("usage_user_sum") / sum("usage_user_count") AS "usage_user_mean"
  INTO "metrics"."one_year"."cpu_hourly"
  FROM "cpu_5m"
  GROUP BY time(1h), "host"
END
~~~

Ví dụ này giả định measurement cpu_5m lưu usage_user_sum và usage_user_count cho từng cửa sổ. Nếu chỉ lưu usage_user_mean, không nên lấy trung bình các mean 5 phút khi số mẫu từng cửa sổ có thể khác nhau.

### 5.3. RESAMPLE EVERY/FOR để nhận dữ liệu đến muộn

Basic CQ tính cửa sổ realtime vừa kết thúc. Nếu dữ liệu thường đến trễ, advanced syntax cho phép:

- EVERY: tần suất CQ chạy.
- FOR: độ dài khoảng dữ liệu CQ đọc lại mỗi lần chạy.

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m_late" ON "metrics"
RESAMPLE EVERY 5m FOR 15m
BEGIN
  SELECT mean("usage_user")
  INTO "cpu_5m"
  FROM "cpu_raw"
  GROUP BY time(5m), "host"
END
~~~

Với FOR 15m, mỗi lần chạy có thể tính lại các cửa sổ trong khoảng 15 phút gần nhất. InfluxDB ghi lại point có cùng measurement/tag/timestamp theo quy tắc ghi đè field, nên kết quả của cửa sổ cũ có thể được cập nhật khi có dữ liệu mới. FOR quá dài làm tăng lượng dữ liệu phải đọc; chọn theo độ trễ tối đa thực tế.

### 5.4. Backfill và giới hạn

CQs tập trung vào dữ liệu realtime. Muốn tạo rollup cho lịch sử cũ hơn, chạy truy vấn SELECT ... INTO ... GROUP BY time() có time range cụ thể để backfill.

Các điểm cần nhớ:

- Basic CQ không ghi kết quả cho cửa sổ không có dữ liệu; fill() không hoạt động trong basic syntax.
- Advanced CQ với FOR có thể dùng fill() khi có ít nhất một điểm trong phạm vi FOR; nếu hoàn toàn không có dữ liệu thì vẫn không ghi point.
- Mặc định INTO query có thể chuyển tag nguồn thành field ở đích; dùng GROUP BY * khi cần giữ tag.
- Dùng tên destination measurement và retention policy rõ ràng để tránh ghi nhầm vào policy mặc định.

## 6. InfluxDB 2.x: Flux Tasks

### 6.1. Task là script Flux chạy theo lịch

InfluxDB OSS 2.x dùng Tasks để tự động chạy Flux script. Task có:

- Nguồn: bucket và time range.
- Xử lý: filter, aggregate, join hoặc phép tính khác trong Flux.
- Đích: thường là bucket khác qua to().
- Lịch: every hoặc cron; hai tùy chọn loại trừ nhau.

### 6.2. Ví dụ downsample mỗi giờ, mỗi cửa sổ 5 phút

~~~flux
option task = {
    name: "cpu_5m_rollup",
    every: 1h,
    offset: 5m,
}

from(bucket: "metrics_raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
    |> to(bucket: "metrics_rollup")
~~~

Task chạy theo lịch một giờ; offset 5m trì hoãn lần chạy 5 phút để chờ dữ liệu đến trễ, trong khi time range vẫn được tính theo thời điểm chạy đã lên lịch. Script đọc một giờ dữ liệu, gom thành các cửa sổ 5 phút và ghi vào bucket đích.

Nếu task chỉ cần chạy mỗi 5 phút, đặt every: 5m; nếu cần lịch cố định như 06:00 mỗi ngày, dùng cron. Task có thể bị trễ do run queue; thời gian thực tế bắt đầu có thể muộn hơn lịch nhưng time range vẫn neo theo lịch.

### 6.3. Tránh ghi lại cửa sổ sai

range(start: -task.every) là mẫu đơn giản khi mỗi lần chạy xử lý đúng khoảng kể từ lần chạy theo lịch trước. Khi task có offset, retry, lịch cron hoặc thời gian chạy kéo dài, hãy xác định rõ:

- Khoảng bắt đầu và kết thúc theo thời gian lịch hay thời gian hiện tại.
- Cửa sổ có chồng lấn để nhận dữ liệu trễ hay không.
- Ghi lại cùng timestamp đích có ghi đè đúng điểm cũ không.
- Task chạy lại sau lỗi có tạo duplicate hoặc đếm lặp không.

Có thể dùng một khoảng overlap có chủ đích, sau đó ghi kết quả với timestamp bucket cố định để lần chạy lại cập nhật cùng point. Không dùng now() tùy tiện làm timestamp rollup vì mỗi lần retry có thể tạo point mới.

### 6.4. Theo dõi task run

Mỗi lần chạy có run record và log, gồm thời gian dự kiến, thời gian thực tế bắt đầu, trạng thái và thông báo lỗi. Dùng UI, influx task run list hoặc API /api/v2/tasks/{taskID}/runs để kiểm tra. Khi hệ thống bận, task có thể xếp hàng; InfluxDB không cam kết bắt đầu chính xác tại thời điểm schedule.

## 7. InfluxDB 3.x: Processing Engine triggers

### 7.1. Processing Engine hỗ trợ cả write trigger và scheduled trigger

InfluxDB 3 Core và Enterprise hiện có Processing Engine chạy plugin Python theo trigger:

| Loại trigger | Cú pháp | Hàm plugin | Mục đích |
| --- | --- | --- | --- |
| Write/WAL | table:TABLE hoặc all_tables | process_writes() | Biến đổi batch mới, enrichment, metric dẫn xuất |
| Scheduled | every:DURATION hoặc cron:EXPRESSION | process_scheduled_call() | Tổng hợp theo cửa sổ, báo cáo, kiểm tra sức khỏe |
| HTTP request | request:PATH | process_request() | Chạy theo yêu cầu hoặc backfill có kiểm soát |

Processing Engine cần plugin directory được cấu hình. Với bản cài đặt thủ công từ binary/source, thường phải bật bằng --plugin-dir; Docker và DEB/RPM có thể đã cấu hình sẵn.

### 7.2. Write trigger là xử lý sau WAL flush

Ví dụ trigger cho bảng nguồn:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path cpu_write_processor.py \
  --trigger-spec "table:cpu_raw" \
  cpu_write_processor
~~~

Plugin nhận batch qua hàm:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        table_name = table_batch["table_name"]
        rows = table_batch["rows"]
        # Validate or transform the rows in this WAL batch.
        # Write derived points to a separate destination table.
~~~

Write trigger chạy khi InfluxDB flush dữ liệu của bảng được chọn vào WAL; mặc định WAL flush khoảng mỗi giây. Nó nhận các hàng vừa được ghi, gom theo table. Vì vậy:

- Batch có thể chứa nhiều thời điểm đo và kích thước batch thay đổi theo tải.
- Một lần WAL flush không phải một cửa sổ 1 giây chính xác theo event time.
- Nếu cần aggregate 5 phút, plugin phải tự xác định time bucket hoặc dùng scheduled query đọc lại cửa sổ; không lấy trung bình batch rồi gắn nhãn đó là mean của 5 phút.
- Trigger không nằm trong giao dịch đồng bộ của write API; lỗi plugin không có nghĩa point nguồn chưa được ghi vào WAL.

### 7.3. Scheduled trigger trong InfluxDB 3

Trigger chạy mỗi 5 phút:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path cpu_rollup.py \
  --trigger-spec "every:5m" \
  cpu_rollup_5m
~~~

Trigger dùng cron 6 trường (giây, phút, giờ, ngày trong tháng, tháng, ngày trong tuần), ví dụ chạy 06:00 các ngày trong tuần:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path daily_report.py \
  --trigger-spec "cron:0 0 6 * * 1-5" \
  daily_cpu_report
~~~

Hàm entry point:

~~~python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    # Query a bounded source time range.
    # Aggregate by fixed time buckets and tag groups.
    # Write rollup rows with deterministic bucket timestamps.
    pass
~~~

call_time là thời điểm lịch được truyền vào plugin dưới dạng datetime không có timezone, theo timezone cục bộ của server và được cắt tới giây. Khi tạo mốc UTC hoặc dựng SQL time range, phải chuyển đổi timezone rõ ràng; không mặc định coi datetime này là UTC.

### 7.4. Plugin Downsampler có sẵn

InfluxData cung cấp Downsampler plugin chính thức cho InfluxDB 3 Core/Enterprise khi Processing Engine được bật. Plugin hỗ trợ scheduled batch processing và on-demand HTTP processing, với các phép avg, sum, min, max, median, count, stddev và một số phép khác.

Ví dụ tạo scheduled rollup:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path "gh:influxdata/downsampler/downsampler.py" \
  --trigger-spec "every:1h" \
  --trigger-arguments "source_measurement=cpu_raw,target_measurement=cpu_hourly,interval=1h,window=6h,calculations=avg" \
  cpu_hourly_downsampler
~~~

Downsampler cho phép chọn nguồn, đích, khoảng rollup và cửa sổ dữ liệu mỗi lần chạy. Mỗi bản ghi rollup có thể kèm record_count, time_from và time_to để biết số điểm và phạm vi timestamp nguồn đã được gộp.

### 7.5. Vận hành trigger và tính lặp an toàn

- Mặc định trigger chạy đồng bộ theo từng instance; có thể bật asynchronous để cho phép nhiều invocation chạy đồng thời. Chỉ bật khi logic xử lý độc lập giữa các batch/cửa sổ.
- error_behavior có thể là log, retry hoặc disable; retry có giới hạn và không phải bảo đảm exactly-once.
- Một invocation có thể được chạy lại sau restart hoặc retry. Ghi rollup với cùng measurement, tag set và timestamp bucket để lần chạy lại cập nhật cùng điểm; tránh cộng dồn vào một counter đích mà không có khóa chống trùng.
- Dùng trigger table:cpu_raw thay vì all_tables nếu chỉ xử lý một nguồn. Ghi sang bảng đích khác hoặc loại trừ bảng đích để tránh plugin tự kích hoạt vòng lặp.
- Trong cluster Enterprise, process node riêng giúp tách CPU/RAM plugin khỏi ingest/query node. Từ Enterprise 3.12, process node có thể theo WAL của nhiều ingest node; node mới bắt đầu đọc từ vị trí hiện tại và không tự xử lý lại WAL cũ.

## 8. Tính trực tiếp lúc truy vấn

### 8.1. InfluxDB 1.x: InfluxQL GROUP BY time()

~~~sql
SELECT
  mean("usage_user") AS "mean_usage_user",
  min("usage_user") AS "min_usage_user",
  max("usage_user") AS "max_usage_user"
FROM "cpu_raw"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T09:00:00Z'
GROUP BY time(5m), "host";
~~~

Mỗi lần chạy query sẽ đọc và tính lại các cửa sổ 5 phút trong một giờ. Kết quả chỉ được trả về cho client; không tạo measurement rollup nếu không có INTO.

### 8.2. InfluxDB 2.x: Flux aggregateWindow()

~~~flux
from(bucket: "metrics_raw")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
~~~

Flux tính các cửa sổ 5 phút trong lần query hiện tại. Không có to() thì kết quả không được ghi sang bucket khác. aggregateWindow() phù hợp với query dashboard và phân tích tương tác; nếu lặp lại liên tục trên lịch sử lớn, cân nhắc Task hoặc rollup đã lưu.

### 8.3. InfluxDB 3.x: SQL DATE_BIN và aggregate

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS _time,
  host,
  AVG(usage_user) AS mean_usage_user,
  MIN(usage_user) AS min_usage_user,
  MAX(usage_user) AS max_usage_user
FROM cpu_raw
WHERE
  time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time < TIMESTAMP '2026-12-07T09:00:00Z'
GROUP BY _time, host
ORDER BY _time, host;
~~~

DATE_BIN gán mỗi row vào đầu cửa sổ 5 phút; AVG, MIN, MAX tính aggregate trong từng nhóm. Nếu alias là time, SQL có quy tắc riêng vì GROUP BY time có thể trỏ về cột nguồn; dùng alias khác như _time hoặc tham chiếu ordinal GROUP BY 1, host.

### 8.4. Khoảng trống và gap filling

Query tổng hợp thông thường chỉ trả những bucket có dữ liệu. Trong InfluxDB 3 SQL, DATE_BIN_GAPFILL có thể tạo row cho bucket trống; kết hợp interpolate() hoặc locf() để điền giá trị null theo mô hình đã chọn.

Ví dụ:

~~~sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '30 minutes', time) AS _time,
  room,
  INTERPOLATE(AVG(temp)) AS mean_temp
FROM home
WHERE
  time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time < TIMESTAMP '2026-12-07T10:00:00Z'
GROUP BY _time, room;
~~~

Gap filling chỉ tạo hàng đại diện cho bucket không có dữ liệu; interpolate/locf là giả định điền giá trị, không phải phép đo mới. Không thay null bằng 0 trừ khi 0 thật sự có ý nghĩa đo lường.

## 9. Bảng so sánh ba chiến lược

| Tiêu chí | Lúc ghi | Định kỳ | Lúc truy vấn |
| --- | --- | --- | --- |
| Thời điểm có kết quả | Khi collector xử lý hoặc sau WAL flush | Theo lịch | Khi client chạy query |
| Độ trễ | Thấp, tùy pipeline/flush | Từ một phần chu kỳ đến lâu hơn nếu queue/backlog | Không cần chờ lịch, nhưng query phải hoàn thành |
| Chi phí ingest | Có thêm CPU xử lý ở collector/processor | Thường tách khỏi write path | Ít hoặc không thêm chi phí tổng hợp lúc ghi |
| Chi phí query | Thấp nếu đọc rollup | Thấp nếu đọc rollup | Có thể cao vì tính lại trên dữ liệu nguồn |
| Dung lượng lưu | Có thể giảm nếu bỏ raw; có thể tăng nếu lưu cả hai | Tăng do lưu thêm rollup, đổi lại giữ được raw ngắn hạn | Không cần lưu kết quả |
| Dữ liệu đến muộn | Khó sửa cửa sổ đã phát, trừ khi có state/replay | Có thể overlap và tính lại cửa sổ | Tự thấy dữ liệu đã ghi khi query chạy |
| Backfill | Phải replay hoặc chạy pipeline riêng | Có thể chạy lịch sử theo batch | Chỉ đổi time range để query lại |
| Linh hoạt filter/group | Thấp hơn, thường định trước | Trung bình, theo logic task/CQ/plugin | Cao nhất, thay đổi theo query |
| Vận hành | Quản lý agent/pipeline và state | Quản lý schedule, retry, watermark và rollup | Quản lý query cost, concurrency và time range |
| Dùng phù hợp | Chuẩn hóa, lọc, thống kê gần realtime | Downsampling, báo cáo và dataset tái sử dụng | Dashboard tương tác, điều tra và phân tích ad hoc |

## 10. Tính đúng đắn của cửa sổ và dữ liệu đến muộn

### 10.1. Dùng cửa sổ nửa mở

Định nghĩa mỗi bucket theo khoảng [start, end), bao gồm start và loại end. Ví dụ cửa sổ 08:00–08:05 là:

~~~sql
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time < TIMESTAMP '2026-12-07T08:05:00Z'
~~~

Điểm đúng 08:05 thuộc bucket kế tiếp. Quy tắc nửa mở tránh một point ở biên bị tính hai lần khi chạy hai batch liền nhau.

### 10.2. Phân biệt event time và processing time

- **Event time:** timestamp đo lường/sự kiện thực sự xảy ra.
- **Ingestion time:** thời điểm server hoặc collector nhận dữ liệu.
- **Processing time:** thời điểm task/plugin thực hiện aggregate.

Rollup theo thời gian đo nên nhóm theo event time. Nếu dùng processing time, dữ liệu gửi bù sau mất mạng sẽ bị dồn vào bucket hiện tại thay vì bucket lịch sử mà nó thuộc về.

### 10.3. Dữ liệu đến muộn cần một watermark hoặc lookback

Giả sử thiết bị gửi dữ liệu chậm 3 phút. Nếu task chạy đúng đầu mỗi 5 phút và chỉ đọc bucket vừa kết thúc, một số điểm có thể đến sau khi bucket đã được tổng hợp.

Các lựa chọn:

1. Chờ một khoảng trước khi chạy: Telegraf delay, Flux Task offset, hoặc lịch chạy trễ hơn thời điểm kết thúc bucket.
2. Tính lại một vùng lookback: CQ dùng RESAMPLE FOR, scheduled plugin đọc lại một số bucket gần nhất.
3. Backfill riêng: chạy query có time range cố định cho các khoảng lịch sử bị ảnh hưởng.
4. Chấp nhận dữ liệu trễ bị bỏ qua: phù hợp khi dữ liệu đến đúng hạn được đảm bảo và chính sách nghiệp vụ cho phép.

Lookback càng dài càng tăng khả năng sửa được bucket cũ, nhưng cũng tăng I/O và số phép tính lặp. Chọn theo phân phối độ trễ quan sát được, không chọn một khoảng tùy ý.

### 10.4. Ghi lại cùng bucket để lần chạy sau cập nhật kết quả

Rollup nên dùng timestamp cố định là thời điểm bắt đầu bucket (hoặc một quy ước nhất quán khác), cùng measurement và tag set cho cùng một nhóm. Khi task tính lại bucket, ghi lại cùng identity để cập nhật kết quả cũ.

Không dùng timestamp hiện tại của lúc chạy task cho kết quả bucket lịch sử. Làm vậy sẽ tạo một point mới ở mỗi lần retry và khiến dashboard đếm lặp.

### 10.5. Idempotency và retry

Idempotent nghĩa là chạy cùng một lần xử lý nhiều lần vẫn tạo ra cùng trạng thái đích:

- Query lại cùng time range và ghi cùng bucket timestamp.
- Không cộng dồn giá trị vào một counter đích mà không có khóa chống trùng.
- Không gửi side effect ngoài database (email, webhook, thanh toán) trước khi có cơ chế deduplicate.
- Nếu ghi nhiều bucket, có thể ghi từng batch và lưu watermark/tiến độ để retry tiếp phần chưa hoàn thành.

Không giả định CQ, Flux Task hay Processing Engine đều cung cấp exactly-once cho logic nghiệp vụ. Thiết kế phép ghi đích và retry theo hướng lặp an toàn.

## 11. Chọn aggregate có thể gộp tiếp

### 11.1. Các thống kê dễ hợp nhất

| Rollup lưu mỗi bucket | Có thể gộp thành bucket lớn hơn? | Cách gộp |
| --- | --- | --- |
| sum | Có | Cộng các sum con |
| count | Có | Cộng các count con |
| min | Có | Lấy min của các min con |
| max | Có | Lấy max của các max con |
| mean | Không nếu chỉ lưu mean | Lưu sum và count, rồi chia tổng sum cho tổng count |
| variance/stddev | Không nếu chỉ lưu kết quả cuối | Lưu count, sum và sum of squares hoặc thống kê đủ để gộp |
| percentile/median | Không bằng percentile con | Lưu histogram/sketch có khả năng merge hoặc tính lại từ raw |
| first/last | Có nếu lưu cả value và timestamp | Chọn điểm có timestamp nhỏ nhất/lớn nhất |

### 11.2. Ví dụ vì sao mean-of-means sai

Hai bucket con có:

- Bucket A: 10 mẫu, mean = 20.
- Bucket B: 90 mẫu, mean = 40.

Trung bình của hai mean là 30, nhưng mean đúng của toàn bộ 100 mẫu là:

\[
\frac{20 \times 10 + 40 \times 90}{10+90}=38
\]

Vì vậy, rollup 5 phút nên lưu sum và count nếu cần tạo mean giờ/ngày chính xác.

### 11.3. Counter và gauge không dùng chung phép tổng hợp

- Gauge như nhiệt độ/CPU utilization thường dùng min, max, mean, percentile hoặc time-weighted mean tùy câu hỏi.
- Counter tích lũy như bytes/request total thường cần delta hoặc rate, phải xử lý reset/rollover trước khi tổng hợp.
- Event count thường dùng sum/count; không lấy mean của số event mỗi batch nếu mục tiêu là tổng event trong giờ.
- Trạng thái ON/OFF có thể cần tỷ lệ thời gian hoạt động, không phải trung bình các lần trạng thái được gửi.

### 11.4. Không thay dữ liệu thiếu bằng 0 một cách mặc định

Bucket không có point có thể biểu thị mất kết nối, không có event hoặc sensor không hoạt động. Giá trị 0 chỉ đúng khi nghiệp vụ định nghĩa không có mẫu đồng nghĩa với 0. Với các trường hợp khác, giữ null/không có row và báo coverage hoặc trạng thái thiếu dữ liệu.

## 12. Raw data, rollup và retention

### 12.1. Giữ dữ liệu gốc trong thời gian đủ dùng

Một chiến lược thường gặp:

1. Giữ raw có độ phân giải cao trong thời gian ngắn để điều tra gần đây.
2. Giữ rollup 1m/5m lâu hơn cho dashboard.
3. Giữ rollup 1h/1d dài hạn cho báo cáo xu hướng.

Rollup không thay thế backup. Nếu công thức aggregate sai hoặc tag grouping bị thiếu, rollup đã lưu có thể không tái tạo được nếu raw đã hết retention.

### 12.2. Chọn retention theo giá trị nghiệp vụ

Trước khi xóa raw, kiểm tra:

- Yêu cầu pháp lý/audit có cần dữ liệu chi tiết không.
- Có cần điều tra sự cố hiếm hoặc tính lại thuật toán không.
- Rollup có lưu đủ thông tin để tổng hợp tiếp không.
- Backfill có cần truy cập raw hay chỉ cần sửa một khoảng ngắn.
- Chi phí lưu trữ và truy vấn của từng độ phân giải.

InfluxDB 1.x thường kết hợp CQ với retention policy để downsample sang policy dài hạn. InfluxDB 2.x thường ghi Task output sang bucket riêng với retention khác. InfluxDB 3 có thể ghi vào table/database đích và áp dụng retention theo chính sách của deployment.

### 12.3. Đặt tên và mô tả rollup rõ ràng

Tên dataset nên thể hiện độ phân giải và phép tính, ví dụ cpu_5m_stats, http_1h_counts. Dùng field name rõ ràng như usage_user_mean, usage_user_min, request_count, error_count. Ghi metadata hoặc tài liệu hóa:

- Nguồn dữ liệu và bộ tag dùng để nhóm.
- Kích thước cửa sổ và origin/alignment.
- Hàm aggregate và đơn vị.
- Chính sách dữ liệu trễ/lookback.
- Phiên bản logic tính toán.

Điều này giúp người dùng query hiểu đúng ý nghĩa số liệu và tránh nhầm rollup với raw.

## 13. Chọn chiến lược theo nhu cầu

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Chuẩn hóa field, thêm tag, đổi đơn vị | Processor lúc ghi | Chỉ cần metric hiện tại |
| Giảm raw ngay tại edge trước khi gửi | Telegraf aggregator | Giảm lưu lượng và số point gửi đi |
| Tạo metric dẫn xuất gần thời điểm ghi trong InfluxDB 3 | WAL/write trigger | Nhận batch mới sau WAL flush |
| Downsample tự động trong InfluxDB 1.x | Continuous Query | CQ được thiết kế cho InfluxQL periodic aggregate |
| Downsample tự động trong InfluxDB 2.x | Flux Task | Script có lịch và có thể ghi bucket đích |
| Scheduled processing trong InfluxDB 3 | Processing Engine scheduled trigger hoặc Downsampler plugin | Chạy SQL/plugin theo every/cron |
| Dashboard tương tác, filter thay đổi liên tục | Query-time aggregation | Không cần duy trì nhiều rollup |
| Điều tra dữ liệu vừa đến muộn | Query-time hoặc scheduled lookback | Có thể tính lại từ raw trong time range |
| Báo cáo nhiều năm trên dataset lớn | Scheduled rollup + query trên rollup | Giảm số point phải đọc mỗi lần |

Không nhất thiết chọn một chiến lược cho toàn hệ thống. Dùng write-time cho chuẩn hóa và tính toán nhẹ, scheduled cho rollup có thể tái sử dụng, query-time cho câu hỏi ad hoc.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Mean theo giờ không khớp raw | Lấy trung bình các mean con không có trọng số | Lưu sum/count hoặc tính lại từ raw |
| Bucket cuối bị thiếu điểm | Task chạy quá sát giờ hoặc basic CQ đã đóng cửa sổ | Tăng delay/offset/lookback và tính lại bucket |
| Rollup tăng số point sau retry | Timestamp đích dùng thời gian chạy thay vì bucket time | Dùng timestamp cố định và ghi idempotent |
| Một host biến mất khỏi rollup | Tag không được giữ hoặc group key thiếu host | Kiểm tra GROUP BY/Flux group key và destination tags |
| CPU tổng hợp toàn cụm quá cao/thấp | Telegraf aggregator tính riêng từng agent hoặc grouping tag sai | Gộp rollup ở tầng sau theo host/cluster đúng mục tiêu |
| Không có row ở bucket trống | Aggregate mặc định không tạo empty window | Dùng gapfill có chủ đích hoặc giữ null |
| Task chạy trễ | Run queue hoặc script quá lâu | Kiểm tra run history, giảm phạm vi query, tránh chồng lịch |
| Scheduled plugin không chạy | Processing Engine chưa bật, sai trigger path hoặc plugin lỗi | Kiểm tra plugin-dir, trigger state và processing_engine_logs |
| Write trigger tạo vòng lặp | Trigger all_tables đọc cả bảng đích do plugin ghi | Dùng table-specific trigger hoặc loại trừ bảng đích |
| Backfill làm số liệu bị nhân đôi | Job cộng dồn vào rollup thay vì thay thế bucket | Xác định bucket key và chạy lại theo kiểu upsert/overwrite |
| Raw đã hết hạn nhưng rollup sai | Không có khả năng tái tạo từ nguồn | Giữ raw đủ lâu và kiểm tra rollup trước khi hết retention |

## 15. Lab: tính cùng một rollup bằng ba cách

### 15.1. Dữ liệu và mục tiêu

Giả sử có metric CPU mỗi 10 giây với tag host=api-01 và field usage_user. Mục tiêu là tạo mean/min/max theo cửa sổ 5 phút.

### 15.2. Cách A — Telegraf aggregator

1. Cấu hình input CPU mỗi 10 giây.
2. Thêm basicstats aggregator với period 5m và stats min/max/mean.
3. Để drop_original=false để nhận cả raw và aggregate.
4. Kiểm tra output có metric gốc và field thống kê theo cửa sổ.
5. Đổi drop_original=true trong môi trường lab và quan sát raw không còn được gửi qua output đó.

### 15.3. Cách B — Scheduled aggregation

Chọn theo phiên bản:

- InfluxDB 1.x: tạo CQ với GROUP BY time(5m), ghi INTO measurement rollup.
- InfluxDB 2.x: tạo Flux Task, dùng aggregateWindow(every:5m) và to() sang bucket đích.
- InfluxDB 3.x: tạo scheduled Processing Engine trigger hoặc dùng Downsampler plugin chính thức.

Chạy task hai lần trên cùng một khoảng dữ liệu và xác minh timestamp đích không tạo hai bucket khác nhau.

### 15.4. Cách C — Query-time

Chạy query InfluxQL, Flux hoặc SQL tương ứng với cùng time range. So sánh kết quả với rollup đã lưu; nếu khác nhau, kiểm tra tag grouping, time boundary, late data và hàm aggregate.

### 15.5. Tiêu chí hoàn thành

- Giải thích được output raw và aggregate của Telegraf.
- Tạo được một scheduled rollup trên phiên bản đang học.
- Chạy được query-time aggregate với cùng time range.
- Xác định được độ trễ và cách xử lý dữ liệu đến muộn.
- Chạy lại job mà không nhân đôi kết quả.
- Giải thích được vì sao mean-of-means có thể sai.

## 16. Checklist thiết kế và vận hành

- [ ] Đã xác định câu hỏi cần trả lời: realtime, báo cáo định kỳ hay phân tích tương tác.
- [ ] Đã chọn đúng thời điểm tổng hợp và đúng cơ chế theo phiên bản InfluxDB.
- [ ] Đã xác định event time, timezone, origin và quy tắc biên [start, end).
- [ ] Đã xác định cửa sổ và độ trễ dữ liệu tối đa có thể chấp nhận.
- [ ] Đã chọn delay/offset/lookback phù hợp.
- [ ] Đã xác định aggregate nào cần sum/count để gộp tiếp chính xác.
- [ ] Đã giữ đủ tag để phân nhóm và nhận diện series ở dữ liệu đích.
- [ ] Đã quyết định có giữ raw hay không; không bật drop_original=true khi chưa đánh giá mất mát.
- [ ] Đã dùng timestamp bucket cố định để retry idempotent.
- [ ] Đã có backfill procedure cho dữ liệu lịch sử hoặc cửa sổ bị lỗi.
- [ ] Đã theo dõi Telegraf agent, CQ/task runs hoặc Processing Engine logs.
- [ ] Đã kiểm tra raw và rollup trước khi dữ liệu thô hết retention.
- [ ] Đã kiểm tra chi phí query, số file/point đọc và concurrency.
- [ ] Đã ghi rõ ý nghĩa field, đơn vị, độ phân giải và nguồn rollup.

## 17. Câu hỏi tự kiểm tra

1. **Write-time aggregation là gì?** Tổng hợp trong collector/pipeline ghi hoặc xử lý batch mới sau khi ghi vào WAL.
2. **Processor và aggregator Telegraf khác nhau thế nào?** Processor xử lý từng metric; aggregator gom nhiều metric theo cửa sổ thời gian.
3. **drop_original=true có tác động gì?** Chỉ phát aggregate, bỏ metric gốc khỏi output tương ứng.
4. **InfluxDB 1.x dùng cơ chế scheduled nào?** InfluxQL Continuous Query.
5. **Basic CQ chạy khi nào?** Cùng interval với GROUP BY time() và xử lý khoảng realtime vừa kết thúc.
6. **RESAMPLE EVERY/FOR giúp gì?** Chạy lại thường xuyên hơn hoặc đọc lại khoảng thời gian dài hơn để nhận dữ liệu trễ.
7. **InfluxDB 2.x dùng cơ chế scheduled nào?** Flux Tasks với every hoặc cron, có thể dùng offset.
8. **offset của Flux Task làm gì?** Trì hoãn thời điểm thực thi nhưng giữ time range neo theo lịch.
9. **InfluxDB 3 có cơ chế write và scheduled nào?** Processing Engine write/WAL trigger và scheduled trigger.
10. **Write trigger InfluxDB 3 có chạy đồng bộ trước khi write API trả về không?** Không; nó chạy khi batch flush vào WAL, mặc định khoảng một giây.
11. **Query-time aggregation có lưu kết quả không?** Không, trừ khi query được kết hợp với cơ chế ghi kết quả như INTO/to hoặc plugin write.
12. **Vì sao mean-of-means có thể sai?** Các bucket con có số mẫu khác nhau; phải cân theo count.
13. **Tại sao cần timestamp bucket cố định?** Để retry ghi lại cùng point thay vì tạo point mới.
14. **Khi nào dùng gapfill?** Khi cần row cho khoảng không có dữ liệu; giá trị điền phải có ý nghĩa nghiệp vụ.
15. **Có nên bỏ raw ngay sau khi tạo rollup?** Chỉ khi đã xác định không còn nhu cầu điều tra, audit hoặc backfill từ dữ liệu chi tiết.

## 18. Tài liệu tham khảo chính thức

- [Telegraf — Transform data with aggregator and processor plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/aggregator_processor/): pipeline processor/aggregator, basicstats, quantile, histogram, drop_original và downsample trước khi ghi.
- [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/): period, delay, grace và drop_original.
- [InfluxDB 1 OSS — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/): basic/advanced CQ, RESAMPLE EVERY/FOR, backfill và downsampling.
- [InfluxDB 1 OSS — Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/): kết hợp CQ với retention policy.
- [InfluxDB OSS 2 — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/): Flux Task, range, aggregateWindow, offset và to().
- [InfluxDB OSS 2 — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/): every, cron và offset.
- [InfluxDB OSS 2 — Task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/): run queue, scheduledFor, startedAt và log.
- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/): write, scheduled và HTTP triggers; plugin examples.
- [InfluxDB 3 Core — Processing engine Python API](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/): process_writes, process_scheduled_call, TableBatch và LineBuilder.
- [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/): triển khai Processing Engine trên process node trong cluster.
- [InfluxDB 3 Core — Downsampler plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/): scheduled và on-demand downsampling.
- [InfluxDB 3 Core — SQL DATE_BIN and DATE_BIN_GAPFILL](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): chia bucket thời gian và lấp khoảng trống.

**Kết quả cần nhớ:** xử lý lúc ghi tối ưu độ trễ và giảm dữ liệu sớm; xử lý định kỳ tạo rollup có thể tái sử dụng và hỗ trợ lookback/backfill; query-time linh hoạt nhất nhưng tính lại trên dữ liệu nguồn. Chọn theo yêu cầu nghiệp vụ, giữ đúng event time và bucket boundary, lưu đủ thông tin để gộp aggregate, và thiết kế job chạy lặp an toàn trước khi rút ngắn retention của raw.
