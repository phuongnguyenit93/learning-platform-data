# Ghi đồng bộ, ghi bất đồng bộ và thời điểm xác nhận thành công

> **Chương:** Ghi dữ liệu  
> **Phạm vi:** Luồng ingest metrics, cảm biến và sự kiện vào InfluxDB; tập trung vào thời điểm ứng dụng được xác nhận, hàng đợi client, batching, HTTP acknowledgement, khả năng đọc lại, độ bền dữ liệu và xử lý lỗi.  
> **Phiên bản:** Đối chiếu InfluxDB 1.x OSS, InfluxDB 2.x OSS/Cloud (TSM), InfluxDB 3 Core và Telegraf. Hành vi của dịch vụ managed có thể khác bản OSS cùng thế hệ; cần kiểm tra đúng sản phẩm/endpoint.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **ghi đồng bộ ở client**, **ghi bất đồng bộ ở client**, **xử lý đồng bộ ở server** và **xử lý bất đồng bộ ở dịch vụ**.
2. Giải thích vì sao `write()` trả về, `flush()` hoàn tất, HTTP `204`, WAL được đồng bộ và query đọc thấy dữ liệu là **những mốc khác nhau**.
3. Đọc đúng ý nghĩa xác nhận thành công của InfluxDB 1.x, InfluxDB 2.x OSS, InfluxDB Cloud (TSM) và InfluxDB 3 Core.
4. Chọn giữa gửi từng point, batch, client queue và Telegraf buffer theo yêu cầu latency, throughput và khả năng chịu gián đoạn.
5. Thiết kế retry/backoff, kiểm soát batch lỗi một phần, bảo toàn thứ tự và hạn chế dữ liệu trùng khi client timeout.
6. Đặt ngưỡng vận hành cho queue, buffer, rejected writes, write latency, query visibility và dữ liệu mất khi đứt kết nối.

**Câu hỏi cần trả lời trước khi báo “đã ghi thành công”:** Ứng dụng mới đưa point vào bộ đệm, server đã nhận request, server đã ghi dữ liệu, dữ liệu đã bền vững sau sự cố, hay truy vấn đã nhìn thấy point? Từng trường hợp có mức bảo đảm khác nhau.

## 2. Vòng đời một lần ghi

Giả sử một gateway đo nhiệt độ và độ ẩm. Dữ liệu được tạo ở thiết bị, đi qua Telegraf hoặc SDK rồi tới InfluxDB:

~~~mermaid
sequenceDiagram
    participant S as Sensor / producer
    participant Q as Client queue / Telegraf
    participant H as HTTP client
    participant I as InfluxDB
    participant W as WAL / storage
    participant R as Query API
    S->>Q: Tạo metric, event time
    Q->>Q: Buffer / batch / retry policy
    Q->>H: Gửi line protocol
    H->>I: POST write request
    I->>I: Validate request và schema
    I->>W: Ingest / ghi WAL
    W-->>I: Persistence boundary theo engine
    I-->>H: HTTP response / ACK
    H-->>Q: Callback / kết quả request
    Q-->>S: Báo trạng thái theo hợp đồng ứng dụng
    R->>I: Query theo time range
    I-->>R: Kết quả có thể đọc
~~~

Luồng trên là mô hình khái niệm. Ở một số sản phẩm, persistence và khả năng query được phối hợp trong cùng bước; ở dịch vụ Cloud, server có thể xác nhận **đã xếp hàng** trước khi ghi hoàn tất.

| Mốc | Ý nghĩa | Có thể báo “đã lưu bền vững” chưa? |
|---|---|---|
| **M0 — Created** | Producer tạo sample/point trong bộ nhớ | Chưa |
| **M1 — Enqueued** | Point nằm trong queue của SDK/Telegraf | Chưa; queue có thể mất khi process/máy dừng |
| **M2 — Sent** | HTTP request đã gửi khỏi client | Chưa; chưa có response |
| **M3 — Accepted / ACK** | Server trả response thành công theo hợp đồng API | Phải xem chính xác API: có thể là “queued”, “written” hoặc “persisted” |
| **M4 — Durable boundary** | Dữ liệu đã qua mốc WAL/object store mà sản phẩm cam kết | Chỉ có ý nghĩa theo durability semantics của sản phẩm |
| **M5 — Query visible** | Đọc lại được bằng query API | Có thể xác nhận khả năng đọc, nhưng không chứng minh backup/replication |
| **M6 — Protected copy** | Dữ liệu đã có bản sao/backup theo chính sách | Không được suy ra từ HTTP `204` |

Một ứng dụng nên gọi tên trạng thái theo đúng mốc. Ví dụ `queued` khi point mới vào queue, `accepted` khi server ACK, `query_verified` sau read-back và `protected` chỉ khi đã qua quy trình backup/replication độc lập.

## 3. “Đồng bộ” và “bất đồng bộ” có hai lớp nghĩa

Từ *synchronous/asynchronous* thường bị dùng lẫn cho **client API** và **server write path**:

### 3.1. Đồng bộ/bất đồng bộ ở client

- **Client synchronous:** lời gọi ghi chờ HTTP response hoặc lỗi trước khi trả về cho code gọi. Dễ biết request cụ thể thành công/thất bại, nhưng producer bị chặn trong thời gian mạng và server xử lý.
- **Client asynchronous / batching:** lời gọi ghi có thể chỉ thêm point vào queue, rồi background worker gom batch và gửi sau. Producer không cần chờ từng HTTP request; cần callback/error channel hoặc cơ chế drain queue để biết batch đã được server xử lý.
- **Async I/O (`async/await`):** chương trình có thể `await` một HTTP request mà không chặn event loop. Điều này không tự biến server thành eventually consistent; khi `await` kết thúc, kết quả vẫn theo hợp đồng của endpoint.

### 3.2. Đồng bộ/bất đồng bộ ở server

- **Server synchronous:** xử lý ghi trong request và chỉ trả success sau khi đạt mốc được tài liệu hóa (ví dụ OSS v2 ghi xong batch).
- **Server asynchronous:** validate/xếp hàng trước, trả ACK, rồi hoàn tất ghi sau; dữ liệu có thể chưa đọc được ngay (ví dụ InfluxDB Cloud TSM).
- **Early ACK option:** một API có thể mặc định chờ durability, nhưng cho phép bật chế độ trả lời trước mốc persistence để giảm latency (ví dụ `no_sync=true` trên InfluxDB 3 Core).

| Kết hợp | Ví dụ | Điều ứng dụng phải làm |
|---|---|---|
| Client sync + server sync | Python v2 `SYNCHRONOUS` tới InfluxDB OSS v2 | Bắt lỗi ngay ở lời gọi; HTTP success xác nhận theo API OSS |
| Client sync + server async | Python v2 sync tới InfluxDB Cloud (TSM) | Lời gọi chờ ACK, nhưng ACK chỉ xác nhận request được queue |
| Client batching async + server sync | Python v2 default `WriteApi` tới OSS v2 | Theo dõi callback; `write()` chưa phải server ACK |
| Client batching async + server async | Telegraf/SDK batch tới dịch vụ Cloud async | Theo dõi cả queue client lẫn ACK/visibility của dịch vụ |
| Client sync + early ACK | HTTP v3 `no_sync=true` | Nhận response nhanh nhưng chưa đạt persistence boundary mặc định |

**Quy tắc:** Không suy từ chữ “async” trong tên SDK hoặc “204” trong HTTP rằng dữ liệu đã có cùng mức bền vững ở mọi engine.

## 4. Thời điểm ACK theo từng dòng InfluxDB

| Đích ghi | Hành vi request | Ý nghĩa success response | Khi nào cần chú ý? |
|---|---|---|---|
| **InfluxDB 1.x OSS** — `POST /write` | Ghi đồng bộ theo API v1 | HTTP `204` nghĩa là write thành công | Không có nghĩa đã có backup/DR; kiểm tra lỗi `400`, `401`, `404`, `413`, `500` |
| **InfluxDB 2.x OSS** — `POST /api/v2/write` | Xác thực và xử lý ghi đồng bộ | `204` xác nhận toàn bộ batch được ghi; khi batch không hợp lệ, API trả lỗi | Với OSS v2, không xử lý một phần batch: một dòng sai làm toàn batch bị từ chối |
| **InfluxDB Cloud (TSM)** — API v2 | Xác thực và queue request; xử lý ghi bất đồng bộ | `2xx`/`204` xác nhận request được validate và xếp hàng | Point có thể chưa đọc được ngay; dịch vụ đạt eventual consistency |
| **InfluxDB 3 Core native** — `POST /api/v3/write_lp` mặc định | Ghi đồng bộ; chờ WAL flush tới object store | `204` khi batch đã được ghi và có thể query; mặc định `no_sync=false` | Latency cao hơn early ACK; vẫn không phải backup hoặc HA guarantee |
| **InfluxDB 3 Core native** — `no_sync=true` | Validate, ghi vào WAL, trả lời trước khi WAL persistence hoàn tất | ACK sớm, giảm latency | Tăng nguy cơ mất dữ liệu khi crash trước khi WAL được persist; có thể che một số lỗi ghi |

### 4.1. InfluxDB 1.x OSS và InfluxDB 2.x OSS

Với v1, endpoint `POST /write?db=...` nhận line protocol và trả `204` khi ghi thành công. Precision mặc định của endpoint v1 là nanosecond nếu không chỉ định. Batch nhiều dòng trong một request giúp giảm overhead mạng.

Với v2 OSS, `POST /api/v2/write?org=...&bucket=...` cũng xử lý đồng bộ. `204` nghĩa là toàn bộ batch được ghi. Nếu payload sai cú pháp, kiểu field không khớp hoặc credential không hợp lệ, client nhận response lỗi và cần xử lý ngay.

**Không đồng nhất “đồng bộ” với “đã backup”.** ACK từ OSS xác nhận thao tác ghi theo API/engine; nó không tự chứng minh bản sao lưu ở nơi khác, replica đã đồng bộ, hay có thể phục hồi sau khi xóa volume.

### 4.2. InfluxDB Cloud (TSM) — ACK có thể đến trước query

Cloud TSM nhận, validate và xếp hàng request. Khi queue chấp nhận, API trả success; việc ghi và đồng bộ dữ liệu diễn ra bất đồng bộ. Vì vậy:

- Ứng dụng có thể nhận `204` nhưng một query ngay lập tức chưa thấy point.
- Nếu cần gửi request theo thứ tự, chờ success response trước khi gửi request kế tiếp.
- Nếu cần read-after-write, thực hiện retry query có giới hạn/backoff phù hợp; đừng ghi lại point chỉ vì query đầu tiên chưa nhìn thấy dữ liệu.

Đây là hành vi được mô tả cho **InfluxDB Cloud (TSM)**; không suy rộng sang mọi sản phẩm InfluxDB Cloud thế hệ 3.

### 4.3. InfluxDB 3 Core — `no_sync` là lựa chọn về độ bền

Native endpoint `POST /api/v3/write_lp` có hai chế độ:

| Tham số | Hành vi | Trade-off |
|---|---|---|
| `no_sync=false` (mặc định) | ACK sau khi WAL được flush xuống object store (chu kỳ mặc định khoảng 1 giây) | Latency cao hơn, giảm nguy cơ mất dữ liệu khi crash |
| `no_sync=true` | Validate, ghi vào WAL rồi ACK trước khi persistence hoàn tất | Latency thấp hơn, tăng nguy cơ mất dữ liệu nếu server crash trước khi WAL được persist |

Ví dụ request mặc định:

~~~bash
curl --include --request POST \
  'http://localhost:8181/api/v3/write_lp?db=sensor_lab&precision=second&no_sync=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600'
~~~

Ví dụ early ACK:

~~~bash
curl --include --request POST \
  'http://localhost:8181/api/v3/write_lp?db=sensor_lab&precision=second&no_sync=true' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600'
~~~

Không bật `no_sync=true` chỉ vì muốn “API nhanh hơn” nếu dữ liệu là bằng chứng sản xuất, giao dịch sự kiện quan trọng hoặc khó tái tạo. Hãy benchmark latency **và** kiểm thử kịch bản crash/restart, WAL/object store và khả năng replay trước khi chấp nhận rủi ro.

## 5. ACK, khả năng đọc và độ bền là các hợp đồng khác nhau

Một endpoint có thể trả success sau các bước khác nhau. Hãy viết rõ hợp đồng ứng dụng theo bảng:

| Mức xác nhận | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| **Đã xếp hàng ở client** | Producer đã bàn giao cho SDK/Telegraf chưa? | Queue counter tăng, API client nhận point |
| **Đã được server nhận** | Server đã xác thực request và chấp nhận xử lý chưa? | HTTP `2xx` theo dịch vụ Cloud async |
| **Đã ghi theo API** | Engine xác nhận toàn bộ batch ghi thành công chưa? | `204` từ v1/v2 OSS hoặc v3 Core mặc định |
| **Đã qua mốc durability được công bố** | WAL/object storage đã đạt mốc nào? | InfluxDB 3 Core mặc định chờ WAL flush tới object store |
| **Đã query được** | Read-after-write có thấy point chưa? | Query cùng database/time range trả point |
| **Đã có phương án khôi phục** | Có bản backup/replica và test restore chưa? | Backup report + restore drill độc lập |

Không phải mọi sản phẩm đều cung cấp endpoint riêng cho từng mức. Ví dụ `204` trên InfluxDB Cloud (TSM) là queue ACK, trong khi `204` trên InfluxDB OSS v2 xác nhận toàn batch được ghi. Mã HTTP giống nhau, hợp đồng khác nhau.

### 5.1. Khi nào cần read-after-write?

Nên xác minh bằng query khi:

- Pipeline mới được triển khai và cần smoke test.
- Ứng dụng cần hiển thị dữ liệu ngay sau khi gửi lên dịch vụ eventually consistent.
- Đang kiểm tra mất dữ liệu, schema conflict hoặc precision timestamp.
- Đang chuyển đổi engine và cần đối soát dữ liệu nguồn/đích.

Không nhất thiết query lại từng point sau mọi request trong pipeline metrics lớn. Điều đó có thể nhân số truy vấn và chi phí. Thay vào đó dùng **sample verification**, counters/metrics ghi nhận ACK, kiểm tra số điểm theo cửa sổ và truy vấn định kỳ.

## 6. Ghi đồng bộ từ ứng dụng

Ghi đồng bộ hữu ích khi ứng dụng cần biết ngay request cụ thể thành công hay thất bại, hoặc khi phải tuần tự hóa thao tác theo từng thiết bị.

### 6.1. InfluxDB 2.x OSS — HTTP request đồng bộ

~~~bash
curl --include --request POST \
  'http://localhost:8086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5 1735689600000000000'
~~~

Với InfluxDB OSS v2, HTTP `204` là batch đã được ghi. Nếu gọi từ Cloud (TSM), cùng endpoint có semantics ACK queue; không được dùng ví dụ OSS để suy rằng query đọc ngay sẽ thấy dữ liệu.

### 6.2. Python v2 client — chế độ `SYNCHRONOUS`

~~~python
import os
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

url = os.environ["INFLUX_URL"]
token = os.environ["INFLUX_TOKEN"]
org = "plant_lab"
bucket = "sensor_lab"

with InfluxDBClient(url=url, token=token, org=org) as client:
    with client.write_api(write_options=SYNCHRONOUS) as write_api:
        point = (
            Point("factory_sensor")
            .tag("site", "hcm")
            .tag("device", "s17")
            .field("temperature_c", 28.6)
        )
        # Lời gọi chờ kết quả HTTP; với OSS v2, success xác nhận batch đã ghi.
        write_api.write(bucket=bucket, org=org, record=point)
        print("HTTP write completed according to target API")
~~~

Ví dụ dùng `influxdb-client` của InfluxDB 2.x. `SYNCHRONOUS` không làm thay đổi semantics của server: nếu target là Cloud TSM, response vẫn chỉ xác nhận request được queue.

### 6.3. Khi nào chọn sync?

Phù hợp khi:

- Lưu một lượng nhỏ dữ liệu sự kiện mà ứng dụng cần xử lý lỗi ngay.
- Luồng nghiệp vụ yêu cầu request sau chỉ chạy khi request trước có ACK.
- Dữ liệu quan trọng cần dùng durability mode mặc định của InfluxDB 3 Core.
- Tool quản trị chạy một lần, cần kết quả cụ thể và có thể retry có kiểm soát.

Không phù hợp nếu hàng chục nghìn sensor gửi từng point với latency mạng cao. Nếu mỗi request mất 20 ms và producer tuần tự gửi 1.000 request, thời gian chờ tích lũy có thể gần 20 giây (chưa tính server/serialization); batching và concurrency thường hiệu quả hơn.

## 7. Ghi bất đồng bộ bằng batching ở client

Trong batching mode, `write()` có thể chỉ đưa metric vào buffer. Writer nền gom dữ liệu theo **số point** hoặc **thời gian**, gửi request sau đó. Ứng dụng phải quan sát callback và xử lý shutdown để không bỏ quên batch cuối.

### 7.1. Python v2 client — batching mode

~~~python
import os
from influxdb_client import InfluxDBClient, Point, WriteOptions

def on_success(conf, data):
    # Batch đã nhận success response từ target API.
    # Không log token hoặc payload nhạy cảm.
    print("batch acknowledged")

def on_error(conf, data, exception):
    # Ghi lại batch ID / số lượng / lỗi đã được làm sạch.
    print(f"batch failed: {type(exception).__name__}")

def on_retry(conf, data, exception):
    print(f"batch retry: {type(exception).__name__}")

with InfluxDBClient(
    url=os.environ["INFLUX_URL"],
    token=os.environ["INFLUX_TOKEN"],
    org="plant_lab",
) as client:
    options = WriteOptions(
        batch_size=500,
        flush_interval=1_000,   # milliseconds
        jitter_interval=200,
        retry_interval=5_000,
        max_retries=5,
    )
    with client.write_api(
        write_options=options,
        success_callback=on_success,
        error_callback=on_error,
        retry_callback=on_retry,
    ) as write_api:
        for device in range(100):
            point = (
                Point("factory_sensor")
                .tag("site", "hcm")
                .tag("device", f"s{device}")
                .field("temperature_c", 28.6)
            )
            # Chỉ enqueue; chưa phải server ACK.
            write_api.write(bucket="sensor_lab", record=point)

        # Yêu cầu flush batch đang chờ; callback mới phản ánh response.
        write_api.flush()
    # Context manager close writer và chờ flush theo giới hạn client.
~~~

Trong Python v2 client, batching là chế độ mặc định của `WriteApi`; `WriteOptions` điều khiển `batch_size`, `flush_interval`, jitter và retry. Với batching, lỗi không tự trả trực tiếp ở từng lời gọi `write()` như chế độ synchronous; cần đăng ký callback và đóng writer đúng cách. Đừng bỏ qua callback lỗi chỉ vì hàm `write()` không ném exception.

### 7.2. Ba kiểu “async” của Python client

| Cách dùng | Hành vi | Điều cần chờ |
|---|---|---|
| `write_api(write_options=SYNCHRONOUS)` | Request gửi ngay theo lời gọi | Return/exception của `write()` |
| `write_api()` mặc định (batching) | Queue và gửi theo batch/time window ở background | Success/error callback và flush/close |
| `InfluxDBClientAsync` + `await write_api.write(...)` | HTTP I/O không chặn event loop | Kết quả của `await`; vẫn phụ thuộc API target |

**Async I/O không đồng nghĩa server eventually consistent.** `await` là cách chương trình chờ network operation mà vẫn cho event loop chạy task khác. Khi await hoàn tất, HTTP response vẫn mang ý nghĩa riêng của OSS/Cloud/Core.

## 8. Batching: cân bằng throughput, latency và phạm vi lỗi

Batching gom nhiều dòng line protocol vào một request:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000
factory_sensor,site=hcm,device=s18 temperature_c=29.1 1735689600000000000
factory_sensor,site=hn,device=s19 temperature_c=27.4 1735689600000000000
~~~

### 8.1. Tác động của batch size và flush interval

| Tham số | Tăng giá trị | Giảm giá trị |
|---|---|---|
| `batch_size` | Giảm số HTTP request, thường tăng throughput; payload lớn hơn và point đầu batch chờ lâu hơn | Latency gom batch thấp hơn, nhưng overhead request cao hơn |
| `flush_interval` | Ít lần flush khi tải thấp; thời gian chờ của point có thể tăng | Point ít phải chờ; nhiều batch nhỏ khi traffic thấp |
| `jitter_interval` | Phân tán thời điểm flush của nhiều agent | Flush đồng thời dễ tạo write spike |
| `retry_interval` | Giảm retry dồn dập nhưng tăng thời gian chờ phục hồi | Có thể tạo retry storm khi server chưa hồi phục |

Tài liệu tối ưu ghi khuyến nghị tham khảo theo nhánh:

- InfluxDB 1.x: batch khoảng **5.000–10.000 dòng** là điểm bắt đầu được tài liệu nêu.
- InfluxDB OSS 2.x: batch tham khảo **5.000 dòng**.
- InfluxDB 3 Core: tối ưu ban đầu khoảng **10.000 dòng line protocol hoặc 10 MB, chạm ngưỡng nào trước**.

Đây là điểm benchmark, **không phải giá trị bắt buộc**. Dòng line protocol có độ dài khác nhau; batch 5.000 dòng có thể là vài trăm KB hoặc nhiều MB. Đo p95 write latency, payload size, lỗi `413`, CPU, memory và request rate để điều chỉnh.

### 8.2. Ước lượng request rate

Giả sử producer tạo **20.000 metrics/giây** và batch size **5.000 metrics**:

\[
\text{requests/second}
\approx \frac{20.000}{5.000}
= 4.
\]

Với flush interval 1 giây, tải này thường đầy batch trước khi hết timer. Nếu chỉ tạo 100 metrics/giây, timer có thể flush batch nhỏ hơn 5.000. Do đó batch size và flush interval cùng quyết định số request, độ trễ và lượng dữ liệu đang nằm trong buffer.

### 8.3. Batch lớn làm thay đổi cách xử lý lỗi

- Payload lớn có thể giảm overhead, nhưng một lỗi schema có thể khiến nhiều điểm bị từ chối (tùy endpoint).
- Timeout sau khi server xử lý xong nhưng response bị mất khiến client không biết batch đã được ghi chưa.
- Retry cả batch có thể gửi lại những dòng đã thành công trong lần trước.
- Hãy log batch ID, số dòng, khoảng thời gian và trạng thái; tránh log raw payload có thông tin nhạy cảm.

## 9. Buffer, retry và backpressure với Telegraf

Telegraf thu thập qua input plugins, xử lý bằng processors/aggregators, rồi mỗi output plugin có **buffer riêng**. Khi destination không truy cập được, metric chờ trong buffer và được thử gửi lại ở flush kế tiếp.

### 9.1. Các tham số thường dùng

~~~toml
[agent]
  interval = "10s"
  flush_interval = "1s"
  metric_batch_size = 5000
  metric_buffer_limit = 100000

  # Telegraf version hỗ trợ disk buffer:
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  database = "sensor_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
  metric_batch_size = 5000
  metric_buffer_limit = 100000
~~~

Đây là ví dụ output native `influxdb_v3` cho **InfluxDB 3 Core** và Telegraf phiên bản có plugin này (tài liệu hiện hành yêu cầu Telegraf 1.38+). Nếu target là OSS v2, dùng `outputs.influxdb_v2`; nếu là v1, dùng `outputs.influxdb`. Không dùng `influxdb_v3` cho dịch vụ Cloud chỉ vì tên dịch vụ có “v3”; xác nhận API đích.

### 9.2. Memory buffer và disk buffer

| Chế độ | Hành vi khi đứt kết nối | Rủi ro/vận hành |
|---|---|---|
| `memory` (mặc định) | Giữ metric trong RAM, retry ở flush kế tiếp | Nếu buffer đầy, Telegraf bỏ metric cũ nhất để lấy chỗ; restart/stop có thể làm mất metric đang buffer |
| `disk` (các bản hỗ trợ, tài liệu ghi experimental) | Mỗi output ghi buffer ra WAL trong `buffer_directory`; sau restart gửi phần còn tồn | Tăng khả năng phục hồi, nhưng file buffer có thể tăng không giới hạn; phải giám sát disk |

**Disk buffer không phải database backup.** Nó là hàng đợi dữ liệu chưa gửi thành công; nếu volume bị mất, đầy hoặc hỏng, metric vẫn có thể mất. Giữ buffer directory trên volume bền vững, theo dõi dung lượng và thiết kế ngưỡng cảnh báo.

### 9.3. Tính thời gian chịu outage

Nếu một output nhận **10.000 metrics/giây** và `metric_buffer_limit = 100.000`, dung lượng hàng đợi lý thuyết chịu được:

\[
\text{outage tolerance}
= \frac{100.000}{10.000}
= 10\text{ giây}.
\]

Đây là ước lượng khi tốc độ vào ổn định, chưa tính batch đang gửi, metric bị lọc hoặc tốc độ drain sau khi server hồi phục. Nếu yêu cầu chịu outage 15 phút:

\[
10000\ \text{metrics/s}\times900\ \text{s}
=9.000.000\ \text{metrics}.
\]

Đó là số metric cần chứa **cho mỗi output** ở tải giả định. Kiểm tra RAM/disk thực tế, số byte/metric và thời gian phục hồi. Queue đầy khi input rate lớn hơn output drain rate sẽ gây mất dữ liệu theo chính sách buffer.

### 9.4. Backpressure là gì?

Khi server chậm hoặc không nhận ghi, backlog tăng. Hệ thống cần một chính sách rõ:

- **Block/pause producer:** giảm tải upstream, nếu input hỗ trợ backpressure.
- **Spool to disk:** chuyển hàng đợi ra đĩa để chịu outage dài hơn.
- **Drop oldest/newest:** chỉ dùng khi nghiệp vụ chấp nhận mất mẫu và đã ghi nhận số lượng bị bỏ.
- **Sample/aggregate:** giảm dữ liệu có chủ đích (ví dụ giữ raw 10 giây và rollup 1 phút) thay vì đợi buffer đầy rồi mất ngẫu nhiên.

Không giải quyết backlog bằng cách tăng buffer vô hạn. Nếu throughput bền vững của destination thấp hơn tốc độ phát sinh, queue chỉ trì hoãn thời điểm mất dữ liệu.

## 10. Retry, timeout và ghi trùng

### 10.1. Timeout không cho biết server đã ghi hay chưa

Tình huống:

1. Client gửi batch.
2. Server nhận và ghi batch.
3. Server gửi response nhưng mạng đứt trước khi client nhận.
4. Client thấy timeout.

Client không thể biết request đã ghi thành công hay chưa chỉ từ timeout. Nếu gửi lại, có thể tạo lần ghi lặp. Nếu bỏ luôn, có thể mất dữ liệu khi request đầu chưa tới server.

Đây là lý do cần phân biệt:

- **At-most-once:** không retry trường hợp không chắc; có thể mất point.
- **At-least-once:** retry đến khi ACK; có thể ghi lại cùng payload.
- **Exactly-once:** cần cơ chế định danh, offset/transaction/deduplication ở pipeline; HTTP write ACK đơn lẻ không tự cung cấp exactly-once end-to-end.

### 10.2. Quy tắc retry thực tế

| Lỗi | Hành động |
|---|---|
| Network timeout / connection reset | Kết quả chưa rõ; ghi trạng thái `UNKNOWN`, query/đối soát hoặc retry có khóa idempotency từ nguồn |
| `429 Too Many Requests` | Tôn trọng `Retry-After` nếu có; giảm concurrency/rate, retry có backoff và jitter |
| `503 Service Unavailable` | Thử lại sau thời gian server đề xuất; giữ batch trong queue |
| `5xx` tạm thời | Retry giới hạn, exponential backoff + jitter; alert nếu vượt retry budget |
| `400 Bad Request` / schema conflict | Không retry nguyên batch vô hạn; phân tích dòng bị reject và sửa dữ liệu |
| `401/403` | Dừng retry nhanh, báo lỗi credential/permission; không xoay token tự động mù |
| `404` database/bucket | Kiểm tra target resource/version/config; không coi là lỗi mạng transient |
| `413 Payload Too Large` | Chia batch nhỏ hơn; kiểm tra giới hạn body và proxy |

### 10.3. Stable timestamp và duplicate point

Trong InfluxDB, point identity dựa trên measurement/table + tag set + timestamp; việc gửi lại cùng payload với **cùng danh tính và cùng field values** thường không làm tăng thêm một point logic khác. Nhưng không được dựa vào đó như transaction exactly-once:

- Ghi lại cùng point với giá trị khác có thể thay/merge field theo quy tắc engine; trên InfluxDB 3 Core không được mặc định “lần ghi sau thắng” cho field trùng.
- Hai producer cùng ghi một tag set/timestamp có thể gây xung đột dữ liệu.
- Nếu mỗi retry tự tạo timestamp `now()` mới, cùng một event sẽ thành nhiều point.
- Các thao tác cộng dồn/counter không nên dựa vào “ghi point tăng 1” như một atomic increment.

**Thiết kế tốt:** tạo event time ổn định từ nguồn, giữ event ID/sequence ở hệ thống queue hoặc metadata nghiệp vụ, retry cùng payload, và có tiến trình đối soát/dedup khi cần bảo đảm nghiệp vụ cao. InfluxDB là time-series database, không phải transactional message broker.

## 11. Thứ tự ghi và concurrency

Một batch có thứ tự dòng; nhiều request song song thì thứ tự server nhận/hoàn tất có thể khác thứ tự producer tạo. Với các sự kiện trạng thái như `started`, `paused`, `stopped`, thứ tự có ý nghĩa:

- Nếu phải đảm bảo thứ tự request trong một luồng, **chờ ACK của request trước rồi mới gửi request tiếp theo** theo khuyến nghị API của InfluxDB Cloud TSM và InfluxDB 3 Core.
- Nếu cần throughput cao, partition theo `device_id`/entity, giữ tuần tự trong từng partition và cho phép concurrency giữa các partition.
- Lưu event timestamp/sequence chính xác; không suy thứ tự chỉ từ thứ tự dòng trong các batch gửi đồng thời.
- Query trạng thái mới nhất theo timestamp/sequence đã định nghĩa, xử lý event đến trễ và duplicate.

| Mô hình | Ưu điểm | Đánh đổi |
|---|---|---|
| Một request tại một thời điểm | Thứ tự dễ suy luận, lỗi dễ gắn với request | Throughput thấp, producer chờ latency |
| Nhiều request song song | Tăng throughput, tận dụng server | Thứ tự hoàn tất không bảo đảm, cần partition/sequence |
| Một batch chứa nhiều event | Giảm request overhead, thứ tự dòng dễ kiểm soát trong batch | Batch lớn làm tăng phạm vi lỗi và độ trễ point đầu tiên |

## 12. Xác nhận một batch: mã HTTP và partial writes

### 12.1. Mã trạng thái không thể đọc tách khỏi endpoint

| HTTP | Ý nghĩa thường gặp khi ghi | Hành động |
|---|---|---|
| `204 No Content` | Thành công theo hợp đồng endpoint | Ghi nhận ACK và loại batch khỏi queue; hiểu đúng durability/visibility theo sản phẩm |
| `2xx` khác | Thành công theo API/service | Kiểm tra response contract cụ thể, không giả định giống nhau giữa OSS/Cloud |
| `400 Bad Request` | Line protocol, kiểu dữ liệu hoặc request không hợp lệ | Đọc body và rejected lines; xem có partial write hay không |
| `401 Unauthorized` | Thiếu/sai token hoặc auth | Sửa secret/credential, không retry liên tục |
| `403 Forbidden` | Token không có quyền | Cấp đúng scope qua quy trình quản trị |
| `404 Not Found` | Database/bucket hoặc route không tồn tại | Kiểm tra URL, tên resource và API version |
| `413 Payload Too Large` | Request quá lớn | Giảm batch size hoặc nén nếu endpoint hỗ trợ |
| `429 Too Many Requests` | Rate limit/throttling | Backoff, giảm concurrency và tôn trọng `Retry-After` |
| `500/503` | Lỗi server hoặc tạm thời không sẵn sàng | Retry có giới hạn, giữ batch và alert |

### 12.2. InfluxDB 3 Core native write API có thể chấp nhận một phần batch

Với `POST /api/v3/write_lp`, `accept_partial=true` là mặc định:

- Các dòng hợp lệ có thể được ghi.
- Dòng lỗi bị từ chối.
- Server vẫn trả `400 Bad Request` và response body liệt kê lỗi/line number.

Vì vậy, **400 không luôn có nghĩa là không có dòng nào được ghi** trên endpoint này. Nếu ứng dụng muốn toàn batch được nhận hoặc bị từ chối như một đơn vị, dùng `accept_partial=false`; khi có một dòng lỗi, API từ chối toàn batch.

Ví dụ test schema conflict trong **database lab riêng**:

~~~bash
# Dòng đầu tiên khai báo temp là float; dòng thứ hai gửi temp dạng string.
curl --include --request POST \
  'http://localhost:8181/api/v3/write_lp?db=ingest_lab&precision=second&accept_partial=true' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary $'sensor,device=s17 temp=28.6 1735689600\nsensor,device=s17 temp="hot" 1735689601'
~~~

Với `accept_partial=true`, dự kiến dòng float được nhận, dòng string bị từ chối và response là `400` có chi tiết partial write. Nếu lặp test trong database mới với `accept_partial=false`, cả batch bị từ chối. **Không chạy test này trên production** vì dòng hợp lệ có thể đã được ghi.

Với InfluxDB 2 OSS, API v2 không có partial-write behavior như native v3 endpoint: batch lỗi bị từ chối toàn bộ. Khi ghi qua compatibility endpoint v2 trên InfluxDB 3 Core, hãy tuân theo contract của endpoint v2, không áp dụng mặc định partial của `/api/v3/write_lp`.

## 13. Read-after-write và bài toán xác nhận thành công

Nếu ứng dụng cần trả lời người dùng “dữ liệu đã lưu chưa?”, cần định nghĩa rõ trạng thái nghiệp vụ:

~~~text
producer event
  |
  v
CLIENT_QUEUED
  |
  v
REQUEST_SENT
  |
  v
SERVER_ACKED
  |-- OSS v2: toàn batch đã ghi theo API
  |-- Cloud TSM: request được queue
  |-- Core no_sync=true: ACK trước WAL persistence hoàn tất
  |-- Core mặc định: ACK sau WAL flush tới object store
  |
  v
QUERY_VERIFIED (nếu nghiệp vụ cần)
  |
  v
BACKUP_VERIFIED (quy trình độc lập)
~~~

Không nhất thiết phải bắt mọi request đi qua cả hai bước query và backup. Nhưng API của ứng dụng phải phân biệt các mức này nếu người dùng hoặc quy trình downstream phụ thuộc vào chúng.

### 13.1. Kiểm tra query sau ACK

Với InfluxDB 3 Core, sau khi nhận `204` ở chế độ mặc định, có thể đọc lại theo khoảng thời gian vừa ghi:

~~~sql
SELECT time, site, device, temperature_c
FROM factory_sensor
WHERE time >= now() - INTERVAL '10 minutes'
  AND site = 'hcm'
  AND device = 's17'
ORDER BY time DESC
LIMIT 10;
~~~

Với Cloud TSM, nếu query chưa thấy point ngay sau `204`, đó có thể là eventual consistency chứ không phải write failure. Retry **query** với thời gian chờ có giới hạn; không vội retry **write** bằng timestamp mới.

### 13.2. Khi nào query xác nhận là đủ?

Query thấy point chứng minh dữ liệu có thể đọc tại thời điểm đó qua query endpoint. Nó không tự chứng minh:

- Dữ liệu đã có bản sao ở vùng khác.
- Backup đã hoàn tất và restore được.
- Không có một writer khác ghi đè/merge point ngay sau đó.
- Dữ liệu sẽ còn tồn tại sau retention hoặc delete policy.

Với yêu cầu bảo toàn sự kiện quan trọng, cần thêm backup/replication, audit và đối soát nguồn.

## 14. Thực hành: quan sát sync, batching, ACK và lỗi

> **Môi trường:** InfluxDB 3 Core lab, database `ingest_lab`, token hợp lệ và `curl`, `influxdb3` CLI. Không chạy payload gây lỗi schema hoặc `no_sync=true` trên production.

### Bước 1 — Gửi một point đồng bộ mặc định

~~~bash
curl --include --request POST \
  'http://localhost:8181/api/v3/write_lp?db=ingest_lab&precision=second&no_sync=false&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'factory_sensor,site=lab,device=s17 temperature_c=28.6 1735689600'
~~~

Ghi lại thời gian request, HTTP status và `cluster-uuid` response header. Với Core mặc định, `204` phản ánh write thành công sau WAL flush theo semantics API.

### Bước 2 — Đọc lại

~~~bash
influxdb3 query --database ingest_lab \
  "SELECT time, site, device, temperature_c
   FROM factory_sensor
   WHERE time = '2025-01-01T00:00:00Z'"
~~~

Timestamp trong ví dụ là mốc minh họa cũ; nếu database retention không còn giữ mốc đó, hãy thay bằng timestamp hiện tại hoặc bỏ timestamp cuối line protocol để server gắn thời gian nhận. Khi bỏ timestamp, query theo `now() - INTERVAL '10 minutes'`.

### Bước 3 — So sánh early ACK

Trong lab, gửi một point mới với `no_sync=true`, đo latency response và kiểm tra read-back. Kết quả query không thay thế durability guarantee; mục tiêu là quan sát sự khác biệt của **thời điểm ACK**. Chạy thêm thử nghiệm restart/crash trong môi trường disposable nếu muốn đánh giá rủi ro persistence.

### Bước 4 — So sánh batching bằng Telegraf

~~~toml
[agent]
  interval = "1s"
  flush_interval = "1s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  database = "ingest_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Quan sát:

- Thời điểm metric được thu thập so với thời điểm batch flush.
- Số metrics mỗi batch, request rate và write latency.
- Số metrics trong buffer khi tạm ngắt server.
- Sau khi bật server lại, buffer drain nhanh hay chậm hơn tốc độ metric mới đến.

Để test disk buffer, dùng Telegraf version có hỗ trợ và volume bền vững cho `buffer_directory`; không cố tình làm đầy disk của máy đang chạy.

### Bước 5 — Đọc status và quyết định hành động

| Kết quả | Kết luận | Hành động |
|---|---|---|
| `204`, query thấy point | Ghi được và đọc được | Hoàn tất theo mức xác nhận đã chọn |
| `204`, query chưa thấy ở Cloud TSM | Có thể request đã queue, query chưa eventual-consistent | Retry query có giới hạn |
| `400` với partial write v3 | Có dòng thành công và dòng bị reject | Parse từng line; chỉ gửi lại dòng cần sửa |
| `400` với `accept_partial=false` | Batch bị từ chối toàn bộ | Sửa payload rồi gửi lại |
| Timeout, không có response | Trạng thái không xác định | Đối soát/định danh batch; retry theo chính sách |
| `401/403` | Lỗi auth/permission | Dừng retry, sửa credential |
| `429/503` | Server yêu cầu giảm tải hoặc tạm unavailable | Backoff, giảm concurrency, giữ queue |

## 15. Thiết kế delivery policy cho metrics và sự kiện

Không phải mọi loại dữ liệu đều cần cùng mức bảo đảm:

| Loại dữ liệu | Mục tiêu gợi ý | Chiến lược |
|---|---|---|
| CPU/memory sampled mỗi 10 giây | Có thể chấp nhận mất một lượng nhỏ mẫu khi outage ngắn | Batch, buffer, drop policy có đo lường; rollup để giảm tải |
| Telemetry cảm biến phục vụ bảo trì | Hạn chế mất dữ liệu khi mất mạng | Disk buffer, retry/backoff, giữ event timestamp, monitor queue |
| Sự kiện cảnh báo an toàn | Không được coi queue ACK là đã lưu bền vững | Sync/durability mode phù hợp, kiểm tra ACK, audit và backup/replication theo SLO |
| Event billing/đếm giao dịch | Cần chống trùng và đối soát | Durable source queue + offset/event ID + dedupe/ledger ở tầng nghiệp vụ; không dựa vào HTTP retry đơn lẻ |
| Dữ liệu debug tạm | Ưu tiên throughput, chấp nhận mất có kiểm soát | Async/batch, TTL ngắn, budget giới hạn |

**Exactly-once không được tạo ra chỉ bằng cách đặt `batch_size=1` hoặc chờ HTTP `204`.** Cần xem toàn bộ pipeline từ nguồn, queue, retry, write endpoint, storage tới hệ thống downstream.

## 16. Chỉ số giám sát cần có

### 16.1. Ở producer / Telegraf / SDK

- `metrics_generated_total`, `metrics_enqueued_total`, `metrics_dropped_total`.
- Queue depth, buffer bytes, tuổi của metric cũ nhất trong queue.
- Batch size thực tế, flush count, flush latency.
- HTTP request count theo status code; retries, retry delay, timeout.
- Số callback success/error; thời gian từ enqueue đến callback.
- Disk buffer utilization, dung lượng trống và số lần vượt buffer limit.

### 16.2. Ở InfluxDB và query layer

- Accepted/rejected write points, partial writes, schema conflict.
- Request latency p50/p95/p99, throughput points/s và bytes/s.
- `429`, `413`, `5xx`, WAL/object-store flush latency và lỗi persistence.
- Thời gian từ write ACK tới query visibility (đặc biệt Cloud eventual consistency).
- Query error/timeout và số điểm đối soát thiếu so với nguồn.
- Backup success, restore test và khoảng thời gian RPO thực tế.

### 16.3. Đặt SLO theo đúng mốc

Ví dụ yêu cầu:

~~~text
SLO ingest:
  99.9% batch nhận được server ACK trong <= 2 giây

SLO visibility:
  99.9% point query-visible trong <= 10 giây sau event time

SLO loss:
  metrics_dropped_total = 0 trong điều kiện vận hành bình thường

SLO recovery:
  queue backlog sau outage được drain trong <= 15 phút
~~~

Đây là **mẫu SLO**, không phải mặc định hay cam kết của InfluxDB. Định nghĩa rõ đo từ event time, enqueue hay request start; nếu không, hai dashboard có thể báo cùng một “write latency” nhưng đang đo các đoạn khác nhau.

## 17. Câu hỏi và bài tập tự đánh giá

### Bài tập 1 — HTTP 204 trên Cloud TSM

Ứng dụng gửi `POST /api/v2/write`, nhận `204`, query ngay không thấy point. Có nên gửi lại batch bằng timestamp mới?

**Đáp án:** Không. Trên Cloud TSM, `204` có thể chỉ xác nhận dữ liệu đã được validate và queue; write bất đồng bộ, eventual consistency. Hãy retry query với backoff/timeout có giới hạn và kiểm tra rejected-write logs nếu vẫn thiếu. Không tạo timestamp mới vì có thể sinh duplicate event.

### Bài tập 2 — Python batching

`write_api.write()` không ném lỗi nhưng dữ liệu chưa xuất hiện. Vì sao?

**Đáp án:** `WriteApi` batching mặc định có thể chỉ enqueue metric; batch chỉ gửi khi đủ `batch_size`, đến `flush_interval` hoặc được flush/close. Phải dùng success/error/retry callbacks và đảm bảo close đúng cách. Lỗi background không nhất thiết xuất hiện ngay tại dòng `write()`.

### Bài tập 3 — InfluxDB 3 Core `no_sync`

Một nhóm bật `no_sync=true` để giảm latency từ 15 ms xuống 2 ms và báo mọi request đã durable. Điều gì sai?

**Đáp án:** Early ACK xảy ra trước khi WAL persistence hoàn tất. Nếu server crash trước khi WAL được persist, có nguy cơ mất dữ liệu. Ghi nhận ACK sớm là một mức trạng thái riêng, không gọi là durable commit; đánh giá rủi ro và dùng mặc định cho dữ liệu quan trọng.

### Bài tập 4 — Batch v3 trả 400

Batch có 1.000 dòng, API v3 trả `400` với `accept_partial=true`. Có thể bỏ cả batch hoặc retry nguyên trạng?

**Đáp án:** Không. `accept_partial=true` có thể đã ghi các dòng hợp lệ; parse response để biết line nào bị reject, sửa và chỉ gửi lại dữ liệu cần thiết theo chính sách dedupe. Nếu muốn all-or-nothing trong lần gửi, dùng `accept_partial=false` từ đầu.

### Bài tập 5 — Tính buffer

Telegraf nhận 2.000 metrics/s; yêu cầu chịu outage 5 phút. Cần buffer lý thuyết bao nhiêu metrics cho một output?

**Đáp án:**

~~~text
2.000 metrics/s * 300 s = 600.000 metrics
~~~

Đây chưa gồm safety margin, batch đang gửi, dung lượng bytes và thời gian drain. Phải đo bytes/metric và kiểm tra disk/RAM trước khi chọn cấu hình.

### Bài tập 6 — Thứ tự sự kiện

Một thiết bị gửi `started` và `stopped` qua hai HTTP requests song song. Vì sao không được giả định `stopped` luôn là trạng thái cuối?

**Đáp án:** Requests có thể đến/hoàn tất khác thứ tự. Giữ tuần tự theo thiết bị hoặc dùng sequence/event time rõ ràng, chờ ACK khi cần đảm bảo request order và query theo quy tắc trạng thái đã định nghĩa.

## 18. Tài liệu tham khảo chính thức

1. [InfluxDB 1.x — Write API, HTTP response và precision](https://docs.influxdata.com/influxdb/v1/api/write/).
2. [InfluxDB OSS v2 — Write API: synchronous OSS và asynchronous Cloud TSM](https://docs.influxdata.com/influxdb/v2/api/write/).
3. [InfluxDB OSS v2 — Troubleshoot write errors và HTTP status](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
4. [InfluxDB Python client — Synchronous `WriteApi`](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/python/).
5. [InfluxDB Python client — Batching, callbacks, retry và async API](https://github.com/influxdata/influxdb-client-python).
6. [InfluxDB 3 Core — Native `write_lp` API, `no_sync` và partial writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
7. [InfluxDB 3 Core — CLI `influxdb3 write`, `--no-sync` và precision](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/).
8. [InfluxDB 3 Core — Troubleshoot write responses, `503 Retry-After`](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
9. [InfluxDB 3 Core — Optimize writes, batching và gzip](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
10. [Telegraf — Data pipeline, batch, flush, retry và buffer strategy](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
11. [Telegraf — Common plugin options, `metric_batch_size` và `metric_buffer_limit`](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).

**Điểm chốt:** Ghi đồng bộ giúp ứng dụng nhận kết quả request ngay trong luồng gọi; ghi bất đồng bộ giúp tăng throughput và tách producer khỏi network latency. Nhưng chỉ có thể báo “thành công” khi đã biết **đang nói đến mốc nào**: enqueue, server ACK, WAL persistence, query visibility hay backup. Thiết kế delivery policy theo giá trị dữ liệu, đọc đúng hợp đồng API của phiên bản InfluxDB và đo backlog/retry/rejected writes để không biến sự nhanh chóng thành mất dữ liệu khó phát hiện.
