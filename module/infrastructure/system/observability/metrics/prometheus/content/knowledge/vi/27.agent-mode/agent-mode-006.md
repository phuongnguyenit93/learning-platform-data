# Theo dõi tài nguyên, dữ liệu chờ gửi và khả năng tiếp tục sau khởi động lại

## 1. Tình huống thực tế: Agent chạy lại nhưng dữ liệu chưa chắc đã đến kho trung tâm

Một nhóm nền tảng triển khai **Prometheus Agent Mode** tại ba cụm Kubernetes để scrape metrics của `checkout`, `payment`, kube-state-metrics và node-exporter, sau đó đẩy sang hệ thống lưu trữ tập trung bằng `remote_write`. Không triển khai Prometheus server để truy vấn cục bộ trên từng cụm.

Trong một lần nâng cấp node, Pod Agent bị khởi động lại khi receiver remote đang trả 503. Sau khi Pod mới chuyển sang Ready, nhóm quan sát:

- Target scraping hoạt động nhưng Grafana ở trung tâm còn thiếu metrics trong khoảng gián đoạn.
- Agent dùng thêm CPU và RAM khi đọc WAL, phục hồi series state và đẩy backlog.
- Dung lượng thư mục WAL có thể cao hơn bình thường trong thời gian receiver chậm.
- Nếu Pod cũ dùng ephemeral storage và Pod mới mất WAL, những samples chưa gửi **không còn nguồn để phát lại**.
- Nếu WAL đã bị dọn trong một outage dài, việc receiver hoạt động trở lại **không tự tạo lại** các samples đã mất.

Bài này thuộc chương **Chế độ Agent** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó gắn với quá trình vận hành Prometheus từ scrape, discovery/relabeling và thiết kế nhãn đến remote write, TSDB, Grafana, hiệu năng và cardinality. Trọng tâm là **theo dõi tài nguyên, dữ liệu chờ gửi và kiểm chứng khả năng tiếp tục sau restart**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Agent Mode và Prometheus server về scrape, query, rules, local storage và remote write.
2. Xác định vị trí WAL của Agent và vì sao nó cần persistent storage nếu muốn hồi phục sau Pod/container restart.
3. Đo CPU, memory, filesystem, tốc độ append và số series/nhãn gây áp lực lên Agent.
4. Theo dõi `samples_pending`, retries, failures, dropped samples, throughput và remote write lag.
5. Phân biệt **queue pending** với **WAL chưa đọc**; biết queue đầy có thể chặn remote reader.
6. Hiểu quá trình **WAL replay và khôi phục state sau restart**, điều gì được và không được bảo đảm.
7. Đọc đúng giới hạn WAL/retention theo phiên bản, không coi một con số cấu hình là cam kết RPO.
8. Thiết kế dashboard/alerts ở backend trung tâm hoặc một hệ thống giám sát độc lập.
9. Thực hiện runbook restart/receiver outage, đối soát dữ liệu và xác định mất mẫu.
10. Tính toán sơ bộ dung lượng buffer/backlog và kiểm tra rollback an toàn.

## 2. Agent Mode khác Prometheus server như thế nào?

Prometheus Agent vẫn là **cùng binary Prometheus** với logic scrape, target discovery và relabeling quen thuộc, nhưng được tối ưu để **forward samples** bằng remote write thay vì lưu lịch sử cho truy vấn cục bộ.

| Khả năng | Prometheus server | Prometheus Agent Mode |
| --- | --- | --- |
| HTTP scrape exporters | Có | Có |
| Service discovery và target relabeling | Có | Có |
| Metric relabeling và remote write | Có | Có |
| Query PromQL trên local history | Có | **Không** |
| Local TSDB blocks/index phục vụ query | Có | **Không**, dùng WAL chuyên biệt |
| Recording rules chạy tại instance | Có | **Không** |
| Alerting rules tại instance | Có | **Không** |
| Web UI Targets/Service Discovery/Config | Có | Có, giới hạn tính năng query |
| Persistent data directory | Local TSDB + WAL | **Agent WAL** |
| Dùng Grafana như Prometheus data source truy vấn trực tiếp | Có | **Không**, phải dùng backend nhận/query khác |

Agent **không phải** một Prometheus server đầy đủ được giảm dashboard. Nó không có query engine cho dữ liệu local và không đánh giá alert/recording rules ở chính Agent.

### 2.1. Sơ đồ dữ liệu và giám sát Agent

~~~mermaid
flowchart LR
    E["Apps / exporters"] -->|"HTTP scrape"| A["Prometheus Agent"]
    SD["Discovery / relabeling"] --> A
    A --> WAL["Agent WAL<br/>Persistent path"]
    WAL --> R["Remote write reader"]
    R --> Q["Shard queues / batches"]
    Q -->|"HTTPS POST"| S["Remote receiver / TSDB"]
    S -->|"PromQL"| G["Grafana / Alerting"]
    A --> M["/metrics, Targets, logs"]
    M --> O["Giám sát độc lập<br/>hoặc self-scrape rồi remote write"]
~~~

**Lưu ý:** nếu Agent tự scrape `/metrics` rồi gửi self-metrics qua **cùng remote endpoint đang lỗi**, dashboard trung tâm có thể **mất thông tin về sự cố đúng lúc cần nhất**. Cần một đường quan sát dự phòng, ví dụ giám sát Pod/node từ hệ thống khác, kiểm tra trực tiếp `/metrics` và logs khi incident.

### 2.2. Những gì Agent không thể tự thực hiện

Không thể thực hiện:

~~~promql
rate(prometheus_agent_samples_appended_total[5m])
~~~

trực tiếp trên Agent như trên Prometheus server. Biểu thức PromQL này phải chạy ở **receiver có query API** hoặc hệ thống monitor khác đã scrape metrics của Agent.

Agent vẫn xuất metrics hoạt động tại HTTP `/metrics`; việc có endpoint metrics **không đồng nghĩa** Agent có API `/api/v1/query` để chạy PromQL.

### 2.3. Agent thích hợp khi nào?

Agent thường thích hợp ở edge cluster, remote site hoặc hệ thống có tài nguyên hạn chế khi:

- Chỉ cần scrape và chuyển metrics tới backend trung tâm.
- Có receiver hoạt động ổn định và chính sách retry/backlog phù hợp.
- Dashboard, aggregation/rules và alerting được vận hành ở tầng trung tâm.
- Không cần query lịch sử cục bộ khi mất kết nối ra ngoài.
- Có đường lưu trữ WAL, phục hồi restart và giám sát pipeline riêng.

Nếu một hệ thống cần **alert cục bộ ngay khi WAN down**, Agent Mode một mình không đáp ứng nhu cầu ấy. Cần Prometheus server hoặc kiến trúc cảnh báo cục bộ phù hợp.

## 3. Triển khai Agent có đường lưu WAL rõ ràng

### 3.1. Các flags của phiên bản Prometheus hiện hành

Tài liệu Prometheus hiện hành hướng dẫn bật chế độ Agent bằng:

~~~bash
prometheus \
  --agent \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=0.0.0.0:9095
~~~

Ý nghĩa:

- `--agent`: bật chế độ Agent (kiểm tra `prometheus --help` đúng binary đã cài).
- `--config.file`: scrape/discovery/remote write configuration.
- `--storage.agent.path`: nơi đặt **Agent WAL**, không phải TSDB server blocks.
- `--web.listen-address`: địa chỉ HTTP cho Targets, Service Discovery, `/metrics` và các management endpoints được hỗ trợ.

Tài liệu Agent Mode mô tả ví dụ UI trên cổng **9095**, nhưng CLI Prometheus mới có default listener **9090** chung. Ở ví dụ này **đặt 9095 tường minh** để tránh lệch giữa tài liệu và cấu hình thực tế. Không mặc định Agent sẽ nghe ở 9095 nếu bạn không khai báo flag đó.

### 3.2. Cấu hình scrape và remote write tối thiểu

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: production-a
    replica: agent-0

scrape_configs:
  - job_name: agent-self
    static_configs:
      - targets: ["127.0.0.1:9095"]

  - job_name: checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080
          - checkout-b:8080
        labels:
          service: checkout

remote_write:
  - name: primary
    url: https://metrics.example.com/api/v1/push
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 50
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
~~~

Đây là **ví dụ học tập**, URL remote chưa có auth/TLS tenant headers hay credentials. Backend thật có thể dùng path khác. Nhãn `cluster/replica` phải đồng bộ với chiến lược HA/dedup và uniqueness của hệ thống trung tâm.

**Điểm cần chú ý:** `agent-self` scrape endpoint `127.0.0.1:9095/metrics` của chính Agent, phù hợp khi tiến trình Agent chạy cùng network namespace. Nếu hệ thống scrape Agent từ Pod khác, dùng Service/DNS đúng network, không sao chép `localhost`.

### 3.3. Không dùng đường TSDB server cho Agent

Một số flags khác nhau:

| Flag | Mục đích | Ghi chú |
| --- | --- | --- |
| `--storage.agent.path` | Agent WAL | **Dùng ở Agent Mode** |
| `--storage.agent.wal-compression` | Nén WAL Agent | Default hiện hành là bật |
| `--storage.agent.retention.min-time` | Tuổi tối thiểu trước khi được cân nhắc xóa trong truncation | Mặc định CLI hiện hành **5m** |
| `--storage.agent.retention.max-time` | Tuổi tối đa trước khi bị buộc xóa trong truncation | Mặc định CLI hiện hành **4h** |
| `--storage.tsdb.path` | TSDB server | **Dành cho server mode**, không dùng để bảo vệ Agent WAL |

**Không tự tăng `retention.max-time` như một nút “bảo đảm resend 4–24 giờ”.** Đây là giới hạn tuổi khi truncation, còn khả năng replay còn phụ thuộc reader progress, WAL checkpoints, disk, queue, retry, labels cache và hành vi sender/receiver. Đặt giá trị lớn hơn cũng tăng nhu cầu dung lượng đĩa.

### 3.4. Test cú pháp trước khởi chạy

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Lệnh này phát hiện cấu hình YAML/schema không hợp lệ. Nó **không** chứng minh receiver đang reachable hay WAL replay sau restart sẽ không mất samples.

Kiểm tra:

~~~bash
prometheus --version
prometheus --help
~~~

Các flags đã thay đổi qua các phiên bản: hướng dẫn cũ dùng `--enable-feature=agent`, còn tài liệu CLI mới dùng `--agent`. Không bê nguyên lệnh từ tài liệu cũ mà chưa xem help của binary đang chạy.

## 4. Agent WAL là gì và điều gì xảy ra khi khởi động lại?

### 4.1. Không có TSDB blocks để query local

Khác với server mode có Head, index và persisted blocks cho query, Agent tối giản storage bằng một **WAL chuyên dụng để nhận và phát các samples**. Agent cần series labels/metadata để đóng gói remote write, nhưng không xây full local TSDB index cho PromQL.

Do đó:

- Agent có thể giữ dữ liệu **tạm thời trên đĩa**.
- Không thể mong đợi việc query local history khi receiver down.
- Local WAL không phải kho lưu dài hạn tương đương remote TSDB.
- Sau restart, trạng thái series và phần WAL còn hợp lệ có thể được tái dựng/replay, nếu đường lưu trữ vẫn tồn tại.

### 4.2. Vòng đời một sample

~~~mermaid
flowchart TD
    S["Scrape sample"] --> W["Append vào Agent WAL"]
    W --> R["Remote reader giải mã series + samples"]
    R --> Q["Shard queue trong RAM"]
    Q --> H{"Receiver phản hồi?"}
    H -->|"2xx"| A["Ghi nhận gửi thành công"]
    H -->|"5xx / lỗi tạm thời"| T["Retry + backoff"]
    T --> Q
    H -->|"4xx không retry"| D["Thất bại/drop theo protocol"]
    A --> C["WAL cleanup khi đủ điều kiện"]
    W --> X["Restart: khôi phục từ WAL còn lại"]
    X --> R
~~~

Các điểm cơ bản:

- **Dữ liệu đang chờ trong RAM queue** không phải tất cả data pending; dữ liệu chưa được reader lấy vẫn có thể nằm ở WAL.
- **Sau restart**, các queues trong RAM biến mất và được thiết lập lại. WAL còn trên persistent disk mới là cơ sở phục hồi.
- **Gửi lại không bảo đảm vô hạn**, dù receiver trả 5xx recoverable.
- **Successful ACK** có semantics theo remote protocol/receiver; query availability ở backend có thể còn trễ.

### 4.3. Các loại khởi động lại

| Tình huống | WAL còn tồn tại? | Kỳ vọng |
| --- | --- | --- |
| Restart process trên cùng host, cùng data path | Thường có | Agent có thể replay và tiếp tục |
| Container restart, có volume bền vững gắn đúng path | Có nếu volume còn nguyên | Có thể tiếp tục từ WAL phù hợp |
| Pod bị reschedule sang node khác, PVC được gắn lại thành công | Có thể có | Phụ thuộc PVC, access mode, data integrity |
| Pod mới với `emptyDir` mới hoặc filesystem ephemeral đã mất | **Không** | Samples chưa gửi trước đó không thể tự replay |
| Data path đổi giữa hai phiên bản triển khai | Có dữ liệu ở path cũ nhưng Agent không đọc | Dễ tạo gap như mất volume |
| WAL bị truncate khi receiver outage dài | Chỉ còn segments mới | Các samples cũ mất nguồn resend |
| WAL corrupt, filesystem lỗi | Không chắc | Có thể fail startup/replay hoặc mất một đoạn |
| Killed đột ngột trong lúc ghi | WAL bảo vệ phần đã ghi bền vững | Không bảo đảm từng byte chưa được fsync đã tồn tại |

**Quy tắc:** “Pod Ready” không đồng nghĩa “đã gửi hết những mẫu trước restart”. Phải kiểm tra remote write progress, replay logs và dữ liệu thực ở receiver.

### 4.4. Clean shutdown và crash khác nhau

Khi tắt có kiểm soát, Prometheus cố flush dữ liệu pending theo chính sách shutdown/flush deadline. CLI có `--storage.remote.flush-deadline`, default hiện hành khoảng `1m`. Đây là **thời gian cho nỗ lực flush**, không phải cam kết receiver phải nhận hết backlog trong một phút.

Khi `SIGKILL`, OOM kill hoặc node mất điện, không có cơ hội shutdown sạch. WAL còn nguyên trên persistent disk giúp recovery, nhưng phải kiểm tra logs replay và trạng thái filesystem.

### 4.5. Sau restart có thể mất thêm thời gian để catch-up

Giả sử:

~~~text
Agent down: 5 phút
Ingest bình thường: 5.000 samples/s
Samples không scrape được trong 5 phút ≈ 1.500.000
~~~

**Không thể replay những samples chưa từng được scrape** trong khi Agent không chạy. WAL chỉ giúp gửi lại samples đã từng được Agent nhận/ghi trước khi down, không tạo lại metrics ứng dụng ở những mốc không thu thập.

Nếu receiver cũng down, sau khi Agent restart rồi receiver hồi phục, thời gian để remote write theo kịp tùy tốc độ gửi dư. Phân biệt rõ hai loại gap:

1. **Scrape gap:** Agent không chạy, không có samples mới để gửi.
2. **Transport gap:** Samples đã scrape nhưng còn chờ WAL/queue để gửi remote.

Hai tình huống có kế hoạch khôi phục khác nhau.

## 5. Theo dõi tài nguyên Agent: CPU, RAM, disk và network

Agent thường dùng ít tài nguyên hơn Prometheus server vì không xây query index và local TSDB blocks, nhưng vẫn có thể tiêu thụ **CPU, RAM và I/O đáng kể** khi scrape nhiều targets, labels có cardinality cao hoặc remote receiver chậm.

### 5.1. Phân chia nguồn tiêu thụ

| Tài nguyên | Thành phần gây tải | Dấu hiệu khi bất thường |
| --- | --- | --- |
| CPU | HTTP scrape, giải mã exposition, relabeling, WAL encoding, remote compression/serialization | CPU throttling, scrape kéo dài, send throughput giảm |
| RAM | Service discovery, active series labels, WAL reader caches, shard queues và Go runtime | RSS tăng, GC nhiều, OOMKilled |
| Disk | Agent WAL segments, checkpoints, temporary state | PVC gần đầy, lỗi ghi/replay, WAL tăng khi receiver chậm |
| Disk I/O | WAL append, checkpoint/truncation, replay sau restart | Latency đĩa tăng, startup lâu |
| Network inbound | HTTP scrape /metrics từ exporters | Body lớn, timeout, nhiều targets |
| Network outbound | Remote Write POST, TLS, retries, exemplars/histograms | Egress tăng, 429/5xx, timeouts |
| File descriptors | Scrape connections, remote HTTP connections, WAL files | Connection/file open errors |

Agent giảm overhead của Prometheus server nhưng **không loại bỏ chi phí do cardinality**. Nếu mỗi request có nhãn `order_id`, Agent vẫn phải nhận, giữ mapping labels/WAL, mã hóa và gửi mỗi series.

### 5.2. Theo dõi CPU process

Ở backend có thể query metrics của Agent sau khi nó tự scrape hoặc được một monitor khác thu thập:

~~~promql
rate(process_cpu_seconds_total{job="agent-self"}[5m])
~~~

Kết quả có đơn vị **CPU-seconds/second**, tức gần bằng số lõi CPU trung bình đang sử dụng trong khoảng. Chỉ dùng `job="agent-self"` nếu tên job đó thật trong cấu hình.

Một container bị CFS throttling có thể có metrics từ cAdvisor/kubelet:

~~~promql
rate(container_cpu_cfs_throttled_seconds_total{
  namespace="monitoring",
  container="prometheus-agent"
}[5m])
~~~

Metric này phụ thuộc kubelet/container runtime và phiên bản, có thể không được xuất ở một số môi trường. Đây là **seconds throttled per second**, không trực tiếp là % request throttled; để tính tỷ lệ chu kỳ throttled, kiểm tra thêm counters periods tương ứng.

### 5.3. Theo dõi RAM process và Go heap

~~~promql
process_resident_memory_bytes{job="agent-self"}
~~~

~~~promql
go_memstats_heap_alloc_bytes{job="agent-self"}
~~~

~~~promql
go_goroutines{job="agent-self"}
~~~

- **Resident memory** gần sát RSS tiến trình, phù hợp để so với container memory limit.
- **Heap alloc** phản ánh đối tượng heap Go đang dùng, không bằng toàn bộ RSS.
- **Goroutines** tăng có thể do số connections, shards hoặc code paths; không tự kết luận leak.

Trong Kubernetes, kiểm tra `container_memory_working_set_bytes` và trạng thái OOMKilled của Pod từ hệ thống thu thập cAdvisor/kube-state-metrics. Nếu metrics tiến trình ở Agent bị gửi qua chính receiver đang down, cần xem trực tiếp `/metrics` và số liệu Pod/node độc lập.

### 5.4. Theo dõi disk của Agent WAL

Không thể bảo vệ Agent chỉ bằng setting `--storage.tsdb.retention.time` của server. Cần theo dõi **volume thực tế chứa `--storage.agent.path`**.

Ví dụ lệnh **chỉ đọc** trên một máy được cấp quyền:

~~~bash
du -sh /var/lib/prometheus-agent
df -h /var/lib/prometheus-agent
~~~

Trong Kubernetes, nếu dùng PVC có kubelet volume metrics, có thể quan sát:

~~~promql
kubelet_volume_stats_used_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
~~~

~~~promql
kubelet_volume_stats_available_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
~~~

Tên nhãn/metric phải được xác minh từ kubelet/CSI đang chạy. Một số CSI drivers không xuất đầy đủ volume stats; khi đó dùng node filesystem/PVC telemetry khác hoặc kiểm tra thủ công đã được phê duyệt.

**Không dùng** `container_fs_usage_bytes` như số liệu chắc chắn của một PVC gắn ngoài: metric container filesystem có thể chủ yếu phản ánh writable container layer, không phải đúng volume WAL.

### 5.5. Tính tỷ lệ sử dụng volume

Khi metrics của cùng PVC có cả `used` và `available`:

~~~promql
100 *
kubelet_volume_stats_used_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
/
(
  kubelet_volume_stats_used_bytes{
    persistentvolumeclaim="prometheus-agent-wal"
  }
  +
  kubelet_volume_stats_available_bytes{
    persistentvolumeclaim="prometheus-agent-wal"
  }
)
~~~

Đây là tỷ lệ dùng trên phần `used + available` được báo cáo; không phải lúc nào trùng 100% filesystem tổng khi có reserved blocks hoặc dữ liệu khác. Nếu hai metrics có labels khác, phải sửa vector matching, không chuyển kết quả rỗng thành 0%.

### 5.6. Chi phí network và retry

Khi receiver chậm, Agent có thể tăng outbound requests, compression và TLS retries. Network egress có thể quan sát từ Pod/container metrics nếu hệ thống xuất:

~~~promql
rate(container_network_transmit_bytes_total{
  namespace="monitoring"
}[5m])
~~~

Lọc thêm Pod/cluster/replica phù hợp, bởi query quá rộng có thể đếm cả containers khác hoặc trùng các network interfaces. Cân nhắc remote bytes sent metric nếu phiên bản Prometheus xuất.

Tăng CPU hoặc bandwidth khi receiver vừa hồi phục có thể là **backlog catch-up**, không nhất thiết bug. Cần xem đó là throughput thành công hay chỉ retry storm.

## 6. Chỉ số nội bộ dành riêng cho Agent WAL

Prometheus Agent Mode có các metrics khác với TSDB server. Mã nguồn Agent hiện hành đặt các tên như sau; kiểm tra `/metrics` của binary thực trước khi đưa vào rules.

| Metric | Kiểu | Nội dung cần theo dõi |
| --- | --- | --- |
| `prometheus_agent_active_series` | Gauge | Số series Agent đang quản lý trong WAL storage |
| `prometheus_agent_deleted_series` | Gauge | Series đang chờ được xóa khỏi state/WAL |
| `prometheus_agent_samples_appended_total` | Counter vector, label `type` | Tổng mẫu append vào Agent WAL storage theo sample type |
| `prometheus_agent_exemplars_appended_total` | Counter | Exemplars được append |
| `prometheus_agent_out_of_order_samples_total` | Counter | Lần cố append sample out-of-order không thành công |
| `prometheus_agent_data_replay_duration_seconds` | Gauge | Thời gian replay data trên đĩa khi Agent mở lại |
| `prometheus_agent_truncate_duration_seconds` | Summary | Thời gian WAL truncation |
| `prometheus_agent_corruptions_total` | Counter | Sự cố WAL corruption được phát hiện |
| `prometheus_agent_checkpoint_creations_total` | Counter | Số lần thử tạo checkpoint |
| `prometheus_agent_checkpoint_creations_failed_total` | Counter | Lần tạo checkpoint lỗi |
| `prometheus_agent_checkpoint_deletions_total` | Counter | Lần thử xóa checkpoint |
| `prometheus_agent_checkpoint_deletions_failed_total` | Counter | Lần xóa checkpoint lỗi |

### 6.1. Series đang theo dõi

~~~promql
prometheus_agent_active_series
~~~

Giá trị lớn/tăng mạnh sau rollout có thể do:

- Thêm rất nhiều targets.
- Histogram buckets/dimensions quá nhiều.
- Labels động như `uri="/orders/123"`, `request_id`.
- Pod/instance labels thay đổi gây churn.
- Metrics mới từ exporter hoặc duplicated discovery.

Đây là **active series của Agent WAL storage**, không phải `prometheus_tsdb_head_series` của server. Không cộng hai metrics rồi so sánh như một đại lượng giống nhau.

### 6.2. Tốc độ append vào Agent

Vì counter có label `type`, một truy vấn tổng hợp:

~~~promql
sum by(instance) (
  rate(prometheus_agent_samples_appended_total[5m])
)
~~~

Đơn vị **samples/s**, tổng theo types được xuất, nhưng tên/semantics của từng type cần kiểm tra. Nếu cùng Agent được monitor bởi nhiều systems, phải tránh cộng đúp.

Để xem theo type:

~~~promql
sum by(instance,type) (
  rate(prometheus_agent_samples_appended_total[5m])
)
~~~

Nếu có native histogram samples, không suy một histogram sample bằng một classic bucket series. Hai kiểu lưu có chi phí khác nhau, cả phía sender lẫn receiver.

### 6.3. Replay sau restart

~~~promql
prometheus_agent_data_replay_duration_seconds
~~~

Gauge này là thời lượng replay dữ liệu trên đĩa ở lần mở gần nhất, **không phải số giây Agent đã down** hay độ trễ remote write hiện tại.

Nếu từ khoảng vài giây tăng lên hàng phút sau khi nâng cấp/receiver outage, kiểm tra:

- WAL segments/checkpoints còn nhiều.
- Disk IOPS và PVC latency.
- CPU limit/throttling.
- Churn/series label sets và WAL volume lớn.
- Logs có lỗi replay/CRC/record format.
- Agent có đang chạy đúng phiên bản/schema để đọc WAL hiện có không.

Không gắn alert `rate()` lên gauge replay duration để gọi là latency per second.

### 6.4. WAL corruption và checkpoint failures

~~~promql
increase(prometheus_agent_corruptions_total[1h])
~~~

~~~promql
increase(prometheus_agent_checkpoint_creations_failed_total[1h])
~~~

~~~promql
increase(prometheus_agent_checkpoint_deletions_failed_total[1h])
~~~

Những counter này nếu tăng cần xem logs/filesystem và bản sao volume. **Không tự sửa WAL binary hoặc xóa checkpoint** khi Agent đang ghi.

### 6.5. WAL truncation duration

~~~promql
prometheus_agent_truncate_duration_seconds
~~~

Đây là **summary**, nên tên đầy đủ thường có các series như `_sum`, `_count`. Có thể tính trung bình thời lượng một lần truncate trong cửa sổ khi đủ dữ liệu:

~~~promql
rate(prometheus_agent_truncate_duration_seconds_sum[1h])
/
rate(prometheus_agent_truncate_duration_seconds_count[1h])
~~~

Với tần suất truncate thấp, cửa sổ một giờ có thể thiếu sự kiện và mẫu trả trống/NaN. Không diễn giải đó là số không, và tránh dùng summary quantile labels để aggregate across replicas.

### 6.6. Không nhầm Agent metrics với server metrics

| Trên Agent | Trên server mode |
| --- | --- |
| `prometheus_agent_active_series` | `prometheus_tsdb_head_series` |
| `prometheus_agent_samples_appended_total` | `prometheus_tsdb_head_samples_appended_total`, nếu bản server xuất |
| Agent WAL path và checkpoint stats | TSDB Head/WAL/blocks metrics của server |
| Không local PromQL engine | Có local PromQL engine |

Nếu dashboard import dành cho Prometheus server dùng `prometheus_tsdb_head_series` mà Agent không xuất metric đó, kết quả **No data không đồng nghĩa Agent có 0 series**. Cần đổi dashboard theo Agent Mode.

## 7. Theo dõi hàng đợi remote write và dữ liệu chưa gửi

### 7.1. Những chỉ số quan trọng

| Metric | Câu hỏi vận hành |
| --- | --- |
| `prometheus_remote_storage_samples_pending` | Có bao nhiêu samples đang nằm trong memory shard queues? |
| `prometheus_remote_storage_samples_total` | Đã gửi thành công bao nhiêu samples float? |
| `prometheus_remote_storage_samples_retried_total` | Bao nhiêu samples bị retry do lỗi recoverable? |
| `prometheus_remote_storage_samples_failed_total` | Bao nhiêu samples bị fail không được retry? |
| `prometheus_remote_storage_samples_dropped_total` | Bao nhiêu samples bị drop theo reason/policy? |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Mốc dữ liệu mới nhất đã gửi thành công? |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Timestamp samples mới nhất đã enqueue? |
| `prometheus_remote_storage_shards` | Có bao nhiêu shards đang hoạt động? |
| `prometheus_remote_storage_shards_desired` | Agent muốn dùng bao nhiêu shards? |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Batch mất bao lâu để gửi? |

**Tên/labels phụ thuộc phiên bản.** Hãy kiểm tra `/metrics` Agent, đặc biệt khi sử dụng native histograms/exemplars/remote write v2 vì có counters riêng và schema khác. Một PromQL vector rỗng có thể nghĩa là metric không tồn tại, không phải giá trị 0.

### 7.2. Pending

~~~promql
prometheus_remote_storage_samples_pending
~~~

Khi có nhiều remote endpoints, nhóm theo nhãn thực. Nếu metric có label `remote_name`:

~~~promql
sum by(remote_name) (
  prometheus_remote_storage_samples_pending
)
~~~

Không cộng tất cả replicas vào một hàng rồi đánh mất endpoint đang hỏng. Đặc biệt, **pending chỉ đếm các samples đã được đưa vào shard queues**, không đếm toàn bộ WAL chưa đọc.

### 7.3. Retry, failed và dropped samples

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
~~~

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_failed_total[5m])
)
~~~

~~~promql
sum by(remote_name,reason) (
  increase(prometheus_remote_storage_samples_dropped_total[1h])
)
~~~

- Retries thường tăng với HTTP 5xx, timeouts/network failures.
- Nonrecoverable failures có thể do 400/401/403/404/413.
- Drops có thể do write relabel, sample age limit hoặc nguyên nhân khác theo implementation.

Không nói “không có retry là dữ liệu đủ”. Có thể samples đã bị drop/failed trước khi retry, hoặc sender chưa tới được bước gửi.

### 7.4. Sent throughput

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_total[5m])
)
~~~

Đơn vị samples/s theo counter gửi thành công ở remote write. Với native histogram/exemplars, cân nhắc **các metric types riêng** để biết tổng chất lượng dữ liệu thực được truyền.

Muốn biết có bắt kịp không, so sent throughput với Agent samples appended/s ở cùng phạm vi endpoint (và sau filtering). Không trừ hai vector có label sets khác nhau rồi suy rằng rỗng là chênh lệch 0.

### 7.5. Timestamp lag

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Kết quả đơn vị **giây** kể từ timestamp mới nhất đã gửi thành công. Nhưng nếu không có sample mới ở input, giá trị tăng không có nghĩa receiver lỗi. Ngoài ra cần kiểm tra gauge mới khởi tạo, clock skew và timestamps từ exporter.

Một phép đo khác:

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Mốc enqueue cao nhất có thể đứng yên khi shard queue đầy khiến WAL reader bị chặn. Vì vậy **enqueue–sent lag có thể đánh giá thấp WAL backlog**. Quan sát thêm source append rate, WAL reader logs/metrics và timestamp của dữ liệu remote khi xử lý incident.

### 7.6. Shard concurrency và bộ nhớ

~~~promql
prometheus_remote_storage_shards
~~~

~~~promql
prometheus_remote_storage_shards_desired
~~~

Khi desired chạm max shards nhưng receiver 429/5xx do quá tải, tăng `max_shards` thường **làm tình trạng tệ hơn**. Mỗi shard cần queue buffer và resources; RAM tăng gần theo:

~~~text
number_of_shards × (capacity + max_samples_per_send)
~~~

Đây là số lượng phần tử/buffer tương đối, **không phải bytes RAM**. Còn series label cache, protocol objects, Go heap và một số chi phí của histogram/exemplar samples.

### 7.7. Backpressure trên WAL reader

Khi một shard đầy, remote write reader có thể phải **ngừng đọc WAL vào các shards khác**. Sau đó:

- Local Agent vẫn có thể tiếp tục scrape/append WAL.
- Memory queue pending có thể chạm trần và không tăng nữa.
- WAL backlog tiếp tục dài hơn mốc mà reader đã đọc.
- Receiver hồi phục thì sender cần thời gian dài để catch-up.
- Outage quá dài có thể vượt giới hạn giữ samples và gây mất khả năng replay.

**Chìa khóa:** `samples_pending` **không phải tổng số samples chờ gửi từ WAL**. Cần timestamp lag, ingest rate, receiver capacity và WAL retention.

## 8. Giới hạn dữ liệu chờ gửi và RPO sau restart

### 8.1. Vì sao không nên nói Agent có WAL buffer vô hạn?

Tài liệu Prometheus **Agent Mode** mô tả khoảng **hai giờ buffering** như giới hạn thực hành của WAL-based remote write trong thiết kế đã được trình bày. Tài liệu **Remote Write Tuning** cũng cảnh báo receiver down quá lâu sẽ dẫn đến WAL compaction/truncation và mất samples không gửi được.

Trong khi đó, tài liệu **CLI Prometheus hiện hành** có các flags Agent chuyên biệt:

~~~text
--storage.agent.retention.min-time   default: 5m
--storage.agent.retention.max-time   default: 4h
~~~

Hai tham số quy định tuổi tối thiểu/tối đa trước khi samples được phép/bị buộc xóa **khi WAL truncation xảy ra**. Chúng không đồng nghĩa “sau 4 giờ sẽ tự gửi lại 100% samples”.

Đọc đúng sự khác biệt:

- **Khoảng hai giờ** trong các trang hướng dẫn Agent/remote write là **cảnh báo giới hạn khôi phục thực hành** và giá trị bảo thủ khi vận hành.
- **4h max-time trên CLI hiện hành** là **ngưỡng tuổi tối đa của Agent WAL trong quá trình truncation**, không phải RPO được bảo đảm.
- **5m min-time** là ngưỡng trước khi dữ liệu được cân nhắc xóa, không phải số phút tối đa sender có thể giữ dữ liệu.
- Không thể bảo đảm sample recoverable chỉ dựa trên một flag nếu receiver đã từ chối 4xx, sample bị lọc/drop, Agent mất volume hoặc WAL hỏng.
- Giá trị **thực tế phải kiểm chứng với chính Prometheus version, startup flags, workload và restart/outage test**.

Khi thiết kế cảnh báo, nên chọn ngưỡng bảo thủ đủ sớm để on-call can thiệp, thay vì chờ tới 2h hoặc 4h rồi hy vọng không mất data.

### 8.2. Trường hợp restart ngắn, WAL bền vững

~~~text
10:00  Agent scrape và append vào Agent WAL
10:01  Remote receiver chậm; Agent còn pending
10:03  Agent được dừng/restart
10:04  Agent mới mở đúng Agent WAL path
10:04+ WAL/state replay, remote queue khởi tạo lại
10:05+ Agent scrape tiếp và gửi dữ liệu còn có thể đọc
10:??  Backlog giảm nếu receiver đủ throughput
~~~

Đây là **mô hình kỳ vọng**, không cam kết gửi thành công từng sample nếu phát sinh 4xx/drop/WAL truncation hoặc file chưa được ghi bền vững trước crash.

Dữ liệu không được scrape trong giai đoạn Agent dừng 10:03–10:04 **không có trong WAL**, vì vậy restart/replay cũng không thể tái tạo những mẫu không tồn tại.

### 8.3. Trường hợp dùng ephemeral storage

~~~text
10:00 Agent A nhận 500.000 samples chưa gửi
10:03 Pod/host bị hủy, ephemeral WAL bị xóa
10:04 Agent B khởi chạy với data-agent/ rỗng
10:05 Agent B scrape và gửi mẫu mới
~~~

Các samples đã có ở **WAL bị xóa** không thể tự phục hồi chỉ nhờ receiver khỏe lại. Pod Ready, CPU ổn định và sent rate tăng sau restart cũng không xác nhận lịch sử đã được gửi đủ.

### 8.4. Trường hợp receiver down quá lâu

Ngay cả khi WAL path persistent, nếu dữ liệu chưa gửi đã bị WAL truncation loại hoặc vượt `sample_age_limit`, Agent không có persisted historical TSDB blocks để query/backfill như server mode.

Nếu tổ chức yêu cầu RPO bằng 0 cho các outage nhiều giờ/ngày, cần kiến trúc buffering/HA/replay/backfill phù hợp sản phẩm, không chỉ chọn Agent và tăng `capacity`.

### 8.5. Các loại mất dữ liệu khác nhau

| Loại gap | Nguyên nhân | Có tự replay qua Agent WAL không? |
| --- | --- | --- |
| Agent ngừng scrape khi process down | Không có samples được thu thập | **Không**, vì chưa tồn tại |
| Scrape timeout/target down | Target không được ingest thành công | Không có dữ liệu scrape hợp lệ để gửi |
| Receiver 503 ngắn | Samples còn trong WAL/queue | **Có thể**, nếu retry và WAL còn |
| WAL trên ephemeral path mất khi restart | Chưa gửi mà mất file | **Không** |
| WAL được truncate sau outage dài | Mẫu cũ không còn trong WAL | **Không** |
| HTTP 400/401/403 nonretry | Batches bị từ chối/loại | Thường **không** tự retry |
| `write_relabel_configs` drop | Policy chủ động loại | Không, đúng theo policy |
| `sample_age_limit` drop | Sample vượt tuổi quy định | Không |
| Receiver đã nhận nhưng query còn lag | Backend index/query trễ | Chưa chắc mất; kiểm tra receiver |

## 9. Sizing: lưu lượng, bộ đệm, WAL disk và catch-up

### 9.1. Tốc độ samples thu thập

Giả sử Agent scrape:

~~~text
Số series xuất sample đều: 120.000
Scrape interval: 15 giây
Incoming sample rate ≈ 120.000 / 15 = 8.000 samples/s
~~~

Đây là **ước lượng**, vì sample types, scrape errors, skipped metrics, target churn và scrape intervals khác nhau có thể thay đổi kết quả. Tốc độ thực nên đo:

~~~promql
sum(rate(prometheus_agent_samples_appended_total[5m]))
~~~

nếu Agent có metric này và đã được monitor phù hợp.

### 9.2. Backlog khi remote ngừng nhận

Nếu receiver down 20 phút:

~~~text
R_in = 8.000 samples/s
T = 20 × 60 = 1.200s
Backlog logic ≈ 8.000 × 1.200
              = 9.600.000 samples
~~~

Số này **không phải** giá trị trực tiếp của `prometheus_remote_storage_samples_pending`. Pending giới hạn ở shard queues; backlog còn ở WAL chưa được đọc có thể nhiều hơn.

### 9.3. Tính tốc độ cần để đuổi kịp

Nếu sau khi receiver hồi phục:

~~~text
R_out thành công = 12.000 samples/s
Samples mới vẫn đến = 8.000 samples/s
Throughput dư = 4.000 samples/s

T_catch_up ≈ 9.600.000 / 4.000
           = 2.400s ≈ 40 phút
~~~

Một outage 20 phút có thể cần **40 phút sau đó** để remote query theo kịp. Nếu `R_out <= R_in`, backlog không thể giảm về 0 trong điều kiện đó.

Đây là phép tính logic; thực tế phải tính cả 429/5xx, retries, GC, remote quota, histograms, cache, network và WAL samples có thể đã hết hạn.

### 9.4. Sizing WAL disk bằng số liệu đo

Không dùng một hệ số bytes/sample cố định cho tất cả workloads. Native histograms, labels/churn, WAL compression và checkpointing làm kích thước khác nhau. Cách tốt hơn:

1. Đo disk của WAL và tốc độ tăng khi receiver khỏe trong môi trường thử nghiệm.
2. Đo WAL bytes growth khi receiver tạm ngừng nhận trong lab.
3. Lấy tốc độ bytes/s quan sát được làm đầu vào sizing.
4. Cộng headroom cho checkpoints, WAL truncation và các biến động workload.
5. Thử khả năng PVC phục hồi sau Pod restart/reschedule.

Ví dụ minh họa:

~~~text
WAL disk growth khi receiver down: 500 KiB/s (đo giả định)
Outage 30 phút = 1.800s
Tăng WAL ≈ 500 × 1.800 KiB
         = 900.000 KiB ≈ 879 MiB
~~~

Con số 500 KiB/s **không phải tham số mặc định** của Prometheus. Một Agent high-cardinality có thể cao hơn rất nhiều. Hãy dùng phép đo thật để quyết định PVC capacity.

### 9.5. Memory của remote shards

Công thức ước tính tương đối:

~~~text
Queue buffer units ≈ number_of_shards ×
                     (capacity + max_samples_per_send)
~~~

Ví dụ:

~~~text
shards=20
capacity=10.000
max_samples_per_send=2.000
buffer units≈20 × 12.000 = 240.000
~~~

Đây **không phải 240.000 bytes RAM**. Agent còn cache series references/labels; cardinality và churn có thể khiến RSS tăng nhiều hơn dự kiến. Nếu tăng `capacity` hoặc `max_samples_per_send`, cân nhắc `max_shards` cùng memory limits.

### 9.6. Capacity không đồng nghĩa throughput

Một queue có `capacity=100.000` và receiver down hoàn toàn vẫn không thể gửi mẫu nào. Capacity lớn chỉ cho phép reader enqueue lâu hơn trước khi chặn, đổi lấy RAM lớn hơn. Khi receiver hồi phục, bottleneck còn là CPU/network/remote quota và batch latency.

## 10. Kubernetes: lưu WAL bền vững qua Pod restart

### 10.1. Rủi ro lớn nhất là mount sai path

Trên Kubernetes, container writable layer và nhiều dạng `emptyDir` là **ephemeral** theo vòng đời Pod. Nếu muốn phục hồi samples đã scrape nhưng chưa gửi qua Pod recreation/reschedule, WAL phải ở nơi vẫn tồn tại và gắn đúng sau khi Pod mới được tạo.

Một PVC thường phù hợp nếu storage class, access mode, filesystem và khả năng attach/detach đáp ứng yêu cầu. Không bảo đảm PVC tự đồng nghĩa zero data loss: volume có thể mất, hỏng hoặc bị mount sai, và WAL còn bị giới hạn bởi retention/truncation.

### 10.2. StatefulSet mẫu với volumeClaimTemplates

Ví dụ **rút gọn để học**, ConfigMap `prometheus-agent-config` phải được tạo riêng trong lab, mỗi Pod có file config đúng đường dẫn:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: prometheus-agent
  namespace: monitoring
spec:
  serviceName: prometheus-agent
  replicas: 1
  selector:
    matchLabels:
      app: prometheus-agent
  template:
    metadata:
      labels:
        app: prometheus-agent
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: prometheus
          image: quay.io/prometheus/prometheus:v3.7.0
          args:
            - --agent
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.agent.path=/var/lib/prometheus-agent
            - --web.listen-address=0.0.0.0:9095
          ports:
            - name: http
              containerPort: 9095
          startupProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
            failureThreshold: 18
          readinessProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: agent-wal
              mountPath: /var/lib/prometheus-agent
      volumes:
        - name: config
          configMap:
            name: prometheus-agent-config
  volumeClaimTemplates:
    - metadata:
        name: agent-wal
      spec:
        accessModes: [ReadWriteOnce]
        resources:
          requests:
            storage: 20Gi
~~~

**Quan trọng:** phiên bản image và 20Gi chỉ là ví dụ, cần chọn theo chính sách phiên bản/storage thực. Cần cả Service headless phù hợp `serviceName`, ConfigMap, RBAC/ServiceAccount nếu dùng Kubernetes discovery, securityContext/volume permissions, network policy và resource requests/limits. Không triển khai manifest này nguyên xi lên production.

### 10.3. Những gì cấu hình trên hướng tới

- `replicas: 1`: một Agent instance dùng một WAL path cho StatefulSet ordinal đó. Không cho hai processes ghi cùng thư mục Agent WAL.
- `volumeClaimTemplates`: lưu WAL ở PVC tương ứng Pod ordinal, giúp Pod mới có thể gắn lại cùng volume.
- `mountPath` khớp **chính xác** `--storage.agent.path`.
- `terminationGracePeriodSeconds` đủ thời gian cho clean shutdown/flush trong những điều kiện thông thường; **không phải cam kết backlog được xả hết**.
- `startupProbe` có thể cho phép Agent khởi động lâu hơn khi replay WAL; phải căn ngưỡng theo dữ liệu thực.
- `readinessProbe` xác minh Agent HTTP readiness, không xác minh receiver đã nhận hết backlog.

### 10.4. Không biến readiness thành “remote backlog bằng 0”

Nếu đặt readiness false cho tới khi remote backlog bằng 0, một outage remote kéo dài có thể làm Pod bị coi Unready dù Agent vẫn scrape và ghi WAL tốt. Tùy hệ thống có thể dẫn đến luồng điều phối xấu hơn hoặc che khả năng kiểm tra Agent.

Nên tách hai khái niệm:

- **Agent ready để scrape và nhận config**: lifecycle/readiness địa phương.
- **Remote delivery healthy**: lag/failure/dropped/receiver-side metric và RPO.

### 10.5. Bảo mật và quyền truy cập

- WAL volume có thể chứa metadata/labels nhạy cảm; hạn chế quyền truy cập, backup và log exposure.
- Remote write credentials cần Secrets/external secret manager, không commit token thật vào ConfigMap.
- Giới hạn egress tới receiver bằng network policy phù hợp; bảo vệ TLS/CA/mTLS.
- Một Agent chỉ được mount data path mà nó sở hữu, không cho nhiều writers dùng chung.
- Kiểm tra container securityContext/UID/GID đủ quyền ghi lên PVC mà không cấp privilege quá mức.
- Nếu PVC backing là network filesystem, xác minh semantics và vendor support cho Agent WAL; tránh suy rằng bất kỳ RWX mount đều an toàn.

## 11. Quy trình restart an toàn và xác minh phục hồi

### Bước 1 — Xác định phạm vi trước thao tác

Ghi:

~~~text
Agent cluster/replica:
Remote endpoint/name/tenant:
Prometheus binary version:
--storage.agent.path:
PVC/host volume:
Restart reason:
Last successful send timestamp:
Current pending/retry/failed counters:
Receiver health:
Time of last successful scrape:
~~~

Đối chiếu remote endpoint đang khỏe hay đang down. Nếu receiver down dài và backlog có nguy cơ mất, không nên restart tùy tiện chỉ để “chữa lag”.

### Bước 2 — Kiểm tra config và lưu trữ

Trước rollout, từ môi trường được phép:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Chỉ đọc disk:

~~~bash
df -h /var/lib/prometheus-agent
du -sh /var/lib/prometheus-agent
~~~

Kiểm tra PVC/PV binding, mount permissions, disk headroom, access mode và Pod scheduling. Không thay đổi WAL path giữa hai versions nếu không có quy trình migration được hỗ trợ.

### Bước 3 — Chụp baseline metrics

Ví dụ một lệnh đọc trực tiếp từ Agent ở port 9095:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:9095/-/ready
curl --fail --silent --show-error http://127.0.0.1:9095/metrics
~~~

Lệnh `localhost` chỉ đúng khi chạy trong cùng host/network namespace có Agent lắng nghe. Từ laptop hoặc Pod khác phải dùng Service/port-forward được cho phép.

Ghi series count, samples appended/s, pending, highest sent timestamp, retries, failed/dropped, disk và CPU/RSS trước thao tác.

### Bước 4 — Dừng có kiểm soát

Dùng cơ chế rolling restart/redeploy được tổ chức cho phép. Đảm bảo không tạo **hai Agent cùng ghi một WAL path** trong quá trình chuyển tiếp. Khi có shutdown, `--storage.remote.flush-deadline` quy định thời hạn cố flush; đừng coi một phút là đủ cho backlog nhiều triệu samples.

Không gửi SIGKILL như lựa chọn đầu tiên nếu có thể dừng sạch. Tuy nhiên dù shutdown sạch vẫn cần kiểm tra receiver progress sau restart.

### Bước 5 — Kiểm tra khởi động lại

Quan sát:

- Agent process/POD Running, readiness.
- Config reload hoặc config parse thành công.
- Logs đọc WAL/checkpoints không có corruption.
- `prometheus_agent_data_replay_duration_seconds`.
- `prometheus_agent_corruptions_total` và checkpoint failures.
- Volume mount/path đúng và WAL không rỗng ngoài dự kiến.
- Service discovery/Targets có các endpoints cần thiết.

Nếu Agent không khởi động do WAL corruption hoặc permission, **không xóa toàn bộ WAL như hành động mặc định**. Ưu tiên snapshot/backup có kiểm soát, kiểm tra logs và runbook khôi phục.

### Bước 6 — Chờ truyền bù và kiểm chứng

Sau startup, theo dõi:

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Nếu remote receiver đang khỏe, sent timestamp phải dần bắt kịp new samples. Quan sát log HTTP errors, WAL progress và CPU/memory khi catching up.

Nếu metrics trên chỉ được gửi qua chính remote endpoint lỗi, dùng Agent `/metrics` trực tiếp hoặc đường monitor độc lập; không dựa vào dashboard remote đang mất dữ liệu.

### Bước 7 — Đối soát khoảng restart

Truy vấn backend trung tâm trên cùng metric/labels ở khoảng:

~~~text
15 phút trước restart
Trong thời gian Agent down
30–60 phút sau restart
Sau khi queue bắt kịp
~~~

Mục tiêu là phân biệt:

- **Scrape gap** khi Agent không chạy.
- **Transmission lag** (samples vẫn đến sau đó với timestamp lịch sử).
- **Data loss** nếu WAL mất/hết hạn hoặc receiver từ chối.

Không chốt “recovery=PASS” chỉ vì Pod Ready, pending thấp hoặc có vài series mới. Cần đối chiếu **dữ liệu remote thực** và trạng thái alerting/SLI.

## 12. Alerting và dashboard khi chính Agent không thể chạy PromQL

Agent Mode **không đánh giá recording/alerting rules**. Các PromQL rule dưới đây chỉ nên đặt tại **Prometheus server/backend trung tâm có khả năng query/rule evaluation**, hoặc một hệ thống quan sát độc lập đã scrape Agent `/metrics`.

### 12.1. Cảnh báo remote write ngừng tiến khi vẫn có mẫu mới

Một ví dụ minh họa:

~~~yaml
groups:
  - name: agent-forwarding
    rules:
      - alert: AgentRemoteWriteStalled
        expr: |
          (
            time() -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds
            > 600
          )
          and on(job, instance)
          (
            sum by(job, instance) (
              rate(prometheus_agent_samples_appended_total[5m])
            ) > 0
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Agent remote write không theo kịp dữ liệu mới"
          description: "Kiểm tra receiver, WAL, shards và volume."
~~~

Giải thích:

- `time() - highest_sent_timestamp` đo tuổi của mốc sample gửi thành công gần nhất.
- Điều kiện appended rate dương tránh cảnh báo khi một Agent không có mẫu mới do workload im lặng.
- `and on(job,instance)` cần labels thực ở hai metrics đồng nhất; nếu data source đã relabel các series khác nhau, **phải điều chỉnh**.
- Giá trị lag 600s và `for: 5m` chỉ là ví dụ; theo dõi RPO và tài nguyên để đặt ngưỡng.

**Cảnh báo này không hoàn chỉnh** nếu remote backend đang down và chính các metrics Agent cũng không đến được backend. Khi đó rule có thể không còn input, tạo **No data** thay vì firing. Cần một đường monitoring độc lập/agent health từ ngoài.

### 12.2. Không-retry failure

~~~yaml
- alert: AgentRemoteWriteNonRecoverableSamples
  expr: |
    increase(prometheus_remote_storage_samples_failed_total[10m]) > 0
  for: 1m
  labels:
    severity: critical
  annotations:
    summary: "Remote write đã gặp samples không retry"
~~~

Trường `failed_total` và cách đếm theo sample type có thể thay đổi theo phiên bản. Nếu dùng native histograms/exemplars, bổ sung các counters đúng loại.

### 12.3. WAL corruption hoặc checkpoint failures

~~~yaml
- alert: AgentWALCorruption
  expr: |
    increase(prometheus_agent_corruptions_total[1h]) > 0
  for: 0m
  labels:
    severity: critical
  annotations:
    summary: "Agent WAL phát hiện corruption"
~~~

Cần đối chiếu với logs và filesystem. Không tự xóa WAL khi alert này firing.

### 12.4. Agent có restart không?

Nếu process metrics được scrape và gửi đủ:

~~~promql
changes(process_start_time_seconds{job="agent-self"}[30m]) > 0
~~~

Biểu thức có thể xác định thời điểm process start timestamp đổi **trong dữ liệu được quan sát**, không thể nhìn thấy restart nếu cả đầu vào monitoring mất trong suốt giai đoạn. Đối chiếu Kubernetes restart count, Pod events, image rollout history và Agent logs.

### 12.5. PVC disk free thấp

Nếu kubelet export capacity và available:

~~~promql
100 *
kubelet_volume_stats_available_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
/
kubelet_volume_stats_capacity_bytes{
  persistentvolumeclaim="prometheus-agent-wal"
}
< 15
~~~

Đơn vị **% dung lượng trống**. Đây là ví dụ dùng 15% để cảnh báo sớm; nên xác định theo tốc độ WAL growth, headroom, thời gian can thiệp và filesystem thực. Query có thể No data nếu CSI không xuất volume stats.

### 12.6. Nhóm dashboard cần thiết

| Nhóm panel | Metrics / nguồn | Điều cần xem |
| --- | --- | --- |
| CPU | `process_cpu_seconds_total`, container CPU/throttling | CPU bão hòa có làm scrape/send chậm không? |
| Memory | RSS, Go heap, container working set, OOM events | Memory queue/cache có vượt limits không? |
| Active series | `prometheus_agent_active_series` | Cardinality và churn có tăng? |
| Append rate | `prometheus_agent_samples_appended_total` | Có còn thu metrics đều? |
| WAL health | Replay duration, corruption/checkpoints, disk/PVC | Restart có đọc được WAL và disk còn chỗ không? |
| Queue pressure | Pending, shards, desired shards, retries | Sender bị nghẽn hay receiver quá tải? |
| Delivery progress | Highest sent timestamp, throughput, failed/dropped | Có nguy cơ mất dữ liệu không? |
| Receiver health | 429/5xx, ingestion delay, tenant quota | Receiver có đủ capacity để catch-up? |
| Completeness | Query SLI ở receiver, expected targets | Có lỗ dữ liệu do Agent down hoặc WAL expiry? |

**Lưu ý vận hành:** bảng dashboard phải có ít nhất một đường dữ liệu không phụ thuộc chính remote receiver đang được quan sát. Một trang monitor chỉ dựa vào các metrics được đẩy qua receiver bị lỗi có nguy cơ mất khả năng quan sát khi incident.

## 13. Troubleshooting: xác định đúng lỗi ở Agent, WAL hay receiver

| Triệu chứng | Nguyên nhân khả dĩ | Cách khoanh vùng |
| --- | --- | --- |
| Pod Ready nhưng Grafana remote No data | Queue chưa catch-up, auth, tenant hoặc labels sai | Kiểm tra remote timestamp, failed/dropped và receiver |
| Agent `/metrics` trả data, remote không thấy | Remote write nghẽn hoặc đang lọc samples | Kiểm tra `remote_write`, retries, auth, write relabel |
| CPU tăng khi receiver phục hồi | Catch-up/compression và nhiều shards | Đo sent throughput so với appended rate |
| RSS tăng dần theo rollout | Series churn, labels cache, nhiều queues | Xem active series, Go heap, shards |
| OOMKilled sau tăng capacity | Memory queues/batches/cache vượt limit | Hạ tuning hoặc cấp memory có cơ sở |
| PVC/WAL disk gần đầy | Remote outage, append cao, cleanup chậm | Xem disk growth, WAL flags và receiver status |
| Startup lâu sau restart | WAL replay lớn, disk I/O chậm hoặc lỗi | Replay duration, logs, PVC metrics |
| Replay duration cao nhưng remote đã khỏe | WAL nhiều, CPU/I/O hoặc labels churn | Theo dõi startup phase rồi sent lag |
| WAL corruption metrics tăng | Corrupt records, disk/FS lỗi | Giữ bằng chứng, snapshot/read-only copy, runbook |
| Không thấy WAL cũ sau restart | Path đổi hoặc ephemeral volume bị mất | So flags, mounts, PVC/PV ID |
| `prometheus_agent_active_series` rỗng trên dashboard server | Đang dùng metric không đúng source hoặc remote down | Đọc Agent `/metrics` trực tiếp |
| Local Agent cannot query PromQL | Agent Mode vốn không có local querying | Query backend trung tâm |
| Receiver trả 401/403 | Credential/tenant/ACL sai | Sửa secret/auth, xác định samples permanent failures |
| Receiver trả 429 | Quota/throttling | So ingest rate với backend quota |
| Receiver trả 503 | Backend/gateway outage | Xem receiver logs/readiness |
| Receiver trả 400 | Protocol/message schema/labels không hợp lệ | Kiểm tra remote write 1.0/2.0 compatibility |
| Receiver trả 413 | Batch quá lớn | Điều chỉnh max_samples_per_send/limits |
| Pending đứng yên ở trần | Shards full, WAL reader bị chặn | Đo sent lag, WAL writer/reader progress |
| Pending = 0 nhưng timestamps lạc hậu | Có thể không có samples mới, chưa enqueue hoặc metric sai | Đo append input + /metrics |
| Shards desired chạm max | Sender muốn concurrency cao hơn | Kiểm tra receiver capacity trước tăng max |
| Restart thành công nhưng dữ liệu lúc down bị thiếu | Không scrape khi process down | Không thể WAL replay samples chưa tạo |
| Restart mất backlog trước đó | PVC/volume mất hoặc WAL truncation | Đối soát persisted path, checkpoint, logs |
| Một replica có data, replica khác gap | Hai WAL/queues độc lập | Điều tra riêng từng replica/remote_name |
| Disk giảm nhanh khi receiver khỏe | WAL cleanup sau ACK | Thông thường, nhưng kiểm tra dữ liệu remote |
| Dashboard query bị trễ dù sent tăng | Receiver ingest/index/query delay | Đối soát receiver SLO và read-after-write |
| Lần đổi image khiến không đọc được WAL | Version/format/permissions thay đổi | Xem logs, rollback có kế hoạch và backup |

### 13.1. Khi Agent restart liên tục

1. Kiểm tra exit reason: OOMKilled, CrashLoopBackOff, liveness probe, config parse error, WAL corruption hay PVC permission.
2. Nếu OOM, đối chiếu memory limit, active series, queue buffers và Go heap.
3. Nếu lỗi permission, kiểm tra securityContext, volume owner và mount read/write.
4. Nếu startup quá lâu vì replay, cân nhắc startupProbe phù hợp, không vô hiệu hóa bảo vệ dữ liệu.
5. Không xóa WAL ngay khi thấy crash loop.
6. Nếu cần rollback binary, kiểm tra khả năng đọc WAL format của bản cũ trước khi đổi version.

### 13.2. Khi remote receiver down nhưng Agent scrape vẫn khỏe

Đây là trạng thái có thể xảy ra:

~~~text
Local Agent:
  /-/ready   = OK
  targets    = UP
  WAL append = tiếp tục

Remote receiver:
  POST = 503
  samples pending = tăng/đến trần
  highest sent timestamp = đứng yên
~~~

Agent có thể tiếp tục nhận dữ liệu, nhưng **không thể chờ vô hạn**. Cần xử lý remote endpoint, theo dõi WAL disk/truncation, và chuẩn bị đối soát khi phục hồi.

### 13.3. Khi restart sau outage dài

Hãy tách:

- **Gaps không scrape** trong khoảng process down.
- **Data đã scrape nhưng không được receiver nhận**.
- **Data bị drop do lỗi 4xx hoặc chính sách**.
- **Data vẫn đang catch-up** chứ chưa mất.
- **Gaps do receiver query/tenant/retention**, không phải transport.

Chỉ kết luận mất dữ liệu khi đã xác minh receiver progress, WAL/failed/dropped counters và query bằng cùng selectors/time ranges.

## 14. Mô phỏng thực hành trong lab cô lập

Các bài tập dưới đây **chỉ thực hiện trên môi trường lab/staging có quyền**. Không gây outage receiver production hoặc xóa volume chứa metrics thật để thử.

### 14.1. Bài lab A — Agent giữ WAL khi container restart

Chuẩn bị:

- Một Agent chạy với `--agent` và explicit `--storage.agent.path`.
- Một volume durable cho path đó.
- Exporter có tốc độ mẫu ổn định.
- Receiver tương thích remote write.
- Một hệ thống query/monitor để xem Agent metrics.

Thực hiện:

1. Ghi lại `process_start_time_seconds`, Agent active series và WAL directory size.
2. Quan sát receiver đang nhận samples đều.
3. Tạm tạo receiver 503 **chỉ ở lab** để có backlog nhỏ.
4. Dừng Agent có kiểm soát và khởi động lại cùng WAL volume/path.
5. Kiểm tra replay logs, `prometheus_agent_data_replay_duration_seconds`.
6. Khôi phục receiver, đo `samples_total`, highest sent timestamp và lag.
7. Query receiver trên khoảng trước/sau restart để xác định samples được bù và scrape gap.
8. Ghi bằng chứng rằng replay không tạo samples trong thời gian process ngừng scrape.

**Tiêu chí PASS:** Agent đọc đúng volume, không corruption, có tiến độ gửi sau receiver hồi phục và mọi khoảng dữ liệu thiếu được giải thích cụ thể (không chỉ Pod Ready).

### 14.2. Bài lab B — Mất WAL volume

Thực hiện cùng cấu hình nhưng dùng **volume ephemeral trong lab**, không dùng PVC production. Cho receiver tạm down, Agent append samples rồi hủy Pod/data path theo quy trình test.

Dự kiến:

- Agent mới có WAL rỗng.
- Chỉ samples mới sau khi Agent hoạt động được gửi tiếp.
- Samples cũ chưa gửi mất nguồn replay.
- Backend remote vẫn có gap dù Agent Pod Running/Ready.

**Không xóa WAL thật để kiểm chứng**; một môi trường lab mới có dữ liệu giả là đủ.

### 14.3. Bài lab C — Sizing memory queue

Lặp với workload có input ổn định:

~~~yaml
queue_config:
  capacity: 4000
  max_samples_per_send: 1000
  max_shards: 5
~~~

Sau đó thử:

~~~yaml
queue_config:
  capacity: 8000
  max_samples_per_send: 1000
  max_shards: 5
~~~

Giữ các điều kiện khác ổn định, so:

- Memory RSS/heap.
- Pending queue peak.
- CPU.
- Receiver throughput.
- Thời gian catch-up.
- WAL disk growth và lỗi.

Nếu capacity gấp đôi nhưng không tăng successful send throughput, có thể bạn chỉ tăng RAM mà chưa giải quyết receiver bottleneck.

### 14.4. Bài lab D — Quan sát khi không có dữ liệu đầu vào

Tạm tắt exporter ở lab, không đổi receiver. Kiểm tra:

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Có thể tăng vì **không còn samples mới**, dù receiver khỏe. Bài học: một alert chỉ dùng `time() - sent_timestamp` có thể báo sai, cần guard incoming samples và inventory.

### 14.5. Bài lab E — Cấu hình sai protocol/credential

Trên receiver giả, thử endpoint path sai/401 và quan sát failure counters, logs. Không thử với secret production. So với 503 recoverable:

- 4xx (ngoại trừ 429 tùy cấu hình) thường không được retry.
- Restart Agent không tự biến các batches permanent failures thành dữ liệu đã đến receiver.
- Phải sửa nguyên nhân và đánh giá gaps.

## 15. Bài tập tự đánh giá kèm đáp án

### Bài 1 — Agent so với server

Agent Mode có cho chạy PromQL trực tiếp trên local TSDB và recording rules không?

**Đáp án:** Không. Agent chỉ giữ WAL chuyên dụng cho scrape/remote write; truy vấn và rule evaluation cần backend khác.

### Bài 2 — Kiểm tra health

Nếu GET `http://localhost:9095/metrics` trên container Agent trả metrics, có thể kết luận remote backend đã nhận đủ không?

**Đáp án:** Không. Nó chỉ chứng minh endpoint self-telemetry hoạt động. Cần remote write progress và receiver query.

### Bài 3 — Path nào cần mount PVC?

Bạn chạy `--storage.agent.path=/var/lib/prometheus-agent`. Pod gắn PVC vào `/data`, còn `/var/lib/prometheus-agent` vẫn nằm trong ephemeral layer. Có an toàn khi reschedule?

**Đáp án:** Không. PVC phải gắn đúng path Agent thực dùng hoặc thay flag cho trùng mount path.

### Bài 4 — Dữ liệu chưa scrape

Agent down năm phút, exporter vẫn chạy. WAL replay sau restart có tự tạo lại samples cho năm phút đó không?

**Đáp án:** Không. WAL chỉ phát lại samples **đã được Agent thu và ghi**; samples chưa được scrape không tồn tại.

### Bài 5 — WAL còn, receiver down

Receiver trả 503 trong 10 phút, Agent được restart trên cùng persistent WAL. Có khả năng gửi bù không?

**Đáp án:** Có thể, nếu WAL còn hợp lệ và sender retry thành công trước khi dữ liệu bị loại/hết hạn. Phải kiểm chứng lag/receiver thực, không cam kết tuyệt đối.

### Bài 6 — Queue pending thấp

`samples_pending` bằng 0 nhưng remote lag lớn. Có nghĩa remote không có backlog?

**Đáp án:** Không. Có thể WAL chưa đọc, Agent không nhận mẫu mới hoặc metric không đúng version. Đọc source append, highest timestamps và WAL progress.

### Bài 7 — Queue đầy

Một shard queue đầy. Reader có thể tiếp tục lấy mẫu vô hạn từ WAL vào các shards khác không?

**Đáp án:** Không. Tài liệu Prometheus nêu queue full có thể block việc đọc WAL vào các shards, tạo backpressure.

### Bài 8 — Active series

Agent có metric tương đương `prometheus_tsdb_head_series` của server không?

**Đáp án:** Có metric riêng như `prometheus_agent_active_series`; semantics là series Agent WAL quản lý, không dùng nhầm head metrics của server.

### Bài 9 — Replay duration

`prometheus_agent_data_replay_duration_seconds=120` nghĩa Agent bị down đúng 120 giây?

**Đáp án:** Không. Nó là **thời gian đọc/replay dữ liệu khi startup**, không phải downtime.

### Bài 10 — CPU khi catch-up

CPU Agent tăng sau khi receiver khôi phục, sent throughput vượt incoming rate. Đây có chắc là CPU leak?

**Đáp án:** Không. Sender đang xử lý backlog, batch compression/HTTP có thể dùng CPU cao hơn bình thường. Quan sát khi catch-up hoàn tất.

### Bài 11 — Sizing backlog

Tốc độ mẫu vào 8.000/s, receiver down 20 phút. Backlog ước tính?

**Đáp án:** 8.000 × 1.200 = **9.600.000 samples**, nếu không có samples đã được gửi trong khoảng.

### Bài 12 — Catch-up throughput

Sau đó sender gửi thành công 12.000/s, nguồn vẫn 8.000/s. Cần bao lâu để xả backlog 9,6 triệu?

**Đáp án:** Throughput dư 4.000/s; 9.600.000 / 4.000 = **2.400 giây, khoảng 40 phút**, giả sử tốc độ ổn định và dữ liệu còn replay được.

### Bài 13 — Receiver không đủ năng lực

Source 8.000/s, receiver chỉ nhận bền vững 7.000/s. Tăng `capacity` có làm backlog giảm không?

**Đáp án:** Không. Backlog tiếp tục tăng 1.000/s; capacity chỉ đệm thêm một thời gian trong memory.

### Bài 14 — Retention 4h

CLI mới có `--storage.agent.retention.max-time=4h` mặc định. Có thể cam kết remote recover mọi samples sau outage 3h không?

**Đáp án:** Không. Đây là ngưỡng tuổi khi WAL truncation, không phải RPO bảo đảm; còn phụ thuộc retry errors, sample age, WAL progress, disk và phiên bản.

### Bài 15 — Giới hạn hai giờ

Tại sao tài liệu Agent Mode còn nhắc khoảng hai giờ dù CLI có max-time mặc định 4h?

**Đáp án:** Tài liệu mô tả cảnh báo/giới hạn thực hành của buffering và remote WAL replay; CLI ghi retention-specific bounds của Agent WAL. Không nên đồng nhất các ngữ nghĩa hoặc dùng số lớn hơn làm cam kết dữ liệu.

### Bài 16 — Temporary volume

Một Pod Agent dùng `emptyDir` trong lab rồi được thay bằng Pod mới, WAL cũ mất. Những mẫu chưa gửi có tự xuất hiện ở remote không?

**Đáp án:** Không. Volume mất làm mất nguồn replay; chỉ dữ liệu thu mới được gửi sau khi Agent hoạt động.

### Bài 17 — WAL corruption

Sau restart có `prometheus_agent_corruptions_total` tăng. Có nên xóa thư mục WAL để process chạy được không?

**Đáp án:** Không phải lựa chọn đầu tiên. Cần snapshot/bảo toàn bằng chứng, kiểm tra filesystem/logs và quy trình phục hồi có phê duyệt; xóa WAL có thể làm mất mẫu.

### Bài 18 — Self monitoring outage

Agent tự scrape `/metrics` rồi remote write vào cùng backend đang down. Vì sao dashboard Agent có thể No data?

**Đáp án:** Self-metrics cũng kẹt trong remote pipeline; cần đường quan sát ngoài, như xem Agent trực tiếp/giám sát Pod từ hệ thống độc lập.

### Bài 19 — HTTP 401

Receiver trả 401 do token hết hạn. Tăng `max_shards` giúp khôi phục không?

**Đáp án:** Không. Cần sửa authentication; tăng số request sai credential không cứu được samples permanent failure.

### Bài 20 — Restart detection

`changes(process_start_time_seconds[30m]) > 0` có phát hiện mọi Pod restart kể cả khi monitoring mất toàn bộ dữ liệu không?

**Đáp án:** Không. Chỉ đánh giá trên samples được quan sát; cần đối chiếu Pod events/restart count và logs từ ngoài.

### Bài 21 — Alerting tại Agent

Có thể đặt rule group `AgentRemoteWriteStalled` trong Agent rồi chờ nó tự gửi alert tới Alertmanager không?

**Đáp án:** Không. Agent không có alerting/rule evaluation; đặt rule ở backend trung tâm hoặc monitor độc lập.

### Bài 22 — Local và remote query

Grafana có thể truy vấn chính Agent để xem biểu đồ lịch sử không?

**Đáp án:** Không như Prometheus server. Cần dùng hệ thống nhận remote write có PromQL/API query.

### Bài 23 — Graceful shutdown

`--storage.remote.flush-deadline=1m` có bảo đảm gửi hết 10 triệu samples trước khi Pod dừng không?

**Đáp án:** Không. Đó là thời hạn cố flush, phụ thuộc receiver throughput; không cam kết hoàn tất backlog.

### Bài 24 — Ready không phải caught up

Agent Pod Ready, `up` của agent-self ở remote hiện tại = 1, vậy các samples trước restart đều đã đến receiver?

**Đáp án:** Chưa đủ căn cứ. Cần xác minh remote lag, failed/dropped counters và query dữ liệu ở khoảng trước/during restart.

## 16. Checklist trước khi đưa Agent Mode vào production

- [ ] Xác nhận mục tiêu chỉ scrape và remote write, không cần local PromQL/recording/alerting.
- [ ] Dùng `--agent` theo phiên bản binary hiện hành; không sao chép feature flag cũ.
- [ ] Xác nhận `--storage.agent.path` và volume mount trùng nhau.
- [ ] Không dùng `--storage.tsdb.path` thay cho Agent WAL.
- [ ] Dùng durable storage phù hợp nếu cần replay qua Pod recreation/reschedule.
- [ ] Không để nhiều Agent processes ghi vào cùng Agent WAL directory.
- [ ] Định danh cluster/replica/remote endpoint nhất quán, tránh HA double counting.
- [ ] Kiểm tra Service Discovery/Targets sau thay đổi config.
- [ ] Chạy `promtool check config` trước deploy.
- [ ] Có self-metrics `/metrics` và đường monitor độc lập khi receiver down.
- [ ] Theo dõi process CPU, RSS, Go heap và container OOMKilled.
- [ ] Theo dõi volume WAL disk usage/capacity, không chỉ container writable layer.
- [ ] Theo dõi Agent active series, sample append rate và out-of-order counters.
- [ ] Theo dõi replay duration, WAL corruption và checkpoint failures.
- [ ] Theo dõi pending, sent rate, retries, failed và dropped samples theo endpoint.
- [ ] Không lấy samples_pending như tổng backlog khi WAL reader bị block.
- [ ] Theo dõi highest sent timestamp, incoming samples và clock skew.
- [ ] Kiểm tra shard count, desired shards và receiver quotas trước khi tăng concurrency.
- [ ] Tính RAM theo shards, capacity, batch buffers và series cache.
- [ ] Sizing PVC theo WAL bytes growth đo thực, có headroom.
- [ ] Không coi trang tài liệu buffer hai giờ hoặc CLI max-time bốn giờ là RPO bảo đảm.
- [ ] Đặt cảnh báo sớm hơn thời điểm dữ liệu có nguy cơ hết WAL.
- [ ] Phân biệt samples chưa scrape, samples còn backlog và samples mất do 4xx/drop.
- [ ] Biết Agent không thể replay samples trong khoảng nó không chạy.
- [ ] Có startupProbe phù hợp với thời gian WAL replay, không nhầm readiness và delivery.
- [ ] Thiết kế lifecycle/graceful shutdown phù hợp, nhưng không dựa vào flush deadline làm cam kết.
- [ ] Sau restart, kiểm tra logs replay, WAL path, receiver progress và metric completeness.
- [ ] Không xóa WAL hoặc checkpoints để chữa disk-full/corruption khi chưa có runbook.
- [ ] Giảm cardinality và metrics thừa ngay nguồn nếu CPU/RAM/network quá tải.
- [ ] Khi remote outage nhiều giờ, đánh giá durable buffering/failover/backfill riêng.
- [ ] Có bảng phân công owner, RPO/SLO, canary, rollback và diễn tập lab.
- [ ] Kiểm thử ít nhất một lần restart giữ WAL và một case mất ephemeral path trong lab.
- [ ] Đối soát time ranges/labels ở backend trước khi kết luận recovery PASS.

**Ghi nhớ:** Prometheus Agent Mode giúp **scrape và gửi metrics nhẹ hơn Prometheus server**, nhưng nó vẫn cần quản lý **CPU, RAM, mạng, WAL disk và remote queues**. Khả năng tiếp tục sau restart chỉ có khi Agent đọc lại được **WAL còn nguyên, còn hiệu lực**; nó không tái tạo samples chưa scrape, không giữ backlog vô hạn và không tự backfill những gì đã mất khỏi WAL. **Pod Ready ≠ remote write caught up**. Chỉ kết luận phục hồi thành công khi đã kiểm tra **WAL replay, tốc độ gửi, retry/failed/dropped, timestamp lag và dữ liệu thực của receiver**.

## Tài liệu tham khảo

- [Prometheus — Agent Mode: tính năng, hạn chế, cách bật và WAL buffering](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Command-line flags: --agent, storage.agent.path và retention min/max](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — Remote write tuning: WAL reader, shards, memory và backpressure](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration reference: remote_write, queue_config và retries](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Agent WAL storage implementation và metrics](https://github.com/prometheus/prometheus/blob/main/tsdb/agent/db.go)
- [Prometheus — Remote write queue manager source metrics](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Prometheus — Storage: server WAL/TSDB và retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write protocol 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus — promtool config validation](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Kubernetes — StatefulSet storage và volumeClaimTemplates](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Probes: startup, readiness, liveness](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
