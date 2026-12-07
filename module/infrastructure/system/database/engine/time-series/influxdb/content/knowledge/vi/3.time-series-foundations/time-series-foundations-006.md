# Dữ liệu đến muộn, sai thứ tự và đồng hồ thiết bị bị lệch

> **Chương: Nền tảng thời gian — InfluxDB.** Bài học thuộc `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, tập trung vào cách lưu và truy vấn metrics, số đo cảm biến và sự kiện theo thời gian. Một điểm số đo có thể được ghi vào InfluxDB *sau rất lâu* so với lúc được tạo ra; các điểm có thể tới sai thứ tự; và đồng hồ thiết bị có thể chạy nhanh hoặc chậm. Nếu không phân biệt những trường hợp này, dashboard, cảnh báo và số liệu tổng hợp rất dễ cho kết quả sai dù API ghi báo thành công.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **thời điểm xảy ra sự kiện**, **thời điểm nhận dữ liệu**, **thời điểm ghi vào InfluxDB** và **thời điểm xử lý/tổng hợp**.
2. Xác định một điểm **đến muộn**, **đến sai thứ tự** hoặc mang **timestamp sai vì clock skew/drift**; hiểu vì sao ba hiện tượng có thể xuất hiện độc lập hoặc đồng thời.
3. Thiết kế line protocol với timestamp và precision chính xác, tags và fields hợp lý, tránh đồng nhất arrival time với event time.
4. Truy vấn, backfill và tổng hợp dữ liệu đến muộn bằng **InfluxQL (1.x)**, **Flux (2.x OSS)**, **SQL (3 Core)**; không nhầm khả năng lưu dữ liệu quá khứ với tự động sửa tất cả dashboard/alert.
5. Cấu hình Telegraf đọc timestamp từ payload cảm biến, kiểm soát độ lệch đồng hồ, độ trễ ingestion, thứ tự sự kiện, retention và tính đúng đắn của cảnh báo.

## 2. Cùng một phép đo nhưng có nhiều loại thời gian

Giả sử cảm biến `s01` đo nhiệt độ mỗi 10 giây, đẩy qua mạng di động → MQTT broker → Telegraf → InfluxDB. Ta cần phân biệt:

| Ký hiệu | Tên | Ý nghĩa |
|---|---|---|
| `t_event` | **Event time / measurement time** | Thời gian phép đo thực sự diễn ra, theo đồng hồ nguồn đã được kiểm chứng. |
| `t_receive` | **Receive/arrival time** | Lúc gateway/collector nhận bản tin. Đây là một mốc của hệ thống nhận, không nhất thiết trùng thời gian dữ liệu được ghi xuống kho. |
| `t_ingest` | **Ingest/commit time** | Thời gian server xác nhận/tích hợp điểm vào đường ghi theo hợp đồng API. Không được tự suy ra luôn bằng thời điểm đến Telegraf. |
| `t_process` | **Processing/aggregation time** | Thời điểm job/dashboard/alert xử lý dữ liệu đang có. |
| `t_display` | **Display time** | Thời điểm người dùng thực sự nhìn thấy panel; có thể muộn do refresh/caching. |

Ví dụ: cảm biến đo lúc 10:00:10, mạng mất kết nối một phút, gateway nhận lúc 10:01:10, InfluxDB nhận vào lúc 10:01:11 và dashboard vẽ lúc 10:01:20. Nếu giữ timestamp gốc, điểm được đặt trên biểu đồ ở **10:00:10**, mặc dù nó chỉ xuất hiện sau **10:01**.

Độ trễ quan sát được:

```text
observed_lag = t_receive - t_event
ingest_lag   = t_ingest - t_event
pipeline_lag = t_ingest - t_receive
```

Đây là phép trừ giữa **hai đồng hồ**. Chỉ khi hai đồng hồ được đồng bộ và chính xác trong sai số biết trước, `observed_lag` mới xấp xỉ thời gian truyền và lưu đệm. Nếu đồng hồ cảm biến chạy nhanh ba phút, `observed_lag` có thể âm dù mạng truyền đúng một giây. Đừng xem lag âm là “gói tin đi ngược thời gian”.

### 2.1. Một timeline có thứ tự đến khác thứ tự phát sinh

Tất cả mốc dưới đây theo UTC của ngày 2026-12-01; gateway và server có đồng hồ chuẩn.

| Thứ tự đến gateway | `sequence` | `t_event` | `t_receive` | Lag đo được | Nhận xét |
|---:|---:|---|---|---|---|
| 1 | 100 | 10:00:00 | 10:00:01 | +1 giây | Bình thường |
| 2 | 102 | 10:00:20 | 10:00:22 | +2 giây | Gói 101 chưa tới |
| 3 | 101 | 10:00:10 | 10:01:10 | +60 giây | **Đến muộn và sai thứ tự** |

```mermaid
sequenceDiagram
    participant S as Cảm biến s01
    participant N as Mạng / bộ đệm
    participant G as Gateway / Telegraf
    participant I as InfluxDB
    S->>N: seq 100, event 10:00:00
    N->>G: seq 100, arrival 10:00:01
    G->>I: ghi timestamp 10:00:00
    S->>N: seq 101, event 10:00:10
    Note over N: seq 101 tạm bị giữ trong buffer
    S->>N: seq 102, event 10:00:20
    N->>G: seq 102, arrival 10:00:22
    G->>I: ghi timestamp 10:00:20
    N-->>G: seq 101, arrival 10:01:10
    G->>I: ghi timestamp 10:00:10
```

**Ba điều cần thấy:**

- Thứ tự **đo**: 100 → 101 → 102. Thứ tự **nhận**: 100 → 102 → 101.
- Gói 101 không có timestamp sai; nó đến chậm vì mạng/buffer. Sắp xếp lại theo `t_event` sẽ tái lập thứ tự đo.
- Nếu dashboard lấy “mẫu vừa đến” làm “mẫu mới nhất theo thời gian”, khi gói 101 tới sau 102 nó có thể hiển thị nhiệt độ lùi về giá trị cũ. Với truy vấn theo event time đúng, điểm mới nhất vẫn là 102 ở 10:00:20.

## 3. Phân biệt late arrival, out-of-order và clock skew/drift

### 3.1. Late arrival — dữ liệu đến muộn

Một điểm đến muộn khi nó tới hệ thống nhận/đường xử lý sau **thời hạn kỳ vọng** của ứng dụng. Ví dụ, hệ thống cần cập nhật trong 5 giây nhưng gói mất 60 giây. “Muộn” phải được đánh giá bằng một **SLA hoặc cửa sổ chấp nhận độ trễ**, không nhất thiết là một lỗi InfluxDB.

Nguyên nhân thường gặp:

- Mất kết nối, dữ liệu được lưu cục bộ rồi gửi bù.
- MQTT client reconnect và phát lại hàng đợi; broker/consumer bị backlog.
- Telegraf/agent có buffer, flush theo đợt, retry do server tạm không nhận.
- Nguồn tạm dừng rồi tải bản ghi lịch sử (backfill).
- Kênh truyền có biến động lớn về độ trễ.

Một điểm có thể **đến muộn nhưng vẫn đúng thứ tự**, ví dụ toàn bộ chuỗi 100, 101, 102 cùng bị chậm 60 giây rồi đến theo thứ tự.

### 3.2. Out-of-order — điểm đến sai thứ tự sự kiện

Một điểm out-of-order so với stream `device_id=s01` khi nó tới sau một điểm đã nhận nhưng có `t_event` nhỏ hơn. Định nghĩa này phải gắn với **cùng thực thể/luồng**, không so ngẫu nhiên timestamp của hai thiết bị khác nhau.

Ví dụ gói 102 đến trước 101 là sai thứ tự. Tuy nhiên độ trễ của gói 101 có thể chỉ 2 giây nếu 102 được truyền cực nhanh và 101 chậm hơn chút; do đó “out-of-order” không mặc nhiên đồng nghĩa “vượt ngưỡng late arrival”.

Không nhầm với **sequence gap**: nhận seq 100 rồi 102 gợi ý chưa thấy 101, nhưng chưa chứng minh đã mất gói. Cần chờ khoảng thời gian cho phép, nhận retry hoặc xác nhận nguồn mới biết gói có thật sự mất.

### 3.3. Clock offset và clock drift — thiết bị báo sai thời gian

- **Clock offset/skew:** đồng hồ thiết bị lệch so với UTC thực tại một thời điểm. Nếu tại thời gian thực 10:00:00, đồng hồ s01 hiển thị 10:03:00 thì offset khoảng **+180 giây**.
- **Clock drift:** sai số đồng hồ thay đổi theo thời gian, ví dụ mỗi giờ đồng hồ chạy nhanh thêm 200 ms. Ngay cả khi vừa đồng bộ, thiết bị không duy trì được độ chính xác vô hạn.
- **Clock step:** NTP/đồng bộ tay đẩy giờ nhảy lên hoặc lùi; các timestamp liên tiếp có thể không đơn điệu.
- **Sai timezone/DST:** sự kiện lúc 10:00 địa phương bị đọc là 10:00 UTC, gây lệch cố định nhiều giờ; đây thường là **lỗi diễn giải timezone**, không phải clock drift phần cứng.
- **Sai đơn vị epoch:** gửi 13 chữ số milliseconds nhưng server diễn giải nanoseconds, khiến điểm nằm gần 1970; hoặc gửi nanoseconds dưới nhãn seconds gây timestamp ngoài giới hạn.

**Ví dụ skew:** lúc gateway tin cậy nhận là 10:00:02 nhưng payload ghi 10:03:00. `observed_lag ≈ -178 giây`. Có thể vì đồng hồ chạy nhanh, payload ghi sai thời điểm, hoặc chính gateway lệch. Phải kiểm tra và định lượng độ lệch, không tự động trừ 178 giây cho tất cả điểm mà không có chứng cứ.

| Hiện tượng | Dấu hiệu | Có thể xảy ra dù mạng bình thường? | Cách khắc phục chính |
|---|---|---|---|
| Late arrival | Lag dương lớn; dữ liệu của cửa sổ cũ xuất hiện sau | Có, do buffer/replay | Buffer, thời hạn chờ, replay và cập nhật lại tổng hợp |
| Out-of-order | `t_event` hoặc `seq` giảm so với điểm đã thấy | Có, do xử lý song song | Sắp theo event time/sequence, dedup, watermark |
| Clock skew | Lag âm hoặc một thiết bị lệch đều so với thiết bị tin cậy | Có | Đồng bộ NTP/PTP/RTC, phát hiện offset, quarantine |
| Clock drift | Sai số tăng dần qua giờ/ngày | Có | Đồng bộ định kỳ, theo dõi drift và độ bất định |
| Timezone bug | Lệch theo số giờ; có thể khác ở DST | Có | Lưu UTC, parse offset tường minh |
| Precision bug | Timestamp ở 1970/tương lai xa hoặc ngoài range | Có | Cấu hình `precision` và kiểm tra epoch |

## 4. InfluxDB dùng timestamp nào khi ghi?

Trong line protocol, một điểm có dạng:

```text
measurement,tag1=x,tag2=y field1=number,field2=123i [timestamp]
```

Ví dụ ba điểm từ timeline trên được gửi theo **thứ tự nhận** 100, 102, 101; timestamp vẫn là thời gian đo:

```text
sensor_samples,site=hcm,device_id=s01 temperature_c=28.0,sequence=100i,observed_lag_ms=1000i 1796119200000000000
sensor_samples,site=hcm,device_id=s01 temperature_c=29.5,sequence=102i,observed_lag_ms=2000i 1796119220000000000
sensor_samples,site=hcm,device_id=s01 temperature_c=28.4,sequence=101i,observed_lag_ms=60000i 1796119210000000000
```

Timestamp trong các dòng trên là Unix nanoseconds, tương ứng **2026-12-01T10:00:00Z**, **10:00:20Z** và **10:00:10Z**. `observed_lag_ms` là field do gateway tính khi đồng hồ đã đủ tin cậy; `sequence` lưu ở field để phân tích thứ tự; `device_id` và `site` là tags để lọc/nhóm. Giữ kiểu field nhất quán (số thực có dấu thập phân, integer có hậu tố `i`).

**Nếu bỏ timestamp**, InfluxDB gán thời gian hiện tại theo đồng hồ máy chủ nhận ghi (UTC). Đây là giải pháp chấp nhận được với telemetry cần *thời điểm được server quan sát*, nhưng nếu cảm biến mất mạng 30 phút rồi replay, tất cả bản tin cũ có thể bị “nén” về thời gian mới và làm sai lịch sử. Vì vậy hãy xác định rõ trường hợp nào dùng **event time** và trường hợp nào dùng **trusted receive time**.

### 4.1. Tương thích precision theo thế hệ InfluxDB

| Phiên bản/endpoint | Ví dụ điểm dùng epoch **giây** | Ý nghĩa |
|---|---|---|
| InfluxDB 1.x OSS, HTTP v1 | `POST /write?db=sensors&precision=s` | `s` là giây; mặc định của v1 là nanoseconds. |
| InfluxDB 2.x OSS, HTTP v2 | `POST /api/v2/write?org=my-org&bucket=sensors&precision=s` | Cần token/org/bucket phù hợp; mặc định nanoseconds. |
| InfluxDB 3 Core, v2-compatible | `POST /api/v2/write?bucket=sensors&precision=s` | `bucket` trỏ database Core, không phải bucket quản trị v2. |
| InfluxDB 3 Core, native v3 | `POST /api/v3/write_lp?db=sensors&precision=second` | Native v3 dùng `second`, `millisecond`, `microsecond`, `nanosecond` hoặc `auto`. |

**InfluxDB 3 Core** hỗ trợ `precision=auto` (mặc định native v3) dựa vào độ lớn timestamp, nhưng để kiểm thử và chạy lại bản ghi hãy **khai báo rõ đơn vị**. Trong API v1/v2-compatible của Core, không dựa vào tự phát hiện đơn vị. Ở các ví dụ `curl` sau, hãy thay host/token/database theo môi trường đang chạy.

```bash
# Cùng event 2026-12-01T10:00:10Z, định dạng epoch giây.
# InfluxDB 2.x OSS (bucket sensors, org factory-org đã tồn tại):
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'sensor_samples,site=hcm,device_id=s01 temperature_c=28.4,sequence=101i 1796119210'

# InfluxDB 3 Core, native write; database sensors và token đã tồn tại:
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors&precision=second" \
  -H "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-binary 'sensor_samples,site=hcm,device_id=s01 temperature_c=28.4,sequence=101i 1796119210'
```

**Không đưa cả hai lệnh lên cùng dữ liệu production** nếu không có mục đích ghi hai kho. Đây là hai đường ghi minh họa cho hai phiên bản độc lập. Timestamps ví dụ là dữ liệu lịch sử cố định, nên query dạng `now() - 15m` ở ngày khác không trả về chúng.

### 4.2. Bản ghi đến muộn được lưu ở đâu?

InfluxDB lưu điểm theo **timestamp của điểm** được gửi, chứ không sắp xếp lịch sử theo thứ tự HTTP request:

- Với **InfluxDB 1.x/2.x (TSM)**, điểm lịch sử có thể được ghi vào vùng thời gian cũ. Backfill lớn có thể tạo/chạm nhiều shards và làm tăng chi phí nén/ghi; nên lập kế hoạch hiệu năng.
- Với **InfluxDB 3 Core (IOx)**, tài liệu nêu Core **chấp nhận ghi từ bất kỳ khoảng thời gian nào**, nhưng Core tối ưu cho dữ liệu gần hiện tại. Dữ liệu cũ có thể vào storage song không có nghĩa mọi query lịch sử đều có hiệu năng hay khả năng truy cập như một hệ lưu trữ lịch sử chuyên biệt.
- **Retention có hiệu lực theo event timestamp**. Nếu điểm đã cũ hơn thời hạn giữ, có thể không truy vấn được dù pipeline vừa gửi lại, và trong Core dữ liệu quá hạn bị loại khỏi kết quả ngay tại tầng query, trước khi dọn storage hoàn toàn.

Do đó một điểm đến muộn **không mặc định bị InfluxDB từ chối chỉ vì nó sai thứ tự**, nhưng có thể gặp lỗi schema, quyền, giới hạn timestamp, retention hoặc giới hạn tài nguyên cụ thể. “Write thành công” không đồng nghĩa “đã xuất hiện trên dashboard”.

## 5. Dữ liệu đến muộn ảnh hưởng truy vấn và tổng hợp ra sao?

### 5.1. “Mới nhất theo thời gian đo” khác “vừa đến server”

Từ timeline ở mục 2:

- Điểm **cuối cùng đến** là seq 101 (`t_event=10:00:10`, nhiệt độ 28.4°C).
- Điểm có **event time lớn nhất** là seq 102 (`t_event=10:00:20`, nhiệt độ 29.5°C).

Nếu hỏi “nhiệt độ đo gần nhất” dựa theo dữ liệu đã tiếp nhận, đáp án đúng là **29.5°C** từ seq 102. Nếu hỏi “gói mới nhận từ gateway”, đáp án là seq 101 — InfluxDB không tự lưu riêng arrival time cho từng điểm để trả lời câu này nếu ứng dụng không đưa thêm metadata.

Nếu thiết bị s01 bị clock skew +3 phút, `MAX(time)` lại có thể trỏ tới một mẫu **ở tương lai**, khiến truy vấn “mới nhất” phản ánh đồng hồ sai. Vì vậy việc lựa chọn `event time` hợp lệ phải đi trước phép `LAST`.

### 5.2. InfluxDB 1.x OSS — InfluxQL truy vấn lịch sử theo event time

```sql
-- InfluxQL 1.x, database sensors và measurement sensor_samples.
-- Dùng khoảng thời gian cố định bao phủ dữ liệu ví dụ.
SELECT "temperature_c", "sequence"
FROM "sensor_samples"
WHERE time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:03:00Z'
  AND "device_id" = 's01'
ORDER BY time ASC
```

Kết quả theo timestamp phải là seq **100, 101, 102** dù thứ tự ghi là 100, 102, 101. `ORDER BY time ASC` là sắp theo event time đã lưu, không phải theo lúc nhận HTTP.

Tổng hợp mỗi phút:

```sql
SELECT MEAN("temperature_c")
FROM "sensor_samples"
WHERE time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:02:00Z'
  AND "device_id" = 's01'
GROUP BY time(1m) fill(none)
```

Giả sử tại 10:00:30 chỉ có seq 100 và 102, trung bình cửa sổ [10:00, 10:01) là `(28.0 + 29.5) / 2 = 28.75°C`. Khi seq 101 tới lúc 10:01:10, nếu **chạy lại cùng query**, kết quả của cửa sổ cũ trở thành `(28.0 + 28.4 + 29.5) / 3 ≈ 28.633°C`. Tập dữ liệu đã thay đổi dù cửa sổ thời gian truy vấn không đổi.

**Continuous Query (CQ) trong 1.x** là một sản phẩm tổng hợp đã ghi kết quả: CQ cơ bản có thể bỏ lỡ điểm đến muộn sau thời điểm nó tính xong. Với **CQ nâng cao**, dùng `RESAMPLE EVERY ... FOR ...` để tính lại cửa sổ gần đây:

```sql
-- InfluxDB 1.x: ví dụ trên dữ liệu thời gian thực, không phải backfill 2026-12-01.
-- Yêu cầu database sensors và RP phù hợp với cấu hình hệ thống.
CREATE CONTINUOUS QUERY "cq_temp_mean_1m" ON "sensors"
RESAMPLE EVERY 1m FOR 10m
BEGIN
  SELECT MEAN("temperature_c") INTO "sensor_temp_1m"
  FROM "sensor_samples"
  GROUP BY time(1m), "device_id"
END
```

Tham số `FOR 10m` bao phủ lại 10 phút gần thời điểm CQ chạy, không bảo đảm sửa mọi điểm đến muộn hơn 10 phút. Đối với backfill cũ, cần có **job backfill tổng hợp** (ví dụ `SELECT ... INTO` theo phạm vi cần tái lập) và đối soát.

### 5.3. InfluxDB 2.x OSS — Flux query và task

```flux
// Flux cho InfluxDB 2.x OSS; bucket sensors.
from(bucket: "sensors")
  |> range(
    start: 2026-12-01T10:00:00Z,
    stop: 2026-12-01T10:02:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_samples" and
    r._field == "temperature_c" and
    r.device_id == "s01"
  )
  |> aggregateWindow(
    every: 1m,
    fn: mean,
    createEmpty: false
  )
```

Flux truy vấn theo cột `_time` (event time của InfluxDB), không theo lúc record được gửi. Nếu late write đã được lưu, chạy lại query với cùng khoảng thời gian sẽ cập nhật AVG. Tuy nhiên **Flux task đã ghi giá trị tổng hợp** có thể không tự chạy lại toàn bộ các cửa sổ cũ.

InfluxDB 2.x task có tùy chọn `offset` để **trì hoãn thời điểm thực thi** mà vẫn duy trì khoảng thời gian tác vụ gốc, giúp chờ dữ liệu đến muộn trong dự kiến:

```flux
// Phác thảo phần đầu của Flux task InfluxDB 2.x.
option task = {
  name: "temperature_rollup",
  every: 1m,
  offset: 2m
}

// Phần pipeline thật cần chọn cửa sổ, bucket đích
// và chính sách ghi/khử trùng lặp theo thiết kế.
```

`offset=2m` không tạo watermark thần kỳ: dữ liệu đến sau 2 phút vẫn có thể bị bỏ khỏi rollup đã vật hóa. Nếu cần tính lại quá khứ, dùng task/job được thiết kế backfill và kiểm soát ghi lại cửa sổ.

### 5.4. InfluxDB 3 Core — SQL truy vấn theo timestamp

```sql
-- SQL của InfluxDB 3 Core; KHÔNG chạy bằng InfluxQL 1.x.
SELECT time, device_id, temperature_c, sequence
FROM sensor_samples
WHERE time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:03:00Z'
  AND device_id = 's01'
ORDER BY time ASC
```

Để lấy mẫu có timestamp lớn nhất:

```sql
SELECT time, device_id, temperature_c, sequence
FROM sensor_samples
WHERE device_id = 's01'
  AND time >= '2026-12-01T09:59:00Z'
  AND time < '2026-12-01T10:03:00Z'
ORDER BY time DESC
LIMIT 1
```

**InfluxDB 3 Core không hỗ trợ Flux**. Các lệnh SQL phía trên áp dụng cho **Core** qua `/api/v3/query_sql` hoặc client SQL/Flight phù hợp. Chúng không thể sử dụng trực tiếp trên InfluxDB 1.x/2.x OSS. InfluxDB 3 Core có Processing Engine/trigger để xử lý dữ liệu hoặc chạy theo lịch, nhưng **logic tái tính các cửa sổ đến muộn vẫn phải được thiết kế**; không giả định SQL query tự sửa một bản tổng hợp đã chốt.

### 5.5. Cẩn thận với boundary và timezone khi aggregate

Một khoảng thời gian nên được định nghĩa dạng **nửa mở** `[start, stop)`. Chẳng hạn cửa sổ [10:00:00, 10:01:00) chứa các điểm ở 10:00:00, 10:00:10, 10:00:20 và **không** chứa điểm đúng 10:01:00. Nếu một hệ thống dùng `<= stop` còn hệ khác dùng `< stop`, bạn có thể đếm đôi ở ranh giới cửa sổ.

InfluxDB thường lưu timestamp dưới dạng UTC; bộ công cụ hiển thị có thể đổi sang múi giờ người dùng. Một điểm 10:00 UTC sẽ hiển thị 17:00 tại Việt Nam (UTC+07), không phải dữ liệu bị chậm bảy giờ.

## 6. Hai sai lầm nguy hiểm khi ghi lại dữ liệu

### 6.1. Không lấy thời điểm *retry* làm thời điểm đo mới

Giả sử cảm biến đo 28.4°C lúc 10:00:10 và retry lúc 10:01:10:

**Sai về ngữ nghĩa:**

```text
# Không có timestamp: server gán giờ nhận gần 10:01:10.
sensor_samples,site=hcm,device_id=s01 temperature_c=28.4
```

Như vậy điểm 10:00:10 bị chuyển sang 10:01:10; biểu đồ có thể cho thấy “nhiệt độ lúc 10:01:10 là 28.4°C” dù thiết bị không đo lúc ấy.

**Đúng nếu event timestamp đáng tin:**

```text
# timestamp của measurement 10:00:10 được giữ qua mọi lần retry.
sensor_samples,site=hcm,device_id=s01 temperature_c=28.4,sequence=101i 1796119210000000000
```

Nếu không có đồng hồ nguồn đáng tin, có thể chọn thời gian gateway lần đầu nhận, nhưng phải **đặt tên đúng** cho timestamp và lưu tình trạng dữ liệu để người đọc hiểu giới hạn. Không nên chế ra một event time chính xác hơn nguồn có thể cung cấp.

### 6.2. Điểm trùng không phải “cập nhật an toàn theo thời gian đến”

InfluxDB định danh một điểm bằng measurement/table, **tập tags** và **timestamp**, không dùng `sequence` ở fields làm khóa.

**InfluxDB 1.x/2.x (TSM):** ghi trùng danh tính điểm hợp nhất field sets; nếu field cùng tên, giá trị điểm ghi sau thay thế giá trị cũ. Điều này không cung cấp exactly-once hay bảo đảm sửa đúng bản revision trong nghiệp vụ.

**InfluxDB 3 Core:** khi một field được ghi hai giá trị tại cùng table/tags/time, **không bảo đảm “last write wins”**; kết quả lưu có thể tùy flush/compaction. Không dựa vào retry cùng timestamp để sửa dữ liệu.

```text
# Cùng định danh điểm: sensor_samples + device_id=s01,site=hcm + time
# Hai lần ghi khác nhau chỉ có temperature_c (field) khác giá trị:
sensor_samples,device_id=s01,site=hcm temperature_c=28.4,sequence=101i 1796119210000000000
sensor_samples,device_id=s01,site=hcm temperature_c=28.9,sequence=101i 1796119210000000000
```

**Tách hai trường hợp:**

- **Retry cùng sự kiện, cùng payload:** có thể gây duplicate delivery; cần idempotency/dedup ở tầng ứng dụng khi tính tổng số sự kiện. Đừng dựa vào “số HTTP request thành công” làm số điểm độc nhất.
- **Dữ liệu được hiệu chỉnh:** nếu cần giữ cả bản gốc và bản sửa, thiết kế **append-only** cho một bảng correction/revision riêng (timestamp là lúc sửa, lưu `original_event_time`, event ID và revision dưới schema phù hợp) hoặc lưu hồ sơ chỉnh sửa trong hệ nguồn. Tránh cố đè một điểm cũ trên Core.

Thêm `event_id` hoặc `revision` vào tags để ép danh tính duy nhất có thể làm tăng cardinality (đặc biệt trên TSM 1.x/2.x); nếu chọn phương án này phải đo khối lượng và khả năng truy vấn, không coi là giải pháp mặc định. Tách raw events và rollup “canonical” bằng logic xử lý bên ngoài là lựa chọn dễ kiểm soát hơn trong nhiều hệ thống.

## 7. Watermark, cửa sổ chờ và phương án xử lý dữ liệu muộn

InfluxDB là kho chuỗi thời gian, **không tự áp dụng watermark cho mọi truy vấn/ingest như một streaming engine xử lý event time**. Nếu hệ thống yêu cầu đóng/mở lại cửa sổ theo độ trễ, bạn phải thiết kế tại Kafka Streams, Flink, ứng dụng xử lý hoặc một tác vụ tương đương.

### 7.1. Watermark đơn giản

Với mỗi thiết bị/partition, giả sử:

```text
max_event_time_seen = timestamp sự kiện lớn nhất đã nhận
allowed_lateness    = 2 phút
watermark           = max_event_time_seen - allowed_lateness
```

Khi đã thấy event time lớn nhất là **10:05**, watermark ước lượng **10:03**. Giả sử pipeline dùng quy tắc đóng những cửa sổ một phút có `window_end <= watermark`; lúc đó các cửa sổ kết thúc không muộn hơn 10:03 có thể được chốt. Nếu sau đó sự kiện 10:02:40 xuất hiện, nó là dữ liệu **đến sau watermark**; hệ thống phải chọn rõ hành vi (bỏ qua tổng hợp realtime, đưa vào luồng correction, hoặc cập nhật lại kết quả).

Đây là **watermark dựa trên dữ liệu đã thấy**, không phải một sự thật về đồng hồ thiết bị; nếu clock skew +3 phút tạo event time 10:08, watermark có thể tăng sai và đóng cửa sổ quá sớm. Nhiều luồng có tốc độ phát khác nhau thường cần watermark theo partition, phát hiện idle sources, và giới hạn skew.

### 7.2. Chọn chính sách theo yêu cầu sử dụng

| Yêu cầu | Cách xử lý | Đánh đổi |
|---|---|---|
| Dashboard gần realtime | Dùng điểm vừa nhận, query cửa sổ recent theo event time; hiển thị “provisional” | Giá trị của phút vừa qua có thể thay đổi. |
| Alert nhạy với latency | Phân biệt “thiết bị offline”, “sensor đo vượt ngưỡng” và “dữ liệu mới đến chậm”; xử lý freshness | Chờ quá lâu sẽ giảm độ nhanh của cảnh báo. |
| Báo cáo tổng hợp đáng tin | Giữ cửa sổ mở theo quantile lag và backfill/recompute cửa sổ trễ | Tăng chi phí xử lý, có thể phải sửa số liệu đã công bố. |
| Sổ kiểm toán/sự kiện nghiệp vụ | Lưu nguồn sự thật append-only, ID duy nhất, revision và quy tắc đối soát | Không thể chỉ trông cậy vào quy tắc duplicate points của TSDB. |
| Dữ liệu không tin được timestamp nguồn | Ghi nhận `receive_time` đáng tin và `device_time` để điều tra | Mất tính chính xác về thời điểm đo nếu chưa thể hiệu chỉnh. |

**Tổng hợp gợi ý:**

1. Chọn cửa sổ sự kiện (ví dụ 1 phút), retention và SLA độ trễ.
2. Đo phân phối lag sau khi loại các thiết bị có đồng hồ lệch rõ rệt; xem p50/p95/p99 và tỷ lệ quá ngưỡng.
3. Chọn allowed lateness đủ đáp ứng phần lớn lưu lượng, chẳng hạn 2 phút nếu phần lớn gói dưới 90 giây.
4. Giữ raw points đủ lâu để có thể tính lại sau mất mạng.
5. Tạo cơ chế backfill/recompute cho các khoảng có dữ liệu đến sau thời hạn; theo dõi revision của rollup và tránh gửi alert lặp khi replay.
6. Hiển thị mốc `last_updated_at` và “chưa đủ dữ liệu” cho dashboard nếu độ trễ có thể tác động đến quyết định.

### 7.3. Không nhầm hai cách viết aggregate

- **Tính lúc truy vấn (on-demand):** `SELECT MEAN(...)`, Flux `aggregateWindow()`, SQL `AVG(...)` chạy lại trên raw points hiện có, nên có thể tự phản ánh late point **nếu raw point còn truy vấn được và trong khoảng lọc**.
- **Aggregate vật hóa:** CQ 1.x, Flux task 2.x, plugin/job 3 Core, warehouse rollup… đã ghi **một kết quả tại thời điểm chạy**; cần lịch resample/replay hoặc cơ chế cập nhật để phản ánh dữ liệu đến sau.

Nếu raw đã hết retention hoặc timestamp bị sai lệch quá lớn, query lại cũng không tạo ra “dữ liệu đúng” từ hư không.

## 8. Đồng bộ đồng hồ và chuẩn hóa timestamp

### 8.1. Đồng hồ được đồng bộ nhưng vẫn phải đo độ bất định

Thực hành vận hành:

- Dùng NTP/chrony cho gateway và server có thể kết nối mạng; dùng PTP nếu môi trường yêu cầu độ chính xác cao hơn và hạ tầng hỗ trợ. Thiết bị mất mạng lâu cần RTC ổn định và ghi nhận tình trạng đồng bộ.
- Đưa `clock_offset_ms` hoặc `time_uncertainty_ms` vào telemetry **của gateway/thiết bị** nếu có cơ chế đo đáng tin.
- Đo độ lệch trước/sau reconnect và sau thay nguồn điện/firmware; phát hiện bước nhảy `time` bất thường.
- Không lấy `timezone offset` làm “sửa clock drift”. Offset múi giờ chỉ là cách diễn giải cùng một thời điểm, còn drift là sai nhịp đồng hồ.
- Dùng UTC (RFC3339 có `Z` hoặc offset rõ) cho event time; timezone địa phương dùng ở tầng trình bày.

### 8.2. Chiến lược khi nguồn không có đồng hồ đủ chính xác

Có ba cách khác nhau, phải công bố trong schema:

**A. Trusted event time:** thiết bị có timestamp được đồng bộ, gateway giữ nguyên. Dùng khi đo lịch sử/độ trễ cần chính xác.

**B. Trusted receive time:** thiết bị không có đồng hồ tin cậy, gateway gán timestamp lần đầu nhận; lưu `device_reported_time` (nếu có) như field thô để điều tra. Dùng cho giám sát “lúc gateway thấy dữ liệu”, không khẳng định thời gian phép đo.

**C. Corrected event time:** nguồn có offset được đo bằng đồng hồ tham chiếu và kèm độ bất định. Gateway tính `corrected_time = device_time - estimated_offset` và giữ timestamp nguyên gốc, offset, phiên bản thuật toán. Áp dụng nếu có cơ sở kỹ thuật và cần audit cách hiệu chỉnh.

Ví dụ record từ gateway:

```json
{
  "device_id": "s01",
  "device_time": "2026-12-01T10:03:00Z",
  "gateway_received_at": "2026-12-01T10:00:02Z",
  "estimated_clock_offset_ms": 180000,
  "corrected_event_time": "2026-12-01T10:00:00Z",
  "clock_quality": "ntp_verified"
}
```

Đây là dữ liệu **minh họa** sau một phép đo offset đáng tin, không phải công thức “gateway received − 2 giây” mặc định cho mọi mạng. Nếu không đo được offset, đánh dấu `clock_quality="unknown"` và quarantine/đưa dữ liệu vào tập cần kiểm tra theo chính sách hệ thống.

## 9. Cấu hình Telegraf giữ timestamp của cảm biến

Giả sử thiết bị gửi MQTT JSON (Unix milliseconds, UTC):

```json
{
  "device_id": "s01",
  "site": "hcm",
  "measured_at_ms": 1796119210000,
  "temperature_c": 28.4,
  "sequence": 101
}
```

Một cấu hình minh họa dùng input `mqtt_consumer` và parser `json_v2`:

```toml
# Telegraf cấu hình input MQTT; thay broker, topic và credentials.
[[inputs.mqtt_consumer]]
  servers = ["tcp://localhost:1883"]
  topics = ["factory/sensors/+/readings"]
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_samples"
    timestamp_path = "measured_at_ms"
    timestamp_format = "unix_ms"
    timestamp_timezone = "UTC"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "device_id"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "site"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "sequence"
      type = "int"

# Chỉ dùng một output theo phiên bản đích, ví dụ InfluxDB 2.x OSS:
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "sensors"
```

Các điểm quan trọng:

1. `timestamp_path` chọn **thời gian đo** từ payload; `timestamp_format="unix_ms"` xác định milliseconds, không để parser tự dùng thời điểm nhận.
2. Unix epoch là UTC, không áp múi giờ “Asia/Ho_Chi_Minh” lên số milliseconds chuẩn. `timestamp_timezone` có ý nghĩa khi parse chuỗi không có offset; với Unix milliseconds chuẩn, múi giờ không làm thay đổi epoch.
3. `measurement_name` dùng một tên ổn định, tags giữ device/site, fields giữ nhiệt độ/sequence.
4. Đường output v2 trỏ **InfluxDB 2.x OSS**; nếu đích là InfluxDB 3 Core, chọn output `influxdb_v3` (Telegraf hỗ trợ từ 1.38) hoặc đường ghi tương thích v2 theo cấu hình Core; không giữ nguyên org/token 2.x mà hy vọng Core nhận.
5. Telegraf không tự bảo đảm timestamp **đúng về mặt vật lý**. Nếu cảm biến gửi thời gian lệch, cấu hình parser vẫn lưu timestamp lệch; phần kiểm chứng offset cần nằm ở thiết bị/gateway/pipeline kiểm soát dữ liệu.

**Kiểm tra parse:** `telegraf --config telegraf.conf --test --test-wait 10` giúp theo dõi service input nhận bản tin và in line protocol. Test mode không chạy output ghi thực; muốn xác nhận server đã lưu phải gửi một điểm kiểm thử rồi query readback. Với MQTT là input service, `--test-wait` cần đủ lâu để một bản tin tới trong giai đoạn test.

### 9.1. Tình huống dữ liệu có timestamp dạng chuỗi

Nếu payload là:

```json
{"measured_at":"2026-12-01T17:00:10+07:00","temperature_c":28.4}
```

thì **17:00:10 +07:00 = 10:00:10 UTC**. Trong parser `json_v2` có thể chọn:

```toml
[[inputs.mqtt_consumer.json_v2]]
  measurement_name = "sensor_samples"
  timestamp_path = "measured_at"
  timestamp_format = "2006-01-02T15:04:05Z07:00"
```

Cú pháp Go reference time yêu cầu mốc “2006-01-02T15:04:05Z07:00”, không sử dụng mẫu Java `yyyy-MM-dd HH:mm:ss`. Trường timezone có offset tường minh sẽ được chuẩn hóa theo UTC. Với chuỗi thiếu offset (như `2026-12-01 17:00:10`), phải biết timezone thực của thiết bị mới diễn giải chính xác.

### 9.2. Khi Telegraf nhận các gói ngoài thứ tự

Parser JSON đọc timestamp của từng gói; nó **không tự sắp xếp và chờ đủ sequence** trước khi gửi InfluxDB. Nếu yêu cầu bảo đảm thứ tự và phát hiện gói mất, dùng gateway/consumer hoặc streaming processor để:

- Theo dõi `(device_id, sequence)` hoặc event ID, nhưng có cơ chế reset/rollover sequence sau reboot.
- Ghi nhận sự kiện trùng, gap, out-of-order và thời gian đợi.
- Chờ có giới hạn hoặc tiếp tục ghi raw ngay rồi xử lý aggregate bù trễ.
- Kiểm soát queue/buffer và retry; lưu dữ liệu gốc đủ lâu để replay.

## 10. Retention, alert và “độ tươi” của dữ liệu

### 10.1. Retention phải tính đến độ trễ tối đa và backfill

Giả sử giữ raw points 24 giờ nhưng có gateway offline 48 giờ. Khi thiết bị khôi phục và replay các số đo từ 48 giờ trước, chúng đã quá tuổi retention theo **event time**. Tùy phiên bản/thiết lập, điểm có thể bị từ chối hoặc biến mất khỏi kết quả truy vấn; **không được kỳ vọng rằng “mới vừa ghi vào” sẽ được giữ thêm 24 giờ tính từ lúc nhận**.

Các thế hệ InfluxDB khác nhau ở đơn vị quản trị retention:

| Họ InfluxDB | Đối tượng retention | Lưu ý với late arrival |
|---|---|---|
| InfluxDB 1.x OSS | Retention policy (RP) của database | Shard/RP và timestamp của điểm quyết định vùng dữ liệu; backfill cần vào RP phù hợp. |
| InfluxDB 2.x OSS | Bucket retention | Điểm event time đã quá tuổi có thể không nằm trong dữ liệu còn lưu được; kiểm tra cấu hình bucket. |
| InfluxDB 3 Core | Database retention (mặc định không hết hạn nếu không đặt) | Dữ liệu quá tuổi bị lọc khỏi **query** theo timestamp, có thể còn vật lý trước khi được dọn. |

Một thiết kế thường dùng: **raw retention đủ dài** để đáp ứng cửa sổ replay lớn nhất, thêm khoảng dự phòng cho xử lý lỗi; **rollup retention dài hơn** để phục vụ báo cáo; dữ liệu lưu buộc lâu dài đưa vào kho/đối tượng lưu trữ có chính sách phù hợp. Không dùng retention để “chữa” đồng hồ thiết bị sai.

### 10.2. Cảnh báo giá trị và cảnh báo dữ liệu cũ là hai bài toán

Một alert “nhiệt độ trên 38°C trong 5 phút gần nhất” có thể gặp ba trường hợp:

1. Thiết bị thực sự đang nóng, dữ liệu realtime hợp lệ → phát cảnh báo nhiệt độ.
2. Thiết bị đã offline, chỉ còn số đo cũ → cảnh báo **no data / stale data**; không coi thiếu điểm là nhiệt độ bình thường.
3. Dữ liệu đo lúc 10:00 tới lúc 10:20, có 39°C → có thể cần cảnh báo “historical threshold crossed” hoặc ghi sự cố theo chính sách; **không mặc định phát alert như thể nhiệt độ đang 39°C lúc 10:20**.

Nếu điểm mang timestamp tương lai do clock skew, phép kiểm tra “giờ đo lớn nhất” có thể tưởng rằng thiết bị đã có dữ liệu tươi trong thời gian tới. Nên giám sát riêng:

- `last_receive_time` trên gateway theo đồng hồ tin cậy.
- `last_event_time` theo timestamp nguồn (đã đánh giá chất lượng).
- `observed_lag_ms` và phần trăm âm/bất thường.
- Tỷ lệ missing sequence, duplicate/replay, queue backlog và kết quả ghi thành công.
- Số sự kiện bị quarantine vì timestamp ngoài khoảng chấp nhận.

**Đừng coi alert engine của InfluxDB 1.x/2.x/3 Core là một bộ hành vi giống nhau.** Trên 2.x, Checks/Notification Rules/Flux tasks có mô hình riêng; 3 Core có Processing Engine/trigger nhưng không chạy Flux. Việc chọn chính sách late window phải được kiểm thử trên hệ alert thật của phiên bản đang dùng.

### 10.3. Quy tắc chất lượng timestamp thực tế

Ví dụ tại gateway nhận bản tin (có đồng hồ tin cậy):

```text
now_utc = gateway_receive_time

if event_time > now_utc + 30 seconds:
    quarantine("future timestamp / suspected clock skew")
else if event_time < now_utc - 48 hours:
    quarantine_or_archive("too old for realtime retention")
else:
    ingest_raw_point_with_event_time()
    update_receive_time_monitor()
```

Các ngưỡng **30 giây** và **48 giờ** chỉ là giả định ví dụ. Phải chọn dựa trên đồng hồ, độ trễ mạng, loại cảm biến, retention và nhu cầu báo cáo. Một sự kiện trong quá khứ 49 giờ có thể hoàn toàn hợp lệ cho nghiệp vụ backfill; đừng xóa dữ liệu có giá trị chỉ vì nó quá ngưỡng realtime — có thể chuyển sang đường archive/replay có kiểm soát.

## 11. Thiết kế pipeline chịu late/out-of-order/skew

```mermaid
flowchart LR
    D["Sensor: value, seq, device_time"]
    G["Gateway: trusted receive time"]
    V{"Timestamp hợp lệ?"}
    Q["Quarantine / điều tra offset"]
    B["Raw buffer + event-id dedup"]
    I[("InfluxDB raw data")]
    W["Window / watermark / backfill"]
    R[("Rollup / dashboard")]
    A["Alerts: threshold + freshness"]
    D --> G --> V
    V -- "Không" --> Q
    V -- "Có" --> B --> I
    I --> W --> R
    G --> A
    W --> A
    Q --> A
```

**Thứ tự triển khai hợp lý:**

1. **Tại nguồn:** xuất timestamp có offset/epoch rõ, seq/event ID khi có thể, firmware version, chất lượng đồng hồ; tránh tái sử dụng sequence mà không có boot/session ID.
2. **Tại gateway:** thêm received timestamp từ đồng hồ tin cậy, so sánh event time với receive time, đo skew/lag, quarantine ngoại lệ; ghi nhận cả nguyên nhân missing timestamp.
3. **Tại đường nhận:** buffer bền vững và retry có kiểm soát; ghi log dòng lỗi theo batch; không biến bản retry thành event mới.
4. **Tại InfluxDB:** giữ raw event time, tags/fields ổn định, timestamp precision rõ; chọn retention khớp horizon.
5. **Tại tầng xử lý:** dedup theo ID/sequence phù hợp, watermark theo từng nguồn, công bố trạng thái provisional/final, khả năng recompute.
6. **Tại dashboard/alert:** tách “mẫu mới nhất theo event time” với “lần cuối nhận tin”; hiển thị freshness, giám sát backlog và điểm quá hạn.
7. **Tại vận hành:** diễn tập mất mạng, clock jump, replay trùng, backfill vượt retention và rollback cấu hình parser.

### 11.1. Theo dõi độ trễ bằng các chỉ số nào?

Giả sử lag có độ chính xác tốt, thu thập:

| Metric | Ý nghĩa | Cách dùng |
|---|---|---|
| `ingest_lag_ms` | Chênh lệch giữa thời điểm ghi và event time | p95/p99 đánh giá sức khỏe pipeline; lọc điểm clock_bad trước khi diễn giải. |
| `clock_offset_ms` | Độ lệch đồng hồ nguồn ước lượng | Theo dõi drift, cảnh báo khi vượt ngưỡng thiết bị. |
| `out_of_order_count` | Số event có thời gian/seq lùi theo cùng source | Phát hiện reorder sau reconnect hoặc xử lý song song. |
| `late_beyond_watermark_count` | Số event tới sau khi cửa sổ đã đóng | Đánh giá tỷ lệ cần backfill hoặc correction. |
| `time_future_count` | Số điểm timestamp vượt gateway time quá mức | Phát hiện đồng hồ chạy nhanh/nhầm timezone. |
| `oldest_buffered_event_age_s` | Tuổi của event còn kẹt trong queue | Phát hiện nguy cơ mất dữ liệu do retention và backlog. |
| `last_receive_age_s` | Độ lâu kể từ khi gateway nhận gói gần nhất | Cảnh báo no-data độc lập với đồng hồ cảm biến. |

**Cẩn thận:** p95 của `t_receive - t_event` sẽ bị bóp méo nếu nhiều thiết bị có skew. Cần tính `clock_offset` bằng phương pháp đáng tin hoặc tách rõ “observed lag” và “network + buffering delay” để tránh kết luận sai.

## 12. Bài tập thực hành và đáp án

### Bài tập 1 — Phân loại hiện tượng

Một cảm biến có chuỗi:

| Gói | seq | Event time | Receive time |
|---|---:|---|---|
| A | 201 | 08:00:00 | 08:00:01 |
| B | 203 | 08:00:20 | 08:00:21 |
| C | 202 | 08:00:10 | 08:00:35 |
| D | 204 | 08:04:00 | 08:01:00 |

**Câu hỏi:**

1. Gói nào out-of-order so với thứ tự nhận?
2. Gói nào có observed lag âm và nguyên nhân có thể?
3. Nếu ngưỡng late là 10 giây, gói nào vượt ngưỡng?
4. Tại 08:00:36, nếu yêu cầu “mẫu mới nhất theo event time đã nhận” thì seq nào đứng đầu? Nếu D cũng đã nhận lúc 08:01:00, điều gì phải kiểm tra trước khi tin nó là “mới nhất”?

**Đáp án:**

1. C, vì seq 202/event 08:00:10 tới sau seq 203/event 08:00:20.
2. D: event 08:04:00 nhưng nhận 08:01:00, lag **−180 giây**; có thể clock chạy nhanh hoặc payload sai timestamp/timezone. Không thể quy do mạng nhanh.
3. C có lag **25 giây** (08:00:35 − 08:00:10), vượt 10 giây; A/B không vượt. D là ngoại lệ thời gian cần kiểm tra.
4. Tại 08:00:36, seq 203 là event time mới nhất trong những gói A/B/C đã tới. Khi D đến, cần **xác minh clock_quality**, tránh để timestamp tương lai làm sai dashboard và watermark.

### Bài tập 2 — Tính lại trung bình khi có late point

Cửa sổ [10:00, 10:01) nhận hai số đo 28.0°C và 29.5°C trước 10:01. Sau đó tới thêm số đo 28.4°C, event time nằm trong cửa sổ cũ.

**Tính:**

- Trước late point: `(28.0 + 29.5)/2 = 28.75°C`.
- Sau late point: `(28.0 + 29.5 + 28.4)/3 = 28.633...°C`.

**Giải thích:** Query trực tiếp trên raw points sẽ thay đổi khi late point được lưu. Nếu đã vật hóa điểm rollup 28.75, phải có job resample/backfill hoặc chấp nhận rollup cũ là provisional theo hợp đồng dữ liệu.

### Bài tập 3 — Phân biệt lỗi timestamp

Một thiết bị tạo sự kiện lúc `2026-12-01T10:00:10Z` có Unix milliseconds là `1796119210000`. Client gửi con số này tới endpoint v2 của InfluxDB với `precision=ns`.

**Lỗi:** server hiểu `1796119210000` là số nanoseconds kể từ epoch, tức nằm gần 1970, không ở ngày 2026-12-01. **Sửa:** dùng `precision=ms` trên endpoint v1/v2 hoặc nhân thêm 1.000.000 để chuyển milliseconds → nanoseconds. Với native InfluxDB 3 Core v3, khai báo `precision=millisecond` khi gửi milliseconds.

### Bài tập 4 — Watermark có xử lý được sai lệch đồng hồ?

Đã nhận event time lớn nhất 10:05, allowed lateness 2 phút. Một thiết bị mới kết nối có đồng hồ chạy nhanh 5 phút và gửi điểm time=10:10 dù thời gian thật chỉ 10:05.

**Đáp án:** Watermark `max_event_time_seen - 2m` có thể nhảy lên 10:08 và đóng sớm các cửa sổ. Trước khi đưa điểm vào cập nhật watermark, cần xác thực khoảng sai lệch timestamp và quarantine/correct. Chỉ “tăng allowed lateness” không giải quyết nguồn clock sai.

### Bài tập 5 — Chọn cách ghi theo phiên bản

- **InfluxDB 1.x:** giữ event timestamp và ghi qua `/write?db=...&precision=s` nếu timestamp là epoch seconds.
- **InfluxDB 2.x OSS:** giữ event timestamp, bucket/org/token, Flux để query; task `offset` chỉ xử lý lateness trong phạm vi thiết kế.
- **InfluxDB 3 Core:** giữ event timestamp, native `/api/v3/write_lp?db=...&precision=second` cho epoch seconds; SQL hoặc InfluxQL để query, không gửi Flux; lưu ý duplicate overwrite không xác định.

**Câu hỏi thêm:** Nếu retention 24 giờ mà sensor offline 48 giờ, có nên gửi retry thẳng vào bucket/database realtime? **Không nên mặc định.** Hãy kiểm tra quy tắc retention và chọn đường backfill/archive hoặc tăng retention dự kiến theo yêu cầu trước khi triển khai.

## 13. Checklist triển khai thực tế

- [ ] Quy định ý nghĩa timestamp: event time của cảm biến hay receive time của gateway?
- [ ] Payload có timezone/offset hoặc epoch + đơn vị chính xác; không trộn milliseconds và nanoseconds.
- [ ] Theo dõi đồng bộ đồng hồ, clock offset/drift và dữ liệu ở tương lai.
- [ ] Không thay timestamp gốc bằng giờ retry.
- [ ] Có ID/sequence phù hợp để phát hiện gói lặp và sai thứ tự.
- [ ] Truy vấn InfluxQL/Flux/SQL ghi rõ phiên bản; cửa sổ [start, stop) và timezone nhất quán.
- [ ] Alert có cơ chế nhận diện dữ liệu cũ, no-data và future timestamp.
- [ ] Retention raw đủ cho late arrival/replay; đã kiểm tra backfill quá hạn.
- [ ] Rollup có chính sách chờ (allowed lateness) và xử lý cập nhật lại.
- [ ] Telegraf parser lấy timestamp đúng từ payload; đã readback bằng query thực.
- [ ] Đã diễn tập mất mạng, gateway reboot, clock jump, DST, retry và backfill.

**Ghi nhớ:** InfluxDB lưu trữ và truy vấn điểm theo timestamp; **nó không thể tự biết timestamp từ thiết bị có đúng hay không, cũng không tự đóng lại mọi cửa sổ phân tích đã công bố**. Một pipeline chuỗi thời gian đáng tin cần xác định nguồn thời gian, kiểm tra sai lệch, giữ raw data, xử lý lateness và quản trị retention/alert phù hợp với từng thế hệ InfluxDB.

## Tài liệu tham khảo chính thức

1. InfluxDB 1.x — Line protocol và đồng bộ thời gian: https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/
2. InfluxDB 1.x — Continuous Queries, `RESAMPLE EVERY/FOR` và backfill: https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/
3. InfluxDB 2.x — Ghi dữ liệu lịch sử, shard và timestamp: https://docs.influxdata.com/influxdb/v2/reference/faq/
4. InfluxDB 2.x — Handle duplicate points: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/
5. InfluxDB 2.x — Task `offset` cho dữ liệu đến muộn: https://docs.influxdata.com/influxdb/v2/process-data/task-options/
6. InfluxDB 3 Core — Line protocol, timestamp và duplicate points: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
7. InfluxDB 3 Core — Write API và timestamp precision theo endpoint: https://docs.influxdata.com/influxdb3/core/api/write-data/
8. InfluxDB 3 Core — Retention dựa trên timestamp tại query time: https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/
9. InfluxDB 3 Core — Ghi dữ liệu từ mọi thời kỳ, tối ưu cho dữ liệu gần đây: https://docs.influxdata.com/influxdb3/core/get-started/write/
10. InfluxDB 3 Core — Processing Engine/trigger: https://docs.influxdata.com/influxdb3/core/get-started/process/
11. Telegraf — JSON v2 parser `timestamp_path`, `unix_ms`: https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/
12. Telegraf — Parse timestamps/timezones và test input service: https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/
