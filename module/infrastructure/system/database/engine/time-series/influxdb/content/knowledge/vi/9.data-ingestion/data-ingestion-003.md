# Gom lô theo số điểm, kích thước và khoảng thời gian

> **Chương:** Ghi dữ liệu  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; hiểu tags, fields, timestamp và các thế hệ InfluxDB; thu thập bằng Telegraf, lưu giữ, cảnh báo và tối ưu vận hành.

## 1. Vì sao không gửi từng point ngay khi vừa đo?

Một cụm máy chủ gửi 2.000 metrics mỗi giây. Nếu mỗi metric tạo một HTTP request riêng, hệ thống phải xử lý 2.000 lần bắt tay/kết nối, header, xác thực, lập lịch và phản hồi trong một giây. Phần chi phí cố định đó có thể lớn hơn chi phí lưu các số đo. **Batching (gom lô)** gom nhiều point thành một payload và gửi trong một request, giúp giảm overhead mạng và tận dụng thông lượng ghi.

Nhưng gom càng nhiều không phải lúc nào cũng tốt. Một batch quá nhỏ làm tăng số request; batch quá lớn tăng bộ nhớ, thời gian chờ dữ liệu, chi phí retry và rủi ro request bị từ chối vì payload lớn. Với metrics thời gian thực, chờ đủ 10.000 point có thể tạo độ trễ không chấp nhận được nếu nguồn chỉ gửi vài chục point mỗi giây.

Vì vậy, một pipeline ghi tốt thường dùng **ba ngưỡng độc lập**:

1. **Số point tối đa** trong một batch (count threshold).
2. **Kích thước payload tối đa** tính theo byte (byte threshold).
3. **Thời gian chờ tối đa** trước khi flush (time threshold).

Batch được gửi khi **bất kỳ ngưỡng nào đạt trước**. Cách làm này cân bằng thông lượng, kích thước request và độ trễ. Đây là chủ đề của bài: cách chọn ba ngưỡng, tính toán theo tốc độ ingest và vận hành buffer/retry. Bài không đi sâu vào ngữ pháp từng ký tự của Line Protocol; phần đó thuộc bài học riêng về Line Protocol.

```mermaid
flowchart TD
    A["Input: metrics / sensors / events"] --> B["Queue / buffer"]
    B --> C{"Đạt một ngưỡng?"}
    C -->|"Đủ N points"| D["Flush batch"]
    C -->|"Đủ B bytes"| D
    C -->|"Hết T giây"| D
    C -->|"Chưa"| B
    D --> E["HTTP / client write"]
    E -->|"Thành công"| F["Xác nhận và giải phóng buffer"]
    E -->|"Lỗi tạm thời"| G["Backoff / retry"]
    E -->|"Lỗi dữ liệu"| H["Tách hoặc sửa batch lỗi"]
    G --> E
```

## 2. Ba ngưỡng batching và cách chúng tương tác

### 2.1. Ngưỡng số điểm (count)

`batch_size` là số point/metric tối đa được gom trước khi gửi. Với line protocol, mỗi dòng dữ liệu tương ứng một point, nên tài liệu InfluxData thường mô tả batch theo **số dòng (lines)**. Trong Telegraf, cấu hình `metric_batch_size` đếm **metrics** mà output plugin nhận để ghi.

Ví dụ một batch 5.000 points:

```text
point 1
point 2
...
point 5000
---- gửi một request ---->
```

Lợi ích của count threshold:

- Giảm số request so với ghi từng point.
- Giữ kích thước lô tương đối ổn định khi độ dài point ít thay đổi.
- Dễ đo throughput và so sánh cấu hình.

Hạn chế: 5.000 point nhỏ có thể chỉ vài trăm KB, trong khi 5.000 point có nhiều tags/fields hoặc string dài có thể chiếm nhiều MB. Vì vậy **count không thay thế byte threshold**.

### 2.2. Ngưỡng kích thước payload (bytes)

`max_batch_bytes` là số byte tối đa của payload đã serialize trước khi gửi. Nó bảo vệ bộ nhớ client và tránh request quá lớn. Ví dụ:

| Batch | Số point | Kích thước trung bình mỗi point | Payload xấp xỉ |
| --- | ---: | ---: | ---: |
| A | 5.000 | 80 B | 400 KB |
| B | 5.000 | 500 B | 2,5 MB |
| C | 5.000 | 2.000 B | 10 MB |

Ba batch có cùng số point nhưng áp lực mạng và bộ nhớ khác nhau. Độ dài thực tế thay đổi theo số tag, field, tên key, string value, timestamp và dấu phân tách. Với các sự kiện có message dài, byte threshold có thể đạt **trước** count threshold.

Để tránh nhầm, hãy ghi rõ đang đo:

- **Payload bytes chưa nén:** kích thước Line Protocol sau serialize, trước gzip.
- **Wire bytes:** số byte thực truyền qua mạng sau nén.

Hai số này không giống nhau. Ngưỡng 10 MB được khuyến nghị cho InfluxDB 3 là quy mô batch line protocol; nếu dùng gzip, vẫn nên giám sát cả payload logic và wire bytes, không tự tăng batch vô hạn vì dữ liệu nén được.

### 2.3. Ngưỡng thời gian (flush interval)

`flush_interval` là thời gian tối đa buffer được giữ trước khi gửi batch, ngay cả khi chưa đủ số điểm hoặc byte. Nó đặc biệt quan trọng khi ingest ít hoặc không đều.

Ví dụ nguồn chỉ gửi 20 point/giây, batch count đặt 5.000. Nếu chỉ flush theo count, cần 250 giây mới có một request. Nếu `flush_interval=2s`, hệ thống gửi khoảng 40 point mỗi hai giây (nếu payload không chạm byte threshold trước).

Flush interval điều khiển **độ trễ tích lũy do batching**, không phải thời gian server lưu dữ liệu. Sau khi batch được gửi, còn thời gian mạng, xử lý server và xác nhận ghi. Do đó:

```text
độ trễ đầu-cuối
  = thời gian chờ gom lô
  + thời gian truyền request
  + thời gian server xử lý/xác nhận
  + thời gian queue/retry (nếu có)
```

Nếu hệ thống có SLA cảnh báo trong vòng 5 giây, đặt flush interval 10 giây đã vi phạm mục tiêu ngay từ phía collector. Cần xác định budget độ trễ cho từng tầng.

## 3. Quy tắc flush: ngưỡng nào đạt trước thì gửi

Giả sử pipeline có ba ngưỡng:

- `N` = số point tối đa;
- `B` = số byte tối đa;
- `T` = thời gian tối đa tính từ khi batch bắt đầu tích lũy.

Gọi:

- `λ` = tốc độ point đến (points/second);
- `s` = kích thước trung bình một point đã serialize (bytes/point).

Nếu tốc độ ổn định và chưa có burst, thời gian dự kiến để chạm từng ngưỡng:

\[
t_N = \frac{N}{\lambda}, \qquad
t_B = \frac{B}{\lambda s}, \qquad
t_T = T
\]

Batch được flush sau khoảng:

\[
t_{\text{flush}} \approx \min(t_N, t_B, t_T)
\]

Số point trong batch xấp xỉ:

\[
n_{\text{batch}} \approx
\min\left(N,\left\lfloor\frac{B}{s}\right\rfloor,
\lfloor\lambda T\rfloor\right)
\]

Đây là mô hình ước lượng để chọn cấu hình; lưu lượng thực có burst, kích thước point không đều, timer có jitter và request đang in-flight nên số đo thực sẽ dao động.

### Ví dụ 1 — Nguồn ít, ngưỡng thời gian đạt trước

Chọn `N=10.000`, `B=10 MB`, `T=2 giây`, nguồn phát `λ=800 point/giây` và trung bình `s=180 byte/point`:

| Ngưỡng | Thời gian ước tính |
| --- | ---: |
| 10.000 points | 12,5 giây |
| 10 MB | khoảng 69,4 giây |
| 2 giây | **2 giây** |

Flush theo thời gian sau khoảng `800 × 2 = 1.600 points`, payload khoảng `288 KB`. Batch nhỏ hơn nhiều so với 10.000 point, nhưng độ trễ dữ liệu thấp hơn.

### Ví dụ 2 — Nguồn lớn, ngưỡng số điểm đạt trước

Giữ `N=10.000`, `B=10 MB`, `T=2 giây`, nhưng `λ=8.000 point/giây` và `s=100 byte/point`:

| Ngưỡng | Thời gian ước tính |
| --- | ---: |
| 10.000 points | **1,25 giây** |
| 10 MB | 12,5 giây |
| 2 giây | 2 giây |

Batch đạt 10.000 point trước timer, payload xấp xỉ 1 MB. Nếu point dài hơn nhiều, byte threshold có thể trở thành ngưỡng quyết định.

### Ví dụ 3 — Point dài, byte threshold đạt trước

Với `λ=6.000 point/giây`, `s=2.000 byte/point`, `N=10.000`, `B=10 MB`, `T=2 giây`:

- Count threshold cần khoảng 1,67 giây.
- Byte threshold cần khoảng 0,83 giây.
- Timer cần 2 giây.

Batch chỉ khoảng `10 MB / 2.000 B = 5.000 points` khi byte threshold đạt trước. Đây là lý do không thể chỉ nhìn số dòng để đánh giá kích thước request.

## 4. Chọn kích thước batch theo phiên bản InfluxDB

Hướng dẫn InfluxData đưa ra các mức khởi đầu khác nhau giữa thế hệ TSM và InfluxDB 3:

| Đích ghi | Khuyến nghị batch theo tài liệu | Cách hiểu |
| --- | --- | --- |
| InfluxDB 1.x OSS / 2.x OSS / Cloud TSM | Khoảng **5.000 lines** | Mức khởi đầu tối ưu được khuyến nghị cho các workload TSM |
| InfluxDB 3 Core | **10.000 lines hoặc 10 MB**, ngưỡng nào tới trước | Điều chỉnh theo độ dài line và tốc độ nguồn |
| InfluxDB 3 Enterprise / Cloud Dedicated / Clustered | Thường theo hướng dẫn **10.000 lines hoặc 10 MB**, xác minh đúng tài liệu dịch vụ/phiên bản | Workload và giới hạn cụm thực tế vẫn quyết định |

Đây là **mức khuyến nghị hiệu năng**, không phải giới hạn cứng phổ quát, cũng không bảo đảm mọi hệ thống đều đạt throughput tối đa ở đúng con số đó. Tài nguyên CPU, network, số cột/tag, độ dài field, nén, số writer đồng thời, retention và tải query cùng ảnh hưởng.

**Không áp con số 10.000/10 MB cho mọi API hay mọi dịch vụ Cloud mà không đo.** Cloud có quota và rate limit theo gói; server có thể trả `413 Request Entity Too Large` hoặc `429 Too Many Requests` khi vượt giới hạn. Đọc response và tài liệu đúng dịch vụ.

### Nguyên tắc chọn ban đầu

1. Bắt đầu từ mức khuyến nghị theo engine: 5.000 lines cho TSM; 10.000 lines hoặc 10 MB cho InfluxDB 3.
2. Đặt flush interval theo SLA độ trễ và tốc độ ingest thấp nhất, không chỉ theo throughput đỉnh.
3. Đo kích thước payload trung bình và p95; nếu nhiều point dài, giảm số point mỗi batch để không vượt byte budget.
4. Chạy thử tải tăng dần; quan sát throughput, p95/p99 write latency, CPU, network, buffer backlog, 413/429 và lỗi ghi.
5. Chọn cấu hình ổn định khi có headroom; không tối ưu tới mức CPU/network luôn 100% vì chỉ một burst nhỏ đã tạo queue tăng liên tục.

## 5. Cân bằng throughput, latency và tài nguyên

| Khi tăng batch size | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Nhiều point/request | Giảm số HTTP request và overhead cố định | Tốn bộ nhớ, thời gian serialize, thời gian chờ point đầu |
| Payload lớn hơn | Tốt hơn khi mạng/HTTP overhead là nút thắt | Dễ gặp 413, thời gian retry dài, lỗi một batch ảnh hưởng nhiều point |
| Flush interval dài hơn | Dễ đạt batch lớn, giảm request/giây | Tăng độ trễ dữ liệu và tuổi dữ liệu trong buffer |
| Flush interval ngắn hơn | Dữ liệu đến server nhanh hơn khi lưu lượng thấp | Nhiều batch nhỏ, tăng request rate và overhead |
| Nhiều batch đồng thời | Có thể che độ trễ mạng và tăng throughput | Dễ quá tải server, tăng bộ nhớ in-flight và làm retry dồn |

Không có một kích thước batch tốt cho mọi workload. Hãy xác định ưu tiên:

- **Dashboard vận hành:** freshness quan trọng, thường ưu tiên flush ngắn và batch vừa phải.
- **Backfill lịch sử:** throughput quan trọng, chấp nhận batch lớn hơn và chạy theo giới hạn tài nguyên.
- **Cảm biến gửi thưa:** flush theo timer để không giữ một mẫu quá lâu.
- **Event burst:** byte threshold và queue/backpressure quan trọng vì kích thước message thay đổi.
- **Nhiều agent cùng lúc:** dùng jitter để không đồng loạt flush đúng một giây.

### Jitter giúp tránh “thundering herd”

Nếu 500 Telegraf agents cùng flush mỗi 10 giây, tất cả có thể gửi request cùng lúc, tạo spike dù tốc độ trung bình không lớn. `flush_jitter` thêm khoảng ngẫu nhiên vào thời điểm flush để dàn request ra. Jitter không thay thế flush interval; nó làm thời điểm gửi **phân tán hơn**.

## 6. Cấu hình batching với Telegraf

Telegraf có sẵn cơ chế batch và buffer cho từng output. Ba tùy chọn cần phân biệt:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `metric_batch_size` | Số metrics tối đa trong một lần ghi tới output |
| `flush_interval` | Khoảng thời gian tối đa giữa các lần flush; batch đủ số metric có thể flush sớm hơn |
| `metric_buffer_limit` | Số metrics chưa gửi thành công tối đa trong **memory buffer** của mỗi output; không áp dụng cho disk buffer |

Telegraf không dùng một cấu hình `max_batch_bytes` chung cho mọi output plugin. Nếu payload có point rất dài, cần theo dõi byte size thực tế, điều chỉnh `metric_batch_size` hoặc dùng client/producer có byte threshold. Đừng nhầm `metric_buffer_limit` với kích thước **một batch**: buffer là hàng đợi chứa nhiều batch chưa gửi.

Telegraf khuyến nghị không đặt `flush_interval` thấp hơn `interval` thu thập của agent. Nếu cần flush 2 giây, hãy chọn interval thu thập không lớn hơn 2 giây hoặc kiểm tra riêng hành vi của service inputs đang đẩy metrics bất đồng bộ.

### Ví dụ cấu hình cho InfluxDB 3

Giả sử Telegraf 1.38 trở lên thu thập CPU mỗi 1 giây và ghi tới InfluxDB 3 Core:

```toml
[agent]
  interval = "1s"
  flush_interval = "2s"
  flush_jitter = "500ms"
  metric_batch_size = 5000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  database = "ops_metrics"
  token = "${INFLUX_TOKEN}"
```

**Cách cấu hình hoạt động:**

- Input CPU thu thập theo `interval=1s`.
- Output gom tối đa 5.000 metrics trong một batch.
- Batch có thể được gửi trước khi đủ 5.000 metrics nếu tới chu kỳ flush 2 giây.
- `flush_jitter=500ms` phân tán thời điểm gửi, tránh nhiều agent cùng flush.
- `buffer_strategy="disk"` lưu buffer của từng output vào write-ahead log trên đĩa để có thể phục hồi sau khi Telegraf khởi động lại. Telegraf không tự giới hạn dung lượng các file buffer disk, vì vậy cần theo dõi filesystem và đặt cảnh báo dung lượng.

Các con số trên là **cấu hình khởi đầu minh họa**, không phải giá trị tối ưu chung. Nếu metric có nhiều fields/tags hoặc string dài, 5.000 metrics có thể tạo payload lớn; đo batch bytes trước khi tăng count.

### 6.1. Buffer đầy và thời gian chịu outage

Giả sử output nhận `λ=800 metrics/s`. Nếu InfluxDB mất kết nối 60 giây, lượng metrics cần giữ xấp xỉ:

\[
800 \times 60 = 48.000\ \text{metrics}
\]

Nếu dùng **memory buffer** với `metric_buffer_limit=50.000`, buffer chỉ còn khoảng 2.000 metrics headroom. Một outage dài hơn, hoặc retry chậm sau khi server trở lại, có thể làm buffer đầy. Khi memory buffer đầy, Telegraf bỏ metrics cũ nhất để nhường chỗ cho dữ liệu mới; nếu Telegraf dừng/restart, buffer memory cũng mất. Trong **disk buffer**, `metric_buffer_limit` không áp dụng; dữ liệu được ghi vào write-ahead log trên đĩa và có thể phục hồi sau restart, nhưng Telegraf không tự giới hạn dung lượng disk buffer. Phải giám sát filesystem và tốc độ xả backlog.

Nếu muốn dùng memory buffer thay cho disk trong ví dụ Telegraf, cấu hình:

```toml
[agent]
  metric_batch_size = 5000
  metric_buffer_limit = 50000
  buffer_strategy = "memory"
```

Đừng hiểu `metric_buffer_limit` là giới hạn byte: đây là **số metrics** cho mỗi output. Khi dùng disk strategy, các biến giám sát buffer có thể báo `buffer_limit` không áp dụng và `buffer_fullness` có thể vượt 100% vì disk buffer không có giới hạn nội bộ tương ứng.

Ước lượng buffer theo thời gian outage:

\[
\text{buffer metrics} \ge
\lambda_{\text{peak}} \times \text{outage seconds}
\times (1+\text{headroom})
\]

Ví dụ 800 metrics/s, outage mục tiêu 60 giây, headroom 50%:

\[
800 \times 60 \times 1{,}5 = 72.000\ \text{metrics}
\]

Đặt buffer ít nhất khoảng 72.000 metrics cho output đó, sau đó kiểm tra bộ nhớ/đĩa thực tế và tốc độ backlog drain. Buffer đủ chứa một outage **không** bảo đảm dữ liệu sẽ được gửi hết nếu tốc độ ingest mới bằng hoặc lớn hơn tốc độ output có thể xử lý.

## 7. Batching trong client library

Khi ứng dụng tự viết producer, hãy chọn client library có chế độ batching thay vì tự gửi từng point. Client thường gom point cho tới khi đủ batch size hoặc hết flush interval; khi request thất bại, client dùng retry policy và callback để báo kết quả.

Ví dụ với **Python client cho InfluxDB 3**:

```python
from influxdb_client_3 import (
    InfluxDBClient3,
    WriteOptions,
    write_client_options,
)

write_options = WriteOptions(
    batch_size=1000,
    flush_interval=2000,   # milliseconds
    jitter_interval=250,   # milliseconds
    retry_interval=5000,   # milliseconds
    max_retries=5,
)

client_options = write_client_options(
    write_options=write_options,
    success_callback=lambda config, data: print("batch written"),
    error_callback=lambda config, data, error: print("batch failed:", error),
    retry_callback=lambda config, data, error: print("retrying:", error),
)

with InfluxDBClient3(
    host="http://localhost:8181",
    database="ops_metrics",
    token="${INFLUXDB3_AUTH_TOKEN}",
    write_client_options=client_options,
) as client:
    for point in points:
        client.write(point)
```

Trong ví dụ này:

- `batch_size=1000` flush khi batch có đủ 1.000 points.
- `flush_interval=2000` flush batch đang chờ sau tối đa khoảng 2.000 ms theo cơ chế của client.
- `jitter_interval` giúp giảm việc nhiều client đồng bộ gửi cùng lúc.
- `retry_interval` và `max_retries` kiểm soát lần thử lại.
- Callback cho phép ghi nhận batch thành công, lỗi cuối và retry.

**Lưu ý:** Python InfluxDB 3 client có mặc định `batch_size=1000` và `flush_interval=1000 ms` trong tài liệu hiện hành; các giá trị trong ví dụ là lựa chọn cấu hình minh họa. API của client khác nhau theo ngôn ngữ và phiên bản package. Đọc reference của đúng client đang dùng, đặc biệt cách đóng client để flush dữ liệu còn trong buffer trước khi ứng dụng thoát. Không dùng ví dụ Python này như cấu hình Telegraf hay JavaScript client.

### 7.1. Đóng ứng dụng phải flush batch còn dang dở

Giả sử ứng dụng mới gửi 300 points, trong khi batch size đặt 1.000 và flush interval là 10 giây. Nếu process bị kết thúc trước khi timer chạy và không đóng client đúng cách, 300 points còn trong memory queue có thể chưa được gửi. Vì vậy:

- Dùng context manager (`with`), `close()` hoặc cơ chế shutdown tương ứng để client có cơ hội flush.
- Khi nhận SIGTERM, ngừng nhận công việc mới, đợi queue xử lý và flush batch cuối trong giới hạn thời gian shutdown.
- Đặt timeout shutdown đủ lớn để flush/retry, nhưng không chờ vô hạn khi endpoint không hoạt động.
- Nếu dữ liệu không được phép mất, giữ event ở durable queue/outbox trước khi client xác nhận xử lý hoàn tất.

## 8. Gửi nhiều point trong một HTTP request

Một batch line protocol là nhiều dòng nối bằng newline trong **một HTTP body**. Phần này chỉ tập trung vào cách đóng gói request; cấu trúc measurement/tag/field/timestamp chi tiết thuộc bài Line Protocol.

### Ví dụ native API của InfluxDB 3 Core

Tạo một file `batch.lp` chứa nhiều points:

```text
environment,site=hn,room=A temperature_c=24.5,humidity_pct=61.0 1735689600000000000
environment,site=hn,room=B temperature_c=25.0,humidity_pct=59.0 1735689600000000000
environment,site=hn,room=A temperature_c=24.7,humidity_pct=60.8 1735689660000000000
```

Gửi file thành **một request**:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=ops_metrics&precision=ns&accept_partial=false" \
  --header "Authorization: Bearer ${INFLUXDB3_AUTH_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
```

Ở đây payload có 3 points, nhưng chỉ có **một lần request**. Trong thực tế, client nên đóng batch theo count/bytes/time trước khi gọi API.

### 8.1. Nén gzip

Với payload text có tính lặp lại cao, gzip có thể giảm đáng kể số byte truyền. Ví dụ:

```bash
gzip -c batch.lp > batch.lp.gz

curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=ops_metrics&precision=ns" \
  --header "Authorization: Bearer ${INFLUXDB3_AUTH_TOKEN}" \
  --header "Content-Type: text/plain" \
  --header "Content-Encoding: gzip" \
  --data-binary @batch.lp.gz
```

Gzip giảm **wire bytes**, không giảm số point hay thay đổi ngữ nghĩa dữ liệu. Nó tiêu tốn CPU ở phía client/server; nếu payload vốn đã nhỏ, nén có thể không mang lại lợi ích. Đo thời gian serialize/nén, CPU và throughput trước khi bật cho mọi batch.

### 8.2. Khác biệt partial write giữa các endpoint InfluxDB 3

Khi gửi batch, một dòng sai có thể khiến cả request bị từ chối hoặc chỉ một phần được ghi, tùy endpoint:

| Endpoint InfluxDB 3 | Hành vi nếu một dòng trong batch không hợp lệ |
| --- | --- |
| Native `/api/v3/write_lp` với `accept_partial=true` (mặc định) | Ghi các dòng hợp lệ, trả HTTP 400 cùng thông tin các dòng bị từ chối |
| Native `/api/v3/write_lp` với `accept_partial=false` | Từ chối toàn bộ batch, không ghi dòng nào |
| `/api/v2/write` tương thích v2 | Không hỗ trợ partial write; một dòng lỗi khiến toàn request bị từ chối |
| `/write` tương thích v1 | Không hỗ trợ partial write; một dòng lỗi khiến toàn request bị từ chối |

Khi API native v3 trả HTTP 400 với partial write, **không được retry mù quáng toàn bộ batch như thể chưa ghi gì**. Phải đọc danh sách dòng bị từ chối, ghi nhận các dòng đã được chấp nhận và chỉ sửa/gửi lại phần lỗi. Nếu dùng `accept_partial=false`, có thể xử lý toàn batch như một đơn vị thất bại (sau khi xác minh response).

**`no_sync=true` không phải cách batching.** Nó cho phép API xác nhận trước khi WAL sync hoàn tất, cải thiện thời gian phản hồi nhưng giảm bảo đảm durability. Không bật chỉ để giảm latency nếu dữ liệu quan trọng cần được ghi bền vững trước khi báo thành công.

## 9. Retry, backpressure và xử lý batch thất bại

Batch làm giảm số request, nhưng cũng tăng số point chịu ảnh hưởng khi một request lỗi. Vì vậy, retry phải được thiết kế cùng batch size, không thêm vào sau như một tùy chọn nhỏ.

### 9.1. Phân loại lỗi trước khi retry

| Tình huống | Hành động nên làm |
| --- | --- |
| Timeout/mất kết nối, chưa rõ server đã nhận chưa | Retry có backoff; payload và timestamp phải giữ nguyên |
| HTTP 429 Too Many Requests | Tôn trọng `Retry-After` nếu có; giảm tốc độ/concurrency, retry sau khoảng chờ |
| HTTP 5xx | Retry có giới hạn và exponential backoff + jitter; theo dõi tình trạng server |
| HTTP 413 Request Entity Too Large | Chia batch thành payload nhỏ hơn, không gửi lại nguyên batch lớn |
| HTTP 400 do cú pháp/field type | Sửa dữ liệu hoặc cô lập dòng lỗi; retry nguyên payload không thay đổi sẽ tiếp tục lỗi |
| HTTP 401/403 | Sửa token, host hoặc quyền; không retry liên tục với credential sai |
| HTTP 422 do vượt schema limit (InfluxDB 3) | Điều chỉnh schema hoặc dữ liệu vượt giới hạn; retry không sửa không có tác dụng |

**Exponential backoff** tăng dần khoảng cách giữa các lần thử, ví dụ 1s, 2s, 4s, 8s, kèm jitter để các producer không đồng loạt thử lại. Cần có giới hạn số lần retry hoặc tổng thời gian retry, đồng thời giữ batch trong durable queue nếu nghiệp vụ yêu cầu không mất dữ liệu.

### 9.2. Vì sao retry có thể tạo bản ghi trùng?

Giả sử client gửi batch và chờ phản hồi. Server đã ghi dữ liệu, nhưng kết nối bị ngắt trước khi response về client. Client không thể biết chắc request đã thành công nên thử lại. Đây là tình huống **kết quả ghi không rõ (ambiguous write)**.

Các nguyên tắc an toàn:

- Giữ **timestamp và identity point ổn định** qua retry; không lấy thời gian hiện tại mới cho cùng một event mỗi lần thử.
- Giữ payload của batch bất biến cho tới khi nhận được kết quả cuối; không thêm bớt field khi retry một request đang không rõ trạng thái.
- Ghi nhận batch ID ở tầng producer/queue để đối chiếu, nhưng nhớ batch ID riêng **không tự trở thành khóa dedup trong InfluxDB**.
- InfluxDB 1.x/2.x TSM có hành vi hợp nhất point trùng khóa; field trùng sẽ lấy giá trị từ lần ghi mới.
- InfluxDB 3 Core không bảo đảm giá trị nào thắng khi ghi trùng field tại cùng table/tag set/time. Không dùng retry để “cập nhật bản mới nhất” bằng overwrite.

Nếu một batch gồm 5.000 points nhưng client timeout, không được tự tạo lại 5.000 timestamp mới rồi gửi lại; việc đó có thể tạo gấp đôi số quan sát. Nếu cùng payload được retry, vẫn cần query/đối soát theo định danh nghiệp vụ khi hệ thống đòi hỏi bảo đảm exactly-once.

### 9.3. Backpressure thay vì tăng queue vô hạn

Khi tốc độ input lớn hơn tốc độ output:

\[
\lambda_{\text{in}} > \lambda_{\text{out}}
\]

backlog sẽ tăng theo thời gian. Tăng buffer chỉ kéo dài thời gian trước khi đầy; nó không giải quyết nguyên nhân thiếu throughput. Cần giảm input rate, tăng khả năng output có kiểm soát, hoặc đặt backpressure để producer chậm lại.

Ví dụ:

- Input tạo 12.000 points/s.
- Output chỉ ghi bền vững 8.000 points/s.
- Backlog tăng khoảng 4.000 points/s.

Buffer 120.000 points sẽ đầy sau khoảng 30 giây nếu tốc độ không đổi. Giải pháp là tăng throughput thực của server/client, giảm tải hoặc áp dụng rate control; không chỉ nâng buffer lên vài triệu points mà không có kế hoạch xả backlog.

## 10. Đo batch và buffer như thế nào?

Một cấu hình batching chỉ tốt khi được đo bằng dữ liệu vận hành. Tối thiểu nên quan sát:

| Chỉ số | Câu hỏi nó trả lời |
| --- | --- |
| Points/batch | Batch thường đầy theo count hay flush nhỏ theo timer? |
| Bytes/batch (p50/p95/max) | Có batch bất thường lớn hoặc gần ngưỡng 10 MB không? |
| Batches/second | Số request có quá cao so với throughput không? |
| Points/second và bytes/second | Hệ thống thực sự ingest được bao nhiêu? |
| Flush reason: count/bytes/time | Ngưỡng nào đang quyết định phần lớn batch? |
| Write latency p50/p95/p99 | Batch lớn có làm phản hồi chậm hơn không? |
| Queue depth và oldest item age | Dữ liệu đang chờ bao lâu, backlog có tăng không? |
| Retry count, retry delay, 4xx/5xx/429/413 | Lỗi do tải, payload hay schema/quyền? |
| Dropped metrics / buffer utilization | Có đang mất dữ liệu khi output chậm hoặc mất kết nối? |
| CPU, memory, disk buffer, network | Nút thắt nằm ở client, mạng hay server? |

Telegraf có thể xuất các biến trạng thái cho từng output như `metrics_written`, `metrics_rejected`, `metrics_dropped`, `buffer_size`, `buffer_limit` và `buffer_fullness`. `buffer_limit` không áp dụng cho disk buffer; `buffer_fullness` của disk buffer có thể vượt 1.0. Dùng các chỉ số này cùng cảnh báo filesystem để phát hiện backlog và nguy cơ đầy đĩa.

### Dấu hiệu batch đang quá nhỏ

- Request/giây cao nhưng points/request thấp.
- CPU/network dành nhiều cho HTTP/header/TLS hơn so với lượng dữ liệu.
- Write latency thấp nhưng throughput không tăng khi thêm nguồn.
- Hầu hết batch flush theo timer ở số lượng rất nhỏ.

Thử tăng count hoặc flush interval từng bước, theo dõi độ trễ đầu-cuối và p95 payload. Không tăng cả hai cùng lúc vì khó biết thay đổi nào gây tác động.

### Dấu hiệu batch đang quá lớn

- Payload p95 tiến sát giới hạn hoặc xuất hiện HTTP 413.
- Thời gian serialize, nén, truyền và retry tăng.
- Một batch lỗi làm nhiều point phải được xử lý lại.
- Buffer/in-flight memory tăng đột ngột.
- Độ tươi dữ liệu không đáp ứng SLA.

Giảm count/bytes threshold, chia batch hoặc tăng flush frequency; kiểm tra lại throughput và độ trễ.

### Dấu hiệu hệ thống bị nghẽn, không phải do batch size

Nếu batch size đã hợp lý nhưng queue depth và oldest age liên tục tăng, output không bắt kịp input. Cần xem write latency, response code, CPU/IO và concurrency. Tăng batch size trong tình trạng này có thể làm request nặng hơn và phục hồi chậm hơn.

## 11. Batching không phải aggregation hay downsampling

Hai kỹ thuật này thường bị nhầm vì đều “gom nhiều điểm”, nhưng mục tiêu khác nhau:

| Kỹ thuật | Dữ liệu sau xử lý | Mục tiêu |
| --- | --- | --- |
| **Batching** | Giữ nguyên từng point, chỉ đóng gói nhiều point vào một request | Giảm overhead truyền/ghi |
| **Aggregation** | Tạo metric mới từ nhiều metric trong một khoảng, ví dụ min/max/mean | Tóm tắt hoặc giảm số mẫu |
| **Downsampling** | Lưu bản tổng hợp ở độ phân giải thô hơn, có thể bỏ dữ liệu raw sau thời gian nhất định | Giảm dung lượng lưu lâu dài |

Ví dụ 60 mẫu nhiệt độ trong 1 phút:

- Batching: gửi **60 mẫu gốc** trong một request.
- Aggregation: tạo một point mean (hoặc min/max/mean) từ 60 mẫu.
- Downsampling: lưu mẫu 1 phút trong dài hạn và có thể chỉ giữ raw 10 giây trong thời gian ngắn.

Nếu dashboard cần dữ liệu thô để điều tra sự cố, không dùng aggregation thay cho batching. Nếu mục tiêu là giảm storage, tăng batch size không làm giảm số point đã lưu. Telegraf có **aggregator plugins** như `basicstats`; chúng là bước biến đổi dữ liệu trước output, độc lập với `metric_batch_size` và `flush_interval`.

## 12. Bài thực hành: chọn ngưỡng batch cho ba loại workload

### Bối cảnh A — cảm biến gửi thưa

Một cảm biến gửi 5 metrics mỗi giây; dashboard cần dữ liệu mới trong vòng 3 giây. Chọn ban đầu:

- Count threshold: 1.000 metrics.
- Byte threshold: 1 MB.
- Flush interval: 2 giây.

Vì nguồn chỉ tạo khoảng 10 metrics trong 2 giây, **time threshold** đạt trước; request chứa batch nhỏ. Nếu đặt flush interval 60 giây để chờ đủ 1.000, dashboard sẽ trễ không cần thiết.

### Bối cảnh B — host metrics lưu lượng cao

Một nhóm Telegraf agents tạo 8.000 metrics/s tổng, point trung bình 150 B. Dùng mục tiêu khởi đầu cho InfluxDB 3:

- Count threshold: 10.000 points.
- Byte threshold: 10 MB.
- Flush interval: 2 giây.

Thời gian chạm count khoảng 1,25 giây; chạm 10 MB khoảng 8,33 giây; timer 2 giây. **Count threshold đạt trước**, nên batch xấp xỉ 10.000 points/1,5 MB. Đo p95 write latency và CPU trước khi tăng concurrency.

### Bối cảnh C — sự kiện có message dài

Một event collector gửi 2.000 events/s; mỗi line trung bình 6 KB. Với byte threshold 10 MB:

\[
10.000.000 / 6.000 \approx 1.666\ \text{events}
\]

Byte threshold đạt trước count threshold 10.000; batch có khoảng 1.666 events. Nếu một số message dài đột biến, byte threshold cần được kiểm tra sau serialize cho từng batch để không vượt payload budget.

### Bài tập tự kiểm tra

**Câu 1.** Một producer đặt batch size 5.000, tốc độ 100 points/s, flush interval 10 giây, mỗi point trung bình 200 B. Nếu không có burst, ngưỡng nào đạt trước?  
**Đáp án:** Timer 10 giây; chỉ có khoảng 1.000 points và 200 KB payload. Count cần 50 giây, byte threshold 10 MB cần khoảng 500 giây.

**Câu 2.** Vì sao 5.000 points không đủ để kết luận request dưới 1 MB?  
**Đáp án:** Độ dài line phụ thuộc tags, fields, string values và timestamp. Cùng số point nhưng payload bytes có thể khác nhau nhiều lần.

**Câu 3.** Telegraf gửi tối đa 5.000 metrics mỗi lần flush. Output mất kết nối và buffer đạt giới hạn. Với memory buffer mặc định, chuyện gì có thể xảy ra?  
**Đáp án:** Telegraf bỏ metrics cũ nhất để nhường chỗ cho metrics mới; khi process restart, buffer memory không còn. Có thể dùng disk buffer và giám sát dung lượng.

**Câu 4.** InfluxDB 3 native write API trả HTTP 400 partial write. Có nên gửi lại nguyên batch?  
**Đáp án:** Không. Với `accept_partial=true`, một phần hợp lệ đã được ghi; đọc danh sách dòng lỗi và chỉ sửa/gửi lại phần bị từ chối.

**Câu 5.** Batch 10 MB bị HTTP 413. Tăng flush interval có giải quyết được không?  
**Đáp án:** Không nhất thiết; thời gian dài hơn có thể làm batch còn lớn hơn. Giảm byte/count threshold hoặc chia payload thành các batch nhỏ hơn.

**Câu 6.** Batching 10.000 points có làm database lưu ít hơn 10.000 points không?  
**Đáp án:** Không. Batching chỉ thay đổi cách truyền; aggregation/downsampling mới biến đổi hoặc giảm số điểm lưu.

**Câu 7.** Vì sao không bật `no_sync=true` chỉ để giảm write latency?  
**Đáp án:** Server có thể phản hồi trước khi WAL sync hoàn tất; latency thấp hơn nhưng durability yếu hơn. Chỉ dùng khi chấp nhận rõ trade-off.

## 13. Checklist thiết kế batching cho production

1. **Chọn mức khởi đầu theo engine:** TSM khoảng 5.000 lines; InfluxDB 3 khoảng 10.000 lines hoặc 10 MB, ngưỡng nào tới trước.
2. **Đặt time threshold theo SLA:** dữ liệu thưa phải được flush kịp thời, không chờ count threshold quá lâu.
3. **Đo bytes thực tế:** dùng p50/p95/max line size, không suy ra payload từ số point.
4. **Giới hạn concurrency và in-flight bytes:** tăng dần theo benchmark, không để queue vô hạn.
5. **Đặt buffer theo outage mục tiêu:** tính rate peak × outage duration, cộng headroom; chọn memory hay disk dựa trên yêu cầu mất dữ liệu.
6. **Thiết kế retry có backoff:** tôn trọng 429/Retry-After, chia batch khi 413, sửa lỗi dữ liệu 400/422, xử lý partial write đúng API.
7. **Giữ identity ổn định qua retry:** timestamp/payload không thay đổi giữa lần gửi lại; không tạo point mới chỉ vì request timeout.
8. **Đóng client đúng cách:** flush batch cuối khi shutdown; không bỏ dở queue trong memory.
9. **Đo cả latency và throughput:** batch lớn không phải thành công nếu dữ liệu đến quá trễ hoặc backlog tăng.
10. **Tách batching khỏi aggregation:** chỉ downsample khi mục tiêu dữ liệu cho phép; batching không thay đổi point gốc.

### Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): khuyến nghị 10.000 lines hoặc 10 MB, gzip và nhiều point mỗi request.
2. [InfluxDB 2 OSS — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/): khuyến nghị batch 5.000 lines cho thế hệ TSM.
3. [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/): native/v1/v2 endpoints, partial write, 413 và gzip.
4. [InfluxDB 3 Core — Python client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/python/): `WriteOptions`, batch size, flush interval, jitter và retry callbacks.
5. [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/): `metric_batch_size`, `metric_buffer_limit`, `flush_interval` và `flush_jitter`.
6. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): flush khi đủ batch hoặc tới interval, buffer và retry khi output lỗi.
7. [Telegraf — Data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): buffering memory/disk, retry và xử lý khi buffer đầy.
8. [Telegraf — Agent configuration](https://docs.influxdata.com/telegraf/v1/configuration/): cấu hình interval, batching, buffer và flush.
9. [InfluxDB 3 Enterprise — Optimize writes](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/optimize-writes/): mức 10.000 lines hoặc 10 MB, gzip và tối ưu Telegraf.
10. [InfluxDB Cloud Dedicated — Optimize writes](https://docs.influxdata.com/influxdb3/cloud-dedicated/write-data/best-practices/optimize-writes/): khuyến nghị batch theo lines/bytes cho dịch vụ Dedicated.
11. [InfluxDB Clustered — Optimize writes](https://docs.influxdata.com/influxdb3/clustered/write-data/best-practices/optimize-writes/): khuyến nghị batch và các lưu ý ghi cho cluster.
12. [InfluxDB Cloud (TSM) — Optimize writes](https://docs.influxdata.com/influxdb/cloud/write-data/best-practices/optimize-writes/): batch 5.000 lines, gzip và nhiều point mỗi request.

**Ghi nhớ:** Một batch nên được gửi khi đạt **ngưỡng số điểm, ngưỡng byte hoặc thời gian chờ** — điều kiện nào tới trước. Count kiểm soát số point, bytes kiểm soát kích thước request, time kiểm soát độ trễ. Tối ưu ba ngưỡng cùng buffer, retry và backpressure sẽ giúp pipeline giữ được thông lượng mà vẫn đáp ứng yêu cầu freshness và độ tin cậy.
