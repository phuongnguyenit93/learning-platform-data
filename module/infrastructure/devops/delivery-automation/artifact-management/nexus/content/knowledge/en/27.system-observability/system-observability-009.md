# Xây dựng cảnh báo và hướng dẫn điều tra theo ảnh hưởng đến pipeline

> **Chương:** Quan sát hệ thống  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Thiết kế observability và cảnh báo cho Sonatype Nexus Repository theo mức ảnh hưởng đến build/release pipeline; kết hợp health/status API, Prometheus metrics, request/outbound/audit/task logs, tín hiệu hệ điều hành, SLI/SLO, alert routing, runbook và điều tra sự cố.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định các pipeline quan trọng và mức độ phụ thuộc của chúng vào Nexus.
2. Phân biệt health check, metrics, logs và audit events.
3. Dùng status API và Prometheus endpoint đúng theo phiên bản Nexus.
4. Theo dõi request latency, error rate, throughput, task, proxy, database, JVM, disk và blob store.
5. Chuyển tín hiệu kỹ thuật thành SLI/SLO phản ánh khả năng resolve, publish và release.
6. Xây dựng alert có severity, ngưỡng, thời gian duy trì và owner phù hợp.
7. Phân biệt lỗi Nexus với lỗi runner, DNS/TLS, credential, upstream và CI configuration.
8. Điều tra theo timestamp, repository, principal, endpoint và pipeline run.
9. Viết runbook có bước triage, xác định blast radius, containment, recovery và escalation.
10. Đánh giá alert bằng fault-injection/lab và giảm false positive, alert fatigue.

**Nguyên tắc:** cảnh báo cần trả lời được pipeline nào đang bị ảnh hưởng, hành động nào thất bại, phạm vi nào bị tác động và người trực cần làm gì tiếp theo. CPU cao hoặc một lần HTTP 500 là tín hiệu để điều tra; chúng chưa tự chứng minh release pipeline đã ngừng hoạt động.

## 2. Bắt đầu từ pipeline và dịch vụ quan trọng

Không nên bắt đầu bằng việc bật mọi metric rồi tạo alert cho từng chỉ số. Hãy lập bản đồ workload dùng Nexus và xác định mục tiêu vận hành.

### 2.1. Phân loại pipeline

| Workload | Hành động với Nexus | Mức ảnh hưởng khi lỗi |
|---|---|---|
| Pull dependency trong CI | Resolve Maven/npm/PyPI/NuGet từ group/proxy | Build mới có thể fail hoặc chậm |
| Pull base image | Docker/OCI manifest và layer download | Build image/deploy bị chặn |
| Publish snapshot/candidate | Upload vào hosted candidate | CI có thể tiếp tục test nhưng không tạo candidate |
| Publish release | Upload vào release hosted | Release bị chặn; có thể ảnh hưởng deadline |
| Deploy production | Resolve package/image/chart đã duyệt | Deployment/rollback bị ảnh hưởng |
| Developer workstation | Download dependency/package | Năng suất phát triển giảm |
| Repository administration | REST API cấu hình, cleanup, security | Thay đổi vận hành hoặc policy có thể thất bại |

Tạo service catalog tối thiểu:
- Repository/group endpoint nào được pipeline sử dụng.
- Owner ứng dụng và team platform trực.
- Loại workload: read, write, proxy fetch, promotion.
- Mức độ quan trọng và giờ release.
- Recovery target và fallback được phép.
- Alert channel và escalation path.

### 2.2. Xác định blast radius

Khi một group hoặc hosted repository lỗi, xác định:
1. Chỉ một format bị lỗi hay mọi format?
2. Chỉ một repository/namespace hay toàn instance?
3. Chỉ remote proxy không lấy được artifact mới hay cả cached artifact cũng không tải được?
4. Read có hoạt động nhưng write/publish bị frozen hoặc hết dung lượng không?
5. Một node gặp lỗi hay tất cả node?
6. Pipeline nào đang chạy hoặc chờ release?
7. Có ảnh hưởng rollback/production deployment không?

Alert nên gắn labels có ích như environment, nexus_instance, repository, format, operation, severity và owner. Tránh labels có cardinality cao như request URL đầy đủ, asset path hoặc user ID nếu metric backend không được thiết kế cho chúng; chi tiết đó phù hợp logs/traces.

## 3. Quan sát health, metrics, logs và audit

Bốn loại dữ liệu trả lời các câu hỏi khác nhau:

| Loại dữ liệu | Câu hỏi | Ví dụ |
|---|---|---|
| Health/status | Service có sẵn sàng phục vụ read/write không? | status, writable, status/check |
| Metrics | Mức sử dụng, latency, error hoặc resource đang biến đổi ra sao? | Prometheus scrape, JVM, request metrics |
| Logs | Request hoặc hoạt động cụ thể nào đã gây lỗi? | request.log, nexus.log, outbound-request.log, task logs |
| Audit | Ai đã thay đổi security/repository/policy và khi nào? | audit.log, configuration events |

Không dùng một tín hiệu thay thế cho tất cả. Readiness 503 cho biết trạng thái, nhưng không cho biết component nào làm một Maven job fail. Metric error rate chỉ ra xu hướng, nhưng cần request log/pipeline run để tìm nguyên nhân. Audit log giúp xác định thay đổi gần thời điểm incident.

## 4. Status API và health checks

Nexus Repository 3 có các status endpoint với ý nghĩa khác nhau. Theo tài liệu Sonatype:

| Endpoint | Ý nghĩa | Authentication và response |
|---|---|---|
| /service/rest/v1/status | Sẵn sàng cho read operation? | Không cần auth; 200 thành công, 503 thất bại |
| /service/rest/v1/status/writable | Sẵn sàng cho write operation? Ví dụ instance không bị frozen | Không cần auth; 200 thành công, 503 thất bại |
| /service/rest/v1/status/check | Chạy các system status checks | Cần admin hoặc nx-metrics-all; có thể trả 200 dù một hay nhiều check thất bại |

Endpoint status/check cần parse nội dung response và từng check result. Chỉ kiểm tra HTTP 200 có thể bỏ sót trạng thái lỗi nội bộ. /service/metrics/healthcheck là API cũ đã deprecated từ 3.29.0; tài liệu Sonatype chỉ ra /service/rest/v1/status/check là lựa chọn thay thế. [Sonatype — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository)

### 4.1. Phân biệt readiness và liveness

- **Liveness:** process/HTTP connector còn phản hồi hay không?
- **Read readiness:** instance có thể phục vụ thao tác đọc?
- **Write readiness:** instance có thể nhận thao tác ghi?
- **System checks:** các thành phần nội bộ được health check báo cáo ra sao?

Nếu CI chỉ tải artifact, read readiness quan trọng. Nếu release job upload, write readiness cũng quan trọng. Một instance có thể trả UI nhưng write bị khóa; vì vậy health check đơn giản không chứng minh publish đang hoạt động.

### 4.2. Ví dụ kiểm tra status

```bash
NEXUS_URL="https://nexus.example.com"

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/status"

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/status/writable"
```

Hai endpoint status này không cần authentication theo tài liệu Sonatype. Không đưa cùng kết luận cho status/check; endpoint đó cần identity có quyền metrics. Trong môi trường có reverse proxy/load balancer, kiểm tra qua public endpoint và trực tiếp từng backend khi điều tra để phân biệt lỗi edge với lỗi node.

### 4.3. Không đánh đồng health endpoint với user journey

Một health endpoint trả 200 vẫn có thể có các vấn đề:
- Repository path cụ thể trả 401/403 vì credential/privilege.
- Proxy upstream lỗi nhưng cached content vẫn phục vụ.
- Upload bị chặn do write policy hoặc thiếu dung lượng.
- Docker registry path sai hoặc manifest không có.
- TLS certificate lỗi trên một hostname riêng.
- Một repository hoặc format bị hỏng trong khi instance vẫn sống.

Do đó cần synthetic check có kiểm soát cho từng luồng quan trọng, ví dụ tải một artifact canary đã biết hoặc publish vào repository test bằng account monitor giới hạn quyền. Synthetic write phải có cleanup và không dùng release credential.

## 5. Prometheus metrics

Nexus Repository có thể xuất metrics định dạng Prometheus. Prometheus scrape endpoint và gửi dữ liệu sang Grafana hoặc hệ thống quan sát tương thích.

**Khác biệt phiên bản:**
- Trước Nexus 3.81: /service/metrics/prometheus.
- Nexus 3.81 trở lên: /service/rest/metrics/prometheus.
- Endpoint yêu cầu authentication với privilege nx-metrics-all (hoặc administrator theo tài liệu).

Phải xác minh phiên bản instance trước khi cấu hình scrape. [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html)

### 5.1. Prometheus scrape mẫu

Ví dụ cấu hình minh họa cho Nexus 3.81+:

```yaml
scrape_configs:
  - job_name: nexus-repository
    scheme: https
    metrics_path: /service/rest/metrics/prometheus
    scrape_interval: 30s
    scrape_timeout: 10s
    basic_auth:
      username: prometheus-scraper
      password_file: /etc/prometheus/secrets/nexus-password
    static_configs:
      - targets:
          - nexus.example.com
        labels:
          environment: production
          service: artifact-repository
```

Cần bảo đảm:
- Scrape dùng HTTPS và certificate được xác minh.
- Account scrape chỉ có quyền metrics cần thiết.
- Credential nằm trong secret file/secret manager, không commit trong YAML.
- Không cấp account scrape quyền publish, delete hoặc repository administration.
- Prometheus target health được theo dõi; scrape thất bại là alert riêng.
- Với HA, xác định cách scrape mỗi node/cluster endpoint phù hợp kiến trúc.

Không sao chép ví dụ scheme HTTP hoặc admin credential vào production. Cấu hình cụ thể tùy topology TLS và Prometheus version.

### 5.2. Metrics nào nên theo dõi?

Tên metric chính xác và tập metrics thay đổi theo Nexus version, edition và runtime. Khám phá metric thực tế từ endpoint trước khi viết PromQL; không bịa metric name. Nhóm tín hiệu nên đánh giá:

| Nhóm | Điều cần theo dõi | Liên hệ pipeline |
|---|---|---|
| JVM/process | Heap usage, GC pause/time, thread count, process uptime | Request chậm, timeout, process restart |
| HTTP/request | Request rate, response status, latency nếu có metric | Download/upload bị chậm hoặc lỗi |
| Repository | Activity/error theo repository/format nếu có metric | Một format/group gặp lỗi riêng |
| Proxy/upstream | Outbound failure, remote latency, cache behavior nếu có metric/log | Dependency mới không resolve |
| Database | Connection, query/pool pressure nếu quan sát được | Search, publish hoặc UI chậm |
| Blob store/disk | Capacity, free bytes, I/O, growth rate | Upload fail, read/download bị ảnh hưởng |
| Task | Task duration/failure/backlog | Cleanup, rebuild index hoặc maintenance không hoàn tất |
| Scrape pipeline | Target up, scrape duration, sample availability | Dashboard có thể mất dữ liệu dù Nexus vẫn sống |

### 5.3. Đặt ngưỡng theo baseline

Không áp dụng một con số CPU/heap/latency cho mọi Nexus. Xác định:
- Baseline giờ thấp tải và giờ CI/release cao điểm.
- Số pipeline đồng thời và artifact size.
- P95/P99 latency theo từng operation/read/write nếu có dữ liệu.
- Tỷ lệ request lỗi và số pipeline job bị ảnh hưởng.
- Disk growth rate, Blob Store capacity và thời gian còn lại ước tính.
- Task runtime và lịch task cạnh tranh với giờ build.
- Alert window đủ dài để loại spike ngắn nhưng đủ nhanh để bảo vệ release.

Ngưỡng trong ví dụ chỉ là starting point cho lab, phải chỉnh bằng SLO và dữ liệu vận hành thực tế.

## 6. Logs quan trọng trong Nexus

Các log thường nằm dưới $data-dir/log/. Theo Sonatype:

| File | Nội dung hữu ích | Câu hỏi điều tra |
|---|---|---|
| nexus.log | Startup/shutdown, hoạt động, warning/error và debug | Nexus gặp exception hoặc dependency nội bộ nào? |
| request.log | Timestamp, client IP, user ID đã xác thực, user-agent, status, bytes sent, response time | Pipeline nào gọi endpoint nào và nhận lỗi gì? |
| outbound-request.log | Request từ Nexus tới remote: user, method, URL, status, bytes, response time | Proxy/upstream nào đang lỗi/chậm? |
| jvm.log | JVM stdout/stderr, thread dump khi được capture | Thread/GC/process có dấu hiệu bất thường? |
| log/audit/audit.log | Login, thay đổi privilege/config, thao tác nhạy cảm | Ai thay đổi repository/security/policy? |
| tasks/*.log | Output chi tiết của từng task | Cleanup/reindex/maintenance task fail ở bước nào? |

Sonatype mô tả request và outbound logs được rotate daily; outbound-request log giữ 90 ngày mặc định; task logs mặc định rotate/nén và giữ lịch sử 90 ngày. Cần xác minh retention thực tế và đưa log sang hệ thống tập trung nếu cần thời gian lưu dài hơn. [Sonatype — Logging](https://help.sonatype.com/en/logging.html)

### 6.1. Correlate pipeline với request log

Một incident thường không có cùng một request ID xuyên suốt SCM, runner, reverse proxy và Nexus. Tạo correlation key trong CI:
- Pipeline/job run ID.
- Commit SHA hoặc release version.
- Repository URL/format.
- Artifact coordinates/path/digest.
- Job start/end timestamp, timezone.
- Runner identity và source IP.
- Nexus principal/service account (không ghi token).

Ghi các giá trị này vào job summary. Khi điều tra, dùng timestamp và endpoint để lọc request.log/outbound-request.log; so với runner log và nexus.log trong cùng khoảng thời gian.

### 6.2. Audit log dùng khi nào?

Audit log giúp điều tra:
- Role/privilege thay đổi.
- Repository hoặc cleanup policy được tạo/sửa/xóa.
- User/realm/certificate thay đổi.
- Component/asset được thêm/xóa.
- Task được tạo, schedule, start, finish hoặc fail nếu audit event được ghi.

Sonatype mô tả audit log tại $data-dir/log/audit/audit.log, log dạng JSON từng event và mặc định rotate daily, lưu tối đa 90 ngày. Không dùng audit log thay request log: audit mô tả thay đổi/hành động được audit; request log ghi HTTP request và response. [Sonatype — Auditing](https://help.sonatype.com/en/auditing.html)

### 6.3. Log Viewer và HA

Trong triển khai thông thường, administrator có thể dùng Settings → Logs/Log Viewer để xem log. Sonatype nêu Log Viewer cần privilege nx-all; trong HA deployment, Log Viewer không có trong UI và log được lưu riêng ở từng node. Khi điều tra HA, phải tập hợp log từ node có request hoặc node tạo lỗi; không giả định xem một node sẽ thấy mọi event. [Sonatype — Logging](https://help.sonatype.com/en/logging.html)

Không bật DEBUG/TRACE toàn cục kéo dài. Verbose logging có thể làm log tăng nhanh và ảnh hưởng performance; tăng level có mục tiêu trong thời gian điều tra, ghi lại thay đổi và trả logger về mức bình thường sau đó. Lưu ý audit event được ghi ở INFO; nếu ROOT logger đặt WARN/ERROR, audit event có thể không được ghi như mong đợi.

## 7. Thiết kế SLI/SLO theo pipeline

Định nghĩa SLI từ hành động mà người dùng/pipeline cần hoàn thành, không chỉ từ máy chủ.

### 7.1. SLI đề xuất

| SLI | Công thức/đo lường | Phạm vi |
|---|---|---|
| Read availability | Successful canary downloads / total canary download attempts | Repository group quan trọng |
| Write availability | Successful canary uploads / total canary upload attempts | Candidate/test hosted |
| Resolve latency | Thời gian từ client request đến tải artifact thành công | Maven/npm/Docker/Helm |
| Publish latency | Thời gian upload và verify/readback thành công | Release pipeline |
| Proxy fetch success | Tỷ lệ fetch upstream thành công khi cần content chưa cache | Mỗi proxy/remote |
| Pipeline dependency success | Job resolve dependency thành công / tổng job có bước resolve | Theo team/project |
| Release publish success | Release publish/promote thành công / tổng release attempts hợp lệ | Production |
| Repository capacity headroom | Free capacity hoặc estimated days to full | Blob Store/disk |

Không tính vào SLI outage do client sai credential, sai path hoặc source build lỗi nếu mục tiêu SLI là availability của Nexus. Nhưng cần metric riêng để theo dõi 401/403 và pipeline configuration issues; nhóm này vẫn gây gián đoạn delivery dù không phải service outage.

### 7.2. Ví dụ SLO

Ví dụ giả định để nhóm thảo luận:
- Read canary availability: 99.9% theo tháng cho group dùng bởi production build.
- Write canary availability: 99.5% theo tháng cho candidate/release workflow.
- Resolve P95: dưới 2 giây cho artifact canary nhỏ trong điều kiện baseline đã đo.
- Không có disk/blob store nào vượt ngưỡng critical đã thống nhất.
- Release critical không bị mất do retention/cleanup policy.

Các con số phải được đo và phê duyệt theo nhu cầu tổ chức. Không áp dụng cùng SLO cho public upstream proxy, internal release hosted và sandbox repository.

### 7.3. Error budget và alert

Khi SLO còn nhiều error budget, xử lý theo backlog thông thường. Khi budget burn nhanh hoặc release pipeline bị chặn diện rộng, alert page on-call và ưu tiên khôi phục. Với outage ngắn hoặc một job đơn lẻ, tạo ticket/notification thay vì page toàn đội.

Một alert hữu ích cần severity và owner; điều kiện/threshold; window và thời gian duy trì; repository/format/environment bị ảnh hưởng; runbook link; dashboard/query liên quan; hành động an toàn đầu tiên.

## 8. Ma trận alert theo ảnh hưởng pipeline

| Alert | Điều kiện minh họa | Severity | Ảnh hưởng |
|---|---|---|---|
| Nexus read unavailable | Readiness 503 liên tục hoặc canary read fail trên nhiều repo | Critical | CI/CD không resolve dependency |
| Nexus write unavailable | Writable status fail hoặc canary upload fail | Critical khi release window | Candidate/release publish bị chặn |
| Elevated 5xx | Tỷ lệ 5xx tăng so baseline trong 5–10 phút và có pipeline failure | High | Nhiều job fail/timeout |
| Dependency latency | P95 resolve tăng vượt SLO trong 10 phút | High/Warning | Build kéo dài, queue tăng |
| Proxy upstream failure | Outbound 5xx/timeout tăng và cache miss dẫn tới resolve fail | High theo remote quan trọng | Dependency mới không tải |
| Disk/blob capacity | Headroom thấp hoặc dự báo đầy trước lần kiểm tra tiếp | Critical/High | Upload fail hoặc service bất ổn |
| Database/connection pressure | Pool gần cạn hoặc DB latency vượt baseline | High | Search/publish/request chậm |
| JVM pressure | Heap/GC liên tục cao cùng latency/error tăng | High | Timeout, 5xx hoặc restart |
| Task failure | Cleanup/rebuild/index task fail nhiều lần | Warning/High theo task | Capacity/index/maintenance không đúng |
| Scrape target down | Prometheus không scrape được trong vài chu kỳ | Warning/High nếu mất observability | Mất tín hiệu, chưa chắc Nexus down |
| Audit/security change | Admin role, realm, repository hoặc certificate thay đổi ngoài change window | High/Security | Trust boundary có thể bị thay đổi |

Threshold như 5–10 phút là điểm bắt đầu để hiệu chỉnh, không phải ngưỡng chuẩn do Sonatype quy định. Với release window hoặc disk forecast có thể cần alert nhanh hơn; với maintenance task ít quan trọng có thể ticket sau nhiều lần fail.

### 8.1. Severity gắn với impact

- **Critical/Page:** nhiều pipeline quan trọng không resolve/publish; production deployment/rollback bị chặn; Nexus không read/write ready; capacity sắp hết.
- **High/Page hoặc urgent ticket:** một format/repository quan trọng lỗi, proxy upstream thiết yếu không fetch được artifact mới, p95 vượt SLO kéo dài.
- **Warning/Ticket:** task maintenance thất bại nhưng chưa gây tác động trực tiếp; capacity còn headroom; latency lệch baseline nhẹ.
- **Info:** deployment/restart có kế hoạch, task hoàn tất, thay đổi đã duyệt.

Không page chỉ vì CPU tăng khi tất cả pipeline vẫn khỏe. Kết hợp symptom user-facing và cause metric để tránh alert chỉ dựa vào resource.

## 9. Quy tắc alert ví dụ cho Prometheus

Đây là PromQL minh họa sử dụng metric giả định nexus_canary_request_success do blackbox/synthetic exporter nội bộ tạo; metric này không phải metric mặc định của Nexus. Tạo canary exporter/job của tổ chức và thay tên metric/labels theo triển khai.

```yaml
groups:
  - name: nexus-pipeline-alerts
    rules:
      - alert: NexusReadCanaryFailing
        expr: |
          min_over_time(
            nexus_canary_request_success{
              operation="read",
              environment="production"
            }[5m]
          ) == 0
        for: 2m
        labels:
          severity: critical
          owner: platform
        annotations:
          summary: "Nexus read path is failing"
          description: "Check affected repository, runner path, status API and request logs."

      - alert: NexusWriteCanaryFailing
        expr: |
          min_over_time(
            nexus_canary_request_success{
              operation="write",
              environment="production"
            }[5m]
          ) == 0
        for: 2m
        labels:
          severity: high
          owner: platform
        annotations:
          summary: "Nexus write path is failing"
          description: "Check writable status, hosted repository permissions and capacity."
```

Với Nexus-exported metrics, mở endpoint của đúng instance để xem tên metric có sẵn. Không copy query dựa trên metric name chưa xác minh. Một số metric có thể được export dưới dạng JVM/system data; pipeline-level synthetic result thường cần exporter/CI event metrics riêng.

### 9.1. Không tạo alert từ metric không có

Trước khi viết rule:
1. Scrape metrics endpoint.
2. Xem danh sách series thực tế.
3. Xác định type: counter, gauge, histogram/summary.
4. Kiểm tra label và cardinality.
5. Viết query thử trên dashboard.
6. So kết quả với logs và pipeline data.
7. Test alert bằng tình huống lab.
8. Lưu rule version control và review.

Đối với counter, dùng rate()/increase() phù hợp reset; không so counter tích lũy trực tiếp với threshold tức thời. Với histogram, dùng bucket và quantile đúng theo exposition. Nếu Nexus không xuất metric mong muốn, bổ sung synthetic monitor hoặc log-based metric, không giả vờ metric đó tồn tại.

## 10. Điều tra theo triệu chứng pipeline

### 10.1. CI không resolve dependency

**Triệu chứng:** Maven/npm/Docker/Helm job timeout, 5xx hoặc không tải được artifact.

Trình tự:
1. Xác định một job hay nhiều project cùng lỗi.
2. Lấy repository URL, format, coordinates/tag/digest, thời điểm và runner IP.
3. Kiểm tra public/group endpoint từ đúng runner.
4. Gọi read status API và canary read.
5. Kiểm tra request.log theo thời gian, client, user-agent, path và response code.
6. Nếu request tới proxy, kiểm tra outbound-request.log để xem remote URL, response, latency và bytes.
7. Kiểm tra proxy repository remote URL, trạng thái auto-block và cache.
8. Xác định lỗi DNS/TLS/proxy/auth hay Nexus server.
9. Khi remote upstream lỗi nhưng cached artifact còn dùng được, thông báo giới hạn: version chưa cache có thể thất bại, artifact cache hit vẫn có thể hoạt động.
10. Ghi repository/namespace/consumer bị ảnh hưởng và cập nhật incident channel.

Không flush toàn bộ cache hoặc đổi remote URL trong lúc chưa có evidence. Thay đổi đó có thể làm blast radius lớn hơn hoặc xóa dấu vết điều tra.

### 10.2. CI publish bị 401/403/409

**Triệu chứng:** download hoạt động nhưng deploy fail.

Kiểm tra:
- 401: credential thiếu/sai/hết hạn, realm hoặc client auth config.
- 403: principal hợp lệ nhưng thiếu add/edit privilege, content selector hoặc policy chặn.
- 409: redeploy/version conflict hoặc trạng thái component không cho phép.
- Repository URL có đúng hosted release/candidate không?
- Pipeline có đang dùng reader token thay publisher token không?
- Credential đã rotate nhưng runner vẫn dùng secret cũ?
- Version/redeploy policy có cấm overwrite?
- TLS có thành công hay lỗi nằm trước HTTP authorization?

Dùng audit.log để tìm role/permission change hoặc publisher event; dùng request.log để xem status/path/principal. Không giải quyết mọi 403 bằng cách cấp admin.

### 10.3. Upload rất chậm hoặc timeout

Tách upload path:
- Runner → reverse proxy/load balancer.
- Reverse proxy → Nexus HTTP connector.
- Nexus → blob store.
- Nexus → database metadata.

Kiểm tra:
1. Request latency/bytes sent trong request log.
2. 413/502/504 ở reverse proxy.
3. Nexus log có write/timeout exception không?
4. Disk free, I/O latency và blob store health.
5. Database pool/latency và task đang chạy.
6. Artifact lớn hay mọi upload đều chậm?
7. Một node hay mọi node?
8. Có GC pause/thread saturation cùng thời điểm không?

Không tăng timeout vô hạn trước khi xác định tầng chậm. Timeout lớn hơn có thể giữ connection lâu và làm backlog nặng thêm.

### 10.4. Proxy không tải dependency mới

Kiểm tra:
- Remote URL/DNS/TLS/credential.
- outbound-request.log để phân biệt response 401/403/404/429/5xx.
- HTTP proxy và TLS inspection CA.
- Proxy auto-block state.
- Negative cache/metadata cache theo format.
- Upstream có package/version không?
- Component đã cache nhưng metadata/manifest không cập nhật?
- Network egress từ chính Nexus host.

Cached artifact và cold cache là hai tình huống khác nhau. Một pipeline chỉ dùng dependency cũ có thể xanh trong lúc dependency mới không thể fetch; synthetic test nên có cold-cache canary hoặc một artifact remote được chọn an toàn.

### 10.5. Pipeline lỗi sau cleanup/retention

Kiểm tra:
- Cleanup policy nào gắn với repository?
- Task nào chạy, start/finish/fail lúc nào?
- Preview criteria và thời điểm preview.
- Artifact bị xóa là component hay một asset?
- Release/rollback inventory có đang tham chiếu version?
- Có Trash entitlement/restore window cho loại delete đó không?
- Cleanup-driven delete có nằm trong Trash không? Không giả định có.
- Có replica/consumer cache còn giữ bytes không?

Dùng tasks/*.log, audit.log, nexus.log và release manifest. Nếu artifact bị xóa nhầm, ưu tiên restore/republish từ nguồn chuẩn theo policy; không thao tác trực tiếp database/blob store.

### 10.6. Dashboard mất metrics

Phân biệt:
- Nexus target down.
- Scrape account bị revoke/401.
- Metrics path sai do version < hoặc >= 3.81.
- TLS CA/hostname lỗi từ Prometheus.
- Network policy/firewall chặn scraper.
- Prometheus scrape timeout.
- Metric series đổi tên sau upgrade.

Kiểm tra Prometheus target status trước khi kết luận Nexus outage. /status và canary request vẫn có thể hoạt động trong khi scrape bị lỗi.

## 11. Runbook: từ alert tới recovery

Một runbook phải giúp người trực bắt đầu trong vài phút mà không cần nhớ tất cả kiến trúc.

### 11.1. Header của runbook

- Service: Nexus Repository.
- Environment/instance/node.
- Service owner và on-call contact.
- Critical repositories/formats.
- CI projects/workflows phụ thuộc.
- Dashboard, alert và log search link.
- Health/metrics endpoint theo version.
- Change/incident channel.
- Backup/restore/recovery runbook.
- Escalation: network, database, storage, SCM/CI, security.

### 11.2. Triage 10 phút đầu

1. Xác nhận alert là real hay monitor path lỗi.
2. Kiểm tra /status và /status/writable.
3. Xác định read hay write đang lỗi.
4. Chạy canary read/write an toàn.
5. Xác định project/repository/format và số pipeline fail.
6. Kiểm tra 5xx/latency trong request log/dashboard.
7. Kiểm tra outbound errors nếu proxy-related.
8. Kiểm tra disk/blob/database/JVM và task failure.
9. Kiểm tra change/audit gần thời điểm bắt đầu.
10. Ghi blast radius, mitigation và escalation cần thiết.

Không chạy canary write lên release repository production. Dùng dedicated test hosted repository, object/version duy nhất và cleanup policy thích hợp.

### 11.3. Decision tree

```mermaid
flowchart TD
  A["Alert: pipeline delivery degraded"] --> B{"Nexus read status OK?"}
  B -->|No| C["Check process, network, DB, storage, node"]
  B -->|Yes| D{"Nexus writable status OK?"}
  D -->|No| E["Check frozen state, disk, DB and write path"]
  D -->|Yes| F{"Canary pipeline operation OK?"}
  F -->|No| G{"Only proxy/cold cache?"}
  G -->|Yes| H["Check remote URL, TLS, credentials, outbound logs"]
  G -->|No| I["Check repository permissions, request logs, blob and DB"]
  F -->|Yes| J["Check runner, DNS, TLS, credentials and CI config"]
  C --> K["Contain, recover, verify"]
  E --> K
  H --> K
  I --> K
  J --> K
  K --> L["Replay safe canary and confirm pipeline recovery"]
```

### 11.4. Recovery verification

Không đóng incident chỉ vì alert chuyển xanh:
- Chạy read canary từ runner/region đại diện.
- Chạy write canary trong test hosted nếu write path liên quan.
- Chạy một pipeline thực tế hoặc replay job an toàn.
- Đọc artifact vừa publish lại, so digest/checksum.
- Kiểm tra proxy cold-cache và warm-cache nếu upstream bị lỗi.
- Xác nhận backlog/retry không tạo publish trùng.
- Theo dõi error rate/latency trong thời gian hậu phục hồi.
- Ghi nguyên nhân, thay đổi, evidence và follow-up action.

## 12. Các dashboard nên có

### 12.1. Dashboard điều hành

- Readiness/status của từng instance/node.
- Prometheus target up.
- Request rate, response codes và latency.
- Synthetic read/write canary theo group/repository quan trọng.
- P50/P95/P99 theo operation nếu log/metrics cho phép.
- Pipeline failure count và queue/wait time.
- Top repository/format theo volume và error.
- Blob Store/disk capacity và growth forecast.

### 12.2. Dashboard điều tra

- Outbound remote response code/latency.
- 401/403/409/429/5xx theo endpoint.
- Task success/failure/duration.
- Database connections/latency.
- JVM heap, GC pause, threads.
- Audit changes theo thời gian.
- Node-level differences trong HA.
- Release/publish events theo principal/repository.
- Retention/cleanup task timeline.

Dashboard vận hành nên dùng panel có owner, legend dễ hiểu, unit rõ (ms, bytes, percent, req/s) và khoảng thời gian mặc định phù hợp. Tránh nhồi mọi metric vào một dashboard duy nhất.

## 13. HA, node và log aggregation

Trong HA hoặc môi trường nhiều node:
- Scrape từng node nếu metric là node-local; thêm cluster/service view nếu có endpoint chung.
- Giữ label node/instance để phát hiện một node lệch.
- Thu log từ tất cả node và giữ timestamp/timezone đồng nhất.
- Correlate nodeId trong audit event.
- Kiểm tra load balancer health và backend pool.
- Kiểm tra traffic distribution.
- Không giả định Log Viewer UI tập hợp log của tất cả node; tài liệu Sonatype nói HA log nằm riêng từng node và Log Viewer không khả dụng trong UI.
- Kiểm tra database và blob store chung vì một backend có thể ảnh hưởng nhiều node.

Nếu chỉ monitor load balancer, lỗi riêng một node có thể bị che bởi node còn khỏe. Nếu chỉ monitor từng node, alert có thể quá nhiều dù service tổng thể đáp ứng SLO; dùng cả node-level và user-path synthetic.

## 14. Vận hành alert không gây alert fatigue

### 14.1. Grouping và deduplication

Group alert theo instance + environment + repository/format. Nếu một outage làm hàng trăm pipeline fail cùng lúc, phát một incident parent có danh sách affected jobs thay vì page một lần cho mỗi request.

Deduplicate theo nguyên nhân chung:
- Reverse proxy outage.
- Nexus instance not ready.
- Shared database failure.
- Blob store/disk full.
- Upstream registry down.

### 14.2. Maintenance và suppression

- Silence alert trong maintenance window có phê duyệt và thời hạn.
- Không silence security/audit alert quan trọng chỉ vì đang deploy.
- Suppress downstream symptom khi root-cause alert đang active nhưng vẫn giữ dashboard.
- Tự động kết thúc silence khi hết window.
- Ghi change ID vào annotation.

### 14.3. Review alert

Hàng tháng hoặc sau incident:
- Alert nào không dẫn đến hành động?
- False positive nào lặp lại?
- Alert nào phát hiện quá muộn?
- Có pipeline failure không được alert?
- SLO/error budget có phù hợp không?
- Runbook có bước lỗi thời sau upgrade?
- Threshold/canary có cần thay?
- Owner/on-call contact có đúng?

## 15. Lab: tạo alert gắn với pipeline canary

**Bối cảnh:** một Nexus lab cung cấp Maven group, Docker group, Maven release hosted và Raw test hosted. Prometheus scrape metrics; synthetic job kiểm tra read/write.

### Phần A — chuẩn bị

1. Ghi Nexus version/edition và topology.
2. Kiểm tra status/readiness endpoint.
3. Xác định Prometheus metrics path đúng version.
4. Tạo account scrape chỉ có nx-metrics-all.
5. Cấu hình Prometheus HTTPS scrape và xác minh target UP.
6. Thu thập baseline trong giờ idle và giờ CI.
7. Xác định log path và retention đang cấu hình.

### Phần B — read/write canary

1. Chọn một artifact nhỏ và ổn định cho read canary.
2. Viết synthetic job kiểm tra tải bằng read-only identity.
3. Tạo dedicated test hosted repository cho write canary.
4. Publish một object có ID duy nhất theo thời gian/run ID.
5. Readback và so SHA-256.
6. Cleanup object bằng role test giới hạn; không dùng release hosted.

### Phần C — alert

1. Tạo alert read canary fail kéo dài.
2. Tạo alert write canary fail.
3. Tạo alert cho Prometheus scrape target down.
4. Thêm dashboard status, latency, 5xx, task, disk và pipeline failures.
5. Viết runbook với owner và escalation.
6. Gửi test alert vào kênh lab và xác nhận deduplication.

### Phần D — fault injection có kiểm soát

Trong lab:
1. Chặn network từ synthetic runner tới Nexus để test read alert.
2. Dùng credential test sai để xác minh monitor phân loại 401/403.
3. Tắt outbound access tới mock upstream để quan sát proxy/cold-cache symptom.
4. Giới hạn disk ở môi trường lab nếu có sandbox an toàn; không tác động host production.
5. Tạo task lab fail có kiểm soát để kiểm tra task log alert.
6. Khôi phục từng phụ thuộc và xác nhận canary/pipeline xanh trở lại.

### Bảng kết quả lab

```text
Nexus version / edition: _________________________________
Topology / nodes: ________________________________________
Read status endpoint result: _____________________________
Write status endpoint result: ____________________________
Prometheus endpoint: _____________________________________
Scrape identity privilege: ________________________________
Scrape target status: ____________________________________
Read canary repository / artifact: _______________________
Write canary hosted repository: __________________________
Baseline P95 resolve latency: ____________________________
Read alert condition / duration: __________________________
Write alert condition / duration: _________________________
Disk/blob capacity alert: _________________________________
Outbound proxy alert: _____________________________________
Log sources collected: ___________________________________
Pipeline run correlated: __________________________________
Fault injection result: __________________________________
Runbook owner / escalation: ______________________________
Recovery verification: ___________________________________
```

## 16. Câu hỏi tự kiểm tra

1. Vì sao alert nên bắt đầu từ pipeline impact?
2. Readiness khác liveness và write readiness ở điểm nào?
3. Vì sao /status/check có thể trả HTTP 200 nhưng có check thất bại?
4. Prometheus endpoint thay đổi ra sao từ Nexus 3.81?
5. Vì sao scrape account chỉ nên có quyền metrics?
6. request.log khác outbound-request.log thế nào?
7. Audit log hữu ích trong tình huống nào?
8. Vì sao không thể dùng CPU cao làm proxy duy nhất cho pipeline outage?
9. SLI read availability nên được đo bằng cách nào?
10. Vì sao read canary không thay write canary?
11. Khi Maven resolve fail, cần phân biệt cached và cold-cache thế nào?
12. 401, 403, 409 và 5xx gợi ý các hướng điều tra nào?
13. Vì sao không cấp admin để chữa mọi lỗi publish?
14. Trong HA, vì sao cần log/metric từng node?
15. Cleanup task fail có thể ảnh hưởng capacity ra sao?
16. Vì sao preview hoặc metric thiếu không nên được coi là không có vấn đề?
17. Một runbook tốt cần có thông tin nào trước incident?
18. Điều kiện nào phải đạt trước khi đóng incident?

## 17. Tài liệu tham khảo chính thức

1. [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html) — metrics endpoint, thay đổi path từ Nexus 3.81 và privilege nx-metrics-all.
2. [Sonatype Support — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository) — status, writable, checks, metrics và version availability.
3. [Sonatype — Logging](https://help.sonatype.com/en/logging.html) — nexus.log, request.log, outbound-request.log, audit/task logs, rotation và Log Viewer.
4. [Sonatype — Auditing](https://help.sonatype.com/en/auditing.html) — audit event, attributes, event types và retention.
5. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html) — task lifecycle và task logs.
6. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape jobs, authentication, labels và alerting.
7. [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — rule expressions, duration, labels và annotations.
8. [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) — golden signals và monitoring theo user impact.

> **Tiêu chí hoàn thành:** người học theo dõi được read/write readiness, Prometheus và log của Nexus theo đúng version; định nghĩa SLI/SLO gắn với resolve/publish pipeline; tạo alert có severity, owner, runbook và blast radius; correlate pipeline run với request/outbound/audit/task logs; điều tra từ symptom tới dependency root cause; xác nhận recovery bằng canary/readback/pipeline replay an toàn.
