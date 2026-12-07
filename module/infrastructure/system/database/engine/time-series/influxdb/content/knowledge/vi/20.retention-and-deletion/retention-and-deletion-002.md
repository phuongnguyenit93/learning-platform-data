# Retention policy trong InfluxDB 1.x

> **Chương:** Lưu giữ và xóa  
> **Phạm vi:** Quản lý thời gian lưu dữ liệu trong InfluxDB 1.x bằng InfluxQL Retention Policy (RP): mô hình database/RP, thời lượng lưu, default policy, shard group duration, cơ chế enforcement, lệnh tạo/sửa/xóa và các lưu ý khác nhau giữa OSS và Enterprise. Nội dung lệnh và mặc định được đối chiếu với tài liệu InfluxDB 1 OSS hiện hành; kiểm tra đúng bản cài trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích Retention Policy (RP) là gì và RP nằm ở cấp database trong InfluxDB 1.x.
2. Phân biệt `DURATION`, `SHARD DURATION`, `REPLICATION` và cờ `DEFAULT`.
3. Kiểm tra RP hiện có bằng `SHOW RETENTION POLICIES`.
4. Tạo, thay đổi và chọn RP mặc định bằng InfluxQL.
5. Hiểu vì sao dữ liệu không bị xóa ngay đúng thời điểm hết `DURATION`.
6. Giải thích shard group là đơn vị được retention enforcement xóa.
7. Chọn shard group duration phù hợp với retention window, query range và throughput.
8. Phân biệt tác dụng của replication factor trong OSS và Enterprise.
9. Thiết kế các RP ngắn hạn/dài hạn cho raw metrics và dữ liệu tổng hợp.
10. Tránh mất dữ liệu ngoài ý muốn khi đổi default RP hoặc chạy `DROP RETENTION POLICY`.

## 2. Retention Policy là gì?

Retention Policy (RP) là cấu hình ở cấp **database** mô tả InfluxDB giữ dữ liệu trong bao lâu và cách dữ liệu được chia thành shard groups. Trong InfluxDB Enterprise, RP còn xác định replication factor — số bản sao dữ liệu trong cluster.

Một database có thể có nhiều RP. Mỗi RP có tên riêng trong database đó và có thể áp dụng cho mọi measurement thuộc RP. Vì vậy RP không phải cấu hình riêng cho từng measurement.

Ví dụ database `factory` có thể có:

| Retention Policy | Dữ liệu | Thời gian lưu |
|---|---|---:|
| `raw_7d` | Metrics gốc độ phân giải cao | 7 ngày |
| `rollup_52w` | Dữ liệu đã tổng hợp theo khoảng thời gian | 52 tuần |
| `autogen` | Dữ liệu mặc định do database tạo tự động | Vô hạn nếu chưa thay đổi |

Mỗi RP có các thuộc tính chính:

| Thuộc tính | Ý nghĩa |
|---|---|
| `DURATION` | Tuổi dữ liệu được giữ lại |
| `SHARD DURATION` | Khoảng thời gian mà mỗi shard group bao phủ |
| `REPLICATION` | Số bản sao dữ liệu trong InfluxDB Enterprise cluster; không có tác dụng trong OSS |
| `DEFAULT` | Chỉ định RP được dùng khi truy vấn/ghi không nêu RP cụ thể |
| `PAST LIMIT` | Giới hạn timestamp quá khứ được phép ghi vào RP, nếu được cấu hình |
| `FUTURE LIMIT` | Giới hạn timestamp tương lai được phép ghi vào RP, nếu được cấu hình |

**RP không phải backup.** RP có thể xóa dữ liệu tự động theo tuổi; backup là bản sao phục hồi độc lập. Không dùng retention thay cho quy trình backup và kiểm thử restore.

## 3. DURATION: thời gian giữ dữ liệu

`DURATION` quyết định InfluxDB giữ point trong bao lâu, tính tương đối với thời gian hiện tại của server và timestamp của point. Khi point đủ cũ theo policy, nó trở thành ứng viên để retention enforcement xóa cùng shard group chứa point đó.

Các giá trị thường dùng:

| DURATION | Ý nghĩa |
|---|---|
| `1h` | 1 giờ |
| `24h` | 24 giờ |
| `7d` | 7 ngày |
| `30d` | 30 ngày |
| `52w` | 52 tuần |
| `INF` | Vô hạn, không tự hết hạn theo tuổi |

Trong InfluxDB 1.x, `DURATION` tối thiểu của một RP là **1 giờ** và tối đa là `INF`. Các đơn vị duration phổ biến gồm nanosecond (`ns`), microsecond (`u`/`µs`), millisecond (`ms`), second (`s`), minute (`m`), hour (`h`), day (`d`) và week (`w`). Không dùng đơn vị tháng/năm lịch như một duration cố định; nếu cần 52 tuần, dùng `52w`.

### 3.1. INF và RP autogen

Khi tạo database, InfluxDB 1 OSS mặc định tự tạo RP tên `autogen`, có `DURATION` vô hạn và được đặt làm default. Cơ chế này được điều khiển bởi cấu hình `retention-autocreate`, mặc định `true`.

Điều đó có nghĩa: nếu tạo database mới rồi ghi dữ liệu mà không tạo RP có thời hạn, dữ liệu có thể tiếp tục được giữ vô hạn trong `autogen`.

Ví dụ:

~~~sql
CREATE DATABASE "factory";
SHOW RETENTION POLICIES ON "factory";
~~~

Kết quả điển hình khi `autogen` được tự tạo:

~~~text
name      duration   shardGroupDuration   replicaN   default
----      --------   ------------------   --------   -------
autogen   0s         168h0m0s              1          true
~~~

`0s` trong cột duration ở output này biểu thị retention vô hạn; shard group duration 168 giờ tương đương 7 ngày.

### 3.2. DURATION không phải thời điểm xóa chính xác

Không nên hiểu `DURATION 7d` là mỗi point sẽ bị xóa đúng vào giây thứ 7 ngày sau khi ghi. InfluxDB lưu point trong shard groups và retention enforcement xóa **cả shard group**, không xóa từng point độc lập. Do đó dữ liệu có thể tiếp tục query được sau khi đã cũ hơn DURATION, cho tới khi toàn bộ shard group đủ điều kiện bị xóa và service chạy lần kiểm tra tiếp theo.

Phần này rất quan trọng khi đặt kỳ vọng tuân thủ chính sách lưu trữ hoặc ước tính dung lượng đĩa.

## 4. Default RP: nơi ghi và truy vấn khi không nêu policy

Mỗi database có thể có một RP được đánh dấu `DEFAULT`. Khi lệnh ghi hoặc truy vấn không chỉ rõ RP, InfluxDB dùng policy mặc định của database.

Ví dụ:

- `SELECT * FROM "temperature"` đọc measurement trong default RP.
- `SELECT * FROM "raw_7d"."temperature"` đọc measurement `temperature` trong RP `raw_7d`.
- Ghi dữ liệu mà không chỉ rõ RP sẽ đi vào default RP.

Default RP giúp client không cần nhắc lại policy trong mọi request, nhưng cũng là một rủi ro vận hành: đổi default có thể làm các lệnh ghi không qualify bắt đầu ghi sang policy khác.

**Đổi default không di chuyển dữ liệu cũ.** Lệnh `ALTER RETENTION POLICY ... DEFAULT` chỉ thay policy được chọn mặc định cho những thao tác không chỉ rõ RP; dữ liệu hiện có vẫn nằm trong RP cũ.

## 5. Shard group và mối quan hệ với retention

InfluxDB 1.x tổ chức dữ liệu thành shards và shard groups:

- **Shard:** đơn vị dữ liệu lưu trữ cho một tập series trong một khoảng thời gian.
- **Shard group:** nhóm một hoặc nhiều shards thuộc cùng database/RP và bao phủ một time interval.
- **Shard group duration:** độ dài khoảng thời gian mà shard group bao phủ.

Mỗi point được đưa vào shard group theo timestamp. RP quyết định shard group thuộc policy nào và khi nào toàn bộ group đủ cũ để bị xóa.

### 5.1. Mặc định shard group duration

Nếu không cấu hình `SHARD DURATION`, InfluxDB xác định giá trị theo `DURATION` của RP tại thời điểm tạo policy:

| RP DURATION | SHARD GROUP DURATION mặc định |
|---|---:|
| Nhỏ hơn 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Lớn hơn 6 tháng | 7 ngày |

RP `autogen` vô hạn mặc định có shard group duration 7 ngày.

`SHARD DURATION` là một duration hữu hạn; không dùng `INF` cho shard group duration. Giá trị tối thiểu được chấp nhận là `1h`. Nếu cấu hình nhỏ hơn 1 giờ nhưng lớn hơn 0, InfluxDB tự nâng lên 1 giờ; nếu đặt `0s`, server dùng giá trị mặc định theo RP duration.

### 5.2. Retention xóa nguyên shard group

Retention enforcement chỉ xóa shard group khi **toàn bộ khoảng thời gian của group** đã nằm ngoài cửa sổ retention. InfluxDB không cắt một shard group thành phần còn mới và phần đã hết hạn.

Ví dụ:

- RP có `DURATION 1d`.
- Shard group bao phủ 10:00–11:00.
- Sau 24 giờ kể từ 10:00, dữ liệu ở đầu group có thể đã cũ hơn 1 ngày.
- Nhưng group chỉ được xóa khi thời điểm kết thúc 11:00 cũng đã cũ hơn DURATION và retention service thực hiện lần kiểm tra tiếp theo.

Vì vậy dữ liệu cũ nhất có thể còn tồn tại thêm gần một shard group duration, cộng độ trễ của lịch enforcement. Đây là hành vi thiết kế, không phải lỗi retention.

### 5.3. Thời gian enforcement mặc định

Trong InfluxDB 1 OSS, retention service:

- Được bật mặc định (`retention.enabled = true`).
- Kiểm tra enforcement theo chu kỳ mặc định `30m0s`.
- Có thể thay đổi chu kỳ qua `retention.check-interval`.

Ví dụ cấu hình:

~~~toml
[retention]
  enabled = true
  check-interval = "30m0s"
~~~

Environment variables tương ứng:

~~~text
INFLUXDB_RETENTION_ENABLED=true
INFLUXDB_RETENTION_CHECK_INTERVAL=30m0s
~~~

Khi ước lượng thời gian dữ liệu thực sự biến mất, cần tính đến cả DURATION, shard group duration và lịch kiểm tra. Có thể dùng `DURATION + SHARD GROUP DURATION + một chu kỳ check` làm ước lượng bảo thủ cho thời điểm dữ liệu cũ nhất biến mất trong điều kiện bình thường; đây không phải SLA chính xác cho mọi trạng thái shard hoặc workload.

## 6. Chọn shard group duration

Shard group duration là quyết định cân bằng giữa hiệu năng đọc/ghi và khả năng xóa dữ liệu theo lô.

### 6.1. Shard group dài

Ưu điểm:

- Ít shard groups hơn trong cùng một khoảng retention.
- Giảm fixed overhead khi query phải mở nhiều shards.
- Có thể cải thiện compression và hiệu năng ở workload throughput cao.

Đổi lại:

- Dữ liệu hết hạn phải chờ toàn bộ group cũ.
- Xóa dữ liệu và backup increment theo thời gian kém linh hoạt hơn.
- Một shard group có thể chứa nhiều dữ liệu hơn.

### 6.2. Shard group ngắn

Ưu điểm:

- Xóa dữ liệu cũ theo lô nhỏ hơn.
- Backup increment theo khoảng thời gian nhỏ hơn.
- Phù hợp với retention ngắn cần kiểm soát tuổi dữ liệu chặt hơn.

Đổi lại:

- Nhiều shard groups hơn, tăng overhead metadata và iterator.
- Có thể giảm compression efficiency.
- Workload throughput cao có thể chịu thêm chi phí quản lý nhiều shards.

### 6.3. Khuyến nghị tham khảo cho workload lớn

Tài liệu InfluxData đưa ra các gợi ý shard group duration dài hơn cho một số workload throughput cao:

| RP DURATION | SHARD GROUP DURATION tham khảo |
|---|---:|
| Không quá 1 ngày | 6 giờ |
| Trên 1 ngày đến 7 ngày | 1 ngày |
| Trên 7 ngày đến 3 tháng | 7 ngày |
| Trên 3 tháng | 30 ngày |
| Vô hạn | 52 tuần hoặc dài hơn |

Đây là khuyến nghị cho việc tuning, không thay thế default table hoặc benchmark thực tế. Các yếu tố khác cần cân nhắc:

- Shard group nên dài khoảng hai lần time range của các query thường dùng nhất.
- Mỗi shard group nên có trên 100.000 points.
- Mỗi series nên có trên 1.000 points trong một shard group.
- Workload backfill lịch sử cần tránh tạo hàng trăm/hàng nghìn shards cùng lúc.

### 6.4. Backfill dữ liệu lịch sử

Bulk insert dữ liệu cũ trải trên một khoảng thời gian dài có thể tạo rất nhiều shard groups đồng thời, gây overhead ghi và memory. Tài liệu InfluxData khuyến nghị tạm thời dùng shard group duration dài hơn khi backfill; `52w` là một giá trị thường được dùng để giảm số shard groups được tạo.

Sau backfill, cần đánh giá lại policy và shard layout theo workload vận hành bình thường. Không để một giá trị backfill tạm thời trở thành cấu hình lâu dài nếu nó không phù hợp retention/query pattern.

## 7. Tạo Retention Policy bằng InfluxQL

### 7.1. Cú pháp

~~~sql
CREATE RETENTION POLICY <rp_name>
ON <database_name>
DURATION <duration>
REPLICATION <n>
[SHARD DURATION <duration>]
[FUTURE LIMIT <duration>]
[PAST LIMIT <duration>]
[DEFAULT];
~~~

`REPLICATION` xuất hiện trong cú pháp quản lý RP. Với InfluxDB OSS đơn nút, đặt `REPLICATION 1` hoặc bỏ clause này; replication factor không tạo thêm bản sao trong OSS. Với Enterprise, replication factor có tác dụng phân phối bản sao trên các data nodes.

### 7.2. Tạo RP raw 7 ngày và đặt làm mặc định

~~~sql
CREATE RETENTION POLICY "raw_7d"
ON "factory"
DURATION 7d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;
~~~

Lệnh trên:

- Tạo RP `raw_7d` trong database `factory`.
- Giữ dữ liệu trong 7 ngày theo tuổi timestamp.
- Chọn shard group duration 1 ngày.
- Đặt RP làm default cho database.

### 7.3. Tạo RP lưu rollup 52 tuần

~~~sql
CREATE RETENTION POLICY "rollup_52w"
ON "factory"
DURATION 52w
REPLICATION 1
SHARD DURATION 30d;
~~~

Policy này không có `DEFAULT`, nên `raw_7d` vẫn là default. Dữ liệu tổng hợp có thể được ghi rõ vào `rollup_52w` bởi continuous query hoặc client.

### 7.4. Tạo RP cùng lúc tạo database

Có thể tạo database cùng default RP trong một lệnh:

~~~sql
CREATE DATABASE "factory"
WITH
  DURATION 7d
  REPLICATION 1
  SHARD DURATION 1d
  NAME "raw_7d";
~~~

Nếu cấu hình `retention-autocreate` đang bật, cần hiểu rằng database mới có thể tự tạo `autogen`; khi tạo database với RP riêng, hãy xác minh kết quả bằng `SHOW RETENTION POLICIES`.

## 8. Kiểm tra RP bằng SHOW RETENTION POLICIES

Để xem mọi RP trong một database:

~~~sql
SHOW RETENTION POLICIES ON "factory";
~~~

Hoặc chọn database trước:

~~~sql
USE "factory";
SHOW RETENTION POLICIES;
~~~

Các cột kết quả:

| Cột | Ý nghĩa |
|---|---|
| `name` | Tên retention policy |
| `duration` | Thời gian lưu |
| `shardGroupDuration` | Độ dài shard group |
| `replicaN` | Replication factor |
| `default` | `true` nếu đây là RP mặc định |

Ví dụ:

~~~text
name        duration   shardGroupDuration   replicaN   default
----        --------   ------------------   --------   -------
autogen     0s         168h0m0s              1          false
raw_7d      168h       24h0m0s               1          true
rollup_52w  8736h      720h0m0s              1          false
~~~

Để điều tra shard groups hiện có, dùng:

~~~sql
SHOW SHARDS;
~~~

Đối chiếu database, RP, thời gian bắt đầu/kết thúc và trạng thái shard thay vì chỉ nhìn `DURATION` trong metadata.

## 9. Thay đổi Retention Policy bằng ALTER

### 9.1. Cú pháp

~~~sql
ALTER RETENTION POLICY <rp_name>
ON <database_name>
[DURATION <duration>]
[REPLICATION <n>]
[SHARD DURATION <duration>]
[FUTURE LIMIT <duration>]
[PAST LIMIT <duration>]
[DEFAULT];
~~~

Phải chỉ định ít nhất một thuộc tính cần thay đổi.

Ví dụ kéo dài raw retention từ 7 ngày lên 14 ngày:

~~~sql
ALTER RETENTION POLICY "raw_7d"
ON "factory"
DURATION 14d;
~~~

Ví dụ đổi default RP:

~~~sql
ALTER RETENTION POLICY "rollup_52w"
ON "factory"
DEFAULT;
~~~

Ví dụ đổi cả duration và shard group duration:

~~~sql
ALTER RETENTION POLICY "raw_7d"
ON "factory"
DURATION 14d
SHARD DURATION 1d;
~~~

Sau khi ALTER, kiểm tra lại:

~~~sql
SHOW RETENTION POLICIES ON "factory";
SHOW SHARDS;
~~~

### 9.2. Rủi ro khi rút ngắn DURATION

Giả sử:

- RP ban đầu có `DURATION 30d`.
- Shard group duration cũ là `7d`.
- Sau đó đổi `DURATION` xuống `1d`.

Nếu InfluxDB đang ghi vào một shard group cũ dài 7 ngày, nó không thể chia group đó để xóa riêng phần dữ liệu đã quá 1 ngày. Group hiện hành vẫn phải được giữ cho tới khi toàn bộ khoảng thời gian của group nằm ngoài retention window. Sau đó server mới dùng shard groups theo cấu hình ngắn hơn cho các khoảng mới.

Vì vậy, sau khi rút ngắn retention, dữ liệu có thể còn lâu hơn mong đợi. Trước khi đổi `DURATION`, hãy kiểm tra `SHARD DURATION` hiện tại, các shard group đang mở và mốc dữ liệu cũ nhất cần loại bỏ.

### 9.3. Tăng DURATION

Tăng DURATION ngăn các shard groups mới đủ điều kiện bị xóa theo ngưỡng mới, nhưng không thể phục hồi các group đã bị retention enforcement xóa trước đó. Nếu cần giữ dữ liệu dài hơn, phải thay đổi trước khi chúng bị xóa.

## 10. FUTURE LIMIT và PAST LIMIT không phải retention duration

Hai thuộc tính này thường bị nhầm với DURATION:

- `FUTURE LIMIT`: từ chối point có timestamp vượt quá giới hạn tương lai so với `now()`.
- `PAST LIMIT`: từ chối point có timestamp cũ hơn giới hạn quá khứ so với `now()`.

Ví dụ:

~~~sql
CREATE RETENTION POLICY "ingest_window"
ON "factory"
DURATION 30d
REPLICATION 1
FUTURE LIMIT 6h
PAST LIMIT 7d;
~~~

Trong ví dụ, dữ liệu được giữ theo `DURATION 30d`, nhưng write chỉ được chấp nhận nếu timestamp nằm trong cửa sổ ingest từ 7 ngày trước đến 6 giờ sau thời điểm hiện tại. Point ngoài cửa sổ bị từ chối và write request có thể trả partial write error.

`PAST LIMIT` không thay thế retention; nó giới hạn dữ liệu được phép ghi vào. `FUTURE LIMIT` không ngăn query đọc dữ liệu tương lai đã tồn tại từ trước.

## 11. Chọn RP khi truy vấn và ghi dữ liệu

Khi dùng InfluxQL, có thể qualify measurement bằng tên RP:

~~~sql
SELECT
    mean("temperature_c")
FROM "raw_7d"."temperature"
WHERE time >= now() - 1h
GROUP BY time(5m), "site", "device";
~~~

Nếu bỏ RP trong FROM, InfluxDB dùng default RP của database:

~~~sql
SELECT * FROM "temperature" WHERE time >= now() - 1h;
~~~

Điều này cũng có nghĩa một thay đổi default có thể làm query không qualify chuyển sang đọc một RP khác. Trong dashboard và báo cáo quan trọng, nên chỉ rõ RP để tránh phụ thuộc vào default bị thay đổi.

## 12. Thiết kế raw retention và rollup retention

Một mô hình phổ biến là giữ dữ liệu gốc trong thời gian ngắn, đồng thời giữ dữ liệu đã tổng hợp lâu hơn:

| Lớp | Độ phân giải | RP | Ví dụ retention |
|---|---|---|---|
| Raw | 1 giây / 10 giây | `raw_7d` | 7 ngày |
| Rollup | 5 phút / 30 phút | `rollup_52w` | 52 tuần |

Lợi ích:

- Raw data phục vụ điều tra sự cố gần đây.
- Rollup giảm số point phải lưu và truy vấn cho báo cáo dài hạn.
- Retention của hai lớp được điều chỉnh độc lập.

Continuous Query (CQ) trong InfluxDB 1.x có thể ghi dữ liệu tổng hợp sang RP khác. Ví dụ:

~~~sql
CREATE CONTINUOUS QUERY "cq_temperature_5m"
ON "factory"
BEGIN
  SELECT mean("temperature_c") AS "mean_temperature_c"
  INTO "rollup_52w"."temperature_5m"
  FROM "raw_7d"."temperature"
  GROUP BY time(5m), "site", "device"
END;
~~~

Trong clause `INTO`, phải qualify `"retention_policy"."measurement"` nếu đích không phải default RP. CQ chạy định kỳ trên các khoảng dữ liệu gần đây; nếu cần backfill dữ liệu lịch sử, phải có quy trình riêng. Đừng giả định tạo CQ hôm nay sẽ tự tổng hợp toàn bộ dữ liệu cũ.

## 13. REPLICATION: OSS và Enterprise khác nhau

`REPLICATION` là thuộc tính của RP:

- **InfluxDB OSS 1.x:** chạy single node; replication factor không có tác dụng vì chỉ có một bản dữ liệu. Dùng `REPLICATION 1` trong ví dụ OSS.
- **InfluxDB Enterprise 1.x:** replication factor quyết định số bản sao độc lập trên các data nodes. Cần chọn giá trị phù hợp số data nodes và yêu cầu availability.

Replication factor không thay thế backup. Replication bảo vệ khả năng truy cập khi một số data nodes gặp sự cố; nó không bảo vệ trước thao tác `DROP RETENTION POLICY`, xóa nhầm database hoặc lỗi logic đã ghi vào mọi replica.

Khi dùng Enterprise, đọc tài liệu đúng minor version để chọn replication factor và topology; không suy ra hành vi cluster từ ví dụ OSS.

## 14. Xóa Retention Policy bằng DROP

### 14.1. Cú pháp

~~~sql
DROP RETENTION POLICY <rp_name> ON <database_name>;
~~~

Ví dụ:

~~~sql
DROP RETENTION POLICY "raw_7d" ON "factory";
~~~

**Lệnh này xóa vĩnh viễn mọi measurement và dữ liệu nằm trong RP đó.** Đây không phải thao tác chỉ xóa metadata policy hoặc chỉ ngừng ghi. Nếu RP chứa dữ liệu cần giữ, phải backup/export hoặc chuyển dữ liệu sang RP khác trước khi drop.

Trước khi chạy:

1. `SHOW RETENTION POLICIES ON "factory"` để xác nhận đúng tên RP.
2. Xác nhận RP có phải default không; nếu có, chuyển default sang policy khác trước.
3. Kiểm tra CQ, dashboard, client và write path có đang tham chiếu RP đó không.
4. Kiểm tra backup và khả năng restore.
5. Chỉ chạy DROP khi đã xác nhận toàn bộ dữ liệu trong RP có thể bị xóa.

InfluxDB trả empty result khi DROP thành công; nếu RP không tồn tại, server có thể không trả lỗi. Vì vậy cần chạy `SHOW RETENTION POLICIES` sau thao tác để xác nhận trạng thái.

### 14.2. Không nhầm DROP RETENTION POLICY với DELETE

| Lệnh | Phạm vi |
|---|---|
| `DROP RETENTION POLICY` | Xóa toàn bộ measurement và dữ liệu trong một RP |
| `DELETE` | Xóa points theo measurement/time/tag trong phạm vi hỗ trợ; không xóa RP |
| `DROP MEASUREMENT` | Xóa toàn bộ dữ liệu/series của một measurement |
| `DROP DATABASE` | Xóa database cùng toàn bộ dữ liệu, RP và continuous queries |

Chọn lệnh có phạm vi nhỏ nhất đáp ứng yêu cầu. `DROP RETENTION POLICY` là thao tác phá hủy dữ liệu ở cấp policy.

## 15. Cấu hình retention enforcement trong InfluxDB OSS 1.x

Các cấu hình trong `influxdb.conf`:

~~~toml
[meta]
  retention-autocreate = true

[retention]
  enabled = true
  check-interval = "30m0s"
~~~

Ý nghĩa:

| Setting | Default | Vai trò |
|---|---:|---|
| `meta.retention-autocreate` | `true` | Tự tạo `autogen` RP vô hạn và đặt làm default khi tạo database |
| `retention.enabled` | `true` | Bật/tắt retention enforcement |
| `retention.check-interval` | `30m0s` | Chu kỳ kiểm tra RP để loại dữ liệu cũ |

Environment variables:

~~~text
INFLUXDB_META_RETENTION_AUTOCREATE=true
INFLUXDB_RETENTION_ENABLED=true
INFLUXDB_RETENTION_CHECK_INTERVAL=30m0s
~~~

Nếu `retention.enabled=false`, RP vẫn tồn tại trong metadata nhưng service không thực hiện việc evict dữ liệu cũ. Nếu mục tiêu là tự động xóa dữ liệu hết hạn, phải bảo đảm enforcement được bật.

Các default trên được đối chiếu tài liệu InfluxDB OSS v1 hiện hành. Kiểm tra cấu hình thực tế và `influxd config` của binary đang cài trước khi thay đổi.

## 16. Chẩn đoán khi dữ liệu chưa bị xóa

Nếu query vẫn trả dữ liệu cũ hơn DURATION, kiểm tra theo thứ tự:

1. **Đúng database/RP chưa?** Chạy `SHOW RETENTION POLICIES ON "<db>"`; kiểm tra query có qualify RP khác không.
2. **DURATION có thực sự hữu hạn?** `autogen` mặc định là `INF`.
3. **Retention enforcement có bật không?** Kiểm tra `retention.enabled`.
4. **Check interval là bao lâu?** Mặc định 30 phút; có thể chưa tới lần kiểm tra kế tiếp.
5. **Shard group duration là bao nhiêu?** Group phải hết hạn toàn bộ mới bị xóa.
6. **Có đang ghi vào shard group cũ dài hơn không?** Sau khi rút ngắn DURATION, group hiện hành cũ có thể tiếp tục tồn tại tới khi toàn bộ interval hết hạn.
7. **Đang xem dữ liệu backfill không?** Dữ liệu ghi với timestamp cũ có thể rơi vào shard groups lịch sử; cần xem trạng thái group và retention check.
8. **Có nhầm thời gian server không?** DURATION được đánh giá tương đối với thời gian hiện tại của server; clock skew có thể làm tuổi dữ liệu bị tính sai.

Không dùng `DROP SHARD` để ép retention xóa dữ liệu. `DROP SHARD` xóa shard trực tiếp và có thể phá hủy dữ liệu ngoài phạm vi RP mong muốn.

## 17. Bài thực hành: raw 7 ngày, rollup 52 tuần

### Bước 1 — Tạo database và RP

~~~sql
CREATE DATABASE "factory_lab";

CREATE RETENTION POLICY "raw_7d"
ON "factory_lab"
DURATION 7d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;

CREATE RETENTION POLICY "rollup_52w"
ON "factory_lab"
DURATION 52w
REPLICATION 1
SHARD DURATION 30d;
~~~

### Bước 2 — Xác minh metadata

~~~sql
SHOW RETENTION POLICIES ON "factory_lab";
~~~

Kỳ vọng:

- `raw_7d` có duration 7 ngày và `default = true`.
- `rollup_52w` có duration 52 tuần và `default = false`.
- Cả hai policy có shard group duration như đã cấu hình.

### Bước 3 — Ghi dữ liệu raw và truy vấn có chỉ định RP

Sau khi ghi line protocol vào database `factory_lab` và RP `raw_7d`, kiểm tra:

~~~sql
SELECT *
FROM "raw_7d"."temperature"
WHERE time >= now() - 1h
LIMIT 10;
~~~

### Bước 4 — Tạo CQ cho rollup

~~~sql
CREATE CONTINUOUS QUERY "cq_temperature_5m"
ON "factory_lab"
BEGIN
  SELECT mean("temperature_c") AS "mean_temperature_c"
  INTO "rollup_52w"."temperature_5m"
  FROM "raw_7d"."temperature"
  GROUP BY time(5m), "site", "device"
END;
~~~

### Bước 5 — Xác minh cả hai lớp

~~~sql
SHOW RETENTION POLICIES ON "factory_lab";
SHOW CONTINUOUS QUERIES;
~~~

Sau khi CQ đã chạy và ghi rollup:

~~~sql
SELECT *
FROM "rollup_52w"."temperature_5m"
WHERE time >= now() - 1d
LIMIT 20;
~~~

### Bước 6 — Thử phân tích expiry mà không drop dữ liệu

- Ghi nhận DURATION và SHARD DURATION của mỗi RP.
- Quan sát shard group start/end time bằng `SHOW SHARDS`.
- Tính thời điểm toàn bộ shard group nằm ngoài retention window.
- Cộng độ trễ enforcement theo check interval.
- Không rút ngắn DURATION hoặc chạy DROP trong môi trường có dữ liệu thật chỉ để thử bài học.

## 18. Câu hỏi tự đánh giá

1. RP nằm ở cấp nào trong InfluxDB 1.x?  
   **Đáp án:** Cấp database; một database có thể có nhiều RP.

2. `DURATION 7d` có xóa từng point đúng lúc đủ 7 ngày không?  
   **Đáp án:** Không. Retention enforcement xóa toàn bộ shard groups khi cả khoảng thời gian của group đã hết hạn.

3. Vì sao `autogen` có thể làm database lưu dữ liệu vô hạn?  
   **Đáp án:** `autogen` được tạo tự động với DURATION INF và mặc định là policy của database nếu chưa đổi.

4. `SHARD DURATION` ảnh hưởng điều gì?  
   **Đáp án:** Xác định khoảng thời gian của mỗi shard group; ảnh hưởng hiệu năng, số group và độ hạt theo lô của việc xóa dữ liệu.

5. Mặc định retention check interval của OSS v1 là bao lâu?  
   **Đáp án:** 30 phút (`30m0s`).

6. `REPLICATION 1` có ý nghĩa gì trong OSS?  
   **Đáp án:** OSS chạy một node nên replication factor không tạo bản sao; đặt 1 để phù hợp ví dụ OSS.

7. Thay đổi default RP có chuyển dữ liệu cũ sang RP mới không?  
   **Đáp án:** Không. Chỉ thay policy được dùng cho thao tác không chỉ định RP.

8. `PAST LIMIT 7d` có nghĩa giữ dữ liệu 7 ngày không?  
   **Đáp án:** Không. Nó từ chối write có timestamp cũ hơn giới hạn 7 ngày; DURATION mới quyết định thời gian lưu.

9. `DROP RETENTION POLICY` có xóa dữ liệu không?  
   **Đáp án:** Có. Nó xóa vĩnh viễn mọi measurement và dữ liệu nằm trong RP.

10. Vì sao rút ngắn DURATION xuống 1 ngày nhưng dữ liệu cũ hơn một ngày vẫn còn?  
    **Đáp án:** Shard group cũ có thể dài hơn một ngày và chỉ bị xóa khi toàn bộ interval của group đã hết hạn, sau đó retention service mới thực hiện check.

## 19. Checklist vận hành

- [ ] Đã kiểm tra tất cả RP bằng `SHOW RETENTION POLICIES`.
- [ ] Không để `autogen` vô hạn làm default ngoài ý muốn.
- [ ] Đã chọn DURATION theo yêu cầu nghiệp vụ/compliance.
- [ ] Đã chọn SHARD DURATION phù hợp với retention và query ranges.
- [ ] Đã hiểu retention xóa shard groups, không xóa từng point.
- [ ] Đã kiểm tra retention enforcement enabled và check interval.
- [ ] Đã phân biệt default RP với RP được qualify trong query/write.
- [ ] Đã hiểu `PAST LIMIT`/`FUTURE LIMIT` là write acceptance limits.
- [ ] Đã xác định replication factor theo OSS hay Enterprise.
- [ ] Đã kiểm tra CQs và các consumer phụ thuộc RP trước khi thay đổi.
- [ ] Có backup/restore plan trước thao tác destructive.
- [ ] Đã xác minh shard group thực tế bằng `SHOW SHARDS`.
- [ ] Không dùng `DROP SHARD` để thay thế retention enforcement.

## 20. Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
2. [InfluxDB 1 OSS — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/).
3. [InfluxDB 1 OSS — Configure InfluxDB and retention settings](https://docs.influxdata.com/influxdb/v1/administration/config/).
4. [InfluxDB 1 OSS — Glossary: retention policy, duration and replication factor](https://docs.influxdata.com/influxdb/v1/concepts/glossary/).
5. [InfluxDB 1 OSS — Frequently asked questions about retention enforcement](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
6. [InfluxDB 1 OSS — Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/).
7. [InfluxDB Enterprise 1 — Retention policy management](https://docs.influxdata.com/enterprise_influxdb/v1/query_language/manage-database/).
8. [InfluxDB 1 OSS — Explore your schema using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/).

**Điểm chốt:** Trong InfluxDB 1.x, RP thuộc database và quyết định thời gian lưu dữ liệu; shard group duration quyết định độ hạt của việc xóa theo lô. `DURATION` không phải thời điểm xóa chính xác, vì retention service chỉ xóa nguyên shard group sau khi toàn bộ group hết hạn. Luôn kiểm tra default RP, shard duration, enforcement interval và phạm vi dữ liệu trước khi thay đổi hoặc drop policy.
