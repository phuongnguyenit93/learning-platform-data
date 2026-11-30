# Theo dõi trạng thái dịch vụ và các endpoint kiểm tra sẵn sàng

> **Chương:** Quan sát hệ thống  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt process/port liveness, read readiness, write readiness và trạng thái health checks của Nexus.
2. Chọn đúng status endpoint theo phiên bản Nexus Repository đang chạy.
3. Viết probe kiểm tra endpoint có timeout, phân loại HTTP status và tránh tạo tải không cần thiết.
4. Phân biệt trạng thái nội bộ Nexus với sức khỏe máy chủ, filesystem, database, reverse proxy và upstream.
5. Kết hợp endpoint status, Prometheus metrics, logs và synthetic package requests.
6. Thiết kế monitoring/alert để phát hiện read-only/frozen mode, lỗi repository và suy giảm dịch vụ.
7. Bảo vệ endpoint metrics/status, tránh rò rỉ thông tin và tránh health check gây false positive/false negative.

## 1. Ba câu hỏi khác nhau khi kiểm tra sức khỏe

Một HTTP `200 OK` từ Nexus không trả lời tất cả câu hỏi về khả năng phục vụ artifact. Nên tách ít nhất ba lớp:

| Lớp kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Liveness | Tiến trình/HTTP connector còn phản hồi không? | Port mở, metrics ping |
| Read readiness | Nexus có thể phục vụ request đọc không? | `/service/rest/v1/status` |
| Write readiness | Nexus có thể phục vụ đọc và ghi, không ở trạng thái read-only/frozen không? | `/service/rest/v1/status/writable` |
| Internal health checks | Các kiểm tra trạng thái nội bộ được đăng ký có healthy không? | `/service/rest/v1/status/check` |
| End-to-end availability | Consumer thực sự resolve/download artifact qua endpoint công bố được không? | Synthetic Maven/npm/Docker download |

Không dùng một endpoint thay thế mọi probe. Instance có thể read-ready nhưng write chưa sẵn sàng; HTTP connector có thể sống trong khi repository không phục vụ được; nội bộ Nexus có thể healthy nhưng reverse proxy hoặc DNS của consumer đang lỗi.

~~~mermaid
flowchart TD
    A["Monitoring system"] --> B["Liveness / connector probe"]
    A --> C["Read readiness probe"]
    A --> D["Write readiness probe"]
    A --> E["Internal status checks"]
    A --> F["Synthetic consumer request"]
    A --> G["Host / storage / network monitoring"]
    B --> H["Service state model"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
~~~

## 2. Các status endpoint của Nexus Repository

Với Nexus Repository 3, các status endpoint phổ biến gồm:

| Endpoint | Ý nghĩa | Authentication | HTTP response |
| --- | --- | --- | --- |
| `GET /service/rest/v1/status` | Sẵn sàng phục vụ read request | Không yêu cầu theo tài liệu endpoint | `200` khi read-ready; `503` nếu không |
| `GET /service/rest/v1/status/writable` | Sẵn sàng phục vụ read và write, không ở trạng thái read-only | Không yêu cầu theo tài liệu endpoint | `200` khi writable; `503` nếu không |
| `GET /service/rest/v1/status/check` | Trả kết quả các system status checks đã đăng ký | Cần quyền phù hợp; thường admin hoặc privilege metrics/status được tài liệu chỉ định | Đọc body để đánh giá từng check; không chỉ dựa status code |

Ví dụ:

~~~bash
curl --fail --silent --show-error \
  --max-time 5 \
  https://nexus.example.com/service/rest/v1/status

curl --fail --silent --show-error \
  --max-time 5 \
  https://nexus.example.com/service/rest/v1/status/writable
~~~

Base URL có thể chứa context path/reverse proxy prefix theo triển khai. Sử dụng hostname mà consumer thực sự gọi khi kiểm tra end-to-end; health probe nội bộ có thể dùng endpoint trực tiếp theo kiến trúc được phê duyệt.

## 3. Đọc đúng ý nghĩa của status code

### 3.1. Read status

`/service/rest/v1/status` kiểm tra khả năng Nexus trả lời read request. `200` cho biết instance đang read-ready theo kiểm tra này; `503` cho biết không sẵn sàng.

Endpoint này phù hợp để xác định một instance có thể tiếp tục phục vụ read traffic hay không. Tuy nhiên, nó không chứng minh mọi repository, package format hoặc upstream proxy đều hoạt động.

### 3.2. Writable status

`/service/rest/v1/status/writable` kiểm tra khả năng phục vụ read và write, bao gồm trạng thái instance không bị freeze/read-only. Một instance có thể vẫn cho phép download nhưng từ chối publish.

Với hệ thống có release pipeline, cần cảnh báo riêng khi:
- Read status vẫn `200` nhưng writable status là `503`.
- Publisher job lỗi trong khi consumer download vẫn thành công.
- Instance được chủ động chuyển sang read-only để bảo trì.

Không gửi alert kiểu “Nexus down” cho mọi trường hợp read-only nếu vận hành đang chủ động maintenance. Dùng trạng thái maintenance và routing policy để phân loại.

### 3.3. Status check

`/service/rest/v1/status/check` trả danh sách kết quả health check nội bộ, thường gồm `healthy`, `message`, `error`, `details`, `duration` hoặc timestamp tùy check/version.

Endpoint này cần xác thực. Một phản hồi HTTP thành công có thể vẫn chứa một hoặc nhiều check `healthy: false`; monitoring phải parse nội dung JSON và đánh giá từng check theo policy. Không xem HTTP `200` là tất cả checks đều pass.

Ví dụ truy vấn có xác thực (credential lấy từ secret store, không hard-code):

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_METRICS_USER:$NEXUS_METRICS_PASSWORD" \
  --max-time 10 \
  https://nexus.example.com/service/rest/v1/status/check
~~~

Trên phiên bản/cấu hình hiện hành, quyền cần thiết có thể là admin hoặc privilege metrics/status được Sonatype chỉ định. Cấp quyền tối thiểu theo API reference của chính instance; không dùng tài khoản admin trong monitoring thường trực nếu có thể dùng metrics reader.

## 4. Status checks không thay thế health của hạ tầng

Status endpoint báo trạng thái mà Nexus có thể quan sát từ bên trong. Theo tài liệu Sonatype, các status checks không phải hardware checks và không xác minh toàn bộ tình trạng external database, filesystem/disk access hoặc mọi dependency ngoài ứng dụng. Các thành phần này cần monitoring riêng.

Vì vậy, cần theo dõi thêm:

| Thành phần | Chỉ số/kiểm tra cần có | Vì sao |
| --- | --- | --- |
| Host/VM/container | CPU, memory, process, restart, file descriptors | Phát hiện thiếu tài nguyên và crash loop |
| Filesystem/blob store | Free bytes/inodes, I/O latency, quota, object storage errors | Disk full hoặc storage chậm có thể làm upload/download lỗi |
| Database | Connection, latency, availability, pool saturation | Status nội bộ không thay thế giám sát database độc lập |
| Network/DNS | DNS resolution, TCP/TLS connect, packet loss | Consumer có thể không tới được Nexus |
| Reverse proxy/load balancer | 4xx/5xx, upstream latency, connection reset | Endpoint public có thể lỗi dù Nexus trực tiếp khỏe |
| Upstream repositories | Proxy connection/error, response time | Proxy repository có thể không tải được dependency mới |
| Backup/restore | Job result, age of last successful backup, restore test | Availability không đồng nghĩa khả năng phục hồi |

## 5. Kiểm tra connector và metrics endpoint

Nexus cung cấp metrics endpoint để giám sát sâu hơn. Với Nexus Repository 3.81.0 trở lên, các endpoint metrics dùng prefix `/service/rest/metrics/`; trước 3.81.0, prefix lịch sử là `/service/metrics/`.

| Mục đích | Nexus 3.81.0 trở lên | Trước 3.81.0 |
| --- | --- | --- |
| JSON metric data | `/service/rest/metrics/data` | `/service/metrics/data` |
| HTTP connector ping | `/service/rest/metrics/ping` | `/service/metrics/ping` |
| Thread dump | `/service/rest/metrics/threads` | `/service/metrics/threads` |
| Prometheus exposition | `/service/rest/metrics/prometheus` | `/service/metrics/prometheus` |

Metrics endpoints cần authentication và privilege metrics phù hợp, thường được Sonatype ghi là `nx-metrics-all` trên tài liệu Prometheus/API hoặc quyền metrics tương ứng theo phiên bản. Kiểm tra privilege trên instance; không expose endpoint metrics công khai.

**Thread dump** có thể chứa thông tin nhạy cảm về request, thread và application state. Chỉ lấy khi điều tra, hạn chế quyền, bảo vệ file và không scrape định kỳ.

## 6. Tích hợp Prometheus

Với Nexus 3.81.0 trở lên, Prometheus scrape path mới là `/service/rest/metrics/prometheus`; các bản trước dùng `/service/metrics/prometheus`.

Ví dụ cấu hình cơ bản:

~~~yaml
scrape_configs:
  - job_name: nexus
    scheme: https
    metrics_path: /service/rest/metrics/prometheus
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - nexus.example.com
    basic_auth:
      username: prometheus-reader
      password_file: /etc/prometheus/secrets/nexus-password
~~~

Đây là ví dụ cấu hình; kiểm tra cú pháp Prometheus version đang dùng và CA trust của Prometheus. Nếu Prometheus đặt sau network boundary khác, bảo đảm endpoint metrics chỉ cho monitoring network truy cập.

### 6.1. Alert theo triệu chứng

Thiết kế alert gắn với tác động consumer:

- Read status fail liên tục vượt ngưỡng → Nexus không phục vụ download.
- Writable status fail ngoài maintenance window → release/publish bị gián đoạn.
- Một internal status check unhealthy kéo dài → xem check name/message và runbook tương ứng.
- Metrics scrape fail nhưng read probe vẫn khỏe → kiểm tra auth/privilege/network/metrics endpoint.
- Storage free space thấp hoặc quota gần đầy → cảnh báo trước khi upload thất bại.
- Upstream proxy error tăng → dependency mới có thể không resolve được.
- Latency/error rate tăng theo repository format → điều tra route/format/storage.

Không alert chỉ vì một lần probe timeout. Dùng threshold, consecutive failures, duration và maintenance window để giảm false positive.

## 7. Liveness, readiness và Kubernetes probes

Khi Nexus chạy trong Kubernetes hoặc nền tảng container, không dùng cùng một probe cho mọi hành vi:

| Probe | Mục tiêu | Cân nhắc |
| --- | --- | --- |
| Startup probe | Cho phép Nexus đủ thời gian khởi động | Nexus có thể cần thời gian phục hồi index/database/storage |
| Liveness probe | Phát hiện process/HTTP connector không phản hồi | Không restart chỉ vì một check dependency tạm thời fail |
| Readiness probe | Ngừng gửi read traffic tới instance chưa read-ready | Có thể dùng read status endpoint |
| Write readiness | Phục vụ quyết định routing publisher | Không nhất thiết làm pod unready cho toàn bộ read traffic |

Ví dụ minh họa Kubernetes:

~~~yaml
startupProbe:
  httpGet:
    path: /service/rest/v1/status
    port: 8081
  periodSeconds: 10
  failureThreshold: 60

readinessProbe:
  httpGet:
    path: /service/rest/v1/status
    port: 8081
  periodSeconds: 10
  timeoutSeconds: 5
  failureThreshold: 3

livenessProbe:
  tcpSocket:
    port: 8081
  periodSeconds: 20
  timeoutSeconds: 5
  failureThreshold: 3
~~~

Đây chỉ là cấu hình minh họa; cần điều chỉnh port/context path, startup duration và deployment mode. TCP liveness chỉ chứng minh port chấp nhận kết nối, không chứng minh Nexus xử lý được request. Ngược lại, dùng status check nặng hoặc phụ thuộc database làm liveness có thể gây restart loop khi một dependency bị chậm.

### 7.1. Không đưa write check vào readiness chung một cách máy móc

Nếu instance đang read-only trong maintenance, read consumer vẫn có thể tải artifact. Nếu readiness chung dùng `/status/writable`, load balancer có thể loại instance khỏi cả read traffic dù read đang hoạt động.

Hãy chọn semantics theo workload:
- Read-serving pool: readiness dựa trên read status.
- Publisher routing: kiểm tra writable status riêng hoặc trạng thái maintenance.
- Liveness: kiểm tra process/connector còn đáp ứng, không phụ thuộc mọi backend.

## 8. Synthetic transaction: kiểm tra bằng package client thật

Status endpoint không kiểm tra từng repository. Một synthetic test nên dùng package thử nghiệm và read-only identity để xác minh đường đi của consumer.

Ví dụ Maven:

~~~bash
mvn -B -U dependency:get \
  -Dartifact=org.example:health-probe-lib:1.0.0 \
  -DremoteRepositories=nexus::default::https://nexus.example.com/repository/maven-public/
~~~

Ví dụ npm:

~~~bash
npm view @example/health-probe version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

Ví dụ Raw:

~~~bash
curl --fail --silent --show-error --max-time 10 \
  https://nexus.example.com/repository/health-probes/nexus-probe.txt
~~~

Chỉ dùng một package/artifact nhỏ do tổ chức sở hữu. Pin version/path và digest; synthetic request không nên publish, xóa hoặc thay đổi artifact.

## 9. Theo dõi repository và upstream riêng

Instance status xanh không bảo đảm mọi repository đều có thể phục vụ yêu cầu:

- Hosted có thể gặp lỗi permission, blob store hoặc thiếu asset.
- Proxy có thể fail upstream dù Nexus read endpoint bình thường.
- Group có thể thiếu member hoặc sai thứ tự member.
- Một format có thể có connector, token challenge hoặc metadata endpoint riêng.
- Client có thể gặp TLS/auth/path issue ở reverse proxy dù local status endpoint trả `200`.

Thiết kế monitor theo critical repositories:

| Repository role | Synthetic check |
| --- | --- |
| Maven group | Resolve một dependency đã pin |
| npm group | Đọc metadata và tarball nhỏ |
| Docker registry/group | `/v2/` challenge và pull image theo digest |
| NuGet group | Restore package thử nghiệm |
| PyPI group | Lấy metadata/download wheel thử nghiệm |
| Raw releases | Download file versioned và verify hash |

Với proxy, có thể thêm kiểm tra upstream bằng package/version được chọn. Không liên tục force-cache-miss để tạo traffic lớn; chọn probe interval vừa phải và quan sát request overhead.

## 10. Bảo vệ endpoint status và metrics

Một số status endpoint read/writable được thiết kế để phục vụ probe mà không cần authentication. Điều đó không đồng nghĩa mọi API trạng thái và metrics có thể expose rộng rãi.

Controls:
1. Chỉ mở status endpoint cần thiết cho load balancer/orchestrator và monitoring network.
2. Yêu cầu authentication cho status check/metrics endpoint theo tài liệu phiên bản.
3. Tạo metrics reader identity/role tối thiểu; không sử dụng `nx-admin` mặc định.
4. Chặn endpoint thread dump khỏi truy cập công khai và lấy theo quy trình incident.
5. Không log password, Basic Authorization header hoặc token.
6. Dùng HTTPS và kiểm tra certificate giữa monitoring system và Nexus.
7. Giới hạn scrape rate/concurrency và bảo vệ credential bằng secret store.

Status check message/details có thể tiết lộ thông tin cấu hình hoặc lỗi nội bộ. Hạn chế quyền đọc và bảo vệ monitoring dashboards/logs theo cùng mức nhạy cảm.

## 11. Phân biệt Nexus status với Repository Health Check

Không nhầm **System Status Checks** với **Repository Health Check (RHC)**:

| Tính năng | Mục đích |
| --- | --- |
| System status endpoints | Kiểm tra instance và các health checks nội bộ |
| Prometheus metrics | Quan sát metric hoạt động/tài nguyên của instance |
| Repository Health Check | Phân tích component trong proxy repositories về lỗ hổng và cảnh báo license theo khả năng sản phẩm |

RHC là chức năng phân tích rủi ro open-source components, không phải endpoint liveness/readiness. Kết quả RHC có thể giúp đánh giá rủi ro dependency nhưng không thay thế monitoring khả dụng của Nexus.

## 12. Troubleshooting và runbook

| Triệu chứng | Khả năng | Hướng điều tra |
| --- | --- | --- |
| `/status` trả 503 | Nexus chưa read-ready hoặc đang khởi động/phục hồi | Kiểm tra status checks, server log, database/storage/network |
| `/status` 200 nhưng download thất bại | Repository, auth, proxy hoặc consumer path lỗi | Synthetic test theo format và kiểm tra reverse proxy |
| `/status` 200 nhưng `/writable` 503 | Read-only/frozen state hoặc write path chưa sẵn sàng | Kiểm tra maintenance/freeze, storage và publisher error |
| `/status/check` HTTP 200 nhưng có `healthy=false` | Một hoặc nhiều internal checks không healthy | Parse từng check; mở message/error và đối chiếu runbook |
| Prometheus scrape 401/403 | Credentials hoặc metrics privilege thiếu | Kiểm tra reader role và endpoint version |
| Prometheus scrape 404 | Dùng path metrics cũ/mới không đúng version | Kiểm tra Nexus trước/sau 3.81.0 |
| Prometheus scrape timeout | Nexus/metrics endpoint quá tải hoặc network/proxy chậm | Kiểm tra scrape interval, timeout và instance metrics |
| Metrics ping sống nhưng repository unavailable | Ping chỉ kiểm tra HTTP connector | Dùng read status và synthetic consumer test |
| Kubernetes restart loop | Liveness probe quá nhạy hoặc dùng dependency check nặng | Tách startup/liveness/readiness và tăng threshold hợp lý |
| Status xanh nhưng disk đầy | Status checks không phải hardware/storage monitor toàn diện | Kiểm tra filesystem/blob store quota và I/O riêng |

### 12.1. Trình tự điều tra

1. Xác định phạm vi: toàn instance, read-only, write-only, một repository, một format hay một network zone.
2. Gọi `/status` và `/status/writable` từ cả internal network lẫn consumer network nếu phù hợp.
3. Đọc `/status/check` bằng identity được cấp phép; kiểm tra từng entry `healthy` và message.
4. Kiểm tra metrics scrape và host/storage/database/reverse proxy dashboards.
5. Chạy synthetic request bằng đúng package manager và endpoint công bố.
6. Đối chiếu Nexus logs, reverse proxy logs và upstream errors theo timestamp/correlation.
7. Xác định maintenance/frozen state trước khi restart hoặc thay đổi routing.
8. Sau khắc phục, xác minh read, write và consumer transaction riêng biệt.

Không restart Nexus chỉ vì một internal check fail nếu chưa xác định nguyên nhân; restart có thể kéo dài outage hoặc làm mất bằng chứng điều tra.

## 13. Bài thực hành: dựng bộ probe cho Nexus

**Bối cảnh:** Một Nexus instance cung cấp Maven group và npm group. Monitoring hiện chỉ kiểm tra port 8081 nên dashboard xanh dù Maven consumer không tải được dependency.

### Nhiệm vụ A — status probes
1. Gọi `/service/rest/v1/status` và ghi HTTP status/latency.
2. Gọi `/service/rest/v1/status/writable` và ghi riêng kết quả.
3. Gọi `/service/rest/v1/status/check` bằng metrics reader identity.
4. Parse JSON và ghi từng check name, healthy, message, duration.
5. Mô phỏng read-only state trong lab và quan sát sự khác nhau giữa read/writable.

### Nhiệm vụ B — metrics
1. Xác định Nexus version.
2. Chọn Prometheus path đúng: trước 3.81.0 dùng `/service/metrics/prometheus`; 3.81.0+ dùng `/service/rest/metrics/prometheus`.
3. Tạo metrics reader với privilege tối thiểu.
4. Cấu hình scrape có TLS, authentication, interval và timeout.
5. Xác nhận target up và dashboard nhận metric.

### Nhiệm vụ C — synthetic consumer checks
1. Tạo package Maven nhỏ đã pin trong hosted và expose qua group.
2. Tạo npm probe package/version tương tự.
3. Thử resolve metadata và tải artifact bằng đúng CLI.
4. Tính hash/download verification cho artifact probe.
5. Mô phỏng lỗi group membership, token, proxy upstream và TLS trong lab.

### Nhiệm vụ D — alert và runbook
1. Tạo alert riêng cho read status, writable status, internal check failure và metrics scrape failure.
2. Thêm maintenance window để tránh báo động khi read-only có chủ đích.
3. Theo dõi storage/database/reverse proxy bằng monitor riêng.
4. Ghi runbook phân loại liveness, readiness, writable và synthetic failure.
5. Kiểm tra notification chứa thông tin đủ để xử lý mà không lộ secret.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Base URL | Host/context path và network zone |
| Read probe | Endpoint, interval, timeout, status |
| Write probe | Endpoint, maintenance handling, status |
| Status checks | Auth identity, privilege, unhealthy check list |
| Metrics | Path theo version, scrape result |
| Synthetic checks | Format, repository, package/version, digest |
| Infra monitoring | Host, disk/blob store, DB, proxy, DNS |
| Alerts | Threshold, duration, suppression/maintenance |
| Security | Credential scope, TLS, log redaction |
| Runbook | Owner, escalation và recovery steps |

### Câu hỏi tự đánh giá
1. Liveness khác read readiness như thế nào?
2. Vì sao read status có thể 200 trong khi writable status là 503?
3. Vì sao `/status/check` cần parse JSON thay vì chỉ xem HTTP code?
4. Những endpoint nào không yêu cầu authentication và endpoint nào cần credential?
5. Vì sao status checks không thay thế monitoring filesystem/database?
6. Prometheus metrics path thay đổi từ Nexus 3.81.0 như thế nào?
7. Vì sao thread dump không nên scrape định kỳ?
8. Readiness probe khác write readiness ra sao?
9. Vì sao TCP port check không chứng minh Maven/npm download được?
10. Synthetic check nên pin version/digest và giới hạn tần suất thế nào?
11. System Status Checks khác Repository Health Check ra sao?
12. Khi status xanh nhưng consumer lỗi, thứ tự điều tra nên bắt đầu từ đâu?

## 14. Ghi nhớ

- Tách **liveness**, **read readiness**, **write readiness**, **internal status checks** và **end-to-end consumer availability**.
- `/service/rest/v1/status` kiểm tra read readiness; `/status/writable` kiểm tra read/write readiness; `200` là sẵn sàng và `503` là chưa sẵn sàng theo các endpoint này.
- `/service/rest/v1/status/check` trả kết quả từng check và cần xác thực; HTTP success không có nghĩa mọi check đều healthy.
- Status checks không phải hardware checks và không thay thế monitoring database, filesystem, blob store, DNS, reverse proxy hoặc upstream.
- Nexus 3.81.0+ dùng `/service/rest/metrics/prometheus`; bản trước dùng `/service/metrics/prometheus`. Metrics endpoint cần privilege/auth phù hợp.
- Dùng read readiness cho read traffic, writable status cho publisher routing và liveness probe nhẹ để tránh restart loop.
- Bổ sung synthetic Maven/npm/Docker/NuGet request theo đúng client; pin artifact và hạn chế tần suất.
- Bảo vệ metrics/status details, thread dump và credential; dùng alert có threshold, maintenance window và runbook.

## Tài liệu tham khảo

- [Sonatype — Status API](https://help.sonatype.com/en/status-api.html)
- [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html)
- [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html)
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html)
- [Sonatype — Repository Health Check](https://help.sonatype.com/en/repository-health-check.html)
- [Sonatype — Validating Your HA Deployment](https://help.sonatype.com/en/validating-your-ha-deployment.html)
