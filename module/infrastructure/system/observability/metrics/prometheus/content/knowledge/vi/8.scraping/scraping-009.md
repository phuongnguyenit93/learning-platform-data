# Thời gian chờ, lỗi HTTP, dữ liệu sai định dạng và lần scrape thất bại

Một dịch vụ vẫn phục vụ request bình thường nhưng trang **Status → Targets** của Prometheus hiển thị **DOWN**. Trường hợp khác, kiểm tra bằng <code>curl</code> nhận HTTP 200 và một trang có nội dung, trong khi Prometheus vẫn báo lỗi. Cũng có khi target không xuất hiện trong danh sách, và truy vấn <code>up</code> trả về **không có dữ liệu** thay vì số 0. Ba triệu chứng ấy có thể xuất phát từ các nguyên nhân rất khác nhau: vượt thời gian chờ, HTTP status không phù hợp, payload metrics không parse được, hoặc target đã bị loại khỏi service discovery.

Trong chương **Thu thập** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài học này tập trung vào quá trình **scrape** từ lúc chọn target, thực hiện HTTP request, đọc/giải mã dữ liệu đến ghi samples vào TSDB. Cách phân loại lỗi chính xác giúp thiết kế nhãn và alerting rules đáng tin cậy, tránh dashboard Grafana bỏ sót dữ liệu, bảo vệ cardinality và không nhầm sự cố exporter với sự cố ứng dụng.

Sau bài học, bạn có thể:

- Phân biệt <code>scrape_interval</code> và <code>scrape_timeout</code>; hiểu timeout đo **ngân sách cho một lần scrape**, không phải thời gian chờ của truy vấn PromQL.
- Nhận biết lỗi DNS/TCP/TLS, HTTP 4xx/5xx, chuyển hướng, sai <code>metrics_path</code>, lỗi <code>Content-Type</code>, lỗi format và lỗi giới hạn ingestion.
- Đọc đúng <code>up</code>, <code>scrape_duration_seconds</code>, số samples, <code>Last Error</code> và API <code>/api/v1/targets</code>.
- Phân biệt **scrape thất bại** (<code>up=0</code>) với **target không tồn tại** trong tập scrape (không có series <code>up</code> tương ứng).
- Thực hành tái hiện bốn loại lỗi, dùng quy trình chẩn đoán và thiết kế cảnh báo tránh che giấu mất dữ liệu.

## 1. Một lần scrape đi qua những bước nào?

Prometheus chủ động lấy dữ liệu từ exporter/ứng dụng theo mô hình **pull**. Trong một scrape, Prometheus phải có target hợp lệ, kết nối được tới endpoint, nhận HTTP response phù hợp, nhận diện protocol, parse các mẫu rồi xử lý nhãn và lưu dữ liệu.

~~~mermaid
flowchart TD
    A["Service discovery / static target"] --> B["Target relabeling"]
    B --> C{"Target còn được giữ?"}
    C -->|"Không"| X["Không scrape; có thể không có up"]
    C -->|"Có"| D["HTTP request trong scrape_timeout"]
    D --> E{"DNS/TCP/TLS + HTTP + body hợp lệ?"}
    E -->|"Không"| F["Scrape thất bại: up = 0<br/>Xem Last Error"]
    E -->|"Có"| G["Parse protocol và validate samples"]
    G --> H{"Dữ liệu/giới hạn hợp lệ?"}
    H -->|"Không"| F
    H -->|"Có"| I["Metric relabeling + ingest TSDB<br/>up = 1"]
    I --> J["PromQL / Rules / Grafana"]
~~~

Sơ đồ đơn giản hóa một số bước nội bộ. Điều cần nhớ là **đọc được một URL không đủ để coi scrape thành công**: response phải phù hợp với định dạng metrics được Prometheus hỗ trợ, thỏa giới hạn và được xử lý thành công.

### Những loại lỗi nằm ở đâu?

| Giai đoạn | Triệu chứng điển hình | Bằng chứng quan sát |
|---|---|---|
| Discovery và target relabeling | Không thấy target | Service Discovery, Targets, cấu hình <code>relabel_configs</code> |
| Phân giải tên và kết nối | <code>no such host</code>, <code>connection refused</code> | Last Error, DNS, listener, firewall |
| Giới hạn thời gian | <code>context deadline exceeded</code> | Last Error, <code>scrape_duration_seconds</code>, <code>scrape_timeout</code> |
| HTTP response | 404, 401/403, 500, chuyển hướng đến trang đăng nhập | Last Error, response status/headers |
| Protocol và body | Thiếu <code>Content-Type</code>, sai kiểu dữ liệu, line exposition không hợp lệ | Last Error, <code>curl -i</code>, <code>promtool check metrics</code> |
| Kiểm tra giới hạn | Vượt <code>sample_limit</code>, <code>body_size_limit</code>, <code>label_limit</code> | Last Error, số sample, cấu hình giới hạn |
| Sau scrape | <code>up=1</code> nhưng không thấy metric mong đợi | Nội dung exporter, <code>metric_relabel_configs</code>, nhãn query |

Không sửa một lỗi parse bằng cách mở firewall; không sửa timeout bằng cách đổi tên metric. Phải xác định **bước đầu tiên trong pipeline bị hỏng**.

## 2. Scrape interval và scrape timeout: hai thông số khác nhau

<code>scrape_interval</code> là chu kỳ Prometheus **lên lịch thu thập** target. <code>scrape_timeout</code> là giới hạn thời gian dành cho **một lần scrape**. Một ví dụ:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets: ["api:8080"]

  - job_name: slow-exporter
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["slow-exporter:9100"]
~~~

Ở job <code>api</code>, Prometheus dự định lấy mẫu mỗi **15 giây**; mỗi lần lấy mẫu có tối đa **5 giây**. Job <code>slow-exporter</code> ghi đè thành chu kỳ **30 giây**, timeout **10 giây**. Thông số toàn cục là mặc định khi job không định nghĩa riêng.

**Ràng buộc cấu hình:** <code>scrape_timeout</code> **không được lớn hơn** <code>scrape_interval</code>. Ví dụ <code>scrape_interval: 5s</code> và <code>scrape_timeout: 10s</code> là cấu hình không hợp lệ, phải được phát hiện bằng <code>promtool check config</code> trước reload.

### Minh họa một chu kỳ 15 giây

~~~text
Thời điểm kế hoạch scrape:  t=0s       t=15s      t=30s      t=45s
Scrape kết thúc trong:      0.12s       0.25s       5s!        0.14s
Trạng thái (nếu timeout=5s):  UP          UP         DOWN         UP
~~~

Nếu exporter chờ database 8 giây mới trả metrics, Prometheus sẽ hết hạn sau khoảng 5 giây cho lần scrape tương ứng. Việc đổi timeout lên 10 giây có thể làm thất bại ít hơn **nhưng chưa giải quyết được exporter quá chậm**, đồng thời giữ nhiều kết nối/công việc scrape lâu hơn.

<code>evaluation_interval</code> điều khiển chu kỳ đánh giá recording/alerting rules, **không phải** thời gian chờ scrape. Tương tự, <code>query.timeout</code> của Prometheus điều khiển truy vấn PromQL; không được dùng làm lời giải cho timeout khi HTTP scrape.

### Nên chọn timeout bao nhiêu?

Không có giá trị phù hợp cho mọi hệ thống. Một quy trình thực tế:

1. Xem thời gian lấy mẫu trong điều kiện bình thường và khi tải cao bằng <code>scrape_duration_seconds</code>.
2. Xác định SLO về độ trễ thu thập và tầm quan trọng của exporter; với exporter thuần đọc counters trong bộ nhớ, độ trễ thường nên thấp.
3. Để khoảng đệm phù hợp cho biến động mạng/CPU nhưng đảm bảo <code>scrape_timeout</code> không vượt <code>scrape_interval</code>.
4. Tối ưu exporter chậm, giảm khối lượng metrics, tránh làm công việc I/O nặng hoặc truy vấn database đồng bộ trên đường <code>/metrics</code>.
5. Sau thay đổi, kiểm tra tỷ lệ <code>up</code>, phân phối scrape duration và tài nguyên của chính Prometheus.

**Tăng timeout là quyết định về độ tin cậy và chi phí, không phải “bật chế độ sửa lỗi”.** Với exporter chậm do treo, timeout dài chỉ khiến phát hiện lỗi chậm hơn.

## 3. Lần scrape thất bại thể hiện thế nào trong <code>up</code>?

Prometheus tự tạo một số chuỗi theo từng target:

~~~promql
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}
scrape_samples_post_metric_relabeling{job="api"}
scrape_series_added{job="api"}
~~~

Ý nghĩa cốt lõi:

| Metric | Mô tả | Cẩn trọng khi đọc |
|---|---|---|
| <code>up</code> | <code>1</code> nếu lần scrape gần nhất thành công; <code>0</code> nếu thất bại | Không đồng nghĩa với healthcheck nghiệp vụ ứng dụng |
| <code>scrape_duration_seconds</code> | Thời gian một lần scrape, giây | Cần xem cùng timeout; một lần nhanh vẫn có thể parse lỗi |
| <code>scrape_samples_scraped</code> | Số mẫu lấy từ target trước metric relabeling | Không phải số request của dịch vụ |
| <code>scrape_samples_post_metric_relabeling</code> | Số mẫu còn lại sau metric relabeling | Có thể nhỏ hơn nhiều vì filter |
| <code>scrape_series_added</code> | Số series mới ước lượng trong scrape | Hữu ích theo dõi churn, không phải tổng series hệ thống |

Ví dụ:

~~~text
up{job="api",instance="api-1:8080"} 1
up{job="api",instance="api-2:8080"} 0
~~~

Điều này chỉ nói rằng Prometheus scrape API instance 1 thành công và instance 2 thất bại trong lần gần nhất. Instance 2 **vẫn có thể trả lời request ứng dụng** trên một đường dẫn/cổng khác; ngược lại, instance 1 có <code>up=1</code> nhưng API nghiệp vụ vẫn có thể trả lỗi 5xx.

### <code>up=0</code> khác với không có <code>up</code>

| Hiện tượng | Cách hiểu thường gặp |
|---|---|
| <code>up{job="api",instance="api-2:8080"} == 0</code> | Target hiện được cấu hình, lần scrape thất bại |
| Query trả về rỗng cho target | Target không tồn tại trong tập hiện hành, bị relabel drop, bị gắn nhãn khác, vừa được thêm chưa scrape, hoặc series đã stale |
| Một metric nghiệp vụ mất khỏi instant query | Có thể exporter không còn xuất metric, scrape lỗi dẫn đến mẫu cũ stale, hoặc query lọc sai nhãn |
| Range query vẫn thấy mẫu cũ | Cửa sổ thời gian còn chứa các mẫu lịch sử trước sự cố; **không chứng minh đang scrape thành công** |

Prometheus xử lý staleness của chuỗi thời gian khi một series ngừng xuất hiện hoặc scrape thất bại. Vì vậy, sau lỗi scrape bạn có thể thấy **<code>up=0</code> nhưng metric nghiệp vụ trong instant query biến mất**; trong biểu đồ theo khoảng thời gian, các điểm cũ vẫn có thể nằm trong cửa sổ. Không hiểu dữ liệu mất là giá trị thực bằng 0.

Khi target bị **drop trong target relabeling**, Prometheus không tiến hành scrape target đó; sẽ không có một chuỗi <code>up=0</code> hiện hành đại diện cho target bị loại. Muốn chẩn đoán, cần xem **Service Discovery** và quy tắc relabeling, không chỉ <code>up</code>.

## 4. Điểm bắt đầu chẩn đoán: trang Targets và HTTP API

Trên Prometheus, mở **Status → Targets** (hoặc đường dẫn <code>/targets</code>, tùy phiên bản UI). Với mỗi target, xem:

- **Endpoint / Scrape URL:** Prometheus đang gửi request tới địa chỉ, cổng, scheme và path nào?
- **State / Health:** target hiện UP hay DOWN?
- **Last Scrape:** lần thu thập gần nhất diễn ra khi nào?
- **Last Scrape Duration:** lần scrape mất bao lâu?
- **Last Error:** lỗi cụ thể đã gặp ở đâu?
- **Labels:** tập nhãn sau relabeling; xác định đúng job, environment, instance hay chưa.

Nếu cần lấy dữ liệu máy đọc được, dùng API:

~~~bash
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

Response có <code>data.activeTargets</code>; từng phần tử có các trường như <code>labels</code>, <code>discoveredLabels</code>, <code>scrapeUrl</code>, <code>lastError</code>, <code>lastScrape</code>, <code>lastScrapeDuration</code>, <code>health</code>, và thông số interval/timeout nếu server hỗ trợ. Đây là **trạng thái mà Prometheus đang quan sát**, không phải trạng thái đo từ máy của người vận hành.

Ví dụ dùng <code>jq</code> khi công cụ này có sẵn:

~~~bash
curl -fsS 'http://localhost:9090/api/v1/targets?state=active' |
  jq '.data.activeTargets[] | {
    job: .labels.job,
    instance: .labels.instance,
    health,
    scrapeUrl,
    lastError,
    lastScrapeDuration
  }'
~~~

Nếu API hiển thị URL là <code>http://localhost:9100/metrics</code> nhưng Prometheus chạy trong container khác exporter, hãy kiểm tra network namespace và dùng DNS service name/địa chỉ hợp lệ của **Prometheus container**. Việc mở URL trên laptop không đủ để xác minh kết nối từ container.

**Ưu tiên Last Error hơn suy đoán.** Một target DOWN do DNS, HTTP 404 và lỗi parse đều có <code>up=0</code>, nhưng nguyên nhân và cách xử lý không giống nhau.

## 5. Nhóm lỗi A — quá thời gian chờ (timeout)

Một lỗi điển hình:

~~~text
Get "http://api:8080/metrics": context deadline exceeded
~~~

Thông báo phản ánh thời hạn cho scrape đã hết, có thể bao gồm thời gian phân giải DNS, kết nối, TLS handshake, chờ headers hoặc đọc response body. Không tự kết luận “mạng chậm” chỉ từ cụm <code>deadline exceeded</code>; exporter cũng có thể chậm tính metrics, thiếu CPU, gặp lock hoặc trả response quá lớn.

### Các nguyên nhân cần phân biệt

| Nhóm nguyên nhân | Ví dụ | Cách kiểm chứng |
|---|---|---|
| Exporter chậm | <code>/metrics</code> chờ SQL query, API bên thứ ba hoặc lock | Đo duration tại exporter, profiler/log, so cùng mốc thời gian |
| Mạng không đáp ứng | Kết nối đi qua proxy, firewall hoặc gateway bị treo | Thử TCP/HTTP từ cùng network namespace với Prometheus |
| Tải quá cao | CPU/RAM của exporter hoặc host quá tải, nhiều target scrape đồng thời | Hệ thống metrics, CPU throttling, queue, số target |
| Payload quá lớn | Hàng trăm nghìn series, histogram/cardinality tăng mạnh | Kích thước body, <code>scrape_samples_scraped</code>, số nhãn |
| Timeout quá chặt | Scrape bình thường sát ngưỡng ở giờ cao điểm | So duration và timeout, phân tích p95/p99 trong khoảng dài |

**Không** tăng <code>scrape_timeout</code> lên 30 giây trong khi <code>scrape_interval</code> vẫn 15 giây; cấu hình sẽ không hợp lệ. Đừng tăng timeout trước khi xem một lần scrape chậm do phần nào và mức tăng có ảnh hưởng tới tải hệ thống không.

### PromQL phát hiện scrape gần ngưỡng

Với cấu hình minh họa <code>scrape_timeout: 5s</code>:

~~~promql
# Thời gian scrape gần nhất của các target trong job api.
scrape_duration_seconds{job="api"}

# Target có duration của lần scrape gần nhất trên 4 giây
# (giá trị này có thể bao gồm cả một lần scrape thất bại).
scrape_duration_seconds{job="api"} > 4
~~~

Nếu bật <code>extra_scrape_metrics: true</code> trên phiên bản hỗ trợ, Prometheus còn có thể xuất <code>scrape_timeout_seconds</code> để tính tỷ số:

~~~promql
# Chỉ có ý nghĩa khi scrape_timeout_seconds tồn tại và lớn hơn 0.
scrape_duration_seconds{job="api"}
/
scrape_timeout_seconds{job="api"}
~~~

Tỷ lệ 0,9 nghĩa là scrape đang dùng khoảng 90% ngân sách. Tuy nhiên, duration sát timeout chỉ là **dấu hiệu**, còn <code>up</code> và Last Error mới giúp biết scrape có thất bại không. Các metric mở rộng và cách bật có thể thay đổi theo phiên bản; cần đối chiếu cấu hình Prometheus hiện chạy.

## 6. Nhóm lỗi B — HTTP status không phù hợp

Một target có thể kết nối TCP thành công nhưng vẫn thất bại vì HTTP response không phải response metrics được chấp nhận.

| HTTP status / hiện tượng | Lý do thường gặp | Hướng xử lý |
|---|---|---|
| <code>404 Not Found</code> | Sai <code>metrics_path</code>; ứng dụng không expose metrics | Kiểm tra path thực, port và ingress |
| <code>401 Unauthorized</code> | Chưa gửi credential hoặc credential sai | Cấu hình authentication theo chuẩn bảo mật |
| <code>403 Forbidden</code> | Identity đúng nhưng thiếu quyền, policy chặn | Kiểm tra authorization, mTLS, allowlist |
| <code>500 Internal Server Error</code> | Exporter/app lỗi khi tạo payload | Đọc log ứng dụng, sửa handler hoặc dependency |
| <code>502/503/504</code> | Reverse proxy/ingress/upstream không khỏe hoặc timeout | Xác minh upstream, proxy timeout, DNS, route |
| <code>301/302</code> rồi trả HTML | Redirect tới login, homepage hoặc HTTPS sai thiết lập | Kiểm tra <code>Location</code>, redirects, auth và protocol |
| <code>200 OK</code> nhưng HTML | Endpoint trả trang web, không phải exposition | Kiểm tra response headers/body; sửa path/proxy |

**Cấu hình mặc định** có <code>metrics_path: /metrics</code> và <code>scheme: http</code>, trừ khi ghi đè. Ví dụ exporter thực sự phục vụ <code>/internal/prometheus</code>:

~~~yaml
scrape_configs:
  - job_name: app-metrics
    scheme: https
    metrics_path: /internal/prometheus
    scrape_interval: 15s
    scrape_timeout: 5s
    static_configs:
      - targets: ["api.internal.example:8443"]
~~~

Đây là ví dụ tên miền nội bộ minh họa, không phải endpoint có thể kết nối sẵn. Với HTTPS, TLS phải được cấu hình bằng chứng chỉ tin cậy, và nếu endpoint cần xác thực thì thêm <code>authorization</code>/<code>basic_auth</code> hoặc thiết lập tương ứng. Không tắt kiểm tra chứng chỉ một cách bừa bãi để sửa lỗi scrape.

### Phân biệt lỗi kết nối và HTTP status

- <code>connection refused</code>: thường chưa thiết lập được TCP connection tới port có listener.
- <code>no such host</code>: thất bại DNS từ nơi Prometheus chạy.
- <code>server returned HTTP status 404</code>: HTTP server **đã trả response**; vấn đề thường là path/route.
- <code>context deadline exceeded</code>: toàn bộ công việc scrape vượt timeout; chưa xác định chính xác tầng nào.

Việc phân loại này giảm nguy cơ làm sai khi “mở toàn bộ firewall” vì một lỗi 404 hoặc “đổi port” khi thực tế thiếu token.

## 7. Nhóm lỗi C — Content-Type và định dạng exposition không hợp lệ

Một endpoint không trở thành exporter chỉ vì trả **HTTP 200**. Prometheus cần nhận dữ liệu thuộc các **exposition protocols** mà nó hỗ trợ và có header phù hợp. Khi đọc payload dạng text, cú pháp và kiểu dữ liệu cũng phải đúng.

### 7.1. Ví dụ Prometheus text format hợp lệ

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4

# HELP demo_jobs_total Total completed jobs.
# TYPE demo_jobs_total counter
demo_jobs_total{result="success"} 10
demo_jobs_total{result="failure"} 2
~~~

Đây là **minh họa response**, không phải wire trace đầy đủ. Dạng text exposition thực tế sử dụng dòng riêng cho từng sample, newline kết thúc và thường kèm <code># HELP</code>, <code># TYPE</code>. Ví dụ trên chứa hai series riêng biệt bởi nhãn <code>result</code>.

Nếu exporter phát nội dung dạng này nhưng web server lại gửi <code>Content-Type: text/html</code>, Prometheus có thể từ chối format, dù phần thân nhìn bằng mắt giống metrics.

### 7.2. Một số lỗi body thường gặp

~~~text
# LỖI: giá trị không phải số.
demo_jobs_total ten

# LỖI: phần nhãn không có dấu ngoặc kép hợp lệ.
demo_jobs_total{result=success} 10

# LỖI: hai sample có cùng tên và cùng nhãn trong một exposition.
demo_jobs_total{result="success"} 10
demo_jobs_total{result="success"} 11
~~~

Các dòng trên là **trường hợp riêng để phân tích**, không ghép vào một exporter production. Parser và validator có thể báo lỗi cú pháp, dữ liệu trùng series hoặc vi phạm quy tắc định dạng. Với metric type Histogram/Summary còn phải giữ cấu trúc bucket/count/sum đúng quy ước. Nên dùng client library chính thức thay vì tự ghép text khi không có yêu cầu đặc biệt.

Một số lỗi chỉ nhìn body rất khó phát hiện: thiếu newline ở cuối payload theo format, text encoding không hợp lệ, HELP/TYPE xuất sai thứ tự, nhãn trùng nhau, giá trị timestamp không đúng hoặc trường hợp OpenMetrics text thiếu marker <code># EOF</code>. Nên kiểm tra bằng exporter/client library và công cụ hỗ trợ format thay vì chỉ nhìn vài dòng đầu.

### 7.3. Khác biệt quan trọng từ Prometheus 3.0

Theo tài liệu migration chính thức, từ **Prometheus 3.0**, scrape target phải trả header <code>Content-Type</code> hợp lệ cho định dạng metrics. Trong một số phiên bản Prometheus 2.x, thiếu hoặc không nhận diện được header có thể được fallback mặc định sang Prometheus text format; Prometheus 3.x mặc định **thất bại scrape** trong tình huống đó. Vì vậy, sau khi nâng cấp Prometheus, exporter tự viết hoặc reverse proxy làm mất header có thể đồng loạt chuyển sang DOWN dù HTTP 200.

Hướng sửa ưu tiên:

1. Kiểm tra đúng response headers **từ đường đi của Prometheus**.
2. Sửa exporter/reverse proxy để xuất đúng <code>Content-Type</code>, ví dụ <code>text/plain; version=0.0.4</code> khi body thực sự là Prometheus text 0.0.4.
3. Nếu không thể sửa ngay exporter cũ, ở phiên bản hỗ trợ có thể khai báo <code>fallback_scrape_protocol</code> **có chủ đích** cho job tương ứng sau khi xác nhận body thực sự đúng định dạng.
4. Kiểm tra lại <code>up</code>, Last Error và số samples sau triển khai.

Ví dụ tương thích **chỉ dành cho một exporter cũ đã xác thực body là text 0.0.4**:

~~~yaml
scrape_configs:
  - job_name: legacy-exporter
    scrape_interval: 30s
    scrape_timeout: 5s
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["legacy-exporter:9100"]
~~~

<code>fallback_scrape_protocol</code> chỉ giải quyết trường hợp thiếu/không hợp lệ/không nhận diện được <code>Content-Type</code> khi phải chọn protocol; **không biến HTML, giá trị không phải số hoặc các sample bị lỗi thành dữ liệu hợp lệ**. Nếu server trả về một <code>Content-Type</code> hợp lệ nhưng nội dung body không tuân thủ protocol đó, vấn đề vẫn thuộc exporter hoặc proxy.

Prometheus và client library có thể thương lượng giữa Prometheus text, OpenMetrics text và protobuf tùy phiên bản, tính năng và cấu hình <code>scrape_protocols</code>. Đừng ép một protocol tùy tiện hoặc gắn header một kiểu cho body kiểu khác.

## 8. Nhóm lỗi D — vượt giới hạn bảo vệ ingestion

Ngoài timeout và parser, Prometheus còn có những **giới hạn mỗi lần scrape** nhằm bảo vệ TSDB và cardinality. Cấu hình có thể dùng:

~~~yaml
scrape_configs:
  - job_name: api-limited
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    body_size_limit: 10MB
    label_limit: 30
    static_configs:
      - targets: ["api:8080"]
~~~

Các thông số:

| Giới hạn | Ý nghĩa tổng quát | Khi vượt giới hạn |
|---|---|---|
| <code>sample_limit</code> | Số sample tối đa chấp nhận sau metric relabeling | Cả scrape được coi là failed |
| <code>body_size_limit</code> | Dung lượng tối đa response body **sau giải nén** | Scrape bị coi là failed |
| <code>label_limit</code> | Số label tối đa trên một sample sau metric relabeling | Scrape bị coi là failed |
| <code>label_name_length_limit</code> | Độ dài tên label tối đa, theo bytes | Scrape bị coi là failed nếu vi phạm |
| <code>label_value_length_limit</code> | Độ dài giá trị label tối đa, theo bytes | Scrape bị coi là failed nếu vi phạm |

Mặc định, nhiều giới hạn trên là <code>0</code> (không giới hạn), nhưng giá trị cụ thể phụ thuộc cấu hình và phiên bản. Những giới hạn này không phải công cụ “làm sạch mọi dữ liệu xấu”; khi chạm giới hạn, <code>up</code> có thể chuyển thành 0, khiến dashboard mất dữ liệu thay vì chỉ loại vài sample.

Nếu exporter bỗng xuất thêm nhiều nhãn động như <code>request_id</code>, hãy sửa instrumentation và giới hạn cardinality tận nguồn. Tự tăng <code>sample_limit</code> không giải quyết chi phí bộ nhớ, TSDB và thời gian scrape.

### Vì sao <code>up=0</code> dù response hợp lệ?

Một response HTTP 200 với text metrics đúng cú pháp vẫn có thể chứa **quá nhiều samples** hoặc label vượt giới hạn. Khi đó phải xem Last Error và cấu hình giới hạn, không chỉ kiểm tra HTTP. Nếu <code>scrape_samples_scraped</code> hay <code>scrape_samples_post_metric_relabeling</code> có giá trị bất thường, nên đối chiếu thời điểm phát hành exporter và những thay đổi nhãn.

## 9. Thực hành: tạo exporter mô phỏng bốn tình huống scrape

Lab sau chỉ chạy trong môi trường thử nghiệm; **không dùng endpoint lỗi để làm target production**. Giả định có Python 3.7+ trên cùng máy với tiến trình Prometheus và cổng TCP 8000 chưa bị chiếm. Nếu Prometheus chạy trong Docker, <code>localhost:8000</code> bên trong container **không phải** Python server trên host: cần sửa targets thành DNS/địa chỉ host có thể truy cập và kiểm tra bind/firewall.

### 9.1. Tạo một HTTP server giả lập

Lưu ví dụ dưới đây thành <code>demo_exporter.py</code> **trong thư mục lab riêng của bạn**. Không tạo file này trong module của bài học; nó chỉ là ví dụ người học tự thực hành.

~~~python
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class DemoHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            # Lớn hơn scrape_timeout: 2s trong Prometheus.
            time.sleep(4)
            payload = b"demo_requests_total 3\n"
            status = 200
            content_type = "text/plain; version=0.0.4"
        elif self.path == "/http500":
            payload = b"simulated exporter error\n"
            status = 500
            content_type = "text/plain; charset=utf-8"
        elif self.path == "/invalid":
            payload = b"demo_requests_total not_a_number\n"
            status = 200
            content_type = "text/plain; version=0.0.4"
        elif self.path == "/no-content-type":
            payload = b"demo_requests_total 3\n"
            status = 200
            content_type = None
        elif self.path == "/metrics":
            payload = (
                b"# HELP demo_requests_total Simulated total requests.\n"
                b"# TYPE demo_requests_total counter\n"
                b"demo_requests_total 3\n"
            )
            status = 200
            content_type = "text/plain; version=0.0.4"
        else:
            payload = b"not found\n"
            status = 404
            content_type = "text/plain; charset=utf-8"

        try:
            self.send_response(status)
            if content_type is not None:
                self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            # Prometheus có thể đóng kết nối sau khi hết timeout.
            pass


if __name__ == "__main__":
    # Chỉ bind loopback để tránh phơi bày lab cho mạng bên ngoài.
    ThreadingHTTPServer(("127.0.0.1", 8000), DemoHandler).serve_forever()
~~~

Chạy:

~~~bash
python3 demo_exporter.py
~~~

Trên máy có Python là lệnh <code>python</code> thay vì <code>python3</code>, sử dụng lệnh tương ứng. Tiến trình là HTTP server chạy liên tục; dừng bằng Ctrl+C sau bài tập. Vì server chỉ bind <code>127.0.0.1</code>, Prometheus trong **container bridge khác** không thể trực tiếp kết nối tới nó chỉ bằng tên host gateway; khi lab theo kiểu container phải tổ chức lại networking phù hợp, không tùy tiện mở mạng máy chủ.

Các path có ý nghĩa:

| Path | Response minh họa | Kỳ vọng scrape |
|---|---|---|
| <code>/metrics</code> | HTTP 200, text format hợp lệ | <code>up=1</code> |
| <code>/slow</code> | Sau 4 giây mới trả, vượt timeout 2 giây | <code>up=0</code>, timeout |
| <code>/http500</code> | HTTP 500 | <code>up=0</code>, HTTP status lỗi |
| <code>/invalid</code> | HTTP 200, giá trị text không parse được | <code>up=0</code>, lỗi parse |
| <code>/no-content-type</code> | HTTP 200, body hợp lệ nhưng thiếu header | Prometheus 3.x mặc định failed nếu không có fallback |
| <code>/missing</code> | HTTP 404 | <code>up=0</code>, path không tồn tại |

### 9.2. Cấu hình Prometheus để scrape nhiều path

Để mỗi tình huống hiển thị thành một job riêng, cấu hình lab có thể là:

~~~yaml
global:
  scrape_interval: 10s
  scrape_timeout: 2s

scrape_configs:
  - job_name: demo-ok
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-timeout
    metrics_path: /slow
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-http500
    metrics_path: /http500
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-invalid
    metrics_path: /invalid
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-content-type
    metrics_path: /no-content-type
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-http404
    metrics_path: /missing
    static_configs:
      - targets: ["127.0.0.1:8000"]
~~~

Ở lab, các job đều có cùng địa chỉ instance nhưng **nhãn <code>job</code> khác nhau**, nên không va chạm danh tính series. Không gộp toàn bộ những path lỗi vào một job duy nhất rồi mong mỗi path có scrape status riêng; mỗi <code>scrape_config</code> có một <code>metrics_path</code> mặc định cho target của job đó (trừ khi áp dụng relabeling có chủ đích).

Trước khi reload:

~~~bash
promtool check config prometheus.yml
~~~

Sau đó reload theo phương thức được phép trên môi trường của bạn, ví dụ gửi SIGHUP tới tiến trình hoặc POST <code>/-/reload</code> **chỉ khi** đã bật <code>--web.enable-lifecycle</code>. Không bật endpoint quản trị này ra mạng công cộng chỉ để chạy lab.

### 9.3. Quan sát kết quả bằng PromQL và Targets

~~~promql
up{job=~"demo-.+"}
scrape_duration_seconds{job=~"demo-.+"}
scrape_samples_scraped{job=~"demo-.+"}
~~~

Với Prometheus 3.x mặc định, kết quả dự kiến sau khi các lần scrape chạy xong:

~~~text
demo-ok            -> up = 1
demo-timeout       -> up = 0
demo-http500       -> up = 0
demo-invalid       -> up = 0
demo-content-type  -> up = 0 (nếu không cấu hình fallback)
demo-http404       -> up = 0
~~~

Đối chiếu **Last Error từng job** để chứng minh vì sao thất bại. Với <code>/slow</code>, thời gian đo có thể gần ngưỡng 2 giây. Với <code>/invalid</code>, HTTP 200 vẫn trả <code>up=0</code>. Với <code>/no-content-type</code>, kết quả phụ thuộc phiên bản Prometheus và cài đặt fallback; đây chính là tình huống cần kiểm chứng khi nâng cấp.

**Không dùng lab này trên một Prometheus đang giám sát production**: tạo target lỗi liên tục có thể gây noise trong alerts và chiếm tài nguyên scrape.

## 10. Kiểm tra exporter bằng curl và promtool

### 10.1. Đọc status, headers và payload

Trên host chạy Python lab:

~~~bash
# Hiển thị cả HTTP status/headers và response body.
curl -i http://127.0.0.1:8000/metrics

# Thấy status 500.
curl -i http://127.0.0.1:8000/http500

# Status 200 nhưng payload metrics không parse được.
curl -i http://127.0.0.1:8000/invalid

# Status 200 nhưng thiếu Content-Type.
curl -i http://127.0.0.1:8000/no-content-type

# Hủy request sau 2 giây để mô phỏng timeout phía client.
curl -v --max-time 2 http://127.0.0.1:8000/slow
~~~

**Lưu ý:** <code>curl</code> ở laptop kiểm tra góc nhìn laptop. Nếu Prometheus ở container/Kubernetes, kiểm tra từ **cùng mạng và DNS với Prometheus**; lỗi scrape thường do namespace mạng, TLS hoặc policy, không lộ ra khi chạy curl trên host.

Trên Windows PowerShell, <code>curl</code> có thể được ánh xạ thành lệnh khác; dùng <code>curl.exe</code> để chạy đúng binary curl.

### 10.2. Lint Prometheus exposition

~~~bash
# Lint metric text đúng định dạng.
curl -fsS http://127.0.0.1:8000/metrics | promtool check metrics

# Đây là mẫu cố ý sai để đối chiếu lỗi parser/linter.
curl -fsS http://127.0.0.1:8000/invalid | promtool check metrics
~~~

<code>promtool check metrics</code> đọc text exposition từ **stdin** và kiểm tra/lint. Trong một số trường hợp, công cụ phát hiện lỗi định dạng hoặc cảnh báo về quy ước đặt tên. Tuy vậy, nó **không thay thế kiểm tra HTTP status, TLS, Content-Type, quyền truy cập và phiên bản protocol đang được thương lượng**, bởi pipeline phía trên đã bỏ HTTP headers. Kết quả kiểm tra một body text trên máy bạn không bảo đảm Prometheus scrape đường mạng production thành công.

Một exporter viết bằng client library chuẩn thường tự thiết lập nội dung, HELP/TYPE và Content-Type đúng; đây là lý do nên ưu tiên thư viện hơn tự nối text metrics.

## 11. Chẩn đoán có thứ tự: một runbook 10 bước

Khi alert báo target DOWN, thực hiện theo thứ tự để tránh sửa sai nguyên nhân:

1. **Xác định đúng Prometheus và job.** Query <code>up{job="..."}</code>; tìm đúng <code>instance</code> và environment. Hệ thống có thể có nhiều Prometheus replica hoặc datasource Grafana.
2. **Target có tồn tại không?** Nếu không thấy ở Targets, kiểm tra cấu hình đang load, discovery và <code>relabel_configs</code>. Đừng gọi đó là timeout nếu target chưa được scrape.
3. **Đọc Last Error, Last Scrape, Scrape URL và duration.** Phân nhóm lỗi DNS/TCP/TLS, timeout, HTTP, parse hoặc ingestion limits.
4. **Kiểm tra network từ phía Prometheus.** DNS service name, listener, cổng, đường đi qua proxy/ingress, firewall, network policy; phân biệt host và container <code>localhost</code>.
5. **Đối chiếu HTTP request thực tế.** Kiểm tra scheme, path, status, redirect, auth, TLS và Content-Type bằng công cụ có quyền truy cập tương đương.
6. **Nếu timeout:** đo exporter response latency, CPU, I/O, kích thước body; so <code>scrape_duration_seconds</code> và timeout, xem lịch sử chậm có tương quan với deploy.
7. **Nếu parse/protocol:** kiểm tra body, HELP/TYPE, text/OpenMetrics/protobuf, header, format negotiation, thư viện exporter; kiểm tra tương thích Prometheus 2.x/3.x.
8. **Nếu vượt giới hạn:** kiểm tra sample/label/body limits và thay đổi cardinality; sửa nguồn dữ liệu thay vì tăng quota vô hạn.
9. **Kiểm tra áp dụng cấu hình:** chạy <code>promtool check config</code>; xác minh lần reload, API <code>/api/v1/status/config</code> và target/nhãn sau relabeling.
10. **Chứng minh hồi phục:** <code>up=1</code> ổn định qua nhiều scrape, duration có headroom, metrics nghiệp vụ xuất hiện với nhãn đúng, alert trở lại bình thường và dashboard có dữ liệu mới.

Một checklist rút gọn:

| Quan sát | Ưu tiên điều tra | Không nên làm ngay |
|---|---|---|
| <code>up=0</code> với deadline exceeded | Latency exporter/mạng và timeout | Tăng timeout vô hạn |
| HTTP 404 | <code>metrics_path</code>, port, route | Mở firewall |
| HTTP 401/403 | Credential, authorization, identity | Tắt auth |
| HTTP 200 nhưng parse error | Content-Type, body, exposition protocol | Chỉ sửa query PromQL |
| Too many samples/labels/body | Cardinality và các ingestion limits | Tăng giới hạn không có điều tra |
| Không có <code>up</code> cho target | Discovery, relabeling, sai nhãn/job | Gán lỗi HTTP cho target chưa scrape |
| <code>up=1</code> nhưng metric không có | Exporter và metric relabeling, nhãn query | Báo scrape thất bại |

## 12. Phân biệt scrape lỗi với metric bị lọc sau scrape

Hai loại relabeling thường gây nhầm:

| Giai đoạn | Cấu hình | Tác động |
|---|---|---|
| **Trước scrape** | <code>relabel_configs</code> | Có thể giữ/bỏ target hoặc sửa địa chỉ/nhãn target; target bị drop không tạo series <code>up</code> hiện hành |
| **Sau lấy samples, trước ingestion** | <code>metric_relabel_configs</code> | Có thể lọc hoặc sửa nhãn metrics từ exporter; không dùng để sửa tình trạng DNS/HTTP scrape và không áp dụng cho các series scrape tự sinh như <code>up</code> |

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

Khi đó <code>up{job="api"}=1</code> nhưng nhóm <code>debug_*</code> bị loại trước khi ghi TSDB; **đó không phải scrape thất bại**. Kiểm tra <code>scrape_samples_scraped</code> và <code>scrape_samples_post_metric_relabeling</code> để thấy có sample bị lọc.

Ngược lại, nếu cấu hình có quy tắc target relabeling <code>action: drop</code> làm biến mất toàn bộ target, có thể không có <code>up</code> cho job; phải kiểm tra Status → Service Discovery và quy tắc target.

## 13. Thiết kế cảnh báo khi scrape không thành công

Alert cần phát hiện **scrape lỗi kéo dài** mà tránh nhiễu từ một lần lỗi ngắn hạn. Ví dụ:

~~~yaml
groups:
  - name: prometheus-scrapes
    rules:
      - alert: TargetScrapeFailed
        expr: up{job="api",environment="prod"} == 0
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được {{ $labels.instance }}"
          description: "Job {{ $labels.job }} tại {{ $labels.environment }} DOWN liên tục."

      - alert: ApiJobMissing
        expr: absent(up{job="api",environment="prod"})
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Không có target hiện hành cho job api/prod"
~~~

Chú ý hai alert khác nhau:

- <code>TargetScrapeFailed</code> chỉ chạy khi có <code>up=0</code>; nếu target biến mất hoàn toàn, alert này không tự phát hiện.
- <code>ApiJobMissing</code> kiểm tra **không tồn tại bất kỳ up series** nào khớp bộ lọc. Nó không thay thế kiểm tra từng instance: nếu 1 trong 10 replica biến mất nhưng còn 9 replica, biểu thức <code>absent()</code> vẫn không firing. Cần số replica mong đợi từ inventory/discovery để phát hiện mất một phần.

Với cấu hình Prometheus tự theo dõi chính nó, **khi Prometheus hoàn toàn không hoạt động** thì alerting rules tại chính Prometheus cũng không được đánh giá. Vì vậy production nên có lớp giám sát độc lập, ví dụ hệ thống khác theo dõi availability của Prometheus và đường gửi alert.

### Đọc tỷ lệ thành công theo khoảng

~~~promql
# Tỷ lệ scrape thành công trung bình của từng target trong 5 phút
# (trên các mẫu up hiện có, xấp xỉ khi chu kỳ scrape đều).
avg_over_time(up{job="api"}[5m])

# Có ít nhất một lần scrape thất bại trong 5 phút (trên chuỗi còn dữ liệu).
min_over_time(up{job="api"}[5m]) == 0
~~~

Nếu <code>avg_over_time(up[5m])</code> trả <code>0.9</code>, có thể hiểu khoảng 90% **mẫu up hiện có** là scrape thành công, không phải cam kết uptime ứng dụng bằng 90%. Khi target bị loại khỏi discovery, việc thiếu series phải được xử lý riêng, không được đánh đồng “không có mẫu” với “đạt 100%”.

### Những metric khác cần phối hợp

- <code>scrape_duration_seconds</code> cho thấy scrape dùng bao nhiêu thời gian.
- <code>scrape_samples_scraped</code> và <code>scrape_samples_post_metric_relabeling</code> cho thấy biến động số samples.
- <code>scrape_series_added</code> có thể báo hiệu churn/cardinality tăng.
- <code>prometheus_config_last_reload_successful</code> giúp phân biệt cấu hình mới không nạp được với target mới không scrape được.
- Alert về dịch vụ, ví dụ HTTP 5xx hoặc latency, cần đo từ metrics ứng dụng; <code>up</code> **không thay thế** những SLI đó.

## 14. Những sai lầm thường gặp khi khắc phục

1. **Thấy target DOWN thì sửa PromQL:** PromQL không khiến một exporter đang trả HTTP 500 bỗng scrape thành công. Phải sửa tầng HTTP/exporter.
2. **Tin HTTP 200 là đủ:** Prometheus còn kiểm tra Content-Type, protocol, format và ingestion limits.
3. **Chỉ kiểm tra <code>curl localhost</code> trên host:** nếu Prometheus chạy trong container, <code>localhost</code> có nghĩa khác.
4. **Coi timeout là thời gian đợi tới lần scrape kế tiếp:** đó là thời hạn cho **một lần** thu thập, không phải chu kỳ scrape.
5. **Đặt timeout lớn hơn interval:** Prometheus từ chối cấu hình không hợp lệ.
6. **Coi <code>up=0</code> là ứng dụng hoàn toàn chết:** ứng dụng có thể khỏe nhưng metrics endpoint hỏng, hoặc ngược lại.
7. **Coi không có series là số 0:** thiếu dữ liệu phải được nhận diện riêng, đặc biệt sau drop target hoặc staleness.
8. **Che lỗi Content-Type bằng fallback toàn cục:** chỉ sử dụng fallback có chủ đích khi đã biết exporter cũ thực sự xuất đúng body.
9. **Tăng sample_limit không giới hạn:** làm giảm mức bảo vệ trước cardinality và exporter phát nổ số sample.
10. **Chỉ sửa file nhưng không kiểm tra reload thành công:** cấu hình đang chạy có thể vẫn là phiên bản trước đó.

## 15. Bài tập tự đánh giá có đáp án gợi ý

**Bài 1 — Timeout hay HTTP lỗi?** Một target có <code>scrape_interval=15s</code>, <code>scrape_timeout=5s</code> và <code>Last Error: context deadline exceeded</code>. Trong lần kiểm tra độc lập, endpoint mất 8 giây mới trả HTTP 200. *Đáp án:* lần scrape có thể hết hạn trước khi đọc xong. Ưu tiên điều tra độ trễ exporter/mạng và khối lượng payload; chỉ tăng timeout nếu có căn cứ, đồng thời timeout không được lớn hơn interval.

**Bài 2 — HTTP 200 nhưng scrape DOWN?** Endpoint trả <code>200 OK</code>, <code>Content-Type: text/plain; version=0.0.4</code> nhưng body là <code>jobs_total broken</code>. *Đáp án:* HTTP thành công nhưng giá trị sample không phải số, parser thất bại; sửa exporter, kiểm tra bằng <code>promtool check metrics</code>.

**Bài 3 — Vì sao <code>up</code> biến mất?** Quy tắc <code>relabel_configs</code> dùng <code>action: drop</code> đối với toàn bộ target của job. *Đáp án:* Prometheus không scrape target bị drop, không có <code>up=0</code> cho target ấy; cần kiểm tra discovery và dùng <code>absent()</code> hoặc kiểm kê target theo nhu cầu.

**Bài 4 — Sau nâng cấp 3.x, exporter cũ DOWN.** <code>curl -i</code> thấy HTTP 200 và metrics text hợp lệ nhưng không có Content-Type. *Đáp án:* Prometheus 3.x yêu cầu Content-Type hợp lệ theo default; sửa exporter/proxy, hoặc dùng fallback_scrape_protocol được kiểm soát nếu chưa thể sửa ngay.

**Bài 5 — up=1 nhưng mất debug metric.** Cấu hình có <code>metric_relabel_configs</code> bỏ <code>debug_.*</code>. *Đáp án:* scrape có thể thành công, nhưng sample bị lọc trước TSDB; so sánh samples trước/sau metric relabeling và query đúng.

**Bài 6 — Sai khác giữa 404 và connection refused.** Exporter path sai trả 404; port sai không có listener báo connection refused. *Đáp án:* 404 cho biết đã tới một HTTP server nhưng tài nguyên không có; connection refused cho biết không tạo được TCP connection ở đích đã gọi.

**Bài 7 — Cảnh báo mất một instance.** Job có 3 target; một target bị loại khỏi discovery, 2 target còn <code>up=1</code>. <code>absent(up{job="api"})</code> có firing không? *Đáp án:* không, vì vẫn có <code>up</code> của 2 target. Cần kiểm tra số target thực tế so với expected inventory hoặc cơ chế quản lý replica.

## 16. Tài liệu tham khảo chính thức

- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>scrape_interval</code>, <code>scrape_timeout</code>, <code>metrics_path</code>, <code>scrape_protocols</code>, <code>fallback_scrape_protocol</code>, giới hạn samples/body/labels và relabeling.
- [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): ý nghĩa <code>up</code>, <code>scrape_duration_seconds</code> và các metric scrape khác.
- [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/targets</code>, <code>lastError</code>, <code>scrapeUrl</code> và metadata target.
- [Prometheus – Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): cấu trúc Prometheus text/OpenMetrics, HELP/TYPE, Content-Type, cú pháp sample.
- [Prometheus – 3.0 migration guide](https://prometheus.io/docs/prometheus/3.14/migration/): yêu cầu Content-Type chặt hơn từ Prometheus 3.0 và lựa chọn fallback.
- [Prometheus – promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): <code>check config</code>, <code>check metrics</code> và lint exporter.
- [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range query, lookback và tính staleness.

**Kết luận:** target DOWN là **kết quả**, không phải nguyên nhân. Bắt đầu bằng trạng thái target và <code>Last Error</code>, rồi phân biệt timeout, kết nối, HTTP status, protocol/Content-Type, parse lỗi và ingestion limits. Dùng <code>up</code> để biết lần scrape thành công hay thất bại; dùng discovery và <code>absent()</code> cho trường hợp target/series hoàn toàn vắng mặt. Chỉ khi exporter, mạng, định dạng và tập nhãn đều được xác minh thì dữ liệu TSDB, PromQL, alerting rules và Grafana mới đáng tin cho vận hành.
