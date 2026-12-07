# Chọn HTTP API, CLI, SDK hoặc Telegraf cho luồng ghi

> **Chương:** Ghi dữ liệu. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giúp chọn đúng công cụ đưa metrics, cảm biến và sự kiện vào InfluxDB: **HTTP API** khi cần kiểm soát giao thức và phản hồi; **CLI** cho thao tác thủ công, import và backfill; **SDK** khi ứng dụng tự tạo dữ liệu; **Telegraf** khi cần agent thu thập và chuyển tiếp liên tục. Mỗi lựa chọn được đối chiếu theo InfluxDB 1.x, OSS 2.x và 3 Core, cùng các yêu cầu về batch, timestamp, retry, xác thực và kiểm chứng dữ liệu sau ghi.

## 1. Mục tiêu: chọn công cụ theo nơi dữ liệu phát sinh

Một hệ thống chuỗi thời gian thường có nhiều nguồn: cảm biến gửi dữ liệu qua MQTT, ứng dụng backend phát sinh event, máy chủ có CPU/RAM metrics, một job chuyển dữ liệu CSV lịch sử, và một dịch vụ cần ghi trực tiếp trong luồng xử lý request. Không nên dùng một cách ghi cho mọi nguồn chỉ vì nó đã chạy được lần đầu.

Sau bài này, người học cần:

1. Mô tả được luồng từ producer đến InfluxDB và xác định thành phần nào chịu trách nhiệm định dạng, buffer, retry, xác thực và giám sát.
2. Chọn HTTP API, CLI, SDK hoặc Telegraf dựa trên loại producer, tần suất, khối lượng, độ trễ, cách triển khai và năng lực vận hành.
3. Gọi đúng endpoint và xác thực đúng sản phẩm: InfluxDB 1.x, OSS 2.x hoặc 3 Core.
4. Biết dùng line protocol hoặc client Point, batch nhiều điểm, chọn precision phù hợp và không nhầm phản hồi nhận request với bằng chứng dữ liệu đã được query đúng.
5. Xử lý lỗi ghi, partial write, retry, queue/backpressure, bảo mật token và kiểm tra readback.

**Phạm vi:** bài này tập trung vào **lựa chọn và vận hành đường ghi**. Việc thiết kế tags/fields chuyên sâu, phân tích missing/null, downsampling, retention dài hạn và cảnh báo đã có chủ đề riêng; ở đây chỉ nhắc những phần ảnh hưởng trực tiếp đến khả năng ghi đúng.

## 2. Bản đồ luồng ghi dữ liệu

~~~mermaid
flowchart LR
  A["Nguồn: sensor, app, OS, file, event"] --> B{"Cách tích hợp"}
  B --> C["HTTP API"]
  B --> D["CLI / import"]
  B --> E["SDK trong ứng dụng"]
  B --> F["Telegraf agent"]
  C --> G["Line protocol + auth + precision"]
  D --> G
  E --> H["Point / serializer + client buffer"]
  F --> I["Input / processor / aggregator / output"]
  G --> J["InfluxDB write endpoint"]
  H --> J
  I --> J
  J --> K["Validate / ingest / acknowledge"]
  K --> L["Readback + metrics + log + alert"]
  L -. "retry có kiểm soát hoặc xử lý lỗi" .-> B
~~~

**Đường ghi không chỉ là lệnh POST.** Nó bao gồm:

- **Producer:** tạo ra phép đo/event và timestamp.
- **Adapter:** chuyển dữ liệu nguồn sang line protocol hoặc Point object.
- **Transport:** HTTP, client library hoặc agent.
- **Buffer/batch:** gom dữ liệu để giảm số request.
- **Retry và hàng đợi:** bảo vệ khi mạng hoặc server tạm lỗi.
- **Server:** kiểm tra quyền, cú pháp, kiểu và giới hạn.
- **Readback/observability:** xác nhận dữ liệu đúng nơi, đúng thời gian và theo dõi lỗi.

Nếu một lớp không có chủ sở hữu rõ ràng, dữ liệu có thể mất trong lúc ứng dụng tưởng rằng đã ghi thành công.

## 3. Ma trận chọn nhanh

| Tiêu chí | HTTP API | CLI | SDK | Telegraf |
| --- | --- | --- | --- | --- |
| Producer điển hình | Dịch vụ bất kỳ có thể gọi HTTP | Người vận hành, script import, migration | Ứng dụng Go/Python/Java/Node/C# | Host, VM, container, agent, nguồn có plugin |
| Tần suất | Từ thấp đến cao nếu tự batch tốt | Thấp/vừa, batch import lớn | Vừa/cao, có client buffer | Thu thập định kỳ liên tục |
| Kiểm soát request/response | Cao nhất | Vừa, qua CLI | Qua API và callback của client | Qua cấu hình plugin/log |
| Tích hợp code nghiệp vụ | Tự triển khai HTTP | Không phù hợp trong request path | Tự nhiên, Point object và type-safe hơn | Ít cần code ứng dụng |
| Buffer/retry | Ứng dụng tự xây dựng | Phụ thuộc lệnh và script | Client cung cấp cơ chế tùy phiên bản | Agent quản lý batch, buffer và retry theo plugin |
| Dùng cho backfill/file | Có thể, nhưng phải tự đọc và chia batch | Rất phù hợp | Phù hợp khi có logic chuyển đổi | Phù hợp nguồn có input plugin/file |
| Cần chạy service liên tục | Không bắt buộc | Không | Có thể nằm trong service ứng dụng | Có, chạy như agent |
| Nhược điểm chính | Dễ tự làm sai retry, batch, timeout | Khó gắn vào logic ứng dụng và xử lý sự kiện tức thời | Phụ thuộc phiên bản SDK, cấu hình buffer/close | Phụ thuộc plugin, cấu hình và agent lifecycle |

**Quy tắc chọn:**

- Chọn **Telegraf** nếu dữ liệu đến từ nhiều hệ thống có input plugin sẵn, cần thu thập định kỳ và quản lý agent bằng cấu hình.
- Chọn **SDK** nếu chính ứng dụng biết một sự kiện vừa xảy ra và cần ghi nó ngay, đồng thời muốn quản lý kiểu dữ liệu và buffer trong code.
- Chọn **HTTP API** nếu cần tích hợp ngôn ngữ bất kỳ, gửi từ service/serverless hoặc muốn điều khiển rõ status code, batch và headers.
- Chọn **CLI** cho thử nghiệm, import, migration, kiểm tra một batch hoặc vận hành có người giám sát; không dùng làm đường ghi cho từng request của ứng dụng.

Có thể kết hợp nhiều phương thức: Telegraf cho CPU/RAM, SDK cho event của ứng dụng, CLI cho backfill. Điều cần thống nhất là **đích database/bucket, schema, timestamp, quyền và cách kiểm chứng**.

## 4. Hợp đồng chung của một request ghi

Dù dùng công cụ nào, InfluxDB cần nhận được một điểm có cấu trúc phù hợp. Ví dụ line protocol:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1704067200
~~~

Trong ví dụ này:

- Measurement/table là **weather**.
- Tags là **site=hn-01**, **sensor=th-07**.
- Fields là hai giá trị số **temperature_c**, **humidity_pct**.
- Timestamp là Unix **giây**; giá trị ví dụ tương ứng 2024-01-01T00:00:00Z.

Timestamp cũ này chỉ minh họa định dạng. Khi thực hành với retention ngắn, hãy dùng thời gian gần hiện tại. API/CLI phải được cấu hình **precision=s** cho ví dụ này; nếu server hiểu timestamp là ns, điểm sẽ rơi vào sai thời điểm.

Trước khi chọn transport, chốt bốn thông tin:

| Thông tin | Cần biết | Ví dụ |
| --- | --- | --- |
| Đích ghi | 1.x database/RP; 2.x org/bucket; 3 Core database | factory/raw_7d; training/iot_raw; iot_raw |
| Endpoint | URL và đường dẫn write đúng sản phẩm | /write; /api/v2/write; /api/v3/write_lp |
| Credentials | User/password hoặc token có quyền ghi đúng nơi | token write-only cho iot_raw |
| Timestamp precision | Đơn vị timestamp trong payload | s, ms, us hoặc ns |

Line protocol là định dạng chung của các HTTP write APIs và nhiều CLI/SDK. Nếu dùng SDK, thư viện thường tạo line protocol từ Point object; nếu dùng Telegraf, output plugin thực hiện việc gửi metric sau khi input/processors tạo ra nó.

## 5. HTTP API: khi cần điều khiển request và phản hồi

HTTP API phù hợp với backend, service, function, script hoặc hệ thống tích hợp có thể tạo request HTTP. Ứng dụng kiểm soát được URL, headers, payload, compression, timeout và cách xử lý status code. Đổi lại, ứng dụng phải chịu trách nhiệm batch, retry, buffer và log.

### 5.1. InfluxDB 1.x — POST /write

Giả định database **factory** đã tồn tại, server 1.x ở http://localhost:8086, người dùng có quyền ghi. Dùng Bash/cURL:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=factory&precision=s" \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1704067200'
~~~

API v1 dùng **database** và có thể chỉ định **rp** nếu muốn ghi vào retention policy khác mặc định. Timestamp mặc định được hiểu là **nanosecond** nếu không truyền precision; ở ví dụ này cần precision=s. Xác thực có thể dùng Basic Auth hoặc user/password theo cấu hình server; không đặt mật khẩu thật vào script chia sẻ.

Phản hồi **204 No Content** nghĩa là write thành công theo API. Lỗi thường gặp: 400 do line protocol/type, 401 do auth, 404 database không tồn tại, 413 payload quá lớn và 500 do lỗi server/RP. Nên dùng **--data-binary** để giữ nguyên newline khi gửi nhiều dòng.

### 5.2. InfluxDB OSS 2.x — POST /api/v2/write

Giả định organization **training**, bucket **iot_raw**, token có quyền ghi bucket và server ở http://localhost:8086:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=iot_raw&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Accept: application/json" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1704067200'
~~~

Các tham số bắt buộc là **org**, **bucket**, body line protocol; precision mặc định ns nếu không chỉ định. Token được truyền trong header Authorization theo dạng **Token**. Khi tất cả điểm được ghi thành công, OSS 2.x trả **204 No Content**. Một số dịch vụ Cloud xử lý write theo cơ chế queue/eventual consistency, vì vậy thời điểm query thấy dữ liệu có thể muộn hơn response; không mặc định hành vi Cloud giống OSS self-hosted.

### 5.3. InfluxDB 3 Core — POST /api/v3/write_lp

Với workload mới, tài liệu 3 Core khuyến nghị native endpoint **/api/v3/write_lp**. Giả định database **iot_raw**, token có quyền ghi database, server ở http://localhost:8181:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=iot_raw&precision=second&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Accept: application/json" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1704067200'
~~~

Endpoint native dùng **db** và hỗ trợ precision **auto**, **nanosecond**, **microsecond**, **millisecond**, **second**. Precision auto là mặc định, dựa vào độ lớn timestamp; với hệ thống quan trọng, chỉ định rõ để tránh một giá trị epoch bị diễn giải nhầm.

Hai tham số cần hiểu:

- **accept_partial=true** là mặc định của native v3 endpoint: các dòng hợp lệ có thể được ghi trong khi dòng lỗi bị từ chối; server có thể trả **400** kèm thông tin partial write. Nếu cần batch có tính all-or-nothing, đặt **accept_partial=false** để từ chối cả batch khi có dòng lỗi.
- **no_sync=false** là mặc định, server chờ dữ liệu được flush từ WAL theo cơ chế mặc định trước khi xác nhận. **no_sync=true** phản hồi sớm hơn nhưng tăng rủi ro mất dữ liệu nếu server gặp sự cố trước khi WAL được persist; chỉ cân nhắc khi ưu tiên latency hơn durability.

### 5.4. API tương thích khi chuyển workload cũ sang 3 Core

3 Core còn cung cấp endpoint tương thích:

| Workload cũ | Endpoint tương thích | Tham số đích |
| --- | --- | --- |
| Client/Telegraf InfluxDB 1.x | POST /write | db=database |
| Client/Telegraf InfluxDB 2.x | POST /api/v2/write | bucket=database (tên tham số tương thích) |
| Workload mới trên 3 Core | POST /api/v3/write_lp | db=database |

Khi mang client v1/v2 sang 3 Core, endpoint compatibility giúp giảm thay đổi tích hợp, nhưng không có nghĩa mọi tính năng hoặc semantics của phiên bản cũ đều giống nhau. Đặc biệt, v3 native endpoint có **accept_partial**; v2-compatible endpoint không hỗ trợ partial write theo cùng cách và từ chối cả batch nếu một dòng lỗi. Với phát triển mới, ưu tiên native API/client v3.

Tài liệu: [InfluxDB 1.x Write API](https://docs.influxdata.com/influxdb/v1/api/write/), [InfluxDB OSS 2.x Write API](https://docs.influxdata.com/influxdb/v2/api/write/), [InfluxDB 3 Core Write APIs](https://docs.influxdata.com/influxdb3/core/api/write-data/).

## 6. CLI: khi người vận hành hoặc job import chủ động ghi

CLI thích hợp cho thao tác một lần, dữ liệu từ file, migration, kiểm tra payload và backfill. CLI dễ đưa vào shell script/CI, nhưng không nên chạy một process CLI cho mỗi event của ứng dụng.

### 6.1. InfluxDB 1.x — interactive shell và import

Trong CLI v1, chọn database rồi dùng lệnh **INSERT** theo line protocol:

~~~sql
USE factory
INSERT weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2
~~~

CLI gắn timestamp hiện tại nếu không truyền timestamp. Có thể chỉ định retention policy qua cú pháp INSERT phù hợp hoặc dùng công cụ import để nạp file lịch sử. Khi import, kiểm tra cờ precision và tốc độ import; không đưa file có timestamp ms vào môi trường mặc định ns.

### 6.2. InfluxDB OSS 2.x — influx write

CLI 2.x có lệnh **influx write** nhận line protocol từ string, stdin hoặc file. Ví dụ import một file:

~~~bash
influx write \
  --host http://localhost:8086 \
  --org training \
  --bucket iot_raw \
  --precision s \
  --format lp \
  --file ./weather.lp
~~~

CLI dùng token qua cấu hình đã đăng nhập hoặc biến môi trường **INFLUX_TOKEN**. Lệnh này cũng hỗ trợ CSV có annotation, rate limit và file nén tùy phiên bản CLI. Đây là lựa chọn tiện cho backfill có giám sát và chuyển đổi file; với job lớn, vẫn phải chia lô, lưu log lỗi và đối chiếu số hàng đã ghi.

### 6.3. InfluxDB 3 Core — influxdb3 write

CLI 3 Core dùng lệnh **influxdb3 write**; dữ liệu có thể là chuỗi, file hoặc stdin:

~~~bash
influxdb3 write \
  --host http://localhost:8181 \
  --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --precision s \
  --file ./weather.lp
~~~

Hoặc pipe:

~~~bash
cat ./weather.lp | influxdb3 write \
  --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --precision s
~~~

CLI có tùy chọn **--accept-partial** và **--no-sync**. Chỉ bật no-sync khi hiểu rõ trade-off durability; với dữ liệu quan trọng nên giữ mặc định chờ WAL sync. Để nạp file lớn, CLI thuận tiện cho thử nghiệm và thao tác vận hành; tài liệu khuyến nghị HTTP API, client libraries hoặc Telegraf cho workload ghi có thông lượng cao.

Tài liệu: [InfluxDB 1.x CLI](https://docs.influxdata.com/influxdb/v1/tools/influx-cli/), [InfluxDB 2.x influx write](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/write/), [InfluxDB 3 Core influxdb3 write](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/).

## 7. SDK: khi ứng dụng là nguồn phát sinh dữ liệu

SDK phù hợp khi ứng dụng đã biết sự kiện/giá trị cần ghi, muốn tạo Point object từ kiểu dữ liệu của ngôn ngữ và cần tích hợp writer vào lifecycle của service. Client thường hỗ trợ serializer, batch, flush, callback và retry; tuy nhiên **không phải SDK nào cũng có cùng mặc định hoặc cùng khả năng tương thích giữa các thế hệ**.

### 7.1. Python client cho InfluxDB OSS 2.x

Cài package **influxdb-client**. Ví dụ dưới đây dùng chế độ **SYNCHRONOUS** để minh họa rõ thời điểm ghi hoàn tất; phù hợp script nhỏ và bài kiểm thử:

~~~python
import os
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

url = os.environ["INFLUX_URL"]
token = os.environ["INFLUX_TOKEN"]
org = os.environ["INFLUX_ORG"]
bucket = os.environ["INFLUX_BUCKET"]

point = (
    Point("weather")
    .tag("site", "hn-01")
    .tag("sensor", "th-07")
    .field("temperature_c", 26.7)
    .field("humidity_pct", 74.2)
)

with InfluxDBClient(url=url, token=token, org=org) as client:
    with client.write_api(write_options=SYNCHRONOUS) as writer:
        writer.write(bucket=bucket, org=org, record=point)
~~~

Với service có thông lượng cao, dùng **batching WriteApi** thay vì một HTTP round trip cho từng point. Python client 2.x mặc định hỗ trợ batching; cần đóng writer/client đúng lifecycle hoặc dùng context manager để flush dữ liệu còn trong buffer khi ứng dụng dừng. Nếu process bị kill đột ngột, buffer chưa flush có thể mất; khi cần durability cao, phải có queue bền vững bên ngoài.

### 7.2. Python client native cho InfluxDB 3 Core

Cài package **influxdb3-python**. Ví dụ sử dụng line protocol và client **InfluxDBClient3**:

~~~python
import os
from influxdb_client_3 import InfluxDBClient3

client = InfluxDBClient3(
    host=os.environ["INFLUX_HOST"],
    database=os.environ["INFLUX_DATABASE"],
    token=os.environ["INFLUXDB3_AUTH_TOKEN"],
)

record = (
    "weather,site=hn-01,sensor=th-07 "
    "temperature_c=26.7,humidity_pct=74.2 1704067200"
)

try:
    client.write(record=record, write_precision="s")
finally:
    client.close()
~~~

Client v3 mặc định ghi **synchronous** nếu không cấu hình write options; chế độ này dễ xác nhận lỗi ngay nhưng mỗi lần write có thể chờ phản hồi. Với workload lớn, cấu hình batch options, retry và callbacks theo tài liệu client v3. Đừng bê nguyên ví dụ SDK v2 sang 3 Core rồi mặc định mọi query/write behavior giống nhau; dùng client v3 native cho tích hợp mới.

### 7.3. JavaScript client cho OSS 2.x

SDK Node.js **@influxdata/influxdb-client** tạo Point và buffer các điểm trước khi gửi:

~~~javascript
import { InfluxDB, Point } from "@influxdata/influxdb-client";

const client = new InfluxDB({
  url: process.env.INFLUX_URL,
  token: process.env.INFLUX_TOKEN
});

const writeApi = client.getWriteApi(
  process.env.INFLUX_ORG,
  process.env.INFLUX_BUCKET
);

const point = new Point("weather")
  .tag("site", "hn-01")
  .tag("sensor", "th-07")
  .floatField("temperature_c", 26.7)
  .floatField("humidity_pct", 74.2);

writeApi.writePoint(point);

try {
  await writeApi.close();
  console.log("Write buffer flushed");
} catch (error) {
  console.error("Write failed", error);
  throw error;
}
~~~

**writePoint()** đưa điểm vào writer buffer; **close()** flush các điểm đang chờ và kết thúc writer. Không kết thúc process ngay sau writePoint() mà chưa chờ flush. Trong service dài hạn, tạo một writer dùng chung phù hợp lifecycle thay vì tạo một client cho từng event.

### 7.4. Khi nào SDK không phải lựa chọn tốt?

- Nếu ứng dụng chỉ chuyển tiếp CPU/RAM hoặc nhiều nguồn hệ thống, Telegraf thường ít code và dễ quản lý hơn.
- Nếu chỉ import một file một lần, CLI có thể đơn giản và dễ audit hơn viết một chương trình.
- Nếu runtime không có SDK phù hợp hoặc cần điều khiển trực tiếp headers/partial writes, HTTP API cho phép kiểm soát rõ hơn.
- Nếu chọn SDK, phải xác minh **phiên bản thư viện, phiên bản server, batching, close/flush và retry semantics** trước khi triển khai.

Tài liệu: [Python client OSS 2.x](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/python/), [JavaScript client OSS 2.x](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/nodejs/write/), [InfluxDB 3 Python client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/python/), [InfluxDB 3 client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/).

## 8. Telegraf: khi cần agent thu thập và chuyển tiếp liên tục

Telegraf là agent theo plugin. Một cấu hình thường có:

- **Input:** lấy metric từ CPU, memory, disk, MQTT, HTTP, SNMP, database hoặc listener.
- **Processor:** đổi tên, lọc, chuyển đổi field/tag, chuẩn hóa metric.
- **Aggregator:** gom metric theo cửa sổ hoặc phép tính phù hợp.
- **Output:** ghi đến InfluxDB hoặc một hệ thống đích khác.

Telegraf phù hợp với host/VM/container và nguồn đã có plugin. Nó chạy như dịch vụ liên tục, quản lý cấu hình, buffer, flush và retry. Telegraf **không thay thế logic event nghiệp vụ** của ứng dụng; một sự kiện đơn hàng hoặc thanh toán thường nên được phát từ ứng dụng/queue bằng SDK/API để giữ ngữ nghĩa và xử lý lỗi ở nơi phát sinh.

### 8.1. Telegraf ghi vào InfluxDB 1.x

Ví dụ input CPU và output v1:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "ops_metrics"
  username = "$INFLUX_USER"
  password = "$INFLUX_PASSWORD"
~~~

Output plugin v1 là **outputs.influxdb**, dùng database và tùy cấu hình có retention policy. Với môi trường có TLS, dùng HTTPS và xác minh chứng thư. Không dùng tài khoản admin database cho agent chỉ cần ghi.

### 8.2. Telegraf ghi vào InfluxDB OSS 2.x

Chỉ thay output thành **influxdb_v2**, đồng thời xác định org/bucket:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "training"
  bucket = "ops_metrics"
  content_encoding = "gzip"
~~~

Token nên chỉ có quyền ghi bucket **ops_metrics**. Cấu hình **content_encoding = "gzip"** có thể giảm băng thông khi payload đủ lớn; đo trước/sau vì nén cũng tiêu thụ CPU.

### 8.3. Telegraf ghi vào InfluxDB 3 Core

Plugin **outputs.influxdb_v3** yêu cầu **Telegraf 1.38.0 trở lên** và dùng native API của 3 Core:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUXDB3_AUTH_TOKEN"
  database = "ops_metrics"
~~~

Với Telegraf cũ hơn hoặc cấu hình đã dùng cho v1/v2, có thể sử dụng **outputs.influxdb** hoặc **outputs.influxdb_v2** qua API compatibility của 3 Core nếu phù hợp. Khi phát triển mới, ưu tiên plugin v3 native và xác minh version/plugin trước khi rollout.

### 8.4. Kiểm tra agent trước khi chạy liên tục

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

- **--test:** chạy input để in metric kiểm tra ra stdout; không gửi dữ liệu qua output.
- **--once:** thực hiện một lượt input và output, hữu ích để xác nhận đường ghi.
- **Chạy service bình thường:** giữ Telegraf hoạt động liên tục qua service manager/container orchestrator và theo dõi log, buffer, write errors.

Nếu --test không có metric, điều tra input/plugin/credential nguồn trước. Nếu --test có metric nhưng --once không ghi, điều tra output, endpoint, token, quyền, bucket/database và lỗi HTTP. Không lấy việc tiến trình Telegraf còn sống làm bằng chứng dữ liệu đã tới InfluxDB.

Tài liệu: [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/output-plugins/), [Telegraf ghi vào InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/), [Cấu hình output v3](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).

## 9. Batch, precision và nén: ba quyết định ảnh hưởng hiệu năng

### 9.1. Batch nhiều điểm thay vì một request mỗi điểm

Mỗi request có chi phí HTTP, auth, parse và network. Nếu có thể, gom nhiều dòng line protocol thành một batch:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7 1704067200
weather,site=hn-01,sensor=th-08 temperature_c=27.1 1704067200
weather,site=hn-01,sensor=th-07 temperature_c=26.8 1704067210
weather,site=hn-01,sensor=th-08 temperature_c=27.0 1704067210
~~~

Mỗi dòng là một point; newline phân cách các point. Khuyến nghị tài liệu:

| Sản phẩm | Batch tham khảo | Ghi chú |
| --- | --- | --- |
| InfluxDB 1.x/OSS 2.x | Khoảng **5.000 lines** cho batch tối ưu tham khảo | Chia batch và benchmark theo kích thước payload, latency và máy chủ. |
| InfluxDB 3 Core | **10.000 lines hoặc 10 MB**, chạm ngưỡng nào trước thì flush | Đây là hướng dẫn tối ưu ghi của 3 Core; payload lớn hơn cần kiểm tra giới hạn request. |

Không có kích thước duy nhất phù hợp mọi hệ thống. Batch quá nhỏ tăng overhead; batch quá lớn tăng bộ nhớ, độ trễ, khả năng timeout và phạm vi dữ liệu bị ảnh hưởng khi một dòng lỗi. Chọn batch theo **số dòng và số byte**, không chỉ số record trong object.

### 9.2. Chọn precision thô nhất vẫn đáp ứng nghiệp vụ

Nếu cảm biến chỉ đo mỗi giây, không cần gửi timestamp nanosecond. Dùng precision **s** giảm kích thước timestamp và tránh diễn giải sai:

| API | Giá trị precision phổ biến |
| --- | --- |
| 1.x /write | ns mặc định; s, ms, u, m, h tùy endpoint |
| 2.x /api/v2/write | ns mặc định; s, ms, us, ns |
| 3 Core /api/v3/write_lp | auto mặc định; second, millisecond, microsecond, nanosecond |
| 3 Core CLI | ns, us, ms, s |

Trong 3 Core, auto precision suy đoán theo độ lớn timestamp; nó tiện khi dùng CLI nhưng không thay thế một hợp đồng timestamp rõ ràng giữa producer và server. Với hệ thống tích hợp lâu dài, đặt precision tường minh.

### 9.3. Gzip và thứ tự tag

HTTP API có thể nén body bằng gzip và gửi header **Content-Encoding: gzip**. Telegraf/client libraries cũng có tùy chọn nén. Nén hữu ích khi payload lớn và mạng là nút thắt; đo CPU nén và latency thực tế.

Với TSM 1.x/2.x, tài liệu tối ưu ghi khuyến nghị sắp xếp tag keys theo thứ tự từ điển. Với **InfluxDB 3 Core**, lần ghi đầu tiên quyết định thứ tự cột vật lý của table; sắp xếp tags theo **thứ tự ưu tiên query** trước lần ghi đầu, vì thứ tự cột không đổi bằng cách gửi lại dữ liệu. Đây là hành vi riêng 3 Core, không áp nguyên xi cho 1.x/2.x.

Tài liệu: [Tối ưu write OSS 2.x](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/), [Tối ưu write 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).

## 10. Retry, partial write và bảo đảm giao nhận

Không phải lỗi ghi nào cũng nên retry. Hãy phân loại theo nguyên nhân:

| Tình trạng | Hành động phù hợp | Vì sao |
| --- | --- | --- |
| Timeout/mất kết nối | Retry có giới hạn với exponential backoff và jitter; giữ batch trong queue | Request có thể đã tới server nhưng response bị mất; gửi lại phải tính đến điểm trùng. |
| HTTP 429 hoặc quá tải tạm thời | Giảm tốc độ, tôn trọng Retry-After nếu có, backoff | Retry dồn dập làm tăng nghẽn. |
| HTTP 5xx | Retry có giới hạn, ghi log và theo dõi queue | Có thể là lỗi server tạm thời. |
| HTTP 400 do cú pháp/type | Không retry nguyên payload; sửa hoặc cách ly dòng lỗi | Gửi lại cùng dữ liệu sai không làm lỗi biến mất. |
| HTTP 401/403 | Sửa token, quyền hoặc auth | Retry liên tục chỉ tạo thêm tải và log. |
| HTTP 404 | Kiểm tra database/bucket, URL và mapping | Có thể đang ghi sai đích hoặc đích chưa tồn tại. |
| HTTP 413 | Chia batch nhỏ hơn hoặc giảm payload | Request vượt giới hạn kích thước. |
| HTTP 422 trên 3 Core | Kiểm tra giới hạn schema như số database/table/column/tag/field | Giảm batch không tự sửa một giới hạn schema đã chạm. |

### 10.1. Partial write cần xử lý khác theo endpoint

Trên **InfluxDB 3 Core native /api/v3/write_lp**, mặc định **accept_partial=true**: một số dòng hợp lệ có thể đã được ghi trong khi dòng lỗi bị từ chối; response 400 có thể chứa danh sách dòng lỗi. Nếu ứng dụng chỉ retry toàn batch, các dòng đã thành công có thể được gửi lại. Hãy parse body và chỉ xử lý các dòng bị từ chối, hoặc đặt **accept_partial=false** khi muốn cả batch được chấp nhận hoặc bị từ chối cùng nhau.

Trên **InfluxDB 3 Core /api/v2/write compatibility endpoint**, partial writes không được hỗ trợ theo cùng cách: một dòng lỗi có thể làm toàn bộ batch bị từ chối. Không giả định hai endpoint có cùng semantics chỉ vì đều nhận line protocol.

Với OSS 1.x/2.x, nếu batch có lỗi, đọc response body/status để tìm dòng lỗi; không lặp vô hạn một batch sai. Nếu yêu cầu kiểm toán cao, lưu payload gốc, response và danh sách dòng đã xử lý để đối soát.

### 10.2. Timeout không đồng nghĩa write thất bại

Một request có thể đã được server nhận và ghi nhưng client mất kết nối trước khi nhận response. Vì vậy, retry phải có **quy tắc idempotency**:

- Với metrics định kỳ, giữ nguyên timestamp, tags và fields khi retry cùng một phép đo; không tạo timestamp mới mỗi lần thử.
- Với event, cần định danh sự kiện và chính sách chống trùng phù hợp. InfluxDB xác định điểm dựa trên measurement/table, tag set và timestamp; hai event cùng identity có thể bị gộp thành một điểm.
- Không giả định HTTP API hoặc SDK tự cung cấp exactly-once cho nghiệp vụ. Nếu cần đối soát event bền vững, dùng queue/outbox có lưu trạng thái và khóa idempotency ở tầng producer.

**Trên 3 Core**, khi ghi trùng identity với giá trị field xung đột, không dựa vào giả định last-write-wins. Cần tránh thiết kế retry tạo hai nội dung khác nhau cho cùng một điểm. 

### 10.3. Queue, backpressure và shutdown

Đối với luồng liên tục, xác định:

1. Buffer nằm ở đâu: SDK memory, Telegraf memory buffer, disk queue của hệ trung gian hay message broker.
2. Dung lượng tối đa và hành vi khi đầy: block producer, drop oldest/newest, ghi ra disk hay fail fast.
3. Retry tối đa, thời gian giữ batch, dead-letter hoặc nơi lưu payload lỗi.
4. Khi shutdown, writer có flush không; service có chờ close/flush hoàn tất trước khi thoát không.

Telegraf và SDK có cơ chế buffer/retry riêng, nhưng chúng không thay thế queue bền vững nếu yêu cầu mất dữ liệu gần bằng 0 khi host/process bị tắt đột ngột.

### 10.4. Lưu ý no_sync trên 3 Core

Mặc định native write API 3 Core chờ WAL được persist theo hành vi mặc định trước khi acknowledge. **no_sync=true** giảm độ trễ phản hồi bằng cách không đợi WAL sync hoàn tất; điều đó tăng rủi ro mất dữ liệu khi process/server gặp sự cố trước khi dữ liệu được persist. Không bật chỉ vì muốn benchmark nhanh. Đo cả throughput, latency và độ bền dữ liệu sau restart.

Tài liệu: [Troubleshoot writes 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/), [v3 write partial behavior](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).

## 11. Bảo mật đường ghi

| Kiểm soát | Cách áp dụng | Điều cần tránh |
| --- | --- | --- |
| Token/quyền | Tạo token chỉ có quyền write vào bucket/database cần thiết | Dùng admin token cho mọi Telegraf hoặc ứng dụng |
| Lưu secret | Secret manager, biến môi trường hoặc secret store của Telegraf/SDK | Commit token vào Git, log, notebook hoặc file mẫu |
| TLS | Dùng HTTPS và kiểm tra certificate khi qua mạng | Tắt xác minh TLS trong production để chữa lỗi chứng thư |
| Phân vùng mạng | Chỉ mở write endpoint cho nguồn được phép | Public endpoint không giới hạn, không rate limit |
| Rotation | Có lịch thay token và cập nhật agent/client an toàn | Chờ token lộ mới thay, hoặc ghi đè bí mật mà không có kế hoạch |
| Audit | Ghi lại producer, đích, version, status và số điểm; không ghi secret | Log toàn bộ Authorization header hoặc token |

**Token write-only** thường đủ cho Telegraf/sensor. Producer không cần quyền query lịch sử hay thay đổi retention chỉ để ghi. Nếu cần readback, cấp quyền đọc riêng cho thành phần kiểm tra thay vì mở rộng token ghi.

## 12. Kiểm chứng sau ghi: response thành công chưa phải toàn bộ bài kiểm tra

Một quy trình ghi đúng cần ba lớp bằng chứng:

1. **Transport acknowledgment:** HTTP 204/CLI exit code/SDK callback xác nhận request được chấp nhận theo semantics của endpoint.
2. **Ingest evidence:** response body không báo partial write, log không còn batch lỗi, queue không tăng liên tục.
3. **Data readback:** query đúng database/bucket, measurement/table, tag, field và time range để thấy điểm vừa gửi.

Ví dụ checklist readback:

| Câu hỏi | Cách kiểm |
| --- | --- |
| Có ghi đúng đích? | Xác nhận database/RP (1.x), org/bucket (2.x), database (3 Core). |
| Có đúng timestamp? | Query một cửa sổ ngắn quanh event time và đối chiếu precision/timezone. |
| Có đủ điểm? | So số dòng gửi, số dòng accepted, rejected lines và count đọc lại. |
| Có đúng field type? | Query raw, kiểm tra numeric/string/boolean không bị đổi. |
| Có bị ghi trùng? | Đối chiếu identity measurement + tag set + timestamp và event IDs từ nguồn. |
| Có đang nghẽn? | Theo dõi write latency, retry count, buffer/queue depth và lỗi theo status code. |

**Khác biệt về acknowledge:** OSS 2.x self-hosted xử lý write đồng bộ và trả 2xx khi các điểm đã được ghi; một số InfluxDB Cloud có queue và eventual consistency. Native v3 API mặc định chờ WAL persistence theo cơ chế của endpoint; no_sync thay đổi điều này. Vì vậy, readback nên được chạy theo chính sách phù hợp sản phẩm, không kết luận lỗi chỉ vì Cloud chưa query thấy ngay sau response.

## 13. Chọn phương thức qua năm tình huống

| Tình huống | Lựa chọn ưu tiên | Lý do và thiết kế cần kèm |
| --- | --- | --- |
| Thu CPU/RAM/disk của 300 VM mỗi 10 giây | **Telegraf** | Input plugins có sẵn, agent chạy định kỳ, output batch và buffer. |
| Backend phát sinh event thanh toán hoặc trạng thái đơn hàng | **SDK hoặc HTTP API từ outbox/worker** | Gắn event time và ID nguồn, xử lý retry/đối soát trong luồng nghiệp vụ. |
| Serverless function nhận webhook và ghi một event nhỏ | **HTTP API** | Không cần cài agent; dùng token tối thiểu, timeout, retry bounded và idempotency key ở producer. |
| Nạp CSV/line protocol lịch sử vài triệu dòng | **CLI hoặc chương trình SDK/API có batch** | Dễ chia file, rate-limit, lưu lỗi và kiểm tra số dòng import. |
| Gateway cảm biến chỉ xuất MQTT/Modbus/HTTP metrics | **Telegraf nếu có plugin phù hợp** | Giảm code adapter; kiểm tra chất lượng input và output, giám sát agent. |

### 13.1. Cây quyết định

~~~mermaid
flowchart TD
  A["Bạn cần ghi dữ liệu vào InfluxDB"] --> B{"Nguồn là host/service cần thu thập định kỳ?"}
  B -- "Có" --> C{"Telegraf có input plugin phù hợp?"}
  C -- "Có" --> T["Telegraf"]
  C -- "Không" --> D{"Ứng dụng tự phát sinh event?"}
  B -- "Không" --> D
  D -- "Có" --> E{"Có SDK phù hợp với phiên bản?"}
  E -- "Có" --> S["SDK + batch/close/retry"]
  E -- "Không" --> H["HTTP API + queue/retry"]
  D -- "Không, import/backfill" --> K["CLI hoặc batch importer"]
  T --> V["Readback và giám sát"]
  S --> V
  H --> V
  K --> V
~~~

Không nhất thiết chỉ có một lựa chọn. Một kiến trúc có thể dùng Telegraf để thu host metrics, SDK cho event của ứng dụng, HTTP API cho gateway và CLI cho backfill; điều quan trọng là từng đường ghi có **owner, token, buffer, retry và readback**.

## 14. Lab: cùng một payload qua nhiều phương thức

Mục tiêu lab là chứng minh **cùng payload, cùng đích, cùng precision** có thể được gửi bằng những công cụ khác nhau. Dùng môi trường thử riêng, database/bucket **ingest_lab**, token write-only, và timestamp gần hiện tại. Không chạy vào database production.

### Bước 1. Chuẩn bị line protocol

Tạo file **weather.lp** với hai dòng:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800
weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644810
~~~

Các timestamp trên chỉ là ví dụ giây Unix; hãy thay bằng hai mốc gần thời điểm lab nếu dữ liệu có retention ngắn. Không đổi timestamp giữa các lần thử, nếu không so sánh số điểm sẽ bị sai. Chọn **precision=s** ở tất cả lệnh.

### Bước 2. Ghi bằng CLI OSS 2.x

~~~bash
influx write \
  --org training \
  --bucket ingest_lab \
  --precision s \
  --format lp \
  --file ./weather.lp
~~~

Đối chiếu token/host được cấu hình cho CLI; nếu command báo lỗi, lưu status và message trước khi thử lại.

### Bước 3. Ghi bằng HTTP API 2.x

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=ingest_lab&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @weather.lp
~~~

Nếu chạy cả bước 2 và 3 vào cùng bucket với timestamp/tag/measurement giống nhau, đây là **ghi trùng cùng identity**, không phải hai bản sao độc lập để đếm. Để so sánh từng phương thức, hãy dùng bucket lab riêng cho mỗi lần thử hoặc xóa/tạo lại môi trường lab theo quy trình an toàn; không kết luận từ COUNT sau khi gửi lặp.

### Bước 4. Chạy Telegraf một lần

Với input CPU và output v2 đã cấu hình vào bucket **ingest_lab**, chạy:

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

Ghi lại metric mà --test in ra và xác nhận --once tạo dữ liệu ở đúng bucket. Đây là bài thử agent, không phải payload weather.lp; so sánh mục tiêu của từng phương thức, không yêu cầu Telegraf tự đọc file weather.lp nếu chưa cấu hình input file phù hợp.

### Bước 5. Readback và đối chiếu

Trên OSS 2.x, dùng Flux để đọc dữ liệu lab trong khoảng thời gian chứa hai điểm:

~~~flux
from(bucket: "ingest_lab")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "weather" and
    r._field == "temperature_c"
  )
  |> keep(columns: ["_time", "site", "sensor", "_value"])
  |> sort(columns: ["_time"])
~~~

Kỳ vọng hai dòng nhiệt độ 26.7 và 27.1, đúng sensor và timestamp. Nếu Telegraf cũng ghi CPU vào cùng bucket, nó sẽ xuất hiện ở measurement khác; filter weather ở trên giữ riêng payload của lab.

### Bước 6. Thử lỗi có kiểm soát

Trong bucket/measurement lab khác, gửi một dòng field type xung đột hoặc token không đủ quyền; ghi lại response và phân loại:

- 400: payload/schema không hợp lệ; đọc body, sửa dòng lỗi.
- 401/403: credential hoặc permission.
- 413: batch quá lớn; giảm kích thước.
- Timeout: chưa biết server đã nhận chưa; dùng readback/idempotency trước khi retry.

Không thử payload lỗi trên table đang dùng trong production, và không dùng token admin để làm bài lab quyền.

## 15. Chẩn đoán nhanh theo dấu hiệu

| Triệu chứng | Nơi kiểm tra đầu tiên | Hành động tiếp |
| --- | --- | --- |
| 204 nhưng query rỗng | Database/bucket, time precision, retention, time range | Query raw gần thời gian ghi, xác nhận đúng org/database. |
| 400 | Body và rejected line | Sửa line protocol/type; với v3 native xem có partial write không. |
| 401/403 | Token, auth scheme, permission | Dùng đúng Token/Bearer/Basic theo endpoint và cấp quyền tối thiểu. |
| 404 | Database/bucket/endpoint | Xác nhận resource tồn tại và URL đúng phiên bản. |
| 413 | Kích thước request | Chia batch nhỏ hơn, gzip nếu phù hợp. |
| 422 trên 3 Core | Schema limits | Kiểm tra số database/table/column/tag/field và giới hạn cấu hình. |
| Telegraf --test có metric nhưng DB không có | Output plugin, URL, token, org/bucket/database | Chạy --once, xem log và write errors. |
| Queue/buffer tăng liên tục | Ingest rate, network, server latency, retry storm | Hạ tốc độ, tăng batch hợp lý, xử lý backpressure; không chỉ tăng buffer vô hạn. |
| Dữ liệu trùng hoặc thiếu event | Timestamp, tag set, retry, identity | Kiểm tra idempotency và chính sách event ID ở producer. |
| Ghi rất chậm | Batch, compression, precision, network, server capacity | Đo latency/throughput, tăng batch có kiểm soát, benchmark lại. |

## 16. Checklist chọn và đưa đường ghi vào production

- [ ] Đã xác định producer và chọn HTTP API, CLI, SDK hoặc Telegraf theo vai trò của nó.
- [ ] Đã xác định chính xác sản phẩm/phiên bản InfluxDB và endpoint tương ứng.
- [ ] Đích ghi database/RP hoặc organization/bucket/database đúng và có retention phù hợp.
- [ ] Token/user có quyền ghi tối thiểu; secret không nằm trong source/log.
- [ ] Timestamp là event time phù hợp, timezone UTC và precision đã được chỉ định.
- [ ] Payload line protocol hoặc Point object được kiểm tra kiểu dữ liệu và newline/escape.
- [ ] Có batch size, flush interval, giới hạn request bytes và compression phù hợp.
- [ ] Có timeout, retry/backoff/jitter, queue, backpressure và quy tắc khi queue đầy.
- [ ] Có xử lý riêng 400/401/403/404/413/422/429/5xx; không retry mù payload lỗi.
- [ ] Hiểu partial write của endpoint 3 Core và trade-off của no_sync.
- [ ] Có readback, count/expected count, log rejected rows và metrics cho đường ghi.
- [ ] Khi shutdown, SDK/Telegraf được flush/close theo đúng lifecycle.
- [ ] Đã thử mất mạng, token sai, payload lỗi, timeout và phục hồi trong môi trường lab.

## 17. Tài liệu tham khảo theo phiên bản

- [InfluxDB 1.x Write API](https://docs.influxdata.com/influxdb/v1/api/write/): endpoint /write, database, retention policy, precision và response codes.
- [InfluxDB OSS 2.x Write API](https://docs.influxdata.com/influxdb/v2/api/write/): endpoint /api/v2/write, org, bucket, token và phản hồi.
- [InfluxDB OSS 2.x influx write](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/write/): ghi line protocol/CSV qua CLI và file/stdin.
- [InfluxDB OSS 2.x Python client](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/python/): Point, WriteApi, synchronous và batching.
- [InfluxDB 3 Core chọn write API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/): khi nào dùng native v3 và khi nào dùng endpoint tương thích v1/v2.
- [InfluxDB 3 Core v3 write_lp](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): precision, accept_partial, no_sync và phản hồi.
- [InfluxDB 3 Core CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/): ghi từ string/file/stdin.
- [InfluxDB 3 Core Python client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/python/): client native, synchronous và batch options.
- [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/output-plugins/): outputs.influxdb, influxdb_v2 và influxdb_v3.
- [Telegraf với InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/): yêu cầu Telegraf 1.38+ cho output v3 native và compatibility plugins.

**Kết quả cuối bài:** người học chọn được đường ghi phù hợp với producer, biết endpoint/SDK/plugin của phiên bản đang chạy, có batch và xử lý lỗi rõ ràng, đồng thời chứng minh được dữ liệu đã đến đúng nơi bằng readback. Một response thành công là tín hiệu cần thiết; một luồng ghi production còn cần queue, retry, bảo mật và giám sát để dữ liệu không âm thầm thất lạc.
