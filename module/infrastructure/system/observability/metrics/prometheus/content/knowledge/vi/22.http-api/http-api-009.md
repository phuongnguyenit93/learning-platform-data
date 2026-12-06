# Kiểm tra /-/healthy, /-/ready và các API vòng đời cần bật riêng

## 1. Mục tiêu bài học và phạm vi HTTP API

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics theo mô hình scrape, lưu các chuỗi thời gian trong TSDB, chạy PromQL, đánh giá recording/alerting rules và cung cấp dữ liệu cho Grafana. Khi triển khai Prometheus trên máy ảo, Docker hoặc Kubernetes, một hệ thống giám sát đáng tin cậy phải biết **tiến trình có đang sống không**, **server đã sẵn sàng phục vụ truy vấn chưa** và **có nên cho phép điều khiển cấu hình/vòng đời qua HTTP không**.

Bài này tập trung vào các endpoint đặc biệt:

- `GET/HEAD /-/healthy`: tín hiệu kiểm tra sức khỏe **ở mức HTTP handler**.
- `GET/HEAD /-/ready`: tín hiệu **readiness**, tức Prometheus có thể nhận và phục vụ truy vấn.
- `POST/PUT /-/reload`: yêu cầu **tải lại** file cấu hình Prometheus và rule files; cần bật quyền điều khiển vòng đời.
- `POST/PUT /-/quit`: yêu cầu **dừng tiến trình có kiểm soát**; cần bật cùng quyền điều khiển vòng đời.
- Các HTTP APIs quản trị TSDB `/api/v1/admin/tsdb/...`: có cờ kích hoạt **riêng**, không đồng nhất với lifecycle endpoints.

**Mục tiêu học tập:** sau bài, người học có thể giải thích ý nghĩa phản hồi HTTP, chọn Kubernetes probes phù hợp, tự kiểm tra bằng `curl`/`promtool`, lập quy trình reload có xác minh và thiết kế đường quản trị an toàn mà không mở nhầm khả năng xóa dữ liệu hay dừng Prometheus.

> **Quy tắc an toàn:** Những lệnh đọc kiểm tra `/-/healthy` và `/-/ready` có thể dùng trên endpoint được phép. Các thao tác `/-/reload`, `/-/quit`, gửi tín hiệu hệ điều hành hoặc bật cờ quản trị chỉ thực hiện trong **lab** hoặc theo change-management của hệ thống được ủy quyền. Bài học này không thực hiện thao tác nào trên Prometheus đang chạy.

## 2. Phân loại endpoint: health, readiness, lifecycle và TSDB admin

| Endpoint | Phương thức chính thức | Mặc định | Ý nghĩa | Rủi ro |
| --- | --- | --- | --- | --- |
| `/-/healthy` | `GET`, `HEAD` | Có sẵn | Web handler của Prometheus phản hồi được | Thấp, nhưng lộ endpoint/metadata có thể bị quét |
| `/-/ready` | `GET`, `HEAD` | Có sẵn | Server đã vào trạng thái phục vụ truy vấn | Thấp, dùng cho probe |
| `/-/reload` | `POST`, `PUT` | **Tắt** | Reload cấu hình và rule files | Thay đổi jobs/rules/alerts; tăng tải và rủi ro vận hành |
| `/-/quit` | `POST`, `PUT` | **Tắt** | Yêu cầu graceful shutdown | **Cao**: dừng thu thập và đánh giá rules |
| `/api/v1/admin/tsdb/snapshot` | `POST`, `PUT` | **Tắt** | Tạo snapshot dữ liệu TSDB | Ghi đĩa, tăng dung lượng |
| `/api/v1/admin/tsdb/delete_series` | `POST`, `PUT` | **Tắt** | Đánh dấu xóa dữ liệu series | **Rất cao**: mất dữ liệu |
| `/api/v1/admin/tsdb/clean_tombstones` | `POST`, `PUT` | **Tắt** | Dọn dữ liệu đã bị đánh dấu xóa | **Rất cao**: thay đổi TSDB |

**Hai cờ là độc lập:**

```text
--web.enable-lifecycle   -> cho phép /-/reload và /-/quit
--web.enable-admin-api   -> cho phép /api/v1/admin/tsdb/...
```

**Không cần bật một trong hai cờ để gọi `/-/healthy` hoặc `/-/ready`.** Tương tự, bật `--web.enable-lifecycle` **không tự bật** các API xóa series; bật admin API **không tự bật** reload/quit.

### Vì sao path khác `/api/v1`?

`/api/v1/query` và `/api/v1/targets` thường trả **JSON envelope** có `status` và `data`. Các endpoint `/-/healthy` và `/-/ready` là **management endpoints**, không nằm dưới `/api/v1` và thường trả văn bản đơn giản hoặc chỉ HTTP status.

```text
Prometheus HTTP web server (:9090 mặc định)
├── /api/v1/query          -> truy vấn PromQL / JSON
├── /api/v1/targets        -> danh sách targets / JSON
├── /metrics               -> self-metrics của Prometheus
├── /-/healthy             -> health check
├── /-/ready               -> readiness check
├── /-/reload              -> lifecycle (disabled by default)
└── /-/quit                -> lifecycle (disabled by default)
```

Không xây một client chung giả định rằng **mọi URL của Prometheus đều có `{"status":"success","data":...}`**. Với probe, hãy đọc HTTP code; với query API, đọc cả code lẫn JSON contract.

## 3. `/-/healthy`: tín hiệu liveness, không phải kiểm thử end-to-end

Tài liệu Management API của Prometheus nêu:

```http
GET /-/healthy
HEAD /-/healthy
```

Endpoint này **luôn trả 200 khi request được web handler phục vụ**. Ví dụ đọc không thay đổi trạng thái:

```bash
curl -i 'http://127.0.0.1:9090/-/healthy'
```

Phản hồi minh họa:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Prometheus Server is Healthy.
```

**Body chỉ là ví dụ**, không nên kiểm tra khớp chính xác từng chữ. Kiểm tra **status code** là đủ cho tín hiệu liveness. Ở các phiên bản/đóng gói khác nhau, thông điệp text có thể thay đổi.

### Điều gì được bảo đảm?

Server đang phản hồi các request HTTP tới handler `/-/healthy` tại địa chỉ được truy cập. Điều này có ích để biết tiến trình web còn sống và kết nối mạng tới nó còn hoạt động.

### Điều gì không được bảo đảm?

`/-/healthy` **không** chứng minh:

1. TSDB đã mở xong và query engine đã sẵn sàng.
2. Scrape targets thành công, exporters còn sống hoặc service discovery đúng.
3. `/api/v1/query` trả dữ liệu chính xác/đầy đủ.
4. Rule groups đang được đánh giá đúng lịch, alerts có được chuyển tới Alertmanager.
5. Remote write/remote storage không bị tắc.
6. Disk còn chỗ để ghi, WAL không gặp sự cố hoặc retention đang đúng.
7. Dịch vụ ứng dụng được đo có đáp ứng SLO người dùng.

**Nguyên tắc:** `healthy=200` là tín hiệu **liveness HTTP**, không phải một “chứng chỉ Prometheus vận hành tốt toàn diện”.

## 4. `/-/ready`: server đã phục vụ query hay chưa?

Tài liệu chính thức:

```http
GET /-/ready
HEAD /-/ready
```

Khi Prometheus **ready để phục vụ request/query**, endpoint trả **200**. Khi Prometheus đang khởi động, đang chuyển trạng thái hoặc dừng nhận yêu cầu, các triển khai Prometheus thông dụng trả **503 Service Unavailable**.

```bash
curl -i 'http://127.0.0.1:9090/-/ready'
```

Ví dụ khi sẵn sàng:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Prometheus Server is Ready.
```

Ví dụ khi chưa sẵn sàng:

```http
HTTP/1.1 503 Service Unavailable

Service Unavailable
```

**Đừng tự động coi `503` từ bất kỳ trung gian nào cũng là Prometheus NotReady.** Reverse proxy, load balancer hoặc ingress cũng có thể trả `503` vì upstream không tồn tại. Khi debug phải kiểm tra request thực sự tới **đúng Prometheus** chưa.

### Readiness có giới hạn gì?

`/-/ready` đánh dấu server sẵn sàng **phục vụ truy vấn**, nhưng không xác nhận tất cả jobs `up=1`. Một Prometheus sẵn sàng hoàn toàn có thể trả `up{job="api"} == 0` do API target bị down. Đây không phải mâu thuẫn.

```text
/-/ready = 200       : Prometheus sẵn sàng xử lý query
up{job="api"} = 0    : một target cụ thể đang scrape lỗi
API business SLO xấu : người dùng ứng dụng gặp lỗi
```

**Ba tín hiệu có phạm vi khác nhau.** Probe Prometheus không thay thế việc monitor targets và SLO.

## 5. Bảng so sánh `healthy` và `ready` theo trạng thái

| Tình huống | `/-/healthy` | `/-/ready` | Diễn giải đúng |
| --- | --- | --- | --- |
| Prometheus khởi động, web handler đã mở, TSDB chưa sẵn sàng | Thường **200** | Thường **503** | Alive nhưng chưa nhận query |
| Prometheus chạy bình thường, có thể query | **200** | **200** | Web alive và queryable |
| Toàn bộ targets `up=0` nhưng Prometheus query được | **200** | **200** | Hỏng scrape/ứng dụng, không phải readiness của server |
| Prometheus gửi alerts bị lỗi nhưng web còn chạy | **200** | Có thể **200** | Cần kiểm tra notification pipeline riêng |
| Prometheus chưa lắng nghe HTTP hoặc process chết | Không có HTTP response | Không có HTTP response | **Connection refused/timeout**, không phải HTTP 503 từ handler |
| Reverse proxy chặn request do thiếu quyền | Có thể 401/403 | Có thể 401/403 | Lỗi auth/proxy, không phải tín hiệu nội bộ Prometheus |
| Graceful shutdown đang diễn ra, web vẫn trả lời | Tùy handler còn sống | Có thể **503** | Không nên route query mới |

**“Luôn 200” của `/-/healthy` nói về logic endpoint khi web handler nhận được request**, không nói rằng nó sẽ phản hồi khi tiến trình chết hoặc đường mạng bị cắt.

## 6. `GET` và `HEAD`: dùng khi nào?

Cả hai endpoints hỗ trợ `GET` và `HEAD`:

```bash
# GET: đọc cả response body
curl -i 'http://127.0.0.1:9090/-/healthy'

# HEAD: chỉ lấy headers/status, không body
curl -I 'http://127.0.0.1:9090/-/healthy'

curl -I 'http://127.0.0.1:9090/-/ready'
```

**`HEAD` có ý nghĩa khi monitoring chỉ cần status**. Một số proxy có thể định tuyến/kiểm soát `HEAD` khác `GET`; nếu thấy HEAD không đạt còn GET đạt, phải kiểm tra đường proxy và allowed methods, không kết luận Prometheus hỏng.

### Ghi lại HTTP code để kiểm tra máy móc

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'healthy HTTP=%{http_code}\n' \
  --max-time 5 \
  'http://127.0.0.1:9090/-/healthy'

curl --silent --show-error \
  --output /dev/null \
  --write-out 'ready HTTP=%{http_code}\n' \
  --max-time 5 \
  'http://127.0.0.1:9090/-/ready'
```

**Phân biệt kết nối lỗi và HTTP response:** khi DNS/connection/TLS lỗi, `%{http_code}` có thể là `000` thay vì 503. Tự động hóa nên đọc cả **process exit code của curl** và HTTP status, không chỉ parse ba chữ số cuối.

## 7. `promtool check healthy` và `promtool check ready`

`promtool` cung cấp lệnh chuyên dụng cho kiểm tra Prometheus server:

```bash
promtool check healthy --url=http://127.0.0.1:9090
promtool check ready --url=http://127.0.0.1:9090
```

Nếu Prometheus cần **Basic Auth hoặc TLS client configuration**, promtool hỗ trợ `--http.config.file`:

```bash
promtool check ready \
  --url=https://prometheus.example.internal \
  --http.config.file=./promtool-http.yml
```

**File `promtool-http.yml` phải được tạo/duyệt theo quy định bảo mật của tổ chức** và không commit credentials; đây là cú pháp minh họa, không phải giả định file đã tồn tại. Tùy phiên bản promtool, xác minh bằng `promtool check ready --help`.

### Không nhầm với kiểm tra cấu hình

| Lệnh | Kiểm tra |
| --- | --- |
| `promtool check healthy` | Health HTTP endpoint của server đang chạy |
| `promtool check ready` | Readiness HTTP endpoint của server đang chạy |
| `promtool check config ./prometheus.yml` | Cấu trúc và tham chiếu của file cấu hình |
| `promtool check rules ./alerts.yml` | Cấu trúc/cú pháp của rule files |

Một file cấu hình **parse được** không chứng minh server đang chạy; và một server `ready=200` không chứng minh cấu hình mới **đã reload thành công**.

## 8. Dùng Kubernetes liveness và readiness probes đúng mục đích

Với Prometheus container lắng nghe ở cổng 9090, một ví dụ rút gọn:

```yaml
containers:
  - name: prometheus
    image: prom/prometheus:YOUR_PINNED_VERSION
    ports:
      - name: web
        containerPort: 9090

    startupProbe:
      httpGet:
        path: /-/ready
        port: web
      periodSeconds: 5
      failureThreshold: 60

    livenessProbe:
      httpGet:
        path: /-/healthy
        port: web
      periodSeconds: 10
      timeoutSeconds: 3
      failureThreshold: 3

    readinessProbe:
      httpGet:
        path: /-/ready
        port: web
      periodSeconds: 5
      timeoutSeconds: 3
      failureThreshold: 3
```

Đây là **đoạn container spec minh họa**, không phải một Deployment hoàn chỉnh. `YOUR_PINNED_VERSION` phải thay bằng image tag/digest đã được duyệt; không copy nguyên vào production. Nếu dùng Prometheus Operator/Helm, ưu tiên các cấu hình probes do chart/operator quản lý rồi chỉ tinh chỉnh theo khả năng cụ thể.

### Vì sao tách ba loại probe?

- **Startup probe**: cho TSDB/WAL replay đủ thời gian khởi động trước khi liveness bắt đầu tác động. Ví dụ trên cho tổng ngân sách startup tối đa theo số lần thử; phải chỉnh theo thời gian restore thực tế.
- **Liveness probe**: nếu Prometheus HTTP server mất khả năng trả lời lâu, kubelet có thể restart container theo chính sách. `/-/healthy` **không đảm bảo bắt mọi sự cố nội bộ**; nó chủ yếu chứng minh HTTP handler còn hoạt động.
- **Readiness probe**: khi `/-/ready` chưa đạt, container chưa được coi là ready để nhận traffic từ Service theo cơ chế Kubernetes.

**Không dùng `/-/ready` làm liveness mặc định nếu TSDB replay lâu.** Một startup kéo dài có thể khiến liveness kill tiến trình rồi lặp lại crash loop, không bao giờ kịp ready.

## 9. Probe `ready` 503 không tự động nên restart Pod

Một kịch bản:

```text
t0: Pod khởi động.
t1: Prometheus HTTP handler sẵn sàng trả /-/healthy=200.
t2: Prometheus đang replay WAL; /-/ready=503.
t3: Prometheus hoàn tất init; /-/ready=200.
t4: API /api/v1/query bắt đầu nhận traffic từ Service.
```

Nếu dùng `/-/ready` làm **readiness** thì trong khoảng t2, Pod có thể ở trạng thái NotReady nhưng **không bị liveness restart** chỉ vì readiness fail. Nếu startupProbe cũng dùng `/-/ready`, cần cho nó đủ thời gian để ngăn liveness can thiệp quá sớm.

### Khi nào phải điều tra?

`/-/ready` kéo dài 503 quá mức kỳ vọng cần đối chiếu:

1. Prometheus logs ở giai đoạn startup.
2. TSDB/WAL recovery, volume mount và disk I/O.
3. Dung lượng bộ nhớ, OOMKilled, limit và disk free.
4. Địa chỉ/cổng HTTP có đang mở đúng không.
5. Chính sách probes và auth/HTTPS có phù hợp không.

Tăng `failureThreshold` một cách mù quáng chỉ **che độ trễ**, không sửa nguyên nhân.

## 10. Docker Compose: kiểm tra HTTP không cần bật lifecycle

Đoạn Compose minh họa sử dụng **image được pin phiên bản** và không mở cờ lifecycle:

```yaml
services:
  prometheus:
    image: prom/prometheus:YOUR_PINNED_VERSION
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    healthcheck:
      test:
        - CMD
        - /bin/sh
        - -c
        - "wget -q -O /dev/null http://127.0.0.1:9090/-/ready"
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 30s

volumes:
  prometheus-data: {}
```

**Chỉ là mẫu**: image Prometheus được chọn có thể không cung cấp `/bin/sh` hoặc `wget`; nhiều distroless/minimal images không chứa shell/tool HTTP. Khi đó, dùng **healthcheck từ host/orchestrator** hoặc cơ chế kiểm tra phù hợp với image, thay vì cho rằng lệnh chạy được trong mọi container.

### Đọc kết quả

- Docker HEALTHY thường có nghĩa **lệnh healthcheck exit 0**; trong ví dụ là HTTP ready có thể truy cập từ trong container.
- HEALTHY **không** khẳng định mọi scrape targets đang `up=1`.
- Docker Engine không tự restart container chỉ vì trạng thái UNHEALTHY trong mọi chế độ; cần hiểu chính sách restart và orchestrator.

Bind port `127.0.0.1:9090` giới hạn host exposure, nhưng **không phải ranh giới xác thực duy nhất**. Mạng container, routing, firewall và reverse proxy vẫn cần kiểm tra.

## 11. Trường hợp ngược đời: khỏe 200 nhưng query chậm hoặc lỗi

Ví dụ:

```text
GET /-/healthy                -> 200
GET /-/ready                  -> 200
GET /api/v1/query?query=...   -> 503 timeout
GET /api/v1/targets          -> JSON chứa nhiều targets up=0
```

Hai health checks **không hứa** rằng mọi truy vấn với mọi độ phức tạp đều thành công, hay targets scrape được. `/-/ready` chủ yếu kiểm tra trạng thái server sẵn sàng phục vụ; query cụ thể vẫn có thể timeout vì cardinality cao, truy vấn lịch sử dài, thiếu RAM hoặc hệ thống đang tải nặng.

### Quy trình phân biệt

| Câu hỏi | Nguồn kiểm tra |
| --- | --- |
| HTTP handler còn hoạt động? | `/-/healthy` |
| Server có nhận query? | `/-/ready` |
| Query đơn giản chạy được? | `/api/v1/query?query=vector(1)` |
| Targets scrape thành công? | `/api/v1/targets` và `up` |
| Metrics có sample mới? | `timestamp(metric)`, `count_over_time(...)` |
| Rule groups đánh giá thành công? | `/api/v1/rules`, `ALERTS`, rule self-metrics |
| Có nghẽn query/TSDB? | Prometheus self-metrics, logs, `query` stats |
| Alerts được gửi đi? | Alertmanager status/routing/receiver metrics |

**Đừng thiết kế healthcheck chạy một PromQL rất nặng**, vì sẽ khiến nguồn giám sát trở thành tải cho Prometheus.

## 12. `/-/reload`: thao tác thay đổi cấu hình, mặc định bị vô hiệu hóa

Theo Management API:

```http
POST /-/reload
PUT  /-/reload
```

Chức năng: yêu cầu Prometheus **reload cấu hình và các rule files** đã được tham chiếu. HTTP endpoint này **không bật mặc định**. Muốn sử dụng phải khởi chạy Prometheus với:

```text
--web.enable-lifecycle
```

**Không dùng `GET /-/reload`**. Đây không phải endpoint read-only; phương thức hợp lệ là **POST** hoặc **PUT**. Trên server hiện đại, `GET` thường bị từ chối như không đúng method.

### Vì sao cần cờ riêng?

Ai có quyền gọi reload có thể làm thay đổi các scrape jobs, recording/alerting rules, service discovery và nhiều hành vi vận hành khác khi file trên disk đã được sửa. Nếu management endpoint mở công khai, attacker hoặc người dùng không được ủy quyền có thể kích hoạt việc áp cấu hình không mong muốn hoặc gây tải do reload lặp lại.

**Không tự bật cờ chỉ vì một CI job cần reload.** Cần xác nhận có đường quản trị riêng, xác thực/phân quyền, logging, rate limiting và chính sách thay đổi.

## 13. `/-/quit`: dừng Prometheus có kiểm soát, không dùng làm healthcheck

Theo Management API:

```http
POST /-/quit
PUT  /-/quit
```

Chức năng: yêu cầu Prometheus **graceful shutdown**. Endpoint này cũng **tắt mặc định** và dùng cùng cờ:

```text
--web.enable-lifecycle
```

**Cảnh báo vận hành:** gọi `/-/quit` trên server đang phục vụ có thể làm ngừng scrape, mất khả năng đánh giá alerting rules và ảnh hưởng truy vấn Grafana. Không thử để “xem API có hoạt động không” trên production hoặc Prometheus dùng chung.

### So với tín hiệu hệ điều hành

| Cách dừng | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| `SIGTERM` đến tiến trình Prometheus | Graceful shutdown từ hệ điều hành/orchestrator | Có quyền quản lý process |
| `POST /-/quit` | Graceful shutdown qua HTTP | Phải bật `--web.enable-lifecycle` và có quyền HTTP |
| `SIGKILL` | Buộc dừng ngay | Có thể bỏ qua cleanup; chỉ dùng khi thật sự cần |

Với Kubernetes, ưu tiên **rollout/scale/restart theo orchestrator** và grace period được kiểm soát thay vì gọi trực tiếp `/-/quit`. Khi tài liệu cần mô tả shutdown HTTP, **không đưa đoạn script chạy hàng loạt `/-/quit`**.

## 14. Các phương thức HTTP nào có ý nghĩa, và mã phản hồi?

| Request | Không bật lifecycle | Có bật lifecycle | Ghi chú |
| --- | --- | --- | --- |
| `GET /-/healthy` | 200 khi handler sống | 200 khi handler sống | Chỉ đọc |
| `HEAD /-/healthy` | 200 khi handler sống | 200 khi handler sống | Không body |
| `GET /-/ready` | 200 nếu ready, có thể 503 nếu chưa | Tương tự | Chỉ đọc |
| `HEAD /-/ready` | 200 nếu ready, có thể 503 nếu chưa | Tương tự | Không body |
| `GET /-/reload` | 405 Method Not Allowed thường gặp | 405 Method Not Allowed thường gặp | Sai method |
| `POST /-/reload` | **403 Forbidden** điển hình | Thực hiện reload nếu được phép | Cần xác thực ở tầng truy cập |
| `PUT /-/reload` | **403 Forbidden** điển hình | Thực hiện reload nếu được phép | Thay đổi trạng thái |
| `GET /-/quit` | 405 Method Not Allowed thường gặp | 405 Method Not Allowed thường gặp | Sai method |
| `POST /-/quit` | **403 Forbidden** điển hình | Yêu cầu dừng process | Rủi ro cao |
| `PUT /-/quit` | **403 Forbidden** điển hình | Yêu cầu dừng process | Rủi ro cao |

Các mã `403`/`405` ở trên theo hành vi Prometheus được tài liệu/mã nguồn mô tả khi request thực sự tới handler; **proxy, authentication layer, path rewrite hoặc phiên bản khác có thể thay đổi mã trả về**.

**Không coi `POST /-/reload` trả 2xx là bằng chứng mọi scrape target đã khỏe.** HTTP success chủ yếu nói yêu cầu reload đã được chấp nhận/xử lý; vẫn cần kiểm tra cấu hình/rules/scrape sau đó.

## 15. Luồng reload đúng: chuẩn bị, kiểm tra, kích hoạt và xác minh

Một lần reload có kỷ luật nên gồm:

```mermaid
flowchart TD
    A["Thay đổi cấu hình / rules<br/>theo review và kiểm soát phiên bản"] --> B["promtool check config / check rules"]
    B --> C{"Đủ điều kiện triển khai?"}
    C -->|Không| R["Sửa lỗi, không reload"]
    C -->|Có| D["Triển khai file vào đúng đường dẫn server"]
    D --> E["Kích hoạt reload<br/>SIGHUP hoặc HTTP POST đã được cấp quyền"]
    E --> F["Xác minh reload thành công<br/>metrics + Status + logs"]
    F --> G["Xác minh targets/rules/alerts<br/>theo contract thay đổi"]
    G --> H{"Có regression?"}
    H -->|Có| I["Rollback file theo runbook<br/>và reload lại"]
    H -->|Không| J["Ghi change record hoàn tất"]
```

### W1 — Kiểm tra syntax trước khi áp dụng

```bash
# Lệnh đọc file cấu hình trong môi trường kiểm thử/CI có promtool.
promtool check config ./prometheus.yml
promtool check rules ./alerts.yml
```

`promtool check config` kiểm tra cấu trúc file và các tài nguyên được tham chiếu theo phạm vi hỗ trợ. Nếu `rule_files` tham chiếu nhiều files, cần kiểm tra toàn bộ tập sẽ được triển khai. Một config pass syntactic validation **không** chứng minh mọi token, TLS, DNS, cloud credential hoặc service discovery sẽ hoạt động lúc runtime.

### W2 — Triển khai file nguyên vẹn

Khi Prometheus chạy trong container, file `./prometheus.yml` ở host **không nhất thiết** là file `/etc/prometheus/prometheus.yml` mà tiến trình thực sự đọc. Cần kiểm tra:

- `--config.file` thực tế.
- Volume mounts và quyền đọc file.
- `rule_files` được resolve đúng từ môi trường process.
- Các config files được cập nhật **atomically** nếu có thể, tránh Prometheus đọc file đang ghi dở.
- Config được review và backup/rollback theo chính sách.

### W3 — Chỉ kích hoạt qua đường đã được phép

Có hai cơ chế được hỗ trợ:

```text
SIGHUP đến đúng tiến trình Prometheus
hoặc
POST /-/reload (nếu --web.enable-lifecycle đã bật)
```

**Trong bài không thực thi hai hành động này.** Chúng phải nằm trong deployment workflow được ủy quyền và kiểm soát.

### W4 — Xác minh sau reload

Chỉ sau khi trigger thành công, kiểm tra:

1. `prometheus_config_last_reload_successful`: nếu có trong phiên bản, giá trị 1 cho biết lần reload config gần nhất thành công, 0 báo lỗi.
2. Prometheus logs: lỗi load config, rules và target discovery.
3. `GET /api/v1/status/config`: nhìn cấu hình đã load theo phiên bản, chú ý dữ liệu có thể được redacted/masked; không dùng nó để suy secret.
4. `GET /api/v1/targets` và `up`: jobs/targets mới có scrape đúng không.
5. `GET /api/v1/rules`: recording/alerting rules có xuất hiện đúng trạng thái không.
6. Đối chiếu dashboards/alerts theo expected change, không chỉ HTTP code của reload.

```promql
# Metric self-monitoring thường gặp; phải xác nhận theo phiên bản đang chạy.
prometheus_config_last_reload_successful
```

**Quyền phát lệnh reload và quyền kiểm tra trạng thái là hai vấn đề khác nhau.** Có thể cho automation read-only truy cập `/-/ready` và `/api/v1/status/config` đã giới hạn mà **không** cho nó gọi `/-/reload`.

## 16. Tải lại bằng SIGHUP khác gì restart tiến trình?

Trên Linux/Unix, Prometheus hỗ trợ **SIGHUP** để tải lại config/rules. Đây là cơ chế quản lý process **không cần** bật `--web.enable-lifecycle`.

```text
SIGHUP:
  -> yêu cầu process đang chạy đọc lại cấu hình và rule files
  -> không phải bắt đầu một process mới

SIGTERM:
  -> yêu cầu process dừng có kiểm soát
  -> orchestrator có thể thay thế process/container

POST /-/reload:
  -> yêu cầu reload qua HTTP khi lifecycle được bật

POST /-/quit:
  -> yêu cầu dừng qua HTTP khi lifecycle được bật
```

**Điểm phân biệt:** reload không phải restart. Một số tham số khởi động `--web.listen-address`, `--web.enable-lifecycle`, `--web.enable-admin-api`, `--storage.tsdb.path` được xác định khi process khởi chạy; **không bật/tắt các flags ấy chỉ bằng sửa `prometheus.yml` và SIGHUP**.

### Ví dụ trong tài liệu thao tác, không tự chạy trên production

```bash
# CHỈ DÙNG SAU KHI ĐÃ XÁC MINH PID VÀ ĐƯỢC PHÉP.
# SIGTERM sẽ dừng tiến trình; KHÔNG thực thi trên production để thử.
kill -TERM <prometheus_pid>

# SIGHUP chỉ reload, KHÔNG phải graceful stop.
# kill -HUP <prometheus_pid>
```

Trong Kubernetes hoặc Docker, việc gửi signal tới PID trong container có thể khác với PID trên host. Tài liệu vận hành phải dùng đúng cơ chế của orchestrator và xác nhận PID, không gửi HUP theo tên process một cách bừa bãi.

## 17. Reload thất bại: vì sao HTTP liveness vẫn xanh?

Ví dụ team triển khai file YAML với giá trị `scrape_interval` không hợp lệ. `promtool check config` có thể bắt lỗi trước; nếu không, khi reload:

- Prometheus báo lỗi load/reload.
- Cấu hình không hợp lệ **không được áp dụng** theo hợp đồng reload.
- Prometheus có thể vẫn phục vụ queries theo trạng thái cấu hình trước đó.
- `/-/healthy` vẫn **200** vì web handler còn sống.
- `/-/ready` có thể vẫn **200** vì server vẫn queryable.

**Kết luận quan trọng:** `ready=200` không chứng minh cấu hình **mới** đã được áp dụng. Cần kiểm tra status reload và trạng thái thực tế của jobs/rules.

### Bảng diễn giải

| Tín hiệu | Có thể thế nào khi reload thất bại? | Kết luận |
| --- | --- | --- |
| `/-/healthy` | 200 | Web vẫn sống |
| `/-/ready` | 200 | Server vẫn phục vụ query |
| HTTP `/-/reload` | Có thể lỗi 5xx khi áp dụng thất bại | Truy xuất thông báo lỗi từ handler |
| `prometheus_config_last_reload_successful` | Có thể 0 | Reload vừa qua không thành công |
| `/api/v1/status/config` | Có thể còn config cũ | Cần so với expected config |
| `/api/v1/targets` | Có thể còn jobs cũ | Deployment chưa đạt kỳ vọng |

Đừng cố “fix” bằng cách gọi reload liên tục hàng trăm lần. Khắc phục file/config, xác minh bằng promtool và **reload lại một lần có kiểm soát**.

## 18. Admin API TSDB: cần `--web.enable-admin-api` riêng

Các API `/api/v1/admin/tsdb/...` có chức năng quản trị dữ liệu, không phải health probes hay lifecycle reload:

| Endpoint | Tác dụng | Cảnh báo |
| --- | --- | --- |
| `/api/v1/admin/tsdb/snapshot` | Tạo snapshot các block TSDB | Có thể cần thêm dung lượng đĩa và quản lý backup |
| `/api/v1/admin/tsdb/delete_series` | Đánh dấu xóa samples thuộc selector và khoảng thời gian | Có thể mất dữ liệu phục vụ SLO/troubleshooting |
| `/api/v1/admin/tsdb/clean_tombstones` | Dọn phần dữ liệu được đánh dấu xóa | Thay đổi dữ liệu trên đĩa |

**Cờ kích hoạt:**

```text
--web.enable-admin-api
```

Mặc định **tắt** theo command-line flags chính thức. **Không cần bật** admin API để gọi `/-/healthy`, `/-/ready`, đọc `/api/v1/query` hoặc reload bằng SIGHUP.

> **Không có ví dụ `curl POST` tới delete_series hoặc clean_tombstones trong bài** vì chúng là thao tác phá hủy dữ liệu. Nếu thật sự cần xử lý TSDB, thực hiện trên quy trình backup/retention và quyền được duyệt riêng; không thử trên dữ liệu dùng cho monitoring production.

### Không nhầm với remote-write receiver

`--web.enable-remote-write-receiver` và `--web.enable-otlp-receiver` là **những cờ khác**, kiểm soát các endpoints nhận dữ liệu từ xa. Chúng không có nghĩa lifecycle reload/quit hoặc TSDB admin đã được bật. Đừng mở chúng cho probe health.

## 19. Bảo mật: lifecycle HTTP là ranh giới quyền hạn riêng

Mô hình threat thực tế:

```mermaid
flowchart LR
    U["Untrusted network / internet"] --> GW["Ingress / reverse proxy"]
    GW -->|GET /-/healthy, GET /-/ready| P["Prometheus HTTP server"]
    GW -. "DENY POST/PUT /-/reload<br/>DENY POST/PUT /-/quit" .-> P
    A["Trusted controller / operator"] -->|Private management path<br/>authorized lifecycle| P
    P --> TSDB["TSDB + rules + scrape state"]
```

### Các biện pháp cơ bản

1. **Giữ `--web.enable-lifecycle=false`** nếu không có workflow yêu cầu HTTP reload.
2. **Giữ `--web.enable-admin-api=false`** trừ trường hợp TSDB operation có chủ sở hữu và kế hoạch rõ.
3. Nếu thật sự cần HTTP lifecycle, chỉ cho **controller/automation tin cậy** truy cập qua network policy, loopback/internal interface hoặc reverse proxy có authentication/authorization.
4. Bật TLS cho đường truy cập cần mã hóa, xác minh certificate/CA, không sử dụng insecure-SSL như giải pháp lâu dài.
5. Chặn HTTP methods/paths không cần thiết ở ingress; chỉ phép đọc probes khi thích hợp.
6. Giới hạn CIDR/source identity cho management plane, tách với data plane Grafana.
7. Ghi **audit logs** của hành động reload/quit ở gateway/controller: ai, khi nào, change ID, result. Không log bearer tokens.
8. Cân nhắc rate limit và CSRF/SSRF: một URL quản trị có quyền cao không nên mở cho code tùy ý gọi từ bên ngoài.

**Chặn bằng ingress không phải bảo vệ duy nhất**: trong Kubernetes, traffic nội bộ giữa Pods có thể đi trực tiếp tới Service/Pod IP, bỏ qua ingress. Network policy, RBAC/controller permissions và bind address phải phù hợp.

## 20. Reverse proxy, path prefix và authentication gây sai lệch kết quả

Giả sử Prometheus được expose ở:

```text
https://metrics.example.internal/prometheus/
```

Nếu proxy được cấu hình rewrite prefix, endpoint bên ngoài có thể là:

```text
https://metrics.example.internal/prometheus/-/ready
```

nhưng **đường bên trong** Pod vẫn có thể là `/-/ready`. Điều này phụ thuộc:

- `--web.external-url`, khi có path component.
- `--web.route-prefix` của Prometheus.
- Rewrite rules, location paths và HTTP methods tại proxy.
- TLS/authentication ở proxy hoặc Prometheus web config.

**Không hard-code một URL duy nhất cho cả Pod-local probe và public/proxy probe.** Hãy kiểm tra từ **đúng điểm nhìn** của client:

```bash
# Trong node/pod/container nội bộ:
curl -I 'http://127.0.0.1:9090/-/ready'

# Qua proxy nội bộ đã được cấp quyền (ví dụ):
curl -I 'https://metrics.example.internal/prometheus/-/ready'
```

Với HTTPS có CA riêng, dùng `--cacert` và chứng chỉ hợp lệ; không tắt kiểm tra TLS bằng `-k`. Nếu proxy yêu cầu auth, cấu hình credentials qua secret manager thay vì nhúng vào URL ví dụ.

### Mã HTTP 401/403 không có nghĩa “Prometheus unhealthy”

Nếu `/-/ready` thông qua proxy trả `401`, trong khi gọi trực tiếp Pod nhận 200, **chính sách xác thực của proxy đang chặn**. Cần điều chỉnh identity probe hoặc path allowance theo nguyên tắc tối thiểu, không tắt authentication cho toàn bộ `/api/v1`.

## 21. Nguồn nào nên dùng cho kiểm tra nào?

| Câu hỏi vận hành | Đúng loại tín hiệu | Không dùng thay |
| --- | --- | --- |
| Process/web handler còn trả HTTP không? | `/-/healthy` | PromQL `up` của các targets |
| Server sẵn sàng phục vụ query? | `/-/ready` | Chỉ ping TCP port |
| Config mới được load thành công? | Reload status metrics, logs, config API | `/-/healthy=200` |
| Targets có scrape được? | `up`, Targets UI/API | `/-/ready` |
| Recording rules có đang đánh giá? | Rules API, self-metrics, rule logs | `/-/healthy` |
| Alertmanager nhận/gửi notifications được? | AM health, config/routing, notifier metrics | `/-/ready` |
| TSDB còn đủ disk và WAL healthy? | Host/storage metrics, TSDB self-metrics và logs | Chỉ `/-/healthy` |
| Ứng dụng người dùng có đáp ứng SLO? | User-facing SLI, probes, metrics ở gateway | Health probe của Prometheus |
| Cần graceful restart/dừng? | Orchestrator/SIGTERM hoặc authorized lifecycle | Gọi `/-/quit` như probe |

**Không thiết kế một “super health endpoint” gọi nặng nhiều APIs** rồi sử dụng để liveness kill Prometheus: chính bài kiểm tra có thể tăng tải và gây downtime.

## 22. Runbook: `/-/healthy` không phản hồi

Tình huống: monitoring gọi `GET /-/healthy` nhưng không có HTTP response.

### Bước 1 — Phân biệt kết nối và mã lỗi

```bash
curl --verbose --max-time 5 'http://127.0.0.1:9090/-/healthy'
```

Các kết quả:

- **Connection refused**: server chưa lắng nghe port, process died hoặc TCP connection bị từ chối.
- **Timeout**: firewall/network, CPU overload, handler không phản hồi hoặc đường proxy treo.
- **401/403**: authentication/authorization của proxy/server, không phải logic health.
- **502/503 từ gateway**: upstream/network route bị lỗi; không khẳng định HTTP handler Prometheus trả 503.
- **200**: handler đã trả lời.

### Bước 2 — Kiểm tra nguồn hạ tầng

Trong môi trường được ủy quyền:

1. Process/container state, restart count, OOMKilled.
2. Listen address và port mapping (Pod port, NodePort/Service, reverse proxy).
3. Logs khởi động Prometheus.
4. TLS và certificate, hostname/SNI.
5. CPU/RAM/disk của host, volume mount.
6. Kubernetes NetworkPolicy, ingress, firewall, DNS.

### Bước 3 — Tránh restart vô hạn

Nếu liveness liên tục fail do timeout quá ngắn hoặc process đang GC nặng, tăng thận trọng độ trễ probe chỉ sau khi có evidence, không dùng restart loop che nguyên nhân TSDB hoặc OOM.

## 23. Runbook: `/-/healthy=200` nhưng `/-/ready=503`

Đây có thể là **trạng thái bình thường khi startup** nhưng là sự cố nếu kéo dài.

```text
healthy = 200 -> web handler còn chạy
ready = 503   -> Prometheus chưa ở trạng thái phục vụ query
```

Điều tra theo thứ tự:

1. **Thời điểm khởi động:** Pod mới start bao lâu rồi? WAL replay từng mất bao lâu?
2. **Logs/TSDB:** có lỗi open block, WAL, mmap, permissions hoặc disk không?
3. **Resources:** có OOM pressure, throttling, disk I/O chậm không?
4. **Probe policy:** startupProbe có đủ ngân sách thời gian không?
5. **Đường truy cập:** có cùng pod/URL và cùng auth không? Proxy có thể trả 503 riêng.
6. **Nếu nhiều Prometheus replicas:** một replica NotReady không chứng minh cả cụm query outage; route/readiness nên theo từng Pod.

**Không bật `--web.enable-lifecycle` để “sửa” readiness.** Cờ lifecycle không liên quan tới việc TSDB có đủ điều kiện phục vụ query hay không.

## 24. Runbook: `POST /-/reload` bị từ chối

Tình huống một deployment workflow báo không reload được:

| Mã/triệu chứng | Nguyên nhân nên kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| HTTP 403 từ Prometheus | `--web.enable-lifecycle` chưa bật | Quyết định có cần HTTP lifecycle hay dùng SIGHUP/operator |
| HTTP 405 với GET | Sai HTTP method | Sửa caller: endpoint chỉ POST/PUT |
| HTTP 401/403 từ proxy | Chưa có identity hoặc policy block | Sửa quyền ở **đường quản trị**, không expose công khai |
| HTTP 404 | Sai path/prefix hoặc đi nhầm service | Kiểm tra URL, route-prefix và proxy rewrite |
| HTTP 500 từ handler reload | Cấu hình/rules lỗi hoặc reload execution lỗi | Đọc error, logs, `promtool check config`/`rules` |
| HTTP 502/504 từ gateway | Proxy/upstream lỗi/timeout | Kiểm tra proxy và Prometheus, không retry vô hạn |
| HTTP 2xx nhưng jobs/rules không đổi | Đã reload file cũ, mount sai hoặc expected config không đúng | Kiểm tra `--config.file`, mounts, config API và file release |

**Hành động đầu tiên là điều tra và xác minh**, không lặp lại POST reload hoặc khởi động lại Prometheus ngay.

### Kiểm tra flags mà không đọc secret

Có thể xem args/command line của deployment hoặc lệnh `prometheus --help` của phiên bản cụ thể. Nếu hệ thống cung cấp status flags API, cần giới hạn quyền truy cập vì nó có thể bộc lộ thông tin cấu hình. Không dump toàn bộ runtime config lên ticket công khai.

## 25. Reload có thể làm alert hoặc scrape thay đổi như thế nào?

Ví dụ thay đổi trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-1:8080", "api-2:8080"]
```

Một lần reload hợp lệ có thể làm:

- Jobs/targets thay đổi vì `scrape_configs` hoặc discovery thay đổi.
- Nhãn `job`, `instance`, `cluster` thay đổi nếu relabeling đổi.
- Recording rules và alerting rules được cập nhật từ `rule_files`.
- Alerts có thể đổi identity khi labels/tham số ngưỡng hoặc grouping thay đổi.
- Nhịp scrape/evaluation thay đổi theo cấu hình hỗ trợ reload.

**Reload không tự sinh dữ liệu từ targets không tồn tại.** Sau khi reload, cần kiểm tra `up`, scrape errors, rule states và dashboards.

### Một ví dụ thay đổi metric cardinality

Nếu sửa relabeling để thêm nhãn `pod_uid` có giá trị thay đổi, số time series có thể tăng mạnh. `/-/reload` thành công nhưng Prometheus vẫn có thể tăng memory và TSDB head series. Điều này chứng minh **success reload là tín hiệu kỹ thuật, chưa phải quality assurance**.

## 26. Khi nào không nên bật lifecycle API?

Giữ lifecycle **tắt** là lựa chọn hợp lý khi:

1. Prometheus được quản lý bởi Operator/Helm và controller tự xử lý config reload/restart.
2. Có cơ chế gửi **SIGHUP** an toàn từ control plane đã được ủy quyền.
3. Không thể bảo đảm network isolation và authentication cho `/-/quit`.
4. Có Prometheus public/tenant-shared và nhiều client có thể gửi HTTP requests.
5. Mục tiêu duy nhất là health checks; `/-/healthy`/`/-/ready` **đã có sẵn**.

Nếu cần bật lifecycle, đừng coi nó là một **lệnh chỉ cho reload**: **cùng một cờ cho phép cả reload và quit**. Muốn chỉ cho client reload mà chặn quit, phải bảo đảm policy ở proxy/controller để **loại bỏ** path `/-/quit` cho client đó, và ngăn đường đi vòng tránh gateway.

## 27. Lab A — Kiểm tra health/readiness chỉ đọc

**Điều kiện lab:** có một Prometheus test hoặc server người học được phép truy cập; không yêu cầu `--web.enable-lifecycle`. Các lệnh dưới đây **chỉ đọc HTTP**, không thay đổi cấu hình.

### Bước 1 — Health bằng GET

```bash
curl -i --max-time 5 'http://127.0.0.1:9090/-/healthy'
```

Kỳ vọng: nếu HTTP handler có thể phục vụ, **200**, thường body text có chữ “Healthy”.

### Bước 2 — Readiness bằng GET

```bash
curl -i --max-time 5 'http://127.0.0.1:9090/-/ready'
```

Kỳ vọng: **200** khi ready, có thể **503** khi chưa ready. Không phải JSON envelope `status/data`.

### Bước 3 — HEAD

```bash
curl -I --max-time 5 'http://127.0.0.1:9090/-/ready'
```

Kỳ vọng: chỉ headers/status; không cần parse body.

### Bước 4 — Promtool

```bash
promtool check healthy --url=http://127.0.0.1:9090
promtool check ready --url=http://127.0.0.1:9090
```

Kỳ vọng: lệnh trả thành công nếu probe tương ứng trả trạng thái hợp lệ; khi lỗi sẽ cần điều tra theo output/exit status.

### Bước 5 — So sánh với query nhẹ

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)'
```

Kỳ vọng khi query API hoạt động: JSON `status="success"` và vector một sample value `"1"`. Query này không cần có scrape targets, giúp phân biệt **query engine hoạt động** với **target data đầy đủ**.

### Bước 6 — Kiểm tra một target

```promql
up{job="prometheus"}
```

Nếu Prometheus **không self-scrape** với `job="prometheus"`, vector có thể rỗng; đó không phải bug của `/-/ready`. Thay đúng job/labels đã được cấu hình ở môi trường lab.

## 28. Lab B — Hiểu lifecycle nhưng không gọi shutdown

**Mục tiêu:** phân biệt cấu hình nào cho phép lifecycle, kiểm tra file trước reload và hiểu các tín hiệu xác minh. Không cần thực thi `/-/quit` hoặc thay đổi trạng thái production.

### Bước 1 — Viết hai mẫu command-line dưới dạng ví dụ

```text
Case 1: mặc định
  prometheus --config.file=/etc/prometheus/prometheus.yml

Case 2: lab có control plane tin cậy
  prometheus --config.file=/etc/prometheus/prometheus.yml \
    --web.enable-lifecycle
```

Lưu ý: `--web.enable-lifecycle` là **CLI flag** chứ không phải một key trong `prometheus.yml`.

### Bước 2 — Kiểm tra file cấu hình trong lab

```bash
promtool check config ./prometheus.yml
promtool check rules ./alerts.yml
```

Không nhất thiết có file `alerts.yml`: chỉ kiểm tra những files thực sự thuộc deployment.

### Bước 3 — Nhớ đúng cú pháp của HTTP reload

```http
POST /-/reload
PUT /-/reload
```

Chỉ khi **đã bật lifecycle, đã xác minh network/auth, có change được duyệt**, automation mới được gọi một trong hai methods trên. Bài không cung cấp lệnh chạy reload đại trà, tránh người đọc vô tình kích hoạt trên shared Prometheus.

### Bước 4 — Không thử `/-/quit`

`/-/quit` có thể dừng process. Kiểm thử khả năng shutdown nên được làm bằng **unit/integration test trong môi trường riêng** do platform team quản lý, không phải gọi thử tới endpoint đang chạy chung.

### Bước 5 — Xác minh sau reload được duyệt

```promql
prometheus_config_last_reload_successful
```

So với `/api/v1/status/config`, `/api/v1/rules`, `/api/v1/targets` và logs. Ghi rõ **version, expected configuration và mốc thời gian**. Không dùng readiness 200 thay cho check này.

## 29. Bộ tình huống thực tế và cách suy luận

### Tình huống 1 — Healthy 200, Ready 503 trong 2 phút

**Bối cảnh:** Pod vừa khởi động lại; WAL khá lớn.

**Diễn giải:** Web handler hoạt động nhưng TSDB chưa queryable. Đối chiếu startup logs và lịch sử WAL replay; không tự kết luận là hỏng nếu vẫn nằm trong ngân sách startup.

### Tình huống 2 — Healthy 200, Ready 200, error ratio tăng

**Bối cảnh:** Prometheus vẫn query được nhưng API ứng dụng trả nhiều HTTP 5xx.

**Diễn giải:** Prometheus khỏe ở mức quản lý, ứng dụng có vấn đề theo metric/SLO. Điều tra service, không restart Prometheus chỉ vì 5xx ứng dụng.

### Tình huống 3 — Ready từ pod 200, từ ingress trả 401

**Bối cảnh:** Reverse proxy có Basic Auth hoặc OIDC.

**Diễn giải:** Đường proxy chặn probe chưa có identity. Cần cấu hình policy cho probe an toàn, không tắt auth toàn bộ.

### Tình huống 4 — HTTP reload 403

**Bối cảnh:** Automation gửi POST nhưng server không bật cờ.

**Diễn giải:** Hành vi bảo vệ mặc định. Đánh giá dùng controller/SIGHUP hay cần bật HTTP lifecycle với đường quản trị riêng.

### Tình huống 5 — HTTP reload trả 5xx, cả hai probes vẫn 200

**Bối cảnh:** Cấu hình mới có syntax lỗi.

**Diễn giải:** Query server có thể vẫn chạy theo cấu hình cũ; phải dùng promtool, logs và reload success metric, không tin chỉ healthcheck.

### Tình huống 6 — Liveness dùng ready rồi Pod restart liên tục

**Bối cảnh:** Startup WAL lâu hơn timeout/failureThreshold.

**Diễn giải:** Sai phân loại probe. Dùng startupProbe với ngân sách đủ và liveness `/-/healthy`, readiness `/-/ready`.

### Tình huống 7 — Mở cờ lifecycle nhưng chỉ định dùng reload

**Bối cảnh:** Team không để ý rằng cùng cờ cho phép `/-/quit`.

**Diễn giải:** Đường HTTP quản trị đã tăng bề mặt nguy hiểm. Nếu giữ cờ, phải chặn quit ở policy và bảo đảm không thể truy cập Pod trực tiếp để đi vòng.

### Tình huống 8 — Bật admin API với mục tiêu health check

**Bối cảnh:** Team cho rằng `--web.enable-admin-api` là điều kiện dùng `/-/ready`.

**Diễn giải:** Hoàn toàn không cần. Tắt admin API và kiểm tra probes read-only, tránh mở endpoint xóa dữ liệu.

### Tình huống 9 — Prometheus ready nhưng một target biến mất

**Bối cảnh:** Kubernetes service discovery loại một replica khỏi target list.

**Diễn giải:** Readiness của Prometheus không chứa target inventory. Kiểm tra `/api/v1/targets`, expected replicas và `absent(up{job=...})` trong phạm vi thích hợp.

### Tình huống 10 — Ping TCP port thành công nhưng HTTP healthy fail

**Bối cảnh:** Load balancer chỉ làm TCP check.

**Diễn giải:** TCP connect không chứng minh handler HTTP trả status 200. Dùng HTTP probe đúng path và phương thức được hỗ trợ.

### Tình huống 11 — Lệnh curl không thấy body và in lỗi 22

**Bối cảnh:** Dùng `curl -f` khi endpoint trả 503.

**Diễn giải:** `-f` có thể ẩn HTTP error body. Dùng `curl -i` hoặc `--write-out` để đọc status/body trong quá trình debug, vẫn tôn trọng secrets.

### Tình huống 12 — Prometheus query chạy nhưng rules chưa cập nhật

**Bối cảnh:** Đổi `alerts.yml` trên host khác với volume mount của Pod.

**Diễn giải:** Health/readiness vẫn tốt, reload có thể đọc file cũ. Kiểm tra mount path, `rule_files`, Rules API và change artifact thực sự được deploy.

## 30. Bài tập có đáp án

### Bài 1 — Hai endpoints có cần `--web.enable-lifecycle` không?

**Đề:** Muốn liveness/readiness probes cho Prometheus.

**Đáp án:** Không. `GET/HEAD /-/healthy` và `GET/HEAD /-/ready` có sẵn mà không cần bật cờ lifecycle.

### Bài 2 — Khác nhau giữa healthy và ready

**Đề:** Prometheus trả healthy 200, ready 503.

**Đáp án:** Web handler sống nhưng server chưa sẵn sàng phục vụ query; có thể là startup/recovery/shutdown. Kiểm tra thời điểm, logs và TSDB.

### Bài 3 — Kubernetes dùng probes nào?

**Đáp án:** Liveness `/-/healthy`, readiness `/-/ready`, startupProbe `/-/ready` với timeout/budget đủ theo WAL replay. Tùy platform có thể cần chính sách khác.

### Bài 4 — HTTP 403 ở `POST /-/reload`

**Đáp án:** Nếu tới handler Prometheus, thường là `--web.enable-lifecycle` chưa bật. Nếu qua proxy, cần phân biệt với 403 từ chính sách truy cập.

### Bài 5 — Dùng GET để reload được không?

**Đáp án:** Không. Các phương thức được hỗ trợ là `POST` và `PUT`; GET thường trả 405.

### Bài 6 — Có nên dùng `/-/quit` để thử khả năng HTTP không?

**Đáp án:** Không. Nó yêu cầu shutdown và có thể dừng Prometheus. Dùng `/-/healthy`/`/-/ready` làm phép thử read-only.

### Bài 7 — Cờ nào bật các API snapshot/xóa TSDB?

**Đáp án:** `--web.enable-admin-api`, độc lập với `--web.enable-lifecycle`. Không bật để dùng health probes.

### Bài 8 — Reload xong nhưng ready vẫn 200, sao biết config mới?

**Đáp án:** Kiểm tra `prometheus_config_last_reload_successful`, logs, config API, targets/rules thực tế so với expected change. Ready 200 chỉ nói server queryable.

### Bài 9 — Reload khác restart

**Đáp án:** Reload đọc lại config/rules vào process hiện tại; restart chạy process mới và khởi tạo lại toàn bộ. CLI flags thường cần restart để thay đổi.

### Bài 10 — Có thể reload bằng tín hiệu nào?

**Đáp án:** `SIGHUP` tới đúng tiến trình Prometheus, không cần bật HTTP lifecycle. `SIGTERM` là yêu cầu graceful shutdown, không phải reload.

### Bài 11 — Server healthy 200 có chứng minh `up==1`?

**Đáp án:** Không. `up` là trạng thái scrape **từng target**, không phải health của Prometheus server.

### Bài 12 — Proxy trả 502 khi gọi `/-/ready`

**Đáp án:** Xác định lỗi từ proxy/upstream, mạng, port, auth, TLS hoặc readiness Pod. Không mặc định đó là HTTP code do Prometheus `/-/ready` trả.

### Bài 13 — Probe HEAD có phù hợp không?

**Đáp án:** Có; `HEAD /-/healthy` và `HEAD /-/ready` chính thức được hỗ trợ. Cần xác minh proxy cho phép HEAD và đọc status.

### Bài 14 — Bật lifecycle để client chỉ reload nhưng muốn chặn quit

**Đáp án:** Cờ lifecycle mở **cả reload lẫn quit**. Cần policy network/proxy xác thực, chặn path quit và không cho client bypass gateway; nếu không đảm bảo, ưu tiên SIGHUP/controller.

### Bài 15 — StartupProbe có bắt buộc không?

**Đáp án:** Không bắt buộc về mặt Kubernetes syntax, nhưng rất hữu ích nếu Prometheus WAL replay lâu. Nếu không có, phải cẩn thận liveness thresholds để không tạo restart loop.

### Bài 16 — Có nên bật admin API chỉ để gọi `/api/v1/query`?

**Đáp án:** Không. Query API read-only được phục vụ độc lập, không cần mở TSDB admin functions.

### Bài 17 — Một alert về Prometheus down sẽ chạy ở đâu?

**Đáp án:** Không thể chỉ dựa vào rules trên **chính Prometheus đã chết**. Cần monitor bên ngoài/HA hoặc một hệ thống độc lập theo dõi liveness/readiness và thông báo.

### Bài 18 — Healthcheck qua path prefix

**Đề:** Proxy expose Prometheus ở `/prometheus`, nhưng Pod lắng nghe ở root.

**Đáp án:** Probe nội bộ có thể gọi `/-/ready`, client bên ngoài có thể cần `/prometheus/-/ready`. Xác nhận `--web.external-url`, `--web.route-prefix` và rewrite logic của proxy, không tự đoán.

## 31. Checklist triển khai an toàn

1. Đã xác định version Prometheus và hành vi endpoints theo tài liệu phù hợp?
2. HTTP health/readiness paths có chính xác `/-/healthy` và `/-/ready`?
3. `GET`/`HEAD` có dùng đúng method, không parse JSON envelope cho text healthcheck?
4. Có phân biệt HTTP code **200**, **503**, **401/403** và lỗi không có response?
5. Liveness có dùng `/-/healthy` với thresholds tránh restart không cần thiết?
6. Readiness có dùng `/-/ready` và hiểu nó chỉ đại diện **khả năng query**?
7. StartupProbe có đủ ngân sách cho TSDB/WAL recovery trong tình huống xấu hợp lý?
8. Probe container có tool phù hợp nếu dùng Docker healthcheck không?
9. Kubernetes/Compose health policy có tương thích port, HTTPS, auth và path prefix?
10. Client kiểm tra HTTP status và exit code, không coi `000` là 503?
11. Không suy `healthy=200` là targets `up=1` hoặc rule evaluations đang tốt?
12. Không suy `ready=200` là toàn bộ query/alerts/backend SLO đều đúng?
13. Nếu cần reload, đã kiểm tra `promtool check config`/`check rules` trước?
14. Đã xác định đúng file `--config.file`, volume mount và đường dẫn rule files?
15. Đã phân biệt reload bằng SIGHUP với restart/SIGTERM?
16. Có kế hoạch rollback khi cấu hình/rules mới bị lỗi?
17. Sau reload đã xác minh metrics/logs/config/targets/rules thay vì chỉ HTTP success?
18. Có biết `--web.enable-lifecycle` bị tắt mặc định và mở **cả reload + quit**?
19. Nếu bật lifecycle, network/auth/authorization có giới hạn cho nguồn tin cậy?
20. Có chặn khả năng bypass ingress để tới Pod/Service HTTP quản trị?
21. Không mở `--web.enable-admin-api` khi không có nhu cầu TSDB admin?
22. Không gọi thử `/-/quit` hoặc TSDB delete APIs trên production/shared server?
23. Với change-management, ai được phép thay đổi và ai có trách nhiệm nghiệm thu?
24. Có audit log sự kiện reload/quit (không log secrets) và giới hạn tần suất?
25. Có TLS/CA hợp lệ nếu endpoint đi qua mạng không tin cậy?
26. Có phân biệt lỗi từ Prometheus handler và lỗi từ proxy/ingress?
27. Có giám sát self-metrics, disk, WAL, scrape, rule evaluations và Alertmanager riêng?
28. Có một **hệ thống bên ngoài** kiểm tra Prometheus khi chính nó down?
29. Có bài test startup/reload/rollback trên staging trước khi thay production?
30. Có tài liệu hóa response semantics, URL theo từng điểm nhìn và quyền truy cập không?

**Tổng kết:** `/-/healthy` và `/-/ready` là **hai phép kiểm tra HTTP chỉ đọc** được phục vụ mà không cần cờ quản trị: healthy cho biết web handler còn đáp ứng, ready cho biết Prometheus sẵn sàng phục vụ truy vấn. Chúng **không** xác nhận targets, rule evaluations hoặc SLO của ứng dụng. Ngược lại, `/-/reload` và `/-/quit` là **lifecycle actions**, yêu cầu `--web.enable-lifecycle` được bật và phải có kiểm soát quyền truy cập; các API TSDB admin dùng `--web.enable-admin-api` **riêng**. Vận hành an toàn đòi hỏi chọn đúng probes, kiểm tra syntax trước reload, xác minh trạng thái thực tế sau thay đổi và không biến một HTTP check thành lối đi thay đổi/dừng hệ thống ngoài ý muốn.

### Tài liệu chính thức và hướng dẫn tham khảo

- [Prometheus – Management API: healthy, ready, reload và quit](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus – Command-line flags: web.enable-lifecycle và web.enable-admin-api](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus – Configuration: reload qua SIGHUP hoặc HTTP](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – HTTP API: status/config, targets, rules và TSDB Admin APIs](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Promtool: check healthy, ready, config, rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus – HTTP client configuration for promtool](https://prometheus.io/docs/prometheus/latest/configuration/promtool/)
- [Prometheus – Security model và admin endpoints](https://prometheus.io/docs/operating/security/)
- [Prometheus – Getting started: configuration reload và graceful shutdown](https://prometheus.io/docs/prometheus/latest/getting_started/)
- [Kubernetes – Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
