# Nén payload, tái sử dụng kết nối và cấu hình timeout khi ghi InfluxDB

> **Chương:** Ghi dữ liệu  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Tối ưu đường ghi HTTP từ ứng dụng hoặc Telegraf tới InfluxDB bằng batching, gzip, tái sử dụng HTTP connection và timeout hợp lý. Ví dụ phân biệt InfluxDB 1.x, 2.x và 3 Core; không coi endpoint, client hay mặc định của các thế hệ là giống nhau.

## 1. Vì sao đường ghi cần được tối ưu?

Một hệ thống có 2.000 cảm biến gửi một point mỗi giây. Nếu mỗi point tạo một HTTP request riêng, server phải xử lý rất nhiều request nhỏ. Mỗi request có thể phát sinh chi phí DNS/TCP/TLS, header, xác thực, parse line protocol và phản hồi. Nếu client mở kết nối mới liên tục, CPU và độ trễ handshake tăng. Nếu timeout quá ngắn, client có thể bỏ request trong khi server vẫn đang xử lý ghi.

Một đường ghi hiệu quả thường có dạng:

```mermaid
flowchart LR
    S["Sensor / ứng dụng"] --> Q["Buffer phía client"]
    Q --> B["Gom nhiều dòng thành batch"]
    B --> G["Gzip payload (nếu có lợi)"]
    G --> H["HTTP client + connection pool"]
    H --> I["InfluxDB write API"]
    I --> W["Parse + WAL / storage"]
    W --> R["HTTP response"]
    R --> M["Metrics: latency, bytes, retries, errors"]
```

Ba kỹ thuật chính hỗ trợ lẫn nhau:

- **Batching** giảm số request và chi phí HTTP trên mỗi point.
- **Gzip** giảm số byte truyền qua mạng, đổi lại tốn CPU nén/giải nén.
- **Connection reuse** giảm số lần mở TCP/TLS và socket churn.

Timeout và retry bảo vệ đường ghi khi mạng/server chậm hoặc gián đoạn. Chúng phải được thiết kế cùng batch size và buffer; nếu không, hệ thống có thể retry dồn dập hoặc âm thầm mất metric.

## 2. Gzip: nén đúng phần HTTP request body

### 2.1. Cơ chế

Line protocol là văn bản có nhiều tên measurement, tag, field và dấu phân cách lặp lại. Khi một request chứa nhiều dòng, gzip thường nén tốt các chuỗi lặp như `site=hn_plant`, `device_id`, `temperature_c`.

Khi client nén body, request cần khai báo:

| Thành phần HTTP | Giá trị | Ý nghĩa |
|---|---|---|
| `Content-Type` | `text/plain; charset=utf-8` | Nội dung sau giải nén là line protocol |
| `Content-Encoding` | `gzip` | Request body đã nén gzip |
| `Authorization` | Token theo phiên bản | Xác thực request |
| Request body | Byte stream gzip | Không phải văn bản line protocol nguyên bản |

`Content-Encoding` mô tả cách mã hóa **request body**; `Content-Type` mô tả loại nội dung sau khi giải nén. Không đổi `Content-Type` thành `application/gzip` chỉ vì body đã nén. Cũng không nhầm `Accept-Encoding` (client muốn nhận response nén) với `Content-Encoding` (request body đang được gửi ở dạng gzip).

Gzip không thay đổi ý nghĩa measurement, tag, field hay timestamp. Server giải nén body rồi xử lý line protocol bình thường.

### 2.2. Endpoint theo thế hệ

| Phiên bản | Endpoint ghi phổ biến | Header nén |
|---|---|---|
| InfluxDB 1.x | `POST /write?db=...&precision=...` | `Content-Encoding: gzip` |
| InfluxDB 2.x OSS | `POST /api/v2/write?org=...&bucket=...&precision=...` | `Content-Encoding: gzip` |
| InfluxDB 3 Core | `POST /api/v3/write_lp?db=...&precision=...` | `Content-Encoding: gzip` |

InfluxDB 3 Core còn có các endpoint tương thích v1/v2 tùy bản và cấu hình; khi viết mới nên ưu tiên endpoint native `/api/v3/write_lp` theo tài liệu đúng phiên bản. Xác thực cũng khác: ví dụ 2.x dùng `Authorization: Token ...`; v3 Core dùng bearer database token theo hướng dẫn. Không đổi mỗi cổng rồi dùng nguyên request của thế hệ khác.

### 2.3. Ví dụ gzip cho InfluxDB 2.x

Tạo file payload nhiều dòng, sau đó nén cả batch:

```bash
cat > batch.lp <<'EOF'
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
environment,site=hn_plant,device_id=s09 temperature_c=27.8,humidity_pct=65.3 1735689600000000000
EOF

gzip -c batch.lp > batch.lp.gz

wc -c batch.lp batch.lp.gz
gzip -t batch.lp.gz
```

Gửi body gzip tới API v2:

```bash
# INFLUX_TOKEN được nạp từ secret manager hoặc môi trường an toàn.
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8086/api/v2/write?org=lab-org&bucket=telemetry_raw&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: gzip' \
  --header 'Accept: application/json' \
  --data-binary @batch.lp.gz
```

`--data-binary` gửi nguyên byte đã nén. Server nhận header gzip và giải nén. Response **204 No Content** biểu thị request ghi thành công trên API v2. Nếu thiếu `Content-Encoding: gzip`, server có thể đọc byte gzip như line protocol và trả lỗi parse.

Với InfluxDB 1.x, endpoint là `/write?db=...` và header gzip tương tự; database, retention policy và auth phải theo cấu hình 1.x đang chạy.

### 2.4. Gzip cho InfluxDB 3 Core

Endpoint native `/api/v3/write_lp` hỗ trợ gzip:

```bash
test -n "$INFLUXDB3_TOKEN"
gzip -c batch.lp > batch.lp.gz

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=factory&precision=nanosecond' \
  --header "Authorization: Bearer $INFLUXDB3_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: gzip' \
  --data-binary @batch.lp.gz
```

Ví dụ dùng timestamp nanosecond nên ghi rõ `precision=nanosecond`. InfluxDB 3 Core có thể tự nhận diện precision theo độ lớn timestamp khi bỏ tham số, nhưng ghi tường minh giúp pipeline tái lập. Với API v3, đọc response body và cấu hình partial write của đúng endpoint; không coi một batch có lỗi schema là thành công chỉ vì một phần dòng được chấp nhận.

### 2.5. Khi nào gzip có lợi?

Gzip thường hữu ích khi payload là text chưa nén, batch có nhiều dòng, mạng WAN/VPN tốn băng thông và CPU còn dư. Gzip có thể không đáng dùng khi batch rất nhỏ, thiết bị IoT yếu CPU/pin, CPU server đang bão hòa hoặc payload vốn đã nén.

Đo cả hai phía: byte trước/sau nén, CPU client/server, request latency p50/p95, throughput point/s và lỗi timeout. Tài liệu tối ưu ghi InfluxDB 2.x ghi nhận gzip có thể cải thiện hiệu năng đáng kể trong một số workload; đó không phải cam kết mọi môi trường đều nhanh hơn cùng một hệ số.

## 3. Batching: gom nhiều point vào một request

### 3.1. Vì sao batch hiệu quả?

Giả sử cần ghi 10.000 point:

- Gửi từng point tạo khoảng 10.000 HTTP request.
- Batch 1.000 dòng tạo khoảng 10 request.
- Batch 5.000 dòng tạo khoảng 2 request.

Batch giảm overhead header, auth, network round-trip và xử lý request. Hướng dẫn tối ưu ghi của InfluxDB OSS 2.x nêu **5.000 dòng line protocol mỗi batch** là điểm khởi đầu tối ưu. Đây là khuyến nghị benchmark, không phải giới hạn cứng hoặc giá trị đúng cho mọi payload.

### 3.2. Đo cả số dòng và số byte

Một batch 5.000 dòng ngắn có thể chỉ vài trăm KB; 5.000 dòng chứa nhiều tag/field string có thể lớn hơn nhiều. Theo dõi:

- Số dòng/metric trong mỗi request.
- Số byte trước nén và sau nén.
- Giới hạn body của InfluxDB, reverse proxy hoặc gateway.
- Thời gian parse/ghi và latency phản hồi.
- Bộ nhớ buffer khi nhiều batch chờ gửi.

Nếu API trả **413 Request Entity Too Large**, giảm số dòng hoặc byte mỗi batch; gzip không đảm bảo mọi proxy đều chấp nhận body không giới hạn. Nếu batch lớn gây timeout, thử chia nhỏ trước khi tăng timeout vô hạn.

### 3.3. Telegraf: metric_batch_size và flush_interval

Telegraf có buffer riêng cho từng output. Một output gửi tối đa `metric_batch_size` metrics mỗi lần flush; nếu đủ batch trước thời điểm flush thì có thể gửi sớm. `flush_interval` là khoảng thời gian tối đa giữa các lần flush. `metric_buffer_limit` là số metric chưa gửi tối đa mà output giữ trong buffer.

Ví dụ khởi đầu cho **Telegraf → InfluxDB 2.x**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 5000
  metric_buffer_limit = 20000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "lab-org"
  bucket = "telemetry_raw"

  content_encoding = "gzip"
  timeout = "15s"
  concurrent_writes = 1
```

- `metric_batch_size = 5000` là **số metric tối đa**, không nhất thiết đúng bằng 5.000 dòng line protocol trong mọi input/plugin; serializer có thể biểu diễn một metric thành nhiều field.
- `metric_buffer_limit = 20000` giữ chỗ cho metric chưa gửi; cần đặt đủ lớn so với batch và tính theo bộ nhớ/disk thực tế.
- `flush_interval = 10s` giới hạn thời gian chờ batch; flush quá thường xuyên tạo nhiều request nhỏ, quá thưa tăng độ trễ dữ liệu.
- `flush_jitter = 2s` phân tán thời điểm flush giữa nhiều agent để tránh dồn tải.
- `content_encoding = "gzip"` bật gzip cho request body.
- `timeout = "15s"` là timeout HTTP message của output plugin; điều chỉnh sau khi đo độ trễ thực tế.
- `concurrent_writes = 1` gửi tuần tự. Từ hai write đồng thời trở lên, thứ tự metric giữa các request không được bảo đảm.

Đây là cấu hình lab ban đầu, không phải thông số production chung. Plugin `outputs.influxdb_v2` có các tùy chọn `content_encoding`, `timeout`, `ping_timeout`, `read_idle_timeout` và `concurrent_writes`; kiểm tra tài liệu theo version Telegraf đang chạy.

### 3.4. Buffer, retry và nguy cơ mất dữ liệu

Khi write thất bại, Telegraf giữ batch trong output buffer và thử lại ở lần flush sau. Nếu buffer đầy, metric cũ nhất có thể bị loại để nhường chỗ cho metric mới. Buffer mặc định trong bộ nhớ sẽ mất khi Telegraf dừng. Một số bản hỗ trợ chiến lược buffer xuống disk/WAL; khi bật phải giám sát dung lượng thư mục buffer vì nó có thể làm đầy đĩa.

| Phản hồi | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| 204 | Request ghi thành công | Đánh dấu batch đã được chấp nhận |
| 400 | Line protocol, schema hoặc tham số sai | Sửa payload/schema, không retry nguyên batch vô hạn |
| 401/403 | Token/quyền truy cập sai | Sửa credential/permission |
| 413 | Body quá lớn | Chia batch, kiểm tra proxy/server limit |
| 429 hoặc 5xx | Rate limit/quá tải/sự cố tạm thời | Backoff và giới hạn concurrency |
| Lỗi kết nối/timeout | Không rõ server đã nhận batch chưa | Retry có kiểm soát và kiểm tra identity point |

Khi client timeout, không phải lúc nào cũng biết server đã ghi hay chưa: request có thể đã được xử lý nhưng response bị mất. Nếu retry, thiết kế measurement/tag/timestamp ổn định và hiểu semantics ghi trùng của InfluxDB. Tránh sinh timestamp mới mỗi lần retry nếu đó là cùng một phép đo.

## 4. Tái sử dụng kết nối HTTP

### 4.1. Connection reuse giảm chi phí nào?

Một kết nối HTTP qua TCP/TLS có thể được giữ mở và dùng cho nhiều request. Tái sử dụng giúp tránh lặp TCP handshake, TLS handshake, xác thực chứng thư, socket churn và chi phí CPU. Với HTTP/2, nhiều stream có thể dùng cùng kết nối nếu client, server và proxy thương lượng được giao thức đó; không giả định mọi endpoint đều chạy HTTP/2.

**Mẫu xấu:** mỗi point tạo một client/HTTP transport, gửi một request rồi hủy client.  
**Mẫu tốt:** tạo một client dùng lâu dài cho một server URL, ghi theo batch và đóng client khi service shutdown.

Không thêm `Connection: close` cho mọi request nếu mục tiêu là tái sử dụng. Không tăng số connection vô hạn; pool lớn và nhiều writer có thể làm server quá tải.

### 4.2. Go client InfluxDB 2.x: một Client cho mỗi server URL

Tài liệu Go client khuyến nghị **một instance Client cho mỗi server URL** để tái sử dụng HTTP connection. Ví dụ:

```go
package main

import (
    "net"
    "net/http"
    "time"

    influxdb2 "github.com/influxdata/influxdb-client-go/v2"
)

func newInfluxClient(url, token string) influxdb2.Client {
    transport := &http.Transport{
        DialContext: (&net.Dialer{
            Timeout:   5 * time.Second,
            KeepAlive: 30 * time.Second,
        }).DialContext,
        TLSHandshakeTimeout: 5 * time.Second,
        MaxIdleConns:        100,
        MaxIdleConnsPerHost: 20,
        IdleConnTimeout:     90 * time.Second,
    }

    httpClient := &http.Client{
        Transport: transport,
        Timeout:   30 * time.Second,
    }

    return influxdb2.NewClientWithOptions(
        url,
        token,
        influxdb2.DefaultOptions().
            SetUseGZip(true).
            SetHTTPClient(httpClient),
    )
}
```

Trong ứng dụng thật, gọi `newInfluxClient` một lần khi khởi động, giữ client để dùng cho nhiều batch; không gọi lại trong vòng lặp từng point. `MaxIdleConns` và `MaxIdleConnsPerHost` giới hạn connection idle trong pool, không phải số worker ghi. `IdleConnTimeout` quyết định thời gian client giữ kết nối idle; cần phối hợp với idle timeout của server/proxy.

`http.Client.Timeout` là giới hạn toàn bộ HTTP round trip (kết nối, redirect và đọc response); `DialContext` và `TLSHandshakeTimeout` giới hạn các giai đoạn riêng. Khi shutdown, flush write buffer và đóng client để hoàn tất tài nguyên nền. Nếu dùng asynchronous WriteAPI, gọi `Flush()` khi cần đẩy batch còn tồn và `Close()` theo hướng dẫn thư viện.

Không sao chép cấu hình TLS bỏ qua kiểm tra chứng thư. Ví dụ trên giữ xác minh TLS mặc định; trong production, cài CA/certificate hợp lệ thay vì `InsecureSkipVerify=true`.

### 4.3. Giới hạn concurrency

Bắt đầu với một client, một writer và batch hợp lý; đo queue depth, p95 write latency, số connection, CPU và retry. Chỉ tăng concurrency nếu server còn headroom và throughput thực sự tăng. Nếu p95 latency và retry cùng tăng, giảm concurrency.

Telegraf `concurrent_writes` lớn hơn 1 có thể tăng throughput, nhưng tài liệu plugin cảnh báo thứ tự ghi giữa các request không được bảo đảm. Nếu thứ tự sự kiện quan trọng, dùng tuần tự hoặc thiết kế sequence/timestamp rõ ràng.

## 5. Cấu hình timeout theo đúng tầng

Timeout không phải một con số duy nhất. Một write có thể đi qua DNS, TCP connect, TLS handshake, gửi body, xử lý storage, gửi response và giữ connection idle. Cấu hình timeout sai tầng có thể không bảo vệ được điều bạn nghĩ.

### 5.1. Các loại timeout

| Loại | Phía cấu hình | Giới hạn | Hậu quả khi quá ngắn |
|---|---|---|---|
| DNS/connect | Client/network | Tìm địa chỉ và mở TCP | Không kết nối kịp |
| TLS handshake | Client | Hoàn tất bắt tay TLS | Lỗi thiết lập HTTPS |
| Request/HTTP | Client/Telegraf | Một HTTP message/round trip tùy thư viện | Client bỏ request trước khi nhận response |
| Context deadline | Ứng dụng | Một operation cụ thể | Operation bị hủy theo context |
| HTTP read-header | Server | Đọc request headers | Request gửi header quá chậm bị đóng |
| HTTP read | Server | Đọc toàn bộ request body | Batch lớn/mạng chậm bị timeout |
| Storage write | Server | Storage engine xử lý write request | Batch quá nặng/storage chậm bị timeout |
| HTTP write | Server | Ghi response về client | Response chậm bị cắt |
| HTTP idle | Server/client/proxy | Giữ connection không có request mới | Connection idle bị đóng, client cần reconnect |

**Client timeout và server storage timeout không tương đương.** Client timeout chỉ nói client không chờ thêm; nó không tự rollback một write đã tới server. HTTP write timeout của InfluxDB 2.x giới hạn thời gian ghi **response**, còn `storage-write-timeout` giới hạn thời gian storage engine xử lý write request.

### 5.2. Timeout ở Telegraf InfluxDB v2 output

Plugin có `timeout` cho HTTP messages. `ping_timeout` và `read_idle_timeout` điều khiển timeout HTTP/2 client. Tài liệu Telegraf khuyên chỉ cấu hình chúng khi gặp disconnect; gợi ý kiểm thử ping 15s và read-idle 30s trong tình huống đó. Bộ đếm read-idle bắt đầu sau lần write thành công gần nhất, không phải lúc batch kế tiếp bắt đầu.

Ví dụ:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.internal:8086"]
  token = "$INFLUX_TOKEN"
  organization = "factory"
  bucket = "telemetry_raw"

  timeout = "15s"
  content_encoding = "gzip"
  ping_timeout = "15s"
  read_idle_timeout = "30s"
  concurrent_writes = 1
```

Các giá trị ping/read-idle là gợi ý xử lý disconnect HTTP/2 của tài liệu plugin, không phải cấu hình bắt buộc. Nếu không có lỗi HTTP/2, để mặc định thường phù hợp hơn. `timeout` cần đủ dài cho batch lớn nhất và độ trễ mạng/server, nhưng phải hữu hạn.

### 5.3. Server timeout trong InfluxDB OSS 2.x

InfluxDB 2.x cho phép cấu hình HTTP timeout qua flag, environment variable hoặc config file. Một số mặc định tài liệu công bố:

| Cấu hình server 2.x | Mặc định tài liệu | Ý nghĩa |
|---|---:|---|
| `http-idle-timeout` | 3 phút | Giữ connection idle chờ request kế tiếp |
| `http-read-header-timeout` | 10 giây | Đọc request headers |
| `http-read-timeout` | 0 (không giới hạn) | Đọc toàn bộ request |
| `http-write-timeout` | 0 (không giới hạn) | Ghi response |
| `storage-write-timeout` | 10 giây | Storage engine xử lý write request |

Ví dụ TOML minh họa, cần benchmark trước khi áp dụng:

```toml
http-idle-timeout = "3m0s"
http-read-header-timeout = "10s"
http-read-timeout = "30s"
http-write-timeout = "30s"
storage-write-timeout = "10s"
```

Đây không phải cấu hình production chung. Batch gzip lớn hoặc mạng WAN có thể cần read timeout dài hơn; storage chậm cần điều tra storage write timeout, nhưng chỉ tăng timeout không giải quyết overload. Nếu request đi qua proxy buffering, phải đồng bộ timeout giữa proxy và InfluxDB. Sau khi thay đổi, kiểm tra runtime config, restart theo quy trình và xem log.

### 5.4. InfluxDB 1.x và 3 Core

InfluxDB 1.x có bộ cấu hình HTTP/storage riêng của dòng 1.x; không sao chép nguyên key `INFLUXD_HTTP_*` của 2.x nếu tài liệu phiên bản 1.x không xác nhận. InfluxDB 3 Core có cấu hình server và giới hạn riêng; tham khảo config reference 3 Core thay vì áp key timeout của TSM.

Phía client/Telegraf cũng cần kiểm tra plugin và version đang dùng. Tùy chọn `timeout` được hỗ trợ ở `outputs.influxdb_v2` không tự có cùng tên hoặc semantics ở `outputs.influxdb_v3`.

## 6. Chọn timeout theo batch và độ trễ đo được

1. Đo p50/p95/p99 thời gian hoàn tất write ở batch nhỏ, trung bình và lớn.
2. Đo riêng connect/TLS nếu ứng dụng thường mở connection mới; khi reuse tốt, các chi phí này chủ yếu xuất hiện lúc khởi tạo hoặc reconnect.
3. Đặt client request timeout lớn hơn p99 write latency bình thường với khoảng đệm có kiểm soát.
4. Đặt connect/TLS timeout ngắn hơn request timeout tổng để phát hiện lỗi mạng sớm.
5. Đặt server read/storage/response timeout theo đúng vai trò; đảm bảo proxy không đóng kết nối trước client.
6. Khi timeout, log batch ID, số dòng, payload byte, endpoint, thời gian và trạng thái; không log token hoặc dữ liệu nhạy cảm.

Ví dụ nếu p99 batch 2.000 dòng là 1,2 giây và p99 batch 5.000 dòng là 3,8 giây, timeout 1 giây sẽ thường xuyên hủy batch lớn. Timeout 10–15 giây có thể là điểm thử hợp lý trong lab, nhưng phải đo lại khi tải tăng và qua mạng thật. Nếu p99 tăng dần, tìm nguyên nhân CPU/disk/queue/cardinality/network thay vì liên tục kéo timeout dài hơn.

### 6.1. Deadline theo từng lần ghi trong Go

```go
ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()

err := writeAPI.WritePoint(ctx, point)
if err != nil {
    // Log metadata batch/request; không ghi token.
}
```

Đây là ví dụ cho API blocking có nhận context. Nếu dùng asynchronous WriteAPI, context có thể không được truyền vào từng `WritePoint` theo cách trên; hãy dùng đúng API của client version. Không tạo context 10 giây mới cho mỗi point nếu đang gom hàng nghìn point vào một batch async.

## 7. Retry và timeout: xử lý trạng thái không chắc chắn

### 7.1. Không phải lỗi nào cũng retry giống nhau

| Lỗi | Có retry? | Chiến lược |
|---|---|---|
| DNS/connect reset, lỗi trước khi gửi body | Thường có | Backoff + jitter, giới hạn số lần |
| 429 hoặc 5xx | Thường có | Backoff, tôn trọng Retry-After nếu có |
| 400 parse/type/schema conflict | Không retry nguyên payload | Sửa dòng lỗi/schema |
| 401/403 | Không retry liên tục | Sửa token/permission |
| 413 | Không gửi lại cùng batch | Chia nhỏ payload |
| Client timeout sau khi gửi body | Trạng thái không chắc chắn | Kiểm tra log/point identity; retry có kiểm soát |

Timeout có thể xảy ra sau khi server đã ghi nhưng trước khi response về client. Vì vậy retry có thể tạo request trùng. InfluxDB nhận diện point theo measurement/table, tag set và timestamp; hành vi ghi trùng còn phụ thuộc field và engine. Thiết kế timestamp ổn định cho một phép đo và kiểm tra semantics ghi trùng trước khi tự retry.

### 7.2. Backoff có jitter

Nếu hàng trăm agent cùng timeout và retry sau đúng một giây, server có thể nhận một đợt tải dồn. Exponential backoff cộng random jitter giúp phân tán retry:

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Ví dụ minh họa: base 1 giây, lần retry kế tiếp chọn ngẫu nhiên 0–2 giây; sau đó 0–4 giây; tăng đến max delay. Cần giới hạn thời gian retry tổng và giữ buffer phù hợp. Go client v2 có cơ chế retry cho asynchronous WriteAPI khi lỗi kết nối hoặc HTTP status từ 429 trở lên; Telegraf giữ batch thất bại trong output buffer để thử lại lần flush sau. Hành vi cụ thể tùy client/plugin version.

### 7.3. Không để retry làm mất dữ liệu âm thầm

Theo dõi tối thiểu:

- Batch được tạo, gửi, thành công, thất bại và retry.
- Byte trước/sau gzip.
- Buffer depth và số metric bị drop.
- Thời gian queue, connect, TLS, request/response.
- HTTP status và nhóm lỗi parse/auth/size/network/server.
- Số lần reconnect và connection pool exhaustion.

Nếu buffer đầy hoặc retry quá lâu, phải phát cảnh báo. Pipeline không báo lỗi nhưng âm thầm drop metric không phải pipeline đáng tin cậy.

## 8. Khác biệt quan trọng ở InfluxDB 3 Core

InfluxDB 3 Core hỗ trợ gzip trên `/api/v3/write_lp`. Telegraf output `influxdb_v3` nén request body gzip mặc định theo tài liệu tối ưu ghi của Core. Nếu dùng `outputs.influxdb_v2` để ghi vào InfluxDB 3 qua API tương thích, cấu hình `content_encoding = "gzip"` theo hướng dẫn của plugin và tài liệu v3.

Một số khác biệt của API v3:

- `accept_partial` quyết định batch có chấp nhận một phần dòng hợp lệ khi có dòng lỗi hay không; mặc định `/api/v3/write_lp` là true.
- `no_sync=false` (mặc định) xác nhận sau khi WAL persistence hoàn tất; `no_sync=true` trả lời sớm hơn nhưng giảm bảo đảm độ bền nếu crash trước khi persistence xong.
- Gzip chỉ ảnh hưởng truyền tải body, không thay đổi semantics xác nhận WAL hay partial write.
- Không bật `no_sync=true` chỉ để chữa timeout nếu chưa đánh giá rủi ro durability.

Nếu cần atomic all-or-nothing, chọn `accept_partial=false` theo tài liệu v3 và hiểu rằng một dòng sai có thể khiến cả batch bị từ chối. Không giả định mọi API/phiên bản đều có cùng hành vi partial write.

## 9. Đo hiệu quả trước và sau tối ưu

Chạy cùng một tập dữ liệu đại diện và so sánh:

| Thử nghiệm | Batch | Gzip | Connection | Mục tiêu |
|---|---:|---|---|---|
| A — baseline | 1 point/request hoặc batch nhỏ | Off | Mặc định client | Đo overhead ban đầu |
| B — batching | 1.000–5.000 dòng | Off | Reuse | Đo tác động giảm request |
| C — gzip | 1.000–5.000 dòng | On | Reuse | Đo giảm byte và CPU |
| D — concurrency | Batch như C | On | Reuse, 2–4 writer | Xem throughput có tăng không |
| E — stress | Tăng burst và số agent | On | Pool giới hạn | Tìm điểm bão hòa và hành vi retry |

Ghi lại throughput (points/s, lines/s, bytes/s), network byte trước/sau gzip, p50/p95/p99 request latency, CPU client/server, số connection/reconnect, retry, buffer depth và dropped metrics. Kiểm tra correctness bằng cách query số point đã ghi so với số point gửi.

Một cấu hình tốt không chỉ tăng points/s. Nó phải giữ p95 latency trong SLA, không làm CPU/network chạm trần, không khiến queue tăng liên tục và không mất metric khi server tạm gián đoạn.

## 10. Checklist chẩn đoán

| Triệu chứng | Khả năng cần kiểm tra | Hành động |
|---|---|---|
| Băng thông cao, CPU còn dư | Payload text chưa gzip | Bật gzip và đo byte giảm |
| CPU client tăng sau gzip | Batch nhỏ, thiết bị yếu hoặc nén quá thường | Gom batch, chỉ nén payload đủ lớn |
| Nhiều TCP/TLS handshake | Client bị tạo lại thường xuyên | Dùng client sống lâu, HTTP pool |
| Server/proxy đóng idle connection | Idle timeout không khớp | Căn chỉnh timeout, chấp nhận reconnect |
| 413 | Batch vượt giới hạn body | Chia batch theo dòng và byte |
| 400 sau gzip | Body không được nén hoặc thiếu header | Xác minh gzip file và Content-Encoding |
| Timeout ở batch lớn | Client timeout ngắn, server/storage chậm | Đo từng pha, giảm batch hoặc điều chỉnh timeout |
| Retry tăng đột ngột | Overload, mạng lỗi, timeout không khớp | Backoff+jitter, giảm concurrency, kiểm tra server |
| Batch thứ tự đảo | concurrent_writes > 1 | Giảm concurrency nếu cần thứ tự |
| Telegraf mất metric khi DB down | Buffer đầy hoặc memory buffer mất khi restart | Tăng buffer có kiểm soát, cân nhắc disk buffer |
| Dữ liệu trùng sau retry | Server có thể đã ghi trước khi client timeout | Timestamp/identity ổn định, kiểm tra semantics |

## 11. Bài thực hành: gzip và connection reuse với InfluxDB 2.x

Giả định InfluxDB OSS 2.x chạy tại `http://127.0.0.1:8086`, org `lab-org`, bucket `telemetry_raw` và có token write-only. Không thực hiện thay đổi trên production.

### Bước 1 — Tạo batch line protocol

```bash
cat > sensors.lp <<'EOF'
environment,site=hn,device_id=s01 temperature_c=28.1,humidity_pct=60.2 1735689600000000000
environment,site=hn,device_id=s02 temperature_c=28.4,humidity_pct=59.8 1735689600000000000
environment,site=hn,device_id=s03 temperature_c=28.8,humidity_pct=61.0 1735689600000000000
environment,site=hn,device_id=s04 temperature_c=29.0,humidity_pct=59.5 1735689600000000000
EOF

wc -c sensors.lp
gzip -c sensors.lp > sensors.lp.gz
wc -c sensors.lp.gz
gzip -t sensors.lp.gz
```

### Bước 2 — Gửi batch gzip

```bash
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8086/api/v2/write?org=lab-org&bucket=telemetry_raw&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: gzip' \
  --data-binary @sensors.lp.gz
```

API v2 thường trả 204 khi batch được chấp nhận. Dữ liệu mẫu có timestamp cố định ngày 2025-01-01; bucket lab phải có retention đủ dài và query dùng time range bao trùm ngày đó. Nếu bucket chỉ giữ vài ngày, thay timestamp bằng thời điểm mới trong khoảng retention và sửa query tương ứng.

### Bước 3 — Cấu hình Telegraf batch + gzip

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 5000
  metric_buffer_limit = 20000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "lab-org"
  bucket = "telemetry_raw"
  content_encoding = "gzip"
  timeout = "15s"
  concurrent_writes = 1
```

Chạy `telegraf --config /path/to/telegraf.conf --test` để xem metric input; sau đó chạy agent thật trong lab, xem log và query measurement `cpu` để xác nhận end-to-end. Chế độ `--test` không tự chứng minh output đã ghi thành công.

### Bước 4 — Ghi kết quả đo

| Chỉ số | Không nén | Gzip |
|---|---:|---:|
| Số point |  |  |
| Payload trước nén (byte) |  |  |
| Payload gửi qua mạng (byte) |  |  |
| CPU client (%) |  |  |
| CPU server (%) |  |  |
| Request p95 (ms) |  |  |
| Throughput (point/s) |  |  |
| Lỗi/retry |  |  |

Không điền số liệu giả định. Chạy lặp lại đủ lượt và ghi rõ cấu hình máy/mạng để so sánh.

### Bước 5 — Kiểm chứng connection reuse

Trong ứng dụng Go, tạo một client khi service khởi động, gửi nhiều batch qua cùng instance, rồi flush/close khi shutdown. Quan sát số connection và TLS handshake qua metrics hoặc trace phía client/proxy. Không khởi tạo client trong vòng lặp gửi point.

## 12. Câu hỏi tự kiểm tra

1. **Gzip có thay đổi cú pháp line protocol không?** Không, chỉ nén request body.
2. **Header nào đánh dấu body gzip?** `Content-Encoding: gzip`.
3. **Content-Type có phải đổi thành application/gzip?** Không; line protocol vẫn là `text/plain; charset=utf-8`.
4. **Vì sao batch trước khi gzip?** Nhiều dòng có chuỗi lặp giúp nén tốt và giảm request overhead.
5. **Batch 5.000 là giới hạn cứng?** Không, là điểm khởi đầu trong hướng dẫn tối ưu 2.x; cần đo payload và latency.
6. **metric_batch_size là số byte?** Không, nó đếm metrics; byte thực phụ thuộc schema/serializer.
7. **Vì sao không tạo Go client cho mỗi point?** Mất connection pool, tăng handshake và socket overhead.
8. **Client timeout hết hạn có chứng minh server chưa ghi?** Không; response có thể mất sau khi server xử lý.
9. **http-write-timeout của InfluxDB 2.x giới hạn gì?** Ghi response; khác storage-write-timeout xử lý write trong storage engine.
10. **Tăng concurrent_writes có bảo toàn thứ tự?** Không, từ hai write đồng thời trở lên thứ tự giữa request không bảo đảm.
11. **Gzip luôn nhanh hơn?** Không, giảm byte nhưng tốn CPU; phải benchmark.
12. **InfluxDB 3 Core có nhận gzip?** Có, endpoint /api/v3/write_lp hỗ trợ Content-Encoding gzip.

## 13. Tài liệu chính thức theo sản phẩm

- [InfluxDB OSS 2.x — Optimize writes: batch, gzip và precision](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
- [InfluxDB OSS 2.x — Write API và Content-Encoding](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — Server configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
- [Telegraf — InfluxDB v2 output plugin: timeout, gzip, HTTP/2 timeout, concurrent writes](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
- [Telegraf — Common plugin options: batch, flush và buffer](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).
- [Telegraf — Pipeline buffering và retry](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
- [InfluxDB Go client — Gzip, batching, retry và connection reuse](https://github.com/influxdata/influxdb-client-go).
- [InfluxDB 1.x — Write data và gzip](https://docs.influxdata.com/influxdb/v1/guides/write_data/).
- [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
- [InfluxDB 3 Core — Native write_lp API, gzip và write response](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).

**Ghi nhớ:** gom dữ liệu thành batch vừa đủ, nén gzip khi tiết kiệm băng thông lớn hơn chi phí CPU, dùng client/connection pool sống lâu và cấu hình timeout theo từng pha của đường ghi. Đo payload byte, request latency, connection, retry và buffer để chọn cấu hình. Khi client timeout, trạng thái ghi có thể chưa rõ; retry phải có backoff, quan sát được và phù hợp identity point để tránh mất hoặc ghi lặp dữ liệu.
