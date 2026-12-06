# Tách trách nhiệm giữa Prometheus Server, Alertmanager và dashboard

Trong hệ thống giám sát, một biểu đồ không đồng nghĩa với một cảnh báo, và một cảnh báo đang ở trạng thái *firing* không đồng nghĩa với việc người trực đã nhận được thông báo. Để thiết kế và xử lý sự cố đúng chỗ, cần phân biệt rõ ba trách nhiệm: **Prometheus Server thu thập, lưu trữ và đánh giá dữ liệu; Alertmanager quyết định cách chuyển cảnh báo đến người nhận; dashboard giúp con người quan sát và điều tra.**

Bài học thuộc phần **Kiến trúc** của module **OBSERVABILITY_METRICS_PROMETHEUS**, tập trung vào luồng metrics chuỗi thời gian, scrape, discovery, relabeling, PromQL, recording/alerting rules, TSDB và tích hợp Grafana. Sau bài học, người học có thể giải thích dữ liệu đi qua từng thành phần, đặt cấu hình ở đúng nơi và xác định điểm lỗi khi biểu đồ hoặc thông báo hoạt động bất thường.

## 1. Sơ đồ tổng thể và ranh giới trách nhiệm

~~~mermaid
flowchart LR
    APP["Ứng dụng / exporter<br/>HTTP /metrics"]
    SD["Service discovery<br/>và relabeling"]
    PROM["Prometheus Server<br/>scrape · TSDB · PromQL · rules"]
    AM["Alertmanager<br/>route · group · inhibit · silence"]
    DEST["Kênh nhận cảnh báo<br/>email / chat / on-call / webhook"]
    GRAF["Grafana / dashboard<br/>panel · Explore · biến · phân quyền"]
    USER["Người vận hành"]

    SD -->|"danh sách target"| PROM
    PROM -->|"HTTP scrape (pull)"| APP
    APP -.->|"metrics response"| PROM
    PROM -->|"alert instances (firing/resolved)"| AM
    AM -->|"notifications"| DEST
    GRAF <-->|"PromQL qua HTTP API"| PROM
    USER --> GRAF
    USER -.->|"xem, silence, kiểm tra route"| AM
~~~

Đường truy vấn dashboard và đường gửi cảnh báo là **hai nhánh độc lập** xuất phát từ Prometheus. Khi Grafana bị lỗi, Prometheus vẫn có thể scrape và Alertmanager vẫn có thể gửi thông báo. Khi Alertmanager bị lỗi, các biểu đồ vẫn có thể hiển thị metrics, nhưng đường chuyển cảnh báo đến người trực có thể bị gián đoạn.

| Thành phần | Đầu vào | Việc phải làm | Đầu ra | Không phải trách nhiệm chính |
|---|---|---|---|---|
| **Prometheus Server** | Target từ service discovery/static config; metrics HTTP | Scrape, relabel, lưu TSDB, thực thi PromQL, recording rules và alerting rules | Time series, kết quả truy vấn, alert instances | Phân ca trực, nhóm thông báo, gửi email/chat |
| **Alertmanager** | Alert instances do Prometheus hoặc nguồn cảnh báo tương thích gửi tới | Route, group, deduplicate, inhibit, silence; gửi và lặp lại thông báo theo chính sách | Notification tới receiver | Scrape metrics, lưu TSDB, chạy PromQL để phát hiện ngưỡng |
| **Dashboard (thường là Grafana)** | Kết quả query từ Prometheus hoặc data source khác | Hiển thị số liệu, tương quan các tín hiệu, lọc và điều tra | Panel, bảng, biểu đồ, dashboard dùng chung | Là kho metrics gốc hoặc là điều kiện bắt buộc để Prometheus phát alert |

Ứng dụng và exporter **phát lộ metrics**, thường tại endpoint <code>/metrics</code>; chúng không tự động gửi metrics vào Alertmanager. Grafana cũng không cần đọc trực tiếp endpoint của mọi ứng dụng: Prometheus là lớp thu thập và truy vấn trong kiến trúc điển hình.

## 2. Prometheus Server: lấy mẫu, lưu chuỗi thời gian và xác định điều kiện cảnh báo

### 2.1. Lấy mẫu và chuẩn hóa nhãn

Prometheus dùng mô hình **pull**: định kỳ gọi HTTP tới các target trong cấu hình scrape. Target có thể được khai báo tĩnh hoặc phát hiện từ Kubernetes, file, DNS, cloud service discovery... Với mỗi chu kỳ scrape, Prometheus đọc các mẫu metric, gắn nhãn và ghi những mẫu hợp lệ vào TSDB cục bộ.

Một số điểm quyết định nằm trong Prometheus:

1. <code>scrape_configs</code> xác định **job**, target, đường dẫn, khoảng lấy mẫu và các tùy chọn giao tiếp.
2. **Service discovery** tạo danh sách target tiềm năng; <code>relabel_configs</code> xử lý nhãn và có thể giữ/bỏ target **trước khi scrape**.
3. <code>metric_relabel_configs</code> áp dụng lên những mẫu metric đã scrape, **trước khi lưu**; không thay thế target relabeling.
4. Chuỗi thời gian được nhận diện bằng **tên metric cùng tập nhãn**. Nhãn thay đổi có thể tạo chuỗi mới, ảnh hưởng dung lượng TSDB, RAM và tốc độ query.
5. Prometheus tạo metric <code>up</code> cho target được scrape: <code>1</code> khi scrape thành công, <code>0</code> khi scrape thất bại. Nếu target biến mất khỏi service discovery thì chuỗi <code>up</code> tương ứng có thể không còn tồn tại; đây không phải tình huống giống <code>up == 0</code>.

Ví dụ, <code>http_requests_total{job="api",instance="api:8080",status="500"}</code> biểu diễn bộ đếm HTTP 500 tại một target. Không nên gắn <code>user_id</code>, request ID hoặc URL chứa giá trị động thành nhãn: mỗi giá trị khác nhau có thể làm tăng cardinality rất mạnh.

### 2.2. TSDB, PromQL và các rule

**TSDB** là nơi Prometheus lưu các mẫu theo thời gian cùng chỉ mục nhãn. PromQL dùng để đọc và tổng hợp các chuỗi đó. <code>rate()</code> tính tốc độ tăng trung bình trên mỗi giây của counter trong một khoảng thời gian; các phép <code>sum by (...)</code>, <code>histogram_quantile()</code> hoặc phép toán giữa vector giúp tạo tín hiệu có ý nghĩa vận hành.

Prometheus cũng tự đánh giá hai loại rule tại khoảng thời gian cấu hình:

- **Recording rule** chạy PromQL và ghi kết quả thành chuỗi thời gian mới. Ví dụ, tính sẵn request/giây cho dashboard có lượng người xem lớn.
- **Alerting rule** chạy PromQL để xác định một tập chuỗi có vi phạm điều kiện hay không. Điều kiện có thể ở trạng thái *pending* trong thời gian <code>for</code>, sau đó thành *firing* và được gửi tới Alertmanager.

Đây là khác biệt quan trọng: **ngưỡng cảnh báo và khoảng <code>for</code> được xác định tại alerting rule của Prometheus**, còn địa chỉ người nhận, giờ lặp thông báo và việc tạm tắt thông báo thuộc Alertmanager. Cấu hình Alertmanager không thể biến một PromQL sai thành đúng.

Prometheus có trang expression browser và các trang kiểm tra target/rule/alert, nhưng chức năng trực quan hóa chuyên sâu thường do Grafana đảm nhận.

## 3. Alertmanager: điều phối thông báo sau khi điều kiện đã được phát hiện

Alertmanager nhận các **alert instance** kèm nhãn, annotation và trạng thái. Với mỗi alert, nó dùng nhãn để áp dụng cây **routing**, ghép các alert liên quan thành một nhóm, hạn chế thông báo trùng, rồi chuyển tới receiver phù hợp.

Các chức năng thường dễ nhầm với rule của Prometheus:

| Chức năng tại Alertmanager | Tình huống vận hành |
|---|---|
| **Routing** | Alert có nhãn <code>team="backend"</code> được đưa tới kênh trực của backend; severity cao có thể có route riêng. |
| **Grouping** | Nhiều instance của cùng sự cố được gửi thành một thông báo thay vì mỗi instance một thông báo. |
| **Deduplication** | Alertmanager nhận biết các alert trùng hoặc đã gửi gần đây để giảm gửi lặp không cần thiết. |
| **Inhibition** | Khi có cảnh báo <code>critical</code> phù hợp, có thể chặn thông báo <code>warning</code> liên quan theo nhãn ghép. |
| **Silence** | Tạm ngừng thông báo cho các alert khớp nhãn trong khoảng bảo trì; điều kiện cảnh báo vẫn có thể firing ở Prometheus. |
| **Notification timing** | <code>group_wait</code> chờ gom nhóm ban đầu; <code>group_interval</code> điều tiết thông báo khi nhóm thay đổi; <code>repeat_interval</code> quy định nhắc lại khi còn firing. |

**Inhibition** là chính sách tự động dựa trên một alert nguồn đang active; **silence** là quy tắc tạm thời theo matcher và thời hạn. Cả hai ảnh hưởng đến **notification**, không xóa chuỗi metric và không làm alerting rule ngừng đánh giá.

Alertmanager không lưu lịch sử metrics trong TSDB và không tính <code>rate()</code>. Nó có trạng thái phục vụ việc gửi thông báo, như thông tin silence và notification log, nhưng trạng thái này không thay thế dữ liệu lịch sử Prometheus. Trong hệ thống có nhiều Prometheus replica cùng gửi alert, Alertmanager có thể phối hợp để giảm gửi trùng; không nên hiểu đó là cam kết *exactly once* ở mọi trường hợp lỗi mạng.

## 4. Dashboard: truy vấn dữ liệu để quan sát và chẩn đoán

Grafana thường được cấu hình **Prometheus data source**, sau đó mỗi panel thực hiện PromQL qua HTTP API của Prometheus. Ví dụ:

~~~promql
sum by (job) (rate(http_requests_total{job="api"}[5m]))
~~~

Panel này cho biết thông lượng request/giây trong cửa sổ 5 phút. Trên cùng dashboard, có thể đặt panel tỷ lệ lỗi 5xx, thời gian đáp ứng, mức sử dụng tài nguyên và bảng các instance gặp sự cố. Thay đổi thời gian hiển thị, biến <code>job</code>/<code>instance</code>, bước truy vấn và cách tổng hợp có thể làm biểu đồ khác đi **mà dữ liệu gốc và điều kiện alert không hề thay đổi**.

Phân biệt ba trường hợp:

- **Dashboard trống:** cần kiểm tra time range, PromQL, nhãn, data source, quyền truy cập, rồi mới kết luận metrics bị mất.
- **Dashboard hiển thị lỗi cao nhưng không có notification:** kiểm tra alerting rule đang đánh giá ở Prometheus, thời gian <code>for</code>, trạng thái pending/firing và route/silence ở Alertmanager.
- **Có notification nhưng dashboard chưa biểu diễn đúng sự cố:** kiểm tra panel dùng đúng metric/nhãn/aggregation, refresh interval và khoảng thời gian hay chưa.

Grafana hiện có khả năng **Grafana Alerting** để đánh giá rule và gửi cảnh báo theo cấu hình riêng. Đó là **một kiến trúc cảnh báo khác**: nếu dùng Grafana Alerting thì xác định rõ bộ máy nào chịu trách nhiệm đánh giá rule, notification policy nào được sử dụng và có bị tạo thông báo trùng với Prometheus alerting rules hay không. Trong luồng kiến trúc của bài này, **Prometheus đánh giá alerting rule; Alertmanager chuyển thông báo; Grafana hiển thị**.

## 5. Một ví dụ xuyên suốt: API có tỷ lệ HTTP 5xx cao

Giả sử dịch vụ <code>api</code> xuất metric <code>http_requests_total</code>, có nhãn <code>status</code> (ví dụ <code>200</code>, <code>500</code>). Mục tiêu là hiển thị traffic trên Grafana và thông báo cho backend nếu **tỷ lệ 5xx vượt 5% liên tục 10 phút**, đồng thời traffic đạt trên 1 request/giây để tránh cảnh báo nhiễu khi chỉ có vài request.

### Bước 1 — Prometheus biết scrape ở đâu và gửi alert đi đâu

Ví dụ nội dung <code>prometheus.yml</code>:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/api.yml

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    static_configs:
      - targets: ["api:8080"]

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

Các hostname chỉ mang tính minh họa và phải phân giải được **từ nơi tiến trình Prometheus chạy**. Trong môi trường động, có thể thay <code>static_configs</code> bằng service discovery và relabeling. <code>scrape_interval</code> là chu kỳ lấy mẫu; <code>evaluation_interval</code> là chu kỳ đánh giá rule, không phải chu kỳ làm mới biểu đồ Grafana.

### Bước 2 — Prometheus tính recording rule và đánh giá điều kiện

Ví dụ nội dung <code>/etc/prometheus/rules/api.yml</code>:

~~~yaml
groups:
  - name: api.rules
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total{job="api"}[5m]))

      - record: job:http_requests_5xx:rate5m
        expr: sum by (job) (rate(http_requests_total{job="api",status=~"5.."}[5m]))

      - alert: ApiHigh5xxRatio
        expr: |
          (
            job:http_requests_5xx:rate5m
            /
            job:http_requests:rate5m
          ) > 0.05
          and on (job)
          job:http_requests:rate5m > 1
        for: 10m
        labels:
          severity: warning
          team: backend
        annotations:
          summary: "API có tỷ lệ lỗi 5xx vượt 5%"
          description: "Tỷ lệ lỗi cao kéo dài ít nhất 10 phút khi traffic > 1 req/s."
~~~

Hai recording rule tạo ra chuỗi request/giây và 5xx/giây theo <code>job</code>. Alerting rule lấy tỷ số giữa chúng, yêu cầu mẫu số đủ traffic và duy trì điều kiện trong 10 phút. Vì các rule được đánh giá theo chu kỳ, mốc chuyển từ *pending* sang *firing* phụ thuộc lần đánh giá tiếp theo; không phải một đồng hồ chính xác tới từng mili giây.

Đây là ví dụ cho **một job API**. Khi triển khai thực tế, nên quyết định ngưỡng, lưu lượng tối thiểu và chiều tổng hợp theo <code>cluster</code>, <code>namespace</code> hoặc <code>service</code> để tránh gộp các môi trường không liên quan. Nếu instrumentation dùng nhãn <code>code</code> thay vì <code>status</code>, phải sửa truy vấn cho đúng metric thực tế. Khi mẫu số không có dữ liệu, phép chia sẽ không tự sinh cảnh báo "dịch vụ biến mất"; cần một rule kiểm tra scrape hoặc sự vắng mặt của series.

### Bước 3 — Alertmanager quyết định gửi ai, khi nào

Ví dụ nội dung <code>alertmanager.yml</code>:

~~~yaml
route:
  receiver: general
  group_by: [alertname, job]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: backend
      matchers:
        - team="backend"

receivers:
  - name: general
    webhook_configs:
      - url: https://notify.example.test/general
  - name: backend
    webhook_configs:
      - url: https://notify.example.test/backend
~~~

Hai URL <code>example.test</code> chỉ là **địa chỉ mẫu, không phải dịch vụ gửi notification hoạt động sẵn**. Trong hệ thống thật, thay bằng receiver đã triển khai, bảo vệ thông tin xác thực và kiểm tra khả năng kết nối từ Alertmanager. Alert có <code>team="backend"</code> đi theo route backend; các alert không khớp dùng receiver mặc định <code>general</code>.

### Bước 4 — Dashboard truy vấn cùng tín hiệu để điều tra

Trong Grafana, thiết lập data source Prometheus (ví dụ <code>http://prometheus:9090</code> nếu Grafana và Prometheus nằm trong cùng mạng DNS nội bộ). Dùng query sau cho panel tỷ lệ lỗi:

~~~promql
100 *
(
  job:http_requests_5xx:rate5m
  /
  job:http_requests:rate5m
)
~~~

Đơn vị panel là **percent (0–100)**. Có thể hiển thị thêm <code>job:http_requests:rate5m</code> để đối chiếu traffic. **Panel không phát thông báo** trong luồng này: nó chỉ đọc kết quả của các recording rule mà Prometheus đã tính.

### Dòng thời gian của một sự cố

~~~mermaid
sequenceDiagram
    participant S as API / exporter
    participant P as Prometheus Server
    participant A as Alertmanager
    participant G as Grafana
    participant O as Người trực
    loop Mỗi 15 giây
      P->>S: GET /metrics
      S-->>P: Counters, gauges, histogram...
      P->>P: Ghi TSDB
    end
    loop Mỗi 30 giây
      P->>P: Recording rules và alerting rules
    end
    Note over P: Tỷ lệ 5xx > 5%, traffic > 1/s
    Note over P: Pending trong 10 phút liên tục
    P->>A: Alert ApiHigh5xxRatio firing
    A->>A: Route, group, deduplicate, kiểm tra silence
    A->>O: Gửi notification sau thời gian gom nhóm
    G->>P: Query PromQL cho panel
    P-->>G: Dữ liệu chuỗi thời gian
    O->>G: Mở dashboard để điều tra
~~~

Trong thực tế, Grafana có thể truy vấn Prometheus bất kỳ lúc nào, kể cả trước khi alert xuất hiện. Lệnh gửi từ Prometheus đến Alertmanager cũng được lặp trong thời gian alert đang active để duy trì trạng thái; sơ đồ rút gọn thành một lần gửi cho dễ đọc.

## 6. Xử lý sự cố: xác định đúng thành phần trước khi sửa

| Triệu chứng | Kiểm tra đầu tiên | Thành phần cần xử lý |
|---|---|---|
| Target vẫn được khám phá nhưng <code>up == 0</code> | Trang **Status → Targets**; endpoint, DNS, TLS, network, timeout | Exporter, kết nối scrape, cấu hình scrape ở Prometheus |
| Không còn thấy target hoặc nhãn mong đợi | Service discovery, <code>relabel_configs</code>, nhãn và bộ lọc | Discovery/relabeling tại Prometheus |
| Target khỏe nhưng không thấy metric | Endpoint <code>/metrics</code>, tên metric, <code>metric_relabel_configs</code>, phạm vi thời gian | Instrumentation và ingestion tại Prometheus |
| Query rất chậm hoặc Prometheus dùng nhiều RAM | Cardinality, truy vấn range dài, số lượng sample, recording rules, TSDB | Thiết kế metric, query và tài nguyên Prometheus |
| Dashboard báo "No data" | Data source, PromQL, biến, time range, quyền truy cập, panel transformations | Grafana và/hoặc endpoint query của Prometheus |
| Panel vượt ngưỡng nhưng alert vẫn *inactive/pending* | Biểu thức alert, label matching, <code>for</code>, rule evaluation, traffic gate | Alerting rule tại Prometheus |
| Alert *firing* ở Prometheus nhưng không có tin nhắn | Kết nối Prometheus → Alertmanager; route, matcher, receiver, silence, inhibition, lỗi delivery | Alertmanager và đường notification |
| Nhận nhiều thông báo lặp | Nhãn alert, <code>group_by</code>, timing, nhiều nguồn đánh giá/HA, chính sách receiver | Alertmanager và cách tổ chức alert |
| Grafana ngừng chạy nhưng vẫn nhận notification | Dashboard không truy cập được; kiểm tra health của Grafana | Grafana; đường cảnh báo độc lập vẫn hoạt động |
| Prometheus ngừng chạy và không ai được báo | Rule không còn được đánh giá; cần giám sát Prometheus từ bên ngoài, cơ chế watchdog hoặc replica phù hợp | Kiến trúc độ sẵn sàng của hệ thống giám sát |

**Lưu ý về mất target:** <code>up{job="api"} == 0</code> chỉ báo scrape thất bại đối với chuỗi <code>up</code> vẫn tồn tại. Để phát hiện **không còn bất kỳ chuỗi** <code>up</code> nào của job, có thể dùng:

~~~promql
absent(up{job="api"})
~~~

Biểu thức này hữu ích để kiểm tra toàn bộ job biến mất, nhưng không tự động xác định từng replica bị thiếu nếu còn replica khác. Khi kiểm tra một replica cụ thể, cần cân nhắc discovery, danh sách target kỳ vọng hoặc nguồn kiểm soát số lượng replica.

## 7. Thiết kế vận hành: sẵn sàng cao, hiệu năng và phân quyền

**Phân công trách nhiệm vận hành.** Nhóm sở hữu ứng dụng chịu trách nhiệm instrument đúng metric và nhãn; nhóm phụ trách Prometheus định nghĩa scrape, retention, recording/alerting rules và tài nguyên TSDB; nhóm phụ trách Alertmanager bảo trì route, receiver và lịch silence; nhóm xây dashboard bảo đảm query, visualisation và quyền xem phản ánh đúng nghiệp vụ. Một tổ chức có thể để cùng một nhóm quản lý cả ba, nhưng trách nhiệm kỹ thuật vẫn riêng biệt.

**Độ sẵn sàng cao.** Hai Prometheus replica scrape cùng target và đánh giá cùng rule có thể giảm rủi ro một server hỏng, nhưng mỗi replica thường có TSDB cục bộ riêng. Alertmanager có thể chạy thành cụm để phối hợp trạng thái silence và notification. Việc chạy HA không tự động hợp nhất TSDB; nếu cần lưu lịch sử lâu hoặc truy vấn nhiều cụm, thiết kế thêm lưu trữ/query backend phù hợp (chẳng hạn giải pháp nhận <code>remote_write</code>). Grafana sẽ query data source được cấu hình, không thay thế cơ chế lưu giữ đó.

**Chi phí dữ liệu.** Nhãn có cardinality cao làm tăng số series ở **Prometheus** ngay khi ingest, rồi ảnh hưởng đến độ trễ PromQL, recording rules và panel Grafana. Trước khi bổ sung nhãn, hỏi xem nó có tập giá trị hữu hạn, có cần thiết để tổng hợp và có tạo series theo từng request/người dùng hay không. Tránh dùng dashboard để "sửa" việc instrument sai bằng các query quá nặng.

**Bảo mật và kiểm soát thay đổi.** Hạn chế quyền truy cập các API cấu hình/quản trị và endpoint quản lý, bảo vệ luồng mạng bằng TLS/xác thực phù hợp, giữ token receiver ngoài tài liệu công khai, phân quyền dashboard và quyền tạo silence. Việc ai được chỉnh alert threshold, ai được tắt notification và ai chỉ được xem panel nên được xác định rõ để hạn chế mất cảnh báo ngoài ý muốn.

## 8. Thực hành kiểm chứng ranh giới

Có thể thực hành trong một môi trường thử nghiệm với Prometheus, Alertmanager, Grafana và một API/exporter:

1. **Xác nhận thu thập:** truy cập Prometheus **Status → Targets**, tìm target <code>api:8080</code>; truy vấn <code>up{job="api"}</code> và metric request counter.
2. **Xác nhận rule:** kiểm tra file cấu hình và rule trước khi áp dụng bằng <code>promtool check config prometheus.yml</code> và <code>promtool check rules api.yml</code>; xem trang **Status → Rules** và **Alerts** để nhận diện *inactive*, *pending*, *firing*.
3. **Xác nhận delivery:** kiểm tra cấu hình Alertmanager bằng <code>amtool check-config alertmanager.yml</code>; tạo lỗi 5xx có kiểm soát trong môi trường thử nghiệm, quan sát alert ở Prometheus, sau đó kiểm tra route, receiver và notification ở Alertmanager. Với URL mẫu ở trên, phải thay endpoint thật để nhận tin.
4. **Xác nhận dashboard:** dùng Grafana Explore hoặc một panel với query tỷ lệ lỗi; đối chiếu giá trị với Prometheus expression browser ở cùng khoảng thời gian và cùng bộ lọc nhãn.
5. **Thử cách ly lỗi:** tắt truy cập Grafana trong môi trường thử nghiệm; kiểm tra scrape và alert vẫn tiếp tục. Sau đó tạo silence tại Alertmanager và xác nhận alert vẫn có thể *firing* trong Prometheus trong khi notification bị chặn.

Kết quả mong đợi: sau mỗi phép thử, có thể chỉ rõ **thành phần sở hữu hành vi**, vị trí cấu hình, vị trí kiểm tra trạng thái và ảnh hưởng thực tế khi thành phần đó gặp lỗi.

### Tự kiểm tra

1. **Muốn đổi ngưỡng từ 5% lên 10%:** sửa biểu thức **alerting rule tại Prometheus**, không sửa route của Alertmanager.
2. **Muốn gửi cảnh báo severity critical tới nhóm on-call khác:** sửa **route/receiver tại Alertmanager**, không đổi query biểu đồ.
3. **Muốn hiển thị tỷ lệ lỗi trong 24 giờ thay vì 1 giờ:** sửa **time range/panel tại dashboard**, không cần đổi <code>scrape_interval</code>.
4. **Muốn tăng khả năng giữ metrics dài hạn:** xem xét **TSDB retention và kiến trúc lưu trữ metrics**, không tăng <code>repeat_interval</code> của Alertmanager.
5. **Muốn bảo trì mà không bị gọi liên tục:** tạo **silence tại Alertmanager** trong thời hạn phù hợp; alerting rule vẫn được đánh giá để giữ khả năng theo dõi tình trạng thực tế.

Ghi nhớ luồng kiến trúc: **exporter → Prometheus (scrape, TSDB, PromQL, rules) → Alertmanager (notification)**, còn **Grafana → Prometheus (query)** để hiển thị và điều tra. Phân định được hai nhánh này là nền tảng để mở rộng hệ thống quan sát mà vẫn biết rõ dữ liệu, cảnh báo và trải nghiệm vận hành được kiểm soát ở đâu.
