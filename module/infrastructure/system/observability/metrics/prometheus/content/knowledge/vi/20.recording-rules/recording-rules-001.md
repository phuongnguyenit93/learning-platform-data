# Quy tắc ghi (recording rule) là gì và khi nào cần tính trước

Một dashboard Grafana có 20 panels. Mỗi panel cứ 30 giây lại chạy một biểu thức PromQL trên hàng chục nghìn series HTTP request từ nhiều pod. Khi 50 người cùng xem, nhiều truy vấn phải lặp lại phép <code>rate()</code>, <code>sum()</code> và tổng hợp histogram trên cùng những dữ liệu thô. Prometheus có thể phải đọc nhiều samples, sử dụng nhiều CPU/bộ nhớ và mất thời gian trả kết quả. **Recording rule** giúp thay đổi cách thực hiện: tính trước những biểu thức được dùng lại nhiều lần, ghi kết quả vào TSDB như những **time series mới**, rồi để dashboard/alert truy vấn các series ấy.

Nhưng không phải cứ thấy một truy vấn phức tạp là nên tạo rule. Rule chạy định kỳ **ngay cả khi không ai mở dashboard**, làm phát sinh thêm chi phí đánh giá và lưu trữ. Quy tắc ghi còn có độ phân giải thời gian cố định, có thể loại bỏ những nhãn quan trọng và **không tự tạo lại dữ liệu quá khứ**. Chọn sai đối tượng tính trước có thể che mất dữ liệu cần dùng khi điều tra sự cố.

Trong chương **Quy tắc ghi** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này hướng dẫn từ khái niệm, cách tính toán thực tế và cấu hình rule đến kiểm thử, triển khai, quan sát hiệu năng, kết nối Grafana/alerting và quyết định đầu tư vào precomputation cho hệ thống nhiều series/cardinality cao.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Định nghĩa đúng recording rule và vòng đời **đọc raw metrics → tính PromQL → lưu series mới → query lại**.
2. Phân biệt recording rule với **scrape**, **HTTP range query**, **alerting rule**, **dashboard transformation** và **query cache**.
3. Giải thích khi nào precompute giúp ích, khi nào việc tạo rule chỉ làm tăng tải hoặc đánh mất chiều dữ liệu.
4. Viết cấu hình <code>rule_files</code>, <code>groups</code>, <code>interval</code>, <code>record</code>, <code>expr</code>, <code>labels</code> với YAML hợp lệ.
5. Thiết kế tên metric và tập nhãn của recording series; hiểu <code>by</code>/<code>without</code>, Counter reset, tỷ lệ đúng trọng số và histogram.
6. Phân biệt <code>scrape_interval</code>, <code>evaluation_interval</code>, <code>group.interval</code>, cửa sổ <code>[5m]</code> và <code>query_range step</code>.
7. Xác minh rule đã load và có dữ liệu bằng <code>promtool</code>, Prometheus UI, API <code>/api/v1/rules</code> và truy vấn time series.
8. Kiểm soát rủi ro missed evaluation, staleness, truy vấn tốn kém, cardinality và thay đổi schema của recording series.
9. Biết quy trình phát hành, kiểm thử, đánh giá tác động và rollback trước khi đưa recording rule vào production.

## 2. Định nghĩa ngắn nhất

**Recording rule** là một quy tắc trong Prometheus: **cứ đến thời điểm đánh giá theo lịch, chạy một biểu thức PromQL và ghi kết quả của biểu thức đó dưới một tên metric mới**.

Ví dụ:

~~~yaml
groups:
  - name: api-throughput
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

Nếu đầu vào có hàng trăm pods của service <code>checkout</code> trong production, biểu thức có thể tạo **một kết quả tức thời** cho nhóm <code>{service="checkout",environment="prod"}</code>. Mỗi 30 giây, Prometheus lưu kết quả ấy thành sample của series:

~~~text
service:http_requests:rate5m{service="checkout",environment="prod"}  83.2
~~~

Giá trị <code>83.2</code> là **request/giây được trung bình trên cửa sổ 5 phút**, không phải 83,2 requests trong 30 giây và cũng không phải counter đã tăng từ lúc khởi động.

Sau khi rule đã có dữ liệu, dashboard chỉ cần:

~~~promql
service:http_requests:rate5m{service="checkout",environment="prod"}
~~~

Tức là đọc **series đã tính**, thay vì mỗi lần vẽ phải tính lại <code>sum by (...)(rate(raw_counter[5m]))</code> trên hàng trăm series gốc.

**Điểm cần nhớ:** đây là **ghi thêm time series** theo lịch, **không thay đổi** hay xóa dữ liệu raw đang được scrape. Nó cũng không “ghi kết quả từng HTTP request vào cơ sở dữ liệu” như một event log nghiệp vụ.

## 3. Luồng dữ liệu trước và sau khi có recording rule

~~~mermaid
flowchart TB
    APP["Exporter / Spring Boot / node exporter"] --> SCRAPE["Scrape mỗi 15s"]
    SCRAPE --> RAW["Prometheus TSDB: raw series<br/>instance, service, status..."]
    RAW --> DIRECT["Trước: Grafana/alert chạy<br/>sum(rate(raw[5m])) nhiều lần"]
    RAW --> EVAL["Recording rule group<br/>evaluate mỗi 30s"]
    EVAL --> RECORD["Prometheus TSDB: recording series<br/>service:http_requests:rate5m"]
    RECORD --> DASH["Sau: Grafana query tên recording metric"]
    RECORD --> ALERT["Alerting rule đọc recording metric"]
    RAW --> DEBUG["Drill-down/debug vẫn dùng raw series"]
~~~

Ghi nhận sự khác biệt:

| Trước khi tạo rule | Sau khi tạo rule |
|---|---|
| Dashboard chạy toàn biểu thức phức tạp khi cần xem | Rule chạy biểu thức trước theo lịch, dashboard đọc kết quả đã lưu |
| Không có thêm recording series | Có **thêm** recording series trong TSDB |
| Có thể thay <code>by</code>, window, nhãn ngay lúc query | Những chiều bị gộp và window gốc của rule **không thể đổi** trên series đã lưu |
| Mức chi tiết tùy raw data hiện có | Độ chi tiết của recording series phụ thuộc interval của rule |
| Chi phí chủ yếu vào lúc có truy vấn | Chi phí dịch một phần sang **mọi lần rule evaluation**, ngay cả khi không ai xem |
| Không cần vận hành rule | Phải kiểm thử, reload, giám sát và giữ ổn định tên/nhãn |

## 4. Bốn khái niệm gần giống nhưng không đồng nghĩa

| Cơ chế | Làm gì? | Có tạo time series mới trong TSDB? | Khi nào chạy? |
|---|---|---|---|
| **Scrape** | Đọc samples mới từ endpoint <code>/metrics</code> của target | **Có**, dưới tên metric được scrape | Theo <code>scrape_interval</code> |
| **Instant/range query** | Tính PromQL một/multiple evaluation timestamps | **Không** tự ghi lại kết quả làm metric | Khi client/API/dashboard gọi |
| **Recording rule** | Tính PromQL và ghi output dưới <code>record</code> | **Có** | Theo lịch rule group |
| **Alerting rule** | Đánh giá điều kiện, quản lý trạng thái pending/firing, gửi sang Alertmanager | Không tạo metric ứng dụng kiểu recording; Prometheus có metric trạng thái alert riêng | Theo lịch rule group |

**Query cache** ở phía Grafana, proxy hoặc backend khác thường chỉ tái sử dụng kết quả một số request trước trong giới hạn thời gian; nó không mặc nhiên ghi một metric mới để truy vấn bằng tên PromQL như recording rule. **Dashboard transformation** xử lý dữ liệu đã query ở phía hiển thị và không giảm phần chi phí Prometheus phải đọc raw samples của biểu thức gốc.

### Recording rule không phải Alertmanager

Một recording rule **không có <code>for</code>, <code>severity</code> hay <code>annotations</code> như một alert**, và không chủ động gửi notification. Nó chỉ lưu dữ liệu. Nếu muốn cảnh báo, viết **alerting rule** tiêu thụ recorded metric hoặc PromQL gốc:

~~~yaml
groups:
  - name: api-throughput-alert
    rules:
      - alert: ApiThroughputUnexpectedlyHigh
        expr: service:http_requests:rate5m{environment="prod"} > 1000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Lưu lượng API tăng cao ở {{ $labels.service }}"
~~~

Đây chỉ là ngưỡng minh họa; phải được xác định theo capacity và mục tiêu vận hành thực tế.

## 5. Vì sao việc tính trước có thể nhanh hơn?

Giả sử một biểu thức cho throughput service phải tính từ **20.000 raw series**. Dashboard có 10 panels/queries tương tự, làm mới 30 giây một lần; cùng dashboard được nhiều người mở.

Không có recording rule:

~~~text
Người dùng mở dashboard
  → Grafana hỏi query_range(...)
  → mỗi request chạy rate và sum trên raw Counter series
  → trả nhiều evaluation points
~~~

Có recording rule:

~~~text
Mỗi 30 giây Prometheus tự tính:
  20.000 raw series → sum(rate(...[5m])) → ví dụ 30 service series

Dashboard khi được mở:
  đọc service:http_requests:rate5m{...} (đã có samples trong TSDB)
~~~

**Lợi ích là tránh lặp phép tính nặng cho nhiều người tiêu thụ**, thường giảm tải truy vấn và độ trễ trả dashboard. Nhưng để ước lượng lợi ích phải đo: số series, samples đọc, tần suất dashboard refresh, thời gian query gốc, chi phí rule evaluation và số recording series mới.

Không có phép nhân đơn giản nào như “20.000/30 = nhanh hơn chính xác 667 lần”: engine có các tối ưu hóa, cache và giới hạn khác; recording rule còn tốn CPU định kỳ, ghi WAL/chunks, index và storage.

## 6. Khi nào nên tạo recording rule?

| Tình huống | Lý do nên cân nhắc | Gợi ý quyết định |
|---|---|---|
| Cùng biểu thức phức tạp xuất hiện ở nhiều dashboards/alerts | Phép tính lặp lại nhiều lần | **Nên** benchmark và precompute |
| Tính <code>rate()</code> trên rất nhiều series rồi aggregate thành ít nhãn service | Có thể giảm mạnh kích thước tập kết quả | **Nên** với tập nhãn output rõ |
| Tính histogram p95 từ hàng nghìn bucket series, dùng thường xuyên | Bucket aggregation tốn chi phí | Record buckets/rates phù hợp, hoặc p95 nếu không cần re-aggregate |
| Query lịch sử dài, dashboard xem vài tuần | Query raw trên nhiều mốc tốn tài nguyên | Có thể dùng recorded series có resolution/retention đáp ứng |
| Nhiều alerts dùng cùng numerator/denominator | Tránh tính lại và thống nhất cách tính | Record các thành phần cộng được |
| Query rất nhỏ, chỉ có vài series, dashboard ít dùng | Chi phí rule có thể vượt lợi ích | **Thường chưa cần** |
| Câu hỏi điều tra ad hoc thay đổi liên tục nhãn/window | Khó chọn output chuẩn để record | Dùng raw PromQL trước |
| Không xác định được ngữ nghĩa, nhãn và chủ sở hữu | Dễ tạo metric sai, không ai bảo trì | Chưa nên record |
| Hệ thống đang thiếu disk/TSDB head memory | Rule tạo thêm series | Đánh giá chi phí trước |
| Tính lại mọi thứ cho mỗi tenant hoặc ID người dùng | Có thể làm cardinality nổ | Không dùng label động; sửa mô hình đo |

Một tiêu chí thực dụng: tạo rule khi **ít nhất một biểu thức đã được chứng minh là đắt, thường xuyên được dùng lại, có nhãn/đơn vị ổn định và quan trọng về latency vận hành**. Nếu chỉ “cảm giác query dài”, hãy đo trước.

## 7. Khi nào **không** nên tính trước?

Recording rule có thể làm kết quả tồi hơn khi:

1. Query rẻ và hiếm khi được gọi, nhưng rule chạy 24/7.
2. Output giữ hầu hết nhãn raw nên số series ghi thêm gần bằng số series gốc.
3. Cần hỏi nhiều cửa sổ khác nhau, như <code>rate(...[1m])</code>, <code>[5m]</code>, <code>[1h]</code>, nhưng rule chỉ precompute một cửa sổ cố định.
4. Cần drill-down theo <code>route</code>, <code>instance</code>, <code>region</code> sau này nhưng rule đã loại chúng.
5. Cần bắt biến động rất ngắn, trong khi rule chỉ ghi một điểm mỗi phút.
6. Chưa kiểm soát chất lượng dữ liệu gốc: Counter reset bất thường, sai nhãn, thiếu scrape, bucket không tương thích.
7. Muốn “tăng thời gian lưu trữ” mà không có chính sách retention/storage phù hợp — recording rule **không tự mở rộng retention** của server.
8. Muốn đối soát chính xác giao dịch hoặc lập báo cáo tài chính; số liệu Counter được ngoại suy vẫn không thay thế event log/ledger.

Trước khi tạo rule, hãy thử query gốc với labels phù hợp, giảm cardinality từ instrumentation, điều chỉnh Grafana <code>step</code> hợp lý và xem dashboard có thực sự truy vấn dữ liệu dày hơn yêu cầu hay không.

## 8. Bộ đếm thời gian: scrape, rule, range selector và biểu đồ

Giả định cấu hình:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
~~~

Một rule group:

~~~yaml
groups:
  - name: api-throughput
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))
~~~

Một dashboard lại gọi HTTP range query với <code>step=1m</code>. Có **bốn ý nghĩa thời gian**:

| Thời lượng | Nơi xuất hiện | Câu hỏi mà nó trả lời |
|---|---|---|
| <code>scrape_interval: 15s</code> | Config scrape | Bao lâu thu một raw sample từ target? |
| <code>evaluation_interval: 1m</code> | Global config | Khoảng đánh giá mặc định cho groups **không khai báo interval riêng**? |
| <code>interval: 30s</code> | Rule group | Bao lâu chạy các rules trong group này một lần? |
| <code>[5m]</code> | PromQL <code>rate()</code> | Tại **mỗi lần đánh giá**, nhìn lại bao lâu raw Counter samples? |
| <code>query_range step=1m</code> | Grafana/API | Bao lâu đọc/vẽ lại một giá trị recorded trên chart? |

Rule group trên tạo một recorded sample khoảng mỗi **30 giây** nếu đánh giá thành công, dù scrape diễn ra mỗi 15 giây và biểu thức nhìn lại 5 phút. Query range có <code>step=1m</code> chỉ **đọc/đánh giá recorded series** mỗi phút; nó không khiến rule bắt đầu chạy theo lịch khác.

### Time line minh họa

~~~text
Raw scrape:        :00 :15 :30 :45 :00 :15 :30 :45 ...
Rule evaluation:   :00     :30     :00     :30     ...
Dashboard step:    :00             :00             ...
Rate window:       (t-5m, t] tại TỪNG lần rule chạy
~~~

**Không đặt <code>interval=1s</code> để lấy kết quả “real-time” khi target scrape mỗi 30 giây.** Phần lớn những lần đánh giá ấy vẫn dựa trên các raw samples cũ, làm tăng chi phí mà không tạo quan sát vật lý mới.

## 9. Cách Prometheus lưu recording series

Mỗi lần rule group chạy thành công, Prometheus:

1. Đánh giá <code>expr</code> tại timestamp được nhóm chọn.
2. Nhận kết quả instant vector (một hoặc nhiều phần tử) có giá trị và tập nhãn.
3. Gán **tên metric mới** từ trường <code>record</code> và áp các nhãn cấu hình ở rule/group nếu có.
4. Ghi các samples mới vào hệ thống lưu trữ cục bộ theo cơ chế TSDB.
5. Cho phép query từ API/PromQL bằng **tên metric mới** như với series khác.

Ví dụ giả định:

| Evaluation timestamp | Rule output | Sample được ghi |
|---|---|---|
| 12:00:00 | checkout/prod = 80 req/s | <code>service:http_requests:rate5m{service="checkout",environment="prod"} 80</code> |
| 12:00:30 | checkout/prod = 83 req/s | <code>... 83</code> |
| 12:01:00 | checkout/prod = 78 req/s | <code>... 78</code> |

Đây là samples **của một Gauge-like derived metric về tốc độ**, không phải các giá trị Counter tích lũy. Không dùng:

~~~promql
# SAI NGỮ NGHĨA: đây là một rate đã tính sẵn, có thể tăng và giảm.
rate(service:http_requests:rate5m[5m])
~~~

Muốn biết tốc độ cao nhất từ recorded rate một giờ:

~~~promql
max_over_time(service:http_requests:rate5m[1h])
~~~

Kết quả là **giá trị lớn nhất trong các recorded samples của rate 5 phút** ở một giờ, không phải peak request per-second tuyệt đối giữa các lần scrape/rule evaluation.

## 10. Cấu trúc YAML tối thiểu

Hai nơi cấu hình khác nhau:

**Tệp cấu hình chính Prometheus, ví dụ <code>prometheus.yml</code>:**

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

**Tệp rule riêng, ví dụ <code>/etc/prometheus/rules/health.rules.yml</code>:**

~~~yaml
groups:
  - name: target-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up)
~~~

Truy vấn kết quả:

~~~promql
job:up:sum
job:up:sum{job="prometheus"}
~~~

Ở đây <code>up</code> là Gauge 1 khi scrape thành công, 0 khi scrape thất bại, nên <code>job:up:sum</code> phản ánh **số targets hiện có up=1 tại một evaluation timestamp**, không phải tổng số targets dự kiến. Nếu job không còn series nào, result có thể vắng mặt chứ không trở thành 0.

**Quan trọng:** đường dẫn <code>rule_files</code> phải nhìn thấy được **từ tiến trình Prometheus** (ví dụ bên trong container), không phải chỉ tồn tại trên host. Nếu chạy bằng Docker/Kubernetes, cần mount file hoặc ConfigMap tương ứng. Những ví dụ YAML này là nội dung học tập, không có tệp nào khác trong repository được tạo/chỉnh bởi worker.

## 11. Các trường cấu hình rule group

| Trường | Vai trò | Lưu ý |
|---|---|---|
| <code>groups[].name</code> | Tên nhóm quy tắc, duy nhất trong tệp | Dùng để theo dõi health/evaluation của nhóm |
| <code>groups[].interval</code> | Lịch chạy của nhóm | Bỏ trống thì kế thừa <code>global.evaluation_interval</code> |
| <code>groups[].rules[].record</code> | Tên metric output | Phải là tên metric hợp lệ; tránh trùng với tên khác |
| <code>groups[].rules[].expr</code> | Biểu thức PromQL được tính | Nên tạo instant vector có semantics rõ |
| <code>groups[].rules[].labels</code> | Nhãn thêm/ghi đè cho output của rule | Có thể thay đổi danh tính và đè nhãn đã có |
| <code>groups[].labels</code> | Nhãn mặc định thêm vào output của rules trong group | Nhãn rule-specific có thể ghi đè nhãn group |
| <code>groups[].limit</code> | Giới hạn số series/alerts mà rule trong group tạo | Vượt giới hạn có thể khiến **toàn bộ output rule đó bị loại**, không phải chỉ cắt bớt |
| <code>groups[].query_offset</code> | Đánh giá group tại timestamp lùi về quá khứ | Có ích khi raw samples đến chậm; phụ thuộc phiên bản Prometheus |

Không coi <code>limit</code> như một cách “chọn 100 series tốt nhất”. Khi vượt giới hạn, Prometheus coi đó là **lỗi đánh giá rule**; bạn cần sửa cardinality/selector chứ không hy vọng nó tự giữ 100 series an toàn.

### Thứ tự rule trong group

Rules trong **cùng một group** được đánh giá **tuần tự**, với cùng một thời điểm đánh giá. Bạn có thể tạo recording series thứ nhất rồi để rule thứ hai dùng nó trong cùng group:

~~~yaml
groups:
  - name: api-rules
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )

      - alert: ApiRequestRateHigh
        expr: service:http_requests:rate5m{environment="prod"} > 1000
        for: 10m
        labels:
          severity: warning
~~~

**Đừng dựa vào thứ tự thực thi giữa các group khác nhau** để giả định rule B luôn đọc được sample mới nhất vừa được group A ghi cùng giây. Nhóm có thể được đánh giá song song, và các dependency xuyên group có thể đọc dữ liệu của evaluation trước. Khi có chuỗi phụ thuộc chặt, cần thiết kế group/order hoặc độ trễ đọc phù hợp.

## 12. Tên của recorded metric nên tự giải thích

Khuyến nghị chính thức của Prometheus dùng dạng:

~~~text
<aggregation_level>:<metric_name>:<operations>
~~~

Ví dụ:

~~~text
job:up:sum
service:http_requests:rate5m
service:http_request_duration_seconds:mean5m
service:http_requests:rate5m
~~~

Ý nghĩa:

- **Aggregation level**: phạm vi được nhóm, ví dụ <code>job</code>, <code>service</code>, <code>service_region</code>.
- **Metric name**: gợi lại metric nguồn và đơn vị, theo naming convention tổ chức.
- **Operations**: việc đã làm (ví dụ rate 5 phút, sum, mean); nên rõ cửa sổ và thứ tự các phép tính.

Không nhất thiết sao chép các tên ví dụ vào production. Cần thống nhất:

1. Metric ghi ra **đo đại lượng nào** và **đơn vị nào**?
2. Output còn những nhãn nào, nhãn đó có ổn định không?
3. Cửa sổ và lịch rule đã được ghi rõ chưa?
4. Có tồn tại recorded metric cùng tên và trùng label set do team khác tạo không?
5. Có consumer đang phụ thuộc tên cũ không?

Với Counter <code>http_requests_total</code>, giá trị <code>rate</code> đã không còn là Counter tích lũy nên thường **bỏ hậu tố <code>_total</code>** trong tên recording rate. Tránh đặt recorded rate có hậu tố <code>_total</code> rồi gây nhầm rằng có thể tiếp tục áp <code>rate</code> lên nó.

### Tại sao dấu hai chấm?

Dấu <code>:</code> là ký tự hợp lệ trong tên metric Prometheus và thường được dùng để phân biệt **metrics tính trước** với metrics exporter trực tiếp. Đây là **quy ước nhận diện**, không phải cú pháp bắt buộc để Prometheus biết một series có đến từ recording rule hay không.

## 13. Nhãn output là một hợp đồng dữ liệu

Giả sử raw Counter có:

~~~text
http_requests_total{
  job="api",
  service="checkout",
  environment="prod",
  region="ap-southeast-1",
  instance="pod-a",
  method="POST",
  code="200"
}
~~~

Query:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

chỉ giữ hai nhãn <code>service</code>, <code>environment</code> — bỏ <code>region</code>, <code>instance</code>, <code>method</code>, <code>code</code> và <code>job</code>. Nếu recorded series này được dùng làm alert, người trực không thể lấy lại <code>region</code> đã bị loại chỉ bằng cách thêm <code>by(region)</code> lên recorded metric.

### <code>by</code> và <code>without</code> là lựa chọn thiết kế

~~~promql
# Giữ đúng nhãn trong hợp đồng output.
sum by (service, environment) (
  rate(http_requests_total[5m])
)

# Bỏ hai nhãn replica, nhưng giữ NHỮNG NHÃN KHÁC đang có.
sum without (instance, pod) (
  rate(http_requests_total[5m])
)
~~~

Khuyến nghị naming/aggregation của Prometheus thiên về <code>without</code> có chủ đích để giữ các nhãn hữu ích như <code>job</code>. Tuy nhiên, trong hệ thống có nhiều nhãn động do deploy/discovery, <code>without</code> có thể **tự giữ nhãn mới**, gây tăng series output và thay đổi contract. <code>by</code> lại cho phép kiểm soát schema cứng nhưng có nguy cơ bỏ mất metadata quan trọng. Chọn một cách **có giải thích**, và đưa tập nhãn đầu ra vào kiểm thử.

### Nhãn cấu hình có thể ghi đè

~~~yaml
groups:
  - name: demo
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service, environment) (rate(http_requests_total[5m]))
        labels:
          owner_team: platform
~~~

Nhãn <code>owner_team: platform</code> được gắn vào mọi series output của rule này. Dùng nhãn cố định như vậy **chỉ khi tất cả series thực sự thuộc cùng owner**; nếu nhiều teams cùng được gộp, gắn một owner chung có thể làm Alertmanager gửi sai người. Giá trị labels ở rule có thể **ghi đè** nhãn trùng tên trên output, nên cần kiểm soát va chạm/nguồn metadata.

## 14. Counter: luôn xử lý reset trước khi aggregate

Một recording rule phổ biến:

~~~yaml
groups:
  - name: api-requests
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

Vì <code>http_requests_total</code> là Counter, phải gọi <code>rate()</code> cho **từng instance series** trước khi <code>sum</code>. Nếu một pod restart, Counter của nó reset về giá trị nhỏ; tính tổng các Counter trước rồi rate có thể che reset và tạo spike/số sai.

Sai:

~~~promql
# Không hợp lệ theo cú pháp range selector thông thường.
rate(sum by (service) (http_requests_total)[5m])
~~~

Cách viết lại bằng subquery có thể hợp lệ nhưng **vẫn sai hướng xử lý reset**:

~~~promql
# KHÔNG NÊN dùng cho nhiều Counter instances:
rate(
  (sum by (service) (http_requests_total))[5m:1m]
)
~~~

Recording rate có đơn vị **request/giây** và biến động lên xuống. Không dùng <code>increase(recorded_rate[5m])</code> để tính số requests vì recorded rate không phải Counter. Nếu thật sự cần số requests tăng trong một cửa sổ khác, hãy quay lại raw Counter và <code>increase(...[window])</code>, hoặc thiết kế một rule/cửa sổ chuyên biệt với semantics rõ.

## 15. Recording numerator/denominator thay vì chỉ ghi ratio

Giả sử cần mean HTTP duration theo service:

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Đây là mean **có trọng số theo số observations**, không phải trung bình đơn giản mean của từng pod. Có thể record hai thành phần:

~~~yaml
groups:
  - name: service-duration-components
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:sum_rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_sum{
              job="api"
            }[5m])
          )

      - record: service:http_request_duration:count_rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_count{
              job="api"
            }[5m])
          )
~~~

Sau đó:

~~~promql
# Đơn vị giây/observation (nếu metric duration nguồn là seconds).
service:http_request_duration_seconds:sum_rate5m
/
service:http_request_duration:count_rate5m
~~~

Lợi ích của việc record thành phần thay vì chỉ mean:

- Có thể giám sát **traffic tối thiểu** từ count-rate để tránh kết luận mạnh khi ít observations.
- Có thể re-aggregate đúng trọng số từ các thành phần **nếu vẫn còn tập nhãn cần dùng**.
- Nhiều dashboards/alerts dùng count-rate và duration-rate riêng mà không tính lại raw.

Ngược lại, nếu chỉ record mean từng pod rồi <code>avg by(service)(pod_mean)</code>, pods ít traffic có trọng số bằng pods nhiều traffic, làm mean toàn service sai. Tương tự, **record error count-rate và total count-rate**, sau đó chia; không lấy trung bình các error ratios của pods.

## 16. Histogram: ghi những gì để vẫn tính được p95?

### Classic histogram

Một classic histogram có các Counter buckets:

~~~text
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"}
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"}
http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"}
~~~

Để p95 theo service/environment còn đúng, cần giữ **nhãn <code>le</code>** ở bước aggregate buckets:

~~~yaml
groups:
  - name: service-duration-histogram
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (service, environment, le) (
            rate(http_request_duration_seconds_bucket{
              job="api"
            }[5m])
          )
~~~

Query từ recorded buckets:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m{
    environment="prod"
  }
)
~~~

**Bỏ <code>le</code> trước khi record thì mất cấu trúc bucket** và không còn cách phục hồi phân phối từ series đó. Nếu chỉ record p95 đã tính theo service, bạn có thể vẽ p95 đó nhưng **không thể** gộp p95 của nhiều services/regions để tái tạo p95 chung đúng trọng số.

### Native histogram

Nếu metric <code>http_request_duration_seconds</code> thực sự là **native histogram Counter**, phép rate trả histogram sample thay vì tập float buckets <code>_bucket{le=...}</code>:

~~~yaml
groups:
  - name: native-duration
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds{
              job="api"
            }[5m])
          )
~~~

Đọc recorded native histogram:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds:rate5m{
    environment="prod"
  }
)
~~~

Native histogram lưu bucket structure bên trong histogram sample; **không có nhãn <code>le</code>** như classic histogram. Cần kiểm tra tính tương thích bucket schemas và phiên bản Prometheus. Khi chuyển đổi giữa classic/native, không cộng **hai representations của cùng observations** vì sẽ đếm trùng.

## 17. Recording rule và độ chính xác thời gian

Một recorded series được tính mỗi 1 phút **không giữ lại mọi kết quả mà expression có thể tạo nếu được đánh giá mỗi 15 giây**. Ví dụ:

~~~promql
# Ghi rate 5 phút mỗi phút.
service:http_requests:rate5m

# Đọc đỉnh của những giá trị rate ĐÃ GHI trong 1 giờ.
max_over_time(service:http_requests:rate5m[1h])
~~~

Biểu thức thứ hai lấy đỉnh trong **các giá trị rate 5 phút được lưu**. Nếu có spike tồn tại giữa hai lần rule evaluation, nó có thể không có một điểm recorded đúng vào đỉnh spike; điều đó khác với mọi khả năng đánh giá raw PromQL ở độ phân giải dày hơn.

### Query range có step nhỏ không thể tái tạo độ phân giải đã mất

~~~text
Raw scrape: 15s
Recording rule interval: 1m
Grafana query_range step: 10s
~~~

Grafana có thể yêu cầu một evaluation point mỗi 10 giây, nhưng instant selector của recorded metric thường sẽ dùng **recorded sample gần nhất hợp lệ theo lookback** tại nhiều bước liên tiếp. Nó không tạo sample mới từ raw Counter ở các timestamp còn thiếu. Khi cần độ phân giải 15 giây thực sự, phải lấy raw data ở mức đó hoặc thiết kế recording interval đủ nhỏ và kiểm soát chi phí.

### Không có lịch sử trước lúc bật rule

Khi rule vừa được tạo, recorded series **chỉ có samples từ khi rule bắt đầu được đánh giá thành công**. Nếu mở Grafana “Last 30 days” sau khi mới bật rule hôm nay, phần lịch sử trước đó có thể hoàn toàn rỗng. Raw data trước đó vẫn có thể còn trong TSDB; recording series không tự được tính ngược cho mọi timestamp.

Prometheus có công cụ **backfill** dành cho quy trình vận hành có kiểm soát, nhưng đây là thao tác quản lý TSDB chuyên biệt, không phải bước mặc định khi thêm recording rule. Không tự tạo historical samples trên production chỉ để lấp biểu đồ mà chưa đánh giá storage, khoảng trùng lặp và phương án rollback.

## 18. Theo dõi chi phí tính trước: một ví dụ định lượng

Giả sử dashboard query nhiều lần:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Ta có những con số giả định để phân tích:

| Chỉ tiêu | Giá trị minh họa |
|---|---:|
| Số raw Counter series được chọn | 40.000 |
| Số series output sau tổng hợp | 50 |
| Số người dùng dashboard cùng lúc | 30 |
| Mỗi người làm mới cùng query | Mỗi 30 giây |
| Rule evaluation interval đề xuất | 30 giây |
| Số evaluation cycles của rule một giờ | 120 |
| Samples ghi ra mỗi giờ nếu luôn đủ 50 series | 50 × 120 = **6.000** |

Nếu người dùng đều thực sự truy vấn, biểu thức có thể được thực thi nhiều lần từ dashboards. Recording rule **chỉ thực thi một lần mỗi chu kỳ rule group** rồi thêm 50 samples vào TSDB. Đây là sự trao đổi có tiềm năng tốt khi có nhiều consumers và biểu thức gốc đắt.

Nhưng không được suy rằng “30 người = 30 lần chi phí Prometheus” trong mọi triển khai. Grafana hoặc query layer có thể cache/reuse kết quả, và mỗi panel có thể chọn time range/step khác nhau. Để ra quyết định thực tế, cần đo workload truy vấn thật và hiệu năng của biểu thức trên cluster.

### Quy đổi chi phí ghi

Với đúng 50 series output và rule interval 30 giây:

~~~text
50 series × (3600 giây / 30 giây) = 6.000 samples/giờ
6.000 × 24 = 144.000 samples/ngày
~~~

Số samples mới không bằng số bytes disk chính xác: TSDB dùng nén chunks, index, WAL, compaction và retention; cardinality của series và nhãn quyết định phần lớn overhead. Nếu ghi **40.000 series output** thay vì 50, chi phí sẽ khác một cách căn bản. Đó là lý do cần nhìn **số series output của expression**, không chỉ độ dài mã PromQL.

## 19. Quan sát độ trễ và tình trạng rule evaluation

Recording rule chỉ có ích nếu được đánh giá **đúng lịch, thành công và không quá đắt**.

Một số tình huống:

- **Evaluation thành công, nhanh:** output có samples đều theo interval.
- **Evaluation quá chậm:** chu kỳ group kế tiếp có thể bị bỏ lỡ, tạo gap trên recording series.
- **Expression lỗi hoặc chạm giới hạn:** rule ghi nhận lỗi; có thể không có output cho chu kỳ ấy.
- **Raw metrics đến chậm hoặc scrape bị mất:** expression có thể trả ít series, rỗng hoặc giá trị không phản ánh đúng thời điểm cần quan sát.
- **Group không được load:** API không thấy rule, dù YAML tồn tại trên disk.

Prometheus cung cấp thông tin trạng thái qua giao diện **Status → Rules** và API <code>/api/v1/rules</code>, bao gồm query, group, health và thời gian đánh giá (các trường chi tiết tùy phiên bản). Các metric tự giám sát của Prometheus giúp quan sát evaluation duration, failures và missed iterations.

Ví dụ PromQL kiểm tra chính hệ thống:

~~~promql
# Rule group bỏ lỡ evaluation vì xử lý quá chậm, trên Prometheus hỗ trợ metric này.
increase(prometheus_rule_group_iterations_missed_total[15m])

# Duration của lần evaluate rule group gần nhất (kiểm tra tên/nhãn theo version).
prometheus_rule_group_last_duration_seconds

# Số lần evaluation lỗi của rules (metric/labels có thể khác giữa versions).
increase(prometheus_rule_evaluation_failures_total[15m])
~~~

**Xác nhận metric name/label từ chính Prometheus bạn vận hành** trước khi dùng các truy vấn này làm cảnh báo: self-metrics có thể phát triển giữa các phiên bản. Nếu không tìm được metric, kiểm tra raw <code>/metrics</code>, không tự biến missing thành 0.

### Khi duration tiệm cận interval

Rule group interval 30 giây nhưng lần đánh giá tốn 27–35 giây là dấu hiệu nguy hiểm. Một nhóm không tự chạy chồng nhiều phiên đánh giá để “bù tiến độ”; các vòng theo lịch có thể bị bỏ lỡ nếu vòng trước chưa hoàn tất. Hãy xem cardinality, khối lượng samples, bộ lọc nhãn, số rules trong group, timeout và khả năng tách rule ở các groups phù hợp.

**Không đơn giản tăng interval vô hạn.** Làm vậy giảm tần suất tính nhưng cũng giảm độ phân giải dữ liệu và có thể làm alerts từ recorded series nhận tín hiệu chậm hơn. Cần cân đối độ chính xác, tốc độ cảnh báo và khả năng tính toán.

## 20. <code>query_offset</code> khi raw data đến chậm

Thông thường rule được đánh giá tại thời điểm group đang chạy. Nhưng nếu Prometheus nhận samples với độ trễ (ví dụ qua remote write receiver, scrape jitter hoặc một số pipeline), việc tính ngay “bây giờ” có thể bỏ sót raw samples mới chưa tới.

Một số phiên bản Prometheus cho phép:

~~~yaml
groups:
  - name: delayed-ingestion-rules
    interval: 1m
    query_offset: 2m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

<code>query_offset: 2m</code> yêu cầu evaluation group nhìn vào **timestamp đã lùi hai phút** để dữ liệu đến muộn có cơ hội hiện diện. Đây **không** phải delay theo thứ tự “chờ 2 phút rồi chạy” theo nghĩa đơn giản; nó thay timestamp mà query được đánh giá. Recorded series mang thời gian đã đánh giá tương ứng, nên có độ trễ khả dụng khi dashboard đọc.

**Không bật offset theo cảm tính** để sửa mọi hiện tượng “No data”. Phải kiểm tra timestamp, cách ingest, độ trễ raw samples, staleness và khả năng tương thích của phiên bản. Offset lớn hơn cần thiết làm chart/alert chậm. Nếu exporter không cung cấp Counter đúng cách, query offset không sửa semantics sai của metric.

## 21. Kiểm tra cú pháp bằng <code>promtool check rules</code>

Trước khi nạp một rule file, có thể chạy:

~~~bash
promtool check rules /etc/prometheus/rules/health.rules.yml
~~~

Lệnh kiểm tra parsing/định nghĩa rule theo phiên bản <code>promtool</code> được dùng. Khi hợp lệ thường trả exit code 0; khi lỗi trả mã khác 0 và thông điệp. Dùng phiên bản promtool tương thích với Prometheus deployment, đặc biệt khi sử dụng chức năng mới như native histogram hoặc <code>query_offset</code>.

Với toàn bộ Prometheus config:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Kiểm tra **cả rule files lẫn config chính**, vì rule YAML hợp lệ nhưng không có trong <code>rule_files</code> thì Prometheus sẽ **không load**. Ngược lại, <code>rule_files</code> đúng pattern nhưng container mount sai đường dẫn cũng có thể gây lỗi nạp.

### Cái gì chưa được bảo đảm sau lệnh check?

<code>promtool check rules</code> không chứng minh rằng:

- Metric tên <code>http_requests_total</code> **thật sự tồn tại** trong production.
- Labels <code>service/environment</code> có mặt trên mọi raw series.
- Query cost đủ nhẹ để chạy mỗi 30 giây.
- Tỷ lệ lỗi hay mean latency đã có **đúng semantics nghiệp vụ**.
- Histogram có <code>le</code> hoặc native histogram schemas tương thích.
- Rule đã được Prometheus **load thành công** sau khi file được deploy.

Hãy dùng **promtool unit tests + query thực + API runtime + quan sát tải** để bổ sung, không coi “YAML hợp lệ” là đủ nghiệm thu.

## 22. Unit test recording rule bằng <code>promtool test rules</code>

Prometheus hỗ trợ test rules độc lập bằng cách tạo raw input series và kỳ vọng output. Ví dụ nhỏ để kiểm tra rule <code>job:up:sum</code>.

**Ví dụ nội dung <code>health.rules.yml</code> trong một môi trường lab riêng:**

~~~yaml
groups:
  - name: target-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up)
~~~

**Ví dụ nội dung <code>health.test.yml</code> cùng thư mục:**

~~~yaml
rule_files:
  - health.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="demo",instance="demo-a"}'
        values: '1+0x4'
      - series: 'up{job="demo",instance="demo-b"}'
        values: '1+0x4'
    promql_expr_test:
      - expr: 'job:up:sum{job="demo"}'
        eval_time: 4m
        exp_samples:
          - labels: 'job:up:sum{job="demo"}'
            value: 2
~~~

Chạy:

~~~bash
promtool test rules health.test.yml
~~~

Hai input series có <code>up=1</code> ở các mốc 0, 1, 2, 3, 4 phút. Tại 4 phút, tổng theo <code>job="demo"</code> phải là **2**; nhãn <code>instance</code> không còn trong output.

### Những test nên bổ sung cho rule thực tế

| Trường hợp | Điều cần xác nhận |
|---|---|
| Hai Counter instance cùng tăng | Rule <code>sum(rate(...))</code> trả tốc độ mong đợi |
| Một instance reset giữa cửa sổ | Rate phải xử lý reset trước aggregation |
| Một instance/staging có nhãn khác | Không gộp sai service/environment |
| Series vắng mặt hoặc stale | Không tự chuyển mất dữ liệu thành số 0 giả |
| Denominator bằng 0 ở ratio | Có policy rõ cho no traffic và NaN/empty |
| Classic histogram bucket thiếu <code>le</code> | Kiểm thử biết khi nào không thể tính quantile |
| Tên/labels recording output | Bảo đảm đúng contract mà Grafana/alerts cần |
| Nhiều pods/outcomes có tỷ lệ khác nhau | Tổng numerator/denominator trước khi chia, không avg pod ratios |

Lưu ý: các block YAML trong tài liệu này là **nội dung minh họa để người học tự dựng lab**; worker không tạo các tệp <code>health.rules.yml</code>/<code>health.test.yml</code> trong repository. Chỉ tệp Markdown và trường status của YAML được giao mới được sửa.

## 23. Nạp rule và reload cấu hình an toàn

Một quy trình triển khai phổ biến:

1. Lưu cấu hình rule đã review vào đường dẫn container/host mà Prometheus đọc được.
2. Chạy <code>promtool check rules</code> và <code>promtool check config</code> trong môi trường tương thích.
3. Chạy unit tests; xác minh query PromQL gốc/expected series labels trong staging.
4. Bảo đảm <code>rule_files</code> trong cấu hình chính đã include file.
5. Deploy file và kích hoạt reload theo quy trình hệ thống.
6. Xác minh UI/API rule đã load, health là <code>ok</code>, recorded series xuất hiện.
7. Theo dõi query latency, evaluation duration/failures, series count, disk/retention và tác động lên alerts.

Prometheus có thể reload cấu hình/rule files thông qua tín hiệu <code>SIGHUP</code>. Nếu Prometheus được khởi động với <code>--web.enable-lifecycle</code>, endpoint quản trị:

~~~bash
# Chỉ chạy khi môi trường cho phép reload HTTP và đã kiểm tra cấu hình.
curl -fsS -X POST 'http://localhost:9090/-/reload'
~~~

Trong container, có thể sử dụng cơ chế lifecycle của operator/deployment hoặc signal tới tiến trình theo runbook riêng. **Đừng bật <code>--web.enable-lifecycle</code> ra public Internet** chỉ để tiện lab; reload là hành động thay đổi cấu hình và phải được bảo vệ bằng network/access controls.

### Điều gì xảy ra khi rule file lỗi?

Prometheus kiểm tra cấu hình rule trước khi áp dụng. Nếu reload gặp rule file không hợp lệ, các thay đổi lỗi **không được áp dụng như thể thành công**. Hãy xem logs, API trạng thái và rules đang load; **không** tuyên bố deploy thành công chỉ vì HTTP call được gửi.

**Không cần restart Prometheus** chỉ để mỗi lần chỉnh rule nếu cơ chế reload đã được cấu hình đúng. Tuy nhiên, việc mount ConfigMap/volume, operator reconciliation và reload trigger tùy môi trường; cần tuân thủ phương thức quản lý của deployment thay vì sửa container bằng tay.

## 24. Xác minh rule đã được load bằng UI và HTTP API

Prometheus cung cấp API:

~~~bash
# Chỉ liệt kê recording rules đang load.
curl -fsS 'http://localhost:9090/api/v1/rules?type=record'

# Xem configuration hiện đang có hiệu lực trên server.
curl -fsS 'http://localhost:9090/api/v1/status/config'

# Query series vừa được ghi: chỉ trả data nếu rule chạy và đủ input.
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=job:up:sum{job="prometheus"}'
~~~

Trong API <code>/rules</code>, xem <code>groups</code>, tên rule, <code>query</code>, <code>health</code>, <code>interval</code>, file path và lỗi đánh giá nếu có. Tên/chi tiết các trường phản hồi có thể thay đổi theo phiên bản API.

### Vì sao API thấy rule nhưng query không có dữ liệu?

- Rule mới load nhưng **chưa đến lần evaluate đầu tiên**.
- Expression không match raw metrics/labels.
- Với <code>rate(...[5m])</code>, Counter series chưa có đủ raw samples.
- Group evaluate lỗi, timeout hoặc vượt series limit.
- Output label set không đúng query selector của bạn.
- Truy vấn nhầm Prometheus replica hoặc datasource khác.
- Rule đã bị xóa/đổi tên, historical data đang ngắt hoặc stale.

Đọc API rule và PromQL output là **hai kiểm tra riêng**: một bên xác minh định nghĩa đang load, bên kia xác minh series đang thực sự được ghi và còn trong TSDB.

### Grafana không cần sửa exporter để dùng rule

Sau khi recorded metric tồn tại, Grafana Prometheus datasource query trực tiếp:

~~~promql
service:http_requests:rate5m{
  service="checkout",
  environment="prod"
}
~~~

Bạn không cần bắt Spring Boot xuất thêm metric tên có dấu hai chấm; chính **Prometheus rule engine** tạo recording series. Nếu chạy nhiều Prometheus replicas/tenants hoặc remote-read backends, phải kiểm tra data source Grafana đang chỉ về **nơi có recording series**.

## 25. Lỗi thường gặp khi mới dùng recording rules

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Tệp rule có trên disk nhưng UI không thấy | Chưa khai báo <code>rule_files</code>, mount sai, chưa reload | Xem <code>/api/v1/status/config</code>, logs, rule path |
| <code>promtool check rules</code> PASS nhưng rule trống | Input metric/labels không tồn tại hoặc thiếu samples | Query <code>expr</code> gốc bằng instant API tại mốc hiện tại |
| Recording rate có các đoạn bằng nhau | Rule interval thưa hơn Grafana step | Kiểm tra lịch evaluation và raw scrape |
| Dashboard lịch sử trước hôm tạo rule bị rỗng | Rule không tự backfill quá khứ | Dùng raw query cho lịch sử hoặc kế hoạch backfill riêng |
| Rule chạy chậm, có gap | Query nhiều series, subquery quá dày, miss interval | Đo evaluation duration và missed iterations |
| TSDB tăng sau triển khai | Recording series bổ sung, quá nhiều labels output | Đếm series mới; review <code>by/without</code> |
| P95 tính sai/rỗng | Classic histogram bị bỏ <code>le</code> | Record bucket rates với <code>le</code>, kiểm tra bucket config |
| Tỷ lệ lỗi sai trọng số | Record mỗi pod error ratio rồi avg | Record error-rate và total-rate, aggregate rồi chia |
| Alert không thấy <code>owner_team</code> | Recording đã bỏ owner label | Thiết kế output contract từ đầu; không đoán metadata |
| Alert chạy chậm hơn kỳ vọng | Rule interval, query_offset, alert evaluation/for cộng độ trễ | Kiểm tra thời điểm samples và các chu kỳ |
| Rule giới hạn output gây lỗi | <code>limit</code> nhỏ hơn số series thực | Kiểm soát cardinality, không chỉ tăng limit vô hạn |
| Cùng tên metric xuất hiện từ hai rules | Va chạm tên và tập nhãn | Kiểm tra quy ước ownership, lặp nhóm và dedup |
| Counter vừa restart tạo spike | Cộng raw Counter trước rate | <code>rate</code> từng instance trước <code>sum</code> |
| Recorded ratio có NaN/Inf | Denominator 0 hoặc missing | Dùng traffic guard/absence policy |
| Thay <code>rate5m</code> thành <code>rate1h</code> nhưng tên cũ | Thay nghĩa metric mà không đổi contract | Version/rename rule, update dashboard/alerts |
| Đổi nhãn làm alerts ngừng firing | Alert selector/vector matching không còn match | Test labels và migration theo giai đoạn |

## 26. Quy trình chẩn đoán từng bước

Khi rule “đã bật” nhưng dashboard chậm hoặc data sai, tiến hành:

1. **Xác nhận rule đang được load:** UI Rules hoặc API <code>/api/v1/rules?type=record</code>.
2. **Kiểm tra health và lỗi evaluation:** API, logs, self-metrics.
3. **Query expression gốc trực tiếp** tại một thời điểm xác định để có baseline.
4. **Query recorded metric** gần timestamp rule evaluation tương ứng.
5. **So tập nhãn:** <code>job/service/environment/region/owner_team</code> còn đúng không?
6. **So đơn vị:** original rate/giây, increase theo window, mean seconds/observation; tên rule có nói đúng không?
7. **So thời gian:** scrape interval, evaluation interval, rate window, query range step, query offset và lookback.
8. **Kiểm tra missing/staleness:** nếu raw đầu vào vắng mặt, recorded metric có thể mất; đừng biến no data thành 0.
9. **Kiểm tra cardinality/cost:** số raw series matched, số recorded series, thời gian evaluate, TSDB head/WAL.
10. **Kiểm tra consumers:** Grafana, alerting rules, API clients và các hệ thống downstream vẫn dùng đúng tên metric không?
11. **Đối chiếu p95/ratio:** có đang avg của avg/quantile hay không, classic histogram có giữ <code>le</code> không?
12. **Nếu mới deploy:** kiểm tra mốc rollout, phiên bản cấu hình đã load và quyết định rollback nếu SLO/dashboard bị ảnh hưởng.

## 27. Lab A — Truy vấn gốc và recorded metric ở local Prometheus

**Môi trường giả định:** Prometheus có self-scrape <code>job="prometheus"</code> tại <code>localhost:9090</code>. Các ví dụ ghi YAML chỉ minh họa trong bài; khi thực hành ngoài worker, sử dụng môi trường lab được phép thay đổi.

### Bước 1 — Kiểm tra dữ liệu nguồn

~~~bash
curl -fsS 'http://localhost:9090/-/ready'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

Nếu không có series, xác minh tên job/target bằng API Targets rồi thay selector theo môi trường. Không giả định job luôn tên <code>prometheus</code>.

### Bước 2 — Viết rule tối giản

~~~yaml
groups:
  - name: target-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up)
~~~

Lưu file theo quy trình của lab, khai báo trong <code>rule_files</code>, validate và reload theo hướng dẫn ở trên.

### Bước 3 — So kết quả

~~~promql
# Truy vấn gốc, kết quả theo job tại thời điểm hiện tại.
sum by (job) (up)

# Truy vấn recorded metric (có độ phân giải theo rule interval).
job:up:sum
~~~

Nếu query ở **cùng một thời điểm** không đúng mốc rule evaluation, hai giá trị có thể khác vì raw data đã thay đổi sau lần rule chạy. So tốt nhất tại thời điểm/nhãn có thể đối chiếu, và xét thời gian cập nhật của recorded series.

### Bước 4 — Xem lịch sử sau khi bật

~~~bash
# Dùng khoảng thực sự có dữ liệu sau lúc rule bắt đầu ghi.
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=job:up:sum' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s'
~~~

Khoảng thời gian trên chỉ minh họa hình thức API, **không bảo đảm có dữ liệu** trên server của người học. HTTP range query đánh giá selector của recorded series ở nhiều timestamps; nó **không** chạy lại expression từ raw Counter/up ở mỗi timestamp.

## 28. Lab B — Khi nào precompute rate theo service?

Giả sử có ứng dụng xuất Counter:

~~~text
http_requests_total{job="api",service="checkout",environment="prod",instance="pod-a"}
http_requests_total{job="api",service="checkout",environment="prod",instance="pod-b"}
http_requests_total{job="api",service="payments",environment="prod",instance="pod-c"}
~~~

### Bước 1 — Đo query gốc

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api",environment="prod"}[5m])
)
~~~

Quan sát số input series, số output series, độ trễ query và tần suất sử dụng của dashboard. Chỉ cân nhắc rule khi đã có cơ sở tải/cost.

### Bước 2 — Viết recording rule

~~~yaml
groups:
  - name: service-request-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="api", environment="prod"
            }[5m])
          )
~~~

Không lưu lại dưới tên <code>http_requests_total</code> vì đây là kết quả **rate**, không phải Counter.

### Bước 3 — Xác minh sau khi rule được load

~~~promql
service:http_requests:rate5m{environment="prod"}

count(service:http_requests:rate5m{environment="prod"})

max_over_time(
  service:http_requests:rate5m{environment="prod"}[1h]
)
~~~

Kết quả <code>count(...)</code> ở đây là số **recorded series đang hiện diện**, không phải số request/giây. <code>max_over_time</code> là đỉnh recorded rate 5 phút đã quan sát được trong 1 giờ.

### Bước 4 — Đánh giá lợi ích và rủi ro

| Câu hỏi | Kỳ vọng kiểm tra |
|---|---|
| Dashboard query từ series đã record nhanh hơn không? | Đo latency p50/p95 trên cùng phạm vi dữ liệu |
| Evaluation có hoàn tất trước interval không? | Xem duration và missed iterations |
| Số recording series có thấp hơn nhiều raw series không? | Đếm theo labels, không chỉ số metric names |
| Drill-down còn cần raw instance/route không? | Giữ raw data; không dùng recording series thay thế |
| Cửa sổ rate 5m có đủ nhạy với cảnh báo? | So spikes với raw query ở độ phân giải cần thiết |
| Có tách production với staging đúng không? | Kiểm tra labels output và selectors |

**Tiêu chí PASS:** quy trình cho thấy một recorded series được viết đều, đúng tên/nhãn/đơn vị, có lợi ích đo được hoặc mục tiêu vận hành rõ, không tạo cardinality không kiểm soát và không làm alerts/dashboards đọc sai semantics.

## 29. Lab C — Tỷ lệ lỗi có trọng số đúng qua nhiều pods

Pod-a có 100 request, 10 lỗi; pod-b có 900 requests, 9 lỗi. Hai tỷ lệ riêng:

~~~text
Pod-a: 10/100 = 10%
Pod-b:   9/900 = 1%

Trung bình hai tỷ lệ pod: (10% + 1%) / 2 = 5,5%  [SAI cho service]
Tỷ lệ theo mọi requests: (10+9)/(100+900) = 19/1000 = 1,9% [ĐÚNG]
~~~

Thay vì record một ratio cho mỗi pod rồi <code>avg</code>, hãy record **hai thành phần** có thể cộng:

~~~yaml
groups:
  - name: service-error-ratio-components
    interval: 30s
    rules:
      - record: service:http_errors:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              code=~"5.."
            }[5m])
          )

      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total[5m])
          )
~~~

Sau đó:

~~~promql
service:http_errors:rate5m
/
service:http_requests:rate5m
~~~

Nếu numerator không có series khi chưa từng có 5xx, phép chia có thể **không trả kết quả cho nhóm ấy**, dù denominator dương. Hãy xác định policy instrumentation/absence phù hợp, thay vì tự kết luận no data = 0. Nếu muốn ratio “success trong mọi requests”, phải định nghĩa loại thành công/eligible attempts với cùng tập nhãn.

## 30. Triển khai theo giai đoạn và rollback

Một quy trình thay đổi phù hợp với production:

| Giai đoạn | Việc làm | Cổng kiểm tra |
|---|---|---|
| **Thiết kế** | Chọn query đã có nhu cầu; định nghĩa tên, đơn vị, labels, window | Metric contract và owner được xác nhận |
| **Đo baseline** | Ghi query latency, series matched, số consumers | Có bằng chứng precompute đáng giá |
| **Validate** | <code>promtool check config/rules</code>, unit tests | Cú pháp và các case dữ liệu quan trọng PASS |
| **Staging** | Load file bằng deployment pipeline, query output | Labels/đơn vị/evaluation như dự kiến |
| **Canary** | Cho một dashboard dùng recorded series | So với raw query, đo chi phí và gap |
| **Triển khai** | Bật rộng, cấu hình alert nhận recording series | Theo dõi performance, disk và missing data |
| **Bảo trì** | Monitor evaluation failures, rename/migrate khi đổi semantics | Có runbook và người phụ trách |
| **Rollback** | Đưa consumer về raw query hoặc phiên bản rule trước | Không ngừng điều tra vì mất raw dữ liệu |

### Đổi tên/nhãn không phải sửa nội bộ vô hại

Nếu một recording rule đang tên <code>service:http_requests:rate5m</code> được đổi từ <code>[5m]</code> sang <code>[1h]</code> mà giữ nguyên tên, metric sẽ **thay đổi ngữ nghĩa** giữa lịch sử trước và sau deploy. Grafana hoặc alert tiếp tục chạy mà không nhận ra đơn vị/cửa sổ đã đổi.

Cách an toàn hơn:

1. Tạo **recording series mới** có tên và contract thể hiện <code>rate1h</code>.
2. Để nó có đủ dữ liệu qua một số chu kỳ; test output và dependencies.
3. Chuyển dashboard/alert theo giai đoạn.
4. Ngừng rule cũ khi chắc chắn không còn consumer; chú ý samples cũ có thể vẫn xuất hiện trong truy vấn lịch sử cho đến khi retention hết.
5. Ghi lại điều chỉnh SLO, tên metric, labels và rollback plan.

Nếu rule mới có output cardinality quá cao hoặc alert sai, ưu tiên **đưa consumer về biểu thức raw an toàn/phiên bản ghi cũ** theo runbook; không tùy tiện xóa dữ liệu TSDB để “undo” một lần ghi sai.

## 31. Bài tập tự đánh giá và đáp án

### Bài 1 — Định nghĩa

Recording rule là gì?

**Đáp án:** một quy tắc đánh giá PromQL theo lịch group và **ghi kết quả dưới tên metric mới** thành time series trong TSDB.

### Bài 2 — Khác range query

Grafana vẽ <code>sum(rate(requests_total[5m]))</code> 24 giờ có tự tạo recording series không?

**Đáp án:** không. Query range đánh giá biểu thức tại nhiều timestamps nhưng không tự lưu kết quả dưới tên recording metric.

### Bài 3 — Đúng thời điểm?

Scrape 15s, group interval 1m, expression <code>rate(counter[5m])</code>. Rule chạy bao lâu một lần?

**Đáp án:** mỗi **1 phút** theo interval group; ở mỗi lần đánh giá, <code>rate</code> nhìn lại **5 phút raw samples**.

### Bài 4 — Output có gì?

<code>sum by(service,environment)(rate(http_requests_total[5m]))</code> ghi tên <code>service:http_requests:rate5m</code>. Output có giữ <code>instance</code> không?

**Đáp án:** không. <code>by</code> chỉ giữ <code>service</code>, <code>environment</code>; nếu cần instance, phải dùng raw Counter hoặc một recording contract khác.

### Bài 5 — Counter reset

Vì sao phải <code>rate()</code> trước <code>sum()</code>?

**Đáp án:** để phát hiện reset **từng instance** trước khi aggregation. Tính rate của tổng raw Counter có thể che reset.

### Bài 6 — Tại sao không có 30 ngày lịch sử?

Rule mới chạy được 1 giờ nhưng Grafana yêu cầu Last 30 days.

**Đáp án:** recording series không tự backfill; chỉ có samples từ các lần rule đã chạy, trừ khi có quy trình backfill riêng.

### Bài 7 — Rule thay cache được không?

**Đáp án:** rule ghi một metric mới theo lịch vào TSDB; cache thường lưu kết quả query tạm thời. Chúng khác semantics và chi phí.

### Bài 8 — Giới hạn nhãn

<code>sum without(instance)(rate(v[5m]))</code> thêm nhãn <code>pod</code> sau deploy, có chắc vẫn một series/service?

**Đáp án:** không. <code>without(instance)</code> giữ <code>pod</code>, có thể làm tăng nhóm/recorded series.

### Bài 9 — P95

Record p95 từng pod rồi lấy <code>avg by(service)</code> có ra p95 toàn service không?

**Đáp án:** không. Với classic histogram cần aggregate bucket rates cùng <code>le</code> trước khi tính p95; không thể gộp phân vị bằng trung bình đơn giản.

### Bài 10 — Ratio

Pod-a 10/100 lỗi, pod-b 9/900 lỗi. Tỷ lệ toàn service?

**Đáp án:** <code>(10+9)/(100+900)=1,9%</code>, không phải trung bình tỷ lệ pod 5,5%.

### Bài 11 — Alerting

Recording rule có <code>for: 10m</code> và tự gửi notification không?

**Đáp án:** không. <code>for</code> là thuộc tính của alerting rule; alert cần Alertmanager hoặc kênh notification phù hợp.

### Bài 12 — Số series tăng

Raw 40.000 series, recording rule output 50 series và chạy mỗi 30s. Rule tạo khoảng bao nhiêu samples/ngày nếu đủ dữ liệu?

**Đáp án:** <code>50 × 2 lần/phút × 60 × 24 = 144.000 samples/ngày</code>, chưa tính overhead khác.

### Bài 13 — Rate recorded như Counter?

<code>rate(service:http_requests:rate5m[5m])</code> có đúng để lấy requests/giây không?

**Đáp án:** không. Recorded metric này **đã** là requests/giây, có thể giảm; dùng trực tiếp. <code>rate</code> lần nữa sẽ sai ngữ nghĩa.

### Bài 14 — Group limit

Nếu <code>limit</code> là 100 nhưng rule sinh 200 series, Prometheus có tự giữ 100 series đầu?

**Đáp án:** không. Vượt limit có thể khiến **toàn bộ output của rule bị loại** và rule evaluation báo lỗi.

### Bài 15 — Missing evaluation

Rule group chạy mất 40s nhưng <code>interval=30s</code>. Chuyện gì xảy ra?

**Đáp án:** một hoặc nhiều scheduled evaluations có thể bị bỏ lỡ, gây gap trong recorded series; cần đo duration/missed iterations và giảm chi phí hoặc điều chỉnh kiến trúc.

### Bài 16 — Query offset

<code>query_offset: 2m</code> dùng để làm gì?

**Đáp án:** đánh giá expressions theo timestamp lùi về quá khứ để nguồn dữ liệu đến chậm có cơ hội được nhận đủ. Nó tạo độ trễ sẵn có, không phải giải pháp cho Counter/labels sai.

### Bài 17 — Nạp rule

<code>promtool check rules</code> PASS có chứng minh server đã load rule chưa?

**Đáp án:** chưa. Cần kiểm tra <code>rule_files</code>, reload, API <code>/api/v1/rules</code> và recorded metric thực.

### Bài 18 — Hiệu năng

Một query trên 10 series chỉ được gọi mỗi tuần, có cần recording rule chạy mỗi 30s?

**Đáp án:** thường không. Rule chạy 24/7 và ghi samples liên tục có thể tốn hơn query gốc; benchmark theo workload.

### Bài 19 — Không còn region

Recorded series <code>service:http_requests:rate5m</code> chỉ giữ nhãn service/environment. Có thể vẽ throughput theo region từ series ấy không?

**Đáp án:** không. Phải query raw data hoặc tạo recording series khác giữ region.

### Bài 20 — Đổi cửa sổ

Thay rule <code>rate[5m]</code> thành <code>rate[1h]</code> nhưng vẫn ghi tên <code>...:rate5m</code> có an toàn không?

**Đáp án:** không. Tên và semantics không còn khớp; nên tạo contract mới, chuyển consumers có kiểm soát và theo dõi giai đoạn migration.

## 32. Checklist đánh giá trước khi triển khai

| Kiểm tra | Câu hỏi nghiệm thu |
|---|---|
| **Mục tiêu** | Có benchmark hoặc nhiều consumers dùng lại query thật không? |
| **PromQL** | Expression gốc đã đúng Counter/Gauge/histogram semantics? |
| **Đơn vị** | Rate/giây, mean seconds, ratio, bucket rate được đặt tên đúng? |
| **Nhãn** | Nhãn output, owner, environment, region có đúng contract không? |
| **Tần suất** | Scrape/evaluation/step/range windows có được phân biệt? |
| **Chi phí** | Đã ước lượng series đầu ra, samples/ngày, query cost và storage? |
| **Giới hạn** | <code>limit</code>, query timeout, missed evaluation có runbook? |
| **Tương thích** | Cú pháp YAML, native histogram/query_offset phù hợp phiên bản? |
| **Validation** | <code>promtool check rules/config</code> và unit tests đạt? |
| **Load** | Rule xuất hiện ở UI/API sau reload? |
| **Readback** | Recorded metric có samples, nhãn/đơn vị/giá trị đúng tại các mốc? |
| **Lịch sử** | Consumer biết recorded series không có lịch sử trước ngày bật? |
| **Tính toán tỷ lệ** | Numerator/denominator được aggregate trước khi chia? |
| **Histogram** | Classic giữ <code>le</code>, native đúng schema? |
| **Bảo trì** | Owner, naming convention, versioned rollout và rollback rõ? |
| **Bảo mật** | Không bật lifecycle API công khai; không tạo labels định danh người dùng? |

## 33. Tài liệu chính thức và kết luận

Tài liệu nên tham khảo để triển khai thực tế:

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cú pháp <code>groups/record/expr</code>, interval, limit, query offset, thứ tự đánh giá và reload.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): tên <code>level:metric:operations</code>, lựa chọn phép tính và cách aggregate tỷ lệ/mean.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>rule_files</code>, <code>global.evaluation_interval</code>, reload và cấu hình liên quan.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): <code>promtool check rules</code>, config validation và các tiện ích kiểm tra.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): định dạng dữ liệu test, <code>promql_expr_test</code> và cách chạy <code>promtool test rules</code>.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/rules?type=record</code>, truy vấn instant/range, status config/TSDB.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): endpoint <code>/-/reload</code> và yêu cầu bật web lifecycle.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): phân biệt recording và alerting, <code>for</code>, labels và annotations.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): aggregate bucket rates, mean latency và sai lầm khi lấy trung bình phân vị.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, retention và quy trình backfill có kiểm soát.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query đã tính trước, Grafana step và dashboard time range.

**Kết luận:** recording rule là cơ chế **tính trước một biểu thức PromQL theo lịch và ghi kết quả thành metric mới trong Prometheus TSDB**. Nó phù hợp khi **cùng một phép tính nặng, lặp lại thường xuyên, có tên/nhãn/đơn vị ổn định** được nhiều dashboards hoặc alerts tiêu thụ. Không nên dùng rule chỉ vì expression dài, không định nghĩa được mục tiêu, hoặc muốn có dữ liệu lịch sử tự động. Giá trị đổi lại là **chi phí evaluation/ingest/storage**, độ phân giải cố định và khả năng mất chiều dữ liệu sau aggregation. Hãy xác định metric contract, tính <code>rate</code> trước <code>sum</code> cho Counter, bảo toàn thành phần cộng được cho ratio/histogram, kiểm tra bằng <code>promtool</code>, quan sát <code>/api/v1/rules</code> và đo lợi ích thực tế trước khi đưa rule vào hệ thống giám sát vận hành.
