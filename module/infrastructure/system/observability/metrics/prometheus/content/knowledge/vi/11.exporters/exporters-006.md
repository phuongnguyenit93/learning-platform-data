# JMX Exporter cho ứng dụng JVM chưa có endpoint Prometheus

Một ứng dụng Java cũ vẫn chạy ổn định và có thể được theo dõi bằng JConsole hoặc các công cụ JMX, nhưng **không cung cấp HTTP endpoint** như <code>/metrics</code>. Khi đưa nó vào hệ thống Prometheus, không nhất thiết phải sửa mã nguồn để thêm client library: có thể dùng **Prometheus JMX Exporter** đọc các JMX MBeans của JVM, chuyển thuộc tính thành metrics và cung cấp endpoint cho Prometheus scrape.

Trong chương **Exporter** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này hướng dẫn cách triển khai JMX Exporter, xác minh luồng dữ liệu từ MBean đến TSDB, viết PromQL và alerting rules cơ bản, kết nối Grafana, xử lý lỗi scrape và kiểm soát cardinality. Phạm vi chính là ứng dụng JVM chưa có endpoint Prometheus; JMX Exporter **không thay thế** instrumentation nghiệp vụ khi ứng dụng chưa cung cấp các tín hiệu cần đo.

Các ví dụ dùng **Prometheus JMX Exporter 1.7.0**, theo tài liệu chính thức của phiên bản này. Tên JAR, tùy chọn và cấu hình có thể khác ở phiên bản khác; khi triển khai thật hãy pin artifact đã kiểm thử và đối chiếu tài liệu đúng phiên bản.

Sau bài học, bạn có thể:

- Giải thích JMX, MBean, ObjectName, attribute và cách JMX Exporter ánh xạ chúng sang metric.
- Lựa chọn giữa **Java agent** và **standalone exporter**, hiểu vì sao agent thường dễ vận hành và an toàn hơn kết nối JMX/RMI từ xa.
- Gắn Java agent vào ứng dụng mà không sửa mã nguồn, tạo file cấu hình YAML và kiểm tra <code>/metrics</code>.
- Viết cấu hình scrape đúng theo network namespace của Prometheus, sử dụng <code>up</code> và một metric heap để xác minh dữ liệu.
- Thu hẹp MBeans/rules, đặt tên metric có đơn vị, tránh nhãn động và xử lý các lỗi cấu hình, cổng, quyền truy cập, JMX/RMI, timeout.
- Hoàn thành một bài lab, checklist triển khai và quy trình đánh giá tác động lên TSDB/alerting rules.

## 1. JMX Exporter nằm ở đâu trong kiến trúc Prometheus?

**Java Management Extensions (JMX)** là cơ chế quản lý/giám sát của Java. JVM và nhiều thư viện, application server cung cấp các **Managed Beans (MBeans)** để đọc thông tin về bộ nhớ, garbage collection (GC), threads, caches, connection pools và những thống kê riêng của ứng dụng.

Một MBean có:

- **ObjectName**: định danh MBean, ví dụ <code>java.lang:type=Memory</code> hoặc <code>java.lang:type=GarbageCollector,name=G1 Young Generation</code>.
- **Attributes**: thuộc tính đọc được, ví dụ <code>HeapMemoryUsage</code>, <code>CollectionCount</code> hoặc <code>ThreadCount</code>.
- **Values**: số, chuỗi, giá trị phức hợp (<code>CompositeData</code>) hoặc kiểu dữ liệu khác. Không phải thuộc tính nào cũng chuyển thành metric số một cách trực tiếp.

JMX Exporter đọc MBeans và sử dụng **rules** để quyết định thuộc tính nào tạo ra metric, tên metric, kiểu Gauge/Counter, đơn vị, help và labels. Khi chạy ở chế độ HTTP, nó cung cấp endpoint để Prometheus **chủ động scrape**.

~~~mermaid
flowchart LR
    JVM["Ứng dụng JVM<br/>MBeans: Memory, GC, Threads,<br/>application-specific"] --> JMX["JMX Exporter<br/>rules: name / type / labels"]
    JMX --> HTTP["HTTP :9404/metrics"]
    PROM["Prometheus Server<br/>scrape_configs"] -->|"GET /metrics"| HTTP
    PROM --> TSDB["Prometheus TSDB"]
    TSDB --> Q["PromQL / Recording & alerting rules"]
    Q --> GRAF["Grafana"]
    Q --> ALERT["Alertmanager"]
~~~

Sơ đồ diễn tả một mô hình HTTP pull. Ở chế độ **Java agent**, thành phần JMX Exporter chạy **trong cùng JVM** và truy cập MBeans nội bộ; ở chế độ **standalone**, exporter là tiến trình riêng phải kết nối tới JVM qua JMX/RMI.

Điểm phân biệt quan trọng:

| Thành phần | Vai trò | Không nên nhầm với |
|---|---|---|
| JMX MBean | Nguồn thông tin quản trị và số liệu trong JVM | Endpoint Prometheus HTTP |
| JMX Exporter | Chuyển số liệu MBeans sang dạng metrics Prometheus | Bản thân Prometheus Server |
| <code>/metrics</code> | HTTP endpoint để Prometheus scrape | JMX/RMI registry port |
| Prometheus Server | Lên lịch scrape, ghi TSDB, cung cấp PromQL và đánh giá rules | Công cụ quản lý JMX trực tiếp |
| Grafana | Hiển thị dữ liệu từ Prometheus | Nơi trực tiếp đọc JMX MBeans của ứng dụng |

**JMX Exporter không “tự đẩy” metric vào Prometheus** trong mô hình HTTP được dùng ở đây. Nếu chưa khai báo target hoặc scrape không kết nối được, Prometheus không tự có dữ liệu dù exporter đã khởi động.

## 2. Chọn cách chạy: Java agent hay standalone exporter?

JMX Exporter 1.7.0 hỗ trợ Java agent, standalone và các chế độ truyền thông qua HTTP/OpenTelemetry. Để một Prometheus scrape ứng dụng JVM chưa có <code>/metrics</code>, hai phương án HTTP phổ biến nhất là:

| Tiêu chí | Java agent | Standalone exporter |
|---|---|---|
| Chạy ở đâu? | Trong **chính tiến trình JVM** được giám sát | JVM/process riêng |
| Lấy MBeans bằng cách nào? | Truy cập MBean server nội bộ | Kết nối JMX/RMI từ xa |
| Có cần sửa mã nguồn ứng dụng? | Không, nếu có thể sửa tham số JVM khi khởi động hoặc attach được agent | Không, nhưng JVM mục tiêu phải cho phép remote JMX |
| Cấu hình cổng mở | Thường chỉ cần cổng HTTP metrics của agent | Cổng HTTP metrics **và** đường kết nối remote JMX/RMI |
| Vấn đề mạng thường gặp | HTTP port/bind, namespace container, policy | JMX registry/RMI callback port, hostname công bố, firewall, TLS/auth |
| Độ phức tạp vận hành | Thường thấp hơn | Thường cao hơn |
| Khi ưu tiên | Có quyền chỉnh command/entrypoint của ứng dụng | Không thể sửa cách chạy JVM nhưng remote JMX đã được triển khai an toàn |

**Khuyến nghị khởi đầu: chọn Java agent khi có thể.** Đây cũng là phương thức được tài liệu JMX Exporter khuyên dùng trong phần lớn tình huống. Standalone hữu ích khi ứng dụng là sản phẩm đóng gói, chỉ cho phép kết nối JMX/RMI từ ngoài hoặc cần tách exporter thành tiến trình riêng; đổi lại, bạn phải quản lý thêm quyền và đường mạng JMX.

### Đừng nhầm Java agent với Prometheus Java client

- **Java agent JMX Exporter**: thêm tùy chọn <code>-javaagent:</code> vào JVM để đọc các MBeans đã có; có thể không cần sửa một dòng code.
- **Prometheus Java client library**: ứng dụng chủ động instrument counters, histograms, gauges theo nghiệp vụ và expose endpoint; cần tích hợp code hoặc framework.
- **OpenTelemetry Java agent**: là lựa chọn instrumentation khác, với đặc điểm và luồng xuất dữ liệu riêng. Không đồng nghĩa với JMX Exporter chỉ vì cùng có chữ “Java agent”.

Một ứng dụng hiện đại có thể dùng kết hợp, nhưng phải tránh **trùng tên metric hoặc đo cùng đại lượng ở nhiều exporter** rồi tổng hợp sai trong PromQL.

## 3. Tiền điều kiện trước khi gắn exporter

Trước khi sửa JVM startup, xác định:

1. **Đúng tiến trình JVM**: app tên gì, dùng JDK/JRE nào, chạy dưới systemd, script, container, Kubernetes hay application server?
2. **Quyền thay đổi startup**: có thể thêm tùy chọn <code>-javaagent</code> vào lệnh <code>java</code> hoặc cấu hình JVM options của hệ thống quản lý không?
3. **JAR đúng phiên bản**: tải JMX Exporter Java agent 1.7.0 từ trang phát hành chính thức; xác minh checksum/provenance theo quy trình tổ chức.
4. **Đường dẫn cấu hình**: file exporter YAML phải tồn tại và **đọc được trong filesystem của chính JVM**, đặc biệt khi app chạy trong container.
5. **Cổng HTTP metrics**: chọn cổng còn trống, ví dụ 9404; xác định Prometheus sẽ kết nối qua loopback, DNS nội bộ hay pod IP.
6. **Nguồn MBeans**: xác nhận JVM có các MBeans cơ bản; với số liệu ứng dụng cụ thể, cần kiểm tra MBean đó thực sự tồn tại.
7. **Tác động bảo mật/tài nguyên**: endpoint metrics không nên public; số lượng MBeans và độ phức tạp rules phải được giới hạn.
8. **Kế hoạch rollback**: lưu lệnh JVM và exporter YAML phiên bản đã kiểm thử để có thể bỏ agent/revert an toàn.

Trên môi trường production, nên thử trong staging trước. **Khởi động Java agent với đường dẫn JAR sai, file YAML không đọc được hoặc cấu hình không hợp lệ có thể làm quá trình startup ứng dụng thất bại**; đó không phải chỉ là một sự cố dashboard.

## 4. Lab nhanh: tạo endpoint bằng Java agent 1.7.0

Giả sử ứng dụng là <code>/opt/app/legacy-service.jar</code>, đã chạy bình thường bằng Java và chưa có endpoint Prometheus.

**Bước 1 — Chuẩn bị artifact và cấu hình.**

Tải artifact mang tên:

~~~text
jmx_prometheus_javaagent-1.7.0.jar
~~~

Từ trang phát hành JMX Exporter 1.7.0 của dự án Prometheus. Đặt JAR tại <code>/opt/jmx/</code>, và lưu file <code>/opt/jmx/exporter.yaml</code> có nội dung tối thiểu:

~~~yaml
rules:
  - pattern: ".*"
~~~

Rule <code>.*</code> cho phép xuất những thuộc tính MBean phù hợp bằng **định dạng metric mặc định**. Đây là cấu hình khám phá/lab, **không phải cấu hình production khuyên dùng**: nó có thể thu quá nhiều MBeans, tạo tên khó đoán và tăng số series.

**Bước 2 — Khởi động JVM cùng exporter.**

~~~bash
java \
  -javaagent:/opt/jmx/jmx_prometheus_javaagent-1.7.0.jar=127.0.0.1:9404:/opt/jmx/exporter.yaml \
  -jar /opt/app/legacy-service.jar
~~~

Với cú pháp <code>-javaagent:JAR=HOST:PORT:CONFIG</code>, exporter HTTP chỉ bind <code>127.0.0.1:9404</code> để kiểm tra **trên chính máy chạy JVM**. Nếu dùng dạng rút gọn <code>=9404:/opt/jmx/exporter.yaml</code>, theo tài liệu JMX Exporter 1.7.0, HTTP server bind <code>0.0.0.0:9404</code> — phạm vi lắng nghe rộng hơn. Không nên vô tình mở cổng exporter ra mọi giao diện khi chỉ cần lab loopback.

Tùy hệ điều hành, cách truyền dấu hai chấm trong đường dẫn có thể khác; ví dụ trên dùng đường dẫn Linux không chứa ký tự hai chấm. Với Windows, cần kiểm tra cách phân tích agent argument và ưu tiên đường dẫn cấu hình tương thích.

**Bước 3 — Kiểm tra từ đúng network namespace.**

~~~bash
curl -fsS http://127.0.0.1:9404/metrics

# Khi có promtool, kiểm tra định dạng text đầu ra phù hợp.
curl -fsS http://127.0.0.1:9404/metrics | promtool check metrics
~~~

Các metric có thể bao gồm số liệu JVM/collector và thông tin nội bộ của exporter; tên và số lượng phụ thuộc phiên bản, MBeans thực tế và rules. Tài liệu quick start có ví dụ metric <code>jmx_config_reload_failure_total</code> nhằm theo dõi lỗi nạp lại exporter config. Đừng giả định một số metric cụ thể xuất hiện nếu chưa kiểm tra endpoint thật.

**Kết luận của lab bước này:** nếu gọi được HTTP 200 và nhận exposition Prometheus hợp lệ, bạn đã tạo thành công **đường xuất metrics**. Điều đó **chưa chứng minh Prometheus scrape được từ nơi nó chạy** — phải cấu hình target ở bước tiếp theo.

## 5. Thu hẹp cấu hình để có metric JVM dễ đọc

Một file cấu hình JMX Exporter có thể định nghĩa nguồn MBean cần thu, quy tắc đặt tên và cách chuyển giá trị. Ví dụ tập trung vào bộ nhớ heap:

~~~yaml
# exporter.yaml — ví dụ cho JMX Exporter 1.7.0
startDelaySeconds: 0
lowercaseOutputName: true
lowercaseOutputLabelNames: true

includeObjectNames:
  - "java.lang:type=Memory"

includeObjectNameAttributes:
  "java.lang:type=Memory":
    - HeapMemoryUsage

rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>used: (.*)'
    name: legacy_jvm_heap_used_bytes
    value: '$1'
    type: GAUGE
    help: "Heap memory currently used by the JVM in bytes."
~~~

File trên chỉ lấy thuộc tính <code>HeapMemoryUsage</code> của MBean <code>java.lang:type=Memory</code> và chuyển trường phức hợp <code>used</code> thành metric <code>legacy_jvm_heap_used_bytes</code>. **Tên <code>legacy_jvm_heap_used_bytes</code> do bài học lựa chọn** để rõ nguồn dữ liệu, không phải tên chuẩn bắt buộc của mọi exporter.

Giải thích:

| Trường | Vai trò | Vì sao dùng trong ví dụ? |
|---|---|---|
| <code>includeObjectNames</code> | Chọn tập ObjectNames sẽ truy vấn | Giới hạn MBeans thay vì quét mọi domain |
| <code>includeObjectNameAttributes</code> | Chỉ chọn attributes cần thiết | Giảm giá trị không liên quan và nguy cơ xử lý dữ liệu phức hợp |
| <code>rules</code> | Danh sách quy tắc theo thứ tự | Chỉ tạo metric khi rule khớp |
| <code>pattern</code> | Regex đối với chuỗi mô tả MBean/attribute/value | Bắt phần số của <code>HeapMemoryUsage.used</code> |
| <code>name</code> | Tên metric Prometheus | Có đơn vị <code>_bytes</code> |
| <code>value</code> | Giá trị hoặc capture group để xuất | <code>$1</code> là số trong rule |
| <code>type</code> | Kiểu đo Gauge/Counter/Untyped | Heap used tăng và giảm, nên là **GAUGE** |
| <code>help</code> | Mô tả metric | Giúp người vận hành đọc ý nghĩa |

Khi exporter nhận được giá trị hợp lệ, một mẫu có thể trông như:

~~~text
# HELP legacy_jvm_heap_used_bytes Heap memory currently used by the JVM in bytes.
# TYPE legacy_jvm_heap_used_bytes gauge
legacy_jvm_heap_used_bytes 1.073741824E8
~~~

Đây là **giá trị minh họa**, không phải kết quả của một JVM thật. Bộ nhớ được diễn tả bằng **bytes** chứ không phải megabytes; quy đổi đơn vị để hiển thị nên thực hiện ở Grafana hoặc PromQL khi cần.

**Cẩn trọng với đường rule pattern:** mẫu JMX được exporter xây từ domain, các key properties, đường dẫn CompositeData và attribute/value. Tài liệu JMX Exporter mô tả dạng:

~~~text
domain<beanPropertyName1=beanPropertyValue1, ...><key1, ...>attrName: value
~~~

Định dạng và thứ tự property của MBean cụ thể có thể ảnh hưởng regex. Đừng mặc định một pattern trên môi trường khác sẽ khớp tất cả MBeans của ứng dụng. Nếu metric không xuất hiện, kiểm tra ObjectName, tên field, kiểu dữ liệu và trình tự rule trên chính phiên bản exporter/JVM đang chạy.

### Thêm rule cho giá trị có đơn vị milliseconds

Nếu một MBean của ứng dụng thật sự có thuộc tính tên <code>ProcessingTimeMillis</code> và trả số millis, có thể đổi sang giây với <code>valueFactor</code>:

~~~yaml
rules:
  - pattern: '.*ProcessingTimeMillis: (.*)'
    name: application_processing_time_seconds
    value: '$1'
    valueFactor: 0.001
    type: GAUGE
    help: "Processing time reported by JMX, in seconds."
~~~

Đây là **pattern minh họa cho MBean có thuộc tính tương ứng**, không có nghĩa mọi ứng dụng Java tự cung cấp <code>ProcessingTimeMillis</code>. Nếu một giá trị là tổng thời gian tích lũy không giảm, kiểu Counter có thể phù hợp hơn Gauge; phải hiểu **ngữ nghĩa thuộc tính** trước khi đặt tên/kiểu.

## 6. Hiểu kỹ <code>rules</code> và giới hạn giá trị từ JMX

Theo cấu hình chính thức, các rule JMX Exporter được xét **theo thứ tự** và dừng ở **rule khớp đầu tiên**. Thuộc tính không khớp rule nào trong tập rule đã khai báo sẽ không được xuất theo rule đó. Vì vậy, không đặt <code>pattern: ".*"</code> làm rule đầu tiên nếu muốn rule đặc biệt ở sau có cơ hội đặt tên chuẩn.

Ví dụ ưu tiên quy tắc đặc biệt rồi mới fallback trong **môi trường thử nghiệm**:

~~~yaml
rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>used: (.*)'
    name: legacy_jvm_heap_used_bytes
    value: '$1'
    type: GAUGE

  # Fallback rất rộng chỉ nên dùng để khám phá/lab.
  - pattern: '.*'
~~~

Các trường thường dùng khác:

| Trường | Ý nghĩa | Lưu ý |
|---|---|---|
| <code>labels</code> | Map nhãn cho metric do rule tạo | Cần có <code>name</code>; không cho attribute chứa user/session ID thành label |
| <code>valueFactor</code> | Hệ số nhân cho giá trị | Dùng chuyển ms→s, KB→bytes khi biết chắc đơn vị |
| <code>cache</code> | Cache kết quả khớp/không khớp pattern | **Không dùng** khi rule cần so match theo **giá trị MBean thay đổi** |
| <code>attrNameSnakeCase</code> | Chuyển tên attribute sang snake_case trước so khớp/đặt tên mặc định | Chỉ bật khi các pattern và consumer được kiểm thử |
| <code>lowercaseOutputName</code> | Chuyển tên metric xuất ra thành lowercase | Không tự sửa cardinality hoặc sematics |
| <code>lowercaseOutputLabelNames</code> | Chuyển key label xuất ra thành lowercase | Không thay đổi giá trị nhãn |
| <code>inferCounterTypeFromName</code> | Suy kiểu Counter theo tên trong các trường hợp được hỗ trợ | Không thay thế hiểu tính đơn điệu của thuộc tính |

### JMX MBean không phải Prometheus metric hoàn hảo

JMX được thiết kế để quản lý JVM, không phải mọi giá trị đều là một chuỗi thời gian lý tưởng:

- Thuộc tính số đo **trạng thái tức thời** (heap used, active threads) phù hợp với **Gauge**.
- Thuộc tính số đo **tích lũy tăng theo thời gian** (request count, GC collection count) có thể phù hợp với **Counter**, miễn bạn hiểu reset khi JVM restart.
- Thuộc tính trả về chuỗi, map nhiều key, ObjectName động hoặc dữ liệu phức hợp cần chọn lọc; không nên đưa toàn bộ vào label.
- Một thuộc tính “latency” đơn lẻ không tạo ra histogram phân phối latency. JMX Exporter **không tự biến một giá trị trung bình thành p95/p99**; cần instrumentation histogram/buckets thích hợp mới tính phân vị đáng tin.
- MBean có thể xuất hiện/biến mất theo vòng đời runtime; metric tương ứng có thể không có ở mọi JVM hoặc mọi thời điểm.

## 7. Kết nối Prometheus scrape đến JMX Exporter

Giả sử Prometheus chạy **cùng host và cùng namespace mạng** với Java agent bind <code>127.0.0.1:9404</code>. Có thể thêm job:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: legacy-jvm
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets: ["127.0.0.1:9404"]
        labels:
          service: legacy-checkout
          environment: staging
          owner_team: platform
~~~

Sau khi kiểm tra bằng <code>promtool check config prometheus.yml</code>, nạp lại cấu hình Prometheus theo cơ chế hợp lệ của hệ thống (ví dụ SIGHUP hoặc HTTP <code>/-/reload</code> khi đã bật lifecycle). Xác minh **Status → Targets** có target <code>legacy-jvm</code> và kết quả:

~~~promql
# 1: Prometheus scrape exporter thành công.
up{job="legacy-jvm",service="legacy-checkout"}

# Metric heap do rule trong ví dụ tạo ra.
legacy_jvm_heap_used_bytes{
  job="legacy-jvm",
  service="legacy-checkout",
  environment="staging"
}

# Thời gian scrape, đơn vị giây.
scrape_duration_seconds{job="legacy-jvm"}

# Số sample được scrape, hữu ích kiểm tra thay đổi cấu hình exporter.
scrape_samples_scraped{job="legacy-jvm"}
~~~

Ở đây, <code>up=1</code> chứng minh HTTP scrape hợp lệ, **không chứng minh mọi rule JMX đã khớp**. Nếu <code>legacy_jvm_heap_used_bytes</code> không xuất hiện nhưng <code>up=1</code>, tập trung kiểm tra ObjectName, attribute filter, regex và tên metric, không vội sửa firewall.

Nếu dashboard cần biểu diễn heap dưới MiB:

~~~promql
legacy_jvm_heap_used_bytes{service="legacy-checkout"} / 1024 / 1024
~~~

Giá trị query là MiB, còn metric nguồn vẫn dùng đơn vị cơ sở bytes. Không đổi tên metric thành <code>_mb</code> khi chỉ cần đổi cách hiển thị.

### Cấu hình HTTP path khác mặc định

JMX Exporter 1.7.0 hỗ trợ đổi metrics path qua:

~~~yaml
httpServer:
  metrics:
    path: /internal/jmx

rules:
  - pattern: ".*"
~~~

Khi dùng ví dụ này, Prometheus cũng phải đổi <code>metrics_path: /internal/jmx</code>. Nếu vẫn scrape <code>/metrics</code>, có thể gặp HTTP 404 dù agent đang chạy. HTTP mode **vẫn phải bật** qua cú pháp agent/standalone có port; chỉ đặt <code>httpServer.metrics.path</code> không tự tạo HTTP server.

## 8. Mạng Docker và Kubernetes: localhost không phải lúc nào cũng đúng

Một JMX Exporter chạy bên trong JVM container cũng nằm trong **network namespace** của JVM đó. Nếu Prometheus chạy ở một container khác, <code>127.0.0.1:9404</code> trong scrape config là loopback của **container Prometheus**, không phải JVM container.

Các topology phổ biến:

| Prometheus | Ứng dụng + Java agent | Target cần dùng |
|---|---|---|
| Trên cùng host, Java agent bind loopback host | JVM native trên host | <code>127.0.0.1:9404</code> |
| Container service <code>prometheus</code> | Container service <code>legacy-app</code> trong cùng mạng Compose | <code>legacy-app:9404</code> |
| Prometheus ở host | JVM container đã publish <code>127.0.0.1:19404:9404</code> | <code>127.0.0.1:19404</code> |
| Prometheus tại pod riêng trong Kubernetes | JVM + agent trong pod ứng dụng | Pod IP:9404 hoặc Service/ServiceMonitor được cấu hình |
| Prometheus bên ngoài cluster | JVM trong Kubernetes | Cần điểm truy cập được quản lý, service discovery và policy; không tự dùng Pod IP từ bên ngoài |

Ví dụ Compose minh họa cho một image ứng dụng **đã đóng gói sẵn JAR và JMX exporter**:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    ports:
      - "127.0.0.1:9090:9090"

  legacy-app:
    image: your-org/legacy-app-with-jmx-exporter:your-tested-tag
    # Image phải có JAR ứng dụng, JAR agent và file exporter.yaml tương ứng.
    command:
      - java
      - -javaagent:/opt/jmx/jmx_prometheus_javaagent-1.7.0.jar=0.0.0.0:9404:/opt/jmx/exporter.yaml
      - -jar
      - /opt/app/legacy-service.jar
    # Không bắt buộc publish cổng 9404 ra host khi chỉ Prometheus cần scrape.
~~~

Phần Prometheus scrape tương ứng:

~~~yaml
scrape_configs:
  - job_name: legacy-jvm
    static_configs:
      - targets: ["legacy-app:9404"]
        labels:
          service: legacy-checkout
          environment: staging
~~~

Đây là **minh họa topology**, không phải image có sẵn để chạy nguyên xi. Bạn phải xây dựng image theo ứng dụng thực tế, đảm bảo command/entrypoint không bị xung đột, agent và config tồn tại trong container. Nếu image có <code>ENTRYPOINT</code> xử lý riêng, cách truyền JVM flags có thể khác.

Chú ý trong ví dụ Compose: agent được bind <code>0.0.0.0:9404</code> **bên trong container** để nhận kết nối từ Prometheus container cùng mạng. Cổng này **không được publish** ra host; quyền truy cập mạng vẫn phải được quản lý, đặc biệt với mạng nhiều service.

### Kubernetes

Với một pod JVM chạy Java agent, có thể khai báo container port:

~~~yaml
ports:
  - name: jmx-metrics
    containerPort: 9404
    protocol: TCP
~~~

Prometheus Operator có thể dùng <code>PodMonitor</code> hoặc <code>ServiceMonitor</code> để khám phá endpoint metrics, **nếu CRDs/operator đã được cài và cấu hình selector phù hợp**. Một pod khai báo container port **không tự động làm Prometheus thu thập**. Cần đối chiếu Service, port name, namespace selector, RBAC, NetworkPolicy và địa chỉ listener.

Không mặc định dùng <code>localhost:9404</code> từ Prometheus ở pod khác; loopback chỉ tới pod hiện tại. Tuy nhiên, các container **trong cùng pod** chia sẻ network namespace, nên có thể giao tiếp qua localhost với nhau nếu listener cho phép.

## 9. Khi bắt buộc dùng standalone: remote JMX/RMI

Nếu không có quyền thay JVM startup nhưng ứng dụng cho phép JMX quản trị từ xa, dùng standalone exporter chạy trong tiến trình riêng:

~~~bash
java -jar jmx_prometheus_standalone-1.7.0.jar 9404 exporter.yaml
~~~

File <code>exporter.yaml</code> ví dụ:

~~~yaml
# Máy ứng dụng phải bật remote JMX/RMI theo chính sách bảo mật.
hostPort: legacy-jvm.internal.example:9999

includeObjectNames:
  - "java.lang:type=Memory"

rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>used: (.*)'
    name: legacy_jvm_heap_used_bytes
    value: '$1'
    type: GAUGE
~~~

Theo tài liệu JMX Exporter, <code>hostPort</code> tạo JMX service URL dạng:

~~~text
service:jmx:rmi:///jndi/rmi://legacy-jvm.internal.example:9999/jmxrmi
~~~

Cũng có thể khai báo <code>jmxUrl</code> tường minh; **không dùng đồng thời <code>hostPort</code> và <code>jmxUrl</code>**. Trong ví dụ:

- Cổng **9999** là endpoint remote JMX/RMI do JVM ứng dụng phục vụ.
- Cổng **9404** là HTTP endpoint do **standalone exporter** phục vụ để Prometheus scrape.
- Prometheus phải scrape **exporter:9404**, **không** scrape thẳng <code>legacy-jvm.internal.example:9999</code> bằng giao thức HTTP metrics.

### Cảnh báo riêng về JMX/RMI

Remote JMX thường dùng RMI registry và một endpoint RMI thực tế. Nếu cổng RMI hoặc hostname được quảng bá bởi stub khác địa chỉ mà exporter truy cập được, có thể xảy ra lỗi dù kết nối ban đầu tới registry thành công. Khi phải vận hành remote JMX:

1. Cấu hình chính xác hostname/IP mà RMI sẽ quảng bá cho client; tránh trả về địa chỉ loopback/private unreachable trong container/NAT.
2. Giới hạn cổng registry và RMI theo tính năng JVM; **không mở dải cổng ngẫu nhiên rộng** chỉ để tiện chẩn đoán.
3. Bật và kiểm thử **authentication và TLS** cho remote JMX; giới hạn nguồn được kết nối.
4. Quản lý secrets bằng hệ thống phù hợp; không commit credential thô vào Git hay nhét vào nhãn metrics.
5. Đo khả năng kết nối **từ vị trí exporter** tới JVM, sau đó đo **từ Prometheus** tới exporter; đây là hai đường mạng khác nhau.

JMX Exporter hỗ trợ <code>username</code>, <code>password</code>, <code>ssl</code> ở **top level** cho remote JMX. Những trường đó không phải cấu hình xác thực HTTP của <code>/metrics</code>. Nếu môi trường có chính sách không cho phép JMX từ xa, ưu tiên quay lại Java agent hoặc giải pháp instrumentation được duyệt, không bật RMI không xác thực.

## 10. Bảo vệ endpoint metrics và dữ liệu JMX

Một exporter có thể tiết lộ chi tiết tài nguyên, classloader, thread, cache và tên nội bộ của ứng dụng. Những thông tin ấy có ích cho SRE nhưng không nên bị truy cập công khai.

### Bốn lớp cần bảo vệ

1. **Listener/bind:** với Java agent trên host chỉ cần local scrape, bind <code>127.0.0.1:9404</code>. Với container cross-network, bind giao diện phù hợp rồi hạn chế ingress.
2. **Network control:** firewall, security group, NetworkPolicy; chỉ cho Prometheus hoặc hệ thống quản trị kết nối tới cổng HTTP metrics.
3. **Authentication/TLS:** JMX Exporter 1.7.0 hỗ trợ Basic auth và TLS/mTLS cho HTTP server qua <code>httpServer.authentication</code>, <code>httpServer.ssl</code>. Nếu dùng Basic auth, phải dùng TLS để tránh lộ credential trên đường truyền.
4. **Data minimization:** thu hẹp <code>includeObjectNames</code>, rule và label; không biến user ID, session key, URL chứa token hay tên đối tượng nhạy cảm thành nhãn.

Ví dụ nhận username/password HTTP từ environment variables **trong một cấu hình đã có kênh TLS hoặc nằm sau proxy bảo vệ phù hợp**:

~~~yaml
httpServer:
  authentication:
    basic:
      username: ${JMX_EXPORTER_USER}
      password: ${JMX_EXPORTER_PASSWORD}

rules:
  - pattern: ".*"
~~~

JMX Exporter hỗ trợ giải biến môi trường cho các trường trên. Phía Prometheus phải có cấu hình xác thực tương ứng; nếu thiếu, target có thể nhận HTTP 401. Không đặt mật khẩu thật ở tài liệu, commit YAML hoặc command line lộ cho process listing. Với production, ưu tiên TLS trực tiếp hoặc reverse proxy, secret manager và phân quyền truy cập chặt chẽ.

**Tách hai loại TLS:** <code>httpServer.ssl</code> bảo vệ **Prometheus → HTTP exporter**; trường top-level <code>ssl</code> của standalone bảo vệ **standalone exporter → remote JMX/RMI**. Một bên bật TLS không tự mã hóa đường kết nối còn lại.

## 11. Kiểm soát cardinality và đặt tên metric phù hợp

JMX có thể expose số lượng MBeans lớn, đặc biệt khi mỗi connection pool, request handler, consumer group hoặc entity có ObjectName riêng. Một rule đặt tên quá rộng hoặc đưa ObjectName động vào labels có thể tạo hàng nghìn đến hàng triệu series.

Ví dụ rủi ro:

~~~text
com.example:type=Session,name=user-001
com.example:type=Session,name=user-002
com.example:type=Session,name=user-003
...
~~~

Nếu exporter tạo metric có label <code>session="user-001"</code> thay đổi theo người dùng, cardinality tăng theo số phiên, dẫn tới chi phí bộ nhớ, disk, scrape duration, remote write và truy vấn.

### Quy tắc thiết kế thực tế

| Thiết kế | Nên hay tránh? | Lý do |
|---|---|---|
| Metric heap used theo instance | **Nên** | Gauge số, label instance đã được Prometheus quản lý |
| Tên <code>legacy_jvm_heap_used_bytes</code> | **Nên** | Nêu rõ đại lượng và đơn vị cơ sở |
| GC collection count dạng Counter | **Nên khi đúng ngữ nghĩa** | Dùng <code>rate()</code> để đo tốc độ tăng; lưu ý reset khi JVM restart |
| Label <code>pool</code> từ danh sách pool hữu hạn | **Có thể** | Tập giá trị cần được kiểm kê và ổn định |
| Label <code>user_id</code>, <code>session_id</code>, <code>request_id</code> | **Tránh** | Không giới hạn và có thể nhạy cảm |
| Rule <code>pattern: ".*"</code> trên mọi MBean của production | **Tránh làm mặc định** | Dễ xuất metrics thừa, tên/labels khó kiểm soát |
| Dùng <code>includeObjectNames</code>, attribute filters và rules có chọn lọc | **Nên** | Giảm chi phí và ổn định hợp đồng dữ liệu |
| Dùng gauge để đặt tên <code>..._total</code> | **Tránh** | Hậu tố <code>_total</code> nên dành cho Counter |

**Cần phân biệt cardinality với số mẫu mỗi scrape:** một exporter có thể xuất nhiều samples nhưng chỉ vài metric family; số series phụ thuộc **tập nhãn**. JMX ObjectName thay đổi liên tục cũng có thể làm churn cao dù số series đang hoạt động tại mỗi thời điểm không quá lớn.

### Đọc dấu hiệu trên Prometheus

~~~promql
up{job="legacy-jvm"}

scrape_duration_seconds{job="legacy-jvm"}

scrape_samples_scraped{job="legacy-jvm"}

scrape_samples_post_metric_relabeling{job="legacy-jvm"}

scrape_series_added{job="legacy-jvm"}
~~~

Khi sửa rules, hãy so số samples, duration và series churn trước/sau. <code>metric_relabel_configs</code> trên Prometheus có thể lọc mẫu trước khi lưu TSDB, nhưng **không làm exporter bớt đọc MBeans hoặc giảm kích thước payload trên mạng**. Ưu tiên lọc tận exporter bằng quy tắc và ObjectName.

## 12. Giải thích metric JVM và viết PromQL đúng

Khi đã có metric custom <code>legacy_jvm_heap_used_bytes</code>, có thể truy vấn:

~~~promql
# Heap used hiện tại theo instance.
legacy_jvm_heap_used_bytes{service="legacy-checkout"}

# Tổng heap used qua tất cả instance trong production.
sum by (service, environment) (
  legacy_jvm_heap_used_bytes{
    service="legacy-checkout",
    environment="prod"
  }
)

# Biến động heap used trong 10 phút (không phải tốc độ request).
delta(legacy_jvm_heap_used_bytes{service="legacy-checkout"}[10m])
~~~

Vì <code>legacy_jvm_heap_used_bytes</code> là Gauge, **không dùng <code>rate()</code> như với Counter** để diễn giải “heap sử dụng/giây” theo cách đo traffic. Nếu muốn đo tốc độ tăng/giảm của Gauge một cách có chủ đích, dùng hàm phù hợp như <code>deriv()</code> và giải thích rõ nó là xu hướng, không phải tổng cấp phát bộ nhớ.

Với một counter JMX xác thực là số lần xảy ra sự kiện và được xuất thành metric có hậu tố <code>_total</code>, ví dụ <code>legacy_jvm_gc_collections_total</code> **nếu bạn đã tự cấu hình metric này**, có thể tính:

~~~promql
sum by (service) (
  rate(legacy_jvm_gc_collections_total{
    service="legacy-checkout",
    environment="prod"
  }[5m])
)
~~~

Đây là **ví dụ PromQL cho một metric tùy biến**, không khẳng định tên <code>legacy_jvm_gc_collections_total</code> tồn tại sẵn từ exporter hay từ rule heap ở trên. Kiểm tra tên thực tế tại <code>/metrics</code> trước khi đưa vào dashboard.

### Heap used không đủ để kết luận memory leak

Heap tăng có thể do tải thực tế, GC chưa chạy, cache chủ động hoặc thay đổi mức tải. Cần nhìn thêm:

- Heap used tương quan với GC cycles và sau GC.
- Dữ liệu committed/max heap (nếu MBean cung cấp, <code>max</code> có thể mang giá trị đặc biệt như <code>-1</code> khi không xác định).
- Tốc độ cấp phát, pause và hành vi request latency từ instrumentation khác.
- CPU, memory container/host, OOM events và thay đổi version/deployment.

Một Gauge tăng dần trong một khoảng ngắn **không tự chứng minh memory leak**. JMX Exporter chỉ cung cấp dữ liệu, còn chẩn đoán cần ngữ cảnh và chuỗi thời gian đủ dài.

## 13. Recording rules, alerting rules và Grafana

Để dùng nhất quán trong dashboard và alerting, nên gắn nhãn vận hành ở target scrape: <code>service</code>, <code>environment</code>, <code>region</code>, <code>owner_team</code>. Những nhãn này có thể đến từ service discovery hoặc catalog; không nhét thông tin môi trường vào tên metric như <code>prod_legacy_jvm_heap_used_bytes</code>.

### Recording rule ví dụ

~~~yaml
groups:
  - name: legacy-jvm
    interval: 30s
    rules:
      - record: service:jvm_heap_used_bytes:sum
        expr: |
          sum by (service, environment, region, owner_team) (
            legacy_jvm_heap_used_bytes{environment="prod"}
          )
~~~

Rule tạo một chuỗi tổng heap used của service theo vùng/nhóm sở hữu; phù hợp khi muốn xem tổng dung lượng đã dùng qua nhiều JVM. **Không dùng tổng các heap used để suy ra mức dùng của một instance riêng**, và đừng gộp production với staging.

### Alerting rule ví dụ

Với metric heap used **đơn lẻ** từ cấu hình bài học, không có số liệu heap tối đa để tính tỷ lệ phần trăm. Một alert đơn giản dựa trên ngưỡng tuyệt đối chỉ hợp lý khi biết rõ giới hạn heap của từng nhóm JVM. Ví dụ một JVM có ngưỡng cảnh báo được chấp thuận là 1 GiB:

~~~yaml
groups:
  - name: legacy-jvm-alerts
    rules:
      - alert: LegacyJvmHeapUsageHigh
        expr: |
          legacy_jvm_heap_used_bytes{
            job="legacy-jvm",
            environment="prod"
          } > 1073741824
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Heap JVM cao ở {{ $labels.instance }}"
          description: "Kiểm tra heap, GC và giới hạn memory của JVM."
~~~

**Đừng dùng ngưỡng 1 GiB mặc định cho mọi JVM.** Một ứng dụng cấu hình heap 512 MiB và một ứng dụng heap 16 GiB không có cùng ngưỡng rủi ro. Trong production nên thu thêm dữ liệu max/committed hoặc quy định ngưỡng theo service/môi trường, và xem cả GC/thời gian kéo dài.

### Grafana

Một panel “JVM heap used” có thể dùng:

~~~promql
legacy_jvm_heap_used_bytes{
  service=~"$service",
  environment=~"$environment"
}
~~~

Đây là **PromQL template trong Grafana**; <code>$service</code>/<code>$environment</code> là biến do Grafana nội suy, không phải cú pháp biến chuẩn khi chạy nguyên xi trong Prometheus expression browser. Chọn đơn vị hiển thị bytes/MiB/GiB, chú thích instance và tránh dùng <code>sum</code> nếu panel muốn so sánh từng JVM.

## 14. Chẩn đoán lỗi theo ba tầng

Khi hệ thống không có metric JVM, điều tra theo thứ tự **Java agent / standalone → HTTP exporter → Prometheus scrape/TSDB**.

~~~mermaid
flowchart TD
    A["Không thấy metric JVM"] --> B{"Ứng dụng JVM / exporter<br/>có chạy không?"}
    B -->|"Không"| C["Kiểm tra Java startup,<br/>JAR path, YAML, logs"]
    B -->|"Có"| D{"Gọi /metrics trực tiếp<br/>có HTTP 200 hợp lệ?"}
    D -->|"Không"| E["Kiểm tra listener, auth/TLS,<br/>firewall, RMI nếu standalone"]
    D -->|"Có"| F{"Prometheus target UP?"}
    F -->|"Không"| G["Kiểm tra Scrape URL, DNS,<br/>Last Error, timeout"]
    F -->|"Có"| H{"Metric mong muốn<br/>có trong /metrics?"}
    H -->|"Không"| I["Kiểm tra MBeans, include filters,<br/>pattern, rule order"]
    H -->|"Có"| J["Kiểm tra nhãn PromQL,<br/>metric relabeling, rules"]
~~~

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| JVM không start sau khi thêm <code>-javaagent</code> | Sai JAR/path/config/port, permission | Đọc stderr/stdout, rollback JVM flags, kiểm tra file và cú pháp |
| <code>curl localhost:9404</code> refused | Agent HTTP chưa chạy, bind sai, cổng bị chiếm | Kiểm tra process/listener và chính namespace đang gọi |
| HTTP exporter có nhưng Prometheus DOWN | Target sai host/port, network policy, auth, TLS, timeout | Đọc Status → Targets, Last Error và kiểm tra từ phía Prometheus |
| HTTP 401/403 | Exporter bật authentication, Prometheus chưa gửi credential | Cấu hình HTTP client auth/TLS tương ứng |
| <code>up=1</code> nhưng không có metric heap | Include filters/pattern không khớp; JVM không có MBean như dự kiến | Kiểm tra ObjectName/attribute, thử rule giới hạn trong lab |
| Standalone có HTTP endpoint nhưng không lấy được MBean từ JVM | Remote JMX/RMI lỗi hostname/port, TLS/auth, firewall | Kiểm tra riêng đường standalone → JVM và log exporter |
| Metric đổi tên sau nâng cấp exporter | Quy tắc default name, rule hoặc version thay đổi | Pin phiên bản, so diff <code>/metrics</code>, cập nhật consumers |
| Sample count tăng mạnh | Rule quá rộng, MBeans biến động, labels động | Thu hẹp include/rules, kiểm tra cardinality và churn |
| Target <code>up=0</code> do timeout | JMX MBean truy vấn chậm, thread/CPU quá tải, payload lớn | Đo scrape duration, giảm rules/MBeans, điều chỉnh timeout có căn cứ |
| JVM metric tăng đều nhưng app vẫn bình thường | Cache/GC/lưu lượng thay đổi | Xem GC, max heap, workload; không tự kết luận leak |

### Ba phép kiểm tra tách biệt

~~~bash
# 1. Kiểm tra endpoint từ máy hoặc container exporter có thể tới.
curl -v http://127.0.0.1:9404/metrics

# 2. Kiểm tra cấu hình Prometheus trước reload.
promtool check config prometheus.yml

# 3. Lấy trạng thái target từ Prometheus thực sự đang giám sát.
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

<code>curl localhost</code> trên laptop không chứng minh một container Prometheus khác truy cập được exporter. Tương tự, <code>promtool check config</code> PASS chỉ chứng minh cấu hình Prometheus có cấu trúc hợp lệ; nó không kiểm tra logic regex JMX, MBeans đang tồn tại hoặc endpoint mạng.

### Hai lỗi đặc biệt cần phân biệt

**Lỗi A — <code>up=0</code>:** Prometheus hiện có target, nhưng lần scrape gần nhất thất bại. Kiểm tra DNS/TCP/TLS/HTTP/timeout và log exporter.

**Lỗi B — <code>up=1</code> nhưng metric mong muốn vắng mặt:** Prometheus scrape endpoint thành công; vấn đề có thể là rule JMX không khớp, MBean không tồn tại, chỉ số bị filter hoặc metric relabeling bên Prometheus loại sample. Không sửa lỗi B bằng cách tăng timeout bừa bãi.

## 15. Vận hành an toàn và kế hoạch thay đổi

Khi ứng dụng JVM đã chạy production lâu năm, việc thêm Java agent cần được quản lý như một thay đổi startup:

1. **Kiểm kê phiên bản:** Java runtime, application server, artifact JMX Exporter, hình thức container và chính sách tài nguyên.
2. **Chọn mode và chuẩn bị rollback:** ưu tiên agent nếu được; dùng standalone khi remote JMX được phê duyệt. Lưu image/flags/config đang hoạt động.
3. **Tạo exporter YAML giới hạn:** chỉ MBeans/attributes cần thiết, tên/đơn vị thống nhất, tránh label giá trị động.
4. **Kiểm thử ở staging:** JVM khởi động tốt, ứng dụng còn xử lý nghiệp vụ, exporter trả metrics, Prometheus scrape UP.
5. **Đánh giá tải:** scrape duration, samples mỗi lần scrape, memory/CPU của JVM, độ trễ ứng dụng, cardinality trên TSDB.
6. **Rà soát bảo mật:** port binding, network policy, HTTP auth/TLS và nếu standalone thì đường JMX/RMI; không công khai metrics.
7. **Triển khai theo đợt:** thử một replica/canary, sau đó mở rộng; xác minh dịch vụ, namespace, environment và owner labels đúng.
8. **Kiểm tra sau thay đổi:** Prometheus Targets, <code>up</code>, metric heap, rule/alerts, panel Grafana và trạng thái JVM thực.
9. **Rollback rõ ràng:** nếu app startup lỗi hoặc overhead lớn, hoàn nguyên JVM flags/image và exporter config; xác minh ứng dụng phục hồi.
10. **Theo dõi nâng cấp:** pin version JMX Exporter, so output/names qua phiên bản, kiểm thử PromQL/alert trước khi rollout.

**Lưu ý về cập nhật file exporter YAML:** JMX Exporter có chức năng theo dõi cấu hình và metric báo lỗi reload trong các phiên bản hỗ trợ, nhưng không mặc định coi **mọi thay đổi file** đã có hiệu lực ngay. Cần kiểm tra tài liệu phiên bản và output metrics thực tế; khi cần tính chắc chắn, sử dụng quy trình rollout/restart có kiểm soát.

## 16. Lab tổng hợp và tiêu chí hoàn thành

**Bối cảnh:** có một JVM service cũ chạy ở staging, chưa có <code>/metrics</code>. Mục tiêu là đưa heap used vào Prometheus/Grafana mà không sửa code Java.

### Phần A — Xuất dữ liệu

1. Tải đúng agent JAR và đặt exporter YAML tối thiểu với <code>rules: [{pattern: ".*"}]</code> để khám phá.
2. Chạy ứng dụng với <code>-javaagent:...=127.0.0.1:9404:...</code> khi Prometheus và JVM cùng host; nếu khác mạng, đổi listener theo topology đã thiết kế.
3. Kiểm tra endpoint <code>/metrics</code>, HTTP headers và giá trị mẫu, không chỉ kiểm tra TCP port.
4. Chuyển sang exporter YAML **thu hẹp** bằng <code>includeObjectNames</code>, <code>includeObjectNameAttributes</code> và rule <code>legacy_jvm_heap_used_bytes</code>.
5. Xác nhận metric <code>legacy_jvm_heap_used_bytes</code> xuất hiện với giá trị bytes phù hợp, trước khi tiếp tục.

### Phần B — Scrape và truy vấn

1. Thêm <code>scrape_configs</code> với đúng target, <code>job_name: legacy-jvm</code> và nhãn <code>service</code>/<code>environment</code>.
2. Chạy <code>promtool check config</code>, reload Prometheus theo phương pháp được phép và xem Status → Targets.
3. Chạy <code>up{job="legacy-jvm"}</code>, <code>legacy_jvm_heap_used_bytes{job="legacy-jvm"}</code> và <code>scrape_samples_scraped{job="legacy-jvm"}</code>.
4. Tạo panel Grafana heap used theo instance, đơn vị bytes, đối chiếu một timestamp với Prometheus expression browser.
5. Nếu muốn tạo alert, chọn ngưỡng theo giới hạn heap của **dịch vụ staging**; tránh dùng chung ngưỡng mặc định cho toàn hệ thống.

### Phần C — Thử sự cố có kiểm soát

| Thử nghiệm trong lab | Quan sát dự kiến | Kết luận |
|---|---|---|
| Đổi target sang port không mở | <code>up=0</code>, Last Error connection refused/timeout | Lỗi đường HTTP scrape |
| Bỏ rule heap khỏi exporter YAML/rollout lại | Exporter vẫn có thể UP, nhưng metric custom mất | Lỗi cấu hình thu thập JMX, không phải mạng |
| Đặt một <code>includeObjectNames</code> không có MBean tương ứng | Endpoint vẫn có thể phục vụ nhưng không có metric chọn lọc | MBean filter quá chặt/sai |
| Đặt agent JAR path sai trên bản sao staging | Ứng dụng có thể không start | Lỗi startup cần rollback, không phải Grafana |
| Đưa label động từ MBean vào metric test | Series count/churn có thể tăng | Cardinality phải được kiểm soát |

**Tiêu chí PASS cuối cùng:**

- JVM ứng dụng vẫn hoạt động và không có lỗi startup do agent.
- HTTP <code>/metrics</code> hoạt động trên đúng network path và không bị public ngoài ý muốn.
- Prometheus target có <code>up=1</code> ổn định qua nhiều scrape.
- Metric custom heap được ghi vào TSDB với đúng tên, đơn vị và nhãn vận hành.
- Grafana hiển thị cùng dữ liệu, cảnh báo không bị gửi nhầm môi trường/nhóm.
- Scrape duration và số series ở mức chấp nhận được; có phương án rollback.

## 17. Câu hỏi tự đánh giá

**1. Ứng dụng đã có MBean nhưng chưa có <code>/metrics</code>. Có phải sửa code mới thu được không?** Không nhất thiết. Có thể chạy JMX Exporter Java agent để đọc MBeans nội bộ và phục vụ HTTP metrics.

**2. Khi nào nên dùng standalone thay cho agent?** Khi không thể cài agent vào JVM nhưng remote JMX/RMI được phép và có thể quản lý an toàn. Phải xử lý thêm mạng, TLS, authentication và RMI hostname.

**3. <code>hostPort: app:9999</code> trong standalone có phải port Prometheus scrape không?** Không. Nó là đầu mối remote JMX/RMI; Prometheus scrape HTTP endpoint do standalone exporter phục vụ, ví dụ port 9404.

**4. Vì sao <code>pattern: ".*"</code> không nên là cấu hình mặc định ở production?** Có thể thu quá nhiều MBeans/attributes, sinh tên không kiểm soát, làm tăng sample count và cardinality; cần thu hẹp bằng filters và rules.

**5. <code>legacy_jvm_heap_used_bytes</code> là Counter hay Gauge?** Gauge, vì heap đang dùng có thể tăng và giảm khi GC/ứng dụng hoạt động.

**6. Prometheus có <code>up=1</code> nhưng không có metric heap. Có cần sửa firewall không?** Trước hết kiểm tra MBean, include filter, pattern, rule order và metric relabeling; đường HTTP đã scrape thành công.

**7. Có thể lấy p99 latency chỉ từ <code>ProcessingTimeMillis</code> của một MBean không?** Không, trừ khi nguồn cung cấp dữ liệu phân phối cần thiết. Một số trung bình/tổng đơn lẻ không đủ để suy ra phân vị.

**8. Cấu hình agent <code>=9404:exporter.yaml</code> mặc định bind ở đâu trong 1.7.0?** <code>0.0.0.0:9404</code>; dùng dạng <code>=127.0.0.1:9404:exporter.yaml</code> nếu chỉ muốn loopback.

**9. Thêm agent vào JVM bị lỗi khởi động, Prometheus có thể cứu ứng dụng không?** Không. Đây là lỗi startup JVM/app; cần đọc logs và rollback JVM flags/config, không chỉ sửa Prometheus job.

**10. Khi JVM chạy trong container Compose khác Prometheus, target <code>localhost:9404</code> có đúng không?** Thường không. Dùng DNS service name và cổng container, ví dụ <code>legacy-app:9404</code>, trên mạng Compose có thể truy cập.

## 18. Tài liệu tham khảo chính thức

- [Prometheus JMX Exporter 1.7.0 — giới thiệu](https://prometheus.github.io/jmx_exporter/): mục tiêu, modes và luồng cấu hình.
- [JMX Exporter — Java agent](https://prometheus.github.io/jmx_exporter/deployment/java-agent/): artifact, cú pháp <code>-javaagent</code>, host/port và hành vi startup.
- [JMX Exporter — Standalone exporter](https://prometheus.github.io/jmx_exporter/deployment/standalone/): <code>hostPort</code>, <code>jmxUrl</code>, TLS và remote JMX/RMI.
- [JMX Exporter — Rules](https://prometheus.github.io/jmx_exporter/configuration/rules/): pattern đầu vào, rule order, type, name, value, labels và unit conversion.
- [JMX Exporter — Object Names and Attribute Filters](https://prometheus.github.io/jmx_exporter/configuration/object-names/): giới hạn MBeans/attributes và <code>excludeJvmMetrics</code>.
- [JMX Exporter — HTTP Server Configuration](https://prometheus.github.io/jmx_exporter/configuration/http-server/): metrics path, thread pool và request timeout.
- [JMX Exporter — Authentication và SSL](https://prometheus.github.io/jmx_exporter/configuration/authentication/): HTTP Basic authentication; xem thêm [SSL/TLS](https://prometheus.github.io/jmx_exporter/configuration/ssl/) cho HTTP và remote JMX.
- [JMX Exporter — Configuration Reference](https://prometheus.github.io/jmx_exporter/reference/configuration/): danh sách keys và giới hạn theo phiên bản 1.7.0.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>scrape_configs</code>, static/discovery targets và relabeling.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): định nghĩa metric/label, đơn vị cơ sở và cardinality.

**Kết luận:** đối với ứng dụng JVM chưa có <code>/metrics</code>, JMX Exporter là cầu nối thực dụng từ MBeans sang hệ sinh thái Prometheus. Hãy **chọn Java agent khi có thể**, cấu hình HTTP port với phạm vi truy cập phù hợp, giới hạn MBeans và rules, xác minh <code>/metrics</code> trước rồi xác minh <code>up</code> và metric thật trong Prometheus. Khi triển khai nhiều JVM, quy ước nhãn, đơn vị, cardinality và bảo mật cần được giữ nhất quán để TSDB, PromQL, recording/alerting rules và Grafana mang lại tín hiệu đáng tin cậy.
