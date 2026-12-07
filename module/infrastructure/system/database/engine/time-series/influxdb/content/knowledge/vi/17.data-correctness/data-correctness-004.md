# Phát hiện và xử lý dữ liệu thiếu, trùng và đến muộn

> **Chương:** Tính đúng đắn dữ liệu  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Nhận diện dữ liệu thiếu, duplicate và late arrival trong pipeline time-series; phân biệt event time với ingestion time; hiểu point identity theo thế hệ InfluxDB; phát hiện khoảng trống, đo độ trễ, xử lý retry, backfill và kiểm soát chất lượng dữ liệu.

## 1. Ba dạng sai lệch thường gặp

Một cảm biến gửi dữ liệu mỗi 10 giây có thể mất kết nối 5 phút. Một gateway có thể gửi lại batch sau timeout dù server đã ghi. Một thiết bị offline có thể gửi các mẫu lịch sử khi kết nối trở lại. Ba tình huống này có biểu hiện khác nhau:

| Vấn đề | Dấu hiệu | Rủi ro |
|---|---|---|
| **Thiếu dữ liệu (missing)** | Không có điểm trong khoảng lẽ ra phải có dữ liệu | Biểu đồ có khoảng trống, aggregate và cảnh báo sai |
| **Dữ liệu trùng (duplicate)** | Một event hoặc point được gửi nhiều lần | Đếm sự kiện hai lần hoặc ghi đè/ghép sai giá trị |
| **Dữ liệu đến muộn (late arrival)** | Event time cũ nhưng hệ thống chỉ nhận sau đó | Aggregate đã chốt bị thiếu, thứ tự xử lý sai |

Cần phân biệt **out-of-order** với duplicate. Nếu collector nhận event có timestamp 10:00:20 trước event 10:00:10 thì đây là hai sự kiện khác nhau đến sai thứ tự, không phải bản sao.

Một pipeline đáng tin cậy phải biết lịch phát dữ liệu, giữ timestamp sự kiện, có định danh event ổn định và theo dõi write/retry. Không nên giả định mọi điểm luôn đến đúng giờ, đúng một lần và theo đúng thứ tự.

## 2. Event time và ingestion time

### 2.1. Event time là thời điểm quan sát xảy ra

Event time là timestamp của phép đo hoặc sự kiện tại nguồn: lúc cảm biến đo nhiệt độ, máy đếm sản phẩm, cửa mở hoặc request hoàn tất. Trong InfluxDB, đây là timestamp của point và trở thành cột time khi truy vấn SQL trên InfluxDB 3.

Ví dụ: cảm biến đo 29,4°C lúc 08:00:00 UTC nhưng gateway mất kết nối. Gateway gửi lại mẫu lúc 08:00:30. Thời điểm đúng của phép đo vẫn là 08:00:00. Nếu thay event time bằng thời gian gửi, dữ liệu sẽ xuất hiện muộn 30 giây và làm sai tương quan với các nguồn khác.

### 2.2. Ingestion time là lúc hệ thống nhận dữ liệu

Ingestion time trả lời “hệ thống nhận được dữ liệu khi nào?”. Khi cần đo late arrival, giữ cả hai mốc:

- **time:** event time, dùng cho truy vấn chuỗi thời gian.
- **received_at_ns:** thời điểm nhận, lưu thành field integer nanosecond.
- **ingest_lag_ms:** độ trễ giữa thời điểm nhận và event time, có thể tính tại producer.

Ví dụ line protocol:

```text
sensor_events,event_id=evt-104,device_id=s07 event_type="door_open",value=1i,received_at_ns=1735689630000000000i,ingest_lag_ms=30000i 1735689600000000000
```

Timestamp cuối dòng là event time 2025-01-01T00:00:00Z; field received_at_ns tương ứng 2025-01-01T00:00:30Z. Độ trễ là 30.000 ms. Khi ghi, precision của timestamp phải khớp endpoint/client đang sử dụng.

### 2.3. Nếu bỏ timestamp, InfluxDB dùng thời gian nhận

Line protocol cho phép bỏ timestamp. Khi đó InfluxDB dùng thời gian UTC của host server tại lúc ghi. Cách này không phù hợp với batch lịch sử, gateway retry hoặc thiết bị gửi bù dữ liệu.

Nếu event time quan trọng, hãy truyền timestamp rõ ràng. Đồng bộ đồng hồ thiết bị, gateway và server bằng NTP hoặc cơ chế tương đương; timestamp đúng cú pháp vẫn có thể sai nghiệp vụ nếu đồng hồ nguồn lệch.

### 2.4. Kiểm tra precision và clock skew

Một timestamp Unix có thể biểu diễn giây, millisecond, microsecond hoặc nanosecond. Nếu producer gửi millisecond nhưng API hiểu là nanosecond, điểm sẽ nằm gần epoch năm 1970. Nếu precision bị khai báo quá lớn, timestamp có thể nhảy xa vào tương lai.

Trước khi ingest, xác định đơn vị timestamp ở producer, endpoint precision, timezone, clock synchronization và khoảng thời gian hợp lý. InfluxDB 3 Core có chế độ auto-detect ở API v3 write; API tương thích v1/v2 có quy tắc riêng. Trong production, precision tường minh giúp tránh thay đổi client làm dịch chuyển toàn bộ dữ liệu.

## 3. Phát hiện dữ liệu thiếu

### 3.1. Xác định lịch phát trước khi cảnh báo

Không phải mọi khoảng trống đều là mất dữ liệu. Cảm biến gửi mỗi 10 giây có thể được kỳ vọng tạo 360 mẫu/giờ. Thiết bị chỉ phát khi trạng thái đổi có thể im lặng 30 phút mà vẫn bình thường.

Cần xác định:

- Chu kỳ thu thập hoặc điều kiện phát event.
- Danh sách thiết bị/series cần hoạt động.
- Lịch bảo trì và thời gian thiết bị tắt có chủ đích.
- Mức trễ mạng và retry bình thường.
- Retention có thể làm dữ liệu cũ không còn truy vấn được.

Chỉ khi có lịch kỳ vọng mới phân biệt được “không có sự kiện” với “đáng lẽ phải có dữ liệu nhưng không thấy”.

### 3.2. Nguyên nhân phổ biến

| Nguyên nhân | Dấu hiệu cần kiểm tra |
|---|---|
| Cảm biến mất nguồn hoặc mạng | Nhiều thiết bị cùng gateway ngừng gửi |
| Collector/Telegraf dừng | Nhiều measurement cùng mất dữ liệu |
| Buffer đầy hoặc batch bị drop | Log retry, queue overflow hoặc dropped metrics |
| API từ chối write | HTTP status và response body có line bị reject |
| Timestamp sai precision | Điểm xuất hiện ở thời gian rất xa hiện tại |
| Schema/type conflict | Một phần point bị từ chối do kiểu field |
| Query filter sai | Dữ liệu vẫn tồn tại nhưng ngoài time range/tag filter |
| Retention hết hạn | Điểm cũ không còn truy vấn được |

Không kết luận sensor chết chỉ vì query rỗng. Kiểm tra nguồn phát, hàng đợi, phản hồi write và query độc lập theo thời gian.

### 3.3. Dùng date_bin_gapfill trên InfluxDB 3 Core

SQL function date_bin_gapfill tạo các cửa sổ thời gian đều nhau. Nếu một cửa sổ không có hàng, hàm thêm hàng với timestamp đầu cửa sổ và aggregate columns là NULL. Hàm yêu cầu time bounds trong WHERE.

Ví dụ cảm biến dự kiến gửi mỗi 10 giây, kiểm tra theo cửa sổ 5 phút:

```sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS window_start,
    device_id,
    COUNT(temp_c) AS sample_count
FROM sensor_readings
WHERE time >= TIMESTAMP '2026-12-07T00:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T01:00:00Z'
GROUP BY window_start, device_id
ORDER BY device_id, window_start;
```

Một cửa sổ 5 phút có khoảng 30 mẫu nếu chu kỳ là 10 giây. Cách đọc:

- sample_count gần 30: dữ liệu gần đủ theo lịch.
- sample_count thấp: có thể mất một phần mẫu, trễ hoặc lịch gửi không đều.
- sample_count NULL: bucket được gapfill nhưng không có dữ liệu aggregate.
- Không có hàng cho một device_id trong toàn khoảng: thiết bị có thể không có bất kỳ mẫu nào hoặc không thuộc tập group được tạo.

Gapfill chỉ tạo cửa sổ cho nhóm có thể suy ra từ dữ liệu đầu vào. Nếu một thiết bị hoàn toàn im lặng, hãy đối chiếu inventory/heartbeat; database không tự biết thiết bị đó phải tồn tại.

### 3.4. Cách tiếp cận ở InfluxDB 1.x và 2.x

| Thế hệ | Cách tiếp cận |
|---|---|
| InfluxDB 1.x | InfluxQL GROUP BY time() và fill(null) |
| InfluxDB 2.x OSS/TSM | Flux aggregateWindow() với createEmpty: true cho aggregate phù hợp |
| InfluxDB 3 Core | SQL date_bin_gapfill() với time bounds và GROUP BY |

Ví dụ InfluxQL:

```sql
SELECT COUNT("temp_c")
FROM "sensor_readings"
WHERE time >= now() - 1h
GROUP BY time(5m), "device_id" fill(null);
```

Ví dụ Flux 2.x:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(every: 5m, fn: count, createEmpty: true)
```

Kết quả empty window phụ thuộc cấu trúc series, group key, loại hàm và phiên bản engine. Kiểm tra output trên phiên bản đang chạy. Với sensor hoàn toàn không có dữ liệu trong khoảng, đối chiếu thêm danh sách thiết bị kỳ vọng.

### 3.5. Không biến giá trị suy diễn thành phép đo gốc

Trong InfluxDB 3, interpolate() có thể nội suy giữa hai giá trị; locf() mang giá trị gần nhất về phía trước. Đây là cách tạo chuỗi liên tục cho một số phân tích/hiển thị, không phục hồi phép đo đã mất.

- Giữ raw data gốc và đánh dấu giá trị được nội suy/giữ lại.
- Không ghi giá trị suy diễn vào bảng raw như thể sensor đã đo.
- Đặt giới hạn độ tuổi cho LOCF; giá trị quá cũ phải hiện stale/missing.
- Báo riêng số bucket thiếu và số bucket được điền.

LOCF có thể hợp lý với một gauge thay đổi chậm, nhưng có thể che giấu sự cố ở cảm biến rung, xung, dòng điện hoặc event count. Không nội suy counter hay sự kiện rời rạc nếu chưa có quy tắc nghiệp vụ rõ.

## 4. Dữ liệu trùng và point identity

### 4.1. Point được nhận diện bằng table/measurement, tag set và timestamp

Trong InfluxDB, point được nhận diện bởi measurement/table, tag set và timestamp. Field set mô tả các giá trị của point, không tham gia tạo danh tính.

```text
cpu,host=api-01 usage_user=21.4,usage_idle=78.6 1735689600000000000
cpu,host=api-01 usage_user=21.4,usage_idle=78.6 1735689600000000000
```

Hai dòng trên có cùng identity. InfluxDB không giữ hai bản ghi riêng chỉ vì chúng được gửi trong hai request khác nhau.

Hai phép đo hợp lệ cùng rơi vào một timestamp do precision quá thô cũng có thể bị coi là duplicate. Nếu cần phân biệt chúng, phải thiết kế event identity và timestamp phù hợp trước khi ingest.

### 4.2. Nguyên nhân duplicate

- Client timeout sau khi server đã ghi rồi retry cùng batch.
- Gateway gửi lại message vì chưa nhận ACK.
- Hai collector cùng thu thập một nguồn.
- Replay/backfill chạy lại cùng time range.
- Timestamp bị làm tròn khiến nhiều mẫu cùng series rơi vào một mốc.
- Producer tái sử dụng event ID hoặc sequence number sai.

Retry là cơ chế bình thường để tăng độ tin cậy, nhưng cần event ID ổn định và hiểu semantics duplicate của phiên bản InfluxDB.

### 4.3. Duplicate field conflict khác nhau theo thế hệ

| Hành vi | InfluxDB 1.x/2.x OSS (TSM) | InfluxDB 3 Core |
|---|---|---|
| Identity | Measurement + tag set + timestamp | Table + tag set + timestamp |
| Gửi lại cùng identity | Hợp nhất field set cũ và mới | Hợp nhất field set của các lần ghi trùng |
| Cùng field key có giá trị khác | Giá trị lần ghi mới thắng | Không bảo đảm giá trị nào được giữ |
| Thêm field version có tạo point mới? | Không | Không |
| Dùng overwrite để sửa lịch sử | Có semantics ghi mới thắng, nhưng vẫn phải quản lý thứ tự write | Không; kết quả ghi đè không xác định |

Với InfluxDB 3 Core, không dựa vào việc chờ vài giây rồi ghi lại để buộc bản mới thắng. Buffer, snapshot, compaction và node nhận write có thể làm kết quả không xác định. Khi cần lưu lịch sử chỉnh sửa, dùng mô hình append-only.

### 4.4. Field event_id không làm point trở nên duy nhất

Hai dòng sau vẫn có cùng identity vì event_id là field:

```text
machine_events,device_id=s07 event_id="evt-104",value=1i 1735689600000000000
machine_events,device_id=s07 event_id="evt-104",value=0i 1735689600000000000
```

Thêm hoặc thay field event_id, version hay delivery_count không tạo point identity mới. Trên InfluxDB 3 Core, xung đột giá trị value còn không có quy tắc last-write-wins đáng tin cậy.

Nếu cần event ID tham gia nhận diện point trong InfluxDB 3, đặt nó trong tag set hoặc dùng timestamp riêng phù hợp. Với InfluxDB 1.x/2.x, tag cardinality rất cao có thể làm tăng chi phí index; cân nhắc dedup ledger ở message broker hoặc database giao dịch.

### 4.5. Idempotent retry và audit từng lần giao nhận là hai yêu cầu khác nhau

- **Idempotent retry:** gửi lại cùng event và cùng identity không tạo thêm một event logic. Dùng event ID ổn định ở producer/consumer và dedup ledger hoặc cơ chế kiểm tra trước khi ghi.
- **Audit mọi lần giao nhận:** cần lưu mỗi delivery để điều tra retry và độ trễ. Mỗi delivery phải có identity riêng, chẳng hạn delivery_id riêng; khi query, nhóm theo event_id.

Ví dụ line protocol trên InfluxDB 3 Core khi cần lưu từng lần giao nhận:

```text
machine_events,event_id=evt-104,device_id=s07,delivery_id=try-001 event_type="door_open",value=1i 1735689600000000000
machine_events,event_id=evt-104,device_id=s07,delivery_id=try-002 event_type="door_open",value=1i 1735689600000000000
```

Hai hàng khác nhau vì delivery_id nằm trong tag set. Kiểm tra số lần giao nhận:

```sql
SELECT event_id, COUNT(*) AS delivery_count
FROM machine_events
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-02T00:00:00Z'
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Nếu hai lần retry dùng lại cùng delivery_id, chúng lại có cùng identity và được gộp. Với TSM 1.x/2.x, cân nhắc cardinality của tag và ưu tiên dedup ledger bên ngoài khi số delivery ID tăng không giới hạn.

### 4.6. Không phải lúc nào cũng phát hiện được duplicate sau khi ghi

Nếu hai lần gửi có cùng identity và InfluxDB đã hợp nhất thành một point, query thông thường chỉ thấy point sau xử lý. Nó không giữ bộ đếm số lần request đã gửi. Với InfluxDB 3 Core, xung đột cùng field còn không xác định nên không thể khôi phục payload nào đã thắng chỉ từ kết quả query.

Muốn kiểm toán duplicate, ghi nhận trước hoặc trong ingest:

- Stable event ID từ nguồn.
- Delivery/attempt ID nếu cần đếm từng lần giao nhận.
- Counter duplicate_delivery_total ở collector/consumer.
- Log request ID, batch ID và kết quả ACK/retry.
- Dedup ledger với TTL phù hợp nếu broker gửi at-least-once.

Không thể dùng COUNT(*) sau khi dữ liệu đã bị gộp để suy ra chính xác số lần write trùng ban đầu.

## 5. Dữ liệu đến muộn và out-of-order

### 5.1. Đến muộn không đồng nghĩa dữ liệu sai

Một cảm biến có thể lưu mẫu trong bộ nhớ khi mất mạng rồi gửi bù khi kết nối phục hồi. Mẫu có event time 08:00 nhưng ingestion time 08:07 là dữ liệu đến muộn 7 phút. Nếu timestamp event time chính xác và dữ liệu hợp lệ, đây vẫn là quan sát cần được giữ.

Out-of-order chỉ mô tả thứ tự ingest: điểm có event time cũ đến sau điểm có event time mới. Nó không tự chứng minh điểm cũ sai, trùng hay cần loại bỏ.

### 5.2. Đo ingest lag

Nếu producer lưu ingest_lag_ms, có thể truy vấn event đến muộn hơn 60 giây trên InfluxDB 3 Core:

```sql
SELECT
    time,
    event_id,
    device_id,
    ingest_lag_ms
FROM machine_events
WHERE time >= now() - INTERVAL '7 days'
  AND ingest_lag_ms > 60000
ORDER BY ingest_lag_ms DESC
LIMIT 100;
```

Query này tìm event có lag đã được tính ở producer lớn hơn một phút. Nếu cần tính chính xác lag, phải có cả thời điểm nhận và event time, đồng bộ clock và thống nhất đơn vị. Không lấy thời điểm query hiện tại trừ event time để thay cho ingestion time: phép tính đó bao gồm cả tuổi của dữ liệu sau khi đã lưu.

### 5.3. InfluxDB có tự từ chối mọi timestamp cũ không?

Không nên giả định như vậy. InfluxDB 3 Core được thiết kế cho dữ liệu gần đây nhưng chấp nhận write ở nhiều thời điểm lịch sử. Tuy nhiên, có các giới hạn cấu hình và retention:

- Database retention khiến điểm có timestamp vượt quá thời gian lưu giữ không còn truy vấn được.
- Write API có thể trả 400 Bad Request cho điểm nằm ngoài retention hoặc không hợp lệ; một batch có thể ghi một phần và từ chối phần còn lại.
- Một số cấu hình InfluxDB 3 có giới hạn timestamp quá xa trong quá khứ/tương lai; nếu bật, write vượt ngưỡng bị reject.
- Với InfluxDB 1.x/2.x, retention policy/bucket retention và cơ chế lưu trữ theo shard cũng ảnh hưởng khả năng truy vấn dữ liệu cũ.

Khi backfill lịch sử, kiểm tra retention và write response trước. “Server chấp nhận request” không luôn có nghĩa tất cả line trong batch đã được ghi; cần đọc status và body phản hồi.

### 5.4. Watermark và allowed lateness là chính sách của pipeline

**Watermark** là mốc mà bộ xử lý stream dùng để ước lượng rằng phần lớn sự kiện trước thời điểm đó đã đến. **Allowed lateness** là khoảng thời gian bổ sung mà hệ thống tiếp tục chấp nhận event đến muộn trước khi chốt một cửa sổ.

Đây là chính sách của stream processor hoặc ứng dụng ingest/analytics; không phải InfluxDB tự động đặt watermark cho mọi measurement.

Ví dụ:

- Sensor gửi mỗi 10 giây.
- Dashboard tổng hợp theo cửa sổ 5 phút.
- Hệ thống cho phép trễ tối đa 2 phút.
- Cửa sổ 10:00–10:05 chỉ được đánh dấu hoàn tất sau 10:07.
- Event đến lúc 10:06:30 vẫn được đưa vào cửa sổ 10:00–10:05.
- Event đến sau 10:07 được ghi nhận là late-beyond-watermark và xử lý theo chính sách backfill hoặc quarantine.

Chọn allowed lateness dựa trên phân bố độ trễ thực tế (p95/p99), không chọn tùy ý. Nếu mạng di động thường trễ 90 giây, đặt ngưỡng 10 giây sẽ tạo nhiều cảnh báo giả và buộc hệ thống backfill liên tục.

### 5.5. Cửa sổ tạm thời và cửa sổ đã chốt

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Open | Dữ liệu vẫn đang đến trong thời gian bình thường | Cập nhật kết quả liên tục |
| Waiting for lateness | Đã hết event-time window nhưng chưa hết allowed lateness | Chưa chốt kết quả |
| Finalized | Watermark đã vượt cuối cửa sổ cộng allowed lateness | Phát hành kết quả cuối |
| Corrected | Có late event đến sau khi đã finalized | Tính lại phần bị ảnh hưởng, lưu revision/audit |
| Quarantined | Dữ liệu quá cũ, sai timestamp hoặc không thể xác minh | Giữ để điều tra, không trộn vào kết quả chuẩn |

InfluxDB lưu point theo timestamp; việc quyết định aggregate đã final hay phải tính lại thuộc ứng dụng tạo aggregate. Nếu query trực tiếp raw data, late point hợp lệ có thể xuất hiện trong kết quả truy vấn tiếp theo khi đã ingest xong.

## 6. Sửa dữ liệu sai mà không phá lịch sử

### 6.1. Không sửa bằng cách ghi đè cùng identity trên InfluxDB 3 Core

Trong InfluxDB 1.x/2.x, ghi lại cùng measurement/tag set/timestamp hợp nhất field set; giá trị field xung đột của lần ghi mới thắng theo semantics TSM. Điều này có thể dùng cho một số quy trình sửa điểm, nhưng phải kiểm soát thứ tự write và audit.

Trong InfluxDB 3 Core, overwrite cùng table/tag set/time không xác định. Đừng dùng nó làm cơ chế upsert để cập nhật trạng thái mới nhất hoặc sửa giá trị lịch sử. Chờ lâu hơn giữa hai write cũng không biến overwrite thành deterministic.

### 6.2. Dùng append-only cho thay đổi cần kiểm toán

Khi cần giữ lịch sử thay đổi, ghi mỗi revision thành point mới có identity riêng. Có thể dùng event timestamp thực nếu mỗi thay đổi là sự kiện riêng; nếu nhiều revision cùng event time, bổ sung tag revision/event identity phù hợp hoặc lưu bản sửa trong hệ thống audit bên ngoài.

Ví dụ một thiết bị đổi trạng thái ở ba thời điểm khác nhau:

```text
device_status,device_id=sensor01 status="active",temperature=72.5 1735689600000000000
device_status,device_id=sensor01 status="active",temperature=73.1 1735689900000000000
device_status,device_id=sensor01 status="inactive",temperature=73.1 1735690200000000000
```

Các trạng thái là các sự kiện riêng có timestamp riêng. Có thể lấy trạng thái mới nhất bằng SQL:

```sql
SELECT device_id, status, temperature, time
FROM device_status
WHERE device_id = 'sensor01'
  AND time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 1;
```

Nếu cần lọc “thay đổi nghiệp vụ xảy ra từ thời điểm X” nhưng điểm được ingest muộn, thêm field last_change_timestamp hoặc received_at_ns phù hợp. Không đánh tráo event time với ingestion time.

### 6.3. Backfill theo khoảng nhỏ và có thể chạy lại

Một quy trình backfill an toàn nên:

1. Xác định time range thiếu/sai và nguồn dữ liệu chuẩn.
2. Lưu checkpoint, source file/batch ID và số lượng record dự kiến.
3. Chuẩn hóa timestamp và precision trước khi ghi.
4. Kiểm tra event ID/sequence để loại replay không mong muốn.
5. Chia thành các batch theo time range/khối lượng vừa phải.
6. Ghi và kiểm tra từng response; không bỏ qua partial write hoặc rejected line.
7. Đọc lại số record và chỉ số kiểm tra sau mỗi batch.
8. Ghi nhận revision/backfill run ID để có thể truy vết.
9. Chạy lại kiểm tra gap/duplicate/late sau khi hoàn tất.

Đối với InfluxDB 3 Core, không backfill bằng cách ghi đè point có cùng identity với giá trị khác. Dùng append-only revision hoặc quy trình tái tạo bảng/aggregate có kiểm soát theo khả năng sản phẩm. Với InfluxDB 1.x/2.x, dù field conflict có quy tắc last-write-wins, vẫn nên giữ nguồn gốc và audit của batch sửa.

### 6.4. Không làm sai event time để tránh trùng

Một cách thường bị lạm dụng là cộng 1 nanosecond vào timestamp mỗi khi gặp collision. Cách này tạo identity khác nhưng làm sai thời điểm sự kiện và có thể phá tương quan với dữ liệu từ hệ thống khác.

Chỉ điều chỉnh timestamp khi đó là quyết định mô hình hóa có chủ đích và giữ được timestamp gốc ở field riêng. Nếu hai event thực sự khác nhau nhưng xảy ra cùng timestamp, ưu tiên event ID/tag phù hợp hoặc lưu raw event trong hệ thống có khóa giao dịch riêng.

## 7. Đối chiếu hành vi theo thế hệ InfluxDB

| Chủ đề | InfluxDB 1.x OSS | InfluxDB 2.x OSS/TSM | InfluxDB 3 Core |
|---|---|---|---|
| Ngôn ngữ query thường gặp | InfluxQL | Flux và InfluxQL v1-compatible | SQL, InfluxQL/Flight theo API được hỗ trợ |
| Mốc thời gian point | Timestamp trong line protocol | Timestamp trong line protocol | Timestamp trong line protocol |
| Point identity | Measurement + tag set + timestamp | Measurement + tag set + timestamp | Table + tag set + timestamp |
| Duplicate field conflict | Field mới ghi thắng | Field mới ghi thắng | Không xác định khi cùng identity |
| Gap detection | GROUP BY time() và fill() | Flux window với empty-window semantics | date_bin_gapfill() và SQL aggregate |
| Late event | Ghi timestamp lịch sử trong giới hạn retention/shard | Ghi timestamp lịch sử trong giới hạn bucket retention | Core chấp nhận nhiều thời điểm; retention/guard cấu hình vẫn có thể chặn |
| Chốt cửa sổ/late policy | Ứng dụng hoặc hệ thống stream | Ứng dụng/Flux task/stream processor | Ứng dụng hoặc stream processor |

Không dùng một kết luận chung như “InfluxDB luôn lấy lần ghi cuối” cho mọi thế hệ. Duplicate conflict trong InfluxDB 3 Core khác TSM 1.x/2.x; đây là khác biệt có thể làm mất tính đúng đắn của quy trình sửa dữ liệu nếu không kiểm tra phiên bản.

## 8. Theo dõi chất lượng dữ liệu trong vận hành

### 8.1. Chỉ số nên thu thập

| Chỉ số | Cách hiểu | Dùng để |
|---|---|---|
| expected_samples | Số mẫu dự kiến theo lịch | Mẫu số để tính completeness |
| received_samples | Số mẫu thực tế quan sát | So sánh với lịch |
| missing_windows | Số cửa sổ không có dữ liệu | Phát hiện collector/sensor im lặng |
| partial_windows | Cửa sổ có ít mẫu hơn kỳ vọng | Phát hiện mất mẫu chập chờn |
| duplicate_delivery_total | Số lần giao nhận lặp bị dedup ở ingest | Đo retry hoặc producer lỗi |
| late_event_total | Số event vượt ngưỡng lateness | Đo chất lượng mạng/collector |
| ingest_lag_ms | Độ trễ giữa nhận và event time | Theo dõi p50/p95/p99 |
| write_rejected_total | Số point bị từ chối | Phát hiện schema, precision, retention hoặc auth lỗi |
| clock_skew_ms | Độ lệch đồng hồ nguồn so với chuẩn | Phát hiện timestamp sai |

Tính completeness:

\[
completeness = \frac{received\_samples}{expected\_samples} \times 100\%
\]

Ví dụ dự kiến 360 mẫu/giờ, nhận 342 mẫu thì completeness là 95%. Tính theo từng thiết bị/measurement và bỏ qua thời gian bảo trì đã khai báo; không gộp tất cả sensor vào một tỷ lệ chung khiến thiết bị mất dữ liệu bị che bởi thiết bị khác gửi quá nhiều.

### 8.2. Cảnh báo có ngữ cảnh

Một cảnh báo chất lượng dữ liệu nên cho biết thiết bị/site/measurement bị ảnh hưởng, time range bắt đầu thiếu, số mẫu dự kiến và thực nhận, thời điểm nhận gần nhất, ingest lag p95/p99, collector/gateway liên quan, số write bị reject và trạng thái maintenance.

Ví dụ: “sensor s07 không có sample trong 3 chu kỳ liên tiếp và không nằm trong maintenance window”. Cách này hữu ích hơn cảnh báo mỗi khi một bucket 5 phút có ít hơn 30 mẫu mà không xét lịch vận hành.

### 8.3. Đọc write response và partial batch

Trên InfluxDB 3 Core, write API có thể trả 204 No Content khi toàn bộ batch được ingest hoặc 400 Bad Request khi một phần/toàn bộ dữ liệu bị từ chối. Response body chứa thông tin về các dòng bị reject; cần đọc body và lưu số lượng thành công/thất bại.

Không coi HTTP request gửi đi thành công là dữ liệu đã ghi đầy đủ. Khi write thất bại:

- Kiểm tra response body và line bị reject.
- Kiểm tra field type conflict.
- Kiểm tra timestamp precision.
- Kiểm tra database retention và giới hạn timestamp.
- Retry có backoff khi lỗi tạm thời; không retry vô hạn dữ liệu sai schema.

Với collector có buffer, theo dõi queue length, số lần retry, dropped metrics và thời gian dữ liệu nằm trong buffer. Buffer đầy có thể làm dữ liệu đến muộn hoặc bị mất dù InfluxDB vẫn hoạt động bình thường.

## 9. Quy trình xử lý sự cố

### 9.1. Khi phát hiện missing

1. Xác minh thiết bị có nằm trong danh sách kỳ vọng và đang trong lịch hoạt động.
2. Kiểm tra heartbeat và timestamp cuối của thiết bị.
3. Kiểm tra collector, gateway, queue và retry buffer.
4. Kiểm tra write API status/body, schema và precision.
5. Kiểm tra retention và query filter.
6. Nếu có nguồn lưu cục bộ, backfill theo event time và checkpoint.
7. Chạy lại gapfill/completeness để xác nhận khoảng trống đã được lấp.

### 9.2. Khi phát hiện duplicate

1. Xác định duplicate là cùng event ID, cùng payload hay chỉ cùng timestamp.
2. Kiểm tra identity table/measurement + tag set + timestamp.
3. Kiểm tra retry, batch ID, producer và consumer ACK.
4. Xem phiên bản InfluxDB để biết semantics field conflict.
5. Nếu cần kiểm toán, kiểm tra dedup ledger hoặc delivery ID được lưu riêng.
6. Ngăn duplicate ở producer/consumer; không dựa vào query để khôi phục bản ghi đã gộp.
7. Sửa downstream aggregate nếu sự kiện đã bị đếm hai lần.

### 9.3. Khi phát hiện late/out-of-order

1. So sánh event time với received time.
2. Kiểm tra đồng hồ nguồn, timezone và precision.
3. Xác định late event vẫn nằm trong allowed lateness hay đã vượt watermark.
4. Kiểm tra retention và write timestamp guard.
5. Nếu còn trong cửa sổ chờ, cập nhật aggregate tạm thời.
6. Nếu cửa sổ đã chốt, tạo correction/backfill có audit hoặc quarantine theo chính sách.
7. Theo dõi ingest lag sau khi sửa collector/network.

## 10. Bài thực hành: cảm biến mất mẫu, retry và gửi bù

### 10.1. Kịch bản

Một cảm biến s07 gửi nhiệt độ mỗi 10 giây. Gateway bị mất kết nối từ 00:01 đến 00:03 UTC. Sau khi kết nối lại, gateway gửi bù một mẫu lịch sử và một mẫu mới. Đồng thời, một batch trước đó bị timeout khiến producer gửi lại event evt-104.

Mục tiêu: tìm cửa sổ thiếu mẫu, phân biệt event time và received time, xác định một event được giao nhiều lần và xử lý dữ liệu bù mà không làm sai lịch sử.

### 10.2. Dữ liệu line protocol mẫu

```text
sensor_readings,device_id=s07 temp_c=28.1,received_at_ns=1735689600000000000i,ingest_lag_ms=0i 1735689600000000000
sensor_readings,device_id=s07 temp_c=28.2,received_at_ns=1735689610000000000i,ingest_lag_ms=0i 1735689610000000000
sensor_readings,device_id=s07 temp_c=28.4,received_at_ns=1735689840000000000i,ingest_lag_ms=180000i 1735689660000000000
sensor_readings,device_id=s07 temp_c=28.5,received_at_ns=1735689850000000000i,ingest_lag_ms=0i 1735689850000000000
```

Hai dòng cuối là mẫu lịch sử được gửi muộn khoảng 3 phút. Event time vẫn nằm ở timestamp cuối dòng; received time được ghi riêng. Dữ liệu minh họa có thể dùng trong môi trường lab nếu bucket/table được tạo và precision được chỉ định phù hợp.

### 10.3. Kiểm tra cửa sổ thiếu trên InfluxDB 3 Core

```sql
SELECT
    date_bin_gapfill(INTERVAL '1 minute', time) AS minute_start,
    device_id,
    COUNT(temp_c) AS sample_count
FROM sensor_readings
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:05:00Z'
GROUP BY minute_start, device_id
ORDER BY device_id, minute_start;
```

Nếu kỳ vọng 6 mẫu mỗi phút, so sánh sample_count với 6. Các cửa sổ rỗng có aggregate null; cửa sổ có ít hơn 6 mẫu là partial. Đối chiếu inventory để phát hiện sensor không có bất kỳ record nào trong toàn bộ khoảng.

### 10.4. Kiểm tra event đến muộn

```sql
SELECT time, device_id, temp_c, received_at_ns, ingest_lag_ms
FROM sensor_readings
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:05:00Z'
  AND ingest_lag_ms > 60000
ORDER BY ingest_lag_ms DESC;
```

Kết quả giúp xác định điểm nào được nhận muộn hơn một phút. Nếu không lưu received_at_ns hoặc ingest_lag_ms tại ingest, sau này không thể khôi phục chính xác độ trễ chỉ từ event timestamp.

### 10.5. Kiểm tra giao nhận lặp

Trong môi trường lab InfluxDB 3, giả sử table machine_events lưu event_id và delivery_id dưới dạng tag:

```sql
SELECT event_id, COUNT(*) AS delivery_count
FROM machine_events
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-02T00:00:00Z'
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Kết quả liệt kê event ID có nhiều delivery identity. Nếu event ID chỉ là field và các write trùng identity đã bị gộp, query này không thể đếm lại số lần giao nhận.

### 10.6. Chốt kết quả

Ghi lại số cửa sổ thiếu hoàn toàn, số cửa sổ có mẫu không đủ, ingest lag lớn nhất/p95, số event có nhiều delivery ID, số write bị reject/partial, số điểm backfill thành công và số cửa sổ cần tính lại. Không tự điền số liệu kỳ vọng nếu chưa chạy query trên dữ liệu lab.

## 11. Những lỗi thiết kế và hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế | Cách tránh |
|---|---|---|
| Không có hàng nghĩa là sensor chết | Có thể do time range, tag filter, retention hoặc query sai | Kiểm tra nguồn, write response, query và inventory |
| Dữ liệu đến muộn là dữ liệu sai | Event time cũ có thể hoàn toàn hợp lệ | Giữ event time và received time riêng |
| Out-of-order là duplicate | Hai sự kiện khác nhau có thể đến sai thứ tự | Dùng event ID/sequence để phân biệt |
| Retry luôn tạo một hàng mới | Cùng point identity thường bị hợp nhất | Dùng idempotency key và hiểu duplicate semantics |
| Thêm field version tạo bản ghi mới | Field không thuộc point identity | Dùng append-only identity/tag hoặc audit store |
| InfluxDB 3 luôn giữ lần ghi cuối | Conflict cùng field không xác định | Không dựa vào overwrite; dùng append-only |
| fill()/locf() phục hồi dữ liệu mất | Chúng tạo giá trị cho phân tích/hiển thị | Đánh dấu giá trị suy diễn, giữ raw data |
| Query gapfill thấy đủ sensor | Thiết bị không có bất kỳ record nào có thể không tạo group | Đối chiếu inventory/heartbeat |
| Timestamp không ghi vẫn giữ event time | Server sẽ dùng thời gian host lúc ghi | Gửi timestamp rõ ràng cho dữ liệu lịch sử |
| Write request 400 có nghĩa không có gì được ghi | Batch có thể ghi một phần | Đọc response body và xử lý partial write |
| Ghi chậm vài giây sẽ bảo đảm bản mới thắng trên v3 Core | Buffer/compaction khiến overwrite không xác định | Dùng append-only |
| Dùng timestamp giả để né collision là vô hại | Làm sai event time và tương quan | Giữ timestamp gốc, thiết kế event identity riêng |

## 12. Checklist chất lượng dữ liệu trước khi công bố dashboard

- [ ] Đã xác định chu kỳ hoặc điều kiện phát dữ liệu của từng nguồn.
- [ ] Đã có danh sách thiết bị/series kỳ vọng và maintenance window.
- [ ] Producer gửi event timestamp tường minh khi dữ liệu có thể đến muộn.
- [ ] Timestamp precision, timezone và đồng hồ nguồn đã được kiểm tra.
- [ ] Có cách ghi nhận ingestion time hoặc ingest lag nếu cần đo lateness.
- [ ] Có event ID ổn định và cơ chế dedup trước khi tính aggregate.
- [ ] Đã xác minh duplicate behavior của đúng phiên bản InfluxDB.
- [ ] Đã có query gap/missing-window và cảnh báo heartbeat.
- [ ] Giá trị nội suy/LOCF được đánh dấu, không bị coi là raw observation.
- [ ] Có allowed-lateness policy và quy trình xử lý sau watermark.
- [ ] Backfill có checkpoint, batch result và audit trail.
- [ ] Write response, partial reject và schema conflict được theo dõi.
- [ ] Dashboard hiển thị stale/missing state thay vì giữ giá trị cũ vô hạn.

## 13. Bài tập và lời giải

### Bài 1 — Phân biệt hai loại thời gian

Cảm biến đo lúc 09:00:00 nhưng gateway gửi lúc 09:02:30. Giá trị time nên là thời điểm nào?

**Đáp án:** time là 09:00:00 (event time). Ghi 09:02:30 vào field received/ingest time để tính độ trễ 150 giây. Không thay event time bằng thời điểm gửi.

### Bài 2 — Phát hiện missing sample

Một sensor gửi mỗi 10 giây. Trong cửa sổ 5 phút có 24 mẫu. Bao nhiêu mẫu thiếu so với lịch lý tưởng?

**Đáp án:** kỳ vọng 30 mẫu; thiếu 6 mẫu, completeness là 24/30 × 100 = 80%. Trước khi cảnh báo, xác minh thiết bị có hoạt động suốt cửa sổ và không nằm trong maintenance window.

### Bài 3 — Cùng timestamp có chắc là duplicate?

Hai dòng cùng measurement và timestamp nhưng khác device_id.

**Đáp án:** không phải cùng point identity nếu device_id là tag, vì tag set khác nhau. Nếu device_id chỉ là field, nó không phân biệt identity; cần xem tag set thực tế.

### Bài 4 — Thêm field version có tạo point mới không?

Hai lần ghi cùng table, tag set và timestamp, lần thứ hai thêm field version.

**Đáp án:** không. Field version không thuộc identity. Trên InfluxDB 3 Core, giá trị field xung đột còn không xác định; dùng append-only identity phù hợp nếu cần giữ revision.

### Bài 5 — Dữ liệu đến muộn sau khi cửa sổ đã chốt

Cửa sổ 10:00–10:05 đã finalized với allowed lateness 2 phút. Event time 10:04:30 đến lúc 10:09.

**Đáp án:** event vượt watermark. Ghi nhận late-beyond-watermark, sau đó backfill/tính lại aggregate theo chính sách hoặc quarantine. Không âm thầm giả định kết quả đã chốt luôn đầy đủ.

### Bài 6 — Tại sao query không tìm thấy thiết bị im lặng cả giờ?

Query dùng date_bin_gapfill() và chỉ có dữ liệu từ các thiết bị khác.

**Đáp án:** gapfill tạo các khoảng rỗng cho nhóm suy ra được từ input; nó không tự biết toàn bộ inventory sensor. Đối chiếu danh sách thiết bị kỳ vọng hoặc heartbeat để tìm sensor không có bất kỳ row nào.

### Bài 7 — Xử lý batch write trả 400 trên InfluxDB 3 Core

Một batch có 100 line, response 400 Bad Request và body chỉ ra một số line bị reject.

**Đáp án:** không retry mù cả batch. Đọc response body, xác định line hợp lệ đã ingest và line bị reject; sửa nguyên nhân (precision, type conflict, retention hoặc syntax), sau đó chỉ replay phần cần thiết theo idempotency policy.

### Câu hỏi tự kiểm tra

1. **Missing data là gì?** Thiếu quan sát so với lịch hoặc hợp đồng phát dữ liệu đã xác định.
2. **Duplicate point identity gồm gì?** Measurement/table, tag set và timestamp.
3. **Field có tham gia identity không?** Không.
4. **Event time khác ingestion time ở đâu?** Một mốc ghi lúc sự kiện xảy ra, một mốc ghi lúc hệ thống nhận.
5. **Nếu line protocol bỏ timestamp thì sao?** InfluxDB dùng thời gian UTC của host server khi ghi.
6. **Out-of-order có phải duplicate không?** Không; đó là thứ tự đến khác thứ tự event time.
7. **InfluxDB 1.x/2.x xử lý field conflict của duplicate thế nào?** Field mới ghi thắng theo semantics TSM.
8. **InfluxDB 3 Core xử lý field conflict của duplicate thế nào?** Không bảo đảm giá trị nào được giữ.
9. **Thêm field version có tạo point mới không?** Không.
10. **date_bin_gapfill() dùng để làm gì?** Tạo hàng cho các bucket thời gian không có dữ liệu và trả aggregate null.
11. **Vì sao phải có time bounds trong WHERE khi dùng date_bin_gapfill()?** Hàm yêu cầu giới hạn thời gian để tạo các bucket trong phạm vi xác định.
12. **interpolate() và locf() có phục hồi phép đo gốc không?** Không; chúng tạo giá trị suy diễn cho phân tích/hiển thị.
13. **Watermark có phải tính năng tự động của InfluxDB không?** Không; là chính sách của ứng dụng hoặc stream processor.
14. **Late event sau watermark nên làm gì?** Backfill/tính lại có audit hoặc quarantine theo chính sách.
15. **Vì sao cần ingestion timestamp?** Để đo độ trễ và phân biệt sự kiện xảy ra muộn với sự kiện được nhận muộn.
16. **Write API trả 400 có nghĩa toàn batch không được ghi không?** Không nhất thiết; InfluxDB 3 Core có thể ingest một phần batch.
17. **Làm sao đếm số lần giao nhận lặp nếu point đã bị hợp nhất?** Cần delivery ID/ledger/metric được ghi trước khi dedup; query raw point đã gộp không khôi phục được số lần write.
18. **Khi nào nên cảnh báo missing?** Khi vượt số chu kỳ/allowed delay đã định nghĩa và thiết bị đang ở trạng thái cần phát dữ liệu.

## 14. Tài liệu tham khảo chính thức

- [InfluxDB 3 Core — Line protocol reference and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB OSS 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 1.x — Frequently asked questions: duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
- [InfluxDB 3 Core — SQL time and date functions: date_bin_gapfill](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 Core — Query data with SQL and fill gaps](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
- [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [InfluxDB 3 Core — Troubleshoot issues writing data](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
- [InfluxDB 3 Core — Write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — Recommended schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).

**Ghi nhớ:** dữ liệu thiếu cần được so với lịch phát và inventory; dữ liệu trùng phải được hiểu theo identity table/measurement + tag set + timestamp; dữ liệu đến muộn cần giữ event time riêng với ingestion time và có allowed-lateness policy. Duplicate conflict giữa TSM 1.x/2.x và InfluxDB 3 Core khác nhau, vì vậy phải xác minh phiên bản trước khi sửa dữ liệu. Gapfill, interpolation và backfill hỗ trợ phân tích và phục hồi, nhưng không thay thế nguồn dữ liệu gốc, event ID và audit trail.
