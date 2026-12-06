# Kiểm tra giao diện, trạng thái sẵn sàng và lần tự thu thập đầu tiên

## 1. Một Prometheus vừa cài đặt đã hoạt động đúng chưa?

Sau khi khởi chạy Prometheus, trình duyệt mở được giao diện web là tín hiệu tích cực nhưng **chưa đủ để kết luận hệ thống giám sát hoạt động đầy đủ**. Một hệ thống mới cài cần được kiểm tra theo từng lớp: tiến trình đang chạy, HTTP server phản hồi, Prometheus sẵn sàng phục vụ truy vấn, cấu hình scrape hợp lệ, **target tự thu thập** (self-scrape) thành công và samples thực sự truy vấn được.

Bài thuộc chương **Cài đặt** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Đây là bước xác minh nền tảng trước khi mở rộng sang scrape các ứng dụng và exporter, service discovery và relabeling, thiết kế labels, PromQL, recording/alerting rules, TSDB, Grafana và giám sát hiệu năng/cardinality.

Mục tiêu sau bài học:

- Phân biệt trạng thái container/tiến trình với các endpoint `/-/healthy` và `/-/ready`.
- Dùng giao diện Prometheus để xem cấu hình, danh sách targets và chạy truy vấn PromQL.
- Nhận ra target `prometheus` tự scrape endpoint `/metrics` của chính server.
- Chứng minh một self-scrape thành công bằng `up{job="prometheus"} == 1` và các metrics liên quan.
- Kiểm tra bằng HTTP API khi không có giao diện đồ họa, đọc timestamps/labels/values.
- Xác định nguyên nhân của các tình huống: giao diện mở nhưng không có metrics, target DOWN, readiness lỗi, cấu hình chưa được nạp và dashboard Grafana không có dữ liệu.

## 2. Ba loại “khỏe” cần kiểm tra độc lập

| Lớp kiểm tra | Câu hỏi | Bằng chứng | Điều **chưa** chứng minh |
| --- | --- | --- | --- |
| **Tiến trình/container** | Prometheus đã khởi chạy, có bị thoát ngay không? | `docker compose ps`, logs hoặc trạng thái service | HTTP server đã sẵn sàng hay targets đã scrape thành công |
| **Health / readiness** | HTTP server còn sống và đã sẵn sàng phục vụ truy vấn chưa? | `GET /-/healthy` và `GET /-/ready` | Ứng dụng khác đang được thu thập tốt, hoặc self-scrape đã xong |
| **Target và dữ liệu** | Prometheus đã thực hiện lần scrape đầu tiên chưa? | Targets page báo `UP`, PromQL `up{job="prometheus"}` trả `1` | Mọi workload đều khỏe hoặc có đủ dữ liệu dài hạn |

Một hệ thống có thể **ready = OK** nhưng self-scrape **DOWN** nếu `scrape_configs` trỏ sai cổng. Ngược lại, hệ thống có thể vừa khởi động và còn xử lý dữ liệu cũ, khiến readiness chưa đạt dù container đang `Up`. Đừng gộp các tín hiệu khác nhau thành một trạng thái duy nhất.

~~~mermaid
flowchart TD
    A["Khởi chạy Prometheus"] --> B{"Tiến trình còn chạy?"}
    B -->|Không| L["Kiểm tra logs, binary, arguments, permissions"]
    B -->|Có| C{"GET /-/healthy OK?"}
    C -->|Không| M["Kiểm tra HTTP listener, network, crash"]
    C -->|Có| D{"GET /-/ready OK?"}
    D -->|Không| N["Kiểm tra startup, TSDB, WAL, logs"]
    D -->|Có| E["Mở giao diện và Targets"]
    E --> F{"Self-target UP?"}
    F -->|Không| O["Kiểm tra job, địa chỉ, timeout, endpoint /metrics"]
    F -->|Có| G["PromQL up=1; kiểm tra samples/timestamp"]
    G --> H["Sẵn sàng thêm exporter, dashboard và rules"]
~~~

**Phân biệt:** `/-/healthy` và `/-/ready` là endpoint **quản lý server**. Endpoint `/metrics` xuất metrics để Prometheus scrape. Truy vấn `up` là **một metric do Prometheus tạo ra cho mỗi target**, không phải nội dung HTTP trả về của `/-/ready`.

## 3. Chuẩn bị một cấu hình self-scrape tối thiểu

Nếu đã cài Prometheus từ bài trước, bạn có thể dùng instance hiện có và bỏ qua bước dựng container. Để thực hành độc lập, ví dụ dưới dùng Docker Compose. Cần:

- Docker Engine/Docker Desktop và Docker Compose.
- Quyền mở cổng local `9090` trên máy học.
- Một thư mục lab riêng để chứa cấu hình, tách khỏi module tài liệu.
- Trình duyệt và công cụ HTTP như `curl` hoặc PowerShell `Invoke-RestMethod`.

### 3.1. Tạo file `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "prometheus"
    metrics_path: /metrics
    static_configs:
      - targets: ["localhost:9090"]
~~~

Đọc các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `scrape_interval: 15s` | Prometheus cố gắng scrape targets của job theo chu kỳ 15 giây |
| `evaluation_interval: 30s` | Chu kỳ mặc định để đánh giá rule groups; không quyết định self-scrape |
| `job_name: "prometheus"` | Tạo nhãn `job="prometheus"` cho target; đây là tên nhóm scrape |
| `metrics_path: /metrics` | Đường dẫn HTTP để nhận exposition metrics; là giá trị mặc định nếu không khai báo |
| `targets: ["localhost:9090"]` | Server tự scrape chính HTTP listener của nó |

Tại sao dùng `localhost:9090`? Vì **Prometheus tự gửi request từ bên trong tiến trình/container Prometheus**, nên `localhost` ở đây trỏ đến chính nơi Prometheus đang chạy. Đây là trường hợp `localhost` đúng trong container. Khi Grafana là **container khác**, `localhost` ở Grafana lại có ý nghĩa khác.

Mục tiêu ban đầu chỉ có một job, một target. Trong cài đặt thực tế, bạn có thể đặt lịch scrape, timeout, labels và discovery theo yêu cầu vận hành.

### 3.2. Tạo file `compose.yaml`

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus-data:
~~~

Ví dụ bind cổng host vào `127.0.0.1` để phục vụ học tập từ máy cục bộ. Việc publish cổng **không cần thiết cho chính self-scrape nội bộ container**, nhưng cần để mở UI/API từ trình duyệt host.

Tag `latest` chỉ nhằm đơn giản hóa lab; triển khai dài hạn nên **pin phiên bản image đã thử nghiệm**, cấu hình retention, storage, tài nguyên, bảo vệ API và backup theo nhu cầu. Cấu hình mặc định ở lab không đồng nghĩa an toàn để công khai HTTP endpoint ra Internet.

Khởi chạy từ đúng thư mục có hai file:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
~~~

Kiểm tra dòng log có ý nghĩa như việc khởi tạo web server, mở storage và hoàn thành nạp cấu hình. Nội dung log và câu chữ thay đổi theo phiên bản, nên ưu tiên xác minh endpoints và truy vấn thay vì tìm một chuỗi log cố định.

**Lưu ý:** Docker Compose hiện `Up` chỉ nói container đang chạy. Nó chưa chứng minh `/-/ready` phản hồi thành công hoặc đã có samples trong TSDB.

### 3.3. Kiểm tra cấu hình bằng `promtool`

Prometheus có công cụ `promtool` để kiểm tra cấu hình. Trong lab Compose, có thể thử:

~~~bash
docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml
~~~

Khi có lỗi YAML, không nhận ra trường cấu hình hoặc giá trị không hợp lệ, `promtool` sẽ báo lỗi để sửa trước khi nạp lại. Việc pass `promtool check config` **không đảm bảo** target có thể truy cập: lỗi mạng, DNS, endpoint và quyền truy cập chỉ lộ khi chạy scrape thực tế.

Nếu chỉnh file sau khi Prometheus đã khởi chạy, bạn cần **nạp lại cấu hình** bằng cơ chế đang được bật hoặc restart container trong lab:

~~~bash
docker compose restart prometheus
~~~

`docker compose restart` phù hợp cho cấu hình file bind mount trong lab; nó khiến Prometheus tạm ngưng phục vụ trong lúc restart. Với hệ thống đang dùng thật, nên dùng quy trình rollout/reload có kiểm soát. API `POST /-/reload` chỉ hoạt động khi bật cờ web lifecycle tương ứng; đừng mặc định endpoint đó luôn được cho phép.

## 4. Kiểm tra HTTP server: healthy và ready

Từ máy host, kiểm tra hai endpoint:

~~~bash
curl -i http://127.0.0.1:9090/-/healthy
curl -i http://127.0.0.1:9090/-/ready
~~~

Trên Windows PowerShell, có thể sử dụng:

~~~powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:9090/-/healthy'
Invoke-WebRequest -Uri 'http://127.0.0.1:9090/-/ready'
~~~

Khi ổn định, hai endpoint thường trả **HTTP 200** kèm thông báo ngắn. Trong một số thời điểm khởi tạo, `/-/ready` có thể trả HTTP không thành công (thường là `503 Service Unavailable`) cho đến khi server sẵn sàng. Nếu `/-/healthy` OK nhưng `/-/ready` chưa OK, hãy xem logs và tình trạng TSDB/startup; **không sửa nhãn scrape** khi chưa chứng minh vấn đề nằm ở scrape.

| Kết quả | Kết luận hợp lý | Hành động |
| --- | --- | --- |
| Không kết nối được cổng `9090` | Web listener chưa truy cập được ở địa chỉ đó | Kiểm tra container, port mapping, network, log |
| `/-/healthy` không thành công | Health của server/HTTP listener có vấn đề | Kiểm tra quá trình khởi động và logs |
| `/-/healthy` HTTP 200, `/-/ready` chưa HTTP 200 | Server có thể đang startup, tải WAL/TSDB hoặc chưa sẵn sàng | Xem logs, disk và startup errors; thử lại sau khi xử lý nguyên nhân |
| Cả hai HTTP 200 | Server còn sống và sẵn sàng nhận truy vấn | Tiếp tục kiểm tra `/targets` và self-scrape |
| Cả hai HTTP 200, target `DOWN` | Readiness không đồng nghĩa scrape thành công | Kiểm tra riêng cấu hình target và lỗi scrape |

**Ý nghĩa readiness:** dùng `/-/ready` cho readiness probe của hệ thống điều phối phù hợp; mục đích là cho biết khi nào server sẵn sàng phục vụ lưu lượng truy vấn. **Ý nghĩa health:** `/-/healthy` cho biết tiến trình/server đang phản hồi. Không dùng hai endpoint này để thay thế điều kiện giám sát nghiệp vụ, alerting rules hoặc kiểm chứng đường thu thập metrics.

### 4.1. Kiểm tra thông tin phiên bản và runtime qua API

Ngoài giao diện, Prometheus có API để tìm hiểu chính server:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo
~~~

`/api/v1/status/buildinfo` thường trả JSON về phiên bản, revision và thông tin build. `/api/v1/status/runtimeinfo` cung cấp thông tin runtime tùy phiên bản như start time hoặc trạng thái nạp cấu hình. Những endpoint này giúp xác nhận bạn đang truy cập đúng Prometheus instance, đặc biệt khi có nhiều môi trường hoặc reverse proxy.

## 5. Mở giao diện Prometheus và xem danh sách targets

Truy cập từ máy host:

~~~text
http://127.0.0.1:9090/
~~~

Trang này cung cấp giao diện chạy PromQL (tùy phiên bản có thể được gọi là **Query**, **Graph** hoặc **Expression browser**), cùng các khu vực xem trạng thái. Tìm **Targets / Target health** trong phần trạng thái; đường dẫn thường có thể mở trực tiếp:

~~~text
http://127.0.0.1:9090/targets
~~~

Tên và vị trí menu có thể thay đổi giữa các phiên bản Prometheus; sử dụng URL trực tiếp hoặc điều hướng tương ứng với giao diện đang mở.

### 5.1. Kỳ vọng sau lần scrape đầu tiên

Với cấu hình ở phần 3, bạn nên thấy một target:

| Trường trên Targets page | Giá trị kỳ vọng |
| --- | --- |
| Job | `prometheus` |
| Endpoint | `http://localhost:9090/metrics` |
| Labels | Ít nhất `job="prometheus"` và `instance="localhost:9090"` |
| Health | **UP** |
| Last Scrape | Có thời điểm scrape gần đây |
| Scrape Duration | Thời gian HTTP scrape thực tế |
| Last Error | Rỗng khi lần scrape hiện tại thành công |

Khi mới khởi động, target có thể chưa hiện kết quả scrape ngay lập tức. **Một target xuất hiện trong danh sách chưa có nghĩa lần scrape đầu đã hoàn tất.** Sau một hoặc vài chu kỳ 15 giây, trang Targets cần có trạng thái và thời điểm scrape.

Không có mục `prometheus` trong danh sách? Kiểm tra `prometheus.yml` đã mount đúng đường dẫn hay chưa, job có đúng tên, config đã nạp chưa và có thông báo lỗi cấu hình trong logs không.

### 5.2. Hiểu hai labels mặc định

Trong self-scrape:

~~~text
up{job="prometheus",instance="localhost:9090"} 1
~~~

- `job` định danh nhóm scrape từ `job_name`.
- `instance` thường là địa chỉ target sau các bước target relabeling; có thể được thay theo cấu hình.

Metric `up` do Prometheus tạo cho target được theo dõi: `1` nghĩa là **lần scrape thành công**, `0` nghĩa là **lần scrape thất bại**. Nó không trả lời “dịch vụ có phục vụ yêu cầu kinh doanh đúng không?”.

## 6. Chứng minh self-scrape bằng PromQL

Tại giao diện Query/Graph, nhập:

~~~promql
up{job="prometheus"}
~~~

Nếu lần scrape gần nhất thành công, sẽ có một instant-vector sample với value **1** và các labels tương ứng. Nếu truy vấn ra **rỗng**, có thể chưa có sample, selector labels không khớp hoặc target không còn được quản lý; **rỗng khác với `up = 0`**.

Tiếp theo, thử:

~~~promql
# Đếm số target có series up trong job
count(up{job="prometheus"})

# Chỉ giữ target đang UP
up{job="prometheus"} == 1

# Thời điểm Unix seconds của sample up được chọn
timestamp(up{job="prometheus"})

# Mẫu up được chọn đã cũ bao nhiêu giây?
time() - timestamp(up{job="prometheus"})
~~~

Giải thích:

- Với **một** target self-scrape được quản lý và có series hiện hành, `count(...)` thường trả **1**.
- Biểu thức `up == 1` là **bộ lọc**; nếu target `up = 0`, nó không trả phần tử đó (trừ khi dùng chế độ so sánh `bool`), không trả số `0`.
- `timestamp(up)` trả timestamp của **sample gốc** mà instant selector đang chọn, ở đơn vị Unix seconds.
- `time() - timestamp(up)` giúp biết độ cũ của mẫu tại thời điểm đánh giá. Do chu kỳ scrape, độ cũ không nhất thiết bằng `0`.

### 6.1. Xác minh Prometheus đang công bố chính metrics của nó

Mở endpoint:

~~~text
http://127.0.0.1:9090/metrics
~~~

Bạn sẽ thấy **exposition text** gồm các metric tự giám sát; một vài metric hữu ích thường gồm:

| Metric | Ý nghĩa |
| --- | --- |
| `prometheus_build_info` | Thông tin về bản build Prometheus, thường có labels phiên bản |
| `process_start_time_seconds` | Thời điểm tiến trình được khởi chạy, tính theo Unix seconds |
| `process_resident_memory_bytes` | Dung lượng bộ nhớ cư trú của tiến trình |
| `prometheus_tsdb_head_series` | Số series hiện tại trong vùng head của TSDB |
| `prometheus_http_requests_total` | Số HTTP requests Prometheus đã phục vụ, nếu phiên bản đang dùng xuất metric này |

Các metric có thể khác nhau theo phiên bản và cấu hình. Không cần nhìn thấy đúng mọi tên ở bảng trên để coi self-scrape thành công; **`up{job="prometheus"}`** và trạng thái target là hai dấu hiệu trực tiếp nhất.

Prometheus scrape endpoint `/metrics` của chính nó giống như scrape một ứng dụng thông thường. Khi quá trình này thành công, các metrics tự giám sát trở thành **time series lưu trong TSDB**, có thể truy vấn lại bằng PromQL:

~~~promql
prometheus_build_info
prometheus_tsdb_head_series
process_resident_memory_bytes
~~~

**Đọc đúng ý nghĩa:** một metric xuất hiện ở `/metrics` chỉ chứng minh **server đang công bố metric**. Metric đó xuất hiện trong kết quả PromQL sau self-scrape mới là dấu hiệu metric đã được thu thập và ingest thành dữ liệu truy vấn được.

### 6.2. Các metric tự động liên quan đến quá trình scrape

Prometheus tạo thêm các series cho mỗi target, ví dụ:

~~~promql
scrape_duration_seconds{job="prometheus"}
scrape_samples_scraped{job="prometheus"}
scrape_samples_post_metric_relabeling{job="prometheus"}
~~~

- `scrape_duration_seconds` cho biết thời gian scrape gần nhất (đơn vị giây).
- `scrape_samples_scraped` phản ánh số samples được target đưa ra ở lần scrape.
- `scrape_samples_post_metric_relabeling` phản ánh số samples còn lại sau metric relabeling trước ingest (khi metric này có mặt).

Trong lab không có metric relabeling, hai số lượng samples thường gần hoặc bằng nhau, tùy các chi tiết triển khai và phiên bản. Nếu self-scrape `UP` nhưng `scrape_duration_seconds` tăng sát `scrape_timeout`, đó là tín hiệu cần xem hiệu năng endpoint và số lượng samples.

### 6.3. Có bao nhiêu samples sau lần scrape đầu?

Một sample không phải một request. Nếu `/metrics` công bố 500 series và Prometheus scrape mỗi 15 giây, lý thuyết có thể phát sinh nhiều trăm samples trong một vòng scrape. Cách hình dung dữ liệu:

~~~text
Series: up{job="prometheus",instance="localhost:9090"}
  (t1, 1) → (t2, 1) → (t3, 1) ...

Series: prometheus_tsdb_head_series{job="prometheus",instance="localhost:9090"}
  (t1, 715) → (t2, 729) → (t3, 738) ...
~~~

Các số trong ví dụ là **minh họa**, không phải số liệu cần trùng tuyệt đối. Time series được xác định bởi tên metric và bộ labels, còn các samples mang timestamp và value. Nếu labels đổi giữa các lần scrape, Prometheus có thể tạo series mới, ảnh hưởng cardinality và truy vấn dài hạn.

## 7. Xác minh bằng HTTP API thay vì chỉ nhìn giao diện

Khi làm việc trên server không có desktop, bạn có thể dùng HTTP API. Các lệnh sau dùng cú pháp shell quen thuộc:

~~~bash
# Kiểm tra endpoint health bằng HTTP status.
curl -i http://127.0.0.1:9090/-/healthy

# Kiểm tra readiness.
curl -i http://127.0.0.1:9090/-/ready

# Truy vấn metric up.
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'

# Kiểm tra thông tin targets.
curl -fsS http://127.0.0.1:9090/api/v1/targets
~~~

Với PowerShell 5.1, có thể dùng `Invoke-RestMethod`; URL query ở ví dụ được encode sẵn để tránh vấn đề ký tự đặc biệt:

~~~powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:9090/api/v1/query?query=up%7Bjob%3D%22prometheus%22%7D'
Invoke-RestMethod -Uri 'http://127.0.0.1:9090/api/v1/targets'
~~~

### 7.1. Đọc JSON trả về từ query

Ví dụ một phản hồi thành công (timestamp là minh họa):

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "prometheus",
          "instance": "localhost:9090"
        },
        "value": [1700000000, "1"]
      }
    ]
  }
}
~~~

- `status: "success"` cho biết API đã thực thi request thành công.
- `resultType: "vector"` là kiểu instant vector của PromQL.
- `metric` chứa tên metric và labels của series.
- `value[0]` là Unix timestamp theo **giây**.
- `value[1]` là giá trị float biểu diễn dưới dạng **chuỗi JSON**, ở đây `"1"`.

Một API trả HTTP 200 và `status: "success"` nhưng `result: []` vẫn có thể nghĩa là **query không tìm thấy series khớp**. Thành công ở tầng HTTP/API khác với có đủ dữ liệu ở tầng time series.

### 7.2. Xác nhận target qua API

`/api/v1/targets` có thể chứa các trường như `activeTargets`, `labels`, `discoveredLabels`, `scrapeUrl`, `lastScrape`, `lastError` và `health` (các trường cụ thể phụ thuộc phiên bản/API).

Đối với self-scrape:

~~~json
{
  "labels": {
    "job": "prometheus",
    "instance": "localhost:9090"
  },
  "scrapeUrl": "http://localhost:9090/metrics",
  "health": "up",
  "lastError": ""
}
~~~

Đoạn trên là **một đối tượng rút gọn minh họa**, không phải toàn bộ JSON response. Trường `health: "up"` là trạng thái trong API target; metric `up` của PromQL lại là số `1`. Đây là hai cách xem cùng hoạt động scrape ở hai bề mặt khác nhau.

## 8. Sau self-scrape: kiểm tra lịch sử và TSDB

Khi đã có nhiều lần scrape, truy vấn:

~~~promql
# Số lần quan sát up trong 5 phút qua
count_over_time(up{job="prometheus"}[5m])

# Tỷ lệ các lần scrape thành công theo mẫu đã thu
avg_over_time(up{job="prometheus"}[5m])

# Giá trị lớn nhất về số series head trong 10 phút
max_over_time(prometheus_tsdb_head_series[10m])
~~~

Với `scrape_interval: 15s` và một target hoạt động đều, thường có khoảng **4 samples/phút** cho mỗi series, nhưng jitter, thời điểm đánh giá, khởi động mới và scrape lỗi có thể khiến con số không chính xác tuyệt đối.

### 8.1. Vì sao có samples mà Graph chưa thành đường?

Ngay sau khởi động, chỉ có một sample thì giao diện có thể hiển thị **một điểm** hoặc không đủ dữ liệu để vẽ xu hướng. Hàm `rate(counter[5m])` cần ít nhất hai samples thích hợp. Đối với các metric tự giám sát dạng Counter, hãy chờ nhiều lần scrape, sau đó chọn time range phù hợp mới vẽ được tốc độ có ý nghĩa.

Ví dụ:

~~~promql
# Đọc mức dùng bộ nhớ hiện tại, đơn vị bytes.
process_resident_memory_bytes

# Đọc biến động trong 10 phút, phù hợp cho Gauge.
max_over_time(process_resident_memory_bytes[10m])

# Số series hiện hành trong vùng head.
prometheus_tsdb_head_series
~~~

Không dùng `rate()` trên Gauge chỉ vì muốn biểu đồ thay đổi; `rate()` dành cho Counter, có cơ chế xử lý giá trị giảm như reset. Với Gauge, dùng `avg_over_time()`, `max_over_time()` hoặc `delta()` tùy câu hỏi.

### 8.2. Dữ liệu lưu ở đâu?

Prometheus local TSDB thường sử dụng **head**, **WAL** và các **block** dữ liệu trên đĩa. Trong Compose của lab, volume `prometheus-data` gắn vào `/prometheus` để giữ dữ liệu khi container được tạo lại, tùy cách bạn thực hiện thao tác.

~~~mermaid
flowchart LR
    A["Self-scrape /metrics"] --> B["Samples trong head và WAL"]
    B --> C[("TSDB blocks / retention")]
    B --> Q["PromQL: dữ liệu gần"]
    C --> Q
    Q --> G["Giao diện Prometheus / Grafana"]
~~~

`docker compose down` **không xóa named volumes theo mặc định**, nên dữ liệu thường được giữ. Lệnh có tùy chọn xóa volumes có thể xóa dữ liệu TSDB của lab; tránh dùng khi chưa có chủ đích và không sử dụng trên dữ liệu cần giữ.

**Grafana không thay thế TSDB:** sau này khi kết nối Grafana, Prometheus vẫn lưu series; Grafana gọi HTTP API để vẽ biểu đồ. Trong mạng Compose chung, Grafana dùng URL Prometheus data source như `http://prometheus:9090`, thay vì `localhost:9090` ở bên trong container Grafana.

## 9. Tự giám sát chính mình có giới hạn gì?

Self-scrape phù hợp để kiểm tra installation và giám sát sức khỏe khi server **đang hoạt động**. Nhưng một Prometheus **đã ngừng hoàn toàn** sẽ không còn tự scrape, đánh giá rule hay gửi alert của chính nó. Vì vậy, không thể chỉ dựa vào một alert local `up{job="prometheus"} == 0` của **chính server bị tắt** để đảm bảo có thông báo khi toàn bộ tiến trình Prometheus chết.

Khi cần giám sát production:

- Dùng hệ thống giám sát bên ngoài hoặc một Prometheus/agent độc lập để kiểm tra readiness, sự hiện diện hoặc HTTP probe từ bên ngoài.
- Xem xét triển khai Prometheus redundant/HA với cách phối hợp alerting và truy vấn phù hợp; hai Prometheus độc lập không mặc nhiên nhân bản TSDB cục bộ cho nhau.
- Theo dõi tài nguyên máy và TSDB (`prometheus_tsdb_head_series`, bộ nhớ, CPU, dung lượng ổ), mức scrape samples, thời gian query và lỗi rule.
- Dùng Alertmanager để nhóm/định tuyến thông báo khi alerting rules firing; giữ receiver hoạt động ngay cả trong tình huống một node giám sát gặp sự cố.

Self-scrape là **điểm bắt đầu xác minh**, không phải phương án giám sát tính sẵn sàng từ bên ngoài hoàn chỉnh.

## 10. Xử lý sự cố theo dấu hiệu cụ thể

| Triệu chứng | Điều cần kiểm tra | Hướng khắc phục |
| --- | --- | --- |
| `docker compose ps` cho thấy container đã thoát | `docker compose logs prometheus`, đường dẫn YAML, cú pháp flags, quyền volume | Sửa cấu hình/arguments và khởi động lại |
| Không mở được `http://127.0.0.1:9090` | Port mapping, cổng có bị ứng dụng khác chiếm, Docker/host firewall | Xác định đúng listener và cổng publish |
| `/-/healthy` OK, `/-/ready` lỗi | Logs startup, kiểm tra khả năng mở TSDB, WAL, disk và quyền ghi | Giải quyết nguyên nhân startup/readiness, kiểm tra lại endpoint |
| Giao diện mở, Targets không có job `prometheus` | File cấu hình có đúng không, mount đúng không, config đã reload chưa | Kiểm tra `scrape_configs` và trạng thái nạp cấu hình |
| Job `prometheus` hiện nhưng health `DOWN` | `lastError`, target address, `metrics_path`, timeout | Sửa target; dùng `localhost:9090` từ bên trong Prometheus |
| `up{job="prometheus"}` trả `0` | Scrape target thất bại | Dùng Targets và `/api/v1/targets` tìm lỗi cụ thể |
| Query `up` không có kết quả | Chưa scrape lần đầu, tên job/labels khác, target biến mất | Kiểm tra target list, raw query `up` không lọc và chờ scrape |
| Raw `/metrics` có số liệu nhưng PromQL không thấy | Job không scrape, metric relabeling loại bỏ, thiếu samples | Kiểm tra `up` và `scrape_samples_*` |
| `rate()` trả rỗng | Cửa sổ chưa có đủ hai samples | Đợi thêm scrape và chọn range hợp lý |
| UI/API chậm khi chạy lab | CPU/RAM/đĩa, số series, queries, retention | Kiểm tra tài nguyên và query, loại labels/cardinality quá cao |
| `up=1` nhưng số liệu trống ở Grafana | PromQL selector, range/timezone, Grafana data source URL | Thử query trong Prometheus trước rồi kiểm tra Grafana |
| Dữ liệu cũ không còn | TSDB retention, volume, backup hoặc remote backend | Kiểm tra chính sách lưu trữ và đường dẫn volume |

### 10.1. Quy trình kiểm tra trong một phút

Khi cài đặt lần đầu, có thể kiểm tra theo trình tự:

1. `docker compose ps`: tiến trình còn chạy.
2. `GET /-/healthy`: nhận HTTP 200.
3. `GET /-/ready`: nhận HTTP 200.
4. Mở `/targets`: job `prometheus` có một target và trạng thái `UP`.
5. Chạy PromQL `up{job="prometheus"}`: có sample với value `1`.
6. Mở `/metrics` và truy vấn `prometheus_build_info`: server công bố và ingest metrics của mình.
7. Xem `timestamp(up{job="prometheus"})` và `scrape_duration_seconds`: sample và lần scrape có thời gian hợp lý.
8. Đợi thêm các lần scrape rồi dùng `count_over_time(up{job="prometheus"}[5m])` để xác nhận lịch sử được lưu.

Nếu một bước thất bại, xử lý ngay **chặng đầu tiên có vấn đề**; kết quả của bước sau không thể thay thế bằng phỏng đoán.

## 11. Liên hệ với các bước vận hành tiếp theo

| Tính năng sẽ học tiếp | Vì sao cần xác minh installation trước? |
| --- | --- |
| **Exporter và instrumentation** | Khi self-scrape đã UP, có cơ sở để phân biệt lỗi Prometheus với lỗi target mới |
| **Service discovery và relabeling** | Biết target labels và vòng đời scrape trước khi thêm cơ chế chọn targets động |
| **Metric design và cardinality** | Đo được số series/samples ở baseline trước khi mở rộng nhãn |
| **PromQL** | Có dữ liệu đáng tin cậy để thử instant/range selectors, `rate()` và aggregation |
| **Recording/alerting rules** | Rule cần Prometheus chạy, đọc được samples và đánh giá theo lịch; Alertmanager là tầng gửi thông báo |
| **TSDB/retention** | Có thể xác định đường dữ liệu, volume và mức tăng samples trước khi điều chỉnh retention |
| **Grafana** | Có data source Prometheus UP và truy vấn chính xác để vẽ dashboard |

Trước khi cho phép nhiều người truy cập, cần thiết kế bảo mật phù hợp: hạn chế bind cổng, áp dụng TLS/xác thực tại ranh giới mạng khi cần, kiểm soát quyền query/API và tránh đưa secrets hoặc dữ liệu định danh cá nhân vào labels/metadata metrics.

## 12. Bài tập thực hành và tự kiểm tra

**Bài tập 1 — Xác minh vòng self-scrape.** Dựng lab với `scrape_interval: 15s`. Ghi lại kết quả `/-/healthy`, `/-/ready`, `/targets`, `up` và `timestamp(up)`. Giải thích từng kết quả kiểm tra được điều gì.

**Bài tập 2 — Đọc raw và stored metrics.** So sánh `http://127.0.0.1:9090/metrics` với kết quả PromQL `prometheus_build_info`. Vì sao một phía có exposition text còn phía kia trả instant vector?

**Bài tập 3 — Mất target có chủ đích trong lab.** Trong bản sao cấu hình lab, thay target thành `localhost:9191` (khi không có dịch vụ lắng nghe ở cổng này), kiểm tra cấu hình và restart Prometheus. Phỏng đoán kết quả `/-/ready` và `up{job="prometheus"}`; quan sát `lastError` ở `/targets`. Sau đó khôi phục `localhost:9090` và xác minh `UP`. Việc đổi target chỉ thực hiện trong lab, tránh làm mất giám sát production.

**Bài tập 4 — Kiểm tra cửa sổ thời gian.** Sau lần scrape đầu tiên, chạy `count_over_time(up{job="prometheus"}[5m])`. Quan sát thêm vài lần scrape, chạy lại và giải thích vì sao số lượng samples thay đổi theo thời gian và không nhất thiết đúng 20.

**Bài tập 5 — Kết nối Grafana.** Nếu có Grafana trong Docker Compose cùng network với Prometheus, cấu hình data source URL `http://prometheus:9090` và tạo panel `up{job="prometheus"}`. Giải thích vì sao `localhost` từ container Grafana không trỏ tới Prometheus.

### 12.1. Câu hỏi tự đánh giá

1. `docker compose ps` hiện `Up` nhưng `/-/ready` trả `503`. Bạn kiểm tra gì trước?
2. `/-/ready` trả HTTP 200 nhưng target `prometheus` báo `DOWN`. Hai kết quả có mâu thuẫn không?
3. Khi Prometheus vừa khởi động, tại sao `up{job="prometheus"}` có thể chưa trả kết quả?
4. Vì sao `up=1` không chứng minh các ứng dụng được giám sát đang đáp ứng SLO?
5. `count(up{job="prometheus"})` và `up{job="prometheus"} == 1` trả lời hai câu hỏi khác nhau như thế nào?
6. Prometheus `/metrics` có dữ liệu nhưng PromQL `prometheus_build_info` rỗng. Những chặng nào cần kiểm tra?
7. Timestamp trong HTTP API `value[0]` được biểu diễn theo đơn vị nào? Nó có nhất thiết bằng lúc người dùng nhấn Query?
8. Sự khác nhau giữa `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` là gì?
9. Tại sao Prometheus đã chết hoàn toàn không thể dựa vào alerting rule của chính nó để bảo đảm gửi thông báo?
10. Trường nào trong Targets page giúp giải thích lần scrape thất bại?
11. Tại sao chỉ đổi thời gian refresh Grafana không thể khiến Prometheus tạo đủ samples cho `rate(...[5m])`?
12. Khi một label mới tạo quá nhiều series, metrics tự giám sát nào giúp phát hiện sức ép trước khi kiểm tra schema?

**Đáp án định hướng:** (1) Logs, TSDB/WAL, quyền ghi và startup. (2) Không; readiness kiểm tra server, targets kiểm tra scrape. (3) Chưa hoàn tất chu kỳ scrape hoặc selector chưa khớp. (4) Scrape endpoint không đảm bảo nghiệp vụ đúng. (5) `count` đếm số series; `== 1` lọc những series đang UP. (6) Exposition → target/discovery → metric relabel → TSDB/query. (7) Unix seconds; sample có thể được scrape trước thời điểm query. (8) Trước và sau metric relabeling. (9) Server chết không chạy rule/không gửi alert. (10) Last Error. (11) Refresh là lịch truy vấn, không thay số samples đã scrape. (12) `prometheus_tsdb_head_series` và các metric lượng samples/scrape.

**Điểm cần nhớ:** một Prometheus cài đặt đúng cần vượt qua cả **health, readiness, self-target UP và có samples truy vấn được**. Khi đã chứng minh vòng `Prometheus → /metrics của chính nó → TSDB → PromQL/UI`, bạn có đường kiểm tra chuẩn để mở rộng sang exporter, Grafana, alerting và tối ưu cardinality ở những bước vận hành tiếp theo.
