# Quan sát lỗi, chống vòng lặp ghi và xử lý lại an toàn

> **Chương:** Processing Engine (3.x). **Phạm vi:** theo dõi tình trạng trigger và plugin, nhận biết lỗi từ log và metric, ngăn write trigger tự kích hoạt vòng lặp, thiết kế idempotency cho lần chạy lặp, và khôi phục an toàn sau lỗi một phần, retry hoặc restart. Ví dụ dùng database **telemetry**, bảng nguồn **env_sensor**, bảng dẫn xuất **env_sensor_alert** và tag **site**/**device_id**.

Một Processing Engine trigger có thể chạy lại cùng một batch. Plugin có thể đã ghi một phần kết quả hoặc gọi dịch vụ ngoài rồi mới phát sinh lỗi; trigger có thể retry, chạy lại sau restart hoặc nhận cùng sự kiện trong một cluster. Nếu logic không được thiết kế cho việc chạy lặp, hệ thống có thể ghi trùng cảnh báo, gửi webhook nhiều lần, tự kích hoạt vô hạn hoặc để trạng thái raw và derived không nhất quán.

Muốn vận hành an toàn, cần xử lý ba lớp cùng lúc: **quan sát được trạng thái**, **kiểm soát đường đi của dữ liệu**, và **làm cho lần chạy lặp tạo ra kết quả có thể dự đoán**. Log cho biết plugin đã báo điều gì; trigger state và metric cho biết công việc có đang chạy hay bị tắc; idempotency và replay policy bảo đảm sửa lỗi mà không nhân đôi tác dụng phụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc log của Processing Engine theo trigger, database và mức độ lỗi.
2. Phân biệt log do plugin chủ động ghi với traceback do runtime ghi.
3. Kiểm tra trigger đang bật, bị disable, chạy đồng bộ hay bất đồng bộ.
4. Theo dõi pending, retrying, running và watermark của WAL/scheduler trên các bản hỗ trợ.
5. Nhận diện vòng lặp khi plugin ghi vào chính table mà trigger đang theo dõi.
6. Thiết kế luồng trigger theo hướng một chiều, có ranh giới giữa raw, derived, audit và outbox.
7. Tạo event key ổn định và thiết kế output có thể chạy lặp.
8. Hiểu rủi ro partial side effect khi plugin ghi dữ liệu và gọi HTTP trong cùng một lần chạy.
9. Chọn log, retry hoặc disable theo loại lỗi và mức độ ảnh hưởng.
10. Phân biệt retry, replay, backfill và request retry của client.
11. Kiểm thử plugin bằng input có kiểm soát trước khi bật trigger production.
12. Khôi phục WAL/scheduled trigger sau restart trong Enterprise cluster và nhận biết giới hạn WAL retention.
13. Xác minh kết quả sau replay bằng count, event key, output table và log.

## 2. Vòng đời một lần chạy và điểm có thể phát sinh lỗi

Processing Engine gọi plugin theo trigger. Với write trigger, dữ liệu được gom từ WAL thành batch; scheduled trigger nhận thời điểm chạy; request trigger nhận HTTP request. Plugin có thể query, ghi point, cập nhật cache, ghi log hoặc gọi dịch vụ ngoài.

Một lần chạy có thể đi qua các bước:

```mermaid
flowchart TD
    A["Trigger được kích hoạt"] --> B["Runtime gọi entry point"]
    B --> C["Plugin đọc batch / args / request"]
    C --> D["Query hoặc kiểm tra dữ liệu"]
    D --> E["Tạo kết quả dẫn xuất"]
    E --> F["Ghi InfluxDB / gọi dịch vụ ngoài"]
    F --> G["Hoàn tất"]
    F --> H["Lỗi sau một phần side effect"]
    H --> I["log / retry / disable"]
    I --> J["Chạy lại hoặc chờ vận hành xử lý"]
    J --> B
```

Lỗi không chỉ xảy ra ở đầu hàm. Ví dụ plugin đã gửi cảnh báo tới webhook nhưng lần ghi kết quả vào InfluxDB thất bại. Runtime nhìn thấy lần chạy lỗi và có thể retry toàn bộ plugin. Lần chạy lại sẽ gửi webhook lần nữa nếu không có idempotency key.

Một lỗi khác là plugin ghi vào table nguồn. Batch ghi mới tạo WAL event tiếp theo, trigger lại chạy và plugin tiếp tục ghi. Nếu không có điều kiện dừng, số lần kích hoạt tăng theo chuỗi.

Vì vậy, không thể chỉ kiểm tra “plugin có chạy được không”. Cần kiểm tra cả trạng thái sau lỗi và tác dụng phụ đã xảy ra trước khi lỗi.

## 3. Ba chính sách xử lý lỗi của trigger

InfluxDB 3 hỗ trợ ba giá trị error_behavior:

| Giá trị | Hành vi | Khi phù hợp |
|---|---|---|
| **log** | Ghi lỗi và giữ trigger hoạt động | Lỗi không làm hỏng dữ liệu, cần tiếp tục xử lý batch sau |
| **retry** | Thử lại lần chạy lỗi theo chính sách retry | Lỗi tạm thời, thao tác đã có idempotency |
| **disable** | Tự động disable trigger khi lỗi | Pipeline quan trọng cần dừng để tránh tạo thêm side effect sai |

### 3.1 log: tiếp tục sau khi ghi nhận lỗi

log là mặc định. Runtime ghi lỗi ra output của server và bảng system.processing_engine_logs; trigger tiếp tục nhận các lần kích hoạt tiếp theo.

Chế độ này hữu ích khi một batch riêng lẻ có dữ liệu không hợp lệ nhưng không nên làm dừng cả pipeline. Tuy nhiên, nếu lỗi xuất phát từ schema sai, quyền ghi bị thiếu hoặc plugin có bug lặp lại, trigger vẫn tiếp tục thất bại ở các batch sau. Cần có alert dựa trên số lỗi và xu hướng, không chỉ dựa vào việc trigger còn enabled.

### 3.2 retry: xử lý lỗi tạm thời

API reference hiện hành mô tả retry theo **exponential backoff**, tối đa 5 lần, sau đó ghi nhận thất bại. Các lỗi được phân loại là vĩnh viễn không được retry. Enterprise có tùy chọn **--trigger-retry-max-attempts** với mặc định 5.

Một số trang hướng dẫn cũ mô tả retry “ngay sau lỗi”. Khi triển khai, ưu tiên API reference và release notes của đúng bản InfluxDB đang chạy; không xây SLA dựa trên giả định thời gian retry cố định.

Riêng InfluxDB 3 Core 3.11, hành vi retry của async trigger được đổi từ retry vô hạn sang tối đa 5 lần trước khi bỏ invocation. Khi nâng cấp từ bản cũ, kiểm tra release notes và thiết kế replay/backfill cho những invocation có thể đã hết lượt retry.

Retry phù hợp với lỗi tạm thời như một dịch vụ đích không sẵn sàng trong thời gian ngắn. Nó không tự làm một plugin có side effect trở nên an toàn. Nếu webhook đã nhận request nhưng phản hồi bị mất, retry vẫn có thể gửi request thứ hai.

### 3.3 disable: dừng trigger sau lỗi

disable làm trigger tự tắt khi một lần chạy thất bại. Runtime ghi dấu việc disable vào log; quản trị viên cần sửa nguyên nhân rồi enable lại trigger.

Dùng chế độ này khi tiếp tục chạy có thể làm hỏng dữ liệu, gửi cảnh báo sai hoặc lặp side effect. Sau khi sửa plugin, đừng bật lại ngay nếu chưa biết batch nào đã xử lý một phần và cần replay ra sao.

Từ InfluxDB 3 Core 3.11, trạng thái disabled do lỗi được giữ qua restart. Trên bản cũ hơn, hành vi persistence có thể khác; kiểm tra release notes của phiên bản trước khi dùng disable làm cơ chế bảo vệ duy nhất.

### 3.4 Chọn chính sách theo loại lỗi

| Lỗi | Chính sách gợi ý | Lý do |
|---|---|---|
| Một row thiếu field tùy chọn | log sau khi plugin bỏ qua row có kiểm soát | Không cần retry cả batch |
| Dịch vụ webhook timeout | retry nếu receiver hỗ trợ idempotency key | Lỗi có thể tạm thời |
| Token hết hạn hoặc thiếu quyền | disable hoặc log kèm alert vận hành | Retry không sửa được credential |
| Table output chưa được tạo trong explicit schema | disable trong production cho tới khi sửa schema | Lỗi cấu hình lặp lại |
| Plugin ghi sai table hoặc tạo vòng lặp | disable ngay để chặn phát sinh thêm | Cần sửa luồng trigger trước khi chạy tiếp |
| Lỗi dữ liệu có thể cô lập theo từng row | Bắt lỗi ở cấp row, log row key và tiếp tục batch | Tránh làm mất toàn bộ batch vì một row |

Không bắt mọi exception rồi chỉ log và return. Nếu lỗi làm kết quả chưa hoàn chỉnh, cần để exception truyền tới runtime để chính sách retry/disable có hiệu lực. Chỉ bắt lỗi mà plugin thực sự biết cách xử lý, chẳng hạn một row không hợp lệ có thể đưa vào bảng rejection.

## 4. Quan sát log của Processing Engine

### 4.1 Log nằm ở đâu?

system.processing_engine_logs lưu thông điệp từ plugin và trigger. Tài liệu Core mô tả log ở hai vị trí:

- Database gắn với trigger: dùng để debug một trigger cụ thể.
- Database _internal: tập hợp log từ các trigger trên nhiều database.

Các cột thường dùng:

| Cột | Ý nghĩa |
|---|---|
| event_time | Thời điểm log được ghi |
| trigger_name | Trigger tạo log |
| log_level | INFO, WARN hoặc ERROR |
| log_text | Nội dung thông điệp |

### 4.2 Truy vấn log của một trigger

Ví dụ trigger tên sensor_alert trong database telemetry:

```sql
SELECT
  event_time,
  trigger_name,
  log_level,
  log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'sensor_alert'
ORDER BY event_time DESC
LIMIT 100;
```

Lọc riêng lỗi:

```sql
SELECT
  event_time,
  log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'sensor_alert'
  AND log_level = 'ERROR'
ORDER BY event_time DESC
LIMIT 100;
```

Nếu cần xem tất cả trigger, truy vấn bảng trong _internal:

```sql
SELECT
  event_time,
  trigger_name,
  log_level,
  log_text
FROM system.processing_engine_logs
ORDER BY event_time DESC
LIMIT 200;
```

Log table có thể cập nhật trễ so với thời điểm plugin chạy. Trên Enterprise process node, tài liệu ghi nhận một số row log có thể xuất hiện trễ tới khoảng 50 giây. Đừng kết luận trigger không log chỉ vì query ngay sau invocation chưa thấy row.

### 4.3 Log của plugin và traceback của runtime khác nhau

Plugin chủ động ghi thông điệp bằng:

```python
influxdb3_local.info("Batch accepted", batch_id)
influxdb3_local.warn("Temperature above threshold", device_id)
influxdb3_local.error("Output validation failed", event_key)
```

Các lời gọi này giúp thêm ngữ cảnh nghiệp vụ: batch nào, device nào, event key nào, bước nào. Tránh ghi toàn bộ payload hoặc token vào log.

Traceback Python đầy đủ có thể chỉ xuất hiện trong log server của process node, không nằm trong system.processing_engine_logs. Khi plugin lỗi mà bảng log không có traceback, tìm dòng trigger execution failed trong stdout/server log của node đã thực thi trigger. Trên Enterprise, cột node_id có thể giúp xác định node thực thi; kiểm tra schema thực tế trước khi dùng cột này trong query.

### 4.4 Log cần đủ thông tin để replay

Một log hữu ích nên trả lời:

- Trigger nào và database nào?
- Batch hoặc event nào đang được xử lý?
- Source table và time range nào?
- Bao nhiêu row đã đọc, bỏ qua, ghi thành công hoặc thất bại?
- Lỗi xuất hiện ở bước query, transform, write hay external call?
- Có side effect nào đã hoàn tất trước khi lỗi không?
- Event key hoặc run ID nào dùng để đối chiếu?

Ví dụ thông điệp có cấu trúc:

```python
influxdb3_local.info(
    "processing_complete",
    "run_id", run_id,
    "source_table", "env_sensor",
    "rows_seen", rows_seen,
    "rows_written", rows_written,
    "rows_skipped", rows_skipped,
)
```

Không ghi một thông điệp chung như “done” cho mọi lần chạy. Khi xảy ra lỗi một phần, thông điệp có run ID và số lượng giúp khoanh đúng phạm vi cần xử lý lại.

## 5. Kiểm tra trạng thái trigger và tình trạng hàng đợi

### 5.1 Liệt kê trigger

Trên Enterprise cluster, có thể xem bảng system.processing_engine_triggers từ query node:

```bash
influxdb3 show system \
  --host http://query-node:8181 \
  --token "$ADMIN_TOKEN" \
  --database telemetry \
  table processing_engine_triggers
```

Bảng này giúp kiểm tra trigger, trạng thái disabled và cấu hình được lưu. Trong một số phiên bản, bảng không chứa mọi thuộc tính tạo trigger; ví dụ trạng thái run_async cần đối chiếu cấu hình triển khai ban đầu.

### 5.2 Disable và enable có chủ đích

Khi phát hiện vòng lặp hoặc lỗi gây dữ liệu sai, dừng trigger trước khi điều tra sâu:

```bash
influxdb3 disable trigger \
  --database telemetry \
  --token "$ADMIN_TOKEN" \
  sensor_alert
```

Sau khi sửa code, schema hoặc quyền:

```bash
influxdb3 enable trigger \
  --database telemetry \
  --token "$ADMIN_TOKEN" \
  sensor_alert
```

Có thể quản lý trigger qua HTTP API tương ứng. Trên Enterprise cluster, thay đổi trigger có thể mất vài giây để process node áp dụng. Nếu process node đang offline, trạng thái disable/delete vẫn được giữ khi node khởi động lại theo tài liệu hiện hành.

### 5.3 Theo dõi metric của Processing Engine

Các bản mới công bố nhóm metric cho:

- Số invocation đang pending, running, retrying hoặc chuẩn bị auto-disable.
- Watermark của WAL mà mỗi process node đã xử lý tới đâu.
- Watermark của lịch scheduler.
- Số checkpoint trạng thái restart đã lưu.

Tên metric có tiền tố influxdb3_processing_engine_scheduler_, influxdb3_processing_engine_wal_ và influxdb3_processing_engine_timer_. Suffix cụ thể phụ thuộc bản phát hành; xem endpoint /metrics của chính server thay vì tự đoán tên metric.

Một metric quan trọng được tài liệu dùng để phát hiện WAL trigger bị ngừng sau outage dài là influxdb3_processing_engine_wal_processed_watermark. Nếu giá trị này không tăng trong khi ingest vẫn ghi dữ liệu, kiểm tra process node, WAL availability và trigger ownership.

### 5.4 Phân biệt lỗi plugin với lỗi hạ tầng

| Dấu hiệu | Khả năng | Nơi kiểm tra |
|---|---|---|
| ERROR lặp lại với cùng một row key | Dữ liệu hoặc logic plugin | system.processing_engine_logs, traceback |
| Pending tăng, running ít thay đổi | Trigger chậm hoặc queue bị nghẽn | /metrics, process node log |
| Retry tăng liên tục | Dịch vụ phụ thuộc lỗi hoặc write thất bại | Log plugin, network, ingest/query node |
| WAL watermark không tiến | Process node không theo kịp WAL hoặc mất WAL file | /metrics, object storage, ingest node |
| Trigger disabled | error_behavior=disable đã kích hoạt | system.processing_engine_triggers, server log |
| Log table trống nhưng có traceback | Traceback chỉ ở process node log hoặc log chưa được persist | stdout/server log |
| write() không báo lỗi trong plugin nhưng output thiếu | Queued write thất bại sau khi plugin return | Server log của node thực thi, log table nếu được persist |

## 6. Chống vòng lặp ghi

### 6.1 Vòng lặp xảy ra như thế nào?

Một write trigger theo dõi table env_sensor. Khi plugin nhận batch, nó ghi kết quả vào chính env_sensor. Lần ghi mới lại tạo WAL event của env_sensor, kích hoạt trigger lần nữa. Nếu plugin tiếp tục ghi, vòng lặp không tự dừng.

```mermaid
flowchart TD
    A["Write vào env_sensor"] --> B["Trigger table:env_sensor"]
    B --> C["Plugin xử lý"]
    C --> D["Plugin ghi lại env_sensor"]
    D --> A
```

Vòng lặp cũng có thể đi qua nhiều trigger:

```mermaid
flowchart LR
    A["env_sensor"] --> B["Trigger A"]
    B --> C["sensor_enriched"]
    C --> D["Trigger B"]
    D --> E["env_sensor"]
```

Một vòng lặp gián tiếp khó nhận ra hơn vì mỗi plugin riêng lẻ có vẻ hợp lệ. Cần kiểm tra cả đồ thị quan hệ giữa trigger source và output table.

### 6.2 Tách source table và output table

Thiết kế đơn giản nhất là:

- env_sensor: dữ liệu raw do Telegraf ghi.
- env_sensor_alert: sự kiện cảnh báo do plugin tạo.
- env_sensor_5m: dữ liệu tổng hợp.
- processing_audit: trạng thái hoặc kết quả vận hành nếu cần lưu.

Tạo trigger cụ thể trên nguồn:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --token "$ADMIN_TOKEN" \
  sensor_alert
```

Plugin chỉ ghi vào env_sensor_alert. Do trigger chỉ lắng nghe env_sensor, output không tự kích hoạt lại trigger này.

### 6.3 Cẩn trọng với all_tables

all_tables nhận write event từ mọi table trong database. Nếu dùng trigger này, plugin phải lọc rõ danh sách table được phép xử lý và bỏ qua table đầu ra, bảng audit, bảng rejection và bảng trạng thái.

Ví dụ:

```python
SOURCE_TABLES = {"env_sensor", "host_metrics"}

def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        table_name = table_batch["table_name"]

        if table_name not in SOURCE_TABLES:
            continue

        # Chỉ xử lý table nguồn đã cho phép.
```

Danh sách allowlist an toàn hơn việc chỉ loại một table đầu ra đã biết, vì khi thêm plugin hoặc table mới, plugin không vô tình xử lý dữ liệu không thuộc phạm vi.

### 6.4 Mô hình trigger một chiều

Với pipeline nhiều bước, thiết kế luồng theo hướng không có chu trình:

```mermaid
flowchart LR
    A["raw sensor"] --> B["normalize trigger"]
    B --> C["sensor_normalized"]
    C --> D["alert / rollup trigger"]
    D --> E["sensor_alert"]
    D --> F["sensor_5m"]
    E --> G["notification worker"]
```

Không tạo trigger ngược từ sensor_alert hoặc sensor_5m về raw sensor. Nếu cần sửa dữ liệu raw dựa trên output, hãy dùng một quy trình hiệu chỉnh riêng có phạm vi và điều kiện dừng rõ ràng, không nối trực tiếp thành chu trình.

### 6.5 Dấu hiệu nhận biết loop

- Số lần trigger invocation tăng nhanh hơn số batch nguồn.
- Log cùng trigger lặp lại với output table của chính nó.
- Một table dẫn xuất liên tục có WAL write mới dù không có Telegraf input mới.
- Số point hoặc dung lượng tăng bất thường.
- CPU, write throughput và queue pending tăng cùng lúc.

Khi nghi ngờ loop, disable trigger liên quan trước. Sau đó kiểm tra table source/output và trigger graph; không chờ plugin tự hết vòng lặp.

## 7. Idempotency: làm cho lần chạy lặp an toàn

### 7.1 Idempotency là gì?

Một thao tác idempotent có thể thực hiện nhiều lần với cùng một input mà trạng thái cuối vẫn như sau một lần thực hiện. Với plugin, mục tiêu là một batch được retry hoặc replay không tạo thêm cảnh báo, bản ghi dẫn xuất hay tác dụng phụ không mong muốn.

Không giả định Processing Engine bảo đảm exactly-once cho mọi trigger. WAL/scheduled invocation có thể chạy lại sau restart; retry có thể gọi lại toàn bộ hàm sau lỗi; async và nhiều process node có thể tạo concurrency nếu cấu hình cho phép.

### 7.2 Tạo event key ổn định

Ưu tiên một event_id duy nhất do nguồn cung cấp. Nếu nguồn không có event ID, có thể tạo khóa từ danh tính ổn định của point:

```text
database
+ source_table
+ canonical tag set
+ event timestamp in nanoseconds
+ source event type (if relevant)
```

Chuẩn hóa thứ tự tag trước khi tạo khóa. Không dùng timestamp hiện tại, số ngẫu nhiên hoặc Python hash() làm khóa idempotency vì các giá trị này không ổn định qua lần chạy hoặc process khác nhau.

Ví dụ tạo SHA-256 từ chuỗi canonical:

```python
import hashlib

def make_event_key(source_table, event_time_ns, site, device_id):
    canonical = "|".join([
        source_table,
        str(event_time_ns),
        str(site or ""),
        str(device_id or ""),
    ])
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```

Nếu hai sự kiện hợp lệ có cùng timestamp và tag, cần thêm event_id từ nguồn hoặc một thuộc tính phân biệt ổn định. Không tự giả định timestamp + tag luôn là khóa duy nhất cho mọi nghiệp vụ.

### 7.3 Ghi point dẫn xuất với danh tính ổn định

Với dữ liệu dẫn xuất, dùng cùng table, tag set, timestamp và field values cho cùng event ở mọi lần chạy. Không dùng now() làm timestamp output nếu muốn lần retry hội tụ về cùng một point.

Ví dụ:

```python
def write_alert(influxdb3_local, row, event_key):
    line = LineBuilder("env_sensor_alert")
    line.tag("site", str(row["site"]))
    line.tag("device_id", str(row["device_id"]))
    line.time_ns(int(row["time"]))
    line.float64_field("temperature_c", float(row["temperature_c"]))
    line.string_field("event_key", event_key)

    # Đồng bộ để plugin nhận lỗi write ngay trong lần gọi.
    influxdb3_local.write_sync(line, no_sync=True)
```

Việc dùng cùng point identity và cùng field values giúp lần chạy lặp tạo cùng kết quả logic. Tuy nhiên, InfluxDB không phải cơ sở dữ liệu có unique constraint để khóa một event key giữa các invocation đồng thời. Không dựa vào việc ghi đè xung đột field để phân xử hai worker cùng sửa một point.

### 7.4 Idempotency cho dịch vụ ngoài

Nếu plugin gửi webhook, email, tạo ticket hoặc gọi API thanh toán, hãy gửi cùng event key trong header idempotency mà dịch vụ đích hỗ trợ:

```http
Idempotency-Key: <stable-event-key>
```

Dịch vụ nhận phải lưu key và từ chối hoặc trả lại kết quả cũ khi nhận cùng key lần nữa. Chỉ thêm event key vào payload mà receiver không kiểm tra thì chưa tạo được idempotency.

### 7.5 Không dùng cache làm ledger bền vững

influxdb3_local.cache phù hợp cho trạng thái tạm giữa các lần chạy trong cùng runtime, nhưng cache bị mất khi server restart. Không dùng cache làm bằng chứng duy nhất rằng một event đã được gửi hoặc xử lý.

Nếu cần ledger bền vững:

- Lưu event key, trạng thái và thời điểm xử lý vào hệ thống có durability.
- Nếu cần uniqueness/atomic claim giữa worker đồng thời, dùng kho dữ liệu có unique constraint hoặc transaction phù hợp.
- Dùng InfluxDB cho lịch sử sự kiện và telemetry; không giả định một query-then-write trong InfluxDB là thao tác compare-and-set nguyên tử.

## 8. Partial side effect và thứ tự thao tác

### 8.1 Vì sao retry có thể nhân đôi?

Giả sử plugin thực hiện:

1. Gửi webhook thành công.
2. Ghi alert vào InfluxDB.
3. Write thất bại do lỗi kết nối.
4. Hàm phát sinh exception.

Runtime thấy invocation lỗi. Khi retry, bước 1 có thể chạy lại và gửi webhook lần thứ hai. Ngược lại, nếu ghi database thành công rồi webhook thất bại, lần chạy lại có thể ghi lại point và gửi webhook.

Không có transaction nguyên tử chung bao trùm InfluxDB và HTTP service. Vì vậy, thứ tự gọi hàm không tự giải quyết được partial failure.

### 8.2 Phân biệt queued write và synchronous write

influxdb3_local.write() và write_to_db() xếp hàng các row cho tới khi plugin return. Nếu queued write thất bại sau đó, plugin không thể bắt lỗi đó trong cùng hàm; server log có thể ghi lỗi và các row được xếp hàng bị loại bỏ.

write_sync() và write_sync_to_db() thực hiện ghi đồng bộ và phát sinh lỗi trong plugin khi write thất bại. Với logic cần kiểm tra kết quả ghi trước khi đi tiếp, dùng synchronous write và bắt lỗi phù hợp.

Synchronous write không tạo transaction xuyên hệ thống. Nó chỉ giúp plugin nhận lỗi write ngay tại bước đó; nếu một webhook đã thành công trước đó, plugin vẫn phải dùng idempotency để xử lý lần retry.

### 8.3 Outbox pattern cho thông báo quan trọng

Khi thông báo cần được gửi tin cậy, tách việc tạo sự kiện khỏi việc gửi:

1. Plugin xử lý raw batch và ghi một event vào bảng outbox với event key ổn định.
2. Worker thông báo đọc outbox theo trạng thái/chính sách retry.
3. Worker gọi dịch vụ ngoài với idempotency key.
4. Worker ghi kết quả gửi hoặc trạng thái delivery vào ledger bền vững.
5. Nếu worker restart, nó tiếp tục các event chưa hoàn tất; receiver loại request trùng bằng idempotency key.

Một bảng outbox trong InfluxDB hữu ích để lưu lịch sử sự kiện và trạng thái quan sát, nhưng không tự cung cấp atomic claim/unique constraint. Nếu cần đảm bảo không có hai worker claim cùng một event, dùng queue hoặc transactional store có cơ chế claim phù hợp.

## 9. Đồng bộ, bất đồng bộ và concurrency

### 9.1 Synchronous trigger

Mặc định, invocation của cùng trigger chạy tuần tự: lần tiếp theo đợi lần trước hoàn tất. Cách này đơn giản hóa thứ tự và trạng thái dùng chung, nhưng một invocation chậm có thể làm queue tăng.

### 9.2 Asynchronous trigger

Khi bật run_async, nhiều invocation có thể chạy đồng thời theo concurrency limit của server. Trong Core, tài liệu API hiện hành nêu mặc định concurrency limit là 8; cấu hình và mặc định có thể thay đổi theo release.

Async phù hợp khi mỗi invocation độc lập và có partition key rõ. Tránh bật async nếu mọi invocation cùng cập nhật một aggregate, cache key hoặc trạng thái global mà không có cơ chế đồng bộ.

### 9.3 Race condition thường gặp

- Hai invocation cùng đọc “chưa xử lý event” rồi cùng gửi webhook.
- Hai batch cùng cập nhật một rollup window nhưng một batch chứa dữ liệu cũ hơn.
- Một invocation ghi trạng thái complete trong khi invocation kia vẫn đang retry.
- Hai process node chạy cùng schedule/WAL trigger do node ownership cấu hình quá rộng.

Giải pháp là partition theo tag/time window, tránh shared mutable state, dùng idempotency key và chỉ tăng concurrency sau khi đã kiểm tra logic chạy đồng thời.

## 10. Retry, replay và backfill không giống nhau

| Khái niệm | Ý nghĩa | Phạm vi |
|---|---|---|
| Retry | Runtime gọi lại invocation vừa lỗi | Một lần chạy và input tương ứng |
| Replay | Chạy lại một sự kiện/batch đã xử lý hoặc bỏ lỡ | Event/batch được chọn |
| Backfill | Tính lại một khoảng lịch sử từ dữ liệu nguồn | Time range hoặc partition |
| Request retry | Client gửi lại HTTP request khi không nhận response thành công | Request trigger và idempotency key |

Retry là hành vi tự động theo error_behavior. Replay/backfill là quy trình vận hành có kiểm soát; không có một lệnh chung tự động tái chạy mọi WAL event cũ trong mọi edition.

### 10.1 Chọn phạm vi replay

Trước khi replay, xác định:

- Trigger và plugin version.
- Database và source table.
- Event key hoặc run ID.
- Time range nửa mở [start, end).
- Tag dimensions/partition.
- Output đã được ghi một phần hay chưa.
- External side effect đã xảy ra hay chưa.

Không replay toàn bộ database chỉ vì một batch nhỏ bị lỗi. Bắt đầu từ batch hoặc time window bị ảnh hưởng, sau đó kiểm tra count và output.

### 10.2 Replay write trigger

Write trigger chạy theo WAL event, không tự động chạy lại chỉ vì bạn query raw table cũ. Nếu cần xử lý lại dữ liệu lịch sử, tạo một scheduled/request backfill path nhận start/end rõ ràng, query raw table và gọi cùng hàm transform với event key ổn định.

Không re-ingest raw points vào source table chỉ để ép trigger chạy lại nếu plugin chưa idempotent; hành động đó có thể tạo thêm WAL events và lặp side effect.

### 10.3 Replay scheduled trigger

Với scheduled job, dùng time window rõ ràng thay vì chỉ dùng now() - interval nếu muốn replay chính xác. Gắn run_id, window_start và window_end vào log; cùng một window được chạy lại phải tạo cùng output identity.

### 10.4 Replay HTTP request trigger

HTTP request không được tự replay sau restart. Nếu client nhận 503, timeout hoặc connection drop, client có thể gửi lại request; vì vậy payload cần có request ID/idempotency key ổn định. Nếu request queue đầy, endpoint trả 503; giảm tốc độ gửi và theo dõi pending invocation thay vì retry dồn dập.

## 11. Restart và WAL replay trong Enterprise cluster

### 11.1 Trạng thái restart được lưu

Trong Enterprise process node, scheduler lưu restart state vào object storage theo cluster ID và node ID. Theo tài liệu hiện hành, state được snapshot theo chu kỳ mặc định khoảng một giây và khi shutdown.

Sau restart:

- WAL trigger tiếp tục đọc từ vị trí đã lưu nếu WAL file cần thiết vẫn còn.
- Scheduled trigger chạy lại các tick đã đến hạn trong thời gian node offline.
- Request trigger không replay request cũ; client cần retry.
- Pending retries được giữ lại.

Do WAL/scheduled run có thể lặp lại sau restart, plugin cần an toàn khi chạy nhiều lần.

### 11.2 WAL retention có thể làm mất khả năng bắt kịp

Nếu process node offline quá lâu hoặc queue WAL xử lý chậm, ingest node có thể xóa WAL file trước khi process node đọc đến. Trigger có thể báo WAL object is no longer available. Một outage dài hơn thời gian giữ WAL có thể làm WAL trigger không xử lý được các write bị bỏ lỡ sau restart.

Theo dõi watermark influxdb3_processing_engine_wal_processed_watermark trên /metrics. Nếu ingest vẫn hoạt động nhưng watermark không tăng, điều tra WAL availability và process node; tài liệu hiện hành nêu restart process node lần nữa là workaround cho known issue này.

### 11.3 Process node mới không đọc lịch sử trước đó

Khi thêm process node mới trong Enterprise, node bắt đầu đọc WAL từ vị trí hiện tại; nó không tự chạy các WAL event đã xảy ra trước khi node được thêm. Nếu cần xử lý đủ lịch sử, lập kế hoạch backfill riêng trước khi coi migration đã hoàn tất.

### 11.4 Queue và giới hạn

Enterprise process node giới hạn tối đa 60 pending runs cho mỗi trigger. Khi request trigger queue đầy, endpoint /api/v3/engine/<path> trả 503 với thông báo queue full. --trigger-retry-max-attempts có mặc định 5 lần thử cho trigger dùng retry.

Không tăng retry hoặc concurrency để che backlog. Trước hết giảm khối lượng mỗi invocation, tăng năng lực xử lý phù hợp và xác minh plugin không bị loop.

## 12. Quy trình xử lý sự cố an toàn

Khi trigger bắt đầu lỗi hoặc tạo output bất thường, làm theo thứ tự:

1. **Khoanh vùng:** xác định database, trigger, process node, plugin path và thời điểm lỗi.
2. **Chặn phát sinh thêm:** disable trigger nếu có loop, output sai hoặc side effect nguy hiểm.
3. **Thu thập bằng chứng:** truy vấn log, trigger state, server log, metrics và sample raw/output.
4. **Xác định điểm lỗi:** query, transform, write, external request hay runtime/cluster.
5. **Xác định partial side effect:** kiểm tra webhook/ticket/outbox/output table trước khi retry.
6. **Sửa nguyên nhân:** code, schema, token, dependency, node routing hoặc network.
7. **Test cô lập:** chạy plugin test với input đại diện trong database test hoặc môi trường an toàn.
8. **Chọn replay scope:** batch/event/window nhỏ nhất có thể xác định.
9. **Replay idempotent:** dùng event key và output identity ổn định.
10. **Enable lại:** chỉ sau khi kiểm tra plugin và trigger config.
11. **Theo dõi sau khôi phục:** log, retry queue, watermark, output count và downstream.
12. **Ghi nhận hậu kiểm:** nguyên nhân gốc, phạm vi dữ liệu, side effect đã sửa và run ID.

### 12.1 Không xóa trigger ngay khi có lỗi

Disable thường giữ lại cấu hình để điều tra và enable lại sau khi sửa. Delete trigger có thể làm mất cấu hình gắn với plugin và gây khó khăn cho việc so sánh trước/sau. Chỉ xóa khi chủ đích thay trigger hoặc cần chuyển node ownership theo quy trình của Enterprise.

### 12.2 Không xóa restart state để “làm sạch queue”

Restart state của Enterprise lưu vị trí WAL, pending retries và scheduler state. Xóa object restart state có thể làm mất queue/retry và vị trí đọc WAL. Nếu state bị corrupt, làm theo hướng dẫn recovery của đúng phiên bản; backup object trước khi loại bỏ và hiểu rõ dữ liệu nào sẽ phải backfill.

## 13. Kiểm thử trước khi bật trigger production

### 13.1 Kiểm thử WAL plugin

Processing Engine API có endpoint POST /api/v3/plugin_test/wal. Request nhận:

- database: database test.
- filename: đường dẫn plugin.
- input_lp: Line Protocol dùng làm input.
- input_arguments: arguments mô phỏng nếu cần.
- cache_name: cache test tùy chọn.

Ví dụ request rút gọn:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/plugin_test/wal" \
  --header "Authorization: Bearer $ADMIN_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "database": "telemetry_test",
    "filename": "sensor_alert.py",
    "input_arguments": {"threshold_c": "35"},
    "input_lp": "env_sensor,site=hcm,device_id=s-01 temperature_c=38.2 1796647200000000000"
  }'
```

Test trong database riêng nếu plugin query/write hoặc gọi hệ thống ngoài; plugin test không thay thế việc kiểm thử các tác dụng phụ bên ngoài.

### 13.2 Kiểm thử lịch

POST /api/v3/plugin_test/schedule cho phép truyền database, filename, arguments và schedule. Dùng một khoảng dữ liệu test có kết quả kỳ vọng rõ ràng, rồi so sánh output.

### 13.3 Test case bắt buộc

- Input bình thường tạo đúng một output.
- Input lặp hai lần không nhân đôi logical result.
- Một row thiếu field không làm hỏng cả batch nếu chính sách cho phép bỏ qua.
- Write thất bại được phát hiện và log đủ context.
- Webhook timeout rồi retry không tạo hai thông báo.
- Plugin output không kích hoạt lại source trigger.
- Hai invocation chạy đồng thời không ghi state sai.
- Restart giữa lúc xử lý không làm mất hoặc nhân đôi side effect ngoài ý muốn.
- Batch lớn không làm pending queue tăng liên tục.

### 13.4 Bật trigger sau khi test

Có thể tạo trigger ở trạng thái disabled bằng --disabled, sau đó enable khi đã kiểm tra plugin và cấu hình. Trong production, tách bước upload plugin, test, create disabled trigger, verify và enable để tránh một plugin mới chạy ngay khi chưa quan sát.

## 14. Ví dụ tổng hợp: alert pipeline có idempotency

**Bối cảnh:** Telegraf ghi env_sensor; trigger sensor_alert xử lý batch; output vào env_sensor_alert; hệ thống thông báo đọc event và gửi webhook.

### 14.1 Luồng dữ liệu

```mermaid
flowchart LR
    A["Telegraf"] --> B["env_sensor"]
    B --> C["table:env_sensor trigger"]
    C --> D["Validate + event key"]
    D --> E["env_sensor_alert / outbox"]
    E --> F["Notification worker"]
    F --> G["Webhook receiver"]
    G --> H["Idempotency store"]
    F --> I["Delivery status"]
```

Trigger chỉ theo dõi env_sensor; bảng env_sensor_alert không nằm trong nguồn trigger. Plugin tạo event key ổn định từ event ID hoặc timestamp/tag identity.

### 14.2 Plugin minh họa

Ví dụ dưới đây ghi event dẫn xuất với timestamp nguồn. Trong production, cần bổ sung schema, logging theo run ID và receiver idempotent cho bước gửi webhook.

```python
import hashlib

def event_key(row):
    source_event_id = row.get("event_id")
    if source_event_id:
        raw = "env_sensor|" + str(source_event_id)
    else:
        raw = "|".join([
            "env_sensor",
            str(row.get("time")),
            str(row.get("site") or ""),
            str(row.get("device_id") or ""),
        ])

    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    threshold = float(args.get("threshold_c", "35"))

    for batch in table_batches:
        if batch["table_name"] != "env_sensor":
            continue

        for row in batch["rows"]:
            value = row.get("temperature_c")
            if value is None or float(value) < threshold:
                continue

            key = event_key(row)
            site = row.get("site")
            device_id = row.get("device_id")
            event_time = row.get("time")
            if site is None or device_id is None or event_time is None:
                influxdb3_local.warn(
                    "alert_row_missing_identity",
                    "event_key", key,
                )
                continue

            line = LineBuilder("env_sensor_alert")

            line.tag("site", str(site))
            line.tag("device_id", str(device_id))
            line.time_ns(int(event_time))
            line.float64_field("temperature_c", float(value))
            line.float64_field("threshold_c", threshold)
            line.string_field("event_key", key)

            try:
                influxdb3_local.write_sync(line, no_sync=True)
            except Exception as exc:
                influxdb3_local.error(
                    "alert_write_failed",
                    "event_key", key,
                    "error", str(exc),
                )
                raise

            influxdb3_local.info(
                "alert_event_written",
                "event_key", key,
                "device_id", device_id,
            )
```

Nếu cùng row được xử lý lại, plugin tạo cùng event key, timestamp và giá trị. Đây là tính chất cần thiết để output lặp hội tụ; nó không tạo unique constraint hoặc khóa concurrency trong InfluxDB. Nếu gửi webhook, dùng event key làm idempotency key ở receiver hoặc để notification worker đọc outbox và quản lý delivery state.

### 14.3 Cấu hình trigger

```bash
influxdb3 create trigger \
  --database telemetry \
  --path sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --trigger-arguments "threshold_c=35" \
  --error-behavior retry \
  --token "$ADMIN_TOKEN" \
  sensor_alert
```

Chọn retry chỉ khi write path và các side effect đều có thể chạy lặp. Nếu chưa có idempotency cho webhook hoặc ticket, dùng disable để dừng khi lỗi cho tới khi quy trình được làm an toàn.

## 15. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Trigger lỗi lặp lại nhưng vẫn enabled | error_behavior=log | Truy vấn ERROR log và đánh giá có nên disable |
| Trigger tự tắt | error_behavior=disable | Tìm trigger execution failed; disabling, sửa rồi enable |
| Webhook nhận trùng | Retry/restart sau khi HTTP call đã thành công | Dùng idempotency key và kiểm tra receiver ledger |
| Derived table tăng liên tục | Trigger đang nghe chính output table hoặc có chu trình giữa triggers | Disable trigger, kiểm tra source/output graph |
| Plugin log báo write thành công nhưng output thiếu | Queued write thất bại sau khi plugin return | Xem server log; cân nhắc write_sync() |
| Không có traceback trong log table | Traceback nằm trong process node log | Tìm trigger execution failed ở stdout/server log |
| system.processing_engine_logs xuất hiện trễ | Log persistence bất đồng bộ hoặc internode write chậm | Chờ, xem node log và node_id nếu có |
| Trigger không chạy sau khi thay process node | Trigger vẫn pin vào node ID cũ | Kiểm tra --node-spec; delete/recreate theo hướng dẫn |
| WAL trigger không bắt kịp sau outage | WAL file đã bị ingest node xóa | Kiểm tra WAL watermark và thông báo WAL object no longer available |
| Request trigger trả 503 | Queue request đầy hoặc server đang shutdown | Giảm tốc độ request, retry có idempotency key |
| Retry không giúp hết lỗi | Lỗi permanent như schema, permission hoặc code | Sửa nguyên nhân thay vì tăng số lần retry |
| Async gây kết quả sai thứ tự | Nhiều invocation cập nhật cùng state/window | Partition, serialize hoặc dùng storage có atomic coordination |
| Cache “quên” event sau restart | Cache chỉ nằm trong memory | Dùng durable ledger hoặc outbox |
| Replay làm dashboard tăng gấp đôi | Output timestamp hoặc event key thay đổi mỗi lần chạy | Dùng deterministic identity và kiểm tra output trước replay |

## 16. Bài tập tự kiểm tra

### Bài A — Phát hiện vòng lặp

Trigger table:env_sensor ghi kết quả trở lại env_sensor. Vì sao có thể lặp vô hạn?

**Đáp án:** Write output tạo WAL event mới trên table đang được trigger theo dõi, làm trigger gọi plugin lại. Tách output table hoặc lọc rõ source table.

### Bài B — Chọn error behavior

Một plugin gọi webhook, webhook có thể timeout nhưng receiver hỗ trợ idempotency key. Chính sách nào phù hợp hơn?

**Đáp án:** Có thể dùng retry, vì receiver loại request trùng bằng idempotency key. Vẫn cần log event key và kiểm tra trạng thái delivery.

### Bài C — Partial write

Plugin dùng write() rồi return; queued write thất bại sau khi hàm kết thúc. Plugin có bắt được exception đó không?

**Đáp án:** Không. write() queue dữ liệu cho tới khi plugin return; lỗi queued write không được ném lại để plugin bắt. Dùng write_sync() khi cần xử lý lỗi write ngay trong hàm.

### Bài D — Disable trigger

Trigger tự disable sau lỗi. Bật lại ngay có an toàn không?

**Đáp án:** Không nhất thiết. Trước hết sửa nguyên nhân, kiểm tra side effect đã xảy ra và xác định batch cần replay; chỉ enable sau khi test đạt.

### Bài E — Restart Enterprise

Sau restart, WAL trigger có luôn replay mọi dữ liệu cũ không?

**Đáp án:** Không. Process node tiếp tục từ WAL position đã lưu nếu WAL file còn tồn tại. Nếu file đã bị xóa do outage dài, cần kiểm tra watermark và lập backfill riêng.

### Bài F — Exactly-once

Cùng một event key được ghi vào field trong InfluxDB có bảo đảm không có hai worker gửi webhook cùng lúc không?

**Đáp án:** Không. Field trong InfluxDB không tạo unique constraint hoặc atomic claim. Receiver hoặc ledger có uniqueness/transaction phải kiểm soát tác dụng phụ ngoài.

### Bài G — Replay

Một batch lỗi được ghi raw thành công nhưng trigger đã hết retry. Chỉ query raw table có làm write trigger chạy lại không?

**Đáp án:** Không. Query không tạo WAL write event mới. Dùng replay/backfill plugin có time range/event key cụ thể hoặc cơ chế re-ingest đã được thiết kế idempotent.

## 17. Checklist vận hành và khôi phục

- [ ] Mỗi trigger có tên, database, source table và output table được ghi nhận.
- [ ] Không có chu trình trong đồ thị source/output giữa các trigger.
- [ ] Trigger cụ thể dùng table:<SOURCE> khi có thể; all_tables có allowlist.
- [ ] Log có trigger name, run ID, event key, source range và số row.
- [ ] Đã biết nơi xem system.processing_engine_logs và server/process node log.
- [ ] Có alert khi ERROR tăng, trigger disabled hoặc pending/retrying backlog tăng.
- [ ] Theo dõi WAL watermark và scheduler watermark trên bản hỗ trợ.
- [ ] Đã chọn log, retry hoặc disable theo mức độ và loại lỗi.
- [ ] Retry chỉ bật khi side effect có thể chạy lặp an toàn.
- [ ] Event key ổn định từ source ID hoặc identity canonical.
- [ ] Output point dùng timestamp/tag/field deterministic.
- [ ] External receiver có idempotency key hoặc outbox/ledger phù hợp.
- [ ] Không dựa vào cache làm checkpoint bền vững.
- [ ] Dùng write_sync() khi cần bắt lỗi ghi trong plugin.
- [ ] Async chỉ bật khi logic an toàn với concurrency và thứ tự không quyết định kết quả.
- [ ] Đã kiểm thử plugin bằng input đại diện trong database an toàn.
- [ ] Replay có source range, event key, run ID và kiểm tra partial side effect.
- [ ] Enterprise process node có kế hoạch restart, WAL retention và watermark monitoring.
- [ ] Đã xác minh raw, derived, outbox và downstream sau khi khôi phục.

## 18. Kết luận

Quan sát lỗi không dừng ở việc đọc một dòng ERROR. Cần ghép log plugin, traceback của process node, trigger state, retry backlog và WAL/scheduler watermark để xác định plugin lỗi ở đâu và có đang bị tắc hay không. log, retry và disable là ba chính sách khác nhau; retry chỉ phù hợp khi lần chạy lặp không nhân đôi side effect.

Chống vòng lặp bằng cách tách source và output table, dùng trigger scope rõ ràng và giữ đồ thị xử lý một chiều. Làm replay an toàn bằng event key ổn định, timestamp/output deterministic, receiver idempotent và phạm vi backfill nhỏ. Đặc biệt, không giả định một write vào InfluxDB và một HTTP call tạo thành transaction chung, không dùng cache làm ledger bền vững và không coi WAL replay là bảo đảm dữ liệu cũ luôn còn sẵn sau outage dài. Khi plugin có thể chạy lại mà không tạo kết quả sai, hệ thống mới có thể retry, restart và phục hồi có kiểm soát.

### Tài liệu chính thức

- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
- [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/).
- [InfluxDB 3 Core — Query system data and trigger logs](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/).
- [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/).
- [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/).
- [InfluxDB 3 Enterprise — Create trigger and node ownership](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/create/trigger/).
- [InfluxDB 3 Enterprise — Processing engine reference](https://docs.influxdata.com/influxdb3/enterprise/reference/processing-engine/).
