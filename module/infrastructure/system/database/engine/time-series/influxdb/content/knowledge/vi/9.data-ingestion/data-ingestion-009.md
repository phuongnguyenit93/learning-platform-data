# Nạp dữ liệu lịch sử và xử lý điểm đến muộn

> **Chương: Ghi dữ liệu — InfluxDB.** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, tập trung vào dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Nội dung này hướng dẫn tổ chức một đợt **historical backfill** (nạp dữ liệu lịch sử) và vận hành luồng **late-arriving points** (điểm đến muộn): chuẩn bị nguồn, chia lô, ghi lại dữ liệu với thời điểm sự kiện, checkpoint, retry, đối soát và tính lại dữ liệu tổng hợp. Bài tập trung vào quy trình ingestion; cú pháp line protocol và chuyển đổi timestamp chỉ được nhắc ở mức cần thiết để bảo đảm lần ghi đúng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **backfill**, **replay**, **late arrival**, **retry** và **reprocessing** trong một pipeline chuỗi thời gian.
2. Lập kế hoạch nạp lịch sử theo khoảng thời gian, nguồn dữ liệu, retention, dung lượng, tốc độ ghi và khả năng khôi phục.
3. Chia dữ liệu thành batch/chunk có giới hạn, quản lý checkpoint và tiếp tục sau lỗi mà không bỏ sót khoảng thời gian.
4. Chọn API ghi phù hợp cho InfluxDB 1.x, 2.x OSS và 3 Core; kiểm tra kết quả thực tế thay vì chỉ dựa vào HTTP status.
5. Xây dựng retry có backoff, xử lý lỗi theo nhóm và kiểm soát bản ghi trùng khi replay.
6. Xử lý điểm đến sau khi cửa sổ tổng hợp đã chạy: query lại raw data, tính lại rollup và phát hành kết quả hiệu chỉnh.
7. Theo dõi freshness, backlog, tỷ lệ late points, số lượng điểm đã nạp và sai khác với nguồn gốc.

## 2. Thuật ngữ và ranh giới của bài toán

Các khái niệm sau thường bị gọi chung là “import dữ liệu”, nhưng chúng giải quyết các tình huống khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Historical backfill** | Nạp dữ liệu lịch sử chưa từng có trong InfluxDB đích | Chuyển dữ liệu 30 ngày từ file CSV/Parquet hoặc hệ thống cũ sang bucket mới. |
| **Replay** | Phát lại một tập sự kiện đã từng đi qua pipeline | Đọc lại log từ message broker sau khi consumer gặp sự cố. |
| **Late arrival** | Điểm được ghi sau thời điểm mà hệ thống kỳ vọng, nhưng timestamp sự kiện thuộc một cửa sổ cũ | Cảm biến đo lúc 10:00, gateway chỉ gửi lại lúc 10:20. |
| **Retry** | Gửi lại một batch/request do lỗi tạm thời | HTTP timeout hoặc 503 khiến collector thử gửi lại. |
| **Reprocessing** | Chạy lại phép biến đổi/tổng hợp trên dữ liệu gốc | Tính lại trung bình 5 phút sau khi một số điểm cũ được nạp bổ sung. |
| **Correction** | Bổ sung hoặc thay thế kết quả đã công bố theo quy trình có kiểm soát | Sửa rollup 10:00–10:05 sau khi nhận đủ mẫu còn thiếu. |

Một điểm đến muộn không nhất thiết là dữ liệu sai. Nó có thể là một phép đo hợp lệ bị giữ trong bộ đệm do mất mạng. Ngược lại, một điểm vừa tới cũng có thể chứa timestamp sai. **Thời điểm nhận và thời điểm sự kiện là hai thuộc tính khác nhau**; pipeline backfill phải giữ nguyên event time đáng tin cậy từ nguồn.

### 2.1. Phân biệt luồng realtime và luồng lịch sử

```mermaid
flowchart LR
    A["Sensor / ứng dụng / hệ thống cũ"] --> B["Nguồn dữ liệu hoặc durable queue"]
    B --> C["Ingestion realtime"]
    B --> D["Backfill / replay worker"]
    C --> E["Validate + normalize"]
    D --> E
    E --> F["Batch writer"]
    F --> G[("InfluxDB raw bucket / RP / database")]
    G --> H["Query / dashboard"]
    G --> I["Recompute rollup"]
    I --> J[("Bucket / RP / table tổng hợp")]
    J --> H
```

Hai luồng có thể dùng cùng schema và đích lưu, nhưng cần kiểm soát riêng:

- **Realtime:** ưu tiên độ trễ thấp, batch nhỏ và liên tục, phát hiện dữ liệu mới nhất không cập nhật.
- **Backfill:** ưu tiên tính đầy đủ, tốc độ có giới hạn, checkpoint theo phạm vi dữ liệu, khả năng tiếp tục và đối soát.
- **Late points:** có thể đi qua realtime retry hoặc backfill worker; điều quan trọng là timestamp sự kiện và quy tắc cập nhật rollup phải nhất quán.

Không nên để một đợt backfill lớn chiếm hết băng thông ghi, khiến Telegraf realtime bị timeout. Hãy cấp ngân sách throughput riêng hoặc giới hạn concurrency cho worker lịch sử.

## 3. Chuẩn bị trước khi nạp dữ liệu lịch sử

Một đợt backfill đáng tin cậy bắt đầu từ **hợp đồng dữ liệu và phạm vi nguồn**, không bắt đầu bằng việc đẩy ngay một file lớn vào HTTP API.

### 3.1. Kiểm kê nguồn dữ liệu

Trước khi chạy, xác định:

- Nguồn là file line protocol, CSV, Parquet, database cũ, message broker hay API của ứng dụng.
- Phạm vi thời gian cần nạp: ví dụ `[start, stop)`, dùng khoảng nửa mở để tránh hai chunk cùng lấy một điểm ở ranh giới.
- Timestamp nguồn là event time hay thời điểm export/nhận; đơn vị epoch và timezone đã rõ chưa.
- Measurement/table, tags, fields, kiểu dữ liệu và đơn vị có khớp schema đích không.
- Có ID sự kiện hoặc sequence để phát hiện trùng/lỗ hổng không.
- Có bản ghi bị sửa sau khi xuất file hay không; nguồn có thể cung cấp snapshot nhất quán hay không.
- Số dòng, số điểm, dung lượng file, tốc độ sinh dữ liệu và số ngày lịch sử.

**Không tự tạo timestamp mới cho dữ liệu lịch sử chỉ để dễ ghi.** Nếu nguồn có thời điểm đo đáng tin, giữ nguyên thời điểm đó xuyên suốt export, transform, retry và write.

### 3.2. Kiểm tra retention trước khi nạp

Backfill cần một nơi có thể giữ được thời gian của các điểm. Nếu điểm lịch sử đã cũ hơn chính sách retention của đích, việc gửi lại không biến nó thành dữ liệu mới.

| Họ InfluxDB | Cấu hình retention | Điều cần kiểm tra trước backfill |
|---|---|---|
| InfluxDB 1.x OSS | Retention policy (RP) của database | RP đích, shard group và khoảng timestamp của dữ liệu cũ. |
| InfluxDB 2.x OSS | Retention của bucket | Bucket có đủ thời gian lưu cho event time và replay horizon không. |
| InfluxDB 3 Core | Retention của database | Query lọc dữ liệu theo timestamp; điểm quá tuổi có thể không xuất hiện dù storage chưa dọn vật lý xong. |

Nếu dữ liệu cần giữ 2 năm nhưng bucket realtime chỉ giữ 30 ngày, hãy chọn đích lưu phù hợp trước khi import. Có thể dùng một bucket/database raw lịch sử riêng, nhưng cần thống nhất cách truy vấn và retention. **Đừng đổi retention production chỉ để làm một lần backfill** nếu chưa đánh giá dung lượng và yêu cầu lưu giữ.

### 3.3. Tạo manifest cho đợt nạp

Manifest là bản ghi điều phối của pipeline, lưu bên ngoài InfluxDB hoặc trong hệ thống orchestration. Ví dụ:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `job_id` | `backfill-sensor-2026-12` | Nhận diện lần chạy. |
| `source` | `archive/sensor-dec-01.lp` | Truy vết nguồn. |
| `target` | `sensors_raw` | Xác định bucket/RP/database. |
| `start_time`, `stop_time` | 10:00–13:00 UTC | Phạm vi nửa mở cần nạp. |
| `chunk_id` | `2026-12-01T10:00Z` | Phạm vi từng lô. |
| `input_lines` | 5.000 | Số dòng nguồn trong lô. |
| `status` | pending/running/verified/failed | Trạng thái xử lý. |
| `attempts` | 2 | Số lần thử. |
| `checksum` | SHA-256 của chunk | Xác minh file không thay đổi. |
| `verified_points` | 4.998 | Số điểm đã đối soát. |

Manifest giúp biết chính xác **chunk nào đã hoàn tất**, chunk nào cần retry và dữ liệu nào đã được xác minh. Không dùng một biến “last timestamp” đơn giản nếu có nhiều thiết bị hoặc các nguồn đến không theo thứ tự: một thiết bị có thể đã tới 13:00 trong khi thiết bị khác vẫn còn dữ liệu 10:15.

## 4. Chọn cách chia batch và chunk

### 4.1. Chunk theo thời gian và theo nguồn

Một file chứa nhiều tháng dữ liệu không nên được gửi thành một request khổng lồ. Chia theo hai chiều:

- **Time chunk:** ngày, giờ hoặc 15 phút tùy mật độ dữ liệu và giới hạn xử lý.
- **Source partition:** site, device group, host group hoặc partition key của broker.

Ví dụ, backfill 3 giờ cho 300 cảm biến lấy mẫu mỗi 10 giây:

```text
3 giờ × 60 phút/giờ × 60 giây/phút ÷ 10 giây/mẫu
= 1.080 mẫu / cảm biến

1.080 × 300 cảm biến = 324.000 điểm đo (nếu mỗi mẫu là một điểm).
```

Nếu chia mỗi 15 phút, có 12 time chunks; mỗi chunk xấp xỉ 27.000 điểm trên toàn bộ 300 cảm biến. Có thể chia tiếp theo site/device group để giới hạn kích thước batch. Nếu mỗi điểm có nhiều fields, số dòng line protocol có thể vẫn là một dòng/điểm; số field values và số bytes cần ước lượng riêng.

### 4.2. Kích thước batch không có một con số đúng cho mọi hệ thống

Bắt đầu với vài nghìn dòng line protocol mỗi request (ví dụ **5.000 dòng** làm mốc thử nghiệm), sau đó đo:

- Số bytes của request, không chỉ số dòng.
- Thời gian phản hồi p50/p95.
- CPU, RAM, WAL/flush hoặc object-store latency.
- Tỷ lệ 4xx/5xx, timeout, retry và backlog.
- Ảnh hưởng lên luồng ghi realtime.

Một batch 5.000 dòng có thể nhỏ với field values ngắn nhưng rất lớn nếu có nhiều tag/field string. Giới hạn của reverse proxy, load balancer và server cũng có thể thấp hơn giới hạn ứng dụng. Chia lô theo **cả số dòng và số bytes**.

### 4.3. Concurrency có giới hạn

Không mở hàng trăm request song song ngay từ đầu. Tăng concurrency dần (ví dụ 1 → 2 → 4 worker), đo throughput và độ trễ rồi chọn điểm ổn định. Giữ lại dung lượng cho realtime ingest và query dashboard.

Khi nhiều worker ghi cùng một thiết bị/time range, có thể tăng xung đột điểm trùng và khiến việc đối soát khó hơn. Tốt hơn là phân partition sao cho một chunk có quyền sở hữu rõ ràng theo nguồn hoặc time range.

## 5. Ghi lịch sử bằng line protocol và API theo phiên bản

Các ví dụ dưới đây sử dụng cùng dữ liệu lịch sử: cảm biến `s01` đo 28.4°C tại `2026-12-01T10:00:00Z`. Giá trị epoch seconds là `1796119200`. Phần này chỉ nhắc precision cần thiết cho request; xem bài timestamp/precision khi cần phân tích sâu đơn vị thời gian.

### 5.1. InfluxDB 1.x OSS — v1 write endpoint

```bash
# InfluxDB 1.x OSS; database sensors và RP raw đã tồn tại.
curl -i -X POST \
  "http://localhost:8086/write?db=sensors&rp=raw&precision=s" \
  -H "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200'
```

Endpoint `/write` nhận database/RP và line protocol. Nếu server bật authentication, thêm credential phù hợp với cấu hình. Không bỏ timestamp khi import lịch sử, nếu không server sẽ gán thời gian nhận.

### 5.2. InfluxDB 2.x OSS — v2 write endpoint

```bash
# InfluxDB 2.x OSS; bucket sensors_raw và token write đã được tạo.
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors_raw&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200'
```

Đường v2-native định tuyến trực tiếp theo organization/bucket. Nếu dùng client v1-compatible thì cần DBRP mapping; đó là một đường định tuyến khác. Không để backfill worker dùng token admin nếu chỉ cần quyền ghi vào bucket.

### 5.3. InfluxDB 3 Core — native v3 write endpoint

```bash
# InfluxDB 3 Core; database sensors_raw và token phù hợp đã tồn tại.
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors_raw&precision=second" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  -H "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200'
```

Native v3 dùng tên precision dài như `second`. Nếu dùng endpoint compatibility v1/v2 của Core, hãy tuân theo precision của endpoint tương thích đó. Không thay URL v2 thành v3 rồi giữ nguyên mọi tham số một cách máy móc.

### 5.4. Gửi file line protocol theo chunk

Ví dụ file `chunk-0001.lp` chứa các dòng cùng precision:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
sensor_temperature,site=hcm,device_id=s02 value_c=29.1 1796119200
sensor_temperature,site=hcm,device_id=s01 value_c=28.5 1796119210
```

Với InfluxDB 2.x:

```bash
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors_raw&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: text/plain" \
  --data-binary @chunk-0001.lp
```

Dùng `--data-binary` để gửi nguyên nội dung file, tránh biến đổi newline/encoding ngoài ý muốn. Trong production, worker đọc manifest để xác định file/chunk và chỉ đánh dấu hoàn tất sau khi kiểm tra phản hồi cùng readback/đối soát.

## 6. Điều phối backfill: checkpoint, retry và tiếp tục sau lỗi

### 6.1. Trạng thái một chunk

Một chunk nên đi qua trạng thái có thể quan sát:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Validating
    Validating --> Ready: schema/time/count hợp lệ
    Validating --> Rejected: dữ liệu lỗi
    Ready --> Writing
    Writing --> Submitted: HTTP thành công
    Writing --> RetryWait: lỗi tạm thời
    Writing --> Failed: lỗi dữ liệu/quyền
    RetryWait --> Writing: retry có giới hạn
    Submitted --> Verifying
    Verifying --> Verified: đối soát đạt
    Verifying --> RetryWait: thiếu dữ liệu / chưa xác định
    Verified --> [*]
    Rejected --> [*]
    Failed --> [*]
```

**Checkpoint phải được ghi bền vững** ở hệ điều phối, không chỉ trong RAM của worker. Nếu worker bị kill sau khi server nhận request nhưng trước khi manifest ghi `Verified`, chunk có thể được gửi lại. Vì vậy thiết kế phải chấp nhận tình huống **at-least-once delivery** và có quy tắc xử lý duplicate.

### 6.2. Retry theo loại lỗi

| Tình huống | Xử lý | Có nên retry nguyên batch? |
|---|---|---|
| Timeout/network reset | Chờ backoff, kiểm tra trạng thái đích nếu cần rồi gửi lại theo quy tắc idempotency | Có thể, nếu batch có định danh điểm ổn định và đã tính đến duplicate. |
| HTTP 429 / rate limit | Tôn trọng `Retry-After` nếu có, giảm concurrency | Có, sau thời gian chờ. |
| HTTP 500/502/503/504 | Backoff có jitter, giới hạn số lần và cảnh báo khi hết retry | Thường có, sau khi xem khả năng server đã nhận request. |
| HTTP 413 / payload quá lớn | Chia batch thành chunk nhỏ hơn | Không gửi lại y nguyên kích thước cũ. |
| HTTP 400 / line protocol hoặc schema lỗi | Lưu error body, xác định dòng/field sai, sửa nguồn | Không retry nguyên batch không thay đổi. |
| HTTP 401/403 | Sửa token, quyền hoặc authentication | Không retry liên tục. |
| HTTP 404 | Kiểm tra endpoint, database/bucket hoặc đường dẫn API | Không retry mù. |

Backoff ví dụ: 1s → 2s → 4s → 8s, thêm **jitter** ngẫu nhiên và giới hạn tối đa. Con số chỉ là cấu hình khởi đầu; chọn theo timeout, rate limit và SLO thực tế. Không tạo vòng lặp retry vô hạn khiến một batch lỗi chiếm worker mãi mãi.

### 6.3. Phân biệt “request thành công” và “chunk đã được xác minh”

HTTP 204 ở API ghi thường cho biết server đã chấp nhận request theo hợp đồng endpoint. Nó không tự chứng minh:

- Điểm nằm trong đúng database/bucket/RP.
- Timestamp đã được diễn giải đúng.
- Mọi dòng trong batch đều được chấp nhận theo semantics partial-write của phiên bản/endpoint.
- Rollup hoặc dashboard đã cập nhật.
- Dữ liệu sẽ còn truy vấn được sau retention.

Do đó manifest nên có các trường riêng:

- `submitted_at` và `http_status`.
- `response_error` hoặc số dòng lỗi nếu API trả chi tiết.
- `verified_at`, số điểm đọc lại và sai khác so với nguồn.
- `attempts`, `next_retry_at` và `last_error`.

Không đánh dấu chunk `verified` chỉ vì curl trả HTTP 204.

## 7. Duplicate points và khả năng phát lại an toàn

Retry/backfill có thể gửi lại điểm đã được lưu. InfluxDB xác định một point theo **measurement/table + tag set + timestamp**; các dòng có cùng định danh không tạo ra nhiều bản ghi độc lập như một hàng OLTP.

### 7.1. Quy tắc khác nhau giữa TSM và InfluxDB 3 Core

| Họ sản phẩm | Khi ghi lại cùng point identity |
|---|---|
| InfluxDB 1.x/2.x OSS (TSM) | Field sets được hợp nhất; nếu cùng field key xuất hiện ở điểm mới, giá trị mới ghi đè giá trị cũ. |
| InfluxDB 3 Core | Không bảo đảm “last write wins” khi cùng field bị ghi giá trị xung đột; kết quả có thể phụ thuộc flush/compaction. |

Vì vậy:

- **Retry cùng payload, cùng timestamp, cùng tags:** thường là tình huống dễ kiểm soát hơn, nhưng vẫn cần manifest và kiểm tra.
- **Replay hai event khác nhau nhưng cùng timestamp/tag set:** chúng có thể hợp nhất thành một point; không dùng TSDB làm bộ khử trùng lặp sự kiện chính xác.
- **Correction có giá trị mới:** không giả định gửi lại cùng point sẽ cập nhật đúng trên mọi phiên bản, nhất là Core.

### 7.2. Cách thiết kế replay

1. Giữ event ID/sequence ở nguồn hoặc trong durable queue để dedup trước khi ghi.
2. Dùng timestamp sự kiện ổn định; retry không tạo timestamp mới chỉ vì thời gian gửi thay đổi.
3. Lưu manifest/checkpoint theo chunk, và có khả năng kiểm tra lại chunk sau timeout không rõ kết quả.
4. Nếu cần lưu từng revision, thiết kế bảng/measurement correction riêng hoặc lưu revision ở nguồn có kiểm soát; không cố ghi đè point xung đột.
5. Tránh thêm event ID duy nhất vào tag một cách mặc định trên TSM vì có thể làm tăng series cardinality mạnh; chọn vị trí lưu ID theo yêu cầu truy vấn và quy mô.

**At-least-once** là mô hình thực tế thường gặp: pipeline có thể gửi lại. Muốn số liệu chính xác, dedup/aggregate phải có quy tắc ở tầng ứng dụng hoặc hệ streaming, không dựa vào HTTP retry đơn thuần.

## 8. Xử lý điểm đến muộn và tính lại rollup

Một điểm có event time thuộc cửa sổ cũ vẫn có thể được ghi vào raw storage sau khi cửa sổ đó đã được tổng hợp. Query trực tiếp trên raw data sẽ thấy điểm khi nó đã được lưu; nhưng **rollup đã vật hóa** trước đó không tự động được tính lại chỉ vì raw point xuất hiện.

Ví dụ cửa sổ `10:00–10:05 UTC`:

- Lúc 10:05, hệ thống đã nhận 29/30 mẫu, trung bình tạm thời là 28.6°C.
- Lúc 10:12, mẫu thứ 30 đến muộn, nhiệt độ 29.4°C.
- Trung bình đúng của 30 mẫu là khác với rollup đã ghi lúc 10:05.

Cần quyết định rõ kết quả đã công bố là **provisional** (có thể thay đổi) hay **final** (đã chốt theo allowed lateness). Nếu late point tới sau thời hạn, tạo correction/recompute thay vì âm thầm bỏ qua.

### 8.1. InfluxDB 1.x — backfill rollup bằng InfluxQL

Trong InfluxDB 1.x, có thể dùng `SELECT ... INTO` để tính lại một phạm vi lịch sử từ raw measurement sang measurement đích. Ví dụ giả định database `telemetry` có RP `raw` và `rollup`:

```sql
-- InfluxDB 1.x OSS; chỉ chạy sau khi xác nhận RP đích và phạm vi cần tính lại.
SELECT MEAN("value_c") AS "mean_value_c"
INTO "telemetry"."rollup"."sensor_temperature_5m"
FROM "raw"."sensor_temperature"
WHERE time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T11:00:00Z'
GROUP BY time(5m), "site", "device_id"
```

Câu lệnh phải được thử trên một khoảng nhỏ và xác minh kết quả. Nếu đích đã có rollup cũ, cần xác định quy tắc thay thế/ghi trùng trước khi chạy; không mặc định `SELECT INTO` tự xóa các giá trị cũ không còn đúng. Continuous Query có thể dùng `RESAMPLE EVERY ... FOR ...` để tính lại các cửa sổ gần đây, nhưng `FOR` chỉ bao phủ khoảng được cấu hình, không thay thế backfill toàn bộ lịch sử.

### 8.2. InfluxDB 2.x OSS — backfill bằng Flux

Flux query có thể đọc một khoảng raw lịch sử, tổng hợp rồi ghi sang bucket rollup:

```flux
// InfluxDB 2.x OSS; chạy thủ công cho một khoảng backfill đã xác định.
from(bucket: "sensors_raw")
  |> range(
    start: 2026-12-01T10:00:00Z,
    stop: 2026-12-01T11:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_temperature" and
    r._field == "value_c"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false
  )
  |> to(bucket: "sensors_5m")
```

Điều kiện: token có quyền đọc `sensors_raw` và ghi `sensors_5m`; bucket đích có retention phù hợp. Hãy thử một cửa sổ, kiểm tra timestamp của rollup và field names. Nếu ghi lại cùng cửa sổ, áp dụng chính sách correction đã định trước.

Flux task `offset` có thể trì hoãn lần chạy định kỳ để chờ dữ liệu tới trong khoảng trễ dự kiến. Nhưng `offset` **không tự chạy lại mọi cửa sổ lịch sử tùy ý**. Một đợt backfill cũ vẫn cần chạy query có `range(start, stop)` tường minh.

### 8.3. InfluxDB 3 Core — SQL để đọc, pipeline ghi để vật hóa kết quả

InfluxDB 3 Core dùng SQL để phân tích. Ví dụ đọc và tính trung bình 5 phút:

```sql
-- SQL trên InfluxDB 3 Core; query một phạm vi lịch sử cụ thể.
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(value_c) AS mean_value_c,
  COUNT(value_c) AS sample_count
FROM sensor_temperature
WHERE time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T11:00:00Z'
GROUP BY 1, 2, 3
ORDER BY window_start, site, device_id
```

Kết quả query có thể được export qua client/CSV hoặc xử lý trong worker, chuyển từng hàng thành line protocol cho bucket/database rollup rồi ghi qua API v3. Ví dụ dòng đầu ra minh họa:

```text
sensor_temperature_5m,site=hcm,device_id=s01 mean_value_c=28.7,sample_count=30i 1796119200000000000
```

**Không nhầm query SQL với một thao tác ghi rollup:** ví dụ SQL trên là truy vấn đọc/tổng hợp. Hãy dùng worker hoặc cơ chế processing được hỗ trợ trong phiên bản Core để serialize kết quả và ghi bằng write API. InfluxDB 3 Core **không hỗ trợ Flux**, do đó không dùng pipeline Flux của 2.x để backfill Core.

## 9. Retention và phạm vi backfill

Retention là ranh giới quan trọng của ingestion lịch sử. Một pipeline có thể gửi thành công nhưng điểm không còn truy vấn được do thời điểm sự kiện đã quá tuổi lưu giữ.

### 9.1. Tính replay horizon

Giả sử:
- Sensor có thể offline tối đa 48 giờ.
- Worker có thể mất thêm 6 giờ để replay backlog.
- Đội vận hành cần 24 giờ dự phòng cho sự cố xử lý.

Replay horizon cần ít nhất `48h + 6h + 24h = 78h`, chưa tính yêu cầu lưu lịch sử dài hơn của dashboard. Raw retention phải đáp ứng horizon và nhu cầu nghiệp vụ, không chỉ dựa trên tần suất ingest bình thường.

### 9.2. Đừng coi ghi lại là gia hạn retention

Một điểm có timestamp 20 ngày trước được gửi lại hôm nay vẫn là điểm có **event time 20 ngày trước**. Nếu đích chỉ giữ 7 ngày, việc gửi lại không làm nó trở thành dữ liệu vừa đo. Hãy chọn bucket/RP/database có retention phù hợp, hoặc dùng đường archive riêng.

Với InfluxDB 3 Core, retention được đánh giá theo timestamp khi query; dữ liệu quá tuổi có thể bị loại khỏi kết quả trước khi dọn vật lý. Với 1.x/2.x, retention policy/bucket cũng quản lý tuổi điểm theo thời gian của dữ liệu và cơ chế shard/engine. Luôn kiểm tra trên đúng phiên bản đích bằng một điểm thử trong môi trường staging.

## 10. Ví dụ vận hành: cảm biến offline 3 giờ

Một nhà máy có 300 cảm biến, mỗi thiết bị đo mỗi 10 giây. Gateway offline 3 giờ rồi gửi bù dữ liệu. Đích là InfluxDB 2.x OSS:

- Raw bucket: `sensors_raw`, retention 30 ngày.
- Rollup bucket: `sensors_5m`, retention 365 ngày.
- Timestamps trong file nguồn là event time UTC.
- Mỗi điểm chứa `site`, `device_id`, `value_c`.

### 10.1. Tính khối lượng và chia chunk

```text
1 sensor: 3 × 60 × 60 / 10 = 1.080 samples
300 sensors: 1.080 × 300 = 324.000 points
Nếu mỗi batch 5.000 dòng: khoảng 65 batches
```

Đây là ước lượng ban đầu. Trước khi chạy toàn bộ, thử 1–2 chunk nhỏ và đo bytes, thời gian ghi, tỷ lệ lỗi, CPU/storage và ảnh hưởng realtime.

### 10.2. Chuẩn bị batch và manifest

Ví dụ file `sensor-20261201-1000-1015.lp` chứa một khoảng 15 phút:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
sensor_temperature,site=hcm,device_id=s01 value_c=28.5 1796119210
sensor_temperature,site=hcm,device_id=s02 value_c=29.1 1796119200
```

Manifest ghi `chunk_id`, `start`, `stop`, số dòng, checksum và trạng thái. Chunk tiếp theo bắt đầu đúng `stop` của chunk trước, tránh khoảng trùng hoặc bỏ hở.

### 10.3. Ghi chunk

```bash
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors_raw&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: text/plain" \
  --data-binary @sensor-20261201-1000-1015.lp
```

Chỉ tăng worker concurrency sau khi batch nhỏ đã được xác minh. Nếu timeout không rõ server đã nhận hay chưa, chunk giữ trạng thái `submitted_unknown` và thực hiện kiểm tra/retry theo chính sách duplicate, không đánh dấu verified ngay.

### 10.4. Đối soát raw data

Kiểm tra khoảng thời gian vừa nạp bằng Flux:

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2026-12-01T10:00:00Z,
    stop: 2026-12-01T10:15:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_temperature" and
    r._field == "value_c"
  )
  |> group(columns: ["site", "device_id"])
  |> count()
```

So sánh số điểm theo từng thiết bị với số dòng nguồn hợp lệ. Không chỉ so tổng toàn nhà máy: thiếu 100 điểm ở một sensor có thể bị che bởi duplicate 100 điểm ở sensor khác.

### 10.5. Tính lại rollup và kiểm tra dashboard

Sau khi raw chunk đã verified, chạy Flux backfill ở mục 8.2 cho phạm vi tương ứng. Sau đó đọc bucket `sensors_5m`, kiểm tra mỗi cửa sổ 5 phút có sample count kỳ vọng. Dashboard phải hiển thị cả dữ liệu lịch sử và thời điểm cập nhật gần nhất của rollup.

Nếu đợt backfill chạy đồng thời với Flux task realtime, cần phân vùng phạm vi hoặc khóa điều phối để hai tiến trình không ghi cạnh tranh cùng cửa sổ. Nếu vẫn chạy song song, xác định trước cách xử lý duplicate/correction.

## 11. Đối soát: làm sao biết đã nạp đủ?

Đối soát phải so sánh **nguồn với đích** theo cùng một phạm vi, cùng điều kiện lọc và cùng cách đếm.

| Kiểm tra | Phương pháp | Dấu hiệu cần điều tra |
|---|---|---|
| Tổng số dòng nguồn hợp lệ | Đếm sau validate/transform | Khác số batch đã submit. |
| Số điểm đích | Query theo time range và tags | Thiếu hoặc nhiều hơn nguồn. |
| Min/max timestamp | So khoảng thời gian nguồn và đích | Sai precision, timezone hoặc chunk boundary. |
| Count theo thiết bị | Group theo `device_id` | Một thiết bị mất dữ liệu bị che bởi tổng chung. |
| Min/max/mean | So số liệu thống kê theo chunk | Field type/unit sai hoặc transform lỗi. |
| Missing intervals | So sequence hoặc khoảng lấy mẫu kỳ vọng | Backfill thiếu một đoạn. |
| Duplicate events | Dedup theo event ID/sequence ở nguồn | Retry hoặc replay nhiều lần. |
| Late-point ratio | Phân bố thời gian nhận trừ event time | Queue backlog hoặc mạng chậm. |

Không phải mọi hệ thống đều có thể dùng COUNT trong InfluxDB để chứng minh event uniqueness: nếu nhiều sự kiện có cùng point identity, chúng có thể hợp nhất. Muốn đối soát số **sự kiện** phải dùng event ID hoặc nguồn lưu sự kiện gốc.

### 11.1. Quy tắc hoàn tất một chunk

Đánh dấu `verified` khi:

- Write request đã được xử lý theo đúng API/endpoint.
- Không còn lỗi dòng chưa giải quyết.
- Query đọc lại đúng khoảng thời gian và đích lưu.
- Count/statistics theo partition nằm trong ngưỡng đối soát.
- Manifest lưu response, checksum, số dòng nguồn và số điểm kiểm chứng.

Nếu API chỉ trả một lỗi tổng quát hoặc partial-write, cần phân tích lỗi và đọc lại dữ liệu trước khi retry. Không giả định toàn bộ batch thất bại hoặc toàn bộ batch thành công chỉ dựa vào status code.

## 12. Giám sát ingestion và điều phối với realtime

Một đợt backfill thành công không chỉ được đánh giá bằng tốc độ. Các chỉ số vận hành cần theo dõi:

| Metric/Signal | Ý nghĩa | Cách dùng |
|---|---|---|
| `backfill_points_submitted` | Tổng điểm đã gửi | Tiến độ ingestion. |
| `backfill_points_verified` | Tổng điểm đã đối soát | Tiến độ hoàn tất thực tế. |
| `backfill_chunk_retry_total` | Số lần retry | Phát hiện nguồn/đích không ổn định. |
| `backfill_oldest_pending_age_seconds` | Tuổi chunk còn chờ | Cảnh báo backlog kéo dài. |
| `ingest_write_latency_ms` | Độ trễ API ghi | Điều chỉnh batch/concurrency. |
| `late_points_total` | Số điểm đến ngoài SLA | Đánh giá chất lượng đường thu thập. |
| `rollup_recompute_total` | Số cửa sổ đã tính lại | Theo dõi correction. |
| `realtime_write_error_rate` | Lỗi ghi của luồng realtime | Bảo đảm backfill không làm ảnh hưởng collector đang chạy. |

Có thể đặt ngưỡng vận hành như “backfill không được làm realtime write latency p95 vượt 2 lần baseline” hoặc “dừng tăng concurrency khi 5xx vượt 1%”. Các con số là ví dụ; phải lấy baseline thật trước khi chốt SLO.

### 12.1. Lịch chạy an toàn

- Chạy backfill ngoài giờ cao điểm nếu tài nguyên dùng chung.
- Giới hạn worker/concurrency và batch bytes.
- Ưu tiên realtime write nếu dashboard/alert cần freshness.
- Dừng tăng tải khi disk/object-store latency hoặc query latency tăng bất thường.
- Ghi nhận điểm tiếp tục (checkpoint) và cho phép resume mà không chạy lại toàn bộ nguồn.
- Sau khi hoàn tất, chạy đối soát và recompute rollup trước khi công bố báo cáo cuối.

## 13. Playbook xử lý một điểm đến muộn

Giả sử sự kiện có event time 10:02:30 nhưng đến hệ thống lúc 10:17:00:

1. **Xác minh nguồn:** event ID, device ID, timestamp và payload có hợp lệ không; kiểm tra event time có nằm trong khoảng hợp lý.
2. **Kiểm tra ingestion:** queue/buffer có backlog hay retry không; điểm đã được gửi trước đó chưa.
3. **Kiểm tra retention:** raw bucket/RP có còn giữ timestamp 10:02:30 không.
4. **Ghi raw:** dùng event timestamp gốc và batch phù hợp; lưu receive/arrival metadata nếu cần phân tích độ trễ.
5. **Đối soát:** query đúng cửa sổ 10:02:30 và xác nhận point identity/value.
6. **Tìm rollup bị ảnh hưởng:** xác định các cửa sổ tổng hợp chứa event time đó, ví dụ 10:00–10:05.
7. **Recompute/correction:** chạy lại phạm vi nhỏ nhất có thể; ghi rõ phiên bản hoặc thời điểm cập nhật kết quả.
8. **Theo dõi alert/dashboard:** tránh phát lại một cảnh báo đã gửi chỉ vì replay dữ liệu lịch sử; phân biệt alert lịch sử với tình trạng hiện tại.
9. **Cập nhật manifest:** đánh dấu chunk/late-event đã được xác minh, lưu lý do và số liệu sửa đổi.

## 14. Bài tập thực hành có lời giải

### Bài tập 1 — Tính kích thước backfill

500 thiết bị gửi một điểm mỗi 15 giây, cần nạp bù 2 giờ.

**Lời giải:**

```text
2 × 60 × 60 / 15 = 480 points/device
480 × 500 = 240.000 points
```

Nếu batch 4.000 dòng, cần khoảng 60 batch. Đây chỉ là ước lượng; cần tính lại theo số dòng hợp lệ sau transform và số bytes thực tế.

### Bài tập 2 — Chọn hành vi retry

Worker gửi chunk và nhận timeout. Server có thể đã nhận request nhưng worker chưa nhận response.

**Câu hỏi:** có thể ghi manifest là failed rồi gửi lại ngay không?

**Lời giải:** không nên đánh dấu failed chắc chắn. Ghi trạng thái **submitted unknown**, kiểm tra đích theo phạm vi timestamp/partition nếu có thể, sau đó retry theo chính sách idempotency. Nếu retry, cần hiểu quy tắc duplicate của phiên bản: TSM 1.x/2.x hợp nhất field sets và field cùng tên dùng giá trị ghi sau; Core không bảo đảm last-write-wins khi field xung đột.

### Bài tập 3 — Điểm cũ hơn retention

Một bucket giữ 7 ngày, nhưng worker muốn nạp dữ liệu event time 20 ngày trước.

**Lời giải:** không coi việc gửi hôm nay là làm mới tuổi điểm. Chọn bucket/database có retention đủ dài hoặc archive path phù hợp; kiểm tra dữ liệu đọc lại theo timestamp trên đúng phiên bản. Nếu dữ liệu đã bị loại theo retention, tăng retention hiện tại không tự khôi phục dữ liệu đã mất.

### Bài tập 4 — Late point làm thay đổi rollup

Cửa sổ 5 phút có 29/30 mẫu khi task đã ghi AVG. Mẫu thứ 30 đến muộn.

**Lời giải:** raw query có thể phản ánh đủ 30 điểm sau khi late point được lưu, nhưng rollup đã vật hóa vẫn giữ giá trị cũ nếu không chạy lại. Dùng backfill query cho cửa sổ đó: InfluxQL `SELECT INTO` trên 1.x, Flux `range()` + `aggregateWindow()` + `to()` trên 2.x, hoặc SQL query + worker ghi kết quả bằng line protocol trên Core.

### Bài tập 5 — Vì sao tổng count đúng nhưng một thiết bị bị thiếu?

Nguồn có 100.000 điểm, đích cũng query ra 100.000 điểm, nhưng sensor s01 thiếu 100 điểm và sensor s02 dư 100 điểm do duplicate/replay.

**Lời giải:** tổng toàn hệ thống che khuất sai lệch theo partition. Đối soát theo `site/device_id`, khoảng thời gian và event ID/sequence. COUNT điểm InfluxDB không chứng minh số event gốc nếu các event có thể trùng point identity.

### Bài tập 6 — Chọn công cụ cho backfill theo phiên bản

| Phiên bản | Đường ghi lịch sử | Cách tính lại rollup |
|---|---|---|
| InfluxDB 1.x OSS | `/write?db=...&rp=...` với line protocol | InfluxQL `SELECT INTO`, CQ `RESAMPLE` cho cửa sổ gần đây |
| InfluxDB 2.x OSS | `/api/v2/write?org=...&bucket=...` | Flux query/task, `aggregateWindow()` và `to()` |
| InfluxDB 3 Core | `/api/v3/write_lp?db=...` | SQL đọc/tổng hợp; worker/processing pipeline serialize và ghi rollup bằng API v3 |

## 15. Checklist trước khi kết thúc backfill

- [ ] Nguồn dữ liệu, phạm vi `[start, stop)` và event-time semantics đã rõ.
- [ ] Schema, field types, units và timestamp precision đã được kiểm tra.
- [ ] Retention của đích đủ cho toàn bộ khoảng lịch sử.
- [ ] File/chunk có checksum, số dòng và manifest.
- [ ] Batch giới hạn theo cả số dòng và bytes; concurrency không gây nghẽn realtime.
- [ ] Retry có backoff/jitter, giới hạn lần thử và phân loại lỗi.
- [ ] Checkpoint bền vững; trạng thái timeout không bị coi là thất bại chắc chắn.
- [ ] Duplicate/replay có quy tắc theo đúng engine InfluxDB.
- [ ] Mỗi chunk được query/readback và đối soát theo partition.
- [ ] Late points làm thay đổi rollup được tính lại hoặc ghi correction.
- [ ] Dashboard/alert phân biệt dữ liệu lịch sử với trạng thái hiện tại.
- [ ] Manifest, số liệu cuối và lỗi chưa giải quyết được lưu lại.

## 16. Kết luận

Nạp dữ liệu lịch sử là một **quy trình có điều phối**, không chỉ là gửi một file lớn đến write API. Một backfill tốt có phạm vi rõ, giữ event timestamp, chia batch/chunk phù hợp, checkpoint bền vững, retry có giới hạn, kiểm soát duplicate và đối soát theo nguồn. Điểm đến muộn cần được ghi vào raw data theo thời điểm sự kiện; nếu chúng thuộc cửa sổ đã tổng hợp, pipeline phải có quy tắc recompute hoặc correction.

Cách thực hiện thay đổi theo engine: InfluxDB 1.x dùng database/RP và InfluxQL; 2.x dùng org/bucket, write API v2 và Flux; 3 Core dùng database, native v3 write và SQL cho truy vấn. **Không áp dụng một chính sách retry, duplicate hay rollup cho mọi phiên bản.** Hãy thử trên đúng endpoint/engine, kiểm chứng dữ liệu thực lưu và chỉ đánh dấu hoàn tất khi manifest cùng readback đều đạt.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 1.x — *Write data / HTTP API*: https://docs.influxdata.com/influxdb/v1/api/write/
2. InfluxDB 1.x — *Continuous Queries*, `RESAMPLE EVERY/FOR`: https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/
3. InfluxDB 1.x — *SELECT INTO*: https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-into-clause
4. InfluxDB 2.x — *Write data / HTTP API*, batching and precision: https://docs.influxdata.com/influxdb/v2/api/write-data/
5. InfluxDB 2.x — *Flux aggregateWindow*: https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/
6. InfluxDB 2.x — *Flux to() function*: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/to/
7. InfluxDB 2.x — *Task options*, including `offset`: https://docs.influxdata.com/influxdb/v2/process-data/task-options/
8. InfluxDB 2.x — *Handle duplicate points*: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/
9. InfluxDB 3 Core — *Write line protocol with HTTP API*: https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/
10. InfluxDB 3 Core — *Line protocol reference and duplicate points*: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
11. InfluxDB 3 Core — *SQL time and date functions*, `date_bin`: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/
12. InfluxDB 3 Core — *Data retention*: https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/
