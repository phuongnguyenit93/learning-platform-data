# Kiểm thử điểm trùng, dữ liệu muộn và bộ đếm đặt lại

> **Chương:** Kiểm thử hệ thống. **Phạm vi:** xây dựng và chạy các kiểm thử tính đúng đắn cho ba tình huống thường làm sai lệch dữ liệu time-series: ghi lặp cùng một point, nhận dữ liệu có event time cũ hoặc sai thứ tự, và counter tích lũy bị reset khi tiến trình/thiết bị khởi động lại. Nội dung áp dụng cho InfluxDB 1.x, 2.x và 3; các ví dụ truy vấn phân biệt InfluxQL, Flux và SQL theo khả năng của từng thế hệ.

Một hệ thống time-series có thể trả HTTP thành công nhưng vẫn lưu kết quả không như ứng dụng mong đợi. Retry sau timeout có thể gửi lại cùng point; thiết bị mất mạng có thể gửi bù sample của vài giờ trước; exporter khởi động lại có thể làm counter từ hàng triệu trở về 0. Nếu test chỉ kiểm tra endpoint trả 2xx hoặc tổng số dòng tăng lên, những lỗi này dễ bị bỏ qua.

Kiểm thử phải xác định chính xác **point identity**, **event time**, **arrival time**, **retention boundary** và **counter reset policy**. Mỗi test cần dữ liệu đầu vào có thể tái lập, kết quả kỳ vọng theo đúng product/version, và truy vấn xác minh độc lập. Đặc biệt, không áp dụng kỳ vọng duplicate overwrite của TSM cho InfluxDB 3: cùng một point identity có hành vi khác nhau giữa các thế hệ.

## 1. Mục tiêu kiểm thử

Sau bài này, bạn có thể:

1. Xác định khi nào hai line protocol records là cùng một point.
2. Kiểm tra retry/replay có tạo duplicate hoặc làm thay đổi field ngoài dự kiến không.
3. Phân biệt duplicate do cùng identity với hai event hợp lệ xảy ra gần nhau.
4. Kiểm tra sample đến muộn, sample ngoài thứ tự và timestamp sai precision.
5. Xác minh late data trong retention window và dữ liệu đã hết retention.
6. Phân biệt counter đơn điệu với gauge có thể tăng/giảm tự nhiên.
7. Kiểm tra reset counter do restart, reset thủ công hoặc wraparound.
8. Tính delta/rate đúng theo semantics của InfluxQL, Flux, SQL hoặc Prometheus.
9. Phát hiện lỗi do query range, grouping, fill hoặc partition key.
10. Đặt tiêu chí pass/fail có thể tự động hóa trong CI hoặc staging.

## 2. Mô hình dữ liệu và thuật ngữ

### 2.1 Point identity

Một point line protocol có cấu trúc measurement/table, tag set, field set và timestamp. Field set chứa các giá trị được ghi; nó không phải thành phần phân biệt identity.

| Thành phần | Vai trò trong nhận diện point | Ví dụ |
|---|---|---|
| Measurement (v1/v2) hoặc table (v3) | Namespace của point | `cpu`, `http_requests` |
| Tag set | Nhóm chiều/series | `host=api-01,region=ap-southeast` |
| Timestamp | Thời điểm quan sát | `1735689600000000000` |
| Field set | Dữ liệu của point | `usage=0.7,requests=100i` |

Hai record cùng measurement/table, tag set và timestamp là duplicate identity dù field set giống hay khác. Thêm field mới không làm point trở thành point khác. Thay tag hoặc timestamp sẽ tạo identity khác.

### 2.2 Event time và arrival time

- **Event time:** thời điểm sự kiện thực sự xảy ra tại sensor, host hoặc ứng dụng.
- **Arrival time:** thời điểm agent, broker hoặc InfluxDB nhận sự kiện.
- **Processing time:** thời điểm pipeline xử lý hoặc ghi xong batch.

Khi thiết bị offline rồi gửi bù, arrival time có thể là 14:00 trong khi event time là 09:00. InfluxDB sắp xếp và truy vấn time-series theo timestamp của point; nếu client bỏ timestamp, server dùng thời điểm hiện tại và làm mất event time gốc. Bài test phải giữ cả hai khái niệm, ít nhất trong test harness hoặc log giao nhận.

### 2.3 Counter và gauge

| Loại metric | Quy tắc giá trị | Ví dụ | Cách kiểm thử |
|---|---|---|---|
| Counter | Tích lũy, thường chỉ tăng; có thể reset khi process restart hoặc wrap | Tổng HTTP requests, bytes sent | Tăng, reset, mất sample, wrap |
| Gauge | Giá trị hiện tại có thể tăng hoặc giảm tự nhiên | CPU utilization, temperature, queue depth | Tăng/giảm bình thường, spike, missing sample |

Không dùng phép xử lý reset counter cho gauge. Nhiệt độ giảm từ 80 xuống 30 không phải counter reset; đó có thể là dữ liệu đúng.

## 3. Chuẩn bị test fixture và môi trường

### 3.1 Chốt contract trước khi chạy

Ghi vào test manifest:

- Product/edition/version và storage engine của InfluxDB.
- Database/bucket, measurement/table và retention.
- Tag keys, field keys và kiểu dữ liệu.
- Timestamp source, timezone và precision.
- API endpoint và write options.
- Query language và query version.
- Expected behavior khi duplicate, late write, reset và wraparound.
- Cửa sổ chờ để dữ liệu có thể query được sau khi write.

Không dùng cùng một fixture cho mọi thế hệ mà không điều chỉnh expected result. InfluxDB 1.x/2.x TSM và InfluxDB 3 có duplicate conflict semantics khác nhau.

### 3.2 Dữ liệu thử nghiệm ổn định

Dùng tag riêng như `test_run=run-20261207-a` hoặc database riêng để cô lập dữ liệu. Không dùng tag có giá trị ngẫu nhiên mới cho từng lần retry, vì khi đó mỗi retry tạo series/point khác và test không còn kiểm tra duplicate identity.

Ví dụ line protocol cho một metric sensor:

```text
sensor_reading,device_id=sensor-01,site=lab temperature_c=23.5,humidity_pct=61.2 1765101600000000000
```

Timestamp ví dụ là Unix nanoseconds. Nếu dùng timestamp ở giây/millisecond, truyền precision đúng với API. InfluxDB 3 Core có thể tự đoán precision theo magnitude ở native write API; test nên chỉ định precision tường minh để tránh fixture nhỏ bị hiểu nhầm đơn vị.

### 3.3 Đồng hồ và thứ tự

Đồng bộ clock của máy tạo dữ liệu bằng NTP hoặc một nguồn thời gian có kiểm soát. Trong test, tạo timestamp cố định thay vì gọi `now()` ở nhiều nơi; nếu cần kiểm tra clock skew, cố ý dịch clock trong fixture và ghi rõ mức dịch. Khi query, luôn đặt `ORDER BY time` hoặc `ORDER BY time, tag` phù hợp. Không suy luận thứ tự lưu trữ từ thứ tự gửi HTTP request.

### 3.4 Cô lập và dọn dẹp

Ưu tiên database/bucket test riêng. Nếu dùng namespace chung, mọi fixture phải có tag nhận diện test và thời gian chạy. Dọn dữ liệu theo phạm vi đã xác định sau khi lưu evidence; tránh `DROP`/delete rộng có thể xóa telemetry thật. Không dùng thao tác xóa làm cách reset test nếu mục tiêu đang kiểm tra retention hoặc duplicate behavior.

## 4. Điểm trùng: semantics khác nhau theo thế hệ

### 4.1 InfluxDB 1.x và 2.x (TSM)

Trong InfluxDB 1.x/2.x, point identity được xác định bởi measurement, tag set và timestamp. Khi ghi point trùng identity:

- Field keys mới được hợp nhất với field keys cũ.
- Nếu field key trùng, giá trị trong write mới ghi đè giá trị cũ.
- Field không xuất hiện trong write mới vẫn được giữ lại từ point trước.
- Ghi lại đúng payload thường có tính idempotent về trạng thái field cuối, nhưng vẫn cần kiểm tra số series, shard và query result.

Ví dụ:

```text
# Write 1
cpu,host=api-01 usage=0.70,idle=0.30 1765101600000000000

# Write 2: same measurement, tags and timestamp
cpu,host=api-01 usage=0.75 1765101600000000000
```

Sau write thứ hai, point có `usage=0.75` và vẫn giữ `idle=0.30`. Test cần xác minh cả field được ghi đè lẫn field không bị gửi lại.

### 4.2 InfluxDB 3

InfluxDB 3 cũng nhận diện point theo table, tag set và timestamp; các field set của duplicate writes được merge. Tuy nhiên, khi nhiều write cùng đặt một field với giá trị khác nhau, InfluxDB 3 không bảo đảm giá trị nào được giữ. Query có thể trả về một trong các phiên bản và kết quả phụ thuộc buffer, snapshot, compaction, write rate và ingest node trong cluster.

Do đó, test trên InfluxDB 3 **không được assert rằng write thứ hai luôn thắng**. Assert đúng là:

- Identity của point được xác định như mong đợi.
- Field set được hợp nhất theo semantics của product.
- Không có giả định last-write-wins cho field conflict.
- Ứng dụng không dùng duplicate overwrite để biểu diễn trạng thái mới nhất.

Nếu cần giữ mọi thay đổi, dùng append-only points với timestamp duy nhất và query điểm mới nhất. Nếu cần xác định thay đổi từ thời điểm nào, lưu thêm field `last_change_timestamp` hoặc event sequence trong nguồn nghiệp vụ.

### 4.3 Bảng expected behavior

| Test case | InfluxDB 1.x/2.x | InfluxDB 3 |
|---|---|---|
| Cùng identity, field set giống nhau | Một point; giá trị không đổi | Một identity; field set merge |
| Cùng identity, thêm field mới | Field mới được union vào point | Field mới được merge |
| Cùng identity, cùng field key nhưng khác value | Write mới thắng | Giá trị cuối không xác định |
| Cùng measurement/table, tag set khác | Point khác | Point khác |
| Cùng measurement/table, timestamp khác | Point khác | Point khác |
| Cùng identity nhưng thêm field `version` | Vẫn là duplicate | Vẫn là duplicate |

## 5. Test duplicate và retry có thể tái lập

### 5.1 Bộ test identity

Tạo các dòng sau với cùng tag và timestamp:

```text
# A: point ban đầu
cpu,host=api-01,test_run=dup-01 usage=0.70,idle=0.30 1765101600000000000

# B: replay nguyên payload A
cpu,host=api-01,test_run=dup-01 usage=0.70,idle=0.30 1765101600000000000

# C: cùng identity, thêm field
cpu,host=api-01,test_run=dup-01 usage=0.75,temperature=48.2 1765101600000000000

# D: cùng identity, conflict field usage
cpu,host=api-01,test_run=dup-01 usage=0.80 1765101600000000000

# E: đổi tag
cpu,host=api-02,test_run=dup-01 usage=0.80 1765101600000000000

# F: đổi timestamp
cpu,host=api-01,test_run=dup-01 usage=0.80 1765101600000000001
```

Chạy từng dòng hoặc chạy theo batch theo kịch bản. Để test write order, gửi request kế tiếp sau khi request trước nhận response thành công; với InfluxDB Cloud (TSM), đợi dữ liệu có thể đọc được trước khi kết luận query thiếu point vì write có thể eventual-consistent.

### 5.2 Expected assertions

| Assertion | InfluxDB 1.x/2.x | InfluxDB 3 |
|---|---|---|
| A rồi B | Replay không đổi field values | Replay tạo cùng identity, field values không đổi |
| A rồi C | idle còn, usage theo C, temperature được thêm | Field set được merge; không assert giá trị conflict nếu có |
| A rồi D | usage=0.80, idle còn | usage có thể là một trong các giá trị xung đột; không assert last-write-wins |
| E | Có point riêng vì tag khác | Có point riêng vì tag khác |
| F | Có point riêng vì timestamp khác | Có point riêng vì timestamp khác |

Không so COUNT(*) một cách máy móc với số lần gửi. Duplicate identity thường không tạo thêm point độc lập; tuy nhiên một số query đếm field rows hoặc group theo field có thể trả số khác nhau. Xác minh bằng cách đọc từng field, tag set và timestamp.

### 5.3 Query xác minh

**InfluxQL (InfluxDB 1.x hoặc compatibility API):**

```sql
SELECT "usage", "idle", "temperature"
FROM "cpu"
WHERE "host" = 'api-01'
  AND "test_run" = 'dup-01'
  AND time >= '2025-12-07T10:00:00Z'
  AND time <  '2025-12-07T10:00:00.000000001Z'
```

**Flux (InfluxDB 2.x):**

```flux
from(bucket: "telemetry")
  |> range(
      start: 2025-12-07T09:59:59Z,
      stop: 2025-12-07T10:00:01Z
  )
  |> filter(fn: (r) =>
      r._measurement == "cpu" and
      r.host == "api-01" and
      r.test_run == "dup-01"
  )
  |> pivot(
      rowKey: ["_time"],
      columnKey: ["_field"],
      valueColumn: "_value"
  )
```

**SQL (InfluxDB 3):**

```sql
SELECT time, host, usage, idle, temperature
FROM cpu
WHERE host = 'api-01'
  AND test_run = 'dup-01'
  AND time >= '2025-12-07T10:00:00Z'
  AND time <  '2025-12-07T10:00:00.000000001Z'
ORDER BY time
```

Query dùng range một nanosecond ở ví dụ v3 để cô lập timestamp. Khi viết fixture khác precision, thay range theo timestamp thực và precision đã gửi.

### 5.4 Test idempotency khi retry sau timeout

Mô phỏng tình huống server đã nhận write nhưng client mất response:

1. Gửi batch A.
2. Cố ý ngắt client hoặc timeout trước khi client ghi nhận response.
3. Gửi lại đúng payload A với cùng tags và timestamp.
4. Query lại và so sánh với expected behavior của product.
5. Kiểm tra agent/broker không tự sinh timestamp mới hoặc tag mới ở lần retry.

Đối với TSM, retry cùng identity giúp trạng thái field cuối có thể tái lập nếu payload bất biến. Với InfluxDB 3, replay payload giống hệt nhau an toàn hơn replay các phiên bản conflict; không dùng retry như một cách cập nhật giá trị mới tại cùng timestamp.

## 6. Kiểm thử dữ liệu muộn và ghi ngoài thứ tự

### 6.1 Ba tình huống phải tách riêng

- **Late arrival:** event xảy ra lúc T1 nhưng tới database lúc T3.
- **Out-of-order arrival:** gửi event time T3 trước T1 rồi mới gửi T2.
- **Backfill lịch sử:** ghi một khoảng thời gian cũ đã biết, thường theo batch/partition.

Cả ba đều có timestamp cũ so với thời điểm nhận, nhưng nguyên nhân và rủi ro khác nhau. Test cần ghi event_time, arrival_time, batch ID và nguồn phát để biết sample nào đến muộn.

### 6.2 Fixture out-of-order

Giả sử một sensor lấy mẫu mỗi phút. Gửi theo thứ tự arrival sau:

```text
# Arrival 1: event time 10:03
sensor_reading,device_id=sensor-01,test_run=late-01 temperature_c=23.8 1765101780000000000

# Arrival 2: event time 10:01 (late)
sensor_reading,device_id=sensor-01,test_run=late-01 temperature_c=23.1 1765101660000000000

# Arrival 3: event time 10:02 (late)
sensor_reading,device_id=sensor-01,test_run=late-01 temperature_c=23.4 1765101720000000000
```

Sau khi cả ba write thành công và có thể query, kết quả theo ORDER BY time phải là 10:01, 10:02, 10:03 với các giá trị tương ứng. Thứ tự arrival không được làm thay đổi event timestamp hoặc khiến test harness tự sắp xếp payload trước khi gửi.

### 6.3 Late data và retention

Một write có timestamp cũ không nhất thiết bị từ chối. Điều quan trọng là timestamp có nằm trong retention window và product có cho query dữ liệu đó hay không.

| Thế hệ | Hành vi cần kiểm thử |
|---|---|
| InfluxDB 1.x/2.x TSM | Point thuộc shard theo timestamp; retention enforcement xóa shard group đã hết hạn theo chu kỳ, không nhất thiết ngay tại thời điểm chạm mốc |
| InfluxDB 3 Core | Có thể nhận write ở bất kỳ thời điểm nào; database retention lọc point quá hạn khỏi query tại thời điểm truy vấn, dù file có thể còn trong storage trước khi cleanup |
| InfluxDB 3 Enterprise/Clustered | Xác minh database/table retention và garbage collection của đúng edition; expired data không còn queryable dù cleanup vật lý có thể diễn ra sau |

Với InfluxDB 2.x, retention enforcement mặc định chạy định kỳ; dữ liệu trong shard group còn query được cho tới khi shard group bị xóa. Với InfluxDB 3 Core, retention được áp dụng tại query time; retention period cấu hình khi tạo database và không thể đổi sau đó. Vì vậy, không dùng thời điểm file bị xóa vật lý làm assertion chung cho mọi version.

### 6.4 Test retention boundary

Tạo database/bucket test với retention đã biết, ví dụ 24 giờ. Tạo ba point:

- inside: timestamp hiện tại trừ 23 giờ.
- boundary: timestamp ngay tại hoặc sát mốc hiện tại trừ 24 giờ.
- expired: timestamp hiện tại trừ 25 giờ.

Ghi cả ba và query riêng. Kỳ vọng inside query được; expired không query được nếu vượt retention. Với boundary, ghi rõ quy tắc inclusive/exclusive và sai số clock; không dùng một timestamp sát biên nếu chưa đồng bộ clock. Chạy lại query sau chu kỳ retention enforcement ở TSM để xác minh quá trình xóa shard group.

Trong InfluxDB 3 Core, expired point có thể bị lọc khỏi query ngay cả khi object vẫn tồn tại trong một khoảng thời gian. Test query visibility và physical cleanup thành hai assertion riêng.

## 7. Kiểm thử timestamp, late arrival và precision

### 7.1 Ghi dữ liệu có event time cũ

Trong test, gửi một line protocol có timestamp cũ hơn điểm mới nhất nhưng vẫn nằm trong retention window. Sau write, query toàn khoảng thời gian và xác minh point xuất hiện đúng tại event time, không phải arrival time.

Ví dụ ghi vào InfluxDB OSS 2.x:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=ORG&bucket=telemetry&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-binary @late-points.lp
```

Ví dụ ghi vào InfluxDB 3 Core native API:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-binary @late-points.lp
```

Dùng timestamp tường minh và precision khớp payload. Nếu dùng v1/v2 compatibility endpoint của InfluxDB 3, precision syntax theo API đó; không dùng tên precision của native v3 API một cách máy móc.

### 7.2 Assertions cho late data

- Point có timestamp cũ nhưng nằm trong retention vẫn query được.
- Query sắp xếp theo event time, bất kể thứ tự request.
- Sample đến muộn được tính vào bucket thời gian chứa event time, không phải bucket arrival time.
- Một late point có cùng measurement/table, tags và timestamp với point đã có phải được phân loại là duplicate, không phải event mới.
- Point ngoài retention không được xuất hiện trong query theo semantics của product.
- Write response và query visibility được kiểm tra riêng nếu dịch vụ có eventual consistency.

Với InfluxDB OSS 2.x, Cloud và OSS không có cùng timing đọc-sau-ghi: tài liệu Cloud mô tả write bất đồng bộ và eventual consistency; trong test Cloud, chờ read-after-write theo điều kiện đã xác định thay vì query ngay một lần rồi báo thiếu dữ liệu. Với OSS self-managed, API write xử lý đồng bộ và trả 2xx khi các point được ghi thành công.

### 7.3 Timestamp precision collision

Nếu nguồn phát hai sample khác nhau trong cùng một series nhưng client ghi timestamp ở độ phân giải quá thô, hai sample có thể bị làm tròn về cùng timestamp và trở thành duplicate identity.

Ví dụ thiết bị lấy mẫu cách nhau 200 microseconds nhưng client chỉ ghi precision milliseconds. Tùy cách làm tròn, hai sample có thể trùng thời điểm. Test cần:

1. Tạo hai event có event time cách nhau nhỏ hơn precision được chọn.
2. Ghi với precision thô và xác định chúng có va chạm identity không.
3. Ghi lại với precision đủ chi tiết và so sánh.
4. Kiểm tra query point/field values theo semantics version.
5. Chọn precision thô nhất vẫn giữ được tính duy nhất của các observation cần phân biệt.

Không tăng precision giả tạo nếu nguồn không có độ chính xác đó. Nếu hai event nghiệp vụ thực sự khác nhau nhưng cùng timestamp, cần một event sequence/identity ở hệ thống nguồn; không tự thêm high-cardinality tag chỉ để né duplicate.

### 7.4 Late data và time-window aggregate

Test không chỉ kiểm tra point raw. Nếu pipeline downsample hoặc query dùng time window, ghi một point muộn vào bucket đã qua rồi xác minh aggregate của bucket đó được cập nhật theo chính sách hệ thống.

- Chạy aggregate trước khi gửi late point và lưu kết quả baseline.
- Gửi late point trong cùng time window.
- Chạy lại aggregate sau khi write có thể query.
- Xác minh count/sum/mean thay đổi đúng.
- Kiểm tra task/continuous query/rollup có chạy lại hoặc có cơ chế bù dữ liệu lịch sử không.

InfluxDB không tự đảm bảo mọi pipeline downsample bên ngoài sẽ tự tính lại bucket cũ. Nếu ứng dụng dùng task hoặc job chỉ xử lý cửa sổ mới nhất, cần test riêng late-data correction và backfill của job đó.

## 8. Kiểm thử counter tăng đơn điệu và reset

### 8.1 Xác định reset policy

Counter là số tích lũy từ một điểm khởi đầu. Khi service restart, counter có thể quay về 0 hoặc giá trị khởi tạo. Một cặp sample có delta âm có thể là:

- Counter reset do process restart.
- Counter wraparound khi đạt giới hạn bộ đếm hữu hạn.
- Dữ liệu đến sai thứ tự.
- Point bị ghi đè hoặc correction.
- Bug instrumentation làm counter giảm không hợp lệ.

Không tự động coi mọi delta âm là reset hợp lệ. Nếu có thể, lưu thêm process start time, boot ID hoặc reset event để phân biệt restart với dữ liệu sai. Giữ series identity ổn định theo host/instance; nếu đưa boot ID vào tag, mỗi lần restart sẽ thành series mới và query phải chủ động gộp các series đó.

### 8.2 Fixture counter

Dùng một host với counter request tăng dần rồi reset khi process restart:

```text
http_counter,host=api-01,test_run=counter-01 requests=1000i,process_start_time=1765098000i 1765101600000000000
http_counter,host=api-01,test_run=counter-01 requests=1250i,process_start_time=1765098000i 1765101660000000000
http_counter,host=api-01,test_run=counter-01 requests=1600i,process_start_time=1765098000i 1765101720000000000
http_counter,host=api-01,test_run=counter-01 requests=50i,process_start_time=1765101780i 1765101780000000000
http_counter,host=api-01,test_run=counter-01 requests=300i,process_start_time=1765101780i 1765101840000000000
```

Ở sample thứ tư, process_start_time thay đổi và requests giảm từ 1600 xuống 50. Đây là dấu hiệu restart trong fixture. Sample tiếp theo tăng từ 50 lên 300.

### 8.3 Các trường hợp counter bắt buộc

| Case | Dữ liệu | Expected |
|---|---|---|
| Monotonic | 100 → 150 → 240 | Delta 50 và 90 |
| Reset to zero | 100 → 150 → 0 → 20 | Đánh dấu reset; không tạo delta âm |
| Reset to initial non-zero | 100 → 150 → 5 → 25 | Dùng reset metadata hoặc policy đã chọn |
| Wraparound 32-bit | 4,294,967,290 → 3 | Delta qua wrap là 9 nếu counter unsigned 32-bit |
| Missing sample | 100 → 130 → 210 | Delta 30 và 80; rate dùng thời gian thực giữa hai sample |
| Out of order | 100@T1, 210@T3, 130@T2 | Sắp xếp theo event time trước khi tính delta |
| Hai host | host A và host B có counter riêng | Không lấy previous value của host này cho host kia |
| Gauge giảm | 80 → 30 | Giữ delta âm nếu đang đo gauge; không áp reset logic |

## 9. Truy vấn xác minh counter theo từng query engine

### 9.1 InfluxDB 3 SQL: LAG và GREATEST

InfluxDB 3 SQL không có built-in equivalent trực tiếp cho Flux increase() hoặc InfluxQL NON_NEGATIVE_DIFFERENCE(). Tài liệu hướng dẫn dùng window function LAG để lấy sample trước và GREATEST để chặn delta âm.

```sql
WITH ordered AS (
  SELECT
    time,
    host,
    requests,
    LAG(requests) OVER (
      PARTITION BY host
      ORDER BY time
    ) AS prev_requests
  FROM http_counter
  WHERE test_run = 'counter-01'
)
SELECT
  time,
  host,
  requests,
  prev_requests,
  GREATEST(requests - prev_requests, 0) AS non_negative_delta
FROM ordered
ORDER BY host, time
```

Với fixture 1000, 1250, 1600, 50, 300, delta theo chính sách này lần lượt là NULL/0, 250, 350, 0 và 250. Mẫu reset 50 bị tính 0; query không đếm phần tăng từ 0 đến 50. Đây là chính sách “bỏ qua transition reset”, không phải lúc nào cũng là tổng requests thực tế.

### 9.2 Chính sách reset-to-zero khi biết chắc counter khởi động lại từ 0

Nếu instrumentation xác nhận process restart và counter bắt đầu từ 0, có thể tính phần sau reset bằng giá trị hiện tại. Dùng process start time hoặc reset marker để xác nhận reset:

```sql
WITH ordered AS (
  SELECT
    time,
    host,
    requests,
    process_start_time,
    LAG(requests) OVER (
      PARTITION BY host
      ORDER BY time
    ) AS prev_requests,
    LAG(process_start_time) OVER (
      PARTITION BY host
      ORDER BY time
    ) AS prev_start_time
  FROM http_counter
  WHERE test_run = 'counter-01'
)
SELECT
  time,
  host,
  requests,
  CASE
    WHEN prev_requests IS NULL THEN NULL
    WHEN process_start_time <> prev_start_time THEN requests
    WHEN requests < prev_requests THEN requests
    ELSE requests - prev_requests
  END AS requests_increase
FROM ordered
ORDER BY host, time
```

Với fixture trên, delta sẽ là NULL, 250, 350, 50, 250. Nhánh so sánh process start time cho biết restart; nhánh requests nhỏ hơn previous là fallback phát hiện reset nếu metadata không hoàn chỉnh. Chỉ dùng nhánh này khi counter reset về 0 hoặc reset baseline đã biết. Nếu reset bắt đầu ở một giá trị khác 0, cần trừ reset baseline thực tế.

### 9.3 Wraparound với giới hạn đã biết

Nếu counter là unsigned 32-bit và wrap khi vượt 4,294,967,295, delta qua wrap được tính:

```text
delta = (4294967295 - previous) + 1 + current
```

Ví dụ previous = 4,294,967,290 và current = 3 thì delta là 9. Không dùng công thức này nếu counter thực tế là 64-bit, signed, hoặc reset do restart; trước hết phải biết loại counter và giới hạn của instrumentation.

### 9.4 Flux trên InfluxDB 2.x

Flux có hàm increase() trả về cumulative sum của non-negative differences giữa các giá trị kế tiếp. Đây là cách kiểm thử counter reset/wrap theo semantics của Flux:

```flux
from(bucket: "telemetry")
  |> range(
      start: 2025-12-07T09:59:00Z,
      stop: 2025-12-07T10:05:00Z
  )
  |> filter(fn: (r) =>
      r._measurement == "http_counter" and
      r._field == "requests" and
      r.host == "api-01"
  )
  |> sort(columns: ["_time"])
  |> increase()
```

Kiểm tra đúng phiên bản Flux và grouping trước khi dùng trong test suite. increase() là phép biến đổi tích lũy; không so trực tiếp với từng delta trong SQL mà phải so cùng cấp dữ liệu (per-sample delta hoặc cumulative total).

### 9.5 InfluxQL trên InfluxDB 1.x

InfluxQL có NON_NEGATIVE_DIFFERENCE() và NON_NEGATIVE_DERIVATIVE() để tính chênh lệch hoặc tốc độ không âm giữa các sample liên tiếp. Ví dụ:

```sql
SELECT NON_NEGATIVE_DIFFERENCE("requests")
FROM "http_counter"
WHERE time >= '2025-12-07T09:59:00Z'
  AND time <  '2025-12-07T10:05:00Z'
  AND "host" = 'api-01'
```

Để test rate, xác minh unit theo interval thực tế và cách query group time windows. Không giả định NON_NEGATIVE_DIFFERENCE, Flux increase và SQL GREATEST đều có output giống nhau tại điểm reset; chúng có semantics khác nhau và phải được so theo policy đã chọn.

### 9.6 Prometheus counter semantics

Nếu dữ liệu đến từ Prometheus exporter hoặc được đối chiếu với PromQL, kiểm tra bằng:

```promql
increase(http_requests_total{instance="api-01"}[5m])
rate(http_requests_total{instance="api-01"}[5m])
resets(http_requests_total{instance="api-01"}[5m])
```

Prometheus rate()/increase() tự điều chỉnh counter reset và extrapolate tới biên time range; kết quả increase có thể là số thực dù counter tăng theo số nguyên. Không đòi hỏi kết quả phải bằng tổng các delta thô nếu cửa sổ, scrape interval hoặc extrapolation khác nhau. Dùng cùng raw samples và cùng time window khi so sánh.

### 9.7 Tránh sai lệch do LAG thiếu sample trước cửa sổ

Nếu lọc time range quá sớm rồi mới gọi LAG, sample đầu tiên trong cửa sổ không có previous value để so. Với SQL, tính LAG trên tập dữ liệu bao gồm ít nhất một sample trước start time, rồi mới lọc kết quả ở outer query. Khi test, tạo một sample ngay trước boundary để xác minh phép tính đầu cửa sổ.




## 10. Ma trận system test tổng hợp

Ma trận dưới đây giúp không bỏ sót các tổ hợp quan trọng. Mỗi test nên chạy trên đúng product/version đang triển khai, và duplicate conflict phải chạy riêng cho từng thế hệ.

| ID | Tình huống | Thao tác | Assertion chính |
|---|---|---|---|
| DUP-01 | Replay nguyên payload | Ghi hai lần cùng identity, cùng field values | Một identity; values không đổi |
| DUP-02 | Merge field | Ghi lần hai với field key mới | Field set có union theo semantics |
| DUP-03 | Conflict field trên TSM | Ghi cùng identity, field value mới | Write mới thắng |
| DUP-04 | Conflict field trên v3 | Ghi cùng identity, field value khác | Không assert giá trị thắng; xác nhận ứng dụng không dựa overwrite |
| DUP-05 | Khác tag | Đổi host/device tag | Point identity khác |
| DUP-06 | Khác timestamp | Giữ tags, đổi timestamp | Point identity khác |
| DUP-07 | Timestamp precision collision | Ghi hai event gần nhau với precision thô | Phát hiện collision hoặc xác minh không collision |
| LATE-01 | Out-of-order | Gửi T3, T1, T2 | Query theo time trả T1, T2, T3 |
| LATE-02 | Late trong retention | Ghi event time cũ nhưng còn hạn | Point query được tại event time |
| LATE-03 | Quá retention | Ghi timestamp ngoài retention | Không xuất hiện trong query theo product semantics |
| LATE-04 | Boundary retention | Ghi sát mốc hết hạn | Kết quả đúng theo boundary và clock |
| LATE-05 | Late vào aggregate đã chạy | Ghi bổ sung point cho bucket cũ | Rollup/query aggregate được cập nhật hoặc backfill có thể chạy |
| CNT-01 | Counter tăng đều | Ghi dãy monotonic | Delta/rate đúng |
| CNT-02 | Reset về 0 | Giảm counter kèm restart marker | Reset được nhận diện; không tạo delta âm |
| CNT-03 | Reset không có marker | Counter giảm nhưng thiếu metadata | Phân loại anomaly; không tự kết luận restart |
| CNT-04 | Wraparound | Vượt max của counter hữu hạn | Delta đúng theo modulus đã biết |
| CNT-05 | Missing sample | Có khoảng trống thời gian | Delta đúng; rate dùng thời gian thực giữa hai sample |
| CNT-06 | Nhiều host | Interleave samples nhiều host | LAG partition riêng, không trộn series |
| CNT-07 | Gauge giảm | Gauge giảm tự nhiên | Giá trị giảm được giữ, không bị reset filter |
| CNT-08 | Sample out-of-order | Counter đến sai thứ tự arrival | Delta tính theo event time sau khi sort |

Không gộp tất cả test thành một fixture duy nhất. Khi một test fail, cần biết lỗi thuộc duplicate identity, timestamp, retention hay counter semantics.

## 11. Cách tổ chức test harness

### 11.1 Mỗi test case cần có dữ liệu và oracle

Một test case tự động nên mô tả:

- ID và mục đích.
- Product/version/API.
- Database/bucket và measurement/table.
- Line protocol fixture và thứ tự gửi.
- Timestamp precision và timezone.
- Expected point identity.
- Expected field values hoặc policy không xác định.
- Query xác minh.
- Timeout/wait condition cho read-after-write.
- Cleanup scope.

Với InfluxDB 3 duplicate field conflict, oracle phải biểu đạt “giá trị không xác định/không được dựa vào” thay vì kỳ vọng một literal value. Test đúng ở đây có thể là kiểm tra ứng dụng không sử dụng overwrite để giữ latest state.

### 11.2 Trình tự chạy

1. Tạo namespace test và ghi version/retention/config.
2. Ghi baseline fixture, lưu payload hash và response.
3. Gửi duplicate/replay hoặc late/counter fixture theo đúng thứ tự arrival.
4. Lưu từng response status và response body, kể cả warning/partial rejection.
5. Chờ điều kiện query visibility đạt được; dùng poll có timeout thay vì sleep cố định.
6. Chạy query xác minh với time range cố định.
7. Canonicalize kết quả theo tag set và timestamp trước khi so.
8. Đánh giá expected result theo product/version.
9. Lưu report PASS/FAIL, raw query output và log.
10. Dọn namespace test sau khi evidence đã được lưu.

Nếu một write trả HTTP 400, đọc body để xác định toàn bộ batch bị reject hay có partial write. Không retry mù một batch partial vì có thể gửi lại các point đã accepted.

### 11.3 Pseudocode test duplicate

```text
given fixture A with identity (measurement, tags, timestamp)
write A
wait until A is queryable
write A again
wait until write visibility is confirmed
actual = query point by exact identity
assert actual identity exists
assert actual fields match version-specific duplicate semantics
record request IDs, responses, query result and version
```

### 11.4 Pseudocode test late arrival

```text
given points P1@T1, P2@T2, P3@T3 where T1 < T2 < T3
send P3 first
send P1 second
send P2 third
wait until all writes are queryable
actual = query [T1, T3] ORDER BY time
assert timestamps(actual) == [T1, T2, T3]
assert values(actual) == [value1, value2, value3]
assert arrival order did not replace event time
```

### 11.5 Pseudocode test counter reset

```text
given one host with counter samples 1000, 1250, 1600, 50, 300
mark process restart between 1600 and 50
write samples with event timestamps
query ordered samples and previous values
calculate delta using the selected reset policy
assert no negative delta is counted as a normal increase
assert post-reset increase matches policy (0 or 50)
assert host partitions are independent
```

## 12. Kiểm thử end-to-end qua Telegraf và pipeline ingest

Nếu dữ liệu đi qua Telegraf, broker hoặc processor trước khi vào InfluxDB, test phải chạy cả hai cấp: kiểm thử trực tiếp database và kiểm thử toàn pipeline. Một fixture đúng khi gửi trực tiếp có thể bị thay timestamp, đổi field type, filter hoặc aggregate trước khi tới output.

### 12.1 Kiểm tra Telegraf không làm thay đổi identity

- Xác minh measurement/table, tags và timestamp sau processor.
- Xác minh mỗi retry giữ nguyên event time và tag set.
- Xác minh hai lần collect cùng một event không tự thêm tag ngẫu nhiên.
- Kiểm tra field type không đổi giữa các lần scrape.
- Kiểm tra output buffer, retry và dropped metrics khi destination tạm ngắt.
- Nếu dùng aggregator, ghi rõ aggregator có biến counter thành delta hoặc reset state giữa flush hay không.

Trong test, lưu line protocol ngay trước output nếu pipeline cho phép debug an toàn. So payload này với fixture gốc để tìm thay đổi do processor hoặc serializer.

### 12.2 Mô phỏng restart và outage

1. Bắt đầu gửi counter tăng dần qua agent.
2. Restart service/exporter và xác minh counter reset marker hoặc process start time thay đổi.
3. Tạm ngắt mạng tới InfluxDB trong khi source tiếp tục phát metric.
4. Khôi phục kết nối và xác minh agent gửi bù với timestamp gốc.
5. So sánh raw sample trước/sau outage để phát hiện duplicate, gap hoặc timestamp mới bị gán.
6. Kiểm tra buffer không đầy và không drop dữ liệu cũ.
7. Chạy query counter increase sau khi backlog được gửi hết.

Nếu agent restart làm mất memory buffer, test phải phát hiện gap và báo đúng giới hạn durability. Không kỳ vọng database tự khôi phục sample mà client chưa bao giờ gửi.

### 12.3 Kiểm tra retry không làm đổi timestamp

Một lỗi phổ biến là client tạo timestamp mới ở mỗi lần retry. Khi đó hai request không còn cùng point identity và duplicate test sẽ không phát hiện replay. Event ID, payload và timestamp phải được tạo một lần ở producer rồi giữ nguyên qua mọi lần gửi lại.

## 13. Evidence, log và báo cáo kết quả

Một kết quả PASS phải có thể tái lập. Lưu tối thiểu:

| Evidence | Nội dung |
|---|---|
| Environment | Product/edition/version, build, storage engine |
| Test identity | Run ID, test ID, database/bucket, measurement/table |
| Fixture | Line protocol, timestamp precision, payload hash |
| Delivery | Request ID, arrival order, HTTP status, response body, retry |
| Query | Query language, query text/version, time range |
| Result | Rows/points, fields, tags, timestamps, aggregate |
| Policy | Duplicate semantics, retention, counter reset/wrap policy |
| Timing | Event time, arrival time, query-visible time, duration |
| Outcome | PASS/FAIL, expected vs actual, defect link, owner |

Không ghi API token hoặc secret vào log/test report. Nếu response body có line protocol nhạy cảm, redaction theo chính sách trước khi lưu artifact.

### 13.1 Mẫu test report

```yaml
test_run:
  id: influx-system-test-2026-12-07-01
  product: influxdb-3-core
  version: "3.x"
  database: telemetry_test
  timestamp_precision: nanosecond

cases:
  - id: DUP-01
    scenario: exact-replay
    expected: same-point-identity
    result: PASS

  - id: DUP-04
    scenario: conflicting-field-overwrite
    expected: non-deterministic-value
    result: PASS

  - id: LATE-02
    scenario: late-write-inside-retention
    expected: queryable-at-event-time
    result: PASS

  - id: CNT-02
    scenario: counter-reset-to-zero
    reset_policy: count-current-after-confirmed-restart
    expected_delta: 50
    result: PASS
```

Mẫu trên chỉ minh họa cấu trúc. Kết quả thực phải lấy từ test run, không copy các giá trị PASS mặc định. Với test conflict không xác định trên InfluxDB 3, PASS nghĩa là hệ thống không phụ thuộc vào giá trị overwrite cụ thể và vẫn bảo toàn hành vi nghiệp vụ theo thiết kế.

## 14. Failure injection và negative tests

Ngoài fixture bình thường, chạy các lỗi có chủ đích trong môi trường test:

- **Timeout sau khi server nhận write:** retry cùng payload và xác minh identity không đổi.
- **Outage trước khi server nhận write:** xác minh retry/backoff và không có gap sau phục hồi.
- **Partial batch reject:** gửi batch có một dòng sai; kiểm tra response body, accepted/rejected count và retry đúng phần.
- **Timestamp precision sai:** gửi timestamp milliseconds nhưng khai báo nanoseconds; phát hiện dữ liệu lệch thời gian.
- **Clock skew:** dịch event clock vài phút; kiểm tra cảnh báo late/future data.
- **Retention boundary:** gửi point vừa trong và vừa ngoài retention.
- **Counter restart không marker:** tạo delta âm nhưng không có process start time; test phải đánh dấu anomaly thay vì tự khẳng định reset.
- **Counter wrap:** kiểm tra modulus đúng với width của counter.
- **Field type conflict:** ghi counter lúc integer, lúc float/string; xác minh lỗi bị phát hiện và không âm thầm làm sai query.
- **Duplicate trong cùng batch:** gửi hai dòng cùng identity trong một payload; kiểm tra semantics và error handling theo API/version.

Negative test cần xác minh lỗi được quan sát và phân loại. Không chỉ assert rằng request trả non-2xx; phải xác định dữ liệu nào đã được ghi, dữ liệu nào bị reject và liệu retry có an toàn không.

## 15. Tiêu chí chấp nhận hệ thống

Có thể dùng các gate sau trước khi release pipeline:

1. Duplicate replay được xử lý đúng theo semantics của product/version; không có giả định last-write-wins ngoài nơi được bảo đảm.
2. Tag/timestamp thay đổi tạo identity mới đúng dự kiến; field set union được kiểm tra.
3. Late data trong retention xuất hiện ở event time chính xác.
4. Data ngoài retention không xuất hiện trong query; physical cleanup được kiểm tra riêng theo version.
5. Timestamp precision không tạo collision ngoài chủ đích.
6. Counter monotonic tạo delta/rate đúng; reset và wraparound được phân loại theo policy đã chọn.
7. Gauge giảm không bị xử lý như counter reset.
8. LAG/window query partition theo đúng host/device và có sample trước time range khi cần.
9. Telegraf/broker retry giữ nguyên event timestamp và không drop buffer âm thầm.
10. Tất cả test evidence có version, fixture, query và expected policy để tái lập.

Nếu một gate fail, giữ rollout ở trạng thái chưa đạt; sửa instrumentation, ingest path, retention hoặc query rồi chạy lại đúng test liên quan. Không nới expected result chỉ để chuyển test sang PASS.

## 16. Lỗi kiểm thử thường gặp

1. **Chỉ đếm số request hoặc HTTP 2xx.** Write thành công không chứng minh point identity và field values đúng.
2. **Coi field set là một phần của identity.** Thêm field không tạo point mới; cùng measurement/table, tags và timestamp vẫn là duplicate.
3. **Áp dụng kỳ vọng TSM cho InfluxDB 3.** TSM conflict favor write mới; v3 conflict không xác định.
4. **Retry với timestamp mới.** Mỗi retry tạo identity mới và có thể nhân đôi dữ liệu.
5. **Thêm tag ngẫu nhiên cho từng lần thử.** Test vô tình biến duplicate thành các series khác nhau.
6. **Gửi timestamp nhưng khai báo sai precision.** Dữ liệu có thể nằm ở thời điểm cách xa nhiều năm.
7. **Dùng arrival time thay event time.** Late data bị gán vào bucket hiện tại và làm sai lịch sử.
8. **Kết luận late write bị mất vì query ngay sau request.** Cloud/TSM có thể eventual-consistent; cần điều kiện read-after-write phù hợp.
9. **Không xét retention khi ghi lịch sử.** Write có thể được nhận nhưng point ngoài retention không query được.
10. **Đợi file bị xóa vật lý để test retention.** TSM xóa shard group theo chu kỳ; v3 có thể lọc ở query time trước khi cleanup.
11. **Dùng delta âm như counter increase.** Restart/wrap cần policy riêng; gauge âm không phải lỗi.
12. **Dùng GREATEST(delta, 0) rồi tuyên bố đã đếm đủ sau reset.** Cách này bỏ qua giá trị counter tại sample reset; nếu muốn tính phần từ zero, cần reset marker và policy khác.
13. **Gộp nhiều host trước khi tính rate.** Phải phát hiện reset trên từng series trước khi aggregate.
14. **Lọc time range trước khi gọi LAG.** Sample đầu cửa sổ có thể thiếu previous value.
15. **Dùng Prometheus increase để so trực tiếp với SQL delta.** Prometheus extrapolate range; SQL delta theo cặp sample, semantics không giống nhau.
16. **Không lưu raw fixture và response body.** Không thể tái lập lỗi partial write hoặc retry.

## 17. Checklist kiểm thử điểm trùng, dữ liệu muộn và counter reset

- [ ] Đã ghi rõ InfluxDB product, edition, version và storage engine.
- [ ] Đã xác định database/bucket, measurement/table và retention.
- [ ] Đã định nghĩa point identity bằng measurement/table, tag set và timestamp.
- [ ] Đã cố định tag set và timestamp của fixture qua các lần retry.
- [ ] Đã kiểm tra replay cùng payload.
- [ ] Đã kiểm tra duplicate thêm field mới và union field set.
- [ ] Đã kiểm tra conflict cùng field theo semantics của từng version.
- [ ] Không assert last-write-wins cho InfluxDB 3.
- [ ] Đã kiểm tra tag khác và timestamp khác tạo point identity khác.
- [ ] Đã kiểm tra timestamp precision collision.
- [ ] Đã phân biệt event time với arrival/processing time.
- [ ] Đã gửi fixture out-of-order và query theo timestamp.
- [ ] Đã test late point trong retention window.
- [ ] Đã test point sát retention boundary.
- [ ] Đã test point ngoài retention và query visibility.
- [ ] Đã tách query visibility khỏi physical cleanup.
- [ ] Đã kiểm tra late point cập nhật aggregate/rollup cũ.
- [ ] Đã xác định metric nào là counter và metric nào là gauge.
- [ ] Đã test counter tăng đơn điệu.
- [ ] Đã test reset có restart marker/process start time.
- [ ] Đã test reset không có marker và phân loại anomaly.
- [ ] Đã test wraparound với đúng maximum value.
- [ ] Đã test missing sample và rate theo elapsed time thực.
- [ ] Đã test nhiều host/device để bảo đảm partition độc lập.
- [ ] Đã kiểm tra InfluxQL/Flux/SQL/PromQL theo đúng semantics.
- [ ] Đã kiểm tra Telegraf/broker retry giữ nguyên event timestamp.
- [ ] Đã lưu response status/body, fixture hash và query output.
- [ ] Đã có test report ghi product/version, policy và kết quả.
- [ ] Đã có ngưỡng PASS/FAIL và quy trình rerun khi test fail.

## 18. Kết luận

Kiểm thử điểm trùng phải dựa trên identity của point, không dựa trên số lần gửi. InfluxDB 1.x/2.x TSM merge field set và cho write mới thắng khi cùng field key xung đột; InfluxDB 3 merge field nhưng không bảo đảm giá trị conflict nào được giữ. Retry vì vậy phải giữ payload bất biến, còn dữ liệu trạng thái cần append-only hoặc một mô hình version/event rõ ràng.

Kiểm thử dữ liệu muộn phải tách event time khỏi arrival time, xác minh timestamp precision, retention và query window. Một point cũ vẫn có thể được nhận nhưng không query được nếu nằm ngoài retention; thời điểm xóa vật lý khác nhau theo engine. Kiểm thử counter phải xác định reset, wraparound và missing sample theo metadata và policy; không áp counter logic cho gauge. SQL LAG, Flux increase, InfluxQL NON_NEGATIVE_DIFFERENCE và Prometheus increase/rate không có cùng semantics, nên expected result phải được viết riêng cho từng query engine.

Một bộ system test tốt giữ fixture cố định, chạy trên đúng version, lưu raw evidence và xác minh cả write path lẫn query result. Khi những test này pass trong điều kiện retry, late arrival, restart và retention thật, đội vận hành mới có cơ sở tin cậy vào số liệu dashboard, alert và báo cáo nghiệp vụ.

### Tài liệu tham khảo chính thức

- [InfluxDB 1.x — Line protocol reference and duplicate points](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB OSS 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 2.x — FAQ: timestamp precision and historical data](https://docs.influxdata.com/influxdb/v2/reference/faq/).
- [InfluxDB OSS 2.x — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [InfluxDB 3 Core — Compare values and handle counter resets with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/compare-values/).
- [Flux — increase() function](https://docs.influxdata.com/flux/v0/stdlib/universe/increase/).
- [Prometheus — Query functions: increase(), rate(), resets()](https://prometheus.io/docs/prometheus/latest/querying/functions/).
