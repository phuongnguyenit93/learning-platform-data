# Agent mode là gì và trường hợp chỉ cần thu thập rồi chuyển dữ liệu

## 1. Bài toán: khi Prometheus chỉ cần scrape rồi chuyển metrics

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta vận hành Prometheus từ mô hình time series, scrape, service discovery và relabeling đến PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Tuy nhiên, không phải mọi cụm máy đều cần một **Prometheus server đầy đủ** với TSDB lưu blocks, PromQL engine, rules và dashboards ngay tại cụm.

Hình dung doanh nghiệp có hàng chục cụm Kubernetes, các chi nhánh hoặc các thiết bị edge:

- Mỗi cụm cần **tự phát hiện exporters và scrape metrics** trong mạng nội bộ.
- Nhóm observability muốn **query PromQL tập trung** trên một backend chung.
- Recording rules, alerting rules và Grafana đều được đặt tại **hệ thống trung tâm**.
- Các cụm không muốn duy trì một TSDB có khả năng query, retention dài và block compaction cục bộ.
- Khi mạng đến backend lỗi tạm thời, cần **bộ đệm ghi tạm** để gửi tiếp khi mạng phục hồi, nhưng vẫn hiểu rõ giới hạn mất dữ liệu.

Đó là một trường hợp điển hình cho **Prometheus Agent mode**: chạy chính binary Prometheus ở chế độ ưu tiên **discovery → scrape → tạm lưu WAL → remote_write**, không cung cấp đầy đủ các chức năng của server mode. Agent mode là một **operational mode**, không phải một exporter, không phải một instance Alertmanager và không phải một backend storage trung tâm.

### Mục tiêu sau bài

Sau bài này, bạn có thể:

1. Giải thích Agent mode, chỉ ra **chức năng còn giữ** và **chức năng bị tắt** so với Prometheus server mode.
2. Phân biệt **Agent WAL tạm thời** với TSDB head/chunks/blocks cho query dài hạn.
3. Khởi động Agent bằng cờ **`--agent`** và cấu hình storage path **`--storage.agent.path`** trên phiên bản có hỗ trợ.
4. Cấu hình scrape, service discovery, metric relabeling, external labels và remote write đúng vị trí.
5. Thiết kế nhãn để không trùng series hoặc đếm đôi trong kiến trúc nhiều agent/HA.
6. Biết rõ **không chạy PromQL, recording/alerting rules tại Agent**; chuyển trách nhiệm đó sang backend trung tâm.
7. Giám sát backlog, retry, failed sends, độ mới dữ liệu và thời gian đệm WAL khi receiver lỗi.
8. Thực hành một lab Docker Compose gồm Python exporter, Prometheus Agent và Prometheus server nhận remote write.
9. Chọn lúc nào nên dùng Agent, lúc nào cần full server, và khi nào nên xem các collector/remote-storage integrations khác.
10. Viết runbook xác minh đúng chuỗi **scrape thành công → remote write thành công → dữ liệu query được ở backend**.

## 2. Agent mode là một mode của cùng Prometheus binary

Prometheus Agent được bật bằng **startup flag**:

```text
prometheus --agent
```

Trên những Prometheus versions hiện đại có hỗ trợ `--agent`, không cần cài một gói exporter riêng để có chức năng này. Agent dùng bộ máy scrape và service discovery của Prometheus, giữ các lựa chọn cấu hình scrape/relabeling/remote_write phù hợp nhưng **không xây dựng TSDB query đầy đủ**.

**Đừng dùng hướng dẫn cũ `--enable-feature=agent` mà không kiểm tra version.** Flag này từng được dùng khi Agent còn experimental ở Prometheus 2.x; hướng dẫn CLI hiện hành dùng **`--agent`**. Khi triển khai, chạy `prometheus --help` hoặc tham khảo trang CLI dành riêng cho phiên bản image đang chạy để xác minh flags. Không chạy cả hai tùy tiện.

### Một câu tóm tắt

**Agent mode = Prometheus scrape/discovery + WAL tối ưu cho chuyển mẫu + remote write, nhưng không có PromQL/rules/TSDB blocks cục bộ để phục vụ truy vấn.**

Đây là một cách tách trách nhiệm: đội hạ tầng chạy thu thập sát ứng dụng, còn đội giám sát vận hành hệ thống lưu trữ, truy vấn, rule engine và cảnh báo tập trung.

## 3. Sơ đồ kiến trúc: pull bên trong, push ra ngoài

```mermaid
flowchart LR
    A["Application / Exporter /metrics"] -->|"HTTP scrape (pull)"| B["Prometheus Agent"]
    SD["Service discovery + relabel"] --> B
    B --> C["Agent WAL tạm thời"]
    C --> D["remote_write queues / shards"]
    D -->|"Remote Write protobuf over HTTP(S)"| E["Central receiver + durable TSDB"]
    E --> F["PromQL / recording + alerting rules"]
    F --> G["Grafana / Alertmanager"]
    H["Agent /metrics + targets/status"] --> I["Pipeline monitoring"]
    B -.-> H
```

Một số đặc điểm quan trọng:

- **Pull không biến mất.** Agent vẫn gọi `/metrics` của exporters theo lịch scrape, chọn targets qua service discovery và tạo samples theo Prometheus data model.
- **Remote write là push giữa các thành phần telemetry**, không phải ứng dụng phải tự push metrics cho Agent.
- **Agent WAL có tác dụng đệm và phục hồi** khi backend chậm/down, không thay thế một TSDB lưu lịch sử dài.
- **Query/recording/alerting** chuyển về receiver hoặc query/rule layer tương thích ở trung tâm.
- **Agent vẫn có HTTP endpoint vận hành** như readiness, self metrics, targets/config; nhưng không có query API đầy đủ để đọc scraped series.

### Hai câu hỏi phân định trách nhiệm

**Ai chịu trách nhiệm tiếp nhận và giữ dữ liệu lâu dài?** Remote-write receiver/backend trung tâm, theo hợp đồng retention/replication của chính backend đó.

**Ai chịu trách nhiệm phát hiện sự cố và gửi thông báo?** Một Prometheus server/ruler/query backend có rule engine, cộng với Alertmanager/notification stack. **Agent không chạy alerting rules**, nên bản thân nó không thể chủ động paging khi remote write gián đoạn nếu không có một đường giám sát bên ngoài.

## 4. Những khả năng Agent vẫn giữ

| Nhóm | Còn trong Agent mode? | Ý nghĩa vận hành |
| --- | --- | --- |
| Scrape HTTP `/metrics` | **Có** | Vẫn pull Counter/Gauge/Histogram theo interval |
| Service discovery | **Có** | Static, file SD, Kubernetes SD... theo phiên bản |
| Target relabeling | **Có** | Chọn/drop/sửa target labels trước scrape |
| Metric relabeling | **Có** | Chọn/drop samples trước Agent WAL ingestion |
| External labels | **Có** | Định danh cluster/replica trên đường remote write |
| `remote_write` | **Có**, là mục tiêu chính | Gửi metrics sang backend hỗ trợ protocol |
| Write relabeling | **Có** | Lọc/sửa data riêng trên từng remote-write destination |
| Scrape health/target status | **Có**, qua diagnostics | Điều tra exporter UP/DOWN và discovery |
| Self-monitoring `/metrics` | **Có** | Theo dõi trạng thái Agent, queue và WAL |
| Reload cấu hình scrape | Theo khả năng/version | Có thể reload bằng cơ chế Prometheus phù hợp |
| TLS/auth/proxy ở scrape và remote write | **Có** | Bảo vệ kết nối và xác thực đến receiver |

**Không phải mọi lựa chọn `prometheus.yml` của full server đều có ý nghĩa trong Agent mode.** Ví dụ cấu hình rule files/alertmanagers có thể không khả dụng hoặc không hoạt động như một server rule engine. Hãy giữ cấu hình Agent tập trung ở `global`, `scrape_configs` và `remote_write`, sau đó validate bằng `promtool` và khởi động thử đúng phiên bản.

## 5. Những khả năng Agent cố ý bỏ đi

| Chức năng ở full Prometheus server | Agent mode |
| --- | --- |
| PromQL instant/range query trên samples đã scrape | **Không** |
| TSDB local với index/chunks/blocks phục vụ query | **Không** |
| Recording rules tạo series dẫn xuất tại chỗ | **Không** |
| Alerting rules, `for`, `keep_firing_for` tại chỗ | **Không** |
| Gửi alert incidents đến Alertmanager từ local rule engine | **Không** |
| Grafana query trực tiếp scraped series từ Agent | **Không** |
| Local retention nhiều tuần cho historical query | **Không** |
| Sử dụng Agent làm query frontend cho `remote_read` | **Không phải chức năng của Agent mode** |
| Targets/config/status UI và diagnostics | **Có thể truy cập** |

### Không hiểu sai “không có local storage”

Tài liệu Agent nói không có **local TSDB phục vụ query**, chứ **không** có nghĩa Agent không bao giờ ghi đĩa. Nó sử dụng **WAL riêng** để ghi tạm thời và đẩy dữ liệu lên remote. Nếu khởi chạy Agent mà không cấp storage path/writable volume, bạn vẫn có nguy cơ lỗi quyền ghi, đầy đĩa và mất dữ liệu trong outage.

### HTTP endpoint vận hành không phải PromQL endpoint

Agent có thể phục vụ `/metrics`, `/-/ready`, `/api/v1/targets` và các thông tin trạng thái/targets tùy version. Tuy nhiên, gọi:

```text
GET /api/v1/query?query=up
```

vào Agent **không phải cách đọc metrics đã scrape**. Hãy gửi PromQL tới backend receiver/query server. Mã HTTP trả về ở Agent cho endpoint query bị vô hiệu có thể khác giữa phiên bản, nên không khẳng định một mã lỗi cố định.

## 6. So sánh ba lựa chọn kiến trúc thường gặp

| Tiêu chí | Prometheus server mode | Prometheus Agent mode | Exporter đơn lẻ |
| --- | --- | --- | --- |
| Vai trò | Scrape, local TSDB, query, rules | Scrape, forward remote | Phơi bày metrics ứng dụng/hệ thống |
| Tự đi khám phá targets | Có | Có | Không |
| Tự scrape exporters | Có | Có | Không |
| Local PromQL | Có | Không | Không |
| Recording/alerting rules | Có | Không | Không |
| Lưu trữ local dài hạn | Tùy retention | Không có TSDB query blocks | Không |
| WAL đệm dữ liệu | TSDB WAL | **Agent WAL chuyên biệt** | Không theo mô hình Prometheus |
| Remote write | Tùy chọn | Mục tiêu chính | Không tự có |
| Phải có backend khác để query | Không nhất thiết | **Có** | Có scraper/TSDB |
| Phù hợp | Local operations, SLO/rules tại cụm | Forwarding-only tại edge/cluster | Instrumentation đầu nguồn |

### Nhầm lẫn thường gặp

Một **Exporter** tạo/expose số liệu; **Agent** scrape nhiều exporters, quản lý discovery và chuyển mẫu; **Prometheus server/backend** lưu trữ, query PromQL, chạy rules. Đặt Agent cạnh exporter **không biến exporter thành nơi lưu dữ liệu** và cũng không biến Agent thành server Grafana local.

## 7. Khi nào Agent mode là lựa chọn hợp lý?

Những tình huống điển hình:

1. **Nhiều cụm Kubernetes:** mỗi cluster tự scrape targets trong mạng riêng, gửi đến hệ thống Prometheus-compatible trung tâm; Grafana truy vấn trung tâm.
2. **Edge/chi nhánh:** cần một collector nhỏ, tránh TSDB truy vấn dài hạn trên thiết bị hạn chế tài nguyên.
3. **Tách team responsibility:** application/platform team phụ trách target discovery và scrape; observability team phụ trách retention, PromQL/rules, alert routing.
4. **Một backend tập trung có HA/retention thích hợp:** các Agent chỉ gửi metrics và không cần duy trì local query endpoint.
5. **Hạ tầng có policy giới hạn mở inbound:** Agent scrape nội bộ rồi mở kết nối outbound có kiểm soát tới backend, thay vì backend phải truy cập mọi target nội bộ.
6. **Nhiều dữ liệu thô cần gom về trung tâm:** giảm số Prometheus server phải tự duy trì blocks, compaction và local rule evaluation.

### Không phải cứ nhiều clusters là bắt buộc dùng Agent

Một cụm vẫn có thể cần **local alerts** cho mạng vùng khi link WAN mất, local SLO debugging, recording rules để giảm volume trước remote write, hoặc query với latency thấp. Khi đó server mode có remote_write (hoặc kiến trúc lai) có thể thích hợp hơn. Chọn theo yêu cầu **khi backend không reachable**, không chỉ theo số cụm.

## 8. Khi nào **không** nên dùng Agent mode?

### Cần alert ngay trong cụm ngay cả lúc WAN mất

Một khu vực mạng xa trung tâm có thể gặp lỗi disk, HTTP 5xx hoặc mất kết nối lâu. Agent vẫn scrape và đệm dữ liệu nếu WAL chưa quá hạn, nhưng **không tự chạy alerting rules**. Nếu backend trung tâm không nhận được dữ liệu, nó cũng có thể không biết chi tiết lỗi xảy ra trong lúc link đứt.

Giải pháp có thể là giữ **full Prometheus server** hoặc một hệ thống cảnh báo cục bộ độc lập cho các nguy cơ quan trọng. Không dùng lý do “Agent có `up`” để suy rằng Agent tự gửi `TargetDown` về on-call: `up` là một metric, chỉ trở thành alert khi **rule engine khác đánh giá**.

### Cần Grafana tại chỗ khi backend không truy cập được

Grafana không thể đọc các samples đã scrape từ Agent thông qua PromQL Query API của Agent. Nếu dashboard địa phương cần hoạt động offline, phải có **queryable TSDB khác** tại chỗ hoặc kiến trúc cache/query riêng được xác minh.

### Cần recording rules trước khi chuyển dữ liệu

Ví dụ bạn muốn:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

được tính **ngay tại edge** rồi remote-write kết quả tổng hợp nhằm giảm băng thông. Agent **không chạy recording rules**, nên không tự tạo series tổng hợp này. Chuyển recording rule lên backend chỉ giúp query/reporting ở backend, **không giảm raw samples đã phải chuyển đến backend**. Nếu giảm bandwidth bằng preaggregation là yêu cầu bắt buộc, cân nhắc full server có recording rules hoặc pipeline chuyên dụng có semantics tương đương.

### Cần giữ dữ liệu offline trong nhiều ngày

Agent WAL là bộ đệm hữu hạn, không được thiết kế làm kho lưu lịch sử hàng tuần. Nếu một chi nhánh mất WAN 48 giờ hoặc nhiều ngày, bạn không thể chỉ bật Agent rồi giả định mọi sample sẽ còn để gửi khi mạng trở lại. Cần thiết kế retention/buffer/recovery riêng có thử nghiệm outage thực.

### Backend có chi phí cao hoặc không chấp nhận Remote Write protocol

Agent phụ thuộc vào receiver tương thích remote write. Nếu backend chỉ cho phép ingest OTLP, HTTP JSON hoặc có tenant/header/protobuf version đặc thù, cần gateway/collector chuyển đổi phù hợp hoặc sản phẩm khác. **Prometheus Remote Write** không phải bất kỳ HTTP POST nào.

### Quyết định không nên dựa trên RAM đơn thuần

Agent có thể tiết kiệm tài nguyên khi không cần index, query head, blocks và rule engine; nhưng chi phí scrape, service discovery, decode samples, WAL, queues, network, labels cache **vẫn tồn tại**. Nếu nguồn có nhiều high-cardinality metrics, Agent không tự biến chúng thành ít series. Phải đo số active series, sample throughput, queue memory và disk.

## 9. Agent WAL khác gì TSDB WAL của server mode?

### Đường dữ liệu ở server mode

```text
scrape
  ↓
TSDB head + WAL
  ↓
index/chunks/blocks, retention
  ├─→ local PromQL / recording rules / alerting rules
  └─→ remote-write WAL reader / shards / remote receiver
```

### Đường dữ liệu ở Agent mode

```text
scrape + discovery/relabeling
  ↓
Agent-optimized WAL (temporary durable queue)
  ↓
remote-write shards / HTTPS / receiver
  ↓
remote TSDB and query/rule/alerting stack
```

Agent giữ đủ trạng thái để xử lý series và gửi các mẫu về nơi lưu trữ ngoài, nhưng không có **đầy đủ TSDB blocks/index** dành cho PromQL local. Khi mẫu được gửi thành công, Agent có thể **giải phóng WAL segments đã đủ điều kiện** theo chính sách truncation/retention thay vì giữ chúng như lịch sử truy vấn.

### Từ “không lưu cục bộ” phải hiểu đúng

| Mệnh đề | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| Agent không có local historical queryable TSDB | Đúng | Không cung cấp PromQL query over scraped samples |
| Agent không dùng đĩa | **Sai** | Cần WAL/path writable và dung lượng đệm |
| Sample được gửi đi là xóa từng byte ngay lập tức | **Không nên khẳng định tuyệt đối** | WAL được truncate/checkpoint theo cơ chế/version, không phải cơ chế xóa từng sample riêng |
| Agent WAL là backup không giới hạn | **Sai** | Có retention và truncation, có nguy cơ mất unsent samples |
| Agent dùng `--storage.tsdb.path` | **Sai cho Agent** | Dùng cờ `--storage.agent.path` |
| Agent có thể restart và replay WAL chưa gửi | Có, trong giới hạn durability/version | Cần volume bền và shutdown/restart đúng |
| Agent có thể query lịch sử đã forward từ WAL | **Không** | Query phải ở receiver/backend |

### Nếu không cấp persistent volume

Một container Agent dùng filesystem ephemeral có thể mất WAL khi Pod/container bị tạo mới hoặc bị xóa. Ngay cả khi remote write thường thành công, **vẫn có khoảng chưa gửi**. Trong môi trường cần delivery reliability, cấp volume phù hợp cho `--storage.agent.path`, giám sát disk free, PVC pressure và quyết định rõ storage lifecycle.

## 10. Các flags Agent quan trọng và khác biệt phiên bản

Trong các bản Prometheus hiện đại, những flags liên quan Agent gồm:

```text
--agent
--config.file=/etc/prometheus/prometheus.yml
--storage.agent.path=/prometheus
--storage.agent.wal-compression
--storage.agent.retention.min-time=5m
--storage.agent.retention.max-time=4h
--web.listen-address=0.0.0.0:9095
```

**Đây là bảng tham khảo về flags, không phải lệnh chạy nguyên khối để copy:** các tham số retention được dùng theo phiên bản hỗ trợ; đường dẫn/port là lựa chọn cho lab.

| Flag | Chức năng | Cảnh báo |
| --- | --- | --- |
| `--agent` | Chạy Prometheus ở Agent mode | Đối chiếu flag trên đúng version |
| `--config.file` | File YAML scrape/remote_write | Vẫn cần config hợp lệ |
| `--storage.agent.path` | Đường dẫn Agent WAL | Cần writable disk/volume |
| `--storage.agent.wal-compression` | Nén WAL theo hỗ trợ phiên bản | CPU/disk tradeoff |
| `--storage.agent.retention.min-time` | Thời gian nhỏ nhất trước khi WAL data đủ tuổi xem xét truncate | Không phải query retention |
| `--storage.agent.retention.max-time` | Tuổi tối đa mẫu trước khi WAL có thể bị xóa bắt buộc | Không phải cam kết giao hàng thành công |
| `--web.listen-address` | HTTP endpoint quản trị/metrics/targets | Mở đúng cổng/network policy |
| `--storage.remote.flush-deadline` | Giới hạn chờ flush khi shutdown/reload | Không bảo đảm drain mọi backlog |

### Một điểm dễ sai: “Agent luôn đệm tối đa đúng hai giờ”

Tài liệu Agent mode ra đời khi default/triển khai cũ có nhắc **bộ đệm khoảng 2 giờ**, nhưng tài liệu cờ CLI hiện hành còn mô tả **`--storage.agent.retention.min-time`** và **`--storage.agent.retention.max-time`** (ở một số phiên bản gần đây có default max **4h**). Đừng dựa vào con số ghi trong một blog cũ để viết SLA:

1. Chạy `prometheus --version` và xem `prometheus --help` của image cụ thể.
2. Xác nhận defaults của `--storage.agent.retention.*` thực sự được hỗ trợ.
3. Quan sát WAL truncation và khả năng hồi phục của phiên bản/traffic thực.
4. Xác định mất dữ liệu sẽ xảy ra khi receiver outage vượt buffer **trước** khi chọn Agent cho mạng thường đứt dài.

Tham số max-age mô tả **tuổi dữ liệu có thể bị xóa**, không phải cam kết lưu bằng đúng từng ấy giờ bất kể disk full, corruption, container restart hay backlog rate. Không tự tăng retention max-time lên nhiều ngày mà không tính dung lượng đĩa và khả năng tương thích.

### Đừng mang flags server mode sang Agent

Các flags như:

```text
--storage.tsdb.path
--storage.tsdb.retention.time
--query.max-concurrency
--query.timeout
```

dành cho **server/query mode** hoặc không có ý nghĩa trong Agent mode. Trong lab, chúng ta chỉ dùng `--storage.agent.path` để tránh nhầm cài retention TSDB blocks của server cho Agent WAL.

## 11. Tính toán sơ bộ nhu cầu dung lượng WAL đệm

Giả sử:

- Ingest rate trung bình: **100.000 samples/giây**.
- Mất WAN liên tục: **30 phút**.
- Mỗi sample ghi vào WAL có chi phí trung bình giả định **30 bytes** trong một kịch bản đơn giản (chỉ là giả định để tính toán, không phải giá trị thực được Prometheus bảo đảm).

Số samples phát sinh:

\[
100{,}000 \times 1{,}800 = 180{,}000{,}000\ \text{samples}
\]

Dung lượng dữ liệu tương ứng trong giả định:

\[
180{,}000{,}000 \times 30\ \text{bytes} \approx 5.4\ \text{GB}
\]

**Chưa tính** segment/checkpoint overhead, label metadata, WAL compression, filesystem, memory queue và yếu tố thời gian truncation. Trên môi trường thực phải đo **bytes/sample** theo workload và version.

### Khi receiver phục hồi, cần bao lâu để drain?

Giả sử một Agent thu thập tiếp **100k samples/s**, còn receiver giờ chấp nhận **160k samples/s** từ Agent đó. Tốc độ xả backlog hữu ích là:

\[
160{,}000 - 100{,}000 = 60{,}000\ \text{samples/s}
\]

Với 180 triệu samples tồn đọng, thời gian lý tưởng:

\[
180{,}000{,}000 / 60{,}000 = 3{,}000\ \text{s} = 50\ \text{phút}
\]

Tổng khoảng trễ có thể **lớn hơn thời gian mất mạng**; phải xét cả thời gian drain. Đây là mô hình năng lực đơn giản, không tính retries/tenant quotas, dynamic sharding hay series churn.

### Một số điều làm kết quả khác đáng kể

- Bùng nổ nhãn mới hoặc service discovery churn tăng WAL series records.
- Native histogram samples có footprint khác float samples.
- Receiver rate-limit, network RTT, compression và batch-size.
- WAL segments/checkpoint và thời điểm data đủ tuổi truncate.
- Volume IO, memory throttle/CPU quota của container.
- Thứ tự gửi, per-series sample timestamp và receiver duplicate/out-of-order policies.

Do đó một bộ đệm 4 giờ không có nghĩa một backlog 30 phút sẽ luôn được drain đầy đủ nếu throughput receiver **không vượt** tốc độ dữ liệu mới.

## 12. Remote write trong Agent: đích, batches, shards và retry

Một ví dụ `prometheus.yml` tập trung vào remote write:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: edge-eu-01
    replica: agent-a

scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]

remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/write
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      max_shards: 4
      max_samples_per_send: 2000
      batch_send_deadline: 5s
```

Địa chỉ `example.invalid` là **placeholder**, không hoạt động. Lab bên dưới dùng receiver thực trên Compose network.

### Trình tự

```text
scrape samples
   ↓
Agent WAL durable append
   ↓
Remote write đọc WAL / series cache
   ↓
Queue shards gom batches
   ↓
HTTP POST Remote Write protobuf/Snappy
   ↓
Receiver xác nhận / từ chối
   ↓
Agent cập nhật pending/success/retry/failure metrics
```

### Không đồng nhất retry và data loss

Receiver trả timeout hoặc HTTP 5xx có thể khiến Agent retry, với backlog tăng nhưng **samples chưa chắc đã mất**. Ngược lại, lỗi payload không hợp lệ, token sai, quota hoặc duplicate/out-of-order có thể không khôi phục bằng retry tùy mã HTTP và cấu hình; và WAL backlog quá tuổi có thể khiến **mất khả năng gửi** dù scrape lúc trước thành công.

### Nhiều remote destinations

```yaml
remote_write:
  - name: central-a
    url: https://a.example.invalid/api/v1/write
  - name: central-b
    url: https://b.example.invalid/api/v1/write
```

Mỗi đích có queue/connection riêng và có thể có write relabel riêng. Hai destinations không phải một giao dịch atomic: một nơi có thể nhận thành công trong khi nơi kia bị lỗi. Nếu fan-out dùng để cải thiện resilience, phải đo **delivery và retention của từng đích** và tính double-ingestion/cost.

## 13. Scrape/discovery/relabeling vẫn mang semantics Prometheus

Agent giữ logic discovery và scrape của Prometheus:

```text
Static/Kubernetes/File SD
      ↓
target_relabel_configs: chọn targets và labels
      ↓
GET /metrics và sample parser
      ↓
metric_relabel_configs: lọc/sửa samples trước WAL
      ↓
Agent WAL
      ↓
external_labels + write_relabel_configs
      ↓
remote-write queues
```

### Target relabel và metric relabel khác nhau

`relabel_configs` trong một `scrape_config` xử lý **target labels**, có thể đổi `__address__`, `job`, `instance` và chọn target có được scrape hay không. `metric_relabel_configs` xử lý **metric samples** sau scrape và trước ingestion; một metric bị drop tại đây **không có trong Agent WAL**.

`write_relabel_configs` áp dụng **sau khi thêm external labels** trên đường gửi tới **một remote-write destination**. Metric bị drop ở đây có thể đã tồn tại trong Agent WAL, nhưng **không được gửi đến destination đó**. Đây là khác biệt khi điều tra “Agent scrape UP nhưng metric không có ở backend”.

### Tránh đổi bộ nhãn thành danh tính khác

Nếu hai independent targets bị relabel thành cùng:

```text
http_requests_total{job="checkout",instance="shared"}
```

backend có thể thấy các samples xen kẽ, duplicate/out-of-order hoặc throughput sai. Agent không tự sửa sample identity. Giữ đủ `cluster`/`namespace`/`instance`/`replica` theo topology để tránh va chạm và giúp backend dedup hợp lệ.

## 14. External labels, HA và nguy cơ đếm trùng

`external_labels` giúp thêm ngữ cảnh source khi time series được gửi tới remote system. Ví dụ:

```yaml
global:
  external_labels:
    cluster: prod-vn-01
    environment: production
    replica: agent-a
```

Nếu Agent scrape:

```text
http_requests_total{job="checkout",instance="10.0.0.12:8080",code="200"}
```

thì receiver có thể nhận một series có thêm `cluster="prod-vn-01"`, `environment="production"`, `replica="agent-a"`. Đây là **bộ labels gửi ra remote**, không biến thành các local query labels trên Agent vì Agent **không có PromQL query engine**.

### Hai agents cùng scrape một application

Hai Agents A/B chạy HA cùng scrape job:

```text
agent-a ── remote_write ──┐
                         ├──> central backend
agent-b ── remote_write ──┘
```

Nếu chúng cùng tạo metric business tương đương nhưng có `replica` khác, backend có thể lưu **hai series**. Khi query:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

và backend **không có dedup**, kết quả có thể bị **đếm đôi**. Nếu cố drop `replica` trước gửi để “ép trùng”, hai sources có thể ghi samples timestamp khác nhau vào cùng identity, gây data collision/OOO. Cần chọn một trong những chiến lược có kiểm chứng:

1. Backend hỗ trợ HA dedup theo `cluster/replica` và sử dụng đúng conventions.
2. Chỉ một Agent có trách nhiệm scrape mỗi target (sharding/partitioning) khi phù hợp.
3. Query riêng từng replica/so dữ liệu khi debug nhưng không cộng đôi thành sản lượng business.

**Agent mode không tự làm HA dedup**, cũng không tự thực hiện distributed leader election để chọn một nguồn ghi duy nhất.

### External label trùng tên với metric label

Nếu exporter đã phát `cluster="sandbox"` nhưng global external label là `cluster="production"`, không xem external label là thao tác “ghi đè chắc chắn”. Cần thống nhất một nguồn sinh nhãn cluster, kiểm tra precedence và kiểm chứng bộ nhãn cuối tại receiver. Nếu môi trường staging bị dán nhãn production, quy tắc cảnh báo và SLO có thể nhầm phạm vi.

## 15. Giới hạn cardinality, dữ liệu nhạy cảm và remote write cost

Agent tiêu thụ ít tài nguyên hơn full server trong một số workloads, nhưng sample throughput và series churn vẫn có thể làm WAL/queue/backend quá tải.

### Ví dụ một thiết kế sai

```text
http_requests_total{
  user_id="123456",
  request_id="abc-9876",
  path="/orders/873920/item/555"
}
```

Thay đổi `request_id` cho mỗi request có thể tạo **series mới liên tục**, tăng:

- Records về series/labels trong Agent WAL.
- Memory cho remote-write series cache/queue.
- Network bytes và request count.
- Index/retention cost ở backend.
- Chi phí PromQL, dashboard và khả năng query trả quá nhiều series.

### Thay bằng dimensions ổn định

```text
http_requests_total{
  method="GET",
  route="/orders/{order_id}/item/{item_id}",
  status_class="2xx",
  service="checkout"
}
```

Giữ các dimensions cần phân tích nhưng có **số giá trị hữu hạn**. Nếu cần truy vết từng request, dùng **logs/traces/exemplars** với chính sách riêng, không tạo metric label thay đổi vô hạn.

### Tại sao chỉ write relabeling chưa đủ tối ưu?

`write_relabel_configs` lọc sau giai đoạn Agent đã scrape/ghi WAL theo pipeline của Prometheus. Nó có thể giảm traffic và lưu trữ tại backend, nhưng **không xóa chi phí scrape/parsing trước đó**. Nếu metric cực kỳ tốn kém và không cần gửi đến bất kỳ đích nào, cân nhắc giảm instrumentation, scrape sample limits, metric relabeling hoặc scrape job scope trước ingestion.

### Các giới hạn scrape hữu ích

Tùy phiên bản, Prometheus scrape config có những cài đặt như `sample_limit`, `label_limit`, `label_name_length_limit`, `label_value_length_limit`, `body_size_limit`. Các giới hạn này giúp tránh một target gửi lượng dữ liệu không kiểm soát, nhưng **có thể làm cả scrape fail** khi vượt giới hạn; phải giám sát target health và lý do reject. Không đặt giới hạn bừa bãi khiến các metrics quan trọng biến mất.

## 16. Bảo mật và tách mạng khi dùng Agent

Đặc điểm có lợi của Agent là scrape nội bộ và chỉ cần kết nối tới remote receiver. Tuy nhiên, remote write thường mang nhiều **nhãn nhạy cảm về hạ tầng**, và Agent có API diagnostics tại cổng nội bộ.

### Biện pháp tối thiểu

1. **Scrape targets:** xác thực/TLS phù hợp cho endpoints có dữ liệu nội bộ; bảo vệ service discovery credentials (ví dụ Kubernetes token).
2. **Receiver:** dùng HTTPS/mTLS/authorization khi qua mạng không tin cậy; áp dụng tenant isolation và ingest quotas.
3. **Agent web UI:** không publish công khai nếu không cần; `/metrics` và target/config endpoints có thể lộ thông tin vận hành.
4. **Credentials:** sử dụng secrets files/workload identity; không hard-code bearer tokens trong Git, URL hoặc log.
5. **Agent WAL:** cấp volume có quyền ghi thích hợp, không chia sẻ volume giữa nhiều Agent processes, bảo vệ dữ liệu trên đĩa theo policy.
6. **Network policy:** cho phép từ Agent tới exporter/receiver đúng endpoint; hạn chế inbound từ bên ngoài.
7. **Logs:** che headers/auth và nhãn nhạy cảm khi bật verbose/debug.
8. **Query backend:** mọi query, alert và Grafana authentication/authorization thực thi ở trung tâm, không dựa vào Agent để chặn truy vấn.

### Ví dụ cấu hình remote-write bearer token qua file

```yaml
remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /run/secrets/remote-write-token
    tls_config:
      ca_file: /etc/ssl/certs/ca-certificates.crt
```

Đây là fragment cho môi trường có **secret file và CA thật**, không thể chạy tự động trong lab nếu chưa mount đúng. Đừng đưa token vào `credentials` plain text trong ví dụ public. Trong Docker Compose lab bên dưới, receiver chạy HTTP **chỉ trên Compose network**, host ports bind loopback, không phải cấu hình phù hợp cho production Internet.

## 17. Lựa chọn nơi chạy Agent và nơi chạy rule engine

### Mô hình nhỏ: mỗi site một Agent

```text
Site A: Exporters -> Agent A ----\
                                  \
Site B: Exporters -> Agent B ------> Central metrics backend -> Grafana/Rules
                                  /
Site C: Exporters -> Agent C ----/
```

**Ưu điểm:** scrape theo mạng cục bộ, remote backend nhận được data từ nhiều sites, không cần full server/TSDB index ở mỗi site. **Nhược:** phụ thuộc đường network/remote write cho alerting; mất backend hoặc link lâu có thể dẫn đến trễ alerts/mất dữ liệu.

### Mô hình lai: Agent + local full server

Trong một số cụm quan trọng, có thể chạy **local server** cho alerts thiết yếu và **Agent** cho forwarding telemetry khác. Nhưng chạy cả hai scrape cùng targets làm tăng tải exporter và có nguy cơ duplicate delivery nếu cả hai remote-write cùng data. Chỉ dùng khi có phân vai, nhãn, recording/alerting scope và query ownership rõ.

### Mô hình full server + remote write

Nếu địa phương vẫn cần PromQL, dashboards và rules, **full Prometheus server có `remote_write`** có thể phù hợp hơn Agent. Cái giá là vận hành TSDB, blocks/retention, query engine và resources local. Không phải lựa chọn nào “tốt tuyệt đối”; phải căn theo tính sẵn sàng của alert khi WAN đứt.

### Agent không bắt buộc được cài trên từng ứng dụng

Agent có khả năng service discovery và scrape nhiều exporters. Một Agent có thể phục vụ nhiều targets trong cùng phạm vi mạng/quyền truy cập phù hợp. Chạy Agent per Pod có thể gây rất nhiều replicas/queues/WAL và tăng operational overhead; cần quyết định topology theo sample volume, tenant isolation, availability và CPU/memory budget.

## 18. Lab mục tiêu: Agent → receiver, không có truy vấn local

Lab gồm **ba containers**:

```text
   Python DEMO EXPORTER
     /metrics :8000
          |
          | scrape every 5s
          v
   PROMETHEUS AGENT
     --agent
     WAL at /prometheus
     HTTP diagnostics :9095
          |
          | remote_write protobuf batches
          v
   PROMETHEUS RECEIVER (server mode)
     --web.enable-remote-write-receiver
     local TSDB at /prometheus (own volume)
     /api/v1/query :9090
          |
          v
   curl / Prometheus UI / Grafana
```

### Những điều lab phải chứng minh

1. Agent tự **scrape** exporter và có **target status**.
2. Agent có `/metrics` để xem counters vận hành nhưng **không query trực tiếp** các samples exporter đã scrape bằng PromQL.
3. Receiver **không scrape exporter** và chỉ nhận `demo_agent_*` qua remote write.
4. Receiver có TSDB/query engine đầy đủ: query Counter/Gauge và chạy `rate` được.
5. Agent WAL được mount vào **volume riêng**; receiver dùng TSDB volume khác.
6. Khi receiver dừng ngắn, Agent vẫn scrape, queue backlog/retries có thể tăng; khi receiver phục hồi, dữ liệu có thể tiếp tục gửi.
7. Không kỳ vọng Agent có recording/alerting rules; nếu cần alerts, cấu hình tại receiver/central ruler.

### Giới hạn lab

Mọi tệp `compose.yaml`, `agent.yml`, `receiver.yml`, `exporter.py` trong phần thực hành là **các tệp người học tự tạo trong thư mục lab**; Worker chỉ ghi vào bài Markdown được giao. Lab không có auth/TLS và không cung cấp HA production, RBAC, backup, replication hay long-term storage SLA.

## 19. Chuẩn bị thư mục lab và công cụ

Yêu cầu:

- Docker Engine/Desktop có **Docker Compose V2**.
- Hai ports host còn trống: **9090** (receiver) và **9095** (Agent diagnostics).
- Một môi trường terminal Bash/zsh hoặc terminal tương đương; hướng dẫn shell `mkdir -p` và `curl` dưới đây dành cho POSIX.
- Dung lượng đĩa đủ cho **hai named volumes độc lập**.
- Không kết nối tới production remote-write receiver; chỉ dùng dữ liệu giả trong mạng Compose.

Tạo cấu trúc:

```bash
mkdir -p prometheus-agent-lab/config
mkdir -p prometheus-agent-lab/exporter
cd prometheus-agent-lab
```

```text
prometheus-agent-lab/
├── compose.yaml
├── config/
│   ├── agent.yml
│   └── receiver.yml
└── exporter/
    └── exporter.py
```

Trên PowerShell, tạo thư mục tương đương bằng `New-Item -ItemType Directory` hoặc File Explorer. Các lệnh Docker Compose ở các phần sau không đòi Python trên host, vì Python chỉ chạy trong container exporter.

### Chọn version lab

Ví dụ dùng image tags:

```text
prom/prometheus:v3.5.0
python:3.12-alpine
```

Chúng là **versions cố định cho bài học**, không bảo đảm là latest hoặc được hỗ trợ bảo mật mãi mãi. Kiểm tra release notes, image digest, CPU architecture và quy định image scanning trước khi triển khai ngoài lab.

## 20. Tạo Python exporter giả lập metrics

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()


def metrics_payload():
    elapsed = max(0, int(monotonic() - STARTED))

    rows = [
        "# HELP demo_agent_requests_total Synthetic HTTP requests.",
        "# TYPE demo_agent_requests_total counter",
        (
            'demo_agent_requests_total{service="checkout",method="GET"} '
            + str(7 * elapsed)
        ),
        (
            'demo_agent_requests_total{service="checkout",method="POST"} '
            + str(2 * elapsed)
        ),
        "# HELP demo_agent_temperature_celsius Synthetic room temperature.",
        "# TYPE demo_agent_temperature_celsius gauge",
        (
            'demo_agent_temperature_celsius{sensor="room-a"} '
            + str(25 + (elapsed // 30) % 3)
        ),
    ]
    return ("\n".join(rows) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        body = metrics_payload()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Vì sao dùng Counter và Gauge?

| Metric | Loại | Expected behavior |
| --- | --- | --- |
| `demo_agent_requests_total{method="GET"}` | Counter | Tăng xấp xỉ 7 requests/s |
| `demo_agent_requests_total{method="POST"}` | Counter | Tăng xấp xỉ 2 requests/s |
| `demo_agent_temperature_celsius{sensor="room-a"}` | Gauge | Dao động 25–27 °C mỗi khoảng 30 giây |

Sau khi receiver thu đủ ít nhất hai samples, PromQL tại receiver:

```promql
sum by (method) (
  rate(demo_agent_requests_total[1m])
)
```

có thể trả giá trị gần **7** và **2**; nếu vừa khởi chạy chưa có hai raw samples trong cửa sổ, `rate` có thể chưa trả dữ liệu.

### Đừng hiểu samples được gửi khi gọi API của Agent

Ứng dụng exporter **chỉ expose `/metrics`**. Agent tự scrape và lưu WAL gửi đi. Nếu bạn gọi `/metrics` của Agent, bạn thấy **self metrics của Prometheus Agent**, không phải một bản dump các `demo_agent_requests_total` đã scrape. Để xem demo metric, hãy query receiver.

## 21. Tạo `agent.yml`: scrape exporter và remote write

Nội dung `config/agent.yml`:

```yaml
global:
  scrape_interval: 5s
  scrape_timeout: 3s
  external_labels:
    cluster: agent-course
    replica: agent-a

scrape_configs:
  - job_name: demo-app
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-exporter:8000"]

remote_write:
  - name: lab-receiver
    url: http://receiver:9090/api/v1/write
    remote_timeout: 10s
    queue_config:
      max_shards: 2
      capacity: 10000
      max_samples_per_send: 1000
      batch_send_deadline: 5s
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_agent_requests_total|demo_agent_temperature_celsius'
        action: keep
```

### Vì sao không có `rule_files`?

Agent không đánh giá recording/alerting rules. Nếu bạn thêm một rule file với biểu thức `rate` vào config Agent, sẽ **không đạt mục đích sinh recorded series**; trên một số phiên bản cấu hình có thể bị từ chối/không áp dụng trong mode này. Rules phải nằm ở server/query backend có rule engine.

### Vì sao không có `remote_read`?

Agent không có PromQL query engine để truy vấn local/remote data. Remote read không biến Agent thành Prometheus query frontend. Nếu cần truy vấn long-term data, dùng backend Query API hoặc server mode riêng.

### Vì sao chỉ giữ hai demo metrics khi remote write?

Rule `write_relabel_configs` làm receiver nhận đúng `demo_agent_requests_total` và `demo_agent_temperature_celsius`. Đường gửi **không** chuyển các metrics khác như `up` hoặc self-monitoring metrics của Agent. Ở lab, receiver sẽ **scrape self metrics Agent trực tiếp** bằng một job riêng, nhờ vậy có thể quan sát queue/delivery mà không gây lẫn lộn với samples demo được remote-write.

### Cấu hình cluster/replica

`external_labels` thêm ngữ cảnh vào data gửi remote, nên tại receiver:

```promql
demo_agent_requests_total{cluster="agent-course",replica="agent-a"}
```

có thể matching, trong khi việc cố query như thế trực tiếp tại Agent sẽ **không hoạt động** vì Agent không hỗ trợ PromQL local.

## 22. Tạo `receiver.yml`: server mode lưu và truy vấn

Nội dung `config/receiver.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["receiver:9090"]

  - job_name: agent-health
    scrape_interval: 10s
    static_configs:
      - targets: ["agent:9095"]
```

Điểm đáng chú ý:

- Receiver **không scrape** `demo-exporter:8000`.
- Receiver scrape **chính nó** và **`/metrics` của Agent** để theo dõi trạng thái pipeline.
- Samples `demo_agent_*` chỉ đến qua `remote_write` từ Agent.
- Receiver có **TSDB đầy đủ**, nên có thể chạy PromQL, recording và alerting rules nếu sau này cấu hình.

### Phải bật chức năng nhận remote write

Một Prometheus server muốn dùng làm receiver trong lab cần được chạy với:

```text
--web.enable-remote-write-receiver
```

Flag này bật endpoint `POST /api/v1/write`. **Không dùng `--web.enable-admin-api`** hoặc `--web.enable-lifecycle` thay thế, và không mở receiver không có auth ra Internet. Dùng server mode đúng nghĩa với `--storage.tsdb.path`, không thêm `--agent` vào receiver.

## 23. Docker Compose: Agent và receiver có volumes riêng

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  receiver:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/receiver.yml:/etc/prometheus/prometheus.yml:ro
      - receiver-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-remote-write-receiver

  agent:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9095:9095"
    volumes:
      - ./config/agent.yml:/etc/prometheus/prometheus.yml:ro
      - agent-data:/prometheus
    command:
      - --agent
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.agent.path=/prometheus
      - --web.listen-address=0.0.0.0:9095
    depends_on:
      - demo-exporter
      - receiver

volumes:
  agent-data:
  receiver-data:
```

### Tại sao dùng `/prometheus` ở cả hai containers?

Đây là hai **Docker named volumes khác nhau**: `agent-data` và `receiver-data`. Mỗi container có path nội bộ `/prometheus` nhưng mount vào volumes riêng. Trong **Agent container**, path đó được chỉ định bằng `--storage.agent.path` cho Agent WAL; trong **Receiver container**, path đó được chỉ định bằng `--storage.tsdb.path` cho full TSDB.

**Không bao giờ mount cùng một writable TSDB/WAL volume cho hai Prometheus processes** nhằm “chia sẻ dữ liệu” hoặc tiết kiệm disk. Điều đó có thể gây lock conflicts hoặc corrupt storage.

### Port và roles

| Thành phần | Host address | Container address | Nội dung |
| --- | --- | --- | --- |
| Agent | `127.0.0.1:9095` | `agent:9095` | Metrics, targets, diagnostics |
| Receiver | `127.0.0.1:9090` | `receiver:9090` | PromQL API, TSDB, remote-write endpoint |
| Demo exporter | Không publish | `demo-exporter:8000` | Exposition `/metrics` |

**Không gửi remote write đến `127.0.0.1:9090` bên trong Agent container.** `127.0.0.1` tại đó là Agent container, không phải host. URL phải là `http://receiver:9090/api/v1/write` qua Compose DNS.

### Health/startup ordering

`depends_on` chỉ xếp thứ tự khởi tạo, **không bảo đảm Receiver đã ready** trước khi Agent thử remote write. Agent sẽ phải xử lý retry nếu receiver startup chậm. Đây cũng là một tình huống thực tế cần giám sát.

## 24. Kiểm tra cấu hình và khởi động lab

Từ thư mục `prometheus-agent-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool agent \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool receiver \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
```

`promtool check config` kiểm tra cấu trúc và tham số được hỗ trợ, nhưng **không** chứng minh remote receiver reachable hay scraping/query đã thành công. Nếu promtool lỗi, đọc thông báo và so schema với **version image**; không tự bỏ khóa config cần thiết để “cho chạy”.

### Kiểm tra command-line flags thực tế

Khi cần xác minh flag Agent:

```bash
docker compose run --rm --no-deps \
  --entrypoint=/bin/prometheus agent \
  --help
```

Tìm `--agent`, `--storage.agent.path` và những flags `--storage.agent.retention.*` được image hỗ trợ. Đừng giả định blog dùng Prometheus 2.x có flag giống hoàn toàn Prometheus 3.x.

### Kiểm tra readiness của hai thành phần

```bash
curl -fsS 'http://127.0.0.1:9095/-/ready'
curl -fsS 'http://127.0.0.1:9090/-/ready'
```

Receiver có thể ready trước khi remote-write batches đầu tiên đến. Vì vậy `/-/ready` chỉ chứng minh dịch vụ đủ sẵn sàng **theo health endpoint**, không chứng minh đã có đầy đủ data.

### Xem logs khi startup

```bash
docker compose logs --tail=80 agent
docker compose logs --tail=80 receiver
docker compose logs --tail=80 demo-exporter
```

Nếu Agent báo lỗi không ghi WAL, kiểm tra volume và quyền file tại `--storage.agent.path`. Nếu Agent báo lỗi remote write, kiểm tra URL, receiver flag và network trước khi thay đổi queue sizes.

## 25. Thí nghiệm 1: Agent còn target status nhưng không query local

Mở Agent UI/diagnostics:

```text
http://127.0.0.1:9095
```

Tùy phiên bản, UI hiển thị Targets, Service Discovery, Configuration và build information, nhưng **không có expression browser/query mode đầy đủ**. Trong lab, target `job="demo-app"` nên chuyển trạng thái **UP** khi exporter HTTP đã sẵn sàng.

### Endpoint targets API

```bash
curl -fsS 'http://127.0.0.1:9095/api/v1/targets'
```

Nếu endpoint có mặt trong version Agent đang chạy, response giúp xác định target `demo-exporter:8000`, scrape URL, last scrape, health/error và labels. Nếu một version thay đổi UI/API expose, dùng trang Targets và logs để xác minh thay vì suy endpoint luôn bất biến.

### Xem Agent self metrics

```bash
curl -fsS 'http://127.0.0.1:9095/metrics'
```

Bạn sẽ thấy các metric families về chính Agent và đường scrape/remote write, **không phải query result** của `demo_agent_requests_total`. Đừng chạy `/metrics?query=...` rồi mong PromQL engine lọc data cho bạn.

### Thử một truy vấn PromQL sai nơi

```bash
curl -sS -iG \
  --data-urlencode 'query=demo_agent_requests_total' \
  'http://127.0.0.1:9095/api/v1/query'
```

Kỳ vọng **không nhận được một kết quả PromQL hợp lệ từ Agent** vì chức năng local querying bị vô hiệu. HTTP status/error body cụ thể phụ thuộc phiên bản; trong kịch bản này **lỗi endpoint query không chứng minh Agent hỏng**.

### Kiểm tra đúng tầng sau khi nhận lỗi query

1. Agent target `demo-app` đang UP?
2. Agent self metrics `prometheus_remote_storage_*` cho thấy việc gửi đang tiến?
3. Receiver có nhận mẫu không?
4. Query PromQL trên **receiver** được không?

Đây là chuỗi kiểm tra đúng của forwarding-only architecture.

## 26. Thí nghiệm 2: query trên receiver

Mở:

```text
http://127.0.0.1:9090
```

Khi receiver đã nhận remote write, chạy:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_agent_temperature_celsius{cluster="agent-course"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng vector gồm một series với labels:

```text
__name__="demo_agent_temperature_celsius"
cluster="agent-course"
replica="agent-a"
job="demo-app"
instance="demo-exporter:8000"
sensor="room-a"
```

Giá trị Gauge dao động 25–27 °C. Nếu chưa có sample, xem scrape target và remote-write pending/success trước khi thay selector. Dữ liệu **không do receiver scrape exporter**, vì receiver config không có target `demo-exporter:8000`.

### Query Counter raw

```bash
curl -fsSG \
  --data-urlencode 'query=demo_agent_requests_total{cluster="agent-course"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng **hai series** cho GET/POST với giá trị Counter tăng theo thời gian.

### Query Counter rates bằng PromQL

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_agent_requests_total{cluster="agent-course"}[1m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

Sau khi có đủ samples trong range, kỳ vọng rates khoảng **7** và **2** requests/s. Giá trị thực có thể hơi khác do scrape timing, Counter khởi động lại hoặc extrapolation. Lưu ý rate do **Prometheus receiver/query engine** tính, **không phải Agent**.

### Hai trường hợp Query success nhưng `result=[]`

1. Receiver chưa nhận đủ samples do remote-write queue/receiver mới startup.
2. `rate(metric[1m])` chưa có ít nhất hai samples hoặc mẫu thiếu.

`data.result=[]` với HTTP status 200, `status="success"` không tự có nghĩa cấu hình Agent sai. Query raw metric trước khi dùng `rate`.

## 27. Thí nghiệm 3: kiểm tra quyền sở hữu dữ liệu và external labels

Để chứng minh receiver là nơi lưu dữ liệu, so sánh:

| Nơi | Thao tác | Kỳ vọng |
| --- | --- | --- |
| Agent `:9095` | Targets API/UI | Thấy `demo-app` UP |
| Agent `:9095` | `/metrics` | Self-monitoring metrics |
| Agent `:9095` | `/api/v1/query?query=...` | Không trả PromQL local hợp lệ |
| Receiver `:9090` | `/api/v1/query?query=demo_agent_...` | Demo samples đã remote-write |
| Receiver `:9090` | `up{job="agent-health"}` | Self-scrape health của Agent |
| Receiver `:9090` | `up{job="demo-app"}` | Thường **không có series** do write relabel filter |

### Vì sao `up{job="demo-app"}` có thể rỗng tại receiver?

Với `agent.yml` của lab, `write_relabel_configs` chỉ giữ hai metric names `demo_agent_requests_total` và `demo_agent_temperature_celsius`. `up` có tồn tại trong đường scrape của Agent theo semantics Prometheus, nhưng bị lọc **trước remote write**, nên receiver không có `up{job="demo-app"}`.

Việc receiver không có `up` của exporter **không chứng minh exporter DOWN**. Để theo dõi scrape health từ backend, chọn một trong hai:

1. **Bổ sung `up` vào danh sách write relabel** cho các jobs liên quan (cẩn thận nếu cần phân biệt internal jobs).
2. Đọc target status qua Agent diagnostics và/hoặc chuyển một tập metrics scrape health riêng tới backend.

### Thêm `up` vào remote write khi cần

Ví dụ thay regex tại Agent:

```yaml
write_relabel_configs:
  - source_labels: [__name__]
    regex: 'demo_agent_requests_total|demo_agent_temperature_celsius|up'
    action: keep
```

Sau khi cấu hình mới được nạp, receiver có thể nhận thêm `up{job="demo-app"}`. **Đây chỉ là fragment**, không tự sửa `agent.yml` trên host trong bài. Nếu có nhiều jobs, phải đánh giá tác động của việc chuyển mọi `up` series tới backend.

### Phân biệt `up` exporter và `up` Agent

Ở receiver lab:

```promql
up{job="agent-health"}
```

được tạo **bởi receiver scrape Agent diagnostics**, không liên quan trực tiếp đến exporter `demo-app`. Agent có thể UP trong khi exporter DOWN, hoặc exporter được Agent scrape UP nhưng remote write không chuyển được data. Phải theo dõi **cả availability của Agent, scrape target health và remote-write delivery**.

## 28. Thí nghiệm 4: mô phỏng receiver mất kết nối ngắn

**Chỉ chạy trong lab**, không thực hiện trên receiver production. Trước khi thử, xác nhận cả Agent/Receiver đã chạy ổn định và có demo metrics:

```bash
docker compose ps
```

Dừng receiver:

```bash
docker compose stop receiver
```

Trong khi receiver đã dừng, Agent vẫn có thể **scrape exporter**, ghi samples vào **Agent WAL** và cố remote write. Kiểm tra:

```bash
curl -fsS 'http://127.0.0.1:9095/-/ready'
curl -fsS 'http://127.0.0.1:9095/metrics'
docker compose logs --tail=80 agent
```

Kỳ vọng Agent diagnostics còn reachable nếu Agent process khỏe; remote-write retries/backlog có thể tăng. Nhưng **không query Demo Counter tại Agent**, vì không có local query engine.

Khôi phục receiver sau một khoảng thử ngắn:

```bash
docker compose start receiver
docker compose ps
```

Đợi các batches được gửi, sau đó query receiver:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_agent_requests_total{cluster="agent-course"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

### Điều gì được và không được chứng minh?

Được chứng minh ở mức lab:

- Agent có thể tiếp tục scrape và giữ **temporary WAL buffer** khi remote không sẵn sàng.
- Remote-write queue retry và có thể chuyển backlog sau khi receiver phục hồi.
- Query tại receiver mới thấy mẫu sau khi dữ liệu đến.

**Không được chứng minh**:

- Mọi outage kéo dài nhiều giờ đều được bảo toàn samples.
- Agent đạt SLA giao hàng exactly-once.
- Receiver có HA/replication/tenant isolation.
- Độ trễ alert thực tế trong production.

Nếu thử outage dài, cần thiết kế kiểm thử riêng với disk monitoring, WAL retention, số samples đã tạo và số samples đã nhận. Không làm trên TSDB hoặc đường truyền production.

## 29. Những metrics để giám sát Agent

Agent phơi bày `/metrics` cho chính nó, và receiver lab có job `agent-health` scrape endpoint đó. Vì vậy bạn có thể chạy PromQL **trên receiver** để xem Agent telemetry.

### Scrape status và error

```promql
up{job="agent-health"}
```

```promql
scrape_samples_scraped{job="agent-health"}
```

Hai metrics trên được **tạo bởi receiver khi scrape Agent diagnostics**, không phải Agent ingest demo metrics. `up=1` cho thấy receiver liên hệ được Agent, không có nghĩa Agent gửi được data đến receiver qua remote write.

### Remote write pending

```promql
prometheus_remote_storage_samples_pending{job="agent-health"}
```

Khi receiver dừng, bạn **không thể dùng receiver đang down để query metric này**. Lúc đó xem `http://127.0.0.1:9095/metrics` qua curl hoặc logs Agent. Sau khi receiver khởi động lại, self-monitoring metrics tiếp tục được scrape và query trên receiver.

### Thông lượng và lỗi gửi

```promql
rate(prometheus_remote_storage_samples_in_total{job="agent-health"}[5m])
```

```promql
rate(prometheus_remote_storage_succeeded_samples_total{job="agent-health"}[5m])
```

```promql
rate(prometheus_remote_storage_samples_retried_total{job="agent-health"}[5m])
```

```promql
rate(prometheus_remote_storage_samples_failed_total{job="agent-health"}[5m])
```

Các tên metric và labels cụ thể có thể thay đổi theo Prometheus version. `samples_pending` là lượng backlog, `samples_retried_total` mô tả retry attempts và `samples_failed_total` thường đếm **samples thất bại theo semantics client**, không mặc định bằng mọi lần retry hoặc mọi sample mất vĩnh viễn. Xem raw metric trước khi áp dụng aggregation.

### Freshness và tuổi sample gửi thành công

Trong những phiên bản có:

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
```

có thể tham khảo:

```promql
time() - prometheus_remote_storage_highest_timestamp_in_seconds
```

Đây là độ lệch giữa wall-clock query và timestamp cao nhất remote write client ghi nhận đã gửi, **không phải SLA end-to-end durability**. Nếu exporter im lặng hợp lệ, metric chưa khởi tạo hoặc clock lệch, biểu thức có thể không phản ánh freshness kỳ vọng. Khi tự giám sát Agent, ưu tiên kết hợp metrics client **và** kiểm tra backend thực sự có samples mới.

## 30. Recording và alerting rules phải được đặt ở đâu?

Agent **không có rule evaluation engine**. Vì vậy mọi biểu thức:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

được đặt tại **receiver Prometheus server**, một **ruler/query backend** hoặc hệ giám sát tương đương, không đặt trong `agent.yml`.

### Ví dụ recording rule đặt tại trung tâm

Nếu remote backend nhận Counter `demo_agent_requests_total`, một rule file **dành cho receiver** có thể là:

```yaml
groups:
  - name: agent-demo-rules
    interval: 30s
    rules:
      - record: service:demo_agent_requests:rate1m
        expr: |
          sum by (cluster, service) (
            rate(demo_agent_requests_total[1m])
          )
```

Muốn bật rule trong lab, người học phải tạo thêm file YAML, mount vào receiver và khai báo `rule_files`, rồi `promtool check rules`/reload. **Không** coi đoạn trên là file đã tồn tại hay đã chạy trong lab mặc định.

### Ví dụ alerting rule đặt tại receiver

```yaml
groups:
  - name: agent-demo-alerts
    interval: 30s
    rules:
      - alert: DemoAgentRequestRateHigh
        expr: |
          sum by (cluster, service) (
            rate(demo_agent_requests_total[1m])
          ) > 100
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ request vượt ngưỡng minh họa"
```

Ngưỡng >100 req/s **không phải ngưỡng production** và trong lab hiện tại có thể không bao giờ firing, vì rates chỉ gần 9 req/s. Nếu cần kiểm thử chuyển trạng thái, thiết kế một ngưỡng lab tương ứng, kiểm tra `for` và unit tests với `promtool test rules`.

### Alertmanager không thay vai trò của ruler

Alertmanager nhận và nhóm/routing/silence các alerts **đã được rule engine sinh ra**. Chỉ dựng Alertmanager cạnh Agent **không** làm Agent có chức năng tính PromQL alert. Cần một Prometheus server/ruler trung tâm để đánh giá các conditions.

### Đừng nhầm missing data thành zero

Khi Agent không gửi được mẫu do receiver outage, trên receiver:

```promql
rate(demo_agent_requests_total[5m])
```

có thể dần thiếu series hoặc stale, không nhất thiết trả 0. Một alert `rate(...) > threshold` có thể biến mất dù ứng dụng vẫn lỗi. Muốn quan sát nguồn mất metrics, hãy thiết kế signals **pipeline health, expected target inventory, data freshness và absence** phù hợp với nhu cầu.

### Giám sát Agent khi receiver cũng đang down

Ở lab, receiver scrape self-metrics của Agent. Nhưng nếu receiver **down**, chính pipeline giám sát đó cũng tạm ngừng. Với production, một đường giám sát **out-of-band** (ví dụ hạ tầng platform monitors, logs/heartbeat/blackbox probes hay secondary monitoring plane) giúp phát hiện tình trạng Agent/remote receiver mà không phụ thuộc hoàn toàn vào tuyến data đang lỗi.

## 31. Chuyển từ Prometheus server mode sang Agent mode

Việc đổi server mode thành Agent mode **không chỉ là bật một flag** rồi giữ nguyên các kỳ vọng vận hành.

### Preflight trước khi chuyển đổi

1. Liệt kê các dashboards/Grafana data sources đang query **local Prometheus API**.
2. Liệt kê recording rules và alerting rules chạy local; xác định nơi sẽ chạy chúng sau migration.
3. Kiểm tra người dùng có cần local PromQL khi mạng/receiver lỗi hay không.
4. Xác minh remote backend hỗ trợ wire protocol, native histograms/exemplars/metadata được dùng.
5. Kiểm tra nhãn `cluster`/`replica`/`instance` và cơ chế HA dedup.
6. Lập dung lượng Agent WAL trong thời gian outage kỳ vọng và throughput drain sau recovery.
7. Xác định thời gian retention của receiver và kiểm tra khả năng query lịch sử.
8. Chọn mode/flag đúng phiên bản, không gắn chung `--storage.tsdb.path` cho Agent.
9. Có đường quan sát Agent pipeline độc lập với receiver khi cần.
10. Chuẩn bị rollback không đụng tới dữ liệu local còn cần giữ.

### Không “chuyển dữ liệu cũ” bằng cách đổi storage path

TSDB blocks cũ của server **không tự được import** sang Agent WAL, và Agent không backfill những blocks đó tới receiver. Nếu dữ liệu lịch sử còn quan trọng, hãy giữ/backup server TSDB và thiết kế **migration/backfill/remote backend import** riêng trước khi ngừng local server.

### Tránh double scrape trong giai đoạn chạy song song

Trong một giai đoạn canary, server cũ và Agent mới có thể cùng scrape exporter. Điều này làm tăng tải exporter; nếu cả hai đều remote-write tới một backend, phải dùng labels/dedup và query controls tránh **nhân đôi metrics**. Tách test tenant/cluster hoặc chỉ chạy canary subset targets là cách giảm rủi ro.

### Kiểm chứng parity

Sau khi Agent mới chạy:

| Tiêu chí | Kiểm tra |
| --- | --- |
| Discovery | Tập targets kỳ vọng có mặt? |
| Scrape | Target health và samples scraped có tương đương? |
| Labels | Labelsets ở receiver có đủ cluster/instance/replica? |
| Metric coverage | Các series quan trọng có ở receiver sau filters? |
| Freshness | Latest sample timestamp có theo kịp? |
| Failure | Receiver outage ngắn được buffer/flush lại? |
| Alerts/rules | Chạy tại central ruler với unit tests? |
| Dashboards | Grafana đổi data source đúng backend? |
| Resources | CPU/RAM/disk Agent và receiver trong budget? |
| Rollback | Có thể trả về server mode theo change plan? |

Không chấp nhận trạng thái “Agent process UP” là bằng chứng migration thành công nếu metrics quan trọng đã bị `write_relabel_configs` drop hoặc backend chưa có alert rules.

## 32. Agent mode trong Kubernetes và hệ thống nhiều clusters

Một topology thường dùng:

```text
Kubernetes cluster A
  Agent A: kube SD + node/pod/service monitors
    └── remote_write → central receiver

Kubernetes cluster B
  Agent B: kube SD + targets của cụm B
    └── remote_write → central receiver
```

### Những vấn đề cần quyết định

**Discovery và RBAC:** Kubernetes SD cần ServiceAccount/permissions để list/watch Pods/Services/Endpoints/EndpointSlices/Nodes theo job. Agent không được “bỏ qua RBAC” chỉ vì không chạy PromQL. Dùng quyền tối thiểu để tránh credential exposure.

**Phân vùng scrape:** Một Agent scrape tất cả targets hay sharding theo namespace/tenant/node? Nếu nhiều Agent replicas cùng scrape, cần kiểm soát duplicate data và HA dedup.

**Pod lifecycle:** Khi một Agent Pod restart, WAL data chỉ bền nếu storage hợp lý. `emptyDir` có lifecycle khác PVC; node drain/eviction có thể làm mất buffered samples. Phải chọn theo RPO và ngân sách.

**External labels:** Luôn phân biệt `cluster` và các chiều multi-tenancy, không gộp nhãn khác cụm thành một series. Backend có thể bổ sung tenant labels/headers riêng; cần hợp đồng rõ.

**Limits:** CPU/memory/PVC quota, WAL disk growth, throttling, remote-write send bandwidth và cardinality. Đặt requests/limits căn cứ thực tế, không copy mẫu vô điều kiện.

**Networking:** Agent cần reach exporters trong cluster và remote-write receiver qua egress policy. NetworkPolicies, service mesh, TLS certs, proxies và DNS có thể làm hàng đợi tăng.

**Observability of observability:** Khi WAN/central backend down, local platform cần một cách báo hiệu mất kết nối không phụ thuộc hoàn toàn vào metrics đã đi qua link bị lỗi.

### Bảo mật quan trọng

Không bind Agent diagnostics `0.0.0.0` ra Internet không có authentication; không mount Docker socket hoặc Kubernetes admin credentials chỉ để service discovery. Sử dụng RBAC tối thiểu, namespace restrictions, secure secret injection và network policy.

### Prometheus Operator và Agent resources

Các triển khai dựa trên Operator/Helm có thể cung cấp resource/feature để chạy Agent mode, nhưng **CRD fields và flags không nhất thiết bằng file `prometheus.yml` thủ công**. Trước khi áp dụng, kiểm tra phiên bản Operator/Chart, resource constraints và cách nó generate config. Bài này minh họa **Prometheus binary/Compose** để nắm mô hình cốt lõi, không tự suy ra YAML manifest Operator hoạt động trên mọi phiên bản.

## 33. Cách nhận diện Agent khỏe, receiver khỏe nhưng telemetry vẫn thiếu

Một hệ thống giám sát pipeline cần kiểm tra **ba tầng độc lập**:

### Tầng A — Mạng và scrape

Agent có target trong discovery chưa? Scrape có thành công không? Có bị `sample_limit` hoặc `metric_relabel_configs` drop dữ liệu không?

### Tầng B — WAL và remote write

Samples có vào WAL? Queue `samples_pending` có tăng? Succeeded/failed/retried counters ra sao? HTTP 4xx/5xx, backoff và bandwidth thế nào? Agents có đang ghi vào volume writable không?

### Tầng C — Receiver và PromQL

Receiver có ingest từ remote write không? Có rejected samples, quota/tenant issues? Dữ liệu được query tại backend đúng labels/time range không? Grafana/rules có trỏ đúng backend?

### Một bảng phân tầng lỗi

| Triệu chứng | Tầng cần kiểm tra trước |
| --- | --- |
| Exporter `/metrics` không reachable từ Agent | A — network/scrape |
| Agent target DOWN | A — endpoint/credentials/discovery |
| Agent target UP nhưng receiver thiếu metric | B — write relabel/queue/receiver |
| Agent `/-/ready` OK nhưng pending tăng | B — outbound remote write |
| Receiver trả HTTP 401/403 | B/C — auth/tenant |
| Receiver trả 400 vì label/timestamp | B/C — payload identity/ordering |
| Receiver có metric nhưng Grafana không thấy | C — data source/query labels/time |
| Receiver có metric nhưng alerts im lặng | C — rule placement/health/no-data |
| Agent `/api/v1/query` lỗi | **Đúng thiết kế** nếu query disabled |
| Receiver down, Agent `/metrics` còn UP | B/C — remote path down, Agent scraping vẫn có thể hoạt động |
| Lag tăng sau receiver restart | B — backlog drain capacity |
| Count tăng gấp đôi sau HA rollout | A/C — duplicate scrape / backend dedup |

### Không dùng một tín hiệu đơn nhất

`up{job="agent-health"}==1` nói receiver có thể scrape Agent diagnostics. Nó **không** chứng minh target `demo-app` UP, cũng không chứng minh receiver có đủ samples từ các job của Agent. Tương tự, `remote_storage_samples_pending==0` có thể do không có samples mới, metric chưa khởi tạo, filters drop hết data hoặc lỗi quan sát. Kết luận cần kết hợp ba tầng.

## 34. Runbook sự cố cho Agent mode

### Bảng triệu chứng và hướng điều tra

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Agent container restart liên tục | Flag/config sai, volume không ghi được | Logs, `--agent`, `--storage.agent.path` |
| Agent không start do TSDB lock | Hai processes dùng chung volume, stale lifecycle | Kiểm tra ownership/lockfile; không xóa dữ liệu tùy tiện |
| Agent UI không mở | Port mapping/listen address/firewall | `--web.listen-address`, Compose ps, localhost |
| Query API ở Agent không trả PromQL | **Tính năng query bị tắt theo thiết kế** | Query tại receiver, không “mở query” ở Agent |
| Target bị thiếu | Service discovery/RBAC/relabel drop | Targets, discovery, config, Kubernetes permissions |
| Target DOWN | DNS, network, TLS, auth, exporter lỗi | Scrape URL/error, exporter `/metrics` |
| Agent scrape UP, receiver thiếu series | Write relabel drop, queue lag, receiver ingest | Kiểm tra regex `__name__` và queue |
| Receiver nhận `400` | Invalid samples, duplicate/OOO hoặc schema | Receiver logs, labels, timestamps, protocol |
| Receiver nhận `401/403` | Token, mTLS, tenant policy | Credentials, scopes, CA, policy |
| Receiver nhận `404` | Sai URL hoặc chưa bật receiver flag | `/api/v1/write`, `--web.enable-remote-write-receiver` |
| Receiver nhận `413` | Batch vượt gateway body limit | Batch size, proxy limits |
| Receiver trả `429` | Ingest quota/rate limiting | Tenant quota, retry policy và load |
| Receiver trả `502/503/504` | Gateway/backend/network timeout | Receiver readiness, logs, latency |
| Samples pending tăng liên tục | Receiver slow/down, network, send shards không đủ | Send rate, queue, retries, resource saturation |
| Samples retried tăng | Lỗi tạm thời hoặc receiver quá tải | HTTP status, backoff, receiver |
| Samples failed tăng | Non-recoverable errors theo semantics client | Receiver error reason, payload, auth |
| Lag tăng sau recovery | Tốc độ xả queue thấp hơn data mới+backlog | Receiver capacity, shards, throughput |
| WAL lớn quá nhanh | Outage kéo dài, sample rate/cardinality cao | Disk free, truncation, labels churn |
| WAL volume biến mất sau Pod restart | Ephemeral filesystem hoặc PVC mount sai | Volume lifecycle/storage class |
| Remote metric mất dù pending về 0 | Sample drop ở relabel, WAL expired, wrong tenant | Compare names/labels/time và filter |
| Dữ liệu query chỉ có ở một replica | HA labels/sharding không đồng nhất | Replica configs, tenant/dedup |
| Grafana báo no data sau chuyển Agent | Data source vẫn trỏ Agent/local server cũ | Trỏ receiver/backend PromQL API |
| Alerts biến mất sau chuyển Agent | Local rules đã không còn engine | Migrate rules sang central ruler |
| Sai tổng throughput | Nhiều Agent replicas scrape cùng targets | HA dedup, query labels, scrape partition |
| Không thấy logs Agent khi receiver down | Giám sát phụ thuộc receiver bị lỗi | Out-of-band diagnostics/health |
| Agent gửi metadata/histogram không đủ | Protobuf version, feature flags, receiver support | Sender/receiver format compatibility |

### Bước 1 — Xác định mode và phiên bản

Kiểm tra Agent thật đang chạy **`--agent`**, storage path là `--storage.agent.path` và receiver đang ở server mode. Đối chiếu Docker image tag và `--help` version cụ thể; không giả định cấu hình cũ dùng `--enable-feature=agent` còn hợp lệ.

Trong lab:

```bash
docker compose ps
docker compose logs --tail=80 agent
docker compose logs --tail=80 receiver
```

### Bước 2 — Xác minh readiness và cổng diagnostics

```bash
curl -sS -i 'http://127.0.0.1:9095/-/ready'
curl -sS -i 'http://127.0.0.1:9090/-/ready'
```

Agent ready chỉ nói Agent process/service ready; receiver ready chỉ nói receiver ready. Không nguồn nào khẳng định end-to-end sample delivery đã hoàn chỉnh.

### Bước 3 — Xem targets của Agent

```bash
curl -fsS 'http://127.0.0.1:9095/api/v1/targets'
```

Kiểm tra target labels, last scrape, last error và health. Nếu target không có mặt, điều tra discovery/relabeling; nếu có nhưng DOWN, điều tra network/exporter path, không tăng Agent WAL retention.

### Bước 4 — Đọc metric của chính Agent

```bash
curl -fsS 'http://127.0.0.1:9095/metrics'
```

Tìm các metrics `prometheus_remote_storage_*`, `prometheus_sd_*` hoặc `prometheus_target_*` thực tế của phiên bản. Không nhầm chúng với `demo_agent_requests_total` scraped series — Agent không expose raw scraped series ở đây cho PromQL.

### Bước 5 — Xác nhận receiver URL và protocol

Trong `agent.yml` lab, destination:

```text
http://receiver:9090/api/v1/write
```

Tên `receiver` là service DNS trong Compose network. Receiver phải bật `--web.enable-remote-write-receiver`. Nếu gọi `curl -X POST` với JSON body thô đến endpoint này mà bị 400, đây **không phải bằng chứng** receiver hỏng: Remote Write dùng **protobuf/Snappy theo protocol**, không phải JSON/form Query API.

### Bước 6 — Xem labels sau write relabel

`write_relabel_configs` hiện chỉ giữ hai metrics `demo_agent_*`. Trên receiver:

```promql
demo_agent_temperature_celsius{cluster="agent-course"}
```

Nếu rỗng nhưng queue healthy, kiểm tra regex name, cluster/replica labels, config reload và receiver scrape/ingest logs. Không bỏ hết write filters ở production chỉ để debug nếu hành động đó có thể đẩy PII/high cardinality ra remote.

### Bước 7 — Xem queue backlog và retries

Khi receiver khỏe, dùng PromQL trên receiver:

```promql
prometheus_remote_storage_samples_pending{job="agent-health"}
```

```promql
increase(
  prometheus_remote_storage_samples_retried_total{job="agent-health"}[10m]
)
```

Khi receiver down, dùng trực tiếp `/metrics` Agent hoặc logs vì bạn không query được receiver. Không kết luận retry tăng đồng nghĩa samples đã mất; phải đối chiếu receiver data và WAL age.

### Bước 8 — Kiểm tra storage/disk

Tìm các dấu hiệu:

- Volume Agent không writable hoặc bị read-only mount.
- Disk full, filesystem errors, IOPS throttle, PVC pressure.
- WAL/checkpoint/truncation errors.
- Container restart mất dữ liệu do storage ephemeral.
- Agent WAL retention max-time không đủ cho outage + drain.

**Không xóa WAL files để xóa cảnh báo.** Động tác đó có thể làm mất những samples chưa forward. Nếu bắt buộc sửa storage corruption, phải theo quy trình backup/recovery, xác minh phạm vi dữ liệu và chấp thuận vận hành.

### Bước 9 — Đọc query từ receiver/backend

```bash
curl -fsSG \
  --data-urlencode 'query=demo_agent_requests_total{job="demo-app"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Nếu HTTP 200 `status=success` nhưng `result=[]`, phải phân biệt metric chưa nhận, time range không có mẫu, filters loại bỏ hoặc receiver query context khác. Nếu `rate[1m]` rỗng nhưng raw Counter có, cần đợi đủ raw samples.

### Bước 10 — Xác nhận mất tín hiệu alert có phải do Agent?

Khi chuyển từ server mode, các rules local không tự chuyển. Kiểm tra ở receiver/ruler:

```text
Rule files loaded?
Rule groups healthy?
Recording series present?
Alert instance pending/firing?
Alertmanager routing and receiver?
No-data / pipeline health alerts configured?
```

Nếu thiếu rule, sửa deployment/rule ownership chứ không bật `--web.enable-admin-api` trên Agent.

### Bước 11 — Kiểm tra throughput và chi phí

Khi backlog còn sau receiver recovery, đo:

```text
incoming samples/second
successful remote-write samples/second
pending samples
remote write latency
number of shards
receiver CPU/RAM/ingest quota
Agent WAL disk free and age
```

Nếu successful sending rate **≤ incoming rate**, backlog không thể giảm về 0 trong trạng thái ổn định. Cần sửa receiver throughput, điều chỉnh shards/batches có kiểm chứng hoặc giảm source cardinality/ingest rate một cách hợp lệ.

### Bước 12 — Xác nhận hồi phục và lưu regression test

Trước khi kết thúc incident:

1. Agent discovery/scrape đúng targets.
2. WAL/queue không bị bỏ sót hoặc tràn mất kiểm soát.
3. Remote-write success rate bình thường, retries/failures được hiểu đúng.
4. Receiver query có **đủ series và timestamp** cho phạm vi cần thiết.
5. Dashboard, recording/alerting rules đúng nơi và hoạt động.
6. Tính đúng tenant/cluster/replica labels, không double count.
7. Đã ghi root cause, ảnh hưởng tới data freshness và khả năng mất samples.
8. Có test lặp lại được cho lỗi network/config/version đã gặp.

## 35. Kế hoạch giám sát và alerting cho chính pipeline

Một deployment forwarding-only cần ít nhất **hai lớp giám sát**:

| Đối tượng | Signal | Nơi quan sát |
| --- | --- | --- |
| Agent process | Readiness, restart, CPU/RAM, disk | Platform/blackbox; có thể scrape Agent `/metrics` |
| Scrape jobs | Target health, sample counts, duration | Agent targets, exporter/agent self metrics |
| Remote write | Pending, retries, failed sends, sent timestamp | Agent `/metrics`, central scrape |
| Receiver | API health, ingest rejects, TSDB disk | Receiver self metrics |
| Data freshness | Mốc sample gần nhất thật ở backend | Query backend/receiver, data contract |
| Rules/alerts | Evaluation failures, no-data, alert deliveries | Central ruler + Alertmanager |
| Multi-cluster quality | Expected clusters, HA duplicates, series churn | Central query/analytics |

### Gợi ý rule trên receiver: backlog kéo dài

Nếu receiver scrape Agent self-metrics (như lab):

```yaml
groups:
  - name: agent-pipeline
    interval: 30s
    rules:
      - alert: AgentRemoteWriteBacklog
        expr: |
          max by (instance) (
            prometheus_remote_storage_samples_pending{
              job="agent-health"
            }
          ) > 10000
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Agent remote-write backlog kéo dài"
          description: "Kiểm tra receiver, queue, WAN và WAL."
```

Ngưỡng **10.000 samples/5 phút chỉ minh họa**; với sample rate khác nhau cần chọn threshold theo throughput, backlog age và buffer budget. Rule này **chỉ có tác dụng nếu đã nạp vào receiver/ruler**, không tự chạy trong Agent hay trong lab mặc định.

### Gợi ý rule: receiver không scrape Agent diagnostics

```yaml
groups:
  - name: agent-health
    rules:
      - alert: AgentDiagnosticsUnreachable
        expr: |
          up{job="agent-health"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Agent diagnostics endpoint không reachable"
```

Nếu một Agent bị **gỡ khỏi discovery** hoàn toàn, series `up` của nó có thể biến mất; `==0` không phát hiện được target không còn được biết tới. Dùng expected inventory/heartbeat/`absent` khi phù hợp để kiểm tra sự **thiếu vắng**. Và nếu **toàn receiver down**, các rules bên trong receiver không thể đánh giá, vì vậy vẫn cần external health monitoring.

### Freshness qua dữ liệu ứng dụng

Một cách kiểm tra dữ liệu gần đây tại backend:

```promql
time() - timestamp(
  demo_agent_temperature_celsius{cluster="agent-course"}
)
```

Expression này trả tuổi của **sample mà instant selector chọn**, không phải SLA delivery theo mọi source. Khi series stale/absent, expression có thể trả **vector rỗng**. Nếu giám sát freshness production, cần kết hợp missing metric detection, expected inventory và tránh coi rỗng là zero.

## 36. Bài tập thực hành có đáp án

### Bài 1 — Định nghĩa Agent mode

Agent mode là một exporter, một full Prometheus server hay một chế độ hoạt động khác của cùng binary?

**Đáp án:** là **một chế độ hoạt động của Prometheus binary**, tối ưu cho discovery/scrape/remote_write. Không phải exporter hoặc server có PromQL/query/rules đầy đủ.

### Bài 2 — Các tính năng còn giữ

Liệt kê ba tính năng mà Agent vẫn dùng như Prometheus server mode.

**Đáp án:** **scrape `/metrics`**, **service discovery**, **target/metric relabeling**; ngoài ra có external labels, remote write và diagnostics.

### Bài 3 — Các tính năng không có

Liệt kê ba chức năng mà Agent mode không cung cấp ở local.

**Đáp án:** **PromQL query over scraped data**, **recording rules** và **alerting rules**. Không có TSDB blocks/index dành cho query local.

### Bài 4 — Cờ khởi động

Trên phiên bản Prometheus hiện đại hỗ trợ Agent mode, dùng flag nào?

**Đáp án:** `--agent`. Kiểm tra `prometheus --help` của đúng image; các tài liệu cũ có thể dùng `--enable-feature=agent` trong giai đoạn experimental.

### Bài 5 — Storage path

Agent lưu WAL ở `--storage.tsdb.path` hay `--storage.agent.path`?

**Đáp án:** `--storage.agent.path`. `--storage.tsdb.path` là flag của server-mode TSDB.

### Bài 6 — Agent có thực sự không ghi đĩa?

Một người phát biểu: “Agent không có TSDB query nên không cần persistent volume.” Đúng không?

**Đáp án:** **không**. Agent cần WAL tạm thời và có thể cần persistent volume để giữ samples chưa gửi sau restart/outage; không có local queryable TSDB không đồng nghĩa không dùng disk.

### Bài 7 — Remote write đưa dữ liệu đi đâu?

Agent scrape exporter và gửi tới central receiver bằng giao thức nào?

**Đáp án:** **Prometheus Remote Write protocol** (thường HTTP POST chứa protobuf/Snappy phù hợp phiên bản), không phải JSON query API.

### Bài 8 — Có thể dùng `curl` GET Query API trên Agent không?

Truy vấn `/api/v1/query?query=up` tới Agent trả lỗi. Có phải Agent đang hỏng?

**Đáp án:** **không**. PromQL query API cho scraped series bị tắt theo thiết kế Agent mode. Truy vấn tại receiver/backend có query engine.

### Bài 9 — Điều gì xảy ra khi Agent scrape một target?

Ứng dụng tự push telemetry vào Agent hay Agent pull `/metrics`?

**Đáp án:** Agent vẫn **pull** qua scrape. **Push** chỉ xảy ra khi Agent `remote_write` dữ liệu ra receiver.

### Bài 10 — Pipeline mất một chiều

Agent target UP nhưng receiver không thấy metric. Nêu ít nhất bốn nguyên nhân.

**Đáp án:** `write_relabel_configs` drop metric, remote-write queue backlog, sai URL/receiver flag, auth/TLS error, receiver ingestion reject, sai external labels, query range/time chưa có data.

### Bài 11 — WAL buffer vô hạn?

Receiver mất kết nối một ngày; có thể khẳng định Agent sẽ gửi bù hết khi receiver phục hồi không?

**Đáp án:** **không**. Buffer/WAL retention, disk, retry policies và tốc độ drain giới hạn khả năng phục hồi; samples có thể mất.

### Bài 12 — Thời gian buffer mặc định

Một tài liệu cũ nói hai giờ, CLI version mới có `--storage.agent.retention.max-time`. Phải xử lý thế nào?

**Đáp án:** **kiểm tra đúng version/CLI defaults** và test outage/recovery thực. Không coi “2 giờ” hay “4 giờ” là SLA áp dụng mọi bản phát hành/hạ tầng; max-time không bảo đảm delivery nếu disk đầy hoặc có lỗi.

### Bài 13 — Tính backlog 30 phút

Agent ingest 100.000 samples/s và remote down 30 phút. Có khoảng bao nhiêu samples phát sinh?

**Đáp án:** `100000 × 1800 = 180.000.000 samples`. Đây là số lượng raw samples, chưa phải số bytes của WAL.

### Bài 14 — Tính dung lượng WAL giả định

Với 180 triệu samples và giả định 30 bytes/sample, cần bao nhiêu GB dữ liệu WAL sơ bộ?

**Đáp án:** `180.000.000 × 30 = 5.400.000.000 bytes ≈ 5,4 GB` theo GB thập phân, chưa tính metadata, checkpoint và filesystem. Bytes/sample thực có thể khác nhiều.

### Bài 15 — Tính thời gian drain

Agent sinh 100k samples/s, receiver chấp nhận 160k samples/s, backlog 180 triệu. Thời gian tối thiểu theo mô hình lý tưởng?

**Đáp án:** tốc độ xả = 160k−100k = **60k/s**; `180.000.000 / 60.000 = 3.000s = 50 phút`. Nếu receiver chỉ đạt 100k/s, backlog sẽ **không giảm** khi input vẫn 100k/s.

### Bài 16 — External labels

Vì sao gắn `cluster="agent-course"` lên Agent khi nhiều clusters cùng remote write?

**Đáp án:** để phân biệt các chuỗi có thể trùng `job/instance` giữa clusters tại backend. Không gắn sai cluster để giảm số series, vì có thể tạo collisions.

### Bài 17 — HA double counting

Hai Agents A/B cùng scrape một target, mỗi Agent có nhãn `replica` khác. Query `sum(rate(...))` ở backend không dedup có thể sai ra sao?

**Đáp án:** có thể **đếm đôi** một nguồn traffic. Cần dedup của backend hoặc phân vùng scraping, không ép bỏ `replica` khiến samples ghi xen kẽ cùng identity.

### Bài 18 — Metric relabeling so với write relabeling

Metric bị `metric_relabel_configs` drop và metric bị `write_relabel_configs` drop khác nhau thế nào?

**Đáp án:** metric relabeling xảy ra **trước WAL ingestion**; metric drop tại đây không vào Agent WAL. Write relabeling lọc **trên đường gửi đến remote destination** sau external labels, nên sample có thể đã được Agent scrape/ghi WAL.

### Bài 19 — Exporter metric và Agent self metrics

`curl http://127.0.0.1:9095/metrics` có phải là API lấy tất cả `demo_agent_requests_total` Agent đã scrape?

**Đáp án:** **không**. Nó phơi bày **self-monitoring metrics của Agent**. Để xem demo Counter, query remote receiver.

### Bài 20 — Cổng trong Docker Compose

Agent container cần gửi tới `http://receiver:9090/api/v1/write` hay `http://127.0.0.1:9090/api/v1/write`?

**Đáp án:** `http://receiver:9090/api/v1/write` vì service DNS trong Compose network. `127.0.0.1` bên trong Agent là chính Agent container.

### Bài 21 — Receiver flag

Một Prometheus server làm receiver trong lab cần flag nào?

**Đáp án:** `--web.enable-remote-write-receiver`. Không cần `--agent` trên receiver; receiver là server mode có local TSDB và PromQL.

### Bài 22 — Backend có Gauge 7

Receiver query `demo_agent_temperature_celsius{cluster="agent-course"}` trả Gauge 7? Trong lab expected temperature là gì?

**Đáp án:** nhiệt độ giả lập trong lab **25–27 °C**, không phải Gauge 7. Giá trị “7” thuộc ví dụ Gauge ở những bài khác; phải dựa vào **đúng tên metric và exporter data contract**, không lấy một con số được suy từ ngữ cảnh không liên quan.

### Bài 23 — Query Counter rate

Exporter phát GET ≈7/s và POST ≈2/s. Viết query PromQL tại receiver để tính rate theo method.

**Đáp án:**

```promql
sum by (method) (
  rate(demo_agent_requests_total[1m])
)
```

Phải có tối thiểu hai samples trong mỗi range để rate có nghĩa; **không chạy expression tại Agent**.

### Bài 24 — Agent remote-write outage

Trong lab receiver được dừng ngắn, Agent vẫn `/-/ready` trả 200. Có chứng minh data đã được chuyển tới backend không?

**Đáp án:** **không**. Agent process vẫn ready và có thể tiếp tục scrape/WAL, nhưng receiver down nên data mới chưa nhận. Xem pending/retries, rồi kiểm tra samples tại receiver sau recovery.

### Bài 25 — Agent bị xóa Pod

Agent container/Pod bị tái tạo và dùng ephemeral filesystem. Rủi ro?

**Đáp án:** buffered WAL chưa gửi có thể mất. Cần persistent storage/restart semantics phù hợp RPO và monitoring disk/queue.

### Bài 26 — Alerts sau migration

Trước migration, Prometheus server có rule `HighErrorRate` local. Sau khi thay bằng Agent mode, alerts không còn. Giải pháp?

**Đáp án:** chuyển/kiểm thử **recording + alerting rules tại receiver/ruler** và bảo đảm Alertmanager routing, data freshness/no-data alerts. Agent không chạy rules.

### Bài 27 — Grafana không có data

Sau khi đổi sang Agent mode, Grafana vẫn trỏ `http://agent:9095`. Nguyên nhân?

**Đáp án:** Agent không có PromQL Query API cho scraped metrics. Cập nhật Grafana data source sang **receiver/backend Query API** có quyền truy cập hợp lệ.

### Bài 28 — Data freshness

`time() - timestamp(metric)` tại receiver trả vector rỗng. Có đồng nghĩa age=0 không?

**Đáp án:** **không**. Có thể series không tồn tại/stale, bị filtered hoặc query scope sai. Thiết kế missing-data/expected-inventory monitoring riêng.

### Bài 29 — Trường hợp cần local preaggregation

Hệ thống muốn gửi ra remote chỉ một recorded service-level error ratio mỗi 30 giây. Agent mode có tự tạo series đó không?

**Đáp án:** **không**. Cần full server/rule engine có thể tính trước khi chuyển, hoặc một processing pipeline phù hợp. Nếu đặt rule tại remote backend thì raw samples vẫn đã đi qua network.

### Bài 30 — Kết luận chọn mode

Chi nhánh cần local Grafana, local critical alerts khi WAN đứt vài ngày, nhưng vẫn muốn central reporting. Chọn Agent mode độc lập có đủ không?

**Đáp án:** **không** theo yêu cầu đó. Dùng full Prometheus server với local TSDB/rules và có thể remote_write ra trung tâm, hoặc giải pháp lai đã thiết kế rõ offline alerts, retention, data ownership và HA.

## 37. Checklist vận hành trước và sau khi dùng Agent mode

### A. Kiến trúc và yêu cầu

- [ ] Đã xác định **Agent mode là forwarding-only** cho bài toán hiện tại, không phải full Prometheus server.
- [ ] Không cần truy vấn PromQL trực tiếp trên Agent khi backend không reachable.
- [ ] Không cần recording/alerting rules tại Agent; đã có **central ruler/query backend** phù hợp.
- [ ] Đã xác định Alertmanager/notification stack và đường giám sát khi central backend down.
- [ ] Có retention, durability/replication, query API và data freshness SLO tại receiver.
- [ ] Phân biệt Prometheus Agent, Prometheus server mode, exporter và các loại collector khác.
- [ ] Nếu ứng dụng cần local rules/dashboard offline, đã lựa chọn server mode hoặc kiến trúc lai.
- [ ] Có quy trình archive/migrate TSDB blocks của server cũ; không kỳ vọng Agent tự nhập dữ liệu lịch sử.
- [ ] Có ngân sách cho WAL buffer, network throughput và thời gian drain sau outage.

### B. Flags và cấu hình

- [ ] Sử dụng `--agent` theo **version Prometheus đang chạy**, không tự dùng lại experimental flag cũ.
- [ ] Có `--storage.agent.path` trỏ đến writable volume **riêng** của Agent.
- [ ] Không dùng `--storage.tsdb.path`/retention của server mode làm thay cấu hình Agent WAL.
- [ ] Đã kiểm tra `--storage.agent.retention.min-time/max-time` và defaults đúng version.
- [ ] Không coi 2h hoặc 4h là SLA bảo toàn mọi mẫu không điều kiện.
- [ ] `promtool check config` thành công trên đúng image/version.
- [ ] Agent có `scrape_configs` và `remote_write` đúng schema; không đặt local `rule_files` để mong rules chạy.
- [ ] Dùng `--web.listen-address` cho diagnostics theo network policy.
- [ ] Không bật admin/lifecycle/remote-write-receiver flags không cần thiết trên Agent.
- [ ] Thay đổi config có quy trình reload/rollout/rollback theo phiên bản.

### C. Scrape và labels

- [ ] Target discovery đúng namespace/service/host và quyền truy cập.
- [ ] Target relabeling không vô tình drop targets bắt buộc.
- [ ] Scrape interval, timeout, sample_limit/label_limit được chọn từ workload.
- [ ] Metric relabeling không drop metrics cần chuyển.
- [ ] Write relabeling được review theo từng destination/metric, không nhầm với metric relabeling.
- [ ] External labels có `cluster`/`replica` đúng và tránh collisions.
- [ ] Không tự drop replica/instance labels nếu backend không có dedup contract.
- [ ] Không thêm raw user_id, request_id, trace_id hoặc URL path động tạo cardinality quá lớn.
- [ ] Khi chạy canary/server+Agent song song, có phương án tránh double scrape/double counting.

### D. WAL, queue và receiver

- [ ] Agent WAL volume có disk capacity, quyền ghi và lifecycle phù hợp RPO.
- [ ] Đã đo sample rate × downtime × bytes/sample thực tế để size buffer.
- [ ] Khi receiver down, Agent vẫn có thể tiếp tục scrape và đệm WAL trong giới hạn.
- [ ] Khi receiver hồi phục, successful send rate đủ lớn hơn incoming sample rate để drain backlog.
- [ ] Theo dõi `prometheus_remote_storage_samples_pending` khi metric có mặt.
- [ ] Theo dõi retries/failures/succeeded samples và timestamp sent đúng version.
- [ ] Không xem retry là data loss ngay lập tức; cũng không coi pending=0 là chứng nhận backend đủ dữ liệu.
- [ ] Theo dõi disk full, WAL truncation, checkpoints và container restart/eviction.
- [ ] Remote receiver hỗ trợ đúng protobuf message version, native histograms/metadata nếu dùng.
- [ ] Đã thử receiver outage ngắn và xác minh dữ liệu query được sau recovery.
- [ ] Có cảnh báo outage dài/lag lớn trước khi backlog vượt WAL buffer.

### E. Query, rules và alerting

- [ ] Grafana data source trỏ receiver/backend **có query engine**, không trỏ Agent diagnostics.
- [ ] Query Counter rate được thực thi tại central backend trên raw time series phù hợp.
- [ ] Recording rules/alerting rules đã được chuyển và kiểm thử với `promtool` trên central ruler.
- [ ] Alertmanager được kết nối với rule engine, không chỉ Agent.
- [ ] Có alerts cho expected metrics/targets missing, stale data và WAN/receiver health.
- [ ] Hiểu `up{job="agent-health"}` khác `up{job="demo-app"}`.
- [ ] Không xem HTTP success ở Agent diagnostics là bằng chứng receiver đã ingest đủ.
- [ ] Có external/out-of-band monitoring nếu receiver downtime làm mất luôn khả năng quan sát Agent.

### F. Bảo mật và triển khai

- [ ] Receiver được bảo vệ bằng TLS/authorization/tenant policy, không mở ingest công khai.
- [ ] Scrape credentials, Kubernetes RBAC và Agent web UI tuân theo least privilege.
- [ ] Không đặt tokens trong URL/command history hoặc log verbose.
- [ ] Agent/receiver volumes không được share writable giữa các processes.
- [ ] Lab dùng host loopback, không mặc định biến thành config production.
- [ ] Kubernetes Agent uses đúng PVC/ephemeral semantics, readiness, requests/limits và network policy.
- [ ] Image/tag/flags đã đối chiếu release notes và security patches của phiên bản.
- [ ] Có plan rollback không làm mất TSDB blocks cũ khi chuyển đổi server → Agent.

### G. Kết quả thực hành tối thiểu

- [ ] `docker compose config` và `promtool check config` đều PASS.
- [ ] Agent `:9095` có Targets/Diagnostics, job `demo-app` UP.
- [ ] `/metrics` Agent có self-monitoring metrics, không giả định là raw scraped series Query API.
- [ ] `/api/v1/query` Agent không trả dữ liệu PromQL như server mode.
- [ ] Receiver `:9090` có hai Counter series và một Gauge do remote write gửi.
- [ ] Receiver có external labels `cluster="agent-course"` và `replica="agent-a"` trên demo metrics.
- [ ] `rate(demo_agent_requests_total[1m])` ở receiver cho giá trị gần 7/2 khi đủ samples.
- [ ] Receiver self-scrape Agent qua job `agent-health` và phân biệt với exporter health.
- [ ] Stop/start receiver trong lab không làm Agent tự có local PromQL.
- [ ] Sau recovery đã kiểm tra pending/retry và **data thực được nhận**, không chỉ readiness.

## 38. Tài liệu tham khảo, kết thúc lab và kết luận

### Tài liệu chính thức

- **Prometheus Agent Mode — bản chất Agent, giới hạn query/rules và cách bật:** https://prometheus.io/docs/prometheus/latest/prometheus_agent/
- **Prometheus command-line flags — `--agent`, `--storage.agent.path`, retention và web listener:** https://prometheus.io/docs/prometheus/latest/command-line/prometheus/
- **Prometheus Configuration — scrape, service discovery, relabeling và `remote_write`:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Remote Write Tuning — WAL queues, shards, retry và resource costs:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus Storage — local TSDB, WAL và remote-storage integrations:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Remote Write 1.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec/
- **Prometheus Remote Write 2.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **Prometheus data model — sample/labels và series identities:** https://prometheus.io/docs/concepts/data_model/
- **Prometheus HTTP API — Query API trên server/query backend:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus best practices: instrumentation và label naming:** https://prometheus.io/docs/practices/naming/

Các tài liệu `latest` có thể mô tả phiên bản Prometheus mới hơn image đang sử dụng. Với Agent mode đặc biệt lưu ý **flags được đổi qua các phiên bản**, buffer retention có default khác, remote-write protocol/metadata/native histogram options và API expose có thể thay đổi. Mọi hướng dẫn cần đối chiếu **version đang chạy** và thử trên môi trường staging trước khi áp dụng production.

### Dừng lab an toàn

Trong `prometheus-agent-lab`:

```bash
docker compose down
```

Theo mặc định, lệnh này dừng/xóa containers và network của project nhưng **giữ named volumes**. Khi khởi động lại, exporter Counter có thể reset, Agent WAL vẫn có dữ liệu chưa được truncate, receiver vẫn giữ TSDB. Để thử lại hoàn toàn từ đầu, hãy dùng **Compose project/volumes mới** hoặc cleanup **chỉ các volumes của lab mà bạn đã xác minh ownership**, không dùng `docker compose down --volumes` trên hệ thống production hoặc project không rõ phạm vi.

### Bảng ghi nhớ cuối

| Câu hỏi | Câu trả lời |
| --- | --- |
| Agent mode dùng để làm gì? | **Scrape, tạm lưu WAL và remote_write** |
| Agent có phải exporter? | **Không**, Agent tự scrape exporters |
| Agent có PromQL local? | **Không** |
| Agent có recording/alerting rules? | **Không** |
| Agent cần storage path? | **Có: `--storage.agent.path`** |
| Agent WAL có phải long-term TSDB? | **Không**, là bộ đệm hữu hạn |
| Flag Agent hiện đại? | **`--agent`**, đối chiếu version |
| Query dữ liệu ở đâu? | Receiver/query backend có PromQL API |
| Alert được tính ở đâu? | Central ruler/Prometheus server, không tại Agent |
| `remote_write` lỗi có làm scrape dừng ngay? | Không nhất thiết; có WAL/queue nhưng buffer hữu hạn |
| Hai Agents cùng scrape có tự dedup? | **Không**, cần label/HA contract riêng |
| `up` Agent tự chứng minh mọi job khỏe? | **Không**, phải xem target và delivery riêng |
| WAL buffer mấy giờ? | **Tùy version/retention flags và điều kiện vận hành**, không coi là vô hạn |

**Kết luận:** **Prometheus Agent mode** phù hợp khi một nơi chỉ cần **khám phá targets, scrape metrics và chuyển dữ liệu** đến hệ thống quan sát tập trung. Nó giữ logic discovery/relabeling và remote write của Prometheus nhưng thay full queryable TSDB bằng **Agent WAL tạm thời**, không có local PromQL, recording rules hay alerting rules. Vì vậy kiến trúc phải đặt **query/recording/alerting/Grafana** ở backend trung tâm, có nhãn nguồn rõ ràng và theo dõi riêng ba tầng **scrape → WAL/remote-write → receiver**. WAL giúp vượt các sự cố mạng ngắn trong giới hạn, **không bảo đảm lưu dữ liệu nhiều ngày hoặc không mất mẫu**. Chỉ chọn Agent khi yêu cầu sản phẩm chấp nhận việc không có local query/alerts; nếu cần giám sát độc lập khi WAN đứt, full server mode hoặc kiến trúc lai là lựa chọn cần được đánh giá nghiêm túc.
