# Nạp lại bằng SIGHUP hoặc HTTP khi đã bật khả năng tương ứng

## 1. Vì sao phải nạp lại cấu hình Prometheus?

Prometheus đọc cấu hình từ tệp YAML, thường là `prometheus.yml`, để xác định **đối tượng được scrape**, chu kỳ thu thập, service discovery, target/metric relabeling, nhóm luật ghi và cảnh báo, cũng như các tích hợp liên quan. Khi người vận hành sửa tệp trên đĩa, **tiến trình Prometheus đang chạy không mặc nhiên áp dụng mọi thay đổi ngay lập tức**. Cần kích hoạt thao tác **reload** (nạp lại cấu hình) qua một trong hai cơ chế chính:

1. **Gửi tín hiệu `SIGHUP`** đến **tiến trình Prometheus**.
2. **Gửi HTTP `POST /-/reload`**, nhưng **chỉ khi tiến trình đã khởi động với `--web.enable-lifecycle`**.

Đây là nội dung của chương **Cấu hình** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Reload giúp vận hành các thay đổi scrape, discovery/relabeling và recording/alerting rules mà không cần cố ý dừng rồi khởi động Prometheus. Tuy nhiên, phải hiểu giới hạn của reload, xác minh kết quả và kiểm soát quyền gửi lệnh quản trị qua HTTP.

### Sau bài học, người đọc có thể

- Phân biệt **sửa tệp**, **kiểm tra cấu hình**, **reload** và **restart**.
- Dùng `promtool` kiểm tra cú pháp cấu hình/rules trước khi áp dụng.
- Reload trên Linux/systemd hoặc trong Docker Compose bằng `SIGHUP`.
- Bật và sử dụng HTTP reload **chỉ trong mạng quản trị được bảo vệ**.
- Xác minh bằng log, self-metrics, API cấu hình và các target/rules thực tế.
- Khôi phục bản cấu hình an toàn khi reload thất bại hoặc thay đổi đúng cú pháp nhưng sai nghiệp vụ.

Nguồn chính thức: [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) và [Prometheus management API](https://prometheus.io/docs/prometheus/latest/management_api/).

## 2. Reload khác restart như thế nào?

| Hành động | Chuyện gì xảy ra? | Có đổi startup flags được không? | Ảnh hưởng thường gặp |
| --- | --- | --- | --- |
| Chỉnh `prometheus.yml` trên đĩa | Thay nội dung file, tiến trình cũ vẫn có thể đang dùng cấu hình trước đó | Không | Chưa có thay đổi runtime nếu chưa reload |
| `promtool check config` | Phân tích/kiểm tra file để tìm cấu hình sai | Không | Không sửa trạng thái server đang chạy |
| **Reload** | Tiến trình đang chạy thử nạp cấu hình và rule files mới | **Không** | Không chủ động restart server; target/rules có thể thay đổi |
| **Restart** | Dừng tiến trình và khởi động lại | **Có**, nếu lệnh chạy được cập nhật | Có khoảng gián đoạn tiến trình, scrape có thể bỏ lỡ mẫu |
| **Recreate container** | Tạo container mới với image/command/mounts của Compose | **Có** | Có thể áp dụng thay đổi Compose và command; cần đảm bảo TSDB volume được giữ |

**Reload không phải hot-reload mọi cài đặt của chương trình.** Các tùy chọn truyền trên dòng lệnh, ví dụ `--web.enable-lifecycle`, `--storage.tsdb.path`, `--storage.tsdb.retention.time` và một số cờ web/storage, được quyết định lúc **khởi động**. Khi sửa các cờ này trong Docker Compose hay systemd unit, phải **khởi động lại/recreate** theo cách quản lý tiến trình tương ứng.

Nếu file YAML mới **không hợp lệ**, Prometheus báo lỗi reload và **tiếp tục dùng cấu hình hợp lệ trước đó**. Điều này giúp giảm rủi ro nhưng không phải lý do bỏ bước kiểm thử: một file *hợp lệ về cú pháp* vẫn có thể trỏ tới target sai, làm mất nhãn, thay đổi cảnh báo hoặc khiến dashboard không còn khớp.

### Luồng thay đổi khuyến nghị

```mermaid
flowchart TD
    A["Sửa cấu hình / rule files"] --> B["promtool check config<br/>và check rules"]
    B --> C{"Kiểm tra đạt?"}
    C -->|Không| D["Sửa lỗi, không reload"]
    D --> A
    C -->|Có| E{"Chỉ đổi tệp cấu hình<br/>có thể reload?"}
    E -->|Không, đổi startup flag| F["Lên kế hoạch restart/recreate"]
    E -->|Có| G["Gửi SIGHUP<br/>hoặc POST /-/reload khi được bật"]
    G --> H["Kiểm tra HTTP/log<br/>và reload self-metrics"]
    H --> I{"Cấu hình mới đã<br/>được áp dụng đúng?"}
    I -->|Không| J["Phân tích lỗi / khôi phục<br/>bản cấu hình trước"]
    J --> B
    I -->|Có| K["Kiểm tra targets,<br/>rules, PromQL, alerts"]
```

## 3. Ví dụ tệp cấu hình trước khi reload

Giả sử server Prometheus chạy cùng mạng Docker với ứng dụng `api`, còn chính Prometheus tự xuất metrics tại `localhost:9090` **bên trong container**. Nội dung `prometheus.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: api
    metrics_path: /metrics
    scrape_timeout: 10s
    static_configs:
      - targets: ["api:8000"]
        labels:
          environment: lab
```

Trong bản mẫu:

- `global.scrape_interval: 30s` đặt chu kỳ scrape mặc định; từng job có thể ghi đè.
- `evaluation_interval: 30s` quy định chu kỳ đánh giá rule mặc định.
- `rule_files` yêu cầu Prometheus đọc các tệp luật bên trong container.
- Job `prometheus` tự scrape server; job `api` scrape ứng dụng qua Docker service DNS.
- `scrape_timeout: 10s` không được vượt `scrape_interval` tương ứng.

**Bài toán thay đổi:** muốn lấy mẫu thường xuyên hơn, đổi:

```diff
 global:
-  scrape_interval: 30s
+  scrape_interval: 15s
   evaluation_interval: 30s
```

Sau khi lưu tệp, **không kết luận interval đã đổi** chỉ vì nội dung file trên host đã mới. Cần `promtool` kiểm tra, gửi reload và xác minh cấu hình đang chạy.

### Kiểm tra file thực sự được tiến trình sử dụng

Startup flag `--config.file` quyết định file được Prometheus đọc. Đường dẫn bên trong container **có thể khác** đường dẫn ở máy host do bind mount; hãy kiểm tra các mount và startup args của service. Ví dụ Compose có mount:

```yaml
volumes:
  - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
  - ./prometheus/rules:/etc/prometheus/rules:ro
command:
  - "--config.file=/etc/prometheus/prometheus.yml"
  - "--storage.tsdb.path=/prometheus"
```

Chỉnh `./prometheus/prometheus.yml` trên host làm tệp bind-mounted trong container đổi nội dung; **đổi file không tự kích hoạt reload**. Nếu file được **COPY vào image** khi build thay vì bind mount, cần tạo image/container mới để đưa nội dung mới vào runtime — reload tiến trình cũ không tự lấy file từ image mới.

## 4. Bước bắt buộc: kiểm tra cấu hình bằng promtool

Trước khi tác động vào tiến trình đang chạy, kiểm tra cú pháp và các rule file tham chiếu.

### Trên Linux hoặc máy có promtool

```bash
promtool check config /etc/prometheus/prometheus.yml

# Có thể kiểm tra một tệp rule riêng:
promtool check rules /etc/prometheus/rules/alerts.yml
```

`promtool check config` kiểm tra cấu hình theo schema hỗ trợ của phiên bản promtool và kiểm tra rule files được tham chiếu (trừ khi dùng tùy chọn bỏ qua tương ứng). `promtool check rules` hữu ích khi thay đổi luật cảnh báo/ghi và muốn kiểm tra riêng. Chạy **promtool cùng phiên bản với server** hoặc tương thích sát với cấu hình của server; một bản promtool quá cũ có thể không hiểu các field mới.

### Trong Docker Compose

Giả sử service tên `prometheus` đang chạy và tệp đã được mount tại `/etc/prometheus/prometheus.yml`:

```powershell
docker compose exec prometheus /bin/promtool check config /etc/prometheus/prometheus.yml
```

Nếu server chưa chạy, có thể dùng container tạm với cùng định nghĩa service và bind mounts:

```powershell
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

Chỉ tiếp tục khi lệnh trả **exit code 0** và không báo lỗi. Các lệnh trên không kiểm tra được việc hostname `api:8000` có kết nối được, chứng chỉ TLS còn hạn hoặc quyền truy cập remote write có đúng. Đây là **kiểm tra tĩnh**; cần xác minh runtime sau reload.

### Lỗi thường gặp khi check config

| Lỗi | Vì sao xảy ra | Hướng xử lý |
| --- | --- | --- |
| YAML thụt lề sai | Cấu trúc `scrape_configs` hoặc `static_configs` không hợp lệ | Sửa mức thụt lề, không chèn tab |
| Field không được hỗ trợ | Dùng cấu hình của Prometheus mới trên binary cũ | Kiểm tra phiên bản đang vận hành và tài liệu tương ứng |
| Không đọc được rule file | Mount sai đường dẫn, thiếu file hoặc quyền đọc | Kiểm tra đường dẫn bên trong runtime và quyền file |
| Biểu thức PromQL trong rule sai | Thiếu ngoặc, matcher hoặc hàm không được hỗ trợ | Chạy `promtool check rules`, sửa biểu thức |
| `scrape_timeout` lớn hơn interval | Cấu hình thời gian không hợp lệ | Giảm timeout hoặc tăng interval |

## 5. Reload bằng SIGHUP: cơ chế phổ biến trên Linux

`SIGHUP` là tín hiệu POSIX được Prometheus xử lý để nạp lại cấu hình. Điểm quan trọng là gửi tín hiệu **tới tiến trình Prometheus thực sự** chứ không phải tới một wrapper shell, process không liên quan hoặc một container khác.

### Cách 1 — Server Linux chạy dưới systemd

Với service có tên `prometheus.service`:

```bash
sudo systemctl kill --signal=HUP --kill-whom=main prometheus.service
```

Lệnh yêu cầu systemd gửi `SIGHUP` tới **tiến trình chính** của service, không dừng service. Tên unit có thể khác giữa các bản cài. Lệnh `systemctl reload prometheus` **chỉ hoạt động nếu unit có hành vi reload phù hợp**, ví dụ `ExecReload`; không được giả định mọi unit đều đã cấu hình sẵn.

Nếu quản lý tiến trình thủ công và đã xác nhận PID chính xác, có thể dùng:

```bash
kill -HUP "$PROMETHEUS_PID"
```

Biến `PROMETHEUS_PID` trong ví dụ là **PID được người quản trị xác minh**, không phải PID đoán hoặc `1` theo thói quen. Nếu Prometheus đang chạy trong container, PID ở host và PID trong container có thể khác nhau.

### Cách 2 — Prometheus chạy trong Docker Compose

Giả sử `compose.yaml` có service tên `prometheus`, container chạy Prometheus trực tiếp làm tiến trình chính. Trên host:

```powershell
docker compose kill --signal=SIGHUP prometheus
```

Dù tên lệnh là `kill`, tham số `--signal=SIGHUP` gửi **SIGHUP**, không mặc định là `SIGKILL`. Nếu process chính xử lý tín hiệu đúng, Prometheus sẽ **reload và tiếp tục chạy**. Không bỏ tham số signal: `docker compose kill prometheus` mặc định gửi tín hiệu kết thúc mạnh và không phải cách reload.

Có thể kiểm tra container vẫn đang chạy và xem log:

```powershell
docker compose ps prometheus
docker compose logs --tail=100 prometheus
```

**Điều kiện:** image/entrypoint phải chuyển tín hiệu tới đúng tiến trình Prometheus. Nếu Compose dùng wrapper như `sh -c "prometheus ..."` nhưng không dùng `exec`, PID 1 có thể là shell, việc gửi SIGHUP cho container không đảm bảo Prometheus nhận được. Ưu tiên cấu hình `command` dạng exec và kiểm tra log kết quả.

### Cách 3 — Container độc lập

Nếu có container Prometheus riêng với tên đã được xác minh:

```bash
docker kill --signal=HUP prometheus-server
```

Ở đây `prometheus-server` là **tên container ví dụ**, không phải tên service bắt buộc. Cách gửi tín hiệu tương tự Compose. Đây là thao tác reload **một tiến trình/container**, không phải thay đổi file trên host hay rollout các replica khác.

## 6. Reload qua HTTP: phải bật quyền lifecycle ngay từ startup

Prometheus có endpoint quản trị `/-/reload`. Để sử dụng, server phải được **khởi động với startup flag**:

```text
--web.enable-lifecycle
```

Flag này **không được bật mặc định**. Khi không bật, HTTP reload **không khả dụng** dù `/api/v1/query` và giao diện web vẫn hoạt động. Phương thức phù hợp là **POST**, không phải GET:

```bash
curl --request POST http://127.0.0.1:9090/-/reload
```

Trên Windows PowerShell:

```powershell
curl.exe -i -X POST http://127.0.0.1:9090/-/reload
```

`-i` giúp xem **HTTP status** và nội dung phản hồi, kể cả khi có lỗi. Phản hồi thành công chứng tỏ server đã chấp nhận yêu cầu và thao tác reload được xử lý; vẫn cần đối chiếu self-metrics/API/targets/rules để biết kết quả nghiệp vụ.

### Bật HTTP lifecycle an toàn trong lab Docker Compose

Ví dụ phần service `prometheus` của `compose.yaml` (những phần còn lại giữ nguyên theo môi trường):

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.5
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--web.enable-lifecycle"
    ports:
      # Chỉ cho truy cập từ chính máy host trong lab.
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules:/etc/prometheus/rules:ro
      - prometheus-data:/prometheus

volumes:
  prometheus-data:
```

**Cảnh báo bảo mật:** `--web.enable-lifecycle` còn bật khả năng **shutdown qua HTTP** (endpoint quản trị `/-/quit`). Bất kỳ bên nào truy cập được các endpoint quản trị theo quyền triển khai có thể khiến Prometheus reload hoặc dừng. Chỉ bật trong **mạng quản trị tin cậy**, có kiểm soát truy cập (ví dụ firewall, reverse proxy có xác thực, TLS và quyền mạng phù hợp). Không trực tiếp expose endpoint trên Internet, đặc biệt không dùng cổng mở `0.0.0.0:9090` trong demo không có bảo vệ.

### Đổi startup flag cần recreate, không phải reload

Nếu container đang chạy **chưa** có flag lifecycle, chỉ thêm dòng `--web.enable-lifecycle` vào `compose.yaml` và gửi SIGHUP sẽ **không bật HTTP endpoint**. Flag được đọc khi tạo/khởi động tiến trình.

Sau khi cập nhật Compose, áp dụng thay đổi command bằng cách recreate có kiểm soát:

```powershell
docker compose up -d --no-deps --force-recreate prometheus
docker compose ps prometheus
```

Lệnh trên có khoảng gián đoạn khởi động. **`docker compose restart prometheus` không áp dụng các thay đổi mới của `compose.yaml` như command/flags** nếu container chưa được recreate. Nếu cấu hình mới chứa `--web.enable-lifecycle`, hãy kiểm tra giới hạn truy cập trước khi đưa dịch vụ trở lại hoạt động.

Sau đó mới gửi HTTP reload cho **các lần chỉnh sửa `prometheus.yml` tiếp theo**:

```powershell
docker compose exec prometheus /bin/promtool check config /etc/prometheus/prometheus.yml
curl.exe -i -X POST http://127.0.0.1:9090/-/reload
```

Trong Kubernetes, một số giải pháp đóng gói Prometheus sử dụng **config-reloader sidecar/controller** và tự điều phối reload sau khi cấu hình được cập nhật. Không chủ động bật HTTP lifecycle hay gửi HUP trực tiếp vào mọi pod khi cơ chế vận hành của nền tảng đã có quy trình riêng; cần tuân thủ quyền sở hữu cấu hình và kế hoạch rollout của hệ thống.

## 7. Sau reload: xác minh thành công bằng ba lớp

Một lệnh `SIGHUP` không trả về mã HTTP thành công/thất bại của việc parse config; một HTTP 2xx cũng không cho biết các endpoint ứng dụng mới đều khỏe. Cần xác minh **cấu hình được nạp**, **chất lượng scrape/rules**, và **khả năng sử dụng dữ liệu**.

### Lớp 1 — Log Prometheus

```powershell
docker compose logs --tail=100 prometheus
```

Tìm thông tin reload, file cấu hình được nạp, lỗi parsing/rule loading hoặc cảnh báo target. Cách ghi log và tên trường thay đổi theo phiên bản; không bắt buộc chuỗi log phải giống hệt một bản ví dụ.

### Lớp 2 — Self-metrics của cấu hình

Prometheus có các self-metrics hữu ích:

```promql
# 1: lần reload cấu hình gần nhất thành công; 0: thất bại
prometheus_config_last_reload_successful

# Unix timestamp của lần reload cấu hình thành công gần nhất
prometheus_config_last_reload_success_timestamp_seconds

# Số giây tính từ lần nạp thành công gần nhất
time() - prometheus_config_last_reload_success_timestamp_seconds
```

Giá trị `prometheus_config_last_reload_successful=1` là dấu hiệu thành công về **nạp cấu hình**, không chứng minh các scrape target đều trả dữ liệu đúng. Nếu self-scrape chưa bật hoặc thất bại, selector có thể rỗng: **không kết luận thành công chỉ từ sự vắng mặt của giá trị 0**.

Ví dụ alert giám sát chính cơ chế reload:

```yaml
groups:
  - name: prometheus-configuration-health
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: prometheus_config_last_reload_successful == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không nạp được cấu hình mới"
```

Rule chỉ hoạt động nếu Prometheus được scrape và `rule_files` chứa tệp rule; với server hoàn toàn không hoạt động, rule nội bộ cũng không thể tự đánh giá. Triển khai quan trọng nên có giám sát độc lập cho availability của Prometheus.

### Lớp 3 — API cấu hình và trạng thái target/rules

Đọc **cấu hình hiện được nạp**, không phải file chưa áp dụng trên host:

```powershell
curl.exe -s http://127.0.0.1:9090/api/v1/status/config
curl.exe -s http://127.0.0.1:9090/api/v1/targets
curl.exe -s http://127.0.0.1:9090/api/v1/rules
```

- `/api/v1/status/config` trả thông tin cấu hình hiện hoạt (dạng JSON), giúp kiểm tra `scrape_interval` và jobs đã thay đổi.
- `/api/v1/targets` giúp xem target được phát hiện, nhãn và lỗi scrape gần đây.
- `/api/v1/rules` giúp kiểm tra recording/alerting rules hiện hoạt và trạng thái đánh giá.

Trong giao diện Prometheus, có thể xem **Status → Configuration**, **Status → Targets** và **Status → Rules** (tên menu có thể khác theo phiên bản UI).

Truy vấn xác nhận dữ liệu sau khi reload:

```promql
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}
count by (job) (up)
```

Nếu tăng tần suất scrape từ 30s xuống 15s, việc thấy config mới trong API là xác nhận cấu hình đã nạp; độ phủ sample thực tế cần được quan sát qua vài chu kỳ. Nếu có target mới mà `up=0`, reload **có thể đã thành công** nhưng kết nối đến target **đang lỗi** — phải xử lý riêng.

## 8. Reload rule files và alerting: những điều cần kiểm tra

Một trường hợp phổ biến là thay `recording_rules.yml` hoặc `alerts.yml` trong đường dẫn `rule_files` rồi reload.

Ví dụ:

```yaml
rule_files:
  - /etc/prometheus/rules/*.yml
```

Trong file luật:

```yaml
groups:
  - name: api-performance
    interval: 30s
    rules:
      - record: job:api_http_requests:rate5m
        expr: sum by (job) (rate(api_http_requests_total[5m]))

      - alert: ApiHighErrorRatio
        expr: |
          (
            sum by (job) (rate(api_http_requests_total{code=~"5.."}[5m]))
            /
            sum by (job) (rate(api_http_requests_total[5m]))
          ) > 0.05
        for: 10m
        labels:
          severity: warning
```

Trước reload, chạy `promtool check config` và/hoặc `promtool check rules`. Sau reload:

1. Xác minh group và tên rule qua `/api/v1/rules`.
2. Kiểm tra self-metrics reload và lỗi evaluation trong log.
3. Đọc kết quả recording rule bằng PromQL, ví dụ `job:api_http_requests:rate5m`.
4. Kiểm tra alert đang `inactive`, `pending` hay `firing` tương ứng với điều kiện và `for`.
5. Nếu đổi nhãn hoặc tên recording rule, điều chỉnh các dashboard/alert phụ thuộc; series mới **không thay thế tự động lịch sử của series cũ**.

**Không giả định thời gian `for` đang chờ sẽ được bảo toàn nguyên trạng khi thay đổi mạnh cấu trúc rule hoặc định danh alert.** Tùy chi tiết thay đổi và phiên bản, trạng thái có thể chuyển khác so với kỳ vọng. Khi thay rule trong production, quan sát vài chu kỳ đánh giá và chuẩn bị kế hoạch rollback.

## 9. Cấu hình hợp lệ vẫn có thể tạo sai lệch về dữ liệu

Ba ví dụ thường gặp:

### A. Thay job name

```diff
-  - job_name: api
+  - job_name: checkout-api
```

Nếu không có relabeling phù hợp, nhãn `job` của metric được scrape đổi từ `api` thành `checkout-api`. Với TSDB, đây là **các series mới** vì tập nhãn đã thay đổi. Dashboard truy vấn `{job="api"}` có thể đột ngột không còn thấy dữ liệu mới dù reload thành công.

### B. Xóa nhãn phân biệt trong relabeling

Nếu metric relabeling làm hai series khác nhau có cùng tên metric và tập nhãn cuối, Prometheus **không tự cộng hai giá trị**. Có thể phát sinh duplicate sample/timestamp và lỗi ingest. Để tổng hợp qua instance, dùng `sum by(...)` trong PromQL hoặc sửa instrumentation tại nguồn; tránh xóa nhãn phân biệt chỉ để giảm cardinality.

### C. Thêm target hoặc đổi service discovery

Cấu hình mới có thể hợp lệ nhưng hostname sai, TLS không khớp hoặc target không tồn tại. Reload vẫn có thể thành công; `up=0`, số series và scrape samples giảm. Kiểm tra `/api/v1/targets` và các query sức khỏe từng job sau khi đổi discovery/target relabeling.

Đối với môi trường lớn, chỉ kiểm tra file YAML là **chưa đủ**: nên có staging, review cấu hình, test PromQL quan trọng, kiểm soát phiên bản thay đổi và theo dõi cardinality (`prometheus_tsdb_head_series`, `scrape_samples_post_metric_relabeling`).

## 10. Xử lý khi HTTP reload không hoạt động

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `POST /-/reload` bị từ chối (ví dụ 403) | Chưa bật `--web.enable-lifecycle` hoặc lớp bảo vệ chặn | Dùng SIGHUP hoặc bật lifecycle bằng **restart/recreate an toàn** |
| HTTP 404 | URL/proxy không chuyển đúng `/-/reload` hoặc truy cập sai server | Kiểm tra host, port, reverse proxy, đường dẫn |
| HTTP 405/method không phù hợp | Gửi GET thay vì POST | Dùng `POST` |
| HTTP 5xx hoặc log báo reload failed | YAML/rule sai, không đọc được file, validation lỗi | `promtool check config`, kiểm tra log, sửa lỗi |
| HTTP request thành công nhưng thay đổi không thấy | Chỉnh sai file, mount khác, thay đổi startup flag, target/label không khớp | Kiểm tra `--config.file`, `/api/v1/status/config` và đường mount |
| SIGHUP không tác dụng trong Compose | Signal không tới Prometheus do wrapper/entrypoint | Kiểm tra tiến trình chính và log; dùng direct process/exec form |
| Job mới UP=0 sau reload | DNS, endpoint, credentials, firewall hoặc TLS lỗi | Kiểm tra target, không coi đây là lỗi parser |
| Rule không xuất hiện | Rule file không nằm trong `rule_files`, chưa mount hoặc bị lỗi | Kiểm tra file trong container, `promtool` và `/api/v1/rules` |
| `prometheus_config_last_reload_successful` rỗng | Không self-scrape Prometheus hoặc scrape lỗi | Bật/khôi phục self-scrape, xem log/API |

### Quy trình khôi phục khi cấu hình mới có lỗi

1. **Không chỉnh nhiều thứ đồng thời**. Xác định thay đổi đang có vấn đề và lưu log/chứng cứ.
2. Nếu reload bị từ chối, Prometheus thường vẫn chạy bằng bản cấu hình đã nạp trước đó. Không gửi lệnh liên tục; sửa tệp **cho hợp lệ** trước.
3. Nếu reload thành công nhưng gây lỗi scrape/rule, **khôi phục bản YAML/rules đã biết hoạt động**, dùng version control để tránh sai khác.
4. Chạy `promtool check config`, gửi lại `SIGHUP` hoặc HTTP reload theo khả năng đã bật.
5. Xác minh self-metrics, `/api/v1/status/config`, targets, rules, PromQL và dashboard.
6. Nếu thay đổi liên quan đến startup flag hoặc mount không thể cập nhật bằng reload, thực hiện **restart/recreate có kiểm soát** thay vì thử reload nhiều lần.

Khi rollback một thay đổi làm đổi nhãn hoặc tên metric, các series đã sinh trong thời gian cấu hình mới hoạt động **không biến mất tức thì** khỏi TSDB. Dữ liệu lịch sử vẫn chịu retention; phải xét sự gián đoạn theo danh tính series khi so sánh biểu đồ.

## 11. Bảo mật endpoint quản trị và các phương án vận hành

Endpoint `/-/reload` là **hành động thay đổi trạng thái server**, không giống các truy vấn PromQL chỉ đọc. Khi bật lifecycle, cần áp dụng nguyên tắc **quyền tối thiểu**:

- Chỉ cho nhóm vận hành hoặc cơ chế tự động hóa đáng tin cậy quyền gửi reload/shutdown.
- Giới hạn mạng bằng loopback, firewall, network policy và reverse proxy; không chỉ dựa vào việc URL khó đoán.
- Dùng TLS/xác thực ở biên quản trị hoặc web config phù hợp với nền tảng; không chuyển tiếp `/-/reload` ra endpoint công khai.
- Không bật `--web.enable-lifecycle` chỉ vì muốn kiểm tra `/-/ready` hoặc `/api/v1/query` — các endpoint đọc đó **không cần** lifecycle.
- Với mô hình GitOps/Prometheus Operator, theo cơ chế cấu hình và reloader mà nền tảng cung cấp; tránh tự ý can thiệp ngoài quy trình.
- Ghi nhận thời gian, người/tác nhân thực hiện, commit cấu hình và kết quả xác minh sau reload để phục vụ điều tra sự cố.

**Khuyến nghị:** nếu quản trị một Prometheus đơn lẻ trên Linux/Docker và có thể gửi `SIGHUP` an toàn, thường **không cần bật HTTP lifecycle**. Chỉ bật endpoint HTTP khi có nhu cầu tự động hóa rõ ràng, đã thiết kế mạng và phân quyền quản trị.

## 12. Thực hành có kiểm soát: thay đổi scrape interval

Giả sử môi trường lab Docker Compose đã có Prometheus với bind-mounted `prometheus.yml`, service `prometheus` và job `api` hoạt động. Bài tập chỉ thay interval từ 30s thành 15s.

### Bước 1 — Ghi lại trạng thái trước thay đổi

Trong UI hoặc API, kiểm tra `/api/v1/status/config` và biểu thức:

```promql
prometheus_config_last_reload_successful
up{job="api"}
scrape_duration_seconds{job="api"}
```

Lưu bản cấu hình đang hoạt động trong hệ thống quản lý phiên bản. Chỉ đổi file `prometheus.yml`; không đổi command, image hay volume.

### Bước 2 — Sửa và kiểm tra

Đổi `global.scrape_interval` thành `15s`. Sau đó:

```powershell
docker compose exec prometheus /bin/promtool check config /etc/prometheus/prometheus.yml
```

Nếu lệnh báo lỗi, **không reload**. Sửa tệp và kiểm tra lại.

### Bước 3 — Reload bằng đúng một cơ chế

Ưu tiên SIGHUP khi lifecycle chưa bật:

```powershell
docker compose kill --signal=SIGHUP prometheus
```

Hoặc, nếu đã chủ động bật `--web.enable-lifecycle` và giới hạn truy cập trong mạng quản trị:

```powershell
curl.exe -i -X POST http://127.0.0.1:9090/-/reload
```

**Không cần gửi cả hai lệnh** cho cùng thay đổi. Nếu một cơ chế thất bại, kiểm tra nguyên nhân trước khi chuyển sang cơ chế khác.

### Bước 4 — Xác minh

```powershell
docker compose logs --tail=100 prometheus
curl.exe -s http://127.0.0.1:9090/api/v1/status/config
curl.exe -s http://127.0.0.1:9090/api/v1/targets
```

Kiểm tra self-metric `prometheus_config_last_reload_successful` và đối chiếu `scrape_interval` đã nạp. Quan sát thêm vài lần scrape và `up{job="api"}`. Chỉ khi tất cả phù hợp mới đánh dấu thay đổi hoàn tất.

### Bước 5 — Thử reload lỗi trong lab (không làm trên production)

Để hiểu rollback tự động về bản cấu hình trước, có thể cố ý gây lỗi **trong môi trường thử nghiệm** bằng một key không hợp lệ, ví dụ thêm `not_a_valid_prometheus_field: true` ở cấp gốc của `prometheus.yml`.

```yaml
not_a_valid_prometheus_field: true
```

`promtool check config` phải phát hiện lỗi. Nếu thử gửi reload dù biết file sai trong **lab cô lập**, Prometheus sẽ báo thất bại và tiếp tục dùng cấu hình trước đó. Sau bài tập, xóa key sai, kiểm tra lại bằng promtool và reload bản hợp lệ. Không cố ý làm hỏng cấu hình của hệ thống đang phục vụ người dùng.

## 13. Bài tập củng cố

**Câu 1.** Chỉnh `prometheus.yml` và thấy file trên host đã đổi. Vì sao `/api/v1/status/config` vẫn hiển thị giá trị cũ?

**Đáp án:** Prometheus chỉ áp dụng cấu hình mới sau khi có reload thành công hoặc restart phù hợp. Cũng cần kiểm tra đã chỉnh **đúng file đang được tiến trình dùng** hay chưa, nhất là khi có bind mount.

**Câu 2.** Gửi `POST /-/reload` nhưng bị từ chối dù PromQL UI hoạt động. Nên làm gì?

**Đáp án:** Kiểm tra `--web.enable-lifecycle`, quyền truy cập và proxy. Có thể dùng SIGHUP thay thế. Nếu muốn bật flag, phải cập nhật startup command và restart/recreate có kiểm soát; không cố kích hoạt bằng cách sửa `prometheus.yml`.

**Câu 3.** Reload xong, `prometheus_config_last_reload_successful=1` nhưng `up{job="api"}=0`. Có mâu thuẫn không?

**Đáp án:** Không. Reload thành công chỉ chứng minh cấu hình được nạp hợp lệ. Việc kết nối đến target `api` có thể lỗi do DNS, cổng, mạng, chứng chỉ hoặc endpoint.

**Câu 4.** Khi sửa file rule, gửi SIGHUP có đủ để chắc chắn alert sẽ hoạt động đúng?

**Đáp án:** Chưa đủ. Cần chạy `promtool check config`/`check rules` trước, rồi xác minh group qua `/api/v1/rules`, PromQL dữ liệu nguồn, thời gian `for` và trạng thái pending/firing sau reload.

**Câu 5.** Sửa `--storage.tsdb.retention.time` trong `compose.yaml` rồi gửi SIGHUP. Có tác dụng không?

**Đáp án:** Không. Đây là startup flag; phải recreate/restart tiến trình với command mới và kiểm tra volume TSDB. Reload chỉ nạp những thành phần cấu hình mà Prometheus hỗ trợ nạp lại.

**Câu 6.** Một pipeline tự động muốn gọi HTTP reload từ mạng ngoài công ty. Có nên mở port 9090 công khai và bật lifecycle?

**Đáp án:** Không. Cần thiết kế đường quản trị riêng với xác thực, mã hóa, firewall/network policy và quyền tối thiểu. Khi có thể, dùng cơ chế vận hành nội bộ hoặc SIGHUP thay vì công khai endpoint có khả năng thay đổi trạng thái và shutdown server.

## 14. Checklist trước khi đóng thay đổi

1. Đã xác định **đúng Prometheus instance, đúng file cấu hình và phiên bản server**?
2. Đã biết thay đổi là **reloadable config/rules** hay **startup flag cần restart**?
3. Đã có **bản cấu hình trước** để rollback?
4. Đã chạy `promtool check config` (và `check rules` khi sửa luật) với phiên bản phù hợp?
5. Đã xác minh tệp/`rule_files` được mount và đọc **bên trong runtime**?
6. Đã chọn **SIGHUP** hoặc **HTTP POST** đúng điều kiện, tránh gửi nhầm tín hiệu kết thúc?
7. Nếu dùng HTTP lifecycle, đã giới hạn **mạng, quyền truy cập và đường dẫn quản trị**?
8. Đã kiểm tra log, `prometheus_config_last_reload_successful` và timestamp nạp thành công?
9. Đã kiểm tra `/api/v1/status/config`, `/api/v1/targets` và `/api/v1/rules`?
10. Đã chạy PromQL đối chiếu `up`, các metrics nghiệp vụ và các recording rules quan trọng?
11. Đã kiểm tra ảnh hưởng của **đổi job/instance/label** tới cardinality, lịch sử series và dashboard Grafana?
12. Đã ghi nhận kết quả, lỗi phát hiện và khả năng rollback trong nhật ký thay đổi?

**Ghi nhớ:** *Thay file không tự động đồng nghĩa đã nạp file*. Với Prometheus đang chạy trên Linux, **SIGHUP** là cách reload không cần bật endpoint quản trị HTTP. **`POST /-/reload` chỉ khả dụng khi đã bật `--web.enable-lifecycle` ngay từ startup**, và phải bảo vệ nghiêm ngặt. Dù dùng cơ chế nào, **promtool → reload → xác minh runtime** luôn là một quy trình thống nhất.

### Tài liệu chính thức tham khảo

- [Prometheus – Configuration: reload via SIGHUP / HTTP](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Management API (`/-/reload`, `/-/quit`)](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus – Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus – HTTP API (`/api/v1/status/config` và targets/rules)](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Docker Compose – Service commands](https://docs.docker.com/reference/cli/docker/compose/)
