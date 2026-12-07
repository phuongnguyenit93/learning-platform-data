# Soạn quy trình trực vận hành và thu thập bằng chứng sự cố

> **Chương:** Giám sát vận hành  
> **Phạm vi:** InfluxDB OSS 1.x, InfluxDB OSS 2.x, InfluxDB 3 Core/Enterprise/Cloud và Telegraf. Bài này hướng dẫn xây dựng runbook trực vận hành, xử lý sự cố có kiểm soát, thu thập bằng chứng kỹ thuật, xác minh khôi phục và bàn giao. Các endpoint và lệnh chẩn đoán khác nhau theo thế hệ; luôn xác định đúng sản phẩm, phiên bản và topology trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài học, người trực có thể:

1. Nhận diện sự cố InfluxDB từ alert, log, phản ánh người dùng hoặc chỉ báo mất dữ liệu.
2. Phân cấp mức độ ảnh hưởng và điều phối vai trò trong ca trực.
3. Xác định phạm vi, mốc thời gian, dịch vụ phụ thuộc và thời điểm bắt đầu ảnh hưởng.
4. Thu thập bằng chứng trước khi restart, failover, thay cấu hình hoặc chạy thao tác khôi phục.
5. Sử dụng health endpoint, Prometheus metrics, log, system stats và Telegraf self-metrics đúng theo phiên bản.
6. Phân biệt lỗi ingest, query, storage, resource, network, authentication và downstream alerting.
7. Ghi timeline, giả thuyết, hành động, kết quả và quyết định vào incident record.
8. Xác minh khôi phục bằng phép thử end-to-end và dữ liệu thực tế.
9. Bàn giao ca trực và tạo post-incident review có hành động phòng ngừa đo được.

## 2. Nguyên tắc của quy trình trực vận hành

Một runbook tốt giúp người trực xử lý được sự cố khi chưa hiểu hết hệ thống. Mỗi bước cần trả lời bốn câu hỏi: làm gì, thực hiện ở đâu, lưu bằng chứng nào và tiêu chí nào cho phép chuyển bước.

### 2.1. Bảo toàn bằng chứng trước khi thay đổi trạng thái

Trạng thái của database có thể thay đổi hoặc mất sau restart:

- Bộ đếm trong bộ nhớ, queue, goroutine, cache và một số thống kê node có thể reset.
- Log có thể bị rotate hoặc container bị thay thế.
- Một số request đang chạy, connection và trạng thái retry biến mất khi process dừng.
- Failover có thể thay đổi node đang giữ vai trò leader hoặc nơi có dữ liệu mới nhất.

Trước khi restart, kill process, scale deployment, đổi routing, compact thủ công, xóa file hoặc restore backup, hãy lưu tối thiểu: timestamp, health, version/build, metrics snapshot, log window, resource usage, disk state, network status và các thay đổi gần nhất. Nếu dịch vụ đang gây nguy hiểm cho dữ liệu hoặc bảo mật, ưu tiên biện pháp containment được phê duyệt; ghi rõ bằng chứng nào không thể thu thập và lý do.

### 2.2. Tách quan sát khỏi can thiệp

Trong giai đoạn triage đầu tiên, ưu tiên thao tác read-only: health check, metrics scrape, log read, process status, disk/network inspection và truy vấn chẩn đoán giới hạn thời gian. Không chạy truy vấn toàn bộ lịch sử, profiling dài hoặc lệnh scan dữ liệu lớn chỉ để “xem thử”.

Mỗi thay đổi cần có:

- Người thực hiện và người phê duyệt nếu quy trình yêu cầu.
- Thời điểm bắt đầu/kết thúc.
- Trạng thái trước thay đổi và lý do thay đổi.
- Kết quả quan sát được và cách rollback.

### 2.3. Dùng đồng hồ và múi giờ nhất quán

Ghi timeline theo UTC (ISO 8601), ví dụ `2026-12-07T09:42:15Z`. Nếu hệ thống hiển thị giờ địa phương, ghi thêm offset hoặc timezone. Kiểm tra NTP/clock skew trên Telegraf, InfluxDB, proxy, message broker và máy ứng dụng. Sai lệch đồng hồ có thể khiến dữ liệu trông như đến muộn, nằm ngoài time range hoặc có thứ tự sự kiện không hợp lý.

### 2.4. Không coi một health check là bằng chứng đủ

HTTP 200 hoặc `status=pass` chỉ cho biết một số điều kiện health đã đạt tại thời điểm kiểm tra. Nó không chứng minh:

- Tất cả Telegraf agents vẫn thu thập dữ liệu.
- Dữ liệu mới đã được ghi vào đúng bucket/database.
- Query của ứng dụng đang chạy trong SLA.
- Dữ liệu không bị trễ, mất hoặc ghi trùng.
- Alert notification tới đúng người nhận.

Runbook phải kiểm tra cả đường dữ liệu từ nguồn đến nơi tiêu thụ.

## 3. Phân cấp mức độ sự cố

Severity phản ánh tác động tới dịch vụ và người dùng, không chỉ mức CPU hoặc số lượng lỗi log. Điều chỉnh ngưỡng cụ thể theo SLA, RTO/RPO và quy mô triển khai của tổ chức.

| Mức | Tác động | Ví dụ | Hành động trực |
|---|---|---|---|
| SEV-1 / Critical | Ngừng ingest/query diện rộng, nguy cơ mất dữ liệu, hỏng dữ liệu hoặc ảnh hưởng an toàn/bảo mật nghiêm trọng | Nhiều ứng dụng không ghi được; cluster không phục vụ; nghi ngờ token bị lộ; volume dữ liệu lỗi | Kích hoạt incident commander, thông báo kênh sự cố, ưu tiên bảo toàn dữ liệu và khôi phục dịch vụ |
| SEV-2 / High | Một nhóm quan trọng bị ảnh hưởng, độ trễ tăng hoặc một node/tenant mất khả năng phục vụ nhưng còn đường thay thế | Một region/nhóm sensor mất dữ liệu; query SLA vượt ngưỡng; backlog tăng liên tục | Điều tra ngay, chỉ định technical lead, cập nhật định kỳ theo chính sách |
| SEV-3 / Moderate | Suy giảm có giới hạn, còn workaround và chưa có bằng chứng mất dữ liệu | Một Telegraf agent lỗi; dashboard chậm; một alert rule lỗi | Tạo ticket/incident, sửa trong ca trực hoặc chuyển nhóm sở hữu |
| SEV-4 / Low | Cảnh báo đơn lẻ hoặc sai lệch nhỏ chưa ảnh hưởng dịch vụ | Một lần retry, disk dự báo gần ngưỡng, certificate sắp hết hạn | Ghi nhận, theo dõi xu hướng, lập kế hoạch xử lý |

### 3.1. Những yếu tố cần đánh giá

- **Phạm vi:** một sensor, một host, một bucket/database, một tenant hay toàn cluster.
- **Mức độ dữ liệu:** dữ liệu mới có bị mất, ghi trùng, sai timestamp hay chỉ đến muộn.
- **Khả năng đọc:** write, query, UI, API và export có bị ảnh hưởng giống nhau không.
- **Khả năng thay thế:** có node, region, replica, local buffer hoặc nguồn dữ liệu có thể replay không.
- **Thời gian:** sự cố đang tăng nhanh, ổn định hay tự hồi phục.
- **Rủi ro thứ cấp:** queue đầy, disk cạn, retry storm, alert storm hoặc downstream bị quá tải.

Không hạ severity chỉ vì health endpoint đang trả về trạng thái tốt nếu người dùng vẫn thiếu dữ liệu hoặc không đạt SLA.

## 4. Vai trò trong ca trực

Với hệ thống nhỏ, một người có thể kiêm nhiều vai trò; với SEV-1/SEV-2, tách vai trò giúp giảm nhầm lẫn.

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander (IC) | Xác nhận severity, điều phối người xử lý, quyết định thứ tự ưu tiên, phê duyệt bước rủi ro và cập nhật trạng thái chung |
| Technical lead / Database on-call | Điều tra InfluxDB, Telegraf, storage, query, network và đề xuất biện pháp kỹ thuật |
| Evidence recorder | Ghi timeline, lưu snapshot, command/output, log references, thay đổi và quyết định |
| Service owner | Xác nhận tác động nghiệp vụ, dữ liệu nào quan trọng, tiêu chí khôi phục và chấp nhận backfill |
| Communications lead | Gửi thông báo theo mẫu, nêu tác động đã xác nhận, workaround và thời điểm cập nhật tiếp theo |
| Escalation owner | Kết nối đội hạ tầng, storage, network, security, cloud provider hoặc vendor support |

Người thực hiện một thay đổi không nên tự kết luận thay đổi đó thành công mà không có phép kiểm tra độc lập. IC giữ quyền quyết định chuyển từ triage sang containment/recovery khi sự cố nghiêm trọng.

## 5. Vòng đời xử lý sự cố

~~~mermaid
flowchart TD
    A["Alert / báo cáo người dùng"] --> B["Xác nhận và tạo incident ID"]
    B --> C["Phân cấp severity, chỉ định vai trò"]
    C --> D["Chụp bằng chứng ban đầu"]
    D --> E["Khoanh vùng: source, network, InfluxDB, consumer"]
    E --> F{"Đã xác định giả thuyết có bằng chứng?"}
    F -->|Chưa| G["Thu thập thêm dữ liệu read-only"]
    G --> E
    F -->|Rồi| H["Containment / workaround được phê duyệt"]
    H --> I["Khôi phục có kiểm soát"]
    I --> J["Kiểm chứng end-to-end và theo dõi"]
    J --> K{"Đạt tiêu chí khôi phục?"}
    K -->|Chưa| E
    K -->|Rồi| L["Bàn giao, đóng incident, postmortem"]
~~~

### 5.1. Xác nhận alert

1. Kiểm tra alert có phải duplicate, stale hoặc đã tự hồi phục.
2. Xác định alert phát ra từ monitoring nào, metric nào, hostname/instance nào và điều kiện kích hoạt.
3. Đối chiếu bằng một nguồn độc lập: health endpoint, client error, Telegraf self-metric hoặc phép ghi/đọc kiểm thử.
4. Tạo incident ID duy nhất, ví dụ `INC-2026-1207-0042`.
5. Ghi thời điểm phát hiện, thời điểm ảnh hưởng bắt đầu (nếu biết), người báo cáo và severity ban đầu.

Không đóng alert chỉ vì nó biến mất. Xác định liệu metric đã hồi phục, scrape bị ngừng hay alert pipeline bị lỗi.

### 5.2. Khoanh vùng phạm vi

Xác định luồng:

`Sensor / Application → Telegraf / Collector → Network / Proxy → InfluxDB API → Storage → Query / Dashboard / Alert consumer`

Với từng chặng, hỏi:

- Có request được gửi đi không?
- Có response không, status code nào, latency bao lâu?
- Số điểm/bytes gửi và nhận có khớp không?
- Retry/backoff có tăng không?
- Dữ liệu đã xuất hiện trong bucket/database đích chưa?
- Consumer có query đúng database, retention, measurement/table và time range không?

Phân biệt “không có dữ liệu” với “không đọc được dữ liệu”: dữ liệu có thể đã được ghi nhưng query dùng sai token, database, bucket, measurement, time zone hoặc retention window.

### 5.3. Đưa ra giả thuyết có thể kiểm chứng

Một giả thuyết tốt có dạng:

> Từ 09:10 UTC, Telegraf trên host `sensor-gw-17` ghi tăng `metrics_dropped`; endpoint InfluxDB vẫn trả health pass. Khả năng cao lỗi nằm ở output/network/token của agent này. Kiểm tra log output và TCP/TLS tới endpoint sẽ phân biệt lỗi xác thực với lỗi reachability.

Tránh giả thuyết chung như “InfluxDB bị chậm”. Mỗi giả thuyết phải có dấu hiệu xác nhận, dấu hiệu bác bỏ và bước read-only tiếp theo.

## 6. Chuẩn bị incident record và evidence bundle

Mỗi sự cố cần một thư mục hoặc ticket chứa liên kết tới bằng chứng. Không để dữ liệu quan trọng chỉ nằm trong terminal của người trực.

### 6.1. Cấu trúc thư mục khuyến nghị

~~~text
INC-2026-1207-0042/
  00-summary/
    incident.yaml
    timeline.md
    impact.md
  01-health/
    influxdb-health.json
    readiness.txt
    ping-headers.txt
  02-metrics/
    influxdb-metrics-before.prom
    telegraf-internal-before.lp
    host-resources.txt
  03-logs/
    influxdb.log
    telegraf.log
    proxy.log
    application.log
  04-network/
    dns.txt
    connectivity.txt
    tls-handshake.txt
  05-data-checks/
    write-test.txt
    query-test.txt
    sample-window.csv
  06-changes/
    change-log.md
    config-diff-redacted.txt
  07-recovery/
    health-after.json
    metrics-after.prom
    end-to-end-check.md
  08-review/
    handover.md
    postmortem.md
~~~

Đây là cấu trúc logic; có thể dùng ticketing system hoặc object storage thay thư mục. Tránh lưu raw payload có dữ liệu cá nhân hoặc bí mật nếu không cần thiết.

### 6.2. Metadata bắt buộc trong incident record

| Trường | Nội dung |
|---|---|
| Incident ID | ID duy nhất, không tái sử dụng |
| Severity / Status | SEV-1…SEV-4; Investigating, Mitigating, Monitoring, Resolved |
| Service / Environment | Module, production/staging, region/cluster |
| Product / Version / Build | InfluxDB OSS v1/v2, 3 Core/Enterprise/Cloud; version/build/commit |
| Topology | Single node, HA/Enterprise cluster, proxy, container, Kubernetes, Cloud |
| Start / Detect / Resolve time | ISO 8601 UTC; phân biệt thời điểm ảnh hưởng và thời điểm phát hiện |
| Reporter / IC / Technical lead | Người chịu trách nhiệm từng vai trò |
| Impact | Host, tenant, database/bucket, measurement/table, nguồn và consumer bị ảnh hưởng |
| Data integrity | Mất, trễ, trùng, out-of-order, unknown hoặc chưa xác minh |
| Last known good | Mốc cuối cùng có bằng chứng dữ liệu đúng |
| Recent changes | Deploy, config, certificate, token, firewall, storage, schema hoặc traffic change |
| Evidence references | Đường dẫn/ticket/URI và checksum của file |

### 6.3. Snapshot ban đầu

Trong 5–10 phút đầu, nếu mức độ sự cố cho phép, thu thập:

1. Timestamp UTC, host, process/container/pod và version/build.
2. Health/readiness/ping response, gồm HTTP status, headers và response body.
3. Metrics endpoint snapshot, nếu endpoint được bật và có quyền truy cập.
4. Log của InfluxDB, Telegraf, proxy và ứng dụng trong khoảng thời gian có liên quan.
5. CPU, memory, disk free/inodes, disk latency, network errors và open file descriptors.
6. Queue/retry/drop counters ở Telegraf hoặc upstream collectors.
7. Một phép kiểm tra query nhỏ, giới hạn time range và số dòng.
8. Change log và trạng thái deployment gần nhất.

Với Kubernetes, lưu pod/node state, events và log đúng container:

~~~bash
kubectl get pods -n telemetry -o wide
kubectl describe pod influxdb-0 -n telemetry
kubectl get events -n telemetry --sort-by=.lastTimestamp
kubectl logs influxdb-0 -n telemetry --all-containers=true --since=30m
~~~

Thay namespace, pod và container theo môi trường thật. Với Telegraf chạy như Windows service, kiểm tra Windows Event Log ngoài file log do agent cấu hình.

### 6.4. Lưu command và output

Mỗi command record cần có:

~~~text
Evidence ID: E-014
Incident: INC-2026-1207-0042
Captured at: 2026-12-07T09:42:15Z
Host: influxdb-01
Operator: oncall-db
Command: curl ... /health
Exit code: 0
Output file: 01-health/influxdb-health.json
SHA-256: <hash>
Interpretation: endpoint trả status=pass; chưa xác minh write/query end-to-end
~~~

Ghi cả exit code và stderr. Nếu command thất bại, output lỗi cũng là bằng chứng; không xóa nó để thay bằng lần chạy thành công sau đó.

### 6.5. Bằng chứng cấu hình và thay đổi

Lưu phiên bản cấu hình đã triển khai, commit/release ID và diff giữa cấu hình trước/sau. Redact:

- API tokens, passwords, client secrets, private keys và certificate private material.
- Connection strings có credential.
- Email, user ID, IP public hoặc payload nhạy cảm nếu chính sách yêu cầu.

Không dùng lệnh dump toàn bộ environment hoặc config vào ticket nếu chứa secret. Ghi tên biến/setting và trạng thái đã cấu hình; không ghi giá trị bí mật.

## 7. Tính toàn vẹn, bảo mật và lưu giữ bằng chứng

### 7.1. Bảo vệ bằng chứng

- Dùng storage/ticket có access control và audit log.
- Tách quyền đọc incident evidence khỏi quyền sửa/xóa.
- Giữ bản gốc bất biến nếu quy trình security/compliance yêu cầu.
- Ghi checksum SHA-256 cho file quan trọng; không sửa file gốc sau khi đã hash.
- Ghi lại mọi bản đã redact hoặc chuyển đổi định dạng.
- Đặt retention theo chính sách incident, privacy và legal hold.

### 7.2. Không làm lộ bí mật khi điều tra

Metrics labels, logs và query strings có thể chứa tenant name, host, email, token fragment hoặc dữ liệu người dùng. Trước khi chia sẻ với vendor hoặc nhóm ngoài:

1. Redact secret và dữ liệu cá nhân.
2. Giữ nguyên timestamp, error code, field names và cấu trúc cần thiết để tái hiện lỗi.
3. Dùng correlation ID/host alias nhất quán để người điều tra vẫn nối được sự kiện.
4. Ghi rõ bản nào đã redact và ai thực hiện.

### 7.3. Khi nào cần escalation security

Kích hoạt security incident process nếu có dấu hiệu token bị lộ, truy cập trái phép, dữ liệu bị sửa/xóa, endpoint quản trị công khai ngoài dự kiến hoặc log/audit bị can thiệp. Không rotate token hoặc xóa user ngay khi chưa ghi nhận phạm vi và bằng chứng cần thiết, trừ khi containment khẩn cấp được security lead phê duyệt.

## 8. Xác định sản phẩm, phiên bản và topology trước khi chẩn đoán

InfluxDB v1, v2 và v3 có API, mô hình dữ liệu và công cụ chẩn đoán khác nhau. Không áp dụng lệnh của thế hệ này lên thế hệ khác.

### 8.1. Nhận diện phiên bản

Với OSS v1/v2:

~~~bash
influxd version
~~~

Với InfluxDB 3:

~~~bash
influxdb3 --version
~~~

Nếu không truy cập được shell, dùng endpoint ping theo đúng thế hệ và lưu response headers. InfluxDB v1 thường trả version trong header `X-Influxdb-Version`; InfluxDB 3 Core/Enterprise/Cloud trả version trong body/headers của GET `/ping` theo release.

Không suy đoán phiên bản từ tên container hoặc dashboard. Ghi rõ edition (OSS, Enterprise, Cloud), version, build/commit và thời điểm thu thập.

### 8.2. Ghi lại topology

Vẽ nhanh các thành phần:

~~~mermaid
flowchart LR
    A["Sensors / Applications"] --> B["Telegraf / Collectors"]
    B --> C["Proxy / Load balancer"]
    C --> D["InfluxDB nodes"]
    D --> E["Storage / Object store"]
    D --> F["Query clients / Dashboards"]
    F --> G["Alert / Notification system"]
~~~

Ghi rõ:

- Hostname, role và region của từng node.
- Có reverse proxy/load balancer hay không.
- Storage local disk, network volume hay object storage.
- Telegraf agents chạy trên host, container hay Kubernetes.
- Query/alert consumers và nơi nhận notification.
- Backup/replication/HA arrangement.
- Luồng nào được phép retry hoặc replay.

## 9. Health, readiness và metrics theo từng thế hệ

### 9.1. Bảng đối chiếu nhanh

| Sản phẩm | Health / version | Internal metrics / diagnostics | Ghi chú trực |
|---|---|---|---|
| InfluxDB OSS v1 | `GET /ping`; `GET /health` trên các bản hỗ trợ | `/metrics` Prometheus; `/debug/vars`; `SHOW STATS`; `SHOW DIAGNOSTICS`; `_internal` | `/ping` mặc định trả 204; `SHOW STATS` reset khi restart; hạn chế debug endpoints |
| InfluxDB OSS v2 | `GET /health`; `GET /ready`; `GET /ping` | `GET /metrics` Prometheus; `/debug/pprof` | `/health` trả JSON checks; từ v2.10 có diagnostics chi tiết hơn; auth mode có thể ẩn checks/version với caller không đủ quyền |
| InfluxDB 3 Core / Enterprise | `GET /health`; `GET /api/v1/health`; `GET /ping` | `GET /metrics` Prometheus; logs/system tables; system metrics plugin nếu cấu hình | `/health` và `/metrics` mặc định yêu cầu auth theo docs hiện hành; `/ping` phải dùng GET, HEAD trả 404 |
| InfluxDB 3 Cloud | `GET /ping` | Theo API/telemetry và khả năng quan sát do dịch vụ cung cấp | Không hỗ trợ `/health`; dùng `/ping` để kiểm tra reachability/version |

Endpoint có thể bị proxy rewrite, auth middleware hoặc hardening làm thay đổi hành vi. Xác minh trực tiếp từ mạng client và lưu response body/header, không chỉ ghi “curl thành công”.

### 9.2. Cách đọc health và readiness

- **Liveness:** process còn phản hồi hay không.
- **Readiness:** instance đã sẵn sàng nhận workload chưa.
- **Health:** các kiểm tra nội bộ đang pass/fail ra sao.
- **Metrics:** xu hướng hiệu năng/tài nguyên và bộ đếm workload.
- **Synthetic check:** phép ghi/đọc nhỏ qua đường API thực tế.

Không dùng liveness làm readiness. Trong lúc startup/recovery, process có thể sống nhưng chưa sẵn sàng phục vụ query/write. Ngược lại, một health endpoint có thể báo pass trong khi một bucket cụ thể hoặc Telegraf agent vẫn lỗi.

### 9.3. Metrics cần theo dõi

Tổ chức metrics theo bốn lớp:

| Lớp | Nhóm tín hiệu | Ví dụ |
|---|---|---|
| Service | Availability, request, error, latency | health, HTTP 4xx/5xx, write/query request rate, p50/p95/p99 |
| Database | Query/write engine, cache, compaction, WAL/TSM/Parquet | query duration, rejected writes, queue, compaction backlog, file count |
| Host / Runtime | CPU, memory, GC, goroutine/thread, file descriptor | RSS, heap, GC pause, load, disk IOPS/latency, inode |
| Pipeline | Collector, network, proxy, consumer | gathered/written/dropped metrics, retry, queue depth, scrape freshness |

Đừng chỉ xem giá trị tuyệt đối. So sánh với baseline cùng khung giờ, ngày trong tuần, traffic volume và số node. Counter tăng là bình thường; điều quan trọng là tốc độ tăng, tỷ lệ lỗi và tương quan với latency/backlog.

## 10. Quy trình chẩn đoán InfluxDB OSS 1.x

### 10.1. Kiểm tra process và version

~~~bash
influxd version
sudo systemctl status influxdb
sudo journalctl -u influxdb --since "30 minutes ago" --no-pager
~~~

Nếu cài bằng package/service khác, dùng đúng service manager và đường dẫn log của triển khai. Lưu trạng thái exit code, restart count và timestamp process start.

### 10.2. Ping và version header

~~~bash
curl -sS -D ping-headers.txt -o ping-body.txt \
  -w "http_code=%{http_code} total=%{time_total}\n" \
  http://127.0.0.1:8086/ping
~~~

`/ping` của InfluxDB v1 thường trả `204 No Content`. Header `X-Influxdb-Version` giúp xác định version. Nếu authentication bật và ping auth được cấu hình, request cần credential; đừng suy ra service down từ HTTP 401.

### 10.3. SHOW STATS và SHOW DIAGNOSTICS

Dùng InfluxQL qua CLI với truy vấn read-only:

~~~sql
SHOW STATS;
SHOW DIAGNOSTICS;
SHOW STATS FOR 'indexes';
~~~

`SHOW STATS` trả thống kê các component đang bật; số liệu giữ trong bộ nhớ và reset khi node restart. `SHOW DIAGNOSTICS` cung cấp thông tin build, uptime, hostname, config, memory và Go runtime. Lưu output trước khi restart. Với cluster, chạy trên từng node và gắn nhãn hostname/role.

### 10.4. _internal và /debug/vars

InfluxDB v1 có thể ghi internal runtime/performance metrics vào database `_internal`; query bằng InfluxQL:

~~~sql
SHOW MEASUREMENTS ON "_internal";
SELECT * FROM "_internal".."httpd" WHERE time > now() - 15m LIMIT 20;
~~~

Measurement thực tế phụ thuộc phiên bản/component đang bật; kiểm tra schema trước khi viết query dashboard. `SHOW STATS` và `_internal` không đồng nhất: SHOW STATS là snapshot trong bộ nhớ, còn _internal là chuỗi thống kê được lưu theo thời gian.

Endpoint `/debug/vars` trả internal stats; `/debug/pprof` cung cấp runtime profiles. Các endpoint debug có thể chứa thông tin vận hành nhạy cảm và tạo tải khi profiling. Chỉ truy cập từ host quản trị/localhost, giới hạn auth/firewall và chỉ bật profile theo thời lượng đã thống nhất.

**Lưu ý production:** tài liệu InfluxDB v1 cảnh báo việc lưu `_internal` có thể tạo overhead không cần thiết trên cluster bận. Không bật hoặc tăng tần suất lưu internal metrics trong lúc cluster đang quá tải nếu chưa đánh giá. Có thể scrape `/metrics` ra hệ thống giám sát bên ngoài để tách tải quan sát khỏi database đang gặp sự cố.

### 10.5. /metrics và pprof

`GET /metrics` xuất Prometheus exposition format trên các bản hỗ trợ. Kiểm tra cấu hình `ping-auth-enabled` vì nó ảnh hưởng auth của `/ping`, `/metrics` và endpoint status cũ; `pprof-auth-enabled` kiểm soát auth của debug endpoints trong cấu hình phù hợp.

Không mở `/debug/pprof`, `/debug/vars` hoặc `/debug/requests` ra Internet. Nếu cần CPU/heap profile, lưu thời điểm bắt đầu/kết thúc và thời lượng profile, tránh lấy nhiều profile đồng thời trên node đang quá tải.

## 11. Quy trình chẩn đoán InfluxDB OSS 2.x

### 11.1. Health, readiness và ping

~~~bash
curl -sS -D ping-headers.txt -o ping-body.txt \
  -w "http_code=%{http_code} total=%{time_total}\n" \
  http://127.0.0.1:8086/ping

curl -sS -D health-headers.txt -o health.json \
  http://127.0.0.1:8086/health

curl -sS -D ready-headers.txt -o ready.txt \
  http://127.0.0.1:8086/ready
~~~

Nếu auth bật, gửi token qua header từ secret/environment được bảo vệ; không đưa token literal vào ticket hoặc command history:

~~~bash
curl -sS \
  -H "Authorization: Bearer $INFLUX_TOKEN" \
  http://127.0.0.1:8086/health
~~~

Đọc trường `status` và `checks` trong JSON. InfluxDB OSS 2.10 cải thiện health/startup diagnostics; với `health-auth-mode` hoặc `hardening-enabled`, caller không có operator permission có thể không thấy check messages, measure groups, version hoặc commit. HTTP status code đơn lẻ không đủ để diễn giải health body.

### 11.2. Metrics endpoint

~~~bash
curl -sS \
  -H "Authorization: Bearer $INFLUX_TOKEN" \
  http://127.0.0.1:8086/metrics \
  -o influxdb-metrics.prom
~~~

`/metrics` xuất Prometheus text format; có thể chứa nhóm Boltdb, Go runtime, HTTP API, objects/queries, services, storage và tasks tùy phiên bản. Endpoint có thể bị tắt bằng `metrics-disabled`. Nếu 404 hoặc không có dữ liệu, kiểm tra đúng version, cấu hình endpoint, proxy path và quyền truy cập trước khi kết luận database lỗi.

### 11.3. Logs và runtime diagnostics

~~~bash
sudo journalctl -u influxdb --since "30 minutes ago" --no-pager
~~~

Kiểm tra log startup, query/write errors, compaction, storage, task scheduler, token/auth và connection failures. Chỉ bật debug log hoặc pprof khi có giả thuyết cụ thể; log quá chi tiết có thể chứa query text, hostname hoặc metadata nhạy cảm, đồng thời tăng disk I/O.

### 11.4. Đọc metrics theo xu hướng

Những câu hỏi nên trả lời:

- Request rate có giảm bất thường hay chỉ do upstream không gửi?
- Write/query error rate tăng từ thời điểm nào?
- Latency tăng cùng CPU, disk I/O hay queue/backpressure?
- Heap/RSS tăng liên tục hay chỉ tăng theo traffic?
- Task/compaction có backlog không?
- Có dấu hiệu token/auth lỗi hàng loạt sau rotation không?

Không coi một metric đơn lẻ là root cause. Ghép time series của server, host, Telegraf và ứng dụng theo cùng UTC timeline.

## 12. Quy trình chẩn đoán InfluxDB 3 Core, Enterprise và Cloud

### 12.1. InfluxDB 3 Core / Enterprise

Server information API cung cấp:

- `GET /health` hoặc `GET /api/v1/health`: kiểm tra service đang chạy; trả `OK` khi thành công.
- `GET /metrics`: Prometheus-compatible server metrics.
- `GET /ping`: thông tin version/build/process.

Ví dụ:

~~~bash
curl -sS -D health-headers.txt \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  https://localhost:8181/health

curl -sS -D metrics-headers.txt \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  https://localhost:8181/metrics \
  -o influxdb3-metrics.prom

curl -sS -D ping-headers.txt \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  https://localhost:8181/ping \
  -o ping.json
~~~

Tài liệu Core hiện hành yêu cầu authentication mặc định cho health endpoint; metrics endpoint cũng phải được gọi theo chính sách auth của release. Một số release cho phép opt out auth đối với health/ping/metrics; không bật public access chỉ để scraper tiện hơn. `/ping` yêu cầu GET; HEAD có thể trả 404, vì vậy không dùng HEAD để kiểm tra v3.

### 12.2. InfluxDB 3 Cloud

InfluxDB 3 Cloud không hỗ trợ `/health` như Core/Enterprise; endpoint này trả 404. Dùng GET `/ping` để kiểm tra reachability và version. Endpoint Cloud yêu cầu authentication theo docs; nếu endpoint hoạt động nhưng truy vấn bị 403, kiểm tra quyền token và database scope.

Với managed Cloud, người trực không truy cập host logs, process hoặc filesystem của backend. Evidence bundle cần tập trung vào API response, client/Telegraf logs, request timing, token scope (không ghi token), service status/usage trong control plane và support reference của nhà cung cấp.

### 12.3. System metrics plugin và processing engine logs

InfluxDB 3 Core có System Metrics Plugin để thu thập CPU, memory, disk và network từ host. Đây là plugin/trigger cần cấu hình, không nên mặc định cho rằng mọi Core instance đã bật sẵn.

Nếu plugin được triển khai, log trigger có thể lưu trong bảng `system.processing_engine_logs` của database trigger:

~~~sql
SELECT event_time, trigger_name, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'system_metrics_trigger'
ORDER BY event_time DESC
LIMIT 20;
~~~

Kiểm tra database/trigger name đúng với triển khai. Nếu trigger interval quá ngắn hoặc theo dõi quá nhiều disk partitions, chính plugin có thể làm tăng CPU. Khi thấy CPU tăng cùng thời điểm trigger chạy, kiểm tra trigger interval và plugin logs trước khi kết luận query engine có vấn đề.

Không nhầm usage telemetry gửi về InfluxData với endpoint metrics cục bộ. Usage telemetry mô tả dữ liệu sử dụng sản phẩm được thu thập theo chính sách telemetry; `/metrics` là API nội bộ phục vụ monitoring tại instance.

## 13. Giám sát chính Telegraf và collector pipeline

InfluxDB có thể khỏe trong khi Telegraf ngừng thu thập, queue đầy hoặc output retry. Mỗi agent cần có self-monitoring và log tập trung.

### 13.1. Bật internal input plugin

~~~toml
[[inputs.internal]]
  ## Thu thập memory stats của Telegraf.
  collect_memstats = true

  ## Thu thập Go runtime metrics nếu cần.
  collect_gostats = false

  ## Tách thống kê theo từng plugin instance.
  per_instance = true
~~~

Các measurement hữu ích:

| Measurement | Field / signal | Ý nghĩa điều tra |
|---|---|---|
| `internal_agent` | `metrics_gathered` | Số metrics agent thu thập |
| `internal_agent` | `metrics_written` | Số metrics được ghi qua output pipeline |
| `internal_agent` | `metrics_dropped` | Metrics bị loại/bỏ |
| `internal_agent` | `gather_errors` | Input plugin gặp lỗi gather |
| `internal_agent` | `gather_timeouts` | Input gather timeout |
| `internal_gather` | `gather_time_ns` | Thời gian gather theo input |
| `internal_gather` | `gather_timeouts` | Timeout theo input |
| `internal_write` | `buffer_size` / `buffer_limit` | Mức sử dụng buffer của output và giới hạn buffer |
| `internal_write` | `metrics_dropped` | Metrics bị loại ở output pipeline |

Tên measurement/field cụ thể có thể thay đổi theo Telegraf version và plugin. Đọc metric output thực tế từ đúng agent trước khi viết alert. Buffer size tăng dần tới buffer limit cho thấy output không theo kịp tốc độ gather; khi buffer đầy, metrics có thể bị drop.

### 13.2. Phân biệt gather lỗi và write lỗi

- `metrics_gathered` giảm: kiểm tra input plugin, quyền đọc OS/API, DNS, sensor gateway và lịch gather.
- `gather_errors` tăng: kiểm tra log của input tương ứng và endpoint nguồn.
- `metrics_dropped` tăng: kiểm tra filter, processor, output queue/backpressure và output errors.
- `metrics_written` thấp hơn `metrics_gathered` kéo dài: kiểm tra output plugin, retry, network và server response.
- `internal_write.buffer_size` tiến sát `buffer_limit`: kiểm tra output latency, retry, rate limit và capacity phía đích.
- Gather bình thường nhưng database không có điểm mới: kiểm tra output URL, bucket/database, token scope, timestamp và retention.

Không chỉ nhìn aggregate metrics toàn agent fleet. Dùng tag host/plugin/instance để tìm một agent hỏng giữa hàng trăm agent khỏe.

### 13.3. Ví dụ kiểm tra output và log

~~~bash
sudo journalctl -u telegraf --since "30 minutes ago" --no-pager
~~~

Trong container:

~~~bash
docker logs --since 30m telegraf-agent
~~~

Lưu log trước khi restart agent. Kiểm tra số lần retry, HTTP status, TLS/auth error, queue capacity và thời điểm output cuối cùng thành công. Không copy token hoặc Authorization header vào incident record.

## 14. Playbook tình huống thường gặp

### 14.1. Ingest dừng hoặc dữ liệu đến trễ

**Triệu chứng:** dữ liệu mới không xuất hiện; write request lỗi; số liệu Telegraf gathered/written chênh lệch.

**Trình tự điều tra:**

1. Chốt last-known-good timestamp theo UTC và xác định nguồn/host bị ảnh hưởng.
2. So sánh `internal_agent` hoặc collector counters giữa gathered, written, dropped và gather_errors.
3. Kiểm tra log input/output của Telegraf trong đúng time window.
4. Kiểm tra DNS, TCP/TLS, proxy, HTTP status và token scope từ agent host.
5. Kiểm tra health và metrics InfluxDB; xem write request/error rate và storage pressure.
6. Thực hiện query giới hạn thời gian trên database/bucket đích để xác nhận dữ liệu có được ghi không.
7. Nếu upstream có local buffer, xác minh dung lượng và replay policy trước khi yêu cầu replay.

**Không làm:** restart toàn bộ agent fleet cùng lúc; replay không giới hạn khi chưa ước lượng duplicate/volume; đổi token hoặc URL đồng loạt mà chưa thử một agent canary.

**Bằng chứng cần lưu:** host/agent ID, last success, error codes, queue depth, gathered/written/dropped, DNS/TLS test, write response và query xác nhận.

### 14.2. Query chậm hoặc timeout

**Triệu chứng:** dashboard/API tăng latency, timeout, query concurrency hoặc CPU tăng.

**Trình tự điều tra:**

1. Lưu query ID/request ID, thời điểm, database/bucket, range và caller (đã redact).
2. Đo latency p50/p95/p99 và error rate; so với baseline cùng traffic.
3. Kiểm tra query có mở time range quá rộng, scan nhiều measurement/table hoặc cardinality cao không.
4. So sánh query latency với CPU, memory/GC, disk I/O, cache, compaction và concurrent requests.
5. Chạy một query kiểm tra nhỏ với time range giới hạn; tránh chạy lại query nặng nhiều lần.
6. Kiểm tra deployment/config change, schema/tag explosion và thay đổi traffic.
7. Nếu cần profiling, IC/technical lead phê duyệt và giới hạn thời lượng; lưu profile kèm timestamp.

**Bằng chứng cần lưu:** query shape đã redact, range, request ID, latency, error, resource snapshot, metrics trước/sau và phiên bản dashboard/app.

### 14.3. Health fail hoặc API không truy cập được

**Trình tự điều tra:**

1. Kiểm tra process/service/container/pod state và restart count.
2. Kiểm tra bind address/listener, DNS, route, firewall, security group và TLS handshake.
3. Kiểm tra health/readiness/ping đúng endpoint của product/version.
4. Đọc startup/error logs trong time window; xem disk full, permission, certificate, auth hoặc storage mount.
5. Nếu process đang chạy nhưng health fail, xác định check nào fail và dependency nào liên quan.
6. Chỉ restart khi đã lưu evidence và có căn cứ cho thấy restart an toàn; với cluster, xác minh quorum/replication/failover trước.

**Bằng chứng cần lưu:** process status, version, health body, response headers, listener state, disk/mount state, logs, cluster membership và thời điểm restart gần nhất.

### 14.4. Disk đầy hoặc storage tăng bất thường

**Trình tự điều tra:**

1. Chụp disk free, inode, mount, filesystem errors và tốc độ tăng dung lượng.
2. Xác định volume nào chứa data, WAL, logs, cache, backup hoặc temporary files.
3. Đối chiếu ingestion rate, retention policy, compaction backlog và backup jobs.
4. Kiểm tra file lớn theo quy trình read-only; không xóa file TSM/Parquet/WAL thủ công.
5. Xác minh backup gần nhất, tính toàn vẹn và nơi có thể mở rộng volume.
6. Chỉ điều chỉnh retention hoặc scale storage khi owner dữ liệu phê duyệt và đã hiểu ảnh hưởng.

**Bằng chứng cần lưu:** disk/inode snapshot, mount info, file/volume growth, retention settings đã redact, compaction logs, backup status và ước lượng thời gian tới full.

### 14.5. Alert không phát hoặc notification không tới

**Trình tự điều tra:**

1. Xác minh điều kiện alert có thực sự xảy ra và query có trả dữ liệu.
2. Kiểm tra alert rule evaluation, task/monitor logs và trạng thái scheduler.
3. Kiểm tra notification endpoint, DNS/TLS, credentials, rate limit và HTTP response.
4. Kiểm tra alert có bị silence, route sai, deduplicate hoặc gửi vào channel cũ không.
5. Gửi một notification test theo quy trình, không spam kênh người dùng.
6. Đối chiếu monitoring system độc lập để phát hiện watcher-of-watcher failure.

**Bằng chứng cần lưu:** alert ID, rule revision, evaluation time, result, notification attempt, response status và receiver.

### 14.6. Nghi ngờ dữ liệu mất, trùng hoặc sai timestamp

**Trình tự điều tra:**

1. Xác định measurement/table, tag set, time range và nguồn tạo điểm.
2. So sánh upstream count/sequence với số điểm đã query được; ghi rõ cách tính và giới hạn.
3. Kiểm tra clock/NTP, timestamp precision, timezone conversion và retry semantics.
4. Xác định write retry có gửi lại cùng series+timestamp+field hay tạo timestamp mới.
5. Kiểm tra retention/deletion, downsampling, duplicate merge behavior và backfill.
6. Lưu mẫu dữ liệu tối thiểu đã redact và query dùng để phát hiện chênh lệch.
7. Không chạy delete, overwrite hoặc backfill toàn bộ trước khi service owner xác nhận dữ liệu chuẩn.

**Bằng chứng cần lưu:** sample line protocol/rows đã redact, timestamp raw, precision, source sequence ID, write logs, query và expected-vs-observed counts.

## 15. Tiêu chí khôi phục và xác minh end-to-end

Một incident chỉ chuyển sang Resolved khi các tiêu chí đã được thống nhất đạt đủ. Health pass là điều kiện cần, không phải điều kiện duy nhất.

### 15.1. Ma trận xác minh

| Lớp | Phép kiểm tra | Tiêu chí |
|---|---|---|
| Service | Health/readiness/ping | Endpoint đúng version, trạng thái ổn định qua nhiều lần kiểm tra |
| Network | DNS/TCP/TLS/API | Client production kết nối được, không bypass policy |
| Ingest | Telegraf gathered/written/dropped; write response | Không có lỗi tăng, queue/backlog giảm về mức bình thường |
| Storage | Disk/inode/compaction/volume | Còn headroom theo capacity policy; không có lỗi storage mới |
| Query | Synthetic query và query ứng dụng | Latency/error trở lại SLA |
| Data integrity | Kiểm tra sample window, freshness, duplicate/gap | Service owner xác nhận dữ liệu mới đúng và khoảng thiếu đã được xử lý hoặc chấp nhận |
| Alerting | Test notification và alert evaluation | Cảnh báo tới đúng receiver, không bị mute nhầm |
| Operations | Log/restart/cluster state | Không còn restart loop, backlog tăng hoặc error storm |

### 15.2. Synthetic write/read

Dùng measurement/table kiểm thử và tag riêng để không làm nhiễu dữ liệu nghiệp vụ. Ví dụ với InfluxDB 2.x:

~~~bash
curl --request POST \
  "http://127.0.0.1:8086/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_TEST_BUCKET&precision=ns" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-binary "ops_probe,probe_id=incident-check value=1i $(date +%s%N)"
~~~

Sau write, query đúng bucket/time range bằng API hoặc client chính thức và xác nhận một điểm probe xuất hiện. Ví dụ này cần token có quyền write và query phù hợp; dùng bucket thử nghiệm riêng, không ghi vào measurement sản xuất nếu chưa có quy ước.

Với InfluxDB v1, dùng database thử nghiệm và API `/write`, `/query` theo InfluxQL. Với InfluxDB 3, dùng `/api/v3/write_lp` hoặc API tương thích được client sử dụng, rồi query SQL/InfluxQL trong database test. Không dùng chung một cú pháp API cho mọi thế hệ.

### 15.3. Xác nhận freshness và backlog

Chọn một hoặc nhiều nguồn chuẩn có timestamp/event ID. So sánh:

- Event time từ sensor/application.
- Receive time tại Telegraf/collector.
- Write accepted time từ InfluxDB response/log.
- Query visible time từ consumer.

Chênh lệch giữa các mốc giúp xác định dữ liệu chậm ở source, collector, network, write queue hay query visibility. Không dùng server ingestion time thay event time nếu nghiệp vụ yêu cầu đo độ trễ từ sensor.

### 15.4. Theo dõi sau khôi phục

Giữ incident ở trạng thái Monitoring trong một khoảng đủ dài để bao phủ ít nhất một chu kỳ traffic/collection/alert quan trọng. Theo dõi error rate, queue, disk growth, query latency, restart count và freshness. Chỉ đóng khi không có dấu hiệu tái phát và service owner xác nhận.

## 16. Bàn giao ca trực

Nếu incident chưa đóng khi hết ca, bàn giao bằng văn bản và thực hiện verbal handoff cho người nhận.

### 16.1. Nội dung bàn giao tối thiểu

~~~text
Incident ID / Severity / Status:
Current impact:
Start time / Last known good:
Affected nodes, buckets/databases, agents and consumers:
Confirmed facts:
Current hypotheses and evidence for/against:
Actions already taken (who / when / result):
Actions in progress:
Risks / rollback point:
Next action and owner:
Next update due:
Evidence folder / ticket links:
Secrets redacted: yes/no
~~~

### 16.2. Không bàn giao bằng lời nói đơn thuần

Người nhận phải xác nhận đã hiểu severity, tác động, trạng thái hiện tại và hành động tiếp theo. Chỉ định rõ ai có quyền phê duyệt thay đổi tiếp theo. Không để một command chạy nền hoặc một terminal session quan trọng chỉ tồn tại trên máy người trực cũ.

## 17. Đóng sự cố và post-incident review

Postmortem tập trung vào cách hệ thống và quy trình đã tạo điều kiện cho sự cố, không tìm người để quy lỗi.

### 17.1. Cấu trúc postmortem

1. **Summary:** tác động, thời lượng, severity, dịch vụ và người dùng bị ảnh hưởng.
2. **Timeline:** phát hiện, xác nhận, containment, recovery, validation và closure.
3. **Impact:** số agent/host/tenant, khoảng dữ liệu trễ/mất, query/API ảnh hưởng.
4. **Root cause:** cơ chế kỹ thuật đã được bằng chứng xác nhận; tách root cause khỏi contributing factors.
5. **Detection:** alert nào phát hiện, alert nào thiếu hoặc đến muộn.
6. **Response:** điều gì hiệu quả, bước nào gây chậm hoặc tăng rủi ro.
7. **Recovery:** workaround, replay/backfill, data validation và rollback.
8. **Follow-up:** action, owner, due date, success metric và priority.

### 17.2. Viết action có thể kiểm chứng

Tránh action chung như “cải thiện monitoring”. Viết:

| Chưa đủ cụ thể | Action có thể kiểm chứng |
|---|---|
| Theo dõi Telegraf tốt hơn | Tạo alert khi `metrics_dropped` tăng liên tục trong 3 chu kỳ và thêm host/plugin vào notification |
| Cải thiện disk alert | Cảnh báo theo thời gian dự kiến tới full dựa trên tốc độ tăng 24 giờ, không chỉ ngưỡng phần trăm |
| Kiểm tra query | Lưu p95 latency theo query class và cảnh báo khi vượt SLA trong N cửa sổ liên tiếp |
| Cải thiện quy trình trực | Thêm checklist evidence trước restart vào runbook, diễn tập và xác nhận mọi trường đều được ghi |

Mỗi action có một owner, due date, tiêu chí nghiệm thu và liên kết incident gốc.

## 18. Checklist nhanh cho người trực

### Khi vừa nhận alert

- [ ] Xác nhận alert, tạo incident ID và ghi UTC timestamp.
- [ ] Phân cấp severity và chỉ định IC/technical lead/recorder.
- [ ] Xác định InfluxDB product, version, edition và topology.
- [ ] Xác định nguồn dữ liệu, agent, bucket/database và consumer bị ảnh hưởng.
- [ ] Ghi last-known-good và phạm vi thời gian ảnh hưởng.

### Trước khi restart hoặc thay đổi

- [ ] Lưu health/readiness/ping body và headers.
- [ ] Lưu metrics snapshot và Telegraf self-metrics.
- [ ] Lưu log window từ InfluxDB, Telegraf, proxy và ứng dụng.
- [ ] Lưu CPU/memory/disk/network snapshot.
- [ ] Lưu version/build/config revision đã redact.
- [ ] Ghi giả thuyết, lý do, người phê duyệt và rollback plan.

### Trước khi đóng incident

- [ ] Health/readiness ổn định qua nhiều lần kiểm tra.
- [ ] Write/read synthetic test thành công.
- [ ] Freshness, backlog và error rate trở về baseline/SLA.
- [ ] Dữ liệu mất/trễ/trùng được xác định và owner chấp nhận phương án xử lý.
- [ ] Query consumer và alert notification hoạt động.
- [ ] Incident timeline/evidence đã được lưu và bảo vệ.
- [ ] Handover/postmortem actions có owner và due date.

## 19. Bài thực hành: diễn tập sự cố Telegraf ghi dữ liệu thất bại

**Bối cảnh:** dashboard của nhà máy không có dữ liệu mới trong 12 phút. InfluxDB OSS 2.x health endpoint trả pass. Một nhóm Telegraf agent báo output retry.

### Bước 1 — Tạo incident record

Tạo ID, ghi thời điểm phát hiện, last-known-good, site/host ảnh hưởng và severity ban đầu. Chỉ định người giữ timeline.

### Bước 2 — Chụp bằng chứng

Lưu `/health`, `/metrics`, log Telegraf, log InfluxDB, DNS/TCP/TLS test và resource snapshot. Ghi version/build và config revision đã redact.

### Bước 3 — So sánh self-metrics

Tìm agent có `metrics_gathered` vẫn tăng nhưng `metrics_written` đứng yên, `metrics_dropped` hoặc output errors tăng. Xác định input plugin nào còn hoạt động.

### Bước 4 — Kiểm tra đường kết nối

Từ một agent bị ảnh hưởng, kiểm tra DNS, port, TLS và API response tới endpoint. Không in token. So sánh với một agent khỏe trong cùng subnet.

### Bước 5 — Kiểm tra InfluxDB

So sánh write rate/error metrics, log write endpoint và disk pressure. Nếu database vẫn nhận writes từ agent khỏe, giả thuyết lỗi toàn server yếu đi; tập trung vào agent, proxy route hoặc token scope.

### Bước 6 — Thử biện pháp trên một agent canary

Sau khi xác định nguyên nhân, thay đổi một agent trước, ghi lại config diff, kiểm tra write/read và theo dõi queue. Chỉ rollout phần còn lại khi canary ổn định.

### Bước 7 — Xác minh dữ liệu

So sánh event timestamp, expected sample count và query result trong khoảng thiếu. Xác định local buffer có thể replay không; kiểm tra duplicate semantics trước khi backfill.

### Bước 8 — Đóng và rút kinh nghiệm

Ghi timeline, root cause đã xác nhận, impact, bằng chứng, action để alert output queue/dropped metrics và người chịu trách nhiệm.

## 20. Câu hỏi tự đánh giá

1. Vì sao cần lưu `SHOW STATS` trước khi restart InfluxDB v1?  
   **Đáp án:** Thống kê trong bộ nhớ reset khi node restart; nếu chưa lưu, mất bằng chứng về trạng thái trước sự cố.

2. Health endpoint trả pass có chứng minh Telegraf đang ghi dữ liệu không?  
   **Đáp án:** Không. Cần kiểm tra self-metrics/log của Telegraf và write/read end-to-end.

3. InfluxDB 3 Cloud có dùng `/health` như Core không?  
   **Đáp án:** Không. Dùng GET `/ping` để kiểm tra reachability/version theo tài liệu Cloud.

4. Vì sao phải ghi UTC timestamp trong incident timeline?  
   **Đáp án:** Để ghép log/metrics giữa các host, region và timezone mà không tạo nhầm thứ tự sự kiện.

5. Khi nào cần gọi security incident process?  
   **Đáp án:** Khi có dấu hiệu token lộ, truy cập trái phép, dữ liệu bị sửa/xóa hoặc endpoint quản trị bị phơi lộ ngoài dự kiến.

6. `metrics_dropped` tăng trong Telegraf cần kiểm tra gì?  
   **Đáp án:** Filter/processor, output queue/backpressure, output errors và phản hồi từ endpoint đích.

7. Vì sao không nên replay dữ liệu ngay khi ingest hồi phục?  
   **Đáp án:** Cần xác minh buffer, time range, duplicate semantics và khả năng chịu tải để tránh ghi trùng hoặc tạo overload.

8. Điều kiện nào cho phép đóng incident?  
   **Đáp án:** Health ổn định, ingest/query/alert end-to-end đạt SLA, backlog/freshness bình thường, data integrity được xác nhận và owner chấp nhận.

## 21. Tài liệu tham khảo chính thức

1. [Monitor InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/administration/monitor/).
2. [InfluxDB v1 system information API](https://docs.influxdata.com/influxdb/v1/api/system-information/).
3. [InfluxDB v1 internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/).
4. [InfluxQL SHOW STATS and SHOW DIAGNOSTICS](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
5. [InfluxDB OSS v2 FAQ — service health](https://docs.influxdata.com/influxdb/v2/reference/faq/).
6. [InfluxDB OSS v2 health API](https://docs.influxdata.com/influxdb/v2/api/health/).
7. [InfluxDB OSS v2 metrics API](https://docs.influxdata.com/influxdb/v2/api/metrics/).
8. [InfluxDB OSS v2 configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
9. [InfluxDB 3 Core server information API](https://docs.influxdata.com/influxdb3/core/api/server-information/).
10. [InfluxDB 3 Cloud server information API](https://docs.influxdata.com/influxdb3/cloud/api/server-information/).
11. [InfluxDB 3 Core system metrics plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/system-metrics/).
12. [InfluxDB 3 Core usage telemetry](https://docs.influxdata.com/influxdb3/core/reference/telemetry/).
13. [Monitor Telegraf](https://docs.influxdata.com/telegraf/v1/administer/monitor/).
14. [Telegraf internal input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/).
15. [InfluxDB 3 Core API endpoints](https://docs.influxdata.com/influxdb3/core/api/all-endpoints/).

**Nguyên tắc kết thúc:** Một incident được xử lý tốt khi dịch vụ đã hồi phục, dữ liệu được kiểm chứng, bằng chứng đủ để giải thích điều gì xảy ra và các hành động phòng ngừa có người chịu trách nhiệm. Không dùng một health check, một lần restart hoặc một dashboard xanh làm bằng chứng duy nhất để đóng sự cố.

