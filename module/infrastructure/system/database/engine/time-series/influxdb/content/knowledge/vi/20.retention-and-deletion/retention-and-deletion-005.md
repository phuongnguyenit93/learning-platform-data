# Thời điểm hết hạn logic và thời điểm thu hồi dung lượng vật lý

> **Chương:** Lưu giữ và xóa. **Phạm vi:** Phân biệt thời điểm một point vượt quá retention period, thời điểm point không còn được trả về bởi query và thời điểm dữ liệu thực sự được xóa khỏi storage. Bài so sánh InfluxDB 1.x (retention policy và shard group), InfluxDB 2.x OSS (bucket retention và shard group), InfluxDB 3 Core (lọc retention tại query time) và InfluxDB 3 Enterprise (retention ở database/table cùng cơ chế xóa file). Trọng tâm là lập lịch lưu giữ, backfill, dự báo độ trễ xóa và xác minh dung lượng được thu hồi.

## 1. Hết hạn không đồng nghĩa đã giải phóng dung lượng

Một point time series có timestamp 10:00 và được lưu trong hệ thống có retention 30 ngày. Khi thời gian hiện tại vượt qua mốc 30 ngày kể từ timestamp đó, point đã **hết hạn theo chính sách**. Tuy nhiên, có hai câu hỏi khác nhau:

1. Query có còn nhìn thấy point hay không?
2. Các byte chứa point đã được xóa khỏi file/volume/object storage hay chưa?

Hai thời điểm này không nhất thiết trùng nhau. InfluxDB có thể ngừng trả dữ liệu hết hạn trước khi file chứa dữ liệu đó được xóa hoặc viết lại. Điều này đặc biệt rõ trong InfluxDB 3, nơi retention được áp dụng ở query time, và trong TSM 1.x/2.x, nơi retention service xóa theo shard group.

Trong bài này dùng ba khái niệm:

| Khái niệm | Ý nghĩa | Cách xác minh |
|---|---|---|
| **Logical expiry** | Timestamp point đã vượt ngưỡng retention | Tính cutoff từ thời gian hiện tại và retention period |
| **Query invisibility** | Query không còn trả point đó | Chạy query kiểm tra theo time range |
| **Physical reclamation** | File/segment chứa dữ liệu đã được xóa hoặc viết lại và storage thu hồi dung lượng | Đo dung lượng file system, volume hoặc object storage sau khi service hoàn tất |

Một thao tác thay đổi retention thành công không có nghĩa dung lượng được thu hồi ngay trong cùng request. Khi lập kế hoạch capacity, cần tính cả độ trễ enforcement, ranh giới shard/partition, compaction và thời gian cập nhật số liệu storage.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Tính cutoff thời gian từ timestamp và retention period.
- Giải thích vì sao InfluxDB 1.x/2.x có thể giữ dữ liệu quá hạn lâu hơn retention period.
- Tính độ trễ xóa theo shard group duration và enforcement interval.
- Phân biệt semantics retention của TSM 1.x/2.x với InfluxDB 3 Core/Enterprise.
- Hiểu ảnh hưởng của backfill và dữ liệu ghi vào shard cũ.
- Dự báo khi nào query ngừng trả dữ liệu và khi nào storage mới giảm.
- Kiểm tra retention policy/bucket/database, query result và dung lượng storage đúng cách.

## 2. Công thức xác định thời điểm hết hạn logic

### 2.1. Cutoff được tính từ timestamp của point

Retention được xác định dựa trên timestamp của point, không phải thời điểm ứng dụng gửi request hoặc thời điểm server nhận write.

\[
\text{cutoff} = \text{now} - \text{retention period}
\]

Một point có timestamp nhỏ hơn cutoff đã vượt tuổi lưu giữ. Một point có timestamp bằng hoặc lớn hơn cutoff vẫn nằm trong khoảng retention theo cách hiểu thông thường.

Ví dụ:

- Retention period: 30 ngày.
- Thời điểm hiện tại: 2026-12-07 12:00:00 UTC.
- Cutoff: 2026-11-07 12:00:00 UTC.

Point có timestamp 2026-11-07 11:59:59 UTC đã quá hạn; point có timestamp 2026-11-07 12:00:00 UTC nằm đúng ranh giới; point có timestamp sau mốc đó chưa quá hạn.

Khi đối chiếu dữ liệu, luôn chuẩn hóa timezone về UTC. Không dùng thời gian trên máy Telegraf hoặc đồng hồ trình duyệt để thay cho timestamp thực tế mà InfluxDB lưu.

### 2.2. Ingest time và event time có thể khác nhau

Một cảm biến có thể mất mạng 8 giờ rồi gửi bù các point đã lưu cục bộ. Ví dụ:

| Sự kiện | Thời gian |
|---|---|
| Cảm biến đo và gắn timestamp | 2026-10-01 08:00 UTC |
| Telegraf gửi bù sau khi mạng phục hồi | 2026-11-15 08:00 UTC |
| Retention của bucket/database | 30 ngày |

Khi nhận write, point đã có tuổi khoảng 45 ngày. Nó có thể đã vượt retention ngay tại thời điểm được ingest. Không nên giả định “vừa ghi vào thì sẽ được giữ đủ 30 ngày kể từ hôm nay”.

Với InfluxDB 2.x, backfill có thể tạo hoặc ghi vào shard thuộc khoảng thời gian lịch sử; shard đó có thể trở thành hot do write và chưa bị retention service xóa cho đến khi trở lại cold. Với InfluxDB 3, query-time retention filter dựa trên timestamp nên dữ liệu cũ có thể không xuất hiện trong query ngay cả khi vừa được ghi.

### 2.3. Retention không phải cửa sổ trượt theo thời điểm ingest

Retention 30 ngày có nghĩa dữ liệu được giữ theo tuổi của timestamp point. Nó không phải:

- 30 ngày kể từ khi nhận write.
- 30 ngày kể từ lần query gần nhất.
- 30 ngày kể từ lúc database được tạo.
- Một lịch xóa chạy chính xác vào cùng giây timestamp point đạt 30 ngày.

Nếu cần giữ dữ liệu trong 30 ngày kể từ lúc tiếp nhận, ứng dụng phải ghi nhận ingest timestamp riêng và thiết kế quy trình lưu trữ theo ingest time. Retention mặc định của InfluxDB dựa trên timestamp point.

## 3. InfluxDB 1.x: retention policy và shard group

### 3.1. Retention policy điều khiển thời gian giữ dữ liệu

Trong InfluxDB 1.x, retention policy (RP) thuộc một database và xác định:

- DURATION: thời gian giữ point.
- REPLICATION: số bản sao trong InfluxDB Enterprise cluster; với OSS single-node thường dùng 1.
- SHARD DURATION: khoảng thời gian mà mỗi shard group bao phủ.
- DEFAULT: RP mặc định được dùng khi ghi/query không chỉ rõ RP.

Database mới thường có RP tên autogen với retention vô hạn. Hãy kiểm tra RP đang áp dụng trước khi kết luận dữ liệu sẽ tự hết hạn.

Ví dụ tạo RP 30 ngày:

```sql
CREATE RETENTION POLICY "rp_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT
```

Xem RP:

```sql
SHOW RETENTION POLICIES ON "telemetry"
```

Trong InfluxQL 1.x, giá trị INF biểu thị retention vô hạn. Đừng nhầm retention policy vô hạn với một RP có DURATION ngắn nhưng enforcement đang bị tắt.

### 3.2. Retention service xóa shard group, không xóa từng point

InfluxDB 1.x tổ chức dữ liệu trong shard group theo khoảng thời gian. Khi enforcement chạy, engine xóa shard group đã vượt thời hạn RP; nó không cắt bỏ từng point cũ khỏi shard group còn chứa dữ liệu mới hơn.

Ví dụ RP 30 ngày và shard group duration 7 ngày:

- Point đầu shard group có thể vượt 30 ngày trước.
- Shard group vẫn phải được giữ nếu phần cuối khoảng thời gian của group chưa vượt cutoff.
- Khi toàn bộ khoảng thời gian của shard group đã nằm ngoài retention, group mới đủ điều kiện bị xóa.
- Retention service chỉ kiểm tra theo chu kỳ, nên thao tác xóa có thể chờ lần kiểm tra tiếp theo.

Đây là nguyên nhân khiến dữ liệu 30 ngày có thể vẫn còn lâu hơn 30 ngày. Độ trễ tối đa phụ thuộc shard group duration, thời điểm group chạm cutoff và retention check interval.

### 3.3. Enforcement interval trong InfluxDB 1.x

Trong cấu hình InfluxDB OSS 1.x:

- Section cấu hình: [retention].
- enabled mặc định: true.
- check-interval mặc định: 30m0s.
- Environment variable tương ứng: INFLUXDB_RETENTION_CHECK_INTERVAL.

Nếu check interval là 30 phút, shard group vừa đủ điều kiện ngay sau một lần kiểm tra có thể chờ gần 30 phút cho chu kỳ tiếp theo. Nếu enforcement bị tắt, dữ liệu có thể tiếp tục tồn tại dù đã quá hạn.

Để chẩn đoán, kiểm tra cấu hình thực tế của process đang chạy; không chỉ đọc file cấu hình mẫu. Environment variable có thể ghi đè cấu hình file.

### 3.4. Shard group duration quyết định độ hạt của việc thu hồi

Nếu không cấu hình riêng, shard group duration mặc định phụ thuộc DURATION của RP:

| Retention policy duration | Shard group duration mặc định |
|---|---|
| Nhỏ hơn 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Lớn hơn 6 tháng | 7 ngày |

Có thể đặt SHARD DURATION khi tạo hoặc thay đổi RP. Shard group ngắn giúp xóa dữ liệu cũ sát retention hơn, nhưng tạo nhiều shard group và tăng overhead quản lý. Shard group dài giúp gom dữ liệu, nhưng point ở đầu group có thể phải chờ lâu hơn trước khi toàn bộ group đủ điều kiện xóa.

Khi thay đổi DURATION hoặc SHARD DURATION, các shard group đã tạo trước đó không tự được chia lại theo khoảng mới. Vì vậy, thay đổi RP hôm nay không làm mọi shard lịch sử lập tức tuân theo shard duration mới.

## 4. InfluxDB 2.x OSS: bucket retention và cold shard group

### 4.1. Bucket thay cho retention policy trong mô hình v2

InfluxDB 2.x dùng bucket làm đơn vị lưu trữ dữ liệu và cấu hình retention. Một bucket có retention period hữu hạn hoặc vô hạn. Có thể tạo hoặc cập nhật retention bằng UI, CLI hoặc HTTP API.

Ví dụ tạo bucket giữ 30 ngày:

```bash
influx bucket create \
  --name telemetry \
  --retention 30d
```

Ví dụ cập nhật bucket đã có:

```bash
influx bucket update \
  --id BUCKET_ID \
  --retention 7d
```

Thay BUCKET_ID bằng ID thật của bucket. Có thể liệt kê bucket và xem retention/shard group duration:

```bash
influx bucket list
```

Trong API v2, retention được biểu diễn bằng retentionRules, thuộc tính everySeconds xác định thời gian giữ. Giá trị 0 biểu thị retention vô hạn. Trong CLI, retention vô hạn cũng được biểu diễn bằng duration 0, ví dụ 0s. Trong InfluxDB 1.x, dùng INF cho DURATION vô hạn. Đây là semantics khác InfluxDB 3 khi cấu hình 0d.

### 4.2. Retention enforcement service chạy định kỳ

Trong InfluxDB OSS 2.x, retention enforcement service mặc định chạy mỗi 30 phút. Có thể điều chỉnh bằng storage-retention-check-interval.

Service không xóa từng point. Nó xóa shard group khi toàn bộ time range của shard group đã vượt bucket retention period. Vì vậy, point có tuổi lớn hơn retention vẫn có thể query được cho đến khi shard group chứa nó được xóa.

### 4.3. Chỉ cold shard group mới được xóa

InfluxDB 2.x chỉ xóa cold shards. Một shard đang nhận write được xem là hot; khi không còn được ghi, engine compaction shard và chuyển nó sang cold. Backfill dữ liệu vào shard lịch sử có thể làm shard cũ hoạt động lại:

1. Writer gửi dữ liệu timestamp thuộc một shard lịch sử.
2. InfluxDB mở/ghi vào shard cũ; shard có trạng thái hot.
3. Retention service không xóa shard khi nó còn hot.
4. Khi backfill hoàn tất và shard trở lại cold, retention service có thể xóa shard group nếu toàn bộ khoảng thời gian đã hết hạn.

Do đó, backfill có thể làm chậm việc thu hồi vật lý dù bucket retention đã vượt ngưỡng từ trước.

### 4.4. Tính khoảng dữ liệu có thể còn tồn tại

Tài liệu InfluxDB 2.x mô tả khoảng tuổi dữ liệu có thể tồn tại:

- Tối thiểu: retention period.
- Tối đa theo ranh giới shard group: retention period + shard group duration.

Ngoài ra, enforcement chỉ chạy theo chu kỳ; với mặc định 30 phút, còn có thể phải chờ lần kiểm tra tiếp theo. Nếu shard còn hot do backfill, độ trễ có thể kéo dài thêm cho đến khi shard cold.

Ví dụ:

- Bucket retention: 3 ngày.
- Shard group duration: 1 ngày.
- Retention check interval: 30 phút.

Một point nằm ở đầu shard group có thể tồn tại gần 4 ngày trước khi group hoàn toàn vượt cutoff, cộng thêm thời gian chờ chu kỳ enforcement. Không diễn giải 3 ngày là thời điểm byte phải biến mất chính xác.

### 4.5. Shard group duration mặc định trong v2 OSS

| Bucket retention | Shard group duration mặc định |
|---|---|
| Nhỏ hơn 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Lớn hơn 6 tháng | 7 ngày |

Trong OSS, có thể đặt shard group duration riêng khi tạo/cập nhật bucket. Shard group duration phải ngắn hơn retention period. InfluxDB Cloud TSM không dùng tùy chọn shard group duration giống OSS.

## 5. InfluxDB 3 Core: hết hạn logic tại query time

### 5.1. Điểm khác biệt cốt lõi

InfluxDB 3 Core áp dụng database retention period ở thời điểm query. Khi timestamp point đã vượt retention period tính từ now, point bị lọc khỏi kết quả query ngay cả khi dữ liệu vẫn còn trong storage.

Như vậy, có thể có hai trạng thái:

- Query đã không còn thấy point.
- File lưu trữ vẫn chưa được retention enforcement service xóa hoàn toàn.

Điều này khác với InfluxDB 1.x/2.x OSS, nơi dữ liệu quá hạn vẫn có thể query được cho đến khi retention service xóa shard group.

### 5.2. Retention period thuộc database

Trong InfluxDB 3 Core, database có thể có retention period. Nếu không đặt, dữ liệu không hết hạn theo retention.

Ví dụ tạo database giữ 30 ngày:

```bash
influxdb3 create database \
  --retention-period 30d \
  telemetry
```

Đặt retention vô hạn:

```bash
influxdb3 create database \
  --retention-period none \
  telemetry_archive
```

Core hiện yêu cầu retention thực tế tối thiểu 1 giờ. Tài liệu retention liệt kê đơn vị h, d, w, mo và y; không dùng đơn vị phút/giây cho retention period theo tài liệu này.

### 5.3. Giá trị 0 có nghĩa khác với 1.x/2.x

Trong InfluxDB 3 Core, retention period dạng 0d hoặc 0h đánh dấu mọi dữ liệu để bị loại khỏi query ngay. Để retention vô hạn, dùng none.

Trong InfluxDB 1.x/2.x, duration 0 hoặc API everySeconds = 0 biểu thị retention vô hạn. Sao chép cấu hình 0 từ v2 sang v3 có thể khiến ứng dụng vô tình làm toàn bộ dữ liệu trở thành hết hạn logic.

### 5.4. Core không cho đổi retention period sau khi tạo database

Trong InfluxDB 3 Core, retention period chỉ được thiết lập khi tạo database và không thể cập nhật sau đó. Nếu cần retention khác, phải tạo database mới với thời hạn mong muốn rồi migrate dữ liệu.

Không giả định lệnh update database của Enterprise cũng hoạt động với Core. Hãy xác minh edition và CLI version trước khi lên kế hoạch thay đổi retention.

### 5.5. Physical deletion trong Core

Tài liệu Core xác nhận point đã quá hạn không còn queryable nhưng có thể vẫn tồn tại trong storage cho tới khi retention enforcement service xóa hoàn toàn. Trang Core không cam kết một SLA thời gian xóa vật lý cố định trong mọi deployment.

Vì vậy:

- Query-time filter là mốc bảo đảm về khả năng nhìn thấy dữ liệu.
- Dung lượng chỉ giảm khi retention enforcement service đã xử lý storage.
- Không tự suy ra một khoảng chờ cố định nếu tài liệu của build đang chạy không công bố.
- Xác minh bằng storage metrics sau khi service hoàn tất; không lấy kết quả query làm bằng chứng disk đã giảm.

## 6. InfluxDB 3 Enterprise: retention ở database và table

### 6.1. Database retention và table retention

InfluxDB 3 Enterprise hỗ trợ retention ở hai cấp:

- Database retention: thời hạn mặc định cho mọi table trong database.
- Table retention: thời hạn riêng cho một table, ghi đè database retention của table đó.

Ví dụ database giữ 90 ngày, nhưng bảng metrics chỉ giữ 7 ngày:

```bash
influxdb3 create database \
  --retention-period 90d \
  telemetry

influxdb3 create table \
  --tags sensor_id,location \
  --retention-period 7d \
  --database telemetry \
  metrics
```

Dữ liệu trong metrics hết hạn sau 7 ngày; các table khác trong telemetry dùng mặc định 90 ngày nếu không có table retention riêng.

### 6.2. Có thể cập nhật database retention

Enterprise cho phép thay đổi database retention sau khi tạo:

```bash
influxdb3 update database \
  --retention-period 60d \
  telemetry
```

Có thể xóa database retention để trở về vô hạn:

```bash
influxdb3 update database \
  --retention-period none \
  telemetry
```

Theo tài liệu Enterprise hiện hành, table retention chỉ được đặt khi tạo table; chưa hỗ trợ cập nhật table retention sau khi tạo. Khi cả database và table retention cùng tồn tại, table retention có quyền ưu tiên đối với table đó.

### 6.3. Physical deletion của Enterprise

Retention enforcement service chạy định kỳ và thực hiện:

1. Xác định dữ liệu đã quá retention.
2. Xóa vĩnh viễn Parquet files chỉ chứa dữ liệu đã hết hạn.
3. Với file có cả dữ liệu hết hạn và dữ liệu còn hiệu lực, hệ thống có thể compact và rewrite file để loại phần đã hết hạn.

Thời điểm thu hồi vật lý phụ thuộc:

- Lịch chạy retention enforcement service.
- Chiến lược compaction của deployment.
- Tỷ lệ dữ liệu hết hạn so với dữ liệu còn hiệu lực trong Parquet file.

Ngay cả khi query-time filter đã loại point khỏi kết quả, file chứa point vẫn có thể tồn tại tạm thời. Khi file có cả dữ liệu mới và cũ, hệ thống cần rewrite phần còn hiệu lực trước khi có thể loại phần đã hết hạn khỏi storage.

## 7. So sánh thời điểm query ngừng thấy dữ liệu và storage được thu hồi

| Phiên bản | Cơ chế retention | Khi nào point hết hạn không còn queryable? | Đơn vị xóa vật lý | Yếu tố làm chậm thu hồi |
|---|---|---|---|---|
| InfluxDB 1.x OSS | Retention policy | Sau khi retention service xóa shard group chứa point | Shard group | Check interval, shard group duration, cấu hình enforcement |
| InfluxDB 2.x OSS | Bucket retention | Sau khi retention service xóa shard group chứa point | Cold shard group | Check interval, shard group duration, backfill làm shard hot |
| InfluxDB 3 Core | Database retention | Ngay ở query time khi timestamp vượt cutoff | Retention enforcement service xóa dữ liệu storage | Lịch xử lý vật lý; Core docs không nêu SLA cố định |
| InfluxDB 3 Enterprise | Database/table retention | Ngay ở query time khi timestamp vượt retention áp dụng | Parquet file; file hỗn hợp có thể phải compact/rewrite | Enforcement schedule, compaction strategy, tỷ lệ file expired/mixed |

**Đừng so sánh trực tiếp thời điểm hết hạn logic của v3 với thời điểm xóa shard của v2.** Trong v2, point quá hạn có thể vẫn được query cho đến khi cả shard group bị xóa; trong v3, point bị lọc ngay ở query time.

## 8. Ví dụ tính độ trễ thu hồi dung lượng

### 8.1. InfluxDB 2.x với retention 3 ngày

Giả sử:

- Retention period: 3 ngày.
- Shard group duration: 1 ngày.
- Retention check interval: 30 phút.
- Point nằm gần đầu shard group.

Khi point đạt tuổi 3 ngày, cutoff vừa vượt timestamp point. Nhưng shard group vẫn chứa timestamp đến cuối ngày đó. Engine chỉ xóa khi toàn bộ khoảng thời gian của shard group đã nằm ngoài cutoff. Vì vậy point có thể còn trong group thêm gần 1 ngày; sau đó còn chờ chu kỳ retention service tiếp theo.

Độ trễ dự kiến ở trường hợp sát biên:

\[
\text{tuổi trước khi group đủ điều kiện} \approx 3d + 1d
\]

Sau đó cộng thêm thời gian chờ lần kiểm tra tiếp theo, tối đa gần 30 phút theo cấu hình mặc định, nếu shard đã cold.

### 8.2. InfluxDB 1.x với retention 30 ngày

Giả sử RP 30 ngày, shard group duration 7 ngày và check interval 30 phút. Point ở đầu group có thể phải chờ gần 7 ngày sau khi đạt tuổi 30 ngày để toàn bộ group vượt cutoff, rồi chờ retention check. Đây là lý do chọn shard group duration là một quyết định ảnh hưởng cả hiệu năng và độ trễ thu hồi.

Nếu giảm RP xuống 2 ngày nhưng các shard group đã được tạo với duration 7 ngày, các group cũ không tự chia thành group 1 giờ hoặc 1 ngày. Cần kiểm tra shard group hiện có thay vì chỉ nhìn giá trị RP mới.

### 8.3. InfluxDB 3 Core

Với retention 7 ngày, một point có timestamp cũ hơn cutoff sẽ không được query trả về ngay sau khi vượt mốc. Tuy nhiên, dung lượng file chứa point không nhất thiết giảm tại đúng thời điểm đó. Core docs không đưa ra công thức kiểu retention + shard group duration cho physical deletion; không áp dụng công thức của TSM 1.x/2.x cho v3.

### 8.4. InfluxDB 3 Enterprise với file hỗn hợp

Một Parquet file có thể chứa dữ liệu của nhiều khoảng thời gian. Nếu một phần đã hết hạn nhưng phần khác vẫn còn hạn:

- Query bỏ phần hết hạn.
- Retention service không thể xóa nguyên file nếu file còn dữ liệu hợp lệ.
- Compaction/rewrite có thể cần tạo file mới chứa phần còn hạn.
- Chỉ sau khi file cũ không còn được sử dụng, storage mới thu hồi dung lượng tương ứng.

Tỷ lệ dữ liệu hết hạn trong file và chiến lược compaction ảnh hưởng thời gian và lượng dung lượng được giải phóng.

## 9. Những tình huống khiến dữ liệu quá hạn vẫn còn trên storage

### 9.1. Enforcement interval chưa tới

Nếu retention service chạy mỗi 30 phút, dữ liệu vừa đủ điều kiện ngay sau lần kiểm tra có thể chờ gần 30 phút. Đây là độ trễ lịch chạy, không phải lỗi dữ liệu.

### 9.2. Shard group còn chứa dữ liệu chưa hết hạn

Trong TSM 1.x/2.x, retention xóa theo group. Chỉ một phần của group vượt cutoff thì cả group vẫn phải được giữ.

### 9.3. Shard đang hot do backfill

Trong InfluxDB 2.x, retention service chỉ xóa cold shard group. Một đợt backfill vào thời gian cũ có thể làm shard hoạt động trở lại; cần đợi shard cold trước khi retention service xóa group.

### 9.4. File storage chứa cả dữ liệu cũ và mới

Trong InfluxDB 3 Enterprise, file chỉ được xóa nguyên vẹn nếu toàn bộ dữ liệu trong file đã hết hạn. File hỗn hợp có thể cần compaction/rewrite.

### 9.5. Retention enforcement bị tắt hoặc cấu hình sai

Với InfluxDB 1.x, [retention].enabled mặc định true nhưng có thể bị đặt false. Trong 1.x/2.x, check interval quá dài làm chậm enforcement. Hãy kiểm tra cấu hình hiệu lực và log thay vì chỉ nhìn cấu hình mong muốn.

### 9.6. Đang đo sai nơi lưu trữ

Query result, kích thước thư mục data, WAL, cache, log, backup, snapshot và object storage là các chỉ số khác nhau. Một database hết hạn không có nghĩa toàn bộ volume phải giảm ngay; volume còn có thể chứa dữ liệu khác hoặc file tạm trong lúc rewrite.

## 10. Thay đổi retention period và tác động tới dữ liệu hiện có

### 10.1. Rút ngắn retention

Khi rút ngắn thời hạn:

- InfluxDB 1.x/2.x: các shard group cũ có thể đủ điều kiện trong lần enforcement tiếp theo, nhưng group duration và trạng thái hot/cold vẫn chi phối thời điểm xóa.
- InfluxDB 3 Core: query-time cutoff thay đổi theo retention mới chỉ khi cấu hình được phép thay đổi; Core không cho cập nhật retention sau tạo database.
- InfluxDB 3 Enterprise: cập nhật database retention làm thay đổi cutoff ở query time; file vật lý được dọn sau theo retention service.

Không coi việc đổi cấu hình là thao tác khôi phục hoặc backup. Rút ngắn retention có thể làm dữ liệu không còn truy cập được và sau đó bị xóa vật lý.

### 10.2. Kéo dài retention

Kéo dài retention không thể khôi phục dữ liệu đã bị xóa vật lý:

- Với TSM 1.x/2.x, shard group đã bị xóa không tự xuất hiện lại.
- Với InfluxDB 3, dữ liệu đã bị retention service xóa khỏi storage không thể được query lại nếu không có backup hoặc bản sao khác.
- Dữ liệu quá hạn nhưng chưa bị xóa vật lý có thể còn trong storage; không dựa vào trạng thái này như một cơ chế lưu trữ dự phòng.

### 10.3. Khả năng thay đổi theo version

| Phiên bản | Có đổi retention sau tạo không? | Lưu ý |
|---|---|---|
| InfluxDB 1.x | Có, bằng ALTER RETENTION POLICY | Shard group cũ giữ khoảng thời gian đã tạo |
| InfluxDB 2.x OSS | Có, bằng update bucket | Retention enforcement và shard group duration vẫn áp dụng |
| InfluxDB 3 Core | Không | Chỉ đặt khi tạo database; muốn đổi phải tạo DB mới và migrate |
| InfluxDB 3 Enterprise | Có thể cập nhật database retention | Table retention hiện chỉ đặt lúc tạo table |

## 11. Quy trình xác minh hết hạn và thu hồi vật lý

### Bước 1 — Xác định đúng version và đơn vị lưu trữ

Ghi rõ:

- InfluxDB 1.x: database, retention policy, shard group duration.
- InfluxDB 2.x OSS: bucket, retention period, shard group duration.
- InfluxDB 3 Core: database retention period.
- InfluxDB 3 Enterprise: database retention và table retention nếu có.

Không dùng thuật ngữ bucket của v2 để mô tả cấu hình RP trong v1, hoặc dùng semantics của v1/v2 cho database retention v3.

### Bước 2 — Tính cutoff

Ghi lại thời điểm hiện tại UTC, retention period và cutoff. Với dữ liệu backfill, dùng timestamp trong point chứ không dùng thời gian ingest.

### Bước 3 — Xác minh query visibility

Chạy query theo khoảng thời gian chứa point đã hết hạn. Trong v1/v2, kết quả có thể còn dữ liệu cho đến khi retention service xóa shard group; trong v3, point vượt cutoff phải bị lọc ở query time.

### Bước 4 — Kiểm tra lịch enforcement

- InfluxDB 1.x: kiểm tra [retention].enabled và [retention].check-interval.
- InfluxDB 2.x OSS: kiểm tra storage-retention-check-interval và trạng thái hot/cold của shard.
- InfluxDB 3 Core/Enterprise: tham khảo retention enforcement service của đúng edition/build; không tự giả định chu kỳ 30 phút của v2.

### Bước 5 — Đợi physical deletion/compaction

Với 1.x/2.x, theo dõi việc xóa shard group. Với Enterprise v3, theo dõi retention service và compaction/rewrite Parquet. Với Core, xác minh sau khi retention service đã hoàn tất theo hành vi của build đang chạy.

### Bước 6 — Xác minh storage metrics

Đối chiếu:

- Dung lượng filesystem/volume trước và sau.
- Số lượng/kích thước file storage nếu công cụ vận hành hỗ trợ.
- Dung lượng object storage nếu deployment dùng object storage.
- WAL/cache/compaction temporary files.
- Dung lượng của các database/table khác trên cùng volume.

Chỉ báo cáo “đã thu hồi dung lượng” khi chỉ số storage thực tế xác nhận. Query không trả dữ liệu chỉ xác nhận logical/query expiry.

## 12. Lab: dự báo retention trong InfluxDB 2.x OSS

Lab này mô phỏng tính thời điểm group đủ điều kiện; không yêu cầu chờ dữ liệu thật hết hạn.

### 12.1. Cấu hình giả định

Tạo bucket thử nghiệm với:

- Retention: 3 ngày.
- Shard group duration: 1 ngày.

Ví dụ CLI OSS:

```bash
influx bucket create \
  --name retention-lab \
  --retention 3d \
  --shard-group-duration 1d
```

Kiểm tra:

```bash
influx bucket list
```

Nếu đang dùng Cloud hoặc một build không hỗ trợ cấu hình shard group duration, bỏ tùy chọn này và dùng duration do dịch vụ quản lý.

### 12.2. Tính mốc point hết hạn và mốc group đủ điều kiện

Giả sử shard group bao phủ:

- Start: 2026-12-01 00:00 UTC.
- End: 2026-12-02 00:00 UTC.
- Retention: 3 ngày.

Point ở đầu group đạt tuổi 3 ngày vào 2026-12-04 00:00 UTC. Tuy nhiên, toàn bộ group chỉ nằm ngoài cutoff khi cutoff đạt tới cuối khoảng group, xấp xỉ 2026-12-05 00:00 UTC. Sau đó retention service còn phải chạy lần kiểm tra tiếp theo; mặc định có thể chờ tối đa gần 30 phút nếu shard đã cold.

### 12.3. Backfill và trạng thái hot

Giả sử ghi thêm một point timestamp 2026-12-01 12:00 UTC vào shard group cũ sau khi retention cutoff đã vượt qua. Trong InfluxDB 2.x, backfill có thể làm shard cũ hot. Retention service chỉ xóa cold shard group, vì vậy phải đợi shard trở lại cold trước khi group bị xóa.

### 12.4. Kết luận từ lab

Không có một timestamp duy nhất áp dụng cho cả ba việc:

1. Point vượt retention.
2. Query không còn trả point.
3. Shard group/file được xóa và storage thu hồi.

Ở InfluxDB 2.x, hai mốc sau phụ thuộc group boundary, cold state và retention check. Hãy đưa các yếu tố này vào SLA lưu trữ.

## 13. Lab: phân biệt query expiry và physical deletion trong InfluxDB 3 Core

Lab này minh họa query-time filter. Dùng database riêng; không thay đổi database production.

### 13.1. Tạo database có retention một giờ

```bash
influxdb3 create database \
  --retention-period 1h \
  retention_lab_v3
```

Core không cho cập nhật retention period sau khi tạo database. Chọn đúng thời hạn ngay từ đầu.

### 13.2. Ghi một point có timestamp cũ hơn cutoff

Ghi point vào table thử nghiệm với timestamp cũ hơn một giờ bằng line protocol hoặc write API. Ví dụ một point có event timestamp 2 giờ trước. Vì timestamp đã quá retention, query không nên trả point đó dù write request vừa được gửi.

### 13.3. Đối chiếu query

Chạy query theo time range bao gồm timestamp cũ. Nếu point không xuất hiện, điều đó chứng minh query-time retention filter đã áp dụng. Nó không chứng minh file vật lý đã bị xóa khỏi storage ngay lúc đó.

### 13.4. Theo dõi physical reclamation

Theo dõi retention enforcement service và dung lượng storage qua công cụ vận hành của instance. Không có cam kết rằng dung lượng giảm ngay cùng lúc query bắt đầu lọc point. Không tự xóa file nội bộ để tạo kết quả lab.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Dữ liệu cũ hơn retention vẫn query được ở v2 | Retention service chưa chạy hoặc shard group chưa hoàn toàn quá hạn | Kiểm tra check interval, group duration và shard cold |
| Dữ liệu quá hạn còn lâu hơn dự kiến | Shard group duration dài | Tính lại retention + group duration + enforcement delay |
| Backfill cũ không bị xóa | Shard cũ đang hot | Đợi shard cold rồi kiểm tra enforcement |
| Query v3 không trả point nhưng disk không giảm | Query-time filter đã áp dụng, physical cleanup chưa xong | Theo dõi retention service và storage metrics |
| InfluxDB 3 Core không cho đổi retention | Core retention immutable sau khi tạo database | Tạo database mới và migrate theo quy trình |
| 0d vô tình làm mọi dữ liệu biến mất khỏi query trong v3 | Đã dùng semantics 0 của v1/v2 | Dùng none cho infinite retention trong v3 |
| Table v3 Enterprise có thời hạn khác database | Table retention override database retention | Kiểm tra retention cấp table |
| Disk không giảm dù file đã xóa | Đang xem volume có dữ liệu khác, file tạm hoặc metric chưa cập nhật | Kiểm tra đúng data path/volume/object storage |
| Thay RP nhưng shard cũ vẫn có group duration lớn | Group cũ không được chia lại | Kiểm tra shard group hiện hữu và lập kế hoạch theo dữ liệu cũ |

## 15. Bài tập củng cố

### Bài 1 — Tính cutoff

Thời gian hiện tại là 2026-12-07 12:00 UTC, retention 7 ngày. Cutoff là khi nào?

**Đáp án:** 2026-11-30 12:00 UTC. Point có timestamp trước cutoff đã vượt tuổi retention.

### Bài 2 — Retention 3 ngày và shard group 1 ngày

Vì sao point ở đầu shard group có thể còn trên đĩa gần 4 ngày thay vì đúng 3 ngày?

**Đáp án:** Retention service xóa toàn bộ shard group. Nó phải đợi đến khi cả khoảng thời gian group vượt cutoff; group duration có thể thêm gần một ngày, rồi còn chờ chu kỳ enforcement.

### Bài 3 — Backfill trên InfluxDB 2.x

Một point cũ hơn retention vừa được ghi vào shard lịch sử. Vì sao retention service có thể chưa xóa group?

**Đáp án:** Backfill có thể làm shard trở lại hot. InfluxDB 2.x chỉ xóa cold shard group.

### Bài 4 — Query expiry của v3

Trong InfluxDB 3 Core, point đã quá retention không xuất hiện trong query nhưng file storage vẫn còn. Đây có phải lỗi retention không?

**Đáp án:** Không nhất thiết. Core lọc dữ liệu ngay ở query time; physical deletion do retention enforcement service thực hiện sau.

### Bài 5 — Giá trị 0

Một cấu hình dùng 0d để biểu thị retention vô hạn trong v2. Có thể sao chép sang v3 Core không?

**Đáp án:** Không. Trong v3, 0d đánh dấu tất cả dữ liệu hết hạn logic; dùng none cho retention vô hạn.

### Bài 6 — Thay đổi retention ở Core

Bạn cần đổi database Core từ 30 ngày thành 90 ngày. Có thể gọi update database không?

**Đáp án:** Không. Core chỉ cho đặt retention khi tạo database. Cần tạo database mới và migrate dữ liệu.

### Bài 7 — Retention cấp table trong Enterprise

Database có retention 90 ngày, table metrics có retention 7 ngày. Metrics hết hạn sau bao lâu?

**Đáp án:** 7 ngày vì table retention ghi đè database retention cho table đó.

### Bài 8 — Query không thấy có đồng nghĩa đã giải phóng disk?

Một dashboard không còn thấy dữ liệu cũ. Có thể kết luận dung lượng vật lý đã được thu hồi không?

**Đáp án:** Không. Cần kiểm tra retention service/compaction và đo storage thực tế.

## 16. Checklist thiết kế và vận hành retention

- [ ] Đã xác định version và edition chính xác.
- [ ] Đã xác định đơn vị lưu trữ: RP/database, bucket, database hoặc table.
- [ ] Retention được tính từ timestamp point, không phải ingest time.
- [ ] Đã tính cutoff bằng UTC.
- [ ] Với InfluxDB 1.x/2.x, đã kiểm tra shard group duration.
- [ ] Với InfluxDB 1.x, đã kiểm tra retention enabled và check interval.
- [ ] Với InfluxDB 2.x, đã kiểm tra retention check interval và trạng thái hot/cold khi backfill.
- [ ] Với InfluxDB 3 Core, đã dùng none cho retention vô hạn và nhớ retention immutable.
- [ ] Với InfluxDB 3 Enterprise, đã kiểm tra table retention có override database retention không.
- [ ] Đã tách logical expiry, query invisibility và physical reclamation trong SLA.
- [ ] Đã tính thời gian chờ enforcement/compaction phù hợp version.
- [ ] Đã kiểm tra query result sau cutoff.
- [ ] Đã kiểm tra file system/object storage metrics trước khi kết luận disk đã giảm.
- [ ] Đã dự phòng dung lượng trong lúc compaction/rewrite.
- [ ] Không tự xóa file TSM, Parquet, WAL hoặc file nội bộ.

## 17. Ghi nhớ và tài liệu tham khảo

- Retention được tính theo timestamp point. Ingest time muộn không làm point lịch sử trở thành dữ liệu mới.
- InfluxDB 1.x/2.x OSS xóa theo shard group, không xóa từng point. Dữ liệu quá hạn có thể vẫn queryable cho đến khi retention service xóa group.
- Trong InfluxDB 2.x, shard group phải hoàn toàn vượt cutoff và phải cold trước khi bị xóa. Backfill có thể làm chậm quá trình.
- InfluxDB 3 Core/Enterprise lọc dữ liệu hết hạn ngay tại query time; physical deletion diễn ra sau.
- InfluxDB 3 Enterprise xóa Parquet file đã hết hạn hoàn toàn và có thể compact/rewrite file hỗn hợp.
- Ở v2, độ trễ có thể gần retention + shard group duration + thời gian chờ enforcement. Ở v3 không áp dụng công thức shard group này.
- InfluxDB 1.x dùng INF cho retention vô hạn; InfluxDB 2.x dùng 0/0s; InfluxDB 3 dùng none. Trong InfluxDB 3, 0d/0h đánh dấu dữ liệu hết hạn ngay.
- Query không trả dữ liệu không chứng minh storage đã thu hồi dung lượng. Chỉ xác nhận physical reclamation bằng metrics của file system/volume/object storage.

Tài liệu chính thức:

1. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/) — retention enforcement, enabled và check interval.
2. [InfluxDB 1 OSS — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/) — shard group duration và tradeoff giữa hiệu năng với độ hạt xóa.
3. [InfluxDB 1 OSS — Database management](https://docs.influxdata.com/influxdb/v1/query_language/database_management/) — tạo và thay đổi retention policy.
4. [InfluxDB 2 OSS — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — bucket retention, enforcement interval, shard group và thời điểm xóa.
5. [InfluxDB 2 OSS — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/) — hot/cold shard, backfill, compaction và shard deletion.
6. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — query-time expiry, duration, zero/infinite retention và giới hạn Core.
7. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — database/table retention, precedence, Parquet deletion và rewrite.
