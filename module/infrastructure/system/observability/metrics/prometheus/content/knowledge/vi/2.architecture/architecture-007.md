# Phân biệt Server mode, Agent mode và hệ thống lưu trữ từ xa

Trong kiến trúc Prometheus, **Server mode** và **Agent mode** là hai chế độ chạy của tiến trình Prometheus; **hệ thống lưu trữ từ xa (remote storage)** là thành phần hoặc dịch vụ **bên ngoài** nhận, lưu và có thể cung cấp dữ liệu metrics cho truy vấn. Ba khái niệm liên quan chặt chẽ nhưng không ở cùng một tầng kiến trúc.

Bài học thuộc chương **Kiến trúc** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Kiến thức này giúp bạn chọn nơi scrape và lưu dữ liệu time series, phân phối thu thập qua nhiều cụm, xây dựng PromQL và recording/alerting rules, kết nối Grafana, quản lý TSDB, retention, hiệu năng và cardinality. Điểm xuất phát là một câu hỏi thực tế: **dữ liệu cần được truy vấn ngay tại nơi scrape hay chỉ cần chuyển về một hệ thống trung tâm?**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả luồng **target → scrape → WAL/TSDB hoặc Agent WAL → remote_write → remote storage → query**.
2. Phân biệt đầy đủ chức năng của Server mode, Agent mode và remote storage: lưu trữ, truy vấn PromQL, rules, alerting, khả năng chịu lỗi và vận hành.
3. Cấu hình một Prometheus Server có lưu cục bộ và `remote_write`; cấu hình cùng cơ chế scrape trong Agent mode.
4. Phân biệt `remote_write`, `remote_read`, federation và việc bật remote write receiver.
5. Chọn mô hình cho phòng lab, cụm sản xuất, nhiều cluster, lưu trữ dài hạn hoặc đường truyền mạng không ổn định.
6. Chẩn đoán các trường hợp **scrape thành công nhưng remote không có dữ liệu**, queue bị dồn và nguy cơ mất mẫu khi backend không nhận dữ liệu.

## 2. Ba khái niệm nằm ở ba vai trò nào?

### Server mode: Prometheus vừa thu thập vừa phục vụ truy vấn

Đây là chế độ chạy Prometheus thông thường (mặc định nếu không bật `--agent`):

- Tìm target bằng `static_configs` hoặc service discovery, áp dụng relabeling, **scrape HTTP** và ghi nhận time series.
- Ghi dữ liệu vào **TSDB cục bộ** gồm vùng dữ liệu đang nạp (head), **WAL** để hỗ trợ phục hồi và các block đã compact trên đĩa.
- Trả lời PromQL qua HTTP API và giao diện truy vấn; Grafana có thể sử dụng chính Prometheus Server làm data source.
- Đánh giá **recording rules** và **alerting rules**; cảnh báo có thể được gửi tới Alertmanager.
- Có thể cấu hình thêm `remote_write` để **gửi bản sao samples** tới nơi lưu trữ khác, hoặc `remote_read` để lấy dữ liệu từ backend tương thích.

TSDB cục bộ **không tự trở thành cơ sở dữ liệu phân tán**. Một Prometheus Server giữ dữ liệu của chính nó theo cấu hình retention; cần thiết kế riêng cho high availability, backup, lưu trữ dài hạn và truy vấn nhiều cụm.

### Agent mode: Prometheus tập trung vào scrape và chuyển tiếp

**Prometheus Agent mode** dùng **cùng binary Prometheus** với Server mode, bật bằng `--agent` ở các phiên bản hiện hành. Nó giữ phần **service discovery, relabeling, scrape HTTP và remote_write**, nhưng không vận hành TSDB đầy đủ để phục vụ query cục bộ.

- Dữ liệu scrape đi vào **Agent WAL** tối ưu cho chuyển tiếp, sau đó được gửi qua `remote_write`.
- Agent giữ dữ liệu chưa gửi trong **bộ đệm có thời hạn** trên đĩa khi đích đến tạm không truy cập được; không dùng để lưu lịch sử dài hạn và truy vấn lại tại chỗ.
- **Không thực thi PromQL query cục bộ**, không đánh giá recording rules, không thực thi alerting rules.
- Vẫn có giao diện phục vụ kiểm tra cấu hình, targets, discovery và các chỉ số tự giám sát; nhưng giao diện này **không thay thế** Prometheus query API của Server mode.

Vì vậy Agent mode phù hợp làm **collector ở sát ứng dụng** trong kiến trúc mà việc truy vấn, lưu dữ liệu và đánh giá rules đã được chuyển tới hệ thống trung tâm.

**Phân biệt tên gọi:** Agent mode ở đây là **chế độ của Prometheus**, không đồng nghĩa với mọi sản phẩm ngoài hệ sinh thái có chữ “Agent” (ví dụ các collector chuyên dụng). Một collector khác có thể gửi qua remote write hoặc OTLP nhưng có cấu hình và tính năng riêng.

### Remote storage: nơi nhận và giữ dữ liệu ngoài collector

Một hệ thống lưu trữ từ xa là backend có khả năng **nhận metrics** bằng giao thức phù hợp, thường là **Prometheus Remote Write**. Tùy sản phẩm, backend có thể:

- Lưu giữ metrics trong thời gian dài hơn retention cục bộ.
- Phân phối dữ liệu qua nhiều máy/đĩa/object storage; mở rộng ingest và query.
- Hỗ trợ nhiều cluster, tenant, chính sách bảo mật, nén hoặc giảm độ phân giải.
- Cung cấp PromQL-compatible query API cho Grafana, rule evaluation và hệ thống cảnh báo; **không phải mọi backend chỉ nhận dữ liệu đều hỗ trợ đầy đủ các chức năng này**.

Ví dụ những hướng triển khai cần khảo sát theo sản phẩm là **Grafana Mimir**, **Thanos** (với các thành phần nhận/query/store phù hợp), **VictoriaMetrics**, các dịch vụ managed metrics tương thích remote write. Đây là **những hệ thống khác Prometheus Agent mode**: Agent gửi dữ liệu đến chúng, còn chính backend quyết định retention, phân tán, HA và chức năng truy vấn.

## 3. Bảng so sánh nhanh

| Tiêu chí | Prometheus Server mode | Prometheus Agent mode | Remote storage/backend |
|---|---|---|---|
| Bản chất | Chế độ vận hành mặc định của Prometheus | Chế độ vận hành của **cùng binary** | Dịch vụ/hệ thống độc lập, lựa chọn theo nhu cầu |
| Service discovery và scrape HTTP | Có | Có | Thường không cần scrape trực tiếp trong kiến trúc này; phụ thuộc sản phẩm |
| Ghi dữ liệu cục bộ | **TSDB** với WAL, head và blocks | **WAL chuyển tiếp** có thời hạn, không lưu blocks để query tại chỗ | Cơ chế lưu phụ thuộc backend (disk, object storage, phân tán...) |
| Truy vấn PromQL tại thành phần | **Có** | **Không** | Có nếu backend cung cấp query API/engine tương thích |
| Recording/alerting rules | **Có** | **Không** | Phụ thuộc sản phẩm; có thể cần một thành phần rule evaluator riêng |
| `remote_write` ra ngoài | **Có thể bật** | **Luồng sử dụng chính** | Có thể làm nơi **nhận** remote write |
| Retention dữ liệu truy vấn | Theo cấu hình TSDB cục bộ | Không phục vụ lịch sử truy vấn tại chỗ | Theo chính sách của backend |
| Phụ thuộc kết nối đến backend để có dữ liệu trung tâm | Có nếu cấu hình gửi từ xa; **truy vấn cục bộ vẫn có thể hoạt động** khi remote lỗi | **Có**, vì không có query cục bộ | Phụ thuộc tính sẵn sàng của các thành phần ingest, storage và query |
| Điểm mạnh | Quan sát cục bộ, rules và debug nhanh | Thu thập gọn nhẹ, mở rộng qua nhiều vị trí | Lưu dài hạn và/hoặc truy vấn tập trung với khả năng mở rộng tùy thiết kế |
| Hạn chế chính | Giới hạn theo một nút TSDB; chi phí lưu/query tại từng nơi | Không tự truy vấn/alert; bộ đệm gửi có giới hạn | Thêm vận hành, mạng, chi phí, quyền truy cập và tương thích API |

**Hai lỗi suy luận phổ biến:** “Có `remote_write` thì Prometheus phải là Agent” là sai, vì **Server mode cũng có remote_write**. “Đã dùng Agent thì không còn đĩa” cũng sai, vì Agent **cần dung lượng đĩa cho WAL chuyển tiếp**, dù không duy trì TSDB đầy đủ.

## 4. Luồng dữ liệu và ranh giới chịu trách nhiệm

### 4.1. Server mode độc lập

```mermaid
flowchart LR
    App["App / exporter<br/>HTTP /metrics"] -->|"Prometheus chủ động scrape"| Server["Prometheus Server"]
    Server --> WAL["WAL + head + TSDB blocks"]
    WAL --> Query["PromQL + recording/alerting rules"]
    Query --> Grafana["Grafana / Alertmanager"]
```

**Dữ liệu được lưu và truy vấn ngay tại nơi thu thập.** Với mô hình này, hệ thống vẫn phải dự phòng cho đĩa đầy, node lỗi, mất dữ liệu cục bộ và giới hạn retention. Grafana trỏ trực tiếp tới Prometheus Server; Server đánh giá alerting rules nếu có cấu hình.

### 4.2. Server mode kết hợp remote storage

```mermaid
flowchart LR
    A["App / exporter"] -->|"HTTP scrape"| S["Prometheus Server"]
    S --> L["Local TSDB<br/>PromQL + rules"]
    S --> W["WAL / remote_write queue"]
    W -->|"HTTP Remote Write"| R["Remote storage"]
    L --> G1["Grafana cục bộ"]
    R --> G2["Query API của backend<br/>/ Grafana trung tâm"]
```

Server thực hiện **hai trách nhiệm song song**: phục vụ truy vấn/rules từ local TSDB và gửi samples được chọn đến remote backend. Nếu backend tạm lỗi, scrape và truy vấn cục bộ có thể vẫn hoạt động; queue remote_write sẽ thử gửi lại trong phạm vi dữ liệu còn giữ trong WAL. Remote storage **không tự trở thành bản sao hoàn chỉnh của mọi thứ**: kiểm tra bộ lọc, metadata, exemplar/native histogram, protocol và khả năng ingest của backend.

### 4.3. Agent mode với remote storage

```mermaid
flowchart LR
    A["App / exporter"] -->|"HTTP scrape"| Agent["Prometheus Agent"]
    Agent --> WAL["Agent WAL<br/>buffer tạm thời"]
    WAL --> Q["Remote Write queue<br/>batch + retry"]
    Q -->|"HTTP Remote Write"| R["Remote storage"]
    R --> API["Query API / rule engine<br/>tùy backend"]
    API --> G["Grafana / cảnh báo trung tâm"]
```

Agent **không tự đánh giá rules và không có TSDB query cục bộ**. Các khả năng đó phải được cấp bởi backend hoặc một thành phần query/rules khác. Sơ đồ biểu diễn luồng phổ biến; có những backend chỉ làm nhiệm vụ lưu và cần bộ phận truy vấn riêng.

**Chiều truyền dữ liệu:** ứng dụng vẫn **được scrape theo mô hình pull**, dù Prometheus sau đó **push** dữ liệu đã scrape bằng remote write. Vì thế remote write **không giống Pushgateway**: Pushgateway nhận push từ batch job, còn remote write truyền samples giữa các thành phần giám sát.

## 5. Bên trong Server mode: TSDB và WAL

Server mode ghi các sample thành chuỗi thời gian được định danh bởi tên metric và tập nhãn. Một mẫu có thể là:

```text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  method="GET",
  status="200"
} 54211
```

Đường đi rút gọn khi scrape:

1. Service discovery cung cấp target; `relabel_configs` quyết định nhãn target và có thể loại target.
2. HTTP scrape lấy mẫu; `metric_relabel_configs` có thể lọc/biến đổi samples trước khi ingest.
3. Prometheus ghi samples vào vùng **head** của TSDB, dùng **WAL** hỗ trợ khôi phục khi quá trình dừng bất ngờ.
4. Các samples được tổ chức thành **blocks** trên đĩa và compact về sau. Dữ liệu cũ được loại theo retention.
5. PromQL và rules đọc local TSDB, truy vấn trả về giá trị tính toán, có thể dùng ngay cho dashboard và cảnh báo.

WAL của Server là **một phần của hệ thống lưu trữ cục bộ**, không phải một kho truy vấn riêng và cũng không có nghĩa Server đang gửi remote write. Khi bật `remote_write`, cơ chế gửi từ xa đọc luồng dữ liệu cần gửi từ WAL để đưa vào các hàng đợi theo shard, gửi theo batch và retry khi gặp lỗi.

Ví dụ cấu hình thời gian lưu tại Server:

```bash
prometheus \
  --config.file=server.yml \
  --storage.tsdb.path=./server-data \
  --storage.tsdb.retention.time=7d \
  --web.listen-address=:9090
```

Lệnh trên giả định chạy trong shell kiểu Bash và có file `server.yml` hợp lệ. Retention 7 ngày là **ví dụ**, không phải giá trị mặc định hay bắt buộc. Bạn có thể đặt thêm giới hạn dung lượng bằng `--storage.tsdb.retention.size`; lựa chọn sẽ phụ thuộc tốc độ ingest và dung lượng đĩa. Thời gian lưu của Server **không thay thế** chính sách retention trên remote backend.

## 6. Bên trong Agent mode: thu thập và chuyển tiếp

Một Agent vẫn có:

- `scrape_configs`, `job_name`, `scrape_interval`, `scrape_timeout`, service discovery và auth/TLS của target.
- `relabel_configs` và `metric_relabel_configs` để kiểm soát danh sách target và samples.
- `remote_write` với xác thực, bộ đệm queue, retry/backoff và `write_relabel_configs`.
- Endpoint quản trị/status và metrics về hoạt động của chính Agent để đội vận hành giám sát.

Một Agent **không** được dùng làm endpoint PromQL cho Grafana và không xử lý `rule_files` theo cách Server làm. Thư mục `--storage.agent.path` lưu **Agent WAL**, khác thư mục `--storage.tsdb.path` của Server. Không tái sử dụng cùng một thư mục dữ liệu giữa hai chế độ.

Trong tài liệu Prometheus Agent hiện hành, dữ liệu chưa gửi thành công được giữ trong **bộ đệm WAL có thời hạn khoảng hai giờ** trong cơ chế mặc định được mô tả. Vì cơ chế và cờ có thể thay đổi theo phiên bản, hãy **kiểm tra khả năng giữ backlog của đúng phiên bản** trước khi dựa vào nó cho yêu cầu không mất dữ liệu. Cúp mạng lâu hơn cửa sổ lưu có thể làm mất mẫu chưa gửi; **Agent không phải hệ thống lưu trữ bền vững thay remote backend**.

Ví dụ chạy Agent:

```bash
prometheus \
  --agent \
  --config.file=agent.yml \
  --storage.agent.path=./agent-wal \
  --web.listen-address=:9095
```

Lệnh này giả định `agent.yml` chứa `remote_write` hợp lệ. `--agent` là cách bật được tài liệu Prometheus hiện hành hướng dẫn; một số tài liệu Prometheus đời đầu có thể nhắc cờ thử nghiệm `--enable-feature=agent`, cần đối chiếu với phiên bản đang chạy. UI Agent thường dùng cổng `9095` và có trang targets/configuration, nhưng **không cung cấp khả năng truy vấn PromQL cục bộ** như Server mode.

## 7. Remote Write: giao thức chuyển samples sang backend

`remote_write` là **cấu hình phía gửi**, cho phép Prometheus Server hoặc Agent truyền dữ liệu đã thu thập tới một endpoint tương thích. Prometheus đọc dữ liệu từ WAL, chia queue thành các shard, gom batch để gửi qua HTTP. Mỗi destination có queue riêng.

```mermaid
flowchart LR
    Scrape["Scrape + labels"] --> WAL["WAL"]
    WAL --> Shards["Remote Write queue<br/>shards + batches"]
    Shards -->|"HTTP / retry / backoff"| Receiver["Remote Write receiver"]
    Receiver --> Storage["Backend storage"]
```

Các khái niệm cần tách rõ:

| Thuật ngữ | Nghĩa chính xác |
|---|---|
| `remote_write` | **Phía gửi** gửi samples/series và metadata tùy giao thức tới receiver. |
| `remote_write receiver` | **Phía nhận** hỗ trợ giao thức Remote Write trên một HTTP endpoint. |
| `remote_read` | Prometheus Server lấy **raw samples** từ backend có hỗ trợ Remote Read để thực hiện PromQL tại **Prometheus đọc**; không phải bản thân remote write. |
| Query API của backend | API truy vấn mà backend cung cấp, có thể tương thích PromQL/Grafana; không phải backend nào cũng giống nhau. |
| `/federate` | Cơ chế **Prometheus scrape dữ liệu tổng hợp hoặc chọn lọc từ Prometheus khác**, khác cơ chế truyền samples qua Remote Write. |
| `Pushgateway` | Gateway nhận push của batch job, sau đó **được Prometheus scrape**, không phải remote TSDB tổng quát. |

**Remote Write 1.0 và 2.0:** hệ sinh thái có nhiều phiên bản thông điệp Remote Write. Một số tùy chọn gửi metadata, exemplars hoặc native histograms khác nhau theo protocol/version và backend. **Không đổi `protobuf_message` hoặc bật tính năng mới chỉ vì sender hỗ trợ; cần xác minh receiver tương thích**.

### Thứ tự relabeling cần biết

```text
Service discovery
   -> relabel_configs             (lọc / sửa target trước scrape)
   -> scrape HTTP
   -> metric_relabel_configs      (lọc / sửa sample trước ingest)
   -> TSDB/WAL hoặc Agent WAL
   -> thêm external_labels khi gửi ra ngoài nếu chưa có nhãn đó
   -> write_relabel_configs       (lọc / sửa series trước remote_write)
   -> remote backend
```

Trong Server mode, nếu `write_relabel_configs` loại một series thì series đó **vẫn có thể còn trong local TSDB**, vì thao tác lọc chỉ áp dụng trước khi gửi remote. Trong Agent mode, series bị loại khỏi remote write sẽ **không có nơi truy vấn cục bộ để khôi phục qua PromQL**. Các relabel rules cần được review và thử nghiệm kỹ.

## 8. Cấu hình mẫu: Server gửi lên remote storage

Tệp ví dụ `server.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-east
    collector: server-a

scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]
        labels:
          environment: prod

remote_write:
  - name: central_metrics
    url: https://metrics.example.internal/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

**Phạm vi ví dụ:** `node-exporter:9100`, URL remote và tệp token là **giá trị minh họa**. Cần thay bằng địa chỉ endpoint và đường dẫn thật mà tiến trình Prometheus truy cập được; đừng giả định mọi backend đều dùng `/api/v1/push`. Cấp quyền đọc token chỉ cho tiến trình phù hợp, cấu hình TLS đúng CA; không đưa token thật vào YAML được commit.

Một Prometheus Server chạy với cấu hình này:

1. Scrape metrics từ node exporter mỗi 15 giây.
2. Lưu samples vào local TSDB tại `--storage.tsdb.path`.
3. Cho phép truy vấn local như `up{job="node"}` và áp dụng rule files nếu được bổ sung trong cấu hình.
4. Đọc WAL và gửi dữ liệu qua `remote_write` tới backend.

Nếu remote backend ngừng hoạt động trong thời gian ngắn, **local TSDB có thể vẫn tiếp tục thu thập và phục vụ truy vấn**. Tuy nhiên các samples remote_write chưa gửi sẽ tích lũy. Không được nhầm local retention 7 ngày với khả năng **phát lại mọi dữ liệu chưa gửi suốt 7 ngày**: đường gửi remote_write có **giới hạn riêng theo WAL và hàng đợi**.

### Cấu hình lọc dữ liệu trước khi gửi remote

Nếu muốn chỉ gửi một nhóm metrics ra hệ thống trung tâm, có thể dùng:

```yaml
remote_write:
  - name: central_node
    url: https://metrics.example.internal/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "node_.*|up"
        action: keep
```

Đây là **đoạn thay thế phần `remote_write`** của ví dụ phía trên trong một bài thực hành tách biệt; nó **không có phần xác thực**, nên trong production phải bổ sung lại cấu hình auth/TLS phù hợp. `keep` ở đây giữ các metric có tên khớp mẫu, đồng nghĩa **loại mọi metric khác khỏi luồng gửi remote**. Đừng áp dụng mẫu lọc này khi chưa kiểm kê dashboards, SLO và alerts cần các metrics bị loại. `external_labels` được áp dụng trước khi xét `write_relabel_configs`.

## 9. Cấu hình mẫu: Agent thu thập tại edge

Giả sử mỗi cluster cần một collector gọn nhẹ, còn lưu trữ và truy vấn đặt tại trung tâm. Tệp `agent.yml` có thể dùng:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: prod-west
    collector: agent-west-1

scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]
        labels:
          environment: prod

remote_write:
  - name: central_metrics
    url: https://metrics.example.internal/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

Sử dụng lệnh `prometheus --agent --config.file=agent.yml --storage.agent.path=./agent-wal` như ở mục 6. Ở Agent:

- Trang **Status → Targets** giúp kiểm tra đích scrape và lỗi kết nối HTTP.
- `/metrics` của bản thân Agent và logs giúp đánh giá backlog, retry, dropped samples.
- **Không** trỏ Grafana tới URL API của Agent với kỳ vọng truy vấn các metrics đã thu thập. Grafana cần trỏ tới **query API trung tâm** có hỗ trợ PromQL.
- Recording/alerting rules phải đặt tại **Server/remote ruler tương thích**; bản thân Agent không đánh giá.

Nếu vận hành Server và Agent **song song** để đối chiếu trong lab, đừng để chúng phát cùng nhãn nguồn và cùng chuỗi từ một target vào backend mà không có kế hoạch xử lý duplicate samples. Thông thường, khi thử hai chế độ trên cùng nguồn, nên **chạy lần lượt từng chế độ** hoặc dùng labels riêng và truy vấn lọc theo collector.

## 10. Remote storage có nghĩa gì đối với HA, retention và query?

### 10.1. Lưu trữ dài hạn là quyết định của backend

Prometheus Server có local TSDB, ví dụ giữ 7 hoặc 15 ngày. Đặt `remote_write` chỉ có nghĩa là **bắt đầu chuyển dữ liệu sang nơi nhận**; retention của backend phải được cấu hình và kiểm chứng riêng. Một số hệ thống sử dụng object storage làm lớp lưu trữ dài hạn, một số dùng các node lưu dữ liệu riêng, một số cung cấp dịch vụ managed. Khi chọn cần khảo sát:

- **Ingestion capacity:** số samples/giây, spikes, giới hạn series/tenant, tỷ lệ rejected samples.
- **Durability:** replication, backup, vùng lỗi, object storage và phục hồi sau sự cố.
- **Query behavior:** có PromQL API hay không; giới hạn query range/concurrency, caching, downsampling và tính nhất quán của dữ liệu mới.
- **Retention:** dữ liệu cũ có thực sự được lưu/đọc theo SLA hay không.
- **Compatibility:** Remote Write protocol version, metadata, exemplars, histograms, auth và multi-tenancy.

**Lưu dài hạn không tự có nghĩa là query nhanh:** một dashboard có truy vấn cardinality cao hoặc quét nhiều năm vẫn có thể rất đắt. Recording rules, tối ưu nhãn, giới hạn truy vấn và chọn khoảng thời gian hợp lý vẫn cần thiết.

### 10.2. High availability ở phía scrape

Để tránh mất quan sát khi một collector hỏng, có thể chạy **hai Server hoặc hai Agent** scrape cùng một nhóm target. Cần phân biệt **thu thập dự phòng** với **khử trùng lặp dữ liệu ở nơi đọc**.

Ví dụ external labels:

```yaml
# Collector thứ nhất
global:
  external_labels:
    cluster: production-east
    replica: collector-a
```

```yaml
# Collector thứ hai
global:
  external_labels:
    cluster: production-east
    replica: collector-b
```

Hai collector có thể gửi hai bản của cùng phép đo, khác nhãn `replica`. Backend **phải có cơ chế HA dedup phù hợp** nếu muốn truy vấn nhìn thấy một luồng logic duy nhất. Nếu backend không khử trùng lặp, biểu thức `sum(rate(http_requests_total[5m]))` có thể **đếm đôi** khi cộng cả hai replica. Không tự động loại nhãn `replica` bằng relabeling trên cả hai sender: việc làm hai luồng có cùng bộ nhãn có thể gây xung đột samples, out-of-order hoặc sai tổng hợp.

### 10.3. Remote Read không biến Prometheus thành cluster query

`remote_read` cho phép Prometheus Server đọc **raw samples** từ endpoint hỗ trợ rồi **tự** thực thi PromQL trên các samples đã lấy. Đây là một đường đọc bổ sung, **không mặc nhiên là hệ thống truy vấn phân tán**. Một backend có query API riêng có thể cho Grafana gọi trực tiếp; khác với việc Prometheus đọc dữ liệu bằng Remote Read.

**Đừng mặc định bật receiver ở Prometheus Server như remote storage production:** Prometheus có thể nhận Remote Write tại `/api/v1/write` khi bật `--web.enable-remote-write-receiver`, nhưng việc biến một Server độc lập thành điểm nhận tập trung không thay thế thiết kế backend phân tán, HA và ingestion có kiểm soát.

## 11. Giám sát đường remote_write và xử lý sự cố

### Những metrics đáng theo dõi

Các chỉ số tự giám sát phổ biến trong Prometheus (kiểm tra tên thực tế theo phiên bản và mode):

| Metric | Ý nghĩa vận hành |
|---|---|
| `up{job="node"}` | Trạng thái scrape target, **không nói remote_write đã giao thành công**. |
| `scrape_duration_seconds` | Một lượt scrape mất bao lâu; giúp nhận biết target chậm hoặc gần timeout. |
| `prometheus_remote_storage_samples_pending` | Số samples đang chờ trong queue shards, có thể tăng khi backend chậm hoặc không nhận được request. |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Timestamp cao nhất mà queue đã gửi thành công; dùng đánh giá **độ trễ đường gửi**. |
| `prometheus_remote_storage_samples_failed_total` | Samples gửi thất bại không thể hoàn tất; cần đối chiếu nguyên nhân và nhãn endpoint. |
| `prometheus_remote_storage_samples_retried_total` | Lượt retry samples do lỗi có thể khôi phục; xu hướng tăng kéo dài cần điều tra mạng/backend. |
| `prometheus_tsdb_head_series` (Server) | Số series trong head TSDB, giúp phát hiện cardinality/phình bộ nhớ cục bộ. |

Ví dụ các PromQL sau chạy được tại **Prometheus Server có lưu những metrics tự giám sát**, hoặc tại **backend trung tâm** nếu bản thân Agent/Server đã được scrape và đẩy metrics của chính mình lên backend:

```promql
# Số samples đang chờ gửi, phân theo cấu hình remote_write.
sum by (remote_name) (prometheus_remote_storage_samples_pending)
```

```promql
# Độ trễ gần đúng so với thời điểm sample mới nhất đã gửi thành công.
# Loại trường hợp chưa gửi mẫu nào (timestamp bằng 0).
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 120
```

```promql
# Phát hiện lỗi không thể gửi thành công trong 5 phút gần đây.
sum(rate(prometheus_remote_storage_samples_failed_total[5m]))
```

Độ trễ từ `time()` đến highest sent timestamp có thể lớn do **không có mẫu mới** hoặc ingest nhàn rỗi, không chỉ do mạng. Luôn đánh giá cùng sample rate, hoạt động scrape, queue pending và log của sender. Metric pending phản ánh samples trong queue shards, **không nhất thiết bằng toàn bộ dữ liệu đang chờ trong WAL**.

### Chẩn đoán theo triệu chứng

| Triệu chứng | Cách kiểm tra | Hướng xử lý |
|---|---|---|
| `up=0` ở sender | Target/config, DNS, network policy, auth, TLS, scrape timeout, exporter logs | Khôi phục đường scrape trước khi phân tích remote write |
| `up=1` nhưng remote không có series | Kiểm tra `remote_write.url`, HTTP status, auth, `write_relabel_configs`, external labels, thời gian/query selector | Sửa URL/quyền hoặc lọc nhầm; kiểm tra receiver có chấp nhận samples không |
| Pending tăng kéo dài | Queue, highest sent timestamp, response 429/5xx, backend ingest limits, mạng | Xử lý nút nghẽn; chỉ chỉnh `queue_config` dựa trên số liệu |
| Sender báo 401/403 | Credentials, permission, tenancy headers, TLS/proxy | Sửa quyền và cấu hình xác thực; không tắt bảo mật để “giải quyết nhanh” |
| Sender báo 400 | Label/sample không hợp lệ, protocol hoặc receiver từ chối vì payload | Đọc log cụ thể; kiểm tra protocol/version, giới hạn của backend |
| Backend nghỉ lâu rồi phục hồi nhưng mất một đoạn dữ liệu | Thời gian sự cố, WAL window, dropped samples, log, dữ liệu lưu tại Server nếu có | Đánh giá mức mất dữ liệu; thiết kế lại HA/backpressure và khả năng phục hồi |
| Remote query trả số liệu gấp đôi | Hai sender scrape cùng target, nhãn replica, dedup của backend | Bổ sung/kiểm chứng HA dedup, hoặc chọn một nguồn khi truy vấn |

### Điểm cần chú ý về khoảng thời gian gián đoạn

Remote write không phải một **message broker giữ dữ liệu vô hạn**. WAL chỉ giữ backlog một khoảng hữu hạn; tài liệu vận hành Prometheus mô tả tình huống remote endpoint lỗi quá lâu (thường khoảng hai giờ trong các thiết lập được nêu) thì samples chưa gửi có thể mất khi WAL được compact/cắt bỏ. Server mode vẫn giữ lịch sử ở TSDB theo retention riêng; **không vì vậy mà remote_write tự phát lại được mọi mẫu cũ**. Agent mode càng phụ thuộc vào việc backend sẵn sàng vì không có local TSDB truy vấn.

Với yêu cầu về toàn vẹn dữ liệu, cần thiết kế theo mức độ rủi ro: giới hạn tải, HA ở sender/receiver, mạng dự phòng, bộ đệm có dung lượng được xác minh, kiểm tra gap trên biểu đồ và quy trình khôi phục; không coi remote write là nguồn dữ liệu kế toán không được phép mất sự kiện.

## 12. Tình huống thiết kế và quyết định lựa chọn

| Bối cảnh | Mô hình khuyến nghị để đánh giá | Lý do |
|---|---|---|
| Phòng lab/một dịch vụ với vài target | **Server mode độc lập** | Dễ truy vấn PromQL trực tiếp, chạy rules và học TSDB. |
| Một cluster nhỏ cần dashboard và alerting ngay tại chỗ | **Server mode** (có thể thêm remote_write) | Tự chủ truy vấn, hữu ích khi đường truyền đến trung tâm bị lỗi. |
| Nhiều cluster, muốn thu gần ứng dụng và truy vấn tập trung | **Agent ở mỗi cluster + backend remote** | Giảm nhu cầu TSDB/query tại edge, tập trung quản trị retention và Grafana. |
| Nhiều cluster cần giữ dashboard và alert cục bộ kể cả mất WAN | **Server tại mỗi cluster + remote_write** | Query/rules local vẫn hoạt động và trung tâm nhận dữ liệu khi kết nối phù hợp. |
| Cần lưu metrics nhiều tháng/năm, liên vùng, nhiều nhóm | **Remote backend hỗ trợ lưu dài hạn + query/HA thích hợp** | Khắc phục giới hạn dung lượng/độ bền một nút TSDB, nhưng cần đánh giá chi phí và query. |
| Tuyến mạng tới backend thường xuyên mất quá thời gian WAL buffer | **Chưa nên dùng Agent như nguồn duy nhất nếu cần không mất dữ liệu** | Cần đánh giá thời gian chịu outage và lựa chọn thêm local retention/khả năng vận hành. |

Không có quy tắc “Agent luôn nhẹ hơn nên luôn tốt hơn”. Agent giảm chi phí query/blocks ở edge, nhưng kéo theo trách nhiệm **giám sát remote_write** và **đặt nơi đánh giá rules**. Server cho phép xử lý tại chỗ, nhưng cần vận hành TSDB và sizing của từng nơi.

### Ước tính quy mô ingest để chọn cấu hình

Một phép ước tính ban đầu:

\[
\text{samples/s} \approx
\frac{\text{số target} \times \text{số series trung bình mỗi target}}
{\text{scrape interval (giây)}}
\]

Ví dụ **200 target**, mỗi target trung bình **500 series**, scrape mỗi **20 giây**:

\[
\frac{200 \times 500}{20}=5{,}000\ \text{samples/s}
\]

Một ngày có khoảng **432 triệu samples** trước khi tính recording rules, thay đổi cardinality hoặc nhịp scrape khác. Đây mới là lượng samples dự kiến đi vào hệ thống, **không phải phép dự báo chính xác dung lượng đĩa hay băng thông**: kích thước phụ thuộc định dạng, label churn, nén, histogram, index, WAL, số bản sao và protocol remote write. Trước production, đo metrics thực tế và tải peak.

## 13. Bài thực hành: kiểm chứng khác biệt Server và Agent

### Chuẩn bị

Có binary `prometheus` và `promtool` tương thích, một target `/metrics` truy cập được, và nếu thử phần gửi từ xa thì cần một backend hỗ trợ Remote Write cùng credential hợp lệ. Ví dụ dưới đây dùng hostname giả định; đổi theo môi trường. Các lệnh chạy **từng chế độ riêng biệt**, tránh để hai collector đồng thời gửi series trùng nhãn tới cùng backend.

**Phần A — Server mode:**

1. Lưu cấu hình `server.yml` theo mục 8 sau khi thay URL, token path và target.
2. Kiểm tra bằng `promtool check config server.yml`, sau đó khởi chạy theo mục 5.
3. Mở `http://localhost:9090/targets` để xác nhận target `node` ở trạng thái **UP**.
4. Chạy `up{job="node"}` và một metric node exporter như `node_cpu_seconds_total` trên Prometheus Expression Browser. Nếu metric có tồn tại và scrape thành công, dữ liệu hiện ra từ TSDB của Server.
5. Truy cập trang trạng thái rules hoặc tạo rules phù hợp sau này; Server mode hỗ trợ evaluation và xuất kết quả recording rules vào TSDB.

**Phần B — Agent mode:**

1. Dừng Server thử nghiệm để tránh lẫn nguồn; tạo `agent.yml` từ mục 9.
2. Chạy `promtool check config agent.yml` rồi khởi động bằng `--agent --storage.agent.path=./agent-wal`.
3. Mở `http://localhost:9095/targets` và kiểm tra target vẫn **UP**.
4. Thử tìm giao diện truy vấn PromQL cục bộ: Agent **không hỗ trợ**. Dùng query API của backend trung tâm để xem `up{job="node"}` sau khi samples được gửi tới đó.
5. Kiểm tra `/metrics` của Agent, log `remote_write`, queue pending và sent timestamp, xác nhận dữ liệu đã đến backend bằng query hợp lệ.

**Phần C — Khi remote backend gián đoạn (chỉ trong lab):**

1. Mô phỏng endpoint remote_write không truy cập được trong thời gian ngắn có kiểm soát; **không gây gián đoạn backend production**.
2. Quan sát remote write retry, queue và thời điểm mẫu gửi thành công cuối cùng. Với Server mode, truy vấn local vẫn có thể trả dữ liệu; với Agent, không thể dùng PromQL local để xem lịch sử vừa scrape.
3. Khôi phục endpoint và xác nhận lượng backlog giảm, highest sent timestamp tiến tới hiện tại, truy vấn backend thấy sample mới.
4. Giải thích vì sao **không nên** suy ra “không có sample nào mất” chỉ từ việc queue về 0: còn cần xác minh gap theo thời gian, lỗi không retry được, bộ lọc và retention WAL.

### Ba câu hỏi tự kiểm tra

1. *Có thể dùng Agent để đánh giá `up == 0` và gửi alert ngay tại cluster không?* — **Không** theo nghĩa chạy alerting rules trong chính Agent; cần Server mode hoặc hệ thống rules trung tâm.
2. *Server đã bật `remote_write`, remote backend hỏng thì Prometheus có lập tức ngừng scrape không?* — **Không nhất thiết**; scrape và TSDB local là đường hoạt động riêng, nhưng queue và tài nguyên có thể chịu áp lực nếu lỗi kéo dài.
3. *Hai Agent HA cùng scrape một target sẽ cho một series logic tại backend chứ?* — **Không tự động**; cần thiết kế replica labels và backend/query có khả năng dedup nếu muốn kết quả không bị nhân đôi.

## 14. Tài liệu tham khảo chính thức

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): khả năng và giới hạn của Agent, `--agent`, Agent WAL và truy vấn.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB cục bộ, WAL, retention, remote read/write và giới hạn lưu trữ một nút.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cấu hình `remote_write`, `remote_read`, external labels và các loại relabel.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): queue, shard, batch, backoff, độ trễ và rủi ro backlog.
- [Prometheus — Command line](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): phân biệt các flags `--storage.tsdb.path`, `--storage.agent.path` và `--agent`.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/), [Remote Write 2.0 specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/): đối chiếu tương thích giao thức gửi và nhận.

**Ghi nhớ:** **Server mode = scrape + TSDB cục bộ + PromQL/rules, có thể remote_write. Agent mode = scrape + WAL tạm + remote_write, không truy vấn/rules cục bộ. Remote storage = nơi nhận và giữ dữ liệu bên ngoài, chức năng query/HA phụ thuộc backend.** Chọn kiến trúc dựa trên nhu cầu tự chủ tại chỗ, độ bền dữ liệu, mạng, số lượng series, retention và nơi đánh giá cảnh báo.
