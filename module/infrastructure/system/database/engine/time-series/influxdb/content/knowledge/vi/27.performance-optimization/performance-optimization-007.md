# Tối ưu schema, shard và compaction trong TSM

> **Chương:** Tối ưu hiệu năng. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học tập trung vào ba lớp ảnh hưởng trực tiếp đến hiệu năng lưu trữ của InfluxDB dùng TSM: thiết kế schema để kiểm soát series cardinality, chọn shard-group duration phù hợp với retention và kiểu truy vấn, và hiểu/điều chỉnh compaction để cân bằng write throughput, query latency, CPU, RAM và disk I/O.

## 1. Mục tiêu và phạm vi phiên bản

TSM (Time-Structured Merge Tree) là định dạng lưu trữ time-series của InfluxDB 1.x và InfluxDB OSS 2.x. Tối ưu TSM không chỉ là chỉnh một tham số compaction. Hiệu năng tổng thể phụ thuộc vào cách ứng dụng tạo series, cách InfluxDB chia dữ liệu theo thời gian, cách WAL/cache được flush và cách các TSM files được hợp nhất.

Sau bài này, người học có thể:

1. Giải thích write path WAL → cache → TSM và vai trò của compaction.
2. Phân biệt TSM data format với TSI/inmem index.
3. Thiết kế tag/field/measurement để truy vấn hiệu quả và hạn chế cardinality.
4. Ước lượng tác động của tag combinations tới RAM và số series.
5. Chọn shard-group duration theo retention, query window, throughput và backfill.
6. Hiểu snapshot compaction, level compaction L1–L4, index optimization và full compaction.
7. Đọc các tham số cache, WAL và compaction trong cấu hình InfluxDB 1.x.
8. Dùng InfluxQL và influx_inspect để quan sát cardinality, shard và disk usage.
9. Lập quy trình tuning có đo lường, thay đổi từng biến và kiểm tra sau thay đổi.

**Phạm vi:** phần cấu hình cụ thể dùng InfluxDB OSS 1.x (đặc biệt dòng 1.11.x) và TSM engine của InfluxDB OSS 2.x. InfluxDB 2.x gọi đơn vị chứa dữ liệu là bucket thay cho database/retention policy; khái niệm shard group vẫn tương tự. InfluxDB 3.x sử dụng kiến trúc lưu trữ khác, không áp dụng trực tiếp các tham số TSM trong bài này.

## 2. TSM là gì và vì sao cần tối ưu?

TSM tổ chức dữ liệu theo series key và timestamp, lưu thành các file đã sắp xếp và nén. Một series key được xác định bởi measurement, tag set và field key. Các giá trị field của một series được sắp theo thời gian để engine đọc đúng vùng dữ liệu cần thiết.

TSM có một số đặc điểm quan trọng:

- File TSM là dữ liệu đã nén, chỉ đọc sau khi được tạo; các lần ghi mới đi qua WAL và cache.
- Dữ liệu được tổ chức theo series/time, vì vậy query có filter thời gian và tag phù hợp có thể giới hạn số series và block cần đọc.
- Timestamps thường được delta-encode; float có thể dùng XOR encoding; integer, boolean và string có encoder riêng.
- Compaction hợp nhất các file nhỏ, sắp xếp lại dữ liệu, nén lại và loại bỏ phần dữ liệu đã bị tombstone đánh dấu xóa.
- Index giúp tìm measurement, tag và series; index có thể là in-memory hoặc TSI trên đĩa tùy phiên bản/cấu hình.

Tối ưu tốt thường đem lại nhiều lợi ích cùng lúc: ít RAM hơn, write ổn định hơn, ít file nhỏ hơn, query đọc ít series hơn, nén tốt hơn và thời gian phục hồi sau restart dễ dự đoán hơn.

## 3. Phân biệt TSM và TSI

Hai tên viết tắt này dễ bị nhầm:

| Thành phần | TSM | TSI |
| --- | --- | --- |
| Tên đầy đủ | Time-Structured Merge Tree | Time Series Index |
| Vai trò | Định dạng lưu trữ dữ liệu time-series | Cấu trúc index cho measurement/tag/series |
| Dữ liệu chính | Field values và timestamp đã nén trong TSM files | Series keys, series IDs và quan hệ measurement/tag |
| Tác động chính | Disk usage, compression, scan/read layout, compaction | RAM/index footprint và tốc độ tìm series theo tag |
| Có thay thế nhau không? | Không | Không |

InfluxDB 1.x có thể dùng index inmem hoặc TSI (`index-version = "tsi1"`). Cả hai lựa chọn index này vẫn dùng TSM làm data format. InfluxDB OSS 2.x cũng dùng TSM storage engine và tài liệu storage engine mô tả TSI để phục vụ truy vấn khi cardinality tăng.

TSI không làm cho một schema cardinality cao trở nên miễn phí. TSI chuyển phần lớn index từ heap sang đĩa/page cache và giảm giới hạn do RAM, nhưng số series lớn vẫn làm tăng index I/O, metadata, thời gian compaction và công việc query.

## 4. Write path: WAL, cache, TSM và compaction

### 4.1. Luồng ghi dữ liệu

~~~mermaid
flowchart TD
    A[HTTP write / line protocol] --> B[Parse and validate point]
    B --> C[Append to WAL]
    C --> D[fsync durability]
    D --> E[Update in-memory cache]
    E --> F[Point queryable]
    F --> G{Snapshot threshold or idle timeout?}
    G -->|Yes| H[Write cache snapshot to TSM]
    G -->|No| E
    H --> I[Install immutable TSM file]
    I --> J[Level compaction L1-L4]
    J --> K[Index optimization / full compaction]
    K --> L[Read-optimized TSM files]
~~~

Khi nhận write, InfluxDB ghi dữ liệu vào WAL để bảo đảm khả năng phục hồi, sau đó cập nhật cache trong bộ nhớ. Query có thể đọc dữ liệu từ cache và TSM files. Khi cache đạt ngưỡng snapshot hoặc shard không nhận write trong một khoảng thời gian, engine flush cache thành TSM file và có thể loại bỏ các WAL segment đã được lưu an toàn.

### 4.2. Vai trò của từng thành phần

| Thành phần | Tối ưu cho | Chi phí/điểm cần theo dõi |
| --- | --- | --- |
| WAL | Ghi tuần tự, durability | Disk latency, fsync, dung lượng WAL và tốc độ replay |
| Cache | Hấp thụ write mới và phục vụ query mới | RAM, số series đang hoạt động, snapshot frequency |
| TSM files | Đọc theo series/time và lưu trữ nén | Số file, kích thước file, index lặp và disk read |
| Compactor | Hợp nhất và tối ưu file | CPU, RAM, disk write/read, backlog |
| Index | Tìm series theo measurement/tag | Heap hoặc page cache, cardinality, index file count |

### 4.3. Vì sao compaction cần thiết?

Nếu chỉ ghi snapshot thành file mới mà không hợp nhất, một shard có thể tích lũy nhiều TSM files nhỏ. Query phải mở và kết hợp metadata từ nhiều file; các series/index có thể bị lặp giữa file; dữ liệu chưa được sắp xếp tối ưu cho nén và scan.

Compaction gom các file theo level, sắp xếp các block theo series/time, áp dụng encoder hiệu quả hơn và dọn các block đã bị tombstone đánh dấu xóa. Compaction vì thế là công việc nền cần thiết để biến write-optimized data thành read-optimized data.

## 5. Thiết kế schema để kiểm soát cardinality

### 5.1. Series cardinality là gì?

Trong InfluxDB 1.x, series cardinality là số tổ hợp duy nhất của database, measurement, tag set và field key. Có thể ước lượng sơ bộ bằng cách cộng theo measurement: số tag-set duy nhất nhân với số field key trong measurement đó.

Nếu một measurement có tag host với 100 giá trị và tag region với 5 giá trị, giới hạn trên đơn giản là 500 tag combinations. Nếu có thêm tag request_id với hàng triệu giá trị, số series có thể tăng rất nhanh.

Phép nhân số giá trị từng tag chỉ là ước lượng trên; các tag có quan hệ phụ thuộc hoặc không xuất hiện ở mọi tổ hợp có thể làm cardinality thực tế thấp hơn. Dù vậy, đây là cách tốt để phát hiện thiết kế nguy hiểm trước khi ingest.

### 5.2. Tag hay field?

| Nên dùng tag | Nên dùng field |
| --- | --- |
| Metadata ổn định, thường lọc hoặc GROUP BY | Giá trị đo thay đổi theo từng điểm |
| host, region, service, device_type | temperature, cpu_usage, latency_ms |
| Giá trị có miền hữu hạn hoặc được kiểm soát | Số đo, chuỗi sự kiện, ID có cardinality rất cao |
| Cần index để chọn series | Không cần index trên từng giá trị |

Tag values được index; field values không được index. Lọc theo tag thường giúp InfluxDB chọn series hiệu quả hơn. Tuy nhiên, mỗi tổ hợp tag mới tạo thêm series và tăng áp lực lên index. Không chuyển mọi thuộc tính thành tag chỉ để truy vấn nhanh hơn.

### 5.3. Tránh tag có cardinality cao

Các tag thường gây vấn đề:

- request_id, trace_id, span_id.
- user_id, session_id, email.
- URL đầy đủ có path parameter hoặc query string.
- Hash, UUID ngẫu nhiên, transaction ID.
- Exception message hoặc nội dung tự do.

Nếu cần lưu các giá trị này để phân tích, cân nhắc field, log hoặc trace store chuyên dụng. Chuyển sang field sẽ giảm series cardinality nhưng filter trên field có thể phải scan các điểm trong time range; vì vậy hãy quyết định theo workload thực tế.

### 5.4. Đặt mỗi thuộc tính vào một tag riêng

Thiết kế dễ query:

~~~text
weather_sensor,crop=blueberries,plot=1,region=north temp=50.1
weather_sensor,crop=blueberries,plot=2,region=midwest temp=49.8
~~~

Thiết kế kém:

~~~text
weather_sensor,crop=blueberries,location=plot-1.north temp=50.1
weather_sensor,crop=blueberries,location=plot-2.midwest temp=49.8
~~~

Schema thứ hai gộp plot và region vào một tag. Muốn lọc region phải dùng regex; query khó tối ưu và không thể nhóm độc lập theo từng thuộc tính. Tách tag giúp filter và GROUP BY rõ ràng hơn.

### 5.5. Không mã hóa thuộc tính vào measurement hoặc field key

Tránh tạo measurement như:

~~~text
cpu_api01
cpu_api02
cpu_worker01
~~~

Thay bằng một measurement chung:

~~~text
cpu,host=api01 usage_idle=91.2
cpu,host=api02 usage_idle=87.5
cpu,host=worker01 usage_idle=76.4
~~~

Tương tự, tránh tạo field key động như `temperature_room_01`, `temperature_room_02`. Dùng một field key `temperature` và tag `room`. Cách này giảm schema fragmentation và giúp query tổng hợp đơn giản.

### 5.6. Tránh trùng tên tag key và field key

Không nên dùng cùng tên cho tag và field key trong cùng measurement, ví dụ vừa có tag `status` vừa có field `status`. Điều này gây nhầm lẫn khi query và có thể tạo kết quả khó dự đoán. Dùng tên khác nhau, chẳng hạn `status_code` cho tag và `status_message` cho field.

### 5.7. Giữ kiểu field ổn định

Một field key nên có kiểu nhất quán. Ví dụ `temperature` luôn là float, `success` luôn là boolean, `payload_size` luôn là integer. Nếu cùng field được ghi thành string ở shard này và float ở shard khác, query tổng hợp hoặc merge schema có thể gặp type conflict.

Khi đổi kiểu dữ liệu, cân nhắc tạo measurement/field mới hoặc migration có kế hoạch; không âm thầm đổi kiểu field giữa các lần deploy.

## 6. Đo cardinality trước khi tuning

### 6.1. InfluxQL cardinality queries

Ưu tiên estimated cardinality để kiểm tra định kỳ:

~~~sql
SHOW SERIES CARDINALITY ON "metrics";
SHOW MEASUREMENT CARDINALITY ON "metrics";
SHOW TAG KEY CARDINALITY ON "metrics";
SHOW TAG VALUES CARDINALITY ON "metrics";
~~~

Khi thực sự cần số chính xác, có thể dùng:

~~~sql
SHOW SERIES EXACT CARDINALITY ON "metrics";
~~~

Exact cardinality được tính trực tiếp từ dữ liệu TSM và có thể tốn kém trên database nhiều series. Không chạy exact cardinality liên tục trên production chỉ để vẽ dashboard.

### 6.2. Tìm measurement gây tăng series

Kết hợp cardinality query với kiểm tra theo measurement và tag key. Nếu cardinality tăng đột ngột, hãy xác định:

1. Measurement nào tăng series nhanh nhất?
2. Tag key nào có số giá trị mới tăng nhanh?
3. Giá trị tag nào chứa ID ngẫu nhiên hoặc dữ liệu theo từng request?
4. Tăng trưởng đến từ một nguồn Telegraf/app mới hay schema thay đổi?
5. Cardinality tăng có đi kèm heap growth, GC, write latency hoặc query latency không?

InfluxDB 1.x có công cụ offline như `influx_inspect reporttsi` để phân rã cardinality theo measurement/shard. Dùng công cụ này khi cần điều tra sâu, theo đúng phiên bản và đường dẫn data thực tế.

### 6.3. Giới hạn cardinality không thay thế thiết kế schema

Trong InfluxDB 1.x, các giới hạn như `max-series-per-database` và `max-values-per-tag` có thể chặn write tạo series/tag value mới. Đây là hàng rào bảo vệ, không phải mục tiêu thiết kế. Nếu chạm giới hạn, dữ liệu mới có thể bị từ chối hoặc partial write; tăng limit lên vô hạn chỉ trì hoãn vấn đề RAM/index.

Các giới hạn trên nằm trong phần cấu hình in-memory index của InfluxDB 1.x; không áp dụng chúng như một giới hạn cardinality chung cho mọi cấu hình TSI hoặc mọi thế hệ.

## 7. Tối ưu query theo schema

### 7.1. Lọc time và tag sớm

Query nên giới hạn time range và dùng tag filter:

~~~sql
SELECT mean("usage_idle")
FROM "telegraf"."autogen"."cpu"
WHERE time >= now() - 1h
  AND time < now()
  AND "host" = 'api-01'
GROUP BY time(30s), "host"
fill(null)
~~~

Điều kiện time giúp giới hạn shard/time range; tag filter giúp chọn series. Nếu chỉ filter field value, engine vẫn phải đọc các điểm thuộc time range rồi kiểm tra field.

### 7.2. Chỉ chọn field cần thiết

Tránh query rộng như `SELECT *` nếu dashboard chỉ cần một vài field. Chọn field cụ thể giúp giảm dữ liệu phải đọc, xử lý và truyền qua HTTP.

### 7.3. Cẩn thận với regex và wildcard

Regex trên measurement hoặc tag value có thể mở rộng số series được đọc. Ưu tiên equality filter cho các dimension phổ biến. Nếu regex là yêu cầu thực tế, giới hạn time range, pattern và số measurement được match.

### 7.4. Dùng retention policy và downsampling theo mục tiêu

Dữ liệu raw tần suất cao thường chỉ cần giữ trong thời gian ngắn; dữ liệu tổng hợp theo phút/giờ có thể giữ lâu hơn. Continuous Query trong InfluxDB 1.x hoặc task tương ứng trong phiên bản đang dùng có thể tạo rollup measurement với schema đơn giản hơn.

Downsampling giảm tổng lượng điểm và disk usage, nhưng phải giữ đủ độ phân giải cho điều tra. Không xóa raw data trước khi xác minh các dashboard, alert và báo cáo không còn phụ thuộc vào nó.

## 8. Shard và shard group

### 8.1. Quan hệ giữa database, retention policy và shard group

Trong InfluxDB 1.x:

- Database chứa measurement và retention policies.
- Retention policy xác định thời gian giữ dữ liệu, replication factor và shard-group duration.
- Shard group bao phủ một khoảng thời gian trong một retention policy.
- Shard chứa các series/points thuộc khoảng thời gian đó và có WAL, cache, index cùng một hoặc nhiều TSM files.

Trong InfluxDB OSS, một shard group thường có một shard. InfluxDB Enterprise 1.x cluster có thể phân phối nhiều shard trong một shard group trên nhiều data nodes.

Trong InfluxDB 2.x, bucket thay database/retention-policy pair; dữ liệu vẫn được chia thành shard groups và shards theo thời gian.

### 8.2. Shard-group duration mặc định

InfluxDB xác định mặc định theo retention duration:

| Retention duration | Shard-group duration mặc định |
| --- | --- |
| Nhỏ hơn 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Lớn hơn 6 tháng | 7 ngày |

Đây là mặc định phù hợp cho nhiều workload. Hệ thống throughput cao hoặc chạy lâu có thể hưởng lợi từ shard group dài hơn nếu query window, retention và backup policy cho phép.

### 8.3. Shard ngắn và shard dài

| Shard group ngắn | Shard group dài |
| --- | --- |
| Nhiều shard groups hơn | Ít shard groups hơn |
| Dễ drop dữ liệu theo retention và backup incremental | Ít metadata/shard overhead hơn |
| Query dài có thể phải mở nhiều shard | Query thường gặp có thể đọc ít shard hơn |
| Có thể tăng chi phí compaction và file/index overhead | Có thể cải thiện compression và query trong một số workload |
| Dữ liệu cũ được xóa theo bước nhỏ hơn | Dữ liệu hết hạn có thể tồn tại lâu hơn do phải drop cả group |

InfluxDB retention enforcement xóa cả shard group, không xóa từng điểm độc lập. Vì vậy, dữ liệu có timestamp đã vượt retention vẫn có thể truy vấn được cho đến khi toàn bộ khoảng thời gian của shard group cũ hơn retention và lần enforcement kế tiếp chạy.

### 8.4. Khuyến nghị chọn shard duration

Tài liệu InfluxDB 1.x đưa ra các mốc tham khảo cho workload throughput cao:

| Retention policy | Shard-group duration tham khảo |
| --- | --- |
| ≤ 1 ngày | 6 giờ |
| > 1 ngày và ≤ 7 ngày | 1 ngày |
| > 7 ngày và ≤ 3 tháng | 7 ngày |
| > 3 tháng | 30 ngày |
| Infinite | 52 tuần hoặc dài hơn |

Các nguyên tắc bổ sung:

- Shard group nên dài khoảng hai lần time range của các query thường xuyên nhất.
- Mỗi shard group nên có hơn 100.000 points.
- Mỗi series trong shard group nên có hơn 1.000 points.

Đây là guideline để bắt đầu benchmark, không phải giới hạn cứng. Workload có nhiều truy vấn ngắn, retention chặt hoặc cần drop dữ liệu nhanh có thể cần shard ngắn hơn.

### 8.5. Tạo retention policy với shard duration rõ ràng

Ví dụ InfluxDB 1.x:

~~~sql
CREATE RETENTION POLICY "metrics_30d"
ON "metrics"
DURATION 30d
REPLICATION 1
SHARD DURATION 7d
DEFAULT;
~~~

Với InfluxDB OSS một node, replication factor không tạo thêm bản sao dữ liệu; để 1. Replication có ý nghĩa trong InfluxDB Enterprise cluster.

Sau khi tạo, kiểm tra:

~~~sql
SHOW RETENTION POLICIES ON "metrics";
SHOW SHARDS;
~~~

Shard-group duration phải nhỏ hơn retention duration. Thay đổi retention hoặc shard duration trên database đang có dữ liệu cần được lên kế hoạch vì các shard group đã tạo không tự chia lại thành các group nhỏ theo ý muốn.

### 8.6. Shard duration trong InfluxDB 2.x

Trong InfluxDB OSS 2.x, shard-group duration gắn với bucket. Có thể xem bằng:

~~~bash
influx bucket list
~~~

Khi tạo hoặc cập nhật bucket, dùng tùy chọn `--shard-group-duration` theo phiên bản CLI/server đang triển khai. Shard-group duration phải ngắn hơn retention period. Không dùng lệnh quản lý database/retention policy của InfluxDB 1.x cho bucket API của 2.x.

## 9. Backfill dữ liệu lịch sử và shard explosion

Khi backfill dữ liệu cũ trải dài nhiều tháng/năm, InfluxDB có thể phải tạo nhiều shard groups trong quá trình ghi. Shard precreator chỉ tạo trước shard cho khoảng thời gian tương lai; dữ liệu lịch sử không được precreate sẵn. Tạo hàng trăm hoặc hàng nghìn shard cùng lúc làm tăng metadata, index work và cạnh tranh I/O, khiến write throughput giảm hoặc memory tăng mạnh.

Quy trình backfill nên:

1. Ước lượng time range, số series và số points cần nạp.
2. Dùng một retention policy/bucket phù hợp với lịch sử cần giữ.
3. Chọn shard-group duration dài hơn nếu retention cho phép và workload đọc không cần quá nhiều granularity.
4. Nạp dữ liệu theo batch và theo các time range có kiểm soát.
5. Theo dõi shard creation, WAL, cache, compaction và disk throughput.
6. Sau backfill, xác minh query, cardinality, retention và backup.

Tài liệu InfluxDB 1.x nêu shard duration 52 tuần là một mốc thường dùng cho backfill lớn khi retention policy cho phép. Không đặt shard duration dài hơn retention; cũng không đổi cấu hình production tùy tiện chỉ để tối ưu một lần nạp lịch sử.

## 10. Compaction trong TSM

### 10.1. Snapshot compaction

Snapshot chuyển dữ liệu từ cache/WAL thành TSM file. Nó giải phóng cache memory và cho phép WAL segments đã được persist an toàn được thu hồi. Snapshot được kích hoạt bởi ngưỡng memory hoặc khi shard không nhận write trong một khoảng thời gian.

Snapshot quá thường xuyên có thể tạo nhiều TSM files nhỏ, khiến level compaction phải xử lý nhiều file. Snapshot quá muộn có thể làm cache/WAL tăng cao và gây áp lực RAM/disk.

### 10.2. Level compaction L1–L4

Sau snapshot, TSM files được hợp nhất qua các level:

1. L1 nhận các snapshot files mới.
2. Nhiều L1 files được hợp nhất thành L2.
3. L2 tiếp tục được hợp nhất thành L3.
4. L3 được hợp nhất thành L4, là mức đã compact đầy đủ theo chu trình level thông thường.

Compaction ở level thấp thường tránh các thao tác giải nén và tái kết hợp block tốn CPU. Level cao ít xảy ra hơn nhưng có thể tổ chức lại block và nén hiệu quả hơn.

### 10.3. Index optimization compaction

Khi nhiều L4 files tích lũy, index nội bộ có thể lớn và lặp series keys giữa nhiều file. Index optimization compaction phân chia series/index sang bộ TSM files mới để:

- Giảm series index bị lặp trong mỗi file.
- Đặt các điểm của một series gần nhau hơn trong cùng file.
- Giảm số series duy nhất mà reader phải xét trong một file.
- Cải thiện query và chi phí truy cập index.

### 10.4. Full compaction

Full compaction thường chạy khi shard đã cold (không có write/delete trong khoảng `compact-full-write-cold-duration`) hoặc khi có delete cần dọn. Nó tạo tập TSM files tối ưu hơn, gồm các tối ưu level và index. Khi shard đã full compact, không cần tiếp tục compact nếu không có write/delete mới.

Delete thường tạo tombstone để đánh dấu block cần bỏ. Disk space không nhất thiết giảm ngay tại thời điểm gửi DELETE; dữ liệu bị tombstone sẽ được loại bỏ thực tế trong quá trình compaction.

### 10.5. Tác động lên workload

Compaction tiêu thụ CPU và disk I/O. Nếu compaction không theo kịp write rate, số TSM files và backlog có thể tăng. Nếu chạy quá nhiều compaction đồng thời, query và write cũng có thể bị chậm do tranh chấp tài nguyên.

Không nên tắt compaction để cải thiện write tạm thời trong production. Làm vậy chỉ trì hoãn công việc nền, khiến file count và chi phí đọc tăng về sau.

## 11. Các tham số cache, WAL và compaction trong InfluxDB 1.x

Các tham số sau nằm trong phần `[data]` của `influxdb.conf`. Giá trị mặc định là điểm khởi đầu; không nên sao chép một cấu hình tuning từ máy khác khi chưa đo workload.

| Tham số | Mặc định được tài liệu nêu | Ý nghĩa và lúc xem xét |
| --- | --- | --- |
| `cache-max-memory-size` | 1g | Giới hạn cache của một shard trước khi từ chối write; tăng khi cache đầy nhưng phải tính RAM cho tất cả shard hoạt động |
| `cache-snapshot-memory-size` | 25m | Ngưỡng cache để snapshot ra TSM; quá thấp có thể tạo nhiều file nhỏ, quá cao tăng RAM và thời gian snapshot |
| `cache-snapshot-write-cold-duration` | 10m | Snapshot cache khi shard không có write/delete trong khoảng này |
| `compact-full-write-cold-duration` | 4h | Khi shard không có write/delete đủ lâu, engine có thể full compact TSM files |
| `max-concurrent-compactions` | 0 | `0` cho phép compactor dùng khoảng 50% CPU cores; đặt số cụ thể để giới hạn cạnh tranh CPU |
| `compact-throughput` | 48m bytes/s | Giới hạn tốc độ ghi của compaction |
| `compact-throughput-burst` | 48m bytes/s | Giới hạn throughput trong các burst ngắn |
| `wal-fsync-delay` | 0s | Chờ thêm trước fsync để gộp nhiều fsync; cân nhắc với disk chậm, đổi lại tăng write acknowledgement latency |

### 11.1. Cache snapshot threshold

Nếu `cache-snapshot-memory-size` quá thấp so với write rate, cache có thể snapshot liên tục và sinh nhiều TSM files nhỏ. Điều này tăng compaction overhead. Tăng threshold có thể giảm số snapshot files, nhưng làm tăng bộ nhớ giữ lại và cần tính tổng cache trên nhiều shard.

`cache-max-memory-size` là trần bảo vệ. Khi đạt trần, shard cache có thể từ chối write. Chỉ tăng trần sau khi xác định compaction có khả năng theo kịp và host còn RAM; nếu không, bạn chỉ dời thời điểm gặp lỗi.

### 11.2. Concurrency compaction

`max-concurrent-compactions = 0` mặc định dùng khoảng một nửa CPU cores. Nếu compaction backlog tăng nhưng CPU còn dư và disk chưa bão hòa, thử tăng concurrency từng bước. Nếu query latency tăng trong lúc compaction, CPU/disk đã tranh chấp, hãy giảm concurrency hoặc kiểm tra storage throughput trước.

### 11.3. Compaction throughput

`compact-throughput` và `compact-throughput-burst` giới hạn lượng byte compactor ghi ra disk mỗi giây và trong burst. Giới hạn quá thấp làm backlog tăng; giới hạn quá cao có thể chiếm hết băng thông đĩa, ảnh hưởng write và query. Điều chỉnh dựa trên throughput disk đo được và latency của workload quan trọng.

### 11.4. WAL fsync delay

`wal-fsync-delay` cho phép gom nhiều lần fsync để giảm contention trên một số loại disk. Tài liệu InfluxDB gợi ý khoảng 0–100 ms cho non-SSD trong trường hợp cần thiết. Đây là trade-off giữa throughput và độ trễ xác nhận write; không tăng delay nếu ứng dụng yêu cầu acknowledgement thấp hoặc disk đã đáp ứng tốt.

## 12. Chọn inmem hay TSI trong InfluxDB 1.x

### 12.1. Khi nào chọn TSI?

Trong InfluxDB 1.11.x:

- `inmem` là lựa chọn mặc định tương thích ngược, index được tái tạo trong RAM và cardinality bị giới hạn bởi bộ nhớ.
- `tsi1` lưu index trên đĩa, dùng page cache cho dữ liệu nóng và phù hợp hơn với high-cardinality production.

TSI là lựa chọn nên xem xét khi số series lớn, heap/index memory cao hoặc server gặp OOM do cardinality. Với dataset nhỏ và ephemeral development, inmem có thể đơn giản hơn.

### 12.2. Bật TSI cho shard mới

Trong `[data]` của `influxdb.conf`:

~~~toml
[data]
  index-version = "tsi1"
~~~

Hoặc dùng biến môi trường:

~~~text
INFLUXDB_DATA_INDEX_VERSION=tsi1
~~~

Tham số này quyết định index type cho shard mới. Đổi cấu hình không tự động chuyển tất cả shard cũ.

### 12.3. Chuyển shard hiện có sang TSI

Đối với InfluxDB 1.x, chuyển đổi shard cũ là thao tác offline:

1. Lập kế hoạch maintenance window và xác minh backup có thể restore.
2. Dừng InfluxDB theo quy trình vận hành.
3. Cấu hình `index-version = "tsi1"`.
4. Thực hiện các bước chuyển đổi index theo tài liệu đúng phiên bản, gồm xử lý shard index directories hiện có.
5. Chạy `influx_inspect buildtsi` với đúng data directory và WAL directory, đúng user/permissions.
6. Xác minh index và quyền file, sau đó khởi động InfluxDB.
7. Kiểm tra query, cardinality và log trước khi kết thúc maintenance.

Không xóa thư mục index một cách tùy tiện. Quy trình chuyển đổi chính thức có thể yêu cầu xóa các shard index directories trước khi chạy buildtsi; chỉ làm đúng các đường dẫn và thứ tự được tài liệu của phiên bản chỉ định, sau khi đã dừng service và xác minh backup. Không xóa TSM files hoặc WAL. Không chạy buildtsi trên data directory đang được `influxd` sử dụng. Đây là thao tác bảo trì dữ liệu, không phải lệnh tuning trực tuyến.

## 13. Công cụ quan sát shard và TSM files

### 13.1. InfluxQL để xem shard

Trong InfluxDB 1.x:

~~~sql
SHOW SHARDS;
SHOW RETENTION POLICIES ON "metrics";
SHOW SERIES CARDINALITY ON "metrics";
~~~

Kiểm tra số shard theo database/retention policy, khoảng thời gian của shard group và cardinality. Nếu một database có quá nhiều shard nhỏ, xem lại shard duration, retention và cách ingest/backfill.

### 13.2. influx_inspect report-disk

`influx_inspect report-disk` hiển thị dung lượng TSM theo shard; với tùy chọn `-detailed`, có thể xem phân rã theo database, retention policy và measurement.

Ví dụ:

~~~bash
influx_inspect report-disk -detailed /var/lib/influxdb/data
~~~

Đường dẫn ví dụ dành cho Linux package mặc định; thay theo `data-dir` thực tế. Công cụ này giúp tìm measurement/shard chiếm disk lớn, nhưng không tự xác định nguyên nhân cardinality.

### 13.3. influx_inspect reporttsi

`influx_inspect reporttsi` phân tích cardinality theo database, measurement và shard. Dùng khi tổng cardinality tăng nhưng chưa biết measurement nào tạo ra phần tăng đó.

~~~bash
influx_inspect reporttsi \
  -db-path /var/lib/influxdb/data/metrics
~~~

### 13.4. Kiểm tra integrity

Các công cụ như `influx_inspect verify`, `verify-seriesfile` và `verify-tombstone` dùng cho kiểm tra integrity khi có dấu hiệu lỗi file/index. Đây không phải công cụ tăng tốc thường xuyên; chạy theo hướng dẫn và maintenance plan của phiên bản đang dùng.

## 14. Tuning theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| RAM tăng theo thời gian | Cardinality cao, inmem index, cache lớn | Cardinality theo measurement/tag; cân nhắc TSI trên v1 |
| OOM khi tạo series mới | Inmem index vượt khả năng RAM | Kiểm tra series growth và chuyển TSI theo quy trình |
| Write latency tăng | WAL fsync, disk contention, cache snapshot hoặc compaction | Đo disk latency, WAL, cache, snapshot và write batch |
| Cache maximum memory exceeded | Snapshot/compaction không theo kịp write | Kiểm tra compaction backlog và disk throughput trước khi tăng cache cap |
| Nhiều TSM files nhỏ | Snapshot quá thường xuyên hoặc compaction không theo kịp | Xem snapshot threshold, compaction concurrency và throughput |
| Compaction CPU cao | Nhiều file/series, full compaction, concurrency lớn | Xem shard distribution, compaction activity và CPU headroom |
| Query latency tăng sau thời gian ingest | Cardinality tăng, nhiều shard/files, tag filter yếu | Kiểm tra schema, time range, index và file count |
| Disk usage tăng dù đã DELETE | Tombstone chưa được compact | Chờ/quan sát full compaction; xác minh shard đã cold |
| Backfill chậm và RAM tăng | Tạo nhiều shard lịch sử cùng lúc | Batch theo time range, shard duration dài hơn nếu policy cho phép |
| Retention xóa chậm | Retention enforcement xóa theo shard group | Kiểm tra group duration và retention check interval |

Không kết luận mọi write slowdown là do compaction. Một schema cardinality cao hoặc disk không đủ IOPS có thể là nguyên nhân gốc; chỉ tăng `max-concurrent-compactions` trong trường hợp đó có thể làm tình hình xấu hơn.

## 15. Quy trình tuning có kiểm soát

1. **Lập baseline:** ghi lại write values/s, query p50/p95, RAM/heap, CPU, disk latency/throughput, disk usage, số shard và số TSM files.
2. **Đo cardinality:** dùng estimated cardinality, phân rã theo measurement/tag; exact count chỉ khi cần.
3. **Sửa schema:** bỏ ID ngẫu nhiên khỏi tag, tách tag gộp, chuẩn hóa field type và tên measurement.
4. **Đánh giá index:** với InfluxDB 1.x, xem inmem hay TSI phù hợp; không nhầm TSI với TSM.
5. **Đánh giá shard duration:** so với retention, query window, points/shard và tốc độ backfill.
6. **Quan sát compaction:** xem số file, cache snapshot, compaction concurrency và disk throughput.
7. **Thay đổi một nhóm tham số:** ví dụ cache snapshot threshold hoặc compaction concurrency, không thay đồng thời mọi giá trị.
8. **Đo lại cùng workload:** so sánh write latency, query latency, CPU, RAM và disk I/O.
9. **Giữ hoặc rollback:** ghi lại cấu hình, lý do và kết quả để có thể quay về baseline.

Mỗi lần tuning nên có giả thuyết rõ ràng. Ví dụ: “TSM files nhỏ tăng nhanh vì cache snapshot quá thường xuyên” cần được kiểm chứng bằng số file/snapshot rate trước khi tăng `cache-snapshot-memory-size`.

## 16. Lab: thiết kế schema và shard cho metrics

### Bước 1. Tạo database và retention policy

Trong InfluxDB 1.x:

~~~sql
CREATE DATABASE "metrics";
CREATE RETENTION POLICY "metrics_30d"
ON "metrics"
DURATION 30d
REPLICATION 1
SHARD DURATION 7d
DEFAULT;
~~~

### Bước 2. So sánh schema

Schema không nên dùng tag request_id:

~~~text
http_request,host=api01,request_id=9f2a... latency_ms=35.2
http_request,host=api01,request_id=8a7c... latency_ms=41.8
~~~

Schema phù hợp hơn cho metrics tổng hợp:

~~~text
http_request,host=api01,method=GET,status_class=2xx latency_ms=35.2
http_request,host=api01,method=POST,status_class=5xx latency_ms=41.8
~~~

Nếu cần lưu request ID để điều tra từng request, ghi nó trong trace/log store; không biến mỗi request thành một series metric.

### Bước 3. Ghi batch

Tạo line protocol batch có nhiều host/measurement nhưng dùng tag values có miền kiểm soát. Gửi theo batch; tài liệu InfluxDB thường khuyến nghị 5.000–10.000 points/batch cho nhiều use case, nhưng phải benchmark theo payload size, số series và network.

### Bước 4. Đo cardinality và shard

~~~sql
SHOW SERIES CARDINALITY ON "metrics";
SHOW MEASUREMENTS;
SHOW SHARDS;
~~~

Ghi nhận kết quả ban đầu. Thêm thử một tag có giá trị duy nhất cho mỗi event trong database lab và quan sát cardinality thay đổi; sau đó loại thiết kế đó khỏi schema production.

### Bước 5. Đọc disk layout

Chạy `influx_inspect report-disk -detailed` trên data directory lab và xác định measurement/shard chiếm disk lớn nhất. Nếu lab dùng TSI, thử `reporttsi` để phân rã cardinality theo measurement.

### Bước 6. Quan sát compaction

Tạo write load có kiểm soát, theo dõi:

- Cache và WAL tăng/giảm.
- TSM files mới xuất hiện sau snapshot.
- Số file được hợp nhất qua compaction.
- CPU và disk write throughput trong lúc compaction.
- Query latency trước, trong và sau compaction.

### Bước 7. Thử shard duration khác

Trong database lab riêng, tạo hai retention policies với shard duration khác nhau nhưng cùng retention. Nạp cùng workload và so sánh số shard, query window phổ biến, retention deletion granularity và disk/file overhead.

### Tiêu chí hoàn thành

- Giải thích được tag cardinality và series count.
- Phân biệt TSM data files với TSI index.
- Chọn được shard duration dựa trên retention và query range.
- Mô tả được snapshot, level, index và full compaction.
- Đọc được các tham số cache/compaction quan trọng.
- Biết khi nào cần TSI và vì sao chuyển đổi shard hiện có phải offline.

## 17. Câu hỏi tự kiểm tra

1. **TSM lưu gì?** Dữ liệu series/field được sắp theo thời gian và nén trong các file TSM.
2. **TSI có thay thế TSM không?** Không; TSI là index, TSM là data format.
3. **WAL và cache khác nhau thế nào?** WAL hỗ trợ durability/recovery; cache là bản dữ liệu mới trong RAM để query và snapshot.
4. **Vì sao tag cardinality cao gây tốn RAM?** Mỗi tag set mới có thể tạo series/index entry mới.
5. **Tag hay field được index?** Measurement và tag được index; field values không được index.
6. **Vì sao không đưa request_id vào tag?** Giá trị gần như duy nhất mỗi request làm số series tăng rất lớn.
7. **Shard group được chia theo gì?** Theo khoảng thời gian của retention policy/bucket.
8. **Retention enforcement xóa gì?** Xóa toàn bộ shard groups đã cũ hơn retention, không xóa từng point.
9. **Shard group dài có lợi gì?** Giảm shard overhead và có thể cải thiện compression/query trong một số workload.
10. **Shard group ngắn có lợi gì?** Drop retention và incremental backup linh hoạt hơn.
11. **Snapshot compaction làm gì?** Flush cache/WAL thành TSM files.
12. **L1–L4 compaction làm gì?** Hợp nhất các TSM files theo level, tối ưu block và compression.
13. **Index optimization compaction giải quyết gì?** Giảm index lặp và gom điểm của series gần nhau hơn trong TSM files.
14. **Full compaction thường chạy khi nào?** Khi shard cold đủ lâu hoặc sau delete cần dọn tombstone.
15. **Tăng cache limit có luôn cải thiện write không?** Không; nếu compaction/disk không theo kịp, chỉ tăng thời gian trước khi cache đầy.
16. **InfluxDB 1.x bật TSI bằng gì?** `index-version = "tsi1"` trong `[data]`.
17. **Đổi index-version có chuyển shard cũ tự động không?** Không; shard cũ cần offline conversion bằng `influx_inspect buildtsi`.
18. **Vì sao exact cardinality không nên chạy liên tục?** Có thể tốn tài nguyên trên database cardinality cao.

## 18. Checklist trước khi đưa vào production

- [ ] Đã xác định InfluxDB 1.x hay 2.x và đúng cấu hình TSM của phiên bản.
- [ ] Đã phân biệt TSM data format với TSI/inmem index.
- [ ] Measurement không mã hóa nhiều dimension vào tên.
- [ ] Tag chỉ chứa dimension ổn định, có cardinality được kiểm soát.
- [ ] ID ngẫu nhiên/request/session không được dùng làm tag.
- [ ] Field key có kiểu dữ liệu nhất quán.
- [ ] Tag key và field key không trùng tên trong cùng measurement.
- [ ] Có baseline cardinality theo database/measurement/tag.
- [ ] Đã chọn shard-group duration theo retention và query window.
- [ ] Đã tính đến retention xóa theo cả shard group.
- [ ] Backfill có kế hoạch shard duration và time-range batching.
- [ ] Cache snapshot threshold và cache maximum được tính theo tổng RAM của các shard hoạt động.
- [ ] Compaction concurrency và throughput không làm bão hòa CPU/disk.
- [ ] Có theo dõi WAL, cache, TSM file count, compaction và disk latency.
- [ ] DELETE/tombstone được hiểu là có thể chờ compaction mới thu hồi disk.
- [ ] TSI conversion có backup, maintenance window và quy trình offline.
- [ ] Có benchmark cùng workload trước/sau tuning.
- [ ] Không thay nhiều tham số cùng lúc nếu chưa biết tác động từng tham số.

## 19. Tài liệu tham khảo chính thức

- [InfluxDB 1.x — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/): tag/field, cardinality, naming và shard-group duration.
- [InfluxDB 1.x — Storage engine and TSM](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, TSM files, compression và compaction stages.
- [InfluxDB 1.x — Configure InfluxDB OSS](https://docs.influxdata.com/influxdb/v1/administration/config/): cache, WAL, index, compaction và query-related settings.
- [InfluxDB 1.x — TSI details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/): TSI architecture, LogFile, IndexFile và buildtsi.
- [InfluxDB 1.x — Upgrade to 1.11.x](https://docs.influxdata.com/influxdb/v1/administration/upgrading/): chọn inmem/TSI và quy trình chuyển index.
- [InfluxDB 1.x — InfluxQL cardinality commands](https://docs.influxdata.com/influxdb/v1/query_language/spec/): estimated/exact cardinality và chi phí.
- [InfluxDB 1.x — Influx Inspect](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/): report-disk, reporttsi, buildtsi và verify.
- [InfluxDB 1.x — Retention policy management](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/): retention duration, replication và shard duration.
- [InfluxDB OSS 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): WAL/cache/TSM/TSI và write path.
- [InfluxDB OSS 2.x — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/): bucket shard groups, lifecycle, compaction và retention deletion.

**Kết quả cần nhớ:** Thiết kế schema quyết định số series và công việc index; shard-group duration quyết định dữ liệu được chia theo thời gian và retention xóa theo lô nào; compaction biến dữ liệu ghi mới thành layout đọc hiệu quả. Hãy đo cardinality và file/shard layout trước, sửa schema và shard strategy trước khi tinh chỉnh cache/concurrency/throughput. TSI giúp giảm áp lực RAM của index trong InfluxDB 1.x nhưng không loại bỏ chi phí của cardinality cao.
