# Shard, shard group và quan hệ với retention policy hoặc bucket

> **Chương: Bộ máy TSM (1.x/2.x).** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, giúp người học nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện. Bài này tập trung vào cách InfluxDB OSS 1.x và 2.x phân vùng dữ liệu trên đĩa bằng **shard** và **shard group**, đồng thời giải thích shard group gắn với **retention policy (RP)** trong 1.x hoặc **bucket** trong 2.x như thế nào. Trọng tâm là hiểu đường đi của một point theo timestamp, thời điểm dữ liệu hết hạn, cách kiểm tra cấu trúc shard và cách chọn shard group duration phù hợp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt database, retention policy, bucket, shard group và shard.
2. Giải thích vì sao shard group được phân chia theo khoảng thời gian và thuộc về một RP/bucket cụ thể.
3. Mô tả cách timestamp của point quyết định shard group nhận dữ liệu.
4. Phân biệt shard group duration với retention duration và chu kỳ lấy mẫu của ứng dụng.
5. Hiểu shard chứa series và các TSM files; shard group là lớp tổ chức một hay nhiều shard cùng khoảng thời gian.
6. Giải thích quan hệ giữa RP trong InfluxDB 1.x và bucket trong InfluxDB 2.x.
7. Biết các shard group duration mặc định theo retention period và cách cấu hình riêng trên các phiên bản hỗ trợ.
8. Dùng InfluxQL hoặc CLI để kiểm tra RP, shard, shard group và bucket.
9. Dự đoán vì sao dữ liệu có thể còn truy vấn được sau thời điểm retention đã hết.
10. Đánh giá trade-off giữa shard group ngắn và dài khi thiết kế retention, query và backfill.

## 2. Bức tranh tổng thể: dữ liệu được chia theo thời gian

InfluxDB OSS 1.x/2.x dùng TSM engine để lưu dữ liệu time-series. Khi ghi point, InfluxDB xác định database/retention policy hoặc bucket đích, rồi dựa vào timestamp để đưa point vào shard group bao phủ khoảng thời gian đó. Shard group chứa các shard; shard lưu dữ liệu của các series trong khoảng thời gian tương ứng dưới dạng TSM files.

Mô hình khái quát:

```mermaid
flowchart TD
    D["Database (InfluxDB 1.x)"] --> RP["Retention policy"]
    B["Bucket (InfluxDB 2.x)"] --> SG
    RP --> SG["Shard group<br/>một khoảng thời gian"]
    SG --> S1["Shard 1"]
    SG --> S2["Shard 2<br/>(Enterprise cluster có thể có nhiều shard)"]
    S1 --> F1["TSM files"]
    S2 --> F2["TSM files"]
    F1 --> P["Series và points<br/>có timestamp thuộc khoảng của group"]
    F2 --> P
```

Có thể nhớ mối quan hệ theo thứ tự:

- **Retention policy hoặc bucket:** xác định phạm vi dữ liệu và chính sách giữ dữ liệu.
- **Shard group:** chia phạm vi dữ liệu đó thành các khoảng thời gian.
- **Shard:** vùng lưu trữ dữ liệu của các series thuộc một shard group.
- **TSM files:** các file dữ liệu đã mã hóa/nén bên trong shard.

Không nhầm shard group với measurement, series hay một khoảng lấy mẫu. Shard group là đơn vị phân vùng lưu trữ theo thời gian; nó không quyết định cảm biến phải gửi dữ liệu mỗi giây hay mỗi phút.

## 3. Định nghĩa chính xác từng thành phần

### 3.1. Database và retention policy trong InfluxDB 1.x

Trong InfluxDB 1.x, database chứa các retention policy. Mỗi RP mô tả:

- `DURATION`: dữ liệu được giữ trong bao lâu.
- `REPLICATION`: số bản sao độc lập trong cluster Enterprise.
- `SHARD DURATION`: độ dài khoảng thời gian mà mỗi shard group bao phủ.

Một database có thể có nhiều RP, ví dụ:

| Database | Retention policy | Retention duration | Mục đích |
|---|---|---:|---|
| observability | `realtime` | 7 ngày | Metrics chi tiết phục vụ điều tra gần thời gian thực |
| observability | `longterm` | 365 ngày | Dữ liệu lưu lâu để phân tích xu hướng |
| observability | `autogen` | Vô hạn | RP mặc định được tạo tự động trong cấu hình mặc định |

Một measurement có thể được ghi vào RP khác nhau trong cùng database. Vì vậy, tên đầy đủ khi truy vấn InfluxQL có thể là:

```sql
SELECT mean("usage_idle")
FROM "observability"."realtime"."cpu"
WHERE time >= now() - 1h
```

Nếu không chỉ rõ RP trong câu lệnh ghi hoặc truy vấn, InfluxDB dùng RP mặc định của database. Do đó, thay đổi RP mặc định có thể làm dữ liệu mới được ghi vào nơi khác dù measurement và tag set không đổi.

### 3.2. Bucket trong InfluxDB 2.x

InfluxDB 2.x thay mô hình database + RP bằng **bucket** làm đơn vị lưu trữ dữ liệu gắn với một organization. Bucket có:

- Tên và organization sở hữu.
- Retention period, có thể hữu hạn hoặc vô hạn.
- Shard group duration do InfluxDB tự chọn theo retention period; InfluxDB OSS có thể cấu hình duration tùy chỉnh.

Một bucket có thể chứa nhiều measurement và series. Bucket vừa là phạm vi dữ liệu để đọc/ghi, vừa là nơi gắn chính sách retention.

| Mô hình InfluxDB 1.x | Mô hình InfluxDB 2.x |
|---|---|
| Database | Không còn là container dữ liệu native tương ứng trong mô hình bucket |
| Retention policy | Retention period được cấu hình trên bucket |
| Database + RP | Bucket |
| Measurement | Measurement trong bucket |
| Shard group thuộc RP | Shard group thuộc bucket |

Bucket không phải là một shard. Bucket có thể chứa nhiều shard group theo thời gian; mỗi shard group chứa shard tương ứng với khoảng thời gian của nó.

### 3.3. Shard group

Shard group là container logic cho các shard có dữ liệu thuộc cùng một khoảng thời gian và cùng RP/bucket.

Các đặc điểm quan trọng:

- Mỗi shard group có thời điểm bắt đầu và kết thúc.
- Một point được định tuyến vào group có khoảng thời gian bao phủ timestamp của point.
- Mỗi RP/bucket có thể có nhiều shard group kế tiếp nhau theo thời gian.
- Một shard group chỉ thuộc về một RP/bucket.
- Shard group duration quyết định độ dài khoảng thời gian và tần suất hình thành group mới.

Ví dụ RP giữ 30 ngày, shard group duration là 1 ngày. Trong vùng dữ liệu đang được giữ có thể tồn tại khoảng 30 shard group theo các ngày khác nhau, cộng thêm group đang hoạt động hoặc group chờ đến kỳ retention enforcement.

### 3.4. Shard

Shard là đơn vị lưu trữ dữ liệu cho một tập series trong một shard group. Một shard:

- Chỉ thuộc về một shard group.
- Chứa các series có point timestamp nằm trong khoảng của group.
- Chứa một hoặc nhiều TSM files trên đĩa.
- Có thể được ghi, compact và xóa theo vòng đời của shard group.

Trong InfluxDB OSS, một shard group thường chỉ chứa một shard. Trong InfluxDB Enterprise 1.x cluster, một shard group có thể chứa nhiều shard được phân phối trên các data node. Đây là khác biệt kiến trúc quan trọng: không nên lấy mô hình phân phối shard của Enterprise cluster để suy luận rằng một instance OSS đơn nút có nhiều shard replica.

## 4. Shard group duration khác retention duration

Hai thông số thường bị nhầm:

| Thuộc tính | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Retention duration | Giữ dữ liệu trong bao lâu? | 30 ngày |
| Shard group duration | Mỗi group bao phủ khoảng thời gian bao lâu? | 1 ngày |

Retention duration là chính sách vòng đời dữ liệu. Shard group duration là cách phân vùng vật lý/logical theo thời gian.

Ví dụ:

- Bucket/RP giữ dữ liệu 30 ngày.
- Shard group duration là 1 ngày.
- Mỗi group chứa các point có timestamp thuộc một ngày tương ứng.
- Khi dữ liệu hết hạn, InfluxDB xem xét xóa cả group khi toàn bộ khoảng thời gian của group đã nằm ngoài retention period.

Shard group duration **không** có nghĩa dữ liệu bị xóa sau một ngày. Nó cũng không phải chu kỳ Telegraf thu thập metric.

## 5. Shard group duration mặc định

Nếu không cấu hình riêng, InfluxDB chọn shard group duration theo retention period. Bảng dưới áp dụng cho InfluxDB OSS 1.x và OSS 2.x theo tài liệu chính thức:

| Retention duration | Shard group duration mặc định |
|---|---:|
| Nhỏ hơn 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Lớn hơn 6 tháng | 7 ngày |

Một số điểm cần chú ý:

- RP `autogen` mặc định trong InfluxDB 1.x có retention vô hạn và shard group duration 7 ngày.
- Nếu retention period là 30 ngày, duration mặc định là 1 ngày.
- Nếu retention period là 12 giờ, duration mặc định là 1 giờ.
- Nếu retention period lớn hơn 6 tháng hoặc vô hạn, duration mặc định là 7 ngày.
- Đây là giá trị mặc định; InfluxDB OSS 1.x cho phép cấu hình `SHARD DURATION` trên RP, và InfluxDB OSS 2.x cho phép cấu hình shard group duration của bucket qua CLI/API.

Trong InfluxDB 1.x, shard group duration được xác định theo retention duration tại thời điểm tạo RP nếu không truyền giá trị tùy chỉnh. Trong InfluxDB 2.x, duration được xác định theo retention period của bucket, hoặc lấy giá trị custom đã cấu hình trên OSS.

## 6. Point được đưa vào shard group như thế nào?

Giả sử database `observability` có RP `realtime` với shard group duration 1 ngày. Các point của measurement `cpu` có timestamp:

| Point | Timestamp UTC | Shard group |
|---|---|---|
| A | 2026-12-06 23:59:59 | Group chứa ngày 06-12 |
| B | 2026-12-07 00:00:00 | Group chứa ngày 07-12 |
| C | 2026-12-07 12:30:00 | Group chứa ngày 07-12 |
| D | 2026-12-08 00:00:00 | Group chứa ngày 08-12 |

Hai điểm có tag set khác nhau nhưng timestamp thuộc cùng group vẫn nằm trong shard group cùng khoảng thời gian. Ngược lại, cùng measurement và tag set nhưng timestamp thuộc hai khoảng khác nhau sẽ được lưu trong các shard group khác nhau.

Điểm quan trọng: InfluxDB phân vùng dựa trên **timestamp của point**, không chỉ dựa trên thời điểm HTTP write request đến server. Vì vậy, ghi bù dữ liệu lịch sử (backfill) có thể tạo hoặc mở lại shard cho các khoảng thời gian cũ.

### 6.1. Một shard group chứa nhiều series

Giả sử measurement `cpu` có series:

- `cpu,host=web-01,cpu=cpu-total`
- `cpu,host=web-02,cpu=cpu-total`
- `cpu,host=api-01,cpu=cpu-total`

Nếu các point có timestamp cùng thuộc một shard group, dữ liệu của các series này được lưu trong shard tương ứng của group đó. Shard group không phải một shard riêng cho từng measurement hay từng host.

### 6.2. Vì sao truy vấn theo thời gian có ích?

Khi query có time predicate rõ ràng, InfluxDB có thể xác định các shard group có khoảng thời gian giao với vùng truy vấn và bỏ qua những group nằm ngoài vùng đó.

Ví dụ:

```sql
SELECT mean("usage_user")
FROM "observability"."realtime"."cpu"
WHERE time >= now() - 6h
  AND time < now()
GROUP BY time(5m)
```

Điều kiện thời gian giúp engine giới hạn phạm vi dữ liệu cần đọc. Nếu query lịch sử nhiều năm, engine phải xét nhiều shard group hơn so với query chỉ đọc một giờ gần nhất.

## 7. Retention enforcement xóa shard group, không xóa từng point

InfluxDB OSS 1.x/2.x thực thi retention bằng cách xóa **toàn bộ shard group** đã hết hạn, không duyệt từng point để xóa riêng lẻ theo tuổi của từng điểm.

Một shard group chỉ đủ điều kiện bị xóa khi toàn bộ khoảng thời gian mà group bao phủ đã nằm ngoài retention period. Vì vậy, một point có timestamp cũ hơn retention boundary vẫn có thể truy vấn được nếu shard group chứa nó còn có phần thời gian nằm trong retention window.

### 7.1. Ví dụ retention 3 ngày và shard group 1 ngày

Giả sử:

- Retention period: 3 ngày.
- Shard group duration: 1 ngày.
- Retention enforcement service kiểm tra định kỳ.

Khi một shard group có dữ liệu trong ngày thứ ba vừa đi qua ranh giới retention, group chưa chắc bị xóa ngay. Engine phải chờ đến khi toàn bộ interval của group nằm ngoài retention. Sau đó service thực hiện xóa ở chu kỳ kiểm tra tiếp theo.

Vì thế, thời gian dữ liệu thực tế còn truy vấn được có thể dài hơn retention duration. Tài liệu InfluxDB 2.x mô tả giới hạn thường dùng là:

- Tối thiểu: retention period.
- Tối đa: retention period + shard group duration, cộng độ trễ đến chu kỳ enforcement tiếp theo.

Trong cấu hình mặc định, retention enforcement service của OSS 2.x kiểm tra mỗi 30 phút. InfluxDB 1.x cũng có chu kỳ kiểm tra retention mặc định 30 phút; cấu hình có thể thay đổi.

### 7.2. Hệ quả khi rút ngắn retention

Ví dụ một bucket ban đầu:

- Retention: 90 ngày.
- Shard group duration: 7 ngày.

Sau đó người vận hành giảm retention xuống 14 ngày. Không nên kỳ vọng toàn bộ dữ liệu cũ biến mất ngay lập tức:

1. Shard group cũ vẫn có interval 7 ngày đã được gán khi group được tạo.
2. Retention enforcement chỉ xóa khi toàn bộ group nằm ngoài retention mới.
3. Nếu group hiện tại còn bao phủ thời gian trong retention window, nó vẫn tồn tại.
4. Các shard group được tạo sau khi thay đổi có thể dùng duration mới nếu đã cập nhật cấu hình tương ứng.

Vì vậy, cần phân biệt “retention policy đã đổi” với “mọi dữ liệu ngoài retention đã bị xóa ngay”.

### 7.3. Retention vô hạn

Nếu RP/bucket giữ dữ liệu vô hạn:

- Không có expiry time tự động theo retention duration.
- Shard group vẫn được tạo theo shard group duration.
- Dữ liệu vẫn cần được quản trị bằng capacity planning, backup, compaction và chiến lược lưu trữ.

Vô hạn retention không có nghĩa shard group vô hạn; mỗi group vẫn có một khoảng thời gian cụ thể.

## 8. Vòng đời shard: precreate, hot, compaction và cold

Trong InfluxDB OSS 2.x, shard có vòng đời vận hành gắn với shard group:

1. **Precreation:** dịch vụ có thể tạo trước shard cho các khoảng thời gian tương lai để chuẩn bị cho ghi dữ liệu.
2. **Hot shard:** shard đang nhận dữ liệu hoặc chưa hoàn tất compaction.
3. **Compaction:** các TSM files được hợp nhất và nén lại để giảm dung lượng và tối ưu đọc.
4. **Cold shard:** shard không còn được ghi thường xuyên và đã qua giai đoạn compaction tương ứng.
5. **Retention deletion:** shard group hết hạn được retention enforcement service xóa cùng các shard và TSM files thuộc group.

Backfill lịch sử có thể khiến InfluxDB phải tạo shard cho các khoảng quá khứ khi cần. Việc ghi đồng thời vào nhiều shard lịch sử có thể làm throughput ghi giảm tạm thời so với luồng dữ liệu hiện tại.

Không nên xóa file TSM hoặc thư mục shard trực tiếp từ filesystem khi InfluxDB đang chạy. Việc quản trị shard phải dùng API/CLI/query được hỗ trợ cho phiên bản cụ thể; thao tác filesystem thủ công có thể làm metadata và dữ liệu mất nhất quán.

## 9. InfluxDB 1.x: retention policy điều khiển shard group

### 9.1. Tạo retention policy có shard group duration riêng

Ví dụ tạo database và RP:

```sql
CREATE DATABASE "observability";

CREATE RETENTION POLICY "realtime"
ON "observability"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;
```

Ý nghĩa:

- Database: `observability`.
- RP: `realtime`.
- Retention: 30 ngày.
- Shard group duration: 1 ngày.
- `REPLICATION 1`: phù hợp với InfluxDB OSS đơn nút; replication factor không tạo thêm bản sao trên OSS.

Trong InfluxDB OSS 1.13, replication chỉ có ý nghĩa trong InfluxDB Enterprise cluster có nhiều data node. Không dùng `REPLICATION 3` trên OSS đơn nút với kỳ vọng tạo ba bản sao.

### 9.2. Kiểm tra retention policy

```sql
SHOW RETENTION POLICIES ON "observability";
```

Kết quả cung cấp các thuộc tính như:

- `name`: tên RP.
- `duration`: thời gian lưu.
- `shardGroupDuration`: độ dài shard group.
- `replicaN`: replication factor.
- `default`: RP mặc định của database.

Đây là cách kiểm tra cấu hình thực tế thay vì suy luận từ tên RP.

### 9.3. Thay đổi retention hoặc shard duration

```sql
ALTER RETENTION POLICY "realtime"
ON "observability"
DURATION 14d
SHARD DURATION 12h
DEFAULT;
```

Trong InfluxDB OSS 1.x, shard group duration tối thiểu là 1 giờ. Nếu đặt giá trị lớn hơn 0 nhưng nhỏ hơn 1 giờ, InfluxDB tự điều chỉnh về 1 giờ.

Sau khi thay đổi, kiểm tra lại bằng `SHOW RETENTION POLICIES` và theo dõi các shard group hiện có. Không giả định mọi group cũ được chia lại ngay theo duration mới.

### 9.4. Kiểm tra shard và shard group

InfluxQL cung cấp các lệnh quản trị:

```sql
SHOW SHARD GROUPS;
SHOW SHARDS;
```

`SHOW SHARDS` có thể trả các thông tin:

| Cột | Ý nghĩa |
|---|---|
| `id` | ID shard |
| `database` | Database chứa shard |
| `retention_policy` | RP sở hữu shard |
| `shard_group` | ID shard group |
| `start_time` | Đầu khoảng thời gian của group |
| `end_time` | Cuối khoảng thời gian của group |
| `expiry_time` | Thời điểm group hết hạn theo retention |
| `owners` | Data node sở hữu shard trong cluster Enterprise |

Trong OSS đơn nút, thông tin owners không mang ý nghĩa phân phối bản sao giữa nhiều node. Trong Enterprise cluster, một shard có thể được sở hữu bởi nhiều data node theo replication factor.

### 9.5. Chọn RP khi ghi và truy vấn

Có thể ghi rõ RP trong HTTP write API bằng tham số `rp`. Nếu không truyền RP, server dùng RP mặc định. Với InfluxQL, tên đầy đủ measurement có thể chỉ rõ database và RP:

```sql
SELECT last("usage_user")
FROM "observability"."realtime"."cpu"
WHERE time >= now() - 1h;
```

Nếu query không chỉ rõ RP, dữ liệu từ RP mặc định được sử dụng. Khi nhiều RP chứa cùng measurement, cần xác nhận đúng RP để tránh đọc nhầm bản chi tiết hoặc bản downsample.

## 10. InfluxDB 2.x: bucket điều khiển shard group

### 10.1. Tạo bucket với retention

Ví dụ tạo bucket 30 ngày trên InfluxDB OSS 2.x:

```bash
influx bucket create \
  --name metrics-30d \
  --retention 30d
```

InfluxDB tự xác định shard group duration mặc định dựa trên retention period. Với 30 ngày, mặc định là 1 ngày.

Để cấu hình duration tùy chỉnh trên OSS:

```bash
influx bucket create \
  --name metrics-30d \
  --retention 30d \
  --shard-group-duration 2d
```

Shard group duration phải ngắn hơn retention period. Cờ `--shard-group-duration` được hỗ trợ trên InfluxDB OSS; không giả định cờ này có hiệu lực trên InfluxDB Cloud (TSM).

### 10.2. Kiểm tra bucket

```bash
influx bucket list
```

Lệnh này giúp kiểm tra:

- Bucket ID và tên.
- Organization.
- Retention period.
- Shard group duration.

Khi cần thay đổi retention:

```bash
influx bucket update \
  --id <bucket-id> \
  --retention 14d
```

Khi cần đổi shard group duration trên OSS:

```bash
influx bucket update \
  --id <bucket-id> \
  --shard-group-duration 1d
```

Thay `<bucket-id>` bằng ID bucket thực tế từ `influx bucket list`. Không dùng tên bucket thay ID nếu CLI yêu cầu ID.

### 10.3. Bucket retention vô hạn

Retention period bằng 0 biểu thị giữ dữ liệu vô hạn:

```bash
influx bucket create \
  --name archive \
  --retention 0s
```

Bucket vô hạn vẫn có shard group duration hữu hạn. Dữ liệu không tự hết hạn theo thời gian; cần kế hoạch dung lượng, backup và lưu trữ dài hạn.

### 10.4. InfluxQL compatibility và DBRP mapping

InfluxDB 2.x dùng bucket làm mô hình native, nhưng InfluxQL được thiết kế theo database và retention policy. Khi dùng InfluxQL compatibility endpoint, cần ánh xạ tổ hợp DBRP (database/retention policy) tới bucket.

Ví dụ tạo mapping bằng CLI:

```bash
influx v1 dbrp create \
  --db observability \
  --rp realtime \
  --bucket-id <bucket-id> \
  --default
```

Mapping này phục vụ tương thích InfluxQL; nó không biến bucket thành một database 1.x thật hoặc tạo thêm một lớp retention policy độc lập. Bucket vẫn là resource lưu trữ và retention native.

Ở InfluxDB 2.10, khi tạo bucket, hệ thống có thể tạo virtual DBRP mapping tự động. Nếu tên bucket có dấu `/`, phần trước dấu phân cách được dùng làm database và phần sau làm RP; nếu không có dấu `/`, bucket name được dùng làm database và `autogen` làm RP trong mapping tương thích. Hành vi này thuộc cơ chế tương thích 2.10; không suy rộng cho mọi bản 2.x cũ hơn.

## 11. So sánh InfluxDB 1.x và 2.x

| Nội dung | InfluxDB OSS 1.x | InfluxDB OSS 2.x |
|---|---|---|
| Đơn vị chứa dữ liệu cấp cao | Database + RP | Bucket |
| Nơi cấu hình retention | RP | Bucket |
| Nơi cấu hình shard group duration | `SHARD DURATION` trên RP | `--shard-group-duration` khi tạo/cập nhật bucket |
| Mặc định duration | Theo RP duration | Theo bucket retention period |
| Kiểm tra cấu hình | `SHOW RETENTION POLICIES`, `SHOW SHARDS` | `influx bucket list` |
| Truy vấn native phổ biến | InfluxQL | Flux |
| InfluxQL compatibility | Native database/RP | Cần DBRP mapping; 2.10 có virtual mapping |
| Replication factor | OSS đơn nút: không có tác dụng; Enterprise cluster: có ý nghĩa | Bucket không có tham số replication factor trong retention rule |
| Shard group trong OSS | Thường một shard/group | Thường một shard/group |

Cả hai thế hệ OSS 1.x/2.x đều dùng TSM engine và shard group để phân vùng dữ liệu theo thời gian. Khác biệt chính nằm ở resource cấp cao quản lý retention: RP trong 1.x và bucket trong 2.x.

## 12. Chọn shard group duration: trade-off vận hành

Không có một duration tối ưu cho mọi workload. Lựa chọn phụ thuộc retention, lượng điểm, cardinality, query range và lịch backfill.

### 12.1. Shard group ngắn

Ưu điểm:

- Có thể xóa dữ liệu hết hạn với độ hạt nhỏ hơn vì group bao phủ khoảng thời gian ngắn.
- Query ngắn theo thời gian chỉ cần xét một số group hẹp.
- Dữ liệu lịch sử và dữ liệu mới được phân tách thành nhiều group nhỏ.

Nhược điểm:

- Tạo nhiều shard group và shard hơn.
- Tăng số lượng metadata, file và công việc quản lý.
- Một số workload có ít điểm có thể tạo nhiều group thưa, gây overhead.
- Backfill trải dài nhiều tháng/năm có thể tạo rất nhiều shard lịch sử.

### 12.2. Shard group dài

Ưu điểm:

- Ít shard group hơn trong cùng retention period.
- Có thể giảm overhead cố định khi workload kéo dài nhiều năm.
- Có thể cải thiện nén và throughput ghi cho một số workload có mật độ điểm cao.
- Hữu ích khi backfill dữ liệu lịch sử dài hạn để tránh tạo quá nhiều shard.

Nhược điểm:

- Retention enforcement phải chờ toàn bộ group ra khỏi retention window, nên dữ liệu có thể tồn tại lâu hơn.
- Một group bao phủ nhiều thời gian hơn, có thể làm tăng phạm vi dữ liệu cần quản lý/compaction.
- Việc cập nhật hoặc xóa dữ liệu trong shard lớn có thể tốn chi phí recompaction cao hơn.
- Query rất ngắn có thể làm việc trên đơn vị lưu trữ lớn hơn, dù engine vẫn dùng time predicate để lọc.

### 12.3. Hướng dẫn sizing từ tài liệu InfluxDB 1.x

Tài liệu schema design 1.x đưa ra một số hướng dẫn để cân nhắc khi workload lớn:

- Shard group duration khoảng hai lần time range dài nhất của những query phổ biến.
- Mỗi shard group nên có hơn 100.000 points.
- Mỗi series trong shard group nên có hơn 1.000 points.

Đây là hướng dẫn kinh nghiệm, không phải điều kiện bắt buộc hay ngưỡng cứng của engine. Hãy đo trên dữ liệu thực, nhất là khi số series lớn, tần suất ghi không đều hoặc workload truy vấn có nhiều time range khác nhau.

### 12.4. Backfill dữ liệu lịch sử

Khi ghi bù nhiều tháng hoặc nhiều năm:

- InfluxDB phải tạo shard group cho các khoảng thời gian quá khứ nếu chúng chưa tồn tại.
- Việc mở đồng thời rất nhiều shard có thể làm giảm write throughput và tăng memory pressure.
- Có thể cân nhắc shard group duration dài hơn trong giai đoạn backfill nếu retention và workload cho phép.
- Sau khi backfill, xác minh lại cấu hình, dữ liệu và hiệu năng; không đổi duration tùy tiện giữa một luồng ghi đang chạy.

Đối với dữ liệu thưa kéo dài hàng chục năm, duration ngắn mặc định có thể tạo quá nhiều group. Hãy đánh giá mật độ point, query range và yêu cầu retention trước khi chọn duration dài hơn.

## 13. Tình huống thiết kế mẫu

### 13.1. Metrics vận hành giữ 30 ngày

Yêu cầu:

- Thu thập CPU, memory, disk mỗi 10 giây.
- Dashboard chủ yếu xem 1 giờ, 6 giờ và 24 giờ.
- Dữ liệu chi tiết chỉ cần giữ 30 ngày.

Một cấu hình hợp lý để bắt đầu:

| Thuộc tính | Giá trị |
|---|---|
| Bucket/RP | `metrics_30d` |
| Retention | 30 ngày |
| Shard group duration | 1 ngày (mặc định) |
| Query thường gặp | 1h, 6h, 24h |
| Đánh giá | Theo dõi số group, write rate, compaction và độ trễ query |

Không cần đặt shard group duration bằng 10 giây chỉ vì Telegraf thu thập mỗi 10 giây. Chu kỳ lấy mẫu và duration phân vùng là hai thông số khác nhau.

### 13.2. Dữ liệu sự kiện cần lưu 7 ngày

Yêu cầu:

- Event đến không đều, có lúc bùng nổ.
- Chỉ cần điều tra sự cố trong tuần gần nhất.
- Retention ngắn.

Với retention 7 ngày, duration mặc định là 1 ngày. Có thể đánh giá duration ngắn hơn nếu yêu cầu xóa dữ liệu sát hạn và workload có đủ điểm, nhưng cần tính overhead do nhiều group. Không đặt shard group duration vài giây theo event rate.

### 13.3. Dữ liệu lịch sử lưu 2 năm

Yêu cầu:

- Lưu metrics tổng hợp dài hạn.
- Query thường theo tuần/tháng.
- Dữ liệu chi tiết đã được downsample trước khi ghi.

Retention 2 năm lớn hơn 6 tháng nên duration mặc định là 7 ngày. Có thể cân nhắc duration dài hơn nếu dữ liệu rất thưa và query thường bao phủ nhiều tuần/tháng. Trước khi đổi, kiểm tra thời gian lưu thực tế có thể kéo dài thêm theo shard group duration.

### 13.4. Tách dữ liệu raw và downsampled

Một thiết kế phổ biến là lưu raw và aggregate ở các RP/bucket khác nhau:

| Dữ liệu | Retention | Mục tiêu |
|---|---:|---|
| Raw metrics | 7 ngày | Điều tra chi tiết, độ phân giải cao |
| 5-minute aggregate | 180 ngày | Dashboard và so sánh xu hướng |
| Daily aggregate | 3 năm | Báo cáo dài hạn |

Trong InfluxDB 1.x, mỗi tầng có thể là một RP trong cùng database hoặc RP ở database riêng tùy kiến trúc. Trong InfluxDB 2.x, có thể dùng các bucket riêng với retention tương ứng. Việc downsample cần được thực hiện bởi task/continuous query hoặc pipeline phù hợp; shard group không tự tổng hợp dữ liệu.

## 14. Quy trình kiểm tra khi dữ liệu không hết hạn như dự kiến

Khi thấy dữ liệu cũ vẫn query được, kiểm tra theo trình tự:

1. Xác nhận đang đọc đúng database/RP hoặc bucket.
2. Kiểm tra retention duration thực tế, không chỉ tên RP/bucket.
3. Kiểm tra shard group duration thực tế.
4. Xem start/end time của các shard group cũ.
5. Xác nhận toàn bộ khoảng group đã nằm ngoài retention boundary chưa.
6. Kiểm tra chu kỳ retention enforcement và log của server.
7. Kiểm tra dữ liệu backfill có vừa ghi lại vào shard lịch sử hay không.
8. Kiểm tra query time predicate có đang lấy cả vùng thời gian cũ ngoài dự kiến không.

Trong 1.x:

```sql
SHOW RETENTION POLICIES ON "observability";
SHOW SHARDS;
SHOW SHARD GROUPS;
```

Trong 2.x:

```bash
influx bucket list
```

Đối chiếu retention và shard group duration trước khi kết luận retention service bị lỗi.

## 15. Những lỗi thiết kế và vận hành thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nhầm shard với shard group | Hiểu sai số lượng đơn vị lưu trữ và cách phân phối | Shard là vùng dữ liệu; shard group là nhóm theo khoảng thời gian |
| Nhầm retention duration với shard group duration | Kỳ vọng dữ liệu bị xóa sau mỗi shard group duration | Retention mới quyết định thời gian giữ; shard duration quyết định phân vùng |
| Đặt duration bằng chu kỳ Telegraf | Tạo quá nhiều shard group | Chọn duration theo retention, query range và mật độ dữ liệu |
| Dùng duration rất dài nhưng cần xóa sát hạn | Dữ liệu còn tồn tại lâu sau retention | Giảm duration nếu yêu cầu expiry granularity quan trọng |
| Rút ngắn retention và mong xóa ngay | Shard group cũ vẫn có thể còn giao với retention window | Chờ toàn bộ group hết hạn và enforcement chạy |
| Nhầm bucket 2.x với RP 1.x | Dùng sai lệnh quản trị hoặc mô hình namespace | Dùng bucket native trong 2.x; DBRP chỉ cho InfluxQL compatibility |
| Nghĩ replication factor 3 tạo replica trong OSS | Không có bản sao bổ sung trên instance đơn nút | Replication chỉ có ý nghĩa với Enterprise cluster 1.x |
| Query không có time predicate | Có thể phải xét nhiều shard group không cần thiết | Luôn đặt time range phù hợp |
| Backfill nhiều năm với group quá ngắn | Tạo rất nhiều shard lịch sử, giảm throughput | Đánh giá duration dài hơn trong kế hoạch backfill |
| Xóa file TSM thủ công | Metadata và dữ liệu có thể mất nhất quán | Dùng công cụ quản trị được hỗ trợ |
| Dùng DROP RP để “dọn” một ít dữ liệu | Xóa toàn bộ dữ liệu trong RP | Xác minh phạm vi và backup; không dùng thay cho xóa có điều kiện |
| Cho rằng shard group OSS luôn có nhiều shard | Hiểu nhầm kiến trúc đơn nút với Enterprise cluster | OSS thường một shard/group; Enterprise có thể nhiều shard/group |

## 16. Bài tập thực hành có lời giải

### Bài tập 1 — Chọn shard group duration mặc định

Một RP có retention 12 giờ. Duration mặc định là bao nhiêu?

**Đáp án:** 1 giờ, vì retention nhỏ hơn 2 ngày.

### Bài tập 2 — Retention 90 ngày

Một bucket giữ dữ liệu 90 ngày. Duration mặc định là bao nhiêu?

**Đáp án:** 1 ngày, vì 90 ngày nằm trong khoảng từ 2 ngày đến 6 tháng.

### Bài tập 3 — Retention 2 năm

Một RP giữ dữ liệu 2 năm. Duration mặc định là bao nhiêu?

**Đáp án:** 7 ngày, vì retention lớn hơn 6 tháng.

### Bài tập 4 — Một point được định tuyến thế nào?

Một bucket có shard group duration 1 ngày. Point có timestamp thuộc ngày 07-12 được ghi vào đâu?

**Đáp án:** vào shard group của bucket có khoảng thời gian bao phủ timestamp ngày 07-12. Thời điểm request đến server không quyết định group; timestamp của point quyết định.

### Bài tập 5 — Vì sao dữ liệu 31 ngày tuổi vẫn query được?

Bucket retention là 30 ngày, shard group duration là 1 ngày. Vì sao dữ liệu có thể còn query được khi đã hơn 30 ngày?

**Đáp án:** retention service xóa cả shard group, không xóa từng point. Group chứa dữ liệu phải có toàn bộ interval nằm ngoài retention boundary và chờ chu kỳ enforcement tiếp theo.

### Bài tập 6 — OSS có replication factor 3 không?

Một người cấu hình `REPLICATION 3` trên InfluxDB OSS 1.13 đơn nút và kỳ vọng ba bản sao dữ liệu.

**Đáp án:** không. InfluxDB OSS 1.13 đơn nút không hỗ trợ cluster; replication factor không tạo thêm bản sao. Replication có ý nghĩa trong Enterprise cluster có nhiều data node.

### Bài tập 7 — Bucket có phải shard không?

Một bucket chứa dữ liệu một năm. Bucket đó có thể chứa bao nhiêu shard group?

**Đáp án:** nhiều shard group, tùy retention và shard group duration. Bucket là resource cấp cao; shard group chia dữ liệu theo các khoảng thời gian.

### Bài tập 8 — Đổi retention từ 90 ngày xuống 14 ngày

Có thể kỳ vọng mọi dữ liệu cũ bị xóa ngay sau khi update bucket không?

**Đáp án:** không. Retention enforcement chạy định kỳ và chỉ xóa shard group khi toàn bộ interval đã ngoài retention. Group cũ có duration dài có thể khiến dữ liệu còn tồn tại thêm.

### Bài tập 9 — Tại sao query lịch sử chậm?

Một query đọc 5 năm dữ liệu trong RP có shard group duration 1 giờ. Nêu một nguyên nhân có thể làm tăng overhead.

**Đáp án:** có thể tồn tại số lượng shard group rất lớn do duration ngắn. Cần xem số group, cardinality, TSM files, query plan và workload trước khi quyết định tăng duration.

### Bài tập 10 — DBRP mapping dùng khi nào?

InfluxDB 2.x lưu dữ liệu trong bucket nhưng ứng dụng cũ gửi InfluxQL với database/RP. Cần thành phần nào?

**Đáp án:** DBRP mapping để ánh xạ cặp database/retention policy tương thích tới bucket. Mapping không thay đổi mô hình bucket native.

## 17. Checklist thiết kế và vận hành

- [ ] Đã xác định phiên bản đang chạy là InfluxDB 1.x hay 2.x OSS/Cloud.
- [ ] Đã phân biệt database/RP với bucket.
- [ ] Đã xác định retention duration theo yêu cầu nghiệp vụ.
- [ ] Đã kiểm tra shard group duration mặc định hoặc custom.
- [ ] Đã hiểu shard group là khoảng thời gian, không phải chu kỳ lấy mẫu.
- [ ] Đã xác định timestamp của point được định tuyến vào group nào.
- [ ] Đã tính đến retention enforcement xóa toàn bộ group.
- [ ] Đã tính đến độ trễ chu kỳ enforcement sau retention boundary.
- [ ] Đã kiểm tra RP/bucket và shard group duration bằng lệnh đúng phiên bản.
- [ ] Đã hiểu giới hạn replication của InfluxDB OSS đơn nút.
- [ ] Đã cân nhắc số lượng group, series và TSM files.
- [ ] Đã xem query time range thường gặp trước khi chọn duration.
- [ ] Đã có kế hoạch backfill cho dữ liệu lịch sử.
- [ ] Không thao tác xóa file shard/TSM trực tiếp trên filesystem.
- [ ] Có backup trước các thay đổi retention hoặc thao tác xóa dữ liệu.
- [ ] Đã kiểm tra DBRP mapping nếu dùng InfluxQL compatibility trên 2.x.
- [ ] Không áp dụng nguyên xi shard semantics TSM 1.x/2.x cho InfluxDB 3 Core.

## 18. Phạm vi phiên bản

Bài này mô tả mô hình shard/shard group của **InfluxDB OSS 1.x và OSS 2.x sử dụng TSM engine**. Các điểm cần nhớ:

- InfluxDB OSS 1.x quản lý retention bằng RP trong database.
- InfluxDB OSS 2.x quản lý retention bằng bucket.
- Cả hai dùng shard group duration để chia dữ liệu theo thời gian.
- InfluxDB OSS thường có một shard trong mỗi shard group; Enterprise 1.x cluster có thể có nhiều shard phân phối trên các data node.
- InfluxDB 2.x Cloud (TSM) có giới hạn cấu hình khác OSS; không dùng cờ shard group duration OSS như một tùy chọn Cloud.
- InfluxDB 3 Core sử dụng kiến trúc storage/query engine khác; không áp dụng hướng dẫn quản trị shard TSM trong bài này cho Core.

Khi chuyển phiên bản, hãy kiểm tra tài liệu đúng sản phẩm và release đang triển khai thay vì giả định mọi cấu hình 1.x đều có đối ứng trực tiếp trong 2.x hoặc 3.x.

## 19. Kết luận

Shard group chia dữ liệu time-series thành các khoảng thời gian; shard chứa dữ liệu của các series trong một khoảng đó. Retention policy của InfluxDB 1.x hoặc bucket của InfluxDB 2.x sở hữu các shard group và xác định thời gian giữ dữ liệu. Timestamp của point quyết định group nhận dữ liệu, còn retention enforcement xóa cả group khi toàn bộ khoảng thời gian của group đã hết hạn.

Thiết kế tốt cần cân bằng ba yếu tố: **retention duration**, **shard group duration** và **query range**. Group ngắn giúp xóa dữ liệu sát hạn và phân vùng nhỏ hơn nhưng làm tăng số group; group dài giảm overhead cho dữ liệu dài hạn nhưng có thể khiến dữ liệu tồn tại lâu hơn retention boundary. Hãy xác minh cấu hình thực tế bằng InfluxQL hoặc CLI, đo workload và kiểm thử tác động trước khi thay đổi chính sách lưu trữ.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS 1.x — *Schema design and data layout*, shard group duration và trade-offs: https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/
2. InfluxDB OSS 1.x — *Manage your database using InfluxQL*, CREATE/ALTER RETENTION POLICY và shard duration: https://docs.influxdata.com/influxdb/v1/query_language/manage-database/
3. InfluxDB OSS 1.x — *Glossary*, shard, shard group, retention policy và TSM files: https://docs.influxdata.com/influxdb/v1/concepts/glossary/
4. InfluxDB OSS 1.x — *InfluxQL reference*, SHOW SHARDS và SHOW SHARD GROUPS: https://docs.influxdata.com/influxdb/v1/query_language/spec/
5. InfluxDB OSS 1.x — *Frequently asked questions*, retention enforcement và shard group expiration: https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/
6. InfluxDB OSS 2.x — *Shards and shard groups*, shard lifecycle, precreation, compaction và shard group duration: https://docs.influxdata.com/influxdb/v2/reference/internals/shards/
7. InfluxDB OSS 2.x — *Data retention*, bucket retention, shard group duration và thời điểm xóa dữ liệu: https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/
8. InfluxDB OSS 2.x — *Create a bucket*, retention và custom shard group duration: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/create/
9. InfluxDB OSS 2.x — *Update a bucket*, thay retention và shard group duration: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/update/
10. InfluxDB OSS 2.x — *Database and retention policy mapping*, DBRP compatibility cho InfluxQL: https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/dbrp/
