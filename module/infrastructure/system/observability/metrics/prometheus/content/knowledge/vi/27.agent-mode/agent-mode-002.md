# Những thành phần giữ lại hoặc bị lược bỏ so với Server mode

## Mục tiêu học tập

Prometheus có hai cách triển khai từ cùng một binary: **Server mode** phục vụ thu thập, lưu trữ, truy vấn và đánh giá rules; **Agent mode** tập trung vào **service discovery → scrape → remote write** để chuyển metrics tới một hệ thống lưu trữ/truy vấn trung tâm.

Một nhầm lẫn phổ biến là xem Agent như “Prometheus Server nhỏ hơn, giữ mọi tính năng chỉ giảm RAM”. Đây là một **thay đổi trách nhiệm kiến trúc**. Agent vẫn chủ động kéo metrics từ exporters và dùng cấu hình discovery/scrape quen thuộc, nhưng **không cung cấp TSDB cục bộ có thể truy vấn, không chạy recording rules hoặc alerting rules cục bộ**. Những trách nhiệm bị lược bỏ phải được đảm nhiệm bởi remote backend và hệ thống vận hành đi kèm.

Bài thuộc chương **Chế độ Agent** trong mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`. Người học đã biết mô hình time series, scrape/discovery, relabeling, PromQL, rules, TSDB, Grafana và cardinality; bài này kết nối các thành phần ấy khi thay một Prometheus Server bằng một agent chuyên thu thập.

Học xong, bạn có thể:

1. Liệt kê chính xác **thành phần giữ lại**, **thành phần bị lược bỏ** và **thành phần chuyển về trung tâm**.
2. Vẽ dòng dữ liệu từ exporter tới Agent WAL, remote-write queue, remote storage, PromQL, Grafana và alerting.
3. Phân biệt **Agent WAL làm bộ đệm chuyển tiếp** với **Server TSDB có block/index cho truy vấn lịch sử**.
4. Biết vì sao bật `--agent` không biến một Server có nhiều rule files thành “Agent vẫn chạy rules”.
5. Viết và kiểm tra cấu hình `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, `remote_write`.
6. Chọn cờ `--storage.agent.path` và retention Agent phù hợp; không nhầm với `storage.tsdb.retention.*`.
7. Diễn giải giới hạn web UI/API của Agent mà không suy “không còn trang Targets” hoặc “vẫn query được vì có HTTP listener”.
8. Chẩn đoán sender queue/backpressure, receiver unavailable, mất kết nối, WAL truncation và khoảng trống dữ liệu.
9. Thiết kế HA, nhãn phân biệt nguồn, credential/TLS và giám sát độc lập.
10. Đánh giá khi nào nên chọn Agent, Server, hoặc phối hợp cả hai.

**Phạm vi:** Những phát biểu về CLI/API trong bài dựa trên tài liệu Prometheus Agent Mode và CLI hiện hành, có ghi rõ các khác biệt với tài liệu cũ. Các cấu hình, URL, số liệu và mốc thời gian dùng để giảng dạy đều là **ví dụ**, không phải những thay đổi đã được thực thi trên hệ thống thật.

## 1. Một binary, hai nhiệm vụ vận hành khác nhau

### 1.1. Server mode: thu thập đồng thời phục vụ dữ liệu

Server mode có thể thực hiện một hoặc nhiều vai trò:

- Tìm targets qua service discovery và relabeling.
- Scrape metrics qua HTTP và ingest samples vào TSDB head.
- Ghi WAL, tạo các persisted blocks, compaction và áp dụng retention local.
- Trả instant/range queries qua PromQL và HTTP Query API.
- Đánh giá recording rules, lưu metric kết quả.
- Đánh giá alerting rules, gửi alerts tới Alertmanager.
- Có thể cấu hình remote write để gửi data tới backend khác.
- Cung cấp web UI, danh sách targets, service discovery, config/runtime/flags và self-metrics.

Trong triển khai nhỏ, một Server đủ cho dashboard và alerts. Trong triển khai nhiều clusters hoặc hàng nghìn targets, một lớp scrape phân tán có thể phù hợp hơn.

### 1.2. Agent mode: chỉ làm phần thu thập và chuyển tiếp

Agent vẫn:

- Tìm exporters/targets qua cùng hệ thống service discovery.
- Scrape sử dụng cùng các semantics về scrape interval, timeout, protocol, labels, metric naming và relabeling.
- Thực hiện `relabel_configs` và `metric_relabel_configs` theo cấu hình hợp lệ.
- Ghi dữ liệu vào **Agent-specific WAL**, giữ tạm khi cần.
- Dùng `remote_write` và các queues/shards để truyền dữ liệu đến remote-write receiver.
- Xuất thông tin targets, discovery, config, build/runtime, logs và self-metrics phù hợp cho quan sát chính agent.

Agent không cung cấp **local PromQL queries**, **recording rules**, **alerting rules** hay **Server TSDB blocks/index để truy vấn**. Query/rules/alerting cần được triển khai ở một tầng backend khác.

Theo tài liệu Prometheus, Agent là **một operational mode trong binary Prometheus**, không phải một exporter, Prometheus client library hay một service bắt buộc phải viết bằng ngôn ngữ khác.

### 1.3. Sơ đồ trách nhiệm

~~~mermaid
flowchart LR
    subgraph "Edge / Kubernetes cluster"
      A["Application / Exporters"]
      D["Service Discovery"]
      R["Target Relabeling"]
      S["Prometheus Agent<br/>Scrape & Metric Relabel"]
      W["Agent WAL<br/>temporary buffer"]
      Q["Remote Write<br/>queues/retries"]
      A --> S
      D --> R --> S
      S --> W --> Q
    end
    subgraph "Central observability"
      B["Remote Write Receiver<br/>(compatible backend)"]
      T["Storage + Query Engine"]
      RR["Recording / Alerting Rules"]
      G["Grafana / PromQL clients"]
      AM["Alertmanager / notifications"]
      Q --> B --> T
      T --> RR --> AM
      T --> G
    end
~~~

Đây là **sơ đồ vai trò**, không áp đặt rằng mọi backend remote đều có sẵn query engine và ruler. Một receiver chỉ nhận Remote Write nhưng **không có lưu trữ/truy vấn/rules** chưa thay thế được chức năng Server. Từng thành phần ở “central observability” cần được chọn, cấu hình và vận hành có chủ đích.

## 2. Bảng so sánh từng thành phần: giữ, bỏ, chuyển đi

| Chức năng | Prometheus Server mode | Prometheus Agent mode | Hệ quả kiến trúc |
|---|---|---|---|
| Tìm targets: static, file, Kubernetes, cloud SD… | Có | **Giữ lại** | Không phải viết lại cơ chế discovery |
| Target relabeling | Có | **Giữ lại** | Có thể lọc/chuẩn hóa target labels trước scrape |
| HTTP scrape exporters | Có | **Giữ lại** | Vẫn pull metrics; không đổi ứng dụng sang push |
| Scrape interval, timeout, TLS, auth | Có | **Giữ lại** | Cần cấp network credentials đến exporters |
| Metric relabeling | Có | **Giữ lại** | Lọc samples trước local Agent WAL/forwarding |
| External labels | Có | **Giữ lại** | Quan trọng để phân biệt cluster/agent/replica ở backend |
| Remote write | Tùy chọn | **Năng lực cốt lõi** | Cần destination nhận remote write hợp lệ |
| Remote-write retry, queue, batch | Có nếu remote_write bật | **Giữ lại** | Cần giám sát backlog/errors/network |
| Local WAL | WAL của Server TSDB | **Agent-specific WAL** | Phục vụ buffering để forward, không làm query storage |
| Full local TSDB head/index/chunks/blocks | Có | **Lược bỏ** | Không có kho local phục vụ historical PromQL |
| Local TSDB retention theo `storage.tsdb.*` | Có | **Không dùng** | Agent có `storage.agent.*` riêng |
| Instant/range PromQL Query API | Có | **Không cung cấp local queries** | Grafana phải hỏi backend queryable |
| Rule evaluation engine | Có | **Lược bỏ** | Chạy rules ở Server/ruler có query backend |
| Recording rules | Có | **Không chạy** | Không tính trước metric tại Agent |
| Alerting rules | Có | **Không chạy** | Alerting tập trung hoặc external monitoring |
| Gửi alerts tới Alertmanager | Có nếu có alert rules | **Không thực hiện bởi Agent** | Alertmanager không tự nhận alerts từ scrape Agent |
| Remote read | Có khi cấu hình phù hợp | **Không dùng** | Agent không phục vụ query/read source |
| Web UI và status | Có, đầy đủ | **Giữ một phần** | Targets, discovery, config, build; query UI bị hạn chế |
| `/-/healthy`, `/-/ready`, self-metrics | Có | **Giữ khả năng giám sát tiến trình** | Health ≠ dữ liệu đã có tại remote |
| Backfill local TSDB/history | Có công cụ/vận hành phù hợp | **Không phải vai trò Agent** | Làm tại backend/trong quy trình dữ liệu riêng |
| Federation như một query source | Có nếu server queryable | **Không coi Agent là nguồn PromQL** | Query/federation phải chỉ vào backend phù hợp |
| Tổng hợp SLO/BI trên 30–90 ngày | Có thể tại Server có retention | **Không thực hiện cục bộ** | Cần retention và query ở backend |

**Cách đọc bảng:** “Giữ lại scraping logic” không có nghĩa giữ mọi endpoint Server. Ngược lại, “không có local TSDB” không có nghĩa Agent không ghi bất kỳ file nào: **Agent vẫn cần WAL tạm** và có nguy cơ mất dữ liệu nếu lưu trữ/đường remote write lỗi quá lâu.

## 3. Những thành phần Agent giữ lại

### 3.1. Service discovery vẫn là thành phần đầu vào

Agent có thể dùng cùng nguồn phát hiện targets như Server, ví dụ:

- `static_configs` cho hệ thống nhỏ.
- `file_sd_configs` khi cần danh sách mục tiêu được cập nhật từ file.
- `kubernetes_sd_configs` để khám phá pod/service/endpoints phù hợp.
- Các cơ chế cloud/service discovery khác mà phiên bản Prometheus hỗ trợ.

Pipeline điển hình:

~~~text
Discovery → relabel_configs → target labels → HTTP scrape
        → metric_relabel_configs → Agent WAL → remote_write
~~~

Giữ nguyên semantics discovery giúp migrate ít thay đổi phần “đầu hút” dữ liệu. Tuy nhiên, nếu quy hoạch lại số replicas/agents, cần kiểm soát **cùng target có bị scrape trùng bởi nhiều agents không**.

### 3.2. Target relabeling và metric relabeling vẫn khác nhau

Ví dụ chọn một số pods có annotation cho phép scrape:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'experimental_debug_metric_.*'
        action: drop
~~~

Đây là ví dụ một phần, **không phải job Kubernetes production hoàn chỉnh**: còn phải kiểm tra địa chỉ/port, annotations, RBAC, service discovery permissions và chính sách scrape metric. `relabel_configs` định hình targets trước scrape; `metric_relabel_configs` chạy sau khi nhận samples, có thể loại metric debug trước forwarding.

Không tự hiểu **metric relabeling** là phép tổng hợp. Xóa một nhãn phân biệt hai samples có thể tạo duplicate label sets mà không cộng giá trị, gây dữ liệu sai; nên sửa instrumentation khi bị unbounded labels.

### 3.3. Scraping vẫn là pull model

Agent **không yêu cầu exporter tự push vào Agent**. Nó vẫn:

- Gọi endpoint `/metrics` của target theo `scrape_interval`.
- Đánh dấu scrape thành công/thất bại qua self-generated metrics.
- Áp dụng scrape limits, TLS, authorization và nội dung response đúng chuẩn.
- Xử lý target lifecycle, staleness và labels tương tự pipeline scrape Server.

Nhưng sau khi scrape, Agent **đẩy** samples qua Remote Write sang hệ thống khác. Vì vậy một triển khai Agent có hai hướng mạng cần tính riêng: **Agent → exporters (pull requests)** và **Agent → receiver (push batches)**.

### 3.4. Các nhãn phân biệt nguồn cực kỳ quan trọng

Ví dụ trong nhiều clusters:

~~~yaml
global:
  external_labels:
    cluster: cluster-east
    environment: production
~~~

External labels giúp backend phân biệt nguồn. Nhưng cần hiểu semantics của nhãn ở từng giai đoạn (local scraped sample vs remote transmitted sample), tránh thêm `cluster` trùng key gây ghi đè hoặc tạo data identity không như kỳ vọng.

Khi chạy HA agents cùng scrape một tập targets, có thể cần một nhãn phân biệt replica để tránh duplicate/out-of-order samples ở remote ingestion; **chọn policy dedup theo backend**, đừng tự cho rằng remote receiver tự gộp mọi bản sao.

### 3.5. Web status và health của chính Agent vẫn hữu ích

Agent vẫn có HTTP listener/UI để xem **targets, service discovery, config, build** và một số status/telemetry; nhưng phần giao diện/query engine để xem dữ liệu time-series bị lược bỏ.

Ví dụ kiểm tra cơ bản:

~~~bash
curl -fsS http://127.0.0.1:9095/-/healthy
curl -fsS http://127.0.0.1:9095/-/ready
curl -fsS http://127.0.0.1:9095/api/v1/status/buildinfo
curl -fsS http://127.0.0.1:9095/api/v1/targets
~~~

**Port 9095 ở đây được chọn rõ bằng cờ `--web.listen-address` trong lab**, không phải giá trị bắt buộc. CLI Prometheus mới có default HTTP listener khác nhau theo tài liệu và mode; hãy kiểm tra `--help` và config đang chạy. Một response health 200 chỉ chứng minh endpoint trả lời; **không chứng minh receiver đã nhận toàn bộ samples**.


## 4. Những thành phần bị lược bỏ và điều gì phải thay thế

### 4.1. Không có truy vấn PromQL cục bộ

Ở Server mode, người vận hành có thể gọi:

~~~text
GET /api/v1/query?query=up
GET /api/v1/query_range?query=rate(http_requests_total[5m])&...
~~~

hoặc nhập PromQL ngay trong expression browser. Ở Agent mode, **không dùng các đường truy vấn ấy làm local datasource**. Agent không tổ chức TSDB index/chunks đầy đủ để thực hiện truy vấn lịch sử.

Ví dụ nếu đang làm dashboard:

~~~promql
sum by (job) (rate(http_requests_total[5m]))
~~~

thì **Grafana cần kết nối tới một queryable backend**, không phải địa chỉ Agent. Backend có thể là một Prometheus Server chuyên thu dữ liệu, một hệ thống hỗ trợ Remote Write kèm PromQL/query API, hoặc kiến trúc lưu trữ/truy vấn tương thích.

Không phải mọi Remote Write receiver đều có endpoint query. Bạn phải phân biệt **receiver API**, **storage engine** và **query API**; kiểm thử từng khả năng khi thiết kế hệ thống trung tâm.

### 4.2. Không có local recording rules

Một Server có thể nạp:

~~~yaml
rule_files:
  - /etc/prometheus/rules/*.yml
~~~

và tính:

~~~yaml
groups:
  - name: service-rates
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
~~~

Agent mode **không chạy** rule engine để ghi series `job:http_requests:rate5m` vào remote write. Trong Prometheus hiện hành, `rule_files` là field không hợp lệ trong cấu hình Agent (công cụ check cấu hình mode-aware báo lỗi).

Nếu cần recording rules, cấu hình chúng ở **Server/ruler trung tâm** với dữ liệu queryable và chính sách evaluation, label identity, retention phù hợp. Đặt rule YAML bên cạnh Agent mà không có một rule engine thật **không tạo ra metric recorded**.

### 4.3. Không có local alerting rules

Server có thể đánh giá:

~~~yaml
groups:
  - name: api-alerts
    rules:
      - alert: APIUnavailable
        expr: up{job="checkout-api"} == 0
        for: 2m
~~~

và gửi active alerts tới Alertmanager. Agent **không có alert-rule evaluation**, vì vậy không phát cảnh báo ấy tại node Agent.

Alerting phải do hệ thống khác đảm nhiệm: Prometheus Server/ruler query dữ liệu sau khi remote write hoàn tất, hoặc hệ thống ngoài giám sát trực tiếp liveness/network/queues.

**Quan trọng:** Đưa `alerting.alertmanagers` vào Agent không làm nó tự tạo alerts. Với bản Prometheus mới, cấu hình `alerting` có nội dung và `rule_files` được validator cho Agent từ chối; phải dời cả cấu hình rules/Alertmanager routing tới tầng thực sự chạy alert engine.

### 4.4. Không có full local TSDB/query retention

Server mode ghi head chunks, WAL, persisted blocks, index và các metadata phục vụ query. Agent mode dùng **Agent WAL chuyên biệt** để giữ/đẩy samples. Nó **không** duy trì tập persisted blocks lịch sử để truy vấn nhiều ngày trên chính Agent.

Điều đó có nghĩa:

- Không có query trực tiếp lịch sử khi receiver bị lỗi.
- Không dùng `storage.tsdb.path` hoặc retention Server để điều chỉnh Agent WAL.
- Không coi dữ liệu tạm trên Agent disk là bản lưu dài hạn.
- Không khôi phục dashboard bằng cách bật local query API trong Agent.
- Không dùng các tác vụ quản trị TSDB Server như block compaction/backfill trên Agent WAL để tạo retention dài hạn.

**Agent WAL vẫn là storage cục bộ về vật lý** nhưng đóng vai trò tạm để remote write, nên nói “Agent không lưu gì xuống đĩa” là sai.

### 4.5. Không có remote read/federation query như Server

Remote read phục vụ engine truy vấn đọc từ nguồn remote; Agent không có query engine tương ứng. Cấu hình `remote_read` không phải giải pháp để biến Agent thành query node; các bản Prometheus hiện hành cũng từ chối field `remote_read` trong Agent mode.

Tương tự, không thiết kế tầng backend theo kiểu **federation đọc metric history từ Agent**. Nếu cần federation hoặc view đa cluster, trỏ vào Server/queryable backend hỗ trợ semantics phù hợp.

### 4.6. Server-mode flags không có hiệu lực tương đương ở Agent

Các cờ như:

~~~text
--storage.tsdb.path
--storage.tsdb.retention.time
--query.lookback-delta
--query.max-concurrency
--query.max-samples
~~~

thuộc **Server mode** theo mô tả CLI hiện hành. Agent có bộ cờ **`--storage.agent.*`** riêng. Chỉ sao chép flags cũ khi chuyển mode có thể gây startup error, bỏ qua cấu hình mong muốn hoặc làm người vận hành hiểu nhầm mục tiêu dữ liệu.

Không dùng câu “Agent nhanh hơn vì tắt tất cả Prometheus” như cách mô tả vận hành: nó vẫn phải discovery, scrape, parse, relabel, buffer, retry, serialize remote write và giữ metadata cần thiết.

## 5. Agent WAL so với Server TSDB: khác mục đích bền vững dữ liệu

### 5.1. So sánh cấu trúc dữ liệu

| Thuộc tính | Server TSDB | Agent WAL |
|---|---|---|
| Mục đích | Lưu/query metrics qua khoảng retention | Buffer rồi forward samples tới backend |
| Thành phần chính | Head, WAL, index, chunks, persisted blocks | WAL/series metadata tạm, các cấu trúc phục vụ forwarding |
| Có index để thực hiện PromQL local? | Có | **Không** |
| Retention | Local TSDB time/size policy | Agent WAL retention min/max và truncation riêng |
| Khi backend remote down | Server có thể vẫn query local | Agent không query local, queue/WAL tồn đọng |
| Sau gửi thành công | Dữ liệu Server vẫn ở local đến retention/compaction | WAL đủ điều kiện được cleanup/truncate theo vòng đời Agent |
| Dữ liệu history nhiều tháng | Có nếu cấu hình retention/storage phù hợp | Không có mục tiêu giữ history |
| Khôi phục sau crash | WAL/head/block recovery | Khôi phục buffer/pending samples trong giới hạn Agent WAL |

### 5.2. Dòng đời một sample ở Agent

~~~mermaid
flowchart LR
  A["Exporter sample"] --> B["Scrape + relabel"]
  B --> C["Agent WAL"]
  C --> D["Remote-write reader"]
  D --> E["Shard queues"]
  E --> F["Remote Write HTTP"]
  F --> G["Receiver ingests"]
  G --> H["Queryable backend / rules / Grafana"]
  E --> I["Retry on error"]
  I --> E
  C --> J["Truncation / cleanup<br/>theo Agent retention"]
~~~

Ở đây “receiver ingests” là điều kiện cần để **remote backend** có data, nhưng “HTTP response thành công” cần được hiểu theo hợp đồng receiver/ingestion pipeline. Một queue đã gửi request xong không chứng minh ngay Grafana có thể query sample với mọi backend; có thể có độ trễ ingest/indexing.

### 5.3. Agent WAL không phải hàng đợi vô hạn

Tài liệu Agent Mode có đoạn mô tả **buffer tạm khoảng 2 giờ**. Tài liệu CLI hiện hành lại công bố những cờ cụ thể:

~~~text
--storage.agent.path
--storage.agent.retention.min-time
--storage.agent.retention.max-time
--storage.agent.wal-compression
~~~

Ở bản CLI đang được tài liệu hóa, defaults cho retention Agent là **min-time 5m** và **max-time 4h**. Đây không phải mâu thuẫn để “chọn số nào thích hơn”: tài liệu khái quát về Agent có thể mô tả các bản/semantics cũ, còn behavior thực tế phụ thuộc **version, flags, checkpoint/truncation và khả năng nhận dữ liệu của destination**.

Không đưa ra SLA rằng “mất mạng 2 giờ chắc chắn không mất sample” hoặc “max-time 4h bảo đảm queue retry đúng 4 giờ”. Cần kiểm tra queue/backpressure, tốc độ ingest, WAL disk, các giới hạn và tài liệu **đúng binary đang chạy**.

### 5.4. Các cờ storage riêng

Ví dụ khi chạy một **lab Agent mode** với data dir tách riêng:

~~~bash
./prometheus \
  --agent \
  --config.file=agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
~~~

Chạy một process ở Agent mode bằng cờ `--agent`. `--storage.agent.path` là thư mục lưu buffer; **không trỏ Agent vào directory TSDB Server hiện đang dùng**.

Nếu muốn thay retention, phải xem help của bản thực:

~~~bash
./prometheus --help | grep 'storage.agent'
~~~

Bản hiện hành có `--storage.agent.retention.min-time` và `--storage.agent.retention.max-time`. Điều chỉnh chúng cần hiểu capacity và quy trình truncate; **không tự ý tăng max-time để thay thế backup**, và không coi path mới có thể đọc lại các Server blocks cũ.

### 5.5. Thất bại remote write và mất sample

Giả sử:

~~~text
09:00  Remote endpoint down
09:05  Agent vẫn scrape, ghi Agent WAL
09:10  Samples pending bắt đầu tăng
...    Retry/backoff, disk tiếp tục chứa data
14:00  Remote endpoint mới lên
~~~

Nếu downtime kéo dài quá buffer thực mà Agent có thể giữ, những samples cũ có thể bị truncate **trước khi được gửi thành công**. Không có queryable local TSDB để người vận hành “hỏi lại” history từ Agent.

Tác động: data gap tại central backend, các recording/alert rules ở trung tâm có thể nhận ít dữ liệu, SLO bị ảnh hưởng. Đây là lý do **RPO cho metrics** phải được đánh giá theo remote-write backlog/capacity và không hứa “Agent WAL đảm bảo không mất dữ liệu”.

### 5.6. Tại sao Agent thường tiết kiệm tài nguyên?

Agent không phải xây **full TSDB index và chunks để truy vấn**, không chạy query engine nặng, rule evaluation và block compaction như Server. Vì vậy với tải thu thập/forwarding tương đương, nó **thường** dùng ít CPU/RAM/disk hơn Server.

Nhưng mức tiết kiệm phụ thuộc số targets, scrape size, label cardinality, network/receiver, shard queues, series cache và WAL compression. **Không có tỷ lệ 2×/10× mặc định** đúng cho mọi workload. Nếu labels churn cực cao hoặc receiver down thường xuyên, Agent cũng có thể hết RAM/disk.

## 6. Remote Write là trung tâm của Agent mode

### 6.1. Đầu ra là receiver tương thích Remote Write

Agent gửi samples qua giao thức Prometheus Remote Write tới URL có khả năng nhận dữ liệu (và quyền xác thực đúng). Những hệ thống thường dùng làm backend có thể bao gồm:

- Một Prometheus Server có remote-write receiver được **bật rõ ràng**.
- Một hệ thống lưu trữ metrics phân tán hỗ trợ Remote Write và query API.
- Một lớp receiver/ingestion gateway chuyển tiếp sang kho dữ liệu trung tâm.

Tương thích Remote Write **không tự đồng nghĩa** query API hoặc hỗ trợ recording/alerting rules. Phải xác nhận các tính năng này cho backend dự kiến.

### 6.2. Scrape vẫn pull, remote write mới push

~~~text
Application --(GET /metrics)--> Agent --(Remote Write POST)--> Backend
       pull side                         push side
~~~

Nếu exporter unreachable, Agent không tạo được raw samples. Nếu backend unreachable, Agent có thể **tiếp tục scrape nhưng backlog sẽ tăng** đến giới hạn. Hai sự cố này có triệu chứng/chi phí khác nhau.

### 6.3. Mỗi remote_write destination có queue riêng

Nếu cấu hình hai remote destinations, Agent có thể có hai remote-write queues/đường retry riêng. Một receiver chậm có thể tác động lên queue đó; số destinations lớn làm tăng CPU, network và memory overhead. Không giả định việc gửi thành công tới A đồng nghĩa B cũng nhận dữ liệu.

Dùng cấu hình `remote_write`/`queue_config` để cân đối batch size, shards, capacity, retry/backoff; so sánh với metrics thực, không tối ưu theo cảm tính.

### 6.4. Remote Write chuyển metrics, không chuyển toàn bộ vai trò Server

Remote Write không “đẩy sang bên kia” các rule definitions, query caches, TSDB retention settings, dashboards hay Alertmanager routing theo cách tự động.

Ví dụ:

~~~text
Agent:
  scrape_configs, metric_relabel_configs, remote_write

Central:
  receive + storage/query
  recording rules & alerting rules
  Grafana datasource
  Alertmanager routing
  retention/backups/HA
~~~

Nếu central backend chỉ nhận data mà chưa có engine tính `rate()`, thì bật Agent chưa giải quyết được nhu cầu dashboard.


## 7. Ví dụ cấu hình Agent đầy đủ ở mức lab

### 7.1. agent.yml: scrape và remote write

Một ví dụ tối thiểu, cố ý giữ số labels và targets nhỏ:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: lab-east
    environment: lab

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-api:8080
        labels:
          service: checkout
    relabel_configs:
      - source_labels: [__address__]
        target_label: instance
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_request_id_.*'
        action: drop

  - job_name: prometheus-agent
    static_configs:
      - targets:
          - 127.0.0.1:9095

remote_write:
  - url: https://metrics-receiver.example.invalid/api/v1/write
    name: central-lab
    # Authentication/TLS: cấu hình bằng hệ thống secrets hợp lệ.
    queue_config:
      capacity: 10000
      max_samples_per_send: 2000
      max_shards: 4
~~~

**Đây là ví dụ huấn luyện, chưa có receiver thật.** Hostname `checkout-api` có thể không resolve ngoài Docker/Kubernetes. Domain `example.invalid` được dùng để tránh gửi nhầm metrics thật; **phải thay bằng receiver thực, có TLS và thông tin xác thực phù hợp** trước khi chạy. Không đưa password/token vào Markdown hoặc biến môi trường được ghi log công khai.

Giải thích:

- `global.scrape_interval` và `scrape_timeout` vẫn áp dụng với Agent.
- `external_labels` nhận diện cluster/environment ở đầu ra remote write.
- `scrape_configs` định nghĩa jobs giống Server.
- `metric_relabel_configs` có thể loại metric debug không dùng trước khi đi vào Agent WAL.
- `remote_write` là đích nhận samples; URL đơn thuần **không có nghĩa** destination đã bật Remote Write receiver.
- `queue_config` giới hạn memory/concurrency theo từng destination; con số là ví dụ, không phải đề xuất mặc định cho mọi tải.
- Job tự scrape `prometheus-agent` có ích để gửi self-metrics tới backend trung tâm. Nếu Agent chỉ listen loopback/port khác trong container, chọn `targets` phù hợp. Không được mặc định `127.0.0.1:9095` truy cập qua Kubernetes Service ở pod khác.

### 7.2. Những stanza không đặt vào file Agent

Không copy nguyên xi những phần sau từ Server config:

~~~yaml
# Không dùng trong agent.yml:
rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]

remote_read:
  - url: https://remote-read.example.invalid/api/v1/read
~~~

Các field trên là **mẫu phản ví dụ**, không phải file Agent hợp lệ. Trong Prometheus hiện hành, Agent validator từ chối `rule_files`, `alerting` với nội dung và `remote_read`. Điều quan trọng không chỉ là “Agent bỏ qua rules” mà là **cấu hình không được khởi chạy với giả định ngược mode**.

Cấu hình Server trung tâm chịu trách nhiệm rules và Alertmanager theo engine/backend đã chọn; **không tự đưa rule group vào Agent rồi kỳ vọng nó tiếp tục gửi alerts**.

### 7.3. Lưu ý về xác thực Remote Write

Trong production có thể dùng:

- TLS/CA validation và cơ chế authentication do receiver hỗ trợ.
- Basic auth hoặc bearer/OAuth/cloud identity thông qua cấu hình Prometheus phù hợp.
- Secret file, Kubernetes Secret, service mesh/identity hoặc công cụ quản lý secrets thay vì hardcode.
- Network policies: Agent được scrape exporters và đẩy tới đúng receiver, không mở bừa port public.

Với cấu hình header/token, xem schema chính xác của `remote_write` ở bản Prometheus được triển khai. Tránh mô phỏng secrets có vẻ giống thật trong tài liệu để không khuyến khích copy nguyên.

## 8. Chạy Agent và kiểm tra mode bằng CLI

### 8.1. Xác minh phiên bản trước khi chạy

~~~bash
./prometheus --version
./prometheus --help | grep -E 'agent|storage.agent'
~~~

Tài liệu Prometheus hiện hành chỉ rõ:

~~~text
--agent
--storage.agent.path
--storage.agent.wal-compression
--storage.agent.retention.min-time
--storage.agent.retention.max-time
~~~

Một số bài viết cũ dùng `--enable-feature=agent` từ giai đoạn Agent thử nghiệm (Prometheus 2.32), **không phải lệnh nên copy mặc định cho bản hiện hành**. Với binary đang dùng, `--help` và docs tương ứng là nguồn quyết định.

### 8.2. Kiểm tra config theo đúng Agent mode

~~~bash
promtool check config --agent agent.yml
~~~

Cờ `--agent` ở lệnh `promtool check config` yêu cầu validator xem YAML theo **Agent semantics**. Một file hợp lệ với Server mode chưa chắc hợp lệ với Agent. Dùng kiểm tra này trước rollout để bắt các stanza như `rule_files` hoặc `remote_read` bị cấm.

Sau đó chạy ở lab:

~~~bash
./prometheus \
  --agent \
  --config.file=agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
~~~

**Tác động:** Lệnh này sẽ thực sự chạy một tiến trình scrape/remote-write nếu được thực hiện và config có receiver hợp lệ. Người học chỉ chạy trong lab do mình sở hữu. Tài liệu không thực thi lệnh trên máy người dùng.

Không trỏ `--storage.agent.path` tới directory Server TSDB đang tồn tại. Không chạy hai writers cùng trỏ vào một Agent WAL path.

### 8.3. Vì sao ví dụ dùng 9095?

Tài liệu Agent Mode có ví dụ UI trên port 9095, trong khi CLI hiện hành công bố cờ `--web.listen-address` và giá trị mặc định của binary. Để tránh phụ thuộc version/default, ví dụ chỉ định **rõ ràng**:

~~~text
--web.listen-address=127.0.0.1:9095
~~~

Khi dùng container/pod cần xem cách bind address và expose port. Nếu server chỉ listen loopback, truy cập từ pod khác có thể không được. Nếu bind `0.0.0.0`, phải có NetworkPolicy/firewall/TLS proxy trước khi expose ra mạng ngoài.

### 8.4. Biết chắc tiến trình đang chạy Agent

Có thể kiểm tra:

~~~bash
curl -fsS http://127.0.0.1:9095/api/v1/status/buildinfo
curl -fsS http://127.0.0.1:9095/api/v1/status/flags
curl -fsS http://127.0.0.1:9095/api/v1/status/config
~~~

Ở những bản hỗ trợ `/api/v1/features`, có thể đọc `prometheus.agent_mode` từ response để xác nhận:

~~~bash
curl -fsS http://127.0.0.1:9095/api/v1/features
~~~

Endpoint Features API được tài liệu hóa ở các bản Prometheus mới (ví dụ xuất hiện từ v3.8); **không coi endpoint thiếu/404 ở bản cũ là bằng chứng process không chạy Agent**. Kết hợp command-line flags thực, startup logs và chức năng UI/status theo phiên bản.

### 8.5. Phân biệt reload config và đổi operational mode

Reload YAML qua SIGHUP hoặc `/-/reload` (nếu bật lifecycle endpoint) có thể thay các cấu hình cho phép reload như scrape jobs/remote write, nhưng **không biến một process từ Server sang Agent** nếu binary được khởi chạy bằng mode flag khác. Đổi `--agent` thường cần cập nhật startup command/container args và khởi động lại process có kế hoạch.

Kiểm tra loaded config sau reload, không chỉ file trên disk. Nếu reload thất bại, Agent có thể tiếp tục chạy cấu hình trước đó; cần xem runtime status/logs và số liệu scrape/remote_write.

## 9. UI và HTTP API: phần còn lại dùng được, phần nào không dùng được

### 9.1. Những trang/status để vận hành Agent

Các phần hữu ích có thể gồm:

| Nhu cầu | Cách quan sát | Ghi chú |
|---|---|---|
| Xem targets discover được | Web UI Targets hoặc `GET /api/v1/targets` | Hữu ích khi một job không có samples ở backend |
| Kiểm tra service discovery | Web UI Service Discovery / API được bản đó hỗ trợ | Xác minh relabeling/target labels |
| Xem config đang nạp | `GET /api/v1/status/config` | Data chứa chuỗi YAML; hạn chế chia sẻ vì có metadata nhạy cảm |
| Xem binary version | `GET /api/v1/status/buildinfo` | Lưu version/revision khi incident |
| Xem startup flags | `GET /api/v1/status/flags` | Chú ý `storage.agent.path` |
| Đọc self-metrics | `GET /metrics` | Có thể tự scrape rồi forward |
| Health/readiness | `GET /-/healthy`, `GET /-/ready` | Không chứng minh remote đã ingest xong |
| Xem log | systemd/Docker/Kubernetes logs | Lỗi discovery/scrape/queue/TLS |

Trạng thái HTTP 200 không cam kết toàn bộ dữ liệu đã được remote backend lưu và truy vấn ngay. Trong bài lab có remote receiver cố tình không tồn tại, Agent có thể vẫn có Targets/health trong khi remote write liên tục báo lỗi.

### 9.2. Query API không phải công cụ debug Agent

Không dùng:

~~~text
GET /api/v1/query?query=up
GET /api/v1/query_range?query=rate(http_requests_total[5m])&start=...&end=...
~~~

như cách truy vấn dữ liệu đã scrape tại Agent. Thay vào đó:

- Debug **discovery/scrape** tại Agent: Targets/Service Discovery/config/self-metrics.
- Debug **forwarding** tại Agent: remote write queue metrics/logs/HTTP status của receiver.
- Debug **time series/PromQL** tại backend: query `up`, raw metrics, labels, rules và Grafana datasource.

Nếu chỉ kiểm tra `up==1` tại backend mà vẫn chưa thấy metric ứng dụng, phải hỏi tiếp: dữ liệu đã được scrape? bị metric relabel drop? write relabel drop? receiver reject? ingest delay? hay query sai labels?

### 9.3. Những endpoint Server-mode không nên trông đợi

Một số endpoint TSDB/query-specific (ví dụ query APIs hoặc TSDB block statistics) không còn mang ý nghĩa giống Server khi Agent không có full local TSDB. Không xây script “Agent phải trả đủ `status/tsdb/blocks` hoặc `/api/v1/query`” rồi báo Agent lỗi khi endpoint không được cung cấp.

Các API cụ thể có thể thay đổi giữa versions. **Kiểm tra tính năng/hợp đồng mode** thay vì liệt kê một danh sách status routes được suy từ Server.

### 9.4. Debug self-scrape và không lẫn metric nguồn

Agent có thể xuất các metrics về scrape/remote storage qua `/metrics`. Nếu cấu hình Agent tự scrape nó, những self-metrics cũng được gửi tới central backend.

Ở central có thể truy vấn:

~~~promql
up{job="prometheus-agent"}
~~~

nhưng cần biết đây là **raw metric scrape tự giám sát** mà Agent forward, không phải bằng chứng receiver đang “giám sát bên ngoài” độc lập. Khi Agent down, nó không gửi thêm sample để tự báo down; nên cần external health checks hoặc nguồn giám sát độc lập.


## 10. Query, Grafana, recording và alerting chuyển về trung tâm

### 10.1. Query path thay đổi

~~~text
Server-only:
Grafana --PromQL--> Prometheus Server --> local TSDB

Agent architecture:
Exporter --GET /metrics--> Agent --Remote Write--> Receiver / Storage
Grafana  --PromQL------------------------> Queryable backend
Central ruler --query--------------------> Queryable backend
Central ruler --alerts-------------------> Alertmanager
~~~

Dùng Agent nghĩa là **Grafana datasource không trỏ vào Agent HTTP listener để chạy PromQL**. Receiver có thể tiếp nhận samples nhưng **không nhất thiết có query engine**; kiến trúc cần xác minh phần storage + query API trước khi chuyển dashboard.

### 10.2. PromQL vẫn được dùng, nhưng không chạy ở Agent

Ví dụ query ở hệ thống trung tâm:

~~~promql
sum by (cluster, job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

~~~promql
up{job="checkout-api"}
~~~

~~~promql
sum by (cluster, job) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
/
sum by (cluster, job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Nếu labels `cluster`/`job` bị đổi bởi external/write relabeling, query phải dùng label contract của backend thực. Một query rỗng tại central có thể do Agent chưa scrape, remote write failed, receiver reject, label mismatch hoặc query timestamp, không chỉ do PromQL.

### 10.3. Recording rules ở central Server hoặc ruler

~~~yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: cluster_job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
~~~

Đây là ví dụ định dạng rule của Prometheus Server, **không đặt trong agent.yml**. Nếu backend dùng ruler riêng, phải dùng schema phù hợp. Rules có thể đọc thiếu raw samples khi Remote Write đến muộn; cần đo ingest delay và cấu hình evaluation/query offset theo khả năng hỗ trợ của engine.

### 10.4. Alerting cũng chuyển sang central

Ví dụ alert rule ở central:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutAPIDown
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được checkout-api"
~~~

**Alertmanager không tự đánh giá PromQL**. Nó chỉ định tuyến alerts đã được rule evaluator tạo ra. Agent không chạy alert evaluator, nên chỉ thêm một Alertmanager endpoint vào hệ thống **không thay thế** được Server/ruler.

Remote Write, ingest, evaluation interval và `for` tạo thêm độ trễ alert end-to-end. Đặc biệt khi Agent hoặc receiver không gửi data, metric `up` có thể **absent/stale** chứ không trở thành 0; cần xử lý mất telemetry riêng.

### 10.5. Ba lớp cần giám sát

| Lớp | Nội dung | Công cụ |
|---|---|---|
| Targets / exporters | Scrape thành công? | `up`, target status, exporter metrics |
| Agent / forwarding | Agent còn sống và send được? | External health probe, Agent remote-write self-metrics |
| Backend / query / ruler | Receiver ingest, query và evaluate được? | Receiver storage/ruler metrics, canary PromQL |

Chỉ đặt health alert dựa trên self-metrics **được chính Agent gửi** có nguy cơ mù khi Agent down hoàn toàn. Dùng external health/check freshness để bổ sung.

## 11. HA, sharding và duplicate series

### 11.1. Hai cách phân bổ agents

**Active/active, cùng scrape targets:**

~~~mermaid
flowchart LR
  T["Targets"] --> A["Agent A"]
  T --> B["Agent B"]
  A --> R["Remote backend"]
  B --> R
~~~

Ưu điểm: một Agent down vẫn còn replica khác scrape. Chi phí: exporter nhận hai scrapes, Agent/WAL/network/receiver chịu tải nhân đôi; có thể cần **HA dedup** đúng chuẩn backend.

**Sharding, mỗi target chỉ một Agent:**

~~~mermaid
flowchart LR
  TA["Target group A"] --> A["Agent A"]
  TB["Target group B"] --> B["Agent B"]
  A --> R["Remote backend"]
  B --> R
~~~

Ít trùng nhưng nếu Agent A down, group A có thể mất scrape cho đến khi hệ thống orchestration **chủ động failover/reshard**. Hai Agent tồn tại không tự đồng nghĩa HA cho mọi target.

### 11.2. External labels và replica identity

Hai replicas có thể phân biệt bởi:

~~~yaml
global:
  external_labels:
    cluster: prod-east
    replica: agent-a
~~~

Replica B dùng `replica: agent-b`. Backend có thể cấu hình label `replica` làm khóa dedup, nhưng hành vi đó **không tự có ở mọi receiver**. Nếu bỏ replica label để gửi trùng series identity/timestamp, có thể gây duplicate/out-of-order sample errors.

Không tự xóa các nhãn phân biệt nguồn nếu chưa hiểu hợp đồng receiver, HA topology và cách query dedup.

### 11.3. Không chia sẻ WAL directory giữa agents

Mỗi Agent cần một `--storage.agent.path` riêng, không cho hai writers cùng dùng một data directory/PVC để “chia sẻ buffer”. Agent WAL là local single-writer storage, không phải một replicated queue phân tán.

### 11.4. Quy mô Agent vẫn cần tính năng lực

Các yếu tố quyết định:

- Targets và `scrape_interval`, số samples/s, label cardinality/churn.
- CPU scrape/parse/relabel/serialize/compress Remote Write.
- Memory cho series cache và sharded queues.
- Bandwidth tới receiver, TLS và HTTP retries.
- Agent WAL disk capacity khi receiver down.
- AZ/region và chi phí cross-region egress.
- Dedup/failover policy của backend.

Agent loại bỏ query/compaction work tại edge, **không loại chi phí thu thập và chuyển tiếp**.


## 12. Điều gì xảy ra khi Remote Write receiver bị lỗi?

### 12.1. Timeline minh họa

~~~text
T0        Receiver hoạt động, Agent gửi remote write thành công
T1        Receiver down / DNS lỗi / token hết hạn
T1+1m     Agent vẫn scrape và ghi samples vào Agent WAL
T1+5m     Remote queue backlog tăng, xuất hiện retries
T1+...    WAL disk dùng thêm, samples cũ dần
T2        Receiver phục hồi
T2+...    Agent gửi bù trong giới hạn WAL còn giữ
~~~

Không mặc định tất cả samples cũ đều được gửi lại sau T2. Nếu thời gian outage lớn hơn buffer thực có thể giữ, WAL truncation có thể khiến dữ liệu cũ không còn.

### 12.2. Phân biệt nơi đứt pipeline

| Tình huống | Scrape | Remote write | Hệ quả |
|---|---|---|---|
| Exporter trả HTTP 500 | Target scrape failed | Có thể gửi scrape health metrics | Metric ứng dụng không có |
| Target bị target relabel drop | Không scrape target | Không có raw sample từ target | Đây là discovery/relabel, không phải receiver |
| Metric relabel drop | Scrape vẫn tải body | Sample bị loại trước Agent WAL | Backend không thấy metric ấy |
| Write relabel drop | Local pipeline có sample | Bị loại cho remote destination | Chỉ remote destination không nhận |
| Receiver HTTP 401/403 | Scrape bình thường | Auth bị từ chối | Backlog, retry, nguy cơ mất data |
| Receiver 429/5xx | Scrape bình thường | Bị throttle hoặc lỗi | Backpressure/queue, retry theo config |
| DNS/TLS/timeout | Scrape bình thường | Connection failed | Pending tăng |
| Agent disk full | Có thể scrape nhưng append lỗi | WAL không ghi thêm được | Local ingest bị ảnh hưởng |
| Agent OOM/restart loop | Scrape gián đoạn | WAL phục hồi theo storage hiện có | Có gap/backlog |
| Central query engine down | Scrape bình thường | Có thể ingest được | Grafana query lỗi dù receiver khỏe |
| Central ruler lỗi | Scrape bình thường | Ingest có thể bình thường | Không có recorded metrics/alerts |

### 12.3. Bài toán năng lực buffer và catch-up

Giả sử:

- Ingest `20.000` samples/giây.
- Receiver down một giờ.
- Không có filtering và WAL còn đủ dữ liệu.

Volume cần forward bù là:

\[
20{,}000 \times 3{,}600 = 72{,}000{,}000
\]

samples. Con số là **số sample**, không phải bytes WAL. Chi phí thực còn phụ thuộc label metadata, compression, native histograms, queue format và storage implementation.

Nếu receiver sau khi phục hồi xử lý tổng `25.000` samples/s, trong khi traffic mới vẫn `20.000` samples/s, tốc độ giảm backlog lý tưởng là `5.000` samples/s. Vậy:

\[
72{,}000{,}000 / 5{,}000 = 14{,}400s = 4h.
\]

Đây chỉ là **mô hình minh họa**: retry/backoff, network, throttling, samples bị truncate và receiver concurrency có thể khiến kết quả thực khác hẳn. Agent WAL không được hứa luôn giữ đủ bốn giờ dữ liệu.

### 12.4. Tăng queue không giải quyết mọi sự cố

Tham số `queue_config` như `capacity`, `max_samples_per_send`, `max_shards` và backoff ảnh hưởng memory, throughput và áp lực receiver.

- Tăng shards có thể tăng song song, nhưng cũng tăng RAM và tải receiver.
- Tăng batch size có thể giảm overhead request nhưng làm rủi ro retry payload lớn hơn.
- Không tham số queue nào sửa được token sai/TLS cert hết hạn hoặc receiver không hỗ trợ protocol.
- Không tham số queue nào tạo lại records đã bị Agent WAL truncation.

Đọc metrics và log cụ thể trước khi điều chỉnh. Khi receiver trả 429, việc tăng `max_shards` vô hạn có thể làm tình hình xấu hơn.

### 12.5. RPO phải được thỏa thuận, không suy từ WAL

Nếu nghiệp vụ yêu cầu “không mất telemetry ngay cả khi receiver down 24 giờ”, Agent WAL một mình **không phải hệ thống đảm bảo bền vững tương ứng**. Cần backend/HA/failover và chiến lược buffering thích hợp, kiểm thử recovery với tải thực và đưa RPO vào runbook.

**Remote Write không đồng nghĩa exactly-once ingestion**. Hành vi duplicate/out-of-order/loss phụ thuộc protocol, queue retry, receivers và HA dedup.

## 13. Quan sát Agent khi nó không có PromQL local

### 13.1. Nguồn dữ liệu quan sát

Agent xuất self-metrics từ `/metrics`. Nó có thể tự scrape endpoint của mình và gửi các self-metrics tới central; một monitor bên ngoài cũng có thể thu trực tiếp self-metrics/HTTP health nếu mạng và quyền cho phép.

Cần tách ba câu hỏi:

1. Agent process còn chạy, phát hiện targets và scrape được không?
2. Remote-write queue đang gửi, retry hoặc tích backlog?
3. Backend đã **ingest và query** samples với độ mới chấp nhận được chưa?

Câu 1 đúng không chứng minh câu 2–3 đúng.

### 13.2. Các PromQL thường dùng tại backend

Nếu Agent self-scrape và remote write thành công, phía backend có thể thấy:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

~~~promql
up{job="prometheus-agent"}
~~~

~~~promql
scrape_duration_seconds{job="checkout-api"}
~~~

Tên metric/labels có thể đổi theo version; xác minh `GET /metrics` trên Agent thực và không hardcode mọi label. `prometheus_remote_storage_samples_pending` gợi ý backlog nhưng không luôn cho biết **độ tuổi sample cũ nhất**; nên bổ sung timestamp/data-freshness/receiver metrics.

### 13.3. Theo dõi độ mới dữ liệu ở backend

Một truy vấn tại central:

~~~promql
time() - timestamp(up{job="checkout-api"})
~~~

giúp đo tuổi sample đang được instant selector chọn. Tuy nhiên khi metric trở thành absent do lookback/staleness, biểu thức có thể **không trả series** thay vì trả tuổi rất lớn. Muốn phát hiện mất dữ liệu dài, cần các phép kiểm tra absence trên inventory biết trước và synthetic external probes.

Đừng viết alert chỉ có `time() - timestamp(...) > 120` rồi nghĩ nó sẽ luôn phát hiện Agent biến mất hoàn toàn. Khi series absent thì điều kiện so sánh có thể không trả output.

### 13.4. External monitor bổ sung self-scrape

Nếu Agent chết hoàn toàn, self-metrics của nó **không thể tiếp tục tự gửi**. Một external checker có thể gọi `/-/ready` và `/metrics` rồi alert qua đường độc lập. Nhưng:

- Ready 200 không xác nhận remote write không backlog.
- Receiver khỏe không chứng minh Agent scrape được mọi targets.
- Agent self-metrics vẫn tăng không xác nhận Grafana đã query thấy chúng.
- End-to-end canary ở backend mới giúp phân biệt các lớp.

### 13.5. Dashboard fleet tối thiểu

| Panel | Dữ liệu | Mục tiêu |
|---|---|---|
| Agent liveness | External HTTP health / orchestration | Phát hiện process down |
| Target health | `up` theo job/instance | Scrape errors |
| Scrape duration & sample count | `scrape_duration_seconds`, `scrape_samples_scraped` | Tải scrape |
| Remote pending | `prometheus_remote_storage_samples_pending` | Backlog |
| Remote failures/retries | Remote storage self-metrics | Auth/network/receiver |
| Memory/CPU | Process and Go runtime metrics | Resource pressure |
| Agent WAL disk | Filesystem metrics/logs | Nguy cơ disk full |
| Receiver ingest rate | Backend self-metrics | Samples đã tới |
| Freshness/canary | Timestamp của sample biết trước | End-to-end |
| Central ruler health | Rule evaluation metrics | Alerting/recording đang chạy |

Khi có nhiều agents, nhóm dashboards theo cluster, agent identity và remote destination. Không thêm request ID/user ID vào labels self-metrics để phân biệt queue.


## 14. Chuyển từ Server mode sang Agent mode không làm mất trách nhiệm cũ

### 14.1. Những thành phần phải kiểm kê trước

Một Prometheus Server hiện hữu có thể đồng thời:

- Scrape 300 targets ở nhiều jobs.
- Chạy recording rules cung cấp dữ liệu cho 20 Grafana dashboards.
- Chạy alerting rules cho availability và latency.
- Lưu dữ liệu 15 ngày local.
- Remote write một phần metrics sang central backend.
- Phục vụ Grafana datasource trỏ trực tiếp `:9090`.

Nếu chỉ đổi startup flag thành `--agent` mà không chuẩn bị, người dùng có thể **mất query history, recorded metrics và alerts** dù scrape/forwarding mới vẫn hoạt động.

Trước migration, lập inventory:

~~~text
Server identity / TSDB path:
Scrape jobs, targets, service discovery, relabel rules:
Local query consumers: Grafana, scripts, API clients, federation:
Recording rules and their downstream dependencies:
Alerting rules and Alertmanager routing:
Remote-write destinations, filtering and auth:
Retention/history requirements:
HA/dedup and external labels:
TSDB storage/backups:
Target SLOs and end-to-end latency budget:
~~~

### 14.2. Bước 1 — Chuẩn bị queryable backend

Kiểm tra backend có đủ:

- Nhận remote write từ Agent bằng protocol và auth phù hợp.
- Lưu giữ metrics đúng retention và backup/RPO.
- Truy vấn dữ liệu qua PromQL hoặc API được Grafana sử dụng.
- Chạy recording/alerting rules bằng Server/ruler thực.
- Gửi alerts tới Alertmanager/notification pipeline.
- Có capacity/monitoring/HA cần thiết.

**Một endpoint chỉ nhận Remote Write chưa đủ** nếu trước đây Server cũng là nơi query, tính rules và alert.

### 14.3. Bước 2 — Chuyển rules và dashboards

Đưa recording/alerting rules tới central, kiểm tra chúng **không phụ thuộc những local-only metrics mà Agent không chuyển đi**. Ví dụ metric sinh từ recording rule cũ sẽ **không còn được Agent tạo** sau migration; central phải tự tạo nó từ raw data.

Đổi Grafana datasource từ local Prometheus Server sang central query endpoint; so những raw/recorded metrics quan trọng ở **cùng UTC timestamp**, lưu ý độ trễ ingest, external labels và HA dedup.

Nếu cần dữ liệu lịch sử Server local, lên kế hoạch giữ Server cũ ở chế độ đọc phù hợp hoặc sử dụng công cụ migration/backfill do backend hỗ trợ. **Đổi Agent không tự copy persisted TSDB blocks cũ sang remote backend.**

### 14.4. Bước 3 — Kiểm tra cấu hình Agent

- Loại `rule_files`, `alerting` và `remote_read` khỏi agent config.
- Giữ `scrape_configs`/discovery/relabeling cần thiết.
- Cấu hình `remote_write` và credentials.
- Xác định `external_labels` cho cluster/replica, kiểm tra cardinality.
- Dùng `promtool check config --agent`.
- Chọn `--storage.agent.path` riêng, không tái dùng Server TSDB path.
- Đặt CPU/RAM/disk và probes có baseline.
- Đảm bảo Agent có network tới cả exporters lẫn receiver.

### 14.5. Bước 4 — Canary rollout, tránh double counting

Thử một tập targets nhỏ. Trong thời gian Server và Agent đồng thời scrape cùng targets:

- Có thể xuất hiện **hai copies của cùng telemetry** ở remote backend.
- Nếu external labels không được thiết kế, có nguy cơ duplicate/out-of-order.
- Nếu có labels phân biệt nhưng central query `sum(...)` không dedup, biểu đồ có thể đếm gấp đôi.
- Không dùng query aggregate có nhãn khác nhau rồi kết luận hai mode cho cùng giá trị.

Thiết kế test với backend HA/replica labels hoặc partition targets để không nhân đôi kết quả sản xuất. Chỉ chuyển thêm targets sau khi đã xác minh ingest correctness và alerts.

### 14.6. Bước 5 — Kiểm chứng end-to-end

Một danh sách go/no-go:

1. Agent `/-/ready` và targets status khỏe.
2. Remote-write pending/errors ở mức chấp nhận được.
3. Backend truy vấn raw metrics mới có sample timestamp đúng.
4. Central recording rules tạo series đúng đơn vị/labels.
5. Alerting rules ở central phát hiện được test incident phù hợp.
6. Grafana dashboards query source mới, không phụ thuộc local Agent queries.
7. Retention và lịch sử cũ có phương án riêng.
8. External monitoring phát hiện Agent down/receiver down.
9. HA dedup không gây double counting.
10. Có rollback plan trả scrape cho Server cũ nếu migration thất bại.

### 14.7. Rollback không đơn giản là bỏ --agent

Server và Agent dùng **data paths và storage formats khác mục đích**. Nếu cần quay về Server mode, dùng `--storage.tsdb.path` với Server TSDB directory phù hợp; **không coi Agent WAL là một Server TSDB có thể query ngay bằng cách đổi flag**.

Muốn giữ dữ liệu remote trong giai đoạn chạy Agent, truy vấn backend queryable hoặc thực hiện quy trình restore/migration phù hợp. Khi rollback, xem lại source labels/duplicate scrape để không gây double counting.

## 15. Khi nào chọn Agent và khi nào giữ Server?

### 15.1. Những tình huống Agent thường phù hợp

- Nhiều edge/Kubernetes clusters, cần central storage và view tập trung.
- Các team chỉ chịu trách nhiệm discovery/scrape tại cluster, team khác quản lý query/rules.
- Edge có giới hạn CPU/RAM/disk, không cần local query/alerting.
- Muốn mở rộng ingestion theo cụm hoặc vùng mà không triển khai full Server ở mọi nơi.
- Metrics đã có backend Remote Write tương thích, HA/retention/ruler được xác nhận.
- Có khả năng monitor WAN connectivity, WAL buffer và remote-write backlog.

### 15.2. Những tình huống Server thường phù hợp

- Cần **query PromQL tại chỗ** khi WAN/central backend down.
- Phải chạy local alerting để đáp ứng safety/oncall ngay cả khi mất kết nối.
- Cần local persisted TSDB với retention vài ngày/tuần và forensic query offline.
- Chưa có remote-write receiver/queryable backend đáp ứng yêu cầu.
- Số targets nhỏ, vận hành một Server đơn giản hơn nhiều services phân tán.
- Dashboard/automation đang phụ thuộc trực tiếp Server query/rules/federation endpoints.

### 15.3. Mô hình phối hợp Agent + Server

Có thể triển khai:

~~~mermaid
flowchart LR
  A["Cluster A Agent"] --> C["Central receiver"]
  B["Cluster B Agent"] --> C
  C --> Q["Queryable storage"]
  Q --> G["Grafana"]
  Q --> R["Central ruler"]
  R --> AM["Alertmanager"]
  L["Local critical metrics"] --> S["Local Server with rules"]
  S --> AM
~~~

Một số workloads cần cả **local critical alerting** lẫn **global long-term view**. Trong trường hợp đó, giữ một Server tại chỗ cho metrics/rules có SLA độc lập, còn Agent/remote write phục vụ tập dữ liệu khác. Phải phân chia targets/labels để tránh scrape trùng không chủ đích.

### 15.4. Một bảng quyết định

| Tiêu chí | Agent | Server |
|---|---|---|
| Chỉ cần gửi metrics tới central | Rất phù hợp | Có thể làm, nhưng thường dư query/TSDB costs |
| Cần local Grafana query | Không | Có |
| Cần local rules/Alertmanager notifications | Không | Có |
| Central WAN không ổn định nhiều giờ | WAL buffer có giới hạn, rủi ro mất data | Có thể query/lưu local theo retention |
| Có backend Remote Write & query/ruler | Phù hợp | Cũng có thể remote write |
| Cần query lịch sử cục bộ 30 ngày | Không | Phải cấu hình storage/retention phù hợp |
| Có nhiều edge sites và một SRE backend team | Hữu ích | Có thể phức tạp hơn nếu full Server tại từng site |
| Chỉ một máy lab độc lập | Thường không cần | Đơn giản hơn |
| Muốn backfill/compaction ở edge | Không | Chọn hệ thống storage/rules phù hợp |
| Muốn tối thiểu storage local | Ít hơn nhưng vẫn cần Agent WAL | Nhiều hơn vì full TSDB |

**Kết luận quyết định:** Agent không “tốt hơn” Server một cách tuyệt đối; nó phù hợp khi nhiệm vụ **query/rules/history được chủ động chuyển sang hệ thống khác**.

## 16. Tình huống vận hành và bảng xử lý lỗi

### 16.1. Tình huống A — Agent healthy, Grafana no data

**Quan sát:**

~~~text
Agent /-/healthy: HTTP 200
Agent /api/v1/targets: checkout-api target UP
Grafana query central: no data
~~~

**Không kết luận** Prometheus/PromQL hỏng. Kiểm tra tuần tự:

1. Target đã scrape đúng metric name/path chưa?
2. Metric có bị `metric_relabel_configs` drop không?
3. `remote_write.url` có đúng receiver, TLS/auth không?
4. Có `write_relabel_configs` drop metric ở destination không?
5. Pending/errors và logs Remote Write có tăng không?
6. Receiver đã ingest vào đúng tenant/namespace chưa?
7. Grafana datasource có đúng backend, nhãn và time range không?

### 16.2. Tình huống B — Dashboards hoạt động, alerts biến mất sau migration

**Nguyên nhân thường gặp:** Ngày trước Server tự chạy `rule_files`; Agent không đánh giá rules. Raw data vẫn tới central nên dashboard còn hoạt động, nhưng không có central ruler/alertmanager pipeline.

**Khắc phục:** Đưa recording/alerting rules sang backend có query engine; xác minh evaluation health, dependencies và Alertmanager routing. Không cố “bật `rule_files` trong Agent”.

### 16.3. Tình huống C — Hai Agents cùng scrape làm tỷ lệ requests tăng gấp đôi

**Nguyên nhân có thể:** Active-active Agent replicas gửi cùng data với labels không được backend dedup hoặc central `sum` đang cộng qua replica label.

**Khắc phục:** Xem external labels và backend HA dedup config; kiểm tra raw series/timestamps/labels. Không xoá replica label tùy tiện để “hợp nhất” dữ liệu.

### 16.4. Tình huống D — Receiver down rồi phục hồi, lịch sử vẫn có gap

**Nguyên nhân có thể:** Outage kéo dài hơn khả năng giữ của Agent WAL, records cũ bị truncate, receiver reject samples đến muộn hoặc remote queue chưa catch up.

**Điều tra:** Timeseries freshness, remote queue metrics, Agent WAL retention flags, disk logs, receiver errors và mốc outage. Không coi WAL buffer là backup history dài hạn.

### 16.5. Tình huống E — Startup Agent thất bại sau khi copy config Server

**Log khả dĩ:**

~~~text
field rule_files is not allowed in agent mode
~~~

**Nguyên nhân:** Config Server có rules/alerting/remote_read không phù hợp với Agent semantics.

**Khắc phục:** Dùng `promtool check config --agent agent.yml`, chuyển rules/alerts sang central, tách file config Agent hợp lệ. Không chỉ đổi `--agent` rồi giữ cấu hình Server nguyên xi.

### 16.6. Bảng chẩn đoán nhanh

| Triệu chứng | Cần phân biệt | Hướng kiểm tra |
|---|---|---|
| Query API tại Agent không hoạt động | Hạn chế mode, không phải crash | Mode/flags và central query endpoint |
| UI Agent không có graph expression browser | Query engine bị bỏ | Dùng Grafana/backend |
| Agent có target list nhưng backend trống | Scrape vs forwarding | Remote write metrics + receiver logs |
| `promtool check config` Server PASS nhưng Agent FAIL | Stanza chỉ hợp lệ ở Server | `promtool check config --agent` |
| Recording rule output biến mất | Rule engine không chạy ở Agent | Central ruler |
| Alerts biến mất | Không có local alert evaluation | Central Alertmanager pipeline |
| Agent WAL path không có Server blocks | Đúng thiết kế Agent | `storage.agent.path` và docs |
| `storage.tsdb.retention.time` không giải quyết Agent backlog | Server flag khác Agent retention | `storage.agent.retention.*` |
| Agent pending tăng | Receiver/network/auth/backpressure | Queue metrics, TLS, HTTP status |
| Receiver 429 nhưng tăng max_shards làm tệ hơn | Overload receiver | Giảm áp lực, capacity/backoff |
| Agent disk đầy khi remote down | Buffer hữu hạn và WAL tăng | Capacity/truncation/outage |
| Agent healthy nhưng scrape failure | Health process khác health target | `/api/v1/targets`, scrape metrics |
| Agent UP nhưng external probe DOWN | Network path/visibility khác nhau | Probe route, readiness và firewall |
| Grafana đếm trùng sau HA | Labels/dedup sai | Replica identity, backend dedup |
| Lịch sử Server cũ không có ở backend | Agent không migrate TSDB blocks | Retention/migration plan |
| Agent restart lặp | Startup config, WAL path, probes, OOM | Logs, storage permissions/capacity |
| Không thấy self-metrics ở central | Agent không tự scrape/forward hoặc sender failed | Agent `/metrics`, target status, receiver |
| Query missing sau long outage | WAL truncate/mất sample hoặc receiver delayed | Timestamps, age, RPO và logs |
| Agent consumes too much RAM | Series churn/queue shards/cache | Labels, queue config, process metrics |
| Central ruler tính SLI sai | Late samples, labels, duplication | Evaluation timestamp, backend ingest delay |
| Query federation đọc Agent thất bại | Không local query source | Chuyển federation sang queryable backend |


## 17. Bài thực hành có kiểm soát: quan sát phần giữ và phần bị bỏ

### 17.1. Chuẩn bị lab

Bài thực hành giả định người học có quyền chạy một Prometheus riêng trong môi trường cô lập, **không phải production**. Cần:

- Một exporter test trả metrics tại `checkout-api:8080/metrics` hoặc một target tương đương.
- Một receiver Remote Write có thể ingest dữ liệu trong lab.
- Một queryable backend để chạy PromQL sau khi ingest.
- Quyền đọc logs, `/metrics`, `status/config` và `/api/v1/targets` của Agent.
- Một Agent WAL directory riêng, không trỏ sang TSDB Server đang chứa dữ liệu quan trọng.
- Phần mềm `prometheus` và `promtool` cùng phiên bản hoặc tương thích.

**Không thực hiện trên cluster chung** nếu chưa có phân quyền thay đổi và kế hoạch rollback. Đây là hướng dẫn tự thực hành, không có lệnh nào đã được chạy trên máy thật của người học.

### 17.2. Bước A — Viết file Agent hợp lệ

Dùng mẫu ở mục 7, thay remote URL giả định bằng receiver lab và bật auth/TLS nếu backend yêu cầu.

Kiểm tra:

~~~bash
promtool check config --agent agent.yml
~~~

Mục tiêu: nhận xác nhận config hợp lệ cho **Agent mode**. Nếu file chứa `rule_files`/`remote_read`/`alerting` không được phép, lệnh phải báo lỗi để bạn sửa trước khi chạy.

### 17.3. Bước B — Chạy Agent ở lab

~~~bash
./prometheus \
  --agent \
  --config.file=agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
~~~

Cần chắc chắn không có process khác dùng cùng `./agent-data` và receiver URL là lab. Agent bắt đầu scrape và gửi remote write theo cấu hình.

### 17.4. Bước C — Quan sát phần được giữ

Trong một terminal khác:

~~~bash
BASE='http://127.0.0.1:9095'

curl -fsS "$BASE/api/v1/status/buildinfo"
curl -fsS "$BASE/api/v1/status/config"
curl -fsS "$BASE/api/v1/targets"
curl -fsS "$BASE/metrics"
~~~

Bạn cần kiểm tra:

- Binary/mode khớp với startup args.
- Config đã được nạp đúng với `scrape_configs`/`remote_write`.
- Target test nằm trong danh sách active targets.
- `up`/scrape status cho biết target có được thu thập hay không.
- Self-metrics về remote storage có thể được tìm thấy nếu phù hợp với phiên bản.
- Trạng thái process và target là **hai thứ riêng**.

Khi in `status/config`, tránh copy secrets hoặc nội dung private vào báo cáo/ticket public.

### 17.5. Bước D — Xác minh giới hạn Query API

Trong khi Server mode có thể trả PromQL qua `/api/v1/query`, Agent **không hỗ trợ local query**. Không coi lỗi/unsupported response là bằng chứng Agent không scrape. Chuyển sang backend và query:

~~~promql
up{job="checkout-api"}
~~~

~~~promql
rate(http_requests_total{job="checkout-api"}[5m])
~~~

Kết quả chỉ có khi target xuất metric, Agent đã scrape, Remote Write đã gửi, receiver đã ingest và backend có query engine tương ứng.

### 17.6. Bước E — Xác minh rule engine bị lược bỏ

Thử **trên bản sao file cấu hình lab**, thêm `rule_files`, rồi chạy lại:

~~~bash
promtool check config --agent agent-with-rules.yml
~~~

Mục tiêu học là thấy validator từ chối cấu hình không phù hợp mode, không khởi động Agent với file rules sai. Sau đó đưa rule này vào **central Server/ruler** và kiểm tra recorded metric/alert tại backend.

### 17.7. Bước F — Kiểm tra mất kết nối receiver có kiểm soát

Chỉ trong **lab disposable**, ngắt receiver hoặc thay URL test bằng endpoint lỗi một cách có chủ đích trong một cửa sổ ngắn. Quan sát:

- Targets còn được scrape nếu exporter vẫn hoạt động.
- Remote pending/retry tăng.
- Agent WAL disk dùng thêm trong phạm vi workload.
- Backend thiếu sample mới hoặc bị chậm.
- Sau phục hồi, backlog có thể giảm và một phần samples được gửi bù.

**Không kéo dài outage quá lâu** chỉ để test giới hạn WAL trên hệ thống chứa dữ liệu quan trọng. Không xóa `agent-data` hoặc WAL khi receiver không nhận dữ liệu.

### 17.8. Bước G — Kết luận lab bằng hợp đồng hành vi

Hoàn thành bảng:

| Kiểm chứng | Kỳ vọng Agent | Nơi xác minh |
|---|---|---|
| Scrape target | Có | Targets/status/self-metrics |
| Service discovery | Có | UI/API discovery |
| Metric relabeling | Có | Config + samples ở backend |
| Remote Write forwarding | Có | Agent queue + backend receive |
| Buffer ngắn hạn khi receiver lỗi | Có giới hạn | Agent WAL/logs |
| Query PromQL cục bộ | Không | Tính năng mode |
| Recording rule cục bộ | Không | Validator/rule engine |
| Alerting rule cục bộ | Không | Validator/rule engine |
| Query Grafana | Ở backend | Central datasource |
| Alert notifications | Central evaluator + Alertmanager | Central monitoring |

## 18. Bài tập có đáp án

### Bài A — Agent còn scrape hay không?

Agent mode có tiếp tục gửi HTTP GET tới exporters không?

**Đáp án:** **Có**. Nó giữ service discovery và scrape pull semantics. Agent không thay exporter thành push client; **Remote Write mới là phần gửi dữ liệu đi** sau scrape.

### Bài B — Local query

Bạn trỏ Grafana datasource vào Agent HTTP port và chạy `rate(http_requests_total[5m])`. Kết quả?

**Đáp án:** Agent không hỗ trợ local PromQL query. Grafana phải trỏ vào queryable backend đã ingest samples. Agent UI targets có thể hoạt động dù query endpoint không hỗ trợ.

### Bài C — Chuyển Server sang Agent và giữ rules

Server cũ có `rule_files` để tạo `job:requests:rate5m`. Đổi `--agent` rồi giữ nguyên YAML. Recorded metric tiếp tục được tạo ở Agent chứ?

**Đáp án:** **Không**. Agent không chạy recording rules; cấu hình `rule_files` không hợp lệ theo validator hiện hành. Phải chuyển rule sang central Server/ruler.

### Bài D — Alertmanager có thay rule evaluator?

Agent gửi raw metrics tới central receiver, và Alertmanager đã chạy. Có tự gửi alert `up==0` không?

**Đáp án:** **Không**. Alertmanager không đánh giá PromQL. Cần rule evaluator (Prometheus Server/ruler) ở trung tâm để tạo alerts rồi gửi tới Alertmanager.

### Bài E — Local storage đã biến mất hoàn toàn?

Agent không dùng full Server TSDB. Điều đó có nghĩa nó không ghi file local nào?

**Đáp án:** **Sai**. Agent có **Agent WAL riêng** để buffer/retry remote write; chỉ không có full local TSDB blocks/index để query.

### Bài F — Flags đúng mode

Bạn cần đặt đường dẫn lưu buffer Agent. Chọn `--storage.tsdb.path` hay `--storage.agent.path`?

**Đáp án:** `--storage.agent.path`. `--storage.tsdb.path` dành cho Server mode và không biến persisted Server blocks thành Agent WAL.

### Bài G — Buffer 2 giờ hay 4 giờ?

Tài liệu Agent Mode nói buffer khoảng hai giờ; CLI bản hiện hành có `storage.agent.retention.max-time` mặc định 4h. Bạn có thể hứa mọi sample vẫn an toàn đúng 4 giờ khi receiver down không?

**Đáp án:** **Không**. Tài liệu/semantics có khác biệt giữa bản, và storage/queue/truncation cũng có giới hạn. Cần đọc flags của binary thực, đo WAL/backlog/disk và có RPO rõ ràng.

### Bài H — Receiver down nhưng targets UP

Targets được scrape thành công trong 20 phút nhưng central không thấy metrics mới. Có phải exporter lỗi không?

**Đáp án:** Chưa chắc. Có thể remote write queue/retry/receiver/auth lỗi. Xem metrics/HTTP status sender, logs và receiver. Phải phân biệt scrape thành công với forwarding thành công.

### Bài I — Hai Agent HA

Agent A và B cùng scrape một target, gửi cùng metric name/labels. Backend sẽ tự deduplicate đúng trong mọi trường hợp?

**Đáp án:** **Không**. Cần receiver/backend có HA dedup policy và external/replica labels đúng. Nếu không có thể double count hoặc bị reject duplicate/out-of-order samples.

### Bài J — Sharding mất một Agent

Targets được chia A/B, Agent A down, Agent B vẫn chạy. Targets của A có tự động được scrape bởi B không?

**Đáp án:** **Không có bảo đảm**. Chỉ có nếu discovery/sharding/failover logic được thiết kế và vận hành cho mục đích đó.

### Bài K — Server cũ còn lịch sử 15 ngày

Sau migration sang Agent, local TSDB Server cũ có tự được đưa sang remote backend không?

**Đáp án:** **Không**. Agent forwarding mới chỉ xử lý samples qua Agent pipeline. Lịch sử cũ cần kế hoạch retention/query migration/backfill riêng nếu có nhu cầu.

### Bài L — Kiểm tra config theo Agent mode

Lệnh nào cần dùng để xác nhận config tương thích Agent?

**Đáp án:**

~~~bash
promtool check config --agent agent.yml
~~~

Lệnh kiểm tra mặc định theo Server có thể chấp nhận cấu hình `rule_files` mà Agent sẽ từ chối.

### Bài M — Cùng binary, khác mode

Có phải tải một bộ exporter mới hoặc binary Agent riêng để chạy Prometheus Agent không?

**Đáp án:** Không. Agent là operational mode của **Prometheus binary**, bật bằng `--agent` trên phiên bản hiện hành. Exporters/clients vẫn theo scrape model quen thuộc.

### Bài N — Remote Write receiver là Grafana datasource?

Một HTTP receiver chỉ nhận Remote Write requests, không có query API. Có thể dùng URL ấy làm PromQL datasource cho Grafana không?

**Đáp án:** **Không tự động**. Phải có backend queryable hỗ trợ PromQL/query API tương thích. Nhận samples và query là hai năng lực khác nhau.

### Bài O — Monitoring của Agent khi nó chết

Agent tự scrape `/metrics` rồi gửi self-metrics về central. Nếu Agent down hoàn toàn, nó có tự gửi một metric mới thông báo down được không?

**Đáp án:** Không. Cần external probe/inventory và alerting độc lập; không chỉ dựa vào những samples đã được Agent forward trước khi chết.

### Bài P — Tính backlog

Agent ingest 20.000 samples/s; receiver down một giờ, không có data loss. Bao nhiêu samples xấp xỉ cần catch up?

**Đáp án:** `20.000 × 3.600 = 72.000.000` samples. Đây không phải số byte WAL và chưa tính extra metadata. Nếu buffer bị truncate, phần thực cần gửi có thể thấp hơn vì đã mất.

### Bài Q — Catch-up rate

Receiver xử lý 25.000 samples/s, traffic mới 20.000/s. Backlog 72 triệu samples cần bao lâu theo mô hình lý tưởng?

**Đáp án:** Net drain = 5.000 samples/s; `72.000.000 / 5.000 = 14.400 giây = 4 giờ`. Không có bảo đảm WAL retention đủ để giữ backlog này hoặc throughput duy trì không đổi.

### Bài R — Drop metric debug

Metric có labels `request_id` thay đổi mỗi request. Agent có thể dùng `metric_relabel_configs` drop metric trước Agent WAL không?

**Đáp án:** Có thể, sau khi xác minh metric không cần thiết. Nhưng làm vậy không sửa chi phí exporter tạo scrape payload/Agent parse body. Ưu tiên sửa instrumentation ở nguồn; nếu drop nhãn thay vì drop metric, cần tránh identity collision.

### Bài S — Chọn Agent hay Server

Một đội bắt buộc xem PromQL local và phát alert ngay cả khi WAN mất kết nối sáu giờ. Mode nào phù hợp hơn?

**Đáp án:** **Server mode** hoặc kiến trúc giữ Server cục bộ cho dữ liệu/rules quan trọng. Agent WAL đơn lẻ không phục vụ local PromQL/alerting và không bảo đảm buffer vô hạn.

### Bài T — Chuỗi điều tra khi Grafana no-data

Agent có target UP, receiver dường như hoạt động nhưng Grafana không có metric. Nêu ít nhất năm kiểm tra.

**Đáp án:** Tên metric/target; metric relabeling; write relabeling; remote-write pending/errors/TLS/auth; receiver tenant/ingest logs; label contract/external labels; query datasource/time range; central storage/indexing; HA dedup. Không kết luận đơn giản rằng “Agent bị lỗi query”.


## 19. Checklist production khi chọn Agent thay Server

### 19.1. Kiểm tra kiến trúc và hợp đồng dữ liệu

- [ ] Đã xác định các vai trò của Server cũ: scrape, local TSDB, query, rules, alerts, federation, remote write.
- [ ] Đã lựa chọn **backend nhận remote write**, không chỉ một URL HTTP bất kỳ.
- [ ] Backend có **storage/query API** đáp ứng Grafana và PromQL cần thiết.
- [ ] Có một rule evaluator/ruler phù hợp để chạy recording/alerting rules.
- [ ] Alertmanager được kết nối với **rule evaluator thật**, không kỳ vọng Agent gửi alert.
- [ ] Có kế hoạch retention, backup, RPO và query lịch sử ở trung tâm.
- [ ] Lịch sử local Server cũ có phương án migrate hoặc tiếp tục phục vụ riêng.
- [ ] Đã xác minh receiver protocol version, auth, TLS, tenant/namespace và ingest limits.
- [ ] Có hệ thống monitoring độc lập để báo Agent down hoặc backend mất dữ liệu.

### 19.2. Xác minh những phần giữ lại

- [ ] Service discovery hoạt động với quyền và namespace phù hợp.
- [ ] `scrape_configs`, `relabel_configs`, `metric_relabel_configs` được kiểm tra trong Agent mode.
- [ ] Exporters vẫn được **pull** bằng `scrape_interval`/`scrape_timeout` và auth/TLS đúng.
- [ ] Những metric labels cần thiết không bị relabel drop hoặc collision.
- [ ] `remote_write` có URL và credentials hợp lệ, và receiver thực sự nhận data.
- [ ] `write_relabel_configs` chỉ loại dữ liệu có chủ đích, không làm mất SLI/alerts.
- [ ] `external_labels` xác định đúng cluster/replica, không tạo duplicate/out-of-order sai.
- [ ] Agent self-metrics/status/targets có thể được quan sát đúng quyền.
- [ ] Có đo scrape sample volume, label cardinality và churn, không chỉ health status.

### 19.3. Xác minh những phần bị bỏ

- [ ] Không thiết kế Grafana gọi `/api/v1/query` của Agent.
- [ ] Không giữ `rule_files` trong cấu hình Agent.
- [ ] Không kỳ vọng Agent đánh giá recording rules hay phát alerting rules.
- [ ] Không cấu hình `remote_read` như cách thay thế local query Agent.
- [ ] Không coi Agent WAL là full local TSDB phục vụ history.
- [ ] Không dùng `storage.tsdb.path` hoặc Server retention flags để cấu hình Agent storage.
- [ ] Không nhầm web UI status/Targets còn hoạt động với PromQL engine còn hoạt động.
- [ ] Đã chuyển những recording/alerting rules trước đây sang hệ thống mới và kiểm tra kết quả.

### 19.4. Khởi động, version và validation

- [ ] Xác minh version với `prometheus --version` và cờ `--agent` trong `--help`.
- [ ] Không copy `--enable-feature=agent` từ tài liệu lịch sử mà chưa kiểm tra bản binary.
- [ ] Chạy `promtool check config --agent agent.yml` trước rollout.
- [ ] `--storage.agent.path` chỉ tới thư mục Agent riêng, không phải Server TSDB path.
- [ ] Chỉ định web listen address/port có chủ đích; có network policy và TLS/auth phù hợp.
- [ ] Loaded config, flags, build/version được đọc lại sau startup hoặc reload.
- [ ] Không xem Agent `/-/ready` 200 là bằng chứng remote write/receiver/query đều tốt.
- [ ] Không bật lifecycle/admin APIs chỉ để xem status.

### 19.5. WAL, backpressure và giám sát remote write

- [ ] Đã xem phiên bản thực hỗ trợ những cờ `storage.agent.retention.*` nào và giá trị runtime.
- [ ] Không coi 2h hoặc 4h là SLA buffer được bảo đảm trong mọi tình huống.
- [ ] Đã đo samples/s, WAL disk usage, backlog, memory và retry rate khi receiver chậm.
- [ ] Remote-write queues có capacity/shards phù hợp với cả Agent lẫn receiver.
- [ ] Có alert/black-box check cho receiver unreachable, Agent down, data age và disk pressure.
- [ ] RPO khi mất kết nối dài đã được thỏa thuận với người dùng dữ liệu.
- [ ] Không xóa/truncate Agent WAL thủ công để xử lý backlog hay lỗi auth.
- [ ] Khi receiver phục hồi, đã theo dõi khả năng catch up thay vì chỉ nhìn HTTP 200.
- [ ] Có kế hoạch xử lý samples bị mất hoặc duplicate trong lúc failover/HA.

### 19.6. HA và migration

- [ ] Đã chọn rõ active/active scrape hay sharding; có phương án failover tương ứng.
- [ ] Backend HA dedup đúng nhãn replica và policy được kiểm chứng bằng raw/query.
- [ ] Hai Agents không ghi vào cùng một Agent WAL data path.
- [ ] Canary rollout được thiết kế tránh double counting dữ liệu production.
- [ ] Alerts/rules/dashboards đã được di chuyển và test ở cùng mốc UTC.
- [ ] Có rollback plan không giả định Agent WAL có thể chuyển thành Server TSDB bằng một flag.
- [ ] Không chuyển hết traffic trước khi central query, rules và data freshness đạt yêu cầu.
- [ ] Đã ghi rõ owner/capacity/cost của remote receiver, ruler, Grafana và Agent fleet.

**Tóm tắt cần nhớ:** Prometheus Agent **giữ discovery, target/metric relabeling, pull scraping và remote write**, nhưng **bỏ local PromQL query, full queryable TSDB, recording rules, alerting rules và remote read**. Nó dùng **Agent WAL giới hạn** để chuyển tiếp samples chứ không phải local history storage. Muốn dùng Agent thành công, phải thiết kế trước **receiver + storage/query + central rules/alerts + HA/monitoring**, rồi mới chuyển Server sang mode mới.

## Tài liệu tham khảo

1. [Prometheus — Agent Mode: retained scraping, removed querying/rules, Agent WAL](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
2. [Prometheus — Command line: --agent, --storage.agent.path, retention flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
3. [Prometheus — promtool check config --agent](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
4. [Prometheus — Configuration: scrape_configs, relabel_configs, remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
5. [Prometheus — Remote write tuning: queue shards, backlog và series cache](https://prometheus.io/docs/practices/remote_write/)
6. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
7. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
8. [Prometheus — HTTP API: targets, status, build info và query APIs](https://prometheus.io/docs/prometheus/latest/querying/api/)
9. [Prometheus — Management API: healthy, ready, reload](https://prometheus.io/docs/prometheus/latest/management_api/)
10. [Prometheus — Storage: local TSDB, WAL, blocks, retention](https://prometheus.io/docs/prometheus/latest/storage/)
11. [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
12. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
13. [Prometheus — External labels and metric labels in the data model](https://prometheus.io/docs/concepts/data_model/)
14. [Prometheus — Instrumentation and cardinality best practices](https://prometheus.io/docs/practices/instrumentation/)
15. [Prometheus — Feature flags and version-specific behavior](https://prometheus.io/docs/prometheus/latest/feature_flags/)
16. [Prometheus Blog — Introducing Agent Mode (2021), dành cho bối cảnh lịch sử](https://prometheus.io/blog/2021/11/16/agent/)
17. [Prometheus — Querying basics, labels và lookback/staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
18. [Prometheus — PromQL operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)

**Ghi chú phiên bản:** Agent Mode đã thay đổi từ giai đoạn thử nghiệm với `--enable-feature=agent` đến cờ `--agent` trong CLI hiện hành. Trang Agent Mode khái quát thời gian đệm tạm khoảng hai giờ, còn CLI hiện tại công bố `--storage.agent.retention.min-time` và `max-time` với defaults tương ứng. Do đó hãy **ưu tiên help/flags, loaded config và tài liệu đúng phiên bản triển khai**, không chọn số retention theo một ví dụ lịch sử. Nội dung và ngưỡng minh họa trong bài không phải kết quả đo hay cấu hình đã được áp dụng cho một hệ thống production cụ thể.
