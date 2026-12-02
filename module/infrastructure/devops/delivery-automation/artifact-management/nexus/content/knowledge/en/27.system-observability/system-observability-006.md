# Giám sát proxy bị chặn, upstream lỗi và tỷ lệ dùng cache

## 1. Bài toán vận hành

Một tổ chức dùng Sonatype Nexus Repository làm điểm truy cập dependency chung cho hàng trăm pipeline. Developer và CI tải Maven package, npm module, container image và artifact khác qua proxy/group repository. Một buổi sáng, build bắt đầu chậm và một số job báo lỗi tải dependency. Repository vẫn hiển thị Online, nhưng upstream registry có lúc timeout; một proxy khác chuyển sang trạng thái Remote Auto Blocked and Unavailable. Đồng thời, lưu lượng outbound tăng nhanh vì cache hit giảm.

Nhóm vận hành cần trả lời:
- Proxy nào đang bị block thủ công, auto-block hay remote unavailable?
- Upstream lỗi do DNS, TLS, timeout, rate limit hay upstream trả 5xx?
- Nexus có đang cache artifact hay mọi request đều đi ra upstream?
- Cache hit/miss có tăng giảm theo giờ hoặc theo repository?
- Vì sao tỷ lệ cache hit thấp sau khi thêm proxy node?
- Có thể dùng Status API để chứng minh disk và database đều khỏe không?
- Metrics endpoint nào đúng với Nexus version đang chạy?
- Làm sao đối chiếu Prometheus metrics với request log và Nexus log?
- Alert nào báo sự cố thật, tránh báo động khi cache mới đang warm-up?

Bài học tập trung vào ba tín hiệu:
1. **Proxy state và health:** repository có được phép truy cập remote hay đã bị block/auto-block/remote unavailable.
2. **Upstream errors:** request ra remote gặp DNS, TLS, timeout, HTTP status hoặc rate limit.
3. **Cache effectiveness:** tỷ lệ request được đáp ứng từ cache so với request cần đi ra upstream, tính trên cửa sổ đo rõ ràng.

Không có một metric duy nhất trả lời toàn bộ ba câu hỏi. Cần ghép repository state, Prometheus metrics, request log, nexus log và kiểm tra từ phía client.

Bài thuộc chương **Quan sát hệ thống** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **giám sát proxy bị chặn, upstream lỗi và tỷ lệ dùng cache**.

Sau bài này, bạn có thể:
1. Phân biệt các trạng thái proxy Online, Remote Available, Remote Unavailable, manually blocked và auto-blocked.
2. Kiểm tra health-check và tình trạng upstream bằng UI/API.
3. Xác định Prometheus metrics endpoint theo Nexus version.
4. Cấp quyền metrics tối thiểu để Prometheus scrape an toàn.
5. Đọc request log và nexus log để tìm lỗi upstream.
6. Tính cache hit/miss proxy theo định nghĩa và cửa sổ thời gian.
7. Thiết kế dashboard/alert cho blocked proxy, upstream errors, latency và cache.
8. Phân biệt Nexus status endpoint với monitoring hạ tầng và external database.
9. Chẩn đoán cache miss do cold cache, workload mới, node mới hoặc upstream churn.
10. Xử lý sự cố theo runbook mà không tắt auto-block hoặc xóa cache tùy tiện.

> Endpoint, metric names, UI và privilege phụ thuộc Nexus Repository version/deployment. Từ Nexus Repository 3.81.0, đường dẫn Prometheus và metrics data đã thay đổi. Luôn xem Swagger/metrics endpoint của chính instance trước khi cấu hình. Tên repository và ngưỡng alert trong bài là ví dụ, không phải ngưỡng mặc định Sonatype.

## 2. Hiểu trạng thái của proxy repository

### 2.1. Repository type và remote dependency

Proxy repository lưu cấu hình remote URL và cache component khi consumer yêu cầu. Request đầu tiên cho một asset có thể cần truy cập upstream; request sau có thể được đáp ứng từ cache nếu nội dung còn hợp lệ và policy không yêu cầu revalidation.

Ví dụ:

~~~text
maven-central (proxy)
  remote: https://repo1.maven.org/maven2/

npmjs-proxy (proxy)
  remote: https://registry.npmjs.org/

docker-hub (proxy)
  remote: upstream registry endpoint
~~~

Group repository có thể chứa nhiều proxy và hosted repository. Khi điều tra lỗi consumer, xác định request đi trực tiếp vào proxy hay qua group; trạng thái group không cho biết đầy đủ nguyên nhân upstream tại từng member.

### 2.2. Các trạng thái proxy cần phân biệt

Repository Management trong Nexus thể hiện các trạng thái khác nhau:

| Trạng thái | Ý nghĩa vận hành | Hướng kiểm tra |
| --- | --- | --- |
| Online - Uninitialized | Proxy mới, chưa khởi tạo hoạt động với remote | Request đầu, remote URL, network/TLS |
| Online - Ready to Connect | Sẵn sàng kết nối remote | Gửi request test an toàn và xem log |
| Online - Remote Available | Proxy đã có request thành công tới remote | Theo dõi lỗi/latency tiếp theo |
| Online - Remote Manually Blocked | Cấu hình block thủ công ngăn request đi remote | Xác minh change/owner và lý do block |
| Online - Remote Auto Blocked and Unavailable | Auto-block ngăn truy cập vì remote không reachable | Xác minh upstream/network rồi mới bỏ block |
| Online - Remote Unavailable | Remote không khả dụng nhưng repository không auto-block theo cấu hình | Kiểm tra request failure và cấu hình autoblock |
| Offline - Repository Offline | Repository bị đặt Offline trong settings | Kiểm tra change và trạng thái repository |

Các trạng thái có thể khác cách trình bày theo version/UI. Không suy ra Online có nghĩa upstream luôn khỏe: Online - Remote Auto Blocked and Unavailable vẫn là repository được cấu hình online nhưng request remote bị ngăn.

Nguồn: [Sonatype Repository Management](https://help.sonatype.com/en/repository-management.html).

### 2.3. Manual block và auto-block khác nhau

**Manual block** là quyết định vận hành có chủ đích. Operator có thể block một remote khi đang bảo trì, nghi ngờ upstream hoặc cần ngăn request ra ngoài.

**Auto-block** là hành vi tự động của proxy khi Nexus xác định remote không khả dụng theo điều kiện/cấu hình.

Vì vậy:
- Trạng thái manually blocked cần change record hoặc owner xác nhận khi nào bỏ.
- Auto-block cần điều tra lý do remote unavailable trước khi re-enable.
- Bỏ block mà upstream vẫn lỗi có thể làm tăng timeout và request failure.
- Không đổi manual block thành auto-block (hoặc ngược lại) để che symptom.

### 2.4. Group làm phức tạp quan sát

Một group có thể chứa nhiều proxy member. Một artifact có thể được tìm thấy ở hosted member hoặc proxy member khác trước khi tới upstream đang lỗi.

~~~text
maven-public (group)
  1. maven-releases (hosted)
  2. maven-central (proxy)
  3. vendor-proxy (proxy)
~~~

Một request qua group trả thành công chưa chứng minh mọi proxy member khỏe. Một member lỗi có thể không ảnh hưởng request nếu artifact được tìm thấy ở member khác.

Dashboard nên quan sát theo repository member, và log cần ghi endpoint/group cùng repository được phục vụ nếu dữ liệu hỗ trợ.

## 3. Health check của proxy

### 3.1. Repository health check

Nexus hỗ trợ repository health check cho proxy repositories. API Reference hiện liệt kê:

~~~http
POST   /service/rest/v1/repositories/{repositoryName}/health-check
DELETE /service/rest/v1/repositories/{repositoryName}/health-check
~~~

POST bật health check cho proxy; DELETE tắt. Đây là thao tác cấu hình repository và cần privilege phù hợp. Kiểm tra API Reference của instance trước khi tự động hóa.

Không gọi POST/DELETE liên tục như một probe đơn giản. Bật health check có thể tạo hoạt động kiểm tra và kết quả phân tích; cần hiểu tác động, trạng thái lưu và cách hiển thị trong UI.

Nguồn: [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).

### 3.2. Health check khác request test

Health check giúp đánh giá repository/remote theo khả năng sản phẩm. Request test từ client có thể chứng minh một URL cụ thể đang resolve được, nhưng không đo toàn diện mọi format/path hoặc remote capabilities.

Dùng kết hợp:
- Repository health check status.
- Proxy repository state.
- Request test tới artifact đã biết và không gây thay đổi.
- Nexus request/nexus logs.
- Network checks từ cùng vùng mạng của Nexus node.

### 3.3. Kiểm tra upstream ngoài Nexus

Khi remote lỗi, kiểm tra theo lớp:
1. DNS resolve remote hostname từ Nexus node.
2. TCP connect tới remote port.
3. TLS handshake và CA chain/hostname validation.
4. Proxy/firewall/egress route.
5. HTTP response code từ upstream.
6. Authentication/token của remote nếu có.
7. Rate limit/quota hoặc maintenance từ upstream.
8. Độ trễ và packet loss.

Một curl từ laptop developer không chứng minh Nexus server có cùng DNS, route, outbound proxy hoặc CA trust.

### 3.4. Không tắt TLS verification để chữa upstream error

Nếu TLS handshake lỗi, kiểm tra certificate hết hạn, hostname mismatch, intermediate CA chain, proxy TLS inspection và trust store. Không tắt certificate verification hoặc chấp nhận insecure TLS để làm proxy xanh.

## 4. Metrics endpoint theo Nexus version

### 4.1. Prometheus endpoint

Nexus Repository có thể xuất metrics theo định dạng Prometheus.

| Nexus version | Prometheus metrics path |
| --- | --- |
| Trước 3.81.0 | /service/metrics/prometheus |
| 3.81.0 trở lên | /service/rest/metrics/prometheus |

Endpoint yêu cầu privilege nx-metrics-all. Cấu hình monitor cần dùng đúng endpoint theo version; URL cũ trên phiên bản mới có thể trả 404.

Nguồn: [Sonatype Prometheus](https://help.sonatype.com/en/prometheus.html).

### 4.2. Metrics data endpoint

| Nexus version | Metrics data path |
| --- | --- |
| Trước 3.81.0 | /service/metrics/data |
| 3.81.0 trở lên | /service/rest/metrics/data |

Endpoint từ 3.81.0 trở lên yêu cầu nexus:metrics:read. Dữ liệu metrics cũng có thể được xem trong metrics.json của Support ZIP theo tài liệu Sonatype.

Nguồn: [Nexus Repository Telemetry](https://help.sonatype.com/en/nexus-repository-telemetry.html).

### 4.3. Cấu hình Prometheus scrape

Ví dụ cho Nexus 3.81+:

~~~yaml
scrape_configs:
  - job_name: nexus-repository
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /service/rest/metrics/prometheus
    scheme: https
    basic_auth:
      username: prometheus-reader
      password_file: /etc/prometheus/secrets/nexus-metrics-password
    static_configs:
      - targets:
          - nexus.example.internal:443
~~~

Cấu hình cần:
- Tạo user/service identity riêng.
- Cấp nx-metrics-all theo tài liệu endpoint.
- Lưu credential ngoài version control.
- Xác minh TLS CA.
- Giới hạn network access tới metrics endpoint.
- Không cấp nx-admin cho Prometheus.
- Kiểm tra Prometheus target ở trạng thái UP và scrape error.

Đối với version trước 3.81, chỉ thay metrics_path theo endpoint cũ; không dùng đồng thời hai đường dẫn nếu không cần thiết.

### 4.4. Kiểm tra scrape target

Trong Prometheus, mở trang Targets và xác minh state UP, last scrape gần đây, scrape duration hợp lý, error trống, samples được thu thập và labels node/instance/environment không bị trùng giữa các Nexus instance.

Nếu target DOWN, phân biệt 401/403, 404, TLS, timeout và kết nối TCP. Không kết luận Nexus down chỉ từ metrics scrape failure.

### 4.5. Bảo vệ metrics endpoint

Metrics có thể tiết lộ throughput, request volume, JVM, thread pool, storage và hoạt động repository. Hạn chế người được đọc, không expose endpoint ra Internet công khai và tránh đưa credentials vào dashboard variable hoặc URL query.

## 5. Đo cache hit và cache miss

### 5.1. Định nghĩa trước khi đo

Với proxy repository, một request từ consumer có thể được đáp ứng từ cached content, cần fetch/validate từ upstream, thất bại trước khi có nội dung hoặc được phục vụ bởi member khác trong group.

Một tỷ lệ đơn giản theo inbound/outbound request có thể dùng để theo dõi xu hướng proxy node:

~~~text
cache_hit_ratio = cache_hits / (cache_hits + cache_misses)
cache_miss_ratio = cache_misses / (cache_hits + cache_misses)
~~~

Tài liệu Sonatype về scaling with proxy nodes nêu có thể tính cache hit/miss rate từ metrics endpoint dữ liệu bằng cách so sánh inbound và outbound requests qua proxy node. Phương pháp chính xác cần phù hợp metric có trên phiên bản và workload.

Nguồn: [Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html).

### 5.2. Phân biệt request với artifact download

Một component download có thể tạo nhiều HTTP request: metadata, checksum, manifest, asset hoặc retry. Vì vậy:
- HTTP requests không bằng số component.
- Inbound request count không bằng số package download.
- Outbound request count có thể gồm request validate/metadata chứ không chỉ miss binary.
- Group request có thể được phục vụ bởi member khác.

Không gọi tỷ lệ request đơn giản là tỷ lệ bytes cache nếu chưa đo bytes. Không so cache ratio giữa hai hệ thống nếu numerator/denominator khác định nghĩa.

### 5.3. Tính theo cửa sổ thời gian

Tỷ lệ nên tính trên counter delta trong cùng cửa sổ:

~~~text
hits_5m  = hit_counter(now) - hit_counter(5m_ago)
miss_5m  = miss_counter(now) - miss_counter(5m_ago)

hit_ratio_5m = hits_5m / (hits_5m + miss_5m)
~~~

Nếu counters reset do restart, rolling update hoặc scrape gap, delta âm/không hợp lệ phải được xử lý. Với Prometheus counters, dùng rate/increase functions theo metric thật được export, không tự lấy gauge cuối rồi trừ như counter.

### 5.4. Ví dụ số liệu

Giả sử trong 15 phút có 9.000 request được đáp ứng từ cache và 1.000 request được phân loại cache miss:

~~~text
cache_hit_ratio = 9000 / (9000 + 1000) = 90%
cache_miss_ratio = 10%
~~~

90% chỉ có nghĩa theo cách phân loại và phạm vi request đã chọn. Nó không có nghĩa 90% bytes được cache, 90% artifact duy nhất đã có hoặc upstream khỏe.

### 5.5. Theo dõi thêm bytes và latency

Để hiểu hiệu quả thực tế, quan sát inbound request rate, outbound request rate, inbound/response bytes, outbound bytes, upstream latency, consumer response latency, 4xx/5xx/timeout, blob store read/write và cache warm-up/node-local state nếu metric có.

Một cache có hit count cao nhưng bytes nhỏ có thể không giảm đáng kể outbound bandwidth nếu các artifact lớn luôn miss.

## 6. Request log và Nexus application log

### 6.1. nexus.log

Nexus application log ghi sự kiện hệ thống, hoạt động ứng dụng, warning, error, startup/shutdown và debug details. Log files nằm trong data directory dưới thư mục log; nexus.log thường được rotate và nén hằng ngày.

Dùng nexus.log để tìm:
- Remote connection exceptions.
- DNS/TLS errors.
- Timeout.
- Authentication failure với upstream.
- Auto-block transitions.
- Proxy repository exceptions.
- Repository/task errors.
- Startup/restart hoặc thread/resource warning.

Không bật DEBUG toàn hệ thống dài hạn khi chưa đánh giá dung lượng và hiệu năng. Tăng log level có mục tiêu, trong thời hạn và theo hướng dẫn version.

### 6.2. request.log

request.log ghi inbound HTTP request. Các trường Sonatype mô tả gồm timestamp, client IP, authenticated user ID, User-Agent, HTTP response status, bytes sent và total response time.

Dữ liệu này giúp trả lời:
- Consumer nào gặp lỗi?
- Lỗi tập trung ở runner/segment hay toàn bộ?
- Endpoint/repository nào bị ảnh hưởng?
- Response time tăng từ lúc nào?
- 403 do policy/auth hay 5xx do backend?
- Byte volume tăng cùng cache miss không?

request.log là inbound request; nó không nhất thiết cung cấp toàn bộ HTTP exchange tới upstream. Ghép với nexus.log và metrics để tìm nguyên nhân remote.

Nguồn: [Sonatype Logging](https://help.sonatype.com/en/logging.html).

### 6.3. Log Viewer và HA

Nexus có Log Viewer trong UI cho admin với privilege phù hợp. Trong HA deployment, Log Viewer không có trong UI theo tài liệu Sonatype; log lưu riêng trên từng node.

Khi điều tra:
- Xác định node nhận request.
- Thu thập log từng node.
- Dùng central log platform để hợp nhất.
- Đồng bộ clock/NTP.
- Giữ correlation bằng timestamp, request path, client IP và status.

Không giả định log của node A chứa lỗi xảy ra trên node B.

### 6.4. Che dữ liệu nhạy cảm

Request path hoặc user-agent có thể chứa thông tin nội bộ. Không gửi raw log có Authorization header, token, signed URL hoặc query secret vào chat/ticket công khai. Redact credential và dữ liệu private nhưng giữ timestamp/status/request ID cần thiết.

## 7. Proxy monitoring dashboard

### 7.1. Nhóm panel đề xuất

| Dashboard panel | Dữ liệu | Mục đích |
| --- | --- | --- |
| Proxy repository states | Repository Management/API status | Nhận diện unavailable/manual block/auto-block |
| Proxy upstream errors | nexus.log parsed events, error counter nếu có | Phát hiện lỗi remote |
| Upstream latency | Request/connection metrics và log | Phát hiện remote chậm |
| Cache hit/miss ratio | Proxy inbound/outbound request metrics | Theo dõi cache effectiveness |
| Request rate | Prometheus/request log | Nhận diện spike |
| 4xx/5xx rate | HTTP status trong request.log/metrics | Phân biệt auth/client/backend |
| Bytes in/out | Metrics và request log | Đo bandwidth |
| Repository health check | Health-check result | Đánh giá remote health |
| JVM/thread/heap | Prometheus | Tìm resource saturation |
| Blob store usage/quota | Blob store API/metrics | Phát hiện storage pressure |

Không bắt buộc mọi version export đúng tên metric giống nhau. Trước khi viết PromQL, lấy sample metrics thật từ instance và chọn tên/label đang có.

### 7.2. Dashboard theo repository và node

Dashboard nên filter theo environment, Nexus instance, node (nếu HA), repository name, format, upstream hostname, status class và client/application/team khi log cho phép.

Đặc biệt trong HA hoặc proxy node pool, aggregate cluster có thể che node lỗi. Hiển thị per-node và total song song.

### 7.3. Baseline trước khi đặt alert

Thu thập dữ liệu qua workload đại diện: giờ cao/thấp điểm, CI release peak, weekend/maintenance, cache warm-up sau deployment, thời điểm upstream bảo trì và các job download lớn.

Đặt threshold theo baseline và SLO, không lấy một phần trăm tùy ý cho mọi repository.

## 8. Alerting cho proxy, upstream và cache

### 8.1. Alert proxy blocked

Alert khi:
- Proxy chuyển sang Remote Auto Blocked and Unavailable.
- Proxy bị Manual Block quá thời gian dự kiến.
- Proxy Remote Unavailable kéo dài.
- Consumer request tới endpoint thất bại liên tục.

Nội dung alert nên gồm repository, remote URL/hostname được phép hiển thị, trạng thái, thời điểm chuyển, node và owner.

Không alert đơn thuần theo trạng thái Offline nếu repository chủ ý offline trong change window. Đối chiếu maintenance schedule hoặc label expected-state.

### 8.2. Alert upstream errors

Theo dõi timeout rate vượt baseline, TLS/DNS connection errors, upstream 5xx, 429/rate limit, connection refused, latency p95/p99 và auto-block transition.

Phân biệt:
- 401/403 ở Nexus có thể do identity/role.
- 5xx/timeout có thể do Nexus hoặc upstream.
- Remote unavailable state kèm log connection error giúp thu hẹp phạm vi.

### 8.3. Alert cache hit ratio thấp

Đánh giá cùng request volume, cache warm-up time, repository vừa tạo, remote metadata revalidation, workload nhiều version mới, node mới, cache state và upstream request volume/bytes.

Không page team ngay khi ratio thấp trong 5 phút sau deploy node mới. Dùng duration, request minimum và baseline.

### 8.4. Ví dụ điều kiện alert logic

~~~text
ALERT ProxyAutoBlocked
WHEN proxy_state == "Remote Auto Blocked and Unavailable"
FOR 2m
LABELS repository, instance, node
ANNOTATIONS owner, remote_host, runbook

ALERT UpstreamFailureRateHigh
WHEN upstream_error_rate > baseline_threshold
AND upstream_request_rate > minimum_volume
FOR 5m

ALERT ProxyCacheHitRatioLow
WHEN cache_hit_ratio < repository_baseline * tolerance
AND cache_request_count > minimum_sample
FOR 15m
~~~

Đây là pseudo-rule. Triển khai thật phải dùng metric/labels của instance và Prometheus rule syntax đúng.

### 8.5. Alert phải có hành động cụ thể

Mỗi alert nên chỉ rõ điều gì xảy ra, phạm vi ảnh hưởng, bằng chứng metric/log, repository owner, runbook, cần rollback hay observe, ai được phép đổi block state và điều kiện đóng alert.

Alert “cache ratio thấp” không đủ để on-call hành động nếu không biết repository, workload, upstream và baseline.

## 9. Điều tra upstream lỗi

### 9.1. Từ symptom đến nguyên nhân

Khi consumer báo download chậm hoặc fail:
1. Ghi endpoint, repository, timestamp, client IP và response status.
2. Xác định request đi group hay proxy trực tiếp.
3. Xem repository state.
4. Kiểm tra manual/auto block.
5. Tìm cùng thời điểm trong nexus.log.
6. Kiểm tra request.log để biết client impact/latency.
7. Kiểm tra DNS/TCP/TLS từ Nexus node.
8. Gọi upstream health endpoint nếu remote cung cấp.
9. Đối chiếu rate limit/maintenance.
10. Xác định cache hit hay miss và artifact đã có hay chưa.

### 9.2. DNS và network

Các dấu hiệu gồm UnknownHost/name resolution error, connect timeout, connection refused và no route. Kiểm tra trên Nexus host/container/network namespace. Một lệnh curl từ jumpbox khác không chứng minh Nexus có route tương đương. Kiểm tra egress firewall, NAT, DNS resolver và outbound proxy.

### 9.3. TLS/certificate

Các dấu hiệu gồm certificate expired, hostname mismatch, PKIX path building failed, unknown CA/intermediate hoặc remote đổi certificate.

Khắc phục certificate chain và trust configuration. Không tắt TLS validation hoặc nhập CA không tin cậy chỉ để hết lỗi.

### 9.4. HTTP 429 và 5xx

429 thường liên quan rate limit/quota; 5xx cho thấy remote hoặc gateway lỗi. Kiểm tra response headers/retry-after khi log có, remote status page và request volume. Dùng retry/backoff phù hợp, tránh retry storm từ hàng trăm build đồng thời.

### 9.5. Auto-block

Nếu remote auto-blocked:
- Xác định thời điểm chuyển trạng thái.
- Kiểm tra connection failures trước đó.
- Xác minh upstream hồi phục từ Nexus network path.
- Không chỉ dựa trên một lần curl thành công.
- Re-enable/unblock theo cấu hình/version khi có bằng chứng.
- Theo dõi request đầu tiên sau khi bỏ block.

Không đổi trạng thái hàng loạt trên mọi proxy nếu chỉ một upstream/credential lỗi.

## 10. Cache miss và hiệu năng proxy

### 10.1. Cold cache sau deployment

Proxy node mới hoặc repository mới bắt đầu với cache trống. Trong warm-up, cache miss cao, outbound request tăng, latency phụ thuộc upstream và consumer performance có thể kém hơn bình thường.

Sonatype lưu ý proxy node mới thêm vào pool có cache rỗng; cache miss ban đầu thường nhiều cho đến khi cache ấm dần. Điều này có thể tạm thời làm giảm performance downstream. Có thể clone node có warm cache qua backup/restore hoặc snapshot phù hợp, nhưng cloud blob store cần tách bucket/storage reference để hai instance không cùng thao tác một bucket ngoài thiết kế.

Nguồn: [Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html).

### 10.2. Cache miss tăng bất thường

Nguyên nhân có thể là client yêu cầu version mới liên tục, cache TTL/metadata policy không phù hợp, upstream content thay đổi, node vừa restart/replace, workload chuyển group/repository mới, cache store/eviction/cleanup, request path không nhất quán hoặc consumer bypass Nexus.

Đối chiếu top request path, remote host, version churn và inbound/outbound metrics.

### 10.3. Cache ratio tốt không đồng nghĩa upstream hoàn toàn ổn

Nếu phần lớn request được cache, upstream có thể lỗi nhưng consumer vẫn tải artifact đã có. Khi artifact mới cần upstream, request vẫn fail. Vì vậy vẫn monitor upstream health ngay cả khi hit ratio cao.

### 10.4. Cache ratio thấp không luôn là sự cố

Workload có nhiều build ephemeral, snapshot/version mới hoặc image tag mới có thể tự nhiên có nhiều cache miss. Đánh giá theo format, tính ổn định version, tỷ lệ artifact tái sử dụng, TTL, kích thước asset, số lần revalidation và số node chia sẻ cache.

## 11. Status API và giới hạn của health signal

### 11.1. Ba endpoint Status

REST API Reference cung cấp:

~~~http
GET /service/rest/v1/status
GET /service/rest/v1/status/writable
GET /service/rest/v1/status/check
~~~

Ý nghĩa:
- /status: kiểm tra server có thể đáp ứng read request.
- /status/writable: kiểm tra server có thể đáp ứng read và write request, tức không ở chế độ read-only.
- /status/check: trả kết quả các system status checks.

Nguồn: [Status API](https://help.sonatype.com/en/status-api.html), [API Reference](https://help.sonatype.com/en/api-reference.html).

### 11.2. Không phải hardware/database health check

Sonatype nêu rõ Status endpoints chỉ relay trạng thái nội bộ của Nexus. Chúng không xác thực hardware, external database connection/reachability hoặc disk access.

Vì vậy:
- /status 200 không chứng minh disk còn đủ dung lượng.
- /status 200 không chứng minh external database khỏe nếu deployment dùng external DB.
- /status/writable 200 không chứng minh remote upstream khỏe.
- /status/check cần đọc từng registered check, không chỉ status code tổng quát.

Dùng monitoring riêng cho filesystem, JVM host, external database, object storage và network.

### 11.3. Status check theo node trong HA

API hiện hành có cluster/node health check endpoint beta. Trong HA, kiểm tra từng node và tổng cluster theo tài liệu version. Một node có thể có lỗi local trong khi request qua load balancer vẫn thành công nhờ node khác.

Không gom tất cả thành một uptime boolean.

## 12. Usage Metrics không phải cache hit ratio

### 12.1. Usage Center

Usage Metrics trong Usage Center cung cấp thông tin về quy mô/usage của deployment. Theo tài liệu Sonatype:
- Nhiều usage metrics cập nhật trong vòng một giờ sau thay đổi.
- Monthly requests cập nhật một lần mỗi ngày.
- HA support có từ Nexus Repository 3.80.0.

Request dùng trong usage analytics là HTTP request tới repository endpoints; một component download có thể tạo nhiều request.

Nguồn: [Usage Metrics](https://help.sonatype.com/en/usage-metrics.html), [Usage Center](https://help.sonatype.com/en/usage-center.html).

### 12.2. Không dùng Usage Center thay Prometheus

Usage Metrics hỗ trợ hiểu scale/quota/usage. Nó không phải cache hit ratio realtime. Để điều tra proxy:
- Dùng Prometheus/metrics data.
- Ghép với request log và nexus.log.
- Dùng repository status/health-check.
- Dùng Usage Center cho request/component usage theo chu kỳ cập nhật của nó.

## 13. Dashboard thực hành: Prometheus và Grafana

### 13.1. Xác minh version và endpoint

1. Ghi Nexus version.
2. Nếu từ 3.81.0, dùng /service/rest/metrics/prometheus.
3. Nếu cũ hơn, dùng /service/metrics/prometheus.
4. Kiểm tra nx-metrics-all.
5. Thử scrape từ Prometheus host.
6. Kiểm tra TLS và HTTP status.

### 13.2. Đưa metrics vào Prometheus

Dùng job name/labels tách instance, môi trường và node. Không dùng cùng target label cho hai instance khác nhau. Thiết lập scrape timeout nhỏ hơn interval và kiểm tra scrape health.

### 13.3. Khám phá metric thực tế

Lấy danh sách metric names từ endpoint. Tìm nhóm repository/proxy requests, inbound/outbound request counters, HTTP server status/latency, JVM/memory/thread, blob store/storage và database/cache nếu có metric hỗ trợ.

Metric names thay đổi; không copy PromQL từ version khác mà không xác minh metric type, labels và reset behavior.

### 13.4. Thêm log

Thu thập nexus.log và request.log vào central log platform:
- Parse timestamp/timezone.
- Gắn instance/node.
- Trích status, duration, bytes, user-agent, client IP theo policy.
- Mask dữ liệu nhạy cảm.
- Retain log theo security/operational policy.

Trong HA, thu log mọi node.

### 13.5. Tạo dashboard

Tối thiểu có:
1. Proxy state theo repository.
2. Upstream error count/rate.
3. Inbound/outbound requests.
4. Cache hit/miss trend.
5. p50/p95/p99 response time.
6. Bytes in/out.
7. HTTP status distribution.
8. JVM/memory/thread.
9. Blob store usage/quota.
10. Node health.

### 13.6. Tạo alert và chạy game day

Dùng một proxy lab:
- Thử remote không reachable trong môi trường kiểm soát.
- Quan sát status chuyển đổi.
- Kiểm tra error logs/metrics.
- Thử phục hồi upstream.
- Xác minh bước unblock/recovery.
- Đảm bảo alert có owner/runbook.
- Không tạo outage trên upstream production.

## 14. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng | Cách kiểm tra |
| --- | --- | --- |
| Proxy Remote Auto Blocked and Unavailable | Remote unreachable và auto-block bật | State, nexus.log, DNS/TLS/network |
| Proxy Remote Unavailable | Remote lỗi nhưng không auto-block | Request failure, remote status, settings |
| Proxy Manually Blocked | Operator/change đặt block | Change record, owner, repository configuration |
| Build chậm nhưng request thành công | Upstream latency hoặc cache miss cao | p95/p99, outbound, bytes, log |
| Cache hit ratio giảm sau scale-out | Node mới cold cache | Node age, per-node request, warm-up |
| Cache hit ratio thấp liên tục | Workload churn, TTL, bypass Nexus | Paths, client config, remote requests |
| Prometheus target 404 | Endpoint trước/sau 3.81 sai | Nexus version và metrics_path |
| Prometheus target 401/403 | Credential/privilege thiếu | nx-metrics-all, secret, auth realm |
| Metrics data 403 | Thiếu nexus:metrics:read | Role/permission |
| /status 200 nhưng user không tải được | Status chỉ xác minh read response tổng quát | Repository state, RBAC, upstream |
| /status/writable fail | Read-only mode hoặc write path issue | Status check và application log |
| Disk đầy nhưng /status 200 | Status API không phải disk check | OS/filesystem/blobstore monitoring |
| Một node lỗi, cluster vẫn phục vụ | HA load balancer route sang node khác | Node-level status/logs |
| Upstream 429 | Rate limit/quota | Response header, remote policy, retry/backoff |
| Upstream TLS error | CA/hostname/expiry/proxy inspection | TLS chain từ Nexus node |
| request.log nhiều 403 | Authorization hoặc IP policy | User/role, IP allow list, audit |
| Group vẫn tải được khi một proxy lỗi | Artifact có ở member khác | Group order và per-member state |
| RHC báo violation nhưng pull vẫn thành công | RHC là analysis/report, enforcement khác | Firewall capability/quarantine policy |

### 14.1. Runbook on-call

1. Xác định consumer, repository URL, format và timestamp.
2. Xác định request đi qua group hay proxy trực tiếp.
3. Kiểm tra trạng thái từng proxy member.
4. Xác định manual block, auto-block hay remote unavailable.
5. Kiểm tra Prometheus target và metric freshness.
6. Đối chiếu request.log với nexus.log.
7. Kiểm tra DNS/TCP/TLS/HTTP tới upstream từ Nexus node.
8. Đánh giá cache hit/miss và node warm-up.
9. Nếu cần unblock, xác minh upstream hồi phục và change authorization.
10. Kiểm tra request test sau phục hồi.
11. Cập nhật dashboard/alert khi phát hiện thiếu tín hiệu.
12. Ghi incident timeline, impact, root cause và action.

### 14.2. Khi nào escalate?

Escalate upstream provider khi lỗi được xác nhận ngoài Nexus (429/5xx/maintenance/TLS rollout phía họ). Escalate network/platform khi DNS, egress, load balancer, disk, DB hoặc object storage bất thường. Escalate Nexus support khi log/API chỉ ra lỗi nội bộ, trạng thái không nhất quán hoặc metric/task bất thường sau khi đã thu thập support data.

## 15. Bài thực hành: đo trạng thái proxy và cache

### 15.1. Bối cảnh lab

Nexus lab có một Maven proxy tới upstream public, một npm proxy, một group chứa proxy, Prometheus và Grafana. Có central log hoặc khả năng tải nexus.log/request.log.

Tạo identity riêng có nx-metrics-all; không dùng admin credential của operator cho Prometheus.

### 15.2. Phần A — Metrics endpoint

1. Ghi Nexus version.
2. Chọn endpoint đúng theo version.
3. Kiểm tra quyền nx-metrics-all.
4. Thử scrape từ Prometheus host.
5. Xác nhận Prometheus target UP.
6. Lưu sample metric names và labels.

### 15.3. Phần B — Proxy states

1. Ghi remote URL và auto-block settings.
2. Kiểm tra initial status/health-check.
3. Dùng request tới artifact đã biết.
4. Đối chiếu request.log và nexus.log.
5. Trong lab, thử manual block nếu được phép và xác nhận state/log.
6. Nếu có môi trường mô phỏng upstream unavailable, quan sát auto-block behavior.
7. Khôi phục và xác nhận remote available.

Không chủ ý làm hỏng DNS/TLS của Nexus production.

### 15.4. Phần C — Cache hit/miss

1. Chọn artifact test chưa cache.
2. Gửi request đầu qua proxy.
3. Gửi request lặp lại cùng path.
4. Thu metrics inbound/outbound trước/sau.
5. So request.log, bytes và latency.
6. Tính hit/miss theo định nghĩa và cửa sổ đo đã công bố.
7. Lặp với nhiều artifact và workload khác nhau.
8. Ghi rõ đây là request ratio hay byte ratio.

### 15.5. Phần D — Alert test

Tạo alert lab cho proxy auto-blocked, upstream error rate tăng, cache hit ratio giảm dưới baseline trong cửa sổ tối thiểu và Prometheus scrape target down.

Kiểm tra thông báo có instance/repository/node, owner, timestamp và runbook.

### 15.6. Phần E — Dashboard và kết luận

Dashboard tối thiểu phải cho biết proxy nào blocked/unavailable, upstream error tăng ở đâu, cache hit/miss trend, request/bytes/latency, node nào có vấn đề và metrics có mới hay scrape stale.

### 15.7. Phiếu bằng chứng

~~~text
Nexus version/edition/deployment:
Instance/node:
Proxy repository:
Remote URL/host:
Auto-block setting:
Initial repository state:
Prometheus metrics path:
Metrics privilege:
Prometheus target status:
Metrics sample/time:
Request log reference:
Nexus log reference:
Test artifact:
First request status/latency/bytes:
Repeated request status/latency/bytes:
Inbound request delta:
Outbound request delta:
Cache hit ratio definition:
Cache hit ratio result/window:
Upstream error type/count:
Health check result:
Alert fired/cleared:
Recovery/unblock evidence:
Known gaps:
Reviewer/owner:
~~~

### 15.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Proxy state | Phân biệt manual block, auto-block, remote unavailable |
| Upstream health | Có health-check/test và network evidence |
| Metrics endpoint | Chọn đúng theo Nexus version |
| Metrics privilege | Không dùng admin credential |
| Prometheus | Target UP và samples mới |
| Logs | Có request.log và nexus.log được đối chiếu |
| Cache ratio | Có định nghĩa, cửa sổ và sample minimum |
| Bytes/latency | Theo dõi song song request ratio |
| Group behavior | Biết member lỗi có thể bị member khác che |
| Alert | Có owner, runbook và recovery condition |
| Status API | Hiểu giới hạn với disk/database/upstream |
| HA | Theo dõi riêng node |
| Recovery | Unblock sau khi upstream được xác minh |
| Audit | Có timeline, log reference và incident evidence |

## 16. Câu hỏi tự đánh giá

1. Proxy repository khác hosted repository ở vai trò nào?
2. Remote Auto Blocked and Unavailable có ý nghĩa gì?
3. Manual block và auto-block khác nhau thế nào?
4. Vì sao group request thành công không chứng minh mọi proxy member khỏe?
5. Prometheus endpoint đổi đường dẫn từ Nexus version nào?
6. Prometheus endpoint cần privilege nào?
7. Metrics data endpoint cần privilege nào và đổi đường dẫn khi nào?
8. Vì sao /status 200 không chứng minh external database hoặc disk khỏe?
9. request.log và nexus.log hỗ trợ điều tra khác nhau ra sao?
10. Có thể tính cache hit/miss từ inbound/outbound metrics như thế nào?
11. Vì sao request hit ratio không đồng nghĩa byte hit ratio?
12. Vì sao cache miss cao sau khi thêm proxy node có thể là bình thường?
13. Cần kiểm tra điều gì trước khi bỏ auto-block?
14. Usage Center có thay thế Prometheus cache metrics được không?
15. Làm sao chứng minh sau khi upstream phục hồi consumer tải lại được artifact?

**Tiêu chí hoàn thành:** người học phân biệt được các trạng thái proxy, xác định được nguyên nhân upstream failure, cấu hình đúng metrics endpoint và quyền theo Nexus version, tính cache hit/miss có định nghĩa rõ, xây dựng dashboard/alert từ metrics và logs, đồng thời xử lý sự cố theo runbook mà không đánh đồng Nexus status với sức khỏe hạ tầng bên ngoài.
